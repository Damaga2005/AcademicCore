# SignalsLab: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/signals_regla11_audit.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano, no una condena; la ausencia de señales no prueba el cumplimiento.

Totales: 165 pruebas en los ficheros de examen; 87 con señales graves; 87 de ellas revisadas a mano.

Veredictos a mano (señaladas + vistas al leer): cumple: 67, parcial: 62, derivado: 33, sin motor: 3, discrepancia: 0. Solo «cumple» cuenta como resuelto por el motor; «parcial», «derivado», «sin motor» y «discrepancia» no cuentan (regla 11).

Pruebas sin señales y sin revisión a mano: 0 (no auditadas a mano: su cumplimiento NO está verificado).

| Fichero | Pruebas | Con señales graves | Revisadas | Señales por fórmula (informativas) |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | 24 | 15 | 15 | 7 |
| `test_signals_exam_global.py` | 27 | 17 | 17 | 24 |
| `test_signals_exam_global2.py` | 36 | 23 | 23 | 25 |
| `test_signals_exam_group_delay_detection.py` | 9 | 1 | 1 | 0 |
| `test_signals_exam_tanda1.py` | 22 | 8 | 8 | 13 |
| `test_signals_exam_tanda2.py` | 24 | 10 | 10 | 12 |
| `test_signals_exam_tanda3.py` | 23 | 13 | 13 | 25 |

## Pruebas con señales graves

