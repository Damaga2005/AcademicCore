# SPDX-License-Identifier: MIT
"""Sección 4: Abel–Ruffini en los llamadores de Laplace/EDO y una familia nueva de EDO.

Los oráculos numéricos de este fichero se calculan aquí (Durand–Kerner propio),
no con el motor: el acuerdo con la inversa exacta es por tanto una comprobación
independiente, no el mismo algoritmo validándose a sí mismo. Solo se afirman los
casos nombrados; esto no es una certificación de toda la clase.
"""

from __future__ import annotations

import cmath
from fractions import Fraction

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import edo_base
from academic_core.domain.circuits.mathlab import edo_lineal_constante
from academic_core.domain.circuits.mathlab import edo_primer_orden
from academic_core.domain.circuits.mathlab import laplace_inversa
from academic_core.domain.circuits.mathlab import laplace_inversa_parcial
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

QUINTICO = [Fraction(x) for x in (-1, 4, 0, -5, 0, 1)]      # x⁵−5x³+4x−1, irreducible, 5 reales
COMPLEJAS = [Fraction(x) for x in (-1, -1, 0, 0, 0, 1)]     # x⁵−x−1, 1 real + 2 pares complejos
PUNTOS = (0.3, 1.1, 2.3)


# ---------------------------------------------------------------------------
# oráculos escritos en el test (sin reutilizar raices.py / cubica.py)
# ---------------------------------------------------------------------------


def _raices_dk(coefs) -> list[complex]:
    """Durand–Kerner en Python puro: oráculo numérico independiente del motor."""
    p = [complex(c) / complex(coefs[-1]) for c in coefs]
    z = [(0.4 + 0.9j) ** k for k in range(len(p) - 1)]
    for _ in range(3000):
        nuevo = []
        for i, zi in enumerate(z):
            valor = sum(c * zi ** k for k, c in enumerate(p))
            denominador = 1
            for j, zj in enumerate(z):
                if j != i:
                    denominador *= zi - zj
            nuevo.append(zi - valor / denominador)
        if max(abs(a - b) for a, b in zip(z, nuevo)) < 1e-14:
            z = nuevo
            break
        z = nuevo
    return sorted(z, key=lambda w: (w.real, w.imag))


def _ev(coefs, z):
    return sum(c * z ** k for k, c in enumerate(coefs))


def _oracle_inversa(num, den, tv):
    """Σ N(r)/P′(r)·e^(rt) con raíces y derivada calculadas en el test."""
    derivada = [k * den[k] for k in range(1, len(den))]
    return sum((_ev(num, r) / _ev(derivada, r)) * cmath.exp(r * tv)
               for r in _raices_dk(den)).real


def _divmod_poli(a, b):
    a, b = [Fraction(x) for x in a], [Fraction(x) for x in b]
    while len(a) > 1 and a[-1] == 0:
        a.pop()
    coc = [Fraction(0)] * max(0, len(a) - len(b) + 1)
    while any(a) and len(a) >= len(b):
        k, c = len(a) - len(b), a[-1] / b[-1]
        coc[k] = c
        for i, x in enumerate(b):
            a[k + i] -= c * x
        while len(a) > 1 and a[-1] == 0:
            a.pop()
    return coc, a


def _ev_poli(a, b):
    """Producto de polinomios coeficiente a coeficiente (grado bajo a alto)."""
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def _resta(a, b):
    n = max(len(a), len(b))
    return [(a[i] if i < len(a) else Fraction(0)) -
            (b[i] if i < len(b) else Fraction(0)) for i in range(n)]


def _inverso_mod(a, m):
    """Inverso de a en ℚ[r]/(m), con euclídeo extendido escrito aquí."""
    r0, r1 = [Fraction(x) for x in a], [Fraction(x) for x in m]
    s0, s1 = [Fraction(1)], [Fraction(0)]
    while any(r1):
        coc, resto = _divmod_poli(r0, r1)
        s0, s1 = s1, _resta(s0, _ev_poli(coc, s1))
        r0, r1 = r1, resto
    if len(r0) != 1:
        raise AssertionError("el polinomio no es invertible en el cociente")
    return [x / r0[0] for x in s0]


