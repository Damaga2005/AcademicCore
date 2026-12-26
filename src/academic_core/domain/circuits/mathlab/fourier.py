# SPDX-License-Identifier: MIT
"""ML-8 (§4.5): series y transformada de Fourier exactas.

Serie de una función T-periódica dada a trozos en un periodo [a, a + T) (cada trozo
un cuasipolinomio): ω₀ = 2π/T,

    a₀ = (2/T)∫f,  aₙ = (2/T)∫f·cos(nω₀t),  bₙ = (2/T)∫f·sen(nω₀t),
    f ~ a₀/2 + Σ (aₙ cos nω₀t + bₙ sen nω₀t),   cₙ = (aₙ − i·bₙ)/2.

Las integrales son exactas con n simbólico (primitivas de cuasipolinomios) y se
simplifican con n entero: sen(kπn + d) = (−1)^{kn}·sen d, cos(kπn + d) = (−1)^{kn}·cos d.
Los n en los que la fórmula general divide entre cero (resonancia de una
componente de f con nω₀) se calculan aparte. Parseval:
(2/T)∫f² = a₀²/2 + Σ(aₙ² + bₙ²). Suma por evaluación: la serie en t₀ vale la media
de los límites laterales de la extensión periódica (Dirichlet).

Transformada (convenio de frecuencia ordinaria, Señales y Sistemas):
X(f) = ∫x(t)·e^{−i2πft}dt = ∫x·cos(2πft) − i∫x·sen(2πft), por tramos (los
infinitos tienen que decaer), con deltas A·δ(t − t₀) → A·e^{−i2πft₀} y la
gaussiana e^{−at²} → √(π/a)·e^{−π²f²/a}.

Comprobación: coeficientes y transformada frente a cuadratura numérica en varios
n o f; Parseval de la serie frente a sumas parciales.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: cancela, n_entero, Serie, serie, suma_en, DeduccionSuma, deducir_suma, deducir_parseval, TransformadaF, transformada.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

limpio = Q.limpio
N = "n"


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _bonito(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    e = Q.pliega(e)
    try:
        r = Q.pliega(multiple_integrando._limpio(e))
        r = multiple_integrando._limpio(r)
    except Exception:  # noqa: BLE001
        r = limpio(e)
    return cancela(r)


def _quita_abs(e: expresiones_ast.Expr, lo: expresiones_ast.Expr, hi: expresiones_ast.Expr) -> list[tuple[expresiones_ast.Expr, expresiones_ast.Expr, expresiones_ast.Expr]]:
    """|u(t)| con u lineal: se trocea en el cero de u y se quita el valor absoluto."""
    abs_args = []

    def busca(n):
        if isinstance(n, expresiones_ast.Call) and n.name == "abs":
            abs_args.append(n.args[0])
        for h in ("left", "right", "arg", "base", "exponent"):
            c = getattr(n, h, None)
            if isinstance(c, expresiones_ast.Expr):
                busca(c)
        for a in getattr(n, "args", ()) or ():
            if isinstance(a, expresiones_ast.Expr):
                busca(a)
    busca(e)
    if not abs_args:
        return [(e, lo, hi)]
    u = abs_args[0]
    lin = Q._lineal(u, "t")
    if lin is None or Q.es_cero(lin[0]):
        raise _no(f"|{mvexpr_presentacion.text(u)}| con argumento no lineal: dalo a trozos")
    cero = limpio(expresiones_ast.Div(expresiones_ast.Neg(lin[1]), lin[0]))
    lv, hv, cv = (float(mvexpr_evaluacion_especiales.valor_real(x, {})) for x in (lo, hi, cero))
    cortes = [lo] + ([cero] if lv < cv < hv else []) + [hi]
    out = []
    for a, b in zip(cortes, cortes[1:]):
        medio = (float(mvexpr_evaluacion_especiales.valor_real(a, {})) + float(mvexpr_evaluacion_especiales.valor_real(b, {}))) / 2
        signo = 1 if mvexpr_evaluacion_especiales.valor_real(u, {"t": medio}) >= 0 else -1
        sin_abs = _reemplaza_abs(e, u, signo)
        out.extend(_quita_abs(sin_abs, a, b))
    return out


def _reemplaza_abs(e, u, signo):
    if isinstance(e, expresiones_ast.Call) and e.name == "abs" and mvexpr_presentacion.text(e.args[0]) == mvexpr_presentacion.text(u):
        return u if signo > 0 else expresiones_ast.Neg(u)
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_reemplaza_abs(e.left, u, signo), _reemplaza_abs(e.right, u, signo))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_reemplaza_abs(e.arg, u, signo))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_reemplaza_abs(e.base, u, signo), _reemplaza_abs(e.exponent, u, signo))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_reemplaza_abs(a, u, signo) for a in e.args))
    return e


def cancela(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """N/D con factores comunes en varias variables (n, (−1)ⁿ, π…) cancelados por mcd
    de polinomios (bases de Gröbner); se acepta solo si sigue valiendo lo mismo."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import sistemas as S

    try:
        R = multiple_integrando._racional(e)
    except Exception:  # noqa: BLE001
        return e
    if not isinstance(R, expresiones_ast.Div):
        return e
    sust: dict[str, expresiones_ast.Expr] = {}

    def atomiza(n):
        if isinstance(n, expresiones_ast.Pow) and n.base == expresiones_ast.Num(Fraction(-1)) or (
                isinstance(n, expresiones_ast.Pow) and isinstance(n.base, expresiones_ast.Neg) and
                n.base.arg == expresiones_ast.Num(Fraction(1))):
            clave = f"S{len(sust)}__"
            for k, v in sust.items():
                if mvexpr_presentacion.text(v) == mvexpr_presentacion.text(n):
                    return expresiones_ast.Sym(k)
            sust[clave] = n
            return expresiones_ast.Sym(clave)
        if isinstance(n, expresiones_ast.Const) or isinstance(n, expresiones_ast.Call):
            for k, v in sust.items():
                if mvexpr_presentacion.text(v) == mvexpr_presentacion.text(n):
                    return expresiones_ast.Sym(k)
            clave = f"K{len(sust)}__"
            sust[clave] = n
            return expresiones_ast.Sym(clave)
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(atomiza(n.left), atomiza(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(atomiza(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(atomiza(n.base), n.exponent)
        return n
    try:
        num, den = atomiza(R.left), atomiza(R.right)
        vs = sorted(mvexpr_walk.variables(num) | mvexpr_walk.variables(den))
        if not vs:
            return e
        pn = S._a_exp(S.a_polinomio(num, vs, Trace()), vs)
        pd = S._a_exp(S.a_polinomio(den, vs, Trace()), vs)
        g = S.mcd(pn, pd)
        if len(g) == 1 and all(x == 0 for x in next(iter(g))):
            qn, qd = pn, pd
        else:
            qn, qd = S.divide_exacto(pn, g), S.divide_exacto(pd, g)
            if qn is None or qd is None:
                return e
        # contenido numérico: coeficientes enteros primos entre sí, denominador «positivo»
        coefs = list(qn.values()) + list(qd.values())
        mcm = math.lcm(*[c.denominator for c in coefs])
        mcd_ = math.gcd(*[int(c * mcm) for c in coefs if c])
        escala_ = Fraction(mcm, mcd_ or 1)
        lider = qd[max(qd, key=lambda ex: (sum(ex), ex))]
        if lider < 0:
            escala_ = -escala_
        qn = {k: v * escala_ for k, v in qn.items()}
        qd = {k: v * escala_ for k, v in qd.items()}

        def a_expr(p):
            return P.to_expr({tuple((v, k) for v, k in zip(vs, ex) if k): c
                              for ex, c in p.items()}) if p else expresiones_ast.Num(Fraction(0))
        r = expresiones_ast.Div(a_expr(qn), a_expr(qd))
        for k, v in sust.items():
            r = mvexpr_walk.substitute(r, k, v)
        r = multiple_integrando._limpio(r)
    except Exception:  # noqa: BLE001
        return e
    from academic_core.domain.circuits.mathlab import verify as V

    vs_orig = sorted(mvexpr_walk.variables(e))
    for x in (2.0, 3.0, 5.0):
        env = {v: x for v in vs_orig}
        a, b = mvexpr_evaluacion_especiales.valor_real(e, env), mvexpr_evaluacion_especiales.valor_real(r, env)
        if a is None or b is None or abs(a - b) > 1e-9 * max(1.0, abs(a)):
            return e
    _ = V
    return r if len(mvexpr_presentacion.text(r)) <= len(mvexpr_presentacion.text(e)) else e


def n_entero(e: expresiones_ast.Expr, n: str = N) -> expresiones_ast.Expr:
    """sen/cos(q·π·n + d) con q entero → (−1)^{qn}·sen/cos d."""
    if isinstance(e, expresiones_ast.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
        arg = n_entero(e.args[0], n)
        lin = Q._lineal(arg, n) if mvexpr_walk.depends(arg, n) else None
        if lin is not None:
            m, d = lin
            q = None
            mv = mvexpr_evaluacion_especiales.valor_real(m, {}) if not mvexpr_walk.variables(m) else None
            if mv is not None:
                qq = Fraction(mv / math.pi).limit_denominator(1000)
                if abs(float(qq) * math.pi - mv) < 1e-12 * max(1.0, abs(mv)):
                    q = qq
            if q is not None and Fraction(q).denominator == 1:
                q = int(q)
                base = limpio(expresiones_ast.Call(e.name, (d,)))
                if q % 2 == 0:
                    return base
                return limpio(expresiones_ast.Mul(expresiones_ast.Pow(expresiones_ast.Num(Fraction(-1)), expresiones_ast.Sym(n)), base))
        return expresiones_ast.Call(e.name, (arg,))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(n_entero(e.left, n), n_entero(e.right, n))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(n_entero(e.arg, n))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(n_entero(e.base, n), n_entero(e.exponent, n))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(n_entero(a, n) for a in e.args))
    return e


def _lee_tramos(tramos, t: str) -> list[tuple[expresiones_ast.Expr, expresiones_ast.Expr, expresiones_ast.Expr]]:
    out = []
    for item in tramos:
        if len(item) != 3:
            raise _error("BAD_INPUT", "cada trozo es [expresión, desde, hasta]")
        e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(item[0])))
        a = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(item[1])))
        b = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(item[2])))
        if t != "t":
            e = mvexpr_walk.substitute(e, t, expresiones_ast.Sym("t"))
        out.extend(_quita_abs(e, a, b))
    return out


