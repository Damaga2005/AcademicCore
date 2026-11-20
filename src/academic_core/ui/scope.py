# SPDX-License-Identifier: MIT
"""CI-7: el osciloscopio del laboratorio (§17.5).

La forma de onda con **cursores** y **medidas** ✓, sobre el núcleo de gráficas
compartido (:mod:`academic_core.ui.plot` ✓).

El widget es una **vista** ✓: recibe los datos ya resueltos (los canales del
``ScopeData`` ✓) y los pinta ✓.  Las medidas las calcula el **dominio**
(``circuits.simulacion.mide`` ✓, §8.9.4 ✓) y aquí solo se muestran ✓.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.especificacion import PanelEspecificacion
from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, Marcador, PlotWidget

#: Tope de marcadores de evento que se pintan (un ruido cruza el nivel miles de
#: veces); si hay más, se dice cuántos hay y cuántos se ven.
MAX_EVENTOS = 200


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


class ScopePlot(QWidget):
    """El osciloscopio: los canales, los cursores y las medidas ✓."""

    #: CI-7 ola 38: la vista horizontal cambió (zoom/pan de cualquier carril).
    vista_cambiada = Signal(object)
    #: CI-7 ola 39: un clic sobre una traza (nombre de la curva, p. ej. «vout»).
    curva_elegida = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Osciloscopio")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Forma de onda")
        # CI-7 ola 37 (§8.9.1): la forma de onda puede verse superpuesta (una
        # gráfica) o apilada (un carril por canal, con el eje de tiempo enlazado).
        self._carriles: list = []
        self.carriles = QWidget()
        self.carriles.setAccessibleName("Carriles de la forma de onda")
        self._lista_carriles = QVBoxLayout(self.carriles)
        self._lista_carriles.setContentsMargins(0, 0, 0, 0)
        self.pila = QStackedWidget()
        self.pila.addWidget(self.grafica)
        self.pila.addWidget(self.carriles)
        self.grafica.vista_cambiada.connect(lambda _v: self._propaga_vista(self.grafica))
        self.grafica.curva_elegida.connect(lambda _i, n: self.curva_elegida.emit(n))

        self.etiqueta_medidas = QLabel("")
        self.etiqueta_medidas.setWordWrap(True)
        self.etiqueta_medidas.setAccessibleName("Medidas")

        # CI-7 ola 41 (§8.9.1): entradas lógicas independientes (sondas lógicas
        # o vectores CSV) en su propio carril, con el tiempo enlazado.
        self.logica = PlotWidget()
        self.logica.setAccessibleName("Entradas lógicas")
        self.logica.setMinimumHeight(140)
        self.logica.setVisible(False)
        self.logica.vista_cambiada.connect(lambda _v: self._propaga_vista(self.logica))
        self.logica.curva_elegida.connect(lambda _i, n: self.curva_elegida.emit(n))
        onda = QWidget()
        caja_onda = QVBoxLayout(onda)
        caja_onda.setContentsMargins(0, 0, 0, 0)
        caja_onda.addWidget(self.pila, 3)
        caja_onda.addWidget(self.logica, 2)

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Osciloscopio")
        self.pestanas.addTab(onda, "Forma de onda")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        self._forma = QFormLayout()
        self._forma.setContentsMargins(0, 0, 0, 0)
        self._forma.addRow(self.etiqueta_medidas)
        # CI-7 (reapertura, §8.10): el modo X-Y (Lissajous) con dos canales.
        self.modo_xy = QCheckBox("modo X-Y (canal 1 en X, canal 2 en Y)")
        self.modo_xy.setAccessibleName("Modo X-Y")
        self.modo_xy.setEnabled(False)
        self.modo_xy.toggled.connect(self._repinta)
        self.etiqueta_xy = QLabel("")
        self.etiqueta_xy.setWordWrap(True)
        self.etiqueta_xy.setAccessibleName("Lectura X-Y")
        self._forma.addRow(self.modo_xy)
        self._forma.addRow(self.etiqueta_xy)
        # CI-7 ola 17 (§8.10): la sonda real carga el circuito (R ∥ C).
        self.sonda = QComboBox()
        self.sonda.setAccessibleName("Sonda del osciloscopio")
        for texto, clave in (("ideal (no carga)", None),
                             ("×1: 1 MΩ ∥ 100 pF", "x1"),
                             ("×10: 10 MΩ ∥ 15 pF", "x10")):
            self.sonda.addItem(texto, clave)
        self.etiqueta_sonda = QLabel("")
        self.etiqueta_sonda.setWordWrap(True)
        self.etiqueta_sonda.setAccessibleName("Carga de la sonda")
        self._forma.addRow("Sonda:", self.sonda)
        self._forma.addRow(self.etiqueta_sonda)
        # CI-7 ola 19 (§8.10): ancho de banda finito del canal (un polo).
        from academic_core.domain.circuits.circuits.ancho_banda import (
            ANCHOS_OSCILOSCOPIO,
        )
        self.ancho_banda = QComboBox()
        self.ancho_banda.setAccessibleName("Ancho de banda del osciloscopio")
        for valor in ANCHOS_OSCILOSCOPIO:
            self.ancho_banda.addItem("sin límite" if valor is None else _hz(valor), valor)
        self.ancho_banda.currentIndexChanged.connect(self._repinta)
        self.etiqueta_bw = QLabel("")
        self.etiqueta_bw.setWordWrap(True)
        self.etiqueta_bw.setAccessibleName("Ancho de banda del canal")
        self._forma.addRow("Ancho de banda:", self.ancho_banda)
        self._forma.addRow(self.etiqueta_bw)
        # CI-7 ola 20 (§8.10): medidas reales t[s], v[V] contra el canal 1.
        from academic_core.ui.medidas_import import ImportadorMedidas
        self.medidas = ImportadorMedidas(base_x="s", base_y="V")
        self.medidas.cambiado.connect(self._repinta)
        self._forma.addRow(self.medidas)
        # CI-7 ola 29 (§8.9.1, §8.9.3): cursores A/B con Δt, ΔV, pendiente y
        # 1/Δt, y búsqueda de pico y de cruce. Lo calcula el dominio
        # (``circuits.cursores``); aquí solo se piden y se enseñan.
        self._construye_cursores()
        # CI-7 ola 35 (§8.10): resolución vertical, ruido y promedio
        from PySide6.QtWidgets import QDoubleSpinBox
        self.bits = QComboBox()
        self.bits.setAccessibleName("Resolución vertical del osciloscopio")
        for texto, valor in (("ideal", None), ("8 bits", 8), ("10 bits", 10), ("12 bits", 12)):
            self.bits.addItem(texto, valor)
        self.ruido = QDoubleSpinBox()
        self.ruido.setAccessibleName("Ruido del osciloscopio (σ en mV)")
        self.ruido.setDecimals(3)
        self.ruido.setRange(0.0, 1e6)
        self.ruido.setSuffix(" mV σ")
        self.promedios = QComboBox()
        self.promedios.setAccessibleName("Promedios del osciloscopio")
        for n in (1, 4, 16, 64):
            self.promedios.addItem(str(n), n)
        for w in (self.bits, self.promedios):
            w.currentIndexChanged.connect(self._repinta)
        self.ruido.editingFinished.connect(self._repinta)
        self.etiqueta_adquisicion = QLabel("")
        self.etiqueta_adquisicion.setWordWrap(True)
        self.etiqueta_adquisicion.setAccessibleName("Adquisición del osciloscopio")
        fila_adq = QHBoxLayout()
        for w in (QLabel("resolución:"), self.bits, QLabel("ruido:"), self.ruido,
                  QLabel("promedio:"), self.promedios):
            fila_adq.addWidget(w)
        self._forma.addRow("Adquisición:", fila_adq)
        self._forma.addRow(self.etiqueta_adquisicion)
        # CI-7 ola 36 (§8.10): disparo normal / auto / single. Se aplica al
        # volver a simular (el disparo se resuelve en el dominio, no aquí).
        self.disparo_modo = QComboBox()
        self.disparo_modo.setAccessibleName("Modo de disparo del osciloscopio")
        for texto, valor in (("ventana fija (sin disparo)", None), ("normal", "normal"),
                             ("auto", "auto"), ("single", "single")):
            self.disparo_modo.addItem(texto, valor)
        self.disparo_nivel = QLineEdit("0")
        self.disparo_nivel.setAccessibleName("Nivel de disparo (V)")
        self.disparo_pendiente = QComboBox()
        self.disparo_pendiente.setAccessibleName("Pendiente de disparo")
        for texto, valor in (("flanco ↑", "rising"), ("flanco ↓", "falling"),
                             ("ambos", "either")):
            self.disparo_pendiente.addItem(texto, valor)
        self.etiqueta_disparo = QLabel("")
        self.etiqueta_disparo.setWordWrap(True)
        self.etiqueta_disparo.setAccessibleName("Estado del disparo")
        fila_disp = QHBoxLayout()
        for w in (self.disparo_modo, QLabel("nivel:"), self.disparo_nivel,
                  self.disparo_pendiente):
            fila_disp.addWidget(w)
        self._forma.addRow("Disparo:", fila_disp)
        self._forma.addRow(self.etiqueta_disparo)
        # CI-7 ola 37 (§8.9.1, §8.9.3): lin/log, carriles apilados, carril
        # digital con histéresis y marcadores de evento.
        self.disposicion = QComboBox()
        self.disposicion.setAccessibleName("Disposición de los canales")
        self.disposicion.addItem("superpuestos", "superpuesto")
        self.disposicion.addItem("apilados (un carril por canal)", "apilado")
        self.escala_x = QComboBox()
        self.escala_x.setAccessibleName("Escala del eje de tiempo")
        self.escala_y = QComboBox()
        self.escala_y.setAccessibleName("Escala del eje vertical")
        for caja in (self.escala_x, self.escala_y):
            caja.addItem("lineal", False)
            caja.addItem("logarítmica", True)
        self.digital = QCheckBox("carril digital del canal de los cursores")
        self.digital.setAccessibleName("Carril digital")
        self.umbral_digital = QLineEdit()
        self.umbral_digital.setAccessibleName("Umbral alto del carril digital (V)")
        self.umbral_digital.setPlaceholderText("umbral (vacío: punto medio)")
        self.histeresis_digital = QLineEdit("0")
        self.histeresis_digital.setAccessibleName("Histéresis del carril digital (V)")
        self.eventos = QCheckBox("marcar eventos (cruces del nivel, máximo y mínimo)")
        self.eventos.setAccessibleName("Marcadores de evento")
        # CI-7 ola 38: sobreimpulso Mp y línea de especificación del canal de los cursores
        self.sobreimpulso = QCheckBox("anotar el sobreimpulso Mp (respuesta al escalón)")
        self.sobreimpulso.setAccessibleName("Sobreimpulso Mp")
        self.sobreimpulso.toggled.connect(self._repinta)
        self.especificacion = PanelEspecificacion("V", "s")
        self.especificacion.cambiado.connect(self._repinta)
        self.mp = None
        self._lineas_spec = ()
        for w in (self.disposicion, self.escala_x, self.escala_y):
            w.currentIndexChanged.connect(self._repinta)
        for w in (self.digital, self.eventos):
            w.toggled.connect(self._repinta)
        for w in (self.umbral_digital, self.histeresis_digital):
            w.editingFinished.connect(self._repinta)
        self.etiqueta_carriles = QLabel("")
        self.etiqueta_carriles.setWordWrap(True)
        self.etiqueta_carriles.setAccessibleName("Carriles y eventos")
        fila_vista = QHBoxLayout()
        for w in (self.disposicion, QLabel("t:"), self.escala_x, QLabel("v:"),
                  self.escala_y):
            fila_vista.addWidget(w)
        fila_dig = QHBoxLayout()
        for w in (self.digital, self.umbral_digital, QLabel("histéresis:"),
                  self.histeresis_digital):
            fila_dig.addWidget(w)
        self._forma.addRow("Vista:", fila_vista)
        self._forma.addRow(fila_dig)
        self._forma.addRow(self.eventos)
        self._forma.addRow(self.sobreimpulso)
        self._forma.addRow(self.especificacion)
        self._forma.addRow(self.etiqueta_carriles)
        self._construye_logica()
        self.digital_ab = None
        self.eventos_ab = ()
        self._ultimo = None
        self.lissajous = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(self._forma)

    # -- CI-7 ola 41: entradas lógicas independientes ----------------------
    def _construye_logica(self) -> None:
        from academic_core.domain.circuits.circuits.entradas_logicas import FAMILIAS
        self.entradas = QLineEdit()
        self.entradas.setAccessibleName("Entradas lógicas (nombre=red)")
        self.entradas.setPlaceholderText("p. ej. D0=in, D1=out (se aplican al simular)")
        self.familia = QComboBox()
        self.familia.setAccessibleName("Familia lógica")
        for nombre in FAMILIAS:
            self.familia.addItem(nombre, nombre)
        self.familia.addItem("personalizada", "personalizada")
        self.vil = QLineEdit()
        self.vil.setAccessibleName("V_IL de la familia personalizada (V)")
        self.vil.setPlaceholderText("V_IL")
        self.vih = QLineEdit()
        self.vih.setAccessibleName("V_IH de la familia personalizada (V)")
        self.vih.setPlaceholderText("V_IH")
        self.base_bus = QComboBox()
        self.base_bus.setAccessibleName("Base del bus")
        self.base_bus.addItem("sin bus", None)
        for b in ("hex", "dec", "bin"):
            self.base_bus.addItem(f"bus en {b}", b)
        self.importar_logico = QPushButton("Importar vectores CSV…")
        self.importar_logico.setAccessibleName("Importar vectores lógicos desde CSV")
        self.importar_logico.clicked.connect(self._elige_csv_logico)
        self.etiqueta_logica = QLabel("")
        self.etiqueta_logica.setWordWrap(True)
        self.etiqueta_logica.setAccessibleName("Lectura de las entradas lógicas")
        for w in (self.familia, self.base_bus):
            w.currentIndexChanged.connect(self._repinta_logica)
        for w in (self.vil, self.vih):
            w.editingFinished.connect(self._repinta_logica)
        fila = QHBoxLayout()
        for w in (self.entradas, self.familia, self.vil, self.vih, self.base_bus,
                  self.importar_logico):
            fila.addWidget(w)
        self._forma.addRow("Lógicas:", fila)
        self._forma.addRow(self.etiqueta_logica)
        self._fuente_logica = None    # ("sondas", ScopeData) | ("csv", nombres, canales)
        self.logicos = ()             # ((nombre, Logico), ...) de la última vista
        self.tramos_bus = ()

    def entradas_logicas(self) -> tuple:
        """``((nombre, red), ...)`` de las entradas lógicas pedidas; con un
        texto que no se entiende, ``()`` y el motivo en la etiqueta."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.entradas_logicas import (
            parsea_asignaciones,
        )
        try:
            return parsea_asignaciones(self.entradas.text())
        except EntradaInvalida as exc:
            self.etiqueta_logica.setText(f"entradas lógicas no válidas: {exc}")
            return ()

    def _elige_csv_logico(self) -> None:
        from pathlib import Path
        from PySide6.QtWidgets import QFileDialog
        ruta, _ = QFileDialog.getOpenFileName(self, "Vectores lógicos", "",
                                              "CSV (*.csv *.txt)")
        if ruta:
            self.importar_logico_texto(Path(ruta).read_text(encoding="utf-8"))

    def importar_logico_texto(self, texto: str) -> bool:
        """Vectores ``t, D0, D1, …`` (0/1/X/Z) como entradas lógicas."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.entradas_logicas import (
            importa_logico_csv,
        )
        try:
            nombres, canales = importa_logico_csv(texto)
        except EntradaInvalida as exc:
            self.etiqueta_logica.setText(f"vectores no importados: {exc}")
            return False
        self._fuente_logica = ("csv", nombres, canales)
        self._repinta_logica()
        return True

    def fijar_logico(self, datos, avisos=()) -> None:
        """Las sondas lógicas de la corrida (un ``ScopeData`` con un canal por
        entrada, en voltios y en la misma ventana que el osciloscopio)."""
        self._fuente_logica = None if datos is None else ("sondas", datos)
        self._avisos_logica = tuple(avisos)
        self._repinta_logica()

    def _repinta_logica(self, *_args) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.entradas_logicas import (
            FAMILIAS, bus, formatea, nivel_logico, umbrales,
        )
        fuente = self._fuente_logica
        avisos = list(getattr(self, "_avisos_logica", ()))
        self.logicos, self.tramos_bus = (), ()
        if fuente is None:
            self.logica.setVisible(False)
            self.etiqueta_logica.setText("; ".join(avisos))
            return
        partes = []
        if fuente[0] == "sondas":
            familia = self.familia.currentData()
            try:
                vil, vih = umbrales(familia, self.vil.text().strip() or None,
                                    self.vih.text().strip() or None)
            except EntradaInvalida as exc:
                self.logica.setVisible(False)
                self.etiqueta_logica.setText(f"umbrales no válidos: {exc}")
                return
            logicos = []
            for canal in getattr(fuente[1], "channels", ()):
                nombre = canal.probe_key.split(":", 1)[-1]
                logicos.append((nombre, nivel_logico(tuple(zip(canal.times, canal.raw)),
                                                     vil, vih)))
            desc = FAMILIAS[familia][2] if familia in FAMILIAS else "personalizada"
            partes.append(f"sondas lógicas ({desc}): V_IL = {vil} V, V_IH = {vih} V; "
                          "entre los dos, X")
        else:
            logicos = list(zip(fuente[1], fuente[2]))
            partes.append(f"vectores importados: {len(logicos)} canal(es), retención "
                          "de orden cero (cada fila vale hasta la siguiente)")
        self.logicos = tuple(logicos)
        curvas, marcadores = [], []
        paso = Decimal("1.5")
        for k, (nombre, lg) in enumerate(self.logicos):
            base = paso * k
            definidos, indef = [], []
            for a, b, n in lg.tramos:
                if n == "X":
                    indef.append(((a, base + Decimal("0.5")), (b, base + Decimal("0.5"))))
                    y = None
                else:
                    y = base + (1 if n == "1" else 0)
                if y is not None:
                    definidos.extend(((a, y), (b, y)))
                elif definidos:
                    curvas_tramo = tuple(definidos)
                    curvas.append(Curva(nombre=nombre, puntos=curvas_tramo, eje="izq",
                                        estilo="continua", color=COLORES[k % len(COLORES)]))
                    definidos = []
            if definidos:
                curvas.append(Curva(nombre=nombre, puntos=tuple(definidos), eje="izq",
                                    estilo="continua", color=COLORES[k % len(COLORES)]))
            for seg in indef:
                curvas.append(Curva(nombre=f"{nombre} (X)", puntos=seg, eje="izq",
                                    estilo="punteada", color=COLORES[k % len(COLORES)]))
            n_trans = len(lg.transiciones)
            n_x = sum(1 for t in lg.tramos if t[2] == "X")
            partes.append(f"{nombre}: {_plural(n_trans, 'cambio', 'cambios')}, "
                          f"{_plural(n_x, 'tramo', 'tramos')} X")
        base_bus = self.base_bus.currentData()
        n_carriles = len(self.logicos)
        if base_bus is not None and self.logicos:
            self.tramos_bus = bus([lg for _n, lg in self.logicos])
            y = paso * n_carriles + Decimal("0.5")
            nombre_bus = f"bus[{n_carriles - 1}:0]"
            for tr in self.tramos_bus[:200]:
                curvas.append(Curva(nombre=nombre_bus, puntos=((tr.t_ini, y), (tr.t_fin, y)),
                                    eje="izq", estilo="continua" if tr.valor is not None
                                    else "punteada", color="secondary"))
                marcadores.append(Marcador((tr.t_ini + tr.t_fin) / 2, y,
                                           formatea(tr, base_bus)))
            partes.append(f"{nombre_bus} ({self.logicos[0][0]} es el bit 0): "
                          f"{_plural(len(self.tramos_bus), 'tramo', 'tramos')}"
                          + (", se rotulan los 200 primeros" if len(self.tramos_bus) > 200
                             else ""))
            n_carriles += 1
        ejes = Ejes(etiqueta_x="t", unidad_x="s", etiqueta_izq="lógicas",
                    y_min=Decimal("-0.25"), y_max=paso * max(1, n_carriles))
        self.logica.fijar(ejes, tuple(curvas), (), tuple(marcadores))
        self.logica.fijar_vista_x(self.grafica.zoom, self.grafica.desplazamiento)
        self.logica.setVisible(bool(self.logicos))
        self.etiqueta_logica.setText(" · ".join(partes + avisos))

    def _construye_cursores(self) -> None:
        self.canal_cursores = QComboBox()
        self.canal_cursores.setAccessibleName("Canal de los cursores")
        self.canal_cursores.currentIndexChanged.connect(self._repinta)
        self.cursor_a = QLineEdit()
        self.cursor_a.setAccessibleName("Cursor A (tiempo)")
        self.cursor_a.setPlaceholderText("t de A, p. ej. 0.001")
        self.cursor_b = QLineEdit()
        self.cursor_b.setAccessibleName("Cursor B (tiempo)")
        self.cursor_b.setPlaceholderText("t de B")
        for campo in (self.cursor_a, self.cursor_b):
            campo.editingFinished.connect(self._repinta)
        self.nivel_cruce = QLineEdit("0")
        self.nivel_cruce.setAccessibleName("Nivel del cruce")
        self.boton_pico_max = QPushButton("A → máximo")
        self.boton_pico_max.setAccessibleName("Cursor A al máximo entre A y B")
        self.boton_pico_min = QPushButton("A → mínimo")
        self.boton_pico_min.setAccessibleName("Cursor A al mínimo entre A y B")
        self.boton_cruce = QPushButton("B → siguiente cruce")
        self.boton_cruce.setAccessibleName("Cursor B al siguiente cruce del nivel tras A")
        self.boton_pico_max.clicked.connect(lambda: self._pico("max"))
        self.boton_pico_min.clicked.connect(lambda: self._pico("min"))
        self.boton_cruce.clicked.connect(self._cruce)
        self.etiqueta_cursores = QLabel("cursores A/B: sin poner")
        self.etiqueta_cursores.setWordWrap(True)
        self.etiqueta_cursores.setAccessibleName("Lectura de los cursores A/B")
        self.lectura_ab = None
        fila = QHBoxLayout()
        for w in (QLabel("A:"), self.cursor_a, QLabel("B:"), self.cursor_b,
                  QLabel("canal:"), self.canal_cursores):
            fila.addWidget(w)
        botones = QHBoxLayout()
        for w in (self.boton_pico_max, self.boton_pico_min, QLabel("nivel:"),
                  self.nivel_cruce, self.boton_cruce):
            botones.addWidget(w)
        self._forma.addRow("Cursores:", fila)
        self._forma.addRow(botones)
        self._forma.addRow(self.etiqueta_cursores)

    def disparo(self, canal: str, duracion):
        """El ``TriggerSpec`` elegido para el ``canal`` (o ``None`` si es una
        ventana fija). Ventana: de 0 a la mitad de ``duracion`` tras el cruce."""
        from academic_core.domain.circuits.lab.model import TriggerSpec
        modo = self.disparo_modo.currentData()
        if modo is None:
            return None
        try:
            nivel = Decimal(self.disparo_nivel.text().strip().replace(",", "."))
            if not nivel.is_finite():
                raise ValueError
        except (ArithmeticError, ValueError):
            self.etiqueta_disparo.setText("disparo: nivel no numérico; ventana fija")
            return None
        return TriggerSpec(canal, nivel, self.disparo_pendiente.currentData(),
                           Decimal(0), Decimal(duracion) / 2, Decimal(0), modo)

    def fijar_estado_disparo(self, scope, lectura=None) -> None:
        """Dice en texto qué pasó con el disparo (§17.7)."""
        modo = self.disparo_modo.currentData()
        if modo is None:
            self.etiqueta_disparo.setText("")
        elif scope is None:
            estado = getattr(lectura, "status", "?")
            detalle = getattr(lectura, "reason", "") or ""
            self.etiqueta_disparo.setText(
                f"disparo {modo}: sin captura [{estado}] {detalle}".strip())
        elif getattr(scope, "free_run", False):
            self.etiqueta_disparo.setText(
                "disparo auto: no hubo cruce; captura libre desde el inicio")
        elif getattr(scope, "trigger_time", None) is not None:
            self.etiqueta_disparo.setText(
                f"disparo {modo}: cruce en t = {float(scope.trigger_time):.6g} s")

    def _puntos_cursores(self) -> tuple:
        """Los puntos del canal elegido tal como se ven (con su BW)."""
        if self._ultimo is None:
            return ()
        canales = getattr(self._ultimo[0], "channels", ())
        i = self.canal_cursores.currentIndex()
        if not 0 <= i < len(canales):
            return ()
        canal = canales[i]
        return tuple(zip(canal.times, self._vista(canal, self.ancho_banda.currentData())))

    @staticmethod
    def _lee(campo):
        texto = campo.text().strip()
        return texto or None

    def _pico(self, tipo: str) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.cursores import pico
        try:
            res = pico(self._puntos_cursores(), self._lee(self.cursor_a),
                       self._lee(self.cursor_b), tipo=tipo)
        except EntradaInvalida as exc:
            self.etiqueta_cursores.setText(f"cursores: {exc}")
            return
        if res is None:
            self.etiqueta_cursores.setText("cursores: el tramo A–B no corta la traza")
            return
        self.cursor_a.setText(str(res[0]))
        self._repinta()

    def _cruce(self) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.cursores import siguiente_cruce
        puntos = self._puntos_cursores()
        if not puntos:
            self.etiqueta_cursores.setText("cursores: no hay traza")
            return
        desde = self._lee(self.cursor_a) or str(puntos[0][0])
        try:
            x = siguiente_cruce(puntos, self.nivel_cruce.text(), desde)
        except EntradaInvalida as exc:
            self.etiqueta_cursores.setText(f"cursores: {exc}")
            return
        if x is None:
            self.etiqueta_cursores.setText(
                f"cursores: no hay cruce del nivel {self.nivel_cruce.text()} tras A")
            return
        self.cursor_b.setText(str(x))
        self._repinta()

    def _cursores_ab(self) -> tuple:
        """Los ``Cursor`` A y B que hay que dibujar, y la lectura en texto."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.cursores import lectura_ab
        xa, xb = self._lee(self.cursor_a), self._lee(self.cursor_b)
        self.lectura_ab = None
        if xa is None and xb is None:
            self.etiqueta_cursores.setText("cursores A/B: sin poner")
            return ()
        if xa is None or xb is None:
            self.etiqueta_cursores.setText("cursores A/B: pon los dos")
        try:
            lectura = lectura_ab(self._puntos_cursores(), xa or xb, xb or xa)
        except EntradaInvalida as exc:
            self.etiqueta_cursores.setText(f"cursores: {exc}")
            return ()
        marcas = tuple(Cursor(x, n) for x, n, t in ((lectura.xa, "A", xa),
                                                    (lectura.xb, "B", xb)) if t)
        if xa is None or xb is None:
            return marcas
        self.lectura_ab = lectura
        self.etiqueta_cursores.setText(self.texto_lectura(lectura))
        return marcas

    @staticmethod
    def texto_lectura(lectura) -> str:
        """La lectura A/B en texto (§17.7: nunca solo en la gráfica)."""
        def g(v):
            return "—" if v is None else f"{float(v):.6g}"
        partes = [f"A: t = {g(lectura.xa)}, v = {g(lectura.ya)}",
                  f"B: t = {g(lectura.xb)}, v = {g(lectura.yb)}",
                  f"Δt = {g(lectura.dt)}", f"ΔV = {g(lectura.dv)}",
                  f"pendiente = {g(lectura.pendiente)} /s",
                  f"1/Δt = {g(lectura.inverso_dt)} Hz"]
        texto = " · ".join(partes)
        if lectura.avisos:
            texto += " · " + "; ".join(lectura.avisos)
        return texto

    def _actualiza_canales_cursores(self, canales) -> None:
        nombres = [getattr(c, "probe_key", f"canal {i + 1}") for i, c in enumerate(canales)]
        actuales = [self.canal_cursores.itemText(i) for i in range(self.canal_cursores.count())]
        if nombres == actuales:
            return
        self.canal_cursores.blockSignals(True)
        self.canal_cursores.clear()
        self.canal_cursores.addItems(nombres)
        self.canal_cursores.blockSignals(False)

    def _vista(self, canal, bw) -> tuple:
        """Los valores del canal vistos con el ancho de banda ``bw`` y, desde la
        ola 35, adquiridos (ruido, resolución vertical y promedio)."""
        from academic_core.domain.circuits.circuits.adquisicion import (
            adquiere, offset_del_canal, voltios_por_division,
        )
        from academic_core.domain.circuits.circuits.ancho_banda import filtra_canal
        valores = (tuple(canal.coupled) if bw is None
                   else filtra_canal(canal.times, canal.coupled, bw))
        config = self.adquisicion()
        if config is None:
            return valores
        vdiv = voltios_por_division(canal)
        if vdiv is None or vdiv <= 0:
            self.etiqueta_adquisicion.setText(
                "adquisición: traza constante, sin V/div que deducir; se ve ideal")
            return valores
        self.etiqueta_adquisicion.setText(
            f"adquisición: {config.bits or '∞'} bits sobre 8 div de {float(vdiv):.4g} V/div, "
            f"ruido σ = {float(config.sigma):.3g} V, "
            f"{_plural(config.promedios, 'promedio', 'promedios')}")
        return adquiere(valores, vdiv, config, offset_del_canal(canal, vdiv))

    def adquisicion(self):
        """La configuración de adquisición elegida, o ``None`` si es ideal."""
        from decimal import Decimal as _D
        from academic_core.domain.circuits.circuits.adquisicion import Adquisicion
        bits = self.bits.currentData()
        sigma = _D(str(self.ruido.value())) / 1000
        promedios = self.promedios.currentData()
        if bits is None and sigma == 0:
            self.etiqueta_adquisicion.setText("")
            return None
        return Adquisicion(bits=bits, sigma=sigma, promedios=promedios)

    @staticmethod
    def _texto_bw(bw) -> str:
        if bw is None:
            return ""
        from academic_core.domain.circuits.circuits.ancho_banda import tiempo_subida
        return (f"canal de {_hz(bw)} (un polo): tiempo de subida ≈ "
                f"{float(tiempo_subida(bw)):.3g} s; las medidas son de la señal "
                "sin filtrar")

    def sonda_real(self):
        """``None`` (ideal), ``"x1"`` o ``"x10"``."""
        return self.sonda.currentData()

    def fijar_carga(self, comparacion) -> None:
        """Lo que la sonda real ha cambiado en las medidas (vacío si nada)."""
        if not comparacion:
            self.etiqueta_sonda.setText("")
            return
        lineas = []
        for clave, ideal, real, desv, detalle in comparacion:
            d = "—" if desv is None else f"{float(desv) * 100:+.4g} %"
            lineas.append(f"{clave}: ideal {ideal} · con sonda {real} · desviación {d}")
        lineas.append(comparacion[0][4])
        self.etiqueta_sonda.setText("\n".join(lineas))

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(*self._ultimo)
        elif self.medidas.medida is not None:
            self.fijar(None)     # solo la medida: aún no hay simulación

    def fijar(self, scope, medidas: dict | None = None) -> None:
        """Pinta los canales de un ``ScopeData`` ✓ con su cursor de disparo ✓.

        ``medidas`` son las que da el dominio (``circuits.simulacion.mide`` ✓):
        aquí solo se muestran ✓.
        """
        self._ultimo = (scope, medidas)
        canales = getattr(scope, "channels", ())
        self.modo_xy.setEnabled(len(canales) >= 2)
        self._actualiza_canales_cursores(canales)
        if len(canales) < 2 and self.modo_xy.isChecked():
            self.modo_xy.blockSignals(True)
            self.modo_xy.setChecked(False)
            self.modo_xy.blockSignals(False)
        if self.modo_xy.isChecked():
            self._fijar_xy(scope, medidas)
            return
        self.etiqueta_xy.setText("" if len(canales) >= 2
                                 else "X-Y: hace falta un segundo canal")
        curvas = []
        bw = self.ancho_banda.currentData()
        self.etiqueta_bw.setText(self._texto_bw(bw))
        for indice, canal in enumerate(canales):
            puntos = tuple(zip(canal.times, self._vista(canal, bw)))
            curvas.append(Curva(
                nombre=getattr(canal, "probe_key", f"canal {indice + 1}"),
                puntos=puntos,
                eje="izq",
                estilo="continua" if indice == 0 else "discontinua",
                color=COLORES[indice % len(COLORES)]))
        etiqueta_y = ""
        if canales:
            etiqueta_y = getattr(canales[0], "unit_label", "")
        # la medida se compara con el canal 1 tal como se ve (con su BW)
        medida = self.medidas.curva_y_compara(curvas[0].puntos if curvas else (),
                                              etiqueta_y or None)
        if medida is not None:
            curvas.append(medida)
        # CI-7 ola 33: prefijos SI por eje (µs, mV) y rótulo «magnitud (unidad)»
        magnitud_y = {"V": "v", "A": "i"}.get(etiqueta_y, etiqueta_y or "y")
        ejes = Ejes(etiqueta_x="t", unidad_x="s", etiqueta_izq=magnitud_y,
                    unidad_izq=etiqueta_y if etiqueta_y in ("V", "A") else "")
        cursores = []
        disparo = getattr(scope, "trigger_time", None)
        if disparo is not None:
            cursores.append(Cursor(Decimal(str(disparo)), "disparo"))
        cursores.extend(self._cursores_ab())
        # CI-7 ola 37: carril digital y marcadores de evento (del canal de los cursores)
        digital = self._carril_digital()
        marcadores = self._marcadores_evento()
        marcadores += self._marcador_mp()
        # solo se piden los puntos (con su ancho de banda y adquisición) si hay nivel
        hay_spec = bool(self.especificacion.nivel.text().strip())
        self._lineas_spec, marcas_spec = self.especificacion.evalua(
            self._puntos_cursores() if hay_spec else ())
        marcadores += list(marcas_spec)
        analogicas = list(curvas)
        if digital is not None and self.disposicion.currentData() != "apilado":
            # superpuesto: el digital va en el eje derecho, fijo de −0,25 a 1,5
            curvas.append(replace(digital, eje="der"))
            ejes = replace(ejes, etiqueta_der="digital", y_der_min=Decimal("-0.25"),
                           y_der_max=Decimal("1.5"))
        ejes = replace(ejes, x_log=bool(self.escala_x.currentData()),
                       y_log=bool(self.escala_y.currentData()))
        curvas.extend(self._lineas_spec)
        curvas, omitidos = self._para_escala(curvas, ejes)
        self._avisa_log(omitidos, ejes)
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores), tuple(marcadores))
        self._pinta_carriles(analogicas, digital, ejes, tuple(cursores), tuple(marcadores))
        self.etiqueta_medidas.setText(self._texto_medidas(medidas))
        self.pestanas.setTabText(1, "Datos")

    # -- CI-7 ola 37: carriles, digital, eventos, lin/log -------------------
    def _para_escala(self, curvas, ejes) -> tuple:
        """Las curvas sin los puntos que una escala log no puede pintar
        (``≤ 0``); devuelve también cuántos se han omitido."""
        if not (ejes.x_log or ejes.y_log):
            return list(curvas), 0
        omitidos, salida = 0, []
        for c in curvas:
            if c.eje == "der":
                salida.append(c)
                continue
            pts = tuple(p for p in c.puntos
                        if not (ejes.x_log and p[0] <= 0) and not (ejes.y_log and p[1] <= 0))
            omitidos += len(c.puntos) - len(pts)
            salida.append(replace(c, puntos=pts))
        return salida, omitidos

    def _avisa_log(self, omitidos: int, ejes) -> None:
        partes = []
        if ejes.x_log or ejes.y_log:
            if omitidos == 1:
                partes.append("escala logarítmica: 1 punto ≤ 0 no se pinta "
                              "(la tabla de datos y los cursores lo conservan)")
            else:
                partes.append(f"escala logarítmica: {_plural(omitidos, 'punto', 'puntos')} ≤ 0 no se pintan "
                              "(la tabla de datos y los cursores los conservan)")
        self._aviso_log = " · ".join(partes)
        self._actualiza_texto_carriles()

    def _actualiza_texto_carriles(self) -> None:
        partes = [t for t in (getattr(self, "_aviso_log", ""),
                              getattr(self, "_texto_digital", ""),
                              getattr(self, "_texto_eventos", ""),
                              getattr(self, "_texto_mp", "")) if t]
        self.etiqueta_carriles.setText(" · ".join(partes))

    def _umbrales_digital(self, puntos):
        """``(alto, bajo)`` del carril digital, o ``None`` si no se puede."""
        texto = self.umbral_digital.text().strip().replace(",", ".")
        try:
            if texto:
                alto = Decimal(texto)
            else:
                ys = [p[1] for p in puntos]
                alto = (max(ys) + min(ys)) / 2
            hist = Decimal(self.histeresis_digital.text().strip().replace(",", ".") or "0")
            if not alto.is_finite() or not hist.is_finite() or hist < 0:
                raise ArithmeticError
        except (ArithmeticError, ValueError):
            return None
        return alto, alto - hist

    def _carril_digital(self):
        """La ``Curva`` del carril digital del canal de los cursores (o ``None``)."""
        from academic_core.domain.circuits.circuits.carriles import digitaliza
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.digital_ab = None
        self._texto_digital = ""
        if not self.digital.isChecked():
            return None
        puntos = self._puntos_cursores()
        if not puntos:
            self._texto_digital = "digital: no hay traza"
            return None
        umbrales = self._umbrales_digital(puntos)
        if umbrales is None:
            self._texto_digital = "digital: umbral o histéresis no válidos"
            return None
        try:
            res = digitaliza(puntos, umbrales[0], umbrales[1])
        except EntradaInvalida as exc:
            self._texto_digital = f"digital: {exc}"
            return None
        self.digital_ab = res
        self._texto_digital = (
            f"digital: umbral alto {float(res.alto):.4g}, bajo {float(res.bajo):.4g}, "
            f"estado inicial {res.estado_inicial}, "
            f"{_plural(len(res.flancos), 'flanco', 'flancos')}")
        return Curva(nombre="digital", puntos=res.puntos, eje="izq",
                     estilo="continua", color=COLORES[4])

    def _marcadores_evento(self) -> list:
        from academic_core.domain.circuits.circuits.carriles import eventos
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.eventos_ab = ()
        self._texto_eventos = ""
        if not self.eventos.isChecked():
            return []
        puntos = self._puntos_cursores()
        if not puntos:
            self._texto_eventos = "eventos: no hay traza"
            return []
        try:
            lista = eventos(puntos, self.nivel_cruce.text())
        except EntradaInvalida as exc:
            self._texto_eventos = f"eventos: {exc}"
            return []
        self.eventos_ab = lista
        visibles = lista[:MAX_EVENTOS]
        self._texto_eventos = (f"eventos: {len(lista)} (nivel {self.nivel_cruce.text()})"
                               + ("" if len(lista) <= MAX_EVENTOS
                                  else f"; se marcan los primeros {MAX_EVENTOS}"))
        return [Marcador(e.x, e.y, e.etiqueta) for e in visibles]

    def _marcador_mp(self) -> list:
        """El sobreimpulso del canal de los cursores (dominio ``anotaciones``)."""
        from academic_core.domain.circuits.circuits.anotaciones import sobreimpulso
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.mp = None
        self._texto_mp = ""
        if not self.sobreimpulso.isChecked():
            return []
        puntos = self._puntos_cursores()
        try:
            res = sobreimpulso(puntos) if puntos else None
        except EntradaInvalida as exc:
            self._texto_mp = f"Mp: {exc}"
            return []
        if res is None:
            self._texto_mp = "Mp: la traza no es un escalón (valor final igual al inicial)"
            return []
        self.mp = res
        extra = f" ({'; '.join(res.avisos)})" if res.avisos else ""
        self._texto_mp = (f"Mp = {float(res.mp_pct):.4g} % en t = {float(res.t_pico):.6g} s "
                          f"(de {float(res.y_inicial):.4g} a {float(res.y_final):.4g}){extra}")
        return [Marcador(res.t_pico, res.y_pico, f"Mp {float(res.mp_pct):.3g} %")]

    def _pinta_carriles(self, analogicas, digital, ejes, cursores, marcadores) -> None:
        """Apilado: un carril por canal (y uno digital); superpuesto: ninguno."""
        apilado = self.disposicion.currentData() == "apilado"
        self.pila.setCurrentIndex(1 if apilado else 0)
        carriles = []
        if apilado:
            canal_cursores = self.canal_cursores.currentIndex()
            n_canales = len(self._canales_vista())
            medida_real = list(analogicas[n_canales:])   # va con el canal 1
            for i, c in enumerate(analogicas[:n_canales]):
                lineas = list(self._lineas_spec) if i == canal_cursores else []
                curvas, _ = self._para_escala([c] + (medida_real if i == 0 else []) + lineas,
                                              ejes)
                e = replace(ejes, etiqueta_izq=c.nombre, unidad_izq=ejes.unidad_izq)
                carriles.append((e, curvas, cursores,
                                 marcadores if i == canal_cursores else ()))
            if digital is not None:
                e = Ejes(etiqueta_x=ejes.etiqueta_x, unidad_x=ejes.unidad_x,
                         etiqueta_izq="digital", x_log=ejes.x_log,
                         y_min=Decimal("-0.25"), y_max=Decimal("1.5"))
                curvas, _ = self._para_escala([digital], e)
                carriles.append((e, curvas, cursores, ()))
        self._ajusta_carriles(len(carriles))
        for w, (e, curvas, cur, marc) in zip(self._carriles, carriles):
            w.fijar(e, tuple(curvas), tuple(cur), tuple(marc))
        for w in self._carriles:
            w.fijar_vista_x(self.grafica.zoom, self.grafica.desplazamiento)

    def _canales_vista(self) -> tuple:
        return getattr(self._ultimo[0], "channels", ()) if self._ultimo else ()

    def _ajusta_carriles(self, n: int) -> None:
        """Crea o quita carriles hasta que haya ``n``; los enlaza en el eje x."""
        while len(self._carriles) < n:
            w = PlotWidget()
            w.setMinimumHeight(120)
            w.setAccessibleName(f"Carril {len(self._carriles) + 1}")
            w.vista_cambiada.connect(lambda _v, w=w: self._propaga_vista(w))
            w.curva_elegida.connect(lambda _i, n: self.curva_elegida.emit(n))
            self._lista_carriles.addWidget(w)
            self._carriles.append(w)
        while len(self._carriles) > n:
            w = self._carriles.pop()
            self._lista_carriles.removeWidget(w)
            w.deleteLater()

    def _propaga_vista(self, origen) -> None:
        """El zoom/pan horizontal de una gráfica se copia a las demás (carriles
        y gráfica principal comparten la base de tiempos) y se avisa."""
        for w in [self.grafica, *self._carriles, self.logica]:
            if w is not origen:
                w.fijar_vista_x(origen.zoom, origen.desplazamiento)
        self.vista_cambiada.emit(origen.vista_x())

    def _fijar_xy(self, scope, medidas) -> None:
        """Lissajous: los pares los forma el dominio (``simulacion.lissajous``)."""
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.simulacion import lissajous
        try:
            xy = lissajous(scope)
        except EntradaInvalida as exc:
            self.lissajous = None
            self.grafica.fijar(Ejes(etiqueta_x="X", etiqueta_izq="Y"), ())
            self.etiqueta_xy.setText(f"X-Y no disponible: {exc}")
            return
        self.lissajous = xy
        ejes = Ejes(etiqueta_x=f"{xy.canal_x} ({xy.unidad_x})",
                    etiqueta_izq=f"{xy.canal_y} ({xy.unidad_y})")
        self.grafica.fijar(ejes, (Curva(nombre=f"{xy.canal_y} contra {xy.canal_x}",
                                        puntos=xy.puntos, eje="izq",
                                        estilo="continua", color=COLORES[0]),))
        if xy.desfase_grados is None:
            texto = f"X-Y: {xy.detalle}"
        else:
            texto = f"X-Y: |φ| ≈ {float(xy.desfase_grados):.4g}° ({xy.detalle})"
        self.etiqueta_xy.setText(texto)
        self.etiqueta_medidas.setText(self._texto_medidas(medidas))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _texto_medidas(medidas: dict | None) -> str:
        """Las medidas en texto (§17.7 ✓: nunca solo color ✓)."""
        if not medidas:
            return "sin medidas"
        etiquetas = (("media", "media"), ("eficaz", "RMS"), ("max", "máximo"),
                     ("min", "mínimo"), ("pp", "Vpp"), ("periodo", "periodo"))
        partes = []
        for clave, texto in etiquetas:
            if clave in medidas:
                partes.append(f"{texto} = {medidas[clave]}")
        if "puntos" in medidas:
            partes.append(f"puntos = {medidas['puntos']}")
        return " · ".join(partes)


def _hz(valor) -> str:
    v = Decimal(valor)
    for factor, sufijo in ((Decimal(10**6), "MHz"), (Decimal(10**3), "kHz")):
        if v >= factor:
            return f"{(v / factor).normalize():f} {sufijo}"
    return f"{v.normalize():f} Hz"
