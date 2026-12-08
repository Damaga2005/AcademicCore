# SPDX-License-Identifier: MIT
"""AE ecuación del cohete: ejemplo resuelto del curso Virginia Tech AOE 4134, cap. 6 (regla 11).

**Fuente.** Virginia Tech AOE 4134 *Astromechanics*, apuntes «6. Changing Orbits», pp. 21-22, ejemplo «Converting ΔV
into Fuel Consumption». Descargados el 2026-12-08 de <https://archive.aoe.vt.edu/lutze/AOE4134/6ChangingOrbits.pdf>.

**Enunciado.** Masa inicial 136 kg; ΔV = 1 DU/TU = 7.9054 km/s = 7905.4 m/s (se transcribe el valor en m/s
que da el enunciado); Isp = 400 s. Se pide el combustible y la fracción de combustible.

**Motor.** ``problems.propulsante_desde_masa_inicial`` con c = g0·Isp. g0 es la gravedad estándar del motor,
9.80665 m/s². La solución impresa usa 9.8066; las cifras pedidas no cambian.

**Tolerancia.** Una unidad del último dígito impreso.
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


def ej():
    return P.propulsante_desde_masa_inicial(initial_mass="136 kg", delta_v="7905.4 m/s", isp="400 s")


CASES = [
    ("m_fuel-kg", lambda r: r.propellant_mass_kg, "117.87"),
    ("fuel-fraction", lambda r: r.propellant_fraction, "0.87"),
    ("m0/mf", lambda r: r.mass_ratio, "7.5030"),
]


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c[0] for c in CASES])
def test_vt_cohete(cid, get, official):
    r = ej()
    assert r.verified
    assert (D(get(r)) - D(official)).copy_abs() <= _tol(official), (cid, get(r), official)


def test_recuento():
    assert len(CASES) == 3


def test_dominio_y_exclusion():
    from academic_core.domain.circuits.control.errors import ControlError
    with pytest.raises(ControlError):
        P.propulsante_desde_masa_inicial(initial_mass="136 kg", delta_v="1 m/s")
    with pytest.raises(ControlError):
        P.propulsante_desde_masa_inicial(initial_mass="136 kg", delta_v="1 m/s", isp="400 s",
                                         exhaust_velocity="3000 m/s")
    r0 = P.propulsante_desde_masa_inicial(initial_mass="136 kg", delta_v="0 m/s", exhaust_velocity="3000 m/s")
    assert r0.propellant_mass_kg == 0 and r0.verified
    # identidad independiente: con m0 y mf del motor, tsiolkovsky devuelve el mismo Δv
    r = ej()
    back = P.delta_v_cohete(initial_mass=f"{r.initial_mass_kg} kg", final_mass=f"{r.final_mass_kg} kg",
                            exhaust_velocity=f"{r.exhaust_velocity_m_s} m/s")
    assert abs(back.delta_v_m_s - D("7905.4")) < D("1E-30")
