# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Ecuacion, leer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError

limpio = Q.limpio
MAX_ORDEN = 8


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# lectura de la ecuación
# ---------------------------------------------------------------------------


@dataclass
class Ecuacion:
    """Σ aₖ(t)·y⁽ᵏ⁾ = f(t) (lineal) o, si no lo es, la expresión E(t, y, y′…) = 0."""

    t: str
    y: str
    orden: int
    coefs: list               # aₖ como expresiones (pueden depender de t)
    f: expresiones_ast.Expr                # segundo miembro (texto original para Laplace)
    f_texto: str
    lineal: bool
    E: expresiones_ast.Expr                # LHS − RHS con y⁽ᵏ⁾ → símbolos Yk__

    def constantes(self) -> bool:
        return self.lineal and all(not mvexpr_walk.depends(a, self.t) for a in self.coefs)

    def texto_lhs(self) -> str:
        partes = []
        for k in range(self.orden, -1, -1):
            a = self.coefs[k]
            if Q.es_cero(a):
                continue
            d = self.y + "'" * k
            v = mvexpr_valor_exacto.exact_value(a)
            if v == 1 and not mvexpr_walk.variables(a):
                partes.append(d)
            else:
                partes.append(f"{mvexpr_presentacion.text(a)}·{d}")
        return " + ".join(partes).replace("+ -", "- ")


def _simbolo(k: int) -> str:
    return f"Y{k}__"


def leer(texto: str, t: str = "t", y: str = "y") -> Ecuacion:
    """«y'' + 3y' + 2y = u(t-1)»: derivadas con primas, y(t) o y."""
    if "=" not in texto:
        texto = texto + " = 0"
    lhs, rhs = texto.split("=", 1)

    def sustituye(s: str) -> str:
        s = s.replace("**", "^").replace("’", "'").replace("′", "'").replace("″", "''")
        s = re.sub(rf"\b{y}\s*\(\s*{t}\s*\)", y, s)
        s = re.sub(rf"(?<![A-Za-z_])([A-Za-z]){y}(?=\s*\()", rf"\1*{y}", s)            # ry(1 − y/K)
        s = re.sub(rf"(?<![A-Za-z_]){y}\s*\((?!\s*[-+\d.]+\s*\))", f"{y}*(", s)
        # «3y'»: entre la cifra y la y no hay frontera \b; basta con que no la preceda
        # una letra (auditoría 2026-10-12: «y'' − 3y' + 2y = 0» no se leía)
        for k in range(MAX_ORDEN, 0, -1):
            primas = "'" * k
            s = re.sub(r"(?<![A-Za-z_])" + y + primas + r"(?!')", "*" + _simbolo(k), s)
        s = re.sub(rf"(?<![A-Za-z_]){y}(?![A-Za-z0-9_'])", "*" + _simbolo(0), s)
        # el «*» añadido delante sobra al principio o tras un operador/paréntesis
        s = re.sub(r"(^|[-+*/^(,=\s])\s*\*", r"\1", s)
        return s

    L = sustituye(lhs)
    R = sustituye(rhs)
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    try:
        El = mvexpr_parser.parse(laplace_directa.prepara(L, t))
        Er = mvexpr_parser.parse(laplace_directa.prepara(R, t))
    except Exception as exc:  # noqa: BLE001
        raise _error("BAD_INPUT", f"no se puede leer la ecuación: {exc}") from None
    E = expresiones_ast.Sub(El, Er)
    usados = [k for k in range(MAX_ORDEN + 1) if _simbolo(k) in mvexpr_walk.variables(E)]
    if not usados or max(usados) == 0:
        raise _error("BAD_INPUT", f"la ecuación no contiene derivadas de {y}")
    n = max(usados)
    coefs = []
    lineal = True
    for k in range(n + 1):
        try:
            a = limpio(DM.differentiate(E, _simbolo(k))) if _simbolo(k) in mvexpr_walk.variables(E) \
                else expresiones_ast.Num(Fraction(0))
        except Exception:  # noqa: BLE001
            a = None
        if a is None or any(_simbolo(j) in mvexpr_walk.variables(a) for j in range(n + 1)):
            lineal = False
            a = expresiones_ast.Num(Fraction(0))
        coefs.append(a)
    f = expresiones_ast.Num(Fraction(0))
    if lineal:
        resto = E
        for k in range(n + 1):
            resto = mvexpr_walk.substitute(resto, _simbolo(k), expresiones_ast.Num(Fraction(0)))
        f = limpio(Q.pliega(expresiones_ast.Neg(resto)))
        # comprobación de linealidad: E = Σ aₖYk − f exactamente
        recon = expresiones_ast.Num(Fraction(0))
        for k, a in enumerate(coefs):
            recon = expresiones_ast.Add(recon, expresiones_ast.Mul(a, expresiones_ast.Sym(_simbolo(k))))

        try:
            dif = expresiones_ast.Sub(expresiones_ast.Sub(recon, f), E)
            ok = all(abs(v) < 1e-9 for v in (_eval_num(dif, t, n, z) for z in (0.3, 1.7, 2.9)))
        except Exception:  # noqa: BLE001
            ok = False
        lineal = ok
    # el segundo miembro para Laplace: f como texto (con u y δ)
    f_texto = mvexpr_presentacion.text(f) if lineal else ""
    return Ecuacion(t, y, n, coefs, f, f_texto, lineal, E)


