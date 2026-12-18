# SPDX-License-Identifier: MIT
"""Contract and data-fidelity tests for the 17 SignalsLab SVG exporters (SIG-GAP-02).

What these tests check, per exporter:

1. *Document contract*: well-formed XML with an ``<svg>`` root and ``viewBox``;
   every numeric geometry attribute finite; every element that is not under a
   ``clip-path`` lies inside the canvas; every ``url(#id)`` reference resolves;
   user text (titles, labels, names) is XML-escaped and round-trips verbatim.
2. *Data fidelity*: data marks (classes ``data-*``) are mapped back to data
   units through the **visible tick labels** (``tick-*``) and compared with
   the input or with an expected value computed here independently (closed
   forms, the engine's own public API where the renderer must agree with it).
   This verifies "what the reader sees on the axes is what the data says".
3. *Robustness*: NaN/±inf, empty input, out-of-range values, degenerate
   parameters.

Label convention relied on: x-tick labels sit exactly on their tick x
coordinate; y-tick labels are drawn 3 px below their grid line (``y = yp + 3``).

What these tests do NOT establish: pixel-level appearance (fonts, overlap of
labels, colour perception), rendering in every SVG consumer (only Qt's
QSvgRenderer is exercised here), or the correctness of the engine values that
feed the plots (covered by the engine suites).
"""
from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

import pytest

from academic_core.ui.theme import live as _C

from academic_core.ui.stem_plots import export_stem_svg
from academic_core.ui.pole_zero_plots import export_pole_zero_svg
from academic_core.ui.bode_plots import export_bode_svg
from academic_core.ui.frequency_response_plots import export_frequency_response_svg
from academic_core.ui.windowed_spectrum_plots import export_windowed_spectrum_svg
from academic_core.ui.sampling_spectrum_plots import export_sampling_spectrum_svg
from academic_core.ui.quantization_plots import export_quantization_svg
from academic_core.ui.iq_constellation_plots import export_constellation_svg
from academic_core.ui.eye_diagram_plots import export_eye_diagram_svg
from academic_core.ui.link_budget_plots import export_link_budget_svg
from academic_core.ui.radar_plots import export_radar_correlation_svg
from academic_core.ui.convolution_regime_plots import export_convolution_regimes_svg
from academic_core.ui.s_parameter_plots import export_s_parameters_svg
from academic_core.ui.smith_chart_plots import export_smith_chart_svg
from academic_core.ui.spectrogram_plots import export_spectrogram_svg
from academic_core.ui.fdm_spectrum_plots import export_fdm_spectrum_svg
from academic_core.ui.ber_waterfall_plots import export_ber_waterfall_svg
from academic_core.ui.xy_curve_plots import CurvePlotSpec, RefLine, curve_series, export_xy_curves_svg

