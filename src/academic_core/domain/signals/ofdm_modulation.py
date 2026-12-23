# SPDX-License-Identifier: MIT
"""OFDM: modulacion IFFT, prefijo ciclico, pilotos, CFO, PAPR y BER.

Tema: cadena OFDM completa y verificable — modulador IFFT unitario con
prefijo ciclico (CP), canal multipath FIR (sin ISI si CP >= longitud del
canal), estimacion de canal por pilotos LS con interpolacion lineal,
ecualizacion ZF/MMSE por subportadora, estimacion de CFO por correlacion
del CP, medida de PAPR y recorte (clipping), y simulacion de BER
sembrada para BPSK/QPSK/16-QAM sobre AWGN y multipath.
"""

from __future__ import annotations

import cmath
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


def _ifft_ortho(x: Sequence[complex]) -> List[complex]:
    n = len(x)
    values = backend.ifft([complex(v) for v in x], n=n)
    scale = math.sqrt(n) if n else 0.0
    return [v * scale for v in values]


def _fft_ortho(x: Sequence[complex]) -> List[complex]:
    n = len(x)
    values = backend.fft([complex(v) for v in x], n=n)
    scale = math.sqrt(n) if n else 1.0
    return [v / scale for v in values]


def ofdm_modulate(symbols: Sequence[Sequence[complex]], cp_len: int) -> List[complex]:
    """Modulador OFDM: IFFT unitaria por simbolo + prefijo ciclico."""
    if cp_len < 0:
        raise SignalsError(SignalsStatus.INVALID, "cp_len debe ser >= 0")
    if not symbols or not symbols[0]:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un simbolo OFDM")
    n_sub = len(symbols[0])
    if any(len(sym) != n_sub for sym in symbols):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todos los simbolos deben tener igual numero de subportadoras")
    if backend.has_numpy:
        import numpy as np  # type: ignore

        mat = np.asarray(symbols, dtype=complex)
        time_mat = np.fft.ifft(mat, axis=1) * math.sqrt(n_sub)
        if cp_len:
            cp = time_mat[:, -cp_len:] if cp_len <= n_sub else np.pad(time_mat, ((0, 0), (cp_len - n_sub, 0)), mode="wrap")[:, :cp_len]
            # Preserve Python slice semantics when cp_len > n_sub (time_sym[-cp_len:] == time_sym)
            if cp_len > n_sub:
                cp = time_mat
            time_mat = np.concatenate((cp, time_mat), axis=1)
        return time_mat.ravel().tolist()
    out: List[complex] = []
    for sym in symbols:
        time_sym = _ifft_ortho([complex(v) for v in sym])
        if cp_len:
            out.extend(time_sym[-cp_len:])
        out.extend(time_sym)
    return out


def ofdm_demodulate(samples: Sequence[complex], n_sub: int, cp_len: int) -> List[List[complex]]:
    """Demodulador OFDM: retira el CP y aplica FFT unitaria por simbolo."""
    if n_sub < 2 or cp_len < 0:
        raise SignalsError(SignalsStatus.INVALID, "n_sub >= 2 y cp_len >= 0 requeridos")
    block = n_sub + cp_len
    n_tot = len(samples)
    if n_tot % block != 0:
        raise SignalsError(SignalsStatus.INVALID, "La longitud debe ser multiplo de n_sub+cp_len")
    if n_tot == 0:
        return []
    if backend.has_numpy:
        import numpy as np  # type: ignore

        mat = np.asarray(samples, dtype=complex).reshape(-1, block)
        freq = np.fft.fft(mat[:, cp_len:], axis=1) / math.sqrt(n_sub)
        return freq.tolist()
    vals = [complex(v) for v in samples]
    out: List[List[complex]] = []
    for start in range(0, len(vals), block):
        segment = vals[start + cp_len: start + block]
        out.append(_fft_ortho(segment))
    return out


@engine_entry
def apply_multipath_channel(samples: Sequence[complex], taps: Sequence[complex]) -> List[complex]:
    """Convolucion lineal con el canal FIR (salida truncada a la entrada, con cola cero al final descartada)."""
    if not taps:
        raise SignalsError(SignalsStatus.EMPTY, "El canal no puede estar vacio")
    if not samples:
        return []
    if backend.has_numpy:
        import numpy as np  # type: ignore

        x = np.asarray(samples, dtype=complex)
        h = np.asarray(taps, dtype=complex)
        return np.convolve(x, h)[: len(x)].tolist()
    out: List[complex] = []
    x_list = [complex(v) for v in samples]
    for n in range(len(x_list)):
        acc = 0.0j
        for k, hk in enumerate(taps):
            if n - k >= 0:
                acc += complex(hk) * x_list[n - k]
        out.append(acc)
    return out


