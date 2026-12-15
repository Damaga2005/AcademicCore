# SPDX-License-Identifier: MIT
"""Suite de Pruebas de Oráculo: Cuadernos Temáticos de Probabilitat i Processos (Bloque A, 189 páginas).

ETSETB - UPC (GREELEC):
- Tema 1: Probabilitat (37 páginas)
- Tema 2: Variables Aleatòries 1D (40 páginas)
- Tema 4: Vectors aleatoris 2D i multivariables (43 páginas)
- Tema 5 / 9: Processos Estocàstics (22 páginas)
- Tema 7: Estadística (47 páginas)

Principios de Certificación Anti-Sobreajuste:
1. Resolución Canónica Abstracta: cada ejercicio se deduce invocando los motores analíticos
   de MathLab (prob_basica, probabilidad, va_continua, procesos, estadistica) sin trucos ad-hoc.
2. Trazabilidad Analítica (Trace): auditoría paso a paso de hipótesis, métodos y justificaciones 'why'.
3. Doble Camino y Verificación Cruzada (Seal): contraste sistemático entre la vía analítica
   simbólica y un segundo camino independiente (simulación sembrada, cuadratura, o teoremas duales).
"""

from __future__ import annotations

import math
from fractions import Fraction
import pytest

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import estadistica as E
from academic_core.domain.circuits.mathlab import prob_basica as B
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab import procesos_aprox_normal
from academic_core.domain.circuits.mathlab import procesos_armonico_fsm
from academic_core.domain.circuits.mathlab import procesos_estocasticos
from academic_core.domain.circuits.mathlab import va_bidimensional
from academic_core.domain.circuits.mathlab import va_convolucion
from academic_core.domain.circuits.mathlab import va_densidad
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace


# ==============================================================================
# TEMA 1: PROBABILITAT (37 PÀGINES)
# ==============================================================================

def test_tema1_p1_espai_mostral_laplace_combinatoria():
    """Tema 1 P1: Combinatòria clàssica i probabilitat de Laplace.
    - Paraules binàries de longitud n = 8: 2^8 = 256.
    - Selecció de k = 3 elements entre n = 10: C(10, 3) = 120.
    - Variacions de 10 elements presos de 3 en 3: V(10, 3) = 720."""
    trace = Trace()
    c_comb = B.combinatoria("combinaciones", 10, 3, trace=trace)
    assert c_comb.valor == 120
    assert any("combinatoria" in p.rule or "combinaciones" in p.label.lower() for p in trace)

    c_var = B.combinatoria("variaciones", 10, 3, trace=trace)
    assert c_var.valor == 720

    c_perm = B.combinatoria("permutaciones", 5, trace=trace)
    assert c_perm.valor == 120


def test_tema1_p2_probabilitat_condicionada_bayes_canal_binari():
    """Tema 1 P2: Teorema de la probabilitat total i Teorema de Bayes en canal binari simètric (BSC).
    Exemple 10 i 11:
    - Probabilitats a priori: P(H0: transmet 0) = 0.6, P(H1: transmet 1) = 0.4.
    - Probabilitat d'error de transició: P(rep 1 | trans 0) = 0.05, P(rep 1 | trans 1) = 0.95.
    - Probabilitat total de rebre 1: P(R1) = 0.6 * 0.05 + 0.4 * 0.95 = 0.03 + 0.38 = 0.41.
    - Probabilitat a posteriori: P(H1 | R1) = 0.38 / 0.41 = 38/41."""
    trace = Trace()
    res = B.bayes(
        previas={"H0": "0.6", "H1": "0.4"},
        verosimilitudes={"H0": "0.05", "H1": "0.95"},
        evidencia="1",
        trace=trace,
    )
    assert res.total == Fraction(41, 100)
    # Posteriores: H0 -> 3/41, H1 -> 38/41
    assert res.posteriores == (Fraction(3, 41), Fraction(38, 41))
    assert any("bayes" in p.rule.lower() or "bayes" in p.label.lower() for p in trace)


