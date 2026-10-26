# Matriz trazable de Circuitos: ítem del spec → símbolo → pruebas

> **Generado** por `tests/circuits_matriz_logica.py --write` a partir de `tests/circuits_matriz_datos.py` y del spec. No se edita a mano: la puerta `tests/test_circuits_matriz_trazable.py` falla si este fichero no coincide.

## Qué es y qué no es

* Es un **enlace verificable**: el ítem aparece en el spec, el símbolo enlazado existe en el código (comprobado por AST) y al menos un fichero de prueba lo menciona y nombra su módulo. Para los módulos `metodo_*` de CI-1 (puntos de entrada genéricos `ejecuta`/`aplicable`) basta que la prueba importe el módulo: evidencia más débil.
* **No** prueba que el ítem esté completo ni que el resultado sea correcto. Un símbolo puede cubrir solo una parte del ítem; eso va en la columna «Límite».
* `SIN_ENLACE` **no** significa «no implementado»: significa que no se ha identificado por nombre un símbolo que lo implemente. Puede existir bajo otro nombre.
* La columna «Indicio de oráculo» solo mira si el nombre del fichero de prueba sugiere un oráculo o verificación independiente (`oraculo`, `ngspice`, `verific`, `auditoria`, `canonic`). **No está evaluada ítem por ítem.**
* Los ids `CI-*` tienen varios significados en el spec (bloque, familia, tipo de catálogo; §22). Esta matriz usa solo los de familia `CI-CCE/AC/DEV/AN/RF/PW/ME/CT`.

## Recuento

| Concepto | Ítems |
|---|---|
| En alcance (ítems con id en el spec) | 260 |
| `ENLAZADO` (símbolo existente y referenciado por pruebas) | 260 |
| · de ellos, con límite declarado | 114 |
| `SIN_PRUEBA` (símbolo existente, ninguna prueba lo menciona) | 0 |
| `SIN_ENLACE` (sin símbolo identificado) | 0 |
| Con indicio de oráculo por nombre de fichero | 20 |
| Excluidos del recuento | 1 |
|   · `CI-CCE-1` | mención de rango («CI-CCE-1…10») en la nota de ids ambiguos, no un ítem |

Los ítems no se pueden dar por «ejecutados y pasando» desde esta tabla: el resultado de las pruebas se anota en el CHANGELOG y en los gates, no aquí.

### Por familia

| Familia | Ítems | ENLAZADO | SIN_PRUEBA | SIN_ENLACE |
|---|---|---|---|---|
| CCE · Circuitos y Componentes Electrónicos | 35 | 35 | 0 | 0 |
| AC · Análisis de Circuitos | 46 | 46 | 0 | 0 |
| DEV · Dispositivos | 41 | 41 | 0 | 0 |
| AN · Electrónica analógica | 57 | 57 | 0 | 0 |
| RF · Alta frecuencia | 24 | 24 | 0 | 0 |
| PW · Energía y tecnología | 26 | 26 | 0 | 0 |
| ME · Medida e incertidumbre | 16 | 16 | 0 | 0 |
| CT · Control | 15 | 15 | 0 | 0 |

