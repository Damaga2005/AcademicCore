# SPDX-License-Identifier: MIT
"""Enunciados con cargas o masas en puntos del plano y otra que se pone, se lleva o se lanza cerca de ellas.

Los cuerpos fijos son los de la primera frase que da cantidades y sitios; lo demás es lo que se les hace. No se supone nada: si no se dice qué
carga se lleva, o desde dónde, no se propone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application import physics_detect as D
from academic_core.domain.circuits.physics.unidades import convertir

BODIES = "cuerpos_en_el_plano"
_E = 1.602176634e-19
_NUM = r"[-−+]?\s?\d+(?:[.,]\d+)?"
_SPOT = re.compile(rf"\(\s*(?P<x>{_NUM})\s*[,;]\s*(?P<y>{_NUM})\s*\)(?:\s*(?P<u>mm|cm|dm|km|nm|µm|μm|m)\b)?|(?P<o>\borigen(?: de coordenadas)?\b)")
_LITTLE = re.compile(r"\b(electr[oó]n|prot[oó]n|positr[oó]n)\b(?! ?-?voltio)", re.I)
_LITTLE_CHARGE = {"e": -_E, "p": _E}
_LITTLE_MASS = {"electron": 9.1093837015e-31, "positron": 9.1093837015e-31, "proton": 1.67262192369e-27}
_NOT_HERE = r"\bflujo|aceleracion|magnetic|\bhilo|\besfera|\banillo|plano infinito|\bdipolo|\btiempo|periodo|velocidad de escape|orbita|\bangulo|momento"
_NULL = r"(?:punto|lugar|posicion)[^.?]{0,60}(?:equilibrio|se anula|es nul[oa]|sea nul[oa]|es cero|sea cero|se compensa)|(?:donde|en que punto)[^.?]{0,60}(?:se anula|nul[oa]|cero|equilibrio)"


@dataclass(frozen=True)
class _Thing:
    kind: str                                               # carga, masa, sitio, rapidez
    text: str
    value: tuple[float, ...]
    unit: bool = True


def _number(s: str) -> float:
    return float(s.replace(" ", "").replace("−", "-").replace(",", "."))


def _things(text: str, last_unit: str) -> tuple[str, list[_Thing]] | None:
    """La frase con sus sitios, cargas, masas y rapideces cambiados por ⟨n⟩, y cada uno de ellos; ``None`` si hay alguna cantidad más."""
    out: list[_Thing] = []

    def spot(m: re.Match) -> str:
        p = (0.0, 0.0) if m["o"] else tuple(convertir(_number(m[c]), m["u"] or last_unit, "m") for c in "xy")
        out.append(_Thing("sitio", m[0], p))
        return f" ⟨{len(out) - 1}⟩ "

    said = _SPOT.sub(spot, text)
    at = 0
    for a in D.amounts(said):
        k = said.index(a.text, at)
        if said[k - 1:k] == "⟨":
            continue
        size = next(((kind, x) for kind, unit in (("carga", "C"), ("masa", "kg"), ("rapidez", "m/s")) if a.unit and a.unit != "°C" and (x := convertir(a.value, a.unit, unit)) is not None), None)
        if size is None:
            if a.unit:
                return None
            continue
        out.append(_Thing(size[0], a.text, (size[1],)))
        said = said[:k] + f" ⟨{len(out) - 1}⟩ " + said[k + len(a.text):]
        at = k + 3
    return re.sub(r"\s+", " ", D.fold(said)), out


def _order(said: str, things: list[_Thing], kind: str) -> list[_Thing]:
    return [things[int(n)] for n in re.findall(r"⟨(\d+)⟩", said) if things[int(n)].kind == kind]


def _marks(said: str, things: list[_Thing]) -> str:
    """«⟨3⟩» como «#sitio», para mirar qué se dice a su lado."""
    return re.sub(r"⟨(\d+)⟩", lambda m: f"#{things[int(m[1])].kind}", said)


