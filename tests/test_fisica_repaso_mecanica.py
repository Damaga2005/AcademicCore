"""Fallos encontrados al releer cinemática y dinámica línea a línea."""

import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS


def _calc(op, **cambios):
    return calcular({"operacion": op, "entrada": {**MUESTRAS[op], **cambios}})


@pytest.mark.parametrize("op, cambios", [
    ("analisis_datos_discretos_1d", {"t": [0, 1, 1], "x": [0, 1, 5]}),
    ("movimiento_relativo_rotatorio", {"v_rel": [1, 0]}),
    ("gravedad_efectiva", {"h": -3000000}),
    ("impulso_y_momento_lineal", {"delta_t": 0}),
    ("curva_peraltada_rozamiento", {"cilindro_vertical": False, "theta_grados": 120}),
    ("escalera_apoyada_estatica", {"M_persona": 70, "L_persona": 50}),
])
def test_los_datos_sin_sentido_se_rechazan(op, cambios):
    with pytest.raises(Exception) as fallo:
        _calc(op, **cambios)
    assert type(fallo.value).__name__ == "ValidationError"


def test_el_arrastre_incluye_la_rotacion():
    r = _calc("movimiento_relativo_rotatorio", omega=[0, 0, 2], r_prime=[1, 0, 0], v_a=[0, 0, 0],
              a_a=[0, 0, 0], alpha=[0, 0, 0])
    assert r.valores["v_arrastre"] == pytest.approx([0, 2, 0])
    assert r.valores["a_arrastre"] == pytest.approx([-4, 0, 0])


def test_magnitudes_grandes_no_dan_discrepancia_por_redondeo():
    assert _calc("integrar_aceleracion_1d", tipo="constante", alpha=9.8, v0=0, x0=0, t=20000).ok
    r = _calc("componentes_intrinsecas", v=[1, 1, 1], a=[3e8, 3e8, 3e8])
    assert r.ok and r.valores["a_n"] == 0.0


def test_masa_variable_con_caudal_distinto_por_tramo_es_tsiolkovsky():
    import math

    r = _calc("masa_variable_general", tiempos_s=[0, 1, 2], masas_kg=[100, 99, 50],
              fuerzas_externas_N=[0, 0, 0], velocidad_escape_relativa_m_s=2000, velocidad_inicial_m_s=0)
    assert r.ok
    assert r.valores["velocidad_final_m_s"] == pytest.approx(2000 * math.log(2), rel=1e-6)


@pytest.mark.parametrize("op, cambios", [
    ("trabajo_circulacion_poligonal", {"a": 0}),
    ("colision_dos_cuerpos_1d", {"m1": -1}),
    ("energia_solido_rodante", {"R": 0}),
    ("pendulo_vertical_huygens", {"theta0_grados": 150}),
])
def test_energia_y_colisiones_rechazan_datos_sin_sentido(op, cambios):
    with pytest.raises(Exception) as fallo:
        _calc(op, **cambios)
    assert type(fallo.value).__name__ == "ValidationError"


@pytest.mark.parametrize("energia, retornos", [(0.0, 1), (0.5, 1), (2.0, 0), (-0.5, 2)])
def test_pozo_racional_cuenta_los_retornos_segun_la_energia(energia, retornos):
    r = _calc("analisis_pozo_potencial_1d", E=energia)
    assert len(r.valores["puntos_retorno"]) == retornos
    assert r.ok


def test_periodo_con_retornos_sobre_muestras_usa_la_pendiente_interior():
    import math

    # pozo lineal a trozos U=|x| (E=1, masa 2): T = 4·sqrt(2E m)/F = 8 s; fuera del pozo la pendiente es otra
    r = _calc("periodo_oscilacion_cuadratura", masa_kg=2.0, energia_J=1.0,
              muestras_potencial=[[-2, 10], [-1, 1], [0, 0], [1, 1], [2, 10]])
    assert r.valores["periodo_s"] == pytest.approx(8.0, rel=2e-3)


