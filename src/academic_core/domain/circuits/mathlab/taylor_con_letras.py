# SPDX-License-Identifier: MIT
"""Polinomios de Taylor de funciones con letras: (1 + x)ⁿ, e^(ax), 1/(a + x), √(a + x)…

No deriva n veces: opera con series cortadas (suma, producto, cociente y las
recurrencias que salen de y′ = u′·y para la exponencial, la potencia, el
logaritmo, el seno y el coseno). Los coeficientes son cuentas con las letras.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import limite_con_letras as L
from academic_core.domain.circuits.mathlab import mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab.contrato import unsupported
from academic_core.domain.circuits.mathlab.fracciones_con_letras import reducida

Serie = list[A.Expr]
_CERO, _UNO = A.Num(Fraction(0)), A.Num(Fraction(1))


def _n(k: int | Fraction) -> A.Expr:
    return A.Num(Fraction(k))


def _suma(ts: list[A.Expr]) -> A.Expr:
    ts = [t for t in ts if t != _CERO]
    if not ts:
        return _CERO
    out = ts[0]
    for t in ts[1:]:
        out = A.Add(out, t)
    return reducida(out)


def _por(a: A.Expr, b: A.Expr) -> A.Expr:
    return _CERO if _CERO in (a, b) else b if a == _UNO else a if b == _UNO else A.Mul(a, b)


class _Series:
    def __init__(self, var: str, centro: A.Expr, orden: int) -> None:
        self.var, self.centro, self.n = var, centro, orden
        self.positivas: list[A.Expr] = []                   # lo que tiene que ser > 0 en el centro

    def fija(self, e: A.Expr) -> Serie:
        return [e] + [_CERO] * self.n

    def producto(self, a: Serie, b: Serie) -> Serie:
        return [_suma([_por(a[i], b[k - i]) for i in range(k + 1)]) for k in range(self.n + 1)]

    def cociente(self, a: Serie, b: Serie) -> Serie:
        if b[0] == _CERO:
            raise unsupported("en el centro el denominador vale 0: ahí no hay polinomio de Taylor")
        q: Serie = []
        for k in range(self.n + 1):
            r = _suma([a[k]] + [A.Neg(_por(q[i], b[k - i])) for i in range(k) if _por(q[i], b[k - i]) != _CERO])
            q.append(_CERO if r == _CERO else reducida(A.Div(r, b[0])))
        return q

    def exponencial(self, u: Serie) -> Serie:
        y = [_UNO if u[0] == _CERO else A.Pow(A.Const("e"), u[0])]
        for k in range(1, self.n + 1):                      # y′ = u′·y
            y.append(_suma([_por(_por(_n(Fraction(j, k)), u[j]), y[k - j]) for j in range(1, k + 1)]))
        return y

    def seno_coseno(self, u: Serie, s: int) -> tuple[Serie, Serie]:
        """(sen, cos) con s = −1; (sh, ch) con s = 1."""
        nombres = ("sin", "cos") if s < 0 else ("sinh", "cosh")
        a, b = ([_CERO], [_UNO]) if u[0] == _CERO else ([A.Call(nombres[0], (u[0],))], [A.Call(nombres[1], (u[0],))])
        for k in range(1, self.n + 1):
            du = [_por(_n(Fraction(j, k)), u[j]) for j in range(1, k + 1)]
            x = _suma([_por(d, b[k - j]) for j, d in enumerate(du, 1)])
            y = _suma([_por(d, a[k - j]) for j, d in enumerate(du, 1)])
            a.append(x)
            b.append(y if s > 0 or y == _CERO else reducida(A.Neg(y)))
        return a, b

    def logaritmo(self, u: Serie) -> Serie:
        if mvexpr_walk.variables(u[0]):
            self.positivas.append(u[0])
        return self._integra(self.cociente(self._deriva(u), u), _CERO if u[0] == _UNO else A.Call("ln", (u[0],)))

    def _deriva(self, u: Serie) -> Serie:
        return [_CERO if u[k + 1] == _CERO else reducida(_por(_n(k + 1), u[k + 1])) for k in range(self.n)] + [_CERO]

    def _integra(self, u: Serie, y0: A.Expr) -> Serie:
        return [y0] + [_CERO if u[k] == _CERO else reducida(_por(_n(Fraction(1, k + 1)), u[k])) for k in range(self.n)]

    def potencia(self, u: Serie, p: A.Expr, y0: A.Expr | None = None) -> Serie:
        if u[0] == _CERO:
            raise unsupported("en el centro la base de la potencia vale 0: ahí no hay polinomio de Taylor")
        entero = isinstance(p, A.Num) and p.value.denominator == 1
        if mvexpr_walk.variables(u[0]) and not entero:
            self.positivas.append(u[0])
        y = [y0 or (_UNO if u[0] == _UNO else reducida(A.Pow(u[0], p)))]
        for k in range(1, self.n + 1):                      # u·y′ = p·u′·y
            r = _suma([_por(_por(reducida(A.Sub(_por(_n(Fraction(j, k)), p), _n(Fraction(k - j, k)))), u[j]), y[k - j]) for j in range(1, k + 1) if u[j] != _CERO])
            y.append(_CERO if r == _CERO else reducida(A.Div(r, u[0])))
        return y

    def de(self, e: A.Expr) -> Serie:
        if self.var not in mvexpr_walk.variables(e):
            return self.fija(e)
        if isinstance(e, A.Sym):
            return ([self.centro, _UNO] + [_CERO] * self.n)[:self.n + 1]
        if isinstance(e, A.Neg):
            return [_CERO if c == _CERO else reducida(A.Neg(c)) for c in self.de(e.arg)]
        if isinstance(e, (A.Add, A.Sub)):
            a, b = self.de(e.left), self.de(e.right)
            return [_suma([x, y if isinstance(e, A.Add) or y == _CERO else A.Neg(y)]) for x, y in zip(a, b)]
        if isinstance(e, A.Mul):
            return self.producto(self.de(e.left), self.de(e.right))
        if isinstance(e, A.Div):
            return self.cociente(self.de(e.left), self.de(e.right))
        if isinstance(e, A.Root):
            u = self.de(e.radicand)
            return self.potencia(u, _n(Fraction(1, e.degree)), _UNO if u[0] == _UNO else A.Root(e.degree, u[0]))
        if isinstance(e, A.Pow):
            if self.var in mvexpr_walk.variables(e.exponent):
                k = self.de(e.exponent)
                return self.exponencial(k if e.base == A.Const("e") else self.producto(k, self.logaritmo(self.de(e.base))))
            if isinstance(e.exponent, A.Num) and e.exponent.value.denominator == 1 and 0 <= e.exponent.value <= 12:
                out, u = self.fija(_UNO), self.de(e.base)
                for _ in range(int(e.exponent.value)):
                    out = self.producto(out, u)
                return out
            return self.potencia(self.de(e.base), e.exponent)
        if isinstance(e, A.Call) and len(e.args) == 1:
            u = self.de(e.args[0])
            if e.name == "exp":
                return self.exponencial(u)
            if e.name == "ln":
                return self.logaritmo(u)
            if e.name in ("sin", "cos", "tan"):
                s, c = self.seno_coseno(u, -1)
                return s if e.name == "sin" else c if e.name == "cos" else self.cociente(s, c)
            if e.name in ("sinh", "cosh", "tanh"):
                s, c = self.seno_coseno(u, 1)
                return s if e.name == "sinh" else c if e.name == "cosh" else self.cociente(s, c)
            if e.name == "atan":
                abajo = self.producto(u, u)
                abajo[0] = _suma([_UNO, abajo[0]])
                return self._integra(self.cociente(self._deriva(u), abajo), _CERO if u[0] == _CERO else A.Call("atan", (u[0],)))
        raise unsupported(f"no sé desarrollar con letras {mvexpr_presentacion.pretty(e)}")


def polinomio(f: A.Expr, var: str, centro: A.Expr, orden: int) -> tuple[A.Expr, Serie, list[str]]:
    """(Pₙ, sus coeficientes, condiciones de las letras)."""
    if not 0 <= orden <= 8:
        raise unsupported("con letras, el desarrollo llega hasta el orden 8")
    s = _Series(var, centro, orden)
    cs = s.de(f)
    h = A.Sym(var) if centro == _CERO else A.Sub(A.Sym(var), centro)
    out: A.Expr | None = None
    for k, c in enumerate(cs):
        if c == _CERO:
            continue
        negado = isinstance(c, A.Neg) or isinstance(c, A.Num) and c.value < 0
        m = c.arg if isinstance(c, A.Neg) else A.Num(-c.value) if negado else c
        t = m if k == 0 else _por(m, h if k == 1 else A.Pow(h, _n(k)))
        out = (A.Neg(t) if negado else t) if out is None else (A.Sub if negado else A.Add)(out, t)
    return out or _CERO, cs, list(dict.fromkeys(f"Si {mvexpr_presentacion.pretty(u.base)} ≠ 0" if isinstance(u, A.Pow) and isinstance(u.exponent, A.Num) and u.exponent.value % 2 == 0
                                          else f"Si {mvexpr_presentacion.pretty(u)} > 0" for u in s.positivas))


def comprueba(f: A.Expr, p: A.Expr, var: str, centro: A.Expr, orden: int) -> bool:
    """f − Pₙ se divide al menos por 2ⁿ⁺¹ al acercarse la mitad al centro, con números en las letras. No usa los coeficientes."""
    letras = sorted((mvexpr_walk.variables(f) | mvexpr_walk.variables(centro)) - {var})
    vistos = 0
    for env in L._entornos(letras):
        c = L._valor(centro, env)
        if c is None:
            continue
        for h in (0.08, -0.08):
            es = []
            for paso in (h, h / 2):
                donde = {**env, var: c + paso}
                a, b = L._valor(f, donde), L._valor(p, donde)
                if a is None or b is None:
                    break
                es.append((abs(a - b), 1e-13 * (1 + abs(a))))
            if len(es) < 2:
                continue
            (e1, _), (e2, ruido) = es
            if e2 > 50 * ruido and e1 < e2 * 2 ** (orden + 0.6):
                return False
            vistos += 1
    return vistos >= 4


__all__ = ["comprueba", "polinomio"]