## CCE · Circuitos y Componentes Electrónicos

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-CCE-01` | Leyes de Kirchhoff, potencia y signos | `c.invariantes:kcl`<br>`c.invariantes:kvl`<br>`c.invariantes:balance_potencias`<br>`c.solver:resolver_dc` | `test_circuits_auditoria.py`<br>`test_circuits_ci1.py`<br>`test_circuits_ci31_recortadores.py`<br>(+2) | ENLAZADO | — | `test_circuits_auditoria.py` |
| `CI-CCE-02` | Resistencia equivalente, serie/paralelo, Δ–Y | `c.metodo_reduccion:ejecuta`<br>`c.calc_dc:calc_serie_paralelo`<br>`c.calc_dc:calc_delta_y` | `test_circuits_ci1.py`<br>`test_circuits_ci8.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-03` | Divisor de tensión y de corriente; efecto de carga | `c.calc_dc:calc_divisor` | `test_circuits_ci8.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-04` | Fuentes equivalentes, elementos superfluos | `c.metodo_thevenin:ejecuta_norton`<br>`c.circuitos_basicos:calc_fuente_equivalente`<br>`c.circuitos_basicos:calc_elemento_superfluo` | `test_circuits_ci1.py`<br>`test_circuits_ci36_circuitos_basicos.py` | ENLAZADO | fuentes ideales; superfluos solo los dos casos clásicos (R en serie con I, R en paralelo con V) | no evaluado |
| `CI-CCE-05` | Tensiones de nodo (con supernodos y dependientes) | `c.metodo_nodal:ejecuta` | `test_circuits_ci1.py`<br>`test_circuits_ci31_recortadores.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-06` | Corrientes de malla (supermallas) | `c.metodo_mallas:ejecuta` | `test_circuits_ci1.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-07` | Comparar métodos (nodal vs malla vs superposición) | `c.selector:elige` | `test_circuits_ci1.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-08` | Superposición | `c.metodo_superposicion:ejecuta` | `test_circuits_ci1.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-09` | Thevenin y Norton | `c.metodo_thevenin:ejecuta_thevenin`<br>`c.metodo_thevenin:ejecuta_norton` | `test_circuits_ci1.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-10` | Máxima transferencia de potencia | `c.calc_dc:calc_thevenin_carga` | `test_circuits_ci8.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-11` | Transferencia de señal: ganancias, Rin, Rout, efectos de carga | `c.mna_simbolico:transferencia_mna`<br>`ac.impedance:measure_port` | `test_circuits_mna_simbolico_limites.py`<br>`test_f8d5_impedance.py`<br>`test_f8d8_ac_resonance.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-CCE-12` | Linealidad y sensibilidad básica | `mna.sensitivity:solve_dc_sensitivity` | `test_e04_explainable_engineering_deep.py`<br>`test_f8m_analysis.py`<br>`test_f8n_lab_engines.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-13` | Op-amp ideal en zona lineal: configuraciones básicas | `c.calc_opamp:calc_opamp` | `test_circuits_ci8.py` | ENLAZADO | op-amp ideal únicamente | no evaluado |
| `CI-CCE-14` | Op-amp con saturación y comparadores; Schmitt; característica de transferencia | `c.calc_analogico:calc_schmitt`<br>`c.circuitos_basicos:calc_opamp_caracteristica` | `test_circuits_ci36_circuitos_basicos.py`<br>`test_circuits_ci8_ola4.py` | ENLAZADO | op-amp ideal con saturación simétrica ±Vsat; sin offset, ganancia finita ni slew-rate | no evaluado |
| `CI-CCE-15` | Diodo ideal y tabla de estados | `c.tramos:solve_piecewise`<br>`c.tramos:panel_hipotesis` | `test_circuits_ci2_tramos.py`<br>`test_circuits_ci31_recortadores.py`<br>`test_circuits_ci9_hipotesis.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-16` | Diodo `V_γ` (`+R_s`): característica de transferencia `V_o(V_i)` y señal triangular | `c.tramos:caracteristica_i_v`<br>`c.tramos:barrido_caracteristica` | `test_circuits_ci2_barrido.py`<br>`test_circuits_ci7_iv.py`<br>`test_circuits_ci9_diodo_circuito.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-17` | Zener (reguladores) y diodo con tres estados | `c.calc_dispositivos:calc_zener`<br>`c.circuitos_basicos:calc_zener_tres_estados` | `test_circuits_ci36_circuitos_basicos.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | zener ideal V_z/V_f; carga resistiva | no evaluado |
| `CI-CCE-18` | Diodo exponencial: punto de trabajo (Shockley) | `mna.diode:shockley_current`<br>`mna.nonlinear:solve_nonlinear_dc` | `test_circuits_ci27_teoremas.py`<br>`test_circuits_ci32_inversor_mos.py`<br>`test_e01_explainable_expansion.py`<br>(+12) | ENLAZADO | — | no evaluado |
| `CI-CCE-19` | Recortadores, rectificación elemental y limitadores | `c.calc_dispositivos:calc_rectificador`<br>`c.tramos:solve_piecewise` | `test_circuits_ci2_tramos.py`<br>`test_circuits_ci31_recortadores.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-20` | BJT: punto de trabajo en DC (zonas) | `c.calc_dispositivos:calc_bjt_q`<br>`mna.bjt:bjt_terminal_currents` | `test_circuits_ci27_teoremas.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py`<br>(+2) | ENLAZADO | — | no evaluado |
| `CI-CCE-21` | BJT: diseño del punto de trabajo (elegir R) | `c.calc_dispositivos:calc_bjt_q`<br>`c.polarizacion_bjt:calc_bjt_diseno` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | criterio I_2 = k·I_B con V_E por defecto V_CC/10; región activa y V_BE fijo | no evaluado |
| `CI-CCE-22` | BJT emisor común: pequeña señal, ganancia, `Rin`, `Rout` | `c.calc_dispositivos:calc_bjt_ps`<br>`ac.small_signal:solve_small_signal_ac` | `test_circuits_ci8_ola3.py`<br>`test_e03_explainable_engineering.py`<br>`test_f8j_small_signal_ac.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-CCE-23` | EC con `R_E` parcialmente desacoplada | `c.etapas:calc_ec_re_parcial` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-24` | Potenciómetro en el emisor: hallar el parámetro `x` | `c.etapas:calc_potenciometro_emisor` | `test_circuits_ci25_etapas.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-25` | Margen dinámico de la salida (BJT) | `c.etapas:calc_margen_dinamico_bjt` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-26` | Colector común, base común, seguidores | `ac.small_signal:solve_small_signal_ac`<br>`c.polarizacion_bjt:calc_bjt_configuraciones` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_e03_explainable_engineering.py`<br>(+4) | ENLAZADO | híbrido-π sin r_o ni capacidades | no evaluado |
| `CI-CCE-27` | Condensadores de acoplo/desacoplo y fuentes DC en pequeña señal | `ac.small_signal:solve_small_signal_ac`<br>`c.dibujo:a_pequena_senal` | `test_circuits_ci3.py`<br>`test_e03_explainable_engineering.py`<br>`test_f8j_small_signal_ac.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-CCE-28` | BJT en conmutación (saturación como interruptor) | `c.control_carga:solve_conmutacion_bjt` | `test_circuits_ci9_conmutacion_bjt.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-29` | Característica V-I de bipolos y recta de carga | `c.tramos:caracteristica_i_v`<br>`c.trazador:traza_diodo` | `test_circuits_ci7_iv.py`<br>`test_circuits_ci7_trazador.py`<br>`test_circuits_ci9_diodo_circuito.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-30` | Errores de intrusismo de instrumentos (multímetro, osciloscopio) | `c.instrumentos:calc_intrusismo`<br>`c.instrumentos:calc_senal_osciloscopio` | `test_circuits_ci26_instrumentos.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-31` | Simulación con PSPICE: netlist, `.OP`, Tellegen | `c.spice:genera_spice`<br>`c.simulacion:corre` | `test_circuits_auditoria.py`<br>`test_circuits_ci2_laplace_circuito.py`<br>`test_circuits_ci6_sim.py`<br>(+2) | ENLAZADO | — | `test_circuits_auditoria.py` |
| `CI-CCE-32` | Linealidad y clasificación de teoremas aplicables | `c.teoremas:clasifica_elemento`<br>`c.teoremas:teoremas_aplicables`<br>`c.teoremas:verifica_superposicion` | `test_circuits_ci27_teoremas.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-33` | Circuitos con varias no linealidades combinadas | `mna.nonlinear:solve_nonlinear_dc` | `test_circuits_ci32_inversor_mos.py`<br>`test_e01_explainable_expansion.py`<br>`test_e01r_hardening.py`<br>(+11) | ENLAZADO | — | no evaluado |
| `CI-CCE-34` | Códigos de colores, series E, tolerancias, potencia nominal | `c.calc_ac:calc_colores`<br>`c.calc_dc:calc_serie_e`<br>`c.calc_unidades:calc_tolerancias` | `test_circuits_ci8.py`<br>`test_circuits_ci8_ola2.py` | ENLAZADO | — | no evaluado |
| `CI-CCE-35` | Práctica con osciloscopio y generador | `c.instrumentos:calc_senal_osciloscopio` | `test_circuits_ci26_instrumentos.py` | ENLAZADO | práctica de laboratorio: solo la parte calculable (lectura y errores del osciloscopio) | no evaluado |

## AC · Análisis de Circuitos

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-AC-01` | Linealización: del característico al modelo, punto de trabajo y validez | `c.dibujo:a_pequena_senal`<br>`ac.operating_point:ACOperatingPoint`<br>`c.dispositivos_ext:calc_linealizacion` | `test_circuits_ci3.py`<br>`test_circuits_ci34_dispositivos_ext.py`<br>`test_e04_explainable_engineering_deep.py`<br>(+7) | ENLAZADO | — | no evaluado |
| `CI-AC-02` | Diodo en pequeña señal (`r_d`) con condensadores de acoplo | `ac.small_signal:DiodeSmallSignalParams`<br>`ac.small_signal:solve_small_signal_ac` | `test_e03_explainable_engineering.py`<br>`test_f8j_small_signal_ac.py`<br>`test_f8k_additional_semiconductors.py`<br>(+2) | ENLAZADO | — | no evaluado |
| `CI-AC-03` | BJT: modelo de pequeña señal (híbrido-π y T), parámetros | `ac.small_signal:BJTSmallSignalParams`<br>`c.etapas:calc_bjt_modelos` | `test_circuits_ci33_extras.py` | ENLAZADO | híbrido-π y modelo T sin r_b, r_c ni capacidades | no evaluado |
| `CI-AC-04` | MOSFET: punto de trabajo en DC (resolución cuadrática) | `mna.mosfet:mos_operating_point`<br>`c.calc_dispositivos:calc_mos_q`<br>`c.dispositivos_ext:calc_mos_q_rs` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py`<br>`test_e04_explainable_engineering_deep.py` | ENLAZADO | — | no evaluado |
| `CI-AC-05` | MOS: diseño del divisor de polarización (`R_B/R_A` para `V_GSQ`) | `c.calc_dispositivos:calc_mos_q`<br>`c.calc_dc:calc_divisor_diseno`<br>`c.dispositivos_ext:calc_mos_diseno` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola2.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-AC-06` | Etapa fuente común con degeneración: `g_m`, circuito de pequeña señal y ganancia `A_v0` | `c.calc_dispositivos:calc_mos_ps`<br>`ac.small_signal:MOSFETSmallSignalParams` | `test_circuits_ci8_ola3.py` | ENLAZADO | degeneración: no identificada | no evaluado |
| `CI-AC-07` | `R_in`, `R_out` y ganancia con carga y fuente (modelo de amplificador) | `ac.impedance:measure_port`<br>`c.simbolico_incremental:funcion_transferencia_incremental` | `test_circuits_simbolico_incremental.py`<br>`test_f8d5_impedance.py`<br>`test_f8d8_ac_resonance.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-AC-08` | Recta de carga en pequeña señal y margen dinámico (MOS) | `c.etapas:calc_margen_dinamico_mos` | `test_circuits_ci25_etapas.py` | ENLAZADO | — | no evaluado |
| `CI-AC-09` | Efecto del punto de conexión del condensador de desacoplo (A↔B) | `c.etapas:calc_efecto_desacoplo` | `test_circuits_ci25_etapas.py` | ENLAZADO | — | no evaluado |
| `CI-AC-10` | Misma etapa con salida en otro terminal (seguidor/drenador común) y clasificación | `c.etapas:clasifica_etapa`<br>`c.etapas:calc_etapa_mos` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | — | no evaluado |
| `CI-AC-11` | Comprobación de diseño del acoplamiento (`R_g` vs `R_in`, `R_L` vs `R_out`) | `c.etapas:calc_acoplamiento` | `test_circuits_ci25_etapas.py` | ENLAZADO | — | no evaluado |
| `CI-AC-12` | BJT en configuraciones EC/CC/BC con `R_s`, `R_L`, parámetros de dos puertos | `ac.twoport:h_parameters`<br>`ac.small_signal:solve_small_signal_ac`<br>`c.polarizacion_bjt:calc_bjt_configuraciones` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_e03_explainable_engineering.py`<br>(+5) | ENLAZADO | híbrido-π sin r_o ni capacidades | no evaluado |
| `CI-AC-13` | Verificación de zona del transistor tras el cálculo (saturación, tríodo, corte) | `mna.mosfet:mos_region`<br>`mna.jfet:jfet_region`<br>`c.invariantes:regiones` | `test_circuits_ci25_etapas.py`<br>`test_f8k_additional_semiconductors.py`<br>`test_mathlab_circuits_ci0.py` | ENLAZADO | — | no evaluado |
| `CI-AC-14` | Carga/descarga RC y RL con una conmutación | `c.transitorio:solve_transitorio`<br>`c.calc_tiempo:calc_rc_tau` | `test_circuits_ci2_transitorio.py`<br>`test_circuits_ci8.py` | ENLAZADO | — | no evaluado |
| `CI-AC-15` | Conmutaciones múltiples (t0, t1, retorno) y constantes distintas por tramo | `c.transitorio:solve_transitorio` | `test_circuits_ci2_transitorio.py` | ENLAZADO | — | no evaluado |
| `CI-AC-16` | Con fuentes de corriente y condensador en estructura mixta (Thevenin del almacenador) | `c.transitorio:solve_transitorio` | `test_circuits_ci2_transitorio.py` | ENLAZADO | — | no evaluado |
| `CI-AC-17` | RL y estructuras con bobina (corriente continua) | `c.transitorio:solve_transitorio` | `test_circuits_ci2_transitorio.py` | ENLAZADO | — | no evaluado |
| `CI-AC-18` | Dos interruptores con C y L simultáneos (circuitos desacoplados) | `c.transitorio:solve_transitorio` | `test_circuits_ci2_transitorio.py` | ENLAZADO | — | no evaluado |
| `CI-AC-19` | Condensador con diodo: estado antes, justo después, expresión y instante de cambio | `c.transitorio:solve_con_diodos` | `test_circuits_ci2_diodo_t.py` | ENLAZADO | — | no evaluado |
| `CI-AC-20` | Diodos y zener con condensador, dos diodos | `c.transitorio:solve_con_diodos` | `test_circuits_ci2_diodo_t.py` | ENLAZADO | — | no evaluado |
| `CI-AC-21` | Rectificador con filtro capacitivo: conducción y rizado | `c.calc_dispositivos:calc_rectificador` | `test_circuits_ci8_ola3.py` | ENLAZADO | rizado y conducción: sin simulación temporal propia | no evaluado |
| `CI-AC-22` | Instante de cruce: V_C(t*) = umbral | `c.transitorio:solve_con_diodos` | `test_circuits_ci2_diodo_t.py` | ENLAZADO | — | no evaluado |
| `CI-AC-23` | Circuito transformado de Laplace con condiciones iniciales | `c.laplace_circuito:resolver_laplace` | `test_circuits_ci2_laplace_circuito.py` | ENLAZADO | — | no evaluado |
| `CI-AC-24` | Función de transferencia `H(s)` de un circuito (pasivo, op-amp ideal, con dependientes) | `c.simbolico:funcion_transferencia`<br>`c.mna_simbolico:transferencia_mna` | `test_circuits_barrido_jw.py`<br>`test_circuits_ci2_jw.py`<br>`test_circuits_mna_dependientes.py`<br>(+6) | ENLAZADO | TOPE_MNA = 8 incógnitas | no evaluado |
| `CI-AC-25` | Forma de `H(s)` y tipo de respuesta frecuencial «sin calcular» | `c.bode:FormaBode` | `test_circuits_ci2_bode.py`<br>`test_circuits_ci7_asintotas.py` | ENLAZADO | — | no evaluado |
| `CI-AC-26` | Respuesta libre/forzada, ZIR/ZSR y clasificación según polos | `ct.statespace:classify_eigenvalues`<br>`c.circuitos_basicos:calc_zir_zsr` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_circuits_ci36_circuitos_basicos.py`<br>`test_f8p1_control_ci12_classification.py` | ENLAZADO | RLC serie con escalón; otras redes: por resolver_laplace (polos racionales) | no evaluado |
| `CI-AC-27` | Condición para sinusoide mantenida (oscilación): parámetro `K` de una fuente dependiente | `ct.stability:routh_gain_range` | `test_f8p1_control_ci12_oraculos.py`<br>`test_f8p1_control_ci12_routh.py` | ENLAZADO | — | `test_f8p1_control_ci12_oraculos.py` |
| `CI-AC-28` | Respuesta impulsional y al escalón | `ct.response:step_response`<br>`ct.response:impulse_response` | `test_f8p1_control.py`<br>`test_f8p1_control_ci12_discrete_analysis.py`<br>`test_f8p1_control_ci12_oraculos.py`<br>(+2) | ENLAZADO | — | `test_f8p1_control_ci12_oraculos.py` |
| `CI-AC-29` | Variables de estado: ecuaciones de estado, forma canónica y autovalores = polos | `ct.statespace:tf_to_ss`<br>`ct.statespace:ss_eigenvalues`<br>`c.control_bridge:circuito_a_transferencia` | `test_f8p1_control.py`<br>`test_f8p1_control_ci12_bridge.py`<br>`test_f8p1_control_ci12_discrete.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-AC-30` | Estabilidad (Routh, polos en el semiplano izquierdo) | `ct.stability:routh_of_poly` | `test_f8p1_control.py`<br>`test_f8p1_control_ci12_routh.py` | ENLAZADO | — | no evaluado |
| `CI-AC-31` | Respuesta a excitaciones generales (rampa, exponencial, pulsos) y convolución | `c.respuesta_general:calc_excitacion_general` | `test_circuits_ci28_respuesta_general.py` | ENLAZADO | — | no evaluado |
| `CI-AC-32` | Régimen permanente sinusoidal con circuito transformado fasorial | `c.fasores:solve_fasorial` | `test_circuits_auditoria.py`<br>`test_circuits_ci2_fasores.py` | ENLAZADO | — | `test_circuits_auditoria.py` |
| `CI-AC-33` | Potencia compleja, activa y reactiva; potencia entregada por una fuente u op-amp | `ac.power:analyze_power` | `test_f8d4_ac_power.py`<br>`test_f8e_dependent_sources.py`<br>`test_f8f_ideal_opamp.py`<br>(+1) | ENLAZADO | — | no evaluado |
| `CI-AC-34` | Resonancia serie y paralelo, factor de calidad, sintonizable | `ac.resonance:scan_resonance`<br>`ac.resonance:quality_from_bandwidth` | `test_f8d8_ac_resonance.py`<br>`test_f8g_twoport_transformer.py` | ENLAZADO | — | no evaluado |
| `CI-AC-35` | Series de Fourier y señales periódicas a través de filtros | `c.respuesta_general:calc_fourier_filtro` | `test_circuits_ci28_respuesta_general.py` | ENLAZADO | series de Fourier de formas periódicas clásicas a través de H(s); frontera con SIGNALS_LAB | no evaluado |
| `CI-AC-36` | Bode directo: asintótico y real a partir de `H(s)` | `c.bode:magnitud_asintotica`<br>`c.bode:magnitud_real`<br>`ac.bode:analyze_bode` | `test_circuits_ci2_bode.py`<br>`test_f8d6_bode.py`<br>`test_f8d8_ac_resonance.py`<br>(+2) | ENLAZADO | — | no evaluado |
| `CI-AC-37` | Bode inverso: de un diagrama a `H(s)` y diagrama polos-ceros | `c.sintesis:sintesis_inversa` | `test_circuits_ci2_bode.py` | ENLAZADO | — | no evaluado |
| `CI-AC-38` | Síntesis: proponer un circuito que implemente `H(s)` (sin valores) | `c.sintesis:sketch_rc` | `test_circuits_ci2_bode.py` | ENLAZADO | solo estructuras RC | no evaluado |
| `CI-AC-39` | Notch (rechaza banda): Twin-T, Wien y reconocimiento de topología | `c.analisis_filtros:calc_notch`<br>`c.analisis_filtros:calc_twin_t`<br>`c.analisis_filtros:reconoce_notch` | `test_circuits_ci29_filtros.py`<br>`test_circuits_twin_t_notch_mpmath.py` | ENLAZADO | — | no evaluado |
| `CI-AC-40` | Filtros activos con op-amp: tipo, `ω_0`, `Q`, ganancia | `c.filtros:disena_filtro`<br>`c.calc_analogico:calc_sallen_key` | `test_circuits_ci8_ola4.py`<br>`test_circuits_ci9_filtros.py`<br>`test_circuits_ci9_filtros_ceros.py`<br>(+9) | ENLAZADO | — | `test_circuits_ci9_filtros_ngspice.py` |
| `CI-AC-41` | Tipo de respuesta según relaciones de componentes (efecto de `R_4/R_3` y `C_1=C_2`) | `c.analisis_filtros:calc_sallen_key_relacion`<br>`c.analisis_filtros:calc_sallen_key` | `test_circuits_ci29_filtros.py` | ENLAZADO | — | no evaluado |
| `CI-AC-42` | Oscilador de relajación con op-amp (Schmitt + integrador) | `c.osciladores:disena_triangular`<br>`c.osciladores:disena_schmitt` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | modelos ideales | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AC-43` | Respuesta en frecuencia de la etapa amplificadora con condensadores reales (`f_L`) | `ac.response:frequency_response`<br>`ac.small_signal:solve_small_signal_ac`<br>`c.polarizacion_bjt:calc_frecuencias_bjt` | `test_circuits_barrido_jw.py`<br>`test_circuits_ci2_jw.py`<br>`test_circuits_ci35_polarizacion_bjt.py`<br>(+15) | ENLAZADO | f_L/f_H del EC por estimación (constantes de tiempo / Miller), contrastada con la respuesta exacta; no hay estimación para otras etapas | no evaluado |
| `CI-AC-44` | Dos puertos y modelo de amplificador (parámetros z, y, h, g, ABCD) | `ac.twoport:z_parameters`<br>`ac.twoport:y_parameters`<br>`ac.twoport:h_parameters`<br>`ac.twoport:g_parameters`<br>`ac.twoport:abcd_parameters` | `test_f8g_twoport_transformer.py` | ENLAZADO | — | no evaluado |
| `CI-AC-45` | Simulación y comprobación con netlist (`.OP`, `.DC`, `.AC`, `.TRAN`) | `c.simulacion:corre`<br>`c.spice:genera_spice` | `test_circuits_auditoria.py`<br>`test_circuits_ci2_laplace_circuito.py`<br>`test_circuits_ci6_sim.py`<br>(+2) | ENLAZADO | — | `test_circuits_auditoria.py` |
| `CI-AC-46` | Cálculo de nota (CCE y AC) | `app.nota_final:nota_final_cce`<br>`app.nota_final:nota_final_ac`<br>`app.nota_final:nota_necesaria_cce`<br>`app.nota_final:nota_necesaria_ac` | `test_circuits_ci33_extras.py` | ENLAZADO | el redondeo oficial no consta en la guía: se devuelve exacto y redondeado a 2 decimales (convención de la aplicación) | no evaluado |

## DEV · Dispositivos

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-DEV-01` | Concentración de portadores | `c.calc_dispositivos:calc_semiconductor` | `test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-02` | ni(T) y temperatura de intrínseco | `c.calc_dispositivos:calc_semiconductor`<br>`c.dispositivos_ext:calc_temperatura_intrinseca` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-03` | Arrastre/difusión y Einstein | `c.semiconductores:calc_arrastre_difusion` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-04` | Resistividad y resistencia de barra | `c.calc_dispositivos:calc_semiconductor`<br>`c.dispositivos_ext:calc_resistencia_barra` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | µ(N) es un modelo empírico (Caughey–Thomas, Si 300 K) | no evaluado |
| `CI-DEV-05` | Efecto Hall | `c.semiconductores:calc_hall` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-06` | Continuidad, longitud de difusión | `c.semiconductores:calc_difusion_minoritarios` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-07` | Vbi, W, xn, xp, Emax | `c.calc_dispositivos:calc_pn`<br>`c.dispositivos_ext:calc_union_pn` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-08` | Capacidad de unión Cj(V) | `c.calc_dispositivos:calc_pn`<br>`c.dispositivos_ext:calc_union_pn` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-09` | Perfil C-V y extracción de dopaje | `c.semiconductores:calc_cv_dopaje` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-10` | IS y corriente directa | `c.calc_dispositivos:calc_diodo`<br>`mna.diode:shockley_current`<br>`c.dispositivos_ext:calc_is_diodo` | `test_circuits_ci27_teoremas.py`<br>`test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-DEV-11` | Dependencia con T | `c.semiconductores:calc_diodo_temperatura` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-12` | Control de carga y capacidad de difusión | `c.control_carga:carga_almacenada`<br>`c.dispositivos_ext:calc_capacidad_difusion` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci9_conmutacion.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-13` | Conmutación del diodo | `c.control_carga:solve_conmutacion` | `test_circuits_ci9_conmutacion.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-14` | Ruptura | `c.semiconductores:calc_ruptura` | `test_circuits_ci33_extras.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-15` | Punto de trabajo del diodo (varios modelos) | `c.tramos:solve_piecewise`<br>`mna.diode:variant_current` | `test_circuits_ci2_tramos.py`<br>`test_circuits_ci31_recortadores.py`<br>`test_f8k_additional_semiconductors.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-16` | Varios diodos (ON/OFF) | `c.tramos:solve_piecewise`<br>`c.tramos:prueba_estado` | `test_circuits_ci2_tramos.py`<br>`test_circuits_ci31_recortadores.py`<br>`test_circuits_ci9_hipotesis.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-17` | Rectificadores y filtro con condensador | `c.calc_dispositivos:calc_rectificador` | `test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-18` | Recortadores y sujetadores | `c.recortadores:calc_recortador`<br>`c.recortadores:calc_sujetador` | `test_circuits_ci31_recortadores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-19` | Zener: regulación | `c.calc_dispositivos:calc_zener`<br>`c.dispositivos_ext:calc_zener_peor_caso` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-20` | Pequeña señal del diodo | `ac.small_signal:DiodeSmallSignalParams`<br>`c.dispositivos_ext:calc_capacidad_difusion` | `test_circuits_ci34_dispositivos_ext.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-21` | LED/fotodiodo en circuito | `c.optoelectronica:solve_led`<br>`c.optoelectronica:fotodiodo`<br>`c.dispositivos_ext:calc_led_serie` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci9_fotodetectores.py`<br>`test_circuits_ci9_optoelectronica.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-22` | Región de funcionamiento del BJT | `c.calc_dispositivos:calc_bjt_q`<br>`c.polarizacion_bjt:clasifica_region_bjt` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-23` | Polarización por divisor (punto Q) | `c.calc_dispositivos:calc_bjt_q` | `test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-24` | Corriente de base fija / realimentación colector | `c.calc_dispositivos:calc_bjt_q`<br>`c.polarizacion_bjt:calc_bjt_polarizacion` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-25` | Saturación y recta de carga | `c.trazador:traza_bjt`<br>`c.polarizacion_bjt:calc_bjt_polarizacion` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci7_trazador.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-26` | Pequeña señal y ganancias | `c.calc_dispositivos:calc_bjt_ps`<br>`ac.small_signal:BJTSmallSignalParams` | `test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-27` | Espejo de corriente | `c.calc_analogico:calc_espejo` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-28` | Conmutación del BJT | `c.control_carga:solve_conmutacion_bjt` | `test_circuits_ci9_conmutacion_bjt.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-29` | Estabilidad térmica y factor S | `c.semiconductores:calc_estabilidad_termica` | `test_circuits_ci30_semiconductores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-30` | Umbral Vt y efecto cuerpo | `mna.mosfet:MOSParams`<br>`c.dispositivos_ext:calc_umbral_mos` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci27_teoremas.py`<br>`test_circuits_ci34_dispositivos_ext.py`<br>(+1) | ENLAZADO | sustrato uniforme, sin carga de óxido; V_FB por defecto de puerta n⁺-poli | no evaluado |
| `CI-DEV-31` | Característica ID(VDS, VGS) | `c.trazador:traza_mosfet` | `test_circuits_ci7_trazador.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-32` | Polarización con autopolarización/divisor | `c.calc_dispositivos:calc_mos_q`<br>`c.dispositivos_ext:calc_mos_q_rs` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-33` | MOS como interruptor/resistencia (triodo) | `mna.mosfet:mos_region`<br>`c.dispositivos_ext:calc_mos_ron` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci34_dispositivos_ext.py`<br>`test_f8k_additional_semiconductors.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-34` | Inversor y carga activa (MOS) | `c.inversor_mos:calc_inversor_mos` | `test_circuits_ci32_inversor_mos.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-35` | Pequeña señal MOS con gmb | `c.calc_dispositivos:calc_mos_ps`<br>`ac.small_signal:MOSFETSmallSignalParams`<br>`c.dispositivos_ext:calc_mos_gmb` | `test_circuits_ci34_dispositivos_ext.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-36` | Autopolarización JFET | `c.calc_dispositivos:calc_jfet` | `test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-37` | LED: color y eficiencia | `c.optoelectronica:solve_led`<br>`c.optoelectronica:longitud_de_onda` | `test_circuits_ci9_optoelectronica.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-38` | Fotodetector | `c.optoelectronica:fotodiodo`<br>`c.optoelectronica:responsividad` | `test_circuits_ci9_fotodetectores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-39` | Célula solar | `c.optoelectronica:celula_solar` | `test_circuits_ci9_fotodetectores.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-40` | Láser: umbral y modos | `c.optoelectronica:solve_laser`<br>`c.optoelectronica:modo_de_cavidad` | `test_circuits_ci9_laser.py` | ENLAZADO | — | no evaluado |
| `CI-DEV-41` | Cuestiones cortas (ver §15) | `c.cuestiones:banco`<br>`c.cuestiones:genera`<br>`c.cuestiones:responde`<br>`c.cuestiones:verifica_banco` | `test_circuits_ci33_extras.py` | ENLAZADO | — | no evaluado |

