# SPDX-License-Identifier: MIT
"""CI-13 ola 12: ventana de ejercicios de circuitos (§15.5, §15.3, §15.4).

Solo widgets: genera, importa, corrige y da pistas **a través de**
``CircuitExercisesService``; no calcula nada ni decide ninguna nota. Modo estudio
(con pistas) y modo examen (sin pistas, y la corrección tampoco las da). El alumno
es ``alumno`` (la aplicación es de una sola persona).

Abrir el ejercicio en el laboratorio le pasa a la página la **sesión** (acciones bloqueadas,
cronómetro y nodo a destacar, ``exercises/restricciones.py``); entregar la cierra. Si el corrector
da un contraejemplo en un objetivo ``circuito``, «Ver el contraejemplo en el lienzo» carga la red
del alumno en el laboratorio (con su estímulo en continua) y destaca el nodo de salida (§15.4.3.4).
"""

from __future__ import annotations

import re


from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QPushButton, QTextEdit, QVBoxLayout, QWidget,
)

from academic_core.errors import AcademicCoreError

ALUMNO = "alumno"
AYUDA_TIPO = {
    "numerico": "valor con unidad, p. ej. 3.2 V",
    "expresion": "fórmula, p. ej. 1/(1+s*R*C)",
    "incertidumbre": "x ± U unidad, k = n",
    "valores-normalizados": "R1 = 4.7k; R2 = 10k",
    "region-de-trabajo": "D1: on; Q1: activa",
    "circuito": "netlist SPICE o esquema circuits/1",
    "seleccion-metodo": "método; razón: id",
    "verdadero-falso-justificado": "verdadero; razón: id",
    "funcion-transferencia": "polos = -1k; ceros = ninguno; K = 2",
    "grafica-asintotica": "quiebros = 1k, 100k; pendientes = 0, -20, -40",
    "grafica": "f = 1k; y = -3 dB  (o un complejo 0.5+j0.2)",
    "trazado": "0:0; 1ms:3.2V; 5ms:5V",
    "etiquetado-de-esquema": "R2",
}


