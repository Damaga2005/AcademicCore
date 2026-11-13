# SPDX-License-Identifier: MIT
"""CI-7: el osciloscopio del laboratorio (§17.5).

La forma de onda con **cursores** y **medidas** ✓, sobre el núcleo de gráficas
compartido (:mod:`academic_core.ui.plot` ✓).

El widget es una **vista** ✓: recibe los datos ya resueltos (los canales del
``ScopeData`` ✓) y los pinta ✓.  Las medidas las calcula el **dominio**
(``circuits.simulacion.mide`` ✓, §8.9.4 ✓) y aquí solo se muestran ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Cursor, Ejes, PlotWidget


class ScopePlot(QWidget):
    """El osciloscopio: los canales, los cursores y las medidas ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Osciloscopio")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Forma de onda")

        self.etiqueta_medidas = QLabel("")
        self.etiqueta_medidas.setWordWrap(True)
        self.etiqueta_medidas.setAccessibleName("Medidas")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Osciloscopio")
        self.pestanas.addTab(self.grafica, "Forma de onda")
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
        self._ultimo = None
        self.lissajous = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(self._forma)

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
            f"ruido σ = {float(config.sigma):.3g} V, {config.promedios} promedio(s)")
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
        self.grafica.fijar(ejes, tuple(curvas), tuple(cursores))
        self.etiqueta_medidas.setText(self._texto_medidas(medidas))
        self.pestanas.setTabText(1, "Datos")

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
