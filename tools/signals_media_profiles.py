#!/usr/bin/env python3
"""Perfiles multimedia admitidos por SignalsLab y su evidencia (SIG-GAP-06, 2026-12-20).

Genera ``docs/labs/SIGNALS_MEDIA_PROFILES.md`` con:

1. los perfiles de ``media_profiles.PROFILES`` (formato, parámetros, tasa, métricas,
   conformidad, rechazos);
2. la matriz perfil × dimensión de evidencia, en la que cada celda es
   ``("✔", [pruebas])``, ``("n/a", motivo)`` o ``("✘", motivo)``;
3. el inventario de las funciones y clases públicas de los módulos multimedia, que se
   descubre por AST, con las pruebas que ejercitan cada una;
4. la validación de regla 11 con Wallace 1992 (figura 10 y §7.3). El motor calcula
   cada respuesta en el momento de generar el documento y la compara con la respuesta
   oficial que transcribe ``tests/test_signals_jpeg_baseline.py``;
5. los límites, es decir, lo que no está demostrado.

El verificador ``tests/test_signals_media_profiles_inventory.py`` falla en cualquiera
de estos casos:

* un perfil o un nombre público sin clasificar;
* una celda ✘;
* una prueba citada que no existe;
* un caso de Wallace que no coincide;
* el documento desfasado.

Uso: ``python tools/signals_media_profiles.py [--write]``.
"""
from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from academic_core.domain.signals import jpeg_baseline as jb  # noqa: E402
from academic_core.domain.signals.media_compression import jpeg_quantization_table  # noqa: E402
from academic_core.domain.signals.media_profiles import PROFILES  # noqa: E402

DOC = RAIZ / "docs" / "labs" / "SIGNALS_MEDIA_PROFILES.md"
MODULOS = ("jpeg_baseline", "motion_compensation", "media_quality_metrics", "media_profiles",
           "media_compression")
PRUEBAS = ("test_signals_jpeg_baseline.py", "test_signals_motion_compensation.py",
           "test_signals_media_quality_metrics.py", "test_signals_media_profiles.py",
           "test_signals_media_compression.py")
DIMENSIONES = ("ida y vuelta", "métricas objetivas", "oráculo independiente", "rechazos",
               "conformidad externa / caso oficial")

J = "test_signals_jpeg_baseline.py::"
M = "test_signals_motion_compensation.py::"
Q = "test_signals_media_quality_metrics.py::"
P = "test_signals_media_profiles.py::"
C = "test_signals_media_compression.py::"

