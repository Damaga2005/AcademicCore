# SPDX-License-Identifier: MIT
"""ML-8 (§4.5): transformada z unilateral, inversa y ecuaciones en diferencias.

Directa (x[n] causal, n ≥ 0): cada término c·nᵏ·ρⁿ·{1, cos βn, sen βn} sale de

    Z{ρⁿ} = z/(z − ρ),
    Z{ρⁿcos βn} = z(z − ρcos β)/(z² − 2ρz·cos β + ρ²),
    Z{ρⁿsen βn} = zρ·sen β/(z² − 2ρz·cos β + ρ²),
    Z{nᵏ·x[n]} = (−z·d/dz)ᵏ X(z),

más δ[n − k] → z^{−k} y x[n]·u[n − k] → z^{−k}·Z{x[n + k]}. Región: |z| > máx ρ.

Inversa (secuencia causal, |z| > el polo de mayor módulo): fracciones simples de
X(z)/z sobre ℚ y la tabla: z/(z − p)ᵏ ↔ C(n, k−1)·p^{n−k+1}; pares complejos
ρ^{±iθ} ↔ ρⁿcos θn, ρⁿsen θn; z^{1−k} ↔ δ[n − k + 1].

Ecuaciones en diferencias Σ aₖ·y[n − k] = Σ bₖ·x[n − k] con y[−1], y[−2]… dados:
Z{y[n − k]} = z^{−k}Y + Σⱼ y[−j]·z^{j−k}; H(z) = B(z)/A(z) y h[n] = Z⁻¹{H}.

Comprobación: la inversa se compara con la división larga de X(z) en potencias de
z⁻¹ (x[0], x[1]… exactos); la solución de la ecuación, con la recurrencia iterada.

Spec: MATH_LAB ML-8 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: prepara, z_termino, DirectaZ, transformada, racional_txt, InversaZ, inversa, Diferencias, diferencias.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import laplace_base
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa
from academic_core.domain.circuits.mathlab import laplace_inversa_parcial
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.cociente_ordenado import cociente
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

limpio = Q.limpio
Z = "z"


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _bonito(e):
    from academic_core.domain.circuits.mathlab import fourier as FO

    return FO._bonito(e)


def prepara(texto: str) -> str:
    texto = texto.replace("δ", "delta").replace("**", "^")
    texto = re.sub(r"(?<![A-Za-z_])(u|H)\s*[\[(]", "heaviside(", texto)
    texto = re.sub(r"delta\s*\[", "delta(", texto)
    texto = re.sub(r"\[", "(", texto).replace("]", ")")
    return mvexpr_parser.normaliza_entrada(texto)


def _negativas(e: expresiones_ast.Expr, n: str) -> expresiones_ast.Expr:
    """(−a)ⁿ → aⁿ·cos(πn): base negativa como oscilación."""
    if isinstance(e, expresiones_ast.Pow) and mvexpr_walk.depends(e.exponent, n) and not mvexpr_walk.depends(e.base, n):
        b = mvexpr_evaluacion_especiales.valor_real(e.base, {})
        if b is not None and b < 0:
            pos = limpio(expresiones_ast.Neg(e.base))
            return expresiones_ast.Mul(expresiones_ast.Pow(pos, e.exponent),
                          expresiones_ast.Call("cos", (limpio(expresiones_ast.Mul(expresiones_ast.Const("pi"), e.exponent)),)))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_negativas(e.left, n), _negativas(e.right, n))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_negativas(e.arg, n))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_negativas(e.base, n), e.exponent)
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_negativas(a, n) for a in e.args))
    return e


def _rho_de(alfa: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """e^α, con e^{ln a} = a."""
    if isinstance(alfa, expresiones_ast.Call) and alfa.name == "ln":
        return alfa.args[0]
    return _bonito(expresiones_ast.Call("exp", (alfa,)))


def z_termino(x: Q.Termino) -> expresiones_ast.Expr:
    """Z{c·nᵏ·e^{αn}·f(βn)} como expresión racional en z."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    z = expresiones_ast.Sym(Z)
    rho = _rho_de(x.alfa)
    if x.tipo == "1":
        X = expresiones_ast.Div(z, expresiones_ast.Sub(z, rho))
    else:
        cb = limpio(expresiones_ast.Call("cos", (x.beta,)))
        sb = limpio(expresiones_ast.Call("sin", (x.beta,)))
        den = expresiones_ast.Add(expresiones_ast.Sub(expresiones_ast.Pow(z, expresiones_ast.Num(2)), expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(2), rho), expresiones_ast.Mul(z, cb))),
                     expresiones_ast.Pow(rho, expresiones_ast.Num(2)))
        if x.tipo == "cos":
            X = expresiones_ast.Div(expresiones_ast.Mul(z, expresiones_ast.Sub(z, expresiones_ast.Mul(rho, cb))), den)
        else:
            X = expresiones_ast.Div(expresiones_ast.Mul(expresiones_ast.Mul(z, rho), sb), den)
    for _ in range(x.n):
        X = expresiones_ast.Neg(expresiones_ast.Mul(z, DM.differentiate(X, Z)))
    return _bonito(expresiones_ast.Mul(x.coef, X))


