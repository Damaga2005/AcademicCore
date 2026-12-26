# SPDX-License-Identifier: MIT
"""AE-13: la atmósfera de un sitio con los mapas de la UIT, y su descarga. Sin red: los mapas reales solo si ya están."""

from __future__ import annotations

import hashlib
import io
import zipfile
from dataclasses import replace
from decimal import Decimal as D

import pytest

from academic_core.application import aero_link
from academic_core.application import aero_maps as AM
from academic_core.application.aero_propagation import Site
from academic_core.domain.circuits.satcom.itu_grid import ItuGrid
from academic_core.infrastructure import itu_maps as M
from academic_core.ui import qml_link

SITE = Site(D("51.5"), D("-0.14"), D("0.031"), D(0), D("31.1"), "horizontal", D("99.9"))


# --- Ejemplos oficiales (CG-3M3J-13-ValEx-Rev8.3.0.xlsx, «P.618-14 Att_Tot»), con la altura y la elevación de la hoja ---
OFFICIAL = [
    # fila, lat, lon, hs, f, θ, disponibilidad, AG, AC, AR, AS, AT
    (26, "51.5", "-0.14", "0.031382983999999", "13.75", "31.076991235657", "99",
     0.1908474861947127, 0.122773379063252, 0.453809621089594, 0.256729340639239, 0.8220034973443454),
    (30, "41.9", "12.49", "0.0461229880100015", "13.75", "40.2320359963616", "99.9",
     0.1588137529177778, 0.0459702421135333, 2.48712539162935, 0.354558574011027, 2.716602890452769),
    (34, "33.94", "18.43", "0", "13.75", "46.3596926118634", "99.99",
     0.13525531809006291, 0.016794292857218, 5.51433927686656, 0.547432598628005, 5.693413377750287),
    (35, "51.5", "-0.14", "0.031382983999999", "20", "31.076991235657", "99",
     0.874405611533586, 0.25356729187459, 1.06420425429397, 0.316526337653611, 2.2296586396873272),
]


@pytest.mark.parametrize("case", OFFICIAL, ids=lambda c: f"fila{c[0]}")
def test_official_examples(case):
    """1E-7 relativa, la misma tolerancia que ``test_aero_propagacion_total_desde_lat_lon.py`` y por lo mismo."""
    if not AM.ready():
        pytest.skip("NO VERIFICADO: los mapas de la UIT no están en este equipo")
    _, lat, lon, hs, f, theta, availability, *want = case
    got = AM.path_loss(Site(D(lat), D(lon), D(hs), D(0), D(theta), "horizontal", D(availability)), D(f), D(1), D("0.65"))
    said = (got.gas_db, got.cloud_db, got.rain_db, got.scintillation_db, got.total_db)
    assert [float(x) for x in said] == pytest.approx(want, rel=1e-7)


# --- Mapas inventados, el mismo valor en toda la Tierra --------------------------------------------------------------
def _flat(value: str, rows: int, columns: int) -> str:
    return "\n".join([" ".join([value] * columns)] * rows)


@pytest.fixture
def flat(monkeypatch, tmp_path):
    values = {"P_5": "1010", "P_mean": "1005", "PSCH": "8", "T_5": "295", "T_mean": "285", "TSCH": "-6", "RHO_5": "14",
              "RHO_mean": "9", "VSCH": "2", "V_5": "30", "Z_ground": "0", "L_5": "0.6", "NWET_Annual_50": "50"}
    monkeypatch.setenv("ACADEMIC_CORE_ITU_MAPS", str(tmp_path))
    state = {"ready": True, "read": 0}

    def text(dataset, member, *, download):
        assert not download                              # calcular nunca descarga
        state["read"] += 1
        name = member.rsplit("/", 1)[-1].removesuffix(".TXT")
        if dataset == "p837-7":
            return _flat("60", 722, 1442)
        if dataset == "p1510-1":
            return _flat("285", 241, 481)
        return _flat(values[name], *((241, 481) if dataset == "p453-14" else (721, 1441)))
    monkeypatch.setattr(M, "has", lambda needs: state["ready"])
    monkeypatch.setattr(M, "read_member_text", text)
    AM._grids.cache_clear()
    yield state
    AM._grids.cache_clear()


