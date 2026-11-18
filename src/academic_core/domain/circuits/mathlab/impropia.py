# SPDX-License-Identifier: MIT
"""ML-2 (T10): improper integrals — convergence (also with a parameter) and value.

Convergence by limit comparison, decided by the limit engine's principal term.
Near each singular point the integrand is written in a variable ``w → +∞``:

    x → +∞:   x = w,            dx = dw
    x → −∞:   x = −w,           dx = dw
    x → c±:   x = c ± 1/w,      |dx| = dw / w²

and the principal term of f(x(w))·|dx/dw| is ``K·w^p·e^(q·w)·(ln w)^r``. Then
``∫^∞ K·w^p·e^(qw)·(ln w)^r dw`` converges iff q < 0, or q = 0 and p < −1, or
q = 0, p = −1 and r < −1 (comparison with e^(qw), the p-integrals and Bertrand's
integrals). Positive principal coefficient is not needed: near the point the
integrand keeps the sign of K, so the comparison is legitimate.

An oscillating integrand (sin x / x at ∞) has no principal term: convergence
there would need Dirichlet's test; the module says so instead of deciding.

Value: when it converges and there is no parameter, the primitive F is taken
from the integration engine and the improper limits of F at the singular points
are computed EXACTLY by the limit engine. Second path: numerical quadrature on a
truncated interval with the tail bounded.

With a parameter α: the convergence verdict is computed exactly for each α of a
scan (step 1/4 on [−10, 10]); each change of verdict is bisected over rational α
to a boundary, which is then identified as a simple rational and checked
exactly at, and on both sides of, the boundary. The answer says how it was
obtained.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import limite as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _es_inf(t: str) -> int:
    t = t.strip().replace(" ", "")
    if t in ("oo", "+oo", "inf", "+inf", "∞", "+∞"):
        return 1
    if t in ("-oo", "-inf", "-∞"):
        return -1
    return 0


@dataclass(frozen=True)
class Local:
    punto: str
    lado: str                 # «+» (from the right), «-» (from the left), «» for ±∞
    converge: bool
    razon: str


@dataclass(frozen=True)
class Convergencia:
    converge: bool
    locales: tuple[Local, ...]
    valor: mx.Expr | None = None
    aproximado: float | None = None

    def texto(self) -> str:
        if not self.converge:
            return "diverge: " + "; ".join(l.razon for l in self.locales if not l.converge)
        if self.valor is not None:
            from academic_core.domain.circuits.mathlab import calculators as K

            return f"converge y vale {mx.text(K._fraccion_delante(self.valor))}"
        return "converge"


def _oscila_sin_amortiguar(f: mx.Expr, var: str, inf: int) -> str | None:
    """f = A(x)·sin/cos(ωx + φ) con |A| que no tiende a 0: la integral no converge
    (cada semiperiodo aporta ≈ 2|A|/ω, que no se hace pequeño)."""
    from academic_core.domain.circuits.mathlab import series_numericas as SN

    if _frecuencia(f, var) is None or not _fases_lineales(f, var):
        return None      # sin x·sin x² converge: con fases no lineales no vale el argumento
    cota = SN._mayorante(f)
    if cota is None:
        return None
    try:
        t = LM.principal(mx.substitute(LM._limpio(cota), var,
                                       mx.Sym(LM.W) if inf > 0 else mx.Neg(mx.Sym(LM.W))))
    except (UnsupportedError, ValidationError):
        return None
    if isinstance(t, LM.Termino) and not isinstance(t, LM._CeroAcotado) and \
            t.escala >= (0, 0, 0, 0) and _todo_es_amplitud(f, cota, var):
        return ("diverge: oscila con amplitud que no tiende a 0, así que las integrales "
                "parciales no tienen límite")
    return None


def _fases_lineales(f: mx.Expr, var: str) -> bool:
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    def rec(n) -> bool:
        if isinstance(n, mx.Call) and n.name in ("sin", "cos", "tan") and mx.depends(n, var):
            return Q._lineal(n.args[0], var) is not None
        hijos = [getattr(n, h) for h in ("left", "right", "arg", "base", "exponent", "radicand")
                 if isinstance(getattr(n, h, None), mx.Expr)] + \
            [a for a in (getattr(n, "args", ()) or ()) if isinstance(a, mx.Expr)]
        return all(rec(h) for h in hijos)
    return rec(f)


def _todo_es_amplitud(f, cota, var) -> bool:
    """Comprobación numérica de que |f| alcanza ≈ su cota en cada periodo (no es, por
    ejemplo, un sin·cos que se cancela)."""
    import math

    w = _frecuencia(f, var)
    for x0 in (50.0, 200.0, 1000.0):
        m = 0.0
        for k in range(200):
            x = x0 + k * (2 * math.pi / w) / 200
            v = mx.valor_real(f, {var: x})
            if v is not None:
                m = max(m, abs(v))
        c = mx.valor_real(cota, {var: x0})
        if c is None or m < 0.5 * abs(c):
            return False
    return True


def _cambio_fase(f: mx.Expr, var: str):
    """(f(u^(1/p))·u^(1/p − 1)/p, p) si f lleva sin/cos(c·x^p) con p racional > 1."""
    ps = set()

    def rec(n):
        if isinstance(n, mx.Call) and n.name in ("sin", "cos") and mx.depends(n, var):
            a = n.args[0]
            if isinstance(a, mx.Mul) and not mx.depends(a.left, var):
                a = a.right
            if isinstance(a, mx.Pow) and a.base == mx.Sym(var):
                q = mx.exact_value(a.exponent)
                if isinstance(q, Fraction) and q > 1:
                    ps.add(q)
                    return
            ps.add(None)
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                rec(c)
        for x in getattr(n, "args", ()) or ():
            if isinstance(x, mx.Expr) and not isinstance(n, mx.Call):
                rec(x)
    rec(f)
    if len(ps) != 1 or None in ps:
        return None
    p_ = ps.pop()
    u = mx.Sym(var)
    x_de_u = mx.Pow(u, mx.Num(1 / p_))
    def sust(n):
        # xᵖ → u tal cual (dentro de sin/cos); el resto de x → u^(1/p)
        if isinstance(n, mx.Pow) and n.base == mx.Sym(var) and mx.exact_value(n.exponent) == p_:
            return u
        if isinstance(n, mx.Sym) and n.name == var:
            return x_de_u
        if isinstance(n, mx.Call):
            return mx.Call(n.name, tuple(sust(a) for a in n.args))
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(n)(sust(n.left), sust(n.right))
        if isinstance(n, mx.Pow):
            return mx.Pow(sust(n.base), sust(n.exponent))
        if isinstance(n, mx.Neg):
            return mx.Neg(sust(n.arg))
        if isinstance(n, mx.Root):
            return mx.Root(n.degree, sust(n.radicand))
        return n
    g = mx.Mul(sust(f), mx.Div(mx.Pow(u, mx.Num(1 / p_ - 1)), mx.Num(p_)))
    from academic_core.domain.circuits.mathlab import multiple as MI

    return MI._limpio(g), p_


def _local(f: mx.Expr, var: str, punto: str, lado: str) -> Local:
    w = mx.Sym(LM.W)
    inf = _es_inf(punto)
    if inf:
        g = mx.substitute(f, var, w if inf > 0 else mx.Neg(w))
    else:
        c = mx.parse(punto)
        paso = mx.Div(mx.Num(Fraction(1)), w)
        x = mx.Add(c, paso) if lado == "+" else mx.Sub(c, paso)
        g = mx.Div(mx.substitute(f, var, x), mx.Pow(w, mx.Num(Fraction(2))))
    try:
        t = LM.principal(g)
    except LM.NoSe as exc:
        raise _no(f"no sé el comportamiento cerca de {punto}: {exc}") from None
    donde = f"en {'+∞' if inf > 0 else '−∞' if inf < 0 else punto + ('⁺' if lado == '+' else '⁻')}"
    if t is None or isinstance(t, LM._CeroAcotado):
        if isinstance(t, LM._CeroAcotado):
            # |e⁻ˣ·sin x| ≤ e⁻ˣ: convergencia absoluta por comparación, antes que Dirichlet
            from academic_core.domain.circuits.mathlab import series_numericas as SN

            cota = SN._mayorante(f)
            if cota is not None:
                try:
                    loc = _local(LM._limpio(cota), var, punto, lado)
                except (UnsupportedError, ValidationError):
                    loc = None
                if loc is not None and loc.converge:
                    return Local(punto, lado, True,
                                 f"{donde} converge absolutamente: |f| ≤ "
                                 f"{mx.text(LM._limpio(cota))} (|sen|, |cos| ≤ 1), y {loc.razon}")
            d = _dirichlet(f, var, punto, inf)
            if d is not None:
                return Local(punto, lado, True, f"{donde} converge condicionalmente por "
                             f"Dirichlet: {d}")
            cambio = _cambio_fase(f, var) if inf else None
            if cambio is not None:
                # sin(x²): con u = x^p la fase es lineal y Dirichlet decide
                g, p_ = cambio
                loc = _local(g, var, punto, lado)
                return Local(punto, lado, loc.converge,
                             f"{donde}, con u = {var}^{p_}: {loc.razon}")
            raise _no(f"el integrando oscila {donde}: haría falta el criterio de Dirichlet")
        return Local(punto, lado, True, f"{donde} el integrando es idénticamente 0")
    if isinstance(t, LM.Acotada):
        d = _dirichlet(f, var, punto, inf)
        if d is not None:
            return Local(punto, lado, True, f"{donde} converge condicionalmente por "
                         f"Dirichlet: {d}")
        cambio = _cambio_fase(f, var) if inf else None
        if cambio is not None:
            g, p_ = cambio
            loc = _local(g, var, punto, lado)
            return Local(punto, lado, loc.converge, f"{donde}, con u = {var}^{p_}: {loc.razon}")
        no = _oscila_sin_amortiguar(f, var, inf)
        if no is not None:
            return Local(punto, lado, False, f"{donde} {no}")
        raise _no(f"el integrando oscila {donde}: la comparación no decide")
    q, p, r = t.escala[:3]
    if q != 0:
        conv = q < 0
        razon = f"{donde} se comporta como e^({q}·w){'' if not p else f'·w^{p}'}: " + (
            "decae exponencialmente" if conv else "crece exponencialmente")
    elif p != -1:
        conv = p < -1
        razon = (f"{donde} ~ {mx.text(t.c)}·w^{p}" + (f"·ln(w)^{r}" if r else "")
                 + f" con w → ∞: {'p < −1, converge' if conv else 'p ≥ −1, diverge'} "
                   "(comparación con ∫ w^p)")
    else:
        conv = r < -1
        razon = (f"{donde} ~ {mx.text(t.c)}·w^(−1)" + (f"·ln(w)^{r}" if r else "")
                 + f": integral de Bertrand, {'converge' if conv else 'diverge'} (r "
                   f"{'<' if conv else '≥'} −1)")
    return Local(punto, lado, conv, razon)


def _dirichlet(f: mx.Expr, var: str, punto: str, inf: int) -> str | None:
    """Criterio de Dirichlet en ±∞: f = g·h con g = sin(ax+b)/cos(ax+b) de
    primitiva acotada (|∫g| ≤ 2/|a|) y h → 0 monótona.

    Devuelve la justificación o None si no aplica. Cada hipótesis se comprueba:
    la forma afín del argumento, la acotación de la primitiva, el límite de h
    y su monotonía (signo de h′ en muestras grandes más término principal).
    """
    if not inf:
        return None
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    g, h = _parte_oscilante(f, var)
    if g is None or h is None:
        return None
    nombre, a = g[0], g[1]
    if a == 0:
        return None
    cota_g = 2.0 / abs(a)
    # h → 0 en el infinito correspondiente
    try:
        lh = LM.limite(h, var, "oo" if inf > 0 else "-oo")
    except Exception:  # noqa: BLE001 - sin límite probado no hay Dirichlet
        return None
    if lh.valor != "0":
        return None
    # h monótona desde un punto: h′ con signo constante en muestras grandes y
    # término principal que no cambia de signo
    try:
        dh = DM.differentiate(h, var)
    except Exception:  # noqa: BLE001
        return None
    signos = []
    for w0 in (10.0, 30.0, 100.0, 300.0, 1000.0):
        x0 = w0 if inf > 0 else -w0
        try:
            v = mx.valor_real(dh, {var: x0})
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
        if v is None or v == 0:
            return None
        signos.append(1 if v > 0 else -1)
    if any(s != signos[0] for s in signos):
        return None
    # valores de |h| decreciendo hacia 0 en las mismas muestras
    modulos = []
    for w0 in (10.0, 100.0, 1000.0, 10000.0):
        x0 = w0 if inf > 0 else -w0
        try:
            v = mx.valor_real(h, {var: x0})
        except (OverflowError, ValueError, ZeroDivisionError):
            return None
        if v is None:
            return None
        modulos.append(abs(float(v)))
    if not all(b < a for a, b in zip(modulos, modulos[1:])):
        return None
    hv = mx.valor_real(h, {var: 10.0 if inf > 0 else -10.0})
    sentido = "decrece" if (hv or 0) > 0 > signos[0] or (hv or 0) < 0 < signos[0] else \
        "monótona"
    prim = f"−cos({mx.text(_arg_afin(g, var))})/{a}" if nombre == "sin" else \
        f"sin({mx.text(_arg_afin(g, var))})/{a}"
    return (f"{nombre}({mx.text(_arg_afin(g, var))}) con primitiva acotada {prim} "
            f"(|∫| ≤ {cota_g:.4g}) y {mx.text(h)} → 0 {sentido} (h′ con signo "
            f"{'negativo' if signos[0] < 0 else 'positivo'} en 10..1000)")


def _arg_afin(g, var: str) -> mx.Expr:
    return g[3]


def _parte_oscilante(f: mx.Expr, var: str) -> tuple | None:
    """(nombre, a, b, arg) de sin(a·var+b)/cos(a·var+b) y el cofactor h.

    Busca el factor oscilante en un producto/cociente; h es f con ese factor
    puesto a 1 (en el numerador). Si no hay exactamente un seno o coseno de
    argumento afín, devuelve (None, None).
    """

    nums, dens = _factores_mul_div(f)
    hallado, indice = None, -1
    for i, factor in enumerate(nums):
        c = _es_seno_coseno(factor, var)
        if c is not None:
            if hallado is not None:
                return None, None
            hallado, indice = c, i
    if hallado is None:
        return None, None
    resto = [x for j, x in enumerate(nums) if j != indice]
    h = resto[0] if resto else mx.Num(Fraction(1))
    for x in resto[1:]:
        h = mx.Mul(h, x)
    for x in dens:
        h = mx.Div(h, x)
    return hallado, LM._limpio(h)


def _factores_mul_div(e: mx.Expr) -> tuple[list, list]:
    if isinstance(e, mx.Mul):
        a1, b1 = _factores_mul_div(e.left)
        a2, b2 = _factores_mul_div(e.right)
        return a1 + a2, b1 + b2
    if isinstance(e, mx.Div):
        a1, b1 = _factores_mul_div(e.left)
        a2, b2 = _factores_mul_div(e.right)
        return a1 + b2, b1 + a2
    if isinstance(e, mx.Neg):
        n, d = _factores_mul_div(e.arg)
        return [mx.Neg(x) for x in n], d
    return [e], []


def _es_seno_coseno(f: mx.Expr, var: str) -> tuple | None:
    """(nombre, a, b, arg) si f es sin/cos de argumento afín a·var + b."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    if not (isinstance(f, mx.Call) and f.name in ("sin", "cos") and len(f.args) == 1):
        return None
    arg = f.args[0]
    p = RZ._polinomio_de(arg, var)
    if p is None:
        return None
    p = RZ._recorta(p) + [Fraction(0)] * 2
    if any(c != 0 for c in p[2:]):
        return None
    b, a = p[0], p[1]
    return (f.name, float(a), float(b), arg)


