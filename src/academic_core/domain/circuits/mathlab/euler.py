# SPDX-License-Identifier: MIT
"""Sustituciones de Euler para integrales irracionales (ML-25).

Cubre integrandas ``R(x, √Q(x))`` con ``Q = a·x² + b·x + c`` de coeficientes
racionales. Las tres formas clásicas racionalizan el integrando:

1. ``a > 0`` y ``√a`` racional: ``√Q = t − √a·x``;
2. ``c > 0`` y ``√c`` racional: ``√Q = t·x + √c``;
3. discriminante ``> 0`` y ``√D`` racional: ``√Q = t·(x − α)``.

Si ninguna de las tres da coeficientes racionales, se intentan las mismas formas
con el radical irracional: los coeficientes viven en una torre cuadrática y se
integran con aritmética exacta en ``euler_torres`` (para integrandas
``P(x)·(√Q)^±1`` con ``P`` polinómico; las formas 2 y 3 exigen además ``a > 0``).

Se integra la función racional resultante con el motor simbólico y se vuelve a
la variable original. El resultado solo se entrega si derivarlo reproduce la
integranda en puntos deterministas (segundo camino); si no, se falla cerrado.

Spec: MATH_LAB ML-25 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: integra.
"""
from __future__ import annotations

import dataclasses
from fractions import Fraction
from math import isqrt

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import UnsupportedError
from academic_core.domain.circuits.symbolic import derive as SD
from academic_core.domain.circuits.symbolic import expr as sx
from academic_core.domain.circuits.symbolic import integrate as SI
from academic_core.domain.circuits.symbolic import normal as SN

_T = mx.Sym("t")


def _num(q: Fraction) -> mx.Num:
    return mx.Num(Fraction(q))


def _raiz_racional(q: Fraction) -> Fraction | None:
    if q <= 0:
        return None
    n, d = isqrt(q.numerator), isqrt(q.denominator)
    return Fraction(n, d) if n * n == q.numerator and d * d == q.denominator else None


def _walk(e: mx.Expr):
    yield e
    if dataclasses.is_dataclass(e):
        for campo in dataclasses.fields(e):
            valor = getattr(e, campo.name)
            if isinstance(valor, mx.Expr):
                yield from _walk(valor)
            elif isinstance(valor, tuple):
                for elemento in valor:
                    if isinstance(elemento, mx.Expr):
                        yield from _walk(elemento)


def _contiene(e: mx.Expr, objetivo: mx.Expr) -> bool:
    return any(nodo == objetivo for nodo in _walk(e))


def _deriva(e: mx.Expr, var: str) -> mx.Expr:
    d, _ = SD.differentiate(mx.to_symbolic(e), var, SI.StepLog())
    return mx.from_symbolic(d)


def _map_expr(e: mx.Expr, fn) -> mx.Expr:
    """Aplica ``fn`` a cada nodo (de fuera hacia dentro), reconstruyendo el árbol."""
    cambio = fn(e)
    if cambio is not e:
        return cambio
    if not dataclasses.is_dataclass(e):
        return e
    args = {}
    for campo in dataclasses.fields(e):
        valor = getattr(e, campo.name)
        if isinstance(valor, mx.Expr):
            args[campo.name] = _map_expr(valor, fn)
        elif isinstance(valor, tuple):
            args[campo.name] = tuple(
                _map_expr(v, fn) if isinstance(v, mx.Expr) else v for v in valor)
        else:
            args[campo.name] = valor
    return type(e)(**args)


