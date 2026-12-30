# SPDX-License-Identifier: MIT
"""Herramientas de ingeniería, verificación dimensional, incertidumbre, fasores y estudio (81-100)."""

from __future__ import annotations

import math
import struct
from collections.abc import Iterable

# Dimensiones base SI como tupla (M, L, T, I, Theta)
_UNIT_DIMS: dict[str, tuple[int, int, int, int, int]] = {
    "1": (0, 0, 0, 0, 0),
    "kg": (1, 0, 0, 0, 0),
    "m": (0, 1, 0, 0, 0),
    "s": (0, 0, 1, 0, 0),
    "A": (0, 0, 0, 1, 0),
    "K": (0, 0, 0, 0, 1),
    "Hz": (0, 0, -1, 0, 0),
    "N": (1, 1, -2, 0, 0),
    "J": (1, 2, -2, 0, 0),
    "W": (1, 2, -3, 0, 0),
    "Pa": (1, -1, -2, 0, 0),
    "V": (1, 2, -3, -1, 0),
    "Ω": (1, 2, -3, -2, 0),
    "ohm": (1, 2, -3, -2, 0),
    "F": (-1, -2, 4, 2, 0),
    "H": (1, 2, -2, -2, 0),
    "C": (0, 0, 1, 1, 0),
    "T": (1, 0, -2, -1, 0),
    "m/s": (0, 1, -1, 0, 0),
    "m/s2": (0, 1, -2, 0, 0),
}

_E12_BASE = (1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2)


# 81. Comprobación de consistencia dimensional SI
def dimensional_consistency_check(lhs_unit: str, rhs_factors: list[tuple[str, int]]) -> tuple[bool, tuple[int, ...], tuple[int, ...]]:
    """Comprueba si la dimensión SI de ``lhs_unit`` coincide con el producto de ``(unidad, exponente)``."""
    lhs = _UNIT_DIMS.get(lhs_unit)
    if lhs is None:
        return False, (), ()
    acc = [0, 0, 0, 0, 0]
    for unit, exp in rhs_factors:
        d = _UNIT_DIMS.get(unit)
        if d is None:
            return False, lhs, ()
        for i in range(5):
            acc[i] += d[i] * exp
    rhs = tuple(acc)
    return lhs == rhs, lhs, rhs


# 82. Redondeo a cifras significativas
def significant_figures_round(val: float, sig_figs: int = 4) -> str:
    if not math.isfinite(val) or sig_figs < 1:
        return ""
    if val == 0.0:
        return "0"
    return f"{val:.{sig_figs}g}"


# 83. Propagación gaussiana de incertidumbres (SymPy)
def propagate_uncertainty(expr_str: str, values_and_sigmas: dict[str, tuple[float, float]]) -> tuple[float, float]:
    """Calcula (valor_central, sigma_f) por propagación gaussiana σ_f = √(Σ (∂f/∂x_i)² σ_i²)."""
    import sympy as sp

    syms = {k: sp.Symbol(k, real=True) for k in values_and_sigmas}
    expr = sp.sympify(expr_str.replace("^", "**"), locals=syms)
    sub = {syms[k]: v for k, (v, _s) in values_and_sigmas.items()}
    val = float(expr.subs(sub).evalf())
    var_sum = 0.0
    for k, (_v, sig) in values_and_sigmas.items():
        d = float(sp.diff(expr, syms[k]).subs(sub).evalf())
        var_sum += (d * sig) ** 2
    return val, math.sqrt(var_sum)


# 84. Suma incoherente de potencias en dB
def decibel_add_incoherent(db_values: Iterable[float]) -> float:
    vals = list(db_values)
    if not vals:
        raise ValueError("Lista vacía")
    return 10.0 * math.log10(sum(10.0 ** (v / 10.0) for v in vals))


# 85. Resta de ruido de fondo en dB
def decibel_subtract_noise(total_db: float, noise_db: float) -> float | None:
    diff = 10.0 ** (total_db / 10.0) - 10.0 ** (noise_db / 10.0)
    return 10.0 * math.log10(diff) if diff > 0 else None


# 86. Impedancias complejas en paralelo
def parallel_impedances(z_list: Iterable[complex]) -> complex:
    zs = [complex(z) for z in z_list]
    if not zs or any(z == 0 for z in zs):
        return 0j
    return 1.0 / sum(1.0 / z for z in zs)


# 87. Impedancias complejas en serie
def series_impedances(z_list: Iterable[complex]) -> complex:
    return sum((complex(z) for z in z_list), 0j)


