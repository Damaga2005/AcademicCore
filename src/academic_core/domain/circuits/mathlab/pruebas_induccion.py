# SPDX-License-Identifier: MIT
"""Rederivacion por induccion y division, en el bloque escindido de ``pruebas.py``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``pruebas_induccion.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _InduccionSuma, _induccion_suma_rederivada, _racional_de, _evalua_pol, _signo_entero_desde, _separa_cota, _InduccionProducto, _induccion_producto_rederivada, _poli_div, _coefs_normalizados, _grado_div, _division_rederivada.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.pruebas_base import (
    _bases_induccion,
    _Division,
    _exactos,
    _expr_polinomica,
    _racional_python,
    _rechazar,
)


@dataclass(frozen=True)
class _InduccionSuma:
    """Σ_{k=base}^{n} t(k) = F(n) re-derivada por ``induccion_suma`` (2026-12-07)."""

    termino: mx.Expr
    cerrada: mx.Expr
    var: str
    indice: str
    base: int


def _induccion_suma_rederivada(antes, *, que: str) -> _InduccionSuma:
    """Re-deriva Σ_{k=base}^{n} t(k) = F(n) para todo entero n ≥ base.

    ``antes`` = {var, indice, base, termino, cerrada}. Caso base: F(base) = t(base)
    por ruta exacta. Paso: F(n+1) = F(n) + t(n+1) como identidad polinómica en n
    (comparador exacto de ``induccion_polinomica``). t y F son polinomios de
    grado ≤ 8 con coeficientes racionales. Nunca lee ``despues``. No hay sumas
    dobles, ni términos no polinómicos, ni límites superiores distintos de n.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, indice, base, termino, cerrada}}")
    if set(antes) != {"var", "indice", "base", "termino", "cerrada"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, indice, base, termino y "
                  "cerrada")
    var, indice = antes.get("var"), antes.get("indice")
    for nombre in (var, indice):
        if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre):
            _rechazar(f"{que}: «{nombre!r}» no es un nombre de variable válido")
        if nombre in ("pi", "e", "i", "j", "gamma"):
            _rechazar(f"{que}: «{nombre}» es un nombre reservado, no una variable")
    if var == indice:
        _rechazar(f"{que}: el índice de la suma y la variable deben ser distintos")
    termino = _expr_polinomica(antes.get("termino"), indice, que=f"{que} (termino)")
    cerrada = _expr_polinomica(antes.get("cerrada"), var, que=f"{que} (cerrada)")
    (base,) = _bases_induccion([antes.get("base")], que=f"{que} (base)")
    literal = mx.Num(Fraction(base))
    _exactos(mx.substitute(cerrada, var, literal), mx.substitute(termino, indice, literal),
             f"{que}: base {var}={base}")
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    _exactos(mx.substitute(cerrada, var, n_mas_uno),
             mx.Add(cerrada, mx.substitute(termino, indice, n_mas_uno)),
             f"{que}: paso F({var}+1) = F({var}) + t({var}+1)")
    return _InduccionSuma(termino, cerrada, var, indice, base)


#: induccion_producto: grados de los polinomios racionales y cota de Cauchy que
#: se recorre entero a entero (coste, no corrección).
LIMITE_GRADO_RACIONAL = 16
LIMITE_COTA_SIGNO = 10 ** 5
_RELACIONES_PRODUCTO = ("=", ">=", "<=", ">", "<")


