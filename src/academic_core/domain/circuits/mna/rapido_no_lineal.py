# SPDX-License-Identifier: MIT
"""CI-6 §8.15: dispositivos no lineales en coma flotante para el motor rápido.

El Newton exacto (`mna.nonlinear`, `Decimal` de 50 cifras) es inalcanzable a
tamaños de §8.15 con dispositivos: medido el 2026-12-14, un OP de escalera
de 50 diodos tarda 1,29 s (una Monte Carlo de 1000 muestras serían ~20 min)
y un transitorio de 1000 pasos con 10 diodos, 222,9 s (10 000 pasos: horas).

Este módulo replica, en `float`, las **mismas** fórmulas certificadas de
`mna.diode`, `mna.bjt`, `mna.mosfet` y `mna.jfet` (Shockley con Ikf,
recombinación ISR y cola inversa; variantes RECT/LED/SCHOTTKY/ZENER/PHOTO;
Ebers-Moll y Gummel-Poon estático; MOSFET nivel 1 y EKV; JFET ley cuadrática
y Sydney, con diodos de puerta opcionales) y resuelve
``F(x) = G·x − b + dev(x) = 0`` con Newton + LU dispersa de `mna.rapido`,
limitación de uniones tipo SPICE (`pnjlim`) y retroceso si el residuo crece.
Los parámetros se extraen con los extractores certificados (los mismos
errores si el circuito es inválido) y se convierten a `float` una sola vez.

Si la evaluación desborda o no converge, se levanta `SinConvergencia` y
quien llama cae al motor exacto: nunca se devuelve un resultado flotante
sin comprobar su residuo.
"""

from __future__ import annotations

import math
from operator import mul as _mul

_INF = float("inf")


class SinConvergencia(Exception):
    """El Newton flotante no converge o la evaluación desborda."""


def _exp(x: float) -> float:
    if x > 709.0:
        return _INF
    if x < -745.0:
        return 0.0
    return math.exp(x)


def _f(v):
    return None if v is None else float(v)


class _F:
    """Parámetros de un dispositivo, ya en `float` (None = ausente)."""

    __slots__ = ("kind", "polarity", "Is", "n", "Vt", "Ikf", "Isr", "Nr", "Vj", "M",
                 "RevTail", "Vz", "nz", "Iz", "Iph", "Bf", "Br", "Nf", "Nr_b",
                 "alphaF", "alphaR", "Vaf", "Var", "Ikr", "Ise", "Ne", "Isc", "Nc",
                 "Kp", "Vto", "Lambda", "Phi", "Gamma", "model", "N", "Ut",
                 "Idss", "Vp", "B", "Pb", "Is_g", "N_g", "Vt_g", "Rbm", "Irb",
                 "Cgs", "Cgd",
                 "Cje", "Vje", "Mje", "Cjc", "Vjc", "Mjc", "Tf", "Tr", "Fc",
                 "Xtf", "Vtf", "Itf", "Ptf",
                 "Tt", "Cjo", "Cjsw", "Vjsw", "Mjsw", "W", "Le", "Tox", "Uexp",
                 "Ucrit", "Vmax",
                 "Delta", "Xj", "Xd", "Neff", "U0", "Cgso", "Cgdo", "Cgbo",
                 "Cjbd", "Cjbs", "Pb", "Mj", "Isbd", "Isbs", "Vtsub",
                 "Nfs")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    @property
    def con_cargas(self):
        if self.model is not None:                  # MOS: como `MOSParams.con_cargas`
            return self.model == "L2" or (self.model == "L1" and any(
                (self.Tox, self.Cgso, self.Cgdo, self.Cgbo, self.Cjbd, self.Cjbs)))
        return any(x is not None for x in (self.Cje, self.Cjc, self.Tf, self.Tr))

    @property
    def gummel_poon(self):
        return any(x is not None for x in (self.Vaf, self.Var, self.Ikf,
                                           self.Ikr, self.Ise, self.Isc))


class Dispositivo:
    """Un dispositivo no lineal ya indexado sobre el sistema MNA."""

    __slots__ = ("tipo", "idx", "p", "rbb", "ref")

    def __init__(self, tipo, idx, p, rbb=None, ref=""):
        self.tipo = tipo          # "D" | "Q" | "M" | "J"
        self.idx = tuple(idx)     # índices de nodo (None = referencia)
        self.p = p                # _F
        self.rbb = rbb            # BJT con Rbm: (índice del nodo externo X, Rb)
        self.ref = ref.upper()    # referencia del componente (para el estado)


def _params_diodo(comp):
    from academic_core.domain.circuits.mna.diode import (
        extract_diode_params,
        extract_diode_variant_params,
    )
    if "kind" in (comp.parameters or {}):
        pv = extract_diode_variant_params(comp)
        return _F(kind=pv.kind, Is=float(pv.Is), n=float(pv.n), Vt=float(pv.Vt),
                  Ikf=_f(pv.Ikf), Isr=_f(pv.Isr), Nr=_f(pv.Nr), Vj=_f(pv.Vj),
                  M=_f(pv.M), RevTail=_f(pv.RevTail), Vz=_f(pv.Vz), nz=_f(pv.nz),
                  Iz=_f(pv.Iz), Iph=_f(pv.Iph), Tt=_f(pv.Tt), Cjo=_f(pv.Cjo),
                  Cjsw=_f(pv.Cjsw), Vjsw=_f(pv.Vjsw), Mjsw=_f(pv.Mjsw),
                  Fc=_f(pv.Fc))
    p = extract_diode_params(comp)
    return _F(kind="SHOCKLEY", Is=float(p.Is), n=float(p.n), Vt=float(p.Vt),
              Ikf=_f(p.Ikf), Isr=_f(p.Isr), Nr=_f(p.Nr), Vj=_f(p.Vj),
              M=_f(p.M), RevTail=_f(p.RevTail), Tt=_f(p.Tt), Cjo=_f(p.Cjo),
              Cjsw=_f(p.Cjsw), Vjsw=_f(p.Vjsw), Mjsw=_f(p.Mjsw), Fc=_f(p.Fc))


def _params_bjt(comp):
    from academic_core.domain.circuits.mna.bjt import extract_bjt_params
    p = extract_bjt_params(comp, allow_rbb=True)
    return _F(polarity=p.polarity, Is=float(p.Is), Bf=float(p.Bf), Br=float(p.Br),
              Nf=float(p.Nf), Nr_b=float(p.Nr), Vt=float(p.Vt),
              alphaF=float(p.alphaF), alphaR=float(p.alphaR),
              Vaf=_f(p.Vaf), Var=_f(p.Var), Ikf=_f(p.Ikf), Ikr=_f(p.Ikr),
              Ise=_f(p.Ise), Ne=_f(p.Ne), Isc=_f(p.Isc), Nc=_f(p.Nc),
              Rbm=_f(p.Rbm), Irb=_f(p.Irb), Cje=_f(p.Cje), Vje=_f(p.Vje),
              Mje=_f(p.Mje), Cjc=_f(p.Cjc), Vjc=_f(p.Vjc), Mjc=_f(p.Mjc),
              Tf=_f(p.Tf), Tr=_f(p.Tr), Fc=_f(p.Fc), Xtf=_f(p.Xtf),
              Vtf=_f(p.Vtf), Itf=_f(p.Itf), Ptf=_f(p.Ptf))


def _params_mos(comp):
    from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
    p = extract_mosfet_params(comp)
    if getattr(p, "model", "L1") == "L2":
        return _F(polarity=p.polarity, model="L2", Kp=float(p.Kp),
                  Vto=float(p.Vto), Lambda=float(p.Lambda), Phi=float(p.Phi),
                  Gamma=float(p.Gamma), W=float(p.W), Le=float(p.Le),
                  Tox=float(p.Tox), Uexp=float(p.Uexp), Ucrit=float(p.Ucrit),
                  Vmax=float(p.Vmax), Delta=float(p.Delta), Xj=float(p.Xj),
                  Xd=(float(p.Xd) if p.Xd is not None else None),
                  Neff=float(p.Neff), U0=float(p.U0),
                  Cgso=float(p.Cgso), Cgdo=float(p.Cgdo), Cgbo=float(p.Cgbo),
                  Cjbd=float(p.Cjbd), Cjbs=float(p.Cjbs), Pb=float(p.Pb), Mj=float(p.Mj),
                  Fc=float(p.Fc), Isbd=float(p.Isbd), Isbs=float(p.Isbs),
                  Vtsub=float(p.Vtsub), Nfs=float(p.Nfs))
    return _F(polarity=p.polarity, Kp=float(p.Kp), Vto=float(p.Vto),
              Lambda=float(p.Lambda), Phi=float(p.Phi), Gamma=float(p.Gamma),
              model=p.model, N=float(p.N), Ut=float(p.Ut),
              Tox=float(p.Tox), W=float(p.W), Le=float(p.Le),
              Isbd=float(p.Isbd), Isbs=float(p.Isbs), Vtsub=float(p.Vtsub),
              Cgso=float(p.Cgso), Cgdo=float(p.Cgdo), Cgbo=float(p.Cgbo), Cjbd=float(p.Cjbd),
              Cjbs=float(p.Cjbs), Pb=float(p.Pb), Mj=float(p.Mj), Fc=float(p.Fc))


def _ptf_delta_f(vc, vb, ve, p, prev, h, h_prev):
    """(delta_IC, d/dVF, d/dVR, S_new) de Weil flotante, o None.

    `prev` = (S1, S2, h_prev). Como `_TransientSystem._ptf_delta` (Decimal)."""
    if p.Ptf is None or p.Tf is None:
        return None
    iny = _bjt_inyeccion_f(vc, vb, ve, p)
    if iny is None:
        return None
    vf, vr, if_v, ir_v, gf, gr = iny
    inv = _inversa_qb_f(vf, vr, if_v, ir_v, gf, gr, p)
    if inv is None:
        return None
    w, dw_f, dw_r = inv
    tau = p.Ptf * (math.pi / 180.0) * p.Tf
    if tau == 0:
        return None
    a = h / tau
    arg2 = 3.0 * a
    arg1 = arg2 * a
    denom = 1.0 + arg1 + arg2
    arg3 = arg1 / denom
    ratio = h / h_prev if h_prev else 1.0
    s1, s2 = prev[0], prev[1]
    ccw = (s1 * (1.0 + ratio + arg2) - s2 * ratio) / denom
    snew = ccw + if_v * arg3 * w
    delta = snew - if_v * w
    am1 = arg3 - 1.0
    ddf = am1 * (gf * w + if_v * dw_f)
    ddr = am1 * (if_v * dw_r)
    vals = (delta, ddf, ddr, snew)
    if not all(math.isfinite(v) for v in vals):
        return None
    return vals


