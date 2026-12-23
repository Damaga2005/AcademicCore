# SPDX-License-Identifier: MIT
"""Tests de ampliaciones CI-9: PLL sintetizador/PI, diseño inverso ADC/DAC, SC no ideal y MOS VSB<0."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.convertidores_datos import calc_diseno_adc_dac
from academic_core.domain.circuits.circuits.dispositivos_ext import calc_umbral_mos
from academic_core.domain.circuits.circuits.pll_sintesis import calc_pll_sintesis
from academic_core.domain.circuits.circuits.sc_no_ideal import calc_sc_no_ideal


class TestPllSintesis:
    def test_sintesis_frecuencia_y_filtro_pi(self):
        # f_ref = 10 MHz, R = 100 -> canal 100 kHz; N = 900 -> 90 MHz + f_mix 10 MHz = 100 MHz
        # Kd = 0.5 V/rad, Ko = 2e6 rad/s/V, N = 10 -> Kv = 1e5
        # wn_obj = 1000 rad/s, zeta_obj = 0.707, C1 = 10 nF
        # tau1 = Kv/wn^2 = 0.1 s -> R1 = 10 Mohm; tau2 = 2*0.707/1000 = 1.414e-3 s -> R2 = 141.4 kohm
        r = calc_pll_sintesis(
            kd="0.5",
            ko="2e6",
            n_div="10",
            r_div="2",
            f_ref="1 MHz",
            f_mix="5 MHz",
            filtro="pi",
            wn_obj="1000",
            zeta_obj="0.707",
            c1="10 nF",
            delta_f_step="500 Hz",
            delta_f_rampa="1000",
        )
        assert r.sello.ok
        v = r.valor
        assert v["f_out"] == Decimal("10000000")  # (10/2)*1e6 + 5e6 = 10 MHz
        assert v["espaciado_canal"] == Decimal("500000")
        assert abs(v["r1"] - Decimal("10000000")) < Decimal("1e-10")
        assert abs(v["r2"] - Decimal("141400")) < Decimal("1e-10")
        assert v["error_fase_escalon_f"] == Decimal("0")  # tipo 2 -> 0 ante escalón de frecuencia
        assert v["error_fase_rampa_f"] > Decimal("0")
        assert v["t_captura"] > Decimal("0")

    def test_filtro_atraso_adelanto_analisis(self):
        r = calc_pll_sintesis(
            kd="1",
            ko="1e5",
            n_div="1",
            filtro="atraso_adelanto",
            tau1="10 ms",
            tau2="1 ms",
            delta_f_step="100 Hz",
        )
        assert r.sello.ok
        # Tipo 1 -> error de fase estacionario no nulo ante salto de frecuencia: dw / Kv
        expected_err = 2.0 * math.pi * 100.0 / 1e5
        assert math.isclose(float(r.valor["error_fase_escalon_f"]), expected_err, rel_tol=1e-12)


class TestDisenoAdcDac:
    def test_bits_desde_resolucion_y_reloj_sar(self):
        # Vref = 5 V, resolucion_obj = 1 mV -> 5/0.001 = 5000 -> ceil(log2(5000)) = 13 bits (2^13 = 8192)
        # fs = 100 kHz, ks = 2 -> f_clk_sar = (13 + 2) * 100 kHz = 1.5 MHz
        r = calc_diseno_adc_dac(
            resolucion_obj="1 mV",
            vref="5 V",
            f_muestreo="100 kHz",
            ciclos_muestreo="2",
        )
        assert r.sello.ok
        v = r.valor
        assert v["n_bits"] == 13
        assert v["lsb_real"] <= Decimal("0.001")
        assert v["f_clk_sar"] == Decimal("1500000")

    def test_vref_desde_n_y_resolucion_y_bits_desde_sqnr(self):
        r_vref = calc_diseno_adc_dac(n_bits="12", resolucion_obj="1 mV")
        assert r_vref.sello.ok
        assert r_vref.valor["vref"] == Decimal("4.096")

        r_sqnr = calc_diseno_adc_dac(sqnr_obj="74")
        assert r_sqnr.sello.ok
        assert r_sqnr.valor["n_bits"] == 12  # 6.02*12+1.76 = 74.00 dB


class TestScNoIdealYMosVsbNegativo:
    def test_sc_establecimiento_y_ruido_ktc(self):
        # C = 1 pF, f_clk = 1 MHz (T_s/2 = 500 ns), R_on = 50 kohm -> tau_on = 50 ns -> ratio = 10
        r = calc_sc_no_ideal(
            c="1 pF",
            f_clk="1 MHz",
            r_on="50 kohm",
            t="300 K",
            vn_max="100 uV",
            error_max="1e-4",
        )
        assert r.sello.ok
        v = r.valor
        assert math.isclose(float(v["error_establecimiento"]), math.exp(-10.0), rel_tol=1e-12)
        assert v["r_eq_real"] > v["r_eq_ideal"]
        # Oráculo independiente kT/C a 300 K, C = 1 pF -> sqrt(2 * 1.380649e-23 * 300 / 1e-12) ≈ 91.02 uV
        expected_vn2 = math.sqrt(2.0 * 1.380649e-23 * 300.0 / 1e-12)
        assert math.isclose(float(v["vn_rms_2fases"]), expected_vn2, rel_tol=1e-6)
        assert v["c_min_ruido"] > Decimal("0")
        assert v["r_on_max"] > Decimal("0")

    def test_calc_umbral_mos_acepta_vsb_negativo_en_rango(self):
        r0 = calc_umbral_mos("1e17 cm-3", "10 nm", vsb="0 V")
        r_neg = calc_umbral_mos("1e17 cm-3", "10 nm", vsb="-0.3 V")
        assert r0.sello.ok and r_neg.sello.ok
        assert r_neg.valor["Vt"] < r0.valor["Vt"]
        with pytest.raises(EntradaInvalida):
            calc_umbral_mos("1e17 cm-3", "10 nm", vsb="-2 V")


class TestTramosBjtEarlyYJFet:
    def test_bjt_tramos_con_efecto_early_ro(self):
        from fractions import Fraction
        from academic_core.domain.circuits.circuit import Circuit, Component
        from academic_core.domain.circuits.circuits.tramos_bjt import (
            ModeloBJTTramos, solve_piecewise_bjt,
        )
        from academic_core.domain.circuits.units import Quantity, parse_unit

        # Etapa EC simple: VCC=12 V, RC=1 kohm, VBB=1.7 V, RB=100 kohm
        # Sin Early: IB = (1.7-0.7)/100k = 10 uA, beta=100 -> IC = 1 mA, VCE = 11 V
        # Con ro = 10 kohm: IC = 1 mA + VCE/10k, VCE = 12 - 1k*IC
        # -> VCE = 12 - 1 - 0.1*VCE -> 1.1*VCE = 11 -> VCE = 10 V, IC = 2 mA exactos!
        c = Circuit("bjt-early")
        c.add(Component("V1", "V", Quantity(Decimal("12"), parse_unit("V")), {"+": "vcc", "-": "0"}))
        c.add(Component("V2", "V", Quantity(Decimal("1.7"), parse_unit("V")), {"+": "vbb", "-": "0"}))
        c.add(Component("R1", "R", Quantity(Decimal("1000"), parse_unit("ohm")), {"1": "vcc", "2": "col"}))
        c.add(Component("R2", "R", Quantity(Decimal("100000"), parse_unit("ohm")), {"1": "vbb", "2": "base"}))
        c.add(Component("Q1", "Q", Quantity(Decimal("0"), parse_unit("1")), {"C": "col", "B": "base", "E": "0"}))

        sol = solve_piecewise_bjt(c, {"Q1": ModeloBJTTramos("Q1", beta=Fraction(100), ro=Fraction(10000))})
        assert sol.estados["Q1"] == "ACTIVA"
        assert sol.bjt["Q1"].vce == Fraction(10)
        assert sol.bjt["Q1"].ic == Fraction(2, 1000)

    def test_jfet_con_diodo_a_tramos(self):
        from fractions import Fraction
        from academic_core.domain.circuits.circuit import Circuit, Component
        from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
        from academic_core.domain.circuits.circuits.tramos_bjt import solve_piecewise_bjt
        from academic_core.domain.circuits.mna.jfet import LAMBDA_DIM
        from academic_core.domain.circuits.units import Quantity, Unit, parse_unit

        # JFET canal N (Idss=8 mA, Vp=4 V, Lambda=0)
        # Drenador a 12 V por R1=1 kohm, surtidor a diodo D1 (Vgamma=0.7 V) a masa, puerta a masa
        c = Circuit("jfet-diodo")
        c.add(Component("V1", "V", Quantity(Decimal("12"), parse_unit("V")), {"+": "vdd", "-": "0"}))
        c.add(Component("R1", "R", Quantity(Decimal("1000"), parse_unit("ohm")), {"1": "vdd", "2": "drn"}))
        c.add(Component(
            "J1", "J", None,
            {"D": "drn", "G": "0", "S": "src"},
            {
                "polarity": "NCHAN",
                "Idss": Quantity(Decimal("0.008"), parse_unit("A")),
                "Vp": Quantity(Decimal("4"), parse_unit("V")),
                "Lambda": Quantity(Decimal("0"), Unit("1/V", "1/V", "", LAMBDA_DIM, Decimal(1))),
            },
        ))
        c.add(Component("D1", "D", None, {"A": "src", "K": "0"}))

        sol = solve_piecewise_bjt(c, {"D1": ModeloDiodo("D1", vgamma=Fraction(7, 10))})
        assert sol.estados["D1"] == "ON"
        assert "J1" in sol.mos
        # Vgs = -0.7 V -> Id = 0.5e-3 * (-0.7 - (-4))^2 = 0.5e-3 * 3.3^2 = 5.445 mA
        assert abs(float(sol.mos["J1"]["id"]) - 0.005445) < 1e-5

