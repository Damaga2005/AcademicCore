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

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import grandes_numeros_base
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


def test_normal_mas_uniforme_sale_con_erf() -> None:
    """Se rechazaba porque no se integraba la campana con una letra en el extremo. La densidad es Φ(z) − Φ(z − 1), con Φ de ``math.erf``."""
    r = C.calcular(C.Peticion("variable_aleatoria", {"densidad": [["exp(-x^2/2)/sqrt(2*pi)", "-oo", "oo"]],
                                                     "densidad2": [["1", "0", "1"]], "calculo": "convolucion"}))
    f = mx.parse(r.exacto["f_Z"].split(" en [")[0])
    normal = lambda t: (1 + math.erf(t / math.sqrt(2))) / 2  # noqa: E731
    for z in (-2.0, -0.5, 0.4, 1.0, 2.5):
        assert mx.valor_real(f, {"z": z}) == pytest.approx(normal(z) - normal(z - 1), abs=1e-12)
    assert r.exacto["E[Z]"].startswith("no calculado")      # la media sigue sin salir, y se dice


def test_parametros_fuera_de_convolucion_se_rechazan() -> None:
    _falla("variable_aleatoria", {"densidad": [["l*exp(-l*x)", "0", "oo"]],
                                  "calculo": "momentos", "parametros": ["l"]})


def test_parametros_y_constante_a_la_vez_se_rechazan() -> None:
    from academic_core.domain.circuits.mathlab import va_densidad

    with pytest.raises((UnsupportedError, ValidationError)):
        va_densidad.lee_densidad([["k*l*exp(-l*x)", "0", "oo"]], "x", "k", None, parametros=["l"])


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
    assert abs(float(grandes_numeros_base._irwin_hall_cdf(3, Fraction(x))) - _irwin_hall_n3(float(Fraction(x)))) \
        <= 1e-15


def test_irwin_hall_simetria() -> None:
    for n in (5, 20, 61):
        assert grandes_numeros_base._irwin_hall_cdf(n, Fraction(n, 2)) == Fraction(1, 2)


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


# =========================================== tercera pasada (2026-12-07, §5 sin no soportados)

# ------------------------------------------- grandes_numeros: extremos_intervalo

@pytest.mark.parametrize("mu,s2,a,b", [(7, 9, 4, 10), (0, 1, -2, 2), (5, 1, 3, 7), (0, 4, -1, 1)])
def test_extremos_intervalo_testigos_cumplen_momentos(mu, s2, a, b) -> None:
    """Oráculo: se recalculan a mano (Fraction) suma, media, varianza y P(a<X<b) de
    cada ley testigo que da el motor; ínfimo = max(0, 1 − σ²/c²) (Chebyshev) cuando
    hay testigo de dos puntos en ±c, y supremo 1 si σ² ≥ (b−μ)(μ−a) no se alcanza."""
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": mu,
                                  "varianza": s2, "a": a, "b": b})
    leyes = [f["ley"] for f in r.exacto["familia_supremo"]]
    if r.exacto["testigo_infimo"]:
        leyes.append(r.exacto["testigo_infimo"])
    if r.exacto["testigo_supremo"]:
        leyes.append(r.exacto["testigo_supremo"])
    for ley in leyes:
        pts = [(Fraction(x), Fraction(p)) for x, p in
               re.findall(r"P\(X = (-?[\d/]+)\) = ([\d/]+)", ley)]
        assert pts and sum(p for _, p in pts) == 1
        m = sum(x * p for x, p in pts)
        assert m == mu and sum((x - m) ** 2 * p for x, p in pts) == s2
    c = Fraction(b - a, 2)
    assert Fraction(r.exacto["infimo"]) == max(Fraction(0), 1 - Fraction(s2) / c ** 2)
    # el supremo nunca pasa de 1 y la familia se acerca a él por debajo
    assert Fraction(r.exacto["supremo"]) <= 1
    ps = [Fraction(f["P"]) for f in r.exacto["familia_supremo"]]
    assert all(p <= Fraction(r.exacto["supremo"]) for p in ps)