## AN · Electrónica analógica

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-AN-01` | Ganancias y efecto de carga | `c.calc_dc:calc_divisor`<br>`c.calc_tiempo:calc_db` | `test_circuits_ci8.py`<br>`test_circuits_db_eficaz_mpmath.py` | ENLAZADO | — | no evaluado |
| `CI-AN-02` | Cascada de etapas | `rf.networks:cascade_abcd` | `test_f8p3_rf.py` | ENLAZADO | cascada de etapas amplificadoras: solo la cascada ABCD genérica | no evaluado |
| `CI-AN-03` | Conversión entre tipos de amplificador | `c.amplificadores_an:calc_conversion_amplificador` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | amplificador lineal unilateral con R_i y R_o | no evaluado |
| `CI-AN-04` | EC con y sin RE | `c.etapas:calc_ec_re_parcial`<br>`c.calc_dispositivos:calc_bjt_q` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci43_sistemas_an.py`<br>`test_circuits_ci8_ola3.py` | ENLAZADO | híbrido-π sin r_o; la aproximación −R_C/(r_e+R_E) del spec es aproximada (se contrasta con la exacta, error 0,8 %) | no evaluado |
| `CI-AN-05` | Seguidor de emisor/fuente | `c.polarizacion_bjt:calc_bjt_configuraciones`<br>`c.etapas:calc_etapa_mos` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | seguidor de fuente sin efecto cuerpo (g_mb) | no evaluado |
| `CI-AN-06` | Cascode / BC | `c.amplificadores_an:calc_cascode`<br>`c.polarizacion_bjt:calc_bjt_configuraciones` | `test_circuits_ci35_polarizacion_bjt.py`<br>`test_circuits_ci41_amplificadores_an.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | BJT o MOS con r_o, sin r_b ni carga capacitiva; la estimación de f_H del cascodo por Miller se desvía ~20 % (se informa la exacta) | no evaluado |
| `CI-AN-07` | Par diferencial | `c.amplificadores_an:calc_par_diferencial` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | par BJT apareado salvo ΔR_C; r_o → ∞; sin offset de I_s ni de β | no evaluado |
| `CI-AN-08` | Espejo de corriente y carga activa | `c.calc_analogico:calc_espejo` | `test_circuits_ci8_ola4.py` | ENLAZADO | carga activa: no identificada | no evaluado |
| `CI-AN-09` | Etapa de potencia | `c.amplificadores_an:calc_etapa_potencia` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | señal sinusoidal sin recorte; V_CEsat = 0; la clase AB usa un modelo de media geométrica y su fórmula aditiva es aproximada | no evaluado |
| `CI-AN-10` | Excursión máxima | `c.etapas:calc_margen_dinamico_bjt`<br>`c.etapas:calc_margen_dinamico_mos` | `test_circuits_ci25_etapas.py`<br>`test_circuits_ci43_sistemas_an.py` | ENLAZADO | recorte simétrico sin distorsión de cruce ni efecto Early | no evaluado |
| `CI-AN-11` | Polos inferiores (acoplo y desacoplo) | `c.amplificadores_an:calc_polos_inferiores` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | polos reales; ω_L ≈ Σ1/(R_iC_i) es una estimación (se informa el −3 dB exacto del MNA) | no evaluado |
| `CI-AN-12` | Polos superiores (Miller) | `c.calc_dispositivos:calc_parasitas` | `test_circuits_ci8_ola3.py` | ENLAZADO | solo la capacidad Miller de entrada | no evaluado |
| `CI-AN-13` | fT y GBW de una etapa | `c.calc_dispositivos:calc_parasitas` | `test_circuits_ci8_ola3.py` | ENLAZADO | fT: sí; GBW de la etapa: no verificado | no evaluado |
| `CI-AN-14` | Bode de H(s) dada | `c.bode:magnitud_real`<br>`c.bode:fase_asintotica` | `test_circuits_ci2_bode.py` | ENLAZADO | — | no evaluado |
| `CI-AN-15` | Tiempo de subida y ancho de banda | `ct.response:first_order_metrics` | `test_f8p1_control_ci12_response.py` | ENLAZADO | — | no evaluado |
| `CI-AN-16` | Configuraciones básicas ideales | `c.calc_opamp:calc_opamp` | `test_circuits_ci8.py` | ENLAZADO | op-amp ideal únicamente | no evaluado |
| `CI-AN-17` | Integrador y derivador | `c.calc_integrador:calc_integrador`<br>`c.calc_integrador:calc_derivador` | `test_circuits_integrador_derivador.py`<br>`test_circuits_integrador_derivador_no_ideal.py`<br>`test_circuits_integrador_derivador_por_tramos.py` | ENLAZADO | carril simétrico; integrador ideal y con Vos, Ib y A0 constante contrastado con el motor transitorio (op-amp montado con fuentes E/V/I) y mpmath (entrada DC); integrador con GBW de un polo contra el motor transitorio con macromodelo y con slew-rate (ganancia infinita) contra un op-amp de alta ganancia con limitador (Richardson en K); derivador ideal contrastado con el motor transitorio (Euler implícito y regla trapezoidal, senoide y rampa), con GBW y Rs contra el motor AC con macromodelo (senoide) y el transitorio de la rampa contra el motor transitorio y la respuesta de libro; modelo por tramos (lineal/slew/carril) con slew combinado con A0 o GBW, cambio de entrada y salida del carril (con retardo t_rec de hoja) contra soluciones analíticas, las rutas de un tramo y simulaciones de paso fijo; onda del derivador deformada por slew en régimen permanente (con GBW) contra \|H(jω)\|, la triangular de libro y una simulación de paso fijo; sin GBW la onda del derivador con slew no se calcula (mal planteada); la recuperación propia del dispositivo es solo el retardo t_rec dado | no evaluado |
| `CI-AN-18` | Instrumentación | `c.amplificadores_an:calc_instrumentacion` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | op-amp ideales; el CMRR se debe al apareamiento de las R del diferencial, no al CMRR de los op-amp | no evaluado |
| `CI-AN-19` | Convertidores I-V y V-I (Howland) | `c.amplificadores_an:calc_howland` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | op-amp ideal; compliance solo con la condición ajustada | no evaluado |
| `CI-AN-20` | Errores en continua (balance) | `c.calc_analogico:calc_opamp_real` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-21` | Ancho de banda y GBW | `c.calc_analogico:calc_opamp_real` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-22` | Slew-rate y ancho de banda a plena potencia | `c.calc_analogico:calc_opamp_real` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-23` | CMRR y PSRR | `c.calc_analogico:calc_opamp_real` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-24` | OTA y CFA | `c.amplificadores_an:calc_ota_cfa` | `test_circuits_ci41_amplificadores_an.py` | ENLAZADO | OTA lineal solo para \|V_d\| ≲ V_T/2; CFA de un polo con r_i constante | no evaluado |
| `CI-AN-25` | Identificar topología y calcular A, β | `c.realimentacion:clasificar_topologia`<br>`c.realimentacion:solve_realimentacion` | `test_circuits_ci9_realimentacion.py` | ENLAZADO | — | no evaluado |
| `CI-AN-26` | Impedancias con realimentación | `c.realimentacion:solve_realimentacion` | `test_circuits_ci9_realimentacion.py` | ENLAZADO | — | no evaluado |
| `CI-AN-27` | Routh del polinomio característico | `ct.stability:routh_of_poly` | `test_f8p1_control.py`<br>`test_f8p1_control_ci12_routh.py` | ENLAZADO | — | no evaluado |
| `CI-AN-28` | LGR de un lazo | `ct.locus:locus_steps` | `test_f8p1_control_ci12_locus.py` | ENLAZADO | — | no evaluado |
| `CI-AN-29` | Márgenes de fase y ganancia | `ct.margins:margins` | `test_architecture.py`<br>`test_circuits_ci12_ola5_ui.py`<br>`test_circuits_ci9_compensacion.py`<br>(+9) | ENLAZADO | — | no evaluado |
| `CI-AN-30` | Compensación | `c.compensacion:disena_adelanto` | `test_circuits_ci9_compensacion.py` | ENLAZADO | — | no evaluado |
| `CI-AN-31` | Flujograma de Mason | `c.diagrama_bloques:mason_terminos` | `test_circuits_ci7_mason.py`<br>`test_circuits_trs2_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-32` | Carga capacitiva | `c.compensacion:disena_carga_capacitiva` | `test_circuits_ci9_compensacion.py` | ENLAZADO | — | no evaluado |
| `CI-AN-33` | Comparador con histéresis | `c.calc_analogico:calc_schmitt` | `test_circuits_ci8_ola4.py` | ENLAZADO | comparador ideal | no evaluado |
| `CI-AN-34` | Rectificador de precisión / limitador | `c.no_lineales_an:calc_rectificador_precision` | `test_circuits_ci42_no_lineales_an.py` | ENLAZADO | op-amp ideal sin saturación a los carriles; carga abierta; diodos con V_γ constante | no evaluado |
| `CI-AN-35` | Log/antilog y multiplicador | `c.no_lineales_an:calc_log_antilog` | `test_circuits_ci42_no_lineales_an.py` | ENLAZADO | Shockley ideal con n y I_s dados; sin resistencia óhmica del emisor | no evaluado |
| `CI-AN-36` | Oscilador de Wien | `c.osciladores:disena_wien` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | amplitud no estabilizada (gate CI-9.15) | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-37` | Oscilador de cuadratura / desfase | `c.osciladores:disena_cuadratura`<br>`c.osciladores:disena_desfase_rc` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | amplitud no estabilizada (gate CI-9.15) | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-38` | Astable con AO | `c.osciladores:disena_schmitt` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | modelos ideales (gate CI-9.15) | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-39` | 555 astable/monoestable | `c.osciladores:disena_555_astable`<br>`c.osciladores:disena_555_monostable` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | 555 ideal; monoestable solo la anchura 1,1RC | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-40` | Generador triangular-cuadrado | `c.osciladores:disena_triangular` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | forma ideal, sin slew-rate | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-41` | Oscilador LC/cristal | `c.osciladores:disena_colpitts`<br>`c.osciladores:disena_hartley`<br>`c.osciladores:disena_cristal` | `test_circuits_ci9_osciladores.py`<br>`test_circuits_ci9_osciladores_verificacion.py` | ENLAZADO | sin transitorio de RF ni del cristal (gate CI-9.15) | `test_circuits_ci9_osciladores_verificacion.py` |
| `CI-AN-42` | Orden de filtro por especificaciones | `c.calc_analogico:calc_orden_filtro` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-43` | Sallen-Key paso bajo | `c.calc_analogico:calc_sallen_key` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-44` | MFB / biquad | `c.filtros:disena_filtro`<br>`c.analisis_biquad:calc_mfb_pasabanda`<br>`c.analisis_biquad:calc_biquad_estado` | `test_circuits_biquad_mfb_tow_thomas.py`<br>`test_circuits_ci9_filtros.py`<br>`test_circuits_ci9_filtros_ceros.py`<br>(+9) | ENLAZADO | MFB paso bajo diseñado (R1=R2=R3) contrastado con el circuito; MFB paso banda y Tow-Thomas analizados desde componentes y contrastados con ecuaciones nodales y sensibilidades por perturbación; síntesis de biquad desde especificaciones y variante KHN: no implementadas | `test_circuits_ci9_filtros_ngspice.py` |
| `CI-AN-45` | Paso banda y notch | `c.analisis_biquad:calc_mfb_pasabanda`<br>`c.analisis_filtros:calc_twin_t`<br>`c.analisis_filtros:calc_notch` | `test_circuits_biquad_mfb_tow_thomas.py`<br>`test_circuits_ci29_filtros.py`<br>`test_circuits_twin_t_notch_mpmath.py` | ENLAZADO | análisis desde componentes de paso banda MFB, Tow-Thomas y notch Twin-T pasivo contrastado con ecuaciones nodales (mpmath); diseño de paso banda y notch desde especificaciones y notch activo: no implementados | no evaluado |
| `CI-AN-46` | Ruido térmico y de AO | `c.calc_analogico:calc_ruido` | `test_circuits_ci8_ola4.py` | ENLAZADO | ruido de circuito completo: laguna L9 | no evaluado |
| `CI-AN-47` | Figura de ruido de una etapa | `c.no_lineales_an:calc_figura_ruido` | `test_circuits_ci42_no_lineales_an.py` | ENLAZADO | ruido blanco no correlacionado; T₀ = 290 K; la parte de microondas es de RF | no evaluado |
| `CI-AN-48` | Referencia bandgap | `c.no_lineales_an:calc_bandgap` | `test_circuits_ci42_no_lineales_an.py` | ENLAZADO | V_BE lineal en T para el diseño (pendiente dada); la curvatura se evalúa con Shockley pero no se compensa | no evaluado |
| `CI-AN-49` | Regulador zener/serie/LDO | `c.no_lineales_an:calc_regulador`<br>`c.convertidores:calc_regulador_lineal` | `test_circuits_ci38_convertidores.py`<br>`test_circuits_ci42_no_lineales_an.py` | ENLAZADO | modelo lineal de parámetros constantes; el LDO real (dropout, PSRR en frecuencia, compensación) no está | no evaluado |
| `CI-AN-50` | PLL de segundo orden | `c.sistemas_an:calc_pll` | `test_circuits_ci43_sistemas_an.py` | ENLAZADO | PLL de segundo orden con filtro RC; detector triangular o senoidal; sin ruido ni retardos | no evaluado |
| `CI-AN-51` | Resolución, SNR y ENOB | `c.calc_analogico:calc_adc` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-AN-52` | DAC R-2R / ponderado | `c.sistemas_an:calc_dac` | `test_circuits_ci43_sistemas_an.py` | ENLAZADO | escalera en vacío con interruptores ideales; el peor caso por tolerancias es una cota inferior (400 esquinas sembradas) | no evaluado |
| `CI-AN-53` | ADC SAR/flash/doble rampa | `c.calc_analogico:calc_adc` | `test_circuits_ci8_ola4.py` | ENLAZADO | SAR, flash y doble rampa: no verificado | no evaluado |
| `CI-AN-54` | INL/DNL desde tabla | `c.sistemas_an:calc_inl_dnl` | `test_circuits_ci43_sistemas_an.py` | ENLAZADO | recta por extremos o mínimos cuadrados; sin ajuste de offset/ganancia separado | no evaluado |
| `CI-AN-55` | Muestreo y anti-alias | `c.sistemas_an:calc_antialias` | `test_circuits_ci43_sistemas_an.py` | ENLAZADO | filtro Butterworth; la banda de interés y el alias en f_s − f_B | no evaluado |
| `CI-AN-56` | Interruptores/multiplexores/S&H | `c.sistemas_an:calc_interruptor_sh` | `test_circuits_ci43_sistemas_an.py` | ENLAZADO | R_on constante, fuga constante e inyección de carga independiente de la señal | no evaluado |
| `CI-AN-57` | Montaje práctico (prácticas) | `c.salidas:informe_practica` | `test_circuits_salidas.py` | ENLAZADO | — | no evaluado |

## RF · Alta frecuencia

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-RF-01` | Conversión dB/dBm/Np y suma de potencias | `c.calc_unidades:calc_neper`<br>`c.calc_tiempo:calc_db` | `test_circuits_ci8.py`<br>`test_circuits_ci8_ola2.py`<br>`test_circuits_db_eficaz_mpmath.py` | ENLAZADO | contrastado con mpmath; la suma admite solo potencias en W (no niveles dBm como término); dBu con ref 0,775 V | no evaluado |
| `CI-RF-02` | Potencia disponible del generador y adaptación conjugada | `rf.matching:conjugate_match` | `test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-03` | Parámetros de la línea, bajas pérdidas, `α_c` y `α_d` | `rf.lines:LineRLGC`<br>`rf.lines:PropagationConstant` | `test_f8p3_rf.py`<br>`test_rf_line_waves_mpmath.py` | ENLAZADO | — | no evaluado |
| `CI-RF-04` | Línea con pérdidas: `Z_in`, ondas, tabla de potencias, balance | `rf.lines:input_impedance`<br>`rf.line_waves:line_power_balance` | `test_f8p3_rf.py`<br>`test_rf_line_waves_mpmath.py` | ENLAZADO | contrastado con mpmath (contorno por ABCD y pérdida por integral) en línea RLGC con cargas Z/abierto/corto/adaptada; fasores de pico; sin porcentaje reflejado con Z0 complejo; Z_in infinita falla cerrado | no evaluado |
| `CI-RF-05` | Problema inverso de línea (rama mínima) | `c.rf_lineas:calc_linea_inversa` | `test_circuits_ci44_rf.py` | ENLAZADO | ramas de k por Δφ módulo 2π: se devuelve la mínima con ε_r ≥ 1 | no evaluado |
| `CI-RF-06` | ROE, `\ | `rf.lines:reflection_coefficient`<br>`rf.margins:vswr` | `test_e04_explainable_engineering_deep.py`<br>`test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-07` | Transitorio en línea, diagrama de rebotes | `c.rf_lineas:calc_rebotes` | `test_circuits_ci44_rf.py` | ENLAZADO | FDTD solo para carga reactiva con τ ≥ T/5 y t < 3T (si no, FUERA DE RANGO); N rebotes finitos | no evaluado |
| `CI-RF-08` | Longitud mínima por no solapamiento y lectura de osciloscopio | `c.rf_lineas:calc_pulso_linea` | `test_circuits_ci44_rf.py` | ENLAZADO | ℓ_min con la regla de la línea larga del spec; sin dispersión | no evaluado |
| `CI-RF-09` | Movimientos en la carta de Smith | `rf.smith:rotate_along_line`<br>`c.smith:trayectoria_smith` | `test_circuits_ci7_trayectoria.py`<br>`test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-10` | Adaptación con inversor λ/4 | `rf.matching:quarter_wave_match` | `test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-11` | Adaptación con stub paralelo/serie, todas las soluciones | `rf.matching:single_stub_shunt_match`<br>`rf.matching:single_stub_series_match` | `test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-12` | Adaptación con doble stub y zona prohibida | `c.rf_lineas:calc_doble_stub` | `test_circuits_ci44_rf.py` | ENLAZADO | zona prohibida g_L>1/sin²(βd) declarada, sin soluciones; stubs ideales sin pérdidas | no evaluado |
| `CI-RF-13` | Red en L con L y C, dos topologías | `rf.matching:lc_match` | `test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-14` | Transformador multisección y ancho de banda | `c.rf_lineas:calc_multiseccion` | `test_circuits_ci44_rf.py` | ENLAZADO | binomial/Chebyshev por pequeñas reflexiones con corrección iterativa (borde de banda exacto ≈3 % de la teoría); sin dispersión | no evaluado |
| `CI-RF-15` | Cascada ABCD y conversión a S | `rf.networks:cascade_abcd`<br>`rf.sparams:abcd_to_s` | `test_f8p3_rf.py` | ENLAZADO | — | no evaluado |
| `CI-RF-16` | Propiedades de S: recíproca, sin pérdidas, multipuerto | `rf.networks:reciprocal`<br>`c.parametros_s:parametros_s` | `test_circuits_ci7_sparams.py`<br>`test_f8p3_rf.py` | ENLAZADO | sin pérdidas y multipuerto: no verificado | no evaluado |
| `CI-RF-17` | Microstrip: `ε_eff`, `Z₀`, síntesis `W/h`, `λ_g`, longitud física | `c.rf_lineas:calc_microstrip` | `test_circuits_ci44_rf.py` | ENLAZADO | Hammerstad/Jensen, precisión típica ≈1 %; sin dispersión en frecuencia | no evaluado |
| `CI-RF-18` | Estabilidad (K, μ, círculos) | `rf.margins:rollett_stability` | `test_f8p3_rf.py` | ENLAZADO | círculos de estabilidad: no verificado | no evaluado |
| `CI-RF-19` | Ganancias `G_T`, `G_A`, `G_P`, unilateral | `rf.margins:transducer_gain` | `test_f8p3_rf.py` | ENLAZADO | G_A, G_P y unilateral: no verificado | no evaluado |
| `CI-RF-20` | Diseño de amplificador (`G_max`, redes de adaptación) | `c.rf_sistemas:calc_amplificador_rf` | `test_circuits_ci44_rf.py` | ENLAZADO | punto de frecuencia; G_max solo con K>1 y \|Δ\|<1 (si no, MSG); unilateral (S12=0) rechazado | no evaluado |
| `CI-RF-21` | Oscilador: condición y arranque | `c.rf_sistemas:calc_oscilador_rf` | `test_circuits_ci44_rf.py` | ENLAZADO | Γ_in(f) tabulada con interpolación lineal; Leeson con f₀, Q_L, P_s dados; no resuelve el estado estacionario no lineal | no evaluado |
| `CI-RF-22` | Friis, `T_e`, NF, MDS | `c.rf_sistemas:calc_ruido_rf` | `test_circuits_ci44_rf.py` | ENLAZADO | ruido blanco a T₀; etapas independientes; entradas en dB convertidas a lineal | no evaluado |
| `CI-RF-23` | P1dB, IIP₃, SFDR en cascada | `c.rf_sistemas:calc_nolineal_rf` | `test_circuits_ci44_rf.py` | ENLAZADO | no linealidad cúbica débil; la comparación con la composición de polinomios es algebraicamente equivalente (no independiente en cuanto al modelo) | no evaluado |
| `CI-RF-24` | Guía rectangular: `f_c`, `λ_g`, `Z_TE`, modos | `c.rf_lineas:calc_guia_onda` | `test_circuits_ci44_rf.py` | ENLAZADO | guía rectangular vacía/dieléctrico homogéneo, pared ideal; cavidad solo por resonancia geométrica | no evaluado |

## PW · Energía y tecnología

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-PW-01` | Valor medio y eficaz de onda periódica a trozos; FF y CF | `c.calc_tiempo:calc_valor_eficaz` | `test_circuits_ci8.py`<br>`test_circuits_db_eficaz_mpmath.py` | ENLAZADO | contrastado por cuadratura con mpmath en seno, cuadrada, triangular, diente y PWM ideales; no formas a trozos arbitrarias; en PWM el muestreo se alinea con D; si D·n entero pide más de 200 000 puntos (p. ej. D = 0,123456) no recibe sello ok (fallo cerrado, veredicto `difiere` con «SIN VERIFICAR»: el contrato no tiene veredicto «no verificado») | no evaluado |
| `CI-PW-02` | Rectificador monofásico con filtro C: rizado, conducción, corriente de pico | `c.calc_dispositivos:calc_rectificador` | `test_circuits_ci8_ola3.py` | ENLAZADO | — | no evaluado |
| `CI-PW-03` | Rectificador trifásico controlado y solape | `c.potencia_ac:calc_rectificador_3f` | `test_circuits_ci39_potencia_ac.py` | ENLAZADO | conducción continua con corriente constante; solape μ < 60° (si no, se declara fuera de rango) | no evaluado |
| `CI-PW-04` | Potencia con armónicos, THD, PF, corrección | `c.potencia_ac:calc_potencia_armonicos` | `test_circuits_ci39_potencia_ac.py` | ENLAZADO | tensión senoidal pura; armónicos de corriente dados | no evaluado |
| `CI-PW-05` | Buck CCM: `V_o`, rizados, `L` y `C` mínimos | `c.convertidores:calc_dcdc` | `test_circuits_ci38_convertidores.py` | ENLAZADO | componentes ideales salvo RL, Ron y VF; sin ESR del condensador; rizado del método voltios-segundo | no evaluado |
| `CI-PW-06` | Boost CCM: `D`, corrientes, `ΔV_C` | `c.convertidores:calc_dcdc` | `test_circuits_ci38_convertidores.py` | ENLAZADO | componentes ideales salvo RL, Ron y VF; sin ESR del condensador | no evaluado |
| `CI-PW-07` | Buck-boost, Ćuk, SEPIC | `c.convertidores:calc_dcdc` | `test_circuits_ci38_convertidores.py` | ENLAZADO | Ćuk y SEPIC solo en CCM ideal (sin parásitos); buck-boost con parásitos y DCM | no evaluado |
| `CI-PW-08` | Frontera CCM/DCM y DCM | `c.convertidores:calc_dcdc` | `test_circuits_ci38_convertidores.py` | ENLAZADO | DCM de buck, boost y buck-boost; Ćuk/SEPIC no | no evaluado |
| `CI-PW-09` | Convertidor con pérdidas y rendimiento | `c.convertidores:calc_dcdc` | `test_circuits_ci38_convertidores.py` | ENLAZADO | η con RL, Ron y VF; la fórmula de M con pérdidas del spec es aproximada y se compara con la solución periódica exacta | no evaluado |
| `CI-PW-10` | Regulador lineal y disipación | `c.convertidores:calc_regulador_lineal` | `test_circuits_ci38_convertidores.py` | ENLAZADO | regulador serie con I_q constante y θ_ja constante | no evaluado |
| `CI-PW-11` | Flyback, forward | `c.convertidores:calc_aislado` | `test_circuits_ci38_convertidores.py` | ENLAZADO | transformador ideal sin dispersión; la fórmula DCM del flyback del spec lleva un factor N2/N1 que no cuadra con el balance de energía: se usa V_o = V_g·D·√(R·T/(2·L_m)) | no evaluado |
| `CI-PW-12` | Push-pull y puentes: balance de flujo | `c.convertidores:calc_aislado` | `test_circuits_ci38_convertidores.py` | ENLAZADO | push-pull y puentes como buck equivalente; el balance de flujo se declara, no se simula | no evaluado |
| `CI-PW-13` | Inversor SPWM: `m_a`, armónicos, THD, filtro LC | `c.potencia_ac:calc_spwm` | `test_circuits_ci39_potencia_ac.py` | ENLAZADO | muestreo natural, zona lineal m_a ≤ 1, sin tiempo muerto; THD truncada a m ≤ m_max (la exacta se da aparte) | no evaluado |
| `CI-PW-14` | Promediado y pequeña señal `G_vd(s)` | `c.convertidores:calc_gvd` | `test_circuits_ci38_convertidores.py` | ENLAZADO | buck, boost y buck-boost ideales en CCM; sin compensación ni modo corriente | no evaluado |
| `CI-PW-15` | Diseño de inductor con núcleo y entrehierro | `c.magneticos:calc_inductor` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | entrehielo concentrado sin dispersión de bordes; sin saturación suave del núcleo | no evaluado |
| `CI-PW-16` | Transformador: `V = 4,44fNA_eB_m`, `L_m`, `L_lk` | `c.calc_ac:calc_transformador` | `test_circuits_ci8_ola2.py` | ENLAZADO | V = 4,44fNA_eB_m, L_m y L_lk: no verificado | no evaluado |
| `CI-PW-17` | Pérdidas de núcleo (Steinmetz) y cobre (pelicular) | `c.magneticos:calc_perdidas_magneticos` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | Steinmetz solo en el rango ajustado; cobre: hilo redondo aislado sin proximidad (factor de Dowell no implementado) | no evaluado |
| `CI-PW-18` | Pérdidas del MOSFET y diodo | `c.magneticos:calc_perdidas_semiconductor` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | transiciones por el modelo de solape (el simultáneo lineal da 1/3); R_ds(on) lineal en T_j; la red térmica (CI-PW-19) no se calcula aquí | no evaluado |
| `CI-PW-19` | Red térmica y `T_j` | `c.calc_dispositivos:calc_termica` | `test_circuits_ci8_ola3.py` | ENLAZADO | red térmica de varias etapas: no verificado | no evaluado |
| `CI-PW-20` | Fotovoltaica: curva I-V implícita, MPP, dimensionado | `c.optoelectronica:celula_solar` | `test_circuits_ci9_fotodetectores.py` | ENLAZADO | MPP y dimensionado: no verificado | no evaluado |
| `CI-PW-21` | Baterías: Peukert, SOC, autonomía | `c.tecnologia:calc_bateria` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | Peukert con k constante y contaje de culombios; el modelo de Thévenin completo (R1C1) y Nernst no están | no evaluado |
| `CI-PW-22` | dB en EMC y blindaje | `c.tecnologia:calc_emc_db` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | onda plana en campo lejano; lámina plana; reflexión y absorción del metal sin estructura | no evaluado |
| `CI-PW-23` | Acoplamiento capacitivo/inductivo, par trenzado | `c.tecnologia:calc_acoplamiento` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | un condensador parásito / una inductancia mutua; el par trenzado solo cuenta áreas con signo alternado | no evaluado |
| `CI-PW-24` | Filtros EMI y desacoplo con condensadores reales | `c.tecnologia:calc_filtro_emi` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | LC de segundo orden y paralelo de condensadores reales; filtro de modo común con choke no modelado | no evaluado |
| `CI-PW-25` | Fiabilidad serie/paralelo y Arrhenius | `c.tecnologia:calc_fiabilidad` | `test_circuits_ci40_magneticos_tecnologia.py` | ENLAZADO | λ constante, fallos independientes y sin reparación; hasta 14 componentes distintos | no evaluado |
| `CI-PW-26` | Tolerancias, series E, peor caso y Monte Carlo | `c.calc_unidades:calc_tolerancias`<br>`mna.analysis:solve_worst_case`<br>`me.o6_tolerances:analizar_tolerancias` | `test_circuits_ci12_3_metrologia.py`<br>`test_circuits_ci8_ola2.py`<br>`test_e04_explainable_engineering_deep.py`<br>(+2) | ENLAZADO | Monte Carlo del circuito: ver mna.analysis y metrology.o7 | no evaluado |

