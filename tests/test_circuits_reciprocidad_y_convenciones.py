# SPDX-License-Identifier: MIT
"""Tests de reciprocidad sobre circuitos con pasos (C-01) y conversión RMS/pico (C-04)."""

from __future__ import annotations

from decimal import Decimal
import math

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.convenciones_ac import calc_convencion_rms_pico
from academic_core.domain.circuits.circuits.reciprocidad import calc_reciprocidad
from academic_core.domain.circuits.units import Quantity, parse_unit


def _red_t_pasiva() -> Circuit:
    # Red T asimétrica: R1=2 ohm (n1-n2), R2=3 ohm (n2-0), R3=5 ohm (n2-n3), R4=7 ohm (n3-0)
    c = Circuit("red-t-asimetrica")
    ohm = parse_unit("ohm")
    c.add(Component("R1", "R", Quantity(Decimal("2"), ohm), {"1": "n1", "2": "n2"}))
    c.add(Component("R2", "R", Quantity(Decimal("3"), ohm), {"1": "n2", "2": "0"}))
    c.add(Component("R3", "R", Quantity(Decimal("5"), ohm), {"1": "n2", "2": "n3"}))
    c.add(Component("R4", "R", Quantity(Decimal("7"), ohm), {"1": "n3", "2": "0"}))
    return c


class TestReciprocidad:
    def test_red_pasiva_asimetrica_es_reciproca_en_ambos_modos(self):
        c = _red_t_pasiva()
        # Modo corriente -> tensión: Z_21 = Z_12
        # Con I en n1: R_eq vista desde n2 = R2 || (R3 + R4) = 3 || 12 = 36/15 = 2.4 ohm
        # V(n2) = 2.4 V, divisor a n3: V(n3) = 2.4 * 7 / 12 = 1.4 V -> Z_21 = 1.4 ohm
        r_iv = calc_reciprocidad(c, ("n1", "0"), ("n3", "0"), modo="corriente_tension", excitacion="1")
        assert r_iv.sello.ok
        assert r_iv.valor["reciproca"] is True
        assert abs(r_iv.valor["transferencia_ab"] - Decimal("1.4")) < Decimal("1e-20")
        assert abs(r_iv.valor["transferencia_ba"] - Decimal("1.4")) < Decimal("1e-20")
        assert len(r_iv.traza.pasos) >= 4

        # Modo tensión -> corriente: Y_21 = Y_12
        r_vi = calc_reciprocidad(c, ("n1", "0"), ("n3", "0"), modo="tension_corriente", excitacion="10")
        assert r_vi.sello.ok
        assert r_vi.valor["reciproca"] is True
        assert r_vi.valor["desviacion"] < Decimal("1e-20")

    def test_red_con_fuente_dependiente_rompe_reciprocidad(self):
        c = _red_t_pasiva()
        # Añadimos VCVS de ganancia 4 controlada por V(n1, 0) en serie hacia n3
        c.add(Component(
            "E1", "E", Quantity(Decimal("4"), parse_unit("1")),
            {"+": "n4", "-": "0"},
            {"cp": "n1", "cn": "0"},
        ))
        c.add(Component("R5", "R", Quantity(Decimal("4"), parse_unit("ohm")), {"1": "n4", "2": "n3"}))
        r = calc_reciprocidad(c, ("n1", "0"), ("n3", "0"), modo="corriente_tension", excitacion="1")
        assert r.sello.ok
        assert r.valor["tiene_dependientes"] is True
        assert r.valor["reciproca"] is False
        assert r.valor["desviacion"] > Decimal("0.1")

    def test_rechaza_puerto_invalido_o_reactivos(self):
        c = _red_t_pasiva()
        with pytest.raises(EntradaInvalida):
            calc_reciprocidad(c, ("n1", "n1"), ("n3", "0"))
        with pytest.raises(EntradaInvalida):
            calc_reciprocidad(c, ("inexistente", "0"), ("n3", "0"))


class TestConvencionRmsPico:
    def test_senoidal_rms_pico_pp_dbv_dbm(self):
        # 230 V RMS -> 230*sqrt(2) V pico
        r = calc_convencion_rms_pico("230", "rms", "pico", forma="senoidal")
        assert r.sello.ok
        assert math.isclose(float(r.valor["valor_convertido"]), 230.0 * math.sqrt(2.0), rel_tol=1e-12)
        assert math.isclose(float(r.valor["pico_a_pico"]), 460.0 * math.sqrt(2.0), rel_tol=1e-12)

        # 0 dBm en 50 ohm -> V_rms = sqrt(0.001 * 50) = sqrt(0.05) V
        r_dbm = calc_convencion_rms_pico("0", "dbm", "rms", forma="senoidal", r_ref="50")
        assert r_dbm.sello.ok
        assert math.isclose(float(r_dbm.valor["valor_convertido"]), math.sqrt(0.05), rel_tol=1e-12)

    def test_triangular_y_pulsos_con_duty(self):
        r_tri = calc_convencion_rms_pico("10", "pico", "rms", forma="triangular")
        assert r_tri.sello.ok
        assert math.isclose(float(r_tri.valor["valor_convertido"]), 10.0 / math.sqrt(3.0), rel_tol=1e-12)

        r_pwm = calc_convencion_rms_pico("12", "pico", "rms", forma="pulsos", duty="0.25")
        assert r_pwm.sello.ok
        assert abs(r_pwm.valor["valor_convertido"] - Decimal("6")) < Decimal("1e-25")

    def test_conversion_de_fase_cos_sin_y_signo_tiempo(self):
        # cos(wt + 30°) = sin(wt + 120°); en e^{-jwt} conjuga -> -120°
        r = calc_convencion_rms_pico(
            "10", "pico", "rms",
            fase_deg="30",
            referencia_origen="cos",
            referencia_destino="sin",
            tiempo_origen="e+jwt",
            tiempo_destino="e-jwt",
        )
        assert r.sello.ok
        assert r.valor["fase_destino_deg"] == Decimal("-120")

    def test_entradas_invalidas(self):
        with pytest.raises(EntradaInvalida):
            calc_convencion_rms_pico("10", "dbm", "rms", unidad="A")
        with pytest.raises(EntradaInvalida):
            calc_convencion_rms_pico("10", "pico", "rms", forma="pulsos")
