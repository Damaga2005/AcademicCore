# SPDX-License-Identifier: MIT
"""ML-12 (§5.1): distributions with AREA — Dirac deltas, their derivatives, and steps.

A distribution here is an ordinary piecewise function plus a finite list of
impulses ``A·δ⁽ᵏ⁾(t − t₀)`` (k = 0 is the delta, k = 1 the doublet δ′, …). That is
what Signals and Systems needs: the derivative of a function with jumps (each jump
becomes a delta whose area is the jump), the derivative of a delta, the sifting
property and its Leibniz form for δ⁽ᵏ⁾, ``δ⁽ᵏ⁾(a·t − b) = δ⁽ᵏ⁾(t − b/a)/(aᵏ·|a|)``,
``δ(g(t)) = Σ δ(t − tᵢ)/|g′(tᵢ)|`` over the simple real roots of g, steps of a
non-linear argument (``u(t² − 1)``), products of steps and ``δ·u``, convolution with
deltas, integrals that cross impulses, and the Fourier transform of a train.

Positions are EXACT: rational or algebraic (``δ(t² − 2)`` sits at ``±√2``), kept as
expressions and ordered by their value.

Input text is a sum of terms; each term is a product of ordinary factors, any
number of ``u(...)``/``escalon(...)`` and at most one ``delta(...)``, ``delta'(...)``,
``delta''(...)``… Refused, with the reason: two deltas in one product, a delta inside
another function or in a denominator, ``δ(g)`` at a multiple root of g (not defined),
``δ⁽ᵏ⁾(g)`` with k ≥ 1 and g non-linear, a step evaluated exactly at its jump under a
delta (``δ(t)·u(t)``) unless the convention ``u(0)`` is declared.

Second paths: the jumps and the impulse areas are recomputed by evaluating each
side of the breakpoint; the integral of the derivative is checked against the
increment of the function (fundamental theorem with the impulses counted).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

#: two exact positions closer than this are the same point
PROXIMIDAD = 1e-12
#: highest derivative of δ accepted
MAX_ORDEN = 4


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# exact positions
# ---------------------------------------------------------------------------


class Punto:
    """An exact real position (``1/2``, ``sqrt(2)``), ordered by its value."""

    __slots__ = ("expr", "x", "aproximado")

    def __init__(self, valor, aproximado: bool = False):
        self.aproximado = aproximado
        if isinstance(valor, Punto):
            self.expr, self.x, self.aproximado = valor.expr, valor.x, valor.aproximado
            return
        expr = valor if isinstance(valor, mx.Expr) else mx.num(Fraction(valor))
        x = mx.valor_real(expr, {})
        if x is None:
            raise _error("BAD_INPUT", f"«{mx.text(expr)}» no es un número real")
        exacto = mx.exact_value(expr)
        self.expr = mx.num(exacto) if exacto is not None else expr
        self.x = float(x)

    @property
    def racional(self) -> Fraction | None:
        return None if self.aproximado else mx.exact_value(self.expr)

    def mas(self, d: Fraction) -> "Punto":
        if self.aproximado:
            return Punto(mx.Num(Fraction(self.x) + d), aproximado=True)
        q = self.racional
        return Punto(q + d) if q is not None else Punto(mx.Add(self.expr, mx.num(d)))

    def __eq__(self, otro) -> bool:
        if not isinstance(otro, Punto):
            try:
                otro = Punto(otro)
            except Exception:  # noqa: BLE001
                return NotImplemented
        return abs(self.x - otro.x) <= PROXIMIDAD * max(1.0, abs(self.x))

    def __hash__(self) -> int:
        return hash(round(self.x, 9))

    def __lt__(self, otro) -> bool:
        return self != otro and self.x < Punto(otro).x

    def __le__(self, otro) -> bool:
        return self == otro or self.x < Punto(otro).x

    def __gt__(self, otro) -> bool:
        return self != otro and self.x > Punto(otro).x

    def __ge__(self, otro) -> bool:
        return self == otro or self.x > Punto(otro).x

    def __str__(self) -> str:
        return f"≈{self.x:.12g}" if self.aproximado else mx.text(self.expr)

    __repr__ = __str__


# ---------------------------------------------------------------------------
# the object
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tramo:
    desde: Punto | None        # None = −∞
    hasta: Punto | None        # None = +∞
    expr: mx.Expr

    def contiene(self, x: float) -> bool:
        return (self.desde is None or self.desde.x < x) and (self.hasta is None or x < self.hasta.x)


@dataclass(frozen=True)
class Impulso:
    posicion: Punto
    area: mx.Expr
    orden: int = 0          # 0: δ, 1: δ′, …


_PRIMAS = {0: "", 1: "′", 2: "″", 3: "‴"}


def _primas(k: int) -> str:
    return _PRIMAS.get(k, f"⁽{k}⁾")


@dataclass(frozen=True)
class Distribucion:
    var: str
    tramos: tuple[Tramo, ...] = ()               # disjoint, sorted, zero outside
    impulsos: tuple[Impulso, ...] = ()           # sorted by (position, order)

    def texto(self) -> str:
        partes = []
        for t in self.tramos:
            if _es_cero(t.expr):
                continue
            a = "−∞" if t.desde is None else str(t.desde)
            b = "+∞" if t.hasta is None else str(t.hasta)
            partes.append(f"{mx.text(t.expr)} en ({a}, {b})")
        for imp in self.impulsos:
            delta = f"δ{_primas(imp.orden)}({_desplazado(self.var, imp.posicion)})"
            if imp.posicion.aproximado:
                a = mx.valor_real(imp.area, {})
                partes.append(f"≈{a:.10g}·{delta}")
                continue
            v = mx.exact_value(imp.area)
            if v == 1:
                partes.append(delta)
            elif v == -1:
                partes.append("−" + delta)
            else:
                partes.append(f"{_texto_area(imp.area)}·{delta}")
        return " + ".join(partes).replace("+ −", "− ") if partes else "0"

    @property
    def aproximada(self) -> bool:
        """Some position is only known numerically (a root isolated by Sturm)."""
        return any(i.posicion.aproximado for i in self.impulsos) or any(
            p is not None and p.aproximado for t in self.tramos for p in (t.desde, t.hasta))

    def ordinaria(self, t) -> mx.Expr | None:
        x = Punto(t).x
        for tramo in self.tramos:
            if tramo.contiene(x):
                return tramo.expr
        return None


def _desplazado(var: str, t0: Punto) -> str:
    q = t0.racional
    if q is not None:
        if q == 0:
            return var
        return f"{var} − {q}" if q > 0 else f"{var} + {-q}"
    texto = str(t0)
    if t0.aproximado:
        return f"{var} − ({texto})"
    if texto.startswith("-"):
        return f"{var} + {texto[1:]}"
    return f"{var} − {texto}"


def _texto_area(area: mx.Expr) -> str:
    texto = mx.text(area)
    v = mx.exact_value(area)
    if v is not None and v.denominator == 1:
        return texto
    return texto if isinstance(area, (mx.Sym, mx.Const)) else f"({texto})"


def _es_cero(e: mx.Expr) -> bool:
    v = mx.exact_value(e)
    if v is not None:
        return v == 0
    if mx.variables(e):
        return False
    z = mx.evaluate(e)
    return z is not None and abs(z) < 1e-14


def _limpio(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import limite as LM

    return LM._limpio(e)


def _suma(a: mx.Expr, b: mx.Expr) -> mx.Expr:
    if _es_cero(a):
        return b
    if _es_cero(b):
        return a
    return _limpio(mx.Add(a, b))


def _en(e: mx.Expr, var: str, t0: Punto) -> mx.Expr:
    return _limpio(mx.substitute(e, var, t0.expr))


# ---------------------------------------------------------------------------
# reading the text
# ---------------------------------------------------------------------------


_DISTRIBUCION = re.compile(r"(delta|δ|u|escalon|heaviside)\s*('*)\s*\(", re.IGNORECASE)

# El escalón se escribe u(...) dentro de expr, pero mx.parse no conoce u como
# función (u es una variable muda legítima en los cambios de variable). Esta
# reescritura se aplica solo donde el sentido es inequívoco: la f de una
# convolución con impulsos, donde f es una señal y no lleva variables mudas.
_ESCALON_U = re.compile(r"(?<![A-Za-z_0-9])[uU]\s*\(")


def normaliza_escalon(texto: str) -> str:
    """u(...) / U(...) -> escalon(...), el resto del texto sin tocar."""
    return _ESCALON_U.sub("escalon(", texto)


def _terminos(texto: str) -> list[tuple[int, str]]:
    """Split at top-level + and − (keeping the sign)."""
    salida, nivel, actual, signo = [], 0, "", 1
    previo = ""
    for ch in texto:
        if ch == "(":
            nivel += 1
        elif ch == ")":
            nivel -= 1
        if nivel == 0 and ch in "+-" and previo not in ("", "*", "/", "^", "(", "e", "E"):
            if actual.strip():
                salida.append((signo, actual))
            signo, actual = (1 if ch == "+" else -1), ""
        elif nivel == 0 and ch in "+-" and previo == "":
            signo = 1 if ch == "+" else -1
        else:
            actual += ch
        if not ch.isspace():
            previo = ch
    if actual.strip():
        salida.append((signo, actual))
    return salida


def _factores_producto(termino: str) -> list[str]:
    """Factores de un término separados por «*» de primer nivel (el «/» queda pegado)."""
    out, nivel, actual = [], 0, ""
    for ch in termino:
        if ch == "(":
            nivel += 1
        elif ch == ")":
            nivel -= 1
        if nivel == 0 and ch == "*":
            out.append(actual.strip())
            actual = ""
            continue
        actual += ch
    out.append(actual.strip())
    return out


def _expandir(texto: str, profundidad: int = 0) -> str:
    """Desarrolla productos por sumas entre paréntesis que contienen u o δ:
    3*(u(t-1) - u(t-2)) → 3*u(t-1) - 3*u(t-2) (2026-12-07). Lo demás no se toca."""
    if profundidad > 8:
        raise _no("expresión demasiado anidada")
    salida = []
    for signo, termino in _terminos(texto):
        opciones = [(signo, [])]                 # (signo, factores)
        for fac in _factores_producto(termino):
            neg = 1
            f = fac
            while f.startswith("-"):
                neg, f = -neg, f[1:].strip()
            if f.startswith("(") and f.endswith(")") and _argumento(f, 1)[1] == len(f) \
                    and _DISTRIBUCION.search(f):
                interior = _expandir(f[1:-1], profundidad + 1)
                partes = _terminos(interior)
                if len(partes) > 1 or (partes and partes[0][0] < 0):
                    opciones = [(sg * neg * sp, fs + [tp.strip()])
                                for sg, fs in opciones for sp, tp in partes]
                    continue
                f = interior
            opciones = [(sg * neg, fs + [f]) for sg, fs in opciones]
        for sg, fs in opciones:
            salida.append(("- " if sg < 0 else "+ ") + "*".join(fs))
    texto_out = " ".join(salida).strip()
    return texto_out[2:] if texto_out.startswith("+ ") else texto_out


def _argumento(texto: str, inicio: int) -> tuple[str, int]:
    nivel = 1
    i = inicio
    while i < len(texto) and nivel:
        if texto[i] == "(":
            nivel += 1
        elif texto[i] == ")":
            nivel -= 1
        i += 1
    if nivel:
        raise _error("PARSE_ERROR", "paréntesis sin cerrar")
    return texto[inicio:i - 1], i


def _polinomio(arg: str, var: str):
    from academic_core.domain.circuits.mathlab import poly as P

    e = mx.parse(arg)
    if set(mx.variables(e)) - {var}:
        raise _no(f"el argumento «{arg}» solo puede depender de {var}")
    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        p = None
    if p is None or any(set(dict(m)) - {var} for m in p):
        raise _no(f"el argumento «{arg}» tiene que ser un polinomio en {var} con "
                  "coeficientes racionales")
    return e, p


def _lineal_exacto(arg: str, var: str) -> tuple[Fraction, mx.Expr] | None:
    """arg = a·t + c con a racional ≠ 0 y c constante exacta cualquiera (t − π)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import limite as LM

    try:
        e = mx.parse(arg)
        if set(mx.variables(e)) - {var}:
            return None
        a = LM._limpio(DM.differentiate(e, var))
        c = LM._limpio(mx.substitute(e, var, mx.num(Fraction(0))))
    except Exception:  # noqa: BLE001
        return None
    av = mx.exact_value(a)
    if av is None or av == 0 or mx.variables(c) or mx.valor_real(c, {}) is None:
        return None
    return Fraction(av), c


