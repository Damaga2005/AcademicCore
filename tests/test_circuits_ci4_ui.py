# SPDX-License-Identifier: MIT
"""CI-4 ola 2: the schematic editor as a canvas-core client.

Covers the UI side that the domain wave left pending: multi-selection
(rubber band, Shift/Ctrl, Ctrl+A), undo/redo through the history, the
clipboard, the live DRC and the IEC/ANSI style switch.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _place(core, circuit, ctype, x, y, **over):
    from academic_core.application import schematic as S
    spec = core.engineering.component_spec(ctype)
    raw = {p.key: p.default for p in spec.params}
    raw.update(over)
    return S.place(circuit, spec, x, y, core.engineering.make_parameters(ctype, raw))


def _two_resistors(core):
    c = _place(core, core.engineering.new_circuit("t"), "R", 4, 4)
    return _place(core, c, "R", 14, 4)


def _view(qtbot, core, circuit):
    from PySide6.QtCore import QPointF
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(700, 500)
    v.show()
    v.set_circuit(circuit)
    v._auto_fit, v._zoom = False, 1.0
    v._pan = QPointF(v.width() / 2, v.height() / 2)
    return v


def _at(v, gx, gy):
    return v.to_px(gx, gy).toPoint()


# -- multi-selection gestures -------------------------------------------------------------------------
def test_ctrl_click_toggles_components_in_the_selection(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=_at(v, 4, 4))
    assert v.selected_refs == ("R1",)
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, pos=_at(v, 14, 4))
    assert v.selected_refs == ("R1", "R2")
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, pos=_at(v, 4, 4))
    assert v.selected_refs == ("R2",)


def test_select_all_and_escape_clear(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    v.select_all()
    assert v.selected_refs == ("R1", "R2")
    QTest.keyClick(v, Qt.Key.Key_Escape)
    assert v.selected_refs == ()


def test_marquee_left_to_right_selects_only_what_is_enclosed(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_at(v, 0, 0))
    QTest.mouseMove(v, _at(v, 8, 9))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_at(v, 8, 9))
    assert v.selected_refs == ("R1",)


def test_marquee_right_to_left_touches_what_it_crosses(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_at(v, 20, 9))
    QTest.mouseMove(v, _at(v, 0, 0))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_at(v, 0, 0))
    assert v.selected_refs == ("R1", "R2")


def test_dragging_a_selected_body_moves_the_whole_selection(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    v.select_all()
    moves = []
    v.moved_many.connect(moves.append)
    QTest.mousePress(v, Qt.MouseButton.LeftButton, pos=_at(v, 4, 4))
    QTest.mouseMove(v, _at(v, 7, 7))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, pos=_at(v, 7, 7))
    assert moves == [(("R1", "R2"), 3, 3)]
    assert v.layout["R1"][:2] == (7, 7) and v.layout["R2"][:2] == (17, 7)


def test_delete_key_asks_to_delete_every_selected_component(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    v.select_all()
    deleted = []
    v.delete_requested.connect(deleted.append)
    QTest.keyClick(v, Qt.Key.Key_Delete)
    assert deleted == ["R1", "R2"]


# -- the palette style switch -------------------------------------------------------------------------
def test_the_palette_switches_between_iec_and_ansi(qtbot, core):
    from academic_core.ui.schematic import SchematicPage
    page = SchematicPage({})
    qtbot.addWidget(page)
    assert page.canvas.style.resistor == "rect"  # IEC by default (D5)
    page.palette.style_buttons["ansi"].click()
    assert page.canvas.style.resistor == "zigzag"
    page.palette.style_buttons["iec"].click()
    assert page.canvas.style.resistor == "rect"


# -- the panel: history, clipboard, DRC ---------------------------------------------------------------
def _panel(qtbot, core, circuit):
    from academic_core.ui.engineering import EngineeringPanel
    if core.engineering.repo.get_project("P") is None:
        core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", circuit)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def _stored(core, name="t"):
    return core.engineering.repo.load_circuit("P", name)


def test_delete_then_undo_then_redo_keeps_the_stored_circuit_in_step(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel._sch_delete("R1")
    panel._sch_delete("R2")
    assert [c.ref for c in _stored(core).components] == []
    panel._undo()
    assert [c.ref for c in _stored(core).components] == ["R2"]
    panel._undo()
    assert [c.ref for c in _stored(core).components] == ["R1", "R2"]
    panel._redo()
    assert [c.ref for c in _stored(core).components] == ["R2"]


def test_a_multi_move_is_a_single_undo_step(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    panel = _panel(qtbot, core, _two_resistors(core))
    canvas = panel.schematic.canvas
    canvas._auto_fit = False
    canvas.select_all()
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=_at(canvas, 4, 4))
    QTest.mouseMove(canvas, _at(canvas, 7, 7))
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=_at(canvas, 7, 7))
    moved = {c.ref: (c.metadata["x"], c.metadata["y"]) for c in _stored(core).components}
    assert moved == {"R1": (7, 7), "R2": (17, 7)}
    panel._undo()
    back = {c.ref: (c.metadata["x"], c.metadata["y"]) for c in _stored(core).components}
    assert back == {"R1": (4, 4), "R2": (14, 4)}


def test_copy_and_paste_brings_fresh_refs_selected(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel._copy_selection()
    panel._paste_clipboard()
    refs = sorted(c.ref for c in _stored(core).components)
    assert refs == ["R1", "R2", "R3", "R4"]
    assert panel.schematic.canvas.selected_refs == ("R3", "R4")


def test_cut_removes_the_selection_and_paste_restores_it(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel._cut_selection()
    assert [c.ref for c in _stored(core).components] == []
    panel._paste_clipboard()
    assert sorted(c.ref for c in _stored(core).components) == ["R1", "R2"]


def test_duplicate_adds_a_copy_and_is_one_undo_step(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel.btn_dup.click()
    assert sorted(c.ref for c in _stored(core).components) == ["R1", "R2", "R3", "R4"]
    assert panel.schematic.canvas.selected_refs == ("R3", "R4")   # la copia queda elegida
    panel._undo()
    assert sorted(c.ref for c in _stored(core).components) == ["R1", "R2"]


def test_paste_in_place_keeps_the_original_coordinates(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel._copy_selection()
    panel._paste_in_place()
    pos = {c.ref: (c.metadata["x"], c.metadata["y"]) for c in _stored(core).components}
    assert pos == {"R1": (4, 4), "R2": (14, 4), "R3": (4, 4), "R4": (14, 4)}


def test_paste_and_duplicate_buttons_follow_selection_and_clipboard(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    assert not panel.btn_dup.isEnabled() and not panel.btn_paste_in.isEnabled()
    panel.schematic.canvas.select_all()
    assert panel.btn_dup.isEnabled() and not panel.btn_paste_in.isEnabled()
    panel._copy_selection()
    assert panel.btn_paste_in.isEnabled()


def test_the_live_drc_reports_a_circuit_without_ground(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    assert panel.drc.count() >= 1
    assert any("E-SIN-REF" in panel.drc.item(i).text() for i in range(panel.drc.count()))


def test_the_drc_goes_quiet_when_ground_is_provided(qtbot, core):
    from academic_core.application import schematic as S
    c = _two_resistors(core)
    c = S.ground(c, "R1", "1")
    c = S.ground(c, "R2", "2")
    panel = _panel(qtbot, core, c)
    codes = [panel.drc.item(i).text() for i in range(panel.drc.count())]
    assert not any("E-SIN-REF" in t for t in codes)


def test_the_panel_switches_the_canvas_style(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.palette.style_buttons["ansi"].click()
    assert panel.schematic.canvas.style.resistor == "zigzag"
    assert panel.schematic.canvas.style_id() == "ansi"


# -- section B: robustness fixes ----------------------------------------------------------------------
def test_edit_shortcuts_are_scoped_to_the_schematic_page(qtbot, core):
    from PySide6.QtCore import Qt
    panel = _panel(qtbot, core, _two_resistors(core))
    assert panel._edit_shortcuts
    for sc in panel._edit_shortcuts:
        assert sc.context() == Qt.ShortcutContext.WidgetWithChildrenShortcut
        assert sc.parent() is panel.schematic
    seqs = {sc.key().toString() for sc in panel._edit_shortcuts}
    assert {"Ctrl+Z", "Ctrl+Y", "Ctrl+C", "Ctrl+X", "Ctrl+V",
            "Ctrl+Shift+V", "Ctrl+D", "Ctrl+A"} <= seqs


def test_the_form_path_is_undoable(qtbot, core, monkeypatch):
    import academic_core.ui.engineering as eng
    panel = _panel(qtbot, core, core.engineering.new_circuit("t"))
    spec = core.engineering.component_spec("R")
    respuestas = iter([
        {"type": "R"},
        {"ref": "R1", "pin:1": "in", "pin:2": "0", "value": spec.value_default},
    ])
    monkeypatch.setattr(eng, "prompt_form", lambda *a, **k: next(respuestas))
    monkeypatch.setattr(eng, "show_ui_error",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError(str(a[1]))))
    panel._add_component()
    assert [c.ref for c in _stored(core).components] == ["R1"]
    panel._undo()
    assert [c.ref for c in _stored(core).components] == []
    panel._redo()
    assert [c.ref for c in _stored(core).components] == ["R1"]


def test_the_chosen_style_is_remembered_between_sessions(qtbot, core):
    from academic_core.ui.state_store import schematic_style
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.palette.style_buttons["ansi"].click()
    assert schematic_style() == "ansi"
    otro = _panel(qtbot, core, core.engineering.repo.load_circuit("P", "t"))
    assert otro.schematic.canvas.style.resistor == "zigzag"
    assert otro.schematic.palette.style_buttons["ansi"].isChecked()


def test_plain_wheel_pans_and_ctrl_wheel_zooms(qtbot, core):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    v = _view(qtbot, core, _two_resistors(core))

    def wheel(dy, mods=Qt.KeyboardModifier.NoModifier):
        ev = QWheelEvent(QPointF(100, 100), QPointF(100, 100), QPoint(0, 0), QPoint(0, dy),
                         Qt.MouseButton.NoButton, mods, Qt.ScrollPhase.NoScrollPhase, False)
        v.wheelEvent(ev)

    y0 = v._pan.y()
    wheel(120)
    assert v._pan.y() > y0 and v._zoom == 1.0
    z0 = v._zoom
    wheel(120, Qt.KeyboardModifier.ControlModifier)
    assert v._zoom > z0


# -- A3: align / distribute / mirror from the panel ----------------------------------------------------
def test_arrange_buttons_unlock_with_the_selection(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    btns = panel.schematic.palette.arrange_buttons
    assert {"align:left", "distribute:h", "mirror:h"} <= set(btns)
    assert not btns["align:left"].isEnabled() and not btns["mirror:h"].isEnabled()
    panel.schematic.canvas.select_all()                      # two parts
    assert btns["align:left"].isEnabled() and btns["mirror:h"].isEnabled()
    assert not btns["distribute:h"].isEnabled()              # needs three


def test_aligning_the_selection_is_one_undoable_step(qtbot, core):
    from academic_core.application import schematic as S
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel.schematic.palette.arrange_buttons["align:left"].click()
    c = _stored(core)
    assert S._body(c, "R1")[0] == S._body(c, "R2")[0]
    panel._undo()
    back = _stored(core)
    assert S._body(back, "R1")[0] != S._body(back, "R2")[0]


def test_mirroring_the_selection_persists_in_the_stored_circuit(qtbot, core):
    from academic_core.application import schematic as S
    panel = _panel(qtbot, core, _two_resistors(core))
    panel.schematic.canvas.select_all()
    panel.schematic.palette.arrange_buttons["mirror:h"].click()
    c = _stored(core)
    assert all(S.mirror_of(x) == "h" for x in c.components)


def test_the_e_key_asks_for_a_mirror(qtbot, core):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    v.select_all()
    with qtbot.waitSignal(v.arrange_requested) as got:
        QTest.keyClick(v, Qt.Key.Key_E)
    assert got.args == ["mirror:h"]
    with qtbot.waitSignal(v.arrange_requested) as got:
        QTest.keyClick(v, Qt.Key.Key_E, Qt.KeyboardModifier.ShiftModifier)
    assert got.args == ["mirror:v"]


def test_space_and_snap_buttons_unlock_with_the_selection(qtbot, core):
    panel = _panel(qtbot, core, _two_resistors(core))
    btns = panel.schematic.palette.arrange_buttons
    assert {"space:h", "space:v", "snap:g"} <= set(btns)
    assert not btns["space:h"].isEnabled() and not btns["snap:g"].isEnabled()
    panel.schematic.canvas.select_all()
    assert btns["space:h"].isEnabled() and btns["snap:g"].isEnabled()


def test_spacing_asks_for_the_gap_and_is_one_undoable_step(qtbot, core, monkeypatch):
    from academic_core.application import schematic as S
    import academic_core.ui.engineering as eng
    panel = _panel(qtbot, core, _two_resistors(core))
    monkeypatch.setattr(eng, "prompt_form", lambda *a, **k: {"n": "10"})
    monkeypatch.setattr(eng, "show_ui_error",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError(str(a[1]))))
    panel.schematic.canvas.select_all()
    panel.schematic.palette.arrange_buttons["space:h"].click()
    c = _stored(core)
    assert S._body(c, "R2")[0] - S._body(c, "R1")[2] == 10
    panel._undo()
    back = _stored(core)
    assert S._body(back, "R2")[0] - S._body(back, "R1")[2] != 10


def test_snapping_asks_for_the_step_and_moves_on_the_grid(qtbot, core, monkeypatch):
    import academic_core.ui.engineering as eng
    panel = _panel(qtbot, core, _two_resistors(core))
    monkeypatch.setattr(eng, "prompt_form", lambda *a, **k: {"n": "4"})
    monkeypatch.setattr(eng, "show_ui_error",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError(str(a[1]))))
    panel.schematic.canvas.select_all()
    panel.schematic.palette.arrange_buttons["snap:g"].click()
    r2 = next(x for x in _stored(core).components if x.ref == "R2")
    assert (r2.metadata["x"], r2.metadata["y"]) == (16, 4)   # 14 → 16 on a step-4 grid


def test_a_bad_gap_value_leaves_the_circuit_alone(qtbot, core, monkeypatch):
    import academic_core.ui.engineering as eng
    panel = _panel(qtbot, core, _two_resistors(core))
    monkeypatch.setattr(eng, "prompt_form", lambda *a, **k: {"n": "ocho"})
    errores = []
    monkeypatch.setattr(eng, "show_ui_error", lambda *a, **k: errores.append(a[1]))
    panel.schematic.canvas.select_all()
    antes = _stored(core).to_storage()
    panel.schematic.palette.arrange_buttons["space:h"].click()
    assert errores and _stored(core).to_storage() == antes


# -- culling and mini-map (§7.12) ---------------------------------------------------------------------
def test_culling_skips_what_is_off_screen(qtbot, core):
    from PySide6.QtCore import QPointF
    c = _place(core, _two_resistors(core), "R", 900, 900)   # R3 far away
    v = _view(qtbot, core, c)
    vis = v.viewport.visible_grid_box(v.width(), v.height()).padded(2.0)
    assert v._visible_refs(vis) == {"R1", "R2"}
    v._drag = (QPointF(0, 0), {})                           # a drag draws everything
    assert v._visible_refs(vis) is None


def test_the_minimap_appears_only_when_the_drawing_does_not_fit(qtbot, core):
    v = _view(qtbot, core, _two_resistors(core))
    assert v._minimap() is None            # the whole drawing fits at zoom 1
    v._zoom = 3.0
    mm = v._minimap()
    assert mm is not None                  # zoomed in there is room to pan
    x, y, w, h = mm.rect
    assert x > v.width() / 2 and h == 120  # top-right corner, fixed size


def test_clicking_the_minimap_recentres_the_view(qtbot, core):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    v = _view(qtbot, core, _two_resistors(core))
    v._zoom = 3.0
    mm = v._minimap()
    assert mm is not None
    x, y, w, h = mm.rect
    before = v._pan
    QTest.mouseClick(v, Qt.MouseButton.LeftButton, pos=QPoint(int(x + w - 3), int(y + h / 2)))
    assert v._pan != before                # the click panned the view
    assert v.selected_refs == ()           # ...and did not select anything


# -- the fine drawing of a block (A1, §7.7) -----------------------------------------------------------
def _block(core, x=4, y=4):
    """One circuit holding a single block instance whose sheet is a two-resistor divider."""
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.circuits.bloques import SubSheet
    from academic_core.application import schematic as S
    hoja = Circuit("div")
    hoja.add(Component("R1", "R", None, {"1": "in", "2": "mid"}))
    hoja.add(Component("R2", "R", None, {"1": "mid", "2": "out"}))
    sheet = SubSheet("div", (("in", "l"), ("mid", "l"), ("out", "r")), hoja)
    return S.place_block(core.engineering.new_circuit("t"), sheet, x, y)


def test_a_blocks_body_clears_its_pins_and_keeps_a_minimum_height():
    from academic_core.ui.schematic import BLOCK_BODY, BLOCK_COLUMN, block_box
    assert block_box([("in", "l"), ("mid", "l"), ("out", "r")]) == (-BLOCK_BODY, -1.7, BLOCK_BODY, 1.7)
    assert block_box([("a", "l")]) == (-BLOCK_BODY, -1.0, BLOCK_BODY, 1.0)   # one pin: the minimum
    assert block_box([("a", "l"), ("b", "l"), ("c", "l")]) == (-BLOCK_BODY, -2.7, BLOCK_BODY, 2.7)
    assert BLOCK_BODY < BLOCK_COLUMN                       # the pins stick out past the body


def test_a_blocks_pins_stub_out_from_the_body(core):
    from academic_core.ui.schematic import block_pins
    x = _block(core).components[0]
    por_nombre = {pin: (lado, punto, borde) for pin, lado, punto, borde in block_pins(x, (4, 4, 0))}
    assert set(por_nombre) == {"in", "mid", "out"}
    lado, punto, borde = por_nombre["in"]
    assert lado == "e" and punto == (1.0, 3.0)             # the pin is on the left column...
    assert borde[1] == 3.0 and borde[0] == pytest.approx(1.6)   # ...and the body edge is 0.6 in
    assert abs(punto[0] - borde[0]) == pytest.approx(0.6)
    lado, punto, borde = por_nombre["out"]
    assert lado == "w" and punto == (7.0, 4.0) and borde[0] == pytest.approx(6.4)


def test_a_block_labels_its_sheet_reference_and_pins(core):
    from academic_core.ui.schematic import block_labels
    x = _block(core).components[0]
    por_rol = {r: (t, p, s) for t, p, s, r in block_labels(x, (4, 4, 0))}
    assert por_rol["sheet"][0] == "div" and por_rol["sheet"][1] == pytest.approx((4.0, 1.5))
    assert por_rol["ref"][0] == "X1" and por_rol["ref"][1] == pytest.approx((4.0, 0.6))
    # the reference stacks above the sheet name, which sits above the body (top at 4 - 1.7)
    assert por_rol["ref"][1][1] < por_rol["sheet"][1][1] < 4 - 1.7
    pines = {t: s for t, _p, s, r in block_labels(x, (4, 4, 0)) if r == "pin"}
    assert pines == {"in": "e", "mid": "e", "out": "w"}   # reads inwards from its own edge


def test_a_rotated_or_mirrored_block_still_labels_its_pins_inside(core):
    from academic_core.domain.engineering.circuit import Component
    from academic_core.ui.schematic import block_labels
    x = _block(core).components[0]
    girado = {t: s for t, _p, s, r in block_labels(x, (4, 4, 90)) if r == "pin"}
    assert girado == {"in": "s", "mid": "s", "out": "n"}   # the columns became rows
    # the name and reference become two lines beside a turned block, clear of the pins
    por_rol = {r: (p, s) for _t, p, s, r in block_labels(x, (4, 4, 90))}
    assert por_rol["sheet"][0][0] == pytest.approx(6.5) and por_rol["sheet"][1] == "e"
    assert por_rol["ref"][0][0] == por_rol["sheet"][0][0]              # both left-aligned...
    assert por_rol["ref"][0][1] < por_rol["sheet"][0][1]              # ...reference on top
    md = dict(x.metadata, mirror="h")
    espejo = Component(x.ref, x.type, None, dict(x.pins),
                       {"sheet": "div", "pins": [["in", "l"], ["mid", "l"], ["out", "r"]]}, md)
    volteado = {t: s for t, _p, s, r in block_labels(espejo, (4, 4, 0)) if r == "pin"}
    assert volteado == {"in": "w", "mid": "w", "out": "e"}


def test_a_block_paints_and_follows_its_sheet_name(qtbot, core):
    c = _block(core)
    v = _view(qtbot, core, c)
    antes = v.grab().toImage()
    v.circuit.components[0].parameters["sheet"] = "hoja_mas_larga"
    v.repaint()
    assert v.grab().toImage() != antes          # the sheet name and its width are really drawn


# -- whole-net highlight (§7.2, A4) -------------------------------------------------------------------
def _divisor_ui():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def test_hovering_a_pin_reports_its_whole_net(qtbot, core):
    v = _view(qtbot, core, _divisor_ui())
    v._hover_pin = ("R1", "1")
    assert v._net_hover() == "in"          # el pin de R1 en la red de entrada
    v._hover_pin = ("R1", "2")
    assert v._net_hover() == "out"
    v._hover_pin = None
    assert v._net_hover() is None


def test_the_net_highlight_paints_without_blowing_up(qtbot, core):
    v = _view(qtbot, core, _divisor_ui())
    limpio = v.grab().toImage()
    v._hover_pin = ("R1", "2")             # red 'out': dos pines y su tramo en acento
    caliente = v.grab().toImage()
    assert caliente != limpio
