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
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from academic_core.domain.signals.discrete_transforms import (
    _dct_blocks,
    _idct_blocks,
    dct_ii,
    dct_ii_2d,
    idct_ii,
)
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.jpeg_baseline import decode_jpeg_gray, encode_jpeg_gray, quantize_block
from academic_core.domain.signals.motion_compensation import compensate, estimate_motion
from academic_core.domain.signals.parameter_estimation import levinson_durbin
from academic_core.domain.signals.stochastic_processes import estimate_autocorrelation
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry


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
    """Tabla JPEG escalada por calidad (1..100) con la regla de la biblioteca IJG
    (``jpeg_quality_scaling``: factor 5000/q con división ENTERA si q < 50, 200 − 2q si
    no; (base·factor + 50) div 100, recortado a [1, 255] por ser baseline).

    2026-12-20 (SIG-GAP-06): el factor se calculaba en coma flotante (5000.0/q) y la
    tabla difería de la de libjpeg en 34 de las 100 calidades."""
    if isinstance(quality, bool) or not isinstance(quality, int) or not (1 <= quality <= 100):
        raise SignalsError(SignalsStatus.INVALID, "quality debe ser un entero en [1, 100]")
    scale = 5000 // quality if quality < 50 else 200 - 2 * quality
    return [[max(1, min(255, (base * scale + 50) // 100)) for base in row] for row in JPEG_LUMINANCE_TABLE]


@engine_entry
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
    """Resultado del codec de imagen.

    ``reconstructed`` es la reconstrucción en coma flotante (antes de redondear) y
    ``reconstructed_u8`` lo que entrega un decodificador: muestras enteras de 8 bits
    obtenidas DECODIFICANDO ``bitstream``, un fichero JFIF baseline real
    (SIG-GAP-06). ``estimated_bytes`` es la cota de entropía de orden 0 de los
    coeficientes (estimación histórica); ``coded_bytes`` el tamaño real del fichero."""

    reconstructed: List[List[float]]
    mse: float
    psnr_db: float
    estimated_bytes: int
    original_bytes: int
    compression_ratio: float
    nonzero_fraction: float
    quality: int
    quantized_blocks: List[List[List[int]]] = field(default_factory=list)
    quantization_table: List[List[int]] = field(default_factory=list)
    bitstream: bytes = b""
    reconstructed_u8: List[List[int]] = field(default_factory=list)
    coded_bytes: int = 0
    bits_per_pixel: float = 0.0
    coded_compression_ratio: float = 0.0
    psnr_u8_db: float = 0.0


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


def _check_image(image: Sequence[Sequence[float]]) -> Tuple[int, int]:
    if not image or not image[0]:
        raise SignalsError(SignalsStatus.EMPTY, "Imagen vacia")
    rows_in, cols_in = len(image), len(image[0])
    if any(len(r) != cols_in for r in image):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "La imagen debe ser rectangular")
    for row in image:
        for v in row:
            if not (0.0 <= float(v) <= 255.0):
                raise SignalsError(SignalsStatus.INVALID, "Los pixeles deben estar en [0, 255]")
    if rows_in > 65535 or cols_in > 65535:
        raise SignalsError(SignalsStatus.INVALID, "JPEG baseline admite hasta 65535 x 65535")
    return rows_in, cols_in


def _code_plane(plane: Sequence[Sequence[float]], table: Sequence[Sequence[int]]):
    """DCT 8×8 + cuantización de un plano ya desplazado; relleno por réplica del borde.
    Devuelve (bloques cuantizados, plano reconstruido en coma flotante, sin desplazar)."""
    rows_in, cols_in = len(plane), len(plane[0])
    pr, pc = ((rows_in + 7) // 8) * 8, ((cols_in + 7) // 8) * 8
    rec = [[0.0] * pc for _ in range(pr)]
    raw_blocks = [
        [[float(plane[min(br + i, rows_in - 1)][min(bc + j, cols_in - 1)]) for j in range(8)] for i in range(8)]
        for br in range(0, pr, 8)
        for bc in range(0, pc, 8)
    ]
    from academic_core.domain.signals.jpeg_baseline import round_half_away

    dct_all = _dct_blocks(raw_blocks)
    qblocks: List[List[List[int]]] = [
        [[round_half_away(c / t) for c, t in zip(row, trow)] for row, trow in zip(blk, table)]
        for blk in dct_all
    ]
    deq = [[[q[i][j] * table[i][j] for j in range(8)] for i in range(8)] for q in qblocks]
    corners = ((br, bc) for br in range(0, pr, 8) for bc in range(0, pc, 8))
    for (br, bc), back in zip(corners, _idct_blocks(deq)):
        for i in range(8):
            rec[br + i][bc:bc + 8] = back[i]
    return qblocks, rec


def compress_image_grayscale(image: Sequence[Sequence[float]], quality: int = 75) -> ImageCompressionResult:
    """Codec JPEG baseline en gris de 8 bits (perfil en ``jpeg_baseline``).

    Desplazamiento de nivel −128, DCT 8×8, cuantización con la tabla de luminancia
    escalada por calidad (regla IJG) y redondeo al más cercano (empates lejos de
    cero), codificación de Huffman con las tablas del anexo K y fichero JFIF. La
    imagen se rellena replicando el borde hasta múltiplo de 8 y la reconstrucción se
    recorta al tamaño original. Los píxeles pueden ser reales en [0, 255]: el códec
    los cuantiza como lo haría con muestras enteras (el fichero solo guarda
    coeficientes)."""
    rows_in, cols_in = _check_image(image)
    table = jpeg_quantization_table(quality)
    qblocks, rec_p = _code_plane([[float(v) - 128.0 for v in row] for row in image], table)
    reconstructed = [[max(0.0, min(255.0, rec_p[r][c] + 128.0)) for c in range(cols_in)] for r in range(rows_in)]
    n = rows_in * cols_in
    mse = sum((float(image[r][c]) - reconstructed[r][c]) ** 2 for r in range(rows_in) for c in range(cols_in)) / n
    nonzero = sum(1 for b in qblocks for row in b for v in row if v != 0)
    est_bytes = _entropy_estimate_bytes(qblocks)
    bitstream = encode_jpeg_gray(qblocks, table, cols_in, rows_in)
    decoded = decode_jpeg_gray(bitstream).samples
    return ImageCompressionResult(
        reconstructed=reconstructed,
        mse=mse,
        psnr_db=psnr_db(image, reconstructed),
        estimated_bytes=est_bytes,
        original_bytes=n,
        compression_ratio=(n / est_bytes) if est_bytes > 0 else float("inf"),
        nonzero_fraction=nonzero / (64 * len(qblocks)),
        quality=quality,
        quantized_blocks=qblocks,
        quantization_table=table,
        bitstream=bitstream,
        reconstructed_u8=decoded,
        coded_bytes=len(bitstream),
        bits_per_pixel=8.0 * len(bitstream) / n,
        coded_compression_ratio=n / len(bitstream),
        psnr_u8_db=psnr_db(image, decoded),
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
    if isinstance(order, bool) or not isinstance(order, int) or order < 1 or len(signal) <= order:
        raise SignalsError(SignalsStatus.INVALID, "order >= 1 y N > order requeridos")
    x = [float(v) for v in signal]
    if not all(math.isfinite(v) for v in x):
        raise SignalsError(SignalsStatus.INVALID, "las muestras deben ser finitas")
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
    require_finite("lpc_synthesis", locals())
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


@engine_entry
def compress_audio_dct(signal: Sequence[float], frame_len: int = 256, keep_fraction: float = 0.25) -> AudioCompressionResult:
    """DCT por trama conservando la fraccion mayor de coeficientes.

    La senal se rellena con ceros hasta multiplo de ``frame_len`` y la
    reconstruccion se recorta a la longitud original. La ratio de
    compresion es por cuenta de coeficientes (1/keep_fraction).
    """
    if isinstance(frame_len, bool) or not isinstance(frame_len, int) or frame_len < 2:
        raise SignalsError(SignalsStatus.INVALID, "frame_len debe ser >= 2")
    if not (0.0 < keep_fraction <= 1.0):
        raise SignalsError(SignalsStatus.INVALID, "keep_fraction debe estar en (0, 1]")
    x = [float(v) for v in signal]
    if not x:
        raise SignalsError(SignalsStatus.EMPTY, "Senal vacia")
    if not all(math.isfinite(v) for v in x):
        raise SignalsError(SignalsStatus.INVALID, "las muestras deben ser finitas")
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
    """Resultado del codec de video DCT con predicción temporal.

    ``estimated_bytes`` = cota de entropía de orden 0 de los coeficientes
    cuantizados + la de las componentes de los vectores de movimiento (no hay
    formato de flujo de bits de vídeo: es una estimación, ver el perfil)."""

    reconstructed_frames: List[List[List[float]]]
    mse: float
    psnr_db: float
    estimated_bytes: int
    original_bytes: int
    compression_ratio: float
    frame_count: int
    motion_search: int = 0
    motion_vectors: List[List[Tuple[int, int]]] = field(default_factory=list)
    frame_psnr_db: List[float] = field(default_factory=list)
    motion_bytes: int = 0


def _vector_entropy_bytes(vectors: Sequence[Tuple[int, int]]) -> int:
    comps = [c for v in vectors for c in v]
    if not comps:
        return 0
    counts = Counter(comps)
    bits = -sum(c * math.log2(c / len(comps)) for c in counts.values())
    return int(math.ceil(bits / 8.0))


def compress_video_dct(frames: Sequence[Sequence[Sequence[float]]], quality: int = 75,
                       motion_search: int = 0) -> VideoCompressionResult:
    """Codec de video DCT con predicción temporal.

    Primer frame: intra (como la imagen). Frames siguientes: se codifica con la DCT
    el residuo frente a una predicción hecha con el frame reconstruido anterior; la
    reconstrucción suma el residuo decodificado a la predicción.

    * ``motion_search = 0``: predicción DPCM (el frame anterior tal cual), el
      comportamiento histórico.
    * ``motion_search = R > 0``: compensación de movimiento por bloques 8×8,
      búsqueda completa de vectores enteros |dy|, |dx| ≤ R
      (``motion_compensation.estimate_motion``) sobre el frame reconstruido
      anterior; los vectores se cuentan en ``estimated_bytes``.

    frames: imágenes en gris [0, 255] del mismo tamaño."""
    if not frames:
        raise SignalsError(SignalsStatus.EMPTY, "Se necesita al menos un frame")
    if isinstance(motion_search, bool) or not isinstance(motion_search, int) or not 0 <= motion_search <= 64:
        raise SignalsError(SignalsStatus.INVALID, "motion_search debe ser un entero en [0, 64]")
    table = jpeg_quantization_table(quality)
    rows_in, cols_in = _check_image(frames[0])
    reconstructed_frames: List[List[List[float]]] = []
    all_blocks: List[List[List[int]]] = []
    all_vectors: List[Tuple[int, int]] = []
    per_frame_vectors: List[List[Tuple[int, int]]] = []
    frame_psnr: List[float] = []
    prev_rec: Optional[List[List[float]]] = None
    total_se = 0.0
    for frame in frames:
        if _check_image(frame) != (rows_in, cols_in):
            raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "Todos los frames deben tener igual tamano")
        if prev_rec is None:
            pred = [[128.0] * cols_in for _ in range(rows_in)]
            vectors: List[Tuple[int, int]] = []
        elif motion_search > 0:
            mf = estimate_motion(frame, prev_rec, 8, motion_search)
            pred = compensate(prev_rec, mf, rows_in, cols_in)
            vectors = list(mf.vectors)
        else:
            pred = prev_rec
            vectors = []
        residual = [[float(frame[r][c]) - pred[r][c] for c in range(cols_in)] for r in range(rows_in)]
        qblocks, rec_res = _code_plane(residual, table)
        all_blocks.extend(qblocks)
        all_vectors.extend(vectors)
        per_frame_vectors.append(vectors)
        rec_frame = [[max(0.0, min(255.0, pred[r][c] + rec_res[r][c])) for c in range(cols_in)]
                     for r in range(rows_in)]
        se = sum((float(frame[r][c]) - rec_frame[r][c]) ** 2 for r in range(rows_in) for c in range(cols_in))
        total_se += se
        frame_psnr.append(psnr_db(frame, rec_frame))
        reconstructed_frames.append(rec_frame)
        prev_rec = rec_frame
    total_px = rows_in * cols_in * len(frames)
    mse = total_se / total_px
    mv_bytes = _vector_entropy_bytes(all_vectors)
    est = _entropy_estimate_bytes(all_blocks) + mv_bytes
    return VideoCompressionResult(
        reconstructed_frames=reconstructed_frames,
        mse=mse,
        psnr_db=(10.0 * math.log10(255.0 * 255.0 / mse) if mse > 0 else float("inf")),
        estimated_bytes=est,
        original_bytes=total_px,
        compression_ratio=(total_px / est) if est > 0 else float("inf"),
        frame_count=len(frames),
        motion_search=motion_search,
        motion_vectors=per_frame_vectors,
        frame_psnr_db=frame_psnr,
        motion_bytes=mv_bytes,
    )
