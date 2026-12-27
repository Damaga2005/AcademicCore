"""F8-L transient (time-domain DAE) solver: implicit integration in Decimal.

Time discretisation of the semi-explicit index-1 DAE

    G x(t) + C_dyn xdot(t) + f_nl(x(t)) - s(t) = 0

with the unknown vector ``x`` = node voltages + aux branch currents
(V/E/H/O/T legs, exactly as in ``mna.problem``) + one auxiliary current
unknown per inductor. Each time step solves the coupled nonlinear
algebraic system

    F(x_{n+1}) = A0 x_{n+1} - b(t_{n+1}) + D(x_{n+1}) = 0

via damped Newton with strict-decrease bisection backtracking (same Q1
policy as ``mna.nonlinear``: RTOL/ATOL/STOL/MAX_ITER/MAX_BACKTRACK),
where ``D`` holds the dynamic companion stamps (C Norton / L series)
plus the memoryless nonlinear device currents (D/Q/M/J/variants, whose
``extract_*``/current/jacobian helpers are reused unmodified).

Methods (``TransientConfig.method``): ``BE`` (Backward Euler / BDF1),
``TR`` (Trapezoidal), ``BDF2`` (variable-step Gear). Adaptive stepping
is driven by a predictor/corrector LTE estimate with safety factor
0.85 (design §7); rejected steps never touch committed history
(transactional rollback). No wall-clock anywhere; no time asserts.

All numerics are ``Decimal`` under explicit contexts (``make_context``,
prec 50). ``float`` never appears. Timestamps are ``Decimal`` seconds.
"""

from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, Overflow
from enum import Enum
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.math.linsolve import (
    ComplexLinearProblem,
    NumericMode,
    SolveStatus as LinearStatus,
    solve as linsolve,
)
from academic_core.domain.circuits.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    make_context,
)
from academic_core.domain.circuits.mna.bjt import (
    BJTParams,
    _junction_voltages,
    bjt_charges,
    bjt_conductances,
    bjt_injection_currents,
    bjt_jacobian,
    bjt_terminal_currents,
    extract_bjt_params,
)
from academic_core.domain.circuits.mna.dependent import DEPENDENT_TYPES
from academic_core.domain.circuits.mna.diode import (
    PARAM_KIND as DIODE_KIND_KEY,
    DiodeParams,
    DiodeVariantParams,
    companion,
    extract_diode_params,
    extract_diode_variant_params,
    variant_companion,
    diode_charges,
    variant_charges,
)
from academic_core.domain.circuits.mna.errors import (
    CircularControlError,
    DimensionalityError,
    FloatingCircuitError,
    InvalidCircuitError,
    MissingReferenceError,
    UnsupportedElementError,
)
from academic_core.domain.circuits.mna.jfet import (
    JFETParams,
    extract_jfet_params,
    jfet_charges,
    jfet_jacobian,
    jfet_terminal_currents,
)
from academic_core.domain.circuits.mna.mosfet import (
    MODEL_L2,
    MOSParams,
    extract_mosfet_params,
    mos_jacobian,
    mos_terminal_currents,
)
from academic_core.domain.circuits.mna.mosfet_nivel2 import (
    mos1_meyer_caps,
    mos2_junction_charges,
    mos2_meyer_caps,
    mos2_von,
)
from academic_core.domain.circuits.mna.nonlinear import (
    ATOL,
    MAX_BACKTRACK,
    MAX_ITER,
    RTOL,
    STOL,
    NON_UNIQUE_TAG,
    NonlinearStatus,
    solve_nonlinear_dc,
)
from academic_core.domain.circuits.mna.problem import (
    MNAProblem,
    build_mna_problem,
)
from academic_core.domain.circuits.units import (
    CURRENT,
    VOLTAGE,
    Quantity,
    parse_unit,
)

ENGINE_VERSION = "f8l-transient/1.3"  # 1.3 (CI-6 D12): exact TR start for C/L with IC

# Deterministic iteration budget for a whole transient run (analogous to
# MAX_ITER per Newton solve; recorded in provenance).
# CI-16 E4 (2026-11-23, decision of the user: an intermediate point between the old
# 100 000 and the 5 000 000 of CIRCUITS_LAB.md §19.2, after optimising the engine): the
# history is exact Decimal and costs ~450-480 bytes per step and unknown (measured), so the
# real bound is memory. ``MAX_TRANSIENT_SAMPLES`` (steps × unknowns, ~2 GB) stops a large
# circuit before it runs out of memory; a 3-node circuit reaches the full step budget.
MAX_TRANSIENT_STEPS = 1_000_000
MAX_TRANSIENT_SAMPLES = 4_000_000

# LTE predictor/corrector normalisation constants per method (documented
# engineering choice; adaptation behaviour is covered by tests, see
# GATE-F8L.md). BE uses a linear-extrapolation predictor (c=1); TR/BDF2
# use a quadratic-extrapolation predictor (c=3).
_LTE_C = {"BE": Decimal(1), "TR": Decimal(3), "BDF2": Decimal(3)}
_METHOD_ORDER = {"BE": 1, "TR": 2, "BDF2": 2}
_PI_DEC = Decimal("3.1415926535897932384626433832795028841971693993751")

_KAPPA = Decimal("0.85")
_GROW_MAX = Decimal("2.0")
_SHRINK_MIN = Decimal("0.1")
# Final-step sliver: when ``tstop`` is a multiple of the step, the running sum
# of the times can fall short of ``tstop`` by a rounding residue (~1e-50 s at
# 50 digits). Taken as its own step, that sliver makes the companion
# conductances ~1/h explode and Newton fails, discarding the whole run. A
# residue at most this fraction of the step is absorbed into the step before it.
_SLIVER = Decimal("1e-12")

_VOLT = parse_unit("V")
_AMP = parse_unit("A")

_INVALID_ERRORS = (InvalidCircuitError, MissingReferenceError,
                   FloatingCircuitError, DimensionalityError,
                   CircularControlError)


class TransientStatus(Enum):
    """Solver verdicts for a transient run. Only COMPLETED carries history."""

    COMPLETED = "completed"
    MAX_STEPS = "max_steps"
    DIVERGED = "diverged"
    SINGULAR_JACOBIAN = "singular_jacobian"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"
    TIMESTEP_TOO_SMALL = "timestep_too_small"


@dataclass(frozen=True)
class TransientConfig:
    """Validated transient analysis configuration (all Decimal, no defaults).

    With ``adaptive=False`` (fixed-step verification mode) the LTE is
    still estimated and reported per step but never rejects: every
    Newton-converged step is committed at the requested ``h_init``
    (``h_min == h_max == h_init`` required). This mode exists for
    convergence-order verification; production runs use adaptive mode.
    """

    method: str  # "BE" | "TR" | "BDF2"
    tstop: Decimal  # seconds, > 0
    h_init: Decimal  # seconds, in [h_min, h_max]
    h_min: Decimal  # seconds, > 0
    h_max: Decimal  # seconds, >= h_min
    reltol: Decimal  # LTE relative tolerance, > 0
    abstol: Decimal  # LTE absolute tolerance, >= 0
    adaptive: bool = True
    # Instante absoluto del t = 0 del integrador, solo para las ondas (`wave`):
    # la fuente vale s(t + t_origin). Los tiempos del resultado siguen desde 0.
    t_origin: Decimal = Decimal(0)
    # CI-6 (2026-12-02): la historia del integrador al final de un tramo
    # anterior (`TransientResult.continuation`). Con ella este tramo sigue la
    # misma integración en vez de reiniciarla: el estado en t = 0 es el del
    # final del anterior y BDF2/TR usan sus pasos previos (sin arranque en BE ni
    # sonda). Lo usa `sim_transitorio.integra` en los cortes de punto de control,
    # para que el resultado no dependa de dónde caen. None: como siempre.
    continuation: "TransientContinuation | None" = field(default=None, compare=False)
    # Cargas de union (GP/diodo) al final del tramo anterior, para sembrar
    # dyn_q/dyn_qd cuando el tramo arranca sin continuacion (quiebro real):
    # sin esto, la siembra desde el OP del tramo nuevo pierde la carga que
    # el flanco transfiere (medido: 0,03 V en el diodo con TT/CJO). Forma:
    # {"dyn_q": {ref: ((Qbe, Qbc, Ibe, Ibc, VF, VR, Cbe, Cbc), ...)},
    #  "dyn_qd": {ref: ((Q, I, VD, C), ...)}} (tuplas, mas reciente primero).
    cargas_previas: dict | None = field(default=None, compare=False)
    # Con continuacion cruzando un quiebro real de fuente: el estado (x y las
    # historias dyn) continua, pero el predictor y BDF2 no usan pasos previos
    # (h_hist/x_prev vacios: BDF2 arranca en BE como en SPICE en sus
    # breakpoints; TR sigue con sus corrientes fisicas previas).
    reiniciar_orden: bool = False

    def __post_init__(self):
        if not isinstance(self.method, str) or \
                self.method.upper() not in ("BE", "TR", "BDF2"):
            raise InvalidCircuitError(
                f"transient method must be 'BE', 'TR' or 'BDF2', "
                f"got {self.method!r}")
        object.__setattr__(self, "method", self.method.upper())
        for key in ("tstop", "h_init", "h_min", "h_max", "reltol", "abstol"):
            val = getattr(self, key)
            if isinstance(val, bool) or not isinstance(val, Decimal):
                raise InvalidCircuitError(
                    f"transient config {key!r} must be a Decimal, "
                    f"got {type(val).__name__}")
            if not val.is_finite():
                raise InvalidCircuitError(
                    f"transient config {key!r} is non-finite")
        if self.tstop <= 0:
            raise InvalidCircuitError("transient tstop must be > 0")
        if self.h_min <= 0:
            raise InvalidCircuitError("transient h_min must be > 0")
        if self.h_max < self.h_min:
            raise InvalidCircuitError("transient h_max must be >= h_min")
        if not (self.h_min <= self.h_init <= self.h_max):
            raise InvalidCircuitError(
                "transient h_init must lie in [h_min, h_max]")
        if self.reltol <= 0:
            raise InvalidCircuitError("transient reltol must be > 0")
        if self.abstol < 0:
            raise InvalidCircuitError("transient abstol must be >= 0")
        if not isinstance(self.adaptive, bool):
            raise InvalidCircuitError("transient adaptive must be a bool")
        if isinstance(self.t_origin, bool) or not isinstance(self.t_origin, Decimal) \
                or not self.t_origin.is_finite() or self.t_origin < 0:
            raise InvalidCircuitError("transient t_origin must be a finite Decimal >= 0")
        if self.continuation is not None:
            if not isinstance(self.continuation, TransientContinuation):
                raise InvalidCircuitError("transient continuation must be a "
                                          "TransientContinuation")
            if self.continuation.method != self.method:
                raise InvalidCircuitError(
                    f"transient continuation of a {self.continuation.method} run "
                    f"cannot continue a {self.method} run")


@dataclass(frozen=True, eq=False)
class TransientContinuation:
    """Integrator history at the end of a completed run (CI-6): the unknown
    vector at the last two committed instants, the last step sizes and the
    (value, derivative-term) history of each C and L, newest first. Feeding it
    to the next run (`TransientConfig.continuation`) continues the same
    integration across an artificial cut."""

    method: str
    x: tuple
    x_prev: tuple | None
    h_hist: tuple
    dyn_c: dict
    dyn_l: dict
    dyn_q: dict = field(default_factory=dict)
    dyn_qd: dict = field(default_factory=dict)
    dyn_qm: dict = field(default_factory=dict)
    dyn_qj: dict = field(default_factory=dict)
    dyn_qp: dict = field(default_factory=dict)


@dataclass(frozen=True)
class TransientResult:
    """Structured F8-L result: committed history only."""

    status: TransientStatus
    times: tuple[Decimal, ...] = ()
    node_trajectories: dict = field(default_factory=dict)
    inductor_currents: dict = field(default_factory=dict)
    stats: dict = field(default_factory=dict)
    provenance: dict = field(default_factory=dict)
    diagnostics: tuple[str, ...] = ()
    continuation: TransientContinuation | None = None

    def node_trajectory(self, net: str) -> tuple[Decimal, ...] | None:
        """Voltage samples of a net across committed times (None if absent)."""
        return self.node_trajectories.get(net)

    def inductor_current(self, ref: str) -> tuple[Decimal, ...] | None:
        """Current samples of an inductor aux branch (None if absent)."""
        return self.inductor_currents.get(ref.upper())

    def value_at(self, net: str, t: Decimal) -> Decimal | None:
        """Nearest-sample node voltage at time t (first index wins ties)."""
        traj = self.node_trajectories.get(net)
        if not traj or not self.times:
            return None
        best, best_d = 0, abs(self.times[0] - t)
        for i, ti in enumerate(self.times[1:], start=1):
            d = abs(ti - t)
            if d < best_d:
                best, best_d = i, d
        return traj[best]

    def final_state(self) -> dict[str, Decimal]:
        """Last committed node voltages (empty unless COMPLETED)."""
        if not self.times:
            return {}
        last = len(self.times) - 1
        return {net: traj[last]
                for net, traj in self.node_trajectories.items()}

    def to_dict(self) -> dict:
        return {
            "status": self.status.value,
            "times": [str(t) for t in self.times],
            "node_trajectories": {
                net: [str(v) for v in traj]
                for net, traj in self.node_trajectories.items()
            },
            "inductor_currents": {
                ref: [str(v) for v in traj]
                for ref, traj in self.inductor_currents.items()
            },
            "stats": dict(self.stats),
            "provenance": self.provenance,
            "diagnostics": list(self.diagnostics),
        }


# ---------------------------------------------------------------------------
# Waveforms (time-dependent V/I sources)
# ---------------------------------------------------------------------------

_WAVE_REQUIRED = {
    "dc": frozenset(),
    "step": frozenset({"v1", "v2", "t0"}),
    "pulse": frozenset({"v1", "v2", "td", "tr", "tf", "width", "period"}),
    "sine": frozenset({"vo", "va", "freq", "td"}),
    # 2026-11-07: las tres ondas que faltaban de SPICE
    "pwl": frozenset({"points"}),
    "exp": frozenset({"v1", "v2", "td1", "tau1", "td2", "tau2"}),
    "sffm": frozenset({"vo", "va", "fc", "mdi", "fs"}),
    # 2026-11-08: AM de SPICE, va·(oc + sin(2π·fm·(t − td)))·sin(2π·fc·(t − td));
    # td desplaza en el tiempo, como en `sine` de este motor (no apaga antes de td)
    "am": frozenset({"va", "oc", "fm", "fc", "td"}),
    # 2026-11-12 (CI-6 §8.5): seno amortiguado con fase, el SIN completo de SPICE
    # (VO VA FREQ TD THETA PHASE, fase en grados): antes de td vale
    # vo + va·sin(phase); desde td, vo + va·e^(−theta·(t−td))·sin(2π·freq·(t−td) +
    # phase). Es otro tipo y no claves nuevas de `sine`, para que los caminos
    # exactos que leen `sine` por sus cuatro claves no ignoren el amortiguamiento.
    "dsine": frozenset({"vo", "va", "freq", "td", "theta", "phase"}),
    # 2026-11-12 (CI-6 §8.5): ruido blanco gaussiano (TRNOISE de ngspice sin 1/f ni
    # RTS): muestras N(0, 1) cada `nt` segundos, sembradas con `seed` (Mersenne
    # Twister de `random`, Box-Muller en Decimal), interpoladas en línea recta:
    # vo + na·g(t).
    "noise": frozenset({"vo", "na", "nt", "seed"}),
}

#: tope de muestras de una onda `noise` (memoria: se guardan las ya generadas)
MAX_MUESTRAS_RUIDO = 1_000_000
_RUIDO: dict = {}           # semilla -> (muestras N(0, 1) ya generadas, generador)
_RUIDO_CERROJO = threading.Lock()


def _uniforme_abierta(rng) -> Decimal:
    """Uniforme en (0, 1) con 53 bits del generador, sin pasar por float."""
    return (Decimal(rng.getrandbits(53)) + Decimal("0.5")) / Decimal(2 ** 53)


def muestras_ruido(semilla: int, hasta: int) -> list:
    """Las `hasta + 1` primeras muestras N(0, 1) de la semilla (reproducibles).

    Box-Muller en Decimal (50 cifras) con uniformes de 53 bits del Mersenne
    Twister de `random` (`getrandbits`, estable entre versiones): este módulo
    no usa coma flotante."""
    import random
    if hasta >= MAX_MUESTRAS_RUIDO:
        raise InvalidCircuitError(
            f"noise: {hasta + 1} muestras superan el tope {MAX_MUESTRAS_RUIDO} "
            "(subir nt o acortar el transitorio)")
    with _RUIDO_CERROJO:          # dos hilos no deben repartirse las extracciones
        lista, rng = _RUIDO.get(semilla, (None, None))
        if lista is None:
            lista, rng = [], random.Random(semilla)
            _RUIDO[semilla] = (lista, rng)
        if len(lista) <= hasta:
            ctx = make_context()
            dos_pi = ctx.multiply(Decimal(2), decimal_pi(ctx))
            while len(lista) <= hasta:
                u1, u2 = _uniforme_abierta(rng), _uniforme_abierta(rng)
                r = ctx.sqrt(ctx.multiply(Decimal(-2), ctx.ln(u1)))
                ang = ctx.multiply(dos_pi, u2)
                lista.append(ctx.multiply(r, decimal_cos(ang, ctx)))
                lista.append(ctx.multiply(r, decimal_sin(ang, ctx)))
        return lista

#: claves que pueden faltar (con su valor por defecto)
_WAVE_OPTIONAL = {
    # fases de la portadora y de la moduladora, en radianes (cualquier signo)
    "sffm": {"phc": Decimal(0), "phs": Decimal(0)},
    # 2026-11-09: el `r=` de SPICE (instante de repetición, uno de los puntos y
    # anterior al último): desde el último punto se repite el tramo [r, t_último];
    # y el `td=` de ngspice (retardo de toda la onda; antes del primer punto
    # retardado vale el primer valor). `td` se aplica aquí, desplazando los
    # puntos y `r`, y no sale en la spec: quien la lea no lo aplica dos veces
    "pwl": {"r": None, "td": Decimal(0)},
}

#: claves que no son tiempos ≥ 0 (se validan aparte)
_WAVE_FREE = frozenset({"points", "phc", "phs", "mdi", "oc"})


