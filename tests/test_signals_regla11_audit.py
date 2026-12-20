"""Coherencia de la auditoría estática de la regla 11 de SignalsLab.

No prueba que ninguna prueba de examen cumpla la regla 11: comprueba que la herramienta
``tools/signals_regla11_audit.py`` y su informe no se quedan atrás. Toda prueba con señales
graves debe tener un veredicto a mano, todo veredicto debe nombrar una prueba que existe y
el informe en ``docs/labs`` debe coincidir con el que genera la herramienta.
"""

import ast
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _audit():
    spec = importlib.util.spec_from_file_location("signals_regla11_audit", RAIZ / "tools" / "signals_regla11_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _pruebas(mod):
    out = set()
    for f in mod.ficheros():
        out |= {n.name for n in ast.parse(f.read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
    return out


def test_every_flagged_exam_test_has_a_manual_verdict():
    mod = _audit()
    sin = sorted({n for f in mod.ficheros() for n, _, k in mod.senales(f) if k in mod.GRAVES} - set(mod.REVISADOS))
    assert sin == [], f"pruebas con señales graves sin revisar a mano: {sin}"


def test_verdicts_name_existing_tests_with_known_labels():
    mod = _audit()
    existentes = _pruebas(mod)
    assert set(mod.REVISADOS) <= existentes, sorted(set(mod.REVISADOS) - existentes)
    for nombre, (veredicto, nota) in mod.REVISADOS.items():
        assert veredicto in set(mod.VEREDICTOS), nombre
        assert nota.strip(), nombre


def test_unsupported_subquestions_are_listed_only_for_reviewed_tests():
    mod = _audit()
    existentes = _pruebas(mod)
    for nombre, subs in mod.NO_SOPORTADAS.items():
        assert nombre in existentes, nombre
        # una prueba entera «no soportado» o «excluido» no lleva subpreguntas sueltas:
        # se quitan de pruebas que, por lo demás, cumplen
        assert mod.REVISADOS.get(nombre, ("",))[0] == "cumple", nombre
        assert subs and all(q.strip() for q in subs), nombre


def test_report_counts_unsupported_subquestions_and_exclusions():
    mod = _audit()
    txt = mod.informe()
    n_subq = sum(len(v) for v in mod.NO_SOPORTADAS.values())
    assert f"subpreguntas no soportadas quitadas de pruebas «cumple»: {n_subq}" in txt
    n_subx = sum(len(v) for v in mod.SUBPREGUNTAS_EXCLUIDAS.values())
    assert f"subpreguntas excluidas (respuesta no única o sin valor oficial): {n_subx}" in txt
    for nombre, subs in mod.SUBPREGUNTAS_EXCLUIDAS.items():
        assert mod.REVISADOS.get(nombre, ("",))[0] == "cumple", nombre
        assert nombre not in mod.NO_SOPORTADAS, nombre
        assert subs and all(q.strip() for q in subs), nombre
    n_excl = sum(1 for v, _ in mod.REVISADOS.values() if v == "excluido")
    assert f"(excluidas con motivo: {n_excl})" in txt


def test_tests_declared_derived_by_name_are_not_counted_as_compliant():
    mod = _audit()
    for nombre, (veredicto, _) in mod.REVISADOS.items():
        # «parcial» en el nombre suele ser el tipo de examen; «_derivado(s)» declara la clase
        if nombre.endswith(("_derivado", "_derivados")):
            assert veredicto in {"excluido", "derivado"}, nombre


def test_heuristic_flags_known_violation_shapes(tmp_path, monkeypatch):
    mod = _audit()
    src = (
        "from x import motor\n"
        "def test_a():\n    y = motor(1)\n    assert y * 2 == 4\n"          # cuenta sobre la salida
        "def test_b():\n    assert motor(3.0 / 4.0) == 1\n"                 # dato calculado
        "def test_c():\n    assert 1 + 1 == 2\n"                            # sin motor
        "def test_d():\n    y = motor(1)\n    assert abs(y - 2) < 1e-9\n"   # comparación: no señala
    )
    p = tmp_path / "test_signals_exam_falso.py"
    p.write_text(src, encoding="utf-8")
    kinds = {}
    for n, _, k in mod.senales(p):
        kinds.setdefault(n, set()).add(k)
    assert "cuenta sobre la salida" in kinds["test_a"]
    assert "dato calculado" in kinds["test_b"]
    assert "sin motor" in kinds["test_c"]
    assert "test_d" not in kinds


def test_report_on_disk_is_in_sync():
    mod = _audit()
    assert mod.SALIDA.read_text(encoding="utf-8") == mod.informe(), (
        "regenerar con: python tools/signals_regla11_audit.py --write")
