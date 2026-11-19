# SPDX-License-Identifier: MIT
"""F9 opt-in exact linear-DC circuit answer verifier (new, additive slice).

Scope: a flat R/V/I DC netlist, an ``x-f9-sim-verify`` D6 extension and exact
``Fraction`` equality. This is NOT a claim of general grading correctness:
every unsupported modality fails closed to ``simulation_unsupported`` and the
no-extension path stays the certified ``needs_review`` path.

Tests cover: hand-derived divider match/mismatch, unit conversion, SPICE
suffixes, current labels, title handling, all fail-closed gates, deterministic
trace, reason/engine propagation through the service, the security AST
allowlist, and one rule-11 official exercise (MIT 6.003 HW4 P6).
"""

from __future__ import annotations

import ast
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.application.bank_ingest import BankIngestionService
from academic_core.application.correction import (
    CorrectionService,
    ItemEvidence,
)
from academic_core.domain import entities as E
from academic_core.domain import question_bank as QB
from academic_core.domain.assessment import (
    Assessment,
    AssessmentItem,
    GradingPolicy,
)
from academic_core.domain.circuit_verification import (
    VERIFY_ENGINE,
    SimulationOutcome,
    verify_circuit_answer,
)
from academic_core.domain.circuits.units import parse_unit
from academic_core.domain.correction import (
    CORRECTION_ENGINE,
    CORRECTION_ENGINE_SIM,
    REASONS,
    correct_answer,
)
from academic_core.infrastructure.academic_store import (
    PersonalRepository,
    QBankRepository,
)
from academic_core.infrastructure.assessment import AssessmentRepository
from academic_core.infrastructure.database import Database
from academic_core.infrastructure.repositories import AcademicRepository

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "academic_core"
NOW = datetime(2026, 11, 19, 12, 0, 0, tzinfo=timezone.utc)
MS = 1763563200000

# 10 V across 1k + 1k: V(o) = 5 V exactly; V1 branch current = -5 mA
# (MNA "+ -> -" convention through the source).  First line is a component:
# the verifier must prepend a title comment or it would be swallowed.
DIVIDER = "V1 a 0 DC 10\nR1 a o 1k\nR2 o 0 1k\n.end\n"


def _ext(mapping="vout=V(o)", **overrides):
    ext = {"v": 1, "analysis": "dc_op", "map": mapping}
    ext.update(overrides)
    return ext


def _spec(unit="V", name="vout"):
    return [{"name": name, "unit": unit}]


def _answer(value="5", unit="V", name="vout"):
    return {name: {"value": value, "unit": unit}}


def _outcome(netlist=DIVIDER, answer=None, ext=None, spec=None):
    return verify_circuit_answer(
        netlist_ref=netlist,
        quantities_spec=spec if spec is not None else _spec(),
        answer_quantities=answer if answer is not None else _answer(),
        verification_ext=ext if ext is not None else _ext(),
        unit_of=parse_unit,
    )


def _question(netlist=DIVIDER, ext=None, spec=None, qid="question:demo:q:00008"):
    return QB.Question(
        question_id=qid, statement="Divisor", qtype="circuit",
        answer_spec={"netlist_ref": netlist,
                     "quantities": spec if spec is not None else _spec()},
        extensions={} if ext is None else {"x-f9-sim-verify": ext},
        owner_slug="demo",
    )


# -- opt-in boundary ----------------------------------------------------------

def test_no_extension_keeps_certified_needs_review():
    q = _question(ext=None)
    v = correct_answer(q, {"quantities": _answer()})
    assert (v.is_correct, v.reason, v.engine) == (None, "needs_review",
                                                  CORRECTION_ENGINE)
    assert json.loads(v.normalized)["quantities"]["vout"]["value"] == "5"


# -- exact Fraction verdicts --------------------------------------------------

def test_exact_match_and_mismatch_hand_derived_divider():
    # Hand oracle: 10 * 1k / (1k + 1k) = 5 V (exact), not a solver re-run.
    o = _outcome()
    assert isinstance(o, SimulationOutcome)
    assert o.verdict == "match"
    assert o.expected == (("vout", "V(o)", "5", "5", True),)
    assert o.mismatches == () and o.diagnostics == ()
    assert o.engine == VERIFY_ENGINE

    bad = _outcome(answer=_answer("6"))
    assert bad.verdict == "mismatch"
    assert bad.mismatches == ("vout",)
    assert bad.expected[0][4] is False

    q = _question(ext=_ext())
    assert correct_answer(q, {"quantities": _answer()}).reason == \
        "simulation_match"
    wrong = correct_answer(q, {"quantities": _answer("6")})
    assert (wrong.is_correct, wrong.reason, wrong.engine) == (
        False, "simulation_mismatch", CORRECTION_ENGINE_SIM)


