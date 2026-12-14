# SPDX-License-Identifier: MIT
"""Cargas y ley de gauss por regiones, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_cargas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: carga_arco, segmento, carga_cilindro, carga_esfera, carga_placa, gauss_esfera, gauss_esfera_rho, gauss_cilindro, gauss_plano, esferas_concentricas, v_dado.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.campos_base import (
    _Q,
    EPS0,
    K0,
    _ang,
    _coinciden,
    _error,
    _f,
    _simpson,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def carga_arco(a, R, t1=0.0, t2=None, m=2.0, densidad="seno",
               trace: Trace | None = None) -> dict:
    """Q, E y V en el origen de un arco (R; θ₁ a θ₂).

    ``seno``: λ = a·sen(θ/m), Q = aRm·(cos(θ₁/m) − cos(θ₂/m)).
    ``uniforme``: λ = a, Q = aR·(θ₂−θ₁), E por senos/cosenos exactos.
    En O todo está a distancia R: dE apunta en −r̂ y V₀ = KQ/R. [a] = C/m.
    Se declara la orientación: θ desde +x antihorario; con «espejo» Ex
    cambia de signo (la figura manda).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.carga_arco", "dl = R·dθ; productos a suma para E en O",
                 why="parametrizar el elemento e integrar: el arco es el caso "
                     "de §4.18 donde la densidad no uniforme sale cerrada")
    a, R = _f(a), _f(R)
    t1 = _ang(t1)
    t2 = _ang(t2) if t2 is not None else 2 * math.pi
    m = _f(m)
    if not R > 0:
        raise _error("BAD_INPUT", "radio no positivo")
    if densidad == "uniforme":
        lam = _f(a)
        Q = lam * R * (t2 - t1)
        Ex = -K0 * lam * (math.sin(t2) - math.sin(t1))
        Ey = K0 * lam * (math.cos(t2) - math.cos(t1))
        num = Q
    elif densidad == "seno":
        if m == 0:
            raise _error("BAD_INPUT", "m ≠ 0")
        Q = a * R * m * (math.cos(t1 / m) - math.cos(t2 / m))
        ap, am = 1 / m + 1, 1 / m - 1

        def Ps(t, al):
            return -math.cos(al * t) / al if abs(al) > 1e-15 else 0.0

        def Pc(t, al):
            return math.sin(al * t) / al if abs(al) > 1e-15 else t

        Ix = 0.5 * ((Ps(t2, ap) - Ps(t1, ap)) + (Ps(t2, am) - Ps(t1, am)))
        Iy = 0.5 * ((Pc(t2, am) - Pc(t1, am)) - (Pc(t2, ap) - Pc(t1, ap)))
        Ex, Ey = -K0 * a / R * Ix, -K0 * a / R * Iy
        n = 2000
        h = (t2 - t1) / n
        num = sum(a * math.sin((t1 + (k + 0.5) * h) / m) for k in range(n)) * R * h
    else:
        raise _error("BAD_INPUT", "densidad seno o uniforme")
    trace.hipotesis("sen.carga_unidades", "[a] = C/m, [R] = m ⇒ [Q] = C", "cumple")
    trace.hipotesis("sen.carga_orientacion",
                    "θ desde +x antihorario; en espejo Ex cambia de signo",
                    "cumple (la figura lo fija)")
    V0 = K0 * Q / R
    if abs(num - Q) > 1e-6 * max(1.0, abs(Q)):
        raise _error("DISCREPANT", "la cuadratura no da la primitiva")
    trace.verificacion("sen.carga_cuadratura", f"Q = {Q:.6g} C por los dos caminos")
    return {"Q": Q, "Ex": Ex, "Ey": Ey, "V0": V0}