def _jfet_cargas_f(vd, vg, vs, p):
    """((Qgs, Qgd), (Cgs, Cgd)) flotante en signo forward, o None."""


    if p.Cgs is None and p.Cgd is None:
        return (0.0, 0.0), (0.0, 0.0)
    s = 1.0 if p.polarity == "NCHAN" else -1.0
    fc = p.Fc if p.Fc is not None else 0.5
    pb = p.Pb if p.Pb is not None else 1.0
    qgs, cgs = (_deplexion_f(s * (vg - vs), p.Cgs, pb, 0.5, fc)
                if p.Cgs is not None else (0.0, 0.0))
    qgd, cgd = (_deplexion_f(s * (vg - vd), p.Cgd, pb, 0.5, fc)
                if p.Cgd is not None else (0.0, 0.0))
    if not all(math.isfinite(v) for v in (qgs, qgd, cgs, cgd)):
        return None
    return (qgs, qgd), (cgs, cgd)


def _params_jfet(comp):
    from academic_core.domain.circuits.mna.jfet import extract_jfet_params
    p = extract_jfet_params(comp)
    return _F(polarity=p.polarity, Idss=float(p.Idss), Vp=float(p.Vp),
              Lambda=float(p.Lambda), B=_f(p.B), Pb=_f(p.Pb), Is_g=_f(p.Is),
              N_g=_f(p.N), Vt_g=_f(p.Vt), Cgs=_f(p.Cgs), Cgd=_f(p.Cgd),
              Fc=_f(p.Fc))


def extrae_dispositivos(circuito, prob):
    """Lista de `Dispositivo` del circuito, o `NoSoportado` si algo queda fuera.

    Los índices son los de `prob` (None = referencia, como en el exacto)."""
    ni = prob.node_index.get
    out = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t == "D":
            out.append(Dispositivo("D", (ni(c.pins["A"]), ni(c.pins["K"])),
                                   _params_diodo(c), ref=c.ref))
        elif t == "Q":
            pb = _params_bjt(c)
            rbb = None
            if pb.Rbm is not None:
                from academic_core.domain.circuits.mna.bjt import base_resistor
                _r, ext, rb = base_resistor(circuito, c)
                rbb = (ni(ext), float(rb))
            out.append(Dispositivo("Q", (ni(c.pins["C"]), ni(c.pins["B"]),
                                        ni(c.pins["E"])), pb, rbb, c.ref))
        elif t == "M":
            out.append(Dispositivo("M", (ni(c.pins["D"]), ni(c.pins["G"]),
                                        ni(c.pins["S"]), ni(c.pins["B"])),
                                   _params_mos(c), ref=c.ref))
        elif t == "J":
            out.append(Dispositivo("J", (ni(c.pins["D"]), ni(c.pins["G"]),
                                        ni(c.pins["S"])), _params_jfet(c), ref=c.ref))
    return tuple(out)


# ------------------------------------------------------------- diodo float --

def _cola_inversa(vd, p):
    if p.RevTail is None or vd >= -3.0 * p.n * p.Vt:
        return None
    a = 3.0 * p.n * p.Vt / (math.e * vd)
    a3 = a * a * a
    i = -p.Is * (1.0 + a3)
    if p.Isr is not None:                      # como `diode._reverse_tail`: la recombinación queda fija en -3·n·Vt
        i += _recombinacion(-3.0 * p.n * p.Vt, p)[0]
    return i, 3.0 * p.Is * a3 / vd


def _recombinacion(vd, p):
    if p.Isr is None or vd < -3.0 * p.n * p.Vt:
        return 0.0, 0.0
    nrvt = p.Nr * p.Vt
    e = _exp(vd / nrvt)
    u = 1.0 - vd / p.Vj
    w = u * u + 0.005
    fac = w ** (p.M / 2.0)
    base = p.Isr * (e - 1.0)
    dfac = -(p.M * u * fac) / (p.Vj * w)
    return base * fac, p.Isr * e / nrvt * fac + base * dfac


def _rodilla(ib, gb, ikf):
    if ikf is None or ib <= 0:
        return ib, gb
    sq = math.sqrt(ib / ikf)
    uno_s = 1.0 + sq
    return ib / uno_s, gb * (1.0 + sq / 2.0) / (uno_s * uno_s)


def _shockley(vd, p):
    """(I, g) Shockley con Ikf/ISR/cola inversa, como `mna.diode`."""
    cola = _cola_inversa(vd, p)
    if cola is not None:
        return cola
    e = _exp(vd / (p.n * p.Vt))
    if not math.isfinite(e):
        return _INF, _INF
    ib = p.Is * (e - 1.0)
    gb = p.Is / (p.n * p.Vt) * e
    if p.Ikf is None and p.Isr is None:
        return ib, gb
    irec, grec = _recombinacion(vd, p)
    return _rodilla(ib + irec, gb + grec, p.Ikf)


def _diodo_f(vd, p):
    """(I, g) de cualquier diodo (Shockley o variante), como `mna.diode`."""
    if p.kind not in ("ZENER", "PHOTO"):
        return _shockley(vd, p)
    if p.kind == "PHOTO":
        i, g = _shockley(vd, p)
        return i - (p.Iph or 0.0), g
    # ZENER
    fi, fg = _shockley(vd, p)
    if vd >= 0:
        return fi, fg
    nzv = p.nz * p.Vt
    e_now = _exp(-(vd + p.Vz) / nzv)
    if not math.isfinite(e_now):
        return _INF, _INF
    g_brk = p.Iz / nzv * e_now
    if p.RevTail is not None:
        if vd >= -p.Vz:
            return fi, fg
        return -p.Iz * e_now, g_brk
    brk = p.Iz * (e_now - _exp(-p.Vz / nzv))
    return fi - brk, fg + g_brk


def _diodo_cargas_f(vd, p):
    """(Q, C) flotante del diodo en `vd`, o None si no finito (como `mna.diode`)."""
    if p.Tt is None and p.Cjo is None and p.Cjsw is None:
        return 0.0, 0.0
    i_, g_ = _diodo_f(vd, p)
    if not (math.isfinite(i_) and math.isfinite(g_)):
        return None
    fc = p.Fc if p.Fc is not None else 0.5
    qd, cd = (_deplexion_f(vd, p.Cjo, p.Vj or 1.0, p.M or 0.0, fc)
              if p.Cjo is not None else (0.0, 0.0))
    if p.Cjsw is not None:
        qsw, csw = _deplexion_f(vd, p.Cjsw, p.Vjsw or 1.0, p.Mjsw or 0.0, fc)
        qd += qsw
        cd += csw
    q = qd + (p.Tt * i_ if p.Tt is not None else 0.0)
    c = cd + (p.Tt * g_ if p.Tt is not None else 0.0)
    if not (math.isfinite(q) and math.isfinite(c)):
        return None
    return q, c


# -------------------------------------------------------------- BJT float --

def _leak(v, sat, ne, vt):
    if sat is None:
        return 0.0, 0.0
    e = _exp(v / (ne * vt))
    return sat * (e - 1.0), sat * e / (ne * vt)


def _gp_eval(vf, vr, if_v, ir_v, gf, gr, p):
    """((fC, fB, fE), derivadas) GP en signo NPN, como `mna.bjt._gp_eval`."""
    u, du_f, du_r = 1.0, 0.0, 0.0
    if p.Vaf is not None:
        u -= vr / p.Vaf
        du_r = -1.0 / p.Vaf
    if p.Var is not None:
        u -= vf / p.Var
        du_f = -1.0 / p.Var
    rr, dr_f, dr_r = 1.0, 0.0, 0.0
    if p.Ikf is not None or p.Ikr is not None:
        q2, dq2_f, dq2_r = 0.0, 0.0, 0.0
        if p.Ikf is not None:
            q2 += if_v / p.Ikf
            dq2_f = gf / p.Ikf
        if p.Ikr is not None:
            q2 += ir_v / p.Ikr
            dq2_r = gr / p.Ikr
        rad = 1.0 + 4.0 * q2
        if rad <= 0:
            return None
        sq = math.sqrt(rad)
        rr = 2.0 / (1.0 + sq)
        k = -4.0 / ((1.0 + sq) ** 2 * sq)
        dr_f, dr_r = k * dq2_f, k * dq2_r
    delta = if_v - ir_v
    ict = delta * u * rr

    def d_ict(dd, du, dr):
        return dd * u * rr + delta * du * rr + delta * u * dr

    dict_f = d_ict(gf, du_f, dr_f)
    dict_r = d_ict(-gr, du_r, dr_r)
    ile, gle = _leak(vf, p.Ise, p.Ne, p.Vt)
    ilc, glc = _leak(vr, p.Isc, p.Nc, p.Vt)
    fc = ict - ir_v / p.Br - ilc
    fb = if_v / p.Bf + ile + ir_v / p.Br + ilc
    fe = -(fc + fb)
    dfc = (dict_f, dict_r - gr / p.Br - glc)
    dfb = (gf / p.Bf + gle, gr / p.Br + glc)
    dfe = (-(dfc[0] + dfb[0]), -(dfc[1] + dfb[1]))
    return (fc, fb, fe), (dfc, dfb, dfe)


def _bjt_inyeccion_f(vc, vb, ve, p):
    """(VF, VR, IF, IR, gF, gR) o None si desborda (como `mna.bjt`)."""
    if p.polarity == "NPN":
        vf, vr = vb - ve, vb - vc
    else:
        vf, vr = ve - vb, vc - vb
    ef, er = _exp(vf / (p.Nf * p.Vt)), _exp(vr / (p.Nr_b * p.Vt))
    if not (math.isfinite(ef) and math.isfinite(er)):
        return None
    return (vf, vr, p.Is * (ef - 1.0), p.Is * (er - 1.0),
            p.Is / (p.Nf * p.Vt) * ef, p.Is / (p.Nr_b * p.Vt) * er)


