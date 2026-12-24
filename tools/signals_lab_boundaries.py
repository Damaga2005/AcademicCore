#!/usr/bin/env python3
"""Fronteras de SignalsLab con otros Labs (SIG-GAP-07, 2026-12-20).

Genera ``docs/labs/SIGNALS_LAB_BOUNDARIES.md`` con:

1. El inventario de los nombres públicos de los módulos frontera, descubierto
   por AST. Cada nombre se clasifica como:
   * DELEGA: su cuerpo, o el de un auxiliar o nombre Signals que usa, referencia
     un motor canónico de ``academic_core.domain.circuits``. Lo comprueba un
     análisis AST transitivo, no la tabla.
   * PROPIO: lógica de SignalsLab, con su motivo.
   * DATOS: un contenedor de resultados.

   Junto a cada nombre se listan las pruebas que lo referencian, también
   descubiertas por AST.
2. La búsqueda de huellas de reimplementación en todo el dominio Signals:
   ``erfc``, la constante 32.44 de la FSPL, el literal de Boltzmann y los
   centinelas 1e9 y 999. Se buscan sólo en código, sin cadenas ni comentarios.
3. La matriz de importaciones TRS 230918 ↔ bloque de comunicaciones.
4. Las convenciones de punto fijo compartidas con DigitalLab, y la
   comprobación de que el dominio no contiene un segundo motor Q.
5. Las duplicidades de otros Labs, que quedan fuera de alcance, y los hallazgos.
6. Los límites.

El verificador ``tests/test_signals_lab_boundaries_inventory.py`` falla si:

* un nombre queda sin clasificar o sin pruebas;
* un DELEGA no alcanza el motor canónico por AST;
* el ejemplo dinámico de un DELEGA falla o no ejecuta las funciones canónicas declaradas
  (``DELEGACION_DINAMICA``, trazado con ``sys.setprofile``);
* el cuerpo de un DELEGA o un auxiliar privado que alcanza llama a math/cmath/numpy sin motivo en
  ``ARITMETICA_LOCAL``;
* su número de operadores aritméticos difiere del revisado (``OPERADORES_REVISADOS``, detector de
  cambios);
* un PROPIO o DATOS no tiene motivo;
* aparece una huella o una importación cruzada no permitida;
* una ruta citada no existe;
* el documento está desfasado.

Uso: ``python tools/signals_lab_boundaries.py [--write]``.
"""
from __future__ import annotations

import ast
import functools
import importlib
import io
import random
import re
import sys
import tokenize
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from academic_core.domain.signals.fixed_point_dsp import FIXED_POINT_CONVENTIONS  # noqa: E402

DOC = RAIZ / "docs" / "labs" / "SIGNALS_LAB_BOUNDARIES.md"
SIG = RAIZ / "src" / "academic_core" / "domain" / "signals"
DOMINIO = RAIZ / "src" / "academic_core" / "domain"
PRUEBAS_DIR = RAIZ / "tests"
#: Prefijos de motor canónico: Circuits (rf, comms, satcom) y, para punto fijo,
#: el motor de Signals compartido con DigitalLab.
CANON = ("academic_core.domain.circuits", "academic_core.domain.signals.fixed_point_dsp")
_LOCAL = "<import canónico local>"

#: Módulos enteros en la frontera, y nombres sueltos de módulos mixtos.
MODULOS = ("transmission_lines", "s_parameters", "touchstone_io", "trs_noise_link", "gaussian_q",
           "advanced_constellations", "fixed_point_dsp")
SUELTOS = {
    "ofdm_modulation": ("constellation_points",),
    "biquad_sos": ("FixedPointQuantizer",),
    "eye_diagram_persistence": ("generate_eye_persistence",),
    "trs_digital": ("q_func", "raised_cosine_pulse", "root_raised_cosine_pulse", "compute_ber",
                    "shannon_spectral_efficiency"),
}