MATRIZ = {
    "image.jpeg-baseline-gray8": {
        "ida y vuelta": ("✔", [J + "test_engine_round_trip_is_its_own_decoder", P + "test_image_profile_round_trip_and_metrics"]),
        "métricas objetivas": ("✔", [P + "test_image_profile_quality_trades_rate_for_ssim",
                                     J + "test_quality_improves_psnr_and_costs_bits"]),
        "oráculo independiente": ("✔", [J + "test_engine_files_decode_in_libjpeg", J + "test_libjpeg_files_decode_in_the_engine",
                                        J + "test_wallace_exact_coefficient_confirmed_with_scipy"]),
        "rechazos": ("✔", [J + "test_colour_and_progressive_files_are_rejected",
                           J + "test_16bit_tables_truncation_and_garbage_are_rejected",
                           J + "test_invalid_inputs_are_rejected", P + "test_image_profile_rejects_quality",
                           P + "test_image_profile_rejects_images", P + "test_image_profile_rejects_oversize"]),
        "conformidad externa / caso oficial": ("✔", [J + "test_wallace_fdct_matches_figure_10b",
                                                     J + "test_wallace_quantized_coefficients_and_the_source_erratum",
                                                     J + "test_wallace_reconstruction_and_stream_from_the_printed_coefficients",
                                                     J + "test_quantization_tables_equal_libjpeg_at_every_quality",
                                                     J + "test_annex_k_tables_equal_the_ones_libjpeg_writes"]),
    },
    "video.dct-dpcm-gray": {
        "ida y vuelta": ("✔", [P + "test_video_profile_first_frame_is_the_intra_image_codec",
                               M + "test_motion_search_zero_is_the_historic_dpcm_codec"]),
        "métricas objetivas": ("✔", [P + "test_video_profile_quality_monotonic_and_metrics"]),
        "oráculo independiente": ("✔", [P + "test_video_profile_quality_monotonic_and_metrics",
                                        C + "test_video_codec_dpcm_smooth_motion"]),
        "rechazos": ("✔", [P + "test_video_profile_rejects"]),
        "conformidad externa / caso oficial": ("n/a", "no es un formato normalizado: no existe flujo de referencia "
                                               "ni ejercicio oficial con respuesta para este códec didáctico"),
    },
    "video.dct-mc-gray": {
        "ida y vuelta": ("✔", [M + "test_global_translation_recovers_the_vector", M + "test_static_sequence_mc_equals_dpcm"]),
        "métricas objetivas": ("✔", [M + "test_motion_compensation_beats_dpcm_on_moving_content"]),
        "oráculo independiente": ("✔", [M + "test_matches_an_independent_brute_force_search"]),
        "rechazos": ("✔", [M + "test_estimate_motion_rejects_invalid_parameters",
                           M + "test_rejects_mismatched_or_ragged_frames", M + "test_codec_rejects_invalid_motion_search"]),
        "conformidad externa / caso oficial": ("n/a", "sin flujo normalizado (MPEG/H.26x fuera del perfil); la "
                                               "evidencia es la búsqueda exhaustiva independiente"),
    },
    "audio.dct-topk": {
        "ida y vuelta": ("✔", [P + "test_audio_dct_profile_against_scipy_and_parseval"]),
        "métricas objetivas": ("✔", [P + "test_audio_dct_profile_against_scipy_and_parseval",
                                     Q + "test_segmental_snr_matches_numpy", C + "test_audio_dct_compression_snr_increases_with_keep"]),
        "oráculo independiente": ("✔", [P + "test_audio_dct_profile_against_scipy_and_parseval"]),
        "rechazos": ("✔", [P + "test_audio_dct_profile_rejects"]),
        "conformidad externa / caso oficial": ("n/a", "no es un formato normalizado (no MP3/AAC/Opus)"),
    },
    "speech.lpc": {
        "ida y vuelta": ("✔", [P + "test_lpc_profile_against_solve_toeplitz"]),
        "métricas objetivas": ("✔", [P + "test_lpc_profile_against_solve_toeplitz"]),
        "oráculo independiente": ("✔", [P + "test_lpc_profile_against_solve_toeplitz",
                                        C + "test_lpc_recovers_ar_coefficients_and_stable"]),
        "rechazos": ("✔", [P + "test_lpc_profile_rejects"]),
        "conformidad externa / caso oficial": ("n/a", "sin cuantización ni formato normalizado (G.728, AMR… fuera)"),
    },
    "audio.wav-pcm": {
        "ida y vuelta": ("✔", [P + "test_wav_profile_keeps_channels_and_round_trips"]),
        "métricas objetivas": ("✔", [P + "test_wav_profile_keeps_channels_and_round_trips"]),
        "oráculo independiente": ("✔", [P + "test_wav_profile_reads_every_pcm_width"]),
        "rechazos": ("✔", [P + "test_wav_profile_rejects_float_and_malformed",
                           P + "test_wav_profile_rejects_non_integer_rates"]),
        "conformidad externa / caso oficial": ("✔", [P + "test_wav_profile_reads_every_pcm_width"]),
    },
}

