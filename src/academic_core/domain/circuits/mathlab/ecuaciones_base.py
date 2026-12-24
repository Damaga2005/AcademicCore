# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``ecuaciones.py``.

Spec: MATH_LAB T-12, ecuaciones trigonométricas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``ecuaciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: sin_refuso, Familia, Resolucion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import dominio as D
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import trig
from academic_core.errors import UnsupportedError

MIEMBROS_COMPROBADOS = 5

#: how close to zero a substituted value has to land, relative to its size
TOLERANCIA = 1e-9


def sin_refuso(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"NO_RULE: {mensaje}")


# ---------------------------------------------------------------------------
# what a solution looks like
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Familia:
    """One family of solutions: ``variable = base + paso·k``, ``k ∈ ℤ``."""

    base: mx.Expr
    paso: mx.Expr
    metodo: str = ""
    hipotesis: str = ""
    #: Whether ``base`` is a value of ``x`` or of the substitution variable.
    #: A family left in ``u`` —«sen(sen(x)) = 0», donde no hay cambio de variable
    #: que deshacer— reads as a value of ``x`` unless something says otherwise,
    #: and a caller that places it en la rejilla de pi publica un cero que
    #: pertenece a otra variable.
    en_x: bool = True

    @property
    def es_punto_unico(self) -> bool:
        """Whether this is ONE solution rather than a family.

        A step of zero says exactly that: ``x = 0 + 0·k`` is ``x = 0`` for
        every ``k``. Written as a family it would print ``x = 0 + 0·k`` and
        read as «x is anything»; written as a single value it says what it is.
        """
        return mx.exact_value(self.paso) == 0

    def texto(self, var: str) -> str:
        if self.es_punto_unico:
            return f"{var} = {mx.pretty(self.base)}"
        paso = "k" if mx.text(self.paso) == "1" else f"{mx.pretty(self.paso)}·k"
        base = "" if mx.valor_real(self.base, {}) == 0 else f"{mx.pretty(self.base)} + "
        return f"{var} = {base}{paso},  k ∈ ℤ"

    def miembro(self, k: int, var: str) -> mx.Expr:
        return mx.Add(self.base, mx.Mul(mx.Num(Fraction(k)), self.paso))


def _texto_aproximada(raiz, periodo: float | None, var: str) -> str:
    base = f"{var} ≈ {raiz.valor:.12g}"
    cota = (f" (error < {raiz.error:.1g})" if raiz.certificada
            else f" (raíz doble, error estimado {raiz.error:.1g})")
    if periodo:
        return f"{base} + {periodo:.12g}·k{cota},  k ∈ ℤ"
    return base + cota


@dataclass(frozen=True)
class Resolucion:
    """The families found, how, and what was thrown away on the way."""

    familias: tuple[Familia, ...]
    metodo: str = ""
    hipotesis: tuple[str, ...] = ()
    espurias: tuple[str, ...] = ()
    refusos: tuple[str, ...] = ()
    #: solutions with no closed form here, each bracketed with its error, and the
    #: period they repeat with. An equation like tg(3x + pi/6) + cos(3x)^2 = 0 has
    #: no elementary solution at all; these are its answer, labelled numeric.
    aproximadas: tuple = ()
    periodo: float | None = None
    #: True when a derivative bound shows there is no real solution at all
    sin_soluciones_reales: bool = False

    def texto(self, var: str) -> str:
        partes = [f.texto(var) for f in self.familias]
        partes += [_texto_aproximada(r, self.periodo, var) for r in self.aproximadas]
        if partes:
            return "   ó   ".join(partes)
        if self.sin_soluciones_reales:
            return "no hay soluciones reales"
        if self.refusos:
            return "no se resuelve todavía: " + self.refusos[0]
        return "no hay soluciones"

    @property
    def vacia(self) -> bool:
        return not self.familias

    @property
    def sin_respuesta(self) -> bool:
        """True when the engine declined, as opposed to having found nothing."""
        return bool(self.refusos) and not self.familias


# ---------------------------------------------------------------------------
# exact angles
# ---------------------------------------------------------------------------