@dataclass
class DirectaZ:
    X: expresiones_ast.Expr
    radio: float | None
    radio_txt: str
    rhos: tuple = ()                 # los ρ de cada término: con parámetros, el radio depende de ellos

    def expr(self) -> expresiones_ast.Expr:
        return ordenada(self.X)

    def texto(self) -> str:
        return f"X(z) = {racional_txt(self.X)}; región de convergencia: {self.radio_txt}"


def _terminos(e: expresiones_ast.Expr) -> list[expresiones_ast.Expr]:
    out = []

    def aplana(nd, signo):
        if isinstance(nd, expresiones_ast.Add):
            aplana(nd.left, signo)
            aplana(nd.right, signo)
        elif isinstance(nd, expresiones_ast.Sub):
            aplana(nd.left, signo)
            aplana(nd.right, -signo)
        elif isinstance(nd, expresiones_ast.Neg):
            aplana(nd.arg, -signo)
        else:
            out.append(nd if signo > 0 else expresiones_ast.Neg(nd))
    aplana(e, 1)
    return out


def _factores(e: expresiones_ast.Expr) -> tuple[list, list, list, int]:
    """(deltas, escalones, resto, signo) de un término producto."""
    deltas, escalones, resto = [], [], []
    signo = 1

    def recorre(nd):
        nonlocal signo
        if isinstance(nd, expresiones_ast.Mul):
            recorre(nd.left)
            recorre(nd.right)
        elif isinstance(nd, expresiones_ast.Neg):
            signo = -signo
            recorre(nd.arg)
        elif isinstance(nd, expresiones_ast.Call) and nd.name == "delta":
            deltas.append(nd.args[0])
        elif isinstance(nd, expresiones_ast.Call) and nd.name == "heaviside":
            escalones.append(nd.args[0])
        else:
            resto.append(nd)
    if isinstance(e, expresiones_ast.Div):
        recorre(e.left)
        resto.append(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), e.right))
    else:
        recorre(e)
    return deltas, escalones, resto, signo


def _desfase(arg: expresiones_ast.Expr, n: str) -> int:
    lin = Q._lineal(arg, n)
    if lin is None or mvexpr_valor_exacto.exact_value(lin[0]) != 1:
        raise _no(f"«{mvexpr_presentacion.text(arg)}»: solo desplazamientos n − k")
    k = mvexpr_valor_exacto.exact_value(limpio(expresiones_ast.Neg(lin[1])))
    if k is None or Fraction(k).denominator != 1:
        raise _no(f"«{mvexpr_presentacion.text(arg)}»: el desplazamiento tiene que ser entero")
    return int(k)