#: nombre público (módulo.nombre) → pruebas que lo ejercitan
INVENTARIO = {
    "jpeg_baseline.huffman_codes": [J + "test_annex_k_tables_equal_the_ones_libjpeg_writes", J + "test_invalid_inputs_are_rejected"],
    "jpeg_baseline.round_half_away": [J + "test_round_half_away_regression"],
    "jpeg_baseline.magnitude_category": [J + "test_wallace_vlc_tables"],
    "jpeg_baseline.amplitude_bits": [J + "test_wallace_vlc_tables"],
    "jpeg_baseline.BlockCoding": [J + "test_wallace_fdct_matches_figure_10b"],
    "jpeg_baseline.quantize_block": [J + "test_wallace_quantized_coefficients_and_the_source_erratum"],
    "jpeg_baseline.reconstruct_block": [J + "test_wallace_reconstruction_and_stream_from_the_printed_coefficients"],
    "jpeg_baseline.entropy_code_block": [J + "test_wallace_reconstruction_and_stream_from_the_printed_coefficients",
                                         J + "test_zero_run_longer_than_sixteen_uses_zrl"],
    "jpeg_baseline.code_block": [J + "test_wallace_fdct_matches_figure_10b", J + "test_wallace_block_through_the_image_codec"],
    "jpeg_baseline.encode_jpeg_gray": [J + "test_engine_files_decode_in_libjpeg", J + "test_byte_stuffing_is_exercised"],
    "jpeg_baseline.JpegDecodeResult": [J + "test_libjpeg_files_decode_in_the_engine"],
    "jpeg_baseline.decode_jpeg_gray": [J + "test_libjpeg_files_decode_in_the_engine",
                                       J + "test_16bit_tables_truncation_and_garbage_are_rejected"],
    "motion_compensation.MotionField": [M + "test_matches_an_independent_brute_force_search"],
    "motion_compensation.estimate_motion": [M + "test_matches_an_independent_brute_force_search",
                                            M + "test_estimate_motion_rejects_invalid_parameters"],
    "motion_compensation.compensate": [M + "test_global_translation_recovers_the_vector",
                                       M + "test_rejects_mismatched_or_ragged_frames"],
    "media_quality_metrics.psnr_db_8bit": [Q + "test_psnr_and_rates"],
    "media_quality_metrics.ssim": [Q + "test_ssim_matches_scikit_image", Q + "test_ssim_rejects"],
    "media_quality_metrics.segmental_snr_db": [Q + "test_segmental_snr_matches_numpy",
                                               Q + "test_segmental_snr_clamps_and_partial_frame_rule"],
    "media_quality_metrics.bits_per_pixel": [Q + "test_psnr_and_rates"],
    "media_quality_metrics.bits_per_sample": [Q + "test_psnr_and_rates"],
    "media_profiles.MediaProfile": [P + "test_catalogue_is_well_formed"],
    "media_profiles.profile": [P + "test_catalogue_is_well_formed", P + "test_entry_points_exist"],
    "media_compression.jpeg_quantization_table": [J + "test_quantization_tables_equal_libjpeg_at_every_quality",
                                                  P + "test_image_profile_rejects_quality"],
    "media_compression.psnr_db": [P + "test_image_profile_round_trip_and_metrics", C + "test_image_codec_quality_monotonic"],
    "media_compression.ImageCompressionResult": [P + "test_image_profile_round_trip_and_metrics"],
    "media_compression.compress_image_grayscale": [P + "test_image_profile_round_trip_and_metrics",
                                                   J + "test_wallace_block_through_the_image_codec"],
    "media_compression.LpcResult": [P + "test_lpc_profile_against_solve_toeplitz"],
    "media_compression.lpc_encode": [P + "test_lpc_profile_against_solve_toeplitz", P + "test_lpc_profile_rejects"],
    "media_compression.lpc_synthesis": [P + "test_lpc_profile_against_solve_toeplitz"],
    "media_compression.AudioCompressionResult": [P + "test_audio_dct_profile_against_scipy_and_parseval"],
    "media_compression.compress_audio_dct": [P + "test_audio_dct_profile_against_scipy_and_parseval",
                                             P + "test_audio_dct_profile_rejects"],
    "media_compression.VideoCompressionResult": [P + "test_video_profile_quality_monotonic_and_metrics"],
    "media_compression.compress_video_dct": [P + "test_video_profile_quality_monotonic_and_metrics",
                                             M + "test_motion_compensation_beats_dpcm_on_moving_content"],
}

