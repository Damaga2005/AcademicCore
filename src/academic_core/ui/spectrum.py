"""CI-7 (ola 10): el espectro en la vista (el analizador de espectro).

Las magnitudes en dB contra la frecuencia ✓, con el eje de frecuencia
**logaritmico** ✓ y una linea de referencia opcional ✓.

Los datos (`Espectro` ✓) los da el dominio (`circuits.simulacion.espectro_de_onda`
✓, que reutiliza la DFT del mathlab ✓); la vista solo los pinta ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QLabel, QTabWidget, QVBoxLayout, QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Ejes, PlotWidget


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

        forma = QFormLayout()
        forma.setContentsMargins(0, 0, 0, 0)
        forma.addRow("Ventana", self.ventana)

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

    def _recalcula(self, *_args) -> None:
        if self._onda is None:
            return
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        from academic_core.domain.circuits.circuits.simulacion import (
            espectro_de_onda,
        )
        try:
            espectro = espectro_de_onda(*self._onda,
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
        puntos = tuple((Decimal(str(f)), Decimal(str(db)))
                       for f, db in getattr(espectro, "puntos", ()))
        ejes = Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB", x_log=True)
        curvas = ()
        if puntos:
            curvas = (Curva(nombre="espectro", puntos=puntos, eje="izq",
                            estilo="continua", color=COLORES[0]),)
        self.grafica.fijar(ejes, curvas)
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

    def sin_espectro(self, motivo: str) -> None:
        """No hay espectro: la gráfica queda vacía y se dice por qué."""
        self.espectro = None
        if hasattr(self, "etiqueta_rbw"):
            self.etiqueta_rbw.setText("")
        self.grafica.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB"), ())
        self.etiqueta.setText(f"Sin espectro: {motivo}")
