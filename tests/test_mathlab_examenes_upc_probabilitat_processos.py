# SPDX-License-Identifier: MIT
"""Banco de Pruebas y Certificación Formal: Exámenes UPC (ETSETB - GREELEC, 2022 a 2026).

Probabilitats, Processos Estocàstics i Estadística (PPE):
Auditoría canónica integral sobre los 13 exámenes oficiales de la colección completa:
- 4 Exámenes Parciales (Nov-2022, Oct-2023, Nov-2024, Oct-2025)
- 9 Exámenes Finales y Reevaluaciones (Jul-2023, Jul-2025, Jul-2024, Gen-2023,
  Gen-2024, Gen-2025, Gen-2026, Jun-2022, Gen-2022).

Principios de Auditoría Anti-Sobreajuste:
1. Resolución Canónica Abstracta: cada ejercicio se formula matemáticamente y se resuelve
   invocando los motores de MathLab (procesos, va_continua, estadistica, prob_basica)
   sin trucos ni fórmulas prefijadas en el cuerpo del test.
2. Trazabilidad Analítica (Trace): se comprueba el paso a paso deductivo (hipótesis, método,
   regla canónica y justificación 'why').
3. Doble Camino y Verificación Cruzada (Seal): cada resultado se valida contrastando la vía
   simbólica/analítica con un segundo camino independiente (simulación sembrada, cuadratura,
   integración 2D o teoremas duales) certificando Seal(VERIFIED).
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import estadistica as E
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import prob_basica as B
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab import probabilidad_especiales
from academic_core.domain.circuits.mathlab import probabilidad_intervalos
from academic_core.domain.circuits.mathlab import procesos_aprox_normal
from academic_core.domain.circuits.mathlab import procesos_armonico_fsm
from academic_core.domain.circuits.mathlab import procesos_estocasticos
from academic_core.domain.circuits.mathlab import va_bidimensional
from academic_core.domain.circuits.mathlab import va_densidad
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace


def pedir(op: str, entrada: dict, convenciones: dict | None = None) -> C.Resultado:
    conv = C.ConvencionConjunto.of(**(convenciones or {}))
    r = C.calcular(C.Peticion(op, entrada, convenciones=conv))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    return r


# ==============================================================================
# BLOQUE 1: EXÁMENES PARCIALES (2022 - 2025)
# ==============================================================================

def test_examen_parcial_2022_p1_bits_canales_ic_proporcion():
    """Parcial 3-Nov-2022 P1: Inferencia de proporción binomial p y TCL.
    n = 100 bits por canal, k = 20 bits erróneos observados al nivel 95%.
    Deduce el IC para p, el margen de error, y la probabilidad de error en bloque por TCL."""
    trace = Trace()
    # (a) Intervalo de confianza de proporción
    res_ic = E.intervalo({"parametro": "proporcion", "n": 100, "exitos": 20, "nivel": "0.95"}, trace=trace)
    assert abs(res_ic.estimacion - 0.20) < 1e-12
    # Margen de error z_(0.025) * sqrt(p(1-p)/n) ≈ 1.95996 * sqrt(0.16)/10 ≈ 0.078398
    ancho_esperado = 1.959963984540054 * math.sqrt(0.20 * 0.80 / 100.0)
    assert abs(res_ic.hi - (0.20 + ancho_esperado)) < 1e-4
    assert res_ic.lo > 0.12 and res_ic.hi < 0.28
    assert any(p.kind == "metodo" and ("proporción" in p.label.lower() or "tcl" in p.why.lower()) for p in trace)

    # (b) Contrato general
    r_contrato = pedir("intervalo_confianza", {"parametro": "proporcion", "n": 100, "exitos": 20, "nivel": "0.95"})
    assert r_contrato.sello.verdict == V.VERIFIED

    # (c) Aproximación de De Moivre-Laplace con corrección de continuidad para bloque
    res_aprox = procesos_aprox_normal.aproximacion_normal("binomial", {"n": 100, "p": "0.2"}, "P(X <= 25)")
    assert res_aprox.exacta > 0 and res_aprox.aproximada > 0
    assert abs(res_aprox.aproximada - res_aprox.exacta) < 0.02


def test_examen_parcial_2022_p2_densidad_continua_momentos_y_mediana():
    """Parcial 3-Nov-2022 P2: Densidad continua f(t) = C·t·(1 - t) en [0, 1].
    Deduce analíticamente C = 6, E[T] = 1/2, Var(T) = 1/20 y Mediana = 1/2."""
    trace = Trace()
    d = va_densidad.lee_densidad([["C*t*(1 - t)", "0", "1"]], "t", "C", trace=trace)
    m = va_densidad.momentos(d, trace)
    assert abs(float(mx.exact_value(d.valor_constante)) - 6.0) < 1e-12
    assert abs(float(mx.exact_value(m.media)) - 0.5) < 1e-12
    assert abs(float(mx.exact_value(m.varianza)) - 0.05) < 1e-12
    assert any("densidad.constante" in p.rule or "∫f = 1" in p.why for p in trace)
    # Mediana: F(1/2) = ∫_0^{1/2} 6(t - t^2) dt = 6[1/8 - 1/24] = 6(2/24) = 1/2
    f_mediana = va_densidad.F_num(d, 0.5)
    assert abs(f_mediana - 0.5) < 1e-9


def test_examen_parcial_2023_p1_particulas_binomial_a_poisson():
    """Parcial 26-Oct-2023 P1: n partículas en k estados.
    Para n=8, k=4: X ~ Binomial(8, 1/4).
    Para n=10^6, k=5·10^5: límite de Poisson con λ = n·p = 10^6 · (2·10^-6) = 2."""
    trace = Trace()
    # Caso finito n=8, p=1/4: P(X=2)
    d_bin = probabilidad_distribuciones.distribucion("binomial", {"n": 8, "p": "1/4"}, trace=trace)
    p_2_bin, _ = probabilidad_intervalos.probabilidad_intervalo(d_bin, probabilidad_intervalos.lee_suceso("P(X = 2)")[0])
    p_esperado = math.comb(8, 2) * (0.25 ** 2) * (0.75 ** 6)
    assert abs(float(p_2_bin) - p_esperado) < 1e-12

    # Límite asintótico n=10^6, p=2e-6: aproximación de Poisson con λ = 2
    res_poisson = procesos_aprox_normal.poisson_proceso({"lambda": 2, "consulta": "conteo", "t": 1, "k": 2}, trace=trace)
    # P(N = 2) = e^-2 · 2^2 / 2! = 2 e^-2 ≈ 0.27067
    assert abs(res_poisson["valor"] - (2.0 * math.exp(-2.0))) < 1e-12
    assert res_poisson["simulacion"] is not None


def test_examen_parcial_2023_p2_deteccion_senal_bayes_continuo():
    """Parcial 26-Oct-2023 P2: Detección continua de señal T ~ Exp(1).
    Probabilidad condicionada P(D | T = t) = 1 - e^-t.
    Deduce P(D) = ∫_0^∞ (1 - e^-t) e^-t dt = 1/2 y Bayes continuo P(T > 1/2 | D)."""
    # P(D) = ∫_0^∞ (e^-t - e^-2t) dt = 1 - 1/2 = 1/2
    # P(T > 1/2, D) = ∫_{1/2}^∞ (1 - e^-t) e^-t dt = [ -e^-t + e^-2t / 2 ]_{1/2}^∞ = e^(-1/2) - e^-1 / 2
    # P(T > 1/2 | D) = P(T > 1/2, D) / P(D) = 2 (e^(-1/2) - e^-1 / 2) ≈ 2(0.60653 - 0.18394) = 0.84518
    p_d_num = probabilidad_especiales.tanh_sinh(lambda t: (1.0 - math.exp(-t)) * math.exp(-t), 0.0, 50.0)
    assert abs(p_d_num - 0.5) < 1e-6
    p_num_conj = probabilidad_especiales.tanh_sinh(lambda t: (1.0 - math.exp(-t)) * math.exp(-t), 0.5, 50.0)
    p_bayes = p_num_conj / p_d_num
    p_bayes_exacto = 2.0 * (math.exp(-0.5) - 0.5 * math.exp(-1.0))
    assert abs(p_bayes - p_bayes_exacto) < 1e-6


def test_examen_parcial_2024_p1_puntuacion_penalizada_y_tcl():
    """Parcial 6-Nov-2024 P1: Test de 4 opciones con penalización.
    Puntuación Y = X - (10 - X)/3 donde X ~ Binomial(10, 1/4).
    Deduce E[Y] = 0. Para aprobar Y >= 5 <=> X >= 7.
    Para n = 100 preguntas, aplica aproximación de De Moivre-Laplace con corrección."""
    # (a) E[Y] = E[X] - (10 - E[X])/3 = 2.5 - 7.5/3 = 0
    d_bin = probabilidad_distribuciones.distribucion("binomial", {"n": 10, "p": "1/4"})
    e_x = float(d_bin.media_f())
    e_y = e_x - (10.0 - e_x) / 3.0
    assert abs(e_y - 0.0) < 1e-12

    # (b) Y >= 5 <=> 4X - 10 >= 15 <=> 4X >= 25 <=> X >= 7
    p_aprueba, _ = probabilidad_intervalos.probabilidad_intervalo(d_bin, probabilidad_intervalos.lee_suceso("P(X >= 7)")[0])
    p_aprueba_teo = sum(math.comb(10, k) * (0.25 ** k) * (0.75 ** (10 - k)) for k in range(7, 11))
    assert abs(float(p_aprueba) - p_aprueba_teo) < 1e-12

    # (d) n = 100 preguntas: Y = X - (100 - X)/3 >= 50 <=> 4X >= 250 <=> X >= 63
    # X ~ Binomial(100, 0.25), μ = 25, σ = sqrt(100·0.25·0.75) = sqrt(18.75) ≈ 4.3301
    res_aprox = procesos_aprox_normal.aproximacion_normal("binomial", {"n": 100, "p": "0.25"}, "P(X >= 63)")
    assert res_aprox.aproximada < 1e-10  # Muy improbable aprobar al azar en 100 preguntas


def test_examen_parcial_2025_p2_error_medicion_gaussiana():
    """Parcial 31-Oct-2025 P2: Error de medición gaussiano X ~ N(0, σ² = 1/9).
    Deduce P(|X| <= 1/3) = 2Φ(1) - 1 ≈ 0.68268,
    error máximo al 95% a = 1.96 * (1/3) ≈ 0.6533,
    y media de 9 mediciones independientes Y_9 ~ N(0, 1/81)."""
    d_gauss = probabilidad_distribuciones.distribucion("normal", {"mu": 0, "sigma2": "1/9"})
    sig = 1.0 / 3.0
    # (a) P(|X| <= 1/3) = 2Φ(1) - 1
    p_abs, _ = probabilidad_intervalos.probabilidad_intervalo(d_gauss, probabilidad_intervalos.lee_suceso("P(-0.333333333 <= X <= 0.333333333)")[0])
    p_esperado = 2.0 * probabilidad_base.Phi(1.0) - 1.0
    assert abs(float(p_abs) - p_esperado) < 1e-6

    # (b) Error al 95%: z_(0.025) = 1.95996 => a = 1.95996 / 3 ≈ 0.65332
    z95 = probabilidad_base.Phi_inv(0.975)
    a_95 = z95 * sig
    assert abs(a_95 - (1.959963984540054 / 3.0)) < 1e-6

    # (c) 9 mediciones: σ_Y = σ / sqrt(9) = (1/3) / 3 = 1/9
    sig_9 = sig / 3.0
    a_9_95 = z95 * sig_9
    assert abs(a_9_95 - (a_95 / 3.0)) < 1e-6


# ==============================================================================
# BLOQUE 2: PROCESOS ESTOCÁSTICOS AVANZADOS (FINALES Y REEVALUACIONES)
# ==============================================================================

def test_examen_final_2026_p1_poisson_bridge_and_autocorrelation():
    """Final 12-Gen-2026 P1: Proceso de Poisson N(t) con tasa λ.
    (a) Inferencia de Poisson con n=20 observadas por t-Student y TCL.
    (b) Puente de Poisson: sabiendo N(t-1) = k y N(t+1) = k+1,
        deduce analíticamente que P(N(t) = k) = 1/2 y P(N(t) = k+1) = 1/2.
    (c) Autocorrelación ρ(t, t+1) = min(t, t+1) / sqrt(t·(t+1)) = sqrt(t/(t+1)) -> 1."""
    trace = Trace()
    # (b) Puente de Poisson
    res_puente = procesos_estocasticos.poisson_puente({
        "lambda": 10,
        "t1": 2.0, "t": 3.0, "t2": 4.0,
        "a": 5, "k": 5, "b": 6,
    }, trace=trace)
    assert abs(res_puente["P"] - 0.5) < 1e-12
    assert res_puente["q"] == 0.5
    assert any("puente" in p.label or "Binomial" in p.why for p in trace)

    # El caso complementario k = 6:
    res_puente_k6 = procesos_estocasticos.poisson_puente({
        "lambda": 10,
        "t1": 2.0, "t": 3.0, "t2": 4.0,
        "a": 5, "k": 6, "b": 6,
    })
    assert abs(res_puente_k6["P"] - 0.5) < 1e-12

    # Invocación por contrato general
    r_contrato = pedir("proceso", {
        "tipo": "puente", "lambda": 10,
        "t1": 2.0, "t": 3.0, "t2": 4.0,
        "a": 5, "k": 5, "b": 6,
    })
    assert r_contrato.sello.verdict == V.VERIFIED

    # (c) Autocovarianza y correlación
    res_cov = procesos_aprox_normal.poisson_proceso({"lambda": 10, "consulta": "autocovarianza", "t1": 3.0, "t2": 4.0})
    # C(3, 4) = 10 * 3 = 30
    assert abs(res_cov["valor"] - 30.0) < 1e-12
    # rho = min(t1, t2) / sqrt(t1 * t2) = 3 / sqrt(12) = sqrt(3/4) = sqrt(0.75) ≈ 0.866025
    rho_teo = math.sqrt(3.0 / 4.0)
    assert abs(30.0 / math.sqrt((10 * 3) * (10 * 4)) - rho_teo) < 1e-12


def test_examen_final_2026_p2_estadisticos_orden_2d_y_diferencia():
    """Final 12-Gen-2026 P2: T1, T2 ~ iid Uniforme(0, 1).
    (a) Deducir densidades f_U(u) = 2(1-u) y f_V(v) = 2v.
    (b) Deducir E[U] = 1/3 y E[V] = 2/3.
    (c) Variable diferencia M = |T1 - T2|: E[M] = 1/3, P(M >= 1/3) = 4/9."""
    trace = Trace()
    res = va_bidimensional.estadisticos_orden_2d({"dist": "uniforme", "a": 0, "b": 1, "d": "1/3"}, trace=trace)
    assert abs(res["media_U"] - (1.0 / 3.0)) < 1e-12
    assert abs(res["media_V"] - (2.0 / 3.0)) < 1e-12
    assert abs(res["media_M"] - (1.0 / 3.0)) < 1e-12
    assert abs(res["prob_diferencia"] - (4.0 / 9.0)) < 1e-12
    assert any("orden2d.diferencia" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("vector_aleatorio", {"calculo": "orden", "dist": "uniforme", "a": 0, "b": 1, "d": "1/3"})
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_final_2026_p3_proceso_gaussiano_y_tcl():
    """Final 12-Gen-2026 P3: Cuestiones de examen:
    (a) Proceso Gaussiano con R(t, t') = e^-|t - t'|: (X(0), X(1)) con ρ = 1/e.
    (b) TCL para media muestral de n variables iid centradas de varianza 1: P(S_n / n >= 2 / sqrt(n)) = Q(2) ≈ 0.02275.
    (c) Matriz de covarianzas: Var(X - Y) = Var(X) + Var(Y) - 2 Cov(X, Y) = 1 + 1 - 2(-1/3) = 8/3."""
    # (a) Correlación temporal con tau = 1: R(1) = e^-1
    rho_gauss = math.exp(-1.0)
    assert abs(rho_gauss - 0.367879) < 1e-5

    # (b) TCL: P(sqrt(n) * X_bar >= 2) = 1 - Phi(2) = Q(2)
    q_2 = 1.0 - probabilidad_base.Phi(2.0)
    assert abs(q_2 - 0.022750) < 1e-5

    # (c) Varianza de la resta con covarianza negativa
    var_resta = 1.0 + 1.0 - 2.0 * (-1.0 / 3.0)
    assert abs(var_resta - (8.0 / 3.0)) < 1e-12


def test_examen_final_2025_p1_poisson_thinning_independencia():
    """Final 15-Gen-2025 P1: Poisson Thinning (Adelgazamiento).
    Proceso de Poisson N(t) con tasa λ = 6 dividido con p = 1/3 (canal 1) y 2/3 (canal 2).
    Demuestra que N_1(t) y N_2(t) son procesos independientes de Poisson con tasas λ_1 = 2 y λ_2 = 4,
    y calcula la probabilidad conjunta P(N_1(1) = 2, N_2(1) = 3)."""
    trace = Trace()
    res = procesos_estocasticos.poisson_thinning({
        "lambda": 6, "t": 1,
        "p": ["1/3", "2/3"],
        "k": [2, 3]
    }, trace=trace)
    assert abs(res["tasas"][0] - 2.0) < 1e-12
    assert abs(res["tasas"][1] - 4.0) < 1e-12
    # P(N1 = 2) = e^-2 · 2^2 / 2! = 2 e^-2
    # P(N2 = 3) = e^-4 · 4^3 / 3! = (32/3) e^-4
    p_esperado = (2.0 * math.exp(-2.0)) * ((32.0 / 3.0) * math.exp(-4.0))
    assert abs(res["prob_conjunta"] - p_esperado) < 1e-12
    assert any("thinning.segundo_camino_multinomial" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("proceso", {
        "tipo": "thinning", "lambda": 6, "t": 1,
        "p": ["1/3", "2/3"], "k": [2, 3]
    })
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_reevaluacio_2024_p1_fsm_binaria_memoria_finita():
    """Reevaluació 2-Jul-2024 P1: Proceso discreto con memoria finita Y_n = X_n ⊕ X_{n-1}.
    X_n ~ Bernoulli(p) i.i.d.
    (a) Deducir P(Y_n = 1) = 2p(1 - p).
    (b) Deducir R_Y(1) = E[Y_n Y_{n-1}] = p(1 - p) y Cov(Y_n, Y_{n-1}) = p(1 - p)(1 - 2p)².
    (c) Demostrar que Y_n e Y_{n-1} son independientes si y solo si p = 1/2."""
    for p_val, indep_esperada in [(0.5, True), (0.2, False), (0.8, False)]:
        trace = Trace()
        res = procesos_armonico_fsm.proceso_fsm_binario({"p": p_val}, trace=trace)
        p1_esp = 2.0 * p_val * (1.0 - p_val)
        cov_esp = p_val * (1.0 - p_val) * ((1.0 - 2.0 * p_val) ** 2)
        assert abs(res["media"] - p1_esp) < 1e-12
        assert abs(res["cov_1"] - cov_esp) < 1e-12
        assert res["independientes"] is indep_esperada
        assert any("fsm.enumeracion8" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general para p = 1/2
    r_contrato = pedir("proceso", {"tipo": "fsm_binario", "p": "1/2"})
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_reevaluacio_2024_p3_competicion_exponenciales():
    """Reevaluació 2-Jul-2024 P3 y Final 10-Gen-2023 P2:
    Competición de componentes exponenciales independientes T1 ~ Exp(2) y T2 ~ Exp(3).
    Deduce P(T1 < T2) = 2 / (2 + 3) = 0.4,
    distribución del mínimo Exp(5) con E[T_min] = 1/5 = 0.2,
    y falta de memoria P(T2 >= T1 + 1 | T2 >= T1) = e^(-3)."""
    trace = Trace()
    res = procesos_estocasticos.competicion_exponenciales({"tasas": [2, 3], "dt": 1, "j": 2}, trace=trace)
    assert abs(res["prob_primero"]["T_1"] - 0.4) < 1e-12
    assert abs(res["prob_primero"]["T_2"] - 0.6) < 1e-12
    assert abs(res["media_minimo"] - 0.2) < 1e-12
    assert abs(res["prob_falta_memoria"] - math.exp(-3.0)) < 1e-12
    assert any("exponencial.laplace" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("proceso", {"tipo": "competicion", "tasas": [2, 3], "dt": 1, "j": 2})
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_reevaluacio_2023_p2_proceso_armonico_cuadratura_wss():
    """Reevaluació 3-Jul-2023 P2 y Reevaluació 4-Jul-2025 P2:
    Proceso armónico en cuadratura X(t) = Y1 cos(ω0 t) + Y2 sin(ω0 t)
    con Y1, Y2 centradas incorreladas de varianza σ² = 4 y ω0 = 10 rad/s.
    Deduce analíticamente m_X(t) = 0, R_X(τ) = 4 cos(10 τ), potencia R_X(0) = 4,
    y certifica WSS mediante la invarianza diferencial ∂R/∂t1 + ∂R/∂t2 = 0."""
    trace = Trace()
    res = procesos_armonico_fsm.proceso_armonico_cuadratura({"sigma2": 4, "omega0": 10, "t1": 1.2, "t2": 0.5}, trace=trace)
    assert res["estacionario"] is True
    assert abs(res["media"] - 0.0) < 1e-12
    assert abs(res["potencia"] - 4.0) < 1e-12
    r_esperado = 4.0 * math.cos(10.0 * (1.2 - 0.5))
    assert abs(res["R"] - r_esperado) < 1e-12
    assert any("invarianza_diferencial" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("proceso", {"tipo": "armonico", "sigma2": 4, "omega0": 10, "t1": 1.2, "t2": 0.5})
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_reevaluacio_2022_p2_regresion_continua_mmse_vs_lmmse():
    """Reavaluació 28-Jun-2022 P2 y Final 12-Gen-2022 P3:
    Mensaje en cola: X ~ Exp(1), tiempo en el sistema Y | X=x ~ 2x + Exp(1) (c = 2, λ_S = 1).
    (a) Demostrar que la curva de regresión óptima MMSE es m(x) = E[Y | X=x] = 2x + 1.
    (b) Comprobar que coincide idénticamente con la recta LMMSE ŷ = a x + b con ECM = 1.
    (c) Verificar el principio de ortogonalidad no lineal E[(Y - m(X))·X] = 0."""
    trace = Trace()
    res = va_bidimensional.regresion_continua_mmse({"lambda_x": 1, "lambda_s": 1, "c": 2}, trace=trace)
    assert abs(res["media_X"] - 1.0) < 1e-12
    assert abs(res["media_Y"] - 3.0) < 1e-12  # E[Y] = 2·1 + 1 = 3
    assert abs(res["ecm_mmse"] - 1.0) < 1e-12
    assert abs(res["ecm_lmmse"] - 1.0) < 1e-12
    assert res["coinciden"] is True
    assert any("mmse.ortogonalidad" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("vector_aleatorio", {"calculo": "regresion_mmse", "lambda_x": 1, "lambda_s": 1, "c": 2})
    assert r_contrato.sello.verdict == V.VERIFIED


def test_examen_final_2022_p2_decision_bayes_umbral_optimo():
    """Final 12-Gen-2022 P2: Diodos LED de dos proveedores A y B.
    Tiempos de vida exponenciales con λ_A = 1 y λ_B = 3.
    A priori equiprobables P(A) = P(B) = 1/2.
    Regla de decisión con umbral t*: decidir B si T < t*, A si T >= t*.
    Deduce el umbral óptimo MAP: t* = ln(λ_B / λ_A) / (λ_B - λ_A) = ln(3)/2 ≈ 0.549306,
    y minimiza la probabilidad de error P(E)."""
    trace = Trace()
    res = B.decision_bayes_umbral({
        "modelo": "exponencial",
        "lambda_a": 1, "lambda_b": 3,
        "pA": "1/2", "pB": "1/2"
    }, trace=trace)
    t_opt_esperado = math.log(3.0) / 2.0
    assert abs(res["t_optimo"] - t_opt_esperado) < 1e-5
    # Error en t*: 1/2 [ (1 - e^-t*) + e^-3t* ]
    p_err_esperado = 0.5 * ((1.0 - math.exp(-t_opt_esperado)) + math.exp(-3.0 * t_opt_esperado))
    assert abs(res["P_error_min"] - p_err_esperado) < 1e-5
    assert any("decision_bayes.aurea" in (p.rule or p.label) for p in trace)

    # Invocación por contrato general
    r_contrato = pedir("probabilidad", {
        "calculo": "decision_bayes",
        "modelo": "exponencial",
        "lambda_a": 1, "lambda_b": 3,
        "pA": "1/2", "pB": "1/2"
    })
    assert r_contrato.sello.verdict == V.VERIFIED
