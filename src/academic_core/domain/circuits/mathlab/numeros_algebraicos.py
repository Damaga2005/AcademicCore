# SPDX-License-Identifier: MIT
"""Números algebraicos exactos en torres de extensiones cuadráticas.

Para que la primitiva de un denominador como x⁴ + 2 salga exacta hacen falta
coeficientes que ya no son racionales: al factorizar

    x⁴ + 2 = (x² + α·x + s)·(x² − α·x + s),   s = √2,  α = √(2s) = 2^(3/4)

los coeficientes de la descomposición en fracciones simples viven en el cuerpo
ℚ(√2) y además en √(2√2), que es un segundo paso. Ese segundo paso es el que
faltaba: el motor solo sabía calcular sobre ℚ y sobre √k con k racional.

Una torre de profundidad d tiene base {1, g₁, g₂, g₁g₂, g₃, g₁g₃, g₂g₃, g₁g₂g₃}
con gᵢ = √dᵢ y dᵢ ya expresado en la torre anterior. d = 2 es ℚ(√a), d = 3 es
ℚ(√a, √b, √c) — y es lo que hace falta cuando un denominador encadena tres
radicales, como x⁸ + 1.

**Por qué la multiplicación es recursiva y no una tabla escrita.** La primera
versión tenía la fórmula de grado 4 a mano, con cinco cruces, y se colaba uno:
e₂·e₃ se reduce a a·b₁·e₀ + b₀·e₁. Lo que falla es solo el término racional —el
que nadie mira a ojo— y los otros tres quedan cuadrados, así que la respuesta
parece buena. A ocho elementos esa tabla a mano tiene veintiocho entradas y el
mismo modo de fallo. Aquí el producto se parte por la mitad:

    v = v_lo + g_d·v_hi,   w = w_lo + g_d·w_hi,   g_d² = d_d
    v·w = (v_lo·w_lo + d_d·(v_hi·w_hi)) + g_d·(v_lo·w_hi + v_hi·w_lo)

Los términos de la izquierda son todos productos en la torre anterior, así que
basta con resolver el caso base. No hay cruces que recordar: o están o no están.

La inversa se resuelve por eliminación gaussiana sobre la tabla de multiplicación,
también exacta y también sin fórmulas que se puedan equivocar.

Todo es aritmética con ``Fraction``: sin ``float`` por el camino y sin ``eval``.

Spec: MATH_LAB, números algebraicos en torres cuadráticas (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Torre, base, con_segundo, con_tercero, Elem.
"""

from __future__ import annotations

from fractions import Fraction


