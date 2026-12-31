# SPDX-License-Identifier: MIT
"""Product shell widgets (spec visual-shell §6): top bar and navigation tree.

Presentation only: they emit route ids and never touch services. The main
window owns routing and maps route targets onto the pinned pages.
"""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QRect, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QStyle,
    QStyleOptionToolButton, QStylePainter, QToolButton,
    QVBoxLayout, QWidget,
)

from academic_core.ui import motion
from academic_core.ui.icons import icon_pixmap
from academic_core.ui.icons import make_icon as _make_icon
from academic_core.ui.routes import AREAS, area_default, area_label, sections

RAIL_EXPANDED, RAIL_COLLAPSED = 224, 64  # spec §3.3 D-1
ICON_PX = 18  # rail icons (spec §5)
TOPBAR_PX = 48  # spec §3.3 D-2
SEARCH_W, SEARCH_H = 320, 32

_AREA_ICON = {"home": "house", "learn": "graduation-cap", "practice": "clipboard-check",
              "engineering": "circuit-board", "settings": "settings"}  # spec §5
# Bottom block (spec §6.3): Settings itself plus three shortcuts into its sections.
_SETTINGS_SHORTCUTS = (("appearance", "Apariencia", "palette"), ("data", "Datos", "database"),
                       ("about", "Acerca de", "info"))


def make_icon(name: str, normal: str, active: str | None = None) -> QIcon:
    """Lucide icon at the rail size (18 px, spec §5)."""
    return _make_icon(name, normal, active, px=ICON_PX)


def _repolish(w: QWidget) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


