# SPDX-License-Identifier: MIT
"""MOSFET Level 2 (ngspice MOS2) DC operating point in Decimal.

Subset port of ngspice's mos2load.c DC core: Grove-Frohman vdsat, Baum
velocity saturation (quartic), field-dependent mobility (UEXP/UCRIT),
narrow-factor eta, short-channel gamma variations (XJ) and substrate
doping channel-length modulation (XD from NSUB). The substrate junction
diodes (IS/JS) live in mosfet.py (added to the terminal currents, not
here). Fast surface states (NFS) shift von and open the subthreshold
branch (both are in this port). Outside the subset (refused at
extraction): Meyer capacitances (the MOS transient here is static, as
for Level 1). Temperature scaling matches the rest of the engine (parameters
already at the simulation temperature).

Returns the same tuple as `mosfet.mos_operating_point`:
(region, IDM, gm, gds, gmb_num, Vth, Vov), polarity-normalised, with
dID/dVB = -gmb_num.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation, Overflow

from academic_core.domain.circuits.math.trig import decimal_atan, decimal_cos
from academic_core.domain.circuits.mna.mosfet import (
    REGION_CUTOFF,
    REGION_SATURATION,
    REGION_TRIODE,
    REGION_WEAK,
    _sign,
)

_EPS0 = Decimal("8.854214871e-12")
_EPSSIL = Decimal("11.7") * _EPS0
_PI = Decimal("3.14159265358979323846264338327950288419716939937510")
_SIG1 = (Decimal(1), Decimal(-1), Decimal(1), Decimal(-1))
_SIG2 = (Decimal(1), Decimal(1), Decimal(-1), Decimal(-1))
_ZERO = Decimal(0)
_ONE = Decimal(1)


def _sqrt(x, ctx):
    return ctx.sqrt(x) if x > 0 else _ZERO


def mos2_operating_point(vd, vg, vs, vb, p, ctx, trace=None):
    try:
        out = _mos2(vd, vg, vs, vb, p, ctx)
        return None if out is None else out[:7]
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None


def _mos2(vd, vg, vs, vb, p, ctx):
    s = _sign(p.polarity)
    vds0 = ctx.multiply(s, ctx.subtract(vd, vs))
    if vds0 < 0:
        inv = _mos2(vs, vg, vd, vb, p, ctx)
        if inv is None:
            return None
        region, idm_i, gm_i, gds_i, gmb_i, vth_i, vov_i, vdsat_i, von_i = inv
        return (region, ctx.minus(idm_i), ctx.minus(gm_i),
                ctx.subtract(ctx.add(gm_i, gds_i), gmb_i), ctx.minus(gmb_i),
                vth_i, vov_i, vdsat_i, von_i)
    lvgs = ctx.multiply(s, ctx.subtract(vg, vs))
    lvds = vds0
    lvbs = ctx.multiply(s, ctx.subtract(vb, vs))
    phi = p.Phi
    phi_min_vbs = ctx.subtract(phi, lvbs)
    if phi_min_vbs <= 0 and lvbs <= 0:
        return None
    # sarg1 and derivatives wrt lvbs (C lines 560-575)
    if lvbs <= 0:
        sarg1 = _sqrt(phi_min_vbs, ctx)
        if sarg1 == 0:
            return None
        dsrgdb = ctx.divide(Decimal("-0.5"), sarg1)
        d2sdb2 = ctx.divide(ctx.multiply(Decimal("0.5"), dsrgdb), phi_min_vbs)
    else:
        sphi = _sqrt(phi, ctx)
        sarg1 = ctx.divide(sphi, ctx.add(_ONE, ctx.divide(
            ctx.multiply(Decimal("0.5"), lvbs), phi)))
        tmp = ctx.divide(sarg1, ctx.multiply(phi, sphi))
        dsrgdb = ctx.minus(ctx.multiply(Decimal("0.5"), ctx.multiply(sarg1, tmp)))
        d2sdb2 = ctx.minus(ctx.multiply(dsrgdb, tmp))
    # barg and derivatives wrt lvbs
    if ctx.subtract(lvbs, lvds) <= 0:
        barg = _sqrt(ctx.add(phi_min_vbs, lvds), ctx)
        if barg == 0:
            return None
        dbrgdb = ctx.divide(Decimal("-0.5"), barg)
        d2bdb2 = ctx.divide(ctx.multiply(Decimal("0.5"), dbrgdb),
                            ctx.add(phi_min_vbs, lvds))
    else:
        sphi = _sqrt(phi, ctx)
        sphi3 = ctx.multiply(phi, sphi)
        barg = ctx.divide(sphi, ctx.add(_ONE, ctx.divide(
            ctx.multiply(Decimal("0.5"), ctx.subtract(lvbs, lvds)), phi)))
        tmp = ctx.divide(barg, sphi3)
        dbrgdb = ctx.minus(ctx.multiply(Decimal("0.5"), ctx.multiply(barg, tmp)))
        d2bdb2 = ctx.minus(ctx.multiply(dbrgdb, tmp))
    # narrow factor eta, vbin, gamma variations (C lines 601-665)
    cox = ctx.divide(ctx.multiply(Decimal("3.9"), _EPS0), p.Tox)
    if p.Delta:
        factor = ctx.divide(
            ctx.multiply(ctx.multiply(Decimal("0.125"), p.Delta),
                         ctx.multiply(Decimal(2), ctx.multiply(_PI, _EPSSIL))),
            ctx.multiply(ctx.multiply(cox, p.Le), p.W))
    else:
        factor = _ZERO
    eta = ctx.add(_ONE, factor)
    vbi = ctx.subtract(p.Vto, ctx.multiply(p.Gamma, _sqrt(phi, ctx)))
    vbin = ctx.add(vbi, ctx.multiply(factor, phi_min_vbs))
    xd = p.Xd if p.Xd is not None else _ZERO
    dgdvbs = dgdvds = dgddb2 = _ZERO
    args = argd = argxs = argxd = None
    if p.Gamma > 0 or p.Xd is not None:
        xwd = ctx.multiply(xd, barg)
        xws = ctx.multiply(xd, sarg1)
        argss = argsd = _ZERO
        dbargs = dbargd = _ZERO
        if p.Xj and p.Xj > 0:
            tmp = ctx.divide(Decimal(2), p.Xj)
            argxs = ctx.add(_ONE, ctx.multiply(xws, tmp))
            argxd = ctx.add(_ONE, ctx.multiply(xwd, tmp))
            args = _sqrt(argxs, ctx)
            argd = _sqrt(argxd, ctx)
            tmp2 = ctx.divide(ctx.multiply(Decimal("0.5"), p.Xj), p.Le)
            argss = ctx.multiply(tmp2, ctx.subtract(args, _ONE))
            argsd = ctx.multiply(tmp2, ctx.subtract(argd, _ONE))
        gamasd = ctx.multiply(p.Gamma, ctx.subtract(ctx.subtract(_ONE, argss), argsd))
        dbxwd = ctx.multiply(xd, dbrgdb)
        dbxws = ctx.multiply(xd, dsrgdb)
        if p.Xj and p.Xj > 0:
            tmp = ctx.divide(Decimal("0.5"), p.Le)
            dbargs = ctx.divide(ctx.multiply(tmp, dbxws), args)
            dbargd = ctx.divide(ctx.multiply(tmp, dbxwd), argd)
            dasdb2 = ctx.minus(ctx.divide(
                ctx.multiply(xd, ctx.add(d2sdb2, ctx.divide(
                    ctx.multiply(ctx.multiply(dsrgdb, dsrgdb), xd),
                    ctx.multiply(p.Xj, argxs)))),
                ctx.multiply(p.Le, args)))
            daddb2 = ctx.minus(ctx.divide(
                ctx.multiply(xd, ctx.add(d2bdb2, ctx.divide(
                    ctx.multiply(ctx.multiply(dbrgdb, dbrgdb), xd),
                    ctx.multiply(p.Xj, argxd)))),
                ctx.multiply(p.Le, argd)))
            dgddb2 = ctx.minus(ctx.multiply(Decimal("0.5"), ctx.multiply(
                p.Gamma, ctx.add(dasdb2, daddb2))))
            ddxwd = ctx.minus(dbxwd)
            dgdvds = ctx.minus(ctx.divide(
                ctx.multiply(ctx.multiply(p.Gamma, Decimal("0.5")), ddxwd),
                ctx.multiply(p.Le, argd)))
        dgdvbs = ctx.minus(ctx.multiply(p.Gamma, ctx.add(dbargs, dbargd)))
    else:
        gamasd = p.Gamma
    von = ctx.add(vbin, ctx.multiply(gamasd, sarg1))
    vth = von
    vov = ctx.subtract(lvgs, von)
    # fast surface states (C line663): von += Vt*xn, slope argg = 1/(Vt*xn)
    xn = _ONE
    argg = _ZERO
    dxndvb = dxndvd = dodvds = _ZERO
    if p.Nfs != 0 and cox != 0:
        _cfs = ctx.multiply(Decimal("1.602176634e-19"), p.Nfs)
        _cdonco = ctx.add(ctx.minus(ctx.add(
            ctx.multiply(gamasd, dsrgdb),
            ctx.multiply(dgdvbs, sarg1))), factor)
        _unscaled = ctx.multiply(cox, ctx.multiply(p.Le, p.W))
        xn = ctx.add(_ONE, ctx.add(ctx.multiply(
            ctx.divide(_cfs, _unscaled), ctx.multiply(p.W, p.Le)), _cdonco))
        _tmpv = ctx.multiply(p.Vtsub, xn)
        von = ctx.add(von, _tmpv)
        argg = ctx.divide(_ONE, _tmpv)
        vov = ctx.subtract(lvgs, von)
    if lvgs <= vbin and p.Nfs == 0:
        return (REGION_CUTOFF, _ZERO, _ZERO, _ZERO, _ZERO, vth, vov, _ZERO, von)
    sarg3 = ctx.multiply(ctx.multiply(sarg1, sarg1), sarg1)
    body = ctx.subtract(ctx.multiply(ctx.multiply(barg, barg), barg), sarg3)
    gdbdv = ctx.multiply(Decimal(2), ctx.multiply(gamasd, ctx.subtract(
        ctx.multiply(ctx.multiply(barg, barg), dbrgdb),
        ctx.multiply(ctx.multiply(sarg1, sarg1), dsrgdb))))
    dodvbs = ctx.subtract(ctx.add(ctx.multiply(dgdvbs, sarg1),
                                  ctx.multiply(gamasd, dsrgdb)), factor)
    if p.Nfs != 0 and cox != 0:
        dxndvb = ctx.add(ctx.add(
            ctx.multiply(Decimal(2), ctx.multiply(dgdvbs, dsrgdb)),
            ctx.multiply(gamasd, d2sdb2)),
            ctx.multiply(dgddb2, sarg1))
        dodvbs = ctx.add(dodvbs, ctx.multiply(p.Vtsub, dxndvb))
        dxndvd = ctx.multiply(dgdvds, dsrgdb)
        dodvds = ctx.add(ctx.multiply(dgdvds, sarg1),
                         ctx.multiply(p.Vtsub, dxndvd))
    # effective mobility (C line400): ueff enters only through Baum xv and
    # ufact multiplies beta; U0 here is the surface mobility in cm^2/(V s)
    ufact = _ONE
    dudvgs = dudvds = dudvbs = _ZERO
    ueff = ctx.multiply(p.U0, Decimal("1e-4"))
    vgst = ctx.subtract(lvgs, von)
    if p.Uexp and p.Uexp != 0 and cox != 0:
        tmp_crit = ctx.divide(ctx.multiply(p.Ucrit, _EPSSIL), cox)
        if vgst > tmp_crit and vgst != 0:
            ufact = ctx.exp(ctx.multiply(p.Uexp, ctx.ln(ctx.divide(tmp_crit, vgst))))
            ueff = ctx.multiply(ueff, ufact)
            dudvgs = ctx.minus(ctx.divide(ctx.multiply(ufact, p.Uexp), vgst))
            dudvbs = ctx.divide(ctx.multiply(ctx.multiply(p.Uexp, ufact), dodvbs), vgst)
    # Grove-Frohman vdsat (C line500)
    vgsx = lvgs
    if p.Nfs != 0:
        vgsx = von if von > lvgs else lvgs  # C: MAX(lvgs, von) con NFS
    gammad = ctx.divide(gamasd, eta)
    _clamped = False
    if gammad > 0:
        gammd2 = ctx.multiply(gammad, gammad)
        argv = ctx.add(ctx.divide(ctx.subtract(vgsx, vbin), eta), phi_min_vbs)
        if argv <= 0:
            vdsat = dsdvgs = dsdvbs = _ZERO
        else:
            arg1 = _sqrt(ctx.add(_ONE, ctx.divide(ctx.multiply(Decimal(4), argv), gammd2)), ctx)
            vdsat = ctx.add(ctx.divide(ctx.subtract(vgsx, vbin), eta),
                            ctx.divide(ctx.multiply(gammd2, ctx.subtract(_ONE, arg1)), Decimal(2)))
            _clamped = vdsat < 0
            if _clamped:
                vdsat = _ZERO
            dsdvgs = ctx.divide(ctx.subtract(_ONE, ctx.divide(_ONE, arg1)), eta)
            dsdvbs = ctx.add(
                ctx.divide(ctx.multiply(ctx.add(
                    ctx.multiply(gammad, ctx.subtract(_ONE, arg1)),
                    ctx.divide(ctx.multiply(Decimal(2), argv),
                               ctx.multiply(gammad, arg1))), dgdvbs), eta),
                ctx.add(ctx.divide(_ONE, arg1), ctx.multiply(factor, dsdvgs)))
    else:
        vdsat = ctx.divide(ctx.subtract(vgsx, vbin), eta)
        _clamped = vdsat < 0
        if _clamped:
            vdsat = _ZERO
        dsdvgs, dsdvbs = _ONE, _ZERO
    if p.Vmax and p.Vmax > 0:
        vb_ = _vdsat_baum(vgsx, vbin, phi_min_vbs, gammad, sarg3, p, ueff, eta, ctx)
        if vb_ is not None:
            vdsat = vb_
            _clamped = False
    if _clamped:
        # derivadas coherentes con el clamp (ID=0 en la region): ngspice
        # deja dsdvgs sin anular tras MAX(vdsat,0) (su gm sale negativo
        # ahi; su Newton lo tolera por tolerancia de actualizacion, el
        # nuestro exige descenso de residuo: se anula como en argv<=0)
        dsdvgs = dsdvbs = _ZERO
    # channel-length modulation (C lines 827-900)
    xlamda = p.Lambda
    dldvgs = dldvds = dldvbs = _ZERO
    bodys = body
    gdbdvs = gdbdv
    bsarg = barg
    if lvds != 0:
        gammad2 = gamasd
        if ctx.subtract(lvbs, vdsat) <= 0:
            bsarg = _sqrt(ctx.add(vdsat, phi_min_vbs), ctx)
            dbsrdb = ctx.divide(Decimal("-0.5"), bsarg) if bsarg != 0 else _ZERO
        else:
            sphi = _sqrt(phi, ctx)
            sphi3 = ctx.multiply(phi, sphi)
            bsarg = ctx.divide(sphi, ctx.add(_ONE, ctx.divide(
                ctx.multiply(Decimal("0.5"), ctx.subtract(lvbs, vdsat)), phi)))
            dbsrdb = ctx.minus(ctx.divide(ctx.multiply(Decimal("0.5"),
                                       ctx.multiply(bsarg, bsarg)), sphi3))
        bodys = ctx.subtract(ctx.multiply(ctx.multiply(bsarg, bsarg), bsarg), sarg3)
        gdbdvs = ctx.multiply(Decimal(2), ctx.multiply(gammad2, ctx.subtract(
            ctx.multiply(ctx.multiply(bsarg, bsarg), dbsrdb),
            ctx.multiply(ctx.multiply(sarg1, sarg1), dsrgdb))))
        if p.Xd is not None:
            if not (p.Vmax and p.Vmax > 0):
                if p.Lambda == 0:
                    argv = ctx.divide(ctx.subtract(lvds, vdsat), Decimal(4))
                    sargv = _sqrt(ctx.add(_ONE, ctx.multiply(argv, argv)), ctx)
                    arg1 = _sqrt(ctx.add(argv, sargv), ctx)
                    xlfact = ctx.divide(xd, ctx.multiply(p.Le, lvds))
                    xlamda = ctx.multiply(xlfact, arg1)
                    dldsat = ctx.divide(ctx.multiply(lvds, xlamda),
                                        ctx.multiply(Decimal(8), sargv))
                else:
                    dldsat = _ZERO
            else:
                # Baum xlamda branch (C lines 852-875): recomputes dsdvgs/dsdvbs
                argv = ctx.subtract(ctx.divide(ctx.subtract(vgsx, vbin), eta), vdsat)
                # channel charge coefficient: sqrt(ueff * something) -- see _baum_xlamda_ctx
                xlamda, dldsat, dsdvgs, dsdvbs = _baum_xlamda(
                    p, ueff, lvds, vdsat, argv, gammad2, bsarg, sarg1, sarg3,
                    dbsrdb, dsrgdb, gdbdvs, dgdvbs, bodys, factor, eta, ctx)
            dldvgs = ctx.multiply(dldsat, dsdvgs)
            dldvds = ctx.add(ctx.minus(xlamda), dldsat)
            dldvbs = ctx.multiply(dldsat, dsdvbs)
    # punch-through limit (C lines 895-915)
    sbiarg = _sqrt(phi, ctx)
    xwb = ctx.multiply(xd, sbiarg)
    xld = ctx.subtract(p.Le, xwb)
    clfact = ctx.subtract(_ONE, ctx.multiply(xlamda, lvds))
    dldvds = ctx.add(ctx.minus(xlamda), dldvds)
    xleff = ctx.multiply(p.Le, clfact)
    deltal = ctx.multiply(ctx.multiply(xlamda, lvds), p.Le)
    if p.Xd is None:
        xwb = Decimal("0.25e-6")
    if xleff < xwb:
        xleff = ctx.divide(xwb, ctx.add(_ONE, ctx.divide(ctx.subtract(deltal, xld), xwb)))
        clfact = ctx.divide(xleff, p.Le)
        dfact = ctx.divide(ctx.multiply(xleff, xleff), ctx.multiply(xwb, xwb))
        dldvgs = ctx.multiply(dldvgs, dfact)
        dldvds = ctx.multiply(dldvds, dfact)
        dldvbs = ctx.multiply(dldvbs, dfact)
    if clfact == 0:
        return None
    beta = ctx.divide(ctx.multiply(p.Kp, p.W), p.Le)
    beta1 = ctx.divide(ctx.multiply(beta, ufact), clfact)
    gammad = gamasd
    # regions (C line900+)
    if lvds <= Decimal("1e-10"):
        if lvgs <= von:
            if p.Nfs != 0:
                _earg = ctx.multiply(argg, ctx.subtract(lvgs, von))
                if _earg < -700:
                    _earg = Decimal(-700)
                gds0 = ctx.multiply(beta1, ctx.multiply(
                    ctx.subtract(ctx.subtract(von, vbin),
                                 ctx.multiply(gammad, sarg1)),
                    ctx.exp(_earg)))
                return (REGION_WEAK, _ZERO, _ZERO, gds0, _ZERO, vth, vov, vdsat, von)
            return (REGION_CUTOFF, _ZERO, _ZERO, _ZERO, _ZERO, vth, vov, _ZERO, von)
        gds0 = ctx.multiply(beta1, ctx.subtract(ctx.subtract(lvgs, vbin),
                                                ctx.multiply(gammad, sarg1)))
        return (REGION_TRIODE, _ZERO, _ZERO, gds0, _ZERO, vth, vov, vdsat, von)
    if p.Nfs != 0 and lvgs <= von:
        # subumbral (C line936): corriente de canal exponencial en lvgs-von
        if vdsat <= 0:
            return (REGION_WEAK, _ZERO, _ZERO, _ZERO, _ZERO, vth, vov, vdsat, von)
        vdson = lvds if lvds < vdsat else vdsat
        if lvds > vdsat:
            _barg, _dbrgdb, _body, _gdbdv = bsarg, dbsrdb, bodys, gdbdvs
        else:
            _barg, _dbrgdb, _body, _gdbdv = barg, dbrgdb, body, gdbdv
        _eta2 = ctx.divide(ctx.multiply(eta, vdson), Decimal(2))
        cdson = ctx.multiply(beta1, ctx.subtract(
            ctx.multiply(ctx.subtract(ctx.subtract(von, vbin), _eta2), vdson),
            ctx.divide(ctx.multiply(gammad, _body), Decimal("1.5"))))
        didvds = ctx.multiply(beta1, ctx.subtract(
            ctx.subtract(ctx.subtract(von, vbin),
                         ctx.multiply(eta, vdson)),
            ctx.multiply(gammad, _barg)))
        gdson = ctx.subtract(
            ctx.minus(ctx.divide(ctx.multiply(cdson, dldvds), clfact)),
            ctx.divide(ctx.multiply(ctx.multiply(beta1, dgdvds), _body),
                       Decimal("1.5")))
        if lvds < vdsat:
            gdson = ctx.add(gdson, didvds)
        _gb1 = ctx.add(ctx.multiply(dodvbs, vdson),
                       ctx.multiply(factor, vdson))
        _gb1 = ctx.subtract(_gb1, ctx.divide(
            ctx.multiply(dgdvbs, _body), Decimal("1.5")))
        _gb1 = ctx.subtract(_gb1, _gdbdv)
        gbson = ctx.add(
            ctx.minus(ctx.divide(ctx.multiply(cdson, dldvbs), clfact)),
            ctx.multiply(beta1, _gb1))
        if lvds > vdsat:
            gbson = ctx.add(gbson, ctx.multiply(didvds, dsdvbs))
        _earg = ctx.multiply(argg, ctx.subtract(lvgs, von))
        if _earg < -700:
            _earg = Decimal(-700)
        expg = ctx.exp(_earg)
        cdrain = ctx.multiply(cdson, expg)
        gmw = ctx.multiply(cdrain, argg)
        gm = gmw
        if lvds > vdsat:
            gm = ctx.add(gm, ctx.multiply(ctx.multiply(didvds, dsdvgs), expg))
        _tmp = ctx.divide(ctx.multiply(gmw, ctx.subtract(lvgs, von)), xn)
        gds = ctx.subtract(ctx.subtract(ctx.multiply(gdson, expg),
                                        ctx.multiply(gm, dodvds)),
                           ctx.multiply(_tmp, dxndvd))
        gmbs = ctx.subtract(ctx.subtract(ctx.multiply(gbson, expg),
                                         ctx.multiply(gm, dodvbs)),
                            ctx.multiply(_tmp, dxndvb))
        vals = (cdrain, gm, gds, gmbs, vth, vov)
        if not all(v.is_finite() for v in vals):
            return None
        return (REGION_WEAK, cdrain, gm, gds, ctx.minus(gmbs), vth, vov, vdsat, von)
    if lvds <= vdsat:
        region = REGION_TRIODE
        core = ctx.subtract(
            ctx.multiply(ctx.subtract(ctx.subtract(lvgs, vbin),
                                      ctx.divide(ctx.multiply(eta, lvds), Decimal(2))), lvds),
            ctx.divide(ctx.multiply(gammad, body), Decimal("1.5")))
        cdrain = ctx.multiply(beta1, core)
        gm = ctx.add(ctx.multiply(cdrain, ctx.subtract(
            ctx.divide(dudvgs, ufact), ctx.divide(dldvgs, clfact))),
            ctx.multiply(beta1, lvds))
        gds = ctx.add(ctx.multiply(cdrain, ctx.subtract(
            ctx.divide(dudvds, ufact), ctx.divide(dldvds, clfact))),
            ctx.multiply(beta1, ctx.subtract(ctx.subtract(
                ctx.subtract(lvgs, vbin), ctx.multiply(eta, lvds)),
                ctx.multiply(gammad, barg))))
        gmbs = ctx.subtract(ctx.multiply(cdrain, ctx.subtract(
            ctx.divide(dudvbs, ufact), ctx.divide(dldvbs, clfact))),
            ctx.multiply(beta1, ctx.add(ctx.add(gdbdv, ctx.divide(
                ctx.multiply(dgdvbs, body), Decimal("1.5"))),
                ctx.minus(ctx.multiply(factor, lvds)))))
    else:
        region = REGION_SATURATION
        cdrain = ctx.multiply(beta1, ctx.subtract(
            ctx.multiply(ctx.subtract(ctx.subtract(lvgs, vbin),
                                      ctx.divide(ctx.multiply(eta, vdsat), Decimal(2))), vdsat),
            ctx.divide(ctx.multiply(gammad, bodys), Decimal("1.5"))))
        gm = ctx.add(ctx.add(ctx.multiply(cdrain, ctx.subtract(
            ctx.divide(dudvgs, ufact), ctx.divide(dldvgs, clfact))),
            ctx.multiply(beta1, vdsat)),
            ctx.multiply(beta1, ctx.multiply(
                ctx.subtract(ctx.subtract(ctx.subtract(lvgs, vbin),
                                          ctx.multiply(eta, vdsat)),
                             ctx.multiply(gammad, bsarg)), dsdvgs)))
        gds = ctx.subtract(ctx.minus(ctx.divide(ctx.multiply(cdrain, dldvds), clfact)),
                           ctx.divide(ctx.multiply(ctx.multiply(beta1, dgdvds), bodys),
                                      Decimal("1.5")))
        gmbs = ctx.add(ctx.subtract(ctx.multiply(cdrain, ctx.subtract(
            ctx.divide(dudvbs, ufact), ctx.divide(dldvbs, clfact))),
            ctx.multiply(beta1, ctx.add(ctx.add(gdbdvs, ctx.divide(
                ctx.multiply(dgdvbs, bodys), Decimal("1.5"))),
                ctx.minus(ctx.multiply(factor, vdsat))))),
            ctx.multiply(beta1, ctx.multiply(
                ctx.subtract(ctx.subtract(ctx.subtract(lvgs, vbin),
                                          ctx.multiply(eta, vdsat)),
                             ctx.multiply(gammad, bsarg)), dsdvbs)))
    vals = (cdrain, gm, gds, gmbs, vth, vov)
    if not all(v.is_finite() for v in vals):
        return None
    # el tuple compartido lleva gmb_num = dIDM/dVSB (marco VSB, como L1:
    # dID/dVB = -gmb_num); el gmbs de arriba es dIDM/dLVBS (marco de C,
    # LVBS = -VSB), asi que se devuelve negado (verificado por FD)
    return (region, cdrain, gm, gds, ctx.minus(gmbs), vth, vov, vdsat, von)


def _baum_xlamda(p, ueff, lvds, vdsat, argv, gammad, bsarg, sarg1, sarg3,
                 dbsrdb, dsrgdb, gdbdvs, dgdvbs, bodys, factor, eta, ctx):
    """Baum-branch channel-length modulation (C lines 852-875).

    Returns (xlamda, dldsat, dsdvgs, dsdvbs). The channel charge in C is
    `model->MOS2channelCharge` (set in mos2temp from NSUB: eps/q-ish);
    here it is passed through p with the default of mos2temp (see extract)."""
    xdv = ctx.divide(p.Xd, _sqrt(p.Neff, ctx))
    xlv = ctx.divide(ctx.multiply(p.Vmax, xdv), ctx.multiply(Decimal(2), ueff))
    vqchan = ctx.subtract(argv, ctx.multiply(gammad, bsarg))
    dqdsat = ctx.add(ctx.minus(_ONE), ctx.multiply(gammad, dbsrdb))
    vl = ctx.multiply(p.Vmax, p.Le)
    dfunds = ctx.subtract(ctx.multiply(vl, dqdsat), ctx.multiply(ueff, vqchan))
    dfundg = ctx.divide(ctx.subtract(vl, ctx.multiply(ueff, vdsat)), eta)
    dfundb = ctx.add(ctx.minus(ctx.multiply(vl, ctx.add(
        ctx.add(_ONE, dqdsat), ctx.minus(ctx.divide(factor, eta))))),
        ctx.divide(ctx.multiply(ueff, ctx.subtract(gdbdvs, ctx.divide(
            ctx.multiply(dgdvbs, bodys), Decimal("1.5")))), eta))
    if dfunds == 0:
        return p.Lambda, _ZERO, _ZERO, _ZERO
    dsdvgs = ctx.minus(ctx.divide(dfundg, dfunds))
    dsdvbs = ctx.minus(ctx.divide(dfundb, dfunds))
    argv2 = ctx.subtract(lvds, vdsat)
    if argv2 < 0:
        argv2 = _ZERO
    xls = _sqrt(ctx.add(ctx.multiply(xlv, xlv), argv2), ctx)
    dldsat = ctx.divide(xdv, ctx.multiply(Decimal(2), xls))
    xlfact = ctx.divide(xdv, ctx.multiply(p.Le, lvds)) if lvds != 0 else _ZERO
    xlamda = ctx.multiply(xlfact, ctx.subtract(xls, xlv))
    dldsat = ctx.divide(dldsat, p.Le)
    return xlamda, dldsat, dsdvgs, dsdvbs


def _vdsat_baum(vgsx, vbin, phi_min_vbs, gammad, sarg3, p, ueff, eta, ctx):
    """Baum velocity-saturation vdsat via the quartic of mos2load.c:760-825."""
    gammd2 = ctx.multiply(gammad, gammad)
    v1 = ctx.add(ctx.divide(ctx.subtract(vgsx, vbin), eta), phi_min_vbs)
    v2 = phi_min_vbs
    xv = ctx.divide(ctx.multiply(p.Vmax, p.Le), ueff)
    a1 = ctx.divide(gammad, Decimal("0.75"))
    b1 = ctx.minus(ctx.multiply(Decimal(2), ctx.add(v1, xv)))
    c1 = ctx.minus(ctx.multiply(Decimal(2), ctx.multiply(gammad, xv)))
    d1 = ctx.subtract(ctx.subtract(ctx.multiply(Decimal(2), ctx.multiply(v1, ctx.add(v2, xv))),
                                   ctx.multiply(v2, v2)),
                      ctx.divide(ctx.multiply(Decimal(4), ctx.multiply(gammad, sarg3)),
                                 Decimal(3)))
    a = ctx.minus(b1)
    b = ctx.subtract(ctx.multiply(a1, c1), ctx.multiply(Decimal(4), d1))
    c = ctx.subtract(ctx.minus(ctx.multiply(d1, ctx.subtract(
        ctx.multiply(a1, a1), ctx.multiply(Decimal(4), b1)))),
        ctx.multiply(c1, c1))
    r = ctx.add(ctx.minus(ctx.divide(ctx.multiply(a, a), Decimal(3))), b)
    s = ctx.add(ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), a), ctx.multiply(a, a)), Decimal(27)),
                ctx.minus(ctx.divide(ctx.multiply(a, b), Decimal(3))))
    s = ctx.add(s, c)
    r3 = ctx.multiply(ctx.multiply(r, r), r)
    s2 = ctx.multiply(s, s)
    pv = ctx.add(ctx.divide(s2, Decimal(4)), ctx.divide(r3, Decimal(27)))
    p0 = pv.copy_abs()
    p2 = _sqrt(p0, ctx)
    if pv < 0:
        ro = _sqrt(ctx.add(ctx.divide(s2, Decimal(4)), p0), ctx)
        ro = ctx.exp(ctx.divide(ctx.ln(ro), Decimal(3))) if ro > 0 else _ZERO
        fi = decimal_atan(ctx.divide(ctx.minus(ctx.multiply(Decimal(2), p2)), s), ctx) if s != 0 else _ZERO
        y3 = ctx.subtract(ctx.multiply(Decimal(2), ctx.multiply(ro, decimal_cos(ctx.divide(fi, Decimal(3)), ctx))),
                          ctx.divide(a, Decimal(3)))
    else:
        p3v = ctx.add(ctx.minus(ctx.divide(s, Decimal(2))), p2)
        p3 = ctx.exp(ctx.divide(ctx.ln(p3v.copy_abs()), Decimal(3))) if p3v != 0 else _ZERO
        p4v = ctx.add(ctx.minus(ctx.divide(s, Decimal(2))), ctx.minus(p2))
        p4 = ctx.exp(ctx.divide(ctx.ln(p4v.copy_abs()), Decimal(3))) if p4v != 0 else _ZERO
        y3 = ctx.subtract(ctx.add(p3, p4), ctx.divide(a, Decimal(3)))
    # C: a3 = sqrt(a1*a1/4 - b1 + y3); b3 = sqrt(y3*y3/4 - d1)
    a3 = _sqrt(ctx.add(ctx.subtract(ctx.divide(ctx.multiply(a1, a1), Decimal(4)), b1), y3), ctx)
    b3 = _sqrt(ctx.subtract(ctx.divide(ctx.multiply(y3, y3), Decimal(4)), d1), ctx)
    xvalid = None
    for i in range(4):
        a4 = ctx.add(ctx.divide(a1, Decimal(2)), ctx.multiply(_SIG1[i], a3))
        b4 = ctx.add(ctx.divide(y3, Decimal(2)), ctx.multiply(_SIG2[i], b3))
        delta4 = ctx.subtract(ctx.divide(ctx.multiply(a4, a4), Decimal(4)), b4)
        if delta4 < 0:
            continue
        tmp = _sqrt(delta4, ctx)
        for cand in (ctx.add(ctx.minus(ctx.divide(a4, Decimal(2))), tmp),
                     ctx.subtract(ctx.minus(ctx.divide(a4, Decimal(2))), tmp)):
            if cand <= 0:
                continue
            poly = ctx.add(ctx.add(ctx.multiply(ctx.multiply(cand, cand),
                                                  ctx.multiply(cand, cand)),
                                   ctx.multiply(a1, ctx.multiply(ctx.multiply(cand, cand), cand))),
                           ctx.add(ctx.multiply(b1, ctx.multiply(cand, cand)),
                                   ctx.add(ctx.multiply(c1, cand), d1)))
            if poly.copy_abs() > Decimal("1e-6"):
                continue
            if xvalid is None or cand < xvalid:
                xvalid = cand
    if xvalid is None:
        return None
    vdsat = ctx.subtract(ctx.multiply(xvalid, xvalid), phi_min_vbs)
    return vdsat if vdsat > 0 else _ZERO

# ------------------------------------------------- cargas MOS2 (Meyer) -----
# Puerto de DEVqmeyer (devsup.c) + capacidades de solape, y cargas de
# deplexion de las uniones B-D/B-S (mos2load.c line1043): devuelven las
# capacidades totales en el punto dado, en marco normalizado por polaridad
# (vgs/vgd/vgb con el signo de s). Las usa el transitorio (mna/transient).

def _qmeyer(vgs, vgd, von, vdsat, phi, cox_t, ctx):
    """(capgs, capgd, capgb) totales de Meyer (sin solapes), como devsup.c."""
    vdst = vdsat if vdsat > Decimal("0.025") else Decimal("0.025")
    vgst = ctx.subtract(vgs, von)
    if vgst <= ctx.minus(phi):
        return (_ZERO, _ZERO, ctx.divide(cox_t, Decimal(2)))
    if vgst <= ctx.minus(ctx.divide(phi, Decimal(2))):
        return (_ZERO, _ZERO,
                ctx.divide(ctx.minus(ctx.multiply(vgst, cox_t)),
                           ctx.multiply(Decimal(2), phi)))
    if vgst <= 0:
        capgb = ctx.divide(ctx.minus(ctx.multiply(vgst, cox_t)),
                           ctx.multiply(Decimal(2), phi))
        capgs = ctx.add(ctx.divide(ctx.multiply(vgst, cox_t),
                                   ctx.multiply(Decimal("1.5"), phi)),
                        ctx.divide(cox_t, Decimal(3)))
        vds = ctx.subtract(vgs, vgd)
        if vds >= vdst:
            return (capgs, _ZERO, capgb)
        vddif = ctx.subtract(ctx.multiply(Decimal(2), vdst), vds)
        vddif1 = ctx.subtract(vdst, vds)
        vddif2 = ctx.multiply(vddif, vddif)
        capgd = ctx.multiply(capgs, ctx.subtract(
            _ONE, ctx.divide(ctx.multiply(vdst, vdst), vddif2)))
        capgs = ctx.multiply(capgs, ctx.subtract(
            _ONE, ctx.divide(ctx.multiply(vddif1, vddif1), vddif2)))
        return (capgs, capgd, capgb)
    vds = ctx.subtract(vgs, vgd)
    if vdst <= vds:
        return (ctx.divide(cox_t, Decimal(3)), _ZERO, _ZERO)
    vddif = ctx.subtract(ctx.multiply(Decimal(2), vdst), vds)
    vddif1 = ctx.subtract(vdst, vds)
    vddif2 = ctx.multiply(vddif, vddif)
    capgd = ctx.divide(ctx.multiply(cox_t, ctx.subtract(
        _ONE, ctx.divide(ctx.multiply(vdst, vdst), vddif2))), Decimal(3))
    capgs = ctx.divide(ctx.multiply(cox_t, ctx.subtract(
        _ONE, ctx.divide(ctx.multiply(vddif1, vddif1), vddif2))), Decimal(3))
    return (capgs, capgd, _ZERO)


def mos2_meyer_caps(vd, vg, vs, vb, p, ctx):
    """(capgs, capgd, capgb) de Meyer (F, sin solapes) en el punto dado, o
    None si no finito. Marco normalizado por polaridad. Los solapes
    (Cgso·W, Cgdo·W, Cgbo·Le) se suman en el transitorio, donde la
    capacidad efectiva de ngspice es C(x)+C(previo)+solape."""
    try:
        s = _sign(p.polarity)
        vds0 = ctx.multiply(s, ctx.subtract(vd, vs))
        if vds0 < 0:
            inv = mos2_meyer_caps(vs, vg, vd, vb, p, ctx)
            if inv is None:
                return None
            cgs_i, cgd_i, cgb_i = inv
            return (cgd_i, cgs_i, cgb_i)
        op = _mos2(vd, vg, vs, vb, p, ctx)
        if op is None:
            return None
        von, vdsat = op[8], op[7]
        lvgs = ctx.multiply(s, ctx.subtract(vg, vs))
        lvds = vds0
        vgd = ctx.subtract(lvgs, lvds)
        cox_t = ctx.multiply(ctx.divide(ctx.multiply(Decimal("3.9"), _EPS0),
                                        p.Tox),
                             ctx.multiply(p.W, p.Le))
        capgs, capgd, capgb = _qmeyer(lvgs, vgd, von, vdsat, p.Phi, cox_t, ctx)
        vals = (capgs, capgd, capgb)
        if not all(v.is_finite() for v in vals):
            return None
        return vals
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None


def mos2_junction_charges(vbd_n, vbs_n, p, ctx):
    """((qbd, cbd), (qbs, cbs)) deplexion de uniones en marco normalizado
    (vbd_n = s*(VB-VD), vbs_n = s*(VB-VS)); (0,0) sin superficie CBD/CBS."""
    from academic_core.domain.circuits.mna.diode import depletion_charge

    def _una(v, ctot):
        if ctot == 0:
            return (_ZERO, _ZERO)
        return depletion_charge(v, ctot, p.Pb, p.Mj, p.Fc, ctx)

    try:
        return (_una(vbd_n, p.Cjbd),
                _una(vbs_n, p.Cjbs))
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None


def mos2_von(vd, vg, vs, vb, p, ctx):
    """von normalizado (post-desplazamiento NFS) en el punto dado, o None."""
    try:
        op = _mos2(vd, vg, vs, vb, p, ctx)
        return None if op is None else op[8]
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None


def mos1_meyer_caps(vd, vg, vs, vb, p, ctx):
    """(capgs, capgd, capgb) de Meyer de nivel 1 (sin solapes), o None.

    von1 con la expansion linealizada de mos1load.c (sarg distinto del de
    MOS2), vdsat1 = max(vgst, 0); Cox total = 3.9*eps0/Tox * W * Le.
    Sin Tox, cero: ngspice anula el factor de oxido y solo quedan los solapes."""
    if p.Tox <= 0:
        return (_ZERO, _ZERO, _ZERO)
    try:
        s = _sign(p.polarity)
        vds0 = ctx.multiply(s, ctx.subtract(vd, vs))
        if vds0 < 0:
            inv = mos1_meyer_caps(vs, vg, vd, vb, p, ctx)
            if inv is None:
                return None
            return (inv[1], inv[0], inv[2])
        if p.W <= 0 or p.Le <= 0 or p.Phi <= 0:
            return None
        lvgs = ctx.multiply(s, ctx.subtract(vg, vs))
        lvbs = ctx.multiply(s, ctx.subtract(vb, vs))
        if lvbs <= 0:
            _arg = ctx.subtract(p.Phi, lvbs)
            if _arg <= 0:
                return None
            sarg = ctx.sqrt(_arg)
        else:
            _sphi = ctx.sqrt(p.Phi)
            sarg = ctx.subtract(_sphi, ctx.divide(lvbs, ctx.multiply(Decimal(2), _sphi)))
            if sarg < 0:
                sarg = _ZERO
        von = ctx.add(p.Vto, ctx.multiply(p.Gamma,
                                          ctx.subtract(sarg, ctx.sqrt(p.Phi))))
        vgst = ctx.subtract(lvgs, von)
        vdsat = vgst if vgst > 0 else _ZERO
        vgd = ctx.subtract(lvgs, vds0)
        cox_t = ctx.multiply(ctx.divide(ctx.multiply(Decimal("3.9"), _EPS0), p.Tox),
                             ctx.multiply(p.W, p.Le))
        caps = _qmeyer(lvgs, vgd, von, vdsat, p.Phi, cox_t, ctx)
        if not all(v.is_finite() for v in caps):
            return None
        return caps
    except (Overflow, InvalidOperation, ZeroDivisionError):
        return None
