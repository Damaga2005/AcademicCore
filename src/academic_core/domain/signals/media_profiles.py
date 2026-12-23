# SPDX-License-Identifier: MIT
"""Catalogue of the media profiles SignalsLab admits (SIG-GAP-06, 2026-12-20).

Each profile states the format, the admitted parameters and ranges, what the rate
figure means (a real bitstream or an estimate), the objective metrics, the
conformance references and what is rejected.  The engine functions named in
``entry_points`` enforce the ranges (they raise ``SignalsError`` outside them);
``tools/signals_media_profiles.py`` renders this catalogue with its evidence into
``docs/labs/SIGNALS_MEDIA_PROFILES.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class MediaProfile:
    name: str
    media: str
    format: str
    entry_points: Tuple[str, ...]
    parameters: Tuple[Tuple[str, str], ...]
    rate: str
    metrics: Tuple[str, ...]
    conformance: Tuple[str, ...]
    rejected: Tuple[str, ...]


PROFILES: Tuple[MediaProfile, ...] = (
    MediaProfile(
        name="image.jpeg-baseline-gray8",
        media="imagen",
        format="JPEG baseline (ITU-T T.81) secuencial Huffman, 1 componente de 8 bits, fichero JFIF",
        entry_points=("media_compression.compress_image_grayscale", "jpeg_baseline.encode_jpeg_gray",
                      "jpeg_baseline.decode_jpeg_gray", "jpeg_baseline.code_block"),
        parameters=(("tamaño", "1..65535 × 1..65535 píxeles (relleno por réplica del borde a múltiplo de 8)"),
                    ("muestras", "[0, 255]"),
                    ("calidad", "entero 1..100, tabla de luminancia escalada con la regla IJG"),
                    ("tablas de Huffman", "codificador: anexo K.3 (K.3/K.5); decodificador: cualquiera en DHT"),
                    ("intervalo de reinicio", "decodificador: DRI/RSTn admitidos; codificador: sin reinicios")),
        rate="real: bytes del fichero JFIF (coded_bytes, bits_per_pixel); estimated_bytes es una cota de entropía",
        metrics=("PSNR (pico 255) de la reconstrucción decodificada", "SSIM (Wang 2004)", "bits por píxel"),
        conformance=("libjpeg (vía Pillow) decodifica los ficheros del motor (±1 nivel)",
                     "el motor decodifica ficheros de libjpeg, tablas estándar y optimizadas (±1 nivel)",
                     "tablas de cuantización idénticas a libjpeg en las 100 calidades",
                     "tablas de Huffman idénticas a las DHT estándar que escribe libjpeg",
                     "Wallace 1992, figura 10 y §7.3: coeficientes, tabla, cuantización, reconstrucción y bits"),
        rejected=("color o varias componentes", "progresivo (SOF2)", "sin pérdidas, jerárquico, aritmético",
                  "12 bits", "tablas de cuantización de 16 bits", "altura definida por DNL"),
    ),
    MediaProfile(
        name="video.dct-dpcm-gray",
        media="vídeo",
        format="sin formato de flujo: frames en gris, intra + predicción del frame anterior, DCT 8×8 del residuo",
        entry_points=("media_compression.compress_video_dct",),
        parameters=(("frames", "≥ 1, todos del mismo tamaño, muestras [0, 255]"),
                    ("calidad", "entero 1..100 (misma tabla que la imagen)"),
                    ("motion_search", "0 (predicción DPCM)")),
        rate="estimada: entropía de orden 0 de los coeficientes cuantizados (no hay flujo de bits)",
        metrics=("PSNR global y por frame", "SSIM por frame"),
        conformance=("sin estándar de referencia: propiedades (ida y vuelta, monotonía con la calidad)",),
        rejected=("tamaños distintos entre frames", "color"),
    ),
    MediaProfile(
        name="video.dct-mc-gray",
        media="vídeo",
        format="sin formato de flujo: como dct-dpcm con compensación de movimiento por bloques 8×8",
        entry_points=("media_compression.compress_video_dct", "motion_compensation.estimate_motion",
                      "motion_compensation.compensate"),
        parameters=(("motion_search", "entero 1..64: búsqueda completa |dy|, |dx| ≤ R, vectores enteros, SAD"),
                    ("bloque", "8×8 en el códec (1..n en estimate_motion)"),
                    ("bordes", "réplica del borde del frame de referencia")),
        rate="estimada: entropía de coeficientes + entropía de las componentes de los vectores",
        metrics=("PSNR global y por frame", "SSIM por frame", "bytes de vectores"),
        conformance=("búsqueda exhaustiva independiente (numpy) con la misma regla de desempate",
                     "traslaciones sintéticas: vectores exactos"),
        rejected=("medio píxel o subpíxel", "frames B, varias referencias",
                  "flujos MPEG/H.26x/HEVC/AV1"),
    ),
    MediaProfile(
        name="audio.dct-topk",
        media="audio",
        format="sin formato de flujo: DCT-II ortonormal por tramas, conserva los K mayores coeficientes",
        entry_points=("media_compression.compress_audio_dct",),
        parameters=(("frame_len", "entero ≥ 2"), ("keep_fraction", "(0, 1]; K = max(1, round(keep·N))"),
                    ("muestras", "reales finitas, cualquier fs (no interviene)")),
        rate="recuento de coeficientes (1/keep_fraction), no bits: los coeficientes no se cuantizan",
        metrics=("SNR global", "SNR segmental (tramas, [−10, 35] dB)"),
        conformance=("DCT-II contra scipy.fft.dct(norm='ortho')", "Parseval: el error es la energía descartada"),
        rejected=("MP3/AAC/Opus u otros estándares perceptuales",),
    ),
    MediaProfile(
        name="speech.lpc",
        media="voz",
        format="sin formato de flujo: LPC por autocorrelación (Levinson-Durbin) y residuo completo",
        entry_points=("media_compression.lpc_encode", "media_compression.lpc_synthesis"),
        parameters=(("orden", "entero ≥ 1 con N > orden"), ("muestras", "reales finitas, cualquier fs")),
        rate="no aplica: coeficientes y residuo sin cuantizar (síntesis exacta)",
        metrics=("ganancia de predicción (varianza de la señal / varianza del residuo)",
                 "error de la síntesis desde el residuo"),
        conformance=("coeficientes contra scipy.linalg.solve_toeplitz (ecuaciones normales)",),
        rejected=("cuantización de coeficientes (LSF/LAR) y códecs normalizados (G.728, AMR, ...)",),
    ),
    MediaProfile(
        name="audio.wav-pcm",
        media="audio (contenedor)",
        format="RIFF/WAVE PCM entero",
        entry_points=("audio_wav_io.encode_wav", "audio_wav_io.load_wav_with_acquisition"),
        parameters=(("lectura", "PCM de 8, 16, 24 y 32 bits, cualquier número de canales"),
                    ("escritura", "PCM de 16 bits mono, fs entera 1..2^32−1, INFO con versión y registro")),
        rate="real: tamaño del fichero (16 bits por muestra)",
        metrics=("error de ida y vuelta ≤ ½ LSB", "ganancia y recorte informados"),
        conformance=("módulo wave de Python y recorrido de bloques RIFF (pruebas de SIG-GAP-05)",),
        rejected=("PCM en coma flotante (formato 3)", "compresión (ADPCM, μ-law)", "fs no entera"),
    ),
)


def profile(name: str) -> MediaProfile:
    for p in PROFILES:
        if p.name == name:
            return p
    raise KeyError(name)
