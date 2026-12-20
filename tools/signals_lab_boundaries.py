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
* un DELEGA no alcanza el motor canónico;
* un PROPIO o DATOS no tiene motivo;
* aparece una huella o una importación cruzada no permitida;
* una ruta citada no existe;
* el documento está desfasado.

Uso: ``python tools/signals_lab_boundaries.py [--write]``.
"""
from __future__ import annotations

import ast
import io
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
    "trs_digital": ("q_func",),
}

INVENTARIO: dict = {
    # --- líneas de transmisión (CircuitsLab rf)
    "transmission_lines.calculate_wavelength": ("DELEGA", "`rf.primitives.wavelength`"),
    "transmission_lines.phase_velocity_from_velocity_factor": ("PROPIO", "vp = VF·c0, conversión de entrada de la UI (SIG-GAP-03); sin cálculo RF"),
    "transmission_lines.reflection_polar_deg": ("PROPIO", "presentación polar (|Γ|, grados) de un Γ ya calculado"),
    "transmission_lines.normalized_impedance": ("DELEGA", "`rf.smith.normalize`"),
    "transmission_lines.impedance_from_normalized": ("DELEGA", "`rf.smith.denormalize`"),
    "transmission_lines.fractional_bandwidth_pct": ("PROPIO", "100·B/f0, aritmética de presentación"),
    "transmission_lines.calculate_propagation_constant": ("DELEGA", "`rf.primitives.phase_constant` (α en Np/m desde dB/m es la conversión del adaptador)"),
    "transmission_lines.load_reflection_coefficient": ("DELEGA", "`rf.lines.reflection_coefficient`"),
    "transmission_lines.reflection_at_distance": ("DELEGA", "`rf.smith.rotate_along_line`"),
    "transmission_lines.input_impedance_line": ("DELEGA", "`rf.lines.input_impedance` (LineZGamma, cargas etiquetadas)"),
    "transmission_lines.calculate_vswr": ("DELEGA", "`rf.margins.vswr`"),
    "transmission_lines.ReflectionSummary": ("DATOS", "resultado de `load_reflection_summary`"),
    "transmission_lines.load_reflection_summary": ("DELEGA", "`rf.smith.z_to_gamma` + márgenes canónicos"),
    "transmission_lines.calculate_return_loss_db": ("DELEGA", "`rf.margins.return_loss_db`"),
    "transmission_lines.calculate_insertion_loss_db": ("DELEGA", "`rf.margins.insertion_loss_db`"),
    "transmission_lines.calculate_mismatch_loss_db": ("DELEGA", "`rf.margins.mismatch_loss_db`"),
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
    "touchstone_io.parse_touchstone_s2p": ("DELEGA", "`circuits.touchstone.lee_touchstone` / `a_parametros_s`"),
    "touchstone_io.export_touchstone_s2p": ("DELEGA", "`circuits.touchstone.escribe_touchstone`; renormaliza a R_ref (referencia mixta o z0 ≠ R_ref) por el motor generalizado"),
    # --- ruido y enlace (AerospaceLab satcom)
    "trs_noise_link.StageNoise": ("DATOS", "etapa (G, NF, T física); la conversión NF → F → Te a t0 es la entrada del adaptador"),
    "trs_noise_link.FriisCascadeReport": ("DATOS", "resultado de `compute_friis_cascade`"),
    "trs_noise_link.compute_friis_cascade": ("DELEGA", "`satcom.noise.friis_noise_factor` (cascadas parciales; mismo motor que `rf_sistemas.calc_ruido_rf`, AE-12)"),
    "trs_noise_link.LinkBudgetParameters": ("DATOS", "parámetros del balance en dBm/dBi/dB"),
    "trs_noise_link.LinkBudgetReport": ("DATOS", "resultado de `compute_link_budget`"),
    "trs_noise_link.compute_free_space_path_loss": ("DELEGA", "`satcom.link.fspl_db` (exacta)"),
    "trs_noise_link.compute_link_budget": ("DELEGA", "`satcom.link` (EIRP, FSPL, Prx, G/T con Lrx tras AE-1) y `satcom.noise.noise_power_w`; sensibilidad y margen propios"),
    # --- comunicaciones (CircuitsLab comms)
    "gaussian_q.q_func": ("DELEGA", "`comms.metrics.q_function`"),
    "advanced_constellations.MappingScheme": ("DATOS", "enumeración de esquemas"),
    "advanced_constellations.AdvancedConstellationPoint": ("DATOS", "punto (etiqueta Gray, I, Q, índice)"),
    "advanced_constellations.get_gray_code_table": ("DELEGA", "`comms.constellation.gray_code`"),
    "advanced_constellations.generate_qam256_points": ("DELEGA", "`comms.constellation.mqam_constellation(256)`; orden histórico del adaptador"),
    "advanced_constellations.generate_apsk16_points": ("DELEGA", "etiquetas `comms.gray_code`; la geometría APSK 4+12 no existe en comms y es propia"),
    "advanced_constellations.constellation_decision_boundaries": ("PROPIO", "fronteras de decisión de presentación (rejilla/PSK); comms no las ofrece"),
    "ofdm_modulation.constellation_points": ("DELEGA", "`comms.constellation` bpsk/qpsk/mqam(16); etiquetas y orden históricos"),
    "eye_diagram_persistence.generate_eye_persistence": ("DELEGA", "BER equivalente por Q: `gaussian_q.q_func` → `comms.metrics.q_function`"),
    "trs_digital.q_func": ("DELEGA", "reexportación de `gaussian_q.q_func` (adaptador histórico)"),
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
    ("transmission_lines.calculate_propagation_constant", "math.log"):
        "conversión de unidades α dB/m → Np/m (ln10/20); circuits.rf no ofrece esa conversión",
    ("transmission_lines.solve_double_stub_matching", "math.sin"):
        "guarda de dominio (d ≈ n·λ/2) y límite 1/sin²(βd) del informe para Z_L = 0, que el motor no admite",
    **{("advanced_constellations.generate_apsk16_points", c):
       "geometría APSK 4+12 (radios y ángulos) propia: comms no la ofrece; sólo las etiquetas Gray delegan"
       for c in ("math.cos", "math.sin", "math.sqrt")},
    ("eye_diagram_persistence.generate_eye_persistence", "math.sqrt"):
        "simulación del diagrama de ojo (σ del ruido) propia de Signals; sólo la BER equivalente delega en Q",
}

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
    "DELEGA se comprueba por AST en dos niveles: el nombre alcanza un motor canónico, y su cuerpo directo no "
    "llama a math/cmath/numpy salvo validación/presentación o una entrada de ARITMETICA_LOCAL con motivo. "
    "No se analizan operadores (+, *, **) ni los cuerpos de los helpers privados que llama; la equivalencia "
    "numérica la prueban, en casos generados y nombrados, tests/test_signals_lab_boundaries.py.",
    "Adaptadores float ↔ Decimal: la entrada es exacta (Decimal(float)) y la salida float() redondea una vez. "
    "tests/test_signals_boundary_precision.py mide ≤ 1 ulp frente a mpmath (80 dígitos) en 400 entradas "
    "sembradas por operación (Γ, VSWR/RL/ML con |Γ| ≲ 0.85, Zin lejos de polos, FSPL, Friis, Q en [0, 30]) y "
    "VSWR mal condicionada en |Γ| = 1 − 1e-9, 1 − 1e-13. Es medida en esas muestras, no una cota demostrada "
    "para toda entrada; el motor trabaja con la precisión de su contexto Decimal.",
    "Banda de reflexión total: |1 − |Γ|| ≤ 8ε (UNIT_GAMMA_TOL) se informa como VSWR = ∞; |Γ| a menos de 8 ulp de "
    "1 no se distingue de una carga reactiva redondeada.",
    "trs_digital (coseno alzado, eficiencia espectral) convierte con Decimal(str(x)) hacia comms; está fuera de "
    "este inventario RF y no se ha cambiado.",
    "DigitalLab DL-20 (punto fijo) no tiene realización: FIXED_POINT_CONVENTIONS no puede contrastarse con un "
    "segundo motor del proyecto ni con HDL. Sí se contrasta con oráculos independientes "
    "(tests/test_signals_fixed_point_oracles.py: aritmética racional exacta, casts de complemento a dos de "
    "numpy, patrón de bits con int.to_bytes, numpy.clip y numpy.convolve int64) en entradas sembradas y "
    "bordes nombrados, que encontraron y corrigieron dos defectos (nearest_away con floor(v + 0.5) y entrada "
    "no finita).",
    "Atenuadores T/π, doble stub y barrido de dos puertas delegan ahora en motores canónicos; el motor nuevo "
    "rf.attenuators y la S generalizada se validan contra fórmulas cerradas, Frickey (1994) y análisis de "
    "circuito en casos nombrados, no contra problemas oficiales resueltos (regla 11) de otros Labs.",
    "La búsqueda de huellas detecta patrones conocidos; una reimplementación con otra forma no se detectaría.",
    "Resultados locales: el CI remoto sigue bloqueado por facturación.",
)


# --------------------------------------------------------------------- análisis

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
        arbol = ast.parse(p.read_text(encoding="utf-8"))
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


def aritmetica_local() -> dict:
    """Nombre DELEGA → llamadas math/cmath/numpy no triviales de su cuerpo directo."""
    res = {}
    for q in descubrir():
        if INVENTARIO.get(q, ("",))[0] != "DELEGA":
            continue
        mod, nombre = q.split(".", 1)
        nodo = next((n for n in _arbol(mod).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                     and n.name == nombre), None)
        if nodo is None:
            continue
        llamadas = set()
        for x in ast.walk(nodo):
            if (isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and isinstance(x.func.value, ast.Name)
                    and x.func.value.id in ("math", "cmath", "np", "numpy")
                    and x.func.attr not in LLAMADAS_TRIVIALES):
                llamadas.add(f"{x.func.value.id}.{x.func.attr}")
        res[q] = sorted(llamadas)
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
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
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
    for q, llamadas in aritmetica_local().items():
        for c in llamadas:
            if (q, c) not in ARITMETICA_LOCAL:
                probs.append(f"{q}: DELEGA con aritmética float local no justificada ({c})")
    for (q, c) in ARITMETICA_LOCAL:
        if c not in aritmetica_local().get(q, []):
            probs.append(f"aritmética local justificada pero ausente: {q} ({c})")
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
        "| Punto fijo / cuantización | `signals.fixed_point_dsp` (DigitalLab DL-20 sin realización) | "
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
    L += ["", "### 2.1 Aritmética float local en nombres DELEGA (cuerpo directo)", "",
          "| Nombre | Llamada | Motivo |", "|---|---|---|"]
    filas_ar = [(q, c) for q in nombres for c in ar.get(q, [])]
    for q, c in filas_ar:
        L.append(f"| `{q}` | `{c}` | {ARITMETICA_LOCAL.get((q, c), 'NO JUSTIFICADA')} |")
    if not filas_ar:
        L.append("| — | — | — |")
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
