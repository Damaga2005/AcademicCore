# SPDX-License-Identifier: MIT
"""Multiplicación y división de hardware paso a paso (§10).

- Suma-desplazamiento (sin signo): un producto parcial por cada 1 del multiplicador.
- Booth radix-2 (C2): registros A, Q, Q₋₁ y M; según (Q₀, Q₋₁) se suma o resta M y se
  desplaza aritméticamente a la derecha.
- Booth radix-4 (C2): el multiplicador se recodifica en cifras {−2, −1, 0, 1, 2} a partir de
  ternas solapadas (b₂ᵢ₊₁, b₂ᵢ, b₂ᵢ₋₁).
- División restauradora y no restauradora (sin signo): registros A (resto) y Q (cociente).

Cada paso deja el contenido de los registros. La verificación es la aritmética entera
(producto, cociente y resto de Python), que no comparte ningún paso con los algoritmos.
"""

from __future__ import annotations

from academic_core.domain.digital.calc.comun import (
    MAX_BITS,
    Resultado,
    a_bits,
    entero,
    error,
    verificar,
)
from academic_core.domain.digital.calc.enteros import operando
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

#: textos de la multiplicación y la división (DL-13 corte 19); registros y bits, como texto
TEXTOS = {
    "mul.que.bits": "el número de bits",
    "mul.que.multiplicando": "el multiplicando",
    "mul.que.multiplicador": "el multiplicador",
    "mul.que.dividendo": "el dividendo",
    "mul.que.divisor": "el divisor",
    "mul.titulo.suma_desp": "{a} × {b} (suma-desplazamiento, {n} bits)",
    "mul.suma_desp.uno": ("bit {i} del multiplicador = 1: se suma {m} desplazado {i} → {p}; "
                          "acumulado {acum}"),
    "mul.suma_desp.cero": "bit {i} = 0: no se suma nada",
    "mul.valor": "{bits} = {v}",
    "mul.metodo.producto": "producto entero",
    "mul.e.radix": "Booth admite radix 2 o 4",
    "mul.titulo.booth2": "{a} × {b} (Booth radix-2, {n} bits)",
    "mul.booth2.inicio": ("M = {m}, −M = {menos_m} (A con {na} bits para que −M siempre quepa), "
                          "A = {a}, Q = {q}, Q₋₁ = 0"),
    "mul.booth2.nada": "{par} → sin operación",
    "mul.booth2.paso": "paso {k}: (Q₀,Q₋₁) = {op}; desplazamiento aritmético → A = {a}, Q = {q}, Q₋₁ = {q1}",
    "mul.booth2.recodificacion": "recodificación de Booth (de b{n} a b0): {cifras}",
    "mul.metodo.booth2": "producto entero con signo y la recodificación vale el multiplicador",
    "mul.titulo.booth4": "{a} × {b} (Booth radix-4, {n} bits)",
    "mul.booth4.terna": "terna (b{i1}, b{i}, b{i0}) = {terna} → cifra {d} (peso 4^{k})",
    "mul.booth4.parcial": "producto parcial {d}·M·4^{i} = {p}; acumulado {acum}",
    "mul.metodo.booth4": "producto entero y la recodificación vale el multiplicador",
    "mul.e.cero": "división entre cero",
    "mul.restauradora": "restauradora",
    "mul.no_restauradora": "no restauradora",
    "mul.titulo.division": "{a} ÷ {b} (división {tipo}, {n} bits)",
    "mul.div.inicio": "A = 0, Q = {q}, M = {m}",
    "mul.div.restaura": "A − M < 0 → Q₀ = 0 y se restaura A",
    "mul.div.no_restaura": "A − M ≥ 0 → Q₀ = 1",
    "mul.div.negativo": "A era negativo → A = 2A + M; Q₀ = {q0}",
    "mul.div.positivo": "A era ≥ 0 → A = 2A − M; Q₀ = {q0}",
    "mul.div.paso": "paso {k}: desplaza (A,Q) a la izquierda; {txt} → A = {a}, Q = {q}",
    "mul.div.correccion": "corrección final: A < 0 → A = A + M = {a}",
    "mul.valor.division": "cociente {q} ({bits}), resto {r}",
    "mul.metodo.division": "divmod entero",
}
registrar(TEXTOS)


