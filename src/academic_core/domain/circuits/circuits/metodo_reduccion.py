# SPDX-License-Identifier: MIT
"""CI-1 (M-SP/M-DIV): reducción serie/paralelo con vuelta atrás.

Solo redes de resistencias con UNA fuente (V o I): se combinan de dos en
dos (serie en nudos interiores de grado 2, paralelo entre el mismo par)
hasta una sola rama equivalente vista por la fuente, se resuelve el total
y se deshace el camino repartiendo. Cada combinación y cada reparto es un
paso; los paralelos se escriben con `//`, como en los exámenes.

La vuelta atrás fija el borne − de la fuente a 0 al empezar y **desplaza
todas las tensiones al final** para que la referencia quede a 0: con
fracciones exactas el desplazamiento no pierde nada. Al cerrar, KCL exacta
en todos los nudos; si no cuadra, se informa como error interno (nunca se
muestra una solución falsa).

Si la red no reduce del todo, el método no aplica y lo dice: eso va por
NODAL o MNA.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.engineering.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac, halla_ref,
)
from academic_core.domain.engineering.circuits.pasos import Traza


@dataclass
class _Fusion:
    kind: str          # "serie" | "paralelo"
    nuevo: str         # REQ<n>
    r1: str
    r2: str
    medio: str         # nudo interior (serie) o "" (paralelo)
    x: str             # un extremo
    y: str             # otro extremo
    valor: Fraction    # ohmios


def _plan_reduccion(circuito: Circuit):
    """Intenta reducir a una rama. Devuelve (fuente, fusiones) o None."""
    fuentes_v = [c for c in circuito.components if c.type.upper() == "V"]
    fuentes_i = [c for c in circuito.components if c.type.upper() == "I"]
    otros = [c for c in circuito.components
             if c.type.upper() not in ("R", "V", "I")]
    if otros or len(fuentes_v) + len(fuentes_i) != 1:
        return None
    fuente = (fuentes_v + fuentes_i)[0]
    vivas: dict[str, tuple[str, str, Fraction]] = {}
    for c in circuito.components:
        if c.type.upper() == "R":
            redes = [c.pins["1"], c.pins["2"]]
            if redes[0] == redes[1]:
                return None  # R en corto consigo misma: degenerada
            vivas[c.ref.upper()] = (redes[0], redes[1],
                                    a_fraccion(c.value, c.ref))
    if not vivas:
        return None  # solo la fuente: sin red que reducir
    fusiones: list[_Fusion] = []
    contador = [0]

    def nueva():
        contador[0] += 1
        return f"REQ{contador[0]}"

    terminales = set(fuente.pins.values())
    while len(vivas) > 1:
        adj: dict[str, list] = {}
        for ref, (a, b, _v) in vivas.items():
            adj.setdefault(a, []).append((b, ref))
            adj.setdefault(b, []).append((a, ref))
        hecho = False
        for nudo in sorted(adj):
            if nudo in terminales or len(adj[nudo]) != 2:
                continue
            (a, r1), (b, r2) = adj[nudo]
            if a == b:
                continue
            e1, e2 = vivas.pop(r1), vivas.pop(r2)
            total = e1[2] + e2[2]
            nombre = nueva()
            xa = e1[1] if e1[0] == nudo else e1[0]
            xb = e2[1] if e2[0] == nudo else e2[0]
            vivas[nombre] = (xa, xb, total)
            fusiones.append(_Fusion("serie", nombre, r1, r2, nudo,
                                    xa, xb, total))
            hecho = True
            break
        if hecho:
            continue
        pares: dict[tuple, list] = {}
        for ref, (a, b, _v) in vivas.items():
            pares.setdefault(tuple(sorted((a, b))), []).append(ref)
        for (a, b), refs in sorted(pares.items()):
            if len(refs) >= 2:
                r1, r2 = refs[0], refs[1]
                v1, v2 = vivas.pop(r1), vivas.pop(r2)
                total = v1[2] * v2[2] / (v1[2] + v2[2])
                nombre = nueva()
                vivas[nombre] = (a, b, total)
                fusiones.append(_Fusion("paralelo", nombre, r1, r2, "", a,
                                        b, total))
                hecho = True
                break
        if not hecho:
            return None
    return fuente, fusiones


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    plan = _plan_reduccion(circuito)
    if plan is None:
        return (False, "no reduce a una sola rama por serie-paralelo "
                       "(varias fuentes, otros elementos o topología no "
                       "reducible); va por NODAL o MNA")
    return (True, "una fuente y red serie-paralelo: cero ecuaciones")


def coste(perfil) -> int:
    return 0


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "SERIE_PARALELO") -> SolucionDC:
    plan = _plan_reduccion(circuito)
    assert plan is not None, "ejecuta sin aplicable previo"
    fuente, fusiones = plan
    por_ref = {c.ref.upper(): c for c in circuito.components}
    if not fusiones:
        return _directa(circuito, fuente, traza, metodo)
    for g in fusiones:
        por_ref[g.nuevo] = None  # marca de equivalente (no es componente)

    def extremos(ref: str):
        if ref in por_ref and por_ref[ref] is not None:
            c = por_ref[ref]
            return c.pins["1"], c.pins["2"], a_fraccion(c.value, c.ref)
        g = next(g for g in fusiones if g.nuevo == ref)
        return g.x, g.y, g.valor

    for f in fusiones:
        if f.kind == "serie":
            traza.anade("FORMULATE", metodo,
                        f"serie {f.r1} + {f.r2} en {f.medio}",
                        antes=f"{f.r1} + {f.r2}",
                        despues=f"{f.nuevo} = {fmt_frac(f.valor, 'Ω')}",
                        motivo="el mismo camino de corriente")
        else:
            traza.anade("FORMULATE", metodo,
                        f"paralelo {f.r1} // {f.r2}",
                        antes=f"{f.r1} // {f.r2}",
                        despues=f"{f.nuevo} = {fmt_frac(f.valor, 'Ω')}",
                        motivo="misma tensión en ambas")
    # el equivalente final cuelga de los terminales (si no, habría un nudo
    # flotante y el circuito sería inválido mucho antes de llegar aquí)
    pines = [fuente.pins["+"], fuente.pins["-"]]
    ultima = fusiones[-1]
    if set((ultima.x, ultima.y)) != set(pines):
        from academic_core.domain.engineering.mna.errors import (
            FloatingCircuitError,
        )
        raise FloatingCircuitError(
            "la reducción deja una rama colgada de los terminales: el "
            "circuito no está conectado")
    tensiones: dict[str, Fraction] = {}
    corrientes: dict[str, Fraction] = {}  # ref -> pin-orden (a→b de extremos)
    if fuente.type.upper() == "V":
        vs = a_fraccion(fuente.value, fuente.ref)
        tensiones[pines[1]] = Fraction(0)  # ancla: borne − a 0
        tensiones[pines[0]] = vs
        i_xy = vs / ultima.valor if ultima.x == pines[0] else -vs / ultima.valor
    else:
        im = a_fraccion(fuente.value, fuente.ref)  # Is entregada en +
        tensiones[pines[1]] = Fraction(0)
        tensiones[pines[0]] = im * ultima.valor
        i_xy = im if ultima.x == pines[0] else -im
        corrientes[fuente.ref.upper()] = -im  # convenio pin→pin
    corrientes[ultima.nuevo] = i_xy
    for f in reversed(fusiones):
        i_eq = corrientes[f.nuevo]
        if f.kind == "serie":
            a1, b1, v1 = extremos(f.r1)
            a2, b2, v2 = extremos(f.r2)
            # r1 va de x al medio, r2 del medio a y (salvo orientación)
            corrientes[f.r1] = i_eq if (a1, b1) == (f.x, f.medio) else -i_eq
            corrientes[f.r2] = i_eq if (a2, b2) == (f.medio, f.y) else -i_eq
            tensiones[f.medio] = tensiones[f.x] - i_eq * v1
            traza.anade("SOLVE", metodo, f"reparto serie en {f.medio}",
                        despues=f"V({f.medio}) = "
                                f"{fmt_frac(tensiones[f.medio], 'V')}",
                        motivo="misma corriente en serie")
        else:
            a1, b1, v1 = extremos(f.r1)
            a2, b2, v2 = extremos(f.r2)
            vramal = tensiones[f.x] - tensiones[f.y]
            i1 = vramal / v1 if (a1, b1) == (f.x, f.y) else -vramal / v1
            i2 = vramal / v2 if (a2, b2) == (f.x, f.y) else -vramal / v2
            corrientes[f.r1] = i1
            corrientes[f.r2] = i2
            traza.anade("SOLVE", metodo, f"reparto paralelo {f.nuevo}",
                        despues=f"I({f.r1}) = {fmt_frac(i1, 'A')}, "
                                f"I({f.r2}) = {fmt_frac(i2, 'A')}",
                        motivo="misma tensión en paralelo")
    # desplazamiento para que la referencia quede a 0 (exacto en Fraction)
    ref = halla_ref(circuito)
    if ref not in tensiones:
        raise InvarianteRota(
            f"la reducción no alcanzó la referencia {ref!r}")
    d = tensiones[ref]
    for nudo in list(tensiones):
        tensiones[nudo] -= d
    # solo componentes reales en la solución
    corrientes = {k: v for k, v in corrientes.items() if not k.startswith("REQ")}
    if fuente.type.upper() == "V":
        corrientes[fuente.ref.upper()] = _kcl_en(
            circuito, corrientes, pines[0])
    _comprueba_kcl(circuito, tensiones, corrientes, ref)
    return SolucionDC(tensiones=tensiones, corrientes={
        k.upper(): v for k, v in corrientes.items()}, metodo=metodo)


def _directa(circuito: Circuit, fuente, traza: Traza,
             metodo: str) -> SolucionDC:
    """Una sola R con la fuente: sin fusiones que deshacer."""
    r = next(c for c in circuito.components if c.type.upper() == "R")
    pines = [fuente.pins["+"], fuente.pins["-"]]
    redes = [r.pins["1"], r.pins["2"]]
    ref = halla_ref(circuito)
    tensiones = {ref: Fraction(0)}
    corrientes = {}
    rv = a_fraccion(r.value, r.ref)
    if fuente.type.upper() == "V":
        vs = a_fraccion(fuente.value, fuente.ref)
        tensiones[pines[0]] = vs
        tensiones[pines[1]] = Fraction(0)
        if set(redes) != set(pines):
            from academic_core.domain.engineering.mna.errors import (
                FloatingCircuitError,
            )
            raise FloatingCircuitError("fuente y R sin malla común")
        i = vs / rv if redes[0] == pines[0] else -vs / rv
        corrientes[r.ref.upper()] = i
        corrientes[fuente.ref.upper()] = -i if redes[0] == pines[0] else i
        traza.anade("SOLVE", metodo, f"malla única {fuente.ref}+{r.ref}",
                    despues=f"I = {fmt_frac(i, 'A')}",
                    motivo="una sola malla: Ohm directo")
    else:
        im = a_fraccion(fuente.value, fuente.ref)
        corrientes[fuente.ref.upper()] = -im
        if set(redes) != set(pines):
            from academic_core.domain.engineering.mna.errors import (
                FloatingCircuitError,
            )
            raise FloatingCircuitError("fuente y R sin par común")
        # la corriente sale por «+» y vuelve por «−» a través de R: V(+) − V(−) = I·R
        # sea cual sea el orden de los pines de R (antes se invertía con R al revés
        # y daba una diferencia de −2·I·R; auditoría 2026-10-17)
        v = im * rv
        tensiones[pines[0]] = v
        tensiones[pines[1]] = Fraction(0)
        corrientes[r.ref.upper()] = im if redes[0] == pines[0] else -im
        traza.anade("SOLVE", metodo, f"par único {fuente.ref}+{r.ref}",
                    despues=f"V = {fmt_frac(v, 'V')}",
                    motivo="un solo par: Ohm directo")
    d = tensiones[ref]
    for nudo in list(tensiones):
        tensiones[nudo] -= d
    return SolucionDC(corrientes={k.upper(): v for k, v in corrientes.items()},
                      tensiones=tensiones, metodo=metodo)


def _kcl_en(circuito: Circuit, corrientes: dict, nudo: str) -> Fraction:
    """Suma de corrientes que salen del nudo por resistencias conocidas."""
    total = Fraction(0)
    for c in circuito.components:
        if c.type.upper() != "R":
            continue
        redes = [c.pins["1"], c.pins["2"]]
        i = corrientes.get(c.ref.upper())
        if i is None:
            continue
        if redes[0] == nudo:
            total += i
        elif redes[1] == nudo:
            total -= i
    return -total


def _comprueba_kcl(circuito: Circuit, tensiones: dict, corrientes: dict,
                   ref: str) -> None:
    for nudo in circuito.nets:
        if nudo == ref:
            continue
        total = Fraction(0)
        for c in circuito.components:
            t = c.type.upper()
            if t == "R":
                redes = [c.pins["1"], c.pins["2"]]
            elif t in ("V", "I"):
                redes = [c.pins["+"], c.pins["-"]]
            else:
                continue
            i = corrientes.get(c.ref.upper())
            if i is None:
                continue
            if redes[0] == nudo:
                total += i
            elif redes[1] == nudo:
                total -= i
        if total != 0:
            raise InvarianteRota(
                f"la reducción no cuadra KCL en {nudo}: residuo {total}")


__all__ = ["aplicable", "coste", "ejecuta"]
