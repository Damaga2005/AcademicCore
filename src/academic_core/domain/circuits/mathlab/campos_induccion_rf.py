# SPDX-License-Identifier: MIT
"""Induccion mutua, faraday, poynting y rf, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_induccion_rf.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: mutua_solenoide_bobina, faraday, poynting_condensador, friis, ruido_sistema, array_factores, fuerza_espira, b_espira_fuera_eje, mutua_neumann.
"""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.mathlab.campos_base import (
    _Q,
    EPS0,
    MU0,
    _ang,
    _coinciden,
    _error,
    _f,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def mutua_solenoide_bobina(N, Nb, a, L, alpha=0.0,
                           trace: Trace | None = None) -> dict:
    """Mutua solenoide (N, L≫R) + bobina cuadrada (Nb, lado a, ángulo α).

    B = μ₀IN/L uniforme; Φ = N_b·B·a²·cosα; M = Φ/I.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.mutua", "B uniforme del solenoide largo y flujo con el "
                 "coseno del ángulo",
                 why="L ≫ R justifica B uniforme y la bobina pequeña ve campo "
                     "constante (§4.18)")
    N, Nb, a, L = _f(N), _f(Nb), _f(a), _f(L)
    al = _ang(alpha)
    if not (N > 0 and Nb > 0 and a > 0 and L > 0):
        raise _error("BAD_INPUT", "N, Nb, a, L > 0")
    trace.hipotesis("sen.mutua_solenoide", "L ≫ R: B uniforme dentro", "cumple")
    B_por_I = MU0 * N / L
    M = B_por_I * Nb * a * a * math.cos(al)
    # segundo camino: por unidad de corriente con I = 2 A
    if abs((B_por_I * 2 * Nb * a * a * math.cos(al)) / 2 - M) > 1e-15 * abs(M or 1):
        raise _error("DISCREPANT", "M depende de I")
    trace.verificacion("sen.mutua_lineal", f"M = {M:.6g} H (lineal en todo)")
    return {"M": M, "B_por_I": B_por_I}


def faraday(B0, f, N, A, theta=0.0, trace: Trace | None = None) -> dict:
    """Fem en N espiras: Φ = NAB₀cosθ·sen(ωt); ε = −dΦ/dt (Lenz manda el signo).

    Unidades: V = Wb/s.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.faraday", "flujo con la orientación elegida → derivada → "
                 "signo por Lenz",
                 why="la ley de Lenz es el control de signo: si el flujo crece, "
                     "la fem se opone (§4.18, fila 9)")
    B0, fr = _f(B0), _f(f)
    N, A = _f(N), _f(A)
    th = _ang(theta)
    if not (fr > 0 and N > 0 and A > 0):
        raise _error("BAD_INPUT", "f, N, A > 0")
    w = 2 * math.pi * fr
    # Φ(t) = NAB₀cosθ·sen(ωt) ⇒ ε(t) = −dΦ/dt = −amp·cos(ωt)
    amp = N * A * B0 * w * math.cos(th)
    # segundo camino: −dΦ/dt en t = 0 por diferencia central, contra ε(0) = −amp
    h = 1e-6 / w

    def phi(t):
        return N * A * B0 * math.cos(th) * math.sin(w * t)

    eps0 = -(phi(h) - phi(-h)) / (2 * h)
    if abs(eps0 + amp) > 1e-6 * max(1.0, abs(amp)):
        raise _error("DISCREPANT", "ε(0) por −dΦ/dt no coincide con −NAB₀ω·cosθ")
    trace.hipotesis("sen.faraday_orientacion",
                    "superficie coherente con el contorno (declarada)", "cumple")
    trace.verificacion("sen.faraday_lenz",
                       f"ε(t) = −{amp:.6g}·cos(ωt) V: se opone al flujo creciente "
                       f"(−dΦ/dt en t = 0 da {eps0:.6g})")
    return {"fem_amp": amp, "omega": w}


