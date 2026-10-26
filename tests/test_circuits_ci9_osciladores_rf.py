# SPDX-License-Identifier: MIT
"""CI-9 ola 32: verificación de los osciladores de RF y del cristal.

Tres caminos por caso:

1. el **dominio** (`osciladores_rf.verifica_rf`): MNA en `s` del modelo de
   pequeña señal y transitorio F8-L;
2. un **oráculo simbólico** escrito aquí (sympy): las ecuaciones nodales del
   mismo esquema de libro, el polinomio característico y su solución en
   `s = jω`, sin MNA ni fórmulas del dominio;
3. **mutaciones**: un `f0` o una condición falseados tienen que dar filas
   falsas (la verificación no puede aprobar lo que no comprueba).

Los contrastes con ngspice (transitorio con `K` en el Hartley acoplado y un
BJT real en el Colpitts) están en `test_circuits_ci9_osciladores_rf_ngspice.py`.
"""

from __future__ import annotations

import dataclasses
from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
    disena_wien,
)
from academic_core.domain.engineering.circuits.osciladores_rf import verifica_rf

sympy = pytest.importorskip("sympy")


def _todas(v) -> None:
    fallos = [(t, d) for t, ok, d in v.verificacion if not ok]
    assert not fallos, fallos


# ---------------------------------------------------------------------------
# Oráculo simbólico: el polinomio característico y su solución en jω
# ---------------------------------------------------------------------------

def _critico_colpitts(l, c1, c2, r):
    s, w, gm = sympy.symbols("s w gm", positive=True)
    # Nudos b (C2 a masa) y c (C1 y R a masa, gm·vb sale de c); L entre b y c.
    m = sympy.Matrix([[s * c2 + 1 / (s * l), -1 / (s * l)],
                      [gm - 1 / (s * l), 1 / r + s * c1 + 1 / (s * l)]])
    car = sympy.numer(sympy.together(m.det()))
    e = sympy.expand(car.subs(s, sympy.I * w))
    sol = sympy.solve([sympy.re(e), sympy.im(e)], [w, gm], dict=True)
    assert len(sol) == 1
    return sol[0][w] / (2 * sympy.pi), sol[0][gm] * r


def _critico_hartley(l1, l2, c, m_mut, r):
    s, w, gm = sympy.symbols("s w gm", positive=True)
    # Par acoplado aditivo con la toma en masa, por sus ecuaciones de rama
    # (corrientes i2 de b y i1 de c, las dos hacia la toma): una corriente que
    # recorre b → toma → c es i2 = i, i1 = −i y tiene que ver L1 + L2 + 2M,
    # así que el término mutuo es −M: v_b = s(L2·i2 − M·i1),
    # v_c = s(L1·i1 − M·i2). Admitancias: inversa de la matriz de
    # inductancias (no el equivalente en T del dominio).
    lmat = sympy.Matrix([[l2, -m_mut], [-m_mut, l1]])
    gamma = lmat.inv() / s
    y = sympy.Matrix([[s * c, -s * c], [gm - s * c, 1 / r + s * c]]) + gamma
    car = sympy.numer(sympy.together(y.det()))
    e = sympy.expand(car.subs(s, sympy.I * w))
    sol = sympy.solve([sympy.re(e), sympy.im(e)], [w, gm], dict=True)
    assert len(sol) == 1
    return sol[0][w] / (2 * sympy.pi), sol[0][gm] * r


COLPITTS = [("10e-6", "1e-9", "1e-9"), ("10e-6", "1e-9", "4e-9"),
            ("2.2e-6", "470e-12", "100e-12")]


@pytest.mark.parametrize("l,c1,c2", COLPITTS)
def test_colpitts_contra_el_polinomio_caracteristico(l, c1, c2):
    with con_precision():
        osc = disena_colpitts(l, c1, c2)
        v = verifica_rf(osc, r="1000")
    _todas(v)
    f_sym, gmr_sym = _critico_colpitts(*(sympy.Rational(x) for x in (l, c1, c2)),
                                       sympy.Integer(1000))
    assert abs(Decimal(str(sympy.N(f_sym, 60))) / osc.f0 - 1) < Decimal("1e-40")
    # La condición del dominio (C2/C1) es la del modelo con C2 en la base.
    assert sympy.nsimplify(gmr_sym) == sympy.Rational(c2) / sympy.Rational(c1)
    assert abs(osc.ganancia_minima / (Decimal(c2) / Decimal(c1)) - 1) < Decimal("1e-25")
    assert abs(v.f_transitorio / osc.f0 - 1) < Decimal("1e-4")


