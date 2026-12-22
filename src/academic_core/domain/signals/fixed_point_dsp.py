# SPDX-License-Identifier: MIT
"""DSP en punto fijo: formatos Q, FIR/biquad en enteros, ciclos limite y coste.

Tema: aritmetica de punto fijo con formatos Q explicitos, modos de
redondeo (nearest-even, nearest-away, truncamiento, suelo) y de
desbordamiento (saturacion, wrap en complemento a dos), crecimiento de
palabra en el acumulador, filtrado FIR con acumulacion entera exacta,
biquad DF1 con estados cuantizados y deteccion de ciclos limite, ruido
de cuantizacion y modelo de coste (multiplicadores, memoria, latencia).
``biquad_sos.FixedPointQuantizer`` delega su aritmetica aqui (SIG-GAP-07).

Contrato con DigitalLab (DIGITAL_DESIGN_LAB §22.6, fase DL-20): este modulo es
el motor de punto fijo de Signals.  DL-20 (``domain/digital/dsp_hw``) tiene su
propio cuantizador Qm.n en Decimal; las dos implementaciones se contrastan en
``tests/test_signals_fixed_point_dl20_contrast.py`` (2026-12-22), que es la
prueba de que comparten las convenciones de ``FIXED_POINT_CONVENTIONS``.
"""

from __future__ import annotations

import math
from fractions import Fraction
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite

ROUNDING_MODES = ("nearest_even", "nearest_away", "truncation", "floor")
OVERFLOW_MODES = ("saturate", "wrap")

#: Convenciones compartidas con DigitalLab (contrato SIG-GAP-07).
FIXED_POINT_CONVENTIONS = {
    "representation": "two's complement",
    "format": "FixedPointFormat(total_bits=B, frac_bits=F): Q(B-F).F, the integer part includes the sign bit",
    "value": "value = code / 2**F, code in [-2**(B-1), 2**(B-1) - 1]",
    "total_bits": "2..64",
    "rounding": ROUNDING_MODES,
    "default_rounding": "nearest_even",
    "overflow": OVERFLOW_MODES,
    "default_overflow": "saturate",
    "product": "frac(a*b) = Fa + Fb; accumulator growth ceil(log2(N)) bits (accumulator_format)",
    "noise_model": "uniform, step**2 / 12 (quantization_noise_power)",
}


@dataclass(frozen=True)
class FixedPointFormat:
    """Formato binario en complemento a dos: total_bits, frac_bits (Q).

    Valor = codigo / 2^frac_bits, codigo en [-2^(B-1), 2^(B-1)-1].
    """

    total_bits: int
    frac_bits: int

    def __post_init__(self):
        if not (2 <= self.total_bits <= 64):
            raise SignalsError(SignalsStatus.INVALID, "total_bits debe estar en [2, 64]")
        if not (0 <= self.frac_bits <= self.total_bits):
            raise SignalsError(SignalsStatus.INVALID, "frac_bits debe estar en [0, total_bits]")

    @property
    def integer_bits(self) -> int:
        """Bits enteros incluido el signo."""
        return self.total_bits - self.frac_bits

    @property
    def step(self) -> float:
        return 2.0 ** (-self.frac_bits)

    @property
    def min_code(self) -> int:
        return -(1 << (self.total_bits - 1))

    @property
    def max_code(self) -> int:
        return (1 << (self.total_bits - 1)) - 1

    @property
    def min_value(self) -> float:
        return self.min_code * self.step

    @property
    def max_value(self) -> float:
        return self.max_code * self.step


@dataclass(frozen=True)
class FixedPointValue:
    value: float
    code: int
    overflowed: bool


def _round_real_to_int(v, mode: str) -> int:
    """Round an exact rational ``v`` (``Fraction``) to an integer.

    Exact by construction: until 2026-12-20 the input was the float v/step and
    nearest_away used floor(v + 0.5), whose float sum rounds: −0.49999999999999994
    gave −1 instead of 0, and 4503599627370495.5 in Q.1 gave code 2^53 instead of
    2^53 − 1 (found by the Fraction oracle in tests/test_signals_fixed_point_oracles.py)."""
    return _round_ratio(v.numerator, v.denominator, mode)