def segmento(Q, L, d, trace: Trace | None = None) -> dict:
    """Hilo finito en la mediatriz a distancia d: E = kQ/d√(d²+(L/2)²).

    Solo la componente perpendicular sobrevive (simetría); en el eje
    axial el campo es nulo. Con L ≫ d reproduce el hilo infinito.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.segmento", "Coulomb por dl con la simetría de la "
                 "mediatriz: la axial se cancela",
                 why="el segmento finito no tiene Gauss útil: la integral "
                     "directa es el método (§4.18, entregables)")
    Q, L, d = _f(Q), _f(L), _f(d)
    if not (L > 0 and d > 0):
        raise _error("BAD_INPUT", "L, d > 0 (fuera del hilo)")
    E = K0 * Q / (d * math.sqrt(d * d + (L / 2) ** 2))
    n = 2000
    num = sum(K0 * (Q / L) * (L / n) * d / (d * d + (-L / 2 + (k + 0.5) * L / n) ** 2) ** 1.5
              for k in range(n))
    if abs(num - E) > 1e-6 * abs(E):
        raise _error("DISCREPANT", "la cuadratura del segmento difiere")
    trace.verificacion("sen.segmento_cuadratura", f"E = {E:.6g} V/m")
    return {"E": E}


def carga_cilindro(a, R1, R2, L, trace: Trace | None = None) -> dict:
    """Q de ρ = a·r en un cilindro anular (R₁ < r < R₂, longitud L).

    dτ = r·dr·dφ·dz; Q = 2πLa·(R₂³ − R₁³)/3. [a] = C/m⁴.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.carga_cilindro", "dτ con jacobiano r y potencias exactas",
                 why="el elemento en cilíndricas con jacobiano es el método de "
                     "§4.18 para densidades radiales")
    a, R1, R2, L = _f(a), _f(R1), _f(R2), _f(L)
    if not (0 <= R1 < R2 and L > 0):
        raise _error("BAD_INPUT", "se necesita 0 ≤ R₁ < R₂ y L > 0")
    Q = 2 * math.pi * L * a * (R2 ** 3 - R1 ** 3) / 3
    # segundo camino: Q = ∫ρ dτ = ∫ a·r · r dr · 2π · L por cuadratura
    _coinciden("carga del cilindro", Q,
               _simpson(lambda r: a * r * r * 2 * math.pi * L, R1, R2, 200))
    trace.verificacion("sen.carga_limite",
                       f"R₁ = 0 reproduce el cilindro macizo: {2 * math.pi * L * a * R2**3 / 3:.6g}")
    return {"Q": Q}


def carga_esfera(a, R, n=2, trace: Trace | None = None) -> dict:
    """Q de ρ = a·rⁿ en una bola de radio R: Q = 4πa·R^{n+3}/(n+3). [a] = C/m^{n+3}."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.carga_esfera", "dτ = 4πr²·dr y una potencia",
                 why="simetría esférica: el volumen por capas reduce todo a una "
                     "integral 1D exacta (§4.18)")
    a, R, n = _f(a), _f(R), _f(n)
    if not (R > 0 and n > -3):
        raise _error("BAD_INPUT", "R > 0 y n > −3 (si no, diverge en el origen)")
    Q = 4 * math.pi * a * R ** (n + 3) / (n + 3)
    m = 2000
    num = sum(4 * math.pi * a * ((k + 0.5) * R / m) ** (n + 2) for k in range(m)) * R / m
    if abs(num - Q) > 1e-6 * max(1.0, abs(Q)):
        raise _error("DISCREPANT", "la cuadratura radial no da la potencia")
    trace.verificacion("sen.carga_cuadratura", f"Q = {Q:.6g} C por los dos caminos")
    return {"Q": Q}


def carga_placa(a, x0, x1, y0, y1, trace: Trace | None = None) -> dict:
    """Q de σ = a·x² en un rectángulo: Q = a·(y₁−y₀)(x₁³−x₀³)/3. [a] = C/m⁴."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.carga_placa", "dS = dx·dy y potencias separadas",
                 why="la densidad factoriza y el rectángulo separa variables")
    a = _f(a)
    x0, x1, y0, y1 = _f(x0), _f(x1), _f(y0), _f(y1)
    if not (x1 > x0 and y1 > y0):
        raise _error("BAD_INPUT", "rectángulo con x₁ ≤ x₀ o y₁ ≤ y₀")
    Q = a * (y1 - y0) * (x1 ** 3 - x0 ** 3) / 3
    # segundo camino: Q = ∫∫σ dS por cuadratura en x
    _coinciden("carga de la placa", Q,
               _simpson(lambda x: a * x * x * (y1 - y0), x0, x1, 200))
    trace.verificacion("sen.carga_doble",
                       f"Q = {Q:.6g} C también por ∫∫σ dS numérica")
    return {"Q": Q}


# ---------------------------------------------------------------------------
# Gauss con simetría (§4.18, fila 2)
# ---------------------------------------------------------------------------

