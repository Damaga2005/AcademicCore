# SPDX-License-Identifier: MIT
"""Editor visual de circuitos digitales (DL-3, §6): segundo cliente del núcleo de lienzo.

Vista sobre ``DigitalDesign`` (capa de aplicación): cada gesto es una operación del
diseño; los errores vuelven como ``ValidationError`` y se muestran en la línea de
ayuda. No hay motor aquí. Lo genérico lo pone ``ui/canvas`` (decisión D19):
``Viewport`` (zoom y desplazamiento), ``Selection`` (selección múltiple),
``SnapshotStack`` (deshacer/rehacer con etiqueta), ``SpatialIndex`` (dibujar solo lo
visible y buscar clics sin recorrer todo), ``orthogonal`` (cables), ``MiniMap`` y
los estilos IEC/ANSI. La geometría propia de las puertas está en
``ui/digital_geometria.py``, sin Qt.

Teclado (§6.5): ``V`` mover, ``W`` cable, ``I`` entrada, ``Q`` salida, ``A/O/N/X``
AND/OR/NOT/XOR, ``L`` etiqueta, ``T`` nota, ``Supr`` borrar, ``Ctrl+Z/Y``,
``Ctrl+C/X/V``, ``Ctrl+A``, ``F`` encajar, ``+/-`` zoom, flechas mover (con
``Mayús``, 5 celdas), ``R`` girar, ``M`` voltear, ``Esc`` cancelar. Solo con teclado:
sin selección, las flechas mueven el cursor de rejilla e ``Intro`` coloca la
herramienta allí; ``Tab`` recorre los elementos; con la herramienta Cable, ``Intro``
fija como origen el elemento seleccionado y una cifra ``1``–``9`` lo conecta al pin
correspondiente del elemento seleccionado después.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import (
    QKeySequence,
    QPainter,
    QShortcut,
)
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from academic_core.application.digital_design import (
    CONST0,
    CONST1,
    FLIPFLOPS,
    GATES,
    INPUT,
    JOIN,
    LABEL,
    NOTE,
    OUTPUT,
    PULLUP,
    SPLIT,
    TRISTATE,
    DigitalDesign,
)
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.domain.digital import descripcion as DESC
from academic_core.domain.digital import msi as M
from academic_core.domain.digital import visores as V
from academic_core.domain.digital.esquema import MSI, SUB
from academic_core.errors import ValidationError
from academic_core.ui import digital_geometria as G
from academic_core.ui import textos_digital as TX
from academic_core.ui.digital_lienzo import (  # noqa: F401 - se importan también desde aquí
    CELL,
    GROSOR_UNO,
    HINT_COLOCAR,
    HINTS,
    INVERTED,
    KEYS,
    LOD_PX,
    PLACEABLE,
    SYMBOL,
    TOOLS,
    LienzoDigital,
)
from academic_core.ui.regional import entrada

#: Autocompletado de herramientas (§6.2 «escribe nand y aparece»).
ALIAS = {"entrada": INPUT, "salida": OUTPUT, "sonda": OUTPUT, "led": "LED",
         "barra": "BARRA", "barra led": "BARRA", "7 segmentos": "SEG7D", "siete segmentos": "SEG7D",
         "display": "SEG7D", "visor": "SEG7D", "hex": "HEXD", "hexadecimal": "HEXD",
         "matriz": "MATRIZ", "matriz led": "MATRIZ",
         "constante 0": CONST0, "constante 1": CONST1, "cero": CONST0, "uno": CONST1,
         "etiqueta": LABEL, "nota": NOTE, "texto": NOTE, "separador": SPLIT, "unión": JOIN,
         "union": JOIN, "cable": "wire", "mover": "select", "borrar": "delete",
         "tres estados": "BUFIF1", "triestado": "BUFIF1", "bufif1": "BUFIF1", "bufif0": "BUFIF0",
         "pull-up": PULLUP, "pullup": PULLUP, "resistencia": PULLUP,
         "drenador abierto": "NAND_OD", "nand od": "NAND_OD", "not od": "NOT_OD",
         "biestable": "DFF", "flip-flop": "DFF", "biestable d": "DFF", "biestable t": "TFF",
         "biestable jk": "JKFF", "biestable sr": "SRFF", "registro": "DFF",
         "latch": "DLATCH", "latch d": "DLATCH", "cerrojo": "DLATCH",
         **{f.lower(): f for f in FLIPFLOPS},
         **{g.lower(): g for g in GATES}}
#: grupos del árbol de elementos (textos del catálogo, ``TX.tr`` donde se muestran)
NOMBRE = {INPUT: "Entradas", OUTPUT: "Salidas", CONST0: "Constantes", CONST1: "Constantes",
          LABEL: "Etiquetas", NOTE: "Notas", SPLIT: "Buses", JOIN: "Buses"}
GRUPO_PUERTAS = "Puertas"


# -- compatibilidad (zoom 1, sin desplazamiento) ---------------------------------------------
def size(el: dict) -> tuple[float, float]:
    w, h = G.tamano(el)
    return w * CELL, h * CELL


def out_pos(el: dict) -> QPointF:
    x, y = G.salida(el)
    return QPointF(x * CELL, y * CELL)


def pin_pos(el: dict, pin: int) -> QPointF:
    x, y = G.pin(el, pin)
    return QPointF(x * CELL, y * CELL)


def _resumen_msi(tipo: str) -> str:
    """Qué hace el componente MSI ``tipo`` (su documentación, con plantilla ``dd.msi.doc``:
    en el idioma en uso), recortado a 160 caracteres para el diálogo de parámetros."""
    doc = TX.mensaje(M.ayuda_doc(tipo)) if tipo in M.CATALOGO else ""
    return doc if len(doc) <= 160 else doc[:159] + "…"


class DigitalEditorView(LienzoDigital, QWidget):
    """El lienzo digital en una ventana de widgets, con sus diálogos de propiedades."""

    changed = Signal()
    hint = Signal(str)
    tool_changed = Signal(str)
    selection_changed = Signal()
    drc_actualizado = Signal()
    abrir_pedido = Signal(str)       # DL-9: abrir el interior de un bloque
    vivo_actualizado = Signal()      # DL-13: cambiaron los valores en vivo

    def __init__(self, design: DigitalDesign | None = None, parent=None):
        super().__init__(parent)
        self._empezar(design)
        self.setMinimumSize(420, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(TX.t("editor.editor_circuito_digital"))
        self.setToolTip(TX.t("editor.lienzo_circuito_digital"))
        self._refresh()


    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        self.pintar(p)
        p.end()

    def focusNextPrevChild(self, nxt: bool) -> bool:
        return False


    def edit_delay(self, eid: str) -> None:  # pragma: no cover - diálogo
        el = self.design.elements[eid]
        actual = "/".join(el.get("retardo", []))
        txt, ok = QInputDialog.getText(self, TX.t("editor.retardo_puerta"),
                                       TX.t("editor.retardo_de", eid=eid), text=actual)
        if ok:
            self.set_delay(eid, txt)


    # -- propiedades ---------------------------------------------------------------------
    def edit_properties(self, eid: str) -> None:
        el = self.design.elements[eid]
        t = el["type"]
        if t == INPUT:
            self.edit_input(eid)
        elif t == MSI:
            texto, ok = QInputDialog.getMultiLineText(
                self, TX.t("editor.parametros", v=el['componente']),
                _resumen_msi(el["componente"]) + "\n(JSON)",
                json.dumps(el.get("params", {}), ensure_ascii=False))
            if ok:
                self.set_msi_params(eid, texto)
        elif t == SUB:
            self.abrir_pedido.emit(eid)
        elif t in FLIPFLOPS:
            self.edit_flipflop(eid)
        elif t in TRISTATE:
            self.edit_delay(eid)
        elif t in GATES and t != "NOT":
            n, ok = QInputDialog.getInt(self, TX.t("editor.pines_entrada"), TX.t("editor.entradas_de", eid=eid), el["n"], 2, 8)
            if ok:
                self._do(TX.t("editor.cambiar_entradas"), self.design.set_arity, eid, n)
        elif t == LABEL:
            net, ok = QInputDialog.getText(self, TX.t("editor.etiqueta_red"), TX.t("editor.nombre_red"), text=el["net"])
            if ok:
                self._do(TX.t("editor.renombrar_red"), self.design.set_net, eid, net)
        elif t == NOTE:
            txt, ok = QInputDialog.getMultiLineText(self, TX.t("editor.nota"), TX.t("editor.dlg.texto"), el.get("text", ""))
            if ok:
                self._do(TX.t("editor.editar_nota"), self.design.set_text, eid, txt)
        elif t == OUTPUT:
            self.edit_output(eid)
        elif t in (SPLIT, JOIN):
            lo = 2 if t in (SPLIT, JOIN) else 1
            w, ok = QInputDialog.getInt(self, TX.t("editor.anchura_bus"), TX.t("editor.bits_de", eid=eid),
                                        el.get("width", 1), lo, 32)
            if ok:
                self._do(TX.t("editor.cambiar_anchura"), self.design.set_width, eid, w)


    def edit_output(self, eid: str) -> None:
        el = self.design.elements[eid]
        w, ok = QInputDialog.getInt(self, TX.t("editor.anchura_bus"), TX.t("editor.bits_de", eid=eid),
                                    el.get("width", 1), 1, 32)
        if not ok:
            return
        if w != el.get("width", 1):
            self._do(TX.t("editor.cambiar_anchura"), self.design.set_width, eid, w)
        nombres = {"sonda": TX.t("editor.sonda_valor"), "led": "LED", "barra": TX.t("editor.barra_led_2"),
                   "7seg": TX.t("editor.segmentos_g_punto"), "hex": TX.t("editor.visor_hexadecimal"),
                   "matriz": TX.t("editor.matriz_led_2")}
        actual = list(nombres).index(el.get("vista", "sonda"))
        txt, ok = QInputDialog.getItem(self, TX.t("editor.dlg.vista"), TX.t("editor.como_ve", eid=eid),
                                       list(nombres.values()), actual, False)
        if not ok:
            return
        vista = next(k for k, v in nombres.items() if v == txt)
        filas = base = None
        if vista == "matriz":
            filas, ok = QInputDialog.getInt(self, TX.t("editor.matriz"), TX.t("editor.filas_divide_anchura"),
                                            el.get("filas", 1), 1, 32)
            if not ok:
                return
        if vista == "sonda":
            base, ok = QInputDialog.getItem(self, TX.t("editor.dlg.sonda"), TX.t("editor.dlg.base"), list(V.BASES),
                                            list(V.BASES).index(el.get("base", "hex")), False)
            if not ok:
                return
        self.set_vista(eid, vista, filas, base)

    def rename_selected(self) -> None:
        if len(self.selection) != 1:
            return
        eid = next(iter(self.selection))
        new, ok = QInputDialog.getText(self, "Renombrar", TX.t("editor.nuevo_nombre", eid=eid), text=eid)
        if ok and self._do(TX.t("editor.op.renombrar"), self.design.rename, eid, new):
            self.select([new])

    def edit_flipflop(self, eid: str) -> None:
        """DL-8: flanco (o nivel, en un latch), valor inicial, asíncronas PRE'/CLR' y retardo
        de un biestable."""
        from academic_core.ui.dialogs import prompt_form
        el = self.design.elements[eid]
        latch = el["type"] == "DLATCH"
        got = prompt_form(self, (TX.t("editor.dlg.latch", eid=eid) if latch else TX.t("editor.dlg.biestable", eid=eid)), [
            ("flanco", TX.t("editor.transparente") if latch else TX.t("editor.flanco_activo"),
             [("EN = 1", "asc"), ("EN = 0", "desc")] if latch else
             [(TX.t("editor.ascendente"), "asc"), (TX.t("editor.descendente"), "desc")], "combo"),
            ("inicial", TX.t("editor.valor_inicial_q"), [("0", "0"), ("1", "1"),
                                                (TX.t("editor.x_desconocido_sin_reset"), "X")], "combo"),
            ("asincronas", TX.t("editor.entradas_asincronas_pre_clr"),
             [("No", "no"), ("Sí", "si")], "combo"),
            ("retardo", TX.t("editor.retardo_d_q_vacio") if latch else
             TX.t("editor.retardo_reloj_q_vacio"),
             (el.get("retardo") or [""])[0], "text"),
        ], context=TX.t("editor.motor_ampliado_simula_biestable"),
            primary=TX.t("desde_imagen.aplicar"))
        if got:
            def aplicar():
                self.design.set_flipflop(eid, got["flanco"],
                                         "X" if got["inicial"] == "X" else int(got["inicial"]),
                                         got["asincronas"] == "si")
                r = "/".join(entrada(x.strip()) for x in str(got.get("retardo", "")).split("/")).strip("/")
                self.design.set_delay(eid, r) if r else self.design.set_delay(eid)
            self._do(TX.t("editor.editar_biestable"), aplicar)

    def edit_input(self, eid: str) -> None:
        from academic_core.ui.dialogs import prompt_form
        el = self.design.elements[eid]
        modes = [(TX.t("editor.constante"), "const"), (TX.t("editor.alternante_toggle"), "toggle"),
                 (TX.t("editor.patron"), "pattern")]
        states = [(TX.t("editor.bajo"), "LOW"), (TX.t("editor.alto"), "HIGH")]
        got = prompt_form(self, TX.t("editor.entrada_de", eid=eid), [
            ("mode", TX.t("editor.tipo_senal"), modes, "combo"),
            ("initial", TX.t("editor.valor_si_constante"), states, "combo"),
            ("first", TX.t("editor.primer_flanco_alternante"), states, "combo"),
            ("start", TX.t("editor.inicio_s"), el["start"], "text"),
            ("period", TX.t("editor.periodo_s_alternante"), el["period"], "text"),
            ("count", TX.t("editor.no_flancos_alternante"), el["count"], "int"),
            ("step", TX.t("editor.paso_s_patron"), el["step"], "text"),
            ("states", TX.t("editor.patron_h_l"), el["states"], "text"),
            ("width", TX.t("editor.anchura_bits_bus"), el.get("width", 1), "int"),
        ], context=TX.t("editor.como_cambia_esta_entrada"), primary=TX.t("desde_imagen.aplicar"))
        if got:
            width = int(got.pop("width", 1))
            for k in ("start", "period", "step"):
                if isinstance(got.get(k), str):
                    got[k] = entrada(got[k])

            def aplicar():
                self.design.set_stimulus(eid, **got)
                self.design.set_width(eid, width)
            self._do(TX.t("editor.editar_entrada"), aplicar)


class VentanaBloque(QDialog):
    """El interior de un bloque (DL-9) en su propio lienzo."""

    def __init__(self, padre: DigitalEditorView, eid: str, diseno: DigitalDesign, parent=None):
        super().__init__(parent)
        self.padre, self.eid = padre, eid
        el = padre.design.elements[eid]
        self.es_sub = el["type"] == SUB
        nombre = el.get("nombre") if self.es_sub else el.get("componente")
        self.setWindowTitle(f"{eid}: {nombre}" + ("" if self.es_sub else TX.t("editor.solo_lectura")))
        self.setModal(False)
        lay = QVBoxLayout(self)
        self.canvas = DigitalEditorView(diseno)
        self.canvas.solo_lectura = not self.es_sub
        lay.addWidget(self.canvas, 1)
        self.estado = QLabel("" if self.es_sub else
                             TX.t("editor.elementos_puertas_estan_colocadas", v=len(diseno.elements)))
        self.estado.setWordWrap(True)
        lay.addWidget(self.estado)
        fila = QHBoxLayout()
        self.btn_vivo = QPushButton(TX.t("editor.vivo"))
        self.btn_vivo.setCheckable(True)
        self.btn_vivo.toggled.connect(self.canvas.set_live)
        fila.addWidget(self.btn_vivo)
        fila.addStretch(1)
        self.btn_aplicar = QPushButton(TX.t("editor.aplicar_subcircuito"))
        self.btn_aplicar.setVisible(self.es_sub)
        self.btn_aplicar.clicked.connect(self.aplicar)
        fila.addWidget(self.btn_aplicar)
        lay.addLayout(fila)
        self.canvas.hint.connect(self.estado.setText)
        self.resize(900, 600)
        self.canvas.fit()

    def aplicar(self) -> bool:
        if not self.es_sub:
            return False
        ok = self.padre.set_sub_design(self.eid, self.canvas.design)
        if not ok:
            self.estado.setText(TX.t("editor.no_aplico_subcircuito_tiene"))
        else:
            self.estado.setText(TX.t("editor.aplicado_subcircuito"))
        return ok


class DigitalEditorPage(QWidget):
    """Paleta y acciones + lienzo + panel lateral (DRC en vivo, árbol del circuito) + ayuda."""

    applied = Signal(str)  # diseño registrado en el servicio; carga = clave de la fuente

    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)
        self.canvas = DigitalEditorView()
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.buttons: dict[str, QPushButton] = {}
        for tool, label in TOOLS:
            b = QPushButton(TX.tr(label))
            b.setCheckable(True)
            b.setAccessibleName(TX.t("editor.herramienta", label=TX.tr(label)))
            b.clicked.connect(lambda _=False, t=tool: self.canvas.set_tool(t))
            bar.addWidget(b)
            self.buttons[tool] = b
        bar.addStretch(1)

        acts = QHBoxLayout()
        acts.setSpacing(4)

        def boton(texto, nombre, fn, tip=""):
            b = QPushButton(texto)
            b.setAccessibleName(nombre)
            b.setToolTip(tip or nombre)
            b.clicked.connect(lambda _=False: fn())
            acts.addWidget(b)
            return b
        self.btn_undo = boton("↶", TX.t("editor.deshacer"), self.canvas.undo, TX.t("editor.deshacer_ctrl_z_2"))
        self.btn_redo = boton("↷", TX.t("editor.rehacer"), self.canvas.redo, TX.t("editor.rehacer_ctrl_2"))
        boton(TX.t("editor.copiar"), TX.t("editor.copiar"), self.canvas.copy_selection, "Ctrl+C")
        boton(TX.t("editor.cortar"), TX.t("editor.cortar"), self.canvas.cut_selection, "Ctrl+X")
        boton(TX.t("editor.pegar"), TX.t("editor.pegar"), self.canvas.paste, "Ctrl+V")
        boton("⟳", TX.t("editor.girar"), self.canvas.rotate_selection, TX.t("editor.girar_r"))
        boton("⇋", TX.t("editor.voltear"), self.canvas.flip_selection, TX.t("editor.voltear_m"))
        self.align = QComboBox()
        self.align.setAccessibleName(TX.t("editor.alinear_distribuir_seleccion"))
        for label, data in ((TX.t("editor.alinear"), ""), (TX.t("editor.izquierda"), "left"), (TX.t("editor.derecha"), "right"),
                            (TX.t("editor.arriba"), "top"), (TX.t("editor.abajo"), "bottom"), (TX.t("editor.centro_horizontal"), "hcenter"),
                            (TX.t("editor.centro_vertical"), "vcenter"), (TX.t("editor.distribuir_horizontal"), "dx"),
                            (TX.t("editor.distribuir_vertical"), "dy")):
            self.align.addItem(label, data)
        self.align.activated.connect(self._align)
        acts.addWidget(self.align)
        boton("−", TX.t("editor.alejar"), lambda: self.canvas.zoom(1 / 1.2), TX.t("editor.alejar_2"))
        boton("+", TX.t("editor.acercar"), lambda: self.canvas.zoom(1.2), TX.t("editor.acercar_2"))
        boton(TX.t("editor.encajar"), TX.t("editor.encajar_ventana"), self.canvas.fit, TX.t("editor.encajar_f"))
        self.btn_grid = QPushButton(TX.t("editor.rejilla"))
        self.btn_grid.setCheckable(True)
        self.btn_grid.setChecked(True)
        self.btn_grid.toggled.connect(self._grid)
        acts.addWidget(self.btn_grid)
        self.style = QComboBox()
        self.style.setAccessibleName(TX.t("editor.estilo_simbolos"))
        self.style.addItem(TX.t("editor.iec"), "iec")
        self.style.addItem(TX.t("editor.ansi_ieee"), "ansi")
        self.style.currentIndexChanged.connect(lambda _i: self.canvas.set_style(self.style.currentData()))
        acts.addWidget(self.style)
        self.btn_live = QPushButton(TX.t("editor.vivo"))
        self.btn_live.setCheckable(True)
        self.btn_live.setAccessibleName(TX.t("editor.modo_vivo_clic_entrada"))
        self.btn_live.setToolTip(TX.t("editor.ayuda_vivo", leyenda=self.canvas.LEYENDA_VALORES))
        self.btn_live.toggled.connect(self.canvas.set_live)
        acts.addWidget(self.btn_live)
        self.btn_reiniciar = QPushButton(TX.t("editor.reiniciar"))
        self.btn_reiniciar.setAccessibleName(TX.t("editor.reiniciar_modo_vivo"))
        self.btn_reiniciar.setToolTip(TX.t("editor.vuelve_arrancar_modo_vivo"))
        self.btn_reiniciar.clicked.connect(self.canvas.reiniciar_vivo)
        acts.addWidget(self.btn_reiniciar)
        self.galeria = QComboBox()
        self.galeria.setAccessibleName(TX.t("editor.galeria_ejemplos"))
        self.galeria.addItem(TX.t("editor.galeria"), "")
        for ej in EJEMPLOS:
            self.galeria.addItem(TX.tr(ej.titulo), ej.id)
        self.galeria.activated.connect(self._galeria)
        acts.addWidget(self.galeria)
        self.buscar_tool = QLineEdit()
        self.buscar_tool.setPlaceholderText(TX.t("editor.escribe_puerta_nand_salida"))
        self.buscar_tool.setAccessibleName(TX.t("editor.elegir_herramienta_escribiendo"))
        self.buscar_tool.setMinimumWidth(200)
        comp = QCompleter(sorted(ALIAS))
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.buscar_tool.setCompleter(comp)
        self.buscar_tool.returnPressed.connect(self._tool_por_texto)
        acts.addWidget(self.buscar_tool, 1)
        self.bloque = QComboBox()
        self.bloque.setAccessibleName(TX.t("editor.colocar_componente_biblioteca"))
        self.bloque.addItem(TX.t("editor.componente"), "")
        for tipo in M.CATALOGO:
            self.bloque.addItem(tipo, tipo)
            self.bloque.setItemData(self.bloque.count() - 1, TX.mensaje(M.ayuda(tipo)),
                                    Qt.ItemDataRole.ToolTipRole)
        self.bloque.setToolTip(TX.t("editor.coloca_componente_msi_dl"))
        self.bloque.activated.connect(self._bloque)
        acts.addWidget(self.bloque)
        boton(TX.t("editor.subcircuito"), TX.t("editor.insertar_diseno_guardado_como"),
              self._insertar_sub, TX.t("editor.inserta_diseno_json_como"))
        self.btn_abrir_bloque = boton(TX.t("editor.abrir_bloque"), TX.t("editor.abrir_interior_bloque_elegido"),
                                      self._abrir_seleccion, TX.t("editor.abre_componente_subcircuito_elegido"))
        self.ventanas: list = []
        self.btn_use = QPushButton(TX.t("editor.usar_analizador"))
        self.btn_use.setProperty("class", "primary")
        self.btn_use.setToolTip(TX.t("editor.valida_circuito_anade_lista"))
        self.btn_save = QPushButton(TX.t("editor.guardar"))
        self.btn_load = QPushButton(TX.t("editor.abrir"))
        for b in (self.btn_save, self.btn_load, self.btn_use):
            acts.addWidget(b)

        # panel lateral
        self.side = QTabWidget()
        self.drc_list = QListWidget()
        self.drc_list.setAccessibleName(TX.t("editor.comprobacion_reglas_vivo"))
        self.btn_fix = QPushButton(TX.t("editor.arreglar"))
        self.btn_fix.setAccessibleName(TX.t("editor.aplicar_arreglo_sugerido"))
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.addWidget(self.drc_list, 1)
        lw.addWidget(self.btn_fix)
        self.side.addTab(w, TX.t("editor.reglas"))
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText(TX.t("editor.buscar_nombre"))
        self.filtro.setAccessibleName(TX.t("editor.buscar_elemento_nombre"))
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setAccessibleName(TX.t("editor.elementos_circuito"))
        w = QWidget()
        lw = QVBoxLayout(w)
        lw.setContentsMargins(0, 0, 0, 0)
        lw.addWidget(self.filtro)
        lw.addWidget(self.tree, 1)
        self.side.addTab(w, TX.t("editor.circuito"))
        # DL-13 (§16.1): el circuito como texto para lectores de pantalla
        self.descripcion = QPlainTextEdit()
        self.descripcion.setReadOnly(True)
        self.descripcion.setAccessibleName(TX.t("editor.descripcion.nombre"))
        self.descripcion.setToolTip(TX.t("editor.descripcion.ayuda"))
        self.side.addTab(self.descripcion, TX.t("editor.descripcion.pestana"))
        split = QSplitter()
        split.addWidget(self.canvas)
        split.addWidget(self.side)
        split.setStretchFactor(0, 4)
        split.setStretchFactor(1, 1)

        self.hint = QLabel("")
        self.hint.setObjectName("CardStatus")
        self.hint.setWordWrap(True)
        root.addLayout(bar)
        root.addLayout(acts)
        root.addWidget(split, 1)
        root.addWidget(self.hint)
        self.canvas.hint.connect(self.hint.setText)
        self.canvas.tool_changed.connect(self._sync)
        self.canvas.changed.connect(self._on_changed)
        self.canvas.drc_actualizado.connect(self._refresh_drc)
        self.side.currentChanged.connect(lambda _i: self._refresh_tree_si_visible())
        self.side.currentChanged.connect(lambda _i: self._refresh_descripcion_si_visible())
        self.canvas.vivo_actualizado.connect(self._descripcion_sucia)
        self.canvas.selection_changed.connect(self._sync_buttons)
        self.canvas.abrir_pedido.connect(self.abrir_bloque)
        self.btn_use.clicked.connect(self.apply)
        self.btn_save.clicked.connect(self._save)
        self.btn_load.clicked.connect(self._load)
        self.btn_fix.clicked.connect(self.fix_selected)
        self.drc_list.itemActivated.connect(self._goto_finding)
        self.drc_list.currentRowChanged.connect(lambda _r: self._sync_buttons())
        self.tree.itemClicked.connect(self._goto_item)
        self.filtro.textChanged.connect(lambda _t: self._refresh_tree())
        QShortcut(QKeySequence("F2"), self, activated=self.canvas.rename_selected)
        QShortcut(QKeySequence("/"), self, activated=self.buscar_tool.setFocus)
        QShortcut(QKeySequence("Ctrl+Shift+D"), self, activated=self.mostrar_descripcion)
        self.canvas.set_tool("select")
        self._refresh_side()

    # -- acciones ----------------------------------------------------------------------
    def _sync(self, tool: str) -> None:
        for t, b in self.buttons.items():
            b.setChecked(t == tool)

    def _sync_buttons(self) -> None:
        self.btn_undo.setEnabled(self.canvas.history.can_undo)
        self.btn_redo.setEnabled(self.canvas.history.can_redo)
        self.btn_undo.setToolTip(TX.t("editor.deshacer_ctrl_z", undo_label=self.canvas.history.undo_label))
        self.btn_redo.setToolTip(TX.t("editor.rehacer_ctrl", redo_label=self.canvas.history.redo_label))
        f = self._selected_finding()
        self.btn_fix.setEnabled(bool(f) and self.canvas.design.arreglable(f))

    def _grid(self, on: bool) -> None:
        self.canvas.show_grid = on
        self.canvas.update()

    def _align(self, _i: int) -> None:
        how = self.align.currentData()
        self.align.setCurrentIndex(0)
        if how in ("dx", "dy"):
            self.canvas.distribute_selection(how[1])
        elif how:
            self.canvas.align_selection(how)

    def _galeria(self, _i: int) -> None:
        eid = self.galeria.currentData()
        self.galeria.setCurrentIndex(0)
        if eid:
            self.load_example(eid)

    def load_example(self, eid: str) -> None:
        self.canvas.set_design(ejemplo(eid))
        self.canvas.fit()
        self.hint.setText(TX.t("editor.ejemplo_cargado_modificalo_compruebalo"))

    def _tool_por_texto(self) -> None:
        self.select_tool_by_text(self.buscar_tool.text())

    def select_tool_by_text(self, text: str) -> bool:
        t = ALIAS.get(text.strip().lower())
        if t is None:
            cands = [k for k in ALIAS if k.startswith(text.strip().lower())] if text.strip() else []
            t = ALIAS[cands[0]] if len(cands) == 1 else None
        if t is None:
            self.hint.setText(TX.t("editor.no_conozco_prueba_nand", text=text))
            return False
        self.canvas.set_tool(t)
        self.buscar_tool.clear()
        self.canvas.setFocus()
        return True

    def _refresh_side(self) -> None:
        self._refresh_drc()
        self._tree_sucio = True
        self._refresh_tree_si_visible()
        self._descripcion_sucia()

    # -- DL-13 (§16.1): descripción textual -------------------------------------------
    _desc_sucia = True

    def _descripcion_sucia(self) -> None:
        d = self.canvas.design
        self.canvas.setAccessibleDescription(DESC.resumen(d.elements, d.wires, TX.textos_descripcion()))
        self._desc_sucia = True
        self._refresh_descripcion_si_visible()

    def _refresh_descripcion_si_visible(self) -> None:
        """Como el árbol: solo se rehace si se está viendo (con miles de elementos cuesta)."""
        if self._desc_sucia and self.side.currentWidget() is self.descripcion:
            self.refresh_descripcion()

    def texto_descripcion(self) -> str:
        c = self.canvas
        d = c.design
        valor = c.live_value if c.live else None
        textos = TX.textos_descripcion()
        lineas = [DESC.resumen(d.elements, d.wires, textos)]
        if c.live:
            lineas.append(TX.t("editor.descripcion.en_vivo"))
        return "\n".join([*lineas, "", *DESC.describir(d.elements, d.wires, valor, textos)])

    def refresh_descripcion(self) -> None:
        self._desc_sucia = False
        barra = self.descripcion.verticalScrollBar().value()
        self.descripcion.setPlainText(self.texto_descripcion())
        self.descripcion.verticalScrollBar().setValue(barra)

    def mostrar_descripcion(self) -> None:
        """Ctrl+Mayús+D: abre la descripción y pone el foco en ella (lector de pantalla)."""
        self.side.setCurrentWidget(self.descripcion)
        self._refresh_descripcion_si_visible()
        self.descripcion.setFocus()

    def _on_changed(self) -> None:
        self._tree_sucio = True
        self._refresh_tree_si_visible()
        self._descripcion_sucia()
        if self.canvas.drc_pendiente:
            self.drc_list.clear()
            self.drc_list.addItem(TX.t("editor.comprobando_reglas"))
        self._sync_buttons()

    def _refresh_drc(self) -> None:
        self.drc_list.clear()
        hallazgos = self.canvas.ultimos_hallazgos
        for f in hallazgos[:500]:
            item = QListWidgetItem(f"{ {'error': '✘', 'aviso': '!', 'info': '·'}[f.gravedad]} "
                                   f"{f.regla} {f.elemento}: {TX.mensaje(f.mensaje)} — {TX.mensaje(f.arreglo)}")
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.drc_list.addItem(item)
        if len(hallazgos) > 500:
            self.drc_list.addItem(TX.t("editor.hallazgos_mas", v=len(hallazgos) - 500))
        if not hallazgos:
            self.drc_list.addItem(TX.t("editor.sin_hallazgos"))
        self._sync_buttons()

    _tree_sucio = True

    def _refresh_tree_si_visible(self) -> None:
        """El árbol solo se rehace si se está viendo (con miles de elementos cuesta)."""
        if self._tree_sucio and self.side.currentIndex() == 1:
            self._refresh_tree()

    def _refresh_tree(self) -> None:
        self._tree_sucio = False
        self.tree.clear()
        filtro = self.filtro.text().strip().lower()
        grupos: dict[str, QTreeWidgetItem] = {}
        for eid, e in self.canvas.design.elements.items():
            extra = e.get("net") or e.get("text") or ""
            if filtro and filtro not in eid.lower() and filtro not in str(extra).lower():
                continue
            g = NOMBRE.get(e["type"], GRUPO_PUERTAS)
            if g not in grupos:
                grupos[g] = QTreeWidgetItem([TX.tr(g)])
                self.tree.addTopLevelItem(grupos[g])
            it = QTreeWidgetItem([f"{eid} ({e['type']}{' ' + str(extra)[:20] if extra else ''})"])
            it.setData(0, Qt.ItemDataRole.UserRole, eid)
            grupos[g].addChild(it)
        self.tree.expandAll()

    def _goto_item(self, item, _col=0) -> None:
        eid = item.data(0, Qt.ItemDataRole.UserRole)
        if eid:
            self.canvas.select([eid])
            self.canvas.center_on(eid)

    def _selected_finding(self):
        it = self.drc_list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _goto_finding(self, item) -> None:
        f = item.data(Qt.ItemDataRole.UserRole)
        if f and f.elemento in self.canvas.design.elements:
            self.canvas.select([f.elemento])
            self.canvas.center_on(f.elemento)

    def fix_selected(self) -> str | None:
        f = self._selected_finding()
        return self.canvas.fix(f) if f else None

    def apply(self) -> str | None:
        try:
            key = self.service.register_design(self.canvas.design)
        except ValidationError as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        self.hint.setText(TX.t("editor.circuito_listo_eligelo_circuito"))
        self.applied.emit(key)
        return key

    # -- DL-9: bloques ------------------------------------------------------------------
    def _bloque(self, _i: int) -> None:
        tipo = self.bloque.currentData()
        self.bloque.setCurrentIndex(0)
        if tipo:
            self.insertar_bloque(tipo)

    def insertar_bloque(self, tipo: str, params: dict | None = None) -> str | None:
        """Coloca un componente junto al cursor de rejilla (parámetros de ejemplo si no se
        dan)."""
        gx, gy = self.canvas._cursor
        p = M.PLANTILLAS.get(tipo, {}) if params is None else params
        return self.canvas.place_msi(tipo, json.loads(json.dumps(p)), int(gx), int(gy))

    def insertar_sub_de_archivo(self, path: str) -> str | None:
        try:
            with open(path, "rb") as fh:
                d = DigitalDesign.from_json(fh.read(4_000_000))
        except (ValidationError, OSError) as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        gx, gy = self.canvas._cursor
        return self.canvas.place_sub(d, d.name or "sub", int(gx), int(gy))

    def _insertar_sub(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, TX.t("editor.insertar_subcircuito"), "", TX.t("editor.json_json"))
        if path:
            self.insertar_sub_de_archivo(path)

    def _abrir_seleccion(self) -> None:
        sel = list(self.canvas.selection)
        if len(sel) == 1:
            self.abrir_bloque(sel[0])
        else:
            self.hint.setText(TX.t("editor.elige_componente_subcircuito_abrirlo"))

    def abrir_bloque(self, eid: str):
        """Ventana con el interior del bloque: el de un componente, de solo lectura; el de
        un subcircuito, editable, y «Aplicar» lo escribe de vuelta (un paso de deshacer)."""
        try:
            d = self.canvas.design.abrir(eid)
        except ValidationError as exc:
            self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
            return None
        v = VentanaBloque(self.canvas, eid, d, self)
        self.ventanas = [x for x in self.ventanas if x.isVisible()] + [v]
        v.show()
        return v

    def _save(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self, TX.t("editor.guardar_diseno"), f"{self.canvas.design.name}.json", TX.t("editor.json_json"))
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.canvas.design.to_json())

    def _load(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, TX.t("editor.abrir_diseno"), "", TX.t("editor.json_json"))
        if path:
            try:
                with open(path, "rb") as fh:
                    self.canvas.set_design(DigitalDesign.from_json(fh.read(4_000_000)))
            except (ValidationError, OSError) as exc:
                self.hint.setText(TX.error(exc, str(exc).removeprefix("INVALID_DESIGN: ")))
