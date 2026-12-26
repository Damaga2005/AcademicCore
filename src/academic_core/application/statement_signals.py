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


def chebyshev(text: str) -> Asked | None:
    """Un Chebyshev tipo I analógico cuando se dan orden, corte y rizado en banda de paso (dB)."""
    from academic_core.application import filter_design as D
    kind = re.findall(r"(?i)\bpaso[ -]?(bajo|alto)s?\b", text)
    if not re.search(r"(?i)\bchebyshev\b", text) or len(kind) != 1 or re.search(r"(?i)\bdigital\b|\bFIR\b|\bIIR\b|muestre|\bf[ms] ?=", text):
        return None
    values, unit, found = _rates(text)
    order = re.search(r"(?i)\b(?:orden|de) (\d{1,2})(?:[ºo°]? orden)?\b(?! ?[kM]?Hz)", text) or re.search(r"(?i)\b(\d{1,2})[ºo°]? orden\b", text)
    ripple = re.search(rf"(?i)(?:rizado|ap|banda de paso)[^\d]{{0,16}}({_NUM}) ?dB\b|({_NUM}) ?dB\b(?=[^\d]{{0,16}}rizado)", text)
    if len(found) != 1 or order is None or ripple is None:
        return None
    ap = (ripple[1] or ripple[2]).replace(".", ",")
    mode, corner = f"paso_{kind[0].lower()}", values[0] * _SIZE[unit[:-2]]
    far = corner * 10 if mode == "paso_bajo" else corner / 10
    given = (mode, _plain(corner), _plain(far), ap, "20", "0", order[1])
    texts = dict(zip(("fp", "fs", "ap", "as", "spare", "n"), given[1:], strict=True))
    return None if D.design(mode, {**D.usual(mode), "tipo": "chebyshev1", **texts}).error else ("chebyshev", f"Un Chebyshev paso {kind[0].lower()} de orden {order[1]} y {ap} dB de rizado", "Analógico y filtros", given)


def fir_taps(text: str) -> Asked | None:
    """Un filtro FIR por número de coeficientes, frecuencia de corte y frecuencia de muestreo."""
    from academic_core.application import filter_study as F
    if not re.search(r"(?i)\bFIR\b", text):
        return None
    kind_m = re.findall(r"(?i)\bpaso[ -]?(bajo|alto)s?\b", text)
    if len(kind_m) != 1:
        return None
    taps = re.search(r"(?i)\b(\d{1,3}) ?(?:coeficientes?|taps?|muestras?)\b|\b(?:orden|longitud|N ?=) ?(\d{1,3})\b", text)
    values, unit, found = _rates(text)
    if taps is None or len(found) != 2:
        return None
    n_taps = taps[1] or taps[2]
    fs_idx = [i for i, m in enumerate(found) if re.search(r"(?i)(?:muestre\w*|f[ms] ?=)[^\d]{0,16}$", text[:m.start()])]
    if len(fs_idx) != 1:
        return None
    fs_val = values[fs_idx[0]] * _SIZE[unit[:-2]]
    fc_val = values[1 - fs_idx[0]] * _SIZE[unit[:-2]]
    if fc_val <= 0 or fs_val <= 2 * fc_val:
        return None
    kind = "lowpass" if kind_m[0].lower() == "bajo" else "highpass"
    keep = _plain(fc_val)
    stop_val = min(fc_val * Fraction(3, 2), (fs_val / 2) * Fraction(9, 10)) if kind == "lowpass" else fc_val * Fraction(2, 3)
    stop = _plain(stop_val)
    fm = _plain(fs_val)
    res = F.study(kind, keep, stop, "1", "40", fm, "hamming", n_taps, "", "")
    return None if res.error else ("filter_fir", f"Filtro FIR paso {kind_m[0].lower()} de {n_taps} coeficientes", "Diseñar un filtro", (kind, fm, keep, stop, n_taps))


