# SPDX-License-Identifier: MIT
"""RF & Transmission Lines Domain Module.

Comprehensive RF circuit theory, transmission line analysis, impedance matching,
S-parameter matrix conversions, and Touchstone v1.1 (.s2p) format support.
Complies with ETSETB UPC (TRS / Microones) and Keysight ADS / Microwave Office standards:
- Lossless and lossy transmission lines (Z0, beta, alpha, gamma, wavelength, Zin).
- Reflection coefficient Gamma, VSWR, Return Loss (RL), Mismatch Loss (ML).
- Single-stub impedance matching solver (shunt/series, short/open) with Smith trajectories.
- Double-stub impedance matching solver with forbidden region boundary detection.
- 2-port Scattering Matrix (S-parameters: S11, S21, S12, S22).
- Two-port network matrix conversions: S <-> ABCD, S <-> Z, S <-> Y.
- Canonical RF networks (transmission line, matched Pi/T attenuators, lumped Z/Y, stubs).
- Cascading two-port networks via ABCD matrices.
- Multi-frequency S-parameter sweeps with bandwidth and resonance detection.
- Touchstone v1.1 (.s2p) file parser and exporter (Hz, kHz, MHz, GHz; RI, DB, MA formats).
"""

from __future__ import annotations

import cmath
import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple, Union


# Physical constants
LIGHT_SPEED: float = 299792458.0  # m/s in vacuum


# ---------------------------------------------------------------------------
# 1. Transmission Line Fundamentals
# ---------------------------------------------------------------------------

def calculate_wavelength(f_hz: float, vp: float = LIGHT_SPEED) -> float:
    """Calculate guided wavelength lambda = vp / f (meters)."""
    if f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Frequency and phase velocity must be strictly positive.")
    return vp / f_hz


def calculate_propagation_constant(
    f_hz: float,
    vp: float = LIGHT_SPEED,
    alpha_db_m: float = 0.0,
) -> complex:
    """Calculate complex propagation constant gamma = alpha + j*beta (1/m).

    Args:
        f_hz: Frequency in Hz.
        vp: Phase velocity in m/s (vp = c * velocity_factor).
        alpha_db_m: Attenuation in dB/m.
    """
    if f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Frequency and phase velocity must be strictly positive.")
    beta = 2.0 * math.pi * f_hz / vp
    # alpha in Nepers/m: alpha_Np = alpha_dB / (20 * log10(e)) = alpha_dB * ln(10)/20
    alpha_np = (alpha_db_m * math.log(10.0) / 20.0) if alpha_db_m > 0.0 else 0.0
    return complex(alpha_np, beta)


def load_reflection_coefficient(z_load: complex, z0: float = 50.0) -> complex:
    """Calculate voltage reflection coefficient at load Gamma_L = (Z_L - Z_0) / (Z_L + Z_0)."""
    if z0 <= 0.0:
        raise ValueError("Reference impedance Z0 must be positive.")
    den = z_load + z0
    if abs(den) < 1e-12:
        return complex(1.0, 0.0)
    return (z_load - z0) / den


def reflection_at_distance(
    gamma_load: complex,
    gamma_prop: complex,
    distance_m: float,
) -> complex:
    """Calculate reflection coefficient along line at distance d from load towards generator.

    Gamma(d) = Gamma_L * exp(-2 * gamma * d)
    """
    if distance_m < 0.0:
        raise ValueError("Distance d must be non-negative.")
    # exp(-2 * (alpha + j*beta) * d)
    return gamma_load * cmath.exp(-2.0 * gamma_prop * distance_m)


def input_impedance_line(
    z_load: complex,
    z0: float,
    gamma_prop: complex,
    distance_m: float,
) -> complex:
    """Calculate input impedance of transmission line terminated in z_load.

    Z_in(d) = Z_0 * (Z_L + Z_0 * tanh(gamma * d)) / (Z_0 + Z_L * tanh(gamma * d))
    """
    if z0 <= 0.0:
        raise ValueError("Reference impedance Z0 must be positive.")
    if distance_m < 0.0:
        raise ValueError("Distance d must be non-negative.")
    if distance_m == 0.0:
        return z_load

    gd = gamma_prop * distance_m
    th = cmath.tanh(gd)
    num = z_load + z0 * th
    den = z0 + z_load * th
    if abs(den) < 1e-12:
        return complex(1e9, 0.0)  # Near infinite impedance
    return z0 * (num / den)


def calculate_vswr(gamma: complex) -> float:
    """Calculate Voltage Standing Wave Ratio (VSWR / ROE) = (1 + |Gamma|) / (1 - |Gamma|)."""
    mag = abs(gamma)
    if mag >= 0.9999:
        return 999.0
    return (1.0 + mag) / (1.0 - mag)


def calculate_return_loss_db(gamma: complex) -> float:
    """Calculate Return Loss in dB = -20 * log10(|Gamma|). High RL indicates good match."""
    mag = abs(gamma)
    if mag <= 1e-6:
        return 120.0
    if mag >= 1.0:
        return 0.0
    return -20.0 * math.log10(mag)


def calculate_mismatch_loss_db(gamma: complex) -> float:
    """Calculate Mismatch Loss in dB = -10 * log10(1 - |Gamma|^2)."""
    mag2 = abs(gamma) ** 2
    if mag2 >= 0.9999:
        return 40.0
    if mag2 <= 1e-12:
        return 0.0
    return -10.0 * math.log10(1.0 - mag2)


