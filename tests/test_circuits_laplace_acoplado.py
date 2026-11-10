# SPDX-License-Identifier: MIT
"""L7 (2026-11-09, quinta tanda): circuito transformado de Laplace con bobinas
acopladas (`acoplos.resolver_laplace_acoplado`).

Oráculo **independiente** del equivalente por modos: un análisis nodal propio en
sympy que estampa las M **directas** (cada bobina con su corriente como incógnita
y v_p − v_q = Σ_j L_ij·(s·I_j − i_j(0⁻))), con las fuentes como escalón V₀/s. Se
compara V(s) como función racional (igualdad exacta: `cancel(a − b) == 0`) en:

* el primario/secundario a mano;
* 12 redes aleatorias sembradas (igualdad exacta si Λ y D son decimales
  finitos; si no, 10⁻⁴⁰ relativo en tres s y `exacto = False`) de 2 y 3 bobinas con matriz de inductancias
  semidefinida positiva construida como Gᵀ·G (+ diagonal), con condiciones
  iniciales;
* |k| = 1 (matriz singular: un modo nulo);

y x(t) contra la inversión numérica de Talbot (`mpmath.invertlaplace`) del V(s)
de sympy. No cubre: diodos con acoplos en Laplace (siguen fuera), M no racional.
"""

from __future__ import annotations

import random
from fractions import Fraction as F

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

S = sp.Symbol("s")


def _sym(x) -> sp.Rational:
    x = F(x)
    return sp.Rational(x.numerator, x.denominator)


def _dec(x: F) -> str:
    from decimal import Decimal
    d = Decimal(x.numerator) / Decimal(x.denominator)
    assert F(d) == x
    return format(d, "f")


def oraculo(elems, mutuas, ini, nodo):
    """Nodal con M directas. elems: (ref, tipo, valor F, n1, n2); V: n1 = +."""
    nets = sorted({n for e in elems for n in e[3:]} - {"0"})
    v = {n: sp.Symbol(f"v_{n}") for n in nets}
    v["0"] = 0
    corr = {e[0]: sp.Symbol(f"i_{e[0]}") for e in elems if e[1] in ("L", "V")}
    kcl = {n: 0 for n in nets}
    eqs = []

    def sale(n, i):
        if n != "0":
            kcl[n] += i

    lmat = {}
    for e in elems:
        if e[1] == "L":
            lmat[(e[0], e[0])] = _sym(e[2])
    for a, b, m in mutuas:
        lmat[(a, b)] = lmat[(b, a)] = _sym(m)
    for ref, t, x, n1, n2 in elems:
        if t == "R":
            i = (v[n1] - v[n2]) / _sym(x)
        elif t == "C":
            i = (v[n1] - v[n2]) * S * _sym(x)
        elif t in ("L", "V"):
            i = corr[ref]
        sale(n1, i)
        sale(n2, -i)
        if t == "V":
            eqs.append(sp.Eq(v[n1] - v[n2], _sym(x) / S))
        if t == "L":
            flujo = sum(lmat.get((ref, r2), 0) * (S * corr[r2] - _sym(ini.get(r2, 0)))
                        for r2 in corr if r2.startswith("L"))
            eqs.append(sp.Eq(v[n1] - v[n2], flujo))
    eqs += [sp.Eq(kcl[n], 0) for n in nets]
    sol = sp.solve(eqs, list(v[n] for n in nets) + list(corr.values()), dict=True)
    assert len(sol) == 1
    return sp.cancel(sol[0][v[nodo]])


def circuito(elems):
    c = Circuit("k")
    for ref, t, x, n1, n2 in elems:
        u = {"R": "ohm", "L": "H", "C": "F", "V": "V"}[t]
        pins = {"+": n1, "-": n2} if t == "V" else {"1": n1, "2": n2}
        c.add(Component(ref, t, q(f"{_dec(F(x))} {u}"), pins))
    return c


def _vs(inf) -> sp.Expr:
    return sp.cancel(sp.sympify(inf.vs_texto.replace("^", "**"), locals={"s": S}))


PRIMARIO = [("V1", "V", F(10), "a", "0"), ("R1", "R", F(2), "a", "b"),
            ("L1", "L", F(1), "b", "0"), ("L2", "L", F(2), "o", "0"),
            ("R2", "R", F(4), "o", "0")]


