# SPDX-License-Identifier: MIT
"""CI-6 §8.8: ruido por `corre("NOISE")` (densidad a la entrada, SNR, F, Te) y
Fourier con ventanas, THD+N, SINAD, ENOB e IMD (`sim_fourier`).

Oráculos: el divisor ruidoso a mano (`4kTR` y divisores de tensión), y
señales sintéticas con amplitudes conocidas: un tono con un armónico y un
«ruido» determinista (tono no armónico), y una no linealidad cúbica con dos
tonos cuyos productos de 3.er orden valen `(3/4)·a3·A³`.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_fourier as F
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

K_B = 1.380649e-23


def divisor_ruidoso(rs="1 kohm", rl="9 kohm"):
    c = Circuit("dr")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q(rs), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q(rl), {"1": "o", "2": "0"}))
    return c


def test_ruido_del_divisor_f_nf_te_snr_y_densidad_a_la_entrada():
    r = corre(divisor_ruidoso(), Analisis("NOISE", {
        "salida": "o", "f1": 10, "f2": 10010, "fuente": "V1", "entrada": "a",
        "resistencia_fuente": "R1", "senal_rms": "0.1", "temperatura": "300"}))
    rs, rl, T, B = 1000.0, 9000.0, 300.0, 10000.0
    rp = rs * rl / (rs + rl)
    total = math.sqrt(4 * K_B * T * rp * B)                 # el par en paralelo
    m = r.medidas
    assert abs(float(m["total_rms"]) - total) < 1e-6 * total
    # F = 1 + Rs/RL para un divisor (solo ruido térmico)
    assert abs(float(m["figura_ruido"]) - (1 + rs / rl)) < 1e-9
    assert abs(float(m["nf_db"]) - 10 * math.log10(1 + rs / rl)) < 1e-9
    assert abs(float(m["temperatura_ruido"]) - T * rs / rl) < 1e-6
    assert abs(float(m["snr_db"]) - 20 * math.log10(0.1 / total)) < 1e-6
    # densidad a la entrada = densidad de salida / |H|, |H| = RL/(Rs+RL)
    f, d_in = m["densidad_entrada"][0]
    assert abs(float(d_in) - math.sqrt(4 * K_B * T * rp) / (rl / (rs + rl))) < 1e-9 * float(d_in)


def test_ruido_sin_la_resistencia_de_fuente_se_dice():
    with pytest.raises(EntradaInvalida, match="no aporta"):
        corre(divisor_ruidoso(), Analisis("NOISE", {"salida": "o", "f1": 10, "f2": 1000,
                                                    "resistencia_fuente": "R7"}))


# ---------------------------------------------------------------- Fourier ----

def senal(f, n, fs, fun):
    ts = [k / fs for k in range(n)]
    return ts, [fun(t) for t in ts]


def test_thd_n_sinad_y_enob_de_una_senal_conocida():
    f0, fs, n = 1000.0, 64000.0, 6400                         # 100 ciclos exactos
    a1, a3, ar = 1.0, 0.01, 0.001                             # armónico 3 y «ruido» a 7,5 kHz

    def y(t):          # con 0,5 de continua: THD+N no la cuenta
        return (0.5 + a1 * math.sin(2 * math.pi * f0 * t) + a3 * math.sin(2 * math.pi * 3 * f0 * t)
                + ar * math.sin(2 * math.pi * 7500 * t))
    ts, ys = senal(f0, n, fs, y)
    r = F.thd_n(ts, ys, f0)
    thdn = math.sqrt(a3 ** 2 + ar ** 2) / a1
    assert abs(r["thd_n"] - thdn) < 1e-9
    sinad = 10 * math.log10(a1 ** 2 / (a3 ** 2 + ar ** 2))
    assert abs(r["sinad_db"] - sinad) < 1e-6
    assert abs(r["enob"] - (sinad - 1.76) / 6.02) < 1e-6


def test_ventanas_sin_ciclos_enteros():
    fs, n, f = 10000.0, 1037, 100.0                           # 10,37 ciclos
    ts, ys = senal(f, n, fs, lambda t: 2.0 * math.sin(2 * math.pi * f * t + 0.3))
    with pytest.raises(EntradaInvalida, match="ciclos"):
        F.amplitud(ts, ys, f, "rectangular")
    err_hann = abs(F.amplitud(ts, ys, f, "hann") - 2.0) / 2.0
    err_bh = abs(F.amplitud(ts, ys, f, "blackman-harris") - 2.0) / 2.0
    assert err_hann < 1e-3 and err_bh < 1e-4
    # con ciclos enteros la rectangular es exacta
    ts2, ys2 = senal(f, 1000, fs, lambda t: 2.0 * math.sin(2 * math.pi * f * t + 0.3))
    assert abs(F.amplitud(ts2, ys2, f) - 2.0) < 1e-12


def test_imd_de_dos_tonos_con_no_linealidad_cubica():
    f1, f2, fs, n = 900.0, 1100.0, 40000.0, 4000             # 0,1 s: ciclos enteros de todo
    A, a3 = 0.1, 2.0

    def y(t):
        x = A * (math.sin(2 * math.pi * f1 * t) + math.sin(2 * math.pi * f2 * t))
        return x + a3 * x ** 3
    ts, ys = senal(f1, n, fs, y)
    r = F.imd(ts, ys, f1, f2, amplitud_entrada=A)
    im3 = 0.75 * a3 * A ** 3
    tono = A + 2.25 * a3 * A ** 3
    assert abs(r["amplitudes"]["2f1-f2"] - im3) < 1e-12
    assert abs(r["amplitudes"]["2f2-f1"] - im3) < 1e-12
    assert abs(r["amplitudes"]["f1"] - tono) < 1e-12
    tdb, idb = 20 * math.log10(tono), 20 * math.log10(im3)
    assert abs(r["imd3_dbc"] - (idb - tdb)) < 1e-9
    assert abs(r["oip3_db"] - (tdb + (tdb - idb) / 2)) < 1e-9
    assert abs(r["iip3_db"] - (r["oip3_db"] - (tdb - 20 * math.log10(A)))) < 1e-9


def test_entradas_invalidas_de_fourier():
    ts, ys = senal(1, 100, 100.0, lambda t: math.sin(2 * math.pi * t))
    with pytest.raises(EntradaInvalida, match="Nyquist"):
        F.amplitud(ts, ys, 60, "hann")
    with pytest.raises(EntradaInvalida, match="ventana"):
        F.amplitud(ts, ys, 1, "kaiser")
    with pytest.raises(EntradaInvalida, match="f1 < f2"):
        F.imd(ts, ys, 2, 1)
    with pytest.raises(EntradaInvalida, match="no es uniforme"):
        F.amplitud(ts[:5] + [ts[5] + 0.003] + ts[6:], ys, 1, "hann")
