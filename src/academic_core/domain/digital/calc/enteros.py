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

REPRESENTACIONES = ("sin_signo", "sm", "c1", "c2", "exceso")
NOMBRE = {"sin_signo": "sin signo", "sm": "signo-magnitud", "c1": "complemento a 1",
          "c2": "complemento a 2", "exceso": "exceso K"}


def _n(n) -> int:
    return entero(n, "el número de bits", 1, MAX_BITS)


def _k(n: int, k) -> int:
    return (1 << (n - 1)) if k in (None, "") else entero(k, "el exceso K", 0, (1 << n) - 1)


def rango(n, rep: str = "c2", k=None) -> tuple[int, int]:
    n = _n(n)
    if rep == "sin_signo":
        return 0, (1 << n) - 1
    if rep in ("sm", "c1"):
        if n < 2:
            raise error("signo-magnitud y C1 necesitan al menos 2 bits")
        return -((1 << (n - 1)) - 1), (1 << (n - 1)) - 1
    if rep == "c2":
        return -(1 << (n - 1)), (1 << (n - 1)) - 1
    if rep == "exceso":
        kk = _k(n, k)
        return -kk, (1 << n) - 1 - kk
    raise error(f"representación desconocida «{rep}» ({', '.join(REPRESENTACIONES)})")


def codificar(valor, n, rep: str = "c2", k=None) -> Resultado:
    n, v = _n(n), entero(valor, "el valor")
    lo, hi = rango(n, rep, k)
    res = Resultado(f"{v} en {NOMBRE.get(rep, rep)} de {n} bits", "")
    if not lo <= v <= hi:
        raise error(f"{v} no cabe en {NOMBRE[rep]} de {n} bits: el rango es [{lo}, {hi}] "
                    "(desbordamiento)")
    p = res.pasos
    if rep == "sin_signo":
        b = a_bits(v, n)
        p.append(f"{v} en binario con {n} bits: {b}")
    elif rep == "sm":
        b = ("1" if v < 0 else "0") + a_bits(abs(v), n - 1)
        p.append(f"bit de signo {'1 (negativo)' if v < 0 else '0'}; magnitud |{v}| = "
                 f"{abs(v)} en {n - 1} bits: {a_bits(abs(v), n - 1)}")
    elif rep == "c1":
        m = a_bits(abs(v), n)
        b = m if v >= 0 else "".join("1" if c == "0" else "0" for c in m)
        p.append(f"|{v}| = {m}")
        if v < 0:
            p.append(f"negativo: se invierten todos los bits → {b}")
    elif rep == "c2":
        m = a_bits(abs(v), n)
        if v >= 0:
            b = m
            p.append(f"no negativo: {v} en binario con {n} bits = {b}")
        else:
            inv = "".join("1" if c == "0" else "0" for c in m)
            b = a_bits(int(inv, 2) + 1, n)
            p.append(f"|{v}| = {m}")
            p.append(f"se invierten los bits (C1): {inv}")
            p.append(f"se suma 1: {inv} + 1 = {b}")
            p.append(f"comprobación: 2^{n} − {abs(v)} = {(1 << n) + v} = {b}")
    else:
        kk = _k(n, k)
        b = a_bits(v + kk, n)
        p.append(f"se suma el exceso K = {kk}: {v} + {kk} = {v + kk} → {b}")
    res.valor = agrupa(b, 4)
    res.datos.update(bits=b, hex=format(int(b, 2), f"0{(n + 3) // 4}X"), rango=(lo, hi))
    p.append(f"hexadecimal: 0x{res.datos['hex']}")
    return verificar(res, decodificar_valor(b, rep, k) == v,
                     "decodificar el patrón obtenido devuelve el valor")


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
    raise error(f"representación desconocida «{rep}»")


