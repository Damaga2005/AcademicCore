"""AE-A03: atmósferas de referencia estacionales de Rec. ITU-R P.835-6 §2-§4.

Estado: VERIFICADO BAJO SUPUESTOS, sin caso oficial. P.835-6 no publica
tablas numéricas de estos perfiles y la hoja de validación de la UIT
(v8.3.0) solo usa la media anual global, así que la regla 11 queda pendiente.
Evidencia:

- segunda transcripción en ``float`` (código distinto, misma fuente: el texto
  de P.835-6, SHA-256 490a5195…) a 1E-12 relativo, en una rejilla que cubre
  todos los tramos y sus dos lados;
- P10 y P72 frente a las constantes redondeadas (7 cifras) que trae la
  biblioteca de terceros ``itur`` 0.4.0 (no oficial; solo se leyeron sus
  constantes, no se ejecutó);
- saltos en los límites de tramo: los fija el test con el valor que da el
  texto (no se suavizan);
- orden metamórfico de la atenuación a 22,235 GHz con ρ0.
Supuesto de límites: cada tramo de T vale en [desde, siguiente); P usa el
polinomio en [0, 10]; ρ la fórmula hasta h_ρ inclusive y 0 por encima.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.gas_layers import (
    ATMOSPHERES,
    grazing_height_km,
    mean_annual_global,
    reference_atmosphere,
    slant_gas_attenuation_layers,
)

SEASONAL = ATMOSPHERES[1:]


def _ref(name: str, h: float) -> tuple[float, float, float]:
    """Transcripción independiente en float de P.835-6 §2-§4."""
    e = math.exp
    if name == "low_latitude":
        t = (300.4222 - 6.3533 * h + 0.005886 * h * h if h < 17 else 194 + (h - 17) * 2.533 if h < 47
             else 270 if h < 52 else 270 - (h - 52) * 3.0714 if h < 80 else 184)
        pp, k1, k2 = (1012.0306, -109.0338, 3.6316), 0.147, 0.165
        rho = 19.6542 * e(-0.2313 * h - 0.1122 * h ** 2 + 0.01351 * h ** 3 - 0.0005923 * h ** 4) if h <= 15 else 0
    elif name == "mid_latitude_summer":
        t = (294.9838 - 5.2159 * h - 0.07109 * h * h if h < 13 else 215.15 if h < 17
             else 215.15 * e((h - 17) * 0.008128) if h < 47 else 275 if h < 53
             else 275 + (1 - e((h - 53) * 0.06)) * 20 if h < 80 else 175)
        pp, k1, k2 = (1012.8186, -111.5569, 3.8646), 0.147, 0.165
        rho = 14.3542 * e(-0.4174 * h - 0.02290 * h ** 2 + 0.001007 * h ** 3) if h <= 15 else 0
    elif name == "mid_latitude_winter":
        t = (272.7241 - 3.6217 * h - 0.1759 * h * h if h < 10 else 218 if h < 33
             else 218 + (h - 33) * 3.3571 if h < 47 else 265 if h < 53
             else 265 - (h - 53) * 2.0370 if h < 80 else 210)
        pp, k1, k2 = (1018.8627, -124.2954, 4.8307), 0.147, 0.155
        rho = 3.4742 * e(-0.2697 * h - 0.03604 * h ** 2 + 0.0004489 * h ** 3) if h <= 10 else 0
    elif name == "high_latitude_summer":
        t = (286.8374 - 4.7805 * h - 0.1402 * h * h if h < 10 else 225 if h < 23
             else 225 * e((h - 23) * 0.008317) if h < 48 else 277 if h < 53
             else 277 - (h - 53) * 4.0769 if h < 79 else 171)
        pp, k1, k2 = (1008.0278, -113.2494, 3.9408), 0.140, 0.165
        rho = 8.988 * e(-0.3614 * h - 0.005402 * h ** 2 - 0.001955 * h ** 3) if h <= 15 else 0
    else:
        t = (257.4345 + 2.3474 * h - 1.5479 * h * h + 0.08473 * h ** 3 if h < 8.5 else 217.5 if h < 30
             else 217.5 + (h - 30) * 2.125 if h < 50 else 260 if h < 54 else 260 - (h - 54) * 1.667)
        pp, k1, k2 = (1010.8828, -122.2411, 4.554), 0.147, 0.150
        rho = 1.2319 * e(0.07481 * h - 0.0981 * h ** 2 + 0.00281 * h ** 3) if h <= 10 else 0

    def poly(x):
        return pp[0] + pp[1] * x + pp[2] * x * x

    if h <= 10:
        p = poly(h)
    elif h <= 72:
        p = poly(10) * e(-k1 * (h - 10))
    else:
        p = poly(10) * e(-k1 * 62) * e(-k2 * (h - 72))
    return p, t, rho


_EDGES = (0, 8.5, 10, 13, 15, 17, 23, 30, 33, 47, 48, 50, 52, 53, 54, 72, 79, 80, 100)
GRID = sorted({round(x, 6) for b in _EDGES for x in (b - 1e-6, b, b + 1e-6) if 0 <= x <= 100}
              | {0.5, 5, 25, 40, 60, 90})


@pytest.mark.parametrize("name", SEASONAL)
def test_segunda_transcripcion_float(name):
    worst = 0.0
    for h in GRID:
        pt = reference_atmosphere(name, D(repr(h)))
        p, t, rho = _ref(name, h)
        for got, exp in ((pt.pressure_hpa, p), (pt.temperature_k, t), (pt.vapour_density_g_m3, rho)):
            if exp == 0:
                assert got == 0
            else:
                worst = max(worst, abs(float(got) - exp) / abs(exp))
        assert abs(float(pt.vapour_pressure_hpa) - rho * t / 216.7) <= 1e-12 * max(1.0, rho * t / 216.7)
        assert abs(pt.dry_pressure_hpa - (pt.pressure_hpa - pt.vapour_pressure_hpa)) < D("1E-24")
    assert worst < 1e-12


# P10, P72 (hPa) redondeados a 7 cifras significativas en itur 0.4.0 (terceros, no oficial)
ITUR_P10_P72 = {
    "low_latitude": (284.8526, 0.0313660),
    "mid_latitude_summer": (283.7096, 0.03124022),
    "mid_latitude_winter": (258.9787, 0.02851702),
    "high_latitude_summer": (269.6138, 0.04582115),
    "high_latitude_winter": (243.8718, 0.02685355),
}


@pytest.mark.parametrize("name", SEASONAL)
def test_p10_p72_contra_itur(name):
    p10, p72 = ITUR_P10_P72[name]
    # 5E-6 relativo: itur imprime 7 cifras; su P72 de baja latitud (0,0313660) queda a
    # 2,6E-6 del valor del texto (0,03136608…), parece truncado, no redondeado
    assert abs(float(reference_atmosphere(name, 10).pressure_hpa) - p10) / p10 <= 5e-6
    assert abs(float(reference_atmosphere(name, 72).pressure_hpa) - p72) / p72 <= 5e-6


# Saltos de T (K) en los límites de tramo tal como los da el texto: valor del tramo
# superior en el límite menos el límite por la izquierda del inferior.
T_JUMPS = (
    ("low_latitude", 17, -0.117),          # 194 − 194,1170...
    ("low_latitude", 80, 184 - (270 - 28 * 3.0714)),
    ("mid_latitude_summer", 80, 175 - (275 + (1 - math.exp(27 * 0.06)) * 20)),
    ("high_latitude_winter", D("8.5"), None),
)


@pytest.mark.parametrize("name, edge, jump", T_JUMPS)
def test_saltos_de_temperatura_fijados(name, edge, jump):
    eps = D("1E-20")
    left = reference_atmosphere(name, D(edge) - eps).temperature_k
    right = reference_atmosphere(name, D(edge)).temperature_k
    _, t_left, _ = _ref(name, float(edge) - 1e-11)
    _, t_right, _ = _ref(name, float(edge))
    expected = jump if jump is not None else t_right - t_left
    assert abs(float(right - left) - expected) < 1e-3


def test_salto_grande_verano_latitud_media_80km():
    # 18,9 K en 80 km: lo escribe así P.835-6 §3.1; no es un error de transcripción
    d = reference_atmosphere("mid_latitude_summer", 80).temperature_k - \
        reference_atmosphere("mid_latitude_summer", D(80) - D("1E-20")).temperature_k
    assert D("18.9") < -d < D("19.0")


@pytest.mark.parametrize("name", SEASONAL)
def test_presion_continua_en_10_y_72(name):
    for edge in (10, 72):
        a = reference_atmosphere(name, D(edge)).pressure_hpa
        b = reference_atmosphere(name, D(edge) + D("1E-20")).pressure_hpa
        assert abs(a - b) / a < D("1E-18")


@pytest.mark.parametrize("name, h_rho", [("low_latitude", 15), ("mid_latitude_summer", 15),
                                          ("mid_latitude_winter", 10), ("high_latitude_summer", 15),
                                          ("high_latitude_winter", 10)])
def test_vapor_nulo_por_encima_de_h_rho(name, h_rho):
    assert reference_atmosphere(name, h_rho).vapour_density_g_m3 > 0
    above = reference_atmosphere(name, D(h_rho) + D("1E-9"))
    assert above.vapour_density_g_m3 == 0 and above.vapour_pressure_hpa == 0


def test_media_anual_global_sigue_igual():
    assert reference_atmosphere("mean_annual_global", 5) == mean_annual_global(5)


@pytest.mark.parametrize("name, h, status", [
    ("low_latitude", -1, ControlStatus.UNSUPPORTED),
    ("low_latitude", 101, ControlStatus.UNSUPPORTED),
    ("tropical", 5, ControlStatus.INVALID),
    ("low_latitude", 1.5, ControlStatus.INVALID),
    ("low_latitude", D("Infinity"), ControlStatus.INVALID),
])
def test_dominio(name, h, status):
    with pytest.raises(ControlError) as e:
        reference_atmosphere(name, h)
    assert e.value.status is status


def test_orden_metamorfico_vapor_22ghz():
    # Cénit 1-15 km a 22,235 GHz (línea del vapor): más ρ0 → más atenuación
    order = ("low_latitude", "mid_latitude_summer", "high_latitude_summer", "mid_latitude_winter",
             "high_latitude_winter")
    att = [slant_gas_attenuation_layers(frequency_ghz=D("22.235"), apparent_elevation_deg=90, lower_height_km=1,
                                        upper_height_km=15, atmosphere=a).attenuation_db for a in order]
    assert all(x > y for x, y in zip(att, att[1:]))


def test_altura_rasante_con_atmosfera_estacional():
    hg_w = grazing_height_km(station_height_km=10, apparent_elevation_deg=-1, atmosphere="high_latitude_winter")
    hg_g = grazing_height_km(station_height_km=10, apparent_elevation_deg=-1)
    assert 0 < hg_w < 10 and hg_w != hg_g