# ---------------------------------------------------------------------------
# 2. Stub Impedance Matching (Single & Double Stub)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StubSolution:
    """A single valid impedance matching solution."""

    solution_index: int
    distance_lambda: float     # d / lambda in [0, 0.5)
    distance_m: float          # Distance from load in meters
    stub_length_lambda: float  # l / lambda in [0, 0.5)
    stub_length_m: float       # Stub length in meters
    stub_susceptance: float    # Normalized stub susceptance (b) or reactance (x)
    transformed_admittance: complex  # y(d) before adding stub
    matched_input_z: complex   # Z_in after matching (should be approx Z0 + j0)


@dataclass(frozen=True)
class SingleStubReport:
    """Comprehensive analytical report for single-stub impedance matching."""

    topology: str              # "shunt" or "series"
    stub_type: str             # "short" or "open"
    z_load: complex
    z0: float
    frequency_hz: float
    vp: float
    wavelength_m: float
    gamma_load: complex
    vswr_unmatched: float
    solutions: List[StubSolution]
    trajectory_solution1: List[complex] = field(default_factory=list)
    trajectory_solution2: List[complex] = field(default_factory=list)


def solve_single_stub_matching(
    z_load: complex,
    z0: float = 50.0,
    f_hz: float = 1e9,
    vp: float = LIGHT_SPEED,
    topology: str = "shunt",
    stub_type: str = "short",
) -> SingleStubReport:
    """Solve analytical single-stub impedance matching network.

    Topologies:
    - 'shunt': Stubs in parallel. Matches admittance Re{y(d)} = 1, then cancels Im{y(d)}.
    - 'series': Stubs in series. Matches impedance Re{z(d)} = 1, then cancels Im{z(d)}.

    Stub Types:
    - 'short': Short-circuited transmission line stub.
    - 'open': Open-circuited transmission line stub.
    """
    if z0 <= 0.0 or f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("z0, f_hz, and vp must be strictly positive.")
    topology = topology.lower().strip()
    stub_type = stub_type.lower().strip()
    if topology not in ("shunt", "series"):
        raise ValueError(f"Unknown topology '{topology}', must be 'shunt' or 'series'.")
    if stub_type not in ("short", "open"):
        raise ValueError(f"Unknown stub_type '{stub_type}', must be 'short' or 'open'.")

    lam = calculate_wavelength(f_hz, vp)
    beta = 2.0 * math.pi / lam
    gamma_l = load_reflection_coefficient(z_load, z0)
    mag_gamma = abs(gamma_l)
    vswr_unmatched = calculate_vswr(gamma_l)

    # Edge case: already matched
    if mag_gamma < 1e-5:
        sol = StubSolution(
            solution_index=1,
            distance_lambda=0.0,
            distance_m=0.0,
            stub_length_lambda=0.0,
            stub_length_m=0.0,
            stub_susceptance=0.0,
            transformed_admittance=complex(1.0, 0.0),
            matched_input_z=complex(z0, 0.0),
        )
        return SingleStubReport(
            topology=topology,
            stub_type=stub_type,
            z_load=z_load,
            z0=z0,
            frequency_hz=f_hz,
            vp=vp,
            wavelength_m=lam,
            gamma_load=gamma_l,
            vswr_unmatched=1.0,
            solutions=[sol],
            trajectory_solution1=[complex(0.0, 0.0)],
            trajectory_solution2=[],
        )

    # Pure reactive or active load: Re{Z_L} <= 0 cannot be matched with a lossless stub tuner
    if z_load.real <= 1e-9:
        raise ValueError(
            f"Load impedance Re{{Z_L}} = {z_load.real:.4f} must be strictly positive (passive load with dissipation) for lossless stub matching."
        )

    # Near total reflection safeguard for numerical stability
    if abs(mag_gamma - 1.0) < 1e-6:
        mag_gamma = 0.9999

    phi = cmath.phase(gamma_l)
    solutions: List[StubSolution] = []

    if topology == "shunt":
        # Condition: Re{y(d)} = 1
        # From Gamma(d) = |Gamma_L| * exp(j * (phi - 2*beta*d)):
        # cos(phi - 2*beta*d) = -|Gamma_L|
        psi = math.acos(-mag_gamma)  # in (0, pi)
        # Two angles for (phi - 2*beta*d): -psi and +psi (mod 2*pi)
        angles = [-psi, psi]

        for idx, target_ang in enumerate(angles, start=1):
            two_beta_d = (phi - target_ang) % (2.0 * math.pi)
            d_lam = two_beta_d / (4.0 * math.pi)
            if d_lam < 0.0:
                d_lam += 0.5
            d_lam = d_lam % 0.5
            dist_m = d_lam * lam

            # Transformed reflection coefficient at distance d
            gamma_d = mag_gamma * cmath.exp(complex(0.0, target_ang))
            # Normalized admittance y(d) = (1 - Gamma_d) / (1 + Gamma_d)
            den_y = 1.0 + gamma_d
            y_d = (1.0 - gamma_d) / den_y if abs(den_y) > 1e-12 else complex(1.0, 0.0)
            b = y_d.imag

            # Cancel susceptance: we need y_stub = -j * b
            if stub_type == "short":
                # Shorted stub admittance: Y_stub = -j * Y0 * cot(beta * l) => y_stub = -j * cot(beta * l)
                # -j * cot(beta * l) = -j * b  =>  cot(beta * l) = b  =>  tan(beta * l) = 1 / b
                if abs(b) < 1e-9:
                    beta_l = math.pi / 2.0  # quarter wavelength short = open circuit (b=0)
                else:
                    beta_l = math.atan(1.0 / b)
            else:  # open
                # Open stub admittance: Y_stub = j * Y0 * tan(beta * l) => y_stub = j * tan(beta * l)
                # j * tan(beta * l) = -j * b  =>  tan(beta * l) = -b
                beta_l = math.atan(-b)

            if beta_l < 0.0:
                beta_l += math.pi
            l_lam = (beta_l / (2.0 * math.pi)) % 0.5
            length_m = l_lam * lam

            # Total input admittance = y(d) + y_stub = 1 + j*b - j*b = 1.0 + j0.0
            z_in_matched = z0 / complex(1.0, 0.0)

            solutions.append(StubSolution(
                solution_index=idx,
                distance_lambda=d_lam,
                distance_m=dist_m,
                stub_length_lambda=l_lam,
                stub_length_m=length_m,
                stub_susceptance=-b,
                transformed_admittance=y_d,
                matched_input_z=z_in_matched,
            ))

    else:  # series topology
        # Condition: Re{z(d)} = 1
        # From Gamma(d) = |Gamma_L| * exp(j * (phi - 2*beta*d)):
        # cos(phi - 2*beta*d) = +|Gamma_L|
        psi = math.acos(mag_gamma)
        angles = [-psi, psi]

        for idx, target_ang in enumerate(angles, start=1):
            two_beta_d = (phi - target_ang) % (2.0 * math.pi)
            d_lam = two_beta_d / (4.0 * math.pi)
            if d_lam < 0.0:
                d_lam += 0.5
            d_lam = d_lam % 0.5
            dist_m = d_lam * lam

            gamma_d = mag_gamma * cmath.exp(complex(0.0, target_ang))
            # Normalized impedance z(d) = (1 + Gamma_d) / (1 - Gamma_d)
            den_z = 1.0 - gamma_d
            z_d = (1.0 + gamma_d) / den_z if abs(den_z) > 1e-12 else complex(1.0, 0.0)
            x = z_d.imag

            # Cancel reactance: z_stub = -j * x
            if stub_type == "short":
                # Shorted stub impedance: z_stub = j * tan(beta * l) => tan(beta * l) = -x
                beta_l = math.atan(-x)
            else:  # open
                # Open stub impedance: z_stub = -j * cot(beta * l) => cot(beta * l) = x => tan(beta * l) = 1 / x
                if abs(x) < 1e-9:
                    beta_l = math.pi / 2.0
                else:
                    beta_l = math.atan(1.0 / x)

            if beta_l < 0.0:
                beta_l += math.pi
            l_lam = (beta_l / (2.0 * math.pi)) % 0.5
            length_m = l_lam * lam

            solutions.append(StubSolution(
                solution_index=idx,
                distance_lambda=d_lam,
                distance_m=dist_m,
                stub_length_lambda=l_lam,
                stub_length_m=length_m,
                stub_susceptance=-x,
                transformed_admittance=1.0 / z_d if abs(z_d) > 1e-12 else complex(1.0, 0.0),
                matched_input_z=complex(z0, 0.0),
            ))

    # Generate trajectories for Smith Chart plotting
    traj1 = _generate_matching_trajectory(gamma_l, solutions[0], topology, stub_type) if solutions else []
    traj2 = _generate_matching_trajectory(gamma_l, solutions[1], topology, stub_type) if len(solutions) > 1 else []

    return SingleStubReport(
        topology=topology,
        stub_type=stub_type,
        z_load=z_load,
        z0=z0,
        frequency_hz=f_hz,
        vp=vp,
        wavelength_m=lam,
        gamma_load=gamma_l,
        vswr_unmatched=vswr_unmatched,
        solutions=solutions,
        trajectory_solution1=traj1,
        trajectory_solution2=traj2,
    )


