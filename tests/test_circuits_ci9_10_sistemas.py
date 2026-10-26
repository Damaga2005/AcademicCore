# SPDX-License-Identifier: MIT
"""CI-9.10 (ola 35): ruido, referencias, PLL y conversión A/D-D/A (§10.12–§10.15).

Oráculos (ninguno es el código del dominio):

- **fórmulas cerradas de libro** para el ruido de circuitos sencillos
  (resistencia sola: `√(4kTRΔf)`; RC: `√(kT/C)`; no inversor:
  `en·(1+Rf/R1)`, `in·Rf` y el térmico de R1 y Rf);
- **numpy / scipy** en coma flotante, escritos aquí: el modulador Σ-Δ, la FFT
  de la senoide cuantizada, el PLL con `solve_ivp` y el margen del LDO por
  `brentq`;
- **conteo directo** con enteros para SAR, flash y pipeline (`⌊Vin·2^N/Vref⌋`);
- **ngspice** (`test_circuits_ci9_10_ngspice.py`, `external`) para el
  `.noise` de un circuito con varias fuentes.

Los ejemplos del spec (§10.12: 1,29 µV; §10.14: ωn = 3,545·10⁵ rad/s, ζ =
0,705; §10.15: LSB = 1,2207 mV, SAR 163 = 10100011₂, ENOB 11,0) son casos.
"""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.conversion_ad import (
    adc_doble_rampa,
    adc_flash,
    adc_pipeline,
    adc_sar,
    reconstruccion,
    sigma_delta,
)
from academic_core.domain.engineering.circuits.ldo import compensacion_ldo
from academic_core.domain.engineering.circuits.ruido_circuito import (
    BOLTZMANN,
    analiza_ruido,
    ruido_entrada_opamp,
    snr_sistema,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

np = pytest.importorskip("numpy")
scipy_integrate = pytest.importorskip("scipy.integrate")
scipy_optimize = pytest.importorskip("scipy.optimize")

K = 1.380649e-23


def _q(v, u):
    return Quantity(Decimal(str(v)), parse_unit(u))


def _c(*comps):
    c = Circuit("r")
    for ref, tipo, val, unidad, pins in comps:
        c.add(Component(ref, tipo, None if val is None else _q(val, unidad), pins))
    return c


# ---------------------------------------------------------------------------
# Ruido de circuito
# ---------------------------------------------------------------------------

def test_resistencia_sola_ejemplo_del_spec():
    """R = 10 kΩ en 10 kHz: 1,29 µV rms (12,9 nV/√Hz)."""
    c = _c(("V1", "V", 0, "V", {"+": "a", "-": "0"}),
           ("R1", "R", 10000, "ohm", {"1": "a", "2": "o"}),
           ("C1", "C", "1e-18", "F", {"1": "o", "2": "0"}))
    a = analiza_ruido(c, "o", "1", "10001", temperatura="300")
    assert a.certificado
    esperado = math.sqrt(4 * K * 300 * 10000 * 10000)
    assert float(a.total_rms) == pytest.approx(esperado, rel=1e-6)
    assert round(float(a.total_rms) * 1e8) / 100 == 1.29


def test_rc_da_kt_sobre_c():
    """El ruido de un RC integrado de 0 a ∞ es √(kT/C), sea cual sea R."""
    for r in (1e3, 1e5):
        c = _c(("V1", "V", 0, "V", {"+": "a", "-": "0"}),
               ("R1", "R", r, "ohm", {"1": "a", "2": "o"}),
               ("C1", "C", "1e-9", "F", {"1": "o", "2": "0"}))
        fc = 1 / (2 * math.pi * r * 1e-9)
        a = analiza_ruido(c, "o", fc * 1e-5, fc * 1e6, temperatura="300", por_decada=12)
        assert a.certificado
        assert float(a.total_rms) == pytest.approx(math.sqrt(K * 300 / 1e-9), rel=1e-4)


def test_no_inversor_contribucion_por_fuente():
    c = _c(("V1", "V", 0, "V", {"+": "p", "-": "0"}),
           ("R1", "R", 1000, "ohm", {"1": "n", "2": "0"}),
           ("R2", "R", 99000, "ohm", {"1": "n", "2": "o"}),
           ("O1", "O", None, "", {"+": "p", "-": "n", "o": "o"}),
           ("C1", "C", "1e-18", "F", {"1": "o", "2": "0"}))
    en, i_n, f1, f2 = 10e-9, 1e-12, 10.0, 1e5
    a = analiza_ruido(c, "o", f1, f2, opamps={"O1": {"en": en, "in": i_n}},
                      entrada="V1", f_ref="1000")
    assert a.certificado
    bw = f2 - f1
    esperados = {
        "O1 en": (en * 100) ** 2 * bw,
        "R1 (térmico)": 4 * K * 300 * 1000 * 99 ** 2 * bw,      # (4kT/R1)·Rf²
        "R2 (térmico)": 4 * K * 300 * 99000 * bw,
        "O1 in(n)": (i_n * 99000) ** 2 * bw,
    }
    tabla = {n: float(v) for n, v, _p in a.contribuciones}
    for nombre, v2 in esperados.items():
        assert tabla[nombre] == pytest.approx(v2, rel=1e-6), nombre
    assert tabla["O1 in(p)"] == 0                          # en un nudo forzado por V1
    total = math.sqrt(sum(esperados.values()))
    assert float(a.total_rms) == pytest.approx(total, rel=1e-6)
    assert float(a.ganancia_ref) == pytest.approx(100, rel=1e-9)
    assert float(a.entrada_rms) == pytest.approx(total / 100, rel=1e-6)
    assert sum(float(p) for _n, _v, p in a.contribuciones) == pytest.approx(100)


def test_esquina_1_f_en_el_op_amp():
    """en(f)² = en_w²(1 + fc/f): integral cerrada en_w²·[fc·ln(fH/fL) + (fH − fL)]."""
    c = _c(("V1", "V", 0, "V", {"+": "p", "-": "0"}),
           ("O1", "O", None, "", {"+": "p", "-": "o", "o": "o"}),
           ("C1", "C", "1e-18", "F", {"1": "o", "2": "0"}))
    a = analiza_ruido(c, "o", 1, 1e4, opamps={"O1": {"en": 10e-9, "fc": 100}}, por_decada=16)
    fila = {n: float(v) for n, v, _p in a.contribuciones}["O1 en"]
    esperado = (10e-9) ** 2 * (100 * math.log(1e4) + (1e4 - 1))
    assert fila == pytest.approx(esperado, rel=1e-6)
    cerrada = ruido_entrada_opamp("10e-9", "0", "0", "1", "1e4", fc="100")
    assert float(cerrada["v_en"]) ** 2 == pytest.approx(esperado, rel=1e-12)


def test_rs_optima_y_ruido_de_entrada():
    r = ruido_entrada_opamp("10e-9", "1e-12", "10000", "1", "10000")
    assert r["Rs_opt"] == Decimal("1E+4")
    vt2 = (10e-9) ** 2 + (1e-12 * 1e4) ** 2 + 4 * K * 300 * 1e4
    assert float(r["entrada_rms"]) == pytest.approx(math.sqrt(vt2 * (1e4 - 1)), rel=1e-12)
    # Con ganancia de ruido 100 la salida es 100 veces la entrada.
    r100 = ruido_entrada_opamp("10e-9", "1e-12", "10000", "1", "10000", ganancia_ruido="100")
    assert float(r100["salida_rms"]) == pytest.approx(float(r100["entrada_rms"]) * 100, rel=1e-15)


def test_snr_del_sistema_con_cuantizacion():
    s = snr_sistema("1", "100e-6", 12, "5")
    q = 5 / 4096 / math.sqrt(12)
    assert float(s["ruido_cuantizacion_rms"]) == pytest.approx(q, rel=1e-12)
    assert float(s["SNR_dB"]) == pytest.approx(10 * math.log10(1 / (1e-8 + q * q)), rel=1e-12)
    with pytest.raises(EntradaInvalida):
        snr_sistema("1", "0")


def test_ruido_entradas_invalidas():
    c = _c(("V1", "V", 0, "V", {"+": "a", "-": "0"}),
           ("C1", "C", "1e-9", "F", {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida):
        analiza_ruido(c, "a", 1, 10)                      # sin fuentes de ruido
    with pytest.raises(EntradaInvalida):
        analiza_ruido(c, "zz", 1, 10)
    with pytest.raises(EntradaInvalida):
        analiza_ruido(c, "a", 10, 1)
    with pytest.raises(EntradaInvalida):
        analiza_ruido(c, "a", 1, 10, opamps={"O7": {"en": 1e-9}})


# ---------------------------------------------------------------------------
# Conversión A/D
# ---------------------------------------------------------------------------

def test_ejemplos_del_spec_de_conversion():
    sar = adc_sar("3.2", "5", 8)
    assert sar.codigo == 163 and sar.binario == "10100011"
    assert sar.lsb == Fraction(5, 256)                     # 19,53 mV
    assert round(float(Fraction(5, 4096)) * 1e7) / 1e4 == 1.2207   # N = 12, Vref = 5 V


@pytest.mark.parametrize("n", [1, 3, 8, 12])
def test_sar_flash_y_pipeline_contra_el_conteo_directo(n):
    vref = Fraction(5)
    for k in range(0, 200):
        vin = vref * k / 200
        esperado = (vin * 2 ** n) // vref
        for arquitectura in ((adc_sar, adc_pipeline) + ((adc_flash,) if n <= 12 else ())):
            r = arquitectura(_txt(vin), "5", n)
            assert r.codigo == esperado, (arquitectura.__name__, vin, r.codigo, esperado)
            assert all(ok for _t, ok, _d in r.verificacion)


def _txt(f: Fraction) -> str:
    return str(Decimal(f.numerator) / Decimal(f.denominator))


def test_sar_toma_n_decisiones_y_justo_en_la_transicion():
    r = adc_sar("2.5", "5", 8)                              # exactamente 128·LSB
    assert r.codigo == 128 and len(r.pasos) == 8 and r.error == 0
    justo_debajo = Fraction(5, 256) * 128 - Fraction(1, 10 ** 30)
    r = adc_sar(f"{justo_debajo.numerator}/{justo_debajo.denominator}", "5", 8)
    assert r.codigo == 127


def test_doble_rampa():
    d = adc_doble_rampa("1.234", "2", 1000)
    assert d["N2"] == 617 and all(ok for _t, ok, _d in d["verificacion"])
    with pytest.raises(EntradaInvalida):
        adc_doble_rampa("3", "2", 1000)


def _sigma_delta_numpy(a, osr, n, ciclos):
    x = a * np.sin(2 * np.pi * ciclos * np.arange(n) / n)
    y = np.empty(n)
    integ, prev = 0.0, 0.0
    for k in range(n):
        integ += x[k] - prev
        y[k] = 1.0 if integ >= 0 else -1.0
        prev = y[k]
    p = np.abs(np.fft.fft(y)) ** 2
    banda = n // (2 * osr)
    ruido = sum(2 * p[k] for k in range(1, banda + 1) if k != ciclos)
    return 10 * np.log10(2 * p[ciclos] / ruido)


@pytest.mark.parametrize("a,osr,ciclos", [("0.5", 32, 3), ("0.3", 16, 5), ("0.7", 64, 3),
                                          ("0.1", 8, 3)])
def test_sigma_delta_contra_numpy(a, osr, ciclos):
    r = sigma_delta(a, osr, 4096, ciclos)
    assert all(ok for _t, ok, _d in r["verificacion"]), r["verificacion"]
    assert float(r["sqnr_medido_dB"]) == pytest.approx(_sigma_delta_numpy(float(a), osr, 4096, ciclos), abs=1e-6)
    # La fórmula del modelo lineal es aproximada: se informa la diferencia.
    assert -2.5 < float(r["diferencia_dB"]) < 6.5


@pytest.mark.parametrize("n", [6, 10, 12])
def test_reconstruccion_y_snr_contra_numpy(n):
    r = reconstruccion(n)
    assert all(ok for _t, ok, _d in r["verificacion"]), r["verificacion"]
    q = 2 / 2 ** n
    x = (1 - q / 2) * np.sin(2 * np.pi * 7 * np.arange(1024) / 1024)
    xq = np.round(x / q) * q
    p = np.abs(np.fft.fft(xq)) ** 2
    snr = 10 * np.log10(2 * p[7] / sum(2 * p[k] for k in range(1, 512) if k != 7))
    assert float(r["snr_fft_dB"]) == pytest.approx(snr, abs=1e-6)


def test_conversion_entradas_invalidas():
    for f in (adc_sar, adc_flash, adc_pipeline):
        with pytest.raises(EntradaInvalida):
            f("5", "5", 8)                                  # Vin = Vref fuera de [0, Vref)
        with pytest.raises(EntradaInvalida):
            f("1", "5", 0)
    with pytest.raises(EntradaInvalida):
        adc_flash("1", "5", 13)
    with pytest.raises(EntradaInvalida):
        sigma_delta("1.2")
    with pytest.raises(EntradaInvalida):
        reconstruccion(1)


# ---------------------------------------------------------------------------
# PLL contra scipy
# ---------------------------------------------------------------------------

def test_pll_ejemplo_del_spec_y_sobreimpulso_contra_scipy():
    from academic_core.domain.engineering.circuits.sistemas_an import calc_pll
    ko = str(2 * Decimal("3.14159265358979323846264338327950288") * 100000)
    r = calc_pll("0.4", ko, "2 us")
    assert r.sello.ok, r.sello.detalle
    assert round(float(r.valor["wn"]) / 1e5, 3) == 3.545
    assert round(float(r.valor["zeta"]), 3) == 0.705
    kd, kov, tau = 0.4, float(ko), 2e-6

    def f(t, y):
        vf, th = y
        return [(kd * (0.01 - th) - vf) / tau, kov * vf]
    wn = float(r.valor["wn"])
    sol = scipy_integrate.solve_ivp(f, (0, 12 * 2 * math.pi / wn), [0, 0], rtol=1e-11,
                                    atol=1e-14, max_step=2 * math.pi / wn / 2000)
    mp_scipy = max(sol.y[1]) / 0.01 - 1
    assert float(r.valor["sobreimpulso_sim"]) == pytest.approx(mp_scipy, abs=1e-5)
    assert float(r.valor["sobreimpulso"]) == pytest.approx(mp_scipy, abs=1e-4)


# ---------------------------------------------------------------------------
# LDO contra numpy/scipy
# ---------------------------------------------------------------------------

def _mf_numpy(aea, fea, gmp, rop, rl, cout, esr, r1, r2, fp2):
    ro = rop * rl / (rop + rl)
    k = r2 / (r1 + r2) * aea * gmp * ro

    def t(w):
        s = 1j * w
        return k * (1 + s * esr * cout) / ((1 + s / (2 * math.pi * fea)) *
                                          (1 + s * (ro + esr) * cout) * (1 + s / (2 * math.pi * fp2)))
    wc = scipy_optimize.brentq(lambda w: abs(t(w)) - 1, 1, 1e12, xtol=1e-12, rtol=1e-14)
    mf = 180 + math.degrees(np.angle(t(wc)))
    return (mf + 180) % 360 - 180, wc


@pytest.mark.parametrize("esr", ["0.01", "0.5", "1", "2", "10"])
def test_ldo_margen_contra_scipy(esr):
    r = compensacion_ldo(esr=esr)
    assert r["verificacion"][0][1] and r["verificacion"][1][1]
    mf, wc = _mf_numpy(1000, 10e3, 0.1, 10000, 100, 1e-6, float(esr), 10000, 10000, 1e6)
    assert float(r["MF"]) == pytest.approx(mf, abs=1e-6)
    assert float(r["f_cruce"]) == pytest.approx(wc / (2 * math.pi), rel=1e-8)


def test_ldo_ventana_de_esr():
    r = compensacion_ldo(esr="1")
    lo, hi = r["ventana_esr"]
    # En los bordes el margen es el objetivo (45°), dentro mayor y fuera menor.
    for e, signo in ((float(lo), 0), (float(hi), 0), (float(lo) * 0.9, -1), (float(hi) * 1.1, -1),
                     (math.sqrt(float(lo) * float(hi)), 1)):
        mf, _w = _mf_numpy(1000, 10e3, 0.1, 10000, 100, 1e-6, e, 10000, 10000, 1e6)
        if signo == 0:
            assert mf == pytest.approx(45, abs=1e-6)
        else:
            assert (mf - 45) * signo > 0
