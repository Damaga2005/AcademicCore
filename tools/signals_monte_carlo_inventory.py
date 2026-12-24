# SPDX-License-Identifier: MIT
"""Inventario de las funciones aleatorias (sembradas) del motor de SignalsLab y de su
contraste con la teoría (SIG-GAP-04 punto 4, 2026-12-20).

Uso (desde la raíz):  python tools/signals_monte_carlo_inventory.py [--write]

El inventario se descubre por AST: toda función o método público de
``src/academic_core/domain/signals`` con un parámetro ``seed`` o ``rng`` entra. Cada una
debe estar en ``CLASIFICACION`` como:

* ``teoría``: comparada con una fórmula cerrada (o una integración numérica validada)
  independiente con IC en ``tests/test_signals_monte_carlo_theory.py`` o
  ``tests/test_signals_monte_carlo_impairments_theory.py`` (se citan las pruebas; la nota,
  si la hay, delimita el alcance cubierto);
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
PRUEBAS = ("test_signals_monte_carlo_theory.py", "test_signals_monte_carlo_impairments_theory.py", "test_samples_studies.py")

CLASIFICACION = {
    "monte_carlo_ber.simulate_monte_carlo_ber": ("teoría", [
        "test_qpsk_ber_inside_the_theory_interval", "test_square_qam_ser_inside_the_exact_interval",
        "test_engine_wilson_interval_matches_the_closed_form",
        "test_mapping_ber_and_ser_inside_the_exact_interval",
        "test_natural_mapping_costs_more_bits_than_gray_on_the_same_symbols",
        "test_static_impairments_on_16qam_inside_the_exact_interval",
        "test_cfo_rotation_on_16qam_inside_the_exact_interval",
        "test_gaussian_phase_jitter_on_16qam_inside_the_interval",
        "test_16apsk_ser_and_ber_inside_the_grid_oracle_interval",
        "test_static_impairments_on_256qam_inside_the_exact_interval",
        "test_phase_jitter_on_256qam_inside_the_interval",
        "test_static_impairments_on_16apsk_inside_the_grid_oracle_interval",
        "test_phase_jitter_on_16apsk_inside_the_grid_oracle_interval",
        "test_static_impairments_on_qpsk_and_64qam_inside_the_exact_interval",
        "test_cfo_rotation_on_256qam_inside_the_interval",
        "test_cfo_rotation_on_16apsk_inside_the_grid_oracle_interval",
        "test_qpsk_ber_is_calibrated_across_200_seeds"],
        "alcance: QPSK, 16/64/256-QAM, 16-APSK, mapeo Gray y natural; IQ, DC, Rapp y su combinación sobre QPSK, 16-QAM, 64-QAM, 256-QAM y 16-APSK; jitter sobre 16-QAM, 256-QAM y 16-APSK; CFO sobre 16-QAM, 256-QAM y 16-APSK; sin contrastar: jitter y CFO sobre QPSK/64-QAM, mapeo natural con deterioros"),
    "channel_impairments.apply_channel_impairments": ("teoría", [
        "test_qpsk_ber_inside_the_theory_interval", "test_square_qam_ser_inside_the_exact_interval",
        "test_static_impairments_on_16qam_inside_the_exact_interval",
        "test_cfo_rotation_on_16qam_inside_the_exact_interval",
        "test_gaussian_phase_jitter_on_16qam_inside_the_interval",
        "test_static_impairments_on_256qam_inside_the_exact_interval",
        "test_static_impairments_on_16apsk_inside_the_grid_oracle_interval"],
        "contrastada a través de la BER/SER de simulate_monte_carlo_ber (la distorsión se transcribe del modelo documentado)"),
    "ofdm_modulation.simulate_ofdm_ber": ("teoría", [
        "test_ofdm_awgn_qpsk_ber_inside_the_theory_interval",
        "test_ofdm_multipath_perfect_csi_ber_inside_the_theory_interval",
        "test_ofdm_16qam_awgn_mmse_inside_the_exact_interval",
        "test_ofdm_multipath_without_equalisation_inside_the_exact_interval",
        "test_ofdm_cfo_inside_the_estimator_range_matches_the_awgn_theory",
        "test_ofdm_pilot_ls_ber_inside_the_replicate_interval",
        "test_ofdm_pilot_ls_on_multipath_inside_the_replicate_interval",
        "test_pilot_ls_estimator_follows_the_model_used_by_the_oracle",
        "test_ofdm_chain_with_short_cp_matches_an_independent_linear_model",
        "test_ofdm_short_cp_ber_matches_an_independent_numpy_simulation",
        "test_ofdm_short_cp_ber_matches_the_exact_gil_pelaez_oracle",
        "test_ofdm_16qam_pilot_ls_inside_the_replicate_interval",
        "test_frame_cfo_estimator_variance_shrinks_with_the_number_of_blocks",
        "test_ofdm_default_cfo_estimation_is_the_noisy_receiver",
        "test_cp_cfo_estimator_variance_matches_its_first_order_theory",
        "test_ofdm_noisy_cfo_estimation_ber_matches_an_independent_numpy_simulation",
        "test_ofdm_qpsk_is_calibrated_across_100_seeds"],
        "alcance: QPSK y 16QAM; CSI perfecta, por pilotos (QPSK plano y selectivo, 16QAM plano) y sin ecualizar; CP corto (oráculo exacto por Gil-Pelaez sobre el modelo lineal + simulación numpy independiente); CFO con estimador de trama con ruido (por defecto; varianza del estimador frente a teoría de primer orden y 1/K, BER frente a simulación numpy independiente) y sin ruido ('noiseless', idealización); sin contrastar: 16QAM con multitrayecto o CP corto, pilotos 16QAM en canal selectivo, BER con CFO residual en forma cerrada"),
    "mimo_communications.simulate_diversity_ber": ("teoría", ["test_diversity_ber_inside_the_theory_interval"], ""),
    "mimo_communications.generate_rayleigh_channel": ("teoría", ["test_rayleigh_channel_has_unit_mean_power"], ""),
    "signal_detection.simulate_detection_mc": ("teoría", [
        "test_binary_detection_error_inside_the_theory_interval",
        "test_ternary_detection_inner_symbol_inside_the_theory_interval",
        "test_binary_detection_is_calibrated_across_200_seeds"], ""),
    "parameter_estimation.estimator_mc": ("teoría", ["test_estimator_mc_on_the_sample_mean"], ""),
    "parameter_estimation.amplitude_estimation_mc": ("teoría", ["test_amplitude_ml_is_unbiased_and_attains_the_crlb"], ""),
    "trs_digital.simulate_noisy_constellation": ("teoría", [
        "test_noisy_constellation_noise_variance",
        "test_noisy_constellation_noise_variance_for_other_constellations",
        "test_noisy_constellation_phase_jitter_variance_on_8psk"],
        "alcance: BPSK, BFSK, QPSK, 8-PSK, 16-QAM y 64-QAM (ruido); jitter solo sobre 8-PSK"),
    "stochastic_processes.generate_ar1_process": ("teoría", ["test_ar1_variance_and_lag1_correlation"], ""),
    "stochastic_processes.generate_ma_process": ("teoría", ["test_ma_and_arma_variance"], ""),
    "stochastic_processes.generate_arma_process": ("teoría", ["test_ma_and_arma_variance"], ""),
    "stochastic_processes.ergodicity_report": ("teoría", ["test_ergodicity_report_matches_the_ar1_theory"], ""),
    "stochastic_processes.stochastic_scene_ar1": ("teoría", ["test_stochastic_scene_autocorrelation_within_bartlett_bands"], ""),
    "audio_dither.AudioDitherQuantizer.quantize": ("teoría", [
        "test_dither_error_variance", "test_noise_shaping_error_is_first_difference_of_white_noise"], ""),
    "dtmf_sequences.DTMFSequenceDialer.dial_sequence": ("teoría", ["test_dtmf_dial_noise_power_matches_the_snr"], ""),
    "audio_synthesis.AudioSynthesizer.generate_white_noise": ("teoría", ["test_white_noise_is_uniform_with_variance_a2_over_3"], ""),
    "audio_synthesis.AudioSynthesizer.generate_pink_noise": ("teoría", ["test_pink_noise_halves_its_power_density_per_octave"], ""),
    "lti.verify_discrete_system_properties": ("no es estimación", [],
        "verificador empírico: las entradas aleatorias buscan contraejemplos de linealidad/invariancia; un «sí» es evidencia, no una estimación"),
    "lti.verify_continuous_system_properties": ("no es estimación", [],
        "verificador empírico de propiedades en tiempo continuo (como el discreto)"),
    "exercise_generator.generate_exercise": ("no es estimación", [],
        "sortea el enunciado de un ejercicio; sus soluciones se prueban en test_signals_exercises.py"),
    "eye_pattern.eye": ("no es estimación", [],
        "traza un ojo con símbolos y ruido sorteados; la abertura con y sin ruido se prueba en test_comms_studies.py::test_the_eye"),
    "pulse_compression.hits": ("teoría", ["test_the_hits_against_the_theory"],
        "alcance: sin ruido (acierta siempre) y con el pulso enterrado (azar); sin contrastar: ruido intermedio"),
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
           "Oráculos (en " + " y ".join(f"`tests/{p}`" for p in PRUEBAS) + ", sin reutilizar el motor): "
           "Q(x) = ½·erfc(x/√2); SER exacta de M-QAM cuadrada; BER/SER exactas de QAM cuadrada con media "
           "distorsionada (decisión por ejes) para mapeo natural, desequilibrio IQ, DC, Rapp, CFO y, con "
           "Gauss-Hermite, jitter de fase; integración en malla girada sobre regiones de Voronoi para 16-APSK "
           "(validada contra el oráculo exacto de 16-QAM); BER de QPSK con estimación LS por pilotos "
           "(Gauss-Hermite 2-D), también sobre canal selectivo y para 16QAM; CP corto con oráculo exacto "
           "(modelo lineal Y = A·X + B·X_ant y fórmula de inversión de Gil-Pelaez) y con simulación numpy "
           "independiente; CFO estimado con ruido contra una simulación numpy independiente (no es forma "
           "cerrada); "
           "varianza del estimador de CFO por CP a primer orden; BER media Rayleigh/MRC de Proakis (13.4-15); varianzas de AR/MA/ARMA por la "
           "respuesta impulsional con `scipy.signal.lfilter`; ruido de dither Δ²/12 + var(d) y, con modelado, "
           "e_q(1 − z⁻¹) (varianza Δ²/2, ρ(1) = −½, DEP 4 sen²(πF)·Δ²/4). Intervalos: Clopper-Pearson exacto "
           "(`scipy.stats.beta`) para proporciones binomiales, normal con la varianza exacta del oráculo "
           "para sumas de errores por símbolo, media entre réplicas cuando hay correlación (pilotos) y χ² "
           "para varianzas, todos al 99,9 %. Calibración con varias semillas (QPSK y detección binaria con "
           "200, OFDM con 100): recuento conjunto en el IC, dispersión χ² entre semillas y PIT aleatorizado uniforme (KS).", "",
           "Defectos encontrados al escribir estas comparaciones (corregidos el 2026-12-20): "
           "`generate_arma_process` normalizaba `a` por `a[0]` pero no `b` (proceso escalado por `a[0]` "
           "cuando `a[0] ≠ 1`); `simulate_diversity_ber` radiaba 2·Es con Alamouti (sin el 1/√2), con lo "
           "que Alamouti 2×1 igualaba a MRC2 en lugar de quedar 3 dB por debajo; "
           "`AudioDitherQuantizer.quantize` recortaba `bits` a [1, 16] en silencio; con `NOISE_SHAPING` "
           "realimentaba el error total (que ya incluye la realimentación previa): E(z)(1 + z⁻¹) = ruido "
           "blanco, un polo en Nyquist y un error que crecía como un paseo aleatorio (varianza ~10⁴·Δ²/12 "
           "tras 10⁵ muestras; ahora e_q(1 − z⁻¹), varianza Δ²/2); `simulate_ofdm_ber` aceptaba "
           "|cfo_norm| ≥ 1/(2·n_sub), fuera del rango del estimador por CP, y la BER se disparaba sin aviso "
           "(ahora falla).", "",
           "| Función | Estado | Pruebas | Sin teoría / motivo |", "|---|---|---|---|"]
    for d in desc:
        e, pr, nota = CLASIFICACION.get(d, ("SIN CLASIFICAR", [], ""))
        lin.append(f"| `{d}` | {e} | {'<br>'.join(f'`{p}`' for p in pr) or '—'} | {nota or '—'} |")
    lin += ["", "## Qué no está demostrado", "",
            "- Cada comparación usa semillas fijas: el IC dice que ese resultado es compatible con la teoría; "
            "no garantiza que lo sea para toda semilla (con unas 70 comparaciones al 99,9 % se espera un "
            "falso fallo cada ~10 cambios de semilla). Las pruebas de calibración con 100-200 semillas "
            "amplían la evidencia a esas semillas, no a todas.",
            "- Solo se contrastan los subcasos nombrados en «Pruebas» y en el alcance de cada fila; las "
            "combinaciones no citadas en el alcance de cada fila no tienen comparación con teoría.",
            "- El oráculo de la BER con CFO estimado con ruido es una simulación independiente, no una "
            "fórmula: un error común a ambas implementaciones (p. ej. del modelo físico) no se detectaría.",
            "- El oráculo de 16-APSK es una integración numérica (malla σ/25, ±7σ) con error relativo "
            "< 0,5 % comprobado sobre 16-QAM; su tolerancia se suma al IC.",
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
