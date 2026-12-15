# SPDX-License-Identifier: MIT
"""Rango paramétrico por menores (§4, M-05).

El oráculo de estas pruebas es INDEPENDIENTE del motor: se calcula el rango con
un Gauss propio sobre ℚ en muchos valores de t y se compara con la estructura
devuelta por ``rango_parametrico``. No se reutiliza la interpolación de menores
del motor para construir el valor esperado.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import espacios_bases
from academic_core.domain.circuits.mathlab import espacios_discusion


def test_calculadora_rango_parametrico():
    r = C.calcular(C.Peticion("espacios", {
        "calculo": "rango_parametrico",
        "matriz": [["a", "1"], ["1", "1"]],
        "parametro": "a",
    }))
    assert r.ok
    assert C.validar_forma(r) == []
    assert "rango genérico 2" in r.exacto
    assert "a = 1" in r.exacto


# ---------------------------------------------------------------------------
# oráculo independiente: Gauss exacto propio, sin tocar el motor
# ---------------------------------------------------------------------------


def _gauss_rank(M) -> int:
    A = [[Fraction(x) for x in fila] for fila in M]
    if not A:
        return 0
    m, n = len(A), len(A[0])
    r = 0
    for c in range(n):
        piv = next((i for i in range(r, m) if A[i][c] != 0), None)
        if piv is None:
            continue
        A[r], A[piv] = A[piv], A[r]
        pv = A[r][c]
        A[r] = [x / pv for x in A[r]]
        for i in range(m):
            if i != r and A[i][c] != 0:
                f = A[i][c]
                A[i] = [a - f * b for a, b in zip(A[i], A[r])]
        r += 1
        if r == m:
            break
    return r


_MUESTREO = [-6, -3, -2, -1, 0, 1, 2, 3, 5, 7, 11]


def _oracle(M, res, ts=_MUESTREO):
    """Para cada t, el rango del oráculo debe igualar ``res.rango_para(t)``."""
    for t in ts:
        ft = Fraction(t)
        esperado = _gauss_rank(M(ft))
        obtenido = res.rango_para(ft)
        assert obtenido == esperado, f"t={ft}: oráculo {esperado}, motor {obtenido}"


def _resultado(res):
    """Resultado de calculadora con la estructura devuelta, para validar_forma."""
    from academic_core.domain.circuits.mathlab import contrato as C
    from academic_core.domain.circuits.mathlab import verify as V
    from academic_core.domain.circuits.mathlab.trace import Trace

    traza = Trace()
    traza.regla("test.rango_param", f"rango genérico {res.rango_generico}",
                why="por menores interpolados")
    traza.verificacion("test.rango_param_ok", "concuerda con el oráculo")
    return C.Resultado("rango_parametrico", exacto=res.como_dict(), traza=traza,
                       sello=V.Seal(V.VERIFIED, "menores y Gauss exacto",
                                    "oráculo de Gauss en puntos muestreados"))


# ---------------------------------------------------------------------------
# casos
# ---------------------------------------------------------------------------


def test_fila_proporcional_para_todo_t():
    """Menor 2×2 idénticamente nulo: rango genérico 1, sin excepciones."""
    M = lambda t: [[t, 1], [2 * t, 2]]
    res = espacios_discusion.rango_parametrico([["t", "1"], ["2*t", "2"]], "t")
    assert res.rango_generico == 1
    assert res.puntos_excepcionales == ()
    assert res.rango_en == {}
    _oracle(M, res)


def test_cae_solo_en_cero():
    M = lambda t: [[t, 0], [0, 1]]
    res = espacios_discusion.rango_parametrico([["t", "0"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 1)]
    assert res.rango_en == {Fraction(0): 1}
    _oracle(M, res)


def test_cae_solo_en_uno():
    M = lambda t: [[t - 1, 0], [0, 1]]
    res = espacios_discusion.rango_parametrico([["t-1", "0"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(1), 1)]
    _oracle(M, res)


def test_cae_en_dos_puntos():
    M = lambda t: [[(t - 1) * (t - 2), 0], [0, 1]]
    res = espacios_discusion.rango_parametrico([["(t-1)*(t-2)", "0"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [
        (Fraction(1), 1), (Fraction(2), 1)]
    assert res.rango_en == {Fraction(1): 1, Fraction(2): 1}
    _oracle(M, res)


def test_cae_dos_unidades_en_un_punto():
    """En t=0 caen dos a la vez: el rango baja de 3 a 1, no solo a 2."""
    M = lambda t: [[t, 0, 0], [0, t, 0], [0, 0, 1]]
    res = espacios_discusion.rango_parametrico([["t", "0", "0"], ["0", "t", "0"],
                                ["0", "0", "1"]], "t")
    assert res.rango_generico == 3
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 1)]
    _oracle(M, res)


def test_rango_maximo_sin_excepciones():
    """El determinante es constante no nula: rango máximo para todo t."""
    M = lambda t: [[1, t], [0, 1]]
    res = espacios_discusion.rango_parametrico([["1", "t"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert res.puntos_excepcionales == ()
    _oracle(M, res)


def _rango_flotante(M, tol=1e-9) -> int:
    """Oráculo independiente: Gauss en coma flotante compleja con pivote máximo."""
    A = [[complex(x) for x in f] for f in M]
    rango, fila = 0, 0
    for c in range(len(A[0])):
        piv = max(range(fila, len(A)), key=lambda i: abs(A[i][c]), default=None)
        if piv is None or abs(A[piv][c]) <= tol:
            continue
        A[fila], A[piv] = A[piv], A[fila]
        for i in range(len(A)):
            if i != fila:
                k = A[i][c] / A[fila][c]
                A[i] = [A[i][j] - k * A[fila][j] for j in range(len(A[0]))]
        fila += 1
        rango += 1
        if fila == len(A):
            break
    return rango


def test_raiz_irracional_ya_se_certifica():
    """Antes fallaba cerrado (gcd = t²−2). Desde el 2026-12-07 el rango se calcula
    en ℚ[x]/(t²−2); el oráculo evalúa la matriz en ±√2 en coma flotante."""
    res = espacios_discusion.rango_parametrico([["t^2-2", "0"], ["0", "1"]], "t")
    (f,) = res.factores_algebraicos
    assert f.rango == 1 and f.excepcional and f.reales and f.texto == "t = ±√2"
    for z in (2 ** 0.5, -(2 ** 0.5)):
        assert _rango_flotante([[z * z - 2, 0], [0, 1]]) == 1
    assert sorted(round(z.real, 12) for z in f.raices) == [round(-(2 ** 0.5), 12),
                                                           round(2 ** 0.5, 12)]


def test_raices_complejas_segun_cuerpo():
    """det = a²+1: sin raíces reales -> no excepcional sobre ℝ; sobre ℂ, rango 1 en ±j."""
    M = [["a", "1"], ["-1", "a"]]
    real = espacios_discusion.rango_parametrico(M, "a")
    (f,) = real.factores_algebraicos
    assert not f.reales and not f.excepcional and f.rango == 1
    compleja = espacios_discusion.rango_parametrico(M, "a", cuerpo="C")
    (g,) = compleja.factores_algebraicos
    assert g.excepcional and g.texto == "a = ±j"
    for z in (1j, -1j):
        assert _rango_flotante([[z, 1], [-1, z]]) == 1


def test_factor_cubico_irracional_y_mixto():
    """a(a²−2) en una tridiagonal 3×3 y a³−2 (grado 3 sin raíz racional)."""
    res = espacios_discusion.rango_parametrico([["a", "1", "0"], ["1", "a", "1"], ["0", "1", "a"]], "a")
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 2)]
    (f,) = res.factores_algebraicos
    assert f.rango == 2
    for z in (2 ** 0.5, -(2 ** 0.5)):
        assert _rango_flotante([[z, 1, 0], [1, z, 1], [0, 1, z]]) == 2
    cub = espacios_discusion.rango_parametrico([["a^3-2", "0"], ["0", "1"]], "a")
    (h,) = cub.factores_algebraicos
    assert h.rango == 1 and h.reales
    z = 2 ** (1 / 3)
    assert _rango_flotante([[z ** 3 - 2, 0], [0, 1]]) == 1


def test_factor_irracional_de_grado_cuatro_falla_cerrado():
    """a⁴−2: no se certifica la irreducibilidad -> UNSUPPORTED, no inventa rango."""
    with pytest.raises(Exception, match="grado 4"):
        espacios_discusion.rango_parametrico([["a^4-2", "0"], ["0", "1"]], "a")


def test_mas_de_un_parametro_falla_cerrado():
    with pytest.raises(Exception, match="parámetro"):
        espacios_discusion.rango_parametrico([["a", "b"], ["1", "1"]], "a")


def test_regresion_no_parametrica():
    """El camino ordinario (sin parámetro) sigue intacto."""
    M = [[1, 2], [2, 4]]
    assert espacios_bases.rango_de(M) == 1                       # rango ordinario sin cambios
    res = espacios_discusion.rango_parametrico(M, "t")
    assert res.rango_generico == 1
    assert res.puntos_excepcionales == ()
    assert _gauss_rank(M) == res.rango_generico


def test_matriz_rectangular():
    """2×3: el rango genérico es 2 y cae a 1 en t=0."""
    M = lambda t: [[t, 1, 0], [0, 1, t]]
    res = espacios_discusion.rango_parametrico([["t", "1", "0"], ["0", "1", "t"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 1)]
    _oracle(M, res)


def test_matriz_uno_por_uno():
    """1×1: en t=0 el rango es 0."""
    M = lambda t: [[t]]
    res = espacios_discusion.rango_parametrico([["t"]], "t")
    assert res.rango_generico == 1
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 0)]
    _oracle(M, res)


def test_entradas_de_grado_dos():
    """Interpolación de grado alto: det = t², excepción en t=0."""
    M = lambda t: [[t * t, 1], [0, 1]]
    res = espacios_discusion.rango_parametrico([["t^2", "1"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [(Fraction(0), 1)]
    _oracle(M, res)


def test_punto_excepcional_racional_no_entero():
    """La excepción puede tener denominador: t = −1/2."""
    M = lambda t: [[2 * t + 1, 0], [0, 1]]
    res = espacios_discusion.rango_parametrico([["2*t+1", "0"], ["0", "1"]], "t")
    assert res.rango_generico == 2
    assert [(p.valor, p.rango) for p in res.puntos_excepcionales] == [
        (Fraction(-1, 2), 1)]
    _oracle(M, res)


def test_estructura_y_rango_para():
    """La estructura declarada expone los campos pedidos y el acceso por punto."""
    res = espacios_discusion.rango_parametrico([["t", "0"], ["0", "1"]], "t")
    assert res.parametro == "t"
    assert res.rango_generico == 2
    assert all(p.parametro == "t" and isinstance(p.valor, Fraction)
               and isinstance(p.rango, int) for p in res.puntos_excepcionales)
    assert res.rango_para(Fraction(0)) == 1           # excepcional
    assert res.rango_para(Fraction(5)) == 2           # genérico
    d = res.como_dict()
    assert set(d) == {"parametro", "rango_generico", "puntos_excepcionales", "rango_en",
                      "factores_algebraicos"}
    assert d["rango_en"] == {Fraction(0): 1}


def test_traza_nombra_menores_y_lugar_excepcional():
    from academic_core.domain.circuits.mathlab.trace import Trace

    traza = Trace()
    espacios_discusion.rango_parametrico([["(t-1)*(t-2)", "0"], ["0", "1"]], "t", traza)
    texto = traza.render()
    assert "menores 2×2" in texto
    assert "rango genérico" in texto
    assert "gcd de los menores" in texto
    assert "raíces: 1, 2" in texto
    assert "DISCREPANT" not in texto


@pytest.mark.parametrize("matriz", [
    [["t", "0"], ["0", "1"]],
    [["(t-1)*(t-2)", "0"], ["0", "1"]],
    [["1", "t"], ["0", "1"]],
    [["t", "1", "0"], ["0", "1", "t"]],
    [[1, 2], [2, 4]],
])
def test_forma_contrato_calculadora(matriz):
    """La estructura pasa el contrato §5.9 de una calculadora (validar_forma)."""
    from academic_core.domain.circuits.mathlab import contrato as C

    res = espacios_discusion.rango_parametrico(matriz, "t")
    assert C.validar_forma(_resultado(res)) == []
