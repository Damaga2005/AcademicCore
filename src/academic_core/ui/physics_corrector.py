# SPDX-License-Identifier: MIT
"""Pestaña «Corregir desarrollo»: el alumno escribe su resolución y se corrige sobre su texto."""

from __future__ import annotations

import html
import json
from typing import Callable

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTextBrowser, QVBoxLayout, QWidget

from academic_core.domain.circuits.physics import correccion_escrita as corrector
from academic_core.domain.circuits.physics import correccion_guiada as guiada
from academic_core.errors import AcademicCoreError
from academic_core.ui import theme

#: token del tema de cada marca (claro y oscuro)
_TOKEN = {corrector.BIEN: "success_ink", corrector.MAL: "error_ink", corrector.ARRASTRE: "warning_ink",
          corrector.SIN_EVALUAR: "secondary",
          corrector.CUENTA: "secondary"}


def _linea_html(numero: int, linea: corrector.LineaCorregida) -> str:
    color = getattr(theme.live, _TOKEN[linea.marca])
    texto = linea.original
    if linea.tramo and linea.marca == corrector.MAL:
        i, j = linea.tramo
        texto = (f"{html.escape(texto[:i])}<span style='text-decoration: underline; color: {color}'>"
                 f"<b>{html.escape(texto[i:j])}</b></span>{html.escape(texto[j:])}")
    else:
        texto = html.escape(texto)
    return (f"<tr><td style='color: {color}'><b>{linea.marca}</b></td>"
            f"<td>{numero}.</td><td><tt>{texto}</tt></td><td>{html.escape(linea.comentario)}</td></tr>")


def informe_html(correccion: corrector.CorreccionEscrita) -> str:
    filas = "".join(_linea_html(n, li) for n, li in enumerate(correccion.lineas, 1))
    return (f"<table width='100%' cellspacing='0' cellpadding='4'>{filas}</table>"
            f"<p><b>Veredicto: {html.escape(correccion.veredicto)}.</b> {html.escape(correccion.resumen)}</p>")


_ESTADO = {guiada.BIEN: ("✓", "success_ink"), guiada.MAL: ("✗", "error_ink"),
           guiada.ARRASTRE: ("~", "warning_ink"), guiada.PENDIENTE: ("·", "secondary")}


def guia_html(guia: guiada.Guia, nivel: int) -> str:
    """Los pasos con su estado; los pendientes no enseñan ni fórmula ni número."""
    filas = []
    for p in guia.pasos:
        marca, token = _ESTADO[p.estado]
        donde = f"línea {p.linea}" if p.linea else ""
        filas.append(f"<tr><td style='color: {getattr(theme.live, token)}'><b>{marca}</b></td><td>{p.numero}.</td>"
                     f"<td>{html.escape(p.nombre)}</td><td>{p.estado}</td><td>{donde}</td></tr>")
    if guia.siguiente is not None:
        pie = (f"<p><b>Siguiente (paso {guia.siguiente.numero}):</b> "
               f"{html.escape(guia.siguiente.pista(nivel))}</p>")
        if guia.siguiente.comentario and nivel >= guiada.NIVELES_DE_PISTA:  # el comentario dice el resultado
            pie += f"<p>{html.escape(guia.siguiente.comentario)}</p>"
    else:
        pie = "<p><b>No queda ningún paso pendiente.</b></p>"
    return (f"<p>{guia.hechos} de {len(guia.pasos)} pasos bien.</p>"
            f"<table width='100%' cellspacing='0' cellpadding='4'>{''.join(filas)}</table>{pie}")


class PanelCorrector(QWidget):
    """``peticion`` devuelve (operación, texto JSON de datos) de lo que hay elegido arriba."""

    def __init__(self, peticion: Callable[[], tuple[str, str]], parent=None):
        super().__init__(parent)
        self._peticion = peticion
        ayuda = QLabel("Escribe tu resolución, una igualdad por línea: «QH = n R TH ln 2 = 3458 J». "
                       "Se corrigen fórmulas y números, no frases.")
        ayuda.setWordWrap(True)
        self.editor = QPlainTextEdit()
        self.editor.setAccessibleName("Tu resolución, una igualdad por línea")
        self.informe = QTextBrowser()
        self.informe.setAccessibleName("Corrección de tu resolución")
        self.boton_plantilla = QPushButton("Crear plantilla")
        self.boton_corregir = QPushButton("Corregir")
        self.boton_guia = QPushButton("Paso a paso")
        self.boton_guia.setToolTip("Muestra el estado de cada paso y una pista del siguiente; "
                                   "pulsa otra vez para más detalle")
        self._pista: tuple[int, int] = (0, 0)  # (paso, nivel)
        botones = QHBoxLayout()
        botones.addWidget(self.boton_plantilla)
        botones.addWidget(self.boton_corregir)
        botones.addWidget(self.boton_guia)
        botones.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(ayuda)
        lay.addLayout(botones)
        lay.addWidget(self.editor, 1)
        lay.addWidget(self.informe, 2)
        self.boton_plantilla.clicked.connect(self.crear_plantilla)
        self.boton_corregir.clicked.connect(self.corregir)
        self.boton_guia.clicked.connect(self.paso_a_paso)

    def crear_plantilla(self) -> None:
        def hacer(op, datos):
            if self.editor.toPlainText().strip():  # no se pisa lo que ya ha escrito
                self.informe.setPlainText("Borra tu resolución para crear una plantilla nueva.")
                return
            plantilla = corrector.plantilla_texto(op, datos)
            if not plantilla:
                self.informe.setPlainText("Esta operación no tiene plantilla: escribe directamente lo que calculas.")
            self.editor.setPlainText(plantilla)

        self._intentar(hacer)

    def corregir(self) -> None:
        self._intentar(lambda op, datos: self.informe.setHtml(
            informe_html(corrector.corregir_texto(op, datos, self.editor.toPlainText()))))

    def paso_a_paso(self) -> None:
        def hacer(op, datos):
            guia = guiada.guiar(op, datos, self.editor.toPlainText())
            paso = guia.siguiente.numero if guia.siguiente else 0
            anterior, nivel = self._pista
            nivel = min(nivel + 1, guiada.NIVELES_DE_PISTA) if paso == anterior else 1
            self._pista = (paso, nivel)
            self.informe.setHtml(guia_html(guia, nivel))

        self._intentar(hacer)

    def _intentar(self, accion) -> None:
        self.informe.clear()
        try:
            operacion, texto = self._peticion()
            accion(operacion, json.loads(texto or "{}"))
        except (AcademicCoreError, ValueError, TypeError, KeyError) as exc:
            self.informe.setPlainText(str(exc))
