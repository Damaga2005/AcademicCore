# SPDX-License-Identifier: MIT
"""Un número con decimales, de otra manera: en fracción (también los periódicos: ``0.1(6)``, ``0.1666...``) y en notación científica."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError

_SUPER = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def _lee(texto: object) -> tuple[str, str, str, str]:
    """(signo, parte entera, decimales, periodo)."""
    t = re.sub(r"\s", "", str(texto)).replace(",", ".").replace("−", "-").replace("…", "...")
    m = re.fullmatch(r"([-+]?)(\d*)(?:\.(\d*)(?:\((\d+)\)|(\.\.\.))?)?", t)
    if not m or not (m[2] or m[3] or m[4]) or len(t) > 200:
        raise ValidationError(f"BAD_INPUT: «{texto}» no es un número con decimales; uno periódico se escribe 0.1(6) o 0.1666...")
    signo, entera, dec, periodo = m[1].strip("+"), m[2] or "0", m[3] or "", m[4] or ""
    if m[5]:                                                # 0.1666...: lo que se repite al final, al menos dos veces
        r = re.search(r"(\d+?)\1+$", dec)
        if not r:
            raise ValidationError(f"BAD_INPUT: en «{texto}» no se ve qué se repite: escribe el periodo entre paréntesis, como 0.1(6)")
        dec, periodo = dec[: r.start()], r[1]
    return signo, entera, dec, periodo


def _valor(signo: str, entera: str, dec: str, periodo: str) -> Fraction:
    v = Fraction(int(entera + dec), 10 ** len(dec))
    if periodo:
        v += Fraction(int(periodo), (10 ** len(periodo) - 1) * 10 ** len(dec))
    return -v if signo else v


def fraccion(texto: object, trace: Trace) -> dict[str, str]:
    signo, entera, dec, periodo = p = _lee(texto)
    v = _valor(*p)
    if periodo:
        arriba, abajo = int(entera + dec + periodo) - int(entera + dec), "9" * len(periodo) + "0" * len(dec)
        trace.regla("decimal.periodico", f"Arriba, el número sin coma menos la parte que no se repite: {int(entera + dec + periodo)} − {int(entera + dec)} = {arriba}. Abajo, un 9 por cada cifra que se repite y un 0 por cada decimal que no: {abajo}",
                    why="al multiplicar por 10 y por 100… y restar, la parte que no acaba desaparece")
        if Fraction(arriba, int(abajo)) != abs(v):
            raise ValidationError("DISCREPANT: las dos cuentas no dan lo mismo")
    else:
        trace.regla("decimal.exacto", f"Se quita la coma y se divide entre un 1 con tantos ceros como decimales: {signo}{int(entera + dec)}/{10 ** len(dec)}, y se simplifica")
    # al revés: se divide y tienen que salir las mismas cifras
    resto, cifras = abs(v) % 1, ""
    for _ in range(len(dec) + 3 * len(periodo)):
        resto *= 10
        cifras += str(int(resto))
        resto %= 1
    if v != int(v) and cifras != dec + periodo * 3 or not periodo and resto:
        nueves = set(periodo) == {"9"}
        if not nueves:
            raise ValidationError("DISCREPANT: al dividir no salen las mismas cifras")
    trace.verificacion("decimal.division", f"Dividiendo {abs(v.numerator)} entre {v.denominator} salen las mismas cifras" if not periodo or set(periodo) != {"9"} else "Un 9 que se repite sin fin vale lo mismo que subir una cifra")
    out = {"Fracción": str(v)}
    if abs(v) > 1 and v.denominator != 1:
        out["Número mixto"] = f"{'−' if v < 0 else ''}{abs(v.numerator) // v.denominator} y {Fraction(abs(v.numerator) % v.denominator, v.denominator)}"
    repite = re.search(r"(\d+?)\1\1*$", dec)
    if not periodo and repite and len(repite[0]) >= 3 and int(repite[1]):
        otra = _valor(signo, entera, dec[: repite.start()], repite[1])
        out["Si se repite sin fin"] = f"{otra} (0,{repite[1] * 3}…)" if entera == "0" and not dec[: repite.start()] else str(otra)
    return out


def cientifica(texto: object, trace: Trace) -> dict[str, str]:
    t = re.sub(r"\s", "", str(texto)).replace(",", ".").replace("−", "-")
    m = re.fullmatch(r"([-+]?)(\d*)\.?(\d*)(?:(?:e|\*10\^|·10\^|x10\^)\(?([-+]?\d+)\)?)?", t, re.IGNORECASE)
    if not m or not (m[2] or m[3]) or len(t) > 200 or abs(int(m[4] or 0)) > 5000:
        raise ValidationError(f"BAD_INPUT: «{texto}» no es un número")
    cifras, e = m[2] + m[3], len(m[2]) + int(m[4] or 0)
    quita = len(cifras) - len(cifras.lstrip("0"))
    cifras, e = cifras.lstrip("0"), e - quita - 1
    if not cifras:
        return {"Notación científica": "0"}
    if "." not in t:                                        # 4500 → 4,5·10³
        cifras = cifras.rstrip("0")
    mantisa = cifras[0] + ("," + cifras[1:] if cifras[1:] else "")
    if Fraction(int(cifras), 10 ** (len(cifras) - 1)) * Fraction(10) ** e != Fraction(int(m[2] + m[3]), 10 ** len(m[3])) * Fraction(10) ** int(m[4] or 0):
        raise ValidationError("DISCREPANT: no vale lo mismo")
    trace.regla("decimal.cientifica", f"La coma se pone detrás de la primera cifra que no es 0 y se cuenta cuánto se ha movido: {abs(e)} {'lugar' if abs(e) == 1 else 'lugares'} a la {'izquierda' if e >= 0 else 'derecha'}")
    trace.verificacion("decimal.vale", "Al deshacer la cuenta sale el mismo número")
    out = {"Notación científica": f"{'−' if m[1] == '-' else ''}{mantisa}·10{str(e).translate(_SUPER)}"}
    ing = e - e % 3
    if ing != e:
        c = cifras.ljust(e % 3 + 1, "0")
        out["Con exponente múltiplo de 3"] = f"{'−' if m[1] == '-' else ''}{c[: e % 3 + 1]}" + ("," + c[e % 3 + 1:] if c[e % 3 + 1:] else "") + f"·10{str(ing).translate(_SUPER)}"
    return out


def redondeo(texto: object, trace: Trace, decimales: object = None, significativas: object = None, truncar: bool = False) -> dict[str, str]:
    """El número con unas cifras: el 5 sube (alejándose del 0), como en clase. Decimales negativos: decenas, centenas…"""
    v = _valor(*_lee(texto))
    if (decimales is None) == (significativas is None):
        raise ValidationError("BAD_INPUT: di con cuántos decimales o con cuántas cifras significativas")
    try:
        k = int(str(decimales if significativas is None else significativas))
    except ValueError as e:
        raise ValidationError("BAD_INPUT: las cifras se cuentan con un número entero") from e
    if significativas is not None:
        if not 1 <= k <= 60:
            raise ValidationError("BAD_INPUT: entre 1 y 60 cifras significativas")
        if v:
            e = 0                                           # 10^e ≤ |v| < 10^(e+1)
            while abs(v) >= Fraction(10) ** (e + 1):
                e += 1
            while abs(v) < Fraction(10) ** e:
                e -= 1
            k = k - 1 - e
    if not -60 <= k <= 200:
        raise ValidationError("BAD_INPUT: demasiadas cifras")
    paso = Fraction(10) ** -k
    n = abs(v) // paso
    resto = abs(v) - n * paso
    sube = not truncar and 2 * resto >= paso
    r = (n + sube) * paso
    if significativas is not None and v and r >= Fraction(10) ** (int(str(significativas)) - k):          # 0,0996 → 0,10: al subir hay una cifra más delante
        k -= 1
    if not (abs(abs(v) - r) * 2 <= paso or truncar and 0 <= abs(v) - r < paso):
        raise ValidationError("DISCREPANT: el redondeo queda demasiado lejos")
    trace.regla("decimal.redondeo", "Se quitan las cifras que siguen, sin mirar nada más" if truncar else f"Lo que se quita {'llega a la mitad o la pasa: la última cifra sube uno' if sube else 'no llega a la mitad: se quita sin más'}")
    trace.verificacion("decimal.redondeo_cerca", "Lo que se pierde es menos que una unidad de la última cifra" if truncar else "Lo que se pierde no pasa de media unidad de la última cifra")
    r = -r if v < 0 else r
    if k > 0:
        cifras = str(int(abs(r) * 10**k)).rjust(k + 1, "0")
        texto_r = f"{'−' if r < 0 else ''}{cifras[:-k]},{cifras[-k:]}"
    else:
        texto_r = str(int(r)).replace("-", "−")
    error = abs(v - r)
    return {"Truncado" if truncar else "Redondeado": texto_r, "Se pierde": str(error) if error.denominator > 10**9 or not _acaba(error) else _coma(error)}


def _acaba(v: Fraction) -> bool:
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    return d == 1


def _coma(v: Fraction) -> str:
    k = 0
    while (v * 10**k).denominator != 1:
        k += 1
    if not k:
        return str(v)
    c = str(int(v * 10**k)).rjust(k + 1, "0")
    return f"{c[:-k]},{c[-k:]}"


__all__ = ["cientifica", "fraccion", "redondeo"]
