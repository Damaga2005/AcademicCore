# SPDX-License-Identifier: MIT
"""Segunda lectura local con IA (Ollama) para Lógica digital y Señales y Sistemas.

Mismo contrato estricto y determinista que ``statement_ai`` y ``statement_ai_tools``:
- El modelo nunca calcula ni inventa números: solo elige la operación de una lista cerrada
  y coloca la expresión/frase canónica apoyándose en los datos del enunciado.
- Se lee dos veces (orden directo e invertido) y si las dos lecturas no coinciden, falla cerrado.
- Toda lectura propuesta se valida con el lector/motor determinista real de Lógica digital o Señales;
  si el motor la rechaza o da error, devuelve ``None``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from academic_core.application.statement_ai import Choose

_NONE = "ninguna"

_DIGITAL_OPS: dict[str, tuple[str, str]] = {
    "logic_table": ("Tabla de verdad, mapa de Karnaugh y simplificación de una función booleana", "Lógica digital"),
    "base_conv": ("Conversión entre bases numéricas (binario, octal, decimal, hexadecimal)", "Lógica digital"),
    "twos_comp": ("Representación en complemento a dos con N bits", "Lógica digital"),
    "memory_chips": ("Cálculo de chips de memoria necesarios (capacidad total y por chip)", "Lógica digital"),
    "counter_mod": ("Diseño de un contador módulo N", "Lógica digital"),
    "sequence_detector": ("Diseño de un detector de secuencia binaria (Mealy/Moore)", "Lógica digital"),
}

_SIGNALS_OPS: dict[str, tuple[str, str]] = {
    "discrete_system": ("Sistema discreto H(z) o ecuación en diferencias y[n]=...", "Sistemas discretos"),
    "fourier": ("Transformada de Fourier, espectro, energía o potencia de una señal x(t)", "Señales y Fourier"),
    "convolution": ("Convolución o correlación entre dos señales o secuencias", "Convolución y correlación"),
    "dft": ("Transformada discreta de Fourier (DFT/FFT) de una secuencia finita", "Leer una DFT"),
    "sampling": ("Muestreo de una señal, frecuencia de Nyquist y aliasing", "Muestreo y modulación"),
    "modulation": ("Modulación AM/FM y ancho de banda", "Muestreo y modulación"),
    "filter_design": ("Diseño de filtro digital (Butterworth, Chebyshev o FIR)", "Diseñar un filtro"),
    "shannon": ("Capacidad de canal de Shannon (ancho de banda y SNR)", "Comunicaciones"),
}

_SYS_PROMPT = {
    "digital": (
        "Eres quien clasifica enunciados de Lógica digital y los traduce a una forma canónica corta "
        "usando únicamente los datos que aparecen en el enunciado. No resuelvas nada ni inventes números. "
        "Si ninguna operación encaja, elige «ninguna»."
    ),
    "signals": (
        "Eres quien clasifica enunciados de Señales y Sistemas y los traduce a una forma canónica corta "
        "usando únicamente los datos que aparecen en el enunciado. No resuelvas nada ni inventes números. "
        "Si ninguna operación encaja, elige «ninguna»."
    ),
}


@dataclass(frozen=True)
class LabReading:
    domain: str      # "digital" | "signals"
    op: str
    title: str
    where: str
    route: str       # enlace ``tell:...`` ya verificado por el motor determinista
    canonical: str   # frase/expresión canónica aceptada por el motor


def _numbers_in(text: str) -> set[str]:
    """Números literales presentes en el enunciado (para detectar números inventados por el modelo)."""
    return {m.replace(",", ".") for m in re.findall(r"(?:0x[0-9a-fA-F]+|\d+(?:[.,]\d+)?)", text)}


def _no_invented_numbers(original: str, canonical: str) -> bool:
    """Todo número que aparezca en ``canonical`` debe aparecer en ``original`` (salvo potencias triviales 0/1/2)."""
    orig = _numbers_in(original) | {"0", "1", "2"}
    for n in _numbers_in(canonical):
        if n not in orig and n.lstrip("0") not in orig:
            return False
    return True


def _verify_canonical(domain: str, op: str, canonical: str) -> LabReading | None:
    """Valida la propuesta pasándola por el motor determinista real; falla cerrado si no la entiende."""
    from academic_core.application import statement_labs as SL

    canon = re.sub(r"\s+", " ", canonical).strip()
    if not canon:
        return None

    if domain == "digital":
        entry = SL._logic(canon) if op == "logic_table" else next(SL.digital(canon), None)
        if entry is None:
            # Segundo intento por si digital() sí lo reconoce como lógica o viceversa
            entry = next(SL.digital(canon), None) or SL._logic(canon)
        if entry is None:
            return None
        title, where = _DIGITAL_OPS[op]
        return LabReading("digital", op, entry.title or title, where, entry.go, canon)

    if domain == "signals":
        checkers = {
            "discrete_system": (SL._system,),
            "fourier": (SL._fourier, SL._energy, SL._told),
            "convolution": (SL._convolution, SL._circular),
            "dft": (SL._dft,),
            "sampling": (SL._told,),
            "modulation": (SL._told,),
            "filter_design": (SL._told,),
            "shannon": (SL._told,),
        }.get(op, (SL._told,))
        entry = next((e for fn in checkers if (e := fn(canon)) is not None), None)
        if entry is None:
            return None
        title, where = _SIGNALS_OPS[op]
        return LabReading("signals", op, entry.title or title, where, entry.go, canon)

    return None


def read(choose: Choose, text: str, domain: str, flip: bool = False) -> LabReading | None:
    """Una pasada de lectura con el modelo local; valida contra el motor determinista."""
    ops = _DIGITAL_OPS if domain == "digital" else _SIGNALS_OPS if domain == "signals" else None
    if ops is None:
        return None
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return None
    keys = list(reversed(ops.keys()) if flip else ops.keys())
    rows = "\n".join(f"- {k}: {ops[k][0]}" for k in keys)
    schema = {
        "type": "object",
        "properties": {
            "operacion": {"enum": [*keys, _NONE]},
            "enunciado_canonico": {"type": "string", "maxLength": 200},
        },
        "required": ["operacion", "enunciado_canonico"],
    }
    prompt = (
        f"Enunciado: {clean}\n\n"
        f"Operaciones:\n{rows}\n"
        f"- {_NONE}: ninguna encaja\n\n"
        "Elige la operación exacta y reescribe el enunciado en forma directa y corta usando solo los datos dados."
    )
    ans = choose(_SYS_PROMPT[domain], prompt, schema)
    if not isinstance(ans, dict):
        return None
    op = ans.get("operacion")
    canon = str(ans.get("enunciado_canonico", "")).strip()
    if op not in ops or not canon:
        return None
    if not _no_invented_numbers(clean, canon):
        return None
    return _verify_canonical(domain, op, canon)


def agreed(choose: Choose, text: str, domain: str) -> LabReading | None:
    """Lee dos veces con el orden del menú invertido; solo acepta si ambas coinciden en operación y ruta verificada."""
    first = read(choose, text, domain, flip=False)
    if first is None:
        return None
    second = read(choose, text, domain, flip=True)
    if second is None:
        return None
    if (first.op, first.route) != (second.op, second.route):
        return None
    return first


__all__ = ["LabReading", "agreed", "read"]