def _texto(F):
    r = ML.calcular(ML.Peticion("laplace", {"calculo": "inversa", "F": F}))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    return r


# ---------------------------------------------------------------------------
# Abel–Ruffini: inversa de Laplace con factor de grado ≥ 5
# ---------------------------------------------------------------------------


def test_inversa_quintica_exacta_definiciones_certificadas():
    r = laplace_inversa.inversa("1/(s^5-5*s^3+4*s-1)", trace=Trace())
    assert not r.aproximada
    assert len(r.definiciones) == 5
    for k, (nombre, valor) in enumerate(r.definiciones, start=1):
        assert isinstance(valor, mx.RealRoot), (nombre, type(valor).__name__)
        assert nombre == f"r{k}" and valor.indice == k
        assert valor.var == "x"
        assert [Fraction(c) for c in mx._coeficientes(valor.poli, "x")] == QUINTICO
    cuasi = r.piezas[0][1]
    assert len(cuasi) == 5
    assert all(isinstance(t.alfa, mx.RealRoot) for t in cuasi)


@pytest.mark.parametrize("num, textonum", [
    ([Fraction(1)], "1"),
    ([Fraction(0), Fraction(1)], "s"),
    ([Fraction(1), Fraction(0), Fraction(1)], "s^2+1"),
])
def test_inversa_quintica_acuerdo_con_oracle_independiente(num, textonum):
    g, simb, defs, entera, aprox = laplace_inversa_parcial.inversa_racional([mx.num(c) for c in num], QUINTICO)
    assert not aprox and all(Q.es_cero(c) for c in entera)
    assert len(defs) == 5 and len(simb) == 5
    expr = Q.a_expr(g, "t")
    for tv in PUNTOS:
        obtenido = mx.valor_real(expr, {"t": tv})
        esperado = _oracle_inversa(num, QUINTICO, tv)
        assert obtenido is not None
        assert abs(obtenido - esperado) <= 1e-6 * max(1.0, abs(esperado))


def test_residuo_coincide_con_inverso_modular_independiente():
    """A(r) = N(r)/P′(r) se comprueba en ℚ[r]/(P) con euclídeo del test."""
    num = [Fraction(1)]
    g, _simb, defs, _entera, aprox = laplace_inversa_parcial.inversa_racional([mx.num(c) for c in num], QUINTICO)
    assert not aprox
    derivada = [k * QUINTICO[k] for k in range(1, len(QUINTICO))]
    inv = _inverso_mod(derivada, QUINTICO)
    _, A = _divmod_poli(_ev_poli(num, inv), QUINTICO)
    raices = _raices_dk(QUINTICO)
    for termino, r in zip(g, raices):
        valor = mx.valor_real(termino.coef, {})
        assert valor is not None
        assert abs(valor - _ev(A, r)) <= 1e-6 * max(1.0, abs(_ev(A, r)))
    assert len(defs) == 5


def test_inversa_quintica_con_factor_racional():
    den = _ev_poli(QUINTICO, [Fraction(1), Fraction(1)])   # (s+1)·P(s)
    g, simb, defs, _entera, aprox = laplace_inversa_parcial.inversa_racional([mx.num(Fraction(1))], den)
    assert not aprox and len(defs) == 5 and len(simb) == 5
    expr = Q.a_expr(g, "t")
    for tv in PUNTOS:
        # oráculo sobre el denominador completo: la raíz −1 y las cinco del quíntico
        esperado = _oracle_inversa([Fraction(1)], den, tv)
        assert abs(mx.valor_real(expr, {"t": tv}) - esperado) <= 1e-6 * max(1, abs(esperado))