NAN = float("nan")
INF = float("inf")
NUM = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")
PX_TOL = 0.75  # coordinates are written with 0.1 px resolution


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _tag(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _walk(el, clipped=False):
    c = clipped or bool(el.get("clip-path"))
    yield el, c
    for ch in el:
        yield from _walk(ch, c)


def _cls(el) -> str:
    return el.get("class") or ""


def find(root, cls):
    return [el for el, _ in _walk(root) if cls in _cls(el).split()]


def text_of(el) -> str:
    return "".join(el.itertext())


def points(el):
    out = []
    for p in el.get("points").split():
        x, y = p.split(",")
        out.append((float(x), float(y)))
    return out


def assert_contract(svg: str):
    """Parse ``svg`` and assert the document contract; return the root."""
    root = ET.fromstring(svg)
    assert _tag(root) == "svg"
    vb = root.get("viewBox")
    assert vb is not None, "missing viewBox"
    _, _, vw, vh = (float(v) for v in vb.split())
    ids = {el.get("id") for el, _ in _walk(root) if el.get("id")}
    for el, clipped in _walk(root):
        tag = _tag(el)
        for a in ("x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "width", "height"):
            v = el.get(a)
            if v is None:
                continue
            assert NUM.match(v.strip()), f"<{tag} {a}={v!r}> no numérico"
            f = float(v)
            assert math.isfinite(f)
            if clipped or tag in ("clipPath", "pattern") or el in _defs_children(root):
                continue
            if a in ("x", "x1", "x2", "cx"):
                assert -1.0 <= f <= vw + 1.0, f"<{tag} {a}={v}> fuera del lienzo"
            if a in ("y", "y1", "y2", "cy"):
                assert -1.0 <= f <= vh + 1.0, f"<{tag} {a}={v}> fuera del lienzo"
        if el.get("points"):
            for x, y in points(el):
                assert math.isfinite(x) and math.isfinite(y)
                if not clipped:
                    assert -1.0 <= x <= vw + 1.0 and -1.0 <= y <= vh + 1.0, f"<{tag}> punto fuera ({x},{y})"
        for a in ("clip-path", "fill", "stroke"):
            m = re.match(r"url\(#([^)]+)\)", el.get(a) or "")
            if m:
                assert m.group(1) in ids, f"referencia rota {m.group(0)}"
    return root


_DEFS_CACHE: dict = {}


def _defs_children(root):
    key = id(root)
    if key not in _DEFS_CACHE:
        s = set()
        for el, _ in _walk(root):
            if _tag(el) == "defs":
                for d, _c in _walk(el):
                    s.add(d)
        _DEFS_CACHE[key] = s
    return _DEFS_CACHE[key]


def _parse_label(t: str):
    t = t.strip().replace("−", "-")
    m = re.fullmatch(r"10\^(-?\d+)", t)
    if m:
        return float(m.group(1))  # log axis: value in decades
    try:
        return float(t)
    except ValueError:
        return None


def axis_map(root, cls, coord):
    """Linear map value -> pixel fitted from visible labels ``class=cls``.

    Asserts ≥ 2 numeric labels and that all of them are colinear (the axis is
    really linear in what it prints). Returns ``(to_px, to_val)``.
    """
    pairs = []
    for el in find(root, cls):
        v = _parse_label(text_of(el))
        if v is None:
            continue
        pos = float(el.get(coord)) - (3.0 if coord == "y" else 0.0)
        pairs.append((v, pos))
    assert len({v for v, _ in pairs}) >= 2, f"menos de 2 etiquetas numéricas en {cls}"
    (v0, p0), (v1, p1) = pairs[0], next(pp for pp in pairs if pp[0] != pairs[0][0])
    a = (p1 - p0) / (v1 - v0)
    b = p0 - a * v0
    for v, p in pairs:
        assert abs(a * v + b - p) <= PX_TOL, f"etiqueta {v} de {cls} no colineal ({a * v + b} vs {p})"
    return (lambda v: a * v + b), (lambda p: (p - b) / a), abs(a)


def clip_rect(root, clip_id):
    """(x0, y0, x1, y1) of the rectangular clip path ``clip_id``."""
    for el, _ in _walk(root):
        if _tag(el) == "clipPath" and el.get("id") == clip_id:
            r = [c for c in el if _tag(c) == "rect"][0]
            x, y = float(r.get("x")), float(r.get("y"))
            return x, y, x + float(r.get("width")), y + float(r.get("height"))
    raise AssertionError(f"clipPath {clip_id} no encontrado")


def assert_visible(root, clip_id, xs=(), ys=(), what=""):
    """Marks must be inside the visible plot area, not hidden by the clip."""
    x0, y0, x1, y1 = clip_rect(root, clip_id)
    for x in xs:
        assert x0 - PX_TOL <= x <= x1 + PX_TOL, f"{what}: x={x} fuera del área visible"
    for y in ys:
        assert y0 - PX_TOL <= y <= y1 + PX_TOL, f"{what}: y={y} fuera del área visible"


def close_px(got_px, expected_px, what=""):
    assert abs(got_px - expected_px) <= PX_TOL, f"{what}: {got_px} vs {expected_px}"


# ---------------------------------------------------------------------------
# 1. Text escaping (every exporter that accepts free text)
# ---------------------------------------------------------------------------

EVIL = 'A<B & "C" \'D\''

ESCAPE_CASES = {
    "stem": lambda: export_stem_svg([0, 1], [1.0, 2.0], title=EVIL),
    "pole_zero": lambda: export_pole_zero_svg([0.5], [0.0], title=EVIL),
    "bode": lambda: export_bode_svg([0, 0.25, 0.5], [0, -3, -20], [0, -45, -90], title=EVIL),
    "freq_response": lambda: export_frequency_response_svg([0, 0.25, 0.5], [0, -3, -40], title=EVIL),
    "windowed": lambda: export_windowed_spectrum_svg([0, 0.2, 0.4], [-80, -12, -80], window_name=EVIL, title=EVIL),
    "sampling": lambda: export_sampling_spectrum_svg(10.0, 50.0, title=EVIL),
    "quantization": lambda: export_quantization_svg(3, title=EVIL),
    "constellation": lambda: export_constellation_svg(EVIL, [(EVIL, 1.0, 1.0), ("01", -1.0, 1.0)], [], 10.0),
    "link_budget": lambda: export_link_budget_svg([(EVIL, 10.0), ("P_rx", -80.0)], 5.0),
    "radar": lambda: export_radar_correlation_svg([0, 1, 2], [0.1, 1.0, 0.2], title=EVIL),
    "convolution": lambda: export_convolution_regimes_svg([0, 1, 2], [0, 1, 0], [{"name": EVIL, "start": 0, "end": 1}], title=EVIL),
    "spectrogram": lambda: export_spectrogram_svg([0, 1], [0, 10], [[0, -10], [-5, -15]], title=EVIL),
    "fdm": lambda: export_fdm_spectrum_svg([(EVIL, 10.0, 2.0)], title=EVIL),
    "ber": lambda: export_ber_waterfall_svg({EVIL: ([0, 5], [0.08, 6e-3], "#ff0000")}),
}


@pytest.mark.parametrize("name", sorted(ESCAPE_CASES))
def test_user_text_is_xml_escaped_and_round_trips(name):
    root = assert_contract(ESCAPE_CASES[name]())
    texts = [text_of(el) for el, _ in _walk(root) if _tag(el) == "text"]
    assert any(EVIL in t for t in texts), f"{name}: el texto no se conserva literal"


# ---------------------------------------------------------------------------
# 2. Non-finite / empty / degenerate inputs never break the document
# ---------------------------------------------------------------------------

ROBUST_CASES = {
    "stem_nan": lambda: export_stem_svg([0, 1, 2], [1.0, NAN, 2.0]),
    "stem_inf": lambda: export_stem_svg([0, 1, 2], [1.0, INF, 2.0]),
    "stem_empty": lambda: export_stem_svg([], []),
    "stem_envelope_out": lambda: export_stem_svg([0, 1], [1, 1], envelope_curve=([-5, 0, 1, 6], [10, 1, 1, -10])),
    "pz_nan": lambda: export_pole_zero_svg([complex(NAN, 0)], []),
    "pz_roc_large": lambda: export_pole_zero_svg([0.5], [0.0], roc_radius=3.0),
    "bode_nan": lambda: export_bode_svg([0, 0.25, 0.5], [0, NAN, -20], [0, -45, -90]),
    "bode_minus_inf": lambda: export_bode_svg([0, 0.25, 0.5], [0, -INF, -20], [0, -45, -90]),
    "bode_empty": lambda: export_bode_svg([], [], []),
    "bode_one_point": lambda: export_bode_svg([1.0], [0.0], [0.0]),
    "fr_minus_inf": lambda: export_frequency_response_svg([0, 0.25, 0.5], [0, -INF, -40]),
    "fr_deep": lambda: export_frequency_response_svg([0, 0.25, 0.5], [0, -300, -40]),
    "fr_empty": lambda: export_frequency_response_svg([], []),
    "win_minus_inf": lambda: export_windowed_spectrum_svg([0, 0.2, 0.4], [-INF, 0, -80]),
    "sampling_alias": lambda: export_sampling_spectrum_svg(100.0, 150.0),
    "sampling_fs0": lambda: export_sampling_spectrum_svg(100.0, 0.0, reconstructor="zoh"),
    "sampling_nan": lambda: export_sampling_spectrum_svg(NAN, 10.0),
    "quant_16": lambda: export_quantization_svg(16),
    "quant_0": lambda: export_quantization_svg(0),
    "quant_vmax0": lambda: export_quantization_svg(3, v_max=0.0),
    "const_outlier": lambda: export_constellation_svg("QPSK", [("00", 1, 1)], [(50, 50), (NAN, 0)], 10.0),
    "eye_nan": lambda: export_eye_diagram_svg([0, 0.5, 1], [[0, NAN, 0]], 0.35, 1.0),
    "eye_empty": lambda: export_eye_diagram_svg([], [], 0.35, 1.0),
    "lb_nan": lambda: export_link_budget_svg([("a", NAN), ("P_rx", -80.0)], 15.0),
    "lb_empty": lambda: export_link_budget_svg([], 15.0),
    "lb_margin_nan": lambda: export_link_budget_svg([("P_rx", -80.0)], NAN),
    "radar_threshold_high": lambda: export_radar_correlation_svg([0, 1, 2], [0.1, 1.0, 0.2], threshold=5.0),
    "radar_empty": lambda: export_radar_correlation_svg([], []),
    "conv_empty": lambda: export_convolution_regimes_svg([], [], []),
    "conv_bad_regime": lambda: export_convolution_regimes_svg([0, 1], [0, 1], [{"name": "x"}]),
    "sp_minus_inf": lambda: export_s_parameters_svg([1e9, 2e9], [-INF, -20], [-1, -1]),
    "sp_empty": lambda: export_s_parameters_svg([], [], []),
    "smith_short": lambda: export_smith_chart_svg(complex(0, 0)),
    "smith_open": lambda: export_smith_chart_svg(complex(1e12, 0)),
    "smith_minus1": lambda: export_smith_chart_svg(complex(-1, 0)),
    "smith_active": lambda: export_smith_chart_svg(complex(-3, 1)),
    "smith_nan": lambda: export_smith_chart_svg(complex(NAN, 0)),
    "spec_nan": lambda: export_spectrogram_svg([0, 1], [0, 10], [[0, NAN], [0, 0]]),
    "spec_ragged": lambda: export_spectrogram_svg([0, 1], [0, 10], [[0, 1], [0]]),
    "spec_empty": lambda: export_spectrogram_svg([], [], []),
    "fdm_empty": lambda: export_fdm_spectrum_svg([]),
    "fdm_bad_bw": lambda: export_fdm_spectrum_svg([("A", 10.0, -1.0), ("B", 20.0, NAN)]),
    "ber_zero": lambda: export_ber_waterfall_svg({"BPSK": ([0, 5, 10], [0.08, 0.0, 4e-6], "#f00")}),
    "ber_empty": lambda: export_ber_waterfall_svg({}),
}


@pytest.mark.parametrize("name", sorted(ROBUST_CASES))
def test_degenerate_inputs_produce_valid_documents(name):
    assert_contract(ROBUST_CASES[name]())


@pytest.mark.parametrize("name,fn,note_expected", [
    ("stem", lambda: export_stem_svg([0, 1, 2], [1.0, NAN, 2.0]), True),
    ("pz", lambda: export_pole_zero_svg([complex(NAN, 0), 0.5], []), True),
    ("fr", lambda: export_frequency_response_svg([0, 0.25, 0.5], [0, -300, -40]), True),
    ("const", lambda: export_constellation_svg("Q", [("0", 1, 1)], [(50, 50)], 10.0), True),
    ("lb", lambda: export_link_budget_svg([("a", NAN), ("P_rx", -80.0)], 15.0), True),
    ("conv", lambda: export_convolution_regimes_svg([0, 1], [0, 1], [{"name": "x"}]), True),
    ("spec", lambda: export_spectrogram_svg([0, 1], [0, 10], [[0, NAN], [0, 0]]), True),
    ("ber", lambda: export_ber_waterfall_svg({"B": ([0, 5], [0.08, 0.0], "#f00")}), True),
    ("smith", lambda: export_smith_chart_svg(complex(-3, 1)), True),
    ("stem_clean", lambda: export_stem_svg([0, 1], [1.0, 2.0]), False),
])
def test_omitted_or_clipped_data_is_announced(name, fn, note_expected):
    """Nothing is dropped or clipped silently: a visible note says so."""
    root = assert_contract(fn())
    assert bool(find(root, "note")) is note_expected


# ---------------------------------------------------------------------------
# 3. Data fidelity, exporter by exporter
# ---------------------------------------------------------------------------

def test_stem_marks_invert_to_input_through_labels():
    ns = [-3, -2, -1, 0, 1, 2, 3, 4]
    vals = [0.5, -1.25, 2.0, 0.0, 3.5, -0.75, 1.0, NAN]
    root = assert_contract(export_stem_svg(ns, vals))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    marks = find(root, "data-stem")
    finite = [(n, v) for n, v in zip(ns, vals) if math.isfinite(v)]
    assert len(marks) == len(finite)
    assert_visible(root, "stem-clip", ys=[float(e.get("cy")) for e in marks], what="stems")
    for el, (n, v) in zip(marks, finite):
        close_px(float(el.get("cx")), fx(n), f"n={n}")
        close_px(float(el.get("cy")), fy(v), f"x[{n}]")


def test_stem_x_labels_are_decimated_for_long_sequences():
    root = assert_contract(export_stem_svg(list(range(500)), [1.0] * 500))
    assert 2 <= len(find(root, "tick-x")) <= 12


def test_pole_zero_positions_scale_unit_circle_and_multiplicity():
    poles = [0.5 + 0.5j, 0.5 - 0.5j, -0.8, -0.8]
    zeros = [1.0, -1.0j]
    root = assert_contract(export_pole_zero_svg(poles, zeros, is_z_plane=True))
    fx, _, ax = axis_map(root, "tick-x", "x")
    fy, _, ay = axis_map(root, "tick-y", "y")
    assert abs(ax - ay) < 1e-6, "Re e Im deben tener la misma escala (ejes cuadrados)"
    uc = find(root, "unit-circle")[0]
    close_px(float(uc.get("r")), fx(1.0) - fx(0.0), "radio del círculo unidad")
    centres = []
    for g in find(root, "data-pole"):
        ls = [c for c in g if _tag(c) == "line"]
        xs = [float(ls[0].get("x1")), float(ls[0].get("x2"))]
        ys = [float(ls[0].get("y1")), float(ls[0].get("y2"))]
        centres.append((sum(xs) / 2, sum(ys) / 2))
    assert len(centres) == 3  # the double pole is drawn once
    for p in {0.5 + 0.5j, 0.5 - 0.5j, -0.8 + 0j}:
        assert any(abs(cx - fx(p.real)) <= PX_TOL and abs(cy - fy(p.imag)) <= PX_TOL for cx, cy in centres)
    mult = find(root, "multiplicity")
    assert [text_of(m) for m in mult] == ["2"]
    zs = find(root, "data-zero")
    for z in zeros:
        assert any(abs(float(e.get("cx")) - fx(z.real)) <= PX_TOL and abs(float(e.get("cy")) - fy(z.imag)) <= PX_TOL for e in zs)


@pytest.mark.parametrize("poles,z_plane,stable", [
    ([0.999], True, True),
    ([1.0], True, False),
    ([1.2j], True, False),
    ([-1e-6], False, True),
    ([0.0], False, False),
    ([], True, True),
])
def test_pole_zero_stability_badge_boundaries(poles, z_plane, stable):
    root = assert_contract(export_pole_zero_svg(poles, [], is_z_plane=z_plane))
    txt = text_of(find(root, "stability")[0])
    assert ("Estable" in txt and "Inestable" not in txt) is stable


def test_bode_log_axis_and_unwrapped_phase_invert():
    f = [1.0, 3.0, 10.0, 30.0, 100.0, 300.0, 1000.0]
    mag = [0.0, -0.4, -3.0, -10.5, -20.0, -29.5, -40.0]
    pha = [-5.0, -20.0, -90.0, -150.0, -200.0, -250.0, -270.0]
    root = assert_contract(export_bode_svg(f, mag, pha))
    fx, _, _ = axis_map(root, "tick-x", "x")  # decade labels 10^k -> k
    fm, _, _ = axis_map(root, "tick-mag", "y")
    fp, _, _ = axis_map(root, "tick-pha", "y")
    pm = points(find(root, "data-mag")[0])
    pp = points(find(root, "data-pha")[0])
    for (x, y), fi, m in zip(pm, f, mag):
        close_px(x, fx(math.log10(fi)), f"f={fi}")
        close_px(y, fm(m), f"|H|({fi})")
    for (x, y), p in zip(pp, pha):
        close_px(y, fp(p), f"fase {p}")
    assert_visible(root, "bode-pha-clip", ys=[y for _, y in pp], what="fase")
    assert_visible(root, "bode-mag-clip", ys=[y for _, y in pm], what="módulo")
    labels = [_parse_label(text_of(e)) for e in find(root, "tick-pha")]
    assert min(labels) <= -270.0, "la fase desenrollada debe quedar dentro del eje"


def test_bode_linear_axis_and_gap_at_non_finite():
    f = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    mag = [0.0, -1.0, NAN, -6.0, -12.0, -20.0]
    root = assert_contract(export_bode_svg(f, mag, [0.0] * 6))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fm, _, _ = axis_map(root, "tick-mag", "y")
    runs = find(root, "data-mag")
    assert len(runs) == 2, "el NaN debe partir la traza en dos"
    finite = [(fi, m) for fi, m in zip(f, mag) if math.isfinite(m)]
    pts = [p for r in runs for p in points(r)]
    for (x, y), (fi, m) in zip(pts, finite):
        close_px(x, fx(fi))
        close_px(y, fm(m))


def test_frequency_response_template_follows_real_span():
    F = [k / 20.0 for k in range(21)]  # 0..1, not 0..0.5
    mag = [0.0 if x < 0.3 else -60.0 for x in F]
    root = assert_contract(export_frequency_response_svg(F, mag, template_bounds=(0.3, 0.6, 1.0, 50.0)))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    pas = find(root, "template-pass")[0]
    stp = find(root, "template-stop")[0]
    close_px(float(pas.get("x")), fx(0.0))
    close_px(float(pas.get("x")) + float(pas.get("width")), fx(0.3))
    close_px(float(stp.get("x")), fx(0.6))
    close_px(float(stp.get("x")) + float(stp.get("width")), fx(1.0), "la banda atenuada llega a F_max")
    assert_visible(root, "fr-clip", ys=[y for _, y in points(find(root, "data-mag")[0])], what="|H|")
    tol = find(root, "tolerance")
    assert_visible(root, "fr-clip", ys=[float(t.get("y1")) for t in tol], what="tolerancias")
    got = sorted(float(t.get("y1")) for t in tol)
    for g, v in zip(got, sorted(fy(v) for v in (-1.0, -50.0))):
        close_px(g, v, "línea de tolerancia")
    for (x, y), Fi, m in zip(points(find(root, "data-mag")[0]), F, mag):
        close_px(x, fx(Fi))
        close_px(y, fy(m))


def test_windowed_spectrum_unnormalised_peak_not_clamped():
    F = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]
    mag = [-30.0, 5.0, 20.0, 5.0, -30.0, -45.0]
    root = assert_contract(export_windowed_spectrum_svg(F, mag, sidelobe_db=-13.3))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    for (x, y), Fi, m in zip(points(find(root, "data-mag")[0]), F, mag):
        close_px(x, fx(Fi))
        close_px(y, fy(m), f"{m} dB")
    close_px(float(find(root, "sidelobe")[0].get("y1")), fy(-13.3))
    assert_visible(root, "win-clip", ys=[y for _, y in points(find(root, "data-mag")[0])], what="espectro")


@pytest.mark.parametrize("f_max,fs", [(100.0, 300.0), (100.0, 150.0), (100.0, 50.0), (10.0, 7.0)])
def test_sampling_replicas_cover_visible_band(f_max, fs):
    root = assert_contract(export_sampling_spectrum_svg(f_max, fs))
    fx, _, _ = axis_map(root, "tick-x", "x")
    R = max(1.8 * fs, 2.5 * f_max)
    expected = {k for k in range(-1000, 1001) if (k * fs - f_max) < R and (k * fs + f_max) > -R}
    reps = find(root, "data-replica")
    assert {int(e.get("data-k")) for e in reps} == expected
    for e in reps:
        k = int(e.get("data-k"))
        (x0, _), (xa, _), (x1, _) = points(e)
        close_px(xa, fx(k * fs), f"vértice k={k}")
        close_px(x0, fx(k * fs - f_max))
        close_px(x1, fx(k * fs + f_max))
    status = text_of(find(root, "status")[0])
    assert ("Aliasing" in status) is (fs < 2 * f_max)


def test_sampling_invalid_parameters_render_reason():
    root = assert_contract(export_sampling_spectrum_svg(100.0, 0.0, reconstructor="zoh"))
    assert "no válidos" in "".join(root.itertext())


@pytest.mark.parametrize("bits,v_max,mid_tread", [(1, 1.0, True), (2, 1.0, False), (3, 2.5, True), (4, 0.05, False)])
def test_quantizer_staircase_matches_closed_form(bits, v_max, mid_tread):
    root = assert_contract(export_quantization_svg(bits, v_max=v_max, mid_tread=mid_tread))
    fy, _, _ = axis_map(root, "tick-q", "y")
    fx, _, _ = axis_map(root, "tick-x", "x")
    L = 2 ** bits
    delta = 2 * v_max / L
    off = 0.0 if mid_tread else 0.5
    levels = [-v_max + (k + off) * delta for k in range(L)]  # independent closed form
    steps = find(root, "data-step")
    assert len(steps) == L
    for el, lv in zip(steps, levels):
        assert math.isclose(float(el.get("data-level")), lv, rel_tol=0, abs_tol=1e-12)
        close_px(float(el.get("y1")), fy(lv), f"nivel {lv}")
    for j in range(1, L):  # decision thresholds at midpoints between levels
        thr = 0.5 * (levels[j - 1] + levels[j])
        close_px(float(steps[j].get("x1")), fx(thr), f"umbral {thr}")
    labels = [_parse_label(text_of(e)) for e in find(root, "tick-q")]
    assert any(abs(v - v_max) < 1e-9 for v in labels if v is not None), "la escala debe mostrar +V_max"
    assert any(abs(v + v_max) < 1e-9 for v in labels if v is not None), "la escala debe mostrar −V_max"


def test_quantizer_high_resolution_uses_envelope_inside_canvas():
    root = assert_contract(export_quantization_svg(16))
    assert find(root, "data-envelope") and find(root, "data-error-band")
    assert not find(root, "data-step")
    assert find(root, "note")


def test_constellation_points_labels_and_boundaries_from_geometry():
    pts16 = [(f"{i}{q}", float(i), float(q)) for i in (-3, -1, 1, 3) for q in (-3, -1, 1, 3)]
    root = assert_contract(export_constellation_svg("16QAM sin normalizar", pts16, [(0.9, 1.2)], 12.0))
    fx, _, ax = axis_map(root, "tick-x", "x")
    fy, _, ay = axis_map(root, "tick-y", "y")
    assert abs(ax - ay) < 1e-6
    ideal = find(root, "data-ideal")
    assert len(ideal) == 16
    for el, (_, i, q) in zip(ideal, pts16):
        close_px(float(el.get("cx")), fx(i))
        close_px(float(el.get("cy")), fy(q))
    assert sorted(float(e.get("data-i")) for e in find(root, "decision") if e.get("data-i")) == [-2.0, 0.0, 2.0]
    assert sorted(float(e.get("data-q")) for e in find(root, "decision") if e.get("data-q")) == [-2.0, 0.0, 2.0]
    for b in find(root, "bits"):
        assert b.get("fill") == _C.ink, "las etiquetas de bits deben usar el color de tinta (legibles)"
        assert b.get("fill") != _C.accent_ink


def test_constellation_psk_boundaries_are_angular_bisectors():
    pts = [(str(k), math.cos((2 * k + 1) * math.pi / 8), math.sin((2 * k + 1) * math.pi / 8)) for k in range(8)]
    root = assert_contract(export_constellation_svg("8PSK rotada", pts, [], 10.0))
    angs = sorted(float(e.get("data-angle")) for e in find(root, "decision"))
    expected = sorted((k * math.pi / 4) % (2 * math.pi) for k in range(8))
    assert all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(angs, expected))


