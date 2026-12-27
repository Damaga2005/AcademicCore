# SPDX-License-Identifier: MIT
"""Modulación digital: qué banda gasta, qué señal a ruido necesita y qué se ve en el receptor (constelación, errores, ojo)."""

from __future__ import annotations

import math

import numpy as np

from academic_core.application.study_report import Figure, Line, Study, bad, check, db, guarded, need, num, row, si, signed, tile
from academic_core.domain.signals.advanced_constellations import generate_apsk16_points
from academic_core.domain.signals.channel_impairments import calculate_evm_mer
from academic_core.domain.signals.eye_pattern import eye, raised_cosine
from academic_core.domain.signals.gray_ber import points, psk_ber, qam_ber

FIELDS = ("mod", "rb", "alpha", "ebn0", "target", "band")
EXAMPLES = (
    ("qpsk", "QPSK por satélite", "qpsk", "30000000", "0,35", "8,4", "0,00001", ""),
    ("qam", "64-QAM en 8 MHz", "qam64", "38000000", "0,15", "15", "0,0001", "8000000"),
    ("apsk", "16-APSK DVB-S2", "apsk16", "45000000", "0,2", "9", "0,0001", ""),
    ("apsk32", "32-APSK DVB-S2", "apsk32", "60000000", "0,2", "12,5", "0,0001", ""),
    ("bpsk", "BPSK con mucho ruido", "bpsk", "1000", "0,5", "3", "0,001", "2000"),
    ("fill", "Llenar un canal", "qam16", "9600", "", "", "0,00001", "1000; 4000"),
)
#: id, nombre, familia y número de símbolos.
KINDS = (("bpsk", "BPSK", "psk", 2), ("qpsk", "QPSK", "psk", 4), ("psk8", "8-PSK", "psk", 8), ("psk16", "16-PSK", "psk", 16), ("qam16", "16-QAM", "qam", 16), ("qam64", "64-QAM", "qam", 64), ("qam256", "256-QAM", "qam", 256), ("apsk16", "16-APSK", "apsk", 16), ("apsk32", "32-APSK", "apsk", 32))


def _apsk32_constellation() -> tuple[np.ndarray, np.ndarray]:
    """Constelación 32-APSK DVB-S2 (3 anillos concéntricos 4 + 12 + 16, γ₁=2,53, γ₂=4,30) normalizada a Es = 1."""
    r1, r2, r3 = 1.0, 2.53, 4.30
    rings = (
        (r1, 4, math.pi / 4),
        (r2, 12, math.pi / 12),
        (r3, 16, 0.0),
    )
    pts: list[complex] = []
    for rad, n, off in rings:
        for i in range(n):
            ang = off + 2.0 * math.pi * i / n
            pts.append(rad * complex(math.cos(ang), math.sin(ang)))
    arr = np.array(pts, dtype=complex)
    arr = arr / math.sqrt(float(np.mean(np.abs(arr) ** 2)))
    labels = np.array([i ^ (i >> 1) for i in range(32)], dtype=int)
    return arr, labels


def _constellation(family: str, M: int) -> tuple[np.ndarray, np.ndarray]:
    if family == "apsk":
        if M == 32:
            return _apsk32_constellation()
        pts = generate_apsk16_points()
        return np.array([complex(p.i, p.q) for p in pts]), np.array([int(p.gray_bits, 2) for p in pts])
    return points(family, M)


def _apsk_ber(M: int, ratio: float) -> float:
    """Cota de unión por pares sobre la constelación M-APSK DVB-S2 (16-APSK o 32-APSK)."""
    c, labels = _constellation("apsk", M)
    k = int(math.log2(M))
    n0 = 1.0 / (k * ratio)
    total = 0.0
    for i in range(len(c)):
        for j in range(len(c)):
            if i == j:
                continue
            hd = int(labels[i] ^ labels[j]).bit_count()
            d = abs(c[i] - c[j])
            total += hd * 0.5 * math.erfc(d / (2.0 * math.sqrt(n0)))
    return min(0.5, total / (len(c) * k))


def ber(family: str, M: int, ratio: float) -> float:
    if family == "apsk":
        return _apsk_ber(M, ratio)
    if family == "psk" and M <= 4:
        return 0.5 * math.erfc(math.sqrt(ratio))
    return psk_ber(M, ratio) if family == "psk" else qam_ber(M, ratio)


