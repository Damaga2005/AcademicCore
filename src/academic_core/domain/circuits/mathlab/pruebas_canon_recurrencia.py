# SPDX-License-Identifier: MIT
"""Forma canonica y recurrencias, en el bloque escindido de ``pruebas.py``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``pruebas_canon_recurrencia.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _equiv_triestado, _exacto_seguro, _bits_acotados, _canon_limpio, _canon_mul, _canon_exp, _canon_sucede, _canon_afin, _cerrada_acotada, _recurrencia_rederivada.
"""

from __future__ import annotations

import re
from fractions import Fraction
from math import comb

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.pruebas_base import (
    LIMITE_BITS_EXP,
    LIMITE_GRADO,
    LIMITE_INDICE_INICIO,
    LIMITE_INICIO,
    LIMITE_TERMINOS_EXP,
    _exactos,
    _racional_literal,
    _racional_python,
    _rechazar,
    _Recurrencia,
)


def _equiv_triestado(a: mx.Expr, b: mx.Expr, motivo: str) -> bool:
    """Igualdad decidida por ``check_equivalence`` (mismo helper exacto).

    ``True``: el comparador encontró una ruta exacta. ``False``: no encontró
    forma normal común (NO es una desigualdad probada; quien llama debe decidir
    por otra ruta exacta). Un método numérico se rechaza SIEMPRE, aunque el
    comparador diga que coinciden: aquí nunca se acepta un muestreo.
    """
    try:
        igual, metodo, _detalle = V.check_equivalence(a, b)
    except Exception as exc:  # noqa: BLE001 - un comparador que revienta no prueba
        _rechazar(f"{motivo}: el comparador exacto falló ({exc})")
    if any(k in metodo for k in ("numér", "puntos", "muestre")):
        _rechazar(f"{motivo}: el método no es exacto ({metodo}); se rechaza")
    return bool(igual)


def _exacto_seguro(e: mx.Expr) -> Fraction | None:
    """``mx.exact_value`` sin lanzar: cualquier duda se convierte en ``None``."""
    try:
        return mx.exact_value(e)
    except Exception:  # noqa: BLE001
        return None


# -- recurrencia_lineal: sintaxis y forma normal acotada c·b^n·n^k -----------

#: sintaxis literal y explícita de la recurrencia y de la forma cerrada. El
#: función es siempre ``a``, el desplazamiento siempre +1 y la variable debe
#: coincidir con el campo ``var``; ``s`` puede escribirse con signo separado.
_REC_RE = re.compile(
    r"^\s*a\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\+\s*1\s*\)\s*=\s*"
    r"(.+?)\s*\*\s*a\(\s*\1\s*\)\s*([+-])\s*(.+?)\s*$"
)
_CERRADA_RE = re.compile(
    r"^\s*a\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)\s*=\s*(.+?)\s*$"
)

#: término ``(base, k)`` de la forma normal: coeficiente · base^n · n^k.
#: ``base = 1`` es la parte polinómica (1^n = 1). Todo coeficiente es Fraction.
_Termino = tuple[Fraction, int]


def _bits_acotados(v: Fraction) -> bool:
    return (v.numerator.bit_length() <= LIMITE_BITS_EXP and
            v.denominator.bit_length() <= LIMITE_BITS_EXP)


def _canon_limpio(out: dict[_Termino, Fraction], que: str) -> dict[_Termino, Fraction] | None:
    limpio = {k: v for k, v in out.items() if v != 0}
    if len(limpio) > LIMITE_TERMINOS_EXP or any(not _bits_acotados(v) for v in limpio.values()):
        return None
    return limpio


def _canon_mul(a: dict[_Termino, Fraction] | None,
               b: dict[_Termino, Fraction] | None,
               que: str) -> dict[_Termino, Fraction] | None:
    if a is None or b is None:
        return None
    out: dict[_Termino, Fraction] = {}
    for (base1, k1), c1 in a.items():
        for (base2, k2), c2 in b.items():
            k = k1 + k2
            if k > LIMITE_GRADO:
                return None
            base = base1 * base2
            if base <= 0 or not _bits_acotados(base):
                return None
            out[(base, k)] = out.get((base, k), Fraction(0)) + c1 * c2
    return _canon_limpio(out, que)