def _integra(e: expresiones_ast.Expr, a: expresiones_ast.Expr, b: expresiones_ast.Expr | None, peso: expresiones_ast.Expr | None) -> expresiones_ast.Expr:
    g = Q.leer(e, "t")
    if peso is not None:
        g = Q.producto(g, Q.leer(peso, "t"))
    return Q.integral_definida(g, a, b, "t")


@dataclass
class Serie:
    T: expresiones_ast.Expr
    a0: expresiones_ast.Expr
    an: expresiones_ast.Expr
    bn: expresiones_ast.Expr
    especiales: dict           # n → (aₙ, bₙ) donde la fórmula general no vale
    parseval: expresiones_ast.Expr          # Σ(aₙ² + bₙ²) exacto
    t: str = "t"
    piezas: list = field(default_factory=list)

    def omega0(self) -> expresiones_ast.Expr:
        return _bonito(expresiones_ast.Div(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Const("pi")), self.T))

    def deducir_suma(self, x0: str | float | expresiones_ast.Expr = 0, trace: Trace | None = None) -> DeduccionSuma:
        return deducir_suma(self, x0, trace)

    def deducir_parseval(self, trace: Trace | None = None) -> DeduccionSuma:
        return deducir_parseval(self, trace)

    def texto(self) -> str:
        w = mvexpr_presentacion.text(self.omega0())
        t = (f"T = {mvexpr_presentacion.text(self.T)}, ω₀ = {w}; a₀ = {mvexpr_presentacion.text(self.a0)}; "
             f"aₙ = {mvexpr_presentacion.text(self.an)}; bₙ = {mvexpr_presentacion.text(self.bn)}")
        if self.especiales:
            t += "; " + "; ".join(f"n = {k}: a = {mvexpr_presentacion.text(a)}, b = {mvexpr_presentacion.text(b)}"
                                  for k, (a, b) in sorted(self.especiales.items()))
        arg = f"n·{self.t}" if w == "1" else f"n·{w}·{self.t}"
        t += (f"; f ~ a₀/2 + Σ (aₙ·cos({arg}) + bₙ·sen({arg})); "
              f"Parseval: Σ(aₙ² + bₙ²) = {mvexpr_presentacion.text(self.parseval)}")
        return t


