# SPDX-License-Identifier: MIT
"""SIG-GAP-07: boundaries with the other Labs.

Every SignalsLab adapter is checked two ways:
(a) against a direct call to the canonical engine (Decimal, another Lab), which
    shows the adapter delegates and adds no arithmetic of its own;
(b) against a closed form written in this test, which shows that the
    canonical engine and the adapter answer the physics.
On top of that:
* a three-way contrast of the Friis cascade (Signals, satcom, CircuitsLab's
  rf_sistemas exercise calculator);
* regressions for the silent sentinels that delegation removed;
* the TRS 230918 / communications import separation;
* the shared fixed-point conventions.
"""

from __future__ import annotations

import ast
import cmath
import math
import random
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.circuits.math import decimal_pi

from academic_core.domain.circuits.comms import constellation as comms_const
from academic_core.domain.circuits.comms.metrics import q_function as comms_q
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.rf import lines as rf_lines
from academic_core.domain.circuits.rf import margins as rf_margins
from academic_core.domain.circuits.rf import matching as rf_matching
from academic_core.domain.circuits.satcom import link as sat_link
from academic_core.domain.circuits.satcom import noise as sat_noise
from academic_core.domain.circuits.satcom.antennas import Antenna
from academic_core.domain.circuits.satcom.losses import LossEntry
from academic_core.domain.signals import transmission_lines as tl
from academic_core.domain.signals.s_parameters import SMatrix

ROOT = Path(__file__).resolve().parents[1]
SIG = ROOT / "src" / "academic_core" / "domain" / "signals"
C0 = 299792458.0


def D(x):
    return Decimal(float(x))  # exact binary value, as the adapters convert


def DC(z):
    return DecimalComplex(D(complex(z).real), D(complex(z).imag))


def _loads(n=40, seed=7):
    rng = random.Random(seed)
    return [complex(rng.uniform(0.5, 300.0), rng.uniform(-300.0, 300.0)) for _ in range(n)]


# =========================================================================== RF

def test_rf_reflection_and_margins_delegate_and_match_closed_forms():
    for zl in _loads():
        g = tl.load_reflection_coefficient(zl, 50.0)
        canon = rf_lines.reflection_coefficient(rf_lines.load_impedance(DC(zl)), DC(50.0)).require_finite()
        assert g == complex(float(canon.re), float(canon.im))
        assert g == pytest.approx((zl - 50) / (zl + 50), rel=1e-13, abs=1e-15)
        m = abs(g)
        assert tl.calculate_vswr(g) == float(rf_margins.vswr(DC(g)).value)
        assert tl.calculate_vswr(g) == pytest.approx((1 + m) / (1 - m), rel=1e-12)
        assert tl.calculate_return_loss_db(g) == pytest.approx(-20 * math.log10(m), rel=1e-12)
        assert tl.calculate_mismatch_loss_db(g) == pytest.approx(-10 * math.log10(1 - m * m), rel=1e-11)


def test_rf_input_impedance_and_rotation_delegate():
    rng = random.Random(3)
    for zl in _loads(25, 11):
        gam = complex(rng.uniform(0.0, 0.5), rng.uniform(1.0, 60.0))
        d = rng.uniform(0.0, 0.7)
        zin = tl.input_impedance_line(zl, 50.0, gam, d)
        line = rf_lines.LineZGamma(DC(50.0), rf_lines.PropagationConstant(D(gam.real), D(gam.imag)), D(d))
        canon = rf_lines.input_impedance(line, rf_lines.load_impedance(DC(zl))).require_finite()
        assert zin == complex(float(canon.re), float(canon.im))
        th = cmath.tanh(gam * d)
        assert zin == pytest.approx(50 * (zl + 50 * th) / (50 + zl * th), rel=1e-9)
        gl = (zl - 50) / (zl + 50)
        assert tl.reflection_at_distance(gl, gam, d) == pytest.approx(gl * cmath.exp(-2 * gam * d), rel=1e-12, abs=1e-15)


def test_rf_wavelength_beta_and_normalisation():
    for f, vp in ((1e9, C0), (2.4e9, 2e8), (50e6, 0.66 * C0)):
        assert tl.calculate_wavelength(f, vp) == pytest.approx(vp / f, rel=1e-15)
        g = tl.calculate_propagation_constant(f, vp, 0.5)
        assert g.imag == pytest.approx(2 * math.pi * f / vp, rel=1e-14)
        assert g.real == pytest.approx(0.5 * math.log(10) / 20, rel=1e-15)
    assert tl.normalized_impedance(complex(75, 25), 50) == complex(1.5, 0.5)
    assert tl.impedance_from_normalized(complex(1.5, 0.5), 50) == complex(75, 25)