def transformada(texto: str, n: str = "n", trace: Trace | None = None) -> DirectaZ:
    trace = trace if trace is not None else Trace()
    e = laplace_directa._expande(mvexpr_parser.parse(prepara(texto)))
    z = expresiones_ast.Sym(Z)
    total = None
    radio = None
    rhos: list[expresiones_ast.Expr] = []
    for term in _terminos(e):
        deltas, escalones, resto, signo = _factores(term)
        g = expresiones_ast.Num(Fraction(signo))
        for r in resto:
            g = expresiones_ast.Mul(g, r)
        g = _negativas(limpio(g), n)
        if deltas:
            if len(deltas) > 1:
                raise _no("producto de dos deltas")
            k = _desfase(deltas[0], n)
            if k < 0:
                continue                     # fuera de n ≥ 0 (unilateral)
            c = limpio(mvexpr_walk.substitute(g, n, expresiones_ast.Num(Fraction(k))))
            for a in escalones:
                if (mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(a, n, expresiones_ast.Num(Fraction(k))), {}) or 0) < 0:
                    c = expresiones_ast.Num(Fraction(0))
            X = _bonito(expresiones_ast.Mul(c, expresiones_ast.Pow(z, expresiones_ast.Num(Fraction(-k)))))
            trace.regla("z.delta", f"δ[{n} − {k}] → z^(−{k})", why="definición")
        else:
            k = max([_desfase(a, n) for a in escalones] + [0])
            ts = Q.leer(mvexpr_walk.substitute(g, n, expresiones_ast.Sym("t")), "t")
            if k:
                ts = Q.desplaza(ts, expresiones_ast.Num(Fraction(k)))
            X = None
            for x in ts:
                Xi = z_termino(x)
                X = Xi if X is None else expresiones_ast.Add(X, Xi)
                rhos.append(_rho_de(x.alfa))
                rv = mvexpr_evaluacion_especiales.valor_real(rhos[-1], {})
                if rv is not None and (radio is None or abs(rv) > radio):
                    radio = abs(rv)
            if X is None:
                continue
            if k:
                X = expresiones_ast.Mul(expresiones_ast.Pow(z, expresiones_ast.Num(Fraction(-k))), X)
                trace.regla("z.retardo", f"x[{n}]·u[{n} − {k}] → z^(−{k})·Z{{x[{n} + {k}]}}",
                            why="desplazamiento en el tiempo")
        total = X if total is None else expresiones_ast.Add(total, X)
    X = _bonito(total) if total is not None else expresiones_ast.Num(Fraction(0))
    simb = [f"|{mvexpr_presentacion.text(p)}|" for p in rhos if mvexpr_walk.variables(p)]
    cotas = ([] if radio is None else [_txt_num(radio)]) + list(dict.fromkeys(simb))
    txt = "todo z ≠ 0" if not cotas else f"|z| > {cotas[0]}" if len(cotas) == 1 else f"|z| > máx({', '.join(cotas)})"
    r = DirectaZ(X, radio, txt, tuple(rhos))
    trace.regla("z.directa", r.texto(), why="tabla: Z{ρⁿ} = z/(z − ρ), Z{ρⁿcos βn}, "
                "Z{ρⁿsen βn} y Z{nᵏx[n]} = (−z·d/dz)ᵏX(z)")
    _verifica_directa(e, n, r, trace)
    return r


def ordenada(X: expresiones_ast.Expr, var: str = Z) -> expresiones_ast.Expr:
    """X(z) escrita como N(z)/D(z), también con parámetros; si no es racional, como está."""
    R = laplace_base._racional(X)
    n_e, d_e = (R.left, R.right) if isinstance(R, expresiones_ast.Div) else (R, expresiones_ast.Num(Fraction(1)))
    try:
        num, den = laplace_inversa._coefs(n_e, var), laplace_inversa._coefs(d_e, var)
    except UnsupportedError:
        return X
    return cociente(num, laplace_base._como_q(den) or den, var)


def racional_txt(X: expresiones_ast.Expr, var: str = Z) -> str:
    """N(z)/D(z) en potencias decrecientes con coeficientes enteros si se puede."""
    try:
        num, den = laplace_inversa._num_den(mvexpr_walk.substitute(X, var, expresiones_ast.Sym("s")), "s")
    except Exception:  # noqa: BLE001
        return mvexpr_presentacion.text(ordenada(X, var))
    fr = laplace_base.Fraccion(expresiones_ast.Num(Fraction(0)), num, den)
    d = laplace_directa.Directa([fr], None, "", None)
    try:
        partes = d.agrupada_texto()
    except Exception:  # noqa: BLE001
        return mvexpr_presentacion.text(X)
    if not partes:
        return "0"
    return re.sub(r"\bs\b", var, partes[0][1])             # la s de «sqrt» y «sin» no es la variable


def _txt_num(v: float) -> str:
    q = Fraction(v).limit_denominator(1000)
    return str(q) if abs(float(q) - v) < 1e-12 else f"{v:.10g}"