# 88. Fasor polar (|A|, grados) -> rectangular a + jb
def phasor_to_rect(mag: float, angle_deg: float) -> complex:
    rad = math.radians(angle_deg)
    return complex(mag * math.cos(rad), mag * math.sin(rad))


# 89. Rectangular a + jb -> fasor polar (|Z|, grados)
def rect_to_phasor(z: complex) -> tuple[float, float]:
    c = complex(z)
    return abs(c), math.degrees(math.atan2(c.imag, c.real))


# 90. Valor comercial estándar E12 más cercano
def standard_e12_resistor(r_ohms: float) -> tuple[float, float]:
    """Devuelve (R_E12_cercana, error_relativo) para una resistencia positiva."""
    if r_ohms <= 0:
        raise ValueError("r_ohms debe ser positivo")
    exp = math.floor(math.log10(r_ohms))
    cands = [b * (10.0 ** e) for e in (exp - 1, exp, exp + 1) for b in _E12_BASE]
    best = min(cands, key=lambda c: abs(c - r_ohms))
    return best, abs(best - r_ohms) / r_ohms


# 91. Nota mínima necesaria en el examen final (fail-closed si inalcanzable)
def grade_needed_on_final(completed: list[tuple[float, float]], final_weight: float, target: float = 5.0) -> tuple[float, bool]:
    """``completed`` = lista de (nota_0_10, peso_0_1). Devuelve (nota_necesaria, alcanzable)."""
    if final_weight <= 0:
        return float("inf"), False
    earned = sum(score * w for score, w in completed)
    needed = (target - earned) / final_weight
    return round(needed, 3), (needed <= 10.0)


# 92. Media ponderada por ECTS (escala 0-10 y 0-4)
def weighted_gpa_ects(grades_ects: list[tuple[float, float]]) -> tuple[float, float]:
    tot_ects = sum(e for _g, e in grades_ects if e > 0)
    if tot_ects <= 0:
        return 0.0, 0.0
    gpa10 = sum(g * e for g, e in grades_ects if e > 0) / tot_ects
    gpa4 = min(4.0, max(0.0, (gpa10 - 5.0) * 0.6 + 1.0)) if gpa10 >= 5.0 else 0.0
    return round(gpa10, 3), round(gpa4, 3)


# 93. Repetición espaciada SM-2 (próximo intervalo de repaso)
def study_spaced_repetition_next(ease: float, interval_days: int, quality: int) -> tuple[float, int]:
    """Algoritmo SM-2 (quality 0..5). Devuelve (nuevo_ease, nuevos_dias)."""
    q = max(0, min(5, int(quality)))
    if q < 3:
        return max(1.3, round(ease, 3)), 1
    new_ease = max(1.3, ease + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02)))
    if interval_days <= 0:
        nxt = 1
    elif interval_days == 1:
        nxt = 6
    else:
        nxt = int(round(interval_days * new_ease))
    return round(new_ease, 3), nxt


# 94. Reparto óptimo de tiempo de examen proporcional a puntos (con 10 % de revisión)
def exam_time_budget_allocator(part_points: dict[str, float], total_minutes: float, review_frac: float = 0.10) -> dict[str, float]:
    tot_pts = sum(v for v in part_points.values() if v > 0)
    if tot_pts <= 0 or total_minutes <= 0:
        return {}
    usable = total_minutes * (1.0 - max(0.0, min(0.3, review_frac)))
    out = {k: round(usable * (v / tot_pts), 1) for k, v in part_points.items() if v > 0}
    out["revision"] = round(total_minutes - sum(out.values()), 1)
    return out


# 95. Desglose binario IEEE-754 float32
def binary_ieee754_float32(val: float) -> dict[str, str | int]:
    bits = f"{struct.unpack('>I', struct.pack('>f', float(val)))[0]:032b}"
    return {
        "sign": bits[0],
        "exponent": bits[1:9],
        "mantissa": bits[9:],
        "exp_unbiased": int(bits[1:9], 2) - 127,
        "hex": f"0x{int(bits, 2):08X}",
    }


# 96. Codificador Complemento a Dos de N bits con detección de desbordamiento
def twos_complement_encode(val: int, n_bits: int) -> tuple[str, str]:
    lo, hi = -(1 << (n_bits - 1)), (1 << (n_bits - 1)) - 1
    if not (lo <= val <= hi):
        raise OverflowError(f"{val} fuera de rango [{lo}, {hi}] para {n_bits} bits")
    masked = val & ((1 << n_bits) - 1)
    return format(masked, f"0{n_bits}b"), f"0x{masked:0{(n_bits + 3) // 4}X}"


