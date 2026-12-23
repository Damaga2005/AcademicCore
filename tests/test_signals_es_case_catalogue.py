# SPDX-License-Identifier: MIT
"""Verificador del catálogo por caso ES-01..ES-178 (SIG-GAP-04 puntos 1 y 5).

No prueba que el motor resuelva ningún ejercicio (eso lo hacen las pruebas de examen):
comprueba que cada caso tiene exactamente un estado válido, que toda prueba citada existe,
que los estados son coherentes con los veredictos de la auditoría de la regla 11 y que el
documento generado está al día.
"""
import ast
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _cat():
    spec = importlib.util.spec_from_file_location("signals_es_catalogue", RAIZ / "tools" / "signals_es_catalogue.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _existentes():
    out = set()
    for f in (RAIZ / "tests").glob("test_signals_exam*.py"):
        out |= {(f.name, n.name) for n in ast.parse(f.read_text(encoding="utf-8")).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}
    return out


def test_every_case_has_exactly_one_valid_state():
    mod = _cat()
    filas = mod.catalogo()
    assert [f[0] for f in filas] == list(range(1, mod.N_CASOS + 1))
    malos = [(f[0], f[1]) for f in filas if f[1] not in mod.ESTADOS]
    assert not malos, malos


def test_cited_tests_exist_and_cases_without_tests_say_why():
    mod = _cat()
    existentes = _existentes()
    for i, estado, pruebas, nota in mod.catalogo():
        for f, n, _ in pruebas:
            assert (f, n) in existentes, (i, f, n)
        if not pruebas:
            assert estado in ("excluido", "fuente inaccesible") and nota.strip(), i


def test_states_agree_with_the_rule11_audit():
    mod = _cat()
    aud = mod._audit()
    for i, estado, pruebas, _ in mod.catalogo():
        v = {aud.REVISADOS[n][0] for _, n, _ in pruebas}
        if estado in ("coincide", "errata de la fuente (motor correcto)", "parcial"):
            assert v == {"cumple"}, (i, v)
        if estado == "parcial":
            assert any(aud.NO_SOPORTADAS.get(n) for _, n, _ in pruebas), i
        if estado == "coincide":
            assert not any(aud.NO_SOPORTADAS.get(n) for _, n, _ in pruebas), i
        if estado == "excluido" and pruebas:
            assert v == {"excluido"}, (i, v)


def test_every_audited_exam_test_belongs_to_a_case_or_is_a_declared_regression():
    mod = _cat()
    citadas = {n for _, _, pr, _ in mod.catalogo() for _, n, _ in pr}
    aud = mod._audit()
    sueltas = {n for _, n in _existentes()} - citadas
    assert all(aud.REVISADOS[n][0] == "excluido" for n in sueltas), sorted(sueltas)


def test_errata_cases_are_engine_correct_and_not_engine_defects():
    mod = _cat()
    filas = {f[0]: f for f in mod.catalogo()}
    for i in mod.ERRATAS_FUENTE:
        assert filas[i][1] == "errata de la fuente (motor correcto)", (i, filas[i][1])


def test_generated_document_is_current():
    mod = _cat()
    assert mod.SALIDA.read_text(encoding="utf-8") == mod.informe(), (
        "regenerar con: python tools/signals_es_catalogue.py --write")
