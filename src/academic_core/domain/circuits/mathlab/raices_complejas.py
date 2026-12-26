# SPDX-License-Identifier: MIT
"""Las soluciones complejas de una ecuación de polinomios: x² + 2x + 5 = 0 → −1 ± 2i.

Exactas para los factores de grado 2, los de la forma xⁿ = c y los que son de grado 2 en x²; el resto, con decimales. La comprobación vuelve a
evaluar el polinomio en cada una.
"""

from __future__ import annotations

import cmath
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, valores_exactos
from academic_core.errors import ValidationError


@dataclass(frozen=True)
class Raiz:
    valor: complex
    parte_real: str                                         # vacía si es 0
    parte_imaginaria: str                                   # sin signo, con su i; vacía si es 0
    exacta: bool
    veces: int = 1

    @property
    def real(self) -> bool:
        return not self.valor.imag

    @property
    def texto(self) -> str:
        return self.escrita("-" if self.valor.imag < 0 else "+")

    def escrita(self, signo: str) -> str:
        """Con el signo que se pida delante de la parte imaginaria: + − o ±."""
        cerca = "" if self.exacta else "≈ "
        if self.real:
            return cerca + (self.parte_real or "0")
        return cerca + (f"{self.parte_real} {signo} {self.parte_imaginaria}" if self.parte_real else ("" if signo == "+" else signo) + self.parte_imaginaria)


def _n(q: object) -> A.Expr:
    return A.Num(Fraction(q))


def _suma_a_la_vista(texto: str) -> bool:
    hondo = 0
    for c in texto:
        hondo += (c == "(") - (c == ")")
        if c == " " and not hondo:
            return True
    return False


def _de_partes(re: A.Expr, im: A.Expr, veces: int) -> Raiz:
    a, b = (mvexpr_evaluacion_especiales.valor_real(e, {}) for e in (re, im))
    if b < 0:
        im = im.arg if isinstance(im, A.Neg) else _limpio(A.Neg(im))
    t = mvexpr_presentacion.pretty(im)
    t = "" if not b else "i" if t == "1" else f"{t}i" if t.isdigit() else f"({t})·i" if _suma_a_la_vista(t) else f"{t}·i"
    return Raiz(complex(a, b), mvexpr_presentacion.pretty(re) if a else "", t, True, veces)


def _raiz(q: Fraction) -> A.Expr:
    return valores_exactos.exactos(A.Root(2, _n(q)))


def _grado_dos(b: Fraction, c: Fraction, veces: int) -> list[Raiz]:
    """x² + b·x + c."""
    disc = b * b - 4 * c
    mitad, medio = _n(-b / 2), _raiz(abs(disc) / 4)
    if disc < 0:
        return [_de_partes(mitad, medio, veces), _de_partes(mitad, _menos(medio), veces)]
    suma = [medio if not b else A.Add(mitad, medio), _menos(medio) if not b else A.Sub(mitad, medio)]
    return [_de_partes(valores_exactos.exactos(s), _n(0), veces) for s in suma]


def _menos(e: A.Expr) -> A.Expr:
    return _n(-e.value) if isinstance(e, A.Num) else A.Neg(e)


def _binomio(n: int, c: Fraction, veces: int) -> list[Raiz] | None:
    """xⁿ = c, por el módulo y el argumento, si los ángulos tienen seno y coseno exactos."""
    from academic_core.domain.circuits.mathlab import trig_motor_reglas

    modulo = valores_exactos.exactos(A.Root(n, _n(abs(c))))
    out = []
    for k in range(n):
        angulo = Fraction(2 * k + (c < 0), n)
        partes = []
        for f in ("cos", "sin"):
            v = valores_exactos.exactos(trig_motor_reglas.simplify(A.Call(f, (A.Mul(_n(angulo), A.Const("pi")),))))
            if any(isinstance(h, A.Const) for h in valores_exactos._hojas(v)):
                return None
            partes.append(_producto(modulo, v))
        out.append(_de_partes(*partes, veces))
    return out