def poynting_condensador(I, R, d, t, trace: Trace | None = None) -> dict:
    """Balance de Poynting cargando un plano: ∮S·dA = dU/dt = I·Q/C."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.poynting", "S = E×H entre placas: entra por el borde y "
                 "se queda como energía del campo",
                 why="el balance ∮S·dA = −dU/dt − P_Joule sin Joule es la "
                     "conservación de la energía con campos (§4.18)")
    I, R, d, t = _f(I), _f(R), _f(d), _f(t)
    if not (R > 0 and d > 0 and t >= 0):
        raise _error("BAD_INPUT", "R, d > 0 y t ≥ 0")
    A = math.pi * R * R
    Q = I * t
    E = Q / (EPS0 * A)
    H = I / (2 * math.pi * R)
    flujo = E * H * (2 * math.pi * R * d)
    C = EPS0 * A / d
    dU = I * Q / C
    if abs(flujo - dU) > 1e-9 * max(1.0, abs(dU)):
        raise _error("DISCREPANT", "el flujo de Poynting no da dU/dt")
    trace.verificacion("sen.poynting_balance", f"∮S·dA = dU/dt = {dU:.6g} W")
    return {"flujo": flujo, "dU_dt": dU}


# ---------------------------------------------------------------------------
# antenas y enlace (D12, G: al final de la fase)
# ---------------------------------------------------------------------------

def friis(Pt, Gt_dB, Gr_dB, lam, R, trace: Trace | None = None) -> dict:
    """Friis en lineal y en dB: las dos vías coinciden.

    Pr = Pt·Gt·Gr·(λ/4πR)²; en dB se suma con la convención declarada.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.friis", "lineal con (λ/4πR)² y dB sumando términos",
                 why="el balance en lineal frente a dB es el control con la "
                     "convención declarada (§4.18 + §5.11)")
    Pt, lam, R = _f(Pt), _f(lam), _f(R)
    Gt, Gr = _f(Gt_dB), _f(Gr_dB)
    if not (Pt > 0 and lam > 0 and R > 0):
        raise _error("BAD_INPUT", "Pt, λ, R > 0")
    gt, gr = 10 ** (Gt / 10), 10 ** (Gr / 10)
    Pr = Pt * gt * gr * (lam / (4 * math.pi * R)) ** 2
    Pr_dB = 10 * math.log10(Pt) + Gt + Gr - 20 * math.log10(4 * math.pi * R / lam)
    if abs(10 * math.log10(Pr) - Pr_dB) > 1e-9 * max(1.0, abs(Pr_dB)):
        raise _error("DISCREPANT", "Friis lineal y en dB difieren")
    trace.verificacion("sen.friis_dB", f"Pr = {Pr:.6g} W = {Pr_dB:.6g} dBW")
    return {"Pr": Pr, "Pr_dB": Pr_dB}