def _racional_de(e: mx.Expr, var: str, *, que: str) -> tuple[list, list]:
    """(P, Q) con e = P/Q como polinomios en ``var`` con coeficientes racionales.

    Solo + − · / potencias enteras, racionales y la variable; cualquier otra cosa
    (constantes π/e/i, raíces, funciones) se rechaza.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    uno = [Fraction(1)]

    def rec(n):
        if isinstance(n, mx.Num):
            return [Fraction(n.value)], uno
        if isinstance(n, mx.Sym):
            if n.name != var:
                _rechazar(f"{que}: «{n.name}» no es la variable «{var}»")
            return [Fraction(0), Fraction(1)], uno
        if isinstance(n, mx.Neg):
            p, q = rec(n.arg)
            return PA.escala(p, -1), q
        if isinstance(n, (mx.Add, mx.Sub)):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            a, b = PA.mul(p1, q2), PA.mul(p2, q1)
            return (PA.suma(a, b) if isinstance(n, mx.Add) else PA.resta(a, b)), PA.mul(q1, q2)
        if isinstance(n, mx.Mul):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            return PA.mul(p1, p2), PA.mul(q1, q2)
        if isinstance(n, mx.Div):
            (p1, q1), (p2, q2) = rec(n.left), rec(n.right)
            if PA.es_cero(p2):
                _rechazar(f"{que}: división por cero")
            return PA.mul(p1, q2), PA.mul(q1, p2)
        if isinstance(n, mx.Pow) and isinstance(n.exponent, mx.Num) and \
                Fraction(n.exponent.value).denominator == 1:
            k = int(Fraction(n.exponent.value))
            if abs(k) > LIMITE_GRADO_RACIONAL:
                _rechazar(f"{que}: exponente {k} fuera de alcance")
            p, q = rec(n.base)
            if k < 0:
                if PA.es_cero(p):
                    _rechazar(f"{que}: división por cero")
                p, q, k = q, p, -k
            P_, Q_ = uno, uno
            for _ in range(k):
                P_, Q_ = PA.mul(P_, p), PA.mul(Q_, q)
            return P_, Q_
        _rechazar(f"{que}: solo cocientes de polinomios en «{var}» (llegó {mx.text(n)})")

    P_, Q_ = rec(e)
    P_, Q_ = PA.norm(P_), PA.norm(Q_)
    if len(P_) - 1 > LIMITE_GRADO_RACIONAL or len(Q_) - 1 > LIMITE_GRADO_RACIONAL:
        _rechazar(f"{que}: grado mayor que {LIMITE_GRADO_RACIONAL}")
    return P_, Q_


def _evalua_pol(p: list, x: Fraction) -> Fraction:
    t = Fraction(0)
    for c in reversed(p):
        t = t * x + c
    return t


def _signo_entero_desde(H: list, desde: int, *, que: str) -> set:
    """Conjunto de signos (−1, 0, 1) que toma el polinomio H en los enteros n ≥ desde.

    Exacto: por encima de la cota de Cauchy de las raíces el signo es el del
    coeficiente principal; por debajo se evalúa cada entero.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    H = PA.norm(H)
    if PA.es_cero(H):
        return {0}
    lider = H[-1]
    cota = 1 + max((abs(c / lider) for c in H[:-1]), default=Fraction(0))
    tope = int(cota) + 1
    if tope - desde > LIMITE_COTA_SIGNO:
        _rechazar(f"{que}: la cota de las raíces ({tope}) obliga a recorrer demasiados enteros")
    signos = set()
    for n in range(desde, max(desde, tope) + 1):
        v = _evalua_pol(H, Fraction(n))
        signos.add((v > 0) - (v < 0))
    signos.add(1 if lider > 0 else -1)
    return signos