def _in_line(text: str, said: str) -> D.Reading | None:
    """Dos cuerpos de los que solo se dice cuánto los separa: el primero se pone en el origen y el segundo sobre el eje x."""
    if _SPOT.search(text):
        return None
    found = [a for a in D.amounts(text) if a.unit]
    loads = [(a, x) for a in found if a.unit != "°C" and (x := convertir(a.value, a.unit, "C")) is not None]
    masses = [(a, x) for a in found if (x := convertir(a.value, a.unit, "kg")) is not None]
    electric = bool(loads)
    pair = loads or masses
    if electric and masses:
        return None
    far = []
    for a in found:
        size = convertir(a.value, a.unit, "m")
        if size is None:
            continue
        before = D.fold(text[:text.index(a.text)])[-70:]
        if re.search(r"(?:separad\w*|distan\w*|separacion)[^.;]*$", before) and not re.search(r"radio|altura", before[-30:]):
            far.append((a, size))
    names = [m[1] for m in re.finditer(r"masa (?:de(?: la| el|l)?) (\w+)", said)]
    if len(pair) == 1 and re.search(r"dos (?:cargas|masas)[^.]{0,30}iguales", said):
        pair = pair * 2
    if len(pair) != 2 or len(far) != 1 or any(x <= 0 for _a, x in pair) and not electric or re.search(r"\btercera?\b|triangulo|cuadrado", said):
        return None
    word, key = ("Carga", "q") if electric else ("Masa", "m_kg")
    label = [f"{word} {n}" + (f" (la de la {names[n - 1].capitalize()})" if len(names) == 2 and not electric and names[n - 1] in ("tierra", "luna") else "") for n in (1, 2)]
    entry = {"modo": "equilibrio_cargas" if electric else "equilibrio_masas", "cargas" if electric else "masas": [{key: pair[0][1], "pos": [0.0, 0.0, 0.0]}, {key: pair[1][1], "pos": [far[0][1], 0.0, 0.0]}]}
    taken = [D.Taken("cargas" if electric else "masas", f"{label[n]}, {'en el origen' if n == 0 else 'sobre el eje x'}", pair[n][0].text, pair[n][1], True) for n in (0, 1)]
    taken.append(D.Taken("cargas" if electric else "masas", "Lo que las separa", far[0][0].text, far[0][1], True))
    return D.Reading(BODIES, str(entry["modo"]), "el punto donde se compensan", entry, tuple(taken), (), ())


def _square_center(text: str, said: str, asked: str) -> D.Reading | None:
    """Cuatro cargas iguales en los vértices de un cuadrado de lado L, con una carga de prueba en el centro."""
    if _SPOT.search(text) or "cuadrado" not in said or "centro" not in said:
        return None
    if not re.search(r"fuerza|campo|potencial|energia|trabajo", asked):
        return None
    found = [a for a in D.amounts(text) if a.unit]
    charges = [(a, x) for a in found if a.unit != "°C" and (x := convertir(a.value, a.unit, "C")) is not None]
    sides = [(a, x) for a in found if (x := convertir(a.value, a.unit, "m")) is not None]
    if len(sides) != 1 or not charges:
        return None
    side_a, side_m = sides[0]
    if len(charges) == 2 and re.search(r"cuatro cargas|vertices", said):
        q_v, q_c = charges[0], charges[1]
        verts = [(0.0, 0.0, 0.0), (side_m, 0.0, 0.0), (side_m, side_m, 0.0), (0.0, side_m, 0.0)]
        fixed = [{"q": q_v[1], "pos": list(p)} for p in verts]
        entry: dict[str, object] = {"modo": "cargas", "cargas": fixed, "carga_prueba_C": q_c[1], "punto": [side_m / 2.0, side_m / 2.0, 0.0]}
        taken = (
            D.Taken("cargas", "Cuatro cargas en los vértices", q_v[0].text, q_v[1], True),
            D.Taken("cargas", "Lado del cuadrado", side_a.text, side_m, True),
            D.Taken("carga_prueba_C", "Carga en el centro", q_c[0].text, q_c[1], True),
        )
        return D.Reading(BODIES, "cargas", "la fuerza y el potencial en el centro de un cuadrado", entry, taken, (), ())
    return None


