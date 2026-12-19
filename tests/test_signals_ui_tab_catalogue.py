"""SIG-GAP-03: the canonical SignalsLab tab catalogue matches the code, the
tabs carry no solver arithmetic that the static check can see, and the
reports follow the theme.

``docs/labs/SIGNALS_UI_TABS.md`` is compared against the AST of
``ui/signals_lab.py`` and the 20 tab mixins (labels, order, builder, actions,
mixins, service methods, direct domain imports). The static check forbids
``math``/``cmath`` calls outside a documented allowlist and NumPy/SciPy
imports in the tab mixins; it cannot see arithmetic written with operators
(that part rests on the manual audit recorded in the catalogue, §2).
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
        svc = set(re.findall(r"self\.svc\.([a-z_0-9]+)", src))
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
