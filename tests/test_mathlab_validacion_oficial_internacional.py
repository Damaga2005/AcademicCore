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
  varios puntos (definición de «primitiva + C»); con un parámetro simbólico,
  para varios valores del parámetro;
* las probabilidades que la fuente imprime con dos o tres cifras («about .92»,
  «better than .99») se comparan a media unidad de la última cifra;
* las funciones a trozos (densidades, convoluciones) se comparan evaluando las
  dos formas en puntos del tramo a 1e-12.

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


@pytest.mark.parametrize("n,oficial,tol", [
    # Grinstead & Snell, Example 8.5 (§8.1): n números al azar en [0, 1], ε = 0.1;
    # P(|Sₙ/n − 1/2| < .1) «about .92» (n = 100), «better than .99» (n = 1000),
    # «better than .999» (n = 10 000). Tolerancia: media unidad de la última cifra.
    (100, 0.92, 5e-3),
    (1000, 0.99, 5e-3),
    (10000, 0.999, 5e-4),
])
def test_grinstead_snell_ej_8_5_uniforme_continua(n, oficial, tol) -> None:
    r = _calc("grandes_numeros", {"ley": "uniforme", "a": 0, "b": 1, "n": n, "eps": "0.1"})
    dentro = float(Fraction(r.exacto["cota_inferior_dentro"]))
    assert abs(dentro - oficial) <= tol, (n, dentro)
    if n > 100:                       # «better than»: la cota supera la cifra impresa
        assert dentro > oficial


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


def _tramo_unico(f_z: str) -> tuple[str, str, str]:
    m = re.fullmatch(r"(.+) en \[(\S+), (\S+)\]", f_z)
    assert m, f_z
    return m.group(1), m.group(2), m.group(3)


def test_grinstead_snell_ej_7_4_exponenciales_lambda_simbolico() -> None:
    """Ej. 7.4: X, Y ~ Exp(λ) independientes; oficial f_Z(z) = λ²·z·e^(−λz), z ≥ 0.
    λ es letra del enunciado: se declara como parámetro (λ > 0)."""
    d = [["l*exp(-l*x)", "0", "oo"]]
    r = _calc("variable_aleatoria", {"densidad": d, "densidad2": d,
                                     "calculo": "convolucion", "parametros": ["l"]})
    assert r.sello.verdict == "verificado"
    f, a, b = _tramo_unico(r.exacto["f_Z"])
    assert (a, b) == ("0", "+∞")
    F = mx.parse(f)
    for lam in (0.5, 1.0, 2.3):
        for z in (0.1, 1.0, 3.7):
            assert abs(mx.valor_real(F, {"l": lam, "z": z}) -
                       lam ** 2 * z * math.exp(-lam * z)) <= 1e-12