def _validate_wave(comp: Component) -> dict | None:
    """Validate the optional ``wave`` parameter of a V/I source.

    Returns the normalised spec (``{"type": ...}``) or ``None`` when the
    component carries no wave (pure DC at its ``value``). Raises
    ``InvalidCircuitError`` on any malformed spec. Never invents defaults.
    """
    raw = (comp.parameters or {}).get("wave")
    if raw is None:
        return None
    if comp.type.upper() not in ("V", "I"):
        raise InvalidCircuitError(
            f"{comp.ref}: 'wave' is only supported on V/I sources")
    if not isinstance(raw, dict):
        raise InvalidCircuitError(
            f"{comp.ref}: 'wave' must be a dict, got {type(raw).__name__}")
    wtype = raw.get("type")
    if not isinstance(wtype, str) or wtype.lower() not in _WAVE_REQUIRED:
        raise InvalidCircuitError(
            f"{comp.ref}: 'wave' type must be one of "
            f"{sorted(_WAVE_REQUIRED)}, got {wtype!r}")
    wtype = wtype.lower()
    want = _WAVE_REQUIRED[wtype] | {"type"}
    opcional = _WAVE_OPTIONAL.get(wtype, {})
    if not (want <= set(raw) <= want | set(opcional)):
        raise InvalidCircuitError(
            f"{comp.ref}: wave {wtype!r} needs exactly keys "
            f"{sorted(want)}" + (f" (optional {sorted(opcional)})" if opcional else "")
            + f", got {sorted(raw)}")
    dim = VOLTAGE if comp.type.upper() == "V" else CURRENT
    spec: dict = {"type": wtype, **opcional}
    for key, val in raw.items():
        if key == "type":
            continue
        if key == "points":
            spec[key] = _validate_points(comp.ref, val, dim)
            continue
        if key in ("phc", "phs", "mdi", "oc", "phase"):
            if isinstance(val, bool) or not isinstance(val, Decimal) or not val.is_finite():
                raise InvalidCircuitError(
                    f"{comp.ref}: wave {key!r} must be a finite Decimal")
            if key == "mdi" and val < 0:
                raise InvalidCircuitError(f"{comp.ref}: sffm mdi must be >= 0")
            spec[key] = val
            continue
        if key in ("v1", "v2", "vo", "va", "na"):
            if not isinstance(val, Quantity):
                raise InvalidCircuitError(
                    f"{comp.ref}: wave {key!r} must be a Quantity")
            if val.dimension != dim:
                raise InvalidCircuitError(
                    f"{comp.ref}: wave {key!r} has wrong dimension")
            base = val.to_base()
            if not base.is_finite():
                raise InvalidCircuitError(
                    f"{comp.ref}: wave {key!r} is non-finite")
            spec[key] = base
        else:
            if isinstance(val, bool) or not isinstance(val, Decimal):
                raise InvalidCircuitError(
                    f"{comp.ref}: wave time {key!r} must be a Decimal")
            if not val.is_finite() or val < 0:
                raise InvalidCircuitError(
                    f"{comp.ref}: wave time {key!r} must be finite >= 0")
            spec[key] = val
    if wtype in ("sine", "dsine") and spec["freq"] <= 0:
        raise InvalidCircuitError(
            f"{comp.ref}: sine wave freq must be > 0")
    if wtype == "noise":
        if spec["na"] < 0:
            raise InvalidCircuitError(f"{comp.ref}: noise na must be >= 0")
        if spec["nt"] <= 0:
            raise InvalidCircuitError(f"{comp.ref}: noise nt must be > 0")
        if spec["seed"] != spec["seed"].to_integral_value():
            raise InvalidCircuitError(f"{comp.ref}: noise seed must be an integer")
    if wtype == "exp":
        if spec["tau1"] <= 0 or spec["tau2"] <= 0:
            raise InvalidCircuitError(f"{comp.ref}: exp tau1/tau2 must be > 0")
        if spec["td2"] < spec["td1"]:
            raise InvalidCircuitError(f"{comp.ref}: exp needs td2 >= td1")
    if wtype == "sffm" and (spec["fc"] <= 0 or spec["fs"] <= 0):
        raise InvalidCircuitError(f"{comp.ref}: sffm fc and fs must be > 0")
    if wtype == "am" and (spec["fc"] <= 0 or spec["fm"] <= 0):
        raise InvalidCircuitError(f"{comp.ref}: am fc and fm must be > 0")
    if wtype == "pwl" and spec["r"] is not None:
        tiempos = [p[0] for p in spec["points"]]
        if spec["r"] not in tiempos or spec["r"] >= tiempos[-1]:
            raise InvalidCircuitError(
                f"{comp.ref}: pwl r must be one of the point times, before the last")
    if wtype == "pwl":
        td = spec.pop("td")
        if td:
            import decimal
            # suma exacta (Inexact salta: un retardo que no cabe no se redondea)
            try:
                with decimal.localcontext(decimal.Context(prec=1000,
                                                          traps=[decimal.Inexact])):
                    spec["points"] = tuple((t + td, v) for t, v in spec["points"])
                    if spec["r"] is not None:
                        spec["r"] = spec["r"] + td
            except decimal.Inexact as exc:
                raise InvalidCircuitError(
                    f"{comp.ref}: pwl td + t is not exact in Decimal") from exc
    return spec


def _validate_points(ref: str, raw, dim) -> tuple:
    """PWL: ``((t0, v0), (t1, v1), ...)`` con t ≥ 0 estrictamente creciente."""
    if not isinstance(raw, (list, tuple)) or not raw:
        raise InvalidCircuitError(f"{ref}: pwl points must be a non-empty list")
    out, previo = [], None
    for par in raw:
        if not isinstance(par, (list, tuple)) or len(par) != 2:
            raise InvalidCircuitError(f"{ref}: pwl point must be (t, value)")
        t, v = par
        if isinstance(t, bool) or not isinstance(t, Decimal) or not t.is_finite() or t < 0:
            raise InvalidCircuitError(f"{ref}: pwl time must be a finite Decimal >= 0")
        if previo is not None and t <= previo:
            raise InvalidCircuitError(f"{ref}: pwl times must strictly increase")
        if not isinstance(v, Quantity) or v.dimension != dim:
            raise InvalidCircuitError(f"{ref}: pwl value must be a Quantity of the source")
        base = v.to_base()
        if not base.is_finite():
            raise InvalidCircuitError(f"{ref}: pwl value is non-finite")
        out.append((t, base))
        previo = t
    return tuple(out)


def pwl_tiempo_base(spec: dict, t: Decimal, ctx=None) -> Decimal:
    """El instante equivalente dentro de los puntos de un PWL con `r`.

    Tras el último punto `t_n` la onda repite `[r, t_n]` con periodo `P = t_n − r`:
    `u = (t − t_n) mod P`; con `u = 0` vale el último punto (cada final de
    repetición, como en `t_n`) y si no, el de `r + u`. Sin `r`, `t` tal cual.
    """
    r = spec.get("r")
    pts = spec["points"]
    if r is None or t <= pts[-1][0]:
        return t
    periodo = pts[-1][0] - r
    u = (t - pts[-1][0]) % periodo
    return pts[-1][0] if u == 0 else r + u


def _wave_value(spec: dict | None, dc: Decimal, t: Decimal, ctx) -> Decimal:
    """Source value at time ``t`` (Decimal seconds). ``None`` spec = DC."""
    if spec is None:
        return dc
    wtype = spec["type"]
    if wtype == "dc":
        return dc
    if wtype == "step":
        return spec["v1"] if t < spec["t0"] else spec["v2"]
    if wtype == "pwl":
        pts = spec["points"]
        t = pwl_tiempo_base(spec, t, ctx)
        if t <= pts[0][0]:
            return pts[0][1]
        for (ta, va), (tb, vb) in zip(pts, pts[1:]):
            if t < tb:
                frac = ctx.divide(ctx.subtract(t, ta), ctx.subtract(tb, ta))
                return ctx.add(va, ctx.multiply(ctx.subtract(vb, va), frac))
        return pts[-1][1]
    if wtype == "exp":
        v1, v2 = spec["v1"], spec["v2"]
        if t < spec["td1"]:
            return v1
        e1 = ctx.exp(ctx.divide(ctx.subtract(spec["td1"], t), spec["tau1"]))
        out = ctx.add(v1, ctx.multiply(ctx.subtract(v2, v1), ctx.subtract(1, e1)))
        if t >= spec["td2"]:
            e2 = ctx.exp(ctx.divide(ctx.subtract(spec["td2"], t), spec["tau2"]))
            out = ctx.add(out, ctx.multiply(ctx.subtract(v1, v2), ctx.subtract(1, e2)))
        return out
    if wtype == "sffm":
        dos_pi = ctx.multiply(Decimal(2), decimal_pi(ctx))
        mod = decimal_sin(ctx.add(ctx.multiply(ctx.multiply(dos_pi, spec["fs"]), t),
                                  spec["phs"]), ctx)
        arg = ctx.add(ctx.add(ctx.multiply(ctx.multiply(dos_pi, spec["fc"]), t),
                              spec["phc"]), ctx.multiply(spec["mdi"], mod))
        return ctx.add(spec["vo"], ctx.multiply(spec["va"], decimal_sin(arg, ctx)))
    if wtype == "am":
        dos_pi = ctx.multiply(Decimal(2), decimal_pi(ctx))
        tau = ctx.subtract(t, spec["td"])
        mod = decimal_sin(ctx.multiply(ctx.multiply(dos_pi, spec["fm"]), tau), ctx)
        car = decimal_sin(ctx.multiply(ctx.multiply(dos_pi, spec["fc"]), tau), ctx)
        return ctx.multiply(ctx.multiply(spec["va"], ctx.add(spec["oc"], mod)), car)
    if wtype == "sine":
        arg = ctx.multiply(
            ctx.multiply(Decimal(2), decimal_pi(ctx)),
            ctx.multiply(spec["freq"], ctx.subtract(t, spec["td"])))
        return ctx.add(spec["vo"],
                       ctx.multiply(spec["va"], decimal_sin(arg, ctx)))
    if wtype == "dsine":
        fase = ctx.divide(ctx.multiply(spec["phase"], decimal_pi(ctx)), Decimal(180))
        if t < spec["td"]:
            return ctx.add(spec["vo"], ctx.multiply(spec["va"], decimal_sin(fase, ctx)))
        dt = ctx.subtract(t, spec["td"])
        arg = ctx.add(ctx.multiply(ctx.multiply(Decimal(2), decimal_pi(ctx)),
                                   ctx.multiply(spec["freq"], dt)), fase)
        amp = spec["va"] if spec["theta"] == 0 else \
            ctx.multiply(spec["va"], ctx.exp(ctx.minus(ctx.multiply(spec["theta"], dt))))
        return ctx.add(spec["vo"], ctx.multiply(amp, decimal_sin(arg, ctx)))
    if wtype == "noise":
        u = ctx.divide(t, spec["nt"])
        k = int(u.to_integral_value(rounding="ROUND_FLOOR"))
        g = muestras_ruido(int(spec["seed"]), k + 1)
        frac = ctx.subtract(u, Decimal(k))
        val = ctx.add(g[k], ctx.multiply(ctx.subtract(g[k + 1], g[k]), frac))
        return ctx.add(spec["vo"], ctx.multiply(spec["na"], val))
    # pulse (SPICE-style trapezoidal, one-shot when period == 0)
    v1, v2 = spec["v1"], spec["v2"]
    td = spec["td"]
    if t < td:
        return v1
    span = ctx.subtract(t, td)
    if spec["period"] > 0:
        cyc = ctx.divide(span, spec["period"]).to_integral_value(
            rounding="ROUND_FLOOR")
        span = ctx.subtract(span, ctx.multiply(cyc, spec["period"]))
    tr, width, tf = spec["tr"], spec["width"], spec["tf"]
    try:
        if span < tr:
            if tr == 0:
                return v2
            frac = ctx.divide(span, tr)
            return ctx.add(v1, ctx.multiply(ctx.subtract(v2, v1), frac))
        span2 = ctx.subtract(span, tr)
        if span2 < width:
            return v2
        span3 = ctx.subtract(span2, width)
        if span3 < tf:
            if tf == 0:
                return v1
            frac = ctx.divide(span3, tf)
            return ctx.subtract(v2,
                                ctx.multiply(ctx.subtract(v2, v1), frac))
        return v1
    except (Overflow, InvalidOperation):
        return v1


def _extract_ic(comp: Component) -> Decimal | None:
    """Explicit initial condition (``ic`` Quantity) or ``None``.

    C expects a voltage, L a current; any sign allowed, must be finite.
    """
    raw = (comp.parameters or {}).get("ic")
    if raw is None:
        return None
    if comp.type.upper() not in ("C", "L"):
        raise InvalidCircuitError(
            f"{comp.ref}: 'ic' is only supported on C/L components")
    if not isinstance(raw, Quantity):
        raise InvalidCircuitError(
            f"{comp.ref}: 'ic' must be a Quantity")
    dim = VOLTAGE if comp.type.upper() == "C" else CURRENT
    if raw.dimension != dim:
        raise InvalidCircuitError(
            f"{comp.ref}: 'ic' has wrong dimension (got {raw.format()})")
    val = raw.to_base()
    if not val.is_finite():
        raise InvalidCircuitError(f"{comp.ref}: 'ic' is non-finite")
    return val


# ---------------------------------------------------------------------------
# Companion coefficients
# ---------------------------------------------------------------------------

def _bdf2_alphas(hn: Decimal, h_prev: Decimal | None, ctx):
    """Return ``(a0, a1, a2, uniform)`` for variable-step BDF2.

    With step ratio ``r = hn / h_prev``:
    ``a0 = (2r+1)/((r+1)hn)``, ``a1 = -(r+1)/hn``, ``a2 = r^2/((r+1)hn)``.
    Without a previous step (startup) this degenerates to Backward Euler
    (``uniform=False`` signals the fallback).
    """
    if h_prev is None or h_prev <= 0:
        return (ctx.divide(Decimal(1), hn),
                ctx.divide(Decimal(-1), hn), Decimal(0), False)
    r = ctx.divide(hn, h_prev)
    rp1 = ctx.add(r, Decimal(1))
    a0 = ctx.divide(ctx.add(ctx.multiply(Decimal(2), r), Decimal(1)),
                    ctx.multiply(rp1, hn))
    a1 = ctx.divide(ctx.minus(rp1), hn)
    a2 = ctx.divide(ctx.multiply(r, r), ctx.multiply(rp1, hn))
    return (a0, a1, a2, True)


def _decimal_of(fr: Fraction, ctx) -> Decimal:
    return ctx.divide(Decimal(fr.numerator), Decimal(fr.denominator))


def _block_ok(rows: list[Decimal], scale: Decimal) -> bool:
    if not rows:
        return True
    peak = max(abs(v) for v in rows)
    return peak <= ATOL + RTOL * max(Decimal(1), scale)


# ---------------------------------------------------------------------------
# Transient MNA system (per-step residual/Jacobian assembly)
# ---------------------------------------------------------------------------

