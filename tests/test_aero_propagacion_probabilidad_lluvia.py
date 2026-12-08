"""AE-A03: probabilidad de atenuación por lluvia no nula en trayecto oblicuo, P.618-14 §2.2.1.2.

Regla 11, hoja «P.618-14 PofA» de «Validation examples for Study Group 3», v8.3.0
(SHA-256 en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``).

Se transcriben las columnas de entrada de la hoja: elevación θ, P0 anual (de P.837, mapa) y
L_S (ec. 2 de P.618, con la altura de lluvia de P.839: dato de la hoja). Lat/lon, h_s y
longitud del satélite son datos auxiliares que el motor no usa (no lee mapas). El motor
(``rain_attenuation_probability``) calcula α, d, ρ, c_B y P(A > 0). Las 30 filas de la hoja
repiten 8 casos distintos; se cuentan una vez.

Tolerancia 1E-12 relativa (la de las demás hojas de P.618), fijada antes de ejecutar. Para
c_B la hoja usa una integral numérica en doble precisión: si no llegara a 1E-12 se
registraría la discrepancia, no se aflojaría en silencio.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.rain_probability import rain_attenuation_probability
from academic_core.domain.circuits.satcom.site_diversity import bivariate_normal_upper

# (lat, lon) solo para identificar la fila; entradas θ, P0, Ls; oficiales α, ρ, d, cB, P(A>0)
CASES = (
    ((3.133, 101.7), "85.8045956575008", "4.53654368497509", "4.91990657956101",
     (1.69155488985387, 0.993004881892495, 0.359931524000707, 0.0408684212347812, 5.01016846154594)),
    ((9.05, 38.7), "20.1433580862612", "4.71246675511815", "6.51637243612819",
     (1.67339615086914, 0.891210431422739, 6.1177914896264, 0.0291269766166048, 6.98476629059674)),
    ((22.9, -43.23), "22.2783346840557", "1.41773352895029", "10.9699545110118",
     (2.19234408779695, 0.830076633393259, 10.1510818130555, 0.00624295515756774, 2.58290138597906)),
    ((25.78, -80.22), "52.6789848590306", "2.90785192041971", "5.7350988942638",
     (1.8945123369279, 0.93562160452934, 3.47707648004973, 0.0197204559290942, 4.03804314528601)),
    ((28.717, 77.3), "48.2411705405115", "1.07089363348834", "6.76826621676189",
     (2.30053599117867, 0.917851387535076, 4.50764247693946, 0.0062684710505637, 1.64474909416653)),
    ((33.94, 18.43), "46.3596926118634", "1.27567390907754", "3.54200696519546",
     (2.23353813876935, 0.954012872540538, 2.44444110684926, 0.00883325949736679, 1.7446798500145)),
    ((41.9, 12.49), "40.2320359963616", "5.26971907186597", "4.64691387449871",
     (1.61924582693425, 0.934386881184579, 3.54761675033005, 0.0372964667432075, 7.09350078622592)),
    ((51.5, -0.14), "31.076991235657", "5.36150960371045", "4.69081739209847",
     (1.61076848674895, 0.926230316999199, 4.01756521935821, 0.0370763424237103, 7.34194156893837)),
)
TOL = D("1E-12")


def _rel(got, official):
    o = D(repr(official))
    return abs(got - o) / abs(o)


@pytest.mark.parametrize("site, th, p0, ls, official", CASES, ids=[f"{c[0][0]}N" for c in CASES])
def test_pofa_hoja_oficial(site, th, p0, ls, official):
    r = rain_attenuation_probability(rain_probability_percent=D(p0), elevation_deg=D(th), slant_path_km=D(ls))
    got = (r.alpha, r.rho, r.horizontal_distance_km, r.c_b, r.probability_percent)
    names = ("α", "ρ", "d", "cB", "P(A>0)")
    errs = {n: _rel(g, o) for n, g, o in zip(names, got, official)}
    assert all(e <= TOL for e in errs.values()), errs


# ---------------- Propiedades y dominio (no oficiales) ----------------

def test_theta_90_devuelve_p0():
    r = rain_attenuation_probability(rain_probability_percent=D("3.7"), elevation_deg=90, slant_path_km=5)
    assert r.probability_percent == D("3.7")


def test_extremos_p0():
    assert rain_attenuation_probability(rain_probability_percent=0, elevation_deg=30,
                                        slant_path_km=5).probability_percent == 0
    assert rain_attenuation_probability(rain_probability_percent=100, elevation_deg=30,
                                        slant_path_km=5).probability_percent == 100


def test_cotas_p0_y_2p0():
    # ρ ∈ (0, 1): p² < c_B < p ⇒ la base de (14) es < 1 ⇒ P0 < P(A > 0) < 100
    for p0, th, ls in [(D("0.5"), 10, 20), (D(5), 30, 5), (D(20), 60, 3), (D("0.01"), 5, 50)]:
        r = rain_attenuation_probability(rain_probability_percent=p0, elevation_deg=th, slant_path_km=ls)
        assert p0 < r.probability_percent < 100
        assert r.c_b < p0 / 100


def test_trayecto_corto_tiende_a_p0():
    # L_S → 0: d → 0, ρ → 1, c_B → p y (14) → P0
    r = rain_attenuation_probability(rain_probability_percent=D(4), elevation_deg=40,
                                     slant_path_km=D("1E-6"))
    assert abs(r.probability_percent - 4) < D("1E-3")


def test_crece_con_la_distancia_horizontal():
    vals = [rain_attenuation_probability(rain_probability_percent=D(3), elevation_deg=20,
                                         slant_path_km=ls).probability_percent for ls in (1, 5, 20, 100)]
    assert vals == sorted(vals)


def test_cb_contra_la_integral_bivariante_directa():
    r = rain_attenuation_probability(rain_probability_percent=D(5), elevation_deg=30, slant_path_km=4)
    assert r.c_b == bivariate_normal_upper(r.alpha, r.alpha, r.rho)


def test_segunda_transcripcion_float():
    """(14) re-escrita en float con c_B de scipy, para una fila: comprueba la forma de (14)."""
    scipy_stats = pytest.importorskip("scipy.stats")
    import math
    th, p0, ls = 31.076991235657, 5.36150960371045, 4.69081739209847
    p = p0 / 100
    a = scipy_stats.norm.isf(p)
    d = ls * math.cos(math.radians(th))
    rho = 0.59 * math.exp(-d / 31) + 0.41 * math.exp(-d / 800)
    cb = scipy_stats.multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf([-a, -a])
    pa = 100 * (1 - (1 - p) * ((cb - p * p) / (p * (1 - p))) ** p)
    r = rain_attenuation_probability(rain_probability_percent=D(repr(p0)), elevation_deg=D(repr(th)),
                                     slant_path_km=D(repr(ls)))
    assert abs(float(r.probability_percent) - pa) < 1e-6


@pytest.mark.parametrize("kw", [
    dict(rain_probability_percent=-1, elevation_deg=30, slant_path_km=5),
    dict(rain_probability_percent=101, elevation_deg=30, slant_path_km=5),
    dict(rain_probability_percent=5, elevation_deg=0, slant_path_km=5),
    dict(rain_probability_percent=5, elevation_deg=91, slant_path_km=5),
    dict(rain_probability_percent=5, elevation_deg=30, slant_path_km=-1),
    dict(rain_probability_percent=5.0, elevation_deg=30, slant_path_km=5),
])
def test_dominio(kw):
    with pytest.raises(ControlError):
        rain_attenuation_probability(**kw)
