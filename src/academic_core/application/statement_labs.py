# SPDX-License-Identifier: MIT
"""Lo escrito en el buscador que es de Lógica digital, de Señales o de Control: una función lógica, ``y[n] = …``, una convolución, ``G(s) = …``.

Se reconoce por cómo está escrito y se comprueba con el lector de su pantalla: si él no lo entiende, no se ofrece.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from fractions import Fraction

from academic_core.application.palette import SOLVE, Entry
from academic_core.application.statement_logic import digital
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
    m = re.search(r"\b(?:y|h)\s*\[\s*n\s*\]\s*=.*|\bH\s*\(\s*z\s*\)\s*=.*", text)
    if not m or study(m[0], "u[n]").error:
        return None
    return _entry("system", "Un sistema discreto: H(z), polos, respuesta y salida", "Sistemas discretos", m[0])


def _convolution(text: str) -> Entry | None:
    from academic_core.application.convolution_study import study
    head = rf"(?i){_VERB}(?:la )?(convoluci[oó]n|correlaci[oó]n|convoluciona|correlaciona)(?: (?:de|entre))?\s*:?\s*"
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
    m = re.fullmatch(rf"(?i){_VERB}(?:la )?transformada de fourier (?:de |del )?(?:x\(t\)\s*=\s*)?(.+?)\s*[.?]?", text)
    return _entry("fourier", "Su transformada de Fourier y su espectro", "Señales y Fourier", m[1]) if m and not study(m[1]).error else None


def _sampled(text: str) -> Entry | None:
    """Una señal con su frecuencia y a cuánto se muestrea: el alias, o la frecuencia mínima si es eso lo que se pregunta."""
    from academic_core.application import sampling_study as S
    if not re.search(r"(?i)\bmuestre\w*|\bnyquist\b", text):
        return None
    found = re.findall(r"(?i)(\d+(?:[.,]\d+)?) ?([km]?)hz\b", text)
    if len(found) not in (1, 2) or len(re.findall(r"\d+(?:[.,]\d+)?", text)) != len(found):
        return None
    size = {"": 1, "k": 10**3, "m": 10**6}
    unit = {"": "Hz", "k": "kHz", "m": "MHz"}[max((u.lower() for _n, u in found), key=size.__getitem__)]
    values = [str(Fraction(n.replace(",", ".")) * size[u.lower()] / size[unit[:-2].lower()]) for n, u in found]
    values = [str(float(Fraction(v))) if "/" in v else v for v in values]
    if len(found) == 1:
        if not re.search(r"(?i)m[ií]nim|nyquist|a qu[eé] frecuencia|al menos", text) or re.search(r"(?i)\b(?:se muestrea|muestread[oa]|muestreo) (?:a|de|con) \d", text) or S.band("0", values[0], "", unit).error:
            return None
        return _entry("nyquist", "La frecuencia de muestreo mínima", "Muestreo y modulación", "0", values[0], "", unit)
    rate = [i for i, m in enumerate(re.finditer(r"(?i)\d+(?:[.,]\d+)? ?[km]?hz\b", text)) if re.search(r"(?i)\b(?:muestre\w*|f[ms] ?=)[^\d]{0,25}$", text[:m.start()])]
    if len(rate) != 1 or not re.search(r"(?i)alias|solap|se ve|aparec|que frecuencia|qu[eé] frecuencia|recuper", text):
        return None
    tone, fm = f"cos(2π·{values[1 - rate[0]].replace('.', ',')}t)", values[rate[0]]
    return None if S.tones(tone, fm, unit).error else _entry("alias", "La señal muestreada y dónde aparece", "Muestreo y modulación", tone, fm, unit)


def _loop(text: str) -> Entry | None:
    from academic_core.application.control_loop import study
    m = re.search(r"\b[GH]\s*\(\s*s\s*\)\s*=\s*([^=]*[^=.?\s])\s*[.?]?$", text)
    return _entry("loop", "Una función de transferencia: polos, respuesta y margen al cerrar el lazo", "Control", m[1]) if m and not study("tf", {"g": m[1], "kind": "none"}).error else None


def found(text: str) -> Iterator[Entry]:
    yield from tools(text)
    yield from digital(text)
    for look in (_logic, _system, _convolution, _dft, _fourier, _sampled, _loop):
        try:
            e = look(text)
        except (AcademicCoreError, ValueError):                   # se parecía, pero su pantalla no lo lee
            continue
        if e is not None:
            yield e


__all__ = ["found"]
