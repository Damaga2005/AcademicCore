# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: leer, Convergencia, radio_convergencia.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def leer(e) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import multiple_base

    return multiple_base.leer(e)


def _d(e: expresiones_ast.Expr, v: str) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import multiple_integrando

    return multiple_integrando._limpio(DM.differentiate(e, v))


def _f(e: expresiones_ast.Expr, env: dict) -> float | None:
    v = mvexpr_evaluacion_especiales.valor_real(e, env)
    return None if v is None else float(v)


# ---------------------------------------------------------------------------
# radio e intervalo de convergencia
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Convergencia:
    radio: str                 # «oo», «0» o la expresión exacta
    intervalo: str
    extremos: tuple[str, ...] = ()

    def texto(self) -> str:
        t = f"R = {self.radio}; converge en {self.intervalo}"
        if self.extremos:
            t += " (" + "; ".join(self.extremos) + ")"
        return t


def radio_convergencia(coef: str, x: str = "x", centro="0", k: int = 1, n: str = "n",
                       trace: Trace | None = None) -> Convergencia:
    """Σ cₙ·(x − c)^(k·n): R por el criterio del cociente sobre cₙ (o de la raíz),
    y luego cada extremo como serie numérica."""
    from academic_core.domain.circuits.mathlab import (
        convergencia_base,
        convergencia_potencias,
        limites_base,
        limites_motor,
        multiple_integrando,
    )

    trace = trace if trace is not None else Trace()
    if k < 1:
        raise _error("BAD_INPUT", "k ≥ 1")
    T = convergencia_base.leer(coef, n)
    c = leer(centro)
    try:
        q = convergencia_potencias.cociente(T)
        try:
            L = limites_motor.limite(expresiones_ast.Call("abs", (q,)), n, "oo")
        except (limites_base.NoSe, ValidationError, UnsupportedError):
            q = _normaliza_n(q, n)
            trace.regla("serie.cociente_normalizado", f"|cₙ₊₁/cₙ| = |{mvexpr_presentacion.text(q)}|",
                        why="potencias de exponente n agrupadas")
            L = limites_motor.limite(expresiones_ast.Call("abs", (q,)), n, "oo")
        metodo = "cociente: L = lím |cₙ₊₁/cₙ|"
    except (limites_base.NoSe, ValidationError, UnsupportedError):
        if T.factoriales:
            raise _no("ni el cociente ni la raíz deciden el radio")
        L = limites_motor.limite(expresiones_ast.Call("exp", (expresiones_ast.Div(expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (T.expr,)),)),
                                             expresiones_ast.Sym(n)),)), n, "oo")
        metodo = "raíz: L = lím |cₙ|^(1/n)"
    trace.regla("serie.radio_L", f"{metodo} = {L.texto()}",
                why="Σ cₙ yⁿ converge si L·|y| < 1 y diverge si L·|y| > 1")
    valor = str(L.valor)
    if "∞" in valor or "oo" in valor or L.expr is None:
        Ry = expresiones_ast.Num(Fraction(0))
    elif mvexpr_valor_exacto.exact_value(L.expr) == 0:
        trace.regla("serie.radio", "L = 0 ⇒ R = ∞: converge en toda la recta")
        return Convergencia("oo", "(−∞, +∞)")
    else:
        Ry = multiple_integrando._limpio(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), L.expr))
    if mvexpr_valor_exacto.exact_value(Ry) == 0:
        trace.regla("serie.radio", "L = ∞ ⇒ R = 0: solo converge en el centro")
        return Convergencia("0", f"{{{mvexpr_presentacion.text(c)}}}")
    R = Ry if k == 1 else multiple_integrando._limpio(expresiones_ast.Root(k, Ry))
    trace.regla("serie.radio", f"R = {'1/L' if k == 1 else f'(1/L)^(1/{k})'} = {mvexpr_presentacion.text(R)}",
                why=f"y = (x − c)^{k}" if k > 1 else "R = 1/L")
    _comprueba_radio(T, n, Ry, trace)
    lo = multiple_integrando._limpio(expresiones_ast.Sub(c, R))
    hi = multiple_integrando._limpio(expresiones_ast.Add(c, R))
    extremos = []
    cerrado = []
    for nombre, signo in (("izquierdo", -1), ("derecho", 1)):
        # (x − c)^(kn) en x = c ± R vale (±1)^(kn)·Ryⁿ
        cuerpo = _normaliza_n(expresiones_ast.Mul(T.expr, expresiones_ast.Pow(Ry, expresiones_ast.Sym(n))), n)
        if not (signo > 0 or k % 2 == 0):
            cuerpo = expresiones_ast.Mul(expresiones_ast.Pow(expresiones_ast.Neg(expresiones_ast.Num(Fraction(1))), expresiones_ast.Sym(n)), cuerpo)
        termino = convergencia_base.Termino(cuerpo, T.factoriales, n)
        alterna = not (signo > 0 or k % 2 == 0)
        donde = f"x = {mvexpr_presentacion.text(lo if signo < 0 else hi)}"
        try:
            v = convergencia_potencias.convergencia(termino, trace=Trace())
            extremos.append(f"{donde}: {v.texto()}")
            cerrado.append(v.converge)
        except (UnsupportedError, ValidationError) as exc:
            abs_term = convergencia_base.Termino(_normaliza_n(expresiones_ast.Mul(T.expr, expresiones_ast.Pow(Ry, expresiones_ast.Sym(n))), n),
                                  T.factoriales, n)
            r = _raabe(abs_term, n, alterna, trace)
            if r is None:
                extremos.append(f"{donde}: sin decidir ({exc})")
                cerrado.append(None)
            else:
                extremos.append(f"{donde}: {r[1]}")
                cerrado.append(r[0])
        trace.regla("serie.extremo", extremos[-1],
                    why="en el borde el cociente vale 1 y no decide: se estudia la serie "
                        "numérica que queda")
    izq = "[" if cerrado[0] else "("
    der = "]" if cerrado[1] else ")"
    intervalo = f"{izq}{mvexpr_presentacion.text(lo)}, {mvexpr_presentacion.text(hi)}{der}"
    if None in cerrado:
        intervalo += " (algún extremo sin decidir)"
    return Convergencia(mvexpr_presentacion.text(R), intervalo, tuple(extremos))


