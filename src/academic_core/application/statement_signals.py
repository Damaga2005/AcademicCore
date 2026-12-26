# SPDX-License-Identifier: MIT
"""Preguntas de Señales dichas con palabras: a cuánto hay que muestrear, qué alias sale, el espectro de un pulso, los bits por segundo, la banda de AM y de FM.

Devuelve ``(pantalla, título, laboratorio, datos)`` para ``statement_labs``. Si un número no se sabe de qué es, no se ofrece.
"""

from __future__ import annotations

import re
from fractions import Fraction

_NUM = r"\d+(?:[.,]\d+)?"
_HZ = rf"({_NUM}) ?([kKM]?)[hH][zZ]\b"
_SIZE = {"": 1, "k": 10**3, "M": 10**6}
_COUNT = {"un": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "ocho": "8", "estereo": "2", "estéreo": "2", "mono": "1"}
Asked = tuple[str, str, str, tuple[str, ...]]


def _plain(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else format(float(v), ".12g").replace(".", ",")


def _rates(text: str) -> tuple[list[Fraction], str, list[re.Match]]:
    """Las frecuencias, en la unidad mayor de las que salen."""
    found = list(re.finditer(_HZ, text))
    units = [m[2] if m[2] == "M" else m[2].lower() for m in found]
    unit = max(units, key=_SIZE.__getitem__, default="")
    return [Fraction(m[1].replace(",", ".")) * _SIZE[u] / _SIZE[unit] for m, u in zip(found, units, strict=True)], f"{unit}Hz", found


def _others(text: str, found: list[re.Match]) -> int:
    """Cuántos números hay además de esos."""
    return len(re.findall(r"\d+(?:[.,]\d+)?", text)) - len(found)


def sampled(text: str) -> Asked | None:
    """La frecuencia mínima, o el alias si también se dice a cuánto se muestrea."""
    from academic_core.application import sampling_study as S
    if not re.search(r"(?i)\bmuestre\w*|\bnyquist\b", text):
        return None
    values, unit, found = _rates(text)
    if len(found) not in (1, 2) or _others(text, found):
        return None
    if len(found) == 1:
        top = _plain(values[0])
        if not re.search(r"(?i)m[ií]nim|nyquist|a qu[eé] frecuencia|al menos", text) or re.search(r"(?i)\b(?:se muestrea|muestread[oa]|muestreo) (?:a|de|con) \d", text) or S.band("0", top, "", unit).error:
            return None
        return "nyquist", "La frecuencia de muestreo mínima", "Muestreo y modulación", ("0", top, "", unit)
    rate = [i for i, m in enumerate(found) if re.search(r"(?i)\b(?:muestre\w*|f[ms] ?=)[^\d]{0,25}$", text[:m.start()])]
    if len(rate) != 1 or not re.search(r"(?i)alias|solap|se ve|aparec|qu[eé] frecuencia|recuper", text):
        return None
    tone, fm = f"cos(2π·{_plain(values[1 - rate[0]])}t)", _plain(values[rate[0]])
    return None if S.tones(tone, fm, unit).error else ("alias", "La señal muestreada y dónde aparece", "Muestreo y modulación", (tone, fm, unit))


def bit_rate(text: str) -> Asked | None:
    """Bits por segundo de una señal digitalizada: muestras por bits, y por canales."""
    from academic_core.application import sampling_study as S
    if not re.search(r"(?i)\bbits? por segundo\b|\b(?:tasa|velocidad|r[eé]gimen) (?:de (?:los )?bits|binari\w)|\bbit ?rate\b|\bbps\b", text) or re.search(r"(?i)modulaci|\bcanal de\b|ruido|\bQAM\b|\bPSK\b|minutos?|\bMB\b|compri", text):
        return None
    values, unit, found = _rates(text)
    bits = re.findall(r"(\d{1,2}) bits?\b(?! por segundo)", text)
    many = re.search(r"(?i)\b(\d{1,3}|" + "|".join(_COUNT) + r") canal(?:es)?\b|\b(est[eé]reo|mono)\b", text)
    count = "1" if many is None else _COUNT.get((many[1] or many[2]).lower(), many[1])
    if len(found) != 1 or len(bits) != 1 or _others(text, found) != 1 + bool(many and (many[1] or "").isdigit()):
        return None
    given = (count, _plain(values[0] / 2), _plain(values[0]), bits[0], "0", unit)
    return None if S.turns(given[0], given[1], given[2], given[3], given[4], given[5]).error else ("turns", "Los bits por segundo que salen", "Muestreo y modulación", given)


def modulated(text: str) -> Asked | None:
    """La banda de una AM o una FM con un tono."""
    from academic_core.application import analog_modulation_study as A
    kind = [k for k, how in (("fm", r"\bFM\b|(?i:modulaci[oó]n (?:de|en) frecuencia)"), ("am", r"\bAM\b|(?i:modulaci[oó]n (?:de|en) amplitud)")) if re.search(how, text)]
    if len(kind) != 1 or not re.search(r"(?i)ancho de banda|\bbanda\b|carson|[ií]ndice", text):
        return None
    values, unit, found = _rates(text)
    if _others(text, found) or len(set(m.start() for m in found)) != len(found):
        return None
    given: dict[str, Fraction] = {}
    for v, m in zip(values, found, strict=True):
        near = re.split(r"[,;.]| y | con ", text[:m.start()])[-1].lower()
        key = next((k for k, how in (("fc", r"portadora"), ("depth", r"desviaci|\bdf\b|δf"), ("fm", r"modulador|mensaje|tono|se[ñn]al|moduladora|audio")) if re.search(how, near)), None)
        if key is None or key in given:
            return None
        given[key] = v * _SIZE[unit[:-2]]
    if "fm" not in given or (kind[0] == "fm") != ("depth" in given):
        return None
    carrier = given.get("fc", max(given["fm"], given.get("depth", Fraction(0))) * 100)
    entry = (kind[0], "1", _plain(carrier), _plain(given["fm"]), _plain(given["depth"]) if kind[0] == "fm" else "0,5", "1", "")
    return None if A.study(*entry).error else ("modulated", f"Una {kind[0].upper()}: su banda y sus rayas" + ("" if "fc" in given else ", con una portadora cualquiera"), "Comunicaciones", entry[:5])


def butterworth(text: str) -> Asked | None:
    """Un Butterworth analógico del que se dan el orden y el corte: justo ahí pierde 3 dB."""
    from academic_core.application import filter_design as D
    kind = re.findall(r"(?i)\bpaso[ -]?(bajo|alto)s?\b", text)
    if not re.search(r"(?i)\bbutterworth\b", text) or len(kind) != 1 or re.search(r"(?i)\bdigital\b|\bFIR\b|\bIIR\b|muestre|\bf[ms] ?=", text):
        return None
    values, unit, found = _rates(text)
    order = re.search(r"(?i)\b(?:orden|de) (\d{1,2})(?:[ºo°]? orden)?\b(?! ?[kM]?Hz)", text) or re.search(r"(?i)\b(\d{1,2})[ºo°]? orden\b", text)
    if len(found) != 1 or order is None or _others(text, found) != 1:
        return None
    mode, corner = f"paso_{kind[0].lower()}", values[0] * _SIZE[unit[:-2]]
    far = corner * 10 if mode == "paso_bajo" else corner / 10            # a una década; con el orden puesto no decide nada
    given = (mode, _plain(corner), _plain(far), "3,0103", "20", "0", order[1])
    texts = dict(zip(("fp", "fs", "ap", "as", "spare", "n"), given[1:], strict=True))
    return None if D.design(mode, {**D.usual(mode), "tipo": "butterworth", **texts}).error else ("filter", f"Un Butterworth paso {kind[0].lower()} de orden {order[1]}, con sus piezas", "Analógico y filtros", given)


def pulse(text: str) -> str | None:
    """«un pulso rectangular de ancho 2 y altura 3» → 3Π(t/2)."""
    m = re.fullmatch(rf"(?i)(?:un |el )?(?:pulso|puerta|ventana|pico) (rectangular|cuadrad[oa]|triangular)(?: centrad[oa](?: en (?:0|el origen|cero))?)?,? (?:de|con) (?:un |una )?(?:(?:ancho|anchura|duraci[oó]n|base|longitud)(?: total)? (?:de )?)?({_NUM})(?: ?(?:s|segundos?))?(?:,? (?:y|con|de) (?:una )?(?:altura|amplitud)(?: de)? ({_NUM}))?", text.strip())
    if not m:
        return None
    wide = Fraction(m[2].replace(",", "."))
    if m[1].lower().startswith("tri"):                      # Λ(t) va de −1 a 1
        wide /= 2
    high = "" if m[3] is None or Fraction(m[3].replace(",", ".")) == 1 else m[3]
    return f"{high}{'Λ' if m[1].lower().startswith('tri') else 'Π'}(t/{_plain(wide)})" if wide else None


__all__ = ["bit_rate", "butterworth", "modulated", "pulse", "sampled"]
