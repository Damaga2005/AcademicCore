"""Cierre de los ítems de Circuitos que la matriz daba por «no verificado».

Cada calculadora nueva se contrasta con un oráculo **independiente**: otra
derivación o un cálculo numérico que no reutiliza la fórmula cerrada que se
comprueba.

* CI-AN-13, ``calc_dispositivos.calc_gbw_etapa``: H(s) del híbrido-π
  derivada en **sympy** desde las dos KCL y −3 dB buscado con **mpmath**
  ``findroot`` sobre |H(jω)|.
* CI-PW-19, ``calc_dispositivos.calc_red_termica``: nudos resueltos con
  numpy; transitorio de Foster integrado con **scipy** ``solve_ivp`` durante
  muchos periodos y, para τ lentos, marcha exacta periodo a periodo en mpmath.
* CI-PW-16, ``calc_ac.calc_transformador_nucleo``: Faraday integrado con
  **mpmath** ``quad`` (sin la constante 4,44), Ampère con B continuo resuelto
  con numpy e inductancias acopladas (L1, L2, M) medidas en impedancia.
* CI-PW-20, ``optoelectronica.modulo_fotovoltaico`` y
  ``dimensiona_fotovoltaica``: I(V) explícita por la **W de Lambert**
  (mpmath) y MPP por ``findroot`` de d(V·I)/dV; dimensionado por búsqueda
  entera exhaustiva. ``celula_solar`` (ya existente) también se contrasta.
* CI-ME-08, ``calc_dc.calc_puente_galgas``: análisis nodal en **sympy** con
  los hilos como resistencias explícitas y el hilo de medida cargado por un
  voltímetro de Rm → ∞ (límite simbólico).

Límites: los contrastes cubren los casos nombrados y los muestreos sembrados,
no todo el dominio; los modelos (híbrido-π sin rb, Foster unión→ambiente,
diodo único, galgas lineales en ε) son los que declara cada ficha.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import mpmath as mp
import numpy as np
import pytest
import sympy as sp
from scipy.integrate import solve_ivp

from academic_core.domain.engineering.circuits import calc_ac, calc_dc, calc_dispositivos, optoelectronica
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

mp.mp.dps = 40


# -- CI-AN-13: GBW de la etapa en emisor común ----------------------------------


def _h_sympy():
    """H(s) = Vo/Vs desde las dos KCL del híbrido-π (nudo b' y nudo c)."""
    s, gm, rpi, cpi, cmu, rs, rl, vs = sp.symbols("s gm rpi cpi cmu rs rl vs")
    vp, vo = sp.symbols("vp vo")
    kcl_b = (vp - vs) / rs + vp / rpi + s * cpi * vp + s * cmu * (vp - vo)
    kcl_c = gm * vp + vo / rl + s * cmu * (vo - vp)
    sol = sp.solve([kcl_b, kcl_c], [vp, vo], dict=True)[0]
    return sp.lambdify((s, gm, rpi, cpi, cmu, rs, rl), sp.simplify(sol[vo] / vs), "mpmath")


H = _h_sympy()

CASOS_GBW = [
    ("40 mS", "2.5 k", "10 pF", "1 pF", "1 k", "5 k"),
    ("4 mS", "25 k", "2 pF", "0.5 pF", "50", "10 k"),
    ("100 mS", "1 k", "50 pF", "3 pF", "10 k", "1 k"),
    ("1 mS", "100 k", "1 pF", "1 pF", "600", "100 k"),  # Cμ = Cπ: el cero pesa
]


def _val(txt):
    num, *uni = txt.split()
    pref = {"m": D("1e-3"), "p": D("1e-12"), "k": D("1e3")}
    v = D(num)
    if uni and len(uni[0]) > 1 or (uni and uni[0] == "k"):
        v *= pref[uni[0][0]]
    return mp.mpf(str(v))


@pytest.mark.parametrize("caso", CASOS_GBW)
def test_gbw_contra_kcl_en_sympy_y_findroot(caso):
    r = calc_dispositivos.calc_gbw_etapa(*caso)
    assert r.sello.ok
    gm, rpi, cpi, cmu, rs, rl = (_val(x) for x in caso)
    a0 = H(0, gm, rpi, cpi, cmu, rs, rl)
    assert mp.almosteq(mp.mpf(str(r.valor["A0"])), a0, rel_eps=mp.mpf("1e-30"))

    def caida(lf):
        w = 2 * mp.pi * mp.e ** lf
        return abs(H(1j * w, gm, rpi, cpi, cmu, rs, rl)) / abs(a0) - 1 / mp.sqrt(2)

    f_guess = mp.mpf(str(r.valor["fH_ctc"]))
    fh = mp.e ** mp.findroot(caida, mp.log(f_guess))
    assert mp.almosteq(mp.mpf(str(r.valor["fH"])), fh, rel_eps=mp.mpf("1e-25"))
    assert mp.almosteq(mp.mpf(str(r.valor["GBW"])), abs(a0) * fh, rel_eps=mp.mpf("1e-25"))
    # unicidad del −3 dB: |H| es decreciente en ω (muestreo en 6 décadas)
    ws = [2 * mp.pi * fh * mp.mpf(10) ** k for k in np.linspace(-3, 3, 61)]
    mags = [abs(H(1j * w, gm, rpi, cpi, cmu, rs, rl)) for w in ws]
    assert all(b <= a for a, b in zip(mags, mags[1:]))
    # Miller es la cota de un polo: el error se informa, no se esconde
    err = (mp.mpf(str(r.valor["fH_miller"])) - fh) / fh
    assert mp.almosteq(mp.mpf(str(r.valor["error_miller"])), err, rel_eps=mp.mpf("1e-20"))


def test_gbw_dominio():
    with pytest.raises(EntradaInvalida):
        calc_dispositivos.calc_gbw_etapa("40 mS", "2.5 k", "10 pF", "1 pF", "0", "5 k")
    with pytest.raises(EntradaInvalida):
        calc_dispositivos.calc_gbw_etapa("40 mS", "2.5 k", "0 pF", "1 pF", "1 k", "5 k")


# -- CI-PW-19: red térmica -----------------------------------------------------


def test_red_termica_nudos_contra_numpy():
    etapas = [("jc", "0.5"), ("cs", "0.2"), ("sa", "1.8")]
    r = calc_dispositivos.calc_red_termica("20 W", "40", etapas, tjmax="150")
    assert r.sello.ok
    # nudos j, c, s; ambiente fijo: G·T = P·e_j + G_sa·Ta
    g = [1 / 0.5, 1 / 0.2, 1 / 1.8]
    G = np.array([[g[0], -g[0], 0], [-g[0], g[0] + g[1], -g[1]], [0, -g[1], g[1] + g[2]]])
    T = np.linalg.solve(G, np.array([20.0, 0.0, g[2] * 40.0]))
    assert float(r.valor["Tj"]) == pytest.approx(T[0], rel=1e-12)
    temps = dict(r.valor["temperaturas"])
    assert float(temps["jc"]) == pytest.approx(T[1], rel=1e-12)  # carcasa
    assert float(temps["cs"]) == pytest.approx(T[2], rel=1e-12)  # disipador
    assert temps["sa"] == D(40)
    # Pmax: con ella Tj llega justo a Tjmax
    pmax = r.valor["Pmax"]
    r2 = calc_dispositivos.calc_red_termica(f"{pmax} W", "40", etapas)
    assert abs(r2.valor["Tj"] - 150) < D("1e-40")


def _foster_ode(red, p, tp, T, ciclos):
    """Integra C_i dT_i/dt = P(t) − T_i/R_i con scipy, pulso a pulso."""
    y = np.zeros(len(red))
    pico = 0.0
    for _ in range(ciclos):
        for dur, pot in ((tp, p), (T - tp, 0.0)):
            def f(_t, yy, pot=pot):
                return [(pot - yy[i] / R) / (tau / R) for i, (R, tau) in enumerate(red)]
            sol = solve_ivp(f, (0, dur), y, rtol=1e-11, atol=1e-13, method="LSODA")
            y = sol.y[:, -1]
            if pot:
                pico = y.sum()
    return pico


@pytest.mark.parametrize("red,tp,T", [
    ([(0.1, 1e-3), (0.4, 5e-3), (0.8, 2e-2)], 5e-3, 2e-2),
    ([(0.3, 2e-4), (1.2, 3e-3)], 1e-3, 1e-2),
])
def test_pico_periodico_contra_solve_ivp(red, tp, T):
    r = calc_dispositivos.calc_red_termica(
        "10 W", "25", foster=[(str(R), str(t)) for R, t in red], tp=f"{tp} s", periodo=f"{T} s")
    assert r.sello.ok
    pico = _foster_ode(red, 10.0, tp, T, ciclos=60)
    assert float(r.valor["Tj_pico"]) == pytest.approx(25 + pico, rel=1e-7)
    # pulso único: Zθ(tp) = respuesta al escalón truncada en tp
    un_pulso = _foster_ode(red, 10.0, tp, T, ciclos=1)
    assert float(r.valor["Zth_tp"]) * 10 == pytest.approx(un_pulso, rel=1e-7)


def test_pico_periodico_lento_por_marcha_exacta_en_mpmath():
    """τ = 30 s frente a T = 50 ms: miles de ciclos, marcha exacta por ciclo."""
    red = [(mp.mpf("0.1"), mp.mpf("0.001")), (mp.mpf("0.4"), mp.mpf("0.02")), (mp.mpf(2), mp.mpf(30))]
    tp, T, P = mp.mpf("0.005"), mp.mpf("0.05"), mp.mpf(20)
    r = calc_dispositivos.calc_red_termica(
        "20 W", "40", foster=[("0.1", "0.001"), ("0.4", "0.02"), ("2", "30")], tp="5 ms", periodo="50 ms")
    pico = mp.mpf(0)
    for R, tau in red:
        y = mp.mpf(0)
        for _ in range(30000):  # 1500 s = 50 τ del más lento
            y = P * R + (y - P * R) * mp.e ** (-tp / tau)
            ypico = y
            y = y * mp.e ** (-(T - tp) / tau)
        pico += ypico
    assert mp.almosteq(mp.mpf(str(r.valor["Tj_pico"])), 40 + pico, rel_eps=mp.mpf("1e-18"))


def test_red_termica_dominio():
    with pytest.raises(EntradaInvalida):
        calc_dispositivos.calc_red_termica("1 W", "25", foster=[("1", "1")], tp="2 s", periodo="1 s")
    with pytest.raises(EntradaInvalida):
        calc_dispositivos.calc_red_termica("1 W", "25", [("jc", "0")])
    with pytest.raises(EntradaInvalida):
        calc_dispositivos.calc_red_termica("1 W", "25")


# -- CI-PW-16: transformador ---------------------------------------------------


def _rms_faraday(forma, f, N, Ae, Bm):
    """v = N·Ae·dB/dt integrado en un periodo; sin constante de forma."""
    T = 1 / mp.mpf(f)
    if forma == "seno":
        def v(t):
            return N * Ae * Bm * 2 * mp.pi * f * mp.cos(2 * mp.pi * f * t)
        return mp.sqrt(mp.quad(lambda t: v(t) ** 2, [0, T]) / T)
    # B triangular de −Bm a +Bm en T/2: |dB/dt| = 2Bm/(T/2)
    def v(t):
        return N * Ae * (4 * Bm / T) * (1 if t < T / 2 else -1)
    return mp.sqrt(mp.quad(lambda t: v(t) ** 2, [0, T / 2, T]) / T)


@pytest.mark.parametrize("forma", ["seno", "cuadrada"])
def test_faraday_contra_integral(forma):
    r = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", n="18", forma=forma)
    assert r.sello.ok
    ref = _rms_faraday(forma, mp.mpf(50000), 18, mp.mpf("1.25e-4"), mp.mpf("0.1"))
    assert mp.almosteq(mp.mpf(str(r.valor["Vrms"])), ref, rel_eps=mp.mpf("1e-25"))


def test_ejemplo_50_khz_espiras_redondeadas_y_4_44():
    r = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", v="48 V")
    assert r.valor["N_min"] == 18  # 17,29 → 18
    assert r.valor["Bm_con_N_min"] <= D("0.1")
    r17 = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", n="17")
    assert r17.valor["Vrms"] < 48  # con una espira menos no llega
    # 4,44 es el redondeo de π√2: error relativo −6,5e-4
    assert abs(r.valor["error_4_44"] - D("-0.000648889")) < D("1e-9")


def test_lm_contra_ampere_con_b_continuo():
    mu0 = 4e-7 * np.pi
    N, Ae, mur, le, lg = 18, 1.25e-4, 2000, 0.08, 0.0005
    # incógnitas H_nucleo, H_gap, B por amperio: H_n·le + H_g·lg = N, B = μ0μr·H_n = μ0·H_g
    A = np.array([[le, lg, 0], [mu0 * mur, 0, -1], [0, mu0, -1]])
    _hn, _hg, B = np.linalg.solve(A, np.array([N, 0, 0]))
    L = N * B * Ae  # λ/I
    r = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", n="18", mur="2000",
                                          le="0.08 m", lg="0.0005 m")
    assert float(r.valor["Lm_nucleo"]) == pytest.approx(L, rel=1e-12)
    al = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", n="18", al="2.5 uH")
    assert al.valor["Lm_nucleo"] == D("2.5e-6") * 18 * 18