INVENTARIO: dict = {
    # --- líneas de transmisión (CircuitsLab rf)
    "transmission_lines.calculate_wavelength": ("DELEGA", "`rf.primitives.wavelength`"),
    "transmission_lines.phase_velocity_from_velocity_factor": ("PROPIO", "vp = VF·c0, conversión de entrada de la UI (SIG-GAP-03); sin cálculo RF"),
    "transmission_lines.reflection_polar_deg": ("PROPIO", "presentación polar (|Γ|, grados) de un Γ ya calculado"),
    "transmission_lines.normalized_impedance": ("DELEGA", "`rf.smith.normalize`"),
    "transmission_lines.impedance_from_normalized": ("DELEGA", "`rf.smith.denormalize`"),
    "transmission_lines.fractional_bandwidth_pct": ("PROPIO", "100·B/f0, aritmética de presentación"),
    "transmission_lines.calculate_propagation_constant": ("DELEGA", "`rf.primitives.phase_constant`; α (dB/m → Np/m) y β correctamente redondeados por `certified.rf_lines.propagation_constant`"),
    "transmission_lines.load_reflection_coefficient": ("DELEGA", "`rf.lines.reflection_coefficient`"),
    "transmission_lines.reflection_at_distance": ("DELEGA", "`rf.smith.rotate_along_line`"),
    "transmission_lines.input_impedance_line": ("DELEGA", "`rf.lines.input_impedance` (LineZGamma, cargas etiquetadas)"),
    "transmission_lines.calculate_vswr": ("DELEGA", "`rf.margins.vswr`"+" (valor devuelto: redondeo correcto certificado de `certified.rf_lines.vswr`)"),
    "transmission_lines.calculate_vswr_from_load": ("DELEGA", "`rf.margins.vswr_from_load`"+" (valor devuelto: redondeo correcto certificado de `certified.rf_lines.vswr_from_load`)"),
    "transmission_lines.calculate_return_loss_db_from_load": ("DELEGA", "`rf.lines.reflection_coefficient` y `rf.margins.return_loss_db`"+" (valor devuelto: redondeo correcto certificado de `certified.rf_lines.return_loss_db_from_load`)"),
    "transmission_lines.ReflectionSummary": ("DATOS", "resultado de `load_reflection_summary`"),
    "transmission_lines.load_reflection_summary": ("DELEGA", "`rf.smith.z_to_gamma` y `rf.margins.vswr_from_load` (clasificación exacta por Re z; Teorema V)"),
    "transmission_lines.calculate_return_loss_db": ("DELEGA", "`rf.margins.return_loss_db`"+" (valor devuelto: redondeo correcto certificado de `certified.rf_lines.return_loss_db`)"),
    "transmission_lines.calculate_insertion_loss_db": ("DELEGA", "`rf.margins.insertion_loss_db`"),
    "transmission_lines.calculate_mismatch_loss_db": ("DELEGA", "`rf.margins.mismatch_loss_db`"+" (valor devuelto: redondeo correcto certificado de `certified.rf_lines.mismatch_loss_db`)"),
    "transmission_lines.StubSolution": ("DATOS", "una solución de stub simple"),
    "transmission_lines.SingleStubReport": ("DATOS", "resultado de `solve_single_stub_matching`"),
    "transmission_lines.solve_single_stub_matching": ("DELEGA", "`rf.matching.single_stub_shunt_match` / `single_stub_series_match`; orden histórico del adaptador"),
    "transmission_lines.DoubleStubReport": ("DATOS", "resultado de `solve_double_stub_matching`"),
    "transmission_lines.solve_double_stub_matching": ("DELEGA", "`circuits.rf_lineas.calc_doble_stub` (Decimal, ambas ramas, verificación por cascada); el adaptador reduce d mod λ/2 y ordena"),
    # --- parámetros S (CircuitsLab rf)
    "s_parameters.SMatrix": ("DELEGA", "`rf.sparams.SParameters`, `rf.margins.rollett_stability`, márgenes canónicos; referencia mixta → `rf.sparams.s_generalized_to_abcd` (Kurokawa)"),
    "s_parameters.s_to_abcd": ("DELEGA", "`rf.sparams.s_to_abcd`"),
    "s_parameters.abcd_to_s": ("DELEGA", "`rf.sparams.abcd_to_s`"),
    "s_parameters.s_to_z": ("DELEGA", "`rf.networks.abcd_to_z` vía ABCD canónico"),
    "s_parameters.z_to_s": ("DELEGA", "`rf.networks.z_to_abcd` vía ABCD canónico"),
    "s_parameters.s_to_y": ("DELEGA", "`rf.networks.abcd_to_y` vía ABCD canónico"),
    "s_parameters.y_to_s": ("DELEGA", "`rf.networks.y_to_abcd` vía ABCD canónico"),
    "s_parameters.cascade_abcd": ("DELEGA", "`rf.networks.cascade_abcd`"),
    "s_parameters.cascade_s_matrices": ("DELEGA", "`rf.networks.cascade_abcd` sobre ABCD canónicos"),
    "s_parameters.s_matrix_transmission_line": ("DELEGA", "`rf.networks.line_abcd` (cosh/sinh Decimal) + `abcd_to_s` canónico"),
    "s_parameters.s_matrix_series_z": ("DELEGA", "`abcd_to_s` canónico de [[1, Z], [0, 1]]"),
    "s_parameters.s_matrix_shunt_y": ("DELEGA", "`abcd_to_s` canónico de [[1, 0], [Y, 1]]"),
    "s_parameters.s_matrix_attenuator": ("PROPIO", "definición del atenuador ideal adaptado (S11 = 0, S21 = 10^(−A/20)); sin cálculo de red"),
    "s_parameters.design_t_attenuator": ("DELEGA", "`rf.attenuators.resistive_pad(\"T\")` (nuevo motor canónico Decimal)"),
    "s_parameters.design_pi_attenuator": ("DELEGA", "`rf.attenuators.resistive_pad(\"pi\")` (nuevo motor canónico Decimal)"),
    "s_parameters.s_matrix_stub": ("DELEGA", "`rf.lines.input_impedance` con carga corta/abierta etiquetada"),
    # --- Touchstone (CircuitsLab)
    "touchstone_io.SParameterSweep": ("DATOS", "barrido de SMatrix con métricas de presentación"),
    "touchstone_io.simulate_stub_matched_network": ("DELEGA", "dos puertas real: stub `rf.lines`, `rf.networks.line_abcd`/`cascade_abcd` y `rf.sparams.abcd_to_s_generalized` (Z0 | Z_L)"),
    "touchstone_io.parse_touchstone_s2p": ("DELEGA", "`circuits.touchstone.lee_touchstone` / `a_parametros_s`; MA/DB e inmitancias, redondeo correcto certificado de `certified.touchstone_values.s_from_pairs`"),
    "touchstone_io.export_touchstone_s2p": ("DELEGA", "`circuits.touchstone.escribe_touchstone` (números MA/DB de `certified.touchstone_values.pair_decimals`); renormaliza a R_ref (referencia mixta o z0 ≠ R_ref) por el motor generalizado"),
    # --- ruido y enlace (AerospaceLab satcom)
    "trs_noise_link.StageNoise": ("DATOS", "etapa (G, NF, T física); la conversión NF → F → Te a t0 es la entrada del adaptador"),
    "trs_noise_link.FriisCascadeReport": ("DATOS", "resultado de `compute_friis_cascade`"),
    "trs_noise_link.compute_friis_cascade": ("DELEGA", "`satcom.noise.friis_excess_terms` (forma sin cancelación, Teorema F de SIGNALS_FLOAT_DECIMAL_BOUND.md; misma fórmula que `friis_noise_factor` de `rf_sistemas.calc_ruido_rf`, AE-12)"),
    "trs_noise_link.LinkBudgetParameters": ("DATOS", "parámetros del balance en dBm/dBi/dB"),
    "trs_noise_link.LinkBudgetReport": ("DATOS", "resultado de `compute_link_budget`"),
    "trs_noise_link.compute_free_space_path_loss": ("DELEGA", "`satcom.link.fspl_db` (exacta)"),
    "trs_noise_link.compute_link_budget": ("DELEGA", "`satcom.link` (EIRP, FSPL, Prx, G/T con Lrx tras AE-1) y `satcom.noise.noise_power_w`; NF → Te, sensibilidad y margen propios"),
    # --- comunicaciones (CircuitsLab comms)
    "gaussian_q.q_func": ("DELEGA", "`comms.metrics.q_function`"+" (valor devuelto: redondeo correcto certificado de `certified.comms_metrics.q`)"),
    "advanced_constellations.MappingScheme": ("DATOS", "enumeración de esquemas"),
    "advanced_constellations.AdvancedConstellationPoint": ("DATOS", "punto (etiqueta Gray, I, Q, índice)"),
    "advanced_constellations.get_gray_code_table": ("DELEGA", "`comms.constellation.gray_code`"),
    "advanced_constellations.generate_qam256_points": ("DELEGA", "`comms.constellation.mqam_constellation(256)`; orden histórico del adaptador"),
    "advanced_constellations.generate_apsk16_points": ("DELEGA", "etiquetas `comms.gray_code`; la geometría APSK 4+12 no existe en comms y es propia"),
    "advanced_constellations.constellation_decision_boundaries": ("PROPIO", "fronteras de decisión de presentación (rejilla/PSK); comms no las ofrece"),
    "ofdm_modulation.constellation_points": ("DELEGA", "`comms.constellation` bpsk/qpsk/mqam(16); etiquetas y orden históricos"),
    "eye_diagram_persistence.generate_eye_persistence": ("DELEGA", "BER equivalente por Q: `gaussian_q.q_func` → `comms.metrics.q_function`"),
    "trs_digital.q_func": ("DELEGA", "reexportación de `gaussian_q.q_func` (adaptador histórico)"),
    "trs_digital.raised_cosine_pulse": ("DELEGA", "`comms.pulse.raised_cosine` (Decimal, entrada exacta Decimal(float), α ∈ [0, 1] validado)"),
    "trs_digital.root_raised_cosine_pulse": ("DELEGA", "`comms.pulse.root_raised_cosine` (Decimal, entrada exacta, α validado)"),
    "trs_digital.compute_ber": ("DELEGA", "`comms.metrics` ber_bpsk/ber_qpsk/ber_bfsk/ser_mpsk_approx y q_function; valor devuelto: `certified.comms_metrics.ber` (x = 10^(dB/10) exacto; 16/64-QAM con la composición exacta 2p − p²)"),
    "trs_digital.shannon_spectral_efficiency": ("DELEGA", "`comms.metrics.spectral_efficiency` (log2) y `shannon_limit_eb_n0` (ln 2); la raíz de η = log2(1 + ηx) la busca un Newton propio en Decimal"),
    # --- punto fijo (motor de Signals, contrato con DigitalLab DL-20)
    "biquad_sos.FixedPointQuantizer": ("DELEGA", "`fixed_point_dsp.quantize_fixed_point` (nearest_even, overflow validado)"),
    "fixed_point_dsp.FixedPointFormat": ("PROPIO", "motor canónico de punto fijo (Q(B−F).F en complemento a dos); rangos contrastados con `numpy.iinfo`"),
    "fixed_point_dsp.FixedPointValue": ("DATOS", "código entero, valor, desbordamiento"),
    "fixed_point_dsp.quantize_fixed_point": ("PROPIO", "motor canónico de punto fijo: redondeo exacto (Fraction) y desbordamiento; contrastado con oráculo racional y casts de numpy"),
    "fixed_point_dsp.quantization_noise_power": ("PROPIO", "motor canónico de punto fijo: modelo uniforme Δ²/12"),
    "fixed_point_dsp.fixed_point_sqnr_db": ("PROPIO", "motor canónico de punto fijo: SQNR del formato"),
    "fixed_point_dsp.accumulator_format": ("PROPIO", "motor canónico de punto fijo: crecimiento del acumulador"),
    "fixed_point_dsp.FixedPointFirReport": ("DATOS", "resultado de `fixed_point_fir_filter`"),
    "fixed_point_dsp.fixed_point_fir_filter": ("PROPIO", "motor canónico de punto fijo: FIR entero bit a bit; contrastado con `numpy.convolve` int64"),
    "fixed_point_dsp.FixedPointBiquadReport": ("DATOS", "resultado de `fixed_point_biquad_df1`"),
    "fixed_point_dsp.fixed_point_biquad_df1": ("PROPIO", "motor canónico de punto fijo: biquad DF-I entero"),
    "fixed_point_dsp.DspCostReport": ("DATOS", "resultado de `estimate_dsp_cost`"),
    "fixed_point_dsp.estimate_dsp_cost": ("PROPIO", "estimación de coste hardware (mult/sumas/memoria/ciclos)"),
}

