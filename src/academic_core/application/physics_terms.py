# SPDX-License-Identifier: MIT
"""Los datos y resultados de Física como se leen: «masa_proyectil_kg» es «Masa del proyectil», en kg.

El motor nombra sus datos con identificadores (en castellano, catalán o solo un símbolo). Aquí se traducen; la unidad sale del
sufijo o, en los símbolos sueltos, de la tabla. Lo que no esté en ninguna tabla se enseña tal cual, sin inventar unidad.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache

from academic_core.application.physics_wording import well_said
from academic_core.domain.circuits.physics.formulas_expresiones import EXPRESIONES
from academic_core.domain.circuits.physics.formulas_por_tema import TIEMPOS, signo, temas
from academic_core.domain.circuits.physics.unidades import SUFIJOS as UNITS
from academic_core.domain.circuits.physics.unidades import partir_clave

#: Símbolos sueltos: «nombre|unidad». Vale en todas las operaciones salvo que ``_AT`` diga otra cosa.
_SHORT = """
R Radio|m;m Masa|kg;c Velocidad de la luz|m/s;n Índice de refracción|;L Longitud|m;g Gravedad|m/s²;I Corriente|A;a Coeficiente|;t Tiempo|s;v Velocidad|m/s;r Distancia|m;M Masa|kg;l Longitud|m;v0 Velocidad inicial|m/s;R1 Radio interior|m;R2 Radio exterior|m;R3 Radio exterior de la corteza|m
T Temperatura|K;temperatura_k Temperatura|K;B Campo magnético|T;n1 Índice del medio 1|;n2 Índice del medio 2|;n0 Índice del medio exterior|;frecuencia Frecuencia|Hz;h Altura|m;b Coeficiente|;q Carga|C;N Número de espiras|;k Constante elástica|N/m;mu Coeficiente de rozamiento|;omega Velocidad angular|rad/s;m1 Masa 1|kg;m2 Masa 2|kg
A Área|m²;area Área|m²;mu_r Permeabilidad relativa|;epsilon_r Permitividad relativa|;eps_r Permitividad relativa|;eps_r1 Permitividad relativa 1|;eps_r2 Permitividad relativa 2|;x0 Posición inicial|m;y0 Altura inicial|m;T_C Temperatura|°C;Q Carga|C;fem Fuerza electromotriz|V;E0 Amplitud del campo eléctrico|V/m;H0 Amplitud del campo magnético|A/m;B0 Amplitud del campo magnético|T
x Posición|m;F Fuerza|N;E Campo eléctrico|V/m;d Distancia|m;grados_libertad Grados de libertad|;V1 Volumen inicial|m³;V2 Volumen final|m³;gamma Coeficiente adiabático|;z Posición en el eje|m;N1 Espiras de la bobina 1|;N2 Espiras de la bobina 2|;k_vec Vector de onda|rad/m;potencia_media Potencia media|W/m²;Z Número atómico|;v1i Velocidad inicial 1|m/s;v2i Velocidad inicial 2|m/s
e Coeficiente de restitución|;S Superficie|m²;conductividad Conductividad térmica|W/(m·K);emisividad Emisividad|;V Volumen|m³;U0 Energía del pozo|J;punto Punto|m;distancia Distancia|m;V0 Tensión inicial|V;kappa Constante dieléctrica|;radi Radio|m;r_int Resistencia interna|Ω;E1 Campo eléctrico 1|V/m;E2 Campo eléctrico 2|V/m;I1 Corriente 1|A;I2 Corriente 2|A
theta_1 Ángulo inicial|rad;theta_2 Ángulo final|rad;punto_evaluacion Punto|m;normal Normal a la superficie|;nx Número cuántico nx|;ny Número cuántico ny|;nz Número cuántico nz|;p Presión|Pa;p1 Presión inicial|Pa;p2 Presión final|Pa;T1 Temperatura inicial|K;T2 Temperatura final|K;T0 Temperatura de referencia|K;C Capacidad|F
r_prime Posición en el sistema móvil|m;v_rel Velocidad en el sistema móvil|m/s;a_rel Aceleración en el sistema móvil|m/s²;v_a Velocidad del origen|m/s;a_a Aceleración del origen|m/s²;d2r_dt2 Aceleración de r|m/s²;d2phi_dt2 Aceleración de φ|rad/s²;dr_dt Velocidad de r|m/s;dphi_dt Velocidad de φ|rad/s;phi Ángulo φ|rad;fuerzas Fuerzas|N;R_T Radio de la Tierra|m;g0 Gravedad en la superficie|m/s²
v_inicial Velocidad inicial|m/s;v_final Velocidad final|m/s;delta_t Duración|s;omega1 Velocidad angular inicial|rad/s;t1 Instante inicial|s;t2 Instante final|s;a0 Aceleración máxima|m/s²;F0 Amplitud de la fuerza|N;delta_a Error de a|;delta_b Error de b|;m_particula Masa de la partícula|kg;omega_z Velocidad angular|rad/s;r_CM Posición del centro de masas|m;v_CM Velocidad del centro de masas|m/s
I_CM Momento de inercia en el centro|kg·m²;M_anillo Masa del anillo|kg;M_radio Masa de cada radio|kg;N_radios Número de radios|;v_xi Velocidad inicial en x|m/s;v_yi Velocidad inicial en y|m/s;V0_x Velocidad del cuerpo pesado|m/s;C_A Capacidad calorífica de A|J/K;C_B Capacidad calorífica de B|J/K;T_A Temperatura de A|°C;T_B Temperatura de B|°C;delta_T Salto de temperatura|K
espesor Espesor|m;densidad_fluido Densidad del fluido|kg/m³;calor_especifico_fluido Calor específico del fluido|J/(kg·K);T_inicial Temperatura inicial|°C;T_exterior Temperatura exterior|°C;T_0 Temperatura exterior|°C;razon_expansion Relación de volúmenes V₂/V₁|;expansion_libre Expansión libre|;ancho Anchura del río|m;v_rio Velocidad del río|m/s;v_barca Velocidad de la barca|m/s;en_kmh Velocidades en km/h|
cilindro_vertical Cilindro vertical|;mu_e Rozamiento estático|;energia_J Energía|J;theta0_grados Ángulo inicial|°;rpm Vueltas por minuto|rpm;Va Volumen máximo|m³;Pa Presión inicial|Pa;Ta Temperatura inicial|K;Tc Temperatura máxima|K;rho_0 Densidad en el suelo|kg/m³;g1 Degeneración del nivel 1|;g2 Degeneración del nivel 2|
M_persona Masa de la persona|kg;L_persona Altura a la que está la persona|m;M_polea Masa de la polea|kg;vector Vector|;posicion Punto|;radio Radio|m;Q_total Carga total|C;E_max Campo de ruptura|V/m;d0 Separación inicial|m;d_final Separación final|m;capacidades_uF Capacidades|µF;V_total Tensión total|V;C1_uF Capacidad 1|µF;C2_uF Capacidad 2|µF;Q1_uC Carga 1|µC;Q2_uC Carga 2|µC
polaridad_invertida Conectados al revés|;C0_pF Capacidad sin dieléctrico|pF;C_medida_pF Capacidad medida|pF;C_mitad_pF Capacidad con el depósito a la mitad|pF;rho0 Resistividad a T₀|Ω·m;R_carrega Resistencia de carga|Ω;capacitat_Ah Capacidad de la batería|A·h;resistencies Resistencias|Ω;Rg Resistencia del galvanómetro|Ω;Ifs Corriente a fondo de escala|A;escala_max Escala que se quiere|
v_vec Velocidad|m/s;B_vec Campo magnético|T;v_particula Velocidad de la partícula|m/s;x1 Longitud de las placas|m;x2 Distancia a la pantalla|m;Delta_V Tensión de aceleración|V;Delta_V_gap Tensión entre las D|V;dl_vec Elemento de corriente|m;r_vec Vector hasta el punto|m;helmholtz Par de Helmholtz|;B_total Campo total|T;R_regio Radio de la región|m;dB_dt Variación del campo|T/s;Km Permeabilidad relativa|
r1 Radio interior|m;r2 Radio exterior|m;R_placa Radio de las placas|m;permitividad_relativa Permitividad relativa|;permeabilidad_relativa Permeabilidad relativa|;massa_kg Masa|kg;radi_espira_m Radio de la espira|m;E_rms Campo eléctrico eficaz|V/m;d1 Espesor 1|m;d2 Espesor 2|m;gruix Grosor de la capa exterior|m;sigma Conductividad|S/m;sigma1 Conductividad 1|S/m;sigma2 Conductividad 2|S/m
Q1 Carga de la esfera|C;Q2 Carga de la corteza|C;I0 Corriente inicial|A;T_fwhm Anchura a media altura|s;T_fwhm_s Anchura a media altura|s;f_rep Frecuencia de repetición|Hz;f_rep_hz Frecuencia de repetición|Hz;u_p Dirección de propagación|;u_e Dirección de E|;sensors_pos Posición de los sensores|m;E_inc_pic Pico del campo incidente|V/m;E_in_V Señal incidente|V;fwhm_en_camp Anchura medida en el campo|
u_min_J Energía mínima detectable|J;rho_target Reflectancia del blanco|;Ex E en x|V/m;Ey E en y|V/m;Ez E en z|V/m;Hx H en x|A/m;Hy H en y|A/m;Hz H en z|A/m;Ex_re E en x, parte real|V/m;Ex_im E en x, parte imaginaria|V/m;Ey_re E en y, parte real|V/m;Ey_im E en y, parte imaginaria|V/m;Ez_re E en z, parte real|V/m;Ez_im E en z, parte imaginaria|V/m;k_y Componente y del vector de onda|rad/m;kx Vector de onda en x|rad/m;ky Vector de onda en y|rad/m;kz Vector de onda en z|rad/m
dir_E Dirección de E|;dir_H Dirección de H|;normal_superficie Normal a la superficie|;H1 Campo H en el medio 1|A/m;H2 Campo H en el medio 2|A/m;D1 Campo D en el medio 1|C/m²;D2 Campo D en el medio 2|C/m²;B1 Campo B en el medio 1|T;B2 Campo B en el medio 2|T;B1_T Campo B en el medio 1|T;B2_T Campo B en el medio 2|T;diametro_apertura Diámetro de la abertura|m;distancia_L Distancia|m
superficie_flujo Superficie|;envolvente Forma del pulso|;phi_0 Fase inicial|rad;theta_deg Ángulo|°;theta_grados Ángulo|°;alpha_grados Ángulo del plano|°;alpha_deg Ángulo|°;alpha_i_deg Ángulo de incidencia|°;theta0_deg Ángulo de lanzamiento|°;h_W_m2K Coeficiente de convección|W/(m²·K);k_W_mK Conductividad térmica|W/(m·K);NA Apertura numérica|;G Constante de gravitación|N·m²/kg²;zeta Amortiguamiento relativo|
J_inicial Nivel de rotación J inicial|;tiempos_s Tiempos|s;puntos_H_B Puntos (H, B)|A/m, T;puntos_tension_deformacion Puntos (deformación, tensión)|–, Pa;iniciales Núcleos iniciales (A, Z)|;finales Núcleos finales (A, Z)|;nr Número cuántico radial|;j1 Momento angular j₁|;j2 Momento angular j₂|;n_principal Número cuántico principal|;modo_m Modo en x|;modo_n Modo en y|;orden_m Orden|
modo_angular Orden angular|;modo_radial Orden radial|;alpha Coeficiente de temperatura|1/K;beta Velocidad relativa v/c|;M_mol Masa molar|kg/mol;coeficientes Coeficientes del potencial|;coeficientes_U Coeficientes de U(x)|;coeficientes_posicion Coeficientes de x(t)|;perfil Perfil|;elementos Elementos|;elementos_opticos Elementos|;camp Campo|;posicio Punto|;u Vector de referencia|;particulas Partículas|;cargas Cargas|
corrientes_entrada Corrientes que entran|;corrientes_salida Corrientes que salen|;fuerzas_conocidas_N Fuerzas conocidas|N;direcciones Direcciones de las fuerzas que se buscan|;R_circuit Resistencia del circuito|Ω;N_total Número de partículas|;theta1_deg Ángulo 1|°;theta2_deg Ángulo 2|°;angle_deg Ángulo girado|°;v_min Velocidad mínima|m/s;v_max Velocidad máxima|m/s;M1 Masa 1|kg;RL Resistencia de carga|Ω;Vin Tensión de entrada|V
r_inicial Posición inicial|m;r_final Posición final|m;Omega Número de microestados|;H Altura|m;js Densidad de corriente superficial|A/m;lambda Densidad lineal de carga|C/m;amplada_w Anchura|m;gruix_t Grosor|m;B_app Campo aplicado|T;mu_atom Momento magnético atómico|A·m²;n_atom Átomos por volumen|1/m³;volum Volumen|m³;R_ref Distancia de referencia|m;J Momento angular J|;factor_g Factor g de Landé|
I_max_1m Intensidad máxima a 1 m|W/m²;indice_politropico Índice politrópico|;exponente_politropico_m Índice politrópico|;factor_inercia_beta Factor de inercia I/(M·R²)|;torque_N_m Momento de torsión|N·m;F_N Fuerza en el extremo|N;c_m Distancia al eje neutro|m;I_m4 Momento de área|m⁴;G_Pa Módulo de corte|Pa;E_Pa Módulo de Young|Pa;k_1_s Constante de decaimiento|1/s;masas Masas|kg, m;punto_eval Punto|m
capas Capas|;capes Capas|;cuerpos Cuerpos|;terminos Términos|;segmentos Varillas|;mismo_sentido Corrientes en el mismo sentido|;num_espiras_N Número de espiras|;n1_inicial Nivel inicial|;orden_total_N Nivel N|;periodo_s Periodo|s;p0_Pa Presión del ambiente|Pa;T0_K Temperatura del ambiente|K;p_Pa Presión|Pa;T_K Temperatura|K;en_kelvin Temperaturas en kelvin|;theta_i Ángulo de incidencia|°
"""
SHORT: dict[str, tuple[str, str]] = {}
for _line in _SHORT.strip().splitlines():
    for _part in _line.split(";"):
        _key, _rest = _part.split(" ", 1)
        _name, _unit = _rest.split("|")
        SHORT[_key] = (_name, _unit)

#: El mismo símbolo, otra cosa: «operación clave nombre|unidad».
_AT = """
calculadora_medis_amb_perdues_general n_r Parte real del índice n′|
calculadora_medis_amb_perdues_general n_i Parte imaginaria del índice n″|
calculadora_medis_amb_perdues_general ratio_reflejada_con_rebotes Parte que se refleja, con rebotes|
calculadora_medis_amb_perdues_general ratio_transmitida_con_rebotes Parte que pasa, con rebotes|
calculadora_medis_amb_perdues_general ratio_absorbida_con_rebotes Parte que se absorbe, con rebotes|
calculadora_medis_amb_perdues_general suma_balance_potencias Suma de las tres partes, en una pasada|
aleta_e_intercambiador_cruzado efectividad Efectividad, con la fórmula ajustada|
aleta_e_intercambiador_cruzado efectividad_exacta Efectividad, con la serie exacta|
inversio_parametres_ona_plana_i_potencia campo_por_a Campo que multiplica a la incógnita a|
inversio_parametres_ona_plana_i_potencia direccion_por_c Dirección que multiplica a la incógnita c|
ona_plana_condicions_contorn_fase_i_polaritzacio campo_por_A Campo que multiplica a la incógnita A|
calculadora_moviment_circular_mcu_mcua theta0_deg Ángulo inicial|°
analisis_datos_discretos_1d t Tiempos|s
analisis_datos_discretos_1d x Posiciones|m
integrar_aceleracion_1d alpha Ritmo α de a = α·t (o aceleración constante)|m/s³
componentes_intrinsecas a Aceleración|m/s²
movimiento_relativo_rotatorio alpha Aceleración angular|rad/s²
cinematica_polar r Distancia al origen|m
friccion_viscosa_1d b Coeficiente de frenado|kg/s
oscilador_amortiguado b Coeficiente de frenado|kg/s
oscilador_forzado_estacionario b Coeficiente de frenado|kg/s
oscilador_forzado_estacionario omega Pulsación de la fuerza|rad/s
trabajo_y_potencia cx2 Coeficiente de t² en x|m/s²
trabajo_y_potencia cx1 Coeficiente de t en x|m/s
trabajo_y_potencia cy2 Coeficiente de t² en y|m/s²
trabajo_y_potencia cy1 Coeficiente de t en y|m/s
trabajo_circulacion_poligonal a Lado a|m
trabajo_circulacion_poligonal c Coeficiente c de la fuerza|
analisis_pozo_potencial_1d E Energía mecánica|J
propagacion_errores a Valor a|
propagacion_errores b Valor b|
propagacion_errores n Exponente|
masa_reducida_y_dos_cuerpos delta Compresión inicial del muelle|m
masa_reducida_y_dos_cuerpos R Distancia entre los cuerpos|m
centro_masas_barra_no_uniforme k Pendiente k de λ = λ₀(1 + k·x)|1/m
talud_cilindrico_despegue r Radio del talud|m
radiacion_stefan_boltzmann r Radio del cilindro|m
radiacion_stefan_boltzmann l Longitud del cilindro|m
ciclo_otto r Relación de compresión|
ciclo_carnot T_H Temperatura del foco caliente|K
radiacion_stefan_boltzmann T_H Temperatura del cuerpo caliente|°C
conveccion_termica T_H Temperatura de la superficie|°C
conveccion_termica T_0 Temperatura del fluido|°C
calculadora_ona_mecanica_corda amplitud_A_m Amplitud|m
cuerpos_en_el_plano masas Masas|
cuerpos_en_el_plano punto_inicial Punto de salida|m
cuerpos_en_el_plano masa_prueba_kg Masa de lo que se mueve|kg
cuerpos_en_el_plano carga_prueba_C Carga que se pone en el punto|C
cuerpos_en_el_plano velocidad_inicial_m_s Rapidez al salir|m/s
cuerpos_en_el_plano posicion_desconocida Dónde está la carga que falta|m
cuerpos_en_el_plano componente_nula Componente del campo que vale cero|
cuerpos_en_el_plano campo_electrico_vector_N_C Campo eléctrico en el punto|N/C
cuerpos_en_el_plano gravedad_vector_m_s2 Campo gravitatorio en el punto|m/s²
cuerpos_en_el_plano gravedad_modulo_m_s2 Módulo del campo gravitatorio|m/s²
cuerpos_en_el_plano fuerza_vector_N Fuerza sobre lo que se pone|N
cuerpos_en_el_plano fuerza_modulo_N Módulo de la fuerza|N
cuerpos_en_el_plano energia_potencial_J Energía potencial en el punto|J
cuerpos_en_el_plano trabajo_del_campo_J Trabajo que hace el campo|J
cuerpos_en_el_plano velocidad_al_llegar_m_s Rapidez al llegar|m/s
cuerpos_en_el_plano punto_de_equilibrio_m Punto donde se compensan|m
cuerpos_en_el_plano distancia_al_primero_m Distancia al primero|m
cuerpos_en_el_plano distancia_al_segundo_m Distancia al segundo|m
cuerpos_en_el_plano carga_desconocida_C Carga que falta|C
cuerpos_en_el_plano distancia_maxima_m Distancia máxima|m
cuerpos_en_el_plano distancia_al_salir_m Distancia al salir|m
cuerpos_en_el_plano velocidad_para_no_volver_m_s Rapidez para no volver|m/s
ecuacion_de_onda ecuacion_de_la_onda Ecuación de la onda|
ecuacion_de_onda x0_m Punto del que se sabe algo|m
ecuacion_de_onda t0_s Instante en que se sabe|s
ecuacion_de_onda elongacion_0_m Elongación en ese punto|m
ecuacion_de_onda se_mueve Ese punto se mueve|
forca_lorentz_particula_i_fil paso_de_la_helice_m Lo que avanza en cada vuelta|m
forca_lorentz_particula_i_fil m_kg Masa|kg
forca_lorentz_particula_i_fil E_vec Campo eléctrico|V/m
ecuacion_de_onda ecuacion Ecuación, y =|
ecuacion_de_onda unidad_y La elongación va en|
ecuacion_de_onda unidad_x La posición va en|
ecuacion_de_onda unidad_t El tiempo va en|
ecuacion_de_onda sentido_de_la_onda Hacia dónde va|
ecuacion_de_onda separacion_m Separación entre dos puntos|m
ecuacion_de_onda intervalo_s Tiempo entre dos instantes|s
ecuacion_de_onda desfase_pedido_rad Diferencia de fase dada|rad
ecuacion_de_onda desfase_entre_dos_puntos_rad Diferencia de fase entre esos dos puntos|rad
ecuacion_de_onda desfase_entre_dos_instantes_rad Diferencia de fase entre esos dos instantes|rad
ecuacion_de_onda separacion_de_ese_desfase_m Distancia entre dos puntos con esa diferencia|m
ecuacion_de_onda x_posicion_m Punto que se pide|m
ecuacion_de_onda t_tiempo_s Instante que se pide|s
ecuacion_de_onda elongacion_y_m Elongación en el punto pedido|m
ecuacion_de_onda velocidad_transversal_m_s Velocidad del punto pedido|m/s
ecuacion_de_onda aceleracion_transversal_m_s2 Aceleración del punto pedido|m/s²
ecuacion_de_onda velocidad_transversal_maxima_m_s Velocidad máxima de un punto|m/s
ecuacion_de_onda aceleracion_transversal_maxima_m_s2 Aceleración máxima de un punto|m/s²
membrana_circular_modos densidad_superficial_kg_m2 Densidad superficial|kg/m²
membrana_rectangular_modos densidad_superficial_kg_m2 Densidad superficial|kg/m²
momento_inercia_geometrias a Lado a|m
momento_inercia_geometrias b Lado b|m
elasticidad_deformacion N Fuerza que estira|N
escalfament_termic_pols_electromagnetic altura_H_m Altura del cilindro|m
niveles_moleculares_rotovibracionales v_inicial Nivel de vibración inicial|
adaptacio_galvanometre_amperimetre_voltimetre escala_max Escala que se quiere (en A o en V)|
calculadora_electrostatica_continua_simetries rho_0 Densidad de carga ρ₀|C/m³
ciclo_carnot T_C Temperatura del foco frío|K
equiparticion_energia_gas n Cantidad de gas|mol
gas_ideal_estado n Cantidad de gas|mol
proceso_termodinamico n Cantidad de gas|mol
ciclo_carnot n Cantidad de gas|mol
variacion_entropia_gas_ideal n Cantidad de gas|mol
entropia_boltzmann n Cantidad de gas|mol
entropia_boltzmann N Número de partículas|
entropia_boltzmann n1 Partículas en el estado 1|
transitori_circuit_rl_i_superconductivitat n Número de cuantos|
niveles_poblacion_boltzmann N1 Partículas en el nivel 1|
atmosfera_barometrica_distribucion T Temperatura|°C
atmosfera_barometrica_distribucion z Altura|m
resistencia_geometria_temperatura T Temperatura|°C
resistencia_geometria_temperatura T0 Temperatura de referencia|°C
distribucion_maxwell_boltzmann_energias U0 Barrera de energía|eV
conveccion_termica h Coeficiente de convección|W/(m²·K)
conveccion_termica S Superficie|m²
rodadura_billar h Altura del golpe sobre el centro|m
oscilaciones_piston_gas h Altura de la columna de gas|m
velocitat_deriva_densitat_corrent n Electrones por volumen|1/m³
magnetisme_materia_susceptibilitat_curie n Espiras por metro|1/m
magnetisme_materia_susceptibilitat_curie T Temperatura|K
densitat_volum_no_uniforme_esfera_cilindre n Exponente n de ρ = a·rⁿ|
densitat_volum_no_uniforme_esfera_cilindre a Constante a de ρ = a·rⁿ|
espira_poligonal_regular_biot_savart n Número de lados|
radar_pulsat_abast_atenuacio_i_ambiguitat n Índice de refracción|
moment_dipolar_magnetic_i_efecte_hall n Portadores por volumen|1/m³
camp_fil_rectilini_i_espira_poligonal theta1_deg Ángulo a un extremo (negativo a un lado)|°
camp_fil_rectilini_i_espira_poligonal theta2_deg Ángulo al otro extremo|°
camp_fil_rectilini_i_espira_poligonal N Número de lados|
camp_fil_rectilini_i_espira_poligonal L Lado|m
camp_fil_rectilini_i_espira_poligonal R Distancia al hilo|m
transitori_circuit_rc_carrega_descarrega R Resistencia|Ω
transitori_circuit_rl_i_superconductivitat R Resistencia|Ω
transitori_circuit_rl_i_superconductivitat L Autoinducción|H
energia_densitat_magnetica_inductor L Autoinducción|H
fem_moviment_vareta_rails_frenat R Resistencia|Ω
fem_moviment_vareta_rails_frenat l Longitud de la varilla|m
associacio_resistencies_xarxes R1 Resistencia 1|Ω
associacio_resistencies_xarxes R2 Resistencia 2|Ω
associacio_resistencies_xarxes V Tensión|V
lleis_kirchhoff_malles_nusos R1 Resistencia 1|Ω
lleis_kirchhoff_malles_nusos R2 Resistencia 2|Ω
lleis_kirchhoff_malles_nusos R3 Resistencia 3|Ω
lleis_kirchhoff_malles_nusos E1 Fuente 1|V
lleis_kirchhoff_malles_nusos E2 Fuente 2|V
lleis_kirchhoff_malles_nusos E3 Fuente 3|V
rotacion_radio_variable R1 Radio inicial|m
rotacion_radio_variable R2 Radio final|m
equilibri_conductors_esferics_connectats R1 Radio de la esfera 1|m
equilibri_conductors_esferics_connectats R2 Radio de la esfera 2|m
esferes_conductores_closca_connexio_terra R1 Radio de la esfera|m
esferes_conductores_closca_connexio_terra R2 Radio interior de la corteza|m
conductor_bimetal_lic_coaxial_paral_lel R1 Radio del núcleo|m
vector_poynting_i_intensitat I Intensidad|W/m²
cristalografia_reticular h Índice de Miller h|
cristalografia_reticular k Índice de Miller k|
cristalografia_reticular l Índice de Miller l|
operadores_momento_angular l Número cuántico l|
operadores_momento_angular m Número cuántico m|
rotor_rigido_energetico l Número cuántico l|
esperanzas_hidrogenoides l Número cuántico l|
esperanzas_hidrogenoides n Número cuántico n|
oscilador_3d_isotropo l Número cuántico l|
degeneracion_sistema_cuantico l Número cuántico l|
oscilador_cuantico_armonico n Nivel n|
operadores_escalera_armonico n Nivel n|
niveles_atomicos_hidrogenoides n1 Nivel inferior|
niveles_atomicos_hidrogenoides n2 Nivel superior|
calculadora_fisica_nuclear_i_particules n1 Nivel inferior|
calculadora_fisica_nuclear_i_particules n2 Nivel superior|
energia_enlace_desde_ame A Número másico|
batidos_ondas A Amplitud|
oscilador_armonico_simple A Amplitud|m
transferencia x Posición|m
condensador_amb_placa_conductora_intermitja x Penetración de la placa|m
potencial_lennard_jones U0 Profundidad del pozo|J
potencial_lennard_jones x0 Distancia de equilibrio|m
potencial_lennard_jones x Distancia|m
energia_densitat_i_forca_condensador v0 Tensión inicial|V
integrador_edo_convergencia x0 Valor inicial|
integrador_edo_convergencia v0 Velocidad inicial|
integrador_edo_convergencia n_pasos Número de pasos|
descomposicio_vectorial_i_projeccio v Vector que se descompone|
calculadora_camps_curvilinis_i_vectors v Vector que se descompone|
dipol_electric_eixos a Media separación|m
cable_coaxial_energia_magnetica_densitat a Radio del conductor interior|m
cable_coaxial_energia_magnetica_densitat b Radio del conductor exterior|m
cable_coaxial_poynting_dissipacio a Radio interior|m
cable_coaxial_poynting_dissipacio b Radio exterior|m
llei_ampere_geometries_simetriques a Radio interior del toroide|m
llei_ampere_geometries_simetriques b Radio exterior del toroide|m
autoinduccio_geometries_canoniques a Radio interior del toroide|m
autoinduccio_geometries_canoniques b Radio exterior del toroide|m
cilindre_corrent_azimutal_faraday_poynting a Ritmo de la corriente|
distribucio_lineal_no_uniforme_arc_varetes a Amplitud de λ|C/m
calculadora_distribucio_lineal_general a Amplitud de λ|C/m
calculadora_distribucio_lineal_general omega Factor de θ en λ(θ)|
calculadora_distribucio_lineal_general x Distancia en el eje|m
operadors_diferencials_maxwell a Coeficiente a|
operadors_diferencials_maxwell c Coeficiente c|
potencial_polinomic_i_flux_cub a Lado del cubo|m
potencial_polinomic_i_flux_cub alpha Coeficiente α|
potencial_polinomic_i_flux_cub beta Coeficiente β|
potencial_polinomic_i_flux_cub gamma Coeficiente γ|
fil_indefinit_espira_rectangular_forca_i_fem a Distancia al hilo|m
fil_indefinit_espira_rectangular_forca_i_fem b Anchura de la espira|m
fil_indefinit_espira_rectangular_forca_i_fem c Altura de la espira|m
calculadora_magnetostatica_corrents_general a Distancia al hilo|m
calculadora_magnetostatica_corrents_general b Anchura de la espira|m
calculadora_magnetostatica_corrents_general c Altura de la espira|m
calculadora_electromagnetisme_canonico_pau mode Modo|
navier_stokes_canal_2d nx Celdas a lo largo|
navier_stokes_canal_2d ny Celdas a lo ancho|
calculadora_cinematica_mru_mrua_parabolico a Aceleración|m/s²
calculadora_cinematica_general_3d alpha Coeficiente α de a = α·tⁿ|
ona_electromagnetica_propagacio_arbitraria omega Pulsación|rad/s
condensador_multicapa_dielectrics V Tensión|V
conductor_bimetal_lic_coaxial_paral_lel l Longitud|m
potencial_distribucions_continues_canoniques V0 Potencial en el plano|V
potencial_distribucions_continues_canoniques sigma Densidad superficial de carga|C/m²
potencial_distribucions_continues_canoniques lambda Densidad lineal de carga|C/m
gravedad_efectiva h Altura|m
numeros_adimensionales h_W_m2K Coeficiente de convección|W/(m²·K)
multiples_reflexions_slab_dielectric n1 Índice de la lámina|
calculadora_medis_estratificats_slabs n1 Índice de la lámina|
calculadora_medis_estratificats_slabs n2 Índice del último medio|
conversio_temporal_fasorial_i_poynting amplitud Amplitud|V/m
conversio_temporal_fasorial_i_poynting fase Fase|rad
balance_volumen_control_abierto trabajo_producido_W Trabajo producido|W
aberraciones_seidel_aplicacion W040_esferica_lambdas Esférica W040|λ
aberraciones_seidel_aplicacion W131_coma_lambdas Coma W131|λ
aberraciones_seidel_aplicacion W222_astigmatismo_lambdas Astigmatismo W222|λ
aberraciones_seidel_aplicacion W220_curvatura_campo_lambdas Curvatura de campo W220|λ
aberraciones_seidel_aplicacion W311_distorsion_lambdas Distorsión W311|λ
niveles_moleculares_acoplados v_inicial Nivel de vibración inicial|
niveles_moleculares_anarmonicos v_inicial Nivel de vibración inicial|
niveles_moleculares_distorsion_centrifuga v_inicial Nivel de vibración inicial|
niveles_moleculares_orden_superior v_inicial Nivel de vibración inicial|
niveles_moleculares_tercer_orden v_inicial Nivel de vibración inicial|
niveles_moleculares_cuarto_orden v_inicial Nivel de vibración inicial|
niveles_moleculares_quinto_orden v_inicial Nivel de vibración inicial|
niveles_moleculares_sexto_orden v_inicial Nivel de vibración inicial|
niveles_moleculares_dunham_completo v_inicial Nivel de vibración inicial|
"""
AT: dict[tuple[str, str], tuple[str, str]] = {}
for _line in _AT.strip().splitlines():
    _op, _key, _rest = _line.split(" ", 2)
    _name, _unit = _rest.rsplit("|", 1)
    AT[(_op, _key)] = (_name, _unit)

#: palabra del identificador → como se escribe. Lo que ya está bien escrito no aparece.
_WORDS = """
absorbit:absorbido absorcion:absorción acceleracio:aceleración aceleracion:aceleración aceptacion:aceptación acoblament:acoplamiento acustica:acústica acustico:acústico adiabatica:adiabática adiabatico:adiabático aigua:agua aillat:aislado alfa:α alpha:α alçada:altura amperimetre:amperímetro angular:angular angulo:ángulo angulos:ángulos ap:aparente apoapsis:apoapsis area:área aria:área armonico:armónico armonicos:armónicos arribada:llegada asintotica:asintótica atenuacion:atenuación atomica:atómica atomos:átomos atraccio:atracción atraccion:atracción autoinduccio:autoinducción autoinduccion:autoinducción
bandgap:banda_prohibida barrera:barrera beta:β bohr:Bohr boltzmann:Boltzmann branques:ramas brewster:Brewster buit:vacío caida:caída caiguda:caída calorifica:calorífica camins:caminos camp:campo camps:campos capacitat:capacidad carnot:Carnot carrega:carga cartesia:cartesiano catalogo:catálogo centre:centro centrifuga:centrífuga centripeta:centrípeta cercle:círculo cilindric:cilíndrico cinematica:cinemática cinetica:cinética cinetico:cinético circulacio:circulación circulacion:circulación clasica:clásica clasico:clásico clasificacion:clasificación coeficient:coeficiente coeficiente:coeficiente composicion:composición compresion:compresión compton:Compton comun:común concentracion:concentración conduccion:conducción conductivitat:conductividad conica:cónica conservacion:conservación conservatiu:conservativo contraccion:contracción conveccion:convección coriolis:Coriolis correccio:corrección correccion:corrección corrent:corriente corrents:corrientes costat:lado critica:crítica critico:crítico criticos:críticos cromatica:cromática cuantico:cuántico cuantica:cuántica cub:cubo cuerpo:cuerpo curvatura:curvatura
debye:Debye deformacion:deformación degeneracion:degeneración delta:Δ densitat:densidad deriva:deriva desplacament:desplazamiento desplazamiento:desplazamiento desviacio:desviación desviacion:desviación diametre:diámetro diametro:diámetro dielectric:dieléctrico dielectrica:dieléctrica dielectrico:dieléctrico difraccio:difracción difraccion:difracción difusion:difusión dilatacion:dilatación dimension:dimensión direccio:dirección direccion:dirección directe:directo dissipada:disipada dispersion:dispersión distorsion:distorsión duracion:duración ef:eficaz eficac:eficaz eix:eje elastica:elástica elastico:elástico electric:eléctrico electrica:eléctrica electrico:eléctrico electron:electrón electronica:electrónica electrostatica:electrostática emision:emisión emmagatzemada:almacenada energia:energía energias:energías entalpia:entalpía entrant:entrante entropia:entropía epsilon:ε equilibri:equilibrio esferic:esférico esferica:esférica especific:específico especifica:específica especifico:específico espira:espira espires:espiras estatico:estático estatica:estática estandar:estándar eta:η eta0:η₀ eval:en_el_punto evaluacion:en_el_punto exergia:exergía expansion:expansión extraccion:extracción extrem:extremo extrems:extremos
fem:FEM fermi:Fermi fisica:física fluencia:fluencia flux:flujo focal:focal forca:fuerza fotonica:fotónica fraccio:fracción fraccion:fracción frecuencia:frecuencia frenat:frenado frequencia:frecuencia fresnel:Fresnel friccion:fricción gauss:Gauss generacion:generación geometrica:geométrica gh:Gauss grafica:gráfica grashof:Grashof gruix:grosor hall:Hall helmholtz:Helmholtz hidrostatica:hidrostática horitzontal:horizontal ideal:ideal imagen:imagen impacte:impacto inclinacion:inclinación indice:índice indices:índices induccion:inducción induit:inducido inercia:inercia infinit:infinito inici:inicio intensitat:intensidad interaccio:interacción interaccion:interacción intrinseca:intrínseca ionizacion:ionización isotermico:isotermo isotropo:isótropo joule:Joule kepler:Kepler lamina:lámina latente:latente limit:límite limite:límite lineal:lineal liquida:líquida liquido:líquido lliure:libre llum:luz logaritmico:logarítmico longitud:longitud lorentz:Lorentz
magnetic:magnético magnetica:magnética magnetico:magnético magnetitzacio:magnetización magnetizacion:magnetización manometrica:manométrica massa:masa max:máxima maxim:máximo maxima:máxima maximo:máximo mecanica:mecánica mecanico:mecánico mig:medio min:mínima minim:mínimo minima:mínima minimo:mínimo mitja:media mitjana:media mitad:mitad modul:módulo modulacion:modulación modulo:módulo moleculas:moléculas moment:momento movil:móvil nucli:núcleo nucleo:núcleo nul:nulo numerica:numérica numerico:numérico numero:número numeros:números nusselt:Nusselt ohm:Ω omega:ω ona:onda ones:ondas optica:óptica optico:óptico optima:óptima optimo:óptimo orbita:órbita orientacion:orientación oscilacion:oscilación
rapido:rápido rapida:rápida parametro:parámetro parametros:parámetros paral:paralelo parell:par particula:partícula peclet:Péclet penetracio:penetración penetracion:penetración percentatge:porcentaje perdida:pérdida perdidas:pérdidas periode:periodo permeabilitat:permeabilidad pes:peso phi:φ pic:pico planck:Planck plastica:plástica poblacion:población poisson:Poisson polaritzacio:polarización polarizacion:polarización pols:pulso posicio:posición posicion:posición posicions:posiciones potencia:potencia potencies:potencias poynting:Poynting prandtl:Prandtl precesion:precesión presio:presión presion:presión pressio:presión profunditat:profundidad projeccio:proyección promig:promedio propagacion:propagación proporcio:proporción proteccion:protección proyeccion:proyección pseudoperiodo:seudoperiodo psi:ψ punt:punto quadrat:cuadrado radi:radio radiacio:radiación radiacion:radiación raig:rayo rapidez:rapidez rayleigh:Rayleigh razon:razón reaccio:reacción reaccion:reacción recombinacion:recombinación reduccion:reducción reflectancia:reflectancia reflectit:reflejado reflexio:reflexión reflexion:reflexión refraccion:refracción regimen:régimen region:región rel:relativa relacio:relación relacion:relación relajacion:relajación rendiment:rendimiento resistencies:resistencias resistividad:resistividad resistivitat:resistividad resolucion:resolución restitucion:restitución resultant:resultante retard:retardo retards:retardos retencion:retención reynolds:Reynolds rho:ρ rms:eficaz rotacio:rotación rotacion:rotación rozamiento:rozamiento
satelite:satélite saturacion:saturación schwarzschild:Schwarzschild seccio:sección seccion:sección separacio:separación separacion:separación sigma:σ sistema:sistema snell:Snell sobrecalentada:sobrecalentada solenoide:solenoide sonido:sonido stokes:Stokes superficial:superficial susceptibilitat:susceptibilidad tamano:tamaño tangencial:tangencial tau:τ temps:tiempo tensio:tensión tension:tensión termica:térmica termico:térmico theta:θ tierra:tierra torsio:torsión torsion:torsión traccion:tracción transicio:transición transicion:transición transit:tránsito transmissio:transmisión transmision:transmisión traslacion:traslación treball:trabajo tunel:túnel ultima:última ultimo:último unitario:unitario util:útil vacio:vacío validacion:validación vaporizacion:vaporización variacio:variación variacion:variación vector:vector velocitat:velocidad velocitats:velocidades volta:vuelta voltatge:tensión voltaje:tensión voltajes:tensiones volum:volumen volumetrica:volumétrica wien:Wien young:Young
en:en i:y hours:horas excitacion:excitación pequenas:pequeñas atomico:atómico eficaces:eficaces direccion:dirección ampere:Ampère sección:sección esparcido:esparcido anomala:anómala nuclear:nuclear maxwell:Maxwell inductancia:inductancia radio:radio aberracion:aberración longitudinal:longitudinal esferica:esférica rotacional:rotacional desviacion:desviación laplaciano:laplaciano opcion:opción fibra:fibra modos:modos mayor:mayor sesgo:sesgo inferior:inferior tipoA:tipo_A dc:continua ca:alterna funcion:función calculo:cálculo solucion:solución posibles:posibles galvanometre:galvanómetro electro:electro circunferencia:circunferencia calido:cálido frio:frío fria:fría caliente:caliente numericas:numéricas ley:ley practica:práctica teorica:teórica valida:válida valido:válido geoestacionaria:geoestacionaria proton:protón incertidumbre:incertidumbre unio:unión union:unión elongacion:elongación elastico:elástico enfrente:enfrente
accion:acción accio:acción aceptores:aceptores analitica:analítica aprox:aproximado app:aplicado area:área arquimedes:Arquímedes asfericos:asféricos autonomia:autonomía avio:avión axial:axial azimut1:azimut_1 azimut2:azimut_2 bateria:batería batido:batido bessel:Bessel blanco:blanco borns:bornes broglie:De_Broglie bulk:volumen busqueda:búsqueda calculado:calculado cartesiana:cartesiana cilindre:cilindro circ:circular circulo:círculo circulo:círculo clasicamente:clásicamente clausius:Clausius codigo:código coef:coeficiente condiciones:condiciones conexion:conexión confusion:confusión conicas:cónicas contraida:contraída coulomb:Coulomb depth:profundidad derecho:derecho despues:después desti:destino destruccion:destrucción diel:dieléctrico dinamica:dinámica dioptrias:dioptrías div:divergencia doppler:Doppler enantiomerico:enantiomérico error:error excentricidad:excentricidad fichero:archivo formacio:formación formacion:formación formula:fórmula fot:fotón fusion:fusión geometria:geometría grad:gradiente guia:guía hid:hidrógeno hodografa:hodógrafa huygens:Huygens incident:incidente insercion:inserción inst:instantánea instantaneas:instantáneas interaccio:interacción interfase:entre_fases interfaz:interfaz interficie:interfaz lagrange:Lagrange leida:leída lejano:lejano lineas:líneas llunya:lejana ln:logaritmo marginal:marginal mdot:caudal_másico metodo:método metre:metro metro:metro micrometros:µm mises:Mises nanometros:nm nivel:nivel nou:nuevo nucleon:nucleón num:número octupolo:octupolo operacion:operación orb:orbital oscilaciones:oscilaciones otto:Otto particulas:partículas perimetro:perímetro periodica:periódica petzval:Petzval polaritzacions:polarizaciones pred:prevista prediccion:predicción producte:producto producto:producto proposicion:proposición quimica:química rabi:Rabi radiada:radiada radis:radios reaccion:reacción recoil:retroceso ref:referencia requerides:necesarias satelizacion:satelización semi:semi semieje:semieje simetria:simetría simpson:Simpson skin:pelicular lab:en_el_laboratorio abs:absoluto rel:relativo lambdas:(en_λ) vacio:vacío presion:presión instantaneas:instantáneas stop:diafragma osc:oscilaciones cm:CM neta:neta mas:más peclet:Péclet in:entrante out:saliente posible:posible solido:sólido sqrt:raíz steiner:Steiner sumergida:sumergida tancada:cerrada tancat:cerrado taxa:ritmo termino:término terra:tierra text:descripción texto:descripción tilde:reducida tipus:tipo titulo:título tra:traslación tresca:Tresca tub:tubo ubicacio:ubicación vibracion:vibración vibracional:vibracional viscosidad:viscosidad vswr:ROE roe:ROE vuelo:vuelo venturi:Venturi verificat:verificado abbe:Abbe conmutaciones:conmutaciones electrones:electrones hysterones:histerones lel:lel periapsis:periapsis fourier:Fourier fons:fondo lel:lelo respecto:respecto dextrogira:a_derechas levogira:a_izquierdas prime:′ prima:′ primera:primera deslizada:deslizada minuto:minuto CM:del_centro_de_masas SCM:respecto_al_centro_de_masas SLAB:en_el_laboratorio MCM:del_sistema decaimiento:decaimiento med:medio max:máxima shunt:en_derivación magnitud:magnitud neta:neta unitaria:unitaria isoterma:isoterma transito:tránsito radianza:radiancia supera:supera Emax:E_máxima Pmax:P_máxima Vbi:V_de_la_unión Req:R_equivalente opcion:opción entrante:entrante mayor:mayor subir:subir
"""
WORDS: dict[str, str] = {k: v.replace("_", " ") for k, v in (p.split(":") for p in _WORDS.split())}

#: Un nombre detrás de otro pide preposición: «frecuencia resonancia» → «frecuencia de resonancia».
_TAILS = """
de:resonancia corte rozamiento inercia masas onda enlace rotación traslación vibración carga corriente energía potencia tensión calor trabajo entropía estados modos retorno equilibrio amortiguamiento anarmonicidad distorsión acoplamiento transmisión reflexión absorción emisión recombinación difusión curvatura incidencia refracción inclinación desviación giro vuelo fluencia referencia escape propagación deriva fase grupo tiempo calidad extracción fotones electrones huecos espiras partículas aceptores donantes libertad banda polarización poynting frecuencia masa presión volumen temperatura superficie seguridad ruptura ionización atenuación dispersión pérdidas confusión red simetría vacantes nucleones protones neutrones coma astigmatismo campo Compton De Bohr Fermi Planck Poisson Young Reynolds Nusselt Biot Fourier Grashof Prandtl Rayleigh Péclet Debye Schwarzschild Brewster Carnot Joule Coriolis Lorentz Petzval Rabi compresión expansión carrera lado radio vida transferencia retención conservación validación clasificación excitación saturación fusión vaporización sobrecalentamiento inserción modulación demagnetización exceso convergencia empaquetamiento interacción escala paso pasos puntos lecturas aumento decaimiento retroceso Steiner Hall Boltzmann Wien Miller Bessel Lagrange ′_
de la:impedancia posición velocidad aceleración fuerza luz red pantalla órbita amplitud onda_ espira barra lente imagen lámina pared rueda polea fuente sonda caldera interfaz unión celda rendija barrera fibra guía viga corteza cuerda apertura abertura placa sección capa tierra muestra banda_ batería aleta turbina
del:proyectil blanco objeto observador sonido fluido líquido fotón electrón núcleo satélite cuerpo cilindro anillo toroide solenoide condensador plano pozo muelle polo eje suelo diafragma vidrio material medio_ rayo pulso borde centro sistema producto cono foco haz impacto golpe detector sensor semiconductor revestimiento gas
al:origen fondo
de: moléculas muestras espiras despegue frenado rodadura restitución fricción corrección entrada salida estabilidad resolución torsión tensiones campos niveles combustible apoyo empuje capas procesos paredes medida cálculo opinión proyección Fresnel Poynting Euler directividad efectividad aislamiento crecimiento penetración impulsos espectro atracción repulsión separación subida bajada caída llegada satelización Malus Wien velocidades relajación polarizaciones azimut
de la: superficies pantalla cavidad compuerta sensibilidad batería temperatura_ punta portadora señal
del: vapor agua modo aire gas laboratorio dipolo cuadrupolo octupolo monopolo hilo raíl imán líquido_ protón neutrón pistón avión radar combustible_ salto
"""
_LINK: dict[str, str] = {w: head for line in _TAILS.strip().splitlines() for head, _, rest in (line.partition(":"),) for w in rest.split() if not w.endswith("_")}
_LOOSE = {"de", "del", "la", "el", "al", "en", "sin", "por", "con", "y", "entre", "hasta", "desde", "a", "sobre", "respecto", "los", "las"}
_GREEK = {"alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "eps": "ε", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "phi": "φ", "psi": "ψ", "rho": "ρ", "sigma": "σ", "tau": "τ", "omega": "ω", "chi": "χ", "zeta": "ζ", "Delta": "Δ", "Omega": "Ω", "Phi": "Φ"}
_SAID = ("metros", "nanometros", "micrometros", "segundos", "grados", "SI", "Nm", "Kelvin", "mm", "u")
_SUB = dict(zip("aehiklmnoprstuvβγρφχ", "ₐₑₕᵢₖₗₘₙₒₚᵣₛₜᵤᵥᵦᵧᵨᵩᵪ", strict=True))
_DOWN = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


@dataclass(frozen=True)
class Term:
    """``name``: «Masa del proyectil». ``symbol``: «m₁», si el motor usa un símbolo. ``unit``: lo que hay que escribir."""

    name: str
    symbol: str = ""
    unit: str = ""


def _is_symbol(word: str) -> bool:
    if word in WORDS:
        return word in _GREEK
    return word in _GREEK or len(word) == 1 or bool(re.fullmatch(r"(?:%s)\d+|[A-Za-z]{1,2}\d+[a-z]?|[A-Z][A-Za-z]?|[a-z][A-Z]\w?|[A-Z]{2,}\d?" % "|".join(_GREEK), word))


def symbol(word: str) -> str:
    """«m1» → «m₁», «theta» → «θ»."""
    m = re.fullmatch(r"([A-Za-z]+?)(\d+)", word)
    base, digits = (m[1], m[2]) if m else (word, "")
    return _GREEK.get(base, base) + digits.translate(_DOWN)


def _joined(signs: list[str]) -> list[str]:
    """«δ», «T» → «ΔT»; «v», «r» → «vᵣ»; «E», «x» → «Ex»."""
    out: list[str] = []
    for s in signs:
        if out and out[-1] == "δ":
            out[-1] = "Δ" + s
        elif out and s in ("x", "y", "z"):
            out[-1] += s
        elif out and (s in _SUB or len(s) == 1 and s.isdigit()):
            out[-1] += _SUB.get(s) or s.translate(_DOWN)
        else:
            out.append(s)
    return out


def _linked(words: list[str]) -> str:
    """Las palabras con sus preposiciones: «amplitud velocidad» → «amplitud de la velocidad»."""
    flat = " ".join(words).split()
    out: list[str] = []
    for i, w in enumerate(flat):
        if i and w in _LINK and flat[i - 1] not in _LOOSE and not flat[i - 1].isdigit() and (len(flat[i - 1]) > 2):
            out.append(_LINK[w])
        out.append(w)
    return " ".join(out).replace(" ′", "′")


#: La magnitud que se mide en esa unidad, para nombrar un símbolo suelto: «v final», en m/s, es la «Velocidad final».
_MEASURES = {"m/s": "velocidad", "m/s²": "aceleración", "N": "fuerza", "J": "energía", "eV": "energía", "V/m": "campo eléctrico", "T": "campo magnético", "A": "corriente", "V": "tensión", "C": "carga", "Pa": "presión", "m³": "volumen", "Hz": "frecuencia", "K": "temperatura", "°C": "temperatura",
             "kg": "masa", "s": "tiempo", "Ω": "resistencia", "F": "capacidad", "H": "autoinducción", "rad/s": "velocidad angular", "W": "potencia", "A/m²": "densidad de corriente", "A/m": "campo H", "C/m²": "campo D", "S/m": "conductividad", "Ω·m": "resistividad", "N·m": "momento de la fuerza", "kg·m²": "momento de inercia"}
#: … salvo que el símbolo diga otra cosa.
_BY_SIGN = {("W", "J"): "trabajo", ("Q", "J"): "calor", ("K", "J"): "energía cinética", ("U", "J"): "energía potencial", ("P", "W"): "potencia", ("T", "N"): "tensión", ("x", "m"): "posición x", ("y", "m"): "posición y", ("z", "m"): "posición z", ("r", "m"): "distancia", ("λ", "m"): "longitud de onda", ("λ", "nm"): "longitud de onda",
            ("η", ""): "rendimiento", ("η", "%"): "rendimiento", ("ε", "V"): "fem", ("τ", "s"): "constante de tiempo", ("R", "m"): "radio", ("P", "Pa"): "presión", ("h", "m"): "altura", ("L", "m"): "longitud", ("θ", "°"): "ángulo", ("θ", "rad"): "ángulo", ("k", "rad/m"): "número de onda", ("k", "1/m"): "número de onda", ("V", "m³"): "volumen",
            ("σ", "Pa"): "tensión", ("τ", "Pa"): "tensión", ("H", "A/m"): "campo H", ("c", ""): "", ("M", "A/m"): "magnetización", ("j", "A/m²"): "densidad de corriente", ("Q", "C"): "carga", ("I", "W/m²"): "intensidad", ("I", "kg·m²"): "momento de inercia", ("L", "kg·m²/s"): "momento cinético", ("c", "m/s"): "velocidad de la luz"}


def _magnitude(sign: str, unit: str) -> str:
    base = sign.lstrip("Δ")[:1]
    if (base, unit) in _BY_SIGN:
        name = _BY_SIGN[base, unit]
    elif unit in ("m", ""):
        return ""
    else:
        name = _MEASURES.get(unit, "")
    return name and (f"variación de {name}" if sign.startswith("Δ") else name)


#: Datos que se llaman así en cualquier operación (si ``AT`` no dice otra cosa).
_ANY = """
A_nucleones Número másico A|
D0_m2_s Coeficiente de difusión D₀|m²/s
D_cromatica_ps_nm_km Dispersión cromática D|ps/(nm·km)
E_incidente_V Campo incidente|V/m
H_torre_m Altura de la torre|m
I1_A Corriente 1|A
I2_A Corriente 2|A
J_inicial Nivel de rotación inicial J|
Ke Constante de Coulomb|N·m²/C²
Na_m3 Impurezas aceptoras Na|1/m³
Nd_m3 Impurezas donantes Nd|1/m³
Nc_m3 Densidad efectiva de estados Nc|1/m³
na_aceptores_m3 Impurezas aceptoras Na|1/m³
nd_donantes_m3 Impurezas donantes Nd|1/m³
nc_efectivo_m3 Densidad efectiva de estados Nc|1/m³
nv_efectivo_m3 Densidad efectiva de estados Nv|1/m³
ni_m3 Concentración intrínseca nᵢ|1/m³
n_m3 Concentración de electrones n|1/m³
p_m3 Concentración de huecos p|1/m³
Q_J_mol Energía de activación Q|J/mol
Q_dot_W Calor que entra por segundo|W
W_dot_W Trabajo que sale por segundo|W
R_J_kgK Constante del gas R|J/(kg·K)
T0_s Periodo T₀|s
T3_K Temperatura tras la combustión T₃|K
T_H Temperatura del lado caliente|K
T_C Temperatura del lado frío|K
UA_WK Conductancia térmica total UA|W/K
a_m Lado mayor a|m
b_m Lado menor b|m
alpha_Np_m Atenuación α|Np/m
alpha_espacial_m1 Atenuación α|1/m
alpha_rad_s2 Aceleración angular α|rad/s²
area_rx_m2 Área de la antena receptora|m²
beta_K Coeficiente de dilatación β|1/K
campo_e_V_m Campo eléctrico|V/m
cp_J_kgK Calor específico cₚ|J/(kg·K)
cp_caliente_J_kgK Calor específico del fluido caliente|J/(kg·K)
cp_frio_J_kgK Calor específico del fluido frío|J/(kg·K)
cp_liquido_J_kgK Calor específico antes del cambio de fase|J/(kg·K)
cp_vapor_J_kgK Calor específico después del cambio de fase|J/(kg·K)
T_fusion_K Temperatura del cambio de fase|K
d_m Separación de las placas d|m
delta_atenuacion_dB Atenuación medida|dB
distancia_observacion_m Distancia de observación|m
dt_s Paso de tiempo|s
eps1_F_m Permitividad 1|F/m
eps2_F_m Permitividad 2|F/m
mu1_H_m Permeabilidad 1|H/m
mu2_H_m Permeabilidad 2|H/m
eps_energia_J_kg Energía por kilo|J/kg
h_especifico_m2_s Momento cinético por kilo h|m²/s
es_seno ¿Es un seno?|
gamma_N_m Tensión superficial γ|N/m
h1_turbina_entrada_J_kg Entalpía a la entrada de la turbina h₁|J/kg
h2_turbina_salida_J_kg Entalpía a la salida de la turbina h₂|J/kg
h3_bomba_entrada_J_kg Entalpía a la entrada de la bomba h₃|J/kg
h4_bomba_salida_J_kg Entalpía a la salida de la bomba h₄|J/kg
h_in_J_kg Entalpía de entrada|J/kg
h_out_J_kg Entalpía de salida|J/kg
ke_in_J_kg Energía cinética de entrada|J/kg
ke_out_J_kg Energía cinética de salida|J/kg
pe_in_J_kg Energía potencial de entrada|J/kg
pe_out_J_kg Energía potencial de salida|J/kg
im Parte imaginaria|
re Parte real|
indices_antes Índices antes de cada superficie|
k1_N_m Constante del muelle 1|N/m
k2_N_m Constante del muelle 2|N/m
k3_N_m Constante del muelle 3|N/m
k_fluido_W_mK Conductividad térmica del fluido|W/(m·K)
k_solido_W_mK Conductividad térmica del sólido|W/(m·K)
lambda_max Longitud de onda del máximo λ|m
omega0 Pulsación ω₀|rad/s
m_caliente_kg_s Caudal del fluido caliente|kg/s
m_frio_kg_s Caudal del fluido frío|kg/s
material1_id Material 1|
material2_id Material 2|
material_id Material|
mu_m3_s2 Parámetro gravitatorio μ = G·M|m³/s²
mu_n_movilidad Movilidad de los electrones μₙ|m²/(V·s)
mu_p_movilidad Movilidad de los huecos μₚ|m²/(V·s)
n_espiras_por_metro Espiras por metro|1/m
n_lados Número de lados|
n_medio_exterior Índice del medio exterior|
n_nucleo Índice del núcleo|
n_revestimiento Índice del revestimiento|
n_pelicula Índice de la película|
n_substrato Índice del sustrato|
n_pasos Número de pasos|
n_puntos Número de puntos|
n_puntos_x Puntos a lo largo|
n_puntos_y Puntos a lo ancho|
periodo_semidesintegracion_s Periodo de semidesintegración|s
phi_en_origen_V Potencial en el origen|V
pos Posición|m
rhoA_kg_m Masa por metro ρA|kg/m
s_objeto_m Posición del objeto s|m
posicion_objeto_s_m Posición del objeto s|m
sigma_xx_Pa Tensión σxx|Pa
sigma_yy_Pa Tensión σyy|Pa
sigma_zz_Pa Tensión σzz|Pa
tau_xy_Pa Tensión τxy|Pa
sxx_Pa Tensión σxx|Pa
syy_Pa Tensión σyy|Pa
szz_Pa Tensión σzz|Pa
sxy_Pa Tensión σxy|Pa
sxz_Pa Tensión σxz|Pa
syz_Pa Tensión σyz|Pa
t_tiempo_s Tiempo|s
temperatura_k Temperatura|K
trabajo_metal_eV Función de trabajo del metal|eV
x_datos Valores de x|
y_datos Valores de y|
x_evaluacion Punto donde se predice|
x_posicion_m Posición x|m
N0_nucleos_iniciales Núcleos al principio N₀|
masas_reactivos_u Masas de los reactivos|u
masas_productos_u Masas de los productos|u
masa_nucleo_u Masa del núcleo|u
masa_efectiva_rel Masa efectiva (en masas del electrón)|
relacion_presiones Relación de presiones|
sensores_posiciones Posiciones de los sensores|m
matriz_M_3x3 Matriz M|
matriz_covarianza Matriz de covarianzas|
Bc0_T Campo crítico a 0 K|T
moles_n Cantidad de gas n|mol
carga_prueba_q Carga de prueba q|C
presion_superficie_pa Presión en la superficie|Pa
separacion_rendijas_d_m Separación de las rendijas d|m
lambda_vacio_m Longitud de onda en el vacío λ|m
constante_h_e_vib Constante hₑ|
dAdt_constante dA/dt|V/m
masa_satelite_kg Masa del satélite|kg
m_satelite_kg Masa del satélite|kg
e_particula_ev Energía de la partícula|eV
dI_dt_A_s Ritmo de la corriente dI/dt|A/s
direccion_onda Dirección de la onda|
direccion_corriente Dirección de la corriente|
N_vueltas_espira Vueltas de la espira N|
masa_A_kg Masa del cuerpo A|kg
masa_B_kg Masa del cuerpo B|kg
calor_especifico_A_J_kgK Calor específico de A|J/(kg·K)
calor_especifico_B_J_kgK Calor específico de B|J/(kg·K)
autoinductancia_H Autoinducción|H
gradiente_presion_Pa_m Gradiente de presión|Pa/m
velocidad_1_m_s Velocidad en la sección 1|m/s
diametro_1_m Diámetro 1|m
diametro_2_m Diámetro 2|m
"""
ANY: dict[str, tuple[str, str]] = {}
for _row in _ANY.strip().splitlines():
    _key_, _, _rest = _row.partition(" ")
    ANY[_key_] = tuple(_rest.rsplit("|", 1))


#: Resultados que se llaman de otra manera, sea cual sea la operación.
_OUT = """
gravedad_altura_gh_m_s2 Gravedad a esa altura|m/s²
gravedad_superficie_g0_m_s2 Gravedad en la superficie|m/s²
frecuencia_armonico_hz Frecuencia de ese armónico|Hz
longitud_onda_armonico_m Longitud de onda de ese armónico|m
angulo_difraccion_deg Ángulo de difracción|°
y_actual_m Altura en ese instante|m
x_actual_m Posición x en ese instante|m
vx_actual_m_s Velocidad horizontal en ese instante|m/s
vy_actual_m_s Velocidad vertical en ese instante|m/s
v_actual_m_s Velocidad en ese instante|m/s
v_magnitud_m_s Rapidez en ese instante|m/s
v0x_m_s Velocidad inicial horizontal|m/s
v0y_m_s Velocidad inicial vertical|m/s
altura_maxima_y_max_m Altura máxima|m
alcance_maximo_x_max_m Alcance|m
tiempo_altura_maxima_s Tiempo hasta la altura máxima|s
tiempo_vuelo_total_s Tiempo de vuelo|s
tiempo_impacto_suelo_s Tiempo hasta el suelo|s
velocidad_impacto_m_s Velocidad al llegar al suelo|m/s
angulo_impacto_deg Ángulo al llegar al suelo|°
desplazamiento_dx_m Desplazamiento|m
area_barrida_m2_s2 Área barrida|m²/s²
posible_enfrente ¿Se puede cruzar justo enfrente?|
peso_paralelo_N Peso a lo largo del plano|N
rendimiento_porcentaje Rendimiento|%
rendimiento_porcentual Rendimiento|%
numero_por_mol Número por mol|
posicion_imagen_s_prima_m Posición de la imagen|m
altura_imagen_y_prima_m Altura de la imagen|m
convergencia_porcentaje Convergencia|%
caida_potencial_V Caída de tensión|V
carrega_per_metre_C_m Carga por metro|C/m
B_ideal_infinit_T Campo de un solenoide infinito|T
B_centro_T Campo en el centro|T
B_extremo_T Campo en el extremo|T
B_z_T Campo en el punto|T
fluxo_elemental Flujo elemental|Wb
v0x_m_s Velocidad inicial horizontal v₀ₓ|m/s
v0y_m_s Velocidad inicial vertical v₀ᵧ|m/s
vx_actual_m_s Velocidad horizontal en ese instante|m/s
vy_actual_m_s Velocidad vertical en ese instante|m/s
campo_electrico_vector_N_C Campo eléctrico|N/C
campo_electrico_modulo_N_C Módulo del campo eléctrico|N/C
campo_electrico_gradiente_num_N_C Campo eléctrico, derivando el potencial|N/C
numero_cargas Número de cargas|
aumento_lateral_m Aumento lateral|
sentido_movimiento Sentido del movimiento|
v1f Velocidad final v₁|m/s
v2f Velocidad final v₂|m/s
velocidad_v1f_SLAB Velocidad final v₁|m/s
velocidad_v2f_SLAB Velocidad final v₂|m/s
tension_cuerda_m1_T1_N Tensión de la cuerda T₁|N
tension_cuerda_m2_T2_N Tensión de la cuerda T₂|N
velocidad_tras_descenso_h_m_s Velocidad después de bajar h|m/s
desliza ¿Desliza?|
rueda_sin_deslizar ¿Rueda sin deslizar?|
escalera_estable ¿Se aguanta?|
reflexion_total_interna ¿Reflexión total?|
magnitud_1_N Fuerza incógnita 1|N
magnitud_2_N Fuerza incógnita 2|N
magnitud_3_N Fuerza incógnita 3|N
tipo_imagen Tipo de imagen|
potencia_dioptrias_D Potencia|D
potencia_dioptrio Potencia del dioptrio|D
desviacion_minima_prisma_deg Desviación mínima del prisma|°
energia_disipada_choque_J Energía perdida en el choque|J
sigma_von_mises_Pa Tensión de von Mises|Pa
trabajo_realizado_por_gas_J Trabajo que hace el gas|J
calor_absorbido_Q_in_J Calor absorbido|J
calor_cedido_Q_out_J Calor cedido|J
calor_absorbido_Qin_J Calor absorbido|J
calor_cedido_Qout_J Calor cedido|J
"""
OUT: dict[str, tuple[str, str]] = {}
for _row in _OUT.strip().splitlines():
    _key_, _, _rest = _row.partition(" ")
    OUT[_key_] = tuple(_rest.rsplit("|", 1))


#: Resultados cuyo nombre o unidad no se deduce del identificador: «A», «…_J.A», «…_deslizamiento». Manda sobre lo demás.
_SURE = """
impulso_transmitido_N_s Impulso que se transmiten|N·s
aceleracion_lineal_deslizamiento Aceleración mientras desliza|m/s²
aceleracion_angular_deslizamiento Aceleración angular mientras desliza|rad/s²
aceleracion_normal_despegue Aceleración normal al despegar|m/s²
aceleracion_tangencial_despegue Aceleración tangencial al despegar|m/s²
diferencia_tensiones_N Diferencia entre las tensiones|N
energia_cinetica_media Energía cinética media|J
energia_potencial_media Energía potencial media|J
perdida_energia_por_ciclo_exacta Energía que pierde en un ciclo|J
perdida_energia_por_ciclo_aprox_alta_Q Energía que pierde en un ciclo (aproximada, Q alto)|J
volumen_litros Volumen|L
u1i_SCM Velocidad inicial de 1 vista desde el centro de masas|m/s
u2i_SCM Velocidad inicial de 2 vista desde el centro de masas|m/s
u1f_SCM Velocidad final de 1 vista desde el centro de masas|m/s
u2f_SCM Velocidad final de 2 vista desde el centro de masas|m/s
velocidad_u1f_SCM Velocidad final de 1 vista desde el centro de masas|m/s
velocidad_u2f_SCM Velocidad final de 2 vista desde el centro de masas|m/s
calores_transferidos_J.A Calor que recibe A|J
calores_transferidos_J.B Calor que recibe B|J
variacion_entropia_gas_ideal.Cv_molar Calor específico molar a volumen constante|J/(mol·K)
variacion_entropia_gas_ideal.Cp_molar Calor específico molar a presión constante|J/(mol·K)
densidad_probabilidad_f_v Densidad de probabilidad a esa velocidad|s/m
calculadora_optica_matricial_abcd.A Elemento A de la matriz|
calculadora_optica_matricial_abcd.B Elemento B de la matriz|m
calculadora_optica_matricial_abcd.C Elemento C de la matriz|1/m
calculadora_optica_matricial_abcd.D Elemento D de la matriz|
potencia_optica_dioptrias Potencia|D
rotacion_especifica_deg_cm3_g_dm Rotación específica|°·cm³/(g·dm)
angulo_resolucion_rayleigh_arcsec Ángulo de resolución (criterio de Rayleigh)|″
angulo_resolucion_rayleigh_rad Ángulo de resolución (criterio de Rayleigh)|rad
masa_nucleones_separados_u Masa de los nucleones sueltos|u
suma_masas_reactivos_u Masa de lo que reacciona|u
suma_masas_productos_u Masa de los productos|u
actividad_inicial_A0_Bq Actividad al principio|Bq
actividad_actual_A_t_Bq Actividad en ese instante|Bq
triangulacio_radar_directe_i_reflexio_terra.c_Delta_T_m Diferencia de caminos c·ΔT|m
campo_E_pico_V_cm Amplitud del campo eléctrico|V/cm
fuerza_por_longitud_uN_m Fuerza por metro|µN/m
beta_m Constante de fase β|rad/m
flujo_electrico_gauss_V_m Flujo eléctrico por la ley de Gauss|V·m
n_voltes_requerides Vueltas que da|
amplitud_eco_r3_V Amplitud del tercer eco|V
amplitud_transmision_t2_V Amplitud de la segunda transmisión|V
W_borde_theta0_lambdas Frente de onda en el borde, θ = 0°|λ
W_borde_theta90_lambdas Frente de onda en el borde, θ = 90°|λ
W_borde_theta180_lambdas Frente de onda en el borde, θ = 180°|λ
termino_astigmatismo_borde_lambdas Astigmatismo en el borde|λ
termino_coma_borde_lambdas Coma en el borde|λ
termino_curvatura_campo_borde_lambdas Curvatura de campo en el borde|λ
termino_distorsion_borde_lambdas Distorsión en el borde|λ
entropia_kJ_kgK Entropía|kJ/(kg·K)
entropia_liquida_kJ_kgK Entropía del líquido|kJ/(kg·K)
entropia_vapor_kJ_kgK Entropía del vapor|kJ/(kg·K)
entropia_vaporizacion_kJ_kgK Entropía de vaporización|kJ/(kg·K)
fuerza_media_modulo Módulo de la fuerza media|N
F_modul_N Módulo de la fuerza|N
separacio_impacte_detector_mm Separación en el detector|mm
nivel_intensidad_dB Nivel de intensidad|dB
carga_esfera_1_C Carga de la esfera 1|C
carga_esfera_2_C Carga de la esfera 2|C
voltatge_borns_V Tensión en los bornes|V
Vout_V Tensión de salida|V
R_serie_Ohm Resistencia en serie|Ω
K_max_MeV Energía cinética máxima|MeV
K_max_eV Energía cinética máxima|eV
K_max_J Energía cinética máxima|J
E_nc_V_m Campo eléctrico inducido|V/m
Q_total_uC Carga que pasa|µC
Q_total_C Carga que pasa|C
angulo_orden_m_deg Ángulo del máximo de ese orden|°
resolucion_longitud_onda_minima_m Diferencia mínima de longitud de onda|m
ancho_lineal_central_m Ancho de la franja central|m
e_fot_ev Energía del fotón|eV
longitud_onda_foton_nm Longitud de onda del fotón|nm
longitud_onda_foton_m Longitud de onda del fotón|m
porcentaje_restante_pct Porcentaje que queda|%
delta_lambda_compton_pm Aumento de la longitud de onda (Compton)|pm
energia_nivel_ev Energía del nivel|eV
presion_interior_exceso_Pa Exceso de presión en el interior|Pa
tiempo_hasta_rodadura_s Tiempo hasta que rueda sin deslizar|s
componentes_intrinsecas.a_t Aceleración tangencial aₜ|m/s²
componentes_intrinsecas.a_n Aceleración normal aₙ|m/s²
cinematica_polar.v_r Velocidad radial vᵣ|m/s
cinematica_polar.v_phi Velocidad transversal vᵩ|m/s
cinematica_polar.a_r Aceleración radial aᵣ|m/s²
cinematica_polar.a_phi Aceleración transversal aᵩ|m/s²
integrar_aceleracion_1d.exp_v Exponente del tiempo en la velocidad|
integrar_aceleracion_1d.exp_x Exponente del tiempo en la posición|
suma_conocidas_x_N Suma de las fuerzas conocidas, en x|N
suma_conocidas_y_N Suma de las fuerzas conocidas, en y|N
potencia_t1 Potencia al empezar|W
potencia_t2 Potencia al acabar|W
W_AB Trabajo de A a B|J
W_BC Trabajo de B a C|J
W_CD Trabajo de C a D|J
W_DA Trabajo de D a A|J
relacion_modo1_x2_x1 x₂/x₁ en el modo 1|
relacion_modo2_x2_x1 x₂/x₁ en el modo 2|
omega1_en_t_rad_s Velocidad angular ω₁ en ese instante|rad/s
omega2_en_t_rad_s Velocidad angular ω₂ en ese instante|rad/s
omega3_en_t_rad_s Velocidad angular ω₃ en ese instante|rad/s
flujo_momento_x_kg_m_s2 Flujo de cantidad de movimiento, en x|N
flujo_momento_y_kg_m_s2 Flujo de cantidad de movimiento, en y|N
flujo_momento_z_kg_m_s2 Flujo de cantidad de movimiento, en z|N
T_H_Kelvin Temperatura del foco caliente|K
T_C_Kelvin Temperatura del foco frío|K
sigma1_Pa Tensión principal σ₁|Pa
sigma2_Pa Tensión principal σ₂|Pa
altura_interfaz_rama1_m Altura de la separación en la rama 1|m
altura_interfaz_rama2_m Altura de la separación en la rama 2|m
Ex_centre_V_m Campo eléctrico en el centro, Ex|V/m
Ey_centre_V_m Campo eléctrico en el centro, Ey|V/m
potencial_V_R1_V Potencial en R₁|V
potencial_V_R2_V Potencial en R₂|V
V_R1_V Potencial en R₁|V
V_R2_V Potencial en R₂|V
sigma_b_R1_C_m2 Carga ligada por m² en la cara de dentro|C/m²
sigma_b_R2_C_m2 Carga ligada por m² en la cara de fuera|C/m²
V1_nou_terra_V Potencial V₁ con la nueva toma de tierra|V
V2_nou_terra_V Potencial V₂ con la nueva toma de tierra|V
condensador_amb_dielectric_polaritzacio.E0_V_m Campo de las cargas libres solas E₀|V/m
condensador_amb_dielectric_polaritzacio.E0_kV_m Campo de las cargas libres solas E₀|kV/m
condensador_amb_dielectric_polaritzacio.E_d_V_m Campo eléctrico|V/m
condensador_amb_dielectric_polaritzacio.E_d_kV_m Campo eléctrico|kV/m
condensador_amb_dielectric_polaritzacio.d_m Separación entre las placas|m
condensador_amb_dielectric_polaritzacio.d_mm Separación entre las placas|mm
cuna_sin_rozamiento.alpha_rad Ángulo del plano|rad
escalfament_termic_pols_electromagnetic.H0_A_mm Campo H₀|A/mm
escalfament_termic_pols_electromagnetic.E0_kV_m Campo eléctrico E₀|kV/m
calculadora_moviment_circular_mcu_mcua.alpha_rad_s2 Aceleración angular|rad/s²
transitori_circuit_rc_carrega_descarrega.V_C_V Tensión del condensador|V
transitori_circuit_rc_carrega_descarrega.V_R_V Tensión de la resistencia|V
transitori_circuit_rl_i_superconductivitat.V_L_V Tensión de la bobina|V
transitori_circuit_rl_i_superconductivitat.V_R_V Tensión de la resistencia|V
M_H Inductancia mutua M|H
camp_magnetic_B_a_T Campo magnético en r = a|T
camp_magnetic_B_b_T Campo magnético en r = b|T
E_pred_x_V_m Campo eléctrico previsto, Ex|V/m
E_pred_y_V_m Campo eléctrico previsto, Ey|V/m
E_pred_z_V_m Campo eléctrico previsto, Ez|V/m
B_pred_x_T Campo magnético previsto, Bx|T
B_pred_y_T Campo magnético previsto, By|T
B_pred_z_T Campo magnético previsto, Bz|T
amplitud_eco_r1_V Amplitud del eco en la primera cara|V
amplitud_eco_r2_V Amplitud del eco en la segunda cara|V
norma_p Módulo de p|
norma_q Módulo de q|
K_pic_A_m Corriente máxima por metro de lámina|A/m
H_pic_0_A_m Campo H máximo junto a la lámina|A/m
tau_retard_sensor2_s Retardo hasta el sensor 2|s
tau_retard_sensor3_s Retardo hasta el sensor 3|s
V_sensor_pic_CH2_V Tensión máxima del canal 2|V
V_sensor_pic_CH3_V Tensión máxima del canal 3|V
Hx_re Hx, parte real|A/m
Hy_re Hy, parte real|A/m
Hz_re Hz, parte real|A/m
Hx_im Hx, parte imaginaria|A/m
Hy_im Hy, parte imaginaria|A/m
Hz_im Hz, parte imaginaria|A/m
movilidad_e_m2_Vs Movilidad de los electrones|m²/(V·s)
movilidad_h_m2_Vs Movilidad de los huecos|m²/(V·s)
Eg1_eV Banda prohibida del material 1|eV
Eg2_eV Banda prohibida del material 2|eV
dEc_eV Salto de la banda de conducción|eV
dEv_eV Salto de la banda de valencia|eV
barrera_n_eV Barrera para los electrones|eV
barrera_p_eV Barrera para los huecos|eV
EF_n_menos_Ei_eV Nivel de Fermi de los electrones, sobre el intrínseco|eV
Ei_menos_EF_p_eV Nivel intrínseco, sobre el de Fermi de los huecos|eV
operadores_momento_angular.numero_cuantico_l Número cuántico l|
operadores_momento_angular.numero_cuantico_m Número cuántico m|
reflectividad_TE_R Reflectividad con polarización TE|
reflectividad_TM_R Reflectividad con polarización TM|
cortante_en_x_N Esfuerzo cortante en ese punto|N
momento_en_x_N_m Momento flector en ese punto|N·m
tension_fondo_en_mg Tensión al fondo, en veces el peso|
diferencia_tension_en_mg Diferencia de tensión, en veces el peso|
x_donde_Ek_igual_U Posición donde se igualan las dos energías|m
envolvente_en_t Envolvente en ese instante|
valor_en_t Valor en ese instante|
E1_proyeccion.re Campo según e₁, parte real|V/m
E1_proyeccion.im Campo según e₁, parte imaginaria|V/m
E2_proyeccion.re Campo según e₂, parte real|V/m
E2_proyeccion.im Campo según e₂, parte imaginaria|V/m
D_re Componente D del campo eléctrico, parte real|V/m
D_im Componente D del campo eléctrico, parte imaginaria|V/m
A_re Amplitud A, parte real|V/m
A_alternativa_re Amplitud A, la otra solución: parte real|V/m
A_alternativa_im Amplitud A, la otra solución: parte imaginaria|V/m
A_im Amplitud A, parte imaginaria|V/m
EF_menos_Ei_eV Nivel de Fermi, sobre el intrínseco|eV
energia_en_k_eV Energía para ese k|eV
dos_en_E_por_J_m3 Densidad de estados a esa energía|1/(J·m³)
dos_en_E_por_eV_cm3 Densidad de estados a esa energía|1/(eV·cm³)
dEv2_menos_Ev1_eV Salto de la banda de valencia, Ev₂ − Ev₁|eV
concentracion_relativa_en_x Concentración a esa profundidad, sobre la de la superficie|
numero_por_m3 Vacantes por metro cúbico|1/m³
energia_nivel_menos_J Energía del nivel de abajo|J
energia_nivel_mas_J Energía del nivel de arriba|J
prediccion_en_x Valor de la recta en ese x|
tabla_modos_corte.*.m Medias ondas a lo ancho, m|
tabla_modos_corte.*.n Medias ondas a lo alto, n|
tabla_modos_corte.*.fc_hz Frecuencia de corte|Hz
tabla_modos_corte.*.fc_GHz Frecuencia de corte|GHz
calculadora_medis_amb_perdues_general.n_tilde.re Índice de refracción complejo: parte real|
calculadora_medis_amb_perdues_general.n_tilde.im Índice de refracción complejo: parte imaginaria|
"""
SURE: dict[str, tuple[str, str]] = {}
for _row in _SURE.strip().splitlines():
    _key_, _, _rest = _row.partition(" ")
    SURE[_key_] = tuple(_rest.rsplit("|", 1))


BY_TOPIC = "despeje_de_formulas"


@lru_cache(maxsize=1)
def _letters() -> dict[str, Term]:
    """Las letras de las fórmulas por tema, y las de una segunda solución."""
    out = {v.clave: Term(v.nombre, "" if signo(v) == v.nombre else signo(v), v.unidad) for t in temas().values() for v in t.letras}
    out |= {f"{k}_{n}a": replace(t, name=f"{t.name}, otra solución") for k, t in out.items() for n in range(2, 5)}
    out |= {clave: Term(nombre, "", unidad) for suyas in EXPRESIONES.values() for clave, nombre, unidad, _u, _f in suyas}
    return out | {f"{k}_{tail}": replace(t, unit=unit) for k, t in out.items() if t.unit == "s" for _from, tail, unit, _s in TIEMPOS}


@lru_cache(maxsize=4096)
def term(key: str, op: str = "", measured: str = "") -> Term:
    """``measured`` es la unidad que da el motor con el resultado: si el identificador acaba en ella, sobra."""
    if op == BY_TOPIC and key in _letters():
        return _letters()[key]
    if measured and key in OUT:
        return Term(OUT[key][0], "", OUT[key][1])
    found = _term(key, op, measured)
    found = replace(found, name=well_said(found.name, rules=(op, key) not in AT and key not in SHORT and key not in ANY))
    return Term(found.name, "", found.unit) if found.symbol and found.symbol in re.split(r"[ /]", found.name) else found


def _term(key: str, op: str, measured: str) -> Term:
    known = AT.get((op, key)) or SHORT.get(key)
    if not known and key in ANY and measured in ("", "1", "-", "adimensional"):
        name, _, sign = ANY[key][0].rpartition(" ")
        return Term(name, sign, ANY[key][1]) if name and re.fullmatch(r"[A-Za-zα-ωΑ-Ω]{1,2}[₀-₉ₙₚᵢ]?|[στ][xyz]{2}", sign) and sign not in ("de", "la") else Term(ANY[key][0], "", ANY[key][1])
    if known:
        head = key.partition("_")[0]
        sign = symbol(key) if _is_symbol(key) and key != "area" else symbol(head) if "_" in key and _is_symbol(head) and len(head) < 4 and head not in ("en", "dl") else ""
        return Term(known[0], "" if known[0].endswith(" " + sign) else sign, known[1])
    parts, unit = partir_clave(key)
    if measured:
        while not unit and len(parts) > 1 and (parts[-1] in _SAID or UNITS.get(parts[-1]) == unit_text(measured)):
            parts = parts[:-1]
        unit = unit_text(measured)
    parts = [x for p in parts for x in (re.fullmatch(r"([a-zà-ÿ]{4,})(\d)", p).groups() if re.fullmatch(r"([a-zà-ÿ]{4,})(\d)", p) and not _is_symbol(p) and p not in WORDS else (p,))]
    lead: list[str] = []
    while parts and _is_symbol(parts[0]):
        lead.append(symbol(parts.pop(0)))
    lead = _joined(lead)
    tail: list[str] = []
    while parts and _is_symbol(parts[-1]):
        tail.insert(0, symbol(parts.pop()))
    tail = _joined(tail)
    text = _linked([symbol(w) if _is_symbol(w) else WORDS.get(w, w) for w in parts])
    what = _magnitude(lead[0], unit) if lead else ""
    if not text:                                            # solo símbolos: el identificador es el nombre, o lo dice su unidad
        return Term(what[:1].upper() + what[1:], " ".join(lead + tail), unit) if what else Term(" ".join(lead + tail), "", unit)
    if what and len(lead) == 1 and text.split()[0] != what.split()[0]:
        return Term(what[:1].upper() + what[1:] + " " + text, " ".join(lead + tail), unit)
    if lead:                                                # «v media», «T máxima»
        return Term(" ".join([*lead, text, *tail]).replace(" ′", "′"), "", unit)
    return Term(text[:1].upper() + text[1:], " ".join(tail), unit)


def warm(t: Term, entry: dict) -> Term:
    """La unidad que manda la casilla: «en kelvin» (K o °C) o «en km/h» (km/h o m/s)."""
    if "en_kmh" in entry and t.unit == "m/s":
        return replace(t, unit="km/h" if entry["en_kmh"] else "m/s")
    return replace(t, unit="K" if entry["en_kelvin"] else "°C") if "en_kelvin" in entry and t.unit in ("K", "°C") else t


def unit_text(unit: str) -> str:
    """La unidad que da el motor, escrita bien."""
    u = str(unit)
    if u in ("", "1", "-", "adimensional", "SI", "varias") or u.startswith("según "):      # «SI», «según los datos»: la de lo que se haya dado
        return ""
    u = UNITS.get(u, u) if u not in ("m1", "n_N") else u
    for a, b in (("^2", "²"), ("^3", "³"), ("^4", "⁴"), ("^-1", "⁻¹"), ("^-3", "⁻³"), ("*", "·"), (" ", "·"), ("Ohm", "Ω"), ("ohm", "Ω")):
        u = u.replace(a, b)
    u = re.sub(r"(?<=[A-Za-z])([234])", lambda m: "²³⁴"[int(m[1]) - 2], u.replace("degC", "°C"))
    return re.sub(r"^u(?=[A-Z])", "µ", u)


__all__ = ["AT", "BY_TOPIC", "OUT", "SHORT", "SURE", "Term", "UNITS", "symbol", "term", "unit_text", "warm"]
