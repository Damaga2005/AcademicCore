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
from academic_core.application.digital_proyectos import DigitalProjectsService
from academic_core.errors import AcademicCoreError

ALUMNO = "alumno"
AUTOGUARDADO_MS = 60_000
MAX_FICHERO = 2_000_000
_VEREDICTO = {"correcto": "✔ Correcto", "incorrecto": "✘ Incorrecto",
              "incumple": "✘ Hace la función pero incumple", "ilegible": "✘ No se puede corregir",
              "sin_verificar": "⚠ Sin verificar"}


def _msg(exc: Exception) -> str:
    texto = getattr(exc, "message", None) or str(exc)
    return texto.split(": ", 1)[-1]


class DigitalEjerciciosView(QWidget):
    #: un circuito (solución o versión guardada) que pasa al editor
    abrir_en_editor = Signal(object)

    def __init__(self, parent=None, diseno=None, repo=None, maestria=None, academic=None,
                 proyectos=None, ejercicios=None):
        """``diseno``: callable → ``DigitalDesign`` del editor. ``proyectos``: el
        ``DigitalProjectsService`` (o ``repo``, su repositorio; sin ninguno, la parte de
        proyectos queda desactivada). ``ejercicios``: el ``DigitalExercisesService`` (con
        repositorio de entregados, «siguiente nuevo» y «según mis resultados» funcionan).
        ``maestria``: callable(AttemptEvidence) que la aplica (opcional)."""
        super().__init__(parent)
        self._diseno = diseno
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
        li.addWidget(QLabel("<b>Ejercicio</b>"))
        f = QHBoxLayout()
        self.plantilla = QComboBox()
        for k, t in self.ex.plantillas():
            self.plantilla.addItem(t, k)
        self.plantilla.setAccessibleName("Plantilla del ejercicio")
        self.nivel = QSpinBox()
        self.nivel.setRange(1, 3)
        self.nivel.setPrefix("nivel ")
        self.nivel.setToolTip("1: tres variables; 2: cuatro; 3: cuatro con indiferentes")
        self.semilla = QLineEdit("1")
        self.semilla.setAccessibleName("Semilla")
        self.semilla.setToolTip("La misma semilla da siempre el mismo ejercicio")
        self.btn_generar = QPushButton("Generar")
        self.btn_banco = QPushButton("Abrir del banco…")
        for w in (self.plantilla, self.nivel, self.semilla, self.btn_generar, self.btn_banco):
            f.addWidget(w)
        li.addLayout(f)
        f1 = QHBoxLayout()
        self.btn_nuevo_ej = QPushButton("Siguiente nuevo")
        self.btn_nuevo_ej.setToolTip("Uno de la plantilla y el nivel elegidos que no hayas "
                                     "recibido ya")
        self.btn_adaptado = QPushButton("Siguiente según mis resultados")
        for w in (self.btn_nuevo_ej, self.btn_adaptado):
            w.setEnabled(self.ex.repo is not None)
            f1.addWidget(w)
        li.addLayout(f1)
        self.enunciado = QLabel("Genera un ejercicio o abre uno del banco.")
        self.enunciado.setWordWrap(True)
        li.addWidget(self.enunciado)
        self.respuesta = QLineEdit()
        self.respuesta.setPlaceholderText("Tu expresión, p. ej. A*B' + C")
        self.respuesta.setAccessibleName("Respuesta")
        li.addWidget(self.respuesta)
        f2 = QHBoxLayout()
        self.btn_corregir = QPushButton("Corregir")
        self.btn_pista = QPushButton("Pista")
        self.btn_solucion = QPushButton("Ver solución")
        for w in (self.btn_corregir, self.btn_pista, self.btn_solucion):
            w.setEnabled(False)
            f2.addWidget(w)
        li.addLayout(f2)
        self.resultado = QPlainTextEdit()
        self.resultado.setReadOnly(True)
        self.resultado.setFont(mono)
        self.resultado.setAccessibleName("Resultado de la corrección")
        li.addWidget(self.resultado, 1)
        split.addWidget(izq)

        # -- proyectos ---------------------------------------------------------------------
        der = QWidget()
        ld = QVBoxLayout(der)
        ld.addWidget(QLabel("<b>Proyectos</b>"))
        f3 = QHBoxLayout()
        self.proyecto = QComboBox()
        self.proyecto.setAccessibleName("Proyecto")
        self.nuevo_nombre = QLineEdit()
        self.nuevo_nombre.setPlaceholderText("nombre nuevo")
        self.btn_nuevo = QPushButton("Nuevo proyecto")
        for w in (self.proyecto, self.nuevo_nombre, self.btn_nuevo):
            f3.addWidget(w)
        ld.addLayout(f3)
        self.disenos = QListWidget()
        self.disenos.setAccessibleName("Diseños del proyecto")
        ld.addWidget(self.disenos)
        f4 = QHBoxLayout()
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("nombre del diseño")
        self.nota = QLineEdit()
        self.nota.setPlaceholderText("nota de la versión (opcional)")
        self.btn_guardar = QPushButton("Guardar versión")
        for w in (self.nombre, self.nota, self.btn_guardar):
            f4.addWidget(w)
        ld.addLayout(f4)
        f5 = QHBoxLayout()
        self.btn_abrir = QPushButton("Abrir")
        self.btn_duplicar = QPushButton("Duplicar")
        self.btn_renombrar = QPushButton("Renombrar")
        self.btn_mover = QPushButton("Mover")
        self.btn_borrar = QPushButton("Borrar")
        self.btn_recuperar = QPushButton("Recuperar")
        self.btn_asociar = QPushButton("Asociar ejercicio")
        for w in (self.btn_abrir, self.btn_duplicar, self.btn_renombrar, self.btn_mover,
                  self.btn_borrar, self.btn_recuperar, self.btn_asociar):
            f5.addWidget(w)
        ld.addLayout(f5)
        self.versiones = QListWidget()
        self.versiones.setAccessibleName("Versiones del diseño")
        ld.addWidget(self.versiones)
        f6 = QHBoxLayout()
        self.btn_ver_version = QPushButton("Abrir versión")
        self.btn_restaurar = QPushButton("Restaurar")
        self.btn_comparar = QPushButton("Comparar con el actual")
        for w in (self.btn_ver_version, self.btn_restaurar, self.btn_comparar):
            f6.addWidget(w)
        ld.addLayout(f6)
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        ld.addWidget(self.estado)
        self.comparacion = QPlainTextEdit()
        self.comparacion.setReadOnly(True)
        self.comparacion.setFont(mono)
        ld.addWidget(self.comparacion, 1)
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
        self.btn_corregir.setText("Corregir" if es_texto else "Corregir el circuito del editor")
        enun = crudo.get("enunciado") or f"Ejercicio {crudo.get('id', '')}"
        self.enunciado.setText(enun)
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
        self.enunciado.setText(f"({r['motivo']}) " + self.enunciado.text())
        return r

    def abrir_ejercicio(self, texto: str) -> dict | None:
        """Un ejercicio del banco (JSON ``digital-exercise/1``), validado antes de abrirlo."""
        try:
            crudo = json.loads(texto)
            if not isinstance(crudo, dict):
                raise TypeError("no es un objeto JSON")
            self.ex.carga(crudo)
        except (ValueError, TypeError, AcademicCoreError) as e:
            self.enunciado.setText("✘ " + _msg(e))
            return None
        self._mostrar_ejercicio(crudo)
        return crudo

    def _banco(self) -> None:                          # pragma: no cover - diálogo
        ruta, _ = QFileDialog.getOpenFileName(self, "Abrir ejercicio", "",
                                              "Ejercicio (*.json);;Todos (*)")
        if ruta:
            with open(ruta, "rb") as fh:
                datos = fh.read(MAX_FICHERO + 1)
            if len(datos) > MAX_FICHERO:
                self.enunciado.setText("✘ fichero demasiado grande")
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
                 if self._entregado else self.ex.corrige(self.ejercicio, entrega))
        except AcademicCoreError as e:
            self.resultado.setPlainText("✘ " + _msg(e))
            return None
        self.correccion = r
        self._intento += 1
        lin = [_VEREDICTO.get(r["veredicto"], r["veredicto"]), r["mensaje"]]
        cx = r["contraejemplo"]
        if cx and "secuencia" in cx:                      # secuencial
            lin.append(f"Secuencia: {' '.join(cx['secuencia']) or '(ninguna)'}")
            lin.append(f"Salidas esperadas: {' '.join(cx['esperado'])}")
            lin.append(f"Salidas de tu circuito: {' '.join(cx['dado'])}")
        elif cx:
            ent = ", ".join(f"{k}={v}" for k, v in cx["entradas"].items())
            lin.append(f"Contraejemplo: {ent} → {cx['salida']} da {cx['dado']}, "
                       f"debería dar {cx['esperado']}")
        lin += [f"• {i}" for i in r["incumplimientos"]]
        m = r["medidas"]
        if "biestables" in m:
            lin.append(f"Biestables {m['biestables']}, puertas {m['puertas']}")
        elif self.ejercicio.get("entrega", "circuito") == "circuito":
            lin.append(f"Puertas {m['puertas']}, fan-in máx. {m['fan_in_max']}, "
                       f"niveles {m['niveles']}")
        else:
            lin.append(f"Literales {m['literales']}, términos {m['terminos']}")
        self.resultado.setPlainText("\n".join(x for x in lin if x))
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
            self.resultado.appendPlainText(f"(maestría no actualizada: {_msg(e)})")

    def pista(self) -> str | None:
        """La siguiente pista (de la última corrección; sin corrección, la de una entrega
        vacía no existe, así que se dice que se corrija antes)."""
        if self.correccion is None:
            self.resultado.setPlainText("Corrige primero: las pistas salen de tu entrega.")
            return None
        pistas = self.correccion["pistas"]
        if not pistas:
            return None
        self.nivel_pista = min(self.nivel_pista + 1, len(pistas), 3)
        texto = pistas[self.nivel_pista - 1]
        self.resultado.appendPlainText(f"Pista {self.nivel_pista}: {texto}")
        return texto

    def ver_solucion(self):
        if self.ejercicio is None or not self.ejercicio.get("solucion"):
            return None
        self.nivel_pista = 3
        sol = self.ejercicio["solucion"]
        pasos = "\n".join(f"  {p}" for p in sol.get("pasos", []))
        ecs = "\n".join(f"  {k} = {v}" for k, v in sol.get("ecuaciones", {}).items())
        self.resultado.appendPlainText(f"Solución: {sol.get('expresion', '')}\n{pasos}"
                                       + (f"\nEcuaciones:\n{ecs}" if ecs else ""))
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
                it = QListWidgetItem(f"{n} (borrado)")
                it.setData(256, n)
                self.disenos.addItem(it)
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
            it = QListWidgetItem(f"v{v.version} · {v.etiqueta} · {v.creado[:19]}"
                                 + (f" · {v.nota}" if v.nota else ""))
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
        self._hecho(f"proyecto {n} creado")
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
        self._hecho(f"guardado como versión {v}" if v else "guardado (sin cambios: no hay "
                    "versión nueva)")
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
        self._hecho(f"{nombre} abierto en el editor")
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
        self._hecho(f"versión {n} abierta en el editor (no se guarda hasta que la guardes)")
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
        self._hecho(f"versión {n} restaurada (queda como versión {v})")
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
        lin = [f"Versión {n} frente al estado guardado actual:"]
        if c.iguales:
            lin.append("  sin cambios en el esquema")
        lin += [f"  + elemento {x}" for x in c.elementos_anadidos]
        lin += [f"  − elemento {x}" for x in c.elementos_quitados]
        lin += [f"  ~ {x}: {', '.join(campos)}" for x, campos in c.elementos_cambiados]
        lin += [f"  + cable {s} → {d}.{p}" for s, d, p in c.cables_anadidos]
        lin += [f"  − cable {s} → {d}.{p}" for s, d, p in c.cables_quitados]
        if c.funcional == "equivalentes":
            lin.append("Función: equivalentes (tabla completa)")
        elif c.funcional == "distintos":
            env, dif = c.contraejemplo
            ent = ", ".join(f"{k}={v}" for k, v in env)
            lin.append(f"Función: distintas; con {ent}: " +
                       "; ".join(f"{s} {a}→{b}" for s, a, b in dif))
        else:
            lin.append(f"Función: sin verificar ({c.motivo})")
        self.comparacion.setPlainText("\n".join(lin))
        return c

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
                            f"{n} borrado (se puede recuperar)")

    def recuperar(self, nombre: str) -> bool:
        return self._accion(lambda: self.proy.recupera(self._p(), nombre),
                            f"{nombre} recuperado")

    def duplicar(self, nuevo: str) -> bool:
        n = self.nombre.text()
        return self._accion(lambda: self.proy.duplica(self._p(), n, nuevo),
                            f"{n} duplicado como {nuevo}")

    def renombrar(self, nuevo: str) -> bool:
        n = self.nombre.text()
        ok = self._accion(lambda: self.proy.renombra(self._p(), n, nuevo),
                          f"{n} ahora se llama {nuevo}")
        if ok:
            self.nombre.setText(nuevo.strip())
            self._versiones()
        return ok

    def mover(self, destino: str) -> bool:
        n = self.nombre.text()
        return self._accion(lambda: self.proy.mueve(self._p(), n, destino.strip()),
                            f"{n} movido a {destino}")

    def asociar(self) -> bool:
        if self.ejercicio is None:
            self.estado.setText("✘ no hay ejercicio abierto")
            return False
        n = self.nombre.text()
        return self._accion(lambda: self.proy.asocia_ejercicio(self._p(), n, self.ejercicio),
                            f"ejercicio asociado a {n}")