def decodificar(bits: str, rep: str = "c2", k=None) -> Resultado:
    bs = bits_de(bits)
    n = len(bs)
    b = "".join(map(str, bs))
    v = decodificar_valor(b, rep, k)
    res = Resultado(f"{agrupa(b)} en {NOMBRE.get(rep, rep)}", str(v))
    if rep == "c2":
        pesos = [f"{'-' if i == 0 else ''}2^{n - 1 - i}" for i, c in enumerate(b) if c == "1"]
        res.pasos.append("pesos: el bit de más peso vale −2^(n−1): " + (" + ".join(pesos) or "0"))
        alt = sum((-(1 << (n - 1)) if i == 0 else (1 << (n - 1 - i))) for i, c in enumerate(b) if c == "1")
    elif rep == "sm":
        res.pasos.append(f"signo {b[0]}, magnitud {b[1:]} = {int(b[1:], 2)}")
        alt = (-1 if b[0] == "1" else 1) * int(b[1:] or "0", 2)
    elif rep == "c1":
        res.pasos.append("negativo: se invierten los bits y se lee la magnitud" if b[0] == "1"
                         else "no negativo: se lee tal cual")
        alt = -int("".join("1" if c == "0" else "0" for c in b), 2) if b[0] == "1" else int(b, 2)
    elif rep == "exceso":
        kk = _k(n, k)
        res.pasos.append(f"{int(b, 2)} − K ({kk})")
        alt = int(b, 2) - kk
    else:
        alt = int(b, 2)
    if rep == "c1" and set(b) == {"1"}:
        res.avisos.append("en C1 el patrón todo unos es el «cero negativo» (−0)")
    if rep == "sm" and b[0] == "1" and set(b[1:]) <= {"0"}:
        res.avisos.append("en signo-magnitud 1000… es el «cero negativo» (−0)")
    return verificar(res, alt == v, "suma de pesos posicionales")


def tabla(valor, n, k=None) -> Resultado:
    """El valor en todas las representaciones donde cabe."""
    n, v = _n(n), entero(valor, "el valor")
    res = Resultado(f"{v} con {n} bits", "")
    filas, reps = [], []
    for rep in REPRESENTACIONES:
        if rep in ("sm", "c1") and n < 2:
            continue                                    # no existen con 1 bit
        lo, hi = rango(n, rep, k)
        reps.append(rep)
        if lo <= v <= hi:
            filas.append((NOMBRE[rep], codificar(v, n, rep, k).datos["bits"]))
        else:
            filas.append((NOMBRE[rep], f"no cabe (rango [{lo}, {hi}])"))
    res.datos["filas"] = filas
    res.valor = "; ".join(f"{a}: {b}" for a, b in filas)
    res.pasos = [f"{a}: {b}" for a, b in filas]
    return verificar(res, all(decodificar_valor(b, rep, k) == v for (a, b), rep in
                              zip(filas, reps) if set(b) <= {"0", "1"}),
                     "cada patrón se decodifica de vuelta")


def extender(bits: str, m, rep: str = "c2") -> Resultado:
    """Extensión de signo (C2 y C1 repiten el bit de signo; SM lo mueve; sin signo, ceros)."""
    b = "".join(map(str, bits_de(bits)))
    n, m = len(b), _n(m)
    if m < n:
        raise error("la anchura nueva debe ser mayor o igual que la actual")
    if rep in ("c2", "c1"):
        out = b[0] * (m - n) + b
        how = f"se repite el bit de signo ({b[0]}) {m - n} veces a la izquierda"
    elif rep == "sm":
        out = b[0] + "0" * (m - n) + b[1:]
        how = "el signo se queda delante y se rellena la magnitud con ceros"
    elif rep == "sin_signo":
        out = "0" * (m - n) + b
        how = "se rellena con ceros"
    else:
        raise error("la extensión de signo se define para sin signo, SM, C1 y C2")
    res = Resultado(f"{b} de {n} a {m} bits ({NOMBRE[rep]})", agrupa(out), [how])
    return verificar(res, decodificar_valor(out, rep) == decodificar_valor(b, rep),
                     "el valor no cambia")