def _bjt_punto(vc, vb, ve, p):
    """((IC, IB, IE), jacobiano 3x3 sobre (VC, VB, VE)) o None si desborda."""
    iny = _bjt_inyeccion_f(vc, vb, ve, p)
    if iny is None:
        return None
    vf, vr, if_v, ir_v, gf, gr = iny
    if p.gummel_poon:
        ev = _gp_eval(vf, vr, if_v, ir_v, gf, gr, p)
        if ev is None:
            return None
        (fc, fb, fe), partes = ev
        jac = tuple((-dr, df + dr, -df) for df, dr in partes)
        if p.polarity == "NPN":
            return (fc, fb, fe), jac
        return (-fc, -fb, -fe), jac
    if p.polarity == "NPN":
        cur = (if_v - ir_v / p.alphaR, if_v / p.Bf + ir_v / p.Br,
               -if_v / p.alphaF + ir_v)
    else:
        cur = (-if_v + ir_v / p.alphaR, -if_v / p.Bf - ir_v / p.Br,
               if_v / p.alphaF - ir_v)
    jac = ((gr / p.alphaR, gf - gr / p.alphaR, -gf),
           (-gr / p.Br, gf / p.Bf + gr / p.Br, -gf / p.Bf),
           (-gr, -gf / p.alphaF + gr, gf / p.alphaF))
    return cur, jac


def _deplexion_f(v, cjo, vj, m, fc):
    """(Q, C) de deplexión en flotante, como `mna.bjt.depletion_charge`."""
    if not cjo:
        return 0.0, 0.0
    fcv = fc * vj
    if v < fcv:
        u = 1.0 - v / vj
        c = cjo * u ** (-m)
        q = cjo * vj / (1.0 - m) * (1.0 - u ** (1.0 - m)) if m != 1.0 else -cjo * vj * math.log(u)
        return q, c
    denom = (1.0 - fc) ** (1.0 + m)
    alfa = cjo * (1.0 - fc * (1.0 + m)) / denom
    beta = cjo * m / (vj * denom)
    c = alfa + beta * v
    q_fc = (cjo * vj / (1.0 - m) * (1.0 - (1.0 - fc) ** (1.0 - m))
            if m != 1.0 else -cjo * vj * math.log(1.0 - fc))
    q = q_fc + alfa * (v - fcv) + beta * (v * v - fcv * fcv) / 2.0
    return q, c


def _bjt_cargas_f(vc, vb, ve, p):
    """((Qbe, Qbc), (Cbe, Cbc, Cross)) flotante en signo forward, o None."""
    if not p.con_cargas:
        return (0.0, 0.0), (0.0, 0.0, 0.0)
    iny = _bjt_inyeccion_f(vc, vb, ve, p)
    if iny is None:
        return None
    vf, vr, if_v, ir_v, gf, gr = iny
    fc = p.Fc if p.Fc is not None else 0.5
    qje, cje = _deplexion_f(vf, p.Cje or 0.0, p.Vje or 1.0, p.Mje or 0.0, fc) if p.Cje else (0.0, 0.0)
    qjc, cjc = _deplexion_f(vr, p.Cjc or 0.0, p.Vjc or 1.0, p.Mjc or 0.0, fc) if p.Cjc else (0.0, 0.0)
    cross = 0.0
    if p.Tf is not None:
        if (p.Xtf is not None or p.Vaf is not None or p.Var is not None or p.Ikf is not None or p.Ikr is not None) and vf > 0:
            inv = _inversa_qb_f(vf, vr, if_v, ir_v, gf, gr, p)
            if inv is None:
                return None
            w, dw_f, dw_r = inv
            ovtf = 1.0 / (1.44 * p.Vtf) if p.Vtf is not None else 0.0
            argtf = (p.Xtf or 0.0) * (_exp(vr * ovtf) if ovtf else 1.0)
            arg2 = argtf
            if p.Itf is not None:
                _den = if_v + p.Itf
                _temp = if_v / _den if _den != 0 else 0.0
                argtf = argtf * _temp * _temp
                arg2 = argtf * (3.0 - 2.0 * _temp)
            arg3 = if_v * argtf * ovtf
            _uno = 1.0 + argtf
            qbe = qje + p.Tf * if_v * _uno * w
            cbe = cje + p.Tf * (gf * (1.0 + arg2) * w + if_v * _uno * dw_f)
            cross = p.Tf * (arg3 * w + if_v * _uno * dw_r)
        else:
            qbe = qje + p.Tf * if_v
            cbe = cje + p.Tf * gf
    else:
        qbe = qje
        cbe = cje
    qbc = qjc + (p.Tr * ir_v if p.Tr is not None else 0.0)
    cbc = cjc + (p.Tr * gr if p.Tr is not None else 0.0)
    if not all(math.isfinite(x) for x in (qbe, qbc, cbe, cbc, cross)):
        return None
    return (qbe, qbc), (cbe, cbc, cross)


_IRB_A = 14.59025
_IRB_B = 2.4317
_IRB_XMIN = 1e-9


def _irb_factor_f(x):
    """(f, df/dx) de ngspice `IRB`, como `mna.bjt._irb_factor`."""
    sx = math.sqrt(x)
    s = math.sqrt(1.0 + _IRB_A * x)
    z = (s - 1.0) / (_IRB_B * sx)
    t = math.tan(z)
    t2 = t * t
    f = (t - z) / (z * t2)
    num = z * t2 * t2 - (t - z) * (t2 + 2.0 * z * t * (1.0 + t2))
    df_dz = num / (z * z * t2 * t2)
    dz_dx = (_IRB_A * sx / (2.0 * s) - (s - 1.0) / (2.0 * sx)) / (_IRB_B * x)
    return f, df_dz * dz_dx


def _inversa_qb_f(vf, vr, if_v, ir_v, gf, gr, p):
    """(1/qb, d/dVF, d/dVR) en signo NPN, como `mna.bjt._inverse_qb`."""
    u, du_f, du_r = 1.0, 0.0, 0.0
    if p.Vaf is not None:
        u -= vr / p.Vaf
        du_r = -1.0 / p.Vaf
    if p.Var is not None:
        u -= vf / p.Var
        du_f = -1.0 / p.Var
    rr, dr_f, dr_r = 1.0, 0.0, 0.0
    if p.Ikf is not None or p.Ikr is not None:
        q2, dq2_f, dq2_r = 0.0, 0.0, 0.0
        if p.Ikf is not None:
            q2 += if_v / p.Ikf
            dq2_f = gf / p.Ikf
        if p.Ikr is not None:
            q2 += ir_v / p.Ikr
            dq2_r = gr / p.Ikr
        rad = 1.0 + 4.0 * q2
        if rad <= 0:
            return None
        sq = math.sqrt(rad)
        rr = 2.0 / (1.0 + sq)
        k = -4.0 / ((1.0 + sq) ** 2 * sq)
        dr_f, dr_r = k * dq2_f, k * dq2_r
    w = u * rr
    return w, du_f * rr + u * dr_f, du_r * rr + u * dr_r


def _bjt_rbb_f(vc, vb, ve, p, rb, cur, jac):
    """(rbb, gradiente sobre (VC, VB, VE)) flotante, o None si no es válido."""
    span = rb - p.Rbm
    if p.Irb is not None:
        sign = 1.0 if p.polarity == "NPN" else -1.0
        x = sign * cur[1] / p.Irb
        if x < _IRB_XMIN:
            f, _df = _irb_factor_f(_IRB_XMIN)
            grad = (0.0, 0.0, 0.0)
        else:
            f, df = _irb_factor_f(x)
            k = 3.0 * span * df / p.Irb
            grad = tuple(k * sign * jac[1][j] for j in range(3))
        rbb = p.Rbm + 3.0 * span * f
    else:
        if p.polarity == "NPN":
            vf, vr = vb - ve, vb - vc
        else:
            vf, vr = ve - vb, vc - vb
        ef, er = _exp(vf / (p.Nf * p.Vt)), _exp(vr / (p.Nr_b * p.Vt))
        if not (math.isfinite(ef) and math.isfinite(er)):
            return None
        if_v, ir_v = p.Is * (ef - 1.0), p.Is * (er - 1.0)
        gf, gr = p.Is / (p.Nf * p.Vt) * ef, p.Is / (p.Nr_b * p.Vt) * er
        inv = _inversa_qb_f(vf, vr, if_v, ir_v, gf, gr, p)
        if inv is None:
            return None
        w, dw_f, dw_r = inv
        rbb = p.Rbm + span * w
        d_f, d_r = span * dw_f, span * dw_r
        if p.polarity == "NPN":
            grad = (-d_r, d_f + d_r, -d_f)
        else:
            grad = (d_r, -(d_f + d_r), d_f)
    if not (math.isfinite(rbb) and all(math.isfinite(g) for g in grad)) or rbb <= 0:
        return None
    return rbb, grad


# ------------------------------------------------------------- MOS float ----

def _sign_mos(pol):
    return 1.0 if pol == "NMOS" else -1.0


def _ln1pexp(x):
    if x >= 0:
        return x + math.log1p(_exp(-x))
    return math.log1p(_exp(x))


def _sigmoid(x):
    if x >= 0:
        return 1.0 / (1.0 + _exp(-x))
    e = _exp(x)
    return e / (1.0 + e)


def _umbral(vsb, p):
    if p.Gamma == 0:
        return p.Vto, 0.0
    arg = p.Phi + vsb
    if arg <= 0:
        return p.Vto, 0.0
    root = math.sqrt(arg)
    root_phi = math.sqrt(p.Phi) if p.Phi > 0 else 0.0
    return p.Vto + p.Gamma * (root - root_phi), p.Gamma / (2.0 * root)


def _ekv_punto(vgs, vds, vsb, p):
    dos_ut = 2.0 * p.Ut
    vgb, vdb = vgs + vsb, vds + vsb
    vp = (vgb - p.Vto) / p.N
    xf = (vp - vsb) / dos_ut
    xr = (vp - vdb) / dos_ut
    lf, lr = _ln1pexp(xf), _ln1pexp(xr)
    i_s = 2.0 * p.N * p.Kp * p.Ut * p.Ut
    idm = i_s * (lf * lf - lr * lr)
    df = 2.0 * lf * _sigmoid(xf)
    dr = 2.0 * lr * _sigmoid(xr)
    gm = i_s * (df - dr) / (dos_ut * p.N)
    gds = i_s * dr / dos_ut
    return idm, gm, gds, gm * (1.0 - p.N)