@pytest.mark.parametrize("topology", ["shunt", "series"])
@pytest.mark.parametrize("stub", ["short", "open"])
def test_single_stub_uses_the_canonical_closed_form(topology, stub):
    for zl in _loads(12, 5):
        rep = tl.solve_single_stub_matching(zl, 50.0, 1e9, 2e8, topology, stub)
        beta = 2 * math.pi * 1e9 / 2e8
        fn = rf_matching.single_stub_shunt_match if topology == "shunt" else rf_matching.single_stub_series_match
        canon = sorted((float(c.tap_distance), float(c.stub_length)) for c in fn(DC(zl), D(50), 10 * decimal_pi())
                       if c.stub_kind == stub)
        ours = sorted((s.distance_m, s.stub_length_m) for s in rep.solutions)
        assert ours == canon  # exact β = 2πf/vp = 10π: both are the double nearest to the exact length
        for s in rep.solutions:  # independent check: the stub cancels the reactive part
            gd = ((zl - 50) / (zl + 50)) * cmath.exp(-2j * beta * s.distance_m)
            bl = beta * s.stub_length_m
            if topology == "shunt":
                y = (1 - gd) / (1 + gd) + (complex(0, -1 / math.tan(bl)) if stub == "short" else complex(0, math.tan(bl)))
            else:
                y = (1 + gd) / (1 - gd) + (complex(0, math.tan(bl)) if stub == "short" else complex(0, -1 / math.tan(bl)))
            assert y == pytest.approx(1.0, abs=1e-9)
        # historic order rule
        key = [s.transformed_admittance.imag for s in rep.solutions] if topology == "shunt" else \
            [-(1 / s.transformed_admittance).imag for s in rep.solutions]
        assert key == sorted(key, reverse=True)


def test_rf_sentinels_removed():
    """999 / 120 dB / 40 dB / 1e9 ohm / Gamma = 1 sentinels replaced by the canonical domain."""
    assert tl.calculate_vswr(1.0) == math.inf and tl.calculate_vswr(-1j) == math.inf
    assert tl.calculate_vswr(0.99995) == pytest.approx(1.99995 / 0.00005, rel=1e-9)  # was 999
    assert math.isnan(tl.calculate_vswr(1.2))
    assert tl.calculate_return_loss_db(0) == math.inf  # was 120
    assert tl.calculate_return_loss_db(2.0) == pytest.approx(-20 * math.log10(2.0))  # was 0
    assert tl.calculate_mismatch_loss_db(1.0) == math.inf and math.isnan(tl.calculate_mismatch_loss_db(1.5))
    with pytest.raises(ZeroDivisionError):
        tl.load_reflection_coefficient(complex(-50, 0), 50.0)  # returned Gamma = 1
    zin = tl.input_impedance_line(0j, 50.0, complex(0, 2 * math.pi), 0.25)  # lambda/4 short
    assert abs(zin) > 1e12  # true pole, not the 1e9 sentinel
    with pytest.raises(ValueError):
        tl.calculate_propagation_constant(1e9, C0, -1.0)  # negative attenuation was taken as 0
    s = SMatrix(0.2, 0, 0, 0.3)
    assert math.isnan(s.stability_k_factor)  # was 999
    assert s.insertion_loss_db == math.inf and s.forward_gain_db == -math.inf


def test_smatrix_k_factor_is_the_canonical_rollett():
    s = SMatrix(complex(0.3, -0.2), complex(2.5, 1.0), complex(0.05, 0.02), complex(0.4, 0.1))
    d = s.s11 * s.s22 - s.s12 * s.s21
    k = (1 - abs(s.s11) ** 2 - abs(s.s22) ** 2 + abs(d) ** 2) / (2 * abs(s.s12 * s.s21))
    assert s.stability_k_factor == pytest.approx(k, rel=1e-12)


@pytest.mark.parametrize("topology", ["shunt", "series"])
@pytest.mark.parametrize("stub", ["short", "open"])
def test_s_matrix_stub_is_canonical_and_matches_closed_form(topology, stub):
    from academic_core.domain.signals.s_parameters import s_matrix_stub

    for length in (0.013, 0.031, 0.047, 0.071):
        bl = 2 * math.pi * 1e9 / 2e8 * length
        m = s_matrix_stub(1e9, length, topology, stub, zc=50.0, vp=2e8, z0=50.0)
        if topology == "shunt":
            y = complex(0, -1 / (50 * math.tan(bl))) if stub == "short" else complex(0, math.tan(bl) / 50)
            s11, s21 = -y * 50 / (2 + y * 50), 2 / (2 + y * 50)
        else:
            z = complex(0, 50 * math.tan(bl)) if stub == "short" else complex(0, -50 / math.tan(bl))
            s11, s21 = z / (z + 100), 100 / (z + 100)
        assert m.s11 == pytest.approx(s11, abs=1e-12) and m.s21 == pytest.approx(s21, abs=1e-12)
        assert abs(m.s11) ** 2 + abs(m.s21) ** 2 == pytest.approx(1.0, abs=1e-12)  # lossless


def test_s_matrix_stub_poles_have_no_sentinel():
    from academic_core.domain.signals.s_parameters import s_matrix_stub

    lam = 2e8 / 1e9
    short_half = s_matrix_stub(1e9, lam / 2, "shunt", "short", vp=2e8)  # stub = short at the node
    assert short_half.s11 == pytest.approx(-1, abs=1e-12) and abs(short_half.s21) < 1e-12
    open_quarter = s_matrix_stub(1e9, lam / 4, "shunt", "open", vp=2e8)
    assert open_quarter.s11 == pytest.approx(-1, abs=1e-12)
    open_zero = s_matrix_stub(1e9, 0.0, "series", "open", vp=2e8)  # exact open: canonical INFINITE
    assert (open_zero.s11, open_zero.s21) == (1 + 0j, 0j)
    short_zero = s_matrix_stub(1e9, 0.0, "shunt", "short", vp=2e8)  # exact short across the line
    assert (short_zero.s11, short_zero.s21) == (-1 + 0j, 0j)
    open_zero_shunt = s_matrix_stub(1e9, 0.0, "shunt", "open", vp=2e8)  # exact open: through
    assert (open_zero_shunt.s11, open_zero_shunt.s21) == (0j, 1 + 0j)
    for bad in (dict(topology="parallel"), dict(stub_type="lumped")):
        with pytest.raises(ValueError):
            s_matrix_stub(1e9, 0.01, **bad)


