# SPDX-License-Identifier: MIT
"""DL-9: la prueba formal de **todas** las instancias con un SAT CDCL escrito aquí.

``test_dl9_formal_sat`` usa el DPLL de sympy (código de terceros), que no pasa de 8 bits
(se queda sin memoria con un sumador de 16). Aquí el mismo *miter* Tseitin
(:class:`test_dl9_formal_sat.Tseitin`, construido con las funciones de la prueba BDD) se
resuelve con :func:`resolver`, un CDCL mínimo (literales vigilados, aprendizaje 1UIP,
actividad VSIDS, reinicios de Luby) escrito desde cero, sin código común con el BDD del
repositorio ni con el segundo BDD. Insatisfacible = equivalentes.

El propio resolvedor se contrasta: contra la fuerza bruta (3000 fórmulas al azar de hasta 8
variables), contra el DPLL de sympy (300 fórmulas 3-SAT de 40 variables en la transición de
fase), con el palomar (insatisfacible) y con mutantes grandes cuyo modelo se comprueba
simulando el circuito (un modelo que no fuera contraejemplo de verdad haría fallar la prueba).

Límite: lo común a los tres demostradores es la especificación por palabras de
``test_dl9_formal`` (contrastada con enteros en ``test_la_biblioteca_de_la_prueba``). Las
instancias del grupo exhaustivo (multiplicadores, divisor…) no están aquí: se simulan enteras.
"""

from __future__ import annotations

import heapq
import random

import pytest
import test_dl9_formal as F
import test_dl9_formal_sat as S

from academic_core.domain.digital import msi as M


NO_SE = "no decidido"


def _luby(i):
    k = 1
    while (1 << k) - 1 < i:
        k += 1
    while (1 << k) - 1 != i:
        i -= (1 << (k - 1)) - 1
        k = 1
        while (1 << k) - 1 < i:
            k += 1
    return 1 << (k - 1)


