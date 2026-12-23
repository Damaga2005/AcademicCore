# SPDX-License-Identifier: MIT
"""Tests de levantamiento de límites algorítmicos y paso a paso resuelto (RF, filtros, SOA, inverso)."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from academic_core.domain.circuits.circuits.filtros_certificado import (
    calc_maximo_algebraico_filtro,
    calc_serie_e_optimo_global,
)
from academic_core.domain.circuits.circuits.limites_dispositivos import calc_limites_soa
from academic_core.domain.circuits.circuits.rf_lineas import calc_rebotes
from academic_core.domain.circuits.circuits.rf_sistemas import calc_oscilador_rf


class TestRfBergeronYOsciladorEstacionario:
    def test_rebotes_carga_rapida_y_multi_rebote_bergeron(self):
        # τ = 50 * 10 pF = 0.5 ns << T/5 = 2 ns (antes FUERA DE RANGO en FDTD)
        r_c = calc_rebotes("50 ohm", "25 ohm", "inf", "2 V", "10 ns", "6", "C", "10 pF")
        assert r_c.sello.ok
        assert "Bergeron" in r_c.sello.detalle
        assert len(r_c.valor["VL_multi_rebote"]) > 10
        assert any(p.regla == "bergeron" for p in r_c.traza.pasos)

        # Carga inductiva rápida: τ = 25 nH / 50 ohm = 0.5 ns << T/5 = 2 ns
        r_l = calc_rebotes("50 ohm", "25 ohm", "inf", "2 V", "10 ns", "6", "L", "25 nH")
        assert r_l.sello.ok
        assert "Bergeron" in r_l.sello.detalle

    def test_oscilador_rf_estacionario_no_lineal_kurokawa(self):
        # R_neg(I) = -150*(1 - 100*I^2), R_L = 50 ohm
        # En estacionario: 150*(1 - 100*I_ss^2) = 50 -> 1 - 100*I_ss^2 = 1/3 -> I_ss = sqrt(2/300) A
        # P_out = 0.5 * (2/300) * 50 = 1/6 W
        tabla = [("900 MHz", "1.4∠-20"), ("1000 MHz", "1.5∠0"), ("1100 MHz", "1.4∠20")]
        r = calc_oscilador_rf(
            tabla=tabla,
            gamma_l="0.8∠0",
            f0="1 GHz",
            q_l="50",
            r_neg_0="150 ohm",
            r_carga="50 ohm",
            alpha_sat="100",
        )
        assert r.sello.ok
        est = r.valor["estacionario"]
        assert est["oscila"] is True
        assert math.isclose(float(est["i_ss"]), math.sqrt(2.0 / 300.0), rel_tol=1e-12)
        assert math.isclose(float(est["p_out"]), 1.0 / 6.0, rel_tol=1e-12)
        assert "Leeson" in r.valor
        assert any(p.regla == "estacionario_nl" for p in r.traza.pasos)


class TestFiltrosCertificadoSturmYSerieE:
    def test_maximo_algebraico_filtro_segundo_orden_alto_q(self):
        # H(s) = w0^2 / (s^2 + (w0/Q)s + w0^2) con w0 = 2*pi*1000, Q = 10
        # Pico exacto de |H(jω)|: Q / sqrt(1 - 1/(4*Q^2)) = 10 / sqrt(1 - 1/400) ≈ 10.012523
        w0 = Decimal("6283.185307179586")
        q = Decimal("10")
        r = calc_maximo_algebraico_filtro(
            num=[str(w0 * w0)],
            den=["1", str(w0 / q), str(w0 * w0)],
            f_min="100 Hz",
            f_max="10 kHz",
        )
        assert r.sello.ok
        assert r.valor["certificado_sturm"] is True
        assert r.valor["n_puntos_criticos_amp"] >= 1
        esperado = 10.0 / math.sqrt(1.0 - 1.0 / 400.0)
        assert math.isclose(float(r.valor["max_ganancia"]), esperado, rel_tol=1e-6)

    def test_serie_e_optimo_global_certificado(self):
        r = calc_serie_e_optimo_global(
            f0_obj="1 kHz",
            serie="E24",
            r_min="1 kohm",
            r_max="100 kohm",
            c_min="1 nF",
            c_max="100 nF",
        )
        assert r.sello.ok
        assert r.valor["optimo_global_certificado"] is True
        assert r.valor["error_rel"] < Decimal("0.01")
        assert r.valor["combinaciones_evaluadas"] > 100


class TestSoaPulsado:
    def test_soa_pulsado_permite_mayor_potencia_que_dc(self):
        # DC: P_term = (150 - 25)/25 = 5 W; con pulso t_p = 1 ms, tau_th = 10 ms, D = 0.1 -> Zth < 25 K/W
        r_dc = calc_limites_soa(
            v_op="20 V", i_op="0.5 A", i_max="2 A", tipo="bjt",
            v_max="60 V", tj_max="150", t_amb="25", rth_ja="25",
        )
        assert r_dc.valor["dentro_soa"] is False  # 10 W > 5 W

        r_pulso = calc_limites_soa(
            v_op="20 V", i_op="0.5 A", i_max="2 A", tipo="bjt",
            v_max="60 V", tj_max="150", t_amb="25", rth_ja="25",
            t_pulso="1 ms", duty_pulso="0.1", tau_termica="10 ms",
        )
        assert r_pulso.sello.ok
        assert r_pulso.valor["zth_efectiva"] < Decimal("25")
        assert r_pulso.valor["p_max_efectiva"] > Decimal("10")
        assert r_pulso.valor["dentro_soa"] is True
        assert any(p.regla == "derrateo_pulsado" for p in r_pulso.traza.pasos)
