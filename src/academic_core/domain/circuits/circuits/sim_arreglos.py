# SPDX-License-Identifier: MIT
"""CI-6 §8.14: los «arreglos» que propone un error de simulación, descritos
en castellano y aplicables (para el botón «arreglar» de la UI).

Un arreglo es un dict de una de estas formas:

* **ajuste del análisis**: claves de `Analisis.params` (`{"metodo": "BE"}`,
  `{"h": "1e-6"}`, `{"motor": "rapido"}`, `{"max_iter": 200}`): se mezclan
  con los parámetros;
* **acción con nombre**: `{"reducir": "n"}` divide entre 10 (mínimo 2) el
  número de muestras `n` del análisis;
* **cambio del circuito** (`{"circuito": …}`), que sale del DRC de §7.8 al
  traducir un «sin solución» (`AC-SIM-001`):
  - `"r_a_tierra"`: una R grande (1 GΩ) de un nodo a tierra (`E-FLOTANTE`,
    `E-CORTE-I`: el nodo no tiene camino en continua);
  - `"r_en_serie"`: una R pequeña (1 mΩ) en serie con una pieza de un lazo
    de fuentes de tensión o bobinas (`E-LAZO-V`).

`aplica(circuito, analisis, arreglo)` devuelve el par nuevo **sin tocar** el
original. **Ningún arreglo se aplica solo**: el dominio los propone; la UI los
enseña y es el usuario quien elige. Un cambio de circuito **cambia el
resultado** (la R añadida carga el circuito); se dice en su descripción.

Lo que no se arregla aquí: `E-DOS-SALIDAS`, `E-VALOR`, `E-MODELO` y las
reglas de `editor.drc` (fuentes en paralelo o en corto): piden decidir qué
quitar o qué valor poner, y eso no lo adivina el dominio.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: R que se pone a tierra en un nodo sin camino en continua
R_A_TIERRA = Decimal("1e9")
#: R que se pone en serie en un lazo de fuentes de tensión
R_EN_SERIE = Decimal("1e-3")
#: factor del Newton más largo que propone `AC-SIM-002`
FACTOR_MAX_ITER = 4

_NOMBRES = {"metodo": "método de integración", "h": "paso máximo h",
            "motor": "motor", "max_iter": "iteraciones de Newton"}


def para_drc(circuito: Circuit) -> list:
    """Arreglos de circuito para los errores del DRC eléctrico que se saben
    arreglar (uno por hallazgo; sin repetir)."""
    from academic_core.domain.circuits.circuits.drc_electrico import reglas
    out: list = []
    for h in reglas(circuito):
        if h.severidad != "error":
            continue
        if h.codigo in ("E-FLOTANTE", "E-CORTE-I"):
            a = {"circuito": "r_a_tierra", "nudo": h.ref, "valor": str(R_A_TIERRA),
                 "por": h.codigo}
        elif h.codigo == "E-LAZO-V":
            a = {"circuito": "r_en_serie", "ref": h.ref, "valor": str(R_EN_SERIE),
                 "por": h.codigo}
        else:
            continue
        if a not in out:
            out.append(a)
    return out


def describe(arreglo: dict) -> str:
    """Texto del botón: qué cambia, en castellano."""
    tipo = arreglo.get("circuito")
    if tipo == "r_a_tierra":
        return (f"añadir R = {arreglo['valor']} Ω de {arreglo['nudo']} a tierra "
                f"({arreglo.get('por', 'DRC')}; cambia el circuito)")
    if tipo == "r_en_serie":
        return (f"poner R = {arreglo['valor']} Ω en serie con {arreglo['ref']} "
                f"({arreglo.get('por', 'DRC')}; cambia el circuito)")
    if "reducir" in arreglo:
        return f"reducir {arreglo['reducir']} a la décima parte"
    return ", ".join(f"{_NOMBRES.get(k, k)} = {v}" for k, v in arreglo.items())


def _ref_libre(circuito: Circuit) -> str:
    """Una referencia R libre (letra de tipo y número, como pide `Component`)."""
    usados = {c.ref.upper() for c in circuito.components}
    k = 80001
    while f"R{k}" in usados:
        k += 1
    return f"R{k}"


def _nudo_libre(circuito: Circuit, base: str) -> str:
    redes = set(circuito.nets)
    k = 1
    while f"{base}_{k}" in redes:
        k += 1
    return f"{base}_{k}"


def _r(ref: str, valor: str, a: str, b: str) -> Component:
    from academic_core.domain.circuits.units import Quantity, parse_unit
    return Component(ref, "R", Quantity(Decimal(valor), parse_unit("ohm")), {"1": a, "2": b},
                     {}, {"arreglo": "§8.14"})


def _circuito(circuito: Circuit, a: dict) -> Circuit:
    valor = str(Decimal(str(a["valor"])))
    if Decimal(valor) <= 0:
        raise EntradaInvalida("arreglo: la R debe ser > 0")
    nuevo = Circuit(circuito.name)
    if a["circuito"] == "r_a_tierra":
        nudo = a["nudo"]
        if nudo not in circuito.nets:
            raise EntradaInvalida(f"arreglo: no hay nodo {nudo!r}")
        for c in circuito.components:
            nuevo.add(c)
        nuevo.add(_r(_ref_libre(circuito), valor, nudo, "0"))
        return nuevo
    if a["circuito"] == "r_en_serie":
        ref = a["ref"].upper()
        pieza = next((c for c in circuito.components if c.ref.upper() == ref), None)
        if pieza is None:
            raise EntradaInvalida(f"arreglo: no hay pieza {a['ref']!r}")
        pin = "1" if pieza.type.upper() == "L" else "+"
        if pin not in pieza.pins:
            raise EntradaInvalida(f"arreglo: {a['ref']} no tiene pin {pin!r}")
        medio = _nudo_libre(circuito, f"{pieza.ref}_arr")
        for c in circuito.components:
            if c is pieza:
                nuevo.add(Component(c.ref, c.type, c.value, {**c.pins, pin: medio},
                                    dict(c.parameters or {}), dict(c.metadata or {})))
            else:
                nuevo.add(c)
        nuevo.add(_r(_ref_libre(circuito), valor, pieza.pins[pin], medio))
        return nuevo
    raise EntradaInvalida(f"arreglo de circuito desconocido: {a['circuito']!r}")


def aplica(circuito: Circuit, analisis, arreglo: dict) -> tuple:
    """(circuito, análisis) con el arreglo aplicado; los originales no cambian."""
    from academic_core.domain.circuits.circuits.simulacion import Analisis
    if not isinstance(arreglo, dict) or not arreglo:
        raise EntradaInvalida("arreglo vacío")
    if "circuito" in arreglo:
        return _circuito(circuito, arreglo), analisis
    params = dict(analisis.params)
    if "reducir" in arreglo:
        que = arreglo["reducir"]
        if que != "n" or "n" not in params:
            raise EntradaInvalida(f"arreglo «reducir {que}»: el análisis {analisis.tipo} "
                                  "no tiene ese parámetro")
        params["n"] = max(2, int(params["n"]) // 10)
        return circuito, Analisis(analisis.tipo, params)
    params.update(arreglo)
    return circuito, Analisis(analisis.tipo, params)


def aplicables(circuito: Circuit, analisis, arreglos) -> list:
    """Los arreglos que se pueden aplicar a este circuito y análisis (p. ej.
    «reducir n» solo si el análisis tiene `n`)."""
    out = []
    for a in arreglos:
        try:
            aplica(circuito, analisis, a)
        except EntradaInvalida:
            continue
        out.append(dict(a))
    return out


__all__ = ["aplicables", "aplica", "describe", "para_drc", "R_A_TIERRA", "R_EN_SERIE", "FACTOR_MAX_ITER"]