def _coefs(e: mx.Expr, var: str, nivel: int = 0) -> dict[int, Fraction]:
    """Coeficientes de un polinomio en ``var`` construido solo con racionales."""
    if nivel > 24:
        raise C.unsupported("el radicando es demasiado profundo para una cuadrática")
    if isinstance(e, mx.Num):
        return {0: e.value}
    if isinstance(e, mx.Sym):
        if e.name == var:
            return {1: Fraction(1)}
        raise C.unsupported(f"el radicando tiene el símbolo «{e.name}», no es racional")
    if isinstance(e, mx.Neg):
        return {k: -v for k, v in _coefs(e.arg, var, nivel + 1).items()}
    if isinstance(e, (mx.Add, mx.Sub)):
        out = dict(_coefs(e.left, var, nivel + 1))
        der = _coefs(e.right, var, nivel + 1)
        signo = -1 if isinstance(e, mx.Sub) else 1
        for k, v in der.items():
            out[k] = out.get(k, Fraction(0)) + signo * v
        return {k: v for k, v in out.items() if v}
    if isinstance(e, mx.Mul):
        out = {0: Fraction(1)}
        for factor in (e.left, e.right):
            other = _coefs(factor, var, nivel + 1)
            nuevo: dict[int, Fraction] = {}
            for i, ci in out.items():
                for j, cj in other.items():
                    nuevo[i + j] = nuevo.get(i + j, Fraction(0)) + ci * cj
            out = {k: v for k, v in nuevo.items() if v}
        return out
    if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num):
        n = e.exponent.value
        if n.denominator != 1 or not 0 <= n <= 2:
            raise C.unsupported("el radicando no es polinómico en la variable")
        base = _coefs(e.base, var, nivel + 1)
        out = {0: Fraction(1)}
        for _ in range(int(n)):
            nuevo: dict[int, Fraction] = {}
            for i, ci in out.items():
                for j, cj in base.items():
                    nuevo[i + j] = nuevo.get(i + j, Fraction(0)) + ci * cj
            out = {k: v for k, v in nuevo.items() if v}
        return out
    raise C.unsupported("el radicando no es polinómico con coeficientes racionales")


def _forma(f: mx.Expr, var: str):
    """Devuelve ``(radicando, a, b, c)`` o falla cerrado si no hay una sola √Q."""
    radicales = [n.radicand for n in _walk(f)
                 if isinstance(n, mx.Root) and n.degree == 2 and var in mx.variables(n.radicand)]
    if not radicales:
        raise C.unsupported("la integranda no contiene √ de una cuadrática en la variable")
    if any(r != radicales[0] for r in radicales):
        raise C.unsupported("hay varios radicales distintos: las sustituciones de Euler no los cubren")
    q = radicales[0]
    coefs = _coefs(q, var)
    if any(k > 2 for k in coefs):
        raise C.unsupported("el radicando no es cuadrático")
    a, b, c = coefs.get(2, Fraction(0)), coefs.get(1, Fraction(0)), coefs.get(0, Fraction(0))
    if a == 0:
        raise C.unsupported("el radicando es lineal; no hay sustitución de Euler")
    return q, a, b, c


def _sustitucion(q: mx.Expr, a: Fraction, b: Fraction, c: Fraction, var: str):
    """``(tipo, X(t), S(t), T(x), descripción)`` para la primera forma aplicable."""
    x = mx.Sym(var)
    raiz_q = mx.Root(2, q)
    # 1. a > 0 con √a racional
    u = _raiz_racional(a)
    if u is not None:
        X = mx.Div(mx.Sub(mx.Pow(_T, _num(Fraction(2))), _num(c)),
                   mx.Add(_num(b), mx.Mul(_num(2 * u), _T)))
        S = mx.Sub(_T, mx.Mul(_num(u), X))
        T = mx.Add(raiz_q, mx.Mul(_num(u), x))
        return 1, X, S, T, f"√Q = t − {u}·{var} (t = √Q + {u}·{var})"
    # 2. c > 0 con √c racional
    v = _raiz_racional(c)
    if v is not None:
        X = mx.Div(mx.Sub(_num(b), mx.Mul(_num(2 * v), _T)),
                   mx.Sub(mx.Pow(_T, _num(Fraction(2))), _num(a)))
        S = mx.Add(mx.Mul(_T, X), _num(v))
        T = mx.Div(mx.Sub(raiz_q, _num(v)), x)
        return 2, X, S, T, f"√Q = t·{var} + {v} (t = (√Q − {v})/{var})"
    # 3. raíces racionales
    d = b * b - 4 * a * c
    sd = _raiz_racional(d)
    if sd is not None:
        al = (-b + sd) / (2 * a)
        be = (-b - sd) / (2 * a)
        X = mx.Div(mx.Sub(mx.Mul(mx.Pow(_T, _num(Fraction(2))), _num(al)), _num(a * be)),
                   mx.Sub(mx.Pow(_T, _num(Fraction(2))), _num(a)))
        S = mx.Mul(_T, mx.Sub(X, _num(al)))
        T = mx.Div(raiz_q, mx.Sub(x, _num(al)))
        return 3, X, S, T, f"√Q = t·({var} − {al}) (t = √Q/({var} − {al}))"
    raise C.unsupported("ninguna de las tres sustituciones de Euler da coeficientes racionales")


