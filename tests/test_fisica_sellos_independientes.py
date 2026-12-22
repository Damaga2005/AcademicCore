"""El sello «verificado» de Física depende de una comprobación que puede fallar."""

import copy

import pytest

from academic_core.errors import AcademicCoreError

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import comprobaciones
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.domain.circuits.physics.contrato import normalizar_entradas


F = "calculadora_"
CASOS_EXPLICITOS = [
 ("teorema_de_konig_y_particulas_directas","momento_cinetico_sistema",{"modo":"haltera","m_particula":2.0,"R":0.5,"omega_z":3.0,"r_CM":[1.0,0.0,0.0],"v_CM":[0.0,2.0,0.0]}),
 ("lorentz.particula.escalar","forca_lorentz_particula_i_fil",{"mode":"particula","q":1.6e-19,"v":2e6,"B":0.5,"theta_deg":30.0}),
 ("lorentz.fil.escalar","forca_lorentz_particula_i_fil",{"mode":"fil","I":3.0,"L":0.4,"B":0.5,"theta_deg":60.0}),
 ("thomson.qm.mesura","experiment_thomson_relacio_qm",{"mode":"mesura","E":2e4,"B":1e-3,"x1":0.05,"x2":0.2,"delta_y":0.03}),
 ("efecte.hall.densitat_n","moment_dipolar_magnetic_i_efecte_hall",{"mode":"efecte_hall","VH":2e-6,"I":2.5,"B":1.25,"gruix_t":1e-3,"amplada_w":0.015,"q":1.602176634e-19}),
 ("biot_savart.carrega_mobil","biot_savart_carrega_i_element_corrent",{"mode":"carrega_mobil","q":1.6e-19,"v_vec":[1e6,2e5,0],"r_vec":[0.01,0.02,0.03]}),
 ("biot_savart.segment_rectilini","camp_fil_rectilini_i_espira_poligonal",{"mode":"segment","I":2.0,"R":0.1,"theta1_deg":-30.0,"theta2_deg":60.0}),
 ("fil.infinitament.llarg","camp_fil_rectilini_i_espira_poligonal",{"mode":"fil_infinit","I":2.0,"R":0.1}),
 ("poligon.regular.camp","camp_fil_rectilini_i_espira_poligonal",{"mode":"poligon_regular","N":6,"R":0.1,"I":2.0}),
 ("ampere.toroide","llei_ampere_geometries_simetriques",{"tipo":"toroide","N":500,"I":2.0,"a":0.1,"b":0.15,"r":0.12}),
 ("ampere.lamina_plana","llei_ampere_geometries_simetriques",{"tipo":"lamina_plana","js":30.0}),
 ("autoinduccio.toroide_rectangular","autoinduccio_geometries_canoniques",{"tipo":"toroide_rectangular","N":200,"a":0.1,"b":0.15,"H":0.03}),
 ("autoinduccio.cable_coaxial","autoinduccio_geometries_canoniques",{"tipo":"cable_coaxial","r1":0.001,"r2":0.004}),
 ("superconductor.fluxo","transitori_circuit_rl_i_superconductivitat",{"mode":"fluxo_superconductor","n":3}),
 ("transitori.rl.desconnexio","transitori_circuit_rl_i_superconductivitat",{"mode":"transitori_rl","tipus":"desconnexio","L":0.2,"R":10.0,"I0":1.5,"t":0.03}),
 ("induccion.alternador",F+"electromagnetisme_canonico_pau",{"modo":"induccion_faraday","submodo":"alternador","num_espiras_N":100,"B_T":0.2,"area_espira_S_m2":0.01,"frecuencia_hz":50.0}),
 ("consistencia_dimensional","leyes_newton",{"modo":"fuerza","m":2.0,"aceleracion":[1.0,2.0,0.5]}),
 ("análisis_raices_caracteristicas","oscilador_amortiguado",{"m":1.0,"b":10.0,"k":9.0}),
 ("dipol.patro_angular","antena_dipol_radiacio_i_espectre",{"mode":"patro_angular_dipol","theta_deg":40.0,"distancia_m":10.0,"I_max_1m":5.0}),
 ("pressio.radiacio.superficie","pressio_radiacio_i_propulsio_fotonica",{"mode":"pressio_radiacio","I":1000.0,"superficie":"absorbent"}),
 ("slab.directo",F+"guia_ones_rectangular_i_slab",{"tipo_guia":"slab","modo":"directo","frecuencia_hz":1.2e10,"nf":2.2,"ns":1.5,"nc":1.0,"d_m":0.0147,"ne_manual":1.8,"c":3e8,"polarizacion_modo":"TE"}),
 ("incidencia.conductor_directo",F+"incidencia_oblicua_i_conductors",{"tipo_medio_2":"conductor_perfecte","frecuencia_hz":3e9,"E0i":10.0,"c":3e8,"n1":1.0,"angulo_incidencia_deg":30.0,"alpha_i_deg":0.0,"polarizacion":"TE"}),
 ("dioptre.esferic",F+"lents_primes_i_dioptres",{"tipo":"dioptrio_esferico","n1":1.0,"n2":1.5,"radio_curvatura_R_m":0.1,"posicion_objeto_s_m":0.3}),
 ("airy.criterio_rayleigh",F+"difraccio_fraunhofer_i_xarxes",{"modo":"abertura_circular","longitud_onda_m":550e-9,"diametro_apertura_D_m":0.01}),
 ("fraunhofer.rendija_simple",F+"difraccio_fraunhofer_i_xarxes",{"modo":"rendija_simple","longitud_onda_m":550e-9,"ancho_rendija_a_m":2e-6,"distancia_pantalla_D_m":1.0,"angulo_eval_deg":10.0,"intensidad_central_W_m2":3.0}),
 ("pelicula_delgada.antirreflectante",F+"interferencia_young_films",{"modo":"pelicula_delgada","longitud_onda_m":550e-9,"n_medio_exterior":1.0,"n_pelicula":1.38,"n_substrato":1.5}),
 ("polaritzacio.inversio_stokes",F+"polaritzacio_i_cascada_retardadors",{"inversion_polarizadores":{"P_0deg":0.5,"P_90deg":0.5,"P_45deg":0.147},"impedancia_intrinseca_ohm":376.99,"k_vec":[0,0,1]}),
 ("guies.identificacio_dos_lambda_g",F+"guia_ones_rectangular_i_slab",{"tipo_guia":"rectangular","modo":"identificacion_dos_lambda_g","frecuencia_hz":1e10,"lambda_gA_m":0.0397,"lambda_gB_m":0.0582,"num_modos_propagandose":2,"c":3e8,"epsilon_r":1.0,"mu_r":1.0}),
 ("guies.inversion_fc_TM",F+"guia_ones_rectangular_i_slab",{"tipo_guia":"rectangular","modo":"inversion_fc_TM","frecuencia_hz":1e10,"fc_TM_min_hz":1.67e10,"lambda_g_TE10_m":0.05,"frecuencia_operacion_hz":1e10,"frecuencia_test_hz":1.8e10,"c":3e8,"epsilon_r":1.0,"mu_r":1.0}),
 ("incidencia.evanescente_inversion",F+"incidencia_oblicua_i_conductors",{"tipo_medio_2":"dielectrico","modo":"inversion_evanescente_potencia","frecuencia_hz":1e10,"ratio_potencia_evanescente":0.1,"distancia_z_m":0.01,"n1":2.0,"n2":1.0,"c":3e8}),
 ("incidencia.inversion_conductor",F+"incidencia_oblicua_i_conductors",{"modo":"inversion_conductor_sensor","frecuencia_hz":3.75e9,"sensor_Emax_V_m":4.2,"sensor_Lz_m":0.08,"sigma_f_nula":True,"tipo_medio_2":"conductor_perfecte","c":3e8,"n1":1.0}),
]


