# SPDX-License-Identifier: MIT
"""«Balance de enlace»: datos del enunciado → motor satcom.

Ascendente, descendente y transpondedor transparente (los dos tramos en serie).
Los campos llegan como ``down_ptx``, ``up_ptx``…
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.application import aero_link_steps as ST
from academic_core.application import aero_maps as AM
from academic_core.application import aero_propagation as AP
from academic_core.application.aero_text import PLAIN, Text
from academic_core.domain.circuits.comms.metrics import from_db10, to_db10
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.satcom import antennas as A
from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.circuits.satcom.losses import LossEntry, total_loss_db
from academic_core.domain.circuits.satcom.noise import friis_temperature
from academic_core.domain.circuits.satcom.sky_noise import sky_noise_temperature_k

SCHEMES = ("bpsk", "qpsk", "bfsk", "ook")
C_M_S = Decimal(299792458)
_DOWN = {"ptx": "100", "gtx": "34", "dtx": "1", "etx": "0.6", "ltx": "1", "f": "12", "d": "38000",
         "la": "0.5", "lr": "3", "lp": "0", "lpt": "0", "grx": "40", "drx": "0.9", "erx": "0.6",
         "lrx": "0.5", "ts": "150", "b": "27", "rb": "30"}
_UP = {"ptx": "50", "gtx": "50", "dtx": "2.4", "etx": "0.65", "ltx": "0.5", "f": "14", "d": "38000",
       "la": "0.6", "lr": "0", "lp": "0", "lpt": "0", "grx": "32", "drx": "1", "erx": "0.6",
       "lrx": "0", "ts": "600", "b": "27", "rb": "30"}
#: Londres, de los ejemplos de validación de la UIT-R (P.618); atmósfera de referencia de P.676
_AIR = {"air_lat": "51.5", "air_lon": "-0.14", "air_hs": "0.031", "air_r001": "26.5", "air_elev": "31.1",
        "air_avail": "99.9", "air_p": "1013.25", "air_t": "15", "air_rho": "7.5"}
POLARIZATIONS = ("horizontal", "vertical", "circular")
EXAMPLES = {"Satélite de 12/14 GHz": {
    **{f"down_{k}": v for k, v in _DOWN.items()}, **{f"up_{k}": v for k, v in _UP.items()},
    "ber": "0.000001", "margin": "3", **_AIR}}
#: lo que el ejemplo elige fuera de los campos de texto
DEFAULTS = {"scheme": 1, "mode": 0, "down_grx_dish": 1, "up_gtx_dish": 1,
            "stages": [["20", "50"], ["-6", "870"], ["30", "1500"]], "nf": 0, "down_clear": 0, "air_src": 0}


def with_defaults(fields: dict) -> dict:
    return {**DEFAULTS, **fields}


def cascade(stages, nf: bool, say: Text = PLAIN) -> tuple[Decimal, list]:
    """Te de la cascada y lo que aporta cada etapa, referidos a la entrada."""
    pairs = []
    for i, (gain, value) in enumerate(stages, 1):
        row = {"g": gain, "v": value}
        pairs.append((say.read(row, "g", f"Etapa {i}: ganancia"), say.read(row, "v", f"Etapa {i}: ruido")))
    if not pairs:
        raise ValueError("La cascada no tiene etapas")

    def te(n: int) -> Decimal:
        if nf:
            return LP.friis_cascade_from_db(stages=tuple(pairs[:n])).equivalent_temperature_k
        return friis_temperature(tuple((from_db10(g), t) for g, t in pairs[:n]))

    totals = [te(n) for n in range(1, len(pairs) + 1)]
    return totals[-1], [b - a for a, b in zip([Decimal(0), *totals], totals)]


def _antenna(say: Text, form, leg: str, end: str, freq_ghz: Decimal) -> tuple[Decimal, str, tuple]:
    """Ganancia en dBi, dada directamente o por el plato; y del plato, el haz a −3 dB y (diámetro, eficiencia)."""
    if not int(form.get(f"{leg}_{end}_dish", 0)):
        return say.read(form, f"{leg}_{end}", f"G{end[1:]}"), "", ()
    side = end[1:]  # «tx» o «rx»
    diameter = say.read(form, f"{leg}_d{side}", f"Diámetro {side}")
    efficiency = say.read(form, f"{leg}_e{side}", f"Eficiencia {side}")
    antenna = A.Antenna(diameter_m=diameter, efficiency=efficiency)
    wave = C_M_S / (freq_ghz * 1_000_000_000)
    beam = A.beamwidth_approx_deg(diameter, wave)
    return antenna.gain_dbi_value(wave), f"haz a −3 dB ≈ {say.fmt(getattr(beam, 'value', beam), 2)}°", (diameter, efficiency)


def rain_noise(gas_db: Decimal, rain_db: Decimal, feeder_db: Decimal) -> Decimal:
    """Lo que la lluvia calienta la antena (P.618 § 3), visto tras los cables del receptor.

    Se compara el cielo con lluvia y sin ella, con la misma temperatura radiante media (275 K)."""
    return (sky_noise_temperature_k(gas_db + rain_db) - sky_noise_temperature_k(gas_db)) / from_db10(feeder_db)


def leg(form: dict, name: str, noise_temperature: Decimal | None, say: Text = PLAIN) -> dict:
    """Un tramo: entradas resueltas y balance del motor."""
    def read(key: str, label: str) -> Decimal:
        return say.read(form, f"{name}_{key}", label)

    watts, f = read("ptx", "Ptx"), read("f", "Frecuencia")
    if watts <= 0 or f <= 0:
        raise ValueError("Ptx y la frecuencia deben ser positivas")
    ptx = to_db10(watts)
    gtx, _, dtx = _antenna(say, form, name, "gtx", f)
    grx, beam, drx = _antenna(say, form, name, "grx", f)
    ltx, lrx = read("ltx", "Ltx"), read("lrx", "Lrx")
    path = tuple(LossEntry.create(kind, read(key, label)) for kind, key, label in (
        ("atmospheric", "la", "Gases"), ("rain", "lr", "Lluvia"),
        ("polarization", "lp", "Polarización"), ("pointing", "lpt", "Apuntamiento")))
    misc = total_loss_db(path + (LossEntry.create("miscellaneous", lrx),))
    ts = noise_temperature if noise_temperature is not None else read("ts", "Tsys")
    extra = Decimal(0)
    if name == "down" and int(form.get("down_clear", 0)):
        extra = rain_noise(read("la", "Gases"), read("lr", "Lluvia"), lrx)
        ts += extra
    b, rb = read("b", "Ancho de banda"), read("rb", "Régimen")
    statement = dict(
        tx_power_dbw=ptx, tx_gain_dbi=gtx, tx_feeder_loss_db=ltx, distance_km=read("d", "Distancia"),
        frequency_ghz=f, misc_loss_db=misc, rx_gain_dbi=grx, system_temperature_k=ts,
        bandwidth_mhz=b, bit_rate_bps=rb * 1_000_000,
        scheme=SCHEMES[int(form.get("scheme", 1))], target_ber=say.read(form, "ber", "BER"))
    res = LP.statement_link_budget(**statement)
    return {"res": res, "watts": watts, "ptx": ptx, "gtx": gtx, "grx": grx, "beam": beam, "ltx": ltx,
            "lrx": lrx, "path": total_loss_db(path), "ts": ts, "b": b, "rb": rb, "dtx": dtx, "drx": drx, "extra": extra, "statement": statement,
            "gt": grx - lrx - to_db10(ts)}


def _levels(x: dict, say: Text) -> list:
    res, level, out = x["res"], Decimal(0), []
    for name, value in (("Ptx", x["ptx"]), ("+ Gtx", x["gtx"]), ("− Ltx", -x["ltx"]),
                        ("− espacio libre", -res.fspl_db), ("− trayecto", -x["path"]),
                        ("+ Grx", x["grx"]), ("− Lrx", -x["lrx"])):
        level += value
        out.append((name, value, level))
    out.append(("ruido en B", None, res.received_power_dbw - res.cn_db))
    floor = min(v for *_, v in out) - 10
    span = max(v for *_, v in out) - floor
    return [{"name": name, "value": f"{say.fmt(v, 1)} dBW", "fraction": float((v - floor) / span),
             "delta": "" if d is None else f"{say.fmt(d, 2)} dB"} for name, d, v in out]


def _aperture(say: Text, form: dict, leg_name: str, freq_ghz: Decimal) -> Decimal:
    """Diámetro eficaz (√η·D) de la antena de tierra; sale igual de su ganancia que de su plato: G = (π·D/λ)²."""
    gain, _, _ = _antenna(say, form, leg_name, "grx" if leg_name == "down" else "gtx", freq_ghz)
    return C_M_S / (freq_ghz * 1_000_000_000) / decimal_pi() * from_db10(gain).sqrt()


def _air_from_maps(form: dict, say: Text) -> dict:
    """Con el clima de los mapas: gases, nubes, lluvia y centelleo."""
    def read(key: str, label: str) -> Decimal:
        return say.read(form, f"air_{key}", label)

    site = AP.Site(latitude_deg=read("lat", "Latitud"), longitude_deg=read("lon", "Longitud"), height_km=read("hs", "Altura de la estación"),
                   r001_mm_h=Decimal(0), elevation_deg=read("elev", "Elevación"), polarization=POLARIZATIONS[int(form.get("air_pol", 0))],
                   availability_percent=read("avail", "Disponibilidad"))
    out = {"legs": [], "fill": {}, "mapped": True}
    for name, title in (("down", "Descendente"), ("up", "Ascendente")):
        f = say.read(form, f"{name}_f", f"Frecuencia ({title.lower()})")
        if f <= 0:
            raise ValueError("La frecuencia debe ser positiva")
        x = AM.path_loss(site, f, _aperture(say, form, name, f), Decimal(1))
        out["fill"] |= {f"{name}_lr": say.fmt(x.weather_db), f"{name}_la": say.fmt(x.gas_db)}
        rows = [["Gases", f"{say.fmt(x.gas_db)} dB"], ["Nubes", f"{say.fmt(x.cloud_db)} dB"], ["Lluvia", f"{say.fmt(x.rain_db)} dB"],
                ["Centelleo", f"{say.fmt(x.scintillation_db)} dB"], ["Total", f"{say.fmt(x.total_db)} dB"]]
        if name == "down":
            rows.append(["Ruido de cielo", f"{say.fmt(x.sky_rain_k, 1)} K con ese tiempo"])
        out["legs"].append({"title": f"{title}, {say.fmt(x.frequency_ghz)} GHz", "rows": rows})
    out["note"] = (f"Pérdidas que solo se superan el {say.fmt(100 - site.availability_percent)} % del año. En este sitio, según los mapas: "
                   f"R0,01 = {say.fmt(x.r001_mm_h, 1)} mm/h y altura de lluvia de {say.fmt(x.rain_height_km, 2)} km. El total no es la suma: "
                   "gases + √((lluvia + nubes)² + centelleo²). En «Lluvia» de cada tramo se pone todo menos los gases.")
    return out


def air(form: dict, say: Text = PLAIN) -> dict:
    """Lluvia y gases a la frecuencia de cada tramo; con un dato malo, el motivo, sin tumbar el balance."""
    if not any(str(form.get(k, "")).strip() for k in _AIR):
        return {}
    try:
        if int(form.get("air_src", 0)):
            return _air_from_maps(form, say)

        def read(key: str, label: str) -> Decimal:
            return say.read(form, f"air_{key}", label)

        site = AP.Site(latitude_deg=read("lat", "Latitud"), longitude_deg=read("lon", "Longitud"),
                       height_km=read("hs", "Altura de la estación"), r001_mm_h=read("r001", "R0,01"),
                       elevation_deg=read("elev", "Elevación"), polarization=POLARIZATIONS[int(form.get("air_pol", 0))],
                       availability_percent=read("avail", "Disponibilidad"), pressure_hpa=read("p", "Presión"),
                       temperature_c=read("t", "Temperatura"), vapour_g_m3=read("rho", "Vapor de agua"))
        out = {"legs": [], "fill": {}, "mapped": False}
        for name, title in (("down", "Descendente"), ("up", "Ascendente")):
            x = AP.path_loss(site, say.read(form, f"{name}_f", f"Frecuencia ({title.lower()})"))
            out["fill"] |= {f"{name}_lr": say.fmt(x.rain_db), f"{name}_la": say.fmt(x.gas_db)}
            rows = [["Lluvia", f"{say.fmt(x.rain_db)} dB"], ["Gases", f"{say.fmt(x.gas_db)} dB"], ["Total", f"{say.fmt(x.total_db)} dB"],
                    ["Lluvia, 0,01 % del año", f"{say.fmt(x.rain_001_db, 2)} dB"],
                    ["Atenuación por km", f"{say.fmt(x.specific_rain_db_km)} dB/km en {say.fmt(x.effective_length_km, 2)} km efectivos"]]
            if name == "down":
                rows.append(["Ruido de cielo", f"{say.fmt(x.sky_clear_k, 1)} K despejado, {say.fmt(x.sky_rain_k, 1)} K con esa lluvia"])
            if x.note:
                rows.append(["Aviso", x.note])
            out["legs"].append({"title": f"{title}, {say.fmt(x.frequency_ghz)} GHz", "rows": rows})
        out["note"] = (f"Pérdidas que solo se superan el {say.fmt(100 - site.availability_percent)} % del año. "
                       f"Altura de lluvia: {say.fmt(x.rain_height_km, 2)} km.")
        return out
    except ValueError as exc:
        return {"error": str(exc)}


def _warm(rows: list, x: dict, say: Text) -> None:
    if x["extra"]:
        rows.append(["Ruido que añade la lluvia", f"{say.fmt(x['extra'], 1)} K → Tsys = {say.fmt(x['ts'], 1)} K"])


def solve(form: dict, say: Text = PLAIN) -> dict:
    mode = int(form.get("mode", 0))
    nf = bool(int(form.get("nf", 0)))
    te, parts = cascade(form.get("stages") or DEFAULTS["stages"], nf, say)
    use = {n: te if int(form.get(f"{n}_cascade", 0)) else None for n in ("down", "up")}
    wanted = say.read(form, "margin", "Margen pedido") if str(form.get("margin", "")).strip() else Decimal(0)
    out = {"cascade": {"te": f"{say.fmt(te, 2)} K", "parts": [f"{say.fmt(p, 2)} K" for p in parts]}, "air": air(form, say)}

    def margin_note(margin: Decimal) -> str:
        return f"{'cumple' if margin >= wanted else 'no cumple'} el margen pedido de {say.fmt(wanted, 2)} dB"

    if mode == 2:  # transpondedor transparente: 1/(C/N0) total = suma de los inversos
        up, down = leg(form, "up", use["up"], say), leg(form, "down", use["down"], say)
        total = LP.combine_ratios_db(up["res"].cn0_dbhz, down["res"].cn0_dbhz)
        ebno = total - to_db10(down["rb"] * 1_000_000)
        margin = ebno - down["res"].required_ebno_db
        limit = "la subida" if up["res"].cn0_dbhz < down["res"].cn0_dbhz else "la bajada"
        out.update(ok=margin >= wanted, cards=[
            {"label": "C/N0 subida", "value": say.fmt(up["res"].cn0_dbhz, 2), "unit": "dBHz", "note": ""},
            {"label": "C/N0 bajada", "value": say.fmt(down["res"].cn0_dbhz, 2), "unit": "dBHz", "note": ""},
            {"label": "C/N0 total", "value": say.fmt(total, 2), "unit": "dBHz", "note": f"limita {limit}"},
            {"label": "Margen", "value": say.fmt(margin, 2), "unit": "dB", "note": margin_note(margin)},
        ], rows=[["Eb/N0 total", f"{say.fmt(ebno, 2)} dB"]], levels=[], steps=ST.total_steps(
            *(ST.leg_steps(x, x["statement"], say, until="cn0_dbhz") for x in (up, down)),
            up["res"].cn0_dbhz, down["res"].cn0_dbhz, total, ebno, down["res"].required_ebno_db, down["rb"], say))
        _warm(out["rows"], down, say)
        return out

    name = ("down", "up")[mode]
    x = leg(form, name, use[name], say)
    res = x["res"]
    max_rate = from_db10(res.cn0_dbhz - res.required_ebno_db) / 1_000_000
    shannon = LP.shannon_max_rate_bps(bandwidth_hz=x["b"] * 1_000_000,
                                      snr_linear=from_db10(res.cn_db)) / 1_000_000
    ptx_min = from_db10(x["ptx"] - (res.margin_db - wanted))
    rows = [
        ["PIRE", f"{say.fmt(res.eirp_dbw, 2)} dBW"],
        ["Pérdida en espacio libre", f"{say.fmt(res.fspl_db, 2)} dB"],
        ["Otras pérdidas del trayecto", f"{say.fmt(x['path'], 2)} dB"],
        ["Potencia recibida C", f"{say.fmt(res.received_power_dbw, 2)} dBW"],
        ["Ganancia rx", f"{say.fmt(x['grx'], 2)} dBi" + (f" · {x['beam']}" if x["beam"] else "")],
        ["G/T", f"{say.fmt(x['gt'], 2)} dB/K (Tsys = {say.fmt(x['ts'], 1)} K)"],
        ["Rb máximo (margen 0)", f"{say.fmt(max_rate, 2)} Mbit/s"],
        ["Capacidad de Shannon en B", f"{say.fmt(shannon, 2)} Mbit/s"],
        ["Ptx mínima para el margen", f"{say.fmt(ptx_min, 2)} W"],
    ]
    if str(form.get("ci_db", "")).strip():
        ci_val = say.read(form, "ci_db", "C/I")
        cni = LP.composite_cn_ci_db(cn_db=res.cn_db, ci_db=ci_val)
        rows.append(["C/(N+I) compuesto", f"{say.fmt(cni, 2)} dB (con C/I = {say.fmt(ci_val, 2)} dB)"])
    if str(form.get("div_km", "")).strip():
        sep_km = say.read(form, "div_km", "Separación de sitios")
        lr_val = say.read(form, f"{name}_lr", "Lluvia")
        elev_val = say.read(form, "air_elev", "Elevación") if str(form.get("air_elev", "")).strip() else Decimal("30")
        freq_val = say.read(form, f"{name}_f", "Frecuencia")
        if lr_val > 0 and sep_km > 0:
            gain_db, joint_db = LP.joint_site_attenuation_from_geometry(
                single_site_attenuation_db=lr_val,
                separation_km=sep_km,
                frequency_ghz=freq_val,
                elevation_deg=elev_val,
            )
            rows.append(["Diversidad de emplazamiento", f"G_D = {say.fmt(gain_db, 2)} dB → A_conjunta = {say.fmt(joint_db, 2)} dB"])
    out.update(ok=res.margin_db >= wanted, levels=_levels(x, say), cards=[
        {"label": "C/N0", "value": say.fmt(res.cn0_dbhz, 2), "unit": "dBHz", "note": "PIRE − pérdidas + G/T − k"},
        {"label": "C/N", "value": say.fmt(res.cn_db, 2), "unit": "dB", "note": f"en B = {say.fmt(x['b'], 2)} MHz"},
        {"label": "Eb/N0", "value": say.fmt(res.ebno_db, 2), "unit": "dB",
         "note": f"necesaria {say.fmt(res.required_ebno_db, 2)} dB"},
        {"label": "Margen", "value": say.fmt(res.margin_db, 2), "unit": "dB", "note": margin_note(res.margin_db)},
    ], rows=rows, steps=ST.leg_steps(x, x["statement"], say))
    _warm(out["rows"], x, say)
    return out