def _separa_cota(e: mx.Expr, var: str, *, que: str):
    """F(n) = R(n)·bⁿ·(n!)ᵐ: separa de los factores de primer nivel (· / −) las
    potencias b^(n + c) con b racional > 0 y c entero, y los factoriales n!
    (2026-12-07). Devuelve (resto, b, m, constante) con F = resto·constante·bⁿ·(n!)ᵐ."""
    b, m, cte = Fraction(1), 0, Fraction(1)

    def es_n(x):
        return isinstance(x, mx.Sym) and x.name == var

    def rec(x, signo):
        nonlocal b, m, cte
        if isinstance(x, mx.Mul):
            return mx.Mul(rec(x.left, signo), rec(x.right, signo))
        if isinstance(x, mx.Div):
            return mx.Div(rec(x.left, signo), rec(x.right, -signo))
        if isinstance(x, mx.Neg):
            return mx.Neg(rec(x.arg, signo))
        if isinstance(x, mx.Pow) and isinstance(x.base, mx.Num) and var in mx.variables(x.exponent):
            # b^(α·n + β) con α, β enteros = (b^α)ⁿ · b^β
            try:
                eP, eQ = _racional_de(x.exponent, var, que=que)
            except Exception:  # noqa: BLE001
                eP, eQ = [], []
            if len(eQ) != 1 or len(eP) != 2 or any(Fraction(c / eQ[0]).denominator != 1
                                                    for c in eP):
                _rechazar(f"{que}: en b^(α·n + β) hacen falta α, β enteros")
            beta, alfa = (int(c / eQ[0]) for c in eP)
            base = Fraction(x.base.value)
            if base <= 0:
                _rechazar(f"{que}: en b^(α·n + β) hace falta b > 0")
            b *= base ** (alfa * signo)
            cte *= base ** (beta * signo)
            return mx.Num(Fraction(1))
        fact = x
        k = 1
        if isinstance(x, mx.Pow) and isinstance(x.exponent, mx.Num) and \
                Fraction(x.exponent.value).denominator == 1:
            fact, k = x.base, int(Fraction(x.exponent.value))
        if isinstance(fact, mx.Call) and fact.name == "factorial" and len(fact.args) == 1 \
                and var in mx.variables(fact.args[0]):
            # (n + c)! = n!·(n+1)⋯(n+c) (c > 0) o n!/(n(n−1)⋯(n+c+1)) (c < 0)
            try:
                aP, aQ = _racional_de(fact.args[0], var, que=que)
            except Exception:  # noqa: BLE001
                aP, aQ = [], []
            if aQ != [Fraction(1)] or len(aP) != 2 or aP[1] != 1 or aP[0].denominator != 1 \
                    or abs(aP[0]) > 4:
                _rechazar(f"{que}: solo (n + c)! con c entero, |c| ≤ 4")
            c = int(aP[0])
            m += k * signo
            if abs(m) > 4 or abs(k) > 4:
                _rechazar(f"{que}: (n!)^m con |m| > 4 fuera de alcance")
            n_ = mx.Sym(var)
            poli = mx.Num(Fraction(1))
            for j in (range(1, c + 1) if c > 0 else range(0, c, -1)):
                poli = mx.Mul(poli, mx.Add(n_, mx.Num(Fraction(j))))
            exp_ = k if c >= 0 else -k
            return mx.Pow(poli, mx.Num(Fraction(exp_))) if exp_ != 1 else poli
        return x

    resto = rec(e, 1)
    return resto, b, m, cte


@dataclass(frozen=True)
class _InduccionProducto:
    """Π_{k=inicio}^{n} t(k) R F(n) para todo n ≥ base, re-derivada (2026-12-07)."""

    relacion: str