def _indice_notable(funcion: str, valor: mx.Expr) -> Fraction | None:
    """``k`` such that ``funcion(k*pi) == valor``, or ``None``.

    Read out of the same table the simplifier uses, so the solver and the
    simplifier cannot disagree about what ``sin(pi/6)`` is.

    Two comparisons, in that order. Exact first, through ``exact_value``, which
    settles every rational. Then, for an exact **surd** such as ``sqrt(2)/2``, a
    numeric one — but only ever against a value built from roots, never a
    decimal. That restriction is the point: it is what turns
    ``arcsin(sqrt(2)/2)`` into ``pi/4`` exactly, without ever letting the engine
    decide that some decimal is close enough to a notable angle.
    """
    for k, valores in trig._NOTABLES.items():
        exacto = valores.get(funcion)
        if exacto is None:
            continue
        a, b = mx.exact_value(exacto), mx.exact_value(valor)
        # both sides must be *known*: two Nones compare equal, and that made every
        # surd look like the first notable angle in the table
        if a is not None and b is not None and a == b:
            return k
    if not _es_exacta(valor):
        return None
    objetivo = mx.evaluate(valor)
    for k, valores in trig._NOTABLES.items():
        exacto = valores.get(funcion)
        if exacto is None or not _es_exacta(exacto):
            continue
        lado = mx.evaluate(exacto)
        if (lado is not None and objetivo is not None
                and abs(lado.imag) < 1e-12 and abs(objetivo.imag) < 1e-12
                and abs(lado.real - objetivo.real) < 1e-12):
            return k
    return None


def _es_negativo(e: mx.Expr) -> bool:
    valor = mx.evaluate(e)
    return valor is not None and valor.imag == 0 and valor.real < 0


def _es_exacta(e: mx.Expr) -> bool:
    """True when ``e`` is an exact surd: numbers and roots only, never decimals."""
    if isinstance(e, mx.Num):
        return True
    if isinstance(e, mx.Root):
        return _es_exacta(e.radicand)
    if isinstance(e, mx.Neg):
        return _es_exacta(e.arg)
    if isinstance(e, mx.Pow):
        return _es_exacta(e.base)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return _es_exacta(e.left) and _es_exacta(e.right)
    if isinstance(e, mx.Const):
        return e.name == "pi"
    if isinstance(e, mx.Call):
        return e.name == "sqrt" and len(e.args) == 1 and _es_exacta(e.args[0])
    return False


#: which inverse each family needs, by the name the expression uses
_ARC = {"sin": "asin", "cos": "acos", "tan": "atan"}


def _inversa_de_su_directa(funcion: str, e: mx.Expr) -> mx.Expr | None:
    """``arccos(cos(q·pi))`` and friends, as the angle in the principal range.

    Viète writes a root as ``2·cos(2pi/9)``, and the solver then asked for
    ``arccos(cos(2pi/9))``, which it printed as is. The principal value of the
    inverse is the angle itself once reduced into ``[0, pi]`` (cos),
    ``[-pi/2, pi/2]`` (sin) or ``(-pi/2, pi/2)`` (tan).
    """
    if not (isinstance(e, mx.Call) and e.name == funcion and len(e.args) == 1):
        return None
    q = _coeficiente_de_pi(e.args[0])
    if q is None:
        return None
    if funcion == "cos":
        r = q % 2
        r = 2 - r if r > 1 else r
    elif funcion == "sin":
        r = (q + Fraction(1, 2)) % 2 - Fraction(1, 2)
        if r > Fraction(1, 2):
            r = 1 - r
    else:
        r = (q + Fraction(1, 2)) % 1 - Fraction(1, 2)
        if r == Fraction(-1, 2):
            return None
    return D.punto_pi(r).expr()


def _coeficiente_de_pi(e: mx.Expr) -> Fraction | None:
    """``q`` when ``e`` is exactly ``q·pi``."""
    valor = mx.valor_real(e, {})
    if valor is None:
        return None
    for den in (1, 2, 3, 4, 5, 6, 8, 9, 10, 12, 18, 24, 36):
        q = Fraction(round(valor * den / math.pi), den)
        if abs(float(q) * math.pi - valor) < 1e-13 and \
                mx.exact_value(_simplifica_exacto(mx.Sub(e, D.punto_pi(q).expr()))) == 0:
            return q
    return None


def _simplifica_exacto(e):
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    try:
        return P.to_expr(P.as_poly(trig.simplify(e)))
    except Exception:  # noqa: BLE001
        return trig.simplify(e)