def serie(tramos, t: str = "t", trace: Trace | None = None) -> Serie:
    trace = trace if trace is not None else Trace()
    piezas = _lee_tramos(tramos, t)
    a = piezas[0][1]
    b = piezas[-1][2]
    T = _bonito(expresiones_ast.Sub(b, a))
    if (mvexpr_evaluacion_especiales.valor_real(T, {}) or 0) <= 0:
        raise _error("BAD_INPUT", "el periodo tiene que ser positivo")
    for (_, _, hi), (_, lo, _) in zip(piezas, piezas[1:]):
        if not Q.es_cero(limpio(expresiones_ast.Sub(hi, lo))):
            raise _error("BAD_INPUT", "los trozos tienen que cubrir el periodo sin huecos")
    w0 = _bonito(expresiones_ast.Div(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Const("pi")), T))
    nw = limpio(expresiones_ast.Mul(expresiones_ast.Sym(N), expresiones_ast.Mul(w0, expresiones_ast.Sym("t"))))
    dosT = limpio(expresiones_ast.Div(expresiones_ast.Num(2), T))
    trace.regla("fourier.periodo", f"T = {mvexpr_presentacion.text(T)}, ω₀ = 2π/T = {mvexpr_presentacion.text(w0)}",
                why="la serie usa las frecuencias n·ω₀")
    a0 = _bonito(expresiones_ast.Mul(dosT, _suma([_integra(e, lo, hi, None) for e, lo, hi in piezas])))
    an_raw = expresiones_ast.Mul(dosT, _suma([_integra(e, lo, hi, expresiones_ast.Call("cos", (nw,)))
                                 for e, lo, hi in piezas]))
    bn_raw = expresiones_ast.Mul(dosT, _suma([_integra(e, lo, hi, expresiones_ast.Call("sin", (nw,)))
                                 for e, lo, hi in piezas]))
    an = _bonito(n_entero(Q.pliega(_bonito(an_raw))))
    bn = _bonito(n_entero(Q.pliega(_bonito(bn_raw))))
    trace.regla("fourier.coeficientes", f"a₀ = {mvexpr_presentacion.text(a0)}; aₙ = {mvexpr_presentacion.text(an)}; "
                f"bₙ = {mvexpr_presentacion.text(bn)}",
                why="integrales exactas por trozos con n entero: sen(kπn) = 0, cos(kπn) = (−1)^(kn)")
    # n especiales: donde la fórmula general no es evaluable
    especiales = {}
    for k in range(1, 13):
        va = mvexpr_evaluacion_especiales.valor_real(an, {N: k})
        vb = mvexpr_evaluacion_especiales.valor_real(bn, {N: k})
        if va is None or vb is None or not math.isfinite(va) or not math.isfinite(vb):
            kk = expresiones_ast.Num(Fraction(k))
            wk = limpio(expresiones_ast.Mul(kk, expresiones_ast.Mul(w0, expresiones_ast.Sym("t"))))
            ak = _bonito(expresiones_ast.Mul(dosT, _suma([_integra(e, lo, hi, expresiones_ast.Call("cos", (wk,)))
                                             for e, lo, hi in piezas])))
            bk = _bonito(expresiones_ast.Mul(dosT, _suma([_integra(e, lo, hi, expresiones_ast.Call("sin", (wk,)))
                                             for e, lo, hi in piezas])))
            especiales[k] = (ak, bk)
    if especiales:
        trace.regla("fourier.especiales", "; ".join(
            f"n = {k}: a = {mvexpr_presentacion.text(a)}, b = {mvexpr_presentacion.text(b)}" for k, (a, b) in especiales.items()),
            why="la fórmula general divide entre cero en esos n (resonancia con una "
                "componente de f): se integran aparte")
    energia = _bonito(expresiones_ast.Mul(dosT, _suma([_integra(expresiones_ast.Mul(e, e), lo, hi, None)
                                          for e, lo, hi in piezas])))
    parseval = _bonito(expresiones_ast.Sub(energia, expresiones_ast.Div(expresiones_ast.Pow(a0, expresiones_ast.Num(2)), expresiones_ast.Num(2))))
    trace.regla("fourier.parseval", f"(2/T)∫f² = {mvexpr_presentacion.text(energia)} = a₀²/2 + Σ(aₙ² + bₙ²) ⇒ "
                f"Σ(aₙ² + bₙ²) = {mvexpr_presentacion.text(parseval)}", why="identidad de Parseval")
    s = Serie(T, a0, an, bn, especiales, parseval, t, piezas)
    _verifica_serie(piezas, s, trace)
    return s


