# SPDX-License-Identifier: MIT
"""Engineering workspace kit (DESIGN-SYSTEM-2026 §4.4, §5).

Context -> Inputs -> Tools -> Visualization -> Results share one
vocabulary: a ``Panel`` per zone, ``Metric`` tiles for measured values
with their units, ``KeyValueList`` for facts. Presentation only.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSettings, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPalette
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton,
    QSizePolicy, QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)


def tabular(label: QLabel) -> QLabel:
    """Tabular figures where Qt supports the OpenType feature (>= 6.7)."""
    try:
        font = label.font()
        font.setFeature(QFont.Tag("tnum"), 1)
        label.setFont(font)
    except Exception:
        pass
    return label


def density_of(widget: QWidget | None) -> str:
    """``standard`` or ``compact``: the ``density`` property of the nearest page (spec §4.3)."""
    w = widget
    while w is not None:
        d = w.property("density")
        if d:
            return str(d)
        w = w.parentWidget()
    return "compact"


def _page_of(widget: QWidget) -> QWidget | None:
    w = widget.parentWidget()
    while w is not None:
        if w.property("density"):
            return w
        w = w.parentWidget()
    return None


def _repolish(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


class _Follow(QObject):
    """Keeps ``target`` (an action or a widget) enabled and tooltipped like ``source``."""

    def __init__(self, source: QWidget, target):
        super().__init__(source)
        self.target = target
        source.installEventFilter(self)
        self.sync(source)

    def sync(self, source: QWidget) -> None:
        self.target.setEnabled(source.isEnabled())
        tip = source.toolTip()
        if isinstance(self.target, QAction):
            self.target.setToolTip(tip)
        else:  # an IconButton falls back to its name when the source has no tooltip
            self.target.setToolTip(tip or self.target.accessibleName())

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() in (QEvent.Type.EnabledChange, QEvent.Type.ToolTipChange):
            self.sync(obj)
        return False


class _Reflow(QObject):
    """Re-lays out ``header`` when ``source`` is enabled or disabled (transient secondaries)."""

    def __init__(self, source: QWidget, header: "PageHeader"):
        super().__init__(source)
        self.header = header
        source.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() == QEvent.Type.EnabledChange:
            self.header._reflow()
        return False


class _PrimaryWatch(QObject):
    """When the header's primary is enabled or disabled, the page's ``EmptyState`` buttons
    re-decide whether they are primary (spec §6.4: never two primaries at once)."""

    def __init__(self, button: QPushButton, header: "PageHeader"):
        super().__init__(button)
        self.header = header
        button.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() == QEvent.Type.EnabledChange and obj is self.header.primary:
            page = _page_of(self.header)
            for es in (page.findChildren(EmptyState) if page is not None else []):
                es._sync_action_class()
        return False


def mirror_action(button: QPushButton, parent: QObject) -> QAction:
    """An action that clicks ``button`` and follows its enabled state and tooltip.

    The button is hidden: the page's own enabling logic keeps driving it, and every slot
    and test that clicks it keeps working. ``action.property("button")`` is the button.
    """
    button.hide()
    act = QAction(button.text().replace("&", ""), parent)
    act.setProperty("button", button)
    act.triggered.connect(lambda _c=False, b=button: b.click())
    _Follow(button, act)
    return act


def menu_button(text: str, buttons, parent: QWidget | None = None) -> QPushButton:
    """A «Text ▾» button whose menu holds ``buttons`` as mirrored actions (spec §8.3)."""
    btn = QPushButton(text, parent)
    menu = QMenu(btn)
    menu.setToolTipsVisible(True)
    for b in buttons:
        if b is None:
            menu.addSeparator()
        else:
            menu.addAction(mirror_action(b, menu))
    btn.setMenu(menu)
    btn.setAccessibleName(f"Menú {text}")
    return btn


class _ButtonIcon(QObject):
    """Paints a Lucide icon on a text button in its own palette, again on a theme change."""

    def __init__(self, button: QPushButton, icon: str):
        super().__init__(button)
        self.icon = icon
        button.installEventFilter(self)
        self.paint(button)

    PAD = 2  # Fusion leaves 4 px between icon and text; spec §6.4 asks for 6

    def paint(self, button: QPushButton) -> None:
        from academic_core.ui.icons import icon_pixmap
        pal = button.palette()
        role = QPalette.ColorRole
        ico = QIcon()
        # The padding goes between icon and text: on the left when the icon sits on the right.
        left = button.layoutDirection() == Qt.LayoutDirection.RightToLeft
        ico.addPixmap(self._padded(icon_pixmap(self.icon, pal.color(role.ButtonText).name()), left),
                      QIcon.Mode.Normal)
        disabled = pal.color(QPalette.ColorGroup.Disabled, role.ButtonText).name()
        ico.addPixmap(self._padded(icon_pixmap(self.icon, disabled), left), QIcon.Mode.Disabled)
        button.setIcon(ico)
        button.setIconSize(QSize(16 + self.PAD, 16))

    def _padded(self, pm, left: bool = False):
        """The 16 px icon on a canvas PAD px wider, transparent on the text's side."""
        from PySide6.QtGui import QPixmap
        dpr = pm.devicePixelRatio()
        out = QPixmap(round((16 + self.PAD) * dpr), round(16 * dpr))
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        p.drawPixmap(self.PAD if left else 0, 0, pm)
        p.end()
        return out

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.LayoutDirectionChange):
            self.paint(obj)
        return False


