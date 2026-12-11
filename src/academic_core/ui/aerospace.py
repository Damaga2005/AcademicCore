# SPDX-License-Identifier: MIT
"""Aerospace workspace: F16 domain numbers, painted and listed honestly.

Context (central body) -> Inputs (altitude) -> Tool (compute) ->
Visualization (orbit view) -> Results (metrics with units) -> Runs (history
and deterministic replay). ``OrbitPanel`` computes circular-orbit state via
the certified F16 engine (no duplicated formulas); ``OrbitView`` paints the
rp/ra ellipse from those same numbers, never invented geometry.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPlainTextEdit, QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget,
)

from academic_core.domain.circuits.orbital import (
    EARTH,
    altitude_from_radius_m,
    circular_period_s,
    circular_velocity_m_s,
    ellipse_from_apsides_m,
    escape_velocity_m_s,
    period_from_radius_s,
    radius_from_altitude_m,
    vis_viva_velocity_m_s,
)
from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style
from academic_core.ui.workspace import EmptyState, KeyValueList, Metric, PageHeader, Panel

# Alumno local de la aplicación de escritorio (misma convención que los ejercicios de circuitos).
ALUMNO = "alumno"

BODY_ES = {"Earth": "Tierra"}  # the domain names the body in English; the screen speaks Spanish
PRESETS = (("LEO 420", "420", "420 km: órbita terrestre baja (altitud de clase ISS)"),
           ("MEO 20 200", "20200", "20 200 km: satélites de navegación (altitud de clase GPS)"),
           ("GEO 35 786", "35786", "35 786 km: órbita geoestacionaria"))


def _spaced(value: Decimal, places: int = 0) -> str:
    """Thousands separated with spaces: 35 786."""
    return f"{value:,.{places}f}".replace(",", " ")


class OrbitView(QWidget):
    """2D orbit from real rp/ra (m): Earth to scale, orbit ring, altitude marker."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(240)
        self.setAccessibleName("Vista de la órbita")
        self.setAccessibleDescription("La Tierra y la órbita dibujadas a escala desde el radio calculado")
        self.last_rp_m: Decimal | None = None
        self.last_ra_m: Decimal | None = None

    def set_orbit(self, rp_m: Decimal, ra_m: Decimal) -> None:
        self.last_rp_m, self.last_ra_m = rp_m, ra_m
        altitude = (rp_m - EARTH.radius_m) / Decimal(1000)
        self.setToolTip(f"Altitud {_spaced(altitude)} km, a escala")
        self.update()

    def paintEvent(self, _event) -> None:
        if self.last_rp_m is None or self.last_ra_m is None:
            from academic_core.ui.theme import current_tokens
            p = QPainter(self)
            p.setPen(QColor(current_tokens().secondary))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "Calcula una órbita para verla aquí.")
            p.end()
            return
        rp, ra = float(self.last_rp_m), float(self.last_ra_m)
        if not (rp > 0 and ra >= rp):
            return
        from academic_core.ui.theme import current_tokens
        tk = current_tokens()
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        a0 = (rp + ra) / 2
        b0 = max((a0 * a0 - ((ra - rp) / 2) ** 2) ** 0.5, 1.0)
        scale = min((w / 2 - 24) / a0, (h / 2 - 24) / b0)  # the whole ellipse fits, circular included
        a = a0 * scale
        c = (ra - rp) / 2 * scale
        b = max(b0 * scale, 1.0)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        body_r = max(float(EARTH.radius_m) * scale, 3.0)
        p.setPen(QPen(QColor(tk.secondary), 1))
        p.setBrush(QColor(tk.info_bg))
        focus = cx + c  # the body is at a focus, periapsis on the +x side
        p.drawEllipse(QPointF(focus, cy), body_r, body_r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.accent), 2))
        p.drawEllipse(QRectF(cx - a, cy - b, 2 * a, 2 * b))
        # Altitude marker: surface -> periapsis along +x, labelled with the real number.
        x0, x1 = focus + body_r, cx + a
        if x1 - x0 > 6:
            p.setPen(QPen(QColor(tk.warning_ink), 2))
            p.drawLine(QPointF(x0, cy), QPointF(x1, cy))
        p.setPen(QPen(QColor(tk.warning_ink), 1))
        p.setBrush(QColor(tk.accent))
        p.drawEllipse(QPointF(x1, cy), 5, 5)
        p.setPen(QColor(tk.ink))
        altitude = (self.last_rp_m - EARTH.radius_m) / Decimal(1000)
        p.drawText(QRectF(8, 6, w - 16, 20), int(Qt.AlignmentFlag.AlignLeft),
                   f"h = {_spaced(altitude)} km   ·   escala: Tierra R = {_spaced(EARTH.radius_m / 1000)} km")
        if body_r > 40:
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(focus - body_r, cy - 10, 2 * body_r, 20),
                       int(Qt.AlignmentFlag.AlignCenter), BODY_ES.get(EARTH.name, EARTH.name))
        p.end()