def _inversa(funcion: str, valor) -> tuple[mx.Expr, bool, str]:
    """``arcsin`` / ``arccos`` / ``arctan`` of an exact value.

    ``(angulo, es_multiplo_de_pi, nota)``. A value that is not notable is *not* a
    problem: ``arcsin(1/3)`` and ``arcsin(1/sqrt(2))`` are exact real numbers, so
    the answer stays exact and is written symbolically instead of as a decimal.
    """
    expresion = valor if isinstance(valor, mx.Expr) else mx.Num(valor)
    directo = _inversa_de_su_directa(funcion, expresion)
    if directo is not None:
        return directo, True, ""
    k = _indice_notable(funcion, expresion)
    if k is not None:
        return D.punto_pi(k).expr(), True, ""
    # the table only holds angles in [0, pi], where every sine is >= 0; a negative
    # value is the same angle reflected, so it is looked up by its modulus
    if _es_negativo(expresion):
        k_negativo = _indice_notable(funcion, mx.Neg(expresion))
        if k_negativo is not None:
            return mx.Neg(D.punto_pi(k_negativo).expr()), True, ""
    from academic_core.domain.circuits.mathlab import valores_exactos

    if mx.exact_value(expresion) is None and (arco := valores_exactos.arco(funcion, expresion)) is not None:
        return arco, True, ""
    if mx.exact_value(expresion) is not None:
        nota = (f"{funcion}({mx.text(expresion)}) no es un ángulo notable: se deja "
                "como expresión exacta y no como decimal (§5.4)")
    else:
        nota = (f"{funcion}({mx.text(expresion)}) no es racional, pero su inversa "
                "sigue siendo exacta: por eso la solución es exacta aunque no "
                "sea múltiplo de pi")
    return mx.Call(_ARC[funcion], (expresion,)), False, nota


def _arcoseno_exacto(c) -> tuple[mx.Expr, bool]:
    angulo, multiplo, _nota = _inversa("sin", c)
    return angulo, multiplo


def _arccoseno_exacto(c) -> tuple[mx.Expr, bool]:
    angulo, multiplo, _nota = _inversa("cos", c)
    return angulo, multiplo


def _arctangente_exacto(c) -> tuple[mx.Expr, bool]:
    angulo, multiplo, _nota = _inversa("tan", c)
    return angulo, multiplo


def _dos_pi() -> mx.Expr:
    return mx.Mul(mx.Num(Fraction(2)), mx.PI)


def _pi() -> mx.Expr:
    return mx.PI


# ---------------------------------------------------------------------------
# the solver
# ---------------------------------------------------------------------------


def _numericas(f: mx.Expr, familias, var: str):
    """``(aproximadas, periodo, sin_soluciones_reales)`` over one period.

    Each case answers the equations of its shape, and an equation of a mixed shape
    can be answered only in part, or not at all: ``cos(x)/2 + 2·tg(2x) = -1/2``
    published ``x = pi + 2k·pi`` alone (found 2026-10-05). One period is scanned;
    every root there that no exact family covers is bracketed and returned with its
    error, so the answer is complete even where it is not exact.
    """
    from academic_core.domain.circuits.mathlab import precondiciones_barrow as K

    periodo = D.periodo_minimo(f, var)
    if periodo is None:
        return [], None, False, []
    longitud = float(periodo) * math.pi
    valores = []
    for familia in familias:
        base = mx.valor_real(familia.miembro(0, var), {})
        siguiente = mx.valor_real(familia.miembro(1, var), {})
        if base is None or siguiente is None:
            return [], longitud, False, []   # no claim either way
        valores.append((base, siguiente - base))
    # a root exactly at 0 (tg(3x - pi/4) + sen x = -1) changes sign just LEFT of 0
    # in floating point, so the scan starts a little before and folds back
    crudas = K.ceros_numericos(f, var, -longitud / 1000, longitud)
    raices: list[float] = []
    plegadas = []
    for c in crudas:
        r = c % longitud
        plegadas.append(0.0 if (longitud - r < 1e-9 * longitud or r == 0) else r)
    for r in sorted(plegadas):
        if not raices or abs(r - raices[-1]) > 1e-9 * max(1.0, longitud):
            raices.append(r)
    if len(raices) > 1 and abs(raices[0] + longitud - raices[-1]) < 1e-9 * longitud:
        raices.pop()
    faltan = K.no_cubiertos(raices, valores, f=f, var=var)
    # a missing root that is exactly k·pi/q is proved by substitution and goes
    # out as an EXACT family: x = pi is no «3.14159265359»
    from academic_core.domain.circuits.mathlab import graficas_ceros
    exactas = {round(mx.valor_real(p.expr(), {}), 9): p
               for p in graficas_ceros.ceros_exactos_en_la_rejilla(f, var, faltan)}
    nuevas = [Familia(mx.ZERO if (p.es_pi and p.coeficiente == 0) else p.expr(),
                      D.punto_pi(periodo).expr(),
                      "valor exacto hallado por barrido y comprobado sustituyendo")
              for p in exactas.values()]
    faltan = [r for r in faltan if all(abs(r - v) > 1e-6 for v in exactas) and not graficas_ceros.en_un_agujero(f, var, r)]
    aproximadas = [K.raiz_certificada(f, var, r) for r in faltan]
    sin_reales = (not familias and not raices
                  and K.sin_ceros_en(f, var, 0.0, longitud))
    return aproximadas, longitud, sin_reales, nuevas


