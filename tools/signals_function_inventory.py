"""Inventario de funciones públicas del motor de SignalsLab, por tipo y en orden de estudio.

Uso: ``python tools/signals_function_inventory.py [--write]``.

La columna de evidencia es una **clasificación automática del código de los tests**, no una
demostración: dice qué clase de oráculo aparece en algún test que nombra la función.
"""

from __future__ import annotations

import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
ENGINE = ROOT / "src/academic_core/domain/signals"
OUT = ROOT / "docs/labs/SIGNALS_FUNCTION_INVENTORY.md"
#: resultado de la prueba de mutación (2026-12-22); se escribe aparte y aquí solo se muestra
MUTATION = ROOT / "docs/labs/signals_mutation_results.json"
MUTATION_LABELS = [("detectada", "todas las alteraciones probadas hacen fallar algún test"),
                   ("equivalente", "las que no se detectan no cambian el resultado (motivo anotado)"),
                   ("abierta", "alguna alteración que cambia el resultado no se detecta"),
                   ("salida", "sin operador que alterar: al cambiar el valor devuelto (o borrar el cuerpo) algún test falla"),
                   ("sin-punto", "no hay nada que alterar ni se ha perturbado la salida: esta prueba no dice nada"),
                   ("sin-medir", "función posterior a la medición")]

#: tipo -> módulos, en el orden en que se estudia la materia
TYPES = [
    ("Base y soporte", "model errors backend conv experiment_record symbolic_core signal_expressions library __init__"),
    ("Señales y sistemas en tiempo", "lti block_diagrams memoryless_systems periodicity phasors symbolic_piecewise "
     "symbolic_sequences symbolic_systems conv_view matched"),
    ("Fourier y espectro", "fourier_synth fourier_series_identities harmonic_selection line_spectrum spectrum "
     "spectral_model spectral_read continuous_window_spectrum inverse_dtft dtft_extrema fdm_dft_reading stft welch "
     "windows dsp/dft"),
    ("Muestreo y cuantificación", "sampling quantize dsp/sampling dsp/sequences"),
    ("Transformada Z y funciones de transferencia", "transfer_function minimum_phase unit_circle_sweep dsp/ztrans "
     "dsp/margins_d dsp/report dsp/__init__"),
    ("Filtros FIR", "template fir_design fir_parks_mcclellan fir_window_template dsp/filters"),
    ("Filtros IIR, precisión y coma fija", "analog_filter_prototype iir_design iir_prototypes biquad_sos direct_form_precision fixed_point_dsp"),
    ("Multitasa y transformadas", "multirate polyphase_multirate discrete_transforms"),
    ("Procesos, detección, estimación y adaptativo", "stochastic_processes empirical_distribution error_surface "
     "wiener_filtering adaptive_filtering signal_detection parameter_estimation measurement_uncertainty gaussian_q"),
    ("Modulación y comunicaciones digitales", "modulation trs_analog trs_digital advanced_constellations "
     "eye_diagram_persistence dtmf dtmf_sequences trs_advanced"),
    ("Codificación de canal", "block_codes convolutional_codes turbo_codes ldpc_codes polar_codes channel_coding"),
    ("Canal, multiportadora, sincronización y arrays", "channel_impairments monte_carlo_ber ofdm_modulation "
     "mimo_communications carrier_symbol_synchronization sensor_array_processing radar_doppler trs_noise_link"),
    ("RF y líneas", "transmission_lines s_parameters touchstone_io rf_lines"),
    ("Audio", "audio_synthesis audio_filtering audio_dither audio_wav_io audio_playback audio_lab sonification"),
    ("Imagen y vídeo", "jpeg_baseline media_compression media_profiles media_quality_metrics motion_compensation"),
    ("Calculadoras", "calculators"),
]
LEVELS = [("A", "solución oficial"), ("B", "implementación de referencia externa"),
          ("C", "valores o fórmulas escritos en el test"), ("D", "solo propiedades, tipos o errores"),
          ("E", "ningún test la nombra")]
EXTERNAL = {"scipy", "numpy", "np", "mpmath", "sympy", "sp", "PIL", "Image", "cv2", "statistics", "cmath"}


def public_functions():
    """(module, qualified name) for every public function and method of the engine."""
    for path in sorted(ENGINE.rglob("*.py")):
        module = path.relative_to(ENGINE).as_posix()[:-3]
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                yield module, node.name
            elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                for sub in node.body:
                    if isinstance(sub, ast.FunctionDef) and not sub.name.startswith("_"):
                        yield module, f"{node.name}.{sub.name}"


def _names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}


def _level(test, source_file, helpers):
    """Best evidence class of one test function."""
    body = [test] + [helpers[n] for n in _names(test) if n in helpers and helpers[n] is not test]
    names = set().union(*(_names(n) for n in body))
    if "official" in source_file or "exam" in source_file:
        return "A"
    if names & EXTERNAL:
        return "B"
    for root in body:
        for node in ast.walk(root):
            if isinstance(node, ast.Assert):
                sub = list(ast.walk(node.test))
                if any(isinstance(n, ast.Constant) and type(n.value) in (int, float, complex) and n.value not in (0, 1)
                       for n in sub) or {"math", "Fraction", "Decimal"} & _names(node.test):
                    return "C"
    return "D"