def _lp_extremos(mu, s2, a, b, cerrado):
    """Oráculo independiente: programa lineal sobre leyes discretas en una malla fina
    (scipy.optimize.linprog). Toda ley de la malla es admisible, así que el LP da un
    mínimo ≥ el ínfimo verdadero y un máximo ≤ el supremo verdadero."""
    np = pytest.importorskip("numpy")
    optimize = pytest.importorskip("scipy.optimize")

    lo, hi = min(a, mu) - 40, max(b, mu) + 40
    # malla de paso 1/120 (contiene tercios, cuartos, quintos…) más a, b, μ
    xs = np.unique(np.concatenate([np.arange(lo * 120, hi * 120 + 1) / 120, [a, b, mu]]))
    dentro = ((xs >= a) & (xs <= b)) if cerrado else ((xs > a) & (xs < b))
    A = np.vstack([np.ones_like(xs), xs, (xs - mu) ** 2])
    rhs = np.array([1.0, mu, s2])
    res = []
    for signo in (1, -1):
        r = optimize.linprog(signo * dentro.astype(float), A_eq=A, b_eq=rhs,
                             bounds=(0, None), method="highs")
        assert r.status == 0
        res.append(signo * r.fun)
    return res  # [mínimo en la malla, máximo en la malla]


@pytest.mark.parametrize("mu,s2,a,b,cerrado", [
    (7, 9, 4, 11, False), (7, 1, 4, 11, False), (7, 1, 6, 20, False), (7, 4, 6, 20, False),
    (7, 9, 4, 11, True), (7, 1, 4, 11, True), (12, 9, 4, 10, False), (12, 9, 4, 10, True),
    (2, 3, 4, 10, False), (10, 9, 4, 10, False), (7, 12, 4, 11, True), (0, 1, -3, 1, False),
])
def test_extremos_intervalo_general_contra_lp(mu, s2, a, b, cerrado) -> None:
    """Intervalo no simétrico, media fuera e intervalo cerrado: el motor da valores
    exactos con certificado dual; el LP en malla tiene que quedar del lado correcto y
    cerca (malla de paso 1/120 que incluye a, b y μ)."""
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": mu,
                                  "varianza": s2, "a": a, "b": b, "cerrado": cerrado})
    assert r.sello.verdict == "verificado"
    inf, sup = float(Fraction(r.exacto["infimo"])), float(Fraction(r.exacto["supremo"]))
    lp_min, lp_max = _lp_extremos(mu, s2, a, b, cerrado)
    assert lp_min >= inf - 1e-7 and lp_max <= sup + 1e-7
    # alcanzado ⇒ el testigo está en la malla y el LP lo iguala; no alcanzado ⇒ cerca
    assert abs(lp_min - inf) <= (1e-6 if r.exacto["infimo_alcanzado"] else 0.05)
    assert abs(lp_max - sup) <= (1e-6 if r.exacto["supremo_alcanzado"] else 0.05)
    for f in r.exacto["familia_infimo"]:
        assert Fraction(f["P"]) > Fraction(r.exacto["infimo"])
    for f in r.exacto["familia_supremo"]:
        assert Fraction(f["P"]) < Fraction(r.exacto["supremo"])


def test_extremos_intervalo_cantelli_y_selberg() -> None:
    """Fórmulas cerradas conocidas: un lado (Cantelli) 1 − σ²/(σ² + d²) y dos lados
    (Selberg) 1 − (4σ² + (d₂ − d₁)²)/(d₁ + d₂)²."""
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": 7,
                                  "varianza": 1, "a": 4, "b": 11})
    assert Fraction(r.exacto["infimo"]) == 1 - Fraction(1, 1 + 9)
    r = _calc("grandes_numeros", {"calculo": "extremos_intervalo", "media": 7,
                                  "varianza": 9, "a": 4, "b": 11})
    assert Fraction(r.exacto["infimo"]) == 1 - Fraction(4 * 9 + 1, 49)
    assert r.exacto["certificados"]


@pytest.mark.parametrize("entrada", [
    {"media": 7, "varianza": 0, "a": 4, "b": 10},     # varianza nula
    {"media": 7, "varianza": 9, "a": 10, "b": 4},     # intervalo vacío
])
def test_extremos_intervalo_fuera_de_alcance_falla_cerrado(entrada) -> None:
    _falla("grandes_numeros", {"calculo": "extremos_intervalo", **entrada})


# -------------------------------------------- verificador: induccion_producto

def _cert_prod(termino, cota, relacion, base=1, inicio=0) -> dict:
    return {"certificado": {"tesis": "verdadero", "pasos": [{
        "regla": "induccion_producto", "despues": "verdadero",
        "antes": {"var": "n", "indice": "k", "inicio": inicio, "base": base,
                  "termino": termino, "cota": cota, "relacion": relacion}}]}}


