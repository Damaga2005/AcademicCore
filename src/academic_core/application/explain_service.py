# SPDX-License-Identifier: MIT
"""E0 application service: explanations built from REAL execution traces.

    UI -> AcademicApp.explain (ExplainService) -> domain integration
       (execution.equation / execution.digital) -> ExecutionTrace
       -> explain_render.build_view -> ExplanationView -> UI text

The service coordinates:

- it resolves library keys and demo circuits
- it calls the tracing integrations, which run the certified engines
- it builds view models and handles ``execution-trace/1`` text in and out

It never computes a solution or an explanation itself, and it never
imports Qt.

Replay uses a fixed, explicit registry (operation → replayer), with no
dynamic discovery:

- ``engineering.equation``: domain replay from the recorded inputs
- ``digital.logic-analyzer``: domain replay with a fresh demo circuit
  from the recorded ``demo`` context, or (E0.1) from the
  ``digital-circuit/1`` document passed to ``replay``, whose digest must
  equal the recorded ``circuit_digest``
- E0.1: ``math.*``, ``engineering.gum``, ``engineering.nonlinear-dc`` and
  ``control.margins``: domain replay from the recorded inputs
- E0.2: ``engineering.linear-dc``, ``engineering.dc-sweep``,
  ``engineering.ac``, ``engineering.transient`` and ``control.tf-point``:
  domain replay from the recorded inputs. A ``lab.run`` explanation is
  refused here: the Virtual Lab replays its runs itself (result digest)

An unknown operation is refused (``UNSUPPORTED_OPERATION``).

E0.1 adds step-by-step explanations: mathematics (derivatives,
integrals, linear equations, simplification), GUM budgets, F8-N Newton
iterations and F8-P margin bisection. It also adds pedagogical exercise
and capture modes, and the explanation of one selected Logic Analyzer
transition (``explain_transition``). That explanation is extracted from a
pedagogical capture trace; it is never recomputed. E0.1-R+: the
transition explanation uses delta-level causality (``delta=True``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from academic_core.application.digital_service import (
    AnalyzerRequest,
    DigitalAnalysisService,
)
from academic_core.application.explain_render import (
    ExplanationView,
    build_view,
    render_markdown,
    render_text,
)
from academic_core.domain.circuits import digital_circuit
from academic_core.domain.digital.mensajes import junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.execution import EventKind, ExecutionTrace, compare
from academic_core.domain.execution import analog as analog_trace
from academic_core.domain.execution import analog_detail as detail_trace
from academic_core.domain.execution import control as control_trace
from academic_core.domain.execution import digital as digital_trace
from academic_core.domain.execution import engineering_deep as deep_trace
from academic_core.domain.execution import equation as equation_trace
from academic_core.domain.execution import newton as newton_trace
from academic_core.domain.execution import maneuvers as maneuver_trace
from academic_core.domain.execution import orbital as orbital_trace
from academic_core.domain.execution import symbolic as symbolic_trace
from academic_core.domain.execution import uncertainty as gum_trace
from academic_core.errors import ConfigurationError, IntegrationError, ValidationError
from academic_core.logging_config import get_logger, log_event, new_correlation_id

logger = get_logger("academic_core.application.explain")


MATH_OPERATIONS = {"derivative": symbolic_trace.DERIVATIVE, "integral": symbolic_trace.INTEGRAL,
                   "linear-equation": symbolic_trace.LINEAR_EQUATION, "simplify": symbolic_trace.SIMPLIFY}
CIRCUIT_DIGEST = "circuit_digest"


@dataclass(frozen=True)
class TransitionExplanationView:
    """Why one Logic Analyzer transition happened, as recorded in a pedagogical capture trace."""

    channel: str
    index: int
    time: str
    previous: str
    new: str
    driver: str
    why: str  # the causal step's recorded explanation (or the reason it is not available)
    cause: str  # the recorded causal formula (gate evaluation) or stimulus edge
    checks: tuple[str, ...]  # "PASS: what" for the checks covering this transition's driver
    event_ids: tuple[str, ...]  # the trace events shown (transition, cause)
    available: bool


@dataclass(frozen=True)
class ExplainReplayView:
    status: str  # EQUIVALENT / RESULT_DIFFERS
    first_difference: str
    original_digest: str
    replayed_digest: str


def session_records(session) -> tuple:
    """The records of a lab session (typed access, no reflection)."""
    from academic_core.domain.circuits.lab.model import LaboratorySession

    if not isinstance(session, LaboratorySession):
        raise ValidationError("INVALID_INPUT: expected a Virtual Lab session")
    return tuple(session.records)


class ExplainService:
    def __init__(self, engineering, digital: DigitalAnalysisService | None = None):
        self.engineering = engineering
        self.digital = digital or DigitalAnalysisService()

    # -- traces (domain values) -------------------------------------------------
    def exercise_trace(self, key: str, inputs: dict[str, str], pedagogical: bool = False) -> ExecutionTrace:
        entry = self.engineering.library().get(key)
        if entry is None:
            raise ConfigurationError(f"unknown exercise: {key}")
        if not isinstance(inputs, dict):
            raise ValidationError("INVALID_INPUT: inputs must be VAR=value pairs")
        return equation_trace.explain_equation(dict(inputs), entry["source"], entry.get("dim") or None,
                                               pedagogical=pedagogical)

    def capture_trace(self, request: AnalyzerRequest, pedagogical: bool = False, delta: bool = False) -> ExecutionTrace:
        config = self.digital.build_config(request)
        circuit = self.digital.new_circuit(request.demo)
        return digital_trace.explain_capture(circuit, config, context=(("demo", request.demo),),
                                             pedagogical=pedagogical or delta, delta=delta)

    def circuit_document(self, demo: str) -> str:
        """The demo circuit as a ``digital-circuit/1`` document (explanations no longer need the demo key)."""
        return digital_circuit.circuit_to_json(self.digital.new_circuit(demo))

    def document_capture_trace(self, document: object, request: AnalyzerRequest,
                               pedagogical: bool = False, delta: bool = False) -> ExecutionTrace:
        """Capture on a ``digital-circuit/1`` document; its digest is the replay context."""
        circuit = digital_circuit.circuit_from_json(document)
        digest = digital_circuit.circuit_digest(circuit)
        return digital_trace.explain_capture(circuit, self.digital.build_config(request),
                                             context=((CIRCUIT_DIGEST, digest),), pedagogical=pedagogical or delta,
                                             delta=delta)

    def math_trace(self, kind: str, expression: str, variable: str = "x", lower: str | None = None,
                   upper: str | None = None) -> ExecutionTrace:
        if kind not in MATH_OPERATIONS:
            raise ValidationError(f"UNSUPPORTED_OPERATION: math kind must be one of {sorted(MATH_OPERATIONS)}")
        if kind == "derivative":
            return symbolic_trace.explain_derivative(expression, variable)
        if kind == "integral":
            return symbolic_trace.explain_integral(expression, variable, lower or None, upper or None)
        if kind == "linear-equation":
            return symbolic_trace.explain_linear_equation(expression, variable)
        return symbolic_trace.explain_simplify(expression, variable)

    def gum_trace(self, measurand: str, equation: str, quantities: dict[str, str], output_unit: str = "",
                  coverage_probability: str = "0.95", explicit_k: str | None = None,
                  correlations: str = "") -> ExecutionTrace:
        return gum_trace.explain_gum(measurand, equation, quantities, output_unit, coverage_probability,
                                     explicit_k, correlations)

    def nonlinear_trace(self, circuit_spec: str, **limits) -> ExecutionTrace:
        return newton_trace.explain_nonlinear_dc(circuit_spec, **limits)

    def margins_trace(self, numerator: str, denominator: str) -> ExecutionTrace:
        return control_trace.explain_margins(numerator, denominator)

    # -- E0.2 analog engineering --------------------------------------------------------
    def analog_trace(self, kind: str, *args, **kwargs) -> ExecutionTrace:
        """Fixed dispatch: linear-dc, dc-sweep, ac, transient, tf-point (no dynamic lookup)."""
        if kind == "linear-dc":
            return analog_trace.explain_linear_dc(*args, **kwargs)
        if kind == "dc-sweep":
            return analog_trace.explain_dc_sweep(*args, **kwargs)
        if kind == "ac":
            return analog_trace.explain_ac(*args, **kwargs)
        if kind == "transient":
            return analog_trace.explain_transient(*args, **kwargs)
        if kind == "tf-point":
            return analog_trace.explain_tf_point(*args, **kwargs)
        raise ValidationError("UNSUPPORTED_OPERATION: analog kind must be one of "
                              "linear-dc, dc-sweep, ac, transient, tf-point")

    def explain_analog(self, kind: str, *args, **kwargs) -> ExplanationView:
        return build_view(self.analog_trace(kind, *args, **kwargs))

    def lab_run_trace(self, session, run_id: str) -> ExecutionTrace:
        """Trace of a Virtual Lab run, from the certified Run it holds (nothing is re-run)."""
        for record in session_records(session):
            for run in record.runs:
                if run.run_id == run_id:
                    return analog_trace.explain_lab_run(run)
        raise ValidationError(f"UNKNOWN_RUN: {str(run_id)[:64]!r}")

    def explain_lab_run(self, session, run_id: str) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.lab_run_trace(session, run_id))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_lab_run",
                  f"{view.outcome}/{view.verification} [cid={cid}]")
        return view

    # -- E0.3 explainable engineering completeness ----------------------------------------
    def detail_trace(self, kind: str, *args, **kwargs) -> ExecutionTrace:
        """Fixed dispatch of the engine internals (no dynamic lookup):
        ac-mna (AC / small-signal AC with its complex MNA system), ac-sweep, dc-sweep-detail,
        transient-detail, tf-analysis, and bjt-dc (F8-I Ebers-Moll through the F8-H Newton trace)."""
        if kind == "ac-mna":
            return detail_trace.explain_ac_mna(*args, **kwargs)
        if kind == "ac-sweep":
            return detail_trace.explain_ac_sweep(*args, **kwargs)
        if kind == "dc-sweep-detail":
            return detail_trace.explain_dc_sweep_detail(*args, **kwargs)
        if kind == "transient-detail":
            return detail_trace.explain_transient_detail(*args, **kwargs)
        if kind == "tf-analysis":
            return detail_trace.explain_tf_analysis(*args, **kwargs)
        if kind == "bjt-dc":
            return newton_trace.explain_nonlinear_dc(*args, **kwargs)
        raise ValidationError("UNSUPPORTED_OPERATION: detail kind must be one of "
                              "ac-mna, ac-sweep, dc-sweep-detail, transient-detail, tf-analysis, bjt-dc")

    def explain_detail(self, kind: str, *args, **kwargs) -> ExplanationView:
        return build_view(self.detail_trace(kind, *args, **kwargs))

    # -- E0.4 deep observability & resolver retrofit -------------------------------------
    # Fixed registry: kind -> (operation id, trace builder). Input: text arguments (circuit netlist + analysis
    # fields); renderer: explain_render (lessons); verification: labelled CHECKs of each trace; replay: from the
    # recorded inputs (deep_trace.replay_deep); support: only the capabilities listed here.
    DEEP_KINDS = ("transient-newton", "ac-sweep-mna", "param-sweep", "worst-case", "dc-sensitivity", "monte-carlo",
                  "routh", "fft", "sampling", "reflection", "bpsk", "link-budget")

    def deep_trace(self, kind: str, *args, **kwargs) -> ExecutionTrace:
        """Fixed dispatch of the E0.4 operations (no dynamic lookup)."""
        if kind == "transient-newton":
            return deep_trace.explain_transient_newton(*args, **kwargs)
        if kind == "ac-sweep-mna":
            return deep_trace.explain_ac_sweep_mna(*args, **kwargs)
        if kind == "param-sweep":
            return deep_trace.explain_param_sweep(*args, **kwargs)
        if kind == "worst-case":
            return deep_trace.explain_worst_case(*args, **kwargs)
        if kind == "dc-sensitivity":
            return deep_trace.explain_dc_sensitivity(*args, **kwargs)
        if kind == "monte-carlo":
            return deep_trace.explain_monte_carlo(*args, **kwargs)
        if kind == "routh":
            return deep_trace.explain_routh(*args, **kwargs)
        if kind == "fft":
            return deep_trace.explain_fft(*args, **kwargs)
        if kind == "sampling":
            return deep_trace.explain_sampling(*args, **kwargs)
        if kind == "reflection":
            return deep_trace.explain_reflection(*args, **kwargs)
        if kind == "bpsk":
            return deep_trace.explain_bpsk(*args, **kwargs)
        if kind == "link-budget":
            return deep_trace.explain_link_budget(*args, **kwargs)
        raise ValidationError("UNSUPPORTED_OPERATION: deep kind must be one of " + ", ".join(self.DEEP_KINDS))

    def explain_deep(self, kind: str, *args, **kwargs) -> ExplanationView:
        return build_view(self.deep_trace(kind, *args, **kwargs))

    def lab_run_analysis_trace(self, session, run_id: str) -> ExecutionTrace:
        """F8-M lab runs (PARAM_SWEEP, CORNERS, SENS_DC, MONTE_CARLO) re-observed (CHECK: same result)."""
        session_records(session)
        return deep_trace.explain_lab_run_analysis(session, run_id)

    def explain_lab_run_analysis(self, session, run_id: str) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.lab_run_analysis_trace(session, run_id))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_lab_run_analysis",
                  f"{view.outcome}/{view.verification} [cid={cid}]")
        return view

    def lab_run_detail_trace(self, session, run_id: str) -> ExecutionTrace:
        """The run re-observed on its own working circuit, engine observer attached (CHECK: same result)."""
        session_records(session)  # typed session check (INVALID_INPUT otherwise)
        return detail_trace.explain_lab_run_detail(session, run_id)

    def explain_lab_run_detail(self, session, run_id: str) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.lab_run_detail_trace(session, run_id))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_lab_run_detail",
                  f"{view.outcome}/{view.verification} [cid={cid}]")
        return view

    # -- views --------------------------------------------------------------------
    def explain_exercise(self, key: str, inputs: dict[str, str], pedagogical: bool = False) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.exercise_trace(key, inputs, pedagogical))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_exercise",
                  f"{key} {view.outcome}/{view.verification} [cid={cid}]")
        return view

    def explain_capture(self, request: AnalyzerRequest, pedagogical: bool = False) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.capture_trace(request, pedagogical))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_capture",
                  f"{request.demo} {view.outcome}/{view.verification} [cid={cid}]")
        return view

    def explain_math(self, kind: str, expression: str, variable: str = "x", lower: str | None = None,
                     upper: str | None = None) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.math_trace(kind, expression, variable, lower, upper))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_math",
                  f"{kind} {view.outcome}/{view.verification} [cid={cid}]")
        return view

    def explain_gum(self, *args, **kwargs) -> ExplanationView:
        return build_view(self.gum_trace(*args, **kwargs))

    def explain_nonlinear(self, circuit_spec: str) -> ExplanationView:
        return build_view(self.nonlinear_trace(circuit_spec))

    def explain_margins(self, numerator: str, denominator: str) -> ExplanationView:
        return build_view(self.margins_trace(numerator, denominator))

    # -- F16 orbital mechanics (deterministic two-body, E0-integrated) -----
    def orbital_trace(self, kind: str, *args: str) -> ExecutionTrace:
        """Fixed dispatch over the orbital kinds (no dynamic lookup)."""
        return orbital_trace.explain_orbital(kind, *args)

    def explain_orbital(self, kind: str, *args: str) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.orbital_trace(kind, *args))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_orbital",
                  f"{kind} {view.outcome}/{view.verification} [cid={cid}]")
        return view

    # -- AE transfers/maneuvers (statement entries, E0-integrated) -----------------
    def maneuver_trace(self, kind: str, **statement: str) -> ExecutionTrace:
        """Fixed dispatch over the maneuver kinds (statement texts, vectors as "x; y; z")."""
        return maneuver_trace.explain_maneuver(kind, **statement)

    def explain_maneuver(self, kind: str, **statement: str) -> ExplanationView:
        cid = new_correlation_id()
        view = build_view(self.maneuver_trace(kind, **statement))
        log_event(logger, logging.INFO, "AC-OK-001", "application.explain", "explain_maneuver",
                  f"{kind} {view.outcome}/{view.verification} [cid={cid}]")
        return view

    def explain_transition(self, request: AnalyzerRequest, channel: str, index: int) -> TransitionExplanationView:
        """Explain the ``index``-th transition of ``channel`` in the capture of ``request``.

        Everything comes from the events of one pedagogical capture trace:
        the transition event and the causal step or warning that refs it."""
        trace = self.capture_trace(request, delta=True)
        return transition_explanation(trace, channel, index)

    def load(self, text: object) -> ExplanationView:
        """Render a saved execution-trace/1 document (nothing is re-run)."""
        return build_view(ExecutionTrace.from_json(text))

    @staticmethod
    def text(view: ExplanationView) -> str:
        return render_text(view)

    @staticmethod
    def markdown(view: ExplanationView) -> str:
        return render_markdown(view)

    # -- replay ---------------------------------------------------------------------
    def _circuit_for(self, context: dict, document: object):
        if CIRCUIT_DIGEST in context:
            if document is None:
                raise ValidationError("MISSING_CIRCUIT: this trace was recorded on a digital-circuit/1 document; "
                                      "provide the same document to replay it")
            circuit = digital_circuit.circuit_from_json(document)
            if digital_circuit.circuit_digest(circuit) != context[CIRCUIT_DIGEST]:
                raise IntegrationError("CIRCUIT_MISMATCH: the document digest differs from the recorded circuit_digest")
            return circuit
        return self.digital.new_circuit(context.get("demo", ""))

    def _replayer(self, operation: str, document: object = None):
        if operation == equation_trace.OPERATION:
            return equation_trace.replay_equation
        if operation == digital_trace.OPERATION:
            def replay_digital(trace):
                return digital_trace.replay_capture(trace, lambda ctx: self._circuit_for(ctx, document))
            return replay_digital
        if operation in symbolic_trace.OPERATIONS:
            return symbolic_trace.replay_math
        if operation == gum_trace.OPERATION:
            return gum_trace.replay_gum
        if operation == newton_trace.OPERATION:
            return newton_trace.replay_nonlinear_dc
        if operation == control_trace.OPERATION:
            return control_trace.replay_margins
        if operation in analog_trace.OPERATIONS:
            return analog_trace.replay_analog
        if operation in detail_trace.OPERATIONS:
            return detail_trace.replay_detail
        if operation in deep_trace.OPERATIONS:
            return deep_trace.replay_deep
        if operation in orbital_trace.OPERATIONS:
            return orbital_trace.replay_orbital
        if operation in maneuver_trace.OPERATIONS:
            return maneuver_trace.replay_maneuver
        if operation in (analog_trace.LAB_RUN, detail_trace.LAB_DETAIL, deep_trace.LAB_ANALYSIS):
            raise ValidationError("UNSUPPORTED_OPERATION: a Virtual Lab run is replayed by the lab itself "
                                  "(LabService.replay compares result digests); its explanation is rebuilt from that run")
        raise ValidationError(f"UNSUPPORTED_OPERATION: no replayer for {operation[:64]!r}")

    def replay(self, text: object, circuit_document: object = None) -> ExplainReplayView:
        """Decode, re-execute from the recorded inputs, compare (EQUIVALENT / RESULT_DIFFERS)."""
        trace = ExecutionTrace.from_json(text)
        report = compare(trace, self._replayer(trace.operation, circuit_document)(trace))
        if not report.equivalent:
            log_event(logger, logging.WARNING, "AC-INT-001", "application.explain", "replay",
                      f"replay differs at {report.first_difference}")
        return ExplainReplayView(report.status, report.first_difference, report.original_digest,
                                 report.replayed_digest)


def transition_explanation(trace: ExecutionTrace, channel: str, index: int) -> TransitionExplanationView:
    """Extract (never compute) the explanation of one transition from a pedagogical capture trace."""
    if trace.operation != digital_trace.OPERATION:
        raise ValidationError("INVALID_TRACE: not a Logic Analyzer trace")
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ValidationError("INVALID_INPUT: index must be a non-negative integer")
    prefix = f"{channel}: "
    transitions = [e for e in trace.events if e.kind is EventKind.STEP and e.title.startswith(prefix)
                   and {"time", "previous", "new"} <= {n for n, _ in e.values}]
    if index >= len(transitions):
        return TransitionExplanationView(channel, index, "", "", "", "", _m("ex.dig.transicion_no_detallada"), "", (), (), False)
    event = transitions[index]
    values = dict(event.values)
    time = f"{values['time'].number.normalize():f}" if values["time"].number is not None else ""
    # el paso que explica una transición la cita la primera; los de las que vienen detrás la citan como causa
    causes = [trace.event(c) for c in trace.consumers(event.event_id)
              if trace.event(c).refs[0] == event.event_id and trace.event(c).kind in (EventKind.STEP, EventKind.WARNING)
              and "driver" in {n for n, _ in trace.event(c).values}]
    cause = causes[0] if causes else None
    driver = dict(cause.values)["driver"].text if cause is not None else ""
    why = (cause.why or "") if cause is not None else _m("ex.dig.traza_sin_causa")
    checks = []
    for c in trace.checks():
        what = c.check.what
        if (driver and driver in what) or "verify" in what or "digital-trace" in what:
            checks.append(junto(c.check.status.value, ": ", what))
    return TransitionExplanationView(
        channel, index, time, values["previous"].text or "", values["new"].text or "", driver, why,
        (cause.formula or "") if cause is not None else "", tuple(checks),
        tuple(e.event_id for e in (event, cause) if e is not None), cause is not None and cause.kind is EventKind.STEP)