def _suma(es):
    total = es[0]
    for e in es[1:]:
        total = expresiones_ast.Add(total, e)
    return total


def _f_periodica(piezas, x: float, T: float, a: float) -> float:
    y = a + ((x - a) % T)
    for e, lo, hi in piezas:
        lv, hv = float(mvexpr_evaluacion_especiales.valor_real(lo, {})), float(mvexpr_evaluacion_especiales.valor_real(hi, {}))
        if lv <= y < hv:
            return float(mvexpr_evaluacion_especiales.valor_real(e, {"t": y}))
    return 0.0


def _verifica_serie(piezas, s: Serie, trace: Trace) -> None:
    from academic_core.domain.circuits.mathlab import laplace_inversa_parcial

    T = float(mvexpr_evaluacion_especiales.valor_real(s.T, {}))
    w0 = 2 * math.pi / T
    peor = 0.0
    for k in range(1, 7):
        num_a = num_b = 0.0
        for e, lo, hi in piezas:
            lv, hv = float(mvexpr_evaluacion_especiales.valor_real(lo, {})), float(mvexpr_evaluacion_especiales.valor_real(hi, {}))
            num_a += laplace_inversa_parcial._cuadratura(lambda x, e=e: float(mvexpr_evaluacion_especiales.valor_real(e, {"t": x})) *
                                    math.cos(k * w0 * x), lv, hv)
            num_b += laplace_inversa_parcial._cuadratura(lambda x, e=e: float(mvexpr_evaluacion_especiales.valor_real(e, {"t": x})) *
                                    math.sin(k * w0 * x), lv, hv)
        num_a *= 2 / T
        num_b *= 2 / T
        if k in s.especiales:
            ea, eb = (float(mvexpr_evaluacion_especiales.valor_real(v, {})) for v in s.especiales[k])
        else:
            ea = float(mvexpr_evaluacion_especiales.valor_real(s.an, {N: k}))
            eb = float(mvexpr_evaluacion_especiales.valor_real(s.bn, {N: k}))
        peor = max(peor, abs(ea - num_a), abs(eb - num_b))
    if peor > 1e-8:
        raise _error("DISCREPANT", f"coeficientes frente a cuadratura: desviación {peor:.3g}")
    trace.verificacion("fourier.cuadratura", f"a₁…a₆ y b₁…b₆ frente a cuadratura numérica "
                       f"(desviación {peor:.2g})", why="las mismas integrales por otro camino")


def suma_en(s: Serie, t0, trace: Trace | None = None, piezas=None) -> str:
    """La serie evaluada en t₀: a₀/2 + Σ(aₙcos nω₀t₀ + bₙsen nω₀t₀) = valor de Dirichlet."""
    trace = trace if trace is not None else Trace()
    t0e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(t0)))
    arg = limpio(expresiones_ast.Mul(expresiones_ast.Sym(N), expresiones_ast.Mul(s.omega0(), t0e)))
    termino = _bonito(n_entero(_bonito(expresiones_ast.Add(expresiones_ast.Mul(s.an, expresiones_ast.Call("cos", (arg,))),
                                              expresiones_ast.Mul(s.bn, expresiones_ast.Call("sin", (arg,)))))))
    texto = f"a₀/2 + Σₙ {mvexpr_presentacion.text(termino)}"
    if piezas is None and s.piezas:
        piezas = s.piezas
    if piezas is not None:
        T = float(mvexpr_evaluacion_especiales.valor_real(s.T, {}))
        a = float(mvexpr_evaluacion_especiales.valor_real(piezas[0][1], {}))
        x = float(mvexpr_evaluacion_especiales.valor_real(t0e, {}))
        izq = _f_periodica(piezas, x - 1e-12, T, a)
        der = _f_periodica(piezas, x + 1e-12, T, a)
        texto += f" = (f(t₀⁻) + f(t₀⁺))/2 ≈ {(izq + der) / 2:.12g}"
    trace.regla("fourier.evaluacion", texto, why="Dirichlet: la serie converge a la media de "
                                                 "los límites laterales")
    return texto


@dataclass
class DeduccionSuma:
    metodo: str              # "dirichlet" o "parseval"
    serie_texto: str         # ej. "Σ 1/(2n-1)²"
    valor_exacto: expresiones_ast.Expr    # ej. 1/8*pi^2
    valor_numerico: float    # 1.2337...
    ecuacion: str            # texto explicativo del despeje
    pasos: list[str] = field(default_factory=list)

    def texto(self) -> str:
        return f"{self.serie_texto} = {mvexpr_presentacion.text(self.valor_exacto)} ≈ {self.valor_numerico:.8g}"


def _es_cero_val(node: expresiones_ast.Expr) -> bool:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(node, {})
        return v is not None and abs(v) < 1e-12
    except Exception:
        return False