| Fichero | Prueba | Tipo | Líneas | Revisión |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es01_exam_2018_tdm_and_windowed_sinusoid` | dato calculado | 81, 82, 86 | parcial: Ej1 (a1/a0 TDM) calculado a mano en el test; Ej2 (DFT) sí por el motor |
| `test_signals_exam_acceptance.py` | `test_es02_exam_2019_radar_propagation_delay_dft` | dato calculado | 116 | derivado: la señal recibida se sintetiza con el retardo y la atenuación de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es08_filter_order_estimates_slides` | dato calculado | 326, 327 | parcial: Fp=fp/fm, Fa=fa/fm normalizadas en el test |
| `test_signals_exam_acceptance.py` | `test_es09_exam_2024_accumulator_regimes_and_dtmf` | búsqueda | 377 | cumple: tonos en Hz por sample_tones y bins por bin_of_hz (migrado) |
| `test_signals_exam_acceptance.py` | `test_es10_exam_2023_integrator_nulls_and_iir_modulation` | dato calculado | 423 | parcial: |H| del integrador escrita y evaluada en el test; la modulación (-1)^n la hace el test |
| `test_signals_exam_acceptance.py` | `test_es12_exam_2025_half_wave_rectifier_properties_and_power` | cuenta sobre la salida, dato calculado | 528, 529, 538, 543, 548 | parcial: rectificador, linealidad (suma) y valores teóricos A²/4, A/π en el test |
| `test_signals_exam_acceptance.py` | `test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | cuenta sobre la salida, dato calculado | 568, 571, 573, 574, 578, 581, 589 | parcial: dB, fc, t99 por fórmulas del test; recibida sintetizada con el retardo |
| `test_signals_exam_acceptance.py` | `test_es14_exam_2022_cascade_delay_exponential_convolution` | búsqueda, dato calculado | 622, 623 | parcial: esperado (n-4)a^(n-5) deducido en el test, no transcrito de la solución |
| `test_signals_exam_acceptance.py` | `test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator` | dato calculado | 702, 703 | parcial: ceros del sinc evaluados con la fórmula del test |
| `test_signals_exam_acceptance.py` | `test_es18_exam_2023_12_20_radar_pulse_compression` | dato calculado | 733 | derivado: recibida sintetizada con D y alfa de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es19_exam_2020_01_10_final_musical_tremolo_am` | dato calculado, sin motor | 749, 778, 779, 784, 785 | sin motor: f0, nulos, H(10) y bandas laterales por aritmética del test |
| `test_signals_exam_acceptance.py` | `test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | dato calculado, sin motor | 794, 810, 814, 818, 819, 820 | sin motor: Δf, fc y potencias por aritmética del test; amplitudes A=2 sin fuente localizada |
| `test_signals_exam_acceptance.py` | `test_es21_exam_primer_parcial_c1_g10_system_properties` | dato calculado, sin motor | 828, 839, 840, 845, 852, 853, 858, 859 | sin motor: propiedades por aritmética del test |
| `test_signals_exam_acceptance.py` | `test_es23_exam_segon_parcial_2024_radar_doppler_velocity` | dato calculado, sin motor | 897, 911, 915 | parcial: v = f_d c/(2 f0) calculada en el test |
| `test_signals_exam_acceptance.py` | `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | dato calculado | 936, 940, 941 | parcial: las portadoras (respuesta) las calcula el test; el motor solo comprueba solape |
| `test_signals_exam_global.py` | `test_es111_tudelft_q3_dsf_exp_y_parseval` | búsqueda, dato calculado | 83, 86, 87, 88, 90, 91, 94 | parcial: Xk por el motor; Px e identidad de Parseval por suma/fórmula del test |
| `test_signals_exam_global.py` | `test_es114_tudelft_q6_polos_realizacion` | dato calculado | 141 | cumple: esperado = raíces cerradas (errata oficial documentada); conclusión «inestable» oficial |
| `test_signals_exam_global.py` | `test_es116_mit_f11_q2_rango_K_estable` | dato calculado | 169 | parcial: H(z) tomada de la solución, no del diagrama; rango K>4.5 por muestreo de K |
| `test_signals_exam_global.py` | `test_es118_mit_f11_q6_filtro_delta_menos_delta3` | dato calculado | 195 | cumple: |H| oficial 2|sin(3Ω/2)| en puntos; lectura con response_at_omega |
| `test_signals_exam_global.py` | `test_es121_mit_s10_q4_feedback_G` | cuenta sobre la salida | 231 | derivado: G es la respuesta oficial; la identidad de Black la calcula el test |
| `test_signals_exam_global.py` | `test_es122_mit_s10_q5_fourier_inversa` | dato calculado | 241 | derivado: la entrada es la x[n] de la respuesta; se comprueba el módulo del enunciado |
| `test_signals_exam_global.py` | `test_es123_mit_f09_q1_estabilidad_feedback` | dato calculado | 252 | parcial: H de lazo cerrado oficial; rango -1<K<1 por muestreo |
| `test_signals_exam_global.py` | `test_es124_stanford2006_q1_operador_promedio` | dato calculado | 270 | derivado: instancia f=cos, h=0.25 y núcleo elegidos por el test |
| `test_signals_exam_global.py` | `test_es125_stanford2006_q2_energia_muestreo` | dato calculado | 284 | derivado: instancia g=sinc elegida; muestras sinc(n) calculadas en el test |
| `test_signals_exam_global.py` | `test_es126_eth_p1_tono_por_recursivo` | búsqueda, dato calculado | 300, 302, 306 | cumple: a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial |
| `test_signals_exam_global.py` | `test_es127_eth_p2_muestreo_periodo_dft` | búsqueda, dato calculado | 318, 319, 323, 324 | parcial: rango de Ts por dos muestras; N0=12 no lo calcula el motor |
| `test_signals_exam_global.py` | `test_es128_eth_p5_fir_psd` | cuenta sobre la salida, dato calculado | 337, 338, 339 | derivado: b0=2, b1=1 son la respuesta; se comprueba que cumple el enunciado |
| `test_signals_exam_global.py` | `test_es130_gate_q13_convolucion_laplace` | dato calculado | 375 | parcial: esperado temporal (t-2)²/2 deducido en el test; la clave oficial está en s |
| `test_signals_exam_global.py` | `test_es132_gate_q16_polos_estable_causal` | dato calculado | 396 | cumple: coeficientes 5/6, 1/6, 1/3 transcritos del enunciado |
| `test_signals_exam_global.py` | `test_es133_gate_q37_q43_antisimetria_energia` | búsqueda, cuenta sobre la salida, dato calculado | 410, 414, 421 | parcial: Q37 instancia elegida; Q43 señal transformada y cociente de energías en el test |
| `test_signals_exam_global.py` | `test_es134_gate_q46_ancho_99pct_energia` | cuenta sobre la salida, dato calculado | 436, 439, 440, 442, 443 | parcial: fracción de energía por bins sumada en el test |
| `test_signals_exam_global.py` | `test_es135_gate_q58_ortogonalidad` | cuenta sobre la salida, dato calculado | 459, 465 | parcial: producto interno por polarización calculado en el test |
| `test_signals_exam_global2.py` | `test_es138_berkeley_sp21_p2_clasificacion` | dato calculado | 87 | cumple: delta transcrita; el verificador del motor clasifica |
| `test_signals_exam_global2.py` | `test_es139_berkeley_sp21_p43_dsf_diente_sierra` | dato calculado | 97 | cumple: t mod 2 transcribe la periodicidad del enunciado |
| `test_signals_exam_global2.py` | `test_es140_berkeley_sp21_p46_pesos_armonicos` | cuenta sobre la salida, dato calculado | 112, 115, 118, 119 | parcial: 2π|c_k| multiplicado sobre la salida; x(t-3) reescrita por el test |
| `test_signals_exam_global2.py` | `test_es141_berkeley_sp21_p42_eco_magnitud` | dato calculado | 128, 129 | parcial: el eco continuo se modela con un FIR discreto y F=w/2π en el test |
| `test_signals_exam_global2.py` | `test_es143_utaustin_f24_p2_convoluciones` | dato calculado | 151 | cumple: h=[1,1,1,1] transcrita |
| `test_signals_exam_global2.py` | `test_es144_utaustin_f23_p4_polocero` | dato calculado | 183, 188, 189, 190 | derivado: el denominador se construye con los polos de la respuesta |
| `test_signals_exam_global2.py` | `test_es146_utaustin_f24_p6_cubo_espectral` | dato calculado | 218 | parcial: w0=2π/16 y N=64 elegidos por el test (instancia) |
| `test_signals_exam_global2.py` | `test_es149_ntnu08_p2_respuesta_impulsional` | búsqueda, dato calculado | 260, 262 | cumple: coeficientes 5/6, 1/6 transcritos; bucle solo compara |
| `test_signals_exam_global2.py` | `test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` | cuenta sobre la salida, dato calculado | 271, 276, 282 | parcial: a=-r(1)/r(0) calculado sobre la salida del motor |
| `test_signals_exam_global2.py` | `test_es154_purdue_f19_p4def_areas` | cuenta sobre la salida | 346, 350 | derivado: esperado por oráculo (oficial ilegible, clase ES-153); área DFT[0]·dt en el test |
| `test_signals_exam_global2.py` | `test_es155_purdue_f19_p4gh_sinc_energia` | dato calculado | 363 | derivado: esperado por oráculo (oficial ilegible); se mide x, no y |
| `test_signals_exam_global2.py` | `test_es156_purdue_f19_p2a_dirichlet_muestreo` | dato calculado | 377, 379, 380 | derivado: esperado por oráculo DTFT (oficial ilegible, clase ES-153) |
| `test_signals_exam_global2.py` | `test_es158_kit_ws1920_a1_periodo_fundamental` | dato calculado | 412 | parcial: el periodo T=1/2 lo comprueba math en el test |
| `test_signals_exam_global2.py` | `test_es159_kit_ws1920_a1g_y2_0` | cuenta sobre la salida, dato calculado | 423, 424 | parcial: Y2(0) = DFT[0]·dt calculado en el test |
| `test_signals_exam_global2.py` | `test_es161_kit_ws1920_a2_g2_polos_ceros` | dato calculado | 451 | cumple: ceros cerrados oficiales |
| `test_signals_exam_global2.py` | `test_es162_ilmenau_a4_potencias_parseval` | dato calculado | 474 | parcial: potencia de pico max(u)² en el test |
| `test_signals_exam_global2.py` | `test_es164_meiji2024_q1f_coeficientes` | dato calculado | 501, 502, 504 | parcial: cambio de variable x=t-π hecho en el test |
| `test_signals_exam_global2.py` | `test_es165_meiji2024_q1g_coeficientes_gibbs` | dato calculado | 518, 521, 528, 529, 531 | parcial: salto de Gibbs calculado con math en el test |
| `test_signals_exam_global2.py` | `test_es166_liu2026_p1a_primera_orden` | cuenta sobre la salida | 545 | derivado: G es la respuesta identificada; 2·G(0) en el test |
| `test_signals_exam_global2.py` | `test_es167_liu2025_p1a_ganancia_tau` | cuenta sobre la salida | 556 | derivado: G es la respuesta; 2·G(0) en el test |
| `test_signals_exam_global2.py` | `test_es168_liu2025_p5_sensibilidad` | cuenta sobre la salida | 571 | derivado: S, T oficiales con K=2 elegido; S+T en el test |
| `test_signals_exam_global2.py` | `test_es169_columbia_f04_p1_cos_menos_sin` | dato calculado | 584 | derivado: la señal del motor se construye con la respuesta √2, π/4 |
| `test_signals_exam_global2.py` | `test_es170_columbia_f03_p2_menos_cos_menos_sin` | dato calculado | 596 | derivado: la señal del motor se construye con la respuesta √2, 3π/4 |
| `test_signals_exam_group_delay_detection.py` | `test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro` | cuenta sobre la salida | 55 | cumple: max−min comprueba la constancia oficial |
| `test_signals_exam_tanda1.py` | `test_es41_final_2025_reverberator_errata_en_apartado_7` | dato calculado | 84 | cumple: 15+2/1.8 es el valor oficial corregido (errata documentada) |
| `test_signals_exam_tanda1.py` | `test_es45_final_2023q2_pulso_rectangular_h_y_salida` | cuenta sobre la salida, dato calculado | 177, 189, 191, 193, 194, 195 | parcial: H(f) por DTFT del pulso con escala dt y F=f·dt en el test |
| `test_signals_exam_tanda1.py` | `test_es47_final_2024q1_coeficientes_fourier_periodicas` | dato calculado | 223 | cumple: 0.2251·e^{-jπ/4} es el valor oficial |
| `test_signals_exam_tanda1.py` | `test_es49_final_2024q1_sistema_01n_salidas_y_z` | cuenta sobre la salida, dato calculado | 259, 260, 263 | parcial: Z(F)=Im{H(F)+H(1-F)} sumado en el test; |H|² ya por response_at |
| `test_signals_exam_tanda1.py` | `test_es50_final_2021_06_exponencial_menos40db_y_muestreo` | dato calculado | 286 | cumple: h(t) transcrita (from_exponential_impulse); G_dB(0) y fa=-60 dB por el motor; dt=1/fs con la fs oficial elegida |
| `test_signals_exam_tanda1.py` | `test_es51_final_2021_06_tren_alternado_coeficientes` | dato calculado | 300, 314, 317, 318 | parcial: y=x*h1 escrita a mano como suma de triángulos |
| `test_signals_exam_tanda1.py` | `test_es58_final_2023q1_pulso_bifasico_autocorrelacion` | cuenta sobre la salida | 452, 457 | parcial: valores esperados de la definición, no de la solución oficial (ilegible) |
| `test_signals_exam_tanda1.py` | `test_es59_final_2023q1_dft_p5_delta_desconocidas` | dato calculado | 482, 483, 485, 486, 487, 489 | cumple: valores oficiales con √2 |
| `test_signals_exam_tanda2.py` | `test_es63_control_2018_tdm_coeficientes_n2_n3` | cuenta sobre la salida | 62 | parcial: cociente c1/c0 sobre la salida |
| `test_signals_exam_tanda2.py` | `test_es67_control_2020_12_retardo_instancia_parametrica` | dato calculado | 122, 123 | derivado: instancia Lx=7 elegida; recibida sintetizada y dividida por 3 |
| `test_signals_exam_tanda2.py` | `test_es69_control_2021_05_reverberacion_sala` | dato calculado | 166 | cumple: p6 transcrita del enunciado |
| `test_signals_exam_tanda2.py` | `test_es72_parcial_2021_12_tren_triangular_dsf_potencia` | dato calculado | 236, 237, 238 | cumple: t mod 4 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es73_control_2021_12_muestreo_triangular_pulsos` | cuenta sobre la salida, dato calculado | 259, 260, 261, 268, 269 | parcial: |c_k|² elevado sobre la salida |
| `test_signals_exam_tanda2.py` | `test_es75_control_2023g10_tren_triangular_y_lectura` | dato calculado | 318, 321, 322 | parcial: a1 esperado por fórmula del test; Lx y T no los da el motor |
| `test_signals_exam_tanda2.py` | `test_es80_parcial_2023_onda_cuadrada_dk` | dato calculado | 433, 441 | derivado: solución manuscrita del alumno, no oficial; y(t) aplicada por el test |
| `test_signals_exam_tanda2.py` | `test_es83_segundo_parcial_2024_cuadrada_pm2` | dato calculado | 515 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | dato calculado | 573 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es86_control_2018_tdm_recuperacion_muestreo` | dato calculado | 593, 594, 595, 596 | parcial: Tm y fm_total calculados en el test |
| `test_signals_exam_tanda3.py` | `test_es100_g10_2022_media_movil_5_derivado` | dato calculado | 333, 335, 336, 337 | derivado: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es101_g10_2022_inversion_banda_digital_derivado` | sin motor | 340 | derivado: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es102_parcial2024_suma_11_terminos` | dato calculado | 366, 370 | cumple: H(0) y ceros k/11 con response_at; salidas oficiales |
| `test_signals_exam_tanda3.py` | `test_es103_parcial2024_signo_y_filtro_rect_modulado` | dato calculado | 396 | parcial: la no linealidad sign(x) la aplica el test |
| `test_signals_exam_tanda3.py` | `test_es109_qt2025_cuadrada_dsf_y_fundamental` | cuenta sobre la salida, dato calculado | 509, 519 | parcial: Py = 2|C1|² calculado sobre la salida |
| `test_signals_exam_tanda3.py` | `test_es87_parcial2022_cascada_h1_delta5_h1` | búsqueda, dato calculado | 66, 68 | derivado: instancia alpha=0.5 elegida (oficial simbólico) |
| `test_signals_exam_tanda3.py` | `test_es88_control2023_media_movil_tonos_y_trapecio` | dato calculado | 86, 89, 92, 95, 98 | parcial: núcleo y respuesta continua discretizados por el test |
| `test_signals_exam_tanda3.py` | `test_es91_control2023_tren_triangular_dsf_y_constante` | dato calculado | 143, 144, 150, 151, 155, 156 | parcial: Tp=3T y la señal reescalada los calcula el test |
| `test_signals_exam_tanda3.py` | `test_es93_g10_2021_exp_por_rectangulo` | dato calculado | 200, 201 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es94_g10_2021_modulador_filtrado_aprox6` | cuenta sobre la salida | 216 | parcial: tonos modulados y término DC 3·H(0) calculados en el test |
| `test_signals_exam_tanda3.py` | `test_es95_g10_2021_ecualizador_dos_bandas` | búsqueda, dato calculado | 231, 234, 237, 239, 242 | parcial: y = y1 + y2 sumado en el test |
| `test_signals_exam_tanda3.py` | `test_es97_g20_2021_exp_por_rectangulo` | dato calculado | 277, 278 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es99_g20_2021_ecualizador_bandas_intercambiadas` | búsqueda, dato calculado | 310, 313, 316, 318, 321 | parcial: y = y1 + y2 sumado en el test |

