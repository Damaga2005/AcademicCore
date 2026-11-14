"""CI-7: la vista de la curva de Nyquist."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox, QHBoxLayout, QLabel, QLineEdit, QTabWidget, QVBoxLayout, QWidget,
)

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

        # CI-7 ola 40 (§8.9.3): margen de módulo (distancia mínima a −1, Ms) y
        # su especificación «d ≥ d_min», dibujada como el círculo prohibido.
        self.d_min = QLineEdit()
        self.d_min.setAccessibleName("Margen de módulo mínimo (distancia a −1)")
        self.d_min.setPlaceholderText("d mínima a −1 (vacío: sin especificación); "
                                      "p. ej. 0,5 ⇔ Ms ≤ 2")
        self.d_min.editingFinished.connect(self._repinta)
        self.etiqueta_margen = QLabel("")
        self.etiqueta_margen.setWordWrap(True)
        self.etiqueta_margen.setAccessibleName("Margen de módulo")
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Especificación d ≥"))
        fila.addWidget(self.d_min)
        raiz.addLayout(fila)
        raiz.addWidget(self.etiqueta_margen)
        # CI-7 ola 43 (§8.9.1, «círculos M (opc.)»): lugares |L/(1+L)| = M,
        # recortados a la caja de la trayectoria, y M_r sobre las muestras.
        from academic_core.domain.circuits.circuits.circulos_m import M_DB
        self.ver_m = QCheckBox("Círculos M")
        self.ver_m.setAccessibleName("Dibujar los círculos M")
        self.ver_m.toggled.connect(self._repinta)
        self.valores_m = QLineEdit(", ".join(f"{m:f}" for m in M_DB))
        self.valores_m.setAccessibleName("Valores de M en dB")
        self.valores_m.setPlaceholderText("M en dB, separados por comas (0 dB es la recta Re = −1/2)")
        self.valores_m.editingFinished.connect(self._repinta)
        self.etiqueta_m = QLabel("")
        self.etiqueta_m.setWordWrap(True)
        self.etiqueta_m.setAccessibleName("Círculos M y M_r")
        fila_m = QHBoxLayout()
        fila_m.addWidget(self.ver_m)
        fila_m.addWidget(self.valores_m, 1)
        raiz.addLayout(fila_m)
        raiz.addWidget(self.etiqueta_m)
        self.pico_m = None
        self.margen = None
        self._ultimo = None

    def _repinta(self, *_args) -> None:
        if self._ultimo is not None:
            self.fijar(self._ultimo)

    def _al_cambiar_pestana(self, indice: int) -> None:
        """La pestaña de datos se reconstruye al entrar ✓."""
        if indice == 1:
            tabla = self.grafica.tabla_datos()
            self.pestanas.removeTab(1)
            self.pestanas.insertTab(1, tabla, "Datos")

    def fijar(self, resultado) -> None:
        """Pinta la trayectoria con el -1 critico y el punto de arranque ✓."""
        self._ultimo = resultado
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
        circulos, marcas_m = self._circulos_m(curvas, critico)
        extra, marcas = self._anota_margen(curvas, critico)
        extra = circulos + extra
        marcas = marcas_m + marcas
        curvas += extra
        marcadores.extend(marcas)
        self.grafica.fijar(ejes, curvas, (), tuple(marcadores), flechas)
        self.etiqueta.setText(self._texto(resultado)
                              + (" · flechas: sentido de ω creciente" if flechas else ""))
        self.pestanas.setTabText(1, "Datos")

    def _anota_margen(self, curvas, critico) -> tuple:
        """``(curvas, marcadores)`` del margen de módulo (dominio
        ``anotaciones_vistas.margen_modulo``) y del círculo de la especificación."""
        import math
        from academic_core.domain.circuits.circuits.anotaciones_vistas import margen_modulo
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.margen = None
        if not curvas:
            self.etiqueta_margen.setText("")
            return (), []
        texto = self.d_min.text().strip().replace(",", ".") or None
        cx, cy = Decimal(str(critico[0])), Decimal(str(critico[1]))
        error = ""
        try:
            m = margen_modulo([c.puntos for c in curvas], texto, (cx, cy))
        except EntradaInvalida as exc:
            error = f"especificación no válida: {exc}"
            m = margen_modulo([c.puntos for c in curvas], None, (cx, cy))
            texto = None
        if m is None:
            self.etiqueta_margen.setText("")
            return (), []
        self.margen = m
        ms = "no finito" if m.ms is None else f"{float(m.ms):.4g}"
        partes = [error] if error else []
        partes += [f"margen de módulo: d = {float(m.distancia):.6g} (Ms = 1/d = {ms}) "
                  f"en ({float(m.x):.6g}, {float(m.y):.6g})"]
        extra = ()
        if texto is not None:
            veredicto = "CUMPLE" if m.cumple else "NO CUMPLE"
            partes.append(f"especificación d ≥ {Decimal(texto).normalize():f}: {veredicto} "
                          f"(margen {float(m.margen):+.4g})")
            r = float(texto)
            if r > 0:
                circulo = tuple(
                    (cx + Decimal(repr(r * math.cos(2 * math.pi * k / 96))),
                     cy + Decimal(repr(r * math.sin(2 * math.pi * k / 96))))
                    for k in range(97))
                extra = (Curva(nombre=f"d = {Decimal(texto).normalize():f} alrededor de −1",
                               puntos=circulo, eje="izq", estilo="discontinua",
                               color=COLORES[5]),)
        partes.extend(m.avisos)
        self.etiqueta_margen.setText(" · ".join(partes))
        return extra, [Marcador(m.x, m.y, f"d mín {float(m.distancia):.3g}")]

    def _circulos_m(self, curvas, critico) -> tuple:
        """``(curvas, marcadores)`` de los círculos M (dominio ``circulos_m``) y
        de M_r. Solo con la casilla marcada."""
        from academic_core.domain.circuits.circuits.circulos_m import (
            AVISO_LAZO, caja, m_r, parsea_m, trazos_m,
        )
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.pico_m = None
        if not self.ver_m.isChecked() or not curvas:
            self.etiqueta_m.setText("")
            return (), []
        try:
            valores = parsea_m(self.valores_m.text())
        except EntradaInvalida as exc:
            self.etiqueta_m.setText(f"círculos M no válidos: {exc}")
            return (), []
        todos = [p for c in curvas for p in c.puntos]
        recorte = caja(todos, (Decimal(str(critico[0])), Decimal(str(critico[1]))))
        salida, fuera = [], []
        for k, m_db in enumerate(valores):
            trazos = trazos_m(m_db, recorte)
            if not trazos:
                fuera.append(f"{m_db.normalize():f}")
            for t in trazos:
                salida.append(Curva(nombre=f"M = {m_db.normalize():f} dB", puntos=t, eje="izq",
                                    estilo="punteada", color=COLORES[2 + k % 4]))
        partes = []
        marcas = []
        pico = m_r(curvas[0].puntos)
        self.pico_m = pico
        if pico is not None:
            if pico.m_db is None:
                partes.append("M_r no finito: la curva pasa por −1")
            else:
                partes.append(f"M_r = {float(pico.m_db):.4g} dB (máximo de |L/(1+L)| en las "
                              "muestras: cota inferior del pico real)")
                marcas.append(Marcador(pico.x, pico.y, f"M_r {float(pico.m_db):.3g} dB"))
        if fuera:
            partes.append(f"fuera del encuadre: M = {', '.join(fuera)} dB")
        partes.append(AVISO_LAZO)
        self.etiqueta_m.setText(" · ".join(partes))
        return tuple(salida), marcas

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
