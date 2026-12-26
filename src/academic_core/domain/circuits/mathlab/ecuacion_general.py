# SPDX-License-Identifier: MIT
"""Ecuaciones reales en una incógnita que no son trigonométricas (o no solo).

El resolvedor de T-12 (:mod:`ecuaciones`) trabaja por familias trigonométricas;
este módulo cubre el resto con el mismo criterio de «todas las soluciones, cada
una comprobada»:

1. polinómicas, racionales, con valor absoluto y con raíces: :func:`raices.ceros`
   (Sturm, exacto y completo cuando el caso lo permite);
2. exponenciales: si es un polinomio en u = b^(g·x) se resuelve en u > 0 y
   x = log_b(u)/g (exacto y completo);
3. logarítmicas: polinomio en u = ln(x), o suma de logaritmos de la misma base
   igual a una constante ⇒ producto de argumentos = b^c (dominio comprobado);
4. el resto: todas las raíces reales en una ventana (barrido + Brent, raíces
   dobles incluidas) y, para cada una, una forma exacta (racional, √, π, ln)
   aceptada solo si al sustituirla la ecuación se anula exactamente.

Spec: MATH_LAB T-12 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Solucion, Resultado, exactifica, resolver.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

VENTANA = 50.0


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


@dataclass(frozen=True)
class Solucion:
    exacta: expresiones_ast.Expr | None
    valor: float

    def texto(self) -> str:
        if self.exacta is None:
            return f"≈ {self.valor:.12g}"
        if isinstance(self.exacta, expresiones_ast.RealRoot):
            # exacta, pero no dice cuánto vale a simple vista: se acompaña del decimal
            return f"{mvexpr_presentacion.text(self.exacta)} ≈ {self.valor:.12g}"
        texto = mvexpr_presentacion.text(self.exacta)
        if any(isinstance(n, expresiones_ast.Call) and n.name in ("W", "Wm1") for n in mvexpr_walk._walk(self.exacta)):
            return f"{texto} ≈ {self.valor:.12g}"             # la W tampoco está en la calculadora
        return texto


@dataclass(frozen=True)
class Resultado:
    soluciones: tuple[Solucion, ...]
    completo: bool
    metodo: str

    def texto(self, var: str = "x") -> str:
        if not self.soluciones:
            base = "sin soluciones reales"
        else:
            base = ", ".join(f"{var} {s.texto()}" if s.exacta is None else f"{var} = {s.texto()}" for s in self.soluciones[:24])
            if len(self.soluciones) > 24:
                base += f"… y {len(self.soluciones) - 24} más"
        if not self.completo:
            base += f" (todas las de [−{VENTANA:g}, {VENTANA:g}])"
        return base


def _limpio(e):
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(e)


def _es_cero_exacto(e: expresiones_ast.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import verify as V

    s = _limpio(e)
    if mvexpr_valor_exacto.exact_value(s) == 0:
        return True
    try:
        iguales, _, _ = V.check_equivalence(s, expresiones_ast.Num(Fraction(0)))
        return bool(iguales)
    except Exception:  # noqa: BLE001
        return False


def _dominio_ok(f: expresiones_ast.Expr, var: str, x: float) -> bool:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(f, {var: x})
    except (ValueError, ZeroDivisionError, OverflowError):
        return False
    return v is not None and (abs(v) < 1e-7 * max(1.0, _escala(f, var, x)) or _cruza(f, var, x, abs(v)))


def _cruza(f, var, x: float, residuo: float) -> bool:
    """f cambia de signo en x y ahí es más pequeña que alrededor (en una asíntota es más grande).

    Con ``sinh(x − 3)·cos(x)`` en −48,69, el último decimal de x ya mueve f en millones: el residuo solo no dice nada."""
    def valor(d):
        try:
            return mvexpr_evaluacion_especiales.valor_real(f, {var: x + d})
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
    for lejos in (1e-9, 1e-7, 1e-5):
        d = lejos * max(1.0, abs(x))
        p, q = valor(-d), valor(d)
        if p is not None and q is not None and p * q < 0 and residuo < 1e-3 * min(abs(p), abs(q)):
            return True
    return False


def _escala(f, var, x) -> float:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = P.as_poly(f)
        tot = 0.0
        for m, c in p.items():
            t = abs(float(c))
            for v, k in m:
                val = x if v == var else 1.0
                if P.is_atom(v):
                    w = mvexpr_evaluacion_especiales.valor_real(mvexpr_parser.parse(P.atom_text(v)), {var: x})
                    val = abs(w) if w is not None else 1.0
                t *= abs(val) ** k
            tot += t
        return tot
    except Exception:  # noqa: BLE001
        return 1.0


# ---------------------------------------------------------------------------
# exponenciales: polinomio en u = b^(g·x)
# ---------------------------------------------------------------------------


def _exponenciales(f: expresiones_ast.Expr, var: str):
    """Lista de (base, coeficiente de x) de cada b^(c·x) o e^(c·x) que aparece."""
    out = []

    def visita(n):
        if isinstance(n, expresiones_ast.Pow) and var in mvexpr_walk.variables(n.exponent) and \
                var not in mvexpr_walk.variables(n.base):
            out.append((n.base, n.exponent))
        if isinstance(n, expresiones_ast.Call) and n.name == "exp" and var in mvexpr_walk.variables(n.args[0]):
            out.append((expresiones_ast.Const("e"), n.args[0]))
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, expresiones_ast.Expr):
                visita(c)
        for a in getattr(n, "args", ()) or ():
            if isinstance(a, expresiones_ast.Expr):
                visita(a)
    visita(f)
    return out


def _por_binomio(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    """a·xⁿ + b·xᵐ = 0 (m < n): x = 0 si m > 0, y xⁿ⁻ᵐ = −b/a con su raíz exacta
    (x³ = 2 → ∛2; antes salía ≈ 1,2599 «solo numérico», auditoría 2026-10-12)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    c = RZ._polinomio_de(f, var)
    if c is None:
        return None
    c = RZ._recorta(c)
    usados = [k for k, v in enumerate(c) if v != 0]
    if len(usados) != 2 or usados[1] - usados[0] < 3:
        return None          # grado ≤ 2 tras sacar factor: los casos de raíces ya lo hacen
    m, n = usados
    a, b = Fraction(c[n]), Fraction(c[m])
    k = n - m
    q = -b / a
    sols = [Solucion(expresiones_ast.Num(Fraction(0)), 0.0)] if m > 0 else []

    def raiz(v: Fraction) -> expresiones_ast.Expr:
        return _limpio(expresiones_ast.Root(k, expresiones_ast.Num(v)))
    if k % 2:
        e = raiz(abs(q)) if q > 0 else _limpio(expresiones_ast.Neg(raiz(-q)))
        sols.append(Solucion(e, math.copysign(abs(float(q)) ** (1 / k), float(q))))
    elif q > 0:
        e = raiz(q)
        v = float(q) ** (1 / k)
        sols += [Solucion(_limpio(expresiones_ast.Neg(e)), -v), Solucion(e, v)]
    trace.regla("ecuacion.binomio", f"{var}^{k} = {q}: raíz {k}-ésima real exacta",
                why="una ecuación binomia se resuelve con la raíz n-ésima: una sola real "
                    "si n es impar, ± si n es par y el segundo miembro es positivo")
    return Resultado(tuple(sorted(sols, key=lambda s_: s_.valor)), True, "ecuación binomia")


