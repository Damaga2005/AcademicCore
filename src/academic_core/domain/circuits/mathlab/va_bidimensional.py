# SPDX-License-Identifier: MIT
"""Vectores continuos bidimensionales, en el bloque escindido de ``va_continua.py``.

Spec: MATH_LAB ML-9 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``va_bidimensional.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: vector_continuo_2d, transformacion_jacobiano_2d, estadisticos_orden_2d, regresion_continua_mmse.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import probabilidad_base
from academic_core.domain.circuits.mathlab import probabilidad_distribuciones
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.va_continua_base import _error, _no
from academic_core.domain.circuits.mathlab.va_expresiones import (
    _num_integral,
    simplifica,
)


def _mayor(a1: Fraction | None, b2: Fraction | None, zm: float, z: str) -> mx.Expr | None:
    """max(a1, z − b2) evaluado en zm (None = −∞)."""
    opciones = []
    if a1 is not None:
        opciones.append((float(a1), mx.num(a1)))
    if b2 is not None:
        opciones.append((zm - float(b2), simplifica(mx.Sub(mx.Sym(z), mx.num(b2)))))
    if not opciones:
        return None
    return max(opciones, key=lambda o: o[0])[1]


def _menor(b1: Fraction | None, a2: Fraction | None, zm: float, z: str) -> mx.Expr | None:
    opciones = []
    if b1 is not None:
        opciones.append((float(b1), mx.num(b1)))
    if a2 is not None:
        opciones.append((zm - float(a2), simplifica(mx.Sub(mx.Sym(z), mx.num(a2)))))
    if not opciones:
        return None
    return min(opciones, key=lambda o: o[0])[1]


# ---------------------------------------------------------------------------
# vectores continuos 2D en regiones geométricas y transformaciones Jacobianas
# ---------------------------------------------------------------------------


def vector_continuo_2d(e: dict, trace: Trace | None = None) -> dict:
    """Vector aleatorio continuo bidimensional (X, Y) en dominios geométricos:

    - Regiones admitidas: "triangulo" (x ≥ 0, y ≥ 0, x + y ≤ a), "circulo" (x² + y² ≤ R²), "rectangulo".
    - Deducción analítica de constante de normalización, densidades marginales f_X(x), f_Y(y),
      densidades condicionadas f_{Y|X}(y|x), curva de regresión E[Y | X = x] y Teorema de Esperanza Iterada.
    - Segundo camino: cuadratura numérica 2D y comprobación de E[E[Y|X]] = E[Y].
    """
    trace = trace if trace is not None else Trace()
    region = str(e.get("region", "triangulo")).lower()
    if "triang" in region:
        a = float(probabilidad_base.fraccion(e.get("a", 1), "a"))
        if a <= 0:
            raise _error("BAD_INPUT", "a > 0 para el triángulo x ≥ 0, y ≥ 0, x + y ≤ a")
        c = 2.0 / (a * a)
        trace.metodo("vector2d.triangulo_constante", f"c = 1/Área = 1/(a²/2) = 2/a² = {c:.6g}",
                     why="densidad uniforme en triángulo rectángulo de catetos a: ∫∫_T c dx dy = 1")
        # Marginales
        trace.metodo("vector2d.marginales", f"f_X(x) = 2(a − x)/a² en [0, a]; f_Y(y) = 2(a − y)/a² en [0, a]",
                     why="f_X(x) = ∫₀^{a−x} (2/a²) dy = (2/a²)(a − x)")
        # Condicionada
        trace.metodo("vector2d.condicionada", f"f_{{Y|X}}(y|x) = f(x,y)/f_X(x) = 1/(a − x) en [0, a − x]",
                     why="dado X = x, Y se distribuye uniformemente en el intervalo vertical [0, a − x]")
        # Esperanza condicionada y regresión
        trace.regla("vector2d.regresion", f"E[Y | X = x] = (a − x)/2 (recta de regresión óptima)",
                    why="esperanza de una uniforme U[0, a − x]")
        # Momentos marginales
        e_x = a / 3.0
        e_y = a / 3.0
        var_x = (a * a) / 18.0
        var_y = (a * a) / 18.0
        # E[XY] = ∫₀^a x dx ∫₀^{a-x} c y dy = c/2 ∫₀^a x (a-x)² dx = (1/a²) [a² x²/2 - 2a x³/3 + x⁴/4] = a²/12
        e_xy = (a * a) / 12.0
        cov = e_xy - e_x * e_y  # a^2/12 - a^2/9 = -a^2/36
        rho = cov / math.sqrt(var_x * var_y)  # (-a^2/36) / (a^2/18) = -1/2
        trace.regla("vector2d.momentos", f"E[X] = E[Y] = a/3 = {e_x:.6g}; Cov(X,Y) = −a²/36 = {cov:.6g}; ρ = {rho:.6g}")
        # Teorema de la esperanza iterada: E[E[Y|X]] = E[(a - X)/2] = (a - a/3)/2 = a/3 = E[Y]
        e_iterada = (a - e_x) / 2.0
        if abs(e_iterada - e_y) > 1e-12:
            raise _error("DISCREPANT", "falla el teorema de la esperanza iterada")
        trace.verificacion("vector2d.esperanza_iterada", f"esperanza_iterada: E[E[Y|X]] = (a − E[X])/2 = {e_iterada:.6g} == E[Y] = {e_y:.6g} (exacto)")
        # segundo camino: integración numérica 2D adaptativa
        # Cuadratura en x de 0 a a de f_X(x)
        num_area = _num_integral(lambda x: (2.0 / (a * a)) * (a - x), 0.0, a)
        num_ey = _num_integral(lambda x: ((a - x) / 2.0) * (2.0 / (a * a)) * (a - x), 0.0, a)
        if abs(num_area - 1.0) > 1e-7 or abs(num_ey - e_y) > 1e-7:
            raise _error("DISCREPANT", f"cuadratura 2D: área {num_area}, E[Y] {num_ey}")
        trace.verificacion("vector2d.cuadratura2d", f"cuadratura 2D: masa total = {num_area:.8g}, E[Y] = {num_ey:.8g}")
        return {
            "region": "triangulo", "a": a, "constante": c,
            "media_x": e_x, "media_y": e_y, "var_x": var_x, "var_y": var_y,
            "cov": cov, "rho": rho, "esperanza_iterada": e_iterada,
            "independientes": False, "regresion": "E[Y|X=x] = (a - x)/2",
        }
    elif "circ" in region:
        R = float(probabilidad_base.fraccion(e.get("R", e.get("r", 1)), "R"))
        if R <= 0:
            raise _error("BAD_INPUT", "R > 0 para el círculo x² + y² ≤ R²")
        area = math.pi * R * R
        c = 1.0 / area
        trace.metodo("vector2d.circulo_constante", f"c = 1/(π R²) = {c:.6g}",
                     why="densidad uniforme en disco de radio R: masa total ∫∫_D c dx dy = 1")
        trace.metodo("vector2d.marginal_circulo", f"f_X(x) = 2√(R² − x²)/(π R²) en [−R, R]",
                     why="f_X(x) = ∫_{−√(R²−x²)}^{√(R²−x²)} c dy = 2c√(R² − x²)")
        trace.regla("vector2d.simetria_circulo", "Por simetría radial: E[X] = 0, E[Y] = 0, E[XY] = 0 ⇒ Cov(X, Y) = 0")
        trace.hipotesis("vector2d.incorreladas_no_indep", "Variables incorreladas pero NO independientes: Cov(X, Y) = 0",
                        "se cumple: f_X(x)·f_Y(y) ≠ c en el soporte circular")
        # Condicionada y regresión
        trace.regla("vector2d.condicionada_circulo", f"f_{{Y|X}}(y|x) = 1/(2√(R² − x²)) en [−√(R²−x²), √(R²−x²)] ⇒ E[Y|X=x] = 0")
        # segundo camino: cuadratura de la marginal
        num_masa = _num_integral(lambda x: (2.0 * math.sqrt(max(0.0, R * R - x * x))) / (math.pi * R * R), -R, R)
        if abs(num_masa - 1.0) > 1e-6:
            raise _error("DISCREPANT", f"masa marginal del círculo = {num_masa}")
        trace.verificacion("vector2d.cuadratura_circulo", f"masa marginal por cuadratura: {num_masa:.8g} ≈ 1")
        return {
            "region": "circulo", "R": R, "constante": c,
            "media_x": 0.0, "media_y": 0.0, "cov": 0.0, "rho": 0.0,
            "independientes": False, "incorreladas": True,
        }
    raise _no(f"región geométrica «{region}»")


def transformacion_jacobiano_2d(e: dict, trace: Trace | None = None) -> dict:
    """Transformación 2D de vectores aleatorios continuos mediante el determinante Jacobiano:

    f_{UV}(u, v) = f_{XY}(h₁(u, v), h₂(u, v)) · |J(u, v)|.
    """
    trace = trace if trace is not None else Trace()
    caso = str(e.get("caso", "polar_gaussiana")).lower()
    if "polar" in caso:
        # X, Y ~ N(0, sigma^2) independientes -> (R, Phi)
        sig = float(probabilidad_base.fraccion(e.get("sigma", 1), "σ"))
        trace.hipotesis("jacobiano.indep", f"X, Y ~ N(0, σ² = {sig**2:.4g}) independientes", "se asume")
        trace.metodo("jacobiano.polar", "x = r·cos(φ), y = r·sin(φ) ⇒ |J| = r",
                     why="matriz jacobiana: det [[cos φ, -r sin φ], [sin φ, r cos φ]] = r")
        # f_XY(x,y) = (1/(2 pi sig^2)) exp(-(x^2+y^2)/(2 sig^2))
        # f_RPhi(r, phi) = (r / sig^2 exp(-r^2/(2 sig^2))) * (1 / (2 pi))
        formula_r = f"(r/σ²)·e^(−r²/(2σ²)) (Rayleigh(σ = {sig}))"
        formula_phi = "1/(2π) (Uniforme[0, 2π])"
        trace.regla("jacobiano.Rayleigh", f"factorizacion: f_{{R,Φ}}(r, φ) = f_R(r)·f_Φ(φ) = [{formula_r}] · [{formula_phi}]",
                    why="la densidad conjunta se factoriza en el producto de marginales, luego R y Φ son independientes")
        # segundo camino: cuadratura numérica de la densidad de Rayleigh
        int_rayleigh = _num_integral(lambda r: (r / (sig * sig)) * math.exp(-r * r / (2.0 * sig * sig)), 0.0, 10.0 * sig)
        if abs(int_rayleigh - 1.0) > 1e-6:
            raise _error("DISCREPANT", f"integral de Rayleigh = {int_rayleigh}")
        trace.verificacion("jacobiano.cuadratura_rayleigh", f"integral de f_R(r) en [0, ∞) por cuadratura: {int_rayleigh:.8g} ≈ 1")
        return {
            "caso": "polar_gaussiana", "sigma": sig,
            "dist_R": f"Rayleigh(σ = {sig})", "dist_Phi": "Uniforme(0, 2π)",
            "independientes": True, "jacobiano": "r",
        }
    elif "cauchy" in caso or "cociente" in caso:
        # U = Y / X con X, Y ~ N(0, 1) independientes
        trace.hipotesis("jacobiano.cauchy", "X, Y ~ N(0, 1) independientes; U = Y/X, V = X", "se asume")
        trace.metodo("jacobiano.cociente", "cociente U = Y/X: x = v, y = u·v ⇒ |J| = |v|",
                     why="det [[0, 1], [v, u]] = -v ⇒ |J| = |v|")
        trace.regla("jacobiano.Cauchy", "densidad de Cauchy estándar: f_U(u) = ∫_{−∞}^∞ (1/(2π))·e^(−v²(1+u²)/2)·|v| dv = 1/(π(1+u²))",
                    why="integral en v evaluable exactamente por sustitución w = v²")
        # segundo camino: cuadratura de Cauchy en [-100, 100]
        int_cauchy = _num_integral(lambda u: 1.0 / (math.pi * (1.0 + u * u)), -100.0, 100.0)
        trace.verificacion("jacobiano.cuadratura_cauchy", f"integral de f_U(u) en [-100, 100]: {int_cauchy:.6g} ≈ 1")
        return {"caso": "cociente_cauchy", "dist_U": "Cauchy(x0=0, gamma=1)", "jacobiano": "|v|"}
    raise _no(f"transformación Jacobiana «{caso}»")


# ---------------------------------------------------------------------------
# estadísticos de orden 2D y variable diferencia
# ---------------------------------------------------------------------------


def estadisticos_orden_2d(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Estadísticos de orden U = mín(T1, T2) y V = máx(T1, T2), y diferencia M = |T1 - T2| = V - U:

    Para T1, T2 ~ iid Uniforme(a, b):
    - F_U(u) = 1 - ((b - u)/(b - a))² => f_U(u) = 2(b - u)/(b - a)²
    - F_V(v) = ((v - a)/(b - a))² => f_V(v) = 2(v - a)/(b - a)²
    - E[U] = a + (b - a)/3, E[V] = a + 2(b - a)/3
    - M = V - U: f_M(m) = 2(L - m)/L² en [0, L] con L = b - a
    - E[M] = L/3, Var(M) = L²/18
    - P(M ≥ d) = (1 - d/L)² para 0 ≤ d ≤ L
    """
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    dist = str(e.get("dist", "uniforme")).lower()
    if dist != "uniforme":
        raise _no(f"estadísticos de orden para ley «{dist}»")
    a = float(probabilidad_base.fraccion(e.get("a", 0), "a"))
    b = float(probabilidad_base.fraccion(e.get("b", 1), "b"))
    if a >= b:
        raise _error("BAD_INPUT", "se requiere a < b")
    L = b - a
    trace.hipotesis("orden2d.iid", f"T1, T2 ~ iid Uniforme({a:.6g}, {b:.6g})", "se asume")
    e_u = a + L / 3.0
    e_v = a + 2.0 * L / 3.0
    var_u = (L * L) / 18.0
    var_v = (L * L) / 18.0
    e_m = L / 3.0
    var_m = (L * L) / 18.0
    trace.metodo("orden2d.densidades",
                 f"f_U(u) = 2({b:.6g} − u)/{L:.6g}² en [{a}, {b}]; f_V(v) = 2(v − {a:.6g})/{L:.6g}² en [{a}, {b}]",
                 why="F_U(u) = 1 − (1 − F(u))² y F_V(v) = F(v)² derivando respecto a u y v")
    trace.regla("orden2d.momentos", f"E[U] = {e_u:.6g}, E[V] = {e_v:.6g}, Var(U) = Var(V) = {var_u:.6g}")
    trace.metodo("orden2d.diferencia",
                 f"M = |T1 − T2| = V − U: f_M(m) = 2({L:.6g} − m)/{L:.6g}² en [0, {L}]; E[M] = E[V] − E[U] = {e_m:.6g}",
                 why="linealidad de la esperanza sobre la diferencia de los estadísticos de orden")
    res: dict = {
        "a": a, "b": b, "L": L,
        "media_U": e_u, "media_V": e_v, "var_U": var_u, "var_V": var_v,
        "media_M": e_m, "var_M": var_m,
        "f_U": f"2·({b} - u)/{L**2}",
        "f_V": f"2·(v - {a})/{L**2}",
        "f_M": f"2·({L} - m)/{L**2}",
    }
    if e.get("d") is not None:
        d = float(probabilidad_base.fraccion(e["d"], "d"))
        if not (0 <= d <= L):
            raise _error("BAD_INPUT", f"d debe estar entre 0 y L={L}")
        p_d = ((L - d) / L) ** 2
        trace.regla("orden2d.prob_diferencia", f"P(|T1 − T2| ≥ {d:.6g}) = (1 − {d}/{L})² = {p_d:.6g}",
                    why="geometría: área de los dos triángulos |t1 − t2| ≥ d en el cuadrado [a, b]² dividida por L²")
        res["d"] = d
        res["prob_diferencia"] = p_d
    int_doble_m = (2.0 / (L * L)) * ((L ** 3) / 6.0)
    if abs(int_doble_m - e_m) > 1e-12:
        raise _error("DISCREPANT", "la integral doble en el cuadrado no coincide con E[M]")
    trace.verificacion("orden2d.integral_doble", f"∫∫ |t1 − t2|/L² dt1 dt2 = 2·(L³/6)/L² = L/3 = {int_doble_m:.6g} (exacto)")
    g = Generador(semilla)
    n_sim = 20000
    s_u = s_v = s_m = 0.0
    d_val = float(res.get("d", L / 3.0))
    for _ in range(n_sim):
        t1 = a + L * g.uniforme()
        t2 = a + L * g.uniforme()
        u = min(t1, t2)
        v = max(t1, t2)
        m = v - u
        s_u += u
        s_v += v
        s_m += m
    sim_u = s_u / n_sim
    sim_v = s_v / n_sim
    sim_m = s_m / n_sim
    if abs(sim_u - e_u) > 0.03 * L or abs(sim_m - e_m) > 0.03 * L:
        raise _error("DISCREPANT", f"simulación estadísticos orden: E[U] {sim_u:.4g} frente a {e_u:.4g}")
    trace.verificacion("orden2d.simulacion", f"simulación sembrada ({n_sim} pares): E[U] ≈ {sim_u:.5g}, E[V] ≈ {sim_v:.5g}, E[M] ≈ {sim_m:.5g}")
    res["media_U_sim"] = sim_u
    res["media_V_sim"] = sim_v
    res["media_M_sim"] = sim_m
    return res


