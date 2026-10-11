# SPDX-License-Identifier: MIT
"""Números algebraicos exactos en torres de extensiones cuadráticas.

Para que la primitiva de un denominador como x⁴ + 2 salga exacta hacen falta
coeficientes que ya no son racionales: al factorizar

    x⁴ + 2 = (x² + α·x + s)·(x² − α·x + s),   s = √2,  α = √(2s) = 2^(3/4)

los coeficientes de la descomposición en fracciones simples viven en el cuerpo
ℚ(√2) y además en √(2√2), que es un segundo paso. Ese segundo paso es el que
faltaba: el motor solo sabía calcular sobre ℚ y sobre √k con k racional.

Un elemento se escribe como

    p + q·√a + r·√b + s·√(a·b),      p, q, r, s ∈ ℚ

con ``a ∈ ℚ`` el radicando del primer generador y ``b ∈ ℚ(√a)`` el del segundo.
Para x⁴ + 2 se toma a = 2 y b = 2√2, y √b es exactamente 2^(3/4).

Todo es aritmética exacta con ``Fraction``: sin ``float`` por el camino, y sin
``eval``. Las igualdades son estructurales sobre los cuatro coeficientes, así que
comparar dos resultados es comparar cuatro racionales — no una cadena de texto.
"""

from __future__ import annotations

from fractions import Fraction


class Torre:
    """Una torre ℚ ⊂ ℚ(√a) ⊂ ℚ(√a, √b).

    ``a`` es el radicando del primer generador (racional, ≥ 0). ``b`` es el del
    segundo, y se da como el par (b0, b1) con b = b0 + b1·√a: es un elemento de
    la torre base, no un racional, que es justo lo que hace falta para 2^(3/4).

    Dos torres son el mismo cuerpo si tienen el mismo a y el mismo b; eso lo
    decide ``_clave``. La torre con ``b is None`` es solo ℚ(√a), de grado 2.
    """

    __slots__ = ("a", "b0", "b1", "_clave")

    def __init__(self, a: Fraction, b0: Fraction | None = None,
                 b1: Fraction | None = None):
        a = Fraction(a)
        if a < 0:
            raise ValueError("el radicando del primer generador no puede ser negativo")
        if b0 is None and b1 is None:
            self.a, self.b0, self.b1 = a, None, None
        else:
            b0, b1 = Fraction(b0 or 0), Fraction(b1 or 0)
            if b0 < 0 and b1 == 0:
                raise ValueError("el radicando del segundo generador no puede ser negativo")
            self.a, self.b0, self.b1 = a, b0, b1
        self._clave = (a, self.b0, self.b1)

    def __eq__(self, otro) -> bool:
        return isinstance(otro, Torre) and self._clave == otro._clave

    def __hash__(self) -> int:
        return hash(self._clave)

    def __repr__(self) -> str:
        if self.b0 is None:
            return f"ℚ(√{self.a})"
        return f"ℚ(√{self.a}, √({self.b0}+{self.b1}·√{self.a}))"

    @property
    def grado(self) -> int:
        return 2 if self.b0 is None else 4


def base(a) -> Torre:
    """La torre ℚ(√a), de grado 2."""
    return Torre(a)


def con_segundo(a, b0, b1) -> Torre:
    """La torre ℚ(√a, √(b0 + b1·√a)), de grado 4."""
    return Torre(a, b0, b1)


