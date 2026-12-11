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

from decimal import Decimal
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
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

MAX_FRAC = 256

#: títulos, pasos y avisos (DL-13 corte 18). Las cifras en otra base y las fracciones «a/b»
#: van como texto; un resultado en base 10 que termina, como número (la región lo escribe)
TEXTOS = {
    "bases.titulo.convertir": "{texto} (base {b1}) en base {b2}",
    "bases.valor_exacto": "Valor exacto: {v} (en base 10)",
    "bases.entera_cero": "Parte entera 0 → «0»",
    "bases.division": "{q} = {q2}·{b} + {r}   → cifra {c}",
    "bases.restos": "Los restos, leídos de abajo arriba, dan la parte entera",
    "bases.multiplica": "{f} · {b} = {x}   → cifra {c}, sigue {resto}",
    "bases.periodo": "El resto {f} ya apareció: las cifras desde la posición {pos} se repiten",
    "bases.truncado": "no termina ni se repite en {n} cifras: truncado (error < {b}^-{n})",
    "bases.metodo.convertir": "releer el resultado en la base de destino y parte entera por mathlab.bases",
    "bases.titulo.aritmetica": "{a} {op} {b} en base {base}",
    "bases.columna_suma": "columna {i}: {a} + {b} + acarreo {c} = {s} → cifra {d}, acarreo {c2}",
    "bases.acarreo_final": "acarreo final {c}",
    "bases.columna_resta": "columna {i}: {a} − {b} − préstamo {p}{pide} → cifra {d}",
    "bases.pide": " < 0 → se pide 1 ({base}) a la siguiente",
    "bases.signos_distintos": "signos distintos: se resta la magnitud menor de la mayor",
    "bases.parcial": "producto parcial por la cifra {c} (desplazado {k}): {p}",
    "bases.suma_parciales": "suma de los productos parciales: {s}",
    "bases.baja": "baja {c}: {resto} ÷ {div} = {q}, resto {r}",
    "bases.metodo.division": "cociente·divisor + resto = dividendo, |resto| < |divisor|",
    "bases.metodo.aritmetica": "aritmética entera de Python",
    "bases.valor_division": "{q} resto {r}",
    "bases.que.base": "la base",
    "bases.que.origen": "la base de origen",
    "bases.que.destino": "la base de destino",
    "bases.que.tope": "el tope de cifras fraccionarias",
    "bases.que.primero": "el primer número",
    "bases.que.segundo": "el segundo número",
    "bases.e.vacio": "número vacío",
    "bases.e.periodo": "el periodo se escribe al final entre paréntesis: 0.1(6)",
    "bases.e.periodo_fraccion": "el periodo va en la parte fraccionaria",
    "bases.e.cifras": "más de {n} cifras",
    "bases.e.cifra": "«{c}» no es una cifra de base {base} (válidas: {validas})",
    "bases.e.entero": "{que}: escribe un entero en base {base}",
    "bases.e.cifras_base": "{que}: «{s}» tiene cifras que no son de base {base}",
    "bases.e.cero": "división entre cero",
    "bases.e.operacion": "operación desconocida «{op}» (usa + − * /)",
}
registrar(TEXTOS)


def _base(b, que=None) -> int:
    return entero(b, _m("bases.que.base") if que is None else que, 2, 36)


def leer(texto: str, base: int) -> Fraction:
    """Valor exacto de un número escrito en ``base`` (signo, punto y periodo opcionales)."""
    base = _base(base)
    s = str(texto).strip().upper().replace(" ", "").replace("_", "").replace(",", ".")
    if not s:
        raise error(_m("bases.e.vacio"))
    signo = 1
    if s[0] in "+-":
        signo, s = (-1 if s[0] == "-" else 1), s[1:]
    periodo = ""
    if "(" in s:
        if not s.endswith(")") or s.count("(") != 1:
            raise error(_m("bases.e.periodo"))
        s, periodo = s[:-1].split("(")
        if "." not in s:
            raise error(_m("bases.e.periodo_fraccion"))
    ent, _, frac = s.partition(".")
    if len(ent) + len(frac) + len(periodo) > MAX_CIFRAS:
        raise error(_m("bases.e.cifras", n=MAX_CIFRAS))

    def cifras(t):
        out = []
        for c in t:
            if c not in DIGITOS[:base]:
                raise error(_m("bases.e.cifra", c=c, base=base, validas=DIGITOS[:base]))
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

    b1, b2 = _base(base_origen, _m("bases.que.origen")), _base(base_destino, _m("bases.que.destino"))
    max_frac = entero(max_frac, _m("bases.que.tope"), 1, MAX_FRAC)
    v = leer(texto, b1)
    signo, a = ("-" if v < 0 else ""), abs(v)
    n_ent, frac = a.numerator // a.denominator, a - a.numerator // a.denominator
    res = Resultado(_m("bases.titulo.convertir", texto=_campo(texto), b1=b1, b2=b2), "")
    res.pasos.append(_m("bases.valor_exacto", v=_campo(v)))
    # parte entera: división sucesiva
    digitos, q = [], n_ent
    if q == 0:
        digitos = ["0"]
        res.pasos.append(_m("bases.entera_cero"))
    while q:
        q2, r = divmod(q, b2)
        res.pasos.append(_m("bases.division", q=q, q2=q2, b=b2, r=r, c=DIGITOS[r]))
        digitos.append(DIGITOS[r])
        q = q2
    if n_ent:
        res.pasos.append(_m("bases.restos"))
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
        res.pasos.append(_m("bases.multiplica", f=_campo(f), b=b2, x=_campo(x), c=DIGITOS[d], resto=_campo(x - d)))
        cifras_f.append(DIGITOS[d])
        f = x - d
    if inicio_periodo is not None:
        res.pasos.append(_m("bases.periodo", f=_campo(f), pos=inicio_periodo + 1))
        fr = "".join(cifras_f[:inicio_periodo]) + "(" + "".join(cifras_f[inicio_periodo:]) + ")"
    else:
        fr = "".join(cifras_f)
    texto_res = signo + parte_ent + ("." + fr if fr else "")
    # un resultado en base 10 que termina es un número (con la coma de la región al mostrarlo)
    res.valor = (_m("calc.valor", v=Decimal(texto_res)) if b2 == 10 and inicio_periodo is None
                 else texto_res)
    if truncado:
        cota = Fraction(1, b2 ** max_frac)
        res.avisos.append(_m("bases.truncado", n=max_frac, b=b2))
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
    return verificar(res, ok1 and ok2, _m("bases.metodo.convertir"))