def _valor_x(e: expresiones_ast.Expr, n: str, k: int, env: dict | None = None) -> float:
    """x[k] evaluando escalones y deltas discretos."""
    def ev(nd):
        if isinstance(nd, expresiones_ast.Call) and nd.name == "delta":
            v = mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(nd.args[0], n, expresiones_ast.Num(Fraction(k))), {})
            return expresiones_ast.Num(Fraction(1 if v is not None and abs(v) < 1e-12 else 0))
        if isinstance(nd, expresiones_ast.Call) and nd.name == "heaviside":
            v = mvexpr_evaluacion_especiales.valor_real(mvexpr_walk.substitute(nd.args[0], n, expresiones_ast.Num(Fraction(k))), {})
            return expresiones_ast.Num(Fraction(1 if v is not None and v >= 0 else 0))
        if isinstance(nd, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(nd)(ev(nd.left), ev(nd.right))
        if isinstance(nd, expresiones_ast.Neg):
            return expresiones_ast.Neg(ev(nd.arg))
        if isinstance(nd, expresiones_ast.Pow):
            return expresiones_ast.Pow(ev(nd.base), ev(nd.exponent))
        if isinstance(nd, expresiones_ast.Call):
            return expresiones_ast.Call(nd.name, tuple(ev(a) for a in nd.args))
        return nd
    v = mvexpr_evaluacion_especiales.valor_real(ev(e), {**(env or {}), n: k})
    return float(v) if v is not None else float("nan")


def _verifica_directa(e, n, r: DirectaZ, trace) -> None:
    """Σ x[k]·z^{−k} hasta converger, en dos z reales de la región."""
    X = r.expr()
    params = sorted((mvexpr_walk.variables(e) | mvexpr_walk.variables(X)) - {n, Z})
    env = {p: 0.7 + 0.4 * i for i, p in enumerate(params)}
    radios = [mvexpr_evaluacion_especiales.valor_real(p, env) for p in r.rhos]
    base = max((abs(float(v)) for v in radios if v is not None), default=1.0)
    peor = 0.0
    for zv in (base * 1.7 + 0.5, base * 3.1 + 1.0):
        suma = 0.0
        cota = base / zv
        for k in range(0, 2000):
            xk = _valor_x(e, n, k, env)
            term = xk * zv ** (-k)
            suma += term
            if k > 30 and (k + 1) ** 4 * cota ** k < 1e-18:
                break           # la cola está acotada por C·k⁴·(ρ/|z|)^k
        ex = mvexpr_evaluacion_especiales.valor_real(X, {**env, Z: zv})
        if ex is None:
            raise _error("DISCREPANT", "X(z) no evaluable")
        peor = max(peor, abs(ex - suma) / max(1.0, abs(ex)))
    if peor > 1e-9:
        raise _error("DISCREPANT", f"X(z) frente a Σx[n]z^(−n): desviación {peor:.3g}")
    trace.verificacion("z.serie", f"X(z) frente a la serie Σ x[n]·z^(−n) sumada en dos z "
                       f"de la región (desviación {peor:.2g})", why="la definición")


# ---------------------------------------------------------------------------
# inversa
# ---------------------------------------------------------------------------


def _binomial_n(k: int, n: str) -> expresiones_ast.Expr:
    """C(n, k) como polinomio en n."""
    e: expresiones_ast.Expr = expresiones_ast.Num(Fraction(1))
    for j in range(k):
        e = expresiones_ast.Mul(e, expresiones_ast.Sub(expresiones_ast.Sym(n), expresiones_ast.Num(Fraction(j))))
    return limpio(expresiones_ast.Div(e, expresiones_ast.Num(Fraction(math.factorial(k)))))


@dataclass
class InversaZ:
    x: expresiones_ast.Expr
    deltas: list           # [(k, c)]
    polos: str

    def texto(self, n: str = "n") -> str:
        partes = []
        if not Q.es_cero(self.x):
            partes.append(f"({mvexpr_presentacion.pretty(self.x)})·u[{n}]")
        for k, c in self.deltas:
            d = f"δ[{n}]" if k == 0 else f"δ[{n} − {k}]"
            partes.append(d if mvexpr_valor_exacto.exact_value(c) == 1 else f"{mvexpr_presentacion.pretty(c)}·{d}")
        return f"x[{n}] = " + (" + ".join(partes) if partes else "0") + f" (causal; {self.polos})"

    def valor(self, k: int, n: str = "n") -> float:
        v = 0.0
        if k >= 0 and not Q.es_cero(self.x):
            w = mvexpr_evaluacion_especiales.valor_real(self.x, {n: k})
            v += float(w) if w is not None else float("nan")
        for j, c in self.deltas:
            if j == k:
                v += float(mvexpr_evaluacion_especiales.valor_real(c, {}))
        return v


def inversa(X: expresiones_ast.Expr | str, n: str = "n", trace: Trace | None = None) -> InversaZ:
    from academic_core.domain.circuits.mathlab import factores_bloques

    trace = trace if trace is not None else Trace()
    if isinstance(X, str):
        X = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(X))
    num, den = laplace_inversa._num_den(mvexpr_walk.substitute(X, Z, expresiones_ast.Sym("s")), "s")
    # X(z)/z: el denominador se multiplica por z
    den_z = factores_bloques._p_mul(list(den), [Fraction(0), Fraction(1)])
    entera, simples = laplace_inversa_parcial.simples(num, den_z)
    if any(not Q.es_cero(c) for c in entera):
        raise _error("INTERNAL", "X(z)/z con parte entera: no debería pasar")
    N = expresiones_ast.Sym(n)
    x_total: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    deltas: dict[int, expresiones_ast.Expr] = {}
    polos = []
    for f in simples:
        if len(f.q) == 2:
            p = -f.q[0]
            A = f.A[0]
            if p == 0:
                # A/z^k · z = A·z^{1−k} ↔ A·δ[n − (k − 1)]
                deltas[f.k - 1] = limpio(expresiones_ast.Add(deltas.get(f.k - 1, expresiones_ast.Num(Fraction(0))), A))
                continue
            polos.append(str(p))
            term = expresiones_ast.Mul(A, expresiones_ast.Mul(_binomial_n(f.k - 1, n),
                                    expresiones_ast.Pow(Q.num(p), limpio(expresiones_ast.Sub(N, expresiones_ast.Num(Fraction(f.k - 1)))))))
            x_total = expresiones_ast.Add(x_total, term)
        else:
            if f.k > 1:
                term, desc = _par_repetido(f, n)
                polos.append(desc)
                x_total = expresiones_ast.Add(x_total, term)
                continue
            c0, b = f.q[0], f.q[1]
            disc = b * b - 4 * c0
            B = f.A[1] if len(f.A) > 1 else expresiones_ast.Num(Fraction(0))
            C = f.A[0]
            if disc < 0:
                rho = limpio(expresiones_ast.Root(2, Q.num(c0)))
                cos_t = limpio(expresiones_ast.Div(Q.num(-b / 2), rho))
                theta = _angulo(cos_t)
                sin_t = limpio(expresiones_ast.Call("sin", (theta,)))
                polos.append(f"{mvexpr_presentacion.text(rho)}·e^(±i·{mvexpr_presentacion.text(theta)})")
                # (B z + C)·z/q = B·z(z − ρcos θ) + (C + Bρcos θ)·z
                D = limpio(expresiones_ast.Add(C, expresiones_ast.Mul(B, expresiones_ast.Mul(rho, cos_t))))
                rn = expresiones_ast.Pow(rho, N)
                term = expresiones_ast.Mul(rn, expresiones_ast.Add(expresiones_ast.Mul(B, expresiones_ast.Call("cos", (expresiones_ast.Mul(theta, N),))),
                                         expresiones_ast.Mul(expresiones_ast.Div(D, expresiones_ast.Mul(rho, sin_t)),
                                                expresiones_ast.Call("sin", (expresiones_ast.Mul(theta, N),)))))
                x_total = expresiones_ast.Add(x_total, term)
            else:
                # raíces reales irracionales p₁, p₂: residuos (B·pᵢ + C)/(pᵢ − pⱼ)
                r = limpio(expresiones_ast.Root(2, Q.num(disc)))
                p1 = limpio(expresiones_ast.Div(expresiones_ast.Add(Q.num(-b), r), expresiones_ast.Num(2)))
                p2 = limpio(expresiones_ast.Div(expresiones_ast.Sub(Q.num(-b), r), expresiones_ast.Num(2)))
                polos.append(f"{mvexpr_presentacion.text(p1)}, {mvexpr_presentacion.text(p2)}")
                for pi_, pj in ((p1, p2), (p2, p1)):
                    res = _bonito(expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Mul(B, pi_), C), expresiones_ast.Sub(pi_, pj)))
                    x_total = expresiones_ast.Add(x_total, expresiones_ast.Mul(res, expresiones_ast.Pow(pi_, N)))
    x = _bonito(x_total)
    r = InversaZ(x, sorted(deltas.items()), "polos: " + (", ".join(polos) or "solo en 0"))
    trace.regla("z.inversa", r.texto(n), why="fracciones simples de X(z)/z y la tabla "
                "z/(z − p)ᵏ ↔ C(n, k−1)·p^(n−k+1), pares complejos ↔ ρⁿcos θn, ρⁿsen θn")
    _verifica_inversa(num, den, r, n, trace)
    return r