def _lineal(p, var: str) -> tuple[Fraction, Fraction] | None:
    a, c = Fraction(0), Fraction(0)
    for mono, coef in p.items():
        if mono == ():
            c = Fraction(coef)
        elif mono == ((var, 1),):
            a = Fraction(coef)
        else:
            return None
    return (a, c) if a != 0 else None


def _raices_reales(p, var: str, arg: str) -> list[tuple[Punto, int]]:
    """ALL real roots with multiplicity: exact when possible; otherwise isolated by
    Sturm's theorem (the count is exact) and given as approximate positions."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    coefs = RZ._polinomio_de(mx.parse(arg), var)
    if coefs is None:
        raise _no(f"«{arg}» no es un polinomio con coeficientes racionales")
    salida = []
    for r in RZ.raices_polinomio(coefs).raices:
        punto = Punto(r.valor) if r.exacta else Punto(mx.Num(Fraction(r.x)), aproximado=True)
        salida.append((punto, r.multiplicidad))
    return sorted(salida, key=lambda rm: rm[0].x)


def _positivo(e: mx.Expr, var: str, arg: str) -> list[tuple[Punto | None, Punto | None]]:
    """The open intervals where the polynomial is > 0 — sign tested between roots."""
    general = _lineal_exacto(arg, var)
    if general is not None:
        a, c = general
        t0 = Punto(_limpio(mx.Div(mx.Neg(c), mx.num(a))))
        return [(t0, None)] if a > 0 else [(None, t0)]
    _, p = _polinomio(arg, var)
    raices = [r for r, _ in _raices_reales(p, var, arg)]
    if not mx.variables(e):
        v = mx.valor_real(e, {})
        return [(None, None)] if v is not None and v > 0 else []
    bordes: list[Punto | None] = [None] + raices + [None]
    salida = []
    for a, b in zip(bordes, bordes[1:]):
        if a is None and b is None:
            x = 0.0
        elif a is None:
            x = b.x - 1
        elif b is None:
            x = a.x + 1
        else:
            x = (a.x + b.x) / 2
        v = mx.valor_real(e, {var: x})
        if v is not None and v > 0:
            if salida and salida[-1][1] is not None and a is not None and salida[-1][1] == a:
                # a root of even multiplicity: the sign does not change, but u(0) there
                # is a single point, irrelevant for an ordinary function
                salida[-1] = (salida[-1][0], b)
            else:
                salida.append((a, b))
    return salida


def _interseca(A, B):
    salida = []
    for a0, a1 in A:
        for b0, b1 in B:
            lo = a0 if b0 is None else b0 if a0 is None else max(a0, b0, key=lambda p: p.x)
            hi = a1 if b1 is None else b1 if a1 is None else min(a1, b1, key=lambda p: p.x)
            if lo is None or hi is None or lo < hi:
                salida.append((lo, hi))
    return salida


def _escalon_en(arg: str, var: str, t0: Punto, u0: Fraction | None) -> Fraction:
    e = mx.parse(arg) if _lineal_exacto(arg, var) is not None else _polinomio(arg, var)[0]
    v = mx.valor_real(e, {var: t0.x})
    g_exacto = mx.exact_value(mx.substitute(e, var, t0.expr))
    if g_exacto == 0 or (g_exacto is None and v is not None and abs(v) < 1e-12):
        if u0 is None:
            raise _error("AMBIGUOUS", f"la delta en {var} = {t0} cae justo en el salto de "
                                      f"u({arg}): declara u(0) (0, 1/2 o 1)")
        return u0
    return Fraction(1) if v > 0 else Fraction(0)


def _derivadas(coef: mx.Expr, var: str, k: int) -> list[mx.Expr]:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    salida = [coef]
    for _ in range(k):
        salida.append(_limpio(DM.differentiate(salida[-1], var)))
    return salida


def _cribar(coef: mx.Expr, var: str, t0: Punto, k: int, escala: mx.Expr,
            trace: Trace) -> list[Impulso]:
    """f(t)·δ⁽ᵏ⁾(t − t₀) = Σⱼ (−1)ʲ·C(k, j)·f⁽ʲ⁾(t₀)·δ⁽ᵏ⁻ʲ⁾(t − t₀) (Leibniz)."""
    if not mx.depends(coef, var):
        return [Impulso(t0, _limpio(mx.Mul(coef, escala)), k)]
    derivadas = _derivadas(coef, var, k)
    salida = []
    for j in range(k + 1):
        valor = mx.substitute(derivadas[j], var, t0.expr)
        if mx.evaluate(valor) is None:
            raise _error("UNDEFINED", f"el coeficiente de δ (o su derivada {j}ª) no existe "
                                      f"en {var} = {t0}")
        area = _limpio(mx.Mul(mx.num((-1) ** j * math.comb(k, j)), mx.Mul(valor, escala)))
        if not _es_cero(area):
            salida.append(Impulso(t0, area, k - j))
    ley = ("f(t)·δ(t − t₀) = f(t₀)·δ(t − t₀)" if k == 0 else
           "f·δ⁽ᵏ⁾(t − t₀) = Σ (−1)ʲ C(k,j) f⁽ʲ⁾(t₀) δ⁽ᵏ⁻ʲ⁾(t − t₀)")
    trace.regla("delta.criba", f"{mx.text(coef)}·δ{_primas(k)}({_desplazado(var, t0)}) → "
                               + " + ".join(f"({mx.text(i.area)})·δ{_primas(i.orden)}"
                                            for i in salida),
                why=f"propiedad de cribado: {ley}")
    return salida


def _delta_de_g(e: mx.Expr, var: str, arg: str, k: int, trace: Trace) -> list[Impulso]:
    """δ⁽ᵏ⁾(g(t)) for g with simple real roots.

    δ(g) = Σ δ(t − tᵢ)/|g′(tᵢ)|, and since d/dt δ⁽ʲ⁾(g) = g′·δ⁽ʲ⁺¹⁾(g),
    δ⁽ʲ⁺¹⁾(g) = (1/g′)·d/dt δ⁽ʲ⁾(g): each step differentiates the impulses and
    multiplies by 1/g′ (smooth at simple roots) with the Leibniz sifting rule.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    dg = _limpio(DM.differentiate(e, var))
    base: list[Impulso] = []
    for r, mult in _raices_reales(None, var, arg):
        if mult > 1:
            raise _error("UNDEFINED", f"δ({arg}): {r} es raíz múltiple de g y allí "
                                      "δ(g) no está definida (g′ = 0)")
        pendiente = _limpio(mx.substitute(dg, var, r.expr))
        valor = mx.valor_real(pendiente, {})
        # |g′(tᵢ)| exactly: the sign is known from the value, so no abs() is left
        modulo = pendiente if valor > 0 else _limpio(mx.Neg(pendiente))
        base.append(Impulso(r, _limpio(mx.Div(mx.num(1), modulo)), 0))
    trace.regla("delta.composicion",
                f"δ({arg}) = " + (" + ".join(f"δ({_desplazado(var, i.posicion)})·"
                                            f"{mx.text(i.area)}" for i in base) or "0"),
                why="δ(g(t)) = Σ δ(t − tᵢ)/|g′(tᵢ)| sobre las raíces reales simples de g")
    inversa = _limpio(mx.Div(mx.num(1), dg))
    for j in range(k):
        siguiente: list[Impulso] = []
        for imp in base:
            siguiente.extend(_cribar(inversa, var, imp.posicion, imp.orden + 1, imp.area, trace))
        base = siguiente
        trace.regla("delta.composicion_derivada",
                    f"δ{_primas(j + 1)}({arg}) = (1/g′)·d/dt δ{_primas(j)}({arg})",
                    why="d/dt δ⁽ʲ⁾(g(t)) = g′(t)·δ⁽ʲ⁺¹⁾(g(t)) (regla de la cadena)")
    return base


def leer(texto: str, var: str = "t", trace: Trace | None = None,
         u0: Fraction | None = None) -> Distribucion:
    """``u0`` is the declared value of the step at its jump, needed only when a
    delta sits exactly there (δ(t)·u(t))."""
    trace = trace if trace is not None else Trace()
    piezas: list[Tramo] = []
    impulsos: list[Impulso] = []
    for signo, termino in _terminos(_expandir(texto.replace("**", "^"))):
        encontrados = list(_DISTRIBUCION.finditer(termino))
        deltas = [m for m in encontrados if m.group(1).lower() in ("delta", "δ")]
        if len(deltas) > 1:
            raise _no(f"«{termino}» multiplica dos deltas: δ·δ no está definido")
        escalones, delta = [], None
        resto, cursor = "", 0
        for m in encontrados:
            if m.start() < cursor:
                raise _no(f"en «{termino}» hay una δ o una u dentro de otra")
            arg, fin = _argumento(termino, m.end())
            antes = termino[cursor:m.start()]
            nivel_previo = termino[:m.start()].count("(") - termino[:m.start()].count(")")
            izquierda = termino[:m.start()].rstrip()
            derecha = termino[fin:].lstrip()
            if (nivel_previo or (izquierda and not izquierda.endswith("*"))
                    or (derecha and not derecha.startswith(("*", "/")))):
                raise _no(f"en «{termino}» la δ o la u tiene que ser un factor que multiplica; "
                          "dentro de otra función o dividiendo no es una distribución")
            primas = len(m.group(2))
            nombre = m.group(1).lower()
            if nombre not in ("delta", "δ") and primas:
                raise _no("u′ es δ: escríbelo como delta")
            if nombre in ("delta", "δ"):
                delta = (arg, primas)
            else:
                escalones.append(arg)
            resto += antes + "1"
            cursor = fin
        resto += termino[cursor:]
        resto = re.sub(r"(?<![\w.^])1\s*\*\s*", "", resto).strip()
        resto = re.sub(r"\*\s*1(?![\w.^])", "", resto).strip() or "1"
        if resto.startswith(("*", "/")):
            resto = "1" + resto
        coef = mx.parse(resto)
        if signo < 0:
            coef = mx.Neg(coef)
        if delta is None:
            zonas = [(None, None)]
            for arg in escalones:
                e = (mx.parse(arg) if _lineal_exacto(arg, var) is not None
                     else _polinomio(arg, var)[0])
                zonas = _interseca(zonas, _positivo(e, var, arg))
            piezas.extend(Tramo(a, b, coef) for a, b in zonas)
            continue
        arg, k = delta
        if k > MAX_ORDEN:
            raise _no(f"δ de orden {k} > {MAX_ORDEN}")
        general = _lineal_exacto(arg, var)
        if general is not None:
            a, c = general
            lineal = (a, c)
            t0 = Punto(_limpio(mx.Div(mx.Neg(c), mx.num(a))))
        else:
            e, p = _polinomio(arg, var)
            lineal = _lineal(p, var)
            if lineal is not None:
                a, c = lineal
                t0 = Punto(-c / a)
        if lineal is not None:
            base = [Impulso(t0, mx.num(Fraction(1) / (a ** k * abs(a))), k)]
            if a != 1:
                trace.regla("delta.escala",
                            f"δ{_primas(k)}({arg}) = δ{_primas(k)}({_desplazado(var, t0)})"
                            f"·{Fraction(1) / (a ** k * abs(a))}",
                            why="δ⁽ᵏ⁾(a·t − b) = δ⁽ᵏ⁾(t − b/a)/(aᵏ·|a|): el área se reparte al "
                                "comprimir y cada derivada saca un factor a")
        else:
            base = _delta_de_g(e, var, arg, k, trace)
        for imp in base:
            factor = Fraction(1)
            for arg_u in escalones:
                factor *= _escalon_en(arg_u, var, imp.posicion, u0)
            if escalones:
                trace.regla("delta.escalon", f"los escalones valen {factor} en "
                                             f"{var} = {imp.posicion}",
                            why="la delta solo ve el valor de los demás factores en su punto")
            if factor == 0:
                continue
            impulsos.extend(_cribar(coef, var, imp.posicion, imp.orden,
                                    _limpio(mx.Mul(mx.num(factor), imp.area)), trace))
    return _normalizar(var, piezas, impulsos)


