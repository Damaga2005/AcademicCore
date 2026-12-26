# SPDX-License-Identifier: MIT
"""CI-1 (M-SP/M-DIV): reducción serie/paralelo con vuelta atrás.

Solo redes de resistencias con UNA fuente (V o I): se combinan de dos en
dos (serie en nodos interiores de grado 2, paralelo entre el mismo par)
hasta una sola rama equivalente vista por la fuente, se resuelve el total
y se deshace el camino repartiendo. Cada combinación y cada reparto es un
paso; los paralelos se escriben con `//`, como en los exámenes.

La vuelta atrás fija el borne − de la fuente a 0 al empezar y **desplaza
todas las tensiones al final** para que la referencia quede a 0: con
fracciones exactas el desplazamiento no pierde nada. Al cerrar, KCL exacta
en todos los nodos; si no cuadra, se informa como error interno (nunca se
muestra una solución falsa).

Si la red no reduce del todo, el método no aplica y lo dice: eso va por
NODAL o MNA.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.invariantes import (
    InvarianteRota,
)
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac, halla_ref,
)
from academic_core.domain.circuits.circuits.pasos import Traza


@dataclass
class _Fusion:
    kind: str          # "serie" | "paralelo"
    nuevo: str         # REQ<n>
    r1: str
    r2: str
    medio: str         # nodo interior (serie) o "" (paralelo)
    x: str             # un extremo
    y: str             # otro extremo
    valor: Fraction    # ohmios


_ULTIMO_PLAN: tuple = (None, None)    # (clave, plan); se cambia de una vez (hilos)


def _plan_reduccion(circuito: Circuit):
    """Intenta reducir a una rama. Devuelve (fuente, fusiones) o None.

    `aplicable` y `ejecuta` lo piden seguidos para el mismo circuito: se
    recuerda el último plan por la **estructura** (ref, tipo, valor, pines de
    cada pieza), no por la identidad del objeto, así que un circuito
    cambiado entre medias no reutiliza un plan viejo. El plan no se modifica
    después (solo se lee)."""
    clave = tuple((c.ref, c.type, c.value, tuple(sorted(c.pins.items())))
                  for c in circuito.components)
    global _ULTIMO_PLAN
    previa, plan = _ULTIMO_PLAN
    if previa == clave:
        return plan
    plan = _calcula_plan(circuito)
    _ULTIMO_PLAN = (clave, plan)
    return plan


def _calcula_plan(circuito: Circuit):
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
    # 2026-11-12 (CI-6 §8.15): la adyacencia y los pares se mantienen al día
    # en vez de rehacerse en cada fusión (O(n²): 50 ms en 200 resistencias).
    # El orden es el mismo que al rehacerlos: cada lista sigue el orden de
    # `vivas` (lo que se borra conserva el orden relativo y lo nuevo va al
    # final), y se escoge el menor nodo serie y, si no hay, el menor par.
    adj: dict[str, list] = {}
    pares: dict[tuple, list] = {}
    for ref, (a, b, _v) in vivas.items():
        adj.setdefault(a, []).append((b, ref))
        adj.setdefault(b, []).append((a, ref))
        pares.setdefault(tuple(sorted((a, b))), []).append(ref)

    def es_serie(nudo: str) -> bool:
        lado = adj.get(nudo)
        return (nudo not in terminales and lado is not None and len(lado) == 2
                and lado[0][0] != lado[1][0])

    serie = {n for n in adj if es_serie(n)}
    paralelo = {k for k, refs in pares.items() if len(refs) >= 2}

    def quita(ref: str) -> None:
        a, b, _v = vivas.pop(ref)
        for x, y in ((a, b), (b, a)):
            lado = adj[x]
            lado.remove((y, ref))
            if not lado:
                del adj[x]
        k = tuple(sorted((a, b)))
        refs = pares[k]
        refs.remove(ref)
        if not refs:
            del pares[k]
        if len(refs) < 2:
            paralelo.discard(k)
        for x in (a, b):
            (serie.add if es_serie(x) else serie.discard)(x)

    def pon(ref: str, a: str, b: str, v: Fraction) -> None:
        vivas[ref] = (a, b, v)
        adj.setdefault(a, []).append((b, ref))
        adj.setdefault(b, []).append((a, ref))
        k = tuple(sorted((a, b)))
        pares.setdefault(k, []).append(ref)
        if len(pares[k]) >= 2:
            paralelo.add(k)
        for x in (a, b):
            (serie.add if es_serie(x) else serie.discard)(x)

    while len(vivas) > 1:
        if serie:
            nudo = min(serie)
            (a, r1), (b, r2) = adj[nudo]
            e1, e2 = vivas[r1], vivas[r2]
            quita(r1)
            quita(r2)
            total = e1[2] + e2[2]
            nombre = nueva()
            xa = e1[1] if e1[0] == nudo else e1[0]
            xb = e2[1] if e2[0] == nudo else e2[0]
            pon(nombre, xa, xb, total)
            fusiones.append(_Fusion("serie", nombre, r1, r2, nudo,
                                    xa, xb, total))
            continue
        if not paralelo:
            return None
        (a, b) = min(paralelo)
        r1, r2 = pares[(a, b)][0], pares[(a, b)][1]
        v1, v2 = vivas[r1], vivas[r2]
        quita(r1)
        quita(r2)
        total = v1[2] * v2[2] / (v1[2] + v2[2])
        nombre = nueva()
        pon(nombre, a, b, total)
        fusiones.append(_Fusion("paralelo", nombre, r1, r2, "", a,
                                b, total))
    return fuente, fusiones


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    plan = _plan_reduccion(circuito)
    if plan is None:
        return (False, "no reduce a una sola rama por serie-paralelo "
                       "(varias fuentes, otros elementos o topología no "
                       "reducible); va por NODAL o MNA")
    fuente, fusiones = plan
    if fusiones and {fusiones[-1].x, fusiones[-1].y} != {fuente.pins["+"], fuente.pins["-"]}:
        return (False, "las resistencias no cierran ningún camino entre los dos bornes de la fuente "
                       "(por ella no circula corriente): no hay equivalente que calcular")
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
    por_nombre = {g.nuevo: g for g in fusiones}   # antes, búsqueda lineal

    def extremos(ref: str):
        if ref in por_ref and por_ref[ref] is not None:
            c = por_ref[ref]
            return c.pins["1"], c.pins["2"], a_fraccion(c.value, c.ref)
        g = por_nombre[ref]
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
    # el equivalente final cuelga de los terminales (si no, habría un nodo
    # flotante y el circuito sería inválido mucho antes de llegar aquí)
    pines = [fuente.pins["+"], fuente.pins["-"]]
    ultima = fusiones[-1]
    if set((ultima.x, ultima.y)) != set(pines):
        from academic_core.domain.circuits.mna.errors import (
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
            comun = [n for n in redes if n in pines]
            if len(comun) != 1 or redes[0] == redes[1]:
                from academic_core.domain.circuits.mna.errors import (
                    FloatingCircuitError,
                )
                raise FloatingCircuitError("fuente y R sin malla común")
            # la otra punta de R queda al aire (p. ej. tras abrir un condensador): no hay camino
            # cerrado, I = 0 y toda la R está a la tensión del nodo que toca (CI-5)
            suelto = redes[1] if redes[0] == comun[0] else redes[0]
            tensiones[suelto] = tensiones[comun[0]]
            corrientes[r.ref.upper()] = corrientes[fuente.ref.upper()] = Fraction(0)
            traza.anade("SOLVE", metodo, f"{r.ref} queda abierta en {suelto}",
                        despues="I = 0 A",
                        motivo=f"sin camino cerrado no circula corriente: {r.ref} no pierde "
                               f"tensión y {suelto} queda a la de {comun[0]}")
            d = tensiones[ref]
            return SolucionDC(corrientes=corrientes, metodo=metodo,
                              tensiones={n: v - d for n, v in tensiones.items()})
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
            from academic_core.domain.circuits.mna.errors import (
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
    """Suma de corrientes que salen del nodo por resistencias conocidas."""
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
    """KCL exacta en cada nodo salvo la referencia.

    2026-11-12 (CI-6 §8.15): una sola pasada por los componentes (antes,
    todos los componentes por cada nodo); con fracciones exactas el orden de
    la suma no cambia el residuo."""
    from academic_core.domain.circuits.circuits.invariantes import SumaExacta
    # sumas exactas por denominador (misma fracción que sumar en `Fraction`)
    total: dict[str, SumaExacta] = {n: SumaExacta() for n in circuito.nets}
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
        total[redes[0]].anade(i)
        if redes[1] != redes[0]:      # como antes: un lazo propio solo suma
            total[redes[1]].anade(-1, i)
    for nudo in circuito.nets:
        if nudo == ref:
            continue
        residuo = total[nudo].valor()
        if residuo != 0:
            raise InvarianteRota(
                f"la reducción no cuadra KCL en {nudo}: residuo {residuo}")


__all__ = ["aplicable", "coste", "ejecuta"]