def resolver(clausulas, nvars, max_conflictos=None):
    """Modelo {var: bool}, ``None`` (insatisfacible) o ``NO_SE`` si pasa de
    ``max_conflictos`` conflictos sin decidir."""
    val = [0] * (nvars + 1)          # 0 sin asignar, 1 cierto, -1 falso
    nivel = [0] * (nvars + 1)
    razon = [None] * (nvars + 1)
    act = [0.0] * (nvars + 1)
    inc = 1.0
    watches = {}
    cls = []
    traza, lim = [], []

    def valor(l):
        v = val[abs(l)]
        return v if l > 0 else -v

    def asignar(l, r):
        val[abs(l)] = 1 if l > 0 else -1
        nivel[abs(l)] = len(lim)
        razon[abs(l)] = r
        traza.append(l)

    unidades = []
    for c in clausulas:
        c = list(dict.fromkeys(c))
        if any(-l in c for l in c):
            continue
        if not c:
            return None
        if len(c) == 1:
            unidades.append(c[0])
            continue
        ci = len(cls)
        cls.append(c)
        watches.setdefault(c[0], []).append(ci)
        watches.setdefault(c[1], []).append(ci)
    for l in unidades:
        if valor(l) == -1:
            return None
        if valor(l) == 0:
            asignar(l, None)
    qhead = 0

    def propagar():
        nonlocal qhead
        while qhead < len(traza):
            l = traza[qhead]
            qhead += 1
            falso = -l
            ws = watches.get(falso, [])
            nuevos = []
            i = 0
            conflicto = None
            while i < len(ws):
                ci = ws[i]
                i += 1
                c = cls[ci]
                if c[0] == falso:
                    c[0], c[1] = c[1], c[0]
                if valor(c[0]) == 1:
                    nuevos.append(ci)
                    continue
                movido = False
                for k in range(2, len(c)):
                    if valor(c[k]) != -1:
                        c[1], c[k] = c[k], c[1]
                        watches.setdefault(c[1], []).append(ci)
                        movido = True
                        break
                if movido:
                    continue
                nuevos.append(ci)
                if valor(c[0]) == -1:
                    conflicto = ci
                    nuevos.extend(ws[i:])
                    break
                asignar(c[0], ci)
            watches[falso] = nuevos
            if conflicto is not None:
                return conflicto
        return None

    heap = [(0.0, v) for v in range(1, nvars + 1)]
    heapq.heapify(heap)
    fase = [False] * (nvars + 1)
    conflictos, reinicio, nr = 0, 1, 100 * _luby(1)
    while True:
        conf = propagar()
        if conf is not None:
            conflictos += 1
            if max_conflictos is not None and conflictos > max_conflictos:
                return NO_SE
            if not lim:
                return None
            # análisis 1UIP
            aprendida, visto, cuenta = [], set(), 0
            c = cls[conf]
            p = None
            idx = len(traza) - 1
            nivel_actual = len(lim)
            while True:
                for q in (c if p is None else c[1:]):
                    v = abs(q)
                    if v not in visto and nivel[v] > 0:
                        visto.add(v)
                        act[v] += inc
                        heapq.heappush(heap, (-act[v], v))
                        if nivel[v] >= nivel_actual:
                            cuenta += 1
                        else:
                            aprendida.append(q)
                while abs(traza[idx]) not in visto:
                    idx -= 1
                p = traza[idx]
                idx -= 1
                visto.discard(abs(p))
                cuenta -= 1
                if cuenta == 0:
                    break
                c = cls[razon[abs(p)]]
                if c[0] != p:
                    j = c.index(p)
                    c[0], c[j] = c[j], c[0]
            aprendida.insert(0, -p)
            inc *= 1.05
            bj = max((nivel[abs(q)] for q in aprendida[1:]), default=0)
            # retroceso
            while len(lim) > bj:
                corte = lim.pop()
                while len(traza) > corte:
                    l = traza.pop()
                    fase[abs(l)] = l > 0
                    val[abs(l)] = 0
                    razon[abs(l)] = None
                    heapq.heappush(heap, (-act[abs(l)], abs(l)))
            qhead = len(traza)
            if len(aprendida) == 1:
                asignar(aprendida[0], None)
            else:
                j = max(range(1, len(aprendida)), key=lambda k: nivel[abs(aprendida[k])])
                aprendida[1], aprendida[j] = aprendida[j], aprendida[1]
                ci = len(cls)
                cls.append(aprendida)
                watches.setdefault(aprendida[0], []).append(ci)
                watches.setdefault(aprendida[1], []).append(ci)
                asignar(aprendida[0], ci)
            if conflictos >= nr:                 # reinicio
                reinicio += 1
                nr = conflictos + 100 * _luby(reinicio)
                while lim:
                    corte = lim.pop()
                    while len(traza) > corte:
                        l = traza.pop()
                        fase[abs(l)] = l > 0
                        val[abs(l)] = 0
                        razon[abs(l)] = None
                        heapq.heappush(heap, (-act[abs(l)], abs(l)))
                qhead = len(traza)
            continue
        # decidir
        v = None
        while heap:
            _, x = heapq.heappop(heap)
            if val[x] == 0:
                v = x
                break
        if v is None:
            return {x: val[x] == 1 for x in range(1, nvars + 1)}
        lim.append(len(traza))
        asignar(v if fase[v] else -v, None)


def _miter(c):
    t = S.Tseitin(F._orden(c))
    val = F._bdd_circuito(c, t)
    dif = 0
    for obt, esp in F._spec(c, t, F.V(t), val):
        assert len(obt) == len(esp)
        for a, b in zip(obt, esp, strict=True):
            dif = t.o(dif, t.xor(a, b))
    return t, dif


