# SignalsLab: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)

Generado por `python tools/signals_regla11_audit.py --write`. Heurística sintáctica: ver el docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar a mano, no una condena; la ausencia de señales no prueba el cumplimiento.

Totales: 166 pruebas en los ficheros de examen; 93 con señales graves; 93 de ellas revisadas a mano.

Veredictos a mano (señaladas + vistas al leer): cumple: 36, parcial: 49, derivado: 27, sin motor: 7. Solo «cumple» cuenta como resuelto por el motor; «parcial», «derivado» y «sin motor» no cuentan (regla 11).

Pruebas sin señales y sin revisión a mano: 47 (no auditadas a mano: su cumplimiento NO está verificado).

| Fichero | Pruebas | Con señales graves | Revisadas | Señales por fórmula (informativas) |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | 24 | 16 | 16 | 7 |
| `test_signals_exam_global.py` | 27 | 18 | 18 | 26 |
| `test_signals_exam_global2.py` | 36 | 25 | 25 | 29 |
| `test_signals_exam_group_delay_detection.py` | 10 | 1 | 1 | 0 |
| `test_signals_exam_tanda1.py` | 22 | 8 | 8 | 14 |
| `test_signals_exam_tanda2.py` | 24 | 10 | 10 | 18 |
| `test_signals_exam_tanda3.py` | 23 | 15 | 15 | 25 |

## Pruebas con señales graves