def test_inversa_quintica_con_raices_complejas_es_numerica_y_aproximada():
    # Decisión del usuario (2026-11-22): con raíces complejas no hay forma exacta con
    # mx.RealRoot, pero se devuelve la inversa por residuos numéricos *marcada como
    # aproximada*, nunca como exacta (hasta entonces este test exigía UnsupportedError).
    # Oráculo independiente: Durand–Kerner y residuos escritos en este test.
    for F, den in (("1/(s^5-s-1)", COMPLEJAS), ("1/(s^5+s+3)", [3, 1, 0, 0, 0, 1])):
        r = laplace_inversa.inversa(F, trace=Trace())
        assert r.aproximada and not r.definiciones, F
        assert not any(isinstance(v, mx.RealRoot) for _, v in r.definiciones)
        for tv in PUNTOS:
            esperado = _oracle_inversa([1], [Fraction(c) for c in den], tv)
            assert abs(mx.valor_real(r.expr(), {"t": tv}) - esperado) < 1e-9, (F, tv)
        res = _texto(F)
        assert res.sello.verdict == "solo_numerico", res.sello  # no se sella como exacto


def test_inversa_quintica_repetida_falla_cerrado():
    with pytest.raises(UnsupportedError, match="repetido"):
        laplace_inversa.inversa("1/((s^5-5*s^3+4*s-1)^2)", trace=Trace())


def test_inversa_cuartica_y_racional_permanece_exacta():
    cuartica = laplace_inversa.inversa("1/(s^4+1)", trace=Trace())
    assert not cuartica.aproximada and len(cuartica.definiciones) == 4
    assert all(not isinstance(v, mx.RealRoot) for _, v in cuartica.definiciones)
    cubica = laplace_inversa.inversa("1/(s^3+s+1)", trace=Trace())
    assert not cubica.aproximada and len(cubica.definiciones) >= 1
    assert all(not isinstance(v, mx.RealRoot) for _, v in cubica.definiciones)
    racional = laplace_inversa.inversa("1/(s^2+3*s+2)", trace=Trace())
    assert not racional.aproximada and not racional.definiciones
    for tv in PUNTOS:
        esperado = cmath.exp(-tv).real - cmath.exp(-2 * tv).real
        assert abs(mx.valor_real(racional.expr(), {"t": tv}) - esperado) < 1e-10


def test_inversa_quintica_calculadora_forma():
    _texto("1/(s^5-5*s^3+4*s-1)")   # validar_forma == [] se comprueba dentro de _texto


# ---------------------------------------------------------------------------
# Abel–Ruffini: polinomio característico de EDO de orden alto
# ---------------------------------------------------------------------------


def test_edo_caracteristico_quintico_exacto():
    modos, descripcion = edo_lineal_constante.base_homogenea(QUINTICO, Trace())
    assert len(modos) == 5 and len(descripcion) == 5
    raices = _raices_dk(QUINTICO)
    for modo, r in zip(modos, raices):
        assert isinstance(modo.alfa, mx.RealRoot)
        assert abs(mx.valor_real(modo.alfa, {}) - r.real) <= 1e-7 * max(1.0, abs(r.real))


def test_edo_general_quintica_homogenea():
    r = edo_lineal_constante.general(edo_base.leer("y''''' - 5*y''' + 4*y' - y = 0"), Trace())
    assert not r.aproximada and r.metodo == "homogénea"
    assert len(r.homogenea) == 5 and len(r.definiciones) == 5 and len(r.simbolicos) == 5
    assert "raizpol" in mx.text(r.definiciones[0][1])


def test_edo_general_quintica_no_homogenea():
    r = edo_lineal_constante.general(edo_base.leer("y''''' - 5*y''' + 4*y' - y = exp(t)"), Trace())
    assert not r.aproximada
    assert len(r.homogenea) == 5 and len(r.definiciones) == 5
    assert "exp(t)" in r.texto() or "-exp(t)" in r.texto()


def test_edo_caracteristico_complejo_falla_cerrado():
    with pytest.raises(UnsupportedError, match="complejas"):
        edo_lineal_constante.base_homogenea(COMPLEJAS, Trace())


def test_edo_general_complejo_no_cae_al_camino_numerico():
    with pytest.raises(UnsupportedError):
        edo_lineal_constante.general(edo_base.leer("y''''' - y' - y = 0"), Trace())


