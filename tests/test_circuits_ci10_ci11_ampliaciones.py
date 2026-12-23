# SPDX-License-Identifier: MIT
"""Tests de ampliaciones CI-10 (dispersión microstrip y guía) y CI-11 (Ćuk/SEPIC, CMC, saturación, RCD)."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.potencia_avanzada import (
    calc_aislado_no_ideal,
    calc_compensador_dcdc,
    calc_cuk_sepic_real,
    calc_saturacion_suave,
)
from academic_core.domain.circuits.circuits.rf_dispersion import (
    calc_guia_dispersion,
    calc_microstrip_dispersion,
)


class TestRfDispersion:
    def test_microstrip_dispersion_getsinger(self):
        # Microstrip 50 ohm sobre FR4 (eps_r=4.4, eps_eff0=3.3, h=1.6 mm) a 10 GHz
        r = calc_microstrip_dispersion(
            z0_dc="50 ohm",
            eps_r="4.4",
            eps_eff0="3.3",
            h="1.6 mm",
            f="10 GHz",
        )
        assert r.sello.ok
        v = r.valor
        assert Decimal("3.3") < v["eps_eff_f"] < Decimal("4.4")
        assert v["z0_f"] < Decimal("50")
        assert v["lambda_g"] > Decimal("0")

    def test_guia_rectangular_te10_dispersion_y_perdidas(self):
        # WR-90: a = 22.86 mm, b = 10.16 mm, f = 10 GHz, cobre sigma = 5.8e7 S/m
        r = calc_guia_dispersion(a="22.86 mm", b="10.16 mm", f="10 GHz", sigma="5.8e7")
        assert r.sello.ok
        v = r.valor
        # f_c = c / (2 * 0.02286) ≈ 6.557 GHz
        assert math.isclose(float(v["f_c"]), 299792458.0 / (2.0 * 0.02286), rel_tol=1e-9)
        assert v["v_p"] > Decimal("299792458")
        assert v["v_g"] < Decimal("299792458")
        assert v["alpha_c_db_m"] > Decimal("0")

        with pytest.raises(EntradaInvalida):
            calc_guia_dispersion(a="22.86 mm", b="10.16 mm", f="5 GHz")


class TestPotenciaAvanzada:
    def test_cuk_sepic_ccm_parasitos_y_dcm(self):
        # CCM con parásitos
        r_ccm = calc_cuk_sepic_real(
            topologia="sepic",
            vg="12 V",
            d="0.5",
            r_carga="10 ohm",
            l1="1 mH",
            l2="1 mH",
            fs="50 kHz",
            rl1="0.1 ohm",
            rl2="0.1 ohm",
            ron="0.05 ohm",
            vf="0.5 V",
        )
        assert r_ccm.sello.ok
        assert r_ccm.valor["modo"] == "CCM"
        assert Decimal("0") < r_ccm.valor["eta"] < Decimal("1")
        assert r_ccm.valor["vo"] < Decimal("12")

        # DCM cerrado: L1=L2=20 uH -> Le=10 uH, Ts=20 us, R=100 ohm -> Ke = 20e-6 / 2e-3 = 0.01 < 0.25
        # M_DCM = D / sqrt(Ke) = 0.5 / 0.1 = 5 -> |Vo| = 60 V (en Cuk, Vo = -60 V)
        r_dcm = calc_cuk_sepic_real(
            topologia="cuk",
            vg="12 V",
            d="0.5",
            r_carga="100 ohm",
            l1="20 uH",
            l2="20 uH",
            fs="50 kHz",
        )
        assert r_dcm.sello.ok
        assert r_dcm.valor["modo"] == "DCM"
        assert abs(r_dcm.valor["vo"] - Decimal("-60")) < Decimal("1e-20")

    def test_compensador_tipo2_tipo3_y_cmc(self):
        r2 = calc_compensador_dcdc(
            fc="5 kHz",
            fase_planta_deg="-100",
            ganancia_planta_db="-10",
            margen_fase_obj_deg="60",
            tipo="tipo2",
            duty_cmc="0.6",
            pendiente_subida_m1="1e5",
            pendiente_bajada_m2="3e5",
            rampa_mc="1.5e5",
        )
        assert r2.sello.ok
        assert r2.valor["phi_boost_deg"] == Decimal("70")
        assert r2.valor["rampa_min_a_s"] == Decimal("100000")
        assert r2.valor["cmc_estable"] is True

        r3 = calc_compensador_dcdc(
            fc="10 kHz",
            fase_planta_deg="-150",
            ganancia_planta_db="-20",
            margen_fase_obj_deg="60",
            tipo="tipo3",
        )
        assert r3.sello.ok
        assert r3.valor["phi_boost_deg"] == Decimal("120")
        assert r3.valor["r3"] > Decimal("0") and r3.valor["c3"] > Decimal("0")

    def test_saturacion_suave_frohlich_kennelly(self):
        r = calc_saturacion_suave(
            b_sat="0.4 T",
            h0="100",
            h="100",
            l0="1 mH",
            i_sat="10 A",
            i_dc="10 A",
        )
        assert r.sello.ok
        assert abs(r.valor["b"] - Decimal("0.2")) < Decimal("1e-25")
        assert abs(r.valor["l_inc"] - Decimal("0.00025")) < Decimal("1e-25")
        assert r.valor["i_caida_30pct"] > Decimal("0")

    def test_aislado_no_ideal_rcd(self):
        # Flyback: Vo=12 V, Io=2 A (Po=24 W), Ipk=4 A, Llk=10 uH, fs=100 kHz, n=4 (nVo=48 V), Vclamp=80 V
        # E_lk = 0.5*10e-6*16 = 80 uJ; P_clamp = 80e-6 * 1e5 * 80 / (80 - 48) = 8 * 80 / 32 = 20 W
        r = calc_aislado_no_ideal(
            vo="12 V",
            io="2 A",
            ipk="4 A",
            l_lk="10 uH",
            fs="100 kHz",
            n_rel="4",
            v_clamp="80 V",
            r_pri_eq="0.5 ohm",
            i_pri_rms="2 A",
            vf_sec="0.5 V",
        )
        assert r.sello.ok
        assert abs(r.valor["p_clamp"] - Decimal("20")) < Decimal("1e-20")
        assert abs(r.valor["r_clamp"] - Decimal("320")) < Decimal("1e-20")
        assert Decimal("0") < r.valor["eta"] < Decimal("1")