| Fichero | Prueba | Tipo | Líneas | Revisión |
|---|---|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es01_exam_2018_tdm_and_windowed_sinusoid` | dato calculado | 77, 78, 82 | parcial: Ej1 (a1/a0 TDM) calculado a mano en el test; Ej2 (DFT) sí por el motor |
| `test_signals_exam_acceptance.py` | `test_es02_exam_2019_radar_propagation_delay_dft` | dato calculado | 112 | derivado: la señal recibida se sintetiza con el retardo y la atenuación de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es08_filter_order_estimates_slides` | dato calculado | 322, 323 | parcial: Fp=fp/fm, Fa=fa/fm normalizadas en el test |
| `test_signals_exam_acceptance.py` | `test_es09_exam_2024_accumulator_regimes_and_dtmf` | búsqueda, cuenta sobre la salida, dato calculado | 373, 381, 382, 383, 387, 388, 398 | parcial: F=f/fs y los bins k=round(fN/fs) los calcula el test |
| `test_signals_exam_acceptance.py` | `test_es10_exam_2023_integrator_nulls_and_iir_modulation` | dato calculado | 421 | parcial: |H| del integrador escrita y evaluada en el test; la modulación (-1)^n la hace el test |
| `test_signals_exam_acceptance.py` | `test_es12_exam_2025_half_wave_rectifier_properties_and_power` | cuenta sobre la salida, dato calculado | 526, 527, 536, 541, 546 | parcial: rectificador, linealidad (suma) y valores teóricos A²/4, A/π en el test |
| `test_signals_exam_acceptance.py` | `test_es13_exam_2022_exponential_channel_effective_duration_and_delay` | cuenta sobre la salida, dato calculado | 566, 569, 571, 572, 576, 579, 587 | parcial: dB, fc, t99 por fórmulas del test; recibida sintetizada con el retardo |
| `test_signals_exam_acceptance.py` | `test_es14_exam_2022_cascade_delay_exponential_convolution` | búsqueda, dato calculado | 620, 621 | parcial: esperado (n-4)a^(n-5) deducido en el test, no transcrito de la solución |
| `test_signals_exam_acceptance.py` | `test_es15_exam_2021_10_28_continuous_exponential_filtering` | dato calculado, sin motor | 630, 647, 650, 653, 658, 662, 666 | sin motor: todo por fórmulas cerradas en el test |
| `test_signals_exam_acceptance.py` | `test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator` | dato calculado | 710, 711 | parcial: ceros del sinc evaluados con la fórmula del test |
| `test_signals_exam_acceptance.py` | `test_es18_exam_2023_12_20_radar_pulse_compression` | dato calculado | 741 | derivado: recibida sintetizada con D y alfa de la respuesta |
| `test_signals_exam_acceptance.py` | `test_es19_exam_2020_01_10_final_musical_tremolo_am` | dato calculado, sin motor | 757, 786, 787, 792, 793 | sin motor: f0, nulos, H(10) y bandas laterales por aritmética del test |
| `test_signals_exam_acceptance.py` | `test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power` | dato calculado, sin motor | 802, 818, 822, 826, 827, 828 | sin motor: Δf, fc y potencias por aritmética del test |
| `test_signals_exam_acceptance.py` | `test_es21_exam_primer_parcial_c1_g10_system_properties` | dato calculado, sin motor | 836, 847, 848, 853, 860, 861, 866, 867 | sin motor: propiedades por aritmética del test |
| `test_signals_exam_acceptance.py` | `test_es23_exam_segon_parcial_2024_radar_doppler_velocity` | dato calculado, sin motor | 905, 919, 923 | parcial: v = f_d c/(2 f0) calculada en el test |
| `test_signals_exam_acceptance.py` | `test_es24_exam_final_2025_fdm_three_carrier_channel_allocation` | dato calculado | 944, 948, 949 | parcial: las portadoras (respuesta) las calcula el test; el motor solo comprueba solape |
| `test_signals_exam_global.py` | `test_es111_tudelft_q3_dsf_exp_y_parseval` | búsqueda, dato calculado | 82, 85, 86, 87, 89, 90, 93 | parcial: Xk por el motor; Px e identidad de Parseval por suma/fórmula del test |
| `test_signals_exam_global.py` | `test_es114_tudelft_q6_polos_realizacion` | dato calculado | 140 | cumple: esperado = raíces cerradas (errata oficial documentada); conclusión «inestable» oficial |
| `test_signals_exam_global.py` | `test_es116_mit_f11_q2_rango_K_estable` | dato calculado | 168 | parcial: H(z) tomada de la solución, no del diagrama; rango K>4.5 por muestreo de K |
| `test_signals_exam_global.py` | `test_es118_mit_f11_q6_filtro_delta_menos_delta3` | dato calculado | 194 | cumple: |H| oficial 2|sin(3Ω/2)| en puntos; lectura con response_at_omega |
| `test_signals_exam_global.py` | `test_es121_mit_s10_q4_feedback_G` | cuenta sobre la salida | 230 | derivado: G es la respuesta oficial; la identidad de Black la calcula el test |
| `test_signals_exam_global.py` | `test_es122_mit_s10_q5_fourier_inversa` | dato calculado | 240 | derivado: la entrada es la x[n] de la respuesta; se comprueba el módulo del enunciado |
| `test_signals_exam_global.py` | `test_es123_mit_f09_q1_estabilidad_feedback` | dato calculado | 251 | parcial: H de lazo cerrado oficial; rango -1<K<1 por muestreo |
| `test_signals_exam_global.py` | `test_es124_stanford2006_q1_operador_promedio` | dato calculado | 269 | derivado: instancia f=cos, h=0.25 y núcleo elegidos por el test |
| `test_signals_exam_global.py` | `test_es125_stanford2006_q2_energia_muestreo` | dato calculado | 283 | derivado: instancia g=sinc elegida; muestras sinc(n) calculadas en el test |
| `test_signals_exam_global.py` | `test_es126_eth_p1_tono_por_recursivo` | búsqueda, dato calculado | 299, 301, 305 | cumple: a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial |
| `test_signals_exam_global.py` | `test_es127_eth_p2_muestreo_periodo_dft` | búsqueda, dato calculado | 317, 318, 322, 323 | parcial: rango de Ts por dos muestras; N0=12 no lo calcula el motor |
| `test_signals_exam_global.py` | `test_es128_eth_p5_fir_psd` | cuenta sobre la salida, dato calculado | 336, 337, 338 | derivado: b0=2, b1=1 son la respuesta; se comprueba que cumple el enunciado |
| `test_signals_exam_global.py` | `test_es130_gate_q13_convolucion_laplace` | dato calculado | 374 | parcial: esperado temporal (t-2)²/2 deducido en el test; la clave oficial está en s |
| `test_signals_exam_global.py` | `test_es131_gate_q15_muestreo_aliasing_identico` | sin motor | 378 | sin motor: muestras calculadas con math en el test |
| `test_signals_exam_global.py` | `test_es132_gate_q16_polos_estable_causal` | dato calculado | 395 | cumple: coeficientes 5/6, 1/6, 1/3 transcritos del enunciado |
| `test_signals_exam_global.py` | `test_es133_gate_q37_q43_antisimetria_energia` | búsqueda, cuenta sobre la salida, dato calculado | 409, 413, 420 | parcial: Q37 instancia elegida; Q43 señal transformada y cociente de energías en el test |
| `test_signals_exam_global.py` | `test_es134_gate_q46_ancho_99pct_energia` | cuenta sobre la salida, dato calculado | 435, 438, 439, 441, 442 | parcial: fracción de energía por bins sumada en el test |
| `test_signals_exam_global.py` | `test_es135_gate_q58_ortogonalidad` | cuenta sobre la salida, dato calculado | 458, 464 | parcial: producto interno por polarización calculado en el test |
| `test_signals_exam_global2.py` | `test_es137_berkeley_sp21_p1_periodos_discretos` | sin motor | 56 | sin motor: periodos comprobados con aritmética del test |
| `test_signals_exam_global2.py` | `test_es138_berkeley_sp21_p2_clasificacion` | dato calculado | 92 | cumple: delta transcrita; el verificador del motor clasifica |
| `test_signals_exam_global2.py` | `test_es139_berkeley_sp21_p43_dsf_diente_sierra` | dato calculado | 102 | cumple: t mod 2 transcribe la periodicidad del enunciado |
| `test_signals_exam_global2.py` | `test_es140_berkeley_sp21_p46_pesos_armonicos` | cuenta sobre la salida, dato calculado | 117, 120, 123, 124 | parcial: 2π|c_k| multiplicado sobre la salida; x(t-3) reescrita por el test |
| `test_signals_exam_global2.py` | `test_es141_berkeley_sp21_p42_eco_magnitud` | dato calculado | 133, 134 | parcial: el eco continuo se modela con un FIR discreto y F=w/2π en el test |
| `test_signals_exam_global2.py` | `test_es143_utaustin_f24_p2_convoluciones` | dato calculado | 156 | cumple: h=[1,1,1,1] transcrita |
| `test_signals_exam_global2.py` | `test_es144_utaustin_f23_p4_polocero` | dato calculado | 188, 193, 194, 195 | derivado: el denominador se construye con los polos de la respuesta |
| `test_signals_exam_global2.py` | `test_es146_utaustin_f24_p6_cubo_espectral` | dato calculado | 223 | parcial: w0=2π/16 y N=64 elegidos por el test (instancia) |
| `test_signals_exam_global2.py` | `test_es149_ntnu08_p2_respuesta_impulsional` | búsqueda, dato calculado | 265, 267 | cumple: coeficientes 5/6, 1/6 transcritos; bucle solo compara |
| `test_signals_exam_global2.py` | `test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion` | cuenta sobre la salida, dato calculado | 276, 281, 287 | parcial: a=-r(1)/r(0) calculado sobre la salida del motor |
| `test_signals_exam_global2.py` | `test_es154_purdue_f19_p4def_areas` | cuenta sobre la salida | 351, 355 | parcial: área = DFT[0]·dt calculada en el test |
| `test_signals_exam_global2.py` | `test_es155_purdue_f19_p4gh_sinc_energia` | dato calculado | 368 | parcial: se mide la energía de x, no la de y=x*h (paso espectral del test) |
| `test_signals_exam_global2.py` | `test_es156_purdue_f19_p2a_dirichlet_muestreo` | dato calculado | 382, 384, 385 | cumple: forma cerrada oficial evaluada en bins |
| `test_signals_exam_global2.py` | `test_es158_kit_ws1920_a1_periodo_fundamental` | dato calculado | 417 | parcial: el periodo T=1/2 lo comprueba math en el test |
| `test_signals_exam_global2.py` | `test_es159_kit_ws1920_a1g_y2_0` | cuenta sobre la salida, dato calculado | 428, 429 | parcial: Y2(0) = DFT[0]·dt calculado en el test |
| `test_signals_exam_global2.py` | `test_es161_kit_ws1920_a2_g2_polos_ceros` | dato calculado | 456 | cumple: ceros cerrados oficiales |
| `test_signals_exam_global2.py` | `test_es162_ilmenau_a4_potencias_parseval` | dato calculado | 479 | parcial: potencia de pico max(u)² en el test |
| `test_signals_exam_global2.py` | `test_es163_ilmenau_a6_periodicidad_gcd` | sin motor | 482 | sin motor: periodicidad comprobada con math en el test |
| `test_signals_exam_global2.py` | `test_es164_meiji2024_q1f_coeficientes` | dato calculado | 506, 507, 509 | parcial: cambio de variable x=t-π hecho en el test |
| `test_signals_exam_global2.py` | `test_es165_meiji2024_q1g_coeficientes_gibbs` | dato calculado | 523, 526, 533, 534, 536 | parcial: salto de Gibbs calculado con math en el test |
| `test_signals_exam_global2.py` | `test_es166_liu2026_p1a_primera_orden` | cuenta sobre la salida | 550 | derivado: G es la respuesta identificada; 2·G(0) en el test |
| `test_signals_exam_global2.py` | `test_es167_liu2025_p1a_ganancia_tau` | cuenta sobre la salida | 561 | derivado: G es la respuesta; 2·G(0) en el test |
| `test_signals_exam_global2.py` | `test_es168_liu2025_p5_sensibilidad` | cuenta sobre la salida | 576 | derivado: S, T oficiales con K=2 elegido; S+T en el test |
| `test_signals_exam_global2.py` | `test_es169_columbia_f04_p1_cos_menos_sin` | dato calculado | 589 | derivado: la señal del motor se construye con la respuesta √2, π/4 |
| `test_signals_exam_global2.py` | `test_es170_columbia_f03_p2_menos_cos_menos_sin` | dato calculado | 601 | derivado: la señal del motor se construye con la respuesta √2, 3π/4 |
| `test_signals_exam_group_delay_detection.py` | `test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro` | cuenta sobre la salida | 55 | cumple: max−min comprueba la constancia oficial |
| `test_signals_exam_tanda1.py` | `test_es41_final_2025_reverberator_errata_en_apartado_7` | dato calculado | 84 | cumple: 15+2/1.8 es el valor oficial corregido (errata documentada) |
| `test_signals_exam_tanda1.py` | `test_es45_final_2023q2_pulso_rectangular_h_y_salida` | cuenta sobre la salida, dato calculado | 177, 189, 191, 193, 194, 195 | parcial: H(f) por DTFT del pulso con escala dt y F=f·dt en el test |
| `test_signals_exam_tanda1.py` | `test_es47_final_2024q1_coeficientes_fourier_periodicas` | dato calculado | 223 | cumple: 0.2251·e^{-jπ/4} es el valor oficial |
| `test_signals_exam_tanda1.py` | `test_es49_final_2024q1_sistema_01n_salidas_y_z` | cuenta sobre la salida, dato calculado | 259, 260, 263 | parcial: Z(F)=Im{H(F)+H(1-F)} sumado en el test; |H|² ya por response_at |
| `test_signals_exam_tanda1.py` | `test_es50_final_2021_06_exponencial_menos40db_y_muestreo` | cuenta sobre la salida, dato calculado | 281, 282, 288 | parcial: cociente |H(fa)|/|H(0)| en el test; fa oficial usada como entrada |
| `test_signals_exam_tanda1.py` | `test_es51_final_2021_06_tren_alternado_coeficientes` | dato calculado | 302, 316, 319, 320 | parcial: y=x*h1 escrita a mano como suma de triángulos |
| `test_signals_exam_tanda1.py` | `test_es58_final_2023q1_pulso_bifasico_autocorrelacion` | cuenta sobre la salida | 458, 463 | parcial: valores esperados de la definición, no de la solución oficial (ilegible) |
| `test_signals_exam_tanda1.py` | `test_es59_final_2023q1_dft_p5_delta_desconocidas` | dato calculado | 488, 489, 491, 492, 493, 495 | cumple: valores oficiales con √2 |
| `test_signals_exam_tanda2.py` | `test_es63_control_2018_tdm_coeficientes_n2_n3` | cuenta sobre la salida | 62 | parcial: cociente c1/c0 sobre la salida |
| `test_signals_exam_tanda2.py` | `test_es67_control_2020_12_retardo_instancia_parametrica` | dato calculado | 122, 123 | derivado: instancia Lx=7 elegida; recibida sintetizada y dividida por 3 |
| `test_signals_exam_tanda2.py` | `test_es69_control_2021_05_reverberacion_sala` | dato calculado | 166 | cumple: p6 transcrita del enunciado |
| `test_signals_exam_tanda2.py` | `test_es72_parcial_2021_12_tren_triangular_dsf_potencia` | dato calculado | 243, 244, 245 | cumple: t mod 4 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es73_control_2021_12_muestreo_triangular_pulsos` | cuenta sobre la salida, dato calculado | 266, 267, 268, 275, 276 | parcial: |c_k|² elevado sobre la salida |
| `test_signals_exam_tanda2.py` | `test_es75_control_2023g10_tren_triangular_y_lectura` | dato calculado | 325, 328, 329 | parcial: a1 esperado por fórmula del test; Lx y T no los da el motor |
| `test_signals_exam_tanda2.py` | `test_es80_parcial_2023_onda_cuadrada_dk` | dato calculado | 442, 450 | derivado: solución manuscrita del alumno, no oficial; y(t) aplicada por el test |
| `test_signals_exam_tanda2.py` | `test_es83_segundo_parcial_2024_cuadrada_pm2` | dato calculado | 519 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4` | dato calculado | 577 | cumple: t mod 2 transcribe la periodicidad |
| `test_signals_exam_tanda2.py` | `test_es86_control_2018_tdm_recuperacion_muestreo` | dato calculado | 597, 598, 599, 600 | parcial: Tm y fm_total calculados en el test |
| `test_signals_exam_tanda3.py` | `test_es100_g10_2022_media_movil_5_derivado` | dato calculado | 335, 337, 338, 339 | derivado: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es101_g10_2022_inversion_banda_digital_derivado` | sin motor | 342 | derivado: sin solución oficial (declarado) |
| `test_signals_exam_tanda3.py` | `test_es102_parcial2024_suma_11_terminos` | dato calculado | 368, 372 | cumple: H(0) y ceros k/11 con response_at; salidas oficiales |
| `test_signals_exam_tanda3.py` | `test_es103_parcial2024_signo_y_filtro_rect_modulado` | dato calculado | 398 | parcial: la no linealidad sign(x) la aplica el test |
| `test_signals_exam_tanda3.py` | `test_es109_qt2025_cuadrada_dsf_y_fundamental` | cuenta sobre la salida, dato calculado | 511, 521 | parcial: Py = 2|C1|² calculado sobre la salida |
| `test_signals_exam_tanda3.py` | `test_es87_parcial2022_cascada_h1_delta5_h1` | búsqueda, dato calculado | 66, 68 | derivado: instancia alpha=0.5 elegida (oficial simbólico) |
| `test_signals_exam_tanda3.py` | `test_es88_control2023_media_movil_tonos_y_trapecio` | dato calculado | 86, 89, 92, 95, 98 | parcial: núcleo y respuesta continua discretizados por el test |
| `test_signals_exam_tanda3.py` | `test_es91_control2023_tren_triangular_dsf_y_constante` | dato calculado | 143, 144, 150, 151, 155, 156 | parcial: Tp=3T y la señal reescalada los calcula el test |
| `test_signals_exam_tanda3.py` | `test_es92_g10_2021_exponencial_h_y_f3db` | cuenta sobre la salida, dato calculado | 178, 182 | parcial: f3dB corregida por el test y t1 por búsqueda |
| `test_signals_exam_tanda3.py` | `test_es93_g10_2021_exp_por_rectangulo` | dato calculado | 201, 202 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es94_g10_2021_modulador_filtrado_aprox6` | cuenta sobre la salida | 217 | parcial: tonos modulados y término DC 3·H(0) calculados en el test |
| `test_signals_exam_tanda3.py` | `test_es95_g10_2021_ecualizador_dos_bandas` | búsqueda, dato calculado | 232, 235, 238, 240, 243 | parcial: y = y1 + y2 sumado en el test |
| `test_signals_exam_tanda3.py` | `test_es96_g20_2021_exponencial_h_y_f3db` | cuenta sobre la salida, dato calculado | 258, 260 | parcial: t1 por búsqueda en la respuesta muestreada |
| `test_signals_exam_tanda3.py` | `test_es97_g20_2021_exp_por_rectangulo` | dato calculado | 279, 280 | cumple: y(t) oficial transcrita por tramos |
| `test_signals_exam_tanda3.py` | `test_es99_g20_2021_ecualizador_bandas_intercambiadas` | búsqueda, dato calculado | 312, 315, 318, 320, 323 | parcial: y = y1 + y2 sumado en el test |

