# SPDX-License-Identifier: MIT
"""Tests de delegacion SG-23: signals como adaptador sobre motores canonicos.

Circuits/comms son la propiedad canonica (Decimal): cada test compara la
API flotante de SignalsLab contra la llamada directa al motor canonico
con los mismos numeros, o contra formulas cerradas escritas en el test.
"""

import math
from decimal import Decimal

import pytest

from academic_core.domain.circuits.comms.constellation import (
    bpsk_constellation,
    mqam_constellation,
    mpsk_constellation,
    qpsk_constellation,
)
from academic_core.domain.circuits.comms.metrics import (
    ber_bfsk,
    ber_bpsk,
    ber_qpsk,
    q_function,
    ser_mpsk_approx,
)
from academic_core.domain.circuits.comms.pulse import raised_cosine, root_raised_cosine
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.rf.networks import cascade_abcd as canon_cascade_abcd
from academic_core.domain.circuits.rf.networks import make_abcd
from academic_core.domain.circuits.rf.sparams import SParameters, s_to_abcd as canon_s_to_abcd
from academic_core.domain.signals.rf_lines import (
    SMatrix,
    SParameterSweep,
    abcd_to_s,
    cascade_s_matrices,
    export_touchstone_s2p,
    parse_touchstone_s2p,
    s_to_y,
    s_to_z,
    solve_double_stub_matching,
    y_to_s,
    z_to_s,
)
from academic_core.domain.signals.trs_digital import (
    ModulationKind,
    compute_ber,
    get_constellation_ideal_points,
    q_func,
    raised_cosine_pulse,
    root_raised_cosine_pulse,
)


def _dc(z: complex) -> DecimalComplex:
    return DecimalComplex(Decimal(str(z.real)), Decimal(str(z.imag)))


def _cx(dc: DecimalComplex) -> complex:
    return complex(float(dc.re), float(dc.im))


# ---------------------------------------------------------------------------
# Comms: Q, pulsos, BER exacta y constelaciones (geometria canonica)
# ---------------------------------------------------------------------------

def test_q_func_matches_comms_canonical_q():
    for x in (0.0, 0.3, 1.0, 2.5, 4.0):
        assert q_func(x) == pytest.approx(float(q_function(Decimal(str(x)))), rel=1e-12)
    assert q_func(-1.5) == pytest.approx(1.0 - q_func(1.5))


def test_pulses_match_comms_canonical_decimal():
    for alpha in (0.0, 0.35, 0.5, 1.0):
        for tau in (0.0, 0.3, 1.0, 2.7):
            t = tau * 1.7
            assert raised_cosine_pulse(t, 1.7, alpha) == pytest.approx(
                float(raised_cosine(Decimal(str(t)), Decimal("1.7"), Decimal(str(alpha)))), rel=1e-12, abs=1e-12
            )
            assert root_raised_cosine_pulse(t, 1.7, alpha) == pytest.approx(
                float(root_raised_cosine(Decimal(str(t)), Decimal("1.7"), Decimal(str(alpha)))), rel=1e-12, abs=1e-12
            )
    # Singularidades exactas (limite de L'Hopital en ambos motores).
    assert raised_cosine_pulse(1.0 / (2 * 0.35), 1.0, 0.35) == pytest.approx(-0.17061238, abs=1e-6)
    assert root_raised_cosine_pulse(1.0 / (4 * 0.35), 1.0, 0.35) == pytest.approx(0.26060346, abs=1e-6)