# -- aritmética por columnas en cualquier base --------------------------------------------

def _cifras(texto: str, base: int, que: str) -> tuple[int, list[int]]:
    s = str(texto).strip().upper().replace(" ", "")
    signo = 1
    if s[:1] in ("+", "-"):           # "" in "+-" sería verdadero
        signo, s = (-1 if s[0] == "-" else 1), s[1:]
    if not s or "." in s:
        raise error(_m("bases.e.entero", que=que, base=base))
    if any(c not in DIGITOS[:base] for c in s):
        raise error(_m("bases.e.cifras_base", que=que, s=s, base=base))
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
        pasos.append(_m("bases.columna_suma", i=n - 1 - i, a=DIGITOS[a[i]], b=DIGITOS[b[i]], c=c,
                        s=s, d=DIGITOS[d], c2=c2))
        out.append(d)
        c = c2
    if c:
        out.append(c)
        pasos.append(_m("bases.acarreo_final", c=c))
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
        pasos.append(_m("bases.columna_resta", i=n - 1 - i, a=DIGITOS[a[i]], b=DIGITOS[b[i]], p=p,
                        pide=_m("bases.pide", base=base) if p2 else "", d=DIGITOS[d]))
        out.append(d)
        p = p2
    return out[::-1]


def aritmetica(a: str, b: str, op: str, base: int = 10) -> Resultado:
    """``op``: ``+``, ``-``, ``*`` o ``/`` (división entera con resto)."""
    base = _base(base)
    sa, da = _cifras(a, base, _m("bases.que.primero"))
    sb, db = _cifras(b, base, _m("bases.que.segundo"))
    va, vb = sa * _valor(da, base), sb * _valor(db, base)
    pasos: list[str] = []
    res = Resultado(_m("bases.titulo.aritmetica", a=_campo(a), op=op, b=_campo(b), base=base), "", pasos)
    if op in ("+", "-"):                 # "" y "+-" no son operaciones
        vb2 = vb if op == "+" else -vb
        if (va >= 0) == (vb2 >= 0):                     # mismo signo: se suman magnitudes
            mag = _suma_cols(_desde(abs(va), base), _desde(abs(vb2), base), base, pasos)
            neg = va < 0 or (va == 0 and vb2 < 0)
        else:                                           # signos distintos: mayor − menor
            ma, mb = abs(va), abs(vb2)
            mayor, menor = (ma, mb) if ma >= mb else (mb, ma)
            pasos.append(_m("bases.signos_distintos"))
            mag = _resta_cols(_desde(mayor, base), _desde(menor, base), base, pasos)
            neg = (va < 0) if ma >= mb else (vb2 < 0)
        r = ("-" if neg and _valor(mag, base) else "") + _texto(mag)
        exacto = va + vb2
    elif op == "*":
        ma, mb = _desde(abs(va), base), _desde(abs(vb), base)
        acum = [0]
        for k, d in enumerate(reversed(mb)):
            parcial = _desde(_valor(ma, base) * d, base) + [0] * k
            pasos.append(_m("bases.parcial", c=DIGITOS[d], k=k, p=_texto(parcial)))
            acum = _desde(_valor(acum, base) + _valor(parcial, base), base)
        pasos.append(_m("bases.suma_parciales", s=_texto(acum)))
        neg = (va < 0) != (vb < 0) and va and vb
        r = ("-" if neg else "") + _texto(acum)
        exacto = va * vb
    elif op == "/":
        if vb == 0:
            raise error(_m("bases.e.cero"))
        ma, mb = abs(va), abs(vb)
        q, resto = [], 0
        for d in _desde(ma, base):
            resto = resto * base + d
            c = resto // mb
            pasos.append(_m("bases.baja", c=DIGITOS[d], resto=_texto(_desde(resto, base)),
                            div=_texto(_desde(mb, base)), q=DIGITOS[c],
                            r=_texto(_desde(resto - c * mb, base))))
            q.append(c)
            resto -= c * mb
        # división truncada hacia cero (como el hardware)
        neg = (va < 0) != (vb < 0)
        qv = _valor(q, base)
        rv = resto * (-1 if va < 0 else 1)
        r = _m("bases.valor_division", q=("-" if neg and qv else "") + _texto(q),
               r=("-" if rv < 0 else "") + _texto(_desde(abs(rv), base)))
        exacto = (int((-1 if neg else 1) * qv), rv)
        res.datos.update(cociente=exacto[0], resto=exacto[1])
        res.valor = r
        ok = exacto[0] * vb + exacto[1] == va and abs(exacto[1]) < abs(vb)
        return verificar(res, ok, _m("bases.metodo.division"))
    else:
        raise error(_m("bases.e.operacion", op=_campo(op)))
    res.valor = r
    res.datos["valor"] = exacto
    got = leer(r, base)
    return verificar(res, got == exacto, _m("bases.metodo.aritmetica"))


__all__ = ["aritmetica", "convertir", "leer"]
