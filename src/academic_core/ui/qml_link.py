# SPDX-License-Identifier: MIT
"""UI-13 «Balance de enlace»: datos del enunciado → motor satcom.

Ascendente, descendente y transpondedor transparente (los dos tramos en serie).
Los campos llegan como ``down_ptx``, ``up_ptx``…
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import from_db10, to_db10
from academic_core.domain.circuits.satcom import antennas as A
from academic_core.domain.circuits.satcom import link_problems as LP
from academic_core.domain.circuits.satcom.losses import LossEntry, total_loss_db
from academic_core.domain.circuits.satcom.noise import friis_temperature

from .qml_orbit import _read, fmt
from .qml_screen import ScreenBridge

SCHEMES = ("bpsk", "qpsk", "bfsk", "ook")
C_M_S = Decimal(299792458)
_DOWN = {"ptx": "100", "gtx": "34", "dtx": "1", "etx": "0.6", "ltx": "1", "f": "12", "d": "38000",
         "la": "0.5", "lr": "3", "lp": "0", "lpt": "0", "grx": "40", "drx": "0.9", "erx": "0.6",
         "lrx": "0.5", "ts": "150", "b": "27", "rb": "30"}
_UP = {"ptx": "50", "gtx": "50", "dtx": "2.4", "etx": "0.65", "ltx": "0.5", "f": "14", "d": "38000",
       "la": "0.6", "lr": "0", "lp": "0", "lpt": "0", "grx": "32", "drx": "1", "erx": "0.6",
       "lrx": "0", "ts": "600", "b": "27", "rb": "30"}
EXAMPLES = {"Satélite de 12/14 GHz": {
    **{f"down_{k}": v for k, v in _DOWN.items()}, **{f"up_{k}": v for k, v in _UP.items()},
    "ber": "0.000001", "margin": "3"}}
#: lo que el ejemplo elige fuera de los campos de texto
DEFAULTS = {"scheme": 1, "mode": 0, "down_grx_dish": 1, "up_gtx_dish": 1,
            "stages": [["20", "50"], ["-6", "870"], ["30", "1500"]], "nf": 0}


def with_defaults(fields: dict) -> dict:
    return {**DEFAULTS, **fields}


def cascade(stages, nf: bool) -> tuple[Decimal, list]:
    """Te de la cascada y lo que aporta cada etapa, referidos a la entrada."""
    pairs = []
    for i, (gain, value) in enumerate(stages, 1):
        row = {"g": gain, "v": value}
        pairs.append((_read(row, "g", f"Etapa {i}: ganancia"), _read(row, "v", f"Etapa {i}: ruido")))
    if not pairs:
        raise ValueError("La cascada no tiene etapas")

    def te(n: int) -> Decimal:
        if nf:
            return LP.friis_cascade_from_db(stages=tuple(pairs[:n])).equivalent_temperature_k
        return friis_temperature(tuple((from_db10(g), t) for g, t in pairs[:n]))

    totals = [te(n) for n in range(1, len(pairs) + 1)]
    return totals[-1], [b - a for a, b in zip([Decimal(0), *totals], totals)]


def _antenna(form, leg: str, end: str, freq_ghz: Decimal) -> tuple[Decimal, str]:
    """Ganancia en dBi, dada directamente o por el plato; y el haz a −3 dB del plato."""
    if not int(form.get(f"{leg}_{end}_dish", 0)):
        return _read(form, f"{leg}_{end}", f"G{end[1:]}"), ""
    side = end[1:]  # «tx» o «rx»
    diameter = _read(form, f"{leg}_d{side}", f"Diámetro {side}")
    antenna = A.Antenna(diameter_m=diameter, efficiency=_read(form, f"{leg}_e{side}", f"Eficiencia {side}"))
    wave = C_M_S / (freq_ghz * 1_000_000_000)
    beam = A.beamwidth_approx_deg(diameter, wave)
    return antenna.gain_dbi_value(wave), f"haz a −3 dB ≈ {fmt(getattr(beam, 'value', beam), 2)}°"


def leg(form: dict, name: str, noise_temperature: Decimal | None) -> dict:
    """Un tramo: entradas resueltas y balance del motor."""
    def read(key: str, label: str) -> Decimal:
        return _read(form, f"{name}_{key}", label)

    watts, f = read("ptx", "Ptx"), read("f", "Frecuencia")
    if watts <= 0 or f <= 0:
        raise ValueError("Ptx y la frecuencia deben ser positivas")
    ptx = to_db10(watts)
    gtx, _ = _antenna(form, name, "gtx", f)
    grx, beam = _antenna(form, name, "grx", f)
    ltx, lrx = read("ltx", "Ltx"), read("lrx", "Lrx")
    path = tuple(LossEntry.create(kind, read(key, label)) for kind, key, label in (
        ("atmospheric", "la", "Gases"), ("rain", "lr", "Lluvia"),
        ("polarization", "lp", "Polarización"), ("pointing", "lpt", "Apuntamiento")))
    misc = total_loss_db(path + (LossEntry.create("miscellaneous", lrx),))
    ts = noise_temperature if noise_temperature is not None else read("ts", "Tsys")
    b, rb = read("b", "Ancho de banda"), read("rb", "Régimen")
    res = LP.statement_link_budget(
        tx_power_dbw=ptx, tx_gain_dbi=gtx, tx_feeder_loss_db=ltx, distance_km=read("d", "Distancia"),
        frequency_ghz=f, misc_loss_db=misc, rx_gain_dbi=grx, system_temperature_k=ts,
        bandwidth_mhz=b, bit_rate_bps=rb * 1_000_000,
        scheme=SCHEMES[int(form.get("scheme", 1))], target_ber=_read(form, "ber", "BER"))
    return {"res": res, "watts": watts, "ptx": ptx, "gtx": gtx, "grx": grx, "beam": beam, "ltx": ltx,
            "lrx": lrx, "path": total_loss_db(path), "ts": ts, "b": b, "rb": rb,
            "gt": grx - lrx - to_db10(ts)}


def _levels(x: dict) -> list:
    res, level, out = x["res"], Decimal(0), []
    for name, value in (("Ptx", x["ptx"]), ("+ Gtx", x["gtx"]), ("− Ltx", -x["ltx"]),
                        ("− espacio libre", -res.fspl_db), ("− trayecto", -x["path"]),
                        ("+ Grx", x["grx"]), ("− Lrx", -x["lrx"])):
        level += value
        out.append((name, value, level))
    out.append(("ruido en B", None, res.received_power_dbw - res.cn_db))
    floor = min(v for *_, v in out) - 10
    span = max(v for *_, v in out) - floor
    return [{"name": name, "value": f"{fmt(v, 1)} dBW", "fraction": float((v - floor) / span),
             "delta": "" if d is None else f"{fmt(d, 2)} dB"} for name, d, v in out]


def solve(form: dict) -> dict:
    mode = int(form.get("mode", 0))
    nf = bool(int(form.get("nf", 0)))
    te, parts = cascade(form.get("stages") or DEFAULTS["stages"], nf)
    use = {n: te if int(form.get(f"{n}_cascade", 0)) else None for n in ("down", "up")}
    wanted = _read(form, "margin", "Margen pedido") if str(form.get("margin", "")).strip() else Decimal(0)
    out = {"cascade": {"te": f"{fmt(te, 2)} K", "parts": [f"{fmt(p, 2)} K" for p in parts]}}

    def margin_note(margin: Decimal) -> str:
        return f"{'cumple' if margin >= wanted else 'no cumple'} el margen pedido de {fmt(wanted, 2)} dB"

    if mode == 2:  # transpondedor transparente: 1/(C/N0) total = suma de los inversos
        up, down = leg(form, "up", use["up"]), leg(form, "down", use["down"])
        total = LP.combine_ratios_db(up["res"].cn0_dbhz, down["res"].cn0_dbhz)
        ebno = total - to_db10(down["rb"] * 1_000_000)
        margin = ebno - down["res"].required_ebno_db
        limit = "la subida" if up["res"].cn0_dbhz < down["res"].cn0_dbhz else "la bajada"
        out.update(ok=margin >= wanted, cards=[
            {"label": "C/N0 subida", "value": fmt(up["res"].cn0_dbhz, 2), "unit": "dBHz", "note": ""},
            {"label": "C/N0 bajada", "value": fmt(down["res"].cn0_dbhz, 2), "unit": "dBHz", "note": ""},
            {"label": "C/N0 total", "value": fmt(total, 2), "unit": "dBHz", "note": f"limita {limit}"},
            {"label": "Margen", "value": fmt(margin, 2), "unit": "dB", "note": margin_note(margin)},
        ], rows=[["Eb/N0 total", f"{fmt(ebno, 2)} dB"]], levels=[], steps=[
            {"title": "Suma de ruidos",
             "text": f"1/(C/N0)total = 1/(C/N0)subida + 1/(C/N0)bajada (en lineal) → {fmt(total, 3)} dBHz"}])
        return out

    name = ("down", "up")[mode]
    x = leg(form, name, use[name])
    res = x["res"]
    max_rate = from_db10(res.cn0_dbhz - res.required_ebno_db) / 1_000_000
    shannon = LP.shannon_max_rate_bps(bandwidth_hz=x["b"] * 1_000_000,
                                      snr_linear=from_db10(res.cn_db)) / 1_000_000
    ptx_min = from_db10(x["ptx"] - (res.margin_db - wanted))
    out.update(ok=res.margin_db >= wanted, levels=_levels(x), cards=[
        {"label": "C/N0", "value": fmt(res.cn0_dbhz, 2), "unit": "dBHz", "note": "PIRE − pérdidas + G/T − k"},
        {"label": "C/N", "value": fmt(res.cn_db, 2), "unit": "dB", "note": f"en B = {fmt(x['b'], 2)} MHz"},
        {"label": "Eb/N0", "value": fmt(res.ebno_db, 2), "unit": "dB",
         "note": f"necesaria {fmt(res.required_ebno_db, 2)} dB"},
        {"label": "Margen", "value": fmt(res.margin_db, 2), "unit": "dB", "note": margin_note(res.margin_db)},
    ], rows=[
        ["PIRE", f"{fmt(res.eirp_dbw, 2)} dBW"],
        ["Pérdida en espacio libre", f"{fmt(res.fspl_db, 2)} dB"],
        ["Otras pérdidas del trayecto", f"{fmt(x['path'], 2)} dB"],
        ["Potencia recibida C", f"{fmt(res.received_power_dbw, 2)} dBW"],
        ["Ganancia rx", f"{fmt(x['grx'], 2)} dBi" + (f" · {x['beam']}" if x["beam"] else "")],
        ["G/T", f"{fmt(x['gt'], 2)} dB/K (Tsys = {fmt(x['ts'], 1)} K)"],
        ["Rb máximo (margen 0)", f"{fmt(max_rate, 2)} Mbit/s"],
        ["Capacidad de Shannon en B", f"{fmt(shannon, 2)} Mbit/s"],
        ["Ptx mínima para el margen", f"{fmt(ptx_min, 2)} W"],
    ], steps=[
        {"title": "PIRE", "text": f"{fmt(x['ptx'], 2)} dBW + {fmt(x['gtx'], 2)} dBi − {fmt(x['ltx'], 2)} dB "
                                  f"= {fmt(res.eirp_dbw, 2)} dBW"},
        {"title": "Trayecto", "text": f"L = 20·log(4πd/λ) = {fmt(res.fspl_db, 2)} dB"},
        {"title": "Receptor", "text": f"G/T = {fmt(x['grx'], 2)} − {fmt(x['lrx'], 2)} − 10·log "
                                      f"{fmt(x['ts'], 1)} = {fmt(x['gt'], 2)} dB/K"},
        {"title": "Relación portadora-ruido", "text": f"C/N0 = PIRE − L − otras + G/T − k = "
                                                      f"{fmt(res.cn0_dbhz, 2)} dBHz"},
        {"title": "Margen", "text": f"Eb/N0 = C/N0 − 10·log Rb = {fmt(res.ebno_db, 2)} dB → margen "
                                    f"{fmt(res.margin_db, 2)} dB"},
    ])
    return out


class LinkBridge(ScreenBridge):
    examples_by_name = EXAMPLES
    solver = staticmethod(solve)
