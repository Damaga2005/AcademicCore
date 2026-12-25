# SPDX-License-Identifier: MIT
"""Una carga que se mueve en un campo magnético, con la velocidad y los campos dados como vectores.

Se entiende «v = 2·10⁵ i m/s», «B = (0,1 j − 0,2 k) T», «v = 3·10⁵ (sen 30° i + cos 30° k) m s⁻¹» y también «a 2·10⁵ m/s en el sentido
positivo del eje X». Qué vector es cada uno lo dice su unidad. Si queda alguna cantidad sin colocar, no se propone nada.
"""

from __future__ import annotations

import math
import re

from academic_core.application import physics_detect as D

OP, CASE = "forca_lorentz_particula_i_fil", "particula_con_masa"
_NUM = r"\d+(?:[.,]\d+)?"
_POWER = r"10(?:\^\(?[-−]?\d+\)?|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)"
_AXIS = r"(?:[ijk]\u20d7?|î|ĵ|k̂|[ijk]\u0302|\bu[xyz]\b)(?![A-Za-zÀ-ÿ])"
_TOKEN = re.compile(rf"\s*(?:(?P<pow>{_POWER})|(?P<num>{_NUM})|(?P<trig>sen|sin|cos)(?![a-z])|(?P<axis>{_AXIS})|(?P<deg>°|º)|(?P<sign>[-−–+·*×()]))")
_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻−", "0123456789--")
_SPEED, _TESLA, _FIELD = r"(?:m\s?/\s?s|m\s?·?\s?s(?:⁻¹|\^\(?[-−]1\)?|[-−]1))", r"(?P<pre>[mµμ]?)T", r"(?P<pre>k?)(?:V\s?/\s?m|N\s?/\s?C|V\s?·?\s?m(?:⁻¹|\^[-−]1)|N\s?·?\s?C(?:⁻¹|\^[-−]1))"
_UNITS = tuple((kind, re.compile(rf"\s*\(?\s*{u}\)?(?![A-Za-z/²])")) for kind, u in (("v", _SPEED), ("B", _TESLA), ("E", _FIELD)))
_PREFIX = {"": 1.0, "m": 1e-3, "µ": 1e-6, "μ": 1e-6, "k": 1e3}
_ALONG = re.compile(r"[^@.;#]{0,60}?\b(?P<way>positiv[oa]|negativ[oa]|creciente|decreciente|\+|[-−])? ?(?:del? |al? |segun |el )*(?:ejes? )?(?:de (?:las? )?)?(?P<minus>[-−+])? ?(?:o)?(?P<axis>[xyz])\b(?: (?P<after>positiv[oa]s?|negativ[oa]s?))?")
_THINGS = (("electron", -1.602176634e-19, 9.1093837015e-31, "electrón"), ("proton", 1.602176634e-19, 1.67262192369e-27, "protón"), ("alfa", 3.204353268e-19, 6.6446573357e-27, "partícula alfa"), ("positron", 1.602176634e-19, 9.1093837015e-31, "positrón"))
_ASKS = (("F_modul_N", r"fuerza(?! electromotriz)"), ("radio_del_giro_m", r"\bradio"), ("periodo_s", r"\bperiodo|tiempo que tarda en (?:dar|completar)|cuanto tarda en dar"), ("frecuencia_Hz", r"\bfrecuencia"),
         ("aceleracion_modulo_m_s2", r"\baceleracion"), ("campo_electrico_para_ir_recta_modulo_V_m", r"campo electrico[^.?]{0,120}(?:no se desvi|sin desviar|recta|rectiline|recto|uniforme|fuerza (?:total |neta )?(?:sea )?(?:nula|cero))"))
_NOT = r"trabajo|energia|potencial|\bhilo|conductor|espira|corriente|acelerad[oa] (?:desde|por|mediante)|diferencia de potencial|velocidad angular|que velocidad|que campo magnetico|posicion|vueltas|velocidad de la particula(?! en )|separa"
_EACH = {"F_modul_N": ("F_x_N", "F_y_N", "F_z_N", "F_modul_N"), "aceleracion_modulo_m_s2": ("aceleracion_x_m_s2", "aceleracion_y_m_s2", "aceleracion_z_m_s2", "aceleracion_modulo_m_s2"),
         "campo_electrico_para_ir_recta_modulo_V_m": tuple(f"campo_electrico_para_ir_recta_{k}_V_m" for k in ("x", "y", "z", "modulo"))}


class _Bad(ValueError):
    pass


