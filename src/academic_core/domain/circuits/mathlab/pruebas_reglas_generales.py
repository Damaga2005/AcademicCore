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


def _eval_poly(p: tuple[Fraction, ...], x: Fraction) -> Fraction:
    acc = Fraction(0)
    for c in p:
        acc = acc * x + c
    return acc


def _sturm_raices_intervalo(p: tuple[Fraction, ...], a: Fraction, b: Fraction) -> int:
    """Número exacto de raíces reales distintas de un polinomio libre de cuadrados ``p`` en ``(a, b]``."""
    if _deg(p) <= 0:
        return 0
    seq = [p, _deriv_poly(p)]
    while _deg(seq[-1]) > 0:
        _, r = _divmod_poly(seq[-2], seq[-1])
        if _deg(r) < 0:
            break
        seq.append(tuple(-c for c in r))

    def _variaciones_en(x: Fraction) -> int:
        signos = []
        for q in seq:
            v = _eval_poly(q, x)
            if v != 0:
                signos.append(1 if v > 0 else -1)
        return sum(1 for u, w in zip(signos, signos[1:]) if u * w < 0)

    return _variaciones_en(a) - _variaciones_en(b)


def _parse_frac(val: object, *, que: str, campo: str) -> Fraction:
    if isinstance(val, bool) or val is None:
        _rechazar(f"{que}: '{campo}' debe ser un número racional exacto")
    if isinstance(val, (int, Fraction)):
        return Fraction(val)
    if isinstance(val, str) and val.strip():
        try:
            return Fraction(val.strip())
        except Exception as exc:  # noqa: BLE001
            _rechazar(f"{que}: '{campo}' no es un racional exacto ({exc})")
    _rechazar(f"{que}: '{campo}' debe ser entero, Fraction o cadena racional (no float)")


