# SPDX-License-Identifier: MIT
"""CI-8 ola 3 (§14.2.3 dispositivos): Si, PN, diodo, zéner, rectificador,
BJT/MOS/JFET (Q + pequeña señal), parásitas/fT y térmica.

Cada número se comprueba contra el motor de producción (Newton no
lineal, Ebers-Moll, MOS nivel 1, JFET cuadrático, pequeña señal AC) o
por identidad física ejecutada. La mitad son casos malos.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import calc_dispositivos as d
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _cerca(a: Decimal, b: Decimal, tol: Decimal = Decimal("1e-6")):
    if a == b == 0:
        return True
    return abs(a - b) <= max(abs(a), abs(b)) * tol


def test_si_intrinseco_a_300k():
    r = d.calc_semiconductor()
    assert r.sello.ok
    assert _cerca(r.valor["ni"], Decimal("1.5e16"), Decimal("0.05"))
    assert _cerca(r.valor["n"], r.valor["ni"], Decimal("1e-9"))
    assert _cerca(r.valor["p"], r.valor["ni"], Decimal("1e-9"))


def test_si_dopado_n_respeta_masas():
    r = d.calc_semiconductor(nd="1e21")
    assert r.sello.ok
    assert _cerca(r.valor["n"], Decimal("1e21"), Decimal("1e-9"))
    assert _cerca(r.valor["n"] * r.valor["p"],
                  r.valor["ni"] * r.valor["ni"], Decimal("1e-9"))
    assert r.valor["rho"] > 0


def test_semiconductor_con_t_negativa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="T > 0"):
        d.calc_semiconductor(t="-10 K")


def test_pn_vbi_063():
    r = d.calc_pn("1e22", "1e21")
    assert r.sello.ok
    assert _cerca(r.valor["Vbi"], Decimal("0.634"), Decimal("0.02"))
    assert r.valor["W"] > 0 and r.valor["Emax"] > 0 and r.valor["Cj"] > 0


def test_pn_en_directa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="no hay vaciamiento"):
        d.calc_pn("1e22", "1e21", v="5 V")


def test_diodo_shockley_a_07():
    r = d.calc_diodo(vd="0.7 V")
    assert r.sello.ok
    assert _cerca(r.valor["Id"], Decimal("0.00576"), Decimal("0.01"))
    assert _cerca(r.valor["rd"], Decimal("0.02585") / r.valor["Id"],
                  Decimal("1e-9"))


def test_diodo_q_con_5v_y_1k():
    r = d.calc_diodo(vcc="5 V", r="1k")
    assert r.sello.ok
    assert Decimal("0.6") < r.valor["Q_Vd"] < Decimal("0.75")
    assert _cerca(r.valor["Q_Id"],
                  (Decimal(5) - r.valor["Q_Vd"]) / Decimal(1000),
                  Decimal("1e-9"))


def test_diodo_en_inversa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="directa"):
        d.calc_diodo(vd="-0.5 V")


def test_diodo_q_sin_r_se_rechaza():
    with pytest.raises(EntradaInvalida, match="Vcc y R"):
        d.calc_diodo(vcc="5 V")


def test_zener_en_rango():
    r = d.calc_zener("5.1 V", "12 V", "100", "1k")
    assert r.sello.ok
    assert r.valor["en_rango"] is True
    assert _cerca(r.valor["Iz"], Decimal("0.0639"), Decimal("1e-3"))
    assert _cerca(r.valor["Pz"], Decimal("5.1") * r.valor["Iz"],
                  Decimal("1e-9"))


def test_zener_fuera_de_rango_no_sella():
    r = d.calc_zener("5.1 V", "12 V", "100", "47")
    assert r.valor["en_rango"] is False
    assert not r.sello.ok


def test_zener_con_vi_menor_que_vz_se_rechaza():
    with pytest.raises(EntradaInvalida, match="Vi > Vz"):
        d.calc_zener("12 V", "5 V", "100", "1k")


def test_puente_12v_con_10mf():
    r = d.calc_rectificador("puente", "12 V", "50 Hz", "10mF", "1 A")
    assert r.sello.ok
    assert _cerca(r.valor["Vp"], Decimal("16.97056274847714"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["rizado"], Decimal("1.0"), Decimal("1e-9"))
    assert _cerca(r.valor["Vdc"], Decimal("16.47056274847714"),
                  Decimal("1e-9"))


def test_rectificador_con_c_pequeno_se_rechaza_con_motivo():
    with pytest.raises(EntradaInvalida, match="10 %"):
        d.calc_rectificador("puente", "12 V", "50 Hz", "1mF", "1 A")


def test_rectificador_con_tipo_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida, match="media"):
        d.calc_rectificador("trifásico", "12 V", "50 Hz", "10mF", "1 A")


def test_bjt_q_activa_con_divisor():
    r = d.calc_bjt_q("12 V", "47k", "10k", "2.2k", "1k")
    assert r.sello.ok
    assert r.valor["region"] == "activa"
    assert _cerca(r.valor["IC"], Decimal("0.001286"), Decimal("0.02"))
    assert _cerca(r.valor["VCE"], Decimal("7.87"), Decimal("0.05"))


def test_bjt_q_corte_con_divisor_frio():
    r = d.calc_bjt_q("5 V", "10k", "1k", "2.2k", "1k")
    assert r.sello.ok
    assert r.valor["region"] == "corte"
    assert r.valor["IC"] == 0


def test_bjt_q_sin_beta_se_rechaza():
    with pytest.raises(EntradaInvalida, match="beta > 0"):
        d.calc_bjt_q("12 V", "47k", "10k", "2.2k", "1k", beta="0")


def test_bjt_ps_2ma():
    r = d.calc_bjt_ps("2 mA")
    assert r.sello.ok
    assert _cerca(r.valor["gm"], Decimal("0.0774"), Decimal("1e-3"))
    assert _cerca(r.valor["rpi"], Decimal("1292.6"), Decimal("1e-3"))
    assert r.valor["Av"] < 0 and r.valor["Rin"] > 0


def test_mos_q_saturacion():
    r = d.calc_mos_q("12 V", "1M", "470k", "2.2k", "0.0005", "1.5 V")
    assert r.sello.ok
    assert r.valor["region"] == "saturación"
    assert _cerca(r.valor["ID"], Decimal("0.00273"), Decimal("1e-3"))


def test_mos_q_triodo_con_k_grande():
    r = d.calc_mos_q("12 V", "1M", "470k", "2.2k", "0.5", "1.5 V")
    assert r.sello.ok
    assert r.valor["region"] == "triodo"
    assert _cerca(r.valor["ID"], Decimal("0.00545"), Decimal("1e-3"))
    assert r.valor["VDS"] < r.valor["VG"] - Decimal("1.5")


def test_mos_q_corte():
    r = d.calc_mos_q("12 V", "10k", "1k", "2.2k", "0.0005", "1.5 V")
    assert r.sello.ok
    assert r.valor["region"] == "corte"
    assert r.valor["ID"] == 0


def test_mos_ps_2ma():
    r = d.calc_mos_ps("2 mA", "0.5", "1.5 V", lam="0.02", rd="2.2k")
    assert r.sello.ok
    assert _cerca(r.valor["gm"], Decimal("0.0633"), Decimal("1e-3"))
    assert _cerca(r.valor["ro"], Decimal(25000), Decimal("1e-6"))
    assert r.valor["Av"] < 0


def test_jfet_autopolarizado():
    r = d.calc_jfet("10 mA", "4 V", "1k", "2.2k", "15 V")
    assert r.sello.ok
    assert r.valor["region"] == "saturación"
    assert _cerca(r.valor["ID"], Decimal("0.002147"), Decimal("1e-3"))
    assert _cerca(r.valor["VGS"], -r.valor["ID"] * Decimal(1000),
                  Decimal("1e-9"))


def test_jfet_con_rs_negativa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="positivos"):
        d.calc_jfet("10 mA", "4 V", "-1k", "2.2k", "15 V")


def test_jfet_en_triodo():
    """R_D grande: antes se devolvía la corriente de saturación, imposible con 15 V, sin comprobar."""
    r = d.calc_jfet("10 mA", "4 V", "100 ohm", "10k", "15 V")
    i, vds, vgs = (r.valor[k] for k in ("ID", "VDS", "VGS"))
    assert r.valor["region"] == "triodo" and r.sello.veredicto == "verificado"
    assert abs(vds - (15 - i * 10100)) < Decimal("1e-20") and 0 < vds < vgs + 4
    assert abs(i - Decimal("0.01") / 16 * vds * (2 * (vgs + 4) - vds)) < i * Decimal("1e-20")


def test_parasitas_ft_530mhz():
    r = d.calc_parasitas("40 mS", "10 pF", "2 pF", "100")
    assert r.sello.ok
    assert _cerca(r.valor["fT"], Decimal("530.5e6"), Decimal("1e-3"))
    assert r.valor["C_miller"] == Decimal("202e-12")


def test_termica_tj_75():
    r = d.calc_termica(p="5 W", rth="10", tjmax="150")
    assert r.sello.ok
    assert r.valor["Tj"] == Decimal(75)
    assert r.valor["Pmax"] == Decimal("12.5")


def test_termica_sin_nada_se_rechaza():
    with pytest.raises(EntradaInvalida, match="P \\(para Tj\\)"):
        d.calc_termica()


def test_termica_con_rth_nula_se_rechaza():
    with pytest.raises(EntradaInvalida, match="Rth > 0"):
        d.calc_termica(p="5 W", rth="0")


def test_toda_calculadora_nueva_tiene_ficha():
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    for cid in ("CI-CALC-semiconductor", "CI-CALC-pn", "CI-CALC-diodo",
                "CI-CALC-zener", "CI-CALC-rectificador", "CI-CALC-bjt-q",
                "CI-CALC-bjt-ps", "CI-CALC-mos-q", "CI-CALC-mos-ps",
                "CI-CALC-jfet", "CI-CALC-parasitas", "CI-CALC-termica"):
        assert cid in CALC, cid


def test_regulacion_del_zener_es_la_de_su_resistencia_dinamica():
    ideal = d.calc_zener("5.1 V", "12 V", "100", "1k").valor
    assert ideal["reg_linea"] == 0 and ideal["reg_carga"] == 0           # un zéner ideal regula perfecto
    r = d.calc_zener("5.1 V", "12 V", "100", "1k", rz="10")
    assert r.sello.ok and _cerca(r.valor["reg_linea"], Decimal(10) / 110, Decimal("1e-20"))
    assert _cerca(r.valor["reg_carga"], Decimal(-1000) / 110, Decimal("1e-20"))
    with pytest.raises(EntradaInvalida):
        d.calc_zener("5.1 V", "12 V", "100", "1k", rz="-1")
