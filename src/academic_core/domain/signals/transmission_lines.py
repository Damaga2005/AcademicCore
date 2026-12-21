"""Lineas de transmision: adaptador flotante sobre el motor RF canonico de CircuitsLab.

SIG-GAP-07 (2026-12-20): las formulas con equivalente canonico se delegan en
``academic_core.domain.circuits.rf`` (Decimal): longitud de onda y beta
(``rf.primitives``), Gamma de carga y Zin (``rf.lines``), Gamma a lo largo de
la linea (``rf.smith.rotate_along_line``), normalizacion (``rf.smith``), VSWR,
perdidas de retorno y de desadaptacion (``rf.margins``) y distancia/longitud
del stub simple (``rf.matching``).  Este modulo conserva solo la conversion de
unidades (dB/m a Np/m), la presentacion (informes, trayectorias para la carta
de Smith) y el stub doble, que no tiene forma cerrada en ``rf.matching`` y se
contrasta con ``circuits.rf_lineas.calc_doble_stub``.

Sin centinelas silenciosos: donde el canonico declara un valor no finito
(VSWR con |Gamma| = 1, RL con Gamma = 0, Zin de una linea abierta resonante)
el adaptador devuelve ``inf``; donde no esta definido (|Gamma| > 1 para VSWR
o desadaptacion, ZL = -Z0) devuelve ``nan`` o lanza ``ZeroDivisionError``.
Antes se devolvian 999, 120 dB, 40 dB, 1e9 ohm y Gamma = 1.
"""
from __future__ import annotations
import cmath
import math
import sys
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Tuple

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.circuits.rf import lines as _rf_lines
from academic_core.domain.circuits.rf import margins as _rf_margins
from academic_core.domain.circuits.rf import matching as _rf_matching
from academic_core.domain.circuits.rf import primitives as _rf_primitives
from academic_core.domain.circuits.rf import smith as _rf_smith

#: |1 - |Gamma|| at or below this is total reflection.  It is 8 machine epsilons,
#: the rounding of |Γ| for a reactive load computed in float (a few ulp).  It
#: was 1e-12 (~4500 ulp) until 2026-12-20, which reported finite VSWR up to
#: ~2e12 as inf (found by tests/test_signals_boundary_precision.py).
UNIT_GAMMA_TOL = 8 * sys.float_info.epsilon


def _d(x: float) -> Decimal:
    # exact binary value of the float (Decimal(repr(x)) would move it by up to 0.5 ulp)
    return Decimal(float(x))


def _dc(z: complex) -> DecimalComplex:
    z = complex(z)
    return DecimalComplex(_d(z.real), _d(z.imag))


def _cx(dc: DecimalComplex) -> complex:
    return complex(float(dc.re), float(dc.im))


def _canon(fn, *args, **kwargs):
    """Call the canonical engine, mapping its errors to the float API's."""
    try:
        return fn(*args, **kwargs)
    except ControlError as exc:
        if "singular" in str(exc).lower():
            raise ZeroDivisionError(str(exc)) from exc
        raise ValueError(str(exc)) from exc


def _finite_complex(z: complex, name: str) -> complex:
    z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError(f"{name} must be finite.")
    return z

# Physical constants
LIGHT_SPEED: float = 299792458.0  # m/s in vacuum


# ---------------------------------------------------------------------------
# 1. Transmission Line Fundamentals
# ---------------------------------------------------------------------------

def calculate_wavelength(f_hz: float, vp: float = LIGHT_SPEED) -> float:
    """Guided wavelength lambda = vp / f (m), delegated to ``rf.primitives.wavelength``."""
    if not (math.isfinite(f_hz) and math.isfinite(vp)) or f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Frequency and phase velocity must be strictly positive.")
    return float(_canon(_rf_primitives.wavelength, _d(vp), _d(f_hz)).value)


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
    """z = Z / Z0 (Smith-chart coordinates), delegated to ``rf.smith.normalize``."""
    z = complex(z)
    z0 = float(z0)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("Z must be finite and Z0 finite and > 0.")
    return _cx(_canon(_rf_smith.normalize, _dc(z), _dc(z0)))