@pytest.mark.parametrize("h, a_por_F_M", [(0.0, 5 / 7), (0.4, 1.0), (1.0, 10 / 7), (-1.0, 0.0)])
def test_billar_aceleracion_de_libro(h, a_por_F_M):
    # a = 5F(R+h)/(7MR) con R = 1
    r = _calc("rodadura_billar", M=2.0, R=1.0, h=h, F=14.0, mu=0.5, g=9.8)
    assert r.ok
    assert r.valores["aceleracion_CM"] == pytest.approx(a_por_F_M * 7.0, abs=1e-12)


def test_plano_inclinado_que_desliza_da_valores_de_deslizamiento():
    import math

    r = _calc("rodadura_plano_inclinado", M=1.0, R=0.1, theta_grados=60, mu=0.1, g=10.0, tipo="esfera_maciza")
    assert r.valores["rueda_sin_deslizar"] is False
    assert r.valores["aceleracion_CM"] == pytest.approx(10 * (math.sin(math.pi / 3) - 0.1 * 0.5))
    assert r.valores["fuerza_rozamiento_Fr"] == pytest.approx(0.5)


def test_atwood_con_la_masa_mayor_a_la_izquierda_tambien_se_mueve():
    a = _calc("atwood_con_inercia_polea", m1=3.0, m2=1.0, M_polea=0.0, R=0.1, g=10.0, h=1.0)
    assert a.ok and a.valores["velocidad_final_v_m_s"] == pytest.approx((2 * 5.0) ** 0.5)


def test_decibelios_con_gas_denso_no_es_falsa_discrepancia():
    r = _calc("calculadora_acustica_i_decibels", presion_estatica_Pa=2e6)
    assert r.ok


def test_hohmann_entre_orbitas_iguales_no_discrepa_y_radio_inalcanzable_no_inventa_velocidad():
    r = _calc("calculadora_maniobres_hohmann", r_inicial_m=7e6, r_final_m=7e6)
    assert r.ok and r.valores["delta_v_total_m_s"] == 0.0
    k = _calc("calculadora_gravitacio_kepler_orbites", r_periapsis_m=7e6, r_apoapsis_m=8e6, r_eval_m=5e7)
    assert "velocidad_eval_m_s" not in k.valores


def test_wien_en_frecuencia_no_es_c_entre_lambda_max():
    r = _calc("ley_desplazamiento_wien", T=5772)
    assert r.valores["frecuencia_pico_Hz"] == pytest.approx(5.878925757e10 * 5772)
    assert r.valores["frecuencia_en_lambda_max_Hz"] > 1.7 * r.valores["frecuencia_pico_Hz"]


def test_entropia_al_comprimir_es_negativa_y_verificada():
    r = _calc("entropia_boltzmann", modo="expansion_volumen", N=1e22, n=None, V1=2.0, V2=1.0)
    assert r.ok and r.valores["delta_S_J_K"] < 0


@pytest.mark.parametrize("u0", [0.0, 0.01, 1.0])
def test_barrera_termica_verificada_en_todo_el_rango(u0):
    r = _calc("distribucion_maxwell_boltzmann_energias", T=300, U0_eV=u0)
    assert r.ok


def test_dipolo_fuera_de_los_ejes_da_el_campo_exacto():
    r = _calc("dipol_electric_eixos", Q=2e-9, a=0.05, punto=[0.1, 0.05, 0.08])
    assert r.ok
    assert r.valores["campo_electrico_vector_N_C"] == pytest.approx(r.valores["campo_coulomb_exacto_N_C"])
    assert r.valores["campo_electrico_aprox_lejano_N_C"] != pytest.approx(r.valores["campo_coulomb_exacto_N_C"], rel=1e-2)


@pytest.mark.parametrize("geo, d", [("disc", 0.3), ("disc", 50.0), ("escorca_esferica", 0.3),
                                    ("esfera_uniforme", 0.05), ("esfera_uniforme", 0.1), ("anell", 0.2)])
def test_distribuciones_continuas_con_segundo_camino_numerico(geo, d):
    r = _calc("potencial_distribucions_continues_canoniques", geometria=geo, distancia=d, radio=0.1, Q=1e-12)
    assert r.ok


