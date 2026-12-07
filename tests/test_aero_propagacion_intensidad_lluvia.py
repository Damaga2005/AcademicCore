"""AE-A03: intensidad de lluvia R_p, Rec. ITU-R P.837-7 Anexo 1 (con MT_ii y T_ii como datos).

Regla 11, hoja «P.837-7 Rp» de «Validation examples for Study Group 3», v8.3.0 (SHA-256 en
``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``). 8 emplazamientos × 5 probabilidades = 40 casos.

Qué se transcribe: p, las doce MT_ii (columna «Input values») y las doce T_ii (columna
«Intermediate results»; la hoja las da en °C pese al rótulo, y el motor acepta °C para que el
test no sume 273,15). P.837-7 pasos 2 y 3 admiten MT_ii y T_ii de datos locales; aquí hacen
ese papel. **No se valida la lectura de los mapas** (P.837-7 y P.1510 no están en el motor).

Comparaciones y tolerancias:
- r_ii (12 por emplazamiento) y P0_anual: 1E-12 relativa (la de las demás hojas).
- «Actual P» = P(R > R_p oficial) con R_p oficial como dato: 1E-12 relativa. Es la comprobación
  exacta de las ecs. (4)-(5): no depende del criterio de parada de la hoja.
- R_p: la hoja para su bisección cuando |P/p − 1| < 1E-5 (paso 8), así que su R_p solo está
  determinado a ese nivel; el motor resuelve a 1E-40. Tolerancia 2E-5 relativa, elegida tras
  leer ese criterio (y tras una primera medida de 8,9E-6): no es una tolerancia ciega. Además
  se exige el criterio de la propia Recomendación sobre el motor: |P(R > R_p)/p − 1| < 1E-30.
- p > P0_anual (emplazamiento 23° N, 30° E): R_p = 0 exacto.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.rain_rate import (
    exceedance_probability_percent,
    monthly_rain_parameters,
    rain_rate_exceeded,
)

SITES = {
    (3.133, 101.7): dict(
        mt=(152.763416, 149.898704000001, 221.929184000001, 263.519096000001, 211.805984, 129.48012, 140.308016, 158.009704000001, 195.683696, 268.214608, 282.333768, 236.404568),
        t_c=(25.9582781333334, 26.4754069333334, 26.793256, 26.9734941333334, 27.1235240000001, 26.9777653333333, 26.5016453333334, 26.3638464000001, 26.2731144000001, 26.2296664, 26.0075176, 25.803972),
        r=(5.8128250908363, 6.08440641016379, 6.257590736026, 6.35797717016126, 6.44276572921438, 6.36037551415835, 6.09851941408462, 6.02476441219822, 5.97668903350767, 5.95380364215654, 5.83815337462572, 5.73416112721203),
        p0_annual=4.53654368497507,
        cases=((0.01, 99.15117186, 0.00999993145885572), (0.1, 34.64798123, 0.100000112237966), (0.15, 27.7636201, 0.150000340655871), (0.3, 18.26254364, 0.299999810180045), (0.35, 16.49493229, 0.35000109811631)),
    ),
    (22.9, -43.23): dict(
        mt=(59.598962, 36.7802, 42.961966, 36.475464, 31.429894, 18.750096, 21.15719, 34.66356, 63.1970519999999, 94.937566, 103.11694, 83.85467),
        t_c=(22.7885626666667, 22.380848, 22.4719706666667, 22.75624, 23.594776, 24.834576, 25.5370186666667, 26.135736, 26.425832, 25.97856, 24.9148186666667, 23.7084533333334),
        r=(4.39374009945219, 4.23837363149826, 4.27261370829614, 4.38121784166251, 4.71792677530642, 5.26375052684026, 5.60057621536747, 5.90462669140032, 6.05783033462106, 5.82324454159698, 5.30117889079438, 4.76552242516226),
        p0_annual=1.41773352895029,
        cases=((0.01, 50.639304, 0.0100000938599871), (0.1, 14.58963041, 0.10000018637655), (0.15, 11.00510082, 0.149999944632808), (0.3, 6.23796236, 0.300002892038198), (0.35, 5.38239642, 0.350000487121473)),
    ),
    (23, 30): dict(
        mt=(0, 0, 0.0125, 0, 0.24, 0, 0.012, 0.0525, 0, 0.04, 0, 0.0125),
        t_c=(14.8136666666667, 16.9016666666666, 21.6166666666667, 27.29, 31.4096666666667, 33.1423333333333, 33.5706666666667, 33.4703333333333, 31.3053333333334, 27.495, 20.9703333333333, 16.1303333333334),
        r=(2.17275838707805, 2.61265751017361, 3.96181560557126, 6.53817281130245, 9.40671980218412, 10.9618248998015, 11.3843613983469, 11.2839478677692, 9.32045710518693, 6.65760120193554, 3.74204095740135, 2.44063724969799),
        p0_annual=0.00051911114208747,
        cases=((0.01, 0, None), (0.1, 0, None), (0.15, 0, None), (0.3, 0, None), (0.35, 0, None)),
    ),
    (25.78, -80.22): dict(
        mt=(48.76188, 59.652344, 58.450908, 73.241692, 137.30782, 214.53676, 156.401124, 170.070024, 221.88794, 163.864036, 71.3967120000001, 49.6538480000001),
        t_c=(19.9671685333333, 20.7080981333334, 21.8076005333334, 23.6089082666667, 25.6561701333334, 27.3152341333334, 28.0047290666666, 28.0800464000001, 27.4244101333333, 25.8058208, 23.3122677333333, 21.2054101333334),
        r=(3.42482960898676, 3.65638810998496, 4.02917591266557, 4.72381785265664, 5.65981135727167, 6.55275724008206, 6.96409954735255, 7.01056878542393, 6.61623286635394, 5.7350972999238, 4.60169162581408, 3.82052731839279),
        p0_annual=2.90785192041972,
        cases=((0.01, 78.2994993, 0.0100000190421671), (0.1, 25.33888119, 0.0999990948764226), (0.15, 19.86683577, 0.150000094769236), (0.3, 12.43676554, 0.300000607988134), (0.35, 11.07566126, 0.349999458773872)),
    ),
    (28.717, 77.3): dict(
        mt=(20.3420240000003, 15.2622960000001, 11.2070400000002, 6.148592, 7.60576799999993, 35.6038160000002, 202.382688000002, 194.549632000001, 118.702640000001, 22.8652720000005, 2.54609600000001, 4.38997440000007),
        t_c=(13.9978260444445, 17.3494525333334, 22.7751272, 29.1679359111112, 32.8467294222222, 33.2921409777778, 30.4438097777777, 29.4899574222222, 28.6042050666667, 25.3408868444445, 19.9831423111111, 15.3047920000001),
        r=(2.021740510965, 2.71803012307264, 4.38853066910583, 7.71741513373783, 10.6794031566814, 11.1077913790078, 8.63772418115746, 7.94000559695213, 7.34266640553891, 5.5044180310009, 3.42966368672639, 2.26905597143999),
        p0_annual=1.07089363348834,
        cases=((0.01, 63.61888808, 0.0100000967611481), (0.1, 16.53857378, 0.0999993960176978), (0.15, 12.04651363, 0.149999524465593), (0.3, 6.21600589, 0.299998332133078), (0.35, 5.19609765, 0.350002214835096)),
    ),
    (33.94, 18.43): dict(
        mt=(57.9861528, 37.143206, 23.3665352, 10.4798612, 6.2422652, 1.6069328, 0.899729199999999, 2.5183316, 15.2594936, 36.8104436, 50.3583452, 65.4305276),
        t_c=(15.0418072888889, 14.6263754666667, 15.4108474666667, 16.9806218666667, 19.5857006222222, 23.0811992888889, 25.8078353777778, 26.7154039111111, 25.3908881777778, 23.1098570666667, 19.8604997333333, 16.6729701333334),
        r=(2.21697204991867, 2.13712120799116, 2.29040480134143, 2.63093593211748, 3.31139021162612, 4.5087530828844, 5.73611759117187, 6.21472145100396, 5.5287744132434, 4.52017684812016, 3.39272307611263, 2.56042690039504),
        p0_annual=1.27567390907754,
        cases=((0.01, 27.13586832, 0.0099999129604378), (0.1, 7.43193175, 0.100000296341637), (0.15, 5.53031864, 0.149998709832479), (0.3, 3.03506603, 0.299999202084426), (0.35, 2.59276061, 0.350002111295256)),
    ),
    (41.9, 12.49): dict(
        mt=(72.619568, 69.507974, 65.0240719999999, 67.981612, 48.1683000000001, 33.4375600000001, 20.5473800000001, 34.4276000000001, 72.2045, 98.5046399999999, 112.239674, 94.1210739999998),
        t_c=(6.87120888888893, 7.26154044444445, 9.76435288888894, 12.5607191111112, 17.0685253333334, 21.1408586666666, 24.0412444444444, 24.1227253333334, 20.2295244444445, 16.3049422222223, 11.4519146666667, 7.9603377777778),
        r=(1.07753765031314, 1.11532379407346, 1.39116719006642, 1.78079917327155, 2.6514363889465, 3.79881266013897, 4.90763729933444, 4.94307391022078, 3.50509543452889, 2.47855849211568, 1.61470908100729, 1.18631108706361),
        p0_annual=5.26971907186596,
        cases=((0.01, 33.936232, 0.0100000956783372), (0.1, 11.19798305, 0.0999990306614571), (0.15, 8.88472572, 0.150000486656348), (0.3, 5.75356253, 0.299998680001268), (0.35, 5.18058827, 0.350001277271477)),
    ),
    (51.5, -0.14): dict(
        mt=(56.09048, 39.23571, 46.9909099999999, 47.42768, 51.38205, 52.4694, 49.1301, 55.873, 59.6174, 62.3452, 64.5852100000001, 62.14263),
        t_c=(4.76207555555556, 4.72777777777782, 6.63464888888893, 8.79631555555557, 11.9751733333334, 14.9459022222223, 17.1709466666667, 16.9950977777778, 14.5910977777778, 11.3721066666667, 7.74769777777783, 5.43826666666666),
        r=(0.894439522548172, 0.891734815680745, 1.0552632234109, 1.27719389688813, 1.69106506281362, 2.19827707541327, 2.67552421787899, 2.63430100500735, 2.13047439069669, 1.60337015109857, 1.16424458704156, 0.949470979145825),
        p0_annual=5.36150960371045,
        cases=((0.01, 26.48052, 0.00999994463565681), (0.1, 8.9924712, 0.100000363237166), (0.15, 7.17369312, 0.150000185706428), (0.3, 4.69033625, 0.299998262073314), (0.35, 4.23258601, 0.349998750334958)),
    ),
}
TOL = D("1E-12")
TOL_RP = D("2E-5")


def _d(x):
    return D(repr(x))


def _rel(got, official):
    o = _d(official)
    return abs(got - o) / abs(o)


@pytest.mark.parametrize("site", list(SITES), ids=[f"{k[0]},{k[1]}" for k in SITES])
def test_p837_parametros_mensuales(site):
    s = SITES[site]
    par = monthly_rain_parameters(monthly_total_mm=[_d(x) for x in s["mt"]],
                                  monthly_temperature_c=[_d(x) for x in s["t_c"]])
    assert max(_rel(g, o) for g, o in zip(par.r_mm_h, s["r"])) <= TOL
    assert _rel(par.p0_annual_percent, s["p0_annual"]) <= TOL


CASES = [(site, p, rp, actual) for site, s in SITES.items() for p, rp, actual in s["cases"]]


@pytest.mark.parametrize("site, p, rp, actual", CASES, ids=[f"{c[0][0]},{c[0][1]}-p{c[1]}" for c in CASES])
def test_p837_rp_hoja_oficial(site, p, rp, actual):
    s = SITES[site]
    res = rain_rate_exceeded(probability_percent=_d(p), monthly_total_mm=[_d(x) for x in s["mt"]],
                             monthly_temperature_c=[_d(x) for x in s["t_c"]])
    if rp == 0:
        assert res.rain_rate_mm_h == 0
        assert _d(p) > res.parameters.p0_annual_percent
        return
    assert _rel(res.rain_rate_mm_h, rp) <= TOL_RP
    assert abs(exceedance_probability_percent(res.parameters, res.rain_rate_mm_h) / _d(p) - 1) < D("1E-30")
    assert _rel(exceedance_probability_percent(res.parameters, _d(rp)), actual) <= TOL


# ---------------- Propiedades, ramas sin caso oficial y dominio ----------------

MT = [D(100)] * 12


def test_kelvin_y_celsius_dan_lo_mismo():
    tc = [D(x) for x in ("5", "6", "9", "12", "15", "18", "21", "21", "18", "13", "9", "6")]
    a = monthly_rain_parameters(monthly_total_mm=MT, monthly_temperature_c=tc)
    b = monthly_rain_parameters(monthly_total_mm=MT, monthly_temperature_k=[t + D("273.15") for t in tc])
    assert a == b


def test_rama_t_bajo_cero_usa_r_constante():
    # ec. (1): t < 0 → r = 0,5874; en t = 0 las dos ramas coinciden
    par = monthly_rain_parameters(monthly_total_mm=[D(10)] * 12, monthly_temperature_c=[D(-5)] * 6 + [D(0)] * 6)
    assert all(r == D("0.5874") for r in par.r_mm_h)


def test_rama_p0_mensual_tope_70():
    # mucha lluvia y frío: P0 > 70 % → P0 = 70 y r = 100·MT/(70·24·N)  (paso 6b)
    par = monthly_rain_parameters(monthly_total_mm=[D(1000)] * 12, monthly_temperature_c=[D(-10)] * 12)
    assert all(p0 == 70 for p0 in par.p0_percent)
    assert abs(par.r_mm_h[0] - D(100) * 1000 / (70 * 24 * 31)) < D("1E-20")
    assert abs(par.p0_annual_percent - 70) < D("1E-40")


def test_sin_lluvia():
    par = monthly_rain_parameters(monthly_total_mm=[D(0)] * 12, monthly_temperature_c=[D(20)] * 12)
    assert par.p0_annual_percent == 0
    assert rain_rate_exceeded(probability_percent=D("0.01"), monthly_total_mm=[D(0)] * 12,
                              monthly_temperature_c=[D(20)] * 12).rain_rate_mm_h == 0


def test_rp_decrece_con_p():
    s = SITES[(41.9, 12.49)]
    vals = [rain_rate_exceeded(probability_percent=D(p), monthly_total_mm=[_d(x) for x in s["mt"]],
                               monthly_temperature_c=[_d(x) for x in s["t_c"]]).rain_rate_mm_h
            for p in ("0.001", "0.01", "1")]
    assert vals[0] > vals[1] > vals[2] > 0


def test_segunda_transcripcion_float():
    """Ecs. (1)-(5) re-escritas en float (scipy para Q) en un emplazamiento: P(R > R_p oficial)."""
    stats = pytest.importorskip("scipy.stats")
    import math
    s = SITES[(51.5, -0.14)]
    n = (31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    tot = 0.0
    for mt, t, ni in zip(s["mt"], s["t_c"], n):
        r = 0.5874 * math.exp(0.0883 * t) if t >= 0 else 0.5874
        p0 = 100 * mt / (24 * ni * r)
        if p0 > 70:
            p0, r = 70, 100 * mt / (70 * 24 * ni)
        rp = s["cases"][0][1]
        tot += ni * p0 * stats.norm.sf((math.log(rp) + 0.7938 - math.log(r)) / 1.26)
    assert abs(tot / 365.25 - s["cases"][0][2]) / s["cases"][0][2] < 1e-9


@pytest.mark.parametrize("kw", [
    dict(probability_percent=0, monthly_total_mm=MT, monthly_temperature_c=[D(10)] * 12),
    dict(probability_percent=100, monthly_total_mm=MT, monthly_temperature_c=[D(10)] * 12),
    dict(probability_percent=D("0.01"), monthly_total_mm=MT[:11], monthly_temperature_c=[D(10)] * 12),
    dict(probability_percent=D("0.01"), monthly_total_mm=MT, monthly_temperature_c=[D(10)] * 12,
         monthly_temperature_k=[D(283)] * 12),
    dict(probability_percent=D("0.01"), monthly_total_mm=MT),
    dict(probability_percent=D("0.01"), monthly_total_mm=[D(-1)] + MT[1:], monthly_temperature_c=[D(10)] * 12),
    dict(probability_percent=D("0.01"), monthly_total_mm=MT, monthly_temperature_k=[D(0)] * 12),
    dict(probability_percent=0.01, monthly_total_mm=MT, monthly_temperature_c=[D(10)] * 12),
])
def test_dominio(kw):
    with pytest.raises(ControlError):
        rain_rate_exceeded(**kw)