def test_constellation_irregular_geometry_draws_no_boundaries():
    root = assert_contract(export_constellation_svg("x", [("a", 1, 0), ("b", 0, 2), ("c", -1, -1)], [], 10.0))
    assert not find(root, "decision")


def test_eye_traces_axes_opening_and_no_percent():
    t = [-1.0 + k * 0.125 for k in range(17)]
    traces = [[math.cos(math.pi * x / 2) * s for x in t] for s in (1.0, -1.0, 0.8)]
    root = assert_contract(export_eye_diagram_svg(t, traces, 0.35, 1.6))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    tr = find(root, "data-trace")
    assert len(tr) == 3
    for el, vals in zip(tr, traces):
        for (x, y), ti, v in zip(points(el), t, vals):
            close_px(x, fx(ti))
            close_px(y, fy(v))
    assert_visible(root, "eye-clip", ys=[y for el in tr for _, y in points(el)], what="trazas")
    bar = find(root, "eye-opening")[0]
    close_px(abs(float(bar.get("y2")) - float(bar.get("y1"))), abs(fy(0.8) - fy(-0.8)), "apertura 1.6")
    assert "%" not in text_of(find(root, "badge")[0])
    close_px(float(find(root, "sample-instant")[0].get("x1")), fx(0.0))


def test_eye_sample_instant_only_when_zero_in_span():
    root = assert_contract(export_eye_diagram_svg([0.5, 1.0, 1.5], [[0, 1, 0]], 0.35, 0.0))
    assert not find(root, "sample-instant")


