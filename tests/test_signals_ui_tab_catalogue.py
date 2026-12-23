"""SIG-GAP-03: the canonical SignalsLab tab catalogue matches the code, the
tabs delegate every computation to ``SignalsService``, every arithmetic
expression left in a tab is inventoried and classified, and the reports are
styled by theme classes with WCAG contrast in the 8 theme variants.

``docs/labs/SIGNALS_UI_TABS.md`` is compared against the AST of
``ui/signals_lab.py`` and the 20 tab mixins (labels, order, builder, actions,
mixins, service methods, domain types). What the static checks establish:

* the only names a tab imports from ``academic_core.domain`` are data types
  (enums, dataclasses, exceptions) of a fixed whitelist: no domain function or
  engine class is reachable from a tab except through ``self.svc``;
* no ``math``/``cmath`` call outside a 4-call allowlist, no NumPy/SciPy;
* every arithmetic ``BinOp`` in the tab mixins (82 distinct expressions, 91 occurrences) equals the
  inventory below, each with a category; a new or changed expression fails
  until it is classified here;
* each category label holds by a mechanical rule independent of the label, and
  no number shown in a report comes from tab arithmetic other than
  power-of-ten scaling or integer index arithmetic (taint check per method);
* at run time no tab calls a domain module-level function or builds a domain
  engine object directly (profiler over every primary and secondary action).
"""
from __future__ import annotations

import ast
import math
import sys
import threading
import re
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "src" / "academic_core" / "ui"
DOC = ROOT / "docs" / "labs" / "SIGNALS_UI_TABS.md"

#: Data types a tab may import from the domain (to build inputs and read
#: results); test_tab_domain_imports_are_data_types_only checks each really is
#: an Enum, a dataclass or an exception.
DOMAIN_TYPES = {
    "Axis", "Signal", "SignalKind", "SignalsError", "FilterType", "WindowKind", "DitherKind",
    "SmoothingWindow", "WaveformPreset", "ModulationKind", "ChannelImpairments", "MappingScheme",
    "LineCodeType", "LinkBudgetParameters", "StageNoise", "SParameterSweep", "SingleStubReport",
    "StubSolution", "FDMChannel", "Tone", "FixedPointFormat",
}

