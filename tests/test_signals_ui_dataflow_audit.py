"""SIG-GAP-03 (2026-12-20): data-flow audit of the SignalsLab tabs and widgets.

Closes four limits of the static checks in test_signals_ui_tab_catalogue.py:

1. Cross-method flow. ``signals_ui_audit.flow_analysis`` takes the 20 mixins
   as one class and follows local names, ``self.x`` attributes, method return
   values and parameters. No value shown as text (f-string field, str()/format()
   argument, %-operand, text-setter argument) may derive from tab arithmetic
   other than unit scaling (U) or index arithmetic (I). The EN/DR split is
   decided by the same flow: EN reaches engine input, DR does not.
2. Integer rule. Each I expression is checked in its method (its names must
   be loop/comprehension targets or integers read from a spin box, ``len`` or
   ``int``) and at run time (its value must be an int, list or str).
3. Run-time coverage. The instrumented run executes every statement of every
   method of the 20 mixins (docstrings aside); a statement that no action
   reaches fails the test.
4. Widgets. The Signals plot widgets import no domain function or engine class
   (only data types) and, during the run, call only methods of result objects;
   the spectrum, FDM band and quantizer-staircase computations moved to the
   engine have independent oracles below.

What this does not establish: that the actions exercise every *value* (inputs
other than the ones in ``ACTIONS``); the meaning of an EN value (a stimulus
can be wrong for the lesson and still reach the engine); widget drawing
arithmetic (pixel geometry) is not inventoried.
"""
from __future__ import annotations

import ast
import importlib.util
import math
import uuid
from pathlib import Path

import numpy as np
import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_catalogue", ROOT / "tests" / "test_signals_ui_tab_catalogue.py")
CAT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CAT)


def _ok(b) -> bool:
    return CAT._is_unit_scaling(b) or CAT._is_index_or_assembly(b)


@pytest.fixture(scope="module")
def flow():
    return A.flow_analysis(_ok, CAT.DOMAIN_TYPES)


@pytest.fixture
def isolated_theme(monkeypatch):
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    yield T
    st = QSettings(T.ORG, T.APP)
    st.clear()
    st.sync()


@pytest.fixture
def run(qapp, isolated_theme, monkeypatch, tmp_path):
    return A.instrumented_run(qapp, monkeypatch, tmp_path)


# --- 1. cross-method flow ----------------------------------------------------


def test_no_shown_value_derives_from_tab_arithmetic_across_methods(flow):
    violations, _ = flow
    assert violations == []


def test_engine_reach_decides_en_and_dr(flow):
    _, reaches = flow
    assert set(reaches) == set(CAT.ARITHMETIC_INVENTORY)
    for key, (_, cat) in CAT.ARITHMETIC_INVENTORY.items():
        if cat == "EN":
            assert reaches[key], (key, "labelled EN but never reaches engine input")
        elif cat == "DR":
            assert not reaches[key], (key, "labelled DR but reaches engine input")


def _fake_flow(tmp_path, monkeypatch, body):
    mod = tmp_path / "zz_fake_tab.py"
    mod.write_text(body, encoding="utf-8")
    monkeypatch.setattr(A, "UI", tmp_path)
    monkeypatch.setattr(A, "TAB_MODULES", ["zz_fake_tab"])
    return A.flow_analysis(_ok, {"Tone"})


def test_flow_follows_attributes_returns_and_parameters(tmp_path, monkeypatch):
    """Negative controls: each way of carrying a tab-computed definition to a
    report across methods is caught; unit scaling of an engine value is not."""
    violations, reaches = _fake_flow(tmp_path, monkeypatch, (
        "class M:\n"
        "    def a(self, fs):\n"
        "        self.cut = fs / 2\n"
        "    def b(self):\n"
        "        self.lbl.setText(f'{self.cut:.1f} Hz')\n"
        "    def period(self, f0):\n"
        "        return 1.0 / f0\n"
        "    def c(self, f0):\n"
        "        return f'{self.period(f0) * 1000:.2f} ms'\n"
        "    def d(self, f0):\n"
        "        self.show(2.0 / f0)\n"
        "    def show(self, t):\n"
        "        self.txt.setHtml('<b>%.3f</b>' % t)\n"
        "    def e(self):\n"
        "        r = self.svc.evaluate(self.spin.value() * 1000.0)\n"
        "        self.txt.setHtml(f'{r.delay_s * 1e6:.1f} us {len(r.x) + 1}')\n"
        "    def g(self, fs):\n"
        "        grid = [k * 0.5 / fs for k in range(10)]\n"
        "        self.plot.set_curve(grid)\n"
        "    def h(self, fs):\n"
        "        step = 1.0 / fs\n"
        "        self.svc.analyse(step)\n"))
    where = {v[1] for v in violations}
    assert {"b", "c", "show"} <= where, violations
    assert "e" not in where
    assert reaches[("zz_fake", "1.0 / fs")] is True
    assert reaches[("zz_fake", "k * 0.5 / fs")] is False


