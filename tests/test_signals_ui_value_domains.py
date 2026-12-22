"""SIG-GAP-03 (2026-12-20, fourth and fifth passes): value coverage of the
SignalsLab primary actions, by input domain.

test_signals_ui_value_audit.py sweeps every primary action (``_run_*``) at
its minimum, its maximum and three seeded random points. This file states
what part of the input space is covered exhaustively and what part only by
classes:

1. Discrete choices, exhaustive. For every action, the full Cartesian product
   of the values of the combo boxes and check boxes it reads (160 runs over
   the 21 actions), with the spin boxes at their defaults.
2. Integer spin boxes, exhaustive one at a time. Every value of every integer
   spin box an action reads, the other inputs at their defaults: 441 values
   of the small ones plus all 1901 values of ``spin_trs_syms`` (100..2000).
2b. Real spin boxes with at most ``REAL_ENUM_MAX`` (300) representable values
   (min + k·10^-decimals), exhaustive one at a time: 8 inputs, 1009 runs.
3. Every real spin box, by classes. The larger ones hold up to 2·10^7 values
   each (71.6 million over the 56 real inputs), so they are not enumerated.
   Each one is split into boundary classes: min, min+step, default,
   midpoint, max-step, max. A 3-way covering array over all the inputs of the
   action, with combos and check boxes at all their values and integer spin
   boxes at {min, default, max}, runs every triple (hence every pair) of
   class representatives of three inputs at least once (3543 runs). The
   array is built greedily and checked against the full list of triples
   before it runs.

The invariants checked on every run are those of the value audit: no
uncaught exception, no traceback in any report text, the run-time types of
the U/I arithmetic categories, and the EN stimulus intents.

What this does not establish: (1), (2) and (2b) are exhaustive inside the
stated finite domain (one input varied, the rest at their defaults, or the
discrete product with the spins at their defaults). They do not cover the
joint product of every input. (3) is class coverage: a fault that needs a
real value that is not a class representative (in the 48 real inputs with
more than 300 values), or a combination of four or more specific values, is
not excluded. The checks are freedom from failure and the stated
invariants; the meaning of the outputs is covered by the engine and rule-11
suites.
"""
from __future__ import annotations

import importlib.util
import itertools
import math
from pathlib import Path

import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


VA = _load("_value_audit_d", "test_signals_ui_value_audit.py")
CAT = VA.CAT
isolated_theme = VA.isolated_theme  # pytest fixture