def _sin_deltas(e):
    """δ(·) → una constante cualquiera, para poder evaluar la comprobación de linealidad."""
    if isinstance(e, expresiones_ast.Call) and e.name == "delta":
        return expresiones_ast.Num(Fraction(37, 100))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_sin_deltas(e.left), _sin_deltas(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_sin_deltas(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_sin_deltas(e.base), _sin_deltas(e.exponent))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_sin_deltas(a) for a in e.args))
    return e


def _eval_num(e, t, n, z):
    e = _sin_deltas(e)
    env = {v: 1.3 + 0.17 * i for i, v in enumerate(sorted(mvexpr_walk.variables(e)))}
    env[t] = z
    for k in range(n + 1):
        env[_simbolo(k)] = 0.7 + 0.31 * k
    v = mvexpr_evaluacion_especiales.valor_real(e, env)
    if v is None:
        raise ValueError
    return v


# ---------------------------------------------------------------------------
# polinomio característico y homogénea
# ---------------------------------------------------------------------------


def _coefs_q(ec: Ecuacion) -> list[Fraction]:
    out = []
    for a in ec.coefs:
        v = mvexpr_valor_exacto.exact_value(a)
        if v is None or mvexpr_walk.variables(a):
            raise _no(f"coeficiente {mvexpr_presentacion.text(a)} no racional: el polinomio característico "
                      "necesita coeficientes racionales para sus raíces exactas")
        out.append(Fraction(v))
    return out


def _texto_poli(p: list[Fraction], var: str = "λ") -> str:
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    return autovalores_exactos._texto_poli(p).replace("λ", var)


def _residuo(coefs: list[Fraction], y: Q.Cuasi) -> Q.Cuasi:
    total: Q.Cuasi = []
    d = list(y)
    for k, a in enumerate(coefs):
        if a:
            total = Q.suma(total, Q.escala(d, Q.num(a)))
        d = Q.deriva(d)
    return total


def _es_modo(x: Q.Termino, modos: list[Q.Termino]) -> bool:
    for m in modos:
        if m.n == x.n and Q.es_cero(limpio(expresiones_ast.Sub(m.alfa, x.alfa))) and \
                (m.tipo == "1") == (x.tipo == "1") and (
                    x.tipo == "1" or Q.es_cero(limpio(expresiones_ast.Sub(m.beta, x.beta)))):
            return True
    return False


def _residuo_nulo_num(res, t) -> bool:
    for tv in (0.3, 1.1, 2.3):
        v = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(res, t), {t: tv})
        if v is None or abs(v) > 1e-9:
            return False
    return True


def _es_modo_num(x: Q.Termino, modos: list[Q.Termino]) -> bool:
    """Como _es_modo, comparando α y β numéricamente (raíces de Cardano)."""
    ax = mvexpr_evaluacion_especiales.valor_real(x.alfa, {})
    bx = mvexpr_evaluacion_especiales.valor_real(x.beta, {}) if x.tipo != "1" else 0.0
    if ax is None or bx is None:
        return False
    for m in modos:
        am = mvexpr_evaluacion_especiales.valor_real(m.alfa, {})
        bm = mvexpr_evaluacion_especiales.valor_real(m.beta, {}) if m.tipo != "1" else 0.0
        if am is None or bm is None:
            continue
        if m.n == x.n and abs(am - ax) < 1e-10 and (m.tipo == "1") == (x.tipo == "1") and \
                abs(bm - bx) < 1e-10:
            return True
    return False