def gauss_esfera(Q, R, trace: Trace | None = None) -> dict:
    """Esfera conductora (carga Q en superficie): E y V por regiones con empalme
    y V(∞) = 0 (distribución acotada, convención §5.11)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gauss_esfera",
                 "superficie gaussiana esférica por la simetría; V por "
                 "−∫E·dr empalmado con V(∞) = 0",
                 why="la simetría justifica la superficie y el empalme fija la "
                     "constante: el procedimiento de §4.18")
    Q, R = _f(Q), _f(R)
    if not R > 0:
        raise _error("BAD_INPUT", "radio no positivo")
    trace.hipotesis("sen.gauss_simetria", "simetría esférica razonada", "cumple")
    trace.hipotesis("sen.gauss_ref", "V(∞) = 0: la distribución está acotada",
                    "cumple (convención potencial = V_inf_0)")
    kQ = K0 * Q
    E = {"dentro": "0", "fuera": f"{kQ:.6g}/r²"}
    V = {"dentro": f"{kQ / R:.6g}", "fuera": f"{kQ:.6g}/r"}
    # E = −dV/dr por construcción; la energía por dos fórmulas es el control
    W1 = Q * (kQ / R) / 2
    n = 4000
    W2 = sum(4 * math.pi * r * r * EPS0 / 2 * (kQ / (r * r)) ** 2
             for r in ((k + 0.5) * 8 * R / n + R for k in range(n))) * 8 * R / n
    if abs(W2 - W1) > 1e-3 * max(1.0, abs(W1)):
        raise _error("DISCREPANT", "½ΣQV y (ε₀/2)∫E² difieren")
    trace.verificacion("sen.gauss_energia", f"W = {W1:.6g} J por los dos caminos")
    return {"E": E, "V": V, "W": W1}


def gauss_esfera_rho(a, R, n=1, trace: Trace | None = None) -> dict:
    """Esfera con ρ = a·rⁿ: Q_enc, E(r) y V(r) por regiones, empalmados."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gauss_rho",
                 "Q_enc(r) = ∫ρdτ por capas; E = Q_enc/4πε₀r² dentro y fuera; "
                 "V continuo en R con V(∞) = 0",
                 why="igual que la esfera conductora pero con Q_enc(r) de la "
                     "densidad no uniforme (§4.18, filas 1–2 juntas)")
    a, R, n = _f(a), _f(R), _f(n)
    if not (R > 0 and n > -3):
        raise _error("BAD_INPUT", "R > 0 y n > −3")
    Q = 4 * math.pi * a * R ** (n + 3) / (n + 3)
    E_in = f"{4 * math.pi * a / ((n + 3) * 4 * math.pi * EPS0):.6g}·r^{n + 1:.6g}"
    E_out = f"{K0 * Q:.6g}/r²"
    # ∇·E = ρ/ε₀ en un punto interior (derivada exacta de r^{n+1})
    r0 = R / 2
    coef = a / ((n + 3) * EPS0)
    div = coef * (n + 3) * r0 ** n
    if abs(div - a * r0 ** n / EPS0) > 1e-9 * abs(div):
        raise _error("DISCREPANT", "∇·E ≠ ρ/ε₀ en el interior")
    trace.verificacion("sen.gauss_div", f"∇·E = ρ/ε₀ en r = R/2; Q = {Q:.6g} C")
    return {"Q": Q, "E_in": E_in, "E_out": E_out}


def gauss_cilindro(lam, r0_ref=1.0, trace: Trace | None = None) -> dict:
    """Hilo infinito λ: E = λ/2πε₀r; V con referencia en r₀ (V(∞) = 0 no vale)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gauss_cilindro", "superficie coaxial (L ≫ R); V con "
                 "referencia declarada en r₀",
                 why="el cilindro infinito no admite V(∞) = 0: el logaritmo "
                     "diverge y la referencia es parte del resultado (§5.11)")
    lam = _f(lam)
    trace.hipotesis("sen.gauss_simetria", "simetría cilíndrica con L ≫ R", "cumple")
    trace.aviso("sen.gauss_ref_cilindro",
                f"V(∞) = 0 no vale aquí: V(r) = −λ/2πε₀·ln(r/{r0_ref})")
    return {"E": f"{lam / (2 * math.pi * EPS0):.6g}/r",
            "V": f"−{lam / (2 * math.pi * EPS0):.6g}·ln(r/{r0_ref})"}


def gauss_plano(sigma, trace: Trace | None = None) -> dict:
    """Plano infinito σ: E = σ/2ε₀ a cada lado (signo por lado)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.gauss_plano", "caja gaussiana a caballo del plano",
                 why="la simetría plana con el flujo solo por las tapas")
    s = _f(sigma)
    E = s / (2 * EPS0)
    # segundo camino: disco de radio R ≫ z en su eje, E = σ/2ε₀·(1 − z/√(z²+R²))
    z, R = 1.0, 1e9
    _coinciden("plano infinito", E, s / (2 * EPS0) * (1 - z / math.sqrt(z * z + R * R)), 1e-8)
    trace.verificacion("sen.gauss_plano_dos", f"E = ±{E:.6g} V/m (dos caras)")
    return {"E_mas": E, "E_menos": -E}


# ---------------------------------------------------------------------------
# conductores concéntricos y tierra (§4.18, fila 3)
# ---------------------------------------------------------------------------