def _normalizar(var: str, piezas, impulsos) -> Distribucion:
    cortes = sorted({x for p in piezas for x in (p.desde, p.hasta) if x is not None},
                    key=lambda p: p.x)
    bordes: list[Punto | None] = [None] + cortes + [None]
    tramos = []
    for i in range(len(bordes) - 1):
        a, b = bordes[i], bordes[i + 1]
        if a is not None and b is not None:
            medio = (a.x + b.x) / 2
        elif a is None and b is None:
            medio = 0.0
        elif a is None:
            medio = b.x - 1
        else:
            medio = a.x + 1
        total: mx.Expr = mx.num(0)
        for p in piezas:
            if p.contiene(medio):
                total = _suma(total, p.expr)
        tramos.append(Tramo(a, b, total))
    juntos: dict[tuple[Punto, int], mx.Expr] = {}
    for imp in impulsos:
        clave = (imp.posicion, imp.orden)
        juntos[clave] = _suma(juntos.get(clave, mx.num(0)), imp.area)
    lista = sorted(((p, k, a) for (p, k), a in juntos.items() if not _es_cero(a)),
                   key=lambda pka: (pka[0].x, -pka[1]))
    return Distribucion(var, _fusionar(tramos), tuple(Impulso(p, a, k) for p, k, a in lista))


# ---------------------------------------------------------------------------
# operations
# ---------------------------------------------------------------------------


def _lado(tramo: Tramo, var: str, t0: Punto) -> mx.Expr:
    valor = mx.substitute(tramo.expr, var, t0.expr)
    if mx.evaluate(valor) is None:
        raise _no(f"la función no tiene límite finito en {var} = {t0}: el salto no es un "
                  "número y la derivada no es una delta con área")
    return valor


