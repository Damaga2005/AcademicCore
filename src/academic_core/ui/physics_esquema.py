# SPDX-License-Identifier: MIT
"""Pestaña «Esquema»: el dibujo de lo que se acaba de calcular, exportable en vectorial."""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QMarginsF, QRectF, QSize, QSizeF, Qt
from PySide6.QtGui import QImage, QPageSize, QPainter, QPdfWriter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from academic_core.domain.circuits.physics import esquemas_calculo as calculo
from academic_core.domain.circuits.physics import esquemas_variacion as curvas
from academic_core.domain.circuits.physics.esquemas import vistas
from academic_core.domain.circuits.physics.simbolos_nombres import texto as simbolo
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
        self.combo_dato, self.combo_resultado = QComboBox(), QComboBox()
        self.combo_dato.setAccessibleName("Dato que varía")
        self.combo_resultado.setAccessibleName("Resultado que se dibuja")
        self.fila_curva = QWidget()
        fila = QHBoxLayout(self.fila_curva)
        fila.setContentsMargins(0, 0, 0, 0)
        for etiqueta, combo in (("Resultado", self.combo_resultado), ("frente a", self.combo_dato)):
            fila.addWidget(QLabel(etiqueta))
            fila.addWidget(combo, 1)
            combo.currentIndexChanged.connect(self._curva)
        self.fila_curva.setVisible(False)
        self._resultado = self._grafo = None
        self.combo_foco = QComboBox()
        self.combo_foco.setAccessibleName("Resultado que se sigue en el mapa")
        self.combo_foco.currentIndexChanged.connect(self._mapa)
        self.fila_mapa = QWidget()
        fila_mapa = QHBoxLayout(self.fila_mapa)
        fila_mapa.setContentsMargins(0, 0, 0, 0)
        fila_mapa.addWidget(QLabel("Seguir"))
        fila_mapa.addWidget(self.combo_foco, 1)
        self.fila_mapa.setVisible(False)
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
        lay.addWidget(self.fila_curva)
        lay.addWidget(self.fila_mapa)
        lay.addWidget(self.dibujo, 1)
        lay.addWidget(self.descripcion)
        lay.addLayout(botones)
        self.mostrar(None)

    def mostrar(self, resultado) -> None:
        self._resultado, self._grafo = resultado, None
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
        nombre, hacer = self.vistas[indice] if 0 <= indice < len(self.vistas) else ("", None)
        self.fila_curva.setVisible(nombre == "Cómo varía")
        self.fila_mapa.setVisible(nombre == "Mapa del cálculo")
        dibujo = None
        if nombre == "Mapa del cálculo":
            self._llenar_foco()
            self._mapa()
            return
        if hacer is not None:
            try:
                dibujo = hacer()
            except AcademicCoreError:
                dibujo = None
        if nombre == "Cómo varía":
            self._llenar_combos()
        self._pintar(dibujo)

    def _llenar_combos(self) -> None:
        pareja = curvas.pareja_por_defecto(self._resultado)
        for combo, claves, elegida in (
                (self.combo_dato, curvas.datos_variables(self._resultado), pareja[0] if pareja else None),
                (self.combo_resultado, curvas.resultados_variables(self._resultado), pareja[1] if pareja else None)):
            combo.blockSignals(True)
            combo.clear()
            for clave in claves:
                combo.addItem(simbolo(clave), clave)
            if elegida is not None:
                combo.setCurrentIndex(claves.index(elegida))
            combo.blockSignals(False)

    def _llenar_foco(self) -> None:
        if self._grafo is None:
            self._grafo = calculo.grafo(self._resultado)
        inicial = calculo.foco_inicial(self._grafo)
        self.combo_foco.blockSignals(True)
        self.combo_foco.clear()
        self.combo_foco.addItem("todos los resultados", None)
        for nodo, rotulo in calculo.destinos(self._grafo):
            self.combo_foco.addItem(rotulo, nodo)
            if nodo == inicial:
                self.combo_foco.setCurrentIndex(self.combo_foco.count() - 1)
        self.combo_foco.blockSignals(False)

    def _mapa(self, *_) -> None:
        if self._grafo is not None:
            self._pintar(calculo.mapa(self._resultado, self.combo_foco.currentData(), self._grafo))

    def _curva(self, *_) -> None:
        dato, nombre = self.combo_dato.currentData(), self.combo_resultado.currentData()
        if self._resultado is not None and dato and nombre:
            self._pintar(curvas.variacion(self._resultado, dato, nombre))

    def _pintar(self, dibujo) -> None:
        self.actual = dibujo
        self.dibujo.setVisible(dibujo is not None)
        for boton in self.botones:
            boton.setEnabled(dibujo is not None)
        if dibujo is None:
            self.descripcion.setText(_SIN)
            self.dibujo.setAccessibleDescription(_SIN)
            return
        self.dibujo.load(QByteArray(dibujo.svg.encode("utf-8")))
        self.dibujo.renderer().setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)
        self.dibujo.setAccessibleName(dibujo.titulo)
        self.dibujo.setAccessibleDescription(dibujo.descripcion)
        self.descripcion.setText(dibujo.descripcion)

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
