# SPDX-License-Identifier: MIT
"""Pruebas unitarias para el Transpilador y Evaluador de MATLAB/Octave (§17)."""

import pytest
from academic_core.domain.engineering.mathlab import matlab_compat as MC
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.calculators import C


def test_transpilar_matrices_y_vectores():
    # Matriz con espacios y punto y coma
    m1 = MC.transpilar_matlab("[1 2 3; 4 5 6]")
    assert m1 == "[[1, 2, 3], [4, 5, 6]]"

    # Matriz con comas y punto y coma
    m2 = MC.transpilar_matlab("[1, 2; 3, 4]")
    assert m2 == "[[1, 2], [3, 4]]"

    # Vector fila simple
    v1 = MC.transpilar_matlab("[1 2 3]")
    assert v1 == "[1, 2, 3]"


def test_transpilar_operadores_element_wise_y_comentarios():
    codigo = "% comentario\nx .* y + z .^ 2 ./ w;"
    trans = MC.transpilar_matlab(codigo)
    assert "%" not in trans
    assert ".*" not in trans
    assert ".^" not in trans
    assert "./" not in trans
    assert "x * y + z ^ 2 / w" in trans


def test_transpilar_rangos():
    r1 = MC.transpilar_matlab("1:5")
    assert r1 == "[1, 2, 3, 4, 5]"

    r2 = MC.transpilar_matlab("1:2:7")
    assert r2 == "[1, 3, 5, 7]"


def test_evaluar_matlab_algebra_lineal():
    # Determinante
    res_det = MC.evaluar_matlab("det([1 2; 3 4])")
    assert res_det.sello.verdict == V.VERIFIED
    assert float(res_det.resultado) == -2.0

    # Inversa
    res_inv = MC.evaluar_matlab("inv([1 2; 3 4])")
    assert res_inv.sello.verdict == V.VERIFIED
    # Inversa de [[1, 2], [3, 4]] es [[-2, 1], [1.5, -0.5]]
    assert abs(res_inv.resultado[0][0] - (-2.0)) < 1e-9
    assert abs(res_inv.resultado[0][1] - 1.0) < 1e-9

    # Rango
    res_rank = MC.evaluar_matlab("rank([1 2; 2 4])")
    assert res_rank.resultado == 1

    # Traza
    res_tr = MC.evaluar_matlab("trace([1 2; 3 4])")
    assert float(res_tr.resultado) == 5.0


def test_evaluar_matlab_calculo_simbolico():
    res_diff = MC.evaluar_matlab("diff(x^3 + sin(x), x)")
    assert res_diff.sello.verdict == V.VERIFIED
    assert "3 * x ^ 2 + cos(x)" in res_diff.resultado or "cos(x)" in res_diff.resultado


def test_calculadora_matlab_dispatch():
    res1 = C.calcular(C.Peticion(operacion="matlab", entrada={"codigo": "det([1 2; 3 4])"}))
    assert res1.sello.verdict == V.VERIFIED
    assert "-2" in res1.exacto

    res2 = C.calcular(C.Peticion(operacion="matlab", entrada={"codigo": "diff(x^2, x)"}))
    assert res2.sello.verdict == V.VERIFIED
    assert "2·x" in res2.exacto or "2 * x" in res2.exacto or "2x" in res2.exacto


def test_evaluar_matlab_no_ejecuta_codigo_arbitrario(capsys):
    # antes se evaluaba con eval(): print(...) llegaba a ejecutarse
    for codigo in ("print(chr(80))", "det(print(chr(80)))", "__import__(chr(111))"):
        with pytest.raises(Exception) as exc:
            MC.evaluar_matlab(codigo)
        assert "BAD_INPUT" in str(exc.value)
    assert capsys.readouterr().out == ""


def test_evaluar_matlab_usa_variables_del_contexto():
    r = MC.evaluar_matlab("det(A)", {"A": [[1, 2], [3, 4]]})
    assert r.resultado == -2
