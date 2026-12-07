# SPDX-License-Identifier: MIT
"""Ampliaciones del motor del 2026-12-07 (segunda pasada ML-24…37): tests propios.

No son validación de regla 11 (esa está en
``tests/test_mathlab_validacion_oficial_internacional.py``): aquí cada ampliación se
contrasta con un oráculo independiente del motor (cuadratura numérica propia, fórmula
cerrada conocida, fuerza bruta o álgebra lineal en coma flotante) y se comprueba
que sus límites fallan cerrados.
"""

from __future__ import annotations

import math
import re
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import grandes_numeros as GN
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError


def _calc(op: str, entrada: dict) -> C.Resultado:
    r = C.calcular(C.Peticion(op, entrada))
    assert r.ok, (op, entrada)
    return r


def _falla(op: str, entrada: dict) -> None:
    with pytest.raises((UnsupportedError, ValidationError)):
        C.calcular(C.Peticion(op, entrada))


def _tramos(f_z: str) -> list[tuple[mx.Expr, float, float]]:
    limites = {"−∞": -math.inf, "+∞": math.inf}
    leer = lambda v: limites[v] if v in limites else float(Fraction(v))
    return [(mx.parse(f), leer(a), leer(b))
            for f, a, b in re.findall(r"(.+?) en \[(\S+), (\S+)\](?:; |$)", f_z)]


def _evalua(tramos, z: float, valores: dict) -> float:
    for f, a, b in tramos:
        if a <= z <= b:
            return mx.valor_real(f, {**valores, "z": z})
    return 0.0


def _convolucion_numerica(f1, f2, z: float, a: float, b: float, n: int = 20000) -> float:
    """Oráculo: Simpson compuesto de ∫ f1(x)·f2(z−x) dx en [a, b]."""
    h = (b - a) / n
    s = f1(a) * f2(z - a) + f1(b) * f2(z - b)
    for i in range(1, n):
        x = a + i * h
        s += (4 if i % 2 else 2) * f1(x) * f2(z - x)
    return s * h / 3


# ------------------------------------------------------ sustitución con escala

@pytest.mark.parametrize("a", [0.3, 1.0, 4.5])
def test_euler_escala_derivada_numerica(a) -> None:
    """d/dx de la primitiva = 1/√(a²+x²), por diferencias centradas (oráculo propio)."""
    r = _calc("sustitucion_euler", {"f": "1/sqrt(a^2+x^2)"})
    assert r.exacto["hipotesis"] == "a > 0"
    F = mx.parse(r.exacto["primitiva_texto"])
    h = 1e-5
    for x in (-2.0, -0.1, 0.0, 0.8, 3.0):
        d = (mx.valor_real(F, {"x": x + h, "a": a}) -
             mx.valor_real(F, {"x": x - h, "a": a})) / (2 * h)
        assert abs(d - 1 / math.sqrt(a * a + x * x)) <= 1e-7


@pytest.mark.parametrize("f", ["1/sqrt(a^2-x^2)", "1/sqrt(a^2+x^2+b)", "1/sqrt(a+x^2)"])
def test_euler_escala_fuera_de_alcance_falla_cerrado(f) -> None:
    _falla("sustitucion_euler", {"f": f})


# -------------------------------------------- convolución de densidades (ampliada)

def test_convolucion_exponencial_parametrica_contra_cuadratura() -> None:
    d = [["l*exp(-l*x)", "0", "oo"]]
    r = _calc("variable_aleatoria", {"densidad": d, "densidad2": d,
                                     "calculo": "convolucion", "parametros": ["l"]})
    tramos = _tramos(r.exacto["f_Z"])
    for lam in (0.7, 2.0):
        f = lambda x, lam=lam: lam * math.exp(-lam * x) if x >= 0 else 0.0
        for z in (0.3, 1.5, 4.0):
            assert abs(_evalua(tramos, z, {"l": lam}) -
                       _convolucion_numerica(f, f, z, 0.0, z)) <= 1e-8


