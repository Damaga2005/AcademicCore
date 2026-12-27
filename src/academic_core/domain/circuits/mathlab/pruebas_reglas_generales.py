# SPDX-License-Identifier: MIT
"""Reglas formales adicionales del verificador de demostraciones (fuera de las 18 iniciales).

Todas las reglas re-derivan por vía exacta (aritmética entera / ``Fraction`` en ``ℚ[x]``
o tabla de verdad exhaustiva) y fallan cerrado ante cualquier contraejemplo o salida de
dominio. Nunca usan coma flotante ni aceptan el ``despues`` como prueba.

Reglas implementadas:
- ``divisibilidad_entera``: ∀n ∈ ℤ, d | P(n) por inspección completa de restos en ℤ/dℤ.
- ``desigualdad_sos``: ∀x ∈ ℝ, P(x) ≥ 0 (o > 0) por descomposición libre de cuadrados +
  teorema de Sturm exacto en ℚ[x] sobre (−∞, +∞).
- ``equivalencia_racional``: A(x)/B(x) = C(x)/D(x) en ℚ(x) verificando B ≠ 0, D ≠ 0 y
  A·D − B·C ≡ 0 en ℚ[x].
- ``contrarreciproco``: P ⇒ Q verificado mediante la tautología exacta (¬Q ⇒ ¬P).
"""

from __future__ import annotations

import itertools
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.pruebas_base import (
    LIMITE_GRADO,
    _Booleano,
    _rechazar,
)

LIMITE_DIVISOR = 500
LIMITE_VARS_PROP = 10


# --------------------------------------------------------------------------- #
# Polinomios univariantes exactos en ℚ[x] (mayor grado primero, sin ceros líderes)
# --------------------------------------------------------------------------- #

def _norm_poly(p: list[Fraction]) -> tuple[Fraction, ...]:
    i = 0
    while i < len(p) and p[i] == 0:
        i += 1
    return tuple(p[i:]) if i < len(p) else (Fraction(0),)


def _deg(p: tuple[Fraction, ...]) -> int:
    return -1 if (len(p) == 1 and p[0] == 0) else len(p) - 1