TRS_230918 = ("stochastic_processes", "signal_detection", "parameter_estimation", "wiener_filtering",
              "adaptive_filtering")
COMUNICACIONES = ("trs_analog", "trs_digital", "trs_advanced", "trs_noise_link", "advanced_constellations",
                  "channel_impairments", "eye_diagram_persistence", "monte_carlo_ber", "ofdm_modulation",
                  "mimo_communications", "channel_coding", "carrier_symbol_synchronization")
#: Importaciones cruzadas permitidas (módulo, importado) → motivo.
CRUCES_PERMITIDOS = {
    ("mimo_communications", "stochastic_processes"):
        "usa sólo symmetric_eigen_decomposition, utilidad de álgebra lineal; no detección/estimación",
}

HUELLAS = {
    "erfc propia (Q gaussiana)": r"\berfc\b",
    "FSPL aproximada 32.44": r"\b32\.4[45]\d*\b",
    "literal de Boltzmann": r"\b1\.38\d*e-23\b",
    "centinela 1e9 Ω/S": r"complex \( -?1e9|, -?1e9 \)",
    "centinela 999": r"\b999(\.0)?\b",
}
#: Huellas sólo para los módulos frontera (MODULOS): en el resto de Signals tan/sinh son de filtros IIR.
HUELLAS_FRONTERA = {
    "conversión inexacta Decimal(repr/str)": r"Decimal \( (repr|str) \(",
    "Γ propia (z − z0)/(z + z0)": r"\( (\w+) - (\w+) \) / \( \1 \+ \2 \)",
    "potencia sqrt(1 − |Γ|²) propia": r"sqrt \( 1(\.0)? - abs \(",
    "tan/cosh/sinh/tanh de línea propia": r"cmath \. (cosh|sinh|tanh|tan) \(|math \. tan \(",
}
HUELLAS_PERMITIDAS: dict = {  # (fichero, huella) → motivo
    ("touchstone_io.py", "conversión inexacta Decimal(repr/str)"):
        "serialización de texto Touchstone: repr/str es el decimal más corto que relee el mismo float "
        "(salida a fichero, no entrada a un cálculo)",
}
#: Llamadas math/cmath/numpy sin aritmética (validación/presentación) admitidas en funciones DELEGA.
LLAMADAS_TRIVIALES = {"isfinite", "isinf", "isnan", "copysign", "phase", "degrees"}
#: (nombre, llamada) → motivo: aritmética float local admitida dentro de una función DELEGA.
ARITMETICA_LOCAL = {
    **{("advanced_constellations.generate_apsk16_points", c):
       "geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan"
       for c in ("math.cos", "math.sin", "math.sqrt")},
    ("eye_diagram_persistence.generate_eye_persistence", "math.sqrt"):
        "simulación del diagrama de ojo (σ del ruido) propia de Signals; sólo la BER equivalente delega en Q",
    ("trs_digital.compute_ber", "math.sqrt"):
        "argumento de la llamada al motor `comms.metrics.q_function` en 16/64-QAM (dominio y delegación); el "
        "valor devuelto es el certificado de `certified.comms_metrics.ber`, que no usa este float",
    **{("trs_noise_link.compute_link_budget", c):
       "Tsys float sólo para la llamada al motor (dominio y delegación); los valores devueltos son los "
       "certificados de `certified.satcom_link.link_budget`, que no usan este float" for c in ("math.expm1", "math.log")},
}

#: Detector de cambios de aritmética: nombre DELEGA → (operadores aritméticos revisados en su cuerpo y sus
#: auxiliares privados, qué hacen). Un recuento distinto falla hasta que alguien revisa la aritmética nueva.
#: No demuestra que la aritmética revisada sea correcta: eso lo prueban las pruebas de equivalencia.
OPERADORES_REVISADOS = {
    "transmission_lines.solve_single_stub_matching": (
        3, "λ·l del caso adaptado y β = 2π/λ para la llamada al motor; las soluciones son las de `certified.rf_matching.single_stub` y las trayectorias las de `certified.smith_paths.matching_path`"),
    "transmission_lines.solve_double_stub_matching": (
        2, "d mod λ/2 exacto; los valores devueltos son los de `certified.rf_matching.double_stub`"),
    "touchstone_io.simulate_stub_matched_network": (
        6, "rejilla de frecuencias f0 + i·Δf y y = 1/Z del stub (DecimalComplex) para la llamada al motor; las matrices devueltas son las de `certified.rf_two_port.stub_line_s`"),
    "touchstone_io.parse_touchstone_s2p": (
        4, "localizar la línea de opciones y recomponerla declarada RI (texto, no cálculo); los valores certificados son los de `certified.touchstone_values`"),
    "touchstone_io.export_touchstone_s2p": (1, "unión de líneas de texto"),
    "trs_noise_link.compute_friis_cascade": (
        1, "E = Te/t0 en Decimal prec 50 para la llamada al motor; los valores devueltos son los certificados "
           "de `certified.satcom_link.friis_from_db`"),
    "trs_noise_link.compute_free_space_path_loss": (5, "MHz → Hz, km → m y dBm → W del enlace auxiliar `_leg`"),
    "trs_noise_link.compute_link_budget": (
        9, "conversiones de unidades (MHz, km, dBm) y Tsys = Tant + Te para la llamada al motor; los valores devueltos son los de `certified.satcom_link.link_budget`"),
    "advanced_constellations.generate_qam256_points": (3, "concatenación de etiquetas e índice"),
    "advanced_constellations.generate_apsk16_points": (20, "geometría APSK 4+12 propia (ver ARITMETICA_LOCAL)"),
    "biquad_sos.FixedPointQuantizer": (
        17, "escala 2^F, métricas de desplazamiento de polos y simulación DF-II del biquad cuantizado; la "
            "cuantización la hace `fixed_point_dsp.quantize_fixed_point`"),
    "trs_digital.compute_ber": (
        6, "argumentos float de las llamadas al motor (Eb/N0 dB → lineal, 3·Eb/N0 de 8-PSK, √(0.8·x), "
           "√((2/7)·x)); el valor devuelto es el certificado de `certified.comms_metrics.ber`"),
    "trs_digital.shannon_spectral_efficiency": (2, "Eb/N0 dB → lineal; el Newton opera con el contexto Decimal"),
    "eye_diagram_persistence.generate_eye_persistence": (
        82, "simulación y rejilla del diagrama de ojo propias de Signals; sólo la BER equivalente delega en Q"),
}

