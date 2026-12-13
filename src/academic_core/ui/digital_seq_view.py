# SPDX-License-Identifier: MIT
"""Pestaña «Secuencial» del laboratorio digital (DL-8, §8).

Vista pura sobre ``application.digital_seq``:

- **Editor de diagramas de estados** (:class:`DiagramaEstados`): herramientas Mover,
  Estado, Arco y Borrar; doble clic en un estado para nombre, salida Moore e inicial;
  el estado activo de la simulación se resalta con el color de acento del tema.
- **Tabla** editable (texto de ``seq.texto``) sincronizada con el diagrama en los dos
  sentidos, y el diagnóstico de buena forma (falla cerrado: un diagrama mal formado no se
  minimiza, sintetiza ni simula).
- **Minimización**, **Síntesis** (con «Abrir circuito en el editor» y «Muéstrame por
  qué»), **Simulación** (paso a paso sobre el diagrama y cronograma), **Equivalencia** y
  **Bloques** (contador asíncrono con cronograma, biestables y maestro-esclavo, FIFO,
  metaestabilidad) y **Contadores** (DL-14: diseño, división, rizado y registros;
  ``digital_contadores_view``).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontDatabase, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_seq as Q
from academic_core.domain.digital.seq.texto import a_texto, desde_texto
from academic_core.errors import AcademicCoreError, ValidationError
from academic_core.ui import textos_digital as TX
from academic_core.ui.regional import entrada, entrada_lista, entrada_pares
from academic_core.ui.theme import current_tokens

RADIO = 26


def _msg(exc: AcademicCoreError) -> str:
    """El mensaje del error sin su código; si el dominio lo dio con plantilla (``detalle``),
    en el idioma en uso y con los números de la región (DL-13)."""
    return TX.error(exc)


def _mono(w: QWidget) -> QWidget:
    w.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
    return w


def _texto(nombre: str, solo_lectura: bool = True) -> QPlainTextEdit:
    t = _mono(QPlainTextEdit())
    t.setReadOnly(solo_lectura)
    t.setAccessibleName(nombre)
    return t


# -- editor de diagramas ----------------------------------------------------------------------
class DiagramaEstados(QWidget):
    """Lienzo del diagrama de estados. Solo dibuja y edita ``self.diagrama`` (los datos y
    sus reglas son de ``application.digital_seq.Diagrama``)."""

    cambiado = Signal()
    aviso = Signal(str)
    HERRAMIENTAS = (("mover", "Mover"), ("estado", "Estado"), ("arco", "Arco"), ("borrar", "Borrar"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.diagrama = Q.Diagrama()
        self.herramienta = "mover"
        self.activo: str | None = None
        self.arco_resaltado: tuple | None = None
        self._origen: str | None = None
        self._arrastre: str | None = None
        self.setMinimumSize(360, 300)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(TX.t("seq.diagrama_estados"))

    # geometría
    def estado_en(self, p: QPointF) -> str | None:
        for e, v in reversed(list(self.diagrama.estados.items())):
            if math.hypot(p.x() - v["x"], p.y() - v["y"]) <= RADIO:
                return e
        return None

    def _centro(self, e: str) -> QPointF:
        v = self.diagrama.estados[e]
        return QPointF(v["x"], v["y"])

    def _grupos(self) -> dict:
        g: dict = {}
        for k, a in enumerate(self.diagrama.arcos):
            g.setdefault((a["origen"], a["destino"]), []).append(k)
        return g

    def _etiqueta(self, idx: list[int]) -> str:
        partes = []
        for k in idx:
            a = self.diagrama.arcos[k]
            c = a["condicion"] or "—"
            partes.append(f"{c}/{a['salida']}" if self.diagrama.tipo == "mealy" else c)
        return ", ".join(partes)

    def _geometria_arco(self, o: str, d: str):
        """(camino, punto de la etiqueta, punta, dirección de la punta)."""
        if o == d:
            c = self._centro(o)
            p0 = c + QPointF(-RADIO * 0.6, -RADIO * 0.8)
            p1 = c + QPointF(RADIO * 0.6, -RADIO * 0.8)
            path = QPainterPath(p0)
            path.cubicTo(c + QPointF(-RADIO * 1.6, -RADIO * 3), c + QPointF(RADIO * 1.6, -RADIO * 3), p1)
            return path, c + QPointF(0, -RADIO * 2.5), p1, QPointF(0.4, 1)
        a, b = self._centro(o), self._centro(d)
        dx, dy = b.x() - a.x(), b.y() - a.y()
        n = math.hypot(dx, dy) or 1.0
        ux, uy = dx / n, dy / n
        doble = any(x["origen"] == d and x["destino"] == o for x in self.diagrama.arcos)
        off = 18.0 if doble else 0.0
        nx, ny = -uy * off, ux * off
        p0 = QPointF(a.x() + ux * RADIO + nx * 0.5, a.y() + uy * RADIO + ny * 0.5)
        p1 = QPointF(b.x() - ux * RADIO + nx * 0.5, b.y() - uy * RADIO + ny * 0.5)
        ctrl = QPointF((a.x() + b.x()) / 2 + nx, (a.y() + b.y()) / 2 + ny)
        path = QPainterPath(p0)
        path.quadTo(ctrl, p1)
        mid = path.pointAtPercent(0.5)
        return path, mid + QPointF(nx * 0.4, ny * 0.4), p1, QPointF(p1.x() - ctrl.x(), p1.y() - ctrl.y())

    def paintEvent(self, _e) -> None:
        tk = current_tokens()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(tk.card))
        ink = QColor(tk.ink)
        acento = QColor(tk.accent)
        for (o, d), idx in self._grupos().items():
            if o not in self.diagrama.estados or d not in self.diagrama.estados:
                continue
            path, lab, punta, dirv = self._geometria_arco(o, d)
            res = self.arco_resaltado == (o, d)
            p.setPen(QPen(acento if res else ink, 2.2 if res else 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            n = math.hypot(dirv.x(), dirv.y()) or 1.0
            ux, uy = dirv.x() / n, dirv.y() / n
            flecha = QPainterPath(punta)
            flecha.lineTo(punta.x() - 9 * ux - 4 * uy, punta.y() - 9 * uy + 4 * ux)
            flecha.lineTo(punta.x() - 9 * ux + 4 * uy, punta.y() - 9 * uy - 4 * ux)
            flecha.closeSubpath()
            p.setBrush(acento if res else ink)
            p.drawPath(flecha)
            p.setPen(QPen(ink, 1))
            txt = self._etiqueta(idx)
            ancho = p.fontMetrics().horizontalAdvance(txt) + 6
            r = QRectF(lab.x() - ancho / 2, lab.y() - 9, ancho, 18)
            p.fillRect(r, QColor(tk.card))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, txt)
        for e, v in self.diagrama.estados.items():
            c = QPointF(v["x"], v["y"])
            act = e == self.activo
            p.setPen(QPen(acento if act else ink, 3 if act else 1.4))
            p.setBrush(QColor(tk.accent_soft) if act else QColor(tk.field))
            p.drawEllipse(c, RADIO, RADIO)
            if e == self.diagrama.inicial:
                p.drawEllipse(c, RADIO - 4, RADIO - 4)
                p.setPen(QPen(ink, 1.4))
                p.drawLine(c + QPointF(-RADIO - 22, 0), c + QPointF(-RADIO, 0))
            p.setPen(QPen(ink, 1))
            txt = e if self.diagrama.tipo == "mealy" else f"{e}\n{v.get('salida', '')}"
            p.drawText(QRectF(c.x() - RADIO, c.y() - RADIO, 2 * RADIO, 2 * RADIO),
                       Qt.AlignmentFlag.AlignCenter, txt)
        if self._origen:
            p.setPen(QPen(acento, 2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(self._centro(self._origen), RADIO + 5, RADIO + 5)
        p.end()

    # ratón
    def mousePressEvent(self, ev) -> None:
        pos = ev.position()
        e = self.estado_en(pos)
        try:
            if self.herramienta == "estado" and e is None:
                self.diagrama.nuevo_estado(int(pos.x()), int(pos.y()))
                self.cambiado.emit()
            elif self.herramienta == "arco" and e is not None:
                if self._origen is None:
                    self._origen = e
                    self.aviso.emit(TX.t("seq.origen_ahora_destino", e=e))
                else:
                    self.pedir_arco(self._origen, e)
                    self._origen = None
            elif self.herramienta == "borrar":
                if e is not None:
                    self.diagrama.borrar_estado(e)
                    self.cambiado.emit()
                else:
                    self._borrar_arco_cerca(pos)
            elif self.herramienta == "mover" and e is not None:
                self._arrastre = e
        except AcademicCoreError as exc:
            self.aviso.emit(_msg(exc))
        self.update()

    def mouseMoveEvent(self, ev) -> None:
        if self._arrastre and self._arrastre in self.diagrama.estados:
            pos = ev.position()
            self.diagrama.estados[self._arrastre].update(
                x=int(max(RADIO, min(self.width() - RADIO, pos.x()))),
                y=int(max(RADIO, min(self.height() - RADIO, pos.y()))))
            self.update()

    def mouseReleaseEvent(self, _ev) -> None:
        if self._arrastre:
            self._arrastre = None
            self.cambiado.emit()

    def mouseDoubleClickEvent(self, ev) -> None:
        e = self.estado_en(ev.position())
        if e is not None:
            self.editar_estado(e)

    def _borrar_arco_cerca(self, pos: QPointF) -> None:
        mejor, dist = None, 14.0
        for (o, d), idx in self._grupos().items():
            if o in self.diagrama.estados and d in self.diagrama.estados:
                _path, lab, _, _ = self._geometria_arco(o, d)
                dd = math.hypot(lab.x() - pos.x(), lab.y() - pos.y())
                if dd < dist:
                    mejor, dist = idx, dd
        if mejor:
            self.diagrama.arcos = [a for k, a in enumerate(self.diagrama.arcos) if k not in mejor]
            self.cambiado.emit()

    def pedir_arco(self, o: str, d: str) -> None:
        g = self.diagrama
        if g.entradas:
            cond, ok = QInputDialog.getText(self, TX.t("seq.arco"), TX.t("seq.condicion_sobre", o=o, d=d, v=' '.join(g.entradas)),
                                            text="-" * len(g.entradas))
            if not ok:
                return
        else:
            cond = ""
        sal = None
        if g.tipo == "mealy":
            sal, ok = QInputDialog.getText(self, TX.t("seq.arco"), TX.t("seq.salida", v=' '.join(g.salidas)),
                                           text="0" * len(g.salidas))
            if not ok:
                return
        g.nuevo_arco(o, d, cond, sal)
        self.cambiado.emit()

    def editar_estado(self, e: str) -> None:
        from academic_core.ui.dialogs import prompt_form
        v = self.diagrama.estados[e]
        campos = [("nombre", TX.t("seq.nombre"), e, "text")]
        if self.diagrama.tipo == "moore":
            campos.append(("salida", TX.t("seq.salida_2", v=' '.join(self.diagrama.salidas)),
                           v.get("salida", ""), "text"))
        campos.append(("inicial", TX.t("seq.estado_inicial"), [(TX.t("seq.no"), "no"), (TX.t("seq.si"), "si")]
                       if self.diagrama.inicial != e else [(TX.t("seq.si"), "si"), (TX.t("seq.no"), "no")], "combo"))
        got = prompt_form(self, TX.t("seq.estado_2", e=e), campos, primary=TX.t("desde_imagen.aplicar"))
        if not got:
            return
        try:
            nuevo = str(got["nombre"]).strip()
            self.diagrama.renombrar(e, nuevo)
            if "salida" in got:
                self.diagrama.estados[nuevo]["salida"] = str(got["salida"]).replace(" ", "")
            if got["inicial"] == "si":
                self.diagrama.inicial = nuevo
        except AcademicCoreError as exc:
            self.aviso.emit(_msg(exc))
        self.cambiado.emit()
        self.update()


# -- cronograma ----------------------------------------------------------------------------------
class Cronograma(QWidget):
    """Señales por ciclo (``poner_ciclos``) o por instantes (``poner_tiempos``): 0/1 como
    escalones; un texto (el estado) como cajas con el nombre."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ciclos: list = []
        self.tiempos: list = []
        self.fin = 1
        self.setMinimumHeight(140)
        self.setAccessibleName(TX.t("seq.cronograma"))

    def poner_ciclos(self, senales: list) -> None:
        self.ciclos, self.tiempos = list(senales), []
        self.setMinimumHeight(28 * len(self.ciclos) + 20)
        self.update()

    def poner_tiempos(self, senales: list, fin) -> None:
        self.tiempos, self.ciclos = list(senales), []
        self.fin = fin or 1
        self.setMinimumHeight(28 * len(self.tiempos) + 20)
        self.update()

    def paintEvent(self, _e) -> None:
        tk = current_tokens()
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tk.card))
        ink = QColor(tk.ink)
        p.setPen(QPen(ink, 1.2))
        x0, w = 70.0, max(10.0, self.width() - 80.0)
        filas = self.ciclos or self.tiempos
        for k, (nombre, vals) in enumerate(filas):
            y = 12 + 28 * k
            p.drawText(QRectF(2, y, x0 - 6, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                       str(nombre))
            if self.ciclos:
                n = max(1, len(vals))
                dx = w / n
                for i, v in enumerate(vals):
                    xa, xb = x0 + i * dx, x0 + (i + 1) * dx
                    if isinstance(v, str):
                        p.drawRect(QRectF(xa, y + 2, dx, 16))
                        p.drawText(QRectF(xa, y + 2, dx, 16), Qt.AlignmentFlag.AlignCenter, v)
                    else:
                        yy = y + (2 if v else 18)
                        p.drawLine(QPointF(xa, yy), QPointF(xb, yy))
                        if i and not isinstance(vals[i - 1], str) and vals[i - 1] != v:
                            p.drawLine(QPointF(xa, y + 2), QPointF(xa, y + 18))
            else:
                esc = w / float(self.fin)
                v, t_prev = 0, 0.0
                for t, nv in vals:
                    xt = x0 + float(t) * esc
                    yy = y + (2 if v else 18)
                    p.drawLine(QPointF(x0 + t_prev * esc, yy), QPointF(xt, yy))
                    if nv != v:
                        p.drawLine(QPointF(xt, y + 2), QPointF(xt, y + 18))
                    v, t_prev = nv, float(t)
                yy = y + (2 if v else 18)
                p.drawLine(QPointF(x0 + t_prev * esc, yy), QPointF(x0 + w, yy))
        p.end()


# -- vista ---------------------------------------------------------------------------------------
class DigitalSeqView(QWidget):
    abrir_en_editor = Signal(object)        # DigitalDesign

    def __init__(self, parent=None, diseno=None):
        super().__init__(parent)
        self._diseno = diseno                # callable → DigitalDesign del lienzo (o None)
        self._sint: Q.SintesisVista | None = None
        self._sim: Q.SimulacionVista | None = None
        raiz = QVBoxLayout(self)
        barra = QHBoxLayout()
        self.plantilla = QComboBox()
        self.plantilla.setAccessibleName(TX.t("seq.plantilla_fsm"))
        for nombre in Q.plantillas():
            self.plantilla.addItem(TX.tr(nombre), nombre)
        b_pl = QPushButton(TX.t("seq.cargar_plantilla"))
        b_pl.clicked.connect(self.cargar_plantilla)
        self.tipo = QComboBox()
        self.tipo.addItem(TX.t("seq.moore"), "moore")
        self.tipo.addItem(TX.t("seq.mealy"), "mealy")
        self.tipo.setAccessibleName(TX.t("seq.tipo_maquina"))
        self.ent = QLineEdit("X")
        self.ent.setAccessibleName(TX.t("seq.entradas"))
        self.sal = QLineEdit("Y")
        self.sal.setAccessibleName(TX.t("seq.salidas"))
        b_nueva = QPushButton(TX.t("seq.nueva_maquina"))
        b_nueva.clicked.connect(self.nueva)
        b_guardar = QPushButton(TX.t("seq.guardar"))
        b_guardar.clicked.connect(self._guardar)
        b_abrir = QPushButton(TX.t("seq.abrir"))
        b_abrir.clicked.connect(self._abrir)
        for w in (QLabel(TX.t("seq.plantilla")), self.plantilla, b_pl, QLabel(TX.t("seq.tipo")), self.tipo,
                  QLabel(TX.t("seq.entradas_2")), self.ent, QLabel(TX.t("seq.salidas_2")), self.sal, b_nueva,
                  b_guardar, b_abrir):
            barra.addWidget(w)
        barra.addStretch(1)
        raiz.addLayout(barra)
        herr = QHBoxLayout()
        self.diagrama = DiagramaEstados()
        self.botones_herr = {}
        for clave, nombre in DiagramaEstados.HERRAMIENTAS:
            b = QPushButton(TX.tr(nombre))
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, c=clave: self.set_herramienta(c))
            herr.addWidget(b)
            self.botones_herr[clave] = b
        self.botones_herr["mover"].setChecked(True)
        self.estado_lbl = QLabel("")
        self.estado_lbl.setWordWrap(True)
        herr.addWidget(self.estado_lbl, 1)
        raiz.addLayout(herr)
        split = QSplitter()
        split.addWidget(self.diagrama)
        self.tabs = QTabWidget()
        split.addWidget(self.tabs)
        split.setSizes([520, 640])
        raiz.addWidget(split, 1)
        self.diagrama.cambiado.connect(self._diagrama_cambiado)
        self.diagrama.aviso.connect(self.estado_lbl.setText)
        self._tab_tabla()
        self._tab_minimizacion()
        self._tab_sintesis()
        self._tab_simulacion()
        self._tab_equivalencia()
        self._tab_bloques()
        self._tab_contadores()
        self.cargar_plantilla()

    # -- pestañas --------------------------------------------------------------------------
    def _tab_tabla(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        self.tabla = _texto(TX.t("seq.tabla_estados_editable"), solo_lectura=False)
        fila = QHBoxLayout()
        b1 = QPushButton(TX.t("seq.diagrama_tabla"))
        b1.clicked.connect(self.diagrama_a_tabla)
        b2 = QPushButton(TX.t("seq.tabla_diagrama"))
        b2.clicked.connect(self.tabla_a_diagrama)
        fila.addWidget(b1)
        fila.addWidget(b2)
        fila.addStretch(1)
        self.diag = QLabel("")
        self.diag.setWordWrap(True)
        self.diag.setAccessibleName(TX.t("seq.diagnostico_diagrama"))
        v.addLayout(fila)
        v.addWidget(self.tabla, 1)
        v.addWidget(self.diag)
        self.tabs.addTab(w, TX.t("seq.tabla"))

    def _tab_minimizacion(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        fila = QHBoxLayout()
        b = QPushButton(TX.t("seq.minimizar"))
        b.clicked.connect(self.minimizar)
        self.b_reducida = QPushButton(TX.t("seq.usar_reducida"))
        self.b_reducida.setEnabled(False)
        self.b_reducida.clicked.connect(self._usar_reducida)
        fila.addWidget(b)
        fila.addWidget(self.b_reducida)
        fila.addStretch(1)
        self.min_txt = _texto(TX.t("seq.minimizacion_paso_paso"))
        v.addLayout(fila)
        v.addWidget(self.min_txt, 1)
        self.tabs.addTab(w, TX.t("seq.minimizacion"))
        self._reducida = ""

    def _tab_sintesis(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.cod = QComboBox()
        self.cod.setEditable(True)
        self.cod.addItems(["binario", "gray", "one-hot"])
        self.cod.setToolTip(TX.t("seq.mano_s_s"))
        self.cod.setAccessibleName(TX.t("seq.asignacion_estados"))
        self.cod.lineEdit().setAccessibleName(TX.t("seq.asignacion_estados_texto"))
        self.bies = QComboBox()
        self.bies.addItems(["D", "T", "JK", "SR"])
        self.bies.setAccessibleName(TX.t("seq.biestable"))
        self.no_usados = QComboBox()
        self.no_usados.addItem(TX.t("seq.indiferentes"), "indiferente")
        self.no_usados.addItem(TX.t("seq.van_estado_inicial_recuperacion"), "inicial")
        self.no_usados.setAccessibleName(TX.t("seq.codigos_no_usados"))
        self.min_antes = QCheckBox(TX.t("seq.minimizar_antes"))
        f.addRow(TX.t("seq.asignacion"), self.cod)
        f.addRow(TX.t("seq.biestable"), self.bies)
        f.addRow(TX.t("seq.codigos_no_usados"), self.no_usados)
        f.addRow("", self.min_antes)
        fila = QHBoxLayout()
        b = QPushButton(TX.t("seq.sintetizar"))
        b.clicked.connect(self.sintetizar)
        self.b_editor = QPushButton(TX.t("seq.abrir_circuito_editor"))
        self.b_editor.setEnabled(False)
        self.b_editor.clicked.connect(self._abrir_editor)
        b_pq = QPushButton(TX.t("seq.muestrame"))
        b_pq.clicked.connect(self.por_que)
        for x in (b, self.b_editor, b_pq):
            fila.addWidget(x)
        fila.addStretch(1)
        self.sint_txt = _texto(TX.t("seq.sintesis"))
        v.addLayout(f)
        v.addLayout(fila)
        v.addWidget(self.sint_txt, 1)
        self.tabs.addTab(w, TX.t("seq.sintesis"))

    def _tab_simulacion(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        fila = QHBoxLayout()
        self.secuencia = QLineEdit("1 0 1 1 0 1 1")
        self.secuencia.setAccessibleName(TX.t("seq.secuencia_entradas"))
        self.secuencia.setToolTip(TX.t("seq.combinaciones_separadas_espacios_p"))
        b = QPushButton(TX.t("seq.simular"))
        b.clicked.connect(self.simular)
        self.b_ant = QPushButton(TX.t("seq.paso"))
        self.b_ant.clicked.connect(lambda: self.ir_a_paso(self._paso - 1))
        self.b_sig = QPushButton(TX.t("seq.paso_2"))
        self.b_sig.clicked.connect(lambda: self.ir_a_paso(self._paso + 1))
        for x in (QLabel(TX.t("seq.entradas_2")), self.secuencia, b, self.b_ant, self.b_sig):
            fila.addWidget(x)
        self.paso_lbl = QLabel("")
        fila.addWidget(self.paso_lbl, 1)
        self.sim_txt = _texto(TX.t("seq.simulacion_fsm"))
        self.crono = Cronograma()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.crono)
        v.addLayout(fila)
        v.addWidget(self.sim_txt, 1)
        v.addWidget(sc, 1)
        self.tabs.addTab(w, TX.t("seq.simulacion"))
        self._paso = 0

    def _tab_equivalencia(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(QLabel(TX.t("seq.otra_tabla_pestana_tabla")))
        self.tabla_b = _texto(TX.t("seq.tabla_b"), solo_lectura=False)
        fila = QHBoxLayout()
        b = QPushButton(TX.t("seq.comparar"))
        b.clicked.connect(self.comparar)
        b2 = QPushButton(TX.t("seq.copiar"))
        b2.clicked.connect(lambda: self.tabla_b.setPlainText(self.tabla.toPlainText()))
        fila.addWidget(b)
        fila.addWidget(b2)
        fila.addStretch(1)
        self.eq_txt = _texto(TX.t("seq.resultado_equivalencia"))
        v.addWidget(self.tabla_b, 1)
        v.addLayout(fila)
        v.addWidget(self.eq_txt, 1)
        self.tabs.addTab(w, TX.t("seq.equivalencia"))

    def _tab_bloques(self) -> None:
        w = QWidget()
        v = QVBoxLayout(w)
        f = QFormLayout()
        self.cnt_n = QSpinBox()
        self.cnt_n.setRange(1, 8)
        self.cnt_n.setValue(4)
        self.cnt_sentido = QComboBox()
        self.cnt_sentido.addItem(TX.t("seq.ascendente"), "asc")
        self.cnt_sentido.addItem(TX.t("seq.descendente"), "desc")
        self.cnt_mod = QSpinBox()
        self.cnt_mod.setRange(0, 255)
        self.cnt_mod.setSpecialValueText(TX.t("seq.sin_modulo"))
        self.cnt_tpd = QLineEdit("1")
        self.cnt_pulsos = QSpinBox()
        self.cnt_pulsos.setRange(1, 64)
        self.cnt_pulsos.setValue(16)
        b_cnt = QPushButton(TX.t("seq.contador_asincrono"))
        b_cnt.clicked.connect(self.contador)
        f.addRow(TX.t("seq.bits"), self.cnt_n)
        f.addRow(TX.t("seq.sentido"), self.cnt_sentido)
        f.addRow(TX.t("seq.modulo_puesta_cero_asincrona"), self.cnt_mod)
        f.addRow(TX.t("seq.tpd_cada_biestable"), self.cnt_tpd)
        self.cnt_periodo = QLineEdit("20")
        self.cnt_ancho = QLineEdit("")
        self.cnt_ancho.setPlaceholderText(TX.t("seq.vacio_no_comprobar"))
        f.addRow(TX.t("seq.periodo_clk"), self.cnt_periodo)
        f.addRow(TX.t("seq.pulsos_reloj"), self.cnt_pulsos)
        f.addRow(TX.t("seq.ancho_minimo_pulso"), self.cnt_ancho)
        f.addRow("", b_cnt)
        self.ff_tipo = QComboBox()
        self.ff_tipo.addItems(["D", "T", "JK", "SR"])
        b_ff = QPushButton(TX.t("seq.tablas_biestable"))
        b_ff.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.tablas_biestable(self.ff_tipo.currentText())))
        f.addRow(TX.t("seq.biestable"), self.ff_tipo)
        f.addRow("", b_ff)
        self.ms_d = QLineEdit("0110101")
        self.ms_clk = QLineEdit("0101010")
        b_ms = QPushButton(TX.t("seq.maestro_esclavo_desde_puertas"))
        b_ms.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.maestro_esclavo(self.ms_d.text(), self.ms_clk.text())))
        f.addRow("D", self.ms_d)
        f.addRow("CLK", self.ms_clk)
        f.addRow("", b_ms)
        self.ms_retardos = QLineEdit("inv=3 g1=2")
        self.ms_retardos.setAccessibleName(TX.t("seq.retardos_maestro_esclavo"))
        b_ven = QPushButton(TX.t("seq.maestro_esclavo_setup_hold"))
        b_ven.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.ventana_maestro_esclavo(entrada_pares(self.ms_retardos.text()))))
        f.addRow(TX.t("seq.retardos_puerta_valor"), self.ms_retardos)
        f.addRow("", b_ven)
        self.jk_j = QLineEdit("0010000")
        self.jk_k = QLineEdit("0000000")
        self.jk_clk = QLineEdit("0111100")
        b_jk = QPushButton(TX.t("seq.jk_maestro_esclavo_desde"))
        b_jk.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.maestro_esclavo_jk(self.jk_j.text(), self.jk_k.text(), self.jk_clk.text())))
        f.addRow("J", self.jk_j)
        f.addRow("K", self.jk_k)
        f.addRow("CLK (JK)", self.jk_clk)
        f.addRow("", b_jk)
        self.fifo_ops = QLineEdit("push 1, push 2, pop push 3, pop, pop")
        self.fifo_prof = QSpinBox()
        self.fifo_prof.setRange(1, 64)
        self.fifo_prof.setValue(2)
        b_fifo = QPushButton(TX.t("seq.fifo"))
        b_fifo.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.fifo(self.fifo_prof.value(), 8, self.fifo_ops.text())))
        f.addRow(TX.t("seq.fifo_profundidad"), self.fifo_prof)
        f.addRow(TX.t("seq.fifo_operaciones"), self.fifo_ops)
        f.addRow("", b_fifo)
        self.mem_org = QLineEdit("4k × 8")
        self.mem_chip = QLineEdit("1k × 4")
        self.mem_lineas = QLineEdit("")
        self.mem_lineas.setPlaceholderText(TX.t("seq.vacio_sin_multiplexar"))
        b_mem = QPushButton(TX.t("seq.memoria_dimensionar_ampliar"))
        b_mem.clicked.connect(lambda: self._salida_bloque(
            lambda: Q.memoria(self.mem_org.text(), self.mem_chip.text(), self.mem_lineas.text())))
        f.addRow(TX.t("seq.memoria_palabras_ancho"), self.mem_org)
        f.addRow(TX.t("seq.chip_disponible"), self.mem_chip)
        f.addRow(TX.t("seq.patillas_direccion"), self.mem_lineas)
        f.addRow("", b_mem)
        self.meta = {k: QLineEdit(v) for k, v in (("etapas", "2"), ("f_clk", "100e6"), ("f_dato", "10e6"),
                                                  ("tpd", "1e-10"), ("t_setup", "5e-11"),
                                                  ("tau", "2e-11"), ("t_w", "1e-10"), ("obj", "10"))}
        nombres = {"etapas": TX.t("seq.etapas"), "f_clk": TX.t("seq.f_clk_hz"), "f_dato": TX.t("seq.f_dato_hz"),
                   "tpd": TX.t("seq.tpd_s"), "t_setup": TX.t("seq.t_setup_s"), "tau": "τ (s)", "t_w": "T_w (s)",
                   "obj": TX.t("seq.mtbf_objetivo_anos")}
        for k, e in self.meta.items():
            e.setAccessibleName(nombres[k])
            f.addRow(nombres[k], e)
        b_meta = QPushButton(TX.t("seq.metaestabilidad_mtbf"))
        b_meta.clicked.connect(self._metaestabilidad)
        f.addRow("", b_meta)
        self.sinc = {k: QLineEdit(v) for k, v in (("inicial", "0"), ("cambios", "9.9, 30.5"),
                                                  ("periodo", "10"), ("flancos", "5"),
                                                  ("etapas", "2"), ("ts", "0.5"), ("th", "0.2"))}
        nombres_s = {"inicial": TX.t("seq.sincronizador_dato_inicial"), "cambios": TX.t("seq.cambios_dato_t"),
                     "periodo": TX.t("seq.periodo_reloj"), "flancos": TX.t("seq.flancos"), "etapas": TX.t("seq.etapas"),
                     "ts": "t_setup", "th": "t_hold"}
        for k, e in self.sinc.items():
            e.setAccessibleName(nombres_s[k])
            f.addRow(nombres_s[k], e)
        b_sinc = QPushButton(TX.t("seq.sincronizador_salidas_posibles"))
        b_sinc.clicked.connect(lambda: self._salida_bloque(lambda: Q.sincronizador(
            self.sinc["inicial"].text(), entrada_lista(self.sinc["cambios"].text()), entrada(self.sinc["periodo"].text()),
            self.sinc["flancos"].text(), self.sinc["etapas"].text(),
            entrada(self.sinc["ts"].text()), entrada(self.sinc["th"].text()))))
        f.addRow("", b_sinc)
        self.sinc_c = {k: QLineEdit(v) for k, v in (("tcq", "1"), ("tau", "0.5"), ("t0", "1"),
                                                    ("ruido", ""))}
        self.sinc_c["ruido"].setPlaceholderText(TX.t("seq.vacio_sin_ruido_unidades"))
        nombres_c = {"tcq": TX.t("seq.continuo_tcq_etapa"), "tau": TX.t("seq.continuo"),
                     "t0": TX.t("seq.continuo_ventana_t"), "ruido": TX.t("seq.continuo_ruido")}
        for k, e in self.sinc_c.items():
            e.setAccessibleName(nombres_c[k])
            f.addRow(nombres_c[k], e)
        b_cont = QPushButton(TX.t("seq.sincronizador_resolucion_tiempo_continuo"))
        b_cont.clicked.connect(lambda: self._salida_bloque(lambda: Q.sincronizador_continuo(
            self.sinc["inicial"].text(), entrada_lista(self.sinc["cambios"].text()), entrada(self.sinc["periodo"].text()),
            self.sinc["flancos"].text(), entrada(self.sinc_c["tcq"].text()), entrada(self.sinc["ts"].text()),
            entrada(self.sinc_c["tau"].text()), entrada(self.sinc_c["t0"].text()), entrada(self.sinc_c["ruido"].text()))))
        f.addRow("", b_cont)
        self.temp_red = QPlainTextEdit(Q._EJEMPLO_TEMPORIZACION)
        self.temp_red.setAccessibleName(TX.t("seq.temporizacion_red"))
        self.temp_red.setFixedHeight(150)
        _mono(self.temp_red)
        self.temp_periodo = QLineEdit("")
        self.temp_periodo.setPlaceholderText(TX.t("seq.vacio_solo_periodo_minimo"))
        self.temp_periodo.setAccessibleName(TX.t("seq.temporizacion_periodo"))
        self.temp_tcd = QLineEdit("")
        self.temp_tcd.setPlaceholderText(TX.t("seq.vacio_no_nombre_componente"))
        self.temp_tcd.setAccessibleName(TX.t("seq.temporizacion_tcd_minimo"))
        b_temp = QPushButton(TX.t("seq.temporizacion_periodo_minimo_setup"))
        b_temp.clicked.connect(lambda: self._salida_bloque(lambda: Q.temporizacion(
            self.temp_red.toPlainText(), entrada(self.temp_periodo.text()), entrada(self.temp_tcd.text()))))
        b_fases = QPushButton(TX.t("seq.cargar_ejemplo_dos_fases"))
        b_fases.clicked.connect(lambda: self.temp_red.setPlainText(TX.mensaje(Q._EJEMPLO_DOS_FASES)))
        f.addRow(TX.t("seq.temporizacion_red"), self.temp_red)
        f.addRow(TX.t("seq.periodo"), self.temp_periodo)
        f.addRow(TX.t("seq.tcd_minimo"), self.temp_tcd)
        f.addRow("", b_temp)
        f.addRow("", b_fases)
        self.temp_lienzo = {k: QLineEdit(v) for k, v in (("periodo", "20"), ("ts", "1"),
                                                         ("th", "0"), ("fases", ""),
                                                         ("retardo", "1"), ("externas", ""),
                                                         ("incertidumbre", ""),
                                                         ("metaestabilidad", ""))}
        self.temp_lienzo["fases"].setPlaceholderText(TX.t("seq.reloj_subida_bajada_periodo"))
        self.temp_lienzo["externas"].setPlaceholderText(
            TX.t("seq.clk_min_max_clk"))
        nombres_l = {"periodo": TX.t("seq.lienzo_periodo"), "ts": TX.t("seq.lienzo_t_setup_biestables"),
                     "th": TX.t("seq.lienzo_t_hold_biestables"), "fases": TX.t("seq.lienzo_fases"),
                     "retardo": TX.t("seq.lienzo_retardo_sin_dato"),
                     "externas": TX.t("seq.lienzo_entradas_salidas_externas"),
                     "incertidumbre": TX.t("seq.lienzo_incertidumbre_reloj"),
                     "metaestabilidad": TX.t("seq.lienzo_metaestabilidad")}
        self.temp_lienzo["metaestabilidad"].setPlaceholderText(
            TX.t("seq.tau_t_intervalo_vacio"))
        self.temp_lienzo["incertidumbre"].setPlaceholderText(TX.t("seq.vacio_sin_desfase_entre"))
        for k, e in self.temp_lienzo.items():
            e.setAccessibleName(nombres_l[k])
            f.addRow(nombres_l[k], e)
        self.b_temp_lienzo = QPushButton(TX.t("seq.temporizacion_circuito_lienzo"))
        self.b_temp_lienzo.setEnabled(self._diseno is not None)
        self.b_temp_lienzo.clicked.connect(self._temporizacion_lienzo)
        f.addRow("", self.b_temp_lienzo)
        caja = QWidget()
        caja.setLayout(f)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(caja)
        self.bloq_txt = _texto(TX.t("seq.resultado_bloque"))
        self.bloq_crono = Cronograma()
        v.addWidget(sc, 1)
        v.addWidget(self.bloq_txt, 1)
        v.addWidget(self.bloq_crono)
        self.tabs.addTab(w, TX.t("seq.bloques"))

    # -- acciones ----------------------------------------------------------------------------
    def _tab_contadores(self) -> None:
        # importación aquí para evitar la importación circular
        from academic_core.ui.digital_contadores_view import ContadoresPanel

        self.contadores = ContadoresPanel()
        self.tabs.addTab(self.contadores, TX.t("seq.cnt.contadores"))

    def set_herramienta(self, clave: str) -> None:
        self.diagrama.herramienta = clave
        self.diagrama._origen = None
        for k, b in self.botones_herr.items():
            b.setChecked(k == clave)
        self.estado_lbl.setText({"mover": TX.t("seq.arrastra_estado_doble_clic"),
                                 "estado": TX.t("seq.clic_hueco_anadir_estado"),
                                 "arco": TX.t("seq.clic_origen_luego_destino"),
                                 "borrar": TX.t("seq.clic_estado_etiqueta_arco")}[clave])

    def _poner_fsm(self, m) -> None:
        self.diagrama.diagrama = Q.diagrama_de_fsm(m)
        self.tipo.setCurrentIndex(0 if m.tipo == "moore" else 1)
        self.ent.setText(" ".join(m.entradas))
        self.sal.setText(" ".join(m.salidas))
        self.tabla.setPlainText(a_texto(m))
        self.diagrama.activo = None
        self.diag.setText(TX.mensaje(Q.diagnostico_texto(
            Q.fsm_de_diagrama(self.diagrama.diagrama)[1], TX.textos_diagnostico_fsm())))
        self.diagrama.update()

    def cargar_plantilla(self) -> None:
        try:
            self._poner_fsm(Q.plantilla(self.plantilla.currentData()))
        except AcademicCoreError as exc:
            self.estado_lbl.setText(_msg(exc))

    def nueva(self) -> None:
        self.diagrama.diagrama = Q.Diagrama(self.tipo.currentData(), self.ent.text().split(),
                                            self.sal.text().split())
        self.diagrama.activo = None
        self.tabla.setPlainText("")
        self._diagrama_cambiado()

    def poner_diagrama(self, diagrama) -> None:
        """DL-12: abre en el editor de estados un diagrama (p. ej. guardado en un proyecto)."""
        self.diagrama.diagrama = diagrama
        self.diagrama.activo = None
        self._diagrama_cambiado()

    def _diagrama_cambiado(self) -> None:
        try:
            m, diag = Q.fsm_de_diagrama(self.diagrama.diagrama)
        except AcademicCoreError as exc:      # p. ej. «Nueva»: sin estados todavía
            self.diag.setText("✘ " + _msg(exc))
            self.tabla.setPlainText("")
            self.diagrama.update()
            return
        self.diag.setText(TX.mensaje(Q.diagnostico_texto(diag, TX.textos_diagnostico_fsm())))
        if m is not None:
            self.tabla.setPlainText(a_texto(m))
        self.diagrama.update()

    def diagrama_a_tabla(self) -> None:
        self._diagrama_cambiado()

    def tabla_a_diagrama(self) -> None:
        try:
            self._poner_fsm(desde_texto(self.tabla.toPlainText()))
        except AcademicCoreError as exc:
            self.diag.setText("✘ " + _msg(exc))

    def _tabla_ok(self) -> str | None:
        texto = self.tabla.toPlainText()
        try:
            desde_texto(texto)
        except AcademicCoreError as exc:
            self.diag.setText("✘ " + _msg(exc))
            self.tabs.setCurrentIndex(0)
            return None
        return texto

    def minimizar(self) -> None:
        t = self._tabla_ok()
        if t is None:
            return
        try:
            txt, self._reducida = Q.minimizacion(t)
        except AcademicCoreError as exc:
            txt, self._reducida = "✘ " + _msg(exc), ""
        self.min_txt.setPlainText(TX.mensaje(txt))
        self.b_reducida.setEnabled(bool(self._reducida))

    def _usar_reducida(self) -> None:
        if self._reducida:
            self._poner_fsm(desde_texto(self._reducida))

    def sintetizar(self) -> None:
        t = self._tabla_ok()
        if t is None:
            return
        try:
            self._sint = Q.sintesis(t, self.cod.currentText().strip(), self.bies.currentText(),
                                    self.no_usados.currentData(), self.min_antes.isChecked())
            self.sint_txt.setPlainText(TX.mensaje(self._sint.texto))
        except AcademicCoreError as exc:
            self._sint = None
            self.sint_txt.setPlainText("✘ " + _msg(exc))
        self.b_editor.setEnabled(bool(self._sint and self._sint.diseno))

    def _abrir_editor(self) -> None:
        if self._sint and self._sint.diseno is not None:
            self.abrir_en_editor.emit(self._sint.diseno)

    def por_que(self) -> None:
        t = self._tabla_ok()
        if t is None:
            return
        try:
            cod = self.cod.currentText().strip()
            if cod not in ("binario", "gray", "one-hot"):
                raise ValidationError("INVALID_INPUT: " + TX.t("seq.muestrame_codificaciones"))
            v = Q.por_que(t, cod, self.bies.currentText(), self.no_usados.currentData(),
                          self.min_antes.isChecked())
            self.sint_txt.setPlainText(TX.mensaje(v.texto))
        except AcademicCoreError as exc:
            self.sint_txt.setPlainText("✘ " + _msg(exc))

    def simular(self) -> None:
        t = self._tabla_ok()
        if t is None:
            return
        try:
            self._sim = Q.simulacion(t, self.secuencia.text())
        except AcademicCoreError as exc:
            self._sim = None
            self.sim_txt.setPlainText("✘ " + _msg(exc))
            return
        self.sim_txt.setPlainText(TX.mensaje(self._sim.texto))
        self.crono.poner_ciclos(self._sim.senales)
        self.ir_a_paso(0)

    def ir_a_paso(self, k: int) -> None:
        """Resalta en el diagrama el estado del ciclo ``k`` y el arco que se toma."""
        if not self._sim:
            return
        n = len(self._sim.pasos)
        self._paso = max(0, min(n, k))
        if self._paso < n:
            p = self._sim.pasos[self._paso]
            self.diagrama.activo = p.estado
            self.diagrama.arco_resaltado = (p.estado, p.siguiente)
            self.paso_lbl.setText(TX.t("seq.ciclo_salida", ciclo=p.ciclo, estado=p.estado, entrada=p.entrada, siguiente=p.siguiente, v=p.salida or '—'))
        else:
            self.diagrama.activo = self._sim.final
            self.diagrama.arco_resaltado = None
            self.paso_lbl.setText(TX.t("seq.final", final=self._sim.final))
        self.diagrama.update()

    def comparar(self) -> None:
        t = self._tabla_ok()
        if t is None:
            return
        try:
            self.eq_txt.setPlainText(TX.mensaje(Q.equivalencia(t, self.tabla_b.toPlainText())))
        except AcademicCoreError as exc:
            self.eq_txt.setPlainText("✘ " + _msg(exc))

    def _temporizacion_lienzo(self) -> None:
        if self._diseno is None:
            return
        c = self.temp_lienzo
        self._salida_bloque(lambda: Q.temporizacion_lienzo(
            self._diseno(), entrada(c["periodo"].text()), entrada(c["ts"].text()), entrada(c["th"].text()),
            entrada_pares(c["fases"].text()), entrada(c["retardo"].text()),
            entrada_pares(c["externas"].text()), entrada(c["incertidumbre"].text()),
            entrada_pares(c["metaestabilidad"].text())))

    def _salida_bloque(self, fn) -> None:
        try:
            self.bloq_txt.setPlainText(TX.mensaje(fn()))
        except AcademicCoreError as exc:
            self.bloq_txt.setPlainText("✘ " + _msg(exc))

    def contador(self) -> None:
        try:
            mod = self.cnt_mod.value() or None
            txt, senales = Q.contador_asincrono(self.cnt_n.value(), self.cnt_sentido.currentData(),
                                                mod, entrada(self.cnt_tpd.text().strip()),
                                                entrada(self.cnt_periodo.text().strip()),
                                                self.cnt_pulsos.value(),
                                                entrada(self.cnt_ancho.text().strip()) or None)
            self.bloq_txt.setPlainText(TX.mensaje(txt))
            from decimal import Decimal, InvalidOperation
            try:
                per = Decimal(entrada(self.cnt_periodo.text().strip()))
            except InvalidOperation:
                per = Decimal(20)
            self.bloq_crono.poner_tiempos(senales, per * self.cnt_pulsos.value() + per / 2)
        except AcademicCoreError as exc:
            self.bloq_txt.setPlainText("✘ " + _msg(exc))

    def _metaestabilidad(self) -> None:
        g = {k: e.text().strip() for k, e in self.meta.items()}

        def fn():
            try:
                etapas = int(g["etapas"])
            except ValueError:
                raise ValidationError("INVALID_INPUT: " + TX.t("seq.etapas_entero")) from None
            return Q.metaestabilidad(etapas, g["f_clk"], g["f_dato"], g["tpd"], g["t_setup"],
                                     g["tau"], g["t_w"], g["obj"])
        self._salida_bloque(fn)

    def _guardar(self) -> None:
        ruta, _ = QFileDialog.getSaveFileName(self, TX.t("seq.guardar_diagrama"), "fsm.json", TX.t("seq.fsm_json"))
        if ruta:
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write(self.diagrama.diagrama.a_json())

    def _abrir(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, TX.t("seq.abrir_diagrama"), "", TX.t("seq.fsm_json"))
        if not ruta:
            return
        try:
            with open(ruta, encoding="utf-8") as fh:
                self.diagrama.diagrama = Q.Diagrama.desde_json(fh.read())
        except (OSError, AcademicCoreError) as exc:
            self.estado_lbl.setText(_msg(exc) if isinstance(exc, AcademicCoreError) else str(exc))
            return
        self._diagrama_cambiado()
