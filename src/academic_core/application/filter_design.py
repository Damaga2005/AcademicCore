# SPDX-License-Identifier: MIT
"""El diseñador de filtros de «Analógico y filtros»: de lo que se pide a las etapas, sus piezas y lo que hará montado.

El diseño y sus comprobaciones son de ``filtros.disena_filtro``; las curvas y las bandas medidas, de
``filtros_respuesta``. Aquí se leen los campos y se escriben los resultados."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.application.circuit_desk import pretty
from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.application.circuit_tools import quantity
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

MODES = (("paso_bajo", "Paso bajo"), ("paso_alto", "Paso alto"), ("paso_banda", "Paso banda"), ("rechazo_banda", "Rechazo de banda"), ("paso_todo", "Paso todo"))
KINDS = (("butterworth", "Butterworth"), ("chebyshev1", "Chebyshev I"), ("chebyshev2", "Chebyshev II"), ("eliptico", "Elíptico"), ("bessel", "Bessel"))
_SERIES = ((("", "Exactos"), ("E6", "E6"), ("E12", "E12"), ("E24", "E24"), ("E48", "E48"), ("E96", "E96"), ("E192", "E192")))
ABOUT = {
    "butterworth": "La banda de paso más plana, sin rizado.",
    "chebyshev1": "Rizado en la banda de paso a cambio de una caída más rápida con el mismo orden.",
    "chebyshev2": "Plano en la banda de paso y rizado en la de rechazo, con ceros de transmisión.",
    "eliptico": "Rizado en las dos bandas: el menor orden posible, con las etapas más delicadas.",
    "bessel": "Retardo de grupo casi constante: respeta la forma de los pulsos. Cae despacio y siempre pasa por −3 dB en f_p, sea cual sea A_p.",
}

_COMMON = (("n", "Orden", "", "vacío: mínimo", ""), ("c", "C", "F", "de partida", "10n"), ("serie_r", "Serie de R", "", "", ""), ("serie_c", "Serie de C", "", "", ""),
           ("tol_r", "Tolerancia de R", "%", "", "1"), ("tol_c", "Tolerancia de C", "%", "", "5"), ("gbw", "GBW", "Hz", "vacío: ideal", "1M"))
_LEVELS = (("ap", "A_p", "dB", "máx. al pasar", "1"), ("as", "A_s", "dB", "mín. al rechazar", "40"), ("spare", "Reserva", "dB", "para las piezas", "0.3"))
#: Por respuesta: (dato, símbolo, unidad, qué es, valor de partida). Vacío: se puede dejar sin poner.
FIELDS: dict[str, tuple[tuple[str, str, str, str, str], ...]] = {
    "paso_bajo": (("fp", "f_p", "Hz", "pasa hasta aquí", "1k"), ("fs", "f_s", "Hz", "rechaza desde aquí", "3k"), *_LEVELS, *_COMMON),
    "paso_alto": (("fp", "f_p", "Hz", "pasa desde aquí", "1k"), ("fs", "f_s", "Hz", "rechaza hasta aquí", "300"), *_LEVELS, *_COMMON),
    "paso_banda": (("fp", "f_p1", "Hz", "pasa desde aquí", "800"), ("fp2", "f_p2", "Hz", "pasa hasta aquí", "1.25k"), ("fs", "f_s1", "Hz", "rechaza hasta aquí", "300"), ("fs2", "f_s2", "Hz", "rechaza desde aquí", "3k"), *_LEVELS, *_COMMON),
    "rechazo_banda": (("fp", "f_p1", "Hz", "pasa hasta aquí", "500"), ("fp2", "f_p2", "Hz", "pasa desde aquí", "2k"), ("fs", "f_s1", "Hz", "rechaza desde aquí", "900"), ("fs2", "f_s2", "Hz", "rechaza hasta aquí", "1.1k"), *_LEVELS, *_COMMON),
    "paso_todo": (("fp", "f_0", "Hz", "frecuencia de los polos", "1k"), ("n", "Orden", "", "", "2"), *_COMMON[1:]),
}
OPTIONS = {"tipo": KINDS, "serie_r": _SERIES, "serie_c": _SERIES}

_TOPOLOGY = {"rc": "RC con seguidor", "cr": "CR con seguidor", "sallen-key": "Sallen-Key", "sallen-key-pa": "Sallen-Key paso alto", "mfb": "Realimentación múltiple (MFB)", "mfb-pa": "MFB paso alto", "mfb-pbanda": "MFB paso banda",
             "tow-thomas": "Tow-Thomas", "khn": "Variable de estado (KHN)", "todo-1": "Paso todo de primer orden"}

_REJUDGED = ("con valores de la serie se sigue", "con valores de la serie, demostrado", "con op-amps de GBW finita")


@dataclass
class Line:
    """Una curva. ``role``: ideal, built (montado), mask (lo pedido), phase, delay o step."""

    name: str
    role: str
    x: list[Decimal]
    y: list[Decimal]


@dataclass
class Design:
    mode: str = "paso_bajo"
    kind: str = "butterworth"
    plots: dict[str, list[Line]] = field(default_factory=dict)            # gain, phase, delay, step, poles
    marks: list[tuple[Decimal, Decimal, str]] = field(default_factory=list)
    kpi: list[dict] = field(default_factory=list)
    stages: list[dict] = field(default_factory=list)                      # {title, note, heads, rows}
    meets: list[dict] = field(default_factory=list)                       # {name, passband, peak, stopband, ok}
    notes: list[str] = field(default_factory=list)
    tips: list[str] = field(default_factory=list)                         # lo que hay que saber para montarlo; no son fallos
    checks: list[dict] = field(default_factory=list)                      # {text, ok, detail}: las del motor
    netlist: str = ""
    error: str = ""


def usual(mode: str) -> dict[str, str]:
    return {"tipo": KINDS[0][0]} | {f[0]: f[4] for f in FIELDS[mode]}


def _given(mode: str, texts: dict[str, str]) -> dict[str, str]:
    return usual(mode) | {k: str(v).strip() for k, v in texts.items()}


def _read(mode: str, texts: dict[str, str]) -> dict:
    """Lo escrito, en números y con los nombres del motor."""
    given, out = _given(mode, texts), {}
    for name, symbol, _unit, _note, start in FIELDS[mode]:
        text = given[name]
        if name in OPTIONS:
            if text not in dict(OPTIONS[name]):
                raise RigError(f"{symbol}: «{text}» no es una de las series")
            out[name] = text or None
        elif text:
            out[name] = number(text, symbol) / 100 if name.startswith("tol") else number(text, symbol) if name == "spare" else positive(text, symbol)
            if out[name] < 0:
                raise RigError(f"{symbol} no puede ser negativa")
        elif start and name not in ("gbw", "spare"):
            raise RigError(f"Falta {symbol}")
        else:
            out[name] = None
    if out["n"] is not None and (out["n"] != int(out["n"]) or out["n"] > 20):
        raise RigError("El orden es un número entero de 1 a 20")
    if given["tipo"] not in dict(KINDS):
        raise RigError(f"«{given['tipo']}» no es una de las aproximaciones")
    return out | {"tipo": given["tipo"]}


def _design(mode: str, d: dict):
    """El filtro del motor. Si se pide una serie, busca la combinación de valores comerciales que mejor lo respeta."""
    from academic_core.domain.circuits.circuits import filtros as F
    from academic_core.domain.circuits.circuits import filtros_respuesta as R
    n = int(d["n"]) if d["n"] else None
    if mode == "paso_todo":
        edges = (d["fp"], None, None, None)
    else:
        spare = Decimal(0) if d["tipo"] == "bessel" else d["spare"] or Decimal(0)
        if spare >= d["ap"]:
            raise RigError("La reserva tiene que ser menor que A_p")
        if d["as"] <= d["ap"]:
            raise RigError("A_s tiene que ser mayor que A_p")
        edges = (d["fp"], d["ap"] - spare, d["fs"], d["as"] + spare)
        if n is None and d["tipo"] == "bessel":
            _in_order(mode, d)
            n = R.orden_bessel(d["as"], R.selectividad(mode, d["fp"], d["fs"], d.get("fp2"), d.get("fs2")))
    extra = {k: d[k] for k in ("fp2", "fs2", "gbw", "serie_r", "serie_c") if d.get(k) is not None}
    return F.disena_filtro(d["tipo"], *edges, n=n, respuesta=mode, c=d["c"], tol_r=d["tol_r"], tol_c=d["tol_c"], serie_optima=bool(d["serie_r"] or d["serie_c"]), **extra)


def _in_order(mode: str, d: dict) -> None:
    """El motor lo comprueba al diseñar; la búsqueda del orden de Bessel va antes."""
    want = {"paso_bajo": ("fp", "fs"), "paso_alto": ("fs", "fp"), "paso_banda": ("fs", "fp", "fp2", "fs2"), "rechazo_banda": ("fp", "fs", "fs2", "fp2")}[mode]
    symbols = {f[0]: f[1] for f in FIELDS[mode]}
    if any(d[a] >= d[b] for a, b in zip(want, want[1:])):
        raise RigError("Las frecuencias tienen que cumplir " + " < ".join(symbols[w] for w in want))


def design(mode: str, texts: dict[str, str]) -> Design:
    out = Design(mode, _given(mode, texts)["tipo"])
    try:
        d = _read(mode, texts)
        if mode != "paso_todo":
            _in_order(mode, d)
        _fill(out, d, _design(mode, d))
    except (RigError, EntradaInvalida) as exc:
        return Design(mode, out.kind, error=pretty(str(exc)))
    except (ValueError, ArithmeticError):
        return Design(mode, out.kind, error="Con estos datos el motor no encuentra un filtro que se pueda montar: relaja las bandas o cambia de aproximación")
    return out


def _kpi(name: str, value, unit: str = "", note: str = "") -> dict:
    return {"name": name, "value": quantity(value, unit), "note": note}


def _fill(out: Design, d: dict, f) -> None:
    from academic_core.domain.circuits.circuits import filtros_respuesta as R
    from academic_core.domain.circuits.circuits.filtros_topologias import OpAmpReal
    curve = R.respuesta(f)
    xs = [p.frecuencia for p in curve]
    parts = f.etapas_serie or f.etapas
    amp = OpAmpReal(Decimal("1e5"), d["gbw"]) if d["gbw"] else None
    seen = [(p.frecuencia, p.magnitud_db) for p in curve if p.magnitud_db.is_finite()]
    gain = [Line("Diseño", "ideal", [x for x, _y in seen], [y for _x, y in seen])]
    if f.etapas_serie or amp:
        gain.append(Line("Montado", "built", xs, [-a for a in R.atenuacion(f, tuple(xs), R.montado(f, parts, amp))]))
    allpass = out.mode == "paso_todo"
    if not allpass:
        gain += _mask(f, R.DB3 if f.tipo == "bessel" else d["ap"], d["as"], xs[0], xs[-1])
        at = [(d[k], -R.atenuacion(f, (d[k],))[0], s, k) for k, s, *_r in FIELDS[out.mode] if k in ("fp", "fs", "fp2", "fs2")]
        least = max((a for a in at if a[3].startswith("fs")), key=lambda a: a[1])          # del rechazo, solo el borde que más aprieta
        out.marks = [(x, y, f"{s}: {quantity(y, 'dB')}") for x, y, s, k in at if k.startswith("fp") or k == least[3]]
    out.plots = {"gain": gain, "phase": [Line("Fase", "phase", xs, [p.fase_deg for p in curve])], "delay": [Line("Retardo de grupo", "delay", xs, [p.retardo_s for p in curve])]}
    if step := R.escalon(f):
        out.plots["step"] = [Line("Salida", "step", [t for t, _v in step], [v for _t, v in step])]
    out.plots["poles"] = [Line("Polos", "poles", [p.re for p in f.polos], [p.im for p in f.polos]), *([Line("Ceros", "zeros", [z.re for z in f.ceros], [z.im for z in f.ceros])] if f.ceros else [])]
    _numbers(out, f, d["n"] is None, R.cortes(f, curve) if not allpass else (), curve)
    if not allpass:
        _judge(out, d, f, amp, R)
    _stages(out, f)
    _notes(out, d, f, amp)
    # lo que hace el circuito montado se juzga en ``meets`` contra lo pedido; el motor lo mira contra el diseño, que lleva la reserva
    out.checks = [{"text": _sentence(name), "ok": ok, "detail": pretty(detail)} for name, ok, detail in f.verificacion if not name.startswith(_REJUDGED)]
    out.netlist = _netlist(out.mode, f, parts)


def _mask(f, limit: Decimal, stop: Decimal, low: Decimal, high: Decimal) -> list[Line]:
    """Lo pedido, como escalones: por encima de uno y por debajo del otro no puede pasar la curva."""
    top, floor = -limit, -stop
    passed = {"paso_bajo": [(low, f.fp)], "paso_alto": [(f.fp, high)], "paso_banda": [(f.fp, f.fp2)], "rechazo_banda": [(low, f.fp), (f.fp2, high)]}[f.respuesta]
    stopped = {"paso_bajo": [(f.fs, high)], "paso_alto": [(low, f.fs)], "paso_banda": [(low, f.fs), (f.fs2, high)], "rechazo_banda": [(f.fs, f.fs2)]}[f.respuesta]
    spans = [(a, b, top) for a, b in passed] + [(a, b, floor) for a, b in stopped]
    return [Line("Lo pedido" if i == 0 else "", "mask", [a, b], [y, y]) for i, (a, b, y) in enumerate(spans)]


def _numbers(out: Design, f, least: bool, cuts: tuple, curve: tuple) -> None:
    m, order = f.metricas, f.orden
    needed = max(20 * e.f0 * (e.q or Decimal(1)) for e in f.etapas)
    out.kpi = [_kpi("Orden", Decimal(order), note=f"{len(f.etapas)} " + ("etapa" if len(f.etapas) == 1 else "etapas") + (", el menor que cumple" if f.motivo == "" and least else ""))]
    if out.mode != "paso_todo":
        out.kpi += [_kpi("Corte a −3 dB" if len(cuts) == 1 else "Cortes a −3 dB", " y ".join(quantity(c, "Hz") for c in cuts) or "—")]
    qs = [e.q for e in f.etapas if e.q is not None]
    out.kpi += [_kpi("Q máximo", max(qs) if qs else None, note="de la etapa más selectiva"), _kpi("GBW necesario", needed, "Hz", "20·f_0·Q de la etapa que más pide")]
    if m.sobreimpulso_pct is not None and m.final:
        out.kpi += [_kpi("Sobreimpulso", (m.sobreimpulso_pct / 100).quantize(Decimal("1e-6")), "%", "al escalón")]
        if m.tiempo_asentamiento is not None:
            out.kpi.append(_kpi("Establecimiento", m.tiempo_asentamiento, "s", "al 2 %, aproximado"))
    band = [p.retardo_s for p in curve if out.mode == "paso_todo" and p.frecuencia <= f.fp or out.mode == "paso_bajo" and p.frecuencia <= f.fp or out.mode == "paso_banda" and f.fp <= p.frecuencia <= f.fp2]
    if band:
        out.kpi.append(_kpi("Retardo de grupo", f"{quantity(min(band), 's')} a {quantity(max(band), 's')}", note="en la banda de paso" if out.mode != "paso_todo" else "hasta f_0"))


def _judge(out: Design, d: dict, f, amp, R) -> None:
    rows = [("Diseño", None, None)]
    if f.etapas_serie:
        rows.append(("Con valores comerciales", f.etapas_serie, None))
    if amp:
        rows.append(("Con el op-amp real", None, amp))
    if f.etapas_serie and amp:
        rows.append(("Las dos cosas", f.etapas_serie, amp))
    for name, parts, real in rows:
        b = R.bandas(f, R.montado(f, parts, real), d["ap"], d["as"], Decimal(10) if real else None)
        out.meets.append({"name": name, "passband": quantity(b.paso.quantize(Decimal("1e-6")), "dB"), "peak": quantity(b.pico.quantize(Decimal("1e-6")), "dB"), "stopband": quantity(b.rechazo, "dB"), "ok": b.cumple})


def _stages(out: Design, f) -> None:
    for i, e in enumerate(f.etapas, start=1):
        sens = {s.componente: s for s in f.sensibilidades if s.etapa == i}
        bought = dict((n, v) for n, v, _u in f.etapas_serie[i - 1].componentes) if f.etapas_serie else {}
        heads = ["Pieza", "Valor", *(["Comercial", "Diferencia"] if bought else []), "S de f_0", "S de Q"]
        rows = []
        for name, value, unit in e.componentes:
            s = sens.get(name)
            shop = [quantity(bought[name], unit), quantity(bought[name] / value - 1, "%")] if bought else []
            rows.append([name, quantity(value, unit), *shop, quantity(s.s_w0, "") if s else "—", quantity(s.s_q, "") if s and s.s_q is not None else "—"])
        said = [f"f_0 = {quantity(e.f0, 'Hz')}"] + ([f"Q = {quantity(e.q, '')}"] if e.q is not None else []) + ([f"cero en {quantity(e.fz, 'Hz')}"] if e.fz else [])
        if bought:
            b = f.etapas_serie[i - 1]
            said.append(f"con valores comerciales, f_0 = {quantity(b.f0, 'Hz')}" + (f" y Q = {quantity(b.q, '')}" if b.q is not None else ""))
        out.stages.append({"title": f"Etapa {i} · {_TOPOLOGY.get(e.topologia, e.topologia)}", "note": " · ".join(said), "heads": heads, "rows": rows})


def _notes(out: Design, d: dict, f, amp) -> None:
    failed = {m["name"] for m in out.meets if not m["ok"]}
    if out.kind == "bessel" and out.mode != "paso_todo" and "Diseño" not in failed and d["ap"] < Decimal("3.01"):
        out.notes.append("Bessel deja 3 dB en el borde de paso, no la A_p que has puesto: se comprueba contra 3 dB.")
    if "Diseño" in failed:
        out.notes.append(f"Con orden {f.orden_prototipo} no se llega a lo pedido: sube el orden o déjalo vacío para que lo busque.")
    elif failed:
        out.notes.append(f"Montado se sale de lo pedido ({', '.join(sorted(failed)).lower()}). Sube la reserva, elige series más finas o un op-amp más rápido.")
    if amp:
        worst = max(20 * e.f0 * (e.q or Decimal(1)) for e in f.etapas)
        if d["gbw"] < worst:
            out.notes.append(f"El op-amp se queda corto: la regla 20·f_0·Q pide {quantity(worst, 'Hz')} de GBW y tiene {quantity(d['gbw'], 'Hz')}.")
    if abs(f.ajuste - 1) > Decimal("1e-9"):
        out.tips.append(f"Las etapas juntas amplifican: hace falta un atenuador de {quantity(f.ajuste, '')}, que se pone en la entrada." if f.ajuste < 1 else f"Las etapas juntas atenúan: hace falta una ganancia de {quantity(f.ajuste, '')}, que se pone en la entrada.")
    if d.get("spare") and out.kind != "bessel" and out.mode != "paso_todo":
        out.tips.append(f"Se ha diseñado para {quantity(f.ap_db, 'dB')} y {quantity(f.as_db, 'dB')}: la reserva es lo que se deja para que las piezas y el op-amp no saquen al circuito de lo pedido.")
    big = [n for e in (f.etapas_serie or f.etapas) for n, v, u in e.componentes if u == "Ω" and (v < 500 or v > Decimal("1e6"))]
    if big:
        out.notes.append("Hay resistencias de menos de 500 Ω o de más de 1 MΩ, difíciles para un op-amp corriente: cambia la C de partida.")


def _sentence(text: str) -> str:
    text = pretty(text)
    return text[:1].upper() + text[1:]


def _netlist(mode: str, f, parts: tuple) -> str:
    """La cascada con op-amps ideales, en el orden de la señal y con seis cifras: los valores comerciales salen exactos."""
    from academic_core.domain.circuits.circuits.filtros import circuito_etapa
    lines = [f"* {dict(MODES)[mode]} {dict(KINDS)[f.tipo]} de orden {f.orden}", "V1 in 0 AC 1"]
    count: dict[str, int] = {}
    entry = "in"
    if abs(f.ajuste - 1) > Decimal("1e-9"):
        entry = "s0"
        if f.ajuste < 1:
            lines += ["* Atenuador de entrada", f"R1 in a0 {float(10000 * (1 - f.ajuste)):.6g}", f"R2 a0 0 {float(10000 * f.ajuste):.6g}", "O1 a0 s0 s0"]
        else:
            lines += ["* Ganancia de entrada", "R1 a0 0 10000", f"R2 s0 a0 {float(10000 * (f.ajuste - 1)):.6g}", "O1 in a0 s0"]
        count |= {"R": 2, "O": 1}
    for i, stage in enumerate(parts, start=1):
        exit_ = "out" if i == len(parts) else f"s{i}"
        lines.append(f"* Etapa {i}: {_TOPOLOGY.get(stage.topologia, stage.topologia)}")
        for c in circuito_etapa(stage).components:
            if c.type == "V":
                continue
            count[c.type] = count.get(c.type, 0) + 1
            nodes = [{"in": entry, "out": exit_}.get(n, n if n == "0" else n.replace("e1", f"e{i}", 1)) for n in c.pins.values()]
            lines.append(" ".join([f"{c.type}{count[c.type]}", *nodes, *([f"{float(c.value.to_base()):.6g}"] if c.value is not None else [])]))
        entry = exit_
    return "\n".join(lines)


def compare(mode: str, texts: dict[str, str]) -> list[dict]:
    """Las cinco aproximaciones para lo mismo que se pide, con su orden mínimo y sin series ni op-amp real."""
    from academic_core.domain.circuits.circuits import filtros_respuesta as R
    rows = []
    for kind, name in KINDS:
        row = {"id": kind, "name": name, "order": "—", "stages": "", "q": "", "gbw": "", "stopband": "", "overshoot": "", "settling": "", "note": ""}
        try:
            d = _read(mode, texts | {"tipo": kind, "serie_r": "", "serie_c": "", "gbw": ""} | ({} if mode == "paso_todo" else {"n": ""}))
            if mode != "paso_todo":
                _in_order(mode, d)
            f = _design(mode, d)
            m = f.metricas
            qs = [e.q for e in f.etapas if e.q is not None]
            row |= {"order": str(f.orden), "stages": str(len(f.etapas)), "q": quantity(max(qs), "") if qs else "—", "gbw": quantity(max(20 * e.f0 * (e.q or Decimal(1)) for e in f.etapas), "Hz"),
                    "stopband": quantity(R.bandas(f).rechazo, "dB") if mode != "paso_todo" else "—", "overshoot": quantity((m.sobreimpulso_pct / 100).quantize(Decimal("1e-6")), "%") if m.sobreimpulso_pct is not None and m.final else "—",
                    "settling": quantity(m.tiempo_asentamiento, "s") if m.tiempo_asentamiento is not None and m.final else "—"}
        except (RigError, EntradaInvalida) as exc:
            row["note"] = pretty(str(exc))
        except (ValueError, ArithmeticError):
            row["note"] = "El motor no encuentra un filtro que se pueda montar"
        rows.append(row)
    return rows


@dataclass
class Batch:
    kpi: list[dict] = field(default_factory=list)
    band: list[Line] = field(default_factory=list)                        # entre qué curvas caen todas las unidades
    note: str = ""
    error: str = ""


def batch(mode: str, texts: dict[str, str], units: int = 200) -> Batch:
    """Una tirada con las tolerancias escritas y las piezas que se montarían, contra lo pedido."""
    from academic_core.domain.circuits.circuits import filtros_respuesta as R
    try:
        d = _read(mode, texts | {"gbw": ""})
        _in_order(mode, d)
        f = _design(mode, d)
        t = R.fabrica(f, f.etapas_serie or None, d["tol_r"], d["tol_c"], d["ap"], d["as"], units)
    except (RigError, EntradaInvalida) as exc:
        return Batch(error=pretty(str(exc)))
    except (ValueError, ArithmeticError):
        return Batch(error="Con estos datos el motor no encuentra un filtro que se pueda montar")
    xs = list(t.frecuencias)
    return Batch([_kpi("Cumplen", Decimal(t.cumplen) / t.unidades, "%", f"{t.cumplen} de {t.unidades} unidades"), _kpi("La peor en la banda de paso", t.paso, "dB"), _kpi("La peor en el rechazo", t.rechazo, "dB"), _kpi("El pico más alto", t.pico.quantize(Decimal("1e-6")), "dB", "sobre ganancia 1")],
                 [Line("Entre qué curvas caen", "spread", xs, [-a for a in t.menor]), Line("", "spread", xs, [-a for a in t.mayor])],
                 f"R al ±{quantity(d['tol_r'], '%')} y C al ±{quantity(d['tol_c'], '%')}, repartidas por igual en su margen y con op-amps ideales. Mismo sorteo cada vez.")


__all__ = ["ABOUT", "FIELDS", "KINDS", "MODES", "OPTIONS", "Batch", "Design", "Line", "batch", "compare", "design", "usual"]