def test_unit_conversion_is_exact():
    o = _outcome(answer=_answer("5000", "mV"))
    assert o.verdict == "match"
    assert o.expected[0][3] == "5"  # 5000 mV -> exactly 5 V
    # No invented tolerance: one extra millivolt is a mismatch.
    assert _outcome(answer=_answer("5001", "mV")).verdict == "mismatch"


def test_spice_suffix_1k_is_parsed():
    net = "V1 a 0 DC 10\nR1 a o 1k\nR2 o 0 2k\n.end\n"
    o = _outcome(netlist=net, answer=_answer("6.6667"))
    assert o.verdict == "mismatch"  # no invented tolerance for 20/3 V
    assert o.expected[0][2] == "20/3"  # 10 * 2k/(1k+2k): suffix applied
    # A clean case with the same suffix grades as a match.
    net2 = "V1 a 0 DC 12\nR1 a o 1k\nR2 o 0 1k\n.end\n"
    assert _outcome(netlist=net2, answer=_answer("6")).verdict == "match"


def test_current_label_uses_exact_mna_branch_current():
    ext = _ext("is=I(V1)")
    spec = _spec("A", "is")
    answer = _answer("-0.005", "A", "is")
    o = _outcome(answer=answer, ext=ext, spec=spec)
    assert o.verdict == "match"
    assert o.expected == (("is", "I(V1)", "-1/200", "-1/200", True),)


# -- title handling ----------------------------------------------------------

def test_titleless_netlist_first_component_is_not_swallowed():
    # DIVIDER starts with a component. * title is prepended by the verifier.
    assert _outcome().verdict == "match"
    # With an explicit title comment it still works.
    assert _outcome(netlist="* my title\n" + DIVIDER).verdict == "match"


# -- fail-closed gates --------------------------------------------------------

def test_include_fails_closed():
    net = ".include spy.lib\n" + DIVIDER
    o = _outcome(netlist=net)
    assert o.verdict == "unsupported"
    assert o.diagnostics and "directive" in o.diagnostics[0]
    q = _question(netlist=net, ext=_ext())
    v = correct_answer(q, {"quantities": _answer()})
    assert (v.is_correct, v.reason, v.engine) == (
        None, "simulation_unsupported", CORRECTION_ENGINE_SIM)


def test_control_block_is_never_executed():
    hostile = (".control\n__import__('os').system('touch /tmp/pwned')\n"
               ".endc\n" + DIVIDER)
    o = _outcome(netlist=hostile)
    assert o.verdict == "unsupported"
    assert o.diagnostics and "directive" in o.diagnostics[0]


def test_subcircuit_is_rejected_before_expansion():
    net = (".subckt S 1 2\nR1 1 2 1k\n.ends\n" + DIVIDER
           + "X1 a 0 S\n")
    # Even though parse_spice would flatten X1, the raw-directive gate wins.
    o = _outcome(netlist=net)
    assert o.verdict == "unsupported"
    assert "directive" in o.diagnostics[0] or "allowed" in o.diagnostics[0]


def test_capacitor_in_dc_fails_closed():
    net = DIVIDER.replace(".end\n", "C1 a 0 1u\n.end\n")
    o = _outcome(netlist=net)
    assert o.verdict == "unsupported"
    assert "C" in o.diagnostics[0]


def test_no_reference_net_fails_closed():
    net = "V1 a g DC 10\nR1 a g 1k\nR2 g g 1k\n.end\n"
    # no net literally named 0 -> unsupported before/through the solver.
    o = _outcome(netlist=net)
    assert o.verdict == "unsupported"


@pytest.mark.parametrize("net", [
    "V1 a 0 DC 10\nV2 b a DC 0\nV3 b 0 DC 10\n.end\n",  # singular
    "V1 a 0 DC 10\nV2 a 0 DC 20\n.end\n",              # inconsistent
])
def test_singular_and_inconsistent_fail_closed(net):
    o = _outcome(netlist=net)
    assert o.verdict == "unsupported"
    assert "solver status" in o.diagnostics[0]


def test_unmapped_quantity_fails_closed():
    q = _question(ext=_ext("other=V(o)"))
    v = correct_answer(q, {"quantities": _answer()})
    assert (v.is_correct, v.reason) == (None, "simulation_unsupported")
    o = _outcome(ext=_ext("other=V(o)"))
    assert o.verdict == "unsupported"
    assert "map keys" in o.diagnostics[0]