# ---------------------------------------------------------------------------
# Familia nueva: Lagrange/d'Alembert acotada y=2/3·t·y′+(λ/6)(y′)²
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lam, texto", [
    (1, "y = 2/3*t*y' - 1/6*(y')^2"),
    (2, "y = 2/3*t*y' - 1/3*(y')^2"),
    (Fraction(1, 2), "y = 2/3*t*y' - 1/12*(y')^2"),
])
def test_lagrange_casos_nombrados_verifican_por_sustitucion(lam, texto):
    r = edo_primer_orden.primer_orden(texto)
    assert r.tipo == "Lagrange (d'Alembert)" and r.explicita is not None
    y, dy = r.explicita, edo_base._d(r.explicita, "t")
    # la ecuación original, con p = y′: y − (2/3)t·p − (λ/6)p² = 0
    residuo = mx.Add(mx.Sub(y, mx.Mul(mx.num(Fraction(2, 3)), mx.Mul(mx.Sym("t"), dy))),
                     mx.Mul(mx.num(Fraction(lam) / 6), mx.Pow(dy, mx.Num(2))))
    assert edo_base._eq0(residuo)                       # identidad exacta
    for tv in (0.2, 0.6, 1.3):
        for cv in (0.7, 1.4):
            v = mx.valor_real(residuo, {"t": tv, "C": cv})
            assert v is not None and abs(v) < 1e-9  # oráculo numérico aparte


def test_lagrange_solucion_explicita_nombrada():
    r = edo_primer_orden.primer_orden("y = 2/3*t*y' - 1/6*(y')^2")
    u = mx.Root(2, mx.Add(mx.Num(1), mx.Mul(mx.Num(4), mx.Mul(mx.Sym("C"), mx.Sym("t")))))
    esperado = mx.Div(mx.Mul(mx.Pow(mx.Sub(u, mx.Num(1)), mx.Num(2)),
                             mx.Add(mx.Mul(mx.Num(2), u), mx.Num(1))),
                      mx.Mul(mx.Num(24), mx.Pow(mx.Sym("C"), mx.Num(2))))
    assert edo_base._eq0(mx.Sub(r.explicita, esperado))
    assert "solución singular" in " ".join(r.pasos)


def test_lagrange_equivalente_escalado():
    a = edo_primer_orden.primer_orden("y = 2/3*t*y' - 1/6*(y')^2")
    b = edo_primer_orden.primer_orden("2*y = 4/3*t*y' - 1/3*(y')^2")
    assert b.tipo == a.tipo and edo_base._eq0(mx.Sub(a.explicita, b.explicita))


def test_lagrange_no_reconoce_potencia_cubica_de_yprima():
    with pytest.raises(UnsupportedError, match="sin método exacto"):
        edo_primer_orden.primer_orden("y = 2/3*t*y' - (y')^3")


def test_lagrange_lambda_cero_falla_cerrado():
    with pytest.raises(UnsupportedError, match="λ = 0"):
        edo_primer_orden._lagrange(edo_base.leer("y = 2/3*t*y'"))


def test_lagrange_coeficiente_irracional_falla_cerrado():
    with pytest.raises(UnsupportedError):
        edo_primer_orden.primer_orden("y = 2/3*t*y' - sqrt(2)*(y')^2")


def test_lagrange_entrada_no_primer_orden():
    with pytest.raises(ValidationError, match="BAD_INPUT"):
        edo_primer_orden.primer_orden("y'' = t")


def test_lagrange_calculadora_forma():
    r = ML.calcular(ML.Peticion("edo", {
        "calculo": "primer_orden", "ecuacion": "y = 2/3*t*y' - 1/6*(y')^2"}))
    assert C.validar_forma(r) == [], C.validar_forma(r)


def test_trazas_documentan_la_hipotesis_en_espanol():
    tr = Trace()
    edo_primer_orden.primer_orden("y = 2/3*t*y' - 1/6*(y')^2", trace=tr)
    reglas = {s.rule for s in tr.steps}
    assert {"edo1.lagrange.hipotesis", "edo1.lagrange.derivada",
            "edo1.lagrange.singular", "edo1.lagrange.sustitucion"} <= reglas
    etiqueta = next(s.label for s in tr.steps if s.rule == "edo1.lagrange.hipotesis")
    assert "racional no nulo" in etiqueta and "términos extraños" in etiqueta

    tr2 = Trace()
    laplace_inversa.inversa("1/(s^5-5*s^3+4*s-1)", trace=tr2)
    assert "laplace.abel" in {s.rule for s in tr2.steps}