# --- 2. integer rule, in context and at run time ----------------------------


def _for_targets(fn) -> set[str]:
    out = set()
    for n in ast.walk(fn):
        if isinstance(n, (ast.For, ast.comprehension)):
            out |= {x.id for x in ast.walk(n.target) if isinstance(x, ast.Name)}
    return out


def _int_sources(fn) -> set[str]:
    """Names assigned from int(...), len(...) or a spin box .value()/.currentIndex().
    (Parameters annotated ``int`` count too: see the caller.)"""
    out = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            f = n.value.func
            if (isinstance(f, ast.Name) and f.id in ("int", "len")) or (
                    isinstance(f, ast.Attribute) and f.attr in ("currentIndex", "value")
                    and isinstance(f.value, ast.Attribute) and f.value.attr.startswith(("spin_", "combo_"))):
                out |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return out


def _occurrences():
    for name, ms in A.load_methods().items():
        for m in ms:
            for n in ast.walk(m.fn):
                if A.is_arith(n):
                    yield m, n


def test_index_expressions_use_only_index_like_names():
    checked = 0
    for m, n in _occurrences():
        key = (m.module[:-4], A.seg_of(m.src, n))
        if CAT.ARITHMETIC_INVENTORY.get(key, (0, ""))[1] != "I":
            continue
        leaves = [x for x in ast.walk(n) if isinstance(x, ast.Name)]
        if any(isinstance(x, (ast.List, ast.ListComp, ast.JoinedStr)) for x in ast.walk(n)) or "join" in key[1]:
            continue  # list/string assembly: checked by type at run time
        int_params = {a.arg for a in m.fn.args.args
                      if isinstance(a.annotation, ast.Name) and a.annotation.id == "int"}
        allowed = _for_targets(m.fn) | _int_sources(m.fn) | int_params | {"len", "int"}
        bad = [x.id for x in leaves if x.id not in allowed and not _is_call_receiver(n, x)]
        assert not bad, (key, bad)
        checked += 1
    assert checked >= 10


def _is_call_receiver(root, name) -> bool:
    """``ctrl_lay`` in ``ctrl_lay.indexOf(btn)`` or ``res`` in ``res.n_ini``:
    an object whose integer attribute/method result is used (type-checked at
    run time)."""
    for x in ast.walk(root):
        if isinstance(x, ast.Attribute) and x.value is name:
            return True
        if isinstance(x, ast.Call) and name in getattr(x, "args", []):
            return True
    return False


def test_runtime_types_match_the_categories(run):
    types = run["types"]
    assert set(types) == set(CAT.ARITHMETIC_INVENTORY), set(CAT.ARITHMETIC_INVENTORY) ^ set(types)
    for key, (_, cat) in CAT.ARITHMETIC_INVENTORY.items():
        if cat == "I":
            assert types[key] <= {"int", "list", "str"}, (key, types[key])
        elif cat == "U":
            assert types[key] <= {"float", "int"}, (key, types[key])


# --- 3. run-time coverage of every statement --------------------------------


def _statement_lines(module: str) -> dict[int, str]:
    src = (A.UI / f"{module}.py").read_text(encoding="utf-8")
    lines = src.splitlines()
    out = {}
    for fn in [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)]:
        for n in ast.walk(fn):
            if not isinstance(n, ast.stmt) or n is fn or isinstance(n, ast.FunctionDef):
                continue
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                continue  # docstring
            out[n.lineno] = " ".join(lines[n.lineno - 1].split())
    return out


