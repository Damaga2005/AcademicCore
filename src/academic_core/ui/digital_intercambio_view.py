# SPDX-License-Identifier: MIT
"""Pestaña «Importar / Exportar» del laboratorio digital (DL-10).

Vista sobre ``application.digital_intercambio`` y ``digital_informe``:

- **Importar** BLIF, PLA de Espresso o tabla en CSV (pegado o desde un fichero): el BLIF se
  convierte en circuito; la PLA y el CSV, en su tabla y, con «Al editor», en un circuito de
  suma de productos. Los avisos de la conversión se muestran siempre.
- **Exportar** el circuito del editor: BLIF, PLA, CSV, esquema (SVG, PNG, PDF) e informe
  (Markdown, LaTeX, HTML, PDF). Los formatos de texto se ven antes de guardar. Guardar no
  sobrescribe sin confirmación (``escribe_fichero``).
- **Herramientas externas** (Espresso, ABC, Yosys): cuáles se han encontrado; son
  opcionales.

La lógica está en :meth:`importar` y :meth:`exportar` (sin diálogos), que es lo que prueban
las pruebas; los botones solo abren el diálogo de fichero.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_externos as externos
from academic_core.application import digital_intercambio as I
from academic_core.application.digital_informe import informe
from academic_core.errors import AcademicCoreError
from academic_core.ui import textos_digital as TX

IMPORTAR = (("blif", "BLIF"), ("pla", "PLA (Espresso)"), ("csv", "Tabla de verdad (CSV)"))
EXPORTAR = (("blif", "BLIF", ".blif"), ("pla", "PLA (Espresso)", ".pla"),
            ("csv", "Tabla de verdad (CSV)", ".csv"), ("svg", "Esquema SVG", ".svg"),
            ("png", "Esquema PNG", ".png"), ("pdf", "Esquema PDF", ".pdf"),
            ("md", "Informe Markdown", ".md"), ("tex", "Informe LaTeX", ".tex"),
            ("html", "Informe HTML", ".html"), ("informe_pdf", "Informe PDF", ".pdf"))
BINARIOS = ("png", "pdf", "informe_pdf")
MAX_FICHERO = 8_000_000


def _msg(exc: Exception) -> str:
    return TX.error(exc)


class DigitalIntercambioView(QWidget):
    #: un circuito importado que pasa al editor
    abrir_en_editor = Signal(object)

    def __init__(self, parent=None, diseno=None, estilo=None):
        super().__init__(parent)
        self._diseno = diseno            # callable → DigitalDesign del editor
        self._estilo = estilo or (lambda: "iec")   # callable → estilo de símbolos del editor
        self._tabla = None
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        lay = QVBoxLayout(self)

        lay.addWidget(QLabel(TX.t("intercambio.importar_2")))
        f1 = QHBoxLayout()
        self.fmt_in = QComboBox()
        for k, t in IMPORTAR:
            self.fmt_in.addItem(TX.tr(t), k)
        self.fmt_in.setAccessibleName(TX.t("intercambio.formato_importa"))
        self.btn_abrir = QPushButton(TX.t("intercambio.abrir_fichero"))
        self.btn_importar = QPushButton(TX.t("intercambio.importar"))
        self.btn_importar.setAccessibleName(TX.t("intercambio.importar_texto"))
        self.btn_al_editor = QPushButton(TX.t("intercambio.editor"))
        self.btn_al_editor.setEnabled(False)
        self.btn_al_editor.setToolTip(TX.t("intercambio.construye_circuito_tabla_importada"))
        self.reloj_global = QCheckBox(TX.t("intercambio.latches_sin_reloj_reloj"))
        self.reloj_global.setToolTip(
            TX.t("intercambio.blif_permite_latches_sin"))
        for w in (self.fmt_in, self.btn_abrir, self.btn_importar, self.btn_al_editor,
                  self.reloj_global):
            f1.addWidget(w)
        f1.addStretch(1)
        lay.addLayout(f1)
        self.entrada = QPlainTextEdit()
        self.entrada.setFont(mono)
        self.entrada.setPlaceholderText(TX.t("intercambio.pega_aqui_blif_pla"))
        self.entrada.setAccessibleName(TX.t("intercambio.texto_importa"))
        lay.addWidget(self.entrada, 1)
        self.estado_in = QLabel("")
        self.estado_in.setWordWrap(True)
        self.estado_in.setAccessibleName(TX.t("intercambio.resultado_importacion"))
        lay.addWidget(self.estado_in)

        lay.addWidget(QLabel(TX.t("intercambio.exportar_circuito_editor")))
        f2 = QHBoxLayout()
        self.fmt_out = QComboBox()
        for k, t, _ext in EXPORTAR:
            self.fmt_out.addItem(TX.tr(t), k)
        self.fmt_out.setAccessibleName(TX.t("intercambio.formato_exportacion"))
        self.btn_ver = QPushButton(TX.t("intercambio.vista_previa"))
        self.btn_guardar = QPushButton(TX.t("intercambio.guardar"))
        for w in (self.fmt_out, self.btn_ver, self.btn_guardar):
            f2.addWidget(w)
        f2.addStretch(1)
        lay.addLayout(f2)
        self.salida = QPlainTextEdit()
        self.salida.setReadOnly(True)
        self.salida.setFont(mono)
        self.salida.setAccessibleName(TX.t("intercambio.vista_previa_exportacion"))
        lay.addWidget(self.salida, 1)
        self.estado_out = QLabel("")
        self.estado_out.setWordWrap(True)
        self.estado_out.setAccessibleName(TX.t("intercambio.resultado_exportacion"))
        lay.addWidget(self.estado_out)

        self.externas = QLabel(self._texto_externas())
        self.externas.setWordWrap(True)
        self.externas.setAccessibleName(TX.t("intercambio.herramientas_externas_encontradas"))
        lay.addWidget(self.externas)

        self.btn_importar.clicked.connect(lambda: self.importar())
        self.btn_al_editor.clicked.connect(self.tabla_al_editor)
        self.btn_abrir.clicked.connect(self._abrir)
        self.btn_ver.clicked.connect(self.vista_previa)
        self.btn_guardar.clicked.connect(self._guardar)

    @staticmethod
    def _texto_externas() -> str:
        inv = externos.herramientas()
        si, no = TX.t("intercambio.si"), TX.t("intercambio.no")
        partes = [f"{k}: {si if v else no}" for k, v in inv.items()]
        return TX.t("intercambio.herramientas_externas", lista=", ".join(partes))

    # -- importar ------------------------------------------------------------------------
    def importar(self, texto: str | None = None, formato: str | None = None):
        """Importa ``texto`` (o el del cuadro) en ``formato`` (o el elegido). BLIF → circuito
        al editor; PLA/CSV → tabla (con «Al editor» para el circuito). Devuelve el resultado
        o ``None`` si hay error (el error se muestra)."""
        texto = self.entrada.toPlainText() if texto is None else texto
        formato = formato or self.fmt_in.currentData()
        self._tabla = None
        self.btn_al_editor.setEnabled(False)
        try:
            if formato == "blif":
                imp = I.blif_a_diseno(texto, reloj_global=self.reloj_global.isChecked())
                self.abrir_en_editor.emit(imp.diseno)
                self.estado_in.setText(self._resumen(imp, TX.t("intercambio.circuito_importado_editor")))
                return imp
            if formato == "pla":
                tabla, avisos = I.pla_a_tabla(texto)
            else:
                tabla, avisos = I.csv_a_tabla(texto), ()
        except AcademicCoreError as e:
            self.estado_in.setText(f"✘ {_msg(e)}")
            return None
        self._tabla = tabla
        self.btn_al_editor.setEnabled(True)
        self.estado_in.setText(TX.t("intercambio.tabla_entradas_salidas_importada", n=tabla.n, v=len(tabla.outputs)) + "".join(f"\n⚠ {TX.mensaje(a)}" for a in avisos))
        return tabla

    def tabla_al_editor(self):
        if self._tabla is None:
            return None
        try:
            imp = I.tabla_a_diseno(self._tabla)
        except AcademicCoreError as e:
            self.estado_in.setText(f"✘ {_msg(e)}")
            return None
        self.abrir_en_editor.emit(imp.diseno)
        self.estado_in.setText(self._resumen(imp, TX.t("intercambio.circuito_tabla_editor")))
        return imp

    @staticmethod
    def _resumen(imp, que) -> str:
        return TX.t("intercambio.elementos", que=que, v=len(imp.diseno.elements)) + "".join(
            f"\n⚠ {TX.mensaje(a)}" for a in imp.avisos)

    def _abrir(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, TX.t("ejercicios.abrir"), "",
                                              TX.t("intercambio.blif_pla_csv_blif"))
        if not ruta:
            return
        p = Path(ruta)
        if p.stat().st_size > MAX_FICHERO:
            self.estado_in.setText(TX.t("intercambio.fichero_demasiado_grande"))
            return
        try:
            texto = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            self.estado_in.setText(TX.t("intercambio.no_pudo_leer", e=e))
            return
        ext = p.suffix.lower().lstrip(".")
        if ext in ("blif", "pla", "csv"):
            self.fmt_in.setCurrentIndex(self.fmt_in.findData(ext))
        self.entrada.setPlainText(texto)
        self.importar()

    # -- exportar ------------------------------------------------------------------------
    def exportar(self, formato: str | None = None) -> str | bytes:
        """El circuito del editor en ``formato``; lanza el error si no se puede."""
        formato = formato or self.fmt_out.currentData()
        d = self._diseno()
        estilo = self._estilo()          # la imagen con los símbolos que se ven en el editor
        if formato == "blif":
            return I.diseno_a_blif(d)
        if formato in ("pla", "csv"):
            t = d.tabla_de_verdad()
            return I.tabla_a_pla(t) if formato == "pla" else I.tabla_a_csv(t)
        if formato == "svg":       # con el diseño incrustado (DL-11, opción E)
            from academic_core.application.digital_marca_imagen import incrustar_svg
            from academic_core.ui.digital_svg import esquema_svg
            return incrustar_svg(esquema_svg(d, estilo=estilo), d)
        if formato == "png":
            from academic_core.application.digital_marca_imagen import incrustar_png
            from academic_core.ui.digital_imagen import esquema_png
            return incrustar_png(esquema_png(d, estilo=estilo), d)
        if formato == "pdf":
            from academic_core.ui.digital_imagen import esquema_pdf
            return esquema_pdf(d, estilo=estilo)
        if formato in ("md", "tex"):
            return informe(d, formato, "esquema.svg" if formato == "md" else "esquema.pdf", TX.mensaje)
        if formato == "html":
            from academic_core.ui.digital_svg import esquema_svg
            return informe(d, "html", esquema_svg(d, estilo=estilo), TX.mensaje)
        if formato == "informe_pdf":
            from academic_core.ui.digital_informe_pdf import informe_pdf
            return informe_pdf(d)
        raise ValueError(TX.t("intercambio.formato_desconocido", formato=formato))

    def vista_previa(self) -> None:
        formato = self.fmt_out.currentData()
        try:
            datos = self.exportar(formato)
        except (AcademicCoreError, ValueError) as e:
            self.salida.setPlainText("")
            self.estado_out.setText(f"✘ {_msg(e)}")
            return
        if isinstance(datos, bytes):
            self.salida.setPlainText(TX.t("intercambio.bytes_sin_vista_previa", v=len(datos), v2=formato.upper()))
        else:
            self.salida.setPlainText(datos)
        self.estado_out.setText(TX.t("intercambio.listo_guardar"))

    def guardar_en(self, ruta, formato: str | None = None, sobrescribir: bool = False) -> Path:
        from academic_core.application.circuits_archivos import escribe_fichero
        return escribe_fichero(ruta, self.exportar(formato), sobrescribir=sobrescribir)

    def _guardar(self) -> None:
        formato = self.fmt_out.currentData()
        ext = next(e for k, _t, e in EXPORTAR if k == formato)
        ruta, _ = QFileDialog.getSaveFileName(self, TX.t("ejercicios.guardar"), f"circuito{ext}",
                                              TX.t("intercambio.todos", ext=ext))
        if not ruta:
            return
        try:
            self.guardar_en(ruta, formato)
        except FileExistsError:
            from academic_core.ui.dialogs import confirm
            if not confirm(self, TX.t("intercambio.fichero_ya_existe_sobrescribirlo"), title=TX.t("intercambio.sobrescribir"),
                           confirm_text=TX.t("intercambio.sobrescribir"), destructive=True):
                return
            try:
                self.guardar_en(ruta, formato, sobrescribir=True)
            except (AcademicCoreError, ValueError, OSError) as e:
                self.estado_out.setText(f"✘ {_msg(e)}")
                return
        except (AcademicCoreError, ValueError, OSError) as e:
            self.estado_out.setText(f"✘ {_msg(e)}")
            return
        self.estado_out.setText(TX.t("intercambio.guardado", ruta=ruta))


__all__ = ["DigitalIntercambioView"]
