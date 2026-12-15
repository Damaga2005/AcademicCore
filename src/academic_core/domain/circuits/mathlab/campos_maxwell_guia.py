# SPDX-License-Identifier: MIT
"""Maxwell plano y guias de onda, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_maxwell_guia.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: maxwell_plana, corte_guia, maxwell_guia, completar_By.
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_parser,
    mvexpr_presentacion,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab.campos_base import (
    _Q,
    C0,
    EPS0,
    MU0,
    _error,
    _f,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def maxwell_plana(E0, B0, k, omega, trace: Trace | None = None) -> dict:
    """Comprueba (E, B) sin fuentes: c = ω/k y E₀/B₀ = c.

    E0, B0 amplitudes; k > 0, ω > 0. Sin fuentes y sin campos estáticos.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.maxwell_plana",
                 "sustituir la candidata en ω = kc y E₀ = cB₀ con c = 1/√(μ₀ε₀)",
                 why="verificar por sustitución, no resolver: la onda plana "
                     "cumple Maxwell con dos cocientes (§4.18, fila 5)")
    E0, B0, k, w = _f(E0), _f(B0), _f(k), _f(omega)
    if not (k > 0 and w > 0 and E0 != 0 and B0 != 0):
        raise _error("BAD_INPUT", "k, ω > 0 y amplitudes no nulas")
    trace.hipotesis("sen.maxwell_fuentes", "medio sin fuentes ni campos estáticos",
                    "cumple (la entrada lo declara)")
    c_med = w / k
    c_teo = 1 / math.sqrt(MU0 * EPS0)
    if abs(c_med - c_teo) > 1e-3 * c_teo:
        raise _error("DISCREPANT", f"ω/k = {c_med:.6g} ≠ c: no es solución de Maxwell en vacío")
    if abs(E0 / B0 - c_teo) > 1e-3 * c_teo:
        raise _error("DISCREPANT", f"E₀/B₀ = {E0 / B0:.6g} ≠ c: no es solución de Maxwell en vacío")
    trace.verificacion("sen.maxwell_c", f"ω/k = {c_med:.6g} y E₀/B₀ = {E0 / B0:.6g} coinciden con "
                                        f"c = 1/√(μ₀ε₀) = {c_teo:.6g} m/s (±0,1 %)")
    return {"c": c_teo, "omega_k": c_med, "E_B": E0 / B0}