class TransferView(QWidget):
    """Transferencia a escala: órbitas inicial y final y las semielipses de transferencia.

    Toda la geometría sale de los radios del motor (``r1_m``, ``r2_m``, ``rb_m``); el cuerpo
    está en el foco común, los perigeos de partida en +x. ``geometry()`` devuelve las
    primitivas (en metros) para poder comprobarlas sin pintar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(240)
        self.setAccessibleName("Vista de la transferencia")
        self.setAccessibleDescription("Órbitas inicial y final y elipses de transferencia a escala")
        self.transfer: dict = {}

    def set_transfer(self, res: dict) -> None:
        self.transfer = dict(res)
        self.update()

    def geometry(self) -> dict:
        """{'circles': [r...], 'arcs': [(a, c, lado)]}: semielipse de semieje a con centro a
        c metros del foco hacia −x; lado = +1 mitad superior (de +x a −x), −1 inferior."""
        h = self.transfer.get("hohmann")
        if h is None:
            return {"circles": [], "arcs": [], "extent_m": Decimal(0)}
        circles, arcs = [h.r1_m, h.r2_m], []
        arcs.append((h.a_m, h.a_m - h.r1_m, 1))  # Hohmann: periapsis r1 (+x) → apoapsis r2 (−x)
        extent = max(h.r1_m, h.r2_m)
        b = self.transfer.get("bielliptic")
        if b is not None:
            arcs.append((b.a1_m, b.a1_m - b.r1_m, -1))     # r1 (+x) → rb (−x), mitad inferior
            arcs.append((b.a2_m, b.a2_m - b.r2_m, -1))     # rb (−x) → r2 (+x)
            extent = max(extent, b.rb_m)
        return {"circles": circles, "arcs": arcs, "extent_m": extent}

    def paintEvent(self, _event) -> None:
        from academic_core.ui.theme import current_tokens
        tk = current_tokens()
        p = QPainter(self)
        g = self.geometry()
        if not g["circles"]:
            p.setPen(QColor(tk.secondary))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "Calcula una transferencia para verla aquí.")
            p.end()
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, hgt = self.width(), self.height()
        right = max(float(r) for r in g["circles"])          # alcance hacia +x
        left = max(float(g["extent_m"]), right)              # el apocentro bielíptico va a −x
        half_h = max([right] + [(float(a) ** 2 - float(c) ** 2) ** 0.5 for a, c, _ in g["arcs"]])
        scale = min((w - 32) / (left + right), (hgt - 40) / (2 * half_h))
        cx = 16 + left * scale + ((w - 32) - (left + right) * scale) / 2
        cy = 24 + (hgt - 32) / 2
        body_r = max(float(EARTH.radius_m) * scale, 2.0)
        p.setPen(QPen(QColor(tk.secondary), 1))
        p.setBrush(QColor(tk.info_bg))
        p.drawEllipse(QPointF(cx, cy), body_r, body_r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for r, colour in zip(g["circles"], (tk.secondary, tk.ink)):
            rr = float(r) * scale
            p.setPen(QPen(QColor(colour), 1, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(cx, cy), rr, rr)
        for k, (a, c, side) in enumerate(g["arcs"]):
            af, cf = float(a) * scale, float(c) * scale
            bf = max((af * af - cf * cf) ** 0.5, 1.0)
            p.setPen(QPen(QColor(tk.accent if k == 0 else tk.warning_ink), 2))
            p.drawArc(QRectF(cx - cf - af, cy - bf, 2 * af, 2 * bf), 0, side * 180 * 16)
        p.setPen(QColor(tk.ink))
        legend = "Hohmann (arriba)" + (" · bielíptica (abajo)" if len(g["arcs"]) > 1 else "")
        p.drawText(QRectF(8, 4, w - 16, 18), int(Qt.AlignmentFlag.AlignLeft), f"A escala · {legend}")
        p.end()


class GroundTrackView(QWidget):
    """Huella en tierra (proyección equirectangular: longitud −180…180°, latitud −90…90°).

    Los puntos (latitud geocéntrica, longitud) vienen del motor (``state_from_elements`` →
    ``propagate_state`` → ``ground_track``); la vista solo los dibuja y corta la línea donde la
    longitud salta de +180 a −180. ``segments()`` devuelve los tramos para comprobarlos."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(200)
        self.setAccessibleName("Vista de la huella en tierra")
        self.setAccessibleDescription("Latitud y longitud del subpunto del satélite en proyección equirectangular")
        self.points: list = []

    def set_points(self, points: list) -> None:
        self.points = list(points)
        self.update()

    def segments(self) -> list:
        out, cur = [], []
        for lat, lon in self.points:
            if cur and abs(float(lon) - float(cur[-1][1])) > 180:
                out.append(cur)
                cur = []
            cur.append((lat, lon))
        if cur:
            out.append(cur)
        return out

    def paintEvent(self, _event) -> None:
        from academic_core.ui.theme import current_tokens
        tk = current_tokens()
        p = QPainter(self)
        if not self.points:
            p.setPen(QColor(tk.secondary))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), "Calcula una huella para verla aquí.")
            p.end()
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width() - 16, self.height() - 28
        sx = min(w / 360, 2 * h / 360)
        x0, y0 = 8 + (w - 360 * sx) / 2, 20 + (h - 180 * sx) / 2

        def pt(lat, lon):
            return QPointF(x0 + (float(lon) + 180) * sx, y0 + (90 - float(lat)) * sx)

        p.setPen(QPen(QColor(tk.secondary), 1))
        p.drawRect(QRectF(x0, y0, 360 * sx, 180 * sx))
        p.setPen(QPen(QColor(tk.secondary), 1, Qt.PenStyle.DotLine))
        for lat in (-60, -30, 0, 30, 60):
            p.drawLine(pt(lat, -180), pt(lat, 180))
        for lon in (-120, -60, 0, 60, 120):
            p.drawLine(pt(-90, lon), pt(90, lon))
        p.setPen(QPen(QColor(tk.accent), 2))
        for seg in self.segments():
            for a, b in zip(seg, seg[1:]):
                p.drawLine(pt(*a), pt(*b))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(8, 2, w, 16), int(Qt.AlignmentFlag.AlignLeft),
                   "Huella · latitud geocéntrica / longitud (°), dos cuerpos, sin precesión")
        p.end()