class Torre:
    """Una torre ℚ ⊂ ℚ(√d₁) ⊂ ℚ(√d₁, √d₂) ⊂ ⋯.

    Cada radicando se guarda como vector de la torre anterior: ``d₁`` es el
    racional ``a``; ``d₂`` es el par (b₀, b₁) con b = b₀ + b₁√a; ``d₃`` son los
    cuatro coeficientes de c sobre {1, g₁, g₂, g₁g₂}. Así ``d₃`` puede ser lo que
    sea —2√2 es (0, 2, 0, 0)— y no hace falta que sea racional.
    """

    __slots__ = ("a", "radicandos", "_clave", "_sub", "_profundidad", "_grado", "_biquad_int")

    def __init__(self, a, b0=None, b1=None, c=None):
        self.a = Fraction(a)
        if self.a < 0:
            raise ValueError("el radicando del primer generador no puede ser negativo")
        rad = [(self.a,)]
        if b0 is not None or b1 is not None:
            b0, b1 = Fraction(b0 or 0), Fraction(b1 or 0)
            if b0 < 0 and b1 == 0:
                raise ValueError("el radicando del segundo generador no puede ser negativo")
            rad.append((b0, b1))
        if c is not None:
            c = tuple(Fraction(v) for v in c)
            if len(c) != 4:
                raise ValueError("el tercer radicando se da con sus cuatro coeficientes")
            rad.append(c)
        self.radicandos = tuple(rad)
        self._clave = (self.a, self.radicandos[1:])
        self._sub: dict[int, "Torre"] = {}
        self._profundidad: int = len(self.radicandos)
        self._grado: int = 1 << self._profundidad
        if (
            self._profundidad == 2
            and self.a.denominator == 1
            and self.radicandos[1][0].denominator == 1
            and self.radicandos[1][1] == 0
        ):
            self._biquad_int: tuple[int, int] | None = (self.a.numerator, self.radicandos[1][0].numerator)
        else:
            self._biquad_int = None

    @property
    def profundidad(self) -> int:
        return self._profundidad

    @property
    def grado(self) -> int:
        return self._grado

    @property
    def b0(self):
        return self.radicandos[1][0] if self.profundidad >= 2 else None

    @property
    def b1(self):
        return self.radicandos[1][1] if self.profundidad >= 2 else None

    def sub(self, n: int) -> "Torre":
        """La torre de los n primeros generadores.

        Los radicandos se guardan como tuplas, así que hay que desenvolverlas al
        pasarlas: construirlas enteras hace que el segundo radicando acabe siendo
        la tupla entera y `Fraction` se queje de un argumento que no es racional.

        Se memoiza porque la multiplicación recursiva la llama en cada paso, y
        reconstruirla es buena parte del coste en grado 8.
        """
        if n in self._sub:
            return self._sub[n]
        rad = self.radicandos[1:n]
        if not rad:
            baja = Torre(self.a)
        elif len(rad) == 1:
            baja = Torre(self.a, rad[0][0], rad[0][1])
        else:
            baja = Torre(self.a, rad[0][0], rad[0][1], rad[1])
        self._sub[n] = baja
        return baja

    def __eq__(self, otro) -> bool:
        return isinstance(otro, Torre) and self._clave == otro._clave

    def __hash__(self) -> int:
        return hash(self._clave)

    def __repr__(self) -> str:
        if self.profundidad == 1:
            return f"ℚ(√{self.a})"
        b0, b1 = self.radicandos[1]
        if self.profundidad == 2:
            return f"ℚ(√{self.a}, √({b0}+{b1}·√{self.a}))"
        c = self.radicandos[2]
        return f"ℚ(√{self.a}, √({b0}+{b1}·√{self.a}), √({c[0]}+{c[1]}·√{self.a}+{c[2]}·√2+{c[3]}·√2·√2))"

    def multiplica(self, v, w) -> tuple:
        """El producto de dos vectores de esta base. Recursivo, ver el módulo."""
        if len(v) != len(w):
            raise ValueError("vectores de bases distintas")
        prof = self._profundidad
        if prof == 1:
            # ℚ(√a): (p+q√a)(P+Q√a) = (pP + qQ·a) + (pQ + qP)√a.
            if self.a.denominator == 1:
                from math import lcm as _lcm
                v0, v1 = v[0], v[1]
                w0, w1 = w[0], w[1]
                dv = _lcm(v0.denominator, v1.denominator)
                dw = _lcm(w0.denominator, w1.denominator)
                iv0 = v0.numerator * (dv // v0.denominator)
                iv1 = v1.numerator * (dv // v1.denominator)
                iw0 = w0.numerator * (dw // w0.denominator)
                iw1 = w1.numerator * (dw // w1.denominator)
                den = dv * dw
                return (
                    Fraction(iv0 * iw0 + self.a.numerator * iv1 * iw1, den),
                    Fraction(iv0 * iw1 + iv1 * iw0, den),
                )
            return (v[0] * w[0] + v[1] * w[1] * self.a, v[0] * w[1] + v[1] * w[0])
        biq = self._biquad_int
        if biq is not None:
            # Vía rápida exacta en enteros puros para torres bicuadráticas ℚ(√a, √b)
            from math import lcm as _lcm
            a_i, b_i = biq
            v0, v1, v2, v3 = v
            w0, w1, w2, w3 = w
            dv = _lcm(v0.denominator, v1.denominator, v2.denominator, v3.denominator)
            dw = _lcm(w0.denominator, w1.denominator, w2.denominator, w3.denominator)
            iv0 = v0.numerator * (dv // v0.denominator)
            iv1 = v1.numerator * (dv // v1.denominator)
            iv2 = v2.numerator * (dv // v2.denominator)
            iv3 = v3.numerator * (dv // v3.denominator)
            iw0 = w0.numerator * (dw // w0.denominator)
            iw1 = w1.numerator * (dw // w1.denominator)
            iw2 = w2.numerator * (dw // w2.denominator)
            iw3 = w3.numerator * (dw // w3.denominator)
            den = dv * dw
            c0 = iv0 * iw0 + a_i * iv1 * iw1 + b_i * (iv2 * iw2 + a_i * iv3 * iw3)
            c1 = iv0 * iw1 + iv1 * iw0 + b_i * (iv2 * iw3 + iv3 * iw2)
            c2 = iv0 * iw2 + iv2 * iw0 + a_i * (iv1 * iw3 + iv3 * iw1)
            c3 = iv0 * iw3 + iv3 * iw0 + iv1 * iw2 + iv2 * iw1
            return (
                Fraction(c0, den),
                Fraction(c1, den),
                Fraction(c2, den),
                Fraction(c3, den),
            )
        h = self._grado >> 1
        baja = self._sub.get(prof - 1)
        if baja is None:
            baja = self.sub(prof - 1)
        d = self.radicandos[-1]
        vlo, vhi = v[:h], v[h:]
        wlo, whi = w[:h], w[h:]
        p_lo = baja.multiplica(vlo, wlo)
        a_hi = baja.multiplica(vlo, whi)
        b_hi = baja.multiplica(vhi, wlo)
        p_dd = baja.multiplica(baja.multiplica(d, vhi), whi)
        return tuple(p_lo[i] + p_dd[i] for i in range(h)) + tuple(a_hi[i] + b_hi[i] for i in range(h))

    def _inv_vec(self, v: tuple) -> tuple | None:
        """Inverso por conjugación recursiva en la torre (O(1) en grado 2, O(d) en grado 4/8).
        Devuelve None si la norma parcial se anula (torre reducible), para caer al gaussiano."""
        prof = self._profundidad
        if prof == 1:
            p, q = v[0], v[1]
            norma = p * p - self.a * q * q
            if norma == 0:
                return None
            return (p / norma, -q / norma)
        h = self._grado >> 1
        baja = self._sub.get(prof - 1)
        if baja is None:
            baja = self.sub(prof - 1)
        d = self.radicandos[-1]
        u, hi = v[:h], v[h:]
        # (u + hi·√d)·(u - hi·√d) = u² - d·hi² ∈ baja
        u2 = baja.multiplica(u, u)
        hi2 = baja.multiplica(hi, hi)
        dhi2 = baja.multiplica(d, hi2)
        norma = tuple(u2[i] - dhi2[i] for i in range(h))
        if not any(norma):
            return None
        inv_n = baja._inv_vec(norma)
        if inv_n is None:
            return None
        res_lo = baja.multiplica(u, inv_n)
        neg_hi = tuple(-c for c in hi)
        res_hi = baja.multiplica(neg_hi, inv_n)
        return res_lo + res_hi

    def matriz(self) -> tuple:
        """La tabla de multiplicación por la base: matriz[3] dice qué es 1·g₃…."""
        n = self.grado
        base = []
        for k in range(n):
            v = [Fraction(0)] * n
            v[k] = Fraction(1)
            base.append(tuple(v))
        return tuple(self.multiplica(e_i, base[j]) for e_i in base for j in range(n))

    def filas(self) -> tuple:
        """matriz()[i*grado+j] es gᵢ·eⱼ."""
        m = self.matriz()
        return tuple(m[i * self.grado:(i + 1) * self.grado] for i in range(self.grado))


def base(a) -> Torre:
    """La torre ℚ(√a), de grado 2."""
    return Torre(a)


def con_segundo(a, b0, b1) -> Torre:
    """La torre ℚ(√a, √(b₀ + b₁√a)), de grado 4."""
    return Torre(a, b0, b1)


def con_tercero(a, b0, b1, c0, c1, c2, c3) -> Torre:
    """La torre de grado 8, con el tercer radicando c sobre {1, g₁, g₂, g₁g₂}."""
    return Torre(a, b0, b1, (c0, c1, c2, c3))


class Elem:
    """Un elemento de la torre: los coeficientes de la base, en orden."""

    __slots__ = ("t", "v")

    def __init__(self, torre: Torre, *coefs, p=0, q=0, r=0, s=0, t=0, u=0, v=0, w=0):
        if not isinstance(torre, Torre):
            raise TypeError("un elemento necesita su torre")
        self.t = torre
        if not coefs:
            coefs = (p, q, r, s, t, u, v, w)[:torre.grado]
        if len(coefs) > torre.grado:
            raise ValueError(f"la base de {torre} tiene {torre.grado} elementos")
        self.v = tuple(c if type(c) is Fraction else Fraction(c) for c in coefs) + (Fraction(0),) * (torre._grado - len(coefs))

    @staticmethod
    def _raw(torre: Torre, vec: tuple) -> "Elem":
        obj = object.__new__(Elem)
        obj.t = torre
        obj.v = vec
        return obj

    # -- construcción -------------------------------------------------------

    @staticmethod
    def racional(torre: Torre, v) -> "Elem":
        return Elem(torre, v)

    @property
    def p(self) -> Fraction:
        return self.v[0]

    @property
    def q(self) -> Fraction:
        return self.v[1] if len(self.v) > 1 else Fraction(0)

    @property
    def r(self) -> Fraction:
        return self.v[2] if len(self.v) > 2 else Fraction(0)

    @property
    def s(self) -> Fraction:
        return self.v[3] if len(self.v) > 3 else Fraction(0)

    def como_texto(self) -> str:
        simbolos = ["", f"·√{self.t.a}"]
        if self.t.profundidad >= 2:
            b0, b1 = self.t.radicandos[1]
            simbolos += [f"·√({b0}+{b1}·√{self.t.a})",
                         f"·√{self.t.a}·√({b0}+{b1}·√{self.t.a})"]
        if self.t.profundidad >= 3:
            c = self.t.radicandos[2]
            raiz_c = f"√({c[0]}+{c[1]}·g1+{c[2]}·g2+{c[3]}·g1·g2)"
            simbolos += [f"·{raiz_c}", f"·g1·{raiz_c}", f"·g2·{raiz_c}", f"·g1·g2·{raiz_c}"]
        partes = []
        for coef, sufijo in zip(self.v, simbolos + [""] * self.t.grado):
            if coef == 0:
                continue
            if not partes:
                partes.append(f"{coef}{sufijo}")
            else:
                partes.append(f"{'−' if coef < 0 else ' + '}{abs(coef)}{sufijo}")
        return "".join(partes) or "0"

    def __repr__(self) -> str:
        return f"Elem({self.como_texto()}  en  {self.t})"

    # -- álgebra ------------------------------------------------------------

    def __eq__(self, otro) -> bool:
        # Un elemento racional se compara con su valor: sin esto, `Elem(t,0) == 0`
        # daría False y todo el álgebra de polinomios —que recorta por «el
        # coeficiente de arriba es cero»— dejaría de funcionar sobre una torre.
        if isinstance(otro, bool):
            return NotImplemented
        if isinstance(otro, int):
            return self.es_entero() and self.p == Fraction(otro)
        if isinstance(otro, Fraction):
            return self.es_entero() and self.p == otro
        if not isinstance(otro, Elem):
            return NotImplemented
        return self.t == otro.t and self.v == otro.v

    def __hash__(self) -> int:
        return hash((self.t, self.v))

    def __bool__(self) -> bool:
        return any(c != 0 for c in self.v)

    def _promueve(self, otro):
        """int/Fraction → Elem de esta misma torre; Elem → sí mismo; otra cosa, error.

        Sin esto la aritmética de polinomios no funciona sobre una torre: basta
        con que un coeficiente se multiplique por un índice —un entero plano— y
        revienta con «no tiene atributo t».
        """
        if isinstance(otro, Elem):
            return otro
        if isinstance(otro, bool):
            raise TypeError("un booleano no es un elemento")
        if isinstance(otro, (int, Fraction)):
            return Elem.racional(self.t, otro)
        raise TypeError(f"no se puede operar con {type(otro).__name__} en una torre")

    def _misma(self, otro) -> "Elem":
        if type(otro) is Elem:
            if self.t is not otro.t and self.t != otro.t:
                raise ValueError(f"cuerpos distintos: {self.t} y {otro.t}")
            return otro
        otro = self._promueve(otro)
        if self.t is not otro.t and self.t != otro.t:
            raise ValueError(f"cuerpos distintos: {self.t} y {otro.t}")
        return otro

    def __add__(self, otro) -> "Elem":
        otro = self._misma(otro)
        return Elem._raw(self.t, tuple(a + b for a, b in zip(self.v, otro.v)))

    __radd__ = __add__

    def __neg__(self) -> "Elem":
        return Elem._raw(self.t, tuple(-c for c in self.v))

    def __sub__(self, otro) -> "Elem":
        otro = self._misma(otro)
        return Elem._raw(self.t, tuple(a - b for a, b in zip(self.v, otro.v)))

    def __rsub__(self, otro) -> "Elem":
        otro = self._misma(otro)
        return Elem._raw(self.t, tuple(b - a for a, b in zip(self.v, otro.v)))

    def __mul__(self, otro) -> "Elem":
        otro = self._misma(otro)
        return Elem._raw(self.t, self.t.multiplica(self.v, otro.v))

    __rmul__ = __mul__

    def __truediv__(self, otro) -> "Elem":
        otro = self._misma(otro)
        if not any(otro.v):
            raise ZeroDivisionError("elemento nulo")
        return Elem._raw(self.t, self.t.multiplica(self.v, otro.inversa().v))

    def __rtruediv__(self, otro) -> "Elem":
        # otro / self, y no (1/otro)·self: con otro = 2 y self = 1 eso daba 1/2
        return self._misma(otro) * self.inversa()

    def inversa(self) -> "Elem":
        """1/x: conjugación recursiva en la torre con respaldo por eliminación
        gaussiana sobre la tabla de multiplicación (para torres reducibles)."""
        if not any(self.v):
            raise ZeroDivisionError("no invertible")
        t = self.t
        fast = t._inv_vec(self.v)
        if fast is not None:
            return Elem._raw(t, fast)
        n = t._grado
        # Respaldo gaussiano: calcula cada columna x·eⱼ una sola vez (O(n) llamadas)
        f0 = Fraction(0)
        f1 = Fraction(1)
        cols = [
            t.multiplica(self.v, tuple(f1 if k == j else f0 for k in range(n)))
            for j in range(n)
        ]
        filas = [[cols[j][r] for j in range(n)] for r in range(n)]
        objetivo = [f0] * n
        objetivo[0] = f1
        for col in range(n):
            pivote = next((r for r in range(col, n) if filas[r][col] != 0), None)
            if pivote is None:
                raise ZeroDivisionError("no invertible")
            filas[col], filas[pivote] = filas[pivote], filas[col]
            objetivo[col], objetivo[pivote] = objetivo[pivote], objetivo[col]
            inv_piv = f1 / filas[col][col]
            filas[col] = [v * inv_piv for v in filas[col]]
            objetivo[col] *= inv_piv
            for r in range(n):
                if r != col and filas[r][col] != 0:
                    f = filas[r][col]
                    filas[r] = [a - f * b for a, b in zip(filas[r], filas[col])]
                    objetivo[r] -= f * objetivo[col]
        return Elem._raw(t, tuple(objetivo))

    def __pow__(self, n: int) -> "Elem":
        if not isinstance(n, int) or n < 0:
            raise ValueError("solo potencias enteras no negativas")
        acc = Elem.racional(self.t, 1)
        base_ = self
        while n:
            if n & 1:
                acc = acc * base_
            base_ = base_ * base_
            n >>= 1
        return acc

    def es_entero(self) -> bool:
        return all(c == 0 for c in self.v[1:])

    def a_fraccion(self) -> Fraction | None:
        return self.p if self.es_entero() else None
