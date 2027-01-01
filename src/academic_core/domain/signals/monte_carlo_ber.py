"""Monte Carlo de BER con intervalos de Wilson."""
from __future__ import annotations
import math
from statistics import NormalDist
import random
from dataclasses import dataclass
from typing import Optional, Tuple
from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.advanced_constellations import (
    AdvancedConstellationPoint,
    MappingScheme,
    generate_apsk16_points,
    generate_qam256_points,
    get_gray_code_table,
)
from academic_core.domain.signals.channel_impairments import ChannelImpairments, apply_channel_impairments
from .errors import engine_entry

# ---------------------------------------------------------------------------
# 5. Simulación de Monte Carlo de BER e Intervalo de Confianza de Wilson
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MonteCarloResult:
    """Resultado empírico de Monte Carlo con fita de confianza de Wilson al 95%."""
    num_symbols: int
    num_bits: int
    symbol_errors: int
    bit_errors: int
    ser_emp: float
    ber_emp: float
    ber_ci_lower_95: float
    ber_ci_upper_95: float
    mapping: MappingScheme


@engine_entry
def wilson_score_interval(errors: int, total_trials: int, confidence: float = 0.95) -> Tuple[float, float]:
    """Calcula el intervalo asintótico de confianza binomial de Wilson (Edwin B. Wilson, 1927)."""
    if total_trials <= 0:
        return 0.0, 1.0
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence debe estar en (0, 1)")
    z = NormalDist().inv_cdf(0.5 + confidence / 2.0)  # bilateral: 1.95996… para 95 %
    p = float(errors) / float(total_trials)
    n = float(total_trials)

    denominator = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denominator
    margin = (z * math.sqrt((p * (1.0 - p) / n) + (z * z) / (4.0 * n * n))) / denominator

    # en los extremos la cota es exacta (0 errores → 0, todos → 1), sin residuo de redondeo
    low = 0.0 if errors <= 0 else max(0.0, center - margin)
    high = 1.0 if errors >= total_trials else min(1.0, center + margin)
    return low, high


def _nearest_square_qam(received, levels) -> list:
    """Detector ML exacto y separable en I/Q para rejillas QAM cuadradas
    (índice = fila_Q * L + columna_I), matemáticamente idéntico a distancia
    euclídea mínima con la misma guarda `< 1e12`."""
    import numpy as np

    rx = np.asarray(received, dtype=float)
    lv = np.asarray(levels, dtype=float)
    L = len(lv)
    with np.errstate(all="ignore"):
        di = rx[:, 0:1] - lv
        dq = rx[:, 1:2] - lv
        c_idx = (di * di).argmin(axis=1)
        r_idx = (dq * dq).argmin(axis=1)
        dist_sq = (rx[:, 0] - lv[c_idx]) ** 2 + (rx[:, 1] - lv[r_idx]) ** 2
        return np.where(dist_sq < 1e12, r_idx * L + c_idx, 0).tolist()


def _nearest_indices(received, points) -> list:
    """Búsqueda euclídea exacta: índice del primer punto a distancia mínima (0 si ninguno queda por debajo
    de 1e12, incluidas las muestras desbordadas). Con NumPy, las mismas operaciones por bloques."""
    if backend.has_numpy:
        import numpy as np

        rx = np.array(received, dtype=float)
        cand = np.array(points, dtype=float)
        out: list = []
        with np.errstate(all="ignore"):
            for start in range(0, len(rx), 4096):
                block = rx[start:start + 4096]
                di = block[:, 0:1] - cand[:, 0]
                dq = block[:, 1:2] - cand[:, 1]
                dist_sq = di * di + dq * dq
                out += np.where(dist_sq < 1e12, dist_sq, np.inf).argmin(axis=1).tolist()
        return out
    out = []
    for rx_i, rx_q in received:
        best_idx, min_dist_sq = 0, 1e12
        for cand_idx, (cand_i, cand_q) in enumerate(points):
            di = rx_i - cand_i
            dq = rx_q - cand_q
            dist_sq = di * di + dq * dq
            if dist_sq < min_dist_sq:
                min_dist_sq, best_idx = dist_sq, cand_idx
        out.append(best_idx)
    return out


