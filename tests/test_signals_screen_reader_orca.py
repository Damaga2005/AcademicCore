"""SignalsLab under a real screen reader: Orca 46 over AT-SPI (SIG-GAP-01, §19.7).

``tools/signals_screen_reader_session.py`` runs the real panel (page 13) on
Xvfb with Qt's AT-SPI bridge, starts Orca and presses real X11 keys
(xdotool). The test checks what Orca says against the structured data of the
plots, computed here independently (same seeds, offscreen).

Limits, stated: the audio device is replaced by a no-op, so this verifies
Orca's speech *generation* (its ``SPEECH OUTPUT`` log), not audio. One page and
one key scenario; Orca only (not NVDA/JAWS/VoiceOver/Narrator). Skipped, and
then no evidence, when Xvfb/D-Bus/AT-SPI/Orca/xdotool/pyatspi are missing.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "signals_screen_reader_session", ROOT / "tools" / "signals_screen_reader_session.py")
srs = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = srs
_spec.loader.exec_module(srs)

pytestmark = [pytest.mark.integration, pytest.mark.slow]


@pytest.fixture(scope="module")
def spoken():
    miss = srs.missing_prerequisites()
    if miss:
        pytest.skip("sin lector de pantalla en este entorno: " + ", ".join(miss))
    return srs.run_session()


@pytest.fixture(scope="module")
def page13():
    from PySide6.QtWidgets import QApplication
    from academic_core.ui.signals_lab import SignalsLabPanel

    QApplication.instance() or QApplication([])
    return SignalsLabPanel()


def _after(events, key):
    """Speech between the press of ``key`` and the next key."""
    out, on = [], False
    for kind, text in events:
        if kind == "key":
            if on:
                break
            on = text == key
        elif on:
            out.append(text)
    return out


def _speech(events):
    return [t for k, t in events if k == "speech"]


def test_orca_reads_the_plot_name_and_its_parameters(spoken, page13):
    said = _speech(spoken)
    st = page13.plot_stochastic
    assert st.accessibleName() and any(st.accessibleName() in s for s in said), said[:12]
    assert any("semilla 12345" in s and "200 muestras" in s for s in said), said[:12]
    # the exact description Qt exposes is what Orca speaks
    assert any(st.accessibleDescription().rstrip(".") in s for s in said)


def test_shift_f10_menu_items_are_spoken_in_order(spoken):
    from academic_core.ui.plot_svg_export import PLOT_ACTION_TEXTS

    items = []
    on = False
    for kind, text in spoken:
        if kind == "key" and text == "shift+F10":
            on = True
        elif kind == "key" and text == "Return" and on:
            break
        elif on and kind == "speech" and text in PLOT_ACTION_TEXTS:
            items.append(text)
    assert items == list(PLOT_ACTION_TEXTS)


def test_value_table_dimensions_and_cells_match_the_plot_data(spoken, page13):
    from academic_core.ui.plot_data_tables import _display, widget_data_table

    t = widget_data_table(page13.plot_stochastic)
    on_open = _after(spoken, "Return")
    assert f"table with {len(t.rows)} rows {len(t.columns)} columns" in on_open, on_open
    # Orca reads the whole current row; rows 0, 1, 2 after Return, Down, Down
    def row_said(chunk, r):
        vals = [_display(v) for v in t.rows[r]]
        flat = [s.rstrip(".") for s in chunk]
        return all(v in flat for v in vals), (vals, flat)
    downs = [i for i, (k, x) in enumerate(spoken) if k == "key" and x == "Down"]
    # the first four Downs walk the menu; the next two move in the table
    assert len(downs) == 6
    chunks = [on_open]
    for i in downs[4:]:
        nxt = next((j for j in range(i + 1, len(spoken)) if spoken[j][0] == "key"), len(spoken))
        chunks.append([x for k, x in spoken[i + 1:nxt] if k == "speech"])
    for r, chunk in enumerate(chunks):
        ok, info = row_said(chunk, r)
        assert ok, (r, info)


def test_column_header_is_spoken_when_moving_across(spoken, page13):
    from academic_core.ui.plot_data_tables import widget_data_table

    t = widget_data_table(page13.plot_stochastic)
    said = _after(spoken, "Right")
    assert any(s.startswith(f"{t.columns[1]} column header") for s in said), said


def test_keyboard_reaches_the_next_plot_and_the_named_results(spoken, page13):
    roc = page13.plot_stochastic_roc
    said = _after(spoken, "ctrl+Tab")
    assert any(roc.accessibleName() in s for s in said), said
    assert any("P_FA" in s and "P_D" in s for s in said), said
    said = _after(spoken, "Tab")
    assert any(s.startswith("Resultados — Procesos, Deteccion y Estimacion") for s in said), said
