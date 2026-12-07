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

from academic_core.domain.circuits.mathlab import algebra as AL
from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import diferencial as DF
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import teoremas_calculo as TC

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
                                             (isinstance(f.value, ast.Name) and
                                              f.value.id in ("DF", "TC", "AL", "MV", "VE"))):
            return True
    return False


@pytest.mark.parametrize("fichero,nombre", [
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2016_06_20_problema_2_tangente_curvas"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2025_05_28_problema_1_circulacion_stokes"),
    ("tests/test_mathlab_problemes_calcul_vectorial.py",
     "test_seccio6_problema12_volum_elipsoide_no_suportat"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2021_06_01_problema_1_inversa_local"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2023_06_12_problema_1_direccional"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2025_05_28_problema_3_gauss_cono"),
    ("tests/test_mathlab_problemes_calcul_vectorial.py",
     "test_seccio1_problema2_corbes_de_nivell"),
])
def test_el_caso_reparado_ejerce_el_motor(fichero: str, nombre: str) -> None:
    """Si alguien vuelve a escribir la respuesta a mano, esto falla."""
    assert _llama_al_motor(_funcion_fuente(fichero, nombre)), (fichero, nombre)


def test_el_catalogo_esta_sincronizado() -> None:
    texto = CATALOGO.read_text(encoding="utf-8")
    assert "286 passed" in texto
    assert ("19 casos en alcance: 13 resueltos por el motor y coinciden, "
            "5 parciales, 1 no soportado, 0 discrepancias") in texto
    assert texto.count("(reparado)") >= 7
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


def test_volumen_elipsoide_no_soportado() -> None:
    """Cuaderno Càlcul Vectorial, secció 6 P12: (4/3)*pi*a*b*c (simbólica).

    NO SOPORTADO (auditoría 2026-12-07): antes se fijaban a, b, c = 2, 3, 4 y
    se escribía el jacobiano a mano. El motor no integra con parámetros
    simbólicos y lo dice; no se cuenta como resuelto."""
    from academic_core.errors import ValidationError

    with pytest.raises(ValidationError, match="variables sin integrar"):
        C.calcular(C.Peticion("multiple", {
            "calculo": "iterada", "expr": "1",
            "limites": [["z", "-c*sqrt(1-x^2/a^2-y^2/b^2)", "c*sqrt(1-x^2/a^2-y^2/b^2)"],
                        ["y", "-b*sqrt(1-x^2/a^2)", "b*sqrt(1-x^2/a^2)"], ["x", "-a", "a"]],
        }))


def test_svd_valores_singulares_contra_oficial() -> None:
    """UPC Álgebra, exámenes 12/01/2021 P4c y 09/01/2023 P4c (regla 11).

    Solución oficial impresa en `tests/test_mathlab_algebra_certificacion_upc.py`:
    σ = (2, 2, 1) con rango 3 para la primera matriz; σ = (√5, 2) con rango 2
    para la segunda. Se comprueba el valor que DEVUELVE el motor por su entrada
    pública; los vectores U,V no tienen respuesta oficial impresa (solo identidades
    internas), así que no se cuentan como validados oficialmente.
    """
    casos = [
        ([[1, 1, -1], [1, 1, 1], [-1, 1, 1], [0, 0, 0]], "2, 2, 1", 3),
        ([[2, 0], [0, 2], [1, 0]], "sqrt(5), 2", 2),
    ]
    for matriz, sigma_oficial, rango_oficial in casos:
        r = C.calcular(C.Peticion("algebra", {"calculo": "svd", "matriz": matriz}))
        assert r.ok
        assert C.validar_forma(r) == []
        assert f"Σ = diag({sigma_oficial})" in r.exacto, (sigma_oficial, r.exacto)
        assert f"rango {rango_oficial}" in r.exacto, (rango_oficial, r.exacto)


def test_angulo_tangentes_contra_oficial() -> None:
    """UPC 20-06-2016 P2: las dos tangentes son ortogonales, angulo pi/2."""
    t1 = DF.recta_tangente(["t/(1+t^2)", "t^2/(1+t^2)"], "t", "1+sqrt(2)")
    t2 = DF.tangente_interseccion("4*y^2-4*x^2-4*y+1", "z",
                                  {"x": "sqrt(2)/4", "y": "(2+sqrt(2))/4", "z": 0})
    assert t1.regular and t2.regular
    # el ángulo lo calcula el motor; sigue PARCIAL porque t0 = 1+√2 lo deduce el test
    u = [mx.text(c) if isinstance(c, mx.Expr) else str(c) for c in t1.vector][:2]
    v = [mx.text(c) if isinstance(c, mx.Expr) else str(c) for c in t2.vector][:2]
    ang = C.calcular(C.Peticion("vectores", {"calculo": "angulo", "u": u, "v": v}))
    assert abs(ang.aproximado.real - math.pi / 2) < 1e-12


def test_inversa_local_contra_oficial() -> None:
    """UPC 01-06-2021 P1: det J = -2, J^-1 = [[-1/2, 0], [0, 1]]."""
    res = TC.teorema_funcion_inversa(["y*cos(x)", "y*sin(x)"], ("x", "y"),
                                     {"x": math.pi / 2, "y": 2.0})
    assert res.datos["determinante_jacobiano"] == -2.0
    for fila, esperada in zip(res.datos["jacobiano_inverso"], [[-0.5, 0.0], [0.0, 1.0]]):
        for valor, cifra in zip(fila, esperada):
            assert abs(valor - cifra) < 1e-12


def test_direccional_contra_oficial() -> None:
    """UPC 12-06-2023 P1: D_v f(1,0) = sqrt(2)/4 (f no es diferenciable)."""
    r = C.calcular(C.Peticion("multivar", {
        "calculo": "direccional", "expr": "(x-1)^3*y^2/((x-1)^4+y^4)",
        "vars": ["x", "y"], "punto": {"x": 1, "y": 0},
        "direccion": ["1/sqrt(2)", "1/sqrt(2)"]}))
    assert r.ok and str(r.exacto) == "sqrt(2)/4"


def test_gauss_cono_contra_oficial() -> None:
    """UPC 28-05-2025 P3: integral 3pi/10 y flujo cónico -pi/10."""
    campo = ["x^3", "y^3", "z^3"]
    limites = [["r", 0, "z"], ["t", 0, "2*pi"], ["z", 0, 1]]
    rf = C.calcular(C.Peticion("multiple", {"calculo": "coordenadas",
                                            "expr": "x^2+y^2+z^2",
                                            "sistema": "cilindricas",
                                            "limites": limites}))
    assert abs(rf.aproximado - 3 * math.pi / 10) < 1e-12
    cono = {"r": ["u*cos(v)", "u*sin(v)", "u"], "u": "u", "v": "v",
            "limites": [["u", 0, 1], ["v", 0, "2*pi"]], "orientacion": -1}
    r = C.calcular(C.Peticion("vectorial", {"calculo": "flujo", "campo": campo,
                                            "superficie": cono}))
    assert r.ok and abs(r.aproximado - (-math.pi / 10)) < 1e-12


def test_curvas_de_nivel_contra_oficial() -> None:
    """Cuaderno CV §1 P2: centro (-1,2) y forma (x+1)^2+(y-2)^2-5."""
    cir = AL.clasificar_conica(1, 0, 1, 1, -2, 0)
    assert cir.tipo == "elipse" and [int(c) for c in cir.centro] == [-1, 2]
    igual = C.calcular(C.Peticion("igualdad", {
        "a": "(x+1)^2+(y-2)^2-5", "b": "x^2+y^2+2*x-4*y"}))
    assert igual.ok and igual.exacto is True