def test_selector_de_wien_marca_desviacion_solo_si_la_hay():
    igual = _calc("selector_velocitats_wien", E=1000.0, B=0.5, v_particula=2000.0, q=1e-19)
    distinta = _calc("selector_velocitats_wien", E=1000.0, B=0.5, v_particula=3000.0, q=1e-19)
    assert igual.valores["desviacio_detectada"] is False and distinta.valores["desviacio_detectada"] is True


def test_rc_tras_muchas_constantes_de_tiempo_no_diverge():
    r = _calc("transitori_circuit_rc_carrega_descarrega", mode="carrega", R=1000.0, C=1e-6, t=10.0, fem=5.0)
    assert r.ok and r.valores["V_C_V"] == pytest.approx(5.0)


def test_varilla_parada_no_falla():
    r = _calc("fem_moviment_vareta_rails_frenat", B=1.0, l=0.5, v=0.0, R=2.0, m=0.1)
    assert r.ok and r.valores["fem_V"] == 0.0


def test_stokes_con_rotacional_dependiente_de_z():
    r = _calc("operadors_diferencials_maxwell", camp=["0", "x*(1+z)", "0"], a=1.0, c=1.0)
    assert r.ok and r.valores["stokes_verificat"] is True


def test_semiconductor_a_muy_baja_temperatura_no_divide_por_cero():
    r = _calc("calculadora_semiconductors_fermi_i_dopatge", temperatura_k=4.0, bandgap_ev=1.12, nc_efectivo_m3=2.8e25,
              nv_efectivo_m3=1.04e25, nd_donantes_m3=1e22, na_aceptores_m3=0.0, mu_n_movilidad=0.14, mu_p_movilidad=0.045)
    assert r.ok and r.valores["delta_ef_respecto_ei_ev"] == pytest.approx(0.56, abs=0.01)


def test_polarizacion_circular_fuera_del_eje_z():
    r = calcular({"operacion": "calculadora_ona_plana_general", "entrada": {
        "c": 3e8, "frecuencia": 1e9, "mu_r": 1.0, "n": 1.0, "direccion_k": "+x",
        "campo_E": {"Ex": 0.0, "Ey": 1.0, "Ez": [0.0, -1.0]}}})
    assert r.ok and r.valores["tipo_polarizacion"].startswith("circular")


def test_multicapa_de_tres_dielectricos_verificada():
    r = _calc("condensador_multicapa_dielectrics", A=0.01, V=5000.0,
              capes=[{"d": 1e-3, "eps_r": 2}, {"d": 1e-3, "eps_r": 4}, {"d": 1e-3, "eps_r": 8}])
    assert r.ok and sum(r.valores["sigma_b_interfases_C_m2"]) != 0


def test_abcd_focos_frontal_y_posterior():
    r = _calc("calculadora_optica_matricial_abcd", elementos=[{"tipo": "propagacion", "d": 0.02}, {"tipo": "lente", "f": 0.1}])
    assert r.valores["focal_posterior_m"] == pytest.approx(0.1)
    assert r.valores["focal_frontal_m"] == pytest.approx(0.08)


def test_prisma_entrando_desde_el_aire_da_desviacion_positiva():
    r = _calc("calculadora_snell_reflexio_total", n1=1.0, n2=1.5, angulo_vertice_prisma_deg=60.0)
    assert r.valores["desviacion_minima_prisma_deg"] == pytest.approx(37.18, abs=0.01)


def test_apertura_general_y_H_con_el_signo_de_k_por_E():
    r = _calc("flux_potencia_superficie_finita_apertura", area_m2=2.0, normal_superficie=[0.0, 3.0, 0.0])
    assert r.ok and r.sello.verdict == "verificado"
    r = _calc("reconstruccio_ona_restriccions_geometriches")
    # verificado desde §9.440: la amplitud se rehace con el Poynting promediado en un periodo
    assert r.valores["Hz_A_m"] < 0 and r.sello.verdict == "verificado"


def test_seidel_esferica_coincide_con_el_trazado_exacto():
    y, R = 0.002, 0.1
    r = _calc("seidel_desde_geometria", radios_m=[R], indices_antes=[1.0], indices_despues=[1.5], espesores_siguientes_m=[],
              altura_marginal_inicial_m=y, altura_principal_inicial_m=0.0, angulo_marginal_inicial_rad=0.0,
              angulo_principal_inicial_rad=0.05)
    u2 = -y * 0.5 / R / 1.5
    zi = R - math.sqrt(R * R - y * y)
    i = math.asin(y / R)
    cruce = y - (-y / u2 - zi) * math.tan(i - math.asin(math.sin(i) / 1.5))  # altura en el foco paraxial
    assert r.valores["S_I_esferica_m"] == pytest.approx(2 * 1.5 * u2 * cruce, rel=1e-3)