def integra(fuente: str, var: str = "x", *, forma: int | None = None) -> dict:
    """Resuelve ``∫f dvar`` por una sustitución de Euler; devuelve la traza de datos.

    ``forma`` (1, 2 o 3) fuerza una forma concreta, aunque otra sea aplicable;
    es cómo se hace reachable públicamente cualquiera de las tres variantes.
    """
    f = mx.parse(fuente)
    parametros = sorted(mx.variables(f) - {var})
    if parametros:
        return _integra_con_escala(f, var, parametros, forma)
    q, a, b, c = _forma(f, var)
    if forma is not None:
        if forma not in (1, 2, 3):
            raise C.error("BAD_INPUT", "forma tiene que ser 1, 2 o 3")
        d = b * b - 4 * a * c
        aplicable = (a > 0 if forma == 1 else c > 0 if forma == 2 else d > 0)
        if not aplicable:
            raise C.unsupported(f"la forma {forma} no es aplicable a esta cuadrática")
        from academic_core.domain.circuits.mathlab import euler_torres
        return euler_torres.integra_irracional(f, var, a, b, c, q, forma=forma)
    try:
        tipo, X, S, T, desc = _sustitucion(q, a, b, c, var)
    except UnsupportedError as exc:
        # Ninguna forma da coeficientes racionales: se intenta la vía irracional,
        # con los coeficientes en la torre cuadrática que toque. Prioridad:
        # forma 1 si a > 0, después forma 2 si c > 0, después forma 3 si D > 0.
        if "ninguna de las tres" in str(exc):
            d = b * b - 4 * a * c
            candidatas = []
            if a > 0:
                candidatas.append(1)
            if c > 0:
                candidatas.append(2)
            if d > 0:
                candidatas.append(3)
            if not candidatas:
                raise
            from academic_core.domain.circuits.mathlab import euler_torres
            ultimo = None
            for forma in candidatas:
                try:
                    return euler_torres.integra_irracional(f, var, a, b, c, q, forma=forma)
                except UnsupportedError as fallo:
                    # cada forma se verifica por separado: probar otra no puede
                    # colar una primitiva sin comprobar. Si ninguna cierra, se
                    # falla cerrado con el último motivo.
                    ultimo = fallo
            raise ultimo
        raise

    def cambiar(nodo: mx.Expr):
        if isinstance(nodo, mx.Root) and nodo.degree == 2 and nodo.radicand == q:
            return S
        if isinstance(nodo, mx.Sym) and nodo.name == var:
            return X
        return nodo

    try:
        racional_mx = _map_expr(f, cambiar)
        dX = SD.differentiate(mx.to_symbolic(X), "t", SI.StepLog())[0]
        integ = sx.Mul(mx.to_symbolic(racional_mx), dX)
        integ, _ = SN.simplify(integ, "t")
        primitiva_t, _ = SI.integrate(integ, "t", SI.StepLog())
        vuelta = sx.substitute(primitiva_t, "t", mx.to_symbolic(T))
        vuelta, _ = SN.simplify(vuelta, var)
        if any(isinstance(n, sx.Sym) and n.name == "t" for n in _walk_sx(vuelta)):
            raise C.unsupported("la vuelta dejó la variable auxiliar t")
        derivada, _ = SD.differentiate(vuelta, var, SI.StepLog())
        d_mx = mx.from_symbolic(derivada)
        f_mx = mx.from_symbolic(mx.to_symbolic(f))
    except UnsupportedError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise C.unsupported(f"la sustitución de Euler no cerró: {type(exc).__name__}: {exc}") from exc

    ok, metodo, detalle = V.numeric_agreement(d_mx, f_mx, samples=16)
    if not ok:
        raise C.unsupported(f"la primitiva no se verifica derivando ({metodo}: {detalle})")
    texto = mx.pretty(mx.from_symbolic(vuelta))
    return {
        "tipo": tipo,
        "sustitucion": desc,
        "integrando": sx.text(integ),
        "primitiva": texto,
        "primitiva_texto": mx.text(mx.from_symbolic(vuelta)),
        "comprobacion": detalle,
    }


