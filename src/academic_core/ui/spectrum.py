"""CI-7 (ola 10): el espectro en la vista (el analizador de espectro).

Las magnitudes en dB contra la frecuencia ✓, con el eje de frecuencia
**logaritmico** ✓ y una linea de referencia opcional ✓.

Los datos (`Espectro` ✓) los da el dominio (`circuits.simulacion.espectro_de_onda`
✓, que reutiliza la DFT del mathlab ✓); la vista solo los pinta ✓.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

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

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.addWidget(self.pestanas, 1)
        raiz.addWidget(self.etiqueta)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, espectro) -> None:
        """Pinta el espectro ✓."""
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
        self.grafica.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB"), ())
        self.etiqueta.setText(f"Sin espectro: {motivo}")