def _casos():
    vistos = {}
    for op, entrada in [(o, e) for _, o, e in CASOS_EXPLICITOS] + list(MUESTRAS.items()):
        res = calcular({"operacion": op, "entrada": entrada})
        metodo = res.sello.method
        if metodo in comprobaciones.COMPROBACIONES:
            vistos.setdefault(metodo, (normalizar_entradas(res.entrada), res.valores, res.sello))
    return vistos


CASOS = _casos()


def _alterar(x, factor):
    if isinstance(x, bool):
        return not x
    if isinstance(x, (int, float)):
        return x * factor
    if isinstance(x, dict):
        return {k: _alterar(v, factor) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return type(x)(_alterar(v, factor) for v in x)
    return x


def test_hay_casos_para_casi_todas_las_comprobaciones():
    faltan = {m for m, _, _ in CASOS_EXPLICITOS} - set(CASOS)
    assert not faltan, faltan
    assert len(CASOS) >= 55


@pytest.mark.parametrize("metodo", sorted(CASOS))
def test_un_resultado_alterado_no_sale_verificado(metodo):
    entrada, valores, sello = CASOS[metodo]
    assert sello.verdict == VERIFIED
    base = Seal(VERIFIED, metodo, "")
    detectados = [
        clave for clave in valores
        if comprobaciones.revisar(base, entrada, {**copy.deepcopy(valores), clave: _alterar(valores[clave], 1.03)}).verdict
        == DISCREPANT
    ]
    assert detectados, f"{metodo}: ninguna alteración del resultado la detecta la comprobación"


def test_sin_datos_para_comprobar_no_se_declara_verificado():
    sello = Seal(VERIFIED, "gravitacion.superposicion", "x")
    assert comprobaciones.revisar(sello, {}, {}).verdict == NUMERIC_ONLY


def test_metodo_sin_segundo_camino_es_solo_numerico():
    sello = Seal(VERIFIED, "perdues.radar_pulsat", "x")
    assert comprobaciones.revisar(sello, {}, {}).verdict == NUMERIC_ONLY


def test_medio_magnetico_con_perdidas_cumple_la_continuidad():
    """Regresión: rho, tau y la potencia transmitida ignoraban mu_r."""
    op = "calculadora_medis_amb_perdues_general"
    entrada = {**MUESTRAS[op], "mu_r": 4.0, "epsilon_r": 4.0, "tan_delta": 0.0, "conductividad_S_m": 0.0}
    res = calcular({"operacion": op, "entrada": entrada})
    # eps_r = mu_r: misma impedancia que el vacío, no hay reflexión
    assert res.valores["coeficiente_reflexion_rho"]["modulo"] == pytest.approx(0.0, abs=1e-12)
    assert res.valores["coeficiente_transmision_tau"]["modulo"] == pytest.approx(1.0)
    assert res.sello.verdict == VERIFIED


def test_la_puerta_de_fisica_pasa():
    import importlib.util
    from pathlib import Path

    ruta = Path(__file__).resolve().parents[1] / "tools" / "physics_cert_gate.py"
    spec = importlib.util.spec_from_file_location("physics_cert_gate", ruta)
    puerta = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(puerta)
    _, fallos = puerta.informe()
    assert fallos == []


def _explicito(metodo, **cambios):
    _, op, entrada = next(c for c in CASOS_EXPLICITOS if c[0] == metodo)
    return calcular({"operacion": op, "entrada": {**entrada, **cambios}})


def test_regresion_el_modulo_de_la_fuerza_de_lorentz_no_es_negativo():
    assert _explicito("lorentz.particula.escalar", B=-0.5).valores["F_modul_N"] > 0
    assert _explicito("lorentz.fil.escalar", theta_deg=210.0).valores["F_modul_N"] > 0


def test_regresion_la_lamina_gruesa_no_se_trunca_a_diez_modos():
    res = _explicito("slab.directo", d_m=0.147)
    assert res.valores["num_modos_guiados"] > 10
    assert res.sello.verdict == VERIFIED


@pytest.mark.parametrize("metodo, cambios", [
    ("induccion.alternador", {"num_espiras_N": 0.1}),
    ("biot_savart.segment_rectilini", {"theta2_deg": 114.0}),
    ("incidencia.inversion_conductor", {"sensor_Lz_m": 0.008}),
    ("incidencia.evanescente_inversion", {"ratio_potencia_evanescente": 1e-9, "distancia_z_m": 0.001}),
])
def test_regresion_datos_imposibles_se_rechazan(metodo, cambios):
    with pytest.raises(AcademicCoreError):
        _explicito(metodo, **cambios)


@pytest.mark.parametrize("op, clave", [
    ("espectre_freq_i_propagacio_medi", "frecuencia"), ("radiacion_stefan_boltzmann", "area"),
    ("cambio_fase_energia", "T_inicial_K"), ("radar_pulsat_abast_atenuacio_i_ambiguitat", "c_m_s"),
])
def test_magnitudes_que_no_pueden_ser_negativas_se_rechazan(op, clave):
    from academic_core.errors import AcademicCoreError

    datos = dict(MUESTRAS[op])
    if clave not in datos:
        pytest.skip(f"la muestra de {op} no usa {clave}")
    datos[clave] = -abs(datos[clave])
    with pytest.raises(AcademicCoreError):
        calcular({"operacion": op, "entrada": datos})
