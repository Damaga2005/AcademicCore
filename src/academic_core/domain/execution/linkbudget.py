# SPDX-License-Identifier: MIT
"""E0 integration with the satcom statement-level link budget.

``explain_link_budget(**statement)`` runs the REAL entry
``satcom.link_problems.statement_link_budget`` and records INPUT (every statement text
exactly as received — those are the replay inputs), STEP (each budget output with its
formula), RESULT (the margin) and a CHECK by a second path: C/N0 recomputed via G/T
(EIRP - FSPL - pérdidas + G/T - k) against the primary route (received power - k·T).
An invalid statement is recorded as ERROR and the trace is still returned (fail-closed,
same pattern as execution.maneuvers). ``replay_link_budget`` re-runs from the inputs.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
)

OPERATION = "physics.linkbudget"
OPERATIONS = (OPERATION,)

_KEYS = ("tx_power_dbw", "tx_gain_dbi", "tx_feeder_loss_db", "distance_km", "frequency_ghz",
         "misc_loss_db", "rx_gain_dbi", "system_temperature_k", "bandwidth_mhz", "bit_rate_bps",
         "scheme", "target_ber")

_ROWS = (
    ("eirp_dbw", "dBW", "PIRE = P_T + G_T - L_alim."),
    ("fspl_db", "dB", "FSPL = 20·log10(4πd/λ)"),
    ("received_power_dbw", "dBW", "C = PIRE - FSPL - L_misc + G_R"),
    ("cn0_dbhz", "dB-Hz", "C/N0 = C - 10·log10(k·T_sis)"),
    ("cn_db", "dB", "C/N = C/N0 - 10·log10(B)"),
    ("ebno_db", "dB", "Eb/N0 = C/N0 - 10·log10(Rb)"),
    ("required_ebno_db", "dB", "Eb/N0 requerida: inversión de la curva BER exacta del esquema"),
    ("margin_db", "dB", "margen = Eb/N0 - Eb/N0 requerida"),
)


def _invalid(message: str):
    from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
    return ControlError(ControlStatus.INVALID, message)


def explain_link_budget(**statement: str) -> ExecutionTrace:
    """Trace ``statement_link_budget``; every datum is text (the replay input)."""
    for k, v in statement.items():
        if not isinstance(v, str):
            raise _invalid(f"{k}: each statement datum must be text")
    missing = [k for k in _KEYS if k not in statement]
    if missing:
        raise _invalid(f"link budget statement missing data: {missing}")
    if set(statement) - set(_KEYS):
        raise _invalid(f"link budget statement has unknown data: {sorted(set(statement) - set(_KEYS))}")
    rec = TraceRecorder(OPERATION)
    ids = [rec.input(k, TraceValue.of_text(statement[k]), f"Dato del enunciado {k}")
           for k in _KEYS]
    prev = ids[-1]
    try:
        from academic_core.domain.circuits.comms.metrics import to_db10
        from academic_core.domain.circuits.math import make_context
        from academic_core.domain.circuits.satcom import link_problems as LP
        from academic_core.domain.circuits.satcom.metrics import k_dbw_per_k_hz

        def _dec(key: str) -> Decimal:
            try:
                return Decimal(statement[key].strip())
            except (InvalidOperation, AttributeError, ValueError) as exc:
                raise _invalid(f"{key}: must be a decimal text") from exc

        values = {k: _dec(k) for k in _KEYS if k != "scheme"}
        res = LP.statement_link_budget(scheme=statement["scheme"], **values)
        res_map = {
            "eirp_dbw": res.eirp_dbw,
            "fspl_db": res.fspl_db,
            "rx_power_dbw": res.received_power_dbw,
            "noise_power_dbw": res.noise_power_dbw,
            "cn0_dbhz": res.cn0_dbhz,
            "eb_n0_db": res.eb_n0_db,
            "required_eb_n0_db": res.required_eb_n0_db,
            "margin_db": res.margin_db,
        }
        for attr, unit, formula in _ROWS:
            value = res_map[attr]
            prev = rec.event(EventKind.STEP, attr, refs=(prev,), formula=formula,
                             values=((attr, TraceValue.of_number(value, unit)),))
        res_id = rec.event(EventKind.RESULT, "Margen del enlace", refs=(prev,),
                           result=TraceValue.of_number(res.margin_db, "dB"))
        # Segundo camino: C/N0 vía G/T (Gr - 10·log10(T) como G/T, -k como 10·log10(k)).
        ctx = make_context()
        gt = ctx.subtract(values["rx_gain_dbi"], to_db10(values["system_temperature_k"]))
        cn0_gt = ctx.subtract(ctx.subtract(ctx.subtract(ctx.add(res.eirp_dbw, gt), res.fspl_db),
                                           values["misc_loss_db"]), k_dbw_per_k_hz())
        tol = Decimal("1E-25")
        rec.check("C/N0 por G/T coincide con C/N0 por potencia recibida",
                  TraceValue.of_number(cn0_gt, "dB-Hz"), TraceValue.of_number(res.cn0_dbhz, "dB-Hz"),
                  bool(ctx.abs(ctx.subtract(cn0_gt, res.cn0_dbhz)) <= tol),
                  refs=(res_id,), tolerance=TraceValue.of_number(tol),
                  detail="segundo camino algebraico: EIRP - FSPL - L + G/T - k")
    except (ValueError, ArithmeticError) as exc:
        rec.fail(exc, "La ejecución se detuvo", refs=tuple(r for r in (rec.last,) if r))
    return rec.finish()


def replay_link_budget(trace: ExecutionTrace) -> ExecutionTrace:
    """Re-run the budget from the recorded inputs."""
    texts = {name: (val.text or "") for name, val in trace.inputs}
    if set(texts) != set(_KEYS):
        raise _invalid("cannot replay this link budget trace")
    return explain_link_budget(**texts)