def test_superficie_concava_se_corta_en_la_cara_del_vertice():
    r = _calc("trazado_optico_completo", radios_m=[-0.1], indices_antes=[1.0], indices_despues=[1.5],
              espesores_siguientes_m=[], distancia_objeto_m=0.5, posicion_stop_m=0.0, radio_stop_m=0.01)
    assert r.ok and r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(0.01, rel=0.01)
    assert r.sello.verdict == "verificado"


def test_caja_cubica_cuenta_degeneraciones_accidentales():
    r = _calc("degeneracion_sistema_cuantico", sistema="caja_3d_cubica", nx=3, ny=3, nz=3)
    assert r.ok and r.valores["degeneracion"] == 4.0  # (3,3,3), (5,1,1), (1,5,1), (1,1,5)


def test_caja_alargada_no_pierde_estados_degenerados():
    r = _calc("particula_caja_3d", longitud_x_m=1e-8, longitud_y_m=1e-9, longitud_z_m=1e-9, nx=10, ny=1, nz=1)
    assert r.ok and r.valores["limite_busqueda_degeneracion"] >= 10


def test_esperanzas_hidrogenoides_contra_integracion_radial():
    r = _calc("esperanzas_hidrogenoides", Z=2, n=4, l=2)
    assert r.ok and r.sello.verdict == "verificado"


def test_heterounion_tipos_no_dependen_del_orden_de_los_materiales():
    base = {"T_K": 300.0}
    a = calcular({"operacion": "heterounion_bandas", "entrada": {
        **base, "material1_id": "Ge", "material2_id": "Si", "afinidad1_eV": 4.05, "afinidad2_eV": 3.9}})
    b = calcular({"operacion": "heterounion_bandas", "entrada": {
        **base, "material1_id": "Si", "material2_id": "Ge", "afinidad1_eV": 3.9, "afinidad2_eV": 4.05}})
    assert a.ok and b.ok, (a, b)
    assert a.valores["tipo_alineamiento"] == b.valores["tipo_alineamiento"]


@pytest.mark.parametrize("entrada", [
    {"modo": "langevin", "B_T": 1000.0, "momento_magnetico_medio_J_T": 1e-19},
    {"modo": "brillouin", "B_T": 0.0, "J": 1.5, "factor_g": 2.0},
    {"modo": "brillouin", "B_T": 1000.0, "J": 3.5, "factor_g": 2.0},
])
def test_magnetizacion_extremos(entrada):
    r = calcular({"operacion": "magnetizacion_langevin_brillouin", "entrada": {
        "T_K": 0.01 if entrada["B_T"] else 300.0, "magnetizacion_saturacion_A_m": 1.0, **entrada}})
    assert r.ok and r.sello.verdict == "verificado", r


def test_kelvin_voigt_instante_muy_corto():
    r = _calc("viscoelasticidad_kelvin_voigt", modulo_elastico_Pa=1.0, viscosidad_Pa_s=1.0, t_s=1e-6)
    assert r.ok and r.sello.verdict == "verificado", r


@pytest.mark.parametrize("plano", [1.0, 0.0])
def test_colision_relativista_dinamica_a_escala_nuclear(plano):
    r = _calc("colision_relativista_dinamica", angulo_cm_rad=1.2 * plano)
    assert r.ok and r.sello.verdict == "verificado", r


def test_periodo_nulo_se_rechaza():
    with pytest.raises(Exception, match="BAD_INPUT"):
        calcular({"operacion": "calculadora_fisica_nuclear_i_particules", "entrada": {
            "modo": "radiactividad", "t_s": 1.0, "t": 1.0, "T_half_s": 0.0, "N0": 1.0}})