#: Delegación dinámica: nombre DELEGA → (llamada de ejemplo, funciones canónicas que debe ejecutar).
#: Las rutas son relativas a ``academic_core/domain/circuits`` (o ``domain/`` si empiezan por ``signals/``).
#: Alias: tl, sp, ts, tn, gq, ac, om, bq, ed, td (ver ``_ALIAS``).
DELEGACION_DINAMICA = {
    'transmission_lines.calculate_wavelength': (
        'tl.calculate_wavelength(1.3e9)',
        ('rf/primitives.py:wavelength', 'certified/rf_lines.py:wavelength')),
    'transmission_lines.normalized_impedance': (
        'tl.normalized_impedance(75+25j, 50.0)',
        ('rf/smith.py:normalize', 'certified/rf_lines.py:normalize')),
    'transmission_lines.impedance_from_normalized': (
        'tl.impedance_from_normalized(1.5+0.5j, 50.0)',
        ('rf/smith.py:denormalize', 'certified/rf_lines.py:denormalize')),
    'transmission_lines.calculate_propagation_constant': (
        'tl.calculate_propagation_constant(1.1e9, 2e8, 0.3)',
        ('rf/primitives.py:phase_constant', 'certified/rf_lines.py:propagation_constant')),
    'transmission_lines.load_reflection_coefficient': (
        'tl.load_reflection_coefficient(75+25j, 50.0)',
        ('rf/lines.py:reflection_coefficient', 'certified/rf_lines.py:reflection')),
    'transmission_lines.reflection_at_distance': (
        'tl.reflection_at_distance(0.2+0.1j, 0.01+20.9j, 0.031)',
        ('rf/smith.py:rotate_along_line', 'certified/rf_lines.py:reflection_at_distance')),
    'transmission_lines.input_impedance_line': (
        'tl.input_impedance_line(75+25j, 50.0, 0.01+20.9j, 0.031)',
        ('rf/lines.py:input_impedance', 'certified/rf_lines.py:input_impedance')),
    'transmission_lines.calculate_vswr': (
        'tl.calculate_vswr(0.31+0.12j)',
        ('rf/margins.py:vswr', 'certified/rf_lines.py:vswr')),
    'transmission_lines.load_reflection_summary': (
        'tl.load_reflection_summary(1.5+0.5j)',
        ('rf/smith.py:z_to_gamma', 'rf/margins.py:vswr_from_load', 'certified/rf_lines.py:z_to_gamma',
         'certified/rf_lines.py:reflection_magnitude_from_load', 'certified/rf_lines.py:vswr_from_load')),
    'transmission_lines.calculate_return_loss_db': (
        'tl.calculate_return_loss_db(0.31+0.12j)',
        ('rf/margins.py:return_loss_db', 'certified/rf_lines.py:return_loss_db')),
    'transmission_lines.calculate_insertion_loss_db': (
        'tl.calculate_insertion_loss_db(0.71+0.2j)',
        ('rf/margins.py:insertion_loss_db', 'certified/rf_lines.py:insertion_loss_db')),
    'transmission_lines.calculate_vswr_from_load': (
        'tl.calculate_vswr_from_load(37j, 50.0)',
        ('rf/margins.py:vswr_from_load', 'certified/rf_lines.py:vswr_from_load')),
    'transmission_lines.calculate_return_loss_db_from_load': (
        'tl.calculate_return_loss_db_from_load(75+25j, 50.0)',
        ('rf/lines.py:reflection_coefficient', 'rf/margins.py:return_loss_db',
         'certified/rf_lines.py:return_loss_db_from_load')),
    'transmission_lines.calculate_mismatch_loss_db': (
        'tl.calculate_mismatch_loss_db(0.31+0.12j)',
        ('rf/margins.py:mismatch_loss_db', 'certified/rf_lines.py:mismatch_loss_db')),
    'transmission_lines.solve_single_stub_matching': (
        'tl.solve_single_stub_matching(75+25j, 50.0, 1.1e9)',
        ('rf/matching.py:single_stub_shunt_match', 'certified/rf_matching.py:single_stub')),
    'transmission_lines.solve_double_stub_matching': (
        'tl.solve_double_stub_matching(30-20j, 50.0, 1.1e9)',
        ('circuits/rf_lineas.py:calc_doble_stub', 'certified/rf_matching.py:double_stub')),
    's_parameters.SMatrix': (
        '(lambda s: (s.stability_k_factor, s.vswr_port1, s.return_loss_port1_db, s.insertion_loss_db, s.renormalized(75.0)))(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2, 50.0, 75.0))',
        ('rf/margins.py:rollett_stability', 'rf/margins.py:vswr', 'rf/margins.py:return_loss_db', 'rf/margins.py:insertion_loss_db', 'rf/sparams.py:s_generalized_to_abcd', 'certified/rf_two_port.py:rollett_k', 'certified/rf_two_port.py:to_s')),
    's_parameters.s_to_abcd': (
        'sp.s_to_abcd(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))',
        ('rf/sparams.py:s_to_abcd', 'certified/rf_two_port.py:to_abcd')),
    's_parameters.abcd_to_s': (
        'sp.abcd_to_s(1.1, 25+3j, 0.002j, 0.97)',
        ('rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:to_s')),
    's_parameters.s_to_z': (
        'sp.s_to_z(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))',
        ('rf/sparams.py:s_to_abcd', 'rf/networks.py:abcd_to_z', 'certified/rf_two_port.py:to_z')),
    's_parameters.z_to_s': (
        'sp.z_to_s(60, 20, 20, 55)',
        ('rf/networks.py:z_to_abcd', 'rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:to_s')),
    's_parameters.s_to_y': (
        'sp.s_to_y(sp.SMatrix(0.1+0.05j, 0.8-0.1j, 0.05j, 0.2))',
        ('rf/sparams.py:s_to_abcd', 'rf/networks.py:abcd_to_y', 'certified/rf_two_port.py:to_y')),
    's_parameters.y_to_s': (
        'sp.y_to_s(0.03, -0.01, -0.01, 0.025)',
        ('rf/networks.py:y_to_abcd', 'rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:to_s')),
    's_parameters.cascade_abcd': (
        'sp.cascade_abcd((1, 25, 0, 1), (1, 0, 0.01, 1))',
        ('rf/networks.py:cascade_abcd', 'certified/rf_two_port.py:cascade')),
    's_parameters.cascade_s_matrices': (
        'sp.cascade_s_matrices(sp.SMatrix(0.1, 0.9, 0.9, 0.1), sp.SMatrix(0.2j, 0.8, 0.8, 0.0))',
        ('rf/networks.py:cascade_abcd', 'rf/sparams.py:s_to_abcd', 'rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:cascade')),
    's_parameters.s_matrix_transmission_line': (
        'sp.s_matrix_transmission_line(1.1e9, 0.05, 75.0)',
        ('rf/networks.py:line_abcd', 'rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:line_s')),
    's_parameters.s_matrix_series_z': (
        'sp.s_matrix_series_z(25+10j)',
        ('rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:to_s')),
    's_parameters.s_matrix_shunt_y': (
        'sp.s_matrix_shunt_y(0.01-0.002j)',
        ('rf/sparams.py:abcd_to_s', 'certified/rf_two_port.py:to_s')),
    's_parameters.design_t_attenuator': (
        'sp.design_t_attenuator(7.0, 50.0)',
        ('rf/attenuators.py:resistive_pad', 'certified/rf_two_port.py:pad')),
    's_parameters.design_pi_attenuator': (
        'sp.design_pi_attenuator(7.0, 50.0)',
        ('rf/attenuators.py:resistive_pad', 'certified/rf_two_port.py:pad')),
    's_parameters.s_matrix_stub': (
        'sp.s_matrix_stub(1.1e9, 0.03)',
        ('rf/lines.py:input_impedance', 'rf/lines.py:load_short', 'certified/rf_two_port.py:stub_s')),
    'touchstone_io.simulate_stub_matched_network': (
        'ts.simulate_stub_matched_network(1e9, 1.2e9, 3, 75+25j, 50.0, 3e8, tl.solve_single_stub_matching(75+25j, 50.0, 1.1e9, 3e8).solutions[0])',
        ('rf/lines.py:input_impedance', 'rf/networks.py:line_abcd', 'rf/networks.py:cascade_abcd', 'rf/sparams.py:abcd_to_s_generalized', 'certified/rf_two_port.py:stub_line_s')),
    'touchstone_io.parse_touchstone_s2p': (
        "ts.parse_touchstone_s2p('# GHZ S MA R 50\\n1 0.1 0 0.9 0 0.9 0 0.2 0\\n')",
        ('circuits/touchstone.py:lee_touchstone', 'certified/touchstone_values.py:s_from_pairs')),
    'touchstone_io.export_touchstone_s2p': (
        "ts.export_touchstone_s2p(ts.parse_touchstone_s2p('# GHZ S RI R 50\\n1 0.1 0 0.9 0 0.9 0 0.2 0\\n'))",
        ('circuits/touchstone.py:escribe_touchstone', 'certified/touchstone_values.py:pair_decimals')),
    'trs_noise_link.compute_friis_cascade': (
        "tn.compute_friis_cascade([tn.StageNoise('a', 20.0, 1.5), tn.StageNoise('b', -3.0, 3.0)])",
        ('satcom/noise.py:friis_excess_terms', 'certified/satcom_link.py:friis_from_db')),
    'trs_noise_link.compute_free_space_path_loss': (
        'tn.compute_free_space_path_loss(1000.0, 2400.0)',
        ('satcom/link.py:fspl_db', 'certified/satcom_link.py:fspl_db')),
    'trs_noise_link.compute_link_budget': (
        'tn.compute_link_budget(tn.LinkBudgetParameters(30.0, 12.0, 1.0, 20.0, 2400.0, 10.0, 1.5, 1e6, 4.0, 10.0))',
        ('satcom/link.py:eirp_dbw', 'satcom/link.py:free_space_path_loss_db', 'satcom/link.py:g_over_t_dbk', 'satcom/noise.py:noise_power_w', 'certified/satcom_link.py:link_budget')),
    'gaussian_q.q_func': (
        'gq.q_func(2.3456)',
        ('comms/metrics.py:q_function', 'certified/comms_metrics.py:q')),
    'advanced_constellations.get_gray_code_table': (
        'ac.get_gray_code_table(3)',
        ('comms/constellation.py:gray_code',)),
    'advanced_constellations.generate_qam256_points': (
        'ac.generate_qam256_points()',
        ('comms/constellation.py:mqam_constellation',)),
    'advanced_constellations.generate_apsk16_points': (
        'ac.generate_apsk16_points(2.7)',
        ('comms/constellation.py:gray_code',)),
    'ofdm_modulation.constellation_points': (
        "om.constellation_points('16qam')",
        ('comms/constellation.py:mqam_constellation',)),
    'biquad_sos.FixedPointQuantizer': (
        'bq.FixedPointQuantizer(12, 9).quantize_val(0.123456)',
        ('signals/fixed_point_dsp.py:quantize_fixed_point',)),
    'eye_diagram_persistence.generate_eye_persistence': (
        'ed.generate_eye_persistence([[0.0, 1.0, -1.0, 0.5]], [0.0, 0.25, 0.5, 0.75])',
        ('comms/metrics.py:q_function',)),
    'trs_digital.raised_cosine_pulse': (
        'td.raised_cosine_pulse(0.3, 1.0, 0.35)',
        ('comms/pulse.py:raised_cosine', 'certified/comms_metrics.py:raised_cosine')),
    'trs_digital.root_raised_cosine_pulse': (
        'td.root_raised_cosine_pulse(0.3, 1.0, 0.35)',
        ('comms/pulse.py:root_raised_cosine', 'certified/comms_metrics.py:root_raised_cosine')),
    'trs_digital.compute_ber': (
        '[td.compute_ber(k, 5.0) for k in td.ModulationKind]',
        ('comms/metrics.py:ber_bpsk', 'comms/metrics.py:ber_qpsk', 'comms/metrics.py:ber_bfsk',
         'comms/metrics.py:ser_mpsk_approx', 'comms/metrics.py:q_function', 'certified/comms_metrics.py:ber')),
    'trs_digital.shannon_spectral_efficiency': (
        'td.shannon_spectral_efficiency(3.0)',
        ('comms/metrics.py:spectral_efficiency', 'comms/metrics.py:shannon_limit_eb_n0',
         'certified/comms_metrics.py:shannon_efficiency')),
    'trs_digital.q_func': (
        'td.q_func(1.2345)',
        ('comms/metrics.py:q_function',)),
}
_ALIAS = dict(tl="transmission_lines", sp="s_parameters", ts="touchstone_io", tn="trs_noise_link", gq="gaussian_q",
              ac="advanced_constellations", om="ofdm_modulation", bq="biquad_sos", ed="eye_diagram_persistence",
              td="trs_digital")