def _round_ratio(num: int, den: int, mode: str) -> int:
    """``num/den`` (den > 0) rounded to an integer, in integer arithmetic."""
    fl, rem = divmod(num, den)  # floor and remainder: rem/den in [0, 1)
    twice = 2 * rem
    if mode == "floor":
        return fl
    if mode == "truncation":
        return fl if (num >= 0 or rem == 0) else fl + 1
    if mode == "nearest_even":
        if twice != den:
            return fl + 1 if twice > den else fl
        return fl if fl % 2 == 0 else fl + 1
    if mode == "nearest_away":
        if twice != den:
            return fl + 1 if twice > den else fl
        return fl + 1 if num > 0 else fl
    raise SignalsError(SignalsStatus.INVALID, f"Modo de redondeo desconocido: {mode!r}")


def _apply_overflow(code: int, fmt: FixedPointFormat, mode: str) -> Tuple[int, bool]:
    if fmt.min_code <= code <= fmt.max_code:
        return code, False
    if mode == "saturate":
        return (fmt.max_code if code > fmt.max_code else fmt.min_code), True
    if mode == "wrap":
        span = 1 << fmt.total_bits
        wrapped = ((code - fmt.min_code) % span) + fmt.min_code
        return wrapped, True
    raise SignalsError(SignalsStatus.INVALID, f"Modo de desbordamiento desconocido: {mode!r}")


def quantize_fixed_point(value: float, fmt: FixedPointFormat, rounding: str = "nearest_even", overflow: str = "saturate") -> FixedPointValue:
    """Cuantiza un escalar a formato Q con redondeo y desbordamiento dados."""
    if rounding not in ROUNDING_MODES:
        raise SignalsError(SignalsStatus.INVALID, f"rounding debe ser uno de {ROUNDING_MODES}")
    if overflow not in OVERFLOW_MODES:
        raise SignalsError(SignalsStatus.INVALID, f"overflow debe ser uno de {OVERFLOW_MODES}")
    v = float(value)
    if not math.isfinite(v):
        raise SignalsError(SignalsStatus.INVALID, "el valor a cuantizar debe ser finito")
    num, den = v.as_integer_ratio()  # the exact binary value of v
    code_raw = _round_ratio(num << fmt.frac_bits, den, rounding)
    code, ovf = _apply_overflow(code_raw, fmt, overflow)
    return FixedPointValue(value=code * fmt.step, code=code, overflowed=ovf)


def quantization_noise_power(fmt: FixedPointFormat) -> float:
    """Potencia de ruido de cuantizacion (modelo uniforme): paso^2 / 12."""
    return fmt.step ** 2 / 12.0


def fixed_point_sqnr_db(fmt: FixedPointFormat) -> float:
    """SNR teorica para seno a fondo de escala: 10 log10((A^2/2)/(step^2/12))."""
    amplitude = fmt.max_value  # ~2^(integer_bits-1)
    sig_pow = amplitude ** 2 / 2.0
    return 10.0 * math.log10(sig_pow / quantization_noise_power(fmt))


def accumulator_format(fmt_a: FixedPointFormat, fmt_b: FixedPointFormat, n_terms: int) -> FixedPointFormat:
    """Formato del acumulador de una suma de ``n_terms`` productos a*b.

    frac = fa + fb; bits enteros crecen en bits_a + bits_b (signo
    compartido: se suma 1 extra de margen) + ceil(log2(n_terms)).
    """
    if n_terms < 1:
        raise SignalsError(SignalsStatus.INVALID, "n_terms debe ser >= 1")
    growth = int(math.ceil(math.log2(n_terms))) if n_terms > 1 else 0
    frac = fmt_a.frac_bits + fmt_b.frac_bits
    integer_bits = fmt_a.integer_bits + fmt_b.integer_bits - 1 + growth
    return FixedPointFormat(total_bits=integer_bits + frac, frac_bits=frac)