def test_every_tab_statement_runs_and_every_call_is_delegated(run):
    """The run-time delegation check is only as wide as what runs: here every
    statement of every method of the 20 mixins runs at least once (primary
    actions, ACTIONS, fault injection on the service, cancelled dialogs,
    bare-instance guards)."""
    missing = {}
    total = 0
    for module in A.TAB_MODULES:
        stmts = _statement_lines(module)
        total += len(stmts)
        ran = run["lines"].get(str(A.UI / f"{module}.py"), set())
        miss = {ln: s for ln, s in stmts.items() if ln not in ran}
        if miss:
            missing[module] = miss
    assert not missing, missing
    assert total > 1500
    CAT._assert_only_result_methods({c for c in run["calls"] if not c[2].endswith("_plots.py")})


def test_coverage_check_sees_an_unreached_branch(qapp, isolated_theme, monkeypatch, tmp_path):
    """Negative control: dropping one action leaves its branch unexecuted and
    the coverage check reports it."""
    monkeypatch.setattr(A, "ACTIONS", [a for a in A.ACTIONS if a[0] != "Fa <= Fp"])
    r = A.instrumented_run(qapp, monkeypatch, tmp_path)
    ran = r["lines"][str(A.UI / "filter_design_tab.py")]
    stmts = _statement_lines("filter_design_tab")
    assert any("Fa debe ser mayor que Fp" in s and ln not in ran for ln, s in stmts.items())


# --- 4. widgets ---------------------------------------------------------------