#: Otros Labs revisados: (ruta, estado, nota, huella obligatoria en el código o None).
FUERA_DE_ALCANCE = (
    ("src/academic_core/domain/circuits/circuits/rf_sistemas.py", "UNIFICADO",
     "AE-12: `calc_ruido_rf` toma F de `satcom.noise.friis_noise_factor` (antes Friis en float propio); "
     "mismo motor que `trs_noise_link.compute_friis_cascade`.",
     "_friis_noise_factor ("),
    ("src/academic_core/domain/circuits/satcom/link.py", "RESUELTO",
     "AE-1: `g_over_t_dbk` resta Lrx (G/T = Grx − Lrx − 10·log10 Tsys), como dice su especificación; antes "
     "C/N0 salía sobrestimado en Lrx. FSPL única en `free_space_path_loss_db`.",
     "ctx . subtract ( receive_gain_dbi ( leg ) , leg . lrx_db )"),
    ("src/academic_core/domain/execution/linkbudget.py", "NO DUPLICADO",
     "Revisado: traza E0 sobre `satcom.link_problems.statement_link_budget`; su segundo camino por G/T es "
     "una comprobación independiente deliberada, no un motor. La cita de GAP-07 como duplicado era errónea.",
     "LP . statement_link_budget ("),
    ("src/academic_core/domain/circuits/orbital/system_model.py", "NO DUPLICADO",
     "Revisado: sólo consume el margen de enlace (`link_margin_db` o `forward_budget(link_leg)`); no calcula "
     "Friis, FSPL ni G/T. La cita de GAP-07 como duplicado era errónea.",
     None),
)

LIMITES = (
    "DELEGA se comprueba en tres niveles. (1) Estático: el nombre alcanza un motor canónico por AST transitivo. "
    "(2) Dinámico: un ejemplo por nombre (DELEGACION_DINAMICA) y hasta cinco variantes sembradas que perturban sus números ejecutan, bajo sys.setprofile y con las cachés "
    "vaciadas, las funciones canónicas declaradas. Prueba que esa entrada pasa por el motor, no que toda entrada "
    "lo haga ni que el resultado salga sólo del motor. (3) Las llamadas math/cmath/numpy del cuerpo y de sus "
    "auxiliares privados (transitivos, del mismo módulo) necesitan una entrada de ARITMETICA_LOCAL con motivo, "
    "y los operadores aritméticos se cuentan frente a OPERADORES_REVISADOS. El recuento es un detector de "
    "cambios con revisión humana, no un análisis de corrección. No se siguen auxiliares de otros módulos de "
    "Signals ni métodos llamados por atributo. La equivalencia numérica la prueban, en casos generados y "
    "nombrados, tests/test_signals_lab_boundaries.py y tests/test_signals_boundary_precision.py.",
    "Redondeo correcto certificado por llamada (2026-12-21): Γ por componentes, |Γ|, VSWR (desde Γ y desde la "
    "carga), RL/ML/IL, Zin, Γ(d), γ = α + jβ, λ, normalización, FSPL, Friis (F, NF, Te, G, contribuciones y "
    "StageNoise), balance de enlace completo, ángulo de Γ, ancho de banda relativo, conversiones S/ABCD/Z/Y, cascadas, "
    "renormalización, Δ y K de Rollett, línea, stub, barrido del stub, atenuadores, stub simple y doble, Q, RC/RRC, BER (BPSK/QPSK/BFSK/8-PSK/M-QAM), Es/N0 y Shannon devuelven el double más cercano "
    "al valor exacto (≤ ½ ulp), con las entradas dB tomadas como 10^(dB/10) exacto. Es un teorema por llamada "
    "(SIGNALS_FLOAT_DECIMAL_BOUND.md §C): descansa en la aritmética racional exacta, math.isqrt y el redondeo "
    "correcto documentado de Decimal exp/ln/log10; si no se certifica, la llamada falla cerrada "
    "(CertificationError). No está demostrado que termine para toda entrada (un punto medio exacto de una "
    "expresión trascendente no se certificaría), ni el signo de un cero. Desde el 2026-12-22 también los puntos de las "
    "trayectorias de Smith, la rejilla de frecuencias del barrido y la lectura MA/DB/Z/Y/H/G y la escritura "
    "MA/DB de Touchstone. Quedan fuera los nombres PROPIO y los de otros módulos no listados.",
    "Sin banda de reflexión total: |Γ|² se calcula como racional exacto; |Γ|² = 1 da VSWR = ∞ y |Γ|² > 1, NaN. "
    "Un Γ escrito en decimal se redondea al pasar a float (0.6 + 0.8j tiene |Γ|² = 1 + 4.4e-17: carga activa); la "
    "reflexión total se da desde la carga (Re Z_L = 0) con calculate_vswr_from_load o load_reflection_summary.",
    "DigitalLab DL-20 (`dsp_hw`) es una segunda implementación Qm.n en Decimal, contrastada exhaustivamente en formatos de hasta 9 bits "
    "(redondeo al más próximo alejándose del cero y suelo, saturación y wrap) y en FIR sembrados; no hay HDL sintetizado ni placa. Además se contrasta con oráculos "
    "independientes (aritmética racional, casts de numpy, int.to_bytes, numpy.clip, numpy.convolve), por "
    "enumeración exhaustiva en un alcance finito (todos los enteros de 12 bits con desplazamientos 1-6; "
    "formatos B ≤ 8 en una rejilla de 2^(B+5) valores) y con un cuantizador a nivel de puertas simulado por el "
    "motor digital del proyecto (circuits.digital) para W ≤ 10 bits. Fuera de ese alcance la equivalencia es "
    "medida en entradas sembradas.",
    "Regla 11 en RF: atenuadores en T (Steer §9.4 Ej. 1; Lessons in Electric Circuits) y renormalización de S "
    "(Steer §2.4 Ej. 2, con una errata de la fuente registrada como xfail estricto). El π coincide con la tabla Π de "
    "Lessons in Electric Circuits (50 Ω, 7 atenuaciones).",
    "Pantalla Balance de enlace: se contrasta la maqueta docs/ux/maqueta/proto.html con el motor satcom; no la "
    "aplicación Qt real.",
    "La búsqueda de huellas detecta patrones conocidos; una reimplementación con otra forma no se detectaría.",
    "Resultados locales: el CI remoto sigue bloqueado por facturación.",
)