def _producto(termino: str, inicio: int, n: int) -> Fraction:
    T, p = mx.parse(termino), Fraction(1)
    for k in range(inicio, n + 1):
        p *= Fraction(mx.valor_real(T, {"k": k})).limit_denominator(10 ** 6)
    return p


def _cota_exacta(cota: str, n: int) -> Fraction:
    """F(n) exacta con Fraction y math.factorial (independiente de mvexpr)."""
    texto = re.sub(r"\(n([+-]\d+)?\)!", lambda m: f"factorial(n{m.group(1) or ''})", cota)
    texto = texto.replace("n!", "factorial(n)").replace("^", "**")
    return Fraction(eval(texto, {"factorial": lambda x: Fraction(math.factorial(int(x))),
                                 "n": Fraction(n)}))


@pytest.mark.parametrize("termino,cota,rel,base,inicio", [
    ("(2*k+1)/(2*k+2)", "1/(2*n+2)", ">=", 1, 0),
    ("(k+1)/k", "n+1", "=", 1, 1),             # telescópico
    ("(k+1)/k", "2", ">=", 1, 1),
    ("(k+2)/k", "(n+1)*(n+2)/2", "=", 1, 1),
    ("2", "2^n", "=", 1, 1),
    ("k", "n!", "=", 1, 1),
    ("k", "2^(n-1)", ">=", 1, 1),              # n! >= 2^(n-1)
    ("k", "2^n", ">=", 4, 1),                  # n! >= 2^n desde 4
    ("2*k", "2^n*n!", "=", 1, 1),
    ("k+1", "(n+1)!", "=", 1, 1),
    ("1/2", "2^(-n)", "=", 1, 1),
    ("4", "2^(2*n)", "=", 1, 1),
    ("k/(k+1)", "n!/(n+1)!", "=", 1, 1),
])
def test_induccion_producto_cierta(termino, cota, rel, base, inicio) -> None:
    r = _calc("verifica_demostracion", _cert_prod(termino, cota, rel, base, inicio))
    assert r.sello.verdict == "verificado"
    # oráculo: producto por fuerza bruta hasta 30
    for n in range(base, 31):
        p = _producto(termino, inicio, n)
        f = _cota_exacta(cota, n)
        assert p == f if rel == "=" else p >= f


@pytest.mark.parametrize("termino,cota,rel,base,inicio", [
    ("(2*k+1)/(2*k+2)", "1/(n+1)", ">=", 1, 0),          # falsa en la base
    ("(2*k+1)/(2*k+2)", "1/(2*n+2)", "<=", 1, 0),        # falsa
    ("(k+1)/k", "n", "=", 1, 1),                          # falsa
    ("1/(k-2)", "1", "<=", 1, 1),                         # término con k = 2 en el polo
    # cierta (n+1 ≥ (n+1)²/(n+2)) pero el paso inductivo no cierra: no se da por probada
    ("(k+1)/k", "(n+1)^2/(n+2)", ">=", 1, 1),
    ("k", "2^n", ">=", 1, 1),                  # falsa en la base (1 < 2)
    ("k", "2^n", "=", 1, 1),                   # falsa
    ("k", "2^(n/2)", "=", 1, 1),               # exponente no entero: fuera de alcance
    ("k", "(-2)^n", "=", 1, 1),                # base negativa: fuera de alcance
])
def test_induccion_producto_falsa_o_no_inductiva_se_rechaza(termino, cota, rel, base, inicio) -> None:
    r = C.calcular(C.Peticion("verifica_demostracion",
                              _cert_prod(termino, cota, rel, base, inicio)))
    assert r.sello.verdict == "discrepa"


def test_induccion_producto_no_acepta_despues_falso() -> None:
    e = _cert_prod("(2*k+1)/(2*k+2)", "1/(2*n+2)", ">=")
    e["certificado"]["pasos"][0]["despues"] = "falso"
    assert C.calcular(C.Peticion("verifica_demostracion", e)).sello.verdict == "discrepa"


# ------------------------------------------------------ campos: corte de guía

