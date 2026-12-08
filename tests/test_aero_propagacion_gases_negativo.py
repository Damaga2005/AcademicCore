"""AE-A03 gases con ángulo aparente negativo (P.676-13 Anexo 1 §2.2.2) y
reciprocidad Espacio-Tierra (§2.2.3).

Estado: VERIFICADO BAJO SUPUESTOS, no validado contra soluciones oficiales.
La hoja «Validation examples for Study Group 3» v8.3.0 no trae ejemplos de
§2.2.2 ni de §2.2.3 (solo 2.2.1a y 2.2.1b), así que la regla 11 queda
pendiente para estos apartados. Evidencia usada aquí:

- sustitución: la altura rasante cumple la ec. (20) (invariante de Snell);
- oráculo independiente del método por capas: integración numérica (scipy
  ``quad``) de la ec. (11) con el cambio h = h_G + u² que quita la singularidad
  1/sen φ en la altura rasante. Usa el mismo perfil P.835-6 y la misma γ
  (validada aparte en 1060 casos oficiales), así que solo es independiente en
  la geometría/discretización. El método por capas de la Recomendación es una
  aproximación de (11): diferencia medida 1,8 % (trayecto 1, 12 capas) y 1,1 %
  (trayecto 2); tolerancia 3 %;
- límite φ → 0⁻ (el trayecto 1 se anula y el 2 tiende al de §2.2.1 desde h1);
- monotonía en φ; ida y vuelta de las ecs. (21a)-(21b).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.gas_layers import (
    EARTH_RADIUS_KM,
    earth_station_elevation_deg,
    grazing_height_km,
    mean_annual_global,
    refractive_index,
    slant_gas_attenuation_layers,
    slant_gas_attenuation_negative,
    space_station_elevation_deg,
)
from academic_core.domain.circuits.satcom.gases import gas_specific_attenuation
from academic_core.domain.circuits.math import decimal_cos, decimal_pi


def _x(h: D) -> D:
    a = mean_annual_global(h)
    return refractive_index(a.dry_pressure_hpa, a.vapour_pressure_hpa, a.temperature_k) * (EARTH_RADIUS_KM + h)


def _gamma(h: D, f: int) -> D:
    a = mean_annual_global(h)
    return gas_specific_attenuation(D(f), a.dry_pressure_hpa, a.temperature_k,
                                    vapour_pressure_hpa=a.vapour_pressure_hpa).gamma_db_km


def _eq11(f: int, hg: D, top: D, epsrel: float) -> float:
    quad = pytest.importorskip("scipy.integrate").quad
    k = _x(hg)

    def fn(u: float) -> float:
        du = D(repr(u))
        h = hg + du * du
        x = _x(h)
        s2 = (x - k) * (x + k) / (x * x)
        if s2 <= 0:   # u = 0: límite 2u/sen φ → 2/sqrt(d(sen²φ)/dh)
            return float(_gamma(hg, f) * 2 / ((_x(hg + D("1E-12")) - k) * 2 / k / D("1E-12")).sqrt())
        return float(_gamma(h, f) * 2 * du / s2.sqrt())

    value, _ = quad(fn, 0, float((top - hg).sqrt()), limit=200, epsabs=0, epsrel=epsrel)
    return value


@pytest.fixture(scope="module")
def case_10km():
    return slant_gas_attenuation_negative(frequency_ghz=28, station_height_km=10, apparent_elevation_deg=-1)


@pytest.mark.parametrize("h1, phi", [(10, -1), (10, D("-0.1")), (2, D("-0.5")), (50, -5), (100, D("-0.01"))])
def test_altura_rasante_cumple_snell(h1, phi):
    hg = grazing_height_km(station_height_km=h1, apparent_elevation_deg=phi)
    assert 0 < hg < h1
    k = _x(D(h1)) * decimal_cos(D(phi) * decimal_pi() / 180)
    assert abs(_x(hg) - k) / k < D("1E-25")


def test_altura_rasante_baja_al_hacer_el_angulo_mas_negativo():
    hs = [grazing_height_km(station_height_km=10, apparent_elevation_deg=p) for p in (D("-0.1"), D("-0.5"), -1, -2)]
    assert all(a > b for a, b in zip(hs, hs[1:]))


def test_trayecto_1_contra_integral_ec11(case_10km):
    ref = _eq11(28, case_10km.grazing_height_km, D(10), 1e-10)
    eng = float(case_10km.path1.attenuation_db)
    assert abs(eng - ref) / ref < 0.03
    assert case_10km.path1_reduced_accuracy  # 12 capas < 50: aviso de la ec. 16


def test_trayecto_2_contra_integral_ec11(case_10km):
    ref = _eq11(28, case_10km.grazing_height_km, D(100), 1e-7)
    eng = float(case_10km.path2.attenuation_db)
    assert abs(eng - ref) / ref < 0.03


def test_suma_y_estructura(case_10km):
    r = case_10km
    assert abs(r.attenuation_db - r.path1.attenuation_db - r.path2.attenuation_db) < D("1E-25")
    assert r.path1.last_layer + 1 == slant_gas_attenuation_layers(
        frequency_ghz=28, apparent_elevation_deg=0, lower_height_km=r.grazing_height_km,
        upper_height_km=10).last_layer + 1
    assert r.path2.attenuation_db > r.path1.attenuation_db > 0


def test_limite_angulo_cero_por_debajo():
    r = slant_gas_attenuation_negative(frequency_ghz=28, station_height_km=10, apparent_elevation_deg=D("-1E-4"))
    zero = slant_gas_attenuation_layers(frequency_ghz=28, apparent_elevation_deg=0, lower_height_km=10,
                                        upper_height_km=100)
    assert r.path1.attenuation_db < D("0.01")
    assert abs(r.attenuation_db - zero.attenuation_db) / zero.attenuation_db < D("0.02")


def test_monotonia_en_el_angulo(case_10km):
    a05 = slant_gas_attenuation_negative(frequency_ghz=28, station_height_km=10, apparent_elevation_deg=D("-0.5"))
    a2 = slant_gas_attenuation_negative(frequency_ghz=28, station_height_km=10, apparent_elevation_deg=-2)
    assert a05.attenuation_db < case_10km.attenuation_db < a2.attenuation_db


@pytest.mark.parametrize("kw, status", [
    ({"station_height_km": 10, "apparent_elevation_deg": 0}, ControlStatus.INVALID),
    ({"station_height_km": 10, "apparent_elevation_deg": 1}, ControlStatus.INVALID),
    ({"station_height_km": 10, "apparent_elevation_deg": -90}, ControlStatus.INVALID),
    ({"station_height_km": 0, "apparent_elevation_deg": -1}, ControlStatus.INVALID),
    ({"station_height_km": 101, "apparent_elevation_deg": -1}, ControlStatus.INVALID),
    ({"station_height_km": 1, "apparent_elevation_deg": -5}, ControlStatus.UNSUPPORTED),  # corta la Tierra
    ({"station_height_km": 10, "apparent_elevation_deg": 1.5}, ControlStatus.INVALID),
    ({"station_height_km": True, "apparent_elevation_deg": -1}, ControlStatus.INVALID),
    ({"station_height_km": D("NaN"), "apparent_elevation_deg": -1}, ControlStatus.INVALID),
])
def test_dominio_altura_rasante(kw, status):
    with pytest.raises(ControlError) as e:
        grazing_height_km(**kw)
    assert e.value.status is status


@pytest.mark.parametrize("he, phe, hs", [(0, 10, 35786), (0, 0, 35786), (D("1.3"), 30, 100), (2, 5, 50), (0, 89, 500)])
def test_reciprocidad_ida_y_vuelta(he, phe, hs):
    ps = space_station_elevation_deg(earth_height_km=he, earth_elevation_deg=phe, space_height_km=hs)
    assert -90 <= ps < 0
    back = earth_station_elevation_deg(earth_height_km=he, space_height_km=hs, space_elevation_deg=ps)
    # φ_e = 0: x = 1 en aritmética exacta; a 50 cifras sale 1 + 1E-49 y la cota de
    # redondeo de gas_layers lo toma como 1. Antes del arreglo del menos unario el
    # error era 9,2E-13° (redondeo a 28 cifras) y se toleraba 1E-11.
    assert abs(back - phe) < D("1E-20")


def test_cota_de_redondeo_del_arcocoseno():
    from academic_core.domain.circuits.satcom.gas_layers import _clamp_rounding
    assert _clamp_rounding(D("1." + "0" * 48 + "1")) == 1
    assert _clamp_rounding(D("1." + "0" * 44 + "1")) == 1
    assert _clamp_rounding(D("1." + "0" * 43 + "2")) > 1        # 1 + 2E-44: fuera de la cota
    assert _clamp_rounding(D("0.999")) == D("0.999")
    with pytest.raises(ControlError):                           # por encima de la cota sigue fallando
        earth_station_elevation_deg(earth_height_km=0, space_height_km=35786, space_elevation_deg=D("-1"))


def test_reciprocidad_ns_uno_por_encima_de_100km():
    # n(100 km) − 1 ~ 1E-8: el salto a n_s = 1 en 100 km es despreciable pero existe
    a = space_station_elevation_deg(earth_height_km=0, earth_elevation_deg=10, space_height_km=100)
    b = space_station_elevation_deg(earth_height_km=0, earth_elevation_deg=10, space_height_km=D("100.000000001"))
    assert abs(a - b) < D("1E-5")


def test_reciprocidad_geometrica_sin_atmosfera_limite_alto():
    # Con n_s = 1 y n_e ≈ 1,000318 > 1, el argumento de (21a) supera al de la
    # geometría pura (n = 1): |φ_s| algo menor, diferencia pequeña
    ps = space_station_elevation_deg(earth_height_km=0, earth_elevation_deg=10, space_height_km=35786)
    pi = decimal_pi()
    from academic_core.domain.circuits.math.trig import decimal_acos
    geo = -decimal_acos(EARTH_RADIUS_KM / (EARTH_RADIUS_KM + 35786) * decimal_cos(10 * pi / 180)) * 180 / pi
    assert ps > geo and ps - geo < D("0.01")


def test_reciprocidad_no_intercepta():
    with pytest.raises(ControlError) as e:
        earth_station_elevation_deg(earth_height_km=0, space_height_km=35786, space_elevation_deg=D("-1"))
    assert e.value.status is ControlStatus.UNSUPPORTED


@pytest.mark.parametrize("kw", [
    {"earth_height_km": 0, "earth_elevation_deg": 10, "space_height_km": 0},
    {"earth_height_km": 101, "earth_elevation_deg": 10, "space_height_km": 200},
    {"earth_height_km": 0, "earth_elevation_deg": 91, "space_height_km": 200},
])
def test_reciprocidad_dominio(kw):
    with pytest.raises(ControlError) as e:
        space_station_elevation_deg(**kw)
    assert e.value.status is ControlStatus.INVALID


def test_reciprocidad_phi_s_no_negativo_invalido():
    with pytest.raises(ControlError) as e:
        earth_station_elevation_deg(earth_height_km=0, space_height_km=500, space_elevation_deg=0)
    assert e.value.status is ControlStatus.INVALID
