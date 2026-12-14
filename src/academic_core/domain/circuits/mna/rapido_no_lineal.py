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
                 "Cje", "Vje", "Mje", "Cjc", "Vjc", "Mjc", "Tf", "Tr", "Fc",
                 "Tt", "Cjo", "p2")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k))

    @property
    def con_cargas(self):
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
                  Fc=_f(pv.Fc))
    p = extract_diode_params(comp)
    return _F(kind="SHOCKLEY", Is=float(p.Is), n=float(p.n), Vt=float(p.Vt),
              Ikf=_f(p.Ikf), Isr=_f(p.Isr), Nr=_f(p.Nr), Vj=_f(p.Vj),
              M=_f(p.M), RevTail=_f(p.RevTail), Tt=_f(p.Tt), Cjo=_f(p.Cjo),
              Fc=_f(p.Fc))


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
              Tf=_f(p.Tf), Tr=_f(p.Tr), Fc=_f(p.Fc))


def _params_mos(comp):
    from academic_core.domain.circuits.mna.mosfet import extract_mosfet_params
    p = extract_mosfet_params(comp)
    if getattr(p, "model", "L1") == "L2":
        # puente: el puerto Decimal a 17 cifras (sin puerto flotante propio
        # todavia; correcto y suficiente para OP/MC, lento en TRAN grande)
        return _F(polarity=p.polarity, p2=p)
    return _F(polarity=p.polarity, Kp=float(p.Kp), Vto=float(p.Vto),
              Lambda=float(p.Lambda), Phi=float(p.Phi), Gamma=float(p.Gamma),
              model=p.model, N=float(p.N), Ut=float(p.Ut))


def _params_jfet(comp):
    from academic_core.domain.circuits.mna.jfet import extract_jfet_params
    p = extract_jfet_params(comp)
    return _F(polarity=p.polarity, Idss=float(p.Idss), Vp=float(p.Vp),
              Lambda=float(p.Lambda), B=_f(p.B), Pb=_f(p.Pb), Is_g=_f(p.Is),
              N_g=_f(p.N), Vt_g=_f(p.Vt))


def extrae_dispositivos(circuito, prob):
    """Lista de `Dispositivo` del circuito, o `NoSoportado` si algo queda fuera.

    Los índices son los de `prob` (None = referencia, como en el exacto)."""
    ni = prob.node_index.get
    out = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        t = c.type.upper()
        if t == "D":
            out.append(Dispositivo("D", (ni(c.pins["A"]), ni(c.pins["K"])),
                                   _params_diodo(c)))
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
                                   _params_mos(c)))
        elif t == "J":
            out.append(Dispositivo("J", (ni(c.pins["D"]), ni(c.pins["G"]),
                                        ni(c.pins["S"])), _params_jfet(c)))
    return tuple(out)


# ------------------------------------------------------------- diodo float --

def _cola_inversa(vd, p):
    if p.RevTail is None or vd >= -3.0 * p.n * p.Vt:
        return None
    a = 3.0 * p.n * p.Vt / (math.e * vd)
    a3 = a * a * a
    return -p.Is * (1.0 + a3), 3.0 * p.Is * a3 / vd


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
    if p.Tt is None and p.Cjo is None:
        return 0.0, 0.0
    i_, g_ = _diodo_f(vd, p)
    if not (math.isfinite(i_) and math.isfinite(g_)):
        return None
    fc = p.Fc if p.Fc is not None else 0.5
    qd, cd = (_deplexion_f(vd, p.Cjo, p.Vj or 1.0, p.M or 0.0, fc)
              if p.Cjo is not None else (0.0, 0.0))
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
    """((Qbe, Qbc), (Cbe, Cbc)) flotante en signo forward, o None si no finito."""
    if not p.con_cargas:
        return (0.0, 0.0), (0.0, 0.0)
    iny = _bjt_inyeccion_f(vc, vb, ve, p)
    if iny is None:
        return None
    vf, vr, if_v, ir_v, gf, gr = iny
    fc = p.Fc if p.Fc is not None else 0.5
    qje, cje = _deplexion_f(vf, p.Cje or 0.0, p.Vje or 1.0, p.Mje or 0.0, fc) if p.Cje else (0.0, 0.0)
    qjc, cjc = _deplexion_f(vr, p.Cjc or 0.0, p.Vjc or 1.0, p.Mjc or 0.0, fc) if p.Cjc else (0.0, 0.0)
    qbe = qje + (p.Tf * if_v if p.Tf is not None else 0.0)
    qbc = qjc + (p.Tr * ir_v if p.Tr is not None else 0.0)
    cbe = cje + (p.Tf * gf if p.Tf is not None else 0.0)
    cbc = cjc + (p.Tr * gr if p.Tr is not None else 0.0)
    if not all(math.isfinite(x) for x in (qbe, qbc, cbe, cbc)):
        return None
    return (qbe, qbc), (cbe, cbc)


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
    if getattr(p, "p2", None) is not None:
        from decimal import Decimal as _Dec
        from decimal import localcontext as _lc

        from academic_core.domain.circuits.mna.mosfet_nivel2 import (
            mos2_operating_point,
        )
        with _lc() as _ctx:
            _ctx.prec = 17
            _op = mos2_operating_point(
                _Dec(repr(vd)), _Dec(repr(vg)), _Dec(repr(vs)), _Dec(repr(vb)),
                p.p2, _ctx)
            if _op is None:
                return None
            return (float(_op[1]), float(_op[2]), float(_op[3]), float(_op[4]))
    """(IDM, gm, gds, gmb_num) en marco de polaridad, como `mos_operating_point`."""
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