@pytest.mark.parametrize("topology", ["shunt", "series"])
def test_stub_matched_network_sweep_is_canonical(topology):
    from academic_core.domain.signals.touchstone_io import simulate_stub_matched_network

    zl, f0, vp = complex(73.0, 42.5), 2.4e9, 2e8
    sol = tl.solve_single_stub_matching(zl, 50.0, f0, vp, topology, "short").solutions[0]
    sw = simulate_stub_matched_network(1.8e9, 3.0e9, 13, zl, 50.0, vp, sol, topology, "short")
    for f, m in zip(sw.frequencies_hz, sw.s_matrices):
        beta = 2 * math.pi * f / vp
        zline = 50 * (zl + 50j * math.tan(beta * sol.distance_m)) / (50 + 1j * zl * math.tan(beta * sol.distance_m))
        zs = 50j * math.tan(beta * sol.stub_length_m)
        zin = zline * zs / (zline + zs) if topology == "shunt" else zline + zs
        g = (zin - 50) / (zin + 50)
        assert m.s11 == pytest.approx(g, abs=1e-9)
        assert abs(m.s11) ** 2 + abs(m.s21) ** 2 == pytest.approx(1.0, abs=1e-12)
    assert sw.frequencies_hz[6] == pytest.approx(f0) and abs(sw.s_matrices[6].s11) < 1e-9  # matched at f0
    for bad in (dict(n_points=1), dict(topology="x"), dict(stub_type="x"), dict(vp=0.0)):
        args = dict(f_start_hz=1e9, f_stop_hz=2e9, n_points=3, z_load=zl, z0=50.0, vp=vp, solution=sol)
        args.update(bad)
        with pytest.raises(ValueError):
            simulate_stub_matched_network(**args)


@pytest.mark.parametrize("stub", ["short", "open"])
def test_double_stub_solutions_match_independently(stub):
    for zl in (complex(30, 20), complex(60, -80), complex(25, 0), complex(100, 50)):
        rep = tl.solve_double_stub_matching(zl, 50.0, 1e9, 2e8, 0.125, stub)
        if not rep.is_matchable:
            assert (50 / zl).real > rep.forbidden_conductance_limit
            continue
        assert len(rep.solutions) == 2
        theta = 2 * math.pi * 0.125
        for l1, l2 in rep.solutions:
            def ystub(lf):
                bl = 2 * math.pi * lf
                return complex(0, -1 / math.tan(bl)) if stub == "short" else complex(0, math.tan(bl))
            y1 = 50 / zl + ystub(l1)
            y2 = (y1 + 1j * math.tan(theta)) / (1 + 1j * y1 * math.tan(theta))
            assert y2 + ystub(l2) == pytest.approx(1.0, abs=1e-9)


def test_double_stub_degenerate_inputs_fail_closed():
    with pytest.raises(ValueError):
        tl.solve_double_stub_matching(complex(30, 20), spacing_lambda=0.5)  # sin(theta) = 0
    with pytest.raises(ValueError):
        tl.solve_double_stub_matching(complex(30, 20), stub_type="lumped")
    rep = tl.solve_double_stub_matching(0j)  # short load: G = inf, not matchable (was 1e9 sentinel)
    assert not rep.is_matchable and rep.solutions == []


# =========================================================================== link budget

from academic_core.domain.signals.trs_noise_link import (  # noqa: E402
    BOLTZMANN_K,
    LinkBudgetParameters,
    StageNoise,
    compute_free_space_path_loss,
    compute_friis_cascade,
    compute_link_budget,
)

CHAINS = [
    [("LNA", 20.0, 2.0), ("Cable", -3.0, 3.0), ("Mixer", 10.0, 8.0)],
    [("LNA", 15.0, 0.8)],
    [("Att", -6.0, 6.0), ("LNA", 25.0, 1.2), ("IF", 30.0, 10.0)],
    [("A", 10.0, 3.0), ("B", 10.0, 3.0), ("C", 10.0, 3.0), ("D", 10.0, 3.0)],
]


@pytest.mark.parametrize("chain", CHAINS)
def test_friis_three_way_signals_satcom_rf_sistemas(chain):
    from academic_core.domain.circuits.circuits.rf_sistemas import calc_ruido_rf

    rep = compute_friis_cascade([StageNoise(n, g, nf) for n, g, nf in chain])
    stages = tuple((D(10 ** (g / 10)), D(290 * (10 ** (nf / 10) - 1))) for _, g, nf in chain)
    assert rep.cascade_equivalent_temp_k == pytest.approx(float(sat_noise.friis_temperature(stages)), rel=1e-15)
    circ = calc_ruido_rf([(nf, g) for _, g, nf in chain]).valor
    assert rep.cascade_noise_factor == pytest.approx(float(circ["F"]), rel=1e-12)
    assert rep.cascade_equivalent_temp_k == pytest.approx(float(circ["Te"]), rel=1e-12)
    assert rep.cascade_noise_figure_db == pytest.approx(float(circ["NF"]), rel=1e-12)
    assert sum(10 ** (c / 10) for c in rep.stage_contributions_db) == pytest.approx(rep.cascade_noise_factor, rel=1e-12)
    gains = [10 ** (g / 10) for _, g, _ in chain]
    assert rep.total_gain_linear == pytest.approx(math.prod(gains), rel=1e-14)
    assert rep.total_gain_db == pytest.approx(sum(g for _, g, _ in chain), abs=1e-12)


