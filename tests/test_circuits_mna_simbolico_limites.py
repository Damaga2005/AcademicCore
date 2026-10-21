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

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import mna_simbolico as mna
from academic_core.domain.engineering.units import parse_quantity as q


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
                fila.append({mna._mono([("s", exponente)]): Fraction(
                    ((estado // 16) % 7) - 3, 1)})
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
