# SPDX-License-Identifier: MIT
"""CI-2 (§4.6): diodos a tramos sin enumerar estados — complementariedad lineal.

`tramos.solve_piecewise` enumera los estados hasta 8 diodos o 256
combinaciones: es exhaustivo (dice si hay más de un estado consistente). Por
encima, en vez de rehusar, el punto se busca aquí como un **problema de
complementariedad lineal** (LCP) exacto, con `Fraction`:

Cada diodo es un par complementario `(i, w)` con `i ≥ 0`, `w ≥ 0`, `i·w = 0`:

* sentido directo: `i` = corriente A→K, `w = Vγ + Rs·i − v_AK` (holgura bajo Vγ);
* el Zener añade el inverso: `i` = corriente K→A, `w = Vz + Rs·i + v_AK` (con
  `Rs`, desde el 2026-11-08, la misma resistencia en los dos sentidos).

**Formulación por pivote principal desde un estado resoluble `S`.** En `S`, cada
par activo (ON o BRK) es una fuente de tensión de valor `Vγ − w` (o `Vz − w`) y
su incógnita libre es `w`; cada par inactivo es una fuente de corriente de valor
`i` y su incógnita libre es `i`. El circuito de `S` es lineal en esas libres
`u`, así que lo dependiente `y` (la `i` de los activos y la `w` de los
inactivos) es `y = q + M·u`, con `q` y cada columna de `M` medidos con el DC
exacto sellado (`resolver_dc`, `n + 1` resoluciones de la misma topología). Es
un LCP en `(u, y)`, que se resuelve por **Lemke** con regla lexicográfica (no
cicla). `S` se elige con un bosque de diodos ON que ata a masa los nodos que solo
llegan a ella por diodos (si no, el circuito de `S` flota).

**Segundo camino (falla cerrado).** El estado que sale de Lemke se **vuelve a
comprobar** con el comprobador de siempre (`tramos._prueba_mixto`: circuito
equivalente nuevo, DC sellado, condiciones ON/OFF/BRK con los números). Si no
cuadra, no se muestra.

**Lo que se sabe y lo que no.**

* Si la parte simétrica de `M` es **definida positiva**, `M` es una matriz P y el
  **punto** (corrientes de los diodos y holguras) es **único**
  (`unicidad = "probada"`). La etiqueta puede no serlo en la frontera: un diodo
  con `i = 0` y `v = Vγ` a la vez cuadra como ON y como OFF, y la enumeración
  los cuenta como dos estados consistentes del mismo punto.
* Si no (diodos en paralelo, Zener: sus dos pares son opuestos), Lemke da **un**
  estado consistente y la unicidad **no se comprueba** (`"no_comprobada"`): la
  enumeración, que la decide, solo llega a 256 combinaciones.
* Si Lemke acaba en un rayo y la parte simétrica de `M` es semidefinida
  positiva, el LCP no tiene solución (Lemke es completo para matrices
  copositivas-plus): `ModeloInconsistente`. Si no es semidefinida (fuentes
  dependientes), no hay prueba: `tramos` pasa entonces a la enumeración
  exhaustiva (2026-11-08; antes se rehusaba), igual que si ningún estado base
  resuelve o el punto no pasa la comprobación.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.mna.errors import UnsupportedElementError
from academic_core.domain.circuits.units import Quantity, parse_unit

_CERO = Fraction(0)
_UNO = Fraction(1)
#: tipos que dan camino DC entre sus pines (para elegir el estado base)
_CONDUCEN = ("R", "V", "L", "E", "H")


@dataclass(frozen=True)
class Par:
    """Un par complementario: diodo `ref`, sentido `"F"` (A→K) o `"R"` (K→A)."""

    ref: str
    sentido: str


def pares_de(modelos: dict) -> list:
    out = []
    for r in sorted(modelos):
        out.append(Par(r, "F"))
        if modelos[r].kind == "ZENER":
            out.append(Par(r, "R"))
    return out


def _qty(x: Fraction, unidad: str) -> Quantity:
    from academic_core.domain.circuits.circuits.contrato import con_precision
    with con_precision():
        return Quantity(Decimal(x.numerator) / Decimal(x.denominator), parse_unit(unidad))


def _vgamma(mod) -> Fraction:
    return _CERO if mod.kind == "IDEAL" else mod.vgamma


def _activos_de(estado: dict, pares: list) -> set:
    return {p for p in pares
            if (p.sentido == "F" and estado[p.ref] == "ON")
            or (p.sentido == "R" and estado[p.ref] == "BRK")}


def _circuito_base(circuito: Circuit, modelos: dict, activos: set, u: dict):
    """El lineal del estado base con las libres `u` puestas; y las sustitutas."""
    copia = Circuit(f"{circuito.name} [LCP]")
    usados = {c.ref.upper() for c in circuito.components}
    nets = set(circuito.nets)

    def nuevo(letra):
        k = 9500
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"

    sust = {}
    for c in circuito.components:
        r = c.ref.upper()
        if r not in modelos:
            copia.add(c)
            continue
        mod = modelos[r]
        a, k = c.pins["A"], c.pins["K"]
        for sentido in (("F", "R") if mod.kind == "ZENER" else ("F",)):
            p = Par(r, sentido)
            val = u.get(p, _CERO)
            if p in activos:
                v = nuevo("V")
                if sentido == "F":
                    if mod.rs:
                        m = f"{r}_LCP"
                        while m in nets:
                            m += "_"
                        nets.add(m)
                        copia.add(Component(v, "V", _qty(_vgamma(mod) - val, "V"),
                                            {"+": a, "-": m}))
                        copia.add(Component(nuevo("R"), "R", _qty(mod.rs, "ohm"),
                                            {"1": m, "2": k}))
                    else:
                        copia.add(Component(v, "V", _qty(_vgamma(mod) - val, "V"),
                                            {"+": a, "-": k}))
                elif mod.rs:
                    # ruptura con Rs (2026-11-08): V(K) − V(A) = Vz + Rs·i(K→A)
                    m = f"{r}_LCPR"
                    while m in nets:
                        m += "_"
                    nets.add(m)
                    copia.add(Component(v, "V", _qty(mod.vz - val, "V"),
                                        {"+": k, "-": m}))
                    copia.add(Component(nuevo("R"), "R", _qty(mod.rs, "ohm"),
                                        {"1": m, "2": a}))
                else:
                    copia.add(Component(v, "V", _qty(mod.vz - val, "V"),
                                        {"+": k, "-": a}))
                sust[p] = v
            else:
                # I inyecta en su +: la corriente A→K del diodo entra en K
                pins = {"+": k, "-": a} if sentido == "F" else {"+": a, "-": k}
                copia.add(Component(nuevo("I"), "I", _qty(val, "A"), pins))
    copia.nets.update(circuito.nets)
    return copia, sust


def _dependientes(circuito, modelos, activos, pares, u) -> list:
    """`y` (i de los activos, w de los inactivos) con las libres `u`."""
    equiv, sust = _circuito_base(circuito, modelos, activos, u)
    sol = resolver_dc(equiv).solucion
    pins = {c.ref.upper(): (c.pins["A"], c.pins["K"])
            for c in circuito.components if c.ref.upper() in modelos}
    y = []
    for p in pares:
        mod = modelos[p.ref]
        if p in activos:
            y.append(Fraction(sol.corrientes[sust[p]]))
            continue
        a, k = pins[p.ref]
        v = Fraction(sol.tensiones[a]) - Fraction(sol.tensiones[k])
        if p.sentido == "F":
            y.append(_vgamma(mod) + mod.rs * u.get(p, _CERO) - v)
        else:
            y.append(mod.vz + mod.rs * u.get(p, _CERO) + v)
    return y


def estado_base(circuito: Circuit, modelos: dict) -> dict:
    """ON los diodos de un bosque que ata a masa lo que solo llega por diodos.

    Con todos los diodos como fuentes de corriente, un nodo que solo toca diodos
    (o fuentes de corriente y condensadores) flota y el DC no resuelve. Se unen
    los nodos por los elementos que conducen en DC y, en orden, se pone ON cada
    diodo que une dos componentes distintas (nunca cierra un lazo de fuentes).
    """
    padre: dict = {}

    def raiz(x):
        padre.setdefault(x, x)
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for c in circuito.components:
        if c.type.upper() in _CONDUCEN or (c.type.upper() not in ("D", "I", "C", "G", "F")):
            ps = list(c.pins.values())
            for x in ps[1:]:
                padre[raiz(x)] = raiz(ps[0])
    estado = {}
    for c in sorted((c for c in circuito.components if c.ref.upper() in modelos),
                    key=lambda c: c.ref.upper()):
        a, k = raiz(c.pins["A"]), raiz(c.pins["K"])
        if a != k:
            padre[a] = k
            estado[c.ref.upper()] = "ON"
        else:
            estado[c.ref.upper()] = "OFF"
    return estado


def _lemke(q: list, M: list, tope: int):
    """`w = q + M z`, `w, z ≥ 0`, `wᵀz = 0` por Lemke lexicográfico.

    Devuelve `z` o `None` si acaba en un rayo. Tablero `[I | −M | −e | q]`.
    """
    n = len(q)
    if all(x >= 0 for x in q):
        return [_CERO] * n
    ancho = 2 * n + 1
    T = [[(_UNO if j == i else _CERO) for j in range(n)]
         + [-M[i][j] for j in range(n)] + [-_UNO] + [q[i]] for i in range(n)]
    base = list(range(n))  # w_i básicas

    def pivota(r, col):
        piv = T[r][col]
        T[r] = [x / piv for x in T[r]]
        for i in range(n):
            if i != r and T[i][col] != 0:
                f = T[i][col]
                T[i] = [a - f * b for a, b in zip(T[i], T[r])]
        base[r] = col

    def lexico(i, col):
        return [T[i][ancho] / T[i][col]] + [T[i][j] / T[i][col] for j in range(n)]

    # z0 entra; sale la fila lexicográficamente mínima de [q | I]: q más
    # negativo y, en empate, la que deja las demás filas lexico-positivas
    col = 2 * n
    r = min(range(n), key=lambda i: [T[i][ancho]] + [T[i][j] for j in range(n)])
    pivota(r, col)
    fuera = r  # w_r ha salido: entra su complementaria z_r
    for _ in range(tope):
        col = fuera + n if fuera < n else fuera - n
        filas = [i for i in range(n) if T[i][col] > 0]
        if not filas:
            return None
        r = min(filas, key=lambda i: lexico(i, col))
        sale_var = base[r]
        pivota(r, col)
        if sale_var == 2 * n:
            z = [_CERO] * n
            for i, b in enumerate(base):
                if n <= b < 2 * n:
                    z[b - n] = T[i][ancho]
            return z
        fuera = sale_var
    raise UnsupportedElementError(
        f"Lemke no termina en {tope} pivotes: sin estado (no se adivina)")


def _semidefinida(S: list, estricta: bool) -> bool:
    """`S` simétrica: ¿(semi)definida positiva? LDLᵀ exacto con pivotes en 0."""
    n = len(S)
    A = [list(f) for f in S]
    for k in range(n):
        p = A[k][k]
        if p < 0 or (estricta and p == 0):
            return False
        if p == 0:
            if any(A[k][j] != 0 for j in range(k + 1, n)):
                return False
            continue
        for i in range(k + 1, n):
            f = A[i][k] / p
            if f:
                for j in range(k, n):
                    A[i][j] -= f * A[k][j]
    return True


def plantea(circuito: Circuit, modelos: dict) -> tuple:
    """`(S, activos, pares, q, M)`: el LCP `y = q + M·u` desde un estado base `S`."""
    pares = pares_de(modelos)
    n = len(pares)
    candidatos = [estado_base(circuito, modelos),
                  {r: "ON" for r in modelos}, {r: "OFF" for r in modelos}]
    S = q = None
    for cand in candidatos:
        activos = _activos_de(cand, pares)
        try:
            q = _dependientes(circuito, modelos, activos, pares, {})
        except Exception:  # noqa: BLE001, S112 - se prueba el siguiente candidato
            continue
        S = cand
        break
    if S is None:
        raise UnsupportedElementError(
            "ningún estado base resuelve en DC (bosque de diodos ON, todos ON, "
            "todos OFF): sin LCP que plantear")
    M = [[_CERO] * n for _ in range(n)]
    for j, p in enumerate(pares):
        y = _dependientes(circuito, modelos, activos, pares, {p: _UNO})
        for i in range(n):
            M[i][j] = y[i] - q[i]
    return S, activos, pares, q, M


def estados_lcp(circuito: Circuit, modelos: dict) -> list:
    """Todos los estados consistentes, por el LCP enumerado (para contrastar)."""
    _S, activos, pares, q, M = plantea(circuito, modelos)
    return enumera_estados(q, M, modelos, pares, activos)[0]


def resuelve_lcp(circuito: Circuit, modelos: dict, traza: Traza) -> tuple:
    """`(etiquetas, unicidad)` del punto de Lemke, sin comprobar aún.

    Varias etiquetas solo si hay pares en la frontera (`i = 0` y `w = 0`): es el
    mismo punto, y se prueba primero la del estado base."""
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente
    S, activos, pares, q, M = plantea(circuito, modelos)
    n = len(pares)
    traza.anade("FORMULATE", "TRAMOS", f"LCP de {n} pares complementarios",
                antes=f"{len(modelos)} diodos: más de lo que se enumera",
                despues=f"y = q + M·u desde el estado base {_fmt(S)}",
                motivo=f"{n + 1} DC exactos de la misma topología dan q y M")
    sim = [[(M[i][j] + M[j][i]) / 2 for j in range(n)] for i in range(n)]
    z = _lemke(q, M, tope=50 * n + 200)
    if z is None:
        if _semidefinida(sim, estricta=False):
            raise ModeloInconsistente(
                "Lemke acaba en un rayo con M semidefinida positiva: ningún "
                "estado a tramos cuadra (prueba un modelo con Rs)", ())
        raise UnsupportedElementError(
            "Lemke acaba en un rayo y M no es semidefinida (dependientes): sin "
            "prueba de que no haya estado; no se adivina")
    y = [q[i] + sum(M[i][j] * z[j] for j in range(n)) for i in range(n)]
    corriente, holgura = {}, {}
    for p, zi, yi in zip(pares, z, y):
        corriente[p], holgura[p] = (yi, zi) if p in activos else (zi, yi)

    def etiqueta(frontera_activa: bool) -> dict:
        """ON/BRK si conduce; en la frontera (i = 0 y w = 0) cuadran las dos
        etiquetas: `frontera_activa` elige la del estado base (que resuelve)."""
        def on(p):
            if corriente[p] > 0:
                return True
            return frontera_activa and holgura[p] == 0 and p in activos
        est = {}
        for r, mod in modelos.items():
            if on(Par(r, "F")):
                est[r] = "ON"
            elif mod.kind == "ZENER" and on(Par(r, "R")):
                est[r] = "BRK"
            else:
                est[r] = "OFF"
        return est

    candidatos = [etiqueta(True)]
    if etiqueta(False) != candidatos[0]:
        candidatos.append(etiqueta(False))
    estado = candidatos[0]
    if _semidefinida(sim, estricta=True):
        traza.anade("SOLVE", "TRAMOS", "Lemke (lexicográfico, exacto)",
                    despues=_fmt(estado),
                    motivo="M con parte simétrica definida positiva: matriz P, el "
                           "estado es único")
        return candidatos, "probada", 0
    # (séptima ronda) antes: "no_comprobada". Ahora se enumeran todos los estados
    # consistentes del LCP, con poda por programación lineal exacta
    todos, nodos, indet = enumera_estados(q, M, modelos, pares, activos)
    traza.anade("SOLVE", "TRAMOS", "Lemke (lexicográfico, exacto)",
                despues=_fmt(estado),
                motivo=f"M no es definida positiva: se enumeran los estados del LCP "
                       f"con poda por LP exacta ({nodos} nodos): {len(todos)} "
                       f"consistente(s)" + (f" y {indet} más con el reparto de "
                                            f"corriente indeterminado (no cuentan, "
                                            f"como en la enumeración)" if indet else ""))
    if not any(c in todos for c in candidatos):  # pragma: no cover - falla cerrado
        raise UnsupportedElementError(
            "el estado de Lemke no está entre los que enumera el LCP: no se muestra")
    return candidatos, "enumerada", len(todos) - 1


def enumera_estados(q: list, M: list, modelos: dict, pares: list, activos: set):
    """Todos los estados (ON/OFF, y BRK en el Zener) para los que el LCP
    `y = q + M·u ≥ 0, u ≥ 0` tiene una solución con los ceros del estado (séptima
    ronda). Por ramas, diodo a diodo: una rama sin solución (LP exacto, fase 1 del
    símplex con la regla de Bland) se poda. `(estados, nodos visitados)`.

    El ON de un par fija su holgura `w = 0`; el OFF, su corriente `i = 0`. En el
    estado base, la libre `u` es `w` si el par es activo e `i` si no lo es."""
    indice = {p: k for k, p in enumerate(pares)}

    def ceros(r, e):
        out = []
        for p in pares:
            if p.ref != r:
                continue
            conduce = (p.sentido == "F" and e == "ON") or (p.sentido == "R" and e == "BRK")
            # conduce: w = 0; si no: i = 0
            cero_es_u = (p in activos) == conduce
            out.append((indice[p], "u" if cero_es_u else "y"))
        return out

    nombres = sorted(modelos)
    opciones = {r: ("ON", "OFF", "BRK") if modelos[r].kind == "ZENER" else ("ON", "OFF")
                for r in nombres}
    hallados, indeterminados, nodos = [], [], 0

    eps = _EPS * _escala(q, M)

    def cumple(punto, fijos):
        """¿El punto del padre ya cumple los ceros nuevos? (entonces no hace
        falta otro LP: el punto lo prueba)"""
        if punto is None:
            return False
        u = punto
        for i, que in fijos.items():
            if "u" in que and abs(u[i]) > eps:
                return False
            if "y" in que and abs(q[i] + sum(M[i][j] * u[j] for j in range(len(u)))) > eps:
                return False
        return True

    def rama(k, fijos, est, punto=None):
        nonlocal nodos
        nodos += 1
        if not cumple(punto, fijos):
            punto = _factible(q, M, fijos, punto=True)
            if punto is None:
                return
        if k == len(nombres):
            # como la enumeración: un estado cuyo circuito no tiene solución única
            # (dos fuentes ideales en paralelo: reparto indeterminado) no cuenta
            if _regular(M, fijos):
                hallados.append(dict(est))
            else:
                indeterminados.append(dict(est))
            return
        r = nombres[k]
        for e in opciones[r]:
            nuevos = dict(fijos)
            for i, que in ceros(r, e):     # cada par es de un solo diodo
                nuevos[i] = que
            est[r] = e
            rama(k + 1, nuevos, est, punto)
            del est[r]

    rama(0, {}, {})
    return hallados, nodos, len(indeterminados)


#: los q y M salen de DC redondeados a 28 cifras: en la frontera (i = 0 y w = 0
#: a la vez) un LP exacto sobre ellos falla por 10⁻²⁸. Holgura relativa:
_EPS = Fraction(1, 10 ** 22)


def _escala(q: list, M: list) -> Fraction:
    return max([_UNO] + [abs(v) for v in q] + [abs(v) for fila in M for v in fila])


def _regular(M: list, fijos: dict) -> bool:
    """¿Tiene `y − M·u = q` solución única en las libres de un estado completo?
    (una libre por par: `u_j` si `y_j = 0`, `y_j` si `u_j = 0`). Gauss exacto con
    pivote máximo; un pivote ≤ ε·escala cuenta como cero (datos a 28 cifras)."""
    n = len(M)
    A = [[(-M[i][j] if fijos[j] == "y" else (_UNO if i == j else _CERO)) for j in range(n)]
         for i in range(n)]
    tol = _EPS * _escala([], M)
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(A[i][k]))
        if abs(A[piv][k]) <= tol:
            return False
        A[k], A[piv] = A[piv], A[k]
        for i in range(k + 1, n):
            if A[i][k]:
                f = A[i][k] / A[k][k]
                for j in range(k, n):
                    A[i][j] -= f * A[k][j]
    return True


def _factible(q: list, M: list, fijos: dict, punto: bool = False):
    """¿Hay `u ≥ 0` con `y = q + M·u ≥ 0` y `u_i = 0` / `y_i = 0` donde `fijos`
    lo dice, a `ε·escala` (los datos vienen de DC a 28 cifras)? Fase 1 del símplex
    en `Fraction` con la regla de Bland, sobre `u' = u + ε ≥ 0`."""
    n = len(q)
    eps = _EPS * _escala(q, M)
    # filas (coeficientes en u', sentido, lado derecho); y = q − ε·M·1 + M·u'
    q2 = [q[i] - eps * sum(M[i]) for i in range(n)]
    filas = []
    for i in range(n):
        if "y" in fijos.get(i, ""):
            filas.append((M[i], ">=", -q2[i] - eps))
            filas.append((M[i], "<=", -q2[i] + eps))
        else:
            filas.append((M[i], ">=", -q2[i] - eps))
    for j in range(n):
        if "u" in fijos.get(j, ""):
            filas.append(([_UNO if k == j else _CERO for k in range(n)], "<=", 2 * eps))
    m = len(filas)
    # a·u' ∓ s = b con s ≥ 0; b ≥ 0 cambiando el signo de la fila
    A, b = [], []
    for k, (a, sentido, bi) in enumerate(filas):
        h = [_CERO] * m
        h[k] = -_UNO if sentido == ">=" else _UNO
        r = list(a) + h
        if bi < 0:
            r, bi = [-v for v in r], -bi
        A.append(r)
        b.append(bi)
    nv = n + m
    T = [A[i] + [_UNO if j == i else _CERO for j in range(m)] + [b[i]] for i in range(m)]
    base = [nv + i for i in range(m)]
    ancho = nv + m
    coste = [-sum(T[i][j] for i in range(m)) for j in range(nv)] + [_CERO] * m \
        + [-sum(b)]
    while True:
        entra = next((j for j in range(ancho) if coste[j] < 0), None)
        if entra is None:
            break
        sale, mejor = None, None
        for i in range(m):
            a = T[i][entra]
            if a > 0:
                razon = T[i][-1] / a
                if mejor is None or razon < mejor or (razon == mejor and base[i] < base[sale]):
                    sale, mejor = i, razon
        if sale is None:  # pragma: no cover - la fase 1 está acotada
            break
        piv = T[sale][entra]
        T[sale] = [v / piv for v in T[sale]]
        for i in range(m):
            if i != sale and T[i][entra] != 0:
                f = T[i][entra]
                T[i] = [a - f * c for a, c in zip(T[i], T[sale])]
        if coste[entra] != 0:
            f = coste[entra]
            coste = [a - f * c for a, c in zip(coste, T[sale])]
        base[sale] = entra
    if not punto:
        return coste[-1] == 0
    if coste[-1] != 0:
        return None
    up = [_CERO] * n
    for i, j in enumerate(base):
        if j < n:
            up[j] = T[i][-1]
    return [v - eps for v in up]          # u = u' − ε


def _fmt(est: dict) -> str:
    return ",".join(f"{r}={e}" for r, e in sorted(est.items()))


__all__ = ["Par", "enumera_estados", "estado_base", "pares_de", "resuelve_lcp"]
