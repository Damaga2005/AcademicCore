# SPDX-License-Identifier: MIT
"""Accessible names for the SignalsLab practice pages (SIG-GAP-01, §19.7).

Found with Orca on a real AT-SPI session (``tools/signals_screen_reader_session.py``)
and an audit of the Qt accessibility tree: 53 of the 265 keyboard-reachable
controls of the 17 pages had no accessible name, so a screen reader announced
nothing when they got focus:

* the results browser (``QTextBrowser``) and the graph tab widget of each page;
* spin boxes laid out after a plain ``QLabel`` without ``setBuddy``
  (pages 10 and 11), alone or as a row of controls after one label.

:func:`name_page_controls` fixes them without touching each tab: a control
without a name takes the text of the ``QLabel`` just before it in the same
layout (and that label becomes its buddy, so the label's mnemonic works too);
the results browser and the graph tabs are named after the page.
"""
from __future__ import annotations

from typing import List

from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QLabel,
    QLayout,
    QTabWidget,
    QTextBrowser,
    QWidget,
)


def accessible_name(w: QWidget) -> str:
    """The name Qt hands to the platform bridge (AT-SPI/UIA)."""
    a = QAccessible.queryAccessibleInterface(w)
    return (a.text(QAccessible.Text.Name) if a else "").strip()


def _inner(w: QWidget) -> bool:
    """Child of a compound control (the line edit of a spin box, a combo popup)."""
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, (QAbstractSpinBox, QComboBox)):
            return True
        p = p.parentWidget()
    return False


def tab_reachable_controls(page: QWidget) -> List[QWidget]:
    """Controls of ``page`` that the Tab key can reach (compound children excluded)."""
    out = []
    for w in page.findChildren(QWidget):
        if _inner(w):
            continue
        if (w.focusPolicy() & Qt.FocusPolicy.TabFocus) != Qt.FocusPolicy.TabFocus:
            continue
        out.append(w)
    return out


def _label_text(lbl: QLabel) -> str:
    t = lbl.text().replace("&", "").strip()
    return t[:-1].strip() if t.endswith(":") else t


def _layout_controls(layout: QLayout) -> List[QWidget]:
    out = []
    for i in range(layout.count()):
        item = layout.itemAt(i)
        if item.layout() is not None:
            out += _layout_controls(item.layout())
        elif item.widget() is not None and not isinstance(item.widget(), QLabel) \
                and item.widget().focusPolicy() != Qt.FocusPolicy.NoFocus:
            out.append(item.widget())
    return out


def _name_from_preceding_labels(layout: QLayout) -> None:
    prev_label = None
    for i in range(layout.count()):
        item = layout.itemAt(i)
        sub = item.layout()
        if sub is not None:
            if prev_label is not None:
                # «Duración de tono / pausa (ms):» followed by a row of controls
                ctrls = [w for w in _layout_controls(sub) if not accessible_name(w)]
                text = _label_text(prev_label)
                for k, w in enumerate(ctrls, 1):
                    w.setAccessibleName(text if len(ctrls) == 1 else f"{text} ({k} de {len(ctrls)})")
                if ctrls:
                    prev_label.setBuddy(ctrls[0])
            _name_from_preceding_labels(sub)
            prev_label = None
            continue
        w = item.widget()
        if w is None:
            continue
        if isinstance(w, QLabel):
            prev_label = w if _label_text(w) else None
            continue
        if prev_label is not None and not accessible_name(w) and w.focusPolicy() != Qt.FocusPolicy.NoFocus:
            prev_label.setBuddy(w)
            w.setAccessibleName(_label_text(prev_label))
        prev_label = None


def name_page_controls(page: QWidget, page_title: str) -> None:
    """Give every keyboard-reachable control of ``page`` an accessible name."""
    for lay in [page.layout()] + [w.layout() for w in page.findChildren(QWidget)]:
        if lay is not None:
            _name_from_preceding_labels(lay)
    title = page_title.split(". ", 1)[-1] if ". " in page_title else page_title
    browsers = [b for b in page.findChildren(QTextBrowser) if not accessible_name(b)]
    for k, b in enumerate(browsers, 1):
        b.setAccessibleName(f"Resultados — {title}" + (f" ({k})" if len(browsers) > 1 else ""))
    tabs = [t for t in page.findChildren(QTabWidget) if not accessible_name(t)]
    for k, t in enumerate(tabs, 1):
        t.setAccessibleName(f"Gráficas — {title}" + (f" ({k})" if len(tabs) > 1 else ""))
