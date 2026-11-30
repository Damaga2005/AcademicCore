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
    QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)
from PySide6.QtCore import Qt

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

        fila0 = QHBoxLayout()
        fila0.addWidget(QLabel("Circuito: netlist SPICE, solo conexiones, o vacío si el enunciado describe la red "
                               "(en serie/paralelo, o «R1 entre A y B», «V1 entre A y masa»…)"), 1)
        self.btn_figura = QPushButton("Leer figura…")
        self.btn_figura.setToolTip("Imagen (PNG/JPEG) o página de un PDF con el circuito dibujado: un modelo con "
                                   "visión la transcribe a netlist y el motor la revisa. Revísala antes de resolver.")
        fila0.addWidget(self.btn_figura)
        self.btn_detectar = QPushButton("Detectar circuito")
        self.btn_detectar.setToolTip("Reconoce el circuito y lista lo que se puede calcular; marca lo que quieras.")
        fila0.addWidget(self.btn_detectar)
        lay.addLayout(fila0)
        filac = QHBoxLayout()
        self.circuito = QPlainTextEdit(netlist)
        self.circuito.setPlaceholderText("V1 a 0 12\nR1 a b 2k\nR2 b 0 4k")
        filac.addWidget(self.circuito, 1)
        colo = QVBoxLayout()
        self.detectado = QLabel("")
        self.detectado.setWordWrap(True)
        colo.addWidget(self.detectado)
        self.opciones = QTreeWidget()
        self.opciones.setHeaderLabels(["Qué calcular", "Pedido"])
        self.opciones.setToolTip("Marca lo que quieras calcular; puedes editar el pedido (doble clic en la columna "
                                 "«Pedido», p. ej. para cambiar la frecuencia o el instante).")
        colo.addWidget(self.opciones, 1)
        filac.addLayout(colo, 1)
        lay.addLayout(filac)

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
        self.btn_figura.clicked.connect(self.leer_figura)
        self.btn_detectar.clicked.connect(self.detectar)
        self.opciones.itemChanged.connect(self._marcados_a_pide)
        if netlist.strip():
            self.detectar(silencioso=True)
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

    # -- el circuito desde la figura -----------------------------------------------------------
    def leer_figura(self, ruta: str = "", pagina: int | None = None) -> None:
        if self.tutor is None or not hasattr(self.tutor, "detectar_circuito"):
            self.salida.setPlainText("No hay servicio de lectura de figuras en esta ventana.")
            return
        if not ruta:
            ruta, _ = QFileDialog.getOpenFileName(self, "Figura del circuito", "",
                                                  "Imágenes o PDF (*.png *.jpg *.jpeg *.pdf)")
            if not ruta:
                return
        try:
            imagen = imagen_de(ruta, pagina, self)
            if imagen is None:
                return
            r = self.tutor.detectar_circuito(imagen, self.enunciado.toPlainText().strip())
        except Exception as e:  # noqa: BLE001
            show_ui_error(self, e, "Leer figura")
            return
        if r.get("netlist"):
            self.circuito.setPlainText(r["netlist"])
            self.detectar(silencioso=True)
        self.salida.setPlainText(texto_deteccion(r))

    # -- reconocer el circuito y elegir qué calcular -------------------------------------------------
    def detectar(self, silencioso: bool = False) -> None:
        self.opciones.blockSignals(True)
        self.opciones.clear()
        self.opciones.blockSignals(False)
        circuito = self.circuito.toPlainText().strip()
        if not circuito:
            if not silencioso:
                self.salida.setPlainText("No hay circuito: dibújalo en el editor, pega la netlist o lee la figura.")
            return
        try:
            a = self.servicio.analisis_posibles(circuito)
        except Exception as e:  # noqa: BLE001
            if silencioso:
                self.detectado.setText(f"No se pudo reconocer el circuito: {e}")
            else:
                show_ui_error(self, e, "Detectar circuito")
            return
        self.detectado.setText("Detectado: " + a["resumen"])
        self.opciones.blockSignals(True)
        grupos: dict = {}
        for grupo, desc, pedido in a["opciones"]:
            padre = grupos.get(grupo)
            if padre is None:
                padre = grupos[grupo] = QTreeWidgetItem(self.opciones, [grupo])
                padre.setFlags(padre.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            it = QTreeWidgetItem(padre, [desc, pedido])
            if pedido:
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
                it.setCheckState(0, Qt.CheckState.Unchecked)
        for padre in grupos.values():
            padre.setExpanded(padre.text(0) in ("Tensiones", "Punto de trabajo", "Pequeña señal"))
        self.opciones.resizeColumnToContents(0)
        self.opciones.blockSignals(False)

    def marcados(self) -> list:
        out = []
        for i in range(self.opciones.topLevelItemCount()):
            g = self.opciones.topLevelItem(i)
            for j in range(g.childCount()):
                it = g.child(j)
                if it.text(1).strip() and it.checkState(0) == Qt.CheckState.Checked:
                    out.append(it.text(1).strip())
        return out

    def marca(self, pedido: str) -> bool:
        """Marca la opción con ese pedido (para atajos y pruebas)."""
        for i in range(self.opciones.topLevelItemCount()):
            g = self.opciones.topLevelItem(i)
            for j in range(g.childCount()):
                if g.child(j).text(1) == pedido:
                    g.child(j).setCheckState(0, Qt.CheckState.Checked)
                    return True
        return False

    def _marcados_a_pide(self, *_a) -> None:
        self.pide.setText(", ".join(self.marcados()))


def texto_deteccion(r: dict) -> str:
    """El informe de ``detectar_circuito`` para el alumno."""
    if not r.get("disponible"):
        return "\n".join(r.get("avisos", []))
    partes = ["CIRCUITO LEÍDO DE LA FIGURA — borrador: compáralo con el dibujo antes de resolver.",
              "Nodos: " + ", ".join(r.get("nodos", []))]
    partes += ["  " + c for c in r.get("componentes", [])]
    if r.get("dudas"):
        partes += ["Dudas del modelo:"] + ["  • " + d for d in r["dudas"]]
    if r.get("avisos"):
        partes += ["Revisión del motor:"] + ["  ⚠ " + a for a in r["avisos"]]
    else:
        partes.append("Revisión del motor: se importa sin avisos y los valores coinciden con el enunciado "
                      "(no comprueba que las conexiones sean las del dibujo).")
    return "\n".join(partes)


def imagen_de(ruta: str, pagina: int | None = None, parent=None) -> bytes | None:
    """Bytes PNG/JPEG de una imagen, o de una página de un PDF renderizada con QtPdf (200 ppp)."""
    from pathlib import Path
    p = Path(ruta)
    if p.suffix.lower() != ".pdf":
        return p.read_bytes()
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument(parent)
    doc.load(str(p))
    n = doc.pageCount()
    if n <= 0:
        raise ValueError(f"no se puede abrir el PDF {p.name}")
    if pagina is None:
        pagina, ok = QInputDialog.getInt(parent, "Página", f"Página con la figura (1–{n}):", 1, 1, n)
        if not ok:
            return None
    if not 1 <= pagina <= n:
        raise ValueError(f"página {pagina} fuera de 1–{n}")
    tam = doc.pagePointSize(pagina - 1)
    img = doc.render(pagina - 1, QSize(int(tam.width() * 200 / 72), int(tam.height() * 200 / 72)))
    datos = QByteArray()
    buf = QBuffer(datos)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(datos)
