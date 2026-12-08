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

from PySide6.QtCore import Qt, QThreadPool, Signal
from PySide6.QtGui import QFontDatabase, QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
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
from academic_core.ui.theme import current_tokens
from academic_core.ui.workers import ServiceWorker

FILTRO = "Imágenes (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.svg);;Todos (*)"


def _msg(exc: Exception) -> str:
    """El mensaje sin el código del error (``INVALID_EXPR: …`` → ``…``)."""
    texto = getattr(exc, "message", None) or str(exc)
    cod, sep, resto = texto.partition(": ")
    return resto if sep and cod.replace("_", "").isalnum() and cod.isupper() else texto


def _filas_de(lec) -> list[list[str]]:
    """La tabla interpretada, en el orden en que estaba en la imagen (cabecera primero)."""
    t = lec.tabla
    filas = [list(t.variables) + list(t.outputs)]
    for i in lec.orden or range(1 << len(t.variables)):
        bits = format(i, f"0{len(t.variables)}b")
        vals = ["X" if i in t.dont_cares(s) else str(t.value(i, s)) for s in t.outputs]
        filas.append(list(bits) + vals)
    return filas


class DigitalDesdeImagenView(QWidget):
    #: expresión confirmada → pestaña «Álgebra»
    enviar_expr = Signal(str)
    #: función ``F(A,B) = Σm(…)`` confirmada → pestaña «Karnaugh y síntesis»
    enviar_karnaugh = Signal(str)
    #: circuito (de la marca o construido desde la tabla) → editor
    abrir_en_editor = Signal(object)
    #: el hilo ha terminado (para las pruebas y la accesibilidad)
    lectura_terminada = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._datos: bytes | None = None
        self._resultado = None            # BorradorExpresion | BorradorTabla | DisenoIncrustado
        self._cancelacion: LI.Cancelacion | None = None
        self._worker: ServiceWorker | None = None
        self.setAcceptDrops(True)
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        lay = QVBoxLayout(self)

        f1 = QHBoxLayout()
        self.btn_abrir = QPushButton("Abrir imagen…")
        self.btn_pegar = QPushButton("Pegar")
        self.btn_pegar.setToolTip("Pega una imagen del portapapeles (también se puede arrastrar)")
        self.tipo = QComboBox()
        for k, t in LI.TIPOS:
            self.tipo.addItem(t, k)
        self.tipo.setAccessibleName("Qué contiene la imagen")
        self.btn_leer = QPushButton("Leer")
        self.btn_leer.setEnabled(False)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setEnabled(False)
        self.progreso = QProgressBar()
        self.progreso.setRange(0, 0)
        self.progreso.setVisible(False)
        self.progreso.setAccessibleName("Leyendo la imagen")
        for w in (self.btn_abrir, self.btn_pegar, QLabel("Contiene:"), self.tipo, self.btn_leer,
                  self.btn_cancelar, self.progreso):
            f1.addWidget(w)
        f1.addStretch(1)
        lay.addLayout(f1)

        self.dependencias = QLabel("")
        self.dependencias.setWordWrap(True)
        self.dependencias.setAccessibleName("Dependencias que faltan")
        lay.addWidget(self.dependencias)

        cuerpo = QHBoxLayout()
        self.imagen = QLabel("Sin imagen. Ábrela, pégala o arrástrala aquí.")
        self.imagen.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.imagen.setMinimumSize(320, 180)
        self.imagen.setAccessibleName("Imagen que se lee")
        cuerpo.addWidget(self.imagen, 1)

        der = QVBoxLayout()
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName("Estado de la lectura")
        der.addWidget(self.estado)
        self.pila = QStackedWidget()
        self.expr = QLineEdit()
        self.expr.setFont(mono)
        self.expr.setAccessibleName("Expresión leída (editable)")
        self.expr.setPlaceholderText("Aquí aparece la expresión leída; corrígela si hace falta")
        self.tabla = QTableWidget()
        self.tabla.setAccessibleName("Tabla leída (editable; la primera fila es la cabecera)")
        self.diseno = QLabel("")
        self.diseno.setWordWrap(True)
        for w in (self.expr, self.tabla, self.diseno):
            self.pila.addWidget(w)
        der.addWidget(self.pila, 1)
        self.notas = QTextBrowser()
        self.notas.setAccessibleName("Dudas y avisos de la lectura")
        self.notas.setMaximumHeight(140)
        der.addWidget(self.notas)

        f2 = QHBoxLayout()
        self.enunciado = QLineEdit()
        self.enunciado.setPlaceholderText("Expresión o F(A,B,C) = Σm(…) del enunciado (opcional)")
        self.enunciado.setAccessibleName("Enunciado con el que comparar")
        self.btn_comparar = QPushButton("Comparar")
        f2.addWidget(self.enunciado, 1)
        f2.addWidget(self.btn_comparar)
        der.addLayout(f2)
        self.comparacion = QLabel("")
        self.comparacion.setWordWrap(True)
        self.comparacion.setAccessibleName("Resultado de la comparación")
        der.addWidget(self.comparacion)

        f3 = QHBoxLayout()
        self.salida = QComboBox()
        self.salida.setAccessibleName("Salida de la tabla que se envía")
        self.btn_algebra = QPushButton("Al Álgebra")
        self.btn_karnaugh = QPushButton("A Karnaugh")
        self.btn_editor = QPushButton("Al editor")
        for w in (self.salida, self.btn_algebra, self.btn_karnaugh, self.btn_editor):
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
        self._actualiza_botones()
        self._dependencias()

    # -- dependencias ---------------------------------------------------------------------------
    def _dependencias(self) -> None:
        try:
            falta = LI.falta()
        except (OSError, AcademicCoreError) as exc:  # comprobar no debe tumbar la pestaña
            falta = [f"no se pudo comprobar la visión local: {exc}"]
        self._falta = falta
        if falta:
            self.dependencias.setText(
                "⚠ Para leer imágenes con OCR falta: " + "; ".join(falta)
                + ". Las imágenes exportadas por esta app se leen igual (llevan el diseño).")
        else:
            self.dependencias.setText("")

    # -- cargar la imagen -----------------------------------------------------------------------
    def cargar_datos(self, datos: bytes, nombre: str = "") -> None:
        if not datos:
            self.estado.setText("✘ El fichero está vacío.")
            return
        if len(datos) > LI.MAX_IMAGEN:
            self.estado.setText("✘ La imagen pasa de 50 MiB.")
            return
        self._datos = bytes(datos)
        self._resultado = None
        img = QImage.fromData(self._datos)
        if img.isNull():
            self.imagen.setText(f"(sin vista previa){' — ' + nombre if nombre else ''}")
        else:
            self.imagen.setPixmap(QPixmap.fromImage(img).scaled(
                480, 360, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        self.estado.setText(f"Imagen cargada{' (' + nombre + ')' if nombre else ''}. "
                            "Elige qué contiene y pulsa «Leer».")
        self.notas.clear()
        self.comparacion.setText("")
        self._actualiza_botones()

    def _abrir(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Abrir imagen", "", FILTRO)
        if ruta:
            self.cargar_fichero(Path(ruta))

    def cargar_fichero(self, ruta: Path) -> None:
        if ruta.stat().st_size > LI.MAX_IMAGEN:
            self.estado.setText("✘ La imagen pasa de 50 MiB.")
            return
        self.cargar_datos(ruta.read_bytes(), ruta.name)

    def pegar(self) -> None:
        img = QGuiApplication.clipboard().image()
        if img.isNull():
            self.estado.setText("✘ El portapapeles no tiene una imagen.")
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
        self.estado.setText("Leyendo la imagen… (se puede cancelar)")
        self.progreso.setVisible(True)
        self._actualiza_botones()
        QThreadPool.globalInstance().start(self._worker)

    def cancelar(self) -> None:
        if self._cancelacion is not None:
            self._cancelacion.cancelar()
            self.estado.setText("Cancelando…")

    def _fin_hilo(self) -> None:
        self._worker = None
        self._cancelacion = None
        self.progreso.setVisible(False)
        self._actualiza_botones()
        self.lectura_terminada.emit()

    def _fallo(self, exc) -> None:
        self._resultado = None
        if isinstance(exc, LI.Cancelado):
            self.estado.setText("Lectura cancelada.")
        elif isinstance(exc, LI.VisionNoDisponible):
            self.estado.setText(f"✘ {exc}")
        elif isinstance(exc, (AcademicCoreError, ValueError)):
            self.estado.setText(f"✘ {_msg(exc)}")
        else:
            self.estado.setText(f"✘ Error inesperado al leer: {exc}")
        self.notas.clear()
        self._fin_hilo()

    def _leido(self, r) -> None:
        self._resultado = r
        self.comparacion.setText("")
        if isinstance(r, M.DisenoIncrustado):
            d = r.diseno
            self.pila.setCurrentWidget(self.diseno)
            self.diseno.setText(f"Circuito «{escape(d.name)}» con {len(d.elements)} elementos "
                                f"y {len(d.wires)} cables, recuperado exacto de la imagen.")
            self.estado.setText(f"✔ Imagen exportada por esta app ({r.formato.upper()}): lleva el "
                                "diseño dentro (huella comprobada). Pulsa «Al editor».")
            self.notas.clear()
        elif isinstance(r, LI.BorradorExpresion):
            lec = r.lectura
            self.pila.setCurrentWidget(self.expr)
            self.expr.setText(lec.texto)
            self._pon_estado(r.estado, lec.expr is not None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosos, lec.avisos, lec.cambios)
        else:
            lec = r.lectura
            self.pila.setCurrentWidget(self.tabla)
            filas = _filas_de(lec) if lec.tabla is not None else [list(f) for f in r.celdas]
            n = max((len(f) for f in filas), default=0)
            self.tabla.clear()
            self.tabla.setRowCount(len(filas))
            self.tabla.setColumnCount(n)
            for i, f in enumerate(filas):
                for k in range(n):
                    self.tabla.setItem(i, k, QTableWidgetItem(f[k] if k < len(f) else ""))
            self._pon_estado(r.estado, lec.tabla is not None, lec.revisar)
            self._pon_notas(lec.error, lec.dudosos, (), lec.cambios)
        self._fin_hilo()

    def _pon_estado(self, rotulo: str, leida: bool, revisar: bool) -> None:
        if not leida:
            self.estado.setText(f"<b>{escape(rotulo)}</b>: no se ha podido leer con seguridad. "
                                "Corrige el borrador a mano y confírmalo, o prueba otra imagen.")
        elif revisar:
            self.estado.setText(f"<b>{escape(rotulo)}</b>: hay dudas (en ámbar). Revísalas antes "
                                "de confirmar.")
        else:
            self.estado.setText(f"<b>{escape(rotulo)}</b>: sin dudas detectadas; aun así, "
                                "compruébalo con la imagen.")

    def _pon_notas(self, error, dudosos, avisos, cambios) -> None:
        tk = current_tokens()
        ambar = f'style="background:{tk.warning_bg};color:{tk.warning_ink}"'
        rojo = f'style="color:{tk.error_ink}"'
        partes = []
        if error:
            partes.append(f"<p {rojo}>✘ {escape(error)}</p>")
        partes += [f"<p {ambar}>⚠ {escape(a)}</p>" for a in avisos]
        partes += [f"<p {ambar}>? {escape(d)}</p>" for d in dudosos]
        partes += [f"<p>↻ {escape(c)}</p>" for c in cambios]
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
        """Lo que queda escrito, como función: ``ExpresionConfirmada`` o ``TruthTable``."""
        if isinstance(self._resultado, LI.BorradorTabla):
            return LI.confirmar_tabla(self._celdas())
        if isinstance(self._resultado, LI.BorradorExpresion) or self.expr.text().strip():
            return LI.confirmar_expresion(self.expr.text())
        raise ValueError("no hay nada leído que confirmar")

    def _salida(self, t) -> str:
        s = self.salida.currentText()
        return s if s in t.outputs else t.outputs[0]

    def comparar(self):
        try:
            leido = self._leido_confirmado()
            texto = self.enunciado.text().strip()
            if not texto:
                raise ValueError("escribe la expresión o la función del enunciado")
            from academic_core.application.digital_lab import _funcion
            spec = _funcion(texto)
            enun = spec.expr if spec.expr is not None else spec.table()
            lado = leido.expr if isinstance(leido, LI.ExpresionConfirmada) else leido
            r = LI.comparar(lado, enun, self._salida(leido) if lado is leido else None)
        except (AcademicCoreError, ValueError) as exc:
            self.comparacion.setText(f"✘ {_msg(exc)}")
            return None
        if r.equivalentes:
            self.comparacion.setText("✔ Lo leído es la misma función que la del enunciado.")
        elif r.equivalentes is False:
            cx = ", ".join(f"{k}={v}" for k, v in sorted((r.contraejemplo or {}).items()))
            self.comparacion.setText("✘ No es la misma función: difieren con "
                                     f"{cx or '—'}. Mira esa combinación en la imagen.")
        else:
            self.comparacion.setText(f"? No se ha podido decidir: {r.detalle}")
        return r

    def confirmar_algebra(self) -> str | None:
        try:
            leido = self._leido_confirmado()
            texto = (leido.texto if isinstance(leido, LI.ExpresionConfirmada)
                     else LI.texto_karnaugh(leido, self._salida(leido)))
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.enviar_expr.emit(texto)
        return texto

    def confirmar_karnaugh(self) -> str | None:
        try:
            leido = self._leido_confirmado()
            if isinstance(leido, LI.ExpresionConfirmada):
                texto = leido.texto
            else:
                texto = LI.texto_karnaugh(leido, self._salida(leido))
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
                    self.estado.setText("✘ Una expresión va al Álgebra o a Karnaugh (allí se "
                                        "sintetiza el circuito).")
                    return None
                d = tabla_a_diseno(leido).diseno
        except (AcademicCoreError, ValueError) as exc:
            self.estado.setText(f"✘ {_msg(exc)}")
            return None
        self.abrir_en_editor.emit(d)
        return d

    def _actualiza_botones(self) -> None:
        ocupado = self._worker is not None
        r = self._resultado
        self.btn_leer.setEnabled(self._datos is not None and not ocupado)
        self.btn_cancelar.setEnabled(ocupado)
        for b in (self.btn_abrir, self.btn_pegar, self.tipo):
            b.setEnabled(not ocupado)
        es_diseno = isinstance(r, M.DisenoIncrustado)
        hay = r is not None and not ocupado
        self.btn_algebra.setEnabled(hay and not es_diseno)
        self.btn_karnaugh.setEnabled(hay and not es_diseno)
        self.btn_comparar.setEnabled(hay and not es_diseno)
        self.btn_editor.setEnabled(hay and not isinstance(r, LI.BorradorExpresion))
        self.salida.clear()
        if isinstance(r, LI.BorradorTabla) and r.lectura.tabla is not None:
            self.salida.addItems(list(r.lectura.tabla.outputs))
        self.salida.setVisible(self.salida.count() > 1)


__all__ = ["DigitalDesdeImagenView"]
