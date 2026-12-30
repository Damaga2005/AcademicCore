# SPDX-License-Identifier: MIT
"""DL-11 §13.4: pestaña «Desde imagen» del laboratorio digital.

Flujo: **abrir, pegar o arrastrar** una imagen → elegir qué contiene (expresión o tabla de
verdad) → **Leer** (en un hilo aparte, con «Cancelar») → el **borrador** aparece con el
rótulo «Reconocido automáticamente — revisa», editable, y la lista de dudas y avisos en el
color de aviso del tema → (opcional) **comparar** con la expresión o la tabla del enunciado →
**confirmar** enviándolo a «Álgebra», a «Karnaugh y síntesis» o al editor. Nada se usa
hasta confirmar, y lo que se confirma es **lo que queda escrito** tras revisarlo.

Si la imagen la exportó esta app (PNG o SVG con el diseño incrustado, opción E), no hace
falta OCR: el circuito se recupera exacto y solo se ofrece «Al editor».

La lógica está en métodos sin diálogos (``cargar_datos``, ``leer``, ``confirmar_*``), que
son los que prueban las pruebas.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QColor, QFontDatabase, QGuiApplication, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_lectura_imagen as LI
from academic_core.application import digital_marca_imagen as M
from academic_core.application.digital_intercambio import tabla_a_diseno
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX
from academic_core.ui.theme import current_tokens
from academic_core.ui.workers import ServiceWorker

FILTRO = "Imágenes (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.svg);;Todos (*)"


def _msg(exc: Exception) -> str:
    """El mensaje sin el código del error (``INVALID_EXPR: …`` → ``…``)."""
    texto = getattr(exc, "message", None) or str(exc)
    cod, sep, resto = texto.partition(": ")
    return TX.error(exc, resto if sep and cod.replace("_", "").isalnum() and cod.isupper()
                    else texto)


def _filas_de(lec) -> list[list[str]]:
    """La tabla interpretada, en el orden en que estaba en la imagen (cabecera primero)."""
    t = lec.tabla
    filas = [list(t.variables) + list(t.outputs)]
    for i in lec.orden or range(1 << len(t.variables)):
        bits = format(i, f"0{len(t.variables)}b")
        vals = ["X" if i in t.dont_cares(s) else str(t.value(i, s)) for s in t.outputs]
        filas.append(list(bits) + vals)
    return filas


class Lienzo(QWidget):
    """La imagen, ajustada al hueco, con lo que se le superpone (§13.4 pasos 2 y 3):

    - modo ``"recorte"``: se arrastra un rectángulo;
    - modo ``"esquinas"``: se marcan cuatro puntos (las esquinas de la hoja);
    - ``elementos``: las cajas de lo leído; lo dudoso, en el color de aviso del tema.

    Todo se guarda en **píxeles de la imagen** (no de la pantalla)."""

    cambio = Signal()
    elemento_pulsado = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.imagen = QImage()
        self.modo: str | None = None
        self.recorte: tuple[int, int, int, int] | None = None
        self.esquinas: list[tuple[int, int]] = []
        self.elementos: tuple = ()
        self.seleccionado: int | None = None
        self.texto = TX.t("desde_imagen.sin_imagen_abrela_pegala")
        self._ini: tuple[int, int] | None = None
        self.setMinimumSize(320, 180)
        self.setMouseTracking(False)

    def poner_imagen(self, img: QImage, texto: str = "") -> None:
        self.imagen = img
        self.texto = texto or self.texto
        self.recorte, self.esquinas, self.elementos, self.seleccionado = None, [], (), None
        self.update()

    def poner_modo(self, modo: str | None) -> None:
        self.modo = modo
        self.recorte = None if modo != "recorte" else self.recorte
        self.esquinas = [] if modo != "esquinas" else self.esquinas
        self.setCursor(Qt.CursorShape.CrossCursor if modo else Qt.CursorShape.ArrowCursor)
        self.update()
        self.cambio.emit()

    # -- coordenadas ----------------------------------------------------------------------------
    def _escala(self) -> tuple[float, float, float]:
        iw, ih = self.imagen.width(), self.imagen.height()
        if iw <= 0 or ih <= 0:
            return 1.0, 0.0, 0.0
        e = min(self.width() / iw, self.height() / ih)
        return e, (self.width() - iw * e) / 2, (self.height() - ih * e) / 2

    def a_imagen(self, x: float, y: float) -> tuple[int, int]:
        e, ox, oy = self._escala()
        return (max(0, min(self.imagen.width(), round((x - ox) / e))),
                max(0, min(self.imagen.height(), round((y - oy) / e))))

    def a_pantalla(self, x: float, y: float) -> QPointF:
        e, ox, oy = self._escala()
        return QPointF(ox + x * e, oy + y * e)

    # -- ratón ----------------------------------------------------------------------------------
    def mousePressEvent(self, ev):
        if self.imagen.isNull():
            return
        p = self.a_imagen(ev.position().x(), ev.position().y())
        if self.modo is None:
            idx = self.indice_elemento_en(ev.position().x(), ev.position().y())
            if idx is not None:
                self.seleccionado = idx
                self.update()
                self.elemento_pulsado.emit(idx)
            return
        if self.modo == "recorte":
            self._ini = p
            self.recorte = (*p, *p)
        elif self.modo == "esquinas":
            self.esquinas = (self.esquinas if len(self.esquinas) < 4 else []) + [p]
        self.update()
        self.cambio.emit()

    def mouseMoveEvent(self, ev):
        if self.modo == "recorte" and self._ini is not None:
            p = self.a_imagen(ev.position().x(), ev.position().y())
            self.recorte = (*self._ini, *p)
            self.update()

    def mouseReleaseEvent(self, ev):
        if self.modo == "recorte" and self._ini is not None:
            self.mouseMoveEvent(ev)
            self._ini = None
            self.cambio.emit()

    # -- dibujo ---------------------------------------------------------------------------------
    def paintEvent(self, _ev):
        tk = current_tokens()
        p = QPainter(self)
        if self.imagen.isNull():
            p.setPen(QColor(tk.secondary))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                       self.texto)
            p.end()
            return
        e, ox, oy = self._escala()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(ox, oy, self.imagen.width() * e, self.imagen.height() * e),
                    self.imagen)
        for idx, el in enumerate(self.elementos):
            es_sel = idx == self.seleccionado
            color = QColor(tk.warning_ink if el.dudoso and not es_sel else tk.accent)
            p.setPen(QPen(color, 4 if es_sel else (3 if el.dudoso else 1)))
            if el.dudoso:
                relleno = QColor(tk.warning_bg)
                relleno.setAlpha(110)
                p.setBrush(relleno)
            else:
                p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self.a_pantalla(el.x0, el.y0), self.a_pantalla(el.x1, el.y1)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(tk.accent), 2, Qt.PenStyle.DashLine))
        if self.recorte is not None:
            x0, y0, x1, y1 = self.recorte
            p.drawRect(QRectF(self.a_pantalla(x0, y0), self.a_pantalla(x1, y1)).normalized())
        if self.esquinas:
            pts = [self.a_pantalla(x, y) for x, y in self.esquinas]
            for a, b in zip(pts, pts[1:] + (pts[:1] if len(pts) == 4 else [])):
                p.drawLine(a, b)
            p.setBrush(QColor(tk.accent))
            for q in pts:
                p.drawEllipse(q, 5, 5)
        p.end()

    def indice_elemento_en(self, x: float, y: float) -> int | None:
        """El índice del elemento bajo el punto de pantalla (para selección directa)."""
        ix, iy = self.a_imagen(x, y)
        for idx, el in enumerate(self.elementos):
            if el.x0 <= ix <= el.x1 and el.y0 <= iy <= el.y1:
                return idx
        return None

    def elemento_en(self, x: float, y: float):
        """El elemento bajo el punto de pantalla (para la ayuda emergente)."""
        idx = self.indice_elemento_en(x, y)
        return None if idx is None else self.elementos[idx]

    def event(self, ev):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QToolTip
        if ev.type() == QEvent.Type.ToolTip:
            el = self.elemento_en(ev.pos().x(), ev.pos().y())
            if el is not None:
                QToolTip.showText(ev.globalPos(), f"«{el.texto}» · {el.confianza} %"
                                  + (TX.t("desde_imagen.dudoso") if el.dudoso else ""), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(ev)


class DigitalDesdeImagenView(QWidget):
    #: expresión confirmada → pestaña «Álgebra»
    enviar_expr = Signal(str)
    #: función ``F(A,B) = Σm(…)`` confirmada → pestaña «Karnaugh y síntesis»
    enviar_karnaugh = Signal(str)
    #: circuito (de la marca o construido desde la tabla) → editor
    abrir_en_editor = Signal(object)
    #: FSM confirmada (texto seq/texto.py) → pestaña «Secuencial»
    enviar_fsm = Signal(str)
    #: cronograma confirmado (CSV) → pestaña «Comprobación»
    enviar_cronograma = Signal(str)
    #: el hilo ha terminado (para las pruebas y la accesibilidad)
    lectura_terminada = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._datos: bytes | None = None
        self._deshacer: list[bytes] = []   # imágenes anteriores a recortar o enderezar
        self._resultado = None   # BorradorExpresion | BorradorTabla | BorradorKarnaugh | DisenoIncrustado
        self._cancelacion: LI.Cancelacion | None = None
        self._worker: ServiceWorker | None = None
        self.setAcceptDrops(True)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        lay = QVBoxLayout(self)

        f1 = QHBoxLayout()
        self.btn_abrir = QPushButton(TX.t("desde_imagen.abrir_imagen"))
        self.btn_pegar = QPushButton(TX.t("desde_imagen.pegar"))
        self.btn_pegar.setToolTip(TX.t("desde_imagen.pega_imagen_portapapeles_tambien"))
        self.tipo = QComboBox()
        _etiquetas_tipo = {
            "esquema": TX.t("desde_imagen.esquema_puertas"),
            "diagrama_estados": TX.t("desde_imagen.diagrama_estados"),
            "cronograma": TX.t("desde_imagen.cronograma"),
        }
        for k, t in LI.TIPOS:
            self.tipo.addItem(_etiquetas_tipo[k] if k in _etiquetas_tipo else TX.tr(t), k)
        self.tipo.setAccessibleName(TX.t("desde_imagen.contiene_imagen"))
        self.btn_leer = QPushButton(TX.t("desde_imagen.leer"))
        self.btn_leer.setEnabled(False)
        self.btn_cancelar = QPushButton(TX.t("desde_imagen.cancelar"))
        self.btn_cancelar.setEnabled(False)
        self.progreso = QProgressBar()
        self.progreso.setRange(0, 100)          # porcentaje por fases (DL-13 corte 15)
        self._reloj_avance = QTimer(self)
        self._reloj_avance.setInterval(100)
        self._reloj_avance.timeout.connect(self._muestra_avance)
        self.progreso.setVisible(False)
        self.progreso.setAccessibleName(TX.t("desde_imagen.leyendo_imagen"))
        for w in (self.btn_abrir, self.btn_pegar, QLabel(TX.t("desde_imagen.contiene")), self.tipo, self.btn_leer,
                  self.btn_cancelar, self.progreso):
            f1.addWidget(w)
        f1.addStretch(1)
        lay.addLayout(f1)

        self.dependencias = QLabel("")
        self.dependencias.setWordWrap(True)
        self.dependencias.setAccessibleName(TX.t("desde_imagen.dependencias_faltan"))
        lay.addWidget(self.dependencias)

        cuerpo = QHBoxLayout()
        izq = QVBoxLayout()
        fp = QHBoxLayout()
        self.btn_recortar = QPushButton(TX.t("desde_imagen.recortar"))
        self.btn_recortar.setCheckable(True)
        self.btn_recortar.setToolTip(TX.t("desde_imagen.arrastra_sobre_imagen_zona"))
        self.btn_esquinas = QPushButton(TX.t("desde_imagen.esquinas"))
        self.btn_esquinas.setCheckable(True)
        self.btn_esquinas.setToolTip(TX.t("desde_imagen.marca_cuatro_esquinas_hoja"))
        self.btn_proponer = QPushButton(TX.t("desde_imagen.proponer_esquinas"))
        self.btn_proponer.setToolTip(TX.t("desde_imagen.busca_hoja_clara_sobre"))
        self.btn_aplicar = QPushButton(TX.t("desde_imagen.aplicar"))
        self.btn_enderezar = QPushButton(TX.t("desde_imagen.enderezar"))
        self.btn_enderezar.setToolTip(TX.t("desde_imagen.gira_imagen_lineas_texto"))
        self.btn_deshacer = QPushButton(TX.t("desde_imagen.deshacer"))
        for w in (self.btn_recortar, self.btn_esquinas, self.btn_proponer, self.btn_aplicar,
                  self.btn_enderezar, self.btn_deshacer):
            fp.addWidget(w)
        fp.addStretch(1)
        izq.addLayout(fp)
        self.imagen = Lienzo()
        self.imagen.setAccessibleName(TX.t("desde_imagen.imagen_lee"))
        izq.addWidget(self.imagen, 1)
        fe = QHBoxLayout()
        self.edit_elem = QLineEdit()
        self.edit_elem.setPlaceholderText(TX.t("desde_imagen.pulsa_caja_corregir"))
        self.edit_elem.setAccessibleName(TX.t("desde_imagen.correccion_elemento_superpuesto"))
        self.btn_corregir_elem = QPushButton(TX.t("desde_imagen.corregir_elemento"))
        self.btn_corregir_elem.setEnabled(False)
        fe.addWidget(self.edit_elem, 1)
        fe.addWidget(self.btn_corregir_elem)
        izq.addLayout(fe)
        cuerpo.addLayout(izq, 1)

        der = QVBoxLayout()
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName(TX.t("desde_imagen.estado_lectura"))
        der.addWidget(self.estado)
        self.pila = QStackedWidget()
        self.expr = QLineEdit()
        self.expr.setFont(mono)
        self.expr.setAccessibleName(TX.t("desde_imagen.expresion_leida_editable"))
        self.expr.setPlaceholderText(TX.t("desde_imagen.aqui_aparece_expresion_leida"))
        self.tabla = QTableWidget()
        self.tabla.setAccessibleName(TX.t("desde_imagen.tabla_leida_editable_primera"))
        self.diseno = QLabel("")
        self.diseno.setWordWrap(True)
        self.lista = QPlainTextEdit()
        self.lista.setFont(mono)
        self.lista.setAccessibleName(TX.t("desde_imagen.lista_puertas_editable"))
        self.lista.setPlaceholderText(TX.t("desde_imagen.aqui_aparece_lista_puertas"))
        for w in (self.expr, self.tabla, self.diseno, self.lista):
            self.pila.addWidget(w)
        der.addWidget(self.pila, 1)
        self.notas = QTextBrowser()
        self.notas.setAccessibleName(TX.t("desde_imagen.dudas_avisos_lectura"))
        self.notas.setMaximumHeight(140)
        der.addWidget(self.notas)

        f2 = QHBoxLayout()
        self.enunciado = QLineEdit()
        self.enunciado.setPlaceholderText(TX.t("desde_imagen.expresion_f_b_c"))
        self.enunciado.setAccessibleName(TX.t("desde_imagen.enunciado_comparar"))
        self.btn_comparar = QPushButton(TX.t("desde_imagen.comparar"))
        f2.addWidget(self.enunciado, 1)
        f2.addWidget(self.btn_comparar)
        der.addLayout(f2)
        self.comparacion = QLabel("")
        self.comparacion.setWordWrap(True)
        self.comparacion.setAccessibleName(TX.t("desde_imagen.resultado_comparacion"))
        der.addWidget(self.comparacion)

        f3 = QHBoxLayout()
        self.salida = QComboBox()
        self.salida.setAccessibleName(TX.t("desde_imagen.salida_tabla_envia"))
        self.btn_algebra = QPushButton(TX.t("desde_imagen.algebra"))
        self.btn_karnaugh = QPushButton(TX.t("desde_imagen.karnaugh"))
        self.btn_editor = QPushButton(TX.t("desde_imagen.editor"))
        self.btn_secuencial = QPushButton(TX.t("desde_imagen.secuencial"))
        self.btn_cronograma = QPushButton(TX.t("desde_imagen.comprobacion"))
        for w in (self.salida, self.btn_algebra, self.btn_karnaugh, self.btn_editor,
                  self.btn_secuencial, self.btn_cronograma):
            f3.addWidget(w)
        f3.addStretch(1)
        der.addLayout(f3)
        cuerpo.addLayout(der, 2)
        lay.addLayout(cuerpo, 1)

        self.btn_abrir.clicked.connect(self._abrir)
        self.btn_pegar.clicked.connect(self.pegar)
        self.btn_leer.clicked.connect(self.leer)
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.btn_comparar.clicked.connect(self.comparar)
        self.btn_algebra.clicked.connect(self.confirmar_algebra)
        self.btn_karnaugh.clicked.connect(self.confirmar_karnaugh)
        self.btn_editor.clicked.connect(self.confirmar_editor)
        self.btn_secuencial.clicked.connect(self.confirmar_secuencial)
        self.btn_cronograma.clicked.connect(self.confirmar_cronograma)
        self.imagen.elemento_pulsado.connect(self.seleccionar_elemento)
        self.btn_corregir_elem.clicked.connect(self._aplicar_correccion_elem)
        self.edit_elem.returnPressed.connect(self._aplicar_correccion_elem)
        self.btn_recortar.toggled.connect(lambda on: self._modo("recorte", on))
        self.btn_esquinas.toggled.connect(lambda on: self._modo("esquinas", on))
        self.btn_proponer.clicked.connect(self.proponer_esquinas)
        self.btn_aplicar.clicked.connect(self.aplicar)
        self.btn_enderezar.clicked.connect(self.enderezar)
        self.btn_deshacer.clicked.connect(self.deshacer)
        self.imagen.cambio.connect(self._actualiza_botones)
        self._actualiza_botones()
        self._dependencias()

    # -- dependencias ---------------------------------------------------------------------------
    def _dependencias(self) -> None:
        try:
            falta = LI.falta()
        except (OSError, AcademicCoreError) as exc:  # comprobar no debe tumbar la pestaña
            falta = [TX.t("desde_imagen.no_pudo_comprobar_vision", exc=TX.error(exc, str(exc)))]
        self._falta = falta
        if falta:
            if TX.idioma() == "en":
                shown = []
                for item in falta:
                    low = item.lower()
                    if "tesseract" in low:
                        shown.append("Tesseract OCR (install 'tesseract' with 'eng' or set ACADEMICCORE_TESSERACT)")
                    elif "opencv" in low or "cv2" in low:
                        shown.append("OpenCV (install opencv-python-headless)")
                    else:
                        shown.append(TX.error(item, item))
            else:
                shown = falta
            self.dependencias.setText(
                TX.t("desde_imagen.leer_imagenes_ocr_falta") + "; ".join(shown)
                + TX.t("desde_imagen.imagenes_exportadas_esta_app"))
        else:
            self.dependencias.setText("")

    # -- cargar la imagen -----------------------------------------------------------------------
    def cargar_datos(self, datos: bytes, nombre: str = "") -> None:
        if not datos:
            self.estado.setText(TX.t("desde_imagen.fichero_esta_vacio"))
            return
        if len(datos) > LI.MAX_IMAGEN:
            self.estado.setText(TX.t("desde_imagen.imagen_pasa_mib"))
            return
        self._deshacer = []
        self._mostrar(bytes(datos), nombre)
        self.estado.setText(TX.t("desde_imagen.imagen_cargada_elige_contiene", v=' (' + nombre + ')' if nombre else ''))

    def _mostrar(self, datos: bytes, nombre: str = "") -> None:
        self._datos = datos
        self._resultado = None
        self.btn_recortar.setChecked(False)
        self.btn_esquinas.setChecked(False)
        self.imagen.poner_imagen(QImage.fromData(datos),
                                 TX.t("desde_imagen.sin_vista_previa", v=' — ' + nombre if nombre else ''))
        self.notas.clear()
        self.comparacion.setText("")
        self._actualiza_botones()

    # -- preparar la imagen (§13.4 paso 2) --------------------------------------------------------
    def _modo(self, modo: str, on: bool) -> None:
        otro = self.btn_esquinas if modo == "recorte" else self.btn_recortar
        if on:
            otro.setChecked(False)
            self.imagen.poner_modo(modo)
        elif self.imagen.modo == modo:
            self.imagen.poner_modo(None)

    def seleccionar_recorte(self, x0: int, y0: int, x1: int, y1: int) -> None:
        """Lo mismo que arrastrar en modo «Recortar» (en píxeles de la imagen)."""
        self.btn_recortar.setChecked(True)
        self.imagen.recorte = (x0, y0, x1, y1)
        self.imagen.update()
        self._actualiza_botones()

    def poner_esquinas(self, esquinas) -> None:
        """Lo mismo que marcar las esquinas a mano (en píxeles de la imagen)."""
        self.btn_esquinas.setChecked(True)
        self.imagen.esquinas = [(int(x), int(y)) for x, y in esquinas]
        self.imagen.update()
        self._actualiza_botones()

    def _preparada(self, nueva: bytes, que: str) -> None:
        anterior = self._datos
        self._mostrar(nueva)
        if anterior is not None:
            self._deshacer.append(anterior)
        self.estado.setText(TX.t("desde_imagen.pulsa_leer_deshacer_volver", que=que))
        self._actualiza_botones()

    def _falla_preparar(self, exc: Exception) -> None:
        self.estado.setText(f"✘ {_msg(exc)}")

    def proponer_esquinas(self) -> list[tuple[int, int]] | None:
        if self._datos is None:
            return None
        try:
            pts = LI.proponer_esquinas(self._datos)
        except (AcademicCoreError, ValueError) as exc:
            self._falla_preparar(exc)
            return None
        if pts is None:
            self.estado.setText(TX.t("desde_imagen.no_ha_encontrado_hoja"))
            return None
        self.poner_esquinas(pts)
        self.estado.setText(TX.t("desde_imagen.esquinas_propuestas_revisalas_puedes"))
        return pts

    def aplicar(self) -> bool:
        """Aplica el recorte o las esquinas marcadas."""
        if self._datos is None:
            return False
        try:
            if self.imagen.modo == "recorte" and self.imagen.recorte is not None:
                nueva = LI.recortar(self._datos, self.imagen.recorte)
                que = TX.t("desde_imagen.recortada")
            elif self.imagen.modo == "esquinas" and len(self.imagen.esquinas) == 4:
                nueva = LI.corregir_perspectiva(self._datos, self.imagen.esquinas)
                que = TX.t("desde_imagen.perspectiva_corregida")
            else:
                self.estado.setText(TX.t("desde_imagen.arrastra_recorte_marca_cuatro"))
                return False
        except (AcademicCoreError, ValueError) as exc:
            self._falla_preparar(exc)
            return False
        self._preparada(nueva, que)
        return True

    def enderezar(self) -> float | None:
        if self._datos is None:
            return None
        try:
            nueva, grados = LI.enderezar(self._datos)
        except (AcademicCoreError, ValueError) as exc:
            self._falla_preparar(exc)
            return None
        if not grados:
            self.estado.setText(TX.t("desde_imagen.lineas_ya_estan_horizontales"))
            return 0.0
        self._preparada(nueva, TX.t("desde_imagen.enderezada_girada", grados=grados))
        return grados

    def deshacer(self) -> bool:
        if not self._deshacer:
            return False
        self._mostrar(self._deshacer.pop())
        self.estado.setText(TX.t("desde_imagen.deshecho"))
        return True

    def _abrir(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, TX.t("desde_imagen.abrir_imagen_2"), "", TX.tr(FILTRO))
        if ruta:
            self.cargar_fichero(Path(ruta))

    def cargar_fichero(self, ruta: Path) -> None:
        if ruta.stat().st_size > LI.MAX_IMAGEN:
            self.estado.setText(TX.t("desde_imagen.imagen_pasa_mib"))
            return
        self.cargar_datos(ruta.read_bytes(), ruta.name)

    def pegar(self) -> None:
        img = QGuiApplication.clipboard().image()
        if img.isNull():
            self.estado.setText(TX.t("desde_imagen.portapapeles_no_tiene_imagen"))
            return
        from PySide6.QtCore import QBuffer
        buf = QBuffer()
        buf.open(QBuffer.OpenModeFlag.WriteOnly)
        img.save(buf, "PNG")
        self.cargar_datos(bytes(buf.data()), "portapapeles")

    def dragEnterEvent(self, ev):
        md = ev.mimeData()
        if md.hasImage() or (md.hasUrls() and any(u.isLocalFile() for u in md.urls())):
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        md = ev.mimeData()
        locales = [u.toLocalFile() for u in md.urls() if u.isLocalFile()] if md.hasUrls() else []
        if locales:
            self.cargar_fichero(Path(locales[0]))
        elif md.hasImage():
            from PySide6.QtCore import QBuffer
            buf = QBuffer()
            buf.open(QBuffer.OpenModeFlag.WriteOnly)
            QImage(md.imageData()).save(buf, "PNG")
            self.cargar_datos(bytes(buf.data()), "arrastrada")

    # -- leer (en un hilo) ----------------------------------------------------------------------
    def leer(self) -> None:
        if self._datos is None or self._worker is not None:
            return
        self._cancelacion = LI.Cancelacion()
        self._worker = ServiceWorker(LI.leer_imagen, self._datos, self.tipo.currentData(),
                                     cancelacion=self._cancelacion)
        self._worker.signals.finished.connect(self._leido)
        self._worker.signals.failed.connect(self._fallo)
        self.estado.setText(TX.t("desde_imagen.leyendo_imagen_puede_cancelar"))
        self.progreso.setValue(0)
        self.progreso.setVisible(True)
        self._reloj_avance.start()
        self._actualiza_botones()
        QThreadPool.globalInstance().start(self._worker)

    def cancelar(self) -> None:
        if self._cancelacion is not None:
            self._cancelacion.cancelar()
            self.estado.setText(TX.t("desde_imagen.cancelando"))

    def _muestra_avance(self) -> None:
        if self._cancelacion is not None:
            self.progreso.setValue(self._cancelacion.avance)

    def _fin_hilo(self) -> None:
        self._reloj_avance.stop()
        self._worker = None
        self._cancelacion = None
        self.progreso.setVisible(False)
        self._actualiza_botones()
        self.lectura_terminada.emit()

    def _fallo(self, exc) -> None:
        self._resultado = None
        if isinstance(exc, LI.Cancelado):
            self.estado.setText(TX.t("desde_imagen.lectura_cancelada"))
        elif isinstance(exc, LI.VisionNoDisponible):
            self.estado.setText(f"✘ {TX.error(exc, str(exc))}")
        elif isinstance(exc, (AcademicCoreError, ValueError)):
            self.estado.setText(f"✘ {_msg(exc)}")
        else:
            self.estado.setText(TX.t("desde_imagen.error_inesperado_leer", exc=exc))
        self.notas.clear()
        self._fin_hilo()

    def _leido(self, r) -> None:
        self._resultado = r
        self.comparacion.setText("")
        self.btn_recortar.setChecked(False)
        self.btn_esquinas.setChecked(False)
        self.imagen.elementos = ()
        if isinstance(r, M.DisenoIncrustado):
            d = r.diseno
            self.pila.setCurrentWidget(self.diseno)
            self.diseno.setText(TX.t("desde_imagen.circuito_elementos_cables_recuperado", v=escape(d.name), v2=len(d.elements), v3=len(d.wires)))
            self.estado.setText(TX.t("desde_imagen.imagen_exportada_esta_app", v=r.formato.upper()))
            self.notas.clear()
        elif isinstance(r, LI.BorradorExpresion):
            lec = r.lectura
            self.pila.setCurrentWidget(self.expr)
            self.expr.setText(lec.texto)
            self._pon_estado(r.estado, lec.expr is not None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosos, lec.avisos, lec.cambios)
            self.imagen.elementos = r.elementos
        elif isinstance(r, LI.BorradorEsquema):
            lec = r.lectura
            self.pila.setCurrentWidget(self.lista)
            self.lista.setPlainText(r.texto)
            self._pon_estado(r.estado, lec.error is None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosas, lec.avisos, ())
            self.imagen.elementos = r.elementos
        elif isinstance(r, LI.BorradorDiagramaEstados):
            lec = r.lectura
            self.pila.setCurrentWidget(self.lista)
            self.lista.setPlainText(r.texto)
            self._pon_estado(r.estado, lec.error is None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosas, lec.avisos, ())
            self.imagen.elementos = r.elementos
        elif isinstance(r, LI.BorradorCronograma):
            lec = r.lectura
            self.pila.setCurrentWidget(self.lista)
            self.lista.setPlainText(r.texto)
            self._pon_estado(r.estado, lec.error is None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosas, lec.avisos, ())
            self.imagen.elementos = r.elementos
        elif isinstance(r, LI.BorradorKarnaugh):
            lec = r.lectura
            self.pila.setCurrentWidget(self.tabla)
            filas = (LI.rejilla_karnaugh(lec) if lec.tabla is not None
                     else [list(f) for f in r.celdas])
            self._pon_rejilla(filas)
            self._pon_estado(r.estado, lec.tabla is not None, lec.revisar)
            nota = (TX.t("desde_imagen.confirmarlo_mano_deja_esquina"))
            notas = () if lec.tabla is not None else (nota,)
            self._pon_notas(lec.error, lec.dudosos, lec.avisos + notas, lec.cambios)
            self.imagen.elementos = r.elementos
        else:
            lec = r.lectura
            self.pila.setCurrentWidget(self.tabla)
            filas = _filas_de(lec) if lec.tabla is not None else [list(f) for f in r.celdas]
            self._pon_rejilla(filas)
            self._pon_estado(r.estado, lec.tabla is not None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosos, (), lec.cambios)
            self.imagen.elementos = r.elementos
        self.imagen.update()
        self._fin_hilo()

    def _pon_rejilla(self, filas) -> None:
        n = max((len(f) for f in filas), default=0)
        self.tabla.clear()
        self.tabla.setRowCount(len(filas))
        self.tabla.setColumnCount(n)
        for i, f in enumerate(filas):
            for k in range(n):
                self.tabla.setItem(i, k, QTableWidgetItem(f[k] if k < len(f) else ""))

    def _pon_estado(self, rotulo: str, leida: bool, revisar: bool) -> None:
        if not leida:
            self.estado.setText(TX.t("desde_imagen.no_ha_podido_leer", v=escape(rotulo)))
        elif revisar:
            self.estado.setText(TX.t("desde_imagen.hay_dudas_ambar_revisalas", v=escape(rotulo)))
        else:
            self.estado.setText(TX.t("desde_imagen.sin_dudas_detectadas_aun", v=escape(rotulo)))

    def _pon_notas(self, error, dudosos, avisos, cambios) -> None:
        tk = current_tokens()
        ambar = f'style="background:{tk.warning_bg};color:{tk.warning_ink}"'
        rojo = f'style="color:{tk.error_ink}"'
        partes = []
        if error:
            partes.append(f"<p {rojo}>✘ {escape(TX.mensaje(error))}</p>")
        partes += [f"<p {ambar}>⚠ {escape(TX.mensaje(a))}</p>" for a in avisos]
        partes += [f"<p {ambar}>? {escape(TX.mensaje(d))}</p>" for d in dudosos]
        partes += [f"<p>↻ {escape(TX.mensaje(c))}</p>" for c in cambios]
        self.notas.setHtml("".join(partes))

    # -- comparar y confirmar -------------------------------------------------------------------
    def _celdas(self) -> list[list[str]]:
        filas = []
        for i in range(self.tabla.rowCount()):
            fila = []
            for k in range(self.tabla.columnCount()):
                it = self.tabla.item(i, k)
                t = (it.text() if it else "").strip()
                if t != "|":                       # separadores de una tabla de texto
                    fila.append(t)
            if any(fila):
                filas.append(fila)
        # una columna que solo tenía separadores deja las filas igual de largas
        return filas

    def _leido_confirmado(self):
        """Lo que queda escrito, como función: ``ExpresionConfirmada``, ``TruthTable`` o, de
        un esquema, ``LecturaEsquema`` (puertas y expresión de cada salida)."""
        if isinstance(self._resultado, LI.BorradorEsquema):
            return LI.confirmar_esquema(self.lista.toPlainText())
        if isinstance(self._resultado, LI.BorradorTabla):
            return LI.confirmar_tabla(self._celdas())
        if isinstance(self._resultado, LI.BorradorKarnaugh):
            return LI.confirmar_karnaugh(self._celdas())
        if isinstance(self._resultado, LI.BorradorExpresion) or self.expr.text().strip():
            return LI.confirmar_expresion(self.expr.text())
        raise ValueError(TX.t("desde_imagen.no_hay_nada_leido"))

    def _salida(self, t) -> str:
        s = self.salida.currentText()
        nombres = [n for n, _e in t.expresiones] if isinstance(t, LI.LecturaEsquema) else t.outputs
        return s if s in nombres else nombres[0]

    def _texto_de(self, leido) -> str:
        if isinstance(leido, LI.ExpresionConfirmada):
            return leido.texto
        if isinstance(leido, LI.LecturaEsquema):
            return LI.expresion_esquema(leido, self._salida(leido))
        return LI.texto_karnaugh(leido, self._salida(leido))

    def comparar(self):
        try:
            leido = self._leido_confirmado()
            texto = self.enunciado.text().strip()
            if not texto:
                raise ValueError(TX.t("desde_imagen.escribe_expresion_funcion_enunciado"))
            from academic_core.application.digital_lab import _funcion
            spec = _funcion(texto)
            enun = spec.expr if spec.expr is not None else spec.table()
            if isinstance(leido, LI.LecturaEsquema):
                LI.exigir_combinacional(leido)
                lado = dict(leido.expresiones)[self._salida(leido)]
            else:
                lado = leido.expr if isinstance(leido, LI.ExpresionConfirmada) else leido
            r = LI.comparar(lado, enun, self._salida(leido) if lado is leido else None)
        except (AcademicCoreError, ValueError) as exc:
            self.comparacion.setText(f"✘ {_msg(exc)}")
            return None
        if r.equivalentes:
            self.comparacion.setText(TX.t("desde_imagen.leido_misma_funcion_enunciado"))
        elif r.equivalentes is False:
            cx = ", ".join(f"{k}={v}" for k, v in sorted((r.contraejemplo or {}).items()))
            self.comparacion.setText(TX.t("desde_imagen.no_misma_funcion_difieren", v=cx or '—'))
        else:
            self.comparacion.setText(TX.t("desde_imagen.no_ha_podido_decidir", detalle=r.detalle))
        return r

    def confirmar_algebra(self) -> str | None:
        try:
            texto = self._texto_de(self._leido_confirmado())
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.enviar_expr.emit(texto)
        return texto

    def confirmar_karnaugh(self) -> str | None:
        try:
            texto = self._texto_de(self._leido_confirmado())
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.enviar_karnaugh.emit(texto)
        return texto

    def confirmar_editor(self):
        try:
            if isinstance(self._resultado, M.DisenoIncrustado):
                d = self._resultado.diseno
            else:
                leido = self._leido_confirmado()
                if isinstance(leido, LI.ExpresionConfirmada):
                    self.estado.setText(TX.t("desde_imagen.expresion_va_algebra_karnaugh"))
                    return None
                if isinstance(leido, LI.LecturaEsquema):
                    d = LI.esquema_a_diseno(leido)
                else:
                    d = tabla_a_diseno(leido).diseno
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.abrir_en_editor.emit(d)
        return d

    def seleccionar_elemento(self, indice: int) -> None:
        """Selecciona un elemento de la superposición para corregirlo directamente (§13.4 paso 4)."""
        if 0 <= indice < len(self.imagen.elementos):
            self.imagen.seleccionado = indice
            self.edit_elem.setText(self.imagen.elementos[indice].texto)
            self.btn_corregir_elem.setEnabled(True)
            self.imagen.update()

    def _aplicar_correccion_elem(self) -> None:
        if self.imagen.seleccionado is not None:
            self.corregir_elemento(self.imagen.seleccionado, self.edit_elem.text())

    def corregir_elemento(self, indice: int, nuevo_texto: str) -> bool:
        """Sustituye el texto de un elemento superpuesto, quita su marca dudosa y actualiza el borrador."""
        from dataclasses import replace
        if not (0 <= indice < len(self.imagen.elementos)):
            return False
        viejo = self.imagen.elementos[indice]
        nuevo = nuevo_texto.strip()
        if not nuevo:
            return False
        elems = list(self.imagen.elementos)
        elems[indice] = replace(viejo, texto=nuevo, confianza=100, dudoso=False)
        self.imagen.elementos = tuple(elems)
        self.imagen.seleccionado = indice
        self.imagen.update()
        # Reflejar el cambio en el borrador editable correspondiente
        if isinstance(self._resultado, LI.BorradorExpresion):
            txt = self.expr.text()
            if viejo.texto and viejo.texto in txt:
                self.expr.setText(txt.replace(viejo.texto, nuevo, 1))
        elif isinstance(self._resultado, (LI.BorradorEsquema, LI.BorradorDiagramaEstados, LI.BorradorCronograma)):
            txt = self.lista.toPlainText()
            if viejo.texto and viejo.texto in txt:
                self.lista.setPlainText(txt.replace(viejo.texto, nuevo, 1))
        elif isinstance(self._resultado, (LI.BorradorTabla, LI.BorradorKarnaugh)):
            for i in range(self.tabla.rowCount()):
                for k in range(self.tabla.columnCount()):
                    it = self.tabla.item(i, k)
                    if it is not None and it.text().strip() == viejo.texto:
                        it.setText(nuevo)
                        return True
        return True

    def confirmar_secuencial(self) -> str | None:
        try:
            texto = self.lista.toPlainText()
            LI.confirmar_diagrama_estados(texto)
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.enviar_fsm.emit(texto)
        return texto

    def confirmar_cronograma(self) -> str | None:
        try:
            lec = LI.confirmar_cronograma(self.lista.toPlainText())
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        csv_txt = lec.a_csv()
        self.enviar_cronograma.emit(csv_txt)
        return csv_txt

    def _actualiza_botones(self) -> None:
        ocupado = self._worker is not None
        r = self._resultado
        self.btn_leer.setEnabled(self._datos is not None and not ocupado)
        self.btn_cancelar.setEnabled(ocupado)
        for b in (self.btn_abrir, self.btn_pegar, self.tipo):
            b.setEnabled(not ocupado)
        hay_img = self._datos is not None and not ocupado
        for b in (self.btn_recortar, self.btn_esquinas, self.btn_proponer, self.btn_enderezar):
            b.setEnabled(hay_img)
        lienzo = self.imagen
        self.btn_aplicar.setEnabled(hay_img and (
            (lienzo.modo == "recorte" and lienzo.recorte is not None)
            or (lienzo.modo == "esquinas" and len(lienzo.esquinas) == 4)))
        self.btn_deshacer.setEnabled(bool(self._deshacer) and not ocupado)
        es_diseno = isinstance(r, M.DisenoIncrustado)
        es_fsm = isinstance(r, LI.BorradorDiagramaEstados)
        es_crono = isinstance(r, LI.BorradorCronograma)
        hay = r is not None and not ocupado
        comb = hay and not es_diseno and not es_fsm and not es_crono
        self.btn_algebra.setEnabled(comb)
        self.btn_karnaugh.setEnabled(comb)
        self.btn_comparar.setEnabled(comb)
        self.btn_editor.setEnabled(hay and not isinstance(r, LI.BorradorExpresion) and not es_fsm and not es_crono)
        self.btn_secuencial.setVisible(es_fsm)
        self.btn_secuencial.setEnabled(hay and es_fsm)
        self.btn_cronograma.setVisible(es_crono)
        self.btn_cronograma.setEnabled(hay and es_crono)
        self.btn_corregir_elem.setEnabled(
            not ocupado and lienzo.seleccionado is not None
            and 0 <= lienzo.seleccionado < len(lienzo.elementos)
        )
        self.salida.clear()
        if isinstance(r, (LI.BorradorTabla, LI.BorradorKarnaugh)) and r.lectura.tabla is not None:
            self.salida.addItems(list(r.lectura.tabla.outputs))
        elif isinstance(r, LI.BorradorEsquema):
            self.salida.addItems([t for t, _o in r.lectura.salidas])
        self.salida.setVisible(self.salida.count() > 1)


__all__ = ["DigitalDesdeImagenView", "Lienzo"]