# --------------------------------------------------------------------- análisis

@functools.lru_cache(maxsize=None)
def _parse(ruta: Path) -> ast.Module:
    return ast.parse(ruta.read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def _arbol(mod: str) -> ast.Module:
    return ast.parse((SIG / f"{mod}.py").read_text(encoding="utf-8"))


def descubrir() -> list:
    nombres = []
    for mod in MODULOS:
        for n in _arbol(mod).body:
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith("_"):
                nombres.append(f"{mod}.{n.name}")
    for mod, sueltos in SUELTOS.items():
        for name in sueltos:
            nombres.append(f"{mod}.{name}")
    return nombres


def _modulo_info(mod: str):
    """(definiciones → nombres referenciados, alias canónicos, alias Signals → (mod, nombre))."""
    arbol = _arbol(mod)
    canon, signals = set(), {}
    for n in arbol.body:
        if isinstance(n, ast.ImportFrom) and n.module:
            for a in n.names:
                alias = a.asname or a.name
                if n.module.startswith(CANON) and mod != "fixed_point_dsp":
                    canon.add(alias)
                if n.module.startswith("academic_core.domain.signals.") and alias not in canon:
                    signals[alias] = (n.module.rsplit(".", 1)[1], a.name)
    canon.add(_LOCAL)
    defs = {}
    for n in arbol.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            defs[n.name] = {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}
            if any(isinstance(x, ast.ImportFrom) and x.module and x.module.startswith(CANON) for x in ast.walk(n)):
                defs[n.name].add(_LOCAL)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            objetivos = n.targets if isinstance(n, ast.Assign) else [n.target]
            for t in objetivos:
                if isinstance(t, ast.Name):
                    defs[t.id] = {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name)} if n.value else set()
    return defs, canon, signals


def _cierre_canonico() -> dict:
    """Punto fijo: (módulo, nombre) → True si alcanza un alias canónico."""
    mods = set(MODULOS) | set(SUELTOS)
    for mod in list(mods):
        mods |= {m for m, _ in _modulo_info(mod)[2].values() if (SIG / f"{m}.py").exists()}
    info = {m: _modulo_info(m) for m in mods}
    alcanza = {(m, d): False for m in mods for d in info[m][0]}
    for m in mods:  # re-exportaciones (p. ej. trs_digital.q_func)
        for alias in info[m][2]:
            alcanza.setdefault((m, alias), False)
    cambio = True
    while cambio:
        cambio = False
        for (m, d), v in alcanza.items():
            if v:
                continue
            defs, canon, signals = info[m]
            refs = defs.get(d, {d} if d in signals else set())
            ok = bool(refs & canon)
            for r in refs:
                if ok:
                    break
                if r in defs and r != d and alcanza.get((m, r)):
                    ok = True
                elif r in signals and alcanza.get(signals[r]):
                    ok = True
            if ok:
                alcanza[(m, d)] = True
                cambio = True
    return alcanza


def alcanza_canonico() -> dict:
    cierre = _cierre_canonico()
    return {q: cierre.get(tuple(q.split(".", 1)), False) for q in descubrir()}


def pruebas_por_nombre() -> dict:
    """Nombre → pruebas (fichero::función) que lo referencian (Name o Attribute)."""
    objetivo = {q.split(".", 1)[1] for q in descubrir()}
    hallado: dict = {n: [] for n in objetivo}
    for p in sorted(PRUEBAS_DIR.glob("test_signals_*.py")):
        arbol = _parse(p)
        for f in arbol.body:
            if isinstance(f, ast.FunctionDef) and f.name.startswith("test_"):
                ids = {x.id for x in ast.walk(f) if isinstance(x, ast.Name)}
                ids |= {x.attr for x in ast.walk(f) if isinstance(x, ast.Attribute)}
                for n in objetivo & ids:
                    hallado[n].append(f"{p.name}::{f.name}")
    return hallado


def _solo_codigo(src: str) -> str:
    out = []
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        if t.type in (tokenize.COMMENT, tokenize.STRING):
            continue
        out.append("\n" if t.type in (tokenize.NL, tokenize.NEWLINE) else t.string + " ")
    return "".join(out)


def huellas() -> list:
    """[(fichero, huella)] en el código del dominio Signals (HUELLAS_FRONTERA sólo en MODULOS)."""
    res = []
    for p in sorted(SIG.glob("*.py")):
        codigo = _solo_codigo(p.read_text(encoding="utf-8"))
        patrones = dict(HUELLAS)
        if p.stem in MODULOS:
            patrones.update(HUELLAS_FRONTERA)
        for nombre, patron in patrones.items():
            if re.search(patron, codigo):
                res.append((p.name, nombre))
    return res


def _nodo(mod: str, nombre: str):
    return next((n for n in _arbol(mod).body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == nombre),
                None)


def _con_auxiliares(mod: str, nombre: str) -> list:
    """El nodo del nombre y, transitivamente, los de las funciones privadas ``_x`` del mismo módulo que usa."""
    privadas = {n.name: n for n in _arbol(mod).body if isinstance(n, ast.FunctionDef) and n.name.startswith("_")}
    raiz = _nodo(mod, nombre)
    if raiz is None:
        return []
    vistos, pila, nodos = {nombre}, [raiz], []
    while pila:
        nodo = pila.pop()
        nodos.append(nodo)
        for x in ast.walk(nodo):
            if isinstance(x, ast.Name) and x.id in privadas and x.id not in vistos:
                vistos.add(x.id)
                pila.append(privadas[x.id])
    return nodos


def auxiliares(q: str) -> list:
    """Funciones privadas que ``q`` alcanza transitivamente en su módulo."""
    mod, nombre = q.split(".", 1)
    return sorted(n.name for n in _con_auxiliares(mod, nombre)[1:])


def aritmetica_local() -> dict:
    """Nombre DELEGA → llamadas math/cmath/numpy no triviales de su cuerpo y de sus auxiliares privados."""
    res = {}
    for q in descubrir():
        if INVENTARIO.get(q, ("",))[0] != "DELEGA":
            continue
        mod, nombre = q.split(".", 1)
        llamadas = set()
        for nodo in _con_auxiliares(mod, nombre):
            for x in ast.walk(nodo):
                if (isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                        and isinstance(x.func.value, ast.Name)
                        and x.func.value.id in ("math", "cmath", "np", "numpy")
                        and x.func.attr not in LLAMADAS_TRIVIALES):
                    llamadas.add(f"{x.func.value.id}.{x.func.attr}")
        res[q] = sorted(llamadas)
    return res


_OPERADORES = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.MatMult)


def operadores() -> dict:
    """Nombre DELEGA → operadores aritméticos (binarios y aumentados) en su cuerpo y sus auxiliares privados."""
    res = {}
    for q in descubrir():
        if INVENTARIO.get(q, ("",))[0] != "DELEGA":
            continue
        mod, nombre = q.split(".", 1)
        res[q] = sum(1 for nodo in _con_auxiliares(mod, nombre) for x in ast.walk(nodo)
                     if isinstance(x, (ast.BinOp, ast.AugAssign)) and isinstance(x.op, _OPERADORES))
    return res