def _mos_punto(vd, vg, vs, vb, p):
    if getattr(p, "model", "L1") == "L2":
        return _mos2_punto_f(vd, vg, vs, vb, p)
    s = _sign_mos(p.polarity)
    vgs, vds, vsb = s * (vg - vs), s * (vd - vs), s * (vs - vb)
    if p.model == "EKV":
        return _ekv_punto(vgs, vds, vsb, p)
    if vds < 0:
        idm_i, gm_i, gds_i, gmb_i = _mos_punto(vs, vg, vd, vb, p)
        return -idm_i, -gm_i, gm_i + gds_i - gmb_i, -gmb_i
    vth, dth = _umbral(vsb, p)
    vov = vgs - vth
    if vov <= 0:
        return 0.0, 0.0, 0.0, 0.0
    grow = 1.0 + p.Lambda * vds
    if vds < vov:
        core = vov * vds - vds * vds / 2.0
        idm = p.Kp * core * grow
        gm = p.Kp * vds * grow
        gds = p.Kp * (vov - vds) * grow + p.Kp * core * p.Lambda
    else:
        idm = p.Kp / 2.0 * vov * vov * grow
        gm = p.Kp * vov * grow
        gds = p.Kp / 2.0 * vov * vov * p.Lambda
    return idm, gm, gds, -gm * dth


def _l2_diodos_f(vd, vs, vb, p):
    """(cbd_n, cbs_n, gbd, gbs) flotante, marco normalizado (como el
    Decimal de mosfet.py); None si no finito."""


    s = _sign_mos(p.polarity)
    vt = p.Vtsub

    def _diode(vn, isat):
        if not isat:
            return 0.0, 0.0
        if vn <= -3.0 * vt:
            return -isat, 0.0
        arg = min(vn / vt, 80.0)
        e = _exp(arg)
        return isat * (e - 1.0), isat * e / vt

    cbd, gbd = _diode(s * (vb - vd), p.Isbd or 0.0)
    cbs, gbs = _diode(s * (vb - vs), p.Isbs or 0.0)
    vals = (cbd, cbs, gbd, gbs)
    if not all(math.isfinite(v) for v in vals):
        return None
    return vals


def _mos_f(vd, vg, vs, vb, p):
    """(corrientes (ID,IG,IS,IB), jacobiano 4x4) o None si no es finito."""


    idm, gm, gds, gmb_n = _mos_punto(vd, vg, vs, vb, p)
    if not all(math.isfinite(v) for v in (idm, gm, gds, gmb_n)):
        return None
    s = _sign_mos(p.polarity)
    idc = s * idm
    isc = -idc
    ibc = 0.0
    d_idm_dvs = ((-gm - gds) + gmb_n) * s
    j_d = (gds, gm, s * d_idm_dvs, -gmb_n)
    j_s = tuple(-v for v in j_d)
    j_b = (0.0,) * 4
    if (p.Isbd or p.Isbs):
        sub = _l2_diodos_f(vd, vs, vb, p)
        if sub is None:
            return None
        cbd_n, cbs_n, gbd, gbs = sub
        idc -= s * cbd_n
        isc += -s * cbs_n
        ibc = s * (cbs_n + cbd_n)
        j_d = (j_d[0] + gbd, j_d[1], j_d[2], j_d[3] - gbd)
        j_s = (j_s[0], j_s[1], j_s[2] + gbs, j_s[3] - gbs)
        j_b = (-gbd, 0.0, -gbs, gbd + gbs)
    return (idc, 0.0, isc, ibc), (j_d, (0.0,) * 4, j_s, j_b)


# ------------------------------------------------------------ JFET float ----

def _sign_j(pol):
    return 1.0 if pol == "NCHAN" else -1.0


def _diodos_puerta(vd, vg, vs, p):
    if p.Is_g is None:
        return 0.0, 0.0, 0.0, 0.0
    s = _sign_j(p.polarity)
    nvt = p.N_g * p.Vt_g
    out = []
    for v in (s * (vg - vs), s * (vg - vd)):
        e = _exp(v / nvt)
        out.append((p.Is_g * (e - 1.0), p.Is_g * e / nvt))
    (igs, ggs), (igd, ggd) = out
    return igs, igd, ggs, ggd


def _sydney(vgs, vds, p):
    vgst = vgs + p.Vp
    if vgst <= 0:
        return 0.0, 0.0, 0.0
    beta = p.Idss / (p.Vp * p.Vp)
    f = (1.0 - p.B) / (p.Pb + p.Vp)
    grow = 1.0 + p.Lambda * vds
    if vds < vgst:
        apart = 2.0 * p.B + 3.0 * f * (vgst - vds)
        core = vds * (vds * (f * vds - p.B) + vgst * apart)
        dg = vds * (apart + 3.0 * f * vgst)
        dd = (vgst - vds) * apart
    else:
        core = vgst * vgst * (p.B + f * vgst)
        dg = vgst * (2.0 * p.B + 3.0 * f * vgst)
        dd = 0.0
    return (beta * core * grow, beta * dg * grow,
            beta * dd * grow + beta * core * p.Lambda)


def _ley_cuadrada(vgs, vds, p):
    if vgs <= -p.Vp:
        return 0.0, 0.0, 0.0
    a = 1.0 + vgs / p.Vp
    grow = 1.0 + p.Lambda * vds
    if vds < vgs + p.Vp:
        b = vds / p.Vp
        core = 2.0 * a * b - b * b
        return (p.Idss * core * grow, p.Idss * (2.0 * b / p.Vp) * grow,
                p.Idss * (2.0 * (a - b) / p.Vp) * grow + p.Idss * core * p.Lambda)
    return (p.Idss * a * a * grow, p.Idss * (2.0 * a / p.Vp) * grow,
            p.Idss * a * a * p.Lambda)


def _jfet_canal(vd, vg, vs, p):
    f = _sydney if p.B is not None else _ley_cuadrada
    s = _sign_j(p.polarity)
    vgs, vds = s * (vg - vs), s * (vd - vs)
    if vds >= 0:
        return f(vgs, vds, p)
    fi, fg, fd = f(vgs - vds, -vds, p)
    return -fi, -fg, fg + fd


def _jfet_f(vd, vg, vs, p):
    idm, gm, gds = _jfet_canal(vd, vg, vs, p)
    igs, igd, ggs, ggd = _diodos_puerta(vd, vg, vs, p)
    if not all(math.isfinite(v) for v in (idm, gm, gds, igs, igd, ggs, ggd)):
        return None
    s = _sign_j(p.polarity)
    cur = (s * (idm - igd), s * (igs + igd), -s * (idm + igs))
    j_d = (gds + ggd, gm - ggd, -(gm + gds))
    j_g = (-ggd, ggs + ggd, -ggs) if p.Is_g is not None else (0.0, 0.0, 0.0)
    j_s = (-gds, -(gm + ggs), gm + gds + ggs)
    return cur, (j_d, j_g, j_s)



# ------------------------------------------------- MOS nivel 2 flotante ----
# Traduccion float de mna/mosfet_nivel2.py (mismo subconjunto, con NFS y
# subumbral; los diodos de sustrato van en _mos_f). Devuelve (IDM, gm, gds, gmb_num)
# en el marco normalizado, como _mos_punto.

