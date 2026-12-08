"""AE-A03 vapor por Weibull: P.676-13 Anexo 2 §2.4 (ec. 42) y K_V (ec. 43).

Regla 11: se transcriben de la hoja «P.676-13 A_Gas_A2_Weib» p, θ (o «NON-GEO»,
sin elevación: solo hay resultado cenital), f, P̄s, T̄s, ρ̄ws, λ y k, y las
respuestas oficiales K_V, Aw cenital y Aw oblicuo. P̄s, T̄s, ρ̄ws, λ y k salen
de mapas (P.2145) que el motor no implementa: son datos. El motor interpola
el fichero «Part 2» y aplica la ec. (42).

Fuente: «Validation examples for Study Group 3», v8.3.0 (2024-02-12); fichero
«Part 2» (SHA-256 en ``p676_part2``). Tolerancia 1E-12 relativo (≤ 8,9E-16).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.gases import (
    water_kv_coefficient,
    water_vapour_attenuation_integrated,
    water_vapour_attenuation_weibull,
)
from academic_core.domain.circuits.satcom.p676_part2 import P676_PART2

REL_TOL = D("1E-12")

# (fila, p %, θ ° o None si NON-GEO, f GHz, P hPa, T K, ρ g/m³, λ, k, K_V, Aw cenital, Aw oblicuo o None) oficiales
P676_A2_WEIB = (
    (21, 0.75, None, 20.125, 684.9257599512179, 227.556274324, 0.12781683784016398, 0.4912959704481303, 1.259, 0.013881633737228505, 0.02407076986992878, None),
    (22, 0.75, 35, 30.125, 1009.0755160875751, 300.353987008, 20.750742891069137, 48.34255295250365, 5.5725, 0.008353282987667375, 0.5369459067146078, 0.9361366204834481),
    (23, 0.75, None, 40.125, 1013.9308745037466, 259.49796771999996, 2.1409942696630715, 6.499982602900498, 1.711, 0.01051181377069983, 0.17282511774036197, None),
    (24, 0.75, 25, 50.125, 1018.2431672889329, 286.27379246450005, 9.221685265843494, 22.437270733512513, 2.93075, 0.013252256947601087, 0.5111461298762052, 1.2094747817353495),
    (25, 0.75, 35, 60.125, 1011.8273690253667, 296.623680105, 18.28520448476639, 45.18300154374409, 5.598, 0.01853469677524637, 1.1120918194540081, 1.9388729190635274),
    (26, 0.75, 65, 70.125, 935.5093021835264, 284.53104207549995, 7.50935691048436, 18.960539352922765, 1.9945, 0.02309633439561929, 0.9707905934177903, 1.071148904713684),
    (27, 0.75, 25, 80.125, 1017.2847299072246, 284.92783351500003, 8.507820042272298, 20.813669701092312, 2.7375, 0.032377313991961414, 1.2036058979760391, 2.8479741812825883),
    (28, 0.75, 35, 90.125, 1012.0602066843253, 298.92696135975, 19.669314431364207, 50.16504852850818, 7.88025, 0.04077053986678259, 2.5018012419086526, 4.361757358486524),
    (29, 0.75, 65, 100.125, 1004.7424280738087, 290.63936667400003, 11.09128258314814, 22.415803500863383, 2.7817499999999997, 0.04929821676541468, 1.9555701436971231, 2.1577329155377125),
    (30, 0.75, 25, 110.125, 1016.1453365003233, 285.179321009, 8.426393328680636, 19.934910319433012, 3.1015, 0.06196717197446919, 2.061141324396563, 4.877075864888185),
    (31, 0.75, 35, 120.125, 933.1849079161898, 295.84795639674996, 17.74898463798733, 44.75340826243448, 10.056750000000001, 0.07015182394211313, 3.676479717346006, 6.4097467823728556),
    (32, 0.75, 65, 130.125, 873.0529830436165, 283.6149985505, 3.709328986183285, 12.239007781827862, 1.583, 0.07516098293053394, 2.508090913996496, 2.7673721332541876),
    (33, 0.75, None, 140.125, 684.9257599512179, 227.556274324, 0.12781683784016398, 0.4912959704481303, 1.259, 0.11665881673062736, 0.20228653082023793, None),
    (34, 0.75, 35, 150.125, 1009.0755160875751, 300.353987008, 20.750742891069137, 48.34255295250365, 5.5725, 0.13024263503713315, 8.371947875603079, 14.596045696827048),
    (35, 0.75, None, 160.125, 1013.9308745037466, 259.49796771999996, 2.1409942696630715, 6.499982602900498, 1.711, 0.20047388558842302, 3.295998543777514, None),
)


def _d(x):
    return None if x is None else D(repr(x))


def _rel(a, b):
    return abs(a - b) / abs(b)


def test_counts():
    assert len(P676_A2_WEIB) == 15 and len(P676_PART2) == 699


@pytest.mark.parametrize("row", P676_A2_WEIB, ids=lambda r: f"fila{r[0]}")
def test_validation_examples(row):
    _, p, th, f, ps, ts, rho, lam, k, kv, zen, slant = row
    r = water_vapour_attenuation_weibull(frequency_ghz=_d(f), total_pressure_hpa=_d(ps), temperature_k=_d(ts),
                                         vapour_density_g_m3=_d(rho), percentage=_d(p), scale=_d(lam),
                                         shape=_d(k), elevation_deg=_d(th))
    assert _rel(r.k_v, _d(kv)) <= REL_TOL
    assert _rel(r.zenith_db, _d(zen)) <= REL_TOL
    if th is None:
        assert r.slant_db is None
    else:
        assert _rel(r.slant_db, _d(slant)) <= REL_TOL


def test_weibull_median_identity():
    """p = 100·e^(−1): −ln(p/100) = 1, así que V = λ exactamente (para cualquier k)."""
    from academic_core.domain.circuits.math import make_context
    p = make_context().multiply(100, make_context().exp(D(-1)))
    for k in (D(1), D(3)):
        r = water_vapour_attenuation_weibull(frequency_ghz=D(22), total_pressure_hpa=D(1013),
                                             temperature_k=D(288), vapour_density_g_m3=D("7.5"),
                                             percentage=p, scale=D(30), shape=k)
        assert abs(r.integrated_vapour_kg_m2 - 30) < D("1E-40")


def test_integrated_method_linear_in_v():
    a = water_vapour_attenuation_integrated(frequency_ghz=D(22), total_pressure_hpa=D(1013), temperature_k=D(288),
                                            vapour_density_g_m3=D("7.5"), integrated_vapour_kg_m2=D(10),
                                            elevation_deg=D(30))
    assert a.zenith_db == a.k_v * 10
    assert abs(a.slant_db - 2 * a.zenith_db) / a.zenith_db < D("1E-40")


def test_part2_nodes_exact():
    row = P676_PART2[100]
    got = water_kv_coefficient(D(row[0]), D(1000), D(290), D(10))
    assert got[:4] == tuple(D(x) for x in row[1:])


@pytest.mark.parametrize("call,status", [
    (lambda: water_kv_coefficient(D("0.5"), D(1000), D(290), D(10)), ControlStatus.UNSUPPORTED),
    (lambda: water_kv_coefficient(D(20), D(0), D(290), D(10)), ControlStatus.INVALID),
    (lambda: water_vapour_attenuation_weibull(frequency_ghz=D(20), total_pressure_hpa=D(1000), temperature_k=D(290),
                                              vapour_density_g_m3=D(10), percentage=D(100), scale=D(1),
                                              shape=D(1)), ControlStatus.INVALID),
    (lambda: water_vapour_attenuation_weibull(frequency_ghz=D(20), total_pressure_hpa=D(1000), temperature_k=D(290),
                                              vapour_density_g_m3=D(10), percentage=D(1), scale=D(1),
                                              shape=D(0)), ControlStatus.INVALID),
    (lambda: water_vapour_attenuation_integrated(frequency_ghz=D(20), total_pressure_hpa=D(1000), temperature_k=D(290),
                                                 vapour_density_g_m3=D(10), integrated_vapour_kg_m2=D(-1)),
     ControlStatus.INVALID),
    (lambda: water_vapour_attenuation_integrated(frequency_ghz=D(20), total_pressure_hpa=D(1000), temperature_k=D(290),
                                                 vapour_density_g_m3=D(10), integrated_vapour_kg_m2=D(1),
                                                 elevation_deg=D(3)), ControlStatus.UNSUPPORTED),
])
def test_rejections(call, status):
    with pytest.raises(ControlError) as e:
        call()
    assert e.value.status == status