def test_link_budget_levels_lines_and_no_invented_values():
    levels = [("P_tx", 30.0), ("PIRE / EIRP (+G_tx)", 45.0), ("Camí (-L_fs)", -105.0), ("P_rx Final (-Rx Loss)", -90.0)]
    root = assert_contract(export_link_budget_svg(levels, 8.0))
    fy, _, _ = axis_map(root, "tick-y", "y")
    bars = find(root, "data-level")
    y0 = fy(0.0)
    for el, (_, v) in zip(bars, levels):
        top = float(el.get("y"))
        bottom = top + float(el.get("height"))
        level_px = top if v >= 0 else bottom
        close_px(level_px, fy(v), f"nivel {v} dBm")
        close_px(bottom if v >= 0 else top, y0, "barra desde 0 dBm")
    assert_visible(root, "lb-clip", ys=[fy(v) for _, v in levels], what="niveles")
    assert not find(root, "noise-floor"), "sin N_floor dado no se inventa uno"
    close_px(float(find(root, "sensitivity")[0].get("y1")), fy(-98.0), "S = P_rx − margen")
    for v in find(root, "value"):
        assert v.get("fill") == _C.ink


def test_link_budget_uses_given_floor_and_sensitivity():
    root = assert_contract(export_link_budget_svg([("P_rx", -90.0)], 8.0, noise_floor_dbm=-120.0, sensitivity_dbm=-98.0))
    fy, _, _ = axis_map(root, "tick-y", "y")
    close_px(float(find(root, "noise-floor")[0].get("y1")), fy(-120.0))
    close_px(float(find(root, "sensitivity")[0].get("y1")), fy(-98.0))