def test_the_pieces_add_up_as_the_method_says(flat):
    x = AM.path_loss(SITE, D(20), D(1), D("0.6"))
    assert min(x.gas_db, x.cloud_db, x.rain_db, x.scintillation_db) > 0
    want = float(x.gas_db) + ((float(x.rain_db) + float(x.cloud_db)) ** 2 + float(x.scintillation_db) ** 2) ** 0.5
    assert float(x.total_db) == pytest.approx(want, rel=1e-12) and x.weather_db == x.total_db - x.gas_db
    # nubes de P.840: proporcionales al agua líquida y a 1/sen θ (se compara a otra elevación)
    import math
    steep = AM.path_loss(replace(SITE, elevation_deg=D(90)), D(20), D(1), D("0.6"))
    assert float(x.cloud_db / steep.cloud_db) == pytest.approx(1 / math.sin(math.radians(31.1)), rel=1e-9)
    # una antena más grande promedia el centelleo; lo demás no cambia
    big = AM.path_loss(SITE, D(20), D(5), D("0.6"))
    assert big.scintillation_db < x.scintillation_db and big.rain_db == x.rain_db
    losses = [AM.path_loss(replace(SITE, availability_percent=D(a)), D(20), D(1), D("0.6")).total_db for a in ("95", "99", "99.9", "99.99", "99.999")]
    assert losses == sorted(losses) and len(set(losses)) == 5
    read = flat["read"]
    AM.path_loss(SITE, D(12), D(1), D("0.6"))
    assert flat["read"] == read                          # la misma latitud no vuelve a leer los mapas


@pytest.mark.parametrize("latitude, longitude", [("-90", "0"), ("90", "180"), ("0", "-180"), ("-33.4", "179.99")])
def test_the_edges_of_the_earth(flat, latitude, longitude):
    assert AM.path_loss(replace(SITE, latitude_deg=D(latitude), longitude_deg=D(longitude)), D(20), D(1), D("0.6")).total_db > 0


@pytest.mark.parametrize("change, f, said", [
    ({"availability_percent": D(94)}, 20, "95 %"), ({"availability_percent": D(100)}, 20, "99,999 %"), ({"latitude_deg": D(91)}, 20, "latitud"),
    ({"longitude_deg": D(200)}, 20, "longitud"), ({"elevation_deg": D(4)}, 20, "elevación"), ({}, 3, "4 y 55 GHz"), ({}, 60, "4 y 55 GHz")])
def test_bad_data_is_explained(flat, change, f, said):
    with pytest.raises(ValueError, match=said):
        AM.path_loss(replace(SITE, **change), D(f), D(1), D("0.6"))


def _form(**change):
    return {**qml_link.with_defaults(qml_link.EXAMPLES["Satélite de 12/14 GHz"]), "air_src": 1, **change}


def test_the_link_with_the_maps(flat):
    out = aero_link.solve(_form())
    air = out["air"]
    assert air["mapped"] and [r[0] for r in air["legs"][1]["rows"]] == ["Gases", "Nubes", "Lluvia", "Centelleo", "Total"]
    # la antena de tierra dada por ganancia o por plato es la misma antena
    gain = next(v for k, v in out["rows"] if k == "Ganancia rx").split(" dBi")[0]
    same = aero_link.solve(_form(down_grx_dish=0, down_grx=gain))["air"]["legs"][0]["rows"]
    pairs = zip(same, air["legs"][0]["rows"])
    assert all(float(a[1].split()[0]) == pytest.approx(float(b[1].split()[0]), abs=0.002) for a, b in pairs)
    # lo escrito para el otro modo no hace falta
    assert "legs" in aero_link.solve(_form(air_r001="", air_p="", air_t="", air_rho=""))["air"]
    assert "Elevación" in aero_link.solve(_form(air_elev="alta"))["air"]["error"]
    again = aero_link.solve(_form(**air["fill"]))
    assert again["cards"] != out["cards"]


def test_without_maps_the_budget_still_works(flat):
    flat["ready"] = False
    out = aero_link.solve(_form())
    assert "descargarlos" in out["air"]["error"] and out["cards"]