def button_icon(button: QPushButton, icon: str) -> QPushButton:
    """Give a text button a 16 px Lucide icon that follows the theme (spec §5, D17: no emoji)."""
    old = button.findChild(_ButtonIcon, options=Qt.FindChildOption.FindDirectChildrenOnly)
    if old is not None:
        old.icon = icon
        old.paint(button)
    else:
        _ButtonIcon(button, icon)
    return button


def icon_for(button: QPushButton, name: str, icon: str) -> "IconButton":
    """An ``IconButton`` standing in for ``button`` (hidden): clicks it, follows its state.

    Keep ``button`` in its page's layout (hidden): a parentless button would outlive the
    page, and its slots, which hold the page, would keep the page's wrapper alive.
    """
    button.hide()
    ib = IconButton(name, icon)
    ib.setProperty("button", button)
    ib.clicked.connect(lambda _c=False, b=button: b.click())
    _Follow(button, ib)
    return ib


class IconButton(QToolButton):
    """An icon-only button (spec §7.2). ``name`` is its accessible name and tooltip, so it is
    required: an icon nobody can name is an icon nobody can use with a screen reader."""

    def __init__(self, name: str, icon: str | None = None, parent=None):
        if not (name or "").strip():
            raise ValueError("IconButton needs a non-empty accessible name")
        if not icon:
            raise ValueError("IconButton needs an icon name")
        super().__init__(parent)
        self.setProperty("role", "icon")
        self.setAutoRaise(True)
        self.setIconSize(QSize(16, 16))
        self.setFixedSize(28, 28)
        self._icon = icon
        self.set_name(name)
        self._paint()

    def set_name(self, name: str) -> None:
        self.setAccessibleName(name)
        self.setToolTip(name)

    def set_icon(self, icon: str, name: str | None = None) -> None:
        self._icon = icon
        if name:
            self.set_name(name)
        self._paint()

    def _paint(self) -> None:
        from academic_core.ui.icons import icon_pixmap
        pal = self.palette()
        role = QPalette.ColorRole
        ico = QIcon()
        # Mid is ``secondary`` and WindowText ``ink`` in theme.build_palette.
        ico.addPixmap(icon_pixmap(self._icon, pal.color(role.Mid).name()), QIcon.Mode.Normal)
        ico.addPixmap(icon_pixmap(self._icon, pal.color(role.WindowText).name()), QIcon.Mode.Active)
        disabled = pal.color(QPalette.ColorGroup.Disabled, role.WindowText).name()
        ico.addPixmap(icon_pixmap(self._icon, disabled), QIcon.Mode.Disabled)
        self.setIcon(ico)

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            self._paint()  # the theme changed

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self.property("fixed_side") is None:
            side = 32 if density_of(self) == "standard" else 28
            self.setFixedSize(side, side)
        super().showEvent(event)


HEADER_PX = 32  # panel header and page-header title row (spec §6.4, §7.1)


