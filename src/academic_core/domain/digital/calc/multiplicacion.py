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


def _n(n) -> int:
    return entero(n, "el número de bits", 2, MAX_BITS // 2)


def _con_signo(u: int, n: int) -> int:
    return u - (1 << n) if u >> (n - 1) & 1 else u


def suma_desplazamiento(a, b, n) -> Resultado:
    n = _n(n)
    ma, mb = entero(a, "el multiplicando", 0, (1 << n) - 1), entero(b, "el multiplicador", 0, (1 << n) - 1)
    res = Resultado(f"{ma} × {mb} (suma-desplazamiento, {n} bits)", "")
    acum = 0
    for i in range(n):
        if (mb >> i) & 1:
            parcial = ma << i
            acum += parcial
            res.pasos.append(f"bit {i} del multiplicador = 1: se suma {a_bits(ma, n)} desplazado "
                             f"{i} → {a_bits(parcial, 2 * n)}; acumulado {a_bits(acum, 2 * n)}")
        else:
            res.pasos.append(f"bit {i} = 0: no se suma nada")
    res.valor = f"{a_bits(acum, 2 * n)} = {acum}"
    res.datos.update(producto=acum, bits=a_bits(acum, 2 * n))
    return verificar(res, acum == ma * mb, "producto entero")


def booth(a, b, n, radix: int = 2) -> Resultado:
    n = _n(n)
    pm, pq = operando(a, n), operando(b, n)
    vm, vq = _con_signo(pm, n), _con_signo(pq, n)
    if radix == 4:
        return _booth4(vm, vq, pm, pq, n)
    if radix != 2:
        raise error("Booth admite radix 2 o 4")
    # A tiene n + 1 bits: con M = −2^(n−1), −M no cabe en n bits (desbordaría)
    na = n + 1
    mask_a, mask_q = (1 << na) - 1, (1 << n) - 1
    M_a = vm & mask_a
    A, Q, Q1 = 0, pq, 0
    cifras: list[int] = []                 # recodificación de Booth: Q₋₁ − Q₀ en cada paso
    registros: list[tuple[str, str, int]] = []
    res = Resultado(f"{vm} × {vq} (Booth radix-2, {n} bits)", "")
    res.pasos.append(f"M = {a_bits(M_a, na)}, −M = {a_bits(-vm, na)} (A con {na} bits para que "
                     f"−M siempre quepa), A = {a_bits(0, na)}, Q = {a_bits(pq, n)}, Q₋₁ = 0")
    for paso in range(1, n + 1):
        par = (Q & 1, Q1)
        if par == (1, 0):
            A = (A - M_a) & mask_a
            op = "10 → A = A − M"
        elif par == (0, 1):
            A = (A + M_a) & mask_a
            op = "01 → A = A + M"
        else:
            op = f"{par[0]}{par[1]} → sin operación"
        cifras.append(par[1] - par[0])
        # desplazamiento aritmético a la derecha de (A, Q, Q₋₁)
        Q1 = Q & 1
        Q = ((Q >> 1) | ((A & 1) << (n - 1))) & mask_q
        A = ((A >> 1) | (A & (1 << (na - 1)))) & mask_a
        res.pasos.append(f"paso {paso}: (Q₀,Q₋₁) = {op}; desplazamiento aritmético → "
                         f"A = {a_bits(A, na)}, Q = {a_bits(Q, n)}, Q₋₁ = {Q1}")
        registros.append((a_bits(A, na), a_bits(Q, n), Q1))
    prod = _con_signo((A << n) | Q, na + n)
    res.valor = f"{a_bits(prod, 2 * n)} = {prod}"
    res.pasos.append("recodificación de Booth (de b" + str(n - 1) + " a b0): "
                     + " ".join(f"{d:+d}" if d else "0" for d in reversed(cifras)))
    res.datos.update(producto=prod, bits=a_bits(prod, 2 * n), cifras=cifras, registros=registros)
    recod = sum(d << i for i, d in enumerate(cifras))
    return verificar(res, prod == vm * vq and recod == vq,
                     "producto entero con signo y la recodificación vale el multiplicador")


def _booth4(vm, vq, pm, pq, n) -> Resultado:
    m = n + (n % 2)                                         # anchura par (extensión de signo)
    q = pq | (((1 << (m - n)) - 1) << n if vq < 0 and m > n else 0)
    res = Resultado(f"{vm} × {vq} (Booth radix-4, {n} bits)", "")
    tabla = {0b000: 0, 0b001: 1, 0b010: 1, 0b011: 2, 0b100: -2, 0b101: -1, 0b110: -1, 0b111: 0}
    cifras = []
    prev = 0
    for i in range(0, m, 2):
        terna = (((q >> (i + 1)) & 1) << 2) | (((q >> i) & 1) << 1) | prev
        d = tabla[terna]
        cifras.append(d)
        res.pasos.append(f"terna (b{i + 1}, b{i}, b{i - 1}) = {format(terna, '03b')} → cifra {d:+d}"
                         f" (peso 4^{i // 2})")
        prev = (q >> (i + 1)) & 1
    acum = 0
    for i, d in enumerate(cifras):
        parcial = d * vm * (4 ** i)
        acum += parcial
        res.pasos.append(f"producto parcial {d:+d}·M·4^{i} = {parcial}; acumulado {acum}")
    res.valor = f"{a_bits(acum, 2 * n)} = {acum}"
    res.datos.update(producto=acum, cifras=cifras, bits=a_bits(acum, 2 * n))
    recod = sum(d * 4 ** i for i, d in enumerate(cifras))
    return verificar(res, acum == vm * vq and recod == vq,
                     "producto entero y la recodificación vale el multiplicador")


def division(a, b, n, restauradora: bool = True) -> Resultado:
    n = _n(n)
    dividendo = entero(a, "el dividendo", 0, (1 << n) - 1)
    divisor = entero(b, "el divisor", 0, (1 << n) - 1)
    if divisor == 0:
        raise error("división entre cero")
    tipo = "restauradora" if restauradora else "no restauradora"
    res = Resultado(f"{dividendo} ÷ {divisor} (división {tipo}, {n} bits)", "")
    A, Q, M = 0, dividendo, divisor
    res.pasos.append(f"A = 0, Q = {a_bits(Q, n)}, M = {a_bits(M, n)}")
    for paso in range(1, n + 1):
        if restauradora:
            A = (A << 1) | ((Q >> (n - 1)) & 1)
            Q = (Q << 1) & ((1 << n) - 1)
            A -= M
            if A < 0:
                A += M
                txt = "A − M < 0 → Q₀ = 0 y se restaura A"
            else:
                Q |= 1
                txt = "A − M ≥ 0 → Q₀ = 1"
        else:
            neg = A < 0
            A = (A << 1) | ((Q >> (n - 1)) & 1)
            Q = (Q << 1) & ((1 << n) - 1)
            A = A + M if neg else A - M
            if A >= 0:
                Q |= 1
            txt = (f"A era {'negativo → A = 2A + M' if neg else '≥ 0 → A = 2A − M'}; "
                   f"Q₀ = {Q & 1}")
        res.pasos.append(f"paso {paso}: desplaza (A,Q) a la izquierda; {txt} → A = {A}, "
                         f"Q = {a_bits(Q, n)}")
    if not restauradora and A < 0:
        A += M
        res.pasos.append(f"corrección final: A < 0 → A = A + M = {A}")
    res.valor = f"cociente {Q} ({a_bits(Q, n)}), resto {A}"
    res.datos.update(cociente=Q, resto=A)
    return verificar(res, (Q, A) == divmod(dividendo, divisor), "divmod entero")


__all__ = ["booth", "division", "suma_desplazamiento"]
