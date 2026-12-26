# SPDX-License-Identifier: MIT
"""Un enunciado pegado de unos apuntes, dejado como lo esperan los lectores de frases: sin «Ejercicio 3.» ni «(2 puntos)», con espacios sencillos,
con «¿…?» en las preguntas y con la pregunta detrás de los datos.

No cambia ningún dato ni quita ninguna frase: solo la etiqueta y la puntuación del ejercicio, que tienen números que se tomarían por datos.
"""

from __future__ import annotations

import re

from academic_core.application.statement_parts import parts

_LABEL = re.compile(r"^\s*(?:(?:ejercicio|problema|pregunta|cuesti[oó]n|actividad|ejemplo|ej|prob)\.?\s*(?:n(?:[.ºo°]|úm\.?)*\s*)?[A-Z]?\d{1,3}(?:[.\-]\d{1,3})*\s?[a-z]?\s*(?:[.:)]\s*[\-–—]?|[\-–—])|\d{1,3}(?:\.\d{1,3})*\s?(?:\.[\-–—]|[.)º]|\)\.)(?=\s+[A-ZÁÉÍÓÚ¿¡]))\s+", re.IGNORECASE)
_MARK = re.compile(r"\s*[\[(]\s*\d+(?:[.,]\d+)?\s*(?:puntos?|ptos?\.?|pts?\.?)\s*[\])]\.?", re.IGNORECASE)
_WORDS = r"(?:[Qq]ué|[Cc]uál(?:es)?|[Cc]uánt[oa]s?|[Dd]ónde|[Cc]ómo|[Cc]uándo|[Qq]uién)"
_ASKS = re.compile(rf"(?:(?:[AaDd]|[Cc]on|[Ee]n|[Pp]or|[Hh]asta|[Dd]esde|[Dd]e|[Pp]ara|[Ss]obre|[Hh]acia|[Yy])\s+)?{_WORDS}\b|(?:Cual(?:es)?|Cuant[oa]s?|Donde|Cuando se|Como de)\b(?=\s+\w)")
_ORDERS = re.compile(r"(?:¿|(?:Calcul|Hall|Determin|Averigu|Obt[eé]n|Encuentr|Indic|Expres|Estim)\w*\b)")
_SENTENCE = re.compile(r"(?<=[.;?!])\s+(?=[A-ZÁÉÍÓÚÑ¿¡])")


def _asked(sentence: str) -> str:
    """«Qué fuerza sale» → «¿Qué fuerza sale?», si la frase empieza preguntando."""
    if "¿" in sentence:
        return sentence if "?" in sentence else sentence.rstrip(" .") + "?"
    if _ASKS.match(sentence):
        return "¿" + sentence.rstrip(" .?") + "?"
    if sentence.endswith("?") and (m := re.search(rf"(?<=[,:;]\s){_ASKS.pattern}[^,;:]*\?$", sentence)):      # «si pesa 3 kg, qué fuerza hace?»
        return f"{sentence[:m.start()]}¿{sentence[m.start():]}"
    return sentence


def bare_statement(raw: str) -> str:
    lines = [re.sub(r"[ \t\u00a0\u2009\u202f]+", " ", t).strip() for t in raw.strip().split("\n")]
    text = "\n".join(lines)
    if len(lines) > 1 and _ORDERS.search(text) and all(re.search(r"[.?:;,]$", a) or re.match(r"[a-záéíóúñ]{2}", b) for a, b in zip(lines, lines[1:], strict=False) if a and b):
        text = " ".join(t for t in lines if t)               # un párrafo partido al copiarlo; un programa o un sistema, uno por línea, se dejan
    if "\n" in text:                                         # un programa o un sistema: ni un espacio menos
        return raw
    if (m := _LABEL.match(text)) and len(text) - m.end() > 12 and not (parts(text) and re.match(r"\s*\d", text)):      # «1) … 2) …» son apartados
        text = text[m.end():]
    text = _MARK.sub("", text).strip()
    if len(text) < 25:
        return text
    sentences = [_asked(s) for s in _SENTENCE.split(text)]
    asks = [k for k, t in enumerate(sentences) if _ORDERS.search(t)]
    if len(asks) == 1 and (k := asks[0]) < len(sentences) - 1 and _ORDERS.match(sentences[k]) and sentences[k][-1] in ".?":
        after = sentences[k + 1:]
        if any(re.search(r"\d", t) for t in after) and not re.match(r"(?:Datos?|Nota|Constantes?)\b", after[0]):
            sentences = [*sentences[:k], *after[:-1], after[-1] if after[-1][-1] in ".;?!" else after[-1] + ".", sentences[k]]
    return " ".join(sentences)


_D = r"(?<![\w.,])[-−]?\d+(?:[.,]\d+)?(?![\d]|[.,]\d)"
_LIST = re.compile(rf"{_D}(?:(?:\s*;\s*|,\s+|\s+(?:y|e)\s+){_D})+")
_SUMMARIES = re.compile(r"\b(?:medias?|promedio|medianas?|modas?|varianzas?|cuasivarianzas?|desviaci[oó]n(?:es)?|cuartil(?:es)?|percentil(?:es)?|rangos?|coeficiente de variaci[oó]n|datos)\b", re.IGNORECASE)