@engine_entry
def channel_frequency_response(taps: Sequence[complex], n_sub: int) -> List[complex]:
    """H[k] = sum_l h[l] e^{-j2pi k l/N} para k=0..N-1."""
    if backend.has_numpy and n_sub > 0:
        import numpy as np  # type: ignore

        return np.fft.fft(np.asarray(taps, dtype=complex), n=n_sub).tolist()
    out = []
    for k in range(n_sub):
        acc = 0.0j
        for l, hk in enumerate(taps):
            acc += complex(hk) * cmath.exp(complex(0.0, -2.0 * math.pi * k * l / n_sub))
        out.append(acc)
    return out


@engine_entry
def papr_db(samples: Sequence[complex]) -> float:
    """PAPR = max|x|^2 / media(|x|^2) en dB."""
    vals = [abs(complex(v)) ** 2 for v in samples]
    if not vals:
        raise SignalsError(SignalsStatus.EMPTY, "Senal vacia")
    mean_pow = sum(vals) / len(vals)
    if mean_pow <= 0:
        raise SignalsError(SignalsStatus.INVALID, "Potencia media nula")
    return 10.0 * math.log10(max(vals) / mean_pow)


@fail_closed
def ofdm_clip(samples: Sequence[complex], clip_ratio: float) -> Tuple[List[complex], List[complex]]:
    """Recorte duro a clip_ratio * RMS (devuelve (recortada, error))."""
    require_finite("ofdm_clip", locals())
    if clip_ratio <= 0:
        raise SignalsError(SignalsStatus.INVALID, "clip_ratio debe ser > 0")
    x = [complex(v) for v in samples]
    rms = math.sqrt(sum(abs(v) ** 2 for v in x) / len(x)) if x else 0.0
    thr = clip_ratio * rms
    out: List[complex] = []
    err: List[complex] = []
    for v in x:
        mag = abs(v)
        clipped = v * (thr / mag) if mag > thr else v
        out.append(clipped)
        err.append(clipped - v)
    return out, err


@engine_entry
def estimate_ofdm_cfo_cp(samples: Sequence[complex], n_sub: int, cp_len: int, n_blocks: int = 1) -> float:
    """CFO (ciclos/muestra) por correlacion CP-cola (metodo de Moose simplificado).

    R = sum_b sum_{n=0}^{cp-1} y[bB + n] conj(y[bB + n + N]) sobre los ``n_blocks``
    primeros simbolos (B = N + cp) tiene fase -2 pi F_off N (el CP repite la cola del
    cuerpo), luego F_off = -angle(R) / (2 pi N). Con ``n_blocks`` = 1 usa solo el primer
    simbolo (comportamiento historico); sumar los bloques reduce la varianza en 1/n_blocks
    (añadido el 2026-12-20, SIG-GAP-04).
    """
    if n_sub < 2 or cp_len < 1 or n_blocks < 1 or len(samples) < n_blocks * (n_sub + cp_len):
        raise SignalsError(SignalsStatus.INVALID, "Parametros invalidos para estimar CFO por CP")
    acc = 0.0j
    block = n_sub + cp_len
    for b in range(n_blocks):
        base = b * block
        for n in range(cp_len):
            acc += complex(samples[base + n]) * complex(samples[base + n + n_sub]).conjugate()
    if acc == 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Correlacion CP nula")
    return -cmath.phase(acc) / (2.0 * math.pi * n_sub)


@fail_closed
def apply_cfo(samples: Sequence[complex], cfo_norm: float) -> List[complex]:
    """Aplica rampa de fase e^{j2pi F n} (F en ciclos/muestra)."""
    require_finite("apply_cfo", locals())
    return [complex(v) * cmath.exp(complex(0.0, 2.0 * math.pi * cfo_norm * n)) for n, v in enumerate(samples)]


@fail_closed
def correct_cfo(samples: Sequence[complex], cfo_norm: float) -> List[complex]:
    """Elimina la rampa de fase estimada."""
    require_finite("correct_cfo", locals())
    return apply_cfo(samples, -cfo_norm)


