# SPDX-License-Identifier: MIT
"""DIAGNÓSTICO, no validación: ¿explican los redondeos de la fuente las discrepancias de Braeunig?

Las 22 + 2 discrepancias del catálogo (``test_aero_validacion_oficial_braeunig.py``) siguen
como xfail estricto y **no** cuentan como resueltas. Aquí se pone a prueba la causa propuesta
en el catálogo: se ejecuta el motor con los intermedios redondeados que usa la propia
solución impresa (o se lee el valor del motor con las cifras significativas que imprime) y
se comprueba si aparece la cifra impresa. Estas pruebas meten datos que no están en el
enunciado o redondean en el test: por eso nunca son validación de la regla 11.

Resultado: demostrado para 4.3-r, 4.5-Ra, 4.8-Rp, 4.8-Ra, 4.30-R (solo redondeo de la cifra
impresa), 4.19-dvT y 4.22-dvT (la fuente suma sus impulsos ya redondeados), 5.1-TOF_s (UA redondeada) y
4.16-ΩSun (n = 15,5 rev/día). **No demostrado**: 5.5-e/i/ν0 (redondear v1 a 0,1 m/s no basta;
la fuente redondea además h, n y e, y esa cadena no se ha reproducido), 4.12-Ω, 4.27-r,
5.3-Δν, 5.4-ġ, 5.7 y 5.8 (no se han reproducido aquí sus intermedios).
"""

from __future__ import annotations

import decimal
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

GM_E = "3.986005E14 m^3/s^2"
R_E = "6378.14 km"
GEO_T = "86164.1 s"
GM_SUN = "1.327124E20 m^3/s^2"


@pytest.fixture(autouse=True)
def _fifty_digits():
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        yield


def sig(value: D, figures: int) -> D:
    """Redondea a ``figures`` cifras significativas (lectura «los ceros finales no cuentan»)."""
    exp = value.copy_abs().adjusted() - figures + 1
    return value.quantize(D(1).scaleb(exp), rounding=ROUND_HALF_UP)


@pytest.mark.parametrize("cid, value, printed, figures", [
    ("4.3-r", lambda: P.orbita_circular(mu=GM_E, period=GEO_T).r_m, "42164170", 7),
    ("4.5-Ra", lambda: P.elipse_desde_perigeo(mu=GM_E, body_radius=R_E, altitude_perigee="200 km",
                                              v_perigee="7850 m/s").ra_m, "6805140", 6),
    ("4.8-Rp", lambda: P.orbita_desde_apagado(mu=GM_E, body_radius=R_E, altitude="250 km",
                                              speed="7900 m/s", zenith_angle="89 deg").ellipse.rp_m,
     "6601750", 6),
    ("4.8-Ra", lambda: P.orbita_desde_apagado(mu=GM_E, body_radius=R_E, altitude="250 km",
                                              speed="7900 m/s", zenith_angle="89 deg").ellipse.ra_m,
     "7175100", 5),
    ("4.30-R", lambda: P.esfera_de_influencia(distance="149597870 km", planet_mass="5.9737E24 kg",
                                              sun_mass="1.9891E30 kg").radius_km, "925000", 3),
])
def test_diagnosis_printed_figure_is_only_rounded(cid, value, printed, figures):
    assert sig(value(), figures) == D(printed), cid


@pytest.mark.parametrize("cid, entry, printed_burns, printed_total", [
    ("4.19-dvT", lambda: P.hohmann_alrededor(mu=GM_E, body_radius=R_E, altitude_1="200 km", period_2=GEO_T),
     ("2455", "1478"), "3933"),
    ("4.22-dvT", lambda: P.hohmann_con_cambio_de_plano(mu=GM_E, body_radius=R_E, altitude_1="200 km",
                                                       period_2=GEO_T, inclination_1="28 deg",
                                                       inclination_2="0 deg"), ("2455", "1826"), "4281"),
])
def test_diagnosis_total_is_sum_of_printed_burns(cid, entry, printed_burns, printed_total):
    # La fuente suma sus propios impulsos ya redondeados (cada uno coincide con el motor a ±1,
    # casos 4.19-dvA/dvB y 4.22-dvA/dvB del catálogo); dos redondeos de ±1 dejan hasta ±2.
    assert sum(D(b) for b in printed_burns) == D(printed_total), cid
    res = entry()
    for got, want in zip((res.dv1_m_s, res.dv2_m_s), printed_burns):
        assert (got - D(want)).copy_abs() <= 1
    gap = (res.dv_total_m_s - D(printed_total)).copy_abs()
    assert 1 < gap <= 2, (cid, gap)  # fuera de la tolerancia estricta, dentro de la suma de redondeos


def test_diagnosis_5_1_rounded_astronomical_unit():
    exact = P.un_impulso_tangente(mu=GM_SUN, au="149.597870E9 m", r1="1.000 AU", r2="1.524 AU",
                                  a_transfer="1.300 AU").time_of_flight_s
    rounded = P.un_impulso_tangente(mu=GM_SUN, au="149.6E9 m", r1="1.000 AU", r2="1.524 AU",
                                    a_transfer="1.300 AU").time_of_flight_s  # a = 194,48·10⁹ m
    assert sig(exact, 6) != D("16827800")
    assert sig(rounded, 6) == D("16827800")


def test_diagnosis_4_16_sidereal_minutes_and_rounded_mean_motion():
    solar = P.perturbaciones_lunisolares(inclination="51.6 deg", period="92.6 min").raan_sun_deg_day
    braeunig = P.perturbaciones_lunisolares(inclination="51.6 deg",
                                            period=f"{D(1440) / D('15.5')} min").raan_sun_deg_day
    assert sig(solar, 3) != D("-0.0000617")
    assert sig(braeunig, 3) == D("-0.0000617")