def _valor_dirichlet(piezas, T_expr: expresiones_ast.Expr, x0_expr: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Calcula el valor exacto de Dirichlet (f(x0⁻) + f(x0⁺))/2 usando la extensión periódica."""
    T_val = float(mvexpr_evaluacion_especiales.valor_real(T_expr, {}))
    a_val = float(mvexpr_evaluacion_especiales.valor_real(piezas[0][1], {}))
    x0_val = float(mvexpr_evaluacion_especiales.valor_real(x0_expr, {}))

    # Reducir x0 al periodo base [a, a + T)
    x_mod = a_val + ((x0_val - a_val) % T_val)

    # Si coincide con el extremo izquierdo 'a' (o derecho 'a+T')
    if abs(x_mod - a_val) < 1e-7 or abs(x_mod - (a_val + T_val)) < 1e-7:
        val_der = mvexpr_walk.substitute(piezas[0][0], "t", piezas[0][1])
        val_izq = mvexpr_walk.substitute(piezas[-1][0], "t", piezas[-1][2])
        return _bonito(expresiones_ast.Div(expresiones_ast.Add(val_izq, val_der), expresiones_ast.Num(2)))

    for idx, (e, lo, hi) in enumerate(piezas):
        lv = float(mvexpr_evaluacion_especiales.valor_real(lo, {}))
        hv = float(mvexpr_evaluacion_especiales.valor_real(hi, {}))
        # En la frontera entre dos piezas: x_mod ≈ hi ≈ lo_siguiente
        if abs(x_mod - hv) < 1e-7 and idx + 1 < len(piezas):
            val_izq = mvexpr_walk.substitute(e, "t", hi)
            val_der = mvexpr_walk.substitute(piezas[idx + 1][0], "t", piezas[idx + 1][1])
            return _bonito(expresiones_ast.Div(expresiones_ast.Add(val_izq, val_der), expresiones_ast.Num(2)))
        # En el interior de la pieza
        if lv - 1e-7 <= x_mod <= hv + 1e-7:
            diff = expresiones_ast.Num(Fraction(round((x0_val - x_mod) / T_val)))
            x_periodo = _bonito(expresiones_ast.Sub(x0_expr, expresiones_ast.Mul(diff, T_expr)))
            return _bonito(mvexpr_walk.substitute(e, "t", x_periodo))

    izq_num = _f_periodica(piezas, x0_val - 1e-9, T_val, a_val)
    der_num = _f_periodica(piezas, x0_val + 1e-9, T_val, a_val)
    media = (izq_num + der_num) / 2.0
    return _bonito(expresiones_ast.Num(Fraction(round(media * 1000000), 1000000)))


def _analiza_termino_serie(termino_n: expresiones_ast.Expr, n_sym: str = "n") -> tuple[expresiones_ast.Expr, str, int, str]:
    """Identifica el factor constante exterior c_ext, potencia p y tipo de serie (impares, todos, alternada)."""
    u = [_bonito(mvexpr_walk.substitute(termino_n, n_sym, expresiones_ast.Num(k))) for k in range(1, 7)]
    if _es_cero_val(u[1]) and _es_cero_val(u[3]) and not _es_cero_val(u[0]):
        r3 = float(mvexpr_evaluacion_especiales.valor_real(u[0], {}) / mvexpr_evaluacion_especiales.valor_real(u[2], {}))
        p = int(round(math.log(abs(r3)) / math.log(3)))
        p_str = "²" if p == 2 else ("⁴" if p == 4 else f"^{p}")
        return u[0], f"Σ 1/(2n-1){p_str}", p, "impares"
    elif not _es_cero_val(u[0]) and not _es_cero_val(u[1]):
        r2 = float(mvexpr_evaluacion_especiales.valor_real(u[0], {}) / mvexpr_evaluacion_especiales.valor_real(u[1], {}))
        if r2 > 0:
            p = int(round(math.log(r2) / math.log(2)))
            p_str = "²" if p == 2 else ("⁴" if p == 4 else f"^{p}")
            return u[0], f"Σ 1/n{p_str}", p, "todos"
        else:
            p = int(round(math.log(-r2) / math.log(2)))
            p_str = "²" if p == 2 else ("⁴" if p == 4 else f"^{p}")
            return u[0], f"Σ (-1)^(n+1)/n{p_str}", p, "alternada"
    return u[0], "Σ T_n", 1, "general"


def _verifica_suma_numerica(tipo: str, p: int, v_num: float, trace: Trace) -> None:
    """Verifica que la suma parcial numérica de 1000 términos coincida con el valor deducido."""
    suma_parcial = 0.0
    if tipo == "impares":
        for k in range(1, 1001):
            suma_parcial += 1.0 / ((2 * k - 1) ** p)
    elif tipo == "todos":
        for k in range(1, 1001):
            suma_parcial += 1.0 / (k ** p)
    elif tipo == "alternada":
        signo = 1.0
        for k in range(1, 1001):
            suma_parcial += signo / (k ** p)
            signo = -signo

    tol = 0.005 if p <= 2 else 1e-6
    diff = abs(suma_parcial - v_num)
    if diff > tol:
        raise _error("DISCREPANT", f"la suma deducida ({v_num}) discrepa de la suma parcial ({suma_parcial})")
    trace.verificacion("fourier.verificacion_serie",
                       f"suma parcial (N=1000) = {suma_parcial:.8g} frente a exacto {v_num:.8g} (dif {diff:.2e})",
                       why="comprobación numérica de la serie deducida")


def deducir_suma(s: Serie, x0: str | float | expresiones_ast.Expr = 0, trace: Trace | None = None) -> DeduccionSuma:
    """Deduce el valor exacto de la serie numérica evaluando en x₀ vía teorema de Dirichlet."""
    trace = trace if trace is not None else Trace()
    x0e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(str(x0))) if not isinstance(x0, expresiones_ast.Expr) else x0

    if s.piezas:
        v_dir = _valor_dirichlet(s.piezas, s.T, x0e)
    else:
        v_dir = expresiones_ast.Num(Fraction(0))

    arg = limpio(expresiones_ast.Mul(expresiones_ast.Sym(N), expresiones_ast.Mul(s.omega0(), x0e)))
    termino = _bonito(n_entero(_bonito(expresiones_ast.Add(expresiones_ast.Mul(s.an, expresiones_ast.Call("cos", (arg,))),
                                              expresiones_ast.Mul(s.bn, expresiones_ast.Call("sin", (arg,)))))))

    c_ext, serie_txt, p, tipo = _analiza_termino_serie(termino, N)

    a0_half = _bonito(expresiones_ast.Div(s.a0, expresiones_ast.Num(2)))
    target = _bonito(expresiones_ast.Sub(v_dir, a0_half))
    s_exacta = _bonito(expresiones_ast.Div(target, c_ext))
    v_num = float(mvexpr_evaluacion_especiales.valor_real(s_exacta, {}))

    c_txt = mvexpr_presentacion.text(c_ext)
    signo_c = "" if c_txt.startswith("-") else "+ "
    eq_txt = (f"f({mvexpr_presentacion.text(x0e)}) = {mvexpr_presentacion.text(a0_half)} {signo_c}{c_txt} · {serie_txt} = {mvexpr_presentacion.text(v_dir)} "
              f"⇒ {serie_txt} = {mvexpr_presentacion.text(s_exacta)}")

    trace.regla("fourier.deduccion_dirichlet", eq_txt,
                why="convergencia puntual de Dirichlet en x₀ permite despejar la suma de la serie numérica")
    _verifica_suma_numerica(tipo, p, v_num, trace)
    return DeduccionSuma("dirichlet", serie_txt, s_exacta, v_num, eq_txt, [eq_txt])


def deducir_parseval(s: Serie, trace: Trace | None = None) -> DeduccionSuma:
    """Deduce el valor exacto de la serie numérica de coeficientes al cuadrado vía Parseval."""
    trace = trace if trace is not None else Trace()

    termino_cuad = _bonito(n_entero(_bonito(expresiones_ast.Add(expresiones_ast.Pow(s.an, expresiones_ast.Num(2)), expresiones_ast.Pow(s.bn, expresiones_ast.Num(2))))))
    c_ext, serie_txt, p, tipo = _analiza_termino_serie(termino_cuad, N)

    s_exacta = _bonito(expresiones_ast.Div(s.parseval, c_ext))
    v_num = float(mvexpr_evaluacion_especiales.valor_real(s_exacta, {}))

    c_txt = mvexpr_presentacion.text(c_ext)
    eq_txt = (f"Parseval: Σ (aₙ² + bₙ²) = {c_txt} · {serie_txt} = {mvexpr_presentacion.text(s.parseval)} "
              f"⇒ {serie_txt} = {mvexpr_presentacion.text(s_exacta)}")

    trace.regla("fourier.deduccion_parseval", eq_txt,
                why="la identidad de Parseval Σ(aₙ² + bₙ²) = (2/T)∫f² − a₀²/2 fija la suma de potencias cuartas")
    _verifica_suma_numerica(tipo, p, v_num, trace)
    return DeduccionSuma("parseval", serie_txt, s_exacta, v_num, eq_txt, [eq_txt])


# ---------------------------------------------------------------------------
# transformada de Fourier (frecuencia ordinaria f)
# ---------------------------------------------------------------------------


@dataclass
class TransformadaF:
    re: expresiones_ast.Expr
    im: expresiones_ast.Expr
    energia: expresiones_ast.Expr | None

    def texto(self) -> str:
        r, i = mvexpr_presentacion.text(self.re), mvexpr_presentacion.text(self.im)
        if Q.es_cero(self.im) if not mvexpr_walk.variables(self.im) else False:
            cuerpo = r
        elif Q.es_cero(self.re) if not mvexpr_walk.variables(self.re) else False:
            cuerpo = f"i·({i})"
        else:
            cuerpo = f"{r} + i·({i})"
        t = f"X(f) = {cuerpo}"
        if self.energia is not None:
            t += f"; energía ∫|x|²dt = {mvexpr_presentacion.text(self.energia)} = ∫|X(f)|²df (Parseval)"
        return t


def _menos_fuera(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """−(−1·a/b) es a/b, y a − (−1/b), a + 1/b: salía «--1*(…)»."""
    signo, m = _signo_delante(e)
    if isinstance(m, (expresiones_ast.Add, expresiones_ast.Sub)):
        a = _menos_fuera(m.left)
        s, b = _signo_delante(m.right)
        s = s if isinstance(m, expresiones_ast.Add) else -s
        b = _menos_fuera(b)
        m = (expresiones_ast.Add if s > 0 else expresiones_ast.Sub)(a, b)
    return expresiones_ast.Neg(m) if signo < 0 else m


def _signo_delante(e: expresiones_ast.Expr) -> tuple[int, expresiones_ast.Expr]:
    if isinstance(e, expresiones_ast.Neg):
        s, m = _signo_delante(e.arg)
        return -s, m
    if isinstance(e, expresiones_ast.Num) and e.value < 0:
        return -1, expresiones_ast.Num(-e.value)
    if isinstance(e, (expresiones_ast.Mul, expresiones_ast.Div)):
        s, m = _signo_delante(e.left)
        if isinstance(e, expresiones_ast.Mul) and m == expresiones_ast.Num(Fraction(1)):
            return s, e.right
        return s, type(e)(m, e.right)
    return 1, e


def transformada(texto: str, t: str = "t", trace: Trace | None = None) -> TransformadaF:
    from academic_core.domain.circuits.mathlab import laplace_directa

    trace = trace if trace is not None else Trace()
    primas = "'" in texto or "′" in texto
    e0 = None if primas else mvexpr_parser.parse(laplace_directa.prepara(texto, t))
    gauss = _gaussiana(e0, t) if e0 is not None else None
    if gauss is not None:
        A, a = gauss
        X = _bonito(expresiones_ast.Mul(A, expresiones_ast.Mul(expresiones_ast.Root(2, expresiones_ast.Div(expresiones_ast.Const("pi"), a)),
                                     expresiones_ast.Call("exp", (expresiones_ast.Neg(expresiones_ast.Div(
                                         expresiones_ast.Mul(expresiones_ast.Pow(expresiones_ast.Const("pi"), expresiones_ast.Num(2)),
                                                expresiones_ast.Pow(expresiones_ast.Sym("f"), expresiones_ast.Num(2))), a)),)))))
        trace.regla("fourier.gaussiana", f"x = A·e^(−a{t}²) → X(f) = A·√(π/a)·e^(−π²f²/a)",
                    why="tabla (se comprueba por cuadratura)")
        r = TransformadaF(X, expresiones_ast.Num(Fraction(0)), None)
        _verifica_tf(lambda x: float(mvexpr_evaluacion_especiales.valor_real(e0, {t: x})), r, trace, (-40.0, 40.0, []))
        return r
    if e0 is not None:
        texto = _abs_a_escalones(e0, t) or texto
    D = laplace_directa._lee_senal(texto, t, trace)
    w = expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Const("pi")), expresiones_ast.Mul(expresiones_ast.Sym("f"), expresiones_ast.Sym("t")))
    re_parts, im_parts, energia = [], [], []
    for tramo in D.tramos:
        if Q.es_cero(tramo.expr) if not mvexpr_walk.variables(tramo.expr) else False:
            continue
        g = mvexpr_walk.substitute(tramo.expr, t, expresiones_ast.Sym("t")) if t != "t" else tramo.expr
        lo = tramo.desde.expr if tramo.desde is not None else None
        hi = tramo.hasta.expr if tramo.hasta is not None else None
        re_parts.append(_integral_recta(g, lo, hi, expresiones_ast.Call("cos", (w,))))
        im_parts.append(expresiones_ast.Neg(_integral_recta(g, lo, hi, expresiones_ast.Call("sin", (w,)))))
        energia.append(_integral_recta(expresiones_ast.Mul(g, g), lo, hi, None))
    for imp in D.impulsos:
        # A·δ⁽ᵏ⁾(t − t₀) → A·(i2πf)ᵏ·e^{−i2πft₀}
        ang = limpio(expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Const("pi")), expresiones_ast.Mul(expresiones_ast.Sym("f"),
                                                                       imp.posicion.expr)))
        k = imp.orden
        mag = expresiones_ast.Mul(imp.area, expresiones_ast.Pow(expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), expresiones_ast.Const("pi")), expresiones_ast.Sym("f")),
                                      expresiones_ast.Num(Fraction(k)))) if k else imp.area
        c, s_ = expresiones_ast.Call("cos", (ang,)), expresiones_ast.Call("sin", (ang,))
        # iᵏ·(cos − i·sen): k = 0: (c, −s); 1: (s, c); 2: (−c, s); 3: (−s, −c)
        re_, im_ = [(c, expresiones_ast.Neg(s_)), (s_, c), (expresiones_ast.Neg(c), s_), (expresiones_ast.Neg(s_), expresiones_ast.Neg(c))][k % 4]
        re_parts.append(expresiones_ast.Mul(mag, re_))
        im_parts.append(expresiones_ast.Mul(mag, im_))
        if k:
            trace.regla("fourier.delta_derivada", f"δ{'′' * k}(t − t₀) → (i2πf)^{k}·e^(−i2πft₀)",
                        why="propiedad de derivación: F{x′} = i2πf·X(f)")
    zero = expresiones_ast.Num(Fraction(0))
    r = TransformadaF(_menos_fuera(_bonito(_suma(re_parts))) if re_parts else zero,
                      _menos_fuera(_bonito(_suma(im_parts))) if im_parts else zero,
                      _bonito(_suma(energia)) if energia and not D.impulsos else None)
    trace.regla("fourier.transformada", r.texto(),
                why="X(f) = ∫x(t)cos(2πft)dt − i∫x(t)sen(2πft)dt, exacto por tramos")
    _verifica_tf(lambda x: laplace_directa.valor_senal(D, x), r, trace, _soporte(D), D.impulsos)
    return r


def _abs_a_escalones(e: expresiones_ast.Expr, t: str) -> str | None:
    """|u(t)| con u lineal → g₊(t)·u(t − c) + g₋(t)·u(c − t) (texto para las distribuciones)."""
    abs_args = []

    def busca(n):
        if isinstance(n, expresiones_ast.Call) and n.name == "abs" and mvexpr_walk.depends(n.args[0], t):
            abs_args.append(n.args[0])
        for h in ("left", "right", "arg", "base", "exponent"):
            c = getattr(n, h, None)
            if isinstance(c, expresiones_ast.Expr):
                busca(c)
        for a in getattr(n, "args", ()) or ():
            if isinstance(a, expresiones_ast.Expr):
                busca(a)
    busca(e)
    if not abs_args:
        return None
    u = abs_args[0]
    lin = Q._lineal(u, t)
    if lin is None or Q.es_cero(lin[0]):
        raise _no(f"|{mvexpr_presentacion.text(u)}| con argumento no lineal")
    c = limpio(expresiones_ast.Div(expresiones_ast.Neg(lin[1]), lin[0]))
    creciente = (mvexpr_evaluacion_especiales.valor_real(lin[0], {}) or 0) > 0
    mas = Q.pliega(_reemplaza_abs(e, u, 1 if creciente else -1))
    menos = Q.pliega(_reemplaza_abs(e, u, -1 if creciente else 1))
    ct = mvexpr_presentacion.text(c)
    return (f"({mvexpr_presentacion.text(mas)})*heaviside({t} - ({ct})) + "
            f"({mvexpr_presentacion.text(menos)})*heaviside(({ct}) - {t})")


def _gaussiana(e: expresiones_ast.Expr, t: str):
    """A·e^{−a·t²} con a > 0."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    A = expresiones_ast.Num(Fraction(1))
    base = e
    if isinstance(e, expresiones_ast.Mul) and not mvexpr_walk.depends(e.left, t):
        A, base = e.left, e.right
    arg = None
    if isinstance(base, expresiones_ast.Call) and base.name == "exp":
        arg = base.args[0]
    elif isinstance(base, expresiones_ast.Pow) and base.base == expresiones_ast.Const("e"):
        arg = base.exponent
    if arg is None:
        return None
    try:
        p = P.as_poly(limpio(arg))
    except Exception:  # noqa: BLE001
        return None
    if set(p) != {((t, 2),)}:
        return None
    a = -p[((t, 2),)]
    if a <= 0:
        return None
    return A, Q.num(a)


def _integral_recta(g, lo, hi, peso):
    """∫_lo^hi g·peso con extremos ±∞ (cambio t → −t para −∞)."""
    if lo is None and hi is None:
        cero = expresiones_ast.Num(Fraction(0))
        return expresiones_ast.Add(_integral_recta(g, None, cero, peso), _integral_recta(g, cero, None, peso))
    if lo is None:
        gm = mvexpr_walk.substitute(g, "t", expresiones_ast.Neg(expresiones_ast.Sym("t")))
        pm = mvexpr_walk.substitute(peso, "t", expresiones_ast.Neg(expresiones_ast.Sym("t"))) if peso is not None else None
        return _integra(gm, limpio(expresiones_ast.Neg(hi)), None, pm)
    return _integra(g, lo, hi, peso)


def _soporte(D) -> tuple[float, float]:
    xs = [p.x for tr in D.tramos for p in (tr.desde, tr.hasta) if p is not None]
    lo = min(xs) if xs else 0.0
    hi = max(xs) if xs else 0.0
    if any(tr.desde is None for tr in D.tramos):
        lo = lo - 60.0
    if any(tr.hasta is None for tr in D.tramos):
        hi = hi + 60.0
    return lo, hi, xs


def _verifica_tf(x, r: TransformadaF, trace: Trace, soporte, impulsos=()) -> None:
    from academic_core.domain.circuits.mathlab import laplace_inversa_parcial

    lo, hi = soporte[0], soporte[1]
    cortes = sorted(set([lo, hi] + [c for c in (soporte[2] if len(soporte) > 2 else [])
                                    if lo < c < hi]))
    tramos_num = []
    for a, b in zip(cortes, cortes[1:]):
        k = max(1, int((b - a) / 4))
        tramos_num.extend((a + (b - a) * j / k, a + (b - a) * (j + 1) / k) for j in range(k))
    peor = 0.0
    for fv in (0.13, 0.41, 0.77):
        re_n = im_n = 0.0
        for a, b in tramos_num:
            re_n += laplace_inversa_parcial._cuadratura(lambda u: x(u) * math.cos(2 * math.pi * fv * u), a, b)
            im_n -= laplace_inversa_parcial._cuadratura(lambda u: x(u) * math.sin(2 * math.pi * fv * u), a, b)
        for imp in impulsos:
            A = float(mvexpr_evaluacion_especiales.valor_real(imp.area, {}))
            z = A * (2j * math.pi * fv) ** imp.orden * complex(
                math.cos(2 * math.pi * fv * imp.posicion.x), -math.sin(2 * math.pi * fv * imp.posicion.x))
            re_n += z.real
            im_n += z.imag
        re_e = mvexpr_evaluacion_especiales.valor_real(r.re, {"f": fv})
        im_e = mvexpr_evaluacion_especiales.valor_real(r.im, {"f": fv})
        if re_e is None or im_e is None:
            raise _error("DISCREPANT", "la transformada no se puede evaluar")
        peor = max(peor, abs(re_e - re_n), abs(im_e - im_n))
    if peor > 1e-6:
        raise _error("DISCREPANT", f"X(f) frente a la cuadratura: desviación {peor:.3g}")
    trace.verificacion("fourier.tf_cuadratura", f"X(f) frente a ∫x(t)e^(−i2πft)dt por "
                       f"cuadratura en 3 frecuencias (desviación {peor:.2g})",
                       why="la definición calculada por otro camino")