def impedance_from_normalized(z_norm: complex, z0: float) -> complex:
    """Z = z * Z0, the inverse of :func:`normalized_impedance` (``rf.smith.denormalize``)."""
    z = complex(z_norm)
    z0 = float(z0)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("z must be finite and Z0 finite and > 0.")
    return _cx(_canon(_rf_smith.denormalize, _dc(z), _dc(z0)))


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
    """Complex propagation constant gamma = alpha + j*beta (1/m).

    beta = 2*pi*f/vp from ``rf.primitives.phase_constant``; alpha is the unit
    conversion dB/m -> Np/m (alpha_Np = alpha_dB * ln(10)/20).  A negative
    attenuation is rejected (it was silently taken as 0 before SIG-GAP-07).
    """
    if not (math.isfinite(f_hz) and math.isfinite(vp)) or f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Frequency and phase velocity must be strictly positive.")
    if not math.isfinite(alpha_db_m) or alpha_db_m < 0.0:
        raise ValueError("Attenuation alpha_db_m must be finite and >= 0 dB/m.")
    beta = float(_canon(_rf_primitives.phase_constant, _d(vp), _d(f_hz)))
    alpha_np = alpha_db_m * math.log(10.0) / 20.0
    return complex(alpha_np, beta)


def load_reflection_coefficient(z_load: complex, z0: float = 50.0) -> complex:
    """Gamma_L = (Z_L - Z_0) / (Z_L + Z_0), delegated to ``rf.lines.reflection_coefficient``.

    Z_L = -Z_0 has no reflection coefficient: ZeroDivisionError (it returned
    Gamma = 1 before SIG-GAP-07)."""
    if not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("Reference impedance Z0 must be positive.")
    zl = _finite_complex(z_load, "Z_L")
    res = _canon(_rf_lines.reflection_coefficient, _rf_lines.load_impedance(_dc(zl)), _dc(z0))
    return _cx(_canon(res.require_finite))


def reflection_at_distance(
    gamma_load: complex,
    gamma_prop: complex,
    distance_m: float,
) -> complex:
    """Gamma(d) = Gamma_L * exp(-2 * gamma * d), delegated to ``rf.smith.rotate_along_line``."""
    if not math.isfinite(distance_m) or distance_m < 0.0:
        raise ValueError("Distance d must be non-negative.")
    gl = _finite_complex(gamma_load, "Gamma_L")
    gp = _finite_complex(gamma_prop, "gamma")
    return _cx(_canon(_rf_smith.rotate_along_line, _dc(gl), _dc(gp), _d(distance_m)))


def input_impedance_line(
    z_load: complex,
    z0: float,
    gamma_prop: complex,
    distance_m: float,
) -> complex:
    """Input impedance of a line terminated in z_load, delegated to ``rf.lines.input_impedance``.

    Z_in(d) = Z_0 (Z_L cosh(gd) + Z_0 sinh(gd)) / (Z_0 cosh(gd) + Z_L sinh(gd)).
    An exact pole (behavioural open) returns complex(inf, 0); an exact 0/0
    raises ZeroDivisionError (before SIG-GAP-07 a 1e9 ohm sentinel was
    returned whenever |denominator| < 1e-12)."""
    if not math.isfinite(z0) or z0 <= 0.0:
        raise ValueError("Reference impedance Z0 must be positive.")
    if not math.isfinite(distance_m) or distance_m < 0.0:
        raise ValueError("Distance d must be non-negative.")
    zl = _finite_complex(z_load, "Z_L")
    gp = _finite_complex(gamma_prop, "gamma")
    if gp.real < 0.0:
        raise ValueError("Attenuation (Re gamma) must be >= 0.")
    line = _canon(_rf_lines.LineZGamma, _dc(z0), _rf_lines.PropagationConstant(_d(gp.real), _d(gp.imag)),
                  _d(distance_m))
    res = _canon(_rf_lines.input_impedance, line, _rf_lines.load_impedance(_dc(zl)))
    if res.status == "INFINITE":
        return complex(math.inf, 0.0)
    if res.status == "SINGULAR":
        raise ZeroDivisionError("Zin singular (0/0) for this load and line")
    return _cx(res.value)


def _margin(fn, gamma: complex) -> float:
    m = _canon(fn, _dc(_finite_complex(gamma, "Gamma")))
    return float(m.value) if m.status == "FINITE" else math.nan