def test_a_damaged_map_is_asked_for_again(flat, monkeypatch):
    def gone(*_a, **_k):
        raise M.ItuMapsUnavailable("no está")
    monkeypatch.setattr(M, "read_member_text", gone)
    assert "dañado" in aero_link.solve(_form())["air"]["error"]


def test_only_the_rows_near_are_kept():
    grid = ItuGrid(text=_flat("7", 181, 361), lat_first=-90, lat_step=1, lon_first=-180, lon_step=1, rows=181, columns=361)
    assert grid.keep_near(D("40.5")).interpolate(D("40.5"), D(3)) == 7
    with pytest.raises(ValueError):
        grid.interpolate(D(-10), D(3))


# --- La descarga, contra un servidor de mentira ----------------------------------------------------------------------
def _zip(files: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()


@pytest.fixture
def server(monkeypatch, tmp_path):
    """Dos conjuntos; de cada uno se quiere un fichero de los dos que trae."""
    monkeypatch.setenv("ACADEMIC_CORE_ITU_MAPS", str(tmp_path))
    data, needs = {}, {}
    for name in ("uno", "dos"):
        body = _zip({"A.TXT": name.encode() * 50_000, "B.TXT": b"sobra"})
        data[f"https://example.invalid/{name}"] = body
        needs[name] = ("A.TXT",)
        monkeypatch.setitem(M.DATASETS, name, M.Dataset(name, f"https://example.invalid/{name}", hashlib.sha256(body).hexdigest(), {
            "A.TXT": hashlib.sha256(name.encode() * 50_000).hexdigest(), "B.TXT": hashlib.sha256(b"sobra").hexdigest()}))
    asked = []

    class Answer(io.BytesIO):
        headers: dict = {}

    def urlopen(url, timeout):
        asked.append(url.rsplit("/", 1)[-1])
        answer = Answer(data[url][:cut.get(url, None)])
        answer.headers = {"Content-Length": str(len(data[url]))}
        return answer
    cut: dict = {}
    monkeypatch.setattr(M.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(AM, "NEEDS", needs)
    monkeypatch.setattr(AM, "SIZES_MB", {"uno": 3, "dos": 4})
    return {"root": tmp_path, "asked": asked, "cut": cut, "data": data}


def test_the_download_keeps_only_what_is_used(server):
    seen = []
    assert AM.pending_mb() == 7 and AM.fetch(seen.append) and AM.ready() and AM.pending_mb() == 0
    assert sorted(p.relative_to(server["root"]).as_posix() for p in server["root"].rglob("*") if p.is_file()) == ["dos/A.TXT", "uno/A.TXT"]
    assert seen == sorted(seen) and seen[-1] == sum(map(len, server["data"].values()))
    AM.fetch()
    assert server["asked"] == ["uno", "dos"]                         # lo que ya está no se vuelve a bajar


def test_stopping_or_a_cut_leaves_nothing_half_done_and_goes_on_later(server):
    assert AM.fetch(stopped=lambda: "dos" in server["asked"]) is False
    assert AM.pending_mb() == 4 and not list(server["root"].rglob("*.part")) and not list(server["root"].rglob("source.zip"))
    (server["root"] / "dos" / "viejo.part").write_bytes(b"x")        # de un cierre brusco
    server["cut"]["https://example.invalid/dos"] = 100
    with pytest.raises(AM.MapsMissing, match="conexión"):
        AM.fetch()
    assert not list(server["root"].rglob("*.part"))
    server["cut"].clear()
    assert AM.fetch() and server["asked"] == ["uno", "dos", "dos", "dos"]


def test_another_file_than_the_checked_one_is_not_used(server):
    server["data"]["https://example.invalid/uno"] = _zip({"A.TXT": b"otra cosa"})
    with pytest.raises(AM.MapsMissing, match="ha cambiado"):
        AM.fetch()
    assert not AM.ready()


def test_everything_asked_for_is_in_the_catalogue():
    assert all(member in M.DATASETS[name].members for name, members in AM.NEEDS.items() for member in members)
    assert set(AM.SIZES_MB) == set(AM.NEEDS)