def test_gauss_esfera_exponente_menos_dos_no_anula_el_potencial_interior():
    e = {"operacion": "calculadora_electrostatica_continua_simetries", "entrada": {
        "geometria": "esferica", "R1": 1.0, "R2": 2.0, "n": -2.0, "rho_0": 1e-9, "r_eval_m": 1.0}}
    r = calcular(e)
    assert r.ok and r.sello.verdict == "verificado", r
    k = 1.0 / (4 * math.pi * 8.8541878128e-12)
    c = k * 4 * math.pi * 1e-9 * 4.0
    esperado = k * (4 * math.pi * 1e-9 * 4.0 * 1.0) / 2.0 + c * (math.log(2.0) + 1.0 * (0.5 - 1.0))
    assert r.valores["potencial_V_R1_V"] == pytest.approx(esperado, rel=1e-6)


def test_campo_en_el_eje_de_espira_poligonal_tiende_a_la_circular():
    r = calcular({"operacion": "calculadora_magnetostatica_corrents_general", "entrada": {
        "tipo": "poligon", "n": 2000, "R": 0.1, "I": 3.0, "distancia_eje_z_m": 0.07}})
    assert r.ok and r.sello.verdict == "verificado", r
    circular = 4e-7 * math.pi * 3.0 * 0.01 / (2 * (0.01 + 0.0049) ** 1.5)
    assert r.valores["campo_B_eje_T"] == pytest.approx(circular, rel=1e-5)


def test_varilla_punto_axial_exterior_no_es_cero():
    r = calcular({"operacion": "calculadora_distribucio_lineal_general", "entrada": {
        "mode": "segments", "segmentos": [{"p1": [0, 0, 0], "p2": [1, 0, 0], "Q": 1e-9}],
        "punto_evaluacion": [2, 0, 0], "carga_prueba_q": 0.0}})
    assert r.ok and r.sello.verdict == "verificado", r
    k = 1.0 / (4 * math.pi * 8.8541878128e-12)
    assert r.valores["Ex_total_V_m"] == pytest.approx(k * 1e-9 * (1.0 - 0.5), rel=1e-6)
    assert r.valores["potencial_V"] == pytest.approx(k * 1e-9 * math.log(2.0), rel=1e-6)


def test_membrana_modo_31_usa_el_primer_cero_de_j3():
    r = _calc("membrana_circular_modos", modo_angular=3, modo_radial=1)
    z = r.valores["cero_de_bessel"]
    j3 = sum(math.cos(3 * t - z * math.sin(t)) for t in ((i + 0.5) * math.pi / 2000 for i in range(2000))) / 2000
    assert abs(j3) < 1e-4


def test_numero_de_abbe():
    r = _calc("aberracion_cromatica_lente", indice_azul=1.53, indice_rojo=1.51)
    assert r.valores["numero_abbe"] == pytest.approx(0.52 / 0.02)


def test_aberracion_esferica_tiende_a_cero_con_altura_pequena():
    r = _calc("aberracion_esferica_lente", indice_n=1.5, focal_paraxial_m=0.1, radio_lente_m=0.02, altura_rayo_m=1e-4)
    assert r.ok and abs(r.valores["aberracion_longitudinal_m"]) < 1e-6, r


def test_contorno_normal_nula_se_rechaza_sin_reventar():
    with pytest.raises(Exception, match="BAD_INPUT"):
        _calc("verificacion_contorno_interfaz", normal=[0, 0, 0])


def test_slab_grueso_encuentra_el_modo_fundamental():
    r = calcular({"operacion": "calculadora_guia_ones_rectangular_i_slab", "entrada": {
        "c": 299792458.0, "frecuencia_hz": 3e14, "tipo_guia": "slab", "nf": 1.5, "ns": 1.45, "nc": 1.0,
        "d_m": 2e-4, "polarizacion_modo": "TE"}})
    assert r.ok and r.sello.verdict == "verificado", r
    assert r.valores["modos_guiados"][0]["ne"] == pytest.approx(1.5, abs=1e-5)


def test_guia_rectangular_modo_tm_no_da_potencia_de_te10():
    r = calcular({"operacion": "calculadora_guia_ones_rectangular_i_slab", "entrada": {
        "c": 3e8, "frecuencia_hz": 2e10, "tipo_guia": "rectangular", "epsilon_r": 1.0, "mu_r": 1.0,
        "a_m": 0.02286, "b_m": 0.01016, "modo_operacion": "TM11"}})
    assert r.ok and "potencia_W" not in r.valores, r