@fail_closed
def estimate_channel_ls_pilots(received_symbol: Sequence[complex], pilot_positions: Sequence[int], pilot_values: Sequence[complex]) -> List[complex]:
    """LS en pilotos + interpolacion lineal compleja sobre las subportadoras."""
    require_finite("estimate_channel_ls_pilots", locals(), nonempty=("received_symbol",))
    n = len(received_symbol)
    if len(pilot_positions) != len(pilot_values) or not pilot_positions:
        raise SignalsError(SignalsStatus.INVALID, "Pilotos invalidos")
    H = [0.0j] * n
    estimates: List[complex] = []
    for pos, pv in zip(pilot_positions, pilot_values):
        if pv == 0:
            raise SignalsError(SignalsStatus.INVALID, "El valor del piloto no puede ser cero")
        estimates.append(complex(received_symbol[pos]) / complex(pv))
    order = sorted(range(len(pilot_positions)), key=lambda i: pilot_positions[i])
    pos_sorted = [pilot_positions[i] for i in order]
    est_sorted = [estimates[i] for i in order]
    for k in range(n):
        if k <= pos_sorted[0]:
            H[k] = est_sorted[0]
        elif k >= pos_sorted[-1]:
            H[k] = est_sorted[-1]
        else:
            for idx in range(len(pos_sorted) - 1):
                if pos_sorted[idx] <= k <= pos_sorted[idx + 1]:
                    span = pos_sorted[idx + 1] - pos_sorted[idx]
                    frac = (k - pos_sorted[idx]) / span if span else 0.0
                    H[k] = est_sorted[idx] * (1.0 - frac) + est_sorted[idx + 1] * frac
                    break
    return H


@fail_closed
def equalize_symbol(received: Sequence[complex], channel_est: Sequence[complex], noise_var_per_subcarrier: float = 0.0, method: str = "mmse") -> List[complex]:
    """Ecualiza por subportadora: ZF (Y/H) o MMSE (conj(H)Y/(|H|^2+sigma2))."""
    require_finite("equalize_symbol", locals())
    if len(received) != len(channel_est):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Recepcion y canal con igual longitud requeridas")
    out: List[complex] = []
    for y, h in zip(received, channel_est):
        if method == "zf":
            if h == 0:
                raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Canal nulo en una subportadora (ZF imposible)")
            out.append(complex(y) / complex(h))
        elif method == "mmse":
            denom = abs(complex(h)) ** 2 + noise_var_per_subcarrier
            out.append(complex(h).conjugate() * complex(y) / denom if denom > 0 else 0.0j)
        else:
            raise SignalsError(SignalsStatus.INVALID, "method debe ser 'zf' o 'mmse'")
    return out


#: SignalsLab's historic bit labels of the OFDM/MIMO constellations, in their
#: historic order (the seeded simulations draw indices from this order), and the
#: canonical ``comms`` label of the same point.  BPSK and QPSK use a different
#: labelling from comms (bit 1 -> positive axis); 16-QAM labels coincide.
_HISTORIC_LABELS = {
    "bpsk": [((0,), (1,)), ((1,), (0,))],
    "qpsk": [((0, 0), (1, 1)), ((0, 1), (0, 1)), ((1, 1), (0, 0)), ((1, 0), (1, 0))],
    "16qam": [(a + b, a + b) for a in ((0, 0), (0, 1), (1, 1), (1, 0))
              for b in ((0, 0), (0, 1), (1, 1), (1, 0))],
}


def constellation_points(kind: str) -> List[Tuple[complex, Tuple[int, ...]]]:
    """Constelación con bits asociados (Gray en QPSK/16QAM). Forma (punto, bits).

    Geometría del motor canónico ``comms`` (bpsk/qpsk/mqam(16), Decimal,
    Es = 1; SIG-GAP-07).  El adaptador conserva las etiquetas y el orden
    históricos (``_HISTORIC_LABELS``).  QPSK se separa 1 ulp de la versión
    flotante anterior (comms da 1/sqrt(2) redondeado correctamente)."""
    return list(_constellation_table(kind))


