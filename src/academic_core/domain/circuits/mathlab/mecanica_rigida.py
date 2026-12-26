# SPDX-License-Identifier: MIT
"""Peralte, pendulo conico, choques, inercia y rodadura, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: peralte, pendulo_conico, deslice_esfera, choque_1d, centro_masas, inercia, steiner, rodadura.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.fisica_base import _Q, _coinciden, _error, _f
from academic_core.domain.circuits.mathlab.trace import Trace

G_TIERRA = 9.81


def peralte(R, v=None, theta=None, trace: Trace | None = None) -> dict:
    """Peralte sin rozamiento: tanθ = v²/gR; N = mg/cosθ. Se da v o θ."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.peralte", "N·senθ = mv²/R con N·cosθ = mg: se elimina N",
                 why="sin rozamiento solo N y el peso mandan: dos ecuaciones "
                     "para la condición de no deslizar")
    R = _f(R)
    if not R > 0:
        raise _error("BAD_INPUT", "R > 0")
    if (v is None) == (theta is None):
        raise _error("BAD_INPUT", "da v o θ (uno de los dos)")
    if v is not None:
        v = _f(v)
        th = math.atan(v * v / (G_TIERRA * R))
    else:
        th = _f(theta)
        if not 0 <= th < math.pi / 2:
            raise _error("BAD_INPUT", "θ en radianes con 0 ≤ θ < π/2")
    N_por_m = G_TIERRA / math.cos(th)
    v_calc = math.sqrt(G_TIERRA * R * math.tan(th)) if v is None else v
    # segundo camino: N·senθ = v²/R (centrípeta) con N·cosθ = g (vertical)
    _coinciden("centrípeta del peralte", N_por_m * math.sin(th), v_calc ** 2 / R)
    trace.verificacion("sen.peralte_unidades",
                       f"tanθ = {math.tan(th):.6g} = v²/gR")
    return {"theta": th, "v": v_calc, "N_por_m": N_por_m}


def pendulo_conico(L, omega=None, theta=None, trace: Trace | None = None) -> dict:
    """Péndulo cónico: T·cosθ = mg, T·senθ = mω²L·senθ ⇒ cosθ = g/ω²L.

    Con θ dado: ω = √(g/Lcosθ) y T = mg/cosθ. Si ω²L ≤ g cuelga vertical.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cono", "vertical: T; horizontal: centrípeta con r = L·senθ",
                 why="el cono es una sola frecuencia con dos proyecciones: al "
                     "dividirlas cae T y queda el ángulo")
    L = _f(L)
    if not L > 0:
        raise _error("BAD_INPUT", "L > 0")
    if (omega is None) == (theta is not None):
        pass
    if omega is not None and theta is not None:
        raise _error("BAD_INPUT", "da ω o θ (uno de los dos)")
    if omega is None and theta is None:
        raise _error("BAD_INPUT", "da ω o θ (uno de los dos)")
    if omega is not None:
        w = _f(omega)
        if w * w * L <= G_TIERRA:
            trace.verificacion("sen.cono_cuelga",
                               f"ω²L = {w*w*L:.4g} ≤ g: cuelga vertical")
            return {"theta": 0.0, "omega": w, "T_por_m": G_TIERRA}
        th = math.acos(G_TIERRA / (w * w * L))
    else:
        th = _f(theta)
        if not 0 < th < math.pi / 2:
            raise _error("BAD_INPUT", "θ en radianes con 0 < θ < π/2")
        w = math.sqrt(G_TIERRA / (L * math.cos(th)))
    T = G_TIERRA / math.cos(th)
    # segundo camino: proyecciones de la 2.ª ley, vertical y radial (r = L·senθ)
    _coinciden("vertical T·cosθ = g", T * math.cos(th), G_TIERRA)
    _coinciden("radial T·senθ = ω²L·senθ", T * math.sin(th), w * w * L * math.sin(th))
    trace.verificacion("sen.cono_proyecciones",
                       f"T·cosθ = g y T·senθ = ω²L·senθ con θ = {th:.6g}")
    return {"theta": th, "omega": w, "T_por_m": T}


def deslice_esfera(R, v0=0.0, trace: Trace | None = None) -> dict:
    """Deslizamiento sin rozamiento desde lo alto de una esfera (talud ideal).

    θ desde la vertical: N = 0 en cosθ_c = 2/3 + v₀²/3gR (con v₀ = 0: 48,2°).
    Convención declarada: θ desde arriba; con φ desde la horizontal,
    senφ_c = 2/3 + v₀²/3gR (misma fórmula).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.talud", "energía (v² = v₀² + 2gR(1−cosθ)) y normal nula",
                 why="la energía da v(θ) y la 2.ª ley radial el despegue: "
                     "N = 0 es la condición (§4.19, ejercicios)")
    R, v0 = _f(R), _f(v0)
    if not R > 0:
        raise _error("BAD_INPUT", "R > 0")
    c = 2 / 3 + v0 * v0 / (3 * G_TIERRA * R)
    trace.hipotesis("sen.talud_angulo",
                    "θ desde la vertical (φ = 90°−θ desde la horizontal)",
                    "cumple (convención declarada)")
    if c >= 1:
        trace.verificacion("sen.talud_no_despega",
                           f"cosθ_c = {c:.4g} ≥ 1: con esta v₀ no despega")
        return {"despega": False, "theta_c": None}
    th = math.acos(c)
    # segundo camino: en θ_c, N = 0 ⇔ g·cosθ = v²/R con v² de la energía
    v2 = v0 * v0 + 2 * G_TIERRA * R * (1 - math.cos(th))
    _coinciden("despegue N = 0", G_TIERRA * math.cos(th), v2 / R)
    trace.verificacion("sen.talud_energia", f"θ_c = {th * 180 / math.pi:.4g}°")
    return {"despega": True, "theta_c": th,
            "sen_phi_c": c}