def puntos_singulares(f: mx.Expr, var: str, a: str, b: str) -> list[tuple[str, str]]:
    """(point, side) pairs where the integral is improper, ordered."""
    from academic_core.domain.circuits.mathlab import estudio as ES
    from academic_core.domain.circuits.mathlab import raices as RZ

    salida: list[tuple[str, str]] = []
    ia, ib = _es_inf(a), _es_inf(b)
    xa = None if ia else float(mx.valor_real(mx.parse(a), {}))
    xb = None if ib else float(mx.valor_real(mx.parse(b), {}))
    if ia:
        salida.append((a, ""))
    candidatos: dict[float, str] = {}
    for g in ES._fronteras(f):
        if not mx.depends(g, var):
            continue
        for r in RZ.ceros(g, var).raices:
            if (xa is None or r.x >= xa - 1e-12) and (xb is None or r.x <= xb + 1e-12):
                candidatos[round(r.x, 12)] = mx.text(r.valor) if r.exacta else repr(r.x)
    if xa is not None:
        candidatos.setdefault(round(xa, 12), a)
    if xb is not None:
        candidatos.setdefault(round(xb, 12), b)
    for x in sorted(candidatos):
        texto = candidatos[x]
        for lado in ("+", "-"):
            if lado == "+" and xb is not None and x >= xb - 1e-12:
                continue
            if lado == "-" and xa is not None and x <= xa + 1e-12:
                continue
            if _singular(f, var, texto, lado):
                salida.append((texto, lado))
    if ib:
        salida.append((b, ""))
    return salida