def test_convolucion_exponencial_por_uniforme_parametrica() -> None:
    r = _calc("variable_aleatoria", {"densidad": [["l*exp(-l*x)", "0", "oo"]],
                                     "densidad2": [["1", "0", "1"]],
                                     "calculo": "convolucion", "parametros": ["l"]})
    tramos = _tramos(r.exacto["f_Z"])
    lam = 1.3
    f1 = lambda x: lam * math.exp(-lam * x) if x >= 0 else 0.0
    f2 = lambda x: 1.0 if 0 <= x <= 1 else 0.0
    for z in (0.4, 0.9, 1.6, 3.0):
        num = _convolucion_numerica(f1, f2, z, max(0.0, z - 1), z)
        assert abs(_evalua(tramos, z, {"l": lam}) - num) <= 1e-8


def test_convolucion_gaussiana_n11_mas_n04_es_n15() -> None:
    """N(1,1) + N(0,4) = N(1,5): densidad cerrada conocida como oráculo."""
    r = _calc("variable_aleatoria", {
        "densidad": [["exp(-(x-1)^2/2)/sqrt(2*pi)", "-oo", "oo"]],
        "densidad2": [["exp(-x^2/8)/sqrt(8*pi)", "-oo", "oo"]],
        "calculo": "convolucion"})
    assert r.sello.verdict == "verificado"
    (f, a, b), = _tramos(r.exacto["f_Z"])
    assert (a, b) == (-math.inf, math.inf)
    for z in (-4.0, 0.0, 1.0, 2.7, 6.0):
        oraculo = math.exp(-(z - 1) ** 2 / 10) / math.sqrt(10 * math.pi)
        assert abs(mx.valor_real(f, {"z": z}) - oraculo) <= 1e-12


def test_dos_normales_momentos() -> None:
    d = [["exp(-x^2/2)/sqrt(2*pi)", "-oo", "oo"]]
    r = _calc("variable_aleatoria", {"densidad": d, "densidad2": d, "calculo": "convolucion"})
    assert r.exacto["E[Z]"] == "0" and r.exacto["Var(Z)"] == "2"


def test_normal_mas_uniforme_falla_cerrado() -> None:
    """Necesita erf: no hay forma exacta; no se inventa."""
    _falla("variable_aleatoria", {"densidad": [["exp(-x^2/2)/sqrt(2*pi)", "-oo", "oo"]],
                                  "densidad2": [["1", "0", "1"]], "calculo": "convolucion"})


def test_parametros_fuera_de_convolucion_se_rechazan() -> None:
    _falla("variable_aleatoria", {"densidad": [["l*exp(-l*x)", "0", "oo"]],
                                  "calculo": "momentos", "parametros": ["l"]})


def test_parametros_y_constante_a_la_vez_se_rechazan() -> None:
    from academic_core.domain.circuits.mathlab import va_continua as VC

    with pytest.raises((UnsupportedError, ValidationError)):
        VC.lee_densidad([["k*l*exp(-l*x)", "0", "oo"]], "x", "k", None, parametros=["l"])


# ---------------------------------------------------- LGN: uniforme continua

def _irwin_hall_n3(x: float) -> float:
    """CDF de la suma de 3 U[0,1] (fórmula cerrada por tramos)."""
    if x <= 0:
        return 0.0
    if x <= 1:
        return x ** 3 / 6
    if x <= 2:
        return (-2 * x ** 3 + 9 * x ** 2 - 9 * x + 3) / 6
    if x <= 3:
        return 1 - (3 - x) ** 3 / 6
    return 1.0


@pytest.mark.parametrize("x", ["1/2", "1", "3/2", "2", "5/2"])
def test_irwin_hall_contra_formula_cerrada(x) -> None:
    assert abs(float(GN._irwin_hall_cdf(3, Fraction(x))) - _irwin_hall_n3(float(Fraction(x)))) \
        <= 1e-15


def test_irwin_hall_simetria() -> None:
    for n in (5, 20, 61):
        assert GN._irwin_hall_cdf(n, Fraction(n, 2)) == Fraction(1, 2)


