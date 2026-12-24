# SPDX-License-Identifier: MIT
"""Pestaña «Ejercicios y proyectos» del laboratorio digital (DL-12).

Vista sobre ``application.digital_ejercicios`` y ``application.digital_proyectos``:

- **Ejercicios**: generar uno (plantilla, nivel, semilla) o abrir uno del banco (JSON
  ``digital-exercise/1`` pegado o desde un fichero); entregar la expresión escrita o el
  circuito del editor; ver el veredicto, el contraejemplo y las incumplidas; pedir pistas
  (una más cada vez) y ver la solución (una de circuito se abre en el editor). Cada
  corrección con veredicto se aplica a la maestría del alumno local con la política de
  pistas de ``DigitalExercisesService.evidencia`` (ver la solución cuenta como pista 3).
- **Proyectos**: proyecto y diseño; guardar el circuito del editor como versión con nota;
  historial; abrir, restaurar y comparar una versión con el estado actual; borrar,
  recuperar, duplicar, renombrar y mover; asociar el ejercicio actual al diseño. El
  autoguardado lo llama un temporizador (cada ``AUTOGUARDADO_MS``) mientras hay un diseño
  activo.

La lógica está en métodos sin diálogos (``generar``, ``abrir_ejercicio``, ``corregir``,
``pista``, ``ver_solucion``, ``guardar``…), que es lo que prueban las pruebas.
"""

from __future__ import annotations

import json
import uuid

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from academic_core.application.digital_ejercicios import DigitalExercisesService
from academic_core.application.digital_proyectos import (
    TIPOS_CONTENIDO,
    DigitalProjectsService,
)
from academic_core.domain.digital import json_seguro
from academic_core.errors import AcademicCoreError, ValidationError
from academic_core.ui import textos_digital as TX

ALUMNO = "alumno"
AUTOGUARDADO_MS = 60_000
MAX_FICHERO = 2_000_000
_VEREDICTO = {"correcto": "✔ Correcto", "incorrecto": "✘ Incorrecto",
              "incumple": "✘ Hace la función pero incumple", "ilegible": "✘ No se puede corregir",
              "sin_verificar": "⚠ Sin verificar"}


def _msg(exc: Exception) -> str:
    return TX.error(exc)


def _tipo(t: str) -> str:
    """El nombre de un tipo de contenido del proyecto en el idioma en uso (o el id tal cual)."""
    return {"expresion": TX.t("ejercicios.tipo.expresion"), "banco_pruebas": TX.t("ejercicios.tipo.banco_pruebas"),
            "fsm": TX.t("ejercicios.tipo.fsm"), "informe": TX.t("ejercicios.tipo.informe"),
            "calculadora": TX.t("ejercicios.tipo.calculadora")}.get(t, t)


