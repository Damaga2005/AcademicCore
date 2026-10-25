"""F8-P1 CI-12.2 (ola 31, CI-CT-10): dominio completo de ``e^{At}`` y del ZOH.

Cierra los huecos que dejó la tanda de oráculos: Jordan de orden alto,
matrices mal condicionadas, normas enormes, desbordamiento, entradas inválidas
y el camino ZOH con espectro cualquiera.  Los oráculos son **independientes**
del motor:

* ``_expm_exacta``: serie de Taylor en ``Fraction`` (aritmética racional
  exacta, sin redondeo) con cota explícita de la cola.
* ``_cos_sin_exactos``: reducción módulo ``2π`` con ``π`` a 160 dígitos
  (fórmula de Machin) y series de Taylor propias.
* Formas cerradas de los bloques de Jordan.

Dominio declarado de ``matrix_exponential``/``zoh``: matriz cuadrada finita
con entradas ``int``/``str``/``Decimal`` y ``‖A·t‖∞ ≤ 2^4096·½``.  Fuera de él
la llamada falla con ``ControlError`` (nunca con una excepción cruda y nunca
con un valor silenciosamente falso).
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction
from math import factorial

import pytest

from academic_core.domain.engineering.control import discrete as DS
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.math import make_context

D = Decimal
F = Fraction


# --------------------------------------------------------------------------
# Oráculos independientes
# --------------------------------------------------------------------------

def _mmul_f(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
            for i in range(len(a))]


def _expm_exacta(a, t: Fraction, terminos: int = 90):
    """``e^{At}`` en racionales: ``Σ (At)^k/k!`` hasta ``terminos``.

    Con ``‖At‖∞ ≤ 4`` la cola es menor que ``4^90/90! ≈ 1e-81``.
    """
    n = len(a)
    m = [[F(a[i][j]) * t for j in range(n)] for i in range(n)]
    total = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    term = [row[:] for row in total]
    for k in range(1, terminos):
        term = _mmul_f(term, m)
        term = [[v / k for v in row] for row in term]
        total = [[total[i][j] + term[i][j] for j in range(n)] for i in range(n)]
    return total


def _pi(digitos: int) -> Decimal:
    with localcontext() as c:
        c.prec = digitos + 10

        def atan_inv(n: int) -> Decimal:
            x = D(1) / n
            t, s, k = x, x, 1
            while abs(t) > D(10) ** -(digitos + 5):
                t = -t / (n * n)
                k += 2
                s += t / k
            return s

        return +(4 * (4 * atan_inv(5) - atan_inv(239)))


_PI = _pi(160)


def _cos_sin_exactos(x: Decimal):
    with localcontext() as c:
        c.prec = 200
        r = x % (2 * _PI)
        cos_t, sin_t = D(1), r
        t_c, t_s, k = D(1), r, 1
        while abs(t_c) > D(10) ** -150 or abs(t_s) > D(10) ** -150:
            k += 1
            t_c = -t_c * r * r / ((2 * k - 2) * (2 * k - 3))
            t_s = -t_s * r * r / ((2 * k - 1) * (2 * k - 2))
            cos_t += t_c
            sin_t += t_s
        return +cos_t, +sin_t


def _rot(c_: Decimal, s_: Decimal, escala: Decimal = D(1)):
    with localcontext() as c:
        c.prec = 120
        return [[escala * c_, escala * s_], [-escala * s_, escala * c_]]


def _lcg(semilla: int):
    estado = semilla
    while True:
        estado = (1103515245 * estado + 12345) % 2 ** 31
        yield estado


def _matriz_entera(n: int, semilla: int, rango: int = 3):
    gen = _lcg(semilla)
    return [[(next(gen) % (2 * rango + 1)) - rango for _ in range(n)] for _ in range(n)]


def _cerca(a: Decimal, b, tol: str = "1e-40") -> bool:
    """``|a − b| ≤ tol·max(1, |b|)`` con ``b`` Decimal o Fraction (se evalúa a 120 dígitos)."""
    with localcontext() as c:
        c.prec = 120
        bb = D(b.numerator) / D(b.denominator) if isinstance(b, Fraction) else b
        return abs(a - bb) <= D(tol) * max(D(1), abs(bb))


def _todo_cerca(phi, esperado, tol: str = "1e-40") -> bool:
    return all(_cerca(phi[i][j], esperado[i][j], tol)
               for i in range(len(esperado)) for j in range(len(esperado)))


# --------------------------------------------------------------------------
# 1. Espectro arbitrario contra el oráculo racional exacto
# --------------------------------------------------------------------------

class TestEspectroArbitrarioContraRacional:
    @pytest.mark.parametrize("n", [2, 3, 4, 5])
    @pytest.mark.parametrize("semilla", [1, 2, 3, 4, 5, 6])
    def test_matrices_enteras_pseudoaleatorias(self, n, semilla):
        a = _matriz_entera(n, 1000 * n + semilla)
        # t = 1/3 no es exacto en Decimal: se compara contra e^{A·t_dec} racional
        # (‖A t‖∞ ≤ 5, la cola a 120 términos es < 1e-100)
        t_dec = D(1) / D(3)
        phi = DS.matrix_exponential(a, t_dec)
        esperado = _expm_exacta(a, F(t_dec), terminos=120)
        assert _todo_cerca(phi, esperado, "1e-38")

    def test_matriz_cero(self):
        phi = DS.matrix_exponential([[0, 0], [0, 0]], D(5))
        assert phi == ((D(1), D(0)), (D(0), D(1)))

    def test_identidad_en_t_cero_con_espectro_complejo(self):
        phi = DS.matrix_exponential([[0, 1], [-4, -1]], 0)
        assert phi == ((D(1), D(0)), (D(0), D(1)))

    def test_t_negativo_es_la_inversa(self):
        a = [[0, 1], [-5, -2]]
        p = DS.matrix_exponential(a, D("0.9"))
        q = DS.matrix_exponential(a, D("-0.9"))
        prod = _mmul_f([[F(v) for v in r] for r in p], [[F(v) for v in r] for r in q])
        assert _todo_cerca_f(prod, [[1, 0], [0, 1]], "1e-40")

    def test_conmuta_con_a(self):
        a = [[1, 2, 0], [-2, 1, 1], [0, 0, 1]]
        phi = DS.matrix_exponential(a, D("0.4"))
        af = [[F(v) for v in r] for r in a]
        pf = [[F(v) for v in r] for r in phi]
        assert _todo_cerca_f(_mmul_f(af, pf), _mmul_f(pf, af), "1e-40")


def _todo_cerca_f(m1, m2, tol: str) -> bool:
    with localcontext() as c:
        c.prec = 120
        for r1, r2 in zip(m1, m2):
            for x, y in zip(r1, r2):
                if abs(D(F(x).numerator) / D(F(x).denominator)
                       - D(F(y).numerator) / D(F(y).denominator)) > D(tol):
                    return False
    return True


# --------------------------------------------------------------------------
# 2. Jordan de orden alto, con forma cerrada
# --------------------------------------------------------------------------

def _jordan(n: int, lam: int):
    return [[lam if i == j else (1 if j == i + 1 else 0) for j in range(n)] for i in range(n)]


class TestJordanOrdenAlto:
    @pytest.mark.parametrize("n", [1, 2, 3, 4, 6, 8, 12])
    @pytest.mark.parametrize("lam", [0, -1, 2])
    def test_forma_cerrada(self, n, lam):
        t = D("0.75")
        phi = DS.matrix_exponential(_jordan(n, lam), t)
        with localcontext() as c:
            c.prec = 120
            e = decimal_exp(D(lam) * t, make_context(60)) \
                if lam else D(1)
            esperado = [[(e * t ** (j - i) / factorial(j - i)) if j >= i else D(0)
                         for j in range(n)] for i in range(n)]
        assert _todo_cerca(phi, esperado, "1e-38")


# --------------------------------------------------------------------------
# 3. Mal condicionamiento y rigidez
# --------------------------------------------------------------------------

class TestMalCondicionamiento:
    def test_defectiva_con_fuera_de_diagonal_enorme(self):
        t = D(1)
        phi = DS.matrix_exponential([[-1, 1000000], [0, -1]], t)
        with localcontext() as c:
            c.prec = 100
            e = decimal_exp(D(-1), make_context(60))
            esperado = [[e, e * 1000000 * t], [D(0), e]]
        assert _todo_cerca(phi, esperado, "1e-38")

    def test_sistema_rigido_autovalores_muy_separados(self):
        # A triangular → e^{At} diagonal exacta: e^{-1000 t}, e^{-t}
        t = D("0.5")
        phi = DS.matrix_exponential([[-1000, 0], [0, -1]], t)
        mk = make_context
        assert _cerca(phi[0][0], decimal_exp(D(-500), mk(60)), "1e-38")
        assert _cerca(phi[1][1], decimal_exp(D("-0.5"), mk(60)), "1e-38")
        assert phi[0][1] == 0 and phi[1][0] == 0

    def test_complejo_rigido_alta_frecuencia(self):
        # [[-1, w], [-w, -1]]: e^{At} = e^{-t}·rotación(w t), w = 1e4
        t = D("0.3")
        w = 10000
        phi = DS.matrix_exponential([[-1, w], [-w, -1]], t)
        c_, s_ = _cos_sin_exactos(D(w) * t)  # w·t exacto: 3000
        mk = make_context
        e = decimal_exp(t.copy_negate(), mk(60))
        assert _todo_cerca(phi, _rot(c_, s_, e), "1e-38")


# --------------------------------------------------------------------------
# 4. Normas grandes (muchos cuadrados)
# --------------------------------------------------------------------------

class TestNormasGrandes:
    @pytest.mark.parametrize("t", ["1", "10", "1e3", "1e5", "1e10", "1e20", "1e30", "1e60"])
    def test_rotacion_contra_reduccion_mod_2pi(self, t):
        tt = D(t)
        phi = DS.matrix_exponential([[0, 1], [-1, 0]], tt)
        c_, s_ = _cos_sin_exactos(tt)
        assert _todo_cerca(phi, _rot(c_, s_), "1e-38")

    def test_zoh_con_periodo_enorme(self):
        t = D("1e20")
        z = DS.zoh([[0, 1], [-1, 0]], [[0], [1]], t)
        c_, s_ = _cos_sin_exactos(t)
        with localcontext() as c:
            c.prec = 120
            uno_menos_cos = 1 - c_
        assert _cerca(z.gamma[0][0], uno_menos_cos, "1e-38")
        assert _cerca(z.gamma[1][0], s_, "1e-38")


# --------------------------------------------------------------------------
# 5. Límites del dominio: falla cerrada, nunca excepción cruda ni valor falso
# --------------------------------------------------------------------------

class TestLimitesDelDominio:
    def test_desbordamiento_aritmetico_es_error_de_control(self):
        with pytest.raises(ControlError) as exc:
            DS.matrix_exponential([[1, 1], [0, 1]], D("1e7"))
        assert exc.value.status == ControlStatus.NUMERIC_ERROR

    def test_desbordamiento_modal_es_error_de_control(self):
        with pytest.raises(ControlError) as exc:
            DS.matrix_exponential([[1, 0], [0, 2]], D("1e7"))
        assert exc.value.status == ControlStatus.NUMERIC_ERROR

    def test_norma_fuera_de_rango_se_declara(self):
        with pytest.raises(ControlError) as exc:
            DS.matrix_exponential([[0, 1], [-1, 0]], D("1e1300"))
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_justo_dentro_del_rango_es_correcto(self):
        tt = D("1e1000")
        phi = DS.matrix_exponential([[0, 1], [-1, 0]], tt)
        with localcontext() as c:
            c.prec = 1300
            reducido = tt % (2 * _pi(1200))
        c_, s_ = _cos_sin_exactos(reducido)
        assert _todo_cerca(phi, _rot(c_, s_), "1e-38")

    @pytest.mark.parametrize("a", [
        [[0, 1, 0], [-1, 0, 0]],            # no cuadrada
        [[0, 1], [-1]],                     # irregular
        [],                                 # vacía
        [[]],                               # fila vacía
        [[0, D("NaN")], [-1, 0]],           # NaN
        [[0, D("Infinity")], [-1, 0]],      # infinito
        [[True, 1], [-1, 0]],               # bool
        [[0, 1.5], [-1, 0]],                # float
        "no es matriz",
    ])
    def test_matrices_invalidas(self, a):
        with pytest.raises(ControlError) as exc:
            DS.matrix_exponential(a, 1)
        assert exc.value.status == ControlStatus.INVALID

    @pytest.mark.parametrize("t", [True, 1.5, D("NaN"), D("Infinity"), "no", None])
    def test_tiempos_invalidos(self, t):
        with pytest.raises(ControlError) as exc:
            DS.matrix_exponential([[0, 1], [-1, 0]], t)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# 6. ZOH con espectro cualquiera
# --------------------------------------------------------------------------

class TestZohEspectroGeneral:
    def test_identidad_A_gamma_igual_phi_menos_I_por_B(self):
        # A invertible: Γ = A⁻¹(Φ − I)B  ⇔  A·Γ = (Φ − I)·B  (independiente del camino)
        a = [[0, 1, 0], [-5, -2, 1], [0, 0, -3]]
        b = [[0], [1], [2]]
        z = DS.zoh(a, b, D("0.7"))
        af = [[F(v) for v in r] for r in a]
        ag = _mmul_f(af, [[F(v)] for v in (r[0] for r in z.gamma)])
        pm = [[F(z.phi[i][j]) - (1 if i == j else 0) for j in range(3)] for i in range(3)]
        rhs = _mmul_f(pm, [[F(v[0])] for v in b])
        assert _todo_cerca_f(ag, rhs, "1e-38")

    def test_tres_estados_complejo_y_real_contra_racional(self):
        a = [[0, 1, 0], [-1, 0, 0], [0, 0, -2]]
        b = [[0], [1], [1]]
        t = D("0.5")
        z = DS.zoh(a, b, t)
        aug = [[0, 1, 0, 0], [-1, 0, 0, 1], [0, 0, -2, 1], [0, 0, 0, 0]]
        e = _expm_exacta(aug, F(t), terminos=60)
        for i in range(3):
            assert _cerca(z.gamma[i][0], e[i][3], "1e-38")
            for j in range(3):
                assert _cerca(z.phi[i][j], e[i][j], "1e-38")

    def test_defectivo_orden_tres(self):
        # triple integrador: Γ = [T³/6, T²/2, T]
        t = D("1.2")
        z = DS.zoh([[0, 1, 0], [0, 0, 1], [0, 0, 0]], [[0], [0], [1]], t)
        with localcontext() as c:
            c.prec = 120
            g0, g1 = t ** 3 / 6, t ** 2 / 2
        assert _cerca(z.gamma[0][0], g0, "1e-38")
        assert _cerca(z.gamma[1][0], g1, "1e-38")
        assert _cerca(z.gamma[2][0], t, "1e-38")

    @pytest.mark.parametrize("a,b,t", [
        ([[0, 1], [-1, 0]], [[0], [1]], 0),
        ([[0, 1], [-1, 0]], [[0], [1]], -1),
        ([[0, 1], [-1, 0]], [[0], [1], [1]], 1),
        ([[0, 1], [-1, 0]], [[0, 1], [1, 0]], 1),
        ([[0, 1, 0], [-1, 0]], [[0], [1]], 1),
        ([[0, 1], [-1, 0]], [[True], [1]], 1),
    ])
    def test_entradas_invalidas(self, a, b, t):
        with pytest.raises(ControlError) as exc:
            DS.zoh(a, b, t)
        assert exc.value.status == ControlStatus.INVALID

    def test_desbordamiento_del_zoh_es_error_de_control(self):
        with pytest.raises(ControlError) as exc:
            DS.zoh([[1, 1], [0, 1]], [[0], [1]], D("1e7"))
        assert exc.value.status == ControlStatus.NUMERIC_ERROR


# --------------------------------------------------------------------------
# 7. La cota de la cola de la serie y el tope de iteraciones
# --------------------------------------------------------------------------

def _norma_inf(m) -> Fraction:
    return max(sum(abs(v) for v in fila) for fila in m)


class TestColaDeLaSerie:
    """Tras el escalado ``‖M‖∞ ≤ ½`` la cola ``Σ_{j>K} M^j/j!`` es ``≤ 2·‖M^K/K!‖∞``.

    Se comprueba con racionales exactos: la «verdad» es una suma de 150 términos
    (cola < 1e-200), y se compara con la suma truncada en ``K`` términos.
    """

    @pytest.mark.parametrize("n", [2, 3, 4])
    @pytest.mark.parametrize("semilla", range(8))
    def test_cota_de_la_cola(self, n, semilla):
        gen = _lcg(77 * n + semilla)
        crudo = [[F((next(gen) % 21) - 10, 1) for _ in range(n)] for _ in range(n)]
        norma = _norma_inf(crudo)
        if norma == 0:
            pytest.skip("matriz nula: la cola es 0")
        m = [[v / (2 * norma) for v in fila] for fila in crudo]          # ‖M‖∞ = ½
        assert _norma_inf(m) == F(1, 2)
        exacta = _expm_exacta(m, F(1), terminos=150)
        total = [[F(int(i == j)) for j in range(n)] for i in range(n)]
        termino = [fila[:] for fila in total]
        for k in range(1, 31):
            termino = [[v / k for v in fila] for fila in _mmul_f(termino, m)]
            total = [[total[i][j] + termino[i][j] for j in range(n)] for i in range(n)]
            resto = [[exacta[i][j] - total[i][j] for j in range(n)] for i in range(n)]
            assert _norma_inf(resto) <= 2 * _norma_inf(termino), (k,)

    @pytest.mark.parametrize("t", ["1e-30", "1e-10", "0.5", "1", "7", "1e3", "1e8", "1e15", "1e40", "1e100"])
    def test_el_tope_de_iteraciones_nunca_se_alcanza(self, t):
        # ningún ControlError(MAX_ITERATIONS) en toda la rejilla de normas
        phi = DS.matrix_exponential([[0, 3], [-3, 0]], D(t))
        assert all(abs(v) <= D("1.0000000001") for fila in phi for v in fila)   # rotación: |entrada| ≤ 1