def _sumandos(e: mx.Expr):
    """``(signo, término)`` over the additive tree, so a shift shows up as one.

    ``trig._factores`` splits products and never splits a sum: it hands back
    ``x + pi/3`` as ONE factor, so the constant term was invisible and every
    shifted argument came out as «not affine». Splitting the sum is what turns
    ``x + pi/3`` into ``(1, pi/3)`` and makes ``sen(x + pi/3) = 0`` solvable.
    """
    if isinstance(e, mx.Add):
        yield from _sumandos(e.left)
        yield from _sumandos(e.right)
    elif isinstance(e, mx.Sub):
        yield from _sumandos(e.left)
        for signo, termino in _sumandos(e.right):
            yield -signo, termino
    elif isinstance(e, mx.Neg):
        for signo, termino in _sumandos(e.arg):
            yield -signo, termino
    else:
        yield Fraction(1), e


def _escalar_de_x(termino: mx.Expr, var: str) -> Fraction | None:
    """``a`` when the term is exactly ``a·var``, and ``None`` when it is not.

    ``x^2`` arrives as a ``Pow`` and is not ``a·x``: reading the power as a
    scaling would give ``sen(x^2)`` a frequency of 2. ``1/x`` is a ``Div`` with
    the variable below and is not affine either — inverting ``u = 1/x`` gives
    ``x = 1/u``, which is not ``(base − b)/a`` and has to be refused rather than
    mangled into ``x = base``.
    """
    if termino == mx.Sym(var):
        return Fraction(1)
    if isinstance(termino, mx.Div):
        return None                          # handled by _afine, or not affine
    coeficiente, factores = trig._factores(termino)
    return coeficiente if factores == [mx.Sym(var)] else None


def _afine(e: mx.Expr, var: str) -> tuple[Fraction | None, mx.Expr]:
    """``(a, b)`` for ``e = a·var + b``; ``a is None`` when ``e`` is not affine.

    ``a is None`` covers two cases the caller has to tell apart: a constant
    argument (``u = 3``) and a genuinely non-affine one (``u = sin(x)``).
    Neither can be inverted, and both are reported rather than approximated.

    ``u = a·var + b`` exactly, so with no constant term ``b`` is zero — reading
    the coefficient as the constant term is what produced the nonsense
    «x = (pi/2 − 1)» for ``sin(x) = 1``.
    """
    # A quotient by a plain number scales the whole affine form and stays affine:
    # (2·x + 1)/3 is (2/3)·x + 1/3, and refusing it threw away a family of
    # perfectly good solutions. It also fixes x/2, whose coefficient is 1/2 and
    # not the 2 of the divisor — reading the divisor as the scale gave
    # «sen(x/2) = 1 → x = pi/4» where the answer is pi/2.
    if isinstance(e, mx.Div) and isinstance(e.right, mx.Num) \
            and not mx.variables(e.right) and e.right.value != 0:
        divisor = e.right.value
        a, b = _afine(e.left, var)
        return (a / divisor if a is not None else None,
                _divide_por_constante(b, divisor))
    a = Fraction(0)
    constantes: list[mx.Expr] = []
    for signo, termino in _sumandos(e):
        escalar = _escalar_de_x(termino, var)
        if escalar is not None:
            a += signo * escalar
        elif mx.variables(termino):
            return _afine_por_partes(e, var)     # «-2·x», «2·(x+1)»…; sin(x), x^2, x/(x+1) siguen siendo None
        else:
            constantes.append(termino if signo > 0 else mx.Neg(termino))
    if not constantes:
        b = mx.ZERO
    elif len(constantes) == 1:
        b = constantes[0]
    else:
        b = mx.Add(*constantes)
    return (a if a != 0 else None), b


