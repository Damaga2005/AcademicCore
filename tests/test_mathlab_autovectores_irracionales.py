# SPDX-License-Identifier: MIT
"""ML-3 (2026-11-19): autovectores exactos sobre extensiones cuadráticas.

Cobertura de este fichero:

- el caso nominal ``[[2,1],[1,1]]`` (espectro (3±√5)/2), con la identidad
  A·P = P·D comprobada en el test con aritmética propia de pares (a,b) que
  representa a + b·√d —implementación independiente de ``algebraico.Elem``—;
- un 3×3 con espectro mixto (un racional y un par cuadrático), un simétrico,
  un autovalor irracional repetido y un caso con dos extensiones distintas;
- regresión del espectro racional por la interfaz de la calculadora;
- fallo cerrado (UnsupportedError / ValidationError) para espectro de grado
  superior, bicuadrático, complejo y matriz no cuadrada: nunca se sustituye
  un autovector exacto por uno numérico.

Oráculo independiente: los valores numéricos se contrastan con NumPy (cuando
está disponible) y con el cálculo a mano de las raíces del característico, y
la identidad exacta A·P = P·D se comprueba con la aritmética de pares escrita
aquí, que no reutiliza ``Torre``/``Elem`` del motor.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

try:
    import numpy as np
except ImportError:  # el oráculo exacto basta; NumPy es solo una segunda vía
    np = None


# ---------------------------------------------------------------------------
# oráculo independiente: pares (a, b) con a + b·√d
# ---------------------------------------------------------------------------

def _coord(v):
    """Fraction o mx.Expr → (a, b, d) con v = a + b·√d; d=None si es racional.

    Parser escrito aquí, distinto del del motor: reconoce Add/Sub/Neg/Mul/Root/Num
    y nada más. Una forma de Cardano o un radical anidado no encaja y revienta.
    """
    if isinstance(v, Fraction):
        return (v, Fraction(0), None)
    if isinstance(v, mx.Num):
        return (v.value, Fraction(0), None)
    if isinstance(v, mx.Neg):
        a, b, d = _coord(v.arg)
        return (-a, -b, d)
    if isinstance(v, mx.Root) and v.degree == 2:
        a, b, d = _coord(v.radicand)
        assert b == 0 and d is None
        return (Fraction(0), Fraction(1), int(a))
    if isinstance(v, mx.Mul):
        l, r = _coord(v.left), _coord(v.right)
        if l[2] is None and l[1] == 0:
            return (l[0] * r[0], l[0] * r[1], r[2])
        if r[2] is None and r[1] == 0:
            return (r[0] * l[0], r[0] * l[1], l[2])
    if isinstance(v, (mx.Add, mx.Sub)):
        l, r = _coord(v.left), _coord(v.right)
        if isinstance(v, mx.Sub):
            r = (-r[0], -r[1], r[2])
        assert l[2] is None and l[1] == 0
        return (l[0] + r[0], r[1], r[2])
    raise AssertionError(f"expresión fuera del oráculo: {v!r}")


def _en(x, d):
    """Re-etiqueta una coordenada racional al cuerpo d de su columna."""
    if x[2] is None:
        return (x[0], Fraction(0), d)
    assert x[2] == d, (x, d)
    return x


def _suma(x, y):
    assert x[2] == y[2]
    return (x[0] + y[0], x[1] + y[1], x[2])


def _mul(x, y):
    d = x[2]
    assert d == y[2]
    return (x[0] * y[0] + x[1] * y[1] * d, x[0] * y[1] + x[1] * y[0], d)


def _verifica_identidad(A, P, D):
    """A·P = P·D exacto, columna a columna, con aritmética de pares propia."""
    n = len(A)
    assert len(P) == n and len(D) == n
    for j in range(n):
        lam0 = _coord(D[j])
        d = lam0[2] if lam0[2] is not None else 1
        lam = _en(lam0, d)
        col = [_en(_coord(P[i][j]), d) for i in range(n)]
        for i in range(n):
            acc = (Fraction(0), Fraction(0), d)
            for k in range(n):
                acc = _suma(acc, _mul((Fraction(A[i][k]), Fraction(0), d), col[k]))
            assert acc == _mul(lam, col[i]), (i, j, acc, _mul(lam, col[i]))


def _flot(v):
    """Valor numérico de un Fraction o de un mx.Expr exacto."""
    return float(v) if isinstance(v, Fraction) else float(mx.valor_real(v, {}))


def _numeros(A, P, D):
    """A·P = P·D en coma flotante y los λ de D contra el característico a mano."""
    n = len(A)
    for j in range(n):
        lamv = _flot(D[j])
        col = [_flot(P[i][j]) for i in range(n)]
        for i in range(n):
            izq = sum(float(A[i][k]) * col[k] for k in range(n))
            assert abs(izq - lamv * col[i]) < 1e-9, (i, j, izq, lamv * col[i])
    if np is not None:
        esperados = sorted(np.linalg.eigvals(np.array(A, float)).real)
        obtenidos = sorted(_flot(v) for v in D)
        assert len(esperados) == len(obtenidos)
        for e, o in zip(esperados, obtenidos):
            assert abs(e - o) < 1e-9, (e, o)


def _calc(matriz, calculo="diagonalizar"):
    from academic_core.domain.circuits.mathlab import calcular

    return calcular(C.Peticion("algebra", {"calculo": calculo, "matriz": matriz}))


NOMBRE = [[Fraction(2), Fraction(1)], [Fraction(1), Fraction(1)]]


# ---------------------------------------------------------------------------
# caso nominal
# ---------------------------------------------------------------------------

def test_nombre_2x2_forma_del_resultado():
    P, D = AL.diagonalizar(NOMBRE)
    assert len(P) == 2 and all(len(f) == 2 for f in P)
    assert len(D) == 2 and all(isinstance(v, mx.Expr) for v in D)
    # (3 ± √5)/2, calculado a mano del característico λ² − 3λ + 1
    flot = sorted(float(mx.valor_real(v, {})) for v in D)
    assert abs(flot[0] - (3 - 5 ** 0.5) / 2) < 1e-12
    assert abs(flot[1] - (3 + 5 ** 0.5) / 2) < 1e-12


def test_nombre_2x2_identidad_exacta():
    P, D = AL.diagonalizar(NOMBRE)
    _verifica_identidad(NOMBRE, P, D)
    # los vectores devueltos son exactamente ((1∓√5)/2, 1), dados a mano
    coord = [[_coord(P[i][j]) for j in range(2)] for i in range(2)]
    assert coord[1] == [(Fraction(1), Fraction(0), None)] * 2
    assert coord[0][0][2] == 5 and coord[0][1][2] == 5


def test_nombre_2x2_identidad_numerica_y_numpy():
    P, D = AL.diagonalizar(NOMBRE)
    _numeros(NOMBRE, P, D)


def test_nombre_2x2_traza_nombra_la_extension():
    traza = AL.Trace()
    AL.diagonalizar(NOMBRE, traza)
    assert any(p.rule == "algebra.extension_cuadratica" for p in traza.steps)
    assert any("ℚ(√5)" in p.label for p in traza.steps)
    assert any(p.rule == "algebra.diag_sub" for p in traza.steps)


def test_nombre_2x2_por_calculadora():
    r = _calc(NOMBRE)
    assert C.validar_forma(r) == []
    assert r.sello.verdict == "verificado"
    assert any("ℚ(√5)" in p.label for p in r.traza.steps)


# ---------------------------------------------------------------------------
# otros dominios
# ---------------------------------------------------------------------------

def test_3x3_espectro_mixto_exacto():
    # bloque diagonal: (3±√5)/2 y el racional 3
    A = [[Fraction(2), Fraction(1), Fraction(0)],
         [Fraction(1), Fraction(1), Fraction(0)],
         [Fraction(0), Fraction(0), Fraction(3)]]
    P, D = AL.diagonalizar(A)
    _verifica_identidad(A, P, D)
    assert isinstance(D[0], Fraction) and D[0] == 3
    assert all(isinstance(v, mx.Expr) for v in D[1:])


def test_3x3_espectro_mixto_numpy():
    A = [[Fraction(2), Fraction(1), Fraction(0)],
         [Fraction(1), Fraction(1), Fraction(0)],
         [Fraction(0), Fraction(0), Fraction(3)]]
    _numeros(A, *AL.diagonalizar(A))


def test_espectro_racional_regresion():
    A = [[Fraction(2), Fraction(1)], [Fraction(1), Fraction(2)]]
    P, D = AL.diagonalizar(A)
    assert D == [Fraction(1), Fraction(3)]          # camino antiguo intacto
    assert all(isinstance(x, Fraction) for f in P for x in f)
    _verifica_identidad(A, P, D)
    r = _calc([[2, 1], [1, 2]])
    assert C.validar_forma(r) == []


def test_matriz_simetrica_exacta():
    # traza 4, det −1 → λ = 2 ± √5 (√20 = 2√5)
    A = [[Fraction(1), Fraction(2)], [Fraction(2), Fraction(3)]]
    P, D = AL.diagonalizar(A)
    _verifica_identidad(A, P, D)
    flot = sorted(float(mx.valor_real(v, {})) for v in D)
    assert abs(flot[0] - (2 - 5 ** 0.5)) < 1e-12
    assert abs(flot[1] - (2 + 5 ** 0.5)) < 1e-12


def test_simetrica_autovectores_ortogonales_exacto():
    A = [[Fraction(1), Fraction(2)], [Fraction(2), Fraction(3)]]
    P, _ = AL.diagonalizar(A)
    c0 = [_coord(P[i][0]) for i in range(2)]
    c1 = [_coord(P[i][1]) for i in range(2)]
    d = c0[0][2]
    dot = _suma(_mul(_en(c0[0], d), _en(c1[0], d)),
                _mul(_en(c0[1], d), _en(c1[1], d)))
    assert dot == (Fraction(0), Fraction(0), d)


def test_guarda_discrepant_salta_si_el_nucleo_es_incorrecto(monkeypatch):
    """Si el núcleo devuelve un vector que no cumple A·v = λv, cerrar con DISCREPANT."""
    from academic_core.domain.circuits.mathlab import diagonalizacion as _diag
    monkeypatch.setattr(_diag, "_nucleo_torre",
                        lambda M, K: [[Fraction(1)] + [Fraction(0)] * (len(M) - 1)])
    with pytest.raises(ValidationError, match="DISCREPANT"):
        AL.diagonalizar(NOMBRE)


def test_autovalor_irracional_repetido():
    # (λ² − 3λ + 1)²: cada raíz con multiplicidad algebraica 2
    A = [[Fraction(2), Fraction(1), Fraction(0), Fraction(0)],
         [Fraction(1), Fraction(1), Fraction(0), Fraction(0)],
         [Fraction(0), Fraction(0), Fraction(2), Fraction(1)],
         [Fraction(0), Fraction(0), Fraction(1), Fraction(1)]]
    P, D = AL.diagonalizar(A)
    assert D.count(D[0]) == 2 and D.count(D[2]) == 2
    _verifica_identidad(A, P, D)


# ---------------------------------------------------------------------------
# cierre en caso de espectro fuera del alcance cuadrático
# ---------------------------------------------------------------------------

def test_espectro_cubico_falla_cerrado():
    # companion de λ³ + λ + 1, irreducible sobre ℚ (ninguna raíz racional)
    A = [[0, 0, -1], [1, 0, -1], [0, 1, 0]]
    with pytest.raises(UnsupportedError, match="grado superior"):
        AL.diagonalizar(A)


def test_espectro_bicuadratico_falla_cerrado():
    # ℚ(√2, √5): dos extensiones cuadráticas distintas → grado 4, no implementado
    A = [[Fraction(2), Fraction(1), Fraction(0), Fraction(0)],
         [Fraction(1), Fraction(1), Fraction(0), Fraction(0)],
         [Fraction(0), Fraction(0), Fraction(1), Fraction(1)],
         [Fraction(0), Fraction(0), Fraction(1), Fraction(-1)]]
    with pytest.raises(UnsupportedError, match="grado superior"):
        AL.diagonalizar(A)
    # la calculadora no debe disfrazarlo de diagonalización numérica
    with pytest.raises(UnsupportedError):
        _calc(A)


def test_espectro_complejo_falla_cerrado():
    # [[0,−1],[1,0]] tiene espectro ±i
    with pytest.raises(UnsupportedError, match="complejo"):
        AL.diagonalizar([[0, -1], [1, 0]])


def test_entrada_no_cuadrada_falla_cerrado():
    A = [[Fraction(1), Fraction(2), Fraction(3)], [Fraction(4), Fraction(5), Fraction(6)]]
    with pytest.raises(ValidationError, match="NOT_SQUARE"):
        AL.diagonalizar(A)
    with pytest.raises(ValidationError):
        _calc([[1, 2, 3], [4, 5, 6]])
