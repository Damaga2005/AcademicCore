# SPDX-License-Identifier: MIT
"""El banco de Dispositivos: familia de curvas, recta de carga y punto de trabajo de un BJT, un diodo, un MOSFET o un
JFET, y las bandas de una unión PN.

El punto de trabajo lo dan las calculadoras del motor y las curvas su trazador, por separado: ``checks`` dice si los dos
coinciden. Aquí solo se eligen los escalones de la familia y se dibuja la recta de carga."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal

from academic_core.application.circuit_desk import pretty
from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.application.circuit_tools import quantity
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

MODES = (("bjt", "BJT · punto Q"), ("diode", "Diodo · recta de carga"), ("mos", "MOSFET · punto Q"), ("jfet", "JFET · punto Q"), ("bands", "Unión PN · bandas"))

#: Por modo: (dato, símbolo, unidad, qué es, valor de partida). Vacío: se puede dejar sin poner.
FIELDS: dict[str, tuple[tuple[str, str, str, str, str], ...]] = {
    "bjt": (("vcc", "V_CC", "V", "alimentación", "12"), ("r1", "R_1", "Ω", "divisor, a la alimentación", "47k"), ("r2", "R_2", "Ω", "divisor, a masa", "10k"), ("rc", "R_C", "Ω", "colector", "2.2k"),
            ("re", "R_E", "Ω", "emisor", "1k"), ("beta", "β", "", "ganancia de corriente", "100"), ("rl", "R_L", "Ω", "carga acoplada, para la recta de señal", ""), ("pmax", "P_máx", "W", "para la hipérbola de potencia", "")),
    "diode": (("vs", "V_S", "V", "fuente", "5"), ("r", "R", "Ω", "en serie", "1k"), ("is", "I_S", "A", "corriente de saturación", "1e-14"), ("n", "n", "", "factor de idealidad", "1")),
    "mos": (("vdd", "V_DD", "V", "alimentación", "12"), ("rg1", "R_G1", "Ω", "divisor, a la alimentación", "1M"), ("rg2", "R_G2", "Ω", "divisor, a masa", "470k"), ("rd", "R_D", "Ω", "drenador", "2.2k"),
            ("rs", "R_S", "Ω", "fuente", ""), ("k", "K", "A/V²", "I_D = K·(V_GS − V_T)²", "0.5m"), ("vt", "V_T", "V", "umbral", "1.5"), ("pmax", "P_máx", "W", "para la hipérbola de potencia", "")),
    "jfet": (("vdd", "V_DD", "V", "alimentación", "15"), ("rd", "R_D", "Ω", "drenador", "2.2k"), ("rs", "R_S", "Ω", "fuente: da la polarización", "1k"), ("idss", "I_DSS", "A", "corriente con V_GS = 0", "10m"),
             ("vp", "|V_P|", "V", "estrangulamiento", "4")),
    "bands": (("na", "N_A", "cm⁻³", "aceptores del lado p", "1e17"), ("nd", "N_D", "cm⁻³", "donadores del lado n", "1e16"), ("v", "V", "V", "tensión aplicada, positiva en directa", "0"), ("t", "T", "K", "temperatura", "300")),
}
ABOUT = {
    "bjt": "Emisor común con divisor en la base, V_BE = 0,7 V. La familia es de Ebers-Moll, sin efecto Early.",
    "diode": "Fuente, resistencia y diodo a masa. V_T = 25,85 mV.",
    "mos": "nMOS con divisor de puerta. Saturación: I_D = K·(V_GS − V_T)², con K = µC_ox·W/2L; sin modulación del canal ni efecto cuerpo.",
    "jfet": "JFET de canal n autopolarizado, con la puerta a masa. Saturación: I_D = I_DSS·(1 − V_GS/V_P)².",
    "bands": "Unión abrupta de silicio en la aproximación de vaciamiento. Cero de energía: el pseudonivel de los huecos en el lado p.",
}


@dataclass
class Line:
    """Una curva. ``role``: here (la del punto Q), family, load, signal, limit o el nombre de una banda."""

    name: str
    role: str
    x: list[float]
    y: list[float]


@dataclass
class Bench:
    mode: str
    lines: list[Line] = field(default_factory=list)
    marks: list[tuple[float, float, str]] = field(default_factory=list)
    axes: tuple[str, str, str, str] = ("", "", "", "")            # x, su unidad, y, la suya
    top: float = 0                                                # hasta dónde se dibuja el eje y (0: lo que pidan las curvas)
    kpi: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: str = ""                                              # vacío: no se ha podido comprobar
    error: str = ""


def usual(mode: str) -> dict[str, str]:
    return {f[0]: f[4] for f in FIELDS[mode]}


def bench(mode: str, texts: dict[str, str]) -> Bench:
    given = usual(mode) | {k: str(v).strip() for k, v in texts.items()}
    try:
        for name, symbol, _unit, _note, start in FIELDS[mode]:
            if start and not given[name]:
                raise RigError(f"Falta {symbol}")
        return _MODES[mode](given)
    except (RigError, EntradaInvalida) as exc:
        return Bench(mode, error=pretty(str(exc)))
    except ArithmeticError:
        return Bench(mode, error="Con estos valores no hay punto de trabajo: alguno se sale de rango")


def _calc(tool: str, **given) -> dict:
    from academic_core.domain.circuits.circuits.resolutor import calcular
    found = calcular(f"CI-CALC-{tool}", **{k: str(v) for k, v in given.items()})
    if found.sello.veredicto != "verificado":
        raise EntradaInvalida(f"El motor no da por bueno el punto de trabajo: {found.sello.detalle}")
    return found.valor


def _numbers(mode: str, given: dict, *zero: str) -> dict[str, Decimal]:
    """Los datos como números. Los de ``zero`` pueden ser cero; los vacíos no están."""
    out = {}
    for name, symbol, _unit, _note, _start in FIELDS[mode]:
        if given[name]:
            v = out[name] = number(given[name], symbol) if name in zero else positive(given[name], symbol)
            if v < 0:
                raise RigError(f"{symbol} no puede ser negativa")
    return out


def _kpi(name: str, value, unit: str = "", note: str = "") -> dict:
    return {"name": name, "value": quantity(value, unit), "note": note}


def _line(name: str, role: str, points) -> Line:
    return Line(name, role, [float(x) for x, _y in points], [float(y) for _x, y in points])


def _steps(here: Decimal) -> list[Decimal]:
    """La curva del punto de trabajo, dos por debajo y dos por encima."""
    return [here * Decimal(k) for k in ("0.5", "0.75", "1", "1.25", "1.5")]


def _straight(v0: Decimal, i0: Decimal) -> list[tuple[Decimal, Decimal]]:
    return [(Decimal(0), i0), (v0, Decimal(0))]


def _limit(p: Decimal | None, top_v: Decimal, top_i: Decimal) -> list[Line]:
    if p is None:
        return []
    start = p / top_i
    if start >= top_v:                                     # la hipérbola queda fuera de lo que se dibuja
        return []
    points = [(v, p / v) for v in (start * (top_v / start) ** (Decimal(k) / 40) for k in range(41))]
    return [_line(f"P = {quantity(p, 'W')}", "limit", points)]


def _power(b: Bench, p: Decimal, limit: Decimal | None) -> None:
    b.kpi.append(_kpi("P", p, "W", "en el transistor"))
    if limit is not None and p > limit:
        b.notes.append(f"El transistor disipa {quantity(p, 'W')}, más que P_máx = {quantity(limit, 'W')}: el punto está por encima de la hipérbola.")


def _near(a: Decimal, b: Decimal, error: str = "0.01") -> bool:
    return abs(a - b) <= Decimal(error) * max(abs(a), abs(b))


def _at(points, x: Decimal) -> Decimal:
    """La curva trazada en ``x``, entre sus dos puntos vecinos."""
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return Decimal("NaN")


# --------------------------------------------------------------------------- BJT

def _bjt(given: dict) -> Bench:
    from academic_core.domain.circuits.circuits.trazador import traza_bjt
    d = _numbers("bjt", given, "re")
    q = _calc("bjt-q", vcc=d["vcc"], r1=d["r1"], r2=d["r2"], rc=d["rc"], re=d["re"], beta=d["beta"])
    ic, vce, vcc = q["IC"], q["VCE"], d["vcc"]
    cut = vcc / (d["rc"] + d["re"] * (d["beta"] + 1) / d["beta"])
    b = Bench("bjt", axes=("V_CE", "V", "I_C", "A"), top=float(cut) * 1.05)
    ib = q["IE"] - ic if ic > 0 else Decimal(0)
    seen = {}
    for step in _steps(ib if ib > 0 else cut / d["beta"] / 2):
        # la rodilla, fina; el resto es una recta y le bastan sus extremos
        runs = [traza_bjt("NPN", "1e-14", d["beta"], "1", "1", "1", "0.02585", top, [step], n) for top, n in ((min(Decimal(1), vcc / 2), 21), (vcc, 3))]
        if any(r.status != "SOLVED" for r in runs):
            raise EntradaInvalida("El trazador del motor no da por buenas las curvas")
        points = [*runs[0].curvas[0].puntos, *(p for p in runs[1].curvas[0].puntos if p[0] > runs[0].curvas[0].puntos[-1][0])]
        here = ib > 0 and step == ib
        seen[step] = points
        b.lines.append(_line(f"I_B = {quantity(step, 'A')}", "here" if here else "family", points))
    b.lines.append(_line("recta de carga", "load", _straight(vcc, cut)))
    region = q["region"]
    b.kpi = [_kpi("I_C", ic, "A"), _kpi("V_CE", vce, "V", region), _kpi("V_B", q["VB"], "V"), _kpi("I_B", ib, "A")]
    if region == "activa":
        m = _calc("bjt-modelos", ic=ic, beta=d["beta"])
        load = d.get("rl")
        s = _calc("margen-bjt", icq=ic, vceq=vce, rc=d["rc"], vcesat="0.2", rl=load or "1e12")          # sin carga: circuito abierto
        b.kpi += [_kpi("g_m", m["gm"], "S", "I_C/V_T"), _kpi("r_π", m["r_pi"], "Ω", "β/g_m"),
                  _kpi("Salida máxima", s["Vo_pico"], "V", f"de pico, con R_E desacoplada; limita {'el corte' if s['limita'] == 'corte' else 'la saturación'}")]
        if load or d["re"]:
            b.lines.append(_line("recta de señal", "signal", [(Decimal(0), ic + vce / s["R_ac"]), (s["V_corte"], Decimal(0))]))
        ok = _near(_at(seen[ib], vce), ic)
        b.checks = "el punto Q cae sobre la curva trazada con Ebers-Moll" if ok else ""
    elif region == "corte":
        b.notes.append("El transistor está cortado: la base no llega a 0,7 V por encima del emisor.")
        b.checks = "el divisor no llega a poner la base en conducción"
    else:
        b.notes.append("El transistor está saturado: la recta de carga corta a la curva en la rodilla. Para amplificar, baja R_C o la corriente de base.")
        b.checks = "con V_CE = 0,2 V la corriente de colector es menor que β·I_B" if ic < d["beta"] * ib else ""
    _power(b, vce * ic, d.get("pmax"))
    b.lines += _limit(d.get("pmax"), vcc, cut * Decimal("1.05"))
    b.marks = [(float(vce), float(ic), f"Q: {quantity(vce, 'V')} · {quantity(ic, 'A')}")]
    return b


# --------------------------------------------------------------------------- diodo

def _diode(given: dict) -> Bench:
    from academic_core.domain.circuits.circuits.trazador import traza_diodo
    d = _numbers("diode", given)
    q = _calc("diodo", is_=d["is"], n=d["n"], vcc=d["vs"], r=d["r"])
    vd, i = q["Q_Vd"], q["Q_Id"]
    m = _calc("linealizacion", modelo="diodo", iq=i, n=d["n"])
    most = min(d["vs"], (vd * Decimal("1.5")).quantize(Decimal("0.1"), ROUND_CEILING))
    # el trazador reparte los puntos por igual: hasta un poco más allá de Q, que es donde sube
    far = min(most, vd + 3 * d["n"] * Decimal("0.02585"))
    t = traza_diodo(d["is"], d["n"], "0.02585", "0", far, 121)
    if t.status != "SOLVED":
        raise EntradaInvalida("El trazador del motor no da por buena la curva")
    points, top = t.curvas[0].puntos, max(d["vs"] / d["r"], i) * Decimal("1.2")
    b = Bench("diode", axes=("V_D", "V", "I_D", "A"), top=float(top))
    b.lines = [_line("diodo (Shockley)", "here", [p for p in points if p[1] <= top * 2]),
               _line("recta de carga", "load", [(Decimal(0), d["vs"] / d["r"]), (most, (d["vs"] - most) / d["r"])])]
    b.kpi = [_kpi("V_D", vd, "V"), _kpi("I_D", i, "A"), _kpi("r_d", m["r"], "Ω", "n·V_T/I_D"), _kpi("P", vd * i, "W", "en el diodo"),
             _kpi("Señal pequeña", m["margen_pos"], "V", "hasta un 5 % de error al alza")]
    b.checks = "la curva trazada pasa por el punto Q" if _near(_at(points, vd), i, "0.03") else ""
    b.marks = [(float(vd), float(i), f"Q: {quantity(vd, 'V')} · {quantity(i, 'A')}")]
    return b


# --------------------------------------------------------------------------- MOSFET y JFET

def _mos(given: dict) -> Bench:
    d = _numbers("mos", given, "rs")
    rs = d.get("rs") or Decimal(0)
    try:
        q = _calc("mos-q-rs", vdd=d["vdd"], rg1=d["rg1"], rg2=d["rg2"], rd=d["rd"], rs=rs, k=d["k"], vt=d["vt"]) if rs else \
            _calc("mos-q", vcc=d["vdd"], r1=d["rg1"], r2=d["rg2"], rd=d["rd"], k=d["k"], vth=d["vt"])
    except EntradaInvalida as exc:
        if "cortado" not in str(exc):
            raise
        q = _calc("mos-q", vcc=d["vdd"], r1=d["rg1"], r2=d["rg2"], rd=d["rd"], k=d["k"], vth=d["vt"])  # sin corriente, R_S no cuenta
    b = _field_effect("mos", d, q, q.get("VGS", q["VG"]), d["vt"], d["k"], d["rd"] + rs, d["vdd"])
    b.kpi.insert(3, _kpi("V_G", q["VG"], "V"))
    if q["region"] == "corte":
        b.notes.append("El transistor está cortado: V_GS no llega al umbral.")
    elif q["region"] != "saturación":
        b.notes.append("El transistor está en tríodo: se comporta como una resistencia. Para amplificar, baja R_D o V_GS.")
    return b


def _jfet(given: dict) -> Bench:
    d = _numbers("jfet", given)
    q = _calc("jfet", idss=d["idss"], vp=d["vp"], rs=d["rs"], rd=d["rd"], vcc=d["vdd"])
    b = _field_effect("jfet", d, q, q["VGS"], -d["vp"], d["idss"] / d["vp"] ** 2, d["rd"] + d["rs"], d["vdd"])
    if not q["region"].startswith("satur"):
        b.notes.append("El JFET no está en saturación: la corriente ya depende de V_DS. Baja R_D.")
    return b


def _field_effect(mode: str, d: dict, q: dict, vgs: Decimal, vt: Decimal, k: Decimal, series: Decimal, vdd: Decimal) -> Bench:
    """Un JFET es la misma ley cuadrática con V_T = V_P y K = I_DSS/V_P²."""
    from academic_core.domain.circuits.circuits.trazador import traza_mosfet
    i, vds, cut = q["ID"], q["VDS"], vdd / series
    b = Bench(mode, axes=("V_DS", "V", "I_D", "A"), top=float(cut) * 1.05)
    over = vgs - vt if vgs > vt else (cut / k).sqrt() / 2
    steps = [over * Decimal(s) for s in ("0.6", "0.8", "1", "1.2", "1.4")]
    if mode == "jfet":                                                # con V_GS > 0 conduciría la puerta
        steps = [s for s in steps if s + vt <= 0] + ([-vt] if over < -vt else [])
    points = {}
    # solo cuenta V_GS − V_T, y el trazador pide un umbral positivo
    t = traza_mosfet("NMOS", 2 * k, 1, 0, vdd, [s + 1 for s in steps], 121)
    if t.status != "SOLVED":
        raise EntradaInvalida("El trazador del motor no da por buenas las curvas")
    for s, c in zip(steps, t.curvas, strict=True):
        points[s] = c.puntos
        b.lines.append(_line(f"V_GS = {quantity(s + vt, 'V')}", "here" if vgs > vt and s == over else "family", c.puntos))
    b.lines.append(_line("recta de carga", "load", _straight(vdd, cut)))
    b.kpi = [_kpi("V_GS", vgs, "V"), _kpi("I_D", i, "A"), _kpi("V_DS", vds, "V", {"triodo": "tríodo"}.get(q["region"], q["region"]))]
    if i > 0 and q["region"] == "saturación":
        gm = q.get("gm") or _calc("mos-ps", id_=i, k=k, vth=vt)["gm"]
        b.kpi += [_kpi("V_GS − " + ("V_T" if mode == "mos" else "V_P"), over, "V", "V_DS mínima en saturación"), _kpi("g_m", gm, "S", "2·√(K·I_D)")]
    if vgs > vt:
        b.checks = "el punto Q cae sobre la curva trazada" if _near(_at(points[over], vds), i, "0.02") else ""
    else:
        b.checks = "sin corriente, V_DS es toda la alimentación" if i == 0 and vds == vdd else ""
    _power(b, vds * i, d.get("pmax"))
    b.lines += _limit(d.get("pmax"), vdd, cut * Decimal("1.05"))
    b.marks = [(float(vds), float(i), f"Q: {quantity(vds, 'V')} · {quantity(i, 'A')}")]
    return b


# --------------------------------------------------------------------------- bandas

def _bands(given: dict) -> Bench:
    from academic_core.domain.circuits.circuits.fisica_semiconductores import diagrama_bandas
    d = {"na": positive(given["na"], "N_A"), "nd": positive(given["nd"], "N_D"), "v": number(given["v"], "V"), "t": positive(given["t"], "T")}
    s = diagrama_bandas(na=f"{d['na']} cm-3", nd=f"{d['nd']} cm-3", v=f"{d['v']} V", t=f"{d['t']} K", puntos=121)
    b = Bench("bands", axes=("x", "m", "energía", "eV"))
    # cada pseudonivel, solo donde la aproximación de Shockley lo da: en su lado y en la zona vaciada
    b.lines = [_line(name, role, [(x, y) for x, y in zip(s.x, ys, strict=True) if keep(x)]) for name, role, ys, keep in
               (("E_C", "ec", s.ec, lambda _x: True), ("E_V", "ev", s.ev, lambda _x: True), ("E_i", "ei", s.ei, lambda _x: True), ("E_Fn", "efn", s.efn, lambda x: x >= -s.xp),
                ("E_Fp", "efp", s.efp, lambda x: x <= s.xn))]
    b.kpi = [_kpi("V_bi", s.vbi, "V"), _kpi("Barrera", s.vbi - s.v, "V", "V_bi − V"), _kpi("W", s.xn + s.xp, "m", "x_n + x_p"), _kpi("x_n", s.xn, "m"), _kpi("x_p", s.xp, "m"), _kpi("E_g", s.eg, "eV"),
             _kpi("E_máx", 2 * (s.vbi - s.v) / (s.xn + s.xp), "V/m", "2·(V_bi − V)/W")]
    b.checks = "las bandas cuadran con E_g, con V_bi − V y con el dopado del lado n" if all(ok for _name, ok, _said in s.verificacion) else ""
    return b


# --------------------------------------------------------------------------- el circuito, para Resolver

_WIRING = {
    "bjt": "VCC vcc 0 {vcc}\nR1 vcc b {r1}\nR2 b 0 {r2}\nRC vcc c {rc}\n{re}Q1 c b {e} QN\n.model QN NPN(Is=1e-14 Bf={beta})",
    "diode": "VS a 0 {vs}\nR1 a d {r}\nD1 d 0 DMOD\n.model DMOD D(Is={is} N={n})",
    "mos": "VDD vdd 0 {vdd}\nRG1 vdd g {rg1}\nRG2 g 0 {rg2}\nRD vdd d {rd}\n{rs}M1 d g {s} {s} MN\n.model MN NMOS(Kp={kp} Vto={vt})",
    "jfet": "VDD vdd 0 {vdd}\nRG g 0 1Meg\nRD vdd d {rd}\nRS s 0 {rs}\nJ1 d g s JN\n.model JN NJF(Beta={kj} Vto=-{vp})",
}


def netlist(mode: str, texts: dict[str, str]) -> str:
    """El mismo circuito para la pantalla Resolver; vacío si ese modo no es un circuito o falta un dato."""
    if mode not in _WIRING:
        return ""
    try:
        d = _numbers(mode, usual(mode) | {k: str(v).strip() for k, v in texts.items()}, "re", "rs")
        said = {k: f"{v:f}" if abs(v) >= Decimal("1e-6") or not v else f"{v:e}" for k, v in d.items()}
        if mode == "bjt":
            said |= {"re": f"RE e 0 {said['re']}\n", "e": "e"} if d["re"] else {"re": "", "e": "0"}
        elif mode == "mos":
            said |= {"rs": f"RS s 0 {said['rs']}\n", "s": "s"} if d.get("rs") else {"rs": "", "s": "0"}
            said["kp"] = f"{2 * d['k']:f}"
        elif mode == "jfet":
            said["kj"] = f"{d['idss'] / d['vp'] ** 2:.12g}"
        return _WIRING[mode].format(**said)
    except (RigError, KeyError, ArithmeticError):
        return ""


_MODES = {"bjt": _bjt, "diode": _diode, "mos": _mos, "jfet": _jfet, "bands": _bands}

__all__ = ["ABOUT", "FIELDS", "MODES", "Bench", "Line", "bench", "netlist", "usual"]
