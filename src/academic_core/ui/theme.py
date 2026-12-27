# SPDX-License-Identifier: MIT
"""AcademicCore visual system (DESIGN-SYSTEM-2026 tokens, Qt binding).

Visual-shell spec §4: cool neutrals + one blue accent, Segoe UI Variable,
mono quarantined to netlists/digests/code, 100-180ms functional motion.

Only PySide6 here — no domain, no infrastructure (architecture boundary).
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from PySide6.QtCore import QSettings
from PySide6.QtGui import QGuiApplication

ORG = "Academic Core"
APP = "Academic Core"
#: El papel de la vista previa y del PDF: no cambia con el tema de la aplicación.
PAPER_INK, PAPER_SOFT, PAPER_RULE = "#1a1a1a", "#5b5b5b", "#b9b9b9"
PAPER_SHADE, PAPER_LINK = "#f3f3f3", "#0b5cad"
APPEARANCE_KEY = "appearance"  # system | light | dark
CONTRAST_KEY = "appearance/contrast"  # normal | high (CI-16 A10)
VISION_KEY = "appearance/vision"      # normal | daltonismo (CI-16 A10)
DENSITY_KEY = "appearance/density"    # normal | compact (UI-17, pantallas QML)
MOTION_KEY = "appearance/motion"      # 1 | 0 (UI-17)
DENSITIES = ("normal", "compact")
CONTRASTES = ("normal", "high")
VISIONES = ("normal", "daltonismo")

FONT_STACK = '"Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", sans-serif'
MONO_STACK = '"Cascadia Mono", Consolas, "Courier New", monospace'


@dataclass(frozen=True)
class Tokens:
    """DESIGN-SYSTEM-2026 tokens. Legacy names kept; see the mapping in §8.

    ground=bg, card=surface, field=elevated, hairline=divider, ink=text,
    tertiary=text-disabled. ``sidebar`` is the bg tone used by menus/status.
    """

    mode: str  # light | dark
    sidebar: str
    ground: str
    card: str
    hairline: str
    ink: str
    secondary: str
    tertiary: str
    accent: str
    accent_ink: str
    accent_soft: str
    accent_text: str
    field: str
    success_bg: str
    success_ink: str
    warning_bg: str
    warning_ink: str
    error_bg: str
    error_ink: str
    info_bg: str
    info_ink: str
    idle_bg: str
    idle_ink: str
    shadow: str
    border_control: str
    disabled_bg: str
    hover: str
    pressed: str
    accent_hover: str
    popover: str
    selection: str  # opaque twin of accent_soft: a translucent fill doubles up where two parts overlap
    card_header: str  # panel header band
    inset: str  # key-value block, Metric
    control: str  # secondary button, chip
    control_hover: str
    control_pressed: str
    badge_bg: str  # neutral rail badge
    series: tuple  # categorical data colours (DESIGN-SYSTEM-2026 3.6)
    # Non-colour tokens (spec §4.2-4.3), the same in both modes.
    font_display: int = 28
    font_title: int = 22
    font_section: int = 16
    font_body: int = 14
    font_secondary: int = 13
    font_caption: int = 12
    font_metric: int = 18
    radius_sm: int = 4
    radius_md: int = 6
    radius_lg: int = 8
    radius_xl: int = 12
    radius_full: int = 999
    space: tuple = (4, 8, 12, 16, 24, 32, 48, 64, 80)  # space_1 ... space_9
    control_compact: int = 28
    control_standard: int = 32
    motion_fast: int = 100
    motion_base: int = 140
    motion_slow: int = 180
    # CI-16 A10: qué variante es (no cambia el estilo; lo lee quien quiera decirlo)
    contrast: str = "normal"   # normal | high
    vision: str = "normal"     # normal | daltonismo
    # UI-17: densidad de las pantallas QML; row_cut se quita arriba y abajo de cada fila
    density: str = "normal"    # normal | compact
    card_x: int = 20
    card_y: int = 18
    row_cut: int = 0
    scrim: str = "#47141719"  # detrás de la búsqueda, como la maqueta
    # UI-12: la pantalla del osciloscopio, oscura también en modo claro
    scope_card: str = "#0B1117"
    scope_ink: str = "#E8EEF3"
    scope_secondary: str = "#8AA0B4"
    scope_hairline: str = "#24303B"
    scope_series: tuple = ("#7FB2E5", "#F2A65A", "#7BD389", "#B9A6F0", "#F2C94C", "#9FB0BA")


LIGHT = Tokens(
    mode="light",
    sidebar="#F8F9FA",
    ground="#F8F9FA",
    card="#FFFFFF",
    hairline="#E3E5E8",
    ink="#111111",
    secondary="#54585D",
    tertiary="#A3A3A0",
    accent="#3F72A7",
    accent_ink="#FFFFFF",
    accent_soft="#E1E8F1",
    selection="#E1E8F1",
    accent_text="#2F5A88",
    field="#F4F5F7",
    success_bg="#E6F4EA",
    success_ink="#166534",
    warning_bg="#FFF1D6",
    warning_ink="#8A5300",
    error_bg="#FDE8E6",
    error_ink="#B42318",
    info_bg="#E1E8F1",
    info_ink="#2F5A88",
    idle_bg="#ECECE9",
    idle_ink="#5C5C5A",
    shadow="rgba(17, 17, 17, 0.12)",
    border_control="#84888D",
    disabled_bg="#ECEDEF",
    hover="#EDEFF2",
    pressed="#E0E3E8",
    accent_hover="#2F5A88",
    popover="#FFFFFF",
    card_header="#F4F5F7",
    inset="#F1F2F5",
    control="#E3E6EC",
    control_hover="#D8DCE4",
    control_pressed="#CDD2DB",
    badge_bg="#DDE3EA",
    series=("#3F72A7", "#B45309", "#6D4AAE", "#B4234A", "#2F7D32", "#52616B"),
)

DARK = Tokens(
    mode="dark",
    sidebar="#111111",
    ground="#111111",
    card="#1A1A1A",
    hairline="#2E2E2E",
    ink="#F5F5F5",
    secondary="#A0A0A0",
    tertiary="#5A5A5A",
    accent="#82A8CF",
    accent_ink="#0A1A1F",
    accent_soft="#1E2A36",
    selection="#1E2A36",
    accent_text="#9DBBDA",
    field="#202020",
    success_bg="#17301F",
    success_ink="#6FD08C",
    warning_bg="#3A2A0B",
    warning_ink="#F2B84B",
    error_bg="#3D1917",
    error_ink="#FF8A80",
    info_bg="#1E2A36",
    info_ink="#9DBBDA",
    idle_bg="#262626",
    idle_ink="#A0A0A0",
    shadow="rgba(0, 0, 0, 0.55)",
    border_control="#6A6A6A",
    disabled_bg="#1E1E1E",
    hover="#26282C",
    pressed="#303338",
    accent_hover="#9DBBDA",
    popover="#262626",
    card_header="#202020",
    inset="#1E1F22",
    control="#2A2D32",
    control_hover="#33373D",
    control_pressed="#34373D",
    badge_bg="#2A2D32",
    series=("#82A8CF", "#F2A03D", "#B79CF0", "#F27A9A", "#6FD08C", "#9FB0BA"),
)

# -- CI-16 A10: alto contraste y paleta para daltonismo ------------------------------------
# Alto contraste: fondo blanco o negro puros, texto y estados a ≥ 7:1 (WCAG AAA) sobre todos los
# fondos, separadores y bordes visibles (≥ 3:1). Se aplica a toda la aplicación, como el modo
# claro u oscuro; por defecto está apagado.
HC_LIGHT = replace(
    LIGHT, contrast="high",
    sidebar="#FFFFFF", ground="#FFFFFF", card="#FFFFFF", field="#FFFFFF", popover="#FFFFFF",
    hairline="#595959", ink="#000000", secondary="#1F1F1F", tertiary="#595959",
    accent="#0B4F8A", accent_hover="#083B69", accent_ink="#FFFFFF", accent_soft="#EBF1F8",
    selection="#EBF1F8", accent_text="#0B4F8A",
    success_bg="#FFFFFF", success_ink="#0B4A1E", warning_bg="#FFFFFF", warning_ink="#5C3700",
    error_bg="#FFFFFF", error_ink="#8A0F0A", info_bg="#FFFFFF", info_ink="#0B4F8A",
    idle_bg="#FFFFFF", idle_ink="#2B2B2B", border_control="#000000", disabled_bg="#F2F2F2",
    hover="#E8E8E8", pressed="#D9D9D9", card_header="#F2F2F2", inset="#F2F2F2",
    control="#F2F2F2", control_hover="#E3E3E3", control_pressed="#D4D4D4", badge_bg="#E3E3E3",
)
HC_DARK = replace(
    DARK, contrast="high",
    sidebar="#000000", ground="#000000", card="#000000", field="#000000", popover="#000000",
    hairline="#A6A6A6", ink="#FFFFFF", secondary="#E6E6E6", tertiary="#A6A6A6",
    accent="#9CC7F2", accent_hover="#C2DDF7", accent_ink="#000000", accent_soft="#102A44",
    selection="#102A44", accent_text="#9CC7F2",
    success_bg="#000000", success_ink="#8BE3A6", warning_bg="#000000", warning_ink="#FFD27A",
    error_bg="#000000", error_ink="#FFB3AD", info_bg="#000000", info_ink="#9CC7F2",
    idle_bg="#000000", idle_ink="#E0E0E0", border_control="#FFFFFF", disabled_bg="#141414",
    hover="#1F1F1F", pressed="#2E2E2E", card_header="#0D0D0D", inset="#0D0D0D",
    control="#141414", control_hover="#1F1F1F", control_pressed="#2E2E2E", badge_bg="#1F1F1F",
)

#: series para daltonismo (CI-16 A10). Criterio fijado antes de elegirlas
#: (`ui/vision_color.py`): entre cada par, ΔE76 ≥ 15 con visión normal y con protanopía,
#: deuteranopía y tritanopía simuladas (Machado 2009, severidad 1); ≥ 20 frente al texto; y
#: contraste ≥ 4,5:1 sobre `card` y `ground`. Claro: buscada por maximin con croma ≤ 60 y el
#: acento como primera serie (mínimo 25,2). Oscuro: Okabe-Ito con el bermellón aclarado.
SERIES_DALTONISMO = {
    "light": ("#3F72A7", "#AB5112", "#48005A", "#3F4851", "#876C51", "#5A1B00"),
    "dark": ("#56B4E9", "#E69F00", "#CC79A7", "#009E73", "#F0E442", "#E5703A"),
}


def tokens_de(modo: str, contraste: str = "normal", vision: str = "normal") -> Tokens:
    """Los tokens de una variante: modo claro u oscuro, contraste y visión del color."""
    base = {("light", "normal"): LIGHT, ("dark", "normal"): DARK,
            ("light", "high"): HC_LIGHT, ("dark", "high"): HC_DARK}[
        ("dark" if modo == "dark" else "light", "high" if contraste == "high" else "normal")]
    if vision == "daltonismo":
        return replace(base, vision="daltonismo", series=SERIES_DALTONISMO[base.mode])
    return base


#: las ocho variantes que puede pintar la aplicación (las pruebas de contraste las recorren)
VARIANTES = tuple(tokens_de(m, c, v) for m in ("light", "dark") for c in CONTRASTES
                  for v in VISIONES)


def ajustes_guardados() -> tuple[str, str, str]:
    """(modo, contraste, visión) guardados; un valor desconocido cuenta como «normal»."""
    st = QSettings(ORG, APP)
    contraste = str(st.value(CONTRAST_KEY, "normal"))
    vision = str(st.value(VISION_KEY, "normal"))
    return (str(st.value(APPEARANCE_KEY, "system")),
            contraste if contraste in CONTRASTES else "normal",
            vision if vision in VISIONES else "normal")


def saved_density() -> str:
    value = str(QSettings(ORG, APP).value(DENSITY_KEY, "normal"))
    return value if value in DENSITIES else "normal"


def saved_motion() -> bool:
    """Sin elegir nada, con animaciones (el sistema puede quitarlas: ``motion.reduced_motion``)."""
    return str(QSettings(ORG, APP).value(MOTION_KEY, "1")) != "0"


_STATE_BG = {
    "IDLE": ("idle_bg", "idle_ink"),
    "RUNNING": ("info_bg", "info_ink"),
    "SUCCESS": ("success_bg", "success_ink"),
    "WARNING": ("warning_bg", "warning_ink"),
    "ERROR": ("error_bg", "error_ink"),
}

# Status-pill layout tokens (UX audit S-01, non-semantic part only).
# Derived from the 12px pill font in ``stylesheet``: a generous cap that still
# fits a "short" label but bounds long free text, plus the character threshold
# beyond which the full text moves to a hover tooltip. These tokens never
# rewrite text or invent states; the visible-vocabulary mapping lives in
# ``apply_status_style`` below (UX-AUDIT-2026 §8, approved S-01).
_PILL_TOOLTIP_THRESHOLD = 24       # chars; the longest normal status string is below this
_PILL_CHAR_PX = 12                 # generous per-char allowance at the 12px pill font
_PILL_PADDING_PX = 32              # QSS pill padding (0 10px) plus rounding slack
_PILL_MAX_WIDTH = _PILL_TOOLTIP_THRESHOLD * _PILL_CHAR_PX + _PILL_PADDING_PX  # 320px

# Approved visible vocabulary for the status pill (UX-AUDIT-2026 §8). The F15
# enum in state.py is deliberately untouched -- neither member names nor the
# ``.value`` strings change. Only the pill's *visible* text is normalised here;
# the caller's original free text is preserved in the hover tooltip whenever
# there is no (more informative) tooltip already present. No PAUSED/OFFLINE
# state is introduced: neither has a real producer in the product.
_PILL_SHORT_TEXT = {
    "RUNNING": "COMPUTING",
    "WARNING": "NEEDS REVIEW",
}
_ERROR_PREFIX = "ERROR "
_ERROR_SHORT_TEXT = "ERROR"


def _short_pill_text(name: str, text: str) -> str | None:
    """Short visible text for a state name/caller text; ``None`` means keep verbatim.

    ``IDLE``/``SUCCESS`` and an ``ERROR`` message without the canonical
    ``"ERROR "`` prefix (e.g. a bare ``"REJECTED"`` hint) are shown unchanged.
    """
    if name == "ERROR":
        return _ERROR_SHORT_TEXT if text.startswith(_ERROR_PREFIX) else None
    return _PILL_SHORT_TEXT.get(name)


# Tracks the hover text *we* generated so a later status can refresh it, while
# a tooltip set by the caller (anything that is not our last value) is kept.
_STATUS_TIP_PROP = "acoreStatusTip"


def _set_status_tooltip(label, text: str) -> None:
    """Expose ``text`` on hover unless a caller-provided tooltip is present."""
    current = label.toolTip()
    if current and current != label.property(_STATUS_TIP_PROP):
        return  # a pre-existing, more informative tooltip wins
    label.setToolTip(text)
    label.setProperty(_STATUS_TIP_PROP, text)


def resolve_mode(saved: str) -> str:
    """Map a saved appearance choice to a concrete mode."""
    if saved in ("light", "dark"):
        return saved
    try:
        scheme = QGuiApplication.styleHints().colorScheme()
        return "dark" if scheme.value == 1 else "light"
    except Exception:
        return "light"


def current_tokens() -> Tokens:
    modo, contraste, vision = ajustes_guardados()
    return tokens_de(resolve_mode(modo), contraste, vision)


class _LiveTokens:
    """Read-only view of the current theme: ``live.accent`` → the token of the active mode.

    ``live.seriesN`` is the N-th categorical colour. Read at draw time, so a page
    painted after a theme change takes the new colours.
    """

    def __getattr__(self, name: str) -> str:
        t = current_tokens()
        if name.startswith("series") and name[6:].isdigit():
            return t.series[int(name[6:]) % len(t.series)]
        return getattr(t, name)


live = _LiveTokens()


def status_colors(state: str, tokens: Tokens) -> tuple[str, str]:
    """(background, foreground) for a UiState name. Unknown states stay idle."""
    bg_attr, fg_attr = _STATE_BG.get(str(state).upper(), ("idle_bg", "idle_ink"))
    return getattr(tokens, bg_attr), getattr(tokens, fg_attr)


def apply_status_style(label, state) -> None:
    """Dress a status QLabel as a pill for ``state`` (UiState or name).

    Additive: keeps ``role``/``state`` dynamic properties and repolishes so the
    ``[state=...]`` QSS selectors apply; the enum name (not the visible text)
    stays the ``state`` property. Applies the approved S-01 visible vocabulary:
    RUNNING reads ``COMPUTING``, WARNING reads ``NEEDS REVIEW`` and an
    ``ERROR ...`` message reads ``ERROR``, with the caller's original text moved
    to the hover tooltip when none is already present. IDLE/SUCCESS text is
    left byte-for-byte intact. Remaining long free text is bounded with a
    token-derived ``maximumWidth`` and exposed on hover. Repeated calls are
    idempotent and a pre-existing (more informative) tooltip is never replaced.
    """
    from PySide6.QtWidgets import QWidget

    name = (state.value if hasattr(state, "value") else str(state)).upper()
    changed = label.property("state") not in (None, name)
    label.setProperty("role", "pill")
    label.setProperty("state", name)
    if isinstance(label, QWidget):
        from PySide6.QtWidgets import QSizePolicy
        # D1/D6: a pill never stretches; the QSS pins it to 24 px so the 12 px radius rounds.
        label.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        original = label.text()
        short = _short_pill_text(name, original)
        if short is not None:
            # Move the original free text to the tooltip only when it actually
            # carried extra detail. If ``original`` already equals ``short``
            # this is a repeated call, so the tooltip is left untouched
            # (idempotence). A caller-provided tooltip is never replaced.
            if original != short:
                _set_status_tooltip(label, original)
            label.setText(short)
        # For long free text that the vocabulary leaves untouched: bound the
        # pill's footprint and expose the full message on hover.
        text = label.text()
        if len(text) > _PILL_TOOLTIP_THRESHOLD:
            label.setMaximumWidth(_PILL_MAX_WIDTH)
            _set_status_tooltip(label, text)
        label.style().unpolish(label)
        label.style().polish(label)
        label.update()
        if changed and label.isVisible():
            from academic_core.ui import motion
            motion.flash(label)


def _glyph_urls(t: Tokens) -> dict:
    """Chevrons and a tick drawn from the tokens. QSS can only point at image files, so they are
    written once per colour to the temp folder (with an @2x twin for high-DPI). Empty on failure."""
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen

    shapes = {"down": ((0.2, 0.35), (0.5, 0.65), (0.8, 0.35)), "up": ((0.2, 0.65), (0.5, 0.35), (0.8, 0.65)),
              "check": ((0.2, 0.55), (0.42, 0.75), (0.8, 0.28))}
    colours = {"down": t.secondary, "up": t.secondary, "check": t.accent_ink}
    urls: dict = {}
    try:
        folder = Path(tempfile.gettempdir()) / "academiccore-glyphs"
        folder.mkdir(exist_ok=True)
        for name, pts in shapes.items():
            tag = f"{name}-{colours[name].lstrip('#')}"
            for scale, suffix in ((24, ""), (48, "@2x")):
                path = folder / f"{tag}{suffix}.png"
                if not path.exists():
                    img = QImage(scale, scale, QImage.Format.Format_ARGB32)
                    img.fill(0)
                    painter = QPainter(img)
                    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                    pen = QPen(QColor(colours[name]), scale / 10)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                    painter.setPen(pen)
                    painter.drawPolyline([QPointF(x * scale, y * scale) for x, y in pts])
                    painter.end()
                    img.save(str(path))
            urls[name] = f"url({(folder / (tag + '.png')).as_posix()})"
    except Exception:
        return {}
    return urls


def stylesheet(tokens: Tokens) -> str:
    """Full application QSS for ``tokens`` (Fusion base)."""
    t = tokens
    g = _glyph_urls(t)
    down, up, tick = (f"image: {g[k]};" if k in g else "" for k in ("down", "up", "check"))
    return f"""