def test_friis_noiseless_stage_folding_is_exact():
    rep = compute_friis_cascade([StageNoise("ideal", 10.0, 0.0), StageNoise("LNA", 20.0, 3.0),
                                 StageNoise("ideal2", 6.0, 0.0), StageNoise("mix", 0.0, 10.0)])
    te2, te4 = 290 * (10 ** 0.3 - 1), 290 * (10 - 1)
    assert rep.cascade_equivalent_temp_k == pytest.approx(te2 / 10 + te4 / (10 * 100 * 10 ** 0.6), rel=1e-13)
    assert rep.stage_contributions_db[2] == -math.inf  # exact zero contribution (was -120 dB)


def test_friis_canonical_limits_are_enforced():
    chain = [StageNoise(str(k), 10.0, 3.0) for k in range(12)]  # > 8 stages: factor form admits them
    f = 10 ** 0.3
    expect = sum((f - (1 if k else 0)) / 10 ** k for k in range(12))
    assert compute_friis_cascade(chain).cascade_noise_factor == pytest.approx(expect, rel=1e-14)
    with pytest.raises(ValueError):
        compute_friis_cascade([StageNoise(str(k), 10.0, 3.0) for k in range(65)])  # > 64 stages
    with pytest.raises(ValueError):
        compute_friis_cascade([StageNoise("bad", 10.0, -1.0)])  # NF < 0 dB


@pytest.mark.parametrize("d_km,f_mhz", [(1.0, 1000.0), (10.0, 2400.0), (36000.0, 12000.0), (0.1, 50.0)])
def test_fspl_is_exact_and_delegated(d_km, f_mhz):
    exact = 20 * math.log10(4 * math.pi * d_km * 1e3 * f_mhz * 1e6 / C0)
    got = compute_free_space_path_loss(d_km, f_mhz)
    assert got == pytest.approx(exact, abs=1e-10)
    assert got - (32.44 + 20 * math.log10(d_km) + 20 * math.log10(f_mhz)) == pytest.approx(0.00775, abs=1e-4)


def _params(**kw):
    base = dict(ptx_dbm=30.0, gtx_dbi=15.0, tx_losses_db=1.0, distance_km=10.0, frequency_mhz=2400.0,
                grx_dbi=12.0, rx_losses_db=2.0, bandwidth_hz=1e6, rx_noise_figure_db=3.0,
                required_snr_db=10.0, antenna_temp_k=150.0, misc_losses_db=0.5)
    base.update(kw)
    return LinkBudgetParameters(**base)


def test_link_budget_equals_a_canonical_leg_built_here():
    p = _params()
    rep = compute_link_budget(p)
    tsys = 150.0 + 290 * (10 ** 0.3 - 1)
    leg = sat_link.LinkLeg(direction="downlink", ptx_w=D(1.0), tx_antenna=Antenna(gain_dbi=D(15)),
                           ltx_db=D(1), freq_hz=D(2.4e9), distance_m=D(1e4),
                           losses=(LossEntry("miscellaneous", D(0.5)),), rx_antenna=Antenna(gain_dbi=D(12)),
                           lrx_db=D(2), tsys_k=D(tsys), bandwidth_hz=D(1e6))
    assert rep.eirp_dbm == pytest.approx(float(sat_link.eirp_dbw(leg).value) + 30, abs=1e-12)
    assert rep.prx_dbm == pytest.approx(float(sat_link.received_power_dbw(leg).value) + 30, abs=1e-12)
    assert rep.g_over_t_dbk == pytest.approx(float(sat_link.g_over_t_dbk(leg).value), abs=1e-12)
    # closed forms
    # G/T at the LNA input includes the feed loss (AE-1 fixed in satcom)
    assert rep.g_over_t_dbk == pytest.approx(12 - 2 - 10 * math.log10(tsys), abs=1e-12)
    assert rep.thermal_noise_floor_dbm == pytest.approx(10 * math.log10(1.380649e-23 * tsys * 1e6) + 30, abs=1e-12)
    assert rep.prx_dbm == pytest.approx(30 + 15 - 1 - rep.free_space_loss_db - 0.5 - 2 + 12, abs=1e-12)
    from academic_core.domain.circuits.satcom.constants import boltzmann_k

    assert BOLTZMANN_K == float(boltzmann_k()) == 1.380649e-23  # SI 2019 exact


@pytest.mark.parametrize("bad", [dict(rx_noise_figure_db=0.0, antenna_temp_k=0.0), dict(tx_losses_db=-1.0),
                                 dict(rx_losses_db=-0.5), dict(misc_losses_db=-2.0), dict(ptx_dbm=math.nan)])
def test_link_budget_rejects_what_the_canonical_contract_rejects(bad):
    with pytest.raises(ValueError):
        compute_link_budget(_params(**bad))


# =========================================================================== comms

