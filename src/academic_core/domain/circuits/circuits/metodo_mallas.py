# SPDX-License-Identifier: MIT
"""CI-1 (M-MESH): corrientes de malla sobre ciclos fundamentales.

Las mallas son los ciclos fundamentales de un árbol determinista (BFS
desde la referencia con refs ordenadas), no necesariamente las ventanas
de un dibujo plano: cualquier base de ciclos vale para mallas, la
planaridad solo decide cuáles dibujaría un alumno. Se dice en la traza.

Solo R y V (sin fuentes de corriente: harían falta supermallas; van por
NODAL o MNA). Cada malla aporta su KVL; se resuelve con el Gauss de CI-0.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.metodo_comun import (
    SolucionDC, a_fraccion, fmt_frac, halla_ref, resuelve_sistema,
)
from academic_core.domain.circuits.circuits.pasos import Traza


def aplicable(circuito: Circuit, perfil) -> tuple[bool, str]:
    if perfil.dependientes or perfil.opamps or perfil.trafos:
        return (False, "con dependientes, op-amp o trafo no hay mallas "
                       "clásicas; va por MNA")
    if perfil.refs_i:
        return (False, "con fuente de corriente haría falta supermalla; "
                       "va por NODAL o MNA")
    if perfil.reactivos or perfil.nolineales:
        return False, "no es lineal DC"
    if perfil.n_mallas == 0:
        return False, "sin lazos: no hay mallas que plantear"
    return True, ("ciclos fundamentales del árbol (válidos siempre; las "
                  "ventanas planas son un caso particular)")


def coste(perfil) -> int:
    return perfil.n_mallas


def _arbol_y_mallas(circuito: Circuit, ref: str):
    """BFS determinista + una malla orientada por cada cuerda.

    Devuelve [(ramas...)] donde cada malla es [(ref_comp, dir)] con dir=+1
    si el recorrido va en pin-orden (1→2 / +→−).
    """
    por_ref = {c.ref.upper(): c for c in circuito.components}
    adj: dict[str, list] = {}
    for c in circuito.components:
        if c.type.upper() not in ("R", "V"):
            continue
        a, b = _extremos(c)
        adj.setdefault(a, []).append((b, c.ref.upper()))
        adj.setdefault(b, []).append((a, c.ref.upper()))
    for nudo in adj:
        adj[nudo].sort()
    padre: dict[str, tuple] = {ref: None}  # nudo -> (padre, ref_comp)
    cola = [ref]
    en_arbol: set[str] = set()
    while cola:
        nudo = cola.pop(0)
        for vec, r in adj.get(nudo, []):
            if vec not in padre:
                padre[vec] = (nudo, r)
                en_arbol.add(r)
                cola.append(vec)
    mallas = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        if c.type.upper() not in ("R", "V"):
            continue
        if c.ref.upper() in en_arbol:
            continue
        a, b = _extremos(c)
        if a not in padre or b not in padre:
            from academic_core.domain.circuits.mna.errors import (
                FloatingCircuitError,
            )
            raise FloatingCircuitError(
                f"la rama {c.ref} no alcanza la referencia")
        # camino en el árbol de a a b + la cuerda b→a
        sube_a, sube_b = [a], [b]
        while sube_a[-1] != ref:
            sube_a.append(padre[sube_a[-1]][0])
        while sube_b[-1] != ref:
            sube_b.append(padre[sube_b[-1]][0])
        # ancestro común más profundo
        set_b = set(sube_b)
        lca = next(x for x in sube_a if x in set_b)
        camino = sube_a[:sube_a.index(lca) + 1]
        baja = sube_b[:sube_b.index(lca)]
        baja.reverse()
        camino += baja
        # orienta cada tramo
        tramos = []
        nodos = camino + [a]  # cierra: ...b → a por la cuerda
        ultimo = len(nodos) - 2
        for i, (x, y) in enumerate(zip(nodos, nodos[1:])):
            # Solo el último tramo es la cuerda. Si una rama del árbol une los
            # mismos dos nudos (fuente con R en paralelo), comparar extremos
            # cogía la cuerda dos veces y la malla salía mal.
            if i == ultimo:
                r = c.ref.upper()
                d = 1 if (_extremos(c) == (x, y)) else -1
            else:
                r = _rama_arbol(x, y, padre)
                comp = por_ref[r]
                d = 1 if (_extremos(comp) == (x, y)) else -1
            tramos.append((r, d))
        mallas.append(tramos)
    return mallas


def _rama_arbol(x: str, y: str, padre: dict) -> str:
    if y in padre and padre[y] is not None and padre[y][0] == x:
        return padre[y][1]
    if x in padre and padre[x] is not None and padre[x][0] == y:
        return padre[x][1]
    raise AssertionError(f"tramo {x}→{y} fuera del árbol")


def _extremos(c):
    t = c.type.upper()
    if t in ("V",):
        return c.pins["+"], c.pins["-"]
    return c.pins["1"], c.pins["2"]


def ejecuta(circuito: Circuit, perfil, traza: Traza,
             metodo: str = "MALLAS") -> SolucionDC:
    ref = halla_ref(circuito)
    por_ref = {c.ref.upper(): c for c in circuito.components}
    mallas = _arbol_y_mallas(circuito, ref)
    m = len(mallas)
    a = [[Fraction(0)] * m for _ in range(m)]
    b = [Fraction(0)] * m
    for k, tramos in enumerate(mallas):
        partes = []
        for (r, d) in tramos:
            c = por_ref[r]
            if c.type.upper() == "R":
                val = a_fraccion(c.value, c.ref)
                a[k][k] += val
                for j, otros in enumerate(mallas):
                    if j == k:
                        continue
                    for (r2, d2) in otros:
                        if r2 == r:
                            # mismo sentido → +R (las corrientes se suman);
                            # opuesto → −R
                            a[k][j] += d * d2 * val
                            break
                partes.append(f"{d:+}·I{r}·{c.ref}")
            else:
                vs = a_fraccion(c.value, c.ref)
                # recorrido +→−: caída +Vs; al revés: −Vs
                b[k] -= d * vs
                partes.append(f"{d:+}·{c.ref}({fmt_frac(vs, 'V')})")
        traza.anade("FORMULATE", metodo, f"KVL malla {k + 1}",
                    antes="Σ caídas = 0",
                    despues=" + ".join(partes) + " = 0",
                    motivo="malla fundamental del árbol")
    x = resuelve_sistema(a, b, "mallas")
    traza.anade("SOLVE", metodo, f"{m} corrientes de malla por Gauss exacto",
                motivo="sistema lineal determinado")
    # a corrientes de rama: cada rama suma sus mallas con signo
    corrientes: dict[str, Fraction] = {}
    for c in circuito.components:
        if c.type.upper() not in ("R", "V"):
            continue
        total = Fraction(0)
        for j, otros in enumerate(mallas):
            for (r2, d2) in otros:
                if r2 == c.ref.upper():
                    total += d2 * x[j]
                    break
        corrientes[c.ref.upper()] = total
    # a tensiones de nudo: integra desde ref por el árbol
    tensiones = {ref: Fraction(0)}
    Pad = _padres(circuito, ref)
    orden = [ref]
    for nudo in orden:
        for vec, r, d_pin in Pad.get(nudo, []):
            if vec in tensiones:
                continue
            i = corrientes[r]
            c = por_ref[r]
            if c.type.upper() == "R":
                v = a_fraccion(c.value, c.ref)
                # nudo→vec en dirección d_pin (± pin-orden): cae d_pin·i·R
                tensiones[vec] = tensiones[nudo] - d_pin * i * v
            else:
                vs = a_fraccion(c.value, c.ref)
                tensiones[vec] = tensiones[nudo] - d_pin * vs
            orden.append(vec)
    return SolucionDC(tensiones=tensiones, corrientes=corrientes,
                      metodo=metodo)


def _padres(circuito: Circuit, ref: str):
    """Adyacencia con dirección pin-orden: nudo -> [(vecino, ref, d)] con
    d=+1 si pin-orden va nudo→vecino."""
    adj: dict[str, list] = {}
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        if c.type.upper() not in ("R", "V"):
            continue
        a, b = _extremos(c)
        adj.setdefault(a, []).append((b, c.ref.upper(), 1))
        adj.setdefault(b, []).append((a, c.ref.upper(), -1))
    return adj


__all__ = ["aplicable", "coste", "ejecuta"]
