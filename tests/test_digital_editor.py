"""Digital circuit editor: pure design ops, service integration, canvas gestures."""
import pytest
from PySide6.QtCore import QPointF

from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_service import AnalyzerRequest, DigitalAnalysisService
from academic_core.errors import ValidationError
from academic_core.ui.digital_editor import CELL, DigitalEditorPage, pin_pos


def half_adder() -> DigitalDesign:
    d = DigitalDesign("ha")
    a, b, x, n = d.add_input(), d.add_input(), d.add_gate("XOR"), d.add_gate("AND")
    for g in (x, n):
        d.connect(a, g, 0)
        d.connect(b, g, 1)
    return d


def test_unconnected_pin_and_empty_design_are_refused():
    with pytest.raises(ValidationError):
        DigitalDesign().build()
    d = DigitalDesign()
    d.add_input()
    d.add_gate("AND")
    with pytest.raises(ValidationError, match="sin conectar"):
        d.build()


def test_edit_rules():
    d = half_adder()
    with pytest.raises(ValidationError):
        d.connect("xor1", "xor1", 0)
    with pytest.raises(ValidationError):
        d.connect("in1", "and1", 5)
    d.set_arity("and1", 3)
    assert d.source_of("and1", 2) is None
    d.set_arity("and1", 2)
    d.rename("in1", "A")
    assert d.source_of("and1", 0) == "A"
    d.delete("A")
    assert d.source_of("and1", 0) is None


def test_json_roundtrip_and_rejection():
    d = half_adder()
    d2 = DigitalDesign.from_json(d.to_json())
    assert d2.elements == d.elements and sorted(d2.wires) == sorted(d.wires)
    with pytest.raises(ValidationError):
        DigitalDesign.from_json("{not json")
    with pytest.raises(ValidationError):
        DigitalDesign.from_json('{"schema":"x"}')


def test_drawn_half_adder_captures_and_replays():
    svc = DigitalAnalysisService()
    key = svc.register_design(half_adder())
    assert key in {i.key for i in svc.demos()}
    req = AnalyzerRequest(key, ("in1", "in2", "xor1", "and1"), "0", "4")
    view = svc.capture(req)
    assert view.status == "CAPTURED" and view.transitions
    assert svc.verify(req).status == "EQUIVALENT"
    with pytest.raises(ValidationError):
        svc.register_design(DigitalDesign())


def test_canvas_gestures_build_and_use_a_circuit(qtbot):
    svc = DigitalAnalysisService()
    page = DigitalEditorPage(svc)
    qtbot.addWidget(page)
    c = page.canvas
    a, b = c.place("INPUT", 1, 1), c.place("INPUT", 1, 6)
    g = c.place("NAND", 10, 2)
    c.set_tool("wire")
    els = c.design.elements
    for src, pin in ((a, 0), (b, 1)):
        for point in (QPointF((els[src]["x"] + 1) * CELL, (els[src]["y"] + 1) * CELL), pin_pos(els[g], pin)):
            qtbot.mouseClick(c, __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.MouseButton.LeftButton,
                             pos=point.toPoint())
    assert sorted(c.design.wires) == [(a, g, 0), (b, g, 1)]
    seen = []
    page.applied.connect(seen.append)
    assert page.apply() == "usr:mi-circuito" and seen


def test_panel_lists_and_captures_a_drawn_circuit(qtbot, tmp_path, monkeypatch):
    from academic_core.app import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.main_window import AcademicMainWindow
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "data"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    win = AcademicMainWindow(core)
    qtbot.addWidget(win)
    panel = win.logic_analyzer_panel
    panel.editor.canvas.set_design(half_adder())
    key = panel.editor.apply()
    assert panel.demo.currentData() == key and panel.selected_channels()
    panel.start_capture()
    qtbot.waitUntil(lambda: panel.state.value != "RUNNING", timeout=20000)
    assert panel.view is not None and panel.view.status == "CAPTURED"


@pytest.mark.parametrize("field,value", [
    ("initial", "INVALID"), ("initial", "1"), ("first", "invalid"), ("first", ""),
])
def test_stimulus_rejects_unknown_logic_levels(field, value):
    d = DigitalDesign()
    eid = d.add_input()
    with pytest.raises(ValidationError, match=field):
        d.set_stimulus(eid, **{field: value})


@pytest.mark.parametrize("count", [0, -1, 1001, "1.5", "bad", True, 1.0, None])
def test_toggle_stimulus_rejects_non_integer_or_out_of_range_count(count):
    d = DigitalDesign()
    eid = d.add_input()
    with pytest.raises(ValidationError, match="count"):
        d.set_stimulus(eid, count=count)


def test_stimulus_invalid_update_is_atomic():
    d = DigitalDesign()
    eid = d.add_input()
    before = dict(d.elements[eid])
    with pytest.raises(ValidationError):
        d.set_stimulus(eid, first="MAYBE", count="oops")
    assert d.elements[eid] == before


def test_stimulus_json_roundtrip_rejects_invalid_logic_level():
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    doc["elements"][eid]["first"] = "MAYBE"
    with pytest.raises(ValidationError, match="first"):
        DigitalDesign.from_json(json.dumps(doc))


