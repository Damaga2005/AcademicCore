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

    __slots__ = ("a", "radicandos", "_clave", "_sub")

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

    @property
    def profundidad(self) -> int:
        return len(self.radicandos)

    @property
    def grado(self) -> int:
        return 1 << self.profundidad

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
        if self.profundidad == 1:
            # ℚ(√a): (p+q√a)(P+Q√a) = (pP + qQ·a) + (pQ + qP)√a. El caso base va
            # aquí y no en «len(v) == 1» porque la torre trivial —solo ℚ— no es
            # una Torre: toda Torre tiene al menos √a.
            return (v[0] * w[0] + v[1] * w[1] * self.a, v[0] * w[1] + v[1] * w[0])
        h = self.grado // 2
        baja = self.sub(self.profundidad - 1)
        d = self.radicandos[-1]
        vlo, vhi = v[:h], v[h:]
        wlo, whi = w[:h], w[h:]
        p_lo = baja.multiplica(vlo, wlo)
        # lo de g_d es v_lo·w_hi + v_hi·w_lo, una SUMA de dos productos; anidarlos
        # multiplicando uno por otro da (v_lo·w_hi)·(v_hi·w_lo), que no es lo mismo
        # y sale con las componentes altas a cero
        p_hi = [baja.multiplica(vlo, whi)[i] + baja.multiplica(vhi, wlo)[i]
                for i in range(h)]
        p_dd = baja.multiplica(baja.multiplica(d, vhi), whi)
        return tuple(p_lo[i] + p_dd[i] for i in range(h)) + tuple(p_hi)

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
        self.v = tuple(Fraction(c) for c in coefs) + (Fraction(0),) * (torre.grado - len(coefs))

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

    def _misma(self, otro) -> None:
        otro = self._promueve(otro)
        if self.t != otro.t:
            raise ValueError(f"cuerpos distintos: {self.t} y {otro.t}")

    def __add__(self, otro) -> "Elem":
        self._misma(otro)
        otro = self._promueve(otro)
        return Elem(self.t, *(a + b for a, b in zip(self.v, otro.v)))

    __radd__ = __add__

    def __neg__(self) -> "Elem":
        return Elem(self.t, *(-c for c in self.v))

    def __sub__(self, otro) -> "Elem":
        return self + (-self._promueve(otro))

    def __rsub__(self, otro) -> "Elem":
        return (-self) + self._promueve(otro)

    def __mul__(self, otro) -> "Elem":
        self._misma(otro)
        otro = self._promueve(otro)
        return Elem(self.t, *self.t.multiplica(self.v, otro.v))

    __rmul__ = __mul__

    def __truediv__(self, otro) -> "Elem":
        otro = self._promueve(otro)
        if not bool(otro):
            raise ZeroDivisionError("elemento nulo")
        return self * otro.inversa()

    def __rtruediv__(self, otro) -> "Elem":
        # otro / self, y no (1/otro)·self: con otro = 2 y self = 1 eso daba 1/2
        return self._promueve(otro) * self.inversa()

    def inversa(self) -> "Elem":
        """1/x, por eliminación gaussiana sobre la tabla de multiplicación.

        Es la parte que más se gana con no escribir fórmulas a mano: la matriz
        sale de la misma multiplicación que ya está probada, así que aquí no hay
        ningún signo que pueda quedar cambiado. Si la torre es de grado 8 son
        ocho ecuaciones con ocho incógnitas, todas racionales.
        """
        if not bool(self):
            raise ZeroDivisionError("no invertible")
        t = self.t
        n = t.grado
        # x·(Σ cᵣ·eᵣ) = Σ cᵣ·(x·eᵣ), así que la fila r de la matriz buscada son
        # los coeficientes de eᵣ dentro de x·eⱼ: la transpuesta de «x·eᵣ es la
        # columna r». Confundir las dos hace que la eliminación resuelva otro
        # sistema y todo lo no trivial salte como no invertible.
        filas = []
        for r in range(n):
            filas.append([t.multiplica(self.v, tuple(Fraction(1) if k == j else Fraction(0)
                                                     for k in range(n)))[r]
                          for j in range(n)])
        objetivo = [Fraction(0)] * n
        objetivo[0] = Fraction(1)
        for col in range(n):
            pivote = next((r for r in range(col, n) if filas[r][col] != 0), None)
            if pivote is None:
                raise ZeroDivisionError("no invertible")
            filas[col], filas[pivote] = filas[pivote], filas[col]
            objetivo[col], objetivo[pivote] = objetivo[pivote], objetivo[col]
            inv_piv = 1 / filas[col][col]
            filas[col] = [v * inv_piv for v in filas[col]]
            objetivo[col] *= inv_piv
            for r in range(n):
                if r != col and filas[r][col] != 0:
                    f = filas[r][col]
                    filas[r] = [a - f * b for a, b in zip(filas[r], filas[col])]
                    objetivo[r] -= f * objetivo[col]
        return Elem(t, *objetivo)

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
