"""AE-A04/A05/A06: problemas oficiales de enlace, ruido y acceso múltiple (regla 11).

Fuente: NPTEL, curso «Satellite Communication», noc17-ec14 (código 117105131),
tareas de las semanas 3 a 8 (2017), con la «Accepted Answer» oficial que
muestra la propia página. PDFs del archivo de NPTEL:
``archive.nptel.ac.in/content/storage2/courses/downloads_new/117105131/
noc17-ec14_Week_0N_Assignment_01.pdf`` (SHA-256 de los descargados en
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_NPTEL.md``). Los enunciados están como
imágenes en el PDF; se transcribieron leyéndolas. «Pregunta k» es el orden de
aparición en el PDF.

Las respuestas oficiales son de opción múltiple y redondeadas. Criterio de
aprobado (fijado antes de ejecutar): entre las opciones visibles, la más
cercana al valor del motor es la aceptada, y la desviación relativa respecto a
la aceptada es ≤ 5 %. Para respuestas enteras (número de portadoras) se exige
igualdad. Se registra la desviación medida en el catálogo.

El test transcribe datos y respuesta y compara; el cálculo lo hace
``satcom.link_problems`` (y, por debajo, λ, k, Friis y G = 4πA/λ² de ``satcom``).
Excluidas (con motivo en el catálogo): semana 4 pregunta 8 (opciones/respuesta
ilegibles en la extracción), semana 6 preguntas 1, 7 y 8 (modelo no
justificable / opciones incompletas / enunciado cortado), semana 5 pregunta 3
(el enunciado no da θ) y 10 (la respuesta es la propia fórmula de la máscara:
comparar el motor con ella sería circular), semana 7 preguntas 8 y 10 (la
respuesta aceptada no se reproduce con ningún modelo que el motor pueda justificar). Las preguntas
conceptuales sin número no entran.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.satcom import link_problems as LP


def _check(value: D, options: tuple, accepted, rel_tol: float = 0.05):
    v = float(value)
    nearest = min(options, key=lambda o: abs(v - o))
    assert nearest == accepted, (v, nearest, accepted)
    assert abs(v - accepted) / abs(accepted) <= rel_tol, (v, accepted)


# ---------------- Semana 3 ----------------

def test_s3_p1_pire_en_contorno():
    v = LP.eirp_at_contour_dbw(tx_power_dbw=10, peak_gain_dbi=34, feeder_loss_db=1, contour_db=-3)
    _check(v, (55, 50, 45, 40), 40)


def test_s3_p2_ganancia_dth_de_contorno_2_a_9_db():
    # opciones: aumentar ×7, reducir ×7, aumentar ×5, reducir ×5; aceptada: aumentar ×5
    v = LP.gain_factor_for_contour_change(contour_from_db=-2, contour_to_db=-9)
    _check(v, (7, 1 / 7, 5, 1 / 5), 5, rel_tol=0.05)


def test_s3_p3_pire_desde_apertura_efectiva():
    v = LP.eirp_from_effective_aperture_dbw(effective_area_m2=10, frequency_ghz=4, input_power_w=10)
    _check(v, (43.5, 53.5), 53.5)   # A/B 43,5 dBW/dBm; C/D 53,5 dBm/dBW; aceptada D 53,5 dBW


def test_s3_p4_densidad_de_ruido_del_receptor():
    v = LP.receiver_noise_psd_dbw_hz(noise_figure_db=4, reference_temperature_k=290)
    _check(v, (-228.6, -202.2, -100), -202.2)   # B (−170 dBm/Hz) en otra unidad


def test_s3_p5_temperatura_con_antena_y_alimentador():
    v = LP.system_noise_temperature_k(antenna_temperature_k=50, feeder_loss_db=D("2.5"),
                                      receiver_temperature_k=30, reference_temperature_k=290)
    _check(v, (28.1, 126.9, 185, 155), 185)


def test_s3_p6_margen_de_subida():
    v = LP.uplink_cn_margin_db(eirp_dbw=80, distance_km=35780, frequency_ghz=6, atmospheric_loss_db=2,
                               receive_aperture_m2=D("0.5"), system_temperature_k=290, bandwidth_mhz=20,
                               threshold_cn_db=25)
    _check(v, (18.9, 16.8, 14.2), 18.9)


def test_s3_p7_figura_de_ruido_lnb_mas_receptor():
    r = LP.cascade_noise_factor(first_gain_db=12, first_noise_figure_db=4, second_temperature_k=900)
    _check(r.linear, (4.71, 5.1, 3.2, 2.71), 2.71)   # la aceptada (2,71) es el factor lineal


def test_s3_p8_factor_y_potencia_de_ruido_de_salida():
    r = LP.y_factor_output_noise_dbm(gain_db=20, bandwidth_ghz=1, hot_k=290, hot_output_dbm=-62, cold_k=77,
                                     cold_output_dbm=D("-64.7"), source_k=450)
    _check(r.output_noise_dbm, (-100 + 30, -60 + 30, -100, -60), -60)   # A/B en dBW pasados a dBm


def test_s3_p9_diametro_de_la_antena_del_satelite():
    v = LP.transmit_antenna_diameter_m(frequency_ghz=11, received_power_dbw=-126, tx_power_w=100,
                                       rx_gain_dbi=D("1.7"), path_loss_db=205, efficiency=D("0.6"))
    _check(v, (2.8, 8.2, 4.2, 2.6), 8.2)


# ---------------- Semana 4 ----------------

def test_s4_p2_ganancia_para_saturar_con_sfd():
    v = LP.earth_station_gain_for_saturation_dbi(rf_power_w=500, sfd_dbw_m2=-86, distance_km=40000)
    _check(v, (40, 50, 60, 70), 50)


def test_s4_p3_lluvia_estratiforme_uniforme():
    v = LP.rain_attenuation_uniform_db(specific_attenuation_db_km=D("1.4"), rain_height_km=3, elevation_deg=35,
                                       station_height_km=0)
    _check(v, (10.5, 7.3, 5.4, 4.1), 7.3)


def test_s4_p4_g_t_por_comparacion_de_baliza():
    v = LP.g_over_t_by_comparison(reference_gt_dbk=30, reference_cn0_dbhz=90, cn0_dbhz=70)
    _check(v, (10, 12, 13), 10)   # opción B no legible en la extracción


def test_s4_p5_c_i_total():
    v = LP.combine_ratios_db(40, 35)
    _check(v, (30, 34, 44), 34)   # opción C no legible


def test_s4_p6_snr_gps_con_interferencia():
    v = LP.snr_with_interferers_db(noise_dbw=-141, signal_dbw_each=-160, satellites_visible=10)
    _check(v, (-19, 19, -15), -19)   # opción D no legible


def test_s4_p7_c_n0_total_con_backoff():
    r = LP.transponder_total_cn0_dbhz(sfd_dbw_m2=D("-67.5"), saturated_eirp_dbw=D("26.6"), input_backoff_db=12,
                                      output_backoff_per_input_db=D("0.5"), satellite_gt_dbk=D("-11.6"),
                                      uplink_ghz=6, downlink_ghz=4, range_km=40800,
                                      earth_station_gt_dbk=D("40.7"))
    _check(r.total_cn0_dbhz, (92.5, 90.4, 96.2), 92.5)   # opción A no legible


# ---------------- Semana 5 ----------------
# (P1, ganancia por diversidad P.618, está en test_aero_propagacion_diversidad.py)

def test_s5_p4_portadoras_vsat_en_transpondedor_linealizado():
    n = LP.power_shared_carriers(transponder_power_dbw=42, fixed_carrier_dbw=36, fixed_carriers=2, carrier_dbw=26)
    assert n == 19   # aceptada D 19 (opciones 20, 17, 21, 19)


def test_s5_p7_atenuacion_conjunta_con_diversidad():
    v = LP.joint_site_attenuation_db(single_site_attenuation_db=D("10.31"), diversity_gain_db=D("5.84"))
    _check(v, (3.56, 4.47, 5.78, 9.40), 4.47)


def test_s5_p9_potencia_del_amplificador_por_acoplador():
    v = LP.coupler_main_line_power_dbw(coupled_power_w=1, coupling_db=20)
    _check(v, (19, 20, 21, 22), 20)


# ---------------- Semana 6 ----------------

def test_s6_p2_ganancia_de_procesado_cdma_requerida():
    v = LP.cdma_required_processing_gain_db(ebn0_db=6, interference_to_carrier_ratio=100)
    _check(v, (20, 22, 24, 26), 26)


def test_s6_p3_ganancia_de_procesado_ds_cdma():
    v = LP.processing_gain_db(chip_rate=D("20E6"), bit_rate=D("20E3"))
    _check(v, (30, 40, 20, 10), 30)


def test_s6_p4_portadoras_por_transpondedor():
    r = LP.fdma_carriers_supported(transponder_bandwidth_mhz=36, eirp_dbw=50, gt_dbk=-10, free_space_loss_db=192,
                                   misc_loss_db=D("6.6"), carrier_bandwidth_khz=10, cn0_required_dbhz=45)
    assert r.carriers == 316   # aceptada C 316 (opciones visibles 3600, 316, 317)


def test_s6_p5_eficiencia_de_trama_tdma():
    v = LP.tdma_frame_efficiency(bit_rate_mbps=120, frame_ms=2, overhead_bits=11088)
    _check(v * 100, (80, 85, 90, 95), 95)


# ---------------- Semana 7 ----------------

def test_s7_p2_frecuencia_sin_intermodulacion_hasta_orden_5():
    # opciones 3728, 3698, 3738, 3708 MHz; aceptada A 3728 (la única que no es producto)
    prods = LP.intermodulation_products_mhz(f1_mhz=3718, f2_mhz=3728, max_order=5)
    options = (3728, 3698, 3738, 3708)
    free = [o for o in options if o not in prods]
    assert free == [3728], (prods, free)


def test_s7_p3_ancho_de_busqueda_doppler_y_deriva():
    v = LP.doppler_search_bandwidth_hz(frequency_ghz=14, velocity_uncertainty_m_s=3, tx_drift_per_day=D("1E-9"),
                                       rx_drift_per_day=D("1E-13"), days=30)
    _check(v, (1120, 560, 420, 140), 1120)


def test_s7_p4_ip3_de_la_cascada_lna_mezclador():
    r = LP.cascade_third_order_intercept(first_gain_db=20, first_oip3_dbm=22, second_gain_db=-6, second_iip3_dbm=13)
    got = (float(r.output_coherent_dbm), float(r.output_noncoherent_dbm))
    options = {"A": (4.4, 4.9), "B": (6.4, 6.9), "C": (2.4, 9.2), "D": (4.2, 9.6)}
    nearest = min(options, key=lambda k: sum(abs(g - o) for g, o in zip(got, options[k])))
    assert nearest == "B", got
    for g, o in zip(got, options["B"]):
        assert abs(g - o) / o <= 0.05, got


def test_s7_p5_instante_de_transmision_de_rafaga_tdma():
    v = LP.tdma_burst_transmit_offset_ms(assigned_offset_ms=D("1.5"), frame_ms=4, one_hop_delay_ms=125)
    _check(v, (1.5, 2.5, 3.5, 4.5), 3.5)


def test_s7_p9_backoff_para_operacion_libre_de_espurios():
    r = LP.spurious_free_output_backoff_db(noise_figure_db=4, p1db_output_dbm=15, oip3_dbm=25, gain_db=40,
                                           antenna_temperature_k=150, bandwidth_mhz=1, snr_db=0)
    _check(r.backoff_db, (11, 22, 33, 44), 22)


# ---------------- Semana 8 ----------------

def test_s8_p1_tiempo_hasta_caudal_tras_rto():
    v = LP.tcp_time_to_throughput_after_timeout_s(cwnd_at_timeout_kb=64, target_throughput_kb_s=128,
                                                  rtt_s=D("0.5"), segment_kb=D("0.5"))
    _check(v, (32, 35, 3, 5), 35)


def test_s8_p2_duracion_del_arranque_lento():
    v = LP.tcp_slow_start_duration_s(ssthresh_kb=64, segment_kb=D("0.5"), rtt_s=D("0.5"))
    _check(v, (0.0025, 3.5, 2, 0.003), 3.5)   # 2,5 ms / 3,5 s / 2 s / 3 ms, en segundos


def test_s8_p6_caudal_limitado_por_ventana():
    v = LP.tcp_window_limited_throughput_bps(window_kb=64, one_hop_delay_ms=300)
    _check(v, (8.066e6, 0.8533e6, 8.066e3, 0.8533e3), 0.8533e6)


def test_s8_p8_rtt_de_arranque_lento_hasta_ssthresh():
    assert LP.tcp_slow_start_rtts(ssthresh_kb=128, segment_kb=D("0.5")) == 8   # aceptada D 8 (32, 16, 4, 8)


def test_s8_p9_sesgo_de_reloj_gps_con_posicion_conocida():
    sats = ((0, D("13280.5"), D("23002.5")), (0, D("-13280.5"), D("23002.5")),
            (D("13280.5"), 0, D("23002.5")), (D("-13280.5"), 0, D("23002.5")))
    v = LP.gnss_receiver_clock_offset_s(receiver_km=(0, 0, 6378), satellites_km=sats,
                                        measured_delays_s=(D("0.17097528"),) * 4,
                                        speed_of_light_km_s=D("2.99792458E5"))
    _check(v, (0.1, 0.92356, 0.01e-3, 0.92356e-3), 0.1)


# ---------------- Dominio y propiedades (no oficiales) ----------------

@pytest.mark.parametrize("call", [
    lambda: LP.eirp_at_contour_dbw(tx_power_dbw=10, peak_gain_dbi=34, feeder_loss_db=1, contour_db=3),
    lambda: LP.receiver_noise_psd_dbw_hz(noise_figure_db=0),
    lambda: LP.transmit_antenna_diameter_m(frequency_ghz=11, received_power_dbw=-126, tx_power_w=100,
                                           rx_gain_dbi=0, path_loss_db=205, efficiency=D("1.2")),
    lambda: LP.y_factor_output_noise_dbm(gain_db=20, bandwidth_ghz=1, hot_k=77, hot_output_dbm=-62, cold_k=290,
                                         cold_output_dbm=-64, source_k=290),
    lambda: LP.snr_with_interferers_db(noise_dbw=-141, signal_dbw_each=-160, satellites_visible=0),
    lambda: LP.tdma_frame_efficiency(bit_rate_mbps=1, frame_ms=1, overhead_bits=2000),
    lambda: LP.rain_attenuation_uniform_db(specific_attenuation_db_km=1, rain_height_km=3, elevation_deg=0),
    lambda: LP.combine_ratios_db(),
    lambda: LP.processing_gain_db(chip_rate=1.0, bit_rate=1),
    lambda: LP.power_shared_carriers(transponder_power_dbw=30, fixed_carrier_dbw=30, fixed_carriers=2, carrier_dbw=20),
    lambda: LP.power_shared_carriers(transponder_power_dbw=42, fixed_carrier_dbw=36, fixed_carriers=-1, carrier_dbw=26),
    lambda: LP.power_shared_carriers(transponder_power_dbw=42, fixed_carrier_dbw=36, fixed_carriers=True, carrier_dbw=26),
    lambda: LP.coupler_main_line_power_dbw(coupled_power_w=0, coupling_db=20),
    lambda: LP.coupler_main_line_power_dbw(coupled_power_w=1, coupling_db=-1),
    lambda: LP.joint_site_attenuation_db(single_site_attenuation_db=3, diversity_gain_db=4),
    lambda: LP.earth_station_sidelobe_envelope_dbi(off_axis_deg=D("0.9"), d_over_lambda=75),
    lambda: LP.earth_station_sidelobe_envelope_dbi(off_axis_deg=21, d_over_lambda=75),
    lambda: LP.earth_station_sidelobe_envelope_dbi(off_axis_deg=5, d_over_lambda=49),
    lambda: LP.intermodulation_products_mhz(f1_mhz=1, f2_mhz=2, max_order=4),
    lambda: LP.intermodulation_products_mhz(f1_mhz=1, f2_mhz=1, max_order=3),
    lambda: LP.tdma_burst_transmit_offset_ms(assigned_offset_ms=4, frame_ms=4, one_hop_delay_ms=125),
    lambda: LP.doppler_search_bandwidth_hz(frequency_ghz=14, velocity_uncertainty_m_s=-1, tx_drift_per_day=0,
                                           rx_drift_per_day=0, days=1),
    lambda: LP.spurious_free_output_backoff_db(noise_figure_db=4, p1db_output_dbm=15, oip3_dbm=-100, gain_db=40,
                                               antenna_temperature_k=150, bandwidth_mhz=1),
    lambda: LP.tcp_slow_start_rtts(ssthresh_kb=64, segment_kb=0),
    lambda: LP.tcp_slow_start_rtts(ssthresh_kb=64, segment_kb=1, initial_segments=0),
    lambda: LP.tcp_window_limited_throughput_bps(window_kb=64, one_hop_delay_ms=0),
    lambda: LP.gnss_receiver_clock_offset_s(receiver_km=(0, 0, 0), satellites_km=((1, 2, 3),), measured_delays_s=()),
    lambda: LP.gnss_receiver_clock_offset_s(receiver_km=(0, 0), satellites_km=((1, 2, 3),), measured_delays_s=(1,)),
])
def test_dominio(call):
    from academic_core.domain.circuits.control.errors import ControlError
    with pytest.raises(ControlError):
        call()


def test_propiedades():
    # tramos iguales: total 3,0103 dB por debajo
    assert abs(LP.combine_ratios_db(20, 20) - (20 - D(2).log10() * 10)) < D("1E-25")
    # sin pérdida de alimentador: Tsys = Ta + Te
    assert LP.system_noise_temperature_k(antenna_temperature_k=50, feeder_loss_db=0, receiver_temperature_k=30) == 80
    # lluvia por debajo de la estación: 0
    assert LP.rain_attenuation_uniform_db(specific_attenuation_db_km=1, rain_height_km=1, elevation_deg=30,
                                          station_height_km=2) == 0
    # un solo satélite visible: SNR = S/N
    assert abs(LP.snr_with_interferers_db(noise_dbw=-141, signal_dbw_each=-160, satellites_visible=1) + 19) < D("1E-25")


def test_factor_y_sustitucion():
    # Identidad del método: salida(T1) − salida(T2) = N1 − N2 (el cociente Y). La respuesta
    # oficial (−60 dBm entre −60/−100) es demasiado gruesa para detectar un Te mal calculado.
    # (El valor absoluto no se reproduce exacto: con k exacta, k(T1+Te)BG da −61,97 dBm, no
    # −62: los datos del enunciado están redondeados.)
    kw = dict(gain_db=20, bandwidth_ghz=1, hot_k=290, hot_output_dbm=-62, cold_k=77, cold_output_dbm=D("-64.7"))
    hot = LP.y_factor_output_noise_dbm(source_k=290, **kw).output_noise_dbm
    cold = LP.y_factor_output_noise_dbm(source_k=77, **kw).output_noise_dbm
    assert abs((hot - cold) - D("2.7")) < D("1E-25")


def test_propiedades_semana5():
    # sin portadoras fijas: ⌊P_T/P_c⌋ (42 − 26 = 16 dB → 39,8 → 39)
    assert LP.power_shared_carriers(transponder_power_dbw=42, fixed_carrier_dbw=36, fixed_carriers=0,
                                    carrier_dbw=26) == 39
    # acoplador: 10 W acoplados y 0 dB → 10 dBW
    assert abs(LP.coupler_main_line_power_dbw(coupled_power_w=10, coupling_db=0) - 10) < D("1E-25")
    # envolvente (D/λ = 150, tramo desde 1°): 29 dBi a 1°, −3,5 dBi a 20° (29 − 25·log 20 = −3,526), decreciente
    env = [LP.earth_station_sidelobe_envelope_dbi(off_axis_deg=t, d_over_lambda=150) for t in (1, 2, 5, 10, 20)]
    assert env[0] == 29 and env == sorted(env, reverse=True)
    assert abs(env[-1] - (29 - 25 * D(20).log10())) < D("1E-25")


def test_envolvente_s580_limite_inferior_100_lambda_sobre_d():
    """S.580-6 recomienda 1: el tramo empieza en el mayor de 1° y 100λ/D (no siempre en 1°)."""
    from academic_core.domain.circuits.control.errors import ControlError
    f = LP.earth_station_sidelobe_envelope_dbi
    # D/λ = 75 → 100λ/D = 1,333…°: 1,2° queda fuera; 1,34° dentro
    with pytest.raises(ControlError):
        f(off_axis_deg=D("1.2"), d_over_lambda=75)
    assert abs(f(off_axis_deg=D("1.34"), d_over_lambda=75) - (29 - 25 * D("1.34").log10())) < D("1E-25")
    # D/λ = 50 → 2°: frontera incluida, justo por debajo fuera
    assert abs(f(off_axis_deg=2, d_over_lambda=50) - (29 - 25 * D(2).log10())) < D("1E-25")
    with pytest.raises(ControlError):
        f(off_axis_deg=D("1.999"), d_over_lambda=50)
    # D/λ = 100 → 1°: coinciden los dos límites
    assert f(off_axis_deg=1, d_over_lambda=100) == 29
    with pytest.raises(ControlError):
        f(off_axis_deg=D("0.999"), d_over_lambda=100)
    # D/λ = 200 → 100λ/D = 0,5°, pero el límite es 1°: 0,8° fuera
    with pytest.raises(ControlError):
        f(off_axis_deg=D("0.8"), d_over_lambda=200)


def test_propiedades_semana7():
    # IP3: con G1/IIP3₂ despreciable, la cascada tiende al IIP3 de la primera etapa
    r = LP.cascade_third_order_intercept(first_gain_db=0, first_oip3_dbm=10, second_gain_db=0, second_iip3_dbm=200)
    assert abs(r.input_coherent_dbm - 10) < D("1E-17") and abs(r.input_noncoherent_dbm - 10) < D("1E-17")
    # no coherente ≥ coherente siempre (suma de potencias ≤ suma de tensiones)
    r = LP.cascade_third_order_intercept(first_gain_db=15, first_oip3_dbm=20, second_gain_db=-7, second_iip3_dbm=10)
    assert r.input_noncoherent_dbm > r.input_coherent_dbm
    # dos contribuciones iguales (1/IIP3₁ = G₁/IIP3₂): coherente −3,01 dB (se suman los
    # inversos) y no coherente −1,505 dB (se suman sus cuadrados) respecto a una sola etapa
    r = LP.cascade_third_order_intercept(first_gain_db=10, first_oip3_dbm=20, second_gain_db=0, second_iip3_dbm=20)
    assert abs(r.input_coherent_dbm - (10 - 10 * D(2).log10())) < D("1E-20")
    assert abs(r.input_noncoherent_dbm - (10 - 5 * D(2).log10())) < D("1E-20")
    # TDMA: sin retardo, transmite en el instante asignado; periodicidad en τ de T/2
    assert LP.tdma_burst_transmit_offset_ms(assigned_offset_ms=1, frame_ms=4, one_hop_delay_ms=0) == 1
    assert LP.tdma_burst_transmit_offset_ms(assigned_offset_ms=1, frame_ms=4, one_hop_delay_ms=2) == 1
    # IMD orden 3: solo 2f1−f2 y 2f2−f1
    assert LP.intermodulation_products_mhz(f1_mhz=100, f2_mhz=110, max_order=3) == (D(90), D(120))
    # Doppler: sin derivas, 2·f·Δv/c
    v = LP.doppler_search_bandwidth_hz(frequency_ghz=10, velocity_uncertainty_m_s=1, tx_drift_per_day=0,
                                       rx_drift_per_day=0, days=5)
    assert abs(v - D(2) * D("1E10") / D(299792458)) < D("1E-24")
    # SFDR: +3 dB en OIP3 ⇒ +2 dB de SFDR
    kw = dict(noise_figure_db=4, p1db_output_dbm=15, gain_db=40, antenna_temperature_k=150, bandwidth_mhz=1)
    a = LP.spurious_free_output_backoff_db(oip3_dbm=25, **kw).sfdr_db
    b = LP.spurious_free_output_backoff_db(oip3_dbm=28, **kw).sfdr_db
    assert abs((b - a) - 2) < D("1E-20")


def test_ruido_de_salida_sfdr_segunda_transcripcion():
    # El caso oficial S7-P9 (22 dB, criterio 5 %) no distingue Te = T0(F − 1) de Te = T0·F
    # (21,4 frente a 22,0 dB). Segunda transcripción en float de N_out = k(Ta + T0(F − 1))·B·G.
    import math
    r = LP.spurious_free_output_backoff_db(noise_figure_db=4, p1db_output_dbm=15, oip3_dbm=25, gain_db=40,
                                           antenna_temperature_k=150, bandwidth_mhz=1)
    n = 10 * math.log10(1.380649e-23 * (150 + 290 * (10 ** 0.4 - 1)) * 1e6) + 30 + 40
    assert abs(float(r.output_noise_dbm) - n) < 1e-9
    assert abs(float(r.sfdr_db) - 2 / 3 * (25 - n)) < 1e-9


def test_propiedades_semana8():
    # arranque lento: ventana ya alcanzada ⇒ 0 rondas; justo por encima de una potencia de 2 ⇒ una más
    assert LP.tcp_slow_start_rtts(ssthresh_kb=1, segment_kb=1) == 0
    assert LP.tcp_slow_start_rtts(ssthresh_kb=D("4.001"), segment_kb=1) == 3
    # objetivo dentro del arranque lento: solo rondas exponenciales (W = 4 segmentos ⇒ 2 RTT)
    v = LP.tcp_time_to_throughput_after_timeout_s(cwnd_at_timeout_kb=64, target_throughput_kb_s=4, rtt_s=1,
                                                  segment_kb=1)
    assert v == 2
    # caudal ∝ 1/RTT (S8-P5 cualitativa): doble retardo ⇒ mitad de caudal
    a = LP.tcp_window_limited_throughput_bps(window_kb=64, one_hop_delay_ms=300)
    b = LP.tcp_window_limited_throughput_bps(window_kb=64, one_hop_delay_ms=600)
    assert abs(a - 2 * b) < D("1E-20")
    # GPS: retardos = distancia/c exactos ⇒ sesgo 0
    c = D("299792.458")
    sats = ((20000, 0, 0), (0, 20000, 0), (0, 0, 20000))
    taus = tuple(D(20000) / c for _ in sats)
    assert abs(LP.gnss_receiver_clock_offset_s(receiver_km=(0, 0, 0), satellites_km=sats,
                                               measured_delays_s=taus)) < D("1E-24")


def test_convencion_kb_1000_bytes():
    # S8-P6 al 5 % no distingue KB = 1000 de KB = 1024 (0,8533 frente a 0,8738 Mbps); la
    # convención declarada (1000 B, la que hace salir S8-P8) se fija aquí.
    assert LP.tcp_window_limited_throughput_bps(window_kb=1, one_hop_delay_ms=500) == 8000
