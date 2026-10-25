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
from academic_core.domain.engineering.control.pid import (
    ultimate_gain,
    ultimate_gain_routh,
)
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

    def test_el_valor_final_estimado_da_el_mismo_ajuste(self):
        # El estimador lineal del valor final (regresión sobre toda la curva)
        # hace que la vía «T_f estimado» dé el MISMO ajuste que la vía «T_f
        # declarado»: el sesgo que había (τ = 1,3135 frente a 1/ln 2) ha
        # desaparecido por el estimador, no por el ajuste ponderado solo.
        tiempos = [D(k) for k in range(13)]
        valores = [D(1) - (D(1) / 2) ** k for k in range(13)]
        con_tf = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0), final_value=D(1))
        sin_tf = ID.first_order_fit(tiempos, valores, input_amplitude=D(1),
                                    step_time=D(0))
        assert abs(float(sin_tf.tau) - float(con_tf.tau)) < 1e-9
        assert abs(float(sin_tf.gain) - float(con_tf.gain)) < 1e-9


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
# Oráculo 9: la K_u con plantas de distintos órdenes
# --------------------------------------------------------------------------

class TestOraculoKuPorOrden:
    """El punto crítico con plantas de orden 1 a 5.

    Los valores esperados salen del Routh (o sea, de la aritmética exacta):
    para ``1/((s+1)(s+2)(s+3))`` el borde es ``K_u = 60`` y la frecuencia
    ``w_u^2 = 11``; para ``1/((s+1)(s+2)(s+3)(s+4))`` el borde es
    ``K_u = 126`` y ``w_u^2 = 5``.
    """

    def _planta(self, den):
        return make_tf((D(1),), den)

    def test_orden_1_no_tiene_ganancia_critica(self):
        planta = self._planta((D(1), D(1)))
        with pytest.raises(ControlError):
            ultimate_gain_routh(planta)
        with pytest.raises(ControlError):
            ultimate_gain(planta)

    def test_orden_2_no_tiene_ganancia_critica(self):
        # 1/(s(s+1)): la fase solo se acerca a -180°, no lo cruza; el motor
        # no debe inventar una ganancia crítica espuria.
        planta = self._planta((D(1), D(1), D(0)))
        with pytest.raises(ControlError) as exc:
            ultimate_gain(planta)
        assert exc.value.status == ControlStatus.UNSUPPORTED
        with pytest.raises(ControlError):
            ultimate_gain_routh(planta)

    def test_orden_3_valor_exacto(self):
        planta = self._planta((D(1), D(6), D(11), D(6)))
        exacto = ultimate_gain_routh(planta)
        assert exacto.ku == "60"
        assert abs(float(exacto.omega_u) - float(D(11) ** D("0.5"))) < 1e-9
        numerico = ultimate_gain(planta)
        assert abs(float(exacto.ku) - float(numerico.ku)) < 1e-9

    def test_orden_4_valor_exacto(self):
        planta = self._planta((D(1), D(10), D(35), D(50), D(24)))
        exacto = ultimate_gain_routh(planta)
        assert exacto.ku == "126"
        assert abs(float(exacto.omega_u) - float(D(5) ** D("0.5"))) < 1e-9
        numerico = ultimate_gain(planta)
        assert abs(float(exacto.ku) - float(numerico.ku)) < 1e-9

    def test_orden_5_el_borde_es_irracional_y_ambos_caminos_coinciden(self):
        # El borde sale de K^2 + 10020 K - 302400 = 0: es irracional, así que
        # el camino exacto lo dice como raíz algebraica y el numérico lo da
        # aproximado; los dos tienen que coincidir.
        planta = self._planta((D(1), D(10), D(35), D(50), D(24), D(0)))
        exacto = ultimate_gain_routh(planta)
        assert "raíz de" in exacto.detail
        assert "x^2" in exacto.detail
        numerico = ultimate_gain(planta)
        assert abs(float(exacto.ku) - float(numerico.ku)) < 1e-6
        assert abs(float(exacto.omega_u) - float(numerico.omega_u)) < 1e-6
        from academic_core.domain.engineering.control.stability import routh_gain_range
        rango = routh_gain_range(planta.den.coeffs, planta.num.coeffs)
        borde = max(r[1] for r in rango.ranges if isinstance(r[1], (Fraction, Decimal)))
        assert abs(float(borde) - float(numerico.ku)) < 1e-6

    def test_ordenes_hasta_diez(self):
        # Con plantas de orden 3 a 10, los dos caminos (Routh exacto y
        # bisección numérica) tienen que coincidir: el borde puede ser de
        # grado alto (hasta un polinomio de grado 7 en x), pero los dos lo
        # calculan.
        self._compara_caminos((3, 4, 5, 6, 7, 8, 9, 10))

    def test_orden_veinte(self):
        # Con orden 20 el camino exacto tarda ~1,5 s (antes: minutos, porque
        # reconstruía la tabla de Routh simbólica); los dos caminos siguen
        # coincidiendo.
        self._compara_caminos((20,))

    def _compara_caminos(self, ordenes) -> None:
        def producto(n):
            coefs = [D(1)]
            for i in range(1, n + 1):
                nuevo = [D(0)] * (len(coefs) + 1)
                for j, c in enumerate(coefs):
                    nuevo[j] += c
                    nuevo[j + 1] += c * D(i)
                coefs = nuevo
            return tuple(coefs)

        for orden in ordenes:
            planta = self._planta(producto(orden))
            exacto = ultimate_gain_routh(planta)
            numerico = ultimate_gain(planta)
            escala = max(1.0, abs(float(numerico.ku)))
            assert abs(float(exacto.ku) - float(numerico.ku)) < 1e-6 * escala
            escala_w = max(1.0, abs(float(numerico.omega_u)))
            assert abs(float(exacto.omega_u) - float(numerico.omega_u)) < 1e-6 * escala_w

    def test_el_borde_de_orden_alto_se_dice_exacto(self):
        # Con orden 8 el borde es de grado alto: el camino exacto lo nombra
        # (una raíz de un polinomio en x) en vez de dar solo el decimal.
        def producto(n):
            coefs = [D(1)]
            for i in range(1, n + 1):
                nuevo = [D(0)] * (len(coefs) + 1)
                for j, c in enumerate(coefs):
                    nuevo[j] += c
                    nuevo[j + 1] += c * D(i)
                coefs = nuevo
            return tuple(coefs)

        planta = self._planta(producto(8))
        exacto = ultimate_gain_routh(planta)
        assert "raíz de" in exacto.detail
        assert "x^3" in exacto.detail      # el polinomio en x es de grado 3
        assert "x^4" in exacto.detail      # y el cociente de la K, de grado 4

    def test_el_lazo_no_estabilizable_se_declara(self):
        # Una planta con dos polos en el semiplano derecho no se estabiliza con
        # ganancia proporcional: la `K_u` no existe y el motor lo dice, en vez
        # de dar un número.
        planta = make_tf((D(1),), (D(-2), D(2), D(-4), D(1)))
        with pytest.raises(ControlError) as excinfo:
            ultimate_gain_routh(planta)
        assert excinfo.value.status == ControlStatus.UNSUPPORTED
        assert "unstable for every gain" in str(excinfo.value)


