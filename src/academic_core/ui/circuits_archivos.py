# SPDX-License-Identifier: MIT
"""CI-15 §18: el menú «Archivo» de Circuitos (formatos de intercambio y gestión de proyectos).

Cada acción tiene dos capas: un método **con ruta** (`exportar_circuito(ruta)`, …; lo que
prueban los tests sin diálogos) y el envoltorio que pide la ruta con `QFileDialog`. Reglas de
§19.1: tope de tamaño **antes de leer**, no se sobrescribe sin confirmar, los nombres de
fichero se sanean y los mensajes de error no llevan rutas ni trazas.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMenu, QPushButton

from academic_core.application.circuits_archivos import (
    escribe_fichero,
    lee_fichero_acotado,
)
from academic_core.domain.circuits.circuits.formato import (
    MAX_CIRCUIT_FILE_BYTES,
    nombre_fichero_seguro,
)
from academic_core.ui.dialogs import confirm, information, prompt_form
from academic_core.ui.errors import show_ui_error


class ArchivosMenu:
    """Un botón «Archivo ▾» que se engancha a la barra de edición del panel."""

    def __init__(self, panel, layout):
        self.panel = panel
        self.eng = panel.eng
        self.boton = QPushButton("Archivo")  # like the other «▾» menus of the panel header
        self.boton.setProperty("class", "subtle")
        self.boton.setAccessibleName("Menú de archivos del circuito")
        self.boton.setToolTip("Exportar e importar circuitos, proyectos y parámetros S "
                              "(Touchstone); duplicar, renombrar y mover; recuperar borrados")
        self.menu = QMenu(self.boton)
        self.acciones: dict = {}
        grupos = (
            ("exp_circuito", "Exportar circuito (circuits/1)…", self.exportar_circuito_dialogo, True),
            ("imp_circuito", "Importar circuito (circuits/1)…", self.importar_circuito_dialogo, False),
            ("exp_proyecto", "Exportar proyecto…", self.exportar_proyecto_dialogo, False),
            ("imp_proyecto", "Importar proyecto…", self.importar_proyecto_dialogo, None),
            None,
            ("exp_s", "Exportar parámetros S (Touchstone)…", self.exportar_touchstone_dialogo, True),
            ("imp_s", "Importar Touchstone…", self.importar_touchstone_dialogo, None),
            ("imp_raw", "Importar resultados de ngspice o LTspice (.raw)…", self.importar_raw_dialogo, None),
            None,
            ("duplicar", "Duplicar circuito…", self.duplicar_dialogo, True),
            ("renombrar", "Renombrar circuito…", self.renombrar_dialogo, True),
            ("mover", "Mover a otro proyecto…", self.mover_dialogo, True),
            ("borrar", "Borrar circuito (recuperable)…", self.borrar_dialogo, True),
            ("recuperar", "Recuperar circuito borrado…", self.recuperar_dialogo, False),
            None,
            ("resultado", "Guardar resultado y verificar…", self.resultado_dialogo, True),
            ("verificar", "Verificar resultados guardados…", self.verificar_dialogo, False),
            None,
            ("adjuntar", "Adjuntar fichero al proyecto…", self.adjuntar_dialogo, False),
            ("adjuntos", "Adjuntos del proyecto…", self.adjuntos_dialogo, False),
            ("conflictos", "Conflictos de sincronización…", self.conflictos_dialogo, None),
            ("papelera_sync", "Recuperar proyecto borrado por la sincronización…",
             self.papelera_dialogo, None),
        )
        # el tercer campo: True = necesita circuito abierto; False = necesita proyecto; None = siempre
        self._requisito = {}
        for g in grupos:
            if g is None:
                self.menu.addSeparator()
                continue
            clave, texto, fn, req = g
            a = self.menu.addAction(texto)
            a.triggered.connect(lambda _=False, f=fn: f())
            self.acciones[clave] = a
            self._requisito[clave] = req
        self.boton.setMenu(self.menu)
        layout.addWidget(self.boton)

    def sincroniza(self) -> None:
        proyecto, circuito = bool(self.panel.project), bool(self.panel.project
                                                            and self.panel.circuit_name)
        for clave, a in self.acciones.items():
            req = self._requisito[clave]
            a.setEnabled(True if req is None else (circuito if req else proyecto))

    # -- E/S con las reglas de §19.1 ---------------------------------------------------------
    def _lee(self, ruta) -> bytes:
        """CI-16 D3: con el tope comprobado antes **y** durante la lectura (si el fichero
        crece entre el `stat` y la lectura, no se lee de más)."""
        return lee_fichero_acotado(ruta, MAX_CIRCUIT_FILE_BYTES)

    def _escribe(self, ruta, contenido) -> Path:
        """Escribe; si existe pregunta antes de sobrescribir (falla cerrado si se niega)."""
        try:
            return escribe_fichero(ruta, contenido)
        except FileExistsError:
            if not confirm(self.panel, f"«{Path(ruta).name}» ya existe. ¿Sobrescribirlo?",
                           title="Sobrescribir", confirm_text="Sobrescribir"):
                raise InterruptedError("cancelado") from None
            return escribe_fichero(ruta, contenido, sobrescribir=True)

    def _ruta_guardar(self, titulo: str, base: str, ext: str, filtro: str) -> str | None:
        sugerido = nombre_fichero_seguro(base, ext)
        ruta, _ = QFileDialog.getSaveFileName(self.panel, titulo, sugerido, filtro)
        return ruta or None

    def _ruta_abrir(self, titulo: str, filtro: str) -> str | None:
        ruta, _ = QFileDialog.getOpenFileName(self.panel, titulo, "", filtro)
        return ruta or None

    def _recarga(self, circuito: str | None = None) -> None:
        p = self.panel
        p._invalidate_history()
        p._select_project()
        if circuito and circuito in p._cnames:
            p.circuits.setCurrentRow(p._cnames.index(circuito))

    def _en_hilo(self, titulo: str, fn, *args, **kwargs):
        """CI-16 E10: `fn` en otro hilo con el plazo y «Cancelar» (`calculo_en_hilo.calcula`).
        Solo para lo que **no escribe**: generar lo que se exporta o leer un fichero de datos;
        la escritura (`_escribe`, la base de datos) se queda en el hilo de la interfaz."""
        from academic_core.ui.calculo_en_hilo import calcula
        return calcula(self.panel, titulo, fn, *args, **kwargs)

    def _protegido(self, titulo: str, fn):
        try:
            return fn()
        except InterruptedError:
            return None
        except Exception as e:  # noqa: BLE001 — la interfaz explica sin trazas ni rutas
            show_ui_error(self.panel, e, titulo)
            return None

    # -- circuits/1 ------------------------------------------------------------------------------
    def exportar_circuito(self, ruta) -> Path:
        p = self.panel
        contenido = self._en_hilo("Exportar circuito", self.eng.exportar_circuits1, p.project,
                                  p.circuit_name)
        return self._escribe(ruta, contenido)

    def importar_circuito(self, ruta) -> str:
        # CI-16 E10: leer y validar en otro hilo; guardar en el de la interfaz
        analizado = self._en_hilo("Importar circuito",
                                  lambda: self.eng.analiza_circuits1(self._lee(ruta)))
        nombre, _avisos = self.eng.guarda_circuits1(self.panel.project, analizado)
        self._recarga(nombre)
        return nombre

    def exportar_circuito_dialogo(self) -> None:
        ruta = self._ruta_guardar("Exportar circuito", self.panel.circuit_name, "circuits",
                                  "Circuito circuits/1 (*.circuits *.json)")
        if ruta:
            r = self._protegido("Exportar circuito", lambda: self.exportar_circuito(ruta))
            if r:
                information(self.panel, "Circuito exportado", f"Guardado en {r.name}.")

    def importar_circuito_dialogo(self) -> None:
        ruta = self._ruta_abrir("Importar circuito", "Circuito circuits/1 (*.circuits *.json)")
        if ruta:
            n = self._protegido("Importar circuito", lambda: self.importar_circuito(ruta))
            if n:
                information(self.panel, "Circuito importado", f"Importado como «{n}».")

    # -- proyecto ------------------------------------------------------------------------------------
    def exportar_proyecto(self, ruta) -> Path:
        contenido = self._en_hilo("Exportar proyecto", self.eng.exportar_proyecto, self.panel.project)
        return self._escribe(ruta, contenido)

    def importar_proyecto(self, ruta, nombre: str | None = None) -> dict:
        # CI-16 E10: leer y validar (digest incluido) en otro hilo; escribir en el de la interfaz
        leido = self._en_hilo("Importar proyecto",
                              lambda: self.eng.lee_proyecto(self._lee(ruta), nombre))
        r = self.eng.guarda_proyecto(leido)
        self.panel.refresh_projects()
        return r

    def exportar_proyecto_dialogo(self) -> None:
        ruta = self._ruta_guardar("Exportar proyecto", self.panel.project, "circuits-project",
                                  "Proyecto de Circuitos (*.circuits-project *.json)")
        if ruta:
            r = self._protegido("Exportar proyecto", lambda: self.exportar_proyecto(ruta))
            if r:
                information(self.panel, "Proyecto exportado", f"Guardado en {r.name}.")

    def importar_proyecto_dialogo(self) -> None:
        ruta = self._ruta_abrir("Importar proyecto",
                                "Proyecto de Circuitos (*.circuits-project *.json)")
        if not ruta:
            return
        v = prompt_form(self.panel, "Importar proyecto",
                        [("nombre", "Nombre del proyecto (vacío = el del fichero)", "", "text")],
                        context="Se crea un proyecto nuevo; nunca se pisa uno existente.",
                        primary="Importar")
        if v is None:
            return
        r = self._protegido("Importar proyecto",
                            lambda: self.importar_proyecto(ruta, str(v["nombre"]).strip() or None))
        if r:
            information(self.panel, "Proyecto importado",
                        f"«{r['proyecto']}»: {r['circuitos']} circuitos, {r['versiones']} "
                        f"versiones, {r['calculos']} cálculos y {r['resultados']} resultados "
                        f"(omitidos por existir: {r['calculos_omitidos']} y "
                        f"{r['resultados_omitidos']}).")

    # -- Touchstone --------------------------------------------------------------------------------------
    def exportar_touchstone(self, ruta, datos: dict) -> Path:
        p = self.panel
        txt = self._en_hilo(
            "Exportar Touchstone", self.eng.touchstone_de_circuito, p.project, p.circuit_name, (datos["p1a"], datos["p1b"]), (datos["p2a"], datos["p2b"]),
            datos["f_inicio"], int(datos["ppd"]), int(datos["n"]), datos["z0"],
            unidad=datos.get("unidad", "GHz"), formato=datos.get("formato", "RI"))
        return self._escribe(ruta, txt)

    def exportar_touchstone_dialogo(self) -> None:
        p = self.panel
        red = self.eng.repo.load_circuit(p.project, p.circuit_name)
        if red is None or not red.nets:
            return
        nodos = [(n, n) for n in sorted(red.nets)]
        datos = prompt_form(
            p, "Exportar Touchstone",
            [("p1a", "Puerta 1: nodo +", nodos, "combo"), ("p1b", "Puerta 1: nodo −", nodos, "combo"),
             ("p2a", "Puerta 2: nodo +", nodos, "combo"), ("p2b", "Puerta 2: nodo −", nodos, "combo"),
             ("f_inicio", "Frecuencia inicial", "1 kHz", "text"),
             ("ppd", "Puntos por década", "10", "int"), ("n", "Número de puntos", "41", "int"),
             ("z0", "Impedancia de referencia Z0", "50 ohm", "text"),
             ("unidad", "Unidad de frecuencia", [(u, u) for u in ("GHz", "MHz", "kHz", "Hz")], "combo"),
             ("formato", "Formato de los datos", [(f, f) for f in ("RI", "MA", "DB")], "combo")],
            context="Se escribe un .s2p con los S de la puerta 1 a la 2 y las fuentes apagadas.",
            primary="Exportar")
        if datos is None:
            return
        datos = {k: (str(v) if not isinstance(v, int) else v) for k, v in datos.items()}
        ruta = self._ruta_guardar("Exportar Touchstone", p.circuit_name, "s2p",
                                  "Touchstone de 2 puertas (*.s2p)")
        if ruta:
            r = self._protegido("Exportar Touchstone", lambda: self.exportar_touchstone(ruta, datos))
            if r:
                information(p, "Touchstone exportado", f"Guardado en {r.name}.")

    def importar_touchstone(self, ruta):
        """La vista de S de un `.s2p` (otras puertas se leen pero no tienen vista)."""
        datos = self._lee(ruta)

        def lee():
            red = self.eng.importar_touchstone(datos, Path(ruta).name)
            return red, (self.eng.vista_de_touchstone(red)
                         if red.puertos == 2 and red.parametro == "S" else None)
        return self._en_hilo("Importar Touchstone", lee)

    def importar_touchstone_dialogo(self) -> None:
        ruta = self._ruta_abrir("Importar Touchstone", "Touchstone (*.s1p *.s2p *.s3p *.s4p *.ts)")
        if not ruta:
            return
        r = self._protegido("Importar Touchstone", lambda: self.importar_touchstone(ruta))
        if r is None:
            return
        red, vista = r
        if vista is None:
            information(self.panel, "Touchstone",
                        f"Leído: {red.puertos} puertas, {len(red.frecuencias)} frecuencias, "
                        f"parámetro {red.parametro}. La vista gráfica es de 2 puertas S.")
            return
        from academic_core.ui.dialogs import DialogFrame
        from academic_core.ui.sparams import SParamsPanel

        class _Panel(DialogFrame):
            def __init__(self, parent, vista):
                super().__init__(parent, "Parámetros S importados",
                                 context="Datos de un fichero Touchstone: no tienen segundo camino.",
                                 primary="Cerrar", secondary=None, min_width=820)
                self.panel = SParamsPanel()
                self.panel.fijar(vista)
                self.body.addWidget(self.panel)
        _Panel(self.panel, vista).exec()

    # -- .raw de ngspice o de LTspice -------------------------------------------------------------------
    def importar_raw(self, ruta) -> tuple:
        """Los gráficos de un `.raw` (lectura de datos: no se ejecuta ni se resuelve nada)."""
        return self._en_hilo("Importar .raw", self.eng.importar_raw, self._lee(ruta))

    def importar_raw_dialogo(self) -> None:
        ruta = self._ruta_abrir("Importar resultados de ngspice o LTspice", "SPICE raw (*.raw)")
        if not ruta:
            return
        graficos = self._protegido("Importar .raw", lambda: self.importar_raw(ruta))
        if not graficos:
            return
        from decimal import Decimal

        from academic_core.ui.dialogs import DialogFrame
        from academic_core.ui.plot import COLORES, Curva, Ejes, PlotWidget

        g = graficos[0]
        programa = "LTspice" if g.origen == "ltspice" else "ngspice"
        # con .step de LTspice cada paso es un gráfico: se dibujan todos, con el paso en el nombre
        pasos = graficos if (g.origen == "ltspice" and len(graficos) > 1
                             and all(x.variables == g.variables for x in graficos)) else (g,)
        curvas = [Curva(n if len(pasos) == 1 else f"{n} (paso {j + 1})", tuple(pts), "izq", "continua",
                        COLORES[(k + j * 7) % len(COLORES)])
                  for j, gr in enumerate(pasos) for k, (n, pts) in enumerate(gr.curvas().items())]
        avisos = " ".join(dict.fromkeys(a for x in graficos for a in x.avisos))

        class _Panel(DialogFrame):
            def __init__(self, parent):
                super().__init__(parent, "Resultados importados",
                                 context=f"{g.nombre}: {g.puntos} puntos, {len(g.variables) - 1} "
                                         f"variables ({len(graficos)} {'gráfico' if len(graficos) == 1 else 'gráficos'} en el fichero). "
                                         f"Datos de {programa}: sin segundo camino."
                                         + (f" Aviso: {avisos}" if avisos else ""),
                                 primary="Cerrar", secondary=None, min_width=760)
                self.plot = PlotWidget()
                self.plot.setAccessibleName(f"Resultados importados de {programa}")
                self.plot.fijar(Ejes(etiqueta_x=g.variables[0][0], etiqueta_izq="valor",
                                     x_log=g.variables[0][1] == "frequency"
                                     and all(Decimal(str(getattr(p[0], "re", p[0]))) > 0
                                             for c in curvas for p in c.puntos)), tuple(curvas))
                self.body.addWidget(self.plot)
        _Panel(self.panel).exec()

    # -- duplicar, renombrar, mover, borrar y recuperar -------------------------------------------------
    def duplicar(self, nuevo: str, a_proyecto: str | None = None) -> str:
        p = self.panel
        n = self.eng.duplicate_circuit(p.project, p.circuit_name, nuevo, a_proyecto)
        self._recarga(n if a_proyecto in (None, p.project) else None)
        return n

    def renombrar(self, nuevo: str) -> str:
        p = self.panel
        n = self.eng.rename_circuit(p.project, p.circuit_name, nuevo)
        self._recarga(n)
        return n

    def mover(self, a_proyecto: str) -> None:
        p = self.panel
        self.eng.move_circuit(p.project, p.circuit_name, a_proyecto)
        self._recarga()

    def borrar(self) -> None:
        p = self.panel
        self.eng.delete_circuit(p.project, p.circuit_name)
        self._recarga()

    def recuperar(self, nombre: str) -> None:
        self.eng.recupera_borrado(self.panel.project, nombre)
        self._recarga(nombre)

    def _pide_nombre(self, titulo: str, defecto: str) -> str | None:
        v = prompt_form(self.panel, titulo, [("nombre", "Nombre", defecto, "text")], primary=titulo)
        return str(v["nombre"]) if v else None

    def duplicar_dialogo(self) -> None:
        n = self._pide_nombre("Duplicar circuito", f"{self.panel.circuit_name} (copia)")
        if n:
            self._protegido("Duplicar circuito", lambda: self.duplicar(n))

    def renombrar_dialogo(self) -> None:
        n = self._pide_nombre("Renombrar circuito", self.panel.circuit_name)
        if n:
            self._protegido("Renombrar circuito", lambda: self.renombrar(n))

    def mover_dialogo(self) -> None:
        otros = [(x, x) for x in self.panel._pnames if x != self.panel.project]
        if not otros:
            information(self.panel, "Mover", "No hay otro proyecto al que mover el circuito.")
            return
        v = prompt_form(self.panel, "Mover circuito", [("destino", "Proyecto destino", otros, "combo")],
                        context="El circuito se mueve con sus versiones, cálculos y resultados.",
                        primary="Mover")
        if v:
            self._protegido("Mover circuito", lambda: self.mover(str(v["destino"])))

    def borrar_dialogo(self) -> None:
        p = self.panel
        if confirm(p, f"¿Borrar «{p.circuit_name}»? Queda una versión desde la que recuperarlo.",
                   title="Borrar circuito", confirm_text="Borrar"):
            self._protegido("Borrar circuito", self.borrar)

    def recuperar_dialogo(self) -> None:
        nombres = self.eng.borrados_recuperables(self.panel.project)
        if not nombres:
            information(self.panel, "Recuperar", "No hay circuitos borrados que recuperar.")
            return
        v = prompt_form(self.panel, "Recuperar circuito",
                        [("nombre", "Circuito borrado", [(x, x) for x in nombres], "combo")],
                        primary="Recuperar")
        if v:
            self._protegido("Recuperar circuito", lambda: self.recuperar(str(v["nombre"])))

    # -- resultados con digest ---------------------------------------------------------------------------
    def resultado_dialogo(self) -> None:
        p = self.panel
        from academic_core.domain.circuits.circuits.simulacion import Analisis
        v = prompt_form(p, "Guardar resultado (OP)", [], context=(
            "Se calcula el punto de trabajo (OP) del circuito, se guarda con su digest y "
            "se comprueba que reejecutarlo da el mismo digest."), primary="Guardar")
        if v is None:
            return

        def hacer():
            g = self.eng.guarda_resultado(p.project, p.circuit_name, Analisis("OP"))
            ver = self.eng.verifica_resultado(g.digest)
            information(p, "Resultado guardado",
                        f"{g.digest}: {ver.estado}" + (f" ({ver.motivo})" if ver.motivo else ""))
        self._protegido("Guardar resultado", hacer)

    def verificar_dialogo(self) -> None:
        p = self.panel

        def hacer():
            estados = self.eng.verifica_proyecto(p.project)
            if not estados:
                information(p, "Resultados", "Este proyecto no tiene resultados guardados.")
                return
            cuenta: dict = {}
            for ver in estados.values():
                cuenta[ver.estado] = cuenta.get(ver.estado, 0) + 1
            information(p, "Resultados",
                        "Estado de la reproducción: " + ", ".join(
                            f"{k} {n}" for k, n in sorted(cuenta.items()))
                        + ". Solo COINCIDE prueba que el digest se reproduce.")
        self._protegido("Verificar resultados", hacer)

    # -- adjuntos del proyecto (§18.1) --------------------------------------------------------------
    _CLASES_UI = {"Informe (texto o Markdown)": "informe", "Cuaderno (JSON)": "cuaderno",
                  "Ejercicio resuelto (JSON)": "ejercicio",
                  "Banco de medida (f8n-lab/1)": "banco_medida"}

    def adjuntar(self, ruta, clase: str, titulo: str = "") -> str:
        """Copia el fichero al proyecto como adjunto; la referencia es su huella (corta)."""
        import hashlib
        crudo = self._lee(ruta)
        try:
            texto = crudo.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("el fichero no es texto UTF-8") from None
        texto = texto.replace("\r\n", "\n")
        ref = hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]
        self.eng.adjunta(self.panel.project, clase, ref, titulo or Path(ruta).stem[:200], texto)
        return ref

    def quitar(self, clase: str, ref: str) -> bool:
        return self.eng.quita_adjunto(self.panel.project, clase, ref)

    def adjuntar_dialogo(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        elegida, ok = QInputDialog.getItem(self.panel, "Adjuntar al proyecto", "Clase",
                                           list(self._CLASES_UI), 0, False)
        if not ok:
            return
        ruta = self._ruta_abrir("Adjuntar al proyecto",
                                "Texto, Markdown o JSON (*.md *.txt *.json *.html);;Todos (*)")
        if not ruta:
            return
        ref = self._protegido("Adjuntar", lambda: self.adjuntar(ruta, self._CLASES_UI[elegida]))
        if ref:
            information(self.panel, "Adjunto guardado",
                        f"Copiado al proyecto (huella {ref}). Es una copia: si cambias el "
                        "original, vuelve a adjuntarlo.")

    def adjuntos_dialogo(self) -> None:
        def hacer():
            estado = self.eng.verifica_adjuntos(self.panel.project)
            lista = self.eng.adjuntos(self.panel.project)
            if not lista:
                information(self.panel, "Adjuntos", "Este proyecto no tiene adjuntos.")
                return
            lineas = [f"{a['kind']} · {a['titulo'] or a['ref']} · "
                      f"{estado[(a['kind'], a['ref'])]}" for a in lista]
            information(self.panel, "Adjuntos", "\n".join(lineas))
        self._protegido("Adjuntos", hacer)

    # -- conflictos de sincronización (§18.5) ----------------------------------------------------------
    def conflictos(self) -> list:
        return self.panel.app.sync.conflictos_de_proyectos()

    def resolver_conflicto(self, nombre: str, eleccion: str) -> str:
        r = self.panel.app.sync.resuelve_conflicto_proyecto(nombre, eleccion)
        self.panel.refresh_projects()
        return r

    def conflictos_dialogo(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        def hacer():
            lista = self.conflictos()
            if not lista:
                information(self.panel, "Conflictos de sincronización",
                            "No hay proyectos en conflicto.")
                return
            nombres = [c["nombre"] for c in lista]
            nombre, ok = QInputDialog.getItem(self.panel, "Conflicto de sincronización",
                                              "Proyecto en conflicto", nombres, 0, False)
            if not ok:
                return
            c = next(c for c in lista if c["nombre"] == nombre)
            opciones = {"Conservar la versión de este equipo": "local",
                        f"Usar la versión remota (copia «{c['copia']}»)": "remoto"}
            elegida, ok = QInputDialog.getItem(
                self.panel, "Resolver conflicto", "Los dos equipos cambiaron el proyecto. "
                "La otra versión está guardada en su copia y no se borra.",
                list(opciones), 0, False)
            if ok:
                self.resolver_conflicto(nombre, opciones[elegida])
                information(self.panel, "Conflicto resuelto",
                            "Se aplicará en la próxima sincronización.")
        self._protegido("Conflictos de sincronización", hacer)

    # -- papelera de la sincronización (borrados que llegaron del otro equipo) -------------------------
    def papelera(self) -> list:
        return self.panel.app.sync.papelera()

    def recuperar_borrado(self, nombre: str) -> str:
        n = self.panel.app.sync.recupera_de_papelera(nombre)
        self.panel.refresh_projects()
        return n

    def papelera_dialogo(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        def hacer():
            nombres = [p["nombre"] for p in self.papelera()]
            if not nombres:
                information(self.panel, "Papelera de la sincronización",
                            "No hay proyectos borrados por la sincronización.")
                return
            nombre, ok = QInputDialog.getItem(
                self.panel, "Recuperar proyecto", "El otro equipo borró estos proyectos; "
                "elige el que quieres recuperar", nombres, 0, False)
            if ok:
                self.recuperar_borrado(nombre)
                information(self.panel, "Proyecto recuperado",
                            f"«{nombre}» vuelve a estar aquí y se enviará al otro equipo.")
        self._protegido("Papelera de la sincronización", hacer)


__all__ = ["ArchivosMenu"]
