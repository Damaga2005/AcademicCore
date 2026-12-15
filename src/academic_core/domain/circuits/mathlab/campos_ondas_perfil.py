# SPDX-License-Identifier: MIT
"""Perfil de onda y campo magnetico, en el bloque escindido de ``campos.py``.

Spec: MATH_LAB ML-16 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``campos_ondas_perfil.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: perfil_onda, e_anillo, e_disco, b_espira, b_coaxial, b_hilo, b_poligono.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import polarizacion as PO
from academic_core.domain.circuits.mathlab.campos_base import (
    _Q,
    EPS0,
    K0,
    MU0,
    _coinciden,
    _error,
    _f,
    _simpson,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def perfil_onda(tipo: str, E0, alpha, beta, sensores: list,
                trace: Trace | None = None) -> dict:
    """Perfil f(t − k̂·r/v) gaussiano o sech²: dirección, v, energía por área
    y trazas en sensores con retardos."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.perfil",
                 "reconocer f(t − k̂·r/v); verificar por sustitución en la "
                 "ecuación de onda; energía por ∫S·dt; picos por sensor",
                 why="nunca se «resuelve» la EDP: el perfil candidato se "
                     "sustituye y se mide (§4.18, fila 6)")
    E0 = _f(E0)
    alpha, beta = _f(alpha), _f(beta)
    if beta == 0:
        raise _error("BAD_INPUT", "β = 0: el perfil no viaja")
    v = beta / alpha
    trace.hipotesis("sen.perfil_medio", "medio homogéneo sin dispersión", "cumple")
    if tipo == "gauss":
        g = lambda u: math.exp(-u * u)
        energia = E0 ** 2 / (2 * PO.ETA0) * math.sqrt(math.pi / 2) / abs(beta)
    elif tipo == "sech2":
        g = lambda u: 1 / math.cosh(u) ** 2
        energia = E0 ** 2 / (2 * PO.ETA0) * 2 / abs(beta)
    else:
        raise _error("BAD_INPUT", "perfil gauss o sech2")
    # sustitución numérica en ∂²E/∂t² = c²∂²E/∂x² (aquí v²: el medio es el dado)
    x0, t0, e = 0.7, 1.1, 1e-5
    E = lambda x, t: E0 * g(alpha * x - beta * t)
    dtt = (E(x0, t0 + e) - 2 * E(x0, t0) + E(x0, t0 - e)) / e ** 2
    dxx = (E(x0 + e, t0) - 2 * E(x0, t0) + E(x0 - e, t0)) / e ** 2
    if abs(dtt - v * v * dxx) > 1e-3 * max(1.0, abs(dtt)):
        raise _error("DISCREPANT", "el perfil no cumple la ecuación de onda")
    direccion = "+x" if v > 0 else "−x"
    trazas = [{"x": float(_Q(s)), "t_pico": float(_Q(s)) / v} for s in sensores]
    # energía por Simpson del área
    a, b, n = -8 / abs(beta), 8 / abs(beta), 4000
    h = (b - a) / n
    num = sum((E0 * g(-beta * (a + (k + 0.5) * h))) ** 2 / (2 * PO.ETA0)
              for k in range(n)) * h
    if abs(num - energia) > 1e-3 * max(1.0, abs(energia)):
        raise _error("DISCREPANT", "la energía por área no coincide")
    trace.verificacion("sen.perfil_sustitucion",
                       f"v = {v:.6g} m/s hacia {direccion}; E_por_área = {energia:.6g} J/m²")
    return {"v": v, "direccion": direccion, "energia": energia, "trazas": trazas}


# ---------------------------------------------------------------------------
# Coulomb, Biot-Savart, Ampère (§4.18 + D12, fila 7)
# ---------------------------------------------------------------------------

