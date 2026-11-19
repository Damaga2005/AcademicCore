# SPDX-License-Identifier: MIT
"""Regresión del catálogo de validación oficial de MathLab (regla 11).

Creado el 2026-11-19 tras encontrar tres tests de exámenes UPC que comparaban
una cifra escrita a mano contra sí misma sin llamar al motor. Dos cosas quedan
fijadas aquí: que esos casos ejercitan el motor, y que el catálogo canónico
sigue describiendo el recuento medido.
"""

from __future__ import annotations

import ast
import math
from pathlib import Path

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import diferencial as DF
from academic_core.domain.circuits.mathlab import mvexpr as mx

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = ROOT / "docs/labs/MATHLAB_VALIDACION_OFICIAL.md"


def _funcion_fuente(fichero: str, nombre: str) -> ast.FunctionDef:
    arbol = ast.parse((ROOT / fichero).read_text(encoding="utf-8"))
    return next(n for n in ast.walk(arbol)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre)


def _llama_al_motor(func: ast.FunctionDef) -> bool:
    for nodo in ast.walk(func):
        if not isinstance(nodo, ast.Call):
            continue
        f = nodo.func
        if isinstance(f, ast.Name) and f.id in ("_calc", "calc"):
            return True
        if isinstance(f, ast.Attribute) and (f.attr == "calcular" or
                                             (isinstance(f.value, ast.Name) and f.value.id == "DF")):
            return True
    return False


@pytest.mark.parametrize("fichero,nombre", [
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2016_06_20_problema_2_tangente_curvas"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2025_05_28_problema_1_circulacion_stokes"),
    ("tests/test_mathlab_problemes_calcul_vectorial.py",
     "test_seccio6_problema12_volum_elipsoide_canvi_variables"),
])
def test_el_caso_reparado_ejerce_el_motor(fichero: str, nombre: str) -> None:
    """Si alguien vuelve a escribir la respuesta a mano, esto falla."""
    assert _llama_al_motor(_funcion_fuente(fichero, nombre)), (fichero, nombre)


def test_el_catalogo_esta_sincronizado() -> None:
    texto = CATALOGO.read_text(encoding="utf-8")
    assert "286 passed" in texto
    assert "10 casos en alcance, 10 coinciden" in texto
    assert texto.count("(reparado)") >= 3
    gate = (ROOT / "docs/gates/GATE-MATH-LAB-CERTIFICATION.md").read_text(encoding="utf-8")
    catalogo = (ROOT / "docs/labs/COVERAGE_CATALOG.md").read_text(encoding="utf-8")
    assert "MATHLAB_VALIDACION_OFICIAL.md" in gate
    assert "286 pruebas en 11 ficheros" in gate
    assert "15 pruebas" in catalogo


def test_circulacion_stokes_contra_oficial() -> None:
    """UPC 28-05-2025 P1: la solución oficial da -pi."""
    superficie = {"r": ["u", "v", "u^2 - v^2"], "u": "u", "v": "v",
                  "limites": [["u", -1, 1], ["v", "-sqrt(1-u^2)", "sqrt(1-u^2)"]]}
    r = C.calcular(C.Peticion("vectorial", {"calculo": "stokes",
                                            "campo": ["y", "z", "x"],
                                            "superficie": superficie}))
    assert r.ok
    assert abs(r.aproximado - (-math.pi)) < 1e-12


def test_volumen_elipsoide_contra_oficial() -> None:
    """Cuaderno Càlcul Vectorial, secció 6 P12: (4/3)*pi*a*b*c."""
    a, b, c = 2.0, 3.0, 4.0
    r = C.calcular(C.Peticion("multiple", {
        "calculo": "iterada", "expr": f"{a * b * c}*r^2*sin(phi)",
        "limites": [["r", 0, 1], ["phi", 0, "pi"], ["theta", 0, "2*pi"]],
    }))
    assert r.ok
    assert abs(r.aproximado - (4 / 3) * math.pi * a * b * c) < 1e-9


def test_angulo_tangentes_contra_oficial() -> None:
    """UPC 20-06-2016 P2: las dos tangentes son ortogonales, angulo pi/2."""
    t1 = DF.recta_tangente(["t/(1+t^2)", "t^2/(1+t^2)"], "t", "1+sqrt(2)")
    t2 = DF.tangente_interseccion("4*y^2-4*x^2-4*y+1", "z",
                                  {"x": "sqrt(2)/4", "y": "(2+sqrt(2))/4", "z": 0})
    assert t1.regular and t2.regular
    u = [float(mx.valor_real(mx.parse(str(v)), {})) for v in t1.vector]
    v = [float(mx.valor_real(mx.parse(str(w)), {})) for w in t2.vector]
    producto = sum(x * y for x, y in zip(u, v))
    normas = math.sqrt(sum(x * x for x in u)) * math.sqrt(sum(y * y for y in v))
    assert abs(math.acos(max(-1.0, min(1.0, producto / normas))) - math.pi / 2) < 1e-12
