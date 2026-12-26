# SPDX-License-Identifier: MIT
"""La sección de un cable de baja tensión: por calentamiento, por caída de tensión y por cortocircuito.

Las cuentas son de ``circuits.linea`` y las tablas del reglamento, de ``circuits.rebt`` (texto del BOE); aquí se leen los campos,
se elige la fila y se escriben los resultados."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.application.circuit_tools import _sentence
from academic_core.domain.circuits.circuits import linea as L
from academic_core.domain.circuits.circuits import rebt as R
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero

SYSTEMS = (("monofasica", "Monofásica"), ("trifasica", "Trifásica"))
MATERIALS = (("cu", "Cobre"), ("al", "Aluminio"))
COVERS = (("PVC", "PVC (70 ºC)"), ("XLPE", "XLPE (90 ºC)"), ("EPR", "EPR (90 ºC)"))
PLACES = (("own", "Interior u otra: pongo yo las intensidades"), ("enterrada", "Enterrada en zanja"), ("aire", "Al aire, en galería"))
SHAPES = (("unipolares", "Unipolares"), ("tripolar", "Un cable multipolar"))
LIMITS = (("interior_vivienda", "Circuito interior de vivienda"), ("interior_alumbrado", "Alumbrado, no vivienda"), ("interior_otros_usos", "Otros usos, no vivienda"),
          ("di_contadores_concentrados", "Derivación individual, contadores juntos"), ("di_contadores_en_varios_lugares", "Derivación individual, contadores en varios sitios"), ("di_un_solo_usuario", "Derivación individual de un solo usuario"),
          ("lga_contadores_centralizados", "Línea general, contadores juntos"), ("lga_centralizaciones_parciales", "Línea general, varias centralizaciones"), ("other", "Otro límite"))
PLOTS = (("length", "Caída según la longitud"), ("section", "Caída según la sección"))
_CHOICES = {"system": SYSTEMS, "metal": MATERIALS, "cover": COVERS, "place": PLACES, "shape": SHAPES, "limit": LIMITS}
#: (nombre, símbolo, unidad, nota, de partida); el de partida vacío es que se puede dejar en blanco
FIELDS = {
    "main": (("load", "Carga", "", "5750 W o 25 A", "5750 W"), ("u", "U", "V", "de la línea", ""), ("cos", "cos φ", "", "de la carga", "1"), ("long", "Longitud", "m", "solo ida", "20"), ("drop", "Caída máxima", "%", "de la tensión", "3")),
    "line": (("x", "Reactancia", "Ω/km", "por conductor", "0.1"), ("gamma", "γ", "m/(Ω·mm²)", "conductividad, en caliente", "")),
    "own": (("table", "I_z de tu tabla", "A", "sección: amperios; sección: amperios…", ""),),
    "fault": (("icc", "I_cc", "A", "si quieres comprobarla", ""), ("t", "Duración", "s", "hasta que salta la protección, 5 s como mucho", "0.1")),
}
#: las correcciones, solo con los valores que están en las tablas: (nombre, texto, unidad, tabla, el de la tabla sin corregir)
_TABLES = {"ground": ("Temperatura del terreno", "ºC", ("10", "15", "20", "25", "30", "35", "40", "45", "50"), "25"), "air": ("Temperatura del aire", "ºC", ("10", "15", "20", "25", "30", "35", "40", "45", "50", "55", "60"), "40"),
           "earth": ("Resistividad del terreno", "K·m/W", ("0.8", "0.85", "0.9", "1", "1.1", "1.2", "1.4", "1.65", "2", "2.5", "2.8"), "1"), "deep": ("Profundidad", "m", ("0.4", "0.5", "0.6", "0.7", "0.8", "0.9", "1", "1.2"), "0.7"),
           "count": ("Cables o ternas en la zanja", "", ("1", "2", "3", "4", "5", "6", "8", "10", "12"), "1"), "gap": ("Separación entre ellos", "m", ("0", "0.07", "0.1", "0.15", "0.2", "0.25"), "0")}
_WHERE = {"enterrada": ("ground", "earth", "deep", "count", "gap"), "aire": ("air",), "own": ()}
_ALL = {f[0]: f for rows in FIELDS.values() for f in rows}
USUAL = {k: f[4] for k, f in _ALL.items()} | {k: v[3] for k, v in _TABLES.items()} | {"system": "monofasica", "metal": "cu", "cover": "PVC", "place": "own", "shape": "unipolares", "limit": "interior_vivienda"}
EXAMPLES = (
    ("home", "Enchufes de una vivienda", {"load": "16 A", "long": "30"}),
    ("flat", "Derivación a un piso", {"load": "5750 W", "long": "22", "limit": "di_contadores_concentrados"}),
    ("trench", "Nave con línea enterrada", {"system": "trifasica", "metal": "al", "cover": "XLPE", "place": "enterrada", "load": "100 kW", "cos": "0.9", "long": "180", "limit": "interior_otros_usos", "ground": "30", "count": "2", "icc": "12k", "t": "0.2"}),
    ("gallery", "Motor de 30 kW en galería", {"system": "trifasica", "cover": "XLPE", "place": "aire", "shape": "tripolar", "load": "30 kW", "cos": "0.85", "long": "90", "limit": "interior_otros_usos", "air": "45"}),
)
_WHY = {"caida": "la caída de tensión", "intensidad": "el calentamiento", "cortocircuito": "el cortocircuito"}


@dataclass
class Trace:
    """Una curva de caída (%). ``role``: chosen, thinner, thicker."""

    name: str
    role: str
    x: list[Decimal]
    y: list[Decimal]


@dataclass
class Bench:
    kpi: list[dict] = field(default_factory=list)
    section: str = ""
    why: str = ""
    rows: list[list[str]] = field(default_factory=list)                    # sección, caída, I_z, a cuánto se calienta, si vale
    asked: list[dict] = field(default_factory=list)                        # {name, value, note}: lo que pide cada criterio
    plots: dict[str, list[Trace]] = field(default_factory=dict)
    limit: Decimal = Decimal(0)
    marks: dict[str, tuple[Decimal, Decimal, str]] = field(default_factory=dict)
    steps: list[tuple[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checked: str = ""
    error: str = ""


def usable(texts: dict[str, str]) -> dict[str, str]:
    t = USUAL | {k: v for k, v in texts.items() if k in USUAL and v}
    for k, allowed in _CHOICES.items():
        if t[k] not in dict(allowed):
            t[k] = USUAL[k]
    for k, (_n, _u, values, _s) in _TABLES.items():
        if t[k] not in values:
            t[k] = USUAL[k]
    return t


def implied(texts: dict[str, str]) -> dict[str, str]:
    """Lo que se usa en los campos que se dejan en blanco."""
    hot = int(R.temperatura_maxima(texts["cover"], 1)[0])
    return {"u": "400" if texts["system"] == "trifasica" else "230", "gamma": str(L.conductividad(texts["metal"], hot))}


def fields(texts: dict[str, str], where: str) -> list[tuple]:
    """Los campos que cuentan con lo elegido."""
    if where == "own" and texts["place"] != "own":
        return []
    return [f for f in FIELDS[where] if f[0] != "drop" or texts["limit"] == "other"]


def corrections(texts: dict[str, str]) -> list[tuple]:
    """(nombre, texto, unidad, valores) de lo que corrige la tabla del reglamento."""
    return [(k, *_TABLES[k][:3]) for k in _WHERE[texts["place"]] if k != "gap" or texts["count"] != "1"]


def _fr(v) -> Fraction:
    return Fraction(v)


def _load(t: dict[str, str]) -> tuple[Decimal, Decimal]:
    """(P, I) de la carga, escrita en vatios o en amperios."""
    m = re.fullmatch(r"\s*(.*?)\s*(W|A|kVA|VA)?\s*", t["load"], re.I)
    unit = (m[2] or "W").upper()
    if unit.endswith("VA"):
        raise RigError("Escribe la carga en W o en A; los VA, multiplicados por cos φ, son W")
    value = positive(m[1], "La carga")
    if unit == "A":
        return L.potencia(t["system"], _fr(t["u"]), _fr(value), _fr(t["cos"])), value
    return value, L.intensidad(t["system"], _fr(t["u"]), _fr(value), _fr(t["cos"]))


def _own(text: str) -> dict[Fraction, Fraction]:
    """«6: 36; 10: 50» → {6: 36, 10: 50}."""
    out: dict[Fraction, Fraction] = {}
    for part in filter(None, (p.strip() for p in re.split(r"[;\n]", text))):
        pair = re.split(r"\s*(?::|=|→|->)\s*", part)
        if len(pair) != 2:
            raise RigError(f"I_z de tu tabla: «{part}» no se entiende. Escribe, por ejemplo, 6: 36; 10: 50; 16: 66")
        s, i = (_fr(positive(re.sub(r"\s*(mm²|mm2|A)$", "", p), "I_z de tu tabla")) for p in pair)
        if s not in L.SECCIONES_IEC:
            raise RigError(f"I_z de tu tabla: {_n(s)} mm² no es una sección normalizada")
        if s in out:
            raise RigError(f"I_z de tu tabla: {_n(s)} mm² sale dos veces")
        out[s] = i
    if any(out[a] >= out[b] for a, b in zip(sorted(out), sorted(out)[1:], strict=False)):
        raise RigError("I_z de tu tabla: un cable más grueso tiene que admitir más corriente")
    return out


def _n(v, digits: int = 4) -> str:
    with con_precision():
        return numero(+(Decimal(v.numerator) / Decimal(v.denominator)) if isinstance(v, Fraction) else v, digits)


def _q(v, unit: str, digits: int = 4) -> str:
    with con_precision():
        return magnitud(Decimal(v.numerator) / Decimal(v.denominator) if isinstance(v, Fraction) else v, unit, digits)


def _factors(t: dict[str, str]) -> list[tuple[str, Fraction]]:
    """Lo que corrige la intensidad de la tabla. Los que valen 1 no se cuentan."""
    out = []
    if t["place"] == "enterrada":
        out = [("temperatura del terreno", R.factor_temperatura(t["cover"], t["ground"], "enterrada")), ("resistividad", R.factor_resistividad(t["shape"], t["earth"])), ("profundidad", R.factor_profundidad(t["deep"])),
               ("agrupación", R.factor_agrupacion(t["gap"], int(t["count"])))]
    elif t["place"] == "aire":
        out = [("temperatura del aire", R.factor_temperatura(t["cover"], t["air"], "aire"))]
    return [(k, v) for k, v in out if v != 1]


def study(texts: dict[str, str]) -> Bench:
    out = Bench()
    try:
        with con_precision():
            _fill(out, usable(texts))
    except (RigError, EntradaInvalida) as exc:
        return Bench(error=_sentence(str(exc)))
    except ArithmeticError:
        return Bench(error="Con estos datos el cálculo se sale de lo que se puede representar: revisa los exponentes")
    return out


def _fill(out: Bench, t: dict[str, str]) -> None:
    three = t["system"] == "trifasica"
    t["u"] = str(positive(t["u"] or implied(t)["u"], "U"))
    t["cos"] = str(positive(t["cos"], "cos φ"))
    if Decimal(t["cos"]) > 1:
        raise RigError("cos φ no puede pasar de 1")
    u, cos, long = _fr(t["u"]), _fr(t["cos"]), _fr(positive(t["long"], "La longitud"))
    p, current = _load(t)
    x = _fr(number(t["x"], "La reactancia"))
    if x < 0:
        raise RigError("La reactancia no puede ser negativa")
    hot = int(R.temperatura_maxima(t["cover"], 1)[0])
    gamma = _fr(positive(t["gamma"] or implied(t)["gamma"], "γ"))
    most = _fr(positive(t["drop"], "La caída máxima")) if t["limit"] == "other" else 100 * R.caida_maxima(t["limit"])
    if most >= 100:
        raise RigError("La caída máxima tiene que ser menor que el 100 %")
    load = [L.Carga.de(_fr(p), cos, long)]
    least = Fraction(16) if t["metal"] == "al" else Fraction(3, 2)         # las tablas de aluminio empiezan en 16 mm²
    sizes = [s for s in L.SECCIONES_IEC if s >= least]

    # -- lo que pide cada criterio
    asks: dict[str, L.Seccion] = {"caida": L.seccion_por_caida(t["system"], u, load, gamma, most, x)}
    factors, table, holes = _factors(t), {}, []
    if t["place"] == "own":
        table = _own(t["table"])
    else:
        raw = R.tabla_intensidades(t["metal"], t["cover"], t["shape"], t["place"])
        every = R.tabla_intensidades(t["metal"], t["cover"], t["shape"], t["place"], tal_cual=True)
        holes = sorted(set(every) - set(raw))
        total = Fraction(1)
        for _name, f in factors:
            total *= f
        table = {s: i * total for s, i in raw.items()}
    if table:
        asks["intensidad"] = L.seccion_por_intensidad(_fr(current), table)
        if asks["intensidad"].normalizada_mm2 is None:
            raise RigError(f"Ninguna sección de la tabla aguanta {_q(current, 'A')}: la mayor admite {_q(max(table.values()), 'A')}. Reparte la carga en varios cables")
    if t["icc"].strip():
        icc, lasts = _fr(positive(t["icc"], "I_cc")), _fr(positive(t["t"], "La duración"))
        if lasts > 5:
            raise RigError("La duración del cortocircuito no puede pasar de 5 s: la fórmula supone que el calor no sale del cable")
        first = L.seccion_por_cortocircuito(icc, lasts, R.k_cortocircuito(t["metal"], t["cover"], 1))
        if t["cover"] == "PVC" and (first.normalizada_mm2 is None or first.normalizada_mm2 > 300):    # el PVC grueso aguanta menos
            first = L.seccion_por_cortocircuito(icc, lasts, R.k_cortocircuito(t["metal"], t["cover"], 400))
        asks["cortocircuito"] = first
    short = [_WHY[k] for k, a in asks.items() if a.normalizada_mm2 is None]
    if short:
        fix = "acorta la línea, sube la tensión o reparte la carga" if asks["caida"].normalizada_mm2 is None else "hace falta una protección más rápida"
        raise RigError(f"Ni con {_n(sizes[-1])} mm² se cumple con {' ni '.join(short)}: {fix}")
    chosen = max(L.seccion_minima(**asks).normalizada_mm2, sizes[0])
    if table:                                                              # la elegida tiene que estar también en la tabla
        fit = [s for s in sorted(table) if s >= chosen]
        if fit:
            chosen = fit[0]
        elif t["place"] != "own":
            raise RigError(f"Haría falta más de {_n(max(table))} mm², la mayor de la tabla: reparte la carga en varios cables")
    rules = [k for k, a in asks.items() if a.normalizada_mm2 == chosen]

    def drop(s) -> L.Caida:
        return L.caida_momentos(t["system"], u, load, s, gamma, x)

    # -- resultados
    got, i_z = drop(chosen), table.get(chosen)
    ambient = {"enterrada": t["ground"], "aire": t["air"]}.get(t["place"])

    def warm(s) -> Fraction | None:
        return L.temperatura_conductor(_fr(ambient), hot, _fr(current), table[s]) if ambient and s in table else None
    out.section, out.limit = _n(chosen) + " mm²", Decimal(most.numerator) / Decimal(most.denominator)
    names = [_WHY[k] for k in rules]
    out.why = (f"La fija {' y '.join(names)}." if names else "Es la primera de la tabla que cumple todo." if table else "Es la menor que hay en aluminio.")
    resistance = L.resistencia(long, chosen, gamma)
    lost = L.perdidas(t["system"], _fr(current), resistance)
    out.kpi = [{"name": "Sección", "value": out.section, "note": "de cada conductor de fase"}, {"name": "Corriente", "value": _q(current, "A"), "note": f"{_q(p, 'W')} con cos φ = {_n(cos)}"},
               {"name": "Caída de tensión", "value": f"{_n(got.caida_pct, 3)} %", "note": f"{_q(got.caida_v, 'V', 3)}; se admite el {_n(most, 3)} %"},
               {"name": "Longitud máxima", "value": _q(long * most / _fr(got.caida_pct), "m", 3), "note": "de esta sección, por caída"},
               {"name": "Se pierde en el cable", "value": _q(lost, "W", 3), "note": f"el {_n(100 * lost / p, 3)} % de la carga"}]
    if i_z:
        out.kpi.append({"name": "Admite", "value": _q(i_z, "A"), "note": f"va al {_n(100 * _fr(current) / i_z, 3)} %"})
        if (hotness := warm(chosen)) is not None:
            out.kpi.append({"name": "Se queda a", "value": f"{_n(hotness, 3)} ºC", "note": f"como mucho {hot} ºC"})
    out.asked = [{"name": name, "value": "≥ " + _n(asks[k].calculada_mm2) + " mm²", "note": f"normalizada, {_n(max(asks[k].normalizada_mm2, sizes[0]))} mm²"} for k, name in (("caida", "Por caída de tensión"), ("cortocircuito", "Por cortocircuito")) if k in asks]
    if "intensidad" in asks:
        out.asked.insert(1, {"name": "Por calentamiento", "value": _n(asks["intensidad"].normalizada_mm2) + " mm²", "note": f"la primera que admite {_q(current, 'A')}"})

    at = sizes.index(chosen)
    for s in sizes[max(0, at - 3):at + 3]:
        d, bad = drop(s), []
        if d.caida_pct > out.limit:
            bad.append("cae demasiado")
        if s in table and table[s] < _fr(current):
            bad.append("se calienta")
        if "cortocircuito" in asks and asks["cortocircuito"].normalizada_mm2 > s:
            bad.append("no aguanta el cortocircuito")
        missing = bool(table) and s not in table
        out.rows.append([_n(s) + " mm²", _n(d.caida_pct, 3) + " %", _q(table[s], "A") if s in table else "—", "Elegida" if s == chosen else ("; ".join(bad).capitalize() if bad else "Sin dato de I_z" if missing else "Vale")])

    # -- gráficas
    shown = [(s, r) for s, r in ((sizes[at - 1] if at else None, "thinner"), (chosen, "chosen"), (sizes[at + 1] if at + 1 < len(sizes) else None, "thicker")) if s]
    reach = _round_up(max(long * most / _fr(got.caida_pct), long) * Fraction(11, 10))
    xs = [reach * k / 24 for k in range(25)]
    out.plots["length"] = [Trace(_n(s) + " mm²", r, [Decimal(v.numerator) / Decimal(v.denominator) for v in xs], [drop(s).caida_pct * Decimal(v.numerator) / Decimal(v.denominator) / (Decimal(long.numerator) / Decimal(long.denominator)) for v in xs]) for s, r in shown]
    near = sizes[max(0, at - 4):at + 5]
    out.plots["section"] = [Trace("Caída", "chosen", [Decimal(s.numerator) / Decimal(s.denominator) for s in near], [drop(s).caida_pct for s in near])]
    here = Decimal(chosen.numerator) / Decimal(chosen.denominator)
    out.marks = {"length": (Decimal(long.numerator) / Decimal(long.denominator), got.caida_pct, "tu línea"), "section": (here, got.caida_pct, out.section)}

    # -- cómo se hace, avisos y contraste
    k = "√3·" if three else ""
    out.steps = [("Corriente", f"I = P/({k}U·cos φ) = {_n(p)}/({k}{_n(u)}·{_n(cos)}) = {_q(current, 'A')}"),
                 ("Caída que se admite", f"{_n(most, 3)} % de {_n(u)} V = {_q(most * u / 100, 'V')}")]
    if cos == 1 or x == 0:
        out.steps.append(("Sección por caída", f"S = {'' if three else '2·'}P·L/(γ·ΔU·U) = {'' if three else '2·'}{_n(p)}·{_n(long)}/({_n(gamma)}·{_n(most * u / 100)}·{_n(u)}) = {_n(asks['caida'].calculada_mm2)} mm²"))
    else:
        out.steps.append(("Sección por caída", f"ΔU = {'' if three else '2·'}(R + X·tan φ)·P/U, con R = L/(γ·S) y γ = {_n(gamma)}: S = {_n(asks['caida'].calculada_mm2)} mm²"))
    if i_z and t["place"] != "own":
        base = i_z / (table_total := _product(factors))
        out.steps.append(("Lo que admite", f"{_n(base)} A de la tabla" + ("".join(f" · {_n(f)} ({name})" for name, f in factors) + f" = {_q(base * table_total, 'A')}" if factors else ", sin correcciones")))
    if "cortocircuito" in asks:
        kk = R.k_cortocircuito(t["metal"], t["cover"], chosen)
        out.steps.append(("Sección por cortocircuito", f"S = I·√t/k = {_n(icc)}·√{_n(lasts)}/{_n(kk)} = {_n(asks['cortocircuito'].calculada_mm2)} mm²"))
    if not table:
        out.notes.append("Falta comprobar que el cable aguante la corriente. La tabla para interiores (ITC-BT-19) el BOE la publica como imagen y no está aquí: copia en «I_z de tu tabla» las secciones que te interesen.")
    elif t["place"] == "own" and chosen not in table:
        out.notes.append(f"Tu tabla no llega a {out.section}: por calentamiento bastaba con {_n(asks['intensidad'].normalizada_mm2)} mm².")
    if holes := [s for s in holes if s in sizes[max(0, at - 3):at + 3]]:
        out.notes.append(f"No se usa la fila de {' ni la de '.join(_n(s) for s in holes)} mm²: en el BOE sale más corriente para EPR que para XLPE, y una de las dos cifras debe de estar mal.")
    if t["place"] != "own" and not three:
        out.notes.append("Las tablas del reglamento son para tres conductores cargados. En monofásica son dos y se calientan menos: esta sección se queda del lado seguro.")
    exact = L.caida_circuito(t["system"], u, load, chosen, gamma, x)
    out.checked = f"Resuelto como circuito, con la carga como impedancia y las tensiones con su ángulo, caen {_q(exact.caida_v, 'V', 3)} ({_n(exact.caida_pct, 3)} %)."


def _round_up(v: Fraction) -> Fraction:
    """El siguiente número redondo que se reparte bien en cuatro."""
    ten = Fraction(10) ** Decimal(v.numerator / Decimal(v.denominator)).adjusted()
    return next(ten * k for k in (1, Fraction(6, 5), Fraction(8, 5), 2, Fraction(12, 5), 3, 4, 6, 8, 10) if ten * k >= v)


def _product(factors: list[tuple[str, Fraction]]) -> Fraction:
    total = Fraction(1)
    for _name, f in factors:
        total *= f
    return total


__all__ = ["Bench", "COVERS", "EXAMPLES", "FIELDS", "LIMITS", "MATERIALS", "PLACES", "PLOTS", "SHAPES", "SYSTEMS", "Trace", "USUAL", "corrections", "fields", "implied", "study", "usable"]