def _mos2_punto_f(vd, vg, vs, vb, p, _extra=False):
    s = 1.0 if p.polarity == "NMOS" else -1.0
    vds0 = s * (vd - vs)
    if vds0 < 0:
        if _extra:
            inv = _mos2_punto_f(vs, vg, vd, vb, p, True)
            if inv is None:
                return None
            (_vi, _von_i, _vdsat_i) = inv
            idm_i, gm_i, gds_i, gmb_i = _vi
            return ((-idm_i, -gm_i, gm_i + gds_i - gmb_i, -gmb_i), _von_i, _vdsat_i)
        inv = _mos2_punto_f(vs, vg, vd, vb, p)
        if inv is None:
            return None
        idm_i, gm_i, gds_i, gmb_i = inv
        return (-idm_i, -gm_i, gm_i + gds_i - gmb_i, -gmb_i)
    von = 0.0
    vdsat = 0.0

    def _ret(_vals):
        return (_vals, von, vdsat) if _extra else _vals
    lvgs = s * (vg - vs)
    lvds = vds0
    lvbs = s * (vb - vs)
    phi = p.Phi
    phi_min_vbs = phi - lvbs
    if phi_min_vbs <= 0 and lvbs <= 0:
        return None

    def _sq(x):
        return math.sqrt(x) if x > 0 else 0.0

    if lvbs <= 0:
        if phi_min_vbs <= 0:
            return None
        sarg1 = _sq(phi_min_vbs)
        if sarg1 == 0:
            return None
        dsrgdb = -0.5 / sarg1
        d2sdb2 = 0.5 * dsrgdb / phi_min_vbs
    else:
        sphi = _sq(phi)
        sarg1 = sphi / (1.0 + 0.5 * lvbs / phi)
        tmp = sarg1 / (phi * sphi)
        dsrgdb = -0.5 * sarg1 * tmp
        d2sdb2 = -dsrgdb * tmp
    if lvbs - lvds <= 0:
        barg = _sq(phi_min_vbs + lvds)
        if barg == 0:
            return None
        dbrgdb = -0.5 / barg
        d2bdb2 = 0.5 * dbrgdb / (phi_min_vbs + lvds)
    else:
        sphi = _sq(phi)
        sphi3 = phi * sphi
        barg = sphi / (1.0 + 0.5 * (lvbs - lvds) / phi)
        tmp = barg / sphi3
        dbrgdb = -0.5 * barg * tmp
        d2bdb2 = -dbrgdb * tmp
    cox = 3.9 * 8.854214871e-12 / p.Tox
    if p.Delta:
        factor = (0.125 * p.Delta * 2.0 * math.pi * 11.7 * 8.854214871e-12
                  / (cox * p.Le * p.W))
    else:
        factor = 0.0
    eta = 1.0 + factor
    vbi = p.Vto - p.Gamma * _sq(phi)
    vbin = vbi + factor * phi_min_vbs
    xd = p.Xd if p.Xd is not None else 0.0
    dgdvbs = dgdvds = dgddb2 = 0.0
    args = argd = argxs = argxd = None
    if p.Gamma > 0 or p.Xd is not None:
        xwd = xd * barg
        xws = xd * sarg1
        argss = argsd = 0.0
        dbargs = dbargd = 0.0
        if p.Xj and p.Xj > 0:
            tmp = 2.0 / p.Xj
            argxs = 1.0 + xws * tmp
            argxd = 1.0 + xwd * tmp
            args = _sq(argxs)
            argd = _sq(argxd)
            tmp2 = 0.5 * p.Xj / p.Le
            argss = tmp2 * (args - 1.0)
            argsd = tmp2 * (argd - 1.0)
        gamasd = p.Gamma * (1.0 - argss - argsd)
        dbxwd = xd * dbrgdb
        dbxws = xd * dsrgdb
        if p.Xj and p.Xj > 0:
            tmp = 0.5 / p.Le
            dbargs = tmp * dbxws / args
            dbargd = tmp * dbxwd / argd
            dasdb2 = -xd * (d2sdb2 + dsrgdb * dsrgdb * xd / (p.Xj * argxs)) / (p.Le * args)
            daddb2 = -xd * (d2bdb2 + dbrgdb * dbrgdb * xd / (p.Xj * argxd)) / (p.Le * argd)
            dgddb2 = -0.5 * p.Gamma * (dasdb2 + daddb2)
            ddxwd = -dbxwd
            dgdvds = -p.Gamma * 0.5 * ddxwd / (p.Le * argd)
        dgdvbs = -p.Gamma * (dbargs + dbargd)
    else:
        gamasd = p.Gamma
    von = vbin + gamasd * sarg1
    xn = 1.0
    argg = 0.0
    dxndvb = dxndvd = dodvds = 0.0
    if p.Nfs:
        _cfs = 1.602176634e-19 * p.Nfs
        _cdonco = -(gamasd * dsrgdb + dgdvbs * sarg1) + factor
        _unscaled = cox * p.Le * p.W
        xn = 1.0 + (_cfs / _unscaled) * (p.W * p.Le) + _cdonco if _unscaled else 1.0
        _tmpv = p.Vtsub * xn
        von += _tmpv
        argg = 1.0 / _tmpv if _tmpv else 0.0
    if lvgs <= vbin and not p.Nfs:
        return _ret((0.0, 0.0, 0.0, 0.0))
    sarg3 = sarg1 ** 3
    sbiarg = _sq(phi)
    body = barg ** 3 - sarg3
    gdbdv = 2.0 * gamasd * (barg * barg * dbrgdb - sarg1 * sarg1 * dsrgdb)
    dodvbs = dgdvbs * sarg1 + gamasd * dsrgdb - factor
    if p.Nfs:
        dxndvb = 2.0 * dgdvbs * dsrgdb + gamasd * d2sdb2 + dgddb2 * sarg1
        dodvbs += p.Vtsub * dxndvb
        dxndvd = dgdvds * dsrgdb
        dodvds = dgdvds * sarg1 + p.Vtsub * dxndvd
    ufact = 1.0
    dudvgs = dudvds = dudvbs = 0.0
    ueff = p.U0 * 1e-4
    vgst = lvgs - von
    if p.Uexp and cox != 0:
        tmp_crit = p.Ucrit * 11.7 * 8.854214871e-12 / cox
        if vgst > tmp_crit and vgst != 0:
            ufact = _exp(p.Uexp * math.log(tmp_crit / vgst)) if tmp_crit > 0 else 1.0
            if not math.isfinite(ufact):
                return None
            ueff = p.U0 * 1e-4 * ufact
            dudvgs = -ufact * p.Uexp / vgst
            dudvbs = p.Uexp * ufact * dodvbs / vgst
    vgsx = lvgs
    if p.Nfs:
        vgsx = max(lvgs, von)
    gammad = gamasd / eta
    _clamped = False
    if gammad > 0:
        gammd2 = gammad * gammad
        argv = (vgsx - vbin) / eta + phi_min_vbs
        if argv <= 0:
            vdsat = dsdvgs = dsdvbs = 0.0
        else:
            arg1 = _sq(1.0 + 4.0 * argv / gammd2)
            vdsat = (vgsx - vbin) / eta + gammd2 * (1.0 - arg1) / 2.0
            _clamped = vdsat < 0
            vdsat = max(vdsat, 0.0)
            dsdvgs = (1.0 - 1.0 / arg1) / eta
            dsdvbs = (gammad * (1.0 - arg1) + 2.0 * argv / (gammad * arg1)) / eta * dgdvbs \
                + 1.0 / arg1 + factor * dsdvgs
    else:
        vdsat = (vgsx - vbin) / eta
        _clamped = vdsat < 0
        vdsat = max(vdsat, 0.0)
        dsdvgs, dsdvbs = 1.0, 0.0
    if p.Vmax and p.Vmax > 0:
        vb_ = _vdsat_baum_f(vgsx, vbin, phi_min_vbs, gammad, sarg3, p, ueff, eta)
        if vb_ is not None:
            vdsat = vb_
            _clamped = False
    if _clamped:
        dsdvgs = dsdvbs = 0.0
    xlamda = p.Lambda
    dldvgs = dldvds = dldvbs = 0.0
    bodys = body
    gdbdvs = gdbdv
    bsarg = barg
    if lvds != 0:
        gammad2 = gamasd
        if lvbs - vdsat <= 0:
            bsarg = _sq(vdsat + phi_min_vbs)
            dbsrdb = -0.5 / bsarg if bsarg != 0 else 0.0
        else:
            sphi = _sq(phi)
            sphi3 = phi * sphi
            bsarg = sphi / (1.0 + 0.5 * (lvbs - vdsat) / phi)
            dbsrdb = -0.5 * bsarg * bsarg / sphi3
        bodys = bsarg ** 3 - sarg3
        gdbdvs = 2.0 * gammad2 * (bsarg * bsarg * dbsrdb - sarg1 * sarg1 * dsrgdb)
        if p.Xd is not None:
            if not (p.Vmax and p.Vmax > 0):
                if p.Lambda == 0:
                    argv = (lvds - vdsat) / 4.0
                    sargv = _sq(1.0 + argv * argv)
                    arg1 = _sq(argv + sargv)
                    xlfact = xd / (p.Le * lvds)
                    xlamda = xlfact * arg1
                    dldsat = lvds * xlamda / (8.0 * sargv)
                else:
                    dldsat = 0.0
            else:
                argv = (vgsx - vbin) / eta - vdsat
                xlamda, dldsat, dsdvgs, dsdvbs = _baum_xlamda_f(
                    p, ueff, lvds, vdsat, argv, gammad2, bsarg, sarg1, sarg3,
                    dbsrdb, dsrgdb, gdbdvs, dgdvbs, bodys, factor, eta)
            dldvgs = dldsat * dsdvgs
            dldvds = -xlamda + dldsat
            dldvbs = dldsat * dsdvbs
    xwb = xd * sbiarg
    xld = p.Le - xwb
    clfact = 1.0 - xlamda * lvds
    dldvds = -xlamda + dldvds
    xleff = p.Le * clfact
    deltal = xlamda * lvds * p.Le
    if p.Xd is None:
        xwb = 0.25e-6
    if xleff < xwb:
        xleff = xwb / (1.0 + (deltal - xld) / xwb)
        clfact = xleff / p.Le
        dfact = (xleff * xleff) / (xwb * xwb)
        dldvgs *= dfact
        dldvds *= dfact
        dldvbs *= dfact
    if clfact == 0:
        return None
    beta = p.Kp * p.W / p.Le
    beta1 = beta * ufact / clfact
    gammad = gamasd
    if lvds <= 1e-10:
        if lvgs <= von:
            if p.Nfs:
                _earg = max(argg * (lvgs - von), -700.0)
                return _ret((0.0, 0.0, beta1 * (von - vbin - gammad * sarg1)
                        * _exp(_earg), 0.0))
            return _ret((0.0, 0.0, 0.0, 0.0))
        return _ret((0.0, 0.0, beta1 * (lvgs - vbin - gammad * sarg1), 0.0))
    if p.Nfs and lvgs <= von:
        # subumbral (como el Decimal)
        if vdsat <= 0:
            return _ret((0.0, 0.0, 0.0, 0.0))
        vdson = min(vdsat, lvds)
        if lvds > vdsat:
            _barg, _body, _gdbdv = bsarg, bodys, gdbdvs
        else:
            _barg, _body, _gdbdv = barg, body, gdbdv
        cdson = beta1 * ((von - vbin - eta * vdson / 2.0) * vdson
                         - gammad * _body / 1.5)
        didvds = beta1 * (von - vbin - eta * vdson - gammad * _barg)
        gdson = -cdson * dldvds / clfact - beta1 * dgdvds * _body / 1.5
        if lvds < vdsat:
            gdson += didvds
        gbson = (-cdson * dldvbs / clfact
                 + beta1 * (dodvbs * vdson + factor * vdson
                            - dgdvbs * _body / 1.5 - _gdbdv))
        if lvds > vdsat:
            gbson += didvds * dsdvbs
        expg = _exp(max(argg * (lvgs - von), -700.0))
        cdrain = cdson * expg
        gmw = cdrain * argg
        gm = gmw + (didvds * dsdvgs * expg if lvds > vdsat else 0.0)
        _tmp = gmw * (lvgs - von) / xn if xn else 0.0
        gds = gdson * expg - gm * dodvds - _tmp * dxndvd
        gmbs = gbson * expg - gm * dodvbs - _tmp * dxndvb
        vals = (cdrain, gm, gds, -gmbs)
        if not all(math.isfinite(v) for v in vals):
            return None
        return _ret(vals)
    if lvds <= vdsat:
        core = ((lvgs - vbin - eta * lvds / 2.0) * lvds
                - gammad * body / 1.5)
        cdrain = beta1 * core
        gm = cdrain * (dudvgs / ufact - dldvgs / clfact) + beta1 * lvds
        gds = (cdrain * (dudvds / ufact - dldvds / clfact)
               + beta1 * (lvgs - vbin - eta * lvds - gammad * barg))
        gmbs = (cdrain * (dudvbs / ufact - dldvbs / clfact)
                - beta1 * (gdbdv + dgdvbs * body / 1.5 - factor * lvds))
    else:
        cdrain = beta1 * ((lvgs - vbin - eta * vdsat / 2.0) * vdsat
                          - gammad * bodys / 1.5)
        gm = (cdrain * (dudvgs / ufact - dldvgs / clfact) + beta1 * vdsat
              + beta1 * (lvgs - vbin - eta * vdsat - gammad * bsarg) * dsdvgs)
        gds = (-cdrain * dldvds / clfact
               - beta1 * dgdvds * bodys / 1.5)
        gmbs = (cdrain * (dudvbs / ufact - dldvbs / clfact)
                - beta1 * (gdbdvs + dgdvbs * bodys / 1.5 - factor * vdsat)
                + beta1 * (lvgs - vbin - eta * vdsat - gammad * bsarg) * dsdvbs)
    vals = (cdrain, gm, gds, -gmbs)  # gmb_num en marco VSB (como el Decimal)
    if not all(math.isfinite(v) for v in vals):
        return None
    return _ret(vals)