def _induccion_producto_rederivada(antes, *, que: str) -> _InduccionProducto:
    """Re-deriva Π_{k=inicio}^{n} t(k) R F(n) (R en = ≥ ≤ > <) para todo entero n ≥ base.

    ``antes`` = {var, indice, inicio, base, termino, cota, relacion}; t es cociente
    de polinomios racionales y F(n) = R(n)·bⁿ·(n!)ᵐ con R racional, b > 0 racional
    y m entero (|m| ≤ 4); bⁿ y n! solo como factores de primer nivel. Base: el producto de inicio a base se
    calcula exactamente y se compara con F(base). Paso: con G(n) = F(n)·t(n+1) −
    F(n+1), se decide EXACTAMENTE el signo de G en todos los enteros n ≥ base
    (cota de Cauchy de las raíces + evaluación entera), y para las desigualdades
    también t(n+1) > 0 (multiplicar por t no invierte la relación). «=» exige G ≡ 0.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    claves = {"var", "indice", "inicio", "base", "termino", "cota", "relacion"}
    if not isinstance(antes, dict) or set(antes) != claves:
        _rechazar(f"{que}: «antes» debe tener exactamente {', '.join(sorted(claves))}")
    var, indice = antes["var"], antes["indice"]
    for nombre in (var, indice):
        if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nombre) \
                or nombre in ("pi", "e", "i", "j", "gamma"):
            _rechazar(f"{que}: «{nombre!r}» no es un nombre de variable válido")
    if var == indice:
        _rechazar(f"{que}: el índice y la variable deben ser distintos")
    relacion = antes["relacion"]
    if relacion not in _RELACIONES_PRODUCTO:
        _rechazar(f"{que}: relación {relacion!r} no admitida")
    inicio = _racional_python(antes["inicio"], que=f"{que} (inicio)")
    (base,) = _bases_induccion([antes["base"]], que=f"{que} (base)")
    if inicio.denominator != 1 or not 0 <= inicio <= base:
        _rechazar(f"{que}: «inicio» debe ser un entero en 0..base")
    for clave in ("termino", "cota"):
        if not isinstance(antes[clave], str):
            _rechazar(f"{que}: «{clave}» debe ser texto")
    try:
        t_expr, f_expr = mx.parse(antes["termino"]), mx.parse(antes["cota"])
    except Exception as exc:  # noqa: BLE001 - un parseo ajeno no prueba nada
        _rechazar(f"{que}: no se lee ({exc})")
    tP, tQ = _racional_de(t_expr, indice, que=f"{que} (termino)")
    resto_f, b_exp, m_fact, cte_f = _separa_cota(f_expr, var, que=f"{que} (cota)")
    fP, fQ = _racional_de(resto_f, var, que=f"{que} (cota)")
    fP = PA.escala(fP, cte_f)

    def val(P_, Q_, x):
        d = _evalua_pol(Q_, Fraction(x))
        if d == 0:
            _rechazar(f"{que}: denominador nulo en {x}")
        return _evalua_pol(P_, Fraction(x)) / d

    # denominadores sin ceros en el dominio (t en k ≥ inicio, F en n ≥ base)
    if 0 in _signo_entero_desde(tQ, int(inicio), que=f"{que} (termino)") or \
            0 in _signo_entero_desde(fQ, base, que=f"{que} (cota)"):
        _rechazar(f"{que}: un denominador se anula en el dominio")
    # base
    prod = Fraction(1)
    for k in range(int(inicio), base + 1):
        prod *= val(tP, tQ, k)
    fb = val(fP, fQ, base) * b_exp ** base * Fraction(math.factorial(base)) ** m_fact
    ok_base = {"=": prod == fb, ">=": prod >= fb, "<=": prod <= fb,
               ">": prod > fb, "<": prod < fb}[relacion]
    if not ok_base:
        _rechazar(f"{que}: base n={base}: producto {prod} no cumple {relacion} {fb}")
    # paso: G(n) = F(n)·t(n+1) − F(n+1), como P/Q en n
    n1 = [Fraction(1), Fraction(1)]                      # n + 1

    def compone(p):                                      # p(n + 1)
        out = [Fraction(0)]
        for c in reversed(p):
            out = PA.suma(PA.mul(out, n1), [c])
        return out
    tP1, tQ1 = compone(tP), compone(tQ)
    fP1, fQ1 = compone(fP), compone(fQ)
    # F(n+1) = bⁿ(n!)ᵐ · [b·(n+1)ᵐ·R(n+1)]: el factor común bⁿ(n!)ᵐ > 0 no cambia el signo
    fP1 = PA.escala(fP1, b_exp)
    for _ in range(max(m_fact, 0)):
        fP1 = PA.mul(fP1, n1)
    for _ in range(max(-m_fact, 0)):
        fQ1 = PA.mul(fQ1, n1)
    num = PA.resta(PA.mul(PA.mul(fP, tP1), fQ1), PA.mul(fP1, PA.mul(fQ, tQ1)))
    den = PA.mul(PA.mul(fQ, tQ1), fQ1)
    signo_G = _signo_entero_desde(PA.mul(num, den), base, que=f"{que} (paso)")
    if relacion == "=":
        if not PA.es_cero(PA.norm(num)):
            _rechazar(f"{que}: paso: F(n)·t(n+1) ≠ F(n+1)")
    else:
        signo_t = _signo_entero_desde(PA.mul(tP1, tQ1), base, que=f"{que} (termino)")
        if signo_t != {1}:
            _rechazar(f"{que}: t(n+1) no es positivo para todo n ≥ {base}")
        if relacion in (">=", ">") and -1 in signo_G:
            _rechazar(f"{que}: paso: F(n)·t(n+1) < F(n+1) para algún n ≥ {base}")
        if relacion in ("<=", "<") and 1 in signo_G:
            _rechazar(f"{que}: paso: F(n)·t(n+1) > F(n+1) para algún n ≥ {base}")
    return _InduccionProducto(relacion)


# --- helpers de division_polinomica -----------------------------------------

def _poli_div(texto, var: str, *, que: str) -> mx.Expr:
    """Lee uno de A/B/Q/R bajo el MISMO dominio que ``induccion_polinomica``.

    Reutiliza ``_expr_polinomica`` (una variable, racionales, sin constantes ni
    nodos de cálculo/Root/Call, grado ≤ LIMITE_GRADO); sólo cambia el mensaje de
    error para que nombre el campo leído en lugar de «L y R».
    """
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: debe ser una expresión polinómica textual")
    return _expr_polinomica(texto, var, que=que)


def _coefs_normalizados(e: mx.Expr, var: str, *, que: str) -> list[Fraction]:
    """Coeficientes exactos ascendentes, recortando los ceros de más a la derecha."""
    try:
        coefs = mx._coeficientes(e, var)
    except Exception as exc:  # noqa: BLE001 - cualquier duda se rechaza (fail closed)
        _rechazar(f"{que}: no se pueden leer los coeficientes ({exc})")
    if coefs is None:
        _rechazar(f"{que}: no es un polinomio en «{var}»")
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    return coefs


def _grado_div(coefs: list[Fraction]) -> int:
    """Grado con la convención ``deg(0) = -1`` (necesaria para divisor const.)."""
    return -1 if (len(coefs) == 1 and coefs[0] == 0) else len(coefs) - 1


def _division_rederivada(antes, *, que: str) -> _Division:
    """Re-deriva ``A = B·Q + R`` con ``B ≠ 0`` y ``deg(R) < deg(B)``.

    Nunca lee el cociente o el resto declarados como prueba: construye ``B·Q+R``
    y lo compara con ``A`` por la ruta exacta de ``_exactos`` (mismo helper que
    ``induccion_polinomica``, que rechaza métodos numéricos). Los grados se leen
    de los coeficientes exactos de ``mx``, no de una evaluación en puntos.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, A, B, Q, R}}")
    if set(antes) != {"var", "A", "B", "Q", "R"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, A, B, Q y R "
                  "(sin campos anidados)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")
    A = _poli_div(antes.get("A"), var, que=f"{que} (A)")
    B = _poli_div(antes.get("B"), var, que=f"{que} (B)")
    Q = _poli_div(antes.get("Q"), var, que=f"{que} (Q)")
    R = _poli_div(antes.get("R"), var, que=f"{que} (R)")

    grado_B = _grado_div(_coefs_normalizados(B, var, que=f"{que} (B)"))
    if grado_B < 0:
        _rechazar(f"{que}: el divisor B no puede ser el polinomio cero")
    grado_R = _grado_div(_coefs_normalizados(R, var, que=f"{que} (R)"))
    if grado_R >= grado_B:
        _rechazar(f"{que}: el resto debe tener grado menor que el divisor "
                  f"(grado R = {grado_R}, grado B = {grado_B})")

    identidad = mx.Add(mx.Mul(B, Q), R)
    _exactos(A, identidad, f"{que}: A = B*Q + R por ruta exacta")
    return _Division(A, B, Q, R, var, identidad)