#: real spin boxes with at most this many representable values are enumerated
#: in full (one at a time); the larger ones are covered by classes only
REAL_ENUM_MAX = 300


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class Harness:
    """Instrumented panel; ``run`` applies a setting, runs the action, checks the invariants."""

    def __init__(self, qapp, monkeypatch, tmp_path):
        from PySide6.QtWidgets import QLabel, QPlainTextEdit, QTextEdit

        self.qapp = qapp
        self.record: dict = {}
        A.install_instrumented_mixins(monkeypatch, self.record)
        A._patch_io(monkeypatch, tmp_path, [])
        from academic_core.ui.signals_lab import SignalsLabPanel

        self.panel = SignalsLabPanel()
        self.panel.resize(1200, 800)
        self.panel.show()
        qapp.processEvents()
        self.texts = [w for cls in (QTextEdit, QPlainTextEdit, QLabel) for w in self.panel.findChildren(cls)]
        self.record.setdefault("__values__", {}).clear()  # start-up runs are the value audit's business
        self.actions = VA.primary_actions()
        self.defaults = {}
        for ins in self.actions.values():
            for n in ins:
                w = getattr(self.panel, n, None)
                if w is not None and n not in self.defaults:
                    self.defaults[n] = self._get(w)
        self.runs = 0
        self.seconds: dict = {}  # time spent per action (reported with -s)

    @staticmethod
    def _get(w):
        from PySide6.QtWidgets import QAbstractButton, QComboBox, QDoubleSpinBox, QSpinBox

        if isinstance(w, (QSpinBox, QDoubleSpinBox)):
            return w.value()
        if isinstance(w, QComboBox):
            return w.currentIndex()
        if isinstance(w, QAbstractButton) and w.isCheckable():
            return w.isChecked()
        return None

    def _put(self, name, v):
        from PySide6.QtWidgets import QAbstractButton, QComboBox, QDoubleSpinBox, QSpinBox

        w = getattr(self.panel, name)
        if isinstance(w, (QSpinBox, QDoubleSpinBox)):
            w.setValue(v)
            assert math.isclose(w.value(), v, rel_tol=0, abs_tol=10 ** -getattr(w, "decimals", lambda: 0)() / 2 + 1e-12), \
                (name, v, w.value())
        elif isinstance(w, QComboBox):
            w.setCurrentIndex(v)
            assert w.currentIndex() == v
        elif isinstance(w, QAbstractButton):
            w.setChecked(v)

    def inputs(self, action):
        """{name: widget} of the input widgets ``action`` reads that exist on the panel."""
        return {n: getattr(self.panel, n) for n in sorted(self.actions[action]) if hasattr(self.panel, n)}

    def run(self, action, setting):
        # each input once: the setting, else its default (setting a widget may
        # fire the tab's live-update slots, which run too and are checked too)
        target = {n: self.defaults.get(n) for n in self.inputs(action)}
        target.update(setting)
        for n, v in target.items():
            if v is not None:
                self._put(n, v)
        import time

        t0 = time.perf_counter()
        try:
            getattr(self.panel, action)()
        except Exception as exc:  # pragma: no cover - the message is the point
            pytest.fail(f"{action} {setting}: uncaught {type(exc).__name__}: {exc}")
        self.qapp.processEvents()
        self.seconds[action] = self.seconds.get(action, 0.0) + time.perf_counter() - t0
        for t in self.texts:
            body = t.toPlainText() if hasattr(t, "toPlainText") else t.text()
            assert "Traceback" not in body, (action, setting)
        # EN intents on the values of this run alone (the recorder keeps at most VALUE_CAP
        # values per expression: a capped list could end mid-stimulus, so a full one fails)
        values = self.record.setdefault("__values__", {})
        full = [k for k, vs in values.items() if len(vs) >= A.VALUE_CAP]
        assert full == [], (action, setting, full)
        bad = [b for b in VA._check_intents(values) if b[-1] != "never ran"]
        assert bad == [], (action, setting, bad)
        values.clear()
        self.runs += 1

    def finish(self):
        self.record.pop("__values__", None)
        print("seconds per action:", sorted(((round(v, 1), k) for k, v in self.seconds.items()), reverse=True)[:6])
        for key, (_, cat) in CAT.ARITHMETIC_INVENTORY.items():
            if key not in self.record:
                continue
            if cat == "I":
                assert self.record[key] <= {"int", "list", "str"}, (key, self.record[key])
            elif cat == "U":
                assert self.record[key] <= {"float", "int"}, (key, self.record[key])
        self.panel.close()
        self.panel.deleteLater()


def _kind(w):
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QDoubleSpinBox, QSpinBox

    if isinstance(w, QComboBox):
        return "combo"
    if isinstance(w, QSpinBox):
        return "int"
    if isinstance(w, QDoubleSpinBox):
        return "real"
    if isinstance(w, QAbstractButton) and w.isCheckable():
        return "check"
    return "other"


def real_classes(w, default):
    lo, hi, step = w.minimum(), w.maximum(), max(w.singleStep(), 10 ** -w.decimals())
    vals = [lo, min(hi, lo + step), default, round((lo + hi) / 2, w.decimals()), max(lo, hi - step), hi]
    return sorted(set(vals))


# Each block below is a plan (the settings of one action) plus a test per action,
# so that pytest-xdist can spread the actions over its workers. The totals of
# every plan are asserted once, without running anything, in test_plan_totals.

