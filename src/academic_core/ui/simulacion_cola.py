# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2/§8.14: la cola de simulaciones en pantalla.

`PanelCola` es la cara de `application.simulacion_cola.ColaSimulacion`:

* **encolar** una simulación de `corre` (OP, DC, TRAN, MC) sobre el circuito
  que da quien lo aloja (`circuito(tipo)`), con sus parámetros en JSON;
* la **tabla** de trabajos (estado, progreso, código) se refresca con un
  `QTimer` en el hilo de la UI: los widgets no se tocan nunca desde el hilo
  de la cola (solo se leen copias de `ColaSimulacion.estado`);
* **resultado parcial** del trabajo elegido mientras corre o tras cortarse
  (trozos del transitorio, muestras de Monte Carlo);
* **cancelar**, **reanudar** (un trabajo cancelado o con el plazo agotado
  sigue por donde iba) y **arreglar**: la lista de arreglos que propone el
  error (`sim_arreglos.describe`); el usuario elige uno y se encola el
  circuito/análisis cambiado. Nunca se aplica ninguno solo.

Los errores llegan como código estable y mensaje (sin traza de pila).
"""

from __future__ import annotations

import json

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from academic_core.application.plazo import MAX_OPERACION_S

TIPOS = ("OP", "DC", "TRAN", "MC")
COLUMNAS = ("trabajo", "análisis", "estado", "progreso", "código")
#: plazo por defecto de cada trabajo (s); se puede reanudar si se agota.
#: CI-16 E10 (2026-11-23): 120 → 60, el tope de §19.2 (`application.plazo.MAX_OPERACION_S`)
PLAZO_S = MAX_OPERACION_S


def plantilla(tipo: str, circuito) -> dict:
    """Parámetros de partida para `tipo` en este circuito (fuente y nodo de salida)."""
    fuentes = [c.ref for c in circuito.components if c.type.upper() in ("V", "I")] \
        if circuito is not None else []
    redes = sorted(n for n in (circuito.nets if circuito is not None else ())
                   if str(n).upper() not in ("0", "GND"))
    salida = redes[-1] if redes else "out"
    fuente = fuentes[0] if fuentes else "V1"
    resistencias = [c.ref for c in circuito.components if c.type.upper() == "R"] \
        if circuito is not None else []
    if tipo == "DC":
        return {"barre": fuente, "desde": 0, "hasta": 5, "paso": 1, "mira": [salida]}
    if tipo == "TRAN":
        return {"mira": salida, "tstop": "0.001"}
    if tipo == "MC":
        r = resistencias[0] if resistencias else "R1"
        return {"vars": {r: {"tipo": "triangular", "min": 900, "moda": 1000, "max": 1100}},
                "n": 200, "semilla": 1, "mira": [salida]}
    return {}


class PanelCola(QWidget):
    def __init__(self, circuito, parent=None, plazo_s: float = PLAZO_S, intervalo_ms: int = 100):
        super().__init__(parent)
        from academic_core.application.simulacion_cola import ColaSimulacion
        self._circuito = circuito                  # callable(tipo) -> Circuit
        self.plazo_s = plazo_s
        self.cola = ColaSimulacion()
        self._ids: list[str] = []
        self._ultimo_estado: dict = {}

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        self.tipo = QComboBox()
        self.tipo.addItems(TIPOS)
        self.tipo.setAccessibleName("Análisis de la cola")
        self.params = QLineEdit()
        self.params.setAccessibleName("Parámetros (JSON)")
        self.params.setToolTip("Parámetros del análisis de colas, como objeto JSON")
        form.addRow("Análisis", self.tipo)
        form.addRow("Parámetros (JSON)", self.params)
        raiz.addLayout(form)

        botones = QHBoxLayout()
        self.btn_encolar = QPushButton("Encolar")
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_reanudar = QPushButton("Reanudar")
        for b, t in ((self.btn_encolar, "Añade la simulación a la cola (corre en otro hilo)"),
                     (self.btn_cancelar, "Pide parar el trabajo elegido"),
                     (self.btn_reanudar, "Sigue un trabajo cancelado o sin plazo por donde iba")):
            b.setToolTip(t)
            botones.addWidget(b)
        raiz.addLayout(botones)

        self.tabla = QTableWidget(0, len(COLUMNAS))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(COLUMNAS)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setAccessibleName("Trabajos de simulación")
        raiz.addWidget(self.tabla)

        self.parcial = QLabel("")
        self.parcial.setAccessibleName("Resultado parcial")
        self.parcial.setWordWrap(True)
        raiz.addWidget(self.parcial)
        self.mensaje = QLabel("")
        self.mensaje.setAccessibleName("Mensaje del trabajo")
        self.mensaje.setWordWrap(True)
        raiz.addWidget(self.mensaje)

        fila = QHBoxLayout()
        self.arreglos = QComboBox()
        self.arreglos.setAccessibleName("Arreglos propuestos")
        self.btn_arreglar = QPushButton("Arreglar")
        self.btn_arreglar.setToolTip("Aplica el arreglo elegido y vuelve a encolar (§8.14)")
        fila.addWidget(self.arreglos, 1)
        fila.addWidget(self.btn_arreglar)
        raiz.addLayout(fila)

        self.tipo.currentTextChanged.connect(self.rellena_parametros)
        self.btn_encolar.clicked.connect(self.encola)
        self.btn_cancelar.clicked.connect(self.cancela)
        self.btn_reanudar.clicked.connect(self.reanuda)
        self.btn_arreglar.clicked.connect(self.arregla)
        self.tabla.itemSelectionChanged.connect(self.refresca)
        self.temporizador = QTimer(self)
        self.temporizador.setInterval(intervalo_ms)
        self.temporizador.timeout.connect(self.refresca)
        self.temporizador.start()
        self.rellena_parametros()
        self.refresca()

    # ------------------------------------------------------------ acciones --
    def rellena_parametros(self, *_a) -> None:
        try:
            c = self._circuito(self.tipo.currentText())
        except Exception:                       # noqa: BLE001 — sin circuito: plantilla vacía
            c = None
        self.params.setText(json.dumps(plantilla(self.tipo.currentText(), c),
                                       ensure_ascii=False))

    def _avisa(self, texto: str) -> None:
        self.mensaje.setText(texto)

    def encola(self) -> str | None:
        from academic_core.domain.circuits.circuits.simulacion import Analisis
        try:
            params = json.loads(self.params.text() or "{}")
            if not isinstance(params, dict):
                raise ValueError("los parámetros tienen que ser un objeto JSON")
            analisis = Analisis(self.tipo.currentText(), params)
            circuito = self._circuito(self.tipo.currentText())
            if circuito is None:
                raise ValueError("no hay circuito")
        except Exception as exc:                # noqa: BLE001 — se dice, sin traza
            self._avisa(f"no se encola: {exc}")
            return None
        return self._anade(self.cola.encola(circuito, analisis, self.plazo_s))

    def _anade(self, tid: str) -> str:
        self._ids.append(tid)
        self.refresca()
        self.tabla.selectRow(len(self._ids) - 1)
        return tid

    def elegido(self) -> str | None:
        filas = self.tabla.selectionModel().selectedRows() if self.tabla.selectionModel() else []
        if not filas:
            return None
        i = filas[0].row()
        return self._ids[i] if 0 <= i < len(self._ids) else None

    def cancela(self) -> None:
        tid = self.elegido()
        if tid is not None:
            self.cola.cancela(tid)
            self.refresca()

    def reanuda(self) -> str | None:
        tid = self.elegido()
        if tid is None:
            return None
        try:
            nuevo = self.cola.reanuda(tid, self.plazo_s)
        except ValueError as exc:
            self._avisa(str(exc))
            return None
        return self._anade(nuevo)

    def arregla(self) -> str | None:
        tid = self.elegido()
        k = self.arreglos.currentIndex()
        if tid is None or k < 0:
            return None
        try:
            nuevo = self.cola.arregla(tid, k, self.plazo_s)
        except Exception as exc:                # noqa: BLE001 — se dice, sin traza
            self._avisa(f"no se pudo arreglar: {exc}")
            return None
        return self._anade(nuevo)

    # ------------------------------------------------------------ refresco --
    @staticmethod
    def _texto_progreso(t) -> str:
        if t.progreso is None:
            return ""
        etiqueta, hecho, total = t.progreso
        if hecho is None or total is None:
            return etiqueta
        return f"{etiqueta} {hecho + 1}/{total}"

    def refresca(self) -> None:
        estados = [self.cola.estado(tid) for tid in self._ids]
        if self.tabla.rowCount() != len(estados):
            self.tabla.setRowCount(len(estados))
        for i, t in enumerate(estados):
            valores = (t.id, t.analisis.tipo, t.estado, self._texto_progreso(t), t.codigo or "")
            for j, v in enumerate(valores):
                item = self.tabla.item(i, j)
                if item is None:
                    self.tabla.setItem(i, j, QTableWidgetItem(v))
                elif item.text() != v:
                    item.setText(v)
        tid = self.elegido()
        t = self.cola.estado(tid) if tid is not None else None
        self._pinta_elegido(t)

    def _pinta_elegido(self, t) -> None:
        from academic_core.domain.circuits.circuits.sim_arreglos import describe
        corto = t is not None and (t.estado == "cancelado" or
                                   (t.estado == "fallido" and t.codigo == "AC-SIM-003"))
        self.btn_cancelar.setEnabled(t is not None and t.estado in ("pendiente", "corriendo"))
        self.btn_reanudar.setEnabled(corto)
        arreglos = list(t.arreglos) if t is not None and t.estado == "fallido" else []
        clave = (t.id if t is not None else None, t.estado if t is not None else None)
        if self._ultimo_estado.get("arreglos") != (clave, len(arreglos)):
            self.arreglos.clear()
            self.arreglos.addItems([describe(a) for a in arreglos])
            self._ultimo_estado["arreglos"] = (clave, len(arreglos))
        self.arreglos.setEnabled(bool(arreglos))
        self.btn_arreglar.setEnabled(bool(arreglos))
        if t is None:
            self.parcial.setText("")
            return
        self.parcial.setText(self._texto_parcial(t))
        if t.estado == "hecho":
            self.mensaje.setText(self._texto_resultado(t.resultado))
        elif t.estado in ("fallido", "cancelado"):
            self.mensaje.setText(f"{t.codigo}: {t.mensaje}")
        else:
            self.mensaje.setText(t.estado)

    def _texto_parcial(self, t) -> str:
        try:
            p = self.cola.parcial(t.id)
        except Exception:                       # noqa: BLE001 — un parcial no rompe la UI
            return ""
        if not p:
            return ""
        if p["tipo"] == "TRAN":
            ts = p["tiempos"]
            fin = f", t = {ts[-1]} s" if ts else ""
            ult = f", último valor {p['valores'][-1]}" if p.get("valores") else ""
            return f"parcial: trozo {p['hecho']}/{p['total']}{fin}{ult}"
        texto = f"parcial: {p['hecho']}/{p['total']} muestras"
        if "media" in p:
            texto += f", media {p['media']:.6g}"
        if "sigma" in p:
            texto += f", σ {p['sigma']:.3g}"
        return texto

    @staticmethod
    def _texto_resultado(r) -> str:
        if r is None:
            return ""
        med = r.medidas if isinstance(r.medidas, dict) else {}
        partes = [f"{r.tipo} hecho", f"segundo camino: {r.segundo}"]
        if r.tipo == "OP":
            partes.append(", ".join(f"{k} = {v:.6g} V" for k, v in r.puntos[:6]))
        elif "media" in med:
            partes.append(f"media {med['media']:.6g}, σ {med.get('sigma', 0):.3g}")
        elif r.puntos:
            partes.append(f"{len(r.puntos)} puntos")
        rep = getattr(r, "informe", None)
        if rep is not None and rep.reanudado:
            partes.append("reanudado de una corrida cortada")
        return " · ".join(partes)

    # -------------------------------------------------------------- cierre --
    def cierra(self) -> bool:
        self.temporizador.stop()
        return self.cola.cierra()

    def closeEvent(self, event) -> None:  # noqa: N802 — Qt override
        self.cierra()
        super().closeEvent(event)


COLUMNAS_ENLACES = ("ejercicio", "tema", "análisis", "circuito", "predicción", "huella")


class PanelEnlaces(QWidget):
    """CI-6 §8.11: los informes de simulación enlazados con un ejercicio que
    hay guardados (`simulacion_maestria.enlaces`) para el circuito elegido, y
    (2026-12-02; antes solo se listaban) el formulario que los **crea**: un
    trabajo terminado de la cola, el tipo de ejercicio, el tema y sus conceptos
    y, si el estudiante predijo una medida, esa medida y su predicción. Al
    enlazar se guarda el enlace con su huella y la predicción comparada con la
    simulación sellada; si hay servicio de práctica, esa evidencia F9 se aplica
    a la maestría del estudiante (idempotente: la sesión es la huella del
    enlace). Si una fila guardada no casa con su huella, no se enseña: el
    mensaje lo dice (fallo cerrado, como al leerla)."""

    def __init__(self, repo, parent=None, cola=None, practica=None, reloj=None):
        super().__init__(parent)
        self._repo = repo
        self._cola = cola                       # PanelCola (sus trabajos terminados)
        self._practica = practica               # PracticeService (maestría), opcional
        self._reloj = reloj
        self._donde: tuple = (None, None)       # (proyecto, circuito) de la tabla
        lay = QVBoxLayout(self)
        self.tabla = QTableWidget(0, len(COLUMNAS_ENLACES))
        self.tabla.setTabKeyNavigation(False)  # CI-16 A14: Tab sale; flechas por celdas
        self.tabla.setHorizontalHeaderLabels(list(COLUMNAS_ENLACES))
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setAccessibleName("Informes de simulación enlazados con un ejercicio")  # §17.7
        self.mensaje = QLabel("")
        self.mensaje.setWordWrap(True)
        self.mensaje.setAccessibleName("Mensaje de los enlaces")
        lay.addWidget(self.tabla)
        form = QFormLayout()
        self.trabajo = QComboBox()
        self.trabajo.setAccessibleName("Trabajo terminado que se enlaza")
        self.ejercicio = QLineEdit()
        self.ejercicio.setPlaceholderText("CI-CCE-03")
        self.ejercicio.setAccessibleName("Tipo de ejercicio del enlace")
        self.tema = QLineEdit()
        self.tema.setPlaceholderText("topic:cce:t02")
        self.tema.setAccessibleName("Tema del enlace")
        self.conceptos = QLineEdit()
        self.conceptos.setPlaceholderText("concept:cce:c:00001, …")
        self.conceptos.setAccessibleName("Conceptos del enlace, separados por comas")
        self.medida = QLineEdit()
        self.medida.setPlaceholderText("nodo del OP o medida (opcional)")
        self.medida.setAccessibleName("Medida que predijo el estudiante (opcional)")
        self.prediccion = QLineEdit()
        self.prediccion.setAccessibleName("Predicción del estudiante (opcional)")
        for etiqueta, w in (("Trabajo", self.trabajo), ("Ejercicio", self.ejercicio),
                            ("Tema", self.tema), ("Conceptos", self.conceptos),
                            ("Medida", self.medida), ("Predicción", self.prediccion)):
            form.addRow(etiqueta, w)
        lay.addLayout(form)
        botones = QHBoxLayout()
        self.btn_actualizar = QPushButton("Actualizar trabajos")
        self.btn_actualizar.setToolTip("Vuelve a leer los trabajos terminados de la cola")
        self.btn_enlazar = QPushButton("Enlazar")
        self.btn_enlazar.setToolTip("Guarda el enlace del informe con el ejercicio (§8.11)")
        botones.addWidget(self.btn_actualizar)
        botones.addWidget(self.btn_enlazar)
        lay.addLayout(botones)
        lay.addWidget(self.mensaje)
        self.btn_actualizar.clicked.connect(self.actualiza_trabajos)
        self.btn_enlazar.clicked.connect(self.enlaza)
        self.actualiza_trabajos()

    def actualiza_trabajos(self) -> int:
        """Los trabajos terminados (estado «hecho») de la cola, en el desplegable."""
        self.trabajo.clear()
        if self._cola is None:
            self.btn_enlazar.setEnabled(False)
            return 0
        hechos = [tid for tid in self._cola._ids
                  if self._cola.cola.estado(tid).estado == "hecho"]
        for tid in hechos:
            t = self._cola.cola.estado(tid)
            self.trabajo.addItem(f"{tid} · {t.analisis.tipo}", tid)
        self.btn_enlazar.setEnabled(bool(hechos))
        return len(hechos)

    def enlaza(self) -> str | None:
        """Crea el enlace del trabajo elegido. Devuelve su huella, o None (el
        motivo queda en el mensaje: nada se guarda a medias)."""
        from datetime import datetime, timezone

        from academic_core.application import simulacion_maestria as SM
        tid = self.trabajo.currentData()
        if tid is None or self._cola is None:
            self.mensaje.setText("No se enlaza: no hay un trabajo terminado elegido")
            return None
        t = self._cola.cola.estado(tid)
        if t.estado != "hecho" or t.resultado is None:
            self.mensaje.setText(f"No se enlaza: el trabajo {tid} no ha terminado bien")
            return None
        try:
            enlace = SM.EnlaceEjercicio(
                self.ejercicio.text().strip(), self.tema.text().strip(),
                tuple(c.strip() for c in self.conceptos.text().split(",") if c.strip()))
            enlazado = SM.enlaza(t.resultado, enlace)
            item = None
            medida = self.medida.text().strip()
            if medida:
                item = SM.evidencia(t.resultado, enlace, medida, self.prediccion.text())
        except ValueError as exc:
            self.mensaje.setText(f"No se enlaza: {exc}")
            return None
        creado = (self._reloj() if self._reloj is not None
                  else datetime.now(timezone.utc).isoformat(timespec="seconds"))
        proyecto, circuito = self._donde
        huella = SM.guarda(self._repo, enlazado, creado=creado, project=proyecto or "",
                           circuit=circuito or "", item=item)
        texto = f"Enlace {huella} guardado"
        if item is not None and self._practica is not None:
            try:
                r = SM.aplica(self._practica.mastery, [item],
                              student_id=self._practica.student_id,
                              session_id=f"simulacion:{huella}",
                              assessment_id=f"simulacion:{enlace.ejercicio}")
                texto += f"; maestría: {r.get('applied', 0)} evidencias aplicadas"
            except Exception as exc:            # noqa: BLE001 — el enlace ya está guardado
                texto += f"; la maestría no se actualizó: {exc}"
        elif item is not None:
            texto += "; sin servicio de práctica, la maestría no se toca"
        self.muestra(proyecto, circuito)
        self.mensaje.setText(texto)
        return huella

    def muestra(self, project: str | None = None, circuit: str | None = None) -> int:
        from academic_core.application.simulacion_maestria import enlaces
        self._donde = (project, circuit)
        self.tabla.setRowCount(0)
        try:
            filas = enlaces(self._repo, project, circuit)
        except ValueError as exc:
            self.mensaje.setText(f"No se enseñan los enlaces: {exc}")
            return 0
        for e, fila in filas:
            pred = ""
            if fila.get("evidencia"):
                ev = json.loads(fila["evidencia"])
                marca = {True: "✓", False: "✗"}.get(ev.get("correcto"), "sin veredicto")
                pred = f"{ev.get('dado')} ({marca})"
            k = self.tabla.rowCount()
            self.tabla.insertRow(k)
            for j, texto in enumerate((e.ejercicio, e.tema, e.analisis,
                                       f"{fila['project']} · {fila['circuit']}", pred,
                                       e.digest)):
                self.tabla.setItem(k, j, QTableWidgetItem(texto))
        self.mensaje.setText(f"{len(filas)} informes enlazados" if filas
                             else "Sin informes enlazados con un ejercicio")
        return len(filas)


__all__ = ["PanelCola", "PanelEnlaces", "plantilla", "TIPOS", "COLUMNAS", "COLUMNAS_ENLACES"]