def _canon_exp(e: mx.Expr, var: str, que: str, presupuesto: list[int]
               ) -> dict[_Termino, Fraction] | None:
    """Normaliza ``Σ c·b^n·n^k`` con Fraction, o ``None`` si sale del dominio.

    Es una forma normal ACOTADA, no un probador general: b racional positivo,
    exponente entero de n acotado, k ≤ LIMITE_GRADO y presupuesto de nodos.
    Ninguna ruta usa números de coma flotante.
    """
    presupuesto[0] -= 1
    if presupuesto[0] < 0:
        return None
    if isinstance(e, mx.Num):
        return {(Fraction(1), 0): e.value} if _bits_acotados(e.value) else None
    if isinstance(e, mx.Sym):
        return {(Fraction(1), 1): Fraction(1)} if e.name == var else None
    if isinstance(e, mx.Neg):
        hijo = _canon_exp(e.arg, var, que, presupuesto)
        return None if hijo is None else {k: -v for k, v in hijo.items()}
    if isinstance(e, (mx.Add, mx.Sub)):
        izq = _canon_exp(e.left, var, que, presupuesto)
        der = _canon_exp(e.right, var, que, presupuesto)
        if izq is None or der is None:
            return None
        signo = Fraction(1) if isinstance(e, mx.Add) else Fraction(-1)
        out = dict(izq)
        for k, v in der.items():
            out[k] = out.get(k, Fraction(0)) + signo * v
        return _canon_limpio(out, que)
    if isinstance(e, mx.Mul):
        return _canon_mul(_canon_exp(e.left, var, que, presupuesto),
                          _canon_exp(e.right, var, que, presupuesto), que)
    if isinstance(e, mx.Div):
        denominador = _exacto_seguro(e.right)
        if denominador is None or denominador == 0 or not _bits_acotados(denominador):
            return None
        hijo = _canon_exp(e.left, var, que, presupuesto)
        if hijo is None:
            return None
        return _canon_limpio({k: v / denominador for k, v in hijo.items()}, que)
    if isinstance(e, mx.Pow):
        exp = e.exponent
        if isinstance(exp, mx.Num):
            m = exp.value
            if m.denominator != 1 or not 0 <= m <= LIMITE_GRADO:
                return None
            base = _canon_exp(e.base, var, que, presupuesto)
            if base is None:
                return None
            out: dict[_Termino, Fraction] = {(Fraction(1), 0): Fraction(1)}
            for _ in range(int(m)):
                out = _canon_mul(out, base, que)
                if out is None:
                    return None
            return out
        if isinstance(exp, mx.Sym) and exp.name == var:
            base = _exacto_seguro(e.base)
            if base is None or base <= 0 or not _bits_acotados(base):
                return None
            return {(base, 0): Fraction(1)}
        if isinstance(exp, mx.Add):
            if isinstance(exp.left, mx.Sym) and exp.left.name == var and \
                    isinstance(exp.right, mx.Num):
                m = exp.right.value
            elif isinstance(exp.right, mx.Sym) and exp.right.name == var and \
                    isinstance(exp.left, mx.Num):
                m = exp.left.value
            else:
                return None
        elif isinstance(exp, mx.Sub) and isinstance(exp.left, mx.Sym) and \
                exp.left.name == var and isinstance(exp.right, mx.Num):
            m = -exp.right.value
        else:
            return None
        if m.denominator != 1 or abs(m) > LIMITE_GRADO:
            return None
        base = _exacto_seguro(e.base)
        if base is None or base <= 0 or not _bits_acotados(base):
            return None
        return {(base, 0): base ** int(m)}
    return None


def _canon_sucede(canon: dict[_Termino, Fraction], que: str
                  ) -> dict[_Termino, Fraction] | None:
    """C(n) → C(n+1): bⁿ·nᵏ ↦ b·bⁿ·Σⱼ C(k,j)·nʲ (binomial exacto)."""
    out: dict[_Termino, Fraction] = {}
    for (base, k), coef in canon.items():
        for j in range(k + 1):
            out[(base, j)] = out.get((base, j), Fraction(0)) + coef * base * comb(k, j)
    return _canon_limpio(out, que)


def _canon_afin(canon: dict[_Termino, Fraction], r: Fraction, s: Fraction, que: str
                ) -> dict[_Termino, Fraction] | None:
    """C(n) → r·C(n) + s en la misma forma normal acotada."""
    out: dict[_Termino, Fraction] = {k: v * r for k, v in canon.items()}
    out[(Fraction(1), 0)] = out.get((Fraction(1), 0), Fraction(0)) + s
    return _canon_limpio(out, que)


def _cerrada_acotada(texto, var: str, *, que: str) -> mx.Expr:
    """Lee la forma cerrada y exige que entre en el dominio ``c·b^n·n^k``."""
    if not isinstance(texto, str) or not texto.strip():
        _rechazar(f"{que}: la forma cerrada debe ser texto «a({var}) = <expr>»")
    try:
        e = mx.parse(texto)
    except Exception as exc:  # noqa: BLE001
        _rechazar(f"{que}: «{texto}» no se lee como expresión ({exc})")
    libres = mx.variables(e)
    if libres - {var}:
        _rechazar(f"{que}: la forma cerrada usa variables distintas de «{var}»")
    if mx.constants(e):
        _rechazar(f"{que}: la forma cerrada contiene constantes libres (π, e, i)")
    if _canon_exp(e, var, que, [LIMITE_TERMINOS_EXP * 4]) is None:
        _rechazar(f"{que}: forma cerrada fuera del dominio acotado c·b^n·n^k "
                  f"(b racional positivo, grado ≤ {LIMITE_GRADO}, sin raíces ni funciones)")
    return e