def test_functions():
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        text = path.read_text(encoding="utf-8")
        if "signals" not in text.lower():
            continue
        tree = ast.parse(text)
        helpers = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        shared = set()  # names used at module level: parametrize tables, case dictionaries, fixtures
        for n in tree.body:
            if not (isinstance(n, ast.FunctionDef) and n.name.startswith("test_")):
                shared |= _names(n)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                yield path.name, text, node, helpers, shared


def classify():
    functions = list(public_functions())
    best = {f: "E" for f in functions}
    proof = {}
    for name, text, node, helpers, shared in test_functions():
        used = _names(node) | shared
        for n in list(used):
            if n in helpers:
                used |= _names(helpers[n])
        level = _level(node, name, helpers)
        for module, qual in functions:
            owner, _, leaf = qual.rpartition(".")
            if leaf not in used:
                continue
            if module.split("/")[-1] not in text and (not owner or owner not in text) and leaf not in text.split("import", 1)[-1]:
                continue
            if level < best[(module, qual)]:
                best[(module, qual)], proof[(module, qual)] = level, f"{name}::{node.name}"
    return functions, best, proof


def render() -> str:
    functions, best, proof = classify()
    typed = {m: t for t, mods in TYPES for m in mods.split()}
    missing = sorted({m for m, _ in functions} - set(typed))
    if missing:
        raise SystemExit(f"módulos sin tipo: {missing}")
    total = len(functions)
    data = json.loads(MUTATION.read_text(encoding="utf-8")) if MUTATION.exists() else {"status": {}, "reasons": {}}
    mutation = {f: data["status"].get(f"{f[0]}:{f[1]}", "sin-medir") for f in functions}
    mcount = {k: sum(1 for f in functions if mutation[f] == k) for k, _ in MUTATION_LABELS}
    measured = mcount["detectada"] + mcount["equivalente"] + mcount["abierta"]
    count = {k: sum(1 for f in functions if best[f] == k) for k, _ in LEVELS}
    lines = ["# SignalsLab: inventario de funciones por tipo", "",
             "Generado por `tools/signals_function_inventory.py --write`; no editar a mano.", "",
             "La evidencia se deduce **automáticamente** del código de los tests (qué oráculo aparece en algún test "
             "que nombra la función). Clasificar no es demostrar: una función en A, B o C está contrastada en los "
             "casos de ese test, no en todo su dominio.", "", "| Clase | Evidencia | Funciones | % |", "|---|---|---:|---:|"]
    lines += [f"| {k} | {d} | {count[k]} | {100 * count[k] / total:.1f} |" for k, d in LEVELS]
    lines += [f"| | **Total** | {total} | 100 |", "", "## Prueba de mutación", "",
              "Se altera un operador o una constante dentro de la función (hasta dos alteraciones por función, "
              "elegidas al azar con semilla fija) y se comprueba que algún test falle. Es una **muestra**: que se "
              "detecten las dos no demuestra que la función sea correcta.", "",
              "| Resultado | Significado | Funciones |", "|---|---|---:|"]
    lines += [f"| {k} | {d} | {mcount[k]} |" for k, d in MUTATION_LABELS]
    if measured:
        lines += ["", f"Sobre las {measured} funciones con algún punto alterable: {mcount['detectada']} detectadas "
                  f"({100 * mcount['detectada'] / measured:.1f} %), {mcount['detectada'] + mcount['equivalente']} "
                  f"contando las equivalentes ({100 * (mcount['detectada'] + mcount['equivalente']) / measured:.1f} %)."]
    if data["reasons"]:
        lines += ["", "### Alteraciones no detectadas y motivo", "", "| Función | Estado | Motivo |", "|---|---|---|"]
        lines += [f"| `{k}` | {data['status'].get(k, 'sin-medir')} | {v} |" for k, v in sorted(data["reasons"].items())]
    lines += ["", "## Resumen por tipo", "",
              "| Nº | Tipo | A | B | C | D | E | Total |", "|---:|---|---:|---:|---:|---:|---:|---:|"]
    for i, (title, mods) in enumerate(TYPES, 1):
        own = [f for f in functions if f[0] in mods.split()]
        lines.append(f"| {i} | {title} | " + " | ".join(str(sum(best[f] == k for f in own)) for k, _ in LEVELS)
                     + f" | {len(own)} |")
    for i, (title, mods) in enumerate(TYPES, 1):
        lines += ["", f"## {i}. {title}", "", "| Módulo | Función | Clase | Mutación | Test que la respalda |", "|---|---|---|---|---|"]
        for module in mods.split():
            for f in sorted(f for f in functions if f[0] == module):
                lines.append(f"| `{f[0]}` | `{f[1]}` | {best[f]} | {mutation[f]} | {f'`{proof[f]}`' if f in proof else '—'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = render()
    if "--write" in sys.argv:
        OUT.write_text(text, encoding="utf-8", newline="")
    print(text.split("## Resumen por tipo")[0].split("|---|---|---:|---:|")[1].strip())