def _generate_matching_trajectory(
    gamma_l: complex,
    sol: StubSolution,
    topology: str,
    stub_type: str,
    n_points: int = 40,
) -> List[complex]:
    """Generate discrete points along the matching path in the Gamma-plane.

    Path 1: Rotation along transmission line from load to stub location.
    Path 2: Movement along constant conductance/resistance circle as stub cancels reactance.
    """
    path: List[complex] = []
    # 1. Line rotation: Gamma(s) = Gamma_L * exp(-j * 4 * pi * s) for s in [0, d_lambda]
    d_lam = sol.distance_lambda
    for k in range(n_points):
        s = (k / max(1, n_points - 1)) * d_lam
        g = gamma_l * cmath.exp(complex(0.0, -4.0 * math.pi * s))
        path.append(g)

    # 2. Stub addition: from y(d) to 1 + j0 (or z(d) to 1 + j0)
    g_d = path[-1] if path else gamma_l
    if topology == "shunt":
        y_d = sol.transformed_admittance
        b_init = y_d.imag
        for k in range(1, n_points):
            frac = k / max(1, n_points - 1)
            b_curr = b_init * (1.0 - frac)
            y_curr = complex(1.0, b_curr)
            # Convert y back to Gamma: Gamma = (1 - y) / (1 + y)
            g_curr = (1.0 - y_curr) / (1.0 + y_curr)
            path.append(g_curr)
    else:
        # Series: z_curr = 1 + j * x_curr
        z_d = 1.0 / sol.transformed_admittance if abs(sol.transformed_admittance) > 1e-12 else complex(1.0, 0.0)
        x_init = z_d.imag
        for k in range(1, n_points):
            frac = k / max(1, n_points - 1)
            x_curr = x_init * (1.0 - frac)
            z_curr = complex(1.0, x_curr)
            g_curr = (z_curr - 1.0) / (z_curr + 1.0)
            path.append(g_curr)

    return path