class _NavButton(QToolButton):
    """A rail row. Groups paint their chevron and badge on the right (spec §6.3)."""

    def __init__(self, role: str, text: str, height: int):
        super().__init__()
        self.setProperty("role", role)
        self.setText(text)
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)  # D2: one width
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setIconSize(QSize(ICON_PX, ICON_PX))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.chevron: str | None = None  # "chevron-down" | "chevron-right" | None
        self.badge = 0
        self.tokens = None
        self.icon_only = False

    ICON_X, TEXT_X_GROUP, TEXT_X_ITEM = 8, 34, 40  # 2 border + padding; icon 18 + gap 8

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        if self.icon_only or self.tokens is None:
            super().paintEvent(event)
            return
        # QToolButton centres icon + text in an Expanding row; the rail reads left-aligned
        # (spec §6.3), so the style draws only the panel and the row paints its content.
        opt = QStyleOptionToolButton()
        self.initStyleOption(opt)
        icon = self.icon()
        opt.text, opt.icon = "", QIcon()
        p = QStylePainter(self)
        p.drawComplexControl(QStyle.ComplexControl.CC_ToolButton, opt)
        t = self.tokens
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        right = self.width() - 8
        group = self.property("role") == "nav-group"
        x = self.TEXT_X_ITEM
        if group and not icon.isNull():
            state = QIcon.State.On if self.isChecked() else QIcon.State.Off
            icon.paint(p, QRect(self.ICON_X, (self.height() - ICON_PX) // 2, ICON_PX, ICON_PX),
                       Qt.AlignmentFlag.AlignCenter, QIcon.Mode.Normal, state)
            x = self.TEXT_X_GROUP
        elif group:
            x = self.ICON_X
        if self.chevron:
            pm = icon_pixmap(self.chevron, t.secondary, 16)
            p.drawPixmap(right - 16, (self.height() - 16) // 2, pm)
            right -= 16 + 8
        if self.badge > 0:
            f = p.font()
            f.setPixelSize(t.font_caption)
            f.setWeight(f.Weight.DemiBold)
            p.setFont(f)
            text = str(self.badge)
            w = p.fontMetrics().horizontalAdvance(text) + 16
            rect = QRect(right - w, (self.height() - 20) // 2, w, 20)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t.badge_bg))
            p.drawRoundedRect(rect, 10, 10)
            p.setPen(QColor(t.secondary))
            p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
            right = rect.left() - 8
        f = self.font()
        bold = self.isChecked() or self.property("holdsActive") is True
        f.setWeight(f.Weight.DemiBold if bold else f.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(t.ink if self.isEnabled() else t.tertiary))
        box = QRect(x, 0, max(0, right - x), self.height())
        shown = p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, box.width())
        p.drawText(box, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), shown)
        p.end()


class _Guides(QWidget):
    """The vertical guide under each open group and the 2×16 marker of the active item.

    Painted above the rows (the active pill would cover it otherwise) and transparent
    to the mouse.
    """

    def __init__(self, tree: "NavTree", parent: QWidget):
        super().__init__(parent)
        self._tree = tree
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        t = self._tree.tokens
        if t is None or self._tree.collapsed:
            return
        p = QPainter(self)
        x = 25  # centre of the group icon (spec §6.3)
        for _area, subs in self._tree.subitems.items():
            shown = [b for b in subs if b.isVisibleTo(self.parentWidget())]
            if not shown:
                continue
            top = shown[0].geometry().top()
            bottom = shown[-1].geometry().bottom()
            p.fillRect(QRect(x, top, 1, bottom - top + 1), QColor(t.hairline))
            for b in shown:
                if b.isChecked():
                    g = b.geometry()
                    p.fillRect(QRect(x - 1, g.center().y() - 8, 2, 16), QColor(t.accent))
        p.end()


class NavTree(QFrame):
    """Primary navigation (spec §6.3): area groups, their sections, Settings at the bottom.

    ``route_requested`` carries an area id (a group: land on its last section) or a
    route id (an item). ``buttons`` maps areas to their group row; ``items`` maps all
    20 route ids to the row that shows them as active.
    """

    route_requested = Signal(str)
    collapsed_changed = Signal(bool)
    width_changed = Signal(int)
    settings_section_requested = Signal(str)

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self.setObjectName("NavTree")
        self.setAccessibleName("Navegación principal")
        self._settings = settings  # QSettings for the folded groups; None = not kept
        self._collapsed = False
        self._anim: QVariantAnimation | None = None
        self.tokens = None
        self.area: str | None = None
        self.route_id: str | None = None
        self._content: QWidget | None = None  # set below; the event filter runs before that
        self.setFixedWidth(RAIL_EXPANDED)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("NavScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("NavContent")
        lay = QVBoxLayout(content)
        lay.setContentsMargins(8, 12, 8, 8)
        lay.setSpacing(0)
        self._items_group = QButtonGroup(self)
        self._items_group.setExclusive(True)
        self.buttons: dict[str, _NavButton] = {}
        self.items: dict[str, _NavButton] = {}
        self.subitems: dict[str, list[_NavButton]] = {}
        self._expanded: dict[str, bool] = {}
        first = True
        for area, label in AREAS:
            if area == "settings":
                continue
            if not first:
                lay.addSpacing(8)
            first = False
            group = _NavButton("nav-group", label, 32)
            group.setMaximumWidth(RAIL_EXPANDED - 16)
            group.installEventFilter(self)
            subs = []
            for r in sections(area):
                item = _NavButton("nav-item", r.label, 28)
                item.setMaximumWidth(RAIL_EXPANDED - 16)
                item.setCheckable(True)
                item.clicked.connect(lambda _c=False, rid=r.id: self.route_requested.emit(rid))
                self._items_group.addButton(item)
                self.items[r.id] = item
                subs.append(item)
            if not subs:  # Home: the group is the item
                group.setCheckable(True)
                self._items_group.addButton(group)
                self.items[area_default(area).id] = group
            group.clicked.connect(lambda _c=False, a=area: self._group_clicked(a))
            self.buttons[area] = group
            self.subitems[area] = subs
            self._expanded[area] = self._load_expanded(area)
            lay.addWidget(group)
            for item in subs:
                lay.addWidget(item)
        lay.addStretch(1)
        self._content_layout = lay
        # Keep active pill width at 208 px whether the 8 px scrollbar takes viewport width
        # (viewport == 216 -> right margin 0) or not (viewport == 224 -> right margin 8).
        def _sync_nav_margins(*_args) -> None:
            if self._collapsed:
                right = 8
            else:
                vw = self.scroll.viewport().width()
                right = max(0, vw - 216) if vw >= 216 else 8
            lay.setContentsMargins(8, 12, right, 8)

        self._sync_nav_margins = _sync_nav_margins
        self.scroll.verticalScrollBar().rangeChanged.connect(_sync_nav_margins)
        self.scroll.viewport().installEventFilter(self)
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll, 1)
        self._guides = _Guides(self, content)
        content.installEventFilter(self)
        self._content = content
        bottom = QWidget()
        blay = QVBoxLayout(bottom)
        blay.setContentsMargins(8, 0, 8, 8)
        blay.setSpacing(0)
        divider = QFrame()
        divider.setObjectName("NavDivider")
        divider.setFixedHeight(1)
        blay.addSpacing(8)
        blay.addWidget(divider)
        blay.addSpacing(8)
        settings_btn = _NavButton("nav-group", area_label("settings"), 32)
        settings_btn.setCheckable(True)
        settings_btn.clicked.connect(lambda _c=False: self.route_requested.emit("settings"))
        self._items_group.addButton(settings_btn)
        self.buttons["settings"] = settings_btn
        self.subitems["settings"] = []
        self.items["settings"] = settings_btn
        blay.addWidget(settings_btn)
        self.shortcuts: dict[str, _NavButton] = {}
        for key, label, _icon in _SETTINGS_SHORTCUTS:
            b = _NavButton("nav-group", label, 32)
            b.clicked.connect(lambda _c=False, k=key: self.settings_section_requested.emit(k))
            self.shortcuts[key] = b
            blay.addWidget(b)
        self.toggle = _NavButton("nav-group", "Contraer", 32)
        self.toggle.setAccessibleName("Contraer navegación")
        self.toggle.setToolTip("Contraer navegación")
        self.toggle.clicked.connect(lambda _c=False: self.set_collapsed(not self._collapsed))
        blay.addWidget(self.toggle)
        outer.addWidget(bottom)
        for i, (area, label) in enumerate(AREAS, start=1):
            self.buttons[area].setToolTip(f"{label}  (Ctrl+{i})")
        self._apply_visibility()
        self.refresh_icons(None)

    # -- state ------------------------------------------------------------------------------
    @property
    def collapsed(self) -> bool:
        return self._collapsed

    def is_expanded(self, area: str) -> bool:
        return self._expanded.get(area, True)

    def _load_expanded(self, area: str) -> bool:
        if self._settings is None:
            return True
        return str(self._settings.value(f"shell/nav_expanded/{area}", "1")) != "0"

    def set_expanded(self, area: str, expanded: bool) -> None:
        if not self.subitems.get(area):
            return
        self._expanded[area] = expanded
        if self._settings is not None:
            self._settings.setValue(f"shell/nav_expanded/{area}", "1" if expanded else "0")
        self._apply_visibility()

    def _group_clicked(self, area: str) -> None:
        if not self.subitems[area]:
            self.route_requested.emit(area)
        elif not self.is_expanded(area):
            self.set_expanded(area, True)
            self.route_requested.emit(area)
        elif area == self.area:
            self.set_expanded(area, False)
        else:
            self.route_requested.emit(area)

    def set_area(self, area: str) -> None:
        self.area = area
        for a, group in self.buttons.items():
            holds = a == area and bool(self.subitems.get(a))
            if bool(group.property("holdsActive")) != holds:
                group.setProperty("holdsActive", holds)
                _repolish(group)
        self.refresh_icons(self.tokens)

    def set_route(self, route_id: str) -> None:
        """Mark ``route_id`` active; its group opens so the active row is never hidden."""
        item = self.items.get(route_id)
        if item is None:
            return
        self.route_id = route_id
        item.setChecked(True)
        area = next((a for a, subs in self.subitems.items() if item in subs), None)
        if area is None:
            area = next(a for a, b in self.buttons.items() if b is item)
        if self.subitems.get(area) and not self.is_expanded(area):
            self.set_expanded(area, True)
        self.set_area(area)
        self._guides.update()

    def set_badge(self, area: str, count: int) -> None:
        """Badge on a group (spec §6.3); 0 or no data paints nothing."""
        b = self.buttons.get(area)
        if b is None:
            return
        b.badge = max(int(count or 0), 0)
        b.setAccessibleDescription(f"{b.badge} pendientes" if b.badge else "")
        b.update()

    def _apply_visibility(self) -> None:
        style = (Qt.ToolButtonStyle.ToolButtonIconOnly if self._collapsed
                 else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        for area, group in self.buttons.items():
            subs = self.subitems.get(area, [])
            open_ = self.is_expanded(area)
            group.chevron = ("chevron-down" if open_ else "chevron-right") if subs else None
            if subs:
                group.setAccessibleDescription("expandido" if open_ else "contraído")
            for item in subs:
                item.setVisible(open_ and not self._collapsed)
        for b in (*self.buttons.values(), *self.shortcuts.values(), self.toggle):
            b.setToolButtonStyle(style)
            b.icon_only = self._collapsed
            b.update()
        self._guides.update()

    def refresh_icons(self, tokens) -> None:
        from academic_core.ui.theme import LIGHT
        tokens = tokens or self.tokens or LIGHT
        self.tokens = tokens
        for area, group in self.buttons.items():
            holds = bool(group.property("holdsActive"))
            group.setIcon(make_icon(_AREA_ICON[area], tokens.accent_text if holds else tokens.secondary))
            group.tokens = tokens
        for subs in self.subitems.values():
            for b in subs:
                b.tokens = tokens
                b.update()
        for key, _label, icon in _SETTINGS_SHORTCUTS:
            self.shortcuts[key].setIcon(make_icon(icon, tokens.secondary))
            self.shortcuts[key].tokens = tokens
        self.toggle.setIcon(make_icon("panel-left-open" if self._collapsed else "panel-left-close",
                                      tokens.secondary))
        self.toggle.tokens = tokens
        self._guides.update()

    # -- events -----------------------------------------------------------------------------
    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt override
        if obj is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            self._sync_nav_margins()
        if self._content is not None and obj is self._content and event.type() in (QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self._guides.setGeometry(self._content.rect())
            self._guides.raise_()
        elif event.type() == QEvent.Type.KeyPress and isinstance(obj, _NavButton):
            area = next((a for a, b in self.buttons.items() if b is obj), None)
            if area and event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                self.set_expanded(area, event.key() == Qt.Key.Key_Right)
                return True
        return super().eventFilter(obj, event)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self.width_changed.emit(self.width())

    def set_collapsed(self, collapsed: bool, animate: bool = True) -> None:
        if collapsed == self._collapsed and self.width() == (RAIL_COLLAPSED if collapsed else RAIL_EXPANDED):
            return
        self._collapsed = collapsed
        self.toggle.setText("Expandir" if collapsed else "Contraer")
        self.toggle.setToolTip("Expandir navegación" if collapsed else "Contraer navegación")
        self.toggle.setAccessibleName(self.toggle.toolTip())
        self._apply_visibility()
        self.refresh_icons(self.tokens)
        target = RAIL_COLLAPSED if collapsed else RAIL_EXPANDED
        ms = motion.duration(motion.SLOW) if animate else 0
        if self._anim is not None:
            self._anim.stop()
        if ms == 0:
            self.setFixedWidth(target)
        else:
            self._anim = QVariantAnimation(self)
            self._anim.setStartValue(self.width())
            self._anim.setEndValue(target)
            self._anim.setDuration(ms)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.valueChanged.connect(lambda v: self.setFixedWidth(int(v)))
            self._anim.start()
        self.collapsed_changed.emit(collapsed)


NavRail = NavTree  # the old name, kept for callers that still say rail


class TopBar(QFrame):
    """Brand, the search field centred on the window and the subject chip (spec §6.2)."""

    context_clicked = Signal()
    search_clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(TOPBAR_PX)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 12, 0)
        layout.setSpacing(0)
        self.brand_slot = QWidget()
        self.brand_slot.setFixedWidth(RAIL_EXPANDED)
        bl = QHBoxLayout(self.brand_slot)
        bl.setContentsMargins(16, 0, 8, 0)
        bl.setSpacing(8)
        self.logo = QLabel()
        self.logo.setFixedSize(20, 20)
        self.logo.setAccessibleName("AcademicCore")
        self.brand = QLabel("AcademicCore")
        self.brand.setObjectName("BrandName")
        bl.addWidget(self.logo)
        bl.addWidget(self.brand)
        bl.addStretch(1)
        layout.addWidget(self.brand_slot)
        layout.addStretch(1)
        self.notice = QLabel()  # transient feedback that used to live in the status bar (§6.6)
        self.notice.setObjectName("TopNotice")
        self.notice.hide()
        layout.addWidget(self.notice)
        layout.addSpacing(12)
        self.context_chip = QPushButton("Sin asignatura")
        self.context_chip.setObjectName("ContextChip")
        self.context_chip.setAccessibleName("Asignatura activa")
        self.context_chip.setToolTip("Asignatura activa: clic para elegirla en Asignaturas")
        self.context_chip.setIconSize(QSize(16, 16))
        self.context_chip.clicked.connect(self.context_clicked)
        layout.addWidget(self.context_chip)
        # The search field is placed by hand: its centre is the window's, not the free space's.
        self.search_button = QPushButton("Buscar asignaturas, circuitos…", self)
        self.search_button.setObjectName("SearchButton")
        self.search_button.setAccessibleName("Buscar y comandos")
        self.search_button.setToolTip("Buscar e ir a… (Ctrl+K)")
        self.search_button.setFixedSize(SEARCH_W, SEARCH_H)
        self.search_button.setIconSize(QSize(16, 16))
        self.search_button.clicked.connect(self.search_clicked)
        self.shortcut_badge = QLabel("Ctrl K", self.search_button)
        self.shortcut_badge.setObjectName("ShortcutBadge")
        self.shortcut_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.refresh_icons(None)

    def refresh_icons(self, tokens) -> None:
        from academic_core.ui.theme import LIGHT
        t = tokens or LIGHT
        self.logo.setPixmap(icon_pixmap("brand", t.accent, 20))
        self.search_button.setIcon(QIcon(icon_pixmap("search", t.secondary, 16)))
        self.context_chip.setIcon(QIcon(icon_pixmap("graduation-cap", t.ink, 16)))

    def set_brand_width(self, width: int) -> None:
        """The brand slot is as wide as the rail; the name hides with the rail folded."""
        self.brand_slot.setFixedWidth(width)
        self.brand.setVisible(width >= 160)
        self._place_search()

    def set_context(self, text: str) -> None:
        self.context_chip.setText(text or "Sin asignatura")
        self._fit_notice()

    def set_notice(self, text: str) -> None:
        self._notice_text = text
        self.notice.setVisible(bool(text))
        self._fit_notice()

    def _fit_notice(self) -> None:
        """The notice lives between the search field and the chip, elided; never over either."""
        text = getattr(self, "_notice_text", "")
        right = self.width() - 12 - self.context_chip.sizeHint().width() - 12
        room = max(0, right - (self.search_button.x() + SEARCH_W + 12))
        self.notice.setMaximumWidth(room)
        fm = self.notice.fontMetrics()
        shown = fm.elidedText(text, Qt.TextElideMode.ElideMiddle, room)
        self.notice.setText(shown)
        self.notice.setToolTip(text if shown != text else "")

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._place_search()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        self._place_search()

    def _place_search(self) -> None:
        after_brand = self.brand_slot.width() + 24
        centred = (self.width() - SEARCH_W) // 2
        # Spec §6.2: centred on the window; below 900 px (or if it would touch the brand) it
        # sits 24 px after the brand instead.
        x = centred if self.width() >= 900 and centred >= after_brand else after_brand
        self.search_button.move(QPoint(x, (self.height() - SEARCH_H) // 2))
        badge = self.shortcut_badge
        badge.adjustSize()
        badge.move(SEARCH_W - badge.width() - 8, (SEARCH_H - badge.height()) // 2)
        self._fit_notice()


__all__ = ["NavRail", "NavTree", "TopBar", "make_icon", "area_default", "area_label"]
