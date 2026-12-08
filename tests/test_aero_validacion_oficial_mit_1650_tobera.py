# SPDX-License-Identifier: MIT
"""AE propulsión: MIT 16.50 (primavera 2012), HWK 3(a) «A two-position nozzle», con su solución oficial (regla 11).

**Fuente.** MIT OpenCourseWare, 16.50 *Introduction to Propulsion Systems*, Spring 2012, enunciado «HWK no. 3» y
solución «Homework 3: Two-Position Nozzle». Descargados el 2026-12-08 de MIT OCW (páginas *Assignments*; ficheros
``hw3.pdf`` y ``sol3.pdf`` del curso). Se valida solo el apartado (a); (b)-(d) piden integrar la trayectoria de
ascenso con una ley pa(t) que el motor no modela (no soportado).

**Enunciado (a), transcrito:** Pc = 70 atm, Tc = 3300 K, γ = 1.2, M = 18 g/mol, At = 0.1 m²; campana interior
diseñada para pe1/pa0 = 0.4; empuje en vacío FV1 = ṁ·ue1 + pe1·Ae1 y en tierra F0 = FV1 − pa·Ae1. pa0 es la presión
ambiente en tierra; se transcribe como «1 atm» (supuesto declarado: el enunciado no da su valor numérico).

**Motor:** ``tobera_garganta`` (nueva) → ``throat_nozzle``: Γ, R, c*, ṁ, Me, Ae/At, Ae, ue, FV y F a pa.

**Discrepancias** (``xfail`` estricto, con cota):
- **ue1 = 3241 m/s:** el motor da 3249.2 m/s. La propia solución es incoherente con ese valor: su FV1 = 1.2842E6 N
  exige ue1 = (FV1 − pe1·Ae1)/ṁ ≈ 3249 m/s (ver ``test_ue_oficial_incoherente_con_su_fv``); 3241 es errata.
- **FV1 = 1.2842E6 N y F0 = 1.0995E6 N:** el motor da 1.28447E6 y 1.09972E6 N con 1 atm = 101 325 Pa. La solución
  convierte con 1 atm = 1.013E5 Pa (impreso en sus cuentas); todas las presiones escalan y el empuje sale un 0.025 %
  menor. Con esa convención el motor reproduce ambos valores (``test_convencion_de_la_fuente``, diagnóstico que no
  cuenta como caso).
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


def hw3a():
    return P.tobera_garganta(chamber_pressure="70 atm", chamber_temperature="3300 K", k="1.2", molar_mass="18",
                             throat_area="0.1 m^2", exit_to_ambient_ratio="0.4", ambient_pressure="1 atm")


def _x(reason, cid, get, o):
    return pytest.param(cid, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


ATM = "la solución convierte con 1 atm = 1.013E5 Pa; el motor usa 101 325 Pa"
CASES = [
    ("a-Gamma", lambda x: x.gamma_function, "0.6485"),
    ("a-R", lambda x: x.gas_constant_j_kg_k, "461.9"),
    ("a-cstar", lambda x: x.c_star_m_s, "1903.7"),
    ("a-mdot", lambda x: x.mass_flow_kg_s, "372.5"),
    ("a-Me1", lambda x: x.exit_mach, "3.695"),
    ("a-Ae1/At", lambda x: x.area_ratio, "18.234"),
    ("a-Ae1", lambda x: x.exit_area_m2, "1.8234"),
    _x("errata: la FV1 oficial exige ue1 ≈ 3249 m/s", "a-ue1", lambda x: x.exit_velocity_m_s, "3241"),
    _x(ATM, "a-FV1", lambda x: x.vacuum_thrust_n, "1.2842E6"),
    _x(ATM, "a-F0", lambda x: x.thrust_n, "1.0995E6"),
]
UNSUPPORTED = ["(b): v en ascenso con pa(t) integrada en la trayectoria (el motor no tiene ese modelo)",
               "(c)-(d): optimización del instante de transición y del área de la campana exterior"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_mit_1650_hw3a(cid, get, official):
    x = hw3a()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_discrepancias_acotadas():
    bounds = {"a-ue1": D("9"), "a-FV1": D("280"), "a-F0": D("220")}
    x = hw3a()
    for c in CASES:
        if _is_param(c):
            cid, get, o = c.values
            assert (D(get(x)) - D(o)).copy_abs() <= bounds[cid], cid


def test_ue_oficial_incoherente_con_su_fv():
    # Solo valores oficiales impresos: (FV1 − 0.4·1.013E5·Ae1)/ṁ.
    ue = (D("1.2842E6") - D("0.4") * D("1.013E5") * D("1.8234")) / D("372.5")
    assert abs(ue - D("3249")) < 1 and abs(ue - D("3241")) > 7


def test_convencion_de_la_fuente():
    # Diagnóstico (no es caso): presiones en Pa con 1 atm = 1.013E5 Pa como en las cuentas de la solución.
    x = P.tobera_garganta(chamber_pressure="7.091E6 Pa", chamber_temperature="3300 K", k="1.2", molar_mass="18",
                          throat_area="0.1 m^2", exit_to_ambient_ratio="0.4", ambient_pressure="1.013E5 Pa")
    assert abs(x.vacuum_thrust_n - D("1.2842E6")) <= 100
    assert abs(x.thrust_n - D("1.0995E6")) <= 100


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (10, 3, 2)
