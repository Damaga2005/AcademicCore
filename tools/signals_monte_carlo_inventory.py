# SPDX-License-Identifier: MIT
"""Inventario de las funciones aleatorias (sembradas) del motor de SignalsLab y de su
contraste con la teoría (SIG-GAP-04 punto 4, 2026-12-20).

Uso (desde la raíz):  python tools/signals_monte_carlo_inventory.py [--write]

El inventario se descubre por AST: toda función o método público de
``src/academic_core/domain/signals`` con un parámetro ``seed`` o ``rng`` entra. Cada una
debe estar en ``CLASIFICACION`` como:

* ``teoría``: comparada con una fórmula cerrada independiente con IC en
  ``tests/test_signals_monte_carlo_theory.py`` (se citan las pruebas);
* ``teoría parcial``: los subcasos citados se comparan con teoría; los listados en
  ``sin_teoria`` no tienen fórmula cerrada aquí (quedan sin demostrar);
* ``no es estimación``: el azar no estima ninguna magnitud (construcción aleatoria o
  búsqueda de contraejemplos); motivo obligatorio.

``tests/test_signals_monte_carlo_inventory.py`` falla si aparece una función sembrada sin
clasificar, si una prueba citada no existe o si el documento no está al día.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
MOTOR = RAIZ / "src" / "academic_core" / "domain" / "signals"
SALIDA = RAIZ / "docs" / "labs" / "SIGNALS_MONTE_CARLO_INVENTORY.md"
PRUEBAS = "test_signals_monte_carlo_theory.py"

CLASIFICACION = {
    "monte_carlo_ber.simulate_monte_carlo_ber": ("teoría parcial", [
        "test_qpsk_ber_inside_the_theory_interval", "test_square_qam_ser_inside_the_exact_interval",
        "test_engine_wilson_interval_matches_the_closed_form"],
        "16-APSK, mapeo natural y deterioros distintos del AWGN (CFO, IQ, fase, DC, compresión)"),
    "channel_impairments.apply_channel_impairments": ("teoría parcial", [
        "test_qpsk_ber_inside_the_theory_interval", "test_square_qam_ser_inside_the_exact_interval"],
        "solo el ruido AWGN se contrasta (vía la BER); CFO, desequilibrio IQ, jitter, DC y compresión no tienen fórmula cerrada aquí"),
    "ofdm_modulation.simulate_ofdm_ber": ("teoría parcial", [
        "test_ofdm_awgn_qpsk_ber_inside_the_theory_interval",
        "test_ofdm_multipath_perfect_csi_ber_inside_the_theory_interval"],
        "CSI por pilotos (LS + interpolación), sin ecualizar, CFO y 16QAM"),
    "mimo_communications.simulate_diversity_ber": ("teoría", ["test_diversity_ber_inside_the_theory_interval"], ""),
    "mimo_communications.generate_rayleigh_channel": ("teoría", ["test_rayleigh_channel_has_unit_mean_power"], ""),
    "signal_detection.simulate_detection_mc": ("teoría", [
        "test_binary_detection_error_inside_the_theory_interval",
        "test_ternary_detection_inner_symbol_inside_the_theory_interval"], ""),
    "parameter_estimation.estimator_mc": ("teoría", ["test_estimator_mc_on_the_sample_mean"], ""),
    "parameter_estimation.amplitude_estimation_mc": ("teoría", ["test_amplitude_ml_is_unbiased_and_attains_the_crlb"], ""),
    "trs_digital.simulate_noisy_constellation": ("teoría parcial", ["test_noisy_constellation_noise_variance"],
        "solo QPSK sin jitter de fase; las demás constelaciones usan la misma fórmula de σ pero no se contrastan"),
    "stochastic_processes.generate_ar1_process": ("teoría", ["test_ar1_variance_and_lag1_correlation"], ""),
    "stochastic_processes.generate_ma_process": ("teoría", ["test_ma_and_arma_variance"], ""),
    "stochastic_processes.generate_arma_process": ("teoría", ["test_ma_and_arma_variance"], ""),
    "stochastic_processes.ergodicity_report": ("teoría", ["test_ergodicity_report_matches_the_ar1_theory"], ""),
    "stochastic_processes.stochastic_scene_ar1": ("teoría", ["test_stochastic_scene_autocorrelation_within_bartlett_bands"], ""),
    "audio_dither.AudioDitherQuantizer.quantize": ("teoría parcial", ["test_dither_error_variance"],
        "el modelado de ruido (NOISE_SHAPING) no se contrasta con su espectro teórico"),
    "dtmf_sequences.DTMFSequenceDialer.dial_sequence": ("teoría", ["test_dtmf_dial_noise_power_matches_the_snr"], ""),
    "audio_synthesis.AudioSynthesizer.generate_white_noise": ("teoría", ["test_white_noise_is_uniform_with_variance_a2_over_3"], ""),
    "audio_synthesis.AudioSynthesizer.generate_pink_noise": ("teoría", ["test_pink_noise_halves_its_power_density_per_octave"], ""),
    "lti.verify_discrete_system_properties": ("no es estimación", [],
        "verificador empírico: las entradas aleatorias buscan contraejemplos de linealidad/invariancia; un «sí» es evidencia, no una estimación"),
    "lti.verify_continuous_system_properties": ("no es estimación", [],
        "verificador empírico de propiedades en tiempo continuo (como el discreto)"),
    "ldpc_codes.construct_ldpc_code": ("no es estimación", [],
        "construcción aleatoria de la matriz de paridad; su estructura se prueba en test_signals_channel_coding*.py"),
    "turbo_codes.turbo_interleaver": ("no es estimación", [],
        "permutación aleatoria; que es una permutación se prueba en test_signals_edge_dimensions.py::test_codificacion__semillas"),
}


def descubrir() -> list:
    """Nombres ``modulo.func`` o ``modulo.Clase.metodo`` públicos con parámetro seed/rng."""
    out = []
    for f in sorted(MOTOR.glob("*.py")):
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        for n in arbol.body:
            fns = [(n.name, n)] if isinstance(n, ast.FunctionDef) else []
            if isinstance(n, ast.ClassDef):
                fns = [(f"{n.name}.{m.name}", m) for m in n.body if isinstance(m, ast.FunctionDef)]
            for nombre, fn in fns:
                if nombre.split(".")[-1].startswith("_"):
                    continue
                args = {a.arg for a in fn.args.args + fn.args.kwonlyargs}
                if args & {"seed", "rng"}:
                    out.append(f"{f.stem}.{nombre}")
    return out


def informe() -> str:
    desc = descubrir()
    sin = [d for d in desc if d not in CLASIFICACION]
    cuenta = {}
    for d in desc:
        e = CLASIFICACION.get(d, ("SIN CLASIFICAR",))[0]
        cuenta[e] = cuenta.get(e, 0) + 1
    lin = ["# SignalsLab: inventario de Monte Carlo frente a teoría", "",
           "Generado por `python tools/signals_monte_carlo_inventory.py --write` (SIG-GAP-04 punto 4). "
           "El inventario se descubre por AST (funciones públicas con parámetro `seed`/`rng` en "
           "`domain/signals`); `tests/test_signals_monte_carlo_inventory.py` falla si alguna queda sin "
           "clasificar o si este fichero no coincide con el generado.", "",
           f"Funciones sembradas: {len(desc)}. " + "; ".join(f"{k}: {v}" for k, v in sorted(cuenta.items()))
           + f". Sin clasificar: {len(sin)}.", "",
           "Oráculos (en `tests/" + PRUEBAS + "`, sin reutilizar el motor): Q(x) = ½·erfc(x/√2); SER exacta "
           "de M-QAM cuadrada; BER media Rayleigh/MRC de Proakis (13.4-15); varianzas de AR/MA/ARMA por la "
           "respuesta impulsional con `scipy.signal.lfilter`; ruido de dither Δ²/12 + var(d). Intervalos: "
           "Clopper-Pearson exacto (`scipy.stats.beta`) para proporciones, normal para medias y χ² para "
           "varianzas, todos al 99,9 %.", "",
           "Defectos encontrados al escribir estas comparaciones (corregidos el 2026-12-20): "
           "`generate_arma_process` normalizaba `a` por `a[0]` pero no `b` (proceso escalado por `a[0]` "
           "cuando `a[0] ≠ 1`); `simulate_diversity_ber` radiaba 2·Es con Alamouti (sin el 1/√2), con lo "
           "que Alamouti 2×1 igualaba a MRC2 en lugar de quedar 3 dB por debajo; "
           "`AudioDitherQuantizer.quantize` recortaba `bits` a [1, 16] en silencio.", "",
           "| Función | Estado | Pruebas | Sin teoría / motivo |", "|---|---|---|---|"]
    for d in desc:
        e, pr, nota = CLASIFICACION.get(d, ("SIN CLASIFICAR", [], ""))
        lin.append(f"| `{d}` | {e} | {'<br>'.join(f'`{p}`' for p in pr) or '—'} | {nota or '—'} |")
    lin += ["", "## Qué no está demostrado", "",
            "- Cada comparación usa semillas fijas: el IC dice que ese resultado es compatible con la teoría; "
            "no garantiza que lo sea para toda semilla (con unas 40 comparaciones al 99,9 % se espera un "
            "falso fallo cada ~25 cambios de semilla).",
            "- Los subcasos de «teoría parcial» listados arriba no se contrastan con teoría.",
            "- Las fórmulas de referencia suponen los convenios del motor (Es = 1, SNR = Es/N0 por antena o "
            "subportadora, ganancia media del canal 1); si el convenio cambia, el oráculo debe revisarse."]
    return "\n".join(lin) + "\n"


def main(argv) -> int:
    txt = informe()
    if "--write" in argv:
        SALIDA.write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