@pytest.mark.parametrize("l1,l2,c,m", [("10e-6", "5e-6", "1e-9", "0"),
                                       ("10e-6", "5e-6", "1e-9", "2e-6"),
                                       ("1e-6", "4e-6", "220e-12", "1.5e-6")])
def test_hartley_contra_el_polinomio_caracteristico(l1, l2, c, m):
    with con_precision():
        osc = disena_hartley(l1, l2, c, m)
        v = verifica_rf(osc, r="1000")
    _todas(v)
    f_sym, gmr_sym = _critico_hartley(*(sympy.Rational(x) for x in (l1, l2, c, m)),
                                      sympy.Integer(1000))
    assert abs(Decimal(str(sympy.N(f_sym, 60))) / osc.f0 - 1) < Decimal("1e-40")
    esperado = (sympy.Rational(l1) + sympy.Rational(m)) / (
        sympy.Rational(l2) + sympy.Rational(m))
    assert sympy.nsimplify(gmr_sym) == esperado
    if Decimal(m) == 0:
        assert v.f_transitorio is not None
        assert abs(v.f_transitorio / osc.f0 - 1) < Decimal("1e-4")
    else:
        # F8-L no tiene acoplamiento: se declara, no se finge.
        assert v.f_transitorio is None and "M ≠ 0" in v.motivo


@pytest.mark.parametrize("factor,arranca", [("0.5", False), ("0.999", False),
                                            ("1.001", True), ("3", True)])
def test_el_sentido_del_arranque_lo_dan_los_polos(factor, arranca):
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "2e-9")
        gm = osc.ganancia_minima / Decimal(1000) * Decimal(factor)
        v = verifica_rf(osc, gm=gm, r="1000", transitorio=False)
    _todas(v)
    assert (v.re_dado > 0) is arranca


def test_cristal_resonancias_y_q_contra_sympy():
    ls, cs, c0, rs, cl = "0.0254", "2.5e-14", "6e-12", "20", "18e-12"
    with con_precision():
        osc = disena_cristal(ls, cs, c0, rs, cl)
        v = verifica_rf(osc, rs=rs, cl=cl)
    _todas(v)
    s = sympy.symbols("s")
    L, CS, C0, CL = (sympy.Rational(x) for x in (ls, cs, c0, cl))
    # Z(s) del BVD sin pérdidas: ceros en ωs, polos en ωp; con CL, el polo de
    # la admitancia total desplaza la serie a ωL.
    z_serie = s * L + 1 / (s * CS)
    y = 1 / z_serie + s * C0
    ceros = sympy.solve(sympy.numer(sympy.together(z_serie)), s)
    polos = sympy.solve(sympy.numer(sympy.together(y)), s)
    con_carga = sympy.solve(sympy.numer(sympy.together(y + s * CL)), s)

    def f_de(raices):
        im = max(sympy.im(r) for r in raices)
        return Decimal(str(sympy.N(im / (2 * sympy.pi), 60)))
    assert abs(v.f_polos / f_de(ceros) - 1) < Decimal("1e-40")
    assert abs(v.fp_polos / f_de(polos) - 1) < Decimal("1e-40")
    assert abs(v.fl_polos / f_de(con_carga) - 1) < Decimal("1e-40")
    # Q de la serie RLC: ωs·Ls/Rs (exacto para el par de polos).
    q = sympy.sqrt(1 / (L * CS)) * L / sympy.Rational(rs)
    assert abs(v.q_polos / Decimal(str(sympy.N(q, 60))) - 1) < Decimal("1e-40")