@pytest.mark.parametrize("a,modo", [("a", 1), ("a", 2), ("d", 3), ("0.02", 1), ("3", 2)])
def test_corte_guia_anula_la_dispersion(a, modo) -> None:
    """Oráculo: β² = (ω/c)² − (nπ/a)² se anula en ω_c y f_c = ω_c/(2π)."""
    r = _calc("campos", {"calculo": "corte", "a": a, "modo": modo})
    w, f = mx.parse(r.exacto["omega_corte"]), mx.parse(r.exacto["f_corte"])
    for av in ((0.01, 1.0, 7.5) if a.isalpha() else (float(Fraction(a)),)):
        for c in (1.0, 3.0e8):
            env = {"c": c, **({a: av} if a.isalpha() else {})}
            wc = mx.valor_real(w, env)
            assert abs(wc - modo * math.pi * c / av) <= 1e-12 * wc
            assert abs(mx.valor_real(f, env) - wc / (2 * math.pi)) <= 1e-12 * wc


@pytest.mark.parametrize("a", ["-1", "0", "c", "pi", "a+b"])
def test_corte_guia_anchura_invalida(a) -> None:
    _falla("campos", {"calculo": "corte", "a": a})


# ---------------------------------------------- distribucion: criba simbólica

@pytest.mark.parametrize("expr,f,oficial", [
    ("delta(t-a)", "f(t)", "f(t-a)"),
    ("delta(t)", "g(t)", "g(t)"),
    ("delta(t-a)+2*delta(t+b)", "f(t)", "f(t-a)+2*(f(t+b))"),
    ("delta(2*t-a)", "f(t)", "1/2*(f(t-a/2))"),          # δ(αx) = δ(x)/|α|
    ("-3*delta(-2*t+a)", "f(t)", "-3/2*(f(t-a/2))"),
    ("delta(a-t)", "f(t)", "f(t-a)"),
    ("t*delta(t-a)", "f(t)", "a*(f(t-a))"),              # g(t)δ(t−a) = g(a)δ(t−a)
    ("exp(t)*delta(t-a)", "f(t)", "exp(a)*(f(t-a))"),
    ("delta'(t-a)", "f(t)", "f'(t-a)"),                   # f ∗ δ′ = f′
    ("delta''(t-a)", "f(t)", "f''(t-a)"),
    ("t^2*delta'(t-a)", "f(t)", "a^2*(f'(t-a))-(2*a)*(f(t-a))"),   # Leibniz
    ("(1/2)*delta''(3*t+b)", "f(t)", "1/54*(f''(t+b/3))"),         # 1/(|α|α²)
    ("delta'(t-a)", "sin(t)", "cos(t-a)"),
])
def test_criba_simbolica(expr, f, oficial) -> None:
    r = _calc("distribucion", {"calculo": "convolucion", "expr": expr, "f": f})
    assert r.sello.verdict == "verificado"
    assert r.exacto.replace(" ", "") == oficial


@pytest.mark.parametrize("expr", ["delta(t*a)", "delta(t^2-a)", "delta(t-a)*delta(t-b)",
                                  "delta" + "'" * 4 + "(t-a)"])
def test_criba_simbolica_fuera_de_alcance(expr) -> None:
    _falla("distribucion", {"calculo": "convolucion", "expr": expr, "f": "f(t)"})


# ------------------------------------------------- cotas: exp, potencias, √

@pytest.mark.parametrize("expr", ["e^pi", "pi^e", "exp(1)", "exp(-3/2)", "2^sqrt(2)",
                                  "sqrt(1/4)", "sqrt(2)", "ln(2)", "exp(pi)"])
def test_enclosure_contiene_el_valor_de_mpmath(expr) -> None:
    """Oráculo: mpmath a 50 dígitos; el intervalo exacto (orden 14) tiene que
    contenerlo y medir menos de 1e-9 relativo."""
    mpmath = pytest.importorskip("mpmath")
    from academic_core.domain.circuits.mathlab import cotas_racionales as CR

    mpmath.mp.dps = 50
    v = mpmath.mpmathify(eval(expr.replace("^", "**"), {
        "e": mpmath.e, "pi": mpmath.pi, "exp": mpmath.exp, "sqrt": mpmath.sqrt,
        "ln": mpmath.log}))
    enc = CR.enclosure(expr, 14)
    lo = mpmath.mpf(enc.lo.numerator) / enc.lo.denominator
    hi = mpmath.mpf(enc.hi.numerator) / enc.hi.denominator
    assert lo <= v <= hi and hi - lo < mpmath.mpf("1e-9") * max(1, abs(v))


def test_cotas_sqrt_un_cuarto_regresion() -> None:
    """Antes √(1/4) se acotaba mal y «sqrt(1/4) > 1» salía demostrada."""
    assert "falsa" in _calc("cotas", {"expr": "sqrt(1/4) > 1"}).exacto
    assert "demostrada" in _calc("cotas", {"expr": "sqrt(1/4) = 1/2"}).exacto