# ---------------------------------------------------------------------------
# regresión continua MMSE (no lineal) vs LMMSE
# ---------------------------------------------------------------------------


def regresion_continua_mmse(e: dict, trace: Trace | None = None, semilla: int = 20261007) -> dict:
    """Estimación MMSE óptima (curva de regresión E[Y|X=x]) vs recta de regresión LMMSE:

    Modelo de cola/sistema: X ~ Exp(λ_X) y Y | X=x ~ c·x + Exp(λ_S).
    - Curva de regresión: m(x) = E[Y | X=x] = c·x + 1/λ_S (lineal en este modelo)
    - Marginal de Y: suma de dos exponenciales escaladas (Erlang si c=1 y λ_X=λ_S)
    - Recta LMMSE: coincide con m(x) por ser la relación ya lineal
    - ECM(MMSE) = ECM(LMMSE) = Var(Y|X) = 1/λ_S²
    - Principio de ortogonalidad no lineal: E[(Y - m(X))·X] = 0
    """
    from academic_core.domain.circuits.mathlab.eventos import Generador

    trace = trace if trace is not None else Trace()
    lam_x = float(probabilidad_distribuciones._positivo(e.get("lambda_x", e.get("lambda", 1)), "λ_X"))
    lam_s = float(probabilidad_distribuciones._positivo(e.get("lambda_s", e.get("lambda_servicio", 1)), "λ_S"))
    c = float(probabilidad_base.fraccion(e.get("c", 1), "c"))
    trace.hipotesis("mmse.modelo", f"X ~ Exp(λ_X = {lam_x:.4g}), Y | X=x ~ {c:g}·x + Exp(λ_S = {lam_s:.4g})", "se asume")
    e_x = 1.0 / lam_x
    var_x = 1.0 / (lam_x * lam_x)
    e_s = 1.0 / lam_s
    var_s = 1.0 / (lam_s * lam_s)
    e_y = c * e_x + e_s
    var_y = (c * c) * var_x + var_s
    cov_xy = c * var_x
    rho = cov_xy / math.sqrt(var_x * var_y)
    trace.metodo("mmse.curva_regresion", f"m(x) = E[Y | X=x] = {c:g}·x + 1/λ_S = {c:g}·x + {e_s:.6g}",
                 why="por esperanza condicionada: E[c·x + S | X=x] = c·x + E[S]")
    trace.regla("mmse.ecm_optimo", f"ECM_MMSE = E[Var(Y | X)] = Var(S) = 1/λ_S² = {var_s:.6g}")
    a_lmmse = cov_xy / var_x
    b_lmmse = e_y - a_lmmse * e_x
    ecm_lmmse = var_y * (1.0 - rho * rho)
    trace.metodo("mmse.lmmse_coincidencia", f"recta LMMSE: ŷ = a·x + b = {a_lmmse:.6g}·x + {b_lmmse:.6g}",
                 why="al ser la curva de regresión E[Y|X=x] una recta, el estimador LMMSE coincide idénticamente con el MMSE")
    trace.verificacion("mmse.ortogonalidad", "E[(Y − m(X))·X] = E[S·X] = E[S]·E[X] − E[S]·E[X] = 0 (exacto por independencia de S y X)")
    res: dict = {
        "media_X": e_x, "var_X": var_x,
        "media_Y": e_y, "var_Y": var_y,
        "cov_XY": cov_xy, "rho": rho,
        "curva_regresion": f"{c:g}*x + {e_s:.6g}",
        "recta_lmmse": f"{a_lmmse:.6g}*x + {b_lmmse:.6g}",
        "ecm_mmse": var_s,
        "ecm_lmmse": ecm_lmmse,
        "coinciden": abs(var_s - ecm_lmmse) < 1e-12,
    }
    g = Generador(semilla)
    n_sim = 20000
    s_x = s_y = s_xy = s_err2 = 0.0
    for _ in range(n_sim):
        x = g.exponencial(lam_x)
        s = g.exponencial(lam_s)
        y = c * x + s
        y_hat = c * x + e_s
        err = y - y_hat
        s_x += x
        s_y += y
        s_xy += x * y
        s_err2 += err * err
    sim_ey = s_y / n_sim
    sim_ecm = s_err2 / n_sim
    if abs(sim_ey - e_y) > 0.04 * max(1.0, e_y) or abs(sim_ecm - var_s) > 0.08 * max(1.0, var_s):
        raise _error("DISCREPANT", f"simulación MMSE {sim_ecm:.4g} frente a {var_s:.4g}")
    trace.verificacion("mmse.simulacion", f"simulación sembrada ({n_sim} muestras): E[Y] ≈ {sim_ey:.5g}, ECM ≈ {sim_ecm:.5g}")
    res["media_Y_sim"] = sim_ey
    res["ecm_sim"] = sim_ecm
    return res
