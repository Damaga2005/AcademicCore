# SPDX-License-Identifier: MIT
"""AE misión Tierra-Marte por cónicas empalmadas: ejemplo continuo de Virginia Tech AOE 4134, cap. 7 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «7. Mission Analysis (Patched Conic
Approach)», pp. 2-13. Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/7MissionAnalysis.pdf>.

**Enunciado** (transcrito):
- **Transferencia:** misión a Marte con la transferencia tangente a la órbita terrestre y periodo heliocéntrico de
  dos años; r1 = 1 AU y r_Marte = 1.524 AU.
- **Referencias de velocidad:** 29.784852 km/s por AU/TU (Sol) y 7.9053661 km/s por DU/TU (Tierra).
- **Salida y llegada:** escape tangente desde una órbita de aparcamiento de 1.05 DU. Marte tiene
  μ = 4.305×10⁴ km³/s² y R = 3380 km; captura tangente en una órbita circular de 1.1 radios de Marte.
- **Sobrevuelo:** la fuente usa β3 = β2 − δ, es decir, paso «sobre» el planeta.

**Motor.** ``problems.mision_conicas_empalmadas`` (``patched_mission.patched_conic_mission``). Tolerancia: una
unidad del último dígito impreso.

**Discrepancias** (``xfail`` estricto). Todas en la llegada, y cada una tiene diagnóstico comprobado en
``test_diagnosticos``:
- **V∞ en DU/TU de Marte = 2.5630, V_p = 2.8961, e = 8.2259, δ = 13.96:** la fuente parte de su V∞ redondeado,
  0.3071 AU/TU. 0.3071·29.784852/3.5688 = 2.56303, y de ahí sus V_p, e y δ; δ sale 13.965, que la fuente trunca a 13.96. El motor, con 0.307019, da 2.562314,
  2.895451, 8.222001 y 13.9718°.
- **tan β2 = −7.2511, β2 = 97.85°, θ_captura = 194.83°:** el denominador V2 cos φ2 − Vc2 ≈ −0.042 cancela y amplifica
  el redondeo de φ2 = 21.61°. El motor da −7.240204, 97.8638° y 194.8497°. Su θ_captura es la suma de sus β2 y
  ν∞ redondeados.
- **ΔV_captura = −1.9462:** con los propios valores de la fuente, √(1/1.1) − 2.8961 = −1.94264. −1.9462 es una
  transposición de cifras. El motor da −1.941989.

**Excluidos:** ninguno. Todas las magnitudes numéricas impresas de la cadena están en ``CASES``.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def mision():
    return P.mision_conicas_empalmadas(
        departure_radius="1 AU", arrival_radius="1.524 AU", transfer_period="2 yr",
        sun_ref_speed="29.784852 km/s", departure_ref_speed="7.9053661 km/s", parking_radius="1.05 DU",
        arrival_mu="4.305E4 km^3/s^2", arrival_body_radius="3380 km", periapsis_radius="1.1 DU",
        flyby_side="over")


RED = pytest.mark.xfail(strict=True, reason="la fuente arrastra V∞ = 0.3071 redondeado")
CANC = pytest.mark.xfail(strict=True, reason="cancelación: la fuente amplifica el redondeo de φ2 = 21.61°")
TRANSP = pytest.mark.xfail(strict=True, reason="errata de la fuente: −1.9462 por −1.9426")


def _x(cid, get, official, mark):
    return pytest.param(cid, get, official, marks=mark, id=cid)


CASES = [
    # heliocéntrica de transferencia
    ("aT", lambda m: m.a_transfer, "1.5874"),
    ("eT", lambda m: m.e_transfer, "0.3700"),
    ("V1", lambda m: m.v1, "1.1705"),
    # salida
    ("dV1", lambda m: m.v_inf1_sun, "0.1705"),
    ("Vinf1_DU", lambda m: m.v_inf1, "0.6424"),
    ("Vbo", lambda m: m.v_bo, "1.5223"),
    ("dVbo", lambda m: m.dv_bo, "0.5464"),
    ("e_esc", lambda m: m.e_escape, "1.4333"),
    ("nu_inf1", lambda m: m.deg("nu_inf1_rad"), "134.24"),
    ("beta1", lambda m: m.deg("beta1_rad"), "0"),
    ("thetaL", lambda m: m.deg("launch_angle_rad"), "134.24"),
    # llegada
    ("V2", lambda m: m.v2, "0.8261"),
    ("cos_phi2", lambda m: m.cos_phi2, "0.9297"),
    ("phi2", lambda m: m.deg("phi2_rad"), "21.61"),
    ("Vc2", lambda m: m.vc2, "0.8100"),
    ("Vinf2_sq", lambda m: m.v_inf2_sun_squared, "0.0943"),
    ("Vinf2", lambda m: m.v_inf2_sun, "0.3071"),
    _x("tan_beta2", lambda m: m.tan_beta2, "-7.2511", CANC),
    _x("beta2", lambda m: m.deg("beta2_rad"), "97.85", CANC),
    ("SU", lambda m: m.arrival_ref_speed_km_s, "3.5688"),
    _x("Vinf2_DU", lambda m: m.v_inf2, "2.5630", RED),
    _x("Vp", lambda m: m.v_p, "2.8961", RED),
    _x("dV_capt", lambda m: m.dv_capture, "-1.9462", TRANSP),
    _x("e_arr", lambda m: m.e_arrival, "8.2259", RED),
    ("nu_inf2", lambda m: m.deg("nu_inf2_rad"), "96.98"),
    _x("theta_capt", lambda m: m.deg("capture_angle_rad"), "194.83", CANC),
    # sobrevuelo
    _x("delta", lambda m: m.deg("turn_rad"), "13.96", RED),
    ("beta3", lambda m: m.deg("beta3_rad"), "83.89"),
    ("V3", lambda m: m.v3, "0.8963"),
    ("tan_phi3", lambda m: m.tan_phi3, "0.3623"),
    ("phi3", lambda m: m.deg("phi3_rad"), "19.92"),
    ("En3", lambda m: m.energy3, "-0.2545"),
    ("h3", lambda m: m.h3, "1.2842"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_mision(cid, get, official):
    m = mision()
    assert m.verified
    assert (D(get(m)) - D(official)).copy_abs() <= _tol(official), (cid, get(m), official)


def test_diagnosticos():
    """Reproduce las cifras de la fuente desde sus valores redondeados (comprueba el diagnóstico, no el motor)."""
    import math
    vinf = 0.3071 * 29.784852 / 3.5688
    assert abs(vinf - 2.5630) < 5e-5
    vp = math.sqrt(2.5630 ** 2 + 2 / 1.1)
    assert abs(vp - 2.8961) < 5e-5
    assert abs((math.sqrt(1 / 1.1) - 2.8961) - (-1.9426)) < 5e-5          # no −1.9462
    assert abs(1 + 1.1 * 2.5630 ** 2 - 8.2259) < 5e-5
    assert abs(2 * math.degrees(math.asin(1 / 8.2259)) - 13.96) < 1e-2     # 13.965 truncado
    b2 = 180 + math.degrees(math.atan(-7.2511))
    assert abs(b2 - 97.85) < 5e-3 and abs(97.85 + 96.98 - 194.83) < 1e-9
    den = 0.8261 * math.cos(math.radians(21.61)) - 0.8100
    assert abs(den) < 0.05                                                # cancelación


XFAIL_BOUNDS = {          # cota de la discrepancia explicada por el redondeo diagnosticado de la fuente
    "tan_beta2": "0.02", "beta2": "0.02", "theta_capt": "0.03", "Vinf2_DU": "0.001", "Vp": "0.001",
    "dV_capt": "0.005", "e_arr": "0.005", "delta": "0.015",
}


def test_discrepancias_acotadas():
    """Cada xfail difiere de la fuente solo lo que explica su diagnóstico (un error grande no se esconde)."""
    m = mision()
    params = {c.id: c.values for c in CASES if _is_param(c)}
    assert set(params) == set(XFAIL_BOUNDS)
    for cid, (_, get, official) in params.items():
        assert (D(get(m)) - D(official)).copy_abs() <= D(XFAIL_BOUNDS[cid]), cid


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (33, 8)
