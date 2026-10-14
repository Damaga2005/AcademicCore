# SPDX-License-Identifier: MIT
"""CI-8 ola 2 (§14.2.1 AC, §14.2.2 unidades, §14.3 diseño con serie E).

Resto de calculadoras de alterna y unidades con su segundo camino
ejecutado (MNA complejo, muestreo, vía compleja certificada, evaluación
en puntos, doble derivación, GUM, exhaustivo). La mitad son casos malos:
lo que entra mal se rechaza en castellano con la forma buena.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.circuits import (
    calc_ac, calc_dc, calc_unidades,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida


def _cerca(a: Decimal, b: Decimal, tol: Decimal = Decimal("1e-6")):
    if a == b == 0:
        return True
    return abs(a - b) <= max(abs(a), abs(b)) * tol


def test_z_serie_rl_a_1khz():
    r = calc_ac.calc_impedancia("R=1k;L=10m", "serie", "1 kHz")
    assert r.sello.ok
    assert _cerca(r.valor["Z_re"], Decimal(1000))
    assert _cerca(r.valor["Z_im"], Decimal("62.83185307179586"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["Z_mod"], Decimal("1001.9719765344916"),
                  Decimal("1e-9"))


def test_z_paralelo_rc_a_1khz():
    r = calc_ac.calc_impedancia("R=1k;C=100n", "paralelo", "1 kHz")
    assert r.sello.ok
    assert _cerca(r.valor["Z_mod"], Decimal("846.7330159648304"),
                  Decimal("1e-6"))


def test_z_con_elemento_que_no_es_rlc_se_rechaza():
    with pytest.raises(EntradaInvalida, match="R, L o C"):
        calc_ac.calc_impedancia("R=1k;V=5", "serie", "1 kHz")


def test_z_con_conexion_inventada_se_rechaza():
    with pytest.raises(EntradaInvalida, match="serie o paralelo"):
        calc_ac.calc_impedancia("R=1k", "mixta", "1 kHz")


def test_z_con_condensador_nulo_se_rechaza():
    with pytest.raises(EntradaInvalida, match="cortocircuito"):
        calc_ac.calc_impedancia("C=0", "serie", "1 kHz")


def test_fasores_suma_10_mas_5j():
    r = calc_ac.calc_fasores("suma", "10 V", "0", "5 V", "90")
    assert r.sello.ok
    assert _cerca(r.valor["mag"], Decimal("11.180339887498949"),
                  Decimal("1e-6"))
    assert _cerca(r.valor["fase_deg"], Decimal("26.56505117707799"),
                  Decimal("1e-3"))


def test_fasores_producto_multiplica_modulos_y_suma_fases():
    r = calc_ac.calc_fasores("producto", "10 V", "30", "2 V", "-15")
    assert r.sello.ok
    assert _cerca(r.valor["mag"], Decimal(20), Decimal("1e-9"))
    assert _cerca(r.valor["fase_deg"], Decimal(15), Decimal("1e-6"))


def test_fasores_cociente():
    r = calc_ac.calc_fasores("cociente", "10 V", "30", "2 V", "15")
    assert r.sello.ok
    assert _cerca(r.valor["mag"], Decimal(5), Decimal("1e-9"))
    assert _cerca(r.valor["fase_deg"], Decimal(15), Decimal("1e-6"))


def test_fasores_cociente_por_cero_se_rechaza():
    with pytest.raises(EntradaInvalida, match="nulo"):
        calc_ac.calc_fasores("cociente", "10 V", "0", "0 V", "0")


def test_fasores_con_op_inventada_se_rechaza():
    with pytest.raises(EntradaInvalida, match="suma"):
        calc_ac.calc_fasores("convolución", "10 V", "0", "5 V", "0")


def test_potencia_230_10_30():
    r = calc_ac.calc_potencia_ac("230 V", "10 A", "30")
    assert r.sello.ok
    assert _cerca(r.valor["P"], Decimal("1991.8584287042089"),
                  Decimal("1e-9"))
    assert _cerca(r.valor["Q"], Decimal(1150), Decimal("1e-9"))
    assert r.valor["S"] == Decimal(2300)
    assert _cerca(r.valor["fp"], Decimal("0.8660254037844386"),
                  Decimal("1e-9"))


def test_potencia_con_c_lleva_a_fp_objetivo():
    r = calc_ac.calc_potencia_ac("230 V", "10 A", "30", f="50 Hz",
                                 fp_obj="0.95")
    assert r.sello.ok
    assert r.valor["C"] > 0
    assert _cerca(r.valor["C"], Decimal("0.00002980366120278869"),
                  Decimal("1e-6"))


def test_potencia_corregir_sin_f_se_rechaza():
    with pytest.raises(EntradaInvalida, match="necesita f"):
        calc_ac.calc_potencia_ac("230 V", "10 A", "30", fp_obj="0.95")


def test_potencia_con_fp_objetivo_imposible_se_rechaza():
    with pytest.raises(EntradaInvalida, match="entre 0 y 1"):
        calc_ac.calc_potencia_ac("230 V", "10 A", "30", f="50 Hz",
                                 fp_obj="1.5")


def test_resonancia_serie_5033_hz():
    r = calc_ac.calc_resonancia("serie", "10", "10m", "100n")
    assert r.sello.ok
    assert _cerca(r.valor["f0"], Decimal("5032.921210448704"),
                  Decimal("1e-6"))
    assert _cerca(r.valor["Q"], Decimal("31.622776601683793"),
                  Decimal("1e-6"))
    assert _cerca(r.valor["BW"], r.valor["f0"] / r.valor["Q"],
                  Decimal("1e-9"))


def test_resonancia_paralelo_10k():
    r = calc_ac.calc_resonancia("paralelo", "10k", "10m", "100n")
    assert r.sello.ok
    assert _cerca(r.valor["Q"], Decimal("31.622776601683793"),
                  Decimal("1e-6"))


def test_resonancia_con_r_nula_se_rechaza():
    with pytest.raises(EntradaInvalida, match="positivos"):
        calc_ac.calc_resonancia("serie", "0", "10m", "100n")


def test_trifasica_estrella_400_v():
    r = calc_ac.calc_trifasica("estrella", "400 V", "10 A", "0.9")
    assert r.sello.ok
    assert _cerca(r.valor["Vfase"], Decimal("230.9401076758503"),
                  Decimal("1e-9"))
    assert r.valor["Ifase"] == Decimal(10)
    assert _cerca(r.valor["P"], Decimal("6235.382907247958"),
                  Decimal("1e-9"))


def test_trifasica_triangulo():
    r = calc_ac.calc_trifasica("triángulo", "400 V", "10 A", "0.9")
    assert r.sello.ok
    assert r.valor["Vfase"] == Decimal(400)
    assert _cerca(r.valor["P"], Decimal("6235.382907247958"),
                  Decimal("1e-9"))


def test_trifasica_con_fp_nulo_se_rechaza():
    with pytest.raises(EntradaInvalida, match="fp"):
        calc_ac.calc_trifasica("estrella", "400 V", "10 A", "0")


def test_trafo_2_a_1():
    r = calc_ac.calc_transformador("2", "230 V", "100")
    assert r.sello.ok
    assert r.valor["V2"] == Decimal(115)
    assert r.valor["Zvista"] == Decimal(400)


def test_trafo_con_n_nula_se_rechaza():
    with pytest.raises(EntradaInvalida, match="positivos"):
        calc_ac.calc_transformador("0", "230 V", "100")


def test_colores_4_bandas_a_valor():
    r = calc_ac.calc_colores(bandas="marrón,negro,rojo,oro")
    assert r.sello.ok
    assert r.valor["valor_ohm"] == Decimal(1000)
    assert r.valor["tolerancia"] == "5 %"


def test_colores_6_bandas_con_tempco():
    r = calc_ac.calc_colores(
        bandas="marrón,negro,negro,rojo,marrón,marrón", cifras="5")
    assert r.sello.ok
    assert r.valor["valor_ohm"] == Decimal(10000)
    assert r.valor["tolerancia"] == "1 %"
    assert r.valor["tempco"] == "100 ppm/K"


def test_colores_valor_a_bandas():
    r = calc_ac.calc_colores(valor="4k7")
    assert r.sello.ok
    assert r.valor["bandas"][:3] == ["amarillo", "violeta", "rojo"]
    assert r.valor["error_rel"] == 0


def test_colores_con_color_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida, match="dígito"):
        calc_ac.calc_colores(bandas="rosa,negro,rojo,oro")


def test_colores_con_bandas_y_valor_se_rechaza():
    with pytest.raises(EntradaInvalida, match="no las dos"):
        calc_ac.calc_colores(bandas="marrón,negro,rojo,oro", valor="1k")


def test_placas_100_cm2_a_1_mm():
    r = calc_ac.calc_lc_geo("placas", A="1e-4", d="1e-3")
    assert r.sello.ok
    assert _cerca(r.valor["C"], Decimal("8.8541878128e-13"),
                  Decimal("1e-9"))


def test_solenoide_100_espiras():
    r = calc_ac.calc_lc_geo("solenoide", A="1e-4", l="0.1", N="100")
    assert r.sello.ok
    assert _cerca(r.valor["L"], Decimal("0.0000125663706143592"),
                  Decimal("1e-9"))


def test_mutua_k_09():
    r = calc_ac.calc_lc_geo("mutua", k="0.9", L1="10m", L2="40m")
    assert r.sello.ok
    assert r.valor["M"] == Decimal("0.018")


def test_mutua_con_k_mayor_que_1_se_rechaza():
    with pytest.raises(EntradaInvalida, match="0 ≤ k ≤ 1"):
        calc_ac.calc_lc_geo("mutua", k="1.5", L1="10m", L2="40m")


def test_thevenin_norton_conversion_y_carga():
    r = calc_ac.calc_thevenin_norton(vth="12 V", rth="1k", rl="1k")
    assert r.sello.ok
    assert r.valor["In"] == pytest.approx(Decimal("0.012"))
    assert r.valor["V"] == 6


def test_thevenin_norton_desde_norton():
    r = calc_ac.calc_thevenin_norton(in_="0.012 A", rn="1k")
    assert r.sello.ok
    assert r.valor["Vth"] == 12


def test_thevenin_norton_con_las_dos_formas_se_rechaza():
    with pytest.raises(EntradaInvalida, match="una de las dos"):
        calc_ac.calc_thevenin_norton(vth="12 V", rth="1k", in_="1 A",
                                     rn="1k")


def test_neper_1_np_son_8686_db():
    r = calc_unidades.calc_neper("1")
    assert r.sello.ok
    assert _cerca(r.valor["valor"], Decimal("8.6858896380650365"),
                  Decimal("1e-9"))


def test_neper_vuelta_a_np():
    r = calc_unidades.calc_neper("8.6858896380650365", direccion="a_np")
    assert r.sello.ok
    assert _cerca(r.valor["valor"], Decimal(1), Decimal("1e-9"))


def test_neper_negativo_se_rechaza():
    with pytest.raises(EntradaInvalida, match="≥ 0"):
        calc_unidades.calc_neper("-3")


def test_prefijos_4700_ohm():
    r = calc_unidades.calc_prefijos("4700", "ohm")
    assert r.sello.ok
    assert r.valor["texto"] == "4.7 kohm"


def test_prefijos_10_microfaradios():
    r = calc_unidades.calc_prefijos("10u", "F")
    assert r.sello.ok
    assert r.valor["texto"] == "10 uF"


def test_prefijos_sin_dimension_se_rechaza():
    with pytest.raises(EntradaInvalida, match="prefijo"):
        calc_unidades.calc_prefijos("5", "1")


def test_dimensional_ohm_coherente():
    r = calc_unidades.calc_dimensional("V = I*R", "V=12 V;I=3 A;R=4 ohm")
    assert r.sello.ok
    assert r.valor["dimension"] == "voltage"


def test_dimensional_suma_incoherente_se_rechaza_con_motivo():
    with pytest.raises(EntradaInvalida, match="incoherente"):
        calc_unidades.calc_dimensional("V = I+R", "V=12 V;I=3 A;R=4 ohm")


def test_dimensional_sin_valores_avisa_cuales_faltan():
    with pytest.raises(EntradaInvalida, match="R"):
        calc_unidades.calc_dimensional("V = I*R", "V=12 V;I=3 A")


def test_cifras_12345_a_4():
    r = calc_unidades.calc_cifras("12.345", "V", "4")
    assert r.sello.ok
    assert r.valor["redondeo"] == Decimal("12.35")


def test_cifras_con_cero_se_rechaza():
    with pytest.raises(EntradaInvalida, match="entero"):
        calc_unidades.calc_cifras("12.345", "V", "0")


def test_tolerancias_serie_1k5_2k1():
    r = calc_unidades.calc_tolerancias("serie", "1k", "5", "2k", "1")
    assert r.sello.ok
    assert r.valor["nominal"] == Decimal(3000)
    assert r.valor["min"] == Decimal("2930.00")
    assert r.valor["max"] == Decimal("3070.00")
    assert _cerca(r.valor["u_std"], Decimal("31.091263510296052"),
                  Decimal("1e-6"))


def test_tolerancias_paralelo():
    r = calc_unidades.calc_tolerancias("paralelo", "1k", "5", "1k", "5")
    assert r.sello.ok
    assert r.valor["nominal"] == Decimal(500)
    assert r.valor["min"] == Decimal("475.00")
    assert r.valor["max"] == Decimal("525.00")


def test_tolerancias_con_modo_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida, match="serie o paralelo"):
        calc_unidades.calc_tolerancias("cascada", "1k", "5")


def test_divisor_diseno_12_a_5():
    r = calc_dc.calc_divisor_diseno("12 V", "5 V")
    assert r.sello.ok
    cands = r.valor["candidatos"]
    assert len(cands) == 5
    errs = [c["error_rel"] for c in cands]
    assert errs == sorted(errs)
    assert errs[0] < Decimal("0.02")
    assert cands[0]["R1"] == Decimal(47) and cands[0]["R2"] == Decimal(33)


def test_divisor_diseno_con_vout_mayor_se_rechaza():
    with pytest.raises(EntradaInvalida, match="Vout < Vin"):
        calc_dc.calc_divisor_diseno("5 V", "12 V")


def test_toda_calculadora_nueva_tiene_ficha():
    from academic_core.domain.engineering.circuits.calculadoras import CALC
    for cid in ("CI-CALC-impedancia", "CI-CALC-fasores",
                "CI-CALC-potencia-ac", "CI-CALC-resonancia",
                "CI-CALC-trifasica", "CI-CALC-trafo", "CI-CALC-colores",
                "CI-CALC-lc-geo", "CI-CALC-th-norton", "CI-CALC-neper",
                "CI-CALC-prefijos", "CI-CALC-dimensional", "CI-CALC-cifras",
                "CI-CALC-tolerancias", "CI-CALC-divisor-diseno"):
        assert cid in CALC, cid