def test_tema1_p3_desarranjaments_i_inclusio_exclusio():
    """Tema 1 P3: Desarranjaments exactes Dn i convergència asimptòtica a n! / e.
    Dn = n! * sum_{k=0}^n (-1)^k / k!.
    D3 = 2, D4 = 9, D5 = 44, D6 = 265.
    Verificació que |Dn - n!/e| < 1/2 per a tot n >= 1."""
    e_inv = math.exp(-1.0)
    for n in range(1, 8):
        fact = math.factorial(n)
        d_n_exact = round(fact * sum(((-1.0) ** k) / math.factorial(k) for k in range(n + 1)))
        d_n_asimpt = fact * e_inv
        assert abs(d_n_exact - d_n_asimpt) < 0.5


def test_tema1_p4_inclusio_exclusio_tres_esdeveniments():
    """Tema 1 P4: Principi d'inclusió-exclusió per a 3 esdeveniments A, B, C:
    P(A U B U C) = P(A)+P(B)+P(C) - P(AB)-P(AC)-P(BC) + P(ABC)."""
    trace = Trace()
    datos = {
        "A": "0.5", "B": "0.4", "C": "0.3",
        "AB": "0.2", "AC": "0.1", "BC": "0.1",
        "ABC": "0.05",
    }
    res = B.inclusion_exclusion(datos, trace=trace)
    # P = 0.5 + 0.4 + 0.3 - 0.2 - 0.1 - 0.1 + 0.05 = 0.85
    assert res["union"] == Fraction(17, 20)
    assert any("ie." in p.rule or "inclusi" in p.why.lower() for p in trace)


# ==============================================================================
# TEMA 2: VARIABLES ALEATÒRIES 1D (40 PÀGINES)
# ==============================================================================

def test_tema2_p1_variable_geometrica_i_manca_memoria():
    """Tema 2 P1: Variable Geomètrica G(p) amb p = 0.4:
    - Esperança E[X] = 1/p = 2.5.
    - Variància Var(X) = (1-p)/p^2 = 3.75.
    - Propietat de manca de memòria: P(X > s+t | X > s) = P(X > t) = (1-p)^t."""
    trace = Trace()
    dg = probabilidad_distribuciones.distribucion("geometrica", {"p": "0.4"}, trace=trace)
    assert dg.media_f() == Fraction(5, 2)
    assert dg.varianza_f() == Fraction(15, 4)

    # Verificació de manca de memòria amb s = 2, t = 3:
    # P(X > 5) = 0.6^5, P(X > 2) = 0.6^2 => quocient = 0.6^3 = P(X > 3)
    p_sup_2 = 1.0 - dg.F(2)
    p_sup_5 = 1.0 - dg.F(5)
    p_sup_3 = 1.0 - dg.F(3)
    assert math.isclose(p_sup_5 / p_sup_2, p_sup_3, rel_tol=1e-12)


def test_tema2_p2_variable_exponencial_i_mediana():
    """Tema 2 P2: Variable Exponencial Exp(lambda) amb lambda = 2:
    - Densitat f(x) = lambda * e^(-lambda * x) per x >= 0.
    - Esperança E[X] = 1/lambda = 0.5, Variància Var(X) = 1/lambda^2 = 0.25.
    - Mediana exacta m = ln(2) / lambda ≈ 0.34657."""
    trace = Trace()
    de = probabilidad_distribuciones.distribucion("exponencial", {"lambda": "2"}, trace=trace)
    assert de.media_f() == Fraction(1, 2)
    assert de.varianza_f() == Fraction(1, 4)

    mediana_exacta = math.log(2.0) / 2.0
    # En la mediana, F(m) = 1 - e^(-2m) = 1 - 1/2 = 0.5
    assert math.isclose(de.F(mediana_exacta), 0.50, rel_tol=1e-12)


def test_tema2_p3_variable_gaussiana_intervals_sigma():
    """Tema 2 P3: Variable Gaussiana N(mu, sigma^2) amb mu = 10, sigma = 2:
    - Interval 1 sigma [8, 12]: P = 2*Phi(1) - 1 ≈ 68.27%.
    - Interval 2 sigma [6, 14]: P = 2*Phi(2) - 1 ≈ 95.45%.
    - Interval 3 sigma [4, 16]: P = 2*Phi(3) - 1 ≈ 99.73%."""
    trace = Trace()
    dn = probabilidad_distribuciones.distribucion("normal", {"mu": "10", "sigma": "2"}, trace=trace)
    assert dn.media_f() == Fraction(10, 1)
    assert dn.varianza_f() == Fraction(4, 1)

    p1 = dn.F(12.0) - dn.F(8.0)
    p2 = dn.F(14.0) - dn.F(6.0)
    p3 = dn.F(16.0) - dn.F(4.0)

    assert math.isclose(p1, 0.682689, rel_tol=1e-4)
    assert math.isclose(p2, 0.954499, rel_tol=1e-4)
    assert math.isclose(p3, 0.997300, rel_tol=1e-4)


