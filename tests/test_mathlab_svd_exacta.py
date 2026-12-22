# SPDX-License-Identifier: MIT
"""ML-3 (2026-11-19): SVD reducida exacta con U y V sobre ℚ(√d).

Cobertura de este fichero:

- el caso nominal ``[[1,1],[1,0]]`` (AᵀA con espectro (3±√5)/2), con las
  identidades AᵀA·V = V·Σ², UᵀU = I, VᵀV = I y U·Σ·Vᵀ = A comprobadas en el
  test con aritmética algebraica propia (torres de raíces escritas aquí,
  independientes de ``algebraico.Torre``/``Elem``);
- un 2×2 con raíces anidadas que no caben en ℚ(√d), otro 3×3 mixto, uno
  rank-deficient y uno con autovalor irracional repetido;
- regresión del espectro racional (camino antiguo intacto) y calculadora;
- fallo cerrado (UnsupportedError / ValidationError) para espectro de grado
  superior, complejo simulado y entrada inválida, además del guardo
  DISCREPANT cuando el núcleo devuelve un vector que no anula AᵀA − λI.

Oráculo: los σ se contrastan con el cálculo a mano (Decimal a 60 cifras) y
NumPy cuando está disponible; las identidades exactas usan solo Fraction y
las raíces que el propio test construye, no las del motor.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

from academic_core.domain.circuits.mathlab import algebra_lineal as AL
from academic_core.domain.circuits.mathlab import descomposicion_svd  # donde vive svd: ahí se sustituye
from academic_core.domain.circuits.mathlab import numeros_algebraicos as ALG
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

try:
    import numpy as np
except ImportError:  # NumPy es solo una segunda vía; el oráulo exacto basta
    np = None


# ---------------------------------------------------------------------------
# oráculo exacto independiente: ℚ(√r₁, √r₂, …) con coeficientes Fraction
# ---------------------------------------------------------------------------

class Campo:
    """Torre cuadrática del test. ``rads[i]`` es el radicando i escrito con
    los 2^i coeficientes de la torre anterior (longitud 1 para ℚ, 2 para ℚ(√r₁))."""

    def __init__(self, rads=()):
        self.rads = tuple(rads)

    @property
    def grado(self) -> int:
        return 1 << len(self.rads)

    def __eq__(self, otro) -> bool:
        return isinstance(otro, Campo) and self.rads == otro.rads

    def __hash__(self) -> int:
        return hash(self.rads)


Q = Campo()

# El motor escribe las raíces conjugadas con su propio radicando; el test las
# reescribe con las identidades exactas nv₊·nv₋ = 5 y λ₊·λ₋ = 1 (para d = 5),
# y nv₊·nv₋ = 221/49 y λ₊·λ₋ = 4 (para d = 221). Así todos los radicales
# caen en una sola torre: sin coeficientes que se anulen por dependencia.
_ALIAS = {
    "5/2 - 1/2*sqrt(5)": "sqrt(5)/sqrt(5/2 + 1/2*sqrt(5))",
    "3/2 - 1/2*sqrt(5)": "1/sqrt(3/2 + 1/2*sqrt(5))",
    "221/98 + 5/98*sqrt(221)": "sqrt(221)/7/sqrt(221/98 - 5/98*sqrt(221))",
    "15 - sqrt(221)": "2/sqrt(15 + sqrt(221))",
}


def _promover(x, T):
    t, c = x
    if t == T:
        return c
    assert T.rads[:len(t.rads)] == t.rads
    return c + (Fraction(0),) * (T.grado - len(c))


def _reindex(vec, mapping, niveles):
    """Coeficientes sobre los generadores ``mapping`` reescritos en una torre
    de ``niveles`` generadores (cada generador de la fuente va a su nivel)."""
    out = [Fraction(0)] * (1 << niveles)
    for k, c in enumerate(vec):
        if not c:
            continue
        destino = 0
        for b, lvl in enumerate(mapping):
            if k & (1 << b):
                destino |= 1 << lvl
        out[destino] += c
    return tuple(out)


def _promover_par(x, y):
    """Torre común para dos elementos, aunque traigan raíces distintas: se
    conserva el prefijo compartido y se añaden los radicandos nuevos uno a uno,
    reindexando los coeficientes de cada elemento."""
    A, B = x[0], y[0]
    if A == B:
        return A, x[1], y[1]
    p = 0
    while p < min(len(A.rads), len(B.rads)) and A.rads[p] == B.rads[p]:
        p += 1
    rads = list(A.rads)
    mapB = list(range(len(B.rads)))
    for i in range(p, len(B.rads)):
        vec = _reindex(B.rads[i], mapB, len(rads))
        ancho = 1 << len(rads)

        def relleno(r):
            return r + (Fraction(0),) * (ancho - len(r))

        ya = next((k for k, r in enumerate(rads) if relleno(r) == vec), None)
        if ya is None:
            rads.append(vec)
            mapB[i] = len(rads) - 1
        else:
            mapB[i] = ya           # raíz repetida: no se añade dos veces
    T = Campo(rads)
    return T, _reindex(x[1], list(range(len(A.rads))), len(rads)), \
        _reindex(y[1], mapB, len(rads))


def _mul(T, a, b):
    assert len(a) == len(b) == T.grado, (T.rads, a, b)
    if not T.rads:
        return (a[0] * b[0],)
    h = T.grado // 2
    sub = Campo(T.rads[:-1])
    rad = T.rads[-1]
    lo = _mul(sub, a[:h], b[:h])
    hi = tuple(x + y for x, y in zip(_mul(sub, a[:h], b[h:]),
                                     _mul(sub, a[h:], b[:h])))
    dd = _mul(sub, _mul(sub, rad, a[h:]), b[h:])
    return tuple(x + y for x, y in zip(lo, dd)) + hi


def _inv(T, a):
    n = T.grado
    columnas = [_mul(T, a, tuple(Fraction(int(k == j)) for k in range(n)))
                for j in range(n)]
    m = [[columnas[j][i] for j in range(n)] + [Fraction(int(i == 0))]
         for i in range(n)]
    for col in range(n):
        piv = next((r for r in range(col, n) if m[r][col]), None)
        assert piv is not None
        m[col], m[piv] = m[piv], m[col]
        k = 1 / m[col][col]
        m[col] = [v * k for v in m[col]]
        for r in range(n):
            if r != col and m[r][col]:
                f = m[r][col]
                m[r] = [v - f * w for v, w in zip(m[r], m[col])]
    return tuple(row[-1] for row in m)


def _suma(x, y, signo=1):
    T, a, b = _promover_par(x, y)
    return (T, tuple(u + signo * v for u, v in zip(a, b)))


def _mulx(x, y):
    T, a, b = _promover_par(x, y)
    return (T, _mul(T, a, b))


def _divx(x, y):
    T, a, b = _promover_par(x, y)
    return (T, _mul(T, a, _inv(T, b)))


def parsear(e, T=Q):
    """mx.Expr → (Campo, coeficientes); reconoce Num/Neg/Add/Sub/Mul/Div/
    Pow/Root y nada más. Una forma fuera de aquí revienta en vez de aproximar."""
    if isinstance(e, Fraction):
        return (T, (e,) + (Fraction(0),) * (T.grado - 1))
    if isinstance(e, mx.Num):
        return parsear(e.value, T)
    if isinstance(e, mx.Neg):
        x = parsear(e.arg, T)
        return (x[0], tuple(-v for v in x[1]))
    if isinstance(e, (mx.Add, mx.Sub)):
        return _suma(parsear(e.left, T), parsear(e.right, T),
                     1 if isinstance(e, mx.Add) else -1)
    if isinstance(e, mx.Mul):
        return _mulx(parsear(e.left, T), parsear(e.right, T))
    if isinstance(e, mx.Div):
        return _divx(parsear(e.left, T), parsear(e.right, T))
    if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num) \
            and e.exponent.value.denominator == 1 and 0 <= e.exponent.value <= 8:
        x = parsear(e.base, T)
        for _ in range(int(e.exponent.value)):
            x = _mulx(x, x)
        return x
    if isinstance(e, mx.Root) and e.degree == 2:
        alias = _ALIAS.get(mx.text(e.radicand))
        if alias is not None:
            return parsear(mx.parse(alias), T)
        Trad, rad = parsear(e.radicand, T)
        for i, r in enumerate(Trad.rads):
            if r == rad:
                return (Trad, tuple(Fraction(int(k == (1 << i)))
                                    for k in range(Trad.grado)))
        assert len(rad) == Trad.grado
        nuevo = Campo(Trad.rads + (rad,))
        coefs = [Fraction(0)] * nuevo.grado
        coefs[Trad.grado] = Fraction(1)
        return (nuevo, tuple(coefs))
    raise AssertionError(f"expresión fuera del oráculo: {e!r}")


def _valor(vec, gens):
    total = Decimal(0)
    for k, c in enumerate(vec):
        if not c:
            continue
        prod = Decimal(1)
        for b, g in enumerate(gens):
            if k & (1 << b):
                prod *= g
        total += (Decimal(c.numerator) / Decimal(c.denominator)) * prod
    return total


def decimal_de(e):
    T, c = parsear(e)
    gens = []
    for rad in T.rads:
        gens.append(_valor(rad, gens).sqrt())
    return _valor(c, gens)


def es_cero(e) -> bool:
    """Igualdad a cero EXACTA: todos los coeficientes de la torre son 0."""
    return all(v == 0 for v in parsear(e)[1])


def suma_mx(terminos):
    acc = mx.Num(Fraction(0))
    for t in terminos:
        acc = mx.Add(acc, t)
    return acc


def E(texto):
    return mx.parse(texto)


def _salida(r):
    return ([[E(t) for t in col] for col in r["U"]],
            [[E(t) for t in col] for col in r["V"]],
            [E(t) for t in r["sigma"]])


def _lambda_de(sigma):
    """σ² = λ: si σ = √rad, su cuadrado es exactamente el radicando."""
    return sigma.radicand if isinstance(sigma, mx.Root) else mx.Mul(sigma, sigma)


def verificar_identidades(A, r):
    """Las cuatro identidades de la SVD, con aritmética algebraica del test."""
    U, V, S = _salida(r)
    m, n, k = len(A), len(A[0]), len(S)
    A = [[Fraction(x) for x in fila] for fila in A]
    B = [[sum(A[t][i] * A[t][j] for t in range(m)) for j in range(n)]
         for i in range(n)]
    # AᵀA·V = V·Σ²
    for j in range(k):
        for i in range(n):
            izq = suma_mx(mx.Mul(mx.Num(B[i][t]), V[j][t]) for t in range(n))
            der = mx.Mul(_lambda_de(S[j]), V[j][i])
            assert es_cero(mx.Sub(izq, der)), ("BV=VΣ²", i, j)
    # VᵀV = I y UᵀU = I
    for X in (V, U):
        for a in range(k):
            for b in range(k):
                dot = suma_mx(mx.Mul(X[a][t], X[b][t]) for t in range(len(X[a])))
                assert es_cero(mx.Sub(dot, mx.Num(Fraction(int(a == b))))), ("orto", a, b)
    # U·Σ·Vᵀ = A
    for i in range(m):
        for j in range(n):
            rec = suma_mx(mx.Mul(mx.Mul(U[t][i], S[t]), V[t][j]) for t in range(k))
            assert es_cero(mx.Sub(rec, mx.Num(A[i][j]))), ("reconstrucción", i, j)


def _num(e):
    with localcontext() as ctx:
        ctx.prec = 60
        return decimal_de(e)


def _calc(matriz):
    from academic_core.domain.circuits.mathlab import calcular

    return calcular(C.Peticion("algebra", {"calculo": "svd", "matriz": matriz}))


NOMBRE = [[1, 1], [1, 0]]
ANIDADO = [[1, 2], [3, 4]]
MIXTO = [[1, 1, 0], [1, 0, 0], [0, 0, 0]]
REPETIDO = [[1, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 1], [0, 0, 1, 0]]


# ---------------------------------------------------------------------------
# caso nominal
# ---------------------------------------------------------------------------

def test_nombre_forma_del_resultado():
    r = AL.svd(NOMBRE)
    assert set(r) == {"sigma", "U", "V", "rango"}
    assert r["rango"] == 2 and len(r["sigma"]) == 2
    assert len(r["U"]) == 2 and len(r["V"]) == 2
    assert all(len(col) == 2 for col in r["U"] + r["V"])


def test_nombre_valores_singulares_a_mano():
    r = AL.svd(NOMBRE)
    # AᵀA = [[2,1],[1,1]]: λ± = (3±√5)/2, σ± = √λ±
    with localcontext() as ctx:
        ctx.prec = 60
        raiz5 = Decimal(5).sqrt()
    esperados = sorted(((Decimal(3) + raiz5) / 2,
                        (Decimal(3) - raiz5) / 2), reverse=True)
    for s, lam in zip(r["sigma"], esperados):
        assert abs(_num(E(s)) ** 2 - lam) < Decimal("1e-40")


def test_nombre_identidad_ATA_V_exacta():
    verificar_identidades(NOMBRE, AL.svd(NOMBRE))


def test_nombre_VtV_y_UtU_exactas():
    verificar_identidades(NOMBRE, AL.svd(NOMBRE))


def test_nombre_reconstruccion_exacta():
    verificar_identidades(NOMBRE, AL.svd(NOMBRE))


def test_nombre_traza_nombra_la_torre():
    traza = AL.Trace()
    AL.svd(NOMBRE, traza)
    assert any(p.rule == "algebra.svd_torre" for p in traza.steps)
    assert any("ℚ(√5)" in p.label for p in traza.steps)
    assert any(p.rule == "algebra.svd_sub" for p in traza.steps)


def test_nombre_por_calculadora():
    r = _calc(NOMBRE)
    assert C.validar_forma(r) == []
    assert r.sello.verdict == "verificado"
    assert any("ℚ(√5)" in p.label for p in r.traza.steps)


# ---------------------------------------------------------------------------
# otros dominios
# ---------------------------------------------------------------------------

def test_raices_anidadas_identidades_exactas():
    # AᵀA = [[10,14],[14,20]]: λ± = 15 ± √221, y √λ± ∉ ℚ(√221)
    r = AL.svd(ANIDADO)
    assert r["sigma"] == ["sqrt(15 + sqrt(221))", "sqrt(15 - sqrt(221))"]
    verificar_identidades(ANIDADO, r)


def test_3x3_mixto_rank_deficiente_exacto():
    # bloque (3±√5)/2 más un autovalor cero: SVD reducida de rango 2
    r = AL.svd(MIXTO)
    assert r["rango"] == 2 and len(r["sigma"]) == 2
    assert all(len(col) == 3 for col in r["U"] + r["V"])
    verificar_identidades(MIXTO, r)


def test_autovalor_irracional_repetido():
    r = AL.svd(REPETIDO)
    assert r["rango"] == 4
    assert r["sigma"].count(r["sigma"][0]) == 2
    verificar_identidades(REPETIDO, r)


def test_rectangular():
    # 2×3 con bloque irracional y una columna nula
    A = [[1, 1, 0], [1, 0, 0]]
    r = AL.svd(A)
    assert r["rango"] == 2
    assert all(len(col) == 2 for col in r["U"])
    assert all(len(col) == 3 for col in r["V"])
    verificar_identidades(A, r)


def test_numpy_si_disponible():
    if np is None:
        pytest.skip("NumPy no instalado: el oráculo Decimal ya se ejecutó")
    for A in (NOMBRE, ANIDADO, MIXTO):
        r = AL.svd(A)
        todos = sorted(np.linalg.svd(np.array(A, float), compute_uv=False), reverse=True)
        # NumPy da min(m, n) valores con los nulos; AL.svd es la SVD *reducida* (r = rango,
        # solo σ > 0). Se comparan los no nulos y se exige que los descartados sean ≈ 0.
        esperados = [e for e in todos if e > 1e-12]
        assert all(abs(e) <= 1e-12 for e in todos[len(esperados):]), todos
        obtenidos = [float(_num(E(s))) for s in r["sigma"]]
        assert len(esperados) == len(obtenidos) == r["rango"], (todos, obtenidos)
        for e, o in zip(esperados, obtenidos):
            assert abs(e - o) < 1e-9, (e, o)


# ---------------------------------------------------------------------------
# regresión del camino racional
# ---------------------------------------------------------------------------

def test_espectro_racional_camino_antiguo():
    assert AL.svd([[2, 0], [0, 1]]) == {
        "sigma": ["2", "1"], "U": [["1", "0"], ["0", "1"]],
        "V": [["1", "0"], ["0", "1"]], "rango": 2}
    assert AL.svd([[1, 1], [1, 1]]) == {
        "sigma": ["2"], "U": [["1/2*sqrt(2)", "1/2*sqrt(2)"]],
        "V": [["1/2*sqrt(2)", "1/2*sqrt(2)"]], "rango": 1}


def test_espectro_racional_traza_y_calculadora():
    traza = AL.Trace()
    AL.svd([[2, 0], [0, 1]], traza)
    assert any(p.rule == "algebra.svd_ok" for p in traza.steps)
    assert not any(p.rule == "algebra.svd_torre" for p in traza.steps)
    r = _calc([[2, 1], [1, 2]])
    assert C.validar_forma(r) == []
    assert r.sello.verdict == "verificado"


# ---------------------------------------------------------------------------
# cierre en casos fuera del alcance
# ---------------------------------------------------------------------------

def test_espectro_grado_superior_falla_cerrado():
    A = [[-1, -1, -1], [-1, -1, 0], [-1, 0, 0]]  # cúbico irreducible en AᵀA
    with pytest.raises(UnsupportedError, match="grado superior"):
        AL.svd(A)
    with pytest.raises(UnsupportedError):
        _calc(A)


def test_espectro_complejo_falla_cerrado(monkeypatch):
    # AᵀA real siempre tiene espectro real: se inyecta el caso para probar el guardo
    monkeypatch.setattr(descomposicion_svd, "autovalores",
                        lambda A, trace=None: [(Fraction(0), Fraction(1))])
    with pytest.raises(UnsupportedError, match="complejo"):
        AL.svd([[1, 0], [0, 1]])


def test_entrada_invalida_falla_cerrado():
    for A in ([], [[1, 2], [3]], [[]]):
        with pytest.raises(ValidationError, match="BAD_INPUT"):
            AL.svd(A)
        with pytest.raises(ValidationError):
            _calc(A)


def test_guarda_discrepant_si_el_nucleo_es_incorrecto(monkeypatch):
    monkeypatch.setattr(descomposicion_svd, "_nucleo_torre",
                        lambda M, K: [[ALG.Elem.racional(K, 1)] +
                                      [ALG.Elem.racional(K, 0)] * (len(M) - 1)])
    with pytest.raises(ValidationError, match="DISCREPANT"):
        AL.svd(NOMBRE)
