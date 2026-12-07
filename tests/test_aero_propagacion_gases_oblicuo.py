"""AE-A03 gases en trayecto oblicuo: P.676-13 Anexo 2 §1.1 y §2.1 (método 1).

Regla 11: se transcriben de la hoja «P.676-13 A_Gas_A2_INST» la presión total
Ps, Ts, f, θ y ρws (columna «Input parameters»; la hoja la obtiene de la
humedad relativa medida con P.453, conversión que el motor no hace) y las
respuestas oficiales. El motor calcula es, ps, γo, γw, ho (ec. 31 con el
fichero «Part 1» interpolado), hw (ec. 37), Ao, Aw y Agas.

Fuente: «Validation examples for Study Group 3», v8.3.0 (2024-02-12);
fichero «Part 1» de P.676-13 (SHA-256 en el módulo ``p676_part1``).
Tolerancia 1E-12 relativo (medido ≤ 1,5E-15).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.gases import (
    oxygen_height_coefficients,
    slant_gas_attenuation_instantaneous,
    water_equivalent_height_km,
)
from academic_core.domain.circuits.satcom.p676_part1 import P676_PART1

REL_TOL = D("1E-12")

# (fila, Ps hPa, Ts K, f GHz, ρws g/m³, θ °, es, ps, γo, ho, Ao, γw, hw, Aw, Agas) oficiales
P676_A2_INST = (
    (24, 1007.4, 295.15, 38.5, 13.998103358274586, 45, 19.06571391875747, 988.3342860812425, 0.039735812420200724, 5.232430334645932, 0.29403602936797063, 0.1448289317614471, 1.8473385619700282, 0.37837010993289155, 0.6724061393008622),
    (25, 1007.9, 294.45, 38.5, 14.04229126442994, 45, 19.080538360920148, 988.8194616390798, 0.040056675487361124, 5.212046855823466, 0.2952556460826279, 0.14662744118350524, 1.8473385619700282, 0.38306877199897893, 0.6783244180816068),
    (26, 1008.8, 294.65, 38.5, 14.205904949340969, 45, 19.315966282064217, 989.4840337179357, 0.040039686214381566, 5.21697981582782, 0.29540974626489985, 0.14850470786820527, 1.8473385619700282, 0.38797318987477514, 0.683382936139675),
    (27, 1009.1, 297.15, 38.5, 14.295215863202152, 45, 19.602322998387262, 989.4976770016127, 0.039060112468465316, 5.288129457634122, 0.2921127853085889, 0.14545747399716633, 1.8473385619700282, 0.38001219616479354, 0.6721249814733825),
    (28, 1009, 300.85, 38.5, 13.172371197621427, 45, 18.28753057131706, 990.712469428683, 0.03768392691601001, 5.395367121237269, 0.2875359502854342, 0.12616763181359583, 1.8473385619700282, 0.32961688067901995, 0.6171528309644542),
    (29, 1008.7, 303.25, 38.5, 12.932952957874935, 45, 18.098375562877592, 990.6016244371225, 0.03678549734024228, 5.4644587443125925, 0.28427507408070485, 0.12012715848502513, 1.8473385619700282, 0.31383595535159586, 0.5981110294323007),
    (30, 1008.3, 304.05, 38.5, 13.503193794315951, 45, 18.946220919066754, 989.3537790809332, 0.03644023455967437, 5.486859031802223, 0.2827612963621011, 0.12544757688750227, 1.8473385619700282, 0.3277357146838686, 0.6104970110459698),
    (31, 1008.7, 302.65, 38.5, 14.83285126546697, 45, 20.71602416009958, 987.9839758399005, 0.03691644398521134, 5.444905972367113, 0.2842662122350713, 0.14302693375155526, 1.8473385619700282, 0.3736623338220749, 0.6579285460571462),
    (32, 1009.6, 301.35, 38.5, 14.53449059438436, 45, 20.21213078273063, 989.3878692172694, 0.03747802503913249, 5.407550526836365, 0.2866106215316874, 0.1416244601407468, 1.8473385619700282, 0.3699983276884549, 0.6566089492201423),
    (33, 1010.8, 297.65, 39.5, 15.942511766465097, 45, 21.89796320852947, 988.9020367914704, 0.043250473174045165, 5.300372259514684, 0.3241994198357354, 0.17103241114407058, 1.8462800035408293, 0.4465714783880208, 0.7707708982237562),
)


def _d(x):
    return D(repr(x))


def _run(ps, ts, f, rho, th):
    return slant_gas_attenuation_instantaneous(frequency_ghz=f, total_pressure_hpa=ps,
                                               temperature_k=ts, vapour_density_g_m3=rho, elevation_deg=th)


def test_counts():
    assert len(P676_A2_INST) == 10
    assert len(P676_PART1) == 700


@pytest.mark.parametrize("row", P676_A2_INST, ids=lambda r: f"fila{r[0]}")
def test_validation_examples(row):
    _, ps, ts, f, rho, th, es, pdry, go, ho, ao, gw, hw, aw, ag = row
    r = _run(_d(ps), _d(ts), _d(f), _d(rho), _d(th))
    for got, ref in ((r.vapour_pressure_hpa, es), (r.dry_pressure_hpa, pdry),
                     (r.surface.gamma_oxygen_db_km, go), (r.oxygen_height_km, ho), (r.oxygen_db, ao),
                     (r.surface.gamma_water_db_km, gw), (r.water_height_km, hw), (r.water_db, aw),
                     (r.total_db, ag)):
        assert abs(got - _d(ref)) / abs(_d(ref)) <= REL_TOL


def test_part1_nodes_are_returned_exactly():
    for row in (P676_PART1[0], P676_PART1[236], P676_PART1[-1]):
        assert oxygen_height_coefficients(D(row[0])) == tuple(D(x) for x in row[1:])


def test_interpolation_midpoint():
    a = [D(x) for x in P676_PART1[10][1:]]
    b = [D(x) for x in P676_PART1[11][1:]]
    mid = (D(P676_PART1[10][0]) + D(P676_PART1[11][0])) / 2
    got = oxygen_height_coefficients(mid)
    assert all(abs(g - (x + y) / 2) < D("1E-40") for g, x, y in zip(got, a, b))


def test_hw_peaks_at_water_lines():
    assert water_equivalent_height_km(D("22.23508")) > water_equivalent_height_km(D(10))
    assert water_equivalent_height_km(D("183.310087")) > water_equivalent_height_km(D(150))


def test_zenith_equals_slant_at_90():
    r = _run(D(1013), D(288), D(20), D("7.5"), D(90))
    assert r.oxygen_db == r.oxygen_zenith_db and r.water_db == r.water_zenith_db


@pytest.mark.parametrize("kw,status", [
    (dict(f=D("0.9")), ControlStatus.UNSUPPORTED),
    (dict(f=D(351)), ControlStatus.UNSUPPORTED),
    (dict(th=D(4)), ControlStatus.UNSUPPORTED),
    (dict(ps=D(5)), ControlStatus.INVALID),
    (dict(rho=D(-1)), ControlStatus.INVALID),
])
def test_rejections(kw, status):
    a = dict(ps=D(1013), ts=D(288), f=D(20), rho=D("7.5"), th=D(30))
    a.update(kw)
    with pytest.raises(ControlError) as e:
        _run(a["ps"], a["ts"], a["f"], a["rho"], a["th"])
    assert e.value.status == status