class _TransientSystem:
    """Residual/Jacobian assembly over a fixed transient MNA layout."""

    def __init__(self, problem: MNAProblem,
                 diodes: dict[str, DiodeParams],
                 variants: dict[str, DiodeVariantParams],
                 bjts: dict[str, BJTParams],
                 mosfets: dict[str, MOSParams],
                 jfets: dict[str, JFETParams],
                 waves: dict[str, dict | None],
                 t_origin: Decimal = Decimal(0)) -> None:
        self.problem = problem
        self.t_origin = t_origin
        self.ctx = make_context()
        self.n = problem.size
        self.n_nodes = len(problem.nodes)
        ctx = self.ctx

        self.cap_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "C"),
            key=lambda c: c.ref.upper(),
        )
        self.cap_value = {c.ref.upper(): c.value.to_base()
                          for c in self.cap_list}
        self.cp_index = {c.ref.upper(): problem.node_index.get(c.pins["1"])
                         for c in self.cap_list}
        self.cn_index = {c.ref.upper(): problem.node_index.get(c.pins["2"])
                         for c in self.cap_list}

        self.ind_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "L"),
            key=lambda c: c.ref.upper(),
        )
        self.ind_value = {c.ref.upper(): c.value.to_base()
                          for c in self.ind_list}
        self.lp_index = {c.ref.upper(): problem.node_index.get(c.pins["1"])
                         for c in self.ind_list}
        self.ln_index = {c.ref.upper(): problem.node_index.get(c.pins["2"])
                         for c in self.ind_list}
        self.lk_index = {c.ref.upper(): problem.vsource_index[c.ref]
                         for c in self.ind_list}

        self.diode_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "D" and c.ref.upper() not in variants),
            key=lambda c: c.ref.upper(),
        )
        self.models = {c.ref.upper(): diodes[c.ref.upper()]
                       for c in self.diode_list}
        self.a_index = {c.ref.upper(): problem.node_index.get(c.pins["A"])
                        for c in self.diode_list}
        self.k_index = {c.ref.upper(): problem.node_index.get(c.pins["K"])
                        for c in self.diode_list}
        self.variant_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "D" and c.ref.upper() in variants),
            key=lambda c: c.ref.upper(),
        )
        self.variant_models = {c.ref.upper(): variants[c.ref.upper()]
                               for c in self.variant_list}
        # diodes (plain and variants) with junction charges (Tt/Cjo)
        self.diode_charge_models = {ref: pp for ref, pp in self.models.items()
                                    if pp.con_cargas}
        self.variant_charge_models = {ref: pp for ref, pp in self.variant_models.items()
                                      if pp.con_cargas}
        self.va_index = {c.ref.upper(): problem.node_index.get(c.pins["A"])
                         for c in self.variant_list}
        self.vk_index = {c.ref.upper(): problem.node_index.get(c.pins["K"])
                         for c in self.variant_list}

        self.bjt_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "Q"),
            key=lambda c: c.ref.upper(),
        )
        self.bjt_models = {c.ref.upper(): bjts[c.ref.upper()]
                           for c in self.bjt_list}
        # BJTs with junction charges (Gummel-Poon transient): their charge
        # currents ride on the BJT terminal currents in residual/jacobian
        self.charge_models = {ref: bp for ref, bp in self.bjt_models.items()
                              if bp.con_cargas}
        # PTF (exceso de fase, Weil de bjtload.c): tau = PTF(rad)*Tf > 0
        self.ptf_models = {ref: bp for ref, bp in self.bjt_models.items()
                           if bp.Ptf is not None and bp.Tf is not None}
        self.c_index = {c.ref.upper(): problem.node_index.get(c.pins["C"])
                        for c in self.bjt_list}
        self.b_index = {c.ref.upper(): problem.node_index.get(c.pins["B"])
                        for c in self.bjt_list}
        self.e_index = {c.ref.upper(): problem.node_index.get(c.pins["E"])
                        for c in self.bjt_list}

        self.mos_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "M"),
            key=lambda c: c.ref.upper(),
        )
        self.mos_models = {c.ref.upper(): mosfets[c.ref.upper()]
                           for c in self.mos_list}
        # MOS L2 con cargas de transitorio (Meyer + uniones de sustrato,
        # puerto de mos2load.c); L1/EKV siguen estaticos (declarado)
        self.mos_charge_models = {ref: mp for ref, mp in self.mos_models.items()
                                  if mp.con_cargas}

        self.jfet_list = sorted(
            (c for c in problem.circuit.components
             if c.type.upper() == "J"),
            key=lambda c: c.ref.upper(),
        )
        self.jfet_models = {c.ref.upper(): jfets[c.ref.upper()]
                            for c in self.jfet_list}
        self.jfet_charge_models = {ref: jp for ref, jp in self.jfet_models.items()
                                   if jp.Cgs is not None or jp.Cgd is not None}

        # Time-varying sources: V constraint rows and I injection nets
        # with their DC base values (b0 carries the DC level; per-step
        # assembly substitutes s(t)).
        self.v_wave_rows: dict[str, int] = {}
        self.v_wave_dc: dict[str, Decimal] = {}
        self.i_wave_nets: dict[str, tuple[int | None, int | None]] = {}
        self.i_wave_dc: dict[str, Decimal] = {}
        by_ref = {c.ref.upper(): c for c in problem.circuit.components}
        for c in problem.circuit.components:
            t = c.type.upper()
            if t == "V":
                self.v_wave_rows[c.ref.upper()] = \
                    problem.vsource_index[c.ref]
                self.v_wave_dc[c.ref.upper()] = c.value.to_base()
            elif t == "I":
                self.i_wave_nets[c.ref.upper()] = (
                    problem.node_index.get(c.pins["+"]),
                    problem.node_index.get(c.pins["-"]))
                self.i_wave_dc[c.ref.upper()] = c.value.to_base()
        self.waves = waves
        self.by_ref = by_ref

        self.a0 = tuple(
            tuple(_decimal_of(v, ctx) for v in row)
            for row in problem.matrix)
        self.b0 = tuple(_decimal_of(v, ctx) for v in problem.rhs)

    # -- small helpers ----------------------------------------------------
    def _x_of(self, x: tuple[Decimal, ...], idx: int | None) -> Decimal:
        return Decimal(0) if idx is None else x[idx]

    # -- dynamic history access -------------------------------------------
    def _dyn(self, dyn_c, dyn_l, ref: str, level: int, kind: str) -> Decimal:
        """History value: kind in vC/iC/iL/vL; level 0 = newest."""
        if kind in ("vC", "iC"):
            seq = dyn_c.get(ref.upper(), ())
        else:
            seq = dyn_l.get(ref.upper(), ())
        if level < len(seq):
            return seq[level][0] if kind in ("vC", "iL") else seq[level][1]
        return Decimal(0)

    # -- companion coefficients -------------------------------------------
    def _cap_comp(self, ref: str, h: Decimal, method: str,
                  h_prev: Decimal | None, dyn_c, ctx):
        cval = self.cap_value[ref]
        if method == "BE" or (method == "BDF2" and h_prev is None):
            geq = ctx.divide(cval, h)
            ieq = ctx.multiply(geq, self._dyn(dyn_c, {}, ref, 0, "vC"))
            return geq, ieq, "BE"
        if method == "TR":
            two = Decimal(2)
            geq = ctx.divide(ctx.multiply(two, cval), h)
            ieq = ctx.add(ctx.multiply(geq, self._dyn(dyn_c, {}, ref, 0, "vC")),
                          self._dyn(dyn_c, {}, ref, 0, "iC"))
            return geq, ieq, "TR"
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        geq = ctx.multiply(a0, cval)
        ieq = ctx.minus(ctx.multiply(
            cval, ctx.add(ctx.multiply(a1, self._dyn(dyn_c, {}, ref, 0, "vC")),
                          ctx.multiply(a2, self._dyn(dyn_c, {}, ref, 1, "vC")))))
        return geq, ieq, "BDF2"

    def _ind_comp(self, ref: str, h: Decimal, method: str,
                  h_prev: Decimal | None, dyn_l, ctx):
        lval = self.ind_value[ref]
        if method == "BE" or (method == "BDF2" and h_prev is None):
            req = ctx.divide(lval, h)
            veq = ctx.minus(ctx.multiply(
                req, self._dyn({}, dyn_l, ref, 0, "iL")))
            return req, veq, "BE"
        if method == "TR":
            two = Decimal(2)
            req = ctx.divide(ctx.multiply(two, lval), h)
            veq = ctx.subtract(
                ctx.minus(ctx.multiply(
                    req, self._dyn({}, dyn_l, ref, 0, "iL"))),
                self._dyn({}, dyn_l, ref, 0, "vL"))
            return req, veq, "TR"
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        req = ctx.multiply(a0, lval)
        veq = ctx.multiply(
            lval, ctx.add(ctx.multiply(a1, self._dyn({}, dyn_l, ref, 0, "iL")),
                          ctx.multiply(a2, self._dyn({}, dyn_l, ref, 1, "iL"))))
        return req, veq, "BDF2"

    def _mos_charge_state(self, mp, vd, vg, vs, vb, prev, ctx):
        """Cargas MOS2 en (vd,vg,vs,vb) dado el estado previo (o None).

        Devuelve ((Qgs,Qgd,Qgb,Qbd,Qbs), (Sgs,Sgd,Sgb,Cbd,Cbs),
        (CmGs,CmGd,CmGb), (Vgs,Vgd,Vgb,Vbd,Vbs)) en marco normalizado, o
        None si no finito. Las cargas de Meyer usan la actualizacion
        incremental de ngspice (mos2load.c): Q = Qprev + (V-Vprev)*(C(x) +
        C(previo) + solape); sin previo (arranque TRANOP) Qprev =
        (2*C(x)+solape)*V. Las de union son funciones verdaderas Q(V)."""


        s = Decimal(1) if mp.polarity == "NMOS" else Decimal(-1)
        vgs_n = ctx.multiply(s, ctx.subtract(vg, vs))
        vgd_n = ctx.multiply(s, ctx.subtract(vg, vd))
        vgb_n = ctx.multiply(s, ctx.subtract(vg, vb))
        vbd_n = ctx.multiply(s, ctx.subtract(vb, vd))
        vbs_n = ctx.multiply(s, ctx.subtract(vb, vs))
        cm = (mos2_meyer_caps(vd, vg, vs, vb, mp, ctx) if mp.model == MODEL_L2
              else mos1_meyer_caps(vd, vg, vs, vb, mp, ctx))
        if cm is None:
            return None
        jc = mos2_junction_charges(vbd_n, vbs_n, mp, ctx)
        if jc is None:
            return None
        (qbd, cbd), (qbs, cbs) = jc
        ov = (ctx.multiply(mp.Cgso, mp.W), ctx.multiply(mp.Cgdo, mp.W),
              ctx.multiply(mp.Cgbo, mp.Le))
        vs_n = (vgs_n, vgd_n, vgb_n)
        if prev is None:
            q_prev = tuple(ctx.multiply(ctx.add(ctx.multiply(Decimal(2), cm[k]), ov[k]), vs_n[k])
                           for k in range(3))
            c_prev = cm
            v_prev = vs_n
        else:
            q_prev = prev[0:3]
            v_prev = prev[10:13]
            c_prev = prev[15:18]
        qs = []
        sums = []
        for k in range(3):
            cap_sum = ctx.add(ctx.add(cm[k], c_prev[k]), ov[k])
            sums.append(cap_sum)
            qs.append(ctx.add(q_prev[k], ctx.multiply(
                ctx.subtract(vs_n[k], v_prev[k]), cap_sum)))
        return ((qs[0], qs[1], qs[2], qbd, qbs),
                (sums[0], sums[1], sums[2], cbd, cbs),
                cm, (vgs_n, vgd_n, vgb_n, vbd_n, vbs_n))

    def _ptf_delta(self, ref, bp, vc, vb, ve, chg_p, ctx):
        """(delta_IC, d_delta_dVF, d_delta_dVR) de Weil en signo forward, o
        None. delta = S_new - IF/qb con S_new = cc_weil + cex/qb (bjtload.c
        line592-612); las derivadas son las del termino lagged menos las del
        directo (arg3-1) por (gf*w + IF*dw_f) y (IF*dw_r)."""


        from academic_core.domain.circuits.mna.bjt import (
            _inverse_qb,
            bjt_conductances,
            bjt_injection_currents,
        )

        _arg3, _arg2, _denom, _ratio, _s1, _s2 = chg_p[ref]
        vf, vr = _junction_voltages(vc, vb, ve, bp, ctx) \
            if hasattr(self, "_junction_voltages") else (None, None)
        if vf is None:
            from academic_core.domain.circuits.mna.bjt import _junction_voltages as _jv
            vf, vr = _jv(vc, vb, ve, bp, ctx)
        if_val, ir_val = bjt_injection_currents(vc, vb, ve, bp, ctx)
        gf, gr = bjt_conductances(vc, vb, ve, bp, ctx)
        if not all(v.is_finite() for v in (if_val, ir_val, gf, gr)):
            return None
        try:
            w, dw_f, dw_r = _inverse_qb(vf, vr, if_val, ir_val, gf, gr, bp, ctx)
            _ccw = ctx.divide(ctx.subtract(
                ctx.multiply(_s1, ctx.add(ctx.add(Decimal(1), _ratio), _arg2)),
                ctx.multiply(_s2, _ratio)), _denom)
            _snew = ctx.add(_ccw, ctx.multiply(ctx.multiply(if_val, _arg3), w))
            _delta = ctx.subtract(_snew, ctx.multiply(if_val, w))
            _am1 = ctx.subtract(_arg3, Decimal(1))
            _ddf = ctx.multiply(_am1, ctx.add(ctx.multiply(gf, w),
                                              ctx.multiply(if_val, dw_f)))
            _ddr = ctx.multiply(_am1, ctx.multiply(if_val, dw_r))
            _vals = (_delta, _ddf, _ddr, _snew)
            if not all(v.is_finite() for v in _vals):
                return None
            return _vals
        except (Overflow, InvalidOperation):
            return None

    def _chg_comp_mos(self, ref: str, h: Decimal, method: str,
                      h_prev: Decimal | None, dyn_qm, ctx):
        """(a0, hist_gs, hist_gd, hist_gb, hist_bd, hist_bs, metodo) MOS2.

        Entradas dyn_qm[ref]: (Q0..Q4, I0..I4, V0..V4, C0..C4)"""


        def hist(level, slot):
            seq = dyn_qm.get(ref, ()) if dyn_qm else ()
            return seq[level][slot] if level < len(seq) else Decimal(0)

        if method == "BE" or (method == "BDF2" and h_prev is None):
            a0 = ctx.divide(Decimal(1), h)
            return (a0, *(ctx.minus(ctx.divide(hist(0, k), h)) for k in range(5)), "BE")
        if method == "TR":
            a0 = ctx.divide(Decimal(2), h)
            return (a0, *(ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, k))),
                                       hist(0, 5 + k)) for k in range(5)), "TR")
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        return (a0, *(ctx.add(ctx.multiply(a1, hist(0, k)),
                              ctx.multiply(a2, hist(1, k))) for k in range(5)), "BDF2")

    def _chg_comp(self, ref: str, h: Decimal, method: str,
                  h_prev: Decimal | None, dyn_q, ctx):
        """Charge-current coefficients for one BJT: I = a0*Q(x) + hist.

        dyn_q[ref] entries are (Qbe, Qbc, Ibe, Ibc, VF, VR, Cbe, Cbc),
        newest first; missing history reads as zero (charge-free start)."""

        def hist(level, slot):
            seq = dyn_q.get(ref, ())
            return seq[level][slot] if level < len(seq) else Decimal(0)

        if method == "BE" or (method == "BDF2" and h_prev is None):
            a0 = ctx.divide(Decimal(1), h)
            return (a0, ctx.minus(ctx.divide(hist(0, 0), h)),
                    ctx.minus(ctx.divide(hist(0, 1), h)), "BE")
        if method == "TR":
            a0 = ctx.divide(Decimal(2), h)
            return (a0,
                    ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, 0))), hist(0, 2)),
                    ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, 1))), hist(0, 3)),
                    "TR")
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        return (a0,
                ctx.add(ctx.multiply(a1, hist(0, 0)), ctx.multiply(a2, hist(1, 0))),
                ctx.add(ctx.multiply(a1, hist(0, 1)), ctx.multiply(a2, hist(1, 1))),
                "BDF2")

    def _chg_comp_diode(self, ref: str, h: Decimal, method: str,
                        h_prev: Decimal | None, dyn_qd, ctx):
        """(a0, hist, metodo) del diodo: IQ = a0*Q(x) + hist; slots (Q, I, VD, C)."""

        def hist(level, slot):
            seq = dyn_qd.get(ref, ())
            return seq[level][slot] if level < len(seq) else Decimal(0)

        if method == "BE" or (method == "BDF2" and h_prev is None):
            return (ctx.divide(Decimal(1), h),
                    ctx.minus(ctx.divide(hist(0, 0), h)), "BE")
        if method == "TR":
            a0 = ctx.divide(Decimal(2), h)
            return (a0, ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, 0))),
                                     hist(0, 1)), "TR")
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        return (a0, ctx.add(ctx.multiply(a1, hist(0, 0)),
                            ctx.multiply(a2, hist(1, 0))), "BDF2")

    def _chg_comp_j(self, ref: str, h: Decimal, method: str,
                    h_prev: Decimal | None, dyn_qj, ctx):
        """(a0, hist_gs, hist_gd, metodo) JFET; slots (Qgs, Qgd, Igs, Igd,
        VGSn, VGDn, Cgs, Cgd)"""


        def hist(level, slot):
            seq = dyn_qj.get(ref, ()) if dyn_qj else ()
            return seq[level][slot] if level < len(seq) else Decimal(0)

        if method == "BE" or (method == "BDF2" and h_prev is None):
            return (ctx.divide(Decimal(1), h),
                    ctx.minus(ctx.divide(hist(0, 0), h)),
                    ctx.minus(ctx.divide(hist(0, 1), h)), "BE")
        if method == "TR":
            a0 = ctx.divide(Decimal(2), h)
            return (a0,
                    ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, 0))), hist(0, 2)),
                    ctx.subtract(ctx.minus(ctx.multiply(a0, hist(0, 1))), hist(0, 3)),
                    "TR")
        a0, a1, a2, _ = _bdf2_alphas(h, h_prev, ctx)
        return (a0,
                ctx.add(ctx.multiply(a1, hist(0, 0)), ctx.multiply(a2, hist(1, 0))),
                ctx.add(ctx.multiply(a1, hist(0, 1)), ctx.multiply(a2, hist(1, 1))),
                "BDF2")

    def _comps(self, h: Decimal, method: str, h_prev: Decimal | None,
               dyn_c, dyn_l, ctx, dyn_q=None, dyn_qd=None, dyn_qm=None,
               dyn_qj=None, dyn_qp=None):
        """All companion coefficients + effective method per L/C/Q."""
        cap, used = {}, set()
        for c in self.cap_list:
            g, e, m = self._cap_comp(c.ref.upper(), h, method, h_prev,
                                     dyn_c, ctx)
            cap[c.ref.upper()] = (g, e)
            used.add(m)
        ind = {}
        for c in self.ind_list:
            r, e, m = self._ind_comp(c.ref.upper(), h, method, h_prev,
                                     dyn_l, ctx)
            ind[c.ref.upper()] = (r, e)
            used.add(m)
        chg = {}
        for ref in self.charge_models:
            a0, hbe, hbc, m = self._chg_comp(ref, h, method, h_prev,
                                             dyn_q or {}, ctx)
            chg[ref] = (a0, hbe, hbc)
            used.add(m)
        chg_d = {}
        for ref in (*self.diode_charge_models, *self.variant_charge_models):
            a0, hist_d, m = self._chg_comp_diode(ref, h, method, h_prev,
                                                 dyn_qd or {}, ctx)
            chg_d[ref] = (a0, hist_d)
            used.add(m)
        chg_m = {}
        for ref in self.mos_charge_models:
            _cm = self._chg_comp_mos(ref, h, method, h_prev, dyn_qm or {}, ctx)
            _seq = (dyn_qm or {}).get(ref, ())
            _prev = _seq[0] if _seq else None
            chg_m[ref] = _cm[:-1] + (_prev,)
            used.add(_cm[-1])
        chg_j = {}
        for ref in self.jfet_charge_models:
            _cj = self._chg_comp_j(ref, h, method, h_prev, dyn_qj or {}, ctx)
            chg_j[ref] = _cj[:-1]
            used.add(_cj[-1])
        chg_p = {}
        for ref, bp in self.ptf_models.items():
            _tau = ctx.multiply(ctx.multiply(bp.Ptf, _PI_DEC / 180), bp.Tf)
            _a = ctx.divide(h, _tau) if _tau != 0 else Decimal(0)
            _arg2 = ctx.multiply(Decimal(3), _a)
            _arg1 = ctx.multiply(_arg2, _a)
            _denom = ctx.add(ctx.add(Decimal(1), _arg1), _arg2)
            _arg3 = ctx.divide(_arg1, _denom)
            _ratio = ctx.divide(h, h_prev) if h_prev else Decimal(1)
            _seq = (dyn_qp or {}).get(ref, ())
            _s1 = _seq[0] if len(_seq) > 0 else Decimal(0)
            _s2 = _seq[1] if len(_seq) > 1 else _s1
            chg_p[ref] = (_arg3, _arg2, _denom, _ratio, _s1, _s2)
        return cap, ind, used, chg, chg_d, chg_m, chg_j, chg_p

    # -- residual ----------------------------------------------------------
    def residual(self, x: tuple[Decimal, ...], t: Decimal,
                 comps, ctx) -> tuple[Decimal, ...] | None:
        cap, ind, chg, chg_d, chg_m, chg_j, chg_p = comps
        try:
            acc = []
            for i in range(self.n):
                total = Decimal(0)
                row = self.a0[i]
                for j in range(self.n):
                    total = ctx.add(total, ctx.multiply(row[j], x[j]))
                acc.append(ctx.subtract(total, self.b0[i]))
            # Time-varying sources: substitute s(t) for the DC level.
            for ref, row in self.v_wave_rows.items():
                spec = self.waves.get(ref)
                if spec is None:
                    continue
                s = _wave_value(spec, self.v_wave_dc[ref], ctx.add(t, self.t_origin), ctx)
                acc[row] = ctx.add(acc[row],
                                   ctx.subtract(self.v_wave_dc[ref], s))
            for ref, (ip, im) in self.i_wave_nets.items():
                spec = self.waves.get(ref)
                if spec is None:
                    continue
                s = _wave_value(spec, self.i_wave_dc[ref], ctx.add(t, self.t_origin), ctx)
                delta = ctx.subtract(self.i_wave_dc[ref], s)
                if ip is not None:
                    acc[ip] = ctx.add(acc[ip], delta)
                if im is not None:
                    acc[im] = ctx.subtract(acc[im], delta)
            # Capacitor Norton companions.
            for c in self.cap_list:
                ref = c.ref.upper()
                geq, ieq = cap[ref]
                vp = self._x_of(x, self.cp_index[ref])
                vn = self._x_of(x, self.cn_index[ref])
                dv = ctx.subtract(vp, vn)
                ip, inn = self.cp_index[ref], self.cn_index[ref]
                if ip is not None:
                    acc[ip] = ctx.add(acc[ip],
                                      ctx.subtract(ctx.multiply(geq, dv), ieq))
                if inn is not None:
                    acc[inn] = ctx.add(
                        acc[inn],
                        ctx.add(ctx.multiply(geq, ctx.minus(dv)), ieq))
            # Inductor series companions (overwrite short-circuit rows).
            for c in self.ind_list:
                ref = c.ref.upper()
                req, veq = ind[ref]
                k = self.lk_index[ref]
                vp = self._x_of(x, self.lp_index[ref])
                vn = self._x_of(x, self.ln_index[ref])
                il = self._x_of(x, k)
                acc[k] = ctx.subtract(
                    ctx.subtract(ctx.subtract(vp, vn),
                                 ctx.multiply(req, il)), veq)
            # Memoryless nonlinear devices (F8-H/I/K, unmodified math).
            for ref in self.models:
                p = self.models[ref]
                vd = ctx.subtract(self._x_of(x, self.a_index[ref]),
                                  self._x_of(x, self.k_index[ref]))
                ival, _, _ = companion(vd, p, ctx)
                if not ival.is_finite():
                    return None
                ia, ik = self.a_index[ref], self.k_index[ref]
                if ia is not None:
                    acc[ia] = ctx.add(acc[ia], ival)
                if ik is not None:
                    acc[ik] = ctx.subtract(acc[ik], ival)
            for ref in self.variant_models:
                p = self.variant_models[ref]
                vd = ctx.subtract(self._x_of(x, self.va_index[ref]),
                                  self._x_of(x, self.vk_index[ref]))
                ival, _, _ = variant_companion(vd, p, ctx)
                if not ival.is_finite():
                    return None
                ia, ik = self.va_index[ref], self.vk_index[ref]
                if ia is not None:
                    acc[ia] = ctx.add(acc[ia], ival)
                if ik is not None:
                    acc[ik] = ctx.subtract(acc[ik], ival)
            for ref, dp in self.diode_charge_models.items():
                vd = ctx.subtract(self._x_of(x, self.a_index[ref]),
                                  self._x_of(x, self.k_index[ref]))
                ch = diode_charges(vd, dp, ctx)
                if ch is None:
                    return None
                a0q, hist_q = chg_d[ref]
                iq = ctx.add(ctx.multiply(a0q, ch[0]), hist_q)
                ia, ik = self.a_index[ref], self.k_index[ref]
                if ia is not None:
                    acc[ia] = ctx.add(acc[ia], iq)
                if ik is not None:
                    acc[ik] = ctx.subtract(acc[ik], iq)
            for ref, vp in self.variant_charge_models.items():
                vd = ctx.subtract(self._x_of(x, self.va_index[ref]),
                                  self._x_of(x, self.vk_index[ref]))
                ch = variant_charges(vd, vp, ctx)
                if ch is None:
                    return None
                a0q, hist_q = chg_d[ref]
                iq = ctx.add(ctx.multiply(a0q, ch[0]), hist_q)
                ia, ik = self.va_index[ref], self.vk_index[ref]
                if ia is not None:
                    acc[ia] = ctx.add(acc[ia], iq)
                if ik is not None:
                    acc[ik] = ctx.subtract(acc[ik], iq)
            for ref in self.bjt_models:
                bp = self.bjt_models[ref]
                vc = self._x_of(x, self.c_index[ref])
                vb = self._x_of(x, self.b_index[ref])
                ve = self._x_of(x, self.e_index[ref])
                ic, ib, ie = bjt_terminal_currents(vc, vb, ve, bp, ctx)
                if not (ic.is_finite() and ib.is_finite() and ie.is_finite()):
                    return None
                for idx, cur in ((self.c_index[ref], ic),
                                 (self.b_index[ref], ib),
                                 (self.e_index[ref], ie)):
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            # Junction-charge currents (Gummel-Poon transient): the BE
            # charge flows B->E and the BC charge B->C in forward sign;
            # with s = +1 (NPN) / -1 (PNP) they enter IB as s*(Ibe+Ibc),
            # leave IE as s*Ibe and IC as s*Ibc (KCL sum zero).
            for ref, bp in self.ptf_models.items():
                if ref in chg_p:
                    vc = self._x_of(x, self.c_index[ref])
                    vb = self._x_of(x, self.b_index[ref])
                    ve = self._x_of(x, self.e_index[ref])
                    _wd = self._ptf_delta(ref, bp, vc, vb, ve, chg_p, ctx)
                    if _wd is None:
                        return None
                    _s_ptf = Decimal(1) if bp.polarity == "NPN" else Decimal(-1)
                    _d_ic = ctx.multiply(_s_ptf, _wd[0])
                    if self.c_index[ref] is not None:
                        acc[self.c_index[ref]] = ctx.add(acc[self.c_index[ref]], _d_ic)
                    if self.e_index[ref] is not None:
                        acc[self.e_index[ref]] = ctx.subtract(acc[self.e_index[ref]], _d_ic)
            for ref, bp in self.charge_models.items():
                vc = self._x_of(x, self.c_index[ref])
                vb = self._x_of(x, self.b_index[ref])
                ve = self._x_of(x, self.e_index[ref])
                ch = bjt_charges(vc, vb, ve, bp, ctx)
                if ch is None:
                    return None
                (qbe, qbc), _c = ch
                a0q, hist_be, hist_bc = chg[ref]
                ibe_m = ctx.add(ctx.multiply(a0q, qbe), hist_be)
                ibc_m = ctx.add(ctx.multiply(a0q, qbc), hist_bc)
                s = Decimal(1) if bp.polarity == "NPN" else Decimal(-1)
                ib_q = ctx.multiply(s, ctx.add(ibe_m, ibc_m))
                ie_q = ctx.minus(ctx.multiply(s, ibe_m))
                ic_q = ctx.minus(ctx.multiply(s, ibc_m))
                for idx, cur in ((self.c_index[ref], ic_q),
                                 (self.b_index[ref], ib_q),
                                 (self.e_index[ref], ie_q)):
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            for ref in self.mos_models:
                mp = self.mos_models[ref]
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                vb = self._x_of(x, self._nidx(pins["B"]))
                idc, ig, isc, ib = mos_terminal_currents(
                    vd, vg, vs, vb, mp, ctx)
                if not all(v.is_finite() for v in (idc, ig, isc, ib)):
                    return None
                for pin, cur in (("D", idc), ("G", ig),
                                 ("S", isc), ("B", ib)):
                    idx = self._nidx(pins[pin])
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            for ref, mp in self.mos_charge_models.items():
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                vb = self._x_of(x, self._nidx(pins["B"]))
                _a0m, _hgs, _hgd, _hgb, _hbd, _hbs, _prev_m = chg_m[ref]
                _st = self._mos_charge_state(mp, vd, vg, vs, vb, _prev_m, ctx)
                if _st is None:
                    return None
                (_qs, _sums, _cm, _vs_n) = _st
                _s = Decimal(1) if mp.polarity == "NMOS" else Decimal(-1)
                _igs = ctx.add(ctx.multiply(_a0m, _qs[0]), _hgs)
                _igd = ctx.add(ctx.multiply(_a0m, _qs[1]), _hgd)
                _igb = ctx.add(ctx.multiply(_a0m, _qs[2]), _hgb)
                _ibd = ctx.add(ctx.multiply(_a0m, _qs[3]), _hbd)
                _ibs = ctx.add(ctx.multiply(_a0m, _qs[4]), _hbs)
                for pin, cur in (("G", ctx.multiply(_s, ctx.add(ctx.add(_igs, _igd), _igb))),
                                 ("S", ctx.add(ctx.minus(ctx.multiply(_s, _igs)),
                                               ctx.minus(ctx.multiply(_s, _ibs)))),
                                 ("D", ctx.add(ctx.minus(ctx.multiply(_s, _igd)),
                                               ctx.minus(ctx.multiply(_s, _ibd)))),
                                 ("B", ctx.add(ctx.minus(ctx.multiply(_s, _igb)),
                                               ctx.multiply(_s, ctx.add(_ibd, _ibs))))):
                    idx = self._nidx(pins[pin])
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            for ref, jp in self.jfet_charge_models.items():
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                _chj = jfet_charges(vd, vg, vs, jp, ctx)
                if _chj is None:
                    return None
                (_qgs, _qgd), (_cgs_j, _cgd_j) = _chj
                _a0j, _hgs, _hgd = chg_j[ref]
                _s_j = Decimal(1) if jp.polarity == "NCHAN" else Decimal(-1)
                _igs_j = ctx.add(ctx.multiply(_a0j, _qgs), _hgs)
                _igd_j = ctx.add(ctx.multiply(_a0j, _qgd), _hgd)
                for pin, cur in (("G", ctx.multiply(_s_j, ctx.add(_igs_j, _igd_j))),
                                 ("S", ctx.minus(ctx.multiply(_s_j, _igs_j))),
                                 ("D", ctx.minus(ctx.multiply(_s_j, _igd_j)))):
                    idx = self._nidx(pins[pin])
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            for ref in self.jfet_models:
                jp = self.jfet_models[ref]
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                idc, ig, isc = jfet_terminal_currents(vd, vg, vs, jp, ctx)
                if not all(v.is_finite() for v in (idc, ig, isc)):
                    return None
                for pin, cur in (("D", idc), ("G", ig), ("S", isc)):
                    idx = self._nidx(pins[pin])
                    if idx is not None:
                        acc[idx] = ctx.add(acc[idx], cur)
            if not all(v.is_finite() for v in acc):
                return None
            return tuple(acc)
        except (Overflow, InvalidOperation):
            return None

    def _nidx(self, net: str) -> int | None:
        return self.problem.node_index.get(net)

    # -- jacobian ----------------------------------------------------------
    def jacobian(self, x: tuple[Decimal, ...], comps, ctx,
                 ) -> list[list[Decimal]] | None:
        cap, ind, chg, chg_d, chg_m, chg_j, chg_p = comps
        try:
            rows = [list(r) for r in self.a0]
            for c in self.cap_list:
                ref = c.ref.upper()
                geq, _ = cap[ref]
                ip, inn = self.cp_index[ref], self.cn_index[ref]
                if ip is not None:
                    rows[ip][ip] = ctx.add(rows[ip][ip], geq)
                if inn is not None:
                    rows[inn][inn] = ctx.add(rows[inn][inn], geq)
                if ip is not None and inn is not None:
                    rows[ip][inn] = ctx.subtract(rows[ip][inn], geq)
                    rows[inn][ip] = ctx.subtract(rows[inn][ip], geq)
            for c in self.ind_list:
                ref = c.ref.upper()
                req, _ = ind[ref]
                k = self.lk_index[ref]
                ip, inn = self.lp_index[ref], self.ln_index[ref]
                rows[k] = [Decimal(0)] * self.n
                if ip is not None:
                    rows[k][ip] = Decimal(1)
                if inn is not None:
                    rows[k][inn] = Decimal(-1)
                rows[k][k] = ctx.minus(req)
            for ref in self.models:
                p = self.models[ref]
                vd = ctx.subtract(self._x_of(x, self.a_index[ref]),
                                  self._x_of(x, self.k_index[ref]))
                _, gval, _ = companion(vd, p, ctx)
                if not gval.is_finite():
                    return None
                ia, ik = self.a_index[ref], self.k_index[ref]
                if ia is not None:
                    rows[ia][ia] = ctx.add(rows[ia][ia], gval)
                if ik is not None:
                    rows[ik][ik] = ctx.add(rows[ik][ik], gval)
                if ia is not None and ik is not None:
                    rows[ia][ik] = ctx.subtract(rows[ia][ik], gval)
                    rows[ik][ia] = ctx.subtract(rows[ik][ia], gval)
            for ref in self.variant_models:
                p = self.variant_models[ref]
                vd = ctx.subtract(self._x_of(x, self.va_index[ref]),
                                  self._x_of(x, self.vk_index[ref]))
                _, gval, _ = variant_companion(vd, p, ctx)
                if not gval.is_finite():
                    return None
                ia, ik = self.va_index[ref], self.vk_index[ref]
                if ia is not None:
                    rows[ia][ia] = ctx.add(rows[ia][ia], gval)
                if ik is not None:
                    rows[ik][ik] = ctx.add(rows[ik][ik], gval)
                if ia is not None and ik is not None:
                    rows[ia][ik] = ctx.subtract(rows[ia][ik], gval)
                    rows[ik][ia] = ctx.subtract(rows[ik][ia], gval)
            for ref, dp in self.diode_charge_models.items():
                vd = ctx.subtract(self._x_of(x, self.a_index[ref]),
                                  self._x_of(x, self.k_index[ref]))
                ch = diode_charges(vd, dp, ctx)
                if ch is None:
                    return None
                geq = ctx.multiply(chg_d[ref][0], ch[1])
                ia, ik = self.a_index[ref], self.k_index[ref]
                if ia is not None:
                    rows[ia][ia] = ctx.add(rows[ia][ia], geq)
                if ik is not None:
                    rows[ik][ik] = ctx.add(rows[ik][ik], geq)
                if ia is not None and ik is not None:
                    rows[ia][ik] = ctx.subtract(rows[ia][ik], geq)
                    rows[ik][ia] = ctx.subtract(rows[ik][ia], geq)
            for ref, vp in self.variant_charge_models.items():
                vd = ctx.subtract(self._x_of(x, self.va_index[ref]),
                                  self._x_of(x, self.vk_index[ref]))
                ch = variant_charges(vd, vp, ctx)
                if ch is None:
                    return None
                geq = ctx.multiply(chg_d[ref][0], ch[1])
                ia, ik = self.va_index[ref], self.vk_index[ref]
                if ia is not None:
                    rows[ia][ia] = ctx.add(rows[ia][ia], geq)
                if ik is not None:
                    rows[ik][ik] = ctx.add(rows[ik][ik], geq)
                if ia is not None and ik is not None:
                    rows[ia][ik] = ctx.subtract(rows[ia][ik], geq)
                    rows[ik][ia] = ctx.subtract(rows[ik][ia], geq)
            for ref in self.bjt_models:
                bp = self.bjt_models[ref]
                vc = self._x_of(x, self.c_index[ref])
                vb = self._x_of(x, self.b_index[ref])
                ve = self._x_of(x, self.e_index[ref])
                bj = bjt_jacobian(vc, vb, ve, bp, ctx)
                if bj is None:
                    return None
                nodes = (self.c_index[ref], self.b_index[ref],
                         self.e_index[ref])
                for r_i in range(3):
                    n_r = nodes[r_i]
                    if n_r is None:
                        continue
                    for c_j in range(3):
                        n_c = nodes[c_j]
                        if n_c is None:
                            continue
                        rows[n_r][n_c] = ctx.add(rows[n_r][n_c], bj[r_i][c_j])
            for ref, bp in self.ptf_models.items():
                if ref in chg_p:
                    vc = self._x_of(x, self.c_index[ref])
                    vb = self._x_of(x, self.b_index[ref])
                    ve = self._x_of(x, self.e_index[ref])
                    _wd = self._ptf_delta(ref, bp, vc, vb, ve, chg_p, ctx)
                    if _wd is None:
                        return None
                    _ddf, _ddr = _wd[1], _wd[2]
                    _ic_r, _ib_r, _ie_r = (self.c_index[ref], self.b_index[ref],
                                           self.e_index[ref])
                    # fila C: d/dVB = ddf+ddr, d/dVE = -ddf, d/dVC = -ddr; fila E negada
                    for _row, _sgn in ((_ic_r, 1), (_ie_r, -1)):
                        if _row is None:
                            continue
                        if _ib_r is not None:
                            rows[_row][_ib_r] = ctx.add(rows[_row][_ib_r],
                                                        ctx.multiply(Decimal(_sgn), ctx.add(_ddf, _ddr)))
                        if _ie_r is not None and _row != _ie_r or _row == _ie_r:
                            rows[_row][_ie_r] = ctx.add(rows[_row][_ie_r],
                                                        ctx.multiply(Decimal(_sgn), ctx.minus(_ddf)))
                        if _ic_r is not None:
                            rows[_row][_ic_r] = ctx.add(rows[_row][_ic_r],
                                                        ctx.multiply(Decimal(_sgn), ctx.minus(_ddr)))
            for ref, bp in self.charge_models.items():
                vc = self._x_of(x, self.c_index[ref])
                vb = self._x_of(x, self.b_index[ref])
                ve = self._x_of(x, self.e_index[ref])
                ch = bjt_charges(vc, vb, ve, bp, ctx)
                if ch is None:
                    return None
                (_q, (cbe_q, cbc_q, cross_q)) = ch
                a0q = chg[ref][0]
                # charge-current stamps: BE between B-E, BC between B-C
                # (the polarity signs cancel, as in the residual derivation)
                for (ip, inn), ceq in (((self.b_index[ref], self.e_index[ref]), cbe_q),
                                        ((self.b_index[ref], self.c_index[ref]), cbc_q)):
                    geq = ctx.multiply(a0q, ceq)
                    if ip is not None:
                        rows[ip][ip] = ctx.add(rows[ip][ip], geq)
                    if inn is not None:
                        rows[inn][inn] = ctx.add(rows[inn][inn], geq)
                    if ip is not None and inn is not None:
                        rows[ip][inn] = ctx.subtract(rows[ip][inn], geq)
                        rows[inn][ip] = ctx.subtract(rows[inn][ip], geq)
                if cross_q:
                    # transcapacidad XTF dQbe/dVbc (filas B/E, columnas B/C;
                    # los signos de polaridad se cancelan como en el diagonal)
                    gx = ctx.multiply(a0q, cross_q)
                    ib_, ie_, ic_ = (self.b_index[ref], self.e_index[ref],
                                     self.c_index[ref])
                    if ib_ is not None:
                        rows[ib_][ib_] = ctx.add(rows[ib_][ib_], gx)
                        if ic_ is not None:
                            rows[ib_][ic_] = ctx.subtract(rows[ib_][ic_], gx)
                    if ie_ is not None:
                        if ib_ is not None:
                            rows[ie_][ib_] = ctx.subtract(rows[ie_][ib_], gx)
                        if ic_ is not None:
                            rows[ie_][ic_] = ctx.add(rows[ie_][ic_], gx)
            for ref in self.mos_models:
                mp = self.mos_models[ref]
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                vb = self._x_of(x, self._nidx(pins["B"]))
                mj = mos_jacobian(vd, vg, vs, vb, mp, ctx)
                if mj is None:
                    return None
                order = ("D", "G", "S", "B")
                for r_i, pin_r in enumerate(order):
                    n_r = self._nidx(pins[pin_r])
                    if n_r is None:
                        continue
                    for c_j, pin_c in enumerate(order):
                        n_c = self._nidx(pins[pin_c])
                        if n_c is None:
                            continue
                        rows[n_r][n_c] = ctx.add(rows[n_r][n_c],
                                                 mj[r_i][c_j])
            for ref, mp in self.mos_charge_models.items():
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                vb = self._x_of(x, self._nidx(pins["B"]))
                _a0m, _h1, _h2, _h3, _h4, _h5, _prev_m = chg_m[ref]
                _st = self._mos_charge_state(mp, vd, vg, vs, vb, _prev_m, ctx)
                if _st is None:
                    return None
                (_qs, _sums, _cm, _vs_n) = _st
                _idx = {k: self._nidx(pins[k]) for k in ("D", "G", "S", "B")}
                for (rp, rn), _cap in ((("G", "S"), _sums[0]), (("G", "D"), _sums[1]),
                                       (("G", "B"), _sums[2]), (("B", "D"), _sums[3]),
                                       (("B", "S"), _sums[4])):
                    geq = ctx.multiply(_a0m, _cap)
                    if not geq:
                        continue
                    ip, inn = _idx[rp], _idx[rn]
                    if ip is not None:
                        rows[ip][ip] = ctx.add(rows[ip][ip], geq)
                    if inn is not None:
                        rows[inn][inn] = ctx.add(rows[inn][inn], geq)
                    if ip is not None and inn is not None:
                        rows[ip][inn] = ctx.subtract(rows[ip][inn], geq)
                        rows[inn][ip] = ctx.subtract(rows[inn][ip], geq)
            for ref, jp in self.jfet_charge_models.items():
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                _chj = jfet_charges(vd, vg, vs, jp, ctx)
                if _chj is None:
                    return None
                (_qgs, _qgd), (_cgs_j, _cgd_j) = _chj
                _a0j = chg_j[ref][0]
                for (rp, rn), _cap_j in ((("G", "S"), _cgs_j), (("G", "D"), _cgd_j)):
                    geq = ctx.multiply(_a0j, _cap_j)
                    if not geq:
                        continue
                    ip = self._nidx(pins[rp])
                    inn = self._nidx(pins[rn])
                    if ip is not None:
                        rows[ip][ip] = ctx.add(rows[ip][ip], geq)
                    if inn is not None:
                        rows[inn][inn] = ctx.add(rows[inn][inn], geq)
                    if ip is not None and inn is not None:
                        rows[ip][inn] = ctx.subtract(rows[ip][inn], geq)
                        rows[inn][ip] = ctx.subtract(rows[inn][ip], geq)
            for ref in self.jfet_models:
                jp = self.jfet_models[ref]
                pins = self.by_ref[ref].pins
                vd = self._x_of(x, self._nidx(pins["D"]))
                vg = self._x_of(x, self._nidx(pins["G"]))
                vs = self._x_of(x, self._nidx(pins["S"]))
                jj = jfet_jacobian(vd, vg, vs, jp, ctx)
                if jj is None:
                    return None
                order = ("D", "G", "S")
                for r_i, pin_r in enumerate(order):
                    n_r = self._nidx(pins[pin_r])
                    if n_r is None:
                        continue
                    for c_j, pin_c in enumerate(order):
                        n_c = self._nidx(pins[pin_c])
                        if n_c is None:
                            continue
                        rows[n_r][n_c] = ctx.add(rows[n_r][n_c],
                                                 jj[r_i][c_j])
            for r in rows:
                if not all(v.is_finite() for v in r):
                    return None
            return rows
        except (Overflow, InvalidOperation):
            return None

    def block_norms(self, f: tuple[Decimal, ...]
                    ) -> tuple[Decimal, Decimal]:
        kcl = [abs(v) for v in f[:self.n_nodes]]
        aux = [abs(v) for v in f[self.n_nodes:]]
        zero = Decimal(0)
        return (max(kcl) if kcl else zero, max(aux) if aux else zero)

    def scale_of(self, x: tuple[Decimal, ...]) -> Decimal:
        peak = max([abs(v) for v in x] or [Decimal(0)])
        return max(Decimal(1), peak)


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def _digest_for(structure: dict) -> str:
    return hashlib.sha256(
        json.dumps(structure, sort_keys=True, default=str).encode()
    ).hexdigest()