def _qmeyer_f(vgs, vgd, von, vdsat, phi, cox_t):
    """(capgs, capgd, capgb) de Meyer flotante, como `_qmeyer` Decimal."""
    vdst = vdsat if vdsat > 0.025 else 0.025
    vgst = vgs - von
    if vgst <= -phi:
        return (0.0, 0.0, cox_t / 2.0)
    if vgst <= -phi / 2.0:
        return (0.0, 0.0, -vgst * cox_t / (2.0 * phi))
    if vgst <= 0:
        capgb = -vgst * cox_t / (2.0 * phi)
        capgs = vgst * cox_t / (1.5 * phi) + cox_t / 3.0
        vds = vgs - vgd
        if vds >= vdst:
            return (capgs, 0.0, capgb)
        vddif = 2.0 * vdst - vds
        vddif1 = vdst - vds
        vddif2 = vddif * vddif
        capgd = capgs * (1.0 - vdst * vdst / vddif2)
        capgs = capgs * (1.0 - vddif1 * vddif1 / vddif2)
        return (capgs, capgd, capgb)
    vds = vgs - vgd
    if vdst <= vds:
        return (cox_t / 3.0, 0.0, 0.0)
    vddif = 2.0 * vdst - vds
    vddif1 = vdst - vds
    vddif2 = vddif * vddif
    capgd = cox_t * (1.0 - vdst * vdst / vddif2) / 3.0
    capgs = cox_t * (1.0 - vddif1 * vddif1 / vddif2) / 3.0
    return (capgs, capgd, 0.0)


def _mos2_meyer_caps_f(vd, vg, vs, vb, p):
    """(capgs, capgd, capgb) de Meyer flotantes (sin solapes), o None."""
    s = 1.0 if p.polarity == "NMOS" else -1.0
    vds0 = s * (vd - vs)
    if vds0 < 0:
        inv = _mos2_meyer_caps_f(vs, vg, vd, vb, p)
        if inv is None:
            return None
        return (inv[1], inv[0], inv[2])
    r = _mos2_punto_f(vd, vg, vs, vb, p, True)
    if r is None:
        return None
    _vals, von, vdsat = r
    lvgs = s * (vg - vs)
    vgd = lvgs - vds0
    cox_t = (3.9 * 8.854214871e-12 / p.Tox) * p.W * p.Le
    caps = _qmeyer_f(lvgs, vgd, von, vdsat, p.Phi, cox_t)
    if not all(math.isfinite(v) for v in caps):
        return None
    return caps


def _mos1_meyer_caps_f(vd, vg, vs, vb, p):
    """(capgs, capgd, capgb) de Meyer de nivel 1 flotantes (sin solapes)."""
    s = 1.0 if p.polarity == "NMOS" else -1.0
    vds0 = s * (vd - vs)
    if vds0 < 0:
        inv = _mos1_meyer_caps_f(vs, vg, vd, vb, p)
        if inv is None:
            return None
        return (inv[1], inv[0], inv[2])
    if not p.Tox:
        return (0.0, 0.0, 0.0)
    if not p.W or not p.Le or not p.Phi:
        return None
    lvgs = s * (vg - vs)
    lvbs = s * (vb - vs)
    if lvbs <= 0:
        _arg = p.Phi - lvbs
        if _arg <= 0:
            return None
        sarg = math.sqrt(_arg)
    else:
        _sphi = math.sqrt(p.Phi)
        sarg = max(_sphi - lvbs / (2.0 * _sphi), 0.0)
    von = p.Vto + p.Gamma * (sarg - math.sqrt(p.Phi))
    vgst = lvgs - von
    vdsat = vgst if vgst > 0 else 0.0
    vgd = lvgs - vds0
    cox_t = (3.9 * 8.854214871e-12 / p.Tox) * p.W * p.Le
    caps = _qmeyer_f(lvgs, vgd, von, vdsat, p.Phi, cox_t)
    if not all(math.isfinite(v) for v in caps):
        return None
    return caps


def _mos_charge_state_f(vd, vg, vs, vb, p, prev):
    """Como `transient._mos_charge_state` (Decimal) pero flotante."""
    s = 1.0 if p.polarity == "NMOS" else -1.0
    vgs_n = s * (vg - vs)
    vgd_n = s * (vg - vd)
    vgb_n = s * (vg - vb)
    vbd_n = s * (vb - vd)
    vbs_n = s * (vb - vs)
    cm = (_mos2_meyer_caps_f(vd, vg, vs, vb, p) if p.model == "L2"
          else _mos1_meyer_caps_f(vd, vg, vs, vb, p))
    if cm is None:
        return None
    fc = p.Fc if p.Fc is not None else 0.5
    qbd, cbd = (_deplexion_f(vbd_n, p.Cjbd, p.Pb, p.Mj, fc)
               if p.Cjbd else (0.0, 0.0))
    qbs, cbs = (_deplexion_f(vbs_n, p.Cjbs, p.Pb, p.Mj, fc)
               if p.Cjbs else (0.0, 0.0))
    ov = ((p.Cgso or 0.0) * p.W, (p.Cgdo or 0.0) * p.W, (p.Cgbo or 0.0) * p.Le)
    vs_n = (vgs_n, vgd_n, vgb_n)
    if prev is None:
        q_prev = tuple((2.0 * cm[k] + ov[k]) * vs_n[k] for k in range(3))
        c_prev = cm
        v_prev = vs_n
    else:
        q_prev = prev[0:3]
        v_prev = prev[10:13]
        c_prev = prev[15:18]
    qs = []
    sums = []
    for k in range(3):
        cap_sum = cm[k] + c_prev[k] + ov[k]
        sums.append(cap_sum)
        qs.append(q_prev[k] + (vs_n[k] - v_prev[k]) * cap_sum)
    vals = (qs[0], qs[1], qs[2], qbd, qbs, sums[0], sums[1], sums[2],
            cbd, cbs, cm[0], cm[1], cm[2], vgs_n, vgd_n, vgb_n, vbd_n, vbs_n)
    if not all(math.isfinite(v) for v in vals):
        return None
    return ((qs[0], qs[1], qs[2], qbd, qbs),
            (sums[0], sums[1], sums[2], cbd, cbs), cm,
            (vgs_n, vgd_n, vgb_n, vbd_n, vbs_n))


def _baum_xlamda_f(p, ueff, lvds, vdsat, argv, gammad, bsarg, sarg1, sarg3,
                   dbsrdb, dsrgdb, gdbdvs, dgdvbs, bodys, factor, eta):
    xdv = p.Xd / math.sqrt(p.Neff) if p.Neff and p.Neff > 0 else 0.0
    xlv = p.Vmax * xdv / (2.0 * ueff) if ueff else 0.0
    vqchan = argv - gammad * bsarg
    dqdsat = -1.0 + gammad * dbsrdb
    vl = p.Vmax * p.Le
    dfunds = vl * dqdsat - ueff * vqchan
    dfundg = (vl - ueff * vdsat) / eta
    dfundb = (-vl * (1.0 + dqdsat - factor / eta)
              + ueff * (gdbdvs - dgdvbs * bodys / 1.5) / eta)
    if dfunds == 0:
        return p.Lambda, 0.0, 0.0, 0.0
    dsdvgs = -dfundg / dfunds
    dsdvbs = -dfundb / dfunds
    argv2 = max(lvds - vdsat, 0.0)
    xls = math.sqrt(xlv * xlv + argv2)
    dldsat = xdv / (2.0 * xls) if xls else 0.0
    xlfact = xdv / (p.Le * lvds) if lvds != 0 else 0.0
    xlamda = xlfact * (xls - xlv)
    dldsat = dldsat / p.Le
    return xlamda, dldsat, dsdvgs, dsdvbs


