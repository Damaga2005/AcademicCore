"""SIG-GAP-03 (2026-12-20, fourth pass): value coverage of the SignalsLab
primary actions, by input domain.

test_signals_ui_value_audit.py sweeps every primary action (``_run_*``) at
its minimum, its maximum and three seeded random points. This file states
what part of the input space is covered exhaustively and what part only by
classes:

1. Discrete choices, exhaustive. For every action, the full Cartesian product
   of the values of the combo boxes and check boxes it reads (160 runs over
   the 21 actions), with the spin boxes at their defaults.
2. Integer spin boxes, exhaustive one at a time. Every value of every integer
   spin box an action reads, the other inputs at their defaults (441 runs).
   Exception, stated and pinned: ``spin_trs_syms`` (100..2000, 1901 values,
   about 0.1 s per run) is run on its first and last 64 values and on every
   multiple of 25 in between (199 values), not on all 1901.
3. Real-valued spin boxes, by classes. They hold 10^d·(max-min)+1 values each,
   so they are not enumerated. Each one is split into boundary classes: min,
   min+step, default, midpoint, max-step, max. A pairwise covering array over
   all the inputs of the action, with combos and check boxes at all their
   values and integer spin boxes at {min, default, max}, runs every pair of
   class representatives of two inputs at least once. The array is built
   greedily and checked against the full list of pairs before it runs.

The invariants checked on every run are those of the value audit: no
uncaught exception, no traceback in any report text, the run-time types of
the U/I arithmetic categories, and the EN stimulus intents.

What this does not establish: (1) and (2) are exhaustive inside the stated
finite domain (the discrete choices with spin boxes at their defaults, and
each integer spin box with the rest at their defaults). They do not cover
the joint product of every input. (3) is class coverage: a fault that needs
a real value that is not a class representative, or a combination of three
or more specific values, is not excluded. The checks are freedom from
failure and the stated invariants; the meaning of the outputs is covered by
the engine and rule-11 suites.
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

#: integer spin boxes too costly to enumerate in full: name -> values run
STRATIFIED_INT = {
    "spin_trs_syms": lambda lo, hi: sorted(set(range(lo, lo + 64)) | set(range(hi - 63, hi + 1))
                                           | {v for v in range(lo, hi + 1) if v % 25 == 0}),
}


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


# --- 1. discrete choices: full Cartesian product ------------------------------

def test_discrete_choices_exhaustive(qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    total = 0
    for action in sorted(h.actions):
        ins = h.inputs(action)
        axes = []
        for n, w in ins.items():
            k = _kind(w)
            if k == "combo":
                axes.append([(n, i) for i in range(w.count())])
            elif k == "check":
                axes.append([(n, False), (n, True)])
        for combo in itertools.product(*axes):
            h.run(action, dict(combo))
            total += 1
    assert total == h.runs == 160
    h.finish()


# --- 2. integer spin boxes: every value, one at a time ------------------------

def test_integer_spins_every_value(qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    plan = {}
    for action in sorted(h.actions):
        for n, w in h.inputs(action).items():
            if _kind(w) == "int":
                lo, hi = w.minimum(), w.maximum()
                plan[(action, n)] = STRATIFIED_INT[n](lo, hi) if n in STRATIFIED_INT else list(range(lo, hi + 1))
    for (action, n), vals in plan.items():
        for v in vals:
            h.run(action, {n: v})
    exhaustive = sum(len(v) for (a, n), v in plan.items() if n not in STRATIFIED_INT)
    assert exhaustive == 441 and h.runs == 441 + 199
    assert set(n for _a, n in plan) >= set(STRATIFIED_INT)
    h.finish()


# --- 3. real spin boxes: pairwise coverage of boundary classes ----------------

def all_pairs(axes):
    """Every pair (i, a), (j, b), i < j, of values of two different axes."""
    return {((i, a), (j, b)) for i, j in itertools.combinations(range(len(axes)), 2)
            for a in range(len(axes[i])) for b in range(len(axes[j]))}


def pairs_of(row):
    return {((i, row[i]), (j, row[j])) for i, j in itertools.combinations(range(len(row)), 2)}


def pairwise_rows(axes):
    """Greedy covering array: rows of value indices covering ``all_pairs``."""
    if len(axes) < 2:
        return [(a,) for a in range(len(axes[0]))] if axes else []
    todo = all_pairs(axes)
    rows = []
    while todo:
        (i, a), (j, b) = min(todo)
        row = [None] * len(axes)
        row[i], row[j] = a, b
        for k in range(len(axes)):
            if row[k] is None:
                row[k] = max(range(len(axes[k])), key=lambda v: sum(
                    ((min(k, m), v if k < m else row[m]), (max(k, m), row[m] if k < m else v)) in todo
                    for m in range(len(axes)) if row[m] is not None and m != k))
        rows.append(tuple(row))
        todo -= pairs_of(row)
    return rows


def test_pairwise_generator_covers_every_pair_and_the_check_detects_a_gap():
    axes = [[0, 1, 2], [0, 1], [0, 1, 2, 3], [0, 1, 2, 3, 4, 5]]
    rows = pairwise_rows(axes)
    covered = set().union(*(pairs_of(r) for r in rows))
    assert covered == all_pairs(axes)
    assert len(rows) < math.prod(len(a) for a in axes)  # a real reduction from 144
    assert len(rows) >= 6 * 4  # lower bound: the two largest axes
    covered_minus = set().union(*(pairs_of(r) for r in rows[:-1]))
    assert covered_minus != all_pairs(axes)  # dropping a row leaves a pair uncovered


def test_real_inputs_pairwise_over_boundary_classes(qapp, isolated_theme, monkeypatch, tmp_path):
    h = Harness(qapp, monkeypatch, tmp_path)
    n_rows = n_pairs = n_real = 0
    for action in sorted(h.actions):
        ins = h.inputs(action)
        names, axes = [], []
        for n, w in ins.items():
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
            h.run(action, {})
            continue
        rows = pairwise_rows([list(range(len(a))) for a in axes])
        assert set().union(*(pairs_of(r) for r in rows)) == all_pairs(axes) if len(axes) > 1 else True
        n_pairs += len(all_pairs(axes)) if len(axes) > 1 else 0
        for r in rows:
            h.run(action, {n: axes[i][r[i]] for i, n in enumerate(names)})
            n_rows += 1
    assert n_real == 56
    assert n_rows > 0 and n_pairs > 0
    h.finish()
