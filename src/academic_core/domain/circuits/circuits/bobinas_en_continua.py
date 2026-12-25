# SPDX-License-Identifier: MIT
"""Las bobinas en régimen de continua: son cables, y eso trae dos casos que el circuito resistivo no sabe contestar.

* **Bobinas en malla** (dos en paralelo, un triángulo…). Las tensiones quedan fijadas, pero no cómo se reparten la
  corriente: en el circuito resistivo es indeterminado. Lo decide el flujo: en una malla hecha solo de bobinas
  Σ L·i no cambia nunca, porque su derivada es la suma de tensiones de la malla, que es cero. Vale lo que valía al
  empezar (cero si parten de reposo, que es lo que se supone si no hay ``IC=``). De ahí salen dos bobinas en
  paralelo repartiéndose la corriente al revés que sus L.
* **Una bobina en los bornes de una fuente de tensión** (sola o con otras bobinas o fuentes en medio): no hay régimen
  permanente, la corriente crece sin límite. Se dice, en vez de dejar que el sistema salga singular.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.condicion_inicial import condicion_inicial


def camino(aristas: list, a: str, b: str) -> list | None:
    """``[(pieza, +1 o −1)]`` para ir de ``a`` a ``b`` por ``aristas``; el signo dice si se recorre del pin 1 al 2."""
    llegado, cola = {a: []}, [a]
    while cola:
        n = cola.pop(0)
        if n == b:
            return llegado[n]
        for x in aristas:
            p, q = list(x.pins.values())[:2]
            for desde, hasta, signo in ((p, q, 1), (q, p, -1)):
                if desde == n and hasta not in llegado:
                    llegado[hasta] = [*llegado[n], (x, signo)]
                    cola.append(hasta)
    return None


def _bobinas(c: Circuit) -> list:
    return [x for x in c.components if x.type.upper() == "L"]


def reparte(c: Circuit) -> tuple[list, list]:
    """``(las que se quedan como cable, [(bobina que cierra malla, camino de las otras)])``."""
    cables, cierran = [], []
    for x in _bobinas(c):
        a, b = list(x.pins.values())[:2]
        ruta = camino(cables, a, b)
        if ruta is None:
            cables.append(x)
        else:
            cierran.append((x, ruta))
    return cables, cierran


def corto_en_continua(c: Circuit, valores: dict | None = None) -> str:
    """Por qué el circuito no tiene régimen permanente de continua, o ``""`` si por aquí no hay problema.

    Con ``valores`` (lo que da cada fuente en un instante, por referencia) no cuentan las mallas cuya tensión suma cero."""
    fuentes = [x for x in c.components if x.type.upper() == "V"]
    vistas: list = list(fuentes)
    for x in reparte(c)[0]:
        a, b = list(x.pins.values())[:2]
        ruta = camino(vistas, a, b)
        if ruta is None:
            vistas.append(x)
            continue
        malas = [y.ref for y, _s in ruta if y.type.upper() == "V"]
        if valores is not None and not sum(s * valores.get(y.ref.upper(), 0) for y, s in ruta if y.type.upper() == "V"):
            continue
        otras = [y.ref for y, _s in ruta if y.type.upper() == "L"]
        quien = f"las bobinas {', '.join([*otras, x.ref])} son un cable" if otras else f"la bobina {x.ref} es un cable"
        return (f"en continua {quien} y {'deja' if not otras else 'dejan'} en cortocircuito a {' y '.join(malas)}: la corriente crece "
                f"sin parar y no hay régimen permanente. Pide el transitorio, x({x.ref})")
    return ""


def _inductancia(x) -> Fraction:
    return Fraction(str(x.value.to_base()))


def corrientes_de_bobinas(c: Circuit, fuente_de: dict, corrientes: dict) -> dict:
    """La corriente de cada bobina, del pin 1 al 2: la de su cable, repartida donde cierran malla.

    ``fuente_de``: bobina → la fuente de 0 V que la sustituye en el circuito de continua (las que cierran malla no
    tienen: se quitan). ``corrientes``: las de ese circuito."""
    cables, cierran = reparte(c)
    cero = next((type(v)(0) for v in corrientes.values()), Fraction(0))
    base = {x.ref: Fraction(corrientes.get(fuente_de[x.ref], cero)) for x in cables if x.ref in fuente_de}
    if not cierran:
        return {r: corrientes.get(fuente_de[r], cero) for r in base}
    # incógnitas: la corriente j de cada una que cierra; por el camino de las otras va i − j
    matriz, segundo = [], []
    for x, ruta in cierran:
        lx = _inductancia(x)
        fila = []
        for y, otro in cierran:
            comun = {z.ref: s for z, s in otro}
            fila.append((lx if y is x else Fraction(0)) + sum((_inductancia(z) * s * comun[z.ref] for z, s in ruta if z.ref in comun), Fraction(0)))
        matriz.append(fila)
        flujo = lx * (condicion_inicial(x) or 0) - sum((_inductancia(z) * s * (condicion_inicial(z) or 0) for z, s in ruta), Fraction(0))
        segundo.append(flujo + sum((_inductancia(z) * s * base[z.ref] for z, s in ruta), Fraction(0)))
    js = gauss(matriz, segundo)
    out = dict(base)
    for (x, ruta), j in zip(cierran, js, strict=True):
        out[x.ref] = j
        for z, s in ruta:
            out[z.ref] -= s * j
    if isinstance(cero, Decimal):
        return {r: Decimal(v.numerator) / Decimal(v.denominator) for r, v in out.items()}
    return out


__all__ = ["camino", "corrientes_de_bobinas", "corto_en_continua", "reparte"]