#: donde las cantidades son probabilidades o parámetros: «B(10, 0,3)», «probabilidades 0,2, k, 0,3»
_CHANCES = re.compile(r"\b[BNX]\s*\(|~|\b(?:binomial|normal|probabilidad(?:es)?|entrop[ií]a|markov|esperanza|uniforme|exponencial|poisson)\b", re.IGNORECASE)
_LISTED = re.compile(rf"(?:{_D}|\b[a-zA-Z]\b)(?:(?:\s*;\s*|,\s+|\s+(?:y|e)\s+)(?:{_D}|\b[a-zA-Z]\b))+")
_CHANCE = re.compile(r"((?:\bP\s*\([^()]*\)|\b[pP])\s*=\s*|\bprobabilidad(?: de)? )0,(\d+)(?![\d]|,\d)")


def decimal_commas(text: str) -> str:
    """«media de 12,5; 13; 14,5»: en una lista separada con «;», «, » o «y», la coma pegada entre dos cifras es la de los decimales."""
    summary, chances = _SUMMARIES.search(text), _CHANCES.search(text)
    if chances:
        text = _CHANCE.sub(r"\g<1>0.\2", text)
    if not summary and not chances:
        return text
    return (_LISTED if chances else _LIST).sub(lambda m: re.sub(r"(?<=\d),(?=\d)", ".", m[0]), text)


_SMALL = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10}
_COUNTED = r"(?<![\w.,])(?:(?P<n>\d+|" + "|".join(_SMALL) + r") )?"
_AND_HALF = re.compile(rf"(?i){_COUNTED}(?P<u>horas?|h|minutos?|min|segundos?|días?|dias?|años?|kilos?|kilogramos?|litros?|metros?|kilómetros?|kilometros?|toneladas?|vueltas?) y (?P<p>medi[oa]|(?:un )?cuarto|tres cuartos)\b(?! de\b)")
_QUARTERS = re.compile(r"(?i)\b(?P<k>un|tres) cuartos? de (?P<u>hora|litro|kilo)\b")
_CLOCK = re.compile(r"(?i)(?<!\blas )(?<!\bla )(?<![\d:.,])(\d{1,2}):([0-5]\d)(?::([0-5]\d))? ?(h(?:oras?)?|min(?:utos?)?)\b")
_MINUTES = r"min(?:utos?)?"
_SECONDS = r"s(?:egundos?|eg)?"
_PIECES = re.compile(rf"(?i)(?<![\w.,])(?:(\d{{1,3}}) ?h(?:oras?)? (?:y )?)?(\d{{1,3}}) ?{_MINUTES} (?:y )?(\d{{1,2}}) ?{_SECONDS}\b(?!/)|(?<![\w.,])(\d{{1,3}}) ?h(?:oras?)? (?:y )?(\d{{1,2}}) ?{_MINUTES}\b(?!/)")


#: lo que mide cada una, exacto; «pies» no está: también son los de una persona
_FOREIGN = {r"millas? n[aá]uticas?": (1.852, "km"), r"millas? por hora": (1.609344, "km/h"), "mph": (1.609344, "km/h"), "millas?": (1.609344, "km"), "nudos?": (1.852, "km/h"), "pulgadas?": (2.54, "cm")}


def whole_amounts(text: str) -> str:
    """Una cantidad dicha en trozos, en uno solo: «2 horas y media» → «2,5 horas», «3 min 26 s» → «206 s», «1:30 h» → «90 min»."""
    def half(m: re.Match) -> str:
        n = _SMALL.get((m["n"] or "un").lower()) or int(m["n"])
        part = 0.5 if m["p"].lower().startswith("medi") else 0.75 if m["p"].lower().startswith("tres") else 0.25
        return f"{n + part:g}".replace(".", ",") + f" {m['u']}"

    def clock(m: re.Match) -> str:
        a, b, c = int(m[1]), int(m[2]), m[3]
        if m[4].lower().startswith("h"):
            return f"{a * 3600 + b * 60 + int(c)} s" if c else f"{a * 60 + b} min"
        return m[0] if c else f"{a * 60 + b} s"

    def pieces(m: re.Match) -> str:
        if m[4]:
            return f"{int(m[4]) * 60 + int(m[5])} min" if int(m[5]) < 60 else m[0]
        return f"{int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])} s" if int(m[3]) < 60 else m[0]
    text = _QUARTERS.sub(lambda m: (f"{15 if m['k'].lower() == 'un' else 45} min" if m["u"].lower() == "hora" else f"{0.25 if m['k'].lower() == 'un' else 0.75} {m['u']}".replace(".", ",")), text)
    text = re.sub(r"(?i)\b(\d)/(\d{1,2}) de hora\b", lambda m: f"{60 * int(m[1]) // int(m[2])} min" if int(m[2]) and 60 * int(m[1]) % int(m[2]) == 0 else m[0], text)
    for name, (k, unit) in _FOREIGN.items():
        text = re.sub(rf"(?i)(?<![\w.,])(\d+(?:[.,]\d+)?) ?{name}\b", lambda m, k=k, unit=unit: f"{float(m[1].replace(',', '.')) * k:.10g} {unit}".replace(".", ","), text)
    return _PIECES.sub(pieces, _CLOCK.sub(clock, _AND_HALF.sub(half, text)))


__all__ = ["bare_statement", "decimal_commas", "whole_amounts"]
