# SPDX-License-Identifier: MIT
"""Diálogo «Resolver / Teoría» de la página de Circuitos (2026-11-30).

Una sola ventana para lo que hace un estudiante con un ejercicio:

* **Resolver**: el circuito (netlist SPICE completa, o solo las conexiones si se pega el enunciado), el
  enunciado en texto (opcional) y lo que se pide (``V(b), I(R1), P(R1), Thevenin(a,b), H(in,out), x(C1, 1m)``…).
  El servicio elige el método y devuelve resultados, pasos y teoría.
* **Teoría**: una pregunta o un tema («por qué un buck reduce la tensión», «Thévenin»).

El diálogo no calcula nada: llama a ``CircuitsService`` y enseña el texto que devuelve.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from academic_core.ui.errors import show_ui_error

_AYUDA_PIDE = ("Lo que se pide, separado por comas: V(n), V(a,b), I(R1), P(R1), Thevenin(a,b), Norton(a,b), "
               "H(entrada,salida), Z(a,b), EDO(entrada,salida), Q (punto de trabajo), x(C1) o x(C1, 1m) "
               "(transitorio), fc(entrada,salida) y Bode(entrada,salida) (respuesta en frecuencia), Av(entrada,salida)@f, Zin(a,b)@f y Zout(a,b)@f, Superposicion(V(b)) o Superposicion(I(R1)); en alterna añade @frecuencia: V(b)@50Hz, I(R1)@1kHz, P(R1)@50Hz (fuentes «V1 a 0 AC 10 0»). "
               "Si pegas el enunciado, puedes dejarlo vacío: se lee del texto.")


class ResolverDialog(QDialog):
    def __init__(self, parent, servicio, netlist: str = "", tutor=None):
        super().__init__(parent)
        self.tutor = tutor
        self.setWindowTitle("Resolver ejercicio / Teoría")
        self.servicio = servicio
        lay = QVBoxLayout(self)

        lay.addWidget(QLabel("Enunciado (opcional): los valores con nombre y lo que se pide"))
        self.enunciado = QPlainTextEdit()
        self.enunciado.setPlaceholderText("V1 = 12 V, R1 = 2 kΩ, R2 = 4 kΩ. Calcula la potencia en R2.")
        self.enunciado.setMaximumHeight(90)
        lay.addWidget(self.enunciado)

        lay.addWidget(QLabel("Circuito: netlist SPICE, solo conexiones, o vacío si el enunciado describe la red "
                             "(en serie/paralelo, o «R1 entre A y B», «V1 entre A y masa»…)"))
        self.circuito = QPlainTextEdit(netlist)
        self.circuito.setPlaceholderText("V1 a 0 12\nR1 a b 2k\nR2 b 0 4k")
        lay.addWidget(self.circuito)

        fila = QHBoxLayout()
        fila.addWidget(QLabel("Se pide:"))
        self.pide = QLineEdit()
        self.pide.setPlaceholderText("V(b), I(R1), Thevenin(b,0)")
        self.pide.setToolTip(_AYUDA_PIDE)
        fila.addWidget(self.pide)
        fila.addWidget(QLabel("Antes de t = 0:"))
        self.previo = QLineEdit()
        self.previo.setPlaceholderText("(transitorio) netlist previa, líneas separadas por ;")
        fila.addWidget(self.previo)
        self.btn_resolver = QPushButton("Resolver")
        self.btn_resolver.setDefault(True)
        fila.addWidget(self.btn_resolver)
        lay.addLayout(fila)

        fila2 = QHBoxLayout()
        fila2.addWidget(QLabel("Teoría:"))
        self.pregunta = QLineEdit()
        self.pregunta.setPlaceholderText("¿Por qué un buck reduce la tensión?")
        fila2.addWidget(self.pregunta)
        self.btn_teoria = QPushButton("Explicar")
        fila2.addWidget(self.btn_teoria)
        lay.addLayout(fila2)

        self.salida = QPlainTextEdit()
        self.salida.setReadOnly(True)
        lay.addWidget(self.salida, 2)

        self.btn_resolver.clicked.connect(self.resolver)
        self.btn_teoria.clicked.connect(self.explicar)
        self.pregunta.returnPressed.connect(self.explicar)
        self.resize(820, 680)

    def resolver(self) -> None:
        circuito = self.circuito.toPlainText().strip()
        if not circuito and not self.enunciado.toPlainText().strip():
            self.salida.setPlainText("Escribe el circuito (netlist o conexiones) o pega el enunciado.")
            return
        kw = {}
        if self.previo.text().strip():
            kw["previo"] = "\n".join(x.strip() for x in self.previo.text().split(";") if x.strip())
        try:
            texto = self.enunciado.toPlainText().strip()
            if texto and not self.pide.text().strip():
                r = self.servicio.resolver_enunciado(texto, circuito, **kw)
            else:
                r = self.servicio.resolver_ejercicio(circuito, self.pide.text(), **kw)
        except Exception as e:  # noqa: BLE001 — nunca una excepción cruda en la interfaz
            show_ui_error(self, e, "Resolver")
            return
        self.salida.setPlainText(r["texto"])

    def explicar(self) -> None:
        tema = self.pregunta.text().strip()
        if not tema:
            return
        try:
            if self.tutor is not None:
                self.salida.setPlainText(self.tutor.teoria(tema)["texto"])
            else:
                self.salida.setPlainText(self.servicio.teoria_texto(tema))
        except Exception as e:  # noqa: BLE001
            show_ui_error(self, e, "Teoría")