def test_uniforme_continua_chebyshev_y_cola_exacta() -> None:
    r = _calc("grandes_numeros", {"ley": "uniforme", "a": 0, "b": 1, "n": 100, "eps": "1/10"})
    assert r.sello.verdict == "verificado"
    assert Fraction(r.exacto["cota"]) == Fraction(1, 12)       # (1/12)/(100·0.01)
    p = float(Fraction(r.exacto["probabilidad_dentro"]))
    assert 11 / 12 <= p <= 1                                    # Chebyshev se cumple
    # aproximación normal (oráculo grosero): P(|Z| < 0.1·√1200) ≈ 0.99947
    assert abs(p - math.erf(0.1 * math.sqrt(1200) / math.sqrt(2))) < 1e-3


def test_uniforme_continua_n_grande_es_solo_numerico() -> None:
    r = _calc("grandes_numeros", {"ley": "uniforme", "a": 0, "b": 1, "n": 1000, "eps": "1/10"})
    assert r.sello.verdict == "solo_numerico"
    assert Fraction(r.exacto["cota_inferior_dentro"]) == Fraction(119, 120)


# ------------------------------------------------------ LGN: cálculos sin ley

def test_tamano_chebyshev_es_el_minimo_por_fuerza_bruta() -> None:
    r = _calc("grandes_numeros", {"calculo": "tamano_chebyshev", "varianza": "4",
                                  "eps": "1/2", "confianza": "0.95"})
    n = r.exacto["n_minimo"]
    ok = lambda k: 1 - Fraction(4) / (k * Fraction(1, 4)) >= Fraction(95, 100)
    assert ok(n) and not ok(n - 1)


def test_tamano_desviacion_es_el_minimo() -> None:
    r = _calc("grandes_numeros", {"calculo": "tamano_desviacion", "desviacion": "2",
                                  "objetivo": "1/3"})
    n = r.exacto["n_minimo"]
    ok = lambda k: Fraction(4) / k < Fraction(1, 9)
    assert ok(n) and not ok(n - 1)


def test_unidades_mezcladas_se_rechazan() -> None:
    _falla("grandes_numeros", {"calculo": "tamano_desviacion", "desviacion": "1.5 m",
                               "objetivo": "0.01"})


def test_chebyshev_intervalo_informativo_y_asimetrico() -> None:
    r = _calc("grandes_numeros", {"calculo": "chebyshev_intervalo", "media": 0,
                                  "varianza": 1, "a": -2, "b": 2})
    assert Fraction(r.exacto["cota_inferior"]) == Fraction(3, 4)
    assert r.exacto["informativa"] is True


# ------------------------------------------------------------- SVD completa

def _matriz_de(texto: str) -> list[list[float]]:
    cols = []
    for col in texto.split("|"):
        col = col.strip()[1:-1]
        cols.append([mx.valor_real(mx.parse(c), {}) for c in col.split(", ")])
    return [list(fila) for fila in zip(*cols)]


@pytest.mark.parametrize("A", [[[1, 2], [2, 4], [3, 6]], [[1, 0, 1], [0, 1, 1]],
                               [[4, 3], [8, 6]]])
def test_svd_completa_ortogonal_y_reconstruye(A) -> None:
    r = _calc("algebra", {"calculo": "svd", "matriz": A, "completa": True})
    sig = [mx.valor_real(mx.parse(s), {}) for s in
           re.search(r"Σ = diag\((.*?)\);", r.exacto).group(1).split(", ")]
    U = _matriz_de(re.search(r"U = \[(.*?)\];", r.exacto).group(1))
    V = _matriz_de(re.search(r"V = \[(.*?)\]", r.exacto).group(1))
    m, n = len(A), len(A[0])
    assert len(U) == m and len(U[0]) == m and len(V) == n and len(V[0]) == n
    for M, k in ((U, m), (V, n)):
        for i in range(k):
            for j in range(k):
                dot = sum(M[f][i] * M[f][j] for f in range(k))
                assert abs(dot - (1 if i == j else 0)) <= 1e-12
    for i in range(m):
        for j in range(n):
            s = sum(U[i][k] * sig[k] * V[j][k] for k in range(len(sig)))
            assert abs(s - A[i][j]) <= 1e-12