def test_grinstead_snell_ej_7_5_dos_normales() -> None:
    """Ej. 7.5: X, Y ~ N(0,1) independientes; oficial f_Z(z) = e^(−z²/4)/√(4π)."""
    d = [["exp(-x^2/2)/sqrt(2*pi)", "-oo", "oo"]]
    r = _calc("variable_aleatoria", {"densidad": d, "densidad2": d, "calculo": "convolucion"})
    assert r.sello.verdict == "verificado"
    f, a, b = _tramo_unico(r.exacto["f_Z"])
    assert (a, b) == ("−∞", "+∞")
    F = mx.parse(f)
    for z in (-2.5, -0.3, 0.0, 1.1, 4.0):
        assert abs(mx.valor_real(F, {"z": z}) -
                   math.exp(-z * z / 4) / math.sqrt(4 * math.pi)) <= 1e-12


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
    σ₁ = √125, u₁ = (1,2)/√5, v₁ = (.8,.6) (SVD reducida, rango 1)."""
    r, s, U, V = _svd([[4, 3], [8, 6]])
    assert r.sello.verdict == "verificado"
    assert "rango 1" in r.exacto
    assert s == pytest.approx([math.sqrt(125)], abs=1e-12)
    q = 1 / math.sqrt(5)
    assert _mismo_par(U[0], V[0], [q, 2 * q], [0.8, 0.6])
    assert len(U) == 1 and len(V) == 1


def test_mit_1806sc_svd_completa_rango_uno() -> None:
    """Mismo ejemplo, SVD completa: u₂ = (2,−1)/√5 (base de N(Aᵀ)) y
    v₂ = (.6,−.8) (base de N(A)). Con σ₂ = 0 los signos de u₂ y v₂ son
    independientes: se comparan cada uno salvo signo."""
    r = _calc("algebra", {"calculo": "svd", "matriz": [[4, 3], [8, 6]], "completa": True})
    assert r.sello.verdict == "verificado"
    U = re.search(r"U = \[(.*?)\];", r.exacto).group(1)
    V = re.search(r"V = \[(.*?)\]", r.exacto).group(1)
    U = [[_num(c) for c in _sin_parentesis(col).split(", ")] for col in U.split("|")]
    V = [[_num(c) for c in _sin_parentesis(col).split(", ")] for col in V.split("|")]
    q = 1 / math.sqrt(5)
    assert len(U) == 2 and len(V) == 2
    assert _mismo_par(U[0], V[0], [q, 2 * q], [0.8, 0.6])
    assert _mismo_par(U[1], [], [2 * q, -q], []) and _mismo_par(V[1], [], [0.6, -0.8], [])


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


def test_mit_1801sc_asinh_con_a_simbolico() -> None:
    """18.01SC «Hyperbolic Sine» d): ∫dx/√(a²+x²) = sinh⁻¹(x/a) + c con a simbólico.
    El motor declara la hipótesis a > 0 (la de la solución: x = a·sinh u)."""
    r = _calc("sustitucion_euler", {"f": "1/sqrt(a^2+x^2)"})
    assert r.sello.verdict == "verificado"
    assert r.exacto["hipotesis"] == "a > 0"
    F = mx.parse(r.exacto["primitiva_texto"])
    for a in (0.5, 1.0, 3.2):
        difs = [mx.valor_real(F, {"x": x, "a": a}) - math.asinh(x / a)
                for x in (-3.0, -0.5, 0.0, 0.7, 2.5)]
        assert max(difs) - min(difs) <= 1e-12, (a, difs)


# ----------------------------------------------- ML-25 Chebyshev sin ley (6.041)

def test_mit_6041_ps8_3a_chebyshev_intervalo() -> None:
    """6.041 Spring 2006, PS8 3(a): E[X] = 7, var(X) = 9; cota inferior de
    P(4 ≤ X ≤ 10) por Chebyshev. Oficial: P(|X − 7| ≥ 3) ≤ 9/3² = 1, cota 0
    (no informativa)."""
    r = _calc("grandes_numeros", {"calculo": "chebyshev_intervalo", "media": 7,
                                  "varianza": 9, "a": 4, "b": 10})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["cota_cola"]) == 1
    assert Fraction(r.exacto["cota_inferior"]) == 0
    assert r.exacto["informativa"] is False


def test_mit_6041_ps8_3b_extremos() -> None:
    """PS8 3(b): menor y mayor valor posibles de P(4 < X < 10) con E[X] = 7 y
    var(X) = 9. Oficial: «can be as small as 0 and can be arbitrarily close to 1»;
    0 se alcanza (½ en 4, ½ en 10) y 1 no («can not be made equal to 1»)."""
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": 7,
                                  "varianza": 9, "a": 4, "b": 10})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["infimo"]) == 0 and r.exacto["infimo_alcanzado"] is True
    assert Fraction(r.exacto["supremo"]) == 1 and r.exacto["supremo_alcanzado"] is False
    # «arbitrarily close to 1»: la familia testigo del motor se acerca a 1
    ps = [Fraction(f["P"]) for f in r.exacto["familia_supremo"]]
    assert ps == sorted(ps) and ps[-1] > Fraction(999, 1000)


def test_mit_6041_ps8_5b_desviacion_del_estimador() -> None:
    """PS8 5(b): σ ≤ 1.5 m; n mínimo con σ_H < 0.01 m. Oficial: n > 22500."""
    r = _calc("grandes_numeros", {"calculo": "tamano_desviacion", "desviacion": "1.5 m",
                                  "objetivo": "0.01 m"})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["umbral"]) == 22500
    n = r.exacto["n_minimo"]
    assert n > 22500 and not (n - 1 > 22500)      # el menor entero con n > 22500


def test_mit_6041_ps8_5c_tamano_chebyshev() -> None:
    """PS8 5(c): 99 % seguro de estar a menos de 5 cm (Chebyshev). Oficial: n ≥ 90000."""
    r = _calc("grandes_numeros", {"calculo": "tamano_chebyshev", "desviacion": "1.5 m",
                                  "eps": "5 cm", "confianza": "0.99"})
    assert r.sello.verdict == "verificado"
    assert r.exacto["n_minimo"] == 90000


# ------------------------------------------- ML-32 colas exponenciales (6.003)

@pytest.mark.parametrize("f,g,oficial", [
    # 6.003 Fall 2011, HW5 Problem 2 (CT convolution), solución oficial;
    # todas valen 0 para t < 0.
    ("u(t)", "u(t)", lambda t: t),
    ("u(t)", "exp(-t)*u(t)", lambda t: 1 - math.exp(-t)),
    ("exp(-t)*u(t)", "exp(-2*t)*u(t)", lambda t: math.exp(-t) - math.exp(-2 * t)),
    ("exp(-t)*u(t)", "exp(-t)*u(t)", lambda t: t * math.exp(-t)),
])
def test_mit_6003_hw5_p2_convolucion_ct(f, g, oficial) -> None:
    r = _calc("senales", {"calculo": "convolucion", "x": f, "h": g})
    assert r.sello.verdict == "verificado"
    m = re.match(r"y\(t\) = \[0, ∞\): (.+?);", r.exacto)
    assert m, r.exacto                               # un solo tramo que empieza en 0
    Y = mx.parse(m.group(1).replace("·", "*"))
    for t in (0.0, 0.4, 1.0, 2.5, 7.0):
        assert abs(mx.valor_real(Y, {"t": t}) - oficial(t)) <= 1e-12, (t, r.exacto)


# --------------------------------------------- ML-32 rango paramétrico (UPC)

@pytest.mark.parametrize("matriz,cuerpo,oficial", [
    # UPC, Àlgebra Lineal, examen (transcrito en test_mathlab_algebra_certificacion_upc):
    # M(a) = [[a,1],[2,a]]: rango 1 si a = ±√2, rango 2 en otro caso.
    ([["a", "1"], ["2", "a"]], "R", "rango genérico 2; a = ±√2: rango 1"),
    # M(a) = [[a,1],[−1,a]]: sobre ℝ rango 2 para todo a; sobre ℂ rango 1 en a = ±j.
    ([["a", "1"], ["-1", "a"]], "R", "rango genérico 2; a = ±j no reales: rango 2 en todo ℝ"),
    ([["a", "1"], ["-1", "a"]], "C", "rango genérico 2; a = ±j: rango 1"),
])
def test_upc_rango_parametrico_raices_irracionales(matriz, cuerpo, oficial) -> None:
    r = _calc("espacios", {"calculo": "rango_parametrico", "matriz": matriz,
                           "parametro": "a", "cuerpo": cuerpo})
    assert r.sello.verdict == "verificado"
    assert r.exacto == oficial


# ------------------------------------------- ML-29 verificador: inducción (6.042)

@pytest.mark.parametrize("termino,cerrada", [
    # 6.042J Fall 2005, In-class problems week 3 (sol.): 1³ + … + n³ = (n(n+1)/2)², n ≥ 1
    ("k^3", "(n*(n+1)/2)^2"),
    # 6.042J Fall 2010, Recitation 2 (sol.): 1·2 + 2·3 + … + n(n+1) = n(n+1)(n+2)/3, n ≥ 1
    ("k*(k+1)", "n*(n+1)*(n+2)/3"),
])
def test_mit_6042_induccion_sobre_sumas(termino, cerrada) -> None:
    """El certificado solo transcribe el enunciado (término, forma cerrada, n ≥ 1);
    la base y el paso los re-deriva el kernel. Oficial: cierto para todo n ≥ 1."""
    cert = {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_suma", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "base": 1,
                  "termino": termino, "cerrada": cerrada}}]}
    r = _calc("verifica_demostracion", {"certificado": cert})
    assert r.sello.verdict == "verificado"
    assert r.exacto["veredicto"] == "probada"


def test_mit_6042_f05_ps2_p1_induccion_producto() -> None:
    """6.042J Fall 2005, PS2 Problem 1: 1·3·5⋯(2n+1) / (2·4·6⋯(2n+2)) ≥ 1/(2n+2) para
    todo n ≥ 1. El cociente se transcribe como Π_{k=0}^{n} (2k+1)/(2k+2) (la notación
    de producto de los factores del enunciado). Oficial: cierto para todo n ≥ 1."""
    cert = {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_producto", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "inicio": 0, "base": 1,
                  "termino": "(2*k+1)/(2*k+2)", "cota": "1/(2*n+2)", "relacion": ">="}}]}
    r = _calc("verifica_demostracion", {"certificado": cert})
    assert r.sello.verdict == "verificado"
    assert r.exacto["veredicto"] == "probada"


# ----------------------------------------------------- ML-24 cotas (Putnam 1968)

def test_putnam_1968_a1_pi_menor_que_22_7() -> None:
    """Putnam 1968 A1: 22/7 − π = ∫₀¹ x⁴(1−x)⁴/(1+x²) dx (> 0, luego π < 22/7).
    Dos entradas del motor: la desigualdad por cotas y la integral exacta."""
    r = _calc("cotas", {"expr": "pi < 22/7"})
    assert r.sello.verdict == "verificado"
    assert r.exacto.startswith("pi < 22/7: demostrada")
    r = _calc("integrar", {"f": "x^4*(1-x)^4/(1+x^2)", "var": "x", "a": "0", "b": "1"})
    assert r.sello.verdict == "verificado"
    assert abs(_num(r.exacto.replace("π", "pi")) - (22 / 7 - math.pi)) <= 1e-12


# ---------------------------------------------- ML-31 guía de ondas (8.03SC)

def test_mit_803_pf1_p1c_corte_de_guia() -> None:
    """8.03SC Fall 2016, Practice Final 1, P1(c): menor frecuencia que propaga en el
    modo de la guía de anchura a. Oficial: ω_corte = πc/a, f_corte = c/(2a). Se
    comparan las expresiones del motor evaluadas con varios a y c."""
    r = _calc("campos", {"calculo": "corte", "a": "a"})
    assert r.sello.verdict == "verificado"
    w, f = mx.parse(r.exacto["omega_corte"]), mx.parse(r.exacto["f_corte"])
    for a in (0.01, 0.5, 3.0):
        for c in (1.0, 299792458.0):
            assert abs(mx.valor_real(w, {"a": a, "c": c}) - math.pi * c / a) <= 1e-12 * c / a
            assert abs(mx.valor_real(f, {"a": a, "c": c}) - c / (2 * a)) <= 1e-12 * c / a


# ------------------------------------- ML-32 convolución con δ (18.03SC, rec. 26)

def test_mit_1803sc_f_por_delta_desplazada() -> None:
    """18.03SC Fall 2011, Practice Problems 26 (Convolution), 3(b): f(t) ∗ δ(t − a)
    = f(t − a) en t > 0, con f continua cualquiera y a > 0. Oficial: f(t − a)."""
    r = _calc("distribucion", {"calculo": "convolucion", "expr": "delta(t-a)", "f": "f(t)"})
    assert r.sello.verdict == "verificado"
    assert r.exacto.replace(" ", "") == "f(t-a)"


# ------------------------------- ML-2 límites laterales (18.01SC, Fall 2010, ex05)

@pytest.mark.parametrize("expr, punto, oficial, lateral_oficial", [
    # 1. lím √x en 0: «we must use the one sided right hand limit» → 0
    ("sqrt(x)", "0", "0", "derecha"),
    # 2. lím 1/(x+1) en −1: −∞ por la izquierda, ∞ por la derecha
    ("1/(x+1)", "-1", "no existe: por la derecha +∞, por la izquierda −∞", "ambos"),
    # 3. lím 1/(x−1)⁴ en 1 = ∞ (bilateral)
    ("1/(x-1)^4", "1", "+∞", None),
    # 4. lím |sin x| en 0 = 0 (bilateral: «no need to use the one-sided limit»)
    ("abs(sin(x))", "0", "0", None),
    # 5. lím |x|/x en 0: 1 por la derecha y −1 por la izquierda
    ("abs(x)/x", "0", "no existe: por la derecha 1, por la izquierda -1", "ambos"),
])
def test_mit_1801sc_ex05_limites_laterales(expr, punto, oficial, lateral_oficial) -> None:
    """18.01SC Fall 2010, «Limits and Discontinuity» (ex05sol): ¿en cuáles hace falta
    un límite lateral? y su valor. Se pide el límite sin lado; el motor dice el valor
    y, si sólo hay un lado (dominio) o los laterales difieren, lo dice."""
    r = _calc("limite", {"expr": expr, "punto": punto})
    assert r.sello.verdict == "verificado"
    assert r.exacto == oficial
    avisa_lateral = any(a.startswith("límite lateral por la derecha") for a in r.avisos)
    if lateral_oficial == "derecha":
        assert avisa_lateral
    elif lateral_oficial == "ambos":
        assert r.exacto.startswith("no existe: por la derecha")
    else:
        assert not avisa_lateral and not r.exacto.startswith("no existe")


@pytest.mark.parametrize("expr, oficial", [("exp(x)/x", "+∞"), ("x/exp(x)", "0")])
def test_mit_1801sc_ex88_limites_en_infinito(expr, oficial) -> None:
    """18.01SC Fall 2010, «Limits at Infinity of eˣ/x and x/eˣ» (ex88sol):
    a) lím_{x→+∞} eˣ/x = ∞; b) lím_{x→+∞} x/eˣ = 0."""
    r = _calc("limite", {"expr": expr, "punto": "oo"})
    assert r.sello.verdict == "verificado"
    assert r.exacto == oficial


# ------------------------------- ML-24 cotas (Notre Dame Math 10860, HW5 ej. 4)

def test_notre_dame_10860_hw5_e_pi_mayor_que_pi_e() -> None:
    """Notre Dame Math 10860 (Spring 2020), Homework 5, ej. 4: ¿cuál es mayor, e^π o
    π^e? Oficial: e^π > π^e. El motor lo demuestra con cotas racionales."""
    r = _calc("cotas", {"expr": "e^pi > pi^e"})
    assert r.sello.verdict == "verificado"
    assert r.exacto.startswith("e^pi > pi^e: demostrada")
    r = _calc("cotas", {"expr": "pi^e > e^pi"})
    assert "falsa" in r.exacto


# ============================== cuarta pasada: fuentes para los casos ampliados (2026-12-07)

# --------- extremos_intervalo con semirrecta (6.042 Spring 2002, In-Class Problems 11 sol.)

def test_mit_6042_s02_icp11_p11b_cantelli() -> None:
    """6.042 Spring 2002, Solutions to In-Class Problems 11, Problem 11(b): media 200
    créditos y desviación típica 7; «a tight bound» de la fracción con al menos 235.
    Oficial: 1/26 (Chebyshev unilateral). «Al menos 235» se transcribe como I = [235, ∞)."""
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": 200,
                                  "desviacion": 7, "a": 235, "b": "oo", "cerrado": True})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["supremo"]) == Fraction(1, 26)
    assert r.exacto["supremo_alcanzado"] is True          # «tight»


# ------------------------------------- induccion_producto (6.042 Spring 2005; UQ MATH1061)

def test_mit_6042_s05_ps2_p1_producto_telescopico() -> None:
    """6.042 Spring 2005, Problem Set 2 Solutions, Problem 1: (1 − 1/2)(1 − 1/3)⋯(1 − 1/n)
    = 1/n para todo n ≥ 2. Oficial: cierto (inducción desde 2)."""
    cert = {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_producto", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "inicio": 2, "base": 2,
                  "termino": "1-1/k", "cota": "1/n", "relacion": "="}}]}
    r = _calc("verifica_demostracion", {"certificado": cert})
    assert r.sello.verdict == "verificado" and r.exacto["veredicto"] == "probada"


def test_uq_math1061_4_3_q2_factorial_mayor_que_2n() -> None:
    """University of Queensland, MATH1061 workbook, solución de la sección 4.3, P2:
    n! > 2ⁿ para todo entero n ≥ 4. n! se transcribe como Π_{k=1}^{n} k (su definición).
    Oficial: cierto (base 4! = 24 > 16)."""
    cert = {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_producto", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "inicio": 1, "base": 4,
                  "termino": "k", "cota": "2^n", "relacion": ">"}}]}
    r = _calc("verifica_demostracion", {"certificado": cert})
    assert r.sello.verdict == "verificado" and r.exacto["veredicto"] == "probada"


# ------------------------------- criba simbólica (Stanford EE102, Homework 2-4, Problem 7)
# La fuente llama u a la entrada; en el motor u(t) es el escalón, así que la entrada se
# escribe x(t) (renombrar la variable muda no es un paso de la solución).

@pytest.mark.parametrize("apartado, h, entrada, oficial", [
    ("a", "delta(t)", "h(t)", "h(t)"),          # u = δ: la salida es h
    ("b", "delta(t)", "x(t)", "x(t)"),          # h = δ: no hace nada
    ("d", "delta'(t)", "x(t)", "x'(t)"),        # h = δ′: derivador
    ("e", "delta(t-1)", "x(t)", "x(t-1)"),      # h = δ(t − 1): retardo de 1 s
])
def test_stanford_ee102_hw234_p7_sistemas_de_convolucion(apartado, h, entrada, oficial) -> None:
    """Stanford EE102 (S. Boyd), Homework 2, 3 and 4 Solutions, Problem 7 (a), (b), (d), (e)."""
    r = _calc("distribucion", {"calculo": "convolucion", "expr": h, "f": entrada})
    assert r.sello.verdict == "verificado"
    assert r.exacto.replace(" ", "") == oficial


@pytest.mark.parametrize("apartado, h", [("c", "u(t)"), ("f", "u(t)-u(t-1)")])
def test_stanford_ee102_hw234_p7_no_soportados(apartado, h) -> None:
    """P7 (c) h = escalón (integrador ∫_{−∞}^t u) y (f) pulso [0, 1] (∫_{t−1}^t u): el motor
    no convoluciona una entrada abstracta con una función ordinaria y falla cerrado."""
    with pytest.raises((UnsupportedError, ValidationError)):
        C.calcular(C.Peticion("distribucion", {"calculo": "convolucion", "expr": h,
                                               "f": "x(t)"}))


# ------------------------- distribuciones concretas (Ulaby & Yagle, soluciones de ejercicios)

def test_ulaby_yagle_ex_1_7_derivada_de_pulso() -> None:
    """Ulaby & Yagle, *Signals and Systems: Theory and Applications*, Exercise 1-7: el pulso
    de la figura es x(t) = 2u(t − 3) − 2u(t − 4). Oficial: x′(t) = 2δ(t − 3) − 2δ(t − 4)."""
    r = _calc("distribucion", {"calculo": "derivada", "expr": "2*u(t-3)-2*u(t-4)"})
    assert r.sello.verdict == "verificado"
    assert r.exacto.replace(" ", "").replace("+-", "-") == "2·δ(t−3)-2·δ(t−4)"


def _es_escalon_en(texto: str, t0: float) -> bool:
    """El texto del motor vale u(t − t0) (0 antes, 1 después) en puntos a ambos lados."""
    e = mx.parse(texto)
    return all(mx.valor_real(e, {"t": t0 + d}) == (1.0 if d > 0 else 0.0)
               for d in (-5.0, -0.5, 0.5, 7.0))


def test_ulaby_yagle_ex_2_7_parcial() -> None:
    """Ulaby & Yagle, Exercise 2-7: u(t) ∗ δ(t − 3) − u(t − 4) ∗ δ(t + 1). La solución
    oficial imprime u(t) ∗ δ(t − 3) = u(t − 3) y u(t − 4) ∗ δ(t + 1) = u(t − 3), y el total 0.
    **Parcial**: el motor da las dos convoluciones (comparadas con esos valores impresos);
    la resta final no la hace el motor y no se cuenta como resuelta."""
    r1 = _calc("distribucion", {"calculo": "convolucion", "expr": "delta(t-3)", "f": "u(t)"})
    r2 = _calc("distribucion", {"calculo": "convolucion", "expr": "delta(t+1)", "f": "u(t-4)"})
    assert r1.sello.verdict == r2.sello.verdict == "verificado"
    assert _es_escalon_en(r1.exacto, 3.0) and _es_escalon_en(r2.exacto, 3.0)
