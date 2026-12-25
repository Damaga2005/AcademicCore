# SPDX-License-Identifier: MIT
"""Enunciados cortos de recuento y de datos: comités con hombres y mujeres, las palabras que salen de unas letras, una carta que no sea figura, valores que «aparecen» unas veces, una proporción de una encuesta, un triángulo con sus letras y el volumen de lo que se gira."""

from __future__ import annotations

import re

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_chance import _CARD, _K, _int
from academic_core.application.math_phrases_discrete import _anagrams

_N = r"\d+(?:[.,]\d+)?"


def _teams(t: str) -> list[Guess]:
    """«¿Cuántos comités de 3 hombres y 2 mujeres se pueden formar con 7 hombres y 5 mujeres?»"""
    if not re.search(r"\b(?:cuant[oa]s|de cuantas (?:formas|maneras))\b", t) or re.search(r"\b(?:al menos|como mucho|como minimo|como maximo|mas de|menos de|president|cargo|orden|fila|sentar|probabilidad|no|sin|o)\b", t):
        return []
    said = [(_int(n), w) for n, w in re.findall(rf"\b(?!una? )({_K}) (?!personas|miembros|jugadores|cartas|componentes)([a-zñ]{{4,}})\b", t)]
    kinds = [w for _n, w in said]
    if len(said) != 4 or kinds[:2] != kinds[2:] and kinds[:2] != kinds[:1:-1] or kinds[0] == kinds[1]:
        return []
    first, second = said[:2], dict((w, n) for n, w in said[2:])
    parts = re.split(r"\b(?:con|de un (?:grupo|total|equipo) (?:de|con)|de entre|entre|a partir de|hay|tenemos|si hay)\b", t)
    if len(parts) < 2 or len(re.findall(rf"\b{_K} (?:{'|'.join(set(kinds))})\b", parts[-1])) != 2 and not re.search(r"\b(?:hay|tenemos)\b", t):
        return []
    few, many = (first, second) if all(n <= second[w] for n, w in first) else (said[2:], dict((w, n) for n, w in first))
    if any(not 0 <= n <= many[w] for n, w in few) or (total := re.search(rf"\b({_K}) (?:personas|miembros|jugadores|componentes)\b", t)) and _int(total[1]) not in (sum(n for n, _w in few), sum(many.values())):
        return []
    return [Guess("simplificar", "*".join(f"binomial({many[w]}, {n})" for n, w in few), "Se eligen por separado y se multiplica: " + " y ".join(f"{n} de {many[w]} {w.replace('ninos', 'niños').replace('ninas', 'niñas')}" for n, w in few))]


def _all_the_letters(t: str) -> list[Guess]:
    m = re.search(r"\bcuantas (?:palabras|ordenaciones|reordenaciones)(?: (?:distintas|diferentes))?(?:,? (?:con (?:o sin )?|tengan o no )sentido(?: o no)?,?)? (?:se (?:pueden )?(?:formar|escribir|obtener|hacer|forman)|pueden (?:formarse|escribirse)|hay|podemos formar) con (?:todas )?las letras de (?:la palabra )?[«\"']?([a-zñ]{2,25})[»\"']?$", t)
    return _anagrams({"w": m[1]}) if m else []


def _card_but_not(t: str) -> list[Guess]:
    """«Que sea de oros y no sea figura»; «que no sea ni copas ni figura»."""
    if not re.search(r"\b(?:baraja|naipe)\b", t) or re.search(r"\b(?:sabiendo|dos|tres|cuatro|cinco|o)\b", t):
        return []
    deck = 52 if re.search(r"\b(?:francesa|inglesa|poker|52)\b", t) else 40
    q = re.search(r"\bprobabilidad de (?:que (?:una carta )?|sacar |obtener )(.*)", re.sub(r"\b(?:de (?:una |la )?)?baraja(?: (?:espanola|francesa|inglesa|de poker))?|\bde (?:40|52) cartas\b", " ", t))
    if not q or re.search(r"\d", q[1]):
        return []
    traits, no = [], False
    for w in re.findall(r"[a-z]+", q[1]):
        if w in ("no", "ni"):
            no = True
        elif w in ("y", "pero"):
            no = False
        elif w in _CARD:
            traits.append(("no " if no else "") + _CARD[w])
        elif w not in ("sea", "salga", "de", "del", "palo", "una", "un", "la", "el", "carta", "sean", "tampoco", "que"):
            return []
    if not 1 <= len(traits) <= 3 or not any(x.startswith("no ") for x in traits):
        return []
    if {x.removeprefix("no ") for x in traits} & {"corazones", "diamantes", "picas", "tréboles", "Q", "J", "roja", "negra"}:
        deck = 52
    return [Guess("probabilidad", {"calculo": "carta", "baraja": deck, "rasgos": traits, "junta": "y"}, f"Casos favorables entre casos posibles, con la baraja de {deck}")]


_LIST = rf"{_N}(?:\s*[,;]\s*{_N})*\s*[,;]?\s+(?:y|e)\s+{_N}|{_N}(?:\s*[,;]\s*{_N})+"


