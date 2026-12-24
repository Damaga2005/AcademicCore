# SPDX-License-Identifier: MIT
"""El paso a paso de «Balance de enlace», sacado de la traza que graba el motor (``execution/linkbudget.py``).

Cada paso lleva la fórmula del motor, los números puestos y el resultado; al final, la comprobación por G/T.
Nada se vuelve a calcular aquí salvo λ y 10·log T, que solo se escriben."""

from __future__ import annotations

from decimal import Decimal

from academic_core.application.aero_text import Text
from academic_core.domain.circuits.comms.metrics import from_db10, to_db10
from academic_core.domain.execution.linkbudget import explain_link_budget
from academic_core.domain.execution.model import CheckStatus

C_M_S = Decimal(299792458)
_TOL = Decimal("1e-20")


def _db(say: Text, *terms) -> str:
    """«20 + 34 − 1»: lo que resta va con su signo."""
    out = ""
    for sign, x in terms:
        minus = (sign < 0) != (x < 0)
        out += ((" − " if minus else " + ") if out else ("−" if minus else "")) + say.fmt(abs(x), 2)
    return out


def leg_steps(x: dict, statement: dict, say: Text, until: str = "") -> list[dict]:
    """Los pasos de un tramo; con ``until`` se para en ese resultado (cada tramo del extremo a extremo)."""
    trace = explain_link_budget(**{k: v if isinstance(v, str) else format(v, "f") for k, v in statement.items()})
    events = {e.title: e for e in trace.events}
    value = {name: e.values[0][1].number for name, e in events.items() if e.kind.value == "STEP"}
    if len(value) != 8:                                            # el motor no terminó: sin pasos, no a medias
        return []
    wave = C_M_S / (statement["frequency_ghz"] * 1_000_000_000)
    def f(v, places: int = 3) -> str:
        return say.fmt(v, places).replace("-", "−")

    steps = [{"title": f"Ganancia de la antena {side}", "formula": "G = 10·log₁₀[η·(πD/λ)²]",
              "text": f"D = {f(dish[0])} m, η = {f(dish[1])}, λ = {f(wave * 100)} cm → {f(gain, 2)} dBi"}
             for side, dish, gain in (("transmisora", x["dtx"], x["gtx"]), ("receptora", x["drx"], x["grx"])) if dish]
    gain, misc = statement["rx_gain_dbi"], statement["misc_loss_db"]
    noise = to_db10(statement["system_temperature_k"])
    shown = {
        "eirp_dbw": ("PIRE", f"{_db(say, (1, x['ptx']), (1, x['gtx']), (-1, x['ltx']))} = {f(value['eirp_dbw'], 2)} dBW"),
        "fspl_db": ("Pérdida en espacio libre", f"d = {f(statement['distance_km'])} km, λ = {f(wave * 100)} cm → {f(value['fspl_db'], 2)} dB"),
        "received_power_dbw": ("Potencia recibida", f"{_db(say, (1, value['eirp_dbw']), (-1, value['fspl_db']), (-1, misc), (1, gain))} = {f(value['received_power_dbw'], 2)} dBW"),
        "cn0_dbhz": ("Portadora frente a densidad de ruido", f"T = {f(statement['system_temperature_k'], 1)} K → {_db(say, (1, value['received_power_dbw']), (1, Decimal('228.6')), (-1, noise))} = {f(value['cn0_dbhz'], 2)} dBHz"),
        "cn_db": ("Portadora frente a ruido", f"B = {f(x['b'])} MHz → {_db(say, (1, value['cn0_dbhz']), (-1, to_db10(x['b'] * 1_000_000)))} = {f(value['cn_db'], 2)} dB"),
        "ebno_db": ("Energía por bit", f"Rb = {f(x['rb'])} Mbit/s → {_db(say, (1, value['cn0_dbhz']), (-1, to_db10(x['rb'] * 1_000_000)))} = {f(value['ebno_db'], 2)} dB"),
        "required_ebno_db": ("La que hace falta", f"{statement['scheme'].upper()} con esa BER → {f(value['required_ebno_db'], 2)} dB"),
        "margin_db": ("Margen", f"{_db(say, (1, value['ebno_db']), (-1, value['required_ebno_db']))} = {f(value['margin_db'], 2)} dB"),
    }
    formula = {"eirp_dbw": "PIRE = P_T + G_T − L_T", "fspl_db": "L = 20·log₁₀(4πd/λ)", "received_power_dbw": "C = PIRE − L − otras pérdidas + G_R",
               "cn0_dbhz": "C/N₀ = C − 10·log₁₀(k·T)", "cn_db": "C/N = C/N₀ − 10·log₁₀ B", "ebno_db": "E_b/N₀ = C/N₀ − 10·log₁₀ R_b",
               "required_ebno_db": "se despeja de la curva de BER", "margin_db": "M = E_b/N₀ − la necesaria"}
    for name, (title, text) in shown.items():
        steps.append({"title": title, "formula": formula[name], "text": text})
        if name == until:
            break
    checks = [e.check for e in trace.events if e.check]
    good = bool(checks) and all(c.status is CheckStatus.PASS for c in checks)
    gt = _db(say, (1, value["eirp_dbw"]), (-1, value["fspl_db"]), (-1, misc), (1, gain - noise), (1, Decimal("228.6")))
    steps.append({"title": "Comprobación" if good else "La comprobación no cuadra", "formula": "C/N₀ = PIRE − L − otras + G_R − 10·log₁₀ T − 10·log₁₀ k",
                  "text": f"Por G/T: {gt} = {f(checks[0].actual.number, 2) if checks else '—'} dBHz, {'lo mismo' if good else 'distinto'}", "ok": good})
    return steps


def total_steps(up: list, down: list, a: Decimal, b: Decimal, total: Decimal, ebno: Decimal, needed: Decimal, rb: Decimal, say: Text) -> list[dict]:
    """Los dos tramos y la suma de sus ruidos, comprobada en decibelios relativos a la subida."""
    def f(v, places: int = 3) -> str:
        return say.fmt(v, places).replace("-", "−")

    other = a - to_db10(1 + from_db10(a - b))
    good = abs(other - total) <= _TOL * max(1, abs(total))
    return [{**s, "title": f"{name} · {s['title']}"} for name, steps in (("Subida", up), ("Bajada", down)) for s in steps] + [
        {"title": "Suma de ruidos", "formula": "1/(C/N₀) = 1/(C/N₀)subida + 1/(C/N₀)bajada, en lineal", "text": f"{f(a, 2)} y {f(b, 2)} dBHz → {f(total, 2)} dBHz"},
        {"title": "Energía por bit", "formula": "E_b/N₀ = C/N₀ − 10·log₁₀ R_b", "text": f"{_db(say, (1, total), (-1, to_db10(rb * 1_000_000)))} = {f(ebno, 2)} dB"},
        {"title": "Margen", "formula": "M = E_b/N₀ − la necesaria", "text": f"{_db(say, (1, ebno), (-1, needed))} = {f(ebno - needed, 2)} dB"},
        {"title": "Comprobación" if good else "La comprobación no cuadra", "formula": "C/N₀ = (C/N₀)subida − 10·log₁₀(1 + subida/bajada)", "text": f"{f(other, 2)} dBHz, {'lo mismo' if good else 'distinto'}", "ok": good}]


__all__ = ["leg_steps", "total_steps"]
