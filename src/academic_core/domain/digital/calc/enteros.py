# SPDX-License-Identifier: MIT
"""Representación de enteros y aritmética en complemento a 2 (§10, propias de este laboratorio).

Representaciones de ``n`` bits: sin signo, signo-magnitud (SM), complemento a 1 (C1),
complemento a 2 (C2) y exceso K (por defecto K = 2^(n−1)). Rango, codificación y
decodificación con pasos, extensión de signo, suma y resta en C2 bit a bit con banderas.

Operandos: un número decimal (``-21``) es un **valor**; un literal ``0x…`` o ``0b…`` es un
**patrón de bits** de la anchura dada (``0xB3`` en 8 bits es 10110011, que en C2 vale −77).

Convenios de las banderas (declarados porque los fabricantes difieren):

- ``C``: acarreo de salida del sumador. En la resta ``a − b`` se calcula ``a + ~b + 1``, y
  ``C = 1`` significa **sin préstamo** (convenio de ARM y del MIPS/Beta); en x86 la bandera
  de préstamo es la negada. Se dice en el resultado.
- ``V``: desbordamiento en C2 = acarreo hacia el bit de signo XOR acarreo de salida (igual a
  «los operandos de la suma tienen el mismo signo y el resultado otro»).
- ``N``: bit de más peso del resultado. ``Z``: resultado cero.
"""

from __future__ import annotations