def _normaliza_n(e: expresiones_ast.Expr, n: str) -> expresiones_ast.Expr:
    """Potencias en n a la vista: b^(n + k) = bⁿ·b^k, factores repetidos arriba y
    abajo se cancelan y Πaᵢⁿ/Πbⱼⁿ = (Πaᵢ/Πbⱼ)ⁿ. Así (n + 1)^(n + 1)/((n + 1)·nⁿ)
    queda ((n + 1)/n)ⁿ y 2ⁿ·(1/2)ⁿ queda 1."""
    from academic_core.domain.circuits.mathlab import (
        limites_pliega_tasas,
        multiple_integrando,
    )

    nums, dens = limites_pliega_tasas._factores(e)

    def parte(fs):
        base_n, otros = [], []
        for f in fs:
            if isinstance(f, expresiones_ast.Pow) and n in mvexpr_walk.variables(f.exponent):
                k = multiple_integrando._limpio(expresiones_ast.Sub(f.exponent, expresiones_ast.Sym(n)))
                kv = mvexpr_valor_exacto.exact_value(k)
                if kv is not None and not mvexpr_walk.variables(k):
                    base_n.append(f.base)
                    if kv != 0:
                        otros.append(expresiones_ast.Pow(f.base, k))
                    continue
            otros.append(f)
        return base_n, otros
    bn, on = parte(nums)
    bd, od = parte(dens)
    # cancelación textual
    textos_d = [mvexpr_presentacion.text(multiple_integrando._limpio(f)) for f in od]
    quedan_n = []
    for f in on:
        t = mvexpr_presentacion.text(multiple_integrando._limpio(f))
        if t in textos_d:
            i = textos_d.index(t)
            textos_d[i] = None
            od[i] = None
        else:
            quedan_n.append(f)
    od = [f for f in od if f is not None]
    total = limites_pliega_tasas._reconstruye(quedan_n, od)
    if bn or bd:
        base = multiple_integrando._limpio(limites_pliega_tasas._reconstruye(bn, bd))
        if mvexpr_valor_exacto.exact_value(base) != 1 or mvexpr_walk.variables(base):
            total = expresiones_ast.Mul(total, expresiones_ast.Pow(base, expresiones_ast.Sym(n)))
    return multiple_integrando._limpio(total)


