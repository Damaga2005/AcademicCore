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
* every arithmetic ``BinOp`` in the tab mixins (89 distinct expressions, 98 occurrences) equals the
  inventory below, each with a category; a new or changed expression fails
  until it is classified here. The category is a human judgement: the check
  guarantees completeness of the inventory, not the correctness of the label.
"""
from __future__ import annotations

import ast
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
#: U = unit conversion for display; I = index/count/list assembly;
#: G = display grid, range, threshold or contour level; E = seeded demo
#: stimulus or scene parameter; D = definition read out next to its formula.
ARITHMETIC_INVENTORY = {
    ('audio_effects', 'len(d_kinds) - 1'): (1, 'I'),
    ('audio_effects', 'len(samples) / float(fs)'): (1, 'D'),
    ('convolution', 'i + 1'): (1, 'I'),
    ('convolution', 'res.n_ini + k'): (1, 'I'),
    ('dtmf_sequence', '1.0 / fm'): (1, 'I'),
    ('dtmf_sequence', 'fm * (t_dur / 1000.0 + 0.05)'): (1, 'I'),
    ('dtmf_sequence', 'self.spin_dtmf_tone_dur.value() / 1000.0'): (1, 'U'),
    ('fdm', 'c1.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c1.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'c2.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c2.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'c3.bandwidth_hz/1000.0'): (1, 'U'),
    ('fdm', 'c3.carrier_hz/1000.0'): (1, 'U'),
    ('fdm', 'max(c1.carrier_hz + c1.bandwidth_hz, c2.carrier_hz + c2.bandwidth_hz, c3.carrier_hz + c3.bandwidth_hz) * 2.5'): (1, 'G'),
    ('fdm', 'report.min_required_fm / 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b1.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b2.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_b3.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc1.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc2.value() * 1000.0'): (1, 'U'),
    ('fdm', 'self.spin_fc3.value() * 1000.0'): (1, 'U'),
    ('filter_design', 'i * 0.5 / (num_eval - 1)'): (1, 'G'),
    ('filter_design', 'len(spec_w.F_frequencies) // 2 + 1'): (1, 'I'),
    ('fourier_synth', '-0.5 * ((i - 32) / 10.0) ** 2'): (1, 'E'),
    ('fourier_synth', '1.0 / f0'): (1, 'G'),
    ('fourier_synth', 'gabor_rep.delta_t_sec*1000'): (1, 'U'),
    ('fourier_synth', 'i * (2.0 * t0) / float(num_pts)'): (1, 'G'),
    ('fourier_synth', 'num_pts + 1'): (1, 'I'),
    ('fourier_synth', 'report.measured_peak_time_sec*1000'): (1, 'U'),
    ('fourier_synth', 'report.theoretical_peak_time_sec*1000'): (1, 'U'),
    ('fourier_synth', 't0*1000'): (1, 'U'),
    ('lti_zplane', 'i + 1'): (1, 'I'),
    ('lti_zplane', 'idx + 1'): (1, 'I'),
    ('quantization', 'len(dither_modes) - 1'): (1, 'I'),
    ('radar', '0.5 * max(r_xy)'): (1, 'G'),
    ('radar', '1.0 / fs_hz'): (2, 'E'),
    ('radar', '[0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20'): (1, 'E'),
    ('radar', 'fs_khz * 1000.0'): (1, 'U'),
    ('radar', 'i % 2'): (1, 'I'),
    ('radar', 'len(rx_vals) // 2'): (1, 'I'),
    ('radar', 'report.distance_meters/1000.0'): (1, 'U'),
    ('radar', 'report.time_delay_seconds * 1e6'): (1, 'U'),
    ('sampling', '0.5/fs*1000'): (1, 'D'),
    ('sampling', '10.0 ** -self.spin_fs.decimals()'): (1, 'G'),
    ('sampling', '[Tone(1.0, f1)] + ([Tone(0.5, f2)] if f2 > 0 else [])'): (1, 'I'),
    ('sampling', 'ctrl_lay.indexOf(btn_eval_sampling) + 1'): (1, 'I'),
    ('sampling', 'fr.fm_hz / fr.nyquist_rate_hz'): (1, 'D'),
    ('sampling', 'fs/2'): (1, 'D'),
    ('sampling', 'i * (n_pts - 1) / 200.0'): (1, 'G'),
    ('sampling', 'i + 1'): (1, 'I'),
    ('stochastic', '-half + 2 * half * k / 200'): (1, 'G'),
    ('stochastic', '4.0 * var ** 0.5'): (1, 'G'),
    ('stochastic', '[0.0] * 8'): (3, 'I'),
    ('stochastic', '[1.0] * 8'): (4, 'I'),
    ('stochastic', '[10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]'): (1, 'G'),
    ('sync_sensors', '1.0 / 8000.0'): (1, 'E'),
    ('sync_sensors', '1.0 / dt'): (1, 'E'),
    ('sync_sensors', 'cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03))'): (1, 'E'),
    ('transforms', '(r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256'): (1, 'E'),
    ('trs_constellation', '-2.0 + 0.5 * k'): (1, 'G'),
    ('trs_constellation', 'curr_html + "".join(mc_block)'): (1, 'I'),
    ('trs_eye', 'bw_min / 1000.0'): (1, 'U'),
    ('trs_eye', 'bw_nyquist / 1000.0'): (1, 'U'),
    ('trs_eye', 'len(test_bits) * 16'): (2, 'I'),
    ('trs_eye', 'p_data.eye_height / 2.0 * 100'): (1, 'D'),
    ('trs_eye', 'p_data.eye_width * 100'): (1, 'U'),
    ('trs_eye', 'p_data.jitter_pp_sec * tb_ns * 1000.0'): (1, 'U'),
    ('trs_eye', 'p_data.jitter_rms_sec * tb_ns * 1000.0'): (1, 'U'),
    ('trs_eye', 'rb_kbps * 1000.0'): (1, 'U'),
    ('trs_eye', 'rc_bw.symbol_period_s * 1e9'): (1, 'U'),
    ('trs_link_budget', 'self.spin_trs_bw.value() * 1e6'): (1, 'U'),
    ('trs_stub_matching', '0.5 * f_hz'): (1, 'G'),
    ('trs_stub_matching', '1.5 * f_hz'): (1, 'G'),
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
    ('wiener', 'surf0.j_min * f'): (1, 'G'),
    ('wiener', 'v + rng.gauss(0, 0.5)'): (1, 'E'),
}
ARITHMETIC_CATEGORIES = {"U", "I", "G", "E", "D"}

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
    assert len(ARITHMETIC_INVENTORY) == 89 and sum(listed.values()) == 98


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


def test_secondary_actions_run_without_error(qapp, isolated_theme, tmp_path, monkeypatch):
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