def _canonical_structure(circuit: Circuit, config: TransientConfig,
                         ics: dict[str, Decimal],
                         waves: dict[str, dict | None]) -> dict:
    entries = []
    for c in circuit.components:
        entry = {
            "ref": c.ref,
            "type": c.type.upper(),
            "value_base_units": (str(c.value.to_base())
                                 if c.value is not None else None),
            "pins": dict(sorted(c.pins.items())),
        }
        if c.type.upper() in DEPENDENT_TYPES:
            entry["control"] = {
                k: str(v) for k, v in sorted(
                    dict(c.parameters or {}).items(), key=lambda kv: kv[0])
            }
        if c.ref.upper() in ics:
            entry["ic"] = str(ics[c.ref.upper()])
        if c.ref.upper() in waves and waves[c.ref.upper()] is not None:
            entry["wave"] = {k: str(v)
                             for k, v in sorted(waves[c.ref.upper()].items())}
        entries.append(entry)
    return {
        "solver": ENGINE_VERSION,
        "formulation": ("transient DAE: A0 x - b(t) + D(x) + C/L companions; "
                        "implicit BE/TR/BDF2; damped Newton per step"),
        "method": config.method,
        "tolerances": {"reltol": str(config.reltol),
                       "abstol": str(config.abstol),
                       "newton_rtol": str(RTOL), "newton_atol": str(ATOL),
                       "newton_stol": str(STOL)},
        "tstop": str(config.tstop),
        "t_origin": str(config.t_origin),
        "h_init": str(config.h_init),
        "h_min": str(config.h_min),
        "h_max": str(config.h_max),
        "circuit_name": circuit.name,
        "components": sorted(entries, key=lambda d: d["ref"]),
    }