def _raabe(T, n: str, alterna: bool, trace: Trace):
    """Criterio de Raabe para Σ aₙ (aₙ > 0) con aₙ₊₁/aₙ → 1: L = lím n(1 − aₙ₊₁/aₙ).
    L > 1 converge, L < 1 diverge; con signos alternos y L > 0, aₙ decrece a 0
    (aₙ ≈ C·n^(−L)) y Leibniz da la convergencia condicional."""
    from academic_core.domain.circuits.mathlab import (
        convergencia_potencias,
        limites_base,
        limites_motor,
        multiple_integrando,
    )

    try:
        q = _normaliza_n(convergencia_potencias.cociente(T), n)
        L = limites_motor.limite(expresiones_ast.Mul(expresiones_ast.Sym(n), expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), q)), n, "oo")
    except (limites_base.NoSe, ValidationError, UnsupportedError):
        return None
    if L.expr is None:
        return None
    Lv = _f(L.expr, {})
    if Lv is None:
        return None
    Lt = mvexpr_presentacion.text(multiple_integrando._limpio(L.expr))
    q_ = Fraction(Lv).limit_denominator(1000)
    if abs(float(q_) - Lv) < 1e-12:
        Lt = str(q_)
    trace.regla("serie.raabe", f"Raabe: lím n(1 − aₙ₊₁/aₙ) = {Lt}",
                why="el cociente tiende a 1 y no decide; Raabe compara con Σ n^(−L)")
    if Lv > 1:
        return True, f"converge absolutamente (Raabe: L = {Lt} > 1)"
    if Lv < 1:
        if alterna and Lv > 0:
            return True, (f"converge condicionalmente (Raabe: L = {Lt} < 1, no "
                          "absolutamente; L > 0 ⇒ |aₙ| decrece a 0: Leibniz)")
        if alterna:
            return False, f"diverge (Raabe: L = {Lt} ≤ 0: |aₙ| no tiende a 0)"
        return False, f"diverge (Raabe: L = {Lt} < 1)"
    return None


def _log_coef(T, n: str, m: int) -> float:
    """ln|cₘ| con cada factorial sustituido por su valor entero exacto (independiente
    del criterio del cociente y de la simplificación)."""
    v = mvexpr_walk.substitute(T.expr, n, expresiones_ast.Num(Fraction(m)))
    for i, a in enumerate(T.factoriales):
        am = mvexpr_valor_exacto.exact_value(mvexpr_walk.substitute(a, n, expresiones_ast.Num(Fraction(m))))
        if am is None or Fraction(am).denominator != 1 or am < 0:
            raise ValueError
        v = mvexpr_walk.substitute(v, f"F_{i}", expresiones_ast.Num(Fraction(math.factorial(int(am)))))
    base = _f(v, {})
    if base is None or base == 0 or not math.isfinite(base):
        raise ValueError
    return math.log(abs(base))


def _comprueba_radio(T, n: str, Ry: expresiones_ast.Expr, trace: Trace) -> None:
    """|cₘ/cₘ₊₁| en m y 2m y extrapolación de Richardson (el cociente se acerca a R
    como R·(1 + c/m + …))."""
    def ratio(m):
        return math.exp(_log_coef(T, n, m) - _log_coef(T, n, m + 1))
    est = None
    for m in (60, 40, 25, 12):
        try:
            r1, r2 = ratio(m), ratio(2 * m)
            est = 2 * r2 - r1
            break
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
    if est is None:
        trace.aviso("serie.radio_num", "sin comprobación numérica del radio (desborda)")
        return
    R = float(mvexpr_evaluacion_especiales.valor_real(Ry, {}))
    if abs(est - R) > 0.02 * max(1.0, R):
        raise _error("INTERNAL", f"|cₙ/cₙ₊₁| extrapolado ≈ {est:.6g}, lejos de R = {R:.6g}")
    trace.verificacion("serie.radio_num", f"|cₙ/cₙ₊₁| en n = {m} y {2 * m}, extrapolado: "
                       f"{est:.6g} (R = {R:.6g})",
                       why="cociente con los factoriales como enteros exactos, sin pasar "
                           "por la simplificación ni por el límite")
