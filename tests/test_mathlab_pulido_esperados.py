"""Criterio 10 del certificador: el valor de cada muestra canónica.

* inventario: cada operación registrada está en ``ESPERADOS`` o en
  ``SIN_ESPERADO`` (con motivo), nunca en las dos ni en ninguna;
* las 130 referencias coinciden con el motor (123 + 7 añadidas el 2026-12-07);
* mutaciones: un valor falso, y las salidas que daban ``fasor``, ``laurent`` y
  ``armonicos`` antes de la auditoría del 2026-12-07, hacen fallar el criterio;
* las referencias numéricas y de forma cerrada se recalculan aquí con SymPy,
  que no comparte código con el motor (AGENTS.md, regla 5).

Pasar estas pruebas valida las 130 muestras nombradas, no las operaciones para
toda entrada (reglas 1-2).
"""

from __future__ import annotations

import dataclasses
import math

import pytest
import sympy as sp

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import esperados as E
from academic_core.domain.circuits.mathlab import pulido


def test_inventario_completo_y_disjunto():
    ops = set(C.operaciones())
    con, sin = set(E.ESPERADOS), set(E.SIN_ESPERADO)
    assert not con & sin
    assert con | sin == ops
    assert all(E.SIN_ESPERADO[o].strip() for o in sin)


@pytest.mark.parametrize("op", sorted(E.ESPERADOS))
def test_la_muestra_coincide_con_su_referencia(op):
    r = C.calcular(C.Peticion(op, pulido.MUESTRAS[op]))
    assert E.ESPERADOS[op].comprueba(r) is None


def test_certifica_cuenta_los_valores_aparte():
    a = pulido.certifica()
    assert a.certifica and not a.fallos
    assert a.valores_comprobados == len(E.ESPERADOS)
    assert sorted(a.sin_valor_esperado) == sorted(E.SIN_ESPERADO)
    # queda 1 sin referencia: «pulido», el propio certificador (metaoperación);
    # por eso certifica_valores sigue siendo False (no se maquilla)
    assert sorted(E.SIN_ESPERADO) == ["pulido"]
    assert a.certifica_valores is False
    assert "sin valor esperado" in a.texto()


def _con_exacto(op, falso):
    r = C.calcular(C.Peticion(op, pulido.MUESTRAS[op]))
    return dataclasses.replace(r, exacto=falso, exacto_expr=None, aproximado=None)


@pytest.mark.parametrize("op, salida_falsa", [
    ("derivar", "999·x"),
    ("fasor", "1·cos(0)"),                                   # antes de 2026-12-07
    ("laurent", "exp(0)/0 + (-2·exp(0) + exp(0)·0)/0*(z - 0)"),  # antes de 2026-12-07
    ("armonicos", "Y_l^m = 2443/5000·cos(theta)"),          # antes de 2026-12-07
    ("markov", "π = (1/2, 1/2)"),
    ("integrar", "1/2"),
])
def test_un_valor_falso_no_pasa(op, salida_falsa):
    assert E.ESPERADOS[op].comprueba(_con_exacto(op, salida_falsa)) is not None


def test_el_certificador_cae_con_una_derivada_falsa(monkeypatch):
    orig = C._operaciones["derivar"]
    monkeypatch.setitem(C._operaciones, "derivar",
                        lambda p: dataclasses.replace(orig(p), exacto="999·x"))
    a = pulido.certifica(("derivar",))
    assert not a.certifica and "criterio 10" in a.fallos[0]


# ---- las referencias, recalculadas con SymPy (independiente del motor) ----

x, y, t, s, n, z = sp.symbols("x y t s n z")


def test_referencias_de_calculo():
    assert sp.expand(sp.diff(x**3 + 2*x, x)) == 3*x**2 + 2
    assert sp.integrate(x**2, (x, 0, 1)) == sp.Rational(1, 3)
    assert sp.integrate(sp.integrate(x*y, (y, 0, x)), (x, 0, 1)) == sp.Rational(1, 8)
    F = -4*sp.log(x - 1) + 5*sp.log(x - 2)
    assert sp.simplify(sp.diff(F, x) - (x + 3)/(x**2 - 3*x + 2)) == 0
    P3 = sp.series(sp.exp(x), x, 0, 4).removeO()
    assert P3.subs(x, sp.Rational(1, 2)) == sp.Rational(79, 48)
    assert sp.integrate(1/x**2, (x, 1, sp.oo)) == 1
    assert sp.limit(sp.sin(x)/x, x, 0) == 1
    area = sp.integrate(x - x**2, (x, 0, 1)) + sp.integrate(x**2 - x, (x, 1, 2))
    assert area == 1
    assert sp.gamma(5) == 24
    assert sp.diff(sp.integrate(sp.exp(-t**2), (t, 0, x**2)), x).simplify() == \
        sp.simplify(2*x*sp.exp(-x**4))
    yp = -t*sp.cos(t)/2
    assert sp.simplify(sp.diff(yp, t, 2) + yp - sp.sin(t)) == 0


