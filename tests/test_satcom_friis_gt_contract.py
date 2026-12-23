# SPDX-License-Identifier: MIT
"""Canonical link-budget contract shared by AerospaceLab, CircuitsLab and SignalsLab (2026-12-20).

* AE-1: G/T = Grx − Lrx − 10·log10(Tsys) at the LNA input, and C/N0 equals
  C − N0 at the same plane.  The regression uses the roadmap example
  (PENDIENTES_MOTOR_REDISENO_UI.md AE-1): Ptx 100 W, Gtx 34 dBi, Ltx 1 dB,
  12 GHz, 38 000 km, Grx 40 dBi and Tsys 150 K give C/N0 = 94.21 / 91.21 /
  84.21 dBHz for Lrx = 0 / 3 / 10 dB.  That value is the roadmap's own
  calculation, not an official solution.
* AE-12: one Friis engine.  ``satcom.noise.friis_noise_factor`` agrees with
  ``friis_temperature`` and with a closed form computed here.
  ``rf_sistemas.calc_ruido_rf`` (CircuitsLab) and ``trs_noise_link``
  (SignalsLab) both use it.
"""
import ast
import math
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link as L
from academic_core.domain.circuits.satcom import noise as N
from academic_core.domain.circuits.satcom.antennas import Antenna
from academic_core.domain.circuits.circuits.contrato import VERIFICADO

ROOT = Path(__file__).resolve().parents[1]


def _leg(lrx):
    return L.LinkLeg(direction="downlink", ptx_w=D(100), tx_antenna=Antenna(gain_dbi=D(34)), ltx_db=D(1),
                     freq_hz=D("12e9"), distance_m=D("38e6"), rx_antenna=Antenna(gain_dbi=D(40)),
                     lrx_db=D(lrx), tsys_k=D(150), bandwidth_hz=D("36e6"))


@pytest.mark.parametrize("lrx,cn0", [(0, "94.21"), (3, "91.21"), (10, "84.21")])
def test_ae1_cn0_drops_db_for_db_with_lrx(lrx, cn0):
    leg = _leg(lrx)
    assert abs(L.cn0_dbhz(leg).value - D(cn0)) <= D("0.005")  # roadmap gives 2 decimals
    # independent closed form, float: C - N0 at the LNA input
    fspl = 20 * math.log10(4 * math.pi * 38e6 * 12e9 / 299792458.0)
    c = 10 * math.log10(100) + 34 - 1 - fspl - lrx + 40
    n0 = 10 * math.log10(1.380649e-23 * 150)
    assert float(L.cn0_dbhz(leg).value) == pytest.approx(c - n0, abs=1e-9)
    assert float(L.g_over_t_dbk(leg).value) == pytest.approx(40 - lrx - 10 * math.log10(150), abs=1e-12)
    # internal consistency at plane P4: C/N0 = Pr - 10 log10(k Tsys)
    pr = float(L.received_power_dbw(leg).value)
    assert float(L.cn0_dbhz(leg).value) == pytest.approx(pr - n0, abs=1e-12)


def test_ae1_g_over_t_without_lrx_is_unchanged():
    leg = _leg(0)
    assert L.g_over_t_dbk(leg).value == N.g_over_t_dbk(D(40), D(150))


def _db(x):
    with localcontext() as c:
        c.prec = 60
        return D(10) ** (D(x) / 10)


STAGES = [
    [(_db(2), D(100)), (D(2), D("0.5")), (_db(8), D(10))],
    [(D("1.2"), D(1000))],
    [(D(4), D("0.25")), (D("1.3"), D(316)), (D(10), D(1000))],
]


@pytest.mark.parametrize("stages", STAGES)
def test_friis_noise_factor_equals_temperature_form_and_closed_form(stages):
    f = N.friis_noise_factor(stages)
    with localcontext() as c:
        c.prec = 60
        te = N.friis_temperature(tuple((g, 290 * (x - 1)) for x, g in stages))
        assert abs(D(290) * (f - 1) - te) <= D("1e-40")
    fl = [(float(x), float(g)) for x, g in stages]
    acc, ref = 1.0, 0.0
    for k, (x, g) in enumerate(fl):
        ref += x if k == 0 else (x - 1) / acc
        acc *= g
    assert float(f) == pytest.approx(ref, rel=1e-14)


def test_friis_noise_factor_domain():
    assert N.friis_noise_factor([(D(1), D(10)), (D(1), D(5))]) == 1  # noiseless chain
    assert N.friis_noise_factor([(D(2), D("0.5")), (D(1), D(10))]) == 2  # attenuator then ideal
    for bad in ([], [(D("0.9"), D(10))], [(D(2), D(0))], [(D(2), 10)], [(True, D(1))],
                [(D("NaN"), D(1))], [(D(2), D(1))] * 65, [(D(2),)]):
        with pytest.raises(ControlError):
            N.friis_noise_factor(bad)


def test_rf_sistemas_calc_ruido_rf_uses_the_canonical_cascade():
    from academic_core.domain.circuits.circuits import rf_sistemas as R

    src = (ROOT / "src/academic_core/domain/circuits/circuits/rf_sistemas.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "calc_ruido_rf")
    names = {x.id for x in ast.walk(fn) if isinstance(x, ast.Name)}
    assert "_friis_noise_factor" in names
    etapas = [(2, 20), (3, -3), (8, 10)]
    res = R.calc_ruido_rf(etapas)
    stages = [(_db(nf), _db(g)) for nf, g in etapas]
    with localcontext() as c:
        c.prec = 60
        assert abs(res.valor["F"] - N.friis_noise_factor(stages)) <= D("1e-40")
    assert res.sello.veredicto == VERIFICADO  # its two independent second paths agree
    with pytest.raises(Exception):
        R.calc_ruido_rf([(-1, 10)])
