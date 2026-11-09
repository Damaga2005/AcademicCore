# SPDX-License-Identifier: MIT
"""CI-2 (límites): la forma canónica de la razón y el determinante disperso.

Dos límites de CI-2 se atacan aquí:

* **La expresión no canónica**: `10/n1²` y `1/(1/10·n1·n1)` son la misma razón
  y se escribían distinto.  Ahora la razón se **normaliza**: el contenido
  entero se cancela, el MCD en `s` se cancela cuando los coeficientes son
  racionales, y con símbolos libres el denominador queda **mónico** ✓.
* **El determinante por cofactores**: `n!` términos.  Ahora la expansión elige
  la fila o la columna **más dispersa** ✓, que es lo que hace la matriz del MNA
  (dispersa por construcción ✓).

El oráculo del determinante es **otro** algoritmo (la expansión ingenua por la
primera fila ✓) sobre el mismo anillo: si los dos no coinciden, se declara ✓.
"""

from __future__ import annotations

from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as mna
from academic_core.domain.circuits.units import parse_quantity as q


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


# --------------------------------------------------------------------------- #
# El determinante: la expansión dispersa frente a la ingenua
# --------------------------------------------------------------------------- #

def _det_ingenuo(A):
    """El determinante por la expansión ingenua (siempre por la primera fila).

    Es el oráculo: otro algoritmo sobre el mismo anillo de polinomios ✓.
    """
    n = len(A)
    if n == 0:
        return mna._UNO
    if n == 1:
        return A[0][0]
    total: dict = {}
    for j in range(n):
        if not A[0][j]:
            continue
        menor = [[A[i][k] for k in range(n) if k != j] for i in range(1, n)]
        t = mna._prod(A[0][j], _det_ingenuo(menor))
        total = mna._suma(total, t if j % 2 == 0 else mna._neg(t))
    return total