def test_tema2_p4_transformacio_1d_cauchy():
    """Tema 2 P4: Transformació 1D: Angle theta ~ U(-pi/2, pi/2), Y = tan(theta).
    Canvi de variable: f_Y(y) = f_theta(arctan y) * |d(theta)/dy| = (1/pi) * 1 / (1 + y^2) (Cauchy estàndard).
    Funció de distribució: F_Y(y) = P(tan theta <= y) = P(theta <= arctan y) = 1/2 + (1/pi) * arctan y."""
    du = probabilidad_distribuciones.distribucion("uniforme", {"a": -math.pi / 2.0, "b": math.pi / 2.0})
    for y_test in [-2.0, -1.0, 0.0, 1.0, 2.0]:
        theta_val = math.atan(y_test)
        prob_y = du.F(theta_val)
        prob_cauchy = 0.5 + (1.0 / math.pi) * math.atan(y_test)
        assert math.isclose(prob_y, prob_cauchy, rel_tol=1e-12)


# ==============================================================================
# TEMA 4: VECTORS ALEATORIS 2D (43 PÀGINES)
# ==============================================================================

def test_tema4_p1_vector_uniform_triangle():
    """Tema 4 P1: Vector continu uniforme sobre el triangle D = {x >= 0, y >= 0, x+y <= 1}.
    Àrea = 1/2 => constant de normalització c = 2.
    Marginals: f_X(x) = 2(1-x), f_Y(y) = 2(1-y).
    Moments: E[X] = 1/3, E[Y] = 1/3, Var(X) = 1/18, Cov(X, Y) = -1/36.
    Coeficient de correlació: rho = -1/2."""
    trace = Trace()
    res = va_bidimensional.vector_continuo_2d({"region": "triangulo", "a": 1.0}, trace=trace)
    assert res["constante"] == 2.0
    assert math.isclose(res["media_x"], 1.0 / 3.0, rel_tol=1e-12)
    assert math.isclose(res["media_y"], 1.0 / 3.0, rel_tol=1e-12)
    assert math.isclose(res["var_x"], 1.0 / 18.0, rel_tol=1e-12)
    assert math.isclose(res["cov"], -1.0 / 36.0, rel_tol=1e-12)
    assert math.isclose(res["rho"], -0.50, rel_tol=1e-12)
    assert res["independientes"] is False


def test_tema4_p2_vector_cercle_incorrelades_no_independents():
    """Tema 4 P2: Vector uniforme sobre el cercle x^2 + y^2 <= R^2.
    Per simetria circular: E[X] = 0, E[Y] = 0, E[XY] = 0 => Cov(X, Y) = 0 (incorrelades).
    No obstant, NO són independents perquè el suport circular no és cartesià."""
    trace = Trace()
    res = va_bidimensional.vector_continuo_2d({"region": "circulo", "R": 2.0}, trace=trace)
    assert math.isclose(res["media_x"], 0.0, abs_tol=1e-12)
    assert math.isclose(res["media_y"], 0.0, abs_tol=1e-12)
    assert math.isclose(res["cov"], 0.0, abs_tol=1e-12)
    assert math.isclose(res["rho"], 0.0, abs_tol=1e-12)
    assert res["independientes"] is False