def choque_1d(m1, v1, m2, v2=0.0, e=1.0, trace: Trace | None = None) -> dict:
    """Choque frontal con restitución e: momento siempre, energía si e = 1."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.choque", "momento + (v₂′−v₁′) = e·(v₁−v₂): sistema 2×2",
                 why="dos leyes para dos incógnitas; con e = 1 la segunda es "
                     "la energía (§4.19, ejercicios)")
    m1, v1, m2, v2, e = _f(m1), _f(v1), _f(m2), _f(v2), _f(e)
    if not (m1 > 0 and m2 > 0 and 0 <= e <= 1):
        raise _error("BAD_INPUT", "m > 0 y 0 ≤ e ≤ 1")
    v1p = ((m1 - e * m2) * v1 + (1 + e) * m2 * v2) / (m1 + m2)
    v2p = ((m2 - e * m1) * v2 + (1 + e) * m1 * v1) / (m1 + m2)
    if abs(m1 * v1p + m2 * v2p - (m1 * v1 + m2 * v2)) > 1e-9 * (abs(m1 * v1) + 1):
        raise _error("DISCREPANT", "el momento no se conserva")
    dE = (m1 * v1p ** 2 + m2 * v2p ** 2) / 2 - (m1 * v1 ** 2 + m2 * v2 ** 2) / 2
    trace.verificacion("sen.choque_momento", f"ΔEk = {dE:.6g} J (0 si e = 1)")
    return {"v1p": v1p, "v2p": v2p, "dE": dE}


def centro_masas(puntos: list, trace: Trace | None = None) -> dict:
    """CM de masas puntuales [(m, x, y)] exacto en ℚ si los datos lo son."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.cm", "promedio ponderado por la masa, coordenada a coordenada",
                 why="definición de centro de masas: lineal y exacta en ℚ")
    M = sum((_Q(p[0]) for p in puntos), Fraction(0))
    if M <= 0:
        raise _error("BAD_INPUT", "masa total positiva")
    X = sum((_Q(p[0]) * _Q(p[1]) for p in puntos), Fraction(0)) / M
    Y = sum((_Q(p[0]) * _Q(p[2]) for p in puntos), Fraction(0)) / M
    # segundo camino (exacto): los momentos respecto al CM se anulan
    if sum(_Q(p[0]) * (_Q(p[1]) - X) for p in puntos) != 0 or \
            sum(_Q(p[0]) * (_Q(p[2]) - Y) for p in puntos) != 0:
        raise _error("DISCREPANT", "Σmᵢ(rᵢ − r_CM) ≠ 0")
    trace.verificacion("sen.cm_pesos", f"M = {M}, CM = ({X}, {Y})")
    return {"M": M, "X": X, "Y": Y}


INERCIAS = {"varilla_cm": "ML²/12", "varilla_extremo": "ML²/3",
            "disco": "MR²/2", "aro": "MR²", "esfera": "2MR²/5",
            "cascaron": "2MR²/3"}