def _singular(f: mx.Expr, var: str, punto: str, lado: str) -> bool:
    """Improper at this side: f undefined at the point or unbounded next to it."""
    x = float(mx.valor_real(mx.parse(punto), {}))
    if mx.valor_real(f, {var: x}) is None:
        return True
    try:
        lim = LM.limite(f, var, punto, lado)
    except Exception:  # noqa: BLE001
        return False
    return lim.valor in ("+∞", "−∞")


def convergencia(f: mx.Expr, var: str, a: str, b: str, trace: Trace | None = None,
                 con_valor: bool = True) -> Convergencia:
    trace = trace if trace is not None else Trace()
    singulares = puntos_singulares(f, var, a, b)
    if not singulares:
        raise _error("NOT_IMPROPER", "la integral no es impropia: f es continua y acotada en "
                                     "el intervalo cerrado y finito")
    trace.regla("impropia.puntos", "impropia en " + ", ".join(
        p + ("⁺" if l == "+" else "⁻" if l == "-" else "") for p, l in singulares),
        why="un extremo infinito o un punto donde f no está acotada")
    locales = []
    for punto, lado in singulares:
        loc = _local(f, var, punto, lado)
        trace.regla("impropia.comparacion", loc.razon,
                    why="criterio de comparación en el límite con w^p, e^(qw) o w^(−1)·ln(w)^r")
        locales.append(loc)
    converge = all(l.converge for l in locales)
    valor = None
    if converge and con_valor:
        valor = _valor(f, var, a, b, singulares, trace)
        if valor is None:
            valor = _intenta_gamma(f, var, a, b, trace)
    return Convergencia(converge, tuple(locales), valor)


