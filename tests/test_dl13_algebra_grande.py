"""DL-13 corte 5: el defecto del álgebra con sumas de más de 12 términos (DL-1, §4.4).

Defecto: ``laws.coincidencias`` solo probaba subconjuntos de operandos en nodos de hasta
12 operandos. En una suma mayor no se encontraba ninguna absorción, adyacencia ni
consenso en la raíz; solo actuaba «añadir el consenso», que hacía **crecer** la
expresión. ``F(A,B,C,D) = Σm(0..12)`` acababa en 49 términos en vez de ``A' + B' + C'D'``.
Con 8 variables (113 unos) daba 192 s y ``EXPRESSION_LIMIT``.

Arreglo (``laws._indices``): en nodos grandes se prueban solo los subconjuntos que
cumplen una condición **necesaria** del patrón; el emparejamiento de siempre decide. Y
dos cambios de velocidad que no alteran la salida: coincidencias locales en caché
(``_locales``, ``_sustituciones``) y poda de asignaciones imposibles
(``_asignaciones``).

Evidencia, independiente del filtro:
- diferencial frente a la enumeración de **todos** los subconjuntos (sin el filtro) en
  nodos de 13–18 operandos generados al azar, con constantes, repetidos y negaciones de
  productos (el filtro no pierde coincidencias);
- diferencial del emparejamiento AC frente al algoritmo exhaustivo anterior (copiado
  aquí como oráculo): mismas sustituciones, mismo orden;
- casos con resultado conocido, certificados por Quine-McCluskey.

No prueba: que no haya otras leyes con patrón n-ario de más de tres operandos que
deban probarse en nodos grandes (hoy ninguna del catálogo usado por la reducción), ni que
el álgebra llegue al mínimo con 8 variables (no llega: 374 literales frente a 297).
"""
from __future__ import annotations

import itertools
import random
import time

import pytest

from academic_core.application import digital_lab
from academic_core.domain.digital.boolean import laws as Lw
from academic_core.domain.digital.boolean.expr import And, Const, Not, Or, Var
from academic_core.domain.digital.boolean.rewrite import coste

LEYES_RAIZ = [Lw.POR_ID[b + s] for b in ("idempotencia", "complemento", "nulo", "identidad",
                                          "absorcion", "adyacencia", "absorcion_gen",
                                          "consenso") for s in ("_or", "_and")]
V = [Var(c) for c in "ABCDE"]


def _lit(r):
    v = r.choice(V)
    return Not(v) if r.random() < 0.5 else v


def _termino(r, T, S):
    x = r.random()
    if x < 0.06:
        return Const(r.randint(0, 1))
    if x < 0.25:
        return _lit(r)
    if x < 0.30:
        return Not(T(*[_lit(r) for _ in range(r.randint(2, 3))]))
    if x < 0.33:
        return S(*[_lit(r) for _ in range(2)])
    xs = [_lit(r) for _ in range(r.randint(2, 4))]
    if r.random() < 0.1:
        xs.append(Not(T(_lit(r), _lit(r))))
    return T(*xs)


def _nodo_grande(r):
    S = r.choice([Or, And])
    T = And if S is Or else Or
    args = [_termino(r, T, S) for _ in range(r.randint(13, 18))]
    if r.random() < 0.5:
        args += [r.choice(args) for _ in range(2)]            # repetidos
    for _ in range(3):                                         # absorciones y vecinos
        a = r.choice(args)
        if type(a) is T:
            args.append(T(*a.args, _lit(r)))
    for _ in range(2):                                         # A·(CD)' junto a A·C·D
        u, v, w = _lit(r), _lit(r), _lit(r)
        args += [T(w, Not(T(u, v))), T(w, u, v)]
    return S(*args)


def _firma(cs):
    return [(c.ley.id, c.indices, c.sustitucion, c.resultado._key) for c in cs]


@pytest.mark.parametrize("semilla", [1, 2, 3])
def test_el_filtro_no_pierde_coincidencias_en_nodos_grandes(semilla, monkeypatch):
    r = random.Random(semilla)
    nodos = total = 0
    while nodos < 40:
        e = _nodo_grande(r)
        if len(e.args) <= Lw.MAX_SUBCONJUNTOS:
            continue
        nodos += 1
        for ley in LEYES_RAIZ:
            Lw._LOCALES.clear()
            filtrado = _firma(Lw.coincidencias(e, ley, ruta_fija=(), limite=10**6))
            with monkeypatch.context() as m:
                m.setattr(Lw, "MAX_SUBCONJUNTOS", 10**6)   # todos los subconjuntos
                Lw._LOCALES.clear()
                todos = _firma(Lw.coincidencias(e, ley, ruta_fija=(), limite=10**6))
            Lw._LOCALES.clear()
            assert filtrado == todos, ley.id
            total += len(todos)
    assert total > 1000                                     # no es una prueba vacía