def _fail(status: TransientStatus, diagnostics: tuple[str, ...],
          provenance: dict, stats: dict) -> TransientResult:
    return TransientResult(status=status, provenance=provenance,
                           stats=stats, diagnostics=diagnostics)


def _start_not_exact(circuit: Circuit, subs: dict, ground: str) -> set:
    """C-V / L-I refs whose t=0 aux values are NOT the t=0+ ones (D12 bis).

    A C without IC is open in the t=0 solve. If its terminals are joined by a
    loop of branches whose voltage is fixed at t=0 (V/E/H outputs, a nullator
    pair, a C WITH an IC, an L without IC as its 0 V short) its current at
    t=0+ is C dv/dt and generally non-zero, so the aux currents of the C-V
    substitutes in that loop are not i_C(0+): the solve gave its share to them.
    Mixing those currents with the probe's for the open C breaks KCL at t=0 and
    TR carries the error forever (e.g. an island joined to the rest only by
    capacitors keeps a wrong charge, a DC offset ∝ h). The dual: an L without
    IC (a 0 V short) in a cutset made only of current-defined branches (I/G/F,
    L WITH an IC) makes the terminal voltages of those L-I wrong. Those refs
    are returned so the probe sets them too (consistent to O(delta)). Ideal
    transformer and transmission-line legs are not modelled here.
    """
    def _uf():
        parent: dict[str, str] = {}

        def find(a: str) -> str:
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a: str, b: str) -> None:
            parent[find(a)] = find(b)
        return find, union

    out: set = set()
    # Capacitor loops: union over the voltage-fixed branches at t=0.
    find, union = _uf()
    for c in circuit.components:
        t, ref = c.type.upper(), c.ref.upper()
        kind = subs.get(ref, (None, None))[0]
        if t in ("V", "E", "H") or kind in ("C-V", "L-sh"):
            a, b = (c.pins["+"], c.pins["-"]) if t in ("V", "E", "H") else (c.pins["1"], c.pins["2"])
            union(a, b)
        elif t == "O":
            union(c.pins["+"], c.pins["-"])  # nullator: V(+) = V(-)
    tainted = {find(c.pins["1"]) for c in circuit.components
               if c.type.upper() == "C" and c.ref.upper() not in subs
               and find(c.pins["1"]) == find(c.pins["2"])}
    if tainted:
        out |= {ref for ref, (kind, _s) in subs.items() if kind == "C-V"
                and find(next(c.pins["1"] for c in circuit.components
                              if c.ref.upper() == ref)) in tainted}
    # Inductor cutsets: components joined by the non-current branches at t=0.
    find, union = _uf()
    current_like = []
    for c in circuit.components:
        t, ref = c.type.upper(), c.ref.upper()
        kind = subs.get(ref, (None, None))[0]
        if t in ("I", "G", "F") or kind in ("L-I", "L-sh"):
            current_like.append((c, kind))
            continue
        if t == "C" and kind is None:
            continue  # open at t=0
        if t == "O":
            union(c.pins["o"], ground)  # norator: free current into the output
            continue
        pins = list(c.pins.values())
        for q in pins[1:]:
            union(pins[0], q)
    pin = lambda c, k: c.pins[k]
    ends = {}
    for c, kind in current_like:
        a, b = (pin(c, "+"), pin(c, "-")) if c.type.upper() in ("I", "G", "F") else (pin(c, "1"), pin(c, "2"))
        ends[c.ref.upper()] = (find(a), find(b), kind)
    find2, union2 = _uf()
    for fa, fb, _k in ends.values():
        if fa != fb:
            union2(fa, fb)
    bad = {find2(fa) for fa, fb, k in ends.values() if k == "L-sh" and fa != fb}
    out |= {ref for ref, (fa, fb, k) in ends.items()
            if k == "L-I" and fa != fb and find2(fa) in bad}
    return out


def _factor_plu_decimal(mat: list[list[Decimal]], ctx):
    """Factorización PA = LU con pivoteo parcial en Decimal a la precisión de `ctx`.

    Devuelve ``(lu, perm)`` o ``None`` si algún pivote es nulo o casi nulo (en ese
    caso el llamador cae al camino general ``linsolve`` para el diagnóstico exacto).
    """
    n = len(mat)
    if n == 0:
        return None
    lu = [list(row) for row in mat]
    perm = list(range(n))
    zero = Decimal(0)
    tiny = Decimal("1e-40")
    for k in range(n):
        piv_row = k
        piv_abs = abs(lu[k][k])
        for i in range(k + 1, n):
            v = abs(lu[i][k])
            if v > piv_abs:
                piv_abs = v
                piv_row = i
        if piv_abs <= tiny:
            return None
        if piv_row != k:
            lu[k], lu[piv_row] = lu[piv_row], lu[k]
            perm[k], perm[piv_row] = perm[piv_row], perm[k]
        piv = lu[k][k]
        row_k = lu[k]
        for i in range(k + 1, n):
            row_i = lu[i]
            aik = row_i[k]
            if aik == zero:
                continue
            mult = ctx.divide(aik, piv)
            row_i[k] = mult
            for j in range(k + 1, n):
                rkj = row_k[j]
                if rkj != zero:
                    row_i[j] = ctx.subtract(row_i[j], ctx.multiply(mult, rkj))
    return lu, perm


def _solve_plu_decimal(plu, rhs: list[Decimal], ctx) -> tuple[Decimal, ...]:
    """Resuelve P·L·U·x = rhs en O(n²) en Decimal a la precisión de `ctx`."""
    lu, perm = plu
    n = len(lu)
    zero = Decimal(0)
    y = [rhs[p] for p in perm]
    for i in range(1, n):
        s = y[i]
        row_i = lu[i]
        for j in range(i):
            lij = row_i[j]
            if lij != zero and y[j] != zero:
                s = ctx.subtract(s, ctx.multiply(lij, y[j]))
        y[i] = s
    x = [zero] * n
    for i in range(n - 1, -1, -1):
        s = y[i]
        row_i = lu[i]
        for j in range(i + 1, n):
            uij = row_i[j]
            if uij != zero and x[j] != zero:
                s = ctx.subtract(s, ctx.multiply(uij, x[j]))
        x[i] = ctx.divide(s, row_i[i])
    return tuple(x)