def test_tema4_p3_convolucio_suma_uniformes_simpson():
    """Tema 4 P3: Suma de dues uniformes independents X, Y ~ U(-1/2, 1/2).
    La convolució analítica f_Z = f_X * f_Y genera la distribució triangular de Simpson:
    f_Z(z) = 1 + z per a -1 <= z <= 0; 1 - z per a 0 <= z <= 1.
    Esperança E[Z] = 0, Variància Var(Z) = Var(X) + Var(Y) = 1/12 + 1/12 = 1/6."""
    trace = Trace()
    d_unif = va_densidad.lee_densidad([["1", "-1/2", "1/2"]], var="x")
    res_conv = va_convolucion.convolucion(d_unif, d_unif, trace=trace, z="z")
    assert len(res_conv) == 2
    assert res_conv[0][0] == Fraction(-1, 1) and res_conv[0][1] == Fraction(0, 1)
    assert res_conv[1][0] == Fraction(0, 1) and res_conv[1][1] == Fraction(1, 1)
    assert any("z" in str(t[2]) for t in res_conv)
    # E[Z] y Var(Z) los calcula el motor (regla 11): el test transcribe las dos
    # densidades del enunciado y compara con la solución oficial E[Z]=0, Var(Z)=1/6.
    r = C.calcular(C.Peticion("variable_aleatoria", {
        "densidad": [["1", "-1/2", "1/2"]], "calculo": "convolucion",
        "densidad2": [["1", "-1/2", "1/2"]]}))
    assert r.ok and r.sello.verdict == "verificado"
    assert r.exacto["E[Z]"] == "0"
    assert r.exacto["Var(Z)"] == "1/6"


def test_tema4_p4_transformacio_box_muller_jacobia_2d():
    """Tema 4 P4: Transformació 2D Box-Muller en polars:
    X, Y ~ N(0, 1) independents. En coordenades polars:
    R = sqrt(X^2 + Y^2) ~ Rayleigh(1), Theta ~ U(0, 2*pi) independents.
    Jacobiana de la transformació: |J(r, theta)| = r."""
    trace = Trace()
    res = va_bidimensional.transformacion_jacobiano_2d({"caso": "polar_gaussiana", "sigma": 1.0}, trace=trace)
    assert "Rayleigh" in res["dist_R"] and "1.0" in res["dist_R"]
    assert "Uniforme" in res["dist_Phi"]
    assert res["independientes"] is True
    assert res["jacobiano"] == "r"


def test_tema4_p5_estimacio_mmse_vs_lmmse_ortogonalitat():
    """Tema 4 P5: Estimador lineal LMMSE i principi d'ortogonalitat:
    Y_hat = mu_Y + (Cov(X, Y) / Var(X)) * (X - mu_X).
    Principi d'ortogonalitat: l'error d'estimació e = Y - Y_hat és ortogonal a X:
    E[(Y - Y_hat) * X] = 0."""
    trace = Trace()
    # Dades: mu_X = 2, mu_Y = [5], Cov_XY = [3], Cov_YY = [[9]], Var_X = 4
    # Estimació lineal óptima: X_hat = mu_X + h^T(Y - mu_Y) amb Sigma_YY * h = Sigma_YX
    res_lmmse = B.lmmse("2.0", ["5.0"], ["3.0"], [["9.0"]], "4.0", trace=trace)
    # h = Cov_YX / Var_Y = 3 / 9 = 1/3
    assert res_lmmse["h"] == [Fraction(1, 3)]
    # Constant = mu_X - h * mu_Y = 2 - (1/3)*5 = 1/3
    assert res_lmmse["constante"] == Fraction(1, 3)
    # ECM = Var_X - h^T * Cov_YX = 4 - (1/3)*3 = 3
    assert res_lmmse["ecm"] == Fraction(3, 1)
    assert any("ortogonalidad" in p.why.lower() or "lmmse" in p.rule.lower() for p in trace)


# ==============================================================================
# TEMA 5 / 9: PROCESSOS ESTOCÀSTICS (22 PÀGINES)
# ==============================================================================

def test_processos_p1_armonic_cuadratura_wss():
    """Tema 5 P1: Procés harmònic en quadratura X(t) = Y1 cos(w0 t) + Y2 sin(w0 t).
    Amb Y1, Y2 centrades incorrelades amb variància sigma^2:
    - Mitjana mu_X(t) = 0.
    - Autocorrelació R_X(tau) = sigma^2 * cos(w0 * tau).
    - Procés estacionari en sentit ampli (WSS) amb potència total P = R_X(0) = sigma^2."""
    trace = Trace()
    res = procesos_armonico_fsm.proceso_armonico_cuadratura({"sigma": 2.0, "omega0": 10.0}, trace=trace)
    assert res["media"] == 0.0
    assert res["estacionario"] is True
    assert res["potencia"] == 4.0
    assert "cos(10·τ)" in res["R_tau"] or "cos(10*tau)" in res["R_tau"]
    # Verificació creuada per simulació sembrada
    assert abs(res["R"] - res["R_sim"]) < 0.25


