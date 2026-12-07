"""AE-A03 diversidad de emplazamiento: P.618-14 §2.2.4.2 (ganancia, método alternativo).

Regla 11, hoja «P.618-14 SD-Gain» de «Validation examples for Study Group 3»,
v8.3.0; SHA-256 en ``docs/labs/AEROSPACE_VALIDACION_OFICIAL_ITU.md``.

Se transcriben las entradas de la hoja (d, A de un solo emplazamiento —columna
de entrada—, f, θ, ψ) y sus resultados (a, b, Gd, Gf, Gθ, Gψ, G). El motor
(``site_diversity_gain``) los calcula. 21 filas. Tolerancia 1E-12 relativa
(fijada antes de ejecutar: la hoja da ~15 cifras significativas en coma flotante).

Además, NPTEL noc17-ec14 semana 5, pregunta 1 (respuesta aceptada 5,84 dB, opciones
3,69/5,84/8,53/9,63): mismo criterio de opción múltiple que ``test_aero_enlace_nptel``.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.propagation import site_diversity_gain

# (fila, d km, A dB, f GHz, θ °, ψ °) + oficiales (a, b, Gd, Gf, Gθ, Gψ, G dB)
SD_GAIN = (
    (21, 1, 6.727844246, 14.25, 31.07694309, 0, 4.23326132000652, 0.288931410073456, 1.06227943270679, 0.700297523968139, 1.18646165854, 1, 0.882622657762623),
    (22, 3, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 2.90688011105378, 0.700297523968139, 1.18646165854, 1, 2.41525738936505),
    (23, 5, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 3.77723146902613, 0.700297523968139, 1.18646165854, 1, 3.13841158505858),
    (24, 10, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 4.5703538815345, 0.700297523968139, 1.18646165854, 1, 3.79739809096833),
    (25, 12, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 4.66824152736128, 0.700297523968139, 1.18646165854, 1, 3.87873060241648),
    (26, 15, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 4.73688938945382, 0.700297523968139, 1.18646165854, 1, 3.93576847458487),
    (27, 20, 7.530548343, 14.25, 31.07694309, 0, 4.78115152642927, 0.312153805720441, 4.77185760490272, 0.700297523968139, 1.18646165854, 1, 3.9648227312206),
    (28, 1, 7.808322508, 29, 46.35969261, 45, 4.9723168021003, 0.319765449864242, 1.36082676808513, 0.484324568955362, 1.27815815566, 1.09, 0.918227800697818),
    (29, 3, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 6.26599417503103, 0.484324568955362, 1.27815815566, 1.09, 4.22802533390799),
    (30, 5, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 7.6424707231879, 0.484324568955362, 1.27815815566, 1.09, 5.15681293800893),
    (31, 10, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 8.53708342874387, 0.484324568955362, 1.27815815566, 1.09, 5.76045939497485),
    (32, 12, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 8.60540071487178, 0.484324568955362, 1.27815815566, 1.09, 5.80655698275169),
    (33, 15, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 8.64180504586618, 0.484324568955362, 1.27815815566, 1.09, 5.83112107097278),
    (34, 20, 12.98824177, 29, 46.35969261, 45, 8.65568875370046, 0.429017065914084, 8.65406355396092, 0.484324568955362, 1.27815815566, 1.09, 5.83939258884092),
    (35, 1, 52.7819415, 29, 48.24116215, 90, 39.2357526117836, 0.586990035192296, 17.4207407055708, 0.484324568955362, 1.2894469729, 1.18, 12.8377410575303),
    (36, 3, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 30.5425052344165, 0.484324568955362, 1.2894469729, 1.18, 22.5074685442231),
    (37, 5, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 34.9345538184262, 0.484324568955362, 1.2894469729, 1.18, 25.7440692942463),
    (38, 10, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 36.800505734232, 0.484324568955362, 1.2894469729, 1.18, 27.1191318088532),
    (39, 12, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 36.8731782980102, 0.484324568955362, 1.2894469729, 1.18, 27.1726858781972),
    (40, 15, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 36.9001714282665, 0.484324568955362, 1.2894469729, 1.18, 27.1925777313865),
    (41, 20, 49.79190169, 29, 48.24116215, 90, 36.9057952339923, 0.585941017331718, 36.9054948508495, 0.484324568955362, 1.2894469729, 1.18, 27.1965006828737),
)


def _rel(x, ref):
    ref = D(repr(ref))
    return abs(x - ref) / abs(ref) if ref else abs(x)


@pytest.mark.parametrize("row", SD_GAIN, ids=[f"fila{r[0]}" for r in SD_GAIN])
def test_hoja_sd_gain(row):
    _, d, a_db, f, th, psi, *official = row
    r = site_diversity_gain(separation_km=D(repr(d)), single_site_attenuation_db=D(repr(a_db)),
                            frequency_ghz=D(repr(f)), elevation_deg=D(repr(th)), baseline_angle_deg=D(repr(psi)))
    got = (r.a, r.b, r.gd, r.gf, r.g_theta, r.g_psi, r.gain_db)
    for name, g, o in zip(("a", "b", "Gd", "Gf", "Gθ", "Gψ", "G"), got, official):
        assert _rel(g, o) < D("1E-12"), (name, g, o)


def test_hoja_filas_distintas():
    assert len({r[1:6] for r in SD_GAIN}) == len(SD_GAIN) == 21


def test_nptel_s5_p1_ganancia_por_diversidad():
    r = site_diversity_gain(separation_km=10, single_site_attenuation_db=D("11.31"), frequency_ghz=20,
                            elevation_deg=20, baseline_angle_deg=85)
    v = float(r.gain_db)
    options = (3.69, 5.84, 8.53, 9.63)
    assert min(options, key=lambda o: abs(v - o)) == 5.84
    assert abs(v - 5.84) / 5.84 <= 0.05, v


@pytest.mark.parametrize("kw, status", [
    (dict(separation_km=0), ControlStatus.UNSUPPORTED),
    (dict(separation_km=D("20.001")), ControlStatus.UNSUPPORTED),
    (dict(single_site_attenuation_db=-1), ControlStatus.INVALID),
    (dict(frequency_ghz=0), ControlStatus.INVALID),
    (dict(elevation_deg=0), ControlStatus.INVALID),
    (dict(elevation_deg=91), ControlStatus.INVALID),
    (dict(baseline_angle_deg=-1), ControlStatus.INVALID),
    (dict(baseline_angle_deg=91), ControlStatus.INVALID),
    (dict(frequency_ghz=1.5), ControlStatus.INVALID),
])
def test_dominio(kw, status):
    base = dict(separation_km=10, single_site_attenuation_db=10, frequency_ghz=20, elevation_deg=30,
                baseline_angle_deg=45)
    base.update(kw)
    with pytest.raises(ControlError) as e:
        site_diversity_gain(**base)
    assert e.value.status == status


def test_propiedades():
    base = dict(single_site_attenuation_db=12, frequency_ghz=20, elevation_deg=30, baseline_angle_deg=45)
    gains = [site_diversity_gain(separation_km=d, **base).gain_db for d in (1, 2, 5, 10, 20)]
    assert gains == sorted(gains)                      # crece con la separación
    r = site_diversity_gain(separation_km=20, **base)
    assert abs(r.joint_attenuation_db - (12 - r.gain_db)) < D("1E-25")
    assert site_diversity_gain(separation_km=5, **{**base, "single_site_attenuation_db": 0}).gain_db == 0
    # A = 0 ⇒ a = b = 0 ⇒ G = 0; Gψ = 1 con ψ = 0 (fila 21 de la hoja también)
    assert site_diversity_gain(separation_km=5, **{**base, "baseline_angle_deg": 0}).g_psi == 1