class EjerciciosPanel(QWidget):
    def __init__(self, servicio, parent=None, ingenieria=None, proyecto=None, refresca=None,
                 al_abrir=None, al_entregar=None):
        super().__init__(parent)
        self.al_abrir = al_abrir            # (proyecto, circuito, sesion) -> None
        self.al_entregar = al_entregar      # (sesion) -> None
        self.sesion = None
        self.svc = servicio
        self.eng = ingenieria          # CircuitsService, para abrir circuitos en el laboratorio
        self.proyecto = proyecto or (lambda: None)
        self.refresca = refresca or (lambda: None)
        self.crudo: dict | None = None
        self.campos: dict = {}
        self._objetivos: list = []
        self.ultima: dict | None = None
        self._contraejemplo = None
        self._borrador = None
        self._borrador_texto = None
        root = QVBoxLayout(self)

        fila = QHBoxLayout()
        self.plantilla = QComboBox()
        self._plantillas = self.svc.plantillas()
        for p in self._plantillas:
            self.plantilla.addItem(p["id"], p)
        self.nivel = QComboBox()
        for n in range(1, 6):
            self.nivel.addItem(f"Nivel {n}", n)
        self.modo = QComboBox()
        self.modo.addItem("Estudio", "estudio")
        self.modo.addItem("Examen", "examen")
        for w in (QLabel("Plantilla"), self.plantilla, self.nivel, self.modo):
            fila.addWidget(w)
        root.addLayout(fila)

        self.trampas_fila = QHBoxLayout()
        self.trampas: dict = {}
        root.addLayout(self.trampas_fila)
        self.plantilla.currentIndexChanged.connect(self._pinta_trampas)
        self._pinta_trampas()

        botones = QHBoxLayout()
        self.btn_siguiente = QPushButton("Generar ejercicio")
        self.btn_adaptado = QPushButton("Siguiente según mis fallos")
        self.btn_importar = QPushButton("Importar JSON…")
        for b in (self.btn_siguiente, self.btn_adaptado, self.btn_importar):
            botones.addWidget(b)
        root.addLayout(botones)

        mios = QHBoxLayout()                     # §18.3: lo importado se guarda y se reabre
        self.mios = QComboBox()
        self.mios.setAccessibleName("Mis ejercicios")
        self.btn_abrir_mio = QPushButton("Abrir")
        self.btn_quitar_mio = QPushButton("Quitar de mis ejercicios")
        for w in (QLabel("Mis ejercicios"), self.mios, self.btn_abrir_mio, self.btn_quitar_mio):
            mios.addWidget(w)
        root.addLayout(mios)

        self.enunciado = QTextEdit()
        self.enunciado.setReadOnly(True)
        self.enunciado.setPlaceholderText("Genera o importa un ejercicio.")
        root.addWidget(self.enunciado)
        self.formulario = QFormLayout()
        root.addLayout(self.formulario)

        acciones = QHBoxLayout()
        self.btn_corregir = QPushButton("Corregir")
        self.btn_corregir.setProperty("class", "primary")
        self.objetivo_pista = QComboBox()
        self.btn_pista = [QPushButton(t) for t in ("Pista: método", "Pista: valor", "Pista: solución")]
        acciones.addWidget(self.btn_corregir)
        acciones.addWidget(self.objetivo_pista)
        for b in self.btn_pista:
            acciones.addWidget(b)
        root.addLayout(acciones)
        lab = QHBoxLayout()
        self.btn_lab = QPushButton("Abrir su circuito en el laboratorio")
        self.btn_resp = QPushButton("Cargar mi respuesta como circuito")
        self.btn_contraejemplo = QPushButton("Ver el contraejemplo en el lienzo")
        self.btn_contraejemplo.setEnabled(False)
        lab.addWidget(self.btn_lab)
        lab.addWidget(self.btn_resp)
        lab.addWidget(self.btn_contraejemplo)
        root.addLayout(lab)
        asist = QHBoxLayout()
        self.btn_asist_texto = QPushButton("Analizar enunciado pegado…")
        self.btn_asist_pdf = QPushButton("Analizar PDF…")
        self.btn_asist_imagen = QPushButton("Analizar imagen (OCR)…")
        self.btn_asist_crear = QPushButton("Crear ejercicio desde el borrador")
        self.btn_asist_crear.setEnabled(False)
        for b in (self.btn_asist_texto, self.btn_asist_pdf, self.btn_asist_imagen,
                  self.btn_asist_crear):
            asist.addWidget(b)
        root.addLayout(asist)
        self.resultado = QTextEdit()
        self.resultado.setReadOnly(True)
        root.addWidget(self.resultado)
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        root.addWidget(self.estado)

        self.btn_siguiente.clicked.connect(self.siguiente)
        self.btn_adaptado.clicked.connect(self.siguiente_adaptado)
        self.btn_importar.clicked.connect(self.importar_fichero)
        self.btn_abrir_mio.clicked.connect(self.abre_mio)
        self.btn_quitar_mio.clicked.connect(self.quita_mio)
        self._pinta_mios()
        self.btn_corregir.clicked.connect(self.corregir)
        self.btn_lab.clicked.connect(self.abre_laboratorio)
        self.btn_resp.clicked.connect(self.carga_respuesta)
        self.btn_contraejemplo.clicked.connect(self.ver_contraejemplo)
        self.btn_asist_texto.clicked.connect(self.analiza_texto_ui)
        self.btn_asist_pdf.clicked.connect(self.analiza_pdf_ui)
        self.btn_asist_imagen.clicked.connect(self.analiza_imagen_ui)
        self.btn_asist_crear.clicked.connect(self.crear_desde_borrador)
        for k, b in enumerate(self.btn_pista, start=1):
            b.clicked.connect(lambda _c=False, n=k: self.pista(n))
        self.modo.currentIndexChanged.connect(self._modo)
        self._modo()
        self._habilita()

    # -- estado ------------------------------------------------------------------
    def _modo(self) -> None:
        examen = self.modo.currentData() == "examen"
        for b in self.btn_pista:
            b.setEnabled(not examen and self.crudo is not None)
            b.setToolTip("En modo examen no hay pistas" if examen else "")

    def _habilita(self) -> None:
        hay = self.crudo is not None
        self.btn_corregir.setEnabled(hay)
        self.btn_lab.setEnabled(hay and "esquema" in (self.crudo or {}) and self.eng is not None)
        self.btn_resp.setEnabled(hay and self.eng is not None and any(
            o["tipo"] == "circuito" for o in self._objetivos))
        self.objetivo_pista.setEnabled(hay)
        self._modo()

    def _pinta_trampas(self) -> None:
        while self.trampas_fila.count():
            w = self.trampas_fila.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.trampas = {}
        p = self.plantilla.currentData() or {"trampas": []}
        for t in p["trampas"]:
            c = QCheckBox(f"Trampa: {t}")
            self.trampas[t] = c
            self.trampas_fila.addWidget(c)

    def _error(self, e: Exception) -> None:
        self.estado.setText(f"Error: {e}")

    # -- acciones ----------------------------------------------------------------
    def siguiente(self) -> None:
        try:
            r = self.svc.siguiente(ALUMNO, self.plantilla.currentData()["id"],
                                   self.nivel.currentData(),
                                   tuple(t for t, c in self.trampas.items() if c.isChecked()))
        except AcademicCoreError as e:
            return self._error(e)
        self.estado.setText("Ejercicio nuevo (no repite los que ya recibiste).")
        self.carga(r["ejercicio"])

    def siguiente_adaptado(self) -> None:
        try:
            r = self.svc.siguiente_adaptado(ALUMNO)
        except AcademicCoreError as e:
            return self._error(e)
        self.estado.setText(f"Elegido según tus fallos: {r['motivo']}")
        self.carga(r["ejercicio"])

    def importar_fichero(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar ejercicios", "", "JSON (*.json)")
        if not ruta:
            return
        try:
            from academic_core.application.circuits_archivos import lee_fichero_acotado
            self.importar_texto(lee_fichero_acotado(ruta).decode("utf-8"))
        except OSError:                          # no existe, no se puede abrir
            self.estado.setText("No se pudo leer el fichero: no existe o no se puede abrir.")
        except ValueError:                       # demasiado grande o no es UTF-8
            self.estado.setText("No se pudo leer el fichero: demasiado grande o no es texto UTF-8.")

    def importar_texto(self, texto: str) -> None:
        try:
            r = self.svc.importa(texto)
        except AcademicCoreError as e:
            return self._error(e)
        n = len(r)
        msg = (f"Importado {n} ejercicio; se muestra el primero." if n == 1
               else f"Importados {n} ejercicios; se muestra el primero.")
        if self.svc.repo is not None:
            try:
                nuevos = sum(self.svc.guarda_propio(ALUMNO, x["ejercicio"])["nuevo"] for x in r)
            except AcademicCoreError as e:
                msg += f" No se ha guardado en «Mis ejercicios»: {e}"
            else:
                msg += (f" Guardado en «Mis ejercicios» ({nuevos} nuevo{'s' if nuevos != 1 else ''})."
                        if nuevos else " Ya estaba en «Mis ejercicios».")
            self._pinta_mios()
        self.estado.setText(msg)
        self.carga(r[0]["ejercicio"])

    # -- mis ejercicios (§18.3) --------------------------------------------------------
    def _pinta_mios(self) -> None:
        self.mios.clear()
        if self.svc.repo is not None:
            for m in self.svc.propios(ALUMNO):
                self.mios.addItem(f"{m['id']} ({m['origen']}, {m['creado'][:10]})", m)
        hay = self.mios.count() > 0
        for w in (self.mios, self.btn_abrir_mio, self.btn_quitar_mio):
            w.setEnabled(hay)

    def abre_mio(self) -> None:
        m = self.mios.currentData()
        if m is not None:
            self.carga(m["ejercicio"])
            self.estado.setText(f"Abierto de «Mis ejercicios»: {m['id']}.")

    def quita_mio(self) -> None:
        m = self.mios.currentData()
        if m is not None and self.svc.borra_propio(ALUMNO, m["digest"]):
            self.estado.setText(f"Quitado de «Mis ejercicios»: {m['id']}.")
            self._pinta_mios()

    def carga(self, crudo: dict) -> None:
        try:
            d = self.svc.descripcion(crudo)
        except AcademicCoreError as e:
            return self._error(e)
        self.crudo, self.ultima, self.sesion = crudo, None, None
        self._contraejemplo = None
        self.btn_contraejemplo.setEnabled(False)
        self._borrador = None
        self._borrador_texto = None
        self.btn_asist_crear.setEnabled(False)
        self._objetivos = d["objetivos"]
        datos = "\n".join(f"  {k} = {v}" for k, v in d["datos"].items())
        self.enunciado.setPlainText(f"{d['enunciado']}\n\nDatos:\n{datos}" if datos else d["enunciado"])
        while self.formulario.rowCount():
            self.formulario.removeRow(0)
        self.campos = {}
        self.objetivo_pista.clear()
        for o in d["objetivos"]:
            e = QLineEdit()
            e.setPlaceholderText(AYUDA_TIPO.get(o["tipo"], ""))
            e.setAccessibleName(f"Respuesta {o['id']}")
            etiqueta = f"{o['id']} ({o['puntos']} pt)" + (f" — {o['magnitud']}" if o["magnitud"] else "")
            self.formulario.addRow(etiqueta, e)
            self.campos[o["id"]] = e
            self.objetivo_pista.addItem(o["id"], o["id"])
        self.resultado.clear()
        self._habilita()

    def respuestas(self) -> dict:
        return {k: e.text() for k, e in self.campos.items() if e.text().strip()}

    def corregir(self) -> None:
        if self.crudo is None:
            return
        try:
            r = self.svc.corrige_auto(ALUMNO, self.crudo, self.respuestas(), self.modo.currentData())
        except AcademicCoreError as e:
            return self._error(e)
        self.ultima = r
        self._contraejemplo = None
        for p in r["por_paso"]:
            if p.get("contraejemplo"):
                self._contraejemplo = (p["id"], p["contraejemplo"])
                break
        self.btn_contraejemplo.setEnabled(self._contraejemplo is not None)
        lineas = []
        if self.sesion is not None:
            ent = self.sesion.entrega()
            if self.al_entregar is not None:
                self.al_entregar(self.sesion)
            if ent["fuera_de_tiempo"]:
                lineas.append("⚠ Entregado fuera de tiempo (el cronómetro había terminado).")
        lineas.append(f"Veredicto: {r['veredicto']} — {r['puntos']} / {r['total']} puntos")
        for p in r["por_paso"]:
            lineas.append(f"• {p['id']}: {p['estado']} ({p['puntos']}/{p['maximo']})"
                          + (f" — {'; '.join(p['notas'])}" if p["notas"] else ""))
        if r["errores_tipicos"]:
            lineas += ["", "Errores típicos:"] + [f"• {m}" for m in r["errores_tipicos"]]
        if r["pistas"]:
            lineas += ["", "Pistas:"] + [f"• {m}" for m in r["pistas"]]
        if r["pendiente_revision"]:
            lineas.append("Pendiente de revisión (no se pudo decidir): " + ", ".join(r["pendiente_revision"]))
        lineas.append(f"\n{'Intento guardado.' if r['registrado'] else 'Intento no guardado en tu progreso (ejercicio no entregado por el generador); los fallos sí van al Cuaderno de errores.'}")
        self.resultado.setPlainText("\n".join(lineas))

    def _proyecto(self):
        p = self.proyecto()
        if not p:
            self.estado.setText("Elige antes un proyecto en el panel de circuitos.")
        return p

    def abre_laboratorio(self) -> None:
        p = self._proyecto()
        if self.crudo is None or p is None:
            return
        try:
            r = self.svc.abre_ejercicio(self.eng, p, self.crudo, self.modo.currentData())
        except (AcademicCoreError, ValueError) as e:
            return self._error(e)
        n, self.sesion = r["circuito"], r["sesion"]
        if self.al_abrir is not None:
            self.al_abrir(p, n, self.sesion)
        else:
            self.refresca()
        extra = ""
        if self.sesion.bloqueadas:
            extra = " Bloqueado: " + ", ".join(sorted(self.sesion.bloqueadas)) + "."
        self.estado.setText(f"Circuito «{n}» añadido al proyecto {p}.{extra}")

    def ver_contraejemplo(self) -> None:
        """Carga en el lienzo la red del alumno con el estímulo del contraejemplo
        (solo se sustituye en continua no lineal) y destaca su nodo de salida."""
        if self._contraejemplo is None or self.crudo is None:
            return
        p = self._proyecto()
        if p is None:
            return
        oid, ce = self._contraejemplo
        estimulo = "1"
        if ce.get("tipo") == "dc_nl":
            import re as _re
            m = _re.search(r"Vin\s*=\s*([0-9.eE+-]+)", ce.get("entrada", ""))
            if m:
                estimulo = m.group(1)
        try:
            r = self.svc.abre_respuesta(self.eng, p, self.crudo, oid,
                                        self.campos[oid].text(), estimulo)
        except (AcademicCoreError, ValueError) as e:
            return self._error(e)
        from academic_core.domain.circuits.exercises.restricciones import Sesion
        sesion = Sesion({"destacar": r["nudo"]}, self.modo.currentData())
        if self.al_abrir is not None:
            self.al_abrir(p, r["circuito"], sesion)
        else:
            self.refresca()
        self.estado.setText(
            f"Contraejemplo en el lienzo: {ce['entrada']}, nodo {r['nudo']}: "
            f"se esperaba {ce['esperado']} y tu circuito da {ce['dado']}.")

    def _muestra_borrador(self, r: dict) -> None:
        self._borrador = r
        self._borrador_texto = r.get("texto", "")
        lineas = ["Asistente de enunciado (§15.7) — borrador a confirmar:"]
        lineas += [f"• {d['nombre']} = {d['texto']} ({d.get('fuente', 'texto')})"
                   for d in r["datos"]]
        lineas += [f"• se pide: {p['magnitud']}" for p in r["pide"]]
        lineas += [f"• conflicto: {c['nombre']} ({', '.join(c['valores'])})"
                   for c in r["conflictos"]]
        lineas += [f"• aviso: {a}" for a in r["avisos"]]
        self.resultado.setPlainText("\n".join(lineas))
        self.btn_asist_crear.setEnabled(bool(r["listo"]))

    def _analiza_desde(self, productor) -> None:
        try:
            r = productor()
        except AcademicCoreError as e:
            self.btn_asist_crear.setEnabled(False)
            return self._error(e)
        self._muestra_borrador(r)

    def analiza_texto_ui(self) -> None:
        texto, ok = QInputDialog.getMultiLineText(
            self, "Asistente de enunciado", "Pega el enunciado:")
        if ok and texto.strip():
            self._analiza_desde(lambda: self.svc.analiza_enunciado(texto))

    def analiza_pdf_ui(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Elegir PDF", "", "PDF (*.pdf)")
        if ruta:
            with open(ruta, "rb") as fh:
                contenido = fh.read()
            self._analiza_desde(lambda: self.svc.analiza_pdf_enunciado(contenido))

    def analiza_imagen_ui(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Elegir imagen", "",
            "Imágenes (*.png *.jpg *.jpeg *.gif *.bmp *.tif *.tiff)")
        if ruta:
            with open(ruta, "rb") as fh:
                contenido = fh.read()
            self._analiza_desde(lambda: self.svc.analiza_imagen_enunciado(contenido))

    def crear_desde_borrador(self) -> None:
        r = self._borrador
        if not r or not r.get("listo"):
            self.estado.setText("Primero analiza un enunciado sin conflictos con el asistente.")
            return
        objetivos, usados = [], set()
        for p in r["pide"]:
            mag = p["magnitud"]
            ans, ok = QInputDialog.getText(
                self, f"Objetivo {mag}", "Fórmula (Vo = ...) o valor esperado (4.95 V):")
            if not ok or not ans.strip():
                return
            oid = re.sub(r"[^0-9A-Za-z_]+", "_", mag.lower()).strip("_") or "obj"
            base_oid, n_ = oid, 2
            while oid in usados:
                oid = f"{base_oid}_{n_}"
                n_ += 1
            usados.add(oid)
            obj = {"id": oid, "magnitud": mag,
                   "unidad": p.get("unidad_sugerida") or p.get("unidad") or "1", "puntos": 1}
            ans = ans.strip()
            if re.match(r"^[A-Za-z_][\w]*\s*=", ans):
                obj["formula"] = ans
            else:
                obj["esperado"] = ans
            objetivos.append(obj)
        try:
            crudo = self.svc.desde_enunciado(self._borrador_texto, "asist/borrador", objetivos)
        except AcademicCoreError as e:
            return self._error(e)
        self.carga(crudo)
        self.estado.setText("Ejercicio creado desde el borrador del asistente.")

    def carga_respuesta(self) -> None:
        p = self._proyecto()
        if self.crudo is None or p is None:
            return
        o = next((o for o in self._objetivos if o["tipo"] == "circuito"), None)
        if o is None:
            return
        try:
            r = self.svc.abre_respuesta(self.eng, p, self.crudo, o["id"],
                                        self.campos[o["id"]].text())
        except (AcademicCoreError, ValueError) as e:
            return self._error(e)
        self.refresca()
        self.estado.setText(f"Tu respuesta está en el circuito «{r['circuito']}» del proyecto {p}; "
                            f"mira el nodo {r['nudo']} (entrada {r['entrada']}, 1 V). "
                            "No se destaca en el lienzo.")

    def pista(self, nivel: int) -> None:
        if self.crudo is None:
            return
        try:
            t = self.svc.pista(self.crudo, self.objetivo_pista.currentData(), nivel,
                               self.modo.currentData())
        except AcademicCoreError as e:
            return self._error(e)
        self.resultado.setPlainText(f"Pista {nivel}:\n{t}")


def abre_dialogo(parent, app, proyecto=None, refresca=None, al_abrir=None, al_entregar=None) -> None:
    from academic_core.ui.dialogs import DialogFrame

    class _D(DialogFrame):
        def __init__(self):
            super().__init__(parent, "Ejercicios de circuitos",
                             context="Genera, importa y corrige ejercicios; la nota es siempre "
                                     "determinista (§15.4).",
                             primary="Cerrar", secondary=None, min_width=820)
            self.panel = EjerciciosPanel(app.circuit_exercises, ingenieria=app.engineering,
                                         proyecto=proyecto, refresca=refresca, al_abrir=al_abrir,
                                         al_entregar=al_entregar)
            self.body.addWidget(self.panel)

    _D().exec()
