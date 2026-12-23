# SPDX-License-Identifier: MIT
"""La pantalla «Energía y tecnología»: un convertidor DC-DC con sus ondas, esfuerzos, pérdidas y lazo.

Los números son de ``circuits.convertidor_regimen``; aquí se leen los campos y se escriben los resultados."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_rig import RigError, number, positive, written
from academic_core.application.circuit_tools import _sentence
from academic_core.domain.circuits.circuits import convertidor_regimen as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero
from academic_core.domain.circuits.circuits.sintesis import valor_e
from academic_core.domain.circuits.math import DecimalComplex, decimal_pi, make_context
from academic_core.domain.circuits.math.logarithm import decimal_log10
from academic_core.domain.circuits.math.trig import decimal_atan2

KINDS = (("buck", "Reductor (buck)"), ("boost", "Elevador (boost)"), ("buckboost", "Reductor-elevador (buck-boost)"), ("cuk", "Ćuk"), ("sepic", "SEPIC"))
AIMS = (("vo", "V_o que se quiere"), ("d", "Ciclo de trabajo D"))
RECTIFIERS = (("diode", "Diodo"), ("sync", "MOSFET (síncrono)"))
PLOTS = (("current", "Corrientes"), ("voltage", "Tensiones"), ("ripple", "Rizado de salida"), ("gain", "V_o según D"), ("eff", "Rendimiento según la carga"), ("mag", "Lazo: ganancia"), ("phase", "Lazo: fase"))
#: (nombre, símbolo, unidad, nota, de partida). ``where``: main, second (Ćuk y SEPIC), loss, switch, design.
FIELDS = {
    "main": (("vg", "V_g", "V", "de entrada", "12"), ("vo", "V_o", "V", "en valor absoluto", "5"), ("d", "D", "", "entre 0 y 1", "0.5"), ("load", "Carga", "", "6 Ω, 2 A o 10 W", "2 A"),
             ("f", "f_s", "Hz", "de conmutación", "300 kHz"), ("l", "L", "H", "", "10u"), ("c", "C", "F", "de salida", "47u")),
    "second": (("l2", "L_2", "H", "la de salida", "47u"), ("c1", "C_1", "F", "el de paso", "10u")),
    "loss": (("ron", "R_DS(on)", "Ω", "del interruptor", "0"), ("vf", "V_F", "V", "del diodo", "0"), ("rd", "R_D", "Ω", "en serie con el diodo", "0"), ("rl", "R_L", "Ω", "de la bobina", "0"), ("esr", "ESR", "Ω", "del condensador", "0")),
    "switch": (("tr", "t_r", "s", "de subida", ""), ("tf", "t_f", "s", "de bajada", ""), ("qg", "Q_g", "C", "carga de puerta", ""), ("vgs", "V_GS", "V", "de la excitación", "10"), ("theta", "θ_JA", "K/W", "del interruptor", ""), ("ta", "T_a", "°C", "ambiente", "25")),
    "design": (("di", "ΔI_L", "%", "de la corriente media", "30"), ("dv", "ΔV_o", "%", "de la tensión de salida", "1")),
}
_ALL = {f[0]: f for rows in FIELDS.values() for f in rows}
USUAL = {k: f[4] for k, f in _ALL.items()} | {"top": "buck", "aim": "vo", "rect": "diode"}
_REAL = {"ron": "30m", "vf": "0.45", "rl": "20m", "esr": "5m", "tr": "10n", "tf": "10n", "qg": "12n", "vgs": "5", "theta": "50"}
EXAMPLES = (
    ("real", "De 12 V a 5 V y 2 A", _REAL),
    ("light", "El mismo, casi sin carga", _REAL | {"load": "50 mA"}),
    ("book", "Buck ideal, de libro", {"aim": "d", "d": "0.5", "load": "6 Ω", "f": "100k", "l": "47u", "c": "100u"}),
    ("sync", "Síncrono de 1,2 V y 10 A", {"vg": "5", "vo": "1.2", "load": "10 A", "f": "500k", "l": "560n", "c": "440u", "rect": "sync", "ron": "6m", "rd": "3m", "rl": "1.5m", "esr": "1m", "tr": "5n", "tf": "5n", "qg": "15n", "vgs": "5", "theta": "40"}),
    ("cell", "De una celda de litio a 12 V", {"top": "boost", "vg": "3.7", "vo": "12", "load": "0.5 A", "f": "400k", "l": "6.8u", "c": "47u", "ron": "20m", "vf": "0.4", "rl": "25m", "esr": "5m", "tr": "8n", "tf": "8n", "qg": "10n", "vgs": "5", "theta": "50"}),
    ("negative", "De 12 V a −15 V", {"top": "buckboost", "vo": "15", "load": "1 A", "f": "200k", "l": "33u", "c": "100u", "ron": "30m", "vf": "0.5", "rl": "30m", "esr": "10m"}),
    ("sepic", "SEPIC de 12 V a 12 V", {"top": "sepic", "vo": "12", "load": "1 A", "f": "200k", "l": "47u", "l2": "47u", "c1": "10u", "c": "100u"}),
)
#: Al cambiar de topología se cambia también lo que esta no admite.
SWITCHED = {"buck": {"vo": "5"}, "boost": {"vo": "24"}, "buckboost": {"vo": "15"}, "cuk": {"vo": "15"}, "sepic": {"vo": "15"}}


@dataclass
class Trace:
    """Una curva. ``role``: inductor, second, switch, diode, output, ideal, here, load, gain, phase."""

    name: str
    role: str
    x: list[Decimal]
    y: list[Decimal]


@dataclass
class Bench:
    kpi: list[dict] = field(default_factory=list)
    plots: dict[str, list[Trace]] = field(default_factory=dict)
    marks: dict[str, list[tuple[Decimal, Decimal, str]]] = field(default_factory=dict)
    stress: list[list[str]] = field(default_factory=list)                  # pieza, V máx., I pico, I media, I eficaz
    losses: list[dict] = field(default_factory=list)                       # {name, text, share, note}
    design: list[dict] = field(default_factory=list)                       # {name, value, note, field, write}
    model: list[dict] = field(default_factory=list)                        # G_vd(s) en números: {name, value, note}
    transfer: str = ""
    why: str = ""                                                          # por qué no hay lazo
    notes: list[str] = field(default_factory=list)
    checked: str = ""
    error: str = ""


def fields(texts: dict[str, str], where: str) -> list[tuple]:
    """Los campos que cuentan con lo elegido."""
    top, aim = texts["top"], texts["aim"]
    if top in ("cuk", "sepic") and where in ("loss", "switch") or top not in ("cuk", "sepic") and where == "second":
        return []
    skip = {"d" if aim == "vo" else "vo"} | ({"vf"} if texts["rect"] == "sync" else set())
    rename = {"rd": ("R_DS(on) del síncrono", "del que hace de diodo")} if texts["rect"] == "sync" else {}
    if top in ("cuk", "sepic"):
        rename = {"l": ("L_1", "la de entrada")}
    return [(n, rename.get(n, (s,))[0], u, rename.get(n, (s, note))[1], start) for n, s, u, note, start in FIELDS[where] if n not in skip]


_LOAD = re.compile(r"^(.*?)\s*(Ω|ohm(?:s|ios)?|A|W)?$", re.I)


def _zero(t: dict[str, str], name: str) -> Decimal:
    value = number(t[name], _ALL[name][1]) if t[name].strip() else Decimal(0)
    if value < 0:
        raise RigError(f"{_ALL[name][1]} no puede ser negativa")
    return value


def _load(t: dict[str, str]) -> Decimal:
    """La carga en ohmios. En amperios o vatios hace falta saber V_o."""
    m = _LOAD.match(t["load"].strip())
    unit = (m[2] or "Ω").upper()
    value = positive(m[1], "La carga")
    if unit not in ("A", "W"):
        return value
    if t["aim"] == "d":
        raise RigError("Con el ciclo fijo todavía no se sabe V_o: escribe la carga en Ω")
    vo = positive(t["vo"], "V_o")
    return vo / value if unit == "A" else vo * vo / value


def converter(t: dict[str, str]) -> R.Convertidor:
    main = {n: positive(t[n], _ALL[n][1]) for n in ("vg", "f", "l", "c")}
    two = t["top"] in ("cuk", "sepic")
    extra = {n: positive(t[n], _ALL[n][1]) for n in ("l2", "c1")} if two else {n: _zero(t, n) for n in ("ron", "rd", "rl", "esr")}
    sync = t["rect"] == "sync" and not two
    if not two and not sync:
        extra["vf"] = _zero(t, "vf")
    return R.Convertidor(t["top"], r=_load(t), sincrono=sync, **main, **extra)


def study(texts: dict[str, str]) -> Bench:
    out = Bench()
    try:
        with con_precision():
            _fill(out, USUAL | {k: v for k, v in texts.items() if v})
    except (RigError, EntradaInvalida) as exc:
        text = _sentence(str(exc))
        return Bench(error=text[:1].upper() + text[1:])
    except ArithmeticError:
        return Bench(error="Con estos datos el cálculo se sale de lo que se puede representar: revisa los exponentes")
    return out


# --------------------------------------------------------------------------- el estudio

@dataclass
class _Switching:
    """Lo que se pierde al conmutar: solape de tensión y corriente, y carga de la puerta."""

    tr: Decimal
    tf: Decimal
    gate: Decimal                 # por ciclo

    def lost(self, v: Decimal, on: Decimal, off: Decimal, f: Decimal) -> Decimal:
        return v * (max(on, Decimal(0)) * self.tr + off * self.tf) * f / 2 + self.gate * f


def _fill(out: Bench, t: dict[str, str]) -> None:
    cv = converter(t)
    if t["aim"] == "d":
        d = number(t["d"].replace("%", ""), "D") / (100 if "%" in t["d"] else 1)
        if not 0 < d < 1:
            raise RigError("D va entre 0 y 1")
    else:
        d = R.ciclo_para(cv, positive(t["vo"], "V_o"))
    g = R.regimen(cv, d)
    if g.descuadre > Decimal("1e-6"):
        raise RigError("El balance de energía no cuadra: no se da resultado")
    two = cv.top not in R.DOS_ESTADOS
    sw = None if two else _Switching(_zero(t, "tr"), _zero(t, "tf"), _zero(t, "qg") * _zero(t, "vgs"))
    vo, io = g.medias["vo"], g.medias["vo"] / cv.r
    _losses(out, cv, g, sw, t)
    _kpis(out, cv, g, sw, vo, io, t)
    _stress(out, cv, g)
    _design(out, cv, g, t, vo, io)
    _waves(out, cv, g)
    _gain(out, cv, d, vo)
    if not two:
        _efficiency(out, cv, sw, vo, io)
        _loop(out, cv, g, d)
    else:
        out.why = "El motor tiene el modelo de pequeña señal de buck, boost y buck-boost, no el de estas dos."
    _notes(out, cv, g, d)
    lost = any(x > 0 for x in (cv.rl, cv.ron, cv.vf, cv.rd, cv.esr))
    out.checked = "Ondas de la solución periódica exacta del circuito conmutado. " + ("Lo que entra, menos lo que sale, menos lo que disipa cada pieza en conducción" if lost else "Lo que entra menos lo que sale") + f" da cero, con un resto de {numero(g.descuadre * 100, 2)} %."


def _all_lost(cv, g, sw: _Switching | None) -> Decimal:
    return sum(g.perdidas.values(), Decimal(0)) + (sw.lost(g.v_corte, g.i_encender, g.i_apagar, cv.f) if sw else 0)


def _losses(out: Bench, cv, g, sw, t) -> None:
    if not sw:
        return
    names = {"bobina": ("Bobina", "R_L·I²"), "interruptor": ("Interruptor, conduciendo", "R_DS(on)·I²"), "diodo": ("Rectificador síncrono", "R·I²") if cv.sincrono else ("Diodo", "V_F·I media + R_D·I²"), "condensador": ("Condensador", "ESR·I²")}
    rows = [(*names[k], v) for k, v in g.perdidas.items()]
    gate = sw.gate * cv.f
    rows += [("Interruptor, conmutando", "½·V·I·(t_r + t_f)·f", sw.lost(g.v_corte, g.i_encender, g.i_apagar, cv.f) - gate), ("Puerta", "Q_g·V_GS·f", gate)]
    total = sum((r[2] for r in rows), Decimal(0))
    if total > 0:
        out.losses = [{"name": n, "note": how, "text": magnitud(v, "W"), "share": float(v / total)} for n, how, v in sorted(rows, key=lambda r: -r[2]) if v > 0]


def _kpis(out: Bench, cv, g, sw, vo, io, t) -> None:
    lost = _all_lost(cv, g, sw)
    lo, hi = g.picos["iL"]
    vlo, vhi = g.picos["vo"]
    kc = R.k_critica(cv.top, g.d)
    minus = cv.top in ("buckboost", "cuk")
    out.kpi = [
        {"name": "V_o", "value": magnitud(vo, "V"), "note": "negativa respecto a masa" if minus else "media"},
        {"name": "D", "value": numero(g.d), "note": f"cerrado {magnitud(g.d / cv.f, 's')} por ciclo"},
        {"name": "Conducción", "value": "continua" if g.modo == "CCM" else "discontinua", "note": "el síncrono deja pasar corriente al revés" if cv.sincrono and lo < 0 else f"{g.modo}: K = {numero(cv.k, 3)}, límite {numero(kc, 3)}"},
        {"name": "I_o", "value": magnitud(io, "A"), "note": f"{magnitud(g.p_salida, 'W')} a la carga"},
        {"name": "Rizado de i_L", "value": magnitud(hi - lo, "A"), "note": f"de {magnitud(lo, 'A')} a {magnitud(hi, 'A')}"},
        {"name": "Rizado de V_o", "value": magnitud(vhi - vlo, "V"), "note": f"pico a pico; {numero((vhi - vlo) / vo * 100, 3)} %"},
    ]
    if lost > 0:
        out.kpi.append({"name": "Rendimiento", "value": f"{numero(g.p_salida / (g.p_salida + lost) * 100)} %", "note": f"se pierden {magnitud(lost, 'W')}"})
    if sw and t["theta"].strip():
        own = g.perdidas["interruptor"] + sw.lost(g.v_corte, g.i_encender, g.i_apagar, cv.f) - sw.gate * cv.f
        tj = number(t["ta"], "T_a") + positive(t["theta"], "θ_JA") * own
        out.kpi.append({"name": "Unión del interruptor", "value": f"{numero(tj)} °C", "note": f"disipa {magnitud(own, 'W')}"})
        if tj > 125:
            out.notes.append(f"La unión del interruptor llega a {numero(tj, 3)} °C. Casi todos los MOSFET de silicio admiten 150 o 175 °C como mucho, y su resistencia sube con la temperatura: aquí se ha contado fija.")


def _stress(out: Bench, cv, g) -> None:
    """Lo que tiene que aguantar cada pieza: con esto se elige en el catálogo."""
    def row(name: str, volts: Decimal, wave: str) -> list[str]:
        peak = max(map(abs, g.picos[wave]))
        return [name, magnitud(volts, "V"), magnitud(peak, "A"), magnitud(g.medias[wave], "A"), magnitud(g.eficaces[wave], "A")]
    vq = g.picos["vQ"][1]
    top_v, vo = cv.top, g.picos["vo"][1]
    # lo que ve el diodo con el interruptor cerrado
    back = {"buck": cv.vg, "boost": vo, "buckboost": cv.vg + vo}.get(top_v, vq)
    vl = max(map(abs, g.picos["vL"]))
    out.stress = [row("Interruptor", vq, "iQ"), row("Síncrono" if cv.sincrono else "Diodo", back, "iD"), row("Bobina" if "iL2" not in g.medias else "Bobina L_1", vl, "iL")]
    if "iL2" in g.medias:
        out.stress.append(row("Bobina L_2", vl, "iL2"))
    out.stress.append([*row("Condensador de salida", vo, "iC")[:3], "0", magnitud(g.eficaces["iC"], "A")])
    ripple = max(Decimal(0), g.eficaces["iG"] ** 2 - g.medias["iG"] ** 2).sqrt()
    away = max(abs(x - g.medias["iG"]) for x in g.picos["iG"])
    out.stress.append(["Condensador de entrada", magnitud(cv.vg, "V"), magnitud(away, "A"), "0", magnitud(ripple, "A")])


def _above(value: Decimal, series: str = "E12") -> Decimal:
    """El valor comercial igual o mayor."""
    for k in range(60):
        got = valor_e(Fraction(value) * (100 + k) / 100, series)
        if got >= Fraction(value) * 999 / 1000:
            return Decimal(got.numerator) / Decimal(got.denominator)
    return value


def _design(out: Bench, cv, g, t, vo, io) -> None:
    share, sag = positive(t["di"].replace("%", ""), "ΔI_L") / 100, positive(t["dv"].replace("%", ""), "ΔV_o") / 100
    top = cv.top
    m = vo / cv.vg
    d = {"buck": m, "boost": 1 - 1 / m if m > 1 else None}.get(top, m / (1 + m))
    if d is None or not 0 < d < 1:
        return
    drive = cv.vg - vo if top == "buck" else cv.vg
    mean = {"buck": io, "cuk": io * m, "sepic": io * m}.get(top, io / (1 - d))

    def row(name: str, value: Decimal, unit: str, note: str, goes: str = "", up: bool = True) -> None:
        near = _above(value) if goes else value
        out.design.append({"name": name, "value": magnitud(value, unit), "note": note, "field": goes, "write": written(near) if goes else "", "said": f"Usar {magnitud(near, unit)}" if goes else ""})
    row("L", drive * d / (cv.f * share * mean), "H", f"para un rizado del {numero(share * 100, 3)} % de {magnitud(mean, 'A')}", "l")
    if top in R.DOS_ESTADOS:
        row("L crítica", R.k_critica(top, d) * cv.r / (2 * cv.f), "H", "con menos, la corriente se anula en cada ciclo (sin contar pérdidas)")
        i_limit = drive * d / (2 * cv.f * cv.l) * (1 if top == "buck" else 1 - d)
        row("I_o límite", i_limit, "A", "con la L de ahora, por debajo pasa a conducción discontinua")
    else:
        row("L_2", drive * d / (cv.f * share * io), "H", f"para el mismo rizado en la bobina de salida, sobre {magnitud(io, 'A')}", "l2")
    lo, hi = g.picos["iC"]
    allowed = sag * vo
    if top in ("buck", "cuk"):
        swing = g.picos["iL2"][1] - g.picos["iL2"][0] if top == "cuk" else hi - lo
        need = swing / (8 * cv.f * allowed)
        if g.modo == "DCM":
            need = _cap_swing(g) / allowed
    else:
        need = _cap_swing(g) / allowed
    row("C de salida", need, "F", f"para {magnitud(allowed, 'V')} de rizado, si no tuviera ESR", "c")
    row("ESR máxima", allowed / (hi - lo), "Ω", f"si todo ese rizado fuera de la ESR: la corriente del condensador salta {magnitud(hi - lo, 'A')}")


def _cap_swing(g) -> Decimal:
    """La carga que entra y sale del condensador en un ciclo, con sus ondas."""
    ts, ys = g.ondas["t"], g.ondas["iC"]
    q = low = high = Decimal(0)
    for k in range(1, len(ts)):
        q += (ts[k] - ts[k - 1]) * (ys[k] + ys[k - 1]) / 2
        low, high = min(low, q), max(high, q)
    return high - low


def _waves(out: Bench, cv, g) -> None:
    ts, period = g.ondas["t"], 1 / cv.f

    def two(name: str) -> tuple[list, list]:
        ys = g.ondas[name]
        return [*ts, *(x + period for x in ts)], [*ys, *ys]
    both = "iL2" in g.ondas
    out.plots["current"] = [Trace("i_L1" if both else "i_L", "inductor", *two("iL")), *([Trace("i_L2", "second", *two("iL2"))] if both else []), Trace("interruptor", "switch", *two("iQ")), Trace("síncrono" if cv.sincrono else "diodo", "diode", *two("iD"))]
    out.plots["voltage"] = [Trace("v_L1" if both else "v_L", "inductor", *two("vL")), Trace("interruptor", "switch", *two("vQ"))]
    out.plots["ripple"] = [Trace("v_o", "output", *two("vo"))]


def _gain(out: Bench, cv, d, vo) -> None:
    top = 95 if cv.top == "buck" else 85
    xs = [Decimal(k) / 100 for k in range(3, top + 1, 2)]
    out.plots["gain"] = [Trace("sin pérdidas, continua", "ideal", xs, [R.ganancia(cv.top, x, Decimal(10) ** 9)[0] * cv.vg for x in xs])]
    if not cv.sincrono and any(cv.k < R.k_critica(cv.top, x) for x in xs):
        out.plots["gain"].append(Trace("sin pérdidas, con esta carga", "load", xs, [R.ganancia(cv.top, x, cv.k)[0] * cv.vg for x in xs]))
    if cv.top in R.DOS_ESTADOS and any((cv.rl, cv.ron, cv.vf, cv.rd)):
        # solo donde conduce siempre: en discontinua el promediado no vale
        good = [x for x in xs if cv.sincrono or cv.k >= R.k_critica(cv.top, x)]
        if len(good) > 1:
            out.plots["gain"].append(Trace("con pérdidas, continua", "here", good, [max(Decimal(0), R.ganancia_con_perdidas(cv, x) * cv.vg) for x in good]))
    out.marks["gain"] = [(d, vo, "aquí")]


def _efficiency(out: Bench, cv, sw, vo, io) -> None:
    if not any((cv.rl, cv.ron, cv.vf, cv.rd, cv.esr, sw.tr, sw.tf, sw.gate)):
        return
    off = {"buck": cv.vg, "boost": vo, "buckboost": cv.vg + vo}[cv.top] + cv.vf

    def share(load: Decimal) -> Decimal:
        p = R.carga(cv, vo, load)
        return 100 * vo * load / (vo * load + sum(p.perdidas.values(), Decimal(0)) + sw.lost(off, p.i_encender, p.i_apagar, cv.f))
    xs, ys = [], []
    for k in range(41):
        load = io * Decimal(2) * Decimal(10) ** (Decimal(k - 40) / 20)         # dos décadas, hasta el doble de la carga
        try:
            ys.append(share(load))
        except EntradaInvalida:                                                # las caídas se comen la entrada
            break
        xs.append(load)
    if xs and xs[-1] > io:
        out.plots["eff"] = [Trace("rendimiento", "here", xs, ys)]
        out.marks["eff"] = [(io, share(io), "esta carga")]


def _loop(out: Bench, cv, g, d) -> None:
    if g.modo == "DCM":
        out.why = "En conducción discontinua la bobina deja de contar y la planta es otra, de un solo polo: el motor solo tiene la de conducción continua."
        return
    s = R.pequena_senal(cv, d)
    ctx = make_context()
    tau = 2 * decimal_pi(ctx)
    zeros = s.ceros()
    out.model = [
        {"name": "G_vd(0)", "value": magnitud(s.continua, "V"), "note": "lo que sube V_o por cada unidad de D"},
        {"name": "f_0", "value": magnitud(s.w0 / tau, "Hz"), "note": "del par de polos L-C"},
        {"name": "Q", "value": numero(s.q), "note": f"pico de {numero(20 * decimal_log10(s.q, ctx), 3)} dB" if s.q > 1 else "sin pico apreciable"},
        *({"name": "Cero de la ESR" if z < 0 else "Cero en el semiplano derecho", "value": magnitud(abs(z) / tau, "Hz"), "note": "adelanta la fase" if z < 0 else "retrasa la fase: el cruce, bastante por debajo"} for z in zeros),
    ]

    def coefficient(x: Decimal) -> str:
        return f"{x:+.7g}".replace("E", "e").replace("e+", "e")
    n0, d0 = s.num[0], s.den[0]
    top = "".join(f"{coefficient(c / n0)}*{p}" for c, p in ((s.num[1], "s"), (s.num[2], "s^2")) if abs(c / n0) * s.w0 > Decimal("1e-25"))
    head = f"{s.continua:.7g}".replace("E", "e").replace("e+", "e")
    out.transfer = f"{head}{f'*(1{top})' if top else ''}/(1{coefficient(s.den[1] / d0)}*s{coefficient(1 / d0)}*s^2)"
    # de una década por debajo del par de polos a media frecuencia de conmutación, donde el promediado deja de valer
    first, last = decimal_log10(s.w0 / tau / 20, ctx), decimal_log10(cv.f / 2, ctx)
    if last <= first:
        return
    fs = [Decimal(10) ** (first + (last - first) * k / 160) for k in range(161)]
    db, deg, before = [], [], None
    for f in fs:
        w = tau * f
        num, den = DecimalComplex(s.num[0] - s.num[2] * w * w, s.num[1] * w), DecimalComplex(s.den[0] - w * w, s.den[1] * w)
        z = num / den
        db.append(20 * decimal_log10(z.modulus(), ctx))
        a = decimal_atan2(z.im, z.re, ctx) * 360 / tau
        while before is not None and a - before > 180:
            a -= 360
        while before is not None and a - before < -180:
            a += 360
        deg.append(a)
        before = a
    out.plots["mag"], out.plots["phase"] = [Trace("|G_vd|", "gain", fs, db)], [Trace("fase de G_vd", "phase", fs, deg)]


def _notes(out: Bench, cv, g, d) -> None:
    lo, _hi = g.picos["iL"]
    right = [z for z in (R.pequena_senal(cv, d).ceros() if cv.top in R.DOS_ESTADOS and g.modo == "CCM" else []) if z > 0]
    if right:
        fz = right[0] / (2 * decimal_pi(make_context()))
        out.notes.append(f"Al subir D, V_o primero baja: hay un cero en el semiplano derecho a {magnitud(fz, 'Hz', 3)}. Se suele cruzar el lazo a un tercio o un quinto de esa frecuencia como mucho.")
    if g.modo == "CCM" and d > Decimal("0.5") and cv.top in R.DOS_ESTADOS:
        rise = abs(g.ondas["vL"][0]) / cv.l
        fall = abs(g.picos["vL"][0]) / cv.l
        out.notes.append(f"Con D por encima de 0,5, el control por corriente de pico oscila a la mitad de f_s si no se le añade una rampa: hacen falta al menos {numero((fall - rise) / 2 / 10 ** 6, 3)} A/µs." if fall > rise else "Con D por encima de 0,5, el control por corriente de pico necesita una rampa de compensación.")
    if d < Decimal("0.1") or d > Decimal("0.9"):
        out.notes.append(f"Con D = {numero(d, 3)} el interruptor está {'cerrado' if d < Decimal('0.1') else 'abierto'} solo {magnitud(min(d, 1 - d) / cv.f, 's', 3)} por ciclo. Muchos controladores no bajan de 50 a 100 ns.")
    if cv.sincrono and lo < 0:
        out.notes.append("La corriente de la bobina se hace negativa parte del ciclo: el síncrono devuelve energía a la entrada. Con poca carga se apaga para no perder rendimiento, y entonces se comporta como con diodo.")
    if cv.k < R.k_critica(cv.top, d) and cv.top in ("boost", "buckboost") and not cv.sincrono:
        out.notes.append("En conducción discontinua V_o depende de la carga: sin lazo cerrado, si la carga se desconecta la tensión sube sin límite.")


def usable(texts: dict[str, str]) -> dict[str, str]:
    return USUAL | {k: v for k, v in texts.items() if v}


__all__ = ["AIMS", "Bench", "EXAMPLES", "FIELDS", "KINDS", "PLOTS", "RECTIFIERS", "SWITCHED", "Trace", "USUAL", "converter", "fields", "study", "usable"]
