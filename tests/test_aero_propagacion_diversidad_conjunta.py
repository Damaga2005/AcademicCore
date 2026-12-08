"""AE-A03 diversidad de emplazamiento: P.618-14 §2.2.4.1, probabilidad conjunta de corte.

Regla 11, hoja «P.618-14 SD-JP» de «Validation examples for Study Group 3», v8.3.0
(SHA-256 en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``).

Se transcriben las entradas de la hoja: P0 de cada emplazamiento (columna de entrada, de
P.837), la separación (columna de entrada), la CDF de atenuación por lluvia de cada
emplazamiento (tabla «Input distributions», calculada por la UIT con P.618 §2.2.1.1 y el
mapa de R0,01) y los umbrales a1, a2. El motor (``site_diversity_rain_outage``) calcula
ρA, ρR, R1, R2, σlnA, mlnA (ajuste), Pr, Pa y P(A1 ≥ a1, A2 ≥ a2). 12 filas × 11 valores.

Tolerancia 1E-10 relativa, fijada antes de ejecutar: la hoja es doble precisión y su
integral bivariante es numérica (la nota de la hoja dice que su implementación cambió entre
versiones). Se registra la discrepancia medida en el catálogo.

Separación C-D, P0 de C y D: de las filas 24-25 de la hoja.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.site_diversity import bivariate_normal_upper, site_diversity_rain_outage

P = (5, 3, 2, 1, 0.5, 0.3, 0.2, 0.1, 0.05, 0.03, 0.02, 0.01, 0.005, 0.003, 0.002, 0.001)
CDF = {
    "A14.5": (0.462120775693523, 0.684380102970187, 0.923292919795355, 1.50222294880179, 2.56327439384025, 3.57356697132501, 4.53587011165699, 6.55539584990692, 9.09721238009105, 11.320463977801, 13.2917631801491, 17.0420829378744, 21.1596396998816, 24.3173210184621, 26.8244167341603, 30.9358784186855),
    "A18": (0.792991720285117, 1.16304857007433, 1.55702715942767, 2.50020040645813, 4.21036042277999, 5.81317528989162, 7.32197613400494, 10.4436033162145, 14.3035396990721, 17.6273381922193, 20.5381494856705, 25.9887347493535, 31.8459696426472, 36.2450959822331, 39.6752817560025, 45.1581280466011),
    "A29": (2.23924414107439, 3.22353285252548, 4.25208816145167, 6.65720381412892, 10.9306821576253, 14.8129946322693, 18.3835583963683, 25.5659889579602, 34.1402513926038, 41.2963227196184, 47.4086706965582, 58.4914737206542, 69.8832128823341, 78.0672886372921, 84.1999211757545, 93.4412319249026),
    "B14.5": (0.47158810655822, 0.698146417433033, 0.941592661417397, 1.53124002670806, 2.61789160409511, 3.6503206039038, 4.63204391049323, 6.68836841820204, 9.27085540436225, 11.5256613104308, 13.5222448278045, 17.3143127951947, 21.4684945177857, 24.6475341056538, 27.1670213915576, 31.288341782787),
    "B18": (0.809144915496171, 1.18630999631545, 1.58771173877293, 2.54821942150433, 4.29962090953056, 5.93741938601028, 7.47646489762875, 10.6543945655532, 14.575160762086, 17.9451713651709, 20.8923583280082, 26.4015173733356, 32.3080076347502, 36.7341735054535, 40.1786865960229, 45.6689699057983),
    "B29": (2.28392622985874, 3.28668882412516, 4.33417458780786, 6.78245376193213, 11.1582339077332, 15.1240343975004, 18.7646546738312, 26.0728393398712, 34.776684936068, 42.0268724961657, 48.2104600693706, 59.4015766776421, 70.8752389634049, 79.0968644592983, 85.2430692008889, 94.4712872035659),
    "C29": (2.24712812083585, 3.23467810875496, 4.26657579548903, 6.67931387629476, 10.9627505417549, 14.8545453013655, 18.4341561227026, 25.6354362224216, 34.2329151225108, 41.4087430577793, 47.5381705185818, 58.6523440835441, 70.0768370042413, 78.2847885738674, 84.4355412117147, 93.704677928888),
    "D29": (2.23925810712218, 3.22355259637233, 4.25211382697075, 6.65724298481055, 10.9187358332199, 14.7932713563507, 18.3589168610486, 25.5363691540976, 34.1111071496841, 41.2718096835818, 47.3908142367036, 58.4917588032106, 69.9106342476589, 78.1203293937086, 84.2763411214141, 93.5625122266278),
}
P0 = {"A": 2.89548140636632, "B": 2.85807179944071, "C": 2.9447490817286, "D": 2.98252663619718}
SEPARATION = {("A", "B"): 44.0256567527829, ("C", "D"): 10.3424901031739}

# (fila, emplazamiento 1, emplazamiento 2, f GHz, a1 dB, a2 dB,
#  oficiales (ρA, ρR, R1, R2, σlnA1, σlnA2, mlnA1, mlnA2, Pr, Pa, P %))
CASES = (
    (43, "A", "B", "14.5", 9, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.956471358548657, 0.949589535299528, 0.164887502901214, 0.202596564670291, 0.00824539953969073, 0.00120077118520966, 0.000990083817780164)),
    (44, "A", "B", "14.5", 9, 3, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.956471358548657, 0.949589535299528, 0.164887502901214, 0.202596564670291, 0.00824539953969073, 0.0066325209909238, 0.00546877855255522)),
    (45, "A", "B", "14.5", 3, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.956471358548657, 0.949589535299528, 0.164887502901214, 0.202596564670291, 0.00824539953969073, 0.0067703938963716, 0.00558246027166673)),
    (46, "A", "B", "18", 9, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.924246478932048, 0.917578261999311, 0.684400214322564, 0.721413270143775, 0.00824539953969073, 0.00715992911284973, 0.00590364762113094)),
    (47, "A", "B", "18", 9, 3, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.924246478932048, 0.917578261999311, 0.684400214322564, 0.721413270143775, 0.00824539953969073, 0.0286855572904999, 0.023652388087886)),
    (48, "A", "B", "18", 3, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.924246478932048, 0.917578261999311, 0.684400214322564, 0.721413270143775, 0.00824539953969073, 0.0294364867610676, 0.0242715594389819)),
    (49, "A", "B", "29", 9, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.862296724994299, 0.856050276231963, 1.68312185496126, 1.71861655446361, 0.00824539953969073, 0.112537278375831, 0.0927914823318128)),
    (50, "A", "B", "29", 9, 3, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.862296724994299, 0.856050276231963, 1.68312185496126, 1.71861655446361, 0.00824539953969073, 0.237583512884536, 0.195897098777626)),
    (51, "A", "B", "29", 3, 9, (0.276202830284568, 0.634885627406846, 1.89638141095918, 1.90207434425658, 0.862296724994299, 0.856050276231963, 1.68312185496126, 1.71861655446361, 0.00824539953969073, 0.244733274329227, 0.201792362750121)),
    (52, "C", "D", "29", 9, 9, (0.725868137909962, 0.889099057387514, 1.88897647034785, 1.8833678607621, 0.868759366323289, 0.873867949435742, 1.66671337376828, 1.64822874598418, 0.0172848550104322, 0.169112409319819, 0.292308347555795)),
    (53, "C", "D", "29", 9, 3, (0.725868137909962, 0.889099057387514, 1.88897647034785, 1.8833678607621, 0.868759366323289, 0.873867949435742, 1.66671337376828, 1.64822874598418, 0.0172848550104322, 0.264641332038381, 0.457428705405107)),
    (54, "C", "D", "29", 3, 9, (0.725868137909962, 0.889099057387514, 1.88897647034785, 1.8833678607621, 0.868759366323289, 0.873867949435742, 1.66671337376828, 1.64822874598418, 0.0172848550104322, 0.25964312836662, 0.448789382827207)),
)


def _d(x):
    return D(repr(x))


def _cdf(site, f):
    return tuple((_d(p), _d(a)) for p, a in zip(P, CDF[site + f]))


def _rel(x, ref):
    ref = _d(ref)
    return abs(x - ref) / abs(ref)


@pytest.mark.parametrize("case", CASES, ids=[f"fila{c[0]}" for c in CASES])
def test_hoja_sd_jp(case):
    _, s1, s2, f, a1, a2, official = case
    r = site_diversity_rain_outage(separation_km=_d(SEPARATION[(s1, s2)]), rain_probability_1_percent=_d(P0[s1]),
                                   rain_probability_2_percent=_d(P0[s2]), cdf_1=_cdf(s1, f), cdf_2=_cdf(s2, f),
                                   a1_db=_d(a1), a2_db=_d(a2))
    got = (r.rho_a, r.rho_r, r.r1, r.r2, r.sigma_ln_a1, r.sigma_ln_a2, r.m_ln_a1, r.m_ln_a2, r.pr, r.pa,
           r.probability_percent)
    names = ("ρA", "ρR", "R1", "R2", "σ1", "σ2", "m1", "m2", "Pr", "Pa", "P")
    for name, g, o in zip(names, got, official):
        assert _rel(g, o) < D("1E-10"), (name, g, o)


def test_bivariante_contra_scipy():
    """Oráculo independiente: scipy (integración de Genz en float). Tolerancia 1E-9 absoluta."""
    from scipy.stats import multivariate_normal
    for h, k, rho in ((0, 0, 0.5), (1.9, 1.9, 0.63), (-1, 2, -0.4), (0.5, -0.3, 0.9), (2.5, 1.0, 0.27)):
        ref = multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf([-h, -k])   # P(X>h,Y>k) = Φ2(−h,−k)
        got = float(bivariate_normal_upper(D(repr(h)), D(repr(k)), D(repr(rho))))
        assert abs(got - ref) < 1e-9, (h, k, rho, got, ref)


def test_bivariante_identidades():
    # ρ = 0: producto; h = k = 0: 1/4 + asin(ρ)/(2π) (fórmula de Sheppard)
    from academic_core.domain.circuits.math import decimal_pi
    from academic_core.domain.circuits.math.trig import decimal_asin
    assert bivariate_normal_upper(D(0), D(0), D(0)) == D("0.25") or abs(bivariate_normal_upper(D(0), D(0), D(0)) - D("0.25")) < D("1E-45")
    for rho in (D("0.3"), D("-0.7"), D("0.95")):
        exact = D("0.25") + decimal_asin(rho) / (2 * decimal_pi())
        assert abs(bivariate_normal_upper(D(0), D(0), rho) - exact) < D("1E-24")
    # simetría en (h, k)
    assert abs(bivariate_normal_upper(D("0.4"), D("1.3"), D("0.6")) - bivariate_normal_upper(D("1.3"), D("0.4"), D("0.6"))) < D("1E-40")


def test_propiedades():
    base = dict(separation_km=_d(SEPARATION[("A", "B")]), rain_probability_1_percent=_d(P0["A"]),
                rain_probability_2_percent=_d(P0["B"]), cdf_1=_cdf("A", "29"), cdf_2=_cdf("B", "29"))
    ps = [site_diversity_rain_outage(a1_db=D(a), a2_db=D(a), **base).probability_percent for a in (3, 6, 9, 12)]
    assert ps == sorted(ps, reverse=True)       # umbral mayor ⇒ menos probable
    near = site_diversity_rain_outage(**{**base, "separation_km": D(1)}, a1_db=D(9), a2_db=D(9)).probability_percent
    far = site_diversity_rain_outage(**{**base, "separation_km": D(200)}, a1_db=D(9), a2_db=D(9)).probability_percent
    assert near > far                           # más separación ⇒ menos correlación ⇒ menos corte conjunto


@pytest.mark.parametrize("kw, status", [
    (dict(separation_km=-1), ControlStatus.INVALID),
    (dict(rain_probability_1_percent=0), ControlStatus.INVALID),
    (dict(a1_db=0), ControlStatus.INVALID),
    (dict(cdf_1=((D(5), D(1)), (D("0.001"), D(30)))), ControlStatus.INVALID),
])
def test_dominio(kw, status):
    base = dict(separation_km=D(10), rain_probability_1_percent=_d(P0["A"]), rain_probability_2_percent=_d(P0["B"]),
                cdf_1=_cdf("A", "29"), cdf_2=_cdf("B", "29"), a1_db=D(9), a2_db=D(9))
    base.update(kw)
    with pytest.raises(ControlError) as e:
        site_diversity_rain_outage(**base)
    assert e.value.status == status
    with pytest.raises(ControlError):
        bivariate_normal_upper(D(0), D(0), D(1))