def e_anillo(Q, R, z, trace: Trace | None = None) -> dict:
    """E en el eje de un anillo: kQz/(R²+z²)^{3/2} (simetría anula el resto)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.coulomb_anillo", "parametrizar la fuente e integrar por "
                 "componentes: la simetría anula las transversales",
                 why="el procedimiento de §4.18 para distribuciones acotadas")
    Q, R, z = _f(Q), _f(R), _f(z)
    if not R > 0:
        raise _error("BAD_INPUT", "radio no positivo")
    E = K0 * Q * z / (R * R + z * z) ** 1.5
    if abs(z) > 10 * R and abs(E - K0 * Q / z ** 2) > 1e-3 * abs(E):
        raise _error("DISCREPANT", "lejos no parece carga puntual")
    trace.verificacion("sen.coulomb_limite", f"E = {E:.6g} V/m (→ kQ/z² lejos)")
    return {"E": E}


def e_disco(sigma, R, z, trace: Trace | None = None) -> dict:
    """E en el eje de un disco: σ/2ε₀·(1 − z/√(R²+z²))·signo(z)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.coulomb_disco", "anillos concéntricos integrados en r",
                 why="el disco es una suma de anillos: la misma integral con "
                     "otro peso radial")
    s, R, z = _f(sigma), _f(R), _f(z)
    if not R > 0:
        raise _error("BAD_INPUT", "radio no positivo")
    E = s / (2 * EPS0) * (1 - abs(z) / math.sqrt(R * R + z * z)) * (1 if z >= 0 else -1)
    if R > 10 * abs(z) and z != 0 and abs(abs(E) - abs(s) / (2 * EPS0)) > 2e-3 * abs(E):
        raise _error("DISCREPANT", "cerca no parece plano infinito")
    trace.verificacion("sen.coulomb_disco_limite", f"E = {E:.6g} V/m")
    return {"E": E}


def b_espira(I, R, z=0.0, trace: Trace | None = None) -> dict:
    """B en el eje de una espira: μ₀IR²/2(R²+z²)^{3/2}."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.bs_espira", "Biot-Savart con dl×r̂: solo sobrevive el eje",
                 why="la simetría de la espira deja una sola componente (§4.18)")
    I, R, z = _f(I), _f(R), _f(z)
    if not R > 0:
        raise _error("BAD_INPUT", "radio no positivo")
    B = MU0 * I * R * R / (2 * (R * R + z * z) ** 1.5)
    if abs(z) > 10 * R:
        m = I * math.pi * R * R
        if abs(B - MU0 * m / (2 * math.pi * abs(z) ** 3)) > 1e-3 * abs(B):
            raise _error("DISCREPANT", "lejos no parece dipolo")
    trace.verificacion("sen.bs_dipolo", f"B = {B:.6g} T (→ dipolo lejos)")
    return {"B": B}


def b_coaxial(I, a, b, r, central="hilo", c=None, trace: Trace | None = None) -> dict:
    """Coaxial con retorno por el tubo: corriente encerrada parcial.

    Hilo +I (fino o macizo de radio a); tubo con −I uniforme entre b y c
    (si se da c; si no, el tubo va de a a b). Fuera de todo, B = 0.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.bs_coaxial", "Ampère con la corriente encerrada a cada radio",
                 why="el retorno reparte −I en el tubo: lo encerrado depende "
                     "de r y fuera se cancela todo (§4.18)")
    I, a, b, r = _f(I), _f(a), _f(b), _f(r)
    if not (0 < a < b and r > 0):
        raise _error("BAD_INPUT", "0 < a < b y r > 0")
    if central not in ("hilo", "macizo"):
        raise _error("BAD_INPUT", "central hilo o macizo")
    t0, t1 = (b, _f(c)) if c is not None else (a, b)
    if c is not None and not t1 > t0:
        raise _error("BAD_INPUT", "tubo con 0 < a < b < c")
    if r < a:
        if central == "macizo":
            B, Ienc = MU0 * I * r / (2 * math.pi * a * a), I * r * r / (a * a)
        else:
            B, Ienc = MU0 * I / (2 * math.pi * r), I
    elif r < t0:
        B, Ienc = MU0 * I / (2 * math.pi * r), I
    elif r < t1:
        Ienc = I - I * (r * r - t0 * t0) / (t1 * t1 - t0 * t0)
        B = MU0 * Ienc / (2 * math.pi * r)
    else:
        B, Ienc = 0.0, 0.0
    # segundo camino: I_enc = ∫₀ʳ J(ρ)·2πρ dρ con la J de cada conductor
    def J(p):
        if p < a:
            return I / (math.pi * a * a) if central == "macizo" else 0.0
        if t0 <= p < t1:
            return -I / (math.pi * (t1 * t1 - t0 * t0))
        return 0.0
    cortes = sorted({0.0, r} | {v for v in (a, t0, t1) if v < r})
    # J es constante en cada anillo: ∫J·dS = Σ J(centro)·π(v² − u²)
    Inum = sum(J((u + v) / 2) * math.pi * (v * v - u * u)
               for u, v in zip(cortes, cortes[1:]))
    if central == "hilo" and r >= a:
        Inum += I          # el hilo fino es una corriente concentrada en ρ = 0
    elif central == "hilo":
        Inum = I
    if abs(Inum - Ienc) > 1e-9 * abs(I) or             abs(B * 2 * math.pi * r - MU0 * Inum) > 1e-9 * max(abs(MU0 * I), 1e-300):
        raise _error("DISCREPANT", f"I_enc por ∫J·dS = {Inum:.6g} ≠ {Ienc:.6g}")
    trace.verificacion("sen.bs_coaxial_continuidad",
                       f"B continua en los radios; fuera B = 0 (I_enc = {Ienc:.3g})")
    return {"B": B, "I_enc": Ienc}