#: Every arithmetic expression (outermost BinOp, string concatenation excluded)
#: in the tab mixins: (module, source) -> (count, category).
#: U = power-of-ten scaling of one quantity (unit conversion, %);
#: I = integer index/count arithmetic or list/string assembly;
#: EN = engine input (grid, range, sample period, seeded stimulus): reaches an
#:      argument of a self.svc call or of a domain data-type constructor and is
#:      never shown as a number;
#: DR = drawing only: never shown, never reaches the engine.
#: Every label is decided by rules that do not read the label:
#: test_arithmetic_categories_hold_mechanically (shape, display) here and
#: test_signals_ui_dataflow_audit.py (cross-method flow, engine reach, runtime types).
ARITHMETIC_INVENTORY = {
    ('audio_effects', 'len(d_kinds) - 1'): (1, 'I'),
    ('convolution', 'i + 1'): (1, 'I'),
    ('dtmf_sequence', '1.0 / fm'): (1, 'EN'),
    ('dtmf_sequence', 'fm * (t_dur / 1000.0 + 0.05)'): (1, 'EN'),
    ('dtmf_sequence', 'self.spin_dtmf_tone_dur.value() / 1000.0'): (1, 'U'),
    ('fdm', 'c1.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c1.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'c2.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c2.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'c3.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c3.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'report.min_required_fm / 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b1.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b2.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b3.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc1.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc2.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc3.value() * 1000.0'): (1, 'U'),
    ('filter_design', 'i * 0.5 / (num_eval - 1)'): (1, 'EN'),
    ('filter_design', 'len(spec_w.F_frequencies) // 2 + 1'): (1, 'I'),
    ('fourier_synth', '-0.5 * ((i - 32) / 10.0) ** 2'): (1, 'EN'),
    ('fourier_synth', 'gabor_rep.delta_t_sec*1000'): (1, 'U'),
    ('fourier_synth', 'report.measured_peak_time_sec*1000'): (1, 'U'),
    ('fourier_synth', 'report.theoretical_peak_time_sec*1000'): (1, 'U'),
    ('fourier_synth', 't0*1000'): (1, 'U'),
    ('lti_zplane', 'i + 1'): (1, 'I'),
    ('lti_zplane', 'idx + 1'): (1, 'I'),
    ('quantization', 'len(dither_modes) - 1'): (1, 'I'),
    ('radar', '0.5 * max(r_xy)'): (1, 'DR'),
    ('radar', '1.0 / fs_hz'): (2, 'EN'),
    ('radar', '[0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20'): (1, 'EN'),
    ('radar', 'fs_khz * 1000.0'): (1, 'U'),
    ('radar', 'i % 2'): (1, 'I'),
    ('radar', 'len(rx_vals) // 2'): (1, 'EN'),  # Welch segment length (engine input), 2026-12-20
    ('radar', 'report.distance_meters/1000.0'): (1, 'U'),
    ('radar', 'report.time_delay_seconds * 1e6'): (1, 'U'),
    ('sampling', '10.0 ** -self.spin_fs.decimals()'): (1, 'EN'),
    ('sampling', '[Tone(1.0, f1)] + ([Tone(0.5, f2)] if f2 > 0 else [])'): (1, 'I'),
    ('sampling', 'ctrl_lay.indexOf(btn_eval_sampling) + 1'): (1, 'I'),
    ('sampling', 'i * (n_pts - 1) / 200.0'): (1, 'EN'),
    ('sampling', 'i + 1'): (1, 'I'),
    ('stochastic', '-half + 2 * half * k / 200'): (1, 'EN'),
    ('stochastic', '4.0 * var ** 0.5'): (1, 'EN'),
    ('stochastic', '[0.0] * 8'): (3, 'I'),
    ('stochastic', '[1.0] * 8'): (4, 'I'),
    ('stochastic', '[10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]'): (1, 'EN'),
    ('sync_sensors', '1.0 / 8000.0'): (1, 'EN'),
    ('sync_sensors', '1.0 / dt'): (1, 'EN'),
    ('sync_sensors', 'cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03))'): (1, 'EN'),
    ('transforms', '(r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256'): (1, 'EN'),
    ('trs_constellation', '-2.0 + 0.5 * k'): (1, 'EN'),
    ('trs_constellation', 'curr_html + "".join(mc_block)'): (1, 'I'),
    ('trs_eye', 'bw_min / 1000.0'): (1, 'U'),
    ('trs_eye', 'bw_nyquist / 1000.0'): (1, 'U'),
    ('trs_eye', 'len(test_bits) * 16'): (2, 'I'),
    ('trs_eye', 'rb_kbps * 1000.0'): (1, 'U'),
    ('trs_eye', 'rc_bw.symbol_period_s * 1e9'): (1, 'U'),
    ('trs_link_budget', 'self.spin_trs_bw.value() * 1e6'): (1, 'U'),
    ('trs_stub_matching', '0.5 * f_hz'): (1, 'EN'),
    ('trs_stub_matching', '1.5 * f_hz'): (1, 'EN'),
    ('trs_stub_matching', 'bw_10db / 1e6'): (1, 'U'),
    ('trs_stub_matching', 'f_dip / 1e6'): (2, 'U'),
    ('trs_stub_matching', 'f_max / 1e6'): (1, 'U'),
    ('trs_stub_matching', 'f_mhz * 1e6'): (2, 'U'),
    ('trs_stub_matching', 'f_min / 1e6'): (1, 'U'),
    ('trs_stub_matching', 'fhigh / 1e6'): (1, 'U'),
    ('trs_stub_matching', 'flow / 1e6'): (1, 'U'),
    ('trs_stub_matching', 'rep.wavelength_m * 1000.0'): (1, 'U'),
    ('trs_stub_matching', 's.distance_m * 1000.0'): (1, 'U'),
    ('trs_stub_matching', 's.stub_length_m * 1000.0'): (1, 'U'),
    ('trs_stub_matching', 'vp / 1e8'): (1, 'U'),
    ('wiener', 'L - 1'): (1, 'I'),
    ('wiener', 'L - 1 + 128'): (1, 'I'),
    ('wiener', '[[0.0, 0.0]] + [list(w) for w in traj.weight_snapshots]'): (1, 'I'),
    ('wiener', 'surf0.j_min * f'): (1, 'EN'),
    ('wiener', 'v + rng.gauss(0, 0.5)'): (1, 'EN'),
    ('sampling', 'verdict.zoh_delay_s * 1000'): (1, 'U'),
    ('trs_eye', 'p_data.eye_height_fraction_of_polar_ideal * 100'): (1, 'U'),
    ('trs_eye', 'p_data.eye_width_fraction * 100'): (1, 'U'),
    ('trs_eye', 'p_data.jitter_pp_seconds(rc_bw.symbol_period_s) * 1e12'): (1, 'U'),
    ('trs_eye', 'p_data.jitter_rms_seconds(rc_bw.symbol_period_s) * 1e12'): (1, 'U'),
}
ARITHMETIC_CATEGORIES = {"U", "I", "EN", "DR"}

ALLOWED_MATH_CALLS = {
    "lti_zplane_tab": {"math.degrees"},
    "fourier_synth_tab": {"math.exp"},
    "sync_sensors_tab": {"cmath.exp", "math.radians"},
}


def _ticks(cell: str) -> list[str]:
    return re.findall(r"`([^`]+)`", cell)


def _catalogue():
    text = DOC.read_text(encoding="utf-8")
    body = text.split("<!-- catalogue:start -->", 1)[1].split("<!-- catalogue:end -->", 1)[0]
    rows = []
    for line in body.strip().splitlines()[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert len(cells) == 8, line
        n, label, builder, runs, mixins, svc, dom, resp = cells
        rows.append(dict(n=int(n), label=label, builder=_ticks(builder)[0], runs=_ticks(runs),
                         mixins=_ticks(mixins), svc=set(_ticks(svc)), dom=set(_ticks(dom)), resp=resp))
    return rows


def _addtab_calls():
    tree = ast.parse((UI / "signals_lab.py").read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "addTab"
                and isinstance(node.args[0], ast.Call) and isinstance(node.args[0].func, ast.Attribute)):
            out.append((node.lineno, node.args[0].func.attr, node.args[1].value))
    return [(b, label) for _, b, label in sorted(out)]


def _mixin_modules():
    from academic_core.ui.signals_lab import SignalsLabPanel

    return [c.__module__.rsplit(".", 1)[1] for c in SignalsLabPanel.__mro__
            if c.__module__.startswith("academic_core.ui.") and c.__module__.endswith("_tab")]


def _defs(module: str) -> set[str]:
    tree = ast.parse((UI / f"{module}.py").read_text(encoding="utf-8"))
    return {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def test_catalogue_matches_addtab_calls_in_order():
    rows = _catalogue()
    assert [r["n"] for r in rows] == list(range(1, 18))
    assert [(r["builder"], r["label"]) for r in rows] == _addtab_calls()
    assert all(r["label"].startswith(f"{r['n']}. ") for r in rows)
    assert all(r["resp"] for r in rows)


def test_catalogue_mixins_are_exactly_the_panel_bases():
    rows = _catalogue()
    listed = [m for r in rows for m in r["mixins"]]
    assert len(listed) == len(set(listed)) == 20
    assert set(listed) == set(_mixin_modules())


def test_builders_and_actions_live_in_the_listed_mixins():
    from academic_core.ui.signals_lab import SignalsLabPanel

    for r in _catalogue():
        assert r["builder"] in _defs(r["mixins"][0]), r
        defined = set().union(*(_defs(m) for m in r["mixins"]))
        for run in r["runs"]:
            assert run in defined and hasattr(SignalsLabPanel, run), (r["n"], run)
    assert tuple(r["runs"][0] for r in _catalogue()) == SignalsLabPanel.PRIMARY_RUNS


def test_service_and_domain_columns_match_the_code():
    from academic_core.application.signals_service import SignalsService

    for r in _catalogue():
        src = "".join((UI / f"{m}.py").read_text(encoding="utf-8") for m in r["mixins"])
        svc = set(re.findall(r"self\.svc\.([A-Za-z_0-9]+)", src))
        dom = set(re.findall(r"from academic_core\.domain\.signals\.([a-z_0-9]+) import", src))
        assert svc == r["svc"], (r["n"], svc ^ r["svc"])
        assert dom == r["dom"], (r["n"], dom ^ r["dom"])
        assert all(hasattr(SignalsService, name) for name in svc), r["n"]


def _math_calls(module: str) -> set[str]:
    tree = ast.parse((UI / f"{module}.py").read_text(encoding="utf-8"))
    calls = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id in ("math", "cmath")):
            calls.add(f"{node.func.value.id}.{node.func.attr}")
    return calls


@pytest.mark.parametrize("module", sorted(
    ["sampling_tab", "lti_zplane_tab", "convolution_tab", "filter_design_tab", "radar_tab",
     "quantization_tab", "fdm_tab", "trs_constellation_tab", "trs_eye_tab", "trs_link_budget_tab",
     "trs_stub_matching_tab", "audio_synthesis_tab", "dtmf_sequence_tab", "audio_effects_tab",
     "fourier_synth_tab", "stochastic_tab", "wiener_tab", "transforms_tab", "ofdm_tab",
     "sync_sensors_tab"]))
def test_tab_mixin_has_no_unlisted_math_and_no_numeric_libraries(module):
    assert module in _mixin_modules()
    assert _math_calls(module) <= ALLOWED_MATH_CALLS.get(module, set()), module
    src = (UI / f"{module}.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(numpy|scipy)\b", src, re.M), module
    assert not re.search(r"^\s*from\s+c?math\s+import", src, re.M), module
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|setStyleSheet|QColor\(|Qt\.(red|white|black|green)", src), module


def test_allowlist_entries_are_still_needed():
    for module, allowed in ALLOWED_MATH_CALLS.items():
        assert allowed <= _math_calls(module), (module, allowed - _math_calls(module))


def test_current_docs_state_17_tabs():
    lab = (ROOT / "docs" / "labs" / "SIGNALS_LAB.md").read_text(encoding="utf-8")
    readme = (ROOT / "docs" / "labs" / "SIGNALS_LAB_README.md").read_text(encoding="utf-8")
    matrix = (ROOT / "docs" / "labs" / "SIGNALS_COVERAGE_MATRIX.md").read_text(encoding="utf-8")
    for text in (lab, readme, matrix):
        assert "17" in text and "SIGNALS_UI_TABS.md" in text
    # the stale counts survive only marked as history
    for line in lab.splitlines() + readme.splitlines():
        if re.search(r"\b(10|12) pesta[ñn]as\b", line):
            assert "histór" in line.lower(), line
    src = (UI / "signals_lab.py").read_text(encoding="utf-8")
    assert "12 prácticas" not in src and "17 prácticas" in src


@pytest.fixture
def isolated_theme(monkeypatch):
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    yield T
    st.clear()
    st.sync()


RESULT_BROWSERS = ["txt_sampling_res", "txt_lti_res", "txt_conv_res", "txt_filter_res", "txt_radar_res",
                   "txt_quant_res", "txt_fdm_res", "txt_trs_const_res", "txt_trs_eye_res", "txt_trs_link_res",
                   "txt_audio_res", "txt_fourier_res", "txt_stochastic_res", "txt_wiener_res",
                   "txt_transforms_res", "txt_ofdm_res", "txt_sync_res"]


def test_every_primary_action_runs_without_error_report(qapp, isolated_theme):
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    for name in RESULT_BROWSERS:
        text = getattr(panel, name).toPlainText().strip()
        # tab 11's primary action only fills its plots; its report appears on the
        # DTMF/aliasing/dither/filter actions, so an empty report is expected there
        assert text or name == "txt_audio_res", name
        assert not text.startswith("Error"), (name, text[:200])
    panel.deleteLater()


def test_reports_follow_theme_switch(qapp, isolated_theme):
    """Regression: the HTML reports embed theme colours when generated; before
    SIG-GAP-03 they kept the previous theme's colours after a switch."""
    T = isolated_theme
    from academic_core.ui.signals_lab import SignalsLabPanel

    T.save_mode("light")
    T.apply_theme(qapp, "light")
    panel = SignalsLabPanel()
    panel.show()
    panel.spin_fs.setValue(500.0)
    panel.spin_f1.setValue(400.0)  # aliased: the report shows the error colour
    panel._run_sampling_analysis()
    light = T.tokens_de("light", "normal", "normal").error_ink.lower()
    dark = T.tokens_de("dark", "normal", "normal").error_ink.lower()
    assert light != dark
    assert light in panel.txt_sampling_res.toHtml().lower()
    try:
        T.save_mode("dark")
        T.apply_theme(qapp, "dark")
        qapp.processEvents()
        html = panel.txt_sampling_res.toHtml().lower()
        assert dark in html and light not in html
    finally:
        T.save_mode("light")
        T.apply_theme(qapp, "light")
        panel.close()
        panel.deleteLater()


TAB_MODULES = sorted(
    ["sampling_tab", "lti_zplane_tab", "convolution_tab", "filter_design_tab", "radar_tab",
     "quantization_tab", "fdm_tab", "trs_constellation_tab", "trs_eye_tab", "trs_link_budget_tab",
     "trs_stub_matching_tab", "audio_synthesis_tab", "dtmf_sequence_tab", "audio_effects_tab",
     "fourier_synth_tab", "stochastic_tab", "wiener_tab", "transforms_tab", "ofdm_tab",
     "sync_sensors_tab"])


def _domain_imports(module: str) -> list[tuple[str, str]]:
    """(domain module, imported name) for every import of academic_core.domain
    in a tab mixin, at module level or inside a method."""
    tree = ast.parse((UI / f"{module}.py").read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("academic_core.domain"):
            out += [(node.module, a.name) for a in node.names]
        elif isinstance(node, ast.Import):
            assert not any(a.name.startswith("academic_core.domain") for a in node.names), module
    return out


def test_tab_domain_imports_are_data_types_only():
    """Delegation: a tab reaches domain functions and engine classes only via
    self.svc; the names it imports are input/result data types."""
    import dataclasses
    import enum
    import importlib

    seen = set()
    for module in TAB_MODULES:
        for mod, name in _domain_imports(module):
            assert name in DOMAIN_TYPES, (module, mod, name)
            obj = getattr(importlib.import_module(mod), name)
            assert isinstance(obj, type), (module, name)
            assert (issubclass(obj, (enum.Enum, Exception)) or dataclasses.is_dataclass(obj)), (module, name)
            seen.add(name)
    assert seen == DOMAIN_TYPES, DOMAIN_TYPES - seen


def test_mutation_delegation_check_rejects_a_domain_function(tmp_path):
    """The check above is not vacuous: a domain function import fails it."""
    import dataclasses
    import enum
    from academic_core.domain.signals import conv

    obj = conv.apparent_frequency
    assert not (isinstance(obj, type) and (issubclass(obj, (enum.Enum, Exception)) or dataclasses.is_dataclass(obj)))
    assert "apparent_frequency" not in DOMAIN_TYPES


_OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)


def _is_str(n) -> bool:
    return (isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str))
            or (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "escape")
            or (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and (_is_str(n.left) or _is_str(n.right))))


def _arithmetic(module: str) -> list[str]:
    src = (UI / f"{module}.py").read_text(encoding="utf-8")
    found = []

    def visit(n, inside=False):
        is_b = isinstance(n, ast.BinOp) and isinstance(n.op, _OPS) and not _is_str(n)
        if is_b and not inside:
            found.append(" ".join(ast.get_source_segment(src, n).split()))
        for c in ast.iter_child_nodes(n):
            visit(c, inside or is_b)
    visit(ast.parse(src))
    return found


def test_arithmetic_inventory_is_exhaustive_and_current():
    from collections import Counter

    actual = Counter()
    for module in TAB_MODULES:
        for seg in _arithmetic(module):
            actual[(module[:-4], seg)] += 1
    listed = Counter({k: v[0] for k, v in ARITHMETIC_INVENTORY.items()})
    unlisted = actual - listed
    stale = listed - actual
    assert not unlisted, f"unclassified arithmetic in a tab: {dict(unlisted)}"
    assert not stale, f"inventory entries no longer in the code: {dict(stale)}"
    assert {c for _, c in ARITHMETIC_INVENTORY.values()} <= ARITHMETIC_CATEGORIES
    assert len(ARITHMETIC_INVENTORY) == 81 and sum(listed.values()) == 90


def test_arithmetic_extractor_sees_operator_arithmetic():
    tree_src = "x = a * b / c\ny = f'{a}' + 'b'\nz = (u ** 2) + w\n"
    tree = ast.parse(tree_src)
    outer = []

    def visit(n, inside=False):
        is_b = isinstance(n, ast.BinOp) and isinstance(n.op, _OPS) and not _is_str(n)
        if is_b and not inside:
            outer.append(ast.get_source_segment(tree_src, n))
        for c in ast.iter_child_nodes(n):
            visit(c, inside or is_b)
    visit(tree)
    assert outer == ["a * b / c", "(u ** 2) + w"]


@pytest.mark.parametrize("module", TAB_MODULES)
def test_reports_use_theme_classes_not_inline_styles(module):
    from academic_core.ui.signals_report_style import REPORT_CLASSES

    src = (UI / f"{module}.py").read_text(encoding="utf-8")
    assert "style=" not in src, module
    for value in re.findall(r"class=['\"]([^'\"]*)['\"]", src):
        tokens = re.sub(r"\{[^}]*\}", " ", value).split()
        assert set(tokens) <= set(REPORT_CLASSES), (module, value)


def test_report_classes_reach_wcag_aa_in_every_theme_variant():
    import importlib.util

    from academic_core.ui import theme as T
    from academic_core.ui.signals_report_style import TEXT_PAIRS

    spec = importlib.util.spec_from_file_location("_contrast", ROOT / "tests" / "test_theme_contrast.py")
    contrast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contrast)
    assert len(T.VARIANTES) == 8
    checked = 0
    for tok in T.VARIANTES:
        for fg, bg in TEXT_PAIRS:
            r = contrast.ratio(getattr(tok, fg), getattr(tok, bg))
            checked += 1
            assert r >= 4.5, (tok.mode, tok.vision, fg, bg, round(r, 2))
    assert checked == 8 * len(TEXT_PAIRS)


