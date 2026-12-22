# SPDX-License-Identifier: MIT
"""Pestaña «Esquema»: el dibujo de lo que se acaba de calcular, exportable en vectorial."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QMarginsF, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import QImage, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from academic_core.domain.circuits.physics.esquemas import vistas
from academic_core.domain.circuits.physics.esquemas_lienzo import ALTO, ANCHO
from academic_core.errors import AcademicCoreError

_SIN = "Este resultado no tiene nada que dibujar."


class PanelEsquema(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.actual = None
        self.vistas = []
        self.selector = QComboBox()
        self.selector.setAccessibleName("Qué se dibuja")
        self.selector.currentIndexChanged.connect(self._elegir)
        self.dibujo = QSvgWidget()
        self.dibujo.setMinimumSize(ANCHO // 2, ALTO // 2)
        self.descripcion = QLabel(_SIN)
        self.descripcion.setWordWrap(True)
        self.descripcion.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        botones = QHBoxLayout()
        self.botones = []
        for formato in ("SVG", "PDF", "PNG"):
            boton = QPushButton(f"Exportar {formato}")
            boton.clicked.connect(lambda _=False, f=formato.lower(): self._pedir_ruta(f))
            botones.addWidget(boton)
            self.botones.append(boton)
        botones.addStretch(1)
        lay = QVBoxLayout(self)
        lay.addWidget(self.selector)
        lay.addWidget(self.dibujo, 1)
        lay.addWidget(self.descripcion)
        lay.addLayout(botones)
        self.mostrar(None)

    def mostrar(self, resultado) -> None:
        try:
            self.vistas = vistas(resultado) if resultado is not None else []
        except AcademicCoreError:
            self.vistas = []
        self.selector.blockSignals(True)
        self.selector.clear()
        self.selector.addItems([nombre for nombre, _ in self.vistas])
        self.selector.blockSignals(False)
        self.selector.setVisible(len(self.vistas) > 1)
        self._elegir(0)

    def _elegir(self, indice: int) -> None:
        self.actual = self.vistas[indice][1] if 0 <= indice < len(self.vistas) else None
        self.dibujo.setVisible(self.actual is not None)
        for boton in self.botones:
            boton.setEnabled(self.actual is not None)
        if self.actual is None:
            self.descripcion.setText(_SIN)
            self.dibujo.setAccessibleDescription(_SIN)
            return
        self.dibujo.load(QByteArray(self.actual.svg.encode("utf-8")))
        self.dibujo.renderer().setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.dibujo.setAccessibleName(self.actual.titulo)
        self.dibujo.setAccessibleDescription(self.actual.descripcion)
        self.descripcion.setText(self.actual.descripcion)

    def exportar(self, ruta: str, formato: str) -> bool:
        if self.actual is None:
            return False
        datos = self.actual.svg.encode("utf-8")
        if formato == "svg":
            with open(ruta, "wb") as fh:
                fh.write(datos)
            return True
        dibujante = QSvgRenderer(QByteArray(datos))
        ancho, alto = dibujante.defaultSize().width(), dibujante.defaultSize().height()
        if formato == "pdf":
            salida = QPdfWriter(ruta)
            salida.setPageSize(QPageSize(QSizeF(ancho, alto), QPageSize.Unit.Point))
            salida.setPageMargins(QMarginsF(0, 0, 0, 0))
        else:
            salida = QImage(QSize(ancho * 3, alto * 3), QImage.Format.Format_ARGB32)
            salida.fill(Qt.GlobalColor.white)
        pintor = QPainter(salida)
        dibujante.render(pintor, QRectF(0, 0, pintor.device().width(), pintor.device().height()))
        pintor.end()
        return salida.save(ruta) if formato == "png" else True

    def _pedir_ruta(self, formato: str) -> None:
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar esquema", f"esquema.{formato}",
                                              f"{formato.upper()} (*.{formato})")
        if ruta:
            try:
                hecho = self.exportar(ruta, formato)
            except OSError as exc:
                self.descripcion.setText(f"No se pudo exportar: {exc}")
                return
            self.descripcion.setText(f"Esquema exportado a {ruta}" if hecho else "No se pudo exportar")