def calculate_vswr(gamma: complex) -> float:
    """VSWR = (1 + |Gamma|) / (1 - |Gamma|), delegated to ``rf.margins.vswr``.

    |Gamma| = 1 (within UNIT_GAMMA_TOL) -> inf; |Gamma| > 1 -> nan (active
    load, undefined).  Before SIG-GAP-07 every |Gamma| >= 0.9999 gave 999."""
    mag = abs(_finite_complex(gamma, "Gamma"))
    if abs(mag - 1.0) <= UNIT_GAMMA_TOL:
        return math.inf
    if mag > 1.0:
        return math.nan
    return _margin(_rf_margins.vswr, gamma)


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


def load_reflection_summary(z_norm: complex) -> ReflectionSummary:
    """Gamma = (z - 1)/(z + 1) with no clamping and the VSWR classification.

    Added 2026-12-20 (SIG-GAP-03: the Smith chart widget computed this);
    Gamma comes from ``rf.smith.z_to_gamma`` (SIG-GAP-07).  Since 2026-12-20 the
    classification is exact from the load, not from a rounded |Gamma|:
    Re z > 0 -> finite VSWR from ``rf.margins.vswr_from_load`` (no 1 − |Gamma|
    cancellation, so Re z = 1e-30 gives VSWR ≈ 2e30, not inf); Re z = 0 ->
    |Gamma| = 1 exactly, VSWR = inf; Re z < 0 -> NaN.  z = −1 exactly (the only
    point where Gamma is undefined) or non-finite z -> undefined.  It used a
    1e-12 tolerance band for both decisions.
    """
    z = complex(z_norm)
    nan = float("nan")
    if not (math.isfinite(z.real) and math.isfinite(z.imag)) or z == -1:
        return ReflectionSummary(None, nan, nan, nan)
    g_dc = _canon(_rf_smith.z_to_gamma, _dc(z))
    g = _cx(g_dc)
    if z.real == 0.0:
        mag, vswr = 1.0, math.inf  # |Gamma| = 1 exactly for a lossless load
    else:
        mag = float(g_dc.modulus())
        m = _canon(_rf_margins.vswr_from_load, _dc(z))
        vswr = float(m.value) if m.status == "FINITE" else nan
    return ReflectionSummary(g, mag, math.degrees(cmath.phase(g)), vswr)


def calculate_return_loss_db(gamma: complex) -> float:
    """RL = -20 log10 |Gamma|, delegated to ``rf.margins.return_loss_db``.

    Gamma = 0 -> inf; |Gamma| > 1 gives a negative RL (return gain), as the
    canonical engine documents.  Before SIG-GAP-07: 120 dB below 1e-6 and 0
    for every |Gamma| >= 1."""
    if abs(_finite_complex(gamma, "Gamma")) == 0.0:
        return math.inf
    return _margin(_rf_margins.return_loss_db, gamma)


def calculate_insertion_loss_db(s21: complex) -> float:
    """IL = -20 log10 |S21|, delegated to ``rf.margins.insertion_loss_db`` (S21 = 0 -> inf)."""
    if abs(_finite_complex(s21, "S21")) == 0.0:
        return math.inf
    return _margin(_rf_margins.insertion_loss_db, s21)