def test_semiconductor_tipo_p_muy_dopado_cumple_accion_de_masas():
    r = _calc("semiconductor_canonico", Nd_m3=0, Na_m3=1e24)
    v = r.valores
    assert v["n_m3"] * v["p_m3"] == pytest.approx(v["ni_m3"] ** 2, rel=1e-9)
    assert v["p_m3"] == pytest.approx(1e24, rel=1e-9)
    assert v["EF_menos_Ei_eV"] < 0  # tipo p: nivel de Fermi por debajo del intrínseco


def test_exergia_negativa_por_debajo_de_la_presion_muerta_es_correcta():
    r = _calc("exergia_flujo_gas_ideal", p_Pa=1000.0, T_K=300.0, T0_K=300.0)
    assert r.valores["exergia_especifica_J_kg"] < 0 and r.sello.verdict == "verificado"


def test_equilibrio_2d_con_direcciones_no_unitarias_da_fuerzas_en_newton():
    r = calcular({"operacion": "equilibrio_general_2d", "entrada": {
        "fuerzas_conocidas_N": [[0, -100]], "direcciones": [[2, 0], [3, 3]]}})
    assert r.valores["magnitud_2_N"] == pytest.approx(100 * math.sqrt(2))


def test_placa_que_sobresale_del_liquido_se_rechaza():
    with pytest.raises(Exception, match="BAD_INPUT"):
        _calc("fuerza_hidrostatica_plana", profundidad_centroide_m=0.1, longitud_m=10.0)


def test_calor_1d_con_malla_par_compara_el_mismo_punto():
    r = _calc("simulacion_calor_1d_explicita", n_puntos=40, difusividad_m2_s=1.0, longitud_m=1.0, t_final_s=5.0)
    assert r.valores["diferencia_convergencia_K"] < 1e-6, r.valores


def test_enunciado_no_toma_decimales_por_miles():
    from academic_core.domain.circuits.physics.enunciado import _candidatos

    valores = lambda t: [c.valor for c in _candidatos(t)]
    assert valores("una masa de 0.125 kg") == [0.125]
    assert valores("carga 1.602e-19 C") == [1.602e-19]
    assert valores("un coche de 1.500 kg") == [1500.0]
    assert 3.14159 in valores("vale 3.14159")


@pytest.mark.parametrize("entrada, clave, esperado", [
    ({"m": "5 kg"}, "m", 5.0), ({"masa_kg": "500 g"}, "masa_kg", 0.5), ({"rho": "1000 kg/m3"}, "rho", 1000.0),
    ({"densidad_kg_m3": "1 g/cm3"}, "densidad_kg_m3", 1000.0), ({"area_m2": "3 cm2"}, "area_m2", 3e-4),
    ({"B_T": "0.5 T"}, "B_T", 0.5), ({"torque_N_m": "3 N*m"}, "torque_N_m", 3.0),
    ({"f_MHz": "2 GHz"}, "f_MHz", 2000.0), ({"I_kg_m2": "4 kg*m^2"}, "I_kg_m2", 4.0),
])
def test_cantidades_con_unidad_se_convierten_bien(entrada, clave, esperado):
    from academic_core.domain.circuits.physics.contrato import normalizar_entradas

    assert normalizar_entradas(entrada)[clave] == pytest.approx(esperado)


def test_una_velocidad_no_vale_como_aceleracion():
    from academic_core.domain.circuits.physics.contrato import normalizar_entradas

    with pytest.raises(Exception, match="BAD_INPUT"):
        normalizar_entradas({"a_m_s2": "9.8 m/s"})