_TRAZAS: dict = {}


def _vaciar_caches() -> None:
    for nombre, modulo in list(sys.modules.items()):
        if nombre.startswith("academic_core.") and modulo is not None:
            for obj in list(vars(modulo).values()):
                limpiar = getattr(obj, "cache_clear", None)
                if callable(limpiar):
                    limpiar()


#: variantes generadas por nombre (además del ejemplo escrito a mano)
N_VARIANTES = 5


class _Perturba(ast.NodeTransformer):
    """Multiplica cada literal float o complejo no nulo por un factor de [0.9, 1.1]."""

    def __init__(self, rnd):
        self.rnd = rnd

    def visit_Constant(self, node):
        v = node.value
        if isinstance(v, (float, complex)) and v:
            return ast.copy_location(ast.Constant(v * self.rnd.uniform(0.9, 1.1)), node)
        return node


def variantes(q: str) -> list:
    """Ejemplos perturbados y sembrados del ejemplo de ``q`` (vacío si no tiene números que perturbar)."""
    base = DELEGACION_DINAMICA[q][0]
    try:
        normal = ast.unparse(ast.parse(base, mode="eval"))
    except SyntaxError:
        return []  # the hand-written example itself is reported as failing
    out = []
    for k in range(N_VARIANTES):
        texto = ast.unparse(_Perturba(random.Random(f"{q}:{k}")).visit(ast.parse(base, mode="eval")))
        if texto != normal:
            out.append(texto)
    return out


def traza(q: str, expresion: str | None = None) -> tuple:
    """(funciones canónicas ejecutadas, error) al evaluar un ejemplo de ``q`` bajo ``sys.setprofile``."""
    clave = (q, expresion)
    if clave in _TRAZAS:
        return _TRAZAS[clave]
    if str(RAIZ / "src") not in sys.path:
        sys.path.insert(0, str(RAIZ / "src"))
    ns = {a: importlib.import_module(f"academic_core.domain.signals.{m}") for a, m in _ALIAS.items()}
    bases = ((DOMINIO.joinpath("circuits").resolve().as_posix() + "/", ""),
             (SIG.resolve().as_posix() + "/", "signals/"))
    codigos: set = set()

    def perfil(frame, evento, _arg):
        if evento == "call":
            codigos.add(frame.f_code)

    error = ""
    _vaciar_caches()
    sys.setprofile(perfil)
    try:
        eval(expresion or DELEGACION_DINAMICA[q][0], ns)  # noqa: S307 - expresión fija o su perturbación
    except Exception as exc:  # noqa: BLE001 - se informa como problema
        error = f"{type(exc).__name__}: {exc}"
    finally:
        sys.setprofile(None)
    vistas = set()
    for co in codigos:
        ruta = Path(co.co_filename).resolve().as_posix()
        for base, prefijo in bases:
            if ruta.startswith(base):
                vistas.add(f"{prefijo}{ruta[len(base):]}:{co.co_name}")
    _TRAZAS[clave] = (frozenset(vistas), error)
    return _TRAZAS[clave]


def delegacion_dinamica() -> dict:
    """Nombre DELEGA → (destinos declarados que no se ejecutaron, error)."""
    res = {}
    for q in descubrir():
        if INVENTARIO.get(q, ("",))[0] != "DELEGA" or q not in DELEGACION_DINAMICA:
            continue
        faltan: set = set()
        error = ""
        for expresion in [None, *variantes(q)]:
            vistas, fallo = traza(q, expresion)
            faltan |= set(DELEGACION_DINAMICA[q][1]) - vistas
            if fallo and not error:
                error = fallo if expresion is None else f"{fallo} [variante {expresion[:80]}]"
        res[q] = (sorted(faltan), error)
    return res


def otros_labs() -> list:
    """[(ruta, estado, nota, huella cumplida o None)]."""
    filas = []
    for ruta, estado, nota, huella in FUERA_DE_ALCANCE:
        p = RAIZ / ruta
        ok = None
        if huella is not None:
            ok = p.exists() and huella in _solo_codigo(p.read_text(encoding="utf-8"))
        filas.append((ruta, estado, nota, ok))
    return filas


def importaciones_signals(mod: str) -> set:
    return {n.module.rsplit(".", 1)[1] for n in ast.walk(_arbol(mod))
            if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("academic_core.domain.signals.")}


def matriz_separacion() -> list:
    """[(módulo, bloque, importaciones del otro bloque)]."""
    filas = []
    for mod in TRS_230918:
        filas.append((mod, "TRS 230918", sorted(importaciones_signals(mod) & set(COMUNICACIONES))))
    for mod in COMUNICACIONES:
        filas.append((mod, "comunicaciones", sorted(importaciones_signals(mod) & set(TRS_230918))))
    return filas


def motores_punto_fijo() -> list:
    hits = []
    for p in DOMINIO.rglob("*.py"):
        if p.parent == SIG:
            continue
        texto = p.read_text(encoding="utf-8")
        if "FixedPoint" not in texto and "qformat" not in texto.lower() and "q_format" not in texto.lower():
            continue  # the AST check below needs one of these substrings in a class name
        for n in ast.walk(_parse(p)):
            if isinstance(n, ast.ClassDef) and ("FixedPoint" in n.name or n.name.lower() in ("qformat", "q_format")):
                hits.append(f"{p.relative_to(RAIZ)}:{n.name}")
    return sorted(hits)


def problemas() -> list:
    probs = []
    nombres = descubrir()
    alc = alcanza_canonico()
    pruebas = pruebas_por_nombre()
    for q in nombres:
        if q not in INVENTARIO:
            probs.append(f"sin clasificar: {q}")
            continue
        clase, detalle = INVENTARIO[q]
        if clase not in ("DELEGA", "PROPIO", "DATOS"):
            probs.append(f"clase desconocida en {q}: {clase}")
        if not str(detalle).strip():
            probs.append(f"{q}: sin motivo/destino")
        if clase == "DELEGA" and not alc[q]:
            probs.append(f"{q}: DELEGA pero no alcanza ningún motor canónico")
        if not pruebas.get(q.split(".", 1)[1]):
            probs.append(f"{q}: sin pruebas que lo referencien")
    for q in INVENTARIO:
        if q not in nombres:
            probs.append(f"clasificado pero inexistente: {q}")
    for h in huellas():
        if h not in HUELLAS_PERMITIDAS:
            probs.append(f"huella de reimplementación: {h[0]} ({h[1]})")
    for mod, _bloque, cruces in matriz_separacion():
        for c in cruces:
            if (mod, c) not in CRUCES_PERMITIDOS:
                probs.append(f"importación cruzada no permitida: {mod} → {c}")
    ar = aritmetica_local()
    for q, llamadas in ar.items():
        for c in llamadas:
            if (q, c) not in ARITMETICA_LOCAL:
                probs.append(f"{q}: DELEGA con aritmética float local no justificada ({c})")
    for (q, c) in ARITMETICA_LOCAL:
        if c not in ar.get(q, []):
            probs.append(f"aritmética local justificada pero ausente: {q} ({c})")
    ops = operadores()
    for q, n in ops.items():
        revisado = OPERADORES_REVISADOS.get(q, (0, ""))[0]
        if revisado != n:
            probs.append(f"{q}: {n} operadores aritméticos, revisados {revisado} "
                         "(revisar la aritmética nueva y actualizar OPERADORES_REVISADOS)")
    for q, (_n, motivo) in OPERADORES_REVISADOS.items():
        if q not in ops:
            probs.append(f"operadores revisados de un nombre que no es DELEGA: {q}")
        if not motivo.strip():
            probs.append(f"{q}: operadores revisados sin motivo")
    for q in nombres:
        if INVENTARIO.get(q, ("",))[0] == "DELEGA" and q not in DELEGACION_DINAMICA:
            probs.append(f"{q}: DELEGA sin ejemplo de delegación dinámica")
    for q in DELEGACION_DINAMICA:
        if INVENTARIO.get(q, ("",))[0] != "DELEGA":
            probs.append(f"ejemplo de delegación dinámica de un nombre que no es DELEGA: {q}")
    for q, (faltan, error) in delegacion_dinamica().items():
        if error:
            probs.append(f"{q}: el ejemplo de delegación dinámica falla ({error})")
        for f in faltan:
            probs.append(f"{q}: DELEGA pero el ejemplo no ejecuta {f}")
    for ruta, estado, _nota, ok in otros_labs():
        if not (RAIZ / ruta).exists():
            probs.append(f"ruta citada inexistente: {ruta}")
        elif ok is False:
            probs.append(f"{ruta}: estado {estado} sin la huella de código que lo respalda")
    for h in motores_punto_fijo():
        probs.append(f"segundo motor de punto fijo: {h}")
    return probs