def shannon(text: str) -> Asked | None:
    """Capacidad de Shannon de un canal con ancho de banda B y relación señal-ruido en dB."""
    from academic_core.application import digital_link_study as D
    if not re.search(r"(?i)\bshannon\b|capacidad de(?:l)? canal", text):
        return None
    values, unit, found = _rates(text)
    snr = re.search(rf"(?i)(?:snr|s/n|relaci[oó]n se[ñn]al[ /-](?:a )?ruido)[^\d]{{0,16}}({_NUM}) ?dB\b|({_NUM}) ?dB\b", text)
    if len(found) != 1 or snr is None:
        return None
    band_hz = _plain(values[0] * _SIZE[unit[:-2]])
    snr_db = (snr[1] or snr[2]).replace(".", ",")
    res = D.study("qpsk", "1000", "0,5", snr_db, "0,00001", band_hz)
    return None if res.error else ("shannon", f"Capacidad de Shannon en {band_hz} Hz con SNR de {snr_db} dB", "Comunicaciones", (band_hz, snr_db))


def fourier_series_words(text: str) -> Asked | None:
    """«Serie de Fourier de una onda cuadrada de periodo 2 s» → señal base + periodo."""
    from academic_core.application import fourier_study as S
    if not re.search(r"(?i)serie de fourier", text):
        return None
    per = re.search(rf"(?i)per[ií]odo(?: de| T ?=)? ?({_NUM})(?: ?(?:s|segundos?))?", text)
    if per is None:
        return None
    T = Fraction(per[1].replace(",", "."))
    if T <= 0:
        return None
    amp_m = re.search(rf"(?i)(?:amplitud|altura)(?: de)? ?({_NUM})", text)
    amp = "" if amp_m is None or Fraction(amp_m[1].replace(",", ".")) == 1 else amp_m[1].replace(".", ",")
    if re.search(r"(?i)\bcuadrad[ao]\b", text):
        sig = f"{amp}Π(t/{_plain(T / 2)})"
    elif re.search(r"(?i)\btriangular\b", text):
        sig = f"{amp}Λ(t/{_plain(T / 2)})"
    elif (w := re.search(rf"(?i)(?:ancho|anchura|duraci[oó]n)(?: de)? ?({_NUM})", text)):
        sig = f"{amp}Π(t/{w[1].replace('.', ',')})"
    else:
        return None
    p_str = _plain(T)
    return None if S.study(sig, p_str, "s").error else ("fourier_periodic", f"Serie de Fourier (T = {p_str} s) y espectro", "Señales y Fourier", (sig, p_str))


def inverse_fourier(text: str) -> Asked | None:
    """Transformada inversa de Fourier de pares clásicos por dualidad: Π(f/B) ↔ B·sinc(Bt), sinc(f/B) ↔ B·Π(Bt)."""
    from academic_core.application import fourier_study as S
    m = re.search(r"(?i)(?:transformada inversa de fourier|antitransformada(?: de fourier)?|fourier inversa)(?: de)?\s*:?\s*(?:X\(f\)\s*=\s*)?(.+?)\s*[.?]?$", text.strip())
    if not m:
        return None
    expr = m[1].strip().replace(" ", "")
    if r := re.fullmatch(rf"(?i)(?:({_NUM})[·*]?)?(?:Π|rect)\(f/({_NUM})\)", expr):
        a = Fraction((r[1] or "1").replace(",", "."))
        b = Fraction(r[2].replace(",", "."))
        sig = f"{_plain(a * b)}·sinc({_plain(b)}t)"
    elif r := re.fullmatch(rf"(?i)(?:({_NUM})[·*]?)?sinc\(({_NUM})[·*]?f\)", expr):
        a = Fraction((r[1] or "1").replace(",", "."))
        b = Fraction(r[2].replace(",", "."))
        sig = f"{_plain(a / b)}·Π(t/{_plain(b)})"
    else:
        return None
    return None if S.study(sig).error else ("fourier", f"Transformada inversa: x(t) = {sig}", "Señales y Fourier", (sig,))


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


__all__ = ["bit_rate", "butterworth", "chebyshev", "fir_taps", "fourier_series_words", "inverse_fourier", "modulated", "pulse", "sampled", "shannon"]