@lru_cache(maxsize=16)
def _constellation_table(kind: str) -> Tuple[Tuple[complex, Tuple[int, ...]], ...]:
    from academic_core.domain.circuits.comms.constellation import (
        bpsk_constellation,
        mqam_constellation,
        qpsk_constellation,
    )

    k = kind.lower().strip()
    builders = {"bpsk": bpsk_constellation, "qpsk": qpsk_constellation, "16qam": lambda: mqam_constellation(16)}
    if k not in builders:
        raise SignalsError(SignalsStatus.INVALID, f"Constelacion desconocida: {kind!r}")
    by_label = {tuple(p.label): complex(float(p.coordinate.re), float(p.coordinate.im))
                for p in builders[k]().points}
    return tuple((by_label[canon], hist) for hist, canon in _HISTORIC_LABELS[k])


def _nearest_point(value: complex, constellation: Sequence[Tuple[complex, Tuple[int, ...]]]) -> Tuple[complex, Tuple[int, ...]]:
    distances = [abs(value - point) for point, _bits in constellation]
    return constellation[distances.index(min(distances))]


def _nearest_points(values: list, constellation) -> list:
    """:func:`_nearest_point` of each value, with the distances of a whole OFDM symbol at once.

    ``hypot`` of the parts is what ``abs`` of a complex computes; non-finite distances go one by one."""
    if backend.has_numpy and values:
        import numpy as np

        points = np.array([point for point, _bits in constellation], dtype=complex)
        received = np.array(values, dtype=complex)
        with np.errstate(all="ignore"):
            distances = np.hypot(received.real[:, None] - points.real, received.imag[:, None] - points.imag)
        if np.isfinite(distances).all():
            return [constellation[i] for i in distances.argmin(axis=1).tolist()]
    return [_nearest_point(value, constellation) for value in values]


@dataclass(frozen=True)
class OfdmBerResult:
    ber: float
    ser: float
    bit_errors: int
    symbol_errors: int
    total_bits: int
    total_symbols: int
    papr_mean_db: float
    papr_max_db: float
    csi_quality: str
    #: CFO estimado por el CP (ciclos/muestra); None si no se aplicó CFO.
    cfo_estimate: Optional[float] = None


