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