def _afine_por_partes(e: mx.Expr, var: str) -> tuple[Fraction | None, mx.Expr]:
    """``a·var + b`` cuando está escrito con signos, paréntesis o cocientes: ``-2*x - 1``, ``2*(x + 1)``, ``-x/3 + 1``.

    Sin esto ``sin(-2*x)`` no se dejaba invertir, y ``x·sin(-2*x - 1) = 0`` perdía todas las soluciones del seno."""

    def leer(n: mx.Expr) -> tuple[Fraction, list[tuple[Fraction, mx.Expr]]] | None:
        if n == mx.Sym(var):
            return Fraction(1), []
        if var not in mx.variables(n):
            return Fraction(0), [(Fraction(1), n)]
        if isinstance(n, mx.Neg):
            dentro, por = leer(n.arg), Fraction(-1)
        elif isinstance(n, (mx.Add, mx.Sub)):
            p, q, s = leer(n.left), leer(n.right), 1 if isinstance(n, mx.Add) else -1
            return None if p is None or q is None else (p[0] + s * q[0], p[1] + [(s * k, t) for k, t in q[1]])
        elif isinstance(n, mx.Mul) and mx.exact_value(n.left) is not None:
            dentro, por = leer(n.right), Fraction(mx.exact_value(n.left))
        elif isinstance(n, mx.Mul) and mx.exact_value(n.right) is not None:
            dentro, por = leer(n.left), Fraction(mx.exact_value(n.right))
        elif isinstance(n, mx.Div) and mx.exact_value(n.right):
            dentro, por = leer(n.left), 1 / Fraction(mx.exact_value(n.right))
        else:
            return None
        return None if dentro is None else (por * dentro[0], [(por * k, t) for k, t in dentro[1]])

    leido = leer(e)
    if leido is None or leido[0] == 0:
        return None, mx.ZERO
    b, suma = mx.ZERO, Fraction(0)
    for k, t in leido[1]:
        valor = mx.exact_value(t)
        if valor is not None:
            suma += k * valor
            continue
        trozo = t if k == 1 else mx.Neg(t) if k == -1 else _divide_por_constante(t, 1 / k)
        b = trozo if b == mx.ZERO else mx.Add(b, trozo)
    if suma:
        b = mx.Num(suma) if b == mx.ZERO else mx.Add(b, mx.Num(suma)) if suma > 0 else mx.Sub(b, mx.Num(-suma))
    return leido[0], b


def _como_expresion(c) -> mx.Expr:
    return c if isinstance(c, mx.Expr) else mx.Num(c)


def _fuera_de_rango(c) -> bool:
    """``|c| > 1`` for sine and cosine — numerically when it is not rational."""
    racional = mx.exact_value(_como_expresion(c))
    if racional is not None:
        return racional < -1 or racional > 1
    valor = mx.evaluate(_como_expresion(c))
    return valor is not None and abs(valor.real) > 1


def _es_uno(c) -> bool:
    return mx.exact_value(_como_expresion(c)) == 1


def _es_menos_uno(c) -> bool:
    return mx.exact_value(_como_expresion(c)) == -1


def _medio_pi(media: Fraction) -> mx.Expr:
    """``pi/2`` and ``-pi/2`` written as a multiple of pi, not as a fraction."""
    return mx.Mul(mx.Num(media), mx.PI)


def _soluciones_seno(c, u: mx.Expr, var: str):
    """``sin(u) = c``: two families, one when ``c = ±1`` where they merge."""
    if _fuera_de_rango(c):
        return [], [f"|{mx.text(_como_expresion(c))}| > 1: el seno no pasa de 1, "
                    "así que no hay solución"]
    alfa, multiplo, nota = _inversa("sin", c)
    hipotesis = [nota] if nota else [
        "el valor es notable: la solución se escribe como múltiplo exacto de pi"]
    if _es_uno(c) or _es_menos_uno(c):
        # sin(u) = 1 gives u = pi/2 + 2k·pi ; sin(u) = -1 gives u = -pi/2 + 2k·pi
        media = Fraction(1, 2) if _es_uno(c) else Fraction(-1, 2)
        familias = [Familia(_medio_pi(media), _dos_pi(),
                            "sin(u)=±1 en u = ±pi/2 + 2k·pi")]
    else:
        beta = mx.Sub(_pi(), alfa)
        familias = [
            Familia(alfa, _dos_pi(), "sin(u)=c en u = arcsin(c) + 2k·pi"),
            Familia(beta, _dos_pi(), "sin(u)=c en u = pi − arcsin(c) + 2k·pi"),
        ]
    return _trasladar(familias, u, var), hipotesis