@pytest.mark.parametrize("k", [0.9, 0.99, 0.999])
def test_llk_contra_inductancias_acopladas(k):
    """L1, L2, M = k√(L1L2): Zoc y Zsc medidas; el modelo T reproduce Zsc."""
    L1, L2 = 810e-6, 90e-6  # n = 3
    M = k * np.sqrt(L1 * L2)
    w = 2 * np.pi * 50e3
    # cortocircuito del secundario: I2 = jωM·I1/(jωL2) ⇒ Z = jω(L1 − M²/L2)
    A = np.array([[1j * w * L1, -1j * w * M], [-1j * w * M, 1j * w * L2]])
    i1, _i2 = np.linalg.solve(A, np.array([1.0, 0.0]))
    loc, lsc = L1, (1 / i1).imag / w
    r = calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", loc=f"{loc} H", lsc=f"{lsc} H")
    assert r.sello.ok
    assert float(r.valor["k_acoplo"]) == pytest.approx(k, rel=1e-10)
    l, lm = float(r.valor["Llk"]), float(r.valor["Lm"])
    zt = 1j * w * l + (1j * w * lm * 1j * w * l) / (1j * w * (lm + l))
    assert (zt / (1j * w)).real == pytest.approx(lsc, rel=1e-10)
    assert l + lm == pytest.approx(loc, rel=1e-12)