def _recurrencia_rederivada(antes, *, que: str) -> _Recurrencia:
    """Re-deriva la condición inicial y el paso n→n+1; nunca lee ``despues``.

    NOTA de honestidad: verifica que la forma cerrada SATISFACE la recurrencia
    y los datos iniciales. NO prueba unicidad para funciones arbitrarias: no
    hay cuantificador sobre funciones en este certificado.
    """
    if not isinstance(antes, dict):
        _rechazar(f"{que}: «antes» debe ser un dict {{var, inicio, recurrencia, cerrada}}")
    if set(antes) != {"var", "inicio", "recurrencia", "cerrada"}:
        _rechazar(f"{que}: «antes» debe tener exactamente var, inicio, recurrencia y "
                  f"cerrada (sin campos anidados)")
    var = antes.get("var")
    if not isinstance(var, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", var):
        _rechazar(f"{que}: «{var!r}» no es un nombre de variable válido")
    if var in ("pi", "e", "i", "j", "gamma"):
        _rechazar(f"{que}: «{var}» es un nombre reservado, no una variable")

    rec_texto = antes.get("recurrencia")
    if not isinstance(rec_texto, str):
        _rechazar(f"{que}: «recurrencia» debe ser texto «a(n+1) = r*a(n) + s»")
    m = _REC_RE.fullmatch(rec_texto)
    if not m:
        _rechazar(f"{que}: la recurrencia debe escribirse literalmente "
                  f"«a({var}+1) = r*a({var}) + s» (r, s racionales exactos)")
    if m.group(1) != var:
        _rechazar(f"{que}: la variable de la recurrencia es «{m.group(1)}», no «{var}»")
    r = _racional_literal(m.group(2), que=f"{que} (r)")
    s = _racional_literal(m.group(4), que=f"{que} (s)")
    if m.group(3) == "-":
        s = -s

    crudo = antes.get("inicio")
    if not isinstance(crudo, dict) or not 1 <= len(crudo) <= LIMITE_INICIO:
        _rechazar(f"{que}: «inicio» debe tener entre 1 y {LIMITE_INICIO} entradas")
    inicial: list[tuple[int, Fraction]] = []
    for clave, valor in crudo.items():
        if not isinstance(clave, str) or not re.fullmatch(r"[0-9]+", clave.strip()):
            _rechazar(f"{que}: el índice inicial «{clave!r}» debe ser un entero literal")
        indice = int(clave.strip())
        if indice > LIMITE_INDICE_INICIO:
            _rechazar(f"{que}: el índice inicial {indice} supera {LIMITE_INDICE_INICIO}")
        inicial.append((indice, _racional_python(valor, que=f"{que} (inicio)")))
    if len({i for i, _ in inicial}) != len(inicial):
        _rechazar(f"{que}: hay índices iniciales duplicados")
    inicial.sort()

    mc = _CERRADA_RE.fullmatch(antes.get("cerrada") if isinstance(antes.get("cerrada"), str) else "")
    if not mc:
        _rechazar(f"{que}: «cerrada» debe ser texto «a({var}) = <expr>»")
    if mc.group(1) != var:
        _rechazar(f"{que}: la variable de la cerrada es «{mc.group(1)}», no «{var}»")
    F = _cerrada_acotada(mc.group(2), var, que=f"{que} (cerrada)")

    # (1) condición(es) inicial(es): sustituir y comparar por ruta exacta.
    for indice, valor in inicial:
        sustituida = mx.substitute(F, var, mx.Num(Fraction(indice)))
        _exactos(sustituida, mx.Num(valor), f"{que}: condición inicial n={indice}")

    # (2) paso simbólico n→n+1. Primero el mismo comparador exacto que usa
    # induccion_polinomica; cuando no hay forma normal común (2^n) se decide con
    # la forma normal acotada de arriba, también sin ningún método numérico.
    n_mas_uno = mx.Add(mx.Sym(var), mx.Num(Fraction(1)))
    paso_F = mx.substitute(F, var, n_mas_uno)
    objetivo = mx.Add(mx.Mul(mx.Num(r), F), mx.Num(s))
    if not _equiv_triestado(paso_F, objetivo, f"{que}: paso n→n+1"):
        canon = _canon_exp(F, var, que, [LIMITE_TERMINOS_EXP * 4])
        derivado = _canon_sucede(canon, que) if canon is not None else None
        declarado = _canon_afin(canon, r, s, que) if canon is not None else None
        if canon is None or derivado is None or declarado is None or derivado != declarado:
            _rechazar(f"{que}: el paso n→n+1 no satisface la recurrencia declarada")
    return _Recurrencia(var, F, mx.Call("a", (mx.Sym(var),)), r, s, tuple(inicial))