def _producto(m: A.Expr, v: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    return valores_exactos.exactos(P.to_expr(P.as_poly(A.Mul(m, v))))


def _en_cuadrado(b: Fraction, c: Fraction, veces: int) -> list[Raiz] | None:
    """x⁴ + b·x² + c sin raíces reales: ±p ± q·i, con p y q raíces de números sencillos."""
    disc = b * b - 4 * c
    if disc >= 0:
        cuadrados = [_n(0), _n(0)]
        r = valores_exactos.exactos(A.Root(2, _n(disc)))
        cuadrados = [A.Div(A.Add(_n(-b), r), _n(2)), A.Div(A.Sub(_n(-b), r), _n(2))]
        out = []
        for t in cuadrados:
            v = mvexpr_evaluacion_especiales.valor_real(t, {})
            raiz = valores_exactos.exactos(A.Root(2, _limpio(t if v >= 0 else A.Neg(t))))
            for s in (raiz, _menos(raiz)):
                out.append(_de_partes(s, _n(0), veces) if v >= 0 else _de_partes(_n(0), s, veces))
        return out
    m = valores_exactos.exactos(A.Root(2, _n(c)))           # |x²| = √c, y Re x² = −b/2
    p, q = (valores_exactos.exactos(A.Root(2, _limpio(A.Div((A.Add if s else A.Sub)(m, _n(-b / 2)), _n(2))))) for s in (True, False))
    return [_de_partes(x, y, veces) for x in (p, _menos(p)) for y in (q, _menos(q))]


def _limpio(e: A.Expr) -> A.Expr:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    return P.to_expr(P.as_poly(e))


def _evalua(p: list[Fraction], z: complex) -> complex:
    s = 0j
    for c in reversed(p):
        s = s * z + float(c)
    return s


def _a_la_vez(p: list[Fraction]) -> list[complex]:
    """Durand y Kerner: todas las raíces de un polinomio sin raíces repetidas."""
    n = len(p) - 1
    q = [c / p[-1] for c in p]
    radio = 1 + max(abs(float(c)) for c in q[:-1])
    zs = [radio * 0.7 * cmath.exp(1j * (2 * cmath.pi * k / n + 0.4)) for k in range(n)]
    for _ in range(2000):
        cambio = 0.0
        for i, z in enumerate(zs):
            abajo = 1 + 0j
            for j, w in enumerate(zs):
                if j != i:
                    abajo *= z - w
            paso = _evalua(q, z) / (abajo or 1e-300)
            zs[i] -= paso
            cambio = max(cambio, abs(paso) / (1 + abs(z)))
        if cambio < 1e-15:
            break
    return [complex(z.real if abs(z.real) > 1e-13 * radio else 0.0, z.imag if abs(z.imag) > 1e-13 * radio else 0.0) for z in zs]


def _decimal(z: complex, veces: int) -> Raiz:
    def t(v: float) -> str:
        return f"{v:.10g}".replace(".", ",")
    return Raiz(z, t(z.real) if z.real else "", f"{t(abs(z.imag))}i" if z.imag else "", False, veces)


def todas(p: list[Fraction]) -> list[Raiz]:
    """Las raíces del polinomio (coeficientes de menor a mayor grado), reales y complejas."""
    from academic_core.domain.circuits.mathlab.calculadoras_factorizar import _factores_q

    grado = len(p) - 1
    if grado < 1 or grado > 40:
        raise ValidationError("BAD_INPUT: hace falta un polinomio de grado 1 a 40")
    out: list[Raiz] = []
    if grado > 2 and not any(p[1:-1]) and p[0] and (exactas := _binomio(grado, -p[0] / p[-1], 1)) is not None:
        out = exactas
    else:
        for f, veces in _factores_q(p)[1]:
            f = [c / f[-1] for c in f]
            n = len(f) - 1
            hechas = [_de_partes(_n(-f[0]), _n(0), veces)] if n == 1 else _grado_dos(f[1], f[0], veces) if n == 2 else None
            if hechas is None and not any(f[1:-1]):
                hechas = _binomio(n, -f[0], veces)
            if hechas is None and n == 4 and not f[1] and not f[3]:
                hechas = _en_cuadrado(f[2], f[0], veces)
            out += hechas if hechas is not None else [_decimal(z, veces) for z in _a_la_vez(f)]
    if sum(r.veces for r in out) != grado:
        raise ValidationError("DISCREPANT: no salen tantas raíces como el grado del polinomio")
    escala = [abs(float(c)) for c in p]
    for r in out:
        if abs(_evalua(p, r.valor)) > 1e-9 * sum(c * max(1.0, abs(r.valor)) ** k for k, c in enumerate(escala)):
            raise ValidationError(f"DISCREPANT: {r.texto} no cumple la ecuación")
    return sorted(out, key=lambda r: (not r.real, round(r.valor.real, 9), -r.valor.imag))


def parejas(raices: list[Raiz]) -> list[str]:
    """Las no reales, juntando cada una con su conjugada: «−1 ± 2i»."""
    return [r.escrita("±") + (f" (multiplicidad {r.veces})" if r.veces > 1 else "") for r in raices if r.valor.imag > 0]


__all__ = ["Raiz", "parejas", "todas"]
