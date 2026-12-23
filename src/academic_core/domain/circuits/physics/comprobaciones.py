# SPDX-License-Identifier: MIT
"""Sello honesto: «verificado» solo si una comprobación independiente cuadra.

Las operaciones cuyos métodos aparecen aquí declaraban el sello sin comparar nada. Ahora:
la comprobación cuadra → VERIFIED; no cuadra → DISCREPANT; no se puede evaluar con estos
datos (o no existe) → NUMERIC_ONLY.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import comprobaciones_ondas, comprobaciones_campos
from academic_core.domain.circuits.physics import comprobaciones_restantes

COMPROBACIONES = {**comprobaciones_campos.CAMPOS, **comprobaciones_ondas.ONDAS,
                  **comprobaciones_restantes.RESTANTES}

#: métodos que declaraban VERIFIED y para los que no hay segundo camino escrito
SIN_SEGUNDO_CAMINO = frozenset({
    "perdues.radar_pulsat",
    "ferromagnetisme.nucli_ferro",
    "superconductor.diamagnetisme_perfecte",
})

#: métodos cuya comprobación solo reescribe el mismo cálculo: la misma fórmula reordenada, la
#: inversa que recupera el dato de partida o algo cierto por construcción. No es un segundo camino.
REFORMULACIONES = frozenset({
    "bilinear_p_t_vs_t_p",  # las dos vías interpolan la misma tabla
    "cierre_h_s_saturacion",
    "corda.energia_potencia", "acustica.decibels_laplace", "estacionaries.condicions_contorn",
    "doppler.relatiu_medi", "gravitacion.newton_kepler", "balanc.potencia.bateria.real", "associacio.serie",
    "associacio.paral_lel", "transporte.microscopico.deriva", "resistencia.geometria.temperatura",
    "transitori.rc.descarrega.dissipacio", "adaptacio.galvanometre.amperimetre",
    "adaptacio.galvanometre.voltimetre", "moviment.ciclotronic.orbita", "selector.velocitats.wien",
    "espectrometre.masses.isotops", "ciclotro.energia.frequencia", "definicion_gauss_vs_geometria_cerrada",
    "integral_densidad_vs_circuito_cv2", "polarizacion_sigma_b_vs_campo_neto", "inversion_lineal_nivel_capacitivo",
    "inversion_algebraica_vectorial", "proyeccion_cartesiana_cruzada", "pitagoras_vs_trigonometria_galileo",
    "abanico_determinantes", "cinematica.mru", "circular.mcu", "newton.rozamiento_rampa",
    "pozo_potencial.conservacio_energia", "rodadura.newton_steiner", "termo.ciclo_carnot", "termo.primer_principio",
    "energia_ejes_principales", "rendimiento_doble_camino", "balance_energetico_intercambiador", "swl_reconstruido",
    "aumento_doble_camino", "identidad_lambda_dos_fluidos", "suma_tramos_enthalpicos", "balance_presiones_interfaz",
    "exergia_descomposicion_isobara_isoterma", "fibra_v_lambda_corte_angulo", "accion_masas_y_no_degeneracion",
    "conservacion_energia_mecanica_integral", "rutas_escalera_y_conmutador", "conteo_m_y_espaciado",
    "formula_vs_enumeracion_explicita", "cuantica.fotoelectric_compton", "schrodinger.pozo_tunel",
    "semiconductors.mass_action", "equilibrio_dinamico_dalembert", "definicion_fuerza_media_temporal",
    "equilibrio_centripeto_vs_dalembert", "electromagnetismo.lorentz", "bimetalic.paral_lel",
    "maxwell.ona_plana.velocitat_llum", "efecto_puntas_razon_inversa_radios", "gauss_vs_potencial_maximo",
    "gauss_eps0_vs_ke", "definicion_geometrica_cos_alpha", "diferencia_tensiones_vertical_exacta",
    "diferenciacion_logaritmica_y_gauss", "sesgo_doble_camino", "segundo_principio_entropia_positiva",
    "equivalencia_micro_macro_boltzmann", "definicion_exacta_boltzmann", "equiparticion_cinetica_v_rms",
    "equivalencia_macro_micro_escala_H", "consistencia_unidades_eV_vs_joules", "j_sigma_e_doble_camino",
    "offsets_desde_posiciones_absolutas", "identidad_srh", "suma_barreras_igual_eg", "k1_reconstruido_rayleigh",
    "invariante_s_en_umbral", "lagrange_dos_puntos", "log_log_vs_lagrange_ln", "identidad_producto_suma",
    "balance_fuerzas_laplace", "kr_doble_camino", "f_omega_doble_imagen", "residuo_balance_volumen_control",
    "identidades_pe_pr", "omega_mn_doble_imagen", "identidad_abbe_df_focal", "suma_incoherente_doble_camino",
    "radiactividad.decaimiento", "cuantica.bohr_rydberg", "nuclear.defecto_masa",
    "equilibrio_fuerza_gravitatoria_centripeta", "inversion_teorema_steiner", "propiedad_aditiva_eje_comun",
    "equilibrio_respecto_al_CM_y_EIR", "newton_traslacion_y_giro", "conservacion_momento_cinetico_suelo",
    "equivalencia_macroscopica_microscopica", "relacion_universal_de_mayer", "inversion_del_logaritmo",
    "primer_principio_iupac_balance", "rigidez_equivalente_gas", "balance_conservacion_calor_cero",
    "suma_caidas_termicas_serie", "formula_analitica_simplificada", "balance_radiante_stefan_boltzmann",
    "producto_wien_universal", "resistencia_termica_convectiva", "ondas.armonica_1d", "optica.espejo_esferico",
    "optica.lente_delgada", "fasor.invariancia_temporal", "dispersio.ona_plana", "maxwell.poynting_1d",
    "balanc_potencia.ajust_eta", "triada.maxwell_ortogonal", "flux.integracio_poynting",
    "geometria.reconstruccio_ona", "difraccio.criteri_ona_plana", "plane_wave_3d.orthonormal_triad",
    "pulsos.metrologia_temporal", "ampere.salt_corrent_hertz", "pulsed_wave.energy_power_balance",
    "hertz_sheet.ampere_boundary_condition", "pulsed_radar.range_detection", "thermal_em.energy_balance",
    "young.interfranja_i_fasores", "malus.cascada_polaritzadors", "biot_vs_ruta_si", "identidad_par_impar_seidel",
    "rss_descomposicion_varianzas", "covarianza_psd_y_descomposicion",
    "equivalencia_energia_potencial_cinetica_maxima", "descomposicion_once_terminos",
    "descomposicion_trece_terminos", "descomposicion_quince_terminos", "suma_por_grados_vibracionales",
    "inversion_logaritmica_arrhenius", "inversion_logaritmica_vacantes", "balance_masa_palanca",
    "nc_reconstruido_desde_masa", "suma_componentes_cuasi_fermi", "perdues.conductor_decaimiento",
    "hidrostatica.arquimedes_pascal", "hidrodinamica.bernoulli_reynolds", "faraday.camp_induit",
    "lorentz.particula.escalar", "lorentz.fil.escalar", "thomson.qm.mesura", "thomson.desviacio.teorica",
    "dipol.magnetic.espira", "efecte.hall.densitat_n", "efecte.hall.voltatge", "divisor.tensio.buit",
    "fil.infinitament.llarg", "balanca.corrent.equilibri", "ampere.toroide", "ampere.lamina_plana",
    "magnetisme.curie.paramagnetisme", "magnetismo.hilos", "autoinduccio.solenoide", "autoinduccio.cable_coaxial",
    "inductancia.mutua.coaxial", "energia.magnetica.inductor", "densitat.energia.electromagnetica",
    "superconductor.fluxo", "ampere_maxwell.corrent_desplacament", "barretes.serie.seccio_variable",
    "guies.identificacio_dos_lambda_g", "guies.inversion_fc_TM", "slab.inversion_sonda", "perdues.inversion_db",
    "perdues.avalancha", "perdues.muro_d", "ona_em.relacions_fonamentals", "poynting.intensitat.equiparticio",
    "sensors.retards_ona_plana", "propulsio.fotonica.laser", "pressio.radiacio.superficie", "dipol.patro_angular",
    "dioptre.esferic", "pelicula_delgada.antirreflectante", "xarxa.resolucio_cromatica",
    "polaritzacio.inversio_stokes", "análisis_raices_caracteristicas", "nuclear.balance_q",
    "consistencia_dimensional",
})


def revisar(sello: Seal, entrada: dict[str, Any], valores: dict[str, Any]) -> Seal:
    """El sello que corresponde de verdad al resultado."""
    if sello is None or sello.verdict != VERIFIED:
        return sello
    metodo = sello.method
    if metodo in SIN_SEGUNDO_CAMINO:
        return Seal(NUMERIC_ONLY, metodo, f"sin segundo camino · {sello.detail}")
    if metodo in REFORMULACIONES:
        return Seal(NUMERIC_ONLY, metodo, f"la comprobación reescribe el mismo cálculo · {sello.detail}")
    comprobar = COMPROBACIONES.get(metodo)
    if comprobar is None:
        return sello
    try:
        cuadra = comprobar(entrada, valores)
    except (KeyError, TypeError, ValueError, ArithmeticError, StopIteration, IndexError):
        return Seal(NUMERIC_ONLY, metodo, f"comprobación no aplicable a estos datos · {sello.detail}")
    return Seal(VERIFIED if cuadra else DISCREPANT, metodo, sello.detail)