def test_ofdm_constellations_are_the_comms_geometry_with_historic_labels():
    from academic_core.domain.signals.ofdm_modulation import _HISTORIC_LABELS, constellation_points

    builders = {"bpsk": comms_const.bpsk_constellation, "qpsk": comms_const.qpsk_constellation,
                "16qam": lambda: comms_const.mqam_constellation(16)}
    for kind, build in builders.items():
        canon = {tuple(p.label): complex(float(p.coordinate.re), float(p.coordinate.im)) for p in build().points}
        pts = constellation_points(kind)
        assert [b for _, b in pts] == [h for h, _ in _HISTORIC_LABELS[kind]]
        for (pt, _), (_, c_label) in zip(pts, _HISTORIC_LABELS[kind]):
            assert pt == canon[c_label]
        assert sum(abs(p) ** 2 for p, _ in pts) / len(pts) == pytest.approx(1.0, abs=1e-15)
    # historic order, written literally (seeded OFDM/MIMO simulations index this order)
    assert [b for _, b in constellation_points("bpsk")] == [(0,), (1,)]
    assert [b for _, b in constellation_points("qpsk")] == [(0, 0), (0, 1), (1, 1), (1, 0)]
    g2 = [(0, 0), (0, 1), (1, 1), (1, 0)]
    assert [b for _, b in constellation_points("16qam")] == [a + c for a in g2 for c in g2]
    # historic labelling rule (independent): BPSK/QPSK bit 1 -> positive axis, I bit first
    for pt, (b0, b1) in constellation_points("qpsk"):
        assert (pt.real > 0) == (b0 == 1) and (pt.imag > 0) == (b1 == 1)


