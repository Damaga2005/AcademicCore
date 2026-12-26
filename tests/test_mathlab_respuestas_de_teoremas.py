# SPDX-License-Identifier: MIT
"""Los teoremas de álgebra lineal dan la respuesta en el resultado; se contrastan con SymPy sobre matrices al azar con semilla fija."""

import random

import pytest

from academic_core.application.math_detect import detect
from academic_core.application.math_solver import solve
from academic_core.domain.circuits.mathlab import demuestra as D
from academic_core.errors import AcademicCoreError

sp = pytest.importorskip("sympy")


def _filas(calculo, **e):
    r = solve("lineal", {"calculo": calculo, **e})
    assert r.seal["id"] == "ok"
    return {x["label"]: x["text"] for x in r.rows}


def test_diagonalizable_en_los_reales_y_en_los_complejos_como_sympy():
    azar, vistos = random.Random(7), set()
    for i in range(60):
        n = 2 + i % 2
        M = [[azar.randint(-1, 2) for _ in range(n)] for _ in range(n)]
        S = sp.Matrix(M)
        q = sp.Poly(S.charpoly().as_expr(), S.charpoly().gen)
        q = q.quo(q.gcd(q.diff()))                          # reals_only=True no sirve: con tres raíces reales SymPy las escribe con i y dice que no
        esperado = "sí" if S.is_diagonalizable() and q.count_roots() == q.degree() else "solo ℂ" if S.is_diagonalizable() else "no"
        dicho = _filas("diagonalizacion", matriz=M)["Conclusión"]
        assert {"es diagonalizable": "sí", "es diagonalizable en ℝ": "sí", "no es diagonalizable en ℝ, pero sí en ℂ": "solo ℂ", "no es diagonalizable, ni en ℝ ni en ℂ": "no"}[dicho] == esperado, M
        vistos.add(dicho)
    assert len(vistos) == 4                                 # los cuatro casos salen


def test_la_solucion_del_sistema_y_el_polinomio():
    assert _filas("rouche_capelli", matriz=[[1, 2], [3, 4]], b=[5, 11])["Solución"] == "x = 1, y = 2"
    assert _filas("rouche_capelli", matriz=[[1, 1, 1], [0, 1, 1]], b=[2, 1])["Solución"] == "x = 1, y = 1 - λ, z = λ"
    assert "Solución" not in _filas("rouche_capelli", matriz=[[1, 1], [1, 1]], b=[1, 2])
    r = _filas("cayley_hamilton", matriz=[[1, 2], [3, 4]])
    assert r["Polinomio característico"] == "p(λ) = λ^2 - 5*λ - 2" and r["Inversa que sale de ahí"] == "[-2, 1; 3/2, -1/2]"
    r = _filas("gershgorin", matriz=[[4, 1, 0], [0, 5, 1], [2, 0, 6]])
    assert r["Círculos de Gershgorin por filas"].startswith("centro 4 y radio 1;") and r["Por columnas"].startswith("centro 4 y radio 2;")


def test_sobre_dos_elementos_no_se_habla_de_numeros_reales():
    assert "ℝ" not in _filas("diagonalizacion", matriz=[[1, 1], [1, 0]], cuerpo="GF(2)")["Conclusión"]


def test_la_pregunta_de_si_es_diagonalizable_se_contesta():
    g = detect("¿es diagonalizable [0 -1; 1 0]?")[0]
    assert solve(g.op, g.entry).rows[0]["text"] == "no es diagonalizable en ℝ, pero sí en ℂ"


def test_la_suma_por_induccion_no_se_traga_otra_formula():
    """Antes «n^2 = n^3» salía demostrada: el lado derecho no se miraba."""
    assert D.induccion("n^2", "n", 1, termino="2*n-1")["veredicto"] == "probada"
    assert D.induccion("n^2 = n*n", "n", 1, termino="2*n-1")["veredicto"] == "probada"
    for otra in ("n^2 = n^3", "n^2 = 5"):
        with pytest.raises(AcademicCoreError):
            D.induccion(otra, "n", 1, termino="2*n-1")


def test_un_codigo_solo_lleva_ceros_y_unos():
    with pytest.raises(AcademicCoreError, match="ceros y unos"):
        solve("codigos", {"calculo": "crc", "mensaje": [1, 1, 0, 1], "generador": [1, 3, 1, 1]})
