"""AE-A07 diagramas de enlace: correspondencia diagrama ↔ modelo ↔ ejercicio oficial.

Dos ejercicios oficiales NPTEL (noc17-ec14; ver
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_NPTEL.md``) se montan como diagramas
de bloques tal como los describe el enunciado y se evalúan con
``satcom.link_diagram``; se exige la opción aceptada (mismo criterio que
``test_aero_enlace_nptel.py``: opción más cercana y ≤ 5 %). Además:
el SVG tiene una caja por bloque, en orden, con el ``id`` del modelo y el nivel
que da la evaluación; el orden de bloques se valida (fallo cerrado); y el
diagrama coincide con la función de enunciado de ``link_problems`` (comprobación
cruzada entre dos caminos del motor, no independiente).
"""

from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.circuits.satcom.link_diagram import Block, evaluate, to_svg

UPLINK_S3_P6 = (
    Block("es", "source_eirp", "Estación terrena", {"eirp_dbw": 80}),
    Block("fs", "free_space", "Espacio libre", {"distance_km": 35780, "frequency_ghz": 6}),
    Block("atm", "medium", "Atmósfera", {"loss_db": 2}),
    Block("sat_ant", "rx_antenna_aperture", "Antena satélite", {"area_m2": D("0.5"), "frequency_ghz": 6}),
    Block("sat_rx", "receiver", "Receptor satélite",
          {"system_temperature_k": 290, "bandwidth_mhz": 20, "threshold_cn_db": 25}),
)

DOWNLINK_S3_P1 = (
    Block("twta", "source_power", "TWTA", {"power_dbw": 10}),
    Block("feed", "feeder", "Alimentador", {"loss_db": 1}),
    Block("ant", "tx_antenna", "Antena", {"gain_dbi": 34}),
    Block("edge", "contour", "Borde −3 dB", {"relative_db": -3}),
)


def _check(value, options, accepted):
    v = float(value)
    assert min(options, key=lambda o: abs(v - o)) == accepted
    assert abs(v - accepted) / abs(accepted) <= 0.05


def test_nptel_s3_p6_como_diagrama():
    r = evaluate(UPLINK_S3_P6)
    _check(r.margin_db, (18.9, 16.8, 14.2), 18.9)


def test_nptel_s3_p1_como_diagrama():
    r = evaluate(DOWNLINK_S3_P1)
    _check(r.eirp_dbw, (55, 50, 45, 40), 40)
    assert r.cn_db is None


def test_diagrama_igual_a_funcion_de_enunciado():
    r = evaluate(UPLINK_S3_P6)
    lp = LP.uplink_cn_margin_db(eirp_dbw=80, distance_km=35780, frequency_ghz=6, atmospheric_loss_db=2,
                                receive_aperture_m2=D("0.5"), system_temperature_k=290, bandwidth_mhz=20,
                                threshold_cn_db=25)
    assert abs(r.margin_db - lp) < D("1E-25")


def test_niveles_encadenados():
    r = evaluate(UPLINK_S3_P6)
    for prev, cur in zip(r.stages, r.stages[1:]):
        assert abs(cur.level_dbw - (prev.level_dbw + cur.delta_db)) < D("1E-24")   # suma del test a 28 cifras
    assert r.eirp_dbw == 80 and r.stages[1].delta_db < -199
    assert abs(r.cn_db - (r.carrier_dbw - r.noise_dbw)) < D("1E-24")


def test_svg_corresponde_al_modelo():
    r = evaluate(UPLINK_S3_P6)
    svg = to_svg(UPLINK_S3_P6, r)
    ids = re.findall(r'data-block-id="([^"]+)"', svg)
    assert ids == [b.id for b in UPLINK_S3_P6]
    for s in r.stages:
        chunk = svg.split(f'data-block-id="{s.block_id}"')[1].split("</g>")[0]
        assert format(s.level_dbw.quantize(D("0.01")), "f") + " dBW" in chunk
    assert svg.count("<rect") == len(UPLINK_S3_P6) and svg.count("<line") == len(UPLINK_S3_P6) - 1
    assert "C/N = " in svg


