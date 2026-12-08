# SPDX-License-Identifier: MIT
"""AE propulsión: ejemplos resueltos de los apuntes oficiales TU Delft AE2203 *Rocket propulsion* (regla 11).

**Fuente.** Zandbergen, B. T. C. (2011). *Rocket propulsion: Lecture Notes for AE2203, 2011/2012*. Delft University of
Technology (repositorio TU Delft, licencia CC0, «Reader_rocket_propulsion_incl_errata.pdf»), descargado el 2026-12-08 de
<https://pure.tudelft.nl/ws/portalfiles/portal/247200505/Reader_rocket_propulsion_incl_errata.pdf>. Texto extraído
con ``pdftotext``; los números se leyeron en ese texto.

**Casos:**
- **Cap. 3, ejemplo 1** (p. 18-19): gas a 500 K, M = 20 g/mol, γ = 1.4, 5 bar, garganta 0.1 m², expansión a la
  presión ambiente de 1 bar. ``tobera_garganta(exit_pressure="1 bar", ambient_pressure="1 bar")``.
- **Cap. 3, ejemplo 2** (p. 19): la misma, con Ae/At = 2. ``tobera_garganta(exit_area_ratio="2")``.
- **Cap. 5.2, ejemplos** (p. 31): regresión 2 cm/s durante 100 s → espesor; grano frontal ρ = 1600 kg/m³,
  r = 8 mm/s, D = 1 m → gasto. ``grano_solido`` (nuevo).

**Discrepancias** (``xfail`` estricto, con cota): en el ejemplo 2 los apuntes dan ve = 943.5 m/s, empuje de cantidad
de movimiento 70.86 kN y total 60.51 kN («slightly more than … 55.0 kN»). Con pc/pe = 10.65 (que el motor sí
reproduce) la fórmula de ve del propio ejemplo 1 da 845.4 m/s, 63.49 kN y 52.88 kN. Una tobera sobreexpandida
(pe = 0.47 bar < pa = 1 bar) no puede superar a la adaptada: ``test_adaptada_da_el_maximo``.

**No soportado:** «diámetro del cohete de al menos 4 m» (depende de la geometría de la figura 15, no transcrita).
"""

from __future__ import annotations

import decimal
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.orbital import problems as P

GAS = dict(chamber_pressure="5 bar", chamber_temperature="500 K", k="1.4", molar_mass="20", throat_area="0.1 m^2",
           ambient_pressure="1 bar")


@pytest.fixture(autouse=True)
def _fifty():
    with decimal.localcontext() as c:
        c.prec = 50
        yield


e1 = lambda: P.tobera_garganta(**GAS, exit_pressure="1 bar")  # noqa: E731
e2 = lambda: P.tobera_garganta(**GAS, exit_area_ratio="2")  # noqa: E731
s1 = lambda: P.grano_solido(burn_rate="2 cm/s", burn_time="100 s")  # noqa: E731
s2 = lambda: P.grano_solido(burn_rate="8 mm/s", density="1600 kg/m^3", end_burning_diameter="1 m")  # noqa: E731


def _x(reason, cid, f, get, o):
    return pytest.param(cid, f, get, o, marks=pytest.mark.xfail(strict=True, reason=reason), id=cid)


E2X = "errata de los apuntes: ve no sale de la fórmula del ejemplo 1 con pc/pe = 10.65"
CASES = [
    ("3-e1-ve", e1, lambda x: x.exit_velocity_m_s, "732"),
    ("3-e1-Te", e1, lambda x: x.exit_temperature_k, "316"),
    ("3-e1-Gamma", e1, lambda x: x.gamma_function, "0.6847"),
    ("3-e1-R", e1, lambda x: x.gas_constant_j_kg_k, "415.7"),
    ("3-e1-mdot", e1, lambda x: x.mass_flow_kg_s, "75.1"),
    ("3-e1-Ae/At", e1, lambda x: x.area_ratio, "1.346"),
    ("3-e1-De", e1, lambda x: x.exit_diameter_m, "0.414"),
    ("3-e1-F-kN", e1, lambda x: x.thrust_kn, "55.0"),
    ("3-e2-De", e2, lambda x: x.exit_diameter_m, "0.50"),
    ("3-e2-pc/pe", e2, lambda x: x.pressure_ratio, "10.65"),
    ("3-e2-pe", e2, lambda x: x.exit_pressure_pa, "0.469E5"),
    ("3-e2-Fp-kN", e2, lambda x: x.pressure_thrust_kn, "-10.61"),
    _x(E2X, "3-e2-ve", e2, lambda x: x.exit_velocity_m_s, "943.5"),
    _x(E2X, "3-e2-Fm-kN", e2, lambda x: x.momentum_thrust_kn, "70.86"),
    _x(E2X, "3-e2-F-kN", e2, lambda x: x.thrust_kn, "60.51"),
    ("5.2-espesor", s1, lambda x: x.web_thickness_m, "2"),
    ("5.2-mdot", s2, lambda x: x.mass_flow_kg_s, "10.1"),
]
UNSUPPORTED = ["5.2: diámetro mínimo del cohete de 4 m (geometría de la figura 15)"]


def _is_param(c):
    return hasattr(c, "marks")


def _tol(o):
    return D(1).scaleb(D(o).as_tuple().exponent)


@pytest.mark.parametrize("cid,f,get,official", CASES, ids=[c.id if _is_param(c) else c[0] for c in CASES])
def test_tudelft_ae2203(cid, f, get, official):
    x = f()
    assert x.verified
    assert (D(get(x)) - D(official)).copy_abs() <= _tol(official), (cid, get(x), official)


def test_discrepancias_acotadas():
    bounds = {"3-e2-ve": D("99"), "3-e2-Fm-kN": D("7.4"), "3-e2-F-kN": D("7.7")}
    for c in CASES:
        if _is_param(c):
            cid, f, get, o = c.values
            assert (D(get(f())) - D(o)).copy_abs() <= bounds[cid], cid


def test_adaptada_da_el_maximo():
    # La tobera adaptada (pe = pa) da el empuje máximo: el 60.51 kN «mayor que 55.0 kN» de los apuntes es imposible.
    assert e2().thrust_n < e1().thrust_n
    for r in ("1.2", "1.5", "1.8"):
        assert P.tobera_garganta(**GAS, exit_area_ratio=r).thrust_n < e1().thrust_n


def test_recuento():
    assert (len(CASES), sum(_is_param(c) for c in CASES), len(UNSUPPORTED)) == (17, 3, 1)