def test_radar_correlation_threshold_and_peak_fidelity():
    tau = list(range(-5, 6))
    r = [0.05, 0.1, 0.0, -0.2, 0.3, 1.4, 0.3, 0.0, 0.1, 0.05, 0.0]
    root = assert_contract(export_radar_correlation_svg(tau, r, peak_delay=0, threshold=2.0))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    for (x, y), t, c in zip(points(find(root, "data-corr")[0]), tau, r):
        close_px(x, fx(t))
        close_px(y, fy(c))
    close_px(float(find(root, "threshold")[0].get("y1")), fy(2.0), "umbral dentro del eje")
    assert_visible(root, "radar-clip", ys=[float(find(root, "threshold")[0].get("y1"))], what="umbral")
    pk = find(root, "peak")[0]
    close_px(float(pk.get("cy")), fy(1.4))
    assert "Bajo Umbral" in text_of(find(root, "status")[0])


def test_radar_peak_not_in_lags_is_not_invented():
    root = assert_contract(export_radar_correlation_svg([0, 1, 2], [0.1, 1.0, 0.2], peak_delay=7, threshold=0.5))
    assert not find(root, "peak")
    assert "Sin pico" in text_of(find(root, "status")[0])


def test_convolution_regimes_from_engine_partition_the_samples():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    from academic_core.domain.signals.conv_view import linear_convolve_discrete

    def sig(vals):
        return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1.0, count=len(vals)), values=tuple(vals))

    res = linear_convolve_discrete(sig([1.0, 1.0, 1.0]), sig([1.0, 2.0, 3.0, 4.0, 5.0]))
    n = [res.n_ini + k for k in range(res.length)]
    y = list(res.signal.values)
    root = assert_contract(export_convolution_regimes_svg(n, y, list(res.regimes)))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    for (x, yy), ni, yi in zip(points(find(root, "data-y")[0]), n, y):
        close_px(x, fx(ni))
        close_px(yy, fy(yi))
    rects = find(root, "regime")
    assert len(rects) == len(res.regimes)
    for ni in n:  # every output sample lies in exactly one shaded regime
        owners = [r for r in rects if float(r.get("data-lo")) < ni < float(r.get("data-hi"))]
        assert len(owners) == 1, f"n={ni} en {len(owners)} regímenes"
        r0 = owners[0]
        x_lo, x_hi = float(r0.get("x")), float(r0.get("x")) + float(r0.get("width"))
        assert x_lo - PX_TOL <= fx(ni) <= x_hi + PX_TOL