def _round_shift(value: int, shift_right: int, mode: str) -> int:
    """Desplaza a la derecha un entero con el redondeo indicado."""
    if shift_right <= 0:
        return value << (-shift_right)
    if mode == "floor":
        return value >> shift_right
    if mode == "truncation":
        q = abs(value) >> shift_right
        return q if value >= 0 else -q
    # nearest: comparar la parte descartada con la mitad.
    q_floor = value >> shift_right
    rem = value - (q_floor << shift_right)
    half = 1 << (shift_right - 1)
    if mode == "nearest_away":
        if value >= 0:
            return q_floor + 1 if rem >= half else q_floor
        # Para negativos, floor ya redondea hacia -inf; away-from-zero en
        # la magnitud equivale a quedarse en floor si hubo resto.
        return q_floor + 1 if rem > half else q_floor
    if mode == "nearest_even":
        if rem > half or (rem == half and (q_floor % 2 == 1)):
            return q_floor + 1
        return q_floor
    raise SignalsError(SignalsStatus.INVALID, f"Modo de redondeo desconocido: {mode!r}")


@dataclass(frozen=True)
class FixedPointFirReport:
    output: List[float]
    max_abs_error_vs_float: float
    overflow_count: int
    coeff_codes: List[int]
    input_codes: List[int]


def fixed_point_fir_filter(
    x: Sequence[float],
    coeffs: Sequence[float],
    coeff_fmt: FixedPointFormat,
    input_fmt: FixedPointFormat,
    output_fmt: FixedPointFormat,
    rounding: str = "nearest_even",
    overflow: str = "saturate",
) -> FixedPointFirReport:
    """FIR en punto fijo con MAC entero exacto (sin error de acumulacion).

    Entrada y coeficientes se cuantizan a sus formatos; cada producto es
    entero exacto y la suma se acumula sin redondear; al final se
    convierte el acumulador (escala 2^(fx+fh)) al formato de salida con
    el redondeo y el desbordamiento indicados.
    """
    if rounding not in ROUNDING_MODES or overflow not in OVERFLOW_MODES:
        raise SignalsError(SignalsStatus.INVALID, "Modo de redondeo/desbordamiento invalido")
    if not coeffs or not x:
        raise SignalsError(SignalsStatus.EMPTY, "Entrada y coeficientes no vacios requeridos")
    coeff_codes = [quantize_fixed_point(c, coeff_fmt, rounding, overflow).code for c in coeffs]
    input_codes = [quantize_fixed_point(v, input_fmt, rounding, overflow).code for v in x]
    fsum = input_fmt.frac_bits + coeff_fmt.frac_bits
    output: List[float] = []
    overflow_count = 0
    L = len(coeffs)
    for n in range(len(x)):
        acc = 0
        for k in range(L):
            idx = n - k
            if idx >= 0:
                acc += input_codes[idx] * coeff_codes[k]
        shift = fsum - output_fmt.frac_bits
        code_raw = _round_shift(acc, shift, rounding)
        code, ovf = _apply_overflow(code_raw, output_fmt, overflow)
        if ovf:
            overflow_count += 1
        output.append(code * output_fmt.step)
    # Referencia flotante (sin cuantizar) para el error maximo.
    float_out: List[float] = []
    for n in range(len(x)):
        float_out.append(sum(float(coeffs[k]) * float(x[n - k]) for k in range(L) if n - k >= 0))
    max_err = max(abs(a - b) for a, b in zip(output, float_out)) if output else 0.0
    return FixedPointFirReport(output=output, max_abs_error_vs_float=max_err, overflow_count=overflow_count, coeff_codes=coeff_codes, input_codes=input_codes)


@dataclass(frozen=True)
class FixedPointBiquadReport:
    output: List[float]
    overflow_count: int
    limit_cycle_detected: bool
    limit_cycle_amplitude: float
    tail_amplitude: float