def b_hilo(I, r, trace: Trace | None = None) -> dict:
    """Hilo infinito: B = μ₀I/2πr (Ampère con simetría, 2.º camino de BS)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.bs_hilo", "Ampère con lazo circular por la simetría",
                 why="con simetría razonada Ampère es el 2.º camino de "
                     "Biot-Savart (§4.18)")
    I, r = _f(I), _f(r)
    if not r > 0:
        raise _error("BAD_INPUT", "r > 0 fuera del hilo")
    B = MU0 * I / (2 * math.pi * r)
    # segundo camino: Biot-Savart ∫ μ₀I·r dz/(4π(r²+z²)^{3/2}), z = r·tanθ
    bs = _simpson(lambda t: MU0 * I / (4 * math.pi * r) * math.cos(t),
                  -math.pi / 2, math.pi / 2, 400)
    _coinciden("hilo infinito", B, bs)
    trace.verificacion("sen.bs_ampere", f"B = {B:.6g} T; ∮B·dl = μ₀I")
    return {"B": B}


def b_poligono(I, a, N, trace: Trace | None = None) -> dict:
    """B en el centro de un polígono regular (apotema a): N lados → espira.

    B = μ₀NI/2πa·sen(π/N); con N → ∞ reproduce μ₀I/2a.
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.bs_poligono", "Biot-Savart lado a lado y límite N → ∞",
                 why="cada lado aporta lo mismo y el límite comprueba el "
                     "círculo: el polígono contiene a la espira (§4.18)")
    I, a = _f(I), _f(a)
    N = int(_Q(N))
    if not (a > 0 and N >= 3):
        raise _error("BAD_INPUT", "apotema > 0 y N ≥ 3")
    B = MU0 * N * I / (2 * math.pi * a) * math.sin(math.pi / N)
    B_esp = MU0 * I / (2 * a)
    # segundo camino: Biot-Savart de un lado (semilongitud a·tan(π/N)) por cuadratura
    h = a * math.tan(math.pi / N)
    lado = _simpson(lambda u: MU0 * I * a / (4 * math.pi * (a * a + u * u) ** 1.5), -h, h, 400)
    _coinciden("polígono", B, N * lado)
    if not B < B_esp:
        raise _error("DISCREPANT", "el polígono inscrito no puede superar a la espira")
    trace.verificacion("sen.bs_limite",
                       f"B = {B:.6g} T; N → ∞ da {B_esp:.6g} T (espira)")
    return {"B": B, "limite": B_esp}