# --------------------------------------------------------------------- informe

def informe() -> str:
    nombres = descubrir()
    alc = alcanza_canonico()
    pruebas = pruebas_por_nombre()
    cuenta = {c: sum(1 for q in nombres if INVENTARIO.get(q, ("?",))[0] == c) for c in ("DELEGA", "PROPIO", "DATOS")}
    L = [
        "# SignalsLab — fronteras con otros Labs (SIG-GAP-07)",
        "",
        "Generado por `tools/signals_lab_boundaries.py --write`; verificado por "
        "`tests/test_signals_lab_boundaries_inventory.py`. No editar a mano.",
        "",
        "## 1. Motores canónicos y ownership",
        "",
        "| Dominio | Motor canónico (Decimal) | Owner | Uso desde Signals |",
        "|---|---|---|---|",
        "| Líneas, Γ, VSWR, Smith, stubs, redes ABCD/S, Rollett, Touchstone | `circuits.rf.*`, "
        "`circuits.circuits.touchstone` | CircuitsLab | adaptadores float en `transmission_lines`, "
        "`s_parameters`, `touchstone_io` |",
        "| Q gaussiana, constelaciones, Gray | `circuits.comms.metrics`, `circuits.comms.constellation` | "
        "CircuitsLab (comms) | `gaussian_q`, `advanced_constellations`, `ofdm_modulation` |",
        "| Friis, kTB, FSPL, EIRP, Prx, G/T | `circuits.satcom.noise`, `circuits.satcom.link` | AerospaceLab "
        "(SIGNALS_LAB §38) | `trs_noise_link` |",
        "| Punto fijo / cuantización | `signals.fixed_point_dsp` (DigitalLab DL-20 `domain/digital/dsp_hw` contrastado) | "
        "SignalsLab, contrato `FIXED_POINT_CONVENTIONS` | `biquad_sos.FixedPointQuantizer` |",
        "",
        f"## 2. Inventario de nombres frontera ({len(nombres)}: {cuenta['DELEGA']} DELEGA, "
        f"{cuenta['PROPIO']} PROPIO, {cuenta['DATOS']} DATOS)",
        "",
        "`alcanza` = resultado del análisis AST transitivo (no de la tabla).",
        "",
        "| Nombre | Clase | Destino canónico / motivo | alcanza | Pruebas |",
        "|---|---|---|---|---|",
    ]
    for q in nombres:
        clase, detalle = INVENTARIO.get(q, ("SIN CLASIFICAR", ""))
        ps = pruebas.get(q.split(".", 1)[1], [])
        L.append(f"| `{q}` | {clase} | {detalle} | {'sí' if alc[q] else 'no'} | {len(ps)} |")
    ar = aritmetica_local()
    L += ["", "### 2.1 Aritmética float local en nombres DELEGA (cuerpo y auxiliares privados transitivos)", "",
          "| Nombre | Llamada | Motivo |", "|---|---|---|"]
    filas_ar = [(q, c) for q in nombres for c in ar.get(q, [])]
    for q, c in filas_ar:
        L.append(f"| `{q}` | `{c}` | {ARITMETICA_LOCAL.get((q, c), 'NO JUSTIFICADA')} |")
    if not filas_ar:
        L.append("| — | — | — |")
    ops = operadores()
    din = delegacion_dinamica()
    L += ["", "### 2.2 Operadores aritméticos y delegación dinámica de los nombres DELEGA", "",
          "`operadores` = operadores aritméticos binarios y aumentados del cuerpo y de sus auxiliares privados, "
          "frente al recuento revisado (`OPERADORES_REVISADOS`): un detector de cambios, no una prueba de que la "
          "aritmética sea correcta. `ejecuta` = funciones canónicas que el ejemplo de `DELEGACION_DINAMICA` "
          "ejecuta de verdad bajo `sys.setprofile` (con las cachés vaciadas).", "",
          "| Nombre | Auxiliares privados | Operadores (revisados) | Qué hacen | Ejemplo | Ejecuta | Faltan |",
          "|---|---|---|---|---|---|---|"]
    for q in nombres:
        if q not in ops:
            continue
        n_rev, motivo = OPERADORES_REVISADOS.get(q, (0, ""))
        ejemplo, destinos = DELEGACION_DINAMICA.get(q, ("—", ()))
        faltan, error = din.get(q, ([], ""))
        aux = ", ".join(f"`{a}`" for a in auxiliares(q)) or "—"
        L.append(f"| `{q}` | {aux} | {ops[q]} ({n_rev}) | {motivo or '—'} | `{ejemplo}` | "
                 f"{', '.join(f'`{d}`' for d in destinos)} | "
                 f"{error or (', '.join(faltan) if faltan else 'ninguno')} |")
    L += ["", "## 3. Huellas de reimplementación (código sin cadenas ni comentarios)", "",
          "| Huella | Ámbito | Patrón | Apariciones no permitidas | Permitidas |", "|---|---|---|---|---|"]
    hs = huellas()
    for ambito, tabla in (("todo Signals", HUELLAS), ("módulos frontera", HUELLAS_FRONTERA)):
        for nombre, patron in tabla.items():
            hits = [f for f, h in hs if h == nombre and (f, h) not in HUELLAS_PERMITIDAS]
            ok = [f"{f} ({HUELLAS_PERMITIDAS[(f, h)]})" for f, h in hs if h == nombre and (f, h) in HUELLAS_PERMITIDAS]
            L.append(f"| {nombre} | {ambito} | `{patron.replace('|', chr(92) + '|')}` | "
                     f"{', '.join(hits) if hits else 'ninguna'} | {'; '.join(ok) if ok else '—'} |")
    L += ["", "## 4. Separación TRS 230918 ↔ comunicaciones", "",
          "| Módulo | Bloque | Importa del otro bloque |", "|---|---|---|"]
    for mod, bloque, cruces in matriz_separacion():
        txt = ", ".join(f"{c} (permitido: {CRUCES_PERMITIDOS[(mod, c)]})" if (mod, c) in CRUCES_PERMITIDOS else c
                        for c in cruces) or "—"
        L.append(f"| `{mod}` | {bloque} | {txt} |")
    L += ["", "## 5. Convenciones de punto fijo compartidas con DigitalLab", "",
          "| Clave | Valor |", "|---|---|"]
    for k, v in FIXED_POINT_CONVENTIONS.items():
        L.append(f"| {k} | {', '.join(v) if isinstance(v, tuple) else v} |")
    mpf = motores_punto_fijo()
    L += ["", f"Otros motores de punto fijo en el dominio: {', '.join(mpf) if mpf else 'ninguno'}.",
          "", "## 6. Otros Labs revisados", "", "| Ruta | Estado | Nota | Huella de código |", "|---|---|---|---|"]
    for ruta, estado, nota, ok in otros_labs():
        L.append(f"| `{ruta}` | {estado} | {nota} | {'—' if ok is None else ('presente' if ok else 'AUSENTE')} |")
    L += ["", "## 7. Límites (lo que no está demostrado)", ""]
    L += [f"- {x}" for x in LIMITES]
    probs = problemas()
    L += ["", "## 8. Estado del verificador", "",
          f"Problemas: {len(probs)}." + ("" if not probs else " " + "; ".join(probs)), ""]
    return "\n".join(L)


def main(argv) -> int:
    texto = informe()
    if "--write" in argv:
        DOC.write_text(texto, encoding="utf-8")
    probs = problemas()
    for p in probs:
        print("PROBLEMA:", p)
    print(f"{len(descubrir())} nombres, {len(probs)} problemas")
    return 1 if probs else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