def _soluciones_coseno(c, u: mx.Expr, var: str):
    if _fuera_de_rango(c):
        return [], [f"|{mx.text(_como_expresion(c))}| > 1: el coseno no pasa de "
                    "1, así que no hay solución"]
    alfa, _multiplo, nota = _inversa("cos", c)
    familias = [
        Familia(alfa, _dos_pi(), "cos(u)=c en u = arccos(c) + 2k·pi"),
        Familia(mx.Neg(alfa), _dos_pi(), "cos(u)=c en u = −arccos(c) + 2k·pi"),
    ]
    if _es_uno(c):
        familias = familias[:1]  # both branches are the same angle at c = 1
    return _trasladar(familias, u, var), [nota] if nota else []


def _soluciones_tangente(c, u: mx.Expr, var: str):
    alfa, _multiplo, nota = _inversa("tan", c)
    hipotesis = ["la tangente tiene periodo pi, no 2pi: por eso el paso es pi"]
    if nota:
        hipotesis.append(nota)
    familias = [Familia(alfa, _pi(), "tan(u)=c en u = arctan(c) + k·pi")]
    return _trasladar(familias, u, var), hipotesis


def _trasladar(familias: list[Familia], u: mx.Expr, var: str) -> list[Familia]:
    """Invert ``u = ...`` into ``x = ...`` when possible; otherwise say so."""
    salida: list[Familia] = []
    for familia in familias:
        invertida = _invertir(u, familia.base, familia.paso, var)
        if invertida is None:
            familia = Familia(
                familia.base, familia.paso, familia.metodo,
                f"las soluciones son para «{mx.text(u)}»; deshacer ese cambio de "
                "variable no está resuelto todavía, así que no se escribe en x (§5.4)",
                en_x=False)
            salida.append(familia)
            continue
        base, paso, _ = invertida
        salida.append(Familia(base, paso, familia.metodo, familia.hipotesis))
    return salida


MOTIVO_SIN_CASO = (
    "ninguno de los casos de T-12 encaja aquí (sin/cos/tangente igual a una "
    "constante, a·sin+b·cos, o un polinomio en una de las tres). Eso NO quiere "
    "decir que no haya soluciones: quiere decir que este motor todavía no lo "
    "resuelve, y no va a devolver una respuesta inventada (§5.4)")


def _divide_por_constante(e: mx.Expr, a: Fraction) -> mx.Expr:
    """``2·pi`` over 2 as ``pi``, and ``-pi/2`` over 2 as ``-pi/4``.

    Folding the coefficient instead of writing a quotient is the difference
    between an answer a student recognises and one they have to re-read, and it
    is also what keeps ``1/2·(-1/2·pi)`` from ever appearing.
    """
    if isinstance(e, mx.Neg):
        return mx.Neg(_divide_por_constante(e.arg, a))
    if mx.exact_value(e) == 0:
        # 0 over anything is 0, and writing it as a quotient is how «x/2» came
        # back with a constant term of «0/2» that then leaked into every answer
        # derived from it
        return mx.ZERO
    if isinstance(e, mx.Div) and isinstance(e.right, mx.Num) and e.right.value != 0:
        acumulado = e.right.value * a
        if acumulado.denominator == 1 and acumulado != 0:
            return _divide_por_constante(e.left, acumulado)
    # sqrt(m)/k is sqrt(m/k²): writing it as a quotient leaves sqrt(12)/2 where
    # the student expects sqrt(3)
    if isinstance(e, mx.Div) and isinstance(e.left, mx.Root) \
            and e.left.degree == 2 and isinstance(e.right, mx.Num):
        dentro = mx.exact_value(e.left.radicand)
        if dentro is not None and e.right.value != 0:
            nuevo = Fraction(dentro) / (e.right.value ** 2)
            if nuevo.denominator == 1 and nuevo >= 0:
                return mx.Root(2, mx.Num(nuevo))
    coeficiente, factores = trig._factores(e)
    nuevo = coeficiente / a if a != 0 else coeficiente
    if nuevo == 0:
        # a coefficient of zero must come out as the plain zero: handing it to
        # _desde_factores is what wrote «-0» as the base of a whole family
        return mx.ZERO
    if factores:
        return trig._desde_factores(nuevo, factores)
    # A bare quotient of two rationals is one rational. Writing «-6/3» as the
    # answer to «3x = -6» is not wrong, it is unreadable, and the student has to
    # reduce it by hand to find out the solver got it right.
    racional = mx.exact_value(e)
    return mx.Num(racional / a) if racional is not None else mx.Div(e, mx.Num(a))


