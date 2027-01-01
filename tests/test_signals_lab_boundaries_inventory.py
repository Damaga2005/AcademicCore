# SPDX-License-Identifier: MIT
"""Verifier of the SignalsLab boundary inventory (SIG-GAP-07, 2026-12-20).

It checks:
* every public boundary name (discovered by AST) is classified;
* every DELEGA really reaches a canonical engine (transitive AST analysis);
* every name is referenced by at least one test;
* there are no reimplementation fingerprints and no forbidden TRS 230918 ↔
  communications imports;
* the generated document is up to date;
* the verifier is not vacuous."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


_MOD = None


def _mod():
    global _MOD
    if _MOD is None:
        spec = importlib.util.spec_from_file_location("signals_lab_boundaries", RAIZ / "tools" / "signals_lab_boundaries.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _MOD = m
    return _MOD


def test_inventory_has_no_problems():
    assert _mod().problemas() == []


def test_counts_are_not_trivial():
    m = _mod()
    nombres = m.descubrir()
    assert len(nombres) >= 75
    clases = [m.INVENTARIO[q][0] for q in nombres]
    assert clases.count("DELEGA") >= 47 and clases.count("PROPIO") >= 10
    assert sum(m.alcanza_canonico().values()) >= 47
    # every DELEGA has a dynamic example that runs and reaches every declared canonical function
    din = m.delegacion_dinamica()
    assert len(din) == clases.count("DELEGA") and all(v == ([], "") for v in din.values())
    assert sum(len(m.DELEGACION_DINAMICA[q][1]) for q in din) >= 70
    assert len(m.matriz_separacion()) == len(m.TRS_230918) + len(m.COMUNICACIONES)


def test_document_is_up_to_date():
    m = _mod()
    assert m.DOC.read_text(encoding="utf-8") == m.informe(), "regenerar con tools/signals_lab_boundaries.py --write"


def test_verifier_is_not_vacuous(monkeypatch):
    m = _mod()
    inv = dict(m.INVENTARIO)
    inv["transmission_lines.phase_velocity_from_velocity_factor"] = ("DELEGA", "falso")
    del inv["transmission_lines.calculate_vswr"]
    inv["transmission_lines.fantasma"] = ("PROPIO", "x")
    inv["gaussian_q.q_func"] = ("PROPIO", " ")
    monkeypatch.setattr(m, "INVENTARIO", inv)
    probs = m.problemas()
    assert any("phase_velocity_from_velocity_factor: DELEGA pero no alcanza" in p for p in probs)
    assert any("sin clasificar: transmission_lines.calculate_vswr" in p for p in probs)
    assert any("inexistente: transmission_lines.fantasma" in p for p in probs)
    assert any("gaussian_q.q_func: sin motivo" in p for p in probs)
    monkeypatch.setattr(m, "INVENTARIO", dict(m.INVENTARIO))
    monkeypatch.setattr(m, "HUELLAS", {"prueba": r"\bLIGHT_SPEED\b"})
    assert any("huella de reimplementación" in p for p in m.problemas())
    monkeypatch.setattr(m, "COMUNICACIONES", m.COMUNICACIONES + ("error_surface",))
    assert any("importación cruzada no permitida: error_surface" in p for p in m.problemas())
    monkeypatch.setattr(m, "FUERA_DE_ALCANCE", (("no/existe.py", "X", "x", None),))
    assert any("ruta citada inexistente" in p for p in m.problemas())
    ruta = "src/academic_core/domain/circuits/satcom/link.py"
    monkeypatch.setattr(m, "FUERA_DE_ALCANCE", ((ruta, "RESUELTO", "x", "huella que no está"),))
    assert any(f"{ruta}: estado RESUELTO sin la huella" in p for p in m.problemas())


def test_local_arithmetic_and_frontier_fingerprints_are_enforced(monkeypatch):
    m = _mod()
    sin_motivo = dict(m.ARITMETICA_LOCAL)
    del sin_motivo[("eye_diagram_persistence.generate_eye_persistence", "math.sqrt")]
    sin_motivo[("transmission_lines.calculate_vswr", "math.sqrt")] = "obsoleto"
    monkeypatch.setattr(m, "ARITMETICA_LOCAL", sin_motivo)
    probs = m.problemas()
    assert any("generate_eye_persistence: DELEGA con aritmética float local no justificada (math.sqrt)" in p
               for p in probs)
    assert any("justificada pero ausente: transmission_lines.calculate_vswr (math.sqrt)" in p for p in probs)
    monkeypatch.setattr(m, "ARITMETICA_LOCAL", dict(m.ARITMETICA_LOCAL))
    monkeypatch.setattr(m, "HUELLAS_PERMITIDAS", {})
    assert any("touchstone_io.py (conversión inexacta" in p for p in m.problemas())
    # frontier fingerprints catch the historic forms they replaced
    import re
    codigo = m._solo_codigo("g = (zl - z0) / (zl + z0)\nm = math.sqrt(1 - abs(g) ** 2)\n"
                            "x = Decimal(repr(v))\nz = cmath.tan(b)\n")
    for patron in m.HUELLAS_FRONTERA.values():
        assert re.search(patron, codigo), patron


def test_transitive_analysis_sees_through_local_imports_and_reexports():
    a = _mod().alcanza_canonico()
    assert a["ofdm_modulation.constellation_points"]  # local import inside the function
    assert a["trs_digital.q_func"]  # re-export of gaussian_q
    assert a["biquad_sos.FixedPointQuantizer"]  # fixed-point engine shared with DigitalLab
    assert not a["fixed_point_dsp.quantize_fixed_point"]  # the engine itself is not a delegator
    assert a["transmission_lines.solve_double_stub_matching"]  # local import of rf_lineas.calc_doble_stub
    assert a["s_parameters.design_t_attenuator"] and a["s_parameters.design_pi_attenuator"]


def test_private_helpers_are_followed_transitively():
    m = _mod()
    # the drawing path and the option-line rewriting live in private helpers, not in the public body
    assert "_generate_matching_trajectory" in m.auxiliares("transmission_lines.solve_single_stub_matching")
    assert "_as_ri" in m.auxiliares("touchstone_io.parse_touchstone_s2p")
    assert "_canonical_cascade_terms" in m.auxiliares("trs_noise_link.compute_friis_cascade")


def test_operator_change_detector_is_enforced(monkeypatch):
    m = _mod()
    revisados = dict(m.OPERADORES_REVISADOS)
    n, motivo = revisados["trs_noise_link.compute_friis_cascade"]
    revisados["trs_noise_link.compute_friis_cascade"] = (n - 1, motivo)  # one operator more than reviewed
    revisados["gaussian_q.q_func"] = (1, " ")
    revisados["fixed_point_dsp.quantize_fixed_point"] = (3, "no es DELEGA")
    monkeypatch.setattr(m, "OPERADORES_REVISADOS", revisados)
    probs = m.problemas()
    assert any(p.startswith(f"trs_noise_link.compute_friis_cascade: {n} operadores aritméticos, revisados {n - 1}")
               for p in probs)
    assert any("gaussian_q.q_func: operadores revisados sin motivo" in p for p in probs)
    assert any("no es DELEGA: fixed_point_dsp.quantize_fixed_point" in p for p in probs)
    # a name with arithmetic and no review entry counts as reviewed 0
    n_sh = revisados.pop("trs_digital.shannon_spectral_efficiency")[0]
    assert any(f"trs_digital.shannon_spectral_efficiency: {n_sh} operadores aritméticos, revisados 0" in p
               for p in m.problemas())


def test_dynamic_delegation_is_enforced(monkeypatch):
    m = _mod()
    din = dict(m.DELEGACION_DINAMICA)
    din["gaussian_q.q_func"] = (din["gaussian_q.q_func"][0], ("rf/margins.py:vswr",))  # never runs it
    din["transmission_lines.calculate_vswr"] = ("tl.calculate_vswr(", ("rf/margins.py:vswr",))  # broken call
    del din["trs_digital.q_func"]
    din["fixed_point_dsp.quantize_fixed_point"] = ("0", ())
    monkeypatch.setattr(m, "DELEGACION_DINAMICA", din)
    monkeypatch.setattr(m, "_TRAZAS", {})
    probs = m.problemas()
    assert any("gaussian_q.q_func: DELEGA pero el ejemplo no ejecuta rf/margins.py:vswr" in p for p in probs)
    assert any("calculate_vswr: el ejemplo de delegación dinámica falla (SyntaxError" in p for p in probs)
    assert any("trs_digital.q_func: DELEGA sin ejemplo de delegación dinámica" in p for p in probs)
    assert any("no es DELEGA: fixed_point_dsp.quantize_fixed_point" in p for p in probs)


def test_dynamic_trace_sees_cached_functions_again():
    """q_func is memoised; the trace empties the caches so a second evaluation still reaches comms."""
    m = _mod()
    for _ in range(2):
        m._TRAZAS.clear()
        vistas, error = m.traza("gaussian_q.q_func")
        assert not error and "comms/metrics.py:q_function" in vistas