def desigualdad_intervalo_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra ∀x ∈ [a, b] (o (a, b) si abierta=True), P(x) ≥ 0 (o > 0 si estricta=True) mediante Sturm exacto en ℚ[x]."""
    if not isinstance(antes, dict):
        _rechazar(f"{que}: requiere dict con 'expr', 'a', 'b' y opcionales 'var', 'estricta', 'abierta'")
    expr_txt = antes.get("expr")
    var = str(antes.get("var", "x")).strip() or "x"
    estricta = bool(antes.get("estricta", False))
    abierta = bool(antes.get("abierta", False))
    if not isinstance(expr_txt, str) or not expr_txt.strip():
        _rechazar(f"{que}: 'expr' debe ser texto no vacío")
    a = _parse_frac(antes.get("a"), que=que, campo="a")
    b = _parse_frac(antes.get("b"), que=que, campo="b")
    if not (a < b):
        _rechazar(f"{que}: se requiere a < b (recibido a={a}, b={b})")
    poly = _expr_a_poly(mx.parse(expr_txt), var, que=que)
    deg = _deg(poly)
    if deg > LIMITE_GRADO:
        _rechazar(f"{que}: grado {deg} supera el tope {LIMITE_GRADO}")
    if deg < 0:
        if estricta:
            _rechazar(f"{que}: el polinomio idénticamente 0 no cumple > 0")
        return _Booleano(True, enunciado=("desigualdad_intervalo", expr_txt.strip(), a, b, estricta))

    va, vb = _eval_poly(poly, a), _eval_poly(poly, b)
    if not abierta:
        if (estricta and va <= 0) or (not estricta and va < 0):
            _rechazar(f"{que}: falla en el extremo a={a}: P({a}) = {va}")
        if (estricta and vb <= 0) or (not estricta and vb < 0):
            _rechazar(f"{que}: falla en el extremo b={b}: P({b}) = {vb}")

    # Comprobar signo interior y ausencia de raíces que cambien signo en (a, b)
    factores = _factores_libres_cuadrados(poly)
    for fac, mult in factores:
        # Eliminar posibles raíces exactas en los extremos a, b para aplicar Sturm estricto sobre (a, b)
        cur = fac
        for ext in (a, b):
            while _deg(cur) > 0 and _eval_poly(cur, ext) == 0:
                cur, _ = _divmod_poly(cur, (Fraction(1), -ext))
        if _deg(cur) > 0 and (estricta or mult % 2 == 1):
            n_roots = _sturm_raices_intervalo(cur, a, b)
            if n_roots > 0:
                _rechazar(f"{que}: Sturm detectó {n_roots} raíz(es) en ({a}, {b}) de multiplicidad {mult}")

    # Con cero cambios de signo en (a, b), basta verificar un punto interior no raíz
    mid = (a + b) / 2
    vm = _eval_poly(poly, mid)
    if vm == 0:
        mid = (a + 3 * b) / 4
        vm = _eval_poly(poly, mid)
    if (estricta and vm <= 0) or (not estricta and vm < 0):
        _rechazar(f"{que}: P({mid}) = {vm} viola la desigualdad en el interior de ({a}, {b})")
    return _Booleano(True, enunciado=("desigualdad_intervalo", expr_txt.strip(), a, b, estricta))


# -- Racionales en ℚ(t) para sustitución exacta de Weierstrass ----------------
def _rat_norm(num: tuple[Fraction, ...], den: tuple[Fraction, ...]) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...]]:
    if _deg(den) < 0:
        raise ZeroDivisionError("denominador nulo en ℚ(t)")
    if _deg(num) < 0:
        return (Fraction(0),), (Fraction(1),)
    g = _gcd_poly(num, den)
    if _deg(g) > 0:
        num, _ = _divmod_poly(num, g)
        den, _ = _divmod_poly(den, g)
    lead = den[0]
    return tuple(c / lead for c in num), tuple(c / lead for c in den)


def _rat_add(x, y):
    return _rat_norm(_add_poly(_mul_poly(x[0], y[1]), _mul_poly(y[0], x[1])), _mul_poly(x[1], y[1]))


def _rat_sub(x, y):
    return _rat_norm(_sub_poly(_mul_poly(x[0], y[1]), _mul_poly(y[0], x[1])), _mul_poly(x[1], y[1]))


def _rat_mul(x, y):
    return _rat_norm(_mul_poly(x[0], y[1]) if False else _mul_poly(x[0], y[0]), _mul_poly(x[1], y[1]))


def _rat_div(x, y):
    if _deg(y[0]) < 0:
        raise ZeroDivisionError("división por 0 en ℚ(t)")
    return _rat_norm(_mul_poly(x[0], y[1]), _mul_poly(x[1], y[0]))


def _rat_pow(x, k: int):
    if k == 0:
        return (Fraction(1),), (Fraction(1),)
    if k < 0:
        return _rat_pow((x[1], x[0]), -k)
    res = ((Fraction(1),), (Fraction(1),))
    base = x
    e = k
    while e > 0:
        if e & 1:
            res = _rat_mul(res, base)
        e >>= 1
        if e:
            base = _rat_mul(base, base)
    return res


def _trig_a_rat(expr: mx.Expr, var: str, *, que: str):
    """Convierte expresión trigonométrica racional en ``var`` a fracción exacta en ℚ(t) vía Weierstrass."""
    v = mx.exact_value(expr)
    if v is not None:
        return (v,), (Fraction(1),)
    if isinstance(expr, mx.Neg):
        n, d = _trig_a_rat(expr.arg, var, que=que)
        return tuple(-c for c in n), d
    if isinstance(expr, mx.Add):
        return _rat_add(_trig_a_rat(expr.left, var, que=que), _trig_a_rat(expr.right, var, que=que))
    if isinstance(expr, mx.Sub):
        return _rat_sub(_trig_a_rat(expr.left, var, que=que), _trig_a_rat(expr.right, var, que=que))
    if isinstance(expr, mx.Mul):
        return _rat_mul(_trig_a_rat(expr.left, var, que=que), _trig_a_rat(expr.right, var, que=que))
    if isinstance(expr, mx.Div):
        return _rat_div(_trig_a_rat(expr.left, var, que=que), _trig_a_rat(expr.right, var, que=que))
    if isinstance(expr, mx.Pow):
        exp_val = mx.exact_value(expr.exponent)
        if exp_val is None or exp_val.denominator != 1 or abs(int(exp_val)) > LIMITE_GRADO:
            _rechazar(f"{que}: exponente no entero o fuera de rango en identidad trigonométrica")
        return _rat_pow(_trig_a_rat(expr.base, var, que=que), int(exp_val))
    if isinstance(expr, mx.Call):
        fn = expr.name.lower()
        if len(expr.args) != 1:
            _rechazar(f"{que}: función trigonométrica «{fn}» requiere 1 argumento")
        arg = expr.args[0]
        # Argumento k*x con k ∈ {-2, -1, 1, 2}
        k_mult = None
        if isinstance(arg, mx.Sym) and arg.name == var:
            k_mult = 1
        elif isinstance(arg, mx.Neg) and isinstance(arg.arg, mx.Sym) and arg.arg.name == var:
            k_mult = -1
        elif isinstance(arg, mx.Mul):
            lv, rv = mx.exact_value(arg.left), mx.exact_value(arg.right)
            if lv is not None and lv.denominator == 1 and isinstance(arg.right, mx.Sym) and arg.right.name == var:
                k_mult = int(lv)
            elif rv is not None and rv.denominator == 1 and isinstance(arg.left, mx.Sym) and arg.left.name == var:
                k_mult = int(rv)
        if k_mult not in (-2, -1, 1, 2):
            _rechazar(f"{que}: argumento trigonométrico fuera de {{±{var}, ±2*{var}}}")
        # Base Weierstrass para x: sin=2t/(1+t^2), cos=(1-t^2)/(1+t^2)
        sin_x = ((Fraction(2), Fraction(0)), (Fraction(1), Fraction(0), Fraction(1)))
        cos_x = ((Fraction(-1), Fraction(0), Fraction(1)), (Fraction(1), Fraction(0), Fraction(1)))
        if abs(k_mult) == 1:
            s = sin_x if k_mult == 1 else (tuple(-c for c in sin_x[0]), sin_x[1])
            c = cos_x
        else:
            # sin(2x) = 2 sin(x) cos(x), cos(2x) = cos^2(x) - sin^2(x)
            s = _rat_mul(((Fraction(2),), (Fraction(1),)), _rat_mul(sin_x, cos_x))
            if k_mult == -2:
                s = (tuple(-u for u in s[0]), s[1])
            c = _rat_sub(_rat_mul(cos_x, cos_x), _rat_mul(sin_x, sin_x))
        if fn in ("sin", "sen"):
            return s
        if fn == "cos":
            return c
        if fn in ("tan", "tg"):
            return _rat_div(s, c)
        if fn == "sec":
            return _rat_div(((Fraction(1),), (Fraction(1),)), c)
        if fn in ("csc", "cosec"):
            return _rat_div(((Fraction(1),), (Fraction(1),)), s)
        if fn in ("cot", "ctg"):
            return _rat_div(c, s)
        _rechazar(f"{que}: función no soportada «{fn}» en identidad_trigonometrica")
    _rechazar(f"{que}: expresión no reducible a identidad trigonométrica racional en «{var}»")


def identidad_trigonometrica_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra lhs(x) = rhs(x) en funciones trigonométricas racionales vía sustitución exacta de Weierstrass en ℚ(t)."""
    if not isinstance(antes, dict) or "lhs" not in antes or "rhs" not in antes:
        _rechazar(f"{que}: requiere dict con 'lhs', 'rhs' y opcional 'var'")
    var = str(antes.get("var", "x")).strip() or "x"
    lhs_txt, rhs_txt = str(antes["lhs"]).strip(), str(antes["rhs"]).strip()
    if not lhs_txt or not rhs_txt:
        _rechazar(f"{que}: 'lhs' y 'rhs' deben ser no vacíos")
    try:
        l_num, l_den = _trig_a_rat(mx.parse(lhs_txt), var, que=que)
        r_num, r_den = _trig_a_rat(mx.parse(rhs_txt), var, que=que)
    except ZeroDivisionError as exc:
        _rechazar(f"{que}: {exc}")
    diff = _sub_poly(_mul_poly(l_num, r_den), _mul_poly(r_num, l_den))
    if _deg(diff) >= 0:
        _rechazar(f"{que}: {lhs_txt} ≠ {rhs_txt} tras sustitución exacta de Weierstrass")
    return _Booleano(True, enunciado=("identidad_trigonometrica", var, lhs_txt, rhs_txt))