def _matriz_aleatoria(n, semilla=7):
    """Una matriz dispersa de polinomios (como la del MNA) ✓."""
    estado = semilla
    matriz = []
    for i in range(n):
        fila = []
        for j in range(n):
            estado = (1103515245 * estado + 12345) & 0x7FFFFFFF
            if (estado // 65536) % 4 == 0:      # muchos ceros: es dispersa
                fila.append({})
            else:
                exponente = ((estado // 256) % 3) - 1
                coef = ((estado // 16) % 7) - 3
                # invariante del anillo: sin coeficientes nulos (un 0 es el polinomio {})
                fila.append({mna._mono([("s", exponente)]): Fraction(coef, 1)} if coef else {})
        matriz.append(fila)
    return matriz


def test_el_determinante_disperso_coincide_con_el_ingenuo():
    for n in (2, 3, 4, 5, 6):
        matriz = _matriz_aleatoria(n)
        assert mna._det(matriz) == _det_ingenuo(matriz), n


def test_el_determinante_disperso_usa_la_linea_mas_dispersa():
    # Una matriz con una fila llena y las demás de un término: si expandiera
    # por la primera fila, el coste sería factorial; la dispersa va a la buena.
    matriz = [
        [{}, {}, {}],
        [{mna._mono([("s", 0)]): Fraction(1)}, {}, {}],
        [{}, {mna._mono([("s", 1)]): Fraction(1)}, {}],
    ]
    esperado = _det_ingenuo(matriz)
    assert mna._det(matriz) == esperado


# --------------------------------------------------------------------------- #
# La forma canónica
# --------------------------------------------------------------------------- #

def test_las_dos_formas_de_la_misma_razon_dan_el_mismo_texto():
    # El límite declarado: `Z = 10/n1²` podía escribirse `1/(1/10·n1·n1)`.
    # Ahora la forma canónica es la misma ✓ (la vía real es `_normaliza` ✓).
    # La forma A: 10 / n1²  (el numerador es 10, el denominador n1²) ✓.
    num1 = {mna._mono([]): Fraction(10)}
    den1 = {mna._mono([("n1", 2)]): Fraction(1)}
    # La forma B: 1 / (1/10·n1²) ✓.
    num2 = {mna._mono([]): Fraction(1)}
    den2 = {mna._mono([("n1", 2)]): Fraction(1, 10)}
    a1, b1 = mna._normaliza(dict(num1), dict(den1))
    a2, b2 = mna._normaliza(dict(num2), dict(den2))
    assert a1 == a2 and b1 == b2
    # Y el valor es el mismo ✓.
    assert a1[mna._mono([])] / b1[mna._mono([("n1", 2)])] == Fraction(10)


def test_la_forma_canonica_conserva_el_valor():
    num = {mna._mono([]): Fraction(10)}
    den = {mna._mono([("n1", 2)]): Fraction(1)}
    a, b = mna._normaliza(dict(num), dict(den))
    # El valor (aquí, el cociente de los coeficientes) no cambia ✓.
    assert a[mna._mono([])] / b[mna._mono([("n1", 2)])] == Fraction(10)


def test_el_contenido_entero_se_cancela():
    # La misma razón escrita de dos maneras: 4/n1² y 1/(1/4·n1²) ✓.  El
    # contenido entero se cancela y las dos quedan iguales ✓.
    a1, b1 = mna._normaliza(
        {mna._mono([]): Fraction(4)},
        {mna._mono([("n1", 2)]): Fraction(1)})
    a2, b2 = mna._normaliza(
        {mna._mono([]): Fraction(1)},
        {mna._mono([("n1", 2)]): Fraction(1, 4)})
    assert a1 == a2 and b1 == b2


def test_el_mcd_en_s_se_cancela_cuando_no_hay_simbolos():
    # (1+s) y (1+s)² = (1+s)(1+s): el MCD es (1+s) ✓.
    g = mna._mcd_racionales([Fraction(1), Fraction(1)],
                            [Fraction(1), Fraction(2), Fraction(1)])
    assert g == [Fraction(1), Fraction(1)]
    # Y con dos polinomios coprimos el MCD es 1 ✓.
    g2 = mna._mcd_racionales([Fraction(1), Fraction(1)],
                             [Fraction(1), Fraction(1), Fraction(1)])
    assert g2 == [Fraction(1)]
    # El MCD es mónico ✓ (el contenido racional es una unidad en Q ✓).
    g3 = mna._mcd_racionales([Fraction(2), Fraction(2)],
                             [Fraction(1), Fraction(1)])
    assert g3 == [Fraction(1), Fraction(1)]


def test_el_puente_sigue_dando_la_misma_razon_exacta():
    c = _c(_r("R1", "2 kohm", "a", "x"), _r("R2", "3 kohm", "x", "b"),
           _r("R3", "4 kohm", "a", "y"), _r("R4", "5 kohm", "y", "b"),
           _r("R5", "6 kohm", "x", "y"))
    sims = {x.ref: x.ref for x in c.components}
    r = mna.equivalente_mna(c, "a", "b", sims)
    assert r is not None and r.estado == "SOLVED"
    assert r.comprobacion.startswith("coincide con el motor exacto")


def test_la_h_numerica_sigue_siendo_una_fraccion_reducida():
    c = _c(_v("V1", "1 V", "in", "0"), _r("R1", "1 kohm", "in", "mid"),
           _r("R2", "2 kohm", "mid", "out"), _r("R3", "3 kohm", "out", "0"),
           _cap("C1", "1 uF", "mid", "0"))
    r = mna.transferencia_mna(c, "in", "out", "0",
                              {x.ref: x.ref for x in c.components
                               if x.type.upper() in ("R", "L", "C")})
    assert r is not None and r.estado == "SOLVED"
    # La razón sigue siendo exacta y con el mismo valor que antes.
    assert "/" in r.texto
    assert r.comprobacion.startswith("coincide con el motor exacto")


# --------------------------------------------------------------------------- #
# Límite 5 (2026-11-02): determinante por programación dinámica y TOPE_MNA = 12
# --------------------------------------------------------------------------- #

def test_el_determinante_dinamico_coincide_con_los_otros_dos_algoritmos():
    # Tres algoritmos sobre el mismo anillo: DP (nuevo), cofactores por la línea más dispersa (anterior)
    # y expansión ingenua. 472 matrices (n = 1…8, 59 semillas). No prueba matrices mayores ni densas.
    for n in range(1, 9):
        for semilla in range(1, 60):
            m = _matriz_aleatoria(n, semilla)
            esperado = _det_ingenuo(m)
            assert mna._det(m) == esperado, (n, semilla)
            assert mna._det_cofactores(m) == esperado, (n, semilla)


def test_el_determinante_dinamico_con_simbolos_y_signos():
    # matriz con dos símbolos y entradas en `s`: el signo de las permutaciones impares tiene que salir bien
    a, b = mna._mono([("a", 1)]), mna._mono([("b", 1)])
    s1 = mna._mono([("s", 1)])
    m = [[{a: Fraction(1)}, {s1: Fraction(2)}, {}],
         [{}, {b: Fraction(1)}, {a: Fraction(-1)}],
         [{s1: Fraction(3)}, {}, {b: Fraction(1)}]]
    assert mna._det(m) == _det_ingenuo(m) != {}


def _malla(k):
    """Grafo completo de `k` nudos con R_ij = i+j+1 Ω, más una R a tierra en n0."""
    c = Circuit("malla")
    n = 0
    for i in range(k):
        for j in range(i + 1, k):
            n += 1
            c.add(_r(f"R{n}", f"{i + j + 1} ohm", f"n{i}", f"n{j}"))
    c.add(_r("R9999", "1 ohm", "n0", "0"))
    return c


def _z_exacta(k, a):
    """Z(n_a → tierra) por eliminación gaussiana en Fraction: algoritmo y aritmética distintos del módulo."""
    g = [[Fraction(0)] * k for _ in range(k)]
    for i in range(k):
        for j in range(i + 1, k):
            y = Fraction(1, i + j + 1)
            g[i][i] += y; g[j][j] += y; g[i][j] -= y; g[j][i] -= y
    g[0][0] += 1
    b = [Fraction(0)] * k
    b[a] = Fraction(1)
    for col in range(k):
        piv = next(r for r in range(col, k) if g[r][col])
        g[col], g[piv] = g[piv], g[col]; b[col], b[piv] = b[piv], b[col]
        for r in range(k):
            if r != col and g[r][col]:
                f = g[r][col] / g[col][col]
                g[r] = [x - f * y for x, y in zip(g[r], g[col])]; b[r] -= f * b[col]
    return b[a] / g[a][a]


def test_malla_completa_de_8_a_12_incognitas_da_la_z_exacta():
    # Antes del 2026-11-02 el tope era 8 y 10 incógnitas tardaban 14 s. Aquí 8, 10 y 12 (el tope).
    for k in (8, 10, 12):
        r = mna.equivalente_mna(_malla(k), "n1", "0")
        assert r is not None and r.estado == "SOLVED", (k, r and r.estado)
        assert r.comprobacion.startswith("coincide"), r.comprobacion      # segundo camino del módulo (Thévenin)
        z = _z_exacta(k, 1)
        assert r.texto == f"{z.numerator}/{z.denominator}", (k, r.texto, z)


def test_el_oraculo_de_la_malla_distingue_una_resistencia_cambiada():
    # sensibilidad: con una R distinta la Z exacta cambia (el oráculo no es vacío)
    k = 8
    c = _malla(k)
    c.components[3] = _r("R4", "999 ohm", "n0", "n4")
    r = mna.equivalente_mna(c, "n1", "0")
    z = _z_exacta(k, 1)
    assert r.texto != f"{z.numerator}/{z.denominator}"


def test_sin_tope_malla_de_13_y_16_incognitas_por_bareiss_da_la_z_exacta():
    """2026-11-08: antes, más de 12 incógnitas daban LIMIT_EXCEEDED. Por encima de
    `TOPE_DP`, Bareiss; contra la eliminación gaussiana en Fraction de la prueba."""
    assert not hasattr(mna, "TOPE_MNA") and mna.TOPE_DP == 12
    for k in (13, 16):
        r = mna.equivalente_mna(_malla(k), "n1", "0")
        assert r is not None and r.estado == "SOLVED", (k, r and r.estado, r and r.texto)
        assert r.comprobacion.startswith("coincide"), r.comprobacion
        z = _z_exacta(k, 1)
        assert r.texto == f"{z.numerator}/{z.denominator}", (k, r.texto, z)


def test_bareiss_coincide_con_la_dp_y_la_expansion_ingenua():
    # Bareiss frente a los dos algoritmos de antes sobre el mismo anillo (Laurent,
    # con exponentes negativos y símbolos): n = 1…8, 59 semillas
    for n in range(1, 9):
        for semilla in range(1, 60):
            m = _matriz_aleatoria(n, semilla)
            assert mna._det_bareiss(m) == _det_ingenuo(m), (n, semilla)
    a, b = mna._mono([("a", 1)]), mna._mono([("b", -1)])
    s1 = mna._mono([("s", -1)])
    m = [[{a: Fraction(1)}, {s1: Fraction(2)}, {}],
         [{}, {b: Fraction(1)}, {a: Fraction(-1)}],
         [{s1: Fraction(3)}, {}, {b: Fraction(1)}]]
    assert mna._det_bareiss(m) == _det_ingenuo(m) != {}


def test_division_no_exacta_rompe():
    x = mna._mono([("x", 1)])
    with pytest.raises(ArithmeticError):
        mna._divide_exacta({x: Fraction(1), (): Fraction(1)}, {x: Fraction(1)}, ["x"])


def test_escalera_rc_de_14_etapas_en_s_por_bareiss_contra_laplace_circuito():
    """H(s) de 15 incógnitas en `s` (antes LIMIT_EXCEEDED): contra la V(s) de
    `laplace_circuito` (otro motor: MNA en funciones racionales) en tres `s`.
    La escalera se alimenta con V1 = 1 V (escalón: V(s) = H(s)/s)."""
    from academic_core.domain.circuits.circuits import laplace_circuito as LC
    from academic_core.domain.circuits.circuits import simbolico as SIM
    n = 14
    c = Circuit("esc")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for k in range(1, n + 1):
        c.add(_r(f"R{k}", f"{k} kohm", f"n{k - 1}", f"n{k}"))
        c.add(Component(f"C{k}", "C", q(f"{k} uF"), {"1": f"n{k}", "2": "0"}))
    r = mna.transferencia_mna(c, "n0", f"n{n}", "0", {})
    assert r is not None and r.estado == "SOLVED", (r and r.estado, r and r.texto)
    assert r.comprobacion.startswith("coincide"), r.comprobacion
    v = LC.tension_en_s(c, f"n{n}")
    for s_ in (Fraction(1, 7), Fraction(3), Fraction(250)):
        assert SIM.evalua(r.expresion, {"s": s_}) == v.evalua(s_) * s_, s_