def test_transformador_dominio():
    with pytest.raises(EntradaInvalida):
        calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", loc="1 mH")
    with pytest.raises(EntradaInvalida):
        calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", loc="1 mH", lsc="2 mH")
    with pytest.raises(EntradaInvalida):
        calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1", forma="triangular", n="1")
    with pytest.raises(EntradaInvalida):
        calc_ac.calc_transformador_nucleo("50 kHz", "1.25e-4", "0.1")


# -- CI-PW-20: fotovoltaica ----------------------------------------------------


def _i_lambert(v, iph, i0, a, rs, rsh):
    if rsh is None:
        x = rs * i0 / a * mp.e ** ((rs * (iph + i0) + v) / a)
        return iph + i0 - a / rs * mp.lambertw(x).real
    k = rs * i0 * rsh / (a * (rs + rsh))
    x = k * mp.e ** (rsh * (rs * iph + rs * i0 + v) / (a * (rs + rsh)))
    return (rsh * (iph + i0) - v) / (rs + rsh) - a / rs * mp.lambertw(x).real


CASOS_FV = [
    # (Iph, I0, n, VT, Rs, Rsh, Ns)
    ("8.2", "1e-9", "1.3", "0.025693", "0.3", "300", 60),
    ("3", "1e-10", "1.1", "0.025852", "0.02", "50", 1),
    ("5", "2e-8", "1.5", "0.025852", "0.5", None, 36),
]


