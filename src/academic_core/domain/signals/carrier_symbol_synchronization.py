# SPDX-License-Identifier: MIT
"""Sincronizacion de portadora y de simbolo.

Tema: estimacion de desplazamiento de frecuencia portadora (CFO) por
el estimador de Kay ponderado, seguimiento de fase/frecuencia con un
PLL digital de segundo orden (detector de fase, filtro de lazo PI y
NCO), error de temporizacion de Gardner para BPSK con pulsos RRC, y
busqueda ML de la fase de muestreo de simbolo maximizando la apertura
del ojo. Senales complejas en banda base, unidades normalizadas
(ciclos/muestra y muestras/simbolo).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.trs_digital import root_raised_cosine_pulse
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


def _check_complex(samples: Sequence[complex]) -> List[complex]:
    vals = [complex(v) for v in samples]
    if len(vals) < 4:
        raise SignalsError(SignalsStatus.INVALID, "Se necesitan al menos 4 muestras")
    return vals


@engine_entry
def estimate_cfo_kay(samples: Sequence[complex]) -> float:
    """Estimador de Kay del CFO (ciclos/muestra) para un tono complejo unico.

    omega_hat = angle( sum_n w_n x[n] conj(x[n-1]) ), con pesos de Kay
    w_n = n (N-n) / N que concentran la estimacion en el centro del registro.
    """
    x = _check_complex(samples)
    n = len(x)
    acc = 0.0j
    for k in range(1, n):
        w = k * (n - k) / n
        acc += w * x[k] * x[k - 1].conjugate()
    if acc == 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Acumulador de Kay nulo")
    return cmath.phase(acc) / (2.0 * math.pi)


@dataclass(frozen=True)
class PllResult:
    corrected: List[complex]
    residual_phase_rad: List[float]
    estimated_freq_norm: List[float]
    converged: bool
    final_freq_error_norm: float


@fail_closed
def simulate_pll(
    samples: Sequence[complex],
    initial_freq_norm: float = 0.0,
    kp: float = 0.05,
    ki: float = 0.001,
) -> PllResult:
    """PLL digital de segundo orden sobre un tono complejo con CFO.

    Detector de fase: error = angle(x[n] e^{-j theta[n]}). Filtro PI:
    u[n] = kp*e[n] + integ[n], integ += ki*e[n]. NCO: theta += u con
    u en rad/muestra sumado al offset inicial. ``converged`` si el error
    de fase medio en el ultimo decil es < 0.2 rad.
    """
    require_finite("simulate_pll", locals())
    x = _check_complex(samples)
    if kp <= 0 or ki < 0:
        raise SignalsError(SignalsStatus.INVALID, "kp > 0 y ki >= 0 requeridos")
    theta = 0.0
    integ = 0.0
    base = 2.0 * math.pi * initial_freq_norm
    corrected: List[complex] = []
    phase_err: List[float] = []
    freq_est: List[float] = []
    for xn in x:
        rot = cmath.exp(complex(0.0, -theta))
        y = xn * rot
        e = cmath.phase(y)
        corrected.append(y)
        phase_err.append(e)
        integ += ki * e
        u = base + kp * e + integ
        freq_est.append(u / (2.0 * math.pi))
        theta += u
    tail = phase_err[-max(8, len(phase_err) // 10):]
    mean_tail = sum(tail) / len(tail) if tail else 0.0
    converged = abs(mean_tail) < 0.2
    return PllResult(
        corrected=corrected,
        residual_phase_rad=phase_err,
        estimated_freq_norm=freq_est,
        converged=converged,
        final_freq_error_norm=float(freq_est[-1] - initial_freq_norm) if freq_est else 0.0,
    )


def _interp_complex(samples: Sequence[complex], pos: float) -> complex:
    n = len(samples)
    if pos <= 0.0:
        return complex(samples[0])
    if pos >= n - 1:
        return complex(samples[-1])
    lo = int(math.floor(pos))
    frac = pos - lo
    return complex(samples[lo]) * (1.0 - frac) + complex(samples[lo + 1]) * frac


@engine_entry
def extract_symbols_at_timing(samples: Sequence[complex], sps: int, offset: float, n_symbols: Optional[int] = None) -> List[complex]:
    """Interpola las muestras en los centros de simbolo: pos = offset + k*sps."""
    if sps < 1:
        raise SignalsError(SignalsStatus.INVALID, "sps debe ser >= 1")
    if not (0.0 <= offset < sps):
        raise SignalsError(SignalsStatus.INVALID, "offset debe estar en [0, sps)")
    vals = [complex(v) for v in samples]
    out: List[complex] = []
    k = 0
    while True:
        pos = offset + k * sps
        if pos > len(vals) - 1:
            break
        if n_symbols is not None and len(out) >= n_symbols:
            break
        out.append(_interp_complex(vals, pos))
        k += 1
    return out


@fail_closed
def estimate_timing_offset_ml(samples: Sequence[complex], sps: int, step: float = 0.02) -> Tuple[float, float]:
    """Fase de muestreo ML (rejilla) maximizando la apertura media |y|.

    Valido para constelaciones de magnitud constante (BPSK/QPSK/PSK):
    en el instante optimo |y| es maximo y la dispersion minima.
    Devuelve (offset_en_muestras, apertura_media).
    """
    require_finite("estimate_timing_offset_ml", locals())
    if sps < 2 or step <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sps >= 2 y step > 0 requeridos")
    best_off, best_score = 0.0, -1.0
    off = 0.0
    while off < sps:
        syms = extract_symbols_at_timing(samples, sps, off)
        interior = syms[3:-3] if len(syms) > 8 else syms
        if len(interior) >= 4:
            score = sum(abs(v) for v in interior) / len(interior)
            if score > best_score:
                best_score, best_off = score, off
        off += step
    return best_off, best_score


def gardner_error(samples: Sequence[float], sps: int, offset: float, symbol_index: int) -> float:
    """Error de temporizacion de Gardner (BPSK real) en el simbolo dado.

    e_n = y_mid[n] * (y[n] - y[n-1]), donde y_mid[n] es la muestra a
    medio simbolo ANTES de y[n] (en center - sps/2). En el optimo la
    media de e es 0; muestreo atrasado (offset mayor) da e > 0 y
    adelantado da e < 0 (verificado contra la curva S en los tests).
    """
    require_finite("gardner_error", locals(), nonempty=("samples",))
    if sps < 2:
        raise SignalsError(SignalsStatus.INVALID, "sps >= 2 requerido")
    vals = [float(v) for v in samples]

    def at(pos: float) -> float:
        if pos <= 0.0:
            return vals[0]
        if pos >= len(vals) - 1:
            return vals[-1]
        lo = int(math.floor(pos))
        fr = pos - lo
        return vals[lo] * (1.0 - fr) + vals[lo + 1] * fr

    center = offset + symbol_index * sps
    return at(center - sps / 2.0) * (at(center) - at(center - sps))


@fail_closed
def gardner_timing_recovery(
    samples: Sequence[float],
    sps: int,
    initial_offset: float = 0.0,
    gain: float = 0.02,
    max_symbols: Optional[int] = None,
) -> Tuple[List[float], List[float]]:
    """Lazo de temporizacion de Gardner con interpolacion lineal.

    Actualiza el offset en muestras tras cada simbolo:
    offset -= gain * e_n (con la convencion de ``gardner_error``).
    Devuelve (simbolos extraidos a las posiciones del lazo, offsets).
    """
    require_finite("gardner_timing_recovery", locals())
    if sps < 2 or gain <= 0:
        raise SignalsError(SignalsStatus.INVALID, "sps >= 2 y gain > 0 requeridos")
    vals = [float(v) for v in samples]
    offset = float(initial_offset)
    symbols: List[float] = []
    offsets: List[float] = []
    k = 0
    while True:
        center = offset + k * sps
        if center > len(vals) - 1 - sps:
            break
        if max_symbols is not None and len(symbols) >= max_symbols:
            break

        def at(pos: float) -> float:
            if pos <= 0.0:
                return vals[0]
            if pos >= len(vals) - 1:
                return vals[-1]
            lo = int(math.floor(pos))
            fr = pos - lo
            return vals[lo] * (1.0 - fr) + vals[lo + 1] * fr

        y_prev = at(center - sps)
        y_mid = at(center - sps / 2.0)
        y_cur = at(center)
        symbols.append(y_cur)
        offsets.append(offset)
        e_n = y_mid * (y_cur - y_prev)
        offset -= gain * e_n
        # Mantener el offset dentro de un simbolo (equivale a saltar un
        # simbolo/ duplicar si sale del rango: aqui solo se acota).
        if offset < 0.0:
            offset += sps
            k -= 1
        elif offset >= sps:
            offset -= sps
            k += 1
        k += 1
    return symbols, offsets


@engine_entry
def rrc_pulse_train(symbols: Sequence[complex], sps: int, beta: float = 0.35, span: int = 10) -> List[complex]:
    """Tren de pulsos RRC (para generar senales de prueba de sincronizacion)."""
    if sps < 1 or not (0.0 <= beta <= 1.0):
        raise SignalsError(SignalsStatus.INVALID, "sps >= 1 y 0 <= beta <= 1 requeridos")
    half = span * sps // 2
    taps = [root_raised_cosine_pulse((i - half) / sps, 1.0, beta) for i in range(span * sps + 1)]
    out = [0.0j] * ((len(symbols) - 1) * sps + span * sps + 1)
    for idx, sym in enumerate(symbols):
        center = idx * sps + half
        for j, tap in enumerate(taps):
            out[center - half + j] += complex(sym) * tap
    return out