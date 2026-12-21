"""Parametros S 2 puertas: conversiones canonicas delegadas y redes generadoras."""
from __future__ import annotations
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Tuple
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.rf.networks import cascade_abcd as _canon_cascade_abcd
from academic_core.domain.circuits.rf.networks import make_abcd, make_y, make_z
from academic_core.domain.circuits.rf.networks import (
    abcd_to_y as _canon_abcd_to_y,
    abcd_to_z as _canon_abcd_to_z,
    y_to_abcd as _canon_y_to_abcd,
    z_to_abcd as _canon_z_to_abcd,
)
from academic_core.domain.circuits.rf.sparams import SParameters as _CanonSParameters
from academic_core.domain.signals.transmission_lines import (
    calculate_propagation_constant,
    calculate_vswr,
)
from academic_core.domain.circuits.rf.sparams import abcd_to_s as _canon_abcd_to_s
from academic_core.domain.circuits.rf.sparams import s_to_abcd as _canon_s_to_abcd
from academic_core.domain.circuits.rf.margins import rollett_stability as _canon_rollett
from academic_core.domain.circuits.rf.sparams import GeneralizedSParameters as _CanonGenS
from academic_core.domain.circuits.rf.sparams import s_generalized_to_abcd as _canon_gs_to_abcd
from academic_core.domain.circuits.rf import lines as _rf_lines
from academic_core.domain.circuits.rf.networks import line_abcd as _canon_line_abcd
from academic_core.domain.signals.transmission_lines import (
    LIGHT_SPEED,
    calculate_insertion_loss_db,
    calculate_return_loss_db,
)

# ---------------------------------------------------------------------------
# 3. Two-Port S-Parameters & Matrix Conversions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SMatrix:
    """Two-Port Scattering Matrix [S11, S12; S21, S22] with reference impedance Z0.

    ``z0_port2`` (SIG-GAP-07): an optional, possibly complex, Kurokawa
    reference for port 2, for example a load Z_L.  ``None`` means the same Z0
    on both ports.  A matrix with mixed references is renormalised to Z0
    through Circuits' ``rf.sparams`` before any single-reference conversion
    (ABCD/Z/Y, cascade, Rollett), so those conversions never mix references.
    """

    s11: complex
    s21: complex
    s12: complex
    s22: complex
    z0: float = 50.0
    z0_port2: Optional[complex] = None

    @property
    def mixed_reference(self) -> bool:
        return self.z0_port2 is not None and complex(self.z0_port2) != complex(self.z0)

    def renormalized(self, z_ref: float) -> "SMatrix":
        """The same network with real reference ``z_ref`` on both ports (canonical Kurokawa algebra)."""
        if not (math.isfinite(z_ref) and z_ref > 0):
            raise ValueError("z_ref must be finite and > 0")
        ref2 = self.z0 if self.z0_port2 is None else self.z0_port2
        if complex(self.s21) == 0:
            raise ZeroDivisionError("S21 == 0: the network has no ABCD, cannot renormalise")
        g = _CanonGenS(_dc(self.s11), _dc(self.s12), _dc(self.s21), _dc(self.s22),
                       _dc(self.z0), _dc(ref2))
        m = _canon_call(_canon_gs_to_abcd, g)
        sp = _canon_call(_canon_abcd_to_s, m, _dc(z_ref))
        return _from_canon_s(sp, z_ref)

    @property
    def return_loss_port1_db(self) -> float:
        """Return loss at Port 1: RL1 = -20*log10(|S11|)."""
        return calculate_return_loss_db(self.s11)

    @property
    def return_loss_port2_db(self) -> float:
        """Return loss at Port 2: RL2 = -20*log10(|S22|)."""
        return calculate_return_loss_db(self.s22)

    @property
    def insertion_loss_db(self) -> float:
        """Insertion loss IL = -20*log10(|S21|) (``rf.margins.insertion_loss_db``; S21 = 0 -> inf)."""
        return calculate_insertion_loss_db(self.s21)

    @property
    def forward_gain_db(self) -> float:
        """Forward gain 20*log10(|S21|) = -IL (S21 = 0 -> -inf; it was floored at -240 dB)."""
        return -self.insertion_loss_db

    @property
    def vswr_port1(self) -> float:
        """VSWR at Port 1."""
        return calculate_vswr(self.s11)

    @property
    def vswr_port2(self) -> float:
        """VSWR at Port 2."""
        return calculate_vswr(self.s22)

    @property
    def delta(self) -> complex:
        """Determinant of S-matrix: Delta = S11*S22 - S12*S21."""
        return self.s11 * self.s22 - self.s12 * self.s21

    @property
    def is_reciprocal(self) -> bool:
        """Check reciprocity (S12 == S21)."""
        return abs(self.s12 - self.s21) < 1e-4

    @property
    def is_symmetric(self) -> bool:
        """Check physical symmetry (S11 == S22 and S12 == S21)."""
        return abs(self.s11 - self.s22) < 1e-4 and abs(self.s12 - self.s21) < 1e-4

    @property
    def is_lossless(self) -> bool:
        """Check unitary condition S^dagger * S = I."""
        c1 = abs(abs(self.s11)**2 + abs(self.s21)**2 - 1.0) < 1e-3
        c2 = abs(abs(self.s22)**2 + abs(self.s12)**2 - 1.0) < 1e-3
        c3 = abs(self.s11 * self.s12.conjugate() + self.s21 * self.s22.conjugate()) < 1e-3
        return c1 and c2 and c3

    @property
    def stability_k_factor(self) -> float:
        """Rollett K from ``rf.margins.rollett_stability``.

        S12*S21 = 0 makes K undefined (0 in the denominator): nan.  Before
        SIG-GAP-07 a 999 sentinel was returned below 1e-12."""
        try:
            return float(_canon_rollett(_canon_s(self)).k)
        except ControlError:
            return math.nan


