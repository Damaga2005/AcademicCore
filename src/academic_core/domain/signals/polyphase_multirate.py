# SPDX-License-Identifier: MIT
"""Multirrate polifasico: descomposicion en ramas e identidades nobles.

Tema: arquitectura polifasica general para diezmado, interpolacion y
remuestreo racional. Cada operacion polifasica se demuestra equivalente
al camino directo (filtrar y luego submuestrear / insertar ceros y
filtrar) en los tests, que calculan el camino directo de forma
independiente.

Convencion: las secuencias se indexan desde 0 y fuera de rango valen 0
(filtrado causal completo, sin recorte de retardo). Los envoltorios sobre
``Signal`` conservan el instante fisico de la primera muestra.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Sequence

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.model import Axis, Signal
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class MultirateCharacterizationReport:
    """Caracterizacion medida de una cadena multirrate polifasica."""

    operation: str
    factor: int
    group_delay_samples: float
    direct_vs_polyphase_max_abs_diff: float
    alias_or_image_attenuation_db: float
    description: str


@fail_closed
def polyphase_decomposition(h: Sequence[float], factor: int) -> List[List[float]]:
    """Ramas E_r con h[r + k*factor] = E_r[k], r = 0..factor-1."""
    require_finite("polyphase_decomposition", locals())
    if factor <= 0:
        raise SignalsError(SignalsStatus.INVALID, "El factor debe ser >= 1")
    if not h:
        raise SignalsError(SignalsStatus.EMPTY, "El filtro no puede estar vacio")
    return [list(h[r::factor]) for r in range(factor)]


@engine_entry
def polyphase_reconstruction(branches: Sequence[Sequence[float]]) -> List[float]:
    """Inversa de ``polyphase_decomposition``: entrelaza las ramas."""
    if not branches:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos una rama")
    factor = len(branches)
    max_len = max(len(b) for b in branches)
    out: List[float] = []
    for k in range(max_len):
        for r in range(factor):
            if k < len(branches[r]):
                out.append(branches[r][k])
    return out


def _at(seq: Sequence[float], idx: int) -> float:
    return seq[idx] if 0 <= idx < len(seq) else 0.0


@fail_closed
def downsample_polyphase(values: Sequence[float], h: Sequence[float], factor_M: int, phase: int = 0) -> List[float]:
    """Diezmado por ramas nobles: y[m] = sum_r (E_r * x_r)[m].

    Equivalente al camino directo: filtrar con h (completo) y quedarse
    con las muestras n = phase (mod M), n >= phase.
    """
    require_finite("downsample_polyphase", locals())
    if factor_M <= 0:
        raise SignalsError(SignalsStatus.INVALID, "factor_M debe ser >= 1")
    if not (0 <= phase < factor_M):
        raise SignalsError(SignalsStatus.INVALID, "phase debe cumplir 0 <= phase < factor_M")
    if not h:
        raise SignalsError(SignalsStatus.EMPTY, "El filtro no puede estar vacio")
    if not values:
        return []
    branches = polyphase_decomposition(h, factor_M)
    # Los indices de salida m validos son los que tocan la salida filtrada
    # hasta len(values)+len(h)-1; en la practica se emiten para
    # m*M+phase <= len(values)-1 + (algo de cola). Para equivalencia exacta
    # con el camino directo recortado a la longitud de entrada se limita a
    # m*M+phase < len(values) + len(h).
    out: List[float] = []
    m = 0
    while m * factor_M + phase < len(values) + len(h) - 1:
        acc = 0.0
        for r, branch in enumerate(branches):
            for k, ek in enumerate(branch):
                acc += ek * _at(values, (m - k) * factor_M + phase - r)
        out.append(acc)
        m += 1
    return out


@fail_closed
def upsample_polyphase(values: Sequence[float], h: Sequence[float], factor_L: int) -> List[float]:
    """Interpolacion por ramas: la subsecuencia s de salida es E_s filtrando x.

    y[m*L + s] = sum_k E_s[k] * x[m-k], con E_s[k] = h[s + k*L].
    Equivalente a insertar ceros y filtrar con h (salida completa, con cola).
    """
    require_finite("upsample_polyphase", locals())
    if factor_L <= 0:
        raise SignalsError(SignalsStatus.INVALID, "factor_L debe ser >= 1")
    if not h:
        raise SignalsError(SignalsStatus.EMPTY, "El filtro no puede estar vacio")
    branches = polyphase_decomposition(h, factor_L)
    result: List[float] = []
    # Longitud de salida del camino directo: len(zeros) + len(h) - 1.
    total_direct = (len(values) * factor_L) + len(h) - 1 if values else 0
    result = [0.0] * total_direct
    for m in range(len(values) + len(h)):
        for s in range(factor_L):
            n = m * factor_L + s
            if n >= total_direct:
                continue
            acc = 0.0
            for k, ek in enumerate(branches[s]):
                acc += ek * _at(values, m - k)
            result[n] = acc
    return result


@fail_closed
def resample_polyphase(values: Sequence[float], h: Sequence[float], up_factor_L: int, down_factor_M: int, phase: int = 0) -> List[float]:
    """Remuestreo racional polifasico combinado (identidades nobles).

    y[m] = sum_j h[m*M + phase - j*L] * x[j], sobre los terminos con
    indice de filtro dentro de rango. Es el camino directo
    interpolar(L) -> filtrar -> diezmar(M, phase) sin emitir las
    muestras intermedias que se descartan.
    """
    require_finite("resample_polyphase", locals())
    if up_factor_L <= 0 or down_factor_M <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Los factores L y M deben ser >= 1")
    if not (0 <= phase < down_factor_M):
        raise SignalsError(SignalsStatus.INVALID, "phase debe cumplir 0 <= phase < M")
    if not h:
        raise SignalsError(SignalsStatus.EMPTY, "El filtro no puede estar vacio")
    out: List[float] = []
    # Recorrido de indices de salida del camino directo (longitud total
    # interpolada + cola del filtro).
    total_direct = len(values) * up_factor_L + len(h) - 1 if values else 0
    m = 0
    while m * down_factor_M + phase < total_direct:
        base = m * down_factor_M + phase
        acc = 0.0
        # j tal que k = base - j*L en [0, len(h))
        j_min = max(0, (base - (len(h) - 1) + up_factor_L - 1) // up_factor_L) if base - (len(h) - 1) > 0 else 0
        j_max = min(len(values) - 1, base // up_factor_L)
        for j in range(j_min, j_max + 1):
            k = base - j * up_factor_L
            if 0 <= k < len(h):
                acc += h[k] * values[j]
        out.append(acc)
        m += 1
    return out


def _rms(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return math.sqrt(sum(v * v for v in values) / len(values))


def _dft_mag_at(values: Sequence[float], freq_norm: float) -> float:
    """|X(F)| evaluada directamente (normalizacion suma, serie discreta)."""
    re = 0.0
    im = 0.0
    for n, v in enumerate(values):
        ang = -2.0 * math.pi * freq_norm * n
        re += v * math.cos(ang)
        im += v * math.sin(ang)
    return math.hypot(re, im)


def characterize_multirate(
    operation: str,
    factor: int,
    h: Sequence[float],
    tone_freq_norm: float,
    direct_output: Sequence[float],
    polyphase_output: Sequence[float],
    input_rms: float,
) -> MultirateCharacterizationReport:
    """Mide equivalencia directo/polifasico y atenuacion de alias/imagen.

    Para diezmado, ``alias_or_image_attenuation_db`` compara la raiz
    cuadratica media de salida con atenuacion frente a la del tono de
    entrada por debajo del nuevo Nyquist; para interpolacion compara la
    magnitud espectral en la frecuencia imagen del tono.
    """
    require_finite("characterize_multirate", locals())
    if len(direct_output) != len(polyphase_output):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Directo y polifasico con longitudes distintas")
    diff = max([abs(a - b) for a, b in zip(direct_output, polyphase_output)], default=0.0)
    op = operation.lower().strip()
    if op == "downsample":
        out_rms = _rms(polyphase_output)
        att = 20.0 * math.log10(max(out_rms, 1e-300) / max(input_rms, 1e-300))
        desc = f"Diezmado x{factor}: RMS de salida del tono de aliasing frente a la entrada"
    elif op == "upsample":
        # tone_freq_norm es la frecuencia del tono en la tasa de ENTRADA;
        # tras interpolar xL queda en F0 = tone/L y las imagenes en
        # F0 + k/L (k=1..L-1), evaluadas por DFT directa (periodica).
        if not (0.0 <= tone_freq_norm <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, "tone_freq_norm debe estar en [0, 0.5] (tasa de entrada)")
        f0 = tone_freq_norm / factor
        mag0 = _dft_mag_at(polyphase_output, f0)
        mag_img = max((_dft_mag_at(polyphase_output, f0 + k / factor) for k in range(1, factor)), default=0.0)
        att = 20.0 * math.log10(max(mag_img, 1e-300) / max(mag0, 1e-300))
        desc = f"Interpolacion x{factor}: nivel de la imagen espectral frente al tono (dB)"
    elif op == "resample":
        att = 0.0
        desc = f"Remuestreo L/M con factor {factor}: sin medida de atenuacion dedicada"
    else:
        raise SignalsError(SignalsStatus.INVALID, f"Operacion desconocida: {operation!r}")
    return MultirateCharacterizationReport(
        operation=op,
        factor=factor,
        group_delay_samples=(len(h) - 1) / 2.0,
        direct_vs_polyphase_max_abs_diff=diff,
        alias_or_image_attenuation_db=att,
        description=desc,
    )


@fail_closed
def downsample_polyphase_signal(signal: Signal, h: Sequence[float], factor_M: int, phase: int = 0) -> Signal:
    """Diezmado polifasico sobre un ``Signal`` (conserva el instante inicial)."""
    require_finite("downsample_polyphase_signal", locals())
    vals = [float(v) for v in signal.values]
    out = downsample_polyphase(vals, h, factor_M, phase=phase)
    # Recorte a las posiciones cuya entrada existe (sin cola del filtro mas
    # alla de la ultima muestra de entrada), como el diezmado directo.
    keep = [v for i, v in enumerate(out) if i * factor_M + phase < len(vals)]
    new_fm = (signal.fm / factor_M) if signal.fm is not None else None
    return Signal(
        kind=signal.kind,
        axis=Axis(origin=signal.axis.origin, step=signal.axis.step * factor_M, count=len(keep), unit=signal.axis.unit),
        values=tuple(keep),
        fm=new_fm,
        unit=signal.unit,
        name=f"{signal.name}_poly_down_{factor_M}",
    )


@fail_closed
def upsample_polyphase_signal(signal: Signal, h: Sequence[float], factor_L: int) -> Signal:
    """Interpolacion polifasica sobre un ``Signal`` (sin cola extra al final)."""
    require_finite("upsample_polyphase_signal", locals())
    vals = [float(v) for v in signal.values]
    out = upsample_polyphase(vals, h, factor_L)
    keep = out[: len(vals) * factor_L]
    new_fm = (signal.fm * factor_L) if signal.fm is not None else None
    return Signal(
        kind=signal.kind,
        axis=Axis(origin=signal.axis.origin, step=signal.axis.step / factor_L, count=len(keep), unit=signal.axis.unit),
        values=tuple(keep),
        fm=new_fm,
        unit=signal.unit,
        name=f"{signal.name}_poly_up_{factor_L}",
    )