def _por_cardano(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    """Polinomios de grado 3 o 4 sin raíz racional: raíces reales exactas por Cardano
    (forma trigonométrica si son tres reales) o Ferrari (x³ − 3x + 1 = 0 salía ≈)."""
    from academic_core.domain.circuits.mathlab import cubica as CU
    from academic_core.domain.circuits.mathlab import raices as RZ

    c = RZ._polinomio_de(f, var)
    if c is None:
        return None
    c = RZ._recorta([Fraction(x) for x in c])
    if len(c) not in (4, 5) or any(x.denominator > 10 ** 6 for x in c):
        return None
    # si tiene raíz racional, los casos de raíces ya lo hacen mejor
    from academic_core.domain.circuits.mathlab import calculadoras_series as K

    if any(RZ._eval(c, r) == 0 for r in K._candidatas(c)):
        return None
    try:
        trozos = CU.raices(c) if len(c) == 4 else CU.raices_cuartica(c)
    except (UnsupportedError, ValidationError, ArithmeticError):
        return None
    sols = []
    for t in trozos:
        if t[0] != "real":
            continue
        v = mvexpr_evaluacion_especiales.valor_real(t[1], {})
        if v is not None:
            sols.append(Solucion(t[1], v))
    trace.regla("ecuacion.cardano" if len(c) == 4 else "ecuacion.ferrari",
                "grado " + str(len(c) - 1) + " sin raíces racionales: fórmula por radicales",
                why="Cardano (con la forma trigonométrica cuando las tres raíces son reales) o "
                    "Ferrari: raíces exactas, no aproximadas")
    return Resultado(tuple(sorted(sols, key=lambda s_: s_.valor)), True, "fórmula por radicales")


def _por_bases_distintas(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    """A·b₁^(p₁) = B·b₂^(p₂) con exponentes lineales: ln de ambos lados es lineal en x
    (2ˣ = 3^(x−1) → x = ln 3/(ln 3 − ln 2))."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    if not isinstance(f, expresiones_ast.Sub):
        return None

    def ln_lineal(e):
        """ln e = α·x + β (α, β expresiones constantes) si e es producto de c^(lineal)."""
        if isinstance(e, expresiones_ast.Mul):
            a1, a2 = ln_lineal(e.left), ln_lineal(e.right)
            if a1 is None or a2 is None:
                return None
            return expresiones_ast.Add(a1[0], a2[0]), expresiones_ast.Add(a1[1], a2[1])
        if isinstance(e, expresiones_ast.Div):
            a1, a2 = ln_lineal(e.left), ln_lineal(e.right)
            if a1 is None or a2 is None:
                return None
            return expresiones_ast.Sub(a1[0], a2[0]), expresiones_ast.Sub(a1[1], a2[1])
        if not mvexpr_walk.depends(e, var):
            v = mvexpr_evaluacion_especiales.valor_real(e, {})
            if v is None or v <= 0:
                return None
            return expresiones_ast.Num(Fraction(0)), expresiones_ast.Call("ln", (e,))
        if isinstance(e, expresiones_ast.Pow) and not mvexpr_walk.depends(e.base, var):
            bv = mvexpr_evaluacion_especiales.valor_real(e.base, {})
            lin = Q._lineal(e.exponent, var)
            if bv is None or bv <= 0 or lin is None:
                return None
            lb = expresiones_ast.Call("ln", (e.base,))
            return expresiones_ast.Mul(lin[0], lb), expresiones_ast.Mul(lin[1], lb)
        if isinstance(e, expresiones_ast.Call) and e.name == "exp":
            lin = Q._lineal(e.args[0], var)
            return None if lin is None else (lin[0], lin[1])
        return None
    izq, der = ln_lineal(f.left), ln_lineal(f.right)
    if izq is None or der is None:
        return None
    if not any(isinstance(n, expresiones_ast.Pow) and mvexpr_walk.depends(n.exponent, var) for n in (f.left, f.right)) \
            and "exp" not in mvexpr_presentacion.text(f):
        return None
    alfa = _limpio(expresiones_ast.Sub(izq[0], der[0]))
    beta = _limpio(expresiones_ast.Sub(der[1], izq[1]))
    va = mvexpr_evaluacion_especiales.valor_real(alfa, {})
    if va is None or abs(va) < 1e-15:
        return None
    x = _limpio(expresiones_ast.Div(beta, alfa))
    v = mvexpr_evaluacion_especiales.valor_real(x, {})
    if v is None:
        return None
    trace.regla("ecuacion.ln_ambos", f"ln de ambos miembros: ({mvexpr_presentacion.text(alfa)})·{var} = "
                                     f"{mvexpr_presentacion.text(beta)} ⇒ {var} = {mvexpr_presentacion.text(x)}",
                why="los dos miembros son positivos y producto de potencias con exponente "
                    "lineal: su logaritmo es lineal en la incógnita")
    return Resultado((Solucion(x, float(v)),), True, "logaritmo de ambos miembros")


def _por_exponencial(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    from academic_core.domain.circuits.mathlab import raices as RZ

    exps = _exponenciales(f, var)
    if not exps:
        return None
    # misma base (por valor) y exponentes c·x + d con c racional
    b0 = float(mvexpr_evaluacion_especiales.valor_real(exps[0][0], {}))
    if b0 <= 0 or b0 == 1:
        return None
    coefs = []
    for b, ex in exps:
        bv = float(mvexpr_evaluacion_especiales.valor_real(b, {}))
        pe = RZ._polinomio_de(ex, var)
        if pe is None or len(RZ._recorta(pe)) > 2:
            return None
        pe = RZ._recorta(pe) + [Fraction(0)] * 2
        # b^(c x + d) = b^d·(b0^(c·ln b/ln b0))^x: se exige b = b0^q con q racional
        q = Fraction(math.log(bv) / math.log(b0)).limit_denominator(64)
        if abs(float(q) * math.log(b0) - math.log(bv)) > 1e-12:
            return None
        coefs.append(pe[1] * q)
    g = Fraction(0)
    for c in coefs:
        g = Fraction(math.gcd(g.numerator * c.denominator, c.numerator * g.denominator),
                     g.denominator * c.denominator) if g else abs(c)
    if g == 0:
        return None
    U = "u__"
    base = exps[0][0]
    # sustituye x = log_{b0}(u)/g: b^(c x + d) = b^d · u^(c·q/g)
    sust = expresiones_ast.Div(expresiones_ast.Call("ln", (expresiones_ast.Sym(U),)), expresiones_ast.Mul(expresiones_ast.Num(g), expresiones_ast.Call("ln", (base,))))
    h = _reescribe_exp(f, var, base, g, U)
    if h is None or var in mvexpr_walk.variables(h):
        return None
    coefs_u = RZ._polinomio_de(_limpio(h), U)
    if coefs_u is None:
        try:
            from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

            from academic_core.domain.circuits.mathlab import multiple_integrando

            razon = P.as_ratio(multiple_integrando._racional(_limpio(h)), U)
            coefs_u = RZ._polinomio_de(P.to_expr(razon.numerator), U) if razon else None
        except Exception:  # noqa: BLE001
            coefs_u = None
    if coefs_u is None or len(RZ._recorta(coefs_u)) < 2:
        return None
    raices = RZ.raices_polinomio(coefs_u).raices
    trace.regla("ecuacion.cambio_exp", f"u = {mvexpr_presentacion.text(base)}^({g}·{var}): "
                f"{mvexpr_presentacion.text(_limpio(h))} = 0 → u ∈ {{" +
                ", ".join(r.texto() for r in raices) + "}",
                why="la ecuación es un polinomio en una sola exponencial")
    sols = []
    for r in raices:
        if r.x <= 0:
            trace.regla("ecuacion.descarta", f"u = {r.texto()} ≤ 0: una exponencial es > 0")
            continue
        x = math.log(r.x) / (float(g) * math.log(b0))
        ex = _limpio(mvexpr_walk.substitute(sust, U, r.valor)) if r.exacta else None
        sols.append(Solucion(ex, x))
    return Resultado(tuple(sorted(sols, key=lambda s: s.valor)), True,
                     "cambio u = exponencial")


def _reescribe_exp(f, var, base, g, U):
    """f con cada exponencial escrita como potencia de u = base^(g·x)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    b0 = float(mvexpr_evaluacion_especiales.valor_real(base, {}))

    def rec(n):
        if isinstance(n, expresiones_ast.Pow) and var in mvexpr_walk.variables(n.exponent) and \
                var not in mvexpr_walk.variables(n.base):
            b, ex = n.base, n.exponent
        elif isinstance(n, expresiones_ast.Call) and n.name == "exp" and var in mvexpr_walk.variables(n.args[0]):
            b, ex = expresiones_ast.Const("e"), n.args[0]
        else:
            if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
                return type(n)(rec(n.left), rec(n.right))
            if isinstance(n, expresiones_ast.Neg):
                return expresiones_ast.Neg(rec(n.arg))
            if isinstance(n, expresiones_ast.Pow):
                return expresiones_ast.Pow(rec(n.base), n.exponent)
            return n
        bv = float(mvexpr_evaluacion_especiales.valor_real(b, {}))
        q = Fraction(math.log(bv) / math.log(b0)).limit_denominator(64)
        pe = RZ._recorta(RZ._polinomio_de(ex, var)) + [Fraction(0)] * 2
        k = pe[1] * q / g
        cte = expresiones_ast.Pow(b, expresiones_ast.Num(pe[0])) if pe[0] != 0 else None
        pot = expresiones_ast.Pow(expresiones_ast.Sym(U), expresiones_ast.Num(k))
        return pot if cte is None else expresiones_ast.Mul(cte, pot)
    return rec(f)


# ---------------------------------------------------------------------------
# logaritmos
# ---------------------------------------------------------------------------


def _por_logaritmo(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    """Σ kᵢ·log_b(pᵢ(x)) = c con kᵢ enteros: Πpᵢ^kᵢ = b^c, y polinomios en ln(x)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    # polinomio en ln(x)
    U = "u__"
    g = mvexpr_walk.substitute(f, var, expresiones_ast.Call("exp", (expresiones_ast.Sym(U),)))
    g = _limpio(g)
    if var not in mvexpr_walk.variables(g) and U in mvexpr_walk.variables(g):
        coefs = RZ._polinomio_de(g, U)
        if coefs is not None and len(RZ._recorta(coefs)) >= 2:
            raices = RZ.raices_polinomio(coefs).raices
            trace.regla("ecuacion.cambio_ln", f"u = ln({var}): {mvexpr_presentacion.text(g)} = 0 → u ∈ {{" +
                        ", ".join(r.texto() for r in raices) + "}",
                        why="polinomio en ln x; x = e^u > 0")
            sols = [Solucion(_limpio(expresiones_ast.Call("exp", (r.valor,))) if r.exacta else None,
                             math.exp(r.x)) for r in raices]
            return Resultado(tuple(sorted(sols, key=lambda s: s.valor)), True,
                             "cambio u = ln x")
    # suma de logaritmos: misma base b en todos ⇒ se multiplica por ln b
    f = _misma_base(f)
    try:
        p = P.as_poly(_a_ln(f))
    except Exception:  # noqa: BLE001
        return None
    logs, resto = {}, Fraction(0)
    for m, c in p.items():
        if not m:
            resto += c
            continue
        if len(m) == 1 and m[0][1] == 1 and P.is_atom(m[0][0]) and \
                P.es_llamada(m[0][0], "ln"):
            logs[m[0][0]] = c          # también ln(constante): entra en el producto
        else:
            return None
    if not logs:
        return None
    # todos con el mismo factor 1/ln(b): c·ln(p) → k = c/c0 entero
    c0 = min(logs.values(), key=abs)
    ks = {a: v / c0 for a, v in logs.items()}
    if any(k.denominator != 1 for k in ks.values()):
        return None
    # Σ k·ln(p) = −resto/c0 ⇒ Π p^k = e^(−resto/c0)
    lado = -resto / c0
    args = {a: mvexpr_parser.parse(P.atom_text(a)[3:-1]) for a in ks}
    num, den = [], []
    for a, k in ks.items():
        (num if k > 0 else den).append(expresiones_ast.Pow(args[a], expresiones_ast.Num(abs(k))))
    prod_num = num[0] if num else expresiones_ast.Num(Fraction(1))
    for t in num[1:]:
        prod_num = expresiones_ast.Mul(prod_num, t)
    prod_den = den[0] if den else expresiones_ast.Num(Fraction(1))
    for t in den[1:]:
        prod_den = expresiones_ast.Mul(prod_den, t)
    eq = expresiones_ast.Sub(prod_num, expresiones_ast.Mul(expresiones_ast.Call("exp", (expresiones_ast.Num(lado),)), prod_den))
    eq = _limpio(eq)
    trace.regla("ecuacion.logs", f"Σ logaritmos = cte ⇒ {mvexpr_presentacion.text(eq)} = 0",
                why="ln a + ln b = ln(ab); se exponencia y luego se exige dominio")
    try:
        r = RZ.ceros(eq, var)
    except Exception:  # noqa: BLE001
        return None
    sols = []
    for z in r.raices:
        if all(mvexpr_evaluacion_especiales.valor_real(arg, {var: z.x}) is not None and
               float(mvexpr_evaluacion_especiales.valor_real(arg, {var: z.x})) > 0 for arg in args.values()):
            sols.append(Solucion(z.valor if z.exacta else None, z.x))
        else:
            trace.regla("ecuacion.descarta", f"{var} = {z.texto()} fuera del dominio de los "
                        "logaritmos (argumento ≤ 0)")
    return Resultado(tuple(sols), r.completo, "propiedades de los logaritmos")


def _terminos(e: expresiones_ast.Expr, signo: int = 1):
    if isinstance(e, expresiones_ast.Add):
        yield from _terminos(e.left, signo)
        yield from _terminos(e.right, signo)
    elif isinstance(e, expresiones_ast.Sub):
        yield from _terminos(e.left, signo)
        yield from _terminos(e.right, -signo)
    elif isinstance(e, expresiones_ast.Neg):
        yield from _terminos(e.arg, -signo)
    else:
        yield signo, e


def _misma_base(f: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Si todos los logaritmos son log(b, ·) con la misma base constante b, la
    ecuación se multiplica por ln b: log_b(X) → ln X y cada término sin
    logaritmo t → t·ln b. Mismo conjunto de soluciones (ln b ≠ 0)."""
    bases = set()

    def busca(n):
        if isinstance(n, expresiones_ast.Call) and n.name in ("log", "log10"):
            b = n.args[0] if n.name == "log" else expresiones_ast.Num(Fraction(10))
            if mvexpr_walk.variables(b):
                bases.add("var")
            bases.add(mvexpr_presentacion.text(b))
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, expresiones_ast.Expr):
                busca(c)
        for a in getattr(n, "args", ()) or ():
            if isinstance(a, expresiones_ast.Expr):
                busca(a)
    busca(f)
    if len(bases) != 1 or "var" in bases:
        return f
    b = mvexpr_parser.parse(next(iter(bases)))

    def quita(n):
        if isinstance(n, expresiones_ast.Call) and n.name == "log":
            return expresiones_ast.Call("ln", (quita(n.args[1]),))
        if isinstance(n, expresiones_ast.Call) and n.name == "log10":
            return expresiones_ast.Call("ln", (quita(n.args[0]),))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(quita(n.left), quita(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(quita(n.arg))
        return n
    lnb = expresiones_ast.Call("ln", (b,))
    out = None
    for sg, t in _terminos(f):
        tiene = any(isinstance(x, expresiones_ast.Call) and x.name in ("log", "log10") for x in _nodos(t))
        nuevo = quita(t) if tiene else expresiones_ast.Mul(t, lnb)
        nuevo = nuevo if sg > 0 else expresiones_ast.Neg(nuevo)
        out = nuevo if out is None else expresiones_ast.Add(out, nuevo)
    return out


def _nodos(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent", "radicand"):
        c = getattr(e, h, None)
        if isinstance(c, expresiones_ast.Expr):
            yield from _nodos(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, expresiones_ast.Expr):
            yield from _nodos(a)


def _a_ln(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    if isinstance(e, expresiones_ast.Call):
        args = tuple(_a_ln(a) for a in e.args)
        if e.name == "log" and len(args) == 2:
            return expresiones_ast.Div(expresiones_ast.Call("ln", (args[1],)), expresiones_ast.Call("ln", (args[0],)))
        if e.name == "log10":
            return expresiones_ast.Div(expresiones_ast.Call("ln", args), expresiones_ast.Call("ln", (expresiones_ast.Num(Fraction(10)),)))
        return expresiones_ast.Call(e.name, args)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_a_ln(e.left), _a_ln(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_a_ln(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_a_ln(e.base), _a_ln(e.exponent))
    return e


# ---------------------------------------------------------------------------
# radicales: s² = g y eliminación (completo)
# ---------------------------------------------------------------------------


def _por_radicales(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ
    from academic_core.domain.circuits.mathlab import sistemas as S

    raices_ = {}

    def rec(n):
        if isinstance(n, expresiones_ast.Root) and var in mvexpr_walk.variables(n.radicand):
            t = mvexpr_presentacion.text(n)
            if t not in raices_:
                raices_[t] = (f"s{len(raices_)}__", n.degree, rec(n.radicand))
            return expresiones_ast.Sym(raices_[t][0])
        if isinstance(n, expresiones_ast.Pow) and var in mvexpr_walk.variables(n.base):
            k = mvexpr_valor_exacto.exact_value(n.exponent)
            if k is not None and Fraction(k).denominator in (2, 3) and not mvexpr_walk.variables(n.exponent):
                k = Fraction(k)
                r = expresiones_ast.Root(k.denominator, n.base)
                return expresiones_ast.Pow(rec(r), expresiones_ast.Num(Fraction(k.numerator)))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(rec(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(rec(n.base), n.exponent)
        if isinstance(n, expresiones_ast.Call) and var in mvexpr_walk.variables(n):
            raise _no("función trascendente")
        return n
    try:
        g = rec(f)
    except UnsupportedError:
        return None
    if not raices_:
        return None
    nombres = [v[0] for v in raices_.values()]
    try:
        razon = P.as_ratio(g, var)
        base = P.to_expr(razon.numerator) if razon is not None else g
        polis = [S.a_polinomio(base, nombres + [var], Trace())]
        for nom, grado, rad in raices_.values():
            rr = P.as_ratio(rad, var)
            if rr is None:
                return None
            # s^grado·den − num = 0
            polis.append(P.add(P.mul({((nom, grado),): Fraction(1)}, rr.denominator),
                               rr.numerator, -1))
        orden = nombres + [var]
        G = S.grobner([S._a_exp(p, orden) for p in polis if p])
    except (UnsupportedError, ValidationError, ArithmeticError):
        return None
    solo = [q for q in G if all(e == 0 for e in S._lider(q)[:-1])]
    if not solo:
        return None
    uni = [Fraction(0)] * (S._lider(solo[0])[-1] + 1)
    for e, c in solo[0].items():
        uni[e[-1]] = c
    cand = RZ.raices_polinomio(uni).raices
    trace.regla("ecuacion.radicales", "se eliminan las raíces (s² = g, s ≥ 0): las soluciones "
                f"están entre las raíces de un polinomio de grado {len(uni) - 1}: " +
                ", ".join(r.texto() for r in cand),
                why="elevar al cuadrado no pierde soluciones; las que añade se descartan "
                    "sustituyendo en la ecuación original")
    sols = []
    for r in cand:
        if _dominio_ok(f, var, r.x):
            ex = _limpio(r.valor) if r.exacta else exactifica(f, var, r.x)
            sols.append(Solucion(ex, r.x))
        else:
            trace.regla("ecuacion.descarta", f"{var} = {r.texto()} no cumple la ecuación "
                        "original (solución añadida al elevar)")
    return Resultado(tuple(sols), True, "eliminación de radicales")


# ---------------------------------------------------------------------------
# Lambert: a·x·e^(bx) + c = 0 y x^x = c
# ---------------------------------------------------------------------------


def _por_lambert(f: expresiones_ast.Expr, var: str, trace: Trace) -> Resultado | None:
    from academic_core.domain.circuits.mathlab import numericos_lambert_lu
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    # x^x − c
    if isinstance(f, expresiones_ast.Sub) and isinstance(f.left, expresiones_ast.Pow) and f.left.base == expresiones_ast.Sym(var) \
            and f.left.exponent == expresiones_ast.Sym(var) and not mvexpr_walk.variables(f.right):
        c = float(mvexpr_evaluacion_especiales.valor_real(f.right, {}))
        if c <= 0:
            return Resultado((), True, "x^x > 0")
        lc = math.log(c)
        sols = []
        for rama in ([0, -1] if -1 / math.e <= lc < 0 else [0] if lc >= -1 / math.e else []):
            ex, w = numericos_lambert_lu.lambert_w(expresiones_ast.Call("ln", (f.right,)), rama, trace)
            x = lc / w if w != 0 else 1.0
            exacta = exactifica(f, var, x)
            if exacta is None and w != 0:
                lnc = expresiones_ast.Call("ln", (f.right,))
                exacta = expresiones_ast.Div(lnc, expresiones_ast.Call("W" if rama == 0 else "Wm1", (lnc,)))
            sols.append(Solucion(exacta, x))
        trace.regla("ecuacion.lambert", "x^x = c ⇔ ln x·e^(ln x) = ln c ⇔ x = e^(W(ln c))")
        return Resultado(tuple(sorted(sols, key=lambda s: s.valor)), True, "Lambert W")
    try:
        p = P.as_poly(_limpio(f))
    except Exception:  # noqa: BLE001
        return None
    atomos = {v for m in p for v, _ in m if P.is_atom(v)}
    if len(atomos) != 1:
        return None
    at = next(iter(atomos))
    texto = P.atom_text(at)
    nodo = mvexpr_parser.parse(texto)
    if isinstance(nodo, expresiones_ast.Call) and nodo.name == "exp":
        arg = nodo.args[0]
    elif isinstance(nodo, expresiones_ast.Pow) and nodo.base == expresiones_ast.Const("e"):
        arg = nodo.exponent
    else:
        return None
    pb = RZ._polinomio_de(arg, var)
    if pb is None or len(RZ._recorta(pb)) != 2 or RZ._recorta(pb)[0] != 0:
        return None
    b = RZ._recorta(pb)[1]
    a = c = Fraction(0)
    for m, k in p.items():
        d = dict(m)
        if d == {var: 1, at: 1}:
            a = k
        elif not d:
            c = k
        else:
            return None
    if a == 0:
        return None
    sols = numericos_lambert_lu.resolver_x_exp(RZ._num(a), RZ._num(b), RZ._num(-c), trace)
    out = [Solucion(xe if xe is not None else exactifica(f, var, x), x) for xe, x in sols]
    return Resultado(tuple(sorted(out, key=lambda s: s.valor)), True, "Lambert W")


# ---------------------------------------------------------------------------
# forma exacta de una raíz numérica
# ---------------------------------------------------------------------------


def exactifica(f: expresiones_ast.Expr, var: str, x: float) -> expresiones_ast.Expr | None:
    """Racional, cuadrática (a + b√r), q·π, ln(q) o e^q: se acepta la primera que
    anula f exactamente al sustituirla. Si no sale, se pule x con Newton sobre f′
    (un cero doble viene de una búsqueda de mínimo y queda a ~1e-8) y se reintenta."""
    e = _exactifica_en(f, var, x)
    if e is not None:
        return e
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    try:
        d1 = DM.differentiate(f, var)
        d2 = DM.differentiate(d1, var)
        y = x
        for _ in range(8):
            v1, v2 = mvexpr_evaluacion_especiales.valor_real(d1, {var: y}), mvexpr_evaluacion_especiales.valor_real(d2, {var: y})
            if v1 is None or not v2:
                return None
            paso = v1 / v2
            y -= paso
            if abs(paso) < 1e-15 * max(1.0, abs(y)):
                break
    except Exception:  # noqa: BLE001
        return None
    if y == x or not abs(y - x) <= 1e-6 * max(1.0, abs(x)):  # también si Newton se ha ido a infinito (NaN)
        return None
    return _exactifica_en(f, var, y)


def _exactifica_en(f: expresiones_ast.Expr, var: str, x: float) -> expresiones_ast.Expr | None:
    from academic_core.domain.circuits.mathlab import raices as RZ

    cands = []
    q = Fraction(x).limit_denominator(1000)
    if abs(float(q) - x) < 1e-10:
        cands.append(RZ._num(q))
    for den in range(1, 13):
        y = x * den
        for s in range(0, 13):
            a2 = y * y
            # x = (s ± √D)/den
            D = (y - s) ** 2
            Dq = Fraction(D).limit_denominator(1000)
            if Dq > 0 and abs(float(Dq) - D) < 1e-8:
                k, r = RZ._raiz_simplificada(Dq)
                if r != 1:
                    signo = 1 if y - s > 0 else -1
                    cands.append(RZ._mas_raiz(Fraction(s, den), signo * k / den, r))
            del a2
    qp = Fraction(x / math.pi).limit_denominator(48)
    if abs(float(qp) * math.pi - x) < 1e-10 and qp != 0:
        cands.append(_limpio(expresiones_ast.Mul(RZ._num(qp), expresiones_ast.Const("pi"))))
    if x != 0 and x < 20:                                    # más allá, eˣ no es un número de aquí; y a partir de 709 no cabe
        ql = Fraction(math.exp(x)).limit_denominator(1000)
        if ql > 0 and abs(math.log(float(ql)) - x) < 1e-10:
            cands.append(expresiones_ast.Call("ln", (RZ._num(ql),)))
    if x > 0:
        qe = Fraction(math.log(x)).limit_denominator(1000)
        if abs(math.exp(float(qe)) - x) < 1e-10 * max(1.0, x):
            cands.append(expresiones_ast.Call("exp", (RZ._num(qe),)))
    vistos = set()
    for c in cands:
        t = mvexpr_presentacion.text(c)
        if t in vistos:
            continue
        vistos.add(t)
        try:
            if abs(float(mvexpr_evaluacion_especiales.valor_real(c, {})) - x) > 1e-9 * max(1.0, abs(x)):
                continue
        except (TypeError, ValueError):
            continue
        if _es_cero_exacto(mvexpr_walk.substitute(f, var, c)):
            return c
    return None


# ---------------------------------------------------------------------------
# entrada
# ---------------------------------------------------------------------------


def resolver(f: expresiones_ast.Expr, var: str = "x", trace: Trace | None = None) -> Resultado:
    """Todas las soluciones reales de f(x) = 0."""
    from academic_core.domain.circuits.mathlab import ecuacion_coeficientes, ecuacion_lambert, ecuacion_radical, numericos_raices
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    otras = mvexpr_walk.variables(f) - {var}
    if otras:
        raise _no(f"más de una incógnita ({', '.join(sorted(otras))}); fija su valor")
    if var not in mvexpr_walk.variables(f):
        if _es_cero_exacto(f):
            raise _no(f"los dos lados son iguales: se cumple siempre que tenga sentido, valga lo que valga {var}")
        trace.regla("ecuacion.constante", "la incógnita no aparece y no es 0 = 0")
        return Resultado((), True, "sin incógnita")
    for nombre, metodo in (("coeficientes", ecuacion_coeficientes.resolver), ("radical", ecuacion_radical.resolver), ("binomio", _por_binomio), ("cardano", _por_cardano),
                           ("bases_distintas", _por_bases_distintas),
                           ("exponencial", _por_exponencial), ("logaritmo", _por_logaritmo),
                           ("radicales", _por_radicales), ("lambert", _por_lambert), ("lambertw", ecuacion_lambert.resolver)):
        try:
            r = metodo(f, var, trace)
        except (UnsupportedError, ValidationError, ArithmeticError, ValueError, TypeError):
            r = None
        if r is not None:
            return _comprueba(f, var, r, trace)
    try:
        c = RZ.ceros(f, var, (-VENTANA, VENTANA))
        sols, trasladadas = _exactas_por_periodo(f, var, c.raices)
        r = Resultado(sols, c.completo, "búsqueda de raíces reales")
        izquierda = f.left if isinstance(f, expresiones_ast.Sub) and mvexpr_presentacion.text(f.right) == "0" else f
        trace.regla("ecuacion.ceros", f"{mvexpr_presentacion.text(izquierda)} = 0: {c.texto()}",
                    why="raíces reales por casos exactos (polinomios, racionales, valor "
                        "absoluto, radicales) y, si no, por aislamiento numérico")
        _explica_raices_reales(c.raices, trace)
        return _comprueba(f, var, r, trace, trasladadas)
    except (UnsupportedError, ValidationError):
        pass
    rr = numericos_raices.todas_las_raices(f, var, -VENTANA, VENTANA, trace)
    sols = tuple(Solucion(ex if ex is not None else exactifica(f, var, v), v)
                 for ex, v, _ in rr.raices)
    return _comprueba(f, var, Resultado(sols, False, rr.metodo), trace)


def _explica_raices_reales(raices, trace: Trace) -> None:
    """Para cada polinomio de grado ≥ 5 detrás de un raízₖ(P): qué significa y si
    hay o no fórmula por radicales (certificado de Galois)."""
    from academic_core.domain.circuits.mathlab import galois as GA

    vistos: set[str] = set()
    for z in raices:
        if not isinstance(z.valor, expresiones_ast.RealRoot) or mvexpr_presentacion.text(z.valor.poli) in vistos:
            continue
        P = z.valor.poli
        vistos.add(mvexpr_presentacion.text(P))
        coefs = mvexpr_valor_exacto._coeficientes(P, z.valor.var)
        cert = GA.certifica(coefs) if coefs else None
        trace.regla("ecuacion.raiz_real",
                    f"raízₖ({mvexpr_presentacion.pretty(P)}) es la k-ésima raíz real de {mvexpr_presentacion.pretty(P)}, de "
                    f"menor a mayor: un número exacto, como √2 lo es de x² − 2",
                    why="factor irreducible sobre ℚ de grado ≥ 5; Sturm cuenta y aísla sus "
                        "raíces reales con aritmética racional, así que el índice es exacto")
        if cert is not None:
            trace.regla("ecuacion.galois", cert.texto,
                        why="Abel–Ruffini dice que no hay fórmula general, no que ningún "
                            "quíntico la tenga: lo decide su grupo de Galois")
        if cert is not None and cert.resoluble is None and coefs and len(coefs) == 6:
            from academic_core.domain.circuits.mathlab import quintica as QU

            try:
                q = QU.resolver(coefs, z.valor.var)
            except (UnsupportedError, ValidationError):
                q = None
            if q is not None and q.resoluble:
                trace.regla("ecuacion.quintica", q.texto(),
                            why="resolvente séxtica con raíz entera ⇒ Gal ⊆ F₂₀: fórmula "
                                "por radicales con resolventes de Lagrange, comprobada "
                                "sustituyéndola en el polinomio")
            elif q is not None and q.resoluble is False:
                trace.regla("ecuacion.quintica", q.texto(),
                            why="la resolvente séxtica decide lo que Dedekind no ha visto")


def _exactas_por_periodo(f, var, raices):
    """Exactifica cada cero; si f tiene periodo exacto T (análisis estructural, no
    numérico), solo uno por clase módulo T: los demás son x₀ + k·T, exactos y
    ciertos por periodicidad. Devuelve las soluciones y los índices trasladados."""
    from academic_core.domain.circuits.mathlab import dominio as DOM

    per = None
    try:
        per = DOM.periodo(f, var)
    except Exception:  # noqa: BLE001
        per = None
    T = float(per) * math.pi if per else None
    Texpr = expresiones_ast.Mul(expresiones_ast.Num(Fraction(per)), expresiones_ast.Const("pi")) if per else None
    base: dict[float, tuple[float, expresiones_ast.Expr | None]] = {}
    sols, trasladadas = [], set()
    for i, z in enumerate(raices):
        if z.exacta:
            sols.append(Solucion(z.valor, z.x))
            continue
        if T is None:
            sols.append(Solucion(exactifica(f, var, z.x), z.x))
            continue
        clave = round(z.x % T, 7) % round(T, 7)
        if clave not in base:
            base[clave] = (z.x, exactifica(f, var, z.x))
            sols.append(Solucion(base[clave][1], z.x))
            continue
        x0, ex0 = base[clave]
        k = round((z.x - x0) / T)
        if ex0 is None:
            sols.append(Solucion(None, z.x))     # el representante no tiene forma cerrada
            continue
        if abs(x0 + k * T - z.x) > 1e-7 * max(1.0, abs(z.x)):
            sols.append(Solucion(exactifica(f, var, z.x), z.x))
            continue
        sols.append(Solucion(_limpio(expresiones_ast.Add(ex0, expresiones_ast.Mul(expresiones_ast.Num(Fraction(k)), Texpr))), z.x))
        trasladadas.add(i)
    return tuple(sols), trasladadas


def _no_existe(f, var, s: Solucion) -> bool:
    try:
        e = mvexpr_walk.substitute(f, var, s.exacta) if s.exacta is not None else f
        return mvexpr_evaluacion_especiales.valor_real(e, {var: s.valor}) is None and \
            mvexpr_evaluacion_especiales.evaluate(f, {var: s.valor}) is None
    except ZeroDivisionError:
        return True
    except Exception:  # noqa: BLE001 - lo decide la comprobación
        return False


def _comprueba(f, var, r: Resultado, trace: Trace, trasladadas=frozenset()) -> Resultado:
    from academic_core.domain.circuits.mathlab import graficas_ceros

    limpias = []
    trigonometrica = any(f"{n}(" in mvexpr_presentacion.text(f) for n in ("tan", "cot", "sec", "csc", "sin", "cos"))
    fuera = [i for i, s in enumerate(r.soluciones) if _no_existe(f, var, s)
             or trigonometrica and graficas_ceros.en_un_agujero(f, var, s.valor)]     # sin(x)/tan(x) = 1 daba x ≈ −1,7·10⁻⁸
    if fuera:                                                # x⁻² − x − x⁻² = x: al simplificar entra x = 0, donde no hay ecuación
        trace.aviso("ecuacion.dominio", "se quitan las que no están en el dominio de la ecuación: "
                    + ", ".join(f"{var} = {r.soluciones[i].texto()}".replace("= ≈", "≈") for i in fuera[:12]))
        nuevos = [i for i in range(len(r.soluciones)) if i not in fuera]
        trasladadas = frozenset(k for k, i in enumerate(nuevos) if i in trasladadas)
        r = Resultado(tuple(r.soluciones[i] for i in nuevos), r.completo, r.metodo)
    for s in r.soluciones:
        ex = s.exacta
        if ex is not None:
            ex = _limpio(ex)
            # buscar una forma más corta solo si la que hay es larga: con formas como
            # k·π, ya mínimas, esto eran cientos de comprobaciones exactas por estudio
            if len(mvexpr_presentacion.text(ex)) > 24:
                corta = exactifica(f, var, s.valor)
                if corta is not None and len(mvexpr_presentacion.text(corta)) < len(mvexpr_presentacion.text(ex)):
                    ex = corta
        limpias.append(Solucion(ex, s.valor))
    r = Resultado(tuple(limpias), r.completo, r.metodo)
    dudosas: list[int] = []                                  # numéricas que los decimales no dejan comprobar
    for i, s in enumerate(r.soluciones):
        if i in trasladadas:
            # x₀ + k·T con x₀ ya comprobado y T periodo exacto: basta el valor numérico
            v = mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(f, var, s.exacta), {})
            if v is None or abs(v) > 1e-9:
                raise _error("INTERNAL", f"{mvexpr_presentacion.text(s.exacta)} no cumple la ecuación")
            continue
        if s.exacta is not None and not _es_cero_exacto(mvexpr_walk.substitute(f, var, s.exacta)):
            v = mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(f, var, s.exacta), {})
            if v is None or abs(v) > max(1e-9, 1e-12 * _escala(f, var, s.valor)):     # con números de 10¹⁸, 10⁻⁹ no cabe en un decimal
                raise _error("INTERNAL", f"{mvexpr_presentacion.text(s.exacta)} no cumple la ecuación")
        if not _dominio_ok(f, var, s.valor):
            if s.exacta is None and not r.completo:
                dudosas.append(i)
                continue
            raise _error("INTERNAL", f"x ≈ {s.valor:.10g} no anula la ecuación")
    if dudosas:
        trace.aviso("ecuacion.dudosas", "la función cambia ahí tan deprisa que con decimales no se puede comprobar, y no se dan por buenas: "
                    + ", ".join(f"{var} {r.soluciones[i].texto()}" for i in dudosas[:12]))
        r = Resultado(tuple(s for i, s in enumerate(r.soluciones) if i not in dudosas), r.completo, r.metodo)
    if r.soluciones:
        trace.verificacion("ecuacion.sustitucion", "cada solución sustituida en la ecuación "
                           "original (exacta si tiene forma cerrada)")
    return r