ACTIONS = sorted(VA.primary_actions())


def all_tuples(axes, t):
    """Every t-tuple ((i1, a1), ..., (it, at)), i1 < ... < it, of values of t different axes."""
    return {tuple(zip(c, v)) for c in itertools.combinations(range(len(axes)), t)
            for v in itertools.product(*(range(len(axes[i])) for i in c))}


def tuples_of(row, t):
    return {tuple((i, row[i]) for i in c) for c in itertools.combinations(range(len(row)), t)}


def covering_rows(axes, t):
    """Greedy t-way covering array: rows of value indices covering ``all_tuples(axes, t)``.
    With fewer than t axes it is their full product."""
    if len(axes) < t:
        return list(itertools.product(*(range(len(a)) for a in axes)))
    todo = all_tuples(axes, t)
    rows = []
    while todo:
        row = [None] * len(axes)
        for i, a in min(todo):
            row[i] = a
        for k in range(len(axes)):
            if row[k] is not None:
                continue
            fixed = [m for m in range(len(axes)) if row[m] is not None]

            def gain(v):
                row[k] = v
                return sum(tuple((m, row[m]) for m in sorted(c + (k,))) in todo
                           for c in itertools.combinations(fixed, t - 1))
            row[k] = max(range(len(axes[k])), key=gain)
        rows.append(tuple(row))
        todo -= tuples_of(row, t)
    return rows


def all_pairs(axes):
    return all_tuples(axes, 2)


def pairs_of(row):
    return tuples_of(row, 2)


# --- 1. discrete choices: full Cartesian product ------------------------------

def discrete_plan(h, action):
    axes = []
    for n, w in h.inputs(action).items():
        k = _kind(w)
        if k == "combo":
            axes.append([(n, i) for i in range(w.count())])
        elif k == "check":
            axes.append([(n, False), (n, True)])
    return [dict(combo) for combo in itertools.product(*axes)]


# --- 2. integer spin boxes: every value, one at a time ------------------------

def integer_plan(h, action):
    return [{n: v} for n, w in h.inputs(action).items() if _kind(w) == "int"
            for v in range(w.minimum(), w.maximum() + 1)]


# --- 2b. small real spin boxes: every representable value, one at a time -------

def real_count(w):
    """How many values a QDoubleSpinBox can hold: min + k·10^-decimals."""
    return round((w.maximum() - w.minimum()) / 10 ** -w.decimals()) + 1


def real_values(w):
    """Every value a QDoubleSpinBox can hold (only built for the small ones: the large have millions)."""
    lo, decimals, q = w.minimum(), w.decimals(), 10 ** -w.decimals()
    return [round(lo + k * q, decimals) for k in range(real_count(w))]


def small_real_plan(h, action):
    plan = []
    for n, w in h.inputs(action).items():
        if _kind(w) != "real":
            continue
        lo, decimals, count = w.minimum(), w.decimals(), real_count(w)
        assert round(lo, decimals) == lo
        assert abs(round(lo + (count - 1) * 10 ** -decimals, decimals) - w.maximum()) < 1e-9
        if count <= REAL_ENUM_MAX:
            plan += [{n: v} for v in real_values(w)]
    return plan


# --- 3. real spin boxes: 3-way coverage of boundary classes -------------------

@pytest.mark.parametrize("t", [2, 3])
def test_covering_generator_covers_every_tuple_and_the_check_detects_a_gap(t):
    axes = [[0, 1, 2], [0, 1], [0, 1, 2, 3], [0, 1, 2, 3, 4, 5], [0, 1, 2]]
    rows = covering_rows(axes, t)
    covered = set().union(*(tuples_of(r, t) for r in rows))
    assert covered == all_tuples(axes, t)
    assert len(rows) < math.prod(len(a) for a in axes)  # a real reduction from 432
    big = sorted((len(a) for a in axes), reverse=True)[:t]
    assert len(rows) >= math.prod(big)  # lower bound: the t largest axes
    assert set().union(*(tuples_of(r, t) for r in rows[:-1])) != all_tuples(axes, t)  # every row is needed
    # t-way coverage implies (t-1)-way coverage
    assert set().union(*(tuples_of(r, t - 1) for r in rows)) == all_tuples(axes, t - 1)