def test_signals_widgets_import_only_domain_data_types():
    import dataclasses
    import enum

    widgets = A.signals_widget_modules()
    assert len(widgets) >= 35
    for module in widgets:
        tree = ast.parse((A.UI / f"{module}.py").read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("academic_core.domain"):
                mod = importlib.import_module(n.module)
                for a in n.names:
                    obj = getattr(mod, a.name)
                    assert isinstance(obj, type) and (issubclass(obj, (enum.Enum, Exception))
                                                      or dataclasses.is_dataclass(obj)), (module, a.name)


def test_widgets_call_only_result_methods_at_run_time(run):
    widget_calls = {c for c in run["calls"] if c[2][:-3] in A.signals_widget_modules()}
    assert widget_calls, "no widget call into the domain was seen: the check would be vacuous"
    CAT._assert_only_result_methods(widget_calls)


def test_widgets_have_no_dynamic_import_or_eval():
    import re

    for module in A.signals_widget_modules():
        src = (A.UI / f"{module}.py").read_text(encoding="utf-8")
        assert not re.search(r"\bimportlib\b|__import__|sys\.modules|\beval\(|\bexec\(", src), module


@pytest.mark.parametrize("n,f_bin", [(1024, 50), (1000, 37), (512, 0)])
def test_audio_spectrum_dbfs_matches_numpy(n, f_bin):
    """Oracle: NumPy rfft of the windowed buffer and the coherent-gain
    normalisation written out here (the Hann samples come from the engine's
    window table, which test_signals_windows checks separately)."""
    from academic_core.application.signals_service import SignalsService as S

    fs = 8000.0
    x = [0.8 * math.cos(2 * math.pi * f_bin * k / n) + 0.1 for k in range(n)]
    res = S.audio_spectrum_dbfs(x, fs)
    from academic_core.domain.signals.windows import WindowKind, get_window_samples

    win = np.asarray(get_window_samples(WindowKind.HANN, n))
    X = np.abs(np.fft.rfft(np.asarray(x) * win))
    amp = X / win.sum() * np.where((np.arange(len(X)) == 0) | ((n % 2 == 0) & (np.arange(len(X)) == n // 2)), 1, 2)
    ref = 20 * np.log10(np.maximum(1e-6, amp))
    assert np.allclose(res.mags_db, ref, atol=1e-9)
    assert np.allclose(res.freqs_hz, np.arange(len(X)) * fs / n)
    if f_bin:
        assert res.peak_hz == pytest.approx(f_bin * fs / n)
        # the symmetric Hann window is not exactly periodic in N: on-bin
        # amplitude reads within 1e-3 dB of the true 0.8, not exactly
        assert max(res.mags_db) == pytest.approx(20 * math.log10(0.8), abs=1e-3)


def test_audio_spectrum_dbfs_counts_nonfinite_and_rejects_bad_input():
    from academic_core.application.signals_service import SignalsService as S
    from academic_core.domain.signals.errors import SignalsError

    res = S.audio_spectrum_dbfs([0.0, float("nan"), 1.0, float("inf")] * 8, 8000.0)
    assert res.nonfinite_count == 16
    with pytest.raises(SignalsError):
        S.audio_spectrum_dbfs([0.0], 8000.0)
    with pytest.raises(SignalsError):
        S.audio_spectrum_dbfs([0.0] * 32, 0.0)


def test_fdm_band_layout_and_evaluation_rate():
    from academic_core.application.signals_service import SignalsService as S
    from academic_core.domain.signals.modulation import FDMChannel

    bands, overlaps = S.fdm_band_layout([("a", 50e3, 10e3), ("b", 65e3, 10e3), ("c", 100e3, 5e3),
                                         ("bad", 1e3, float("nan"))])
    # DSB: [fc - B, fc + B]; written out independently
    assert [(n, lo, hi) for n, lo, hi, _ in bands] == [("a", 40e3, 60e3), ("b", 55e3, 75e3), ("c", 95e3, 105e3)]
    assert overlaps == [(55e3, 60e3)]
    # bands that only touch (60 kHz edge shared) do not overlap
    assert S.fdm_band_layout([("a", 50e3, 10e3), ("b", 70e3, 10e3)])[1] == []
    ch = [FDMChannel(name="x", carrier_hz=50e3, bandwidth_hz=10e3), FDMChannel(name="y", carrier_hz=100e3, bandwidth_hz=15e3)]
    fm = S.fdm_evaluation_rate_hz(ch)
    assert fm == pytest.approx(2.5 * 115e3)
    assert S.check_fdm_overlap(ch, fm_hz=fm).is_valid
    for bad in ([], [FDMChannel(name="z", carrier_hz=float("inf"), bandwidth_hz=1.0)]):
        with pytest.raises(ValueError):
            S.fdm_evaluation_rate_hz(bad)
    with pytest.raises(ValueError):
        S.fdm_evaluation_rate_hz(ch, oversampling=1.0)


@pytest.mark.parametrize("bits,mid_tread", [(2, True), (3, False), (4, True)])
def test_quantizer_staircase_against_rounding_oracle(bits, mid_tread):
    from academic_core.application.signals_service import SignalsService as S

    v = 1.0
    delta, steps = S.quantizer_staircase(bits, v, mid_tread)
    assert delta == pytest.approx(2 * v / 2 ** bits)
    levels = [lv for _, _, lv in steps]
    assert levels == sorted(levels) and len(levels) >= 2 ** bits - 1
    assert steps[0][0] == -math.inf and steps[-1][1] == math.inf
    for (lo, hi, lv), nxt in zip(steps, steps[1:]):
        assert hi == nxt[0] == pytest.approx(0.5 * (lv + nxt[2]))
    # independent: interior levels are a uniform grid of step delta
    assert np.allclose(np.diff(levels[1:-1]), delta) if len(levels) > 3 else True


def test_matched_load_stub_adds_nothing():
    """Regression (2026-12-20): a matched load returned a zero-length stub,
    which for a shunt short stub is a short circuit. Oracle: input admittance
    of the stub, y = -j·cot(βl) (short) or j·tan(βl) (open), written here."""
    from academic_core.application.signals_service import SignalsService as S

    for topology in ("shunt", "series"):
        for stub in ("short", "open"):
            rep = S.trs_rf_single_stub(z_load=complex(50.0, 0.0), z0=50.0, f_hz=1e9, vp=2e8,
                                       topology=topology, stub_type=stub)
            sol = rep.solutions[0]
            bl = 2 * math.pi * sol.stub_length_lambda
            if topology == "shunt":  # normalised stub admittance must be 0
                y = abs(1 / math.tan(bl)) if stub == "short" else abs(math.tan(bl))
                assert y < 1e-12, (topology, stub, sol.stub_length_lambda)
            else:  # normalised stub impedance must be 0: z = j·tan(βl) (short), -j·cot(βl) (open)
                z = abs(math.tan(bl)) if stub == "short" else abs(1 / math.tan(bl))
                assert z < 1e-12, (topology, stub, sol.stub_length_lambda)
            assert sol.stub_length_m == pytest.approx(sol.stub_length_lambda * rep.wavelength_m)