def test_processos_p2_poisson_increments_i_puente():
    """Tema 5 P2: Procés de Poisson N(t) amb intensitat lambda = 3:
    - Autocovariància C_N(t1, t2) = lambda * min(t1, t2).
    - Propietat del pont de Poisson: donat N(t) = n, per s < t:
      N(s) | N(t)=n ~ Binomial(n, p = s/t)."""
    trace = Trace()
    # Conteo
    res_c = procesos_aprox_normal.poisson_proceso({"lambda": 3.0, "consulta": "conteo", "t": 2.0, "k": 6}, trace=trace)
    # P(N(2) = 6) per Poisson(6): e^(-6) * 6^6 / 6! ≈ 0.1606
    p_teor = math.exp(-6.0) * (6.0 ** 6) / math.factorial(6)
    assert math.isclose(res_c["valor"], p_teor, rel_tol=1e-5)
    assert abs(res_c["valor"] - res_c["simulacion"].valor) < 0.01

    # Autocovariància
    res_cov = procesos_aprox_normal.poisson_proceso({"lambda": 3.0, "consulta": "autocovarianza", "t1": 2.0, "t2": 5.0}, trace=trace)
    assert math.isclose(res_cov["valor"], 3.0 * min(2.0, 5.0), rel_tol=1e-12)

    # Pont de Poisson
    res_bridge = procesos_estocasticos.poisson_puente({"t1": 1.0, "t": 3.0, "t2": 5.0, "a": 2, "k": 5, "b": 10}, trace=trace)
    # Binomial(8, 0.5): C(8, 3) * 0.5^8 = 56 / 256 = 7/32 = 0.21875
    assert math.isclose(res_bridge["P"], 0.21875, rel_tol=1e-5)
    assert res_bridge["exacto"] == "7/32"
    assert abs(res_bridge["P"] - res_bridge["simulacion"].valor) < 0.02


def test_processos_p3_senyal_telegrafic_poisson():
    """Tema 5 P3: Senyal telegràfic de Poisson pur:
    Y(t) = B * (-1)^N(t) amb P(B = ±1) = 1/2 independent de N(t).
    - Mitjana mu_Y(t) = 0.
    - Autocorrelació R_Y(tau) = e^(-2*lambda*|tau|) (WSS).
    - Potència total R_Y(0) = 1."""
    trace = Trace()
    res = procesos_estocasticos.proceso_telegrafo({"lambda": 1.5, "t1": 0.0, "t2": 0.4}, trace=trace)
    assert res["media"] == 0.0
    assert res["estacionario"] is True
    # R(0.4) = e^(-2 * 1.5 * 0.4) = e^(-1.2) ≈ 0.30119
    r_teor = math.exp(-2.0 * 1.5 * 0.4)
    assert math.isclose(res["R_tau"], r_teor, rel_tol=1e-5)
    assert math.isclose(res["potencia"], 1.0, rel_tol=1e-12)
    assert abs(res["R_tau"] - res["R_sim"]) < 0.05


def test_processos_p4_proces_wiener_moviment_browia():
    """Tema 5 P4: Procés de Wiener W(t):
    - W(0) = 0, W(t) ~ N(0, t).
    - Covariància C_W(t1, t2) = min(t1, t2).
    - Coeficient de correlació rho_W(t1, t2) = sqrt(min(t1, t2) / max(t1, t2))."""
    trace = Trace()
    res = procesos_estocasticos.proceso_wiener({"consulta": "momentos", "t1": 4.0, "t2": 9.0}, trace=trace)
    assert math.isclose(res["cov"], 4.0, rel_tol=1e-12)
    # rho = sqrt(4/9) = 2/3 ≈ 0.66667
    assert math.isclose(res["rho"], 2.0 / 3.0, rel_tol=1e-12)


# ==============================================================================
# TEMA 7: ESTADÍSTICA (47 PÀGINES)
# ==============================================================================