def test_primario_secundario_a_mano():
    mut = [("L1", "L2", F(1, 2))]
    ini = {"L1": F(1), "L2": F(-1, 2)}
    inf = A.resolver_laplace_acoplado(circuito(PRIMARIO), "o", mut, ini)
    assert inf.ok and inf.exacto and inf.sello.veredicto == "verificado"
    ref = oraculo(PRIMARIO, mut, ini, "o")
    assert ref == sp.cancel(2 * (7 * S + 48) / (7 * S ** 2 + 32 * S + 32))
    assert sp.cancel(_vs(inf) - ref) == 0
    # el signo de M importa: con −M el resultado cambia (y sigue cuadrando)
    inf2 = A.resolver_laplace_acoplado(circuito(PRIMARIO), "o", [("L1", "L2", F(-1, 2))], ini)
    assert sp.cancel(_vs(inf2) - ref) != 0
    assert sp.cancel(_vs(inf2) - oraculo(PRIMARIO, [("L1", "L2", F(-1, 2))], ini, "o")) == 0


def _red(rng, nb):
    """Red sembrada: una V, R y C entre nudos, nb bobinas; L = GᵀG + diag."""
    nudos = ["a", "b", "c", "d"]
    el = [("V1", "V", F(rng.randint(1, 9)), "a", "0")]
    k = 1
    for n1, n2 in (("a", "b"), ("b", "c"), ("c", "0"), ("d", "0"), ("b", "d")):
        el.append((f"R{k}", "R", F(rng.randint(1, 8)), n1, n2))
        k += 1
    if rng.random() < 0.5:
        el.append(("C1", "C", F(rng.choice([1, 2, 5])) / 10, "c", "0"))
    g = [[F(rng.randint(-3, 3), 2) for _ in range(nb)] for _ in range(nb)]
    L = [[sum(g[t][i] * g[t][j] for t in range(nb)) + (F(1, 2) if i == j else 0)
          for j in range(nb)] for i in range(nb)]
    pares = [("b", "0"), ("c", "d"), ("d", "0")]
    for i in range(nb):
        el.append((f"L{i + 1}", "L", L[i][i], *pares[i]))
    mut = [(f"L{i + 1}", f"L{j + 1}", L[i][j]) for i in range(nb) for j in range(i + 1, nb)
           if L[i][j] != 0]
    ini = {f"L{i + 1}": F(rng.randint(-4, 4), 4) for i in range(nb)}
    return el, mut, ini, rng.choice(["b", "c", "d"])


@pytest.mark.parametrize("semilla", range(12))
def test_redes_aleatorias_contra_el_nodal_con_m_directas(semilla):
    rng = random.Random(1000 + semilla)
    el, mut, ini, nodo = _red(rng, 2 + semilla % 2)
    inf = A.resolver_laplace_acoplado(circuito(el), nodo, mut, ini, numerico=True)
    assert inf.ok, inf.linea()
    ref = oraculo(el, mut, ini, nodo)
    eq = A.equivalente_acoplado(circuito(el), mut)
    redondeado = "Λ o D no decimales" in inf.comprobacion
    assert redondeado == (not eq.exacto)
    if eq.exacto:
        assert sp.cancel(_vs(inf) - ref) == 0                   # igualdad exacta
    else:   # D o Λ no decimales: L de modo a 50 cifras, y el informe lo dice
        assert not inf.exacto
        for s0 in (sp.Rational(1, 7), sp.Rational(3), sp.Rational(90)):
            a, b = _vs(inf).subs(S, s0), ref.subs(S, s0)
            assert abs(a - b) <= sp.Rational(1, 10 ** 40) * abs(b), s0


def test_k_igual_a_uno_modo_nulo():
    el = [("V1", "V", F(5), "a", "0"), ("R1", "R", F(1), "a", "b"),
          ("L1", "L", F(1), "b", "0"), ("L2", "L", F(4), "o", "0"), ("R2", "R", F(3), "o", "0")]
    mut = [("L1", "L2", F(2))]                       # k = 2/√4 = 1
    ini = {"L1": F(1), "L2": F(1, 2)}
    inf = A.resolver_laplace_acoplado(circuito(el), "o", mut, ini)
    assert inf.ok
    assert sp.cancel(_vs(inf) - oraculo(el, mut, ini, "o")) == 0
    assert any("nulo" in (p.despues or "") for p in inf.traza.pasos)


def test_xt_contra_talbot():
    mut = [("L1", "L2", F(1, 2))]
    ini = {"L1": F(1), "L2": F(-1, 2)}
    inf = A.resolver_laplace_acoplado(circuito(PRIMARIO), "o", mut, ini)
    f = sp.lambdify(S, oraculo(PRIMARIO, mut, ini, "o"), "mpmath")
    with mp.workdps(30):
        for t in ("0.05", "0.3", "1", "2.5"):
            ref = mp.invertlaplace(f, mp.mpf(t), method="talbot")
            assert abs(mp.mpf(str(inf.evalua(F(t)))) - ref) < mp.mpf("1e-20"), t