def test_cotas_decimal_exacto_y_forma_desconocida() -> None:
    assert "demostrada" in _calc("cotas", {"expr": "exp(1) > 2.718"}).exacto
    assert "falsa" in _calc("cotas", {"expr": "exp(1) > 2.719"}).exacto
    _falla("cotas", {"expr": "sin(1) < 1"})


# ---------------------------------------------- limite: aviso de lado por dominio

def test_limite_avisa_cuando_el_dominio_impone_un_lado() -> None:
    r = _calc("limite", {"expr": "sqrt(x)", "punto": "0"})
    assert r.exacto == "0" and any("por la derecha" in a for a in r.avisos)
    r = _calc("limite", {"expr": "sqrt(x)", "punto": "4"})
    assert r.exacto == "2" and not r.avisos
    r = _calc("limite", {"expr": "sqrt(x)", "punto": "0", "lado": "+"})
    assert not r.avisos


# ============================== cuarta pasada: semirrectas y regresión del escalón

def _lp_semirrecta(mu, s2, a, cerrado, signo):
    """LP en malla (paso 1/120) para I = [a, ∞)/(a, ∞) (signo 1) o (−∞, a]/(−∞, a) (−1)."""
    np = pytest.importorskip("numpy")
    optimize = pytest.importorskip("scipy.optimize")
    lo, hi = min(a, mu) - 60, max(a, mu) + 60
    xs = np.unique(np.concatenate([np.arange(lo * 120, hi * 120 + 1) / 120, [a, mu]]))
    if signo > 0:
        dentro = (xs >= a) if cerrado else (xs > a)
    else:
        dentro = (xs <= a) if cerrado else (xs < a)
    A = np.vstack([np.ones_like(xs), xs, (xs - mu) ** 2])
    out = []
    for sg in (1, -1):
        r = optimize.linprog(sg * dentro.astype(float), A_eq=A, b_eq=np.array([1.0, mu, s2]),
                             bounds=(0, None), method="highs")
        assert r.status == 0
        out.append(sg * r.fun)
    return out


@pytest.mark.parametrize("mu,s2,a,cerrado,signo", [
    (200, 49, 235, True, 1), (200, 49, 235, False, 1), (7, 9, 4, False, 1), (7, 9, 4, True, 1),
    (200, 49, 165, True, -1), (7, 9, 10, False, -1), (7, 9, 4, True, -1), (7, 9, 7, True, 1),
])
def test_extremos_semirrecta_contra_lp_y_cantelli(mu, s2, a, cerrado, signo) -> None:
    entrada = {"calculo": "extremos_intervalo", "media": mu, "varianza": s2, "cerrado": cerrado,
               "a": a if signo > 0 else "-oo", "b": "oo" if signo > 0 else a}
    r = _calc("grandes_numeros", entrada)
    inf, sup = Fraction(r.exacto["infimo"]), Fraction(r.exacto["supremo"])
    d = Fraction(abs(mu - a))
    fuera = (mu < a) if signo > 0 else (mu > a)
    if fuera:                                         # Cantelli por el lado de I
        assert inf == 0 and sup == s2 / (s2 + d * d)
    elif d > 0:
        assert sup == 1 and inf == 1 - s2 / (s2 + d * d)
    lp_min, lp_max = _lp_semirrecta(mu, s2, a, cerrado, signo)
    assert lp_min >= float(inf) - 1e-7 and lp_max <= float(sup) + 1e-7
    assert abs(lp_min - float(inf)) <= (1e-6 if r.exacto["infimo_alcanzado"] else 0.05)
    assert abs(lp_max - float(sup)) <= (1e-6 if r.exacto["supremo_alcanzado"] else 0.05)


def test_extremos_recta_entera_se_rechaza() -> None:
    _falla("grandes_numeros", {"calculo": "extremos_intervalo", "media": 0, "varianza": 1,
                               "a": "-oo", "b": "oo"})


@pytest.mark.parametrize("f,expr,t0", [("u(t)", "delta(t-3)", 3), ("u(t)", "delta(t-a)", None),
                                       ("exp(-t)*u(t)", "delta(t-3)", 3)])