# Conversions between S, ABCD, Z, Y matrices

def _dc(z: complex) -> DecimalComplex:
    zc = complex(z)
    # exact binary value of the float (Decimal(repr(x)) would move it by up to 0.5 ulp)
    return DecimalComplex(Decimal(zc.real), Decimal(zc.imag))


def _cx(dc: DecimalComplex) -> complex:
    return complex(float(dc.re), float(dc.im))


def _canon_s(s: SMatrix) -> _CanonSParameters:
    if s.mixed_reference:
        s = s.renormalized(float(s.z0))
    return _CanonSParameters(
        _dc(s.s11), _dc(s.s12), _dc(s.s21), _dc(s.s22),
        DecimalComplex(Decimal(float(s.z0)), Decimal(0)),
    )


def _from_canon_s(sp: _CanonSParameters, z0: float) -> SMatrix:
    return SMatrix(s11=_cx(sp.s11), s21=_cx(sp.s21), s12=_cx(sp.s12), s22=_cx(sp.s22), z0=float(z0))


def _abcd_tp(t: Tuple[complex, complex, complex, complex]):
    return make_abcd(_dc(t[0]), _dc(t[1]), _dc(t[2]), _dc(t[3]))


def _tp_tuple(m) -> Tuple[complex, complex, complex, complex]:
    return (_cx(m.a11), _cx(m.a12), _cx(m.a21), _cx(m.a22))


def _canon_call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except ControlError as exc:
        msg = str(exc)
        if "singular" in msg.lower():
            raise ZeroDivisionError(msg) from exc
        raise ValueError(msg) from exc