def _serie_z(num: list, den: list, m: int) -> list:
    """x[0..m−1] de z·num(z)/den(z) = Σ x[n]z^{−n} (división larga exacta)."""
    zn = [expresiones_ast.Num(Fraction(0))] + list(num)            # z·num
    D = list(den)
    d = len(D) - 1
    N = list(zn) + [expresiones_ast.Num(Fraction(0))] * (d + m + 2)
    # coeficientes desde la potencia más alta: x[k] es el de z^{−k}
    grado_n = len(zn) - 1
    alto = [N[grado_n - i] if grado_n - i >= 0 else expresiones_ast.Num(Fraction(0))
            for i in range(grado_n + m + d + 1)]
    Dh = list(reversed(D))                             # D[d], D[d−1], …
    salida = []
    resto = alto
    desfase = d - grado_n                               # x[n] = 0 para n < desfase
    for k in range(m):
        idx = k - desfase
        if idx < 0:
            salida.append(expresiones_ast.Num(Fraction(0)))
            continue
        c = limpio(expresiones_ast.Div(resto[idx], Q.num(Dh[0])))
        salida.append(c)
        for j in range(1, len(Dh)):
            if idx + j < len(resto):
                resto[idx + j] = limpio(expresiones_ast.Sub(resto[idx + j], expresiones_ast.Mul(c, Q.num(Dh[j]))))
    return salida