def _demostrar(c):
    """``None`` si equivalentes; si no, un modelo {nombre de entrada: 0/1}."""
    t, dif = _miter(c)
    if dif == 0:
        return None
    if dif == 1:
        return {}
    modelo = resolver([list(x) for x in t.clausulas] + [[t._dimacs(dif)]], t._n)
    if modelo is None:
        return None
    return {n: int(modelo[v >> 1]) for n, v in t._vars.items()}


def _satisface(cl, m):
    return all(any(m[abs(x)] == (x > 0) for x in c) for c in cl)


def test_resolvedor_contra_fuerza_bruta():
    rng = random.Random(1)
    for _ in range(3000):
        n, k = rng.randint(1, 8), rng.randint(1, 30)
        cl = [[rng.choice((1, -1)) * rng.randint(1, n) for _ in range(rng.randint(1, 3))]
              for _ in range(k)]
        r = resolver([list(c) for c in cl], n)
        bruta = any(all(any((x > 0) == bool(a >> (abs(x) - 1) & 1) for x in c) for c in cl)
                    for a in range(1 << n))
        assert (r is not None) == bruta, cl
        if r is not None:
            assert _satisface(cl, r)


def test_resolvedor_contra_sympy_y_palomar():
    sympy = pytest.importorskip("sympy.logic.algorithms.dpll2")
    rng = random.Random(2)
    for _ in range(300):
        n = 40
        cl = [[rng.choice((1, -1)) * rng.randint(1, n) for _ in range(3)] for _ in range(170)]
        r = resolver([list(c) for c in cl], n)
        s = next(sympy.SATSolver([set(c) for c in cl], set(range(1, n + 1)), set())._find_model(),
                 None)
        assert (r is None) == (s is None)
        if r is not None:
            assert _satisface(cl, r)
    for n in (4, 5, 6, 7):                     # palomar: n palomas, n − 1 huecos
        h = n - 1
        v = lambda i, j, h=h: i * h + j + 1
        cl = [[v(i, j) for j in range(h)] for i in range(n)]
        cl += [[-v(i, j), -v(k, j)] for j in range(h) for i in range(n) for k in range(i + 1, n)]
        assert resolver(cl, n * h) is None
        assert resolver(cl[1:], n * h) is not None          # sin una paloma, cabe


@pytest.mark.parametrize("grupo", sorted(F.GRUPOS))
def test_cdcl_todas_las_instancias(grupo):
    malos = [inst for inst in F.GRUPOS[grupo] if _demostrar(F._crea(*inst)) is not None]
    assert malos == [], f"no coinciden: {malos[:5]}"


@pytest.mark.parametrize("inst", [("RCA", 32), ("ALU", 32, "con_signo"), ("CLA", 32, 4, 2),
                                  ("PREFIX", 32, "kogge-stone"), ("CMP", 16, True),
                                  ("CSEL", 32, 5), ("ADDSUB", 32)],
                         ids=lambda i: "-".join(map(str, i)))
def test_cdcl_mutantes_grandes_con_contraejemplo(inst):
    """Cambiar una puerta da un modelo, y el modelo es un contraejemplo de verdad: el mutante
    y el original dan salidas distintas al simularlos con esas entradas."""
    rng = random.Random(str(inst))
    c = F._crea(*inst)
    assert _demostrar(c) is None
    puertas = [i for i, e in c.elements.items() if e["type"] in ("AND", "OR", "XOR")]
    for g in rng.sample(puertas, min(6, len(puertas))):
        mut = F._crea(*inst)
        t = mut.elements[g]["type"]
        mut.elements[g] = {**mut.elements[g], "type": {"AND": "OR", "OR": "AND", "XOR": "XNOR"}[t]}
        m = _demostrar(mut)
        assert m, g
        ent = {p.nombre: sum(m.get(b, 0) << k for k, b in enumerate(mut.bits(p.nombre)))
               for p in mut.entradas}
        assert M.evaluar(mut, **ent) != M.evaluar(c, **ent), g
