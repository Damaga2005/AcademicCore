# SPDX-License-Identifier: MIT
"""Sumar, restar, multiplicar y dividir en binario, octal, hexadecimal o cualquier base, cifra a cifra como a mano."""

from __future__ import annotations

from academic_core.domain.circuits.mathlab.discreta_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace

_CIFRAS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _lee(t: str, base: int) -> list[int]:
    t = str(t).strip().upper()
    if not t or len(t) > 200 or any(c not in _CIFRAS[:base] for c in t):
        raise _error("BAD_INPUT", f"«{t}» no está escrito en base {base}")
    return [_CIFRAS.index(c) for c in reversed(t)]


def _valor(cifras: list[int], base: int) -> int:
    v = 0
    for c in reversed(cifras):
        v = v * base + c
    return v


def _texto(cifras: list[int]) -> str:
    return "".join(_CIFRAS[c] for c in reversed(cifras)).lstrip("0") or "0"


def _de(v: int, base: int) -> list[int]:
    out = []
    while v:
        v, c = divmod(v, base)
        out.append(c)
    return out or [0]


def _suma(a: list[int], b: list[int], base: int) -> tuple[list[int], list[int]]:
    out, llevan, me_llevo = [], [], 0
    for i in range(max(len(a), len(b))):
        me_llevo, c = divmod((a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0) + me_llevo, base)
        out.append(c)
        llevan.append(me_llevo)
    return out + ([me_llevo] if me_llevo else []), llevan


def _resta(a: list[int], b: list[int], base: int) -> tuple[list[int], list[int]]:
    out, llevan, me_llevo = [], [], 0
    for i in range(len(a)):
        d = a[i] - (b[i] if i < len(b) else 0) - me_llevo
        me_llevo = int(d < 0)
        out.append(d + base * me_llevo)
        llevan.append(me_llevo)
    return out, llevan


def cuenta(a: str, signo: str, b: str, base: int, trace: Trace) -> dict[str, str]:
    if not 2 <= base <= 36:
        raise _error("BAD_INPUT", "la base va de 2 a 36")
    x, y = _lee(a, base), _lee(b, base)
    vx, vy = _valor(x, base), _valor(y, base)
    trace.metodo("base.cuenta", f"Se hace cifra a cifra, como en base 10, pero llevando una al llegar a {base}", why=f"en base {base} no hay ninguna cifra que valga {base}: al llegar ahí se pasa a la columna siguiente")
    out: dict[str, str] = {}
    if signo == "+":
        r, llevan = _suma(x, y, base)
        trace.regla("base.llevadas", "de derecha a izquierda se llevan: " + ", ".join(map(str, llevan)))
        out["Suma"], v, debe = _texto(r), _valor(r, base), vx + vy
    elif signo == "-":
        menor = vx < vy
        r, llevan = _resta(*((y, x) if menor else (x, y)), base)
        trace.regla("base.llevadas", ("el segundo es mayor: se resta al revés y sale negativo; " if menor else "") + "de derecha a izquierda se llevan: " + ", ".join(map(str, llevan)))
        out["Resta"], v, debe = ("-" if menor else "") + _texto(r), (-1 if menor else 1) * _valor(r, base), vx - vy
    elif signo == "*":
        total, filas = [0], []
        for i, c in enumerate(y):
            fila: list[int] = [0]
            for _ in range(c):                              # tantas veces como diga la cifra, solo con sumas
                fila = _suma(fila, x, base)[0]
            filas.append(_texto(fila) + "0" * i if _valor(fila, base) else "0")
            total = _suma(total, [0] * i + fila, base)[0]
        trace.regla("base.filas", "las filas que se suman: " + ", ".join(filas))
        out["Producto"], v, debe = _texto(total), _valor(total, base), vx * vy
    elif signo == "/":
        if not vy:
            raise _error("BAD_INPUT", "no se puede dividir entre 0")
        cociente, resto = [], [0]
        for c in reversed(x):                               # se baja una cifra y se resta mientras se pueda
            resto, veces = _de(_valor([c, *resto], base), base), 0
            while _valor(resto, base) >= vy:
                resto, veces = _resta(resto, y, base)[0], veces + 1
            cociente.append(veces)
        q = cociente[::-1]
        out["Cociente"], out["Resto"], v, debe = _texto(q), _texto(resto), _valor(q, base) * vy + _valor(resto, base), vx
    else:
        raise _error("BAD_INPUT", "la cuenta es +, −, × o ÷")
    if v != debe:
        raise _error("DISCREPANT", "cifra a cifra y en base 10 no sale lo mismo")
    en_diez = f"{vx} {dict(zip('+-*/', '+−×÷'))[signo]} {vy} = " + (f"{vx // vy}" + (f", resto {vx % vy}" if vx % vy else "") if signo == "/" else str(debe))
    trace.verificacion("base.en_diez", en_diez)
    return out | {"En base 10": en_diez}


__all__ = ["cuenta"]