def test_pierce_cerca_de_fl_y_gm_critica_contra_sympy():
    ls, cs, c0, rs = "0.0254", "2.5e-14", "6e-12", "20"
    c1, c2, r = "33e-12", "33e-12", "2000"
    with con_precision():
        osc = disena_cristal(ls, cs, c0, rs)
        v = verifica_rf(osc, rs=rs, pierce=(c1, c2, r))
    _todas(v)
    assert v.gm_critica_pierce is not None
    # Oráculo: el polinomio característico del Pierce con sympy (ecuaciones
    # nodales escritas aquí) y sus raíces con `nroots` a 50 cifras, sin el MNA
    # ni Durand-Kerner del dominio. En la gm crítica del dominio el par
    # dominante está sobre el eje; un poco por debajo, a la izquierda, y un
    # poco por encima, a la derecha.
    sv = sympy.symbols("s")
    L, CS, C0, RS, C1, C2, R = (sympy.Rational(x) for x in (ls, cs, c0, rs, c1, c2, r))

    def dominante(gm):
        yx = 1 / (sv * L + RS + 1 / (sv * CS)) + sv * C0    # cristal entre a y b
        m = sympy.Matrix([[sv * C1 + yx, -yx], [gm - yx, sv * C2 + 1 / R + yx]])
        car = sympy.Poly(sympy.numer(sympy.together(m.det())), sv)
        raices = car.nroots(n=50, maxsteps=500)
        return max((z for z in raices if sympy.im(z) > 0), key=sympy.re)

    gm_c = sympy.Rational(str(v.gm_critica_pierce))
    p = dominante(gm_c)
    assert abs(sympy.re(p)) / abs(p) < sympy.Rational(1, 10 ** 15)
    f = sympy.im(p) / (2 * sympy.pi)
    assert abs(Decimal(str(sympy.N(f, 40))) / v.f_pierce - 1) < Decimal("1e-15")
    assert sympy.re(dominante(gm_c * (1 - sympy.Rational(1, 10 ** 6)))) < 0
    assert sympy.re(dominante(gm_c * (1 + sympy.Rational(1, 10 ** 6)))) > 0
    assert abs(v.pierce_ppm) < 100


def test_mutacion_de_f0_hace_fallar_la_verificacion():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "1e-9")
        falso = dataclasses.replace(osc, f0=osc.f0 * Decimal("1.001"))
        v = verifica_rf(falso, r="1000")
    fallos = {t for t, ok, _d in v.verificacion if not ok}
    assert "la frecuencia natural coincide con la fórmula" in fallos
    assert "el transitorio oscila a la frecuencia de la fórmula" in fallos


def test_mutacion_de_la_condicion_hace_fallar_la_verificacion():
    """Con la condición invertida (C1/C2) el par no queda sobre el eje."""
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        falso = dataclasses.replace(osc, ganancia_minima=Decimal("0.25"))
        v = verifica_rf(falso, r="1000", transitorio=False)
    fallos = {t for t, ok, _d in v.verificacion if not ok}
    assert "en la condición crítica el par dominante está sobre el eje jω" in fallos


def test_mutacion_del_cristal_hace_fallar_la_verificacion():
    with con_precision():
        osc = disena_cristal("0.0254", "2.5e-14", "6e-12")
        falso = dataclasses.replace(osc, f0=osc.f0 * Decimal("1.000001"))
        v = verifica_rf(falso)
    assert not all(ok for _t, ok, _d in v.verificacion)


def test_entradas_invalidas():
    with con_precision():
        wien = disena_wien("10e3", "16e-9", "10e3", "25e3")
        osc = disena_colpitts("10e-6", "1e-9", "1e-9")
        xtal = disena_cristal("0.0254", "2.5e-14", "6e-12")
    with pytest.raises(EntradaInvalida):
        verifica_rf(wien)
    with pytest.raises(EntradaInvalida):
        verifica_rf("colpitts")
    with pytest.raises(EntradaInvalida):
        verifica_rf(osc, r="0")
    with pytest.raises(EntradaInvalida):
        verifica_rf(osc, gm="-1")
    with pytest.raises(EntradaInvalida):
        verifica_rf(xtal, cl="0")
    with pytest.raises(EntradaInvalida):
        verifica_rf(xtal, rs="-5")
    # Pierce sin Rs: la gm crítica sería 0; se declara, no se inventa.
    with con_precision():
        v = verifica_rf(xtal, pierce=("33e-12", "33e-12", "2000"))
    assert v.gm_critica_pierce is None
    assert any(not ok and "Pierce" in t for t, ok, _d in v.verificacion)