class _Reader:
    """Sumas y productos de números, senos y los vectores i, j, k. Cada valor es (número suelto, x, y, z)."""

    def __init__(self, text: str) -> None:
        self.text, self.at = text, 0

    def peek(self) -> re.Match | None:
        return _TOKEN.match(self.text, self.at)

    def total(self) -> tuple[float, ...]:
        out, sign = (0.0,) * 4, 1.0
        if (m := self.peek()) and m["sign"] in ("-", "−", "–", "+"):
            sign, self.at = 1.0 if m["sign"] == "+" else -1.0, m.end()
        while True:
            v = self.product()
            out = tuple(a + sign * b for a, b in zip(out, v, strict=True))
            m = self.peek()
            if not m or m["sign"] not in ("-", "−", "–", "+"):
                return out
            keep = self.at
            sign, self.at = 1.0 if m["sign"] == "+" else -1.0, m.end()
            n = self.peek()
            if not n or n["sign"] in (")", "·", "*", "×"):
                self.at = keep
                return out

    def product(self) -> tuple[float, ...]:
        out = self.one()
        while m := self.peek():
            if m["sign"] in ("·", "*", "×"):
                self.at = m.end()
            elif m["sign"] and m["sign"] != "(" or m["deg"]:
                break
            elif m["sign"] == "(" and not _TOKEN.match(self.text, m.end()):       # «(T)»: la unidad
                break
            v = self.one()
            if any(out[1:]) and any(v[1:]):
                raise _Bad
            out = tuple(v[0] * a for a in out) if any(out[1:]) else tuple(out[0] * a for a in v)
        return out

    def one(self) -> tuple[float, ...]:
        m = self.peek()
        if not m:
            raise _Bad
        self.at = m.end()
        if m["pow"]:
            return (10.0 ** int(re.sub(r"[\^()]", "", m["pow"][2:]).translate(_UP)), 0.0, 0.0, 0.0)
        if m["num"]:
            return (float(m["num"].replace(",", ".")), 0.0, 0.0, 0.0)
        if m["axis"]:
            k = "ijk".find(m["axis"][0]) if m["axis"][0] in "ijk" else "îĵ".find(m["axis"][0]) if m["axis"][0] in "îĵ" else "xyz".find(m["axis"][1])
            return (0.0, *(1.0 if i == k else 0.0 for i in range(3)))
        if m["trig"]:
            n = self.peek()
            shut = bool(n and n["sign"] == "(")
            if shut:
                self.at = n.end()
                n = self.peek()
            if not n or not n["num"]:
                raise _Bad
            self.at = n.end()
            if not (d := self.peek()) or not d["deg"]:
                raise _Bad                                  # sin el signo de grado no se sabe si son radianes
            self.at = d.end()
            if shut:
                if not (c := self.peek()) or c["sign"] != ")":
                    raise _Bad
                self.at = c.end()
            a = math.radians(float(n["num"].replace(",", ".")))
            return (math.cos(a) if m["trig"] == "cos" else math.sin(a), 0.0, 0.0, 0.0)
        if m["sign"] == "(":
            out = self.total()
            if not (c := self.peek()) or c["sign"] != ")":
                raise _Bad
            self.at = c.end()
            return out
        raise _Bad


def vectors(text: str) -> tuple[dict[str, tuple[str, list[float]]], str] | None:
    """Los vectores del texto por la unidad que llevan, y el texto sin ellos; ``None`` si alguno está dos veces."""
    found: dict[str, tuple[str, list[float]]] = {}
    out, at = [], 0
    for m in re.finditer(rf"(?:\b[vBE]\u20d7?\s*=\s*)?(?=[-−–]?\s*(?:{_NUM}|\(|[ijk]\b))", text):
        if m.start() < at:
            continue
        r = _Reader(text)
        r.at = m.end()
        try:
            v = r.total()
        except _Bad:
            continue
        if not any(v[1:]) or v[0]:
            continue
        for kind, unit in _UNITS:
            if u := unit.match(text, r.at):
                if kind in found:
                    return None
                times = _PREFIX[u["pre"]] if kind != "v" else 1.0
                found[kind] = (text[m.start():u.end()].strip(), [0.0 if abs(c) < 1e-16 * max(map(abs, v)) else c * times for c in v[1:]])
                out.append(text[at:m.start()])
                at = u.end()
                break
    return found, " ".join([*out, text[at:]])