QWidget {{ font-family: {FONT_STACK}; font-size: {t.font_body}px; }}
QMainWindow, QDialog {{ background: {t.ground}; }}
QWidget[objectName="Sidebar"] {{ background: {t.ground}; }}
QLabel[objectName="SidebarHeader"] {{ color: {t.secondary}; font-size: 12px; font-weight: 600; }}
QLabel[objectName="AppTitle"] {{ color: {t.ink}; font-size: 28px; font-weight: 600; }}
QLabel[objectName="CardTitle"] {{ color: {t.ink}; font-size: 20px; font-weight: 600; }}
QLabel[objectName="SectionTitle"] {{ color: {t.ink}; font-size: 20px; font-weight: 600; }}
QLabel[objectName="Display"] {{ color: {t.ink}; font-size: 40px; font-weight: 600; }}
QLabel[objectName="Lead"] {{ color: {t.secondary}; font-size: 16px; }}
QFrame[objectName="ContinueBlock"] {{ background: {t.card}; border-radius: 12px; }}
QPushButton[role="row"] {{
    background: transparent; border: 2px solid transparent; border-radius: 8px; text-align: left;
}}
QPushButton[role="row"]:hover {{ background: {t.hover}; }}
QPushButton[role="row"]:focus {{ border: 2px solid {t.accent}; }}
QPushButton[role="row"]:disabled {{ background: transparent; }}
QLabel[role="date"] {{ color: {t.ink}; font-weight: 600; }}
QLabel[role="danger"] {{ color: {t.error_ink}; font-weight: 600; }}
QLabel[objectName="Caption"] {{ color: {t.secondary}; font-size: 12px; }}
QLabel[objectName="CardStatus"] {{ color: {t.secondary}; font-size: 13px; }}
QLabel[objectName="Mono"] {{ font-family: {MONO_STACK}; }}
QLabel[role="pill"] {{
    min-height: 24px; max-height: 24px; border-radius: 12px; padding: 0 10px;
    font-weight: 600; font-size: 12px;
    background: {t.idle_bg}; color: {t.idle_ink};
}}
QLabel[role="pill"][state="RUNNING"] {{ background: {t.info_bg}; color: {t.info_ink}; }}
QLabel[role="pill"][state="SUCCESS"] {{ background: {t.success_bg}; color: {t.success_ink}; }}
QLabel[role="pill"][state="WARNING"] {{ background: {t.warning_bg}; color: {t.warning_ink}; }}
QLabel[role="pill"][state="ERROR"] {{ background: {t.error_bg}; color: {t.error_ink}; }}
QFrame[objectName="Card"] {{
    background: {t.card}; border: 1px solid {t.hairline}; border-radius: 12px;
}}
QTabWidget::pane {{ border: 0; background: {t.ground}; }}
QTabBar::tab {{
    background: transparent; color: {t.secondary};
    padding: 8px 14px; margin: 4px 2px 0 2px; border-radius: 8px;
}}
QTabBar::tab:hover {{ color: {t.ink}; background: {t.hover}; }}
QTabBar::tab:selected {{ color: {t.accent_text}; font-weight: 600; background: {t.accent_soft}; }}
QTreeWidget[objectName="SidebarTree"], QListWidget {{
    background: transparent; border: 0; color: {t.ink};
}}
QTreeWidget[objectName="SidebarTree"]::item, QListWidget::item {{
    padding: 6px 8px; border-radius: 8px; color: {t.ink};
}}
QTreeWidget[objectName="SidebarTree"]::item:hover, QListWidget::item:hover {{ background: {t.hover}; }}
QTreeWidget::branch:selected {{ background: {t.selection}; }}
QTreeWidget::branch:hover {{ background: {t.hover}; }}
QTreeWidget[objectName="SidebarTree"]::item:selected, QListWidget::item:selected {{
    background: {t.selection}; color: {t.ink}; font-weight: 600;
}}
QTreeWidget, QTableWidget, QTextEdit[objectName="Output"] {{
    background: {t.card}; border: 1px solid {t.hairline}; border-radius: 8px;
    color: {t.ink}; selection-background-color: {t.accent_soft}; selection-color: {t.ink};
}}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background: {t.field}; border: 1px solid {t.border_control}; border-radius: {t.radius_md}px;
    padding: 7px 11px; color: {t.ink}; selection-background-color: {t.accent};
    selection-color: {t.accent_ink}; min-height: 20px;
}}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus,
QDoubleSpinBox:focus, QDateEdit:focus {{
    border: 2px solid {t.accent}; padding: 6px 10px;
}}
QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled, QComboBox:disabled,
QSpinBox:disabled, QDoubleSpinBox:disabled {{
    color: {t.tertiary}; background: {t.disabled_bg}; border-color: {t.hairline};
}}
QPushButton {{
    background: {t.control}; border: 2px solid transparent; border-radius: {t.radius_md}px;
    padding: 0 12px; color: {t.ink}; min-height: {t.control_compact}px;
}}
QPushButton:hover {{ background: {t.control_hover}; }}
QPushButton:pressed {{ background: {t.control_pressed}; }}
QWidget[density="standard"] QPushButton {{ min-height: {t.control_standard}px; }}
QPushButton:focus {{ border: 2px solid {t.accent}; }}
QPushButton:disabled {{ color: {t.tertiary}; background: {t.disabled_bg}; }}
QPushButton[class="primary"] {{
    background: {t.accent}; color: {t.accent_ink}; font-weight: 600;
}}
QPushButton[class="primary"]:hover, QPushButton[class="primary"]:pressed {{ background: {t.accent_hover}; }}
QPushButton[class="primary"]:focus {{ border: 2px solid {t.ink}; }}
QPushButton[class="primary"]:disabled {{ background: {t.disabled_bg}; color: {t.tertiary}; }}
QPushButton[class="danger"] {{ background: {t.error_ink}; color: {t.ground}; font-weight: 600; }}
QPushButton[class="danger"]:hover, QPushButton[class="danger"]:pressed {{ background: {t.error_ink}; border: 2px solid {t.ink}; }}
QPushButton[class="danger"]:focus {{ border: 2px solid {t.ink}; }}
QLabel[objectName="DialogTitle"] {{ color: {t.ink}; font-size: 18px; font-weight: 600; }}
QLabel[objectName="DialogContext"] {{ color: {t.secondary}; font-size: 13px; }}
QPushButton[class="subtle"] {{
    background: transparent; color: {t.accent_text}; font-weight: 600;
}}
QPushButton[class="subtle"]:hover {{ background: {t.accent_soft}; }}
QHeaderView::section {{
    background: {t.field}; color: {t.secondary}; border: 0;
    border-bottom: 1px solid {t.hairline}; padding: 6px 8px; font-weight: 600; font-size: 13px;
}}
QTableWidget {{ gridline-color: {t.hairline}; }}
QTableWidget::item:selected {{ background: {t.accent_soft}; color: {t.ink}; }}
QMenuBar {{ background: {t.card}; color: {t.ink}; }}
QMenuBar::item {{ padding: 4px 10px; border-radius: 6px; }}
QMenuBar::item:selected {{ background: {t.hover}; }}
QMenu {{ background: {t.popover}; border: 1px solid {t.hairline}; color: {t.ink}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t.accent_soft}; }}
QToolTip {{ background: {t.popover}; color: {t.ink}; border: 1px solid {t.hairline}; padding: 6px 10px; font-size: 12px; }}
QStatusBar {{ background: {t.card}; color: {t.secondary}; font-size: 12px; }}
QStatusBar::item {{ border: 0; }}
QDockWidget {{ color: {t.ink}; }}
QDockWidget::title {{
    background: {t.card}; color: {t.secondary}; padding: 6px; font-weight: 600;
}}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.secondary}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.secondary}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QCheckBox, QRadioButton {{ color: {t.ink}; spacing: 8px; }}
QCheckBox::indicator, QListWidget::indicator {{
    width: 14px; height: 14px; border: 2px solid {t.border_control}; border-radius: 4px; background: {t.card};
}}
QCheckBox::indicator:checked, QListWidget::indicator:checked {{
    background: {t.accent}; border-color: {t.accent}; {tick}
}}
QComboBox {{ padding-right: 30px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 28px; border: 0; }}
QComboBox::down-arrow {{ {down} width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {t.popover}; color: {t.ink}; border: 1px solid {t.hairline}; outline: 0;
    selection-background-color: {t.accent_soft}; selection-color: {t.ink};
}}
QSpinBox, QDoubleSpinBox {{ padding-right: 28px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right; width: 24px; border: 0; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right; width: 24px; border: 0; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ {up} width: 10px; height: 10px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ {down} width: 10px; height: 10px; }}
QDateEdit::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 28px; border: 0; }}
QDateEdit::down-arrow {{ {down} width: 12px; height: 12px; }}
QGroupBox {{ color: {t.ink}; border: 1px solid {t.hairline}; border-radius: 12px; margin-top: 14px; padding-top: 6px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; color: {t.secondary}; font-weight: 600; }}