def _par_repetido(f, n: str):
    """z·(Bz + C)/qᵏ con q cuadrático irreducible repetido: x[n] = Σⱼ nʲ·(aⱼ·φ₁ + bⱼ·φ₂)
    con φ = ρⁿcos θn, ρⁿsen θn (o p₁ⁿ, p₂ⁿ si las raíces son reales); los 2k
    coeficientes salen de x[0], …, x[2k − 1] (división larga) por un sistema exacto."""
    from academic_core.domain.circuits.mathlab import factores_bloques
    from academic_core.domain.circuits.mathlab import contorno as CO

    c0, b = f.q[0], f.q[1]
    disc = b * b - 4 * c0
    N = expresiones_ast.Sym(n)
    if disc < 0:
        rho = limpio(expresiones_ast.Root(2, Q.num(c0)))
        theta = _angulo(limpio(expresiones_ast.Div(Q.num(-b / 2), rho)))
        fases = [expresiones_ast.Mul(expresiones_ast.Pow(rho, N), expresiones_ast.Call("cos", (expresiones_ast.Mul(theta, N),))),
                 expresiones_ast.Mul(expresiones_ast.Pow(rho, N), expresiones_ast.Call("sin", (expresiones_ast.Mul(theta, N),)))]
        desc = f"{mvexpr_presentacion.text(rho)}·e^(±i·{mvexpr_presentacion.text(theta)}) (multiplicidad {f.k})"
    else:
        r = limpio(expresiones_ast.Root(2, Q.num(disc)))
        p1 = limpio(expresiones_ast.Div(expresiones_ast.Add(Q.num(-b), r), expresiones_ast.Num(2)))
        p2 = limpio(expresiones_ast.Div(expresiones_ast.Sub(Q.num(-b), r), expresiones_ast.Num(2)))
        fases = [expresiones_ast.Pow(p1, N), expresiones_ast.Pow(p2, N)]
        desc = f"{mvexpr_presentacion.text(p1)}, {mvexpr_presentacion.text(p2)} (multiplicidad {f.k})"
    base = []
    for j in range(f.k):
        for ph in fases:
            base.append(expresiones_ast.Mul(expresiones_ast.Pow(N, expresiones_ast.Num(Fraction(j))), ph) if j else ph)
    q = [Fraction(1)]
    for _ in range(f.k):
        q = factores_bloques._p_mul(q, f.q)
    numA = list(f.A) + [expresiones_ast.Num(Fraction(0))] * (2 - len(f.A))
    m = 2 * f.k
    xs = _serie_z(numA, q, m)
    M = [[_bonito(mvexpr_walk.substitute(phi, n, expresiones_ast.Num(Fraction(k)))) for phi in base] for k in range(m)]
    coef = CO._gauss_simbolico(M, xs)
    term = None
    for c, phi in zip(coef, base):
        t_ = expresiones_ast.Mul(c, phi)
        term = t_ if term is None else expresiones_ast.Add(term, t_)
    return _bonito(term), desc


