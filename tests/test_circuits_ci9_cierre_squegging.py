# SPDX-License-Identifier: MIT
"""Cierre de CI-9: criterio de estabilidad de la amplitud («squegging»).

`osciladores_rf_real.estabilidad_amplitud` linealiza el sistema promediado
(envolvente + red de polarización en banda base) del Colpitts real. Aquí, sin
ngspice:

- **sympy** rehace el modelo desde las ecuaciones del docstring, sin
  `matriz`, ni Faddeev-LeVerrier, ni Durand-Kerner: la `G` y la `ω` del
  régimen por `nsolve` sobre las nodales del esquema de libro (con
  `rπ = 1/(G/β + 1/RB)`), `σ' = Re(−P_G/P_s)` por derivación implícita, `x`
  por `mpmath.findroot` con `besseli`, y `det(s·M − A)/det(M)`.
- **forma cerrada** del umbral sin `CB`: `CE_crít = 1/(α·σ'·x·(g·I1/I0 + g'))`.
- **falla cerrado**: con `CE` que no desacopla el emisor o con polos
  rápidos, `estable` es `None`; el cristal no se acepta, ni CB en el Hartley
  (su squegging está en `test_circuits_ci9_squegging_hartley.py`).

Los contrastes con el BJT real están en `test_circuits_ci9_cierre_squegging_ngspice.py`.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

sympy = pytest.importorskip("sympy")
mpmath = pytest.importorskip("mpmath")

_T = "300.15"
L, C1, C2, RC = "10e-6", "1e-9", "4e-9", "1000"
# (I, CE, CB, RB, β): el montaje del contraste de amplitud de la ola 37 y el
# del umbral (estable con 0,1 µF, squegging con 10 µF).
CASOS = [("3e-4", "100e-9", "1e-6", "1e7", "1e5"),
         ("1e-3", "1e-7", "100e-9", "1000", "1e5"),
         ("1e-3", "1e-5", "100e-9", "1000", "1e5")]
# Polarización por divisor: emisor por RE ∥ CE (RB es el Thévenin del divisor).
CASOS_RE = [("1e-3", "1e-7", "100e-9", "1000", "1e5", "1000"),
            ("1e-3", "1e-5", "100e-9", "1000", "1e5", "100"),
            ("3e-4", "100e-9", "1e-6", "1e5", "1e5", "4700")]


def _osc():
    with con_precision():
        return disena_colpitts(L, C1, C2)


def _dominio(i, ce, cb, rb, beta, re=None):
    with con_precision():
        return R.estabilidad_amplitud(_osc(), RC, i, ce, cb=cb, r_base=rb, beta=beta,
                                      r_emisor=re, temperatura=_T)


def _oraculo(i, ce, cb, rb, beta, re=None):
    """Coeficientes ascendentes de det(sI − N) y la decisión, desde cero."""
    mpmath.mp.dps = 60
    s, G = sympy.symbols("s G")
    l, c1, c2, r = (sympy.Rational(v) for v in (L, C1, C2, RC))
    b_, rb_ = sympy.Rational(beta), sympy.Rational(rb)
    gpi = G / b_ + 1 / rb_
    # Nodales (vb, vc), gm·vb del colector a masa: el determinante.
    m = sympy.Matrix([[s * c2 + gpi + 1 / (s * l), -1 / (s * l)],
                      [G - 1 / (s * l), s * c1 + 1 / r + 1 / (s * l)]])
    P = sympy.expand(sympy.fraction(sympy.together(m.det()))[0])
    w0 = 1 / sympy.sqrt(l * c1 * c2 / (c1 + c2))
    wv, Gv = sympy.symbols("w Gv", real=True)
    pj = sympy.expand(P.subs({s: sympy.I * wv, G: Gv}))
    sol = sympy.nsolve([sympy.re(pj), sympy.im(pj)], [wv, Gv],
                       [sympy.N(w0, 60), 4 / r], prec=60)
    w, g0 = sol[0], sol[1]
    ds = (-sympy.diff(P, G) / sympy.diff(P, s)).subs({s: sympy.I * w, G: g0})
    sp = sympy.re(sympy.N(ds, 60))
    kb = mpmath.mpf("1.380649e-23") * mpmath.mpf(_T) / mpmath.mpf("1.602176634e-19")
    ie = mpmath.mpf(i)
    x = mpmath.findroot(lambda z: ie / kb * 2 * mpmath.besseli(1, z)
                        / (z * mpmath.besseli(0, z)) - mpmath.mpf(str(g0)), 5)
    i0, i1 = mpmath.besseli(0, x), mpmath.besseli(1, x)
    g = 2 * i1 / (x * i0)
    dg = mpmath.diff(lambda z: 2 * mpmath.besseli(1, z) / (z * mpmath.besseli(0, z)), x)
    vc, vb, ve, dx = sympy.symbols("vc vb ve dx")
    alfa = b_ / (b_ + 1)
    cb_, ce_ = sympy.Rational(cb), sympy.Rational(ce)
    num = lambda v: sympy.Float(str(v), 60)  # noqa: E731
    dI = num(ie * i1 / i0) * dx + num(ie / kb) * (vb - ve)
    # M·y' = A·y con y = (vc, vb, ve, dx), escrito ecuación a ecuación.
    fuga = 0 if re is None else ve / sympy.Rational(re)
    rhs = [-vc / r - dI, -vb / rb_ - dI / b_, dI / alfa - fuga,
           num(sp) * num(x) * (num(g / kb) * dI + num(ie / kb * dg) * dx)]
    y = [vc, vb, ve, dx]
    A = sympy.Matrix([[sympy.diff(f, v) for v in y] for f in rhs])
    M = sympy.Matrix([[c1 + cb_, -cb_, 0, 0], [-cb_, c2 + cb_, 0, 0],
                      [0, 0, ce_, 0], [0, 0, 0, 1]])
    car = (M.inv() * A).charpoly(s)
    coef = [sympy.N(c, 50) for c in reversed(car.all_coeffs())]
    raices = car.nroots(n=40, maxsteps=200)
    return coef, all(sympy.re(z) < 0 for z in raices), sp, x


@pytest.mark.parametrize("caso", CASOS + CASOS_RE)
def test_polinomio_caracteristico_contra_sympy(caso):
    e = _dominio(*caso)
    coef, estable, sp, x = _oraculo(*caso)
    assert abs(float(e.sigma_prima) / float(sp) - 1) < 1e-12
    assert abs(float(e.x) / float(x) - 1) < 1e-12
    for k, (d, o) in enumerate(zip(e.coeficientes, coef)):
        assert abs(Decimal(str(o)) - d) <= Decimal("1e-15") * abs(d), (k, d, o)
    assert e.estable is estable


def test_el_umbral_sin_cb_es_la_forma_cerrada():
    with con_precision():
        e = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "3e-9", temperatura=_T)
    fila = [v for v in e.verificacion if v[0].startswith("sin CB")][0]
    assert fila[1], fila[2]
    # Sin CB y sin β: α = 1. La cerrada con mpmath.
    mpmath.mp.dps = 50
    x = mpmath.mpf(str(e.x))
    i0, i1 = mpmath.besseli(0, x), mpmath.besseli(1, x)
    dg = mpmath.diff(lambda z: 2 * mpmath.besseli(1, z) / (z * mpmath.besseli(0, z)), x)
    cerrada = 1 / (mpmath.mpf(str(e.sigma_prima)) * x * (2 * i1 / (x * i0) * i1 / i0 + dg))
    assert abs(float(e.ce_critica) / float(cerrada) - 1) < 1e-20


def test_re_comparable_a_re_no_tiene_umbral():
    # RE = 1 kΩ con re = VT/I ≈ 517 Ω: det(N) < 0 (silla), inestable con
    # cualquier CE; la forma cerrada y la bisección coinciden en «sin umbral».
    with con_precision():
        e = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "3e-9", r_emisor="1000",
                                   temperatura=_T)
    fila = [v for v in e.verificacion if v[0].startswith("sin CB")][0]
    assert fila[1], fila[2]
    assert e.ce_critica is None and e.estable is not True
    assert any(p.re > 0 and abs(p.im) <= Decimal("1e-20") * p.modulus() for p in e.polos)


@pytest.mark.parametrize("re", ["10000", "100000"])
def test_umbral_sin_cb_con_re_es_la_forma_cerrada(re):
    with con_precision():
        e = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "3e-9", r_emisor=re,
                                   temperatura=_T)
    fila = [v for v in e.verificacion if v[0].startswith("sin CB")][0]
    assert fila[1], fila[2]
    # Traza de 2×2 en mpmath: CE_crít = (1 + re/RE)/(σ'·x·k) con α = 1.
    mpmath.mp.dps = 50
    x = mpmath.mpf(str(e.x))
    i0, i1 = mpmath.besseli(0, x), mpmath.besseli(1, x)
    dg = mpmath.diff(lambda z: 2 * mpmath.besseli(1, z) / (z * mpmath.besseli(0, z)), x)
    k = 2 * i1 / (x * i0) * i1 / i0 + dg
    r_e = mpmath.mpf("1.380649e-23") * mpmath.mpf(_T) / mpmath.mpf("1.602176634e-19") / mpmath.mpf("5e-5")
    assert -dg > r_e * k / mpmath.mpf(re)                    # det > 0: hay umbral
    cerrada = (1 + r_e / mpmath.mpf(re)) / (mpmath.mpf(str(e.sigma_prima)) * x * k)
    assert abs(float(e.ce_critica) / float(cerrada) - 1) < 1e-20
    # RE sube el umbral frente a la fuente de corriente.
    with con_precision():
        f = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "3e-9", temperatura=_T)
    assert e.ce_critica > f.ce_critica


def test_con_la_base_fija_ce_grande_da_squegging():
    # Sin CB la base no sigue al colector: por encima del umbral la traza
    # es positiva. R = 10 kΩ e I = 50 µA dejan una ventana en la que CE
    # desacopla el emisor y aún es estable (de 1,7 a 6,3 nF).
    with con_precision():
        bajo = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "3e-9", temperatura=_T)
        alto = R.estabilidad_amplitud(_osc(), "10000", "5e-5", "1e-8", temperatura=_T)
    assert bajo.estable is True and bajo.ce < bajo.ce_critica
    assert alto.estable is False and alto.ce > alto.ce_critica


def test_sin_ventana_no_hay_veredicto_estable():
    # R = 1 kΩ, I = 0,3 mA y base fija: el umbral (7,7 nF) queda por debajo
    # de la CE que desacopla el emisor (≈ 10 nF). Por debajo del umbral falla
    # «masa de señal»; por encima, los polos rápidos. Nunca «estable».
    with con_precision():
        for ce in ("4e-9", "100e-9"):
            e = R.estabilidad_amplitud(_osc(), RC, "3e-4", ce, temperatura=_T)
            assert e.estable is not True, ce


def test_falla_cerrado_si_el_emisor_no_esta_a_masa_de_senal():
    with con_precision():
        e = R.estabilidad_amplitud(_osc(), RC, "3e-4", "1e-10", cb="1e-6",
                                   r_base="1e7", beta="1e5", temperatura=_T)
    assert e.estable is None
    assert not [v for v in e.verificacion if "masa de señal" in v[0]][0][1]


def test_colpitts_o_hartley_sin_cb():
    with con_precision():
        osc = disena_hartley("10e-6", "10e-6", "1e-9")
        with pytest.raises(EntradaInvalida):
            R.estabilidad_amplitud(osc, RC, "3e-4", "1e-7", cb="1e-6", temperatura=_T)
        cristal = disena_cristal("10e-3", "25e-15", "5e-12", "20")
        with pytest.raises(EntradaInvalida):
            R.estabilidad_amplitud(cristal, RC, "3e-4", "1e-7", temperatura=_T)


def test_routh_detecta_inestables_y_pivote_nulo():
    D = Decimal
    # (s + 1)(s + 2)(s + 3): estable; s³ + s² − s + 1: inestable; s² + 1: pivote 0.
    assert R._hurwitz([D(6), D(11), D(6), D(1)]) is True
    assert R._hurwitz([D(1), D(-1), D(1), D(1)]) is False
    assert R._hurwitz([D(1), D(0), D(1)]) is None
