"""Lineas de transmision: parametros de linea, Gamma/Zin y solvers de stubs (simple/doble)."""
from __future__ import annotations
import cmath
import math
from dataclasses import dataclass, field
from typing import List, Tuple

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


def phase_velocity_from_velocity_factor(vf: float) -> float:
    """vp = VF * c0 (0 < VF <= 1). Added 2026-12-19 (SIG-GAP-03: was in the UI)."""
    vf = float(vf)
    if not math.isfinite(vf) or not 0.0 < vf <= 1.0:
        raise ValueError("Velocity factor must lie in (0, 1].")
    return vf * LIGHT_SPEED


def reflection_polar_deg(gamma: complex) -> Tuple[float, float]:
    """(|Gamma|, angle in degrees in (-180, 180]). Added 2026-12-19 (SIG-GAP-03)."""
    g = complex(gamma)
    if not (math.isfinite(g.real) and math.isfinite(g.imag)):
        raise ValueError("Gamma must be finite.")
    return abs(g), math.degrees(cmath.phase(g))


def normalized_impedance(z: complex, z0: float) -> complex:
    """z = Z / Z0 (Smith-chart coordinates). Added 2026-12-19 (SIG-GAP-03)."""
    z = complex(z)
    z0 = float(z0)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("Z must be finite and Z0 finite and > 0.")
    return z / z0


def impedance_from_normalized(z_norm: complex, z0: float) -> complex:
    """Z = z * Z0, the inverse of :func:`normalized_impedance`. Added
    2026-12-20 (SIG-GAP-03: the Smith chart badge computed it)."""
    z = complex(z_norm)
    z0 = float(z0)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("z must be finite and Z0 finite and > 0.")
    return z * z0


def fractional_bandwidth_pct(bandwidth_hz: float, center_hz: float) -> float:
    """100 * B / f0. Added 2026-12-19 (SIG-GAP-03: was in the UI)."""
    b, f0 = float(bandwidth_hz), float(center_hz)
    if not (math.isfinite(b) and math.isfinite(f0)) or f0 <= 0.0 or b < 0.0:
        raise ValueError("Bandwidth must be >= 0 and centre frequency > 0.")
    return 100.0 * b / f0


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


@dataclass(frozen=True)
class ReflectionSummary:
    """Gamma, |Gamma|, angle and VSWR of a normalized load z = Z_L/Z0.

    ``gamma`` is None (and the reals NaN) when Gamma is undefined: non-finite
    z or z = -1. VSWR is +inf for |Gamma| = 1 (lossless termination, total
    reflection) and NaN for |Gamma| > 1 (active load: VSWR not defined).
    """

    gamma: object  # Optional[complex]
    magnitude: float
    angle_deg: float
    vswr: float


def load_reflection_summary(z_norm: complex, tol: float = 1e-12) -> ReflectionSummary:
    """Gamma = (z - 1)/(z + 1) with no clamping and the VSWR classification.

    Added 2026-12-20 (SIG-GAP-03: the Smith chart widget computed this);
    unlike :func:`calculate_vswr` it has no 999 sentinel.
    """
    z = complex(z_norm)
    nan = float("nan")
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or abs(z + 1.0) < tol:
        return ReflectionSummary(None, nan, nan, nan)
    g = (z - 1.0) / (z + 1.0)
    mag = abs(g)
    if mag < 1.0 - tol:
        vswr = (1.0 + mag) / (1.0 - mag)
    elif mag <= 1.0 + tol:
        vswr = float("inf")
    else:
        vswr = nan
    return ReflectionSummary(g, mag, math.degrees(cmath.phase(g)), vswr)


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
    gamma_l = load_reflection_coefficient(z_load, z0)
    mag_gamma = abs(gamma_l)
    vswr_unmatched = calculate_vswr(gamma_l)

    # Edge case: already matched. No stub is needed, i.e. a stub that adds
    # nothing: zero susceptance (shunt) or zero reactance (series). A shorted
    # shunt stub or an open series stub does that at lambda/4, not at length 0
    # (2026-12-20, SIG-GAP-03: length 0 was returned, which for a shunt short
    # stub is a short circuit across the line).
    if mag_gamma < 1e-5:
        l_none = 0.25 if (topology, stub_type) in (("shunt", "short"), ("series", "open")) else 0.0
        sol = StubSolution(
            solution_index=1,
            distance_lambda=0.0,
            distance_m=0.0,
            stub_length_lambda=l_none,
            stub_length_m=l_none * lam,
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