from academic_core.domain.digital.calc.comun import (
    MAX_BITS,
    Resultado,
    a_bits,
    agrupa,
    bits_de,
    entero,
    error,
    verificar,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

#: textos de los enteros con signo (DL-13 corte 19): números como campos; bits, como texto
TEXTOS = {
    "ent.rep.sin_signo": "sin signo",
    "ent.rep.sm": "signo-magnitud",
    "ent.rep.c1": "complemento a 1",
    "ent.rep.c2": "complemento a 2",
    "ent.rep.exceso": "exceso K",
    "ent.que.bits": "el número de bits",
    "ent.que.k": "el exceso K",
    "ent.que.valor": "el valor",
    "ent.que.operando": "el operando",
    "ent.e.sm_c1_bits": "signo-magnitud y C1 necesitan al menos 2 bits",
    "ent.e.rep": "representación desconocida «{rep}» ({lista})",
    "ent.e.rep_corta": "representación desconocida «{rep}»",
    "ent.titulo.codificar": "{v} en {rep} de {n} bits",
    "ent.e.no_cabe": "{v} no cabe en {rep} de {n} bits: el rango es [{lo}, {hi}] (desbordamiento)",
    "ent.binario": "{v} en binario con {n} bits: {b}",
    "ent.signo_negativo": "1 (negativo)",
    "ent.sm": "bit de signo {s}; magnitud |{v}| = {a} en {n} bits: {m}",
    "ent.modulo": "|{v}| = {m}",
    "ent.c1.invierte": "negativo: se invierten todos los bits → {b}",
    "ent.c2.positivo": "no negativo: {v} en binario con {n} bits = {b}",
    "ent.c2.invierte": "se invierten los bits (C1): {inv}",
    "ent.c2.suma1": "se suma 1: {inv} + 1 = {b}",
    "ent.c2.comprueba": "comprobación: 2^{n} − {a} = {r} = {b}",
    "ent.exceso": "se suma el exceso K = {k}: {v} + {k} = {s} → {b}",
    "ent.hex": "hexadecimal: 0x{h}",
    "ent.metodo.codificar": "decodificar el patrón obtenido devuelve el valor",
    "ent.titulo.decodificar": "{b} en {rep}",
    "ent.pesos": "pesos: el bit de más peso vale −2^(n−1): {suma}",
    "ent.sm.lee": "signo {s}, magnitud {m} = {v}",
    "ent.c1.negativo": "negativo: se invierten los bits y se lee la magnitud",
    "ent.c1.positivo": "no negativo: se lee tal cual",
    "ent.exceso.lee": "{u} − K ({k})",
    "ent.aviso.c1_cero": "en C1 el patrón todo unos es el «cero negativo» (−0)",
    "ent.aviso.sm_cero": "en signo-magnitud 1000… es el «cero negativo» (−0)",
    "ent.metodo.pesos": "suma de pesos posicionales",
    "ent.titulo.tabla": "{v} con {n} bits",
    "ent.no_cabe": "no cabe (rango [{lo}, {hi}])",
    "ent.fila": "{a}: {b}",
    "ent.y": "{a}; {b}",
    "ent.metodo.tabla": "cada patrón se decodifica de vuelta",
    "ent.e.anchura": "la anchura nueva debe ser mayor o igual que la actual",
    "ent.ext.c2": "se repite el bit de signo ({s}) {k} veces a la izquierda",
    "ent.ext.sm": "el signo se queda delante y se rellena la magnitud con ceros",
    "ent.ext.sin": "se rellena con ceros",
    "ent.e.extension": "la extensión de signo se define para sin signo, SM, C1 y C2",
    "ent.titulo.extender": "{b} de {n} a {m} bits ({rep})",
    "ent.metodo.extender": "el valor no cambia",
    "ent.e.mas_bits": "{x} tiene más de {n} bits",
    "ent.e.no_cabe_n": "{v} no cabe en {n} bits",
    "ent.titulo.suma": "{a} + {b} en C2 de {n} bits",
    "ent.titulo.resta": "{a} − {b} en C2 de {n} bits",
    "ent.resta": "a − b = a + (~b) + 1: ~{sb} = {nb}, acarreo inicial 1",
    "ent.bit": "bit {i}: {x} + {y} + {c} = {s} → {r}, acarreo {co}",
    "ent.decimal.suma": "en decimal: {va} + {vb} = {e}; el resultado de {n} bits vale {vr}",
    "ent.decimal.resta": "en decimal: {va} − {vb} = {e}; el resultado de {n} bits vale {vr}",
    "ent.v": "V = acarreo hacia el signo ({cs}) XOR acarreo de salida ({c}) = {v}",
    "ent.aviso.desborda": ("desbordamiento: {e} no cabe en C2 de {n} bits ([{lo}, {hi}]); el "
                           "resultado {vr} es {e} módulo 2^{n}"),
    "ent.aviso.prestamo": ("C = 1 significa «sin préstamo» (convenio ARM/MIPS); en x86 el préstamo "
                           "es la bandera negada"),
    "ent.valor.suma": "{bits} (0x{hex}) = {vr}",
    "ent.metodo.suma": "aritmética entera módulo 2^n y rango de C2",
    "ent.e.sin_negativos": "sin signo no se representan negativos",
    "ent.titulo.bits": "bits para {v} ({tipo})",
    "ent.rango": "[{lo}, {hi}]",
    "ent.vacio": "vacío",
    "ent.bits.paso": "con {n1} bits el rango es {r1}; con {n}, {r}",
    "ent.metodo.bits": "longitud en bits de la magnitud (int.bit_length)",
}
registrar(TEXTOS)

REPRESENTACIONES = ("sin_signo", "sm", "c1", "c2", "exceso")
NOMBRE = {"sin_signo": _m("ent.rep.sin_signo"), "sm": _m("ent.rep.sm"), "c1": _m("ent.rep.c1"),
          "c2": _m("ent.rep.c2"), "exceso": _m("ent.rep.exceso")}


def _n(n) -> int:
    return entero(n, _m("ent.que.bits"), 1, MAX_BITS)


def _k(n: int, k) -> int:
    return (1 << (n - 1)) if k in (None, "") else entero(k, _m("ent.que.k"), 0, (1 << n) - 1)


def rango(n, rep: str = "c2", k=None) -> tuple[int, int]:
    n = _n(n)
    if rep == "sin_signo":
        return 0, (1 << n) - 1
    if rep in ("sm", "c1"):
        if n < 2:
            raise error(_m("ent.e.sm_c1_bits"))
        return -((1 << (n - 1)) - 1), (1 << (n - 1)) - 1
    if rep == "c2":
        return -(1 << (n - 1)), (1 << (n - 1)) - 1
    if rep == "exceso":
        kk = _k(n, k)
        return -kk, (1 << n) - 1 - kk
    raise error(_m("ent.e.rep", rep=_campo(rep), lista=", ".join(REPRESENTACIONES)))


def codificar(valor, n, rep: str = "c2", k=None) -> Resultado:
    n, v = _n(n), entero(valor, _m("ent.que.valor"))
    lo, hi = rango(n, rep, k)
    res = Resultado(_m("ent.titulo.codificar", v=v, rep=NOMBRE.get(rep, rep), n=n), "")
    if not lo <= v <= hi:
        raise error(_m("ent.e.no_cabe", v=v, rep=NOMBRE[rep], n=n, lo=lo, hi=hi))
    p = res.pasos
    if rep == "sin_signo":
        b = a_bits(v, n)
        p.append(_m("ent.binario", v=v, n=n, b=b))
    elif rep == "sm":
        b = ("1" if v < 0 else "0") + a_bits(abs(v), n - 1)
        p.append(_m("ent.sm", s=_m("ent.signo_negativo") if v < 0 else "0", v=v, a=abs(v),
                    n=n - 1, m=a_bits(abs(v), n - 1)))
    elif rep == "c1":
        m = a_bits(abs(v), n)
        b = m if v >= 0 else "".join("1" if c == "0" else "0" for c in m)
        p.append(_m("ent.modulo", v=v, m=m))
        if v < 0:
            p.append(_m("ent.c1.invierte", b=b))
    elif rep == "c2":
        m = a_bits(abs(v), n)
        if v >= 0:
            b = m
            p.append(_m("ent.c2.positivo", v=v, n=n, b=b))
        else:
            inv = "".join("1" if c == "0" else "0" for c in m)
            b = a_bits(int(inv, 2) + 1, n)
            p.append(_m("ent.modulo", v=v, m=m))
            p.append(_m("ent.c2.invierte", inv=inv))
            p.append(_m("ent.c2.suma1", inv=inv, b=b))
            p.append(_m("ent.c2.comprueba", n=n, a=abs(v), r=(1 << n) + v, b=b))
    else:
        kk = _k(n, k)
        b = a_bits(v + kk, n)
        p.append(_m("ent.exceso", k=kk, v=v, s=v + kk, b=b))
    res.valor = agrupa(b, 4)
    res.datos.update(bits=b, hex=format(int(b, 2), f"0{(n + 3) // 4}X"), rango=(lo, hi))
    p.append(_m("ent.hex", h=res.datos["hex"]))
    return verificar(res, decodificar_valor(b, rep, k) == v, _m("ent.metodo.codificar"))


def decodificar_valor(bits: str, rep: str = "c2", k=None) -> int:
    bs = bits_de(bits)
    n, u = len(bs), int("".join(map(str, bs)), 2)
    if rep == "sin_signo":
        return u
    if rep == "sm":
        return -(u & ((1 << (n - 1)) - 1)) if bs[0] else u
    if rep == "c1":
        return -(((1 << n) - 1) ^ u) if bs[0] else u
    if rep == "c2":
        return u - (1 << n) if bs[0] else u
    if rep == "exceso":
        return u - _k(n, k)
    raise error(_m("ent.e.rep_corta", rep=_campo(rep)))


def decodificar(bits: str, rep: str = "c2", k=None) -> Resultado:
    bs = bits_de(bits)
    n = len(bs)
    if rep == "sm" and n < 2:      # sin bits de magnitud (como en rango(): hacen falta 2)
        raise error(_m("ent.e.sm_c1_bits"))
    b = "".join(map(str, bs))
    v = decodificar_valor(b, rep, k)
    res = Resultado(_m("ent.titulo.decodificar", b=agrupa(b), rep=NOMBRE.get(rep, rep)), str(v))
    if rep == "c2":
        pesos = [f"{'-' if i == 0 else ''}2^{n - 1 - i}" for i, c in enumerate(b) if c == "1"]
        res.pasos.append(_m("ent.pesos", suma=" + ".join(pesos) or "0"))
        alt = sum((-(1 << (n - 1)) if i == 0 else (1 << (n - 1 - i))) for i, c in enumerate(b) if c == "1")
    elif rep == "sm":
        res.pasos.append(_m("ent.sm.lee", s=b[0], m=b[1:], v=int(b[1:], 2)))
        alt = (-1 if b[0] == "1" else 1) * int(b[1:] or "0", 2)
    elif rep == "c1":
        res.pasos.append(_m("ent.c1.negativo" if b[0] == "1" else "ent.c1.positivo"))
        alt = -int("".join("1" if c == "0" else "0" for c in b), 2) if b[0] == "1" else int(b, 2)
    elif rep == "exceso":
        kk = _k(n, k)
        res.pasos.append(_m("ent.exceso.lee", u=int(b, 2), k=kk))
        alt = int(b, 2) - kk
    else:
        alt = int(b, 2)
    if rep == "c1" and set(b) == {"1"}:
        res.avisos.append(_m("ent.aviso.c1_cero"))
    if rep == "sm" and b[0] == "1" and set(b[1:]) <= {"0"}:
        res.avisos.append(_m("ent.aviso.sm_cero"))
    return verificar(res, alt == v, _m("ent.metodo.pesos"))


def tabla(valor, n, k=None) -> Resultado:
    """El valor en todas las representaciones donde cabe."""
    n, v = _n(n), entero(valor, _m("ent.que.valor"))
    res = Resultado(_m("ent.titulo.tabla", v=v, n=n), "")
    filas, reps = [], []
    for rep in REPRESENTACIONES:
        if rep in ("sm", "c1") and n < 2:
            continue                                    # no existen con 1 bit
        lo, hi = rango(n, rep, k)
        reps.append(rep)
        if lo <= v <= hi:
            filas.append((NOMBRE[rep], codificar(v, n, rep, k).datos["bits"]))
        else:
            filas.append((NOMBRE[rep], _m("ent.no_cabe", lo=lo, hi=hi)))
    res.datos["filas"] = filas
    res.pasos = [_m("ent.fila", a=a, b=b) for a, b in filas]
    valor = res.pasos[0]
    for paso in res.pasos[1:]:                # «a; b; c» como mensajes anidados
        valor = _m("ent.y", a=valor, b=paso)
    res.valor = valor
    return verificar(res, all(decodificar_valor(b, rep, k) == v for (a, b), rep in
                              zip(filas, reps) if set(b) <= {"0", "1"}),
                     _m("ent.metodo.tabla"))


def extender(bits: str, m, rep: str = "c2") -> Resultado:
    """Extensión de signo (C2 y C1 repiten el bit de signo; SM lo mueve; sin signo, ceros)."""
    b = "".join(map(str, bits_de(bits)))
    n, m = len(b), _n(m)
    if m < n:
        raise error(_m("ent.e.anchura"))
    if rep in ("c2", "c1"):
        out = b[0] * (m - n) + b
        how = _m("ent.ext.c2", s=b[0], k=m - n)
    elif rep == "sm":
        out = b[0] + "0" * (m - n) + b[1:]
        how = _m("ent.ext.sm")
    elif rep == "sin_signo":
        out = "0" * (m - n) + b
        how = _m("ent.ext.sin")
    else:
        raise error(_m("ent.e.extension"))
    res = Resultado(_m("ent.titulo.extender", b=b, n=n, m=m, rep=NOMBRE[rep]), agrupa(out), [how])
    return verificar(res, decodificar_valor(out, rep) == decodificar_valor(b, rep),
                     _m("ent.metodo.extender"))


def operando(x, n: int) -> int:
    """Patrón de ``n`` bits (0 … 2^n − 1) de un operando: ``0x``/``0b`` es un patrón; un
    decimal es un valor que debe caber en C2 (o sin signo)."""
    s = str(x).strip().replace("_", "").replace(" ", "").lower()
    if s.startswith(("0x", "0b")):
        u = int(s, 0)
        if u >= 1 << n:
            raise error(_m("ent.e.mas_bits", x=_campo(x), n=n))
        return u
    v = entero(s, _m("ent.que.operando"))
    if not -(1 << (n - 1)) <= v <= (1 << n) - 1:
        raise error(_m("ent.e.no_cabe_n", v=v, n=n))
    return v % (1 << n)


def suma_c2(a, b, n, restar: bool = False) -> Resultado:
    """Suma o resta en C2 de ``n`` bits, bit a bit, con acarreos y banderas C, V, N, Z."""
    n = _n(n)
    pa, pb = operando(a, n), operando(b, n)
    mask = (1 << n) - 1
    if restar:
        sumando, c0 = (~pb) & mask, 1
    else:
        sumando, c0 = pb, 0
    res = Resultado(_m("ent.titulo.resta" if restar else "ent.titulo.suma", a=_campo(a), b=_campo(b), n=n),
                    "")
    p = res.pasos
    sa, sb = a_bits(pa, n), a_bits(pb, n)
    if restar:
        p.append(_m("ent.resta", sb=sb, nb=a_bits(sumando, n)))
    acarreos, c, out = [c0], c0, 0
    for i in range(n):
        x, y = (pa >> i) & 1, (sumando >> i) & 1
        s = x + y + c
        out |= (s & 1) << i
        c = s >> 1
        acarreos.append(c)
        p.append(_m("ent.bit", i=i, x=x, y=y, c=acarreos[i], s=s, r=s & 1, co=c))
    C = acarreos[n]
    cin_signo = acarreos[n - 1]
    V = int(cin_signo != C)
    N = (out >> (n - 1)) & 1
    Z = int(out == 0)
    r = a_bits(out, n)
    p.append(f"  {sa}")
    p.append(f"{'−' if restar else '+'} {sb}")
    p.append(f"= {r}")
    va = pa - (1 << n) if pa >> (n - 1) else pa
    vb = pb - (1 << n) if pb >> (n - 1) else pb
    vr = out - (1 << n) if N else out
    exacto = va - vb if restar else va + vb
    p.append(_m("ent.decimal.resta" if restar else "ent.decimal.suma", va=va, vb=vb, e=exacto,
                n=n, vr=vr))
    p.append(_m("ent.v", cs=cin_signo, c=C, v=V))
    if V:
        res.avisos.append(_m("ent.aviso.desborda", e=exacto, n=n, lo=-(1 << (n - 1)),
                             hi=(1 << (n - 1)) - 1, vr=vr))
    if restar:
        res.avisos.append(_m("ent.aviso.prestamo"))
    res.valor = _m("ent.valor.suma", bits=agrupa(r), hex=format(out, f"0{(n + 3) // 4}X"), vr=vr)
    res.datos.update(bits=r, valor=vr, exacto=exacto, C=C, V=V, N=N, Z=Z,
                     hex=format(out, f"0{(n + 3) // 4}X"))
    ok = (out == (exacto % (1 << n)) and V == int(not -(1 << (n - 1)) <= exacto < (1 << (n - 1)))
          and Z == int(exacto % (1 << n) == 0))
    return verificar(res, ok, _m("ent.metodo.suma"))


def bits_necesarios(valor, con_signo: bool = True) -> Resultado:
    v = entero(valor, _m("ent.que.valor"))
    if not con_signo and v < 0:
        raise error(_m("ent.e.sin_negativos"))
    n = 1
    while True:
        lo, hi = (-(1 << (n - 1)), (1 << (n - 1)) - 1) if con_signo else (0, (1 << n) - 1)
        if lo <= v <= hi:
            break
        n += 1
    tipo = "C2" if con_signo else NOMBRE["sin_signo"]
    r1 = (_m("ent.rango", lo=-(1 << (n - 2)), hi=(1 << (n - 2)) - 1) if con_signo and n > 1 else
          _m("ent.rango", lo=0, hi=(1 << (n - 1)) - 1) if n > 1 else _m("ent.vacio"))
    res = Resultado(_m("ent.titulo.bits", v=v, tipo=tipo), str(n),
                    [_m("ent.bits.paso", n1=n - 1, r1=r1, n=n, r=_m("ent.rango", lo=lo, hi=hi))])
    alt = (abs(v) if v >= 0 else abs(v) - 1).bit_length() + (1 if con_signo else 0)
    return verificar(res, max(alt, 1) == n, _m("ent.metodo.bits"))


__all__ = [
    "REPRESENTACIONES",
    "bits_necesarios",
    "codificar",
    "decodificar",
    "decodificar_valor",
    "extender",
    "operando",
    "rango",
    "suma_c2",
    "tabla",
]