def test_svg_escapa_etiquetas():
    blocks = (Block("a", "source_power", "<b>&", {"power_w": 1}), Block("b", "feeder", "x", {"loss_db": 0}))
    assert "&lt;b&gt;&amp;" in to_svg(blocks)


@pytest.mark.parametrize("blocks", [
    (Block("a", "feeder", "x", {"loss_db": 1}), Block("b", "free_space", "x", {"distance_km": 1, "frequency_ghz": 1})),
    (Block("a", "source_eirp", "x", {"eirp_dbw": 1}), Block("b", "tx_antenna", "x", {"gain_dbi": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "rx_antenna", "x", {"gain_dbi": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "receiver", "x",
                                                            {"system_temperature_k": 290, "bandwidth_mhz": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("a", "feeder", "x", {"loss_db": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "free_space", "x", {"distance_km": 1, "frequency_ghz": 1}),
     Block("c", "receiver", "x", {"system_temperature_k": 290, "bandwidth_mhz": 1}),
     Block("d", "feeder", "x", {"loss_db": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "free_space", "x", {"distance_km": 1, "frequency_ghz": 1}),
     Block("c", "rx_antenna", "x", {"gain_dbi": 1}), Block("d", "free_space", "x", {"distance_km": 1, "frequency_ghz": 1})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "contour", "x", {"relative_db": 2})),
    (Block("a", "source_power", "x", {"power_w": 1}), Block("b", "feeder", "x", {"loss_db": -1})),
])
def test_orden_y_parametros_fallan_cerrado(blocks):
    with pytest.raises(ControlError):
        evaluate(blocks)


def test_tipo_desconocido():
    with pytest.raises(ControlError):
        Block("a", "amplificador_magico", "x")


# ---------------- Cadena receptora: LNA/LNB, alimentador y Friis (ae-link-diagram/2) ----------------

def _pick(value, options, accepted):
    v = float(value)
    assert min(options, key=lambda o: abs(v - o)) == accepted, (v, accepted)
    assert abs(v - accepted) / abs(accepted) <= 0.05, (v, accepted)


def test_s3_p5_temperatura_de_sistema_como_diagrama_de_ruido():
    # NPTEL S3-P5: antena 50 K, alimentador 2,5 dB, receptor 30 K → T_sys en la entrada del receptor
    blocks = (
        Block("ant", "antenna_noise", "Antena", {"temperature_k": 50}),
        Block("feed", "feeder", "Alimentador", {"loss_db": D("2.5")}),
        Block("rx", "receiver", "Receptor", {"receiver_temperature_k": 30}),
    )
    r = evaluate(blocks)
    _pick(r.system_temperature_k, (28.1, 126.9, 185, 155), 185)
    svg = to_svg(blocks, r)
    assert [m for m in re.findall(r'data-block-id="([^"]+)"', svg)] == ["ant", "feed", "rx"]
    assert "T_sys = 185" in svg


def test_s3_p7_factor_de_ruido_lnb_mas_receptor_como_diagrama():
    # NPTEL S3-P7: LNB G = 12 dB, NF = 4 dB; receptor T_e = 900 K → factor de ruido de la cadena
    blocks = (
        Block("ant", "antenna_noise", "Antena", {"temperature_k": 0}),
        Block("lnb", "amplifier", "LNB", {"gain_db": 12, "noise_figure_db": 4}),
        Block("rx", "receiver", "Receptor", {"receiver_temperature_k": 900}),
    )
    r = evaluate(blocks)
    _pick(r.chain_noise_factor, (4.71, 5.1, 3.2, 2.71), 2.71)


def test_cadena_coincide_con_link_problems():
    """Comprobación cruzada entre dos caminos del motor (no independiente)."""
    r5 = evaluate((Block("a", "antenna_noise", "A", {"temperature_k": 50}),
                   Block("f", "feeder", "F", {"loss_db": D("2.5")}),
                   Block("r", "receiver", "R", {"receiver_temperature_k": 30})))
    ref5 = LP.system_noise_temperature_k(antenna_temperature_k=50, feeder_loss_db=D("2.5"), receiver_temperature_k=30)
    assert abs(r5.system_temperature_k - ref5) < D("1E-30")
    r7 = evaluate((Block("a", "antenna_noise", "A", {"temperature_k": 0}),
                   Block("l", "amplifier", "L", {"gain_db": 12, "noise_figure_db": 4}),
                   Block("r", "receiver", "R", {"receiver_temperature_k": 900})))
    ref7 = LP.cascade_noise_factor(first_gain_db=12, first_noise_figure_db=4, second_temperature_k=900)
    assert abs(r7.chain_noise_factor - ref7.linear) < D("1E-30")


def test_cadena_segunda_transcripcion_float():
    # Friis de tres etapas a mano en float: alimentador 1 dB, LNA 20 dB / 50 K, receptor NF 10 dB, Ta = 30 K
    L = 10 ** 0.1
    te = (L - 1) * 290 + 50 * L + (290 * (10 - 1)) * L / 100
    r = evaluate((Block("a", "antenna_noise", "A", {"temperature_k": 30}),
                  Block("f", "feeder", "F", {"loss_db": 1}),
                  Block("l", "amplifier", "L", {"gain_db": 20, "noise_temperature_k": 50}),
                  Block("r", "receiver", "R", {"receiver_noise_figure_db": 10})))
    assert abs(float(r.chain_noise_temperature_k) - te) < 1e-9
    assert abs(float(r.system_temperature_antenna_k) - (30 + te)) < 1e-9
    assert abs(float(r.system_temperature_k) - (30 + te) * 100 / L) < 1e-7
    assert abs(float(r.chain_noise_factor) - (1 + te / 290)) < 1e-12   # F de la cadena excluye T_a


def test_cn_invariante_al_punto_de_referencia():
    # Un amplificador ideal (T_e = 0) cambia C y T_sys(entrada Rx) por igual: C/N no cambia.
    head = (Block("es", "source_eirp", "ES", {"eirp_dbw": 50}),
            Block("fs", "free_space", "FS", {"distance_km": 38000, "frequency_ghz": 12}),
            Block("ant", "rx_antenna", "Ant", {"gain_dbi": 40, "noise_temperature_k": 60}))
    rx = Block("rx", "receiver", "Rx", {"receiver_temperature_k": 100, "bandwidth_mhz": 36})
    a = evaluate(head + (rx,))
    b = evaluate(head + (Block("amp", "amplifier", "Amp", {"gain_db": 30, "noise_temperature_k": 0}), rx))
    assert abs(a.cn_db - b.cn_db) > D("1E-3")  # el receptor pesa menos tras 30 dB: C/N mejora
    c = evaluate(head + (Block("amp", "amplifier", "Amp", {"gain_db": 0, "noise_temperature_k": 0}), rx))
    assert abs(a.cn_db - c.cn_db) < D("1E-30")
    # T_sys del modo anterior = cadena equivalente
    d = evaluate(head[:2] + (Block("ant", "rx_antenna", "Ant", {"gain_dbi": 40}),
                             Block("rx", "receiver", "Rx", {"system_temperature_k": 160, "bandwidth_mhz": 36})))
    assert abs(a.cn_db - d.cn_db) < D("1E-30")


@pytest.mark.parametrize("blocks", [
    # amplificador antes de la antena receptora
    (Block("es", "source_eirp", "ES", {"eirp_dbw": 50}), Block("amp", "amplifier", "A", {"gain_db": 10,
                                                                                         "noise_temperature_k": 50}),
     Block("fs", "free_space", "FS", {"distance_km": 1000, "frequency_ghz": 1})),
    # diagrama de ruido sin receptor
    (Block("a", "antenna_noise", "A", {"temperature_k": 50}), Block("f", "feeder", "F", {"loss_db": 1})),
    # diagrama de ruido con un bloque de transmisión
    (Block("a", "antenna_noise", "A", {"temperature_k": 50}), Block("t", "tx_antenna", "T", {"gain_dbi": 1}),
     Block("r", "receiver", "R", {"receiver_temperature_k": 30})),
    # receptor con T del receptor y T_sys a la vez
    (Block("a", "antenna_noise", "A", {"temperature_k": 50}),
     Block("r", "receiver", "R", {"receiver_temperature_k": 30, "system_temperature_k": 100})),
    # amplificador sin figura ni temperatura
    (Block("a", "antenna_noise", "A", {"temperature_k": 50}), Block("l", "amplifier", "L", {"gain_db": 10}),
     Block("r", "receiver", "R", {"receiver_temperature_k": 30})),
    # cadena sin temperatura de antena
    (Block("es", "source_eirp", "ES", {"eirp_dbw": 50}),
     Block("fs", "free_space", "FS", {"distance_km": 1000, "frequency_ghz": 1}),
     Block("ant", "rx_antenna", "Ant", {"gain_dbi": 10}),
     Block("r", "receiver", "R", {"receiver_temperature_k": 30, "bandwidth_mhz": 1})),
])
def test_cadena_fallo_cerrado(blocks):
    with pytest.raises(ControlError):
        evaluate(blocks)


# ---------------- Transpondedor transparente (ae-link-diagram/3) ----------------

from academic_core.domain.circuits.satcom.link_diagram import bent_pipe_svg, evaluate_bent_pipe  # noqa: E402

S4_P7_UP = (Block("up", "source_flux", "Subida 6 GHz", {"frequency_ghz": 6}),
            Block("sat_rx", "receiver", "Satélite G/T", {"gt_dbk": D("-11.6")}))
S4_P7_TP = Block("tp", "transponder", "Transpondedor",
                 {"sfd_dbw_m2": D("-67.5"), "saturated_eirp_dbw": D("26.6"), "input_backoff_db": 12,
                  "output_backoff_per_input_db": D("0.5")})
S4_P7_DOWN = (Block("fs_d", "free_space", "Bajada 4 GHz", {"distance_km": 40800, "frequency_ghz": 4}),
              Block("es_rx", "receiver", "Estación G/T", {"gt_dbk": D("40.7")}))


def test_s4_p7_transpondedor_como_diagrama():
    r = evaluate_bent_pipe(S4_P7_UP, S4_P7_TP, S4_P7_DOWN)
    _pick(r.total_cn0_dbhz, (92.5, 90.4, 96.2), 92.5)
    svg = bent_pipe_svg(S4_P7_UP, S4_P7_TP, S4_P7_DOWN, r)
    assert re.findall(r'data-block-id="([^"]+)"', svg) == ["up", "sat_rx", "tp", "fs_d", "es_rx"]
    assert f"total = {r.total_cn0_dbhz.quantize(D('0.01'))}" in svg


def test_transpondedor_coincide_con_link_problems():
    r = evaluate_bent_pipe(S4_P7_UP, S4_P7_TP, S4_P7_DOWN)
    ref = LP.transponder_total_cn0_dbhz(sfd_dbw_m2=D("-67.5"), saturated_eirp_dbw=D("26.6"), input_backoff_db=12,
                                        output_backoff_per_input_db=D("0.5"), satellite_gt_dbk=D("-11.6"),
                                        uplink_ghz=6, downlink_ghz=4, range_km=40800, earth_station_gt_dbk=D("40.7"))
    assert abs(r.uplink.cn0_dbhz - ref.uplink_cn0_dbhz) < D("1E-30")
    assert abs(r.downlink.cn0_dbhz - ref.downlink_cn0_dbhz) < D("1E-30")
    assert abs(r.total_cn0_dbhz - ref.total_cn0_dbhz) < D("1E-30")


def test_transpondedor_ibo_desde_el_flujo_y_segunda_transcripcion():
    # Subida por PIRE + espacio libre: el motor deduce Φ e IBO. Segunda transcripción en float.
    import math
    up = (Block("es", "source_eirp", "ES", {"eirp_dbw": 70}),
          Block("fs_u", "free_space", "FS", {"distance_km": 38000, "frequency_ghz": 14}),
          Block("sat", "receiver", "Sat", {"gt_dbk": 2}))
    tp = Block("tp", "transponder", "TP", {"sfd_dbw_m2": -80, "saturated_eirp_dbw": 50,
                                          "output_backoff_per_input_db": D("0.8")})
    down = (Block("fs_d", "free_space", "FS", {"distance_km": 38000, "frequency_ghz": 12}),
            Block("es_rx", "receiver", "ES", {"gt_dbk": 30}))
    r = evaluate_bent_pipe(up, tp, down)
    flux = 70 - 10 * math.log10(4 * math.pi * 38e6 ** 2)
    assert abs(float(r.uplink.flux_dbw_m2) - flux) < 1e-9
    assert abs(float(r.input_backoff_db) - (-80 - flux)) < 1e-9
    assert abs(float(r.downlink_eirp_dbw) - (50 - 0.8 * (-80 - flux))) < 1e-9
    k = 10 * math.log10(1.380649e-23)
    lam_u, lam_d = 299792458 / 14e9, 299792458 / 12e9
    u = flux + 10 * math.log10(lam_u ** 2 / (4 * math.pi)) + 2 - k
    d = float(r.downlink_eirp_dbw) - 20 * math.log10(4 * math.pi * 38e6 / lam_d) + 30 - k
    assert abs(float(r.uplink.cn0_dbhz) - u) < 1e-9 and abs(float(r.downlink.cn0_dbhz) - d) < 1e-9
    assert abs(float(r.total_cn0_dbhz) - (-10 * math.log10(10 ** (-u / 10) + 10 ** (-d / 10)))) < 1e-9


@pytest.mark.parametrize("args", [
    # sobreexcitado: flujo por encima del SFD
    ((Block("f", "source_flux", "F", {"frequency_ghz": 6, "flux_dbw_m2": -60}), Block("s", "receiver", "S", {"gt_dbk": 0})),
     Block("tp", "transponder", "T", {"sfd_dbw_m2": -70, "saturated_eirp_dbw": 30, "output_backoff_per_input_db": 1}),
     (Block("d", "free_space", "D", {"distance_km": 36000, "frequency_ghz": 4}), Block("e", "receiver", "E", {"gt_dbk": 30}))),
    # IBO dada pero la subida trae flujo
    ((Block("f", "source_flux", "F", {"frequency_ghz": 6, "flux_dbw_m2": -80}), Block("s", "receiver", "S", {"gt_dbk": 0})),
     Block("tp", "transponder", "T", {"sfd_dbw_m2": -70, "saturated_eirp_dbw": 30, "output_backoff_per_input_db": 1,
                                      "input_backoff_db": 3}),
     (Block("d", "free_space", "D", {"distance_km": 36000, "frequency_ghz": 4}), Block("e", "receiver", "E", {"gt_dbk": 30}))),
    # receptor por G/T tras una antena receptora
    ((Block("f", "source_flux", "F", {"frequency_ghz": 6, "flux_dbw_m2": -80}), Block("a", "rx_antenna", "A", {"gain_dbi": 30}),
      Block("s", "receiver", "S", {"gt_dbk": 0})),
     Block("tp", "transponder", "T", {"sfd_dbw_m2": -70, "saturated_eirp_dbw": 30, "output_backoff_per_input_db": 1}),
     (Block("d", "free_space", "D", {"distance_km": 36000, "frequency_ghz": 4}), Block("e", "receiver", "E", {"gt_dbk": 30}))),
])
def test_transpondedor_fallo_cerrado(args):
    with pytest.raises(ControlError):
        evaluate_bent_pipe(*args)


def test_transpondedor_fuera_de_bent_pipe():
    with pytest.raises(ControlError):
        evaluate((Block("es", "source_eirp", "ES", {"eirp_dbw": 50}), S4_P7_TP,
                  Block("fs", "free_space", "FS", {"distance_km": 1000, "frequency_ghz": 1})))