def reduccion_al_absurdo_rederivada(antes: object, *, que: str) -> _Booleano:
    """Demuestra P ⇒ Q (o premisas ⇒ conclusion) verificando que (P ∧ ¬Q) es insatisfacible en todas las asignaciones."""
    from academic_core.domain.circuits.mathlab import logica_proposicional as LP

    if not isinstance(antes, dict):
        _rechazar(f"{que}: requiere dict con ('premisas'/'antecedente' y 'conclusion'/'consecuente')")
    if "premisas" in antes and "conclusion" in antes:
        prems = [str(p).strip() for p in antes["premisas"] if str(p).strip()]
        concl = str(antes["conclusion"]).strip()
    elif "antecedente" in antes and "consecuente" in antes:
        prems = [str(antes["antecedente"]).strip()]
        concl = str(antes["consecuente"]).strip()
    else:
        _rechazar(f"{que}: faltan campos ('premisas'+'conclusion' o 'antecedente'+'consecuente')")
    if not prems or not concl:
        _rechazar(f"{que}: premisas y conclusión deben ser no vacías")
    try:
        prem_asts = [LP._parse_logica(p) for p in prems]
        concl_ast = LP._parse_logica(concl)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: fórmula proposicional inválida ({exc})")
    vars_all = sorted(set().union(*(LP._vars_logica(a) for a in prem_asts), LP._vars_logica(concl_ast)))
    if len(vars_all) > LIMITE_VARS_PROP:
        _rechazar(f"{que}: más de {LIMITE_VARS_PROP} variables proposicionales")
    for vals in itertools.product((False, True), repeat=len(vars_all)):
        env = dict(zip(vars_all, vals))
        if all(bool(LP._eval_logica(a, env)) for a in prem_asts) and not bool(LP._eval_logica(concl_ast, env)):
            _rechazar(f"{que}: (premisas ∧ ¬conclusión) es satisfacible con {env}; no hay contradicción")
    return _Booleano(True, enunciado=("reduccion_al_absurdo", tuple(prems), concl))


__all__ = [
    "contrarreciproco_rederivada",
    "desigualdad_intervalo_rederivada",
    "desigualdad_sos_rederivada",
    "divisibilidad_entera_rederivada",
    "equivalencia_racional_rederivada",
    "identidad_trigonometrica_rederivada",
    "reduccion_al_absurdo_rederivada",
]