def corte_guia(a, modo=1, trace: Trace | None = None) -> dict:
    """Frecuencia de corte del modo TE_n de la guía de anchura a (2026-12-07).

    De la dispersión β² = (ω/c)² − (nπ/a)², el modo n propaga (β real) si y solo si
    ω > ω_n = nπc/a; la frecuencia mínima que propaga es la del modo 1. ``a``
    puede ser simbólica (una letra, se supone a > 0) o un número; c es la
    velocidad de la luz (símbolo ``c``; con a numérico también su valor).
    Segundo camino: β²(ω_n) = 0 y cambio de signo alrededor de ω_n evaluando la
    dispersión con c = 299792458 m/s y varios a.
    """
    trace = trace if trace is not None else Trace()
    n = int(modo)
    if n < 1:
        raise _error("BAD_INPUT", "modo n ≥ 1")
    texto_a = str(a).strip()
    try:
        expr_a = mvexpr_parser.parse(texto_a)
    except Exception as exc:  # noqa: BLE001 - lo que no se lee se rechaza
        raise _error("BAD_INPUT", f"a no se lee: {exc}") from None
    libres = mvexpr_walk.variables(expr_a)
    if libres - {texto_a} or (libres and not isinstance(expr_a, expresiones_ast.Sym)):
        raise _error("BAD_INPUT", "a tiene que ser un número o una sola letra")
    if libres and texto_a in ("c", "pi", "e"):
        raise _error("BAD_INPUT", "la anchura no puede llamarse c, pi ni e")
    if not libres and not _f(texto_a) > 0:
        raise _error("BAD_INPUT", "a > 0")
    den = texto_a if libres else str(Fraction(texto_a))
    den = den if libres or "/" not in den else f"({den})"
    pref = "" if n == 1 else f"{n}*"
    medio = Fraction(n, 2)
    if libres:
        omega = mvexpr_parser.parse(f"{pref}pi*c/{den}")
        frec = mvexpr_parser.parse(f"c/(2*{den})" if medio == Fraction(1, 2) else
                        (("" if medio == 1 else f"{medio}*") + f"c/{den}" if medio.denominator == 1
                         else f"{n}*c/(2*{den})"))
    else:
        # anchura numérica: coeficientes exactos nπ/a y n/(2a)
        q = Fraction(texto_a)
        kw, kf = Fraction(n) / q, medio / q
        omega = mvexpr_parser.parse(("" if kw == 1 else f"{kw}*") + "pi*c")
        frec = mvexpr_parser.parse(("" if kf == 1 else f"{kf}*") + "c")
    trace.metodo("sen.guia_corte_simbolico",
                 "β² = (ω/c)² − (nπ/a)² ≥ 0 ⇔ ω ≥ nπc/a",
                 why="el modo propaga si el número de onda axial es real")
    if libres:
        trace.hipotesis("sen.guia_a_positiva", f"{texto_a} > 0", "anchura de la guía")
    # segundo camino numérico
    for av in ((0.01, 0.3, 2.5) if libres else (_f(texto_a),)):
        wc = mvexpr_evaluacion_especiales.valor_real(omega, {"c": C0, **({texto_a: av} if libres else {})})
        kc = n * math.pi / av
        b2 = lambda w: (w / C0) ** 2 - kc ** 2
        if abs(b2(wc)) > 1e-9 * kc ** 2 or not (b2(wc * 0.999) < 0 < b2(wc * 1.001)):
            raise _error("DISCREPANT", f"ω_corte no anula la dispersión con a = {av}")
    trace.verificacion("sen.guia_corte_ok",
                       "β²(ω_c) = 0 y β² cambia de signo en ω_c (c = 299792458 m/s)")
    return {"omega_corte": mvexpr_presentacion.text(omega), "f_corte": mvexpr_presentacion.text(frec), "modo": n,
            "hipotesis": f"{texto_a} > 0" if libres else None,
            "omega_corte_valor": None if libres else mvexpr_evaluacion_especiales.valor_real(omega, {"c": C0})}