def inercia(figura: str, m, d, trace: Trace | None = None) -> dict:
    """Momento de inercia de sólidos estándar + Steiner aparte.

    varilla_cm, varilla_extremo, disco, aro, esfera, cascaron (d = L o R).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.inercia", "tabla de sólidos estándar (valores exactos)",
                 why="los exámenes usan media docena de sólidos: la tabla con "
                     "Steiner los cubre todos")
    m, d = _f(m), _f(d)
    if not (m > 0 and d > 0):
        raise _error("BAD_INPUT", "m, d > 0")
    figura = {"varilla": "varilla_cm", "varilla por el extremo": "varilla_extremo", "varilla por el centro": "varilla_cm", "cilindro": "disco", "anillo": "aro", "cascarón": "cascaron"}.get(figura, figura)
    coef = {"varilla_cm": 1 / 12, "varilla_extremo": 1 / 3, "disco": 1 / 2,
            "aro": 1.0, "esfera": 2 / 5, "cascaron": 2 / 3}.get(figura)
    if coef is None:
        raise _error("BAD_INPUT", f"sólido: {', '.join(sorted(INERCIAS))}")
    I = coef * m * d * d
    # segundo camino: ∫r²·dm por cuadratura con la distribución de masa de cada sólido
    from academic_core.domain.circuits.mathlab.calculo_extra import _simpson
    dm = {
        "varilla_cm": (lambda x: x * x * m / d, -d / 2, d / 2),
        "varilla_extremo": (lambda x: x * x * m / d, 0.0, d),
        "disco": (lambda r: r * r * m / (math.pi * d * d) * 2 * math.pi * r, 0.0, d),
        # esfera: discos de radio √(d²−z²), cada uno con I = ½·dm·ρ²
        "esfera": (lambda z: 0.5 * (d * d - z * z) * m / (4 / 3 * math.pi * d ** 3)
                   * math.pi * (d * d - z * z), -d, d),
        # cascarón: anillos de radio d·senθ y masa m/2·senθ dθ
        "cascaron": (lambda t: (d * math.sin(t)) ** 2 * m / 2 * math.sin(t), 0.0, math.pi),
        "aro": (lambda t: d * d * m / (2 * math.pi), 0.0, 2 * math.pi),
    }[figura]
    _coinciden(f"I de {figura}", I, _simpson(dm[0], dm[1], dm[2], 400), 1e-8)
    trace.verificacion("sen.inercia_tabla",
                       f"I = {INERCIAS[figura]} = {I:.6g} kg·m²")
    return {"I": I, "formula": INERCIAS[figura]}


def steiner(I_cm, m, d, trace: Trace | None = None) -> dict:
    """I = I_cm + Md² (ejes paralelos)."""
    trace = trace if trace is not None else Trace()
    I, m, d = _f(I_cm), _f(m), _f(d)
    if not (I >= 0 and m > 0):
        raise _error("BAD_INPUT", "I_cm ≥ 0 y m > 0")
    out = I + m * d * d
    trace.verificacion("sen.steiner", f"I = {out:.6g} kg·m²")
    return {"I": out}


def rodadura(I_cm, m, R, h, trace: Trace | None = None) -> dict:
    """Rodadura sin deslizar tras caer h: v = √(2gh/(1+I/mR²)).

    Sin otra fuerza horizontal, el rozamiento estático no trabaja (Fr = 0
    en el llano); en plano inclinado μ ≥ tanθ/(1+mR²/I) para no deslizar.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.rodadura", "energía con rotación: Ek = ½mv² + ½Iω², ω = v/R",
                 why="rodar sin deslizar liga v y ω: la energía cae entera en "
                     "traslación más rotación")
    I, m, R, h = _f(I_cm), _f(m), _f(R), _f(h)
    if not all(v > 0 for v in (m, R, h)) or not I >= 0:
        raise _error("BAD_INPUT", "m, R, h > 0 e I ≥ 0")
    v = math.sqrt(2 * G_TIERRA * h / (1 + I / (m * R * R)))
    # segundo camino: energía, mgh = ½mv² + ½I(v/R)²
    _coinciden("energía en la rodadura", m * G_TIERRA * h,
               0.5 * m * v * v + 0.5 * I * (v / R) ** 2)
    trace.verificacion("sen.rodadura_energia",
                       f"½mv²(1+I/mR²) = mgh con v = {v:.6g} m/s")
    return {"v": v}
