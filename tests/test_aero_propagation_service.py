# SPDX-License-Identifier: MIT
"""AE-13: lluvia, gases y ruido de cielo para el balance de enlace, como los pide la pantalla."""

from __future__ import annotations

import math
from dataclasses import replace
from decimal import Decimal as D

import pytest

from academic_core.application import aero_link
from academic_core.application import aero_propagation as AP
from academic_core.domain.circuits.satcom.sky_noise import mean_radiating_temperature_k, sky_noise_temperature_k
from academic_core.ui import qml_link

LONDON = AP.Site(D("51.5"), D("-0.14"), D("0.031382983999999"), D("26.48052"), D("31.076991235657"), "horizontal", D("99.9"))


# Ejemplos de validación de la UIT-R (CG-3M3J-13-ValEx-Rev8.3.0.xlsx, hoja de P.618, filas 23, 26, 29, 35 y 38), aquí sin
# dar la altura de lluvia: la pone el motor con la latitud y la longitud.
@pytest.mark.parametrize("f, availability, official", [
    ("14.25", "99", "0.495317069022985"), ("14.25", "99.9", "2.18584742205216"), ("14.25", "99.99", "6.79807226654774"),
    ("29", "99", "2.20778604313018"), ("29", "99.9", "8.57005837401297")])
def test_official_rain_examples(f, availability, official):
    got = AP.path_loss(replace(LONDON, availability_percent=D(availability)), D(f))
    assert float(got.rain_db) == pytest.approx(float(official), rel=1e-9)


def test_more_availability_costs_more_and_circular_is_in_between():
    losses = [AP.path_loss(replace(LONDON, availability_percent=D(a)), D(20)).rain_db for a in ("95", "99", "99.9", "99.99", "99.999")]
    assert losses == sorted(losses) and len(set(losses)) == 5
    h, v, c = (AP.path_loss(replace(LONDON, polarization=p), D(20)).rain_db for p in ("horizontal", "vertical", "circular"))
    assert v < c < h


def test_above_the_rain_there_is_none():
    got = AP.path_loss(replace(LONDON, height_km=D(3)), D(20))
    assert got.rain_db == 0 and "nula" in got.note and got.total_db == pytest.approx(got.gas_db, rel=D("1e-20")) and got.gas_db > 0


@pytest.mark.parametrize("change, said", [
    ({"availability_percent": D("90")}, "95 %"), ({"availability_percent": D(100)}, "99,999 %"), ({"elevation_deg": D(2)}, "5°"),
    ({"latitude_deg": D(95)}, "latitud"), ({"r001_mm_h": D(-1)}, "negativa"), ({"polarization": "oblicua"}, "oblicua")])
def test_bad_data_is_explained(change, said):
    with pytest.raises(ValueError, match=said):
        AP.path_loss(replace(LONDON, **change), D(20))


def test_sky_noise_formula_and_limits():
    # P.618-14 §3, ec. (69) escrita aparte en coma flotante
    for a in (0, 0.5, 3, 20):
        t = 10 ** (-a / 10)
        assert float(sky_noise_temperature_k(D(str(a)))) == pytest.approx(275 * (1 - t) + 2.7 * t, rel=1e-12)
    assert sky_noise_temperature_k(D(0)) == D("2.7")
    assert math.isclose(sky_noise_temperature_k(D(200)), 275, rel_tol=1e-9)
    assert mean_radiating_temperature_k(D(288)) == D("270.62")
    for bad in ((D(-1), D(275)), (D(1), D(0))):
        with pytest.raises(ValueError):
            sky_noise_temperature_k(*bad)


def _form(**change):
    return {**qml_link.with_defaults(qml_link.EXAMPLES["Satélite de 12/14 GHz"]), **change}


def test_the_link_shows_it_and_the_losses_go_into_the_budget():
    out = qml_link.solve(_form())
    legs = out["air"]["legs"]
    assert [x["title"].split(",")[0] for x in legs] == ["Descendente", "Ascendente"]
    assert any(r[0] == "Ruido de cielo" for r in legs[0]["rows"]) and not any(r[0] == "Ruido de cielo" for r in legs[1]["rows"])
    fill = out["air"]["fill"]
    assert set(fill) == {"down_la", "down_lr", "up_la", "up_lr"}
    again = qml_link.solve(_form(**fill))
    assert again["cards"] != out["cards"]
    said = next(v for k, v in again["rows"] if k == "Otras pérdidas del trayecto")
    want = sum(float(fill[k].replace(",", ".")) for k in ("down_la", "down_lr"))
    assert float(said.removesuffix(" dB").replace(",", ".")) == pytest.approx(want, abs=0.006)


def test_a_bad_site_does_not_spoil_the_budget():
    good, bad = qml_link.solve(_form()), qml_link.solve(_form(air_avail="50"))
    assert "95 %" in bad["air"]["error"] and bad["cards"] == good["cards"]
    assert "Latitud" in qml_link.solve(_form(air_lat="norte"))["air"]["error"]
    assert qml_link.solve(_form(**{k: "" for k in aero_link._AIR}))["air"] == {}