def test_tema7_p1_propietats_mostrals_mitjana_i_variancia():
    """Tema 7 P1: Estadística descriptiva i propietats mostrals.
    - Mitjana mostral x_bar = (1/n) sum x_i.
    - Variància mostral corregida S^2 = (1/(n-1)) sum (x_i - x_bar)^2.
    Insesgament teòric: E[x_bar] = mu, E[S^2] = sigma^2."""
    trace = Trace()
    dades = [10.0, 12.0, 14.0, 16.0, 18.0]
    res = E.descriptiva(dades, trace=trace)
    assert math.isclose(float(res.media), 14.0, rel_tol=1e-12)
    # Variància mostral corregida S^2: sum((x-14)^2)/4 = 40/4 = 10.0
    assert math.isclose(float(res.var_n1), 10.0, rel_tol=1e-12)
    # Variància poblacional / sesgada: sum((x-14)^2)/5 = 40/5 = 8.0
    assert math.isclose(float(res.var_n), 8.0, rel_tol=1e-12)
    assert math.isclose(math.sqrt(float(res.var_n1)), math.sqrt(10.0), rel_tol=1e-12)


def test_tema7_p2_estimadors_mle_i_mm_exponencial():
    """Tema 7 P2: Mètode dels Moments (MM) i Màxima Versemblança (MV) per a Exp(lambda):
    lambda_hat_MM = 1 / x_bar.
    lambda_hat_MV = 1 / x_bar (coincideixen exactament)."""
    trace = Trace()
    mostra = [2, 4, 6, 8]  # x_bar = 5
    est = E.estimadores("exponencial", mostra, trace=trace)
    assert est.momentos["λ"] == Fraction(1, 5)
    assert est.mv["λ"] == Fraction(1, 5)
    assert any("estimadores" in p.rule or "momentos" in p.label.lower() for p in trace)


def test_tema7_p3_estimadors_mle_uniforme_eficiencia():
    """Tema 7 P3: Comparació asimptòtica formal entre MM i MV per a U(0, theta):
    - Mètode dels moments: theta_hat_MM = 2 * x_bar convergeix a taxa O(1/n).
    - Màxima versemblança: theta_hat_MV = max(X_i) convergeix a taxa superior O(1/n^2),
      ja que el suport depèn del paràmetre violant les condicions de regularitat de Cramér-Rao."""
    ecm = E.comparar_ecm_asintotico("uniforme", "theta", 100, {"theta": 1.0})
    assert ecm["tasa_momentos"] == "O(1/n)"
    assert ecm["tasa_mv"] == "O(1/n²)"
    assert ecm["ecm_mv"] < ecm["ecm_momentos"]
    assert ecm["eficiencia_relativa"] > 10.0


def test_tema7_p4_interval_confianca_student():
    """Tema 7 P4: Interval de confiança per a la mitjana amb variància desconeguda:
    Pivot t = (x_bar - mu) / (S / sqrt(n)) ~ t_{n-1}.
    IC: x_bar ± t_{alpha/2, n-1} * S / sqrt(n)."""
    trace = Trace()
    mostra = [10.2, 11.5, 9.8, 10.5, 11.0]
    res_ic = E.intervalo({"parametro": "media", "datos": mostra, "nivel": "0.95"}, trace=trace)
    assert math.isclose(res_ic.estimacion, 10.6, rel_tol=1e-12)
    assert res_ic.lo < 10.6 < res_ic.hi
    assert any("t" in p.label.lower() or "student" in p.why.lower() for p in trace)


def test_tema7_p5_contrast_hipotesis_gaussian():
    """Tema 7 P5: Contrast d'hipòtesis per a la mitjana d'una població normal:
    H0: mu = 10.0 vs H1: mu != 10.0 a nivell alfa = 0.05.
    Càlcul de l'estadístic de contrast t_obs i del p-valor."""
    trace = Trace()
    mostra = [10.2, 11.5, 9.8, 10.5, 11.0]
    res_h = E.contraste({"tipo": "media", "datos": mostra, "mu0": 10.0, "alfa": "0.05"}, trace=trace)
    assert res_h.rechaza is False
    assert res_h.p_valor > 0.05
    assert math.isclose(res_h.estadistico, 2.0112, rel_tol=1e-3)
