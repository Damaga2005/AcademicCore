"""CI-7: la vista de la curva de Nyquist."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from academic_core.ui.plot import COLORES, Curva, Ejes, Flecha, Marcador, PlotWidget


class NyquistPlot(QWidget):
    """La trayectoria de Nyquist con el punto crítico y el de arranque ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Curva de Nyquist")

        self.grafica = PlotWidget()
        self.grafica.setAccessibleName("Nyquist")

        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Lectura de la Nyquist")

        self.pestanas = QTabWidget()
        self.pestanas.setAccessibleName("Nyquist")
        self.pestanas.addTab(self.grafica, "Nyquist")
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

    def fijar(self, resultado) -> None:
        """Pinta la trayectoria con el -1 critico y el punto de arranque ✓."""
        puntos = tuple((Decimal(str(p.re)), Decimal(str(p.im)))
                       for p in getattr(resultado, "puntos", ()))
        marcadores = []
        critico = getattr(resultado, "critico", (Decimal(-1), Decimal(0)))
        marcadores.append(Marcador(Decimal(str(critico[0])),
                                   Decimal(str(critico[1])), "−1"))
        inicio = getattr(resultado, "inicio", None)
        if inicio:
            marcadores.append(Marcador(Decimal(str(inicio[0])),
                                       Decimal(str(inicio[1])), "f mín"))
        ejes = Ejes(etiqueta_x="Re", etiqueta_izq="Im")
        curvas = ()
        if puntos:
            curvas = (Curva(nombre="H(jω)", puntos=puntos, eje="izq",
                            estilo="continua", color=COLORES[0]),)
            espejo = tuple((Decimal(str(p.re)), Decimal(str(p.im)))
                           for p in getattr(resultado, "espejo", ()))
            if espejo:
                curvas += (Curva(nombre="H(−jω)", puntos=espejo, eje="izq",
                                 estilo="discontinua", color=COLORES[0]),)
        flechas = self._flechas(puntos, curvas)
        self.grafica.fijar(ejes, curvas, (), tuple(marcadores), flechas)
        self.etiqueta.setText(self._texto(resultado)
                              + (" · flechas: sentido de ω creciente" if flechas else ""))
        self.pestanas.setTabText(1, "Datos")

    @staticmethod
    def _flechas(puntos, curvas, cantidad: int = 4) -> tuple:
        """CI-7 ola 39 (§8.9.1): ``cantidad`` flechas de sentido sobre ω > 0 y
        otras tantas sobre el espejo ω < 0. Las dos listas ya vienen en el orden
        de ω creciente (el espejo, de −f_max a −f_min: ``circuits.nyquist``), así
        que la flecha apunta en el sentido en que se recorre cada una. El reparto
        y la dirección son del dominio (``circuits.flechas``)."""
        from academic_core.domain.circuits.circuits.flechas import flechas
        if len(puntos) < 2:
            return ()
        paso = Decimal("0.02")
        salida = []
        for c in curvas:
            for f in flechas(c.puntos, cantidad):
                # (dx, dy) ∥ cuerda en datos, por unidad de longitud normalizada
                salida.append(Flecha(f.x, f.y, f.dx * paso, f.dy * paso))
        return tuple(salida)

    @staticmethod
    def _texto(resultado) -> str:
        """La lectura en texto (§17.7 ✓: el resumen verbal ✓)."""
        puntos = getattr(resultado, "puntos", ())
        if not puntos:
            return "sin puntos: la respuesta en frecuencia no trajo datos"
        primero = puntos[0]
        ultimo = puntos[-1]
        texto = (f"trayectoria: {len(puntos)} puntos · "
                 f"empieza en ({primero.re}, {primero.im}) y acaba en "
                 f"({ultimo.re}, {ultimo.im})")
        aviso = getattr(resultado, "aviso", "")
        return f"{texto} · {aviso}" if aviso else texto