def bodies(text: str) -> D.Reading | None:
    from academic_core.application.physics_phrases import _question

    folded = re.sub(r"\s+", " ", D.fold(text))
    asked = _question(folded)
    if (sq := _square_center(text, folded, asked)) is not None:
        return sq
    if re.search(_NULL, asked) or "distancia" in asked and re.search(r"campo gravitatorio[^.]{0,30}(?:superior|mayor|igual)", folded):
        if (r := _in_line(text, folded)) is not None:
            return r
    if re.search(_NOT_HERE, asked) or not re.search(r"trabajo|fuerza|campo|potencial|equilibrio|distancia maxima|velocidad|valor de la carga|que carga|en que punto|donde", asked):
        return None
    units = [m["u"] for m in _SPOT.finditer(text) if m["u"]]
    if not units or len(set(units)) > 1 and any(not m["u"] and not m["o"] for m in _SPOT.finditer(text)):
        return None
    pieces = [p for p in re.split(r"(?<=[.?;:])\s+(?=[^\d\s(])", text) if p.strip()]
    first = next((i for i, p in enumerate(pieces) if _SPOT.search(p) and any(a.unit and (convertir(a.value, a.unit, "C") is not None or convertir(a.value, a.unit, "kg") is not None) for a in D.amounts(_SPOT.sub(" ", p)))), None)
    if first is None:
        return None
    head, tail = _things(" ".join(pieces[:first + 1]), units[-1]), _things(" ".join(pieces[first + 1:]), units[-1])
    if head is None or tail is None or not tail[0].strip():
        return None
    said, things = head
    charges, masses, spots = (_order(said, things, k) for k in ("carga", "masa", "sitio"))
    electric = bool(charges)
    loads = charges or masses
    if len(loads) == 1 and re.search(r"\b(?:dos|ambas) (?:cargas|masas|particulas)[^.]{0,60}(?:iguales|cada una|⟨)|(?:cargas|masas) iguales", said) and len(spots) == 2 and "desconocid" not in said:
        loads = loads * 2
    if electric and masses or _order(said, things, "rapidez") or not loads:
        return None
    unknown = electric and len(spots) == len(loads) + 1 and "desconocid" in said
    if not unknown and len(spots) != len(loads):
        return None
    said2, rest = tail
    marked = _marks(said2, rest)
    q2, m2, s2, v2 = (_order(said2, rest, k) for k in ("carga", "masa", "sitio", "rapidez"))
    word, key = ("Carga", "q") if electric else ("Masa", "m_kg")
    fixed = [{key: a.value[0], "pos": [*s.value, 0.0]} for a, s in zip(loads, spots, strict=False)]
    entry: dict[str, object] = {"cargas" if electric else "masas": fixed}
    taken = [D.Taken("cargas" if electric else "masas", f"{word} {n}", f"{a.text}, en {s.text}", a.value[0], True) for n, (a, s) in enumerate(zip(loads, spots, strict=False), 1)]

    def here(s: _Thing, name: str = "punto", label: str = "Punto donde se pide") -> None:
        entry[name] = [*s.value, 0.0]
        taken.append(D.Taken(name, label, s.text if s.text[0] == "(" else f"el {D.fold(s.text)}", 0.0, True))

    def done(mode: str, title: str) -> D.Reading:
        return D.Reading(BODIES, mode, title, {"modo": mode, **entry}, tuple(taken), (), tuple(m.text for m in m2) if mode == "alejarse" else ())

    if unknown:
        only = re.search(r"(?:unicamente|solo|solamente) (?:tiene|tenga|posee|hay)[^.;]{0,30}componente[^.;]{0,30}(?:eje |direccion )?\b([xy])\b", marked) or re.search(r"componente[^.;]{0,20}\b([xy])\b[^.;]{0,20}(?:nula|cero|se anula)", marked)
        if not only or len(s2) != 1 or q2 or m2 or v2:
            return None
        zero = only[1] if "nula" in only[0] or "cero" in only[0] else "y" if only[1] == "x" else "x"
        entry["posicion_desconocida"] = [*spots[-1].value, 0.0]
        here(s2[0])
        entry["componente_nula"] = zero
        taken += [D.Taken("posicion_desconocida", "Dónde está la carga que falta", spots[-1].text, 0.0, True), D.Taken("componente_nula", "Componente del campo que vale cero", f"la {zero}", 0.0, True)]
        return done("componente_nula", "la carga que falta para que el campo tenga una sola componente")
    if re.search(_NULL, asked):
        if len(fixed) != 2 or q2 or m2 or s2 or v2:
            return None
        return done("equilibrio_cargas" if electric else "equilibrio_masas", "el punto donde se compensan")
    if re.search(r"distancia maxima|(?:hasta donde|a que distancia)[^.?]{0,40}(?:llega|se aleja|se para|se detiene)", asked):
        if electric or len(fixed) != 1 or len(v2) != 1 or len(s2) != 1 or q2 or len(m2) > 1 or not re.search(r"alej|sentido contrario|direccion opuesta", marked):
            return None
        here(s2[0], label="De dónde sale")
        entry["velocidad_inicial_m_s"] = v2[0].value[0]
        taken.append(D.Taken("velocidad_inicial_m_s", "Rapidez al salir", v2[0].text, v2[0].value[0], True))
        return done("alejarse", "hasta dónde se aleja de una masa")
    test, weight = (q2 if electric else m2), m2 if electric else []
    if not electric and q2 or len(test) > 1 or len(weight) > 1 or len(v2) > 1 or not s2 or len(s2) > 2:
        return None
    if electric and not test and len(small := {D.fold(m[1]) for m in _LITTLE.finditer(" ".join(pieces[first + 1:]))}) == 1:
        name = small.pop()
        entry["carga_prueba_C"] = _LITTLE_CHARGE["e" if name == "electron" else "p"]
        taken.append(D.Taken("carga_prueba_C", "Carga que se pone en el punto", f"la de un {name.replace('electron', 'electrón').replace('proton', 'protón').replace('positron', 'positrón')}", float(entry["carga_prueba_C"]), True))
        if "velocidad" in asked and not weight:
            entry["masa_prueba_kg"] = _LITTLE_MASS[name]
            taken.append(D.Taken("masa_prueba_kg", "Masa de lo que se mueve", "la suya, conocida", _LITTLE_MASS[name], True))
    elif test:
        entry["carga_prueba_C" if electric else "masa_prueba_kg"] = test[0].value[0]
        taken.append(D.Taken("carga_prueba_C" if electric else "masa_prueba_kg", "Carga que se pone en el punto" if electric else "Masa de lo que se mueve", test[0].text, test[0].value[0], True))
    if weight:
        entry["masa_prueba_kg"] = weight[0].value[0]
        taken.append(D.Taken("masa_prueba_kg", "Masa de lo que se mueve", weight[0].text, weight[0].value[0], True))
    carried = ("carga_prueba_C" if electric else "masa_prueba_kg") in entry
    if re.search(r"trabajo|fuerza|energia|velocidad", asked) and not carried or electric and not carried:
        return None                                         # el campo solo de unas cargas lo lee ``charges``
    if "velocidad" in asked:
        if "masa_prueba_kg" not in entry or len(s2) != 2:
            return None
        if v2:
            entry["velocidad_inicial_m_s"] = v2[0].value[0]
            taken.append(D.Taken("velocidad_inicial_m_s", "Rapidez al salir", v2[0].text, v2[0].value[0], True))
        elif re.search(r"reposo|se (?:suelta|abandona|deja|libera)|soltamos|dejamos", marked):
            entry["velocidad_inicial_m_s"] = 0.0
            taken.append(D.Taken("velocidad_inicial_m_s", "Rapidez al salir", "sale del reposo", 0.0, True))
        else:
            return None
    elif v2:
        return None
    if len(s2) == 2:
        way = re.search(r"(?:desde|de|del|en|al?)\b[^#]{0,30}#sitio.*?\b(hasta|al?|por|en|hacia)\b[^#]{0,30}#sitio", marked)
        if not way or not re.search(r"trabajo|velocidad", asked) or re.search(r"hasta[^#]{0,30}#sitio.*desde[^#]{0,30}#sitio", marked):
            return None
        here(s2[0], "punto_inicial", "De dónde sale")
        here(s2[1], label="Adónde llega")
        return done("cargas_camino" if electric else "masas_camino", "el trabajo de llevarla de un punto a otro")
    if "trabajo" in asked and not re.search(r"infinito|muy lejos", marked) or re.search(r"(?:hasta (?:el )?|al |hacia el )infinito", marked):
        return None                                         # sin saber de dónde viene, el trabajo no está definido
    here(s2[0])
    return done("cargas" if electric else "masas", "la fuerza y el trabajo del campo")


__all__ = ["BODIES", "bodies"]
