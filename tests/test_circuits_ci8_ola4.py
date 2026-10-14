# SPDX-License-Identifier: MIT
"""CI-8 ola 4 (§14.2.4 analógico): op-amp real, realimentación, filtros,
orden, osciladores/555, Schmitt, espejo, ADC y ruido.

Fórmula cerrada con comprobación ejecutada (inversa, identidad o doble
descomposición). La mitad son casos malos.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import calc_analogico as a
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida


def _cerca(x: Decimal, y: Decimal, tol: Decimal = Decimal("1e-6")):
    if x == y == 0:
        return True
    return abs(x - y) <= max(abs(x), abs(y)) * tol


def test_opamp_real_741_a_10():
    r = a.calc_opamp_real("100000", "1 MHz", "0.5 V/s", vos="1 mV",
                          ib="100 nA", rf="100k", acl="10", vp="5 V")
    assert r.sello.ok
    assert r.valor["f_cl"] == Decimal(100000)
    assert _cerca(r.valor["fmax_sr"], Decimal("0.015915494309189533"),
                  Decimal("1e-9"))
    assert r.valor["Verr"] == Decimal("0.02")


def test_opamp_real_sin_realimentacion_se_rechaza():
    with pytest.raises(EntradaInvalida, match="Acl < Avol"):
        a.calc_opamp_real("10", "1 MHz", "0.5 V/s", acl="10")


def test_realimentacion_1000_con_001():
    r = a.calc_realimentacion("1000", "0.01", bw="10 Hz", rin="10k",
                              rout="100")
    assert r.sello.ok
    assert _cerca(r.valor["Af"], Decimal("90.90909090909091"),
                  Decimal("1e-9"))
    assert r.valor["BWf"] == Decimal(110)
    assert r.valor["Rinf"] == Decimal(110000)
    assert _cerca(r.valor["Routf"], Decimal("9.09090909090909"),
                  Decimal("1e-9"))


def test_realimentacion_con_a_negativa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="A > 0"):
        a.calc_realimentacion("-5", "0.01")


def test_filtro_pb_rc_1k():
    r = a.calc_filtro_rc("pb-rc", "1k", c="160n", f="1 kHz")
    assert r.sello.ok
    assert _cerca(r.valor["fc"], Decimal("994.7183943243458"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["Hmag"], Decimal("0.7052"), Decimal("1e-3"))
    assert _cerca(r.valor["Hfase_deg"], Decimal("-45.15"),
                  Decimal("1e-2"))


def test_filtro_pa_rc_100hz():
    r = a.calc_filtro_rc("pa-rc", "1k", c="160n", f="100 Hz")
    assert r.sello.ok
    assert _cerca(r.valor["Hmag"], Decimal("0.10003"), Decimal("1e-3"))
    assert _cerca(r.valor["Hfase_deg"], Decimal("84.26"),
                  Decimal("1e-2"))


def test_filtro_con_tipo_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida, match="pb-rc"):
        a.calc_filtro_rc("rechazo-rc", "1k", c="160n")


def test_sallen_key_butterworth_1khz():
    r = a.calc_sallen_key("1 kHz", "10n")
    assert r.sello.ok
    assert _cerca(r.valor["R"], Decimal("15915.494309189534"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["K"], Decimal("1.5858"), Decimal("1e-3"))


def test_sallen_key_con_q_imposible_se_rechaza():
    with pytest.raises(EntradaInvalida, match="K.*≤ 1|Q < 50"):
        a.calc_sallen_key("1 kHz", "10n", q="0.4")


def test_orden_butterworth_3_20_octava():
    r = a.calc_orden_filtro("3", "20", "1 kHz", "2 kHz")
    assert r.sello.ok
    assert r.valor["N"] == 4
    assert r.valor["cumple"] is True
    assert r.valor["As_con_N-1"] < Decimal(20)


def test_orden_con_fs_menor_se_rechaza():
    with pytest.raises(EntradaInvalida, match="fs > fp"):
        a.calc_orden_filtro("3", "20", "2 kHz", "1 kHz")


def test_wien_16k_10n():
    r = a.calc_oscilador("wien", r="16k", c="10n")
    assert r.sello.ok
    assert _cerca(r.valor["f"], Decimal("994.7183943243458"),
                  Decimal("1e-9"))
    assert r.valor["K_arranque"] == 3


def test_555_astable():
    r = a.calc_oscilador("555-astable", r1="1k", r2="10k", c="100n")
    assert r.sello.ok
    assert _cerca(r.valor["f"], Decimal("685.7142857142857"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["D"], Decimal("0.5238095238095238"),
                  Decimal("1e-9"))


def test_555_monoestable_11ms():
    r = a.calc_oscilador("555-monoestable", r1="10k", c="100n")
    assert r.sello.ok
    assert r.valor["t"] == Decimal("0.00110000")


def test_oscilador_con_tipo_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida, match="wien"):
        a.calc_oscilador("colpitts", r="1k", c="10n")


def test_schmitt_10k_100k_13v():
    r = a.calc_schmitt("10k", "100k", "13 V")
    assert r.sello.ok
    assert _cerca(r.valor["Vth"], Decimal("1.1818181818181818"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["Vtl"], -r.valor["Vth"], Decimal("1e-12"))
    assert _cerca(r.valor["H"], Decimal("2.3636363636363636"),
                  Decimal("1e-9"))


def test_espejo_1ma():
    r = a.calc_espejo("1 mA")
    assert r.sello.ok
    assert _cerca(r.valor["Iout"], Decimal("0.0009803921568627451"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["error"], Decimal("0.0196078431372549"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["Rout"], Decimal("102000"), Decimal("1e-6"))


def test_espejo_en_saturacion_se_rechaza():
    with pytest.raises(EntradaInvalida, match="activa"):
        a.calc_espejo("1 mA", vce="0.1 V")


def test_adc_10_bits_5v():
    r = a.calc_adc(n="10", vfs="5 V", sinad="61.96", fin="1 kHz")
    assert r.sello.ok
    assert r.valor["LSB"] == Decimal("0.0048828125")
    assert r.valor["SQNR_dB"] == Decimal("61.96")
    assert _cerca(r.valor["ENOB"], Decimal(10), Decimal("1e-6"))
    assert r.valor["fs_min"] == Decimal(2000)


def test_adc_con_n_cero_se_rechaza():
    with pytest.raises(EntradaInvalida, match="entero"):
        a.calc_adc(n="0")


def test_ruido_friis_2_etapas():
    r = a.calc_ruido(etapas="G=10,F=2;G=10,F=3")
    assert r.sello.ok
    assert r.valor["F"] == Decimal("2.2")
    assert _cerca(r.valor["NF_dB"], Decimal("3.424"), Decimal("1e-3"))
    assert r.valor["Vn"] > 0


def test_ruido_termico_1k_1mhz():
    r = a.calc_ruido()
    assert r.sello.ok
    assert _cerca(r.valor["Vn"], Decimal("4.002e-6"), Decimal("1e-3"))


def test_ruido_con_f_menor_que_1_se_rechaza():
    with pytest.raises(EntradaInvalida, match="F ≥ 1"):
        a.calc_ruido(etapas="G=10,F=0.5")


def test_toda_calculadora_nueva_tiene_ficha():
    from academic_core.domain.engineering.circuits.calculadoras import CALC
    for cid in ("CI-CALC-opamp-real", "CI-CALC-realimentacion",
                "CI-CALC-filtro-rc", "CI-CALC-sallen-key",
                "CI-CALC-orden-filtro", "CI-CALC-oscilador",
                "CI-CALC-schmitt", "CI-CALC-espejo", "CI-CALC-adc",
                "CI-CALC-ruido"):
        assert cid in CALC, cid