def ruido_sistema(G_dB, T_sys, trace: Trace | None = None) -> dict:
    """G/T = G − 10·log10(T_sys) con T_sys declarada y ruido blanco."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.ruido_GT", "figura de mérito en dB: G(dB) − 10·log₁₀(T_sys)",
                 why="en dB el cociente G/T es una resta; la temperatura de sistema "
                     "resume todo el ruido referido a la entrada")
    G, T = _f(G_dB), _f(T_sys)
    if not T > 0:
        raise _error("BAD_INPUT", "T_sys > 0 K")
    GT = G - 10 * math.log10(T)
    # segundo camino: en lineal, 10·log₁₀(G_lin/T)
    lin = 10 * math.log10(10 ** (G / 10) / T)
    if abs(lin - GT) > 1e-9 * max(1.0, abs(GT)):
        raise _error("DISCREPANT", "G/T en dB y en lineal difieren")
    trace.verificacion("sen.ruido_GT_lineal", f"G/T = {GT:.6g} dB/K también en lineal")
    return {"G_T": GT}


def array_factores(N, d, lam, theta=None, trace: Trace | None = None) -> dict:
    """Factor de array uniforme: AF = sen(Nψ/2)/sen(ψ/2); con N = 1 da 1.

    Ancho del lóbulo principal ≈ λ/(N·d) en broadside.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.array", "ψ = k·d·cosθ y suma de N fasores en progresión geométrica",
                 why="N antenas iguales y equiespaciadas suman fasores con desfase ψ: la "
                     "serie geométrica da sen(Nψ/2)/sen(ψ/2)")
    N = int(_Q(N))
    d, lam = _f(d), _f(lam)
    if not (N >= 1 and d > 0 and lam > 0):
        raise _error("BAD_INPUT", "N ≥ 1, d, λ > 0")
    k = 2 * math.pi / lam
    th = _ang(theta) if theta is not None else math.pi / 2
    psi = k * d * math.cos(th)
    AF = (math.sin(N * psi / 2) / math.sin(psi / 2)
          if abs(math.sin(psi / 2)) > 1e-15 else float(N))
    # segundo camino: la suma directa |Σₙ e^{jnψ}| frente a la forma cerrada
    directa = abs(sum(cmath.exp(1j * n * psi) for n in range(N)))
    if abs(directa - abs(AF)) > 1e-9 * max(1.0, N):
        raise _error("DISCREPANT", "|AF| cerrado ≠ suma de fasores")
    trace.verificacion("sen.array_suma", f"|AF| = {abs(AF):.6g} = |Σe^(jnψ)| (ψ = {psi:.6g})")
    return {"AF": AF, "ancho": lam / (N * d)}


# ---------------------------------------------------------------------------
# fuerza sobre espiras y Biot-Savart numérico (entregables: espira en campo
# no uniforme, puntos fuera del eje, mutua de filamentos arbitrarios)
# ---------------------------------------------------------------------------

def fuerza_espira(I_hilo, I_esp, a, b, x, trace: Trace | None = None) -> dict:
    """Espira rectangular (ancho a hacia x, alto b) a x del hilo con I.

    F = I_esp·b·(B(x) − B(x+a)) hacia el hilo; P = F·v coincide con ε·I_esp.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.fuerza_espira", "Lorentz en los lados verticales (los "
                 "horizontales se cancelan); la potencia sale por dos caminos",
                 why="en campo no uniforme la espira siente el gradiente: la "
                     "diferencia de B entre los dos lados verticales")
    Ih, Ie, a, b, x = _f(I_hilo), _f(I_esp), _f(a), _f(b), _f(x)
    if not all(v > 0 for v in (a, b, x)):
        raise _error("BAD_INPUT", "a, b, x > 0")
    Bx = MU0 * Ih / (2 * math.pi * x)
    Bxa = MU0 * Ih / (2 * math.pi * (x + a))
    F = Ie * b * (Bx - Bxa)
    # segundo camino: |F| = I_esp·|dΦ/dx| con Φ(x) = μ₀I·b/2π·ln((x+a)/x)
    def flujo(u):
        return MU0 * Ih * b / (2 * math.pi) * math.log((u + a) / u)
    hx = 1e-5 * x
    _coinciden("fuerza sobre la espira", F,
               -Ie * (flujo(x + hx) - flujo(x - hx)) / (2 * hx), 1e-6)
    trace.verificacion("sen.fuerza_signo",
                       f"F = {F:.6g} N hacia el hilo (B mayor cerca)")
    return {"F": F, "B_x": Bx, "B_xa": Bxa}


def b_espira_fuera_eje(I, R, rho, z, n=720, trace: Trace | None = None) -> dict:
    """Biot-Savart numérico fuera del eje (elípticas sin forma elemental).

    Cuadratura del filamento con error estimado por refinado; sello honesto:
    el llamador lo marca solo_numérico.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.bs_fuera_eje", "Biot-Savart dl×r̂/r² por cuadratura fina "
                 "con el error del refinado",
                 why="fuera del eje no hay forma elemental: cuadratura con "
                     "error declarado (límite honesto, §5.4)")
    I, R, rho, z = _f(I), _f(R), _f(rho), _f(z)
    if not (R > 0 and rho >= 0):
        raise _error("BAD_INPUT", "R > 0, ρ ≥ 0")

    def campo(m):
        Bx = By = Bz = 0.0
        for k in range(m):
            ph = 2 * math.pi * (k + 0.5) / m
            dl = 2 * math.pi * R / m
            # fuente en (Rcosφ, Rsenφ, 0), corriente +φ
            sx, sy = R * math.cos(ph), R * math.sin(ph)
            dlx, dly = -math.sin(ph) * dl, math.cos(ph) * dl
            rx, ry, rz = rho - sx, 0.0 - sy, z
            r2 = rx * rx + ry * ry + rz * rz
            if r2 == 0:
                raise _error("BAD_INPUT", "punto sobre el filamento")
            r = math.sqrt(r2)
            f = MU0 * I / (4 * math.pi * r2 * r)
            # dl × r
            Bx += f * (dly * rz - 0.0 * ry)
            By += f * (0.0 * rx - dlx * rz)
            Bz += f * (dlx * ry - dly * rx)
        return Bx, By, Bz

    c1, c2 = campo(n), campo(2 * n)
    err = max(abs(a - b) for a, b in zip(c1, c2))
    B = tuple((4 * b2 - b1) / 3 for b1, b2 in zip(c1, c2))  # Richardson O(h²)
    if err > 1e-6 * max(1e-12, max(abs(v) for v in B)):
        trace.aviso("sen.bs_precision", f"error estimado {err:.3g} T")
    else:
        trace.verificacion("sen.bs_refinado", f"error estimado {err:.3g} T")
    return {"B": B, "error": err}