def solve_transient(circuit: Circuit, config: TransientConfig,
                    observer=None, *, _probe: bool = False) -> TransientResult:
    """Time-domain transient analysis (F8-L) with implicit DAE integration.

    E0.3: an optional ``observer`` is told the facts of the real stepping
    loop, as immutable snapshots (tuples of Decimal/str/int/bool):
    ``transient_start`` once (method, order, LTE constant, unknown labels,
    x(0), dynamic states at t=0, step bounds), ``transient_reject`` for
    every rejected attempt (cause, t_n, h tried, retry h, LTE data when the
    cause is the LTE; retry h ``None`` = the attempt that stops the
    integrator) and ``transient_accept`` for every committed step
    (index of t_(n+1) in ``times``, t_n, h, t_(n+1), x_n, predictor,
    x_(n+1), Newton iterations, LTE per dynamic state, methods used, next h).
    ``newton`` rows are ``(k, α, ‖αΔx‖∞, ‖F_KCL‖, ‖F_aux‖, res_ok, step_ok,
    x_k, F(x_k), J(x_k), Δx, trials)`` (E0.4 appended the last five: the
    vectors and the Jacobian the inner Newton really used, and every
    backtracking trial ``(α, trial norm | None, accepted)``); the rejects
    also carry ``newton_failure = (reason | None, (k, x_k, F, J, Δx | None,
    trials) | None)`` for an inner Newton that stopped without converging.
    ``None`` (default) records nothing and keeps the solve byte-identical.
    """
    if not isinstance(config, TransientConfig):
        return TransientResult(
            status=TransientStatus.INVALID,
            diagnostics=("config must be a TransientConfig",))
    diagnostics: list[str] = [
        f"engine={ENGINE_VERSION}",
        f"method={config.method}",
        f"tstop={config.tstop} h_init={config.h_init} "
        f"h_min={config.h_min} h_max={config.h_max}",
        f"ltep: reltol={config.reltol} abstol={config.abstol}",
        f"newton: rtol={RTOL} atol={ATOL} stol={STOL} "
        f"max_iter={MAX_ITER} max_backtracking={MAX_BACKTRACK}",
    ]
    stats: dict = {"accepted": 0, "rejected": 0, "newton_total": 0,
                   "be_startup_steps": 0, "h_first": None, "h_last": None,
                   "method_counts": {}}

    # -- structural validation + dispatch ---------------------------------
    # H/F current control by dynamic branches is outside F8-L scope
    # (checked before the build so the verdict is INVALID, matching
    # the D/Q/M/J control-rejection precedent).
    try:
        by_ref = {c.ref.upper(): c for c in circuit.components}
        for c in circuit.components:
            if c.type.upper() in ("H", "F"):
                ctrl = str((c.parameters or {}).get("control_ref", "")
                           ).upper()
                target = by_ref.get(ctrl)
                if target is not None and \
                        target.type.upper() in ("C", "L"):
                    raise InvalidCircuitError(
                        f"{c.ref}: control_ref {ctrl!r} names a dynamic "
                        f"component — H/F control by C/L is not supported")
    except InvalidCircuitError as exc:
        return _fail(TransientStatus.INVALID, (str(exc),), {}, stats)
    try:
        problem = build_mna_problem(
            circuit, allow_diodes=True, allow_bjts=True, allow_mosfets=True,
            allow_jfets=True, allow_diode_variants=True, allow_transient=True)
    except UnsupportedElementError as exc:
        return _fail(TransientStatus.UNSUPPORTED, (str(exc),), {}, stats)
    except _INVALID_ERRORS as exc:
        return _fail(TransientStatus.INVALID, (str(exc),), {}, stats)

    # -- parameters: waves, ICs, device models ------------------------------
    try:
        waves: dict[str, dict | None] = {}
        for c in circuit.components:
            if c.type.upper() in ("V", "I"):
                waves[c.ref.upper()] = _validate_wave(c)
        ics: dict[str, Decimal] = {}
        for c in circuit.components:
            if c.type.upper() in ("C", "L"):
                ic = _extract_ic(c)
                if ic is not None:
                    ics[c.ref.upper()] = ic
        diodes = {c.ref.upper(): extract_diode_params(c)
                  for c in circuit.components
                  if c.type.upper() == "D" and
                  DIODE_KIND_KEY not in (c.parameters or {})}
        variants = {c.ref.upper(): extract_diode_variant_params(c)
                    for c in circuit.components
                    if c.type.upper() == "D" and
                    DIODE_KIND_KEY in (c.parameters or {})}
        bjts = {c.ref.upper(): extract_bjt_params(c)
                for c in circuit.components if c.type.upper() == "Q"}
        mosfets = {c.ref.upper(): extract_mosfet_params(c)
                   for c in circuit.components if c.type.upper() == "M"}
        jfets = {c.ref.upper(): extract_jfet_params(c)
                 for c in circuit.components if c.type.upper() == "J"}
    except InvalidCircuitError as exc:
        return _fail(TransientStatus.INVALID, (str(exc),), {}, stats)

    struct = _canonical_structure(circuit, config, ics, waves)
    topology_digest = _digest_for(struct)

    def _prov(status: TransientStatus, steps: int) -> dict:
        return {
            "engine": ENGINE_VERSION,
            "method": config.method,
            "tolerances": {"reltol": str(config.reltol),
                           "abstol": str(config.abstol)},
            "newton": {"rtol": str(RTOL), "atol": str(ATOL),
                       "stol": str(STOL), "max_iter": MAX_ITER},
            "tstop": str(config.tstop),
            "h_bounds": {"h_init": str(config.h_init),
                         "h_min": str(config.h_min),
                         "h_max": str(config.h_max)},
            "steps_accepted": steps,
            "final_status": status.value,
            "topology_digest": topology_digest,
        }

    system = _TransientSystem(problem, diodes, variants, bjts, mosfets,
                              jfets, waves, config.t_origin)
    ctx = system.ctx
    n = system.n

    # -- t=0 initial state via DC-equivalent substitution --------------------
    # C with IC -> V source (IC); C without -> open (removed).
    # L with IC -> I source (IC); L without -> short (0 V source).
    init = Circuit(f"{circuit.name}_t0")
    take_v = [9000]
    subs: dict[str, tuple[str, str]] = {}  # orig ref -> (kind, sub ref)

    def _fresh(prefix: str) -> str:
        while True:
            take_v[0] += 1
            cand = f"{prefix}{take_v[0]}"
            if cand not in {c.ref.upper() for c in circuit.components}:
                return cand

    for c in circuit.components:
        t = c.type.upper()
        if t == "C" and c.ref.upper() not in ics:
            continue  # open circuit at DC
        if t == "C":
            sub = _fresh("V")
            subs[c.ref.upper()] = ("C-V", sub)
            init.add(Component(sub, "V", Quantity(ics[c.ref.upper()], _VOLT),
                               {"+": c.pins["1"], "-": c.pins["2"]}))
        elif t == "L" and c.ref.upper() not in ics:
            sub = _fresh("V")
            subs[c.ref.upper()] = ("L-sh", sub)
            init.add(Component(sub, "V", Quantity(Decimal(0), _VOLT),
                               {"+": c.pins["1"], "-": c.pins["2"]}))
        elif t == "L":
            sub = _fresh("I")
            subs[c.ref.upper()] = ("L-I", sub)
            # Orientation: the inductor branch current is defined 1->2,
            # so the substitute source must draw IL from pin "1"
            # (MNA I-sources deliver into "+"): "+" = pins["2"].
            init.add(Component(sub, "I", Quantity(ics[c.ref.upper()], _AMP),
                               {"+": c.pins["2"], "-": c.pins["1"]}))
        elif t in ("V", "I") and waves.get(c.ref.upper()) is not None:
            # t=0 state uses the waveform value at t=0, not the DC level.
            unit = _VOLT if t == "V" else _AMP
            s0 = _wave_value(waves[c.ref.upper()], c.value.to_base(),
                             config.t_origin, ctx)
            init.add(Component(c.ref, t, Quantity(s0, unit),
                               dict(c.pins),
                               parameters={k: v for k, v in
                                           (c.parameters or {}).items()
                                           if k != "wave"}))
        else:
            init.add(c)
    # C in a loop with sources (or L in a cutset with current sources)
    # leaves some t=0 values undetermined by the DC-substitute circuit; the
    # solve then returns one of many solutions, tagged, and the BE probe
    # below fixes them (they are values at t=0+, set by the derivatives).
    dc0 = solve_nonlinear_dc(init, allow_nonunique=True)
    if dc0.status != NonlinearStatus.CONVERGED:
        # CI-6 (2026-11-12): e.g. an inductor current forced through a diode
        # (a switch that opens in a buck) sends Newton from zero to an
        # exp overflow; retry once with pnjlim junction limiting. A start
        # that already converged is untouched (same iteration as before).
        retry = solve_nonlinear_dc(init, allow_nonunique=True, limit_junctions=True)
        if retry.status == NonlinearStatus.CONVERGED:
            dc0 = retry
            diagnostics.append("t=0 initial DC solve: converged with pnjlim limiting")
    nonunique = any(NON_UNIQUE_TAG in d for d in dc0.diagnostics)
    if dc0.status != NonlinearStatus.CONVERGED:
        return _fail(
            TransientStatus.INVALID,
            tuple(diagnostics) + tuple(dc0.diagnostics) + (
                f"t=0 initial DC solve failed ({dc0.status.value}): "
                f"inconsistent initial conditions",),
            _prov(TransientStatus.INVALID, 0), stats)

    node0: dict[str, Decimal] = {problem.ground: Decimal(0)}
    for nv in dc0.node_voltages:
        node0[nv.node] = nv.voltage.to_base()
    aux0: dict[str, Decimal] = {}
    for bc in dc0.branch_currents:
        aux0[bc.ref.upper()] = bc.current.to_base()

    def _node(net: str) -> Decimal:
        return node0.get(net, Decimal(0))

    # Dynamic states at t=0.
    dyn_c: dict[str, list[tuple[Decimal, Decimal]]] = {}
    dyn_l: dict[str, list[tuple[Decimal, Decimal]]] = {}
    for c in system.cap_list:
        ref = c.ref.upper()
        v_c = ctx.subtract(_node(c.pins["1"]), _node(c.pins["2"]))
        kind, sub = subs.get(ref, (None, None))
        i_c = aux0.get(sub, Decimal(0)) if kind == "C-V" else Decimal(0)
        # NOTE: the V-substitute aux current is defined +->- through the
        # source, i.e. 1->2 through the capacitor terminals. Same for L.
        dyn_c[ref] = [(v_c, i_c)]
    for c in system.ind_list:
        ref = c.ref.upper()
        kind, sub = subs.get(ref, (None, None))
        if kind == "L-I":
            i_l = ics[ref]
            v_l = ctx.subtract(_node(c.pins["1"]), _node(c.pins["2"]))
        else:
            i_l = aux0.get(sub, Decimal(0))
            v_l = Decimal(0)
        dyn_l[ref] = [(i_l, v_l)]

    # Junction-charge history at t=0: charges of the t=0 state, currents 0
    # (the DC state is steady); slots (Qbe, Qbc, Ibe, Ibc, VF, VR, Cbe, Cbc).
    dyn_q: dict[str, list[tuple[Decimal, ...]]] = {}
    for ref, bp in system.charge_models.items():
        pins = system.by_ref[ref].pins
        vc0 = _node(pins["C"])
        vb0 = _node(pins["B"])
        ve0 = _node(pins["E"])
        ch0 = bjt_charges(vc0, vb0, ve0, bp, ctx)
        if ch0 is None:
            return _fail(
                TransientStatus.INVALID,
                tuple(diagnostics) + (
                    f"{ref}: junction charges non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        (qbe0, qbc0), (cbe0, cbc0, _x_0) = ch0
        if bp.polarity == "NPN":
            vf0, vr0 = ctx.subtract(vb0, ve0), ctx.subtract(vb0, vc0)
        else:
            vf0, vr0 = ctx.subtract(ve0, vb0), ctx.subtract(vc0, vb0)
        dyn_q[ref] = [(qbe0, qbc0, Decimal(0), Decimal(0), vf0, vr0, cbe0, cbc0)]
    # diode charge history at t=0: (Q, I, VD, C), currents 0 (steady DC)
    dyn_qd: dict[str, list[tuple[Decimal, ...]]] = {}
    for ref, dp in system.diode_charge_models.items():
        vd0 = ctx.subtract(_node(system.by_ref[ref].pins["A"]),
                           _node(system.by_ref[ref].pins["K"]))
        chd0 = diode_charges(vd0, dp, ctx)
        if chd0 is None:
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: diode charge non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        dyn_qd[ref] = [(chd0[0], Decimal(0), vd0, chd0[1])]
    for ref, vp in system.variant_charge_models.items():
        vd0 = ctx.subtract(_node(system.by_ref[ref].pins["A"]),
                           _node(system.by_ref[ref].pins["K"]))
        chd0 = variant_charges(vd0, vp, ctx)
        if chd0 is None:
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: diode charge non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        dyn_qd[ref] = [(chd0[0], Decimal(0), vd0, chd0[1])]

    # MOS2 charge history at t=0: Meyer charges seeded as in TRANOP
    # ((2*C+ov)*V, currents 0); slots (Q0..Q4, I0..I4, V0..V4, C0..C4)
    dyn_qm: dict[str, list[tuple[Decimal, ...]]] = {}
    for ref, mp in system.mos_charge_models.items():
        pins = system.by_ref[ref].pins
        _st0 = system._mos_charge_state(
            mp, _node(pins["D"]), _node(pins["G"]), _node(pins["S"]),
            _node(pins["B"]), None, ctx)
        if _st0 is None:
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: MOS charges non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        (_qs0, _sums0, _cm0, _vs0) = _st0
        dyn_qm[ref] = [(*_qs0, Decimal(0), Decimal(0), Decimal(0),
                        Decimal(0), Decimal(0), *_vs0, *_cm0,
                        _sums0[3], _sums0[4])]

    dyn_qj: dict[str, list[tuple[Decimal, ...]]] = {}
    for ref, jp in system.jfet_charge_models.items():
        pins = system.by_ref[ref].pins
        _vd0 = _node(pins["D"])
        _vg0 = _node(pins["G"])
        _vs0 = _node(pins["S"])
        _chj0 = jfet_charges(_vd0, _vg0, _vs0, jp, ctx)
        if _chj0 is None:
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: JFET charges non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        (_qgs0, _qgd0), (_cgs0, _cgd0) = _chj0
        _sj = Decimal(1) if jp.polarity == "NCHAN" else Decimal(-1)
        dyn_qj[ref] = [(_qgs0, _qgd0, Decimal(0), Decimal(0),
                        ctx.multiply(_sj, ctx.subtract(_vg0, _vs0)),
                        ctx.multiply(_sj, ctx.subtract(_vg0, _vd0)),
                        _cgs0, _cgd0)]

    # PTF (Weil) history at t=0: S1 = S2 = IF/qb en el estado inicial
    dyn_qp: dict[str, list[Decimal]] = {}
    for ref, bp in system.ptf_models.items():
        from academic_core.domain.circuits.mna.bjt import _inverse_qb as _iqb0
        _pins0 = system.by_ref[ref].pins
        _vc0 = _node(_pins0["C"])
        _vb0 = _node(_pins0["B"])
        _ve0 = _node(_pins0["E"])
        _if0, _ir0 = bjt_injection_currents(_vc0, _vb0, _ve0, bp, ctx)
        _gf0, _gr0 = bjt_conductances(_vc0, _vb0, _ve0, bp, ctx)
        if not all(v.is_finite() for v in (_if0, _ir0, _gf0, _gr0)):
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: PTF state non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        try:
            _vf0, _vr0 = _junction_voltages(_vc0, _vb0, _ve0, bp, ctx)
            _w0 = _iqb0(_vf0, _vr0, _if0, _ir0, _gf0, _gr0, bp, ctx)[0]
        except Exception:
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                f"{ref}: PTF state non-finite at t=0",),
                _prov(TransientStatus.INVALID, 0), stats)
        _s0 = ctx.multiply(_if0, _w0)
        dyn_qp[ref] = [_s0, _s0]

    _x_previa = None
    if config.cargas_previas:
        _cp = config.cargas_previas
        for ref, hist_q in (_cp.get("dyn_q") or {}).items():
            if ref in dyn_q:
                dyn_q[ref] = [tuple(h) for h in hist_q]
        for ref, hist_qd in (_cp.get("dyn_qd") or {}).items():
            if ref in dyn_qd:
                dyn_qd[ref] = [tuple(h) for h in hist_qd]
        for ref, hist_qm in (_cp.get("dyn_qm") or {}).items():
            if ref in dyn_qm:
                dyn_qm[ref] = [tuple(h) for h in hist_qm]
        for ref, hist_qj in (_cp.get("dyn_qj") or {}).items():
            if ref in dyn_qj:
                dyn_qj[ref] = [tuple(h) for h in hist_qj]
        for ref, hist_qp in (_cp.get("dyn_qp") or {}).items():
            if ref in dyn_qp:
                dyn_qp[ref] = [h for h in hist_qp]
        if _cp.get("x") is not None and len(_cp["x"]) == n:
            _x_previa = list(_cp["x"])

    # Full unknown vector at t=0 (aux values seed Newton only).
    x0 = [Decimal(0)] * n
    for net, i in problem.node_index.items():
        x0[i] = _node(net)
    for ref, i in problem.vsource_index.items():
        base = ref.split(":")[0].upper()
        if base in aux0:
            # V/E/H/O aux (+ T legs): defined +->- like the scratch solve.
            x0[i] = aux0[base] if ":" not in ref else aux0.get(ref.upper(),
                                                               Decimal(0))
    for c in system.ind_list:
        ref = c.ref.upper()
        x0[system.lk_index[ref]] = dyn_l[ref][0][0]

    if _x_previa is not None:
        # quiebro real con cargas: las tensiones iniciales son las del final
        # del trozo anterior (continuas), no las del OP del trozo nuevo --
        # si no, la primera corriente de carga ve un salto ficticio en vd
        x0 = list(_x_previa)

    # TR carries i_C / v_L from step to step and never damps an error in
    # them. The t=0 solve gives i_C = 0 for a C without IC and the DC
    # current of the substitute source otherwise, which is wrong when the
    # source drives C directly (C in a loop with V sources / virtual
    # grounds): i_C(0+) = C dv/dt there. A BE probe of length
    # delta = h_init * 1e-6, not committed, gives i_C = C dv_C/dt and
    # v_L = L di_L/dt at t = delta/2 (error O(delta)). If the probe does
    # not complete, the first TR step falls back to BE.
    #
    # D12 (CI-6, 2026-11-12): a C WITH an IC is a V source in the t=0 solve
    # and an L WITH an IC an I source, so (when that solve is unique) its
    # aux current is exactly i_C(0+) and its terminal voltage exactly
    # v_L(0+): those are consistent and are kept. Before, the probe also
    # overwrote them, putting O(delta * dV/dt) into v_L(0) with a sloped
    # source at t = 0, which TR then carried. The probe now only fixes the
    # C/L without an IC (or every one when the t=0 state is not unique).
    tr_be_start = False
    exactos = set() if nonunique else {
        ref for ref, (kind, _sub) in subs.items() if kind in ("C-V", "L-I")
    } - _start_not_exact(circuit, subs, problem.ground)
    tr_probe = config.method == "TR" and any(
        c.ref.upper() not in exactos for c in (*system.cap_list, *system.ind_list))
    cont = config.continuation
    if cont is not None:
        # continuation: the state at t=0 and the integrator history are those at
        # the end of the previous run (no BE probe, no BE start, no new t=0 state)
        if len(cont.x) != n or set(cont.dyn_c) != set(dyn_c) or set(cont.dyn_l) != set(dyn_l):
            return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                "transient continuation does not match this circuit's unknowns",),
                _prov(TransientStatus.INVALID, 0), stats)
        x0 = list(cont.x)
        dyn_c = {k: list(v) for k, v in cont.dyn_c.items()}
        dyn_l = {k: list(v) for k, v in cont.dyn_l.items()}
        if system.charge_models:
            if cont.dyn_q and set(cont.dyn_q) == set(dyn_q):
                dyn_q = {k: list(v) for k, v in cont.dyn_q.items()}
            else:
                # continuation from a run without charge history (or none
                # recorded): seed the charges from the continued voltages
                def _cx(net):
                    i = problem.node_index.get(net)
                    return Decimal(0) if i is None else cont.x[i]
                for ref, bp in system.charge_models.items():
                    pins = system.by_ref[ref].pins
                    vc_c, vb_c, ve_c = _cx(pins["C"]), _cx(pins["B"]), _cx(pins["E"])
                    ch_c = bjt_charges(vc_c, vb_c, ve_c, bp, ctx)
                    if ch_c is None:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: junction charges non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    (qbe_c, qbc_c), (cbe_c, cbc_c, _x_c) = ch_c
                    if bp.polarity == "NPN":
                        vf_c, vr_c = (ctx.subtract(vb_c, ve_c),
                                      ctx.subtract(vb_c, vc_c))
                    else:
                        vf_c, vr_c = (ctx.subtract(ve_c, vb_c),
                                      ctx.subtract(vc_c, vb_c))
                    dyn_q[ref] = [(qbe_c, qbc_c, Decimal(0), Decimal(0),
                                   vf_c, vr_c, cbe_c, cbc_c)]
        if system.diode_charge_models or system.variant_charge_models:
            if cont.dyn_qd and set(cont.dyn_qd) == set(dyn_qd):
                dyn_qd = {k: list(v) for k, v in cont.dyn_qd.items()}
            else:
                def _cxd(net):
                    i = problem.node_index.get(net)
                    return Decimal(0) if i is None else cont.x[i]
                for ref, dp in system.diode_charge_models.items():
                    pins_d = system.by_ref[ref].pins
                    vd_c = ctx.subtract(_cxd(pins_d["A"]), _cxd(pins_d["K"]))
                    ch_c = diode_charges(vd_c, dp, ctx)
                    if ch_c is None:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: diode charge non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    dyn_qd[ref] = [(ch_c[0], Decimal(0), vd_c, ch_c[1])]
                for ref, vp in system.variant_charge_models.items():
                    pins_d = system.by_ref[ref].pins
                    vd_c = ctx.subtract(_cxd(pins_d["A"]), _cxd(pins_d["K"]))
                    ch_c = variant_charges(vd_c, vp, ctx)
                    if ch_c is None:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: diode charge non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    dyn_qd[ref] = [(ch_c[0], Decimal(0), vd_c, ch_c[1])]
        if system.mos_charge_models:
            if cont.dyn_qm and set(cont.dyn_qm) == set(dyn_qm):
                dyn_qm = {k: list(v) for k, v in cont.dyn_qm.items()}
            else:
                def _cxm(net):
                    i = problem.node_index.get(net)
                    return Decimal(0) if i is None else cont.x[i]
                for ref, mp in system.mos_charge_models.items():
                    pins = system.by_ref[ref].pins
                    _stc = system._mos_charge_state(
                        mp, _cxm(pins["D"]), _cxm(pins["G"]), _cxm(pins["S"]),
                        _cxm(pins["B"]), None, ctx)
                    if _stc is None:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: MOS charges non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    (_qsc, _sumsc, _cmc, _vsc) = _stc
                    dyn_qm[ref] = [(*_qsc, Decimal(0), Decimal(0), Decimal(0),
                                    Decimal(0), Decimal(0), *_vsc, *_cmc,
                                    _sumsc[3], _sumsc[4])]
        if system.jfet_charge_models:
            if cont.dyn_qj and set(cont.dyn_qj) == set(dyn_qj):
                dyn_qj = {k: list(v) for k, v in cont.dyn_qj.items()}
            else:
                def _cxj(net):
                    i = problem.node_index.get(net)
                    return Decimal(0) if i is None else cont.x[i]
                for ref, jp in system.jfet_charge_models.items():
                    pins = system.by_ref[ref].pins
                    _vd_c = _cxj(pins["D"])
                    _vg_c = _cxj(pins["G"])
                    _vs_c = _cxj(pins["S"])
                    _chjc = jfet_charges(_vd_c, _vg_c, _vs_c, jp, ctx)
                    if _chjc is None:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: JFET charges non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    (_qgs_c, _qgd_c), (_cgs_c, _cgd_c) = _chjc
                    _sj_c = Decimal(1) if jp.polarity == "NCHAN" else Decimal(-1)
                    dyn_qj[ref] = [(_qgs_c, _qgd_c, Decimal(0), Decimal(0),
                                    ctx.multiply(_sj_c, ctx.subtract(_vg_c, _vs_c)),
                                    ctx.multiply(_sj_c, ctx.subtract(_vg_c, _vd_c)),
                                    _cgs_c, _cgd_c)]
        if system.ptf_models:
            if cont.dyn_qp and set(cont.dyn_qp) == set(dyn_qp):
                dyn_qp = {k: list(v) for k, v in cont.dyn_qp.items()}
            # si no hay historia guardada se conserva la siembra en x0 del
            # tramo nuevo (el driver ya la calculo en las tensiones de
            # continuacion via x0 mas abajo solo si no hay cont: aqui se
            # siembra directamente en cont.x)
            else:
                from academic_core.domain.circuits.mna.bjt import _inverse_qb as _iqb1
                def _cxp(net):
                    i = problem.node_index.get(net)
                    return Decimal(0) if i is None else cont.x[i]
                for ref, bp in system.ptf_models.items():
                    pins = system.by_ref[ref].pins
                    _vc1 = _cxp(pins["C"])
                    _vb1 = _cxp(pins["B"])
                    _ve1 = _cxp(pins["E"])
                    _if1, _ir1 = bjt_injection_currents(_vc1, _vb1, _ve1, bp, ctx)
                    _gf1, _gr1 = bjt_conductances(_vc1, _vb1, _ve1, bp, ctx)
                    if not all(v.is_finite() for v in (_if1, _ir1, _gf1, _gr1)):
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: PTF state non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    try:
                        _vf1, _vr1 = _junction_voltages(_vc1, _vb1, _ve1, bp, ctx)
                        _w1 = _iqb1(_vf1, _vr1, _if1, _ir1, _gf1, _gr1, bp, ctx)[0]
                    except Exception:
                        return _fail(TransientStatus.INVALID, tuple(diagnostics) + (
                            f"{ref}: PTF state non-finite at continuation",),
                            _prov(TransientStatus.INVALID, 0), stats)
                    _s1c = ctx.multiply(_if1, _w1)
                    dyn_qp[ref] = [_s1c, _s1c]
        diagnostics.append("continues the integrator history of the previous run")
    elif not _probe and (tr_probe or nonunique):
        delta = ctx.multiply(config.h_init, Decimal("1E-6"))
        probe = solve_transient(circuit, TransientConfig(
            "BE", delta, delta, delta, delta, config.reltol,
            config.abstol, False, config.t_origin), _probe=True)
        if probe.status == TransientStatus.COMPLETED and nonunique:
            # t=0 node values := the probe's at t=delta (error O(delta))
            for net, i in problem.node_index.items():
                x0[i] = probe.node_trajectories[net][-1]
            diagnostics.append(
                f"t=0 state not unique: node values taken from a BE probe "
                f"at t={delta} s")
        if probe.status == TransientStatus.COMPLETED and tr_probe:
            def _probe_v(net: str) -> Decimal:
                if net == problem.ground:
                    return Decimal(0)
                return probe.node_trajectories[net][-1]
            for c in system.cap_list:
                ref = c.ref.upper()
                if ref in exactos:
                    continue
                v_d = ctx.subtract(_probe_v(c.pins["1"]), _probe_v(c.pins["2"]))
                v_0 = dyn_c[ref][0][0]
                dyn_c[ref][0] = (v_0, ctx.divide(ctx.multiply(
                    system.cap_value[ref], ctx.subtract(v_d, v_0)), delta))
            for c in system.ind_list:
                ref = c.ref.upper()
                if ref in exactos:
                    continue
                i_d = probe.inductor_currents[ref][-1]
                i_0 = dyn_l[ref][0][0]
                dyn_l[ref][0] = (i_0, ctx.divide(ctx.multiply(
                    system.ind_value[ref], ctx.subtract(i_d, i_0)), delta))
            diagnostics.append(
                f"TR start: i_C/v_L at t=0 from a BE probe of {delta} s"
                + (f" (exact from the t=0 solve: {sorted(exactos)})" if exactos else ""))
        elif probe.status != TransientStatus.COMPLETED and nonunique:
            return _fail(
                TransientStatus.INVALID,
                tuple(diagnostics) + tuple(dc0.diagnostics) + (
                    f"t=0 state not unique and the BE probe did not complete "
                    f"({probe.status.value}): t=0 values undetermined",),
                _prov(TransientStatus.INVALID, 0), stats)
        elif probe.status != TransientStatus.COMPLETED:
            tr_be_start = True
            diagnostics.append(
                f"TR start: BE probe {probe.status.value}; first step BE")

    t_hist: list[Decimal] = [Decimal(0)]
    x_hist: list[tuple[Decimal, ...]] = [tuple(x0)]
    # with a continuation the previous step sizes seed BDF2 and the predictors
    h_hist: list[Decimal] = list(cont.h_hist) if cont is not None else []
    x_prev_cont = cont.x_prev if cont is not None else None
    if cont is not None and config.reiniciar_orden:
        h_hist = []
        x_prev_cont = None
    if observer is not None:
        from academic_core.domain.circuits.mna.problem import unknown_labels
        observer.transient_start(
            config.method, _METHOD_ORDER[config.method], _LTE_C[config.method],
            bool(config.adaptive), unknown_labels(problem), tuple(x0),
            tuple((ref, "C", v[0][0], v[0][1]) for ref, v in sorted(dyn_c.items()))
            + tuple((ref, "L", v[0][0], v[0][1]) for ref, v in sorted(dyn_l.items())),
            config.tstop, config.h_init, config.h_min, config.h_max,
            config.reltol, config.abstol)

    # -- main stepping loop ---------------------------------------------------
    h = config.h_init
    fixed = not config.adaptive
    first = True
    total_reject = 0

    def _predict(xn, xnm, hn, hpm1, ctx):
        if xnm is None or hpm1 is None or hpm1 == 0:
            return xn
        f = ctx.divide(hn, hpm1)
        return tuple(ctx.add(a, ctx.multiply(ctx.subtract(a, b), f))
                     for a, b in zip(xn, xnm))

    def _fetlim_alpha(x, dx, ctx):
        """Limitacion estilo DEVfetlim (ngspice) para los MOS con cargas:
        acota el paso de Newton en VGS/VGD cuando cruza `von` con |dv| > 2Vt,
        como el `_factor_pnjlim` del motor rapido. Devuelve alpha en (0, 1]."""


        alpha = Decimal(1)
        for ref, mp in system.mos_charge_models.items():
            pins = system.by_ref[ref].pins

            def _xv(xx, net):
                i = problem.node_index.get(net)
                return Decimal(0) if i is None else xx[i]

            vd_, vg_, vs_, vb_ = (_xv(x, pins["D"]), _xv(x, pins["G"]),
                                  _xv(x, pins["S"]), _xv(x, pins["B"]))
            von = mos2_von(vd_, vg_, vs_, vb_, mp, ctx)
            if von is None:
                continue
            s = Decimal(1) if mp.polarity == "NMOS" else Decimal(-1)
            # signo de dx en la misma orientacion que x
            def _xd(net):
                i = problem.node_index.get(net)
                return Decimal(0) if i is None else dx[i]

            for n_hi, n_lo in ((pins["G"], pins["S"]), (pins["G"], pins["D"])):
                vold = ctx.multiply(s, ctx.subtract(_xv(x, n_hi), _xv(x, n_lo)))
                dv = ctx.multiply(s, ctx.subtract(_xd(n_hi), _xd(n_lo)))
                if dv <= 0:
                    continue
                vnew = ctx.add(vold, dv)
                vt = mp.Vtsub
                if vnew > von and ctx.copy_abs(dv) > 2 * vt:
                    if vold > 0:
                        arg = ctx.add(Decimal(1), ctx.divide(dv, vt))
                        vlim = ctx.add(vold, ctx.multiply(
                            vt, ctx.ln(arg))) if arg > 0 else von
                    else:
                        vlim = ctx.multiply(vt, ctx.ln(ctx.divide(vnew, vt))) \
                            if vnew > 0 else von
                    if vlim < vnew:
                        cand = ctx.divide(ctx.subtract(vlim, vold), dv)
                        if cand < 0:
                            cand = Decimal(0)
                        if cand < alpha:
                            alpha = cand
        return alpha

    def _y_predict(dyn: dict[str, list], ref: str, slot: int,
                   hn: Decimal, h1: Decimal | None, h2: Decimal | None,
                   ctx, quadratic: bool,
                   deriv: Decimal | None) -> Decimal:
        """Divided-difference extrapolation of a dynamic state.

        Quadratic (second divided difference) when three history points
        exist and ``quadratic`` is set (TR/BDF2 predictor); linear
        extrapolation with two points; explicit-Euler step
        (``y0 + h*dy0``, second-order accurate) with a single point and a
        known derivative; zero-order hold only as a last resort. The
        single-point case matters: a zero-order predictor would measure
        the solution increment instead of the error and pin the
        controller below ``h_min`` on any tight tolerance.
        """
        seq = dyn.get(ref.upper(), ())
        if not seq:
            return Decimal(0)
        if quadratic and len(seq) >= 3 and h1 is not None and h1 > 0 and \
                h2 is not None and h2 > 0:
            y0, y1, y2 = seq[0][slot], seq[1][slot], seq[2][slot]
            d1 = ctx.divide(ctx.subtract(y0, y1), h1)
            d2 = ctx.divide(
                ctx.subtract(ctx.divide(ctx.subtract(y1, y2), h2), d1),
                ctx.add(h1, h2))
            hph1 = ctx.add(hn, h1)
            return ctx.add(ctx.add(y0, ctx.multiply(d1, hn)),
                           ctx.multiply(ctx.multiply(d2, hn), hph1))
        if len(seq) >= 2 and h1 is not None and h1 > 0:
            f = ctx.divide(hn, h1)
            a, b = seq[0][slot], seq[1][slot]
            return ctx.add(a, ctx.multiply(ctx.subtract(a, b), f))
        if deriv is not None:
            return ctx.add(seq[0][slot], ctx.multiply(deriv, hn))
        return seq[0][slot]

    def _ltep(y_new: Decimal, y_pred: Decimal, y_old: Decimal,
              c_m: Decimal, ctx):
        # Context-explicit throughout (no ambient-context abs()/ops on
        # working-precision values).
        try:
            lte = ctx.divide(ctx.subtract(y_new, y_pred).copy_abs(), c_m)
            scale = ctx.add(
                config.abstol,
                ctx.multiply(config.reltol,
                             max(y_new.copy_abs(), y_old.copy_abs())))
            if scale == 0:
                return None if lte != 0 else Decimal(0)
            return ctx.divide(lte, scale)
        except (Overflow, InvalidOperation):
            return None

    def _new_h(h: Decimal, e: Decimal, p: int, ctx,
               upper: bool) -> Decimal | None:
        try:
            if e <= 0:
                factor = _GROW_MAX
            else:
                inv = ctx.divide(Decimal(1), Decimal(p + 1))
                factor = ctx.multiply(
                    _KAPPA, ctx.exp(ctx.multiply(e.ln(ctx), ctx.minus(inv))))
            factor = min(_GROW_MAX, max(_SHRINK_MIN, factor))
            cand = ctx.multiply(h, factor)
            if upper:
                return min(config.h_max, cand)
            return cand
        except (Overflow, InvalidOperation, ValueError):
            return None

    incognitas = max(1, len(x_hist[-1]))
    _is_linear = not (system.diode_list or system.variant_list or system.bjt_list
                      or system.mos_list or system.jfet_list)
    _lu_cache: dict = {}
    while t_hist[-1] < config.tstop:
        if len(t_hist) - 1 >= MAX_TRANSIENT_STEPS:
            return _fail(TransientStatus.MAX_STEPS,
                         tuple(diagnostics) + (
                             f"step budget exhausted ({MAX_TRANSIENT_STEPS})",),
                         _prov(TransientStatus.MAX_STEPS, len(t_hist) - 1),
                         stats)
        if (len(t_hist) + 1) * incognitas > MAX_TRANSIENT_SAMPLES:   # with the step to come
            return _fail(TransientStatus.MAX_STEPS,
                         tuple(diagnostics) + (
                             f"memory budget exhausted: {len(t_hist) - 1} steps × "
                             f"{incognitas} unknowns exceed {MAX_TRANSIENT_SAMPLES} samples; "
                             "shorten tstop, enlarge the step or simulate a smaller circuit",),
                         _prov(TransientStatus.MAX_STEPS, len(t_hist) - 1),
                         stats)
        t_n = t_hist[-1]
        remaining = ctx.subtract(config.tstop, t_n)
        if h < remaining <= ctx.add(h, ctx.multiply(h, _SLIVER)):
            h = remaining
        final_step = remaining <= h
        if remaining < h:
            h = remaining
        x_n = x_hist[-1]
        x_nm = x_hist[-2] if len(x_hist) >= 2 else x_prev_cont
        hpm = h_hist[-1] if h_hist else None

        # Companion coefficients for this attempt.
        try:
            step_method = "BE" if tr_be_start and not h_hist \
                else config.method
            cap_c, ind_c, used, chg_c, chg_d_c, chg_m_c, chg_j_c, chg_p_c = system._comps(
                h, step_method, hpm, dyn_c, dyn_l, ctx, dyn_q, dyn_qd, dyn_qm,
                dyn_qj, dyn_qp)
        except (Overflow, InvalidOperation):
            return _fail(TransientStatus.DIVERGED,
                         tuple(diagnostics) + (
                             "companion evaluation non-finite",),
                         _prov(TransientStatus.DIVERGED, len(t_hist) - 1),
                         stats)
        comps = (cap_c, ind_c, chg_c, chg_d_c, chg_m_c, chg_j_c, chg_p_c)
        if "BE" in used:
            pass  # startup/method fallback recorded below
        t_next = ctx.add(t_n, h)

        # Newton solve at t_{n+1} from an extrapolated guess.
        x = _predict(x_n, x_nm, h, hpm, ctx)
        predictor = x
        f_cur = system.residual(x, t_next, comps, ctx)
        if f_cur is None:
            f_cur = system.residual(x_n, t_next, comps, ctx)
            x = x_n
            if f_cur is None:
                h_tried = h
                if fixed:
                    return _fail(
                        TransientStatus.DIVERGED,
                        tuple(diagnostics) + (
                            "initial residual non-finite at "
                            f"t={t_next} (fixed-step mode)",),
                        _prov(TransientStatus.DIVERGED, len(t_hist) - 1),
                        stats)
                h = ctx.divide(h, Decimal(2))
                if h < config.h_min:
                    return _fail(
                        TransientStatus.TIMESTEP_TOO_SMALL,
                        tuple(diagnostics) + (
                            "initial residual non-finite at "
                            f"t={t_next}",),
                        _prov(TransientStatus.TIMESTEP_TOO_SMALL,
                              len(t_hist) - 1), stats)
                total_reject += 1
                stats["rejected"] += 1
                if observer is not None:
                    observer.transient_reject("residual_nonfinite", t_n, h_tried, t_next, h,
                                              None, (), 0)
                continue
        k0, a0n = system.block_norms(f_cur)
        scale = system.scale_of(x)
        it = 0
        final_f = f_cur
        final_pair = (k0, a0n)
        # At least one Newton step, so the step test (volts) always runs:
        # the residual test alone is in amperes with a volt-scaled bound,
        # and at a node with a large companion conductance it let an
        # unconverged predictor through (error that accumulates in TR).
        newton_ok = False
        singular = False
        newton_log: list | None = [] if observer is not None else None
        # E0.4 (observer only): why the inner Newton stopped without converging.
        newton_failure: str | None = None
        failed_iteration: tuple | None = None
        while not newton_ok and it < MAX_ITER:
            dx = None
            jac = None
            if _is_linear:
                _lu_key = (h, step_method, hpm if step_method == "BDF2" else None)
                cached_lu = _lu_cache.get(_lu_key)
                if cached_lu is None:
                    jac = system.jacobian(x, comps, ctx)
                    if jac is None:
                        newton_failure = "Jacobian evaluation non-finite"
                        break
                    plu = _factor_plu_decimal(jac, ctx)
                    if plu is not None:
                        cached_lu = (jac, plu)
                        if len(_lu_cache) >= 32:
                            _lu_cache.clear()
                        _lu_cache[_lu_key] = cached_lu
                if cached_lu is not None:
                    jac, plu = cached_lu
                    try:
                        dx = _solve_plu_decimal(plu, [ctx.minus(v) for v in final_f], ctx)
                    except (Overflow, InvalidOperation):
                        dx = None
            if dx is None:
                if jac is None:
                    jac = system.jacobian(x, comps, ctx)
                    if jac is None:
                        newton_failure = "Jacobian evaluation non-finite"
                        break
                plu = _factor_plu_decimal(jac, ctx)
                if plu is not None:
                    try:
                        dx = _solve_plu_decimal(plu, [ctx.minus(v) for v in final_f], ctx)
                    except (Overflow, InvalidOperation):
                        dx = None
            if dx is None:
                try:
                    lin = linsolve(
                        ComplexLinearProblem.from_sequences(
                            jac, [ctx.minus(v) for v in final_f]),
                        NumericMode.HIGH_PRECISION,
                        compute_digest=False)
                except Exception:
                    newton_failure = "linear-solve entry refused"
                    break
                if lin.status in (LinearStatus.SINGULAR,
                                  LinearStatus.INCONSISTENT):
                    singular = True
                    newton_failure = f"Jacobian {lin.status.value}"
                    if newton_log is not None:
                        failed_iteration = (it + 1, tuple(x), tuple(final_f),
                                            tuple(tuple(r) for r in jac), None, ())
                    break
                if lin.status != LinearStatus.SOLVED or lin.solution is None:
                    newton_failure = f"Newton step not certified ({lin.status.value})"
                    break
                dx = tuple(entry.re for entry in lin.solution)
            # Converged at x: the residual passes AND the Newton correction
            # at x is negligible. At the rounding floor no trial can strictly
            # lower the residual, so backtracking would fail on a solution.
            if _block_ok(list(final_f[:system.n_nodes]), scale) and \
                    _block_ok(list(final_f[system.n_nodes:]), scale) and \
                    max([abs(v) for v in dx] or [Decimal(0)]) <= STOL + RTOL * scale:
                # take the (negligible) correction too: no drift across
                # steps. It is a full Newton step (α = 1): counted and logged.
                trial = tuple(ctx.add(xv, dv) for xv, dv in zip(x, dx))
                ft = system.residual(trial, t_next, comps, ctx)
                if ft is not None:
                    x_prev, f_prev = x, final_f
                    x, final_f = trial, ft
                    final_pair = system.block_norms(final_f)
                    it += 1
                    step_peak = max([abs(v) for v in dx] or [Decimal(0)])
                    if newton_log is not None:
                        newton_log.append((it, Decimal(1), step_peak, final_pair[0],
                                           final_pair[1], True, True, tuple(x_prev),
                                           tuple(f_prev), tuple(tuple(r) for r in jac),
                                           dx, ((Decimal(1), max(final_pair), True),)))
                newton_ok = True
                break
            cur = max(final_pair)
            alpha = _fetlim_alpha(x, dx, ctx) if system.mos_charge_models else Decimal(1)
            accepted = None
            accepted_f = None
            trials: list | None = [] if observer is not None else None
            for _ in range(MAX_BACKTRACK + 1):
                trial = tuple(ctx.add(xv, ctx.multiply(alpha, dv))
                              for xv, dv in zip(x, dx))
                ft = system.residual(trial, t_next, comps, ctx)
                if ft is not None:
                    kt, at = system.block_norms(ft)
                    if max(kt, at) < cur:
                        accepted, accepted_f = trial, ft
                        if trials is not None:
                            trials.append((alpha, max(kt, at), True))
                        break
                    scale_t = system.scale_of(trial)
                    if max(kt, at) <= cur and \
                            _block_ok(list(ft[:system.n_nodes]), scale_t) and \
                            _block_ok(list(ft[system.n_nodes:]), scale_t):
                        accepted, accepted_f = trial, ft
                        if trials is not None:
                            trials.append((alpha, max(kt, at), True))
                        break
                if trials is not None:
                    trials.append((alpha, None if ft is None else max(system.block_norms(ft)), False))
                alpha = ctx.divide(alpha, Decimal(2))
            if accepted is None or accepted_f is None:
                newton_failure = "backtracking exhausted"
                if newton_log is not None:
                    failed_iteration = (it + 1, tuple(x), tuple(final_f),
                                        tuple(tuple(r) for r in jac), dx, tuple(trials))
                break
            x_prev, f_prev = x, final_f
            step_peak = max([abs(ctx.multiply(alpha, dv)) for dv in dx]
                            or [Decimal(0)])
            x = accepted
            final_f = accepted_f
            final_pair = system.block_norms(final_f)
            it += 1
            scale = system.scale_of(x)
            res_ok = _block_ok(list(final_f[:system.n_nodes]), scale) and \
                _block_ok(list(final_f[system.n_nodes:]), scale)
            step_ok = step_peak <= STOL + RTOL * scale
            newton_ok = res_ok and step_ok
            if newton_log is not None:
                # E0.3 fields first (index-stable), then the E0.4 deep data:
                # x_k, F(x_k), J(x_k), Δx and every backtracking trial.
                newton_log.append((it, alpha, step_peak, final_pair[0], final_pair[1],
                                   res_ok, step_ok, tuple(x_prev), tuple(f_prev),
                                   tuple(tuple(r) for r in jac), dx, tuple(trials)))
        stats["newton_total"] += it
        if newton_log is not None and newton_failure is None and not newton_ok:
            newton_failure = f"iteration budget exhausted ({MAX_ITER})"

        def _abort(cause, e=None, lte=()):
            # E0.3: the attempt that stops the integrator (retry h = None).
            if observer is not None:
                observer.transient_reject(cause, t_n, h, t_next, None, e, tuple(lte), it,
                                          newton=tuple(newton_log),
                                          newton_failure=(newton_failure, failed_iteration))
        if singular:
            _abort("singular_jacobian")
            return _fail(
                TransientStatus.SINGULAR_JACOBIAN,
                tuple(diagnostics) + (
                    f"singular Jacobian at t={t_next}",),
                _prov(TransientStatus.SINGULAR_JACOBIAN, len(t_hist) - 1),
                stats)
        if not newton_ok:
            # Newton divergence -> deterministic retry at half step
            # (adaptive only; fixed-step mode reports DIVERGED).
            if fixed:
                _abort("newton_failed")
                return _fail(
                    TransientStatus.DIVERGED,
                    tuple(diagnostics) + (
                        f"Newton failed at t={t_next} (fixed-step mode)",),
                    _prov(TransientStatus.DIVERGED, len(t_hist) - 1), stats)
            h_tried = h
            h_half = ctx.divide(h, Decimal(2))
            if h <= config.h_min or h_half < config.h_min:
                if remaining <= config.h_min:
                    h_try = remaining
                else:
                    _abort("newton_failed")
                    return _fail(
                        TransientStatus.TIMESTEP_TOO_SMALL,
                        tuple(diagnostics) + (
                            f"Newton failed at t={t_next}, h below h_min",),
                        _prov(TransientStatus.TIMESTEP_TOO_SMALL,
                              len(t_hist) - 1), stats)
                if h_try <= 0 or h_try >= h:
                    _abort("newton_failed")
                    return _fail(
                        TransientStatus.DIVERGED,
                        tuple(diagnostics) + (
                            f"Newton failed at final t={t_next}",),
                        _prov(TransientStatus.DIVERGED, len(t_hist) - 1),
                        stats)
                h = h_try
            else:
                h = min(h_half, remaining) \
                    if remaining < h_half else h_half
            total_reject += 1
            stats["rejected"] += 1
            diagnostics.append(
                f"Newton retry at t={t_next} with h={h} "
                f"(rejected={total_reject})")
            if observer is not None:
                observer.transient_reject("newton_failed", t_n, h_tried, t_next, h, None, (), it,
                                          newton=tuple(newton_log),
                                          newton_failure=(newton_failure, failed_iteration))
            continue

        # LTE estimate on dynamic states (predictor vs corrector).
        c_m = _LTE_C[config.method]
        p_ord = _METHOD_ORDER[config.method]
        quad = config.method in ("TR", "BDF2")
        h1 = h_hist[-1] if h_hist else None
        h2 = h_hist[-2] if len(h_hist) >= 2 else None
        e_max: Decimal | None = Decimal(0)
        lte_log: list | None = [] if observer is not None else None
        for c in system.cap_list:
            ref = c.ref.upper()
            vp = system._x_of(x, system.cp_index[ref])
            vn = system._x_of(x, system.cn_index[ref])
            y_new = ctx.subtract(vp, vn)
            y_old = dyn_c[ref][0][0]
            d0 = ctx.divide(dyn_c[ref][0][1], system.cap_value[ref])
            y_pred = _y_predict(dyn_c, ref, 0, h, h1, h2, ctx, quad, d0)
            e = _ltep(y_new, y_pred, y_old, c_m, ctx)
            if lte_log is not None:
                lte_log.append((ref, "C", y_old, y_pred, y_new, e))
            if e is None:
                e_max = None
                break
            e_max = max(e_max, e)
        for c in system.ind_list:
            if e_max is None:
                break
            ref = c.ref.upper()
            y_new = system._x_of(x, system.lk_index[ref])
            y_old = dyn_l[ref][0][0]
            d0 = ctx.divide(dyn_l[ref][0][1], system.ind_value[ref])
            y_pred = _y_predict(dyn_l, ref, 0, h, h1, h2, ctx, quad, d0)
            e = _ltep(y_new, y_pred, y_old, c_m, ctx)
            if lte_log is not None:
                lte_log.append((ref, "L", y_old, y_pred, y_new, e))
            if e is None:
                e_max = None
                break
            e_max = max(e_max, e)
        for ref, bp in system.charge_models.items():
            if e_max is None:
                break
            vc_l = system._x_of(x, system.c_index[ref])
            vb_l = system._x_of(x, system.b_index[ref])
            ve_l = system._x_of(x, system.e_index[ref])
            if bp.polarity == "NPN":
                vf_new, vr_new = ctx.subtract(vb_l, ve_l), ctx.subtract(vb_l, vc_l)
            else:
                vf_new, vr_new = ctx.subtract(ve_l, vb_l), ctx.subtract(vc_l, vb_l)
            for slot, y_new in ((4, vf_new), (5, vr_new)):
                y_old = dyn_q[ref][0][slot]
                c_old = dyn_q[ref][0][slot + 2]
                i_old = dyn_q[ref][0][slot - 2]
                d0 = ctx.divide(i_old, c_old) if c_old != 0 else None
                y_pred = _y_predict(dyn_q, ref, slot, h, h1, h2, ctx, quad, d0)
                e = _ltep(y_new, y_pred, y_old, c_m, ctx)
                if lte_log is not None:
                    lte_log.append((ref, "Q", y_old, y_pred, y_new, e))
                if e is None:
                    e_max = None
                    break
                e_max = max(e_max, e)
        for ref in (*system.diode_charge_models, *system.variant_charge_models):
            if e_max is None:
                break
            if ref in system.diode_charge_models:
                ia_d, ik_d = system.a_index[ref], system.k_index[ref]
            else:
                ia_d, ik_d = system.va_index[ref], system.vk_index[ref]
            y_new = ctx.subtract(system._x_of(x, ia_d), system._x_of(x, ik_d))
            y_old = dyn_qd[ref][0][2]
            c_old = dyn_qd[ref][0][3]
            d0 = ctx.divide(dyn_qd[ref][0][1], c_old) if c_old != 0 else None
            y_pred = _y_predict(dyn_qd, ref, 2, h, h1, h2, ctx, quad, d0)
            e = _ltep(y_new, y_pred, y_old, c_m, ctx)
            if lte_log is not None:
                lte_log.append((ref, "QD", y_old, y_pred, y_new, e))
            if e is None:
                e_max = None
                break
            e_max = max(e_max, e)
        if e_max is None:
            if fixed:
                diagnostics.append(
                    f"LTE non-finite at t={t_next} accepted "
                    f"(fixed-step mode)")
            else:
                h_tried = h
                h = ctx.divide(h, Decimal(2))
                if h < config.h_min and remaining > config.h_min:
                    return _fail(
                        TransientStatus.TIMESTEP_TOO_SMALL,
                        tuple(diagnostics) + (
                            f"LTE non-finite at t={t_next}",),
                        _prov(TransientStatus.TIMESTEP_TOO_SMALL,
                              len(t_hist) - 1), stats)
                total_reject += 1
                stats["rejected"] += 1
                if observer is not None:
                    observer.transient_reject("lte_nonfinite", t_n, h_tried, t_next, h, None,
                                              tuple(lte_log), it, newton=tuple(newton_log),
                                              newton_failure=(newton_failure, failed_iteration))
                continue

        if e_max is None or e_max <= 1 or fixed or \
                (final_step and remaining <= config.h_min):
            # ACCEPT (fixed mode / non-finite LTE accepted by policy above;
            # second clause: forced final partial step).
            forced = bool(e_max is not None and final_step
                          and remaining <= config.h_min and e_max > 1)
            # Dynamic branch states at t_{n+1} for history.
            new_dyn_c: dict[str, tuple[Decimal, Decimal]] = {}
            new_dyn_l: dict[str, tuple[Decimal, Decimal]] = {}
            for c in system.cap_list:
                ref = c.ref.upper()
                vp = system._x_of(x, system.cp_index[ref])
                vn = system._x_of(x, system.cn_index[ref])
                vc = ctx.subtract(vp, vn)
                geq, ieq = cap_c[ref]
                ic = ctx.add(ctx.multiply(geq, vc), ctx.minus(ieq))
                new_dyn_c[ref] = (vc, ic)
            for c in system.ind_list:
                ref = c.ref.upper()
                il = system._x_of(x, system.lk_index[ref])
                vp = system._x_of(x, system.lp_index[ref])
                vn = system._x_of(x, system.ln_index[ref])
                req, veq = ind_c[ref]
                vl = ctx.add(ctx.multiply(req, il), veq)
                new_dyn_l[ref] = (il, vl)
            new_dyn_q: dict[str, tuple[Decimal, ...]] = {}
            for ref, bp in system.charge_models.items():
                vc_a = system._x_of(x, system.c_index[ref])
                vb_a = system._x_of(x, system.b_index[ref])
                ve_a = system._x_of(x, system.e_index[ref])
                ch_a = bjt_charges(vc_a, vb_a, ve_a, bp, ctx)
                (qbe_a, qbc_a), (cbe_a, cbc_a, _x_a) = ch_a
                a0q, hist_be, hist_bc = chg_c[ref]
                ibe_a = ctx.add(ctx.multiply(a0q, qbe_a), hist_be)
                ibc_a = ctx.add(ctx.multiply(a0q, qbc_a), hist_bc)
                if bp.polarity == "NPN":
                    vf_a, vr_a = (ctx.subtract(vb_a, ve_a),
                                  ctx.subtract(vb_a, vc_a))
                else:
                    vf_a, vr_a = (ctx.subtract(ve_a, vb_a),
                                  ctx.subtract(vc_a, vb_a))
                new_dyn_q[ref] = (qbe_a, qbc_a, ibe_a, ibc_a,
                                  vf_a, vr_a, cbe_a, cbc_a)
            new_dyn_qd: dict[str, tuple[Decimal, ...]] = {}
            for ref, dp in system.diode_charge_models.items():
                vd_a = ctx.subtract(system._x_of(x, system.a_index[ref]),
                                    system._x_of(x, system.k_index[ref]))
                ch_a = diode_charges(vd_a, dp, ctx)
                a0q, hist_q = chg_d_c[ref]
                iq_a = ctx.add(ctx.multiply(a0q, ch_a[0]), hist_q)
                new_dyn_qd[ref] = (ch_a[0], iq_a, vd_a, ch_a[1])
            for ref, vp in system.variant_charge_models.items():
                vd_a = ctx.subtract(system._x_of(x, system.va_index[ref]),
                                    system._x_of(x, system.vk_index[ref]))
                ch_a = variant_charges(vd_a, vp, ctx)
                a0q, hist_q = chg_d_c[ref]
                iq_a = ctx.add(ctx.multiply(a0q, ch_a[0]), hist_q)
                new_dyn_qd[ref] = (ch_a[0], iq_a, vd_a, ch_a[1])
            new_dyn_qm: dict[str, tuple[Decimal, ...]] = {}
            for ref, mp in system.mos_charge_models.items():
                pins = system.by_ref[ref].pins
                _vd_a = system._x_of(x, system._nidx(pins["D"]))
                _vg_a = system._x_of(x, system._nidx(pins["G"]))
                _vs_a = system._x_of(x, system._nidx(pins["S"]))
                _vb_a = system._x_of(x, system._nidx(pins["B"]))
                _prev_a = dyn_qm[ref][0] if dyn_qm.get(ref) else None
                _st_a = system._mos_charge_state(mp, _vd_a, _vg_a, _vs_a,
                                                 _vb_a, _prev_a, ctx)
                (_qs_a, _sums_a, _cm_a, _vs_a_n) = _st_a
                _a0m_a, _h1a, _h2a, _h3a, _h4a, _h5a, _p_a = chg_m_c[ref]
                _hs_a = (_h1a, _h2a, _h3a, _h4a, _h5a)
                _is_a = tuple(ctx.add(ctx.multiply(_a0m_a, _qs_a[k]), _hs_a[k])
                              for k in range(5))
                new_dyn_qm[ref] = (*_qs_a, *_is_a, *_vs_a_n, *_cm_a,
                                   _sums_a[3], _sums_a[4])
            new_dyn_qj: dict[str, tuple[Decimal, ...]] = {}
            for ref, jp in system.jfet_charge_models.items():
                pins = system.by_ref[ref].pins
                _vd_a = system._x_of(x, system._nidx(pins["D"]))
                _vg_a = system._x_of(x, system._nidx(pins["G"]))
                _vs_a = system._x_of(x, system._nidx(pins["S"]))
                _chj_a = jfet_charges(_vd_a, _vg_a, _vs_a, jp, ctx)
                (_qgs_a, _qgd_a), (_cgs_a, _cgd_a) = _chj_a
                _a0j_a, _hgs_a, _hgd_a = chg_j_c[ref]
                _sj_a = Decimal(1) if jp.polarity == "NCHAN" else Decimal(-1)
                new_dyn_qj[ref] = (
                    _qgs_a, _qgd_a,
                    ctx.add(ctx.multiply(_a0j_a, _qgs_a), _hgs_a),
                    ctx.add(ctx.multiply(_a0j_a, _qgd_a), _hgd_a),
                    ctx.multiply(_sj_a, ctx.subtract(_vg_a, _vs_a)),
                    ctx.multiply(_sj_a, ctx.subtract(_vg_a, _vd_a)),
                    _cgs_a, _cgd_a)
            new_dyn_qp: dict[str, list[Decimal]] = {}
            for ref, bp in system.ptf_models.items():
                if ref not in chg_p_c:
                    continue
                _vc_a = system._x_of(x, system.c_index[ref])
                _vb_a = system._x_of(x, system.b_index[ref])
                _ve_a = system._x_of(x, system.e_index[ref])
                _wd_a = system._ptf_delta(ref, bp, _vc_a, _vb_a, _ve_a, chg_p_c, ctx)
                _s_new = _wd_a[3]
                new_dyn_qp[ref] = [_s_new, dyn_qp[ref][0]]
            t_hist.append(t_next)
            x_hist.append(x)
            h_hist.append(h)
            for ref, pair in new_dyn_c.items():
                dyn_c[ref].insert(0, pair)
            for ref, pair in new_dyn_l.items():
                dyn_l[ref].insert(0, pair)
            for ref, pair in new_dyn_q.items():
                dyn_q[ref].insert(0, pair)
            for ref, pair in new_dyn_qd.items():
                dyn_qd[ref].insert(0, pair)
            for ref, pair in new_dyn_qm.items():
                dyn_qm[ref].insert(0, pair)
            for ref, pair in new_dyn_qj.items():
                dyn_qj[ref].insert(0, pair)
            for ref, _pair_p in new_dyn_qp.items():
                dyn_qp[ref] = _pair_p
            stats["accepted"] += 1
            if used == {"BE"} and config.method in ("TR", "BDF2"):
                stats["be_startup_steps"] += 1
            stats["method_counts"][config.method] = \
                stats["method_counts"].get(config.method, 0) + 1
            if first:
                stats["h_first"] = str(h)
                first = False
            stats["h_last"] = str(h)
            h_used = h
            if forced:
                diagnostics.append(
                    f"final partial step at t={t_next} accepted with "
                    f"E={e_max} (below h_min, cannot refine)")
            elif fixed:
                diagnostics.append(
                    f"accepted t={t_next} E={e_max} newton_it={it} "
                    f"(fixed-step mode)")
            else:
                hn = _new_h(h, e_max, p_ord, ctx, upper=True)
                h = hn if hn is not None else h
                diagnostics.append(
                    f"accepted t={t_next} E={e_max} newton_it={it} "
                    f"next_h={h}")
            if observer is not None:
                observer.transient_accept(
                    len(t_hist) - 1, t_n, h_used, t_next, x_n, predictor, x, it, final_pair[0],
                    final_pair[1], e_max, tuple(lte_log), tuple(sorted(used)),
                    None if (forced or fixed) else h, forced,
                    tuple((ref, "C", v[0], v[1]) for ref, v in sorted(new_dyn_c.items()))
                    + tuple((ref, "L", v[0], v[1]) for ref, v in sorted(new_dyn_l.items())),
                    newton=tuple(newton_log))
            if forced:
                break
        else:
            # REJECT: rollback (history untouched by construction) + retry.
            hn = _new_h(h, e_max, p_ord, ctx, upper=False)
            if hn is None or hn < config.h_min:
                _abort("lte", e_max, lte_log)
                return _fail(
                    TransientStatus.TIMESTEP_TOO_SMALL,
                    tuple(diagnostics) + (
                        f"LTE E={e_max} demands h < h_min at t={t_next}",),
                    _prov(TransientStatus.TIMESTEP_TOO_SMALL,
                          len(t_hist) - 1), stats)
            h_tried = h
            h = hn
            total_reject += 1
            stats["rejected"] += 1
            diagnostics.append(
                f"rejected t={t_next} E={e_max} retry_h={h} "
                f"(history intact at t={t_n})")
            if observer is not None:
                observer.transient_reject("lte", t_n, h_tried, t_next, h, e_max, tuple(lte_log), it,
                                          newton=tuple(newton_log),
                                          newton_failure=(newton_failure, failed_iteration))

    # -- assemble committed trajectories --------------------------------------
    node_trajs: dict[str, list[Decimal]] = {
        net: [] for net in problem.circuit.nets}
    ind_trajs: dict[str, list[Decimal]] = {
        c.ref.upper(): [] for c in system.ind_list}
    for xv in x_hist:
        for net, i in problem.node_index.items():
            node_trajs[net].append(xv[i])
        node_trajs.setdefault(problem.ground, []).append(Decimal(0))
        for c in system.ind_list:
            ind_trajs[c.ref.upper()].append(xv[system.lk_index[c.ref.upper()]])
    result = TransientResult(
        status=TransientStatus.COMPLETED,
        times=tuple(t_hist),
        node_trajectories={k: tuple(v) for k, v in node_trajs.items()},
        inductor_currents={k: tuple(v) for k, v in ind_trajs.items()},
        stats=dict(stats),
        provenance=_prov(TransientStatus.COMPLETED, len(t_hist) - 1),
        diagnostics=tuple(diagnostics),
        continuation=TransientContinuation(
            method=config.method, x=tuple(x_hist[-1]),
            x_prev=tuple(x_hist[-2]) if len(x_hist) >= 2 else x_prev_cont,
            h_hist=tuple(h_hist[-2:]),
            dyn_c={k: tuple(v[:3]) for k, v in dyn_c.items()},
            dyn_l={k: tuple(v[:3]) for k, v in dyn_l.items()},
            dyn_q={k: tuple(v[:3]) for k, v in dyn_q.items()},
            dyn_qd={k: tuple(v[:3]) for k, v in dyn_qd.items()},
            dyn_qm={k: tuple(v[:3]) for k, v in dyn_qm.items()},
            dyn_qj={k: tuple(v[:3]) for k, v in dyn_qj.items()},
            dyn_qp={k: tuple(v[:2]) for k, v in dyn_qp.items()}),
    )
    return result