def test_sellos_de_metrologia_no_fallan_por_cancelacion():
    for r in (calcular({"operacion": "estadistica_experimental", "entrada": {"muestras": [1000000.1, 1000000.2, 1000000.35]}}),
              calcular({"operacion": "regresion_experimental", "entrada": {
                  "x_datos": [1, 2, 3, 4], "y_datos": [1e6, 2e6, 3e6, 4e6 + 1e-3], "x_evaluacion": 1}}),
              calcular({"operacion": "calibracion_instrumento", "entrada": {
                  "referencias": [1e9, 2e9], "lecturas": [1e9 + 0.001, 2e9 + 0.002], "tolerancia_maxima": 1}})):
        # lo que se prueba es que la cancelación no dé un falso «discrepante»
        assert r.sello.verdict in ("verificado", "solo_numerico"), r.sello


def test_kilogramo_es_la_base_y_el_sufijo_compuesto_no_se_ignora():
    from academic_core.domain.circuits.physics.contrato import normalizar_entradas
    from academic_core.domain.circuits.physics.unidades import convertir

    assert convertir(1, "kg*m/s2", "N") == pytest.approx(1.0)
    with pytest.raises(Exception, match="BAD_INPUT"):
        normalizar_entradas({"velocidad_m_s": "5 s"})
    assert normalizar_entradas({"altura_H_m": "20 cm", "particula_F_N": "2 kN"}) == pytest.approx(
        {"altura_H_m": 0.2, "particula_F_N": 2000.0})


def test_corrector_no_acepta_cero_para_magnitudes_diminutas_y_convierte_fahrenheit():
    from academic_core.domain.circuits.physics.corrector import diagnosticar

    class Referencia:
        valores = {"q": 1.602e-19, "T": 300.0}
        unidades = {"q": "C", "T": "K"}

    c = diagnosticar(Referencia(), {"q": 0.0, "T": (80.33, "°F")})
    assert c.aciertos == 1
    assert [d.clave for d in c.diagnosticos] == ["q"]


def test_rotacion_de_zns_de_la_fuente_no_se_usa():
    from academic_core.domain.circuits.physics import datos_espectroscopicos as ds

    with pytest.raises(ValueError, match="ZnS"):
        ds.entrada_diatomica_orden_superior("ZnS")
    assert ds.entrada_diatomica_orden_superior("ZnS", incluir_rotacion=False)["constante_rotacional_Hz"] == 0.0


def test_distorsion_centrifuga_coherente_con_kratzer():
    from academic_core.domain.circuits.physics import datos_espectroscopicos as de

    for formula in de.formulas_disponibles():
        if formula in de.ROTACION_NO_FIABLE:
            continue
        d = de.entrada_diatomica_orden_superior(formula)
        D = d["constante_distorsion_centrifuga_Hz"]
        if D:
            B, w = d["constante_rotacional_Hz"], d["frecuencia_vibracion_Hz"]
            assert 0.5 < D / (4 * B**3 / w**2) < 2, formula


def test_sobrecalentado_a_20_MPa_alcanzable():
    from academic_core.domain.circuits.physics import datos_vapor as v

    exacto = v.propiedades_sobrecalentado(20.0, 500.0)
    assert exacto
    assert v.propiedades_sobrecalentado(17.5, 450.0)
    for P, T in ((20.0, 380.0), (17.5, 360.0)):
        try:
            v.propiedades_sobrecalentado(P, T)
        except ValueError:
            continue
        raise AssertionError((P, T))


def test_operacion_sobrecalentado_sin_tsat_sobre_la_rejilla():
    from academic_core.domain.circuits.physics.calculadoras import calcular

    r = calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": {"presion_MPa": 20.0, "temperatura_C": 500.0}})
    assert r.ok, r
    assert "temperatura_saturacion_C" not in r.valores


def test_terminos_dunham_fuera_de_orden_8_son_despreciables():
    from academic_core.domain.circuits.physics import datos_dunham_exomol as d

    for nombre, vmax, jmax in (("CO", 9, 40), ("HF", 4, 20), ("DF", 4, 20)):
        tabla = getattr(d, f"{nombre}_Y_COMPLETO_CM1")
        fuera = {(int(k[1]), int(k[2:])): y for k, y in tabla.items() if int(k[1]) + int(k[2:]) > 8}
        assert fuera
        for v in range(vmax + 1):
            for j in range(jmax + 1):
                aporte = sum(y * (v + 0.5) ** a * (j * (j + 1)) ** b for (a, b), y in fuera.items())
                assert abs(aporte) < 1e-4