def test_unknown_solver_label_fails_closed():
    o = _outcome(ext=_ext("vout=V(no_such_net)"))
    assert o.verdict == "unsupported"
    assert "label" in o.diagnostics[0]


@pytest.mark.parametrize("ext", [
    {"v": 2, "analysis": "dc_op", "map": "vout=V(o)"},
    {"v": 1, "analysis": "tran", "map": "vout=V(o)"},
    {"v": 1, "analysis": "dc_op"},
    {"v": 1, "analysis": "dc_op", "map": ""},
    # Legacy nested dict map is no longer accepted (fail closed).
    {"v": 1, "analysis": "dc_op", "map": {"vout": "V(o)"}},
    "not a dict",
])
def test_malformed_extension_fails_closed(ext):
    o = _outcome(ext=ext)
    assert o.verdict == "unsupported"
    assert isinstance(o, SimulationOutcome)


@pytest.mark.parametrize("raw", [
    "vout=V(o)|vout=I(V1)",   # duplicate name
    "vout = V(o)",            # whitespace around '='
    "vout=V(o)| i=I(V1)",     # whitespace before a name
    "vout=V(o) |i=I(V1)",     # whitespace around '|'
    "vout=V(o",               # malformed label
    "vout=Q(o)",              # neither V(...) nor I(...)
    "vout=",                  # empty label
    "=V(o)",                  # empty name
    "vout=V(o)|",             # trailing empty pair
    "vout=V(o)=x",            # extra '='
    "1vout=V(o)",             # name must start with a letter
])
def test_malformed_flat_map_fails_closed(raw):
    o = _outcome(ext=_ext(raw))
    assert o.verdict == "unsupported"
    assert isinstance(o, SimulationOutcome)


def test_wrong_dimension_unit_fails_closed():
    o = _outcome(answer=_answer("5", "s"))
    assert o.verdict == "unsupported"
    assert "dimension" in o.diagnostics[0]


# -- determinism & evidence ---------------------------------------------------

def test_trace_is_deterministic_and_ordered():
    a = _outcome()
    b = _outcome()
    assert a == b
    assert [step for step, _ in a.trace] == [
        "netlist_digest", "parse", "mna_system", "solve", "quantity", "verdict"]
    assert a.trace[-1] == ("verdict", "match")
    assert len(a.trace[0][1]) == 64  # sha256 hexdigest


def test_new_reasons_and_engine_are_in_the_closed_set():
    for reason in ("simulation_match", "simulation_mismatch",
                   "simulation_unsupported"):
        assert reason in REASONS


def test_flat_map_survives_dumps_bank_parse_bank_roundtrip():
    """The flat string map sits at depth 6, inside D6 MAX_DEPTH=6.

    The question carries only ``netlist_ref`` plus the extension (no
    ``answer_spec.quantities`` list): the canonical string writer must accept
    it, the canonical reader must preserve the extension verbatim, and the
    verifier must still reach ``simulation_match`` from the round-tripped
    question.
    """
    q = QB.Question(
        question_id="question:demo:q:00008", statement="Divisor",
        qtype="circuit", answer_spec={"netlist_ref": DIVIDER},
        extensions={"x-f9-sim-verify": _ext()}, owner_slug="demo")
    bank = QB.Bank(bank_id="bank:demo", title="Demo", content_version=1,
                   questions=(q,))
    text = QB.dumps_bank(bank)
    bank2 = QB.parse_bank(text)
    q2 = bank2.questions[0]

    assert q2.extensions == q.extensions
    assert q2.extensions["x-f9-sim-verify"]["map"] == "vout=V(o)"
    assert q2.answer_spec["netlist_ref"] == DIVIDER

    o = verify_circuit_answer(
        netlist_ref=q2.answer_spec["netlist_ref"],
        quantities_spec=_spec(),
        answer_quantities=_answer(),
        verification_ext=q2.extensions["x-f9-sim-verify"],
        unit_of=parse_unit,
    )
    assert o.verdict == "match"
    assert o.expected == (("vout", "V(o)", "5", "5", True),)


