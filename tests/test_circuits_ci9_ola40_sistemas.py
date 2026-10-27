# SPDX-License-Identifier: MIT
"""CI-9 ola 40: ruido de transistores y correlado, Σ-Δ de orden 2 y multibit,
pipeline de 1,5 bits, jitter, metaestabilidad y LDO (PSRR(f) y transitorio).

Oráculos independientes del dominio (los de ngspice están en
`test_circuits_ci9_ola40_ngspice.py`):

- **fórmulas de libro escritas aquí** (sympy) para el ruido de un emisor común
  y de un seguidor con en/in correlados;
- **numpy**: el mismo modulador Σ-Δ en coma flotante (implementación propia),
  la pendiente del ruido en banda con la OSR y la mejora por bit; Monte Carlo
  de jitter (10⁶ muestras) y de metaestabilidad (10⁷);
- **álgebra exacta** del pipeline: `Vin = Σ d_k·Vref/2^(k+1) + r_M/2^M`;
- **sympy** para el PSRR del LDO con las ecuaciones nodales del modelo.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import conversion_ad_ext as X
from academic_core.domain.engineering.circuits import ldo
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.ruido_circuito import analiza_ruido
from academic_core.domain.engineering.units import Quantity, parse_unit

np = pytest.importorskip("numpy")
sympy = pytest.importorskip("sympy")

K = Decimal("1.380649e-23")
Q = Decimal("1.602176634e-19")


def _todas(filas):
    fallos = [(t, d) for t, ok, d in filas if not ok]
    assert not fallos, fallos


def _q(v, u):
    return Quantity(Decimal(str(v)), parse_unit(u))


# ---------------------------------------------------------------------------
# Ruido de transistores
# ---------------------------------------------------------------------------

def _ce(rc="5000", gm="0.04", rpi="2500"):
    c = Circuit("ce")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "b", "-": "0"}))
    c.add(Component("R3", "R", _q(rpi, "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("G1", "G", _q(gm, "S"), {"+": "c", "-": "0"}, {"cp": "b", "cn": "0"}))
    c.add(Component("R4", "R", _q(rc, "ohm"), {"1": "c", "2": "0"}))
    return c


def test_ruido_bjt_emisor_comun_contra_formula():
    # Base a masa por V1: solo la granalla de IC y el térmico de RC llegan a
    # c: v² = (2q·IC + 4kT/RC)·RC²·Δf. La granalla de IB queda en corto.
    ic, ib = Decimal("1e-3"), Decimal("1e-5")
    with con_precision():
        a = analiza_ruido(_ce(), "c", "10", "1e5", temperatura="300",
                          transistores={"G1": {"tipo": "bjt", "ic": ic, "ib": ib}},
                          sin_termico=("R3",))
        rc = Decimal(5000)
        ref = ((2 * Q * ic + 4 * K * 300 / rc) * rc * rc * (Decimal("1e5") - 10)).sqrt()
    assert a.certificado
    assert abs(a.total_rms / ref - 1) < Decimal("1e-12")


def test_ruido_bjt_flicker_contra_formula():
    # Base por Rs = 1 kΩ: la flicker KF·IB/f entre base y emisor pasa a c por
    # gm·(Rs∥rπ)·RC: v² = KF·IB·(gm·Rp·RC)²·ln(fH/fL).
    ic, ib, kf = Decimal("1e-3"), Decimal("1e-5"), Decimal("1e-12")
    c = Circuit("ce-rs")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", _q(1000, "ohm"), {"1": "s", "2": "b"}))
    c.add(Component("R3", "R", _q(2500, "ohm"), {"1": "b", "2": "0"}))
    c.add(Component("G1", "G", _q("0.04", "S"), {"+": "c", "-": "0"}, {"cp": "b", "cn": "0"}))
    c.add(Component("R4", "R", _q(5000, "ohm"), {"1": "c", "2": "0"}))
    with con_precision():
        a = analiza_ruido(c, "c", "10", "1e4", temperatura="300",
                          transistores={"G1": {"tipo": "bjt", "ic": ic, "ib": ib, "kf": kf}},
                          sin_termico=("R3",))
        flicker = dict((n, v) for n, v, _p in a.contribuciones)["G1 flicker"]
        rp = Decimal(1000) * 2500 / Decimal(3500)
        ref = kf * ib * (Decimal("0.04") * rp * 5000) ** 2 * (Decimal("1e4") / 10).ln()
    assert abs(flicker / ref - 1) < Decimal("1e-10")


def test_ruido_mos_canal_y_flicker_contra_formula():
    gm, i_d, kf = Decimal("5e-4"), Decimal("2.5e-4"), Decimal("1e-25")
    cox, ll, w = Decimal("3.45e-3"), Decimal("2e-6"), Decimal("20e-6")
    c = Circuit("cs")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "g", "-": "0"}))
    c.add(Component("G1", "G", _q(gm, "S"), {"+": "d", "-": "0"}, {"cp": "g", "cn": "0"}))
    c.add(Component("R4", "R", _q(10000, "ohm"), {"1": "d", "2": "0"}))
    for forma, den in (("cox_l2", cox * ll * ll), ("wl_cox2", w * ll * cox * cox)):
        with con_precision():
            a = analiza_ruido(c, "d", "10", "1e5", temperatura="300", transistores={
                "G1": {"tipo": "mos", "gm": gm, "id": i_d, "kf": kf, "cox": cox, "l": ll,
                       "w": w, "flicker": forma}})
            v = dict((n, x) for n, x, _p in a.contribuciones)
            rd2 = Decimal(10000) ** 2
            canal = 4 * K * 300 * Decimal(2) / 3 * gm * rd2 * (Decimal("1e5") - 10)
            fl = kf * i_d / den * rd2 * (Decimal("1e5") / 10).ln()
        assert abs(v["G1 térmico del canal"] / canal - 1) < Decimal("1e-12")
        assert abs(v["G1 flicker"] / fl - 1) < Decimal("1e-10")


def _seguidor(rs="10000"):
    c = Circuit("seg")
    c.add(Component("V1", "V", _q(0, "V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", _q(rs, "ohm"), {"1": "s", "2": "p"}))
    c.add(Component("O1", "O", None, {"+": "p", "-": "o", "o": "o"}))
    return c


@pytest.mark.parametrize("rho", ["-1", "-0.4", "0", "0.6", "1"])
def test_ruido_correlado_contra_formula(rho):
    en, i_n, rs = Decimal("10e-9"), Decimal("1e-12"), Decimal(10000)
    with con_precision():
        a = analiza_ruido(_seguidor(), "o", "1", "1001", temperatura="300",
                          opamps={"O1": {"en": en, "in": i_n, "rho": rho}})
        # in sale del nudo +: v_p = −Rs·in; v_o = v_p + en.
        r = Decimal(rho)
        dens = en * en + (i_n * rs) ** 2 - 2 * r * en * i_n * rs + 4 * K * 300 * rs
        ref = (dens * 1000).sqrt()
    assert abs(a.total_rms / ref - 1) < Decimal("1e-12")


def test_correlacion_invalida_falla_cerrado():
    with pytest.raises(EntradaInvalida):
        analiza_ruido(_seguidor(), "o", "1", "10", opamps={"O1": {"en": "1e-9", "in": "1e-12",
                                                                  "rho": "1.5"}})
    with pytest.raises(EntradaInvalida):
        analiza_ruido(_seguidor(), "o", "1", "10", opamps={"O1": {"en": "1e-9", "rho": "0.5"}})


# ---------------------------------------------------------------------------
# Σ-Δ
# ---------------------------------------------------------------------------

def _sd_numpy(a, osr, n, ciclos, orden, bits):
    niveles = 2 ** bits
    u = a * np.sin(2 * np.pi * ciclos * np.arange(n) / n)
    x1 = x2 = 0.0
    y = np.empty(n)
    for k in range(n):
        v = x1 if orden == 1 else x2
        if niveles == 2:
            q = 1.0 if v >= 0 else -1.0
        else:
            paso = 2 / (niveles - 1)
            q = -1 + paso * min(niveles - 1, max(0, round((v + 1) / paso)))
        y[k] = q
        x1 = x1 + u[k] - q
        if orden == 2:
            x2 = x2 + x1 - q
    esp = np.fft.fft(y)
    pot = np.abs(esp) ** 2
    banda = n // (2 * osr)
    ruido = sum(2 * pot[k] for k in range(1, banda + 1) if k != ciclos)
    return 10 * np.log10(2 * pot[ciclos] / ruido), ruido


@pytest.mark.parametrize("orden,bits,a", [(1, 1, "0.5"), (2, 1, "0.5"), (2, 2, "0.6"),
                                          (2, 4, "0.7"), (1, 3, "0.7")])
def test_sigma_delta_general_contra_numpy(orden, bits, a):
    r = X.sigma_delta_general(a, 32, 4096, 3, orden=orden, bits=bits)
    _todas(r["verificacion"])
    sqnr_np, _r = _sd_numpy(float(a), 32, 4096, 3, orden, bits)
    assert abs(float(r["sqnr_medido_dB"]) - sqnr_np) < 0.5


def test_sigma_delta_conformado_de_orden_2():
    # Ruido en banda frente a la OSR: el modelo lineal da 9 dB/octava en
    # orden 1 y 15 dB/octava en orden 2; se exige > 6 y > 12 dB/octava en
    # media (numpy, 8192 muestras).
    for orden, minimo in ((1, 6), (2, 12)):
        ruidos = [_sd_numpy(0.4, osr, 8192, 3, orden, 1)[1] for osr in (16, 32, 64)]
        pendiente = 10 * np.log10(ruidos[0] / ruidos[2]) / 2
        assert pendiente > minimo, (orden, pendiente)


def test_sigma_delta_multibit_mejora_por_bit():
    s = [float(X.sigma_delta_general("0.7", 32, 4096, 3, orden=2, bits=b)["sqnr_medido_dB"])
         for b in (2, 3, 4)]
    for a, b in zip(s, s[1:]):
        assert 3 < b - a < 9, s


def test_sigma_delta_inestable_se_declara():
    # Orden 2 de 1 bit con la entrada casi a fondo de escala: los
    # integradores se disparan y la fila de estabilidad lo dice.
    r = X.sigma_delta_general("0.95", 32, 4096, 3, orden=2, bits=1, cota="5")
    filas = {t: ok for t, ok, _d in r["verificacion"]}
    assert filas["los integradores quedan acotados (el modulador es estable)"] is False
    assert filas["la salida cumple exactamente Y = z⁻¹U + (1 − z⁻¹)^L·E"] is True


# ---------------------------------------------------------------------------
# Pipeline de 1,5 bits
# ---------------------------------------------------------------------------

def test_pipeline_15_identidad_y_tolerancia_a_offsets():
    rng = random.Random(11)
    for _ in range(400):
        vin = Fraction(rng.randint(-10**6, 10**6), 10**6)
        offs = [(Fraction(rng.randint(-240, 240), 1000), Fraction(rng.randint(-240, 240), 1000))
                for _k in range(10)]
        r = X.adc_pipeline_15(vin, "1", 10, offsets=offs)
        _todas(r["verificacion"])
        # Álgebra exacta del residuo.
        suma = sum(Fraction(d, 2 ** (k + 1)) for k, d in enumerate(r["decisiones"]))
        assert vin == suma + r["residuos"][-1] / 2 ** 10
        assert abs(r["error"]) <= Fraction(1, 2 ** 12)


def test_pipeline_15_offset_excesivo_falla():
    malos = 0
    rng = random.Random(5)
    for _ in range(200):
        vin = Fraction(rng.randint(-10**6, 10**6), 10**6)
        r = X.adc_pipeline_15(vin, "1", 8, offsets=[("0.35", "-0.35")] * 8)
        malos += not all(ok for _t, ok, _d in r["verificacion"])
    assert malos > 0


# ---------------------------------------------------------------------------
# Jitter y metaestabilidad
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("f,s", [("1e8", "1e-12"), ("1e9", "1e-12"), ("2e9", "50e-12")])
def test_jitter_contra_numpy(f, s):
    r = X.snr_jitter(f, s, muestras=2000)
    _todas(r["verificacion"])
    rng = np.random.default_rng(3)
    n = 1_000_000
    th = rng.uniform(0, 2 * np.pi, n)
    e = np.sin(th + 2 * np.pi * float(f) * float(s) * rng.standard_normal(n)) - np.sin(th)
    snr_np = 10 * np.log10(0.5 / np.mean(e * e))
    assert abs(float(r["snr_exacta_dB"]) - snr_np) < 0.02
    sv = 2 * np.pi * float(f) * float(s)
    if sv < 0.05:
        assert abs(float(r["snr_aproximada_dB"]) - float(r["snr_exacta_dB"])) < 0.01


@pytest.mark.parametrize("tau,tr", [("1e-10", "3e-10"), ("1e-10", "6e-10"), ("2e-11", "1e-10")])
def test_metaestabilidad_contra_numpy(tau, tr):
    r = X.metaestabilidad(tau, tr, "1", "1", "1e8", muestras=5000)
    _todas(r["verificacion"])
    rng = np.random.default_rng(9)
    dv = rng.uniform(-1, 1, 10_000_000)
    t = float(tau) * np.log(1 / np.abs(dv))
    p = np.mean(t > float(tr))
    assert abs(p / float(r["P"]) - 1) < 5 * np.sqrt(1 / (float(r["P"]) * 1e7)) + 1e-3
    assert abs(float(r["MTBF"]) * 1e8 * float(r["P"]) - 1) < 1e-12


def test_jitter_y_metaestabilidad_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        X.snr_jitter("0", "1e-12")
    with pytest.raises(EntradaInvalida):
        X.metaestabilidad("0", "1e-9")


# ---------------------------------------------------------------------------
# LDO
# ---------------------------------------------------------------------------

def _psrr_sympy(A, fa, g, rop, RL, C, E, R1, R2, f2, f):
    s = sympy.I * 2 * sympy.pi * sympy.Rational(f)
    vo, vg = sympy.symbols("vo vg")
    A, fa, g, rop, RL, C, E, R1, R2, f2 = (sympy.Rational(str(x)) for x in
                                           (A, fa, g, rop, RL, C, E, R1, R2, f2))
    vin = 1
    beta = R2 / (R1 + R2)
    yc = 1 / (E + 1 / (s * C))
    eq1 = sympy.Eq(g * (vin - vg) + (vin - vo) / rop, vo / RL + vo * yc + vo / (R1 + R2))
    eq2 = sympy.Eq(vg, A * beta * vo / (1 + s / (2 * sympy.pi * fa)) / (1 + s / (2 * sympy.pi * f2)))
    sol = sympy.solve([eq1, eq2], [vo, vg], dict=True)[0]
    return -20 * sympy.log(sympy.Abs(sol[vo]), 10)


def test_psrr_ldo_contra_sympy():
    datos = ("1000", "10e3", "0.1", "10000", "100", "1e-6", "1", "10000", "10000", "1e6")
    r = ldo.psrr_ldo(*datos)
    _todas(r["verificacion"])
    for f, psrr, _m in r["PSRR"]:
        ref = sympy.N(_psrr_sympy(*datos, str(f)), 50)
        assert abs(psrr - Decimal(str(ref))) < Decimal("1e-25")


def test_ldo_inestable_falla_cerrado():
    # Los valores por defecto (ESR = 0,1 Ω) dan MF ≈ −3°: el PSRR lo marca y
    # el transitorio se niega.
    r = ldo.psrr_ldo()
    filas = {t: ok for t, ok, _d in r["verificacion"]}
    assert filas["el lazo cerrado es estable (el PSRR en régimen tiene sentido)"] is False
    with pytest.raises(EntradaInvalida, match="inestable"):
        ldo.transitorio_carga_ldo()


@pytest.mark.slow
def test_transitorio_carga_ldo_talbot_y_valor_final():
    r = ldo.transitorio_carga_ldo(esr="1", por_paso=1500)
    _todas(r["verificacion"])
    # Valor final: −ΔI·Zo(0)/(1 + T(0)) escrito aquí.
    rop, RL, R12 = Decimal(10000), Decimal(100), Decimal(20000)
    zo = 1 / (1 / rop + 1 / RL + 1 / R12)
    t0 = Decimal("0.5") * 1000 * Decimal("0.1") * zo
    assert abs(r["valor_final"] / (-Decimal("0.01") * zo / (1 + t0)) - 1) < Decimal("1e-25")