## Revisadas a mano sin señales del heurístico

| Fichero | Prueba | Revisión |
|---|---|---|
| `test_signals_exam_acceptance.py` | `test_es11_exam_2022_spectral_inversion_and_matched_filter` | derivado: muestras recibidas inventadas por el test; inversión (-1)^n hecha en el test |
| `test_signals_exam_global.py` | `test_es112_tudelft_q2_polos_laplace_inversas` | parcial: solo polos; las antitransformadas pedidas no las da el motor |
| `test_signals_exam_global.py` | `test_es113_tudelft_q4_autocorrelacion_y_H` | cumple: r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales) |
| `test_signals_exam_global.py` | `test_es115_mit_f11_q1_z_transform` | derivado: instancia a=0.5 elegida por el test (enunciado simbólico) |
| `test_signals_exam_global.py` | `test_es119_mit_s10_q1_z_escalonada` | derivado: instancia alpha=0.5 elegida por el test |
| `test_signals_exam_global.py` | `test_es120_mit_s10_q2_diseno_ct` | derivado: la entrada es la H(s) de la respuesta oficial |
| `test_signals_exam_global.py` | `test_es136_cnu2025_corea_dft_y_alias_derivados` | derivado: solo enunciado (declarado) |
| `test_signals_exam_global2.py` | `test_es143a_por_fotogramas_de_la_animacion` | cumple: y[n] de los fotogramas del motor |
| `test_signals_exam_global2.py` | `test_es147_tsinghua2019_q2_convoluciones_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es148_tsinghua2019_q3_z_bilateral_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es151_utokyo2025_p1_convolucion_correlacion_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es152_utokyo2025_p1_comb_autocorr_derivado` | derivado: sin soluciones (declarado) |
| `test_signals_exam_global2.py` | `test_es160_kit_ws1920_a2_g1_polos` | parcial: G1 tomada de la solución, no del espacio de estados |
| `test_signals_exam_group_delay_detection.py` | `test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0` | cumple: τ_g por SignalsService.group_delay |
| `test_signals_exam_group_delay_detection.py` | `test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss` | cumple: comparación de igualdad oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2` | cumple: R, p y w por autocorrelation_mse_statistics |
| `test_signals_exam_group_delay_detection.py` | `test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido` | cumple: comparación de raíces oficiales |
| `test_signals_exam_group_delay_detection.py` | `test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist` | cumple: compara f_m del fotograma con la oficial |
| `test_signals_exam_group_delay_detection.py` | `test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido` | cumple: frecuencia aparente del fotograma |
| `test_signals_exam_group_delay_detection.py` | `test_es178_unr_cs474_ecualizacion_de_histograma_3x3` | cumple: histogram_equalization |
| `test_signals_exam_tanda1.py` | `test_es44_final_2023q2_eco_fir_y_compensador` | cumple: |H1|² con mag_squared del motor |
| `test_signals_exam_tanda1.py` | `test_es54_final_2022_canal_exponencial_db_y_duracion` | cumple: H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB |
| `test_signals_exam_tanda3.py` | `test_es89_control2023_recursivo_menos_medio` | cumple: |H|² en F=0, 1/4 y H(1/2) con response_at |
| `test_signals_exam_tanda3.py` | `test_es90_control2023_filtro_modulado_paso_bajas` | cumple: H en F=0, 1/2 y |H(1/4)|² con response_at |
| `test_signals_exam_tanda3.py` | `test_es98_g20_2021_modulador_filtrado_casi_nulo` | cumple: |H| en las frecuencias oficiales con response_at_hz |