def derivada(D: Distribucion, trace: Trace | None = None) -> Distribucion:
    """Ordinary derivative on each piece, a delta of area «jump» at each break, and
    each δ⁽ᵏ⁾ becomes δ⁽ᵏ⁺¹⁾."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    trace = trace if trace is not None else Trace()
    tramos = tuple(Tramo(t.desde, t.hasta, _limpio(DM.differentiate(t.expr, D.var)))
                   for t in D.tramos)
    impulsos = []
    for izq, der in zip(D.tramos, D.tramos[1:]):
        t0 = izq.hasta
        salto = _limpio(mx.Sub(_lado(der, D.var, t0), _lado(izq, D.var, t0)))
        trace.regla("distribucion.salto",
                    f"salto en {D.var} = {t0}: f({t0}⁺) − f({t0}⁻) = {mx.text(salto)}",
                    why="la derivada de un salto de altura h es h·δ: el área de la delta "
                        "es el salto")
        if not _es_cero(salto):
            impulsos.append(Impulso(t0, salto, 0))
    for imp in D.impulsos:
        if imp.orden + 1 > MAX_ORDEN:
            raise _no(f"δ de orden {imp.orden + 1} > {MAX_ORDEN}")
        impulsos.append(Impulso(imp.posicion, imp.area, imp.orden + 1))
        trace.regla("delta.deriva", f"(δ{_primas(imp.orden)})′ = δ{_primas(imp.orden + 1)} en "
                                    f"{D.var} = {imp.posicion}",
                    why="la derivada distribucional de δ⁽ᵏ⁾ es δ⁽ᵏ⁺¹⁾")
    return _normalizar(D.var, [t for t in tramos], impulsos) if D.impulsos else \
        Distribucion(D.var, _fusionar(tramos), tuple(impulsos))


def integral(D: Distribucion, a, b, *, extremo: str | None = None,
             trace: Trace | None = None) -> mx.Expr:
    """∫ₐᵇ D. An impulse ON a limit is ambiguous (½ or 1 or 0 depending on the
    book); a delta there is refused unless ``extremo`` declares the convention:
    «incluye», «excluye» or «mitad». δ⁽ᵏ⁾ with k ≥ 1 integrates to 0 strictly inside,
    and on a limit no convention makes it meaningful: refused."""
    trace = trace if trace is not None else Trace()
    a, b = Punto(a), Punto(b)
    if a > b:
        return _limpio(mx.Neg(integral(D, b, a, extremo=extremo, trace=trace)))
    total: mx.Expr = mx.num(0)
    for t in D.tramos:
        lo = a if t.desde is None or t.desde < a else t.desde
        hi = b if t.hasta is None or t.hasta > b else t.hasta
        if lo >= hi or _es_cero(t.expr):
            continue
        valor = _integral_ordinaria(t.expr, D.var, lo, hi)
        trace.regla("distribucion.tramo", f"∫ de {lo} a {hi} de {mx.text(t.expr)} = "
                                          f"{mx.text(valor)}", why="parte ordinaria")
        total = _suma(total, valor)
    for imp in D.impulsos:
        t0, area = imp.posicion, imp.area
        dentro = a < t0 < b
        en_limite = t0 == a or t0 == b
        if imp.orden:
            if en_limite:
                raise _error("AMBIGUOUS", f"hay una δ{_primas(imp.orden)} justo en el límite "
                                          f"{t0}: su integral no está definida allí")
            if dentro:
                trace.regla("distribucion.doblete", f"∫ δ{_primas(imp.orden)} = 0 en {t0}",
                            why="∫ δ⁽ᵏ⁾ = δ⁽ᵏ⁻¹⁾ evaluada en los límites, que es 0 fuera de t₀")
            continue
        if dentro:
            trace.regla("distribucion.area", f"δ en {t0} dentro de ({a}, {b}): suma su área "
                                             f"{mx.text(area)}",
                        why="∫ A·δ(t − t₀) dt = A si t₀ está dentro del intervalo")
            total = _suma(total, area)
        elif en_limite:
            if extremo is None:
                raise _error("AMBIGUOUS", f"hay una delta justo en el límite {t0}: declara si "
                                          "se incluye, se excluye o cuenta la mitad "
                                          "(extremo = incluye | excluye | mitad)")
            factor = {"incluye": Fraction(1), "excluye": Fraction(0),
                      "mitad": Fraction(1, 2)}.get(extremo)
            if factor is None:
                raise _error("BAD_INPUT", f"extremo «{extremo}» desconocido")
            trace.convencion("distribucion.extremo",
                             f"delta en el límite {t0}: «{extremo}» (factor {factor})")
            total = _suma(total, _limpio(mx.Mul(mx.num(factor), area)))
    return total


def _integral_ordinaria(f: mx.Expr, var: str, a: Punto, b: Punto) -> mx.Expr:
    import academic_core.domain.circuits.mathlab as ML

    if not mx.depends(f, var):
        return _limpio(mx.Mul(f, mx.Sub(b.expr, a.expr)))
    r = ML.calcular(ML.Peticion("integrar", {"integrando": f, "var": var,
                                             "desde": mx.text(a.expr),
                                             "hasta": mx.text(b.expr)}))
    valor = r.exacto_expr if isinstance(r.exacto_expr, mx.Expr) else None
    if valor is None and isinstance(r.exacto, (int, Fraction)):
        valor = mx.num(r.exacto)
    if valor is None and isinstance(r.exacto, str):
        valor = mx.parse(r.exacto)
    if valor is None:
        raise _no(f"no sé integrar exactamente {mx.text(f)} entre {a} y {b}")
    if r.sello.verdict == "discrepa":
        raise _error("INTERNAL", "la integral de un tramo no pasa su verificación")
    return valor


# ---------------------------------------------------------------------------
# convolución de distribuciones: al menos un factor de soporte compacto
# ---------------------------------------------------------------------------
#
# La convolución de dos distribuciones arbitrarias NO está definida (u ∗ u, un
# tren infinito de deltas, …). Sí lo está cuando un factor tiene soporte
# compacto: entonces se calcula por bilinealidad con las identidades
# f ∗ δ⁽ⁿ⁾ = f⁽ⁿ⁾ y (f ∗ g)′ = f′ ∗ g = f ∗ g′, y las piezas ordinarias se
# integran tramo a tramo (los extremos de la convolución son sumas de extremos).
# Todo lo que no pueda decidirse exactamente se rechaza: nunca se devuelve un
# resultado sin verificar (AGENTS.md, reglas 2, 6 y 9).

_VERIFICANDO = False       # evita recursión al verificar la identidad internamente
_VERIFICADO = False        # la autoverificación se hace una vez, de forma perezosa


def _mul_esc(e: mx.Expr, factor: mx.Expr) -> mx.Expr:
    """e · factor, con el factor 1 exacto eliminado."""
    if _es_cero(factor):
        return mx.num(0)
    if mx.exact_value(factor) == 1:
        return e
    return _limpio(mx.Mul(e, factor))


def _suma_punto(p: Punto, q: Punto) -> Punto:
    """p + q conservando la exactitud (o marcando el resultado como aproximado)."""
    if p.aproximado or q.aproximado:
        return Punto(mx.Num(Fraction(p.x + q.x)), aproximado=True)
    return Punto(mx.Add(p.expr, q.expr))


def _soporte_compacto(X: Distribucion) -> bool:
    """Todo tramo no nulo tiene ambos extremos finitos (las deltas son finitas)."""
    return all(_es_cero(t.expr) or (t.desde is not None and t.hasta is not None)
               for t in X.tramos)


def _como_distribucion(X, var: str) -> Distribucion:
    if isinstance(X, Distribucion):
        return X
    if isinstance(X, mx.Expr):
        return Distribucion(var, (Tramo(None, None, X),), ())
    raise _error("BAD_INPUT", "la convolución espera distribuciones o expresiones simbólicas")


def _var_libre(var: str, *exprs: mx.Expr) -> str:
    usados: set[str] = set()
    for e in exprs:
        usados.update(mx.variables(e))
    for candidata in ("u", "w", "z", "s", "q", "x"):
        if candidata != var and candidata not in usados:
            return candidata
    raise _no("no queda una variable libre para integrar el producto de los tramos")


def _conv_ordinaria(A: Distribucion, B: Distribucion, var: str,
                    trace: Trace) -> list[Tramo]:
    """Parte ordinaria ∗ parte ordinaria, integrada tramo a tramo.

    En (rᵢ, rᵢ₊₁) —entre sumas de extremos— los límites del solape son
    expresiones fijas en ``var``; el integrador las acepta como símbolos y da
    la expresión exacta del tramo. Si algún producto no se integra de forma
    exacta y verificada, se falla cerrado.
    """
    import academic_core.domain.circuits.mathlab as ML

    piezas: list[Tramo] = []
    for ta in A.tramos:
        if _es_cero(ta.expr):
            continue
        for tb in B.tramos:
            if _es_cero(tb.expr):
                continue
            # u ∈ [ta.desde, ta.hasta] ∩ [var − tb.hasta, var − tb.desde]
            lo_c: list[tuple[mx.Expr, str]] = []
            hi_c: list[tuple[mx.Expr, str]] = []
            if ta.desde is not None:
                lo_c.append((ta.desde.expr, mx.text(ta.desde.expr)))
            if tb.hasta is not None:
                lo_c.append((mx.Sub(mx.Sym(var), tb.hasta.expr),
                             f"({var} − ({mx.text(tb.hasta.expr)}))"))
            if ta.hasta is not None:
                hi_c.append((ta.hasta.expr, mx.text(ta.hasta.expr)))
            if tb.desde is not None:
                hi_c.append((mx.Sub(mx.Sym(var), tb.desde.expr),
                             f"({var} − ({mx.text(tb.desde.expr)}))"))
            if not lo_c or not hi_c:
                raise _no("los límites del solape no son finitos: no puedo decidir "
                          "exactamente la convolución de estas piezas ordinarias")
            cortes: set[Punto] = set()
            for p in (ta.desde, ta.hasta):
                for q in (tb.desde, tb.hasta):
                    if p is not None and q is not None:
                        cortes.add(_suma_punto(p, q))
            bordes = sorted(cortes, key=lambda p: p.x)
            infinito = any((t.desde is None or t.hasta is None) and not _es_cero(t.expr)
                           for X in (A, B) for t in X.tramos)
            # sin extremos finitos que sumar (un factor de soporte infinito)
            # hay un único intervalo, el de toda la recta
            if not bordes:
                intervalos = [(None, None)]
            else:
                intervalos = [(bordes[i], bordes[i + 1]) for i in range(len(bordes) - 1)
                              if bordes[i + 1] > bordes[i]]
                if infinito:
                    intervalos = [(None, bordes[0])] + intervalos + [(bordes[-1], None)]
            u = _var_libre(var, ta.expr, tb.expr)
            integrando = mx.Mul(mx.substitute(ta.expr, var, mx.Sym(u)),
                                mx.substitute(tb.expr, var, mx.Sub(mx.Sym(var), mx.Sym(u))))
            for ra, rb in intervalos:
                if ra is None and rb is None:
                    tm = 0.0
                elif ra is None:
                    tm = rb.x - 1
                elif rb is None:
                    tm = ra.x + 1
                else:
                    tm = (ra.x + rb.x) / 2
                lov = [(mx.valor_real(e, {var: tm}), s) for e, s in lo_c]
                hiv = [(mx.valor_real(e, {var: tm}), s) for e, s in hi_c]
                if any(v is None for v, _ in lov + hiv):
                    raise _no("no puedo decidir el orden de los límites del solape: "
                              "la convolución queda indecidida")
                lo, hi = max(lov, key=lambda z: z[0]), min(hiv, key=lambda z: z[0])
                if not hi[0] > lo[0]:
                    continue
                r = ML.calcular(ML.Peticion("integrar", {
                    "integrando": integrando, "var": u, "desde": lo[1], "hasta": hi[1]}))
                ex = r.exacto_expr if isinstance(r.exacto_expr, mx.Expr) else None
                if ex is None or r.sello.verdict != "verificado":
                    raise _no(f"no sé integrar exactamente ({mx.text(ta.expr)})·"
                              f"({mx.text(tb.expr)}) entre {lo[1]} y {hi[1]}: "
                              "la convolución queda indecidida")
                piezas.append(Tramo(ra, rb, ex))
                trace.regla("distribucion.conv_tramo",
                            f"∫ de {lo[1]} a {hi[1]} de ({mx.text(ta.expr)})·"
                            f"({mx.text(tb.expr)}) con {var} → {u}: {mx.text(ex)}",
                            why="entre rupturas (sumas de extremos) los límites del "
                                "solape son fijos: la integral es elemental y exacta")
    return piezas


def _desplazar(X: Distribucion, p: Punto, factor: mx.Expr):
    """factor · X(t − p): tramos e impulsos, listos para `_normalizar`."""
    def pos(q: Punto | None) -> Punto | None:
        return None if q is None else _suma_punto(q, p)

    def siguiente(e: mx.Expr) -> mx.Expr:
        return mx.substitute(e, X.var, mx.Sub(mx.Sym(X.var), p.expr))

    tramos = tuple(Tramo(pos(t.desde), pos(t.hasta), _mul_esc(siguiente(t.expr), factor))
                   for t in X.tramos)
    impulsos = tuple(Impulso(_suma_punto(i.posicion, p), _mul_esc(i.area, factor), i.orden)
                     for i in X.impulsos)
    return list(tramos), list(impulsos)


def _conv_ordinaria_por_delta(X: Distribucion, imp: Impulso, var: str,
                              piezas: list, impulsos: list, trace: Trace) -> None:
    """X ∗ A·δ⁽ⁿ⁾(var − p) = A·X⁽ⁿ⁾(var − p), con los saltos de X⁽ⁿ⁾ como deltas."""
    if not any(not _es_cero(t.expr) for t in X.tramos):
        return
    Y = X
    for _ in range(imp.orden):
        Y = derivada(Y, trace)
    tr, im = _desplazar(Y, imp.posicion, imp.area)
    piezas.extend(tr)
    impulsos.extend(im)
    trace.regla("distribucion.conv_delta_ordinaria",
                f"parte ordinaria ∗ {mx.text(imp.area)}·δ{_primas(imp.orden)}"
                f"({_desplazado(var, imp.posicion)}) = "
                f"{mx.text(imp.area)}·(parte ordinaria){_primas(imp.orden)}"
                f"({_desplazado(var, imp.posicion)})",
                why="f ∗ δ⁽ⁿ⁾ = f⁽ⁿ⁾; si f tiene saltos, f⁽ⁿ⁾ los convierte en deltas "
                    "con área el salto")


def _masa(X: Distribucion) -> mx.Expr | None:
    """∫ de X en toda la recta, o None si tiene soporte ordinario infinito."""
    total: mx.Expr = mx.num(0)
    for t in X.tramos:
        if _es_cero(t.expr):
            continue
        if t.desde is None or t.hasta is None:
            return None
        total = _suma(total, _integral_ordinaria(t.expr, X.var, t.desde, t.hasta))
    for i in X.impulsos:
        if i.orden == 0:            # ∫δ⁽ⁿ⁾ = 0 para n ≥ 1
            total = _suma(total, i.area)
    return total


def _extremos(X: Distribucion) -> tuple[float, float] | None:
    """Soporte finito (min, max) de X, o None si tiene una pieza infinita."""
    xs: list[float] = []
    for t in X.tramos:
        if _es_cero(t.expr):
            continue
        if t.desde is None or t.hasta is None:
            return None
        xs.extend((t.desde.x, t.hasta.x))
    xs.extend(i.posicion.x for i in X.impulsos if not _es_cero(i.area))
    return (min(xs), max(xs)) if xs else None


def _valor_en(X: Distribucion, var: str, t: float) -> float:
    e = X.ordinaria(t)
    if e is None or _es_cero(e):
        return 0.0
    v = mx.valor_real(e, {var: t})
    return float(v) if v is not None else 0.0


def _verificar_resultado(A: Distribucion, B: Distribucion, R: Distribucion,
                         var: str, trace: Trace) -> None:
    """Segundo camino independiente: masa, longitud del soporte y cuadratura."""
    import importlib

    C_ = importlib.import_module("academic_core.domain.circuits.mathlab.contract")

    def falla(razon: str) -> None:
        raise C_.error("DISCREPANT", f"verificación de la convolución: {razon}")

    mA, mB = _masa(A), _masa(B)
    if mA is not None and mB is not None:
        mR = _masa(R)
        esperado = mx.valor_real(_limpio(mx.Mul(mA, mB)), {})
        obtenido = mx.valor_real(mR, {}) if mR is not None else None
        if esperado is None or obtenido is None or abs(esperado - obtenido) > \
                1e-9 * max(1.0, abs(esperado)):
            falla(f"∫(f∗g) = {obtenido} frente a ∫f·∫g = {esperado}")

    eA, eB = _extremos(A), _extremos(B)
    eR = _extremos(R)
    if eA is not None and eB is not None and eR is not None:
        lo, hi = eA[0] + eB[0], eA[1] + eB[1]
        if abs(eR[0] - lo) > 1e-9 * max(1.0, abs(lo)) or \
                abs(eR[1] - hi) > 1e-9 * max(1.0, abs(hi)):
            falla(f"soporte de la convolución {eR} frente a la suma de soportes "
                  f"({lo}, {hi})")
        # oráculo numérico independiente: solo con dos factores ordinarios y un
        # resultado ordinario (una delta no se ve en los puntos muestreados)
        if not A.impulsos and not B.impulsos and not R.impulsos:
            a_lo, a_hi = eA
            for frac in (0.17, 0.37, 0.63, 0.83):
                t = lo + (hi - lo) * frac
                if t <= eR[0] or t >= eR[1]:
                    continue
                n = 400
                ancho = (a_hi - a_lo) / n if a_hi > a_lo else 0.0
                num = 0.0
                for k in range(n):
                    tau = a_lo + (k + 0.5) * ancho
                    num += ancho * _valor_en(A, var, tau) * _valor_en(B, var, t - tau)
                ex = _valor_en(R, var, t)
                if abs(num - ex) > 2e-4 * max(1.0, abs(num), abs(ex)):
                    falla(f"en t = {t:.6g} la convolución exacta da {ex:.6g} y la "
                          f"cuadratura {num:.6g}")
    trace.verificacion("distribucion.conv_verificada",
                       "masa = ∫f·∫g, soporte = suma de soportes y cuadratura en tres "
                       "puntos (cuando son aplicables)",
                       why="comprobaciones independientes del cálculo tramo a tramo")


def convolucion_distribuciones(A, B, trace: Trace | None = None) -> Distribucion:
    """A ∗ B cuando al menos uno tiene soporte compacto; si no, falla cerrado.

    Acepta ``Distribucion`` y ``mx.Expr`` (esta última como señal de soporte
    infinito). Rechaza explícitamente un ``Tren`` (tren infinito de deltas).
    """
    global _VERIFICADO
    trace = trace if trace is not None else Trace()
    if not _VERIFICANDO and not _VERIFICADO:
        verificar_convolucion()          # traza propia: no ensucia la del llamador
        _VERIFICADO = True

    for X, nombre in ((A, "primero"), (B, "segundo")):
        if isinstance(X, Tren):
            raise _no(f"el factor {nombre} es un tren infinito de deltas: su convolución "
                      "no está definida (soporte no compacto)")
    var = A.var if isinstance(A, Distribucion) else (B.var if isinstance(B, Distribucion) else "t")
    if isinstance(A, Distribucion) and isinstance(B, Distribucion) and A.var != B.var:
        raise _error("BAD_INPUT", f"las distribuciones usan variables distintas "
                                 f"({A.var} y {B.var})")
    A, B = _como_distribucion(A, var), _como_distribucion(B, var)

    cA, cB = _soporte_compacto(A), _soporte_compacto(B)
    trace.hipotesis("distribucion.conv_soporte",
                    "al menos un factor tiene soporte compacto",
                    "cumple" if cA or cB else "no cumple")
    if not cA and not cB:
        raise _no("ningún factor tiene soporte compacto (p. ej. u ∗ u): la convolución "
                  "de dos distribuciones arbitrarias no está definida")

    piezas: list[Tramo] = []
    impulsos: list[Impulso] = []
    # (i) deltas × deltas: δ⁽ᵐ⁾ ∗ δ⁽ⁿ⁾ = δ⁽ᵐ⁺ⁿ⁾ en la suma de posiciones
    for ia in A.impulsos:
        for ib in B.impulsos:
            orden = ia.orden + ib.orden
            if orden > MAX_ORDEN:
                raise _no(f"δ{_primas(ia.orden)} ∗ δ{_primas(ib.orden)} daría "
                          f"δ{_primas(orden)}, de orden > {MAX_ORDEN}")
            imp = Impulso(_suma_punto(ia.posicion, ib.posicion),
                          _limpio(mx.Mul(ia.area, ib.area)), orden)
            impulsos.append(imp)
            trace.regla("distribucion.conv_impulsos",
                        f"δ{_primas(ia.orden)}({_desplazado(var, ia.posicion)}) ∗ "
                        f"δ{_primas(ib.orden)}({_desplazado(var, ib.posicion)}) = "
                        f"δ{_primas(orden)}({_desplazado(var, imp.posicion)}) · "
                        f"{mx.text(imp.area)}",
                        why="δ⁽ᵐ⁾ ∗ δ⁽ⁿ⁾ = δ⁽ᵐ⁺ⁿ⁾ y las posiciones se suman")
    # (ii) ordinaria × deltas y (iii) deltas × ordinaria
    for imp in B.impulsos:
        _conv_ordinaria_por_delta(A, imp, var, piezas, impulsos, trace)
    for imp in A.impulsos:
        _conv_ordinaria_por_delta(B, imp, var, piezas, impulsos, trace)
    # (iv) ordinaria × ordinaria
    if any(not _es_cero(t.expr) for t in A.tramos) and \
            any(not _es_cero(t.expr) for t in B.tramos):
        piezas.extend(_conv_ordinaria(A, B, var, trace))

    R = _normalizar(var, piezas, impulsos)
    _verificar_resultado(A, B, R, var, trace)
    return R


def verificar_convolucion(trace: Trace | None = None) -> bool:
    """Contrasta el motor consigo mismo en tres casos con respuesta escrita a mano.

    Si alguna identidad falla, lanza ``C.error("DISCREPANT", motivo)``: nunca
    se devuelve un resultado no verificado (AGENTS.md, reglas 3, 5 y 6).
    """
    import importlib

    C_ = importlib.import_module("academic_core.domain.circuits.mathlab.contract")
    global _VERIFICANDO
    anterior = _VERIFICANDO
    _VERIFICANDO = True

    def falla(razon: str) -> None:
        raise C_.error("DISCREPANT", f"verificación interna de convolución: {razon}")

    try:
        # (1) desplazamiento: rect[0,1] ∗ δ(t−2) = rect[2,3]
        r1 = convolucion_distribuciones(leer("u(t)-u(t-1)"), leer("delta(t-2)"))
        if abs(_valor_en(r1, "t", 2.5) - 1) > 1e-12 or \
                abs(_valor_en(r1, "t", 1.5)) > 1e-12 or \
                abs(_valor_en(r1, "t", 3.5)) > 1e-12:
            falla("f ∗ δ(t−t₀) no desplaza f a t − t₀")
        # (2) derivada: t² ∗ δ′(t−1) = 2(t−1)
        A = Distribucion("t", (Tramo(None, None, mx.parse("t^2")),), ())
        r2 = convolucion_distribuciones(A, leer("delta'(t-1)"))
        if abs(_valor_en(r2, "t", 0.0) + 2) > 1e-12 or \
                abs(_valor_en(r2, "t", 5.0) - 8) > 1e-12:
            falla("f ∗ δ′ no da la derivada desplazada")
        # (3) rect ∗ rect = triánguloΛ(0,2): t en (0,1), 2−t en (1,2)
        r3 = convolucion_distribuciones(leer("u(t)-u(t-1)"), leer("u(t)-u(t-1)"))
        for t, esperado in ((0.25, 0.25), (0.5, 0.5), (0.99, 0.99),
                            (1.01, 0.99), (1.5, 0.5), (1.75, 0.25),
                            (-0.5, 0.0), (2.5, 0.0)):
            if abs(_valor_en(r3, "t", t) - esperado) > 1e-9:
                falla(f"rect ∗ rect no da el triángulo en t = {t} "
                      f"({_valor_en(r3, 't', t)} frente a {esperado})")
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, C_.ValidationError) and str(exc).startswith("DISCREPANT:"):
            raise
        falla(str(exc))
    finally:
        _VERIFICANDO = anterior
    return True


def convolucion_con_impulsos(f: mx.Expr, D: Distribucion,
                             trace: Trace | None = None) -> mx.Expr:
    """f ∗ D, con D una combinación finita de δ⁽ⁿ⁾ y/o piezas de soporte compacto.

    Se conserva la firma y el tipo de retorno históricos (una expresión): para
    eso el resultado debe ser una sola pieza o una suma de impulsos. Cuando el
    resultado es a trozos, se rechaza con un mensaje que indica la función
    ``convolucion_distribuciones``, que sí devuelve la distribución completa.
    """
    trace = trace if trace is not None else Trace()
    A = Distribucion(D.var, (Tramo(None, None, f),), ())
    R = convolucion_distribuciones(A, D, trace)
    if R.impulsos:
        raise _no("el resultado contiene deltas además de una parte ordinaria: use "
                  "convolucion_distribuciones para obtener la distribución completa")
    no_cero = [t for t in R.tramos if not _es_cero(t.expr)]
    if not no_cero:
        return mx.num(0)
    if len(no_cero) == 1 and no_cero[0].desde is None and no_cero[0].hasta is None:
        return _limpio(no_cero[0].expr)
    raise _no("el resultado es a trozos y no cabe en una sola expresión: use "
              "convolucion_distribuciones para obtener la distribución completa")


def _coef(c: Fraction) -> str:
    if c == 1:
        return ""
    return f"{c}·" if c.denominator == 1 else f"({c})·"


def _fusionar(tramos) -> tuple[Tramo, ...]:
    """Adjacent pieces with the same formula are one piece."""
    salida: list[Tramo] = []
    for t in tramos:
        if salida and mx.text(salida[-1].expr) == mx.text(t.expr):
            salida[-1] = Tramo(salida[-1].desde, t.hasta, t.expr)
        else:
            salida.append(t)
    return tuple(salida)


@dataclass(frozen=True)
class Tren:
    """Σₖ A·δ(t − k·T): its Fourier transform is another train."""

    periodo: Fraction
    area: Fraction = Fraction(1)
    convencion: str = "f"     # §5.11: ordinary frequency f or angular ω
    pasos: Trace = field(default_factory=Trace)

    def transformada(self) -> str:
        T, A = self.periodo, self.area
        if T <= 0:
            raise _error("BAD_INPUT", "el periodo tiene que ser positivo")
        self.pasos.convencion("frecuencia", f"frecuencia = {self.convencion}")
        k = f"k/{T}" if T.denominator == 1 else f"k·{1 / T}"
        if self.convencion == "f":
            altura = A / T
            texto = f"{_coef(altura)}Σₖ δ(f − {k})"
            why = "X(f) = ∫x·e^{−j2πft}dt: la serie de Fourier de un tren tiene todos los cₖ = A/T"
        else:
            # ω = 2πf and δ(f − k/T) = 2π·δ(ω − 2πk/T)
            altura = 2 * A / T
            texto = f"{_coef(altura)}π·Σₖ δ(ω − 2π·{k})".replace("1π", "π") if altura == 1 \
                else f"{_coef(altura)}π·Σₖ δ(ω − 2π·{k})"
            why = "con ω, δ(f − f₀) = 2π·δ(ω − ω₀): aparece el 2π en el área"
        self.pasos.regla("tren.fourier", texto, why=why)
        return texto


# ---------------------------------------------------------------------------
# criba simbólica (2026-12-07): f ∗ Σ cᵢ·δ(t − τᵢ) = Σ cᵢ·f(t − τᵢ) con τᵢ
# simbólicos y f concreta o abstracta («f(t)»)
# ---------------------------------------------------------------------------

_ABSTRACTA = re.compile(r"^\s*([A-Za-z])\s*\(\s*([A-Za-z]\w*)\s*\)\s*$")
_MUESTRAS_CRIBA = (Fraction(1, 2), Fraction(3, 2), Fraction(7, 3))
_PRUEBAS_ABSTRACTA = ("sin(3*{v}) + {v}^2", "exp(-{v}^2/2)")


def funcion_abstracta(texto: str, var: str) -> str | None:
    """Nombre F si ``texto`` es exactamente «F(var)» con F no registrada."""
    m = _ABSTRACTA.match(str(texto))
    if not m or m.group(2) != var:
        return None
    try:
        mx.parse(str(texto))
    except Exception:  # noqa: BLE001 - no registrada: es abstracta
        return m.group(1)
    return None


_PRIMA = "zzprimaorden"


def _con_primas(texto: str) -> str:
    """«delta''(x)» → «zzprimaorden2*delta(x)»: mvexpr no lee el apóstrofo."""
    return re.sub(r"\b(delta|dirac)('+)\s*\(",
                  lambda m: f"{_PRIMA}{len(m.group(2))}*{m.group(1)}(", str(texto))


def _sin_primas(texto: str) -> str:
    return re.sub(_PRIMA + r"(\d+)\s*\*\s*(delta|dirac)\s*\(",
                  lambda m: "delta" + "'" * int(m.group(1)) + "(", texto)


def necesita_criba_simbolica(expr: str, f: str, var: str) -> bool:
    if funcion_abstracta(f, var) is not None:
        return True
    try:
        return bool(mx.variables(mx.parse(_con_primas(expr))) - {var}
                    - {f"{_PRIMA}{k}" for k in range(1, 10)})
    except Exception:  # noqa: BLE001 - el camino normal dará el error
        return False


def _sumandos_criba(e: mx.Expr, signo: int = 1):
    if isinstance(e, mx.Add):
        return _sumandos_criba(e.left, signo) + _sumandos_criba(e.right, signo)
    if isinstance(e, mx.Sub):
        return _sumandos_criba(e.left, signo) + _sumandos_criba(e.right, -signo)
    if isinstance(e, mx.Neg):
        return _sumandos_criba(e.arg, -signo)
    return [(signo, e)]


def _factores_criba(e: mx.Expr):
    """Factores de un producto (los divisores como 1/d)."""
    if isinstance(e, mx.Mul):
        return _factores_criba(e.left) + _factores_criba(e.right)
    if isinstance(e, mx.Div):
        return _factores_criba(e.left) + [mx.Div(mx.num(1), e.right)]
    return [e]


def _lineal_criba(arg: mx.Expr, var: str):
    """(α, τ) con arg = α·(var − τ), α racional ≠ 0 y τ sin ``var``; None si no."""
    def parte_var(x):
        if isinstance(x, mx.Sym) and x.name == var:
            return Fraction(1)
        if isinstance(x, mx.Mul):
            for a, b in ((x.left, x.right), (x.right, x.left)):
                if isinstance(b, mx.Sym) and b.name == var:
                    if isinstance(a, mx.Num):
                        return Fraction(a.value)
                    if isinstance(a, mx.Neg) and isinstance(a.arg, mx.Num):
                        return -Fraction(a.arg.value)
        if isinstance(x, mx.Neg):
            v = parte_var(x.arg)
            return -v if v is not None else None
        return None

    def opuesto(r):
        if isinstance(r, mx.Neg):
            return r.arg
        if isinstance(r, mx.Num):
            return mx.num(-Fraction(r.value))
        return mx.Neg(r)

    def cociente(r, alfa):                 # r/α limpio
        if alfa < 0:
            r, alfa = opuesto(r), -alfa
        return r if alfa == 1 else mx.Div(r, mx.num(alfa))

    al = parte_var(arg)
    if al is not None:
        return (al, mx.num(0)) if al else None
    if isinstance(arg, (mx.Add, mx.Sub)):
        sg = 1 if isinstance(arg, mx.Add) else -1
        al = parte_var(arg.left)
        if al and not mx.depends(arg.right, var):
            # α·t ± R = α·(t − (∓R/α))
            r = arg.right if sg < 0 else mx.Neg(arg.right)
            if isinstance(r, mx.Neg) and isinstance(r.arg, mx.Num):
                r = mx.num(-Fraction(r.arg.value))
            return al, cociente(r, al)
        al = parte_var(arg.right)
        if al and not mx.depends(arg.left, var):
            # R ± α·t = (±α)·(t − (−R/(±α)))
            al = al * sg
            r = mx.Neg(arg.left) if not isinstance(arg.left, mx.Num) else \
                mx.num(-Fraction(arg.left.value))
            return al, cociente(r, al)
    return None


def _impulsos_criba(termino: mx.Expr, var: str):
    """Reduce g(var)·c·δ⁽ᵏ⁾(α·var − β) a Σ cⱼ·δ⁽ᵏ⁻ʲ⁾(var − τ) (escala y Leibniz).

    δ⁽ᵏ⁾(α(t − τ)) = δ⁽ᵏ⁾(t − τ)/(|α|·αᵏ); g(t)·δ⁽ᵏ⁾(t − τ) =
    Σⱼ (−1)ʲ·C(k, j)·g⁽ʲ⁾(τ)·δ⁽ᵏ⁻ʲ⁾(t − τ). None si no tiene esa forma.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    deltas, orden, g = [], 0, []
    for fac in _factores_criba(termino):
        if isinstance(fac, mx.Call) and fac.name in ("delta", "dirac") and len(fac.args) == 1:
            deltas.append(fac)
        elif isinstance(fac, mx.Sym) and fac.name.startswith(_PRIMA):
            orden += int(fac.name[len(_PRIMA):])
        else:
            g.append(fac)
    if len(deltas) != 1 or orden > 3:
        return None
    lin = _lineal_criba(deltas[0].args[0], var)
    if lin is None:
        return None
    alfa, tau = lin
    escala = 1 / (abs(alfa) * alfa ** orden)
    G = mx.num(1)
    for fac in g:
        G = fac if (isinstance(G, mx.Num) and G.value == 1) else mx.Mul(G, fac)
    if not mx.depends(G, var):
        return [(G, escala, tau, orden)], False
    salida = []
    dG = G
    for j in range(orden + 1):
        cj = Fraction(math.comb(orden, j)) * (-1) ** j * escala
        salida.append((mx.substitute(dG, var, tau), cj, tau, orden - j))
        dG = DMV.differentiate(dG, var)
    return salida, True