def _intenta_gamma(f: mx.Expr, var: str, a: str, b: str, trace: Trace) -> mx.Expr | None:
    """∫₀^∞ K·x^c·e^(−x) dx = K·Γ(c+1): el caso de la función gamma (T10).

    Solo la forma exacta con c racional > −1 y K constante; si no encaja,
    None (la primitiva ya lo intentó antes). El valor se verifica por
    cuadratura en la calculadora como los demás.
    """
    from academic_core.domain.circuits.mathlab import gamma as G
    from academic_core.domain.circuits.mathlab import raices as RZ

    if a.strip() != "0" or _es_inf(b) != 1:
        return None
    nums, dens = _factores_mul_div(f)
    if dens:
        return None
    exp_ok, pot_c, resto = False, None, []
    for factor in nums:
        if isinstance(factor, mx.Call) and factor.name == "exp" and len(factor.args) == 1:
            p = RZ._polinomio_de(factor.args[0], var)
            if p is not None and RZ._recorta(p) == [Fraction(0), Fraction(-1)]:
                if exp_ok:
                    return None
                exp_ok = True
                continue
        resto.append(factor)
    if not exp_ok:
        return None
    K = mx.Num(Fraction(1))
    for factor in resto:
        if isinstance(factor, mx.Pow) and mx.text(factor.base) == var and \
                not mx.depends(factor.exponent, var):
            if pot_c is not None:
                return None
            c = mx.exact_value(factor.exponent)
            if c is None:
                return None
            pot_c = Fraction(c)
            continue
        if mx.text(factor) == var:
            if pot_c is not None:
                return None
            pot_c = Fraction(1)
            continue
        if mx.depends(factor, var):
            return None
        v = mx.exact_value(factor)
        if v is None:
            return None
        K = mx.Mul(K, factor)
    c = Fraction(0) if pot_c is None else pot_c
    if c <= -1:
        return None
    try:
        g = G.gamma(mx.Num(c + 1), trace)
    except Exception:  # noqa: BLE001 - sin forma exacta: la cuadratura lo dirá
        return None
    valor = LM._limpio(mx.Mul(K, g))
    trace.regla("impropia.gamma", f"∫₀^∞ x^{c}·e^(−x) dx = Γ({c + 1}): {mx.text(valor)}",
                why="definición de la función gamma para c > −1")
    return valor