def test_constellation_geometry_matches_comms_sets():
    mapping = {
        ModulationKind.BPSK: bpsk_constellation(),
        ModulationKind.QPSK: qpsk_constellation(),
        ModulationKind.PSK8: mpsk_constellation(8),
        ModulationKind.QAM16: mqam_constellation(16),
        ModulationKind.QAM64: mqam_constellation(64),
    }
    for kind, con in mapping.items():
        ours = get_constellation_ideal_points(kind)
        ours_set = {(round(p.i, 9), round(p.q, 9)) for p in ours}
        theirs_set = {(round(float(pt.coordinate.re), 9), round(float(pt.coordinate.im), 9)) for pt in con.points}
        assert ours_set == theirs_set
        assert len(ours) == len(con.points)
    # Convencion SignalsLab BPSK: bit0 -> -1 (comms usa sid con signo opuesto).
    bpsk = get_constellation_ideal_points(ModulationKind.BPSK)
    assert bpsk[0].bits == "0" and bpsk[0].i == pytest.approx(-1.0)
    assert bpsk[1].bits == "1" and bpsk[1].i == pytest.approx(1.0)


def test_ber_exact_kinds_match_comms():
    for db in (0.0, 5.0, 10.0):
        lin = Decimal(str(10.0 ** (db / 10.0)))
        assert compute_ber(ModulationKind.BPSK, db) == pytest.approx(float(ber_bpsk(lin).value), rel=1e-12)
        assert compute_ber(ModulationKind.QPSK, db) == pytest.approx(float(ber_qpsk(lin).value), rel=1e-12)
        assert compute_ber(ModulationKind.BFSK, db) == pytest.approx(float(ber_bfsk(lin).value), rel=1e-12)
        # 8-PSK ya no es SER/3: es exacta, y se le acerca cuando casi todos los fallos son de un bit.
        assert compute_ber(ModulationKind.PSK8, db) == pytest.approx(
            min(0.5, float(ser_mpsk_approx(8, Decimal(3) * lin).value) / 3.0), rel=0.06 if db < 5 else 5e-3
        )


# ---------------------------------------------------------------------------
# RF: conversiones y cascada contra rf.sparams / rf.networks canonicos
# ---------------------------------------------------------------------------

def _sample_s() -> SMatrix:
    return SMatrix(s11=0.1 + 0.2j, s21=0.9 - 0.1j, s12=0.01j, s22=-0.05 + 0.15j, z0=50.0)


def test_s_to_abcd_matches_canonical_decimal_engine():
    from academic_core.domain.signals.rf_lines import s_to_abcd

    s = _sample_s()
    ours = s_to_abcd(s)
    sp = SParameters(_dc(s.s11), _dc(s.s12), _dc(s.s21), _dc(s.s22), DecimalComplex(Decimal(50), Decimal(0)))
    canon = canon_s_to_abcd(sp)
    ref = (_cx(canon.a11), _cx(canon.a12), _cx(canon.a21), _cx(canon.a22))
    for got, exp in zip(ours, ref):
        assert got == pytest.approx(exp, rel=1e-9, abs=1e-12)
    # Ida y vuelta por el adaptador.
    back = abcd_to_s(*ours, z0=50.0)
    assert back.s11 == pytest.approx(s.s11, abs=1e-9)
    assert back.s21 == pytest.approx(s.s21, abs=1e-9)
    assert back.s12 == pytest.approx(s.s12, abs=1e-9)
    assert back.s22 == pytest.approx(s.s22, abs=1e-9)


def test_z_y_conversions_roundtrip_via_canonical_abcd():
    s = _sample_s()
    z = s_to_z(s)
    back = z_to_s(*z, z0=50.0)
    assert back.s21 == pytest.approx(s.s21, abs=1e-8)
    assert back.s11 == pytest.approx(s.s11, abs=1e-8)
    y = s_to_y(s)
    back_y = y_to_s(*y, z0=50.0)
    assert back_y.s12 == pytest.approx(s.s12, abs=1e-8)
    # Z inversa de Y (Y = Z^-1) con numeros del adaptador.
    y_from_z = s_to_y(z_to_s(*z, z0=50.0))
    assert y_from_z == pytest.approx(y, rel=1e-7, abs=1e-9)