def _appear(t: str) -> list[Guess]:
    """«Las notas 4, 5 y 6 aparecen 2, 6 y 8 veces»."""
    m = re.search(rf"(?P<xs>{_LIST}) (?:aparecen|se repiten|salen|salieron|se han repetido|han salido)(?: respectivamente)?,? (?P<ws>{_LIST}) veces", t)
    if not m or re.search(r"\d", t[: m.start()] + t[m.end():]):
        return []
    xs, ws = ([v.replace(",", ".") for v in re.findall(_N, re.sub(r",\s+", " ; ", m[k]))] for k in ("xs", "ws"))
    if len(xs) != len(ws) or any("." in w for w in ws):
        return []
    asked = set(re.findall(r"\b(moda|mediana|media|varianza|desviacion|cuartil\w*|rango)\b", t[m.end():] + " " + t[: m.start()]))
    if not asked:
        return []
    only = {"moda": "moda", "mediana": "mediana", "media": "media"}.get(next(iter(asked))) if len(asked) == 1 else None
    return [Guess("estadistica", {"datos": xs, "frecuencias": [int(w) for w in ws]} | ({"pide": only} if only else {}), "Unos datos con las veces que sale cada uno")]


def _poll(t: str) -> list[Guess]:
    """«Una encuesta a 400 personas da una proporción de 0,45. Intervalo de confianza al 95 %»."""
    if not re.search(r"\bintervalo de confianza\b", t) or re.search(r"\b(?:media|desviacion|error|amplitud|varianza)\b", t):
        return []
    n = re.findall(r"\b(?:muestra|encuesta|sondeo)[a-z ]*? (?:a|de|con|entre) (\d+)\b", t)
    p = re.findall(rf"\bproporcion(?: muestral| observada)?(?: (?:de|es|es de|del|=|igual a))* ({_N}) ?(%|por ciento)?", t)
    level = re.findall(rf"(?:\bal |\bdel |confianza (?:de |del )?(?:un )?)({_N}) ?(?:%|por ciento)", t)
    if len(n) != 1 or len(p) != 1 or len(set(level)) > 1 or len(re.findall(_N, t)) != 2 + (1 if level else 0):
        return []
    v = float(p[0][0].replace(",", ".")) / (100 if p[0][1] else 1)
    if not 0 < v < 1:
        return []
    conf = f"{float(level[0].replace(',', '.')) / 100:.10g}" if level else "0.95"
    return [Guess("intervalo_confianza", {"parametro": "proporcion", "n": n[0], "p": f"{v:.10g}", "nivel": conf}, "El intervalo de confianza de una proporción, por la aproximación normal" + ("" if level else "; al 95 %, porque no se dice otra confianza"))]


READERS = (_teams, _all_the_letters, _card_but_not, _appear, _poll)


# -- estas miran mayúsculas y fórmulas, así que leen el texto tal cual
def lettered_triangle(raw: str) -> list[Guess]:
    """«Un triángulo tiene a = 5, b = 7 y el ángulo C = 60°. Calcula el lado c»: los datos, por su letra."""
    if not re.search(r"tri[aá]ngulo", raw, re.IGNORECASE) or re.search(r"rect[aá]ngulo|is[oó]sceles|equil[aá]tero|semejante|altura|mediana|bisectriz|\brad\b|π|\bpi\b", raw, re.IGNORECASE):
        return []
    out: dict[str, object] = {}
    left = raw
    for m in re.finditer(rf"(?<![A-Za-z])([abcABC])\s*(?:=|mide|vale)\s*({_N})\s*(°|º|grados)?", raw):
        if m[1] in out or bool(m[3]) != m[1].isupper():
            return []
        v = m[2].replace(",", ".")
        out[m[1]] = int(v) if v.isdigit() else v
        left = left.replace(m[0], " ", 1)
    if len(out) != 3 or not any(k.islower() for k in out) or re.search(r"\d", left):
        return []
    return [Guess("triangulo", out, "Un triángulo a partir de tres datos" + ("; los ángulos, en grados" if any(k.isupper() for k in out) else ""))]


_AXIS = r"(?:alrededor|en torno|respecto)\s+(?:del?|al?)\s*(?:eje\s+)?(?:de (?:abscisas|ordenadas)|[oO]?[xXyY])"
_BETWEEN = r"(?:entre|desde|de)\s+(?:x\s*=\s*)?(?P<a>[^\s,;]+)\s+(?:y|a|hasta)\s+(?:x\s*=\s*)?(?P<b>[^\s,;.]+)"


def turned(raw: str) -> list[Guess]:
    """«Volumen (del cuerpo) que se genera al girar y = x² entre 0 y 2 alrededor del eje X», en cualquier orden."""
    from academic_core.application.math_phrases import _volume
    from academic_core.application.math_phrases_base import readable

    m = re.search(r"\bvolumen\b[^=]*?\b(?:gir\w+|rotar|revoluci[oó]n de)\s+(?:la |el )?(?:gr[aá]fica |curva |funci[oó]n |regi[oó]n bajo |[aá]rea bajo )*(?:de |la )*(?:y|f\s*\(x\))\s*=\s*(?P<f>.+)", raw, re.IGNORECASE)
    if not m:
        return []
    rest = m["f"].strip(" .?")
    axis, ends = re.search(_AXIS, rest, re.IGNORECASE), re.search(_BETWEEN, rest)
    if not axis or not ends:
        return []
    f = rest[: min(axis.start(), ends.start())].strip(" ,")
    left = rest.replace(axis[0], " ").replace(ends[0], " ").replace(f, " ", 1)
    if re.search(r"[^\s,.]", left) or not readable(f) or re.search(r"[=;]|\by\b", f):
        return []
    y = re.search(r"ordenadas|[yY]$", axis[0])
    return _volume({"f": f, "a": ends["a"], "b": ends["b"], "axis": "y" if y else "x"})


__all__ = ["READERS", "lettered_triangle", "turned"]