@fail_closed
def simulate_ofdm_ber(
    kind: str = "qpsk",
    n_sub: int = 64,
    cp_len: int = 16,
    channel_taps: Optional[Sequence[complex]] = None,
    snr_db: float = 10.0,
    n_symbols: int = 40,
    seed: int = 1234,
    csi: str = "perfect",
    pilot_spacing: int = 8,
    cfo_norm: float = 0.0,
    cfo_estimation: str = "noisy",
) -> OfdmBerResult:
    """Cadena OFDM sembrada completa y medida de BER/SER/PAPR.

    ``csi``: 'perfect' (canal exacto conocido), 'pilot_ls' (pilotos comb
    cada ``pilot_spacing`` subportadoras, LS + interpolacion, MMSE) o
    'none' (sin ecualizar). El CFO aplicado se corrige con el estimador
    CP antes de demodular cuando cfo_norm != 0.

    ``cfo_norm`` (ciclos/muestra) debe cumplir |cfo_norm| < 1/(2·n_sub): fuera de ese
    rango la fase de la correlación CP se pliega y el estimador devuelve otro CFO; antes
    se aceptaba y la BER se disparaba sin aviso (corregido el 2026-12-20, SIG-GAP-04).
    ``cfo_estimation``: 'noisy' (por defecto desde el 2026-12-20, SIG-GAP-04) suma el ruido
    antes de estimar el CFO, como un receptor real (estimador de trama: correlación del CP
    de todos los símbolos); el CFO residual produce ICI y deriva de fase.
    'noiseless' (el comportamiento anterior) estima antes de sumar el ruido, una
    idealización que corrige el CFO exactamente. El ruido es la misma secuencia en ambos.
    """
    require_finite("simulate_ofdm_ber", locals())
    if cfo_estimation not in ("noiseless", "noisy"):
        raise SignalsError(SignalsStatus.INVALID, "cfo_estimation debe ser 'noiseless' o 'noisy'")
    if cfo_norm != 0.0 and (not math.isfinite(cfo_norm) or abs(cfo_norm) >= 1.0 / (2.0 * n_sub)):
        raise SignalsError(SignalsStatus.INVALID,
                           f"cfo_norm fuera del rango identificable por el CP: |F| < 1/(2·n_sub) = {1.0 / (2.0 * n_sub):.6g}")
    constellation = constellation_points(kind)
    bits_per_symbol = len(constellation[0][1])
    rng = random.Random(seed)
    taps = [complex(v) for v in channel_taps] if channel_taps is not None else [1.0 + 0.0j]
    if cp_len < len(taps) - 1 and csi == "perfect":
        pass  # se permite para medir el error con CP corto
    pilot_positions = list(range(0, n_sub, pilot_spacing)) if csi == "pilot_ls" else []
    pilot_value = 1.0 + 0.0j
    # Generar simbolos por posicion.
    symbols: List[List[complex]] = []
    info_positions_all: List[List[int]] = []
    for _sym in range(n_symbols):
        row: List[complex] = []
        data_idx: List[int] = []
        for pos in range(n_sub):
            if csi == "pilot_ls" and pos in pilot_positions:
                row.append(pilot_value)
            else:
                pt, _bits = constellation[rng.randrange(len(constellation))]
                row.append(pt)
                data_idx.append(pos)
        symbols.append(row)
        info_positions_all.append(data_idx)
    # Potencia media por subportadora en tiempo (Parseval unitario): Es=1
    # para constelaciones normalizadas arriba. Ruido AWGN: var por muestra
    # temporal = N0 con SNR = Es / N0  (por subportadora equivalente).
    es = 1.0
    n0 = es / (10.0 ** (snr_db / 10.0))
    wave = ofdm_modulate(symbols, cp_len)
    paprs = []
    block = n_sub + cp_len
    for s_idx in range(n_symbols):
        paprs.append(papr_db(wave[s_idx * block:(s_idx + 1) * block]))
    received_wave = apply_multipath_channel(wave, taps)
    sigma = math.sqrt(n0 / 2.0)
    gauss = rng.gauss
    noise = [complex(gauss(0, sigma), gauss(0, sigma)) for _ in received_wave]
    cfo_est: Optional[float] = None
    if cfo_norm != 0.0:
        received_wave = apply_cfo(received_wave, cfo_norm)
        if cfo_estimation == "noisy":
            received_wave = [v + w for v, w in zip(received_wave, noise)]
            # estimador de trama: suma las correlaciones del CP de todos los simbolos
            cfo_est = estimate_ofdm_cfo_cp(received_wave, n_sub, cp_len, n_blocks=n_symbols)
            noisy = correct_cfo(received_wave, cfo_est)
        else:
            cfo_est = estimate_ofdm_cfo_cp(received_wave, n_sub, cp_len)
            received_wave = correct_cfo(received_wave, cfo_est)
    if cfo_norm == 0.0 or cfo_estimation == "noiseless":
        noisy = [v + w for v, w in zip(received_wave, noise)]
    freq_symbols = ofdm_demodulate(noisy, n_sub, cp_len)
    H_true = channel_frequency_response(taps, n_sub)
    bit_errors = 0
    symbol_errors = 0
    total_bits = 0
    total_symbols = 0
    pilot_values = [pilot_value] * len(pilot_positions)
    labels = {point: bits for point, bits in reversed(constellation)}  # first label of each point
    for s_idx, recv_sym in enumerate(freq_symbols):
        if csi == "perfect":
            est_sym = equalize_symbol(recv_sym, H_true, n0, method="mmse")
        elif csi == "pilot_ls":
            H_est = estimate_channel_ls_pilots(recv_sym, pilot_positions, pilot_values)
            est_sym = equalize_symbol(recv_sym, H_est, n0, method="mmse")
        elif csi == "none":
            est_sym = list(recv_sym)
        else:
            raise SignalsError(SignalsStatus.INVALID, "csi debe ser 'perfect', 'pilot_ls' o 'none'")
        positions = info_positions_all[s_idx]
        total_symbols += len(positions)
        total_bits += bits_per_symbol * len(positions)
        decided = _nearest_points([est_sym[pos] for pos in positions], constellation)
        for pos, (dec_pt, dec_bits) in zip(positions, decided):
            true_pt = symbols[s_idx][pos]
            if dec_pt != true_pt:  # equal points carry equal labels: no bit errors
                symbol_errors += 1
                bit_errors += sum(1 for a, b in zip(dec_bits, labels[true_pt]) if a != b)
    return OfdmBerResult(
        ber=bit_errors / total_bits if total_bits else 0.0,
        ser=symbol_errors / total_symbols if total_symbols else 0.0,
        bit_errors=bit_errors,
        symbol_errors=symbol_errors,
        total_bits=total_bits,
        total_symbols=total_symbols,
        papr_mean_db=sum(paprs) / len(paprs) if paprs else 0.0,
        papr_max_db=max(paprs) if paprs else 0.0,
        csi_quality=csi,
        cfo_estimate=cfo_est,
    )