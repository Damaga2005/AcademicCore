# SPDX-License-Identifier: MIT
"""SGP4 (near-Earth) en Decimal: traducción del algoritmo de Vallado/Hoots.

Traducción fiel del procedimiento público de Vallado et al. (AIAA 2006;
código sgp4unit de Vallado, tal como lo distribuye la implementación de
referencia `python-sgp4`, licencia MIT) al estilo Decimal del motor:
constantes WGS-72 (defecto histórico TLE) o WGS-84, unidades internas del
algoritmo (radios terrestres, minutos, radián/min) con salida en SI (m, m/s).

Alcance declarado: solo rama near-Earth (período medio < 225 min). Los
términos deep-space (seculares lunisolares, resonancia 12h/24h y
periódicos largos) NO están traducidos: satélites con período ≥ 225 min
fallan con UNSUPPORTED en la inicialización, nunca con un número falso.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_FLOOR

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.advanced_orbit import TleElements

SGP4_VERSION = "ae-sgp4-nearearth/1"

_D = Decimal
_TWO_THIRDS = _D("0.6666666666666666666666666666666666666666666666666667")
_TEMP4 = _D("1.5E-12")


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


@dataclass(frozen=True)
class GravConst:
    mu_km3_s2: Decimal
    radius_earth_km: Decimal
    xke: Decimal  # 60/sqrt(Re^3/mu) (raíz de mu en unidades ER/min del algoritmo)
    j2: Decimal
    j3: Decimal
    j4: Decimal
    j3oj2: Decimal


def gravity_constants(whichconst: str = "wgs72") -> GravConst:
    """Constantes WGS-72 / WGS-84 del SGP4 (valores del procedimiento original)."""
    ctx = make_context()
    if whichconst == "wgs72":
        mu, re = _D("398600.8"), _D("6378.135")
        j2, j3, j4 = _D("0.001082616"), _D("-0.00000253881"), _D("-0.00000165597")
    elif whichconst == "wgs84":
        mu, re = _D("398600.5"), _D("6378.137")
        j2, j3, j4 = _D("0.00108262998905"), _D("-0.00000253215306"), _D("-0.00000161098761")
    else:
        raise _fail(ControlStatus.INVALID, "whichconst: 'wgs72' o 'wgs84'")
    xke = ctx.divide(60, decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(re, re), re), mu)))
    return GravConst(mu, re, xke, j2, j3, j4, ctx.divide(j3, j2))


@dataclass(frozen=True)
class Sgp4Satellite:
    """Estado inicializado SGP4 (campos del procedimiento original, en unidades ER/min/rad)."""
    const: GravConst
    bstar: Decimal
    ecco: Decimal
    inclo: Decimal
    argpo: Decimal
    mo: Decimal
    nodeo: Decimal
    no_unkozai: Decimal
    period_min: Decimal
    isimp: int
    a_er: Decimal
    mdot: Decimal
    argpdot: Decimal
    nodedot: Decimal
    cc1: Decimal
    cc4: Decimal
    cc5: Decimal
    d2: Decimal
    d3: Decimal
    d4: Decimal
    eta: Decimal
    omgcof: Decimal
    xmcof: Decimal
    nodecf: Decimal
    t2cof: Decimal
    t3cof: Decimal
    t4cof: Decimal
    t5cof: Decimal
    xlcof: Decimal
    aycof: Decimal
    delmo: Decimal
    sinmao: Decimal
    x1mth2: Decimal
    x7thm1: Decimal
    con41: Decimal


@dataclass(frozen=True)
class Sgp4Result:
    position_m: tuple
    velocity_m_s: tuple
    mean_semimajor_er: Decimal
    mean_eccentricity: Decimal
    mean_motion_rad_min: Decimal
    mean_raan_rad: Decimal
    mean_argp_rad: Decimal
    mean_anomaly_rad: Decimal
    decayed: bool


def _pow_frac(ctx, x: Decimal, num: int, den: int) -> Decimal:
    return ctx.power(x, _D(num) / _D(den))


def sgp4_init(tle: TleElements, *, whichconst: str = "wgs72") -> Sgp4Satellite:
    """Inicialización SGP4 near-Earth (initl + coeficientes de arrastre/seculares).

    Período medio ≥ 225 min -> UNSUPPORTED (deep-space no traducido, declarado)."""
    const = gravity_constants(whichconst)
    ctx = make_context()
    xke, j2, j3oj2 = const.xke, const.j2, const.j3oj2
    re = const.radius_earth_km
    ecco, inclo, argpo, mo, nodeo = (tle.eccentricity, tle.inclination_rad,
                                     tle.arg_perigee_rad, tle.mean_anomaly_rad, tle.raan_rad)
    bstar = tle.bstar_1_per_earth_radius
    if not (_D(0) <= ecco < 1):
        raise _fail(ControlStatus.INVALID, "TLE: excentricidad fuera de [0, 1)")
    no = ctx.divide(ctx.multiply(ctx.multiply(2, decimal_pi()),
                                 tle.mean_motion_rev_day), 1440)
    if no <= 0:
        raise _fail(ControlStatus.INVALID, "TLE: movimiento medio no positivo")
    x2o3 = _TWO_THIRDS
    # --- initl: un-kozai ---
    eccsq = ctx.multiply(ecco, ecco)
    omeosq = ctx.subtract(1, eccsq)
    rteosq = decimal_sqrt(omeosq)
    cosio = decimal_cos(inclo)
    cosio2 = ctx.multiply(cosio, cosio)
    ak = ctx.power(ctx.divide(xke, no), x2o3)
    d1 = ctx.divide(ctx.multiply(ctx.multiply(_D("0.75"), j2),
                                 ctx.subtract(ctx.multiply(3, cosio2), 1)),
                    ctx.multiply(rteosq, omeosq))
    del_ = ctx.divide(d1, ctx.multiply(ak, ak))
    _del2 = ctx.multiply(del_, del_)
    _adel_inner = ctx.subtract(ctx.subtract(1, _del2),
                               ctx.multiply(del_, ctx.add(
                                   ctx.divide(1, 3),
                                   ctx.divide(ctx.multiply(134, _del2), 81))))
    adel = ctx.multiply(ak, _adel_inner)
    del_ = ctx.divide(d1, ctx.multiply(adel, adel))
    no = ctx.divide(no, ctx.add(1, del_))
    no_unkozai = no
    ao = ctx.power(ctx.divide(xke, no), x2o3)
    sinio = decimal_sin(inclo)
    po = ctx.multiply(ao, omeosq)
    con42 = ctx.subtract(1, ctx.multiply(5, cosio2))
    con41 = ctx.subtract(ctx.minus(con42), ctx.multiply(2, cosio2))
    posq = ctx.multiply(po, po)
    rp = ctx.multiply(ao, ctx.subtract(1, ecco))
    period_min = ctx.divide(ctx.multiply(2, decimal_pi()), no_unkozai)
    if period_min >= 225:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "SGP4 deep-space (período >= 225 min) no traducido: declarado")
    # --- coeficientes near-Earth ---
    ss = ctx.add(ctx.divide(78, re), 1)
    qz_temp = ctx.divide(_D(120 - 78), re)
    qzms2t = ctx.power(qz_temp, 4)
    isimp = 1 if rp < ctx.add(ctx.divide(220, re), 1) else 0
    sfour = ss
    qzms24 = qzms2t
    perige = ctx.multiply(ctx.subtract(rp, 1), re)
    if perige < 156:
        sfour = ctx.subtract(perige, 78)
        if perige < 98:
            sfour = _D(20)
        qz_temp = ctx.divide(ctx.subtract(120, sfour), re)
        qzms24 = ctx.power(qz_temp, 4)
        sfour = ctx.add(ctx.divide(sfour, re), 1)
    pinvsq = ctx.divide(1, posq)
    tsi = ctx.divide(1, ctx.subtract(ao, sfour))
    eta = ctx.multiply(ctx.multiply(ao, ecco), tsi)
    etasq = ctx.multiply(eta, eta)
    eeta = ctx.multiply(ecco, eta)
    psisq = ctx.abs(ctx.subtract(1, etasq))
    coef = ctx.multiply(qzms24, ctx.power(tsi, 4))
    coef1 = ctx.divide(coef, ctx.power(psisq, _D("3.5")))
    cc2 = ctx.multiply(ctx.multiply(coef1, no_unkozai),
                       ctx.add(
                           ctx.multiply(ao, ctx.add(ctx.add(1, ctx.multiply(_D("1.5"), etasq)),
                                                    ctx.multiply(eeta, ctx.add(4, etasq)))),
                           ctx.multiply(ctx.divide(ctx.multiply(ctx.multiply(_D("0.375"), j2), tsi), psisq),
                                        ctx.multiply(con41, ctx.add(8, ctx.multiply(ctx.multiply(3, etasq), ctx.add(8, etasq)))))))
    cc1 = ctx.multiply(bstar, cc2)
    cc3 = _D(0)
    if ecco > _D("0.0001"):
        cc3 = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(ctx.multiply(
            ctx.multiply(2, coef), tsi), j3oj2), no_unkozai), sinio), ecco))
    x1mth2 = ctx.subtract(1, cosio2)
    _j2term = ctx.add(
        ctx.multiply(ctx.minus(3), ctx.multiply(con41, ctx.subtract(
            ctx.subtract(1, ctx.multiply(2, eeta)),
            ctx.multiply(etasq, ctx.subtract(_D("1.5"), ctx.multiply(_D("0.5"), eeta)))))),
        ctx.multiply(ctx.multiply(ctx.multiply(_D("0.75"), x1mth2),
                                  ctx.subtract(ctx.multiply(2, etasq), ctx.multiply(eeta, ctx.add(1, etasq)))),
                     decimal_cos(ctx.multiply(2, argpo))))
    cc4 = ctx.multiply(ctx.multiply(ctx.multiply(2, no_unkozai), coef1),
                       ctx.multiply(ctx.multiply(ao, omeosq),
                                    ctx.subtract(ctx.add(
                                        ctx.multiply(eta, ctx.add(2, ctx.multiply(_D("0.5"), etasq))),
                                        ctx.multiply(ecco, ctx.add(_D("0.5"), ctx.multiply(2, etasq)))),
                                        ctx.multiply(ctx.divide(ctx.multiply(j2, tsi), ctx.multiply(ao, psisq)), _j2term))))
    cc5 = ctx.multiply(ctx.multiply(ctx.multiply(2, coef1), ao), omeosq)
    cc5 = ctx.multiply(cc5, ctx.add(ctx.add(1, ctx.multiply(_D("2.75"), ctx.add(etasq, eeta))),
                                    ctx.multiply(eeta, etasq)))
    cosio4 = ctx.multiply(cosio2, cosio2)
    temp1 = ctx.multiply(ctx.multiply(ctx.multiply(_D("1.5"), j2), pinvsq), no_unkozai)
    temp2 = ctx.multiply(ctx.multiply(_D("0.5"), temp1), ctx.multiply(j2, pinvsq))
    temp3 = ctx.multiply(ctx.multiply(_D("-0.46875"), const.j4), ctx.multiply(ctx.multiply(pinvsq, pinvsq), no_unkozai))
    mdot = ctx.add(ctx.add(no_unkozai, ctx.multiply(ctx.multiply(_D("0.5"), temp1),
                                                  ctx.multiply(rteosq, con41))),
                   ctx.multiply(ctx.multiply(_D("0.0625"), temp2),
                                ctx.multiply(rteosq, ctx.add(ctx.subtract(13, ctx.multiply(78, cosio2)),
                                                             ctx.multiply(137, cosio4)))))
    argpdot = ctx.add(ctx.add(ctx.multiply(ctx.multiply(_D("-0.5"), temp1), con42),
                              ctx.multiply(ctx.multiply(_D("0.0625"), temp2),
                                           ctx.add(ctx.subtract(7, ctx.multiply(114, cosio2)),
                                                   ctx.multiply(395, cosio4)))),
                      ctx.multiply(temp3, ctx.add(ctx.subtract(3, ctx.multiply(36, cosio2)),
                                                  ctx.multiply(49, cosio4))))
    xhdot1 = ctx.minus(ctx.multiply(temp1, cosio))
    nodedot = ctx.add(xhdot1, ctx.multiply(ctx.add(ctx.multiply(ctx.multiply(_D("0.5"), temp2),
                                                                ctx.subtract(4, ctx.multiply(19, cosio2))),
                                                   ctx.multiply(ctx.multiply(2, temp3),
                                                                ctx.subtract(3, ctx.multiply(7, cosio2)))),
                                         cosio))
    omgcof = ctx.multiply(ctx.multiply(bstar, cc3), decimal_cos(argpo))
    xmcof = _D(0)
    if ecco > _D("0.0001"):
        xmcof = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(_TWO_THIRDS, coef), bstar), eeta))
    nodecf = ctx.multiply(ctx.multiply(_D("3.5"), omeosq), ctx.multiply(xhdot1, cc1))
    t2cof = ctx.multiply(_D("1.5"), cc1)
    if ctx.abs(ctx.add(cosio, 1)) > _TEMP4:
        xlcof = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(_D("0.25"), j3oj2), sinio),
                                                  ctx.add(3, ctx.multiply(5, cosio))),
                                     ctx.add(1, cosio)))
    else:
        xlcof = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(_D("0.25"), j3oj2), sinio),
                                                  ctx.add(3, ctx.multiply(5, cosio))), _TEMP4))
    aycof = ctx.minus(ctx.multiply(_D("0.5"), ctx.multiply(j3oj2, sinio)))
    delmtemp = ctx.add(1, ctx.multiply(eta, decimal_cos(mo)))
    delmo = ctx.power(delmtemp, 3)
    sinmao = decimal_sin(mo)
    x7thm1 = ctx.subtract(ctx.multiply(7, cosio2), 1)
    d2 = d3 = d4 = t3cof = t4cof = t5cof = _D(0)
    if isimp != 1:
        cc1sq = ctx.multiply(cc1, cc1)
        d2 = ctx.multiply(ctx.multiply(4, ao), ctx.multiply(tsi, cc1sq))
        temp = ctx.divide(ctx.multiply(ctx.multiply(d2, tsi), cc1), 3)
        d3 = ctx.multiply(ctx.add(ctx.multiply(17, ao), sfour), temp)
        d4 = ctx.multiply(ctx.multiply(ctx.multiply(_D("0.5"), temp), ao),
                          ctx.multiply(tsi, ctx.multiply(ctx.add(ctx.multiply(221, ao),
                                                                   ctx.multiply(31, sfour)), cc1)))
        t3cof = ctx.add(d2, ctx.multiply(2, cc1sq))
        t4cof = ctx.multiply(_D("0.25"), ctx.add(ctx.multiply(3, d3),
                                                 ctx.multiply(cc1, ctx.add(ctx.multiply(12, d2),
                                                                           ctx.multiply(10, cc1sq)))))
        t5cof = ctx.multiply(_D("0.2"), ctx.add(
            ctx.add(ctx.multiply(3, d4), ctx.multiply(ctx.multiply(12, cc1), d3)),
            ctx.add(ctx.multiply(ctx.multiply(6, d2), d2),
                    ctx.multiply(ctx.multiply(15, cc1sq), ctx.add(ctx.multiply(2, d2), cc1sq)))))
    return Sgp4Satellite(
        const=const, bstar=bstar, ecco=ecco, inclo=inclo, argpo=argpo, mo=mo, nodeo=nodeo,
        no_unkozai=no_unkozai, period_min=period_min, isimp=isimp, a_er=ao,
        mdot=mdot, argpdot=argpdot, nodedot=nodedot, cc1=cc1, cc4=cc4, cc5=cc5,
        d2=d2, d3=d3, d4=d4, eta=eta, omgcof=omgcof, xmcof=xmcof, nodecf=nodecf,
        t2cof=t2cof, t3cof=t3cof, t4cof=t4cof, t5cof=t5cof, xlcof=xlcof, aycof=aycof,
        delmo=delmo, sinmao=sinmao, x1mth2=x1mth2, x7thm1=x7thm1, con41=con41,
    )


def _mod_pos(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_FLOOR)
    return ctx.subtract(x, ctx.multiply(q, twopi))


def _mod_trunc(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_DOWN)
    return ctx.subtract(x, ctx.multiply(q, twopi))


def sgp4_propagate(sat: Sgp4Satellite, *, dt_s: object) -> Sgp4Result:
    """Propaga el SGP4 near-Earth dt_s segundos desde el epoch TLE. Devuelve ECI (TEME) en
    metros y m/s. Si el satélite decae (mrt < 1 ER) marca ``decayed`` (como el original,
    que devuelve posición con código de error 6)."""
    from academic_core.domain.circuits.orbital.advanced_orbit import _dec, _pos
    dt_min = ctx_div_minutes(_dec(dt_s, "dt"))
    const = sat.const
    ctx = make_context()
    twopi = ctx.multiply(2, decimal_pi())
    t = dt_min
    xmdf = ctx.add(sat.mo, ctx.multiply(sat.mdot, t))
    argpdf = ctx.add(sat.argpo, ctx.multiply(sat.argpdot, t))
    nodedf = ctx.add(sat.nodeo, ctx.multiply(sat.nodedot, t))
    argpm = argpdf
    mm = xmdf
    t2 = ctx.multiply(t, t)
    nodem = ctx.add(nodedf, ctx.multiply(sat.nodecf, t2))
    tempa = ctx.subtract(1, ctx.multiply(sat.cc1, t))
    tempe = ctx.multiply(ctx.multiply(sat.bstar, sat.cc4), t)
    templ = ctx.multiply(sat.t2cof, t2)
    if sat.isimp != 1:
        delomg = ctx.multiply(sat.omgcof, t)
        delmtemp = ctx.add(1, ctx.multiply(sat.eta, decimal_cos(xmdf)))
        delm = ctx.multiply(sat.xmcof, ctx.subtract(ctx.power(delmtemp, 3), sat.delmo))
        temp = ctx.add(delomg, delm)
        mm = ctx.add(xmdf, temp)
        argpm = ctx.subtract(argpdf, temp)
        t3 = ctx.multiply(t2, t)
        t4 = ctx.multiply(t3, t)
        tempa = ctx.subtract(ctx.subtract(ctx.subtract(tempa, ctx.multiply(sat.d2, t2)),
                                          ctx.multiply(sat.d3, t3)), ctx.multiply(sat.d4, t4))
        tempe = ctx.add(tempe, ctx.multiply(ctx.multiply(sat.bstar, sat.cc5),
                                            ctx.subtract(decimal_sin(mm), sat.sinmao)))
        templ = ctx.add(templ, ctx.add(ctx.multiply(sat.t3cof, t3),
                                       ctx.multiply(t4, ctx.add(sat.t4cof,
                                                                ctx.multiply(t, sat.t5cof)))))
    nm = sat.no_unkozai
    em = sat.ecco
    inclm = sat.inclo
    if nm <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "SGP4: movimiento medio no positivo")
    am = ctx.multiply(ctx.power(ctx.divide(const.xke, nm), _TWO_THIRDS),
                      ctx.multiply(tempa, tempa))
    nm = ctx.divide(const.xke, ctx.power(am, _D("1.5")))
    em = ctx.subtract(em, tempe)
    if em >= 1 or em < _D("-0.001"):
        raise _fail(ControlStatus.UNSUPPORTED, "SGP4: excentricidad media fuera de rango")
    if em < _D("0.000001"):
        em = _D("0.000001")
    mm = ctx.add(mm, ctx.multiply(sat.no_unkozai, templ))
    xlm = ctx.add(ctx.add(mm, argpm), nodem)
    nodem = _mod_trunc(ctx, nodem)
    argpm = _mod_pos(ctx, argpm)
    xlm = _mod_pos(ctx, xlm)
    mm = _mod_pos(ctx, ctx.subtract(ctx.subtract(xlm, argpm), nodem))
    sinim, cosim = decimal_sin(inclm), decimal_cos(inclm)
    ep, xincp, argpp, nodep, mp, sinip, cosip = em, inclm, argpm, nodem, mm, sinim, cosim
    axnl = ctx.multiply(ep, decimal_cos(argpp))
    temp = ctx.divide(1, ctx.multiply(am, ctx.subtract(1, ctx.multiply(ep, ep))))
    aynl = ctx.add(ctx.multiply(ep, decimal_sin(argpp)),
                   ctx.multiply(temp, sat.aycof))
    xl = ctx.add(ctx.add(mp, argpp),
                 ctx.add(nodep, ctx.multiply(ctx.multiply(temp, sat.xlcof), axnl)))
    u = _mod_pos(ctx, ctx.subtract(xl, nodep))
    eo1 = u
    tem5 = _D("9999.9")
    sineo1 = coseo1 = _D(0)
    ktr = 1
    while ctx.abs(tem5) >= _D("1E-12") and ktr <= 10:
        sineo1 = decimal_sin(eo1)
        coseo1 = decimal_cos(eo1)
        tem5 = ctx.subtract(1, ctx.add(ctx.multiply(axnl, coseo1), ctx.multiply(aynl, sineo1)))
        tem5 = ctx.divide(ctx.subtract(ctx.add(ctx.subtract(u, ctx.multiply(aynl, coseo1)),
                                               ctx.multiply(axnl, sineo1)), eo1), tem5)
        if ctx.abs(tem5) >= _D("0.95"):
            tem5 = _D("0.95") if tem5 > 0 else _D("-0.95")
        eo1 = ctx.add(eo1, tem5)
        ktr += 1
    ecose = ctx.add(ctx.multiply(axnl, coseo1), ctx.multiply(aynl, sineo1))
    esine = ctx.subtract(ctx.multiply(axnl, sineo1), ctx.multiply(aynl, coseo1))
    el2 = ctx.add(ctx.multiply(axnl, axnl), ctx.multiply(aynl, aynl))
    pl = ctx.multiply(am, ctx.subtract(1, el2))
    if pl < 0:
        raise _fail(ControlStatus.UNSUPPORTED, "SGP4: semilatus recto negativo")
    rl = ctx.multiply(am, ctx.subtract(1, ecose))
    rdotl = ctx.divide(ctx.multiply(decimal_sqrt(am), esine), rl)
    rvdotl = ctx.divide(decimal_sqrt(pl), rl)
    betal = decimal_sqrt(ctx.subtract(1, el2))
    temp = ctx.divide(esine, ctx.add(1, betal))
    sinu = ctx.multiply(ctx.divide(am, rl),
                        ctx.subtract(ctx.subtract(sineo1, aynl), ctx.multiply(axnl, temp)))
    cosu = ctx.multiply(ctx.divide(am, rl),
                        ctx.add(ctx.subtract(coseo1, axnl), ctx.multiply(aynl, temp)))
    su = decimal_atan2(sinu, cosu)
    sin2u = ctx.multiply(ctx.multiply(2, cosu), sinu)
    cos2u = ctx.subtract(1, ctx.multiply(2, ctx.multiply(sinu, sinu)))
    temp = ctx.divide(1, pl)
    temp1 = ctx.multiply(ctx.multiply(_D("0.5"), const.j2), temp)
    temp2 = ctx.multiply(temp1, temp)  # ojo: temp1*(1/pl), NO temp1^2 (como el original)
    mrt = ctx.add(ctx.multiply(rl, ctx.subtract(1, ctx.multiply(ctx.multiply(_D("1.5"), temp2),
                                                                 ctx.multiply(betal, sat.con41)))),
                  ctx.multiply(ctx.multiply(_D("0.5"), temp1), ctx.multiply(sat.x1mth2, cos2u)))
    su = ctx.subtract(su, ctx.multiply(ctx.multiply(_D("0.25"), temp2),
                                       ctx.multiply(sat.x7thm1, sin2u)))
    xnode = ctx.add(nodep, ctx.multiply(ctx.multiply(ctx.multiply(_D("1.5"), temp2), cosip), sin2u))
    xinc = ctx.add(xincp, ctx.multiply(ctx.multiply(ctx.multiply(_D("1.5"), temp2), cosip),
                                       ctx.multiply(sinip, cos2u)))
    mvt = ctx.subtract(rdotl, ctx.divide(ctx.multiply(ctx.multiply(nm, temp1),
                                                      ctx.multiply(sat.x1mth2, sin2u)), const.xke))
    rvdot = ctx.add(rvdotl, ctx.divide(ctx.multiply(ctx.multiply(nm, temp1),
                                                   ctx.add(ctx.multiply(sat.x1mth2, cos2u),
                                                           ctx.multiply(_D("1.5"), sat.con41))),
                                       const.xke))
    sinsu, cossu = decimal_sin(su), decimal_cos(su)
    snod, cnod = decimal_sin(xnode), decimal_cos(xnode)
    sini, cosi = decimal_sin(xinc), decimal_cos(xinc)
    xmx = ctx.minus(ctx.multiply(snod, cosi))
    xmy = ctx.multiply(cnod, cosi)
    ux = ctx.add(ctx.multiply(xmx, sinsu), ctx.multiply(cnod, cossu))
    uy = ctx.add(ctx.multiply(xmy, sinsu), ctx.multiply(snod, cossu))
    uz = ctx.multiply(sini, sinsu)
    vx = ctx.subtract(ctx.multiply(xmx, cossu), ctx.multiply(cnod, sinsu))
    vy = ctx.subtract(ctx.multiply(xmy, cossu), ctx.multiply(snod, sinsu))
    vz = ctx.multiply(sini, cossu)
    re_km = const.radius_earth_km
    r_m = tuple(ctx.multiply(ctx.multiply(mrt, re_km), u) * _D(1000) for u in (ux, uy, uz))
    vfac = ctx.divide(ctx.multiply(ctx.multiply(re_km, const.xke), 1000), 60)
    v_ms = tuple(ctx.multiply(ctx.multiply(ctx.add(ctx.multiply(mvt, u), ctx.multiply(rvdot, w)), vfac), 1)
                 for u, w in ((ux, vx), (uy, vy), (uz, vz)))
    return Sgp4Result(r_m, v_ms, am, em, nm, nodem, argpm, mm, mrt < 1)


def ctx_div_minutes(dt_s: Decimal) -> Decimal:
    return dt_s / _D(60)


def sgp4_propagate_tle(tle: TleElements, *, dt_s: object,
                       whichconst: str = "wgs72") -> Sgp4Result:
    """Conveniencia: inicializa desde el TLE y propaga dt_s segundos."""
    return sgp4_propagate(sgp4_init(tle, whichconst=whichconst), dt_s=dt_s)