def test_entradas_invalidas_y_no_decimal():
    c = circuito(PRIMARIO)
    eq = A.equivalente_acoplado(c, [("L1", "L2", F(1, 2))])
    interno = sorted(eq.internos)[0]
    with pytest.raises(EntradaInvalida, match="interno"):
        A.resolver_laplace_acoplado(c, interno, [("L1", "L2", F(1, 2))])
    modo = next(iter(eq.modos.values()))
    with pytest.raises(EntradaInvalida, match="internas"):
        A.resolver_laplace_acoplado(c, "o", [("L1", "L2", F(1, 2))], {modo: 1})
    with pytest.raises(EntradaInvalida):
        A.resolver_laplace_acoplado(c, "o", [("L1", "L2", F(3))])     # no PSD
    inf = A.resolver_laplace_acoplado(c, "o", [("L1", "L2", F(1, 3))], numerico=True)
    assert not inf.exacto and "50 cifras" in inf.comprobacion


# --- decimotercera tanda: corriente de una bobina acoplada, también con |k| = 1 --
# El mismo nodal con M directas, devolviendo la corriente de la bobina (incógnita
# propia del oráculo); con |k| = 1 el transitorio por tramos la rehúsa porque no es
# variable de estado.

def oraculo_i(elems, mutuas, ini, bobina):
    nets = sorted({n for e in elems for n in e[3:]} - {"0"})
    v = {n: sp.Symbol(f"v_{n}") for n in nets}
    v["0"] = 0
    corr = {e[0]: sp.Symbol(f"i_{e[0]}") for e in elems if e[1] in ("L", "V")}
    kcl = {n: 0 for n in nets}
    eqs = []
    lmat = {(e[0], e[0]): _sym(e[2]) for e in elems if e[1] == "L"}
    for a, b, m in mutuas:
        lmat[(a, b)] = lmat[(b, a)] = _sym(m)
    for ref, t, x, n1, n2 in elems:
        i = ((v[n1] - v[n2]) / _sym(x) if t == "R" else
             (v[n1] - v[n2]) * S * _sym(x) if t == "C" else corr[ref])
        if n1 != "0":
            kcl[n1] += i
        if n2 != "0":
            kcl[n2] -= i
        if t == "V":
            eqs.append(sp.Eq(v[n1] - v[n2], _sym(x) / S))
        if t == "L":
            eqs.append(sp.Eq(v[n1] - v[n2],
                             sum(lmat.get((ref, r2), 0) * (S * corr[r2] - _sym(ini.get(r2, 0)))
                                 for r2 in corr if r2.startswith("L"))))
    eqs += [sp.Eq(kcl[n], 0) for n in nets]
    sol = sp.solve(eqs, list(v[n] for n in nets) + list(corr.values()), dict=True)
    assert len(sol) == 1
    return sp.cancel(sol[0][corr[bobina]])


K1 = [("V1", "V", F(5), "a", "0"), ("R1", "R", F(1), "a", "b"), ("L1", "L", F(1), "b", "0"),
      ("L2", "L", F(4), "o", "0"), ("R2", "R", F(3), "o", "0")]


@pytest.mark.parametrize("bobina", ["L1", "L2"])
def test_corriente_con_k_igual_a_uno_contra_el_nodal(bobina):
    mut, ini = [("L1", "L2", F(2))], {"L1": F(1), "L2": F(1, 2)}   # flujos compatibles
    inf = A.corriente_acoplada(circuito(K1), bobina, mut, ini)
    assert inf.ok and inf.sello.veredicto == "verificado"
    assert sp.cancel(_vs(inf) - oraculo_i(K1, mut, ini, bobina)) == 0
    # el transitorio por tramos la rehúsa y remite aquí
    from academic_core.domain.circuits.circuits import transitorio as T
    with pytest.raises(EntradaInvalida, match="corriente_acoplada"):
        A.solve_transitorio_acoplado([T.Tramo(circuito(K1), F(0), None)], bobina, mut,
                                     T.EstadoInicial("valores", valores=ini))


