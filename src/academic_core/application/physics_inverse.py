# SPDX-License-Identifier: MIT
"""Enunciados al revés: «un péndulo tarda 2 s, ¿qué longitud tiene?». Lo que se pregunta es un dato de la operación y lo que se da, su resultado.

Se busca el dato probando con el motor (``physics_desk.seek``), que comprueba cada solución. Si no está claro qué se pide o no se encuentra, no se propone nada.
"""

from __future__ import annotations

import math
import re

from academic_core.application import physics_detect as D
from academic_core.application import physics_desk as P
from academic_core.application.physics_terms import term

_ASK = re.compile(r"\b(?:que|cual(?:es)?|cuant[oa]s?|calcula(?:r)?|halla(?:r)?|determina(?:r)?|encuentra|averigua|deduce|obten)\b((?:\s+[a-z0-9]+){1,8})")
#: preguntas que no nombran la magnitud
_MEANS = {"mide": "longitud", "pesa": "masa", "largo": "longitud", "larga": "longitud", "alto": "altura", "lejos": "distancia", "rapido": "velocidad", "deprisa": "velocidad", "dura": "constante"}
#: el resultado que el enunciado cuenta con otras palabras
_TOLD = ((r"llega\w* al suelo (?:en|al cabo de|tras)|tarda\w* .{0,30}(?:suelo|caer)|cae\w* (?:en|durante)", ("tiempo_impacto_suelo_s",)), (r"(?:llega\w* al suelo|choca\w* con el suelo|impacta\w*) (?:a|con)\b", ("velocidad_impacto_m_s",)),
         (r"\btau\b|constante de tiempo", ("tau_s", "tau_us")), (r"imagen", ("posicion_imagen_s_prima_m", "distancia_imagen_s_prime_m")), (r"una vuelta cada|da una vuelta", ("periodo_s",)))
_FIXED = {"g", "g_m_s2", "gravedad_m_s2", "G", "M_central_kg", "R_cuerpo_m", "c"}       # constantes con el valor de siempre: no hace falta avisar
#: si el enunciado no lo dice, lo que se da por supuesto: se sale del suelo, sin empujón, y de través al campo
_PLAIN = {"x0": 0.0, "y0": 0.0, "theta_deg": 90.0}
_SLOW = {"simulacion_calor_2d_explicita", "navier_stokes_canal_2d", "simulacion_calor_1d_explicita"}


def _asked(text: str) -> list[list[str]]:
    """Lo que pregunta cada frase, en palabras con significado."""
    out = []
    for part in re.split(r"[.;:?¿,](?=\s|$)|[?¿]", text):
        for m in _ASK.finditer(D.fold(part)):
            words = [_MEANS.get(w, w) for w in m[1].split()]
            stop = next((i for i, w in enumerate(words) if i and w in ("si", "para", "cuando", "con", "sabiendo", "que")), len(words))
            words = [w for w in words[:stop] if w not in D._STOP and len(w) > 1]
            if words:
                out.append(words)
    return out


def _named(words: list[str], name: str) -> float:
    """Cuánto se parece lo preguntado al nombre de un dato. La primera palabra es la que cuenta."""
    label = {w[:6] for w in D._tokens(name)}

    def said(w: str) -> bool:
        return any(s[:6] in label for s in (w, *D._SAME.get(w, "").split()))
    if not said(words[0]):
        return 0.0
    return 2.0 + sum(map(said, words[1:4])) - 0.2 * len(label)


def _unknown(op: str, entry: dict, text: str) -> list[str]:
    """Los datos por los que se pregunta, del que mejor encaja al que peor."""
    scored = {}
    for words in _asked(text):
        for f in P.movable(op, entry):
            if "." not in f["path"] and (s := _named(words, term(f["path"], op).name)) > 0:
                scored[f["path"]] = max(s, scored.get(f["path"], 0.0))
    return sorted(scored, key=lambda k: -scored[k])


def _known(op: str, case: str, entry: dict, text: str, unknown: str) -> list[tuple[float, int, str, float]]:
    """Las cantidades del enunciado que son un resultado: (parecido, cuál, resultado, valor en su unidad)."""
    try:
        rows = [r for r in P.solve(op, entry, case).rows if not r.given and r.value is not None and r.key != unknown]
    except P.ValidationError:
        return []
    said, out = D.fold(text), []
    told = {k for pattern, keys in _TOLD if re.search(pattern, said) for k in keys}
    inputs = [(f["path"], term(f["path"], op)) for f in P.movable(op, entry, case) if f["path"] != unknown]
    for i, a in enumerate(D.amounts(text)):
        if not a.unit:
            continue
        fits = [D._match(a, t.name, t.symbol, k) for k, t in inputs if D._fits(a, t.unit, k) is not None]
        mine = max(fits, default=0.0)
        only = not fits and len({f'{r.value:.9g}' for r in rows if D._fits(a, r.unit, r.key) is not None}) == 1      # no puede ser otra cosa
        for r in rows:
            v = D._fits(a, r.unit, r.key)
            if v is None:
                continue
            near = max(D._match(a, r.name, r.symbol, r.key), 6.0 if r.key in told else 1.5 if only else 0.0)
            if near >= 1.5 and near > mine:
                out.append((near, i, r.key, math.copysign(v, r.value) if r.key.startswith("velocidad_impacto") else v))
    return sorted(out, key=lambda p: (-p[0], p[1]))


def _leans(op: str, entry: dict, missing: tuple[str, ...], result: str) -> tuple[str, ...]:
    """De los datos que no da el enunciado, los que cambian el resultado conocido y por tanto la solución."""
    base, out = P._outputs(op, entry).get(result), []
    for k in missing:
        v = entry[k]
        if k in _FIXED or isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        now = P._outputs(op, {**entry, k: v + 1 if isinstance(v, int) else 1.1 * v or 0.1}).get(result)
        if now is None or base is None or abs(now - base) > 1e-9 * max(abs(now), abs(base)):
            out.append(k)
    return tuple(out)


def turned(op: str, case: str, text: str, why: str = "") -> D.Reading | None:
    """La lectura al revés de un enunciado, con el dato ya hallado; ``None`` si el enunciado no pregunta por un dato o no se encuentra."""
    if op in _SLOW:
        return None
    for unknown in _unknown(op, P.datos(op, case), text)[:2]:
        entry = D.fill(op, case, text, unknown)[0]
        for _near, i, result, target in _known(op, case, entry, text, unknown)[:3]:
            entry, taken, missing, spare = D.fill(op, case, text, unknown, i)
            if unknown in {t.path for t in taken}:
                continue
            plain = _PLAIN | ({"v0": 0.0} if case == "caida_libre" else {})
            entry = {**entry, **{k: plain[k] for k in missing if k in plain and k != unknown}}
            found = P.seek(op, entry, unknown, result, target).found
            good = [x for x in found if x > 0] or list(found)
            if not good:
                continue
            if missing and abs(good[0] - target) <= 1e-9 * abs(target):      # devuelve el mismo dato que se le da: no ha entendido la pregunta
                continue
            entry = {**entry, unknown: good[0]}
            rows = {r.key: r for r in P.solve(op, entry, case).rows}
            leans = _leans(op, entry, tuple(k for k in missing if k != unknown), result)
            if len(leans) > len(taken) + 1:                  # casi todo sería del ejemplo: no es esa operación
                continue
            back = D.Back(unknown, result, rows[result].name, D.amounts(text)[i].text, tuple(good), leans)
            return D.Reading(op, case, why, entry, taken, tuple(k for k in missing if k != unknown), spare, back)
    return None


__all__ = ["turned"]