## ME · Medida e incertidumbre

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-ME-01` | Incertidumbre tipo A/B y combinación | `me.o1_inputs:type_a`<br>`me.o1_inputs:type_b_rectangular`<br>`g.gum:evaluate_gum` | `test_circuits_ci12_3_metrologia.py`<br>`test_e01_explainable_expansion.py`<br>`test_e01r_hardening.py`<br>(+3) | ENLAZADO | — | no evaluado |
| `CI-ME-02` | Grados efectivos, `k`, `U`, redondeo y balance | `me.o2_propagate:evaluate_budget`<br>`me.o2_propagate:coverage_factor` | `test_e04_explainable_engineering_deep.py` | ENLAZADO | — | no evaluado |
| `CI-ME-03` | Monte Carlo de la incertidumbre (GUM-S1) | `me.o7_montecarlo:simular_gum` | `test_circuits_ci12_3_metrologia.py` | ENLAZADO | correlación solo gaussiana; hasta 10 000 muestras (CI12_3 matrix) | no evaluado |
| `CI-ME-04` | Ajuste lineal, error de linealidad, intervalo de trabajo | `c.medida:calc_ajuste_lineal` | `test_circuits_ci37_medida.py` | ENLAZADO | errores solo en y (MCO); sin Deming ni ponderados; intervalo de trabajo por búsqueda exhaustiva de tramos contiguos, no por bisección | no evaluado |
| `CI-ME-05` | Ajuste no lineal y linealización | `c.medida:calc_ajuste_linealizado` | `test_circuits_ci37_medida.py` | ENLAZADO | tres modelos (inversa, exponencial, potencia); Gauss–Newton de dos parámetros, sin Levenberg–Marquardt | no evaluado |
| `CI-ME-06` | RTD y NTC: modelos, inversión, linealización | `c.medida:calc_rtd`<br>`c.medida:calc_ntc` | `test_circuits_ci37_medida.py` | ENLAZADO | RTD solo T ≥ 0 °C (sin término C); NTC: modelo β y Steinhart–Hart con puntos dados | no evaluado |
| `CI-ME-07` | Termopar con compensación de unión fría y AD590 | `c.medida:calc_termopar_ucf` | `test_circuits_ci37_medida.py` | ENLAZADO | termopar lineal en el intervalo (sensibilidad media); AD590 ideal 1 µA/K; el amplificador es un no inversor ideal | no evaluado |
| `CI-ME-08` | Puentes y galgas: sensibilidad, no linealidad, hilos | `c.calc_dc:calc_wheatstone` | `test_circuits_ci8.py` | ENLAZADO | galgas, no linealidad e hilos: no verificado | no evaluado |
| `CI-ME-09` | Ruido: densidad espectral a valor eficaz y ENBW | `c.medida:calc_ruido` | `test_circuits_ci37_medida.py` | ENLAZADO | ruido gaussiano estacionario; ENBW de Butterworth de orden n | no evaluado |
| `CI-ME-10` | Interferencias, CMRR, PSRR, acoplamiento | `c.medida:calc_interferencia` | `test_circuits_ci37_medida.py` | ENLAZADO | CMRR/PSRR constantes; acoplamiento capacitivo con un solo condensador parásito; sin bucles de masa | no evaluado |
| `CI-ME-11` | Sondas compensadas, coaxial y tiempo de subida | `c.medida:calc_sonda` | `test_circuits_ci37_medida.py` | ENLAZADO | polos simples; la regla de la raíz cuadrática es aproximada (error medido en la simulación) | no evaluado |
| `CI-ME-12` | Cuantización, ENOB, SNR | `c.calc_analogico:calc_adc` | `test_circuits_ci8_ola4.py` | ENLAZADO | — | no evaluado |
| `CI-ME-13` | Lazo 4-20 mA y conversión de escalas | `c.medida:calc_lazo_4_20` | `test_circuits_ci37_medida.py` | ENLAZADO | transmisor lineal; umbrales NAMUR 3,6/21 mA | no evaluado |
| `CI-ME-14` | Aberrantes (curso y Chauvenet), autocorrelación | `c.medida:calc_aberrantes` | `test_circuits_ci37_medida.py` | ENLAZADO | cuartiles tipo 7; Chauvenet/z/IQR en un solo paso | no evaluado |
| `CI-ME-15` | Veracidad, fidelidad, RMSE y corrección de sesgo | `c.medida:calc_veracidad_fidelidad` | `test_circuits_ci37_medida.py` | ENLAZADO | x_ref sin incertidumbre | no evaluado |
| `CI-ME-16` | Respuesta temporal del sensor con retardo | `c.medida:calc_sensor_retardo` | `test_circuits_ci37_medida.py` | ENLAZADO | primer orden con retardo puro | no evaluado |

## CT · Control

| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |
|---|---|---|---|---|---|---|
| `CI-CT-01` | Especificaciones de 1.er y 2.º orden y su inversión | `ct.response:second_order_metrics`<br>`ct.response:first_order_metrics`<br>`ct.response:step_specifications` | `test_f8p1_control.py`<br>`test_f8p1_control_ci12_response.py` | ENLAZADO | — | no evaluado |
| `CI-CT-02` | Polos dominantes, cero adicional, cancelación, retardo | `ct.response:dominant_poles`<br>`ct.response:pole_zero_cancellation` | `test_f8p1_control_ci12_response.py` | ENLAZADO | — | no evaluado |
| `CI-CT-03` | Errores en régimen permanente y tipo | `ct.steady_state:steady_state_error`<br>`ct.steady_state:error_constants` | `test_f8p1_control_ci12_disturbance.py`<br>`test_f8p1_control_ci12_steady.py` | ENLAZADO | — | no evaluado |
| `CI-CT-04` | Routh con parámetro, casos especiales | `ct.stability:routh_gain_range` | `test_f8p1_control_ci12_oraculos.py`<br>`test_f8p1_control_ci12_routh.py` | ENLAZADO | — | `test_f8p1_control_ci12_oraculos.py` |
| `CI-CT-05` | Lugar de las raíces y reglas | `ct.locus:locus_steps` | `test_f8p1_control_ci12_locus.py` | ENLAZADO | — | no evaluado |
| `CI-CT-06` | Bode asintótico y real de `L` | `ct.plots:bode_sweep`<br>`ct.margins:margins` | `test_architecture.py`<br>`test_circuits_ci12_ola5_ui.py`<br>`test_circuits_ci9_compensacion.py`<br>(+10) | ENLAZADO | — | no evaluado |
| `CI-CT-07` | Nyquist: `N = Z − P`, márgenes | `ct.margins:nyquist`<br>`c.nyquist:puntos_nyquist` | `test_circuits_ci7_nyquist.py`<br>`test_f8p1_control_ci12_nyquist.py` | ENLAZADO | — | no evaluado |
| `CI-CT-08` | Compensador de avance y retardo | `ct.compensators:lead_compensator`<br>`ct.compensators:lag_compensator` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control_ci12_compensators.py` | ENLAZADO | — | no evaluado |
| `CI-CT-09` | PID y Ziegler-Nichols | `ct.pid:ziegler_nichols` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control.py` | ENLAZADO | — | no evaluado |
| `CI-CT-10` | Modelo de estado de un circuito y `e^{At}` | `ct.discrete:matrix_exponential`<br>`c.control_bridge:circuito_a_transferencia` | `test_f8p1_control_ci12_bridge.py`<br>`test_f8p1_control_ci12_discrete.py`<br>`test_f8p1_control_ci12_expm_dominio.py`<br>(+1) | ENLAZADO | dominio declarado en CHANGELOG 2026-10-25 | `test_f8p1_control_ci12_oraculos.py` |
| `CI-CT-11` | Realimentación de estado, Ackermann, observador | `ct.state_design:ackermann_gain`<br>`ct.state_design:observer_gain`<br>`ct.state_design:place_poles` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control_ci12_statedesign.py` | ENLAZADO | — | no evaluado |
| `CI-CT-12` | Lyapunov y linealización | `ct.state_design:lyapunov`<br>`ct.nonlinear:linearize` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control_ci12_nonlinear.py`<br>`test_f8p1_control_ci12_oraculos.py`<br>(+1) | ENLAZADO | — | `test_f8p1_control_ci12_oraculos.py` |
| `CI-CT-13` | Discretización ZOH/Tustin y Jury | `ct.discrete:zoh`<br>`ct.discrete:tustin`<br>`ct.stability:jury_of_poly` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control_ci12_arx.py`<br>`test_f8p1_control_ci12_discrete.py`<br>(+4) | ENLAZADO | — | `test_f8p1_control_ci12_oraculos.py` |
| `CI-CT-14` | Identificación por escalón | `ct.identification:first_order_fit` | `test_circuits_ci12_disc_pid_ui.py`<br>`test_f8p1_control_ci12_identification.py`<br>`test_f8p1_control_ci12_oraculos.py` | ENLAZADO | ruido multiplicativo sesga (CI12_2 matrix §4.10) | `test_f8p1_control_ci12_oraculos.py` |
| `CI-CT-15` | Diagrama de bloques y regla de Mason | `c.diagrama_bloques:mason_terminos` | `test_circuits_ci7_mason.py`<br>`test_circuits_trs2_ola4.py` | ENLAZADO | — | no evaluado |

## Lo que esta matriz no establece

1. Que un ítem `ENLAZADO` esté completo: el enlace es por símbolo, no por alcance.
2. Que las pruebas citadas pasen: se citan, no se ejecutan aquí.
3. Que los símbolos de `SIN_ENLACE` no existan: solo que no se han identificado.
4. La corrección numérica de ningún ítem. Para eso hay oráculos en los gates (p. ej. `CIRCUITS_CI12_2_MATRIX.md`, `CIRCUITS_CI12_3_MATRIX.md`) y no se han contrastado ítem por ítem fuera de CI-12.
5. Las fases sin empezar (CI-10, CI-11, CI-13 a CI-16) no tienen ítems propios en esta matriz salvo los que el spec numera por familia.

