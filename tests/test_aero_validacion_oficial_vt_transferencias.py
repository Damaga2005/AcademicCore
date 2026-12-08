# SPDX-License-Identifier: MIT
"""AE transferencias heliocéntricas canónicas: ejemplos de Virginia Tech AOE 4134, cap. 6 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics* (Lutze), apuntes «6. Changing Orbits», pp. 8-19.
Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/6ChangingOrbits.pdf>.

Datos de la fuente: unidades canónicas del Sol, μ = 1 AU³/TU², 1 AU/TU = 29.7848 km/s y
1 TU = 58.1328 días.

**Ejemplos y motor:**
- **U-Hoh (pp. 8-9):** Hohmann de la órbita de la Tierra (1 AU) a la de Urano (19.28 AU): ΔV, tiempo de vuelo.
  ``problems.transferencia_tangente_perihelio(transfer="hohmann")``.
- **U-fase (p. 11):** ángulo de fase en el lanzamiento para ese viaje. La misma entrada.
- **esc (p. 9):** ΔV de escape del sistema solar desde 1 AU. Es el ΔV1 de la parábola.
- **U-par (pp. 12-13):** transferencia parabólica tangente a la órbita de la Tierra y no tangente a la de Urano;
  ν, φ, V y ΔV2 por la ley de cosenos. ``problems.transferencia_tangente_perihelio(transfer="parabola")``.
- **M (pp. 14-19):** ida y vuelta Tierra (1 AU) → Marte (1.524 AU) por Hohmann, con conjunción en la época
  (fase 0). Incluye ΔV, TOF, esperas, posiciones, ángulos de fase y el diario del viaje.
  ``problems.ida_y_vuelta_canonica``.

**Discrepancias** (``xfail`` estricto). Cada una se reproduce en ``test_diagnosticos``:
- **Intermedios redondeados:**
  - U-Hoh, 15.9378 km/s: 0.5351·29.7848 = 15.93785. El motor da 15.93872.
  - U-Hoh, 5896.956 días: 101.4394·58.1328 = 5896.9564. El motor da 5896.9582.
  - U-fase, 111.348°: π − 1.1982 = 1.94339 rad = 111.3482°. El motor da 111.3455°.
  - U-par, 10.413 km/s: 0.3496·29.7848 = 10.4128. El motor da 10.4115.
  - M, espera hasta el lanzamiento, 11.7586 TU y 683.56 días: con n2 = 0.5315 redondeado sale 11.7585 TU.
    El motor da 11.7593 TU y 683.60 días. Los días de la fuente salen de su 11.7586. No se reproduce
    exactamente; la discrepancia está acotada por 1E-3 TU.
- **Erratas:**
  - U-Hoh, V_aT = 0.0175 AU/TU: se escribe 0.0715 en la línea siguiente, que coincide.
  - U-par, φ = 76.838°: 153.671/2 = 76.8355.
  - M, posición de Marte en t_L1 = 44.46° en el diario: la fase de la misma fila es 44.36°.

**Dentro de la tolerancia** (una unidad de la última cifra impresa), aunque la fuente redondee o trunque:
16.15 años, 1.9434 rad, cos ν = −0.8962, 22.74 km/s, 5.5960 km/s y 1.8715 años.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital import problems as P


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


MU, REF, TU = "1 AU^3/TU^2", "29.7848 km/s", "58.1328 days"


def u_hoh():
    return P.transferencia_tangente_perihelio(mu=MU, r1="1 AU", r2="19.28 AU", transfer="hohmann",
                                              time_unit=TU, reference_speed=REF)


def u_par():
    return P.transferencia_tangente_perihelio(mu=MU, r1="1 AU", r2="19.28 AU", transfer="parabola",
                                              reference_speed=REF)


def mars():
    return P.ida_y_vuelta_canonica(mu=MU, r_home="1 AU", r_target="1.524 AU", phase_epoch="0 deg",
                                   time_unit=TU, reference_speed=REF)


def _ev(label, attr):
    return lambda x: getattr(x.event(label), attr)


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


RED, TRUNC, ERR, DOBLE = ("intermedio redondeado", "valor truncado", "errata de la fuente", "doble redondeo")

CASES = [
    # -- Urano, Hohmann (pp. 8-9)
    ("U-Hoh-VpT", u_hoh, lambda x: x.v1, "1.3789"),
    ("U-Hoh-Vc1", u_hoh, lambda x: x.vc1, "1"),
    ("U-Hoh-dVp", u_hoh, lambda x: x.dv1, "0.3789"),
    _x(ERR, "U-Hoh-VaT-0.0175", u_hoh, lambda x: x.v2, "0.0175"),
    ("U-Hoh-VaT", u_hoh, lambda x: x.v2, "0.0715"),
    ("U-Hoh-Vc2", u_hoh, lambda x: x.vc2, "0.2277"),
    ("U-Hoh-dVa", u_hoh, lambda x: x.dv2, "0.1562"),
    ("U-Hoh-dVtot", u_hoh, lambda x: x.dv_total, "0.5351"),
    _x(RED, "U-Hoh-dVtot-km", u_hoh, lambda x: x.km_s("dv_total"), "15.9378"),
    ("U-Hoh-TOF", u_hoh, lambda x: x.tof, "101.4394"),
    _x(RED, "U-Hoh-TOF-d", u_hoh, lambda x: x.tof_days, "5896.956"),
    ("U-Hoh-TOF-yr", u_hoh, lambda x: x.tof_years, "16.15"),
    # -- Urano, ángulo de fase (p. 11)
    ("U-fase-n2TOF", u_hoh, lambda x: -x.n2_tof, "-1.1982"),
    ("U-fase-rad", u_hoh, lambda x: x.phase_launch_rad, "1.9434"),
    _x(RED, "U-fase-deg", u_hoh, lambda x: x.deg("phase_launch_rad"), "111.348"),
    # -- escape del sistema solar (p. 9) = ΔV1 de la parábola
    ("esc-dV", u_par, lambda x: x.dv1, "0.4142"),
    # -- Urano, parábola no tangente (pp. 12-13)
    ("U-par-dV1", u_par, lambda x: x.dv1, "0.4142"),
    ("U-par-cosnu", u_par, lambda x: x.cos_nu2, "-0.8962"),
    ("U-par-nu", u_par, lambda x: x.deg("nu2_rad"), "153.671"),
    _x(ERR, "U-par-phi", u_par, lambda x: x.deg("phi2_rad"), "76.838"),
    ("U-par-Vtrans", u_par, lambda x: x.v2, "0.3221"),
    ("U-par-Vc", u_par, lambda x: x.vc2, "0.2277"),
    ("U-par-dV2", u_par, lambda x: x.dv2, "0.3496"),
    _x(RED, "U-par-dV2-km", u_par, lambda x: x.km_s("dv2"), "10.413"),
    ("U-par-dVtot", u_par, lambda x: x.dv_total, "0.7638"),
    ("U-par-dVtot-km", u_par, lambda x: x.km_s("dv_total"), "22.74"),
    # -- Marte, ida y vuelta (pp. 14-19)
    ("M-Vc1", mars, lambda x: x.transfer.vc1, "1"),
    ("M-Vc2", mars, lambda x: x.transfer.vc2, "0.8100"),
    ("M-VpT", mars, lambda x: x.transfer.v1, "1.0989"),
    ("M-dVp", mars, lambda x: x.transfer.dv1, "0.0989"),
    ("M-dVp-km", mars, lambda x: x.transfer.km_s("dv1"), "2.9461"),
    ("M-dVa", mars, lambda x: x.transfer.dv2, "0.0890"),
    ("M-dVa-km", mars, lambda x: x.transfer.km_s("dv2"), "2.6500"),
    ("M-dVtot", mars, lambda x: x.transfer.dv_total, "0.1879"),
    ("M-dVtot-km-p15", mars, lambda x: x.transfer.km_s("dv_total"), "5.5960"),
    ("M-dVtot-km-p19", mars, lambda x: x.transfer.km_s("dv_total"), "5.5961"),
    ("M-TOF", mars, lambda x: x.transfer.tof, "4.4539"),
    ("M-TOF-d", mars, lambda x: x.transfer.tof_days, "258.92"),
    ("M-TOF-yr", mars, lambda x: x.transfer.tof_years, "0.7089"),
    ("M-n1", mars, lambda x: x.n1, "1"),
    ("M-n2", mars, lambda x: x.n2, "0.5315"),
    _x(RED, "M-espera-TU", mars, lambda x: x.wait_launch, "11.7586"),
    _x(RED, "M-espera-d", mars, lambda x: x.days("wait_launch"), "683.56"),
    ("M-espera-yr", mars, lambda x: x.years("wait_launch"), "1.8715"),
    ("M-fase-n2TOF", mars, lambda x: -x.transfer.n2_tof, "-2.3673"),
    ("M-fase-rad", mars, lambda x: x.transfer.phase_launch_rad, "0.7742"),
    ("M-fase-deg", mars, lambda x: x.transfer.deg("phase_launch_rad"), "44.3612"),
    # llegada a Marte, t2
    ("M-t2-th1", mars, _ev("t2", "theta1_rad"), "4.4539"),
    ("M-t2-th2", mars, _ev("t2", "theta2_rad"), "3.1416"),
    ("M-t2-fase-rad", mars, _ev("t2", "phase_rad"), "-1.3123"),
    ("M-t2-fase-rad+", mars, _ev("t2", "phase_positive_rad"), "4.9709"),
    ("M-t2-fase-deg", mars, _ev("t2", "phase_deg"), "-75.1888"),
    ("M-t2-fase-deg+", mars, _ev("t2", "phase_positive_deg"), "284.8112"),
    # espera en Marte
    ("M-espera-Marte-TU", mars, lambda x: x.wait_target, "7.8096"),
    ("M-espera-Marte-d", mars, lambda x: x.days("wait_target"), "453.99"),
    # salida de Marte, t_L2
    ("M-tL2-th2-rad", mars, _ev("t_L2", "theta2_rad"), "7.2926"),
    ("M-tL2-th2-deg", mars, _ev("t_L2", "theta2_deg"), "417.8333"),
    ("M-tL2-th1-rad", mars, _ev("t_L2", "theta1_rad"), "12.2635"),
    ("M-tL2-th1-deg", mars, _ev("t_L2", "theta1_deg"), "702.6446"),
    ("M-tL2-fase-crudo", mars, _ev("t_L2", "phase_raw_rad"), "-4.9709"),
    ("M-tL2-fase-rad", mars, _ev("t_L2", "phase_rad"), "1.3123"),
    ("M-tL2-fase-deg", mars, _ev("t_L2", "phase_deg"), "75.1888"),
    # llegada a la Tierra, t4
    ("M-t4-th2-rad", mars, _ev("t4", "theta2_rad"), "9.6599"),
    ("M-t4-th2-deg", mars, _ev("t4", "theta2_deg"), "553.4722"),
    ("M-t4-th2-red", mars, _ev("t4", "theta2_reduced_deg"), "193.4722"),
    ("M-t4-th1-rad", mars, _ev("t4", "theta1_rad"), "16.7173"),
    ("M-t4-th1-deg", mars, _ev("t4", "theta1_deg"), "957.8333"),
    ("M-t4-th1-red", mars, _ev("t4", "theta1_reduced_deg"), "237.8333"),
    ("M-t4-fase-crudo", mars, _ev("t4", "phase_raw_rad"), "-7.0574"),
    ("M-t4-fase-rad", mars, _ev("t4", "phase_rad"), "-0.7742"),
    ("M-t4-fase-deg", mars, _ev("t4", "phase_deg"), "-44.3612"),
    # diario del viaje (pp. 18-19)
    ("M-log-tL1-t", mars, _ev("t_L1", "t"), "0"),
    ("M-log-tL1-tierra", mars, _ev("t_L1", "theta1_deg"), "0"),
    _x(ERR, "M-log-tL1-marte", mars, _ev("t_L1", "theta2_deg"), "44.46"),
    ("M-log-tL1-fase", mars, _ev("t_L1", "phase_deg"), "44.36"),
    ("M-log-t2-t", mars, _ev("t2", "t"), "4.4539"),
    ("M-log-t2-d", mars, lambda x: x.event_days("t2"), "258.92"),
    ("M-log-t2-tierra", mars, _ev("t2", "theta1_deg"), "255.19"),
    ("M-log-t2-marte", mars, _ev("t2", "theta2_deg"), "180.00"),
    ("M-log-t2-fase", mars, _ev("t2", "phase_deg"), "-75.19"),
    ("M-log-tL2-t", mars, _ev("t_L2", "t"), "12.2635"),
    ("M-log-tL2-d", mars, lambda x: x.event_days("t_L2"), "712.91"),
    ("M-log-tL2-tierra", mars, _ev("t_L2", "theta1_deg"), "702.64"),
    ("M-log-tL2-tierra-red", mars, _ev("t_L2", "theta1_reduced_deg"), "342.64"),
    ("M-log-tL2-marte", mars, _ev("t_L2", "theta2_deg"), "417.83"),
    ("M-log-tL2-marte-red", mars, _ev("t_L2", "theta2_reduced_deg"), "57.83"),
    ("M-log-tL2-fase", mars, _ev("t_L2", "phase_deg"), "75.19"),
    ("M-log-t4-t", mars, _ev("t4", "t"), "16.7173"),
    ("M-log-t4-d", mars, lambda x: x.event_days("t4"), "971.83"),
    ("M-log-t4-yr", mars, lambda x: x.event_years("t4"), "2.66"),
    ("M-log-t4-tierra", mars, _ev("t4", "theta1_deg"), "957.83"),
    ("M-log-t4-tierra-red", mars, _ev("t4", "theta1_reduced_deg"), "237.83"),
    ("M-log-t4-marte", mars, _ev("t4", "theta2_deg"), "553.47"),
    ("M-log-t4-marte-red", mars, _ev("t4", "theta2_reduced_deg"), "193.47"),
    ("M-log-t4-fase", mars, _ev("t4", "phase_deg"), "-44.36"),
]
UNSUPPORTED: list = []


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_vt_transferencias(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_diagnosticos():
    pi = decimal_pi()
    assert abs(D("0.5351") * D("29.7848") - D("15.9378")) < D("0.00005")
    assert abs(D("101.4394") * D("58.1328") - D("5896.956")) < D("0.0005")
    y = D("5896.956") / D("365.25")
    assert y.quantize(D("0.001")) == D("16.145") and abs(y - D("16.14")) < D("0.005")
    assert abs((pi - D("1.1982")) - D("1.9434")) < D("0.00005")
    assert abs((pi - D("1.1982")) * 180 / pi - D("111.348")) < D("0.0005")
    assert abs(D("0.3496") * D("29.7848") - D("10.413")) < D("0.0005")
    assert (D(2) / D("19.28") - 1) < D("-0.89625")          # −0.896266: truncado a −0.8962
    assert D("153.671") / 2 == D("76.8355")
    assert abs((D("0.5315") * D("4.4539") + pi) / (1 - D("0.5315")) - D("11.7585")) < D("0.00005")
    assert abs(D("11.7586") * D("58.1328") - D("683.56")) < D("0.005")
    assert abs(D("683.56") / D("365.25") - D("1.8715")) < D("0.00005")
    assert abs(D("1.3789") / D("19.28") - D("0.0715")) < D("0.00005")   # V_aT = r_p V_p / r_a


def test_discrepancias_acotadas():
    bounds = {"U-Hoh-VaT-0.0175": D("0.06"), "M-log-tL1-marte": D("0.11")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds.get(cid, D("0.05")), cid


def test_espera_acotada():
    assert (mars().wait_launch - D("11.7586")).copy_abs() <= D("0.001")


def test_rechazo_unidades_mezcladas():
    with pytest.raises(ControlError):
        P.transferencia_tangente_perihelio(mu="1.32712E20 m^3/s^2", r1="1 AU", r2="19.28 AU", transfer="hohmann")
    with pytest.raises(ControlError):
        P.transferencia_tangente_perihelio(mu=MU, r1="1.496E8 km", r2="19.28 AU", transfer="hohmann")


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (95, 9, 0)
