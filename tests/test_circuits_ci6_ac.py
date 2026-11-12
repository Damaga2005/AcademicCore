# SPDX-License-Identifier: MIT
"""CI-6 §8.6/§8.8: Zin/Zout(f), métricas de la respuesta, retardo de grupo,
ganancia de lazo (Tian/Middlebrook) y `.tf` (`sim_ac`).

Oráculos: fórmulas cerradas escritas a mano (RC, RLC serie, divisores) y la
razón de retorno de una fuente dependiente, `T = A·Z2/(Ro + R1 + Z2)` (VCVS)
o `T = gm·(Ro ∥ (R1+Z2))·Z2/(R1+Z2)` (VCCS), que no usa la sonda.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_ac
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

R, C = 1000.0, 1e-6


def c_(z):
    return complex(float(z.re), float(z.im))


def rc():
    k = Circuit("rc")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return k


FREQS = [D(10), D(100), D(1000), D(10000)]


def test_zout_y_zin_del_rc_contra_la_formula():
    zs, seg = sim_ac.impedancia(rc(), "out", "0", FREQS)
    for f, z in zs:
        w = 2 * math.pi * float(f)
        assert abs(c_(z) - R / (1 + 1j * w * R * C)) < 1e-9 * R
    assert "MNA simbólico" in seg
    zi, seg = sim_ac.impedancia(rc(), "in", "0", FREQS, quita="V1")
    for f, z in zi:
        w = 2 * math.pi * float(f)
        assert abs(c_(z) - (R + 1 / (1j * w * C))) < 1e-9 * abs(R + 1 / (1j * w * C))
    with pytest.raises(EntradaInvalida, match="no hay fuente"):
        sim_ac.impedancia(rc(), "in", "0", FREQS, quita="V9")


def _h_rc(f):
    return sim_ac.transferencia(rc(), "V1", "in", "out", "0", [f])[0][1]


def test_metricas_del_paso_bajo():
    freqs = [D(10) * D(10) ** (D(k) / 10) for k in range(31)]     # 10 Hz – 10 kHz
    m = sim_ac.metricas(_h_rc, freqs)
    fc = 1 / (2 * math.pi * R * C)
    # −3 dB exactos (no 1/√2) respecto a la ganancia en la primera frecuencia (10 Hz):
    # 1/(1 + x²) = 10^(−0,3)/(1 + x0²), x = ωRC
    x0 = 10 / fc
    fc3 = fc * math.sqrt((1 + x0 * x0) * 10 ** 0.3 - 1)
    assert abs(float(m["fc"]) - fc3) < 1e-8 * fc3
    assert abs(float(m["gbw"]) - float(D(10) ** (m["ganancia_f0_db"] / 20)) * fc3) < 1e-6
    assert "pico_db" not in m and "f_ganancia_unidad" not in m


def test_retardo_de_grupo_del_rc():
    for f in (D(50), D(159), D(1000)):
        w = 2 * math.pi * float(f)
        assert abs(float(sim_ac.retardo_grupo(_h_rc, f)) - R * C / (1 + (w * R * C) ** 2)) \
            < 1e-6 * R * C


def rlc():
    k = Circuit("rlc")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("L1", "L", q("10 mH"), {"1": "in", "2": "x"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "x", "2": "out"}))
    k.add(Component("R1", "R", q("20 ohm"), {"1": "out", "2": "0"}))
    return k


def test_pico_bw_y_q_del_rlc_serie():
    L, Cc, Rr = 10e-3, 1e-6, 20.0
    f0 = 1 / (2 * math.pi * math.sqrt(L * Cc))
    freqs = [D(100) * D(10) ** (D(k) / 40) for k in range(81)]   # 100 Hz – 10 kHz

    def h(f):
        return sim_ac.transferencia(rlc(), "V1", "in", "out", "0", [f])[0][1]
    m = sim_ac.metricas(h, freqs)
    # |H| = R/|Z|: −3 dB respecto al pico (0 dB) donde |X| = R·√(10^0,3 − 1)
    k = Rr * math.sqrt(10 ** 0.3 - 1)
    w1 = (-k + math.sqrt(k * k + 4 * L / Cc)) / (2 * L)
    w2 = (k + math.sqrt(k * k + 4 * L / Cc)) / (2 * L)
    assert abs(float(m["f_baja_3db"]) - w1 / (2 * math.pi)) < 1e-7 * f0
    assert abs(float(m["f_alta_3db"]) - w2 / (2 * math.pi)) < 1e-7 * f0
    assert abs(float(m["bw"]) - k / L / (2 * math.pi)) < 1e-7 * f0
    # el pico se refina: f0 y 0 dB
    assert abs(float(m["f_pico"]) - f0) / f0 < 1e-6
    assert abs(float(m["pico_db"])) < 1e-9
    assert abs(float(m["q"]) - f0 / (k / L / (2 * math.pi))) < 1e-6


# ----------------------------------------------------- ganancia de lazo ----

def lazo_vcvs(A="1000", ro="100 ohm", r1="9 kohm", r2="1 kohm", c2=None):
    k = Circuit("lazo")
    k.add(Component("E1", "E", q(A), {"+": "o", "-": "0"}, {"cp": "0", "cn": "m"}))
    k.add(Component("R3", "R", q(ro), {"1": "o", "2": "a"}))
    k.add(Component("V9", "V", q("0 V"), {"+": "b", "-": "a"}))       # sonda
    k.add(Component("R1", "R", q(r1), {"1": "b", "2": "m"}))
    k.add(Component("R2", "R", q(r2), {"1": "m", "2": "0"}))
    if c2:
        k.add(Component("C2", "C", q(c2), {"1": "m", "2": "0"}))
    return k


def test_tian_da_la_razon_de_retorno_de_la_vcvs():
    fs = [D(10), D(1000), D(100000)]
    for f, T, Tv, Ti in sim_ac.ganancia_lazo(lazo_vcvs(c2="10 nF"), "V9", fs):
        w = 2 * math.pi * float(f)
        z2 = 1 / (1 / 1000 + 1j * w * 10e-9)
        esperado = 1000 * z2 / (100 + 9000 + z2)
        assert abs(c_(T) - esperado) < 1e-9 * abs(esperado)
        # con Ro ≠ 0 la inyección de tensión sola NO es exacta
        assert abs(c_(Tv) - esperado) > 1e-3 * abs(esperado)


def test_sin_resistencia_de_salida_la_inyeccion_de_tension_ya_es_exacta():
    (f, T, Tv, _Ti), = sim_ac.ganancia_lazo(lazo_vcvs(ro="1 mohm"), "V9", [D(100)])
    esperado = 1000 * 1000 / (0.001 + 9000 + 1000)
    assert abs(c_(Tv) - esperado) < 1e-6 * esperado
    assert abs(c_(T) - esperado) < 1e-9 * esperado


def test_tian_con_salida_en_corriente_vccs():
    k = Circuit("lazo_g")
    k.add(Component("G1", "G", q("10 mS"), {"+": "a", "-": "0"}, {"cp": "0", "cn": "m"}))
    k.add(Component("R3", "R", q("50 kohm"), {"1": "a", "2": "0"}))
    k.add(Component("V9", "V", q("0 V"), {"+": "b", "-": "a"}))
    k.add(Component("R1", "R", q("9 kohm"), {"1": "b", "2": "m"}))
    k.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "0"}))
    (f, T, _Tv, _Ti), = sim_ac.ganancia_lazo(k, "V9", [D(100)])
    par = 50000 * 10000 / (50000 + 10000)
    esperado = 0.01 * par * 1000 / 10000
    assert abs(c_(T) - esperado) < 1e-9 * esperado


def test_margenes_de_un_lazo_de_tres_polos():
    # tres secciones RC aisladas con VCVS de ganancia 1 y una VCVS de A = 20
    k = Circuit("tres")
    k.add(Component("E1", "E", q("-20"), {"+": "o", "-": "0"}, {"cp": "m", "cn": "0"}))
    k.add(Component("V9", "V", q("0 V"), {"+": "b", "-": "o"}))
    nodo = "b"
    for i in range(3):
        k.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": nodo, "2": f"x{i}"}))
        k.add(Component(f"C{i + 1}", "C", q("1 uF"), {"1": f"x{i}", "2": "0"}))
        k.add(Component(f"E{i + 2}", "E", q("1"), {"+": f"y{i}", "-": "0"},
                        {"cp": f"x{i}", "cn": "0"}))
        nodo = f"y{i}"
    k.add(Component("R9", "R", q("1 kohm"), {"1": nodo, "2": "m"}))
    k.add(Component("R8", "R", q("1 Gohm"), {"1": "m", "2": "0"}))
    freqs = [D(1) * D(10) ** (D(j) / 20) for j in range(81)]          # 1 Hz – 10 kHz

    def t(f):
        return sim_ac.ganancia_lazo(k, "V9", [f])[0][1]
    m = sim_ac.metricas(t, freqs, es_lazo=True)
    # T(jω) = 20·g/(1 + jωτ)³ con g = 1e9/(1e9 + 1e3) (divisor R9/R8)
    g, tau = 1e9 / (1e9 + 1e3), R * C
    w180 = math.sqrt(3) / tau                          # fase −180° en ωτ = √3
    assert abs(float(m["f_fase_180"]) - w180 / (2 * math.pi)) < 1e-7 * w180
    assert abs(float(m["margen_ganancia_db"]) - (-20 * math.log10(20 * g / 8))) < 1e-6
    w1 = math.sqrt((20 * g) ** (2 / 3) - 1) / tau      # |T| = 1
    assert abs(float(m["f_ganancia_unidad"]) - w1 / (2 * math.pi)) < 1e-7 * w1
    mf = 180 - 3 * math.degrees(math.atan(w1 * tau))
    assert abs(float(m["margen_fase"]) - mf) < 1e-6


def test_sonda_mal_puesta():
    k = lazo_vcvs()
    with pytest.raises(EntradaInvalida, match="sonda"):
        sim_ac.ganancia_lazo(k, "R1", [D(10)])
    k2 = Circuit("x")
    for c in k.components:
        k2.add(c if c.ref != "V9" else Component("V9", "V", q("1 V"), dict(c.pins)))
    with pytest.raises(EntradaInvalida, match="0 V"):
        sim_ac.ganancia_lazo(k2, "V9", [D(10)])


# ----------------------------------------------------------------- .tf ----

def test_tf_de_un_divisor_con_condensador():
    k = Circuit("div")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("2 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("R2", "R", q("3 kohm"), {"1": "out", "2": "0"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    t = sim_ac.tf(k, "V1", "in", "out", "0")
    assert t["ganancia_dc"] == Fraction(3, 5)
    assert t["rin_dc"] == 5000 and t["rout_dc"] == Fraction(6000, 5)
    # un polo en −1/(Rp·C) con Rp = 1,2 kΩ
    (p,) = t["polos"]
    assert abs(float(D(str(p).split("re=Decimal('")[1].split("'")[0])) + 1 / (1200 * 1e-6)) < 1e-6
    assert t["ceros"] == ()


def test_tf_con_polo_en_el_origen_da_infinito_en_continua():
    k = Circuit("int")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "in", "2": "out"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    t = sim_ac.tf(k, "V1", "in", "out", "0")
    assert t["ganancia_dc"] == 0 and t["rin_dc"] is None      # C en serie: Rin infinita


# ----------------------------------------------------------- por corre ----

def test_por_corre_ac_tf_y_lazo():
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    r = corre(rc(), Analisis("AC", {"f1": 10, "f2": 10000, "n": 13, "fuente": "V1",
                                    "entrada": "in", "salida": "out", "zout": True,
                                    "zin": True, "retardo_grupo": True}))
    fc = 1 / (2 * math.pi * R * C)
    x0 = 10 / fc
    assert abs(float(r.medidas["metricas"]["fc"]) - fc * math.sqrt((1 + x0 * x0) * 10 ** 0.3 - 1)) < 1e-6
    assert len(r.medidas["zout"]) == 13 and "MNA" in r.medidas["zout_segundo"]
    t = corre(rc(), Analisis("TF", {"fuente": "V1", "entrada": "in", "salida": "out"}))
    assert t.medidas["ganancia_dc"] == 1 and t.medidas["rout_dc"] == 1000   # C abierto en DC
    lz = corre(lazo_vcvs(c2="10 nF"), Analisis("LAZO", {"sonda": "V9", "f1": 10,
                                                         "f2": 1e8, "n": 15}))
    assert "f_ganancia_unidad" in lz.medidas and lz.medidas["margen_fase"] > 0