def test_report_stylesheet_is_built_from_the_live_theme(qapp, isolated_theme):
    import importlib.util

    T = isolated_theme
    from academic_core.ui import signals_report_style as S

    spec = importlib.util.spec_from_file_location("_contrast", ROOT / "tests" / "test_theme_contrast.py")
    contrast = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contrast)

    for mode in ("light", "dark"):
        T.save_mode(mode)
        T.apply_theme(qapp, mode)
        tok = T.tokens_de(mode, "normal", "normal")
        css = S.report_stylesheet().lower()
        for cls in S.REPORT_CLASSES:
            assert f".{cls}" in css, cls
        assert tok.success_ink.lower() in css and tok.error_ink.lower() in css and tok.accent_text.lower() in css
        # every colour the stylesheet paints text with, against every background
        # it paints plus the browser's own field/card, measured on the live CSS
        fgs = set(re.findall(r"(?<![-\w])color:\s*(#[0-9a-f]{6})", css)) | {tok.ink.lower()}
        bgs = set(re.findall(r"background(?:-color)?:\s*(#[0-9a-f]{6})", css)) | {tok.field.lower(), tok.card.lower()}
        allowed_fg = {getattr(tok, n).lower() for n in S.TEXT_FG}
        allowed_bg = {getattr(tok, n).lower() for n in S.TEXT_BG}
        assert fgs <= allowed_fg and bgs <= allowed_bg, (mode, fgs - allowed_fg, bgs - allowed_bg)
        for fg in fgs:
            for bg in bgs:
                assert contrast.ratio(fg, bg) >= 4.5, (mode, fg, bg)
    T.save_mode("light")
    T.apply_theme(qapp, "light")
    assert S.status_class(True) == "ok" and S.status_class(False) == "err"