class Panel(QFrame):
    """A titled zone of a workspace (spec §7.1). Add content through ``body``/``add``.

    The header band is ``PanelHeader``; its ``actions`` take only controls with a real
    handler. ``collapsible`` adds a chevron (state kept in QSettings when ``page`` is
    given); ``maximizable`` hides the page's other panels until restored.
    """

    def __init__(self, title: str = "", parent=None, *, collapsible: bool = False,
                 maximizable: bool = False, page: str = ""):
        super().__init__(parent)
        self.setObjectName("Panel")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.header = QFrame()
        self.header.setObjectName("PanelHeader")
        self.header.setFixedHeight(HEADER_PX)
        head = QHBoxLayout(self.header)
        head.setContentsMargins(12, 0, 8, 0)
        head.setSpacing(8)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("PanelTitle")
        self.title_label.setAccessibleName(title)
        head.addWidget(self.title_label)
        head.addStretch(1)
        self.actions = QHBoxLayout()  # controls that belong to the panel header
        self.actions.setSpacing(4)
        head.addLayout(self.actions)
        outer.addWidget(self.header)
        # The body is a layout on the panel itself, so content stays a direct child of it.
        self.body = QVBoxLayout()
        self.body.setContentsMargins(12, 12, 12, 12)
        self.body.setSpacing(8)
        outer.addLayout(self.body, 1)
        self.setAccessibleName(title)
        self._collapsible, self._maximizable = collapsible, maximizable
        self._collapsed = self._maximized = False
        self._hidden_by_me: list[QWidget] = []
        self._folded: list[QWidget] = []
        self._key = f"panel/{page}/{title}" if page and title else ""
        self.max_button = self.collapse_button = None
        if maximizable:
            self.max_button = IconButton("Maximizar panel", "maximize-2")
            self.max_button.clicked.connect(lambda _c=False: self.set_maximized(not self._maximized))
            head.addWidget(self.max_button)
        if collapsible:  # the chevron is always the last action
            self.collapse_button = IconButton("Plegar panel", "chevron-down")
            self.collapse_button.clicked.connect(lambda _c=False: self.set_collapsed(not self._collapsed))
            head.addWidget(self.collapse_button)
            if self._key:
                from academic_core.ui.theme import APP, ORG
                saved = QSettings(ORG, APP).value(self._key, False)
                self.set_collapsed(saved in (True, "true"), persist=False)

    def add(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget

    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def set_collapsed(self, collapsed: bool, persist: bool = True) -> None:
        if not self._collapsible:
            return
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        if collapsed:  # hide what is shown now, and bring back exactly that
            self._folded = [c for c in self.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                            if c is not self.header and not c.isHidden()]
            for c in self._folded:
                c.hide()
        else:
            for c in self._folded:
                c.show()
            self._folded = []
        self.collapse_button.set_icon("chevron-right" if collapsed else "chevron-down",
                                      "Expandir panel" if collapsed else "Plegar panel")
        # Header (32) plus the 1 px frame top and bottom.
        self.setMaximumHeight(HEADER_PX + 2 if collapsed else 16777215)
        if persist and self._key:
            from academic_core.ui.theme import APP, ORG
            QSettings(ORG, APP).setValue(self._key, collapsed)

    def set_maximized(self, maximized: bool) -> None:
        if not self._maximizable or maximized == self._maximized:
            return
        self._maximized = maximized
        if maximized:
            scope = _page_of(self) or self.window()
            self._hidden_by_me = [p for p in scope.findChildren(Panel)
                                  if p is not self and p.isVisible()
                                  and not p.isAncestorOf(self) and not self.isAncestorOf(p)]
            for p in self._hidden_by_me:
                p.hide()
        else:
            for p in self._hidden_by_me:
                p.show()
            self._hidden_by_me = []
        self.max_button.set_icon("minimize-2" if maximized else "maximize-2",
                                 "Restaurar paneles" if maximized else "Maximizar panel")

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        standard = density_of(self) == "standard"
        m = 16 if standard else 12
        self.body.setContentsMargins(m, m, m, m)
        self.body.setSpacing(12 if standard else 8)
        # An untitled panel with nothing in its header shows no empty band.
        self.header.setVisible(bool(self.title_label.text()) or self.actions.count() > 0
                               or self._collapsible or self._maximizable)
        super().showEvent(event)


def fit_to_current(stack):
    """Only the shown page of ``stack`` (a QStackedWidget or QTabWidget) sets its minimum size.

    QStackedLayout takes the largest page's minimum, so a wide hidden page (the circuit
    editor, the transform view) would force the whole route wider than the window.
    Returns the function that re-applies it (call it after adding pages).
    """
    policies: dict[int, QSizePolicy] = {}

    def apply(*_a) -> None:
        for i in range(stack.count()):
            w = stack.widget(i)
            orig = policies.setdefault(id(w), QSizePolicy(w.sizePolicy()))
            if i == stack.currentIndex():
                w.setSizePolicy(orig)
            else:
                w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
            w.updateGeometry()

    stack.currentChanged.connect(apply)
    apply()
    return apply


class ListStack(QStackedWidget):
    """Pages picked from a side list instead of a tab bar (spec §7.4: «Temas», «Prácticas»).

    It keeps the slice of the ``QTabWidget`` API the labs use (``addTab``, ``tabText``) so
    their state and tests do not change. Rows are 28 px; only the shown page sets the
    minimum width (``fit_to_current``).
    """

    ROW_PX = 28

    def __init__(self, lista: QListWidget, parent=None):
        super().__init__(parent)
        self.lista = lista
        self._names: list[str] = []
        lista.setUniformItemSizes(True)
        lista.currentRowChanged.connect(self._picked)
        self.currentChanged.connect(self._shown)
        self._fit = fit_to_current(self)

    def addTab(self, widget: QWidget, name: str) -> int:  # noqa: N802 - QTabWidget API
        i = self.addWidget(widget)
        self._names.append(name)
        item = QListWidgetItem(name)
        item.setSizeHint(QSize(0, self.ROW_PX))
        item.setToolTip(name)
        self.lista.addItem(item)
        if self.lista.currentRow() < 0:
            self.lista.setCurrentRow(0)
        self._fit()
        return i

    def tabText(self, i: int) -> str:  # noqa: N802 - QTabWidget API
        return self._names[i]

    def _picked(self, row: int) -> None:
        if 0 <= row < self.count() and row != self.currentIndex():
            self.setCurrentIndex(row)

    def _shown(self, i: int) -> None:
        if self.lista.currentRow() != i:
            self.lista.setCurrentRow(i)


class Tabs(QTabWidget):
    """Content tabs inside a panel (spec §7.3): underline, no pill background."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDocumentMode(True)
        self.setProperty("role", "content-tabs")
        self.tabBar().setProperty("role", "content-tabs")
        self.tabBar().setDrawBase(False)
        self._fit = fit_to_current(self)

    def tabInserted(self, index: int) -> None:  # noqa: N802 - Qt override
        super().tabInserted(index)
        self._fit()


class Metric(QFrame):
    """One measured value with its unit: label above, figure + unit below (spec §7.6)."""

    EMPTY = "—"

    def __init__(self, label: str, unit: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("Metric")
        self._label_text, self._unit = label, unit
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
        self.label = QLabel(label)
        self.label.setProperty("role", "metric-label")
        lay.addWidget(self.label)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.value = tabular(QLabel(self.EMPTY))
        self.value.setProperty("role", "metric-value")
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.unit = QLabel(unit)
        self.unit.setProperty("role", "metric-unit")
        row.addWidget(self.value)
        row.addWidget(self.unit, 0, Qt.AlignmentFlag.AlignBottom)
        row.addStretch(1)
        lay.addLayout(row)
        self._sync_name()

    def set_value(self, text: str, unit: str | None = None) -> None:
        self.value.setText(text)
        if unit is not None:
            self._unit = unit
            self.unit.setText(unit)
        self._sync_name()

    def clear(self) -> None:
        self.set_value(self.EMPTY)

    def text(self) -> str:
        return self.value.text()

    def _sync_name(self) -> None:
        shown = self.value.text()
        self.setAccessibleName(f"{self._label_text}: {shown} {self._unit}".strip()
                               if shown != self.EMPTY else f"{self._label_text}: sin valor")


class KeyValueList(QFrame):
    """Facts as ``key ... value`` rows on an inset block (spec §7.5, ``KeyValueGrid``).

    A row is ``(key, value)`` or ``(key, value, UiState)``; the value is coloured only for a
    real ``UiState``. ``header`` is an optional first row with a divider under it. The block
    hides itself while it has no rows, so an empty result is not a grey box.
    """

    ROW_PX = 22

    def __init__(self, parent=None, *, navegable: bool = False):
        """``navegable`` (CI-16 A14, solo lo activa Circuitos): cada fila toma el foco del
        teclado y el lector de pantalla lee «clave: valor»; las flechas arriba y abajo pasan de
        fila y Ctrl+C copia la fila. Apagado, la lista es como siempre (otros laboratorios)."""
        super().__init__(parent)
        self.navegable = navegable
        self._valores: list[QLabel] = []
        self.setObjectName("KeyValueGrid")
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(12, 8, 12, 8)
        self._grid.setHorizontalSpacing(16)
        self._grid.setVerticalSpacing(0)
        self._grid.setColumnStretch(1, 1)
        self.rows: list[tuple] = []
        self._auto_hidden = False

    def set_rows(self, rows: list[tuple], header: tuple[str, str] | None = None) -> None:
        from academic_core.ui.state import UiState
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.rows = list(rows)
        self._valores = []
        r = 0
        if header is not None:
            k, v = QLabel(header[0]), QLabel(header[1])
            k.setProperty("role", "kv-head")
            v.setProperty("role", "kv-head")
            self._place(r, k, v)
            line = QFrame()
            line.setObjectName("KeyValueDivider")
            line.setFixedHeight(1)
            self._grid.addWidget(line, r + 1, 0, 1, 2)
            r += 2
        for row in rows:
            key, value, *rest = row
            k = QLabel(key)
            k.setProperty("role", "key")
            v = tabular(QLabel(value))
            v.setProperty("role", "value")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            if rest:
                if not isinstance(rest[0], UiState):
                    raise TypeError("a key-value row is coloured only by a real UiState")
                v.setProperty("state", rest[0].value)
            if self.navegable:
                v.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                v.setAccessibleName(f"{key}: {value}")
                v.installEventFilter(self)
                self._valores.append(v)
            self._place(r, k, v)
            r += 1
        empty = not rows and header is None
        if empty and not self.isHidden():
            self._auto_hidden = True
            self.hide()
        elif not empty and self._auto_hidden and self.parentWidget() is not None:
            self._auto_hidden = False
            self.show()

    def eventFilter(self, obj, event):  # noqa: N802 — Qt override
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QGuiApplication, QKeySequence
        if (self.navegable and obj in self._valores and event.type() == QEvent.Type.KeyPress):
            i = self._valores.index(obj)
            if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                j = i + (1 if event.key() == Qt.Key.Key_Down else -1)
                if 0 <= j < len(self._valores):
                    self._valores[j].setFocus(Qt.FocusReason.OtherFocusReason)
                return True
            if event.matches(QKeySequence.StandardKey.Copy):
                QGuiApplication.clipboard().setText(obj.accessibleName())
                return True
        return super().eventFilter(obj, event)

    def _place(self, r: int, k: QLabel, v: QLabel) -> None:
        for w in (k, v):
            w.setMinimumHeight(self.ROW_PX)
        v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._grid.addWidget(k, r, 0, Qt.AlignmentFlag.AlignTop)
        self._grid.addWidget(v, r, 1)


KeyValueGrid = KeyValueList  # spec §7.5 name


class EmptyState(QFrame):
    """Honest empty state: what is missing and the one next step (spec §7.8)."""

    MAX_TEXT_PX = 360

    def __init__(self, title: str, text: str = "", parent=None, *, icon: str | None = None):
        super().__init__(parent)
        self.setObjectName("EmptyState")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 32, 24, 32)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon = None
        if icon:
            from academic_core.ui.icons import icon_pixmap
            self.icon = QLabel()
            self.icon.setPixmap(icon_pixmap(icon, self.palette().color(QPalette.ColorRole.Mid).name(), 24))
            lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = QLabel(title)
        self.title.setObjectName("EmptyTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setWordWrap(True)
        self.text = QLabel(text)
        self.text.setObjectName("CardStatus")
        self.text.setWordWrap(True)
        self.text.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        for label in (self.title, self.text):
            label.setMaximumWidth(self.MAX_TEXT_PX)
        # Word-wrapped text needs its height reserved: a scroll area or panel does not ask for
        # height-for-width, and the last line would be cut (audit F-05).
        self.text.setMinimumHeight(self.text.fontMetrics().height() * 3)
        lay.addWidget(self.title)
        lay.addWidget(self.text)
        # The one next step lives inside the empty state, not in a toolbar the user must find.
        self._action_connected = False
        self.action = QPushButton()
        self.action.hide()
        lay.addWidget(self.action, 0, Qt.AlignmentFlag.AlignHCenter)
        self._sync_action_class()

    def set(self, title: str, text: str = "") -> None:
        self.title.setText(title)
        self.text.setText(text)
        self._reserve_wrapped_height()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reserve_wrapped_height()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        self._sync_action_class()
        super().showEvent(event)

    def _reserve_wrapped_height(self) -> None:
        # D12: a wrapped title must reserve its second line, or it overlaps the text below.
        w = min(self.contentsRect().width() - 48, self.MAX_TEXT_PX)  # 24 px side margins
        if w > 0:
            self.title.setMinimumHeight(self.title.heightForWidth(w))
            self.text.setMinimumHeight(max(self.text.fontMetrics().height() * 3,
                                           self.text.heightForWidth(w)))

    def _sync_action_class(self) -> None:
        # Spec §6.4: the empty-state button is primary only when the page has no enabled
        # primary of its own; otherwise it is a secondary, so a page never shows two.
        page = _page_of(self)
        header = page.findChild(PageHeader) if page is not None else None
        taken = header is not None and header.primary is not None and header.primary.isEnabled()
        want = "" if taken else "primary"
        if self.action.property("class") != want:
            self.action.setProperty("class", want)
            _repolish(self.action)

    def set_action(self, label: str = "", callback=None) -> None:
        """Show a button that performs the next step; an empty label hides it."""
        if self._action_connected:
            self.action.clicked.disconnect()
            self._action_connected = False
        self.action.setText(label)
        self.action.setVisible(bool(label and callback))
        if label and callback:
            self.action.clicked.connect(lambda _=False: callback())
            self._action_connected = True
        self._sync_action_class()


class PageHeader(QFrame):
    """Crumbs, title, status pill and the page's actions (spec §6.4).

    Row 1: crumbs, then ``Estado`` + pill on the right. Row 2: the title (elided, full text
    in the tooltip), then secondaries -> «…» -> the one primary. Secondaries that do not fit
    move into «…», the last one first; the primary and the pill never hide.
    """

    crumb_clicked = Signal(str)
    TITLE_RESERVE_PX = 240  # the title keeps at least this much before secondaries move to «…»
    GAP = 8

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("PageHeader")
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(0)
        self._row1 = QWidget()
        # 20 px of crumbs + the 4 px gap, as one row so the 24 px pill is not clipped
        self._row1.setFixedHeight(24)
        row1 = QHBoxLayout(self._row1)
        row1.setContentsMargins(0, 0, 0, 0)
        row1.setSpacing(0)
        self._crumbs = QHBoxLayout()
        self._crumbs.setSpacing(0)
        row1.addLayout(self._crumbs)
        row1.addStretch(1)
        self.status_caption = QLabel("Estado")
        self.status_caption.setObjectName("StatusCaption")
        self.status_caption.hide()
        row1.addWidget(self.status_caption)
        row1.addSpacing(self.GAP)
        self._status_slot = QHBoxLayout()
        row1.addLayout(self._status_slot)
        root.addWidget(self._row1)
        self._row2 = QWidget()
        self._row2.setFixedHeight(HEADER_PX)
        row2 = QHBoxLayout(self._row2)
        row2.setContentsMargins(0, 0, 0, 0)
        row2.setSpacing(self.GAP)
        self.title = QLabel()
        self.title.setObjectName("PageTitle")
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row2.addWidget(self.title, 1)
        self._secondary_row = QHBoxLayout()
        self._secondary_row.setSpacing(self.GAP)
        row2.addLayout(self._secondary_row)
        self.overflow_menu = QMenu(self)
        self.overflow_button = IconButton("Más acciones", "ellipsis")
        self.overflow_button.setProperty("fixed_side", HEADER_PX)
        self.overflow_button.setFixedSize(HEADER_PX, HEADER_PX)
        self.overflow_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.overflow_button.setMenu(self.overflow_menu)
        self.overflow_button.hide()
        row2.addWidget(self.overflow_button)
        self._primary_slot = QHBoxLayout()
        row2.addLayout(self._primary_slot)
        root.addWidget(self._row2)
        self.subtitle = QLabel()
        self.subtitle.setObjectName("PageSubtitle")
        self.subtitle.hide()
        self.subtitle.setContentsMargins(0, 4, 0, 0)  # 4 px under the title (spec §6.4)
        root.addWidget(self.subtitle)
        self.crumb_texts: list[str] = []
        self.primary: QPushButton | None = None
        self.status: QLabel | None = None
        self.secondaries: list[QPushButton] = []
        self._transient: set[QPushButton] = set()
        self._suppressed: set[QPushButton] = set()
        self._overflow_actions: list[QAction] = []
        self.overflow_menu.aboutToShow.connect(self._sync_overflow)
        self._title_text = ""
        self.set_title(title)

    # -- content ----------------------------------------------------------------------------
    def set_crumbs(self, trail: list[tuple[str, str | None]]) -> None:
        while self._crumbs.count():
            item = self._crumbs.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.crumb_texts = [text for text, _ in trail]
        for i, (text, route_id) in enumerate(trail):
            last = i == len(trail) - 1
            if route_id is None or last:
                w: QWidget = QLabel(text)
                w.setProperty("role", "page-crumb-current" if last else "page-crumb-sep")
                if last:
                    w.setAccessibleName(f"Actual: {text}")
            else:
                w = QPushButton(text)
                w.setProperty("role", "page-crumb")
                w.setFlat(True)
                w.setCursor(Qt.CursorShape.PointingHandCursor)
                w.clicked.connect(lambda _c=False, rid=route_id: self.crumb_clicked.emit(rid))
            self._crumbs.addWidget(w)
            if not last:
                sep = QLabel("›")
                sep.setProperty("role", "page-crumb-sep")
                sep.setContentsMargins(6, 0, 6, 0)
                self._crumbs.addWidget(sep)

    def set_title(self, text: str) -> None:
        self._title_text = text
        self.title.setAccessibleName(text)
        self._reflow()

    def set_subtitle(self, text: str) -> None:
        self.subtitle.setText(text)
        self.subtitle.setVisible(bool(text))

    def set_primary(self, button: QPushButton | None) -> None:
        """At most one primary: a second call replaces the first (D16)."""
        if self.primary is not None and self.primary is not button:
            self._primary_slot.removeWidget(self.primary)
            self.primary.hide()
            self.primary.setParent(None)
        self.primary = button
        if button is not None:
            button.setProperty("class", "primary")
            _repolish(button)
            _PrimaryWatch(button, self)
            self._primary_slot.addWidget(button)
            button.setVisible(True)
        self._reflow()

    def add_secondary(self, button: QPushButton) -> None:
        if button.property("class") == "primary":
            button.setProperty("class", "")
            _repolish(button)
        self.secondaries.append(button)
        self._secondary_row.addWidget(button)
        self._reflow()

    def add_transient(self, button: QPushButton) -> None:
        """A secondary shown only while it is enabled («Cancelar» during a calculation).

        While disabled it takes no room and does not go into «…» (spec §8.1).
        """
        self._transient.add(button)
        self.add_secondary(button)
        _Reflow(button, self)

    def set_secondary_shown(self, button: QPushButton, shown: bool) -> None:
        """Show or withdraw a secondary for the current route; withdrawn, it takes no room
        and is not offered in «…» (e.g. nothing to add from a subject's summary)."""
        if shown:
            self._suppressed.discard(button)
        else:
            self._suppressed.add(button)
        self._reflow()

    def add_overflow(self, action: QAction) -> None:
        self._overflow_actions.append(action)
        self._reflow()

    def add_overflow_button(self, button: QPushButton) -> QAction:
        """Move an existing button into «…» (hidden; the action clicks it and follows it)."""
        act = mirror_action(button, self)
        self.add_overflow(act)
        return act

    def _sync_overflow(self) -> None:
        for act in self.overflow_menu.actions():
            b = act.property("button")
            if isinstance(b, QPushButton):
                act.setEnabled(b.isEnabled())

    def set_status(self, label: QLabel | None) -> None:
        if self.status is not None and self.status is not label:
            self._status_slot.removeWidget(self.status)
        self.status = label
        if label is not None:
            self._status_slot.addWidget(label)
        self.status_caption.setVisible(label is not None)

    # -- layout -----------------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._reflow()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        self._reflow()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        # Secondaries fold into «…» and the title elides, so only the primary, the menu and a
        # short title bound the width: the header never forces its page wider (spec §6.4).
        primary = self.primary.sizeHint().width() + self.GAP if self.primary is not None else 0
        return QSize(24 + 80 + primary + HEADER_PX + self.GAP, super().minimumSizeHint().height())

    def hidden_secondaries(self) -> list[QPushButton]:
        return [b for b in self.secondaries if b.property("overflowed")]

    def _reflow(self) -> None:
        for b in [self.primary, *self.secondaries]:
            if b is not None and b.height() != HEADER_PX:  # after polish: the QSS min-height adds borders
                b.setFixedHeight(HEADER_PX)
        avail = self.width() - 24  # 12 px side margins
        fm = self.title.fontMetrics()
        title_need = min(fm.horizontalAdvance(self._title_text), self.TITLE_RESERVE_PX)
        primary_w = self.primary.sizeHint().width() + self.GAP if self.primary is not None else 0
        idle = [b for b in self.secondaries
                if b in self._suppressed or (b in self._transient and not b.isEnabled())]
        for b in idle:
            b.setProperty("overflowed", False)
            b.setVisible(False)
        active = [b for b in self.secondaries if b not in idle]
        widths = [b.sizeHint().width() + self.GAP for b in active]
        menu_w = HEADER_PX + self.GAP

        def needed(keep: int) -> int:
            menu = bool(self._overflow_actions) or keep < len(widths)
            return title_need + primary_w + sum(widths[:keep]) + (menu_w if menu else 0)

        keep = len(widths)
        while keep > 0 and needed(keep) > avail:
            keep -= 1  # the last secondary goes to «…» first
        for i, b in enumerate(active):
            b.setProperty("overflowed", i >= keep)
            b.setVisible(i < keep)
        self.overflow_menu.clear()
        hidden = active[keep:]
        for b in hidden:
            act = self.overflow_menu.addAction(b.text().replace("&", ""))
            act.setProperty("button", b)
            act.setEnabled(b.isEnabled())
            act.triggered.connect(lambda _c=False, btn=b: btn.click())
        if hidden and self._overflow_actions:
            self.overflow_menu.addSeparator()
        for act in self._overflow_actions:
            self.overflow_menu.addAction(act)
        has_menu = bool(hidden or self._overflow_actions)
        self.overflow_button.setVisible(has_menu)
        # Elide the title into whatever the actions leave.
        room = avail - (needed(keep) - title_need)
        shown = (fm.elidedText(self._title_text, Qt.TextElideMode.ElideRight, room)
                 if 0 < room < fm.horizontalAdvance(self._title_text) else self._title_text)
        self.title.setText(shown)
        self.title.setToolTip(self._title_text if shown != self._title_text else "")


class VerificationCard(QFrame):
    """The seal of a run: did the engine's own conservation checks (KCL, KVL, Tellegen) pass?

    Presentation only. It shows the figures the engine produced and says plainly when a run has
    none; it never decides a verdict the engine did not give.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("VerificationCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.seal = QLabel()  # a pill: one line, so the wording stays short
        self.rows = KeyValueList()
        lay.addWidget(self.seal, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self.rows)
        self.clear()

    def _seal(self, text: str, state: str) -> None:
        from academic_core.ui.theme import apply_status_style
        self.seal.setText(text)
        self.seal.setAccessibleName(f"Verificación: {text}")
        apply_status_style(self.seal, state)

    def clear(self) -> None:
        self._seal("Sin ejecución todavía", "IDLE")
        self.seal.setToolTip("")
        self.rows.set_rows([])

    def show_oracle(self, oracle) -> None:
        """Add ngspice's independent verdict under the conservation figures (``None`` = not asked)."""
        if oracle is None:
            return
        name = f"ngspice {oracle.version}".strip()
        text = {
            "match": f"coincide (Δ máx. {oracle.max_abs_diff} V)",
            "differs": f"DIFIERE: {oracle.detail}",
            "unavailable": "no disponible",
            "unsupported": f"no comparable: {oracle.detail}",
        }.get(oracle.status, oracle.detail)
        self.rows.set_rows([*self.rows.rows, (name, text)])
        if oracle.status == "differs":
            self._seal("Difiere de ngspice", "ERROR")

    def show_conservation(self, cons) -> None:
        """``cons`` is an application ``ConservationView`` or ``None``."""
        if cons is None:
            self._seal("Conservación no comprobada", "IDLE")
            self.seal.setToolTip("El motor no registra comprobaciones de conservación para este análisis.")
            self.rows.set_rows([])
            return
        if cons.passed is True:
            self._seal("Núcleo determinista verificado", "SUCCESS")
        elif cons.passed is False:
            self._seal("Conservación fuera de tolerancia", "ERROR")
        else:
            self._seal("Residuos sin veredicto", "WARNING")
        rows = [("KCL (máx.)", cons.kcl), ("KVL (máx.)", cons.kvl)]
        if cons.power_balance != "—":
            rows.append(("Balance de potencia (Tellegen)", cons.power_balance))
        if cons.points > 1:
            rows.append(("Puntos resueltos", str(cons.points)))
        self.seal.setToolTip(f"Tolerancia del motor: {cons.tolerance}" if cons.tolerance else "")
        self.rows.set_rows(rows)


class HintList(QListWidget):
    """A list that says what it is for while it is empty, instead of a blank box (audit F-09)."""

    def __init__(self, hint: str = "", parent=None):
        super().__init__(parent)
        self._hint = hint

    def set_hint(self, hint: str) -> None:
        self._hint = hint
        self.viewport().update()

    def paintEvent(self, event) -> None:  # noqa: N802 — Qt override
        super().paintEvent(event)
        if self.count() == 0 and self._hint:
            from academic_core.ui.theme import current_tokens
            p = QPainter(self.viewport())
            p.setPen(QColor(current_tokens().secondary))
            p.drawText(self.viewport().rect().adjusted(12, 12, -12, -12),
                       int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), self._hint)
            p.end()


class ElidedLabel(QLabel):
    """One line of text that ends in «…» when it does not fit; the full text stays in
    ``text()`` (accessible name, tests) and in the tooltip while it is cut.

    Its minimum width is small and its height never grows with the text, so a long status
    line cannot widen or squeeze its page (D15).
    """

    MIN_PX = 120

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(self.MIN_PX, super().minimumSizeHint().height())

    def _shown(self) -> str:
        return self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight,
                                             self.contentsRect().width())

    def _sync_tip(self) -> None:
        self.setToolTip(self.text() if self._shown() != self.text() else "")

    def setText(self, text: str) -> None:  # noqa: N802 - Qt override
        super().setText(text)
        self._sync_tip()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._sync_tip()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.contentsRect(), int(self.alignment() | Qt.AlignmentFlag.AlignVCenter),
                   self._shown())
        p.end()


class Notice(QLabel):
    """One-line status under a toolbar; takes no room while it is empty (audit F-13)."""

    def __init__(self, text: str = "", parent=None):
        super().__init__("", parent)
        self.setObjectName("CardStatus")
        self.setWordWrap(True)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 — Qt override
        super().setText(text)
        self.setVisible(bool(text))