def test_s_parameters_amplifier_gain_not_clamped_and_legend():
    f = [1e9, 1.5e9, 2e9, 2.5e9, 3e9]
    s11 = [-8.0, -15.0, -25.0, -14.0, -9.0]
    s21 = [12.0, 14.5, 15.0, 14.0, 11.0]
    root = assert_contract(export_s_parameters_svg(f, s11, s21, min_s11_point=(2e9, -25.0)))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    scale = float(find(root, "axis-unit")[0].get("data-scale"))
    for cls, tr in (("data-s11", s11), ("data-s21", s21)):
        for (x, y), fi, v in zip(points(find(root, cls)[0]), f, tr):
            close_px(x, fx(fi / scale))
            close_px(y, fy(v), f"{cls} {v} dB")
    for cls in ("data-s11", "data-s21"):
        pts = points(find(root, cls)[0])
        assert_visible(root, "sp-clip", ys=[y for _, y in pts], what=cls)
    legend = find(root, "legend")[0]
    assert "S11" in text_of(legend) and "S21" in text_of(legend)
    dashes = {find(root, c)[0].get("stroke-dasharray") for c in ("data-s11", "data-s21")}
    assert len(dashes) == 2, "las trazas deben distinguirse también por patrón"


def test_s_parameters_length_mismatch_is_reported():
    root = assert_contract(export_s_parameters_svg([1e9, 2e9, 3e9], [-10.0, -20.0], [-1.0, -1.0, -1.0]))
    assert "S11" in text_of(find(root, "note")[0])
    assert find(root, "data-s11")