def test_secondary_actions_run_without_error(qapp, isolated_theme, tmp_path, monkeypatch, domain_call_log):
    """Smoke test of the non-primary actions (audio, DTMF, export/import,
    Monte Carlo, stub matching, interactive pole move), with audio output and
    file dialogs patched."""
    from academic_core.domain.signals.audio_playback import AudioPlaybackService
    from academic_core.ui import audio_effects_tab, trs_stub_matching_tab
    from academic_core.ui.signals_lab import SignalsLabPanel

    played = []
    monkeypatch.setattr(AudioPlaybackService, "play_samples", lambda self, *a, **k: played.append(a))
    if hasattr(AudioPlaybackService, "play_wav_bytes"):
        monkeypatch.setattr(AudioPlaybackService, "play_wav_bytes", lambda self, *a, **k: played.append(a))
    wav = tmp_path / "out.wav"
    s2p = tmp_path / "out.s2p"
    assert audio_effects_tab.QFileDialog is trs_stub_matching_tab.QFileDialog

    def pick(*a, **k):  # route by the dialog caption: WAV dialogs vs Touchstone dialogs
        return (str(wav if "WAV" in a[1] else s2p), "")
    monkeypatch.setattr(audio_effects_tab.QFileDialog, "getSaveFileName", staticmethod(pick))
    monkeypatch.setattr(audio_effects_tab.QFileDialog, "getOpenFileName", staticmethod(pick))
    for mod in (audio_effects_tab, trs_stub_matching_tab):
        for box in ("warning", "critical", "information"):
            if hasattr(mod, "QMessageBox"):
                monkeypatch.setattr(mod.QMessageBox, box, staticmethod(lambda *a, **k: None))

    panel = SignalsLabPanel()
    calls = [
        ("_run_monte_carlo_ber", ()), ("_run_trs_stub_matching", ()), ("_run_trs_stub_sweep", ()),
        ("_run_dtmf_sequence_analysis", ()), ("_run_aliasing_audio_analysis", ()),
        ("_run_dither_audio_analysis", ()), ("_run_filter_audio_analysis", ()),
        ("_on_dtmf_key_clicked", ("5",)),
        ("_play_sampling_audio", ()), ("_play_quantization_audio", ()), ("_play_dither_orig_audio", ()),
        ("_play_filter_orig_audio", ()), ("_play_current_buffer", ()), ("_play_fourier_audio", ()),
        ("_export_touchstone_s2p", ()), ("_import_touchstone_s2p", ()),
        ("_export_wav_file_dialog", ()), ("_load_wav_file_dialog", ()),
        ("_on_pole_zero_interactively_moved", ([0.5 + 0.5j, 0.5 - 0.5j], [-1 + 0j, -1 + 0j])),
    ]
    for name, args in calls:
        assert hasattr(panel, name), name
        getattr(panel, name)(*args)
        qapp.processEvents()
        for b in RESULT_BROWSERS:
            text = getattr(panel, b).toPlainText().strip()
            assert not text.startswith("Error"), (name, b, text[:200])
        if name == "_export_wav_file_dialog":
            assert "Exportado" in panel.txt_audio_res.toPlainText()
        if name == "_load_wav_file_dialog":
            assert "Cargado" in panel.txt_audio_res.toPlainText()
    for kind, marker in (("cmsis", "arm_biquad"), ("c_std", "academic_biquad"), ("python", "sosfilt"),
                         ("matlab", "grpdelay(SOS")):
        panel._export_code(kind)
        assert marker in panel.txt_lti_res.toPlainText(), kind
    assert wav.exists() and wav.stat().st_size > 44
    assert s2p.exists() and "#" in s2p.read_text(encoding="utf-8")
    assert played, "no audio action reached the playback service"
    panel.deleteLater()
    # run-time delegation over the secondary actions too (see _assert_only_result_methods)
    _assert_only_result_methods(domain_call_log)