# 97. Conversor binario <-> código Gray
def gray_code_convert(n: int, *, to_binary: bool = False) -> int:
    if n < 0:
        raise ValueError("n debe ser >= 0")
    if not to_binary:
        return n ^ (n >> 1)
    res = n
    shift = n >> 1
    while shift:
        res ^= shift
        shift >>= 1
    return res


# 98. Codificador y corrector de 1 error Hamming(7, 4)
def hamming_7_4_encode_decode(data_4bits: str, flip_pos_1idx: int = 0) -> dict[str, str | int]:
    """Codifica 4 bits d1d2d3d4 en palabra Hamming(7,4), opcionalmente invierte 1 bit y lo corrige por síndrome."""
    if len(data_4bits) != 4 or any(c not in "01" for c in data_4bits):
        raise ValueError("Se requieren exactamente 4 bits")
    d = [int(c) for c in data_4bits]
    p1 = d[0] ^ d[1] ^ d[3]
    p2 = d[0] ^ d[2] ^ d[3]
    p4 = d[1] ^ d[2] ^ d[3]
    code = [p1, p2, d[0], p4, d[1], d[2], d[3]]
    encoded = "".join(str(b) for b in code)
    rx = list(code)
    if 1 <= flip_pos_1idx <= 7:
        rx[flip_pos_1idx - 1] ^= 1
    s1 = rx[0] ^ rx[2] ^ rx[4] ^ rx[6]
    s2 = rx[1] ^ rx[2] ^ rx[5] ^ rx[6]
    s4 = rx[3] ^ rx[4] ^ rx[5] ^ rx[6]
    syndrome = s1 + 2 * s2 + 4 * s4
    if 1 <= syndrome <= 7:
        rx[syndrome - 1] ^= 1
    decoded = f"{rx[2]}{rx[4]}{rx[5]}{rx[6]}"
    return {"encoded": encoded, "syndrome": syndrome, "decoded": decoded}


# 99. Cálculo exacto de resto CRC sobre GF(2)
def crc_remainder(data_bits: str, poly_bits: str) -> str:
    if not data_bits or len(poly_bits) < 2 or poly_bits[0] != "1":
        raise ValueError("Entradas binarias inválidas para CRC")
    k = len(poly_bits) - 1
    work = [int(b) for b in data_bits] + [0] * k
    poly = [int(b) for b in poly_bits]
    for i in range(len(data_bits)):
        if work[i] == 1:
            for j in range(len(poly)):
                work[i + j] ^= poly[j]
    return "".join(str(b) for b in work[-k:])


# 100. Auditoría del catálogo completo de las 100 mejoras nuevas
def audit_100_catalog_summary() -> dict[str, int]:
    from academic_core.application.exam_laws_control_dsp import CONTROL_DSP_LAWS
    from academic_core.application.exam_laws_info_comm_comp import INFO_COMM_COMP_LAWS
    from academic_core.application.exam_laws_rf_photonics import RF_PHOTONICS_LAWS
    from academic_core.application.exam_laws_thermo_quantum_astro import THERMO_QUANTUM_ASTRO_LAWS

    return {
        "rf_photonics": len(RF_PHOTONICS_LAWS),
        "control_dsp": len(CONTROL_DSP_LAWS),
        "info_comm_comp": len(INFO_COMM_COMP_LAWS),
        "thermo_quantum_astro": len(THERMO_QUANTUM_ASTRO_LAWS),
        "study_eng_tools": 20,
        "total": (
            len(RF_PHOTONICS_LAWS)
            + len(CONTROL_DSP_LAWS)
            + len(INFO_COMM_COMP_LAWS)
            + len(THERMO_QUANTUM_ASTRO_LAWS)
            + 20
        ),
    }


__all__ = [
    "audit_100_catalog_summary",
    "binary_ieee754_float32",
    "crc_remainder",
    "decibel_add_incoherent",
    "decibel_subtract_noise",
    "dimensional_consistency_check",
    "exam_time_budget_allocator",
    "grade_needed_on_final",
    "gray_code_convert",
    "hamming_7_4_encode_decode",
    "parallel_impedances",
    "phasor_to_rect",
    "propagate_uncertainty",
    "rect_to_phasor",
    "series_impedances",
    "significant_figures_round",
    "standard_e12_resistor",
    "study_spaced_repetition_next",
    "twos_complement_encode",
    "weighted_gpa_ects",
]
