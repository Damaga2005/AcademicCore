# SPDX-License-Identifier: MIT
"""Canvas core contract (CI-4 §3.8.1): the suite both clients must pass.

The schematic editor is the first client; DL-3 will be the second. The core
is neutral and Qt-free, so this suite runs without a display and pins the
behaviour the clients rely on: viewport maths, culling, selection, routing,
styles, the mini-map, the rule engine and the reference command stack.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pytest

from academic_core.ui.canvas import (
    ANSI, IEC, Bounds, MiniMap, Rule, RuleEngine, Selection, SnapshotStack,
    SpatialIndex, Viewport, get_style, orthogonal, style_ids,
)
from academic_core.ui.canvas.document import CanvasDoc
from academic_core.ui.canvas.routing import length


# -- a client-shaped document -------------------------------------------------------------------------
@dataclass
class FakeDoc:
    """Minimal document a client would hand the core."""

    boxes: dict = field(default_factory=dict)
    anchors: list = field(default_factory=list)
    lines: list = field(default_factory=list)

    def elements(self):
        return list(self.boxes.items())

    def pins(self):
        return list(self.anchors)

    def wires(self):
        return list(self.lines)

    def validate(self):
        return [] if self.boxes else ["vacío"]


def test_a_document_only_has_to_answer_four_questions():
    doc = FakeDoc(boxes={"a": Bounds(0, 0, 2, 2)})
    assert isinstance(doc, CanvasDoc)
    assert list(doc.elements())[0][0] == "a"
    assert doc.validate() == []


# -- viewport -----------------------------------------------------------------------------------------
def test_grid_and_pixels_round_trip():
    v = Viewport(grid=20, zoom=1.5, pan_x=13, pan_y=-7)
    for gx, gy in ((0, 0), (3, -2), (-4, 5)):
        px, py = v.to_px(gx, gy)
        assert v.to_grid(px, py) == (gx, gy)


def test_fit_frames_every_point_inside_the_widget():
    v = Viewport(grid=20)
    v.fit([(-6, -3), (6, 3)], width=600, height=300)
    for gx, gy in ((-6, -3), (6, 3)):
        px, py = v.to_px(gx, gy)
        assert 0 <= px <= 600 and 0 <= py <= 300
    assert v.zoom <= v.max_zoom


def test_zoom_keeps_the_grid_point_under_the_cursor():
    v = Viewport(grid=20, zoom=1.0, pan_x=0, pan_y=0)
    before = v.to_grid(120, 80)
    v.zoom_at(1.12, 120, 80)
    after = v.to_px(*before)
    assert abs(after[0] - 120) < 1e-6 and abs(after[1] - 80) < 1e-6
    assert v.zoom > 1.0


def test_zoom_is_clamped_at_both_ends():
    v = Viewport(grid=20, zoom=1.0)
    for _ in range(50):
        v.zoom_at(1.2, 0, 0)
    assert v.zoom == v.max_zoom
    for _ in range(100):
        v.zoom_at(1 / 1.2, 0, 0)
    assert v.zoom == v.min_zoom


def test_visible_box_is_what_culling_uses():
    v = Viewport(grid=20, zoom=1.0, pan_x=0, pan_y=0)
    box = v.visible_grid_box(200, 100)
    assert box.contains(0, 0) and box.contains(10, 5)
    assert not box.contains(100, 100)


# -- spatial index ------------------------------------------------------------------------------------
def test_spatial_query_and_point_hit_in_insertion_order():
    idx = SpatialIndex(cell=8)
    idx.insert("a", Bounds(0, 0, 4, 4))
    idx.insert("b", Bounds(2, 2, 6, 6))
    idx.insert("c", Bounds(50, 50, 54, 54))
    assert idx.query(Bounds(-1, -1, 3, 3)) == ["a", "b"]
    assert idx.at(3, 3) == ["a", "b"]
    assert idx.at(100, 100) == []
    assert len(idx) == 3


def test_spatial_remove_and_move_keep_the_index_honest():
    idx = SpatialIndex(cell=4)
    idx.insert("a", Bounds(0, 0, 2, 2))
    assert idx.at(1, 1) == ["a"]
    idx.move("a", Bounds(40, 40, 42, 42))
    assert idx.at(1, 1) == [] and idx.at(41, 41) == ["a"]
    idx.remove("a")
    assert "a" not in idx and len(idx) == 0


def test_empty_query_and_empty_index_do_not_raise():
    idx = SpatialIndex()
    assert idx.query(Bounds(0, 0, 1, 1)) == []
    idx.remove("nada")  # removing what was never there is a no-op


# -- selection ----------------------------------------------------------------------------------------
def test_selection_add_remove_toggle_is_immutable():
    a = Selection()
    b = a.add("x", "y")
    assert a.ids == frozenset() and b.ids == frozenset({"x", "y"})
    assert b.remove("x").ids == frozenset({"y"})
    assert b.toggle("x").ids == frozenset({"y"})
    assert b.toggle("z").ids == frozenset({"x", "y", "z"})
    assert list(b) == ["x", "y"] and len(b) == 2 and bool(b)


def test_marquee_touch_and_inside_modes_differ():
    idx = SpatialIndex(cell=8)
    idx.insert("inside", Bounds(2, 2, 4, 4))
    idx.insert("clips", Bounds(4, 4, 9, 9))
    box = Bounds(0, 0, 5, 5)
    assert list(Selection().marquee(idx, box, "touch")) == ["clips", "inside"]
    assert list(Selection().marquee(idx, box, "inside")) == ["inside"]


# -- routing ------------------------------------------------------------------------------------------
def test_aligned_points_are_one_straight_segment():
    assert orthogonal((0, 0), (10, 0)) == ((0, 0), (10, 0))
    assert orthogonal((0, 0), (0, 10)) == ((0, 0), (0, 10))


def test_misaligned_points_get_an_orthogonal_elbow_only():
    poly = orthogonal((0, 0), (10, 6))
    assert poly[0] == (0, 0) and poly[-1] == (10, 6)
    for (x0, y0), (x1, y1) in zip(poly, poly[1:]):
        assert x0 == x1 or y0 == y1, "todo segmento es horizontal o vertical"
    assert length(poly) == 16.0  # 10 across + 6 down, never the diagonal


def test_routing_modes_and_split_move_the_elbow():
    h = orthogonal((0, 0), (10, 6), mode="h")
    v = orthogonal((0, 0), (10, 6), mode="v")
    assert h[1] == (5.0, 0) and v[1] == (0, 3.0)
    quarter = orthogonal((0, 0), (10, 0 + 0), mode="h")  # already aligned
    assert quarter == ((0, 0), (10, 0))


# -- styles -------------------------------------------------------------------------------------------
def test_default_style_is_iec_and_unknown_ids_fall_back():
    assert get_style(None) is IEC
    assert get_style("ANSI ") is ANSI
    assert get_style("inventado") is IEC
    assert IEC.resistor == "rect" and ANSI.resistor == "zigzag"
    assert style_ids() == ("iec", "ansi")


# -- rules engine -------------------------------------------------------------------------------------
def test_rules_run_as_data_and_report_severity():
    doc = FakeDoc(boxes={"a": Bounds(0, 0, 1, 1), "b": Bounds(9, 9, 10, 10)})
    engine = RuleEngine([
        Rule("X-FAR", "aviso", lambda d: [("b", "lejos del resto")]),
        Rule("X-CLEAN", "info", lambda d: []),
    ])
    findings = engine.run(doc)
    assert [f.code for f in findings] == ["X-FAR"]
    assert findings[0].severity == "aviso" and "lejos" in findings[0].line()


def test_a_rule_with_an_unknown_severity_is_refused():
    with pytest.raises(ValueError):
        Rule("X", "grave", lambda d: [])


# -- reference command stack --------------------------------------------------------------------------
def test_command_stack_labels_undo_and_redo_without_reexecuting():
    calls = []

    def add(state, n):
        calls.append(n)
        return state + n

    stack = SnapshotStack(0)
    stack.apply("+1", add, 1)
    stack.apply("+2", add, 2)
    assert stack.state == 3 and stack.can_undo and stack.undo_label == "+2"
    assert stack.undo() and stack.state == 1
    assert stack.redo() and stack.state == 3
    assert calls == [1, 2], "redo moves a pointer, it does not recompute"


def test_command_stack_ends_and_limit():
    stack = SnapshotStack("a", limit=2)
    for s in ("b", "c", "d"):
        stack.push(s, s)
    assert len(stack._past) == 2  # the oldest state is dropped
    while stack.undo():
        pass
    assert stack.state == "b" and not stack.can_undo
    assert not stack.undo()  # empty end is False, never an exception


def test_an_invalid_history_limit_is_refused():
    with pytest.raises(ValueError):
        SnapshotStack(0, limit=0)


# -- mini-map -----------------------------------------------------------------------------------------
def test_minimap_fits_the_content_and_maps_a_click_back():
    mm = MiniMap(Bounds(0, 0, 100, 50), Bounds(20, 10, 60, 40), (0.0, 0.0, 200.0, 100.0))
    assert mm.scale == 2.0
    assert mm.content_rect() == (0.0, 0.0, 200.0, 100.0)
    assert mm.view_rect() == (40.0, 20.0, 80.0, 60.0)
    assert mm.grid_at(40.0, 20.0) == (20.0, 10.0)
    assert mm.grid_at(80.0, 60.0) == (40.0, 30.0)


def test_minimap_letterboxes_without_stretching_the_drawing():
    mm = MiniMap(Bounds(0, 0, 10, 10), Bounds(0, 0, 10, 10), (0.0, 0.0, 200.0, 100.0))
    assert mm.scale == 10.0                       # limited by the smaller side
    assert mm.content_rect() == (50.0, 0.0, 100.0, 100.0)


def test_minimap_survives_a_flat_or_empty_content():
    flat = MiniMap(Bounds(0, 0, 40, 0), Bounds(0, 0, 40, 0), (0.0, 0.0, 100.0, 100.0))
    assert flat.scale == 2.5                      # one axis is zero, the other rules
    empty = MiniMap(Bounds(0, 0, 0, 0), Bounds(0, 0, 0, 0), (0.0, 0.0, 100.0, 100.0))
    assert empty.scale == 1.0                     # both zero: no infinite zoom
    assert empty.grid_at(50.0, 50.0) == (0.0, 0.0)
