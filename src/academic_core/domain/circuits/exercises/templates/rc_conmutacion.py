# SPDX-License-Identifier: MIT
"""Plantilla ``rc-conmutacion``: v_C(t) tras una conmutación y t_x (§15.3).

Hacia atrás: se eligen R y C en E12 y t1 = k·τ y la fracción f del salto.
Segundo camino: Runge-Kutta de 4.º orden en ``Fraction`` sobre
dv/dt = (V − v)/τ (no usa exp ni log) para v(t1) y para comprobar que v(t_x)
es el f del salto. Trampa ``condensador-cargado``: tensión inicial V0 ≠ 0.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import (
    Plantilla, e12, registra, texto,
)

MULT = {1: [1], 2: [1, 2], 3: [Fraction(1, 2), 2, 3], 4: [Fraction(3, 2), 3, 5], 5: [Fraction(1, 4), 4, 7]}
FRAC = {1: ["0.5"], 2: ["0.5", "0.9"], 3: ["0.9", "0.95"], 4: ["0.95", "0.99"], 5: ["0.8", "0.99"]}
PASOS = 4000


def rk4(v0, vf, tau, t, n: int = PASOS) -> Decimal:
    """RK4 en ``Decimal`` de 60 cifras (con ``Fraction`` los denominadores crecen
    sin límite). El error del método es ~(h/τ)⁴ ≈ 1e-13 con 4000 pasos."""
    with localcontext() as ctx:
        ctx.prec = 60
        v0, vf, tau, t = (Decimal(x.numerator) / Decimal(x.denominator) if isinstance(x, Fraction)
                          else Decimal(x) for x in (v0, vf, tau, t))
        h = t / n
        f = lambda v: (vf - v) / tau   # noqa: E731
        v = v0
        for _ in range(n):
            k1 = f(v)
            k2 = f(v + h * k1 / 2)
            k3 = f(v + h * k2 / 2)
            k4 = f(v + h * k3)
            v += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        return v


def _genera(rng, nivel, trampas):
    r = e12(rng, 2, 2 + (nivel + 1) // 2)
    c = e12(rng, -9, -7)
    tau = r * c
    k = rng.choice(MULT[nivel])
    t1 = tau * Fraction(k)
    vs = Fraction(rng.choice([3, 5, 9, 12]))
    f = rng.choice(FRAC[nivel])
    datos = {"R": texto(r, "ohm"), "C": texto(c, "F"), "V": texto(vs, "V"),
             "t1": texto(t1, "s"), "f": f}
    cargado = "condensador-cargado" in trampas
    if cargado:
        v0 = vs * rng.choice([Fraction(1, 4), Fraction(1, 2), Fraction(-1, 4)])
        datos["V0"] = texto(v0, "V")
    vt = "vt = V+(V0-V)*exp(-t1/tau)" if cargado else "vt = V*(1-exp(-t1/tau))"
    errores = [
        {"id": "descarga", "objetivo": "vt",
         "formula": "x = V0*exp(-t1/tau)" if cargado else "x = V*exp(-t1/tau)",
         "mensaje": "has usado la expresión de la descarga en lugar de la de la carga hacia V"},
        {"id": "log10", "objetivo": "tx", "formula": "x = -tau*log10(1-f)",
         "mensaje": "has usado log10 en lugar del logaritmo neperiano"},
    ]
    return {"enunciado": "En t = 0 se conecta una fuente V a un circuito RC serie. Calcula la "
                         "constante de tiempo, la tensión del condensador en t1 y el tiempo que "
                         "tarda en recorrer la fracción f del salto total.",
            "datos": datos,
            "objetivos": [
                {"id": "tau", "magnitud": "tau", "unidad": "ms", "puntos": 2, "formula": "tau = R*C"},
                {"id": "vt", "magnitud": "vt", "unidad": "V", "puntos": 4, "arrastre": True,
                 "formula": vt, "pista": "v(t) = Vf + (V0 − Vf)·e^(−t/τ)."},
                {"id": "tx", "magnitud": "tx", "unidad": "ms", "puntos": 4, "arrastre": True,
                 "formula": "tx = -tau*log(1-f)", "pista": "Despeja t de v = V0 + f·(Vf − V0)."}],
            "errores_tipicos": errores, "arrastre": True, "dificultad": nivel,
            "bloque": "CI-FE-RC"}


def _verifica(ej, crudo):
    d = {k: Fraction(q.to_base()) for k, q in ej.datos.items()}
    tau = d["R"] * d["C"]
    v0 = d.get("V0", Fraction(0))
    vf = d["V"]
    ref_vt = ej.objetivo("vt").referencia
    sim = rk4(v0, vf, tau, d["t1"])
    tol = Decimal("1e-9") * abs(Decimal(vf.numerator) / Decimal(vf.denominator)
                                - Decimal(v0.numerator) / Decimal(v0.denominator))
    assert abs(sim - ref_vt) <= tol, f"vt: clave {float(ref_vt)}, RK4 {float(sim)}"
    tx = ej.objetivo("tx").referencia
    alcanzado = rk4(v0, vf, tau, tx)
    meta = Decimal(v0.numerator) / Decimal(v0.denominator) + \
        Decimal(d["f"].numerator) / Decimal(d["f"].denominator) * (
            Decimal(vf.numerator) / Decimal(vf.denominator)
            - Decimal(v0.numerator) / Decimal(v0.denominator))
    assert abs(alcanzado - meta) <= tol, f"tx: en tx el RK4 da {float(alcanzado)}"
    assert Fraction(ej.objetivo("tau").referencia) == tau, "tau"


registra(Plantilla("rc-conmutacion", 1, ("condensador-cargado",), _genera, _verifica,
                   "décadas de R, múltiplo k de τ en t1 (1/4 a 7) y fracción del salto (0,5 a 0,99)"))
