# SPDX-License-Identifier: MIT
"""Regla 11 para las capacidades ML-24…37 con fuentes oficiales externas (2026-12-07).

Cada caso transcribe el enunciado (datos tal como aparecen en la fuente), lo pasa
por la entrada pública ``C.calcular`` y compara la salida del motor con la
respuesta impresa en la solución oficial. El test no deriva entradas ni opera
sobre la salida para llegar a lo pedido; las únicas manipulaciones son de
*lectura* (sacar del texto del motor el número o la tupla) y de *comparación*
con convenios declarados:

* valores exactos irracionales (σ = 4√2, λ = (1+√5)/2) se comparan evaluando
  ambas formas con tolerancia absoluta 1e-12: el motor y la fuente escriben la
  misma cantidad con distinta sintaxis (``5*sqrt(5)`` frente a ``√125``);
* probabilidades que la fuente da «a seis decimales» se comparan a ±5e-7
  (media unidad de la última cifra impresa);
* autovectores se comparan salvo factor de escala, y los pares (uᵢ, vᵢ) de la
  SVD salvo un cambio de signo simultáneo: la propia solución oficial (18.06SC)
  explica que ese signo es una elección;
* dos primitivas se comparan comprobando que su diferencia es constante en
  varios puntos (definición de «primitiva + C»).

Los casos que el motor no puede resolver se registran como **no soportados**
y se comprueba que el motor falla cerrado (no inventa una respuesta). Los PDF
de las fuentes no se guardan en el repositorio; la cita (curso, año, ejercicio,
URL) está en ``docs/labs/MATHLAB_VALIDACION_OFICIAL.md`` §5.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError


def _calc(op: str, entrada: dict) -> C.Resultado:
    r = C.calcular(C.Peticion(op, entrada))
    assert r.ok, (op, entrada)
    return r


def _num(texto: str) -> float:
    return mx.valor_real(mx.parse(texto.strip()), {})


# ------------------------------------------------------------------ ML-24 sup_inf

@pytest.mark.parametrize("entrada,oficial", [
    # MIT 18.100B Fall 2010, PS2 Problem 3(a): M = {|x|/(1+|x|) : x ∈ ℝ}; sup 1, inf 0
    ({"imagen": "abs(x)/(1+abs(x))", "var": "x"}, ("1", "0")),
    # PS2 Problem 3(b): M = {x/(1+x) : x > −1}; sup 1, inf −∞
    ({"imagen": "x/(1+x)", "var": "x", "a": "-1", "abierto_a": True}, ("1", "-oo")),
    # PS2 Problem 3(c): M = {x + 1/x : 1/2 < x < 2}; inf 2, sup 5/2
    ({"imagen": "x + 1/x", "var": "x", "a": "1/2", "b": "2",
      "abierto_a": True, "abierto_b": True}, ("5/2", "2")),
])
def test_mit_18100b_ps2_p3_sup_inf(entrada, oficial) -> None:
    r = _calc("sup_inf", entrada)
    assert r.sello.verdict == "verificado"
    m = re.match(r"sup = (\S+) \(.*\); inf = (\S+) \(", r.exacto)
    assert m, r.exacto
    assert (m.group(1), m.group(2)) == oficial, r.exacto


# ------------------------------------------------------------ ML-25 grandes_numeros

@pytest.mark.parametrize("n,cota_oficial,dentro_oficial,exacta_oficial", [
    # Grinstead & Snell (Dartmouth), Introduction to Probability, Ex. 8.3:
    # Bernoulli p = .3, ε = .1. P(|A_n − .3| ≥ .1) ≤ .21 (n=100), .021 (n=1000);
    # P(.2 < A_n < .4) ≥ .79 / .979; valor real ≈ .962549 / ≈ 1 (seis decimales).
    (100, "21/100", "79/100", 0.962549),
    (1000, "21/1000", "979/1000", 1.0),
])
def test_grinstead_snell_ej_8_3_chebyshev(n, cota_oficial, dentro_oficial, exacta_oficial) -> None:
    r = _calc("grandes_numeros", {"ley": "bernoulli", "p": "3/10", "n": n, "eps": "1/10"})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["cota"]) == Fraction(cota_oficial)
    assert Fraction(r.exacto["cota_inferior_dentro"]) == Fraction(dentro_oficial)
    assert abs(float(Fraction(r.exacto["probabilidad_dentro"])) - exacta_oficial) <= 5e-7


def test_grinstead_snell_ej_8_5_uniforme_continua_no_soportado() -> None:
    """Ej. 8.5: n uniformes en [0,1], ε = .1, n = 100 → «about .92». La ley
    uniforme continua no está entre las leyes de ``grandes_numeros``."""
    with pytest.raises(UnsupportedError):
        C.calcular(C.Peticion("grandes_numeros", {"ley": "uniforme", "a": 0, "b": 1,
                                                  "n": 100, "eps": "1/10"}))


# ------------------------------------------------- ML-32 convolución de densidades

def test_grinstead_snell_ej_7_3_suma_de_uniformes() -> None:
    """Ej. 7.3: X, Y ~ U[0,1] independientes; f_Z(z) = z en [0,1], 2 − z en (1,2]."""
    u = [["1", "0", "1"]]
    r = _calc("variable_aleatoria", {"densidad": u, "densidad2": u, "calculo": "convolucion"})
    assert r.sello.verdict == "verificado"
    tramos = re.findall(r"(.+?) en \[(\S+), (\S+)\]", r.exacto["f_Z"].replace("; ", "\n"))
    assert len(tramos) == 2, r.exacto["f_Z"]
    oficial = [("z", 0, 1), ("2 - z", 1, 2)]
    for (f, a, b), (fo, ao, bo) in zip(tramos, oficial):
        assert (Fraction(a), Fraction(b)) == (ao, bo)
        for z in (a, (Fraction(a) + Fraction(b)) / 2, b):
            zz = float(Fraction(z))
            assert abs(mx.valor_real(mx.parse(f), {"z": zz}) -
                       mx.valor_real(mx.parse(fo), {"z": zz})) <= 1e-12


@pytest.mark.parametrize("densidad,motivo", [
    # Ej. 7.4: suma de dos Exp(λ) con λ simbólico; oficial λ²·z·e^(−λz)
    ([["l*exp(-l*x)", "0", "oo"]], "parámetro simbólico λ"),
    # Ej. 7.5: suma de dos N(0,1); oficial e^(−z²/4)/√(4π)
    ([["exp(-x^2/2)/sqrt(2*pi)", "-oo", "oo"]], "soporte no acotado por ambos lados"),
])
def test_grinstead_snell_ej_7_4_7_5_no_soportados(densidad, motivo) -> None:
    with pytest.raises((UnsupportedError, ValidationError)):
        C.calcular(C.Peticion("variable_aleatoria", {"densidad": densidad, "densidad2": densidad,
                                                     "calculo": "convolucion"}))


# ------------------------------------------------- ML-31 autovectores irracionales

def test_mit_1806sc_fibonacci_autovectores() -> None:
    """18.06SC Fall 2011, sesión «Difference equations and Aᵏ» (Fibonacci):
    A = [[1,1],[1,0]], λ = (1 ± √5)/2, autovectores x = (λ, 1)."""
    r = _calc("algebra", {"calculo": "diagonalizar", "matriz": [[1, 1], [1, 0]]})
    assert r.sello.verdict == "verificado"
    d = re.search(r"D = diag\((.*?)\); P = \[(.*)\]", r.exacto)
    assert d, r.exacto
    lam = [_num(t.split("≈")[0]) for t in d.group(1).split(", ")]
    cols = [[_num(c.split("≈")[0]) for c in col.strip(" ()").split(", ")]
            for col in d.group(2).split("|")]
    oficiales = [(1 + math.sqrt(5)) / 2, (1 - math.sqrt(5)) / 2]
    assert sorted(lam) == pytest.approx(sorted(oficiales), abs=1e-12)
    for lo in oficiales:
        j = min(range(2), key=lambda k: abs(lam[k] - lo))
        v = cols[j]
        # x = (λ, 1) salvo escala: v[0]·1 − v[1]·λ = 0 y v ≠ 0
        assert abs(v[0] - v[1] * lo) <= 1e-12 and abs(v[1]) > 0


# ---------------------------------------------------------------- ML-32 SVD exacta

def _sin_parentesis(col: str) -> str:
    """«(a, b)» → «a, b»: quita solo el paréntesis exterior (lectura)."""
    col = col.strip()
    assert col.startswith("(") and col.endswith(")"), col
    return col[1:-1]


def _svd(matriz):
    r = _calc("algebra", {"calculo": "svd", "matriz": matriz})
    sig = re.search(r"Σ = diag\((.*?)\);", r.exacto).group(1)
    U = re.search(r"U = \[(.*?)\];", r.exacto).group(1)
    V = re.search(r"V = \[(.*?)\]", r.exacto).group(1)

    def columnas(t):
        return [[_num(c) for c in _sin_parentesis(col).split(", ")] for col in t.split("|")]
    return r, [_num(s) for s in sig.split(", ")], columnas(U), columnas(V)


def _mismo_par(u, v, uo, vo) -> bool:
    for s in (1, -1):
        if all(abs(a - s * b) <= 1e-12 for a, b in zip(u + v, uo + vo)):
            return True
    return False


def test_mit_1806sc_svd_4_4_m3_3() -> None:
    """18.06SC Fall 2011, Lecture 29 summary: A = [[4,4],[−3,3]],
    Σ = diag(4√2, 3√2), U = [[1,0],[0,−1]], V = (1/√2)[[1,1],[1,−1]]."""
    r, s, U, V = _svd([[4, 4], [-3, 3]])
    assert r.sello.verdict == "verificado"
    assert s == pytest.approx([4 * math.sqrt(2), 3 * math.sqrt(2)], abs=1e-12)
    h = 1 / math.sqrt(2)
    oficial = [([1, 0], [h, h]), ([0, -1], [h, -h])]
    for i, (uo, vo) in enumerate(oficial):
        assert _mismo_par(U[i], V[i], uo, vo), (i, U[i], V[i])


def test_mit_1806sc_svd_rango_uno() -> None:
    """Mismo resumen, «Example with a nullspace»: A = [[4,3],[8,6]],
    σ₁ = √125, u₁ = (1,2)/√5, v₁ = (.8,.6). El motor da la SVD reducida (rango 1);
    las columnas u₂ = (2,−1)/√5, v₂ = (.6,−.8) de la SVD completa no las produce:
    ese tramo se cuenta como no soportado en el catálogo."""
    r, s, U, V = _svd([[4, 3], [8, 6]])
    assert r.sello.verdict == "verificado"
    assert "rango 1" in r.exacto
    assert s == pytest.approx([math.sqrt(125)], abs=1e-12)
    q = 1 / math.sqrt(5)
    assert _mismo_par(U[0], V[0], [q, 2 * q], [0.8, 0.6])
    assert len(U) == 1 and len(V) == 1          # u₂, v₂: no soportado (catalogado)


# -------------------------------------------------------------- ML-28 grupos finitos

def test_mit_18703_ej_4_18_orden_u5000() -> None:
    """18.703 Spring 2013 (J. McKernan), Lecture 4, Example 4.18: |U₅₀₀₀| = 2000."""
    r = _calc("grupos", {"tipo": "ciclico_multiplicativo", "n": 5000, "calculo": "orden"})
    assert r.sello.verdict == "verificado"
    assert r.exacto["orden"] == 2000


def test_mit_18703_u6_ciclico_de_orden_2() -> None:
    """Mismo texto: U₆ = {1, 5}, cíclico de orden 2."""
    r = _calc("grupos", {"tipo": "ciclico_multiplicativo", "n": 6, "calculo": "elementos"})
    assert r.exacto["elementos"] == [1, 5]
    r = _calc("grupos", {"tipo": "ciclico_multiplicativo", "n": 6, "calculo": "es_ciclico"})
    assert r.exacto["es_ciclico"] is True and r.exacto["orden"] == 2


def test_mit_18703_u8_no_ciclico() -> None:
    """Mismo texto: en U₈ todo elemento distinto de 1 tiene orden 2; U₈ no es cíclico."""
    r = _calc("grupos", {"tipo": "ciclico_multiplicativo", "n": 8, "calculo": "es_ciclico"})
    assert r.exacto["es_ciclico"] is False
    for a in (3, 5, 7):
        r = _calc("grupos", {"tipo": "ciclico_multiplicativo", "n": 8,
                             "calculo": "orden_elemento", "elemento": a})
        assert r.exacto["orden_elemento"] == 2


# ------------------------------------------------------- ML-25 sustitución de Euler

def test_mit_1801sc_asinh_con_a_1() -> None:
    """18.01SC, «Hyperbolic Sine», solución de d): ∫dx/√(1+x²) = sinh⁻¹x + c
    (resultado impreso en la solución oficial). Se compara como primitiva:
    la diferencia con asinh(x) debe ser constante."""
    r = _calc("sustitucion_euler", {"f": "1/sqrt(1+x^2)", "forma": 1})
    # lectura: el motor escribe ln|g|; el parser lee ln(abs(g))
    F = mx.parse(re.sub(r"ln\|(.*)\|", r"ln(abs(\1))", r.exacto["primitiva"]))
    difs = [mx.valor_real(F, {"x": x}) - math.asinh(x) for x in (-3.0, -0.5, 0.0, 0.7, 2.5)]
    assert max(difs) - min(difs) <= 1e-12, difs


def test_mit_1801sc_asinh_con_a_simbolico_no_soportado() -> None:
    """18.01SC «Hyperbolic Sine» d): ∫dx/√(a²+x²) = sinh⁻¹(x/a) + c con a simbólico."""
    with pytest.raises(UnsupportedError):
        C.calcular(C.Peticion("sustitucion_euler", {"f": "1/sqrt(a^2+x^2)", "forma": 1}))