def test_qam256_and_gray_table_come_from_comms():
    from academic_core.domain.signals.advanced_constellations import generate_qam256_points, get_gray_code_table

    assert get_gray_code_table(3) == ["000", "001", "011", "010", "110", "111", "101", "100"]
    pts = generate_qam256_points()
    canon = {"".join(map(str, p.label)): (float(p.coordinate.re), float(p.coordinate.im))
             for p in comms_const.mqam_constellation(256).points}
    assert all((p.i, p.q) == canon[p.gray_bits] for p in pts)
    assert [p.symbol_index for p in pts] == list(range(256))
    lv = [(-15 + 2 * k) / math.sqrt(170) for k in range(16)]
    assert all(p.i == pytest.approx(lv[p.symbol_index % 16]) and p.q == pytest.approx(lv[p.symbol_index // 16])
               for p in pts)


def test_apsk_gamma_outside_range_is_rejected():
    from academic_core.domain.signals.advanced_constellations import generate_apsk16_points

    for g in (1.0, 4.5, math.nan):
        with pytest.raises(ValueError):
            generate_apsk16_points(g)


def test_q_function_has_one_engine():
    from academic_core.domain.signals import gaussian_q, signal_detection, trs_digital

    assert trs_digital.q_func is gaussian_q.q_func and signal_detection.q_func is gaussian_q.q_func
    for x in (0.0, 0.3, 1.0, 3.0, 6.0, -2.0):
        ref = 0.5 * math.erfc(x / math.sqrt(2))
        assert gaussian_q.q_func(x) == pytest.approx(ref, rel=1e-14)
        if x >= 0:
            assert gaussian_q.q_func(x) == float(comms_q(Decimal(float(x))))


def test_eye_q_factor_ber_uses_the_canonical_q():
    from academic_core.domain.signals import eye_diagram_persistence as eye

    from academic_core.domain.signals import gaussian_q

    src = (SIG / "eye_diagram_persistence.py").read_text(encoding="utf-8")
    assert "erfc(" not in src
    assert eye.q_func is gaussian_q.q_func


# =========================================================================== fixed point

def test_biquad_quantizer_is_the_fixed_point_engine():
    from academic_core.domain.signals.biquad_sos import FixedPointQuantizer
    from academic_core.domain.signals.fixed_point_dsp import FixedPointFormat, quantize_fixed_point

    rng = random.Random(1)
    for bits in (4, 8, 12, 16, 24, 32):
        q = FixedPointQuantizer(bits=bits)
        fmt = FixedPointFormat(bits, max(1, bits - 2))
        for _ in range(200):
            v = rng.uniform(-3.0, 3.0)
            for mode in ("saturate", "wrap"):
                assert q.quantize_val(v, mode) == quantize_fixed_point(v, fmt, "nearest_even", mode).value
    # exact ties: round half to even (the shared convention), never half away
    q8 = FixedPointQuantizer(bits=8)  # Q2.6, step 1/64
    assert q8.quantize_val(0.5 / 64) == 0.0 and q8.quantize_val(1.5 / 64) == 2 / 64
    assert q8.quantize_val(-0.5 / 64) == 0.0 and q8.quantize_val(-1.5 / 64) == -2 / 64
    for bad in (3, 33, 8.0, True):
        with pytest.raises((ValueError, TypeError)):
            FixedPointQuantizer(bits=bad)
    with pytest.raises(Exception):
        FixedPointQuantizer(8).quantize_val(0.5, "clip")


def test_fixed_point_conventions_contract():
    from academic_core.domain.signals.fixed_point_dsp import (
        FIXED_POINT_CONVENTIONS,
        OVERFLOW_MODES,
        ROUNDING_MODES,
        FixedPointFormat,
        quantize_fixed_point,
    )

    assert FIXED_POINT_CONVENTIONS["rounding"] == ROUNDING_MODES
    assert FIXED_POINT_CONVENTIONS["overflow"] == OVERFLOW_MODES
    f = FixedPointFormat(8, 4)  # Q4.4
    assert (f.min_code, f.max_code, f.step) == (-128, 127, 1 / 16)
    assert quantize_fixed_point(0.03125, f).code == 0  # tie to even
    assert quantize_fixed_point(100.0, f).code == 127
    assert quantize_fixed_point(100.0, f, overflow="wrap").code == 64  # 1600 mod 256 = 64
    assert set(FIXED_POINT_CONVENTIONS) >= {"representation", "rounding", "overflow", "default_rounding",
                                            "default_overflow"}


def test_no_other_fixed_point_engine_in_the_domain():
    """DigitalLab (DL-20) has no realisation yet: no second Q-format engine may exist."""
    hits = []
    for path in (ROOT / "src" / "academic_core" / "domain").rglob("*.py"):
        if path.parent == SIG:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and ("FixedPoint" in node.name or node.name.lower() in ("qformat", "q_format")):
                hits.append(f"{path.name}:{node.name}")
    assert hits == []


# =========================================================================== TRS 230918 separation

TRS_230918 = ("stochastic_processes", "signal_detection", "parameter_estimation", "wiener_filtering",
              "adaptive_filtering")
COMMS_BLOCK = ("trs_analog", "trs_digital", "trs_advanced", "trs_noise_link", "advanced_constellations",
               "channel_impairments", "eye_diagram_persistence", "monte_carlo_ber", "ofdm_modulation",
               "mimo_communications", "channel_coding", "carrier_symbol_synchronization")


def _signals_imports(mod):
    tree = ast.parse((SIG / f"{mod}.py").read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("academic_core.domain.signals."):
            out.add(node.module.rsplit(".", 1)[1])
    return out


def test_trs_230918_does_not_import_the_communications_block():
    for mod in TRS_230918:
        assert not (_signals_imports(mod) & set(COMMS_BLOCK)), mod


def test_communications_block_does_not_import_trs_230918():
    allowed = {("ofdm_modulation", None), ("mimo_communications", "stochastic_processes")}
    for mod in COMMS_BLOCK:
        bad = _signals_imports(mod) & set(TRS_230918)
        bad = {b for b in bad if (mod, b) not in allowed}
        assert not bad, (mod, bad)


# =========================================================================== remaining boundary names

def test_lumped_and_line_two_ports_and_insertion_loss():
    from academic_core.domain.signals.s_parameters import (
        s_matrix_series_z,
        s_matrix_shunt_y,
        s_matrix_transmission_line,
    )

    z, y = complex(20, 35), complex(0.004, -0.01)
    sz, sy = s_matrix_series_z(z), s_matrix_shunt_y(y)
    assert sz.s11 == pytest.approx(z / (z + 100), abs=1e-14) and sz.s21 == pytest.approx(100 / (z + 100), abs=1e-14)
    assert sy.s11 == pytest.approx(-y * 50 / (2 + y * 50), abs=1e-14)
    assert sy.s21 == pytest.approx(2 / (2 + y * 50), abs=1e-14)
    line = s_matrix_transmission_line(1e9, 0.37, zc=50.0, vp=2e8, alpha_db_m=0.5)
    gl = complex(0.5 * math.log(10) / 20, 2 * math.pi * 1e9 / 2e8) * 0.37
    assert abs(line.s11) < 1e-14 and line.s21 == pytest.approx(cmath.exp(-gl), rel=1e-12)
    assert tl.calculate_insertion_loss_db(line.s21) == pytest.approx(0.5 * 0.37, rel=1e-12)
    assert tl.calculate_insertion_loss_db(0j) == math.inf
    assert tl.calculate_insertion_loss_db(2.0) == pytest.approx(-20 * math.log10(2.0))


def test_report_types_returned_at_the_boundary():
    """Result containers of the boundary modules are what the engines return."""
    from academic_core.domain.signals.advanced_constellations import AdvancedConstellationPoint, generate_qam256_points
    from academic_core.domain.signals.fixed_point_dsp import (
        DspCostReport,
        FixedPointBiquadReport,
        FixedPointFirReport,
        FixedPointFormat,
        FixedPointValue,
        estimate_dsp_cost,
        fixed_point_biquad_df1,
        fixed_point_fir_filter,
        quantize_fixed_point,
    )
    from academic_core.domain.signals.touchstone_io import SParameterSweep, simulate_stub_matched_network
    from academic_core.domain.signals.trs_noise_link import FriisCascadeReport, LinkBudgetReport

    q15 = FixedPointFormat(16, 15)
    assert isinstance(tl.load_reflection_summary(complex(1.5, 0.5)), tl.ReflectionSummary)
    rep = tl.solve_single_stub_matching(complex(75, 25), 50.0, 1e9, 2e8)
    assert isinstance(rep, tl.SingleStubReport) and all(isinstance(s, tl.StubSolution) for s in rep.solutions)
    assert isinstance(tl.solve_double_stub_matching(complex(30, 20)), tl.DoubleStubReport)
    sw = simulate_stub_matched_network(9e8, 1.1e9, 3, complex(75, 25), 50.0, 2e8, rep.solutions[0])
    assert isinstance(sw, SParameterSweep)
    assert isinstance(compute_friis_cascade([StageNoise("a", 10.0, 2.0)]), FriisCascadeReport)
    assert isinstance(compute_link_budget(_params()), LinkBudgetReport)
    assert isinstance(generate_qam256_points()[0], AdvancedConstellationPoint)
    assert isinstance(quantize_fixed_point(0.25, q15), FixedPointValue)
    assert isinstance(fixed_point_fir_filter([0.5, 0.25], [0.5, 0.5], q15, q15, q15), FixedPointFirReport)
    assert isinstance(fixed_point_biquad_df1([0.5, 0.0], [0.2, 0.1, 0.0], [1.0, -0.3, 0.0], q15), FixedPointBiquadReport)
    assert isinstance(estimate_dsp_cost("fir", 8, 48000.0, 1e8), DspCostReport)


def test_resistive_pads_are_matched_and_reject_negative_attenuation():
    """Signals-own closed form (no canonical pad design): independent check by circuit analysis."""
    from academic_core.domain.signals.s_parameters import design_pi_attenuator, design_t_attenuator

    def par(a, b):
        return a * b / (a + b)

    for a_db in (1.0, 3.0, 6.0, 10.0, 20.0, 40.0):
        r1, r3 = design_t_attenuator(a_db, 50.0)
        assert r1 + par(r3, r1 + 50) == pytest.approx(50.0, rel=1e-12)  # matched
        v_mid = par(r3, r1 + 50) / (r1 + par(r3, r1 + 50))
        assert -20 * math.log10(v_mid * 50 / (r1 + 50)) == pytest.approx(a_db, rel=1e-12)
        p1, p3 = design_pi_attenuator(a_db, 50.0)
        assert par(p1, p3 + par(p1, 50)) == pytest.approx(50.0, rel=1e-12)
        assert -20 * math.log10(par(p1, 50) / (p3 + par(p1, 50))) == pytest.approx(a_db, rel=1e-12)
    assert design_t_attenuator(0.0) == (0.0, math.inf) and design_pi_attenuator(0.0) == (math.inf, 0.0)
    for bad in (-1.0, math.nan, math.inf):
        for fn in (design_t_attenuator, design_pi_attenuator):
            with pytest.raises(ValueError):
                fn(bad)


# =========================================================================== SIG-GAP-07 residuals (2026-12-20)

def _abcd_float(topology, stub, zl, f, vp, d, l, z0=50.0):
    beta = 2 * math.pi * f / vp
    zs = 1j * z0 * math.tan(beta * l) if stub == "short" else -1j * z0 / math.tan(beta * l)
    el = ((1, 0), (1 / zs, 1)) if topology == "shunt" else ((1, zs), (0, 1))
    c, s_ = math.cos(beta * d), math.sin(beta * d)
    ln = ((c, 1j * z0 * s_), (1j * s_ / z0, c))
    return tuple(tuple(sum(el[i][k] * ln[k][j] for k in range(2)) for j in range(2)) for i in range(2))


def _frickey(m, z1, z2):
    (a, b), (c, d) = m
    den = a * z2 + b + c * z1 * z2 + d * z1
    r = math.sqrt(z1.real * z2.real)
    return ((a * z2 + b - c * z1.conjugate() * z2 - d * z1.conjugate()) / den, 2 * (a * d - b * c) * r / den,
            2 * r / den, (-a * z2.conjugate() + b - c * z1 * z2.conjugate() + d * z1) / den)


def test_generalized_s_is_canonical_and_matches_frickey():
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.rf.networks import make_abcd
    from academic_core.domain.circuits.rf import sparams as sp

    rng = random.Random(9)
    for _ in range(20):
        m = tuple(complex(rng.uniform(-2, 2), rng.uniform(-2, 2)) for _ in range(4))
        m = (m[0], m[1] * 50, m[2] / 50, m[3])
        z2 = complex(rng.uniform(5, 200), rng.uniform(-150, 150))
        g = sp.abcd_to_s_generalized(make_abcd(*map(DC, m)), DC(50), DC(z2))
        ref = _frickey(((m[0], m[1]), (m[2], m[3])), 50 + 0j, z2)
        for got, exp in zip((g.s11, g.s12, g.s21, g.s22), ref):
            assert complex(float(got.re), float(got.im)) == pytest.approx(exp, rel=1e-12, abs=1e-12)
        back = sp.s_generalized_to_abcd(g)
        for got, exp in zip((back.a11, back.a12, back.a21, back.a22), m):
            assert complex(float(got.re), float(got.im)) == pytest.approx(exp, rel=1e-12, abs=1e-12)
        same = sp.abcd_to_s_generalized(make_abcd(*map(DC, m)), DC(50), DC(50))
        single = sp.abcd_to_s(make_abcd(*map(DC, m)), DC(50))
        assert abs(same.s21.re - single.s21.re) < Decimal("1e-40") and abs(same.s11.im - single.s11.im) < Decimal("1e-40")
    with pytest.raises(ControlError):
        sp.abcd_to_s_generalized(make_abcd(DC(1), DC(0), DC(0), DC(1)), DC(50), DC(complex(-5, 3)))


@pytest.mark.parametrize("topology", ["shunt", "series"])
@pytest.mark.parametrize("stub", ["short", "open"])
def test_stub_sweep_is_a_true_two_port_with_load_reference(topology, stub):
    from academic_core.domain.signals.touchstone_io import simulate_stub_matched_network

    zl, f0, vp = complex(73.0, 42.5), 2.4e9, 2e8
    sol = tl.solve_single_stub_matching(zl, 50.0, f0, vp, topology, stub).solutions[0]
    sw = simulate_stub_matched_network(1.8e9, 3.0e9, 13, zl, 50.0, vp, sol, topology, stub)
    for f, m in zip(sw.frequencies_hz, sw.s_matrices):
        ref = _frickey(_abcd_float(topology, stub, zl, f, vp, sol.distance_m, sol.stub_length_m), 50 + 0j, zl)
        assert (m.s11, m.s12, m.s21, m.s22) == pytest.approx(ref, abs=1e-9)
        assert m.z0_port2 == zl and m.mixed_reference
        # lossless network, matched source: transducer gain = 1 - |Γin|²
        assert abs(m.s21) ** 2 == pytest.approx(1 - abs(m.s11) ** 2, abs=1e-12)
    # S21 now carries the real phase; the old model forced it real and positive
    assert any(abs(m.s21.imag) > 1e-3 for m in sw.s_matrices)
    assert any(abs(m.s22 - m.s11) > 1e-3 for m in sw.s_matrices)  # S22 is no longer a copy of S11


def test_touchstone_export_renormalises_instead_of_mislabelling():
    from academic_core.domain.signals.s_parameters import s_matrix_series_z
    from academic_core.domain.signals.touchstone_io import SParameterSweep, export_touchstone_s2p, parse_touchstone_s2p

    z = complex(20, 35)
    at75 = SParameterSweep([1e9], [s_matrix_series_z(z, z0=75.0)])
    parsed = parse_touchstone_s2p(export_touchstone_s2p(at75, format_type="RI", r_ref=50.0))
    expect = s_matrix_series_z(z, z0=50.0)
    assert parsed.s_matrices[0].s11 == pytest.approx(expect.s11, abs=1e-6)
    assert parsed.s_matrices[0].s21 == pytest.approx(expect.s21, abs=1e-6)


def test_mixed_reference_conversions_renormalise_first():
    from academic_core.domain.signals.s_parameters import SMatrix, s_to_abcd

    zl = complex(73, 42.5)
    ref = _frickey(((0.6 + 0.1j, 30 + 12j), (0.004 - 0.002j, 1.2 + 0.05j)), 50 + 0j, zl)
    m = SMatrix(ref[0], ref[2], ref[1], ref[3], z0=50.0, z0_port2=zl)
    a = s_to_abcd(m)
    assert a == pytest.approx((0.6 + 0.1j, 30 + 12j, 0.004 - 0.002j, 1.2 + 0.05j), abs=1e-9)
    assert s_to_abcd(m.renormalized(50.0)) == pytest.approx(a, abs=1e-9)


def test_double_stub_delegates_to_circuits_calc_doble_stub():
    from academic_core.domain.circuits.circuits.rf_lineas import calc_doble_stub

    for zl, d in ((complex(75, 40), 0.375), (complex(30, -20), 0.125), (complex(100, 50), 0.125)):
        for stub, tipo in (("short", "corto"), ("open", "abierto")):
            ours = tl.solve_double_stub_matching(zl, 50.0, 1e9, 2e8, d, stub)
            canon = calc_doble_stub(f"{zl.real}{'+' if zl.imag >= 0 else '-'}{abs(zl.imag)}j", "50 ohm", str(d)).valor
            assert ours.is_matchable == (not canon["zona_prohibida"])
            exp = sorted((s["bs1"], float(s["l1"]), float(s["l2"])) for s in canon["soluciones"] if s["tipo"] == tipo)
            assert ours.solutions == [(a, b) for _, a, b in exp]
            assert ours.forbidden_conductance_limit == pytest.approx(1 / math.sin(2 * math.pi * d) ** 2, rel=1e-12)
    # spacing taken modulo lambda/2 (the closed form depends on tan(beta d))
    assert tl.solve_double_stub_matching(complex(30, 20), spacing_lambda=0.875).solutions == \
        tl.solve_double_stub_matching(complex(30, 20), spacing_lambda=0.375).solutions
    with pytest.raises(ValueError):
        tl.solve_double_stub_matching(complex(30, 20), spacing_lambda=0.25)  # tan(beta d) undefined
    with pytest.raises(ValueError):
        tl.solve_double_stub_matching(complex(-5, 20))


def test_resistive_pads_come_from_the_canonical_rf_attenuators():
    """Canonical Decimal pad design, checked through the canonical network engine (cascade -> S)."""
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.rf.attenuators import pad_abcd, resistive_pad
    from academic_core.domain.circuits.rf.sparams import abcd_to_s
    from academic_core.domain.signals.s_parameters import design_pi_attenuator, design_t_attenuator

    for a in ("0", "0.5", "3", "6", "10", "20", "40", "120"):
        for top, ours in (("T", design_t_attenuator), ("pi", design_pi_attenuator)):
            pad = resistive_pad(top, Decimal(a), Decimal(50))
            s = abcd_to_s(pad_abcd(pad), DC(50))
            k = 10 ** (-float(a) / 20)
            assert abs(s.s11.re) < Decimal("1e-40") and abs(s.s11.im) < Decimal("1e-40")  # matched
            assert float(s.s21.re) == pytest.approx(k, rel=1e-15) and abs(s.s21.im) < Decimal("1e-40")
            r1, r3 = ours(float(a), 50.0)
            assert (r1, r3) == tuple(math.inf if r is None else float(r) for r in (pad.r1, pad.r3))
    for bad in (Decimal(-1), Decimal(201), Decimal("NaN"), 3.0):
        with pytest.raises(ControlError):
            resistive_pad("T", bad, Decimal(50))
    with pytest.raises(ControlError):
        resistive_pad("L", Decimal(3), Decimal(50))