class Elem:
    """p + q·√a + r·√b + s·√(a·b) en una ``Torre`` dada, con coeficientes ℚ.

    Si la torre es de grado 2, ``r`` y ``s`` son cero siempre; no hace falta un
    tipo aparte, y así el código que consume el resultado no tiene que saber en
    qué cuerpo está.
    """

    __slots__ = ("t", "p", "q", "r", "s")

    def __init__(self, torre: Torre, p=0, q=0, r=0, s=0):
        if not isinstance(torre, Torre):
            raise TypeError("un elemento necesita su torre")
        self.t = torre
        self.p, self.q = Fraction(p), Fraction(q)
        self.r, self.s = Fraction(r), Fraction(s)

    # -- construcción -------------------------------------------------------

    @staticmethod
    def racional(torre: Torre, v) -> "Elem":
        return Elem(torre, p=v)

    def como_texto(self) -> str:
        partes = []
        for coef, sufijo in ((self.p, ""), (self.q, f"·√{self.t.a}"),
                            (self.r, f"·√({self.t.b0}+{self.t.b1}·√{self.t.a})" if self.t.b0
                             is not None else ""),
                            (self.s, f"·√({self.t.a}·({self.t.b0}+{self.t.b1}·√{self.t.a}))"
                             if self.t.b0 is not None else "")):
            if coef == 0:
                continue
            if not partes:
                partes.append(f"{coef}" if sufijo == "" else f"{coef}{sufijo}")
            else:
                signo = "−" if coef < 0 else " + "
                partes.append(f"{signo}{abs(coef)}{sufijo}")
        return "".join(partes) or "0"

    def __repr__(self) -> str:
        return f"Elem({self.como_texto()}  en  {self.t})"

    # -- álgebra ------------------------------------------------------------

    def _v(self) -> tuple:
        return (self.p, self.q, self.r, self.s)

    def __eq__(self, otro) -> bool:
        if not isinstance(otro, Elem):
            return NotImplemented
        return self.t == otro.t and self._v() == otro._v()

    def __hash__(self) -> int:
        return hash((self.t, self._v()))

    def __bool__(self) -> bool:
        return any(c != 0 for c in self._v())

    def __add__(self, otro) -> "Elem":
        if self.t != otro.t:
            raise ValueError(f"cuerpos distintos: {self.t} y {otro.t}")
        t = self.t
        return Elem(t, self.p + otro.p, self.q + otro.q, self.r + otro.r, self.s + otro.s)

    __radd__ = __add__

    def __neg__(self) -> "Elem":
        return Elem(self.t, -self.p, -self.q, -self.r, -self.s)

    def __sub__(self, otro) -> "Elem":
        return self + (-otro)

    def __rsub__(self, otro) -> "Elem":
        return (-self) + otro

    def __mul__(self, otro) -> "Elem":
        if self.t != otro.t:
            raise ValueError(f"cuerpos distintos: {self.t} y {otro.t}")
        t = self.t
        p, q, r, s = self._v()
        P, Q, R, S = otro._v()
        if t.b0 is None:
            # ℚ(√a): (p+q√a)(P+Q√a) = (pP + qQ·a) + (pQ + qP)√a
            return Elem(t, p * P + q * Q * t.a, p * Q + q * P)
        # Grado 4 sobre la base e0=1, e1=√a, e2=√b, e3=√a·√b. Las cinco
        # reducciones que hacen falta, todas con b = b0 + b1·e1:
        #     e1² = a·e0    e1·e2 = e3       e1·e3 = a·e2
        #     e2² = b0·e0 + b1·e1            e3² = a·b0·e0 + a·b1·e1
        #     e2·e3 = a·b1·e0 + b0·e1
        # Los dos últimos cruces son los que se suelen olvidar, y sin ellos el
        # producto falla solo en el término racional —que es el que nadie mira
        # a ojo y el que más ShipShape delata.
        a, b0, b1 = t.a, t.b0, t.b1
        rs = r * S + s * R           # el cruce e2·e3
        c0 = p * P + q * Q * a + r * R * b0 + s * S * a * b0 + rs * a * b1
        c1 = p * Q + q * P + r * R * b1 + s * S * a * b1 + rs * b0
        c2 = p * R + r * P + (q * S + s * Q) * a
        c3 = p * S + s * P + q * R + r * Q
        return Elem(t, c0, c1, c2, c3)

    def conjugated(self) -> "Elem":
        """Cambia el signo de √b: el automorfismo que manda √b a −√b."""
        return Elem(self.t, self.p, self.q, -self.r, -self.s)

    def conjugada_base(self) -> "Elem":
        """Cambia el signo de √a y de √a·√b."""
        return Elem(self.t, self.p, -self.q, self.r, -self.s)

    def __truediv__(self, otro) -> "Elem":
        if not bool(otro):
            raise ZeroDivisionError("elemento nulo")
        return self * otro.inversa()

    __rtruediv__ = lambda self, otro: (Elem.racional(self.t, otro) * self.inversa())

    def inversa(self) -> "Elem":
        """1/x.

        elem = c + d·√b con c, d ∈ ℚ(√a). La conjugación que sirve aquí es la
        que manda √b a −√b **fijando √a** (no la de la torre base), y da
        elem·σ(elem) = c² − d²·b ∈ ℚ(√a). Luego
        1/x = σ(x)/(c² − d²b), y ese cociente, que ya es de grado 2, se invierte
        con la fórmula de siempre.
        """
        t = self.t
        p, q, r, s = self._v()
        if t.b0 is None:
            den = p * p - q * q * t.a
            if den == 0:
                raise ZeroDivisionError("no invertible")
            return Elem(t, p / den, -q / den)
        a, b0, b1 = t.a, t.b0, t.b1
        # c² y d² en ℚ(√a), y d²·b
        c20, c21 = p * p + q * q * a, 2 * p * q
        d20, d21 = r * r + s * s * a, 2 * r * s
        m0 = d20 * b0 + d21 * b1 * a
        m1 = d20 * b1 + d21 * b0
        # n = c² − d²·b, que ya es de grado 2
        n0, n1 = c20 - m0, c21 - m1
        den = n0 * n0 - n1 * n1 * a
        if den == 0:
            raise ZeroDivisionError("no invertible")
        # σ(x) = (p, q, −r, −s) y (n₀ − n₁√a) = (n0, −n1, 0, 0). El producto
        # lleva el signo de la conjugación en r y s: es donde se cuela el error
        # si se calculan con los signos de x.
        return Elem(t,
                    (p * n0 - q * n1 * a) / den,
                    (q * n0 - p * n1) / den,
                    (-r * n0 + s * n1 * a) / den,
                    (-s * n0 + r * n1) / den)

    def __pow__(self, n: int) -> "Elem":
        if not isinstance(n, int) or n < 0:
            raise ValueError("solo potencias enteras no negativas")
        base_, acc = self, Elem.racional(self.t, 1)
        while n:
            if n & 1:
                acc = acc * base_
            base_ = base_ * base_
            n >>= 1
        return acc

    def es_entero(self) -> bool:
        return self.q == 0 and self.r == 0 and self.s == 0

    def a_fraccion(self) -> Fraction | None:
        """El valor como ``Fraction`` si es racional, o None si no lo es."""
        return self.p if self.es_entero() else None