# SPDX-License-Identifier: MIT
"""Datos que no pueden ser negativos, clasificados clave por clave.

Solo están las magnitudes cuyo signo no admite convenio. Quedan fuera a propósito las que sí pueden
ser negativas o dependen del convenio: cargas, corrientes, campos, posiciones, velocidades,
temperaturas sin escala declarada (pueden venir en °C), incrementos, radios de curvatura,
índices y permitividades (metamateriales, plasmas) y coeficientes de ajuste.
"""

from __future__ import annotations

import re
from typing import Any, Iterator

from academic_core.domain.circuits.physics.contrato import error


def _claves(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


#: no negativas en todas las operaciones que las usan (escalares o listas)
NO_NEGATIVAS = _claves(
    # masas e inercias
    "m m1 m2 m_kg m1_kg m2_kg m3_kg M m_particula m_satelite_kg massa_kg M_mol M_anillo M_radio M_polea "
    "M_persona M_central_kg M_fuente_kg masa_blanco_kg masa_central_kg masa_dentro_kg masa_en_reposo_kg "
    "masa_intermedia_kg masa_molar_kg_mol masa_nucleo_u masa_padre_kg masa_particula_kg masa_producto1_kg "
    "masa_producto2_kg masa_producto3_kg masa_proyectil_kg masa_satelite_kg masa_total_productos_kg "
    "masas_finales_kg masas_iniciales_kg masas_kg masas_productos_kg masa_efectiva_rel "
    "I1_kg_m2 I2_kg_m2 I3_kg_m2 momento_inercia_kg_m2 I_m4 "
    # longitudes, áreas y volúmenes de la geometría
    "L L_m R R1 R2 R3 l r1 r2 d d_m d0 d1 d2 d_final R_T R_cuerpo_m R_placa R_regio "
    "ancho alto_m ancho_m ancho_barrera_nm ancho_pozo_nm diametro_m diametro_1_m diametro_2_m diametre_mm "
    "diametro_apertura radi radi_cilindre_m radi_espira_m radio radio_circunscrito_m radio_cuerpo_m "
    "radio_exterior_m radio_interior_m radio_lente_m radio_m radio_nucleo_m radio_stop_m semi_ancho_a_m "
    "grosor_blanco_m grosor_d_m gruix espesor espesor_m espesores_siguientes_m "
    "longitud_L_m longitud_dm longitud_m longitud_periodica_m longitud_propia_m longitud_x_m longitud_y_m "
    "longitud_z_m perimetro_m profundidad_h_m profundidad_centroide_m profundidad_agua_m R0_Ohm diametro_m masa1_u masa2_u distancia_m altura_canal_m costat_lamina_m "
    "a_m b_m constante_red_m tamano_apertura_m separacion_rendijas_d_m "
    "area area_espira_m2 area_m2 area_rx_m2 area_sensor_m2 area_transversal_m2 S "
    "seccion_rama1_m2 seccion_rama2_m2 volumen_cuerpo_m3 volumen_V1_m3 volumen_V2_m3 "
    "volumen_total_denso_m3 volumen_total_ligero_m3 "
    # longitudes de onda y frecuencias
    "lambda_m lambda_nm lambda0_nm lambda_eval_m lambda_incidente_m lambda_vacio_m longitud_onda_m "
    "longitud_onda_nm longitud_onda_um frecuencia frecuencia_hz frecuencia_Hz frequencia_Hz frecuencias_Hz "
    "frecuencia_fuente_hz frecuencia_natural_Hz frecuencia_excitacion_Hz frecuencia_vibracion_Hz "
    "frecuencia_angular_rad_s f1_Hz f2_Hz f_excitacion_Hz f_natural_Hz f_rep f_rep_hz "
    # temperaturas absolutas
    "T_K T0_K T1_K T_base_K T_fluido_K T_frio_in_K T_caliente_in_K T_inicial_K T_final_K T_fusion_K "
    "T_izquierda_K T_derecha_K T_borde_izquierda_K T_borde_derecha_K T_borde_arriba_K T_borde_abajo_K "
    "Tc_K temperatura_K temperatura_k temperatura_alta_TH_K temperatura_baja_TC_K "
    # materia y medios
    "densidad_fluido densidad_fluido_kg_m3 densidad_kg_m3 densidad_cuerpo_kg_m3 densidad_lineal_mu_kg_m "
    "densidad_liquido_denso_kg_m3 densidad_liquido_ligero_kg_m3 densidad_superficial_kg_m2 rhoA_kg_m "
    "rho0 rho_0 densidad_atomica_m3 numero_densidad_m3 densidad_lineas_por_mm n_m3 p_m3 ni_m3 Na_m3 Nd_m3 "
    "Nc_m3 na_aceptores_m3 nd_donantes_m3 nc_efectivo_m3 nv_efectivo_m3 "
    "conductividad conductividad_S_m kappa viscosidad_Pa_s viscosidad_dinamica_Pa_s viscosidad_dinamica_pa_s "
    "calor_especific_J_kg_K calor_especifico_fluido calor_latente_J_kg cp_J_kgK cp_caliente_J_kgK "
    "cp_frio_J_kgK cp_liquido_J_kgK cp_vapor_J_kgK k_W_mK k_fluido_W_mK k_solido_W_mK h_W_m2K "
    "UA_WK emisividad modulo_elastico_Pa E_Pa tension_superficial_N_m R_J_kgK "
    # mecánica y circuitos
    "g g0 g_m_s2 gravedad_g_m_s2 gravedad_m_s2 mu mu_e coeficiente_restitucion_e "
    "coeficiente_rozamiento_cinetico coeficiente_rozamiento_estatico k1_N_m k2_N_m k3_N_m tension_T_N "
    "C C0_pF C1_uF C2_uF capacidades_uF resistencies resistencia_espira_Ohm resistencia_generador_Ohm "
    "moles_n presion_Pa presion_MPa presion_1_pa presion_superficie_pa presion_estatica_Pa "
    "presion_caldera_MPa presion_rms_Pa p0_Pa p_Pa velocidad_sonido_m_s c_m_s"
)

#: clave → operaciones en las que la misma clave sí puede llevar signo
CON_SIGNO_EN = {
    "m": _claves("operadores_momento_angular"),
    "b": _claves("propagacion_errores"),
    "h": _claves("cristalografia_reticular"),
    "l": _claves("cristalografia_reticular"),
    "k": _claves("cristalografia_reticular centro_masas_barra_no_uniforme"),
    "A": _claves("batidos_ondas"),
    "gamma": _claves("potencial_polinomic_i_flux_cub"),
}

#: clave → únicas operaciones en las que no admite signo (en otras significa otra cosa)
SOLO_EN = {
    "b": _claves("friccion_viscosa_1d oscilador_amortiguado oscilador_forzado_estacionario "
                 "cable_coaxial_energia_magnetica_densitat cable_coaxial_poynting_dissipacio "
                 "fil_indefinit_espira_rectangular_forca_i_fem"),
    "h": _claves("gravedad_efectiva energia_solido_rodante conveccion_termica "
                 "oscilaciones_piston_gas atwood_con_inercia_polea"),
    "k": _claves("oscilador_amortiguado oscilador_forzado_estacionario masa_reducida_y_dos_cuerpos "
                 "choque_con_muelle_1d"),
    "A": _claves("oscilaciones_piston_gas condensador_multicapa_dielectrics "
                 "solenoide_amb_espira_giratoria_acoblament energia_enlace_desde_ame"),
    "gamma": _claves("oscilaciones_piston_gas ciclos_termicos_avanzados"),
    "V": _claves("gas_ideal_estado"),
    "n": _claves("equiparticion_energia_gas proceso_termodinamico ciclo_carnot variacion_entropia_gas_ideal "
                 "velocitat_deriva_densitat_corrent"),
    "r": _claves("radiacion_stefan_boltzmann ciclo_otto"),
    "T": _claves("gas_ideal_estado equiparticion_energia_gas distribucion_maxwell_boltzmann_velocidades "
                 "distribucion_maxwell_boltzmann_energias niveles_poblacion_boltzmann ley_desplazamiento_wien"),
    "T1": _claves("variacion_entropia_gas_ideal"),
    "T2": _claves("variacion_entropia_gas_ideal"),
    "Ta": _claves("ciclo_otto"),
    "Tc": _claves("ciclo_otto"),
    "p": _claves("gas_ideal_estado"),
    "p1": _claves("proceso_termodinamico"),
    "V1": _claves("proceso_termodinamico"),
    "V2": _claves("proceso_termodinamico"),
    "S": _claves("conduccion_termica_fourier conveccion_termica"),
}


def _numeros(valor: Any) -> Iterator[float]:
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        yield valor
    elif isinstance(valor, (list, tuple)):
        for v in valor:
            yield from _numeros(v)


def no_admite_signo(clave: str, operacion: str) -> bool:
    if clave in SOLO_EN:
        return operacion in SOLO_EN[clave]
    return clave in NO_NEGATIVAS and not (clave in CON_SIGNO_EN and operacion in CON_SIGNO_EN[clave])


#: (μ estático, μ cinético) que se comprueban juntos
_PARES_ROZAMIENTO = (("coeficiente_rozamiento_estatico", "coeficiente_rozamiento_cinetico"), ("mu_s", "mu_k"),
                     ("mu_e", "mu_c"), ("mu_e", "mu_k"))


#: claves en las que el infinito significa algo: superficie plana u objeto en el infinito
_ADMITEN_INFINITO = _claves("radios_m radio_curvatura_m radio_curvatura_R_m distancia_objeto_m s_objeto_m s "
                            "R1_m R2_m")


def _revisar_finitos(clave: str, valor: Any) -> None:
    """``nan`` se rechaza siempre; el infinito, salvo en las claves en que tiene sentido. A cualquier profundidad."""
    pila = [valor]
    while pila:
        v = pila.pop()
        if isinstance(v, str):
            if v.strip().lstrip("+-").lower() not in ("nan", "inf", "infinity"):
                continue
            v = float(v)
        if isinstance(v, float) and (v != v or (v in (float("inf"), float("-inf"))
                                                and clave not in _ADMITEN_INFINITO)):
            raise error("BAD_INPUT", f"«{clave}» debe ser finito (se recibió {v}).")
        if isinstance(v, (list, tuple)):
            pila.extend(v)
        elif isinstance(v, dict):
            pila.extend(v.values())


def rechazar_no_fisicos(entrada: dict[str, Any], operacion: str) -> None:
    for clave, valor in entrada.items():
        _revisar_finitos(clave, valor)
    for clave, valor in entrada.items():
        if no_admite_signo(clave, operacion):
            for x in _numeros(valor):
                if x < 0:
                    raise error("DOMAIN", f"«{clave}» no puede ser negativa (se recibió {x:g}).")
    for estatico, cinetico in _PARES_ROZAMIENTO:
        if estatico in entrada and cinetico in entrada:
            if any(c > e for e, c in zip(_numeros(entrada[estatico]), _numeros(entrada[cinetico]))):
                raise error("DOMAIN", f"«{cinetico}» no puede superar a «{estatico}» (μ cinético ≤ μ estático).")


# -- más deprisa que la luz ------------------------------------------------------------------------------------------------
_C = 299792458.0
#: velocidades de algo material; las de fase, de una onda o angulares pueden pasar de c o no se miden en m/s
_ES_VELOCIDAD = re.compile(r"(?:v\d?|v0|v_\w+|v\d_\w+|velocidad\w*|velocitat\w*|velocidades\w*|rapidez\w*)$")
_NO_MATERIAL = re.compile(r"luz|llum|fase|grupo|prop|onda|sonido|areolar|angular|barrera|fraccion|desfase|_ev$|_V$|_[km]m_s$|_K$")
#: ahí la letra v es otra cosa (un número cuántico, una tensión, un vector sin unidades) o la velocidad es la de una onda
_OTRA_COSA = _claves("energia_densitat_i_forca_condensador integrador_edo_convergencia calculadora_camps_curvilinis_i_vectors descomposicio_vectorial_i_projeccio "
                     "incidencia_normal_dielectric_reflexio_transmissio calculadora_schrodinger_pou_i_tunel")


def rechazar_mas_rapido_que_la_luz(valores: dict[str, Any], operacion: str, clasicas: bool = False) -> tuple[str, ...]:
    """Las fórmulas clásicas dan velocidades sin tope: por encima de c el resultado no puede ser.

    ``clasicas``: el ejercicio pide a propósito la cuenta sin relatividad (``convenciones={"velocidades": "clasicas"}``);
    entonces se hace y se devuelve el aviso.
    """
    if operacion in _OTRA_COSA or operacion.startswith("niveles_moleculares"):
        return ()
    for clave, valor in valores.items():
        electron = operacion == "banda_parabolica_dos" and clave == "velocidad_grupo_m_s"      # la del electrón en el cristal
        if not electron and (not _ES_VELOCIDAD.match(clave) or _NO_MATERIAL.search(clave)):
            continue
        for x in _numeros(valor):
            if _C * (1 + 1e-9) < abs(x) < float("inf"):      # infinito: «no hay velocidad máxima», en un peralte
                if clasicas:
                    return (f"Cuenta clásica, porque se ha pedido así: hay una velocidad de {x:.3g} m/s, mayor que la de la luz, y eso no puede ser. Con relatividad sale otra cosa.",)
                raise error("DOMAIN", f"sale o se da una velocidad de {x:.3g} m/s, mayor que la de la luz: la fórmula clásica no vale ahí, hace falta relatividad.")
    return ()