# --- mechanical check of the arithmetic categories (2026-12-19) -------------


def _flatten_muldiv(n):
    """[(op, leaf)] of a left-associated chain of * and /; None if other ops."""
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Mult, ast.Div)):
        left = _flatten_muldiv(n.left) or [(None, n.left)]
        if isinstance(n.right, ast.BinOp):
            return None
        return left + [(type(n.op), n.right)]
    return None


def _power_of_ten(c) -> bool:
    if not (isinstance(c, ast.Constant) and isinstance(c.value, (int, float))) or c.value == 0:
        return False
    k = math.log10(abs(c.value))
    return abs(k - round(k)) < 1e-12 and abs(round(k)) >= 2


def _is_unit_scaling(n) -> bool:
    """x·10^k or x/10^k (|k| >= 2, one or more factors) of exactly one
    non-constant quantity x that is not itself arithmetic."""
    chain = _flatten_muldiv(n)
    if not chain:
        return False
    consts = [(op, leaf) for op, leaf in chain if isinstance(leaf, ast.Constant)]
    others = [(op, leaf) for op, leaf in chain if not isinstance(leaf, ast.Constant)]
    return (len(others) == 1 and consts and all(_power_of_ten(c) for _, c in consts)
            and others[0][0] in (None, ast.Mult) and not isinstance(others[0][1], ast.BinOp))