@dataclass(frozen=True)
class DoubleStubReport:
    """Analytical report for double-stub impedance matching."""

    z_load: complex
    z0: float
    frequency_hz: float
    spacing_lambda: float
    stub_type: str
    is_matchable: bool
    forbidden_conductance_limit: float
    solutions: List[Tuple[float, float]]  # (l1_lambda, l2_lambda)


def solve_double_stub_matching(
    z_load: complex,
    z0: float = 50.0,
    f_hz: float = 1e9,
    vp: float = LIGHT_SPEED,
    spacing_lambda: float = 0.375,  # 3*lambda/8 standard
    stub_type: str = "short",
) -> DoubleStubReport:
    """Solve analytical double-stub impedance matching.

    Spacing d12 is fixed (typically 3*lambda/8 or lambda/8).
    Returns stub lengths l1 and l2 in fractions of lambda.
    """
    if z0 <= 0.0 or f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Parameters must be strictly positive.")

    # Normalized load admittance
    z_norm = z_load / z0
    y_load = 1.0 / z_norm if abs(z_norm) > 1e-12 else complex(1e9, 0.0)
    g_l = y_load.real
    b_l = y_load.imag

    # For spacing d, forbidden region in conductance:
    # g_L > 1 / sin^2(beta * d)
    theta = 2.0 * math.pi * spacing_lambda
    sin_theta = math.sin(theta)
    cos_theta = math.cos(theta)
    sin2 = sin_theta ** 2
    g_limit = 1.0 / sin2 if sin2 > 1e-9 else float("inf")

    if g_l > g_limit:
        return DoubleStubReport(
            z_load=z_load,
            z0=z0,
            frequency_hz=f_hz,
            spacing_lambda=spacing_lambda,
            stub_type=stub_type,
            is_matchable=False,
            forbidden_conductance_limit=g_limit,
            solutions=[],
        )

    if z_load.real <= 1e-9:
        raise ValueError(
            f"Load impedance Re{{Z_L}} = {z_load.real:.4f} must be strictly positive (passive load with dissipation) for double-stub matching."
        )

    # Standard analytical solution (Pozar Microwave Engineering Eq 5.16-5.17)
    # y1 = g_L + j*(b_L + b1)
    # After distance d: Re{y2} = 1
    # Solves for b1:
    radicand = max(0.0, g_l * (1.0 - g_l * sin2))
    term = math.sqrt(radicand)
    # Two values of b1:
    b1_sol = [
        -b_l + (cos_theta - term) / sin_theta,
        -b_l + (cos_theta + term) / sin_theta,
    ]

    sols: List[Tuple[float, float]] = []
    for b1 in b1_sol:
        # Then calculate b2 from matching condition at stub 2
        y1 = complex(g_l, b_l + b1)
        # Transform y1 across line of length d:
        # y2 = (y1 + j*tan(theta)) / (1 + j*y1*tan(theta))
        tan_th = math.tan(theta)
        num = y1 + complex(0.0, tan_th)
        den = 1.0 + complex(0.0, tan_th) * y1
        y2 = num / den if abs(den) > 1e-12 else complex(1.0, 0.0)
        b2 = -y2.imag

        # Convert b1 and b2 to stub lengths l1 and l2
        def b_to_l(b_val: float) -> float:
            if stub_type == "short":
                # y_stub = -j*cot(beta*l) = j*b_val => tan(beta*l) = -1/b_val
                beta_l = math.atan(-1.0 / b_val) if abs(b_val) > 1e-9 else math.pi / 2.0
            else:
                # y_stub = j*tan(beta*l) = j*b_val => tan(beta*l) = b_val
                beta_l = math.atan(b_val)
            if beta_l < 0.0:
                beta_l += math.pi
            return (beta_l / (2.0 * math.pi)) % 0.5

        l1 = b_to_l(b1)
        l2 = b_to_l(b2)
        sols.append((l1, l2))

    return DoubleStubReport(
        z_load=z_load,
        z0=z0,
        frequency_hz=f_hz,
        spacing_lambda=spacing_lambda,
        stub_type=stub_type,
        is_matchable=True,
        forbidden_conductance_limit=g_limit,
        solutions=sols,
    )