def test_cascade_matches_canonical_networks():
    from academic_core.domain.signals.rf_lines import cascade_abcd, s_to_abcd

    s1 = _sample_s()
    s2 = SMatrix(s11=0.05 + 0j, s21=0.99 + 0j, s12=0.05 + 0j, s22=0.05 + 0j, z0=50.0)
    ours = cascade_abcd(s_to_abcd(s1), s_to_abcd(s2))
    canon = canon_cascade_abcd((make_abcd(_dc(s_to_abcd(s1)[0]), _dc(s_to_abcd(s1)[1]), _dc(s_to_abcd(s1)[2]), _dc(s_to_abcd(s1)[3])),
                                  make_abcd(_dc(s_to_abcd(s2)[0]), _dc(s_to_abcd(s2)[1]), _dc(s_to_abcd(s2)[2]), _dc(s_to_abcd(s2)[3]))))
    ref = (_cx(canon.a11), _cx(canon.a12), _cx(canon.a21), _cx(canon.a22))
    for got, exp in zip(ours, ref):
        assert got == pytest.approx(exp, rel=1e-9, abs=1e-12)
    cascaded = cascade_s_matrices(s1, s2)
    assert isinstance(cascaded, SMatrix)


def test_touchstone_v2_and_y_params_via_canonical_parser():
    # Touchstone v2 (dos puertos) leido por el adaptador canonico.
    v2 = """[Version] 2.0
[Number of Ports] 2
[Two-Port Data Order] 21_12
# GHz S RI R 50
[Network Data]
1.0 0.1 0.0 0.8 0.0 0.05 0.0 0.1 0.0
2.0 0.05 0.0 0.7 0.0 0.04 0.0 0.05 0.0
[End]
"""
    sweep = parse_touchstone_s2p(v2)
    assert sweep.frequencies_hz == [1.0e9, 2.0e9]
    assert sweep.s_matrices[0].s11 == pytest.approx(0.1 + 0j)
    assert sweep.s_matrices[0].s21 == pytest.approx(0.8 + 0j)
    # Fichero Y: el adaptador convierte a S con el motor canonico.
    yfile = "# MHz Y RI R 50\n1000 0.01 0 -0.002 0 -0.002 0 0.012 0\n"
    sweep_y = parse_touchstone_s2p(yfile)
    assert sweep_y.s_matrices[0].s11.real == pytest.approx(0.9802, abs=1e-3)
    # Exportacion delegada: cabecera historica y cuerpo canonico reparseable.
    out = export_touchstone_s2p(sweep_y, freq_unit="MHZ", format_type="RI", r_ref=50.0)
    assert "# MHZ S RI R 50.0" in out
    reparsed = parse_touchstone_s2p(out)
    assert reparsed.s_matrices[0].s21 == pytest.approx(sweep_y.s_matrices[0].s21, abs=1e-4)


def test_double_stub_matches_canonical_calc_doble_stub():
    from academic_core.domain.circuits.circuits.rf_lineas import calc_doble_stub

    zl = complex(75.0, 40.0)
    ours = solve_double_stub_matching(zl, z0=50.0, f_hz=1e9, spacing_lambda=0.375, stub_type="short")
    assert ours.is_matchable
    canon = calc_doble_stub("75+40j ohm", "50 ohm", "0.375")
    canon_sols = canon.valor["soluciones"]
    assert not canon.valor["zona_prohibida"]
    canon_pairs = {
        (round(float(s["l1"]), 6), round(float(s["l2"]), 6))
        for s in canon_sols if s["tipo"] == "corto"
    }
    our_pairs = {(round(a, 6), round(b, 6)) for a, b in ours.solutions}
    # Ambas formulaciones dan las mismas longitudes en lambda (tolerancia de truncado a [0,0.5)).
    assert len(canon_pairs) == len(our_pairs)
    for a, b in our_pairs:
        assert any(abs(a - ca) < 1e-6 and abs(b - cb) < 1e-6 for ca, cb in canon_pairs)