# SPDX-License-Identifier: MIT
"""CI-9 ola 37: osciladores de RF con el transistor real.

Oráculos independientes del dominio:

- **sympy**: ecuaciones nodales del esquema de libro con `rπ`, `ro`, `Cπ`,
  `Cμ` (y el par acoplado por su matriz de inductancias en el Hartley),
  determinante exacto en `QQ[s, gm]`, `s = jω`, `gm` despejada de la parte
  real y raíces del resto con `nroots` a 60 cifras. No usa el MNA en `s`,
  ni Durand-Kerner, ni la eliminación del dominio.
- **mpmath**: `besseli` y `findroot` para la función descriptiva.
- **cerrada**: el punto Q de Ebers-Moll en activa (`IC = β·I/(β+1)`).
- **recurrencia de la trapezoidal**: la frecuencia y la tasa de crecimiento
  que un integrador trapezoidal tiene que dar para un polo `p` dado.
- **mutaciones**: el acoplamiento invertido y un polo falseado hacen fallar
  las filas que lo vigilan.

Los contrastes con ngspice (BJT real, amplitud, Pierce) están en
`test_circuits_ci9_ola37_ngspice.py`.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf as O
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


def _todas(v) -> None:
    fallos = [(t, d) for t, ok, d in v.verificacion if not ok]
    assert not fallos, fallos


def _q(x):
    return None if x is None else sympy.Rational(x)


# ---------------------------------------------------------------------------
# Oráculo simbólico de la gm crítica con parásitos
# ---------------------------------------------------------------------------

def _y_parasitos(s, rpi, ro, cpi, cmu):
    """Admitancias nodales que añade el híbrido-π en los nudos (b, c)."""
    y = sympy.zeros(2, 2)
    if rpi is not None:
        y[0, 0] += 1 / rpi
    if ro is not None:
        y[1, 1] += 1 / ro
    if cpi is not None:
        y[0, 0] += s * cpi
    if cmu is not None:
        y += sympy.Matrix([[s * cmu, -s * cmu], [-s * cmu, s * cmu]])
    return y


def _critica_sympy(y_de_s):
    """`(gm, ω)` del primer cruce con gm > 0 de det(Y(s, gm)) por s = jω."""
    s = sympy.symbols("s")
    w, gm = sympy.symbols("w gm", real=True)
    car = sympy.numer(sympy.together(y_de_s(s, gm).det()))
    e = sympy.expand(car.subs(s, sympy.I * w))
    re_, im_ = sympy.re(e), sympy.im(e)
    # gm entra lineal en una de las dos partes (según el esquema); se
    # despeja de la que la contiene y se sustituye en la otra.
    p_re = sympy.Poly(re_, gm)
    if p_re.degree() < 1:
        re_, im_ = im_, re_
        p_re = sympy.Poly(re_, gm)
    a0, a1 = p_re.coeff_monomial(1), p_re.coeff_monomial(gm)
    gm_w = -a0 / a1
    resto = sympy.numer(sympy.together(im_.subs(gm, gm_w)))
    poli = sympy.Poly(sympy.expand(resto), w)
    cruces = []
    for raiz in poli.nroots(n=60, maxsteps=400):
        if abs(sympy.im(raiz)) > 1e-30 * abs(raiz) or sympy.re(raiz) <= 0:
            continue
        wr = sympy.re(raiz)
        g = sympy.N(gm_w.subs(w, wr), 60)
        if g > 0:
            cruces.append((g, wr))
    cruces.sort(key=lambda t: t[0])
    return cruces[0]


def _colpitts_sympy(l, c1, c2, r, rpi=None, ro=None, cpi=None, cmu=None):
    l, c1, c2, r = (_q(x) for x in (l, c1, c2, r))
    rpi, ro, cpi, cmu = (_q(x) for x in (rpi, ro, cpi, cmu))

    def y(s, gm):
        base = sympy.Matrix([[s * c2 + 1 / (s * l), -1 / (s * l)],
                             [gm - 1 / (s * l), 1 / r + s * c1 + 1 / (s * l)]])
        return base + _y_parasitos(s, rpi, ro, cpi, cmu)
    return _critica_sympy(y)


def _hartley_sympy(l1, l2, c, m, r, rpi=None, ro=None, cpi=None, cmu=None):
    l1, l2, c, m, r = (_q(x) for x in (l1, l2, c, m, r))
    rpi, ro, cpi, cmu = (_q(x) for x in (rpi, ro, cpi, cmu))
    lmat = sympy.Matrix([[l2, -m], [-m, l1]])

    def y(s, gm):
        base = sympy.Matrix([[s * c, -s * c], [gm - s * c, 1 / r + s * c]]) \
            + lmat.inv() / s
        return base + _y_parasitos(s, rpi, ro, cpi, cmu)
    return _critica_sympy(y)


PARASITOS = [
    dict(rpi="2600"),
    dict(rpi="2600", ro="100000"),
    dict(rpi="2600", ro="100000", cpi="10e-12", cmu="2e-12"),
    dict(cpi="47e-12", cmu="5e-12"),
    dict(rpi="500", ro="20000", cpi="100e-12", cmu="10e-12"),
]


def _transistor(d):
    return O.Transistor(**{k: Decimal(v) for k, v in d.items()})


@pytest.mark.parametrize("par", PARASITOS)
@pytest.mark.parametrize("l,c1,c2", [("10e-6", "1e-9", "4e-9"),
                                     ("2.2e-6", "470e-12", "100e-12")])
def test_colpitts_gm_critica_con_parasitos_contra_sympy(l, c1, c2, par):
    with con_precision():
        osc = disena_colpitts(l, c1, c2)
        a = R.arranque_real(osc, "1000", _transistor(par))
    _todas(a)
    g_sym, w_sym = _colpitts_sympy(l, c1, c2, "1000", **par)
    assert abs(a.gm_critica / Decimal(str(g_sym)) - 1) < Decimal("1e-25")
    w_dom = a.f_critica * 2 * Decimal(str(sympy.N(sympy.pi, 60)))
    assert abs(w_dom / Decimal(str(w_sym)) - 1) < Decimal("1e-25")
    # rπ y ro cargan el tanque: la gm crítica sube sobre la ideal.
    if "rpi" in par or "ro" in par:
        assert a.gm_critica > a.gm_ideal


@pytest.mark.parametrize("par", PARASITOS[:3])
@pytest.mark.parametrize("l1,l2,c,m", [("10e-6", "5e-6", "1e-9", "0"),
                                       ("10e-6", "5e-6", "1e-9", "2e-6")])
def test_hartley_gm_critica_con_parasitos_contra_sympy(l1, l2, c, m, par):
    with con_precision():
        osc = disena_hartley(l1, l2, c, m)
        a = R.arranque_real(osc, "1000", _transistor(par))
    _todas(a)
    g_sym, w_sym = _hartley_sympy(l1, l2, c, m, "1000", **par)
    assert abs(a.gm_critica / Decimal(str(g_sym)) - 1) < Decimal("1e-25")
    w_dom = a.f_critica * 2 * Decimal(str(sympy.N(sympy.pi, 60)))
    assert abs(w_dom / Decimal(str(w_sym)) - 1) < Decimal("1e-25")


def test_sin_parasitos_se_recupera_la_condicion_ideal():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        a = R.arranque_real(osc, "1000", None)
    _todas(a)
    assert abs(a.gm_critica / a.gm_ideal - 1) < Decimal("1e-30")
    assert abs(a.f_critica / a.f_ideal - 1) < Decimal("1e-30")


@pytest.mark.parametrize("factor,arranca", [("0.99", False), ("1.01", True)])
def test_margen_y_sentido_del_arranque(factor, arranca):
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        tr = _transistor(PARASITOS[2])
        g = R.arranque_real(osc, "1000", tr).gm_critica
        a = R.arranque_real(osc, "1000", tr, gm=g * Decimal(factor))
    _todas(a)
    assert (a.margen > 1) is arranca


def test_transitorio_en_la_gm_critica_con_parasitos():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        a = R.arranque_real(osc, "1000", _transistor(PARASITOS[2]),
                            transitorio=True)
    _todas(a)
    assert abs(a.deriva_transitorio) < Decimal("0.01")


def test_no_oscila_si_rpi_mata_el_lazo():
    # rπ = 1 Ω en paralelo con C2 hunde la base: no hay cruce con gm finita
    # razonable o la gm es enorme; se declara o se informa, no se inventa.
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        try:
            a = R.arranque_real(osc, "1000", O.Transistor(rpi=Decimal(1)))
        except EntradaInvalida:
            return
    g_sym, _w = _colpitts_sympy("10e-6", "1e-9", "4e-9", "1000", rpi="1")
    assert abs(a.gm_critica / Decimal(str(g_sym)) - 1) < Decimal("1e-25")


def test_entradas_invalidas():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        with pytest.raises(EntradaInvalida):
            R.arranque_real(osc, "0", None)
        with pytest.raises(EntradaInvalida):
            R.arranque_real(osc, "1000", O.Transistor(rpi=Decimal(-1)))
        with pytest.raises(EntradaInvalida):
            R.arranque_real(disena_cristal("0.0254", "2.5e-14", "6e-12"),
                            "1000", None)
        with pytest.raises(EntradaInvalida):
            R.hibrido_pi("0", "100")


# ---------------------------------------------------------------------------
# Polarización e híbrido-π
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("beta", ["50", "100", "400"])
def test_punto_q_contra_ebers_moll_cerrado(beta):
    with con_precision():
        q = R.punto_q("10", "1000", "1e-3", "1e5", beta=beta)
        vt = R.tension_termica("300.15")
    b = Decimal(beta)
    # Fuente de corriente en el emisor: IE = I; en activa IC = β·IE/(β+1)
    # salvo la corriente inversa de la unión BC (~IS, 1e-15 A).
    ic = Decimal("1e-3") * b / (b + 1)
    assert abs(q.ic / ic - 1) < Decimal("1e-9")
    assert abs(q.ib / (ic / b) - 1) < Decimal("1e-6")
    # VBE = VT·ln(IC/IS + 1) (Ebers-Moll directo).
    vbe = vt * (ic / Decimal("1e-15") + 1).ln()
    assert abs(q.vbe - vbe) < Decimal("1e-9")
    with con_precision():
        assert abs(q.gm / (q.ic / vt) - 1) < Decimal("1e-40")
    assert q.vce > Decimal("0.3")


def test_hibrido_pi_formulas():
    with con_precision():
        gm, tr = R.hibrido_pi("1e-3", "100", va="50", vce="5", r_base="10000",
                              cpi="10e-12", cmu="2e-12")
        vt = R.tension_termica("300.15")
    assert abs(gm / (Decimal("1e-3") / vt) - 1) < Decimal("1e-25")
    with con_precision():
        rpi = Decimal(100) / gm
        assert abs(tr.rpi / (rpi * 10000 / (rpi + 10000)) - 1) < Decimal("1e-45")
    assert tr.ro == Decimal(55) / Decimal("1e-3")
    assert tr.cpi == Decimal("10e-12") and tr.cmu == Decimal("2e-12")


# ---------------------------------------------------------------------------
# Función descriptiva
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("x", ["0.001", "0.5", "1", "5.2", "20", "60"])
def test_bessel_contra_mpmath(x):
    mpmath.mp.dps = 60
    with con_precision():
        for n in (0, 1):
            serie, cuad = R.bessel_i(n, x)
            ref = Decimal(mpmath.nstr(mpmath.besseli(n, mpmath.mpf(x)), 55))
            assert abs(serie / ref - 1) < Decimal("1e-40")
            assert abs(cuad / ref - 1) < Decimal("1e-40")


@pytest.mark.parametrize("i_pol", ["1.2e-4", "3e-4", "1e-3"])
def test_amplitud_ideal_contra_mpmath(i_pol):
    mpmath.mp.dps = 60
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        a = R.amplitud_estabilizada(osc, "1000", i_pol)
        vt = R.tension_termica("300.15")
    _todas(a)
    gm0 = mpmath.mpf(i_pol) / mpmath.mpf(str(vt))
    objetivo = mpmath.mpf(4) / 1000                     # C2/(C1·R)

    def f(x):
        return gm0 * 2 * mpmath.besseli(1, x) / (x * mpmath.besseli(0, x)) - objetivo
    x = mpmath.findroot(f, (mpmath.mpf("1e-6"), mpmath.mpf(200)), solver="anderson")
    assert abs(a.x / Decimal(mpmath.nstr(x, 50)) - 1) < Decimal("1e-25")
    # En el Colpitts ideal la amplitud del colector es la de la base · C2/C1.
    assert abs(a.v_colector / (a.v_base * 4) - 1) < Decimal("1e-25")


def test_amplitud_con_beta_es_autoconsistente_contra_sympy():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        a = R.amplitud_estabilizada(osc, "1000", "3e-4", beta="100",
                                    r_base="47000")
    _todas(a)
    # Con rπ = (β/G) ∥ R_base, sympy da la gm crítica y tiene que ser G.
    rpi = 1 / (Decimal(a.g_efectiva) / 100 + Decimal(1) / 47000)
    g_sym, _w = _colpitts_sympy("10e-6", "1e-9", "4e-9", "1000", rpi=str(rpi))
    assert abs(a.gm_critica / Decimal(str(g_sym)) - 1) < Decimal("1e-20")
    assert abs(a.g_efectiva / a.gm_critica - 1) < Decimal("1e-25")


def test_amplitud_no_arranca_si_la_polarizacion_no_llega():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        with pytest.raises(EntradaInvalida, match="no arranca"):
            # gm0 = 1e-5/0,0259 = 0,39 mS < 4 mS de la crítica
            R.amplitud_estabilizada(osc, "1000", "1e-5")


def test_amplitud_avisa_saturacion():
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        a = R.amplitud_estabilizada(osc, "1000", "5e-3", vce="1")
    fila = [ok for t, ok, _d in a.verificacion if "satura" in t]
    assert fila == [False]


# ---------------------------------------------------------------------------
# Hartley con M ≠ 0 en transitorio (transformador ideal)
# ---------------------------------------------------------------------------

def _f_trapezoidal(f, por_ciclo):
    pi = Decimal(str(sympy.N(sympy.pi, 60)))
    w = 2 * pi * f
    h = 1 / (f * por_ciclo)
    return Decimal(str(sympy.N(2 / sympy.Rational(str(h)) * sympy.atan(
        sympy.Rational(str(w * h / 2))), 60))) / (2 * pi)


@pytest.mark.parametrize("l1,l2,c,m", [("10e-6", "5e-6", "1e-9", "2e-6"),
                                       ("1e-6", "4e-6", "220e-12", "1.5e-6"),
                                       ("4e-6", "1e-6", "1e-9", "2e-6")])
def test_hartley_acoplado_en_transitorio(l1, l2, c, m):
    with con_precision():
        osc = disena_hartley(l1, l2, c, m)
        v = O.verifica_rf(osc, r="1000")
    _todas(v)
    assert v.f_transitorio is not None and v.motivo == ""
    # La trapezoidal no amortigua sobre jω y lleva ω a (2/h)·atan(ωh/2).
    assert abs(v.f_transitorio / _f_trapezoidal(osc.f0, 400) - 1) < Decimal("1e-6")
    assert abs(v.deriva_amplitud) < Decimal("1e-3")


def test_mutacion_acoplamiento_invertido(monkeypatch):
    # Con n = −M/L2 el par es sustractivo (L1 + L2 − 2M): la frecuencia del
    # transitorio deja de ser la de la fórmula y la fila lo dice.
    original = O.circuito_hartley_acoplado

    def invertido(osc, gm, r, ic=None, transistor=None):
        c = original(osc, gm, r, ic, transistor)
        for comp in c.components:
            if comp.type.upper() == "T":
                object.__setattr__(comp, "value", type(comp.value)(
                    -comp.value.value, comp.value.unit))
        return c
    monkeypatch.setattr(O, "circuito_hartley_acoplado", invertido)
    with con_precision():
        osc = disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")
        try:
            v = O.verifica_rf(osc, r="1000", ciclos=6)
        except EntradaInvalida:
            return
    filas = {t: ok for t, ok, _d in v.verificacion}
    assert not all(filas.values())


def test_acoplamiento_no_fisico():
    with con_precision():
        # M² > L1·L2
        from academic_core.domain.engineering.circuits.osciladores import Oscilador
        osc = disena_hartley("1e-6", "1e-6", "1e-9", "0.5e-6")
        valores = tuple((n, Decimal("2e-6") if n == "M" else v, u)
                        for n, v, u in osc.componentes)
        import dataclasses
        malo = dataclasses.replace(osc, componentes=valores)
        assert isinstance(malo, Oscilador)
        with pytest.raises(EntradaInvalida):
            O.circuito_hartley_acoplado(malo, Decimal("0.001"), Decimal(1000))


# ---------------------------------------------------------------------------
# Pierce: crecimiento en transitorio
# ---------------------------------------------------------------------------

def _pierce_sympy(ls, cs, c0, rs, c1, c2, r, gm):
    s = sympy.symbols("s")
    ls, cs, c0, rs, c1, c2, r, gm = (sympy.Rational(x) for x in
                                     (ls, cs, c0, rs, c1, c2, r, gm))
    # Nudos a (entrada), b (salida); rama motional a–b: Z = s·Ls + Rs + 1/(s·Cs).
    ym = 1 / (s * ls + rs + 1 / (s * cs))
    y = sympy.Matrix([[s * c1 + s * c0 + ym, -s * c0 - ym],
                      [gm - s * c0 - ym, s * c2 + 1 / r + s * c0 + ym]])
    car = sympy.Poly(sympy.numer(sympy.together(y.det())), s)
    raices = car.nroots(n=60, maxsteps=500)
    return max((x for x in raices if sympy.im(x) > 0), key=lambda x: sympy.re(x))


@pytest.mark.slow
def test_pierce_crece_a_la_tasa_del_polo():
    ls, cs, c0, rs = "0.0254", "2.5e-14", "6e-12", "20"
    with con_precision():
        osc = disena_cristal(ls, cs, c0, rs)
        c = R.crecimiento_pierce(osc, ("33e-12", "33e-12", "2000"), rs,
                                 ciclos=60, por_ciclo=100, descarte=20)
    _todas(c)
    p = _pierce_sympy(ls, cs, c0, rs, "33e-12", "33e-12", "2000", str(c.gm))
    assert abs(c.sigma_polo / Decimal(str(sympy.re(p))) - 1) < Decimal("1e-25")
    # Q ~ 1e5: el crecimiento por ciclo es ~5e-5 y aun así se mide al 1e-5.
    assert abs(c.sigma_medida / c.sigma_trapezoidal - 1) < Decimal("1e-5")
    assert abs(c.f_medida / c.f_trapezoidal - 1) < Decimal("1e-6")


@pytest.mark.slow
def test_pierce_por_debajo_de_la_critica_decae():
    ls, cs, c0, rs = "0.0254", "2.5e-14", "6e-12", "20"
    with con_precision():
        osc = disena_cristal(ls, cs, c0, rs)
        c = R.crecimiento_pierce(osc, ("33e-12", "33e-12", "2000"), rs,
                                 factor="0.5", ciclos=60, por_ciclo=100,
                                 descarte=20)
    _todas(c)
    assert c.sigma_medida < 0 and c.sigma_polo < 0


def test_validez_del_primer_armonico():
    with con_precision():
        col = R.amplitud_estabilizada(disena_colpitts("10e-6", "1e-9", "4e-9"),
                                      "1000", "3e-4")
        har = R.amplitud_estabilizada(disena_hartley("10e-6", "5e-6", "1e-9", "2e-6"),
                                      "1000", "1e-4")
    clave = "la aproximación de primer armónico vale (armónicos en la base ≤ 5 %)"
    assert dict((t, ok) for t, ok, _d in col.verificacion)[clave] is True
    assert dict((t, ok) for t, ok, _d in har.verificacion)[clave] is False
    # Oráculo del 2º armónico del Colpitts ideal: I2 = 2·I·I2(x)/I0(x) por
    # Z_bc(j2ω) de la red pasiva L, C1∥R, C2 escrita aquí (sympy) y mpmath.
    s = sympy.symbols("s")
    l, c1, c2, r = (sympy.Rational(x) for x in ("10e-6", "1e-9", "4e-9", "1000"))
    y = sympy.Matrix([[s * c2 + 1 / (s * l), -1 / (s * l)],
                      [-1 / (s * l), 1 / r + s * c1 + 1 / (s * l)]])
    # Corriente de 1 A que sale de c: v = Y⁻¹·(0, −1).
    vb = (y.inv() * sympy.Matrix([0, -1]))[0]
    w = 2 * sympy.pi * sympy.Rational(str(col.f))
    z2 = abs(complex(sympy.N(vb.subs(s, 2 * sympy.I * w), 40)))
    mpmath.mp.dps = 50
    x = mpmath.mpf(str(col.x))
    i2 = 2 * mpmath.mpf("3e-4") * mpmath.besseli(2, x) / mpmath.besseli(0, x)
    ref = z2 * float(i2) / float(col.v_base)
    assert abs(float(col.armonicos[0][1]) / ref - 1) < 1e-10
