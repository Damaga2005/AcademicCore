# SPDX-License-Identifier: MIT
"""AE propulsión: MIT 16.unified (Unified Engineering), problema P6 «sounding rocket», con su solución oficial (regla 11).

**Fuente.** MIT Unified Engineering, Spring Term 2004, *Problem P6 (Propulsion)*, enunciado
<https://web.mit.edu/16.unified/www/SPRING/propulsion/Homework/P6.html> y solución manuscrita «Unified Propulsion P6
Solutions — Waitz» <http://web.mit.edu/16.unified/www/SPRING/propulsion/Homework/P6sol.pdf> (una página escaneada,
leída renderizada). Descargados el 2026-12-08. Los datos de la solución (Tc = 4000 K, Ae = 0.01 m², 35/50 kg) son los
del enunciado de 2004 (la versión de 2005, ``p6new.html``, cambia los datos y no tiene solución publicada).

**Enunciado, transcrito:** Tc = 4000 K, Pc = 5 MPa, At = 0.0006 m², Ae = 0.01 m², propulsante 35 kg, masa total al
despegue 50 kg, R = 300 J/kg-K, γ = 1.35. (a) Isp y empuje al despegue; (b) altura alcanzada en vertical sin arrastre.

**Supuestos declarados:**
- La presión atmosférica al despegue no se da: se transcribe «1 atm».
- La solución define Isp = ue/g (sin término de presión); el motor lo da como ``isp_exit_velocity_s`` con
  g0 = 9.80665 m/s².
- En (b) el motor usa c = ue y el ṁ de la tobera (como la solución) y g = 9.80665 m/s² (el enunciado no da g).

**Motor:** ``tobera_garganta(gas_constant=…, exit_area=…)`` (Me por la rama supersónica) y ``ascenso_vertical(nozzle=…)``.

**Discrepancias** (``xfail`` estricto, con cota): h_bo = 22 532 m y Δh = 462 370 m: el motor da 22 530.65 m y
462 018 m con g0 = 9.80665 m/s². La solución usa g = 9.8 m/s² (con ese valor el motor reproduce ambos:
``test_g_de_la_fuente``, diagnóstico que no cuenta como caso).

**Errata no evaluada:** la línea de t_bo imprime «35 kg / 2.14 kg/s = 18.9 s»; 35/2.14 = 16.4, y 18.9 s corresponde a
ṁ = 1.85 kg/s, el valor del apartado (a). Se compara solo el resultado pedido (18.9 s).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

NOZZLE = dict(chamber_pressure="5 MPa", chamber_temperature="4000 K", k="1.35", gas_constant="300",
              throat_area="0.0006 m^2", exit_area="0.01 m^2")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


def pa():
    return P.tobera_garganta(**NOZZLE, ambient_pressure="1 atm")


def pb():
    return P.ascenso_vertical(initial_mass="50 kg", propellant_mass="35 kg", nozzle=NOZZLE)


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


G98 = "la solución usa g = 9.8 m/s²; el motor, g0 = 9.80665 m/s²"
CASES = [
    ("a-Me", pa, lambda x: x.exit_mach, "4.27"),
    ("a-Isp", pa, lambda x: x.isp_exit_velocity_s, "271"),
    ("a-ue", pa, lambda x: x.exit_velocity_m_s, "2654"),
    ("a-mdot", pa, lambda x: x.mass_flow_kg_s, "1.85"),
    ("a-pe-kPa", pa, lambda x: x.exit_pressure_kpa, "20.0"),
    ("a-T", pa, lambda x: x.thrust_n, "4102"),
    ("a-T-sin-presion", pa, lambda x: x.momentum_thrust_n, "4915"),
    ("b-tbo", pb, lambda x: x.burn_time_s, "18.9"),
    ("b-ubo", pb, lambda x: x.burnout_speed_m_s, "3010"),
    _x(G98, "b-hbo", pb, lambda x: x.burnout_height_m, "22532"),
    _x(G98, "b-dh", pb, lambda x: x.coast_height_m, "462370"),
    ("b-total-km", pb, lambda x: x.apex_height_km, "485"),
]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_mit_unified_p6(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_discrepancias_acotadas():
    bounds = {"b-hbo": D("1.5"), "b-dh": D("360")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_g_de_la_fuente():
    x = P.ascenso_vertical(initial_mass="50 kg", propellant_mass="35 kg", nozzle=NOZZLE, g="9.8 m/s^2")
    assert abs(x.burnout_height_m - D("22532")) <= 1 and abs(x.coast_height_m - D("462370")) <= 10


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES)) == (12, 2)