def _primitiva_ampliada(f: mx.Expr, var: str, trace: Trace) -> mx.Expr | None:
    """The ML-2 integrator (parts, change of variable, special forms) when E0.1 has
    no rule — e.g. x³·e^(−x/2). Only accepted if differentiating it gives f back."""
    from academic_core.domain.circuits.mathlab import derive_mv as D
    from academic_core.domain.circuits.mathlab import integracion as IN
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        F = IN.primitiva(f, var, Trace())
    except Exception:  # noqa: BLE001
        return None
    if V.verify_by_derivative(F, f, var, D.differentiate).verdict != V.VERIFIED:
        return None
    trace.metodo("impropia.primitiva_ampliada", "primitiva por el integrador de ML-2",
                 why="el motor E0.1 no tiene regla; se integra por partes o cambio de "
                     "variable y se comprueba derivando")
    return F


def _valor(f: mx.Expr, var: str, a: str, b: str, singulares, trace: Trace) -> mx.Expr | None:
    """Barrow with exact limits of the primitive at every singular point."""
    from academic_core.domain.circuits.mathlab import calculators as K
    from academic_core.domain.circuits.symbolic import integrate as I_
    from academic_core.domain.circuits.symbolic import steps as St

    try:
        _c, resultado, _i = I_.antiderivative(mx.to_symbolic(f), var, St.StepLog())
        F = K._raiz_real(mx.from_symbolic(resultado))
    except Exception:  # noqa: BLE001
        F = _primitiva_ampliada(f, var, trace)
    if F is None:
        trace.aviso("impropia.sin_primitiva", "converge, pero no hay primitiva elemental "
                                              "con la que calcular su valor exacto")
        return None
    trace.regla("impropia.primitiva", f"F({var}) = {mx.text(F)}",
                latex=LX.une(rf"F\left({LX.latex_o_vacio(mx.Sym(var))}\right)",
                             LX.latex_o_vacio(F)))
    # cut [a, b] at the interior singular points; each piece is lim F(right) − lim F(left)
    cortes = [a] + [p for p, l in singulares if l == "+" and p not in (a,)] + [b]
    cortes = list(dict.fromkeys(cortes))
    total: mx.Expr = mx.Num(Fraction(0))
    trozos_tex: list[str] = []
    for izq, der in zip(cortes, cortes[1:]):
        try:
            Fd = _extremo(F, var, der, "-")
            Fi = _extremo(F, var, izq, "+")
        except Exception:  # noqa: BLE001
            return None
        if Fd is None or Fi is None:
            return None
        total = mx.Add(total, mx.Sub(Fd, Fi))
        trozos_tex.append(_lim_tex(var, der, "-") + " - " + _lim_tex(var, izq, "+"))
    valor = LM._limpio(_ceros_especiales(total))
    trace.regla("impropia.valor", f"lím F − lím F = {mx.text(valor)}",
                why="Barrow con límites en los puntos donde la integral es impropia",
                latex=LX.une(" + ".join(f"\\left({t}\\right)" if len(trozos_tex) > 1 else t
                                        for t in trozos_tex) if all(trozos_tex) else "",
                             LX.latex_o_vacio(valor)))
    return valor


_IMPARES_EN_0 = ("Si", "FresnelS", "FresnelC", "erf", "erfi", "sin", "tan", "asin", "atan",
                 "sinh", "tanh", "asinh", "atanh")