def test_convolucion_con_escalon_no_se_toma_por_abstracta(f, expr, t0) -> None:
    """Regresión (cuarta pasada): «u(t)» se tomaba por función abstracta, la criba
    derivaba el escalón y fallaba con NO_RULE."""
    r = _calc("distribucion", {"calculo": "convolucion", "expr": expr, "f": f})
    assert r.sello.verdict == "verificado" and "heaviside" in r.exacto
    if t0 is not None:
        e = mx.parse(r.exacto)
        assert mx.valor_real(e, {"t": t0 - 0.5}) == 0 and mx.valor_real(e, {"t": t0 + 0.5}) > 0


# ============================== entrada abstracta ∗ núcleo a trozos; sumas con «∗»

def _evalua_resultado_abstracto(texto: str, t0: float, x) -> float:
    """Evalúa con scipy el texto del motor «Σ [c*]∫_{L}^{U} [(K)·]x(s) ds + c*x(t − p)»
    sustituyendo x por una función concreta (oráculo independiente del motor)."""
    integrate = pytest.importorskip("scipy.integrate")
    total = 0.0
    for signo, termino in re.findall(r"(^|[+-])\s*([^+-]*∫[^∫]*?ds|[^+-]*x\([^)]*\))", texto.replace(" - ", " -").replace(" + ", " +")):
        sg = -1.0 if signo == "-" else 1.0
        m = re.match(r"(?:([\d/]+)\*)?∫_\{(.+?)\}\^\{(.+?)\}\s*(?:\((.+)\)·)?x\(s\)\s*ds", termino.strip())
        if m:
            c = float(Fraction(m.group(1))) if m.group(1) else 1.0
            lim = lambda q: {"-∞": -math.inf, "+∞": math.inf}.get(q, None)
            L = lim(m.group(2)) if lim(m.group(2)) is not None else \
                float(eval(m.group(2).replace("t", f"({t0})")))
            U = lim(m.group(3)) if lim(m.group(3)) is not None else \
                float(eval(m.group(3).replace("t", f"({t0})")))
            K = (lambda s_: mx.valor_real(mx.parse(m.group(4)), {"t": t0, "s": s_})) \
                if m.group(4) else (lambda s_: 1.0)
            total += sg * c * integrate.quad(lambda s_: K(s_) * x(s_), L, U, limit=200)[0]
            continue
        m = re.match(r"x\(t(?: - ([\d/]+))?\)", termino.strip())
        assert m, termino
        total += sg * x(t0 - (float(Fraction(m.group(1))) if m.group(1) else 0.0))
    return total


@pytest.mark.parametrize("h, hfun, soporte", [
    ("u(t)", lambda l: 1.0, (0, math.inf)),
    ("u(t)-u(t-1)", lambda l: 1.0, (0, 1)),
    ("exp(-t)*u(t)", lambda l: math.exp(-l), (0, math.inf)),
    ("3*u(t-1)-3*u(t-2)", lambda l: 3.0, (1, 2)),
    ("t*u(t)-t*u(t-2)", lambda l: l, (0, 2)),
])
def test_convolucion_entrada_abstracta_contra_definicion(h, hfun, soporte) -> None:
    """Oráculo: (x ∗ h)(t) = ∫ h(λ) x(t − λ) dλ con scipy, para x concretas."""
    integrate = pytest.importorskip("scipy.integrate")
    r = _calc("distribucion", {"calculo": "convolucion", "expr": h, "f": "x(t)"})
    assert r.sello.verdict == "verificado" and "∫" in r.exacto
    for x in (lambda s_: math.exp(-s_ * s_), lambda s_: 1.0 / (1.0 + s_ * s_) ** 2):
        for t0 in (-0.7, 0.3, 2.5):
            directo = integrate.quad(lambda l: hfun(l) * x(t0 - l), *soporte, limit=200)[0]
            assert abs(_evalua_resultado_abstracto(r.exacto, t0, x) - directo) <= 1e-7


def test_convolucion_entrada_abstracta_con_impulso_y_tramo() -> None:
    r = _calc("distribucion", {"calculo": "convolucion", "expr": "delta(t-1)+u(t)", "f": "x(t)"})
    assert r.exacto.replace(" ", "") == "∫_{-∞}^{t}x(s)ds+x(t-1)"


