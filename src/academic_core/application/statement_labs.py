# SPDX-License-Identifier: MIT
"""Lo escrito en el buscador que es de Lógica digital, de Señales o de Control: una función lógica, ``y[n] = …``, una convolución, ``G(s) = …``.

Se reconoce por cómo está escrito y se comprueba con el lector de su pantalla: si él no lo entiende, no se ofrece.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator

from academic_core.application.palette import SOLVE, Entry
from academic_core.application.statement_logic import digital
from academic_core.application.statement_signals import (
    bit_rate,
    butterworth,
    chebyshev,
    fir_taps,
    fourier_series_words,
    inverse_fourier,
    modulated,
    pulse,
    sampled,
    shannon,
)
from academic_core.application.statement_tools import tools
from academic_core.errors import AcademicCoreError

_VERB = r"(?:calcula|halla|haz|dibuja|resuelve|obt[eé]n|simplifica|minimiza|analiza|estudia)?\s*"
_SEQUENCE = r"\{[^{}]*\}|[^{}]*?\[[^\[\]]*n[^\[\]]*\][^{}]*?"
#: lo que solo se escribe en álgebra de Boole
_LOGICAL = re.compile(r"[ΣΠ∑∏]\s*[mM]?\s*\(|\bm\s*\(\s*\d+\s*,|\b(?:AND|OR|NOT|XOR|NAND|NOR|XNOR)\b|[⊕¬]|[A-Z)]['’′]|\bkarnaugh\b|\btabla de verdad\b|\bfunci[oó]n (?:l[oó]gica|booleana)\b")


def _entry(kind: str, title: str, where: str, *args: str) -> Entry:
    return Entry(SOLVE, title, f"Resolver lo que has escrito · {where}", f"tell:{kind}|{json.dumps(args, ensure_ascii=False)}", "enunciado")


def _logic(text: str) -> Entry | None:
    from academic_core.application.logic_table import read
    body = re.sub(rf"(?i)^{_VERB}(?:(?:el mapa de |la |una )?(?:por )?(?:karnaugh|tabla de verdad|funci[oó]n(?: l[oó]gica| booleana)?)(?: de| para)?\s*:?\s*)*", "", text)
    capitals = re.fullmatch(r"(?:[A-Z][A-Za-z0-9]?\s*=)?[A-Z01\s()+·*]+", body) is not None and re.search(r"[+·*]", body) is not None and re.search(r"[A-Z]", body.partition("=")[2] or body)
    if not (_LOGICAL.search(text) or capitals) or not 1 <= len(read(body).names):
        return None
    return _entry("logic", "Una función lógica: su tabla, su mapa y la forma más simple", "Lógica digital", body)


def _system(text: str) -> Entry | None:
    from academic_core.application.discrete_system import study
    text = re.sub(r"(?<=\S)\s*[,.;]?\s*¿[^?]*\?\s*$", "", text).rstrip("? ")         # «…, ¿es estable?»: la pantalla lo dice
    m = re.search(r"\b(?:y|h)\s*\[\s*n\s*\]\s*=.*|\bH\s*\(\s*z\s*\)\s*=.*", text)
    if not m or study(m[0], "u[n]").error:
        return None
    return _entry("system", "Un sistema discreto: H(z), polos, respuesta y salida", "Sistemas discretos", m[0])


def _convolution(text: str) -> Entry | None:
    from academic_core.application.convolution_study import study
    head = rf"(?i){_VERB}(?:la )?(convoluci[oó]n|correlaci[oó]n|convoluciona|correlaciona)(?: (?:de|entre))?\s*:?\s*"
    if own := re.fullmatch(rf"(?i){_VERB}(?:la )?autocorrelaci[oó]n(?: de)?\s*:?\s*({_SEQUENCE})\s*[.?]?", text):
        text = f"correlación de {own[1]} y {own[1]}"
    m, kind = re.fullmatch(rf"{head}({_SEQUENCE})\s+(?:y|con|\*|∗)\s+({_SEQUENCE})\s*[.?]?", text), "n"
    if not m:
        m, kind = re.fullmatch(rf"{head}(.*\(.*t.*\).*?)\s+(?:y|con|∗)\s+(.*\(.*t.*\).*?)\s*[.?]?", text), "t"
    if not m:
        return None
    mode = "conv" if m[1].lower().startswith("conv") else "corr"
    if study(mode, kind, m[2], m[3]).error:
        return None
    return _entry(mode, f"La {'convolución' if mode == 'conv' else 'correlación'}{', muestra a muestra' if kind == 'n' else ', tramo a tramo'}", "Convolución y correlación", m[2], m[3], kind)


def _dft(text: str) -> Entry | None:
    from academic_core.application.dft_study import make
    m = re.fullmatch(rf"(?i){_VERB}(?:la )?(?:dft|fft|tdf)(?: de (?P<N>\d+) puntos)?(?: de)?\s*:?\s*(?P<x>\{{[^{{}}]*\}}|\[[^\[\]n]*\])\s*[.?]?", text)
    if not m:
        return None
    listed = "{" + m["x"][1:-1] + "}"
    long = listed.count(",") + 1 if ";" not in listed else listed.count(";") + 1
    size = str(max(long, int(m["N"] or 0)))
    return None if make(listed, "rect", str(long), size).error else _entry("dft", f"Su DFT de {size} puntos", "Leer una DFT", listed, str(long), size)


def _fourier(text: str) -> Entry | None:
    from academic_core.application.fourier_study import study
    m = re.fullmatch(rf"(?i){_VERB}(?:la |el )?(?:transformada de fourier|espectro|fourier) (?:de |del )?(?:x\(t\)\s*=\s*)?(.+?)\s*[.?]?", text)
    if not m:
        return None
    signal = pulse(m[1]) or m[1]
    return None if study(signal).error else _entry("fourier", "Su transformada de Fourier y su espectro", "Señales y Fourier", signal)


def _circular(text: str) -> Entry | None:
    """La convolución circular; sin decir N, el largo de la más larga."""
    from academic_core.application.convolution_study import study
    m = re.fullmatch(rf"(?i){_VERB}(?:la )?convoluci[oó]n circular(?: de (?P<N>\d+) puntos)?(?: (?:de|entre))?\s*:?\s*(\{{[^{{}}]*\}})\s+(?:y|con)\s+(\{{[^{{}}]*\}})(?:,? (?:con|de|en) (?:N ?= ?)?(?P<M>\d+)(?: puntos)?)?\s*[.?]?", text)
    if not m:
        return None
    size = m["N"] or m["M"] or str(max(len(re.split(r"[;,]", x)) for x in (m[2], m[3])))
    r = study("conv", "n", m[2], m[3], None, size)
    return None if r.error or r.circular_error else _entry("circular", f"La convolución circular de {size} puntos", "Convolución y correlación", m[2], m[3], size)


def _energy(text: str) -> Entry | None:
    """«Energía de e^(-2t)u(t)», «potencia media de 3cos(2πt)»: la pantalla de Fourier da la que toca."""
    from academic_core.application.fourier_study import study
    m = re.fullmatch(rf"(?i){_VERB}(?:la )?(energ[ií]a|potencia media|potencia|valor eficaz) (?:de |del )(?:la se[nñ]al )?(?:x\(t\)\s*=\s*)?([^=]+?)\s*[.?]?", text)
    if not m:
        return None
    signal = pulse(m[2]) or m[2]
    r = study(signal)
    name = "Energía" if m[1].lower().startswith("energ") else "Potencia media"
    return _entry("fourier", f"{'Su energía' if name == 'Energía' else 'Su potencia media'}, y su espectro", "Señales y Fourier", signal) if not r.error and any(k["name"] == name for k in r.kpi) else None


def _told(text: str) -> Entry | None:
    asked = next((a for look in (sampled, bit_rate, modulated, butterworth, chebyshev, fir_taps, shannon, fourier_series_words, inverse_fourier) if (a := look(text))), None)
    return _entry(asked[0], asked[1], asked[2], *asked[3]) if asked else None


def _loop(text: str) -> Entry | None:
    from academic_core.application.control_loop import study
    m = re.search(r"\b[GH]\s*\(\s*s\s*\)\s*=\s*([^=]*[^=.?\s])\s*[.?]?$", text)
    return _entry("loop", "Una función de transferencia: polos, respuesta y margen al cerrar el lazo", "Control", m[1]) if m and not study("tf", {"g": m[1], "kind": "none"}).error else None


def found(text: str) -> Iterator[Entry]:
    yield from tools(text)
    yield from digital(text)
    for look in (_logic, _system, _convolution, _dft, _fourier, _circular, _energy, _told, _loop):
        try:
            e = look(text)
        except (AcademicCoreError, ValueError):                   # se parecía, pero su pantalla no lo lee
            continue
        if e is not None:
            yield e


__all__ = ["found"]