def maxwell_guia(E0, a, omega, trace: Trace | None = None) -> dict:
    """Modo TE E = E₀·sen(πx/a)·cos(ωt−βz)·ŷ: β, H, potencia y energía.

    Dispersión β² + (π/a)² = (ω/c)². Si ω > πc/a propaga (β real); si
    ω ≤ πc/a el modo es evanescente: β = iα con α = √((πc/a)²−ω²)/c ≥ 0,
    campo ∝ e^(−αz) y ⟨Sz⟩ = 0 (no transporta potencia media en z).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.maxwell_guia",
                 "sustituir en ∇²E = μ₀ε₀∂²E/∂t² da la dispersión; H sale de "
                 "Faraday y la potencia de Poynting promediado",
                 why="el modo guiado se verifica por sustitución en la "
                     "ecuación de onda y en las cuatro Maxwell (§4.18)")
    E0, a, w = _f(E0), _f(a), _f(omega)
    if not (a > 0 and w > 0):
        raise _error("BAD_INPUT", "a, ω > 0")
    kc = math.pi / a
    k0_2 = (w / C0) ** 2
    beta2 = k0_2 - kc ** 2
    # Borde ω = ωc: tolerancia para que el redondeo en coma flotante no saque
    # el caso exacto del régimen evanescente (donde α = 0 y β = 0).
    borde = 1e-12 * max(k0_2, kc ** 2, 1.0)
    if beta2 <= borde:
        # Modo evanescente: β² = −α² < 0, β = iα con α ≥ 0. Con el fasor
        # decreciente E = E₀sen(πx/a)e^{+iβz}e^{−iωt} ŷ el campo va como e^{−αz};
        # E ∝ cos(ωt) y H ∝ sen(ωt) están en cuadratura ⇒ ⟨Sz⟩ = −⟨Ey·Hx⟩ = 0.
        alpha = math.sqrt(max(0.0, kc ** 2 - k0_2))
        beta = 1j * alpha
        Hx_amp = -alpha * E0 / (MU0 * w)
        Hz_amp = -E0 * kc / (MU0 * w)
        Sz_prom = 0.0
        P = 0.0
        L = math.inf if alpha == 0.0 else 1.0 / alpha
        trace.aviso("sen.guia_corte",
                    f"ω = {w:.4g} ≤ πc/a = {C0 * kc:.4g}: modo evanescente "
                    f"(β = iα, α = {alpha:.6g} rad/m)")
        # control 1 (exacto): la identidad de dispersión sobrevive al corte
        dispersion = beta ** 2 + kc ** 2
        if abs(dispersion - k0_2) > borde:
            raise _error("DISCREPANT", f"β² + kc² = {dispersion} ≠ (ω/c)² = {k0_2}")
        # control 2 (numérico): Helmholtz en el fasor decreciente ψ = sen(kcx)e^{−αz}
        x0 = a / 3
        z0 = 0.29 / alpha if alpha > 0.0 else 0.29 * a
        ex = a * 1e-5
        ez = 1e-5 / alpha if alpha > 0.0 else a * 1e-5
        psi = lambda x, z: E0 * math.sin(kc * x) * math.exp(-alpha * z)
        d2x = (psi(x0 + ex, z0) - 2 * psi(x0, z0) + psi(x0 - ex, z0)) / ex ** 2
        d2z = (psi(x0, z0 + ez) - 2 * psi(x0, z0) + psi(x0, z0 - ez)) / ez ** 2
        res = d2x + d2z + k0_2 * psi(x0, z0)
        if abs(res) > 1e-3 * abs(psi(x0, z0)) * (kc ** 2 + alpha ** 2):
            raise _error("DISCREPANT", "el modo evanescente no cumple Helmholtz")
        # control 3: ⟨Sz⟩ = −⟨Ey·Hx⟩ = 0 por cuadratura en un período
        n = 512
        media = sum(-(E0 * math.sin(kc * x0) * math.exp(-alpha * z0)
                      * math.cos(2 * math.pi * i / n))
                    * (Hx_amp * math.sin(kc * x0) * math.exp(-alpha * z0)
                       * math.sin(2 * math.pi * i / n)) for i in range(n)) / n
        if abs(media) > 1e-12 * (1.0 + abs(E0 * Hx_amp)):
            raise _error("DISCREPANT", f"⟨Sz⟩ = {media} ≠ 0 en el modo evanescente")
        trace.verificacion("sen.guia_dispersion",
                           f"β = iα con α = {alpha:.6g} rad/m: β² + kc² = (ω/c)²; "
                           f"longitud de decaimiento 1/α = {L:.6g} m")
        trace.aviso("sen.guia_sin_potencia",
                    "modo evanescente: campo ∝ e^(−αz), ⟨Sz⟩ = 0, "
                    "no transporta potencia media a lo largo de z")
        return {"beta": beta, "Hx_amp": Hx_amp, "Hz_amp": Hz_amp, "P": P,
                "alpha": alpha, "L_decay": L, "Sz_prom": Sz_prom,
                "modo": "evanescente", "omega_c": C0 * kc, "en_corte": alpha == 0.0}
    beta = math.sqrt(beta2)
    # H de Faraday: Hx = −βE₀sen(πx/a)cos(ωt−βz)/μω, Hz = −E₀(π/a)cos(πx/a)sen(ωt−βz)/μω
    Hx_amp = -beta * E0 / (MU0 * w)
    Hz_amp = -E0 * kc / (MU0 * w)
    # ⟨Sz⟩ = −⟨Ey·Hx⟩ = E₀²β·sen²(πx/a)/2μω; P por unidad de altura: E₀²βa/4μω
    P = E0 ** 2 * beta * a / (4 * MU0 * w)
    # control 1 (exacto): ∇·B = 0 con las derivadas analíticas en un punto
    x0, t0, z0 = a / 3, 0.13, 0.29
    fase = w * t0 - beta * z0
    dBx = -beta * E0 * kc * math.cos(math.pi * x0 / a) * math.cos(fase) / w
    dBz = E0 * kc * beta * math.cos(math.pi * x0 / a) * math.cos(fase) / w
    if abs(dBx + dBz) > 1e-9 * max(1.0, abs(dBx)):
        raise _error("DISCREPANT", "∇·B ≠ 0 en el modo")
    # control 2 (numérico): Helmholtz (∂²x + ∂²z)Ê + (ω/c)²Ê = 0 en el fasor,
    # con pasos a la escala de a y de 1/β (sin tiempos de GHz)
    Ehat = lambda x, z: E0 * math.sin(math.pi * x / a) * cmath.exp(-1j * beta * z)
    ex, ez = a * 1e-5, 1e-5 / beta
    d2x = (Ehat(x0 + ex, z0) - 2 * Ehat(x0, z0) + Ehat(x0 - ex, z0)) / ex ** 2
    d2z = (Ehat(x0, z0 + ez) - 2 * Ehat(x0, z0) + Ehat(x0, z0 - ez)) / ez ** 2
    res = d2x + d2z + (w / C0) ** 2 * Ehat(x0, z0)
    if abs(res) > 1e-3 * abs(Ehat(x0, z0)) * (kc ** 2 + beta ** 2):
        raise _error("DISCREPANT", "el modo no cumple Helmholtz")
    # control 3: potencia por cuadratura frente a la fórmula
    n = 2000
    Pnum = sum(E0 ** 2 * beta * math.sin(math.pi * (k + 0.5) / n) ** 2
               / (2 * MU0 * w) for k in range(n)) * a / n
    if abs(Pnum - P) > 1e-6 * P:
        raise _error("DISCREPANT", "la potencia no coincide por cuadratura")
    trace.verificacion("sen.guia_faraday",
                       f"β = {beta:.6g} rad/m; P = {P:.6g} W/m")
    return {"beta": beta, "Hx_amp": Hx_amp, "Hz_amp": Hz_amp, "P": P}


def completar_By(Bx_coefs: list, trace: Trace | None = None) -> dict:
    """Completa B con ∇·B = 0: By = −∫(∂Bx/∂x)dy (constante cero sin campos
    estáticos, hipótesis explícita). Bx = Σ c·x^i·y^j como [[i, j, c]]."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.completar",
                 "integrar ∂By/∂y = −∂Bx/∂x término a término con función de "
                 "integración cero",
                 why="∇·B = 0 fija By salvo una función de x; sin campos "
                     "estáticos esa función es cero y se dice (§4.18)")
    trace.hipotesis("sen.completar_estatica",
                    "constante de integración cero: sin campos estáticos", "cumple")
    By = []
    for i, j, c in Bx_coefs:
        i, c = int(i), _Q(c)
        j = int(j)
        if i > 0:
            By.append([i - 1, j + 1, -i * c / (j + 1)])
    # comprobación: ∂Bx/∂x + ∂By/∂y = 0 término a término
    for i, j, c in Bx_coefs:
        i, c = int(i), _Q(c)
        j = int(j)
        if i > 0 and [i - 1, j + 1, -i * c / (j + 1)] not in By:
            raise _error("DISCREPANT", "la completada no anula la divergencia")
    trace.verificacion("sen.completar_div", "∇·B = 0 término a término")
    return {"By": By}