def test_reason_and_engine_propagate_to_evidence_rows_and_dto(tmp_path):
    db = Database(tmp_path / "sim.db")
    ac = AcademicRepository(db)
    ac.add_subject(E.Subject("subject:al", "ALG", "Algebra", "ALG"))
    repo = AssessmentRepository(db)
    qb = QBankRepository(db)
    # Real D7 ingestion through a dict envelope. The flat extension map is
    # now inside D6 MAX_DEPTH=6 (see the roundtrip test above); this test
    # still uses the dict envelope because answer_spec.quantities is itself
    # a list of dicts that overflows the canonical *string* writer -- a
    # separate, pre-existing D6 depth path (see the report/docs).
    q = _question(qid="question:demo:q:00001", ext=_ext())
    bank = QB.Bank(bank_id="bank:demo", title="Demo", content_version=1,
                   questions=(q,))
    envelope = {
        "bank": QB.bank_to_dict(bank),
        "integrity": {"digest": QB.bank_digest(bank), "schema": QB.SCHEMA_TAG},
        "schema": QB.SCHEMA_TAG,
        "schema_version": QB.SCHEMA_VERSION,
    }
    report = BankIngestionService(
        ac, PersonalRepository(db), qb).ingest(envelope, now_ms=MS)
    assert report.outcome == "create" and report.verified is True
    asmt = Assessment(
        stable_id="assessment:al:as:00001", subject_id="subject:al",
        title="T",
        items=(AssessmentItem("i1", "question:demo:q:00001",
                              "topic:al:t01", Decimal("2.0")),),
        attempts_allowed=2, policy=GradingPolicy())
    repo.save_assessment(asmt)
    svc = CorrectionService(repo, qb)
    sess = svc.create_attempt(asmt, "stu1")
    svc.prepare(sess.stable_id, asmt)
    svc.sessions.start_session(sess.stable_id, NOW)
    done = svc.submit_with_correction(
        sess.stable_id, asmt, {"i1": {"quantities": _answer()}}, NOW)

    rows = repo.get_evidence(done.stable_id)
    assert len(rows) == 1
    assert rows[0]["reason"] == "simulation_match"
    assert rows[0]["engine"] == CORRECTION_ENGINE_SIM
    assert rows[0]["is_correct"] == 1

    ev = svc.build_evidence(done.stable_id)
    assert isinstance(ev.items[0], ItemEvidence)
    assert ev.items[0].reason == "simulation_match"
    assert ev.items[0].engine == CORRECTION_ENGINE_SIM
    assert ev.items[0].is_correct is True


# -- security -----------------------------------------------------------------

def test_security_ast_allowlist_unchanged_and_new_module_is_pure():
    allowed = {"__future__", "dataclasses", "datetime", "decimal", "json",
               "re", "academic_core"}
    for rel in ("domain/correction.py", "application/correction.py"):
        tree = ast.parse((SRC / rel).read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods.update(x.name.split(".")[0] for x in n.names)
            elif isinstance(n, ast.ImportFrom):
                mods.add((n.module or "").split(".")[0])
        assert mods <= allowed, (rel, mods)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                assert n.func.id not in ("eval", "exec", "compile",
                                         "__import__")

    tree = ast.parse((SRC / "domain/circuit_verification.py").read_text(
        encoding="utf-8"))
    newmods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            newmods.update(x.name.split(".")[0] for x in n.names)
        elif isinstance(n, ast.ImportFrom):
            newmods.add((n.module or "").split(".")[0])
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in ("eval", "exec", "compile", "__import__",
                                     "open", "input")
    assert newmods <= {"__future__", "dataclasses", "decimal", "fractions",
                       "hashlib", "json", "re", "academic_core"}, newmods


def test_comment_text_is_inert_and_never_executed():
    # "* __import__(...)" is a comment: inert text, never executed.
    hostile = _question(netlist="* __import__('os').system('x')\n" + DIVIDER,
                        ext=_ext())
    v = correct_answer(hostile, {"quantities": _answer()})
    assert (v.is_correct, v.reason) == (True, "simulation_match")


# -- rule 11: one published official exercise --------------------------------

def test_official_mit_6_003_hw4_p6_divider_through_verifier():
    """MIT OCW 6.003 (Fall 2011) HW4 P6(a)(b), official solution sol04.pdf.

    Printed: vo = vi*R2*R3/(R1*R2 + R1*R3 + R2*R3) and, for
    R1=4, R2=12, R3=6 ohm, vi=10 V, vo = vi/2 = 5 V. The three parallel
    branches are encoded as R2=12 and R3=6 from node o to ground. The official
    answer (5 V) is the expected value; it is NOT read from the engine.
    """
    net = "V1 a 0 DC 10\nR1 a o 4\nR2 o 0 12\nR3 o 0 6\n.end\n"
    o = _outcome(netlist=net, answer=_answer("5", "V"))
    assert o.verdict == "match"
    assert o.expected == (("vout", "V(o)", "5", "5", True),)
    # Independent hand oracle: 10 * (12*6/(12+6)) / (4 + 12*6/(12+6)) = 5.
    assert 10 * (72 / 18) / (4 + 72 / 18) == 5.0