@pytest.mark.parametrize("z", [complex(1.5, 0.8), complex(0.2, -0.4), complex(1, 0), complex(3, 0)])
def test_smith_gamma_position_matches_reflection_coefficient(z):
    root = assert_contract(export_smith_chart_svg(z))
    uc = find(root, "unit-circle")[0]
    cx, cy, R = float(uc.get("cx")), float(uc.get("cy")), float(uc.get("r"))
    g = (z - 1) / (z + 1)  # independent oracle
    pt = find(root, "data-gamma")[0]
    close_px(float(pt.get("cx")), cx + g.real * R)
    close_px(float(pt.get("cy")), cy - g.imag * R)
    yp = find(root, "data-y")[0]
    close_px(float(yp.get("cx")), cx - g.real * R, "y_L = −Γ")
    assert f"|Γ|={abs(g):.3f}" in text_of(find(root, "badge")[0])


def test_smith_active_load_reports_true_gamma():
    z = complex(-3, 1)
    g = (z - 1) / (z + 1)
    root = assert_contract(export_smith_chart_svg(z))
    assert f"|Γ|={abs(g):.3f}" in text_of(find(root, "badge")[0])
    assert abs(g) > 1 and "activa" in text_of(find(root, "note")[0])


def test_smith_minus_one_has_no_point():
    root = assert_contract(export_smith_chart_svg(complex(-1, 0)))
    assert not find(root, "data-gamma")
    assert "no definido" in text_of(find(root, "note")[0])


def test_spectrogram_square_matrix_not_transposed_and_cells_under_labels():
    times = [0.0, 0.5, 1.0]
    freqs = [0.0, 100.0, 200.0]
    mat_ft = [[-10.0, -20.0, -30.0], [-40.0, -50.0, -60.0], [-70.0, -80.0, -90.0]]  # rows = freqs
    root = assert_contract(export_spectrogram_svg(times, freqs, mat_ft, layout="freq_time"))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")
    cells = {float(c.get("data-db")): c for c in find(root, "cell")}
    for r, f in enumerate(freqs):
        for c, t in enumerate(times):
            el = cells[mat_ft[r][c]]
            xc = float(el.get("x")) + (float(el.get("width")) - 0.4) / 2
            yc = float(el.get("y")) + (float(el.get("height")) - 0.4) / 2
            close_px(xc, fx(t), f"celda t={t}")
            close_px(yc, fy(f), f"celda f={f}")
    # 'auto' also takes a square matrix as [n_freqs][n_times]
    root2 = assert_contract(export_spectrogram_svg(times, freqs, mat_ft))
    assert [c.get("data-db") for c in find(root2, "cell")] == [c.get("data-db") for c in find(root, "cell")]


def test_spectrogram_colour_scale_is_calibrated_and_nan_neutral():
    root = assert_contract(export_spectrogram_svg([0, 1], [0, 10], [[40.0, NAN], [10.0, -20.0]], layout="freq_time"))
    cbar = [_parse_label(text_of(e)) for e in find(root, "tick-cbar")]
    assert max(cbar) <= 40.0 + 1e-9 and max(cbar) >= 30.0, "la barra de color debe llegar al máximo real"
    assert min(cbar) >= 40.0 - 80.0 - 1e-9
    assert len(find(root, "cell-nan")) == 1


def test_fdm_bands_follow_engine_and_overlap_agrees_with_engine():
    from academic_core.domain.signals.modulation import FDMChannel, check_fdm_spectral_overlap

    chans = [("C1", 10.0, 10.0), ("C2", 25.0, 10.0), ("C3", 60.0, 5.0)]
    root = assert_contract(export_fdm_spectrum_svg(chans))
    fx, _, _ = axis_map(root, "tick-x", "x")
    for el, (_, fc, bw) in zip(find(root, "data-band"), chans):
        lo, hi = fc - bw, fc + bw  # one-sided B: DSB band [fc - B, fc + B]
        assert float(el.get("data-lo")) == lo and float(el.get("data-hi")) == hi
        (x0, _), _apex, (x1, _) = points(el)
        close_px(x0, fx(lo))
        close_px(x1, fx(hi))
    report = check_fdm_spectral_overlap([FDMChannel(name=n, carrier_hz=fc, bandwidth_hz=b) for n, fc, b in chans], fm_hz=1000.0)
    engine_pair_overlap = any(o[1] not in ("origin", "nyquist") for o in report.overlaps)
    assert bool(find(root, "overlap")) is engine_pair_overlap is True
    ov = find(root, "overlap")[0]
    assert float(ov.get("data-lo")) == 15.0 and float(ov.get("data-hi")) == 20.0


def test_fdm_separated_channels_have_no_overlap():
    root = assert_contract(export_fdm_spectrum_svg([("A", 10.0, 4.0), ("B", 30.0, 4.0)]))
    assert not find(root, "overlap")
    assert "sin solape" in text_of(find(root, "status")[0])