_U_ESCALA = (Fraction(3, 10), Fraction(17, 10), Fraction(-21, 10), Fraction(5, 2))
_P_ESCALA = (Fraction(1, 2), Fraction(2), Fraction(37, 10))


def _integra_con_escala(f: mx.Expr, var: str, parametros: list[str], forma) -> dict:
    """Un parámetro p > 0 de escala (2026-12-07, MIT 18.01SC «Hyperbolic Sine» d).

    Si p·f(p·u) no depende de p (f homogénea de grado −1 en (x, p), como
    1/√(a² + x²)), el cambio x = p·u lleva ∫f dx a ∫f|ₚ₌₁(u) du, que no tiene
    parámetros y se integra por Euler; la primitiva es G(x/p). La independencia
    se comprueba en una malla de (u, p) racionales y la primitiva final se
    verifica derivando en x para varios valores de p. Hipótesis declarada: p > 0
    (la que usa la solución oficial al escribir √(p²) = p). Cualquier otro caso
    —dos parámetros, o p·f(p·u) dependiente de p— falla cerrado.
    """
    if len(parametros) != 1:
        raise C.unsupported(f"parámetros {', '.join(parametros)}: solo se admite uno, de escala")
    p = parametros[0]
    escalada = mx.Mul(mx.Sym(p), mx.substitute(f, var, mx.Mul(mx.Sym(p), mx.Sym(var))))
    for u in _U_ESCALA:
        ref = mx.valor_real(escalada, {var: u, p: Fraction(1)})
        if ref is None:
            raise C.unsupported(f"el cambio {var} = {p}·u no se evalúa")
        for pv in _P_ESCALA:
            v = mx.valor_real(escalada, {var: u, p: pv})
            if v is None or abs(v - ref) > 1e-12 * max(1.0, abs(ref)):
                raise C.unsupported(
                    f"«{p}» no es un parámetro de escala: {p}·f({p}·u) depende de {p}")
    base = mx.substitute(f, p, mx.ONE)
    datos = integra(mx.text(base), var, forma=forma)
    G = mx.parse(datos["primitiva_texto"])
    vuelta = mx.substitute(G, var, mx.Div(mx.Sym(var), mx.Sym(p)))
    derivada = _deriva(vuelta, var)
    for pv in _P_ESCALA:
        ok, _metodo, detalle = V.numeric_agreement(mx.substitute(derivada, p, mx.Num(pv)),
                                                   mx.substitute(f, p, mx.Num(pv)), samples=16)
        if not ok:
            raise C.unsupported(f"la primitiva escalada no se verifica con {p} = {pv}: {detalle}")
    return {
        "tipo": datos["tipo"],
        "sustitucion": f"{var} = {p}·u ({p} > 0), y en u: {datos['sustitucion']}",
        "integrando": datos["integrando"],
        "primitiva": mx.pretty(vuelta),
        "primitiva_texto": mx.text(vuelta),
        "comprobacion": f"{detalle}; derivada comprobada con {p} ∈ "
                        f"{{{', '.join(str(x) for x in _P_ESCALA)}}}",
        "hipotesis": f"{p} > 0",
    }


def _walk_sx(e):
    yield e
    if dataclasses.is_dataclass(e):
        for campo in dataclasses.fields(e):
            valor = getattr(e, campo.name)
            if isinstance(valor, sx.Expr):
                yield from _walk_sx(valor)
            elif isinstance(valor, tuple):
                for elemento in valor:
                    if isinstance(elemento, sx.Expr):
                        yield from _walk_sx(elemento)