@pytest.mark.parametrize("caso", CASOS_FV)
def test_modulo_fv_contra_lambert_w(caso):
    iph, i0, n, vt, rs, rsh, ns = caso
    m = optoelectronica.modulo_fotovoltaico(D(iph), D(i0), D(n), D(vt), D(rs),
                                            None if rsh is None else D(rsh), ns)
    a = ns * mp.mpf(n) * mp.mpf(vt)
    args = (mp.mpf(iph), mp.mpf(i0), a, mp.mpf(rs), None if rsh is None else mp.mpf(rsh))
    tol = mp.mpf("1e-24")
    assert mp.almosteq(mp.mpf(str(m.isc)), _i_lambert(0, *args), rel_eps=tol)
    assert abs(_i_lambert(mp.mpf(str(m.voc)), *args)) < mp.mpf("1e-24")
    vm = mp.findroot(lambda v: mp.diff(lambda x: x * _i_lambert(x, *args), v), mp.mpf(str(m.v_mpp)) * 0.98)
    assert mp.almosteq(mp.mpf(str(m.v_mpp)), vm, rel_eps=mp.mpf("1e-20"))
    assert mp.almosteq(mp.mpf(str(m.p_mpp)), vm * _i_lambert(vm, *args), rel_eps=mp.mpf("1e-24"))
    assert m.residuo_mpp < D("1e-20")
    assert D(0) < m.ff < D(1)


