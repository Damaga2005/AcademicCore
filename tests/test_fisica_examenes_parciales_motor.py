# SPDX-License-Identifier: MIT
"""Regla 11: qué tests de examen NO cuentan como «resueltos por el motor».

Análisis estático (AST) de los tests de examen de Física. Tres formas de que el test haga
parte del trabajo:

- ``sin_motor``: no llama al motor; comprueba cuentas escritas en el propio test.
- ``entrada_deducida``: pasa al motor un valor que el test ha calculado antes.
- ``salida_operada``: combina por aritmética lo que devuelve el motor (una conversión de
  unidades, con un número fijo como otro operando, no cuenta). Incluye comprobaciones de
  invariantes (R + T = 1) que no resuelven nada: hay que mirar cada caso.

Límite: es sintáctico. No detecta un número deducido a mano y escrito como literal, así que
un test fuera de la lista no queda por ello demostrado conforme.
"""

from __future__ import annotations

import ast
from pathlib import Path

TESTS = Path(__file__).parent
MARCAS = ("exam", "eafo", "upc", "problem")


def _llamada_motor(n: ast.AST) -> bool:
    return isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("calcular", "_calc")


def _nombres(n: ast.AST) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _es_numero(n: ast.AST) -> bool:
    return isinstance(n, ast.Constant) and isinstance(n.value, (int, float))


def clasificar(func: ast.FunctionDef) -> list[str]:
    llamadas = [n for n in ast.walk(func) if _llamada_motor(n)]
    if not llamadas:
        return ["sin_motor"]
    asignaciones = sorted((n for n in ast.walk(func) if isinstance(n, ast.Assign)), key=lambda n: n.lineno)
    calculados: set[str] = set()
    salidas: set[str] = set()
    for a in asignaciones:
        destinos = set().union(*(_nombres(t) for t in a.targets))
        if any(_llamada_motor(x) for x in ast.walk(a.value)) or _nombres(a.value) & salidas:
            salidas |= destinos
        elif any(isinstance(x, ast.BinOp) for x in ast.walk(a.value)) and not isinstance(a.value, ast.Dict):
            calculados |= destinos
    formas = []
    if any(_nombres(arg) & calculados for c in llamadas for arg in c.args):
        formas.append("entrada_deducida")
    if any(isinstance(b, ast.BinOp) and _nombres(b) & salidas and not _es_numero(b.left) and not _es_numero(b.right)
           for b in ast.walk(func)):
        formas.append("salida_operada")
    return formas


def _no_soportado(func: ast.FunctionDef) -> bool:
    return any(isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "xfail" for d in func.decorator_list)


def inventario(no_soportados: bool = False) -> dict[str, list[str]]:
    res = {}
    for f in sorted(TESTS.glob("test_physics_*.py")):
        if not any(m in f.name for m in MARCAS):
            continue
        for n in ast.parse(f.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_") and "auditoria" not in n.name:
                if _no_soportado(n) is not no_soportados:
                    continue
                formas = ["xfail"] if no_soportados else clasificar(n)
                if formas:
                    res[f"{f.stem.removeprefix('test_physics_')}::{n.name}"] = formas
    return res


PARCIALES: dict[str, list[str]] = {}

#: exámenes que el motor no resuelve (xfail, con el motivo en el propio test)
NO_SOPORTADOS = frozenset({
    "examenes_finales_eafo::test_final_2022_01_19_p1_3_interferometria_costera_sigma_c",
    "examenes_parciales_eafo::test_examen_2025_11_05_cuestiones_teoricas_conceptuales",
})


def test_el_catalogo_de_parciales_es_exacto():
    """Falla si aparece un test nuevo que hace el trabajo, o si uno se arregla y no se retira."""
    assert inventario() == PARCIALES


def test_los_no_soportados_estan_declarados():
    assert set(inventario(no_soportados=True)) == NO_SOPORTADOS
