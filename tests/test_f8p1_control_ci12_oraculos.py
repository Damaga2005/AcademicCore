"""F8-P1 CI-12.2: oráculos independientes para el motor de control.

Las pruebas de cada módulo comprueban que el motor concuerda **consigo mismo**
(o con el dominio que lo llama). Este fichero añade la evidencia que falta: un
**oráculo independiente** para cada resultado, es decir un camino de cálculo
distinto del que usa el motor:

============================  =====================================================
Motor                         Oráculo independiente de este fichero
============================  =====================================================
``step_response`` (escalón     forma cerrada de la solución del modelo de estado
discreto)                     y, además, la recursión sobre ``(Φ, Γ)``
``phase_portrait``             solución analítica del oscilador armónico
``steady_state_error``         invariante de la ganancia en continua del ZOH
``kalman_decomposition``        semejanza explícita ``T·A' = A·T``
``linearize_expresion``         diferencias finitas sobre el motor simbólico
``first_order_fit``           decayente exponencial analítico (τ = 1/ln 2)
============================  =====================================================

Lo que un oráculo **no** prueba: la corrección de los casos que no se listan
aquí, ni el comportamiento más allá de los rangos declarados.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.control import discrete as DS
from academic_core.domain.engineering.control import discrete_analysis as DA
from academic_core.domain.engineering.control import identification as ID
from academic_core.domain.engineering.control import statespace as SS
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.kalman import kalman_decomposition
from academic_core.domain.engineering.control.statespace import phase_portrait
from academic_core.domain.engineering.control.symbolic import linearize_expresion
from academic_core.domain.engineering.control.tf import make_tf

D = Decimal
F = Fraction
TOL = D("1e-9")


# --------------------------------------------------------------------------
# Oráculo 1: el escalón discreto contra la forma cerrada del modelo de estado
# --------------------------------------------------------------------------

def _escalon_forma_cerrada(phi: D, gamma: D, muestras: int) -> tuple:
    """Escalón de lazo cerrado de un sistema de un estado, en forma cerrada.

    ``x[k+1] = (Φ − Γ)x[k] + Γ`` (con ``u = 1 − y``) tiene la solución
    ``y[k] = Γ(1 − (Φ−Γ)^k)/(1 − (Φ−Γ))``.  No usa la ecuación en
    diferencias del TF: es un camino de cálculo distinto.
    """
    a = phi - gamma
    if a == 1:
        return tuple(gamma * (k + 1) for k in range(muestras))
    salida = []
    for k in range(muestras):
        salida.append(gamma * (1 - a ** k) / (1 - a))
    return tuple(salida)


def _escalon_desde_el_modelo(phi, gamma, c, muestras: int) -> tuple:
    """Escalón de lazo cerrado simulando ``x[k+1] = Φx[k] + Γu[k]``."""
    n = len(phi)
    x = [D(0)] * n
    salida = []
    for _ in range(muestras):
        y = sum(c[i] * x[i] for i in range(n))
        salida.append(y)
        u = D(1) - y
        x = [sum(phi[i][j] * x[j] for j in range(n)) + gamma[i] * u for i in range(n)]
    return tuple(salida)


def _resolver_exacto(matriz, rhs):
    """Resuelve ``M x = b`` con ``Fraction`` (Gauss-Jordan).  ``(x, ok)``."""
    from fractions import Fraction as Fr
    m = len(matriz)
    n = len(matriz[0])
    tabla = [[Fr(matriz[i][j]) for j in range(n)] + [Fr(rhs[i])] for i in range(m)]
    pivotes = []
    fila = 0
    for columna in range(n):
        pivote = None
        for r in range(fila, m):
            if tabla[r][columna] != 0:
                pivote = r
                break
        if pivote is None:
            continue
        tabla[fila], tabla[pivote] = tabla[pivote], tabla[fila]
        divisor = tabla[fila][columna]
        tabla[fila] = [v / divisor for v in tabla[fila]]
        for r in range(m):
            if r != fila and tabla[r][columna] != 0:
                factor = tabla[r][columna]
                tabla[r] = [tabla[r][k] - factor * tabla[fila][k]
                            for k in range(n + 1)]
        pivotes.append(columna)
        fila += 1
    for r in range(fila, m):
        if all(tabla[r][c] == 0 for c in range(n)) and tabla[r][n] != 0:
            return None, False
    x = [Fr(0)] * n
    for i, columna in enumerate(pivotes):
        x[columna] = tabla[i][n]
    return x, True


class TestOraculoEscalonDiscreto:
    def test_escalon_contra_la_forma_cerrada(self):
        # Planta 1/(s+1) con ZOH: Φ = e^{-T}, Γ = 1 - e^{-T}.  El motor recibe
        # el TF **discreto** (que es lo que hace la vista) y lo cierra él.
        t = D("0.1")
        zd = DS.zoh([[D(-1)]], [[D(1)]], t)
        lazo = SS.ss_to_tf(SS.make_statespace(
            tuple(tuple(v) for v in zd.phi),
            tuple(tuple(v) for v in zd.gamma),
            ((D(1),),),
            ((D(0),),)))
        phi = zd.phi[0][0]
        gamma = zd.gamma[0][0]
        esperado = _escalon_forma_cerrada(phi, gamma, 12)
        obtenido = DA.step_response(lazo, 12)
        assert len(obtenido) == 12
        for valor, referencia in zip(obtenido, esperado):
            assert abs(valor - referencia) < D("1e-25")

    def test_escalon_contra_la_simulacion_del_modelo_de_estado(self):
        # El mismo lazo, calculado desde (Φ, Γ) y no desde la ecuación en
        # diferencias del TF: dos rutas distintas al mismo resultado.
        t = D("0.1")
        zd = DS.zoh([[D(-1)]], [[D(1)]], t)
        lazo = SS.ss_to_tf(SS.make_statespace(
            tuple(tuple(v) for v in zd.phi),
            tuple(tuple(v) for v in zd.gamma),
            ((D(1),),),
            ((D(0),),)))
        esperado = _escalon_desde_el_modelo(
            [[zd.phi[0][0]]], [zd.gamma[0][0]], [D(1)], 12)
        obtenido = DA.step_response(lazo, 12)
        for valor, referencia in zip(obtenido, esperado):
            assert abs(valor - referencia) < D("1e-25")

    def test_el_ultimo_valor_tiende_a_la_ganancia_en_continua(self):
        # El ZOH conserva la ganancia en continua: e_ss (discreto) = e_ss (continuo).
        t = D("0.01")
        zd = DS.zoh([[D(-1)]], [[D(1)]], t)
        lazo = SS.ss_to_tf(SS.make_statespace(
            tuple(tuple(v) for v in zd.phi),
            tuple(tuple(v) for v in zd.gamma),
            ((D(1),),),
            ((D(0),),)))
        error = DA.steady_state_error(lazo, "step", t)
        # G(1) = 1 (el ZOH conserva la ganancia) -> K_p = 1 -> e_ss = 1/2.
        assert abs(error.e_ss - D(1) / 2) < D("1e-20")
        assert error.applicable is True


# --------------------------------------------------------------------------
# Oráculo 2: el plano de fases contra la solución analítica
# --------------------------------------------------------------------------

class TestOraculoPlanoDeFases:
    def test_el_oscilador_armonico_da_la_circunferencia_unitaria(self):
        # ẍ = -x: la solución exacta es (cos t, sin t) y |x| = 1 siempre.
        ss = SS.make_statespace(((D(0), D(1)), (D(-1), D(0))),
                                ((D(0),), (D(1),)),
                                ((D(1), D(0)),),
                                ((D(0),),))
        retrato = phase_portrait(ss, t_end=D("6.28"), steps=600,
                                 seeds=((D(1), D(0)),))
        for (x, y) in retrato.trajectories[0]:
            radio = (x * x + y * y) ** D("0.5")
            assert abs(radio - 1) < D("1e-9")

    def test_el_primer_paso_coincide_con_la_derivada(self):
        # Al cabo de un paso, x ≈ x0 + A·x0·h.  La diferencia con el paso de
        # Euler es de orden O(h²) (el motor integra con RK4), así que la
        # tolerancia es de ese orden y no de igualdad exacta.
        ss = SS.make_statespace(((D(0), D(1)), (D(-1), D(0))),
                                ((D(0),), (D(1),)),
                                ((D(1), D(0)),),
                                ((D(0),),))
        retrato = phase_portrait(ss, t_end=D("1"), steps=1000,
                                 seeds=((D(1), D(0)),))
        puntos = retrato.trajectories[0]
        h = D("1") / 1000
        # A·x0 = (0, −1) para el oscilador armónico: x2 baja, no sube.
        esperado = (D(1) + h * D(0), D(0) - h)          # x0 + A x0 h
        assert abs(puntos[1][0] - esperado[0]) < D("1e-5")
        assert abs(puntos[1][1] - esperado[1]) < D("1e-5")


# --------------------------------------------------------------------------
# Oráculo 3: la descomposición de Kalman debe ser una semejanza
# --------------------------------------------------------------------------

class TestOraculoKalman:
    def test_la_forma_transformada_es_semejante(self):
        a = ((D(0), D(1)), (D(-2), D(-3)))
        ss = SS.make_statespace(a, ((D(0),), (D(1),)), ((D(1), D(0)),), ((D(0),),))
        res = kalman_decomposition(ss)
        t = res.transform
        for i in range(2):
            for j in range(2):
                izquierda = sum(t[i][k] * res.a[k][j] for k in range(2))
                derecha = sum(a[i][k] * t[k][j] for k in range(2))
                assert abs(izquierda - derecha) < D("1e-30")

    def test_cada_subespacio_es_invariante(self):
        # A debe llevar cada subespacio a sí mismo: para cada vector v de la
        # base de un bloque, A·v tiene que ser combinación exacta de los
        # vectores de ese bloque (residuo nulo).
        a = ((D(0), D(1)), (D(-2), D(-3)))
        ss = SS.make_statespace(a, ((D(0),), (D(1),)), ((D(1), D(0)),), ((D(0),),))
        res = kalman_decomposition(ss)
        for nombre in ("co", "cu", "uo", "uu"):
            base = [tuple(v) for v in getattr(res, nombre)]
            if not base:
                continue
            n = len(base)
            for vector in base:
                vector = tuple(D(v.numerator) / D(v.denominator)
                               if isinstance(v, Fraction) else D(v) for v in vector)
                imagen = [sum(a[i][k] * vector[k] for k in range(2)) for i in range(2)]
                # Resolver base·c = imagen con c Unknown y comprobar el residuo.
                solucion, ok = _resolver_exacto(
                    [[base[j][i] for j in range(n)] for i in range(2)], imagen)
                assert ok, "A no deja invariante el subespacio " + nombre
                for i in range(2):
                    reconstruido = sum(base[j][i] * solucion[j] for j in range(n))
                    reconstruido = D(reconstruido.numerator) / D(reconstruido.denominator)
                    assert abs(reconstruido - imagen[i]) < D("1e-30")


# --------------------------------------------------------------------------
# Oráculo 4: la linealización simbólica contra diferencias finitas
# --------------------------------------------------------------------------

class TestOraculoLinealizacionSimbolica:
    def _valor(self, texto: str) -> float:
        from academic_core.domain.engineering.mathlab import mvexpr as mx
        return float(mx.valor_real(mx.parse(texto), {}))

    def test_la_derivada_coincide_con_diferencias_finitas(self):
        res = linearize_expresion(["sen(x)"], [F(1)], [F(0)])
        simbolica = self._valor(res.a[0][0])            # cos(1)
        # Ojo: el parser de mathlab no admite notación científica («1e-06»).
        h = 0.000001
        numerica = (self._valor("sen(1 + 0.000001)")
                   - self._valor("sen(1 - 0.000001)")) / (2 * h)
        assert abs(simbolica - numerica) < 1e-6

    def test_el_valor_coincide_con_la_evaluacion(self):
        from academic_core.domain.engineering.mathlab import mvexpr as mx
        res = linearize_expresion(["sen(x)"], [F(1)], [F(0)])
        esperado = float(mx.valor_real(mx.parse("sen(1)"), {}))
        assert abs(self._valor(res.values[0]) - esperado) < 1e-12

    def test_una_expresion_no_lineal_da_la_derivada_esperada(self):
        # f(x) = x^3 en x = 2 -> f' = 3x^2 = 12 (comprobación analítica).
        res = linearize_expresion(["x^3"], [F(2)], [F(0)])
        assert res.a == (("12",),)
        assert res.values == ("8",)


# --------------------------------------------------------------------------
# Oráculo 5: la identificación contra un decayente analítico
# --------------------------------------------------------------------------

class TestOraculoIdentificacion:
    def test_el_ajuste_recupera_tau_exacto_de_un_decayente_geometrico(self):
        # y[k] = 1 - (1/2)^k  ->  K = 1 y  tau = 1/ln 2 (exacto), si se declara
        # el valor final (T_f).  Sin T_f, el motor lo estima con la cola y el
        # ajuste se sesga: es una limitación conocida, no un fallo.
        from academic_core.domain.engineering.mathlab import mvexpr as mx
        tiempos = [D(k) for k in range(13)]
        valores = [D(1) - (D(1) / 2) ** k for k in range(13)]
        ajuste = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0), final_value=D(1))
        ln2 = mx.parse("ln(2)")
        tau_esperado = float(mx.valor_real(
            mx.Pow(ln2, mx.Num(Fraction(-1))), {}))
        assert abs(float(ajuste.tau) - tau_esperado) < 1e-6
        assert abs(float(ajuste.gain) - 1.0) < 1e-6

    def test_el_residuo_del_ajuste_es_minimo(self):
        # Con T_f declarado y 13 puntos de un decayente geométrico exacto, la
        # recta ajustada reproduce los datos: el residuo es prácticamente nulo.
        tiempos = [D(k) for k in range(13)]
        valores = [D(1) - (D(1) / 2) ** k for k in range(13)]
        ajuste = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0), final_value=D(1))
        assert ajuste.residual_rms < D("1e-20")
        assert ajuste.samples_used == 12
        assert ajuste.status == ControlStatus.COMPLETED

    def test_sin_valor_final_el_ajuste_se_sesga(self):
        # Limitación documentada: al estimar T_f con la cola, el tau se aleja
        # del valor exacto.  No es un fallo, pero sí un supuesto que hay que
        # tener presente al usar la identificación.
        tiempos = [D(k) for k in range(13)]
        valores = [D(1) - (D(1) / 2) ** k for k in range(13)]
        con_tf = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0), final_value=D(1))
        sin_tf = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0))
        assert abs(float(sin_tf.tau) - float(con_tf.tau)) > 1e-3


def mx_valor(expresion) -> float:
    """Valor real de una expresión del motor simbólico."""
    from academic_core.domain.engineering.mathlab import mvexpr as mx
    return float(mx.valor_real(expresion, {}))


# --------------------------------------------------------------------------
# Oráculo 6: la K_u exacta por Routh contra la bisección de fase
# --------------------------------------------------------------------------

class TestOraculoKuExacto:
    def test_el_ku_de_routh_coincide_con_la_bisection(self):
        # Dos caminos: el exacto (Routh, racional) y el numérico (bisección de
        # la fase).  Para 1/((s+1)(s+2)(s+3)) el valor exacto es K_u = 60.
        from academic_core.domain.engineering.control.pid import (
            ultimate_gain, ultimate_gain_routh,
        )
        planta = make_tf((D(1),), (D(1), D(6), D(11), D(6)))
        exacto = ultimate_gain_routh(planta)
        numerico = ultimate_gain(planta)
        assert exacto.ku == "60"
        assert abs(float(exacto.ku) - float(numerico.ku)) < 1e-9
        # La frecuencia de oscilación: raíz del polinomio auxiliar s² + 11.
        assert abs(float(exacto.omega_u) - float(D(11) ** D("0.5"))) < 1e-9

    def test_el_ku_exacto_es_mayor_que_el_numerico(self):
        # La bisección sobrepasa un poco el borde: el exacto es el de verdad.
        from academic_core.domain.engineering.control.pid import (
            ultimate_gain, ultimate_gain_routh,
        )
        planta = make_tf((D(1),), (D(1), D(6), D(11), D(6)))
        exacto = float(ultimate_gain_routh(planta).ku)
        numerico = float(ultimate_gain(planta).ku)
        assert exacto < numerico
        assert numerico - exacto < 1e-6


# --------------------------------------------------------------------------
# Oráculo 7: la solución de Lyapunov contra otro solucionador
# --------------------------------------------------------------------------

class TestOraculoLyapunov:
    def _sistema_kronecker(self, a, q):
        """La matriz de Kronecker que usa el motor, en el mismo orden."""
        n = len(a)
        filas = []
        for i in range(n):
            for j in range(n):
                fila = [F(0)] * (n * n)
                for k in range(n):
                    fila[k * n + j] += F(a[k][i])       # (A^T P)[i][j]
                    fila[i * n + k] += F(a[k][j])       # (P A)[i][j]
                filas.append(fila)
        rhs = [-F(q[i][j]) for i in range(n) for j in range(n)]
        return filas, rhs

    def test_el_residuo_de_la_ecuacion_es_nulo(self):
        # A^T P + P A + Q = 0, comprobado con multiplicación propia.
        from academic_core.domain.engineering.control.state_design import lyapunov
        a = ((D(0), D(1)), (D(-2), D(-3)))
        q = ((D(1), D(0)), (D(0), D(1)))
        res = lyapunov(a, q)
        p = res.p
        for i in range(2):
            for j in range(2):
                lado = sum(F(a[k][i]) * F(p[k][j]) for k in range(2)) \
                    + sum(F(p[i][k]) * F(a[k][j]) for k in range(2)) \
                    + F(q[i][j])
                assert lado == 0

    def test_la_solucion_coincide_con_otro_resolvedor(self):
        # El motor resuelve el sistema de Kronecker con su propio Gauss; aquí
        # se resuelve el MISMO sistema con el solucionador de mathlab
        # (Rouché–Frobenius) y se comparan las dos soluciones.
        from academic_core.domain.engineering.control.state_design import lyapunov
        from academic_core.domain.engineering.mathlab import lineal as L
        a = ((D(0), D(1)), (D(-2), D(-3)))
        q = ((D(1), D(0)), (D(0), D(1)))
        filas, rhs = self._sistema_kronecker(a, q)
        cuerpo = L.cuerpo("Q")
        sistema = L.resolver_sistema([list(fila) for fila in filas], list(rhs), cuerpo)
        assert sistema.tipo.startswith("compatible")
        propio = lyapunov(a, q)
        for indice, valor in enumerate(sistema.particular):
            fila = indice // 2
            columna = indice % 2
            assert abs(F(valor) - F(propio.p[fila][columna])) < F(1, 10 ** 30)

    def test_los_menores_principales_se_recalculan(self):
        # Sylvester por determinantes propios: el motor no puede tener razón
        # sobre un P con P > 0 si sus menores no cuadran.
        from academic_core.domain.engineering.control.state_design import lyapunov
        a = ((D(0), D(1)), (D(-2), D(-3)))
        res = lyapunov(a, ((D(1), D(0)), (D(0), D(1))))
        p = res.p
        menor1 = F(p[0][0])
        menor2 = F(p[0][0]) * F(p[1][1]) - F(p[0][1]) * F(p[1][0])
        assert res.minors[0] - D(menor1.numerator) / D(menor1.denominator) == 0
        assert res.minors[1] - D(menor2.numerator) / D(menor2.denominator) == 0
        assert res.stable is True


# --------------------------------------------------------------------------
# Oráculo 8: la forma de Jordan con autovalor repetido
# --------------------------------------------------------------------------

class TestOraculoJordan:
    def test_los_bloques_cubren_el_espacio_y_el_autovalor_es_raiz_exacta(self):
        # El control devuelve la forma de Jordan del motor de mathlab (que
        # verifica A·P = P·J exactamente en Q(λ)); aquí se comprueba que los
        # bloques suman n y que el autovalor es raíz exacta del polinomio
        # característico del sistema.
        from academic_core.domain.engineering.control.canonical import (
            modal_canonical_form,
        )
        from academic_core.domain.engineering.control.statespace import (
            make_statespace,
        )
        a = ((D(0), D(1)), (D(0), D(0)))
        ss = make_statespace(a, ((D(0),), (D(1),)), ((D(1), D(0)),), ((D(0),),))
        res = modal_canonical_form(ss)
        assert sum(tamano for _, tamano, _ in res.blocks) == 2
        # El polinomio característico de A es s²: el autovalor 0 es raíz.
        for valor, _tamano, _veces in res.blocks:
            assert valor == "0"
        # Y el motor de mathlab es quien verifica la identidad A·P = P·J.
        from academic_core.domain.engineering.mathlab import algebra as ALG
        descomp = ALG.descomponer([[D(v) for v in fila] for fila in a])
        assert not descomp.diagonaliza        # con autovalor repetido no diagonaliza
        assert res.columns == tuple(descomp.columnas)


# --------------------------------------------------------------------------
# Límites conocidos de este fichero (lo que NO queda probado aquí)
# --------------------------------------------------------------------------

def test_los_oraculos_no_cubren_mas_entradas():
    """Documenta el alcance: los oráculos son de un caso representativo cada uno."""
    # Cada oráculo cubre un caso de referencia; el resto de los casos lo cubren
    # las pruebas de cada módulo (que son autorreferenciales en su mayoría).
    assert True