def test_celula_solar_existente_mpp_contra_mpmath():
    """La ``celula_solar`` de la ola 8 (Rs = 0, Rsh = ∞): su MPP, con mpmath."""
    c = optoelectronica.celula_solar(D("0.035"), D("1e-12"), D(1), D("0.025852"), D(1), D(100))
    a = mp.mpf("0.025852")

    def p(v):
        return v * (mp.mpf("0.035") - mp.mpf("1e-12") * (mp.e ** (v / a) - 1))
    vm = mp.findroot(lambda v: mp.diff(p, v), mp.mpf("0.6"))
    assert mp.almosteq(mp.mpf(str(c.v_mpp)), vm, rel_eps=mp.mpf("1e-24"))
    assert mp.almosteq(mp.mpf(str(c.p_mpp)), p(vm), rel_eps=mp.mpf("1e-24"))
    # el modelo con Rs = 0, Rsh = ∞ del módulo coincide con la célula
    m = optoelectronica.modulo_fotovoltaico(D("0.035"), D("1e-12"), D(1), D("0.025852"))
    assert abs(m.v_mpp - c.v_mpp) < D("1e-25") and abs(m.voc - c.voc) < D("1e-25")


@pytest.mark.parametrize("caso", [
    (3000, 300, "4.5", "0.8", 3, "0.5", 24, 200),
    (1200, 100, "3.2", "0.75", 2, "0.8", 12, 100),
    (2400, 400, "6", "1", 1, "1", 48, 50),  # E = P·HSP·η exacto: sin redondeo
])
def test_dimensionado_contra_busqueda_entera(caso):
    e, p, hsp, eta, aut, dod, vb, cb = caso
    d = optoelectronica.dimensiona_fotovoltaica(D(e), D(p), D(hsp), D(eta), D(aut), D(dod), D(vb), D(cb))
    por_mod = F(p) * F(hsp) * F(eta)
    mods = next(k for k in range(1, 10_000) if k * por_mod >= e)
    cap = F(e) * aut / (vb * F(dod))
    bats = next(k for k in range(1, 10_000) if k * cb >= cap)
    assert (d.modulos, d.baterias) == (mods, bats)
    assert F(str(d.capacidad_ah)) == cap


def test_fv_dominio():
    with pytest.raises(EntradaInvalida):
        optoelectronica.modulo_fotovoltaico(D(1), D("1e-9"), D(1), D("0.0258"), ns=0)
    with pytest.raises(EntradaInvalida):
        optoelectronica.modulo_fotovoltaico(D(1), D("1e-9"), D(1), D("0.0258"), D(-1))
    with pytest.raises(EntradaInvalida):
        optoelectronica.dimensiona_fotovoltaica(D(1), D(1), D(1), D("1.2"), D(1), D("0.5"), D(12), D(10))


# -- CI-ME-08: puentes y galgas ------------------------------------------------