@pytest.mark.parametrize("expr, oficial", [
    ("u(t) ∗ delta(t-3) - u(t-4) ∗ delta(t+1)", "0"),
    ("(u(t)-u(t-1)) ∗ (u(t)-u(t-1))", "t en (0, 1) + -t + 2 en (1, 2)"),   # triángulo
    ("(u(t)-u(t-2)) ∗ delta'(t)", "δ(t) − δ(t − 2)"),
    ("-u(t) ∗ delta(t-3)", "-1 en (3, +∞)"),
])
def test_suma_de_convoluciones(expr, oficial) -> None:
    """Oráculos: identidades conocidas (desplazamiento, pulso ∗ pulso = triángulo,
    pulso ∗ δ′ = derivada del pulso)."""
    r = _calc("distribucion", {"calculo": "convolucion", "expr": expr})
    assert r.sello.verdict == "verificado" and r.exacto == oficial


@pytest.mark.parametrize("expr", ["u(t) ∗ delta(t-3) - u(t-4)", "u(t) ∗ u(t)", "∗ delta(t)"])
def test_suma_de_convoluciones_falla_cerrada(expr) -> None:
    _falla("distribucion", {"calculo": "convolucion", "expr": expr})


# ============================== «Límites que quedan» (2026-12-07, sexta pasada)

def _esc(v: float) -> float:
    return 1.0 if v > 0 else 0.0


@pytest.mark.parametrize("expr, fun", [
    ("3*(u(t-1)-u(t-2))", lambda t: 3 * (_esc(t - 1) - _esc(t - 2))),
    ("t*(u(t)-u(t-2))", lambda t: t * (_esc(t) - _esc(t - 2))),
    ("-(u(t)-u(t-1))*exp(-t)", lambda t: -(_esc(t) - _esc(t - 1)) * math.exp(-t)),
    ("2*(u(t)+3*(u(t-1)-u(t-5)))", lambda t: 2 * (_esc(t) + 3 * (_esc(t - 1) - _esc(t - 5)))),
    ("(u(t)-u(t-1))*(u(t)-u(t-2))", lambda t: (_esc(t) - _esc(t - 1)) * (_esc(t) - _esc(t - 2))),
])
def test_leer_factor_por_suma_de_escalones(expr, fun) -> None:
    """Oráculo: la expresión sin desarrollar evaluada en Python en puntos fuera de los saltos."""
    r = _calc("distribucion", {"calculo": "leer", "expr": expr})
    assert r.sello.verdict == "verificado"
    from academic_core.domain.circuits.mathlab import distribuciones_convolucion
    from academic_core.domain.circuits.mathlab import distribuciones_lectura
    from academic_core.domain.circuits.mathlab.trace import Trace
    D = distribuciones_lectura.leer(expr, "t", Trace())
    for t0 in (-1.5, 0.3, 0.7, 1.4, 1.9, 2.6, 4.2, 6.1):
        assert abs(distribuciones_convolucion._valor_en(D, "t", t0) - fun(t0)) <= 1e-12, t0


def test_leer_factor_por_suma_con_delta() -> None:
    from academic_core.domain.circuits.mathlab import distribuciones_convolucion
    from academic_core.domain.circuits.mathlab import distribuciones_lectura
    from academic_core.domain.circuits.mathlab.trace import Trace
    D = distribuciones_lectura.leer("2*(u(t)+3*(delta(t-1)-u(t-5)))", "t", Trace())
    assert [(i.posicion.x, mx.valor_real(i.area, {})) for i in D.impulsos] == [(1.0, 6.0)]


_TERM_INT = re.compile(r"(?:(\S+)\*)?∫_\{(.+?)\}\^\{(.+?)\}\s*(?:\((.+?)\)·)?x\(s\)\s*ds")
_TERM_X = re.compile(r"(?:(\S+)\*\()?x\(([^()]*(?:\([^()]*\))?[^()]*)\)\)?")


def _evalua_con_letras(texto: str, t0: float, valores: dict, x) -> float:
    """Evalúa con scipy el texto del motor con letras sustituidas por ``valores``."""
    integrate = pytest.importorskip("scipy.integrate")
    amb = {"t": t0, **valores}
    num = lambda q: mx.valor_real(mx.parse(q), amb)
    total, usados = 0.0, []

    def signo(i):
        prev = texto[:i].rstrip()
        return -1.0 if prev.endswith("-") else 1.0
    for m in _TERM_INT.finditer(texto):
        c = num(m.group(1)) if m.group(1) else 1.0
        lim = lambda q: {"-∞": -math.inf, "+∞": math.inf}.get(q) if q in ("-∞", "+∞") else num(q)
        K = (lambda s_: mx.valor_real(mx.parse(m.group(4)), {**amb, "s": s_})) \
            if m.group(4) else (lambda s_: 1.0)
        total += signo(m.start()) * c * integrate.quad(lambda s_: K(s_) * x(s_),
                                                       lim(m.group(2)), lim(m.group(3)),
                                                       limit=200)[0]
        usados.append((m.start(), m.end()))
    resto = texto
    for a, b in reversed(usados):
        resto = resto[:a] + " " * (b - a) + resto[b:]
    for m in _TERM_X.finditer(resto):
        if m.group(2) == "s":
            continue
        c = num(m.group(1)) if m.group(1) else 1.0
        total += signo(m.start()) * c * x(num(m.group(2)))
    return total