def _emparejar_ac_exhaustivo(cls, pargs, targs, b):
    """El algoritmo anterior a DL-13, como oráculo: todas las asignaciones en orden."""
    k, n = len(pargs), len(targs)
    if n < k or n > Lw.MAX_ARGS_MATCH:
        return
    seen: set = set()
    for assign in itertools.product(range(k), repeat=n):
        groups = [[] for _ in range(k)]
        for j, pi in enumerate(assign):
            groups[pi].append(targs[j])
        if any(not g for g in groups):
            continue
        if any(len(g) > 1 and not isinstance(pargs[i], Var) for i, g in enumerate(groups)):
            continue
        yield from Lw._seq(pargs, [Lw._group(cls, g) for g in groups], b, seen)


def _subpatrones():
    """Los nodos n-arios (And/Or) de los patrones del catálogo: lo que de verdad se empareja
    con cada producto o suma (``A·B``, ``A·B'``, ``A'·C``, ``A + B``…)."""
    vistos, out = set(), []
    for ley in Lw.LEYES:
        pila = [ley.patron]
        while pila:
            x = pila.pop()
            if type(x) in (And, Or) and x not in vistos:
                vistos.add(x)
                out.append(x)
            pila.extend(x.children)
    return out


@pytest.mark.parametrize("semilla", [11, 12])
def test_emparejamiento_ac_igual_que_el_exhaustivo(semilla):
    r = random.Random(semilla)
    pats = _subpatrones()
    casos = comparados = 0
    for _ in range(200):
        T = r.choice([And, Or])
        t = T(*[_lit(r) if r.random() < 0.8 else Not(Or(_lit(r), _lit(r)))
                for _ in range(r.randint(2, 7))])
        if type(t) is not T:
            continue
        for pat in pats:
            if type(pat) is not T:
                continue
            for ligada in ({}, {"A": r.choice(t.args)},
                           {"A": T(*r.sample(t.args, 2))} if len(t.args) >= 3 else {},
                           {"A": r.choice(V)}):
                nuevo = [sorted((k, v._key) for k, v in b.items())
                         for b in Lw._emparejar_ac(T, pat.args, t.args, ligada)]
                viejo = [sorted((k, v._key) for k, v in b.items())
                         for b in _emparejar_ac_exhaustivo(T, pat.args, t.args, ligada)]
                assert nuevo == viejo, (t, pat, ligada)
                casos += len(viejo)
                comparados += 1
    assert comparados > 1000 and casos > 1000


@pytest.mark.parametrize(("texto", "esperado"), [
    ("F(A,B,C,D) = Σm(0,1,2,3,4,5,6,7,8,9,10,11,12)", "A' + B' + C'D'"),   # antes: 49 términos
    ("F(A,B,C,D,E) = Σm(0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15)", "A'"),   # antes: 85 términos
    ("F(A,B,C,D) = Σm(0,1,2,3,4,5,6,7,8,9,10,11)", "A' + B'"),           # 12: como siempre
])
def test_sumas_de_mas_de_12_terminos_llegan_al_minimo(texto, esperado):
    r = digital_lab.reducir(texto)
    assert r.final == esperado
    assert any(a.startswith("Mínima: coincide") for a in r.avisos)
    assert not r.parcial


def _ocho_variables(semilla: int) -> str:
    rr = random.Random(semilla)
    unos = [i for i in range(256) if rr.random() < 0.4]
    return f"F(A,B,C,D,E,F,G,H) = Σm({','.join(map(str, unos))})"


@pytest.mark.perf
def test_ocho_variables_termina_reducida():
    """Antes: 192 s y ``EXPRESSION_LIMIT``. Medido después en el contenedor: 9,8 s y 237
    pasos; 374 literales (canónica 904, mínimo 297). Margen amplio para CI."""
    from academic_core.domain.execution.digital_logica import resolver_simplificacion
    t0 = time.perf_counter()
    r, *_ = resolver_simplificacion(_ocho_variables(1026))
    dt = time.perf_counter() - t0
    print(f"\n8 variables: {dt:.1f} s, {len(r.pasos)} pasos, "
          f"{coste(r.final).literales} literales (mínimo {r.minimo.coste.literales})")
    assert dt < 60
    assert not r.parcial and r.minima is False          # reducida, no mínima: se dice
    assert coste(r.final).literales < coste(r.original).literales
    digital_lab.reducir(_ocho_variables(1026))           # la traza cabe: sin EXPRESSION_LIMIT