def _n(n) -> int:
    return entero(n, _m("mul.que.bits"), 2, MAX_BITS // 2)


def _con_signo(u: int, n: int) -> int:
    return u - (1 << n) if u >> (n - 1) & 1 else u


def suma_desplazamiento(a, b, n) -> Resultado:
    n = _n(n)
    ma = entero(a, _m("mul.que.multiplicando"), 0, (1 << n) - 1)
    mb = entero(b, _m("mul.que.multiplicador"), 0, (1 << n) - 1)
    res = Resultado(_m("mul.titulo.suma_desp", a=ma, b=mb, n=n), "")
    acum = 0
    for i in range(n):
        if (mb >> i) & 1:
            parcial = ma << i
            acum += parcial
            res.pasos.append(_m("mul.suma_desp.uno", i=i, m=a_bits(ma, n), p=a_bits(parcial, 2 * n),
                                acum=a_bits(acum, 2 * n)))
        else:
            res.pasos.append(_m("mul.suma_desp.cero", i=i))
    res.valor = _m("mul.valor", bits=a_bits(acum, 2 * n), v=acum)
    res.datos.update(producto=acum, bits=a_bits(acum, 2 * n))
    return verificar(res, acum == ma * mb, _m("mul.metodo.producto"))


def booth(a, b, n, radix: int = 2) -> Resultado:
    n = _n(n)
    pm, pq = operando(a, n), operando(b, n)
    vm, vq = _con_signo(pm, n), _con_signo(pq, n)
    if radix == 4:
        return _booth4(vm, vq, pm, pq, n)
    if radix != 2:
        raise error(_m("mul.e.radix"))
    # A tiene n + 1 bits: con M = −2^(n−1), −M no cabe en n bits (desbordaría)
    na = n + 1
    mask_a, mask_q = (1 << na) - 1, (1 << n) - 1
    M_a = vm & mask_a
    A, Q, Q1 = 0, pq, 0
    cifras: list[int] = []                 # recodificación de Booth: Q₋₁ − Q₀ en cada paso
    registros: list[tuple[str, str, int]] = []
    res = Resultado(_m("mul.titulo.booth2", a=vm, b=vq, n=n), "")
    res.pasos.append(_m("mul.booth2.inicio", m=a_bits(M_a, na), menos_m=a_bits(-vm, na), na=na,
                        a=a_bits(0, na), q=a_bits(pq, n)))
    for paso in range(1, n + 1):
        par = (Q & 1, Q1)
        if par == (1, 0):
            A = (A - M_a) & mask_a
            op = "10 → A = A − M"
        elif par == (0, 1):
            A = (A + M_a) & mask_a
            op = "01 → A = A + M"
        else:
            op = _m("mul.booth2.nada", par=f"{par[0]}{par[1]}")
        cifras.append(par[1] - par[0])
        # desplazamiento aritmético a la derecha de (A, Q, Q₋₁)
        Q1 = Q & 1
        Q = ((Q >> 1) | ((A & 1) << (n - 1))) & mask_q
        A = ((A >> 1) | (A & (1 << (na - 1)))) & mask_a
        res.pasos.append(_m("mul.booth2.paso", k=paso, op=op, a=a_bits(A, na), q=a_bits(Q, n), q1=Q1))
        registros.append((a_bits(A, na), a_bits(Q, n), Q1))
    prod = _con_signo((A << n) | Q, na + n)
    res.valor = _m("mul.valor", bits=a_bits(prod, 2 * n), v=prod)
    res.pasos.append(_m("mul.booth2.recodificacion", n=n - 1,
                        cifras=" ".join(f"{d:+d}" if d else "0" for d in reversed(cifras))))
    res.datos.update(producto=prod, bits=a_bits(prod, 2 * n), cifras=cifras, registros=registros)
    recod = sum(d << i for i, d in enumerate(cifras))
    return verificar(res, prod == vm * vq and recod == vq,
                     _m("mul.metodo.booth2"))


def _booth4(vm, vq, pm, pq, n) -> Resultado:
    m = n + (n % 2)                                         # anchura par (extensión de signo)
    q = pq | (((1 << (m - n)) - 1) << n if vq < 0 and m > n else 0)
    res = Resultado(_m("mul.titulo.booth4", a=vm, b=vq, n=n), "")
    tabla = {0b000: 0, 0b001: 1, 0b010: 1, 0b011: 2, 0b100: -2, 0b101: -1, 0b110: -1, 0b111: 0}
    cifras = []
    prev = 0
    for i in range(0, m, 2):
        terna = (((q >> (i + 1)) & 1) << 2) | (((q >> i) & 1) << 1) | prev
        d = tabla[terna]
        cifras.append(d)
        res.pasos.append(_m("mul.booth4.terna", i1=i + 1, i=i, i0=i - 1, terna=format(terna, "03b"),
                            d=f"{d:+d}", k=i // 2))
        prev = (q >> (i + 1)) & 1
    acum = 0
    for i, d in enumerate(cifras):
        parcial = d * vm * (4 ** i)
        acum += parcial
        res.pasos.append(_m("mul.booth4.parcial", d=f"{d:+d}", i=i, p=parcial, acum=acum))
    res.valor = _m("mul.valor", bits=a_bits(acum, 2 * n), v=acum)
    res.datos.update(producto=acum, cifras=cifras, bits=a_bits(acum, 2 * n))
    recod = sum(d * 4 ** i for i, d in enumerate(cifras))
    return verificar(res, acum == vm * vq and recod == vq,
                     _m("mul.metodo.booth4"))


def division(a, b, n, restauradora: bool = True) -> Resultado:
    n = _n(n)
    dividendo = entero(a, _m("mul.que.dividendo"), 0, (1 << n) - 1)
    divisor = entero(b, _m("mul.que.divisor"), 0, (1 << n) - 1)
    if divisor == 0:
        raise error(_m("mul.e.cero"))
    tipo = _m("mul.restauradora" if restauradora else "mul.no_restauradora")
    res = Resultado(_m("mul.titulo.division", a=dividendo, b=divisor, tipo=tipo, n=n), "")
    A, Q, M = 0, dividendo, divisor
    res.pasos.append(_m("mul.div.inicio", q=a_bits(Q, n), m=a_bits(M, n)))
    registros = []
    for paso in range(1, n + 1):
        if restauradora:
            A = (A << 1) | ((Q >> (n - 1)) & 1)
            Q = (Q << 1) & ((1 << n) - 1)
            A -= M
            if A < 0:
                A += M
                txt = _m("mul.div.restaura")
            else:
                Q |= 1
                txt = _m("mul.div.no_restaura")
        else:
            neg = A < 0
            A = (A << 1) | ((Q >> (n - 1)) & 1)
            Q = (Q << 1) & ((1 << n) - 1)
            A = A + M if neg else A - M
            if A >= 0:
                Q |= 1
            txt = _m("mul.div.negativo" if neg else "mul.div.positivo", q0=Q & 1)
        res.pasos.append(_m("mul.div.paso", k=paso, txt=txt, a=A, q=a_bits(Q, n)))
        registros.append((A, a_bits(Q, n)))
    if not restauradora and A < 0:
        A += M
        res.pasos.append(_m("mul.div.correccion", a=A))
    res.valor = _m("mul.valor.division", q=Q, bits=a_bits(Q, n), r=A)
    res.datos.update(cociente=Q, resto=A, registros=registros)
    return verificar(res, (Q, A) == divmod(dividendo, divisor), _m("mul.metodo.division"))


__all__ = ["booth", "division", "suma_desplazamiento"]