## Revisadas a mano sin señales del heurístico

| Fichero | Prueba | Revisión |
|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es03_exam_2020_2021_triangular_window_reading` | parcial: L_hint=101 sale de la respuesta (M=50) |
| `test_signals_exam_acceptance.py` | `test_es04_exam_2021_rf_access_identification` | cumple: N, L, fm y picos transcritos de la figura |
| `test_signals_exam_acceptance.py` | `test_es05_exam_2023_aliasing_and_frequency_folding` | cumple: tonos y fm del enunciado |
| `test_signals_exam_acceptance.py` | `test_es06_exam_2023_orthogonal_signals_and_matched_filter` | cumple: pulsos transcritos |
| `test_signals_exam_acceptance.py` | `test_es07_exam_2025_reverberator_and_fdm_limits` | parcial: portadoras y fm (80k/180k) elegidas por el test; fm≥120 kHz no lo da el motor |
| `test_signals_exam_acceptance.py` | `test_es11_exam_2022_spectral_inversion_and_matched_filter` | derivado: muestras recibidas inventadas por el test; inversión (-1)^n hecha en el test |
| `test_signals_exam_acceptance.py` | `test_es15_exam_2021_10_28_continuous_exponential_filtering` | cumple: reescrito: H(0), cutoff_hz(60), half_power_hz, first_time_below e y=x*h del motor |
| `test_signals_exam_acceptance.py` | `test_es16_exam_2014_10_22_echo_system_and_inverse_canceler` | cumple: a, M del enunciado; |p| oficial |
| `test_signals_exam_acceptance.py` | `test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation` | cumple: plantilla transcrita |
| `test_signals_exam_global.py` | `test_es110_tudelft_q1_energia_soporte_laplace` | parcial: soporte de x*x por umbral sobre la salida |
| `test_signals_exam_global.py` | `test_es112_tudelft_q2_polos_laplace_inversas` | parcial: solo polos; las antitransformadas pedidas no las da el motor |
| `test_signals_exam_global.py` | `test_es113_tudelft_q4_autocorrelacion_y_H` | cumple: r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales) |
| `test_signals_exam_global.py` | `test_es115_mit_f11_q1_z_transform` | derivado: instancia a=0.5 elegida por el test (enunciado simbólico) |
| `test_signals_exam_global.py` | `test_es117_mit_f11_q4a_sistema_G` | derivado: G(s) es la respuesta identificada del Bode |
| `test_signals_exam_global.py` | `test_es119_mit_s10_q1_z_escalonada` | derivado: instancia alpha=0.5 elegida por el test |
| `test_signals_exam_global.py` | `test_es120_mit_s10_q2_diseno_ct` | derivado: la entrada es la H(s) de la respuesta oficial |
| `test_signals_exam_global.py` | `test_es129_eth_p6_clasificacion_sistemas` | cumple: sistemas discretos del enunciado; clasifica el verificador |
| `test_signals_exam_global.py` | `test_es131_gate_q15_muestreo_aliasing_identico` | cumple: muestras por sample_tones con fm del enunciado (migrado) |
| `test_signals_exam_global.py` | `test_es136_cnu2025_corea_dft_y_alias_derivados` | derivado: solo enunciado (declarado) |
| `test_signals_exam_global2.py` | `test_es137_berkeley_sp21_p1_periodos_discretos` | cumple: periodos por fundamental_period_samples (sin periodo ≤60 en el registro) |
| `test_signals_exam_global2.py` | `test_es142_berkeley_sp21_p5_rl` | parcial: H(s) del circuito RL escrita por el test |
| `test_signals_exam_global2.py` | `test_es143a_por_fotogramas_de_la_animacion` | cumple: y[n] de los fotogramas del motor |
| `test_signals_exam_global2.py` | `test_es145_utaustin_f24_p1_clasificacion` | parcial: sistemas continuos sustituidos por gemelos discretos del test |
| `test_signals_exam_global2.py` | `test_es147_tsinghua2019_q2_convoluciones_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es148_tsinghua2019_q3_z_bilateral_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es151_utokyo2025_p1_convolucion_correlacion_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es152_utokyo2025_p1_comb_autocorr_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es153_purdue_f19_p4abc_energias` | derivado: esperado por oráculo Parseval: la solución oficial es ilegible |
| `test_signals_exam_global2.py` | `test_es157_tuberlin_2013_dft_102` | cumple: magnitudes oficiales; signo de la oficial incoherente con su definición (errata documentada) |
| `test_signals_exam_global2.py` | `test_es160_kit_ws1920_a2_g1_polos` | parcial: G1 tomada de la solución, no del espacio de estados |
| `test_signals_exam_global2.py` | `test_es163_ilmenau_a6_periodicidad_gcd` | cumple: f0 y T por common_fundamental_hz (migrado) |
| `test_signals_exam_global2.py` | `test_es171_columbia_f04_p4_p5_clasificacion` | parcial: sistemas continuos sustituidos por gemelos discretos del test |
| `test_signals_exam_group_delay_detection.py` | `test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` | cumple: τ_g por SignalsService.group_delay |
| `test_signals_exam_group_delay_detection.py` | `test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` | cumple: comparación de igualdad oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` | cumple: comparación de raíces oficiales |
| `test_signals_exam_group_delay_detection.py` | `test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist` | cumple: compara f_m del fotograma con la oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido` | cumple: frecuencia aparente del fotograma |
| `test_signals_exam_group_delay_detection.py` | `test_es178_unr_cs474_ecualizacion_de_histograma_3x3` | cumple: histogram_equalization |
| `test_signals_exam_tanda1.py` | `test_es42_final_2025_rectificador_puerta_y_potencias` | parcial: rectificador aplicado por el test; F=f/fm calculada |
| `test_signals_exam_tanda1.py` | `test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas` | parcial: portadoras f1=B, f2=3B y fm elegidas por el test |
| `test_signals_exam_tanda1.py` | `test_es44_final_2023q2_eco_fir_y_compensador` | cumple: |H1|² con mag_squared del motor |
| `test_signals_exam_tanda1.py` | `test_es46_final_2023q2_lectura_espectral_fundamental` | cumple: N, fm y pico de la figura |
| `test_signals_exam_tanda1.py` | `test_es48_final_2024q1_muestreo_convolucion_triangular` | parcial: y[n] muestreada por el test; suma |h| en el test |
| `test_signals_exam_tanda1.py` | `test_es52_final_2021_06_identificacion_dos_tonos` | cumple: N, L, fs y picos de la figura |
| `test_signals_exam_tanda1.py` | `test_es53_final_2022_usuarios_dft_y_umbrales` | cumple: tonos en Hz por sample_tones (migrado) |
| `test_signals_exam_tanda1.py` | `test_es54_final_2022_canal_exponencial_db_y_duracion` | cumple: H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB |
| `test_signals_exam_tanda1.py` | `test_es55_final_2020_01_10_tremolo_dft_pico` | parcial: entrada con la z(t) filtrada de apartados oficiales previos; argmax en el test |
| `test_signals_exam_tanda1.py` | `test_es56_final_2020_01_10_pulsos_ortogonales_discreto` | parcial: periodificación de h2 hecha por el test |
| `test_signals_exam_tanda1.py` | `test_es57_final_2020_01_13_dos_tonos_ventana_66` | cumple: máximos por SpectrumResult.find_peaks (migrado) |
| `test_signals_exam_tanda1.py` | `test_es60_problema3_musica_aliasing_picos_dft` | cumple: plegado por el motor; posiciones de pico no dependen de A (A=1 declarada) |
| `test_signals_exam_tanda1.py` | `test_es61_fragmento_sistemas_1_y_2_propiedades` | cumple: sistemas transcritos; clasifica el verificador |
| `test_signals_exam_tanda1.py` | `test_es62_final_2023q1_muestreo_banda_5b` | parcial: f_max=5B deducida por el test |
| `test_signals_exam_tanda2.py` | `test_es64_control_2018_sinusoide_enventanada_dft` | cumple: x[n]=3cos(2π0.2n) del enunciado |
| `test_signals_exam_tanda2.py` | `test_es65_control_2019_lectura_kg_frecuencias_amplitudes` | parcial: L_hint=50 es la respuesta pedida (circular) |
| `test_signals_exam_tanda2.py` | `test_es66_control_2019_radar_n_minimo_y_muestreo` | parcial: longitudes 2000/4000 y fm de prueba deducidas por el test |
| `test_signals_exam_tanda2.py` | `test_es68_control_2020_12_periodicidad_ventana_triangular` | cumple: frecuencias por el motor; amplitud discrepante registrada, no asertada |
| `test_signals_exam_tanda2.py` | `test_es70_control_2021_12_edificio_identificacion` | parcial: f_max de prueba (500k/600k) elegidas por el test |
| `test_signals_exam_tanda2.py` | `test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados` | cumple: tonos en Hz y usuario desincronizado por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es74_control_2023g10_pulsos_correlacion_continua` | cumple: pulsos de la figura transcritos |
| `test_signals_exam_tanda2.py` | `test_es76_parcial_2022_senoidal_dft_100_y_10` | cumple: tonos en Hz y alias por sample_tones (migrado) |
| `test_signals_exam_tanda2.py` | `test_es77_parcial_2022_pulso_periodico_autocorrelacion` | cumple: pulso y periodicidad transcritos |
| `test_signals_exam_tanda2.py` | `test_es78_parcial_2023_dft_1000_y_aliasing_8k` | cumple: muestreo a 16 y 8 kHz por sample_tones; el alias lo produce el motor (migrado) |
| `test_signals_exam_tanda2.py` | `test_es79_parcial_2023_correlaciones_pulsos_rect` | derivado: instancia A=B=1, T=2 elegida (oficial simbólico) |
| `test_signals_exam_tanda2.py` | `test_es81_segundo_parcial_2024_fir_eco20` | cumple: errata oficial (10F por 20F) documentada y asertada; ceros oficiales 0.9659 confirman L=20 |
| `test_signals_exam_tanda2.py` | `test_es82_segundo_parcial_2024_fdm_lectura_figura` | parcial: L_hint=100 es la respuesta (circular); amplitud B no asertada |
| `test_signals_exam_tanda2.py` | `test_es84_segundo_parcial_2025_fir_eco10` | cumple: H(z) y p5[n+2] transcritos |
| `test_signals_exam_tanda3.py` | `test_es89_control2023_recursivo_menos_medio` | cumple: |H|² en F=0, 1/4 y H(1/2) con response_at |
| `test_signals_exam_tanda3.py` | `test_es90_control2023_filtro_modulado_paso_bajas` | cumple: H en F=0, 1/2 y |H(1/4)|² con response_at |
| `test_signals_exam_tanda3.py` | `test_es92_g10_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor; f3dB oficial con errata x10 documentada |
| `test_signals_exam_tanda3.py` | `test_es96_g20_2021_exponencial_h_y_f3db` | cumple: f3dB, f1 y t1 por el motor (half_power_hz, cutoff_hz, first_time_below) |
| `test_signals_exam_tanda3.py` | `test_es98_g20_2021_modulador_filtrado_casi_nulo` | cumple: |H| en las frecuencias oficiales con response_at_hz |
| `test_signals_exam_tanda3.py` | `test_es104_parcial2024_dtmf_digital_pulsos` | cumple: pulsos p1000, p100 del enunciado |
| `test_signals_exam_tanda3.py` | `test_es105_parcial2024_dtmf_recursivo_maximo10` | cumple: recurrencia del enunciado |
| `test_signals_exam_tanda3.py` | `test_es106_g30_2014_eco_triangular_energias` | parcial: To=1 elegido y retardo L=To/dt calculado por el test |
| `test_signals_exam_tanda3.py` | `test_es107_g30_2014_cancelador_digital_y_a_menos2` | parcial: D=100 (respuesta) usado como entrada |
| `test_signals_exam_tanda3.py` | `test_es108_qt2025_eco_rectangular_y_H` | parcial: To=1 elegido; retardo y frecuencia normalizada por el test |

## Qué no está demostrado

- Un veredicto «cumple» valida solo ese ejercicio con ese enunciado y esa respuesta oficial (reglas 1-2); no prueba la corrección general del motor.
- Los veredictos son revisión a mano de una persona/agente: criterio, no prueba formal. Casos límite (p. ej. elevar |H|² o expresar F=f/fm) se han tratado como parciales.
- El heurístico es sintáctico: no ve cuentas dentro de auxiliares de módulo ni distingue transcripción de deducción; por eso toda prueba lleva veredicto a mano.
- «parcial», «derivado» y «sin motor» siguen sin resolver por el motor: son huecos abiertos, no éxitos.
- Las erratas oficiales asertadas con el valor correcto (ES-41, ES-81, ES-92, ES-114, ES-157...) dependen del análisis de la errata hecho en la prueba; están documentadas, no confirmadas por los autores de la solución.
- Resultados locales: la CI no se ha ejecutado (bloqueo de facturación de GitHub).