def simulate_monte_carlo_ber(
    kind_str: str,
    impairments: ChannelImpairments,
    mapping: MappingScheme = MappingScheme.GRAY,
    num_symbols: int = 5000,
    seed: Optional[int] = 42,
) -> MonteCarloResult:
    """Ejecuta una simulación de Monte Carlo completa de transmisión y demodulación.

    ``num_symbols`` se limita a [500, 100000] (el valor usado se devuelve en
    ``MonteCarloResult.num_symbols``); un valor no entero o < 1 se rechaza (antes se
    sustituía en silencio por 500; corregido el 2026-12-20, auditoría de bordes SIG-GAP-04).
    """
    if isinstance(num_symbols, bool) or not isinstance(num_symbols, int) or num_symbols < 1:
        raise SignalsError(SignalsStatus.INVALID, f"num_symbols debe ser un entero >= 1 (recibido {num_symbols!r})")
    if mapping not in (MappingScheme.GRAY, MappingScheme.NATURAL):
        raise SignalsError(SignalsStatus.INVALID, f"mapping desconocido: {mapping!r}")
    rng = random.Random(seed)

    # Identificar constelación
    square_levels = None
    if kind_str == "256-QAM":
        const_pts = generate_qam256_points()
        bits_per_sym = 8
        norm = 1.0 / math.sqrt(170.0)
        square_levels = [const_pts[k].i for k in range(16)]
    elif kind_str == "16-APSK":
        const_pts = generate_apsk16_points()
        bits_per_sym = 4
        norm = 1.0
    elif kind_str == "64-QAM":
        # Generar 64-QAM rápido
        norm = 1.0 / math.sqrt(42.0)
        levels = [(-7.0 + 2.0 * k) * norm for k in range(8)]
        square_levels = levels
        gray_3 = get_gray_code_table(3)
        nat_3 = [f"{k:03b}" for k in range(8)]
        const_pts = []
        s_idx = 0
        for r_idx, q_val in enumerate(levels):
            for c_idx, i_val in enumerate(levels):
                const_pts.append(
                    AdvancedConstellationPoint(
                        symbol_index=s_idx,
                        gray_bits=gray_3[c_idx] + gray_3[r_idx],
                        natural_bits=nat_3[c_idx] + nat_3[r_idx],
                        i=i_val,
                        q=q_val,
                    )
                )
                s_idx += 1
        bits_per_sym = 6
    elif kind_str == "16-QAM":
        norm = 1.0 / math.sqrt(10.0)
        levels = [(-3.0 + 2.0 * k) * norm for k in range(4)]
        square_levels = levels
        gray_2 = get_gray_code_table(2)
        nat_2 = [f"{k:02b}" for k in range(4)]
        const_pts = []
        s_idx = 0
        for r_idx, q_val in enumerate(levels):
            for c_idx, i_val in enumerate(levels):
                const_pts.append(
                    AdvancedConstellationPoint(
                        symbol_index=s_idx,
                        gray_bits=gray_2[c_idx] + gray_2[r_idx],
                        natural_bits=nat_2[c_idx] + nat_2[r_idx],
                        i=i_val,
                        q=q_val,
                    )
                )
                s_idx += 1
        bits_per_sym = 4
    elif kind_str in ("BPSK", "8-PSK", "BFSK"):
        # Hasta 2026-12-22 estas tres caían en la rama QPSK sin avisar.
        from academic_core.domain.signals.trs_digital import ModulationKind, get_constellation_ideal_points

        ideal = get_constellation_ideal_points(ModulationKind(kind_str))
        bits_per_sym = len(ideal[0].bits)
        const_pts = [
            AdvancedConstellationPoint(symbol_index=idx, gray_bits=p.bits,
                                       natural_bits=format(idx, f"0{bits_per_sym}b"), i=p.i, q=p.q)
            for idx, p in enumerate(ideal)
        ]
        norm = 1.0
    elif kind_str == "QPSK":
        c = 1.0 / math.sqrt(2.0)
        gray_2 = ["00", "01", "11", "10"]
        nat_2 = ["00", "01", "10", "11"]
        coords = [(c, c), (-c, c), (-c, -c), (c, -c)]
        const_pts = [
            AdvancedConstellationPoint(symbol_index=idx, gray_bits=gray_2[idx], natural_bits=nat_2[idx], i=coords[idx][0], q=coords[idx][1])
            for idx in range(4)
        ]
        bits_per_sym = 2
        norm = c
    else:
        raise SignalsError(SignalsStatus.INVALID, f"modulacion desconocida: {kind_str!r}")

    # Generar secuencia aleatoria de símbolos
    num_symbols = max(500, min(100000, num_symbols))
    tx_indices = [rng.randrange(len(const_pts)) for _ in range(num_symbols)]
    tx_coords = [(const_pts[idx].i, const_pts[idx].q) for idx in tx_indices]

    # Transmitir a través del canal deteriorado
    rx_coords = apply_channel_impairments(
        tx_coords,
        impairments,
        bits_per_symbol=bits_per_sym,
        seed=seed,
    )

    # Demodulación por Máxima Verosimilitud (Minimum Euclidean Distance Detector)
    sym_errors = 0
    bit_errors = 0

    use_gray = (mapping == MappingScheme.GRAY)
    bits_int = [int(p.gray_bits if use_gray else p.natural_bits, 2) for p in const_pts]

    if square_levels is not None and backend.has_numpy:
        decisions = _nearest_square_qam(rx_coords, square_levels)
    else:
        points = [(cand_pt.i, cand_pt.q) for cand_pt in const_pts]
        decisions = _nearest_indices(rx_coords, points)
    for true_idx, best_idx in zip(tx_indices, decisions):
        if best_idx != true_idx:
            sym_errors += 1
            bit_errors += (bits_int[true_idx] ^ bits_int[best_idx]).bit_count()

    total_bits = num_symbols * bits_per_sym
    ser_emp = float(sym_errors) / float(num_symbols)
    ber_emp = float(bit_errors) / float(total_bits)

    ci_low, ci_high = wilson_score_interval(bit_errors, total_bits, confidence=0.95)

    return MonteCarloResult(
        num_symbols=num_symbols,
        num_bits=total_bits,
        symbol_errors=sym_errors,
        bit_errors=bit_errors,
        ser_emp=ser_emp,
        ber_emp=ber_emp,
        ber_ci_lower_95=ci_low,
        ber_ci_upper_95=ci_high,
        mapping=mapping,
    )


