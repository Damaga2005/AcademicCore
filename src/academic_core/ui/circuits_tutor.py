# SPDX-License-Identifier: MIT
"""CI-14 (§16): panel del tutor de Circuitos.

Solo widgets: toda la explicación, la verificación de cifras, los modos y el cuaderno salen de
``CircuitTutorService``. Aquí hay: elección de nivel (recordada por usuario), explicación con el
sello visible, paso a paso con **anterior/siguiente** y teclado (←/→) que le pide al lienzo pintar
los componentes y nodos del paso, preguntas frecuentes, los modos (predice y corrige, «encuentra el
error», «qué pasaría si», comparación de métodos, cambiar un valor y ver qué se propaga) y el
cuaderno (guardar y exportar). Sin LLM por defecto.

Desde el 2026-11-28 también: cada paso le pasa al lienzo sus **capas** (roles de la capa L5,
texto de cada sustitución y las hipótesis de la capa L7), el modo **asistido** («aplica tú el
paso») con la **pista graduada** y el **PDF** del cuaderno (del HTML, con ``ui/informe_pdf``).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QTabWidget,
    QTextBrowser, QVBoxLayout, QWidget,
)

from academic_core.domain.circuits.tutor.niveles import NIVELES
from academic_core.errors import AcademicCoreError

ALUMNO = "alumno"
NOMBRE_NIVEL = {"frase": "Una frase", "resumen": "Resumen", "pasos": "Pasos", "detallado": "Detallado",
                "demostracion": "Demostración"}


class TutorPanel(QWidget):
    def __init__(self, servicio, netlist, parent=None, pinta=None, referencias=None, nudos=None,
                 capas=None, tipos=None):
        """``netlist``: callable → texto del circuito abierto (o ``None``). ``pinta(refs, nodos)``:
        el lienzo marca esos componentes y nodos (``None`` = no hay lienzo). ``capas(dict)``: el
        lienzo dibuja las capas del paso (roles L5, sustituciones, hipótesis L7); ``tipos``:
        callable → ``ref → letra SPICE``."""
        super().__init__(parent)
        self.svc = servicio
        self._netlist = netlist
        self._pinta = pinta or (lambda refs, nudos: None)
        self._referencias = referencias or (lambda: ())
        self._nudos = nudos or (lambda: ())
        self._capas = capas or (lambda d: None)
        self._tipos = tipos or (lambda: {})
        self.ultimas_capas: dict = {}
        self.informe = None
        self.paso = 0
        self.cuaderno = None
        self.sesion = None
        self.desafio = None
        root = QVBoxLayout(self)

        fila = QHBoxLayout()
        self.nivel = QComboBox()
        for n in NIVELES:
            self.nivel.addItem(NOMBRE_NIVEL[n], n)
        self.nivel.setCurrentIndex(NIVELES.index(self.svc.nivel_de(ALUMNO)))
        self.btn_explica = QPushButton("Explicar la resolución")
        self.btn_explica.setProperty("class", "primary")
        for w in (QLabel("Nivel"), self.nivel, self.btn_explica):
            fila.addWidget(w)
        fila.addStretch(1)
        root.addLayout(fila)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        # -- explicación y pasos --
        w = QWidget()
        v = QVBoxLayout(w)
        self.texto = QTextBrowser()
        self.texto.setPlaceholderText("Pulsa «Explicar la resolución» con un circuito abierto.")
        v.addWidget(self.texto, 3)
        nav = QHBoxLayout()
        self.btn_ant = QPushButton("◀ Anterior")
        self.btn_sig = QPushButton("Siguiente ▶")
        self.etiqueta_paso = QLabel("")
        for x in (self.btn_ant, self.etiqueta_paso, self.btn_sig):
            nav.addWidget(x)
        v.addLayout(nav)
        self.detalle_paso = QPlainTextEdit()
        self.detalle_paso.setReadOnly(True)
        v.addWidget(self.detalle_paso, 2)
        self.tabs.addTab(w, "Explicación")

        # -- preguntar --
        self.pregunta, self.btn_pregunta, self.respuesta = self._fila("Pregunta (p. ej. ¿por qué usas nodos?)", "Preguntar")
        self.tabs.addTab(self._contenedor(self.pregunta, self.btn_pregunta, self.respuesta), "Preguntar")

        # -- predice y corrige --
        self.btn_estudio = QPushButton("Empezar")
        self.estudio_q = QLabel("")
        self.estudio_q.setWordWrap(True)
        self.estudio_a = QLineEdit()
        self.btn_responde = QPushButton("Responder")
        self.estudio_out = QPlainTextEdit()
        self.estudio_out.setReadOnly(True)
        self.tabs.addTab(self._contenedor(self.btn_estudio, self.estudio_q, self.estudio_a, self.btn_responde,
                                          self.estudio_out), "Predice y corrige")

        # -- aplica tú el paso (modo asistido) y pista graduada --
        self.btn_asistido = QPushButton("Empezar")
        self.asistido_metodo = QComboBox()
        from academic_core.domain.circuits.circuits.selector import METODOS
        for m in METODOS:
            self.asistido_metodo.addItem(m, m)
        self.btn_asistido_metodo = QPushButton("Elegir este método")
        self.asistido_q = QLabel("")
        self.asistido_q.setWordWrap(True)
        self.asistido_valor = QLineEdit()
        self.asistido_valor.setPlaceholderText("valor de la incógnita, p. ej. 5.5 o 2,75 V")
        self.btn_asistido_ok = QPushButton("Comprobar el paso")
        self.btn_pista = QPushButton("Pista (1 de 3)")
        self.asistido_out = QPlainTextEdit()
        self.asistido_out.setReadOnly(True)
        self.tabs.addTab(self._contenedor(self.btn_asistido, self.asistido_metodo, self.btn_asistido_metodo,
                                          self.asistido_q, self.asistido_valor, self.btn_asistido_ok,
                                          self.btn_pista, self.asistido_out), "Aplica tú el paso")
        self.asistida = None
        self.pistas_usadas: list = []

        # -- encuentra el error --
        self.btn_error = QPushButton("Plantar un error")
        self.error_lineas = QPlainTextEdit()
        self.error_lineas.setReadOnly(True)
        self.error_indice = QLineEdit()
        self.error_indice.setPlaceholderText("número de línea (empezando en 0)")
        self.btn_error_ok = QPushButton("Comprobar")
        self.error_out = QLabel("")
        self.error_out.setWordWrap(True)
        self.tabs.addTab(self._contenedor(self.btn_error, self.error_lineas, self.error_indice,
                                          self.btn_error_ok, self.error_out), "Encuentra el error")

        # -- qué pasaría si / propagar --
        self.si_ref = QLineEdit()
        self.si_ref.setPlaceholderText("componente, p. ej. R2")
        self.si_valor = QLineEdit()
        self.si_valor.setPlaceholderText("valor nuevo, p. ej. 4k7")
        self.btn_si = QPushButton("Qué pasaría si…")
        self.btn_propaga = QPushButton("Cambiar y ver qué se propaga")
        self.si_out = QPlainTextEdit()
        self.si_out.setReadOnly(True)
        self.tabs.addTab(self._contenedor(self.si_ref, self.si_valor, self.btn_si, self.btn_propaga,
                                          self.si_out), "Qué pasaría si")

        # -- métodos --
        self.btn_metodos = QPushButton("Comparar métodos")
        self.metodos_out = QPlainTextEdit()
        self.metodos_out.setReadOnly(True)
        self.tabs.addTab(self._contenedor(self.btn_metodos, self.metodos_out), "Métodos")

        # -- cuaderno --
        self.notas = QPlainTextEdit()
        self.notas.setPlaceholderText("Tus notas")
        self.formato = QComboBox()
        for f in ("md", "html", "latex", "docx", "pdf"):
            self.formato.addItem(f, f)
        self.btn_guarda = QPushButton("Guardar cuaderno")
        self.btn_exporta = QPushButton("Exportar…")
        self.cuaderno_out = QLabel("")
        self.cuaderno_out.setWordWrap(True)
        self.tabs.addTab(self._contenedor(self.notas, self.formato, self.btn_guarda, self.btn_exporta,
                                          self.cuaderno_out), "Cuaderno")

        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        root.addWidget(self.estado)

        self.btn_explica.clicked.connect(self.explica)
        self.nivel.currentIndexChanged.connect(self._cambia_nivel)
        self.btn_ant.clicked.connect(lambda: self.ve_paso(self.paso - 1))
        self.btn_sig.clicked.connect(lambda: self.ve_paso(self.paso + 1))
        QShortcut(QKeySequence(Qt.Key.Key_Left), self, activated=lambda: self.ve_paso(self.paso - 1),
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence(Qt.Key.Key_Right), self, activated=lambda: self.ve_paso(self.paso + 1),
                  context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.btn_pregunta.clicked.connect(self.pregunta_libre)
        self.btn_estudio.clicked.connect(self.empieza_estudio)
        self.btn_responde.clicked.connect(self.responde_estudio)
        self.btn_asistido.clicked.connect(self.empieza_asistido)
        self.btn_asistido_metodo.clicked.connect(self.elige_metodo)
        self.btn_asistido_ok.clicked.connect(self.paso_asistido)
        self.btn_pista.clicked.connect(self.pide_pista)
        self.btn_error.clicked.connect(self.planta_error)
        self.btn_error_ok.clicked.connect(self.comprueba_error)
        self.btn_si.clicked.connect(self.que_si)
        self.btn_propaga.clicked.connect(self.propaga)
        self.btn_metodos.clicked.connect(self.compara)
        self.btn_guarda.clicked.connect(self.guarda_cuaderno)
        self.btn_exporta.clicked.connect(self.exporta)
        self._habilita()

    # -- helpers de construcción --
    def _fila(self, placeholder, boton):
        e = QLineEdit()
        e.setPlaceholderText(placeholder)
        salida = QPlainTextEdit()
        salida.setReadOnly(True)
        return e, QPushButton(boton), salida

    def _contenedor(self, *ws):
        w = QWidget()
        v = QVBoxLayout(w)
        for x in ws:
            v.addWidget(x)
        return w

    def _habilita(self) -> None:
        hay = self.informe is not None
        for b in (self.btn_pregunta, self.btn_estudio, self.btn_error, self.btn_si, self.btn_propaga,
                  self.btn_metodos, self.btn_guarda, self.btn_exporta, self.btn_asistido, self.btn_pista):
            b.setEnabled(hay)
        en_sesion = hay and self.asistida is not None
        self.btn_asistido_metodo.setEnabled(en_sesion)
        self.btn_asistido_ok.setEnabled(en_sesion and self.asistida.siguiente is not None)
        self.btn_pista.setEnabled(hay and len(self.pistas_usadas) < 3)
        self.btn_ant.setEnabled(hay and self.paso > 1)
        self.btn_sig.setEnabled(hay and self.paso < self._n_pasos())

    def _n_pasos(self) -> int:
        return len(self.informe.traza.pasos) if self.informe is not None else 0

    def _error(self, e: Exception) -> None:
        self.estado.setText(f"Error: {e}")

    # -- explicación --------------------------------------------------------------------
    def _cambia_nivel(self) -> None:
        try:
            self.svc.fija_nivel(ALUMNO, self.nivel.currentData())
        except AcademicCoreError as e:
            return self._error(e)
        if self.informe is not None:
            self.explica()

    def explica(self) -> None:
        txt = self._netlist()
        if not txt:
            return self._error(ValueError("abre antes un circuito"))
        try:
            self.informe = self.svc.resuelve_dc(txt)
            r = self.svc.explica(self.informe, self.nivel.currentData())
        except AcademicCoreError as e:
            self.informe = None
            self._habilita()
            return self._error(e)
        self.texto.setMarkdown(r["texto"])
        self.paso = 0
        self.asistida = None
        self.pistas_usadas = []
        self.btn_pista.setText("Pista (1 de 3)")
        self.estado.setText(r["sello"] + (" " + r["limite_de_modelo"]["texto"]
                                          if r["limite_de_modelo"]["depende"] else ""))
        self.ve_paso(1)

    def ve_paso(self, k: int) -> None:
        n = self._n_pasos()
        if not n or not 1 <= k <= n:
            return
        self.paso = k
        p = self.informe.traza.pasos[k - 1]
        self.etiqueta_paso.setText(f"Paso {k} de {n}")
        self.detalle_paso.setPlainText(p.linea())
        try:
            c = self.svc.elementos_citados(self.informe, k, self._referencias(), self._nudos())
            self._pinta(c["componentes"], c["nudos"])
            self.ultimas_capas = self.svc.capas_del_paso(self.informe, k, self._referencias(),
                                                         self._nudos(), self._tipos())
            self._capas(self.ultimas_capas)
        except AcademicCoreError as e:
            self._error(e)
        self._habilita()

    # -- preguntas ------------------------------------------------------------------------
    def pregunta_libre(self) -> None:
        try:
            r = self.svc.pregunta(self.informe, self.pregunta.text())
        except AcademicCoreError as e:
            return self._error(e)
        extra = f"\n(paso {r['paso']})" if r["paso"] else ""
        self.respuesta.setPlainText(r["texto"] + extra)
        if r["paso"]:
            self.ve_paso(r["paso"])

    # -- predice y corrige ----------------------------------------------------------------
    def empieza_estudio(self) -> None:
        try:
            self.sesion = self.svc.sesion_estudio(self.informe, 8)
        except AcademicCoreError as e:
            return self._error(e)
        self.estudio_out.clear()
        self._muestra_pregunta()

    def _muestra_pregunta(self) -> None:
        q = self.sesion.enunciado_actual() if self.sesion else None
        if q is None:
            r = self.sesion.resumen() if self.sesion else {}
            self.estudio_q.setText(f"Terminado: {r.get('correctas', 0)} de {r.get('preguntas', 0)} correctas.")
            return
        ops = f"  Opciones: {', '.join(q['opciones'])}" if q["opciones"] else (f"  ({q['unidad']})" if q["unidad"] else "")
        self.estudio_q.setText(q["enunciado"] + ops)
        self.estudio_a.clear()

    def responde_estudio(self) -> None:
        if self.sesion is None or self.sesion.actual is None:
            return
        try:
            ev = self.sesion.responde(self.estudio_a.text())
        except AcademicCoreError as e:
            return self._error(e)
        self.estudio_out.appendPlainText(f"{'✔' if ev.ok else '✘'} {ev.explicacion}")
        self._muestra_pregunta()

    # -- aplica tú el paso ----------------------------------------------------------------
    def empieza_asistido(self) -> None:
        txt = self._netlist()
        if not txt:
            return self._error(ValueError("abre antes un circuito"))
        try:
            self.asistida = self.svc.sesion_asistida(txt)
        except (AcademicCoreError, ValueError) as e:
            self.asistida = None
            self._habilita()
            return self._error(e)
        self.asistido_out.clear()
        self.asistido_out.appendPlainText("Elige el método con el que vas a resolverlo.")
        self._muestra_incognita()

    def elige_metodo(self) -> None:
        if self.asistida is None:
            return
        ev = self.asistida.elige_metodo(self.asistido_metodo.currentData())
        self.asistido_out.appendPlainText(f"{'✔' if ev.ok else '✘'} {ev.explicacion}")

    def _muestra_incognita(self) -> None:
        k = self.asistida.siguiente if self.asistida else None
        if k is None and self.asistida is not None:
            r = self.asistida.resumen()
            self.asistido_q.setText(f"Terminado: {r['hechas']} de {r['incognitas']} incógnitas, "
                                    f"{r['desvios']} desvíos.")
        elif k is not None:
            self.asistido_q.setText(f"Siguiente incógnita: {k} ({'A' if k.startswith('I(') else 'V'})")
        self.asistido_valor.clear()
        self._habilita()

    def paso_asistido(self) -> None:
        if self.asistida is None or self.asistida.siguiente is None:
            return
        try:
            ev = self.asistida.paso(self.asistido_valor.text())
        except AcademicCoreError as e:
            return self._error(e)
        self.asistido_out.appendPlainText(f"{'✔' if ev.ok else '✘'} {ev.explicacion}")
        if ev.ok:
            self._muestra_incognita()

    def pide_pista(self) -> None:
        nivel = len(self.pistas_usadas) + 1
        if self.informe is None or nivel > 3:
            return
        try:
            p = self.svc.pista(self.informe, nivel)
            self.pistas_usadas.append(nivel)
            f = self.svc.factor_maestria(self.pistas_usadas)
        except AcademicCoreError as e:
            return self._error(e)
        self.asistido_out.appendPlainText(f"Pista {nivel}: {p['texto']} (la maestría cuenta × {f})")
        self.btn_pista.setText(f"Pista ({min(nivel + 1, 3)} de 3)" if nivel < 3 else "Sin más pistas")
        self._habilita()

    # -- encuentra el error ---------------------------------------------------------------
    def planta_error(self) -> None:
        import random
        try:
            self.desafio = self.svc.desafio_error(self.informe, random.randrange(10**6))
        except AcademicCoreError as e:
            return self._error(e)
        self.error_lineas.setPlainText("\n".join(f"{k}: {ln}" for k, ln in enumerate(self.desafio.lineas)))
        self.error_out.setText("Hay una línea con un error. ¿Cuál?")

    def comprueba_error(self) -> None:
        from academic_core.domain.circuits.tutor import modos as MO
        if self.desafio is None:
            return
        try:
            i = int(self.error_indice.text())
        except ValueError:
            i = None
        ev = MO.evalua_error(self.desafio, i)
        self.error_out.setText(("✔ " if ev.ok else "✘ ") + ev.explicacion)

    # -- qué pasaría si -------------------------------------------------------------------
    def que_si(self) -> None:
        txt = self._netlist()
        try:
            q = self.svc.que_pasaria_si(txt, self.si_ref.text().strip(), valor=self._valor_si(), observable=self._salida())
        except AcademicCoreError as e:
            return self._error(e)
        self.si_out.setPlainText(q["texto"])

    def _valor_si(self):
        """Número en la unidad base (para ``que_pasaria_si``), a partir de lo que se escribió."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud
        t = self.si_valor.text().strip()
        try:
            return str(magnitud(t, "ohm", "valor").to_base())
        except (EntradaInvalida, ValueError):
            return t

    def _salida(self) -> str:
        n = [x for x in self._nudos() if x not in ("0", "GND")]
        return n[-1] if n else "OUT"

    def propaga(self) -> None:
        try:
            r = self.svc.propaga(self._netlist(), {self.si_ref.text().strip(): self.si_valor.text().strip()})
        except AcademicCoreError as e:
            return self._error(e)
        self.si_out.setPlainText(r["texto"])

    def compara(self) -> None:
        try:
            r = self.svc.compara_metodos(self._netlist())
        except AcademicCoreError as e:
            return self._error(e)
        self.metodos_out.setPlainText(r["texto"])

    # -- cuaderno -------------------------------------------------------------------------
    def _crea_cuaderno(self):
        self.cuaderno = self.svc.crea_cuaderno(self.informe, esquema=self._netlist() or "",
                                               nivel=self.nivel.currentData(), notas=self.notas.toPlainText())
        return self.cuaderno

    def guarda_cuaderno(self) -> None:
        try:
            r = self.svc.guarda_cuaderno(ALUMNO, self._crea_cuaderno())
        except AcademicCoreError as e:
            return self._error(e)
        self.cuaderno_out.setText(("Cuaderno guardado." if r["nuevo"] else "Ese cuaderno ya estaba guardado.")
                                  + f" ({r['id']})")

    def exporta(self) -> None:
        f = self.formato.currentData()
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar cuaderno", f"cuaderno.{'tex' if f == 'latex' else f}")
        if ruta:
            self.exporta_a(ruta, f)

    def exporta_a(self, ruta: str, formato: str) -> None:
        try:
            if formato == "pdf":
                from academic_core.ui.informe_pdf import html_a_pdf
                c = self._crea_cuaderno()
                html_a_pdf(self.svc.exporta_cuaderno(c, "html"), ruta, c.titulo)
                self.cuaderno_out.setText(f"Exportado a {ruta}.")
                return
            datos = self.svc.exporta_cuaderno(self._crea_cuaderno(), formato)
            with open(ruta, "wb" if isinstance(datos, bytes) else "w", **({} if isinstance(datos, bytes) else {"encoding": "utf-8", "newline": "\n"})) as fh:
                fh.write(datos)
        except (AcademicCoreError, OSError, RuntimeError) as e:
            return self._error(e)
        self.cuaderno_out.setText(f"Exportado a {ruta}.")


def abre_dialogo(parent, app, netlist, pinta=None, referencias=None, nudos=None, capas=None, tipos=None):
    """Ventana **no modal** (el alumno sigue viendo el lienzo mientras recorre los pasos)."""
    from PySide6.QtWidgets import QDialog
    d = QDialog(parent)
    d.setWindowTitle("Explicación y tutor")
    d.setModal(False)
    d.resize(760, 640)
    lay = QVBoxLayout(d)
    d.panel = TutorPanel(app.circuit_tutor, netlist, d, pinta, referencias, nudos, capas, tipos)
    lay.addWidget(d.panel)
    d.show()
    return d