def required(family: str, M: int, target: float) -> float:
    """Eb/N0 en dB para esa BER, por bisección: la BER siempre baja al subir la señal."""
    lo, hi = -40.0, 60.0
    if not ber(family, M, 10 ** (hi / 10)) < target < ber(family, M, 10 ** (lo / 10)):
        raise bad("Esa BER no se alcanza con ninguna señal: tiene que ser menor que 0,5")
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ber(family, M, 10 ** (mid / 10)) > target else (lo, mid)
    return hi


def shannon(eta: float) -> float:
    """La menor Eb/N0, en dB, con la que se pueden pasar ``eta`` bit/s por hercio sin errores."""
    return 10 * math.log10((2 ** eta - 1) / eta)


def simulate(family: str, M: int, ratio: float, symbols: int, seed: int = 9) -> tuple[np.ndarray, np.ndarray, int]:
    """Lo recibido, lo enviado y los bits que fallan."""
    rng = np.random.default_rng(seed)
    c, labels = _constellation(family, M)
    k = int(math.log2(M))
    sent = rng.integers(0, M, symbols)
    got = c[sent] + (rng.standard_normal(symbols) + 1j * rng.standard_normal(symbols)) * math.sqrt(1 / (2 * k * ratio))
    read = np.concatenate([np.argmin(np.abs(part[:, None] - c), axis=1) for part in np.array_split(got, max(1, symbols * M // 400000))])
    wrong = labels[sent] ^ labels[read]
    return got, sent, int(sum(int(np.sum(wrong >> b & 1)) for b in range(k)))


def _room(text: str) -> tuple[float | None, float | None]:
    """La banda disponible, y su centro si se dan los dos bordes."""
    if not text.strip():
        return None, None
    if ";" not in text:
        return need(text, "La banda", 1e-3), None
    edges = [need(t, "Cada borde de la banda") for t in text.split(";")]
    if len(edges) != 2 or edges[0] >= edges[1]:
        raise bad("La banda se escribe con su anchura, o con el borde de abajo y el de arriba: 1000; 4000")
    return edges[1] - edges[0], sum(edges) / 2


def _ber(v: float) -> str:
    return num(v) if v >= 1e-12 else "menos de 10⁻¹²"


@guarded
def study(mod: str, rb: str, alpha: str, ebn0: str, target: str, band: str) -> Study:
    found = next((k for k in KINDS if k[0] == mod), None)
    if found is None:
        raise bad("No conozco esa modulación")
    _id, name, family, M = found
    rate, goal = need(rb, "Rb", 1e-3), need(target, "La BER", 1e-12, 0.4)
    have = signed(ebn0, "Eb/N0", -20, 60)
    room, centre = _room(band)
    k = int(math.log2(M))
    if alpha.strip():
        a = need(alpha, "α", 0, 1)
    elif room is None:
        raise bad("Escribe α, o la banda que tienes, y sale la α que la llena")
    else:
        a = min(1.0, max(0.0, room * k / rate - 1))
    rs, width = rate / k, (1 + a) * rate / k
    asks = required(family, M, goal)
    eta = rate / width
    out = Study(table_title="Lo que necesita cada modulación para esa BER", heads=["Modulación", "Bits/símbolo", "Banda", "Eb/N0", "Es/N0", "Sobre Shannon", "BER con la tuya" if have is not None else "bit/s por Hz"])
    for i, (key, label, fam, order) in enumerate(KINDS):
        bits = int(math.log2(order))
        w, e = (1 + a) * rate / bits, required(fam, order, goal)
        fits = "" if room is None or w <= room * (1 + 1e-9) else " (no cabe)"
        out.table.append([label, str(bits), si(w, "Hz") + fits, db(e), db(e + 10 * math.log10(bits)), db(e - shannon(bits / (1 + a))), _ber(ber(fam, order, 10 ** (have / 10))) if have is not None else num(bits / (1 + a))])
        out.picks.append(key)
        if key == mod:
            out.now = i
    out.kpi = [tile("Símbolos por segundo", si(rs, "Bd"), f"{k} bit{'s' * (k > 1)} cada uno"), tile("Banda ocupada", si(width, "Hz"), f"{num(eta)} bit/s por Hz"), tile("Eb/N0 necesaria", db(asks), f"para una BER de {num(goal)}")]
    out.steps = [row("Símbolos", f"log₂ {M} = {k} → Rs = Rb/{k} = {si(rs, 'Bd')}"), row("Banda", f"Coseno alzado: B = (1 + α)·Rs = {num(1 + a)} · {si(rs, 'Bd')} = {si(width, 'Hz')}. La menor posible sin interferencia entre símbolos es Rs = {si(rs, 'Hz')}"),
                 row("Fórmula de la BER", {"bpsk": "BER = Q(√(2·Eb/N0))", "qpsk": "BER = Q(√(2·Eb/N0)), la misma que BPSK: cada eje lleva un bit", "apsk16": "16-APSK (anillos 4+12, γ = 2,6, DVB-S2) no tiene forma cerrada simple: se estima por cota de unión por pares y se contrasta con Monte Carlo", "apsk32": "32-APSK (anillos 4+12+16, γ₁ = 2,53, γ₂ = 4,30, DVB-S2) se estima por cota de unión por pares y se contrasta con Monte Carlo"}.get(mod, "Se suma la probabilidad de caer en cada región por los bits que cambian con etiquetas Gray. La fórmula de los apuntes, BER ≈ SER/log₂M, solo vale con pocos errores"))]
    out.steps.append(row("Límite de Shannon", f"Con {num(eta)} bit/s por Hz, la menor Eb/N0 es (2^η − 1)/η = {db(shannon(eta))}: esta modulación, sin código corrector, pide {db(asks - shannon(eta))} más"))
    if not alpha.strip():
        full = room * k / rate - 1
        out.steps.insert(1, row("Caída que llena la banda", f"B = (1 + α)·Rs → α = {num(room)}/{num(rs)} − 1 = {num(full)}" + (": no cabe ni con α = 0" if full < 0 else ". Más de 1 no puede ser: se toma α = 1 y sobra banda" if full > 1 else "")))
    if centre is not None:
        out.kpi.append(tile("Portadora", si(centre, "Hz"), "en el centro de la banda"))
    c, _labels = _constellation(family, M)
    distance = float(np.min(np.abs(c[0] - c[1:])))
    out.steps.append(row("Distancia entre símbolos", f"d = {num(distance)}·√Es = {num(distance * math.sqrt(k))}·√Eb"))
    if room is not None:
        if width <= room * (1 + 1e-9):
            out.steps.append(row("En tu banda", f"Cabe: usa {si(width, 'Hz')} de {si(room, 'Hz')}. Llenándola, llegarías a {si(room / (1 + a) * k, 'bit/s')}"))
        else:
            fit = next((x[1] for x in sorted(KINDS, key=lambda x: (x[3], x[2] == "psk")) if (1 + a) * rate / math.log2(x[3]) <= room * (1 + 1e-9)), None)
            out.notes.append(f"No cabe en {si(room, 'Hz')}: " + (f"la modulación más sencilla que sí es {fit}." if fit else f"ni con 256-QAM. Con α = {num(a)} se llega a {si(room / (1 + a) * 8, 'bit/s')}."))
    level = asks if have is None else have
    ratio = 10 ** (level / 10)
    es = level + 10 * math.log10(k)
    grid = np.arange(-2, 31, 1.0 if M > 4 else 0.5)
    curves = []
    for key, label, fam, order in KINDS:
        if key in (mod, "qpsk", "qam16", "qam64"):
            y = np.array([ber(fam, order, 10 ** (x / 10)) for x in grid])
            keep = y >= 1e-8
            curves.append(Line(label + (" y BPSK" if key == "qpsk" and mod != "bpsk" else ""), "wave" if key == mod else f"other{len(curves)}", grid[keep].tolist(), y[keep].tolist()))
    if mod == "bpsk":
        curves = [c for c in curves if c.name != "QPSK"]
    curves.sort(key=lambda c: c.role != "wave")
    out.figures.append(Figure("Bits erróneos", curves, "Eb/N0 (dB)", note="BER en escala logarítmica.", log=True, limits=(1e-8, 1.0), span=(-2, 30)))
    got, sent, wrong = simulate(family, M, ratio, 200000)
    shown = got[:1500]
    lim = math.ceil(2 * (float(np.max(np.abs(np.concatenate([c.real, c.imag])))) + min(1.0, 3 * math.sqrt(1 / (2 * k * ratio))))) / 2
    out.figures.insert(0, Figure("Constelación", [Line("Recibido", "cloud", shown.real.tolist(), shown.imag.tolist()), Line("Símbolos", "points", c.real.tolist(), c.imag.tolist())], "En fase", "En cuadratura", note=f"1500 símbolos con Eb/N0 = {db(level)}, en unidades de √Es.", limits=(-lim, lim), span=(-lim, lim), square=True))
    side = 2 if M == 2 or M == 4 else math.isqrt(M) if family == "qam" else 0
    if side:
        # con niveles a distancia 2 en cada eje, la media distancia vale 1: la desviación es 1 sobre d/2 en desviaciones
        half = distance / 2 / math.sqrt(1 / (2 * k * ratio))
        seen, clean = eye(side, a, 1 / half), eye(side, a)
        tall = 2.0 * math.ceil(0.55 * float(np.max(np.abs(seen.traces[:50]))))
        out.figures.append(Figure("Diagrama de ojo", [Line("", "trace", seen.t.tolist(), trace.tolist()) for trace in seen.traces[:50]], "símbolos", "", note="50 trazas de un eje, con ruido, a la salida del filtro adaptado. Los niveles están a distancia 2.", span=(-1, 1), limits=(-tall, tall)))
        out.steps.append(row("Ojo", f"Sin ruido se abre del todo en el centro y mide {num(round(clean.width, 2))} símbolos de ancho" + (f", y con este ruido, en 120 símbolos, queda abierto un {num(round(100 * seen.opening))} %" if seen.opening > 0 else ", y con este ruido se cierra")))
    else:
        out.notes.append("El ojo no se dibuja en 8-PSK, 16-PSK, 16-APSK ni 32-APSK: sus niveles no están a la misma distancia.")
    evm_n = min(4000, len(got))
    evm = calculate_evm_mer([(float(z.real), float(z.imag)) for z in c[sent[:evm_n]]], [(float(z.real), float(z.imag)) for z in got[:evm_n]])
    evm_theory = 100.0 * 10 ** (-es / 20)
    out.kpi.append(tile("EVM / MER", f"{num(round(evm.evm_rms_pct, 2))} %", f"MER {db(evm.mer_db)} · EVM {db(evm.evm_db)}"))
    want = ber(family, M, ratio)
    if have is not None:
        out.kpi.append(tile("Con tu Eb/N0", _ber(want), f"BER; {'sobran' if have >= asks else 'faltan'} {db(abs(have - asks))}"))
        out.steps.append(row("Con tu señal", f"Eb/N0 = {db(have)} → Es/N0 = {db(es)}, que es la C/N medida en una banda Rs. BER = {_ber(want)}: un bit mal cada {num(round(1 / want)) if want > 1e-12 else 'más de 10¹²'}, o {num(want * rate)} por segundo"))
        if have < asks:
            out.notes.append(f"No llega a la BER que pides: faltan {db(asks - have)}.")
        if have < shannon(eta):
            out.notes.append("Está por debajo del límite de Shannon: con esta banda y esta velocidad no hay código que lo arregle.")
    out.steps.append(row("Error del vector (EVM y MER)", f"Teórico con solo ruido AWGN: EVM = 1/√(Es/N0) = {num(round(evm_theory, 2))} %. Medido sobre {evm_n} símbolos: EVM = {num(round(evm.evm_rms_pct, 2))} % ({db(evm.evm_db)}), MER = {db(evm.mer_db)}"))
    out.checks.append(check(abs(evm.evm_rms_pct - evm_theory) < max(1.5, 0.08 * evm_theory), "El EVM medido coincide con 1/√(Es/N0)", f"{num(round(evm.evm_rms_pct, 2))} % frente a {num(round(evm_theory, 2))} %"))
    bits = 200000 * k
    if want * bits >= 20:
        spread = math.sqrt(want * bits * k)                                 # los errores van a grupos de hasta k
        out.checks.append(check(abs(wrong - want * bits) < 5 * spread, "Simulando 200 000 símbolos falla lo que dice la fórmula", f"{wrong} bits, y se esperaban {num(round(want * bits))}"))
    else:
        out.notes.append(f"La BER no se ha podido comprobar simulando: con {_ber(want)} harían falta más símbolos que los 200 000 que se simulan.")
    n = np.arange(1, 7)
    out.checks.append(check(float(np.max(np.abs(raised_cosine(n, a)))) < 1e-9, "El pulso vale cero en los demás símbolos", "No hay interferencia entre ellos"))
    out.checks.append(check(asks > shannon(eta), "La señal necesaria está por encima del límite de Shannon", db(asks - shannon(eta))))
    return out


__all__ = ["EXAMPLES", "FIELDS", "KINDS", "ber", "required", "shannon", "simulate", "study"]