def _along(text: str, found: dict[str, tuple[str, list[float]]]) -> str:
    """«a 2·10⁵ m/s en el sentido positivo del eje X»: el módulo y hacia dónde."""
    for a in sorted(D.amounts(text), key=lambda a: -text.find(a.text)):
        kind = {"m/s": "v", "km/s": "v", "T": "B", "mT": "B", "µT": "B", "N/C": "E", "V/m": "E", "kV/m": "E"}.get(a.unit.replace("μ", "µ"), "")
        if not kind or kind in found or a.value <= 0:
            continue
        k = text.find(a.text)
        tail = D.fold(text[k + len(a.text):])
        m = _ALONG.match(re.sub(r"\d", "@", tail))
        if not m or not re.search(r"sentido|direccion|eje|segun|semieje", m[0]):
            continue
        way = " ".join(filter(None, (m["way"], m["minus"], m["after"])))
        sign = -1.0 if re.search(r"negativ|decrec|[-−]", way) else 1.0 if re.search(r"positiv|crec|\+", way) else 0.0
        if not sign:                                        # «en la dirección del eje X» no dice en qué sentido
            continue
        size = a.value * {"km/s": 1e3, "mT": 1e-3, "µT": 1e-6, "kV/m": 1e3}.get(a.unit.replace("μ", "µ"), 1.0)
        found[kind] = (text[k:k + len(a.text) + m.end()].strip(), [sign * size if c == m["axis"] else 0.0 for c in "xyz"])
        text = text[:k] + " " + text[k + len(a.text) + m.end():]
    return text


def moving_charge(text: str) -> D.Reading | None:
    from academic_core.application.physics_phrases import _amounts, _question      # aquí, porque ese módulo usa este

    if not re.search(r"campo", D.fold(text)) or (read := vectors(text)) is None:
        return None
    found, rest = read
    rest = _along(rest, found)
    said = re.sub(r"\s+", " ", D.fold(rest))
    if not {"v", "B"} <= set(found) or re.search(_NOT, said):
        return None
    asked = _question(said)
    at = {key: m.start() for key, how in _ASKS if (m := re.search(how, asked))}
    if re.search(r"(?:que|el|un) campo electrico", asked) and re.search(_ASKS[-1][1], said):      # «… para que no se desvíe» no cuenta como pregunta
        at[_ASKS[-1][0]] = asked.index("campo electrico")
    if not at:
        return None
    if "campo_electrico_para_ir_recta_modulo_V_m" in at and "F_modul_N" in at and re.search(r"fuerza (?:total |neta |resultante )?(?:sobre \w+ \w+ )?(?:sea )?(?:nula|cero)", asked):
        del at["F_modul_N"]
    if "E" not in found and re.search(r"campo electrico", re.sub(_ASKS[-1][1], " ", said)):
        return None                                         # hay un campo eléctrico que no se ha leído
    if "E" in found and set(at) - {"F_modul_N", "aceleracion_modulo_m_s2"}:
        return None                                         # con campo eléctrico no da vueltas
    names = [t for t in _THINGS if re.search(rf"\b{t[0]}", said)]
    entry: dict[str, object] = {"mode": CASE, "q": None, "m_kg": None, "v_vec": found["v"][1], "B_vec": found["B"][1], "E_vec": found["E"][1] if "E" in found else [0.0, 0.0, 0.0]}
    taken = [D.Taken(path, name, found[k][0], 0.0, True) for k, path, name in (("v", "v_vec", "Velocidad"), ("B", "B_vec", "Campo magnético"), ("E", "E_vec", "Campo eléctrico")) if k in found]
    for a in _amounts(rest):
        path = "q" if D._fits(a, "C", "q") is not None else "m_kg" if a.unit in ("kg", "g", "mg", "uma", "u") else ""
        size = a.value * 1.66053906660e-27 if a.unit in ("uma", "u") else D._fits(a, "C" if path == "q" else "kg", path) if path else None
        if size is None:
            return None
        if names and len(names) == 1 and path == "q":        # «e = 1,6·10⁻¹⁹ C» es sin signo: el electrón la lleva negativa
            size = math.copysign(size, names[0][1])
        if entry[path] is not None:
            return None
        entry[path] = size
        taken.append(D.Taken(path, "Carga" if path == "q" else "Masa", a.text, size, True))
    for path, i, name in (("q", 1, "Carga"), ("m_kg", 2, "Masa")):
        if entry[path] is None and len(names) == 1:
            entry[path] = names[0][i]
            taken.append(D.Taken(path, name, names[0][3], float(names[0][i])))
    if entry["q"] is None:
        return None
    if entry["m_kg"] is None:                               # sin la masa solo se sabe la fuerza
        if set(at) - {"F_modul_N", "campo_electrico_para_ir_recta_modulo_V_m"} or "E" in found or "campo_electrico_para_ir_recta_modulo_V_m" in at:
            return None
        entry = {"mode": "particula", "q": entry["q"], "v_vec": entry["v_vec"], "B_vec": entry["B_vec"]}
    order = sorted(at, key=at.__getitem__)
    entry["pide"] = ",".join(_EACH[order[0]] if len(order) == 1 and order[0] in _EACH else order)
    return D.Reading(OP, str(entry["mode"]), "una carga que se mueve en un campo magnético", entry, tuple(taken), (), ())


__all__ = ["moving_charge", "vectors"]
