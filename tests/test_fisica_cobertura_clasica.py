# SPDX-License-Identifier: MIT
"""Cierre de la oleada 2 (cobertura clasica): equilibrio general, tensor,
hidrostatica plana, Darcy, Poisson, destruccion de exergia, ciclos
avanzados, NTU, dispersion en viga, acustica, instrumentos,
superconductor, mareas y cambio de fase.

Valores esperados recomputados desde las formulas declaradas (regresiones
de comportamiento, no validacion oficial).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_equilibrio_general_2d():
    r = _calc("equilibrio_general_2d")
    assert r.ok
    assert r.valores["magnitud_1_N"] == pytest.approx(500.0 / 1.2)
    assert r.valores["magnitud_2_N"] == pytest.approx(500.0 / 1.2)
    with pytest.raises(Exception):
        _calc("equilibrio_general_2d", {
            "fuerzas_conocidas_N": [[0.0, -500.0]],
            "direcciones": [[1.0, 0.0], [2.0, 0.0]]})


def test_tensor_inercia_rotacion_3d():
    r = _calc("tensor_inercia_rotacion_3d")
    assert r.ok
    assert r.valores["Ixx_kg_m2"] == pytest.approx(10.0 * (1.0 + 0.25) / 12.0)
    assert r.valores["Izz_kg_m2"] == pytest.approx(10.0 * (4.0 + 1.0) / 12.0)
    assert r.valores["Lx"] == pytest.approx(r.valores["Ixx_kg_m2"] * 1.0)
    assert r.valores["energia_rotacional_J"] == pytest.approx(
        0.5 * (r.valores["Ixx_kg_m2"] + 4.0 * r.valores["Iyy_kg_m2"] + 9.0 * r.valores["Izz_kg_m2"]))


def test_fuerza_hidrostatica_plana():
    r = _calc("fuerza_hidrostatica_plana")
    assert r.ok
    assert r.valores["fuerza_N"] == pytest.approx(1000.0 * 9.81 * 2.0 * 6.0)
    yc = 2.0 / math.sin(math.radians(60.0))
    yp_esp = yc + (2.0 * 27.0 / 12.0) / (yc * 6.0)
    assert r.valores["centro_presion_desde_superficie_m"] == pytest.approx(yp_esp)


def test_perdida_carga_darcy_laminar_y_turbulento():
    r = _calc("perdida_carga_darcy")
    assert r.ok
    assert r.valores["numero_reynolds"] == pytest.approx(1000.0)
    assert r.valores["factor_friccion"] == pytest.approx(0.064)
    assert r.valores["caida_presion_Pa"] == pytest.approx(
        32.0 * 0.001 * 50.0 * 0.01 / 0.01)
    rt = _calc("perdida_carga_darcy", {
        "modo": "turbulento", "diametro_m": 0.1, "longitud_m": 50.0,
        "velocidad_m_s": 2.0, "densidad_kg_m3": 1000.0,
        "viscosidad_dinamica_pa_s": 0.001, "g_m_s2": 9.81, "factor_friccion": 0.02})
    assert rt.ok
    assert rt.valores["perdida_carga_m"] == pytest.approx(0.02 * 500.0 * 4.0 / (2 * 9.81))


def test_elasticidad_poisson_corte():
    r = _calc("elasticidad_poisson_corte")
    assert r.ok
    assert r.valores["modulo_corte_G_Pa"] == pytest.approx(200e9 / (2 * 1.3))
    assert r.valores["modulo_bulk_K_Pa"] == pytest.approx(200e9 / (3 * 0.4))
    assert r.valores["deformacion_lateral"] == pytest.approx(-0.3 * 5e-4)
    with pytest.raises(Exception):
        _calc("elasticidad_poisson_corte", {
            "E_Pa": 200e9, "coeficiente_poisson": 0.5,
            "tension_axial_Pa": 1e8, "tension_cortante_Pa": 0.0})


def test_destruccion_exergia_gouy_stodola():
    r = _calc("destruccion_exergia_proceso")
    assert r.ok
    assert r.valores["destruccion_exergia_J"] == pytest.approx(600.0)
    assert r.valores["destruccion_por_balance_J"] == pytest.approx(600.0)


def test_ciclos_diesel_brayton_stirling():
    r = _calc("ciclos_termicos_avanzados")
    assert r.ok
    gamma, r_comp, alfa = 1.4, 18.0, 2.0
    eta_esp = 1.0 - r_comp ** (1 - gamma) * ((alfa ** gamma - 1) / (gamma * (alfa - 1)))
    assert r.valores["rendimiento"] == pytest.approx(eta_esp)
    rb = _calc("ciclos_termicos_avanzados", {
        "modo": "brayton", "T1_K": 300.0, "relacion_presiones": 8.0,
        "T3_K": 1400.0, "gamma": 1.4, "cp_J_kgK": 1005.0})
    assert rb.ok
    assert rb.valores["rendimiento"] == pytest.approx(1.0 - 8.0 ** (-0.4 / 1.4))
    rs = _calc("ciclos_termicos_avanzados", {
        "modo": "stirling", "T_caliente_K": 650.0, "T_fria_K": 300.0,
        "Q_caliente_J": 10000.0, "gamma": 1.4})
    assert rs.valores["rendimiento"] == pytest.approx(1 - 300 / 650)
    assert rs.valores["trabajo_neto_J_kg"] == pytest.approx(10000 * (1 - 300 / 650))


def test_intercambiador_ntu_contracorriente():
    r = _calc("intercambiador_calor_ntu")
    assert r.ok
    ch, cc = 4180.0, 6270.0
    cr = ch / cc
    ntu = 5000.0 / ch
    exp_term = math.exp(-ntu * (1 - cr))
    eps = (1 - exp_term) / (1 - cr * exp_term)
    assert r.valores["efectividad"] == pytest.approx(eps)
    assert r.valores["Q_W"] == pytest.approx(eps * ch * 50.0)


def test_ondas_dispersion_viga():
    r = _calc("ondas_dispersion_viga")
    assert r.ok
    omega = math.sqrt(200e9 * 1e-6 / 7.85) * 100.0
    assert r.valores["omega_rad_s"] == pytest.approx(omega)
    assert r.valores["velocidad_grupo_m_s"] == pytest.approx(2 * omega / 10.0)


def test_acustica_potencia_directividad():
    r = _calc("acustica_potencia_directividad")
    assert r.ok
    inten = 0.063 ** 2 / (1.2 * 343.0)
    assert r.valores["intensidad_W_m2"] == pytest.approx(inten)
    assert r.valores["potencia_fuente_W"] == pytest.approx(inten * 4 * math.pi / 2.0)
    assert r.valores["nivel_presion_dB"] == pytest.approx(20 * math.log10(0.063 / 20e-6), rel=1e-9)


def test_instrumentos_opticos_aumentos():
    r = _calc("instrumentos_opticos_aumentos")
    assert r.ok and r.valores["aumento"] == pytest.approx(-20.0)
    rl = _calc("instrumentos_opticos_aumentos", {
        "modo": "lupa", "focal_m": 0.05, "distancia_observacion_m": 0.25})
    assert rl.valores["aumento"] == pytest.approx(6.0)
    rm = _calc("instrumentos_opticos_aumentos", {
        "modo": "microscopio", "focal_objetivo_m": 0.01, "focal_ocular_m": 0.05,
        "distancia_tubo_m": 0.16, "distancia_observacion_m": 0.25})
    assert rm.valores["aumento"] == pytest.approx(-96.0)


def test_superconductor_criticos():
    r = _calc("superconductor_criticos")
    assert r.ok
    assert r.valores["Bc_T"] == pytest.approx(0.1 * (1 - (4 / 9) ** 2))
    assert r.valores["lambda_L_T_nm"] == pytest.approx(40.0 / math.sqrt(1 - (4 / 9) ** 4))
    assert "superconductor" in r.valores["estado"]
    with pytest.raises(Exception):
        _calc("superconductor_criticos", {
            "Tc_K": 9.0, "T_K": 9.5, "Bc0_T": 0.1, "lambda0_nm": 40.0, "B_aplicado_T": 0.01})


def test_mareas_y_cambio_de_fase():
    r = _calc("mareas_potencial_efectivo")
    g = _cte("G")
    assert r.valores["aceleracion_marea_axial_m_s2"] == pytest.approx(
        2 * g * 7.35e22 * 6371000.0 / 3.84e8 ** 3)
    rf = _calc("cambio_fase_energia")
    assert rf.ok
    assert rf.valores["Q_total_J"] == pytest.approx(
        4186.0 * 80.0 + 2257000.0 + 1996.0 * 20.0)


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula el tensor de inercia de una caja y su energia de rotacion en 3D.",
     "tensor_inercia_rotacion_3d"),
    ("Perdida de carga por Darcy Weisbach en una tuberia en regimen laminar.",
     "perdida_carga_darcy"),
    ("Intercambiador de calor en contracorriente por el metodo NTU: efectividad y Q.",
     "intercambiador_calor_ntu"),
    ("Dispersion en una viga Euler-Bernoulli: velocidad de fase y de grupo.",
     "ondas_dispersion_viga"),
])
def test_enunciado_recomienda_cierre_clasico(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado

def test_saturacion_puntos_y_contraste_cengel():
    # Esperados de la tabla estandar de saturacion (Cengel A-4, via el CSV
    # de contraste de la procedencia): a 100 C, P=0.101325 MPa,
    # hf=419.17, hg=2676.1 kJ/kg, sg=7.3554 kJ/kgK. Tolerancias: la
    # concordancia IF97-Cengel medida en la generacion (P 0.26 % max,
    # hg 0.17 % max en la rejilla), redondeadas al alza.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "propiedades_saturacion_agua", "entrada": entrada})
    r100 = _c({"T_C": 100.0})
    assert r100.ok and r100.sello.verdict == "solo_numerico"
    assert r100.valores["interpolado"] == 0.0
    assert r100.valores["presion_MPa"] == pytest.approx(0.101325, abs=2e-4)
    assert r100.valores["entalpia_liquida_kJ_kg"] == pytest.approx(419.17, abs=0.5)
    assert r100.valores["entalpia_vapor_kJ_kg"] == pytest.approx(2676.1, abs=1.0)
    assert r100.valores["entropia_vapor_kJ_kgK"] == pytest.approx(7.3554, abs=0.01)
    r25 = _c({"T_C": 25.0})
    assert r25.ok
    assert r25.valores["presion_MPa"] == pytest.approx(0.00317, abs=2e-5)
    assert r25.valores["entalpia_liquida_kJ_kg"] == pytest.approx(104.89, abs=0.5)


def test_saturacion_interpolacion_y_fuera_de_rango():
    from academic_core.domain.circuits.physics import datos_vapor as dv
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "propiedades_saturacion_agua", "entrada": entrada})
    r = _c({"T_C": 27.5})
    assert r.ok
    assert r.valores["interpolado"] == 1.0
    esperado = dv.propiedades_saturacion(27.5)
    assert r.valores["entalpia_vapor_kJ_kg"] == pytest.approx(esperado["hg_kJ_kg"], rel=1e-12)
    assert dv.propiedades_saturacion(25.0)["hg_kJ_kg"] < r.valores["entalpia_vapor_kJ_kg"] < dv.propiedades_saturacion(30.0)["hg_kJ_kg"]
    with pytest.raises(Exception):
        _c({"T_C": 400.0})
    with pytest.raises(Exception):
        _c({"T_C": -1.0})


def test_rankine_saturado_desde_la_tabla():
    # Ciclo Rankine saturado 200 C / 25 C transcrito: estados desde la
    # tabla (hg y sg a 200 C; hf, sfg y vf a 25 C) y trabajo de bomba
    # vf*(P200-P25) como modelo declarado del enunciado. El motor de
    # ciclos resuelve el rendimiento; esperado a mano: 0.3269.
    from academic_core.domain.circuits.physics import datos_vapor as dv
    from academic_core.domain.circuits.physics.calculadoras import calcular
    cald = dv.propiedades_saturacion(200.0)
    cond = dv.propiedades_saturacion(25.0)
    x2 = (cald["sg_kJ_kgK"] - cond["sf_kJ_kgK"]) / cond["sfg_kJ_kgK"]
    h2 = cond["hf_kJ_kg"] + x2 * cond["hfg_kJ_kg"]
    w_bomba = cond["vf_m3_kg"] * (cald["P_MPa"] - cond["P_MPa"]) * 1000.0
    h4 = cond["hf_kJ_kg"] + w_bomba
    eta_esperado = (cald["hg_kJ_kg"] - h2 - w_bomba) / (cald["hg_kJ_kg"] - h4)
    r = calcular({"operacion": "ciclos_termicos_avanzados", "entrada": {
        "modo": "rankine", "gamma": 1.3,
        "h1_turbina_entrada_J_kg": cald["hg_kJ_kg"] * 1000.0,
        "h2_turbina_salida_J_kg": h2 * 1000.0,
        "h3_bomba_entrada_J_kg": cond["hf_kJ_kg"] * 1000.0,
        "h4_bomba_salida_J_kg": h4 * 1000.0}})
    assert r.ok
    assert r.valores["rendimiento"] == pytest.approx(eta_esperado, rel=1e-12)
    assert r.valores["rendimiento"] == pytest.approx(0.3269, abs=0.001)


def test_dataset_vapor_integridad():
    from academic_core.domain.circuits.physics import datos_vapor as dv
    assert len(dv.SATURACION) == 21
    assert "IAPWS-IF97" in dv.PROCEDENCIA_TABLA["fuente"]
    temps = sorted(dv.SATURACION)
    for t0, t1 in zip(temps, temps[1:]):
        assert dv.SATURACION[t1][0] > dv.SATURACION[t0][0]
    for fila in dv.SATURACION.values():
        assert fila[4] > 0.0  # hfg > 0 en toda la rejilla (sin punto critico)


def test_sobrecalentado_puntos_contraste():
    # Esperados de la tabla estandar de sobrecalentado (Cengel A-6, via el
    # CSV de contraste de la procedencia) en puntos limpios de rejilla:
    # 10 MPa/500 C: v=0.03279, h=3373.7, s=6.5966; 1 MPa/300 C:
    # h=3051.2, s=7.1229. Tolerancias de concordancia IF97-Cengel.
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": entrada})
    r = _c({"presion_MPa": 10.0, "T_C": 500.0})
    assert r.ok
    assert r.valores["interpolado"] == 0.0
    assert r.valores["volumen_m3_kg"] == pytest.approx(0.03279, rel=0.002)
    assert r.valores["entalpia_kJ_kg"] == pytest.approx(3373.7, abs=3.0)
    assert r.valores["entropia_kJ_kgK"] == pytest.approx(6.5966, abs=0.01)
    assert r.valores["sobrecalentamiento_K"] > 0.0
    r2 = _c({"presion_MPa": 1.0, "T_C": 300.0})
    assert r2.ok
    assert r2.valores["entalpia_kJ_kg"] == pytest.approx(3051.2, abs=1.0)
    assert r2.valores["entropia_kJ_kgK"] == pytest.approx(7.1229, abs=0.01)


def test_sobrecalentado_interpolacion_y_errores():
    from academic_core.domain.circuits.physics import datos_vapor as dv
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": entrada})
    r = _c({"presion_MPa": 0.75, "T_C": 280.0})
    assert r.ok
    assert r.valores["interpolado"] == 1.0
    esperado = dv.propiedades_sobrecalentado(0.75, 280.0)
    assert r.valores["entalpia_kJ_kg"] == pytest.approx(esperado["h_kJ_kg"], rel=1e-12)
    with pytest.raises(Exception):
        _c({"presion_MPa": 10.0, "T_C": 100.0})
    with pytest.raises(Exception):
        _c({"presion_MPa": 20.0, "T_C": 370.0})
    with pytest.raises(Exception):
        _c({"presion_MPa": 30.0, "T_C": 500.0})


def test_rankine_sobrecalentado_desde_tablas():
    # Enunciado transcrito: caldera a 10 MPa/500 C, condensador a 25 C.
    # Esperado a mano desde las tablas: eta = 0.43007 (x2 = 0.76098).
    from academic_core.domain.circuits.physics import datos_vapor as dv
    from academic_core.domain.circuits.physics.calculadoras import calcular
    sup = dv.propiedades_sobrecalentado(10.0, 500.0)
    cond = dv.propiedades_saturacion(25.0)
    x2 = (sup["s_kJ_kgK"] - cond["sf_kJ_kgK"]) / cond["sfg_kJ_kgK"]
    h2 = cond["hf_kJ_kg"] + x2 * cond["hfg_kJ_kg"]
    wp = cond["vf_m3_kg"] * (10.0 - cond["P_MPa"]) * 1000.0
    eta_esperado = (sup["h_kJ_kg"] - h2 - wp) / (sup["h_kJ_kg"] - cond["hf_kJ_kg"] - wp)
    r = calcular({"operacion": "rankine_sobrecalentado", "entrada": {
        "presion_caldera_MPa": 10.0, "temperatura_sobrecalentada_C": 500.0,
        "temperatura_condensador_C": 25.0}})
    assert r.ok
    assert r.valores["rendimiento"] == pytest.approx(eta_esperado, rel=1e-12)
    assert r.valores["rendimiento"] == pytest.approx(0.43007, abs=0.001)
    assert r.valores["titulo_salida_turbina"] == pytest.approx(0.76098, abs=1e-4)


def test_rankine_sobrecalentado_fuera_de_alcance():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    # Salida de turbina sobrecalentada (x2 > 1): fuera del alcance declarado
    with pytest.raises(Exception):
        calcular({"operacion": "rankine_sobrecalentado", "entrada": {
            "presion_caldera_MPa": 0.1, "temperatura_sobrecalentada_C": 600.0,
            "temperatura_condensador_C": 25.0}})
    # Condensador fuera de la rejilla de saturacion
    with pytest.raises(Exception):
        calcular({"operacion": "rankine_sobrecalentado", "entrada": {
            "presion_caldera_MPa": 10.0, "temperatura_sobrecalentada_C": 500.0,
            "temperatura_condensador_C": 400.0}})


def test_vasos_comunicantes_estratificados():
    # A mano: A1=A2=1e-4 m2, rho_d=1000, rho_l=800, Vd=2e-4, Vl=2.5e-5:
    # h2 = 0.25 m, delta = 0.8*0.25 = 0.2 m, h1 = (2e-4 + 1e-4*0.2)/2e-4 = 1.1 m.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    def _c(entrada):
        return calcular({"operacion": "vasos_comunicantes_estratificados", "entrada": entrada})
    r = _c({"densidad_liquido_denso_kg_m3": 1000.0, "densidad_liquido_ligero_kg_m3": 800.0,
            "seccion_rama1_m2": 1e-4, "seccion_rama2_m2": 1e-4,
            "volumen_total_denso_m3": 2e-4, "volumen_total_ligero_m3": 2.5e-5})
    assert r.ok and r.sello.verdict == "solo_numerico"
    assert r.valores["altura_columna_ligera_m"] == pytest.approx(0.25, rel=1e-12)
    assert r.valores["diferencia_niveles_m"] == pytest.approx(0.2, rel=1e-12)
    assert r.valores["altura_interfaz_rama1_m"] == pytest.approx(1.1, rel=1e-12)
    assert r.valores["altura_interfaz_rama2_m"] == pytest.approx(0.9, rel=1e-12)
    assert r.valores["presion_manometrica_plano_interfaz_Pa"] == pytest.approx(800.0 * _cte("g_std") * 0.25, rel=1e-12)
    r2 = _c({"densidad_liquido_denso_kg_m3": 1000.0, "densidad_liquido_ligero_kg_m3": 800.0,
             "seccion_rama1_m2": 2e-4, "seccion_rama2_m2": 1e-4,
             "volumen_total_denso_m3": 3e-4, "volumen_total_ligero_m3": 2.5e-5})
    assert r2.ok
    assert r2.valores["altura_interfaz_rama1_m"] == pytest.approx(3.2e-4 / 3e-4, rel=1e-12)


def test_vasos_comunicantes_errores():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "vasos_comunicantes_estratificados", "entrada": entrada})
    base = {"densidad_liquido_denso_kg_m3": 1000.0, "densidad_liquido_ligero_kg_m3": 800.0,
            "seccion_rama1_m2": 1e-4, "seccion_rama2_m2": 1e-4,
            "volumen_total_denso_m3": 2e-4, "volumen_total_ligero_m3": 2.5e-5}
    with pytest.raises(Exception):
        _c(dict(base, densidad_liquido_ligero_kg_m3=1200.0))
    with pytest.raises(Exception):
        _c(dict(base, volumen_total_denso_m3=1e-6))
    with pytest.raises(Exception):
        _c(dict(base, seccion_rama1_m2=0.0))


def test_balance_volumen_control_turbina():
    # Turbina a mano: entrada 10 kg/s (h=3.0 MJ/kg, v=50 m/s), salida
    # 10 kg/s (h=2.5 MJ/kg, v=120 m/s), perdida termica Q=-50 kW:
    # masa cierra y W = 30012500 - 50000 - 25072000 = 4890500 W.
    # Momento x: 10*120 - 10*50 = 700 N; presion en puertos: entrada
    # -P*A*n = +2000 N (n exterior -x), salida -5000 N -> pared x = 3700 N.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    entrada = {
        "corrientes_entrada": [{"flujo_masa_kg_s": 10.0, "entalpia_J_kg": 3000000.0,
                                "velocidad_m_s": [50.0, 0.0, 0.0], "altura_m": 0.0,
                                "presion_Pa": 200000.0, "area_m2": 0.01,
                                "direccion_normal": [-1.0, 0.0, 0.0]}],
        "corrientes_salida": [{"flujo_masa_kg_s": 10.0, "entalpia_J_kg": 2500000.0,
                               "velocidad_m_s": [120.0, 0.0, 0.0], "altura_m": 0.0,
                               "presion_Pa": 100000.0, "area_m2": 0.05,
                               "direccion_normal": [1.0, 0.0, 0.0]}],
        "calor_suministrado_W": -50000.0, "trabajo_producido_W": 4890500.0,
        "masa_dentro_kg": 0.0}
    r = calcular({"operacion": "balance_volumen_control_abierto", "entrada": entrada})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["residuo_masa_kg_s"] == pytest.approx(0.0, abs=1e-12)
    assert r.valores["residuo_energia_W"] == pytest.approx(0.0, abs=1e-6)
    assert r.valores["flujo_momento_x_kg_m_s2"] == pytest.approx(700.0, rel=1e-12)
    assert r.valores["fuerza_presion_x_N"] == pytest.approx(-3000.0, rel=1e-12)
    assert r.valores["fuerza_pared_x_N"] == pytest.approx(3700.0, rel=1e-12)
    # Desbalance de masa: residuo 1 kg/s y sello discrepante declarado.
    roto = dict(entrada)
    roto["corrientes_salida"] = [dict(entrada["corrientes_salida"][0], flujo_masa_kg_s=9.0)]
    r2 = calcular({"operacion": "balance_volumen_control_abierto", "entrada": roto})
    assert not r2.ok
    assert r2.valores["residuo_masa_kg_s"] == pytest.approx(1.0, abs=1e-12)


def test_balance_volumen_control_errores():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "balance_volumen_control_abierto", "entrada": entrada})
    base = {"corrientes_entrada": [{"flujo_masa_kg_s": 1.0, "entalpia_J_kg": 0.0,
                                   "velocidad_m_s": [1.0, 0.0, 0.0], "altura_m": 0.0,
                                   "presion_Pa": 0.0, "area_m2": 0.01,
                                   "direccion_normal": [-1.0, 0.0, 0.0]}],
            "corrientes_salida": [{"flujo_masa_kg_s": 1.0, "entalpia_J_kg": 0.0,
                                   "velocidad_m_s": [1.0, 0.0, 0.0], "altura_m": 0.0,
                                   "presion_Pa": 0.0, "area_m2": 0.01,
                                   "direccion_normal": [1.0, 0.0, 0.0]}],
            "calor_suministrado_W": 0.0, "trabajo_producido_W": 0.0, "masa_dentro_kg": 0.0}
    with pytest.raises(Exception):
        _c(dict(base, corrientes_salida=[dict(base["corrientes_salida"][0], flujo_masa_kg_s=-1.0)]))
    with pytest.raises(Exception):
        _c(dict(base, corrientes_entrada=[{"flujo_masa_kg_s": 1.0}]))
    with pytest.raises(Exception):
        _c(dict(base, corrientes_salida=[dict(base["corrientes_salida"][0], direccion_normal=[2.0, 0.0, 0.0])]))


def _ns_base(modo, extra):
    base = {"modo": modo, "longitud_periodica_m": 0.1, "altura_canal_m": 0.05,
            "densidad_kg_m3": 1000.0, "viscosidad_dinamica_Pa_s": 20.0,
            "dt_s": 0.00012, "nx": 8, "ny": 20, "pasos_temporales": 667}
    base.update(extra)
    return base


def test_nav_stokes_couette_estacionario():
    # Oraculo analitico: perfil lineal U*y/H con U=0.1 m/s (error medido
    # en prototipo: 0.12 %; tol. de sello declarada 2 %).
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    r = calcular({"operacion": "navier_stokes_canal_2d",
                  "entrada": _ns_base("couette", {"velocidad_pared_superior_m_s": 0.1})})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["error_perfil_estacionario"] <= 0.02
    assert r.valores["perfil_u_m_s"][10] == pytest.approx(0.0525, abs=0.002)
    assert r.valores["velocidad_maxima_m_s"] == pytest.approx(0.0975, abs=0.002)


def test_nav_stokes_poiseuille_estacionario():
    # Oraculo analitico: parabola f/(2 mu) y (H-y), f=3200 Pa/m:
    # u_max = f H^2/(8 mu) = 0.05 m/s.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    r = calcular({"operacion": "navier_stokes_canal_2d",
                  "entrada": _ns_base("poiseuille", {"gradiente_presion_Pa_m": 3200.0})})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["error_perfil_estacionario"] <= 0.02
    assert r.valores["velocidad_maxima_m_s"] == pytest.approx(0.05, abs=0.002)


def test_nav_stokes_tiempo_corto_discrepante():
    # Pocos pasos desde el reposo: el perfil aun no es el estacionario y
    # el sello lo declara discrepante (no se fuerza la convergencia).
    from academic_core.domain.circuits.physics.calculadoras import calcular
    r = calcular({"operacion": "navier_stokes_canal_2d",
                  "entrada": _ns_base("couette", {"velocidad_pared_superior_m_s": 0.1}) | {"pasos_temporales": 10}})
    assert not r.ok
    assert r.valores["error_perfil_estacionario"] > 0.02


def test_nav_stokes_errores():
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "navier_stokes_canal_2d", "entrada": entrada})
    with pytest.raises(Exception):
        _c(_ns_base("couette", {"velocidad_pared_superior_m_s": 0.1}) | {"dt_s": 0.01})
    with pytest.raises(Exception):
        _c(_ns_base("anillo", {}))
    with pytest.raises(Exception):
        _c(_ns_base("couette", {"velocidad_pared_superior_m_s": 0.1}) | {"nx": 2})
    with pytest.raises(Exception):
        _c(_ns_base("couette", {"velocidad_pared_superior_m_s": 0.1}) | {"pasos_temporales": 1000000})