class DigitalEjerciciosView(QWidget):
    #: un circuito (solución o versión guardada) que pasa al editor
    abrir_en_editor = Signal(object)
    abrir_fsm = Signal(object)          # un Diagrama guardado → pestaña Secuencial

    def __init__(self, parent=None, diseno=None, repo=None, maestria=None, academic=None,
                 proyectos=None, ejercicios=None, resaltar=None, fsm=None):
        """``diseno``: callable → ``DigitalDesign`` del editor. ``proyectos``: el
        ``DigitalProjectsService`` (o ``repo``, su repositorio; sin ninguno, la parte de
        proyectos queda desactivada). ``ejercicios``: el ``DigitalExercisesService`` (con
        repositorio de entregados, «siguiente nuevo» y «según mis resultados» funcionan).
        ``maestria``: callable(AttemptEvidence) que la aplica (opcional). ``resaltar``:
        callable(ids) que marca elementos en el lienzo del editor (diferencias en el
        lienzo). ``fsm``: callable → el ``Diagrama`` de la pestaña Secuencial (para guardarlo
        como contenido del proyecto)."""
        super().__init__(parent)
        self._diseno = diseno
        self._resaltar = resaltar
        self._fsm = fsm
        self._maestria = maestria
        self.ex = ejercicios if ejercicios is not None else DigitalExercisesService()
        self.proy = proyectos if proyectos is not None else (
            DigitalProjectsService(repo, academic) if repo is not None else None)
        self._entregado = False         # el ejercicio abierto se entregó con «siguiente»
        self.ejercicio: dict | None = None
        self.correccion: dict | None = None
        self.nivel_pista = 0
        self._sesion = uuid.uuid4().hex
        self._intento = 0
        mono = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)

        split = QSplitter()
        lay = QVBoxLayout(self)
        lay.addWidget(split)

        # -- ejercicios --------------------------------------------------------------------
        izq = QWidget()
        li = QVBoxLayout(izq)
        li.addWidget(QLabel(TX.t("ejercicios.ejercicio")))
        f = QHBoxLayout()
        self.plantilla = QComboBox()
        for k, t in self.ex.plantillas():
            self.plantilla.addItem(TX.tr(t), k)
        self.plantilla.setAccessibleName(TX.t("ejercicios.plantilla_ejercicio"))
        self.nivel = QSpinBox()
        self.nivel.setRange(1, 3)
        self.nivel.setPrefix(TX.t("ejercicios.prefijo_nivel"))
        self.nivel.setToolTip(TX.t("ejercicios.tres_variables_cuatro_cuatro"))
        self.nivel.setAccessibleName(TX.t("ejercicios.nivel_ejercicio"))
        self.semilla = QLineEdit("1")
        self.semilla.setAccessibleName(TX.t("ejercicios.semilla"))
        self.semilla.setToolTip(TX.t("ejercicios.misma_semilla_da_siempre"))
        self.btn_generar = QPushButton(TX.t("ejercicios.generar"))
        self.btn_banco = QPushButton(TX.t("ejercicios.abrir_banco"))
        for w in (self.plantilla, self.nivel, self.semilla, self.btn_generar, self.btn_banco):
            f.addWidget(w)
        li.addLayout(f)
        f1 = QHBoxLayout()
        self.btn_nuevo_ej = QPushButton(TX.t("ejercicios.siguiente_nuevo"))
        self.btn_nuevo_ej.setToolTip(TX.t("ejercicios.uno_plantilla_nivel_elegidos"))
        self.btn_adaptado = QPushButton(TX.t("ejercicios.siguiente_segun_mis_resultados"))
        for w in (self.btn_nuevo_ej, self.btn_adaptado):
            w.setEnabled(self.ex.repo is not None)
            f1.addWidget(w)
        li.addLayout(f1)
        self.enunciado = QLabel(TX.t("ejercicios.genera_ejercicio_abre_uno"))
        self.enunciado.setWordWrap(True)
        li.addWidget(self.enunciado)
        self.respuesta = QLineEdit()
        self.respuesta.setPlaceholderText(TX.t("ejercicios.tu_expresion_p_ej"))
        self.respuesta.setAccessibleName(TX.t("ejercicios.respuesta"))
        li.addWidget(self.respuesta)
        f2 = QHBoxLayout()
        self.btn_corregir = QPushButton(TX.t("ejercicios.corregir"))
        self.btn_pista = QPushButton(TX.t("ejercicios.pista"))
        self.btn_solucion = QPushButton(TX.t("ejercicios.ver_solucion"))
        for w in (self.btn_corregir, self.btn_pista, self.btn_solucion):
            w.setEnabled(False)
            f2.addWidget(w)
        li.addLayout(f2)
        self.resultado = QPlainTextEdit()
        self.resultado.setReadOnly(True)
        self.resultado.setFont(mono)
        self.resultado.setAccessibleName(TX.t("ejercicios.resultado_correccion"))
        li.addWidget(self.resultado, 1)
        split.addWidget(izq)

        # -- proyectos ---------------------------------------------------------------------
        der = QWidget()
        ld = QVBoxLayout(der)
        ld.addWidget(QLabel(TX.t("ejercicios.proyectos")))
        f3 = QHBoxLayout()
        self.proyecto = QComboBox()
        self.proyecto.setAccessibleName(TX.t("ejercicios.proyecto"))
        self.nuevo_nombre = QLineEdit()
        self.nuevo_nombre.setPlaceholderText(TX.t("ejercicios.nombre_nuevo"))
        self.nuevo_nombre.setAccessibleName(TX.t("ejercicios.nombre_proyecto_nuevo"))
        self.btn_nuevo = QPushButton(TX.t("ejercicios.nuevo_proyecto"))
        for w in (self.proyecto, self.nuevo_nombre, self.btn_nuevo):
            f3.addWidget(w)
        ld.addLayout(f3)
        self.disenos = QListWidget()
        self.disenos.setAccessibleName(TX.t("ejercicios.disenos_proyecto"))
        ld.addWidget(self.disenos)
        f4 = QHBoxLayout()
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText(TX.t("ejercicios.nombre_diseno"))
        self.nombre.setAccessibleName(TX.t("ejercicios.nombre_diseno_2"))
        self.nota = QLineEdit()
        self.nota.setPlaceholderText(TX.t("ejercicios.nota_version_opcional"))
        self.nota.setAccessibleName(TX.t("ejercicios.nota_version"))
        self.btn_guardar = QPushButton(TX.t("ejercicios.guardar_version"))
        for w in (self.nombre, self.nota, self.btn_guardar):
            f4.addWidget(w)
        ld.addLayout(f4)
        f5 = QHBoxLayout()
        self.btn_abrir = QPushButton(TX.t("ejercicios.abrir"))
        self.btn_duplicar = QPushButton(TX.t("ejercicios.duplicar"))
        self.btn_renombrar = QPushButton(TX.t("ejercicios.renombrar"))
        self.btn_mover = QPushButton(TX.t("ejercicios.mover"))
        self.btn_borrar = QPushButton(TX.t("ejercicios.borrar"))
        self.btn_recuperar = QPushButton(TX.t("ejercicios.recuperar"))
        self.btn_asociar = QPushButton(TX.t("ejercicios.asociar_ejercicio"))
        for w in (self.btn_abrir, self.btn_duplicar, self.btn_renombrar, self.btn_mover,
                  self.btn_borrar, self.btn_recuperar, self.btn_asociar):
            f5.addWidget(w)
        ld.addLayout(f5)
        self.versiones = QListWidget()
        self.versiones.setAccessibleName(TX.t("ejercicios.versiones_diseno"))
        ld.addWidget(self.versiones)
        f6 = QHBoxLayout()
        self.btn_ver_version = QPushButton(TX.t("ejercicios.abrir_version"))
        self.btn_restaurar = QPushButton(TX.t("ejercicios.restaurar"))
        self.btn_comparar = QPushButton(TX.t("ejercicios.comparar_actual"))
        self.btn_dif_despues = QPushButton(TX.t("ejercicios.diferencias_lienzo_actual"))
        self.btn_dif_antes = QPushButton(TX.t("ejercicios.version"))
        self.btn_dif_antes.setToolTip(TX.t("ejercicios.abre_version_elegida_marca"))
        for w in (self.btn_ver_version, self.btn_restaurar, self.btn_comparar,
                  self.btn_dif_despues, self.btn_dif_antes):
            f6.addWidget(w)
        ld.addLayout(f6)
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        ld.addWidget(self.estado)
        self.comparacion = QPlainTextEdit()
        self.comparacion.setReadOnly(True)
        self.comparacion.setFont(mono)
        self.comparacion.setAccessibleName(TX.t("ejercicios.comparacion_versiones"))
        ld.addWidget(self.comparacion, 1)
        # otros contenidos del proyecto (expresiones, bancos, FSM, informes, calculadoras)
        ld.addWidget(QLabel(TX.t("ejercicios.otros_contenidos_proyecto_2")))
        self.contenidos = QListWidget()
        self.contenidos.setAccessibleName(TX.t("ejercicios.otros_contenidos_proyecto"))
        ld.addWidget(self.contenidos)
        f7 = QHBoxLayout()
        self.tipo_contenido = QComboBox()
        self.tipo_contenido.setAccessibleName(TX.t("ejercicios.tipo_contenido"))
        for t, ayuda in TIPOS_CONTENIDO.items():
            self.tipo_contenido.addItem(_tipo(t), t)
            self.tipo_contenido.setItemData(self.tipo_contenido.count() - 1, TX.mensaje(ayuda), 3)
        self.nombre_contenido = QLineEdit()
        self.nombre_contenido.setPlaceholderText(TX.t("ejercicios.nombre_contenido"))
        self.nombre_contenido.setAccessibleName(TX.t("ejercicios.nombre_contenido_2"))
        self.btn_guardar_cont = QPushButton(TX.t("ejercicios.guardar"))
        self.btn_abrir_cont = QPushButton(TX.t("ejercicios.abrir"))
        self.btn_borrar_cont = QPushButton(TX.t("ejercicios.borrar"))
        for w in (self.tipo_contenido, self.nombre_contenido, self.btn_guardar_cont,
                  self.btn_abrir_cont, self.btn_borrar_cont):
            f7.addWidget(w)
        ld.addLayout(f7)
        f8 = QHBoxLayout()
        self.btn_fsm_actual = QPushButton(TX.t("ejercicios.guardar_fsm_secuencial"))
        self.btn_probar = QPushButton(TX.t("ejercicios.ejecutar_banco_sobre_diseno"))
        self.btn_informe = QPushButton(TX.t("ejercicios.guardar_informe_diseno"))
        self.btn_recalcular = QPushButton(TX.t("ejercicios.recalcular"))
        for w in (self.btn_fsm_actual, self.btn_probar, self.btn_informe, self.btn_recalcular):
            f8.addWidget(w)
        ld.addLayout(f8)
        self.btn_fsm_actual.setEnabled(fsm is not None)
        self.texto_contenido = QPlainTextEdit()
        self.texto_contenido.setAccessibleName(TX.t("ejercicios.texto_contenido"))
        self.texto_contenido.setFont(mono)
        self.texto_contenido.setPlaceholderText(
            TX.t("ejercicios.expresion_texto_f_b"))
        ld.addWidget(self.texto_contenido, 1)
        split.addWidget(der)
        der.setEnabled(self.proy is not None)

        self.btn_generar.clicked.connect(lambda: self.generar())
        self.btn_nuevo_ej.clicked.connect(lambda: self.siguiente())
        self.btn_adaptado.clicked.connect(lambda: self.siguiente_adaptado())
        self.btn_banco.clicked.connect(self._banco)
        self.btn_corregir.clicked.connect(lambda: self.corregir())
        self.respuesta.returnPressed.connect(lambda: self.corregir())
        self.btn_pista.clicked.connect(lambda: self.pista())
        self.btn_solucion.clicked.connect(lambda: self.ver_solucion())
        self.btn_nuevo.clicked.connect(lambda: self.nuevo_proyecto(self.nuevo_nombre.text()))
        self.proyecto.currentIndexChanged.connect(lambda _i: self.refrescar())
        self.disenos.currentItemChanged.connect(lambda *_: self._elegido())
        self.btn_guardar.clicked.connect(lambda: self.guardar())
        self.btn_abrir.clicked.connect(lambda: self.abrir())
        self.btn_duplicar.clicked.connect(lambda: self.duplicar(self.nuevo_nombre.text()))
        self.btn_renombrar.clicked.connect(lambda: self.renombrar(self.nuevo_nombre.text()))
        self.btn_mover.clicked.connect(lambda: self.mover(self.nuevo_nombre.text()))
        self.btn_borrar.clicked.connect(lambda: self.borrar())
        self.btn_recuperar.clicked.connect(lambda: self.recuperar(self.nombre.text()))
        self.btn_asociar.clicked.connect(lambda: self.asociar())
        self.btn_ver_version.clicked.connect(lambda: self.abrir_version())
        self.btn_restaurar.clicked.connect(lambda: self.restaurar())
        self.btn_comparar.clicked.connect(lambda: self.comparar())
        self.btn_dif_despues.clicked.connect(lambda: self.diferencias_en_lienzo())
        self.btn_dif_antes.clicked.connect(lambda: self.diferencias_en_lienzo(lado="antes"))
        self.contenidos.currentItemChanged.connect(lambda *_: self._contenido_elegido())
        self.btn_guardar_cont.clicked.connect(lambda: self.guardar_contenido())
        self.btn_abrir_cont.clicked.connect(lambda: self.abrir_contenido())
        self.btn_borrar_cont.clicked.connect(lambda: self.borrar_contenido())
        self.btn_fsm_actual.clicked.connect(lambda: self.guardar_fsm_actual())
        self.btn_probar.clicked.connect(lambda: self.probar_banco())
        self.btn_informe.clicked.connect(lambda: self.guardar_informe())
        self.btn_recalcular.clicked.connect(lambda: self.recalcular())

        self.timer = QTimer(self)
        self.timer.setInterval(AUTOGUARDADO_MS)
        self.timer.timeout.connect(self.autoguardar)
        if self.proy is not None:
            self.refrescar()
            self.timer.start()

    # -- ejercicios -------------------------------------------------------------------------
    def _mostrar_ejercicio(self, crudo: dict) -> None:
        self.ejercicio, self.correccion, self.nivel_pista = crudo, None, 0
        self._entregado = False
        self._intento = 0
        es_texto = crudo.get("entrega", "circuito") == "expresion"
        self.respuesta.setEnabled(es_texto)
        self.respuesta.clear()
        self.btn_corregir.setText(TX.t("ejercicios.corregir") if es_texto else TX.t("ejercicios.corregir_circuito_editor"))
        enun = self.ex.enunciado(crudo) or TX.t("ejercicios.ejercicio_2", v=crudo.get('id', ''))
        self.enunciado.setText(TX.mensaje(enun))
        self.resultado.setPlainText("")
        for b in (self.btn_corregir, self.btn_pista):
            b.setEnabled(True)
        self.btn_solucion.setEnabled(bool(crudo.get("solucion")))

    def generar(self, plantilla: str | None = None, nivel: int | None = None,
                semilla=None) -> dict | None:
        plantilla = plantilla or self.plantilla.currentData()
        nivel = nivel or self.nivel.value()
        if semilla is None:
            t = self.semilla.text().strip()
            semilla = int(t) if t.lstrip("-").isdigit() else t
        try:
            c = self.ex.genera(plantilla, semilla, nivel)
        except AcademicCoreError as e:
            self.enunciado.setText("✘ " + _msg(e))
            return None
        self._mostrar_ejercicio(c)
        return c

    def siguiente(self, plantilla: str | None = None, nivel: int | None = None) -> dict | None:
        """Un ejercicio que el alumno no ha recibido; sus intentos se guardan."""
        try:
            r = self.ex.siguiente(ALUMNO, plantilla or self.plantilla.currentData(),
                                  nivel or self.nivel.value())
        except AcademicCoreError as e:
            self.enunciado.setText("✘ " + _msg(e))
            return None
        self._mostrar_ejercicio(r["ejercicio"])
        self._entregado = True
        return r

    def siguiente_adaptado(self) -> dict | None:
        try:
            r = self.ex.siguiente_adaptado(ALUMNO)
        except AcademicCoreError as e:
            self.enunciado.setText("✘ " + _msg(e))
            return None
        self._mostrar_ejercicio(r["ejercicio"])
        self._entregado = True
        i = self.plantilla.findData(r["plantilla"])
        if i >= 0:
            self.plantilla.setCurrentIndex(i)
        self.nivel.setValue(r["nivel"])
        self.enunciado.setText(f"({TX.mensaje(r['motivo'])}) " + self.enunciado.text())
        return r

    def abrir_ejercicio(self, texto: str) -> dict | None:
        """Un ejercicio del banco (JSON ``digital-exercise/1``), validado antes de abrirlo."""
        try:
            crudo = json_seguro.cargar(texto)
            if not isinstance(crudo, dict):
                raise TypeError(TX.t("ejercicios.no_objeto_json"))
            self.ex.carga(crudo)
        except (ValueError, TypeError, AcademicCoreError) as e:
            self.enunciado.setText("✘ " + _msg(e))
            return None
        self._mostrar_ejercicio(crudo)
        return crudo

    def _banco(self) -> None:                          # pragma: no cover - diálogo
        ruta, _ = QFileDialog.getOpenFileName(self, TX.t("ejercicios.abrir_ejercicio"), "",
                                              TX.t("ejercicios.ejercicio_json_todos"))
        if ruta:
            with open(ruta, "rb") as fh:
                datos = fh.read(MAX_FICHERO + 1)
            if len(datos) > MAX_FICHERO:
                self.enunciado.setText(TX.t("ejercicios.fichero_demasiado_grande"))
                return
            self.abrir_ejercicio(datos.decode("utf-8", errors="replace"))

    def corregir(self, texto: str | None = None) -> dict | None:
        if self.ejercicio is None:
            return None
        if self.ejercicio.get("entrega", "circuito") == "expresion":
            entrega = self.respuesta.text() if texto is None else texto
        else:
            entrega = self._diseno()
        try:
            r = (self.ex.corrige_entregado(ALUMNO, self.ejercicio, entrega, self.nivel_pista)
                 if self._entregado else self.ex.corrige_suelto(ALUMNO, self.ejercicio, entrega, self.nivel_pista))
        except AcademicCoreError as e:
            self.resultado.setPlainText("✘ " + _msg(e))
            return None
        self.correccion = r
        self._intento += 1
        v = r["veredicto"]
        lin = [TX.tr(_VEREDICTO[v]) if v in _VEREDICTO else v, r["mensaje"]]
        cx = r["contraejemplo"]
        if cx and "secuencia" in cx:                      # secuencial
            lin.append(TX.t("ejercicios.secuencia", v=' '.join(cx['secuencia']) or '(ninguna)'))
            lin.append(TX.t("ejercicios.salidas_esperadas", v=' '.join(cx['esperado'])))
            lin.append(TX.t("ejercicios.salidas_tu_circuito", v=' '.join(cx['dado'])))
        elif cx:
            ent = ", ".join(f"{k}={v}" for k, v in cx["entradas"].items())
            lin.append(TX.t("ejercicios.contraejemplo_da_deberia_dar", ent=ent, v=cx['salida'], v2=cx['dado'], v3=cx['esperado']))
        lin += [f"• {TX.mensaje(i)}" for i in r["incumplimientos"]]
        m = r["medidas"]
        if "biestables" in m:
            lin.append(TX.t("ejercicios.biestables_puertas", v=m['biestables'], v2=m['puertas']))
        elif self.ejercicio.get("entrega", "circuito") == "circuito":
            lin.append(TX.t("ejercicios.puertas_fan_in_max", v=m['puertas'], v2=m['fan_in_max'], v3=m['niveles']))
        else:
            lin.append(TX.t("ejercicios.literales_terminos", v=m['literales'], v2=m['terminos']))
        self.resultado.setPlainText("\n".join(TX.mensaje(x) for x in lin if x))
        self._registrar(entrega)
        return r

    def _registrar(self, entrega) -> None:
        if self._maestria is None or self.correccion["veredicto"] in ("ilegible",
                                                                      "sin_verificar"):
            return
        try:
            ev = self.ex.evidencia(self.ejercicio, entrega, student_id=ALUMNO,
                                   session_id=self._sesion,
                                   assessment_id=f"digital:{self.ejercicio.get('id', '')}",
                                   attempt_number=self._intento, pista=self.nivel_pista)
            self._maestria(ev)
        except AcademicCoreError as e:                  # la maestría nunca rompe la vista
            self.resultado.appendPlainText(TX.t("ejercicios.maestria_no_actualizada", v=_msg(e)))

    def pista(self) -> str | None:
        """La siguiente pista (de la última corrección; sin corrección, la de una entrega
        vacía no existe, así que se dice que se corrija antes)."""
        if self.correccion is None:
            self.resultado.setPlainText(TX.t("ejercicios.corrige_primero_pistas_salen"))
            return None
        pistas = self.correccion["pistas"]
        if not pistas:
            return None
        self.nivel_pista = min(self.nivel_pista + 1, len(pistas), 3)
        texto = pistas[self.nivel_pista - 1]
        self.resultado.appendPlainText(TX.t("ejercicios.pista_2", nivel_pista=self.nivel_pista, texto=texto))
        return texto

    def ver_solucion(self):
        if self.ejercicio is None or not self.ejercicio.get("solucion"):
            return None
        self.nivel_pista = 3
        sol = self.ejercicio["solucion"]
        pasos = "\n".join(f"  {p}" for p in sol.get("pasos", []))
        ecs = "\n".join(f"  {k} = {v}" for k, v in sol.get("ecuaciones", {}).items())
        self.resultado.appendPlainText(TX.t("ejercicios.solucion", v=sol.get('expresion', ''), pasos=pasos)
                                       + (TX.t("ejercicios.ecuaciones", ecs=ecs) if ecs else ""))
        if sol.get("circuito") or sol.get("diseno"):
            d = self.ex.solucion_como_diseno(self.ejercicio)
            self.abrir_en_editor.emit(d)
            return d
        return sol.get("expresion")

    # -- proyectos --------------------------------------------------------------------------
    def _hecho(self, texto: str) -> None:
        self.estado.setText("✔ " + texto)

    def _fallo(self, e: Exception) -> None:
        self.estado.setText("✘ " + _msg(e))

    def _p(self) -> str:
        return self.proyecto.currentText()

    def refrescar(self, elegir: str | None = None) -> None:
        if self.proy is None:
            return
        actual = elegir or self._p()
        self.proyecto.blockSignals(True)
        self.proyecto.clear()
        for p in self.proy.proyectos():
            self.proyecto.addItem(p["name"])
        i = self.proyecto.findText(actual)
        self.proyecto.setCurrentIndex(max(i, 0))
        self.proyecto.blockSignals(False)
        self.disenos.clear()
        if self._p():
            for n in self.proy.disenos(self._p()):
                self.disenos.addItem(n)
            for n in self.proy.borrados_recuperables(self._p()):
                it = QListWidgetItem(TX.t("ejercicios.borrado_2", n=n))
                it.setData(256, n)
                self.disenos.addItem(it)
        self._lista_contenidos()
        self._versiones()

    def _elegido(self) -> None:
        it = self.disenos.currentItem()
        if it is not None:
            self.nombre.setText(it.data(256) or it.text())
        self._versiones()

    def _versiones(self) -> None:
        self.versiones.clear()
        n = self.nombre.text().strip()
        if self.proy is None or not self._p() or not n:
            return
        for v in self.proy.versiones(self._p(), n):
            it = QListWidgetItem(f"v{v.version} · {TX.mensaje(v.etiqueta)} · {v.creado[:19]}"
                                 + (f" · {TX.mensaje(v.nota)}" if v.nota else ""))
            it.setData(256, v.version)
            self.versiones.addItem(it)

    def _version_elegida(self) -> int | None:
        it = self.versiones.currentItem()
        return it.data(256) if it is not None else None

    def nuevo_proyecto(self, nombre: str) -> bool:
        try:
            n = self.proy.crea_proyecto(nombre)
        except AcademicCoreError as e:
            self._fallo(e)
            return False
        self.refrescar(n)
        self._hecho(TX.t("ejercicios.proyecto_creado", n=n))
        return True

    def guardar(self, nombre: str | None = None, nota: str | None = None) -> int | None:
        nombre = self.nombre.text() if nombre is None else nombre
        nota = self.nota.text() if nota is None else nota
        try:
            v = self.proy.guarda(self._p(), nombre, self._diseno(), nota=nota)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.nombre.setText(nombre.strip())
        self.nota.clear()
        self.refrescar()
        self._hecho(TX.t("ejercicios.guardado_como_version", v=v) if v else TX.t("ejercicios.guardado_sin_cambios_no"))
        return v

    def autoguardar(self) -> int | None:
        if self.proy is None or not self._p() or not self.nombre.text().strip():
            return None
        try:
            v = self.proy.autoguarda(self._p(), self.nombre.text(), self._diseno())
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        if v:
            self._versiones()
        return v

    def abrir(self, nombre: str | None = None):
        nombre = self.nombre.text() if nombre is None else nombre
        try:
            d = self.proy.abre(self._p(), nombre)
            crudo = self.proy.ejercicio(self._p(), nombre)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.nombre.setText(nombre)
        self._versiones()
        if crudo is not None:
            self._mostrar_ejercicio(crudo)
        self.abrir_en_editor.emit(d)
        self._hecho(TX.t("ejercicios.abierto_editor", nombre=nombre))
        return d

    def abrir_version(self, n: int | None = None):
        n = self._version_elegida() if n is None else n
        if n is None:
            return None
        try:
            d = self.proy.abre_version(self._p(), self.nombre.text(), n)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.abrir_en_editor.emit(d)
        self._hecho(TX.t("ejercicios.version_abierta_editor_no", n=n))
        return d

    def restaurar(self, n: int | None = None) -> int | None:
        n = self._version_elegida() if n is None else n
        if n is None:
            return None
        try:
            v = self.proy.restaura(self._p(), self.nombre.text(), n)
            d = self.proy.abre(self._p(), self.nombre.text())
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.abrir_en_editor.emit(d)
        self._versiones()
        self._hecho(TX.t("ejercicios.version_restaurada_queda_como", n=n, v=v))
        return v

    def comparar(self, n: int | None = None):
        n = self._version_elegida() if n is None else n
        if n is None:
            return None
        try:
            c = self.proy.compara(self._p(), self.nombre.text(), n)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        lin = [TX.t("ejercicios.version_frente_estado_guardado", n=n)]
        if c.iguales:
            lin.append(TX.t("ejercicios.sin_cambios_esquema"))
        lin += [TX.t("ejercicios.elemento", x=x) for x in c.elementos_anadidos]
        lin += [TX.t("ejercicios.elemento_2", x=x) for x in c.elementos_quitados]
        lin += [f"  ~ {x}: {', '.join(campos)}" for x, campos in c.elementos_cambiados]
        lin += [TX.t("ejercicios.cable", s=s, d=d, p=p) for s, d, p in c.cables_anadidos]
        lin += [TX.t("ejercicios.cable_2", s=s, d=d, p=p) for s, d, p in c.cables_quitados]
        if c.funcional == "equivalentes":
            lin.append(TX.t("ejercicios.funcion_equivalentes", metodo=TX.mensaje(c.metodo)))
        elif c.funcional == "distintos":
            env, dif = c.contraejemplo
            ent = ", ".join(f"{k}={v}" for k, v in env)
            lin.append(TX.t("ejercicios.funcion_distintas", ent=ent) +
                       "; ".join(f"{s} {a}→{b}" for s, a, b in dif))
        else:
            lin.append(TX.t("ejercicios.funcion_sin_verificar", motivo=TX.mensaje(c.motivo)))
        self.comparacion.setPlainText("\n".join(lin))
        return c

    def diferencias_en_lienzo(self, n: int | None = None, lado: str = "despues"):
        """Diferencia **visual**: abre en el editor el estado guardado actual (``despues``)
        o la versión ``n`` (``antes``) y marca en el lienzo, con el color de aviso, lo
        añadido o cambiado (o lo quitado o cambiado) y el destino de los cables nuevos (o
        quitados). Devuelve los ids marcados."""
        n = self._version_elegida() if n is None else n
        if n is None or self.proy is None:
            return None
        c = self.comparar(n)
        if c is None:
            return None
        try:
            d = self.proy.abre(self._p(), self.nombre.text()) if lado == "despues" else \
                self.proy.abre_version(self._p(), self.nombre.text(), n)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        cambiados = [x for x, _campos in c.elementos_cambiados]
        if lado == "despues":
            ids = [*c.elementos_anadidos, *cambiados, *(dd for _s, dd, _p in c.cables_anadidos)]
        else:
            ids = [*c.elementos_quitados, *cambiados, *(dd for _s, dd, _p in c.cables_quitados)]
        marcados = sorted({i for i in ids if i in d.elements})
        self.abrir_en_editor.emit(d)
        if self._resaltar is not None:
            self._resaltar(marcados)
        que = "actual" if lado == "despues" else TX.t("ejercicios.version_2", n=n)
        self._hecho(TX.t("ejercicios.editor_elemento_s_marcados", que=que, v=len(marcados))
                    if marcados else TX.t("ejercicios.editor_nada_marcar", que=que))
        return marcados

    # -- otros contenidos ---------------------------------------------------------------------
    def _lista_contenidos(self) -> None:
        self.contenidos.clear()
        if self.proy is None or not self._p():
            return
        for t, n in self.proy.contenidos(self._p()):
            it = QListWidgetItem(f"{_tipo(t)} · {n}")
            it.setData(256, (t, n))
            self.contenidos.addItem(it)

    def _contenido_elegido(self) -> None:
        it = self.contenidos.currentItem()
        if it is not None:
            t, n = it.data(256)
            self.tipo_contenido.setCurrentIndex(self.tipo_contenido.findData(t))
            self.nombre_contenido.setText(n)

    def _tipo_nombre(self, tipo, nombre):
        return (tipo or self.tipo_contenido.currentData(),
                (nombre if nombre is not None else self.nombre_contenido.text()).strip())

    def guardar_contenido(self, tipo: str | None = None, nombre: str | None = None,
                          texto: str | None = None) -> bool:
        tipo, nombre = self._tipo_nombre(tipo, nombre)
        texto = self.texto_contenido.toPlainText() if texto is None else texto
        try:
            if tipo in ("expresion", "fsm"):
                valor = texto
            else:
                try:
                    valor = json_seguro.cargar(texto)
                except ValueError as e:
                    raise ValidationError("INVALID_INPUT: " + TX.t("ejercicios.invalid_input_json_no", e=e)) from None
            self.proy.guarda_contenido(self._p(), tipo, nombre, valor)
        except AcademicCoreError as e:
            self._fallo(e)
            return False
        self._lista_contenidos()
        self._hecho(TX.t("ejercicios.guardado", tipo=tipo, nombre=nombre))
        return True

    def abrir_contenido(self, tipo: str | None = None, nombre: str | None = None):
        tipo, nombre = self._tipo_nombre(tipo, nombre)
        try:
            v = self.proy.abre_contenido(self._p(), tipo, nombre)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        if tipo == "expresion":
            self.texto_contenido.setPlainText(v)
        elif tipo == "fsm":
            self.texto_contenido.setPlainText(v.a_json())
            self.abrir_fsm.emit(v)
        else:
            self.texto_contenido.setPlainText(json.dumps(v, ensure_ascii=False, indent=1))
        self._hecho(TX.t("ejercicios.abierto", tipo=tipo, nombre=nombre))
        return v

    def borrar_contenido(self, tipo: str | None = None, nombre: str | None = None) -> bool:
        tipo, nombre = self._tipo_nombre(tipo, nombre)
        return self._accion(lambda: self.proy.borra_contenido(self._p(), tipo, nombre),
                            TX.t("ejercicios.borrado", tipo=tipo, nombre=nombre))

    def guardar_fsm_actual(self, nombre: str | None = None) -> bool:
        if self._fsm is None:
            return False
        _t, nombre = self._tipo_nombre("fsm", nombre)
        return self.guardar_contenido("fsm", nombre, self._fsm().a_json())

    def probar_banco(self, banco: str | None = None, diseno: str | None = None):
        _t, banco = self._tipo_nombre("banco_pruebas", banco)
        diseno = diseno or self.nombre.text()
        try:
            r = self.proy.prueba(self._p(), banco, diseno)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.comparacion.setPlainText(TX.t("ejercicios.banco_sobre", banco=banco, diseno=diseno,
                                           sello=TX.mensaje(r.sello)) + TX.mensaje(r.tabla()))
        self._hecho(TX.mensaje(r.sello))
        return r

    def guardar_informe(self, formato: str = "md"):
        try:
            n = self.proy.guarda_informe(self._p(), self.nombre.text(), formato, texto_de=TX.mensaje)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self._lista_contenidos()
        self._hecho(TX.t("ejercicios.informe_guardado", n=n))
        return n

    def recalcular(self, nombre: str | None = None):
        _t, nombre = self._tipo_nombre("calculadora", nombre)
        try:
            r = self.proy.recalcula(self._p(), nombre, self.nombre.text() or None)
        except AcademicCoreError as e:
            self._fallo(e)
            return None
        self.comparacion.setPlainText(f"{TX.mensaje(r.titulo)}\n= {TX.mensaje(r.valor)}\n\n" + "\n".join(TX.mensaje(p) for p in r.pasos))
        self._hecho(f"{r.titulo} = {r.valor}")
        return r

    def _accion(self, f, texto: str) -> bool:
        try:
            f()
        except AcademicCoreError as e:
            self._fallo(e)
            return False
        self.refrescar()
        self._hecho(texto)
        return True

    def borrar(self) -> bool:
        n = self.nombre.text()
        return self._accion(lambda: self.proy.borra(self._p(), n),
                            TX.t("ejercicios.borrado_puede_recuperar", n=n))

    def recuperar(self, nombre: str) -> bool:
        return self._accion(lambda: self.proy.recupera(self._p(), nombre),
                            TX.t("ejercicios.recuperado", nombre=nombre))

    def duplicar(self, nuevo: str) -> bool:
        n = self.nombre.text()
        return self._accion(lambda: self.proy.duplica(self._p(), n, nuevo),
                            TX.t("ejercicios.duplicado_como", n=n, nuevo=nuevo))

    def renombrar(self, nuevo: str) -> bool:
        n = self.nombre.text()
        ok = self._accion(lambda: self.proy.renombra(self._p(), n, nuevo),
                          TX.t("ejercicios.ahora_llama", n=n, nuevo=nuevo))
        if ok:
            self.nombre.setText(nuevo.strip())
            self._versiones()
        return ok

    def mover(self, destino: str) -> bool:
        n = self.nombre.text()
        return self._accion(lambda: self.proy.mueve(self._p(), n, destino.strip()),
                            TX.t("ejercicios.movido", n=n, destino=destino))

    def asociar(self) -> bool:
        if self.ejercicio is None:
            self.estado.setText(TX.t("ejercicios.no_hay_ejercicio_abierto"))
            return False
        n = self.nombre.text()
        return self._accion(lambda: self.proy.asocia_ejercicio(self._p(), n, self.ejercicio),
                            TX.t("ejercicios.ejercicio_asociado", n=n))