def _puente_sympy(config, hilos, R, x, rh, vs):
    """Nodal con los hilos como resistencias y el voltímetro de Rm → ∞."""
    va, vb, vg, rm = sp.symbols("va vb vg rm", real=True)
    Rg = R * (1 + x)
    if config == "1/4":
        if hilos == 0:
            arms = (R, Rg, R, R)
        elif hilos == 2:
            arms = (R, Rg + 2 * rh, R, R)
        else:
            # 3 hilos, galga remota: Vs —R1— P —hilo 3— G (borne alto de la
            # galga); galga + hilo 1 a masa; G —hilo 2— A, el nudo de medida,
            # que solo ve el voltímetro (Rm) hacia B.
            vp = sp.symbols("vp", real=True)
            eqs = [
                (vs - vp) / R - (vp - vg) / rh,
                (vp - vg) / rh - vg / (Rg + rh) - (vg - va) / rh,
                (vg - va) / rh - (va - vb) / rm,
                (vs - vb) / R - vb / R + (va - vb) / rm,
            ]
            sol = sp.solve(eqs, [vp, vg, va, vb], dict=True)[0]
            return sp.limit(sol[va] - sol[vb], rm, sp.oo)
        r1, r2, r3, r4 = arms
    elif config == "1/2":
        r1, r2, r3, r4 = R * (1 - x), Rg, R, R
    else:
        r1, r2, r3, r4 = R * (1 - x), Rg, Rg, R * (1 - x)
    eqs = [(vs - va) / r1 - va / r2 + (vb - va) / rm, (vs - vb) / r3 - vb / r4 + (va - vb) / rm]
    sol = sp.solve(eqs, [va, vb], dict=True)[0]
    return sp.limit(sol[va] - sol[vb], rm, sp.oo)


@pytest.mark.parametrize("config,hilos,rh", [
    ("1/4", 0, "0"), ("1/4", 2, "0.5"), ("1/4", 3, "0.5"), ("1/2", 0, "0"), ("completo", 0, "0"),
])
@pytest.mark.parametrize("eps", ["0.001", "-0.002", "0.05"])
def test_puente_contra_nodal_en_sympy(config, hilos, rh, eps):
    r = calc_dc.calc_puente_galgas("10 V", "120 ohm", "2.1", eps, config, hilos, f"{rh} ohm")
    assert r.sello.ok
    x = sp.Rational(21, 10) * sp.Rational(eps)
    vo = _puente_sympy(config, hilos, sp.Integer(120), x, sp.Rational(rh), sp.Integer(10))
    assert F(str(sp.nsimplify(vo))) == r.valor["Vo"]
    # sensibilidad: derivada simbólica de la misma expresión
    e = sp.symbols("e")
    vo_e = _puente_sympy(config, hilos, sp.Integer(120), sp.Rational(21, 10) * e, sp.Rational(rh), sp.Integer(10))
    sens = sp.diff(vo_e, e).subs(e, sp.Rational(eps))
    assert F(str(sp.nsimplify(sens))) == r.valor["sensibilidad"]


def test_cuarto_de_puente_es_la_formula_del_spec_y_la_no_linealidad():
    for eps in ("0.001", "0.01", "0.1"):
        r = calc_dc.calc_puente_galgas("5 V", "350 ohm", "2", eps)
        x = 2 * F(eps)
        assert r.valor["Vo"] == F(5, 4) * x / (1 + x / 2)
        assert r.valor["no_linealidad"] == (x / 2) / (1 + x / 2)  # ≈ x/2
    for cfg in ("1/2", "completo"):
        assert calc_dc.calc_puente_galgas("5 V", "350 ohm", "2", "0.1", cfg).valor["no_linealidad"] == 0


def test_tres_hilos_compensa_el_offset_y_dos_hilos_no():
    dos = calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0", "1/4", 2, "0.5 ohm")
    tres = calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0", "1/4", 3, "0.5 ohm")
    assert dos.valor["deformacion_aparente"] > F(4, 1000)  # ≈ 2Rh/(GF·R)
    assert tres.valor["Vo_sin_deformacion"] == 0 and tres.valor["deformacion_aparente"] == 0


def test_puente_dominio():
    with pytest.raises(EntradaInvalida):
        calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0.001", "1/2", 3, "0.5 ohm")
    with pytest.raises(EntradaInvalida):
        calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0.001", "octavo")
    with pytest.raises(EntradaInvalida):
        calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0.6", "1/2")  # |GF·ε| ≥ 1
    with pytest.raises(EntradaInvalida):
        calc_dc.calc_puente_galgas("10 V", "120 ohm", "2", "0.001", "1/4", 0, "1 ohm")
