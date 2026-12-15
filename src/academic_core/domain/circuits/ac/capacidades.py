"""CI-4 §7.3: capacidades de los semiconductores en el punto de trabajo.

La parte dinámica de una tarjeta `.MODEL` importada (`metadata["dinamica"]`,
la escribe `circuits.spice_modelos.dinamica`) se linealiza alrededor del
punto DC, igual que hace el simulador SPICE de referencia en `.ac`:

* unión: ``C = C0·(1 − V/VJ)^−M`` si ``V < FC·VJ``; por encima, la recta
  tangente de SPICE ``C0/(1 − FC)^(1+M)·(1 − FC·(1 + M) + M·V/VJ)``;
* difusión: ``TT·gd`` (diodo), ``TF·gF`` y ``TR·gR`` (BJT, con ``qb = 1``:
  con los parámetros de Gummel-Poon (``Vaf``, ``Ikf``…) el jacobiano lleva
  ``qb``, pero estas capacidades no se dividen por ``qb``: aproximación);
* solapes del MOS (``CGSO·W``…), constantes.

Devuelve las capacidades como pares de pines del dispositivo; ``None`` como
pin es la tierra (el sustrato del BJT). Solo AC de pequeña señal: el
transitorio con cargas no lineales **no** está hecho.
"""

from __future__ import annotations

from decimal import Decimal, localcontext


def union(c0: Decimal, v: Decimal, vj: Decimal, m: Decimal, fc: Decimal) -> Decimal:
    """Capacidad de unión de SPICE a la tensión directa `v` (V > 0: directa)."""
    if c0 == 0:
        return Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 50
        if v < fc * vj:
            return c0 * (1 - v / vj) ** (-m)
        return c0 / (1 - fc) ** (1 + m) * (1 - fc * (1 + m) + m * v / vj)


def _d(din: dict, k: str) -> Decimal:
    return Decimal(str(din[k]))


def de_diodo(din: dict, vd: Decimal, gd: Decimal) -> list:
    c = union(_d(din, "CJ0"), vd, _d(din, "VJ"), _d(din, "M"), _d(din, "FC")) + _d(din, "TT") * gd
    if _d(din, "CJSW"):
        c = c + union(_d(din, "CJSW"), vd, _d(din, "VJSW"), _d(din, "MJSW"),
                      _d(din, "FC"))
    return [("A", "K", c)]


def de_bjt(din: dict, vf: Decimal, vr: Decimal, vs: Decimal, gf: Decimal,
           gr: Decimal, sustrato: str = "C") -> list:
    """`vf`, `vr`, `vs`: tensiones directas de las uniones BE, BC y la del sustrato
    (ya con la polaridad; el sustrato es la tierra, como en el SPICE de referencia sin cuarto nodo).
    `sustrato`: el pin que da al sustrato, «C» (vertical) o «B» (lateral)."""
    fc = _d(din, "FC")
    cbe = union(_d(din, "CJE"), vf, _d(din, "VJE"), _d(din, "MJE"), fc) + _d(din, "TF") * gf
    cbc = union(_d(din, "CJC"), vr, _d(din, "VJC"), _d(din, "MJC"), fc) + _d(din, "TR") * gr
    out = [("B", "E", cbe), ("B", "C", cbc)]
    cjs, vjs, mjs = _d(din, "CJS"), _d(din, "VJS"), _d(din, "MJS")
    if cjs:
        # SPICE de referencia (bjtload.c): sin FC; en directa, la recta 1 + MJS·V/VJS
        with localcontext() as ctx:
            ctx.prec = 50
            cs = cjs * (1 - vs / vjs) ** (-mjs) if vs < 0 else cjs * (1 + mjs * vs / vjs)
        out.append((sustrato, None, cs))
    return out


def de_mos(din: dict, vbd: Decimal, vbs: Decimal) -> list:
    """`vbd`, `vbs`: tensiones directas de las uniones de sustrato (con la polaridad)."""
    pb, mj, fc = _d(din, "PB"), _d(din, "MJ"), _d(din, "FC")
    return [("G", "S", _d(din, "CGS")), ("G", "D", _d(din, "CGD")), ("G", "B", _d(din, "CGB")),
            ("B", "D", union(_d(din, "CBD"), vbd, pb, mj, fc)),
            ("B", "S", union(_d(din, "CBS"), vbs, pb, mj, fc))]


def de_jfet(din: dict, vgs: Decimal, vgd: Decimal) -> list:
    pb, m, fc = _d(din, "PB"), _d(din, "M"), _d(din, "FC")
    return [("G", "S", union(_d(din, "CGS"), vgs, pb, m, fc)),
            ("G", "D", union(_d(din, "CGD"), vgd, pb, m, fc))]


__all__ = ["de_bjt", "de_diodo", "de_jfet", "de_mos", "union"]