# ----------------------------------------------- señales causales no integrables

def test_senal_texto_con_retardo() -> None:
    """u(t−1) ∗ e^(−t)u(t) = (1 − e^(−(t−1)))·u(t−1): fórmula cerrada como oráculo."""
    r = _calc("senales", {"calculo": "convolucion", "x": "u(t-1)", "h": "exp(-t)*u(t)"})
    m = re.match(r"y\(t\) = \[1, ∞\): (.+?);", r.exacto)
    assert m, r.exacto
    Y = mx.parse(m.group(1).replace("·", "*"))
    for t in (1.0, 1.5, 4.0):
        assert abs(mx.valor_real(Y, {"t": t}) - (1 - math.exp(-(t - 1)))) <= 1e-12
    assert "∫y diverge" in r.exacto


def test_senal_pulso_por_escalon() -> None:
    r = _calc("senales", {"calculo": "convolucion", "x": "2*u(t)-2*u(t-1)", "h": "u(t)"})
    assert r.exacto.startswith("y(t) = [0, 1]: 2·t; [1, ∞): 2;")


@pytest.mark.parametrize("x", ["exp(t)*u(t)", "sin(t)*u(t)", "t*u(t)",
                               "exp(-t)*u(t-1)"])
def test_senal_texto_fuera_de_alcance_falla_cerrado(x) -> None:
    _falla("senales", {"calculo": "convolucion", "x": x, "h": "u(t)"})


# ------------------------------------------------------- cotas con refinado

def test_cotas_respeta_orden_explicito() -> None:
    _falla("cotas", {"expr": "pi < 22/7", "orden": 6})


def test_cotas_refina_y_lo_dice_en_la_traza() -> None:
    r = _calc("cotas", {"expr": "pi < 22/7"})
    assert any("cotas.refinado" in str(p) for p in r.traza)


# ------------------------------------------------- verificador: induccion_suma

def _cert(termino: str, cerrada: str, base: int = 1) -> dict:
    return {"certificado": {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_suma", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "base": base,
                  "termino": termino, "cerrada": cerrada}}]}}


@pytest.mark.parametrize("termino,cerrada,base", [
    ("k", "n*(n+1)/2", 1), ("2*k-1", "n^2", 1), ("k^2", "n*(n+1)*(2*n+1)/6", 0),
])
def test_induccion_suma_identidades_clasicas(termino, cerrada, base) -> None:
    r = _calc("verifica_demostracion", _cert(termino, cerrada, base))
    assert r.sello.verdict == "verificado"
    # oráculo: suma por fuerza bruta hasta 40
    T, F = mx.parse(termino), mx.parse(cerrada)
    for n in range(base, 41):
        s = sum(Fraction(mx.valor_real(T, {"k": k})).limit_denominator(1)
                for k in range(base, n + 1))
        assert s == Fraction(mx.valor_real(F, {"n": n})).limit_denominator(1)


@pytest.mark.parametrize("termino,cerrada,base", [
    ("k^3", "(n*(n+1)/2)^2 + 1", 1),      # paso cierto, base falsa
    ("k^3", "(n*(n+1)/2)^2", 2),          # la suma desde 2 no es esa
    ("k^2", "n^3/3", 1),                  # falsa
])
def test_induccion_suma_falsa_se_rechaza(termino, cerrada, base) -> None:
    r = C.calcular(C.Peticion("verifica_demostracion", _cert(termino, cerrada, base)))
    assert r.sello.verdict == "discrepa"


def test_induccion_suma_no_acepta_despues_falso() -> None:
    e = _cert("k", "n*(n+1)/2")
    e["certificado"]["pasos"][0]["despues"] = "falso"
    r = C.calcular(C.Peticion("verifica_demostracion", e))
    assert r.sello.verdict == "discrepa"
