# SPDX-License-Identifier: MIT
"""Auditoría estática de la regla 11 (AGENTS.md) para los exámenes de SignalsLab:
«el motor resuelve el examen; la prueba solo comprueba» (2026-12-19).

Uso (desde la raíz):  python tools/signals_regla11_audit.py [--write]

Recorre ``tests/test_signals_exam*.py`` y, en cada prueba, clasifica estas señales:

* ``sin motor`` (grave): la prueba no llama a ninguna función del motor (ni a un auxiliar
  de módulo ``_x`` que lo llame); las funciones definidas dentro de la prueba no cuentan;
* ``cuenta sobre la salida`` (grave): aritmética en la que interviene un nombre ligado al
  resultado de una llamada al motor (o un atributo/índice suyo), fuera de la forma de
  comparación ``abs(a - b) <op> tol`` o de ``pytest.approx``;
* ``dato calculado``: aritmética entre números o nombres al preparar la entrada (p. ej.
  ``f / fs``, ``round(f * N / fs)``) o el valor esperado;
* ``búsqueda``: ``while`` o ``for`` sobre ``range(...)`` fuera de una comprensión que
  construye la señal;
* ``señal por fórmula`` (informativa): una comprensión que evalúa la fórmula de una señal
  del enunciado muestra a muestra. Es transcripción si la fórmula está en el enunciado;
  se lista para revisar, no cuenta como incumplimiento.

No cuentan: multiplicar o dividir por potencias de 10, literales negativos,
``Fraction(a, b)``, la aritmética dentro de ``pytest.approx``, de una ``lambda`` o de
una función interna ``oficial*``/``enunciado*``.

**Límites.** Heurística sintáctica: no ve cuentas en auxiliares de módulo, no distingue
una transcripción literal de una deducción y puede marcar transcripciones legítimas
(p. ej. una frecuencia expresada en el enunciado como ``8π/3``). La revisión a mano
manda; su resultado se anota en ``REVISADOS`` y en el informe. La ausencia de señales
no prueba que la prueba cumpla la regla.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "labs" / "SIGNALS_REGLA11_AUDITORIA.md"

#: funciones que no son el motor (sus resultados no son «salida del motor»)
_NO_MOTOR = {"abs", "max", "min", "sum", "len", "range", "list", "tuple", "sorted", "round", "int",
             "float", "complex", "zip", "enumerate", "any", "all", "set", "dict", "str", "next",
             "approx", "Fraction", "F", "isclose", "map", "filter", "reversed", "print"}
_MODULOS_NO_MOTOR = {"math", "cmath", "pytest", "np", "numpy", "random", "statistics", "itertools"}

#: pruebas revisadas a mano: nombre → (veredicto, nota). Veredictos: "cumple", "parcial", "discrepancia",
#: "derivado", "sin motor". Se rellenan tras la revisión; el informe los muestra junto a las señales.
REVISADOS: dict = {
    # test_signals_exam_group_delay_detection.py (2026-12-19)
    "test_es173_mit6341_ps2_2b_retardo_constante_entero_sin_ser_retardo_puro": ("cumple", "max−min comprueba la constancia oficial"),
    "test_es174_uiuc_ece313_fa17_final_11d_ml_pfa_igual_pmiss": ("cumple", "comparación de igualdad oficial"),
    "test_es177_mit6341_ps2_3a_fase_minima_por_paso_todo_y_barrido": ("cumple", "comparación de raíces oficiales"),
    "test_es66_upc_control_2019_fm_minima_en_el_fotograma_de_nyquist": ("cumple", "compara f_m del fotograma con la oficial"),
    # migradas a TransferFunction*.response_at* (2026-12-19): ya sin cuenta sobre la salida
    "test_es44_final_2023q2_eco_fir_y_compensador": ("cumple", "|H1|² con mag_squared del motor"),
    "test_es54_final_2022_canal_exponencial_db_y_duracion": ("cumple", "H(0.2 Hz) con response_at_hz: módulo, fase en rad y dB"),
    "test_es89_control2023_recursivo_menos_medio": ("cumple", "|H|² en F=0, 1/4 y H(1/2) con response_at"),
    "test_es90_control2023_filtro_modulado_paso_bajas": ("cumple", "H en F=0, 1/2 y |H(1/4)|² con response_at"),
    "test_es98_g20_2021_modulador_filtrado_casi_nulo": ("cumple", "|H| en las frecuencias oficiales con response_at_hz"),
    "test_es113_tudelft_q4_autocorrelacion_y_H": ("cumple", "r[n] y H(0), H(π) por el motor (Q4b/c fuera, parciales)"),
    # escritas con la regla 11 en esta pasada (transcriben enunciado y respuesta oficial)
    "test_es143a_por_fotogramas_de_la_animacion": ("cumple", "y[n] de los fotogramas del motor"),
    "test_es172_mit6341_ps2_2a_retardo_de_grupo_negativo_en_w0": ("cumple", "τ_g por SignalsService.group_delay"),
    "test_es175_umd_enee630_p7_b2_wiener_dos_coeficientes": ("cumple", "R, p y w por autocorrelation_mse_statistics"),
    "test_es176_umd_enee630_p7_b3_wiener_con_u_n_menos_2": ("cumple", "R, p y w por autocorrelation_mse_statistics"),
    "test_es76_upc_parcial_2022_alias_a_continua_en_el_barrido": ("cumple", "frecuencia aparente del fotograma"),
    "test_es178_unr_cs474_ecualizacion_de_histograma_3x3": ("cumple", "histogram_equalization"),
    # declaradas derivadas en el nombre (sin solución oficial)
    "test_es100_g10_2022_media_movil_5_derivado": ("derivado", "sin solución oficial (declarado)"),
    "test_es101_g10_2022_inversion_banda_digital_derivado": ("derivado", "sin solución oficial (declarado)"),
    "test_es136_cnu2025_corea_dft_y_alias_derivados": ("derivado", "solo enunciado (declarado)"),
    "test_es147_tsinghua2019_q2_convoluciones_derivado": ("derivado", "sin soluciones (declarado)"),
    "test_es148_tsinghua2019_q3_z_bilateral_derivado": ("derivado", "sin soluciones (declarado)"),
    "test_es151_utokyo2025_p1_convolucion_correlacion_derivado": ("derivado", "sin soluciones (declarado)"),
    "test_es152_utokyo2025_p1_comb_autocorr_derivado": ("derivado", "sin soluciones (declarado)"),
    # destapadas al dejar de excluir «parcial» del nombre (examen parcial, no veredicto)
    "test_es21_exam_primer_parcial_c1_g10_system_properties": ("sin motor", "propiedades por aritmética del test"),
    "test_es72_parcial_2021_12_tren_triangular_dsf_potencia": ("cumple", "t mod 4 transcribe la periodicidad"),
    "test_es80_parcial_2023_onda_cuadrada_dk": ("derivado", "solución manuscrita del alumno, no oficial; y(t) aplicada por el test"),
    "test_es83_segundo_parcial_2024_cuadrada_pm2": ("cumple", "t mod 2 transcribe la periodicidad"),
    "test_es85_segundo_parcial_2025_fdm_lectura_y_cuadrada4": ("cumple", "t mod 2 transcribe la periodicidad"),
    "test_es87_parcial2022_cascada_h1_delta5_h1": ("derivado", "instancia alpha=0.5 elegida (oficial simbólico)"),
    "test_es102_parcial2024_suma_11_terminos": ("cumple", "H(0) y ceros k/11 con response_at; salidas oficiales"),
    "test_es103_parcial2024_signo_y_filtro_rect_modulado": ("parcial", "la no linealidad sign(x) la aplica el test"),
    # revisión a mano de las pruebas sin señales (2026-12-19, segunda pasada)
    "test_es03_exam_2020_2021_triangular_window_reading": ("parcial", "L_hint=101 sale de la respuesta (M=50)"),
    "test_es04_exam_2021_rf_access_identification": ("cumple", "N, L, fm y picos transcritos de la figura"),
    "test_es05_exam_2023_aliasing_and_frequency_folding": ("cumple", "tonos y fm del enunciado"),
    "test_es06_exam_2023_orthogonal_signals_and_matched_filter": ("cumple", "pulsos transcritos"),
    "test_es07_exam_2025_reverberator_and_fdm_limits": ("parcial", "portadoras y fm (80k/180k) elegidas por el test; fm≥120 kHz no lo da el motor"),
    "test_es16_exam_2014_10_22_echo_system_and_inverse_canceler": ("cumple", "a, M del enunciado; |p| oficial"),
    "test_es22_exam_segon_parcial_chebyshev_and_cauer_order_estimation": ("cumple", "plantilla transcrita"),
    "test_es110_tudelft_q1_energia_soporte_laplace": ("cumple", "energía y soporte de x*x por Signal.energy/support (migrado)"),
    "test_es117_mit_f11_q4a_sistema_G": ("derivado", "G(s) es la respuesta identificada del Bode"),
    "test_es129_eth_p6_clasificacion_sistemas": ("cumple", "sistemas discretos del enunciado; clasifica el verificador"),
    "test_es142_berkeley_sp21_p5_rl": ("parcial", "H(s) del circuito RL escrita por el test"),
    "test_es145_utaustin_f24_p1_clasificacion": ("parcial", "sistemas continuos sustituidos por gemelos discretos del test"),
    "test_es153_purdue_f19_p4abc_energias": ("derivado", "esperado por oráculo Parseval: la solución oficial es ilegible"),
    "test_es157_tuberlin_2013_dft_102": ("cumple", "magnitudes oficiales; signo de la oficial incoherente con su definición (errata documentada)"),
    "test_es171_columbia_f04_p4_p5_clasificacion": ("parcial", "sistemas continuos sustituidos por gemelos discretos del test"),
    "test_es42_final_2025_rectificador_puerta_y_potencias": ("parcial", "rectificador aplicado por el test; F=f/fm calculada"),
    "test_es43_final_2025_fdm_criterio_oficial_vs_bandas_completas": ("parcial", "portadoras f1=B, f2=3B y fm elegidas por el test"),
    "test_es46_final_2023q2_lectura_espectral_fundamental": ("cumple", "N, fm y pico de la figura"),
    "test_es48_final_2024q1_muestreo_convolucion_triangular": ("parcial", "y[n] muestreada por el test; suma |h| en el test"),
    "test_es52_final_2021_06_identificacion_dos_tonos": ("cumple", "N, L, fs y picos de la figura"),
    "test_es53_final_2022_usuarios_dft_y_umbrales": ("cumple", "tonos en Hz por sample_tones (migrado)"),
    "test_es55_final_2020_01_10_tremolo_dft_pico": ("parcial", "entrada con la z(t) filtrada de apartados oficiales previos; argmax en el test"),
    "test_es56_final_2020_01_10_pulsos_ortogonales_discreto": ("parcial", "periodificación de h2 hecha por el test"),
    "test_es57_final_2020_01_13_dos_tonos_ventana_66": ("cumple", "máximos por SpectrumResult.find_peaks (migrado)"),
    "test_es60_problema3_musica_aliasing_picos_dft": ("cumple", "plegado por el motor; posiciones de pico no dependen de A (A=1 declarada)"),
    "test_es61_fragmento_sistemas_1_y_2_propiedades": ("cumple", "sistemas transcritos; clasifica el verificador"),
    "test_es62_final_2023q1_muestreo_banda_5b": ("parcial", "f_max=5B deducida por el test"),
    "test_es64_control_2018_sinusoide_enventanada_dft": ("cumple", "x[n]=3cos(2π0.2n) del enunciado"),
    "test_es65_control_2019_lectura_kg_frecuencias_amplitudes": ("parcial", "L_hint=50 es la respuesta pedida (circular)"),
    "test_es66_control_2019_radar_n_minimo_y_muestreo": ("parcial", "longitudes 2000/4000 y fm de prueba deducidas por el test"),
    "test_es68_control_2020_12_periodicidad_ventana_triangular": ("cumple", "frecuencias por el motor; amplitud discrepante registrada, no asertada"),
    "test_es70_control_2021_12_edificio_identificacion": ("parcial", "f_max de prueba (500k/600k) elegidas por el test"),
    "test_es71_parcial_2021_12_usuarios_sincronizados_y_desincronizados": ("cumple", "tonos en Hz y usuario desincronizado por sample_tones (migrado)"),
    "test_es74_control_2023g10_pulsos_correlacion_continua": ("cumple", "pulsos de la figura transcritos"),
    "test_es76_parcial_2022_senoidal_dft_100_y_10": ("cumple", "tonos en Hz y alias por sample_tones (migrado)"),
    "test_es77_parcial_2022_pulso_periodico_autocorrelacion": ("cumple", "pulso y periodicidad transcritos"),
    "test_es78_parcial_2023_dft_1000_y_aliasing_8k": ("cumple", "muestreo a 16 y 8 kHz por sample_tones; el alias lo produce el motor (migrado)"),
    "test_es79_parcial_2023_correlaciones_pulsos_rect": ("derivado", "instancia A=B=1, T=2 elegida (oficial simbólico)"),
    "test_es81_segundo_parcial_2024_fir_eco20": ("cumple", "errata oficial (10F por 20F) documentada y asertada; ceros oficiales 0.9659 confirman L=20"),
    "test_es82_segundo_parcial_2024_fdm_lectura_figura": ("parcial", "L_hint=100 es la respuesta (circular); amplitud B no asertada"),
    "test_es84_segundo_parcial_2025_fir_eco10": ("cumple", "H(z) y p5[n+2] transcritos"),
    "test_es104_parcial2024_dtmf_digital_pulsos": ("cumple", "pulsos p1000, p100 del enunciado"),
    "test_es105_parcial2024_dtmf_recursivo_maximo10": ("cumple", "recurrencia del enunciado"),
    "test_es106_g30_2014_eco_triangular_energias": ("parcial", "To=1 elegido y retardo L=To/dt calculado por el test"),
    "test_es107_g30_2014_cancelador_digital_y_a_menos2": ("parcial", "D=100 (respuesta) usado como entrada"),
    "test_es108_qt2025_eco_rectangular_y_H": ("parcial", "To=1 elegido; retardo y frecuencia normalizada por el test"),
    # revisión a mano de las pruebas señaladas y de las vistas al leerlas (2026-12-19)
    "test_es01_exam_2018_tdm_and_windowed_sinusoid": ("cumple", "a1/a0 por relative_magnitude del analizador; DFT por el motor (migrado)"),
    "test_es02_exam_2019_radar_propagation_delay_dft": ("derivado", "la señal recibida se sintetiza con el retardo y la atenuación de la respuesta"),
    "test_es08_filter_order_estimates_slides": ("cumple", "plantilla en Hz por FilterTemplate.from_hz; órdenes por igualdad exacta (60/61, 9, 5, 4)"),
    "test_es09_exam_2024_accumulator_regimes_and_dtmf": ("cumple", "tonos en Hz por sample_tones y bins por bin_of_hz (migrado)"),
    "test_es10_exam_2023_integrator_nulls_and_iir_modulation": ("parcial", "|H| del integrador escrita y evaluada en el test; la modulación (-1)^n la hace el test"),
    "test_es11_exam_2022_spectral_inversion_and_matched_filter": ("derivado", "muestras recibidas inventadas por el test; inversión (-1)^n hecha en el test"),
    "test_es12_exam_2025_half_wave_rectifier_properties_and_power": ("parcial", "rectificador, linealidad (suma) y valores teóricos A²/4, A/π en el test"),
    "test_es13_exam_2022_exponential_channel_effective_duration_and_delay": ("parcial", "dB, fc, t99 por fórmulas del test; recibida sintetizada con el retardo"),
    "test_es14_exam_2022_cascade_delay_exponential_convolution": ("parcial", "esperado (n-4)a^(n-5) deducido en el test, no transcrito de la solución"),
    "test_es15_exam_2021_10_28_continuous_exponential_filtering": ("cumple", "reescrito: H(0), cutoff_hz(60), half_power_hz, first_time_below e y=x*h del motor"),
    "test_es17_exam_2023_01_19_final_sinc_zeros_and_reverberator": ("parcial", "ceros del sinc evaluados con la fórmula del test"),
    "test_es18_exam_2023_12_20_radar_pulse_compression": ("derivado", "recibida sintetizada con D y alfa de la respuesta"),
    "test_es19_exam_2020_01_10_final_musical_tremolo_am": ("sin motor", "f0, nulos, H(10) y bandas laterales por aritmética del test"),
    "test_es20_exam_solucions_p3_sst_dtmf_tone_separation_and_power": ("sin motor", "Δf, fc y potencias por aritmética del test; amplitudes A=2 sin fuente localizada"),
    "test_es23_exam_segon_parcial_2024_radar_doppler_velocity": ("parcial", "v = f_d c/(2 f0) calculada en el test"),
    "test_es24_exam_final_2025_fdm_three_carrier_channel_allocation": ("parcial", "las portadoras (respuesta) las calcula el test; el motor solo comprueba solape"),
    "test_es111_tudelft_q3_dsf_exp_y_parseval": ("parcial", "Xk por el motor; Px e identidad de Parseval por suma/fórmula del test"),
    "test_es112_tudelft_q2_polos_laplace_inversas": ("parcial", "solo polos; las antitransformadas pedidas no las da el motor"),
    "test_es114_tudelft_q6_polos_realizacion": ("cumple", "esperado = raíces cerradas (errata oficial documentada); conclusión «inestable» oficial"),
    "test_es115_mit_f11_q1_z_transform": ("derivado", "instancia a=0.5 elegida por el test (enunciado simbólico)"),
    "test_es116_mit_f11_q2_rango_K_estable": ("parcial", "H(z) tomada de la solución, no del diagrama; rango K>4.5 por muestreo de K"),
    "test_es118_mit_f11_q6_filtro_delta_menos_delta3": ("cumple", "|H| oficial 2|sin(3Ω/2)| en puntos; lectura con response_at_omega"),
    "test_es119_mit_s10_q1_z_escalonada": ("derivado", "instancia alpha=0.5 elegida por el test"),
    "test_es120_mit_s10_q2_diseno_ct": ("derivado", "la entrada es la H(s) de la respuesta oficial"),
    "test_es121_mit_s10_q4_feedback_G": ("derivado", "G es la respuesta oficial; la identidad de Black la calcula el test"),
    "test_es122_mit_s10_q5_fourier_inversa": ("derivado", "la entrada es la x[n] de la respuesta; se comprueba el módulo del enunciado"),
    "test_es123_mit_f09_q1_estabilidad_feedback": ("parcial", "H de lazo cerrado oficial; rango -1<K<1 por muestreo"),
    "test_es124_stanford2006_q1_operador_promedio": ("derivado", "instancia f=cos, h=0.25 y núcleo elegidos por el test"),
    "test_es125_stanford2006_q2_energia_muestreo": ("derivado", "instancia g=sinc elegida; muestras sinc(n) calculadas en el test"),
    "test_es126_eth_p1_tono_por_recursivo": ("cumple", "a=-√3/3 es dato; el bucle solo compara muestras con la salida oficial"),
    "test_es127_eth_p2_muestreo_periodo_dft": ("parcial", "rango de Ts por dos muestras; N0=12 no lo calcula el motor"),
    "test_es128_eth_p5_fir_psd": ("derivado", "b0=2, b1=1 son la respuesta; se comprueba que cumple el enunciado"),
    "test_es130_gate_q13_convolucion_laplace": ("parcial", "esperado temporal (t-2)²/2 deducido en el test; la clave oficial está en s"),
    "test_es131_gate_q15_muestreo_aliasing_identico": ("cumple", "muestras por sample_tones con fm del enunciado (migrado)"),
    "test_es132_gate_q16_polos_estable_causal": ("cumple", "coeficientes 5/6, 1/6, 1/3 transcritos del enunciado"),
    "test_es133_gate_q37_q43_antisimetria_energia": ("parcial", "Q37 instancia elegida; Q43 señal transformada y cociente de energías en el test"),
    "test_es134_gate_q46_ancho_99pct_energia": ("cumple", "B por energy_bandwidth_hz dentro del intervalo oficial (migrado)"),
    "test_es135_gate_q58_ortogonalidad": ("derivado", "instancia n=1 elegida (oficial simbólico en n); producto interno por polarización en el test"),
    "test_es137_berkeley_sp21_p1_periodos_discretos": ("cumple", "periodos por fundamental_period_samples (sin periodo ≤60 en el registro)"),
    "test_es138_berkeley_sp21_p2_clasificacion": ("cumple", "delta transcrita; el verificador del motor clasifica"),
    "test_es139_berkeley_sp21_p43_dsf_diente_sierra": ("cumple", "t mod 2 transcribe la periodicidad del enunciado"),
    "test_es140_berkeley_sp21_p46_pesos_armonicos": ("parcial", "2π|c_k| multiplicado sobre la salida; x(t-3) reescrita por el test"),
    "test_es141_berkeley_sp21_p42_eco_magnitud": ("parcial", "el eco continuo se modela con un FIR discreto y F=w/2π en el test"),
    "test_es143_utaustin_f24_p2_convoluciones": ("cumple", "h=[1,1,1,1] transcrita"),
    "test_es144_utaustin_f23_p4_polocero": ("derivado", "el denominador se construye con los polos de la respuesta"),
    "test_es146_utaustin_f24_p6_cubo_espectral": ("parcial", "w0=2π/16 y N=64 elegidos por el test (instancia)"),
    "test_es149_ntnu08_p2_respuesta_impulsional": ("cumple", "coeficientes 5/6, 1/6 transcritos; bucle solo compara"),
    "test_es150_ntnu08_p2d_p4a_autocorrelacion_prediccion": ("cumple", "a por levinson_durbin sobre r del motor (migrado)"),
    "test_es154_purdue_f19_p4def_areas": ("derivado", "esperado por oráculo (oficial ilegible, clase ES-153); área DFT[0]·dt en el test"),
    "test_es155_purdue_f19_p4gh_sinc_energia": ("derivado", "esperado por oráculo (oficial ilegible); se mide x, no y"),
    "test_es156_purdue_f19_p2a_dirichlet_muestreo": ("derivado", "esperado por oráculo DTFT (oficial ilegible, clase ES-153)"),
    "test_es158_kit_ws1920_a1_periodo_fundamental": ("cumple", "T=1/2 por fundamental_period_samples (migrado)"),
    "test_es159_kit_ws1920_a1g_y2_0": ("cumple", "Y2(0) por Signal.integral (migrado)"),
    "test_es160_kit_ws1920_a2_g1_polos": ("parcial", "G1 tomada de la solución, no del espacio de estados"),
    "test_es161_kit_ws1920_a2_g2_polos_ceros": ("cumple", "ceros cerrados oficiales"),
    "test_es162_ilmenau_a4_potencias_parseval": ("parcial", "potencia de pico max(u)² en el test"),
    "test_es163_ilmenau_a6_periodicidad_gcd": ("cumple", "f0 y T por common_fundamental_hz (migrado)"),
    "test_es164_meiji2024_q1f_coeficientes": ("cumple", "f en [-π,π) transcrita; t_start del analizador (migrado)"),
    "test_es165_meiji2024_q1g_coeficientes_gibbs": ("parcial", "salto de Gibbs calculado con math en el test"),
    "test_es166_liu2026_p1a_primera_orden": ("derivado", "G es la respuesta identificada; 2·G(0) en el test"),
    "test_es167_liu2025_p1a_ganancia_tau": ("derivado", "G es la respuesta; 2·G(0) en el test"),
    "test_es168_liu2025_p5_sensibilidad": ("derivado", "S, T oficiales con K=2 elegido; S+T en el test"),
    "test_es169_columbia_f04_p1_cos_menos_sin": ("derivado", "la señal del motor se construye con la respuesta √2, π/4"),
    "test_es170_columbia_f03_p2_menos_cos_menos_sin": ("derivado", "la señal del motor se construye con la respuesta √2, 3π/4"),
    "test_es41_final_2025_reverberator_errata_en_apartado_7": ("cumple", "15+2/1.8 es el valor oficial corregido (errata documentada)"),
    "test_es45_final_2023q2_pulso_rectangular_h_y_salida": ("parcial", "H(f) por DTFT del pulso con escala dt y F=f·dt en el test"),
    "test_es47_final_2024q1_coeficientes_fourier_periodicas": ("cumple", "0.2251·e^{-jπ/4} es el valor oficial"),
    "test_es49_final_2024q1_sistema_01n_salidas_y_z": ("parcial", "Z(F)=Im{H(F)+H(1-F)} sumado en el test; |H|² ya por response_at"),
    "test_es50_final_2021_06_exponencial_menos40db_y_muestreo": ("cumple", "h(t) transcrita (from_exponential_impulse); G_dB(0) y fa=-60 dB por el motor; dt=1/fs con la fs oficial elegida"),
    "test_es51_final_2021_06_tren_alternado_coeficientes": ("parcial", "y=x*h1 escrita a mano como suma de triángulos"),
    "test_es58_final_2023q1_pulso_bifasico_autocorrelacion": ("parcial", "valores esperados de la definición, no de la solución oficial (ilegible)"),
    "test_es59_final_2023q1_dft_p5_delta_desconocidas": ("cumple", "valores oficiales con √2"),
    "test_es63_control_2018_tdm_coeficientes_n2_n3": ("cumple", "a1/a0 por relative_magnitude (migrado)"),
    "test_es67_control_2020_12_retardo_instancia_parametrica": ("derivado", "instancia Lx=7 elegida; recibida sintetizada y dividida por 3"),
    "test_es69_control_2021_05_reverberacion_sala": ("cumple", "p6 transcrita del enunciado"),
    "test_es73_control_2021_12_muestreo_triangular_pulsos": ("cumple", "|a_k|² por harmonic_powers del motor (migrado)"),
    "test_es75_control_2023g10_tren_triangular_y_lectura": ("parcial", "a1 esperado por fórmula del test; Lx y T no los da el motor"),
    "test_es86_control_2018_tdm_recuperacion_muestreo": ("parcial", "Tm y fm_total calculados en el test"),
    "test_es88_control2023_media_movil_tonos_y_trapecio": ("parcial", "núcleo y respuesta continua discretizados por el test"),
    "test_es91_control2023_tren_triangular_dsf_y_constante": ("parcial", "Tp=3T y la señal reescalada los calcula el test"),
    "test_es92_g10_2021_exponencial_h_y_f3db": ("cumple", "f3dB, f1 y t1 por el motor; f3dB oficial con errata x10 documentada"),
    "test_es93_g10_2021_exp_por_rectangulo": ("cumple", "y(t) oficial transcrita por tramos"),
    "test_es94_g10_2021_modulador_filtrado_aprox6": ("parcial", "tonos modulados y término DC 3·H(0) calculados en el test"),
    "test_es95_g10_2021_ecualizador_dos_bandas": ("cumple", "y por TransferFunctionZ.parallel (migrado)"),
    "test_es96_g20_2021_exponencial_h_y_f3db": ("cumple", "f3dB, f1 y t1 por el motor (half_power_hz, cutoff_hz, first_time_below)"),
    "test_es97_g20_2021_exp_por_rectangulo": ("cumple", "y(t) oficial transcrita por tramos"),
    "test_es99_g20_2021_ecualizador_bandas_intercambiadas": ("cumple", "y por TransferFunctionZ.parallel (migrado)"),
    "test_es109_qt2025_cuadrada_dsf_y_fundamental": ("cumple", "Py por FourierSeriesReport.power_in_band(1, 1) (migrado)"),
}


def ficheros() -> list:
    return sorted((RAIZ / "tests").glob("test_signals_exam*.py"))


def _potencia_de_10(n) -> bool:
    try:
        v = ast.literal_eval(n)
    except Exception:
        return False
    if not isinstance(v, (int, float)) or v == 0:
        return False
    import math

    e = math.log10(abs(v))
    return abs(e - round(e)) < 1e-12


def _es_comparacion_abs(b: ast.BinOp, padres) -> bool:
    """a - b directamente dentro de abs(...) que forma parte de una comparación."""
    if not isinstance(b.op, ast.Sub):
        return False
    p = padres.get(id(b))
    return isinstance(p, ast.Call) and getattr(p.func, "id", "") == "abs"


def _nombre_llamada(c: ast.Call) -> tuple:
    f = c.func
    if isinstance(f, ast.Name):
        return None, f.id
    if isinstance(f, ast.Attribute):
        base = f.value
        while isinstance(base, ast.Attribute):
            base = base.value
        return getattr(base, "id", None), f.attr
    return None, ""


#: auxiliares de módulo (``_coeffs``, ``_sig``...) que llaman al motor; se rellena por fichero
_AUX_MOTOR: set = set()


def _es_motor(c: ast.Call) -> bool:
    mod, fn = _nombre_llamada(c)
    if mod is None and fn in _AUX_MOTOR:
        return True
    if mod in _MODULOS_NO_MOTOR or (mod is None and fn in _NO_MOTOR):
        return False
    return fn not in _NO_MOTOR and not fn.startswith("_")


def _aux_motor(arbol: ast.Module) -> set:
    """Auxiliares de módulo con nombre ``_x`` cuyo cuerpo llama al motor."""
    aux = set()
    _AUX_MOTOR.clear()
    for f in arbol.body:
        if isinstance(f, ast.FunctionDef) and f.name.startswith("_") and any(
                isinstance(c, ast.Call) and _es_motor(c) for c in ast.walk(f)):
            aux.add(f.name)
    return aux


def _raiz_nombre(n):
    while isinstance(n, (ast.Attribute, ast.Subscript)):
        n = n.value
    return n.id if isinstance(n, ast.Name) else None


def senales(ruta: Path) -> list:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    aux = _aux_motor(arbol)
    _AUX_MOTOR.update(aux)
    out = []
    for f in arbol.body:
        # no se excluye por nombre: «parcial» en un nombre suele ser el tipo de examen
        # (examen parcial), no el veredicto; las derivadas declaradas llevan veredicto a mano
        if not isinstance(f, ast.FunctionDef) or not f.name.startswith("test_"):
            continue
        locales = {d.name for d in ast.walk(f) if isinstance(d, ast.FunctionDef) and d is not f}
        if not any(isinstance(c, ast.Call) and _es_motor(c) and _nombre_llamada(c)[1] not in locales
                   for c in ast.walk(f)):
            out.append((f.name, f.lineno, "sin motor"))
        padres = {}
        for p in ast.walk(f):
            for c in ast.iter_child_nodes(p):
                padres[id(c)] = p
        # nombres ligados a salidas del motor
        motor = set()
        for x in ast.walk(f):
            if isinstance(x, ast.Assign) and isinstance(x.value, ast.Call) and _es_motor(x.value):
                for t in x.targets:
                    for n in ast.walk(t):
                        if isinstance(n, ast.Name):
                            motor.add(n.id)
            if isinstance(x, (ast.For, ast.comprehension)) and isinstance(getattr(x, "iter", None), ast.Call) \
                    and _es_motor(x.iter):
                for n in ast.walk(x.target):
                    if isinstance(n, ast.Name):
                        motor.add(n.id)
        # propagate: a name assigned from an expression that uses an engine output
        cambia = True
        while cambia:
            cambia = False
            for x in ast.walk(f):
                if isinstance(x, ast.Assign) and any(isinstance(n, ast.Name) and n.id in motor
                                                     for n in ast.walk(x.value)):
                    for t in x.targets:
                        for n in ast.walk(t):
                            if isinstance(n, ast.Name) and n.id not in motor:
                                motor.add(n.id)
                                cambia = True

        def excluido(n) -> bool:
            p = padres.get(id(n))
            while p is not None and p is not f:
                if isinstance(p, ast.Lambda):
                    return True
                if isinstance(p, ast.Call):
                    _, fn = _nombre_llamada(p)
                    if fn in ("approx", "Fraction", "F"):
                        return True
                if isinstance(p, ast.FunctionDef) and (p.name.startswith("oficial") or p.name.startswith("enunciado")):
                    return True
                p = padres.get(id(p))
            return False

        def en_indice(n) -> bool:
            p, hijo = padres.get(id(n)), n
            while p is not None and p is not f:
                if isinstance(p, ast.Subscript) and hijo is p.slice:
                    return True
                p, hijo = padres.get(id(p)), p
            return False

        def en_comprension(n) -> bool:
            p = padres.get(id(n))
            while p is not None and p is not f:
                if isinstance(p, (ast.ListComp, ast.GeneratorExp, ast.SetComp, ast.DictComp)):
                    return True
                p = padres.get(id(p))
            return False

        for x in ast.walk(f):
            if isinstance(x, ast.While) or (isinstance(x, ast.For) and isinstance(x.iter, ast.Call)
                                            and getattr(x.iter.func, "id", "") == "range"):
                out.append((f.name, x.lineno, "búsqueda"))
            if not isinstance(x, ast.BinOp) or excluido(x):
                continue
            if isinstance(x.op, (ast.Mult, ast.Div)) and (_potencia_de_10(x.left) or _potencia_de_10(x.right)):
                continue
            if isinstance(x.left, ast.Constant) and isinstance(x.left.value, str):
                continue
            if en_indice(x):      # index arithmetic (x[k - 1]) selects, does not compute
                continue
            toca = {_raiz_nombre(n) for n in ast.walk(x) if isinstance(n, (ast.Name, ast.Attribute, ast.Subscript))}
            if toca & motor and not _es_comparacion_abs(x, padres):
                out.append((f.name, x.lineno, "cuenta sobre la salida"))
            elif en_comprension(x):
                out.append((f.name, x.lineno, "señal por fórmula"))
            elif not (toca & motor):
                # aritmética sólo entre literales negativos no cuenta
                if isinstance(x.op, ast.Sub) and isinstance(x.left, ast.Constant) and x.left.value == 0:
                    continue
                out.append((f.name, x.lineno, "dato calculado"))
    vistos, unicos = set(), []
    for s in out:
        if s not in vistos:
            vistos.add(s)
            unicos.append(s)
    return unicos


GRAVES = ("sin motor", "cuenta sobre la salida", "dato calculado", "búsqueda")


def informe() -> str:
    filas, detalle, extra = [], [], []
    tot_pruebas = tot_senal = tot_rev = 0
    veredictos: dict = {}
    sin_rev_sin_senal = 0
    for ruta in ficheros():
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        pruebas = [f.name for f in arbol.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test_")]
        s = senales(ruta)
        con = sorted({n for n, _, k in s if k in GRAVES})
        rev = [n for n in con if n in REVISADOS]
        tot_pruebas += len(pruebas)
        tot_senal += len(con)
        tot_rev += len(rev)
        for n in pruebas:
            if n in REVISADOS:
                veredictos[REVISADOS[n][0]] = veredictos.get(REVISADOS[n][0], 0) + 1
            elif n not in con:
                sin_rev_sin_senal += 1
        filas.append(f"| `{ruta.name}` | {len(pruebas)} | {len(con)} | {len(rev)} | "
                     f"{sum(1 for _, _, k in s if k == 'señal por fórmula')} |")
        for n in con:
            kinds = sorted({k for m, _, k in s if m == n and k in GRAVES})
            lineas = sorted({ln for m, ln, k in s if m == n and k in GRAVES})
            v = REVISADOS.get(n)
            detalle.append(f"| `{ruta.name}` | `{n}` | {', '.join(kinds)} | {', '.join(map(str, lineas))} | "
                           f"{v[0] + ': ' + v[1] if v else 'sin revisar'} |")
        for n in pruebas:
            if n in REVISADOS and n not in con:
                v = REVISADOS[n]
                extra.append(f"| `{ruta.name}` | `{n}` | {v[0]}: {v[1]} |")
    resumen = ", ".join(f"{k}: {veredictos.get(k, 0)}" for k in ("cumple", "parcial", "derivado", "sin motor", "discrepancia"))
    cab = ["# SignalsLab: auditoría estática de la regla 11 («el motor resuelve, la prueba comprueba»)", "",
           "Generado por `python tools/signals_regla11_audit.py --write`. Heurística sintáctica: ver el "
           "docstring de la herramienta para qué señala y sus límites. Una señal es una pista para revisar "
           "a mano, no una condena; la ausencia de señales no prueba el cumplimiento.", "",
           f"Totales: {tot_pruebas} pruebas en los ficheros de examen; {tot_senal} con señales graves; "
           f"{tot_rev} de ellas revisadas a mano.", "",
           f"Veredictos a mano (señaladas + vistas al leer): {resumen}. Solo «cumple» cuenta como "
           "resuelto por el motor; «parcial», «derivado», «sin motor» y «discrepancia» no cuentan (regla 11).", "",
           f"Pruebas sin señales y sin revisión a mano: {sin_rev_sin_senal} (no auditadas a mano: "
           "su cumplimiento NO está verificado).", "",
           "| Fichero | Pruebas | Con señales graves | Revisadas | Señales por fórmula (informativas) |",
           "|---|---|---|---|---|"]
    return "\n".join(cab + filas + ["", "## Pruebas con señales graves", "",
                                     "| Fichero | Prueba | Tipo | Líneas | Revisión |", "|---|---|---|---|---|"]
                     + detalle + ["", "## Revisadas a mano sin señales del heurístico", "",
                                  "| Fichero | Prueba | Revisión |", "|---|---|---|"] + extra
                     + ["", "## Qué no está demostrado", "",
                        "- Un veredicto «cumple» valida solo ese ejercicio con ese enunciado y esa respuesta "
                        "oficial (reglas 1-2); no prueba la corrección general del motor.",
                        "- Los veredictos son revisión a mano de una persona/agente: criterio, no prueba formal. "
                        "Casos límite (p. ej. elevar |H|² o expresar F=f/fm) se han tratado como parciales.",
                        "- El heurístico es sintáctico: no ve cuentas dentro de auxiliares de módulo ni distingue "
                        "transcripción de deducción; por eso toda prueba lleva veredicto a mano.",
                        "- «parcial», «derivado» y «sin motor» siguen sin resolver por el motor: son huecos "
                        "abiertos, no éxitos.",
                        "- Las erratas oficiales asertadas con el valor correcto (ES-41, ES-81, ES-92, ES-114, "
                        "ES-157...) dependen del análisis de la errata hecho en la prueba; están documentadas, "
                        "no confirmadas por los autores de la solución.",
                        "- Resultados locales: la CI no se ha ejecutado (bloqueo de facturación de GitHub)."]) + "\n"


def main(argv) -> int:
    txt = informe()
    if "--write" in argv:
        SALIDA.write_text(txt, encoding="utf-8")
        print(f"escrito {SALIDA.relative_to(RAIZ)}")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