@pytest.mark.parametrize("field", ["mode", "initial", "first", "start", "period", "step"])
def test_stimulus_json_rejects_missing_required_fields(field):
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    del doc["elements"][eid][field]
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc))


@pytest.mark.parametrize("field", ["count", "states"])
def test_stimulus_json_rejects_missing_mode_specific_fields(field):
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    if field == "count":
        doc["elements"][eid]["mode"] = "toggle"
    else:
        doc["elements"][eid]["mode"] = "pattern"
    del doc["elements"][eid][field]
    with pytest.raises(ValidationError, match=field):
        DigitalDesign.from_json(json.dumps(doc))


@pytest.mark.parametrize("coord", [True, "12", float("nan"), float("inf")])
def test_design_rejects_invalid_coordinates(coord):
    d = DigitalDesign()
    with pytest.raises(ValidationError, match="x"):
        d.add_input(x=coord)
    eid = d.add_input()
    with pytest.raises(ValidationError, match="y"):
        d.move(eid, 0, coord)


@pytest.mark.parametrize("pin", [True, 1.5, "0", -1])
def test_connect_rejects_non_integer_pin_without_mutating_wires(pin):
    d = DigitalDesign()
    source = d.add_input()
    gate = d.add_gate("AND")
    before = list(d.wires)
    with pytest.raises(ValidationError, match="pin"):
        d.connect(source, gate, pin)
    assert d.wires == before


@pytest.mark.parametrize("payload", [
    [],
    {"schema": "digital-design/1", "name": "x", "elements": [], "wires": []},
    {"schema": "digital-design/1", "name": "x", "elements": {}, "wires": [], "extra": 1},
])
def test_from_json_rejects_invalid_root_and_container_shapes(payload):
    import json
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(payload))


def test_from_json_rejects_duplicate_destination_pin():
    import json
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    gate = d.add_gate("AND")
    doc = json.loads(d.to_json())
    doc["wires"] = [[a, gate, 0], [b, gate, 0]]
    with pytest.raises(ValidationError, match="duplicado"):
        DigitalDesign.from_json(json.dumps(doc))


@pytest.mark.parametrize("arity", [True, 1.5, "2", None])
def test_set_arity_rejects_coercible_non_integer_values(arity):
    d = DigitalDesign()
    gate = d.add_gate("AND")
    with pytest.raises(ValidationError, match="entero"):
        d.set_arity(gate, arity)


@pytest.mark.parametrize("pin", [True, -1, 0.5, "0"])
def test_disconnect_rejects_invalid_pin_types_and_values(pin):
    d = DigitalDesign()
    source = d.add_input()
    gate = d.add_gate("AND")
    d.connect(source, gate, 0)
    before = list(d.wires)
    with pytest.raises(ValidationError, match="pin"):
        d.disconnect(gate, pin)
    assert d.wires == before


def test_source_of_rejects_out_of_range_pin():
    d = DigitalDesign()
    gate = d.add_gate("AND")
    with pytest.raises(ValidationError, match="pin"):
        d.source_of(gate, 99)


def test_stimulus_rejects_unknown_fields_without_mutation():
    d = DigitalDesign()
    eid = d.add_input()
    before = dict(d.elements[eid])
    with pytest.raises(ValidationError, match="desconocidos"):
        d.set_stimulus(eid, hidden_flag=True)
    assert d.elements[eid] == before


def test_element_lookup_and_rename_normalize_malformed_ids():
    d = DigitalDesign()
    with pytest.raises(ValidationError, match="id"):
        d._el([])
    eid = d.add_input()
    with pytest.raises(ValidationError, match="nombre"):
        d.rename(eid, 123)


@pytest.mark.parametrize("name", ["", "   ", "x" * 65, None, 42])
def test_design_rejects_invalid_name_at_construction(name):
    with pytest.raises(ValidationError, match="name"):
        DigitalDesign(name=name)


@pytest.mark.parametrize("coord", [True, "12", float("nan"), float("inf")])
def test_from_json_rejects_invalid_coordinates(coord):
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    doc["elements"][eid]["x"] = coord
    with pytest.raises(ValidationError, match="x"):
        DigitalDesign.from_json(json.dumps(doc))


@pytest.mark.parametrize("pin", [True, 1.5, "0", -1])
def test_from_json_rejects_invalid_wire_pin_types(pin):
    import json
    d = DigitalDesign()
    source = d.add_input()
    gate = d.add_gate("AND")
    doc = json.loads(d.to_json())
    doc["wires"] = [[source, gate, pin]]
    with pytest.raises(ValidationError, match="pin"):
        DigitalDesign.from_json(json.dumps(doc))


def test_from_json_rejects_unknown_element_fields():
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    doc["elements"][eid]["hidden"] = "value"
    with pytest.raises(ValidationError, match="desconocidos"):
        DigitalDesign.from_json(json.dumps(doc))


def test_from_json_rejects_string_toggle_count_even_if_coercible():
    import json
    d = DigitalDesign()
    eid = d.add_input()
    doc = json.loads(d.to_json())
    doc["elements"][eid]["count"] = "8"
    with pytest.raises(ValidationError, match="count"):
        DigitalDesign.from_json(json.dumps(doc))