def _mos_f(vd, vg, vs, vb, p):
    """(corrientes (ID,IG,IS,IB), jacobiano 4x4) o None si no es finito."""
    idm, gm, gds, gmb_n = _mos_punto(vd, vg, vs, vb, p)
    if not all(math.isfinite(v) for v in (idm, gm, gds, gmb_n)):
        return None
    s = _sign_mos(p.polarity)
    idc = s * idm
    d_idm_dvs = ((-gm - gds) + gmb_n) * s
    j_d = (gds, gm, s * d_idm_dvs, -gmb_n)
    return (idc, 0.0, -idc, 0.0), (j_d, (0.0,) * 4,
                                   tuple(-v for v in j_d), (0.0,) * 4)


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


# --------------------------------------------------------------- Newton -----

def _v(x, i):
    return 0.0 if i is None else x[i]


def _vcrit(vt, isat):
    arg = vt / (math.sqrt(2.0) * isat)
    return vt * math.log(arg) if arg > 0 else _INF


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
        vold = s * (_v(x, ip) - _v(x, im))
        dv = s * (_v(dx, ip) - _v(dx, im))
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


def evalua(x, dispositivos):
    """(corrientes_por_fila, bloques_jacobiano) en `x`, o None si desborda.

    `bloques`: [(filas_idx, cols_idx, matriz)] con entradas a sumar a J."""
    corrientes = {}
    bloques = []

    def suma(idx, i):
        if idx is not None:
            corrientes[idx] = corrientes.get(idx, 0.0) + i

    for d in dispositivos:
        p = d.p
        if d.tipo == "D":
            ia, ik = d.idx
            vd = _v(x, ia) - _v(x, ik)
            if p.Ikf is None and p.Isr is None and p.RevTail is None \
                    and p.kind in ("SHOCKLEY", "RECT", "LED", "SCHOTTKY"):
                e = _exp(vd / (p.n * p.Vt))
                i, g = p.Is * (e - 1.0), p.Is / (p.n * p.Vt) * e
            else:
                i, g = _diodo_f(vd, p)
            if not (math.isfinite(i) and math.isfinite(g)):
                return None
            suma(ia, i)
            suma(ik, -i)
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
            bloques.append((d.idx, d.idx, jac))
        elif d.tipo == "J":
            r = _jfet_f(*(_v(x, i) for i in d.idx), p)
            if r is None:
                return None
            cur, jac = r
            for idx, i in zip(d.idx, cur):
                suma(idx, i)
            bloques.append((d.idx, d.idx, jac))
    return corrientes, bloques


def newton(g_filas, b, dispositivos, x0=None, max_iter=100, extra=None,
           congelar=False, lu_previa=None, devolver_lu=False):
    """Resuelve ``G·x − b + dev(x) (+ extra) = 0`` en flotante.

    `extra`: callable opcional `x -> (aportes, bloques)` con la misma forma
    que `evalua` (p. ej. los sellos de condensadores en transitorio), o None.
    Con `congelar=True` el jacobiano se factoriza una sola vez (con arranque
    en caliente, p. ej. un paso de transitorio) y se refactoriza si deja de
    descender el residuo: el residuo comprobado es siempre el verdadero.
    Devuelve la lista `x`. Levanta `SinConvergencia` si no converge: quien
    llama decide si cae al motor exacto; nunca devuelve un resultado sin
    residuo comprobado.
    """
    from academic_core.domain.circuits.mna.rapido import SingularRapido, factoriza

    n = len(g_filas)
    x = [0.0] * n if x0 is None else list(x0)
    uniones = _uniones(dispositivos)

    filas_t = [tuple(fila.items()) for fila in g_filas]

    def residuo(xx):
        ev = evalua(xx, dispositivos)
        if ev is None:
            return None, None
        corrientes, bloques = ev
        f = [0.0] * n
        for i, fila in enumerate(filas_t):
            acc = -b[i]
            for j, v in fila:
                acc += v * xx[j]
            f[i] = acc
        for idx, i in corrientes.items():
            f[idx] += i
        if extra is not None:
            ap, bl = extra(xx)
            if ap is None:
                return None, None
            for idx, i in ap.items():
                f[idx] += i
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

    f, bloques = residuo(x)
    if f is None:
        raise SinConvergencia("evaluación inicial no finita")
    nf = norma(f)
    lu_fija = lu_previa if congelar else None
    refactor = 0
    desde_factor = 0
    iteraciones = 0
    gmax = max((abs(v) for fila in g_filas for v in fila.values()), default=0.0)
    bmax = max((abs(v) for v in b), default=0.0)
    for _it in range(max_iter):
        iteraciones = _it + 1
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
        aceptado = False
        for _bt in range(30):
            xn = [xi + paso * di for xi, di in zip(x, dx)]
            if not all(math.isfinite(v) for v in xn):
                paso *= 0.5
                continue
            fn, bln = residuo(xn)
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
        delta = max((abs(paso * di) for di in dx), default=0.0)
        escala = max(1.0, max((abs(v) for v in xn), default=0.0))
        x, f, bloques = xn, fn, bln
        nf = nn
        desde_factor += 1
        # residuo relativo a la escala de filas (con gc=2C/h grande, un
        # residuo absoluto de 1e-8 sería pedir más que el propio flotante)
        if delta <= 1e-7 * escala and nf <= 1e-8 * max(1.0, gmax * escala + bmax):
            return (x, lu_fija, iteraciones) if devolver_lu else x
        if congelar and lu_fija is not None and desde_factor >= 15:
            lu_fija = None
            desde_factor = 0
    raise SinConvergencia(f"sin convergencia en {max_iter} iteraciones (residuo {nf:.3g})")