def _texto_coef(c: mx.Expr, k: Fraction) -> tuple[str, int]:
    """Texto del coeficiente k·c (simplificado) sin el signo, y el signo."""
    txt = mx.text(_limpio(mx.Mul(mx.num(k), c))).replace(" ", "")
    signo = 1
    if txt.startswith("-"):
        signo, txt = -1, txt[1:]
    if txt == "1":
        return "", signo
    return (txt if re.fullmatch(r"[\w./^]+(\([^()]*\))?", txt) else f"({txt})"), signo


def criba_simbolica(expr: str, f: str, var: str = "t",
                    trace: Trace | None = None) -> dict:
    """f ∗ Σ gᵢ(var)·cᵢ·δ⁽ᵏⁱ⁾(αᵢ·var − βᵢ) por la propiedad de criba (2026-12-07).

    ``expr``: suma de impulsos de orden k ≤ 3, argumento lineal en ``var`` con α
    racional ≠ 0 y β sin ``var`` (puede tener letras), pesos cᵢ sin ``var`` y
    factores gᵢ(var) suaves. Reglas: δ⁽ᵏ⁾(α(t − τ)) = δ⁽ᵏ⁾(t − τ)/(|α|αᵏ),
    g·δ⁽ᵏ⁾(t − τ) = Σⱼ (−1)ʲC(k,j)g⁽ʲ⁾(τ)δ⁽ᵏ⁻ʲ⁾(t − τ) y f ∗ δ⁽ᵐ⁾(t − τ) = f⁽ᵐ⁾(t − τ).
    ``f``: expresión en ``var`` o función abstracta «F(var)» (resultado con F′, F″…).
    Hipótesis declaradas: f de clase Cᵐ cerca de var − τ y g de clase Cᵏ cerca de τ.
    Segundo camino: con las letras sustituidas por racionales y la f abstracta por
    funciones de prueba, el resultado debe coincidir con la convolución concreta del
    motor (``leer`` + ``convolucion_con_impulsos``, implementación independiente de
    la escala y de Leibniz) en varios puntos.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    trace = trace if trace is not None else Trace()
    try:
        E = mx.parse(_con_primas(normaliza_escalon(expr)))
    except Exception as exc:  # noqa: BLE001
        raise _error("BAD_INPUT", f"expr no se lee: {exc}") from None
    impulsos = []          # (coef expr, coef racional, τ, orden)
    con_g = False
    for signo, t in _sumandos_criba(E):
        red = _impulsos_criba(t, var)
        if red is None:
            raise _no(f"la criba simbólica admite sumas de g({var})·c·δ⁽ᵏ⁾(α·{var} − β) con "
                      f"α racional ≠ 0, k ≤ 3; «{_sin_primas(mx.text(t))}» no lo es")
        lista, usa_g = red
        con_g |= usa_g
        impulsos += [(c, signo * k, tau, o) for c, k, tau, o in lista]
    letras = set()
    for c, _, tau, _ in impulsos:
        letras |= mx.variables(c) | mx.variables(tau)
    letras -= {var}
    abstracta = funcion_abstracta(f, var)
    if abstracta is None:
        try:
            F = mx.parse(str(f))
        except Exception as exc:  # noqa: BLE001
            raise _error("BAD_INPUT", f"f no se lee: {exc}") from None
        if mx.variables(F) - {var}:
            raise _no("f con letras además de la variable: fuera de alcance")
    orden_max = max(o for *_, o in impulsos)
    if abstracta is None:
        derivadas = [F]                      # solo hasta el orden que hace falta
        for _ in range(orden_max):
            derivadas.append(DMV.differentiate(derivadas[-1], var))
    piezas_txt = []
    for c, k, tau, o in impulsos:
        if k == 0:
            continue
        menos = None                        # τ = −m: var + m
        if isinstance(tau, mx.Num) and tau.value < 0:
            menos = mx.num(-Fraction(tau.value))
        elif isinstance(tau, mx.Neg):
            menos = tau.arg
        elif isinstance(tau, mx.Div) and isinstance(tau.left, mx.Neg):
            menos = mx.Div(tau.left.arg, tau.right)
        if isinstance(tau, mx.Num) and tau.value == 0:
            desplazado = mx.Sym(var)
        elif menos is not None:
            desplazado = mx.Add(mx.Sym(var), menos)
        else:
            desplazado = mx.Sub(mx.Sym(var), tau)
        if abstracta is not None:
            cuerpo = f"{abstracta}{chr(39) * o}({mx.text(desplazado)})"
        else:
            cuerpo = mx.text(mx.substitute(derivadas[o], var, desplazado))
        ct, sg = _texto_coef(c, k)
        piezas_txt.append(("-" if sg < 0 else "") + (cuerpo if not ct else f"{ct}*({cuerpo})"))
    resultado = " + ".join(piezas_txt).replace("+ -", "- ") or "0"
    trace.regla("distribucion.criba_simbolica",
                f"{f} ∗ ({_sin_primas(mx.text(E))}) = {resultado}",
                why="∫ f(t − λ)·δ⁽ᵐ⁾(λ − τ) dλ = f⁽ᵐ⁾(t − τ); δ⁽ᵏ⁾(αx) = δ⁽ᵏ⁾(x)/(|α|αᵏ); "
                    "g·δ⁽ᵏ⁾ por la regla de Leibniz")
    hip = f"f de clase C^{orden_max} cerca de {var} − τ" if orden_max else f"f continua en {var} − τ"
    if con_g:
        hip += "; los factores g de clase C^k cerca de τ"
    trace.hipotesis("distribucion.criba_continuidad", hip, "condición de la propiedad de criba")

    # segundo camino: instancias concretas por el motor ordinario
    pruebas = ([p.format(v=var) for p in _PRUEBAS_ABSTRACTA] if abstracta is not None
               else [str(f)])
    instancias = [dict(zip(sorted(letras), _MUESTRAS_CRIBA[i:] + _MUESTRAS_CRIBA[:i]))
                  for i in range(len(_MUESTRAS_CRIBA))] if letras else [{}]
    comprobadas = 0
    for prueba in pruebas:
        Fp = mx.parse(prueba)
        dFp = [Fp]
        for _ in range(orden_max):
            dFp.append(DMV.differentiate(dFp[-1], var))
        for valores in instancias:
            Ei = E
            for kk, v in valores.items():
                Ei = mx.substitute(Ei, kk, mx.num(v))
            D = leer(_sin_primas(mx.text(Ei)), var, Trace())
            concreta = convolucion_con_impulsos(Fp, D, Trace())
            for x in (-1.3, 0.4, 2.2):
                esperado = sum(
                    float(k) * float(_sust_criba(c, valores, numero=True)) *
                    mx.valor_real(dFp[o], {var: x - float(_sust_criba(tau, valores, numero=True))})
                    for c, k, tau, o in impulsos)
                if abs(mx.valor_real(concreta, {var: x}) - esperado) > 1e-9 * max(1, abs(esperado)):
                    raise _error("DISCREPANT", "la criba simbólica no coincide con la "
                                               "convolución concreta")
                comprobadas += 1
    trace.verificacion("distribucion.criba_contraste",
                       f"{comprobadas} puntos: instancias concretas (letras = "
                       f"{', '.join(map(str, _MUESTRAS_CRIBA))}"
                       + ("; f = funciones de prueba" if abstracta else "")
                       + ") coinciden con leer + convolucion_con_impulsos")
    return {"resultado": resultado, "abstracta": abstracta,
            "parametros": sorted(letras), "hipotesis": hip}


def _sust_criba(e: mx.Expr, valores: dict, numero: bool = False):
    for k, v in valores.items():
        e = mx.substitute(e, k, mx.num(v))
    if numero:
        return mx.valor_real(e, {})
    return mx.text(e)


# ---------------------------------------------------------------------------
# entrada abstracta ∗ núcleo a trozos, y sumas de convoluciones (2026-12-07)
# ---------------------------------------------------------------------------

def _simpson(fun, a: float, b: float, n: int = 2000) -> float:
    """∫ₐᵇ fun con Simpson compuesto; extremos infinitos con λ = c ± u/(1 − u)."""
    if a == b:
        return 0.0
    if math.isinf(a) and math.isinf(b):
        return _simpson(fun, a, 0.0, n) + _simpson(fun, 0.0, b, n)
    if math.isinf(b):
        g = lambda u: fun(a + u / (1 - u)) / (1 - u) ** 2
        return _simpson(g, 0.0, 1.0 - 1e-9, n)
    if math.isinf(a):
        g = lambda u: fun(b - u / (1 - u)) / (1 - u) ** 2
        return _simpson(g, 0.0, 1.0 - 1e-9, n)
    h = (b - a) / n
    total = fun(a) + fun(b)
    for i in range(1, n):
        total += (4 if i % 2 else 2) * fun(a + i * h)
    return total * h / 3


_PRUEBAS_INTEGRABLES = ("exp(-{v}^2)", "exp(-({v} - 1/3)^2)*(1 + {v}/2)")


def _texto_limite(var: str, p: Punto | None, infinito: str) -> str:
    if p is None:
        return infinito
    if p.aproximado:                      # posición solo numérica: ≈ con 12 cifras
        return f"{var} - {p.x:.12g}" if p.x >= 0 else f"{var} + {-p.x:.12g}"
    return _desplazado(var, p).replace("−", "-")


def convolucion_abstracta(expr: str, f: str, var: str = "t",
                          trace: Trace | None = None) -> dict:
    """x ∗ h con x = «F(var)» abstracta y h una distribución concreta (tramos e impulsos).

    Cada tramo (a, b) de h con expresión h(λ) aporta ∫_{var−b}^{var−a} h(var − s)·x(s) ds
    (cambio s = var − λ); si h es constante en el tramo, c·∫ x(s) ds. Cada impulso
    c·δ⁽ᵏ⁾(λ − p) aporta c·x⁽ᵏ⁾(var − p). Hipótesis declarada: x localmente integrable y
    las integrales convergen (y x de clase Cᵏ si hay δ⁽ᵏ⁾). Segundo camino: con x
    sustituida por dos funciones de prueba gaussianas, ∫ h(λ)·x(t − λ) dλ calculada en λ
    (tramo a tramo, cuadratura de Simpson) coincide con el resultado calculado en s.
    """
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    trace = trace if trace is not None else Trace()
    nombre = funcion_abstracta(f, var)
    if nombre is None:
        raise _no("convolucion_abstracta necesita una entrada abstracta «x(t)»")
    if _letras_nucleo(str(expr), var):
        return _conv_abstracta_letras(str(expr), nombre, f, var, trace)
    try:
        D = leer(normaliza_escalon(str(expr)), var, Trace())
    except (UnsupportedError, ValidationError) as exc:
        raise _no(f"h no se lee como distribución concreta: {exc}") from None
    aproximada = D.aproximada
    s = "s" if var != "s" else "τ"
    partes, terminos = [], []
    orden_max = 0
    for tr in D.tramos:
        if _es_cero(tr.expr):
            continue
        lo = _texto_limite(var, tr.hasta, "-∞")
        hi = _texto_limite(var, tr.desde, "+∞")
        K = _limpio(mx.substitute(tr.expr, var, mx.Sub(mx.Sym(var), mx.Sym(s))))
        integral = f"∫_{{{lo}}}^{{{hi}}} {nombre}({s}) d{s}"
        if not mx.depends(K, var) and not mx.depends(K, s):
            ct, sg = _texto_coef(K, Fraction(1))
            partes.append(("-" if sg < 0 else "") + (f"{ct}*{integral}" if ct else integral))
        else:
            partes.append(f"∫_{{{lo}}}^{{{hi}}} ({mx.text(K)})·{nombre}({s}) d{s}")
        terminos.append(("tramo", tr, K))
    for imp in D.impulsos:
        orden_max = max(orden_max, imp.orden)
        cuerpo = f"{nombre}{chr(39) * imp.orden}({_texto_limite(var, imp.posicion, '')})"
        if imp.posicion.aproximado and not mx.variables(imp.area):
            v = mx.valor_real(imp.area, {})
            ct, sg = f"{abs(v):.12g}", (-1 if v < 0 else 1)
        else:
            ct, sg = _texto_coef(imp.area, Fraction(1))
        partes.append(("-" if sg < 0 else "") + (f"{ct}*({cuerpo})" if ct else cuerpo))
        terminos.append(("impulso", imp, None))
    if not partes:
        return {"resultado": "0", "hipotesis": "ninguna", "aproximado": False}
    resultado = " + ".join(partes).replace("+ -", "- ")
    if aproximada:
        trace.aviso("distribucion.conv_abstracta_aprox",
                    "hay posiciones que solo se conocen numéricamente (raíces sin forma "
                    "cerrada): los límites y áreas marcados se dan con 12 cifras",
                    after="resultado aproximado")
    hip = f"{nombre} localmente integrable y las integrales convergen"
    if orden_max:
        hip += f"; {nombre} de clase C^{orden_max}"
    trace.regla("distribucion.conv_abstracta", f"{f} ∗ ({expr}) = {resultado}",
                why="(x ∗ h)(t) = ∫ h(λ)·x(t − λ) dλ; con s = t − λ cada tramo (a, b) de h da "
                    "∫_{t−b}^{t−a} h(t − s)·x(s) ds y cada δ⁽ᵏ⁾(λ − p) da x⁽ᵏ⁾(t − p)")
    trace.hipotesis("distribucion.conv_abstracta_hip", hip, "existencia de la convolución")

    comprobadas = 0
    for prueba in _PRUEBAS_INTEGRABLES:
        Fp = mx.parse(prueba.format(v=s))
        dF = [Fp]
        for _ in range(orden_max):
            dF.append(DMV.differentiate(dF[-1], s))
        xf = lambda y, k=0: mx.valor_real(dF[k], {s: y})
        for t0 in (-1.3, 0.4, 2.2):
            directo = en_s = 0.0
            for tipo, obj, K in terminos:
                if tipo == "tramo":
                    a = -math.inf if obj.desde is None else obj.desde.x
                    b = math.inf if obj.hasta is None else obj.hasta.x
                    directo += _simpson(lambda lam: mx.valor_real(obj.expr, {var: lam}) *
                                        xf(t0 - lam), a, b)
                    en_s += _simpson(lambda y: mx.valor_real(K, {var: t0, s: y}) * xf(y),
                                     t0 - b, t0 - a)
                else:
                    v = mx.valor_real(obj.area, {}) * xf(t0 - obj.posicion.x, obj.orden)
                    directo += v
                    en_s += v
            if abs(directo - en_s) > 1e-6 * max(1.0, abs(directo)):
                raise _error("DISCREPANT", "x ∗ h no coincide con la integral directa")
            comprobadas += 1
    trace.verificacion("distribucion.conv_abstracta_contraste",
                       f"{comprobadas} puntos: ∫ h(λ)x(t − λ) dλ (Simpson) = resultado en s, "
                       "con x gaussianas de prueba")
    return {"resultado": resultado, "hipotesis": hip, "aproximado": aproximada}


def _letras_nucleo(expr: str, var: str) -> set[str]:
    try:
        E = mx.parse(_con_primas(normaliza_escalon(_expandir(expr.replace("**", "^")))))
    except Exception:  # noqa: BLE001
        return set()
    return {v for v in mx.variables(E) if v != var and not v.startswith(_PRIMA)}


_ESCALONES = ("escalon", "heaviside", "u")


def _sumandos_letras(expr: str, var: str):
    """Términos de h con letras: [("esc", G, signo, α, τ)] o [("imp", c, k, τ, orden)].

    Cada término es G(var)·u(α·var − β) (un escalón como mucho; sin escalón, G en toda
    la recta) o g(var)·c·δ⁽ᵏ⁾(α·var − β), con α racional ≠ 0 y β sin ``var``."""
    E = mx.parse(_con_primas(normaliza_escalon(_expandir(expr.replace("**", "^")))))
    salida = []
    for signo, t in _sumandos_criba(E):
        facs = _factores_criba(t)
        if any(isinstance(f, mx.Call) and f.name in ("delta", "dirac") for f in facs):
            red = _impulsos_criba(t, var)
            if red is None:
                raise _no(f"término «{_sin_primas(mx.text(t))}»: la δ tiene que ser "
                          f"δ⁽ᵏ⁾(α·{var} − β), α racional ≠ 0, k ≤ 3")
            salida += [("imp", c, signo * k, tau, o) for c, k, tau, o in red[0]]
            continue
        escalones = [f for f in facs if isinstance(f, mx.Call) and f.name in _ESCALONES
                     and len(f.args) == 1]
        resto = [f for f in facs if f not in escalones]
        if len(escalones) > 1:
            raise _no(f"término «{mx.text(t)}»: con letras, un escalón por término")
        G = mx.num(1)
        for f in resto:
            G = f if (isinstance(G, mx.Num) and G.value == 1) else mx.Mul(G, f)
        if any(isinstance(n, mx.Call) and n.name in _ESCALONES for n in _nodos(G)):
            raise _no(f"término «{mx.text(t)}»: el escalón tiene que ser un factor")
        if not escalones:
            salida.append(("esc", G, signo, None, None))
            continue
        lin = _lineal_criba(escalones[0].args[0], var)
        if lin is None:
            raise _no(f"término «{mx.text(t)}»: el escalón tiene que ser u(α·{var} − β), "
                      "α racional ≠ 0 y β sin la variable")
        alfa, tau = lin
        salida.append(("esc", G, signo, alfa, tau))
    return salida


def _nodos(e: mx.Expr):
    yield e
    for campo in getattr(e, "__dataclass_fields__", {}):
        v = getattr(e, campo)
        if isinstance(v, mx.Expr):
            yield from _nodos(v)
        elif isinstance(v, tuple):
            for w in v:
                if isinstance(w, mx.Expr):
                    yield from _nodos(w)


def _menos(var: str, tau) -> str:
    """Texto de var − τ."""
    if tau is None:
        return None
    if isinstance(tau, mx.Num) and tau.value == 0:
        return var
    if isinstance(tau, mx.Num) and tau.value < 0:
        return f"{var} + {mx.text(mx.num(-Fraction(tau.value)))}"
    if isinstance(tau, mx.Neg):
        return f"{var} + {mx.text(tau.arg)}"
    txt = mx.text(tau)
    return f"{var} - {txt}" if re.fullmatch(r"[\w.^/*]+", txt) else f"{var} - ({txt})"


def _conv_abstracta_letras(expr: str, nombre: str, f: str, var: str,
                           trace: Trace) -> dict:
    """x ∗ h con x abstracta y h con letras (2026-12-07), término a término:
    G(t)·u(t − τ) → ∫_{−∞}^{t−τ} G(t − s)·x(s) ds; G(t)·u(τ − t) → ∫_{t−τ}^{+∞};
    G sin escalón → ∫_{−∞}^{+∞}; dos términos ±G con escalones del mismo sentido se
    juntan en una integral orientada ∫_{t−τ₂}^{t−τ₁} (válida sea cual sea el orden de
    τ₁ y τ₂); c·δ⁽ᵏ⁾(t − τ) → c·x⁽ᵏ⁾(t − τ). Segundo camino: con las letras sustituidas
    por racionales, el núcleo concreto se lee con ``leer`` (que ordena los tramos) y
    ∫ h(λ)x(t − λ) dλ por Simpson coincide con el resultado evaluado en s."""
    from academic_core.domain.circuits.mathlab import derive_mv as DMV

    try:
        terminos = _sumandos_letras(expr, var)
    except (UnsupportedError, ValidationError):
        raise
    except Exception as exc:  # noqa: BLE001
        raise _no(f"h no se lee: {exc}") from None
    s = "s" if var != "s" else "τ"
    integrales = []     # (signo, K(var, s), lo τ|None, hi τ|None)  lo/hi como «var − τ»
    usados = set()
    escs = [(i, t) for i, t in enumerate(terminos) if t[0] == "esc"]
    for i, (_, G, sg, al, tau) in escs:
        if i in usados:
            continue
        usados.add(i)
        K = _limpio(mx.substitute(G, var, mx.Sub(mx.Sym(var), mx.Sym(s))))
        if al is None:
            integrales.append((sg, K, None, None))
            continue
        pareja = None
        for j, (_, G2, sg2, al2, tau2) in escs:
            if j in usados or al2 is None or sg2 != -sg or (al2 > 0) != (al > 0):
                continue
            if mx.text(_limpio(G2)) == mx.text(_limpio(G)):
                pareja = (j, tau2)
                break
        if pareja is not None:
            usados.add(pareja[0])
            tau2 = pareja[1]
            if al > 0:     # ∫_{−∞}^{t−τ} − ∫_{−∞}^{t−τ₂} = ∫_{t−τ₂}^{t−τ}
                integrales.append((sg, K, tau2, tau))
            else:          # ∫_{t−τ}^{∞} − ∫_{t−τ₂}^{∞} = ∫_{t−τ}^{t−τ₂}
                integrales.append((sg, K, tau, tau2))
        elif al > 0:
            integrales.append((sg, K, None, tau))
        else:
            integrales.append((sg, K, tau, None))
    impulsos = [(c, k, tau, o) for _, c, k, tau, o in (t for t in terminos if t[0] == "imp")
                if k != 0]
    partes = []
    for sg, K, lo, hi in integrales:
        lo_t = "-∞" if lo is None else _menos(var, lo)
        hi_t = "+∞" if hi is None else _menos(var, hi)
        integral = f"∫_{{{lo_t}}}^{{{hi_t}}} {nombre}({s}) d{s}"
        if not mx.depends(K, var) and not mx.depends(K, s):
            ct, sgc = _texto_coef(K, Fraction(sg))
            partes.append(("-" if sgc < 0 else "") + (f"{ct}*{integral}" if ct else integral))
        else:
            ct, sgc = _texto_coef(mx.num(1), Fraction(sg))
            partes.append(("-" if sgc < 0 else "") +
                          f"∫_{{{lo_t}}}^{{{hi_t}}} ({mx.text(K)})·{nombre}({s}) d{s}")
    orden_max = 0
    for c, k, tau, o in impulsos:
        orden_max = max(orden_max, o)
        cuerpo = f"{nombre}{chr(39) * o}({_menos(var, tau)})"
        ct, sgc = _texto_coef(c, k)
        partes.append(("-" if sgc < 0 else "") + (f"{ct}*({cuerpo})" if ct else cuerpo))
    if not partes:
        return {"resultado": "0", "hipotesis": "ninguna", "aproximado": False}
    resultado = " + ".join(partes).replace("+ -", "- ")
    letras = set()
    for _, K, lo, hi in integrales:
        for e in (K, lo, hi):
            if e is not None:
                letras |= mx.variables(e)
    for c, _, tau, _ in impulsos:
        letras |= mx.variables(c) | mx.variables(tau)
    letras -= {var, s}
    hip = (f"{nombre} localmente integrable y las integrales convergen; los límites "
           "son orientados (∫_a^b = −∫_b^a), así que vale sea cual sea el orden de las letras")
    if orden_max:
        hip += f"; {nombre} de clase C^{orden_max}"
    trace.regla("distribucion.conv_abstracta_letras", f"{f} ∗ ({expr}) = {resultado}",
                why="término a término: G(t)u(t − τ) da ∫_{−∞}^{t−τ} G(t − s)x(s) ds, "
                    "G(t)u(τ − t) da ∫_{t−τ}^{∞}, y c·δ⁽ᵏ⁾(t − τ) da c·x⁽ᵏ⁾(t − τ)")
    trace.hipotesis("distribucion.conv_abstracta_hip", hip, "existencia de la convolución")

    # segundo camino: letras → racionales, núcleo concreto por leer, integral directa
    muestras = [dict(zip(sorted(letras), _MUESTRAS_CRIBA[i:] + _MUESTRAS_CRIBA[:i]))
                for i in range(len(_MUESTRAS_CRIBA))]
    muestras.append(dict(zip(sorted(letras), reversed(_MUESTRAS_CRIBA))))
    comprobadas = 0
    texto_h = _con_primas(normaliza_escalon(_expandir(expr.replace("**", "^"))))
    for valores in muestras:
        Ei = mx.parse(texto_h)
        for kk, v in valores.items():
            Ei = mx.substitute(Ei, kk, mx.num(v))
        try:
            D = leer(_sin_primas(mx.text(Ei)), var, Trace())
        except (UnsupportedError, ValidationError):
            raise _no("la instancia concreta del núcleo no se lee: no se puede contrastar")
        sust = lambda e: None if e is None else float(_sust_criba(e, valores, numero=True))
        for prueba in _PRUEBAS_INTEGRABLES:
            Fp = mx.parse(prueba.format(v=s))
            dF = [Fp]
            for _ in range(orden_max):
                dF.append(DMV.differentiate(dF[-1], s))
            xf = lambda y, k=0: mx.valor_real(dF[k], {s: y})
            for t0 in (-1.3, 0.4, 2.2):
                directo = 0.0
                for tr in D.tramos:
                    if _es_cero(tr.expr):
                        continue
                    a = -math.inf if tr.desde is None else tr.desde.x
                    b = math.inf if tr.hasta is None else tr.hasta.x
                    directo += _simpson(lambda lam: mx.valor_real(tr.expr, {var: lam}) *
                                        xf(t0 - lam), a, b)
                for imp in D.impulsos:
                    directo += mx.valor_real(imp.area, {}) * xf(t0 - imp.posicion.x, imp.orden)
                en_s = 0.0
                for sg, K, lo, hi in integrales:
                    Ki = K
                    for kk, v in valores.items():
                        Ki = mx.substitute(Ki, kk, mx.num(v))
                    a = -math.inf if lo is None else t0 - sust(lo)
                    b = math.inf if hi is None else t0 - sust(hi)
                    en_s += sg * _simpson(lambda y: mx.valor_real(Ki, {var: t0, s: y}) *
                                          xf(y), a, b)
                for c, k, tau, o in impulsos:
                    en_s += float(k) * sust(c) * xf(t0 - sust(tau), o)
                if abs(directo - en_s) > 1e-6 * max(1.0, abs(directo)):
                    raise _error("DISCREPANT", "x ∗ h con letras no coincide con la "
                                               "instancia concreta")
                comprobadas += 1
    trace.verificacion("distribucion.conv_abstracta_letras_contraste",
                       f"{comprobadas} puntos: letras = racionales en {len(muestras)} "
                       "órdenes distintos; leer + ∫ h(λ)x(t − λ) dλ coincide con el resultado")
    return {"resultado": resultado, "hipotesis": hip, "aproximado": False,
            "parametros": sorted(letras)}


def _partes_superiores(texto: str, ops: str) -> list[tuple[str, str]]:
    """Corta ``texto`` por los operadores de ``ops`` fuera de paréntesis; devuelve
    [(operador previo, trozo)]. Un «−»/«+» tras otro operador o al principio es unario."""
    out, prof, actual, op_prev = [], 0, "", "+"
    ultimo = ""
    for ch in texto:
        if ch == "(":
            prof += 1
        elif ch == ")":
            prof -= 1
        if prof == 0 and ch in ops and ultimo not in ("", "(", "*", "/", "^", "+", "-", "∗"):
            out.append((op_prev, actual))
            op_prev, actual = ch, ""
            ultimo = ch
            continue
        actual += ch
        if not ch.isspace():
            ultimo = ch
    out.append((op_prev, actual))
    return out


def _sin_parentesis_exteriores(t: str) -> str:
    t = t.strip()
    while t.startswith("(") and t.endswith(")"):
        prof = 0
        for i, ch in enumerate(t):
            prof += ch == "("
            prof -= ch == ")"
            if prof == 0 and i < len(t) - 1:
                return t
        t = t[1:-1].strip()
    return t


def tiene_convoluciones(texto: str) -> bool:
    return "∗" in str(texto)


def convolucion_combinada(texto: str, var: str = "t",
                          trace: Trace | None = None) -> Distribucion:
    """Σ ±(Aᵢ ∗ Bᵢ) con Aᵢ, Bᵢ distribuciones concretas («∗» = convolución, liga más que
    + y −). Cada producto por ``convolucion_distribuciones``; la suma por
    ``_normalizar``. Segundo camino: la suma evaluada en puntos coincide con la suma
    de los valores de cada convolución, y las áreas de los impulsos con la suma de áreas."""
    trace = trace if trace is not None else Trace()
    texto = normaliza_escalon(str(texto)).replace("−", "-")
    piezas, impulsos, resultados = [], [], []
    for op, termino in _partes_superiores(texto, "+-"):
        if not termino.strip():
            raise _error("BAD_INPUT", "término vacío en la suma de convoluciones")
        factores = _partes_superiores(termino, "∗")
        if len(factores) != 2:
            raise _no(f"cada término tiene que ser A ∗ B; «{termino.strip()}» no lo es")
        A = leer(_sin_parentesis_exteriores(factores[0][1]), var, Trace())
        B = leer(_sin_parentesis_exteriores(factores[1][1]), var, Trace())
        R = convolucion_distribuciones(A, B, trace)
        signo = mx.num(-1 if op == "-" else 1)
        resultados.append((op, R))
        piezas += [Tramo(t.desde, t.hasta, _mul_esc(t.expr, signo)) for t in R.tramos]
        impulsos += [Impulso(i.posicion, _mul_esc(i.area, signo), i.orden) for i in R.impulsos]
        trace.regla("distribucion.conv_termino",
                    f"{op} ({factores[0][1].strip()}) ∗ ({factores[1][1].strip()}) = {R.texto()}")
    S = _normalizar(var, piezas, impulsos)
    # segundo camino: evaluación puntual y áreas
    cortes = sorted({p.x for X in [S] + [r for _, r in resultados] for t in X.tramos
                     for p in (t.desde, t.hasta) if p is not None})
    puntos = [c + d for c in cortes for d in (-0.37, 0.41)] or [0.0]
    for x in puntos + [-50.3, 50.7]:
        suma = sum((-1 if op == "-" else 1) * _valor_en(R, var, x) for op, R in resultados)
        if abs(_valor_en(S, var, x) - suma) > 1e-9 * max(1.0, abs(suma)):
            raise _error("DISCREPANT", "la suma de convoluciones no coincide punto a punto")
    trace.verificacion("distribucion.conv_suma",
                       f"{len(puntos) + 2} puntos: la suma coincide con la suma de los términos")
    return S