def _is_index_or_assembly(n) -> bool:
    """Integer arithmetic (+ - * // %, integer constants only, no float leaf)
    or list/string assembly (a list display, comprehension or str.join)."""
    def leaves(x):
        if isinstance(x, ast.BinOp):
            return leaves(x.left) + leaves(x.right)
        return [x]
    def ops(x):
        return [x.op] + ops(x.left) + ops(x.right) if isinstance(x, ast.BinOp) else []
    ls = leaves(n)
    if any(isinstance(x, (ast.List, ast.ListComp)) or (isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute)
                                                       and x.func.attr == "join") for x in ls):
        return all(isinstance(o, (ast.Add, ast.Mult)) for o in ops(n))
    def mults_ok(x):  # a product is a count only as len(...) * int
        if not isinstance(x, ast.BinOp):
            return True
        if isinstance(x.op, ast.Mult) and not any(
                isinstance(y, ast.Call) and isinstance(y.func, ast.Name) and y.func.id == "len" for y in (x.left, x.right)):
            return False
        return mults_ok(x.left) and mults_ok(x.right)
    return (mults_ok(n) and all(isinstance(o, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)) for o in ops(n))
            and all(not isinstance(x, ast.Constant) or type(x.value) is int for x in ls)
            and not any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "float" for x in ls))