LIMITES = (
    "No se dispone de los flujos de conformidad de ITU-T T.83 / ISO/IEC 10918-2. La conformidad JPEG se "
    "contrasta con libjpeg (vía Pillow), que es una implementación independiente pero no la norma de ensayo.",
    "Imagen: solo baseline secuencial en gris de 8 bits. El color, el modo progresivo, el modo sin pérdidas, "
    "el jerárquico, la codificación aritmética, los 12 bits y DNL se rechazan con SignalsError y no se implementan.",
    "La IDCT es de coma flotante. Las muestras reconstruidas coinciden con libjpeg a ±1 nivel, no bit a bit, "
    "porque T.81 A.3.3 no fija una IDCT única.",
    "Vídeo: no hay formato de flujo de bits. `estimated_bytes` es una cota de entropía de orden 0 de los "
    "coeficientes y de las componentes de los vectores. No hay medio píxel, frames B, varias referencias ni "
    "flujos MPEG/H.26x/HEVC/AV1.",
    "Audio DCT y LPC: no cuantizan, así que la «tasa» es un recuento de coeficientes. No hay estándar de "
    "audio perceptual ni códec de voz normalizado.",
    "La errata de la figura 10(d) de Wallace (posición (4,1)) se deduce de la propia figura y se confirma "
    "con SciPy. No hay confirmación del autor.",
    "Las métricas (SSIM, SNR segmental) se contrastan con scikit-image y NumPy en los casos probados. "
    "No hay métricas perceptuales (PESQ, VMAF).",
    "Todos los resultados son locales. El CI remoto está bloqueado (facturación), igual que en los gaps anteriores.",
)