class OrbitPanel(QWidget):
    """Altitude in, circular-orbit state out (Earth, two-body)."""

    def __init__(self, _core, parent=None):
        super().__init__(parent)
        self.last: dict = {}
        self._runs: list[dict] = []
        self.state = UiState.IDLE

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        self.page_header = PageHeader()  # spec §8.3: P «Calcular órbita», S «Repetir»
        self.page_header.layout().setContentsMargins(12, 12, 12, 0)
        root.addWidget(self.page_header)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, 1)

        # -- left: context, inputs + tool, runs ----------------------------------
        left = QVBoxLayout()
        left.setSpacing(16)
        ctx = Panel("Cuerpo central")
        self.body_facts = KeyValueList()
        self.body_facts.set_rows([
            ("Cuerpo", BODY_ES.get(EARTH.name, EARTH.name)),
            ("Radio", f"{_spaced(EARTH.radius_m / 1000, 3)} km"),
            ("μ", f"{EARTH.mu_m3_s2:.6e} m³/s²"),
            ("Modelo", "Dos cuerpos, circular"),
        ])
        self._model_rows = list(self.body_facts.rows)
        ctx.setToolTip(str(EARTH.provenance))
        ctx.add(self.body_facts)
        left.addWidget(ctx)

        inputs = Panel("Órbita")
        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("Altitud")
        label.setProperty("role", "key")
        self.altitude_km = QLineEdit("420")
        self.altitude_km.setToolTip("Altitud sobre la superficie terrestre, km >= 0")
        self.altitude_km.setAccessibleName("Altitud en kilómetros")
        self.altitude_km.returnPressed.connect(self.recompute)
        unit = QLabel("km")
        unit.setProperty("role", "metric-unit")
        label.setBuddy(self.altitude_km)
        inputs.add(label)  # label above the field (D8, §7.9)
        row.addWidget(self.altitude_km, 1)
        row.addWidget(unit)
        inputs.body.addLayout(row)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        label2 = QLabel("Apogeo")
        label2.setProperty("role", "key")
        self.apogee_km = QLineEdit("")
        self.apogee_km.setPlaceholderText("vacío = órbita circular")
        self.apogee_km.setToolTip("Altitud del apogeo en km. Vacío: órbita circular con la altitud de arriba "
                                  "(que pasa a ser la del perigeo si rellenas el apogeo).")
        self.apogee_km.setAccessibleName("Altitud del apogeo en kilómetros (vacío = circular)")
        self.apogee_km.returnPressed.connect(self.recompute)
        unit2 = QLabel("km")
        unit2.setProperty("role", "metric-unit")
        label2.setBuddy(self.apogee_km)
        inputs.add(label2)
        row2.addWidget(self.apogee_km, 1)
        row2.addWidget(unit2)
        inputs.body.addLayout(row2)
        presets = QGridLayout()
        presets.setSpacing(6)
        self.preset_buttons: list[QPushButton] = []
        for i, (text, value, tip) in enumerate(PRESETS):
            b = QPushButton(text)
            b.setProperty("class", "subtle")
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, v=value: self._preset(v))
            self.preset_buttons.append(b)
            presets.addWidget(b, i // 2, i % 2)
        presets.setColumnStretch(2, 1)
        inputs.body.addLayout(presets)
        self.btn_compute = QPushButton("Calcular órbita")
        self.btn_compute.clicked.connect(self.recompute)
        self.status = QLabel("EN ESPERA")
        self.status.setAccessibleName("Estado del cálculo")
        apply_status_style(self.status, UiState.IDLE)
        self.page_header.set_primary(self.btn_compute)
        self.page_header.set_status(self.status)
        left.addWidget(inputs)

        transfer = Panel("Transferencia")
        tip = QLabel("Desde la órbita circular de la altitud de arriba hasta otra circular. "
                     "Con apocentro intermedio se compara además la bielíptica.")
        tip.setObjectName("CardStatus")
        tip.setWordWrap(True)
        transfer.add(tip)
        self.target_km = self._field(transfer, "Altitud de destino", "35786",
                                     "Altitud de la órbita circular de destino, km >= 0")
        self.rb_km = self._field(transfer, "Apocentro intermedio", "",
                                 "Altitud del apocentro de la bielíptica, km; vacío = solo Hohmann",
                                 placeholder="vacío = solo Hohmann")
        self.btn_transfer = QPushButton("Calcular transferencia")
        self.btn_transfer.setProperty("class", "subtle")
        self.btn_transfer.setToolTip("Δv y tiempo de Hohmann (y bielíptica) con el motor de maniobras; "
                                     "cada resultado lleva sus comprobaciones por segundo camino")
        self.btn_transfer.clicked.connect(self.compute_transfer)
        transfer.add(self.btn_transfer)
        left.addWidget(transfer)
        self.last_transfer: dict = {}

        track = Panel("Huella en tierra")
        track_tip = QLabel("Órbita circular con la altitud de arriba; la huella la calcula el motor.")
        track_tip.setObjectName("CardStatus")
        track_tip.setWordWrap(True)
        track.add(track_tip)
        self.track_inclination = self._field(track, "Inclinación", "51.6", "Inclinación de la órbita, grados (0–180)")
        self.track_jd = self._field(track, "Fecha juliana UT", "2461381.5", "Instante inicial (fecha juliana UT)")
        self.track_orbits = self._field(track, "Vueltas", "2", "Número de vueltas a dibujar (0 < n ≤ 16)")
        self.btn_track = QPushButton("Calcular huella")
        self.btn_track.setProperty("class", "subtle")
        self.btn_track.clicked.connect(self.compute_track)
        track.add(self.btn_track)
        self.track_result = QLabel("")
        self.track_result.setObjectName("CardStatus")
        self.track_result.setWordWrap(True)
        self.track_result.setAccessibleName("Resultado de la huella")
        track.add(self.track_result)
        left.addWidget(track)


        # -- balance de enlace: campos -> motor de enunciado + traza E0 ------------------
        link = Panel("Balance de enlace")
        link_tip = QLabel("Presupuesto completo (PIRE, C/N0, Eb/N0 y margen) con el motor de enunciado; "
                          "cada cálculo deja su traza E0 verificada por segundo camino.")
        link_tip.setObjectName("CardStatus")
        link_tip.setWordWrap(True)
        link.add(link_tip)
        self.link_fields: dict = {}
        for key, label, default, unit in (
                ("tx_power_dbw", "Potencia TX", "10", "dBW"),
                ("tx_gain_dbi", "Ganancia TX", "30", "dBi"),
                ("tx_feeder_loss_db", "Pérdida alimentador TX", "1", "dB"),
                ("distance_km", "Distancia", "35780", "km"),
                ("frequency_ghz", "Frecuencia", "4", "GHz"),
                ("misc_loss_db", "Pérdidas varias", "2", "dB"),
                ("rx_gain_dbi", "Ganancia RX", "40", "dBi"),
                ("system_temperature_k", "T sistema", "290", "K"),
                ("bandwidth_mhz", "Ancho de banda", "20", "MHz"),
                ("bit_rate_bps", "Tasa binaria", "10000000", "bit/s"),
                ("scheme", "Esquema (bpsk/qpsk/bfsk/ook)", "bpsk", ""),
                ("target_ber", "BER objetivo", "1E-5", "")):
            self.link_fields[key] = self._link_field(link, label, default, unit)
        self.btn_link = QPushButton("Calcular balance")
        self.btn_link.setProperty("class", "subtle")
        self.btn_link.setAccessibleName("Calcular balance de enlace")
        self.btn_link.clicked.connect(self.compute_link_budget)
        link.add(self.btn_link)
        self.link_result = QLabel("")
        self.link_result.setObjectName("CardStatus")
        self.link_result.setWordWrap(True)
        self.link_result.setAccessibleName("Resultado del balance de enlace")
        link.add(self.link_result)
        self.last_link_budget = None
        self.last_link_trace = None
        left.addWidget(link)

        self.link_diagram_panel = LinkDiagramPanel(_core, show_header=False)
        left.addWidget(self.link_diagram_panel)
        from academic_core.ui.aero_advanced import AeroAdvancedPanel

        self.aero_advanced_panel = AeroAdvancedPanel()
        left.addWidget(self.aero_advanced_panel)
        # -- ejercicios: el servicio corrige con el motor; aquí no se calcula nada -----------
        from academic_core.application.aero_exercises import AeroExerciseService
        self.exercises = getattr(_core, "aero_exercises", None) or AeroExerciseService()
        practice = Panel("Ejercicios")
        self.exercise_combo = QComboBox()
        self.exercise_combo.setAccessibleName("Ejercicio de maniobras")
        self._fill_exercises()
        self.exercise_combo.currentIndexChanged.connect(self._exercise_selected)
        practice.add(self.exercise_combo)
        self.exercise_statement = QLabel("")
        self.exercise_statement.setObjectName("CardStatus")
        self.exercise_statement.setWordWrap(True)
        self.exercise_statement.setAccessibleName("Enunciado del ejercicio")
        practice.add(self.exercise_statement)
        self.exercise_answer = QLineEdit("")
        self.exercise_answer.setPlaceholderText("tu respuesta (número)")
        self.exercise_answer.setAccessibleName("Respuesta al ejercicio")
        self.exercise_answer.returnPressed.connect(self.check_exercise)
        practice.add(self.exercise_answer)
        self.btn_exercise = QPushButton("Corregir")
        self.btn_exercise.setProperty("class", "subtle")
        self.btn_exercise.setToolTip("Compara con el valor del motor (tolerancia relativa 0,5 %)")
        self.btn_exercise.clicked.connect(self.check_exercise)
        practice.add(self.btn_exercise)
        self.exercise_result = QLabel("")
        self.exercise_result.setObjectName("CardStatus")
        self.exercise_result.setWordWrap(True)
        self.exercise_result.setAccessibleName("Corrección del ejercicio")
        practice.add(self.exercise_result)
        self.last_exercise = None
        left.addWidget(practice)

        # -- banco propio: el servicio solo guarda lo que el motor resuelve y verifica ------
        own = Panel("Ejercicio propio")
        self.own_key = QLineEdit("")
        self.own_key.setPlaceholderText("clave (minúsculas, dígitos y guiones)")
        self.own_key.setAccessibleName("Clave del ejercicio propio")
        own.add(self.own_key)
        self.own_statement = QLineEdit("")
        self.own_statement.setPlaceholderText("enunciado")
        self.own_statement.setAccessibleName("Enunciado del ejercicio propio")
        own.add(self.own_statement)
        from academic_core.domain.execution.maneuvers import MANEUVER_KINDS
        self.own_kind = QComboBox()
        self.own_kind.setAccessibleName("Tipo de problema del ejercicio propio")
        for kind in MANEUVER_KINDS:
            self.own_kind.addItem(kind, kind)
        own.add(self.own_kind)
        self.own_data = QPlainTextEdit("")
        self.own_data.setPlaceholderText("un dato por línea: clave = valor con unidad\n"
                                         "p. ej. altitude_1 = 400 km")
        self.own_data.setAccessibleName("Datos del ejercicio propio")
        self.own_data.setMaximumHeight(110)
        own.add(self.own_data)
        self.own_asked = QLineEdit("")
        self.own_asked.setPlaceholderText("magnitud pedida (p. ej. dv_total_m_s)")
        self.own_asked.setAccessibleName("Magnitud pedida del ejercicio propio")
        own.add(self.own_asked)
        self.own_unit = QLineEdit("")
        self.own_unit.setPlaceholderText("unidad de la respuesta (p. ej. m/s)")
        self.own_unit.setAccessibleName("Unidad del ejercicio propio")
        own.add(self.own_unit)
        self.btn_own_save = QPushButton("Guardar")
        self.btn_own_save.setProperty("class", "subtle")
        self.btn_own_save.setToolTip("Se guarda solo si el motor lo resuelve y verifica")
        self.btn_own_save.clicked.connect(self.save_own_exercise)
        own.add(self.btn_own_save)
        self.btn_own_delete = QPushButton("Borrar el seleccionado")
        self.btn_own_delete.setProperty("class", "subtle")
        self.btn_own_delete.setToolTip("Borra el ejercicio propio elegido arriba (los del banco fijo no)")
        self.btn_own_delete.clicked.connect(self.delete_own_exercise)
        own.add(self.btn_own_delete)
        self.own_result = QLabel("")
        self.own_result.setObjectName("CardStatus")
        self.own_result.setWordWrap(True)
        self.own_result.setAccessibleName("Resultado del ejercicio propio")
        own.add(self.own_result)
        left.addWidget(own)
        self._exercise_selected()

        runs = Panel("Ejecuciones")
        self.btn_replay = QPushButton("Repetir")
        self.btn_replay.setProperty("class", "subtle")
        self.btn_replay.setToolTip("Recalcula la ejecución elegida y la compara con los valores guardados")
        self.btn_replay.setEnabled(False)
        self.btn_replay.clicked.connect(self.replay)
        self.page_header.add_secondary(self.btn_replay)
        self.history_list = QListWidget()
        # D14: a long run line elides instead of scrolling the panel sideways.
        self.history_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.history_list.setAccessibleName("Ejecuciones de esta sesión")
        self.history_list.setMaximumHeight(140)
        self.history_list.currentRowChanged.connect(self._history_selected)
        runs.add(self.history_list)
        self.runs_hint = QLabel("Las ejecuciones de esta sesión aparecen aquí.")
        self.runs_hint.setObjectName("CardStatus")
        self.runs_hint.setWordWrap(True)  # was clipped at the panel edge
        runs.add(self.runs_hint)
        left.addWidget(runs)
        left.addStretch(1)
        left_w = QWidget()
        left_w.setLayout(left)
        left_w.setMinimumWidth(220)
        # La columna crece con los paneles (transferencia, ejercicios): se desplaza en vertical
        # en lugar de aplastar los textos con salto de línea.
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setWidget(left_w)
        left_scroll.setMinimumWidth(240)
        self.left_scroll = left_scroll
        splitter.addWidget(left_scroll)

        # -- right: visualization + results --------------------------------------
        right_w = QWidget()
        right = QVBoxLayout(right_w)
        right.setSpacing(16)
        view_panel = Panel("Vista de la órbita")
        self.orbit_view = OrbitView()
        self.orbit_view.hide()  # until the first result (D14)
        self.view_empty = EmptyState("Aún no hay órbita", "Escribe una altitud y pulsa Calcular órbita.")
        view_panel.add(self.view_empty, 1)
        view_panel.add(self.orbit_view, 1)
        right.addWidget(view_panel, 1)
        self.transfer_view = TransferView()
        self.transfer_view.hide()  # hasta la primera transferencia
        view_panel.add(self.transfer_view, 1)
        self.track_view = GroundTrackView()
        self.track_view.hide()  # hasta la primera huella
        view_panel.add(self.track_view, 1)

        results = Panel("Resultados")
        grid = QGridLayout()
        grid.setSpacing(10)
        self.metrics = {
            "r": Metric("Radio orbital", "km"), "h": Metric("Altitud", "km"),
            "v": Metric("Velocidad circular", "km/s"), "T": Metric("Periodo", "min"),
            "vesc": Metric("Velocidad de escape", "km/s"),
        }
        self.extra = {
            "ra": Metric("Radio del apogeo", "km"), "va": Metric("Velocidad en el apogeo", "km/s"),
            "a": Metric("Semieje mayor", "km"), "e": Metric("Excentricidad", ""),
        }
        self._base_labels = {k: m._label_text for k, m in self.metrics.items()}
        for i, m in enumerate((*self.metrics.values(), *self.extra.values())):
            grid.addWidget(m, i // 3, i % 3)
        for m in self.extra.values():
            m.hide()
        for col in range(3):
            grid.setColumnStretch(col, 1)
        results.body.addLayout(grid)
        self.result_label = QLabel("Aún sin cálculo")
        self.result_label.setObjectName("CardStatus")
        self.result_label.setWordWrap(True)
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        results.add(self.result_label)
        self.transfer_label = QLabel("")
        self.transfer_label.setObjectName("CardStatus")
        self.transfer_label.setWordWrap(True)
        self.transfer_label.setAccessibleName("Resultado de la transferencia")
        self.transfer_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.transfer_label.hide()
        results.add(self.transfer_label)
        right.addWidget(results)
        splitter.addWidget(right_w)
        splitter.setStretchFactor(1, 1)

    @staticmethod
    def _link_field(panel, text: str, value: str, unit: str) -> QLineEdit:
        label = QLabel(text)
        label.setProperty("role", "key")
        edit = QLineEdit(value)
        edit.setAccessibleName(text)
        label.setBuddy(edit)
        panel.add(label)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(edit, 1)
        if unit:
            unit_label = QLabel(unit)
            unit_label.setProperty("role", "metric-unit")
            row.addWidget(unit_label)
        panel.body.addLayout(row)
        return edit

    def compute_link_budget(self) -> None:
        """Balance desde los campos: el motor de enunciado calcula y la traza E0 verifica
        por segundo camino; aquí solo se muestran ambos resultados."""
        from academic_core.domain.circuits.satcom import link_problems as LP
        from academic_core.domain.execution.linkbudget import explain_link_budget
        texts = {k: edit.text().strip() for k, edit in self.link_fields.items()}
        try:
            values = {k: Decimal(v) for k, v in texts.items() if k != "scheme"}
            res = LP.statement_link_budget(scheme=texts["scheme"], **values)
            trace = explain_link_budget(**texts)
        except Exception as exc:
            self.last_link_budget = None
            self.last_link_trace = None
            self.link_result.setText(f"error: {exc}")
            return
        self.last_link_budget = res
        self.last_link_trace = trace
        checks = trace.checks()
        ok = bool(checks) and checks[0].check.status.name == "PASS"
        self.link_result.setText(
            f"Eb/N0 = {res.ebno_db:.2f} dB · requerida {res.required_ebno_db:.2f} dB · "
            f"margen {res.margin_db:.2f} dB · traza E0: {'OK' if ok else 'revisar'}")
    @staticmethod
    def _field(panel, text: str, value: str, tip: str, placeholder: str = "") -> QLineEdit:
        label = QLabel(text)
        label.setProperty("role", "key")
        edit = QLineEdit(value)
        edit.setToolTip(tip)
        edit.setAccessibleName(f"{text} en kilómetros")
        if placeholder:
            edit.setPlaceholderText(placeholder)
        unit = QLabel("km")
        unit.setProperty("role", "metric-unit")
        label.setBuddy(edit)
        panel.add(label)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(edit, 1)
        row.addWidget(unit)
        panel.body.addLayout(row)
        return edit

    # -- computation (certified engine only) ---------------------------------------
    @staticmethod
    def solve_transfer(h1_km: str, h2_km: str, rb_km: str = "") -> dict:
        """Hohmann (and bi-elliptic if ``rb_km``) between circular Earth orbits, via the
        maneuvers statement entries (fail-closed: raises if an engine check fails)."""
        from academic_core.domain.circuits.orbital import problems as P
        kw = dict(mu=f"{EARTH.mu_m3_s2} m^3/s^2", body_radius=f"{EARTH.radius_m} m",
                  altitude_1=f"{h1_km} km", altitude_2=f"{h2_km} km")
        out = {"hohmann": P.hohmann_alrededor(**kw)}
        if rb_km:
            from academic_core.domain.circuits.orbital.orbits import km_to_m
            rb_m = radius_from_altitude_m(km_to_m(Decimal(rb_km)), EARTH.radius_m)
            out["bielliptic"] = P.transferencia_bieliptica(
                mu=kw["mu"], body_radius=kw["body_radius"], altitude_1=kw["altitude_1"],
                altitude_2=kw["altitude_2"], rb=f"{rb_m} m")
        return out

    def compute_transfer(self) -> None:
        h1 = self.altitude_km.text().strip()
        h2 = self.target_km.text().strip()
        rb = self.rb_km.text().strip()
        try:
            res = self.solve_transfer(h1, h2, rb)
        except (InvalidOperation, ValueError, ArithmeticError) as exc:
            self.last_transfer = {}
            self.transfer_view.set_transfer({})
            self.transfer_label.setText(f"error: {str(exc)[:160]}")
            self.transfer_label.show()
            self._set_state(UiState.ERROR, "ERROR")
            return
        self.last_transfer = res
        self.transfer_view.set_transfer(res)
        self.transfer_view.show()
        km = Decimal(1000)
        h = res["hohmann"]
        text = (f"Hohmann: Δv₁ = {h.dv1_m_s / km:.4f} km/s · Δv₂ = {h.dv2_m_s / km:.4f} km/s · "
                f"Δv total = {h.dv_total_m_s / km:.4f} km/s · t = {h.transfer_time_s / 3600:.2f} h")
        b = res.get("bielliptic")
        if b is not None:
            better = "menos" if b.dv_total_m_s < h.dv_total_m_s else "más"
            text += (f"\nBielíptica: Δv total = {b.dv_total_m_s / km:.4f} km/s ({better} que Hohmann) · "
                     f"t = {b.transfer_time_s / 86400:.2f} días")
        n_checks = sum(len(r.checks) for r in res.values())
        text += f"\n{n_checks} comprobaciones por segundo camino superadas (dos cuerpos, impulsos instantáneos)."
        self.transfer_label.setText(text)
        self.transfer_label.show()
        self._set_state(UiState.SUCCESS, "ÉXITO")

    @staticmethod
    def solve_ground_track(h_km: str, inclination_deg: str, jd_ut: str, orbits: str, samples_per_orbit: int = 72):
        """Puntos (latitud geocéntrica °, longitud °) de una órbita circular, con el motor."""
        from academic_core.domain.circuits.math import decimal_pi, make_context
        from academic_core.domain.circuits.orbital import ground as GR
        from academic_core.domain.circuits.orbital import state_vector as SV
        ctx = make_context()
        h = Decimal(h_km) * 1000
        inc = Decimal(inclination_deg)
        n_orb = Decimal(orbits)
        jd = Decimal(jd_ut)
        if h < 0 or not 0 <= inc <= 180 or not 0 < n_orb <= 16:
            raise ValueError("altitud ≥ 0, inclinación 0–180°, 0 < vueltas ≤ 16")
        a = EARTH.radius_m + h
        mu = EARTH.mu_m3_s2
        inc_r = ctx.divide(ctx.multiply(inc, decimal_pi()), Decimal(180))
        sv = SV.state_from_elements(mu, Decimal(0), inc_r, Decimal(0), None, None, a_m=a, arg_latitude_rad=Decimal(0)) \
            if 0 < inc < 180 else SV.state_from_elements(mu, Decimal(0), inc_r, None, None, None, a_m=a,
                                                         true_longitude_rad=Decimal(0))
        period = circular_period_s(a, mu)
        total = int((n_orb * samples_per_orbit).to_integral_value())
        pts = []
        for k in range(total + 1):
            t = ctx.divide(ctx.multiply(period, Decimal(k)), Decimal(samples_per_orbit))
            st = SV.propagate_state(sv.r_vec, sv.v_vec, t, mu)
            g = GR.ground_track(st.r_vec, ctx.add(jd, ctx.divide(t, Decimal(86400))), EARTH.radius_m)
            if not g.verified:
                raise ValueError("huella sin verificar")
            pts.append((g.geocentric_latitude_deg, g.longitude_deg))
        return pts

    def compute_track(self) -> None:
        try:
            pts = self.solve_ground_track(self.altitude_km.text().strip(), self.track_inclination.text().strip(),
                                          self.track_jd.text().strip(), self.track_orbits.text().strip())
        except Exception as exc:  # entrada no válida o motor que no verifica
            self.track_result.setText(f"error: {str(exc)[:160]}")
            return
        self.track_view.set_points(pts)
        self.view_empty.hide()
        self.track_view.show()
        top = max(float(p[0]) for p in pts)
        self.track_result.setText(f"{len(pts)} puntos · latitud máxima {top:.2f}°")

    def _fill_exercises(self, select: str | None = None) -> None:
        self.exercise_combo.blockSignals(True)
        self.exercise_combo.clear()
        own = {e.key for e in self.exercises.own(ALUMNO)} if self.exercises.repo is not None else set()
        for key in self.exercises.keys(ALUMNO):
            self.exercise_combo.addItem(f"{key} (propio)" if key in own else key, key)
        if select is not None:
            idx = self.exercise_combo.findData(select)
            if idx >= 0:
                self.exercise_combo.setCurrentIndex(idx)
        self.exercise_combo.blockSignals(False)

    @staticmethod
    def _parse_own_data(text: str) -> dict:
        data = {}
        for n, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            if "=" not in line:
                raise ValueError(f"línea {n}: falta «=» (clave = valor)")
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip()
        return data

    def save_own_exercise(self) -> None:
        try:
            data = self._parse_own_data(self.own_data.toPlainText())
            ex = self.exercises.save_own(ALUMNO, self.own_key.text().strip(), self.own_statement.text(),
                                         self.own_kind.currentData(), data, self.own_asked.text().strip(),
                                         self.own_unit.text().strip())
        except Exception as exc:  # validación del servicio o motor que no lo resuelve
            self.own_result.setText(f"No se guarda: {str(exc)[:160]}")
            return
        self.own_result.setText(f"Guardado «{ex.key}»: el motor lo resuelve y verifica.")
        self._fill_exercises(select=ex.key)
        self._exercise_selected()

    def delete_own_exercise(self) -> None:
        key = self.exercise_combo.currentData()
        try:
            done = key is not None and self.exercises.delete_own(ALUMNO, key)
        except Exception as exc:
            self.own_result.setText(f"No se borra: {str(exc)[:160]}")
            return
        self.own_result.setText(f"Borrado «{key}»." if done else "Solo se pueden borrar ejercicios propios.")
        if done:
            self._fill_exercises()
            self._exercise_selected()

    def _exercise_selected(self, *_args) -> None:
        key = self.exercise_combo.currentData()
        if key is None:
            return
        ex = self.exercises.get(key, ALUMNO)
        self.exercise_statement.setText(f"{ex.statement}\nUnidad de la respuesta: {ex.unit}")
        self.exercise_result.setText("")
        self.exercise_answer.clear()

    def check_exercise(self) -> None:
        key = self.exercise_combo.currentData()
        try:
            res = self.exercises.check(key, self.exercise_answer.text(), ALUMNO)
        except Exception as exc:  # respuesta no numérica u otra entrada inválida
            self.last_exercise = None
            self.exercise_result.setText(f"error: {str(exc)[:120]}")
            return
        self.last_exercise = res
        if not res.verified:
            self.exercise_result.setText("Sin veredicto: el motor no pudo verificar su resultado.")
        elif res.correct:
            self.exercise_result.setText(f"Correcto (error relativo {res.relative_error * 100:.2f} %).")
        else:
            self.exercise_result.setText(
                f"No coincide: el motor da {res.engine_value:.6g} {res.unit} "
                f"(error relativo {res.relative_error * 100:.2f} %, tolerancia 0,5 %).")

    @staticmethod
    def solve(h_km: Decimal) -> dict:
        """Circular-orbit state for an altitude in km (raises on invalid input)."""
        from academic_core.domain.circuits.orbital.orbits import km_to_m
        r = radius_from_altitude_m(km_to_m(h_km), EARTH.radius_m)
        return {"r_m": r, "h_m": altitude_from_radius_m(r, EARTH.radius_m),
                "v_m_s": circular_velocity_m_s(r, EARTH.mu_m3_s2),
                "T_s": circular_period_s(r, EARTH.mu_m3_s2),
                "vesc_m_s": escape_velocity_m_s(r, EARTH.mu_m3_s2)}

    @staticmethod
    def solve_ellipse(hp_km: Decimal, ha_km: Decimal) -> dict:
        """Elliptical-orbit state from perigee and apogee altitudes in km (vis-viva, two-body)."""
        from academic_core.domain.circuits.orbital.orbits import km_to_m
        rp = radius_from_altitude_m(km_to_m(hp_km), EARTH.radius_m)
        ra = radius_from_altitude_m(km_to_m(ha_km), EARTH.radius_m)
        a, e = ellipse_from_apsides_m(rp, ra)  # rejects apogee < perigee
        mu = EARTH.mu_m3_s2
        return {"r_m": rp, "h_m": altitude_from_radius_m(rp, EARTH.radius_m),
                "v_m_s": vis_viva_velocity_m_s(rp, a, mu), "T_s": period_from_radius_s(a, mu),
                "vesc_m_s": escape_velocity_m_s(rp, mu), "elliptic": True,
                "ra_m": ra, "va_m_s": vis_viva_velocity_m_s(ra, a, mu), "a_m": a, "e": e}

    def _preset(self, value: str) -> None:
        self.altitude_km.setText(value)
        self.apogee_km.setText("")  # the presets are circular orbits
        self.recompute()

    def _solve_inputs(self, altitude: str, apogee: str) -> dict:
        if apogee:
            return self.solve_ellipse(Decimal(altitude), Decimal(apogee))
        return self.solve(Decimal(altitude))

    def recompute(self) -> None:
        text = self.altitude_km.text().strip()
        apogee = self.apogee_km.text().strip()
        try:
            state = self._solve_inputs(text, apogee)
        except (InvalidOperation, ValueError, ArithmeticError):
            self.last = {}
            for m in self.metrics.values():
                m.clear()
            self.result_label.setText("error: escribe la altitud como un número de km, cero o más"
                                      + (" (el apogeo no puede estar por debajo del perigeo)" if apogee else ""))
            self._set_state(UiState.ERROR, "ERROR")
            return
        self.last = state
        self._show(state)
        self._remember(text, apogee, state)
        self._set_state(UiState.SUCCESS, "ÉXITO")

    def _show(self, s: dict) -> None:
        elliptic = bool(s.get("elliptic"))
        self.orbit_view.set_orbit(s["r_m"], s["ra_m"] if elliptic else s["r_m"])
        self.view_empty.hide()
        self.orbit_view.show()
        km = Decimal(1000)
        labels = {"r": "Radio del perigeo", "h": "Altitud del perigeo", "v": "Velocidad en el perigeo",
                  "vesc": "Escape en el perigeo"}
        for key, m in self.metrics.items():
            m._label_text = labels[key] if elliptic and key in labels else self._base_labels[key]
            m.label.setText(m._label_text)
            m._sync_name()
        for m in self.extra.values():
            m.setVisible(elliptic)
        self._model_row(elliptic)
        if elliptic:
            self.extra["ra"].set_value(_spaced(s["ra_m"] / km, 1))
            self.extra["va"].set_value(f"{s['va_m_s'] / km:.3f}")
            self.extra["a"].set_value(_spaced(s["a_m"] / km, 1))
            self.extra["e"].set_value(f"{s['e']:.5f}")
        self.metrics["r"].set_value(_spaced(s["r_m"] / km, 1))
        self.metrics["h"].set_value(_spaced(s["h_m"] / km, 1))
        self.metrics["v"].set_value(f"{s['v_m_s'] / km:.3f}")
        self.metrics["T"].set_value(_spaced(s["T_s"] / 60, 1))
        self.metrics["vesc"].set_value(f"{s['vesc_m_s'] / km:.3f}")
        if elliptic:
            self.result_label.setText(
                f"e = {s['e']:.5f} · v_p = {s['v_m_s'] / km:.3f} km/s · v_a = {s['va_m_s'] / km:.3f} km/s · "
                f"T = {s['T_s'] / 60:.1f} min")
        else:
            self.result_label.setText(
                f"v = {s['v_m_s'] / km:.3f} km/s · T = {s['T_s'] / 60:.1f} min · "
                f"v_esc = {s['vesc_m_s'] / km:.3f} km/s")

    def _model_row(self, elliptic: bool) -> None:
        rows = [(k, v) for k, v in self._model_rows if k != "Modelo"]
        rows.append(("Modelo", "Dos cuerpos, elíptica (vis-viva)" if elliptic else "Dos cuerpos, circular"))
        self.body_facts.set_rows(rows)

    # -- runs + replay ----------------------------------------------------------------
    def _remember(self, altitude_text: str, apogee_text: str, state: dict) -> None:
        if self._runs and self._runs[-1]["altitude"] == altitude_text and self._runs[-1]["apogee"] == apogee_text:
            return
        self._runs.append({"altitude": altitude_text, "apogee": apogee_text, "state": state})
        km = Decimal(1000)
        where = f"{altitude_text}–{apogee_text} km" if apogee_text else f"{altitude_text} km"
        self.history_list.addItem(QListWidgetItem(
            f"{where} → {state['v_m_s'] / km:.3f} km/s · {state['T_s'] / 60:.1f} min"))
        self.history_list.setCurrentRow(self.history_list.count() - 1)
        self.runs_hint.hide()

    def _history_selected(self, row: int) -> None:
        self.btn_replay.setEnabled(0 <= row < len(self._runs))

    def replay(self) -> None:
        """Recompute the selected run from its input and compare exactly."""
        row = self.history_list.currentRow()
        if not 0 <= row < len(self._runs):
            return
        run = self._runs[row]
        self.altitude_km.setText(run["altitude"])
        self.apogee_km.setText(run["apogee"])
        again = self._solve_inputs(run["altitude"], run["apogee"])
        self.last = again
        self._show(again)
        same = again == run["state"]
        self._set_state(UiState.SUCCESS if same else UiState.WARNING,
                        "EQUIVALENTE" if same else "DISTINTO")

    def _set_state(self, state: UiState, text: str) -> None:
        self.state = state
        self.status.setText(text)
        apply_status_style(self.status, state)

class LinkDiagramPanel(QWidget):
    """Diagrama de enlace: cadena de bloques del motor (satcom.link_diagram) evaluada y
    pintada desde el mismo modelo — el SVG lleva un ``data-block-id`` por bloque y los
    niveles son los de la evaluación, nunca geometría inventada por la vista."""

    def __init__(self, _core=None, parent=None, show_header: bool = True):
        super().__init__(parent)
        self.last_result = None
        self.last_svg: str = ""
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        if show_header:
            header = PageHeader()
            header.layout().setContentsMargins(12, 12, 12, 0)
            root.addWidget(header)

        inputs = Panel("Cadena de enlace")
        self.fields: dict[str, QLineEdit] = {}
        specs = (
            ("eirp_dbw", "PIRE (dBW)", "80", "PIRE del transmisor, dBW"),
            ("distance_km", "Distancia (km)", "35780", "Distancia del trayecto, km"),
            ("frequency_ghz", "Frecuencia (GHz)", "6", "Frecuencia del enlace, GHz"),
            ("medium_loss_db", "Pérdidas del medio (dB)", "2", "Atenuación del medio (atmósfera, lluvia…), dB >= 0"),
            ("rx_gain_dbi", "Ganancia RX (dBi)", "45", "Ganancia de la antena receptora en el eje, dBi"),
            ("system_temperature_k", "T sistema (K)", "290", "Temperatura de sistema en la entrada del receptor, K"),
            ("bandwidth_mhz", "Ancho de banda (MHz)", "20", "Ancho de banda del receptor, MHz"),
            ("threshold_cn_db", "Umbral C/N (dB)", "25", "C/N requerida para el margen, dB"),
        )
        grid = QGridLayout()
        grid.setSpacing(6)
        for i, (key, label, default, tip) in enumerate(specs):
            lab = QLabel(label)
            lab.setProperty("role", "key")
            edit = QLineEdit(default)
            edit.setToolTip(tip)
            edit.setAccessibleName(label)
            edit.returnPressed.connect(self.recompute)
            lab.setBuddy(edit)
            grid.addWidget(lab, i, 0)
            grid.addWidget(edit, i, 1)
            self.fields[key] = edit
        inputs.body.addLayout(grid)
        btn = QPushButton("Calcular diagrama")
        btn.setAccessibleName("Calcular diagrama de enlace")
        btn.clicked.connect(self.recompute)
        inputs.add(btn)
        root.addWidget(inputs)

        view = Panel("Diagrama")
        self.diagram_label = QLabel("Calcula una cadena para verla aquí.")
        self.diagram_label.setAccessibleName("Vista del diagrama de enlace")
        view.add(self.diagram_label)
        root.addWidget(view, 1)

        results = Panel("Resultados")
        self.result_label = QLabel("En espera")
        apply_status_style(self.result_label, UiState.IDLE)
        results.add(self.result_label)
        root.addWidget(results)

    def _blocks(self):
        from academic_core.domain.circuits.satcom.link_diagram import Block
        v = {k: Decimal(edit.text().strip()) for k, edit in self.fields.items()}
        return (
            Block("fuente", "source_eirp", "Fuente (PIRE)", {"eirp_dbw": v["eirp_dbw"]}),
            Block("fs", "free_space", "Espacio libre",
                  {"distance_km": v["distance_km"], "frequency_ghz": v["frequency_ghz"]}),
            Block("medio", "medium", "Medio", {"loss_db": v["medium_loss_db"]}),
            Block("rx", "rx_antenna", "Antena RX", {"gain_dbi": v["rx_gain_dbi"]}),
            Block("rxr", "receiver", "Receptor",
                  {"system_temperature_k": v["system_temperature_k"],
                   "bandwidth_mhz": v["bandwidth_mhz"], "threshold_cn_db": v["threshold_cn_db"]}),
        )

    def recompute(self) -> None:
        from academic_core.domain.circuits.satcom.link_diagram import evaluate, to_svg
        try:
            blocks = self._blocks()
            result = evaluate(blocks)
        except Exception as exc:  # entrada inválida: error visible, sin resultado
            self.last_result = None
            self.last_svg = ""
            self.diagram_label.setText("Sin diagrama: revisa los datos de la cadena.")
            self.result_label.setText(f"error: {exc}")
            apply_status_style(self.result_label, UiState.ERROR)
            return
        self.last_result = result
        self.last_svg = to_svg(blocks, result)
        from PySide6.QtSvg import QSvgRenderer
        from PySide6.QtGui import QPixmap
        renderer = QSvgRenderer(QByteArray(self.last_svg.encode("utf-8")))
        pixmap = QPixmap(720, 180)
        pixmap.fill(Qt.GlobalColor.transparent)
        from PySide6.QtGui import QPainter
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        self.diagram_label.setPixmap(pixmap)
        margin = result.margin_db
        self.result_label.setText(
            f"C/N = {result.cn_db:.2f} dB · margen = {margin:.2f} dB" if margin is not None
            else f"C/N = {result.cn_db:.2f} dB")
        apply_status_style(self.result_label, UiState.SUCCESS)

    def solve(self) -> None:  # alias usado por las pruebas de producto
        self.recompute()
