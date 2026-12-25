# SPDX-License-Identifier: MIT
"""Tres leyes continuas más: lognormal, de Pareto y triangular.

* **Lognormal(μ, σ)**: X tal que ln X ~ N(μ, σ). μ y σ son los del LOGARITMO, no los de X; si se dan la media y la
  desviación de X (``media_x``, ``desviacion_x``) se pasan: σ² = ln(1 + (s/m)²), μ = ln m − σ²/2.
* **Pareto(α, xₘ)**: P(X > x) = (xₘ/x)^α para x ≥ xₘ. Sin media si α ≤ 1 y sin varianza si α ≤ 2.
* **Triangular(a, c, b)**: mínimo a, moda c, máximo b.

Las colas largas no se integran bien en x: los momentos de contraste de las dos primeras se integran en ln x
(``extra["en_logaritmo"]``: desde dónde, con qué ancho y ln f(e^y)), y los de la triangular a los dos lados de la moda (``extra["quiebros"]``).
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.probabilidad_base import Phi, Phi_inv, _error, fraccion, phi
from academic_core.domain.circuits.mathlab.probabilidad_distribuciones import Distribucion, _p, _positivo, normal_std


def lognormal(params: dict) -> Distribucion:
    if any(c in params for c in ("media_x", "desviacion_x", "varianza_x")):
        m = _positivo(_p(params, "media_x"), "la media de X")
        v = _positivo(params["varianza_x"], "la varianza de X") if params.get("varianza_x") is not None else _positivo(_p(params, "desviacion_x"), "la desviación de X") ** 2
        razon = 1 + v / m ** 2
        sf = math.sqrt(math.log(razon))
        mf = math.log(m) - sf * sf / 2
        media, var = m, v
        shown = {"μ": f"{mf:.6g}", "σ": f"{sf:.6g}"}
        conv = f"se dan la media {m} y la varianza {v} de X: σ² = ln(1 + {v / m ** 2}) y μ = ln({m}) − σ²/2 son los de ln X"
    else:
        mu = fraccion(_p(params, "μ", "mu", defecto=0), "μ")
        if any(params.get(c) is not None for c in ("σ2", "sigma2", "varianza")):
            s2 = _positivo(_p(params, "σ2", "sigma2", "varianza"), "σ²")
            shown = {"μ": mu, "σ²": s2}
        else:
            s = _positivo(_p(params, "σ", "sigma", defecto=1), "σ")
            s2 = s * s
            shown = {"μ": mu, "σ": s}
        mf, sf = float(mu), math.sqrt(float(s2))
        if mf + sf * sf > 300:
            raise _error("BAD_INPUT", "con esos μ y σ la media de X no cabe en un número: ¿son los de ln X?")
        media = mx.parse(f"exp({mu + s2 / 2})")
        var = mx.parse(f"(exp({s2}) - 1)*exp({2 * mu + s2})")
        conv = f"μ = {mu} y σ² = {s2} son la media y la varianza de ln X, no las de X"

    return Distribucion(
        "lognormal", shown, False, (0.0, math.inf),
        lambda x: phi((math.log(x) - mf) / sf) / (sf * x) if x > 0 else 0.0,
        lambda x: Phi((math.log(x) - mf) / sf) if x > 0 else 0.0,
        lambda: media, lambda: var, lambda g: math.exp(mf + sf * normal_std(g)),
        convenciones=(conv,), formula="f(x) = e^(−(ln x − μ)²/(2σ²))/(x·σ√(2π)), x > 0", formula_F="F(x) = Φ((ln x − μ)/σ)",
        especial="Φ = ½·erfc(−z/√2)", tabla=True,
        extra={"en_logaritmo": (mf + sf * sf, sf, lambda y: -((y - mf) / sf) ** 2 / 2 - y - math.log(sf * math.sqrt(2 * math.pi))), "hasta": 0.99, "cuantil": lambda p: math.exp(mf + sf * Phi_inv(p)), "en_tabla": lambda x: (math.log(x) - mf) / sf})


def pareto(params: dict) -> Distribucion:
    al = _positivo(_p(params, "α", "alfa", "alpha", "forma"), "α")
    xm = _positivo(_p(params, "xm", "minimo", "escala", defecto=1), "el mínimo xₘ")
    af, mf = float(al), float(xm)

    def F_e(x):
        x = Fraction(x)
        if x <= xm:
            return Fraction(0)
        r = xm / x
        return 1 - r ** int(al) if al.denominator == 1 and al <= 60 else mx.parse(f"1 - ({r})^({al})")

    return Distribucion(
        "Pareto", {"α": al, "xₘ": xm}, False, (mf, math.inf),
        lambda x: af / x * (mf / x) ** af if x >= mf else 0.0,
        lambda x: -math.expm1(af * math.log(mf / x)) if x > mf else 0.0,
        lambda: al * xm / (al - 1) if al > 1 else None,
        lambda: al * xm ** 2 / ((al - 1) ** 2 * (al - 2)) if al > 2 else None,
        lambda g: mf * (1.0 - g.uniforme()) ** (-1 / af), None, F_e,
        convenciones=("P(X > x) = (xₘ/x)^α; xₘ es el valor más pequeño que toma X",),
        formula="f(x) = α·xₘ^α/x^(α+1), x ≥ xₘ", formula_F="F(x) = 1 − (xₘ/x)^α",
        extra={"en_logaritmo": (math.log(mf), 1 / abs(af - 2) if af != 2 else 1.0, lambda y: math.log(af) + af * math.log(mf) - (af + 1) * y), "hasta": 0.98, "cuantil": lambda p: mf * math.exp(-math.log1p(-p) / af)})


def triangular(params: dict) -> Distribucion:
    a, b = fraccion(_p(params, "a", "minimo"), "a"), fraccion(_p(params, "b", "maximo"), "b")
    c = fraccion(_p(params, "c", "moda", defecto=(a + b) / 2), "la moda c")
    if not a < b or not a <= c <= b:
        raise _error("BAD_INPUT", f"triangular: hace falta mínimo < máximo y la moda entre los dos (a = {a}, c = {c}, b = {b})")
    af, bf, cf = float(a), float(b), float(c)
    alto = 2 / (bf - af)

    def F_e(x) -> Fraction:
        x = Fraction(x)
        if x <= a:
            return Fraction(0)
        if x >= b:
            return Fraction(1)
        return (x - a) ** 2 / ((b - a) * (c - a)) if x < c else 1 - (b - x) ** 2 / ((b - a) * (b - c))

    def pdf(x: float) -> float:
        if not af <= x <= bf:
            return 0.0
        return alto * (x - af) / (cf - af) if x < cf else alto * (bf - x) / (bf - cf) if x > cf else alto

    def muestra(g) -> float:
        u = g.uniforme()
        corte = (cf - af) / (bf - af)
        return af + math.sqrt(u * (bf - af) * (cf - af)) if u < corte else bf - math.sqrt((1 - u) * (bf - af) * (bf - cf))

    return Distribucion(
        "triangular", {"a": a, "c": c, "b": b}, False, (af, bf), pdf, lambda x: float(F_e(x)),
        lambda: (a + b + c) / 3, lambda: (a * a + b * b + c * c - a * b - a * c - b * c) / 18, muestra, None, F_e,
        convenciones=(f"mínimo {a}, moda {c} (el pico) y máximo {b}",),
        formula="f(x) sube en recta de a a la moda c, donde vale 2/(b − a), y baja en recta hasta b",
        formula_F="F(x) = (x − a)²/((b − a)(c − a)) hasta c; 1 − (b − x)²/((b − a)(b − c)) después",
        extra={"quiebros": (cf,)})


__all__ = ["lognormal", "pareto", "triangular"]