/* -- product shell (spec visual-shell section 6) ------------------------ */
QFrame[objectName="TopBar"] {{ background: {t.ground}; border-bottom: 1px solid {t.hairline}; }}
QLabel[objectName="BrandName"] {{ color: {t.ink}; font-size: {t.font_section}px; font-weight: 600; }}
QLabel[objectName="TopNotice"] {{ color: {t.secondary}; font-size: {t.font_caption}px; }}
QPushButton[objectName="SearchButton"] {{
    background: {t.field}; color: {t.secondary}; border: 1px solid {t.hairline};
    border-radius: {t.radius_md}px; padding: 0 0 0 10px; text-align: left; min-height: 0;
}}
QPushButton[objectName="SearchButton"]:hover {{ background: {t.field}; border-color: {t.border_control}; }}
QPushButton[objectName="SearchButton"]:focus {{ border: 2px solid {t.accent}; padding-left: 9px; }}
QLabel[objectName="ShortcutBadge"] {{
    color: {t.secondary}; background: {t.control}; border-radius: {t.radius_sm}px;
    padding: 2px 6px; font-size: {t.font_caption}px; font-weight: 600;
}}
QPushButton[objectName="ContextChip"] {{
    background: {t.control}; color: {t.ink}; padding: 0 12px; min-height: {t.control_standard}px;
}}
QFrame[objectName="NavTree"] {{ background: {t.ground}; border-right: 1px solid {t.hairline}; }}
QScrollArea[objectName="NavScroll"], QWidget[objectName="NavContent"] {{ background: transparent; }}
QFrame[objectName="NavDivider"] {{ background: {t.hairline}; border: 0; }}
QScrollArea[objectName="NavScroll"] QScrollBar:vertical {{ width: 8px; margin: 0; }}
QToolButton[role="nav-group"], QToolButton[role="nav-item"] {{
    background: transparent; border: 2px solid transparent; border-radius: {t.radius_lg}px;
    color: {t.ink}; text-align: left;
}}
/* heights (32 / 28) are fixed in shell.py: a QSS min-height would add the 2 px border */
QToolButton[role="nav-group"] {{ padding-left: 6px; }}
QToolButton[role="nav-item"] {{ padding-left: 38px; }}
QToolButton[role="nav-group"]:hover, QToolButton[role="nav-item"]:hover {{ background: {t.hover}; }}
QToolButton[role="nav-group"]:checked, QToolButton[role="nav-item"]:checked {{
    background: {t.accent_soft}; font-weight: 600;
}}
QToolButton[role="nav-group"][holdsActive="true"] {{ font-weight: 600; }}
QToolButton[role="nav-group"]:focus, QToolButton[role="nav-item"]:focus {{ border-color: {t.accent}; }}
QFrame[objectName="PageHeader"] {{ background: transparent; }}
QLabel[objectName="PageTitle"] {{ color: {t.ink}; font-size: {t.font_title}px; font-weight: 600; }}
/* still used inside Circuits and the schematic until phase 5 */
QLabel[role="crumb-current"] {{ color: {t.ink}; font-weight: 600; font-size: 16px; padding: 4px 6px; }}
QPushButton[role="section"] {{
    background: transparent; color: {t.secondary}; font-weight: 600; padding: 6px 14px;
}}
QPushButton[role="section"]:hover {{ background: {t.hover}; color: {t.ink}; }}
QPushButton[role="section"]:checked {{ background: {t.accent_soft}; color: {t.accent_text}; }}
QScrollArea[objectName="PageScroll"], QScrollArea[objectName="PageScroll"] > QWidget > QWidget {{ background: transparent; }}
/* -- engineering workspace kit (DESIGN-SYSTEM-2026 section 4.4) ---------- */
QFrame[objectName="Panel"] {{
    background: {t.card}; border: 1px solid {t.hairline}; border-radius: {t.radius_md}px;
}}
QFrame[objectName="SubjectCard"] {{
    background: {t.card}; border: 1px solid {t.hairline}; border-radius: {t.radius_lg}px;
}}
QFrame[objectName="SubjectCard"]:hover {{ border-color: {t.accent}; }}
QFrame[objectName="SubjectCard"]:focus {{ border: 2px solid {t.accent}; }}
QLabel[role="card-title"] {{ color: {t.ink}; font-size: {t.font_body}px; font-weight: 600; }}
QLabel[role="card-meta"] {{ color: {t.secondary}; font-size: {t.font_caption}px; }}
QLabel[role="subject-badge"] {{
    border-radius: {t.radius_sm}px; padding: 2px 6px;
    background: {t.idle_bg}; color: {t.idle_ink};
}}
QLabel[role="subject-badge"][state="RUNNING"] {{ background: {t.info_bg}; color: {t.info_ink}; }}
QLabel[role="subject-badge"][state="SUCCESS"] {{ background: {t.success_bg}; color: {t.success_ink}; }}
QLabel[role="subject-badge"][state="WARNING"] {{ background: {t.warning_bg}; color: {t.warning_ink}; }}
QLabel[role="subject-badge"][state="ERROR"] {{ background: {t.error_bg}; color: {t.error_ink}; }}
QFrame[objectName="PanelHeader"] {{
    background: {t.card_header}; border-bottom: 1px solid {t.hairline};
    border-top-left-radius: {t.radius_md}px; border-top-right-radius: {t.radius_md}px;
}}  /* height: Panel fixes it at 32; a QSS min-height would add the 1 px divider (33) */
QLabel[objectName="PanelTitle"] {{ color: {t.ink}; font-size: {t.font_body}px; font-weight: 400; }}
QFrame[objectName="Metric"] {{
    background: {t.inset}; border: 1px solid {t.hairline}; border-radius: {t.radius_md}px;
}}
QFrame[objectName="KeyValueGrid"] {{
    background: {t.inset}; border: 1px solid {t.hairline}; border-radius: {t.radius_md}px;
}}
QFrame[objectName="KeyValueDivider"] {{ background: {t.hairline}; border: 0; }}
QLabel[role="kv-head"] {{ color: {t.ink}; font-size: {t.font_secondary}px; }}
QToolButton[role="icon"] {{
    background: transparent; border: 2px solid transparent; border-radius: {t.radius_md}px;
}}
QToolButton[role="icon"]:hover {{ background: {t.hover}; }}
QToolButton[role="icon"]:pressed {{ background: {t.pressed}; }}
QToolButton[role="icon"]:focus {{ border-color: {t.accent}; }}
QToolButton[role="icon"]::menu-indicator {{ image: none; width: 0; }}
QLabel[objectName="EmptyTitle"] {{ color: {t.ink}; font-size: {t.font_section}px; font-weight: 600; }}
QLabel[objectName="PageSubtitle"] {{ color: {t.secondary}; font-size: {t.font_secondary}px; }}
QLabel[objectName="StatusCaption"] {{ color: {t.secondary}; font-size: {t.font_caption}px; }}
QPushButton[role="page-crumb"] {{
    background: transparent; border: 0; padding: 0; min-height: 0;
    color: {t.secondary}; font-size: {t.font_caption}px;
}}
QPushButton[role="page-crumb"]:hover {{ color: {t.ink}; text-decoration: underline; }}
QLabel[role="page-crumb-sep"] {{ color: {t.secondary}; font-size: {t.font_caption}px; }}
QLabel[role="page-crumb-current"] {{ color: {t.ink}; font-size: {t.font_caption}px; }}
QFrame[objectName="PageHeader"] QPushButton {{ min-height: {t.control_standard}px; }}
QLabel[role="metric-label"] {{ color: {t.secondary}; font-size: 12px; }}
QLabel[role="metric-value"] {{ color: {t.ink}; font-size: {t.font_metric}px; font-weight: 600; }}
QLabel[role="metric-unit"] {{ color: {t.secondary}; font-size: 13px; }}
QLabel[role="key"] {{ color: {t.secondary}; font-size: 13px; }}
QLabel[role="value"] {{ color: {t.ink}; font-size: {t.font_secondary}px; font-weight: 600; }}
QLabel[role="value"][state="SUCCESS"] {{ color: {t.success_ink}; }}
QLabel[role="value"][state="WARNING"] {{ color: {t.warning_ink}; }}
QLabel[role="value"][state="ERROR"] {{ color: {t.error_ink}; }}
QLabel[role="value"][state="RUNNING"] {{ color: {t.info_ink}; }}
QFrame[objectName="EmptyState"] {{ background: transparent; }}
QSplitter::handle {{ background: transparent; }}
QSplitter::handle:hover {{ background: {t.hover}; }}
QTextEdit[objectName="Mono"], QTextEdit[role="mono"] {{ font-family: {MONO_STACK}; font-size: 13px; }}
QListWidget[objectName="PaletteList"]::item {{ padding: 8px 12px; }}
QTabBar[role="content-tabs"]::tab {{
    background: transparent; color: {t.secondary}; padding: 0 12px; margin: 0; border-radius: 0;
    min-height: {t.control_standard}px; border-bottom: 2px solid transparent;
}}
QTabWidget[role="content-tabs"]::pane {{ border: 0; border-top: 1px solid {t.hairline}; }}
QTabBar[role="content-tabs"]::tab:hover {{ color: {t.ink}; background: transparent; }}
QTabBar[role="content-tabs"]::tab:selected {{
    color: {t.accent_text}; font-weight: 600; border-bottom: 2px solid {t.accent};
}}
"""


def build_palette(t: Tokens):
    """Qt palette from tokens, so unstyled widgets and custom painting follow
    the theme instead of the OS scheme (light theme on a dark Windows)."""
    from PySide6.QtGui import QColor, QPalette

    pal = QPalette()
    R = QPalette.ColorRole
    for role, value in ((R.Window, t.ground), (R.WindowText, t.ink), (R.Base, t.card),
                        (R.AlternateBase, t.field), (R.Text, t.ink), (R.Button, t.field),
                        (R.ButtonText, t.ink), (R.ToolTipBase, t.popover), (R.ToolTipText, t.ink),
                        (R.Highlight, t.accent), (R.HighlightedText, t.accent_ink),
                        (R.PlaceholderText, t.secondary), (R.Mid, t.secondary),
                        (R.Link, t.accent_text)):
        pal.setColor(role, QColor(value))
    for role in (R.WindowText, R.Text, R.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(t.tertiary))
    return pal


def apply_theme(qapp, mode: str, contraste: str | None = None,
                vision: str | None = None) -> Tokens:
    """Apply Fusion + the world QSS for ``mode`` (light|dark|system).

    ``contraste`` (normal|high) and ``vision`` (normal|daltonismo), CI-16 A10, default to the
    saved choice, which defaults to «normal»: without them nothing changes.
    """
    from PySide6.QtWidgets import QApplication

    concrete = resolve_mode(mode) if mode in ("light", "dark", "system") else "light"
    _m, c_guardado, v_guardado = ajustes_guardados()
    tokens = tokens_de(concrete, contraste or c_guardado, vision or v_guardado)
    if isinstance(qapp, QApplication):
        qapp.setStyle("Fusion")
        qapp.setPalette(build_palette(tokens))
        qapp.setStyleSheet(stylesheet(tokens))
    return tokens


def apply_saved_theme(qapp) -> Tokens:
    """Apply the persisted appearance choice (default: follow the OS)."""
    settings = QSettings(ORG, APP)
    return apply_theme(qapp, settings.value(APPEARANCE_KEY, "system"))


def save_mode(mode: str) -> None:
    QSettings(ORG, APP).setValue(APPEARANCE_KEY, mode)


def save_contrast(contraste: str) -> None:
    """CI-16 A10: «normal» o «high» (alto contraste)."""
    if contraste not in CONTRASTES:
        raise ValueError(f"contraste desconocido: {contraste!r}")
    QSettings(ORG, APP).setValue(CONTRAST_KEY, contraste)


def save_vision(vision: str) -> None:
    """CI-16 A10: «normal» o «daltonismo» (series aptas para protanopía, deuteranopía y
    tritanopía)."""
    if vision not in VISIONES:
        raise ValueError(f"visión del color desconocida: {vision!r}")
    QSettings(ORG, APP).setValue(VISION_KEY, vision)


def save_density(density: str) -> None:
    if density not in DENSITIES:
        raise ValueError(f"densidad desconocida: {density!r}")
    QSettings(ORG, APP).setValue(DENSITY_KEY, density)


def save_motion(on: bool) -> None:
    QSettings(ORG, APP).setValue(MOTION_KEY, "1" if on else "0")


# -- UI-20: tokens de la maqueta para las pantallas QML (docs/ux/maqueta/proto.html) ---------
# Los widgets siguen con LIGHT/DARK; cuando no quede ninguno, estos pasan a ser los únicos.
QML_LIGHT = replace(
    LIGHT, ground="#F6F7F9", sidebar="#FBFBFC", ink="#14171A", secondary="#5B6168",
    tertiary="#666C74", hairline="#E7E9EC", accent_hover="#335F8D", accent_soft="#E8EFF7",
    success_ink="#1C7648", success_bg="#E6F4EC", warning_ink="#9A6100", warning_bg="#FBF1DC",
    error_ink="#B3261E", error_bg="#FBE9E7", card_header="#FBFBFC", shadow="#0F101828", idle_bg="#F1F3F5", idle_ink="#5B6168",
    border_control="#84888D",  # maqueta: #8A9098 y #D9DCE1; no llegan a AA (4,5:1 y 3:1)
)
QML_DARK = replace(
    DARK, ground="#15181C", card="#1E2227", popover="#1E2227", ink="#E7E9EC",
    secondary="#AEB4BB", tertiary="#949BA4", border_control="#737880", hairline="#2E333A", accent="#7FA9D6",
    accent_soft="#22344A", success_bg="#16301F", warning_bg="#33290F", error_bg="#3A1A17",
    card_header="#22262B", field="#262B31", shadow="#66000000",
)


def tokens_qml(modo: str, contraste: str = "normal", vision: str = "normal", densidad: str = "normal",
               animado: bool = True) -> Tokens:
    """Como :func:`tokens_de`, pero con la paleta de la maqueta cuando el contraste es normal."""
    t = tokens_de(modo, contraste, vision)
    if contraste != "high":
        t = replace(QML_DARK if t.mode == "dark" else QML_LIGHT, vision=t.vision, series=t.series)
    if densidad == "compact":
        t = replace(t, density=densidad, card_x=14, card_y=12, row_cut=4)
    return t if animado else replace(t, motion_fast=0, motion_base=0, motion_slow=0)

# Colores fijos (iguales en claro y oscuro) que antes estaban escritos en las vistas.
AERO_TRACK_3D = "#FF2828"
AERO_ECLIPSE = "#828282"
AERO_NIGHT = "#78121626"  # AARRGGBB
AERO_SUN = "#DCA028"
AERO_ORBIT = "#DC3C3C"
AERO_CURVE = "#285AC8"
PHYSICS_PALETTE = ("#8ecae6", "#ffb703", "#90be6d", "#f28482", "#bdb2ff", "#ffc8dd")
PHYSICS_FILL = "#4a7fb5"
