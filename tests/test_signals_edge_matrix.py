# SPDX-License-Identifier: MIT
"""Verificador de la matriz familia × dimensión de borde (SIG-GAP-04 punto 3).

Comprueba que las 22 × 9 celdas están clasificadas (prueba que existe o «no aplica» con
motivo), que ninguna tiene prueba y motivo a la vez, que el motivo genérico «sin
aleatoriedad» es cierto (ningún módulo de la familia tiene una función pública con
seed/rng) y que el documento generado está al día. No prueba el motor: eso lo hacen las
pruebas citadas.
"""
import ast
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("signals_edge_matrix", RAIZ / "tools" / "signals_edge_matrix.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_every_cell_is_classified_without_conflicts():
    m = _mod()
    mat = m.matriz()
    assert len(mat) == len(m.FAMILIAS) * len(m.DIMENSIONES) == 198
    malos = {k: v[0] for k, v in mat.items() if v[0] not in ("prueba", "no aplica")}
    assert not malos, malos
    assert all(v[1].strip() for v in mat.values() if v[0] == "no aplica")


def test_cited_tests_exist():
    m = _mod()
    existentes = m._pruebas_existentes()
    for k, (est, x) in m.matriz().items():
        if est == "prueba":
            for i in x:
                assert i in existentes, (k, i)


def test_specific_reasons_do_not_shadow_existing_tests():
    m = _mod()
    existentes = m._pruebas_existentes()
    for (fam, dim) in m.NO_APLICA:
        assert f"{m.FICHERO}::test_{fam}__{dim}" not in existentes, (fam, dim)


def test_no_randomness_reason_is_true_for_the_family_modules():
    m = _mod()
    motor = RAIZ / "src" / "academic_core" / "domain" / "signals"
    for (fam, dim), (est, motivo) in m.matriz().items():
        if dim != "semillas" or est != "no aplica":
            continue
        for nombre in m.FAMILIAS[fam][1].split(", "):
            arbol = ast.parse((motor / nombre).read_text(encoding="utf-8"))
            for n in ast.walk(arbol):
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("_"):
                    args = {a.arg for a in n.args.args + n.args.kwonlyargs}
                    assert not args & {"seed", "rng"}, (fam, nombre, n.name)


def test_family_modules_exist():
    m = _mod()
    motor = RAIZ / "src" / "academic_core" / "domain" / "signals"
    for fam, (_, mods) in m.FAMILIAS.items():
        for nombre in mods.split(", "):
            assert (motor / nombre).is_file(), (fam, nombre)


def test_generated_document_is_current():
    m = _mod()
    assert m.SALIDA.read_text(encoding="utf-8") == m.informe(), "regenerar: python tools/signals_edge_matrix.py --write"


def _hechos(modulo):
    """Imports, nombres usados y funciones definidas en un módulo del motor (AST)."""
    arbol = ast.parse((RAIZ / "src" / "academic_core" / "domain" / "signals" / modulo).read_text(encoding="utf-8"))
    imps, nombres, funcs = set(), set(), set()
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module:
            imps.add(n.module.split(".")[-1])
            nombres |= {a.name for a in n.names}
        elif isinstance(n, ast.Import):
            imps |= {a.name.split(".")[-1] for a in n.names}
        elif isinstance(n, ast.FunctionDef):
            funcs.add(n.name)
        elif isinstance(n, ast.Name):
            nombres.add(n.id)
        elif isinstance(n, ast.Attribute):
            nombres.add(n.attr)
    return imps, nombres, funcs


def test_generic_not_applicable_reasons_hold_in_the_code():
    """Los motivos genéricos (2026-12-20, 3.ª pasada) se comprueban en el código de los
    módulos de la familia, no solo se afirman:
    - «ventana»: ningún módulo importa windows/fir_window_template/welch/stft ni usa
      get_window_samples/WindowKind;
    - «ber_baja»: ninguna función se llama *ber*/*ser*/*bit_error*/*error_probability* y
      no se usa erfc ni q_function;
    - «cuantizacion»: ningún módulo importa quantize/fixed_point_dsp/audio_dither.
    Es una comprobación sintáctica: un cálculo equivalente con otros nombres no se vería."""
    import re
    m = _mod()
    reglas = {
        "ventana": lambda i, n, f: (i & {"windows", "fir_window_template", "welch", "stft"})
        | (n & {"get_window_samples", "WindowKind"}),
        "ber_baja": lambda i, n, f: {x for x in f if re.search(r"(^|_)(ber|ser|bit_error|error_probability)(_|$)", x)}
        | (n & {"erfc", "q_function"}),
        "cuantizacion": lambda i, n, f: i & {"quantize", "fixed_point_dsp", "audio_dither"},
    }
    comprobadas = 0
    for (fam, dim), (est, motivo) in m.matriz().items():
        if est != "no aplica" or dim not in reglas or motivo != m.GENERICOS.get(dim):
            continue
        for nombre in m.FAMILIAS[fam][1].split(", "):
            hallado = reglas[dim](*_hechos(nombre))
            assert not hallado, (fam, dim, nombre, sorted(hallado))
        comprobadas += 1
    assert comprobadas >= 40