def calculate_mismatch_loss_db(gamma: complex) -> float:
    """ML = -10 log10(1 - |Gamma|^2), delegated to ``rf.margins.mismatch_loss_db``.

    |Gamma| = 1 (within UNIT_GAMMA_TOL) -> inf; |Gamma| > 1 -> nan.  Before
    SIG-GAP-07: 40 dB for every |Gamma|^2 >= 0.9999."""
    mag = abs(_finite_complex(gamma, "Gamma"))
    if abs(mag - 1.0) <= UNIT_GAMMA_TOL:
        return math.inf
    if mag > 1.0:
        return math.nan
    return _margin(_rf_margins.mismatch_loss_db, gamma)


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

    # Distance and stub length from the canonical closed form (rf.matching):
    # candidates (d, short) and (d, open) for each of the two roots.
    beta = 2.0 * math.pi / lam
    canon_fn = _rf_matching.single_stub_shunt_match if topology == "shunt" else _rf_matching.single_stub_series_match
    cands = [c for c in _canon(canon_fn, _dc(z_load), _d(z0), _d(beta)) if c.stub_kind == stub_type]
    solutions: List[StubSolution] = []
    for cand in cands:
        dist_m = float(cand.tap_distance)
        length_m = float(cand.stub_length)
        # z(d)/Z0 from the canonical Zin of the lossless line between load and tap
        z_d = input_impedance_line(z_load, z0, complex(0.0, beta), dist_m) / z0
        y_d = 1.0 / z_d
        if topology == "shunt":
            transformed, cancelled = y_d, -y_d.imag
        else:
            transformed, cancelled = y_d, -z_d.imag
        solutions.append(StubSolution(
            solution_index=0,
            distance_lambda=(dist_m / lam) % 0.5,
            distance_m=dist_m,
            stub_length_lambda=(length_m / lam) % 0.5,
            stub_length_m=length_m,
            stub_susceptance=cancelled,
            transformed_admittance=transformed,
            matched_input_z=complex(z0, 0.0),
        ))
    # Historic order (kept for the UI and the exports): shunt -> the tap with
    # positive susceptance y(d) first; series -> negative reactance z(d) first.
    if topology == "shunt":
        solutions.sort(key=lambda sol: -sol.transformed_admittance.imag)
    else:
        solutions.sort(key=lambda sol: (1.0 / sol.transformed_admittance).imag)
    solutions = [StubSolution(i, *(getattr(sol, f) for f in (
        "distance_lambda", "distance_m", "stub_length_lambda", "stub_length_m", "stub_susceptance",
        "transformed_admittance", "matched_input_z"))) for i, sol in enumerate(solutions, start=1)]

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
    """Double-stub matching delegated to CircuitsLab ``rf_lineas.calc_doble_stub``.

    The canonical engine is Decimal, gives both branches and verifies each
    solution by an exact cascade.  The adapter keeps the historic report:
    lengths l1, l2 in λ for the requested stub type, ordered by the first
    stub's susceptance (ascending), and the forbidden conductance 1/sin²(βd).
    It used to be a float solver of its own (SIG-GAP-07, 2026-12-20).

    Domain:
    * the spacing is taken modulo λ/2, since the closed form depends on
      tan(βd);
    * d ≡ 0 or λ/4 (mod λ/2) is rejected;
    * a short load (Z_L = 0, infinite conductance) is reported as not
      matchable;
    * Re{Z_L} <= 0 is rejected.
    """
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.rf_lineas import calc_doble_stub

    if z0 <= 0.0 or f_hz <= 0.0 or vp <= 0.0:
        raise ValueError("Parameters must be strictly positive.")
    if stub_type not in ("short", "open"):
        raise ValueError("stub_type must be 'short' or 'open'")
    if not math.isfinite(spacing_lambda) or spacing_lambda <= 0.0:
        raise ValueError("spacing_lambda must be finite and > 0")
    d_mod = _d(spacing_lambda) % Decimal("0.5")
    if d_mod == 0 or math.sin(2.0 * math.pi * float(d_mod)) ** 2 <= 1e-9:
        # d = n·λ/2: both stubs sit at the same admittance (sin θ = 0).
        raise ValueError("double-stub spacing must not be a multiple of lambda/2")
    z = complex(z_load)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError("z_load must be finite")
    if z == 0:
        return DoubleStubReport(z_load=z_load, z0=z0, frequency_hz=f_hz, spacing_lambda=spacing_lambda,
                                stub_type=stub_type, is_matchable=False,
                                forbidden_conductance_limit=1.0 / math.sin(2.0 * math.pi * float(d_mod)) ** 2,
                                solutions=[])
    if z.real <= 0.0:
        raise ValueError(
            f"Load impedance Re{{Z_L}} = {z.real:.4f} must be strictly positive (passive load with dissipation) for double-stub matching."
        )
    sign = "+" if z.imag >= 0 else "-"
    zl_txt = f"{_d(z.real)}{sign}{_d(abs(z.imag))}j"
    try:
        res = calc_doble_stub(zl_txt, f"{_d(z0)} ohm", str(d_mod))
    except EntradaInvalida as exc:
        raise ValueError(str(exc)) from exc
    out = res.valor
    kind = "corto" if stub_type == "short" else "abierto"
    sols = sorted(((s["bs1"], float(s["l1"]), float(s["l2"])) for s in out["soluciones"] if s["tipo"] == kind),
                  key=lambda t: t[0])
    return DoubleStubReport(
        z_load=z_load,
        z0=z0,
        frequency_hz=f_hz,
        spacing_lambda=spacing_lambda,
        stub_type=stub_type,
        is_matchable=not out["zona_prohibida"],
        forbidden_conductance_limit=float(out["g_max"]),
        solutions=[(l1, l2) for _, l1, l2 in sols],
    )