def _outer_binops(node):
    out = []
    def visit(n, inside=False):
        is_b = isinstance(n, ast.BinOp) and isinstance(n.op, _OPS) and not _is_str(n)
        if is_b and not inside:
            out.append(n)
        for c in ast.iter_child_nodes(n):
            visit(c, inside or is_b)
    visit(node)
    return out


def _is_svc_call(n) -> bool:
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "svc"
            and isinstance(n.func.value.value, ast.Name) and n.func.value.value.id == "self")


def _report_flow(module: str):
    """Per method: the arithmetic shown in text (inside an f-string, directly or
    through a local name assigned from it) and the names it taints."""
    src = (UI / f"{module}.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    shown, violations = set(), []
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        assigns = []
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign):
                names = {t.id for tgt in n.targets for t in ast.walk(tgt) if isinstance(t, ast.Name)}
                assigns.append((names, n.value))
        tainted: set[str] = set()
        changed = True
        while changed:  # names whose value involves arithmetic other than U or I
            changed = False
            for names, value in assigns:
                if _is_svc_call(value):  # the engine computed it (its inputs may be tab grids/stimuli)
                    continue
                bad = any(not (_is_unit_scaling(b) or _is_index_or_assembly(b)) for b in _outer_binops(value))
                uses = {x.id for x in ast.walk(value) if isinstance(x, ast.Name)} & tainted
                if (bad or uses) and not names <= tainted:
                    tainted |= names
                    changed = True
        for fv in [n for n in ast.walk(fn) if isinstance(n, ast.FormattedValue)]:
            for b in _outer_binops(fv.value):
                seg = " ".join(ast.get_source_segment(src, b).split())
                shown.add(seg)
                if not (_is_unit_scaling(b) or _is_index_or_assembly(b)):
                    violations.append((fn.name, seg))
            for x in ast.walk(fv.value):
                if isinstance(x, ast.Name) and x.id in tainted:
                    violations.append((fn.name, x.id))
    return shown, violations


def test_arithmetic_categories_hold_mechanically():
    shown = {}
    for module in TAB_MODULES:
        s, violations = _report_flow(module)
        assert not violations, (module, violations)
        shown[module[:-4]] = s
    for (module, seg), (_, cat) in ARITHMETIC_INVENTORY.items():
        node = ast.parse(seg, mode="eval").body
        if cat == "U":
            assert _is_unit_scaling(node), (module, seg)
        elif cat == "I":
            assert _is_index_or_assembly(node), (module, seg)
        else:  # EN, DR: never shown as a number
            assert seg not in shown[module], (module, seg)
            assert not _is_unit_scaling(node), (module, seg, "is a unit scaling: label U")


@pytest.mark.parametrize("seg,unit,index", [
    ("x / 1000.0", True, False), ("self.a.value() * 1e6", True, False), ("x * 100", True, False),
    ("1.0 / x", False, False), ("x / 2.0", False, False), ("x * y * 1000.0", False, False), ("len(b) * 16", False, True), ("r * 4 + 1", False, False),
    ("0.5 / fs * 1000", False, False), ("1e3 / x", False, False), ("x * 10", False, False),
    ("i + 1", False, True), ("len(a) // 2 + 1", False, True), ("[0.0] * 8", False, True),
    ("a + ''.join(b)", False, True), ("n / 2", False, False), ("len(a) / float(fs)", False, False),
    ("x - 1.0", False, False),
])
def test_category_rules_on_known_examples(seg, unit, index):
    node = ast.parse(seg, mode="eval").body
    assert _is_unit_scaling(node) is unit
    assert _is_index_or_assembly(node) is index