def _det(M):
    n = len(M)
    if n == 1:
        return M[0][0]
    if n == 2:
        return expresiones_ast.Sub(expresiones_ast.Mul(M[0][0], M[1][1]), expresiones_ast.Mul(M[0][1], M[1][0]))
    total = None
    for j in range(n):
        menor = [fila[:j] + fila[j + 1:] for fila in M[1:]]
        term = expresiones_ast.Mul(M[0][j], _det(menor))
        if j % 2:
            term = expresiones_ast.Neg(term)
        total = term if total is None else expresiones_ast.Add(total, term)
    return total


def _a_sec(e):
    """1/cos u → sec u, 1/sen u → csc u, 1/sech u → cosh u... (las primitivas de tabla)."""
    recip = {"cos": "sec", "sin": "csc", "sech": "cosh", "csch": "sinh", "cosh": "sech", "sinh": "csch"}
    if isinstance(e, expresiones_ast.Div) and isinstance(e.right, expresiones_ast.Call) and e.right.name in recip:
        nombre = recip[e.right.name]
        return expresiones_ast.Mul(_a_sec(e.left), expresiones_ast.Call(nombre, e.right.args))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul)):
        return type(e)(_a_sec(e.left), _a_sec(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_a_sec(e.arg))
    return e


def _es_cardano(x) -> bool:
    return any(isinstance(n, expresiones_ast.Root) and n.degree == 3 or isinstance(n, expresiones_ast.Call) and
               n.name == "acos" for n in _nodos(x.alfa)) or (
        x.tipo != "1" and any(isinstance(n, expresiones_ast.Root) and n.degree == 3 for n in _nodos(x.beta)))


def _nodos(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent", "radicand"):
        c = getattr(e, h, None)
        if isinstance(c, expresiones_ast.Expr):
            yield from _nodos(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, expresiones_ast.Expr):
            yield from _nodos(a)


def _d(e, v):
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return limpio(DM.differentiate(e, v))


def _eq0(e: expresiones_ast.Expr) -> bool:
    """Devuelve True solo cuando la identidad cero queda demostrada exactamente.

    El muestreo numérico no demuestra una identidad: una expresión no nula puede
    anularse en cualquier conjunto finito de puntos. Si el verificador simbólico
    no puede decidir, se falla de forma conservadora.
    """
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        e = _pliega_ceros(e)
        z = MI._limpio(e)
        if mvexpr_valor_exacto.exact_value(z) == 0 and not mvexpr_walk.variables(z):
            return True
        vs = sorted(mvexpr_walk.variables(e))
        if not vs:
            v = mvexpr_evaluacion_especiales.valor_real(e, {})
            return v is not None and abs(v) < 1e-13 and mvexpr_valor_exacto.exact_value(limpio(e)) == 0
        testigo: expresiones_ast.Expr = expresiones_ast.Sym(vs[0])
        for v in vs[1:]:
            testigo = expresiones_ast.Add(testigo, expresiones_ast.Sym(v))
        return bool(V.check_equivalence(expresiones_ast.Add(limpio(e), testigo), testigo)[0])
    except Exception:  # noqa: BLE001
        return False


def _prim_con_letras(e, v):
    """1/(r·y·(1 − y/K)): fracciones simples o tabla, con las letras como números fijos."""
    from academic_core.domain.circuits.mathlab import primitivas_con_letras
    from academic_core.domain.circuits.mathlab.trace import Trace

    try:
        r = primitivas_con_letras.primitiva(e, v, Trace())
    except AcademicCoreError:
        return None
    return None if r is None else r[0]


def _prim(e, v):
    from academic_core.domain.circuits.mathlab import integracion_metodos
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        e_in = _simplifica_raiz_exp(MI._limpio(e))
        return MI._limpio(integracion_metodos.primitiva(e_in, v))
    except Exception as exc:  # noqa: BLE001
        if mvexpr_walk.variables(e) - {v} and mvexpr_walk.depends(e, v) and (con_letras := _prim_con_letras(e, v)) is not None:
            return con_letras
        raise _no(f"sin primitiva exacta de {mvexpr_presentacion.text(e)} en d{v} ({exc})") from None


def _sin_abs(e):
    """ln|t| → ln t dentro de un factor integrante: μ solo importa salvo constante, y en
    cada intervalo donde t no se anula |t| = ±t."""
    if isinstance(e, expresiones_ast.Call) and e.name == "abs":
        return _sin_abs(e.args[0])
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_sin_abs(e.left), _sin_abs(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_sin_abs(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_sin_abs(e.base), _sin_abs(e.exponent))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_sin_abs(a) for a in e.args))
    return e


def _bonito(e):
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        r = MI._limpio(e)
    except Exception:  # noqa: BLE001
        return limpio(e)
    candidatas = [r]
    for f in (lambda x: _exp_bonito(x), lambda x: _junta_exp(laplace_directa._expande(_exp_bonito(x)))):
        try:
            candidatas.append(MI._limpio(f(r)))
        except Exception:  # noqa: BLE001
            pass
    return _sin_exp_0(min(candidatas, key=lambda c: len(mvexpr_presentacion.text(c))))


def _sin_exp_0(e):
    """e⁰ = 1, que al multiplicar e^(−x²) por e^(x²) se quedaba escrito."""
    if "exp(0" not in mvexpr_presentacion.text(e):
        return e

    def quita(n):
        if isinstance(n, expresiones_ast.Call):
            return expresiones_ast.Num(Fraction(1)) if n.name == "exp" and Q.es_cero(n.args[0]) else expresiones_ast.Call(n.name, tuple(map(quita, n.args)))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(quita(n.arg))
        if isinstance(n, expresiones_ast.Pow):
            return expresiones_ast.Pow(quita(n.base), quita(n.exponent))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(quita(n.left), quita(n.right))
        return n
    return limpio(quita(e))


_LLAMADA_EN_0 = {"exp": 1, "cos": 1, "cosh": 1, "sin": 0, "sinh": 0, "tan": 0, "tanh": 0,
                 "asin": 0, "atan": 0, "asinh": 0, "atanh": 0, "sqrt": 0, "abs": 0}


_LLAMADA_EN_1 = {"ln": 0, "log": 0, "sqrt": 1, "abs": 1, "acosh": 0}


def _igual_exacto(e: expresiones_ast.Expr, c: int) -> bool:
    """``e ≡ c`` demostrado de forma exacta (o ``e`` es ya el número ``c``)."""
    if isinstance(e, expresiones_ast.Num):
        return e.value == c
    from academic_core.domain.circuits.mathlab import verify as V
    try:
        return bool(V.check_equivalence(e, expresiones_ast.Num(Fraction(c)))[0])
    except Exception:  # noqa: BLE001 — sin demostración, no se pliega
        return False


def _exp_bonito(e):
    """a/e^u → a·e^(−u); (e^u)^k → e^(k·u); e^(ln u) → u."""
    if isinstance(e, expresiones_ast.Div):
        a, b = _exp_bonito(e.left), _exp_bonito(e.right)
        if isinstance(b, expresiones_ast.Call) and b.name == "exp":
            return _exp_bonito(expresiones_ast.Mul(a, expresiones_ast.Call("exp", (limpio(expresiones_ast.Neg(b.args[0])),))))
        return expresiones_ast.Div(a, b)
    if isinstance(e, expresiones_ast.Pow):
        b = _exp_bonito(e.base)
        if isinstance(b, expresiones_ast.Call) and b.name == "exp" and not mvexpr_walk.variables(e.exponent):
            return expresiones_ast.Call("exp", (limpio(expresiones_ast.Mul(e.exponent, b.args[0])),))
        return expresiones_ast.Pow(b, _exp_bonito(e.exponent))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul)):
        return type(e)(_exp_bonito(e.left), _exp_bonito(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_exp_bonito(e.arg))
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_exp_bonito(a) for a in e.args))
    return e