def test_referencias_de_transformadas():
    Ls = sp.laplace_transform(t*sp.Heaviside(t - 1), t, s, noconds=True)
    assert sp.simplify(Ls - sp.exp(-s)*(s + 1)/s**2) == 0
    Z = sp.summation(n*sp.Rational(1, 2)**n*z**(-n), (n, 0, sp.oo))
    assert sp.simplify(sp.piecewise_fold(Z).args[0][0] - 2*z/(4*z**2 - 4*z + 1)) == 0
    bn = sp.integrate(t*sp.sin(n*t), (t, -sp.pi, sp.pi))/sp.pi
    nn = sp.symbols("nn", integer=True, positive=True)
    assert sp.simplify(bn.subs(n, nn) - (-2*(-1)**nn/nn)) == 0


def test_referencias_de_probabilidad_y_finanzas():
    P = sp.Matrix([[sp.Rational(1, 2), sp.Rational(1, 2)], [sp.Rational(1, 3), sp.Rational(2, 3)]])
    pi = sp.Matrix([[sp.Rational(2, 5), sp.Rational(3, 5)]])
    assert pi*P == pi
    exacta = sum(sp.binomial(50, k) for k in range(28))/sp.Integer(2)**50
    assert sp.Rational(exacta) == sp.Rational(E._BINOM_50_27.numerator, E._BINOM_50_27.denominator)
    assert abs(float(-1000 + sum(sp.Rational(500)/sp.Rational(105, 100)**k for k in (1, 2, 3)))
               - E._VAN) < 1e-9
    assert sp.Rational(10, 32) == sp.binomial(5, 2)/sp.Integer(2)**5


def test_referencias_de_compleja_y_especiales():
    assert sp.residue(1/(z**2 + 1), z, sp.I) == -sp.I/2
    th = sp.symbols("theta")
    assert sp.simplify(sp.Ynm(1, 0, th, 0).expand(func=True)
                       - sp.sqrt(3/(4*sp.pi))*sp.cos(th)) == 0
    assert sp.expand(sp.legendre(2, x)) == sp.Rational(3, 2)*x**2 - sp.Rational(1, 2)
    serie = sp.series(sp.exp(z)/z**2, z, 0, 2).removeO()
    assert sp.expand(serie - (1/z**2 + 1/z + sp.Rational(1, 2) + z/6)) == 0


def test_referencias_geometricas():
    assert abs(E._BRAGG_2THETA - 2*math.degrees(math.asin(1.54/8))) < 1e-12
    assert abs(35*math.sqrt(3)/4 - 0.5*5*7*math.sin(math.pi/3)) < 1e-12


def test_referencias_anadidas_2026_12_07():
    """Las 7 referencias que faltaban, recalculadas con SymPy."""
    th, w1, w2 = sp.symbols("theta w1 w2")
    lam = sp.sin(th/2)
    assert sp.integrate(lam, (th, 0, 2*sp.pi)) == 4                        # Q (R = 1)
    assert sp.integrate(lam*sp.cos(th), (th, 0, 2*sp.pi)) == sp.Rational(-4, 3)
    assert sp.integrate(lam*sp.sin(th), (th, 0, 2*sp.pi)) == 0
    U = x**3 - 3*x
    assert sorted(sp.solve(sp.diff(U, x), x)) == [-1, 1]
    assert sp.diff(U, x, 2).subs(x, 1) > 0 > sp.diff(U, x, 2).subs(x, -1)
    ps = [sp.Rational(1, 2), sp.Rational(1, 4), sp.Rational(1, 4)]
    assert sp.simplify(-sum(p*sp.log(p, 2) for p in ps)) == sp.Rational(3, 2)
    # GD: iteración simbólica exacta con η = 2/5
    Q, b = sp.diag(2, 1), sp.Matrix([1, 1])
    w = sp.zeros(2, 1)
    Js = []
    for _ in range(20):
        w = w - sp.Rational(2, 5)*(Q*w - b)
        Js.append((w.T*Q*w/2 - b.T*w)[0])
    assert E._gd_cuadratica() == f"J: {float(Js[0]):.6g} → {float(Js[-1]):.6g}"
    # proyección L²: mínimos cuadrados continuos resueltos por SymPy (Gram)
    base = [1, x, x**2]
    G = sp.Matrix(3, 3, lambda i, j: sp.integrate(base[i]*base[j], (x, 0, 1)))
    rhs = sp.Matrix([sp.integrate(sp.exp(x)*p, (x, 0, 1)) for p in base])
    c = G.LUsolve(rhs)
    err = sp.integrate((sp.exp(x) - sum(ci*p for ci, p in zip(c, base)))**2, (x, 0, 1))
    assert abs(float(err) - E._HILBERT) < 1e-12
    # Kalman: dos pasos en racionales exactos
    xs, P = sp.Integer(0), sp.Integer(1)
    q, r = sp.Rational(1, 100), sp.Rational(1, 10)
    for zk in (sp.Integer(1), sp.Rational(11, 10)):
        Pm = P + q
        K = Pm/(Pm + r)
        xs, P = xs + K*(zk - xs), (1 - K)*Pm
    assert f"x̂ = {float(xs):.6f}" in str(C.calcular(C.Peticion("kalman", pulido.MUESTRAS["kalman"])).exacto)