def _invertir(u: mx.Expr, base: mx.Expr, paso: mx.Expr, var: str
              ) -> tuple[mx.Expr, mx.Expr, str] | None:
    """Turn ``u = base + paso·k`` into ``x = ...``, when ``u`` is affine in x.

    ``u = a·x + b`` → ``x = (base − b)/a + (paso/a)·k``. When ``u`` is anything
    else the inversion is simply not available, and that is said instead of
    approximated.
    """
    a, b = _afine(u, var)
    if a is None or a == 0:
        return _invertir_con_letras(u, base, paso, var)
    if b != mx.ZERO:
        lleno, corrido = _en_pi(base), _en_pi(b)
        if lleno and corrido:                                # «pi/2 − 1», y no «1/2·(pi − 2)» ni «−1·(pi/3 − 2)»
            return (_de_pi((lleno[0] - corrido[0]) / a, (lleno[1] - corrido[1]) / a), _simplifica_paso(_divide_por_constante(paso, abs(a))), "")
    if a < 0:                                                # x = (b − base)/|a|, y el paso en positivo: es el mismo conjunto
        a, base, b = -a, mx.Neg(base) if b == mx.ZERO else mx.Sub(b, base), mx.ZERO
    nuevo_base = _simplifica_base(mx.Sub(base, b) if b != mx.ZERO else base)
    if a != 1:
        nuevo_base = _divide_por_constante(nuevo_base, a)
    nuevo_paso = paso if a == 1 else _divide_por_constante(paso, a)
    return _simplifica_base(nuevo_base), _simplifica_paso(nuevo_paso), ""


def _en_pi(e: mx.Expr) -> tuple[Fraction, Fraction] | None:
    """``(q, r)`` si ``e`` es exactamente ``q·pi + r``, con ``q`` y ``r`` racionales."""
    if e == mx.PI:
        return Fraction(1), Fraction(0)
    valor = mx.exact_value(e)
    if valor is not None:
        return Fraction(0), Fraction(valor)
    if isinstance(e, mx.Neg):
        p = _en_pi(e.arg)
        return p and (-p[0], -p[1])
    if isinstance(e, (mx.Add, mx.Sub)):
        p, q, s = _en_pi(e.left), _en_pi(e.right), 1 if isinstance(e, mx.Add) else -1
        return p and q and (p[0] + s * q[0], p[1] + s * q[1])
    if isinstance(e, mx.Mul):
        p, q = _en_pi(e.left), _en_pi(e.right)
        if not p or not q or (p[0] and q[0]):
            return None
        return p[0] * q[1] + q[0] * p[1], p[1] * q[1]
    if isinstance(e, mx.Div):
        p, q = _en_pi(e.left), _en_pi(e.right)
        return (p[0] / q[1], p[1] / q[1]) if p and q and not q[0] and q[1] else None
    return None


def _de_pi(q: Fraction, r: Fraction) -> mx.Expr:
    """``q·pi + r`` como se escribe a mano: el positivo delante."""
    if q == 0:
        return mx.Num(r)
    angulo = mx.PI if abs(q) == 1 else _medio_pi(abs(q))
    if r == 0:
        return angulo if q > 0 else mx.Neg(angulo)
    if q < 0 < r:
        return mx.Sub(mx.Num(r), angulo)
    if q > 0:
        return mx.Add(angulo, mx.Num(r)) if r > 0 else mx.Sub(angulo, mx.Num(-r))
    return mx.Sub(mx.Neg(angulo), mx.Num(-r))