def _junta_exp(e):
    """e^a·e^b → e^(a+b) dentro de cada producto."""
    if isinstance(e, expresiones_ast.Mul):
        fs = []

        def recoge(n):
            if isinstance(n, expresiones_ast.Mul):
                recoge(n.left)
                recoge(n.right)
            else:
                fs.append(_junta_exp(n))
        recoge(e)
        exps = [f.args[0] for f in fs if isinstance(f, expresiones_ast.Call) and f.name == "exp"]
        otros = [f for f in fs if not (isinstance(f, expresiones_ast.Call) and f.name == "exp")]
        if len(exps) > 1:
            arg = exps[0]
            for a in exps[1:]:
                arg = expresiones_ast.Add(arg, a)
            arg = limpio(arg)
            otros.append(expresiones_ast.Call("exp", (arg,)) if not Q.es_cero(arg) else expresiones_ast.Num(Fraction(1)))
        else:
            otros.extend(expresiones_ast.Call("exp", (a,)) for a in exps)
        r = otros[0]
        for f in otros[1:]:
            r = expresiones_ast.Mul(r, f)
        return r
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Div)):
        return type(e)(_junta_exp(e.left), _junta_exp(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_junta_exp(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_junta_exp(e.base), e.exponent)
    if isinstance(e, expresiones_ast.Call):
        return expresiones_ast.Call(e.name, tuple(_junta_exp(a) for a in e.args))
    return e


def _pliega_ceros(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Plegado exacto de los productos por cero: ``x·0 → 0``, ``0/x → 0``, ``−0 → 0``.

    ``limpio`` no lo hace dentro de una llamada (``exp(a·0)`` se quedaba así y el
    verificador simbólico no veía que ``sqrt(2·exp(a·0)/a) − sqrt(2/a)`` es cero).
    Es una regla algebraica, no un muestreo: no relaja la demostración de ``_eq0``.
    """
    import dataclasses

    cero = expresiones_ast.Num(Fraction(0))

    def es0(x):
        return isinstance(x, expresiones_ast.Num) and x.value == 0

    if not dataclasses.is_dataclass(e) or isinstance(e, (expresiones_ast.Num, expresiones_ast.Sym)):
        return e
    cambios = {}
    for campo in dataclasses.fields(e):
        v = getattr(e, campo.name)
        if isinstance(v, expresiones_ast.Expr):
            cambios[campo.name] = _pliega_ceros(v)
        elif isinstance(v, tuple) and all(isinstance(x, expresiones_ast.Expr) for x in v):
            cambios[campo.name] = tuple(_pliega_ceros(x) for x in v)
    e = dataclasses.replace(e, **cambios) if cambios else e
    if isinstance(e, expresiones_ast.Mul) and (es0(e.left) or es0(e.right)):
        return cero
    if isinstance(e, expresiones_ast.Div) and es0(e.left):
        return cero
    if isinstance(e, expresiones_ast.Neg) and es0(e.arg):
        return cero
    if isinstance(e, expresiones_ast.Call) and len(e.args) == 1:
        # la llamada vale una constante exacta si su argumento es idénticamente 0 o 1
        # (demostrado con check_equivalence, que nunca acepta solo por muestreo)
        valor = _LLAMADA_EN_0.get(e.name) if _igual_exacto(e.args[0], 0) else (
            _LLAMADA_EN_1.get(e.name) if _igual_exacto(e.args[0], 1) else None)
        if valor is not None:
            return expresiones_ast.Num(Fraction(valor))
    return e


def _simplifica_raiz_exp(node: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import impropia_base

    if isinstance(node, expresiones_ast.Root) and node.degree == 2:
        nums, dens = impropia_base._factores_mul_div(node.radicand)
        exp_nums = [f for f in nums if isinstance(f, expresiones_ast.Call) and f.name == "exp"]
        exp_dens = [f for f in dens if isinstance(f, expresiones_ast.Call) and f.name == "exp"]
        if exp_nums or exp_dens:
            rem_nums = [f for f in nums if f not in exp_nums]
            rem_dens = [f for f in dens if f not in exp_dens]
            rem_num = rem_nums[0] if rem_nums else expresiones_ast.Num(Fraction(1))
            for f in rem_nums[1:]:
                rem_num = expresiones_ast.Mul(rem_num, f)
            rem_den = rem_dens[0] if rem_dens else expresiones_ast.Num(Fraction(1))
            for f in rem_dens[1:]:
                rem_den = expresiones_ast.Mul(rem_den, f)
            rem_root = expresiones_ast.Root(2, expresiones_ast.Div(rem_num, rem_den))
            prod = rem_root
            for f in exp_nums:
                half_u = expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), f.args[0])
                prod = expresiones_ast.Mul(prod, expresiones_ast.Call("exp", (half_u,)))
            for f in exp_dens:
                half_u = expresiones_ast.Mul(expresiones_ast.Num(Fraction(1, 2)), f.args[0])
                prod = expresiones_ast.Div(prod, expresiones_ast.Call("exp", (half_u,)))
            return prod
    if isinstance(node, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(node)(_simplifica_raiz_exp(node.left), _simplifica_raiz_exp(node.right))
    if isinstance(node, expresiones_ast.Neg):
        return expresiones_ast.Neg(_simplifica_raiz_exp(node.arg))
    if isinstance(node, expresiones_ast.Pow):
        return expresiones_ast.Pow(_simplifica_raiz_exp(node.base), _simplifica_raiz_exp(node.exponent))
    if isinstance(node, expresiones_ast.Call):
        return expresiones_ast.Call(node.name, tuple(_simplifica_raiz_exp(a) for a in node.args))
    return node