def class_plan(h, action):
    """(settings, number of triples covered, number of real inputs) of one action."""
    names, axes, n_real = [], [], 0
    for n, w in h.inputs(action).items():
        k = _kind(w)
        if k == "combo":
            axes.append(list(range(w.count())))
        elif k == "check":
            axes.append([False, True])
        elif k == "int":
            axes.append(sorted({w.minimum(), h.defaults[n], w.maximum()}))
        elif k == "real":
            axes.append(real_classes(w, h.defaults[n]))
            n_real += 1
        else:
            continue
        names.append(n)
    if not axes:
        return [{}], 0, n_real
    idx = [list(range(len(a))) for a in axes]
    rows = covering_rows(idx, 3)
    triples = 0
    if len(axes) >= 3:
        assert set().union(*(tuples_of(r, 3) for r in rows)) == all_tuples(idx, 3)
        triples = len(all_tuples(idx, 3))
    else:
        assert sorted(rows) == sorted(itertools.product(*idx))  # full product
    return [{n: axes[i][r[i]] for i, n in enumerate(names)} for r in rows], triples, n_real


def test_plan_totals(qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    assert sorted(h.actions) == ACTIONS
    assert sum(len(discrete_plan(h, a)) for a in ACTIONS) == 160
    # 441 values of the small integer spins + all 1901 of spin_trs_syms (100..2000)
    assert sum(len(integer_plan(h, a)) for a in ACTIONS) == 441 + 1901
    assert any("spin_trs_syms" in setting for a in ACTIONS for setting in integer_plan(h, a))
    small = [(a, setting) for a in ACTIONS for setting in small_real_plan(h, a)]
    assert len(small) == 1009
    names = sorted({n for _a, setting in small for n in setting})
    assert names == ["spin_fa", "spin_fp", "spin_stoch_a", "spin_stoch_sigma", "spin_sync_cfo", "spin_trs_alpha",
                     "spin_trs_vf", "spin_wiener_mu"]
    large = {(a, n) for a in ACTIONS for n, w in h.inputs(a).items()
             if _kind(w) == "real" and real_count(w) > REAL_ENUM_MAX}
    assert len({(a, n) for a, setting in small for n in setting}) + len(large) == 56  # every real input
    classes = [class_plan(h, a) for a in ACTIONS]
    assert sum(c[2] for c in classes) == 56
    assert sum(len(c[0]) for c in classes if c[0] != [{}]) == 3545 - 2
    assert sum(c[0] == [{}] for c in classes) == 2  # the two actions without inputs run once each
    assert sum(c[1] for c in classes) > 0
    h.finish()


def _run_plan(h, action, settings):
    for setting in settings:
        h.run(action, setting)
    assert h.runs == len(settings)
    h.finish()


@pytest.mark.parametrize("action", ACTIONS)
def test_discrete_choices_exhaustive(action, qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    _run_plan(h, action, discrete_plan(h, action))


@pytest.mark.parametrize("action", ACTIONS)
def test_integer_spins_every_value(action, qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    _run_plan(h, action, integer_plan(h, action))


@pytest.mark.parametrize("action", ACTIONS)
def test_small_real_spins_every_value(action, qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    _run_plan(h, action, small_real_plan(h, action))


@pytest.mark.parametrize("action", ACTIONS)
def test_real_inputs_three_way_over_boundary_classes(action, qapp, isolated_theme, monkeypatch, tmp_path):
    """Every triple of class representatives of three different inputs of an
    action (and so every pair) runs at least once."""
    h = Harness(qapp, monkeypatch, tmp_path)
    _run_plan(h, action, class_plan(h, action)[0])