def _add_poly(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    n = max(len(a), len(b))
    pa = [Fraction(0)] * (n - len(a)) + list(a)
    pb = [Fraction(0)] * (n - len(b)) + list(b)
    return _norm_poly([x + y for x, y in zip(pa, pb)])


def _sub_poly(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    n = max(len(a), len(b))
    pa = [Fraction(0)] * (n - len(a)) + list(a)
    pb = [Fraction(0)] * (n - len(b)) + list(b)
    return _norm_poly([x - y for x, y in zip(pa, pb)])


def _mul_poly(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    if _deg(a) < 0 or _deg(b) < 0:
        return (Fraction(0),)
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, ca in enumerate(a):
        if ca:
            for j, cb in enumerate(b):
                if cb:
                    out[i + j] += ca * cb
    return _norm_poly(out)


def _divmod_poly(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...]]:
    db = _deg(b)
    if db < 0:
        raise ZeroDivisionError("división por polinomio nulo")
    rem = list(a)
    q = [Fraction(0)] * max(1, len(a) - len(b) + 1)
    while len(rem) >= len(b) and not (len(rem) == 1 and rem[0] == 0):
        coef = rem[0] / b[0]
        shift = len(rem) - len(b)
        q[len(q) - 1 - shift] = coef
        for j in range(len(b)):
            rem[j] -= coef * b[j]
        rem = list(_norm_poly(rem))
    return _norm_poly(q), _norm_poly(rem)


def _gcd_poly(a: tuple[Fraction, ...], b: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    while _deg(b) >= 0:
        _, r = _divmod_poly(a, b)
        a, b = b, r
    if _deg(a) >= 0 and a[0] != 0:
        lead = a[0]
        a = tuple(c / lead for c in a)
    return a


def _deriv_poly(p: tuple[Fraction, ...]) -> tuple[Fraction, ...]:
    d = _deg(p)
    if d <= 0:
        return (Fraction(0),)
    return _norm_poly([p[i] * (d - i) for i in range(d)])


def _expr_a_poly(expr: mx.Expr, var: str, *, que: str) -> tuple[Fraction, ...]:
    """Convierte una expresión polinómica en ``var`` a tupla exacta de ``Fraction``."""
    v = mx.exact_value(expr)
    if v is not None:
        return (v,)
    if isinstance(expr, mx.Sym):
        if expr.name != var:
            _rechazar(f"{que}: variable inesperada «{expr.name}» (se esperaba «{var}»)")
        return (Fraction(1), Fraction(0))
    if isinstance(expr, mx.Neg):
        p = _expr_a_poly(expr.arg, var, que=que)
        return tuple(-c for c in p)
    if isinstance(expr, mx.Add):
        return _add_poly(_expr_a_poly(expr.left, var, que=que), _expr_a_poly(expr.right, var, que=que))
    if isinstance(expr, mx.Sub):
        return _sub_poly(_expr_a_poly(expr.left, var, que=que), _expr_a_poly(expr.right, var, que=que))
    if isinstance(expr, mx.Mul):
        p = _mul_poly(_expr_a_poly(expr.left, var, que=que), _expr_a_poly(expr.right, var, que=que))
        if _deg(p) > LIMITE_GRADO * 2:
            _rechazar(f"{que}: grado { _deg(p) } supera el tope")
        return p
    if isinstance(expr, mx.Div):
        num = _expr_a_poly(expr.left, var, que=que)
        den = _expr_a_poly(expr.right, var, que=que)
        if _deg(den) != 0 or den[0] == 0:
            _rechazar(f"{que}: solo se admiten denominadores constantes no nulos en polinomios")
        return tuple(c / den[0] for c in num)
    if isinstance(expr, mx.Pow):
        base = _expr_a_poly(expr.base, var, que=que)
        exp = mx.exact_value(expr.exponent)
        if exp is None or exp.denominator != 1 or exp < 0 or exp > LIMITE_GRADO:
            _rechazar(f"{que}: exponente no entero o fuera de [0, {LIMITE_GRADO}]")
        res = (Fraction(1),)
        for _ in range(int(exp)):
            res = _mul_poly(res, base)
        return res
    _rechazar(f"{que}: expresión no polinómica ({type(expr).__name__})")


def _eval_poly(p: tuple[Fraction, ...], x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in p:
        acc = acc * x + c
    return acc


def _sturm_raices_reales(p_sf: tuple[Fraction, ...]) -> int:
    """Cuenta exactamente el número de raíces reales distintas de ``p_sf`` (libre de cuadrados) en (−∞, +∞)."""
    if _deg(p_sf) <= 0:
        return 0
    seq = [p_sf, _deriv_poly(p_sf)]
    while _deg(seq[-1]) > 0:
        _, r = _divmod_poly(seq[-2], seq[-1])
        if _deg(r) < 0:
            break
        seq.append(tuple(-c for c in r))

    def _variaciones(signos: list[int]) -> int:
        nz = [s for s in signos if s != 0]
        return sum(1 for a, b in zip(nz, nz[1:]) if a * b < 0)

    # Signo en −∞: sign(lead) * (−1)^deg ; en +∞: sign(lead)
    s_neg = [(1 if q[0] > 0 else -1) * (-1 if _deg(q) % 2 else 1) for q in seq if _deg(q) >= 0]
    s_pos = [(1 if q[0] > 0 else -1) for q in seq if _deg(q) >= 0]
    return _variaciones(s_neg) - _variaciones(s_pos)


def _factores_libres_cuadrados(p: tuple[Fraction, ...]) -> list[tuple[tuple[Fraction, ...], int]]:
    """Descomposición libre de cuadrados exacta en ℚ[x]: devuelve [(Q_k, multiplicidad k), ...]."""
    out: list[tuple[tuple[Fraction, ...], int]] = []
    cur = p
    k = 1
    while _deg(cur) > 0:
        dp = _deriv_poly(cur)
        g = _gcd_poly(cur, dp)
        w, _ = _divmod_poly(cur, g)
        if _deg(w) > 0:
            # Aislar factores de multiplicidad exacta k
            if _deg(g) > 0:
                # Extraer parte que aparece exactamente k veces mediante gcd sucesivos
                y = _gcd_poly(w, g)
                z, _ = _divmod_poly(w, y)
                if _deg(z) > 0:
                    out.append((z, k))
                cur = g
                k += 1
                continue
            out.append((w, k))
        break
    return out


# --------------------------------------------------------------------------- #
# 4 reglas nuevas verificadas mecánicamente (fail-closed)
# --------------------------------------------------------------------------- #

def divisibilidad_entera_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra ∀n ∈ ℤ, d | P(n) comprobando todos los restos r ∈ {0, …, d−1}."""
    if not isinstance(antes, dict):
        _rechazar(f"{que}: requiere dict con 'divisor', 'expr' y opcional 'var'")
    d = antes.get("divisor")
    expr_txt = antes.get("expr")
    var = str(antes.get("var", "n")).strip() or "n"
    if not isinstance(d, int) or isinstance(d, bool) or not (2 <= d <= LIMITE_DIVISOR):
        _rechazar(f"{que}: divisor debe ser entero en [2, {LIMITE_DIVISOR}]")
    if not isinstance(expr_txt, str) or not expr_txt.strip():
        _rechazar(f"{que}: 'expr' debe ser texto no vacío")
    poly = _expr_a_poly(mx.parse(expr_txt), var, que=que)
    if _deg(poly) > LIMITE_GRADO:
        _rechazar(f"{que}: grado {_deg(poly)} supera el tope {LIMITE_GRADO}")
    if any(c.denominator != 1 for c in poly):
        _rechazar(f"{que}: divisibilidad_entera exige coeficientes enteros en ℤ[{var}]")
    coefs = [int(c) for c in poly]
    for r in range(d):
        val = 0
        for c in coefs:
            val = (val * r + c) % d
        if val != 0:
            _rechazar(f"{que}: contraejemplo en {var} ≡ {r} (mod {d}): P({r}) ≡ {val} ≢ 0 (mod {d})")
    return _Booleano(True, enunciado=("divisibilidad_entera", d, expr_txt.strip()))


def desigualdad_sos_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra ∀x ∈ ℝ, P(x) ≥ 0 (o > 0 si estricta=True) mediante Sturm exacto en ℚ[x]."""
    if not isinstance(antes, dict):
        _rechazar(f"{que}: requiere dict con 'expr', opcional 'var' y 'estricta'")
    expr_txt = antes.get("expr")
    var = str(antes.get("var", "x")).strip() or "x"
    estricta = bool(antes.get("estricta", False))
    if not isinstance(expr_txt, str) or not expr_txt.strip():
        _rechazar(f"{que}: 'expr' debe ser texto no vacío")
    poly = _expr_a_poly(mx.parse(expr_txt), var, que=que)
    deg = _deg(poly)
    if deg > LIMITE_GRADO:
        _rechazar(f"{que}: grado {deg} supera el tope {LIMITE_GRADO}")
    if deg < 0:
        if estricta:
            _rechazar(f"{que}: el polinomio idénticamente 0 no cumple > 0")
        return _Booleano(True, enunciado=("desigualdad_sos", expr_txt.strip(), estricta))
    if deg == 0:
        ok = poly[0] > 0 if estricta else poly[0] >= 0
        if not ok:
            _rechazar(f"{que}: constante {poly[0]} no cumple la desigualdad")
        return _Booleano(True, enunciado=("desigualdad_sos", expr_txt.strip(), estricta))
    if deg % 2 != 0 or poly[0] <= 0:
        _rechazar(f"{que}: grado impar o coeficiente líder ≤ 0: no es no negativo en todo ℝ")

    factores = _factores_libres_cuadrados(poly)
    for fac, mult in factores:
        if estricta or (mult % 2 == 1):
            n_roots = _sturm_raices_reales(fac)
            if n_roots > 0:
                _rechazar(f"{que}: Sturm detectó {n_roots} raíz(es) real(es) de multiplicidad {mult}; la desigualdad no se cumple en todo ℝ")
    return _Booleano(True, enunciado=("desigualdad_sos", expr_txt.strip(), estricta))


def equivalencia_racional_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra A(x)/B(x) = C(x)/D(x) en ℚ(x) verificando B ≠ 0, D ≠ 0 y A·D − B·C ≡ 0."""
    if not isinstance(antes, dict):
        _rechazar(f"{que}: requiere dict con A, B, C, D (o lhs, rhs) y opcional 'var'")
    var = str(antes.get("var", "x")).strip() or "x"

    def _split_frac(e: mx.Expr):
        if isinstance(e, mx.Div):
            return _expr_a_poly(e.left, var, que=que), _expr_a_poly(e.right, var, que=que)
        return _expr_a_poly(e, var, que=que), (Fraction(1),)

    if all(k in antes for k in ("A", "B", "C", "D")):
        A = _expr_a_poly(mx.parse(str(antes["A"])), var, que=que)
        B = _expr_a_poly(mx.parse(str(antes["B"])), var, que=que)
        C = _expr_a_poly(mx.parse(str(antes["C"])), var, que=que)
        D = _expr_a_poly(mx.parse(str(antes["D"])), var, que=que)
    elif "lhs" in antes and "rhs" in antes:
        A, B = _split_frac(mx.parse(str(antes["lhs"])))
        C, D = _split_frac(mx.parse(str(antes["rhs"])))
    else:
        _rechazar(f"{que}: faltan campos ('lhs'/'rhs' o 'A','B','C','D')")

    if _deg(B) < 0 or _deg(D) < 0:
        _rechazar(f"{que}: denominador idénticamente nulo")
    diff = _sub_poly(_mul_poly(A, D), _mul_poly(B, C))
    if _deg(diff) >= 0:
        _rechazar(f"{que}: A·D − B·C no es idénticamente nulo en ℚ[{var}]")
    return _Booleano(True, enunciado=("equivalencia_racional", var, A, B, C, D))


def contrarreciproco_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra P ⇒ Q verificando exhaustivamente la tautología contrarrecíproca (¬Q ⇒ ¬P)."""
    from academic_core.domain.circuits.mathlab import logica_proposicional as LP

    if not isinstance(antes, dict) or "antecedente" not in antes or "consecuente" not in antes:
        _rechazar(f"{que}: requiere dict con 'antecedente' y 'consecuente'")
    p_txt = str(antes["antecedente"]).strip()
    q_txt = str(antes["consecuente"]).strip()
    if not p_txt or not q_txt:
        _rechazar(f"{que}: 'antecedente' y 'consecuente' deben ser fórmulas no vacías")
    try:
        p_ast = LP._parse_logica(p_txt)
        q_ast = LP._parse_logica(q_txt)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: fórmula proposicional inválida ({exc})")
    vars_all = sorted(set(LP._vars_logica(p_ast)) | set(LP._vars_logica(q_ast)))
    if len(vars_all) > LIMITE_VARS_PROP:
        _rechazar(f"{que}: más de {LIMITE_VARS_PROP} variables proposicionales")
    for vals in itertools.product((False, True), repeat=len(vars_all)):
        env = dict(zip(vars_all, vals))
        not_q = not bool(LP._eval_logica(q_ast, env))
        not_p = not bool(LP._eval_logica(p_ast, env))
        if not_q and not not_p:
            _rechazar(f"{que}: contraejemplo para ¬Q ⇒ ¬P con {env}")
    return _Booleano(True, enunciado=("contrarreciproco", p_txt, q_txt))


__all__ = [
    "contrarreciproco_rederivada",
    "desigualdad_sos_rederivada",
    "divisibilidad_entera_rederivada",
    "equivalencia_racional_rederivada",
]
