#!/usr/bin/env python3
"""Inventario del contrato de adquisición y procedencia de SignalsLab (SIG-GAP-05).

Para cada flujo de datos y cada campo del contrato (SIGNALS_LAB.md, «Capacidades
transversales adicionales — contrato académico») la tabla ``FLUJOS`` declara:

* ``("✔", [pruebas])``: el campo se conserva y lo comprueban esas pruebas;
* ``("n/a", motivo, [pruebas opcionales])``: no aplica, con el motivo;
* ``("✘", motivo)``: falta (hace fallar el verificador).

Los flujos de funciones sembradas se descubren por AST (las mismas 22 que el
inventario Monte Carlo); el verificador
(``tests/test_signals_data_contract.py``) falla si una función sembrada o un
campo queda sin clasificar, si hay una celda ✘, si una prueba citada no existe
o si el documento generado está desfasado.

Uso: ``python tools/signals_data_contract.py [--write]``.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import signals_monte_carlo_inventory as mc_inv  # noqa: E402

DOC = RAIZ / "docs" / "labs" / "SIGNALS_DATA_CONTRACT.md"
PRUEBAS = ("test_signals_experiment_record.py", "test_signals_data_provenance_io.py",
           "test_signals_measurement_uncertainty.py")

CAMPOS = ("fs", "duración", "N", "cuantización", "instrumento", "calibración", "semilla",
          "versión del motor", "parámetros", "datos crudos", "datos procesados",
          "incertidumbre ≠ discrepancia", "reproducción exacta", "exportación")

# pruebas, por fichero corto
R = "test_signals_experiment_record.py::"
IO = "test_signals_data_provenance_io.py::"
U = "test_signals_measurement_uncertainty.py::"

NO_ADQ = ("n/a", "la función no adquiere datos: si su salida es una señal muestreada, fs, N y duración "
                 "son parámetros registrados y el registro admite un AcquisitionInfo",
          [R + "test_record_carries_acquisition_and_uncertainty"])
NO_INC = ("n/a", "resultado de una simulación: su contraste con la teoría (IC) está en "
                 "SIGNALS_MONTE_CARLO_INVENTORY.md; un presupuesto se adjunta al registro",
          [R + "test_record_carries_acquisition_and_uncertainty"])
NO_EXP = ("n/a", "el resultado se exporta por los flujos WAV/CSV/SVG/PNG de esta tabla", [])
SIN_CRUDOS = ("n/a", "la función genera los datos: no hay datos crudos de entrada aparte de los parámetros", [])

# funciones sembradas cuyos parámetros incluyen una función del usuario
CALLABLE_USUARIO = {
    "lti.verify_continuous_system_properties": "el sistema a verificar es una función del usuario",
    "parameter_estimation.estimator_mc": "el estimador es una función del usuario",
}
# con datos de entrada (no solo parámetros): los datos crudos son una entrada registrada
CON_ENTRADA = {
    "audio_dither.AudioDitherQuantizer.quantize", "channel_impairments.apply_channel_impairments",
    "lti.verify_discrete_system_properties", "parameter_estimation.amplitude_estimation_mc",
    "signal_detection.simulate_detection_mc",
}


def _fila_sembrada(nombre: str) -> dict:
    reprod = ("✔", [R + "test_same_seed_bit_identical_different_seed_differs"])
    if nombre in CALLABLE_USUARIO:
        regist = ("n/a", CALLABLE_USUARIO[nombre] + ": una lambda no se reconstruye desde un fichero y el "
                  "registro la rechaza (fail-closed); la repetición con la misma semilla sí está probada",
                  [R + "test_user_callables_are_refused_by_the_recorder"])
        param, version, proc = regist, regist, ("✔", reprod[1])
    else:
        rec = [R + "test_record_json_replay_reproduces"]
        param, version, proc = ("✔", rec), ("✔", rec), ("✔", rec + reprod[1])
        reprod = ("✔", reprod[1] + rec)
    crudos = ("✔", [R + "test_record_json_replay_reproduces"]) if nombre in CON_ENTRADA and \
        nombre not in CALLABLE_USUARIO else SIN_CRUDOS
    return {
        "fs": NO_ADQ, "duración": NO_ADQ, "N": NO_ADQ, "cuantización": NO_ADQ, "instrumento": NO_ADQ,
        "calibración": NO_ADQ, "semilla": ("✔", [R + "test_same_seed_bit_identical_different_seed_differs",
                                                R + "test_default_seed_is_recorded_and_missing_seed_is_refused"]),
        "versión del motor": version, "parámetros": param, "datos crudos": crudos, "datos procesados": proc,
        "incertidumbre ≠ discrepancia": NO_INC, "reproducción exacta": reprod, "exportación": NO_EXP,
    }


WAV_W = [IO + "test_low_and_integral_rates_are_kept", IO + "test_rates_a_header_cannot_hold_are_rejected"]
EXPORT_ADQ = ("n/a", "la exportación copia los datos dibujados y la descripción del productor; fs, N y "
                     "cuantización viajan en el registro adjunto cuando el productor los declara", [])
EXPORT_INC = ("n/a", "una exportación no estima nada; los presupuestos viajan en el registro adjunto", [])
NO_SEM = ("n/a", "flujo determinista: no consume aleatoriedad", [])

FLUJOS_FIJOS = {
    "WAV · escritura (encode_wav, save_wav_file)": {
        "fs": ("✔", WAV_W),
        "duración": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "N": ("✔", [IO + "test_low_and_integral_rates_are_kept"]),
        "cuantización": ("✔", [IO + "test_unity_gain_round_trip_within_half_lsb",
                               IO + "test_normalisation_gain_and_clipping_are_reported"]),
        "instrumento": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "calibración": ("n/a", "RIFF/WAV no define un campo de calibración; el registro embebido admite "
                               "AcquisitionInfo.calibration", [R + "test_record_carries_acquisition_and_uncertainty"]),
        "semilla": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "versión del motor": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "parámetros": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "datos crudos": ("✔", [IO + "test_unity_gain_round_trip_within_half_lsb"]),
        "datos procesados": ("✔", [IO + "test_normalisation_gain_and_clipping_are_reported"]),
        "incertidumbre ≠ discrepancia": ("n/a", "E/S sin estimación; el error de cuantización (≤ ½ LSB) está acotado",
                                         [IO + "test_unity_gain_round_trip_within_half_lsb"]),
        "reproducción exacta": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "exportación": ("✔", [IO + "test_save_and_load_file_with_acquisition", IO + "test_odd_length_chunks_are_padded"]),
    },
    "WAV · lectura (load_wav_with_acquisition)": {
        "fs": ("✔", [IO + "test_low_and_integral_rates_are_kept"]),
        "duración": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "N": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "cuantización": ("✔", [IO + "test_reader_keeps_bits_channels_and_states_the_downmix"]),
        "instrumento": ("✔", [IO + "test_info_chunk_carries_engine_and_record",
                              IO + "test_foreign_comment_is_kept_but_not_taken_as_a_record"]),
        "calibración": ("n/a", "RIFF/WAV no define calibración; si el registro embebido la trae, se recupera",
                        [R + "test_record_carries_acquisition_and_uncertainty"]),
        "semilla": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "versión del motor": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "parámetros": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "datos crudos": ("✔", [IO + "test_reader_keeps_bits_channels_and_states_the_downmix"]),
        "datos procesados": ("✔", [IO + "test_reader_keeps_bits_channels_and_states_the_downmix"]),
        "incertidumbre ≠ discrepancia": ("n/a", "E/S sin estimación", []),
        "reproducción exacta": ("✔", [IO + "test_info_chunk_carries_engine_and_record"]),
        "exportación": ("n/a", "es la importación; la exportación es la fila anterior", []),
    },
    "Señal muestreada `Signal` → AcquisitionInfo": {
        "fs": ("✔", [R + "test_acquisition_for_signal_uses_fm_or_axis_seconds"]),
        "duración": ("✔", [R + "test_acquisition_for_signal_uses_fm_or_axis_seconds",
                           R + "test_inconsistent_acquisition_is_rejected"]),
        "N": ("✔", [R + "test_acquisition_for_signal_uses_fm_or_axis_seconds"]),
        "cuantización": ("✔", [R + "test_acquisition_derives_duration_and_step",
                               R + "test_inconsistent_acquisition_is_rejected"]),
        "instrumento": ("✔", [R + "test_acquisition_for_signal_uses_fm_or_axis_seconds"]),
        "calibración": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
        "semilla": ("n/a", "describe la adquisición, no la genera; la semilla está en el registro del productor", []),
        "versión del motor": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
        "parámetros": ("n/a", "la adquisición no tiene parámetros propios más allá de sus campos", []),
        "datos crudos": ("n/a", "AcquisitionInfo describe los datos; los datos van en el registro o el fichero", []),
        "datos procesados": ("n/a", "ídem", []),
        "incertidumbre ≠ discrepancia": ("n/a", "fila «Presupuestos de incertidumbre»", []),
        "reproducción exacta": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
        "exportación": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
    },
    "Presupuestos de incertidumbre (measurement_uncertainty)": {
        **{c: ("n/a", "el presupuesto se calcula sobre datos ya adquiridos", []) for c in
           ("fs", "duración", "cuantización", "instrumento", "calibración")},
        "N": ("✔", [U + "test_more_data_shrink_noise_not_bias"]),
        "semilla": NO_SEM,
        "versión del motor": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
        "parámetros": ("✔", [U + "test_sample_budget_matches_scipy_interval"]),
        "datos crudos": ("n/a", "entra la muestra; el presupuesto guarda sus estadísticos", []),
        "datos procesados": ("✔", [U + "test_count_budget_reuses_wilson_and_exact_test"]),
        "incertidumbre ≠ discrepancia": ("✔", [
            U + "test_more_data_shrink_noise_not_bias", U + "test_unbiased_model_is_not_flagged_at_the_nominal_rate",
            U + "test_interval_coverage", U + "test_residual_budget_separates_noise_from_model_error",
            U + "test_regularized_beta_matches_scipy", U + "test_regularized_gamma_matches_scipy",
            U + "test_student_t_matches_scipy", U + "test_chi2_sf_matches_scipy",
            U + "test_binomial_two_sided_matches_scipy", U + "test_invalid_inputs_are_rejected"]),
        "reproducción exacta": ("n/a", "cálculo determinista sin semilla", []),
        "exportación": ("✔", [R + "test_record_carries_acquisition_and_uncertainty"]),
    },
}

for _fmt, _pruebas in (("CSV", [IO + "test_csv_carries_engine_digest_and_detects_edits",
                                IO + "test_record_travels_in_csv_svg_and_png"]),
                       ("SVG", [IO + "test_record_travels_in_csv_svg_and_png",
                                IO + "test_svg_and_png_without_record_still_carry_the_engine"]),
                       ("PNG", [IO + "test_record_travels_in_csv_svg_and_png",
                                IO + "test_svg_and_png_without_record_still_carry_the_engine"])):
    FLUJOS_FIJOS[f"Exportación de gráficas · {_fmt}"] = {
        **{c: EXPORT_ADQ for c in ("fs", "duración", "N", "cuantización", "instrumento", "calibración")},
        "semilla": ("✔", [IO + "test_record_travels_in_csv_svg_and_png", IO + "test_panel_plots_carry_replayable_records"]),
        "versión del motor": ("✔", _pruebas),
        "parámetros": ("✔", [IO + "test_record_travels_in_csv_svg_and_png"]),
        "datos crudos": ("n/a", "se exportan los datos dibujados; los crudos se reconstruyen con el registro", []),
        "datos procesados": ("✔", [IO + "test_csv_carries_engine_digest_and_detects_edits"]
                             if _fmt == "CSV" else _pruebas),
        "incertidumbre ≠ discrepancia": EXPORT_INC,
        "reproducción exacta": ("✔", [IO + "test_panel_plots_carry_replayable_records",
                                      IO + "test_panel_runs_are_bit_identical"]),
        "exportación": ("✔", _pruebas),
    }

FLUJOS_FIJOS["Gráficas del panel (todas, ejecución completa)"] = {
    "fs": ("✔", [IO + "test_audio_plots_keep_low_rates_and_reject_non_positive",
                 IO + "test_sampling_tab_plays_the_rate_on_screen"]),
    **{c: ("n/a", "las fija cada productor en su descripción; fila de exportación", []) for c in
       ("duración", "N", "cuantización", "instrumento", "calibración")},
    "semilla": ("✔", [IO + "test_panel_plots_carry_replayable_records"]),
    "versión del motor": ("✔", [IO + "test_panel_runs_are_bit_identical"]),
    "parámetros": ("✔", [IO + "test_panel_plots_carry_replayable_records"]),
    "datos crudos": ("n/a", "las gráficas muestran datos procesados", []),
    "datos procesados": ("✔", [IO + "test_panel_runs_are_bit_identical"]),
    "incertidumbre ≠ discrepancia": ("n/a", "fila «Presupuestos de incertidumbre»", []),
    "reproducción exacta": ("✔", [IO + "test_panel_runs_are_bit_identical",
                                  IO + "test_panel_plots_carry_replayable_records"]),
    "exportación": ("✔", [IO + "test_panel_runs_are_bit_identical"]),
}


def flujos() -> dict:
    out = {f"Función sembrada · {n}": _fila_sembrada(n) for n in mc_inv.descubrir()}
    out.update(FLUJOS_FIJOS)
    return out


def pruebas_existentes() -> set:
    nombres = set()
    for p in PRUEBAS:
        arbol = ast.parse((RAIZ / "tests" / p).read_text(encoding="utf-8"))
        nombres |= {f"{p}::{n.name}" for n in arbol.body if isinstance(n, ast.FunctionDef)}
    return nombres


def problemas() -> list:
    out, existentes = [], pruebas_existentes()
    for flujo, celdas in flujos().items():
        for c in CAMPOS:
            if c not in celdas:
                out.append(f"{flujo}: campo «{c}» sin clasificar")
                continue
            celda = celdas[c]
            if celda[0] == "✘":
                out.append(f"{flujo}: «{c}» falta: {celda[1]}")
            elif celda[0] == "✔" and not celda[1]:
                out.append(f"{flujo}: «{c}» ✔ sin pruebas")
            elif celda[0] == "n/a" and not celda[1].strip():
                out.append(f"{flujo}: «{c}» n/a sin motivo")
            refs = celda[1] if celda[0] == "✔" else (celda[2] if len(celda) > 2 else [])
            out += [f"{flujo}: prueba inexistente {r}" for r in refs if r not in existentes]
        out += [f"{flujo}: campo desconocido «{c}»" for c in celdas if c not in CAMPOS]
    return out


def informe() -> str:
    fl = flujos()
    cuenta = {"✔": 0, "n/a": 0, "✘": 0}
    for celdas in fl.values():
        for c in CAMPOS:
            cuenta[celdas.get(c, ("✘",))[0]] += 1
    lineas = [
        "# SignalsLab — contrato de adquisición y procedencia (SIG-GAP-05)",
        "",
        "Generado por `tools/signals_data_contract.py --write`; lo verifica "
        "`tests/test_signals_data_contract.py` (falla si una función sembrada o un campo queda sin "
        "clasificar, si hay una celda ✘, si una prueba citada no existe o si este documento está desfasado).",
        "",
        f"Flujos: {len(fl)} ({len(mc_inv.descubrir())} funciones sembradas descubiertas por AST + "
        f"{len(FLUJOS_FIJOS)} flujos de E/S, exportación, adquisición e incertidumbre). "
        f"Celdas: {len(fl) * len(CAMPOS)} = ✔ {cuenta['✔']} · n/a {cuenta['n/a']} · ✘ {cuenta['✘']}.",
        "",
        "Pruebas: " + ", ".join(f"`tests/{p}`" for p in PRUEBAS) + ".",
        "",
        "## Matriz",
        "",
        "| Flujo | " + " | ".join(CAMPOS) + " |",
        "|---|" + "---|" * len(CAMPOS),
    ]
    for flujo, celdas in fl.items():
        lineas.append(f"| {flujo} | " + " | ".join(celdas.get(c, ("✘",))[0] for c in CAMPOS) + " |")
    lineas += ["", "## Evidencia y motivos por flujo", ""]
    for flujo, celdas in fl.items():
        lineas.append(f"### {flujo}")
        lineas.append("")
        for c in CAMPOS:
            celda = celdas.get(c, ("✘", "sin clasificar"))
            if celda[0] == "✔":
                lineas.append(f"- **{c}** ✔ " + ", ".join(f"`{r.split('::')[1]}`" for r in celda[1]))
            else:
                extra = celda[2] if len(celda) > 2 else []
                ref = (" (" + ", ".join(f"`{r.split('::')[1]}`" for r in extra) + ")") if extra else ""
                lineas.append(f"- **{c}** {celda[0]}: {celda[1]}{ref}")
        lineas.append("")
    lineas += [
        "## Límites (lo que esta matriz no demuestra)",
        "",
        "- La reproducción exacta compara digests SHA-256 en este intérprete y plataforma; que otra CPU o "
        "libm produzca los mismos bits no está probado (se notificaría como «no reproducido», nunca se ocultaría).",
        "- Las gráficas construidas con varias llamadas (barridos, curvas de aprendizaje, superficie de error) no "
        "llevan un registro único: llevan semilla y parámetros en su descripción y su reproducibilidad se prueba "
        "ejecutando el panel dos veces (`test_panel_runs_are_bit_identical`). Adjuntan registro reproducible "
        "`plot_stochastic`, `plot_stochastic_hist`, `plot_trs_constellation` y, desde el 2026-12-22, `plot_wiener`, "
        "`plot_ofdm`, `plot_ofdm_iq` y `plot_sync` (con el estímulo guardado en él: "
        "`test_tab_seeded_single_call_plots_carry_a_replayable_record`); el resto de gráficas no lo adjunta.",
        "- Los intervalos suponen muestras i.i.d.; ruido correlado (tamaño efectivo) y colas pesadas no están cubiertos.",
        "- No hay instrumentos físicos en SignalsLab: «instrumento» y «calibración» se conservan como metadatos "
        "declarados (AcquisitionInfo, INFO de WAV), sin verificar contra un equipo real.",
        "",
    ]
    return "\n".join(lineas)


def main(argv) -> int:
    probs = problemas()
    if "--write" in argv:
        DOC.write_text(informe(), encoding="utf-8")
    for p in probs:
        print("PROBLEMA:", p)
    print(f"flujos {len(flujos())}, problemas {len(probs)}")
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