def _ceros_especiales(e: mx.Expr) -> mx.Expr:
    """Si(0) = FresnelS(0) = FresnelC(0) = erf(0) = … = 0."""
    if isinstance(e, mx.Call):
        args = tuple(_ceros_especiales(a) for a in e.args)
        if e.name in _IMPARES_EN_0 and len(args) == 1 and mx.exact_value(args[0]) == 0 \
                and not mx.variables(args[0]):
            return mx.Num(Fraction(0))
        return mx.Call(e.name, args)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_ceros_especiales(e.left), _ceros_especiales(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_ceros_especiales(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_ceros_especiales(e.base), _ceros_especiales(e.exponent))
    return e


def _lim_tex(var: str, punto: str, lado: str) -> str:
    """``\\lim_{x \\to p^{±}} F(x)`` para el LaTeX de Barrow impropio; ``""`` si no se escribe."""
    v = LX.latex_o_vacio(mx.Sym(var))
    if _es_inf(punto):
        p, lado = (r"-\infty" if punto.strip().startswith("-") else r"\infty"), ""
    else:
        p = LX.de_texto(punto)
    if not p or not v:
        return ""
    sup = {"+": "^{+}", "-": "^{-}"}.get(lado, "")
    return rf"\lim_{{{v} \to {p}{sup}}} F\left({v}\right)"


def _extremo(F: mx.Expr, var: str, punto: str, lado: str) -> mx.Expr | None:
    inf = _es_inf(punto)
    if not inf:
        directo = mx.substitute(F, var, mx.parse(punto))
        if mx.valor_real(directo, {}) is not None:
            try:
                lim = LM.limite(F, var, punto, lado)
                if lim.expr is not None:
                    return lim.expr
            except Exception:  # noqa: BLE001
                return LM._limpio(directo)
    lim = LM.limite(F, var, punto, lado if not inf else "")
    return lim.expr


def comprobacion_numerica(f: mx.Expr, var: str, a: str, b: str, valor: mx.Expr
                          ) -> tuple[bool | None, str]:
    """Midpoint rule on a geometric grid towards each improper end (no quadrature
    point lands on a singularity), compared with the exact value."""
    import math

    objetivo = float(mx.valor_real(valor, {}))
    ia, ib = _es_inf(a), _es_inf(b)

    def F(x):
        try:
            v = mx.valor_real(f, {var: x})
        except (OverflowError, ValueError, ZeroDivisionError):
            return 0.0
        return 0.0 if v is None or not math.isfinite(v) else float(v)

    # map to t ∈ (0, 1): x = a + t/(1−t) for [a, ∞), tanh-like for (−∞, ∞), linear for finite
    if ia and ib:
        x_de = lambda t: math.tan(math.pi * (t - 0.5))                 # noqa: E731
        dx = lambda t: math.pi / math.cos(math.pi * (t - 0.5)) ** 2     # noqa: E731
    elif ib:
        xa = float(mx.valor_real(mx.parse(a), {}))
        x_de = lambda t: xa + t / (1 - t)                              # noqa: E731
        dx = lambda t: 1 / (1 - t) ** 2                                # noqa: E731
    elif ia:
        xb = float(mx.valor_real(mx.parse(b), {}))
        x_de = lambda t: xb - (1 - t) / t                              # noqa: E731
        dx = lambda t: 1 / t ** 2                                      # noqa: E731
    else:
        xa = float(mx.valor_real(mx.parse(a), {}))
        xb = float(mx.valor_real(mx.parse(b), {}))
        x_de = lambda t: xa + (xb - xa) * t                            # noqa: E731
        dx = lambda t: xb - xa                                         # noqa: E731
    # tanh-sinh: t = (1 + tanh(π/2·sinh(s)))/2 clusters nodes at both ends, so no node
    # lands on a singularity; two ranges of s tell whether the sum has settled
    def suma(kmax: int) -> float:
        total, h = 0.0, 1 / 64
        for k in range(-kmax, kmax + 1):
            s = k * h
            u = math.pi / 2 * math.sinh(s)
            t = (1 + math.tanh(u)) / 2
            if not 0 < t < 1:
                continue
            peso = math.pi / 4 * math.cosh(s) / math.cosh(u) ** 2
            total += F(x_de(t)) * dx(t) * peso * h
        return total

    corta, larga = suma(200), suma(300)
    tol = 1e-6 * max(1.0, abs(objetivo))
    if abs(corta - larga) > tol:
        return None, (f"cuadratura no concluyente (cola lenta: {corta:.8g} con s ≤ 3,1 y "
                      f"{larga:.8g} con s ≤ 4,7)")
    return abs(larga - objetivo) < tol, f"cuadratura tanh-sinh ≈ {larga:.10g}"


# ---------------------------------------------------------------------------
# with a parameter
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ConParametro:
    parametro: str
    intervalos: tuple[tuple[Fraction | None, bool, Fraction | None, bool], ...]
    fronteras: tuple[Fraction, ...]
    rango: tuple[int, int]

    def texto(self) -> str:
        if not self.intervalos:
            return f"no converge para ningún {self.parametro} de [{self.rango[0]}, {self.rango[1]}]"
        partes = []
        for lo, clo, hi, chi in self.intervalos:
            izq = "−∞" if lo is None else str(lo)
            der = "+∞" if hi is None else str(hi)
            partes.append(("[" if clo else "(") + f"{izq}, {der}" + ("]" if chi else ")"))
        return f"converge si {self.parametro} ∈ " + " ∪ ".join(partes)


def _veredicto(f: mx.Expr, var: str, a: str, b: str, alfa: str, v: Fraction) -> bool | None:
    g = mx.substitute(f, alfa, mx.Num(v) if v >= 0 else mx.Neg(mx.Num(-v)))
    try:
        return convergencia(g, var, a, b, con_valor=False).converge
    except ValidationError as exc:
        if "NOT_IMPROPER" in str(exc):
            return True
        return None
    except Exception:  # noqa: BLE001
        return None


def _simple(lo: Fraction, hi: Fraction) -> Fraction:
    """The rational of smallest denominator in [lo, hi]."""
    for den in range(1, 1025):
        num = -(-lo.numerator * den // lo.denominator)     # ceil(lo·den)
        c = Fraction(num, den)
        if c <= hi:
            return c
    return (lo + hi) / 2


def con_parametro(f: mx.Expr, var: str, a: str, b: str, alfa: str,
                  trace: Trace | None = None, rango: tuple[int, int] = (-10, 10)
                  ) -> ConParametro:
    trace = trace if trace is not None else Trace()
    trace.metodo("impropia.barrido", f"barrido exacto en {alfa} con paso 1/4 en "
                 f"[{rango[0]}, {rango[1]}] y malla geométrica hasta ±10⁶, "
                 "con bisección racional de cada frontera",
                 why=("para cada valor del parámetro el criterio de comparación es exacto; "
                      "las fronteras se localizan donde cambia el veredicto y se comprueban "
                      "en el propio valor y a ambos lados; las sondas no decididas se ignoran"))
    muestras = [Fraction(k, 4) for k in range(4 * rango[0], 4 * rango[1] + 1)]
    alcance = _extiende_muestras_impropia(muestras, f, var, a, b, alfa)
    veredictos = [_veredicto(f, var, a, b, alfa, v) for v in muestras]
    if any(v is None for v in veredictos):
        malos = [str(m) for m, v in zip(muestras, veredictos) if v is None][:5]
        raise _no(f"no sé decidir la convergencia para {alfa} = {', '.join(malos)}…")
    fronteras: list[Fraction] = []
    for (m0, v0), (m1, v1) in zip(zip(muestras, veredictos), zip(muestras[1:], veredictos[1:])):
        if v0 == v1:
            continue
        lo, hi = m0, m1
        for _ in range(40):
            medio = (lo + hi) / 2
            if _veredicto(f, var, a, b, alfa, medio) == v0:
                lo = medio
            else:
                hi = medio
        c = _simple(lo, hi) if hi - lo < Fraction(1, 2 ** 30) else hi
        # c itself may belong to either side; check just around it
        eps = Fraction(1, 10 ** 6)
        if _veredicto(f, var, a, b, alfa, c - eps) == _veredicto(f, var, a, b, alfa, c + eps):
            raise _no(f"la frontera cerca de {alfa} ≈ {float(c):.6g} no se deja aislar")
        fronteras.append(c)
    # intervals of convergence
    intervalos = []
    puntos = [None] + fronteras + [None]
    for lo, hi in zip(puntos, puntos[1:]):
        medio = (Fraction(rango[0]) if lo is None else lo) if hi is None and lo is not None else None
        if lo is None and hi is None:
            prueba = Fraction(0)
        elif lo is None:
            prueba = hi - Fraction(1, 2)
        elif hi is None:
            prueba = lo + Fraction(1, 2)
        else:
            prueba = (lo + hi) / 2
        if not _veredicto(f, var, a, b, alfa, prueba):
            continue
        clo = lo is not None and bool(_veredicto(f, var, a, b, alfa, lo))
        chi = hi is not None and bool(_veredicto(f, var, a, b, alfa, hi))
        if intervalos and intervalos[-1][2] == lo and (intervalos[-1][3] or clo):
            prev = intervalos.pop()
            intervalos.append((prev[0], prev[1], hi, chi))
        else:
            intervalos.append((lo, clo, hi, chi))
    for c in fronteras:
        trace.regla("impropia.frontera", f"{alfa} = {c}: "
                    f"{'converge' if _veredicto(f, var, a, b, alfa, c) else 'diverge'} en la "
                    "frontera", why="el caso frontera se decide aparte (p = −1)")
    trace.aviso("impropia.rango", f"barrido en [{rango[0]}, {rango[1]}] con malla "
                                  f"geométrica decidida hasta ±{alcance:g}: fuera de ese "
                                  f"alcance de {alfa} se supone el mismo veredicto que en sus "
                                  "extremos")
    return ConParametro(alfa, tuple(intervalos), tuple(fronteras), rango)


def _extiende_muestras_impropia(muestras: list, f, var: str, a: str, b: str,
                                alfa: str) -> float:
    """Sondas geométricas ±10·2^k hasta ±10⁶; solo entran las decididas."""
    alcance = 10.0
    for signo in (-1, 1):
        for k in range(1, 18):
            m = Fraction(signo * 10 * 2 ** k)
            if abs(m) > 10 ** 6:
                break
            try:
                v = _veredicto(f, var, a, b, alfa, m)
            except Exception:  # noqa: BLE001
                continue
            if v is None:
                continue
            if m not in muestras:
                muestras.append(m)
            alcance = max(alcance, float(abs(m)))
    muestras.sort()
    return alcance


# ---------------------------------------------------------------------------
# valor numérico cuando converge sin primitiva elemental (auditoría 2026-10-12)
# ---------------------------------------------------------------------------

def _gauss_legendre(n: int) -> list[tuple[float, float]]:
    """Nodos y pesos de Gauss–Legendre en [−1, 1] (Newton sobre Pₙ), sin numpy."""
    import math

    nodos = []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-16:
                break
        nodos.append((x, 2 / ((1 - x * x) * dp * dp)))
    return nodos


_GL = None


def _gl(f, a: float, b: float) -> float:
    global _GL
    if _GL is None:
        _GL = _gauss_legendre(24)
    m, r = (a + b) / 2, (b - a) / 2
    return r * sum(w * f(m + r * x) for x, w in _GL)


def _wynn(sumas: list[float]) -> tuple[float, float]:
    """Algoritmo ε de Wynn: límite de una sucesión de sumas parciales alternadas."""
    e_prev = [0.0] * (len(sumas) + 1)
    e_cur = list(sumas)
    mejores = []
    for k in range(1, len(sumas)):
        e_next = []
        for i in range(len(e_cur) - 1):
            d = e_cur[i + 1] - e_cur[i]
            if d == 0:
                return e_cur[i + 1], 0.0
            e_next.append(e_prev[i + 1] + 1 / d)
        e_prev, e_cur = e_cur, e_next
        if k % 2 == 0 and e_cur:
            mejores.append(e_cur[-1])
        if len(e_cur) < 2:
            break
    if len(mejores) < 2:
        return sumas[-1], abs(sumas[-1] - sumas[-2])
    return mejores[-1], abs(mejores[-1] - mejores[-2])


def _frecuencia(f: mx.Expr, var: str) -> float | None:
    """ω si f lleva sin/cos(ω·x + φ) (la mayor ω); None si no oscila así."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    omegas = []

    def rec(n):
        if isinstance(n, mx.Call) and n.name in ("sin", "cos") and mx.depends(n, var):
            lin = Q._lineal(n.args[0], var)
            if lin is not None:
                w = mx.valor_real(lin[0], {})
                if w:
                    omegas.append(abs(float(w)))
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                rec(c)
        for x in getattr(n, "args", ()) or ():
            if isinstance(x, mx.Expr):
                rec(x)
    rec(f)
    return max(omegas) if omegas else None


def valor_numerico(f: mx.Expr, var: str, a: str, b: str) -> tuple[float, float] | None:
    """(valor, error estimado) de una integral que se sabe convergente.

    Oscilante hacia ±∞ (cos x/(1 + x²)): integrales entre semiperiodos y ε de Wynn
    sobre las sumas parciales. En otro caso, tanh-sinh con dos tamaños de malla."""
    import math

    def F(x):
        try:
            v = mx.valor_real(f, {var: x})
        except (OverflowError, ValueError, ZeroDivisionError):
            return 0.0
        return 0.0 if v is None or not math.isfinite(v) else float(v)

    ia, ib = _es_inf(a), _es_inf(b)
    if ib and not ia:
        cambio = _cambio_fase(f, var)
        if cambio is not None:
            # sin(x³): con u = x³ la fase es lineal y valen los semiperiodos + Wynn
            g, p_ = cambio
            xa = float(mx.valor_real(mx.parse(a), {}))
            if xa >= 0:
                ua = mx.text(mx.Num(Fraction(xa ** float(p_)).limit_denominator(10 ** 9)))
                return valor_numerico(g, var, ua, "oo")
    w = _frecuencia(f, var) if (ia or ib) else None
    if w and not (ia and ib):
        semi = math.pi / w
        if ib:
            x0 = float(mx.valor_real(mx.parse(a), {}))
            # el tramo inicial hasta el primer múltiplo, por tanh-sinh si hace falta
            inicio = 0.0
            paso = semi
            borde = math.ceil(x0 / semi) * semi if x0 > 0 else 0.0
            if borde > x0:
                r = valor_numerico(f, var, a, mx.text(mx.Num(Fraction(borde).limit_denominator(10 ** 12))))
                inicio = r[0] if r else _gl(F, x0, borde)
            else:
                borde = x0
            # el primer semiperiodo por doble exponencial: puede tener una singularidad
            # integrable en el borde (u^(−2/3) tras u = x³) que Gauss–Legendre no ve
            primero = valor_numerico(
                f, var, mx.text(mx.Num(Fraction(borde).limit_denominator(10 ** 12))),
                mx.text(mx.Num(Fraction(borde + paso).limit_denominator(10 ** 12))))
            err0 = primero[1] if primero else 0.0
            s = inicio + (primero[0] if primero else _gl(F, borde, borde + paso))
            sumas = [s]
            for k in range(1, 60):
                s += _gl(F, borde + k * paso, borde + (k + 1) * paso)
                sumas.append(s)
            v, err = _wynn(sumas)
            return v, max(err + err0, 1e-14 * max(1.0, abs(v)))
        g = mx.substitute(f, var, mx.Neg(mx.Sym(var)))
        b_ = mx.text(LM._limpio(mx.Neg(mx.parse(b))))
        return valor_numerico(g, var, b_, "oo")
    if w and ia and ib:
        izq = valor_numerico(f, var, "-oo", "0")
        der = valor_numerico(f, var, "0", "oo")
        if izq is None or der is None:
            return None
        return izq[0] + der[0], izq[1] + der[1]
    # doble exponencial: sinh-sinh en (−∞, ∞), exp-sinh en [a, ∞), tanh-sinh en [a, b];
    # las tres llevan los nodos a los extremos tan deprisa que una cola algebraica
    # (x^(−3/2)) o una singularidad en el borde no estropean la suma
    if ia and ib:
        def nodo(s_):
            u = math.pi / 2 * math.sinh(s_)
            return math.sinh(u), math.pi / 2 * math.cosh(s_) * math.cosh(u)
    elif ia or ib:
        x0 = float(mx.valor_real(mx.parse(b if ia else a), {}))
        sg = -1.0 if ia else 1.0

        def nodo(s_):
            e = math.exp(math.pi / 2 * math.sinh(s_))
            return x0 + sg * e, math.pi / 2 * math.cosh(s_) * e
    else:
        xa = float(mx.valor_real(mx.parse(a), {}))
        xb = float(mx.valor_real(mx.parse(b), {}))

        def nodo(s_):
            # la distancia al extremo más cercano, sin cancelación: x − a = L/(1 + e^(−2u))
            u = math.pi / 2 * math.sinh(s_)
            L = xb - xa
            x = xa + L / (1 + math.exp(-2 * u)) if u < 0 else xb - L / (1 + math.exp(2 * u))
            return x, L / 2 * math.pi / 2 * math.cosh(s_) / math.cosh(u) ** 2

    def suma(h: float) -> float:
        total = 0.0
        kmax = int((5.0 if (ia or ib) else 4.0) / h)
        for k in range(-kmax, kmax + 1):
            try:
                x, peso = nodo(k * h)
                if ia or ib or (min(xa, xb) < x < max(xa, xb)):
                    total += F(x) * peso * h
            except (OverflowError, ZeroDivisionError):
                continue
        return total

    gruesa, fina = suma(1 / 32), suma(1 / 64)
    err = max(abs(fina - gruesa), 1e-15 * max(1.0, abs(fina)))
    if not (ia or ib):
        # singular en un extremo finito (1/√(1 − x²) en ±1): f(x) pierde cifras al
        # evaluarse tan cerca del borde, y la diferencia entre mallas no lo ve
        def singular(x):
            try:
                v = mx.valor_real(f, {var: x})
            except (OverflowError, ValueError, ZeroDivisionError):
                return True
            return v is None or not math.isfinite(v)
        if singular(xa) or singular(xb):
            err = max(err, 1e-7 * max(1.0, abs(fina)))
    return fina, err
