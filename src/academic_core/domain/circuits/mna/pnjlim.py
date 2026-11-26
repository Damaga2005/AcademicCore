# SPDX-License-Identifier: MIT
"""CI-6 §8.3: limitación del paso de Newton en uniones pn (`pnjlim`).

`pnjlim(vnew, vold, vt, vcrit)` es la regla de SPICE (Nagel, 1975; la de
SPICE3 `DEVpnjlim`): por encima de la tensión crítica
``vcrit = vt·ln(vt / (√2·Is))`` y con un salto de más de ``2·vt``, la nueva
tensión de la unión no se toma tal cual sino por el logaritmo, que es lo que
la exponencial «puede» seguir sin desbordarse:

* si ``vold > 0``: ``arg = 1 + (vnew − vold)/vt``; si ``arg > 0``,
  ``vnew = vold + vt·ln(arg)``; si no, ``vnew = vcrit``;
* si ``vold ≤ 0``: ``vnew = vt·ln(vnew/vt)``.

En el MNA de este repo las incógnitas son tensiones de **nodo**, no de
unión: cambiar una unión sola rompería la dirección de Newton. Por eso
`factor(x, dx, uniones)` convierte los límites en **un único factor**
``0 < a ≤ 1`` para todo el paso (el menor de los cocientes
``(vlim − vold)/(vnew − vold)`` de las uniones que se limitan): misma
dirección, paso más corto. El Newton después sigue exigiendo que el residuo
baje y el mismo certificado de convergencia (residuo y paso pequeños): la
limitación cambia **por dónde** se llega, no **qué** se acepta como solución.

Uniones: los diodos (A–K, `vt` = n·Vt) y las dos del BJT (B–E con Nf, B–C con
Nr, con el signo de la polaridad). Los MOSFET/JFET no tienen exponencial en
estos modelos (SPICE usa otra regla, `fetlim`): no se limitan.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

_DOS = Decimal(2)


def vcrit(vt: Decimal, i_s: Decimal) -> Decimal:
    """Tensión crítica de SPICE: donde la curvatura de la exponencial es máxima."""
    with localcontext() as c:
        c.prec = 50
        return vt * (vt / (_DOS.sqrt() * i_s)).ln()


def pnjlim(vnew: Decimal, vold: Decimal, vt: Decimal, v_crit: Decimal) -> Decimal:
    with localcontext() as c:
        c.prec = 50
        if vnew > v_crit and abs(vnew - vold) > 2 * vt:
            if vold > 0:
                arg = 1 + (vnew - vold) / vt
                return vold + vt * arg.ln() if arg > 0 else v_crit
            return vt * (vnew / vt).ln()
        return vnew


def _v(x, i) -> Decimal:
    return Decimal(0) if i is None else x[i]


def factor(x, dx, uniones) -> Decimal:
    """Factor común del paso. `uniones`: (índice +, índice −, signo, vt, vcrit),
    con índice None para tierra y signo ±1 (polaridad)."""
    a = Decimal(1)
    with localcontext() as c:
        c.prec = 50
        for ip, im, s, vt, vc in uniones:
            vold = s * (_v(x, ip) - _v(x, im))
            dv = s * (_v(dx, ip) - _v(dx, im))
            if dv <= 0:
                continue
            vlim = pnjlim(vold + dv, vold, vt, vc)
            if vlim < vold + dv:
                a = min(a, max(vlim - vold, Decimal(0)) / dv)
    return a


def uniones_de(system, diodes: dict, bjts: dict) -> list:
    """Las uniones a limitar, con los índices de nodo del sistema de Newton."""
    out = []
    for ref, p in sorted(diodes.items()):
        vt = p.n * p.Vt
        out.append((system.a_index[ref], system.k_index[ref], 1, vt, vcrit(vt, p.Is)))
    for ref, p in sorted(bjts.items()):
        s = 1 if p.polarity == "NPN" else -1
        vf, vr = p.Nf * p.Vt, p.Nr * p.Vt
        out.append((system.b_index[ref], system.e_index[ref], s, vf, vcrit(vf, p.Is)))
        out.append((system.b_index[ref], system.c_index[ref], s, vr, vcrit(vr, p.Is)))
    return out


__all__ = ["factor", "pnjlim", "uniones_de", "vcrit"]