def _invertir_con_letras(u: mx.Expr, base: mx.Expr, paso: mx.Expr, var: str) -> tuple[mx.Expr, mx.Expr, str] | None:
    """``u = m·x + c`` con ``m`` constante pero no racional: ``sin(pi*x) = 0`` da ``x = k``, y ``sin(sqrt(2)*x) = 0``, múltiplos de ``pi/√2``."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios

    lineal = cuasipolinomios._lineal(u, var)
    if lineal is None or mx.variables(lineal[0]) or mx.variables(lineal[1]):
        return None
    m, c = lineal
    valor = mx.valor_real(m, {})
    if valor is None or abs(valor) < 1e-12:
        return None
    mp, bp, cp, pp = _en_pi(m), _en_pi(base), _en_pi(c), _en_pi(paso)
    if mp and bp and cp and pp and mp[1] == 0 and (bp[1] == cp[1] == pp[1] == 0):
        return mx.Num((bp[0] - cp[0]) / mp[0]), mx.Num(abs(pp[0] / mp[0])), ""       # pi/pi se va: x = 1/2 + k
    if bp and cp:
        base, c = _de_pi(bp[0] - cp[0], bp[1] - cp[1]), mx.ZERO
    signo = 1 if valor > 0 else -1
    limpia = cuasipolinomios.limpio
    try:
        return (limpia(mx.Div(mx.Sub(base, c), m)), limpia(mx.Div(mx.Mul(mx.Num(Fraction(signo)), paso), m)), "")
    except Exception:  # noqa: BLE001 - sin forma limpia no se escribe en x
        return None


def _simplifica_paso(paso: mx.Expr) -> mx.Expr:
    """``2·pi/2`` → ``pi`` and ``1·pi`` → ``pi``: the step reads as the student writes it."""
    coeficiente, factores = trig._factores(paso)
    if factores == [mx.Const("pi")]:
        if coeficiente == 1:
            return mx.PI
        if coeficiente == -1:
            return mx.Neg(mx.PI)
        return mx.Mul(mx.Num(coeficiente), mx.PI)
    return paso


def _raiz_cuadratica(c2: Fraction, c1: Fraction, discriminante: Fraction,
                     signo: int) -> mx.Expr:
    """``(-c1 + signo·sqrt(D))/(2·c2)`` as ``A ± B·sqrt(r)``, ``r`` square-free.

    ``sqrt(p/q) = sqrt(p·q)/q``, and the largest square ``s²`` dividing ``p·q``
    comes out as ``s``. Exact in every step; only the form changes.
    """
    a = -c1 / (2 * c2)
    if discriminante == 0:
        return mx.Num(a)
    producto = discriminante.numerator * discriminante.denominator
    fuera, dentro, d = 1, producto, 2
    while d * d <= dentro:
        while dentro % (d * d) == 0:
            dentro //= d * d
            fuera *= d
        d += 1
    b = Fraction(signo * fuera, discriminante.denominator) / (2 * c2)
    if dentro == 1 or b == 0:
        return mx.Num(a + (b if dentro == 1 else 0))
    radical = mx.Root(2, mx.Num(Fraction(dentro)))
    termino = radical if abs(b) == 1 else mx.Mul(mx.Num(abs(b)), radical)
    if a == 0:
        return termino if b > 0 else mx.Neg(termino)
    return mx.Add(mx.Num(a), termino) if b > 0 else mx.Sub(mx.Num(a), termino)


def _raiz_exacta(valor: Fraction) -> mx.Expr:
    """``sqrt(valor)`` exactly: a rational root when there is one, else the root."""
    from academic_core.domain.circuits.mathlab.mvexpr_valor_exacto import _exact_root
    raiz = _exact_root(valor, 2)
    if raiz is not None:
        return mx.Num(raiz)
    return mx.Root(2, mx.Num(valor))


def _simplifica_base(e: mx.Expr) -> mx.Expr:
    """``pi − 0·pi`` → ``pi`` and ``pi − pi/6`` → ``5·pi/6``: the answer must read well."""
    if isinstance(e, mx.Sub) and e.left == e.right:
        # «sin(3x + pi/2) = 1» gives pi/2 - pi/2, and the factor reader turns
        # that into a negative zero that then travels through the whole answer
        return mx.ZERO
    # Recurse into children first. «pi - 0*pi - pi/4» only folds once its own
    # children have folded, and that is not obvious until it has happened once.
    if isinstance(e, mx.Sub):
        e = mx.Sub(_simplifica_base(e.left), _simplifica_base(e.right))
    elif isinstance(e, mx.Neg):
        e = mx.Neg(_simplifica_base(e.arg))
    coeficiente, factores = trig._factores(e)
    if coeficiente == 0:
        return mx.ZERO
    if isinstance(e, mx.Sub):
        izquierda, derecha = e.left, e.right
        # the sign is read through _terminos, not _factores: a negative angle is
        # written «Neg(...)», and _factores does not look inside one, so
        # «pi - -pi/4» came back unfolded and the chart lost a critical point
        t1, t2 = trig._terminos(izquierda), trig._terminos(derecha)
        if len(t1) == 1 and len(t2) == 1:
            s1, n1 = t1[0]
            s2, n2 = t2[0]
            c1 = trig._multiplo_de_pi(n1)
            c2 = trig._multiplo_de_pi(n2)
            if c1 is not None and c2 is not None:
                total = s1 * c1 - s2 * c2
                if total == 0:
                    return mx.ZERO
                return mx.PI if total == 1 else _medio_pi(total)
        if derecha == mx.ZERO:
            return izquierda
        if izquierda == mx.ZERO:
            return mx.Neg(derecha)
    if coeficiente != 1 and len(factores) == 1:
        return trig._desde_factores(coeficiente, factores)
    return e