# ---------------------------------------------------------------------------
# 3. Two-Port S-Parameters & Matrix Conversions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SMatrix:
    """Two-Port Scattering Matrix [S11, S12; S21, S22] with reference impedance Z0."""

    s11: complex
    s21: complex
    s12: complex
    s22: complex
    z0: float = 50.0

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
        """Insertion loss / forward transmission: IL = -20*log10(|S21|)."""
        return calculate_return_loss_db(self.s21)

    @property
    def forward_gain_db(self) -> float:
        """Forward gain in dB = 20*log10(|S21|)."""
        mag = abs(self.s21)
        return 20.0 * math.log10(max(1e-12, mag))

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
        """Rollett stability factor K = (1 - |S11|^2 - |S22|^2 + |Delta|^2) / (2*|S12*S21|)."""
        prod = 2.0 * abs(self.s12 * self.s21)
        if prod < 1e-12:
            return 999.0
        num = 1.0 - abs(self.s11)**2 - abs(self.s22)**2 + abs(self.delta)**2
        return num / prod


# Conversions between S, ABCD, Z, Y matrices

def s_to_abcd(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """Convert S-parameters to ABCD transmission matrix (A, B, C, D)."""
    s21 = s.s21
    if abs(s21) < 1e-12:
        s21 = complex(1e-12, 0.0)
    z0 = s.z0
    delta = s.delta
    a = ((1.0 + s.s11) * (1.0 - s.s22) + s.s12 * s.s21) / (2.0 * s21)
    b = z0 * ((1.0 + s.s11) * (1.0 + s.s22) - s.s12 * s.s21) / (2.0 * s21)
    c = (1.0 / z0) * ((1.0 - s.s11) * (1.0 - s.s22) - s.s12 * s.s21) / (2.0 * s21)
    d = ((1.0 - s.s11) * (1.0 + s.s22) + s.s12 * s.s21) / (2.0 * s21)
    return a, b, c, d


def abcd_to_s(a: complex, b: complex, c: complex, d: complex, z0: float = 50.0) -> SMatrix:
    """Convert ABCD matrix to S-parameter matrix with reference impedance Z0."""
    denom = a + b / z0 + c * z0 + d
    if abs(denom) < 1e-12:
        denom = complex(1e-12, 0.0)
    s11 = (a + b / z0 - c * z0 - d) / denom
    s12 = 2.0 * (a * d - b * c) / denom
    s21 = 2.0 / denom
    s22 = (-a + b / z0 - c * z0 + d) / denom
    return SMatrix(s11=s11, s21=s21, s12=s12, s22=s22, z0=z0)


def s_to_z(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """Convert S-parameters to Impedance Z-matrix (Z11, Z12, Z21, Z22)."""
    z0 = s.z0
    delta = s.delta
    denom = (1.0 - s.s11) * (1.0 - s.s22) - s.s12 * s.s21
    if abs(denom) < 1e-12:
        denom = complex(1e-12, 0.0)
    z11 = z0 * ((1.0 + s.s11) * (1.0 - s.s22) + s.s12 * s.s21) / denom
    z12 = z0 * (2.0 * s.s12) / denom
    z21 = z0 * (2.0 * s.s21) / denom
    z22 = z0 * ((1.0 - s.s11) * (1.0 + s.s22) + s.s12 * s.s21) / denom
    return z11, z12, z21, z22


def z_to_s(z11: complex, z12: complex, z21: complex, z22: complex, z0: float = 50.0) -> SMatrix:
    """Convert Impedance Z-matrix to S-parameters with reference impedance Z0."""
    denom = (z11 + z0) * (z22 + z0) - z12 * z21
    if abs(denom) < 1e-12:
        denom = complex(1e-12, 0.0)
    s11 = ((z11 - z0) * (z22 + z0) - z12 * z21) / denom
    s12 = 2.0 * z12 * z0 / denom
    s21 = 2.0 * z21 * z0 / denom
    s22 = ((z11 + z0) * (z22 - z0) - z12 * z21) / denom
    return SMatrix(s11=s11, s21=s21, s12=s12, s22=s22, z0=z0)


def s_to_y(s: SMatrix) -> Tuple[complex, complex, complex, complex]:
    """Convert S-parameters to Admittance Y-matrix (Y11, Y12, Y21, Y22)."""
    z0 = s.z0
    y0 = 1.0 / z0
    denom = (1.0 + s.s11) * (1.0 + s.s22) - s.s12 * s.s21
    if abs(denom) < 1e-12:
        denom = complex(1e-12, 0.0)
    y11 = y0 * ((1.0 - s.s11) * (1.0 + s.s22) + s.s12 * s.s21) / denom
    y12 = y0 * (-2.0 * s.s12) / denom
    y21 = y0 * (-2.0 * s.s21) / denom
    y22 = y0 * ((1.0 + s.s11) * (1.0 - s.s22) + s.s12 * s.s21) / denom
    return y11, y12, y21, y22


def y_to_s(y11: complex, y12: complex, y21: complex, y22: complex, z0: float = 50.0) -> SMatrix:
    """Convert Admittance Y-matrix to S-parameters with reference impedance Z0."""
    y0 = 1.0 / z0
    denom = (y11 + y0) * (y22 + y0) - y12 * y21
    if abs(denom) < 1e-12:
        denom = complex(1e-12, 0.0)
    s11 = ((y0 - y11) * (y22 + y0) + y12 * y21) / denom
    s12 = -2.0 * y12 * y0 / denom
    s21 = -2.0 * y21 * y0 / denom
    s22 = ((y11 + y0) * (y0 - y22) + y12 * y21) / denom
    return SMatrix(s11=s11, s21=s21, s12=s12, s22=s22, z0=z0)


def cascade_abcd(
    abcd1: Tuple[complex, complex, complex, complex],
    abcd2: Tuple[complex, complex, complex, complex],
) -> Tuple[complex, complex, complex, complex]:
    """Cascade two ABCD matrices: [A, B; C, D]_total = M1 * M2."""
    a1, b1, c1, d1 = abcd1
    a2, b2, c2, d2 = abcd2
    a = a1 * a2 + b1 * c2
    b = a1 * b2 + b1 * d2
    c = c1 * a2 + d1 * c2
    d = c1 * b2 + d1 * d2
    return a, b, c, d


def cascade_s_matrices(s1: SMatrix, s2: SMatrix) -> SMatrix:
    """Cascade two 2-port S-parameter networks via ABCD matrix conversion."""
    abcd1 = s_to_abcd(s1)
    abcd2 = s_to_abcd(s2)
    abcd_total = cascade_abcd(abcd1, abcd2)
    return abcd_to_s(*abcd_total, z0=s1.z0)


# Canonical RF Network Generators

def s_matrix_transmission_line(
    f_hz: float,
    length_m: float,
    zc: float = 50.0,
    vp: float = LIGHT_SPEED,
    alpha_db_m: float = 0.0,
    z0: float = 50.0,
) -> SMatrix:
    """Generate S-matrix for a uniform transmission line section."""
    gamma = calculate_propagation_constant(f_hz, vp, alpha_db_m)
    gd = gamma * length_m
    ch = cmath.cosh(gd)
    sh = cmath.sinh(gd)
    a = ch
    b = zc * sh
    c = (1.0 / zc) * sh
    d = ch
    return abcd_to_s(a, b, c, d, z0=z0)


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
    """Design a symmetric T-pad resistive attenuator. Returns (R1, R3)."""
    if attenuation_db <= 0.0:
        return 0.0, float("inf")
    k = 10.0 ** (-attenuation_db / 20.0)
    r1 = z0 * (1.0 - k) / (1.0 + k)
    r3 = z0 * (2.0 * k) / (1.0 - k**2)
    return r1, r3


def design_pi_attenuator(attenuation_db: float, z0: float = 50.0) -> Tuple[float, float]:
    """Design a symmetric Pi-pad resistive attenuator. Returns (R1, R3)."""
    if attenuation_db <= 0.0:
        return float("inf"), 0.0
    k = 10.0 ** (-attenuation_db / 20.0)
    r1 = z0 * (1.0 + k) / (1.0 - k)
    r3 = z0 * (1.0 - k**2) / (2.0 * k)
    return r1, r3


def s_matrix_stub(
    f_hz: float,
    length_m: float,
    topology: str = "shunt",
    stub_type: str = "short",
    zc: float = 50.0,
    vp: float = LIGHT_SPEED,
    z0: float = 50.0,
) -> SMatrix:
    """Generate 2-port S-matrix for a reactive stub connected to the transmission line."""
    lam = calculate_wavelength(f_hz, vp)
    beta = 2.0 * math.pi / lam
    bl = beta * length_m
    tan_bl = math.tan(bl)

    if topology == "shunt":
        if stub_type == "short":
            # Y_stub = -j * cot(beta * l) / zc
            if abs(tan_bl) < 1e-12:
                y_stub = complex(0.0, -1e9)  # Short circuit
            else:
                y_stub = complex(0.0, -1.0 / (zc * tan_bl))
        else:  # open
            # Y_stub = j * tan(beta * l) / zc
            y_stub = complex(0.0, tan_bl / zc)
        return s_matrix_shunt_y(y_stub, z0=z0)
    else:  # series
        if stub_type == "short":
            # Z_stub = j * zc * tan(beta * l)
            z_stub = complex(0.0, zc * tan_bl)
        else:  # open
            if abs(tan_bl) < 1e-12:
                z_stub = complex(0.0, -1e9)
            else:
                z_stub = complex(0.0, -zc / tan_bl)
        return s_matrix_series_z(z_stub, z0=z0)


# ---------------------------------------------------------------------------
# 4. Multi-Frequency S-Parameter Sweep
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SParameterSweep:
    """Frequency sweep of 2-port S-parameters across multiple frequency points."""

    frequencies_hz: List[float]
    s_matrices: List[SMatrix]

    @property
    def s11_db(self) -> List[float]:
        """S11 return loss magnitude in dB (-20*log10(|S11|))."""
        return [m.return_loss_port1_db for m in self.s_matrices]

    @property
    def s11_forward_db(self) -> List[float]:
        """S11 magnitude in standard dB (20*log10(|S11|), usually negative)."""
        return [20.0 * math.log10(max(1e-6, abs(m.s11))) for m in self.s_matrices]

    @property
    def s21_db(self) -> List[float]:
        """S21 transmission in dB (20*log10(|S21|))."""
        return [m.forward_gain_db for m in self.s_matrices]

    @property
    def s12_db(self) -> List[float]:
        """S12 reverse transmission in dB."""
        return [20.0 * math.log10(max(1e-6, abs(m.s12))) for m in self.s_matrices]

    @property
    def s22_db(self) -> List[float]:
        """S22 magnitude in standard dB."""
        return [20.0 * math.log10(max(1e-6, abs(m.s22))) for m in self.s_matrices]

    @property
    def s11_complex(self) -> List[complex]:
        return [m.s11 for m in self.s_matrices]

    @property
    def s21_complex(self) -> List[complex]:
        return [m.s21 for m in self.s_matrices]

    def min_s11(self) -> Tuple[float, float]:
        """Find minimum S11 in dB (best match resonance dip) and its frequency in Hz."""
        if not self.s_matrices:
            return 0.0, 0.0
        best_f = self.frequencies_hz[0]
        best_s11 = 0.0
        min_val = 1e9
        for f, m in zip(self.frequencies_hz, self.s_matrices):
            val = 20.0 * math.log10(max(1e-6, abs(m.s11)))
            if val < min_val:
                min_val = val
                best_f = f
                best_s11 = val
        return best_f, best_s11

    def bandwidth_below_threshold(self, threshold_db: float = -10.0) -> Tuple[float, float, float]:
        """Find frequency band (f_low, f_high, bandwidth) where S11 <= threshold_db.

        Default -10 dB corresponds to VSWR <= 1.92 (industry standard match).
        """
        f_in: List[float] = []
        for f, m in zip(self.frequencies_hz, self.s_matrices):
            val = 20.0 * math.log10(max(1e-6, abs(m.s11)))
            if val <= threshold_db:
                f_in.append(f)
        if not f_in:
            return 0.0, 0.0, 0.0
        flow = min(f_in)
        fhigh = max(f_in)
        return flow, fhigh, fhigh - flow


def simulate_stub_matched_network(
    f_start_hz: float,
    f_stop_hz: float,
    n_points: int,
    z_load: complex,
    z0: float,
    vp: float,
    solution: StubSolution,
    topology: str = "shunt",
    stub_type: str = "short",
) -> SParameterSweep:
    """Simulate complete broadband frequency response of single-stub matched network."""
    if n_points < 2:
        n_points = 2
    step = (f_stop_hz - f_start_hz) / (n_points - 1)
    freqs: List[float] = [f_start_hz + i * step for i in range(n_points)]
    matrices: List[SMatrix] = []

    d_m = solution.distance_m
    l_m = solution.stub_length_m

    for f in freqs:
        gamma_prop = calculate_propagation_constant(f_hz=f, vp=vp)
        z_line = input_impedance_line(z_load=z_load, z0=z0, gamma_prop=gamma_prop, distance_m=d_m)

        lam_f = vp / f
        beta_f = 2.0 * math.pi / lam_f
        bl_f = beta_f * l_m
        tan_bl = math.tan(bl_f)

        if topology == "shunt":
            y_line = 1.0 / z_line if abs(z_line) > 1e-12 else complex(1e9, 0.0)
            if stub_type == "short":
                y_stub = complex(0.0, -1.0 / (z0 * tan_bl)) if abs(tan_bl) > 1e-12 else complex(0.0, -1e9)
            else:  # open
                y_stub = complex(0.0, tan_bl / z0)
            y_in = y_line + y_stub
            z_in = 1.0 / y_in if abs(y_in) > 1e-12 else complex(1e9, 0.0)
        else:  # series
            if stub_type == "short":
                z_stub = complex(0.0, z0 * tan_bl)
            else:  # open
                z_stub = complex(0.0, -z0 / tan_bl) if abs(tan_bl) > 1e-12 else complex(0.0, -1e9)
            z_in = z_line + z_stub

        # Overall reflection coefficient looking into the matched network
        den_g = z_in + z0
        gamma_in = (z_in - z0) / den_g if abs(den_g) > 1e-12 else complex(1.0, 0.0)

        # Forward transmission into matched load: S21_total
        p_trans = max(0.0, 1.0 - abs(gamma_in)**2)
        s21_eff = complex(math.sqrt(p_trans), 0.0)

        mat = SMatrix(
            s11=gamma_in,
            s21=s21_eff,
            s12=s21_eff,
            s22=gamma_in,
            z0=z0,
        )
        matrices.append(mat)

    return SParameterSweep(frequencies_hz=freqs, s_matrices=matrices)


# ---------------------------------------------------------------------------
# 5. Touchstone v1.1 (.s2p) Parser and Exporter
# ---------------------------------------------------------------------------

def parse_touchstone_s2p(content: str) -> SParameterSweep:
    """Parse Touchstone v1.1 2-port (.s2p) S-parameter file format.

    Supports:
    - Frequency units: HZ, KHZ, MHZ, GHZ.
    - Formats:
      * RI (Real, Imaginary)
      * DB (dB Magnitude, Angle in degrees)
      * MA (Linear Magnitude, Angle in degrees)
    - Full comment handling ('!' character)
    - Reference resistance R <val> (default 50)
    """
    lines = content.splitlines()

    freq_mult = 1e9  # Default GHz
    param_type = "S"
    format_type = "DB"  # Default DB
    r_ref = 50.0

    raw_tokens: List[float] = []

    for raw_line in lines:
        # Strip comments
        line = raw_line.split("!")[0].strip()
        if not line:
            continue

        # Check for option line: starts with '#'
        if line.startswith("#"):
            opts = line[1:].strip().split()
            idx = 0
            while idx < len(opts):
                tok = opts[idx].upper()
                if tok in ("HZ", "KHZ", "MHZ", "GHZ"):
                    if tok == "HZ":
                        freq_mult = 1.0
                    elif tok == "KHZ":
                        freq_mult = 1e3
                    elif tok == "MHZ":
                        freq_mult = 1e6
                    elif tok == "GHZ":
                        freq_mult = 1e9
                elif tok in ("S", "Y", "Z", "H", "G"):
                    param_type = tok
                elif tok in ("DB", "MA", "RI"):
                    format_type = tok
                elif tok == "R":
                    if idx + 1 < len(opts):
                        try:
                            r_ref = float(opts[idx + 1])
                            idx += 1
                        except ValueError:
                            pass
                idx += 1
            continue

        # Split remaining line into numerical floats
        tokens = line.split()
        for tok in tokens:
            try:
                raw_tokens.append(float(tok))
            except ValueError:
                pass

    # Each 2-port measurement requires 9 numbers:
    # Freq S11_1 S11_2 S21_1 S21_2 S12_1 S12_2 S22_1 S22_2
    num_blocks = len(raw_tokens) // 9
    if num_blocks == 0:
        raise ValueError("Invalid Touchstone .s2p: no complete 9-column measurement rows found.")

    frequencies: List[float] = []
    matrices: List[SMatrix] = []

    def to_complex(n1: float, n2: float) -> complex:
        if format_type == "RI":
            return complex(n1, n2)
        elif format_type == "DB":
            mag = 10.0 ** (n1 / 20.0)
            ang_rad = math.radians(n2)
            return cmath.rect(mag, ang_rad)
        else:  # "MA"
            mag = n1
            ang_rad = math.radians(n2)
            return cmath.rect(mag, ang_rad)

    for i in range(num_blocks):
        base = i * 9
        f_raw = raw_tokens[base]
        freq_hz = f_raw * freq_mult

        s11 = to_complex(raw_tokens[base + 1], raw_tokens[base + 2])
        # Standard Touchstone order: S21 comes before S12!
        s21 = to_complex(raw_tokens[base + 3], raw_tokens[base + 4])
        s12 = to_complex(raw_tokens[base + 5], raw_tokens[base + 6])
        s22 = to_complex(raw_tokens[base + 7], raw_tokens[base + 8])

        frequencies.append(freq_hz)
        matrices.append(SMatrix(s11=s11, s21=s21, s12=s12, s22=s22, z0=r_ref))

    if len(frequencies) > 1:
        # Standard Touchstone specification requires monotonically increasing frequency points
        sorted_pairs = sorted(zip(frequencies, matrices), key=lambda pair: pair[0])
        frequencies = [p[0] for p in sorted_pairs]
        matrices = [p[1] for p in sorted_pairs]

    return SParameterSweep(frequencies_hz=frequencies, s_matrices=matrices)


def export_touchstone_s2p(
    sweep: SParameterSweep,
    freq_unit: str = "GHZ",
    format_type: str = "DB",
    r_ref: float = 50.0,
    comment_header: str = "",
) -> str:
    """Export SParameterSweep to Touchstone v1.1 2-port (.s2p) string."""
    freq_unit = freq_unit.upper().strip()
    if freq_unit not in ("HZ", "KHZ", "MHZ", "GHZ"):
        freq_unit = "GHZ"
    format_type = format_type.upper().strip()
    if format_type not in ("DB", "MA", "RI"):
        format_type = "DB"

    if freq_unit == "HZ":
        scale = 1.0
    elif freq_unit == "KHZ":
        scale = 1e-3
    elif freq_unit == "MHZ":
        scale = 1e-6
    else:
        scale = 1e-9

    lines: List[str] = []
    lines.append("! Touchstone v1.1 2-Port S-Parameters File")
    lines.append("! Exported by AcademicCore Signals & Systems Studio")
    if comment_header:
        for c in comment_header.splitlines():
            lines.append(f"! {c}")
    lines.append(f"# {freq_unit} S {format_type} R {r_ref:.1f}")
    lines.append("! Freq               S11                 S21                 S12                 S22")
    if format_type == "DB":
        lines.append("! (units)          [dB  deg]           [dB  deg]           [dB  deg]           [dB  deg]")
    elif format_type == "MA":
        lines.append("! (units)          [mag deg]           [mag deg]           [mag deg]           [mag deg]")
    else:
        lines.append("! (units)          [Re   Im]           [Re   Im]           [Re   Im]           [Re   Im]")

    def format_pair(c_val: complex) -> str:
        if format_type == "RI":
            return f"{c_val.real:10.5f} {c_val.imag:10.5f}"
        elif format_type == "DB":
            mag = abs(c_val)
            db = 20.0 * math.log10(max(1e-6, mag))
            deg = math.degrees(cmath.phase(c_val))
            return f"{db:10.4f} {deg:8.2f}"
        else:  # MA
            mag = abs(c_val)
            deg = math.degrees(cmath.phase(c_val))
            return f"{mag:10.5f} {deg:8.2f}"

    for f_hz, m in zip(sweep.frequencies_hz, sweep.s_matrices):
        f_scaled = f_hz * scale
        s11_str = format_pair(m.s11)
        s21_str = format_pair(m.s21)
        s12_str = format_pair(m.s12)
        s22_str = format_pair(m.s22)
        lines.append(f"{f_scaled:12.6f}  {s11_str}  {s21_str}  {s12_str}  {s22_str}")

    return "\n".join(lines) + "\n"
