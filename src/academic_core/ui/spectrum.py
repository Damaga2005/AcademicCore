"""CI-7 (ola 10): el espectro en la vista (el analizador de espectro).

Las magnitudes en dB contra la frecuencia ✓, con el eje de frecuencia
**logaritmico** ✓ y una linea de referencia opcional ✓.

Los datos (`Espectro` ✓) los da el dominio (`circuits.simulacion.espectro_de_onda`
✓, que reutiliza la DFT del mathlab ✓); la vista solo los pinta ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QLabel, QLineEdit, QTabWidget, QVBoxLayout,
    QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget


class SpectrumPlot(QWidget):
    """El espectro de una onda: la magnitud en dB contra la frecuencia ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Espectro")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Espectro")

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Lectura del espectro")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Espectro")
        self.pestanas.addTab(self.grafica, "Espectro")
        self.pestanas.addTab(self.grafica.tabla_datos(), "Datos")
        self.pestanas.currentChanged.connect(self._al_cambiar_pestana)

        # CI-7 (reapertura, §8.10): ventanas y RBW del analizador.
        from academic_core.domain.circuits.circuits.sim_fourier import VENTANAS
        self.ventana = QComboBox()
        self.ventana.setAccessibleName("Ventana")
        self.ventana.addItems(list(VENTANAS))
        self.ventana.currentTextChanged.connect(self._recalcula)
        self.etiqueta_rbw = QLabel("")
        self.etiqueta_rbw.setWordWrap(True)
        self.etiqueta_rbw.setAccessibleName("Resolución del analizador")
        self._onda = None
        self.espectro = None

        # CI-7 ola 31 (§8.9.1): escala dB/lineal/densidad, armónicos y THD.
        from academic_core.domain.circuits.circuits.espectro_escalas import ESCALAS
        self.escala = QComboBox()
        self.escala.setAccessibleName("Escala del espectro")
        for clave, texto in zip(ESCALAS, ("dB", "lineal (pico)", "densidad (/√Hz)")):
            self.escala.addItem(texto, clave)
        self.escala.currentIndexChanged.connect(self._repinta)
        self.fundamental = QLineEdit()
        self.fundamental.setAccessibleName("Frecuencia fundamental para el THD (Hz)")
        self.fundamental.setPlaceholderText("f0 en Hz (vacío: sin THD)")
        self.fundamental.editingFinished.connect(self._repinta)
        self.etiqueta_thd = QLabel("")
        self.etiqueta_thd.setWordWrap(True)
        self.etiqueta_thd.setAccessibleName("THD y armónicos")
        self.thd = None

        # CI-7 ola 38 (§8.9.3): el espectro sigue al zoom de v(t): se calcula
        # sobre el tramo de tiempo que se ve (como la FFT de un osciloscopio).
        self.sigue_zoom = QCheckBox("seguir el zoom de la forma de onda")
        self.sigue_zoom.setAccessibleName("Espectro del tramo visible")
        self.sigue_zoom.setChecked(True)
        self.sigue_zoom.toggled.connect(self._recalcula)
        self.etiqueta_tramo = QLabel("")
        self.etiqueta_tramo.setWordWrap(True)
        self.etiqueta_tramo.setAccessibleName("Tramo del espectro")
        self._vista_t = None

        # CI-7 ola 40 (§8.9.3): pico dominante y línea de especificación (una
        # máscara: «y ≤ nivel» en un tramo de frecuencias, o «y ≥ nivel»).
        from academic_core.ui.especificacion import PanelEspecificacion
        self.especificacion = PanelEspecificacion("dB re 1 V", "Hz", log_x=True)
        self.especificacion.cambiado.connect(self._repinta)
        self.etiqueta_pico = QLabel("")
        self.etiqueta_pico.setWordWrap(True)
        self.etiqueta_pico.setAccessibleName("Pico dominante del espectro")
        self.marca_pico = QCheckBox("marcar el pico dominante en la gráfica")
        self.marca_pico.setAccessibleName("Marcar el pico dominante")
        self.marca_pico.toggled.connect(self._repinta)
        self.pico = None

        forma = QFormLayout()
        forma.setContentsMargins(0, 0, 0, 0)
        forma.addRow("Ventana", self.ventana)
        forma.addRow("Escala", self.escala)
        forma.addRow(self.sigue_zoom)
        forma.addRow(self.etiqueta_tramo)
        forma.addRow("f0 (THD)", self.fundamental)
        forma.addRow(self.etiqueta_thd)
        forma.addRow(self.marca_pico)
        forma.addRow(self.etiqueta_pico)
        forma.addRow(self.especificacion)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addLayout(forma)
        raiz.addWidget(self.etiqueta_rbw)
        raiz.addWidget(self.etiqueta)

    def fijar_onda(self, tiempos, valores) -> None:
        """Guarda la onda y pide su espectro al dominio con la ventana elegida."""
        self._onda = (tuple(tiempos), tuple(valores))
        self._recalcula()

    def fijar_vista(self, vista) -> None:
        """El tramo de tiempo visible en v(t) ``(lo, hi)`` (o ``None``: todo).

        Si el espectro sigue al zoom, se recalcula sobre ese tramo."""
        if vista is None:
            self._vista_t = None
        else:
            self._vista_t = (Decimal(repr(float(vista[0]))), Decimal(repr(float(vista[1]))))
        if self.sigue_zoom.isChecked():
            self._recalcula()

    def onda_activa(self):
        """La onda que se analiza: la del tramo visible si se sigue el zoom, y
        ``None`` si ese tramo no tiene muestras bastantes (con el motivo en
        ``etiqueta_tramo``)."""
        from academic_core.domain.circuits.circuits.ventana_tiempo import recorta
        self.etiqueta_tramo.setText("")
        if self._onda is None:
            return None
        if not self.sigue_zoom.isChecked() or self._vista_t is None:
            return self._onda
        ts, vs, motivo = recorta(self._onda[0], self._onda[1], *self._vista_t)
        if ts is None:
            self.etiqueta_tramo.setText(f"espectro: {motivo}")
            return None
        if len(ts) < len(self._onda[0]):
            self.etiqueta_tramo.setText(
                f"espectro del tramo visible: t = {float(ts[0]):.6g} … {float(ts[-1]):.6g} s "
                f"({len(ts)} de {len(self._onda[0])} muestras)")
        return (ts, vs)

    def _recalcula(self, *_args) -> None:
        if self._onda is None:
            return
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.simulacion import (
            espectro_de_onda,
        )
        activa = self.onda_activa()
        if activa is None:
            self.sin_espectro(self.etiqueta_tramo.text() or "no hay onda")
            return
        try:
            espectro = espectro_de_onda(*activa,
                                        ventana=self.ventana.currentText())
        except EntradaInvalida as exc:
            self.sin_espectro(str(exc))
            return
        self.fijar(espectro)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, espectro) -> None:
        """Pinta el espectro ✓."""
        self.espectro = espectro
        rbw = getattr(espectro, "rbw", None)
        if rbw:
            self.etiqueta_rbw.setText(
                f"ventana {getattr(espectro, 'ventana', '')}: "
                f"Δf = fs/N = {float(espectro.delta_f):.6g} Hz · "
                f"ENBW = {float(espectro.enbw_bins):.4g} bins · "
                f"RBW = {float(rbw):.6g} Hz")
        else:
            self.etiqueta_rbw.setText("")
        from academic_core.domain.circuits.circuits.espectro_escalas import (
            puntos_en_escala, unidad_de,
        )
        escala = self.escala.currentData() or "dB"
        puntos = puntos_en_escala(espectro, escala)
        if escala != "dB":
            # el eje log no admite ceros (un bin exactamente nulo)
            puntos = tuple(p for p in puntos if p[1] > 0)
        ejes = Ejes(etiqueta_x="f (Hz)", etiqueta_izq=unidad_de(escala, "V"), x_log=True,
                    y_log=escala != "dB")
        curvas = ()
        if puntos:
            curvas = (Curva(nombre="espectro", puntos=puntos, eje="izq",
                            estilo="continua", color=COLORES[0]),)
        marcadores = list(self._marcas_thd(escala, rbw))
        # CI-7 ola 40: pico dominante (sin la continua) y especificación; el
        # eje de frecuencia es log, así que f = 0 no entra en la comprobación.
        positivos = tuple(p for p in puntos if p[0] > 0)
        marcadores.extend(self._anota_pico(positivos, unidad_de(escala, "V")))
        self.especificacion.fijar_unidad(unidad_de(escala, "V"))
        lineas, marcas_spec = self.especificacion.evalua(positivos)
        curvas += tuple(lineas)
        marcadores.extend(marcas_spec)
        self.grafica.fijar(ejes, curvas, (), tuple(marcadores))
        detalle = getattr(espectro, "detalle", "")
        fs = getattr(espectro, "fs", None)
        texto = f"muestreo: {fs} Hz" if fs else ""
        if detalle:
            texto = f"{texto} · {detalle}".strip(" ·")
        convencion = getattr(espectro, "convencion", "")
        if convencion:
            texto = f"{texto} · {convencion}".strip(" ·")
        self.etiqueta.setText(texto)
        self.pestanas.setTabText(1, "Datos")

    def _repinta(self, *_args) -> None:
        if self.espectro is not None:
            self.fijar(self.espectro)

    def _anota_pico(self, puntos, unidad: str) -> list:
        """El bin más alto con f > 0 (dominio ``anotaciones_vistas``)."""
        from academic_core.domain.circuits.circuits.anotaciones_vistas import pico_dominante
        self.pico = pico_dominante(puntos) if puntos else None
        if self.pico is None:
            self.etiqueta_pico.setText("pico: no hay bins con f > 0")
            return []
        self.etiqueta_pico.setText(
            f"pico dominante: {float(self.pico.y):.6g} {unidad} a "
            f"{float(self.pico.x):.6g} Hz (el bin más alto; la continua no cuenta; "
            "la resolución es la del bin, Δf)")
        if not self.marca_pico.isChecked():
            return []
        return [Marcador(self.pico.x, self.pico.y, "pico")]

    def _marcas_thd(self, escala: str, rbw) -> tuple:
        """THD por el dominio (``simulacion.thd``) y sus armónicos marcados."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.espectro_escalas import (
            marcas_armonicos,
        )
        from academic_core.domain.circuits.circuits.simulacion import thd
        self.thd = None
        texto_f0 = self.fundamental.text().strip().replace(",", ".")
        if not texto_f0:
            self.etiqueta_thd.setText("THD: pon f0 para calcularlo")
            return ()
        if self._onda is None:
            self.etiqueta_thd.setText("THD: hace falta la onda (no solo el espectro)")
            return ()
        try:
            f0 = Decimal(texto_f0)
            if not f0.is_finite() or f0 <= 0:
                raise EntradaInvalida("f0 tiene que ser positiva")
            res = thd(*(self.onda_activa() or self._onda), f0)
            marcas = marcas_armonicos(res, f0, escala, rbw=rbw)
        except (EntradaInvalida, ArithmeticError) as exc:
            self.etiqueta_thd.setText(f"THD no disponible: {exc}")
            return ()
        self.thd = res
        aviso = ""
        if escala == "densidad":
            aviso = (" · en densidad, la altura de un tono depende del RBW: "
                     "solo el ruido se lee bien en /√Hz")
        self.etiqueta_thd.setText(
            f"THD = {res['thd'] * 100:.4g} % ({res['thd_db']:.4g} dB) · "
            f"armónicos contados: {res['contados']} ({res['convencion']}){aviso}")
        return tuple(Marcador(x, y, e) for x, y, e in marcas if escala == "dB" or y > 0)

    def sin_espectro(self, motivo: str) -> None:
        """No hay espectro: la gráfica queda vacía y se dice por qué."""
        self.espectro = None
        if hasattr(self, "etiqueta_rbw"):
            self.etiqueta_rbw.setText("")
        self.grafica.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB"), ())
        self.etiqueta.setText(f"Sin espectro: {motivo}")