def test_ber_log_axis_inverts_and_zero_breaks_curve():
    eb = [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    ber = [7.9e-2, 3.8e-2, 1.25e-2, 2.4e-3, 1.9e-4, 3.9e-6]
    root = assert_contract(export_ber_waterfall_svg({"BPSK": (eb, ber, "#1f77b4"), "Cero": ([0, 5, 10], [1e-2, 0.0, 1e-9], "#d62728")}))
    fx, _, _ = axis_map(root, "tick-x", "x")
    fy, _, _ = axis_map(root, "tick-y", "y")  # labels 10^k -> k
    curve = [e for e in find(root, "data-ber") if e.get("data-name") == "BPSK"][0]
    assert_visible(root, "ber-clip", xs=[x for x, _ in points(curve)], ys=[y for _, y in points(curve)], what="BER")
    for (x, y), e, b in zip(points(curve), eb, ber):
        close_px(x, fx(e))
        close_px(y, fy(math.log10(b)), f"BER {b}")
    assert not [e for e in find(root, "data-ber") if e.get("data-name") == "Cero"], "dos puntos aislados no forman polilínea"
    assert len(find(root, "data-ber-point")) == 2
    labels = [_parse_label(text_of(e)) for e in find(root, "tick-y")]
    assert min(labels) <= -9, "el eje debe bajar hasta la BER mínima"
    dashes = [e.get("stroke-dasharray") for e in find(root, "legend")[0] if _tag(e) == "line"]
    assert len(set(dashes)) == 2


# ---------------------------------------------------------------------------
# 4. A real SVG consumer: Qt's QSvgRenderer accepts every exporter output
# ---------------------------------------------------------------------------

CONSUMER_CASES = {
    "stem": lambda: export_stem_svg([0, 1, 2, 3], [1.0, -2.0, 1.0, 0.5]),
    "pole_zero": lambda: export_pole_zero_svg([0.5 + 0.5j, 0.5 - 0.5j], [1.0], roc_radius=0.8),
    "bode": lambda: export_bode_svg([1, 10, 100, 1000], [0, -3, -20, -40], [0, -45, -90, -135]),
    "freq_response": lambda: export_frequency_response_svg([0, 0.25, 0.5], [0, -3, -40], template_bounds=(0.1, 0.3, 1.0, 40.0)),
    "windowed": lambda: export_windowed_spectrum_svg([0, 0.2, 0.4], [-80, -12, -80]),
    "sampling": lambda: export_sampling_spectrum_svg(100.0, 150.0, reconstructor="zoh"),
    "quantization": lambda: export_quantization_svg(3),
    "constellation": lambda: export_constellation_svg("QPSK", [("00", 1, 1), ("01", -1, 1), ("11", -1, -1), ("10", 1, -1)], [(0.9, 1.1)], 10.0, 1e-3),
    "eye": lambda: export_eye_diagram_svg([-1, 0, 1], [[0, 1, 0], [0, -1, 0]], 0.35, 1.8),
    "link_budget": lambda: export_link_budget_svg([("P_tx", 30.0), ("P_rx", -80.0)], 10.0),
    "radar": lambda: export_radar_correlation_svg([0, 1, 2], [0.1, 1.0, 0.2], peak_delay=1, threshold=0.5),
    "convolution": lambda: export_convolution_regimes_svg([0, 1, 2], [0, 1, 0], [{"name": "r", "start_idx": 0, "end_idx": 1}]),
    "s_parameters": lambda: export_s_parameters_svg([1e9, 2e9], [-10, -20], [-1, -1]),
    "smith": lambda: export_smith_chart_svg(complex(1.5, 0.8)),
    "spectrogram": lambda: export_spectrogram_svg([0, 1], [0, 10], [[0, -10], [-5, -15]], layout="freq_time"),
    "fdm": lambda: export_fdm_spectrum_svg([("A", 10.0, 2.0), ("B", 20.0, 2.0)]),
    "ber": lambda: export_ber_waterfall_svg({"BPSK": ([0, 5, 10], [0.08, 6e-3, 4e-6], "#1f77b4")}),
    "xy_curves": lambda: export_xy_curves_svg(CurvePlotSpec(
        "ROC", "P_FA", "P_D", (curve_series("ROC", [0.0, 0.1, 0.5, 1.0], [0.0, 0.6, 0.9, 1.0], markers=True),
                               curve_series("Azar", [0.0, 1.0], [0.0, 1.0])),
        x_range=(0.0, 1.0), y_range=(0.0, 1.0), ref_lines=(RefLine("y", 0.5, "ref"),))),
}


def test_consumer_inventory_covers_all_eighteen_exporters():
    assert len(CONSUMER_CASES) == 18


@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_qt_svg_renderer_accepts_and_draws(name, qapp):
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    data = CONSUMER_CASES[name]()
    assert_contract(data)
    r = QSvgRenderer(QByteArray(data.encode("utf-8")))
    assert r.isValid(), f"{name}: QSvgRenderer rechaza el documento"
    img = QImage(r.defaultSize(), QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    r.render(p)
    p.end()
    colours = {img.pixel(x, y) for x in range(0, img.width(), 7) for y in range(0, img.height(), 7)}
    assert len(colours) > 3, f"{name}: renderizado vacío"
    # No theme token is pure black (ink is #111111 / #F5F5F5): a block of
    # #000000 means the consumer could not parse a paint (e.g. CSS rgba(),
    # which QSvgRenderer paints black — found by the render gallery).
    from PySide6.QtGui import QColor as _QC

    black = sum(1 for x in range(0, img.width(), 2) for y in range(0, img.height(), 2)
                if _QC.fromRgba(img.pixel(x, y)).getRgb() == (0, 0, 0, 255))
    total = (img.width() // 2 + 1) * (img.height() // 2 + 1)
    assert black / total < 0.002, f"{name}: {black / total:.1%} de píxeles negro puro (pintura no soportada)"


@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_paints_are_svg11_portable(name):
    """SVG 1.1 / Tiny 1.2 paints only: no CSS rgba()/hsl() colour functions."""
    data = CONSUMER_CASES[name]()
    assert "rgba(" not in data and "hsl(" not in data, f"{name}: color CSS no portable"


def test_svg_portable_rewrites_rgba_exactly():
    from academic_core.ui.signals_plot_common import svg_portable

    out = svg_portable('<rect fill="rgba(63,114,167,0.18)" stroke="rgba( 1, 2, 3, 1 )"/>')
    assert out == '<rect fill="#3f72a7" fill-opacity="0.18" stroke="#010203" stroke-opacity="1"/>'


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])
