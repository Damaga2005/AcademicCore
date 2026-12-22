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

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import teorema_funcion_inversa

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = ROOT / "docs/labs/MATHLAB_VALIDACION_OFICIAL.md"


def _funcion_fuente(fichero: str, nombre: str) -> ast.FunctionDef:
    arbol = ast.parse((ROOT / fichero).read_text(encoding="utf-8"))
    return next(n for n in ast.walk(arbol)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre)


def _modulos_del_motor(fichero: str) -> set[str]:
    """Nombres con los que el fichero importa módulos de MathLab."""
    arbol = ast.parse((ROOT / fichero).read_text(encoding="utf-8"))
    return {a.asname or a.name for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)
            and n.module == "academic_core.domain.circuits.mathlab" for a in n.names}


def _llama_al_motor(func: ast.FunctionDef, modulos: set[str]) -> bool:
    for nodo in ast.walk(func):
        if not isinstance(nodo, ast.Call):
            continue
        f = nodo.func
        if isinstance(f, ast.Name) and f.id in ("_calc", "calc"):
            return True
        if isinstance(f, ast.Attribute) and (f.attr == "calcular" or
                                             (isinstance(f.value, ast.Name) and
                                              f.value.id in modulos)):
            return True
    return False


@pytest.mark.parametrize("fichero,nombre", [
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2016_06_20_problema_2_tangente_curvas"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2025_05_28_problema_1_circulacion_stokes"),
    ("tests/test_mathlab_problemes_calcul_vectorial.py",
     "test_seccio6_problema12_volum_elipsoide"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2021_06_01_problema_1_inversa_local"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2023_06_12_problema_1_direccional"),
    ("tests/test_mathlab_examenes_upc.py", "test_upc_2025_05_28_problema_3_gauss_cono"),
    ("tests/test_mathlab_problemes_calcul_vectorial.py",
     "test_seccio1_problema2_corbes_de_nivell"),
    ("tests/test_mathlab_problemes_probabilitat_processos_tematics.py",
     "test_tema4_p3_convolucio_suma_uniformes_simpson"),
])
def test_el_caso_reparado_ejerce_el_motor(fichero: str, nombre: str) -> None:
    """Si alguien vuelve a escribir la respuesta a mano, esto falla."""
    assert _llama_al_motor(_funcion_fuente(fichero, nombre), _modulos_del_motor(fichero)), (fichero, nombre)


def test_el_catalogo_esta_sincronizado() -> None:
    texto = CATALOGO.read_text(encoding="utf-8")
    assert "286 passed" in texto
    assert ("19 casos en alcance: 18 resueltos por el motor y coinciden, "
            "1 parcial, 0 no soportados, 0 discrepancias") in texto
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


def test_volumen_elipsoide_contra_oficial() -> None:
    """Cuaderno Càlcul Vectorial, secció 6 P12: (4/3)*pi*a*b*c (simbólica).

    Antes se fijaban a, b, c = 2, 3, 4 (tautología) y después quedó como no
    soportado. Desde 2026-12-07 el motor integra con a, b, c declarados
    positivos y da la forma simbólica."""
    r = C.calcular(C.Peticion("multiple", {
        "calculo": "iterada", "expr": "1",
        "limites": [["z", "-c*sqrt(1-x^2/a^2-y^2/b^2)", "c*sqrt(1-x^2/a^2-y^2/b^2)"],
                    ["y", "-b*sqrt(1-x^2/a^2)", "b*sqrt(1-x^2/a^2)"], ["x", "-a", "a"]],
        "parametros": ["a", "b", "c"],
    }))
    assert str(r.exacto) == "4/3*pi*a*b*c"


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
    """UPC 20-06-2016 P2: las dos tangentes son ortogonales, angulo pi/2.
    El test transcribe las curvas y P; el motor deduce t0 y da el ángulo."""
    ang = C.calcular(C.Peticion("vectorial", {
        "calculo": "angulo_curvas",
        "curvas": [{"r": ["t/(1+t^2)", "t^2/(1+t^2)"], "t": "t"},
                   {"F": "4*y^2-4*x^2-4*y+1"}],
        "punto": {"x": "sqrt(2)/4", "y": "(sqrt(2)+2)/4"}}))
    assert abs(ang.aproximado.real - math.pi / 2) < 1e-12

def test_inversa_local_contra_oficial() -> None:
    """UPC 01-06-2021 P1: det J = -2, J^-1 = [[-1/2, 0], [0, 1]]."""
    res = teorema_funcion_inversa.teorema_funcion_inversa(["y*cos(x)", "y*sin(x)"], ("x", "y"),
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
    """UPC 28-05-2025 P3: integral 3pi/10 y flujo cónico -pi/10. El test solo
    transcribe V = {x²+y² < z², 0 < z < 1}, F y f; límites, parametrización y
    normal exterior los pone el motor."""
    campo = ["x^3", "y^3", "z^3"]
    V = ["x^2+y^2 < z^2", "0 < z < 1"]
    rf = C.calcular(C.Peticion("multiple", {"calculo": "iterada", "expr": "x^2+y^2+z^2",
                                            "region": {"desigualdades": V}}))
    assert rf.ok and abs(rf.aproximado - 3 * math.pi / 10) < 1e-12
    r = C.calcular(C.Peticion("vectorial", {"calculo": "flujo", "campo": campo,
                                            "superficie": {"frontera_de": V,
                                                           "pieza": "lateral exterior"}}))
    assert r.ok and abs(r.aproximado - (-math.pi / 10)) < 1e-12


def test_curvas_de_nivel_contra_oficial() -> None:
    """Cuaderno CV §1 P2: centro (-1,2), forma (x+1)^2+(y-2)^2-5, radio √(k+5);
    la forma canónica la produce el motor a partir de f."""
    r = C.calcular(C.Peticion("vectorial", {"calculo": "curvas_nivel",
                                            "f": "x^2+y^2+2*x-4*y"}))
    assert r.ok and r.sello.verdict == "verificado"
    for trozo in ("(x + 1)^2 + (y - 2)^2 - 5", "centro (-1, 2)", "radio = sqrt(k + 5)"):
        assert trozo in r.exacto


def test_momentos_convolucion_contra_oficial() -> None:
    """Cuadernos Temáticos Tema 4 P3: Z = X + Y, X, Y ~ U(-1/2, 1/2):
    E[Z] = 0 y Var(Z) = 1/6 (solución oficial)."""
    r = C.calcular(C.Peticion("variable_aleatoria", {
        "densidad": [["1", "-1/2", "1/2"]], "calculo": "convolucion",
        "densidad2": [["1", "-1/2", "1/2"]]}))
    assert r.ok and r.exacto["E[Z]"] == "0" and r.exacto["Var(Z)"] == "1/6"


def test_catalogo_seccion_5_fuentes_externas() -> None:
    """El recuento de la §5 coincide con el fichero que la ejecuta."""
    texto = CATALOGO.read_text(encoding="utf-8")
    assert ("56 casos en alcance: 56 resueltos por el motor y coinciden, 0 discrepancias, "
            "0 parciales, 0 no soportados; 2 excluidos") in texto
    assert "tests/test_mathlab_validacion_oficial_internacional.py" in texto
    fuente = (ROOT / "tests/test_mathlab_validacion_oficial_internacional.py").read_text(
        encoding="utf-8")
    assert fuente.count("def test_") == 36
