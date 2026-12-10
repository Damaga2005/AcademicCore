# SPDX-License-Identifier: MIT
"""SGP4 (near-Earth) en Decimal: traducción del algoritmo de Vallado/Hoots.

Traducción fiel del procedimiento público de Vallado et al. (AIAA 2006;
código sgp4unit de Vallado, tal como lo distribuye la implementación de
referencia `python-sgp4`, licencia MIT) al estilo Decimal del motor:
constantes WGS-72 (defecto histórico TLE) o WGS-84, unidades internas del
algoritmo (radios terrestres, minutos, radián/min) con salida en SI (m, m/s).

Alcance: rama near-Earth y deep-space completas (seculares lunisolares,
resonancia 12h/24h por integración Euler-Maclaurin y periódicos largos
Lyddane), validadas contra la implementación de referencia.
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

SGP4_VERSION = "ae-sgp4/2"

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


@dataclass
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
    # --- deep space (método 'd'): espejo de los campos satrec homónimos ---
    method: str = "n"
    gsto: Decimal = _D(0)
    irez: int = 0
    atime: Decimal = _D(0)
    xli: Decimal = _D(0)
    xni: Decimal = _D(0)
    xlamo: Decimal = _D(0)
    xfact: Decimal = _D(0)
    d2201: Decimal = _D(0)
    d2211: Decimal = _D(0)
    d3210: Decimal = _D(0)
    d3222: Decimal = _D(0)
    d4410: Decimal = _D(0)
    d4422: Decimal = _D(0)
    d5220: Decimal = _D(0)
    d5232: Decimal = _D(0)
    d5421: Decimal = _D(0)
    d5433: Decimal = _D(0)
    dedt: Decimal = _D(0)
    didt: Decimal = _D(0)
    dmdt: Decimal = _D(0)
    dnodt: Decimal = _D(0)
    domdt: Decimal = _D(0)
    del1: Decimal = _D(0)
    del2: Decimal = _D(0)
    del3: Decimal = _D(0)
    e3: Decimal = _D(0)
    ee2: Decimal = _D(0)
    peo: Decimal = _D(0)
    pgho: Decimal = _D(0)
    pho: Decimal = _D(0)
    pinco: Decimal = _D(0)
    plo: Decimal = _D(0)
    se2: Decimal = _D(0)
    se3: Decimal = _D(0)
    sgh2: Decimal = _D(0)
    sgh3: Decimal = _D(0)
    sgh4: Decimal = _D(0)
    sh2: Decimal = _D(0)
    sh3: Decimal = _D(0)
    si2: Decimal = _D(0)
    si3: Decimal = _D(0)
    sl2: Decimal = _D(0)
    sl3: Decimal = _D(0)
    sl4: Decimal = _D(0)
    xgh2: Decimal = _D(0)
    xgh3: Decimal = _D(0)
    xgh4: Decimal = _D(0)
    xh2: Decimal = _D(0)
    xh3: Decimal = _D(0)
    xi2: Decimal = _D(0)
    xi3: Decimal = _D(0)
    xl2: Decimal = _D(0)
    xl3: Decimal = _D(0)
    xl4: Decimal = _D(0)
    zmol: Decimal = _D(0)
    zmos: Decimal = _D(0)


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
    deep = period_min >= 225  # rama deep-space: se inicializa tras construir el satélite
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
    if deep:
        isimp = 1  # el original fija isimp=1 en deep-space (sin coeficientes d2..d5)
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
    sat = Sgp4Satellite(
        const=const, bstar=bstar, ecco=ecco, inclo=inclo, argpo=argpo, mo=mo, nodeo=nodeo,
        no_unkozai=no_unkozai, period_min=period_min, isimp=isimp, a_er=ao,
        mdot=mdot, argpdot=argpdot, nodedot=nodedot, cc1=cc1, cc4=cc4, cc5=cc5,
        d2=d2, d3=d3, d4=d4, eta=eta, omgcof=omgcof, xmcof=xmcof, nodecf=nodecf,
        t2cof=t2cof, t3cof=t3cof, t4cof=t4cof, t5cof=t5cof, xlcof=xlcof, aycof=aycof,
        delmo=delmo, sinmao=sinmao, x1mth2=x1mth2, x7thm1=x7thm1, con41=con41,
        method="d" if deep else "n", gsto=_gstime_dec(ctx, tle.epoch_julian_date),
    )
    if deep:
        _deep_space_init(sat, epoch_days_1950=_dec_epoch_days(tle))
    return sat


def _mod_pos(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_FLOOR)
    return ctx.subtract(x, ctx.multiply(q, twopi))


def _mod_trunc(ctx, x: Decimal) -> Decimal:
    twopi = ctx.multiply(2, decimal_pi())
    q = ctx.divide(x, twopi).to_integral_value(rounding=ROUND_DOWN)
    return ctx.subtract(x, ctx.multiply(q, twopi))


def _dec_epoch_days(tle: TleElements) -> Decimal:
    """Días desde el 0-ene-1950 (época SGP4) del epoch TLE: JD − 2433281.5."""
    return tle.epoch_julian_date - _D("2433281.5")


def _gstime_dec(ctx, jd_ut1: Decimal) -> Decimal:
    """GSTime de Vallado (polinomio cuadrático en siglos julianos), en radianes [0, 2π)."""
    tut1 = ctx.divide(ctx.subtract(jd_ut1, _D("2451545.0")), 36525)
    temp = ctx.add(ctx.add(ctx.multiply(_D("-6.2E-6"), ctx.power(tut1, 3)),
                           ctx.multiply(_D("0.093104"), ctx.multiply(tut1, tut1))),
                   ctx.add(ctx.multiply(_D("876600") * 3600 + _D("8640184.812866"), tut1),
                           _D("67310.54841")))
    return _mod_pos(ctx, ctx.divide(ctx.multiply(temp, decimal_pi()), _D(43200)))


def _dscom(sat: Sgp4Satellite, epoch_days: Decimal, tc_min: Decimal) -> dict:
    """dscom de Vallado: términos lunisolares comunes (solar ss*, lunar s*/z*)."""
    ctx = make_context()

    def M(a, b): return ctx.multiply(a, b)
    def A(a, b): return ctx.add(a, b)
    def S(a, b): return ctx.subtract(a, b)

    zes, zel = _D("0.01675"), _D("0.05490")
    c1ss, c1l = _D("2.9864797E-6"), _D("4.7968065E-7")
    zsinis, zcosis = _D("0.39785416"), _D("0.91744867")
    zcosgs, zsings = _D("0.1945905"), _D("-0.98088458")
    nm, em = sat.no_unkozai, sat.ecco
    snodm, cnodm = decimal_sin(sat.nodeo), decimal_cos(sat.nodeo)
    sinomm, cosomm = decimal_sin(sat.argpo), decimal_cos(sat.argpo)
    sinim, cosim = decimal_sin(sat.inclo), decimal_cos(sat.inclo)
    emsq = M(em, em)
    betasq = S(1, emsq)
    rtemsq = decimal_sqrt(betasq)
    sat.peo = sat.pinco = sat.plo = sat.pgho = sat.pho = _D(0)
    day = A(A(epoch_days, _D("18261.5")), ctx.divide(tc_min, 1440))
    xnodce = _mod_pos(ctx, S(_D("4.5236020"), M(_D("9.2422029E-4"), day)))
    stem, ctem = decimal_sin(xnodce), decimal_cos(xnodce)
    zcosil = S(_D("0.91375164"), M(_D("0.03568096"), ctem))
    zsinil = decimal_sqrt(S(1, M(zcosil, zcosil)))
    zsinhl = ctx.divide(M(_D("0.089683511"), stem), zsinil)
    zcoshl = decimal_sqrt(S(1, M(zsinhl, zsinhl)))
    gam = A(_D("5.8351514"), M(_D("0.0019443680"), day))
    zx = ctx.divide(M(_D("0.39785416"), stem), zsinil)
    zy = A(M(zcoshl, ctem), M(_D("0.91744867"), M(zsinhl, stem)))
    zx = A(A(gam, decimal_atan2(zx, zy)), ctx.minus(xnodce))
    zcosgl, zsingl = decimal_cos(zx), decimal_sin(zx)
    zcosg, zsing, zcosi, zsini = zcosgs, zsings, zcosis, zsinis
    zcosh, zsinh = cnodm, snodm
    cc = c1ss
    xnoi = ctx.divide(1, nm)
    saved = {}
    loc = {}
    for lsflg in (1, 2):
        a1 = A(M(zcosg, zcosh), M(M(zsing, zcosi), zsinh))
        a3 = A(M(ctx.minus(zsing), zcosh), M(M(zcosg, zcosi), zsinh))
        a7 = A(M(ctx.minus(zcosg), zsinh), M(M(zsing, zcosi), zcosh))
        a8 = M(zsing, zsini)
        a9 = A(M(zsing, zsinh), M(M(zcosg, zcosi), zcosh))
        a10 = M(zcosg, zsini)
        a2 = A(M(cosim, a7), M(sinim, a8))
        a4 = A(M(cosim, a9), M(sinim, a10))
        a5 = A(M(ctx.minus(sinim), a7), M(cosim, a8))
        a6 = A(M(ctx.minus(sinim), a9), M(cosim, a10))
        x1 = A(M(a1, cosomm), M(a2, sinomm))
        x2 = A(M(a3, cosomm), M(a4, sinomm))
        x3 = A(M(ctx.minus(a1), sinomm), M(a2, cosomm))
        x4 = A(M(ctx.minus(a3), sinomm), M(a4, cosomm))
        x5 = M(a5, sinomm)
        x6 = M(a6, sinomm)
        x7 = M(a5, cosomm)
        x8 = M(a6, cosomm)
        z31 = S(M(12, M(x1, x1)), M(3, M(x3, x3)))
        z32 = S(M(24, M(x1, x2)), M(6, M(x3, x4)))
        z33 = S(M(12, M(x2, x2)), M(3, M(x4, x4)))
        z1 = A(M(3, A(M(a1, a1), M(a2, a2))), M(z31, emsq))
        z2 = A(M(6, A(M(a1, a3), M(a2, a4))), M(z32, emsq))
        z3 = A(M(3, A(M(a3, a3), M(a4, a4))), M(z33, emsq))
        z11 = A(M(-6, M(a1, a5)), M(emsq, S(M(-24, M(x1, x7)), M(6, M(x3, x5)))))
        z12 = A(M(-6, A(M(a1, a6), M(a3, a5))),
                M(emsq, S(M(-24, A(M(x2, x7), M(x1, x8))), M(6, A(M(x3, x6), M(x4, x5))))))
        z13 = A(M(-6, M(a3, a6)), M(emsq, S(M(-24, M(x2, x8)), M(6, M(x4, x6)))))
        z21 = A(M(6, M(a2, a5)), M(emsq, S(M(24, M(x1, x5)), M(6, M(x3, x7)))))
        z22 = A(M(6, A(M(a4, a5), M(a2, a6))),
                M(emsq, S(M(24, A(M(x2, x5), M(x1, x6))), M(6, A(M(x4, x7), M(x3, x8))))))
        z23 = A(M(6, M(a4, a6)), M(emsq, S(M(24, M(x2, x6)), M(6, M(x4, x8)))))
        z1 = A(A(z1, z1), M(betasq, z31))
        z2 = A(A(z2, z2), M(betasq, z32))
        z3 = A(A(z3, z3), M(betasq, z33))
        s3 = M(cc, xnoi)
        s2 = ctx.minus(ctx.divide(ctx.multiply(_D("0.5"), s3), rtemsq))
        s4 = M(s3, rtemsq)
        s1 = M(-15, M(em, s4))
        s5 = A(M(x1, x3), M(x2, x4))
        s6 = A(M(x2, x3), M(x1, x4))
        s7 = S(M(x2, x4), M(x1, x3))
        if lsflg == 1:
            saved = {"ss1": s1, "ss2": s2, "ss3": s3, "ss4": s4, "ss5": s5, "ss6": s6,
                     "ss7": s7, "sz1": z1, "sz2": z2, "sz3": z3, "sz11": z11, "sz12": z12,
                     "sz13": z13, "sz21": z21, "sz22": z22, "sz23": z23, "sz31": z31,
                     "sz32": z32, "sz33": z33}
            zcosg, zsing, zcosi, zsini = zcosgl, zsingl, zcosil, zsinil
            zcosh = A(M(zcoshl, cnodm), M(zsinhl, snodm))
            zsinh = S(M(snodm, zcoshl), M(cnodm, zsinhl))
            cc = c1l
        else:
            loc = {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7,
                   "z1": z1, "z2": z2, "z3": z3, "z11": z11, "z12": z12, "z13": z13,
                   "z21": z21, "z22": z22, "z23": z23, "z31": z31, "z32": z32, "z33": z33}
    sat.zmol = _mod_pos(ctx, S(A(_D("4.7199672"), M(_D("0.22997150"), day)), gam))
    sat.zmos = _mod_pos(ctx, A(_D("6.2565837"), M(_D("0.017201977"), day)))
    ss1, ss2, ss3, ss4, ss6, ss7 = (saved["ss1"], saved["ss2"], saved["ss3"],
                                    saved["ss4"], saved["ss6"], saved["ss7"])
    sz1, sz2, sz3 = saved["sz1"], saved["sz2"], saved["sz3"]
    sz11, sz12, sz13 = saved["sz11"], saved["sz12"], saved["sz13"]
    sz21, sz22, sz23 = saved["sz21"], saved["sz22"], saved["sz23"]
    sz31, sz32, sz33 = saved["sz31"], saved["sz32"], saved["sz33"]
    sat.se2 = M(2, M(ss1, ss6))
    sat.se3 = M(2, M(ss1, ss7))
    sat.si2 = M(2, M(ss2, sz12))
    sat.si3 = M(2, M(ss2, S(sz13, sz11)))
    sat.sl2 = M(-2, M(ss3, sz2))
    sat.sl3 = M(-2, M(ss3, S(sz3, sz1)))
    sat.sl4 = M(M(-2, ss3), M(S(-21, M(9, emsq)), zes))
    sat.sgh2 = M(2, M(ss4, sz32))
    sat.sgh3 = M(2, M(ss4, S(sz33, sz31)))
    sat.sgh4 = M(-18, M(ss4, zes))
    sat.sh2 = M(-2, M(ss2, sz22))
    sat.sh3 = M(-2, M(ss2, S(sz23, sz21)))
    s1, s2, s3, s4, s5, s6, s7 = (loc["s1"], loc["s2"], loc["s3"], loc["s4"],
                                 loc["s5"], loc["s6"], loc["s7"])
    z1, z2, z3 = loc["z1"], loc["z2"], loc["z3"]
    z11, z12, z13 = loc["z11"], loc["z12"], loc["z13"]
    z21, z22, z23 = loc["z21"], loc["z22"], loc["z23"]
    z31, z32, z33 = loc["z31"], loc["z32"], loc["z33"]
    sat.ee2 = M(2, M(s1, s6))
    sat.e3 = M(2, M(s1, s7))
    sat.xi2 = M(2, M(s2, z12))
    sat.xi3 = M(2, M(s2, S(z13, z11)))
    sat.xl2 = M(-2, M(s3, z2))
    sat.xl3 = M(-2, M(s3, S(z3, z1)))
    sat.xl4 = M(M(-2, s3), M(S(-21, M(9, emsq)), zel))
    sat.xgh2 = M(2, M(s4, z32))
    sat.xgh3 = M(2, M(s4, S(z33, z31)))
    sat.xgh4 = M(-18, M(s4, zel))
    sat.xh2 = M(-2, M(s2, z22))
    sat.xh3 = M(-2, M(s2, S(z23, z21)))
    return {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7,
            "ss1": ss1, "ss2": ss2, "ss3": ss3, "ss4": ss4, "ss5": saved["ss5"],
            "sz1": sz1, "sz3": sz3, "sz11": sz11, "sz13": sz13, "sz21": sz21,
            "sz23": sz23, "sz31": sz31, "sz33": sz33,
            "z1": z1, "z3": z3, "z11": z11, "z13": z13, "z21": z21, "z23": z23,
            "z31": z31, "z33": z33, "sinim": sinim, "cosim": cosim,
            "em": em, "emsq": emsq, "nm": nm}


def _dpper(sat: Sgp4Satellite, inclo: Decimal, init_flag: str, ep: Decimal,
           inclp: Decimal, nodep: Decimal, argpp: Decimal, mp: Decimal,
           t_min: Decimal):
    """dpper de Vallado: periódicos largos lunisolares. init='y' no-op (como el original)."""
    ctx = make_context()

    def M(a, b): return ctx.multiply(a, b)
    def A(a, b): return ctx.add(a, b)
    def S(a, b): return ctx.subtract(a, b)

    zns, zes = _D("1.19459E-5"), _D("0.01675")
    znl, zel = _D("1.5835218E-4"), _D("0.05490")
    zm = A(sat.zmos, M(zns, t_min))
    if init_flag == "y":
        zm = sat.zmos
    zf = A(zm, M(M(2, zes), decimal_sin(zm)))
    sinzf = decimal_sin(zf)
    f2 = S(M(_D("0.5"), M(sinzf, sinzf)), _D("0.25"))
    f3 = M(_D("-0.5"), M(sinzf, decimal_cos(zf)))
    ses = A(M(sat.se2, f2), M(sat.se3, f3))
    sis = A(M(sat.si2, f2), M(sat.si3, f3))
    sls = A(A(M(sat.sl2, f2), M(sat.sl3, f3)), M(sat.sl4, sinzf))
    sghs = A(A(M(sat.sgh2, f2), M(sat.sgh3, f3)), M(sat.sgh4, sinzf))
    shs = A(M(sat.sh2, f2), M(sat.sh3, f3))
    zm = A(sat.zmol, M(znl, t_min))
    if init_flag == "y":
        zm = sat.zmol
    zf = A(zm, M(M(2, zel), decimal_sin(zm)))
    sinzf = decimal_sin(zf)
    f2 = S(M(_D("0.5"), M(sinzf, sinzf)), _D("0.25"))
    f3 = M(_D("-0.5"), M(sinzf, decimal_cos(zf)))
    sel = A(M(sat.ee2, f2), M(sat.e3, f3))
    sil = A(M(sat.xi2, f2), M(sat.xi3, f3))
    sll = A(A(M(sat.xl2, f2), M(sat.xl3, f3)), M(sat.xl4, sinzf))
    sghl = A(A(M(sat.xgh2, f2), M(sat.xgh3, f3)), M(sat.xgh4, sinzf))
    shll = A(M(sat.xh2, f2), M(sat.xh3, f3))
    pe = A(ses, sel)
    pinc = A(sis, sil)
    pl = A(sls, sll)
    pgh = A(sghs, sghl)
    ph = A(shs, shll)
    if init_flag == "n":
        pe = S(pe, sat.peo)
        pinc = S(pinc, sat.pinco)
        pl = S(pl, sat.plo)
        pgh = S(pgh, sat.pgho)
        ph = S(ph, sat.pho)
        inclp = A(inclp, pinc)
        ep = A(ep, pe)
        sinip, cosip = decimal_sin(inclp), decimal_cos(inclp)
        if inclp >= _D("0.2"):
            ph = ctx.divide(ph, sinip)
            pgh = S(pgh, M(cosip, ph))
            argpp = A(argpp, pgh)
            nodep = A(nodep, ph)
            mp = A(mp, pl)
        else:
            sinop, cosop = decimal_sin(nodep), decimal_cos(nodep)
            alfdp = M(sinip, sinop)
            betdp = M(sinip, cosop)
            dalf = A(M(ph, cosop), M(M(pinc, cosip), sinop))
            dbet = A(M(ctx.minus(ph), sinop), M(M(pinc, cosip), cosop))
            alfdp = A(alfdp, dalf)
            betdp = A(betdp, dbet)
            nodep = _mod_trunc(ctx, nodep)
            xls = A(A(mp, argpp), A(pl, A(pgh, M(S(cosip, M(pinc, sinip)), nodep))))
            xnoh = nodep
            nodep = decimal_atan2(alfdp, betdp)
            if ctx.abs(S(xnoh, nodep)) > decimal_pi():
                nodep = A(nodep, ctx.multiply(2, decimal_pi())) if nodep < xnoh else \
                    S(nodep, ctx.multiply(2, decimal_pi()))
            mp = A(mp, pl)
            argpp = S(S(xls, mp), M(cosip, nodep))
    return ep, inclp, nodep, argpp, mp


def _dsinit(sat: Sgp4Satellite, loc: dict, tc_min: Decimal) -> None:
    """dsinit de Vallado (t=0 en la inicialización): tasas lunisolares y resonancias."""
    ctx = make_context()

    def M(a, b): return ctx.multiply(a, b)
    def A(a, b): return ctx.add(a, b)
    def S(a, b): return ctx.subtract(a, b)

    q22, q31, q33 = _D("1.7891679E-6"), _D("2.1460748E-6"), _D("2.2123015E-7")
    root22, root44, root54 = _D("1.7891679E-6"), _D("7.3636953E-9"), _D("2.1765803E-9")
    root32, root52 = _D("3.7393792E-7"), _D("1.1428639E-7")
    rptim = _D("4.37526908801129966E-3")
    znl, zns = _D("1.5835218E-4"), _D("1.19459E-5")
    xke = sat.const.xke
    nm = loc["nm"]
    em = loc["em"]
    emsq = loc["emsq"]
    sinim, cosim = loc["sinim"], loc["cosim"]
    irez = 0
    if _D("0.0034906585") < nm < _D("0.0052359877"):
        irez = 1
    if _D("8.26E-3") <= nm <= _D("9.24E-3") and em >= _D("0.5"):
        irez = 2
    sat.irez = irez
    ses = M(M(loc["ss1"], zns), loc["ss5"])
    sis = M(M(loc["ss2"], zns), A(loc["sz11"], loc["sz13"]))
    sls = M(M(ctx.minus(zns), loc["ss3"]), S(S(A(loc["sz1"], loc["sz3"]), 14), M(6, emsq)))
    sghs = M(M(loc["ss4"], zns), S(A(loc["sz31"], loc["sz33"]), 6))
    shs = M(M(ctx.minus(zns), loc["ss2"]), A(loc["sz21"], loc["sz23"]))
    if sat.inclo < _D("5.2359877E-2") or sat.inclo > S(decimal_pi(), _D("5.2359877E-2")):
        shs = _D(0)
    if sinim != 0:
        shs = ctx.divide(shs, sinim)
    sgs = S(sghs, M(cosim, shs))
    sat.dedt = A(ses, M(M(loc["s1"], znl), loc["s5"]))
    sat.didt = A(sis, M(M(loc["s2"], znl), A(loc["z11"], loc["z13"])))
    sat.dmdt = S(sls, M(M(znl, loc["s3"]), S(S(A(loc["z1"], loc["z3"]), 14), M(6, emsq))))
    sghl = M(M(loc["s4"], znl), S(A(loc["z31"], loc["z33"]), 6))
    shll = M(M(ctx.minus(znl), loc["s2"]), A(loc["z21"], loc["z23"]))
    if sat.inclo < _D("5.2359877E-2") or sat.inclo > S(decimal_pi(), _D("5.2359877E-2")):
        shll = _D(0)
    sat.domdt = A(sgs, sghl)
    sat.dnodt = shs
    if sinim != 0:
        sat.domdt = S(sat.domdt, M(ctx.divide(cosim, sinim), shll))
        sat.dnodt = A(sat.dnodt, ctx.divide(shll, sinim))
    theta = _mod_pos(ctx, A(sat.gsto, M(tc_min, rptim)))
    dndt = _D(0)
    sat.atime = _D(0)
    sat.xli = _D(0)
    sat.xni = sat.no_unkozai
    if irez == 2:
        aonv = ctx.power(ctx.divide(nm, xke), _TWO_THIRDS)
        cosisq = M(cosim, cosim)
        em_r, emsq_r = sat.ecco, M(sat.ecco, sat.ecco)
        eoc = M(em_r, emsq_r)
        g201 = S(_D("-0.306"), M(S(em_r, _D("0.64")), _D("0.440")))
        if em_r <= _D("0.65"):
            g211 = A(S(_D("3.616"), M(_D("13.2470"), em_r)), M(_D("16.2900"), emsq_r))
            g310 = A(A(_D("-19.302"), M(_D("117.3900"), em_r)),
                     A(M(_D("-228.4190"), emsq_r), M(_D("156.5910"), eoc)))
            g322 = A(A(_D("-18.9068"), M(_D("109.7927"), em_r)),
                     A(M(_D("-214.6334"), emsq_r), M(_D("146.5816"), eoc)))
            g410 = A(A(_D("-41.122"), M(_D("242.6940"), em_r)),
                     A(M(_D("-471.0940"), emsq_r), M(_D("313.9530"), eoc)))
            g422 = A(A(_D("-146.407"), M(_D("841.8800"), em_r)),
                     A(M(_D("-1629.014"), emsq_r), M(_D("1083.4350"), eoc)))
            g520 = A(A(_D("-532.114"), M(_D("3017.977"), em_r)),
                     A(M(_D("-5740.032"), emsq_r), M(_D("3708.2760"), eoc)))
        else:
            g211 = A(A(_D("-72.099"), M(_D("331.819"), em_r)),
                     A(M(_D("-508.738"), emsq_r), M(_D("266.724"), eoc)))
            g310 = A(A(_D("-346.844"), M(_D("1582.851"), em_r)),
                     A(M(_D("-2415.925"), emsq_r), M(_D("1246.113"), eoc)))
            g322 = A(A(_D("-342.585"), M(_D("1554.908"), em_r)),
                     A(M(_D("-2366.899"), emsq_r), M(_D("1215.972"), eoc)))
            g410 = A(A(_D("-1052.797"), M(_D("4758.686"), em_r)),
                     A(M(_D("-7193.992"), emsq_r), M(_D("3651.957"), eoc)))
            g422 = A(A(_D("-3581.690"), M(_D("16178.110"), em_r)),
                     A(M(_D("-24462.770"), emsq_r), M(_D("12422.520"), eoc)))
            if em_r > _D("0.715"):
                g520 = A(A(_D("-5149.66"), M(_D("29936.92"), em_r)),
                         A(M(_D("-54087.36"), emsq_r), M(_D("31324.56"), eoc)))
            else:
                g520 = A(A(_D("1464.74"), M(_D("-4664.75"), em_r)),
                         M(_D("3763.64"), emsq_r))
        if em_r < _D("0.7"):
            g533 = A(A(_D("-919.22770"), M(_D("4988.6100"), em_r)),
                     A(M(_D("-9064.7700"), emsq_r), M(_D("5542.21"), eoc)))
            g521 = A(A(_D("-822.71072"), M(_D("4568.6173"), em_r)),
                     A(M(_D("-8491.4146"), emsq_r), M(_D("5337.524"), eoc)))
            g532 = A(A(_D("-853.66600"), M(_D("4690.2500"), em_r)),
                     A(M(_D("-8624.7700"), emsq_r), M(_D("5341.4"), eoc)))
        else:
            g533 = A(A(_D("-37995.780"), M(_D("161616.52"), em_r)),
                     A(M(_D("-229838.20"), emsq_r), M(_D("109377.94"), eoc)))
            g521 = A(A(_D("-51752.104"), M(_D("218913.95"), em_r)),
                     A(M(_D("-309468.16"), emsq_r), M(_D("146349.42"), eoc)))
            g532 = A(A(_D("-40023.880"), M(_D("170470.89"), em_r)),
                     A(M(_D("-242699.48"), emsq_r), M(_D("115605.82"), eoc)))
        sini2 = M(sinim, sinim)
        f220 = M(_D("0.75"), A(A(1, M(2, cosim)), cosisq))
        f221 = M(_D("1.5"), sini2)
        f321 = M(M(_D("1.875"), sinim), S(S(1, M(2, cosim)), M(3, cosisq)))
        f322 = M(M(_D("-1.875"), sinim), S(A(1, M(2, cosim)), M(3, cosisq)))
        f441 = M(M(35, sini2), f220)
        f442 = M(_D("39.3750"), M(sini2, sini2))
        f522 = M(M(_D("9.84375"), sinim),
                 A(M(sini2, S(S(1, M(2, cosim)), M(5, cosisq))),
                   M(_D("0.33333333"), A(A(-2, M(4, cosim)), M(6, cosisq)))))
        f523 = M(sinim, A(M(M(_D("4.92187512"), sini2),
                             A(A(-2, M(-4, cosim)), M(10, cosisq))),
                          M(_D("6.56250012"), S(A(1, M(2, cosim)), M(3, cosisq)))))
        f542 = M(M(_D("29.53125"), sinim),
                 A(S(_D(2), M(_D(8), cosim)), M(cosisq, A(-12, A(M(_D(8), cosim), M(_D(10), cosisq))))))
        f543 = M(M(_D("29.53125"), sinim),
                 A(S(_D(-2), M(_D(8), cosim)), M(cosisq, A(_D(12), S(M(_D(8), cosim), M(_D(10), cosisq))))))
        xno2 = M(nm, nm)
        ainv2 = M(aonv, aonv)
        temp1 = M(M(3, xno2), ainv2)
        temp = M(temp1, root22)
        sat.d2201 = M(M(temp, f220), g201)
        sat.d2211 = M(M(temp, f221), g211)
        temp1 = M(temp1, aonv)
        temp = M(temp1, root32)
        sat.d3210 = M(M(temp, f321), g310)
        sat.d3222 = M(M(temp, f322), g322)
        temp1 = M(temp1, aonv)
        temp = M(M(2, temp1), root44)
        sat.d4410 = M(M(temp, f441), g410)
        sat.d4422 = M(M(temp, f442), g422)
        temp1 = M(temp1, aonv)
        temp = M(temp1, root52)
        sat.d5220 = M(M(temp, f522), g520)
        sat.d5232 = M(M(temp, f523), g532)
        temp = M(M(2, temp1), root54)
        sat.d5421 = M(M(temp, f542), g521)
        sat.d5433 = M(M(temp, f543), g533)
        sat.xlamo = _mod_pos(ctx, S(A(A(sat.mo, sat.nodeo), sat.nodeo), M(2, theta)))
        sat.xfact = S(A(sat.mdot, A(sat.dmdt, M(2, S(A(sat.nodedot, sat.dnodt), rptim)))),
                      sat.no_unkozai)
    if irez == 1:
        aonv = ctx.power(ctx.divide(nm, xke), _TWO_THIRDS)
        g200 = A(1, M(emsq, A(_D("-2.5"), M(_D("0.8125"), emsq))))
        g310 = A(1, M(2, emsq))
        g300 = A(1, M(emsq, A(-6, M(_D("6.60937"), emsq))))
        f220 = M(M(_D("0.75"), A(1, cosim)), A(1, cosim))
        f311 = S(M(M(M(_D("0.9375"), sinim), sinim), A(1, M(3, cosim))),
                 M(_D("0.75"), A(1, cosim)))
        f330 = A(1, cosim)
        f330 = M(_D("1.875"), M(f330, M(f330, f330)))
        sat.del1 = M(M(M(3, nm), nm), M(aonv, aonv))
        del2 = M(M(M(2, sat.del1), f220), M(g200, q22))
        del3 = M(M(M(3, sat.del1), f330), M(M(g300, q33), aonv))
        sat.del1 = M(M(sat.del1, f311), M(M(g310, q31), aonv))
        sat.del2 = del2
        sat.del3 = del3
        sat.xlamo = _mod_pos(ctx, S(A(A(sat.mo, sat.nodeo), sat.argpo), theta))
        xpidot = A(sat.argpdot, sat.nodedot)
        sat.xfact = S(A(A(A(sat.mdot, xpidot), ctx.minus(rptim)),
                        A(A(sat.dmdt, sat.domdt), sat.dnodt)), sat.no_unkozai)
    if irez != 0:
        sat.xli = sat.xlamo
        sat.xni = sat.no_unkozai
        sat.atime = _D(0)


def _deep_space_init(sat: Sgp4Satellite, epoch_days_1950: Decimal) -> None:
    """Bloque deep-space de sgp4init: dscom → dpper(init) → dsinit."""
    loc = _dscom(sat, epoch_days_1950, _D(0))
    sat.ecco, sat.inclo, sat.nodeo, sat.argpo, sat.mo = _dpper(
        sat, sat.inclo, "y", sat.ecco, sat.inclo, sat.nodeo, sat.argpo, sat.mo, _D(0))
    _dsinit(sat, loc, _D(0))


def _dspace(sat: Sgp4Satellite, t_min: Decimal, em: Decimal, argpm: Decimal,
            inclm: Decimal, xli: Decimal, mm: Decimal, xni: Decimal,
            nodem: Decimal, nm: Decimal):
    """dspace de Vallado: seculares lunisolares + resonancia (Euler-Maclaurin)."""
    ctx = make_context()

    def M(a, b): return ctx.multiply(a, b)
    def A(a, b): return ctx.add(a, b)
    def S(a, b): return ctx.subtract(a, b)

    fasx2, fasx4, fasx6 = _D("0.13130908"), _D("2.8843198"), _D("0.37448087")
    g22, g32, g44 = _D("5.7686396"), _D("0.95240898"), _D("1.8014998")
    g52, g54 = _D("1.0508330"), _D("4.4108898")
    rptim = _D("4.37526908801129966E-3")
    stepp, stepn, step2 = _D(720), _D(-720), _D(259200)
    dndt = _D(0)
    theta = _mod_pos(ctx, A(sat.gsto, M(t_min, rptim)))
    em = A(em, M(sat.dedt, t_min))
    inclm = A(inclm, M(sat.didt, t_min))
    argpm = A(argpm, M(sat.domdt, t_min))
    nodem = A(nodem, M(sat.dnodt, t_min))
    mm = A(mm, M(sat.dmdt, t_min))
    if sat.irez != 0:
        if sat.atime == 0 or M(t_min, sat.atime) <= 0 or ctx.abs(t_min) < ctx.abs(sat.atime):
            sat.atime = _D(0)
            xni = sat.no_unkozai
            xli = sat.xlamo
        delt = stepp if t_min > 0 else stepn
        ft = _D(0)
        xndt = xldot = xnddt = _D(0)
        while True:
            if sat.irez != 2:
                xndt = A(A(M(sat.del1, decimal_sin(S(xli, fasx2))),
                           M(sat.del2, decimal_sin(M(2, S(xli, fasx4))))),
                         M(sat.del3, decimal_sin(M(3, S(xli, fasx6)))))
                xldot = A(xni, sat.xfact)
                xnddt = M(A(A(M(sat.del1, decimal_cos(S(xli, fasx2))),
                              M(M(2, sat.del2), decimal_cos(M(2, S(xli, fasx4))))),
                            M(M(3, sat.del3), decimal_cos(M(3, S(xli, fasx6))))), xldot)
            else:
                xomi = A(sat.argpo, M(sat.argpdot, sat.atime))
                x2omi = M(2, xomi)
                x2li = M(2, xli)
                xndt = A(A(A(M(sat.d2201, decimal_sin(S(A(x2omi, xli), g22))),
                             M(sat.d2211, decimal_sin(S(xli, g22)))),
                           A(M(sat.d3210, decimal_sin(S(A(xomi, xli), g32))),
                             M(sat.d3222, decimal_sin(S(A(M(ctx.minus(1), xomi), xli), g32))))),
                         A(A(M(sat.d4410, decimal_sin(S(A(x2omi, x2li), g44))),
                             M(sat.d4422, decimal_sin(S(x2li, g44)))),
                           A(A(M(sat.d5220, decimal_sin(S(A(xomi, xli), g52))),
                               M(sat.d5232, decimal_sin(S(A(M(ctx.minus(1), xomi), xli), g52)))),
                             A(M(sat.d5421, decimal_sin(S(A(xomi, x2li), g54))),
                               M(sat.d5433, decimal_sin(S(A(M(ctx.minus(1), xomi), x2li), g54)))))))
                xldot = A(xni, sat.xfact)
                xnddt = A(A(A(M(sat.d2201, decimal_cos(S(A(x2omi, xli), g22))),
                              M(sat.d2211, decimal_cos(S(xli, g22)))),
                            A(M(sat.d3210, decimal_cos(S(A(xomi, xli), g32))),
                              M(sat.d3222, decimal_cos(S(A(M(ctx.minus(1), xomi), xli), g32))))),
                          A(A(M(sat.d5220, decimal_cos(S(A(xomi, xli), g52))),
                              M(sat.d5232, decimal_cos(S(A(M(ctx.minus(1), xomi), xli), g52)))),
                            M(2, A(A(M(sat.d4410, decimal_cos(S(A(x2omi, x2li), g44))),
                                     M(sat.d4422, decimal_cos(S(x2li, g44)))),
                                   A(M(sat.d5421, decimal_cos(S(A(xomi, x2li), g54))),
                                     M(sat.d5433, decimal_cos(S(A(M(ctx.minus(1), xomi), x2li), g54))))))))
                xnddt = M(xnddt, xldot)
            if ctx.abs(S(t_min, sat.atime)) >= stepp:
                xli = A(A(xli, M(xldot, delt)), M(xndt, step2))
                xni = A(A(xni, M(xndt, delt)), M(xnddt, step2))
                sat.atime = A(sat.atime, delt)
                continue
            ft = S(t_min, sat.atime)
            break
        sat.xli = xli
        sat.xni = xni
        nm = A(A(xni, M(xndt, ft)), M(M(xnddt, M(ft, ft)), _D("0.5")))
        xl = A(A(xli, M(xldot, ft)), M(M(xndt, M(ft, ft)), _D("0.5")))
        if sat.irez != 1:
            mm = S(A(xl, M(2, theta)), M(2, nodem))
        else:
            mm = S(A(A(xl, theta), ctx.minus(nodem)), argpm)
        dndt = S(nm, sat.no_unkozai)
        nm = A(sat.no_unkozai, dndt)
    return em, argpm, inclm, mm, nodem, dndt, nm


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
    if sat.method == "d":
        em, argpm, inclm, mm, nodem, _dndt, nm = _dspace(
            sat, t, sat.ecco, argpm, sat.inclo, sat.xli, mm, sat.xni, nodem,
            sat.no_unkozai)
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
    if sat.method == "d":
        ep, xincp, nodep, argpp, mp = _dpper(sat, sat.inclo, "n", ep, xincp, nodep,
                                             argpp, mp, t)
        if xincp < 0:
            xincp = ctx.minus(xincp)
            nodep = ctx.add(nodep, decimal_pi())
            argpp = ctx.subtract(argpp, decimal_pi())
        if ep < 0 or ep > 1:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "SGP4: excentricidad perturbada fuera de [0, 1]")
        sinip = decimal_sin(xincp)
        cosip = decimal_cos(xincp)
        sat.aycof = ctx.minus(ctx.multiply(_D("0.5"), ctx.multiply(const.j3oj2, sinip)))
        if ctx.abs(ctx.add(cosip, 1)) > _TEMP4:
            sat.xlcof = ctx.minus(ctx.divide(
                ctx.multiply(ctx.multiply(ctx.multiply(_D("0.25"), const.j3oj2), sinip),
                             ctx.add(3, ctx.multiply(5, cosip))), ctx.add(1, cosip)))
        else:
            sat.xlcof = ctx.minus(ctx.divide(
                ctx.multiply(ctx.multiply(ctx.multiply(_D("0.25"), const.j3oj2), sinip),
                             ctx.add(3, ctx.multiply(5, cosip))), _TEMP4))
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