def _vdsat_baum_f(vgsx, vbin, phi_min_vbs, gammad, sarg3, p, ueff, eta):
    gammd2 = gammad * gammad
    v1 = (vgsx - vbin) / eta + phi_min_vbs
    v2 = phi_min_vbs
    xv = p.Vmax * p.Le / ueff if ueff else 0.0
    a1 = gammad / 0.75
    b1 = -2.0 * (v1 + xv)
    c1 = -2.0 * gammad * xv
    d1 = 2.0 * v1 * (v2 + xv) - v2 * v2 - 4.0 / 3.0 * gammad * sarg3
    a = -b1
    b = a1 * c1 - 4.0 * d1
    c = -d1 * (a1 * a1 - 4.0 * b1) - c1 * c1
    r = -a * a / 3.0 + b
    s = 2.0 * a ** 3 / 27.0 - a * b / 3.0 + c
    pv = s * s / 4.0 + r ** 3 / 27.0
    p0 = abs(pv)
    p2 = math.sqrt(p0)
    if pv < 0:
        ro = math.sqrt(s * s / 4.0 + p0)
        ro = math.exp(math.log(ro) / 3.0) if ro > 0 else 0.0
        fi = math.atan(-2.0 * p2 / s) if s != 0 else 0.0
        y3 = 2.0 * ro * math.cos(fi / 3.0) - a / 3.0
    else:
        p3v = -s / 2.0 + p2
        p3 = math.exp(math.log(abs(p3v)) / 3.0) if p3v != 0 else 0.0
        p4v = -s / 2.0 - p2
        p4 = math.exp(math.log(abs(p4v)) / 3.0) if p4v != 0 else 0.0
        y3 = p3 + p4 - a / 3.0
    a3sq = a1 * a1 / 4.0 - b1 + y3
    b3sq = y3 * y3 / 4.0 - d1
    if a3sq < 0 or b3sq < 0:
        return None
    a3 = math.sqrt(a3sq)
    b3 = math.sqrt(b3sq)
    xvalid = None
    sig1 = (1.0, -1.0, 1.0, -1.0)
    sig2 = (1.0, 1.0, -1.0, -1.0)
    for i in range(4):
        a4 = a1 / 2.0 + sig1[i] * a3
        b4 = y3 / 2.0 + sig2[i] * b3
        delta4 = a4 * a4 / 4.0 - b4
        if delta4 < 0:
            continue
        tmp = math.sqrt(delta4)
        for cand in (-a4 / 2.0 + tmp, -a4 / 2.0 - tmp):
            if cand <= 0:
                continue
            poly = cand ** 4 + a1 * cand ** 3 + b1 * cand ** 2 + c1 * cand + d1
            if abs(poly) > 1e-6:
                continue
            if xvalid is None or cand < xvalid:
                xvalid = cand
    if xvalid is None:
        return None
    vdsat = xvalid * xvalid - phi_min_vbs
    return vdsat if vdsat > 0 else 0.0


# --------------------------------------------------------------- Newton -----

def _v(x, i):
    return 0.0 if i is None else x[i]


def _vcrit(vt, isat):
    arg = vt / (math.sqrt(2.0) * isat)
    return vt * math.log(arg) if arg > 0 else _INF


_UNIONES_CACHE: dict = {}


def _uniones_cacheadas(dispositivos):
    clave = id(dispositivos)
    hit = _UNIONES_CACHE.get(clave)
    if hit is not None and hit[0] is dispositivos:
        return hit[1]
    u = _uniones(dispositivos)
    if len(_UNIONES_CACHE) > 8:
        _UNIONES_CACHE.clear()
    _UNIONES_CACHE[clave] = (dispositivos, u)
    return u


_GMAX_CACHE: dict = {}


def _gmax_cacheado(g_filas):
    clave = id(g_filas)
    hit = _GMAX_CACHE.get(clave)
    if hit is not None and hit[0] is g_filas:
        return hit[1]
    gmax = max((abs(v) for fila in g_filas for v in fila.values()), default=0.0)
    if len(_GMAX_CACHE) > 8:
        _GMAX_CACHE.clear()
    _GMAX_CACHE[clave] = (g_filas, gmax)
    return gmax


def _uniones(dispositivos):
    """(i+, i-, signo, vt, vcrit) para limitar, como `pnjlim.uniones_de`."""
    out = []
    for d in dispositivos:
        if d.tipo == "D":
            vt = d.p.n * d.p.Vt
            out.append((d.idx[0], d.idx[1], 1.0, vt, _vcrit(vt, d.p.Is)))
        elif d.tipo == "Q":
            s = 1.0 if d.p.polarity == "NPN" else -1.0
            vf, vr = d.p.Nf * d.p.Vt, d.p.Nr_b * d.p.Vt
            out.append((d.idx[1], d.idx[2], s, vf, _vcrit(vf, d.p.Is)))
            out.append((d.idx[1], d.idx[0], s, vr, _vcrit(vr, d.p.Is)))
    return out


def _factor_pnjlim(x, dx, uniones):
    a = 1.0
    for ip, im, s, vt, vc in uniones:
        vold = s * ((0.0 if ip is None else x[ip]) - (0.0 if im is None else x[im]))
        dv = s * ((0.0 if ip is None else dx[ip]) - (0.0 if im is None else dx[im]))
        if dv <= 0:
            continue
        vnew = vold + dv
        if vnew > vc and abs(dv) > 2.0 * vt:
            if vold > 0:
                arg = 1.0 + dv / vt
                vlim = vold + vt * math.log(arg) if arg > 0 else vc
            else:
                vlim = vt * math.log(vnew / vt) if vnew > 0 else vc
            if vlim < vnew:
                a = min(a, max(vlim - vold, 0.0) / dv)
    return a


_PREP_CACHE: dict = {}
_FILAS_CACHE: dict = {}


def _prepara_cacheada(dispositivos):
    clave = id(dispositivos)
    hit = _PREP_CACHE.get(clave)
    if hit is not None and hit[0] is dispositivos:
        return hit[1]
    prep = _prepara(dispositivos)
    if len(_PREP_CACHE) > 8:
        _PREP_CACHE.clear()
    _PREP_CACHE[clave] = (dispositivos, prep)
    return prep


def _filas_compactas_cacheadas(g_filas):
    clave = id(g_filas)
    hit = _FILAS_CACHE.get(clave)
    if hit is not None and hit[0] is g_filas:
        return hit[1]
    compactas = tuple(tuple(fila.items()) for fila in g_filas)
    if len(_FILAS_CACHE) > 8:
        _FILAS_CACHE.clear()
    _FILAS_CACHE[clave] = (g_filas, compactas)
    return compactas


def _prepara(dispositivos):
    """Constantes por dispositivo para `evalua` (sin recalcular por llamada):
    tuplas (tipo, ...) con lo que la rama caliente necesita."""


    out = []
    for d in dispositivos:
        p = d.p
        if d.tipo == "D" and p.Ikf is None and p.Isr is None \
                and p.RevTail is None \
                and p.kind in ("SHOCKLEY", "RECT", "LED", "SCHOTTKY"):
            _nvt = p.n * p.Vt
            out.append((0, d.idx[0], d.idx[1], p.Is, _nvt, p.Is / _nvt))
        else:
            out.append((1, d))
    return out