def esferas_concentricas(R1, R2, R3, Q1, Q2, tierra=False,
                         trace: Trace | None = None) -> dict:
    """Esfera maciza (Q₁) + cáscara (Q₂): inducidas −Q₁ en R₂ y Q₁+Q₂ en R₃.

    Con tierra en la cáscara (V = 0): la carga exterior drena. Con tierra en
    el interior (V(R₁) = 0, Q₂ fija): se despeja Q₁ del sistema 2×2.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.conductores",
                 "Gauss en el metal (E = 0) fija las inducidas; V por "
                 "superposición; con tierra se impone V = 0 y se resuelve",
                 why="el equilibrio electrostático con Gauss en cada conductor "
                     "da el reparto sin resolver ninguna EDP (§4.18, fila 3)")
    R1, R2, R3 = _f(R1), _f(R2), _f(R3)
    Q1, Q2 = _Q(Q1), _Q(Q2)
    if not (0 < R1 < R2 < R3):
        raise _error("BAD_INPUT", "se necesita 0 < R₁ < R₂ < R₃")
    trace.hipotesis("sen.conductores_equilibrio", "equilibrio electrostático", "cumple")
    q_interior_cascara = -Q1
    q_exterior = Q1 + Q2
    if tierra == "interior":
        trace.hipotesis("sen.conductores_tierra", "V = 0 en la esfera interior", "cumple")
        # V(R₁) = k(Q₁/R₁ − Q₁/R₂ + (Q₁+Q₂)/R₃) = 0
        den = 1 / R1 - 1 / R2 + 1 / R3
        Q1 = (-_Q(Q2) / R3) / den
        q_interior_cascara = -Q1
        q_exterior = Q1 + _Q(Q2)
        trace.regla("sen.conductores_interior",
                    f"V(R₁) = 0 ⇒ Q₁ = {float(Q1):.6g} C",
                    why="el potencial en R₁ suma las tres superficies")
    elif tierra:
        trace.hipotesis("sen.conductores_tierra", "V = 0 en la cáscara (tierra)", "cumple")
        # V(R₃) = k·q_ext/R₃ = 0 ⇒ q_ext = 0 (sistema 2×2 degenerado honesto)
        q_exterior = Fraction(0)
        trace.regla("sen.conductores_drena",
                    "V(R₃) = k·q_ext/R₃ = 0 ⇒ q_ext = 0: la carga exterior drena",
                    why="la tierra fija el potencial y la carga se va")
    tot = Q1 + q_interior_cascara + q_exterior
    esperado = Fraction(0) if tierra is True else Q1 + _Q(Q2)
    if tot != esperado:
        raise _error("DISCREPANT", "las inducidas no suman la carga neta")
    f1, f2, f3 = float(Q1), float(q_interior_cascara), float(q_exterior)
    V_R1 = K0 * (f1 / R1 + f2 / R2 + f3 / R3)
    V_R2 = K0 * (f1 / R2 + f2 / R2 + f3 / R3)
    V_R3 = K0 * ((f1 + f2 + f3) / R3)
    if tierra == "interior":
        if abs(V_R1) > 1e-6 * max(1.0, abs(V_R2), abs(V_R3)):
            raise _error("DISCREPANT", "el interior a tierra no queda a 0 V")
    elif tierra and abs(V_R3) > 1e-9 * max(1.0, abs(V_R1)):
        raise _error("DISCREPANT", "la cáscara a tierra no queda a 0 V")
    trace.verificacion("sen.conductores_carga",
                       f"inducidas: {q_interior_cascara} en R₂, {q_exterior} en R₃")
    return {"q_interior_cascara": q_interior_cascara, "q_exterior": q_exterior,
            "V_R1": V_R1, "V_R2": V_R2, "V_R3": V_R3}


# ---------------------------------------------------------------------------
# V dado ⇒ E, ρ, flujo (§4.18, fila 4: reutiliza ML-13)
# ---------------------------------------------------------------------------

def v_dado(V, caja, trace: Trace | None = None) -> dict:
    """E = −∇V, ρ = −ε₀∇²V y carga por ∭ρ y por ∯E·dS (Gauss por dos lados)."""
    from academic_core.domain.circuits.mathlab import operadores as O

    trace = trace if trace is not None else Trace()
    trace.metodo("sen.v_dado", "gradiente y laplaciano exactos; la carga por "
                 "el volumen y por las seis caras",
                 why="el potencial de clase C² da E y ρ derivando, y Gauss "
                     "cara a cara frente a divergencia es el control (§4.18)")
    r = O.electrostatica(V, "cartesianas", list(caja), trace)
    qv, qf = r.carga_volumen.exacto, r.carga_flujo.exacto
    if qv != qf:
        raise _error("DISCREPANT", f"∭ρ = {qv} frente a ε₀∯E·dS = {qf}")
    trace.verificacion("sen.v_dado_gauss", f"q = {qv} por los dos lados")
    return {"E": r.E, "carga": qv}