def fixed_point_biquad_df1(
    x: Sequence[float],
    b: Sequence[float],
    a: Sequence[float],
    fmt: FixedPointFormat,
    state_fmt: Optional[FixedPointFormat] = None,
    rounding: str = "nearest_even",
    overflow: str = "saturate",
) -> FixedPointBiquadReport:
    """Biquad DF1 con coeficientes y estados cuantizados en cada muestra.

    y[n] = sum b_k x[n-k] - sum_{k>=1} a_k y[n-k] (a[0]=1), con los
    productos calculados en flotante desde valores ya cuantizados y la
    salida re-cuantizada a ``state_fmt`` (por defecto ``fmt``) en cada
    muestra: asi aparecen los ciclos limite por redondeo.
    """
    if len(b) != 3 or len(a) != 3 or a[0] == 0:
        raise SignalsError(SignalsStatus.INVALID, "Secciones biquad de 3 coeficientes con a[0] != 0")
    sfmt = state_fmt if state_fmt is not None else fmt
    bq = [quantize_fixed_point(v, fmt, rounding, overflow).value for v in b]
    aq = [quantize_fixed_point(v, fmt, rounding, overflow).value for v in a]
    xq_states = [0.0, 0.0]
    yq_states = [0.0, 0.0]
    out: List[float] = []
    overflow_count = 0
    for v in x:
        xq = quantize_fixed_point(float(v), sfmt, rounding, overflow)
        if xq.overflowed:
            overflow_count += 1
        y_raw = bq[0] * xq.value + bq[1] * xq_states[0] + bq[2] * xq_states[1] - aq[1] * yq_states[0] - aq[2] * yq_states[1]
        yq = quantize_fixed_point(y_raw, sfmt, rounding, overflow)
        if yq.overflowed:
            overflow_count += 1
        out.append(yq.value)
        xq_states = [xq.value, xq_states[0]]
        yq_states = [yq.value, yq_states[0]]
    # Deteccion de ciclo limite en la cola: oscilacion sostenida o
    # valor constante no nulo (p. ej. saturacion pegajosa o polo en z=1
    # inducido por la cuantizacion de coeficientes).
    tail_n = min(len(out), max(16, len(out) // 10))
    tail = out[-tail_n:] if tail_n else []
    tail_amp = max([abs(v) for v in tail], default=0.0)
    last_few = out[-max(4, len(out) // 20):] if out else []
    stuck_nonzero = bool(last_few) and all(abs(v) > 2.0 * sfmt.step for v in last_few)
    oscillates = tail_amp > 2.0 * sfmt.step and len(set(tail[:: max(1, len(tail) // 8)])) > 1
    limit_cycle = stuck_nonzero or oscillates
    return FixedPointBiquadReport(
        output=out,
        overflow_count=overflow_count,
        limit_cycle_detected=bool(limit_cycle),
        limit_cycle_amplitude=float(tail_amp),
        tail_amplitude=float(tail_amp),
    )


@dataclass(frozen=True)
class DspCostReport:
    """Modelo de coste determinista (1 MAC por tap y muestra)."""

    multiplications_per_sample: int
    additions_per_sample: int
    memory_words: int
    macs_per_second: float
    algorithmic_latency_samples: float
    fits_clock: bool


def estimate_dsp_cost(
    kind: str,
    order_or_sections: int,
    sample_rate_hz: float,
    clock_hz: float,
    word_bits: int = 16,
    pipeline_stages: int = 0,
) -> DspCostReport:
    """Coste de una implementacion FIR (taps) o SOS (secciones biquad).

    FIR de L taps: L mult y L adiciones por muestra, memoria 2L
    (coeficientes + estados), latencia de grupo (L-1)/2 muestras mas el
    pipeline indicado. SOS de S secciones: 5 mult y 4 sumas por seccion,
    memoria 9*S (5 coef + 4 estados), latencia 0 algoritmica + pipeline.
    ``fits_clock``: MACs requeridas <= frecuencia de reloj (1 MAC/ciclo).
    """
    require_finite("estimate_dsp_cost", locals())
    if sample_rate_hz <= 0 or clock_hz <= 0 or order_or_sections < 1 or word_bits < 2:
        raise SignalsError(SignalsStatus.INVALID, "Parametros de coste invalidos")
    k = kind.lower().strip()
    if k == "fir":
        L = order_or_sections
        mult = L
        add = L
        mem = 2 * L
        latency = (L - 1) / 2.0 + pipeline_stages
    elif k == "sos":
        S = order_or_sections
        mult = 5 * S
        add = 4 * S
        mem = 9 * S
        latency = float(pipeline_stages)
    else:
        raise SignalsError(SignalsStatus.INVALID, "kind debe ser 'fir' o 'sos'")
    macs = mult * sample_rate_hz
    return DspCostReport(
        multiplications_per_sample=mult,
        additions_per_sample=add,
        memory_words=mem,
        macs_per_second=float(macs),
        algorithmic_latency_samples=float(latency),
        fits_clock=bool(macs <= clock_hz),
    )