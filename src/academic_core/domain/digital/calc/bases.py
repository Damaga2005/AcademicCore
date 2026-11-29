# SPDX-License-Identifier: MIT
"""Conversor de bases 2–36 con parte fraccionaria y aritmética en cualquier base (§10).

Reparto con ``MATH_LAB`` (§23.3): la conversión **entera** entre bases es de
``mathlab.bases`` (``a_base``/``de_base``); aquí se usa **como segundo camino** para
verificar la parte entera, y se añade lo que allí no hay: la **parte fraccionaria**
(multiplicación sucesiva, con detección exacta del periodo), la agrupación en 3/4 bits y
la aritmética por columnas en cualquier base con los acarreos y préstamos visibles.

Notación del periodo: ``0.0(0011)`` = 0.0001100110011… (las cifras entre paréntesis se
repiten). Si no termina ni se repite dentro del tope de cifras, el resultado se trunca y
se dice, con su cota de error.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.digital.calc.comun import (
    DIGITOS,
    MAX_CIFRAS,
    Resultado,
    agrupa,
    entero,
    error,
    verificar,
)

MAX_FRAC = 256


def _base(b, que="la base") -> int:
    return entero(b, que, 2, 36)


def leer(texto: str, base: int) -> Fraction:
    """Valor exacto de un número escrito en ``base`` (signo, punto y periodo opcionales)."""
    base = _base(base)
    s = str(texto).strip().upper().replace(" ", "").replace("_", "").replace(",", ".")
    if not s:
        raise error("número vacío")
    signo = 1
    if s[0] in "+-":
        signo, s = (-1 if s[0] == "-" else 1), s[1:]
    periodo = ""
    if "(" in s:
        if not s.endswith(")") or s.count("(") != 1:
            raise error("el periodo se escribe al final entre paréntesis: 0.1(6)")
        s, periodo = s[:-1].split("(")
        if "." not in s:
            raise error("el periodo va en la parte fraccionaria")
    ent, _, frac = s.partition(".")
    if len(ent) + len(frac) + len(periodo) > MAX_CIFRAS:
        raise error(f"más de {MAX_CIFRAS} cifras")

    def cifras(t):
        out = []
        for c in t:
            if c not in DIGITOS[:base]:
                raise error(f"«{c}» no es una cifra de base {base} (válidas: {DIGITOS[:base]})")
            out.append(DIGITOS.index(c))
        return out
    v = Fraction(0)
    for d in cifras(ent or "0"):
        v = v * base + d
    for k, d in enumerate(cifras(frac), 1):
        v += Fraction(d, base ** k)
    if periodo:
        p = cifras(periodo)
        bloque = 0
        for d in p:
            bloque = bloque * base + d
        # 0.(p) desplazado tras len(frac) cifras: bloque / (b^L − 1) / b^len(frac)
        v += Fraction(bloque, (base ** len(p) - 1) * base ** len(frac))
    return signo * v


def convertir(texto: str, base_origen: int = 10, base_destino: int = 2,
              max_frac: int = 64) -> Resultado:
    """Convierte con pasos: división sucesiva (parte entera) y multiplicación sucesiva
    (parte fraccionaria), detectando el periodo de forma exacta."""
    from academic_core.domain.circuits.mathlab.bases import a_base, de_base

    b1, b2 = _base(base_origen, "la base de origen"), _base(base_destino, "la base de destino")
    max_frac = entero(max_frac, "el tope de cifras fraccionarias", 1, MAX_FRAC)
    v = leer(texto, b1)
    signo, a = ("-" if v < 0 else ""), abs(v)
    n_ent, frac = a.numerator // a.denominator, a - a.numerator // a.denominator
    res = Resultado(f"{texto} (base {b1}) en base {b2}", "")
    res.pasos.append(f"Valor exacto: {v} (en base 10)")
    # parte entera: división sucesiva
    digitos, q = [], n_ent
    if q == 0:
        digitos = ["0"]
        res.pasos.append("Parte entera 0 → «0»")
    while q:
        q2, r = divmod(q, b2)
        res.pasos.append(f"{q} = {q2}·{b2} + {r}   → cifra {DIGITOS[r]}")
        digitos.append(DIGITOS[r])
        q = q2
    if n_ent:
        res.pasos.append("Los restos, leídos de abajo arriba, dan la parte entera")
    parte_ent = "".join(reversed(digitos)) if n_ent else "0"
    # parte fraccionaria: multiplicación sucesiva con memoria de restos (periodo exacto)
    cifras_f: list[str] = []
    visto: dict[Fraction, int] = {}
    inicio_periodo = None
    truncado = False
    f = frac
    while f:
        if f in visto:
            inicio_periodo = visto[f]
            break
        if len(cifras_f) >= max_frac:
            truncado = True
            break
        visto[f] = len(cifras_f)
        x = f * b2
        d = x.numerator // x.denominator
        res.pasos.append(f"{f} · {b2} = {x}   → cifra {DIGITOS[d]}, sigue {x - d}")
        cifras_f.append(DIGITOS[d])
        f = x - d
    if inicio_periodo is not None:
        res.pasos.append(f"El resto {f} ya apareció: las cifras desde la posición "
                         f"{inicio_periodo + 1} se repiten")
        fr = "".join(cifras_f[:inicio_periodo]) + "(" + "".join(cifras_f[inicio_periodo:]) + ")"
    else:
        fr = "".join(cifras_f)
    texto_res = signo + parte_ent + ("." + fr if fr else "")
    res.valor = texto_res
    if truncado:
        cota = Fraction(1, b2 ** max_frac)
        res.avisos.append(f"no termina ni se repite en {max_frac} cifras: truncado "
                          f"(error < {b2}^-{max_frac})")
        res.datos["cota_error"] = cota
    if b2 == 2:
        res.datos["agrupado_4"] = signo + agrupa(parte_ent, 4) + ("." + fr if fr else "")
        res.datos["agrupado_3"] = signo + agrupa(parte_ent, 3) + ("." + fr if fr else "")
    res.datos.update(valor=v, entera=parte_ent, fraccion=fr, periodo=inicio_periodo is not None,
                     truncado=truncado)
    # verificación: (1) volver a leer el resultado; (2) la parte entera por mathlab
    if truncado:
        atras = leer(texto_res, b2)
        ok1 = abs(abs(v) - abs(atras)) < Fraction(1, b2 ** max_frac)
    else:
        ok1 = leer(texto_res, b2) == v
    ok2 = de_base(a_base(n_ent, b2), b2) == n_ent and a_base(n_ent, b2) == parte_ent
    return verificar(res, ok1 and ok2, "releer el resultado en la base de destino y parte "
                     "entera por mathlab.bases")


# -- aritmética por columnas en cualquier base --------------------------------------------

def _cifras(texto: str, base: int, que: str) -> tuple[int, list[int]]:
    s = str(texto).strip().upper().replace(" ", "")
    signo = 1
    if s[:1] in "+-":
        signo, s = (-1 if s[0] == "-" else 1), s[1:]
    if not s or "." in s:
        raise error(f"{que}: escribe un entero en base {base}")
    if any(c not in DIGITOS[:base] for c in s):
        raise error(f"{que}: «{s}» tiene cifras que no son de base {base}")
    return signo, [DIGITOS.index(c) for c in s]


def _texto(ds: list[int]) -> str:
    s = "".join(DIGITOS[d] for d in ds).lstrip("0")
    return s or "0"


def _valor(ds: list[int], base: int) -> int:
    v = 0
    for d in ds:
        v = v * base + d
    return v


def _desde(v: int, base: int) -> list[int]:
    if v == 0:
        return [0]
    out = []
    while v:
        v, r = divmod(v, base)
        out.append(r)
    return out[::-1]


def _suma_cols(a: list[int], b: list[int], base: int, pasos: list[str]) -> list[int]:
    n = max(len(a), len(b))
    a, b = [0] * (n - len(a)) + a, [0] * (n - len(b)) + b
    out, c = [], 0
    for i in range(n - 1, -1, -1):
        s = a[i] + b[i] + c
        d, c2 = s % base, s // base
        pasos.append(f"columna {n - 1 - i}: {DIGITOS[a[i]]} + {DIGITOS[b[i]]} + acarreo {c} = "
                     f"{s} → cifra {DIGITOS[d]}, acarreo {c2}")
        out.append(d)
        c = c2
    if c:
        out.append(c)
        pasos.append(f"acarreo final {c}")
    return out[::-1]


def _resta_cols(a: list[int], b: list[int], base: int, pasos: list[str]) -> list[int]:
    """a − b con a ≥ b, préstamo por columna."""
    n = len(a)
    b = [0] * (n - len(b)) + b
    out, p = [], 0
    for i in range(n - 1, -1, -1):
        s = a[i] - b[i] - p
        p2 = 1 if s < 0 else 0
        d = s + base * p2
        pasos.append(f"columna {n - 1 - i}: {DIGITOS[a[i]]} − {DIGITOS[b[i]]} − préstamo {p}"
                     + (f" < 0 → se pide 1 ({base}) a la siguiente" if p2 else "")
                     + f" → cifra {DIGITOS[d]}")
        out.append(d)
        p = p2
    return out[::-1]


def aritmetica(a: str, b: str, op: str, base: int = 10) -> Resultado:
    """``op``: ``+``, ``-``, ``*`` o ``/`` (división entera con resto)."""
    base = _base(base)
    sa, da = _cifras(a, base, "el primer número")
    sb, db = _cifras(b, base, "el segundo número")
    va, vb = sa * _valor(da, base), sb * _valor(db, base)
    pasos: list[str] = []
    res = Resultado(f"{a} {op} {b} en base {base}", "", pasos)
    if op in "+-":
        vb2 = vb if op == "+" else -vb
        if (va >= 0) == (vb2 >= 0):                     # mismo signo: se suman magnitudes
            mag = _suma_cols(_desde(abs(va), base), _desde(abs(vb2), base), base, pasos)
            neg = va < 0 or (va == 0 and vb2 < 0)
        else:                                           # signos distintos: mayor − menor
            ma, mb = abs(va), abs(vb2)
            mayor, menor = (ma, mb) if ma >= mb else (mb, ma)
            pasos.append("signos distintos: se resta la magnitud menor de la mayor")
            mag = _resta_cols(_desde(mayor, base), _desde(menor, base), base, pasos)
            neg = (va < 0) if ma >= mb else (vb2 < 0)
        r = ("-" if neg and _valor(mag, base) else "") + _texto(mag)
        exacto = va + vb2
    elif op == "*":
        ma, mb = _desde(abs(va), base), _desde(abs(vb), base)
        acum = [0]
        for k, d in enumerate(reversed(mb)):
            parcial = _desde(_valor(ma, base) * d, base) + [0] * k
            pasos.append(f"producto parcial por la cifra {DIGITOS[d]} (desplazado {k}): "
                         f"{_texto(parcial)}")
            acum = _desde(_valor(acum, base) + _valor(parcial, base), base)
        pasos.append(f"suma de los productos parciales: {_texto(acum)}")
        neg = (va < 0) != (vb < 0) and va and vb
        r = ("-" if neg else "") + _texto(acum)
        exacto = va * vb
    elif op == "/":
        if vb == 0:
            raise error("división entre cero")
        ma, mb = abs(va), abs(vb)
        q, resto = [], 0
        for d in _desde(ma, base):
            resto = resto * base + d
            c = resto // mb
            pasos.append(f"baja {DIGITOS[d]}: {_texto(_desde(resto, base))} ÷ "
                         f"{_texto(_desde(mb, base))} = {DIGITOS[c]}, resto "
                         f"{_texto(_desde(resto - c * mb, base))}")
            q.append(c)
            resto -= c * mb
        # división truncada hacia cero (como el hardware)
        neg = (va < 0) != (vb < 0)
        qv = _valor(q, base)
        rv = resto * (-1 if va < 0 else 1)
        r = ("-" if neg and qv else "") + _texto(q) + f" resto {('-' if rv < 0 else '')}{_texto(_desde(abs(rv), base))}"
        exacto = (int((-1 if neg else 1) * qv), rv)
        res.datos.update(cociente=exacto[0], resto=exacto[1])
        res.valor = r
        ok = exacto[0] * vb + exacto[1] == va and abs(exacto[1]) < abs(vb)
        return verificar(res, ok, "cociente·divisor + resto = dividendo, |resto| < |divisor|")
    else:
        raise error(f"operación desconocida «{op}» (usa + − * /)")
    res.valor = r
    res.datos["valor"] = exacto
    got = leer(r, base)
    return verificar(res, got == exacto, "aritmética entera de Python")


__all__ = ["aritmetica", "convertir", "leer"]
