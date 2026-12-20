# SPDX-License-Identifier: MIT
"""Matriz familia × dimensión de borde del motor de SignalsLab (SIG-GAP-04 punto 3,
2026-12-20).

Uso (desde la raíz):  python tools/signals_edge_matrix.py [--write]

Cada celda (familia, dimensión) es una prueba que existe o «no aplica» con motivo.
Las pruebas se buscan por nombre: ``test_<familia>__<dimensión>`` en
``tests/test_signals_edge_dimensions.py``, más las celdas de ``OTRAS_PRUEBAS``.
``tests/test_signals_edge_matrix.py`` falla si una celda queda sin clasificar, si una celda
tiene prueba y motivo a la vez, si una prueba citada no existe o si el documento generado
no está al día.

Límites: una celda con prueba demuestra el borde en las instancias de esa prueba, no en
todo el espacio de parámetros; «no aplica» es un juicio razonado, no una prueba.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "labs" / "SIGNALS_EDGE_MATRIX.md"
FICHERO = "test_signals_edge_dimensions.py"

DIMENSIONES = {
    "corta": "señal corta / vacía",
    "nyquist": "Nyquist (F = ½, f_m = 2B)",
    "aliasing": "aliasing",
    "ventana": "ventana degenerada",
    "polos": "polos en la frontera |p| = 1",
    "cuantizacion": "cuantización extrema",
    "mal_condicionado": "canal/sistema mal condicionado",
    "ber_baja": "BER / probabilidad baja",
    "semillas": "semillas",
}

FAMILIAS = {
    "biblioteca": ("Biblioteca de señales", "library.py, model.py, audio_synthesis.py"),
    "lti": ("LTI, convolución, TF", "lti.py, conv_view.py, transfer_function.py"),
    "espectro": ("Espectro, ventanas y DTMF", "spectrum.py, windows.py, dtmf.py, dtmf_sequences.py, continuous_window_spectrum.py, dtft_extrema.py"),
    "muestreo": ("Muestreo y cuantización", "sampling.py, quantize.py, conv.py, audio_dither.py"),
    "modulacion": ("Modulación y multiplexación", "modulation.py, trs_digital.py"),
    "fir": ("Filtros FIR", "fir_design.py, fir_window_template.py"),
    "iir": ("Filtros IIR", "iir_design.py, iir_prototypes.py"),
    "stft": ("STFT / Welch", "stft.py, welch.py"),
    "multirrate": ("Multirrate", "multirate.py"),
    "procesos": ("Procesos (TRS-1)", "stochastic_processes.py"),
    "deteccion": ("Detección (TRS-2)", "signal_detection.py"),
    "estimacion": ("Estimación (TRS-3)", "parameter_estimation.py"),
    "wiener": ("Wiener (TRS-4)", "wiener_filtering.py"),
    "adaptativo": ("Adaptativo (TRS-5)", "adaptive_filtering.py"),
    "transformadas": ("Transformadas y compresión", "discrete_transforms.py"),
    "sensores": ("Sensores", "sensor_array_processing.py"),
    "sincronizacion": ("Sincronización", "carrier_symbol_synchronization.py"),
    "codificacion": ("Codificación de canal", "channel_coding.py, ldpc_codes.py, turbo_codes.py"),
    "ofdm": ("OFDM", "ofdm_modulation.py"),
    "mimo": ("MIMO / diversidad", "mimo_communications.py"),
    "deterioros": ("Deterioros y BER Monte Carlo", "trs_advanced.py, monte_carlo_ber.py, channel_impairments.py"),
    "punto_fijo": ("DSP en punto fijo", "fixed_point_dsp.py"),
}

#: celdas cubiertas por pruebas de otros ficheros: (familia, dimensión) -> [fichero::prueba]
OTRAS_PRUEBAS = {
    ("mimo", "ber_baja"): ["test_signals_monte_carlo_theory.py::test_diversity_ber_inside_the_theory_interval"],
}

_DET = "la familia no usa generadores aleatorios (ninguna función pública de sus módulos recibe seed/rng; lo comprueba tests/test_signals_edge_matrix.py)"
_SIN_BER = "la familia no calcula probabilidades de error"
_SIN_VENTANA = "la familia no recibe ni construye ventanas de análisis"
_SIN_CUANT = "la familia trabaja en coma flotante; la cuantización extrema está en «muestreo» y «punto fijo»"

#: «no aplica» específicos (familia, dimensión) -> motivo; el resto usa los genéricos de abajo
NO_APLICA = {
    ("biblioteca", "polos"): "genera señales, no sistemas con polos",
    ("biblioteca", "mal_condicionado"): "sin sistemas que resolver",
    ("lti", "aliasing"): "opera sobre secuencias ya muestreadas; el aliasing de muestreo es de «muestreo»",
    ("espectro", "polos"): "la DFT/DTFT de secuencias finitas no tiene polos",
    ("espectro", "mal_condicionado"): "la DFT es unitaria salvo escala (número de condición 1)",
    ("muestreo", "polos"): "sin sistemas con polos",
    ("muestreo", "mal_condicionado"): "sin sistemas que resolver",
    ("modulacion", "polos"): "sin sistemas recursivos",
    ("modulacion", "mal_condicionado"): "sin sistemas que resolver",
    ("fir", "aliasing"): "el diseño es en tiempo discreto (F normalizada); no muestrea",
    ("fir", "polos"): "FIR: todos los polos en el origen",
    ("fir", "mal_condicionado"): "la longitud mínima se mide (no se invierte ningún sistema); los rizados se comprueban en test_signals_fir_window_template.py",
    ("iir", "corta"): "la entrada es una plantilla, no una señal",
    ("iir", "aliasing"): "la transformación bilineal no tiene aliasing por construcción; F = ½ se cubre en «nyquist»",
    ("iir", "ventana"): "el diseño IIR no usa ventanas",
    ("stft", "aliasing"): "la entrada ya es discreta; el aliasing de muestreo es de «muestreo»",
    ("stft", "polos"): "sin sistemas recursivos",
    ("stft", "mal_condicionado"): "la ISTFT con COLA no invierte matrices; la no-COLA se cubre en «ventana»",
    ("multirrate", "polos"): "filtros antialias FIR",
    ("multirrate", "mal_condicionado"): "sin sistemas que resolver",
    ("procesos", "aliasing"): "modelos en tiempo discreto; sin muestreo",
    ("deteccion", "nyquist"): "detección sobre vectores de muestras, sin eje de frecuencia",
    ("deteccion", "aliasing"): "sin muestreo",
    ("deteccion", "polos"): "sin sistemas recursivos",
    ("estimacion", "aliasing"): "el estimador de frecuencia trabaja en F ∈ [0, ½); la ambigüedad F/F+1 se cubre en «sincronización»",
    ("estimacion", "ventana"): "los estimadores ML/LS no usan ventana",
    ("wiener", "nyquist"): "diseño en el dominio del tiempo (ecuaciones normales)",
    ("wiener", "aliasing"): "sin muestreo",
    ("wiener", "polos"): "filtros FIR de Wiener",
    ("wiener", "semillas"): "los diseños son deterministas dada la serie de entrada",
    ("adaptativo", "nyquist"): "algoritmos en el dominio del tiempo",
    ("adaptativo", "aliasing"): "sin muestreo",
    ("adaptativo", "semillas"): "LMS/RLS son deterministas dada la serie de entrada",
    ("transformadas", "nyquist"): "DCT/DWT/KLT sin eje de frecuencia física",
    ("transformadas", "aliasing"): "sin muestreo (la DWT diezma con filtros QMF de reconstrucción perfecta)",
    ("transformadas", "polos"): "sin sistemas recursivos",
    ("transformadas", "mal_condicionado"): "DCT ortonormal; la KLT de rango deficiente (una observación) da autovalores nulos, documentado",
    ("sensores", "nyquist"): "el muestreo espacial se cubre en «aliasing» (d = λ)",
    ("sensores", "polos"): "sin sistemas recursivos (el Kalman es de modelo fijo estable)",
    ("sincronizacion", "polos"): "el PLL de segundo orden usa ganancias fijas del usuario; sin diseño de polos",
    ("sincronizacion", "mal_condicionado"): "estimadores escalares (fase de la autocorrelación)",
    ("codificacion", "nyquist"): "códigos binarios, sin eje de frecuencia",
    ("codificacion", "aliasing"): "sin muestreo",
    ("codificacion", "polos"): "codificadores sobre GF(2)",
    ("codificacion", "mal_condicionado"): "decodificación por trellis/síndrome, sin inversión numérica",
    ("ofdm", "nyquist"): "las subportadoras cubren el periodo de la DFT; sin muestreo continuo",
    ("ofdm", "aliasing"): "sin muestreo continuo; el CFO ambiguo se cubre en «sincronización»",
    ("ofdm", "polos"): "canales FIR multitrayecto",
    ("mimo", "nyquist"): "canales planos en frecuencia",
    ("mimo", "aliasing"): "sin muestreo",
    ("mimo", "polos"): "canales matriciales sin dinámica",
    ("deterioros", "nyquist"): "simulación en banda base símbolo a símbolo",
    ("deterioros", "aliasing"): "sin muestreo",
    ("deterioros", "polos"): "sin sistemas recursivos",
    ("deterioros", "mal_condicionado"): "detección de mínima distancia sin inversión",
    ("punto_fijo", "nyquist"): "aritmética, sin eje de frecuencia",
    ("punto_fijo", "aliasing"): "sin muestreo",
    ("punto_fijo", "mal_condicionado"): "la sensibilidad de los coeficientes se cubre en «polos» (desbordamiento del biquad)",
}

#: genéricos por dimensión (solo si la familia no tiene prueba ni motivo específico)
GENERICOS = {
    "ventana": _SIN_VENTANA,
    "cuantizacion": _SIN_CUANT,
    "ber_baja": _SIN_BER,
    "semillas": _DET,
}


def _pruebas_existentes() -> set:
    out = set()
    for f in (RAIZ / "tests").glob("test_signals_*.py"):
        out |= {f"{f.name}::{n.name}" for n in ast.parse(f.read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
    return out


def matriz() -> dict:
    """(familia, dimensión) -> ("prueba", [ids]) | ("no aplica", motivo) | ("SIN CLASIFICAR", "")."""
    existentes = _pruebas_existentes()
    out = {}
    for fam in FAMILIAS:
        for dim in DIMENSIONES:
            ids = []
            propia = f"{FICHERO}::test_{fam}__{dim}"
            if propia in existentes:
                ids.append(propia)
            ids += OTRAS_PRUEBAS.get((fam, dim), [])
            motivo = NO_APLICA.get((fam, dim))
            if ids and motivo:
                out[(fam, dim)] = ("CONFLICTO", motivo)
            elif ids:
                out[(fam, dim)] = ("prueba", ids)
            elif motivo:
                out[(fam, dim)] = ("no aplica", motivo)
            elif dim in GENERICOS:
                out[(fam, dim)] = ("no aplica", GENERICOS[dim])
            else:
                out[(fam, dim)] = ("SIN CLASIFICAR", "")
    return out


def informe() -> str:
    m = matriz()
    n_p = sum(1 for v in m.values() if v[0] == "prueba")
    n_na = sum(1 for v in m.values() if v[0] == "no aplica")
    n_x = len(m) - n_p - n_na
    lin = ["# SignalsLab: matriz familia × dimensión de borde", "",
           "Generado por `python tools/signals_edge_matrix.py --write` (SIG-GAP-04 punto 3). "
           "`tests/test_signals_edge_matrix.py` falla si una celda queda sin clasificar, si una prueba "
           "citada no existe o si este fichero no coincide con el generado.", "",
           f"Celdas: {len(m)} ({len(FAMILIAS)} familias × {len(DIMENSIONES)} dimensiones). Con prueba: {n_p}; "
           f"no aplica (con motivo): {n_na}; sin clasificar: {n_x}.", "",
           "Defectos encontrados al escribir estas pruebas (corregidos el 2026-12-20): las ventanas de Hann y "
           "Blackman de L = 2 son idénticamente nulas y se aceptaban (ENBW = 1 falso; ahora fallan con "
           "«degenerate window»); `simulate_monte_carlo_ber` sustituía `num_symbols <= 0` por 500 sin avisar "
           "(ahora falla); `AudioDitherQuantizer.quantize` recortaba `bits` a [1, 16] en silencio (ahora falla). "
           "Muestreo en f_m = 2·f exacto: `evaluate_sampling_nyquist` mantiene el convenio del curso "
           "(f_m ≥ 2·f_max, sin aliasing) y desde el 2026-12-20 lo marca como muestreo crítico "
           "(`critical_tones`, `critical_warning`: un seno en F = ½ se anula).", "",
           "Motivos genéricos comprobados en el código (2026-12-20): para las celdas «ventana», «ber_baja» y "
           "«cuantizacion» con motivo genérico, el verificador revisa por AST que los módulos de la familia no "
           "importan ni usan ventanas, funciones de BER/erfc ni cuantificadores. Esa revisión destapó cuatro "
           "celdas mal clasificadas (modulación sí calcula BER; multirrate, procesos y adaptativo sí usan "
           "ventanas), que ahora tienen prueba. Es una comprobación sintáctica: un cálculo equivalente con "
           "otros nombres no se vería; los demás motivos siguen siendo juicio razonado.", "",
           "| Familia | " + " | ".join(DIMENSIONES.values()) + " |",
           "|---|" + "---|" * len(DIMENSIONES)]
    for fam, (nombre, _) in FAMILIAS.items():
        celdas = []
        for dim in DIMENSIONES:
            est = m[(fam, dim)][0]
            celdas.append("✔" if est == "prueba" else "n/a" if est == "no aplica" else "**?**")
        lin.append(f"| {nombre} | " + " | ".join(celdas) + " |")
    lin += ["", "## Detalle por celda", "", "| Familia | Dimensión | Estado | Prueba o motivo |", "|---|---|---|---|"]
    for (fam, dim), (est, x) in m.items():
        det = "<br>".join(f"`{i}`" for i in x) if est == "prueba" else x
        lin.append(f"| {FAMILIAS[fam][0]} | {DIMENSIONES[dim]} | {est} | {det} |")
    lin += ["", "## Qué no está demostrado", "",
            "- Una celda «✔» demuestra el borde en las instancias de su prueba; no en todo el espacio de "
            "parámetros (reglas 1-2 de AGENTS.md).",
            "- «n/a» es un juicio razonado sobre el alcance de la familia, no una prueba de ausencia de defectos.",
            "- Las familias agrupan módulos según SIGNALS_COVERAGE_MATRIX.md; los módulos auxiliares no listados "
            "(p. ej. calculadoras, simbólicos) no tienen fila propia aquí."]
    return "\n".join(lin) + "\n"


def main(argv) -> int:
    txt = informe()
    if "--write" in argv:
        SALIDA.write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