def operando(x, n: int) -> int:
    """Patrón de ``n`` bits (0 … 2^n − 1) de un operando: ``0x``/``0b`` es un patrón; un
    decimal es un valor que debe caber en C2 (o sin signo)."""
    s = str(x).strip().replace("_", "").replace(" ", "").lower()
    if s.startswith(("0x", "0b")):
        u = int(s, 0)
        if u >= 1 << n:
            raise error(f"{x} tiene más de {n} bits")
        return u
    v = entero(s, "el operando")
    if not -(1 << (n - 1)) <= v <= (1 << n) - 1:
        raise error(f"{v} no cabe en {n} bits")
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
    res = Resultado(f"{a} {'−' if restar else '+'} {b} en C2 de {n} bits", "")
    p = res.pasos
    sa, sb = a_bits(pa, n), a_bits(pb, n)
    if restar:
        p.append(f"a − b = a + (~b) + 1: ~{sb} = {a_bits(sumando, n)}, acarreo inicial 1")
    acarreos, c, out = [c0], c0, 0
    for i in range(n):
        x, y = (pa >> i) & 1, (sumando >> i) & 1
        s = x + y + c
        out |= (s & 1) << i
        c = s >> 1
        acarreos.append(c)
        p.append(f"bit {i}: {x} + {y} + {acarreos[i]} = {s} → {s & 1}, acarreo {c}")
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
    p.append(f"en decimal: {va} {'−' if restar else '+'} {vb} = {exacto}; el resultado de "
             f"{n} bits vale {vr}")
    p.append(f"V = acarreo hacia el signo ({cin_signo}) XOR acarreo de salida ({C}) = {V}")
    if V:
        res.avisos.append(f"desbordamiento: {exacto} no cabe en C2 de {n} bits "
                          f"([{-(1 << (n - 1))}, {(1 << (n - 1)) - 1}]); el resultado "
                          f"{vr} es {exacto} módulo 2^{n}")
    if restar:
        res.avisos.append("C = 1 significa «sin préstamo» (convenio ARM/MIPS); en x86 el "
                          "préstamo es la bandera negada")
    res.valor = f"{agrupa(r)} (0x{format(out, f'0{(n + 3) // 4}X')}) = {vr}"
    res.datos.update(bits=r, valor=vr, exacto=exacto, C=C, V=V, N=N, Z=Z,
                     hex=format(out, f"0{(n + 3) // 4}X"))
    ok = (out == (exacto % (1 << n)) and V == int(not -(1 << (n - 1)) <= exacto < (1 << (n - 1)))
          and Z == int(exacto % (1 << n) == 0))
    return verificar(res, ok, "aritmética entera módulo 2^n y rango de C2")


def bits_necesarios(valor, con_signo: bool = True) -> Resultado:
    v = entero(valor, "el valor")
    if not con_signo and v < 0:
        raise error("sin signo no se representan negativos")
    n = 1
    while True:
        lo, hi = (-(1 << (n - 1)), (1 << (n - 1)) - 1) if con_signo else (0, (1 << n) - 1)
        if lo <= v <= hi:
            break
        n += 1
    tipo = "C2" if con_signo else "sin signo"
    res = Resultado(f"bits para {v} ({tipo})", str(n),
                    [f"con {n - 1} bits el rango es "
                     + (f"[{-(1 << (n - 2))}, {(1 << (n - 2)) - 1}]" if con_signo and n > 1 else
                        f"[0, {(1 << (n - 1)) - 1}]" if n > 1 else "vacío")
                     + f"; con {n}, [{lo}, {hi}]"])
    alt = (abs(v) if v >= 0 else abs(v) - 1).bit_length() + (1 if con_signo else 0)
    return verificar(res, max(alt, 1) == n, "longitud en bits de la magnitud (int.bit_length)")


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