def test_taint_check_catches_a_derived_number_in_a_report(tmp_path, monkeypatch):
    """A definition computed in the tab and shown (the kind moved to the engine
    on 2026-12-19) is a violation, directly or through a local name."""
    mod = tmp_path / "fake_tab.py"
    mod.write_text(
        "class M:\n"
        "    def a(self, fs):\n"
        "        return f'{fs / 2:.1f}'\n"
        "    def b(self, f0):\n"
        "        t0 = 1.0 / f0\n"
        "        return f'{t0 * 1000:.2f} ms'\n"
        "    def c(self, r):\n"
        "        return f'{r.delay_s * 1000:.2f} ms {len(r.x) + 1}'\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "UI", tmp_path)
    _, violations = _report_flow("fake_tab")
    assert ("a", "fs / 2") in violations and ("b", "t0") in violations
    assert not [v for v in violations if v[0] == "c"]


# --- run-time delegation check (2026-12-19) ---------------------------------


@pytest.fixture
def domain_call_log():
    """Records every call made from a tab/panel frame into domain code."""
    domain_dir = str(ROOT / "src" / "academic_core" / "domain")
    ui_files = {str(UI / f"{m}.py") for m in TAB_MODULES} | {str(UI / "signals_lab.py")}
    seen = set()

    guard_file = str(ROOT / "src" / "academic_core" / "domain" / "signals" / "errors.py")

    def guard(f):  # entry checks and decorators of errors.py sit between a tab and the engine
        return f is not None and f.f_code.co_filename == guard_file and f.f_code.co_name != "__init__"

    def prof(frame, event, arg):
        if event == "call" and frame.f_code.co_filename.startswith(domain_dir) and not guard(frame):
            caller = frame.f_back
            while guard(caller):
                caller = caller.f_back
            if caller is not None and caller.f_code.co_filename in ui_files:
                seen.add((frame.f_code.co_qualname, frame.f_code.co_filename.rsplit("/", 1)[1],
                          caller.f_code.co_filename.rsplit("/", 1)[1]))
    sys.setprofile(prof)
    threading.setprofile(prof)
    try:
        yield seen
    finally:
        sys.setprofile(None)
        threading.setprofile(None)


def _assert_only_result_methods(seen):
    import dataclasses
    import importlib

    for qualname, filename, caller in seen:
        # a domain function called straight from a tab has no class in its name
        assert "." in qualname and "<locals>" not in qualname, (caller, filename, qualname)
        cls_name, meth = qualname.split(".")[0], qualname.split(".")[-1]
        mod = importlib.import_module("academic_core.domain.signals." + filename[:-3])
        cls = getattr(mod, cls_name)
        # building an engine object in the tab: only data types may be built
        if meth in ("__init__", "__new__", "__post_init__"):
            assert dataclasses.is_dataclass(cls) or cls_name in DOMAIN_TYPES, (caller, qualname)


def test_no_tab_calls_domain_functions_at_run_time(qapp, isolated_theme, domain_call_log):
    """Dynamic imports (importlib, getattr on a module) would not show in the
    static check; this traces what the tabs actually call while the panel runs
    its 17 primary actions."""
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    panel.deleteLater()
    assert domain_call_log, "the profiler saw no call: the check would be vacuous"
    _assert_only_result_methods(domain_call_log)


def test_runtime_delegation_check_rejects_a_direct_domain_call(domain_call_log):
    """The tracer is not vacuous: a direct call from a tab frame is recorded and rejected."""
    code = compile("from academic_core.domain.signals.conv import apparent_frequency\n"
                   "apparent_frequency(300.0, 400.0)\n", str(UI / "sampling_tab.py"), "exec")
    exec(code, {})
    assert any(q == "apparent_frequency" for q, _, _ in domain_call_log)
    with pytest.raises(AssertionError):
        _assert_only_result_methods(domain_call_log)


def test_tabs_have_no_dynamic_import_or_eval():
    for module in TAB_MODULES:
        src = (UI / f"{module}.py").read_text(encoding="utf-8")
        assert not re.search(r"\bimportlib\b|__import__|sys\.modules|\beval\(|\bexec\(", src), module


def test_reports_regenerate_on_palette_change_only(qapp, isolated_theme, monkeypatch):
    """Kills the PaletteChange -> FontChange mutant of changeEvent, which
    test_reports_follow_theme_switch cannot see because apply_theme emits both
    events: here each event is sent alone. The theme tokens are read live from
    the settings, so saving the mode and sending PaletteChange is what a palette
    switch delivers to the panel."""
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication

    T = isolated_theme
    from academic_core.ui.signals_lab import SignalsLabPanel

    T.save_mode("light")
    panel = SignalsLabPanel()
    panel.spin_fs.setValue(500.0)
    panel.spin_f1.setValue(400.0)
    panel._run_sampling_analysis()
    light = T.tokens_de("light", "normal", "normal").error_ink.lower()
    dark = T.tokens_de("dark", "normal", "normal").error_ink.lower()
    runs = []
    original = panel._run_all_reports
    monkeypatch.setattr(panel, "_run_all_reports", lambda: (runs.append(1), original()))
    try:
        T.save_mode("dark")
        for other in (QEvent.Type.FontChange, QEvent.Type.StyleChange, QEvent.Type.LanguageChange):
            QApplication.sendEvent(panel, QEvent(other))
        assert runs == [] and light in panel.txt_sampling_res.toHtml().lower()
        QApplication.sendEvent(panel, QEvent(QEvent.Type.PaletteChange))
        assert runs == [1]
        html = panel.txt_sampling_res.toHtml().lower()
        assert dark in html and light not in html
    finally:
        T.save_mode("light")
        panel.deleteLater()