def evalua(x, dispositivos, prep=None, con_bloques=True):
    """(corrientes_por_fila, bloques_jacobiano) en `x`, o None si desborda.

    `bloques`: [(filas_idx, cols_idx, matriz)] con entradas a sumar a J.
    `prep`: salida de `_prepara` (la construye `newton` una sola vez)."""
    corrientes = {}
    bloques = []
    if prep is None:
        prep = _prepara(dispositivos)

    def suma(idx, i):
        if idx is not None:
            corrientes[idx] = corrientes.get(idx, 0.0) + i

    for entrada in prep:
        if entrada[0] == 0:
            _t, ia, ik, _is, _nvt, _is_nvt = entrada
            vd = (0.0 if ia is None else x[ia]) - (0.0 if ik is None else x[ik])
            _arg = vd / _nvt
            e = (math.exp(_arg) if -745.0 < _arg < 709.0
                 else (_INF if _arg >= 709.0 else 0.0))
            i, g = _is * (e - 1.0), _is_nvt * e
            if not (math.isfinite(i) and math.isfinite(g)):
                return None
            if ia is not None:
                corrientes[ia] = corrientes.get(ia, 0.0) + i
            if ik is not None:
                corrientes[ik] = corrientes.get(ik, 0.0) - i
            if con_bloques:
                bloques.append(((ia, ik), (ia, ik), ((g, -g), (-g, g))))
            continue
        d = entrada[1]
        p = d.p
        if d.tipo == "D":
            ia, ik = d.idx
            vd = (0.0 if ia is None else x[ia]) - (0.0 if ik is None else x[ik])
            i, g = _diodo_f(vd, p)
            if not (math.isfinite(i) and math.isfinite(g)):
                return None
            if ia is not None:
                corrientes[ia] = corrientes.get(ia, 0.0) + i
            if ik is not None:
                corrientes[ik] = corrientes.get(ik, 0.0) - i
            if con_bloques:
                bloques.append(((ia, ik), (ia, ik), ((g, -g), (-g, g))))
        elif d.tipo == "Q":
            ic_, ib_, ie_ = d.idx
            vc_, vb_, ve_ = _v(x, ic_), _v(x, ib_), _v(x, ie_)
            r = _bjt_punto(vc_, vb_, ve_, p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                suma(idx, i)
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
            if d.rbb is not None:
                x_idx, rb = d.rbb
                ev = _bjt_rbb_f(vc_, vb_, ve_, p, rb, cur, jac)
                if ev is None:
                    return None
                rbb_v, grad = ev
                corr = (_v(x, x_idx) - vb_) * (1.0 / rbb_v - 1.0 / rb)
                suma(x_idx, corr)
                suma(ib_, -corr)
                g_ = 1.0 / rbb_v - 1.0 / rb
                dvx = _v(x, x_idx) - vb_
                k_ = -dvx / (rbb_v * rbb_v)
                dmap: dict = {}
                for node, gk in zip(d.idx, grad):
                    if node is not None:
                        dmap[node] = dmap.get(node, 0.0) + k_ * gk
                if x_idx is not None:
                    dmap[x_idx] = dmap.get(x_idx, 0.0) + g_
                if ib_ is not None:
                    dmap[ib_] = dmap.get(ib_, 0.0) - g_
                cols = tuple(dmap)
                mat = (tuple(dmap.get(c, 0.0) for c in cols),
                       tuple(-dmap.get(c, 0.0) for c in cols))
                bloques.append(((x_idx, ib_), cols, mat))
        elif d.tipo == "M":
            r = _mos_f(*(_v(x, i) for i in d.idx), p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                suma(idx, i)
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
        elif d.tipo == "J":
            r = _jfet_f(*(_v(x, i) for i in d.idx), p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                suma(idx, i)
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
    return corrientes, bloques


def _evalua_en_f(x, prep, f, con_bloques=True):
    """Suma las corrientes de los dispositivos directamente sobre el vector
    denso `f` (evita crear un dict `corrientes` por iteración de Newton) y
    devuelve `bloques` (o `True` si `not con_bloques`), o `None` si desborda."""
    bloques = [] if con_bloques else True
    _mexp = math.exp
    _isfinite = math.isfinite
    _inf = _INF

    for entrada in prep:
        if entrada[0] == 0:
            _t, ia, ik, _is, _nvt, _is_nvt = entrada
            vd = (0.0 if ia is None else x[ia]) - (0.0 if ik is None else x[ik])
            _arg = vd / _nvt
            e = (_mexp(_arg) if -745.0 < _arg < 709.0
                 else (_inf if _arg >= 709.0 else 0.0))
            i = _is * (e - 1.0)
            g = _is_nvt * e
            if not (_isfinite(i) and _isfinite(g)):
                return None
            if ia is not None:
                f[ia] += i
            if ik is not None:
                f[ik] -= i
            if con_bloques:
                bloques.append(((ia, ik), (ia, ik), ((g, -g), (-g, g))))
            continue
        d = entrada[1]
        p = d.p
        if d.tipo == "D":
            ia, ik = d.idx
            vd = (0.0 if ia is None else x[ia]) - (0.0 if ik is None else x[ik])
            i, g = _diodo_f(vd, p)
            if not (_isfinite(i) and _isfinite(g)):
                return None
            if ia is not None:
                f[ia] += i
            if ik is not None:
                f[ik] -= i
            if con_bloques:
                bloques.append(((ia, ik), (ia, ik), ((g, -g), (-g, g))))
        elif d.tipo == "Q":
            ic_, ib_, ie_ = d.idx
            vc_, vb_, ve_ = _v(x, ic_), _v(x, ib_), _v(x, ie_)
            r = _bjt_punto(vc_, vb_, ve_, p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                if idx is not None:
                    f[idx] += i
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
            if d.rbb is not None:
                x_idx, rb = d.rbb
                ev = _bjt_rbb_f(vc_, vb_, ve_, p, rb, cur, jac)
                if ev is None:
                    return None
                rbb_v, grad = ev
                dvx = _v(x, x_idx) - vb_
                g_ = 1.0 / rbb_v - 1.0 / rb
                corr = dvx * g_
                if x_idx is not None:
                    f[x_idx] += corr
                if ib_ is not None:
                    f[ib_] -= corr
                if con_bloques:
                    k_ = -dvx / (rbb_v * rbb_v)
                    dmap: dict = {}
                    for node, gk in zip(d.idx, grad):
                        if node is not None:
                            dmap[node] = dmap.get(node, 0.0) + k_ * gk
                    if x_idx is not None:
                        dmap[x_idx] = dmap.get(x_idx, 0.0) + g_
                    if ib_ is not None:
                        dmap[ib_] = dmap.get(ib_, 0.0) - g_
                    cols = tuple(dmap)
                    mat = (tuple(dmap.get(c, 0.0) for c in cols),
                           tuple(-dmap.get(c, 0.0) for c in cols))
                    bloques.append(((x_idx, ib_), cols, mat))
        elif d.tipo == "M":
            r = _mos_f(*(_v(x, i) for i in d.idx), p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                if idx is not None:
                    f[idx] += i
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
        elif d.tipo == "J":
            r = _jfet_f(*(_v(x, i) for i in d.idx), p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                if idx is not None:
                    f[idx] += i
            if con_bloques:
                bloques.append((d.idx, d.idx, jac))
    return bloques


def newton(g_filas, b, dispositivos, x0=None, max_iter=100, extra=None,
           congelar=False, lu_previa=None, devolver_lu=False,
           aceptar_delta=False, precision=1e-7):
    """Resuelve ``G·x − b + dev(x) (+ extra) = 0`` en flotante.

    `extra`: callable opcional `x -> (aportes, bloques)` con la misma forma
    que `evalua` (p. ej. los sellos de condensadores en transitorio), o None.
    Con `congelar=True` el jacobiano se factoriza una sola vez (con arranque
    en caliente, p. ej. un paso de transitorio) y se refactoriza si deja de
    descender el residuo: el residuo comprobado es siempre el verdadero.
    Devuelve la lista `x`. Levanta `SinConvergencia` si no converge: quien
    llama decide si cae al motor exacto; nunca devuelve un resultado sin
    residuo comprobado, salvo con `aceptar_delta` (solo transitorio con LU
    congelada, paso completo sin limitar y correccion <= 1e-7*escala con
    residuo en x ya <= 1e-6 de escala: el punto nuevo queda a O(delta) del
    verificado en x, y el contraste de trayectoria de `corre` lo acota).
    `precision`: corrección relativa con la que se da por convergido.
    """
    from academic_core.domain.circuits.mna.rapido import SingularRapido, factoriza

    n = len(g_filas)
    x = [0.0] * n if x0 is None else list(x0)
    uniones = _uniones_cacheadas(dispositivos)
    prep = _prepara_cacheada(dispositivos)
    filas_c = _filas_compactas_cacheadas(g_filas)
    _isfinite = math.isfinite

    def residuo(xx, con_bloques=True):
        f = [0.0] * n
        for i, items in enumerate(filas_c):
            k = len(items)
            if k == 2:
                (c0, v0), (c1, v1) = items
                f[i] = -b[i] + (v0 * xx[c0] + v1 * xx[c1])
            elif k == 3:
                (c0, v0), (c1, v1), (c2, v2) = items
                f[i] = -b[i] + (v0 * xx[c0] + v1 * xx[c1] + v2 * xx[c2])
            elif k == 1:
                c0, v0 = items[0]
                f[i] = -b[i] + v0 * xx[c0]
            else:
                acc = 0.0
                for c, v in items:
                    acc += v * xx[c]
                f[i] = -b[i] + acc
        res = _evalua_en_f(xx, prep, f, con_bloques)
        if res is None:
            return None, None
        bloques = res if con_bloques else None
        if extra is not None:
            ap, bl = extra(xx)
            if ap is None:
                return None, None
            for idx, i in ap.items():
                f[idx] += i
            if bloques is not None:
                bloques = bloques + bl
        return f, bloques

    def norma(f):
        return max(map(abs, f), default=0.0)

    def _lu_de(filas_j):
        # GMIN solo en el jacobiano (preacondicionador tipo SPICE): el residuo
        # F(x) comprobado es el verdadero, así que el punto convergido no
        # cambia; solo se regulariza la factorización cuando las
        # conductancias reales (~1e-13) quedan bajo el suelo relativo de la
        # LU frente a los sellos de 1 de las fuentes de tensión.
        ultimo = None
        for gm in (0.0, 1e-12, 1e-10, 1e-8, 1e-6):
            candidatas = filas_j
            if gm and uniones:
                candidatas = [dict(fl) for fl in filas_j]
                for ip, im, _s, _vt, _vc in uniones:
                    if ip is not None:
                        candidatas[ip][ip] = candidatas[ip].get(ip, 0.0) + gm
                        if im is not None:
                            candidatas[ip][im] = candidatas[ip].get(im, 0.0) - gm
                    if im is not None:
                        candidatas[im][im] = candidatas[im].get(im, 0.0) + gm
                        if ip is not None:
                            candidatas[im][ip] = candidatas[im].get(ip, 0.0) - gm
            try:
                return factoriza(candidatas)
            except Exception as exc:  # singular en flotante: probar el siguiente gm
                ultimo = exc
        raise SinConvergencia(f"jacobiano singular en flotante ({ultimo})")

    f, bloques = residuo(x, not (congelar and lu_previa is not None))
    if f is None:
        raise SinConvergencia("evaluación inicial no finita")
    nf = norma(f)
    lu_fija = lu_previa if congelar else None
    refactor = 0
    desde_factor = 0
    iteraciones = 0
    gmax = _gmax_cacheado(g_filas)
    bmax = max(map(abs, b), default=0.0)
    for _it in range(max_iter):
        iteraciones = _it + 1
        if bloques is None and not (congelar and lu_fija is not None):
            f, bloques = residuo(x, True)
            if f is None:
                raise SinConvergencia("evaluación no finita en refactorización")
            nf = norma(f)
        if congelar and lu_fija is not None:
            dx = lu_fija.resuelve([-v for v in f])
        else:
            filas = [dict(fila) for fila in g_filas]
            for rows_i, cols_i, mat in bloques:
                for r_i, ri in enumerate(rows_i):
                    if ri is None:
                        continue
                    fila = filas[ri]
                    for c_i, ci in enumerate(cols_i):
                        if ci is None:
                            continue
                        v = mat[r_i][c_i]
                        if v:
                            fila[ci] = fila.get(ci, 0.0) + v
            lu_nueva = _lu_de(filas)
            if congelar:
                lu_fija = lu_nueva
            dx = lu_nueva.resuelve([-v for v in f])
        paso = _factor_pnjlim(x, dx, uniones) if uniones else 1.0
        if aceptar_delta and congelar and lu_fija is not None and paso == 1.0:
            _esc_d = max(1.0, max(map(abs, x), default=0.0))
            _delta_d = max(map(abs, dx), default=0.0)
            if _delta_d <= precision * _esc_d and \
                    nf <= 1e-6 * max(1.0, gmax * _esc_d + bmax):
                xn = [xi + di for xi, di in zip(x, dx)]
                if all(map(math.isfinite, xn)):
                    iteraciones = _it + 1
                    return (xn, lu_fija, iteraciones) if devolver_lu else xn
        aceptado = False
        for _bt in range(30):
            xn = [xi + paso * di for xi, di in zip(x, dx)]
            if not all(map(math.isfinite, xn)):
                paso *= 0.5
                continue
            fn, bln = residuo(xn, lu_fija is None)
            if fn is None:
                paso *= 0.5
                continue
            nn = norma(fn)
            if nn <= nf or paso < 1e-10:
                aceptado = True
                break
            paso *= 0.5
        if not aceptado:
            if congelar and lu_fija is not None and refactor < 2:
                lu_fija = None
                refactor += 1
                continue
            raise SinConvergencia("sin descenso del residuo en el Newton flotante")
        delta = abs(paso) * max(map(abs, dx), default=0.0)
        escala = max(1.0, max(map(abs, xn), default=0.0))
        x, f, bloques = xn, fn, bln
        nf = nn
        desde_factor += 1
        # residuo relativo a la escala de filas (con gc=2C/h grande, un
        # residuo absoluto de 1e-8 sería pedir más que el propio flotante)
        if delta <= precision * escala and nf <= 1e-8 * max(1.0, gmax * escala + bmax):
            return (x, lu_fija, iteraciones) if devolver_lu else x
        if congelar and lu_fija is not None and desde_factor >= 15:
            lu_fija = None
            desde_factor = 0
    raise SinConvergencia(f"sin convergencia en {max_iter} iteraciones (residuo {nf:.3g})")