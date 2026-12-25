# SPDX-License-Identifier: MIT
"""Cómo se llaman en pantalla las operaciones de Física. El motor las conoce por su identificador."""

from __future__ import annotations

_TABLE = """
analisis_datos_discretos_1d|Velocidad y aceleración desde una tabla x(t)
integrar_aceleracion_1d|De la aceleración a la velocidad y la posición
componentes_intrinsecas|Aceleración tangencial y normal
movimiento_relativo_rotatorio|Movimiento relativo en un sistema que gira (Coriolis)
cinematica_polar|Velocidad y aceleración en polares
hodografa_trayectoria|Hodógrafa de una trayectoria
cruce_rio_relativo|Cruzar un río con corriente
calculadora_cinematica_general_3d|Cinemática en 3D
calculadora_cinematica_mru_mrua_parabolico|MRU, MRUA, caída libre y tiro parabólico
despeje_de_formulas|Fórmulas de un tema: da lo que sabes y halla lo demás
calculadora_moviment_circular_mcu_mcua|Movimiento circular (MCU y MCUA)
calculadora_fisica_relativista_especial|Relatividad especial: dilatación, contracción y energía
leyes_newton|Segunda ley de Newton
masa_variable_general|Cohete: masa variable
dinamica_inversa_fuerza_variable|Fuerza desde una tabla de posiciones
dinamica_inversa_analitica|Fuerza desde una posición polinómica
gravedad_efectiva|Gravedad a una altura
cuna_sin_rozamiento|Bloque sobre una cuña acelerada
friccion_viscosa_1d|Frenado viscoso
impulso_y_momento_lineal|Impulso y cantidad de movimiento
calculadora_dinamica_newton_general|Plano inclinado con rozamiento
curva_peraltada_rozamiento|Curva peraltada con rozamiento
escalera_apoyada_estatica|Escalera apoyada en una pared
viga_biapoyada_cargas|Viga biapoyada: reacciones, cortante y flector
equilibrio_general_2d|Equilibrio de fuerzas en el plano
equilibrio_general_3d|Equilibrio de fuerzas en el espacio
calculadora_energia_pozo_potencial_general|Curva de energía potencial U(x)
trabajo_y_potencia|Trabajo y potencia de una fuerza
trabajo_circulacion_poligonal|Circulación de una fuerza en un camino cerrado
analisis_pozo_potencial_1d|Equilibrios y puntos de retorno en U(x)
pendulo_vertical_huygens|Péndulo en un plano vertical
periodo_oscilacion_cuadratura|Periodo de una oscilación no armónica
despegue_cupula_esferica|Dónde despega un cuerpo de una cúpula
potencial_lennard_jones|Potencial de Lennard-Jones
talud_cilindrico_despegue|Deslizar por un talud cilíndrico
centro_de_masas_discreto|Centro de masas de varias partículas
calculadora_sistemes_particules_colisions_general|Colisiones y sistemas de partículas
centro_de_masas_continuo|Centro de masas de un semicírculo
momento_cinetico_sistema|Momento cinético de un sistema (König)
masa_reducida_y_dos_cuerpos|Problema de dos cuerpos y masa reducida
centro_masas_barra_no_uniforme|Centro de masas de una barra no uniforme
teorema_konig_energia|Energía cinética de un sistema (König)
energia_solido_rodante|Sólido que baja rodando: energía
colision_dos_cuerpos_1d|Choque en una dimensión
colision_masa_pesada|Choque contra un cuerpo muy pesado
choque_con_muelle_1d|Choque con un muelle
calculadora_solido_rigido_rodadura_general|Rodar o deslizar en un plano inclinado
tensor_inercia_rotacion_3d|Tensor de inercia de una caja
rotacion_libre_euler_general|Rotación libre de un sólido (Euler)
precesion_y_rotacion_libre|Precesión: giróscopo y peonza
momento_cinetico_particula|Momento cinético de una partícula
momento_fuerza_y_fuerzas_centrales|Momento de una fuerza y fuerzas centrales
rotacion_radio_variable|Giro con radio variable
momento_inercia_geometrias|Momento de inercia de cuerpos sencillos
teorema_steiner|Teorema de Steiner
momento_inercia_compuesto|Momento de inercia de una rueda con radios
rodadura_rueda|Rueda con tracción sin deslizar
rodadura_billar|Golpe a una bola de billar
rodadura_plano_inclinado|Rodar por un plano inclinado
frenado_zapata_cilindro|Frenar un cilindro con una zapata
atwood_con_inercia_polea|Máquina de Atwood con polea real
cilindro_deslizamiento_a_rodadura|De deslizar a rodar
oscilador_armonico_simple|Movimiento armónico simple
oscilador_amortiguado|Oscilador amortiguado
calculadora_ona_mecanica_corda|Onda en una cuerda
ecuacion_de_onda|Ecuación de una onda, con su fase
calculadora_ones_estacionaries_tubs|Ondas estacionarias en cuerdas y tubos
ondas_dispersion_viga|Ondas de flexión en una viga
oscilador_forzado_estacionario|Oscilador forzado y resonancia
osciladores_acoplados_modos_normales|Osciladores acoplados: modos normales
aislamiento_vibraciones_transmisibilidad|Aislar vibraciones
transmisibilidad_vibracion|Transmisibilidad de una vibración
membrana_circular_modos|Modos de una membrana circular
membrana_rectangular_modos|Modos de una membrana rectangular
calculadora_vibracions_ones_harmonica_optica|Oscilador, espejos y lentes
calculadora_acustica_i_decibels|Velocidad del sonido, intensidad y decibelios
calculadora_doppler_acustic|Efecto Doppler
acustica_potencia_directividad|Potencia acústica y directividad
batidos_ondas|Batidos
espectro_ruido_acustico|Sumar niveles de ruido por bandas
radiacion_stefan_boltzmann|Calor por radiación
calculadora_termodinamica_processos_cicles_general|Procesos y ciclos de un gas
equilibrio_termico_contacto|Mezcla y equilibrio térmico
conduccion_termica_fourier|Conducción de calor en una pared
conduccion_cilindrica_transitorio|Tubo que se calienta: conducción radial
ley_desplazamiento_wien|Ley de Wien
conveccion_termica|Convección
gas_ideal_estado|Ecuación del gas ideal
equiparticion_energia_gas|Energía y calores específicos de un gas
proceso_termodinamico|Proceso de un gas ideal
ciclo_carnot|Ciclo de Carnot
ciclo_otto|Ciclo Otto
oscilaciones_piston_gas|Pistón que oscila sobre un gas
variacion_entropia_gas_ideal|Variación de entropía de un gas
entropia_boltzmann|Entropía de Boltzmann
distribucion_maxwell_boltzmann_velocidades|Velocidades de las moléculas (Maxwell-Boltzmann)
distribucion_maxwell_boltzmann_energias|Energías de las moléculas (Maxwell-Boltzmann)
atmosfera_barometrica_distribucion|Presión y densidad con la altura
niveles_poblacion_boltzmann|Población de dos niveles
exergia_flujo_gas_ideal|Exergía de una corriente de gas
destruccion_exergia_proceso|Exergía destruida
balance_volumen_control_abierto|Volumen de control con varias corrientes
ciclos_termicos_avanzados|Ciclos Diesel, Brayton, Stirling y Rankine
propiedades_saturacion_agua|Agua y vapor en saturación
propiedades_sobrecalentado_agua|Vapor sobrecalentado
rankine_sobrecalentado|Ciclo Rankine con tablas de vapor
intercambiador_calor_ntu|Intercambiador de calor (NTU)
balance_volumen_control|Volumen de control: una entrada y una salida
numeros_adimensionales|Reynolds, Nusselt, Biot y otros números
aleta_e_intercambiador_cruzado|Aleta e intercambiador cruzado
cambio_fase_energia|Calor con cambio de fase
calculadora_gravitacio_kepler_orbites|Órbitas de Kepler
calculadora_maniobres_hohmann|Transferencia de Hohmann
calculadora_hidrostatica_arquimedes|Presión, prensa hidráulica y Arquímedes
navier_stokes_canal_2d|Flujo en un canal (Navier-Stokes)
calculadora_hidrodinamica_bernoulli_poiseuille|Bernoulli, Venturi y Poiseuille
calculadora_camp_gravitatori_newtonia|Satélites y campo gravitatorio
elasticidad_deformacion|Tracción, torsión y voladizo
elasticidad_poisson_corte|Módulos elásticos y Poisson
tensor_tensiones_2d|Círculo de Mohr y von Mises
tensor_tensiones_3d_principales|Tensiones principales en 3D
histeresis_magnetica_puntos|Ciclo de histéresis desde medidas
plasticidad_endurecimiento_puntos|Límite elástico desde un ensayo
fuerza_hidrostatica_plana|Fuerza del agua sobre una compuerta
vasos_comunicantes_estratificados|Vasos comunicantes con dos líquidos
tension_superficial_presion|Presión en gotas y burbujas
perdida_carga_darcy|Pérdida de carga en una tubería
mareas_potencial_efectivo|Mareas
potencial_efectivo_orbita|Potencial efectivo de una órbita
calculadora_electrostatica_continua_simetries|Ley de Gauss: esfera, cilindro y plano
calculadora_potencial_camp_3d_poisson|Del potencial V(x, y, z) al campo y la carga
canvi_base_cilindriques_esferiques|Cambiar un vector de coordenadas
dipol_electric_eixos|Dipolo eléctrico
cuerpos_en_el_plano|Cargas o masas en el plano: fuerza, trabajo y equilibrio
potencial_sistema_carregues_puntuals|Campo y potencial de varias cargas
multipolos_cargas_puntuales|Multipolos de un grupo de cargas
singularidades_campos_electrostaticos|Campo cerca de una carga: punto o esfera
energia_electrostica_sistema_puntual|Energía de un grupo de cargas
potencial_distribucions_continues_canoniques|Anillo, disco, plano, esfera e hilo cargados
calculadora_distribucio_lineal_general|Arcos y varillas cargados
calculadora_electromagnetisme_canonico_pau|Cargas, partículas e hilos (PAU)
calculadora_conductors_i_capacitat_general|Esfera y corteza conductoras
condensador_multicapa_dielectrics|Condensador con varios dieléctricos
escorca_dielectrica_carrega_puntual|Carga dentro de una corteza dieléctrica
condensador_amb_placa_conductora_intermitja|Meter una placa conductora en un condensador
equilibri_conductors_esferics_connectats|Dos esferas conductoras unidas
ruptura_dielectrica_van_der_graaff|Carga máxima antes de la chispa
capacitat_geometries_fonamentals|Capacidad de un condensador
energia_densitat_i_forca_condensador|Energía y fuerza en un condensador
associacio_condensadors_circuits|Condensadores en serie y en paralelo
reconnexio_condensadors_dissipacio|Unir dos condensadores cargados
condensador_amb_dielectric_polaritzacio|Meter un dieléctrico en un condensador
indicador_capacitiu_combustible|Medir un depósito con un condensador
conductor_bimetal_lic_coaxial_paral_lel|Conductor de dos metales
velocitat_deriva_densitat_corrent|Velocidad de deriva de los electrones
resistencia_geometria_temperatura|Resistencia, forma y temperatura
balanc_potencia_fem_bateria|Potencia de una batería real
maxima_transferencia_potencia|Máxima transferencia de potencia
associacio_resistencies_xarxes|Resistencias en serie y en paralelo
lleis_kirchhoff_malles_nusos|Leyes de Kirchhoff con dos mallas
transitori_circuit_rc_carrega_descarrega|Carga y descarga RC
adaptacio_galvanometre_amperimetre_voltimetre|De galvanómetro a amperímetro o voltímetro
espira_poligonal_regular_biot_savart|Campo en el centro de un polígono
calculadora_magnetostatica_corrents_general|Campo de espiras e hilos
forca_lorentz_particula_i_fil|Fuerza de Lorentz
moviment_carrega_camp_magnetic|Carga girando en un campo magnético
selector_velocitats_wien|Selector de velocidades
experiment_thomson_relacio_qm|Experimento de Thomson
espectrometre_masses_separacio_isotops|Espectrómetro de masas
ciclotro_energia_i_frequencia|Ciclotrón
moment_dipolar_magnetic_i_efecte_hall|Momento magnético y efecto Hall
biot_savart_carrega_i_element_corrent|Biot-Savart
espira_circular_i_bobina_helmholtz|Espira circular y bobinas de Helmholtz
camp_fil_rectilini_i_espira_poligonal|Campo de un hilo o una espira cuadrada
forca_entre_fils_paral_lels_i_balanca_corrent|Fuerza entre hilos paralelos
llei_ampere_geometries_simetriques|Ley de Ampère: hilo, toroide y lámina
solenoide_camp_interior_i_extrems|Campo de un solenoide
magnetisme_materia_susceptibilitat_curie|Magnetismo en la materia
cable_coaxial_energia_magnetica_densitat|Coaxial: energía e inductancia
cable_coaxial_poynting_dissipacio|Coaxial: Poynting y efecto Joule
cilindre_corrent_azimutal_faraday_poynting|Cilindro con corriente variable
calculadora_induccio_i_acoblament_general|Inducción: espira que gira y circuito RL
llei_faraday_camp_induit_no_conservatiu|Campo eléctrico inducido
fem_moviment_vareta_rails_frenat|Varilla sobre raíles
generador_corrent_altern_i_bobina_giratoria|Generador de corriente alterna
autoinduccio_geometries_canoniques|Autoinducción de una bobina
inductancia_mutua_solenoides|Inductancia mutua
energia_densitat_magnetica_inductor|Energía de un inductor
transitori_circuit_rl_i_superconductivitat|Transitorio RL y flujo cuantizado
calculadora_ona_plana_general|Onda plana en 3D
potenciales_gauge|Potenciales y elección de gauge
verificacion_contorno_interfaz|Comprobar condiciones de contorno
campo_cercano_lejano_dipolo|Campo cercano y lejano de una antena
calculadora_polsos_electromagnetics|Pulso electromagnético: energía y alcance
calculadora_medis_estratificats_slabs|Reflexión en una lámina
calculadora_poynting_i_medis_general|Balance de Poynting en conductores
calculadora_sensors_triangulacio_multicami|Sensores y triangulación
calculadora_camps_curvilinis_i_vectors|Descomponer un vector
enlace_optico_modulado|Presupuesto de un enlace óptico
calculadora_polaritzacio_i_cascada_retardadors|Polarización y cascada de láminas
corrent_desplacament_camp_induit_condensador|Corriente de desplazamiento
equacions_maxwell_sistema_integral|Ecuaciones de Maxwell y velocidad de la luz
ona_electromagnetica_plana_relacions|Relaciones E, B, longitud de onda y frecuencia
profundidad_penetracion_em|Profundidad de penetración
vector_poynting_i_intensitat|Vector de Poynting e intensidad
pressio_radiacio_i_propulsio_fotonica|Presión de radiación
antena_dipol_radiacio_i_espectre|Antena dipolo y antena de espira
operadors_diferencials_maxwell|Divergencia y rotacional de un campo
ona_pulsada_parametres_i_fwhm|Tren de pulsos: potencias y anchura
ona_plana_direccio_arbitraria_i_retards|Onda plana y retardos entre sensores
lamina_corrent_emissio_ones_hertz|Lámina de corriente que emite ondas
transformacio_camps_coordenades_curvilinies|Cambiar un campo de coordenadas
descomposicio_vectorial_i_projeccio|Proyección de un vector sobre otro
conversio_temporal_fasorial_i_poynting|Del tiempo al fasor, y Poynting medio
espectre_freq_i_propagacio_medi|Longitud de onda en un medio
ona_plana_1d_harmonico_medi|Onda plana en un eje
ona_plana_3d_complexa_transversalitat|Onda plana con componentes complejas
inversio_parametres_ona_plana_i_potencia|Hallar una onda desde su potencia
ona_plana_medi_permetivitat_i_potencia_ajustada|Onda en un dieléctrico con potencia dada
ona_plana_triada_ortogonal_camp_i_propagacio|Dirección de propagación desde E y H
flux_potencia_superficie_finita_apertura|Potencia que cruza una apertura
reconstruccio_ona_restriccions_geometriches|Hallar una onda desde sus condiciones
ona_plana_condicions_contorn_fase_i_polaritzacio|Polarización desde la potencia y un cero
condiciones_contorno_em_general|Condiciones de contorno en una interfaz
calculadora_emissio_superficial_corrent|Emisión de una lámina de corriente
calculadora_snell_reflexio_total|Refracción, reflexión total y prisma
calculadora_lents_primes_i_dioptres|Lentes y dioptrios
calculadora_optica_matricial_abcd|Matrices ABCD
instrumentos_opticos_aumentos|Lupa, telescopio y microscopio
aberracion_esferica_lente|Aberración esférica de una lente
aberracion_cromatica_lente|Aberración cromática de una lente
dispersion_vidrio_catalogo|Dispersión de un vidrio del catálogo
aberraciones_seidel_aplicacion|Frente de onda con aberraciones de Seidel
seidel_desde_traza_paraxial|Seidel desde un trazado paraxial
seidel_desde_geometria|Seidel desde la geometría de las lentes
seidel_con_stop_desplazado|Seidel al mover el diafragma
seidel_stop_desde_posicion|Seidel según dónde está el diafragma
trazado_optico_completo|Trazado de rayos: superficies esféricas
trazado_optico_conico|Trazado de rayos: superficies cónicas
sensibilidad_tolerancias_optica|Sensibilidad a errores de montaje
presupuesto_tolerancias_optica|Presupuesto de tolerancias
presupuesto_tolerancias_correlacionado|Presupuesto de tolerancias correlacionado
epsilon_stop_trazado_exacto|Desplazamiento del diafragma, trazado exacto
trazado_optico_asferico|Trazado de rayos: superficies asféricas
trazado_optico_skew_3d|Trazado de rayos en 3D
calculadora_interferencia_young_films|Doble rendija y películas delgadas
calculadora_difraccio_fraunhofer_i_xarxes|Difracción: rendija, abertura y red
calculadora_polaritzacio_malus_brewster|Malus y Brewster
actividad_optica|Actividad óptica de una disolución
difraccio_obertura_i_criteri_ona_plana|¿Se puede tratar como onda plana?
calculadora_radiacio_cos_negre_planck|Cuerpo negro
calculadora_efecte_fotoelectric_compton|Efecto fotoeléctrico y Compton
calculadora_schrodinger_pou_i_tunel|Pozo infinito y efecto túnel
calculadora_semiconductors_fermi_i_dopatge|Semiconductor dopado y nivel de Fermi
calculadora_fisica_nuclear_i_particules|Átomo de Bohr, núcleo y desintegración
secciones_eficaces_reaccion|Sección eficaz desde datos
semiconductor_canonico|Semiconductor del catálogo
banda_parabolica_dos|Banda parabólica y densidad de estados
transporte_semiconductor_canonico|Conductividad y Hall en un semiconductor
union_pn_canonica|Unión PN
heterounion_bandas|Heterounión: escalones de banda
recombinacion_srh|Recombinación por trampas (SRH)
contacto_metal_semiconductor|Contacto metal-semiconductor
superconductor_criticos|Superconductor: valores críticos
cristalografia_reticular|Red cristalina e índices de Miller
difusion_arrhenius|Difusión en un sólido
vacantes_concentracion|Vacantes en un cristal
magnetizacion_langevin_brillouin|Magnetización de Langevin y Brillouin
viscoelasticidad_kelvin_voigt|Fluencia de un material viscoelástico
histeresis_play_preisach_elemental|Histéresis de Preisach
histeresis_preisach_campo_medio|Histéresis de Preisach con campo medio
fracciones_fase_palanca|Regla de la palanca
masas_efectivas_dos|Masa efectiva desde la densidad de estados
cuasi_fermi_no_equilibrio|Niveles de cuasi-Fermi
niveles_atomicos_hidrogenoides|Niveles de un átomo tipo hidrógeno
colision_relativista_conservacion|Choque elástico relativista
niveles_moleculares_rotovibracionales|Molécula diatómica: rotor rígido y oscilador
niveles_moleculares_acoplados|Molécula diatómica: vibración y rotación acopladas
niveles_moleculares_anarmonicos|Molécula diatómica: anarmonicidad
niveles_moleculares_distorsion_centrifuga|Molécula diatómica: distorsión centrífuga
niveles_moleculares_orden_superior|Molécula diatómica: segundo orden
niveles_moleculares_tercer_orden|Molécula diatómica: tercer orden
niveles_moleculares_cuarto_orden|Molécula diatómica: cuarto orden
niveles_moleculares_quinto_orden|Molécula diatómica: quinto orden
niveles_moleculares_sexto_orden|Molécula diatómica: sexto orden
niveles_moleculares_dunham_completo|Molécula diatómica: desarrollo de Dunham
umbral_produccion_relativista|Energía umbral para crear partículas
oscilador_cuantico_armonico|Oscilador cuántico
operadores_escalera_armonico|Operadores escalera
operadores_momento_angular|Momento angular cuántico
rotor_rigido_energetico|Rotor rígido
particula_caja_3d|Partícula en una caja 3D
degeneracion_sistema_cuantico|Degeneración de un nivel
esperanzas_hidrogenoides|Valores medios en el átomo de hidrógeno
pozo_finito_1d_enlazados|Pozo finito
oscilador_3d_isotropo|Oscilador cuántico en 3D
acoplamiento_momento_angular|Sumar dos momentos angulares
colision_relativista_creacion|Choque relativista que crea masa
colision_relativista_multicuerpo|Choque relativista con varios productos
colision_relativista_multicuerpo_laboratorio|Varios productos, visto desde el laboratorio
energia_enlace_desde_ame|Energía de enlace de un núcleo
valor_q_ame|Valor Q de una reacción nuclear
secciones_eficaces_235u_evaluadas|Sección eficaz del uranio 235
colision_relativista_dinamica|Choque relativista elástico: ángulos
colision_relativista_dinamica_inelastica|Choque relativista inelástico: ángulos
decaimiento_cascada_tres_cuerpos|Desintegración en tres cuerpos
sistema_dos_estados_cuantico|Sistema de dos estados
sistema_tres_niveles_cuantico|Sistema de tres niveles
sistema_n_niveles_cuantico|Sistema de N niveles
esferes_conductores_closca_connexio_terra|Esfera y corteza con conexión a tierra
densitat_volum_no_uniforme_esfera_cilindre|Carga en volumen no uniforme
distribucio_lineal_no_uniforme_arc_varetes|Arco con carga no uniforme
potencial_polinomic_i_flux_cub|Potencial polinómico y flujo por un cubo
fil_indefinit_espira_rectangular_forca_i_fem|Hilo y espira rectangular
solenoide_amb_espira_giratoria_acoblament|Bobina que gira dentro de un solenoide
ona_electromagnetica_propagacio_arbitraria|Onda con un perfil cualquiera
calculadora_incidencia_oblicua_i_conductors|Incidencia oblicua
calculadora_guia_ones_rectangular_i_slab|Guía de ondas
calculadora_medis_amb_perdues_general|Medio con pérdidas
incidencia_normal_dielectric_reflexio_transmissio|Incidencia normal entre dos medios
multiples_reflexions_slab_dielectric|Ecos dentro de una lámina
radar_pulsat_abast_atenuacio_i_ambiguitat|Alcance de un radar pulsado
triangulacio_radar_directe_i_reflexio_terra|Altura de un avión por eco en el suelo
escalfament_termic_pols_electromagnetic|Calentar con un pulso
fibra_optica_parametros|Fibra óptica: apertura, modos y pérdidas
litografia_resolucion_dosis|Litografía: resolución y foco
guia_canal_efectivo|Guía plana: índice efectivo
fibra_dispersion_modal|Dispersión en una fibra
propagacion_errores|Propagar errores
estadistica_experimental|Media y error de varias medidas
regresion_experimental|Recta de regresión con incertidumbre
calibracion_instrumento|Calibrar un instrumento
integrador_edo_convergencia|Euler y RK4: orden de convergencia
simulacion_calor_1d_explicita|Calor en una barra, paso a paso
simulacion_calor_2d_explicita|Calor en una placa, paso a paso
"""

TITLES: dict[str, str] = dict(line.split("|") for line in _TABLE.strip().splitlines())

__all__ = ["TITLES"]