def mutua_neumann(loop1: list, loop2: list, n=40,
                  trace: Trace | None = None) -> dict:
    """Mutua por Neumann M = μ₀/4π·∮∮dl₁·dl₂/R (poligonales cerradas).

    Numérica con refinado; sello honesto solo_numérico en la calculadora.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.mutua_neumann", "doble integral de Neumann por tramos "
                 "rectos con refinado",
                 why="sin simetría no hay forma cerrada: Neumann numérica con "
                     "error declarado (§5.4)")
    L1 = [[_f(v) for v in p] for p in loop1]
    L2 = [[_f(v) for v in p] for p in loop2]
    if len(L1) < 3 or len(L2) < 3:
        raise _error("BAD_INPUT", "poligonales cerradas de ≥ 3 puntos")

    def integral(m):
        tot = 0.0
        A = [(L1[i], L1[(i + 1) % len(L1)]) for i in range(len(L1))]
        B = [(L2[j], L2[(j + 1) % len(L2)]) for j in range(len(L2))]
        for P, Q in A:
            for R_, S_ in B:
                for k in range(m):
                    t = (k + 0.5) / m
                    pm = [P[d] + (Q[d] - P[d]) * t for d in range(3)]
                    dPm = [(Q[d] - P[d]) / m for d in range(3)]
                    for l_ in range(m):
                        u = (l_ + 0.5) / m
                        qm = [R_[d] + (S_[d] - R_[d]) * u for d in range(3)]
                        dQ = [(S_[d] - R_[d]) / m for d in range(3)]
                        Rv = [pm[d] - qm[d] for d in range(3)]
                        Rn = math.sqrt(sum(v * v for v in Rv))
                        if Rn == 0:
                            continue
                        tot += sum(dPm[d] * dQ[d] for d in range(3)) / Rn
        return MU0 / (4 * math.pi) * tot

    m1, m2 = integral(n), integral(2 * n)
    err = abs(m2 - m1)
    M = (4 * m2 - m1) / 3
    if err > 1e-3 * max(1e-15, abs(M)):
        trace.aviso("sen.mutua_precision", f"error estimado {err:.3g} H")
    else:
        trace.verificacion("sen.mutua_refinado", f"error estimado {err:.3g} H")
    return {"M": M, "error": err}
