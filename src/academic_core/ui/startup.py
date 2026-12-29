# SPDX-License-Identifier: MIT
"""Product startup: splash + first-run (UI only, logic-free wiring).

- Splash: product name + version while the facade migrates.
- First-run: one Continue screen, completion persisted in QSettings.
  No accounts, no keys, no network. Offline by construction.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QSplashScreen, QVBoxLayout

from academic_core import __version__

ORG = "Academic Core"
APP = "Academic Core"
SEEN_KEY = "firstrun/seen"


def is_first_run(settings) -> bool:
    """True until the welcome screen has been accepted once."""
    return settings.value(SEEN_KEY, "0") != "1"


def mark_seen(settings) -> None:
    settings.setValue(SEEN_KEY, "1")


class FirstRunDialog(QDialog):
    """Single welcome screen (no wizard, no configuration)."""

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self._settings = settings
        self.setWindowTitle("AcademicCore")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        title = QLabel("AcademicCore")
        title.setObjectName("AppTitle")
        layout.addWidget(title)
        body = QLabel("Tu espacio académico.\n\n"
                      "Todo lo que necesitas para aprender, resolver y explorar ingeniería.\n"
                      "Todo se queda en este equipo.")
        body.setWordWrap(True)
        layout.addWidget(body)
        self.continue_button = QPushButton("Continue →")
        self.continue_button.setDefault(True)
        self.continue_button.clicked.connect(self.accept)
        layout.addWidget(self.continue_button, alignment=Qt.AlignmentFlag.AlignRight)
        self.continue_button.setFocus()

    def showEvent(self, event) -> None:
        from academic_core.ui.motion import pop_in
        super().showEvent(event)
        pop_in(self)

    def accept(self) -> None:
        mark_seen(self._settings)
        super().accept()


def make_splash(app) -> QSplashScreen:
    """Minimal Apple-style splash screen: no version number, no progress bar.

    Uses HiDPI (2x) rounded card with translucent corners and saved theme tokens
    so it follows light/dark seamlessly without clutter.
    """
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
    from academic_core.ui.theme import current_tokens

    t = current_tokens()
    w, h, dpr = 420, 260, 2.0
    px = QPixmap(int(w * dpr), int(h * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)

    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    # Rounded card with subtle tonal depth (no harsh shadow or bar)
    card_rect = QRectF(8, 8, w - 16, h - 16)
    card_path = QPainterPath()
    card_path.addRoundedRect(card_rect, 24, 24)

    bg_top = QColor(t.card)
    bg_bot = QColor(t.sidebar)
    grad = QLinearGradient(0, card_rect.top(), 0, card_rect.bottom())
    grad.setColorAt(0.0, bg_top)
    grad.setColorAt(1.0, bg_bot)
    painter.fillPath(card_path, grad)

    border = QColor(t.border_control)
    border.setAlpha(140)
    painter.setPen(QPen(border, 1.0))
    painter.drawPath(card_path)

    # Centered geometric mark (rounded squircle + crisp A monogram)
    badge_size = 56.0
    badge_x = (w - badge_size) / 2.0
    badge_y = 68.0
    badge_rect = QRectF(badge_x, badge_y, badge_size, badge_size)
    badge_path = QPainterPath()
    badge_path.addRoundedRect(badge_rect, 15, 15)
    accent = QColor(t.accent)
    accent_grad = QLinearGradient(badge_x, badge_y, badge_x + badge_size, badge_y + badge_size)
    accent_grad.setColorAt(0.0, accent.lighter(115))
    accent_grad.setColorAt(1.0, accent.darker(108))
    painter.fillPath(badge_path, accent_grad)

    mark_font = QFont()
    mark_font.setPixelSize(30)
    mark_font.setWeight(QFont.Weight.DemiBold)
    painter.setFont(mark_font)
    painter.setPen(QColor(t.accent_ink))
    painter.drawText(badge_rect.adjusted(0, -1, 0, 0), Qt.AlignmentFlag.AlignCenter, "A")

    # Clean wordmark (tight tracking, no subtitle, no version)
    title_font = QFont()
    title_font.setPixelSize(26)
    title_font.setWeight(QFont.Weight.DemiBold)
    title_font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -0.6)
    painter.setFont(title_font)
    painter.setPen(QColor(t.ink))
    painter.drawText(QRectF(0, 142, w, 40), Qt.AlignmentFlag.AlignCenter, "AcademicCore")

    # Subtle minimal loading dots (Apple-quiet, no bar)
    dot_y = 198.0
    dot_r = 2.6
    gap = 12.0
    dot_color = QColor(t.tertiary)
    painter.setPen(Qt.PenStyle.NoPen)
    for idx, alpha in enumerate((90, 165, 90)):
        c = QColor(dot_color)
        c.setAlpha(alpha)
        painter.setBrush(c)
        painter.drawEllipse(QRectF(w / 2.0 + (idx - 1) * gap - dot_r, dot_y - dot_r, dot_r * 2, dot_r * 2))

    painter.end()

    splash = QSplashScreen(
        px,
        Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint,
    )
    splash.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    return splash