def _wallace():
    spec = importlib.util.spec_from_file_location("_wallace_cases", RAIZ / "tests" / "test_signals_jpeg_baseline.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _difs(a, b):
    return [(i + 1, j + 1) for i in range(8) for j in range(8) if a[i][j] != b[i][j]]


def casos_wallace() -> list:
    """Each case: (source, item, official answer, engine answer, status, ok)."""
    w = _wallace()
    blk = jb.code_block(w.W_A, w.W_C, w.W_PREVIOUS_DC)
    err = tuple(p + 1 for p in w.ERRATUM_POSITION)
    out = []
    dmax = max(abs(blk.dct[i][j] - w.W_B[i][j]) for i in range(8) for j in range(8))
    out.append(("Wallace 1992 Fig. 10(b)", "FDCT de (a) − 128", "tabla (b), 1 decimal",
                f"DC = {blk.dct[0][0]:.4f}; máx |Δ| = {dmax:.4f}", "coincide (±0,05: impresión a 1 decimal)",
                dmax <= 0.05 + 1e-9))
    t = jpeg_quantization_table(50)
    out.append(("Wallace 1992 Fig. 10(c)", "tabla de luminancia (calidad 50)", "tabla (c)",
                "idéntica" if t == w.W_C else f"difiere en {_difs(t, w.W_C)}", "coincide" if t == w.W_C else "NO coincide",
                t == w.W_C))
    d = _difs(blk.quantized, w.W_D)
    ok = d == [err]
    out.append(("Wallace 1992 Fig. 10(d)", "coeficientes cuantizados", f"tabla (d); en {err}: {w.W_D[3][0]}",
                f"difiere solo en {d}: {blk.quantized[3][0]} (−7,08/14 = −0,506)",
                "coincide salvo errata de la fuente en (4,1)" if ok else "NO coincide", ok))
    d = _difs(blk.dequantized, w.W_E)
    ok = d == [err]
    out.append(("Wallace 1992 Fig. 10(e)", "coeficientes desnormalizados", f"tabla (e); en {err}: {w.W_E[3][0]}",
                f"difiere solo en {d}: {blk.dequantized[3][0]}",
                "coincide salvo la misma errata (consecuencia de (d))" if ok else "NO coincide", ok))
    rec = jb.reconstruct_block(w.W_D, w.W_C)
    rmax = max(abs(rec[i][j] - w.W_F[i][j]) for i in range(8) for j in range(8))
    out.append(("Wallace 1992 Fig. 10(f)", "reconstrucción desde la (d) publicada", "tabla (f)",
                f"máx |Δ| = {rmax}", "coincide (±1, IDCT no única)" if rmax <= 1 else "NO coincide", rmax <= 1))
    sym, bits = jb.entropy_code_block(w.W_D, w.W_PREVIOUS_DC)
    out.append(("Wallace 1992 §7.3", "símbolos desde la (d) publicada", " ".join(w.W_SYMBOLS), " ".join(sym),
                "coincide" if sym == w.W_SYMBOLS else "NO coincide", sym == w.W_SYMBOLS))
    def _code(table, key):
        c, n = table[key]
        return format(c, f"0{n}b")

    vlc = {s: _code(jb.DC_LUMINANCE_CODES, s) for s in w.W_VLC_DC}
    vlc_ac = {k: _code(jb.AC_LUMINANCE_CODES, (k[0] << 4) | k[1]) for k in w.W_VLC_AC}
    vli = {v: jb.amplitude_bits(v, jb.magnitude_category(v)) for v in w.W_VLI}
    ok = vlc == w.W_VLC_DC and vlc_ac == w.W_VLC_AC and vli == w.W_VLI
    out.append(("Wallace 1992 §7.3", "VLC DC/AC y VLI (anexo K)",
                "; ".join([*w.W_VLC_DC.values()]) + " | " + ", ".join(w.W_VLC_AC.values()) + " | " + ", ".join(w.W_VLI.values()),
                "; ".join(vlc.values()) + " | " + ", ".join(vlc_ac.values()) + " | " + ", ".join(vli.values()),
                "coincide" if ok else "NO coincide", ok))
    out.append(("Wallace 1992 §7.3", "flujo de bits del bloque", w.W_BITS, bits,
                "coincide (31 bits)" if bits == w.W_BITS else "NO coincide", bits == w.W_BITS))
    return out


def descubrir() -> list:
    out = []
    for mod in MODULOS:
        arbol = ast.parse((RAIZ / "src" / "academic_core" / "domain" / "signals" / f"{mod}.py").read_text(encoding="utf-8"))
        out += [f"{mod}.{n.name}" for n in arbol.body
                if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith("_")]
    return out


def pruebas_existentes() -> set:
    nombres = set()
    for p in PRUEBAS:
        arbol = ast.parse((RAIZ / "tests" / p).read_text(encoding="utf-8"))
        nombres |= {p + "::" + n.name for n in arbol.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
    return nombres


def problemas() -> list:
    out, existentes = [], pruebas_existentes()
    nombres = {p.name for p in PROFILES}
    for n in nombres - set(MATRIZ):
        out.append(f"perfil sin clasificar: {n}")
    for n in set(MATRIZ) - nombres:
        out.append(f"perfil inexistente en la matriz: {n}")
    for n, celdas in MATRIZ.items():
        for dim in DIMENSIONES:
            c = celdas.get(dim)
            if c is None:
                out.append(f"{n} · {dim}: sin clasificar")
            elif c[0] == "✘":
                out.append(f"{n} · {dim}: ✘ {c[1]}")
            elif c[0] == "✔":
                if not c[1]:
                    out.append(f"{n} · {dim}: ✔ sin pruebas")
                out += [f"{n} · {dim}: prueba inexistente {t}" for t in c[1] if t not in existentes]
            elif c[0] == "n/a":
                if not str(c[1]).strip():
                    out.append(f"{n} · {dim}: n/a sin motivo")
            else:
                out.append(f"{n} · {dim}: estado desconocido {c[0]}")
    pub = descubrir()
    for n in pub:
        if n not in INVENTARIO:
            out.append(f"nombre público sin clasificar: {n}")
        elif not INVENTARIO[n]:
            out.append(f"nombre público sin pruebas: {n}")
        else:
            out += [f"{n}: prueba inexistente {t}" for t in INVENTARIO[n] if t not in existentes]
    out += [f"inventario con nombre inexistente: {n}" for n in INVENTARIO if n not in pub]
    out += [f"Wallace no coincide: {c[0]} · {c[1]}" for c in casos_wallace() if not c[5]]
    return out


def _celda(c) -> str:
    if c[0] == "✔":
        return "✔ " + "<br>".join(f"`{t.split('::')[1]}`" for t in c[1])
    return f"{c[0]} — {c[1]}"


def informe() -> str:
    cuenta = {"✔": 0, "n/a": 0, "✘": 0}
    for celdas in MATRIZ.values():
        for dim in DIMENSIONES:
            cuenta[celdas[dim][0]] += 1
    casos = casos_wallace()
    errata = sum(1 for c in casos if "errata" in c[4])
    tol = sum(1 for c in casos if "±" in c[4] and "errata" not in c[4])
    L = ["# SignalsLab — perfiles multimedia admitidos y evidencia (SIG-GAP-06)", "",
         "Documento generado por `tools/signals_media_profiles.py --write`; lo verifica "
         "`tests/test_signals_media_profiles_inventory.py`. No editar a mano.", "",
         "Fuera de estos perfiles el motor **rechaza** la entrada con `SignalsError`. Ningún perfil implica "
         "compatibilidad completa con estándares de producción: ver «Límites».", "",
         "## 1. Perfiles", ""]
    for p in PROFILES:
        L += [f"### `{p.name}` ({p.media})", "", f"- **Formato:** {p.format}",
              f"- **Entradas del motor:** {', '.join('`' + e + '`' for e in p.entry_points)}",
              "- **Parámetros admitidos:**"]
        L += [f"  - {k}: {v}" for k, v in p.parameters]
        L += [f"- **Tasa:** {p.rate}", f"- **Métricas:** {'; '.join(p.metrics)}",
              f"- **Conformidad:** {'; '.join(p.conformance)}", f"- **Rechazado:** {'; '.join(p.rejected)}", ""]
    L += ["## 2. Matriz perfil × evidencia", "",
          f"Celdas: {sum(cuenta.values())} (✔ {cuenta['✔']} / n/a {cuenta['n/a']} / ✘ {cuenta['✘']}).", "",
          "| Perfil | " + " | ".join(DIMENSIONES) + " |", "|" + "---|" * (len(DIMENSIONES) + 1)]
    for p in PROFILES:
        L.append(f"| `{p.name}` | " + " | ".join(_celda(MATRIZ[p.name][d]) for d in DIMENSIONES) + " |")
    pub = descubrir()
    L += ["", "## 3. Inventario de nombres públicos (descubierto por AST)", "",
          f"{len(pub)} nombres en {len(MODULOS)} módulos; todos con pruebas.", "",
          "| Nombre | Pruebas |", "|---|---|"]
    L += [f"| `{n}` | " + "<br>".join(f"`{t}`" for t in INVENTARIO[n]) + " |" for n in pub]
    L += ["", "## 4. Regla 11 — Wallace 1992, figura 10 y §7.3", "",
          "Fuente: G. K. Wallace, «The JPEG Still Picture Compression Standard», IEEE Trans. Consumer "
          "Electronics 38(1), 1992, figura 10 y §7.3 (copia: https://www.ijg.org/files/Wallace.JPEG.pdf, pp. 12-13). "
          "La prueba transcribe el bloque (a), la tabla (c), el DC previo (12) y las respuestas oficiales. "
          "El motor calcula su respuesta al generar este documento.", "",
          f"En alcance: {len(casos)}. Coinciden: {sum(c[5] for c in casos)}, de ellos {tol} con tolerancia "
          f"documentada y {errata} con una errata de la fuente. No coinciden: {sum(not c[5] for c in casos)}. "
          "No soportados: 0. Excluidos: 0.", "",
          "| Fuente | Qué se pide | Respuesta oficial | Respuesta del motor | Estado |", "|---|---|---|---|---|"]
    esc = lambda x: str(x).replace("|", "\\|")  # noqa: E731
    L += [f"| {c[0]} | {c[1]} | {esc(c[2])} | {esc(c[3])} | {'✔' if c[5] else '✘'} {c[4]} |" for c in casos]
    L += ["", "**Errata (motor correcto).** La figura 10(d) imprime 0 en (4,1). Sin embargo, la propia figura da "
          "el coeficiente −7,1 en (b) y Q = 14 en (c), y −7,08/14 = −0,506 se redondea a −1 por la ecuación (3) "
          "del artículo. SciPy confirma el valor exacto, −7,0816. (f) y el flujo de bits se derivan de la (d) "
          "impresa, así que se comprueban a partir de ella.", "",
          "## 5. Límites (lo que no está demostrado)", ""]
    L += [f"- {x}" for x in LIMITES]
    return "\n".join(L) + "\n"


def main(argv) -> int:
    probs = problemas()
    if "--write" in argv:
        DOC.write_text(informe(), encoding="utf-8")
    elif DOC.exists() and DOC.read_text(encoding="utf-8") != informe():
        probs.append("documento desfasado: ejecutar con --write")
    for p in probs:
        print("PROBLEMA:", p)
    print(f"perfiles={len(PROFILES)} nombres={len(descubrir())} wallace={len(casos_wallace())} problemas={len(probs)}")
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
