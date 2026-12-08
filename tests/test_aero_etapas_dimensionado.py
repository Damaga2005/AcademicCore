# SPDX-License-Identifier: MIT
"""AE cohetes por etapas: dimensionado desde Δv y δ, reparto óptimo y sensibilidades de la carga (tests de dominio).

Evidencia independiente: barrido por fuerza bruta del reparto (sin el multiplicador de Lagrange), diferencias
finitas de la carga a Δv constante (resolviendo la carga por bisección con ``cohete_multietapa``) y equivalencia
Isp ↔ c.
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.orbital import problems as P

SIZE = dict(exhaust_velocities=["3000 m/s", "3500 m/s", "4400 m/s"], inert_fractions=["0.07", "0.09", "0.12"],
            payload="5000 kg")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def test_optimo_frente_a_barrido_tres_etapas():
    o = P.dimensionar_etapas(**SIZE, delta_v_total="9000 m/s")
    best = None
    for a in range(100, 3001, 25):
        for b in range(2000, 5001, 25):
            c = 9000 - a - b
            if c <= 0:
                continue
            try:
                m = P.dimensionar_etapas(**SIZE, delta_v=[f"{a} m/s", f"{b} m/s", f"{c} m/s"]).gross_mass_kg
            except ControlError:
                continue
            best = m if best is None or m < best else best
    assert o.gross_mass_kg <= best and (best - o.gross_mass_kg) / best < D("0.001")
    for dv in ("0.5", "-0.5"):    # perturbación pequeña fuera del óptimo → más masa
        s = [st.delta_v_m_s for st in o.stages]
        p = P.dimensionar_etapas(**SIZE, delta_v=[f"{s[0] + D(dv)} m/s", f"{s[1] - D(dv)} m/s", f"{s[2]} m/s"])
        assert p.gross_mass_kg > o.gross_mass_kg


def test_dimensionado_cumple_la_ecuacion_del_cohete():
    x = P.dimensionar_etapas(**SIZE, delta_v=["3000 m/s", "3000 m/s", "3000 m/s"])
    stages = [{"dry": f"{s.inert_mass_kg} kg", "propellant": f"{s.propellant_mass_kg} kg",
               "exhaust_velocity": f"{s.exhaust_velocity_m_s} m/s"} for s in x.stages]
    m = P.cohete_multietapa(stages=stages, payload="5000 kg")
    for r, s in zip(m.results, x.stages):
        assert abs(r.delta_v_m_s - D(3000)) < D("1E-30") and abs(r.inert_fraction - s.inert_fraction) < D("1E-40")


def _payload_for_dv(stages, target):
    lo, hi = D(1), D(20000)
    for _ in range(200):
        mid = (lo + hi) / 2
        dv = P.cohete_multietapa(stages=stages, payload=f"{mid} kg").delta_v_total_m_s
        lo, hi = (mid, hi) if dv > target else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.parametrize("k", [1, 2])
def test_sensibilidades_por_diferencias_finitas(k):
    base = [{"dry": "4000 kg", "propellant": "60000 kg", "exhaust_velocity": "3000 m/s"},
            {"dry": "1500 kg", "propellant": "15000 kg", "exhaust_velocity": "4200 m/s"}]
    x = P.cohete_multietapa(stages=base, payload="2000 kg")
    h = D(1)
    for key, view in (("dry", x.payload_per_inert), ("propellant", x.payload_per_propellant)):
        hi = [dict(s) for s in base]
        lo = [dict(s) for s in base]
        v = D(base[k - 1][key].split()[0])
        hi[k - 1][key] = f"{v + h} kg"
        lo[k - 1][key] = f"{v - h} kg"
        fd = (_payload_for_dv(hi, x.delta_v_total_m_s) - _payload_for_dv(lo, x.delta_v_total_m_s)) / (2 * h)
        assert abs(fd - view(k)) < D("1E-6"), (key, fd, view(k))


def test_isp_equivale_a_velocidad_de_salida():
    a = P.cohete_multietapa(stages=[{"dry": "100 kg", "propellant": "900 kg", "isp": "300 s"}], payload="10 kg")
    b = P.cohete_multietapa(stages=[{"dry": "100 kg", "propellant": "900 kg",
                                     "exhaust_velocity": "2941.995 m/s"}], payload="10 kg")
    assert a.delta_v_total_m_s == b.delta_v_total_m_s


@pytest.mark.parametrize("kw", [
    dict(delta_v=["3000 m/s"] * 3, delta_v_total="9000 m/s"), dict(),
    dict(delta_v=["3000 m/s", "3000 m/s"]),
    dict(delta_v=["9000 m/s", "100 m/s", "100 m/s"]),       # e^(−3) = 0.0498 < δ1 = 0.07
    dict(delta_v_total="30000 m/s"),                         # por encima de Σ −c ln δ
    dict(delta_v="3000 m/s"),
])
def test_rechazos_dimensionado(kw):
    with pytest.raises(ControlError) as e:
        P.dimensionar_etapas(**SIZE, **kw)
    assert e.value.status is ControlStatus.INVALID


def test_rechazos_fracciones():
    for ds in (["0.07", "1", "0.1"], ["-0.1", "0.09", "0.12"], ["0.07", "0.09"]):
        with pytest.raises(ControlError) as e:
            P.dimensionar_etapas(**dict(SIZE, inert_fractions=ds), delta_v=["3000 m/s"] * 3)
        assert e.value.status is ControlStatus.INVALID
    with pytest.raises(ControlError) as e:
        P.dimensionar_etapas(**dict(SIZE, inert_fractions=["1", "0.09", "0.12"]), delta_v_total="9000 m/s")
    assert e.value.status is ControlStatus.INVALID
    with pytest.raises(ControlError) as e:
        P.dimensionar_etapas(**dict(SIZE, inert_fractions=["0", "0.09", "0.12"]), delta_v_total="9000 m/s")
    assert e.value.status is ControlStatus.UNSUPPORTED


def test_rechazos_etapas():
    for st in ({"dry": "1 kg", "propellant": "9 kg"}, {"dry": "1 kg", "propellant": "9 kg", "isp": "300 s",
                                                         "exhaust_velocity": "3000 m/s"}):
        with pytest.raises(ControlError) as e:
            P.cohete_multietapa(stages=[st], payload="1 kg")
        assert e.value.status is ControlStatus.INVALID
    x = P.cohete_multietapa(stages=[{"dry": "1 kg", "propellant": "9 kg", "isp": "300 s"}], payload="1 kg")
    for k in (0, 2, True, "1"):
        with pytest.raises(ControlError):
            x.payload_per_inert(k)
