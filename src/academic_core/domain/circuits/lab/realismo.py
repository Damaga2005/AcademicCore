# SPDX-License-Identifier: MIT
"""CI-7 (reapertura, §8.10): instrumentos «reales» que **cargan** el circuito.

El laboratorio virtual tiene instrumentos ideales (vistas puras de los datos
del motor). El §8.10 pide además el realismo que el alumno se encuentra en el
laboratorio:

* el **generador de funciones** tiene ``Rout = 50 Ω`` en serie con su fuente;
* el **multímetro** carga el circuito: como voltímetro, con su resistencia de
  entrada (10 MΩ) entre las dos puntas; como amperímetro, con su *shunt*
  (0,1 Ω) en serie con la rama medida.

Aquí no hay modelo nuevo de solver: cada instrumento real es **una resistencia
más en una copia del circuito**, y el motor certificado de siempre resuelve
esa copia («¡se simula!», §8.10). El circuito original no se toca.

Límites declarados:

* solo resistencias: ni la capacidad de entrada del multímetro ni su ancho de
  banda (en AC el voltímetro real es, aquí, 10 MΩ puros);
* el amperímetro se pone en serie con el **primer pin** de la pieza medida
  (su corriente es la misma en los dos pines de un bipolo; en un transistor
  la rama medida sería otra cosa y se rehúsa);
* la precisión ``±(% lectura + dígitos)`` es una cota que se informa, no un
  error que se sume a la lectura.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal, localcontext

#: Cifras de las divisiones de este módulo (las del laboratorio, §0).
_CIFRAS = 50

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity

#: Valores por defecto del §8.10.
ROUT_GENERADOR = Decimal("50")          # Ω
R_VOLTIMETRO = Decimal("10000000")      # Ω (10 MΩ)
R_SHUNT = Decimal("0.1")                # Ω

_BIPOLOS = ("R", "C", "L", "V", "I", "D")


class RealismoError(ValueError):
    """Lo pedido no se puede modelar con una resistencia: se rehúsa."""


@dataclass(frozen=True)
class Carga:
    """Una resistencia que un instrumento real añade al circuito."""

    ref: str            # la resistencia añadida (R<n>)
    instrumento: str    # "generador" | "voltímetro" | "amperímetro"
    ohmios: Decimal
    entre: tuple        # (red, red)
    detalle: str


def _copia(circuito: Circuit) -> Circuit:
    nuevo = Circuit(circuito.name, notes=circuito.notes,
                    parametros=dict(circuito.parametros))
    for c in circuito.components:
        nuevo.add(replace(c, pins=dict(c.pins), parameters=dict(c.parameters),
                          metadata=dict(c.metadata)))
    nuevo.nets.update(circuito.nets)
    return nuevo


def _ref_libre(circuito: Circuit) -> str:
    usados = [int(m.group(1)) for c in circuito.components
              if (m := re.match(r"^[Rr](\d+)$", c.ref))]
    return f"R{max(usados, default=0) + 1}"


def _red_libre(circuito: Circuit, base: str) -> str:
    nombre, k = base, 1
    while nombre in circuito.nets:
        k += 1
        nombre = f"{base}_{k}"
    return nombre


def _ohm(valor: Decimal):
    if isinstance(valor, bool) or not isinstance(valor, Decimal) or not valor.is_finite():
        raise RealismoError("la resistencia del instrumento debe ser un Decimal finito")
    if valor <= 0:
        raise RealismoError("la resistencia del instrumento debe ser positiva")
    return parse_quantity(f"{valor} ohm")


def _pieza(circuito: Circuit, ref: str) -> Component:
    for c in circuito.components:
        if c.ref.upper() == str(ref).upper():
            return c
    raise RealismoError(f"no hay ninguna pieza {ref!r} en el circuito")


def _en_serie(circuito: Circuit, ref: str, pin: str, ohmios: Decimal,
              instrumento: str, detalle: str) -> tuple[Circuit, Carga]:
    """Copia con una resistencia en serie con ``ref.pin``."""
    valor = _ohm(ohmios)
    nuevo = _copia(circuito)
    pieza = _pieza(nuevo, ref)
    red = pieza.pins[pin]
    interna = _red_libre(nuevo, f"{pieza.ref.lower()}_{instrumento[:3]}")
    r = _ref_libre(nuevo)
    indice = nuevo.components.index(pieza)
    pins = dict(pieza.pins)
    pins[pin] = interna
    nuevo.components[indice] = replace(pieza, pins=pins)
    nuevo.nets.add(interna)
    nuevo.add(Component(r, "R", valor, {"1": interna, "2": red}, {},
                        {"instrumento": instrumento}))
    return nuevo, Carga(r, instrumento, ohmios, (interna, red), detalle)


def con_rout(circuito: Circuit, fuente: str,
             rout: Decimal = ROUT_GENERADOR) -> tuple[Circuit, Carga]:
    """El generador real: ``Rout`` en serie con el ``+`` de la fuente ``V``.

    La fuente conserva su referencia (los estímulos la siguen encontrando) y
    la red que antes tocaba su ``+`` queda ahora tras ``Rout``: es el borne
    del generador, lo que mide quien pone una sonda en él.
    """
    pieza = _pieza(circuito, fuente)
    if pieza.type.upper() != "V":
        raise RealismoError(
            f"{pieza.ref}: Rout se modela solo en una fuente de tensión "
            "(en una de corriente ideal no cambia nada en serie)")
    return _en_serie(circuito, pieza.ref, "+", rout, "generador",
                     f"Rout = {rout} Ω en serie con {pieza.ref}")


def con_voltimetro(circuito: Circuit, p: str, n: str = "0",
                   r_entrada: Decimal = R_VOLTIMETRO) -> tuple[Circuit, Carga]:
    """El voltímetro real: ``r_entrada`` entre las puntas ``p`` y ``n``."""
    if p == n:
        raise RealismoError("el voltímetro necesita dos redes distintas")
    for red in (p, n):
        if red not in circuito.nets and red != "0":
            raise RealismoError(f"la red {red!r} no está en el circuito")
    valor = _ohm(r_entrada)
    nuevo = _copia(circuito)
    r = _ref_libre(nuevo)
    nuevo.add(Component(r, "R", valor, {"1": p, "2": n}, {},
                        {"instrumento": "voltímetro"}))
    return nuevo, Carga(r, "voltímetro", r_entrada, (p, n),
                        f"voltímetro de {r_entrada} Ω entre {p} y {n}")


def con_amperimetro(circuito: Circuit, rama: str,
                    r_shunt: Decimal = R_SHUNT) -> tuple[Circuit, Carga]:
    """El amperímetro real: ``r_shunt`` en serie con la pieza ``rama``."""
    pieza = _pieza(circuito, rama)
    if pieza.type.upper() not in _BIPOLOS:
        raise RealismoError(
            f"{pieza.ref}: el amperímetro real solo se pone en serie con un "
            f"bipolo ({', '.join(_BIPOLOS)})")
    primero = next(iter(pieza.pins)) if pieza.type.upper() in ("V", "I") else None
    pin = primero or ("A" if pieza.type.upper() == "D" else "1")
    return _en_serie(circuito, pieza.ref, pin, r_shunt, "amperímetro",
                     f"shunt de {r_shunt} Ω en serie con {pieza.ref}")


def carga_instrumentos(circuito: Circuit, sondas: tuple, instrumentos: tuple,
                       r_voltimetro: Decimal = R_VOLTIMETRO,
                       r_shunt: Decimal = R_SHUNT) -> tuple[Circuit, tuple]:
    """La copia con la carga de cada multímetro del experimento.

    ``sondas`` y ``instrumentos`` son los pares ``(clave, spec)`` del
    laboratorio. Un voltímetro sobre una ``VoltageProbe`` añade su entrada;
    un amperímetro sobre una ``CurrentProbe`` añade su *shunt*. Los demás
    instrumentos no cargan (el osciloscopio tiene su modelo de sonda aparte).
    Lo que no se sabe cargar se rehúsa (``RealismoError``), nunca se omite.
    """
    from .model import CurrentProbe, InstrumentKind, VoltageProbe
    por_clave = dict(sondas)
    actual, cargas = circuito, []
    for _clave, spec in instrumentos:
        if spec.kind not in (InstrumentKind.VOLTMETER.value,
                             InstrumentKind.AMMETER.value):
            continue
        sonda = por_clave.get(spec.probe)
        if spec.kind == InstrumentKind.VOLTMETER.value:
            if not isinstance(sonda, VoltageProbe):
                raise RealismoError(
                    f"voltímetro sobre {spec.probe!r}: su sonda no es de tensión")
            actual, carga = con_voltimetro(actual, sonda.p, sonda.n, r_voltimetro)
        else:
            if not isinstance(sonda, CurrentProbe):
                raise RealismoError(
                    f"amperímetro sobre {spec.probe!r}: su sonda no es de corriente")
            actual, carga = con_amperimetro(actual, sonda.branch, r_shunt)
        cargas.append(carga)
    return actual, tuple(cargas)


def error_carga_voltimetro(r_th: Decimal, r_v: Decimal = R_VOLTIMETRO) -> Decimal:
    """Error relativo de un voltímetro ``r_v`` en un punto de Thévenin ``r_th``.

    ``−r_th/(r_th + r_v)`` (§8.10: 1 MΩ con 10 MΩ de entrada da −9,09 %).
    """
    if r_th < 0 or r_v <= 0:
        raise RealismoError("r_th ≥ 0 y r_v > 0")
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        return -r_th / (r_th + r_v)


def desviacion(ideal, real):
    """``(real − ideal)/ideal`` o ``None`` si la ideal es 0 (no se inventa)."""
    ideal, real = Decimal(ideal), Decimal(real)
    if ideal == 0:
        return None
    with localcontext() as ctx:
        ctx.prec = _CIFRAS
        return (real - ideal) / ideal


def precision(lectura: Decimal, pct_lectura: Decimal, digitos: int,
              resolucion: Decimal) -> Decimal:
    """Cota ``±(pct·|lectura|/100 + dígitos·resolución)`` del §8.10."""
    if pct_lectura < 0 or digitos < 0 or resolucion <= 0:
        raise RealismoError("precisión: % ≥ 0, dígitos ≥ 0, resolución > 0")
    return abs(Decimal(lectura)) * pct_lectura / 100 + Decimal(digitos) * resolucion


def compara_lecturas(ideales, reales, cargas) -> list:
    """``[(clave, ideal, real, desviación|None, detalle)]`` de los multímetros.

    ``ideales``/``reales`` son las ``readings`` de las dos corridas. Solo se
    comparan lecturas escalares que salieron bien en las dos; una lectura que
    falta o falla en una de ellas se dice, no se compara.
    """
    def escalares(lecturas):
        salida = {}
        for r in lecturas or ():
            # sin getattr: el paquete del laboratorio lo prohíbe (N-091)
            try:
                valor = r.data.value
            except AttributeError:
                valor = None
            salida[r.key] = (str(r.status), valor)
        return salida
    a, b = escalares(ideales), escalares(reales)
    detalle = "; ".join(c.detalle for c in cargas)
    filas = []
    for clave in sorted(set(a) & set(b)):
        (ea, va), (eb, vb) = a[clave], b[clave]
        if not isinstance(va, Decimal) or not isinstance(vb, Decimal):
            continue
        if ea != "OK" or eb != "OK":
            filas.append((clave, va, vb, None, f"lectura no OK ({ea}/{eb})"))
            continue
        filas.append((clave, va, vb, desviacion(va, vb), detalle))
    return filas
