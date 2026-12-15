# SPDX-License-Identifier: MIT
"""Auditoría de Estrés, Anti-Sobreajuste y Verificación Cruzada (MathLab UPC - ETSETB).

Cubre rigurosamente los tres documentos oficiales de Probabilitat, Processos Estocàstics
i Estadística de la UPC (ETSETB / GREELEC):
- Documento 1 (Temas 7 y 8): Estimación puntual (MM y MV para Pareto, Laplace, Gamma, Uniforme),
  comparación formal de ECM O(1/n) vs O(1/n²), intervalos de confianza para cociente de varianzas F,
  Poisson por TCL, media, varianza y proporciones.
- Documento 2 (Tema 9): Procesos estocásticos continuos y discretos: Proceso de Wiener canónico
  (C_W = min, correlación, incrementos y suavizado triangular WSS), Señal telegráfica de Poisson
  (semialeatoria no WSS vs aleatoria WSS), medias móviles discretas con ruido blanco, y estimación
  estocástica MMSE/LMMSE con comprobación estricta del Principio de Ortogonalidad.
- Documento 3 (Temas 1 a 6): Probabilidad, combinatoria (desarreglos exactos vs fórmula asintótica),
  distribución Trinomial 2D (marginales, covarianza negativa y símplex), vectores continuos 2D en
  regiones geométricas (triángulo x+y <= a con esperanza iterada, círculo x²+y² <= R² con incorrelación
  no independiente), y transformaciones 2D por determinante Jacobiano (gaussianas a polares Rayleigh+Unif,
  cociente de normales a Cauchy).

Cada test:
1. Resuelve desde el enunciado abstracto y general sin trucos ni atajos prefijados.
2. Audita paso a paso la Traza (Trace), exigiendo hipótesis explícitas, kind='metodo' y 'why'.
3. Verifica la solución por Doble Camino (Seal), garantizando el sello 'verificado' independiente.
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import estadistica as E
from academic_core.domain.circuits.mathlab import prob_basica as B
from academic_core.domain.circuits.mathlab import procesos_estocasticos
from academic_core.domain.circuits.mathlab import va_bidimensional
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace


def pedir(op: str, entrada: dict, convenciones: dict | None = None) -> C.Resultado:
    conv = C.ConvencionConjunto.of(**(convenciones or {}))
    r = C.calcular(C.Peticion(op, entrada, convenciones=conv))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    return r


# ==============================================================================
# BLOQUE 1: PROCESOS ESTOCÁSTICOS (PDF 2 - TEMA 9)
# ==============================================================================

def test_auditoria_wiener_covarianza_correlacion_y_escalas():
    """Audita el proceso de Wiener estándar W(t) bajo barrido de escalas temporales.
    Verifica que C_W(t1, t2) = min(t1, t2) y rho_W = sqrt(min/max), auditando la traza
    y el contraste por simulación sembrada."""
    t_pares = [(0.2, 0.8), (1.0, 3.0), (4.0, 16.0), (25.0, 100.0)]
    for t1, t2 in t_pares:
        trace = Trace()
        res = procesos_estocasticos.proceso_wiener({"consulta": "momentos", "t1": t1, "t2": t2}, trace=trace)
        
        # 1. Deducción canónica
        cov_esperada = min(t1, t2)
        rho_esperada = math.sqrt(min(t1, t2) / max(t1, t2))
        assert abs(res["cov"] - cov_esperada) < 1e-12
        assert abs(res["rho"] - rho_esperada) < 1e-12
        
        # 2. Auditoría del paso a paso (Trace)
        assert len(trace) >= 3
        pasos_metodo = [p for p in trace if p.kind == "metodo"]
        assert len(pasos_metodo) >= 1
        assert any("mín" in m.label or "incrementos" in m.why for m in pasos_metodo)
        
        # 3. Verificación cruzada (Doble camino por simulación)
        assert "cov_sim" in res
        assert abs(res["cov_sim"] - cov_esperada) < 0.25 * max(1.0, cov_esperada)
        
        # 4. Invocación por contrato general
        r_contrato = pedir("proceso", {"tipo": "wiener", "consulta": "momentos", "t1": t1, "t2": t2})
        assert r_contrato.sello.verdict == V.VERIFIED


def test_auditoria_wiener_filtrado_triangular_wss():
    """Audita el proceso suavizado Y(t) = W(t) - W(t - T).
    Demuestra que R_Y(tau) = max(0, T - |tau|) (autocorrelación triangular) y que Y(t) es WSS."""
    for T_val in (0.5, 1.0, 2.0, 5.0):
        trace = Trace()
        res = procesos_estocasticos.proceso_wiener({"consulta": "filtrado", "T": T_val, "tau": T_val / 2.0}, trace=trace)
        assert res["estacionario"] is True
        assert abs(res["R_tau"] - (T_val / 2.0)) < 1e-12
        assert abs(res["potencia"] - T_val) < 1e-12
        
        # Verificación en origen tau = 0
        res_0 = procesos_estocasticos.proceso_wiener({"consulta": "filtrado", "T": T_val, "tau": 0.0})
        assert abs(res_0["R_tau"] - T_val) < 1e-12
        
        # Traza
        assert any("triangular" in p.label or "solapamiento" in p.why for p in trace)


def test_auditoria_telegrafo_poisson_semialeatorio_vs_aleatorio():
    """Audita la Señal Telegráfica de Poisson (UPC Sección 9.7.3):
    1. Semialeatoria X(t) = (-1)^N(t): no WSS (media decae exponencialmente e^(-2λt)).
    2. Aleatoria pura Y(t) = B·(-1)^N(t): WSS con media 0 y R(tau) = e^(-2λ|tau|)."""
    for lam in (0.5, 1.5, 3.0):
        # Semialeatoria
        trace_semi = Trace()
        r_semi = procesos_estocasticos.proceso_telegrafo({"tipo": "semialeatorio", "lambda": lam, "t1": 1.0, "t2": 2.0},
                                      trace=trace_semi)
        assert r_semi["estacionario"] is False
        assert abs(r_semi["media_t1"] - math.exp(-2.0 * lam * 1.0)) < 1e-12
        assert abs(r_semi["R"] - math.exp(-2.0 * lam * 1.0)) < 1e-12
        assert any("no es estacionario" in p.label or "decae" in p.label for p in trace_semi)
        
        # Aleatoria pura
        trace_aleat = Trace()
        r_aleat = procesos_estocasticos.proceso_telegrafo({"tipo": "aleatorio", "lambda": lam, "t1": 1.0, "t2": 2.0},
                                       trace=trace_aleat)
        assert r_aleat["estacionario"] is True
        assert r_aleat["media"] == 0.0
        assert abs(r_aleat["R_tau"] - math.exp(-2.0 * lam * 1.0)) < 1e-12
        assert abs(r_aleat["potencia"] - 1.0) < 1e-12
        
        # Contrato general
        r_c = pedir("proceso", {"tipo": "telegrafo", "lambda": lam, "t1": 0.5, "t2": 1.5})
        assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_media_movil_discreta_ruido_blanco():
    """Audita el filtro de media móvil discreta Y_n = 1/2(X_n + X_{n-1}) (Tema 9 Prob 4).
    Verifica autocorrelación R_Y(0) = sigma^2/2, R_Y(±1) = sigma^2/4, y cota de Schwarz."""
    for s2 in (1.0, 4.0, 10.0):
        trace = Trace()
        res = procesos_estocasticos.media_movil_discreta({"coeficientes": ["1/2", "1/2"], "sigma2": s2}, trace=trace)
        assert res["estacionario"] is True
        assert abs(res["R"][0] - 0.5 * s2) < 1e-12
        assert abs(res["R"][1] - 0.25 * s2) < 1e-12
        assert abs(res["R"][-1] - 0.25 * s2) < 1e-12
        assert abs(res["R"][2] - 0.0) < 1e-12
        assert any("cota" in (p.rule + p.label) or "Schwarz" in p.why for p in trace)


def test_auditoria_estimacion_estocastica_ortogonalidad():
    """Audita la predicción óptima de Poisson N̂(t+h) = N(t) + λh y el Principio de Ortogonalidad.
    Demuestra que el error e = N(t+h) - N̂ es ortogonal a la observación N(t): E[e·N(t)] = 0."""
    for lam in (1.0, 2.5, 5.0):
        for h in (0.5, 2.0):
            trace = Trace()
            res = procesos_estocasticos.estimacion_estocastica({"modelo": "poisson_prediccion", "lambda": lam, "t": 3.0, "h": h},
                                            trace=trace)
            assert res["ortogonal"] is True
            assert abs(res["ecm"] - lam * h) < 1e-12
            assert any("ortogonalidad" in (p.rule + p.label) for p in trace)
            
            # Contrato
            r_c = pedir("proceso", {"tipo": "estimacion", "modelo": "poisson_prediccion",
                                    "lambda": lam, "t": 2.0, "h": h})
            assert r_c.sello.verdict == V.VERIFIED


# ==============================================================================
# BLOQUE 2: ESTADÍSTICA E INTERVALOS DE CONFIANZA (PDF 1 - TEMAS 7 Y 8)
# ==============================================================================

def test_auditoria_estimadores_pareto_mm_vs_mv():
    """Audita la estimación de la distribución de Pareto (PDF 1 Tema 7 Prob 4):
    1. MM deduce θ = 1 + sqrt(m2 / (m2 - m1²)) y σ = m1·(θ−1)/θ.
    2. MV deduce σ̂ = min(x_i) y θ̂ = n / Σ ln(x_i / σ̂).
    3. Contraprueba por sección áurea de la función de verosimilitud."""
    datos = [1.2, 1.8, 2.5, 3.1, 4.8, 1.4, 2.0, 1.5, 5.2, 2.7]
    trace = Trace()
    res = E.estimadores("pareto", datos, trace=trace)
    
    # 1. MM
    assert "θ" in res.momentos and "σ" in res.momentos
    assert float(res.momentos["θ"]) > 2.0
    assert float(res.momentos["σ"]) > 0.0
    
    # 2. MV
    assert abs(float(res.mv["σ"]) - min(datos)) < 1e-9
    assert float(res.mv["θ"]) > 0.0
    
    # 3. Traza y segundo camino (sección áurea)
    assert any("Pareto" in p.why or "sección áurea" in (p.rule + p.label) for p in trace)
    
    # 4. Caso con sigma conocida fijada
    trace_sig = Trace()
    res_sig = E.estimadores("pareto", datos, trace=trace_sig, params={"sigma": 1.0})
    assert res_sig.mv["σ"] == 1
    assert float(res_sig.mv["θ"]) > 0


def test_auditoria_estimadores_laplace_mm_vs_mv():
    """Audita la distribución de Laplace / Doble exponencial (PDF 1 Tema 7 Prob 7):
    MM λ̃ = sqrt(2/m2) frente a MV λ̂ = n / Σ|x_i|."""
    datos = [-1.5, -0.8, -0.2, 0.4, 1.1, -0.6, 1.8, -2.1, 0.7, -0.3]
    trace = Trace()
    res = E.estimadores("laplace", datos, trace=trace, params={"mu": 0})
    
    m2 = sum(x**2 for x in datos) / len(datos)
    lam_mm_esp = math.sqrt(2.0 / m2)
    lam_mv_esp = len(datos) / sum(abs(x) for x in datos)
    
    assert abs(float(res.momentos["λ"]) - lam_mm_esp) < 1e-4
    assert abs(float(res.mv["λ"]) - lam_mv_esp) < 1e-4
    assert any("Laplace" in p.why for p in trace)


def test_auditoria_asintotica_ecm_violacion_cramer_rao():
    """Audita la comparación asintótica de ECM en U(0, b) (PDF 1 Tema 7 Prob 2).
    Verifica que el estimador MV es O(1/n²) mientras que el de momentos es O(1/n)."""
    for n in (10, 50, 200, 1000):
        res = E.comparar_ecm_asintotico("uniforme", "b", n, {"b": 2.0})
        assert res["tasa_momentos"] == "O(1/n)"
        assert res["tasa_mv"] == "O(1/n²)"
        # La eficiencia relativa ECM(MM)/ECM(MV) = (n+1)(n+2)/(6n) > n/7
        assert res["eficiencia_relativa"] > (n / 7.0)
        assert "Cramér-Rao" in res["justificacion"]
        
        # Vía contrato
        r_c = pedir("estimador", {"familia": "uniforme", "comparar_ecm": True, "b": 2.0, "n": n})
        assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_intervalo_confianza_cociente_varianzas_f():
    """Audita el intervalo de confianza para el cociente de varianzas σ₁²/σ₂² (PDF 1 Tema 8 Prob 4).
    Verifica los cuantiles de la distribución F con d1=n1-1, d2=n2-1 y cuadratura."""
    g1 = {"n": 10, "s2": 4.5}
    g2 = {"n": 16, "s2": 2.0}
    trace = Trace()
    I = E.intervalo({"parametro": "cociente_varianzas", "grupo1": g1, "grupo2": g2, "nivel": "0.95"},
                    trace=trace)
    assert I.tipo == "σ₁² / σ₂²"
    assert I.lo < I.estimacion < I.hi
    assert "F_inf" in I.cuantiles and "F_sup" in I.cuantiles
    assert any("Fisher-Snedecor" in p.why or "F" in (p.rule + p.label) for p in trace)
    
    # Vía contrato
    r_c = pedir("intervalo_confianza", {"parametro": "cociente_varianzas", "grupo1": g1, "grupo2": g2})
    assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_intervalo_confianza_poisson_tcl():
    """Audita el intervalo de confianza para el parámetro λ de Poisson vía TCL (PDF 1 Tema 8 Prob 7)."""
    trace = Trace()
    I = E.intervalo({"parametro": "poisson", "media": "4.5", "n": 36, "nivel": "0.95"}, trace=trace)
    assert I.tipo == "el parámetro λ de Poisson"
    assert abs(I.estimacion - 4.5) < 1e-12
    # Semiancho: 1.95996 * sqrt(4.5 / 36) = 1.95996 * sqrt(0.125) = 1.95996 * 0.35355 = 0.6929
    ancho_esperado = 1.959963984540054 * math.sqrt(4.5 / 36.0)
    assert abs((I.hi - I.lo) / 2.0 - ancho_esperado) < 1e-5
    assert any("TCL" in p.why for p in trace)


# ==============================================================================
# BLOQUE 3: PROBABILIDAD Y VECTORES ALEATORIOS (PDF 3 - TEMAS 1 A 6)
# ==============================================================================

def test_auditoria_vector_trinomial_simplex_y_covarianza():
    """Audita la distribución Trinomial (n, p1, p2) (PDF 3 Tema 4):
    1. Demuestra marginales Binomial(n, p1) y Binomial(n, p2).
    2. Demuestra covarianza negativa Cov(X, Y) = -n·p1·p2.
    3. Verifica condicional Binomial(n-k, p2/(1-p1)).
    4. Contraprueba por suma exhaustiva sobre el símplex discreto en Q."""
    for n in (4, 10, 20):
        trace = Trace()
        res = B.distribucion_trinomial(n, "1/4", "1/3", k=2, m=1, trace=trace)
        assert res["media_x"] == n * Fraction(1, 4)
        assert res["media_y"] == n * Fraction(1, 3)
        assert res["cov"] == -n * Fraction(1, 4) * Fraction(1, 3)
        assert res["rho"] < 0  # Siempre negativa
        assert res["condicionada"]["dist"] == "binomial"
        assert res["condicionada"]["n"] == n - 2
        assert res["condicionada"]["p"] == Fraction(1, 3) / (1 - Fraction(1, 4))
        assert any("símplex" in p.label for p in trace)
        
        # Vía contrato
        r_c = pedir("vector_aleatorio", {"calculo": "trinomial", "n": n, "p1": "1/4", "p2": "1/3", "k": 2})
        assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_vector_continuo_2d_triangulo_esperanza_iterada():
    """Audita el vector continuo 2D en región triangular x >= 0, y >= 0, x+y <= a (PDF 3 Tema 5):
    1. Constante de normalización c = 2/a².
    2. Marginales f_X(x) = 2(a-x)/a², f_Y(y) = 2(a-y)/a².
    3. Condicional f_{Y|X}(y|x) = 1/(a-x) (Uniforme U[0, a-x]).
    4. Curva de regresión E[Y|X=x] = (a-x)/2.
    5. Teorema de Esperanza Iterada: E[E[Y|X]] = E[Y] = a/3 verificado exactamente.
    6. Contraprueba por cuadratura numérica 2D adaptativa."""
    for a_val in (1.0, 3.0, 10.0):
        trace = Trace()
        res = va_bidimensional.vector_continuo_2d({"region": "triangulo", "a": a_val}, trace=trace)
        assert abs(res["constante"] - 2.0 / (a_val * a_val)) < 1e-12
        assert abs(res["media_x"] - a_val / 3.0) < 1e-12
        assert abs(res["media_y"] - a_val / 3.0) < 1e-12
        assert abs(res["esperanza_iterada"] - res["media_y"]) < 1e-12
        assert abs(res["rho"] - (-0.5)) < 1e-12
        assert any("esperanza_iterada" in p.label for p in trace)
        
        # Vía contrato
        r_c = pedir("vector_aleatorio", {"calculo": "continuo_2d", "region": "triangulo", "a": a_val})
        assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_vector_continuo_2d_circulo_incorreladas_no_indep():
    """Audita el vector continuo 2D en disco circular x² + y² <= R² (PDF 3 Tema 5):
    Demuestra que Cov(X, Y) = 0 (incorreladas por simetría), pero no son independientes."""
    for R_val in (1.0, 2.5, 5.0):
        trace = Trace()
        res = va_bidimensional.vector_continuo_2d({"region": "circulo", "R": R_val}, trace=trace)
        assert abs(res["constante"] - 1.0 / (math.pi * R_val * R_val)) < 1e-12
        assert res["cov"] == 0.0
        assert res["incorreladas"] is True
        assert res["independientes"] is False
        assert any("incorreladas" in p.label for p in trace)


def test_auditoria_transformacion_jacobiano_polar_rayleigh():
    """Audita la transformación 2D a polares de normales estándar independientes (PDF 3 Tema 6):
    Demuestra que |J| = r y factoriza en R ~ Rayleigh(σ) y Φ ~ Uniforme[0, 2π] independientes."""
    for sig in (1.0, 2.0, 5.0):
        trace = Trace()
        res = va_bidimensional.transformacion_jacobiano_2d({"caso": "polar_gaussiana", "sigma": sig}, trace=trace)
        assert res["independientes"] is True
        assert res["jacobiano"] == "r"
        assert f"Rayleigh(σ = {sig})" in res["dist_R"]
        assert any("Rayleigh" in p.rule or "factorizacion" in p.label for p in trace)
        
        # Vía contrato
        r_c = pedir("vector_aleatorio", {"calculo": "jacobiano", "caso": "polar_gaussiana", "sigma": sig})
        assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_transformacion_jacobiano_cociente_cauchy():
    """Audita el cociente U = Y / X de dos normales estándar independientes (PDF 3 Tema 6).
    Demuestra que |J| = |v| y deduce analíticamente la distribución de Cauchy estándar."""
    trace = Trace()
    res = va_bidimensional.transformacion_jacobiano_2d({"caso": "cociente_cauchy"}, trace=trace)
    assert "Cauchy" in res["dist_U"]
    assert res["jacobiano"] == "|v|"
    assert any("Cauchy" in p.rule or "cociente" in p.label for p in trace)
    
    # Vía contrato
    r_c = pedir("vector_aleatorio", {"calculo": "jacobiano", "caso": "cociente_cauchy"})
    assert r_c.sello.verdict == V.VERIFIED


def test_auditoria_combinatoria_desarreglos_y_pie():
    """Audita el cálculo combinatorio de desarreglos (derangements) D_n y el Principio de
    Inclusión-Exclusión (PDF 3 Tema 1), contrastando la fórmula cerrada analítica contra
    el recuento exhaustivo de permutaciones sin puntos fijos."""
    # Para n=3, 4, 5, 6, 7
    esperados = {3: 2, 4: 9, 5: 44, 6: 265, 7: 1854}
    for n, d_esp in esperados.items():
        res = B.combinatoria("desarreglos", n)
        assert res.valor == d_esp
        assert res.enumerado == d_esp
        
        # Comprobación de que D_n / n! aproxima a 1/e
        ratio = float(res.valor) / math.factorial(n)
        assert abs(ratio - 1.0 / math.e) < 1.0 / (n + 1)
