# SPDX-License-Identifier: MIT
"""CI-8 ola 1 (§14.2.1 DC/tiempo, §14.2.2 dB, §14.2.4 op-amp ideal).

Cada calculadora se comprueba por su valor exacto, su sello (el segundo
camino corre de verdad) y su traza con motivo. La otra mitad son casos
malos: lo que entra mal se rechaza en castellano con la forma buena,
nunca en silencio. Los 5 bugs que la propia red cazó al hacer la ola
(Fraction a Quantity, ref RL, orden Δ→Y, mayúscula de elemento, refs del
sumador/restador) tienen su prueba para no volver.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuits import (
    calc_dc, calc_opamp, calc_tiempo,
)
from academic_core.domain.circuits.circuits.calculadoras import CALC, busca
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def _cerca(a, b, tol=Decimal("1e-9")):
    """Igualdad exacta (Fraction) o relativa (Decimal)."""
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        if a == b == 0:
            return True
        return abs(a - b) <= max(abs(a), abs(b)) * Fraction(1, 10 ** 9)
    da, db = Decimal(a.numerator) / Decimal(a.denominator) \
        if isinstance(a, Fraction) else a, \
        Decimal(b.numerator) / Decimal(b.denominator) \
        if isinstance(b, Fraction) else b
    if da == db == 0:
        return True
    return abs(da - db) <= max(abs(da), abs(db)) * tol


def test_ohm_dos_de_cuatro_da_las_otras_dos():
    r = calc_dc.calc_ohm_potencia({"V": "12 V", "R": "4k7"})
    assert r.sello.ok
    assert _cerca(r.valor["I"], Fraction(120, 47000))
    assert _cerca(r.valor["P"], r.valor["V"] * r.valor["I"])
    assert r.traza.explica_el_metodo


def test_ohm_con_r_cero_se_rechaza_con_motivo():
    with pytest.raises(EntradaInvalida, match="infinita"):
        calc_dc.calc_ohm_potencia({"V": "12 V", "R": "0 ohm"})


def test_ohm_con_una_sola_no_basta():
    with pytest.raises(EntradaInvalida, match="2 de"):
        calc_dc.calc_ohm_potencia({"V": "12 V"})


def test_serie_e_redondea_a_valor_de_norma():
    r = calc_dc.calc_serie_e("4k7")
    assert r.sello.ok
    assert r.valor["nominal"] == Decimal(4700)
    assert r.valor["error_rel"] == 0


def test_serie_e_por_exceso_y_defecto_son_de_norma():
    r = calc_dc.calc_serie_e("5k", serie="E24")
    assert r.sello.ok
    assert r.valor["nominal"] == Decimal(5100)


def test_serie_e_desconocida_se_rechaza():
    with pytest.raises(EntradaInvalida, match="E6, E12, E24, E48, E96, E192"):
        calc_dc.calc_serie_e("4k7", serie="E99")


def test_serie_n_resistencias_suma():
    r = calc_dc.calc_serie_paralelo("10,20,30", "serie")
    assert r.sello.ok
    assert r.valor["Req"] == Fraction(60)


def test_paralelo_n_resistencias_suma_inversos():
    r = calc_dc.calc_serie_paralelo("10,20,30", "paralelo")
    assert r.sello.ok
    assert r.valor["Req"] == Fraction(1, 1) / (
        Fraction(1, 10) + Fraction(1, 20) + Fraction(1, 30))


def test_condensadores_en_serie_dual_de_resistencias():
    r = calc_dc.calc_serie_paralelo("10,20,30", "serie", elemento="C")
    assert r.sello.ok
    assert r.valor["Req"] == Fraction(1, 1) / (
        Fraction(1, 10) + Fraction(1, 20) + Fraction(1, 30))


def test_elemento_que_no_es_r_c_l_se_rechaza():
    with pytest.raises(EntradaInvalida, match="R, C o L"):
        calc_dc.calc_serie_paralelo("10,20", "serie", elemento="Z")


def test_divisor_en_vacio_da_la_mitad():
    r = calc_dc.calc_divisor("12 V", "1k", "1k")
    assert r.sello.ok
    assert r.valor["Vout"] == Fraction(6)


def test_divisor_con_carga_cae_y_avisa_del_error():
    r = calc_dc.calc_divisor("12 V", "1k", "1k", "1k")
    assert r.sello.ok
    assert r.valor["Vout"] == Fraction(4)
    assert r.valor["error"] == Fraction(1, 3)
    # RL mínima para error < 1 %: 99·Rth con Rth = 500
    assert r.valor["RL_min_1"] == Fraction(99 * 500)


def test_delta_a_y_con_valores_de_libro():
    # Δ(10, 20, 30): Ra = 10·30/60 = 5, Rb = 10·20/60 = 10/3, Rc = 10
    r = calc_dc.calc_delta_y("10,20,30", "delta")
    assert r.sello.ok
    assert r.valor["eq"] == (Fraction(5), Fraction(10, 3), Fraction(10))


def test_y_a_delta_simetrica_da_el_triple():
    r = calc_dc.calc_delta_y("100,100,100", "y")
    assert r.sello.ok
    assert r.valor["eq"] == (Fraction(300), Fraction(300), Fraction(300))


def test_sentido_que_no_es_delta_ni_y_se_rechaza():
    with pytest.raises(EntradaInvalida, match="delta o y"):
        calc_dc.calc_delta_y("10,20,30", "estrella")


def test_puente_equilibrado_da_diagonal_nula():
    r = calc_dc.calc_wheatstone("1k", "2k", "1k", "2k", "10 V")
    assert r.sello.ok
    assert r.valor["equilibrio"] is True
    assert r.valor["Vdiag"] == 0


def test_puente_desequilibrado_mide_la_diagonal():
    r = calc_dc.calc_wheatstone("1k", "1k", "1k", "2k", "12 V")
    assert r.sello.ok
    assert r.valor["equilibrio"] is False
    assert r.valor["Vdiag"] == Fraction(6) - Fraction(8)


def test_thevenin_en_carga_adaptada_da_pmax():
    r = calc_dc.calc_thevenin_carga("12 V", "1k", "1k")
    assert r.sello.ok
    assert r.valor["V"] == Fraction(6)
    assert r.valor["I"] == Fraction(6, 1000)
    assert r.valor["P"] == r.valor["Pmax"] == Fraction(36, 1000)
    assert r.valor["rendimiento"] == Fraction(1, 2)


def test_millman_de_dos_ramas():
    # (12/4 + 6/6)/(1/4 + 1/6) = 4/(5/12) = 48/5
    r = calc_dc.calc_millman("V=12,R=4;V=6,R=6")
    assert r.sello.ok
    assert r.valor["Vm"] == Fraction(48, 5)


def test_millman_sin_conductancia_no_da_tension():
    with pytest.raises(EntradaInvalida, match="conductancia"):
        calc_dc.calc_millman("I=0.5")


def test_millman_con_rama_mal_escrita_ensena_el_formato():
    with pytest.raises(EntradaInvalida, match="V\\+R"):
        calc_dc.calc_millman("V=12")


def test_rc_tau_ms_con_r_en_k_y_c_en_u():
    r = calc_tiempo.calc_rc_tau(r="1k", c="1u")
    assert r.sello.ok
    assert r.valor["tau"] == Fraction(1, 1000)
    assert _cerca(r.valor["tr_10_90"], Decimal("0.0022"))
    assert _cerca(r.valor["ts_1"], Decimal("0.0046"))


def test_rl_tau_con_l_entre_r():
    r = calc_tiempo.calc_rc_tau(r="10", l="10m")
    assert r.sello.ok
    assert r.valor["tau"] == Fraction(1, 1000)


def test_rc_con_c_y_l_a_la_vez_se_rechaza():
    with pytest.raises(EntradaInvalida, match="no con los dos"):
        calc_tiempo.calc_rc_tau(r="1k", c="1u", l="1m")


def test_rlc_subamortiguado_con_sobreoscilacion():
    r = calc_tiempo.calc_rlc_2orden("10", "10m", "100u")
    assert r.sello.ok
    assert r.valor["tipo"] == "subamortiguado"
    assert r.valor["zeta"] < 1
    assert r.valor["Mp"] > 0


def test_rlc_sobreamortiguado_sin_sobreoscilacion():
    r = calc_tiempo.calc_rlc_2orden("1k", "10m", "100u")
    assert r.sello.ok
    assert r.valor["tipo"] == "sobreamortiguado"
    assert "Mp" not in r.valor


def test_eficaz_de_senoide_10_v_pico():
    r = calc_tiempo.calc_valor_eficaz("seno", "10 V")
    assert r.sello.ok
    assert _cerca(r.valor["Vrms"], Decimal(10) / Decimal(2).sqrt(),
                  Decimal("1e-6"))


def test_eficaz_de_cuadrada_es_el_pico():
    r = calc_tiempo.calc_valor_eficaz("cuadrada", "5 V")
    assert r.sello.ok
    assert _cerca(r.valor["Vrms"], Decimal(5))


def test_eficaz_con_forma_desconocida_ensena_las_formas():
    with pytest.raises(EntradaInvalida, match="seno"):
        calc_tiempo.calc_valor_eficaz("diente-de-sierra-cubica", "5 V")


def test_db_amplitud_20_da_26_db():
    r = calc_tiempo.calc_db("amplitud", "20")
    assert r.sello.ok
    assert _cerca(r.valor["dB"], Decimal("26.020599913279624"),
                  Decimal("1e-6"))


def test_db_potencia_100_da_20_db():
    r = calc_tiempo.calc_db("potencia", "100")
    assert r.sello.ok
    assert _cerca(r.valor["dB"], Decimal(20), Decimal("1e-9"))


def test_dbm_de_1_mw_da_cero():
    r = calc_tiempo.calc_db("dbm", "1 mW")
    assert r.sello.ok
    assert abs(r.valor["dB"]) < Decimal("1e-9")


def test_db_suma_niveles_suma_potencias_no_db():
    # 0 dBm (1 mW) + 0 dBm = 3.01 dBm, no 0 dB
    r = calc_tiempo.calc_db("suma", "1mW+1mW")
    assert r.sello.ok
    assert _cerca(r.valor["dBm"], Decimal("3.010299956639812"),
                  Decimal("1e-6"))


def test_db_con_razon_negativa_se_rechaza():
    with pytest.raises(EntradaInvalida, match="positiva"):
        calc_tiempo.calc_db("amplitud", "-3")


def test_eficaz_pwm_usa_el_ciclo_de_trabajo():
    r = calc_tiempo.calc_valor_eficaz("pwm", "10 V", duty="0.25")
    assert r.sello.ok
    assert _cerca(r.valor["Vrms"], Decimal(5))
    assert _cerca(r.valor["Vmed"], Decimal("2.5"))


def test_opamp_inversor_ganancia_menos_diez():
    r = calc_opamp.calc_opamp("inversor", {"Rin": "10k", "Rf": "100k"},
                              {"Vin": "1 V"})
    assert r.sello.ok
    assert r.valor["Av"] == Fraction(-10)
    assert r.valor["Vout"] == Fraction(-10)


def test_opamp_no_inversor_ganancia_once():
    r = calc_opamp.calc_opamp("no-inversor", {"Rg": "10k", "Rf": "100k"},
                              {"Vin": "1 V"})
    assert r.sello.ok
    assert r.valor["Av"] == Fraction(11)
    assert r.valor["Vout"] == Fraction(11)


def test_opamp_seguidor_repite_la_entrada():
    r = calc_opamp.calc_opamp("seguidor", {}, {"Vin": "2 V"})
    assert r.sello.ok
    assert r.valor["Vout"] == Fraction(2)


def test_opamp_sumador_suma_ponderada():
    r = calc_opamp.calc_opamp("sumador", {"Rf": "10k", "R1": "10k",
                                          "R2": "20k"},
                              {"V1": "1 V", "V2": "2 V"})
    assert r.sello.ok
    assert r.valor["Vout"] == Fraction(-2)


def test_opamp_restador_resta_con_pesos():
    r = calc_opamp.calc_opamp(
        "restador", {"R1": "10k", "Rf": "10k", "R2": "10k", "R3": "10k"},
        {"V1": "1 V", "V2": "3 V"})
    assert r.sello.ok
    assert r.valor["Vout"] == Fraction(2)


def test_opamp_sin_rf_se_rechaza_con_lista():
    with pytest.raises(EntradaInvalida, match="Rin y Rf"):
        calc_opamp.calc_opamp("inversor", {"Rin": "10k"}, {"Vin": "1 V"})


def test_opamp_con_montaje_inventado_ensena_los_cinco():
    with pytest.raises(EntradaInvalida, match="seguidor"):
        calc_opamp.calc_opamp("diferencial-loco", {}, {"Vin": "1 V"})


def test_buscador_encuentra_por_magnitud_y_asignatura():
    assert any(c.id == "CI-CALC-divisor" for c in busca("divisor"))
    assert busca("CCE") != []
    assert any(c.id == "CI-CALC-db" for c in busca("dB"))


def test_toda_calculadora_tiene_ficha_completa():
    for c in CALC.values():
        assert c.id.startswith("CI-CALC-")
        assert c.titulo and c.validez and c.metodo_alt and c.asignatura


def test_todo_resultado_lleva_traza_sello_y_digest():
    resultados = [
        calc_dc.calc_ohm_potencia({"V": "12 V", "R": "4k7"}),
        calc_dc.calc_divisor("12 V", "1k", "1k"),
        calc_dc.calc_millman("V=12,R=4;V=6,R=6"),
        calc_tiempo.calc_db("potencia", "10"),
        calc_opamp.calc_opamp("seguidor", {}, {"Vin": "1 V"}),
    ]
    for r in resultados:
        assert len(r.traza) >= 1 and r.traza.explica_el_metodo
        assert r.sello.metodo and r.sello.ok
        assert r.digest


def test_determinismo_misma_entrada_mismo_digest():
    a = calc_dc.calc_divisor("12 V", "1k", "1k", "1k")
    b = calc_dc.calc_divisor("12 V", "1k", "1k", "1k")
    assert a.digest == b.digest


def test_float_en_texto_se_rechaza_en_la_puerta():
    with pytest.raises(EntradaInvalida, match="float"):
        calc_dc.calc_ohm_potencia({"V": 12.0, "R": "4k7"})