def _angulo(c: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_integrando

    try:
        notable = multiple_integrando._angulo_notable("acos", c)
    except Exception:  # noqa: BLE001
        notable = None
    return notable if notable is not None else expresiones_ast.Call("acos", (c,))


def _verifica_inversa(num, den, r: InversaZ, n, trace) -> None:
    """División larga de num(z)/den(z) en potencias de z⁻¹."""
    numf = [float(mvexpr_evaluacion_especiales.valor_real(c, {})) for c in num]
    denf = [float(c) for c in den]
    grado = len(denf) - 1
    # x[k] = coeficiente de z^{−k}: numf como serie en z⁻¹
    N_ = list(reversed(numf)) + [0.0] * 40
    D_ = list(reversed(denf))
    desplaz = grado - (len(numf) - 1)
    coefs = []
    resto = N_[:]
    for k in range(30):
        c = resto[k] / D_[0] if k < len(resto) else 0.0
        coefs.append(c)
        for j in range(1, len(D_)):
            if k + j < len(resto):
                resto[k + j] -= c * D_[j]
    peor = 0.0
    for k in range(25):
        idx = k - desplaz
        esperado = coefs[idx] if 0 <= idx < len(coefs) else 0.0
        obtenido = r.valor(k, n)
        peor = max(peor, abs(esperado - obtenido) / max(1.0, abs(esperado)))
    if peor > 1e-8:
        raise _error("DISCREPANT", f"x[n] frente a la división larga: desviación {peor:.3g}")
    trace.verificacion("z.division", f"x[0]…x[24] coinciden con la división larga de X(z) "
                       f"(desviación {peor:.2g})", why="X(z) = Σ x[n]·z^(−n)")


# ---------------------------------------------------------------------------
# ecuaciones en diferencias
# ---------------------------------------------------------------------------


@dataclass
class Diferencias:
    H: expresiones_ast.Expr
    h: InversaZ
    y: InversaZ | None

    def texto(self, n: str = "n") -> str:
        t = f"H(z) = {racional_txt(self.H)}; h: {self.h.texto(n).replace('x[', 'h[', 1)}"
        if self.y is not None:
            t += f"; y: {self.y.texto(n).replace('x[', 'y[', 1)}"
        return t


def diferencias(ecuacion: str, x: str | None = None, iniciales: dict | None = None,
                n: str = "n", trace: Trace | None = None) -> Diferencias:
    """«y[n] - 5/6*y[n-1] + 1/6*y[n-2] = x[n] + x[n-1]»; iniciales = {-1: y[−1], …}."""
    trace = trace if trace is not None else Trace()
    iniciales = {int(k): mvexpr_parser.parse(str(v)) for k, v in (iniciales or {}).items()}
    lhs, rhs = ecuacion.split("=", 1) if "=" in ecuacion else (ecuacion, "0")

    def coefs_de(texto, nombre):
        texto = texto.replace(" ", "")
        out: dict[int, expresiones_ast.Expr] = {}
        resto = texto
        for m in re.finditer(nombre + r"\[" + n + r"(?:([+-])(\d+))?\]", texto):
            k = int(m.group(2)) if m.group(2) else 0
            if m.group(1) == "+":
                raise _no("solo retardos y[n − k] (k ≥ 0)")
            simb = f"{nombre.upper()}{k}__"
            resto = resto.replace(m.group(0), simb)
        e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(resto)) if resto else expresiones_ast.Num(Fraction(0))
        from academic_core.domain.circuits.mathlab import derive_mv as DM
        for v in sorted(mvexpr_walk.variables(e)):
            if v.startswith(nombre.upper()) and v.endswith("__"):
                k = int(v[1:-2])
                out[k] = limpio(DM.differentiate(e, v))
        libre = e
        for v in mvexpr_walk.variables(e):
            if v.startswith(nombre.upper()) and v.endswith("__"):
                libre = mvexpr_walk.substitute(libre, v, expresiones_ast.Num(Fraction(0)))
        return out, limpio(libre)

    a, libre_l = coefs_de(lhs, "y")
    b, libre_r = coefs_de(rhs, "x")
    if not a:
        raise _error("BAD_INPUT", "la ecuación no tiene términos y[n − k]")
    K = max(list(a) + list(b) + [0])
    aq = [Fraction(mvexpr_valor_exacto.exact_value(a.get(k, expresiones_ast.Num(0))) or 0) for k in range(K + 1)]
    bq = [Fraction(mvexpr_valor_exacto.exact_value(b.get(k, expresiones_ast.Num(0))) or 0) for k in range(K + 1)]
    # A(z)·z^K y B(z)·z^K como polinomios en z (grado bajo a alto)
    Az = [aq[K - j] for j in range(K + 1)]
    Bz = [bq[K - j] for j in range(K + 1)]
    z = expresiones_ast.Sym(Z)
    H = _bonito(expresiones_ast.Div(laplace_base._q_a_expr(Bz, Z), laplace_base._q_a_expr(Az, Z)))
    trace.regla("z.H", f"H(z) = B(z)/A(z) = {mvexpr_presentacion.text(H)}",
                why="Z{y[n − k]} = z^(−k)·Y(z) con condiciones nulas")
    h = inversa(H, n, trace) if any(Bz) else InversaZ(expresiones_ast.Num(0), [], "")
    y = None
    if x is not None or iniciales:
        # Y(z) = [B(z)·X(z) + I(z)]/A(z); I(z) = −Σₖ aₖ·Σⱼ₌₁ᵏ y[−j]·z^{j−k}
        I = expresiones_ast.Num(Fraction(0))
        for k in range(1, K + 1):
            for j in range(1, k + 1):
                if j in (-q for q in iniciales):
                    pass
                yj = iniciales.get(-j, expresiones_ast.Num(Fraction(0)))
                I = expresiones_ast.Sub(I, expresiones_ast.Mul(expresiones_ast.Mul(Q.num(aq[k]), yj),
                                     expresiones_ast.Pow(z, expresiones_ast.Num(Fraction(j - k)))))
        Xz = transformada(x, n, Trace()).X if x is not None else expresiones_ast.Num(Fraction(0))
        Bpol = laplace_base._q_a_expr(Bz, Z)
        Apol = laplace_base._q_a_expr(Az, Z)
        Y = _bonito(expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Mul(expresiones_ast.Div(Bpol, expresiones_ast.Pow(z, expresiones_ast.Num(K))), Xz), I),
                           expresiones_ast.Div(Apol, expresiones_ast.Pow(z, expresiones_ast.Num(K)))))
        trace.regla("z.Y", f"Y(z) = [B·X + I]/A = {mvexpr_presentacion.text(Y)}",
                    why="Z{y[n − k]} = z^(−k)Y(z) + Σ y[−j]·z^(j−k) (unilateral)")
        y = inversa(Y, n, trace)
        _verifica_recurrencia(aq, bq, x, iniciales, y, n, trace)
    return Diferencias(H, h, y)