@pytest.mark.parametrize("h, hfun, valores", [
    ("u(t-a)-u(t-b)", lambda l, v: _esc(l - v["a"]) - _esc(l - v["b"]), {"a": 0.5, "b": 2.0}),
    ("u(t-a)-u(t-b)", lambda l, v: _esc(l - v["a"]) - _esc(l - v["b"]), {"a": 2.0, "b": 0.5}),
    ("k*exp(-a*t)*u(t)", lambda l, v: v["k"] * math.exp(-v["a"] * l) * _esc(l),
     {"a": 0.8, "k": -1.7}),
    ("A*(u(t+T/2)-u(t-T/2))", lambda l, v: v["A"] * (_esc(l + v["T"] / 2) - _esc(l - v["T"] / 2)),
     {"A": 2.5, "T": 1.2}),
    ("exp(t)*u(a-t)", lambda l, v: math.exp(l) * _esc(v["a"] - l), {"a": 0.4}),
    ("3*(u(t-a)-u(t-2*a))", lambda l, v: 3 * (_esc(l - v["a"]) - _esc(l - 2 * v["a"])),
     {"a": 0.9}),
])
def test_convolucion_abstracta_con_letras_contra_definicion(h, hfun, valores) -> None:
    """Oráculo: ∫ h(λ)·x(t − λ) dλ con scipy y las letras sustituidas después."""
    integrate = pytest.importorskip("scipy.integrate")
    r = _calc("distribucion", {"calculo": "convolucion", "expr": h, "f": "x(t)"})
    assert r.sello.verdict == "verificado" and "∫" in r.exacto
    for x in (lambda s_: math.exp(-s_ * s_), lambda s_: 1.0 / (1.0 + s_ * s_) ** 2):
        for t0 in (-0.7, 0.3, 2.5):
            directo = integrate.quad(lambda l: hfun(l, valores) * x(t0 - l), -40, 40,
                                     points=[-3, -1, -0.6, 0, 0.4, 0.5, 0.6, 0.9, 1.8, 2],
                                     limit=400)[0]
            assert abs(_evalua_con_letras(r.exacto, t0, valores, x) - directo) <= 1e-6, (t0, r.exacto)


def test_convolucion_abstracta_con_letras_e_impulso() -> None:
    r = _calc("distribucion", {"calculo": "convolucion", "expr": "c*delta(t-a)+u(t-b)",
                               "f": "x(t)"})
    assert r.exacto.replace(" ", "") == "∫_{-∞}^{t-b}x(s)ds+c*(x(t-a))"


@pytest.mark.parametrize("h", ["u(t-a)*u(t-b)", "u(t^2-a)", "u(a*t)", "delta(t^2-a)"])
def test_convolucion_abstracta_con_letras_falla_cerrada(h) -> None:
    _falla("distribucion", {"calculo": "convolucion", "expr": h, "f": "x(t)"})


def test_convolucion_abstracta_posicion_solo_numerica() -> None:
    """u(t³ + t − 1): la raíz no tiene forma cerrada racional; el sello baja a
    solo_numerico y el límite coincide con la raíz calculada por brentq (scipy)."""
    optimize = pytest.importorskip("scipy.optimize")
    r = _calc("distribucion", {"calculo": "convolucion", "expr": "u(t^3+t-1)", "f": "x(t)"})
    assert r.sello.verdict == "solo_numerico"
    assert any("12 cifras" in a for a in r.avisos)
    m = re.fullmatch(r"∫_\{-∞\}\^\{t - ([\d.]+)\} x\(s\) ds", r.exacto)
    assert m, r.exacto
    raiz = optimize.brentq(lambda t: t ** 3 + t - 1, 0, 1)
    assert abs(float(m.group(1)) - raiz) <= 1e-11
