# SPDX-License-Identifier: MIT
"""Compresion multimedia: imagen DCT (tipo JPEG), LPC de voz y DCT de audio.

Tema: codificacion de imagen en escala de grises por bloques 8x8 con
DCT-II, cuantizacion con la tabla de luminancia JPEG escalada por
calidad, estimacion de tasa por entropia de orden 0 de los coeficientes
cuantizados y PSNR; analisis LPC (Levinson) con sintesis estable desde
el residuo; y compresion de audio por DCT conservando los coeficientes
mayores por trama, con SNR medida.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import List, Sequence

from academic_core.domain.circuits.signals.discrete_transforms import (
    dct_ii,
    dct_ii_2d,
    idct_ii,
    idct_ii_2d,
)
from academic_core.domain.circuits.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.circuits.signals.parameter_estimation import levinson_durbin
from academic_core.domain.circuits.signals.stochastic_processes import estimate_autocorrelation


JPEG_LUMINANCE_TABLE = [
    [16, 11, 10, 16, 24, 40, 51, 61],
    [12, 12, 14, 19, 26, 58, 60, 55],
    [14, 13, 16, 24, 40, 57, 69, 56],
    [14, 17, 22, 29, 51, 87, 80, 62],
    [18, 22, 37, 56, 68, 109, 103, 77],
    [24, 35, 55, 64, 81, 104, 113, 92],
    [49, 64, 78, 87, 103, 121, 120, 101],
    [72, 92, 95, 98, 112, 100, 103, 99],
]


def jpeg_quantization_table(quality: int) -> List[List[int]]:
    """Tabla JPEG escalada por calidad (1..100), convencion clasica."""
    if not (1 <= quality <= 100):
        raise SignalsError(SignalsStatus.INVALID, "quality debe estar en [1, 100]")
    scale = 5000.0 / quality if quality < 50 else 200.0 - 2.0 * quality
    table = []
    for row in JPEG_LUMINANCE_TABLE:
        out_row = []
        for base in row:
            val = int(math.floor((base * scale + 50.0) / 100.0))
            out_row.append(max(1, min(255, val)))
        table.append(out_row)
    return table


def psnr_db(original: Sequence[Sequence[float]], reconstructed: Sequence[Sequence[float]]) -> float:
    """PSNR en dB para imagenes en [0,255] (inf si MSE = 0)."""
    if len(original) != len(reconstructed) or any(len(a) != len(b) for a, b in zip(original, reconstructed)):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Las imagenes deben tener igual tamano")
    n = sum(len(row) for row in original)
    if n == 0:
        raise SignalsError(SignalsStatus.EMPTY, "Imagen vacia")
    mse = sum((float(a) - float(b)) ** 2 for ro, rr in zip(original, reconstructed) for a, b in zip(ro, rr)) / n
    if mse <= 0.0:
        return float("inf")
    return 10.0 * math.log10(255.0 * 255.0 / mse)


@dataclass(frozen=True)
class ImageCompressionResult:
    reconstructed: List[List[float]]
    mse: float
    psnr_db: float
    estimated_bytes: int
    original_bytes: int
    compression_ratio: float
    nonzero_fraction: float
    quality: int


def _entropy_estimate_bytes(quantized_blocks: Sequence[Sequence[Sequence[int]]]) -> int:
    counts: Counter = Counter()
    total = 0
    for block in quantized_blocks:
        for row in block:
            for v in row:
                counts[int(v)] += 1
                total += 1
    if total == 0:
        return 0
    bits = 0.0
    for c in counts.values():
        p = c / total
        bits -= c * math.log2(p)
    return int(math.ceil(bits / 8.0))


def compress_image_grayscale(image: Sequence[Sequence[float]], quality: int = 75) -> ImageCompressionResult:
    """Codec DCT 8x8 con desplazamiento de nivel (-128) y cuantizacion JPEG.

    La imagen se rellena replicando el borde hasta multiplo de 8 y la
    reconstruccion se recorta al tamano original.
    """
    if not image or not image[0]:
        raise SignalsError(SignalsStatus.EMPTY, "Imagen vacia")
    rows_in = len(image)
    cols_in = len(image[0])
    if any(len(r) != cols_in for r in image):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La imagen debe ser rectangular")
    for row in image:
        for v in row:
            if not (0.0 <= float(v) <= 255.0):
                raise SignalsError(SignalsStatus.INVALID, "Los pixeles deben estar en [0, 255]")
    table = jpeg_quantization_table(quality)
    padded_rows = ((rows_in + 7) // 8) * 8
    padded_cols = ((cols_in + 7) // 8) * 8

    def padded(r: int, c: int) -> float:
        return float(image[min(r, rows_in - 1)][min(c, cols_in - 1)]) - 128.0

    reconstructed_padded = [[0.0] * padded_cols for _ in range(padded_rows)]
    quantized_blocks: List[List[List[int]]] = []
    nonzero = 0
    total_coeffs = 0
    for br in range(0, padded_rows, 8):
        for bc in range(0, padded_cols, 8):
            block = [[padded(br + i, bc + j) for j in range(8)] for i in range(8)]
            coeffs = dct_ii_2d(block)
            qblock: List[List[int]] = []
            for i in range(8):
                qrow = []
                for j in range(8):
                    q = int(round(coeffs[i][j] / table[i][j]))
                    qrow.append(q)
                    total_coeffs += 1
                    if q != 0:
                        nonzero += 1
                qblock.append(qrow)
            quantized_blocks.append(qblock)
            deq = [[qblock[i][j] * table[i][j] for j in range(8)] for i in range(8)]
            rec = idct_ii_2d(deq)
            for i in range(8):
                for j in range(8):
                    reconstructed_padded[br + i][bc + j] = rec[i][j] + 128.0
    reconstructed = [
        [max(0.0, min(255.0, reconstructed_padded[r][c])) for c in range(cols_in)]
        for r in range(rows_in)
    ]
    mse = sum((float(image[r][c]) - reconstructed[r][c]) ** 2 for r in range(rows_in) for c in range(cols_in)) / (rows_in * cols_in)
    est_bytes = _entropy_estimate_bytes(quantized_blocks)
    orig_bytes = rows_in * cols_in
    return ImageCompressionResult(
        reconstructed=reconstructed,
        mse=mse,
        psnr_db=psnr_db(image, reconstructed),
        estimated_bytes=est_bytes,
        original_bytes=orig_bytes,
        compression_ratio=(orig_bytes / est_bytes) if est_bytes > 0 else float("inf"),
        nonzero_fraction=(nonzero / total_coeffs) if total_coeffs else 0.0,
        quality=quality,
    )


# ---------------------------------------------------------------------------
# LPC de voz (analisis Levinson + sintesis por el residuo)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class LpcResult:
    """Coeficientes LPC: xhat[n] = sum_k coeffs[k] x[n-1-k]; residuo completo."""

    predictor_coeffs: List[float]
    reflection_coeffs: List[float]
    residual: List[float]
    residual_variance: float
    order: int
    is_stable: bool


def lpc_encode(signal: Sequence[float], order: int) -> LpcResult:
    """Analisis LPC por autocorrelacion sesgada + Levinson-Durbin.

    El residuo tiene longitud N: para n < order los valores anteriores se
    tratan como cero (estado inicial nulo), de modo que
    ``lpc_synthesis`` reproduce la senal exactamente.
    """
    if order < 1 or len(signal) <= order:
        raise SignalsError(SignalsStatus.INVALID, "order >= 1 y N > order requeridos")
    x = [float(v) for v in signal]
    est = estimate_autocorrelation(x, order, remove_mean=False)
    res = levinson_durbin(est.biased, order)
    coeffs = res.predictor_coeffs
    residual: List[float] = []
    for n in range(len(x)):
        pred = sum(coeffs[k] * (x[n - 1 - k] if n - 1 - k >= 0 else 0.0) for k in range(order))
        residual.append(x[n] - pred)
    rv = sum(e * e for e in residual) / len(residual)
    stable = all(abs(k) < 1.0 for k in res.reflection_coeffs)
    return LpcResult(predictor_coeffs=coeffs, reflection_coeffs=res.reflection_coeffs, residual=residual, residual_variance=rv, order=order, is_stable=stable)


def lpc_synthesis(coeffs: Sequence[float], residual: Sequence[float]) -> List[float]:
    """Sintesis LPC desde estado nulo: xhat[n] = residuo[n] + sum_k c_k xhat[n-1-k]."""
    order = len(coeffs)
    out: List[float] = []
    for n, e in enumerate(residual):
        pred = sum(float(coeffs[k]) * (out[n - 1 - k] if n - 1 - k >= 0 else 0.0) for k in range(order))
        out.append(float(e) + pred)
    return out


# ---------------------------------------------------------------------------
# Compresion de audio por DCT (conserva los mayores coeficientes por trama)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AudioCompressionResult:
    reconstructed: List[float]
    snr_db: float
    keep_fraction: float
    compression_ratio: float
    frame_len: int


def compress_audio_dct(signal: Sequence[float], frame_len: int = 256, keep_fraction: float = 0.25) -> AudioCompressionResult:
    """DCT por trama conservando la fraccion mayor de coeficientes.

    La senal se rellena con ceros hasta multiplo de ``frame_len`` y la
    reconstruccion se recorta a la longitud original. La ratio de
    compresion es por cuenta de coeficientes (1/keep_fraction).
    """
    if frame_len < 2:
        raise SignalsError(SignalsStatus.INVALID, "frame_len debe ser >= 2")
    if not (0.0 < keep_fraction <= 1.0):
        raise SignalsError(SignalsStatus.INVALID, "keep_fraction debe estar en (0, 1]")
    x = [float(v) for v in signal]
    if not x:
        raise SignalsError(SignalsStatus.EMPTY, "Senal vacia")
    n_orig = len(x)
    padded_len = ((n_orig + frame_len - 1) // frame_len) * frame_len
    x = x + [0.0] * (padded_len - n_orig)
    keep = max(1, int(round(keep_fraction * frame_len)))
    out: List[float] = []
    for start in range(0, padded_len, frame_len):
        frame = x[start: start + frame_len]
        coeffs = dct_ii(frame)
        ranked = sorted(range(frame_len), key=lambda k: -abs(coeffs[k]))
        keep_set = set(ranked[:keep])
        filtered = [coeffs[k] if k in keep_set else 0.0 for k in range(frame_len)]
        out.extend(idct_ii(filtered))
    rec = out[:n_orig]
    sig_pow = sum(v * v for v in x[:n_orig]) / n_orig
    err_pow = sum((x[i] - rec[i]) ** 2 for i in range(n_orig)) / n_orig
    snr = 10.0 * math.log10(sig_pow / err_pow) if err_pow > 0 else float("inf")
    return AudioCompressionResult(reconstructed=rec, snr_db=snr, keep_fraction=keep_fraction, compression_ratio=1.0 / keep_fraction, frame_len=frame_len)

@dataclass(frozen=True)
class VideoCompressionResult:
    """Resultado del codec de video DCT/DPCM."""

    reconstructed_frames: List[List[List[float]]]
    mse: float
    psnr_db: float
    estimated_bytes: int
    original_bytes: int
    compression_ratio: float
    frame_count: int


def compress_video_dct(frames: Sequence[Sequence[Sequence[float]]], quality: int = 75) -> VideoCompressionResult:
    """Codec de video DCT con prediccion DPCM temporal.

    Primer frame: intra DCT (como la imagen). Frames siguientes: se
    codifica la diferencia frente al frame reconstruido anterior
    (desplazada +128) con el mismo codec DCT; la reconstruccion es
    acumulativa. frames: lista de imagenes en escala de grises [0,255].
    """
    if not frames:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un frame")
    table = jpeg_quantization_table(quality)
    reconstructed_frames: List[List[List[float]]] = []
    quantized_blocks_all: List[List[List[int]]] = []
    prev_rec: List[List[float]] | None = None
    total_mse = 0.0
    total_px = 0
    for frame in frames:
        rows_in = len(frame)
        cols_in = len(frame[0]) if rows_in else 0
        if rows_in == 0 or cols_in == 0 or any(len(r) != cols_in for r in frame):
            raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Frames rectangulares requeridos")
        if prev_rec is None:
            target = [[float(frame[r][c]) for c in range(cols_in)] for r in range(rows_in)]
            residual = [[target[r][c] - 128.0 for c in range(cols_in)] for r in range(rows_in)]
            base_is_residual = False
        else:
            if len(prev_rec) != rows_in or len(prev_rec[0]) != cols_in:
                raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todos los frames deben tener igual tamano")
            residual = [[float(frame[r][c]) - prev_rec[r][c] + 128.0 for c in range(cols_in)] for r in range(rows_in)]
            base_is_residual = True
        padded_rows = ((rows_in + 7) // 8) * 8
        padded_cols = ((cols_in + 7) // 8) * 8

        def padded_val(r: int, c: int) -> float:
            rr = min(r, rows_in - 1)
            cc = min(c, cols_in - 1)
            # Intra: residual ya es pixel-128. DPCM: residual es diff+128.
            return residual[rr][cc] if not base_is_residual else residual[rr][cc] - 128.0

        rec_padded = [[0.0] * padded_cols for _ in range(padded_rows)]
        for br in range(0, padded_rows, 8):
            for bc in range(0, padded_cols, 8):
                block = [[padded_val(br + i, bc + j) for j in range(8)] for i in range(8)]
                coeffs = dct_ii_2d(block)
                qblock = [[int(round(coeffs[i][j] / table[i][j])) for j in range(8)] for i in range(8)]
                quantized_blocks_all.append(qblock)
                deq = [[qblock[i][j] * table[i][j] for j in range(8)] for i in range(8)]
                recb = idct_ii_2d(deq)
                for i in range(8):
                    for j in range(8):
                        rec_padded[br + i][bc + j] = recb[i][j] + 128.0
        if prev_rec is None:
            rec_frame = [[max(0.0, min(255.0, rec_padded[r][c])) for c in range(cols_in)] for r in range(rows_in)]
        else:
            rec_frame = []
            for r in range(rows_in):
                row_out = []
                for c in range(cols_in):
                    val = prev_rec[r][c] + (rec_padded[r][c] - 128.0)
                    row_out.append(max(0.0, min(255.0, val)))
                rec_frame.append(row_out)
        for r in range(rows_in):
            for c in range(cols_in):
                total_mse += (float(frame[r][c]) - rec_frame[r][c]) ** 2
                total_px += 1
        reconstructed_frames.append(rec_frame)
        prev_rec = rec_frame
    mse = total_mse / total_px if total_px else 0.0
    est = _entropy_estimate_bytes(quantized_blocks_all)
    orig = total_px
    return VideoCompressionResult(
        reconstructed_frames=reconstructed_frames,
        mse=mse,
        psnr_db=(10.0 * math.log10(255.0 * 255.0 / mse) if mse > 0 else float("inf")),
        estimated_bytes=est,
        original_bytes=orig,
        compression_ratio=(orig / est) if est > 0 else float("inf"),
        frame_count=len(frames),
    )