@pytest.mark.parametrize("semilla", range(6))
def test_redes_con_modo_nulo_contra_el_nodal(semilla):
    """L = gᵀ·g con g de rango 1 (todas las bobinas en un mismo flujo: |k| = 1 dos
    a dos) y corrientes iniciales proporcionales al modo (compatibles)."""
    rng = random.Random(500 + semilla)
    nb = 2 + semilla % 2
    el, _mut, _ini, _nodo = _red(rng, nb)
    g = [F(rng.choice([1, 2, 3]), rng.choice([1, 2])) * rng.choice([1, -1]) for _ in range(nb)]
    el = [e if e[1] != "L" else (e[0], "L", g[int(e[0][1:]) - 1] ** 2, e[3], e[4]) for e in el]
    mut = [(f"L{i + 1}", f"L{j + 1}", g[i] * g[j]) for i in range(nb) for j in range(i + 1, nb)]
    a = F(rng.randint(-3, 3), 2)
    ini = {f"L{i + 1}": a * g[i] / sum(x * x for x in g) for i in range(nb)}
    assert len(A.equivalente_acoplado(circuito(el), mut).modos) == 1     # nb − 1 nulos
    for i in range(nb):
        b = f"L{i + 1}"
        inf = A.corriente_acoplada(circuito(el), b, mut, ini, numerico=True)
        assert inf.ok, inf.linea()
        ref = oraculo_i(el, mut, ini, b)
        if inf.exacto:
            assert sp.cancel(_vs(inf) - ref) == 0, b
        else:
            for s0 in (sp.Rational(1, 7), sp.Rational(3), sp.Rational(90)):
                x, y = _vs(inf).subs(S, s0), ref.subs(S, s0)
                assert abs(x - y) <= sp.Rational(1, 10 ** 40) * max(abs(y), 1), (b, s0)


def test_corriente_xt_contra_talbot():
    mut, ini = [("L1", "L2", F(2))], {"L1": F(1), "L2": F(1, 2)}
    inf = A.corriente_acoplada(circuito(K1), "L2", mut, ini)
    f = sp.lambdify(S, oraculo_i(K1, mut, ini, "L2"), "mpmath")
    with mp.workdps(30):
        for t in ("0.05", "0.7", "3"):
            ref = mp.invertlaplace(f, mp.mpf(t), method="talbot")
            assert abs(mp.mpf(str(inf.evalua(F(t)))) - ref) < mp.mpf("1e-20"), t


def test_corriente_acoplada_entradas():
    c = circuito(K1)
    with pytest.raises(EntradaInvalida, match="no es una bobina"):
        A.corriente_acoplada(c, "R1", [("L1", "L2", F(2))])
    with pytest.raises(EntradaInvalida, match="no está acoplada"):
        A.corriente_acoplada(c, "L1", [])


# Decimocuarta tanda (2026-11-10): corrientes iniciales **incompatibles** con |k| = 1.
# Oráculo a mano: dos mallas L1 = 1 H ‖ R1 = 1 Ω y L2 = 4 H ‖ R2 = 4 Ω con M = 2 H
# (k = 1). Con φ = i1 + 2·i2 (flujo de L1 por L1): v_a = φ' = −R1·i1 y v_b = 2·φ' =
# −R2·i2, así que i2 = i1/2 para t > 0, φ = 2·i1 y φ' = −φ/2. φ no salta (v finita):
# i1(t) = φ(0⁻)/2·e^(−t/2), i2 = i1/2. La parte de i(0⁻) en ker L (múltiplos de
# (2, −1)) no lleva flujo: salta sin impulso y no cambia nada.
KI = [("L1", "L", F(1), "a", "0"), ("R1", "R", F(1), "a", "0"),
      ("L2", "L", F(4), "b", "0"), ("R2", "R", F(4), "b", "0")]


@pytest.mark.parametrize("ini", [{"L1": F(3), "L2": F(-1)}, {"L1": F(5), "L2": F(-2)},
                                 {"L1": F(1, 2), "L2": F(1, 4)}, {"L1": F(-7, 3), "L2": F(5, 3)}])
def test_corrientes_iniciales_incompatibles_con_k_uno_a_mano(ini):
    mut = [("L1", "L2", F(2))]
    phi0 = sp.Rational(ini["L1"].numerator, ini["L1"].denominator) + 2 * sp.Rational(
        ini["L2"].numerator, ini["L2"].denominator)
    i1 = phi0 / 2 / (S + sp.Rational(1, 2))
    for b, ref in (("L1", i1), ("L2", i1 / 2)):
        inf = A.corriente_acoplada(circuito(KI), b, mut, ini)
        assert inf.ok, inf.linea()
        assert sp.cancel(_vs(inf) - ref) == 0, (b, ini)
        # sin término polinómico en s (no hay impulso): grado num < grado den
        n, d = sp.fraction(sp.cancel(_vs(inf)))
        assert sp.degree(n, S) < sp.degree(d, S) or n == 0
        assert sp.cancel(_vs(inf) - oraculo_i(KI, mut, ini, b)) == 0