def s_to_abcd(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """S -> ABCD delegado al motor canonico `rf.sparams` (Decimal)."""
    if complex(s.s21) == 0:
        raise ZeroDivisionError("S21 == 0: conversion S->ABCD singular")
    m = _canon_call(_canon_s_to_abcd, _canon_s(s))
    return _tp_tuple(m)


def abcd_to_s(a: complex, b: complex, c: complex, d: complex, z0: float = 50.0) -> SMatrix:
    """ABCD -> S delegado al motor canonico `rf.sparams`.

    La singularidad (A + B/Z0 + C·Z0 + D = 0) la decide el motor con el denominador exacto y se traduce a
    ZeroDivisionError. Hasta el 2026-12-21 había aquí una guarda previa en float, que rechazaba redes no
    singulares cuyo denominador se cancelaba al redondear (p. ej. A = 1e16, B/Z0 = 1, D = −1e16).
    """
    ref = DecimalComplex(Decimal(float(z0)), Decimal(0))
    sp = _canon_call(_canon_abcd_to_s, _abcd_tp((a, b, c, d)), ref)
    return _from_canon_s(sp, z0)


def s_to_z(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """S -> Z via ABCD canonicos (`rf.sparams` + `rf.networks`)."""
    abcd = s_to_abcd(s)
    z = _canon_call(_canon_abcd_to_z, _abcd_tp(abcd))
    return _tp_tuple(z)


def z_to_s(z11: complex, z12: complex, z21: complex, z22: complex, z0: float = 50.0) -> SMatrix:
    """Z -> S via ABCD canonicos."""
    zm = make_z(_dc(z11), _dc(z12), _dc(z21), _dc(z22))
    abcd = _canon_call(_canon_z_to_abcd, zm)
    return abcd_to_s(*_tp_tuple(abcd), z0=z0)


def s_to_y(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """S -> Y via ABCD canonicos."""
    abcd = s_to_abcd(s)
    y = _canon_call(_canon_abcd_to_y, _abcd_tp(abcd))
    return _tp_tuple(y)


def y_to_s(y11: complex, y12: complex, y21: complex, y22: complex, z0: float = 50.0) -> SMatrix:
    """Y -> S via ABCD canonicos."""
    ym = make_y(_dc(y11), _dc(y12), _dc(y21), _dc(y22))
    abcd = _canon_call(_canon_y_to_abcd, ym)
    return abcd_to_s(*_tp_tuple(abcd), z0=z0)


def cascade_abcd(
    abcd1: Tuple[complex, complex, complex, complex],
    abcd2: Tuple[complex, complex, complex, complex],
) -> Tuple[complex, complex, complex, complex]:
    """Cascada ABCD delegada a `rf.networks.cascade_abcd` (Decimal)."""
    m = _canon_call(_canon_cascade_abcd, (_abcd_tp(abcd1), _abcd_tp(abcd2)))
    return _tp_tuple(m)


def cascade_s_matrices(s1: SMatrix, s2: SMatrix) -> SMatrix:
    """Cascada de redes S via ABCD canonicos (referencias mixtas renormalizadas antes)."""
    abcd_total = cascade_abcd(s_to_abcd(s1), s_to_abcd(s2))
    return abcd_to_s(*abcd_total, z0=s1.z0)


def s_matrix_transmission_line(
    f_hz: float,
    length_m: float,
    zc: float = 50.0,
    vp: float = LIGHT_SPEED,
    alpha_db_m: float = 0.0,
    z0: float = 50.0,
) -> SMatrix:
    """S-matrix of a uniform line section: canonical ``rf.networks.line_abcd``
    (exact Decimal cosh/sinh) and canonical ``abcd_to_s``.  It used a float
    cmath.cosh/sinh ABCD of its own until 2026-12-20."""
    if not (math.isfinite(zc) and zc > 0.0):
        raise ValueError("Characteristic impedance zc must be finite and > 0.")
    if not math.isfinite(length_m) or length_m < 0.0:
        raise ValueError("Line length must be finite and >= 0.")
    if not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("Reference impedance z0 must be finite and > 0.")
    gamma = calculate_propagation_constant(f_hz, vp, alpha_db_m)
    line = _canon_call(_rf_lines.LineZGamma, _dc(zc),
                       _rf_lines.PropagationConstant(Decimal(gamma.real), Decimal(gamma.imag)),
                       Decimal(float(length_m)))
    abcd = _canon_call(_canon_line_abcd, line)
    sp = _canon_call(_canon_abcd_to_s, abcd, DecimalComplex(Decimal(float(z0)), Decimal(0)))
    return _from_canon_s(sp, z0)


def s_matrix_series_z(z: complex, z0: float = 50.0) -> SMatrix:
    """Generate S-matrix for a series lumped impedance Z."""
    a = complex(1.0, 0.0)
    b = z
    c = complex(0.0, 0.0)
    d = complex(1.0, 0.0)
    return abcd_to_s(a, b, c, d, z0=z0)


def s_matrix_shunt_y(y: complex, z0: float = 50.0) -> SMatrix:
    """Generate S-matrix for a shunt lumped admittance Y."""
    a = complex(1.0, 0.0)
    b = complex(0.0, 0.0)
    c = y
    d = complex(1.0, 0.0)
    return abcd_to_s(a, b, c, d, z0=z0)


def s_matrix_attenuator(attenuation_db: float, z0: float = 50.0) -> SMatrix:
    """Generate S-matrix for an ideal matched symmetric attenuator pad."""
    if attenuation_db < 0.0:
        raise ValueError("Attenuation must be non-negative.")
    k = 10.0 ** (-attenuation_db / 20.0)
    return SMatrix(
        s11=complex(0.0, 0.0),
        s21=complex(k, 0.0),
        s12=complex(k, 0.0),
        s22=complex(0.0, 0.0),
        z0=z0,
    )


def design_t_attenuator(attenuation_db: float, z0: float = 50.0) -> Tuple[float, float]:
    """Design a symmetric T-pad resistive attenuator. Returns (R1, R3).

    Delegated to CircuitsLab ``rf.attenuators.resistive_pad`` (Decimal,
    SIG-GAP-07).  At 0 dB the open element is returned as ``inf``.
    Negative, non-finite or > 200 dB attenuation is rejected, as is z0 <= 0.
    """
    from academic_core.domain.circuits.rf.attenuators import resistive_pad

    if not math.isfinite(attenuation_db) or not math.isfinite(z0):
        raise ValueError("attenuation_db and z0 must be finite")
    try:
        pad = resistive_pad("T", Decimal(float(attenuation_db)), Decimal(float(z0)))
    except ControlError as exc:
        raise ValueError(str(exc)) from exc
    return tuple(math.inf if r is None else float(r) for r in (pad.r1, pad.r3))


def design_pi_attenuator(attenuation_db: float, z0: float = 50.0) -> Tuple[float, float]:
    """Design a symmetric Pi-pad resistive attenuator. Returns (R1, R3).

    Delegated to CircuitsLab ``rf.attenuators.resistive_pad`` (Decimal,
    SIG-GAP-07).  At 0 dB the open element is returned as ``inf``.
    Negative, non-finite or > 200 dB attenuation is rejected, as is z0 <= 0.
    """
    from academic_core.domain.circuits.rf.attenuators import resistive_pad

    if not math.isfinite(attenuation_db) or not math.isfinite(z0):
        raise ValueError("attenuation_db and z0 must be finite")
    try:
        pad = resistive_pad("pi", Decimal(float(attenuation_db)), Decimal(float(z0)))
    except ControlError as exc:
        raise ValueError(str(exc)) from exc
    return tuple(math.inf if r is None else float(r) for r in (pad.r1, pad.r3))


def s_matrix_stub(
    f_hz: float,
    length_m: float,
    topology: str = "shunt",
    stub_type: str = "short",
    zc: float = 50.0,
    vp: float = LIGHT_SPEED,
    z0: float = 50.0,
) -> SMatrix:
    """Generate 2-port S-matrix for a reactive stub connected to the transmission line.

    SIG-GAP-07: the stub input impedance comes from Circuits' canonical
    ``rf.lines.input_impedance`` with tagged short/open loads.  Before, the
    poles were replaced by a 1e9 sentinel.  A shunt stub that presents a
    short gives S11 = S22 = −1 and S21 = 0 exactly.  A shunt stub that
    presents an open is a through connection.  A series stub that presents
    an open gives S11 = S22 = +1 and S21 = 0.
    """
    if topology not in ("shunt", "series"):
        raise ValueError("topology must be 'shunt' or 'series'")
    if stub_type not in ("short", "open"):
        raise ValueError("stub_type must be 'short' or 'open'")
    beta = calculate_propagation_constant(f_hz, vp).imag
    line = _rf_lines.LineZGamma(_dc(zc), _rf_lines.PropagationConstant(Decimal(0), Decimal(float(beta))),
                                Decimal(float(length_m)))
    end = _rf_lines.load_short() if stub_type == "short" else _rf_lines.load_open()
    res = _rf_lines.input_impedance(line, end)
    if res.status == "SINGULAR":
        raise ZeroDivisionError("canonical rf.lines: singular stub impedance")
    z_stub = None if res.status == "INFINITE" else res.value
    if topology == "shunt":
        if z_stub is None:
            return SMatrix(0j, 1 + 0j, 1 + 0j, 0j, z0=z0)
        if z_stub.is_zero_exact():
            return SMatrix(-1 + 0j, 0j, 0j, -1 + 0j, z0=z0)
        return s_matrix_shunt_y(1.0 / _cx(z_stub), z0=z0)
    if z_stub is None:
        return SMatrix(1 + 0j, 0j, 0j, 1 + 0j, z0=z0)
    return s_matrix_series_z(_cx(z_stub), z0=z0)