def _verifica_recurrencia(aq, bq, x, iniciales, y: InversaZ, n, trace) -> None:
    K = len(aq) - 1
    xe = laplace_directa._expande(mvexpr_parser.parse(prepara(x))) if x is not None else None

    def xv(k):
        if xe is None or k < 0:
            return 0.0
        return _valor_x(xe, n, k)
    ys: dict[int, float] = {-j: float(mvexpr_evaluacion_especiales.valor_real(v, {})) for j, v in
                            ((-k, v) for k, v in iniciales.items())}
    ys = {k: float(mvexpr_evaluacion_especiales.valor_real(v, {})) for k, v in iniciales.items()}
    peor = 0.0
    for k in range(0, 25):
        acc = sum(bq[j] * xv(k - j) for j in range(K + 1))
        acc -= sum(aq[j] * ys.get(k - j, 0.0) for j in range(1, K + 1))
        ys[k] = acc / aq[0]
        peor = max(peor, abs(ys[k] - y.valor(k, n)) / max(1.0, abs(ys[k])))
    if peor > 1e-8:
        raise _error("DISCREPANT", f"y[n] frente a la recurrencia: desviación {peor:.3g}")
    trace.verificacion("z.recurrencia", f"y[0]…y[24] coinciden con la recurrencia iterada "
                       f"(desviación {peor:.2g})", why="la ecuación misma, paso a paso")