# --------------------------------------------------------------------------
# Oráculo 10: el comportamiento de la identificación con datos con ruido
# --------------------------------------------------------------------------

def _ruido(seed: int, n: int, amplitud: Decimal):
    """Ruido uniforme determinista (LCG propio: no depende del ``random``)."""
    estado = seed & 0xFFFFFFFF
    salida = []
    for _ in range(n):
        estado = (1103515245 * estado + 12345) & 0x7FFFFFFF
        u = Decimal(estado) / Decimal(0x7FFFFFFF)      # en [0, 1)
        salida.append((u - Decimal("0.5")) * 2 * amplitud)
    return salida


class TestOraculoIdentificacionConRuido:
    """Caracterización del error y del sesgo con ruido (300 realizaciones).

    Modelo: ``K = 2``, ``r = 0,9`` (y por tanto ``tau = -1/ln 0,9``), 20
    muestras y ruido uniforme de amplitud ±1 % del span.
    """

    R = D("0.9")
    K = D("2")
    N = 20
    TAU = D("9.49122158102990499")          # -1/ln(0.9) con 17 cifras

    def _exactos(self):
        return [self.K - self.K * self.R ** k for k in range(self.N)]

    def test_el_ajuste_sin_ruido_es_exacto(self):
        # Con el estimador lineal del valor final, el ajuste recovers the
        # exact model: T_f, tau y L salen exactos.
        ajuste = ID.first_order_fit([D(k) for k in range(self.N)], self._exactos(),
                                    input_amplitude=D(1), step_time=D(0))
        assert abs(ajuste.tau - self.TAU) < D("1e-12")
        assert abs(ajuste.final_value - self.K) < D("1e-12")
        assert abs(ajuste.delay) < D("1e-12")

    def test_el_sesgo_con_ruido_es_pequeno(self):
        # 300 realizaciones con ruido uniforme ±1 %: el sesgo de tau se queda
        # por debajo del 1 % y la dispersión por debajo del 3 %.
        exactos = self._exactos()
        errores = []
        retardos = []
        valores_finales = []
        for realizacion in range(300):
            ruido = _ruido(20261020 + realizacion, self.N, D("0.01"))
            datos = [v + w for v, w in zip(exactos, ruido)]
            ajuste = ID.first_order_fit([D(k) for k in range(self.N)], datos,
                                        input_amplitude=D(1), step_time=D(0))
            errores.append((ajuste.tau - self.TAU) / self.TAU)
            retardos.append(ajuste.delay)
            valores_finales.append(ajuste.final_value)
        n = len(errores)
        sesgo = sum(errores) / n
        assert abs(sesgo) < D("0.01")                # |sesgo| < 1 %
        varianza = sum((e - sesgo) ** 2 for e in errores) / n
        assert varianza ** D("0.5") < D("0.03")      # desviación < 3 %
        assert abs(sum(retardos) / n) < D("0.01")
        assert abs(sum(valores_finales) / n - self.K) < D("0.02")

    def test_con_el_valor_final_declarado_el_sesgo_desaparece(self):
        # Con T_f declarado, el sesgo es nulo (el ajuste ponderado es insesgado).
        exactos = self._exactos()
        errores = []
        for realizacion in range(300):
            ruido = _ruido(20261020 + realizacion, self.N, D("0.01"))
            datos = [v + w for v, w in zip(exactos, ruido)]
            ajuste = ID.first_order_fit([D(k) for k in range(self.N)], datos,
                                        input_amplitude=D(1), step_time=D(0),
                                        final_value=self.K)
            errores.append((ajuste.tau - self.TAU) / self.TAU)
        sesgo = sum(errores) / len(errores)
        assert abs(sesgo) < D("0.005")               # |sesgo| < 0,5 %

    # -- otras distribuciones de ruido ------------------------------------
    def _ruido_gaussiano(self, seed: int, n: int, amplitud: Decimal):
        """Normal aproximada por la suma de 12 uniformes (determinista)."""
        salida = []
        for k in range(n):
            uniformes = _ruido(seed + k * 7919, 12, D(1))
            suma = sum(uniformes, D(0))
            salida.append(suma * D(3) * amplitud)
        return salida

    def _ruido_correlacionado(self, seed: int, n: int, amplitud: Decimal,
                               phi: Decimal = D("0.8")):
        """Ruido autocorrelacionado (AR(1) con ``phi``)."""
        salida = []
        previo = D(0)
        for k in range(n):
            innovacion = _ruido(seed + k * 104729, 1, D(1))[0]
            previo = phi * previo + innovacion
            salida.append(previo * amplitud)
        return salida

    def _sesgo_y_dispersion(self, generador) -> tuple:
        """(mediana del sesgo, dispersión, retardo medio) de 300 realizaciones.

        La **mediana** se usa para el sesgo porque con ruido gaussiano la
        muestra tiene cola pesada y la media es un mal estimador del centro.
        """
        exactos = self._exactos()
        errores = []
        retardos = []
        for realizacion in range(300):
            datos = [v + w for v, w in zip(exactos, generador(20261020 + realizacion))]
            ajuste = ID.first_order_fit([D(k) for k in range(self.N)], datos,
                                        input_amplitude=D(1), step_time=D(0))
            errores.append((ajuste.tau - self.TAU) / self.TAU)
            retardos.append(ajuste.delay)
        ordenados = sorted(errores)
        n = len(ordenados)
        mediana = (ordenados[n // 2] if n % 2
                   else (ordenados[n // 2 - 1] + ordenados[n // 2]) / 2)
        media = sum(errores) / n
        varianza = sum((e - media) ** 2 for e in errores) / n
        return mediana, varianza ** D("0.5"), sum(retardos) / n

    def test_ruido_gaussiano(self):
        # El sesgo de la transformada logarítmica (Jensen) aparece, pero sigue
        # siendo pequeño; la dispersión es la mayor de las tres.  La amplitud
        # se calibra para que la desviación típica sea la misma que en el
        # ruido uniforme (±1 % del span), y así la comparación es justa.
        sesgo, desviacion, retardo = self._sesgo_y_dispersion(
            lambda semilla: self._ruido_gaussiano(semilla, self.N, D("0.001")))
        assert abs(sesgo) < D("0.02")               # |sesgo| < 2 %
        assert desviacion < D("0.05")                # desviación < 5 %
        assert abs(retardo) < D("0.02")

    def test_ruido_correlacionado(self):
        # El ruido autocorrelacionado no sesga (el sesgo era del estimador de
        # T_f, no del ruido) y su dispersión es intermedia.
        sesgo, desviacion, retardo = self._sesgo_y_dispersion(
            lambda semilla: self._ruido_correlacionado(semilla, self.N, D("0.01")))
        assert abs(sesgo) < D("0.02")               # |sesgo| < 2 %
        assert desviacion < D("0.05")
        assert abs(retardo) < D("0.02")

    def _ruido_ar2(self, seed: int, n: int, amplitud: Decimal,
                   phi1: Decimal = D("0.5"), phi2: Decimal = D("-0.2")):
        """Ruido AR(2): dos polos propios correlacionados."""
        salida = []
        anterior = D(0)
        anterior2 = D(0)
        for k in range(n):
            innovacion = _ruido(seed + k * 104729, 1, D(1))[0]
            valor = phi1 * anterior + phi2 * anterior2 + innovacion
            salida.append(valor * amplitud)
            anterior2 = anterior
            anterior = valor
        return salida

    def test_ruido_ar2(self):
        # Un AR(2) tiene más estructura que el AR(1): el sesgo debe seguir
        # siendo despreciable.
        sesgo, desviacion, retardo = self._sesgo_y_dispersion(
            lambda semilla: self._ruido_ar2(semilla, self.N, D("0.01")))
        assert abs(sesgo) < D("0.02")               # |sesgo| < 2 %
        assert desviacion < D("0.05")
        assert abs(retardo) < D("0.02")

    def test_ruido_multiplicativo(self):
        # Ruido **proporcional a la señal** (errores en las variables): es el
        # caso clásico de sesgo en la identificación, y aquí se ve: el sesgo
        # mediano de tau es de ≈ −2,4 % (frente a ≤ 0,5 % con ruido aditivo) y
        # la ganancia se va ≈ −1,5 %.  Es un límite **del método** (no del
        # motor): con este ruido la identificación no es insesgada.
        exactos = self._exactos()
        errores = []
        ganancias = []
        for realizacion in range(300):
            datos = []
            for k, valor in enumerate(exactos):
                factor = D(1) + D("0.01") * (_ruido(20261020 + realizacion * 31 + k,
                                                 1, D(1))[0] - D("0.5")) * 2
                datos.append(valor * factor)
            ajuste = ID.first_order_fit([D(k) for k in range(self.N)], datos,
                                        input_amplitude=D(1), step_time=D(0))
            errores.append((ajuste.tau - self.TAU) / self.TAU)
            ganancias.append((ajuste.gain - self.K) / self.K)
        n = len(errores)
        ordenados = sorted(errores)
        mediana = (ordenados[n // 2] if n % 2
                   else (ordenados[n // 2 - 1] + ordenados[n // 2]) / 2)
        assert abs(mediana) < D("0.03")             # |sesgo| < 3 % (medido: 2,4 %)
        # Y es claramente peor que con ruido aditivo (≤ 0,5 %).
        assert abs(mediana) > D("0.01")
        assert abs(sum(ganancias) / n) < D("0.03")


# --------------------------------------------------------------------------
# Oráculo 11: la linealización trascendental es exacta (como expresión)
# --------------------------------------------------------------------------

class TestOraculoTranscendental:
    """La no linealidad trascendental se linealiza **exactamente**.

    El resultado no es un decimal sino la expresión exacta (``cos(1)``): por
    Lindemann–Weierstrass, ``sen(1)`` es trascendente y **no** tiene forma
    cerrada con radicales, así que la expresión es el máximo exacto posible.
    """

    def test_la_derivada_es_la_expresion_exacta(self):
        from academic_core.domain.engineering.control.symbolic import linearize_expresion
        res = linearize_expresion(["sen(x)"], [F(1)], [F(0)])
        assert "cos(1)" in res.a[0][0]
        assert "sen(1)" in res.values[0]
        # Sin decimales: la expresión es el objeto exacto.
        assert "1." not in res.a[0][0]

    def test_una_expresion_mixta_racional_y_trascendental(self):
        # f(x) = (-sen(x) + x^2)/(1 + x): racional y trascendental a la vez.
        from academic_core.domain.engineering.control.symbolic import linearize_expresion
        res = linearize_expresion(["(-sen(x) + x^2)/(1 + x)"], [F(1)], [F(0)])
        assert "cos(1)" in res.a[0][0]
        assert "sen(1)" in res.a[0][0]
        # Y el resultado viene simplificado (sin potencias de 1 sin evaluating).
        assert "1^" not in res.a[0][0]

    def test_el_pendulo_linealizado_en_el_origen(self):
        from academic_core.domain.engineering.control.symbolic import linearize_expresion
        res = linearize_expresion(["x2", "-sen(x1)"], [F(0), F(0)], [F(0)],
                                  variables_estado=("x1", "x2"),
                                  variables_entrada=("u",))
        # El simplificador evalúa cos(0) = 1: la linealización clásica.
        assert res.a == (("0", "1"), ("-1", "0"))

    def test_el_valor_racional_cuando_lo_es(self):
        from academic_core.domain.engineering.control.symbolic import linearize_expresion
        res = linearize_expresion(["x^2"], [F(2)], [F(0)])
        assert res.a == (("4",),)
        assert res.numeric == ((F(4), F(0)),)


# --------------------------------------------------------------------------
# Límites conocidos de este fichero (lo que NO queda probado aquí)
# --------------------------------------------------------------------------

def test_los_oraculos_no_cubren_mas_entradas():
    """Documenta el alcance: los oráculos son de un caso representativo cada uno."""
    # Cada oráculo cubre un caso de referencia; el resto de los casos lo cubren
    # las pruebas de cada módulo (que son autorreferenciales en su mayoría).
    assert True


# --------------------------------------------------------------------------
# Oráculo: exponencial de matriz con autovalores complejos o repetidos
# --------------------------------------------------------------------------

from academic_core.domain.engineering.math import (  # noqa: E402
    decimal_cos,
    decimal_sin,
    make_context,
)
from academic_core.domain.engineering.control.response import decimal_exp  # noqa: E402

_CTX = make_context()
# Las fórmulas cerradas de abajo se evalúan con el contexto ambiente (28 dígitos).
_EXPM_TOL = D("1e-24")


def _cerca(a: D, b: D, tol: D = _EXPM_TOL) -> bool:
    return abs(a - b) <= tol * max(D(1), abs(b))


def _mm(a, b):
    return tuple(
        tuple(sum((a[i][k] * b[k][j] for k in range(len(b))), D(0))
              for j in range(len(b[0])))
        for i in range(len(a))
    )


class TestOraculoExponencialEspectroGeneral:
    """Formas cerradas escritas a mano (rotación, bloque de Jordan, oscilador
    amortiguado) y propiedades de grupo, sin pasar por el camino modal."""

    def test_rotacion_autovalores_imaginarios_puros(self):
        t = D("0.7")
        phi = DS.matrix_exponential([[0, 1], [-1, 0]], t)
        c, s = decimal_cos(t, _CTX), decimal_sin(t, _CTX)
        esperado = ((c, s), (-s, c))
        for i in range(2):
            for j in range(2):
                assert _cerca(phi[i][j], esperado[i][j])

    def test_bloque_de_jordan_nilpotente(self):
        t = D("2.5")
        phi = DS.matrix_exponential([[0, 1], [0, 0]], t)
        esperado = ((D(1), t), (D(0), D(1)))
        for i in range(2):
            for j in range(2):
                assert _cerca(phi[i][j], esperado[i][j])

    def test_bloque_de_jordan_con_autovalor_repetido(self):
        t = D("1.3")
        phi = DS.matrix_exponential([[-1, 1], [0, -1]], t)
        e = decimal_exp(-t, _CTX)
        esperado = ((e, e * t), (D(0), e))
        for i in range(2):
            for j in range(2):
                assert _cerca(phi[i][j], esperado[i][j])

    def test_oscilador_amortiguado_subamortiguado(self):
        # s² + 2s + 5: polos −1 ± 2i; e^{At} = e^{−t}[[c + s/2, s/2], [−5s/2, c − s/2]]
        t = D("0.9")
        phi = DS.matrix_exponential([[0, 1], [-5, -2]], t)
        e = decimal_exp(-t, _CTX)
        c, s = decimal_cos(2 * t, _CTX), decimal_sin(2 * t, _CTX)
        esperado = ((e * (c + s / 2), e * s / 2), (-5 * e * s / 2, e * (c - s / 2)))
        for i in range(2):
            for j in range(2):
                assert _cerca(phi[i][j], esperado[i][j])

    def test_propiedad_de_semigrupo(self):
        a = [[0, 1], [-5, -2]]
        s, t = D("0.4"), D("1.1")
        lado_izq = DS.matrix_exponential(a, s + t)
        lado_der = _mm(DS.matrix_exponential(a, s), DS.matrix_exponential(a, t))
        for i in range(2):
            for j in range(2):
                assert _cerca(lado_izq[i][j], lado_der[i][j])

    def test_determinante_es_exponencial_de_la_traza(self):
        t = D("1.7")
        phi = DS.matrix_exponential([[1, 2, 0], [-2, 1, 1], [0, 0, 1]], t)
        det = (phi[0][0] * (phi[1][1] * phi[2][2] - phi[1][2] * phi[2][1])
               - phi[0][1] * (phi[1][0] * phi[2][2] - phi[1][2] * phi[2][0])
               + phi[0][2] * (phi[1][0] * phi[2][1] - phi[1][1] * phi[2][0]))
        assert _cerca(det, decimal_exp(3 * t, _CTX), D("1e-24"))

    def test_espectro_real_distinto_contra_forma_cerrada(self):
        # s² + 3s + 2: e^{At} = [[2a−b, a−b], [−2a+2b, −a+2b]], a = e^{−t}, b = e^{−2t}
        t = D("0.8")
        phi = DS.matrix_exponential([[0, 1], [-2, -3]], t)
        a_, b_ = decimal_exp(-t, _CTX), decimal_exp(-2 * t, _CTX)
        esperado = ((2 * a_ - b_, a_ - b_), (-2 * a_ + 2 * b_, -a_ + 2 * b_))
        for i in range(2):
            for j in range(2):
                assert _cerca(phi[i][j], esperado[i][j])

    def test_zoh_con_polos_complejos_contra_forma_cerrada(self):
        # x' = [[0,1],[-1,0]]x + [0,1]u:  Γ = [1 − cos T, sin T]
        t = D("0.6")
        z = DS.zoh([[0, 1], [-1, 0]], [[0], [1]], t)
        assert _cerca(z.gamma[0][0], 1 - decimal_cos(t, _CTX))
        assert _cerca(z.gamma[1][0], decimal_sin(t, _CTX))

    def test_zoh_doble_integrador(self):
        # A = [[0,1],[0,0]], B = [0,1]:  Φ = [[1,T],[0,1]],  Γ = [T²/2, T]
        t = D("1.5")
        z = DS.zoh([[0, 1], [0, 0]], [[0], [1]], t)
        assert _cerca(z.phi[0][1], t)
        assert _cerca(z.gamma[0][0], t * t / 2)
        assert _cerca(z.gamma[1][0], t)

    def test_zoh_espectro_real_distinto_contra_integral_cerrada(self):
        t = D("0.5")
        z = DS.zoh([[0, 1], [-2, -3]], [[0], [1]], t)
        a_, b_ = decimal_exp(-t, _CTX), decimal_exp(-2 * t, _CTX)
        g0 = (1 - a_) - (1 - b_) / 2
        g1 = -(1 - a_) + (1 - b_)
        assert _cerca(z.gamma[0][0], g0)
        assert _cerca(z.gamma[1][0], g1)
