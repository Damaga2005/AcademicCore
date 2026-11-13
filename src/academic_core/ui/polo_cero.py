# SPDX-License-Identifier: MIT
"""CI-7 ola 39 (§8.9.1): el diagrama polo-cero **arrastrable**.

Los polos (×) y ceros (○) se arrastran con el ratón sobre el plano ``s``; el
Bode y la respuesta al escalón se recalculan al instante. La región de
estabilidad es el semiplano izquierdo (``Re s < 0``); el eje jω es su frontera.
Las respuestas las calcula el dominio (``circuits.polo_cero``, sobre el
``ZPK`` y las fracciones parciales de control); aquí solo se mueven puntos y
se pintan curvas.

Accesibilidad (§17.7): todo lo que se ve se dice también en texto (estado,
polos y ceros con sus valores), y el teclado mueve el elemento elegido (Tab para
elegir, flechas para mover).
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
    QWidget,
)

from academic_core.ui.plot import COLORES, Curva, Ejes, Marcador, PlotWidget

#: Radio (px) dentro del cual un clic toma un polo o un cero.
RADIO_AGARRE = 14.0


class PlanoS(PlotWidget):
    """El plano ``s``: ``PlotWidget`` con polos y ceros que se arrastran."""

    movido = Signal(str, int, object, object)    # (qué, índice, re, im) al arrastrar
    soltado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Plano s: polos y ceros arrastrables")
        self._elementos: list = []      # (qué, índice) en el orden de ``marcadores``
        self._agarrado = None           # índice en ``_elementos`` mientras se arrastra
        self._elegido = 0

    def fijar_elementos(self, ejes, curvas, polos, ceros, cursores=()) -> None:
        marcadores, elementos = [], []
        for i, (re, im) in enumerate(polos):
            marcadores.append(Marcador(re, im, f"×p{i + 1}"))
            elementos.append(("polo", i))
        for i, (re, im) in enumerate(ceros):
            marcadores.append(Marcador(re, im, f"○z{i + 1}"))
            elementos.append(("cero", i))
        self._elementos = elementos
        self.fijar(ejes, curvas, cursores, tuple(marcadores))

    # -- geometría ---------------------------------------------------------------
    def _a_dato(self, px: float, py: float) -> tuple:
        """Píxel → ``(re, im)`` con la vista actual (ejes lineales)."""
        trazo = self.trazo()
        x0, y0, x1, y1 = trazo.rect
        (xlo, xhi), (ylo, yhi) = trazo.eje_x, trazo.eje_izq
        re = xlo + (xhi - xlo) * Decimal(repr((px - x0) / (x1 - x0)))
        im = ylo + (yhi - ylo) * Decimal(repr((y1 - py) / (y1 - y0)))
        return re, im

    def elemento_en(self, px: float, py: float):
        """Índice del elemento más cercano a ``(px, py)`` dentro del radio, o ``None``."""
        trazo = self.trazo()
        mejor, dist = None, RADIO_AGARRE
        for i, (mx, my, _e) in enumerate(trazo.marcadores):
            d = ((mx - px) ** 2 + (my - py) ** 2) ** 0.5
            if d <= dist:
                mejor, dist = i, d
        return mejor

    def _mueve_a(self, indice: int, px: float, py: float) -> None:
        re, im = self._a_dato(px, py)
        que, i = self._elementos[indice]
        self.movido.emit(que, i, re, im)

    # -- ratón y teclado ---------------------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802 — Qt override
        if event.button() == Qt.MouseButton.LeftButton and not (
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            p = event.position()
            hit = self.elemento_en(p.x(), p.y())
            if hit is not None:
                self._agarrado = self._elegido = hit
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 — Qt override
        if self._agarrado is not None:
            p = event.position()
            self._mueve_a(self._agarrado, p.x(), p.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 — Qt override
        if self._agarrado is not None:
            self._agarrado = None
            self.soltado.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 — Qt override
        """Tab/Mayús+Tab o [ y ] eligen el elemento; las flechas lo mueven 1/50 del rango."""
        tecla = event.key()
        n = len(self._elementos)
        if n and tecla in (Qt.Key.Key_BracketRight, Qt.Key.Key_Tab):
            self._elegido = (self._elegido + 1) % n
            self.update()
            return
        if n and tecla in (Qt.Key.Key_BracketLeft, Qt.Key.Key_Backtab):
            self._elegido = (self._elegido - 1) % n
            self.update()
            return
        pasos = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                 Qt.Key.Key_Up: (0, 1), Qt.Key.Key_Down: (0, -1)}
        if n and tecla in pasos and event.modifiers() & Qt.KeyboardModifier.AltModifier:
            que, i = self._elementos[self._elegido]
            mx = self.marcadores[self._elegido]
            trazo = self.trazo()
            (xlo, xhi), (ylo, yhi) = trazo.eje_x, trazo.eje_izq
            dx, dy = pasos[tecla]
            self.movido.emit(que, i, mx.x + dx * (xhi - xlo) / 50, mx.y + dy * (yhi - ylo) / 50)
            self.soltado.emit()
            return
        super().keyPressEvent(event)

    @property
    def elegido(self) -> int:
        return self._elegido


class PoloCeroPlot(QWidget):
    """Plano ``s`` arrastrable + Bode + escalón, con la lectura en texto."""

    cambiado = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Polos y ceros arrastrables")
        from academic_core.domain.circuits.circuits.polo_cero import SistemaPC
        self.plano = PlanoS()
        self.bode = PlotWidget()
        self.bode.setAccessibleName("Bode del sistema")
        self.escalon = PlotWidget()
        self.escalon.setAccessibleName("Respuesta al escalón")
        self.plano.movido.connect(self._al_mover)
        self.plano.soltado.connect(self._al_soltar)
        self.campo_polos = QLineEdit("-30+95.4j")
        self.campo_polos.setAccessibleName("Polos")
        self.campo_ceros = QLineEdit("")
        self.campo_ceros.setAccessibleName("Ceros")
        self.boton_aplicar = QPushButton("Aplicar")
        self.boton_aplicar.setAccessibleName("Aplicar polos y ceros")
        self.boton_aplicar.clicked.connect(self.aplica_texto)
        self.campo_polos.returnPressed.connect(self.aplica_texto)
        self.campo_ceros.returnPressed.connect(self.aplica_texto)
        self.estado = QLabel("")
        self.estado.setWordWrap(True)
        self.estado.setAccessibleName("Estado del sistema")
        self.lectura = QLabel("")
        self.lectura.setWordWrap(True)
        self.lectura.setAccessibleName("Polos y ceros")
        forma = QFormLayout()
        forma.setContentsMargins(0, 0, 0, 0)
        fila = QHBoxLayout()
        for w in (self.campo_polos, QLabel("ceros:"), self.campo_ceros, self.boton_aplicar):
            fila.addWidget(w)
        forma.addRow("Polos:", fila)
        forma.addRow(self.estado)
        forma.addRow(self.lectura)
        graficas = QHBoxLayout()
        for g in (self.plano, self.bode, self.escalon):
            graficas.addWidget(g, 1)
        raiz = QVBoxLayout(self)
        raiz.addLayout(forma)
        raiz.addLayout(graficas, 1)
        self.sistema = None
        self.bode_datos = None
        self.escalon_datos = None
        self.motivo_error = ""
        self._rapido = False
        self._temporizador = QTimer(self)
        self._temporizador.setSingleShot(True)
        self._temporizador.setInterval(30)
        self._temporizador.timeout.connect(self._recalcula)
        self._ejes_plano = None
        self.fijar_sistema(SistemaPC(self._texto_a_elementos(self.campo_polos.text())))

    # -- entrada ---------------------------------------------------------------------
    @staticmethod
    def _texto_a_elementos(texto: str):
        from academic_core.domain.circuits.circuits.polo_cero import parsea
        return parsea(texto)

    def aplica_texto(self) -> bool:
        """Lee los campos de texto; lo que no se entiende se dice y no cambia nada."""
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.polo_cero import SistemaPC, parsea
        try:
            sistema = SistemaPC(parsea(self.campo_polos.text()), parsea(self.campo_ceros.text()))
        except EntradaInvalida as exc:
            self.motivo_error = str(exc)
            self.estado.setText(f"no se aplica: {exc}")
            return False
        self.motivo_error = ""
        self.fijar_sistema(sistema, reencuadra=True)
        return True

    def fijar_sistema(self, sistema, reencuadra: bool = True) -> None:
        self.sistema = sistema
        if reencuadra or self._ejes_plano is None:
            self._ejes_plano = self._rango(sistema)
        self._recalcula()

    @staticmethod
    def _rango(sistema) -> tuple:
        elementos = list(sistema.polos) + list(sistema.ceros)
        m = max([abs(float(e[0])) for e in elementos] + [abs(float(e[1])) for e in elementos] + [1.0])
        m *= 1.5
        return (Decimal(repr(-m)), Decimal(repr(m)), Decimal(repr(-m)), Decimal(repr(m)))

    # -- arrastre --------------------------------------------------------------------------
    def _al_mover(self, que, indice, re, im) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        try:
            self.sistema = self.sistema.mover(que, indice, re, im)
        except EntradaInvalida as exc:
            self.estado.setText(f"no se mueve: {exc}")
            return
        self._rapido = True
        self._temporizador.start()

    def _al_soltar(self) -> None:
        self._temporizador.stop()
        self._rapido = False
        self._recalcula()

    # -- cálculo y pintado ---------------------------------------------------------------------
    def _recalcula(self) -> None:
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.polo_cero import bode, escalon
        s = self.sistema
        xlo, xhi, ylo, yhi = self._ejes_plano
        self.campo_polos.setText(self._texto_elementos(s.polos))
        self.campo_ceros.setText(self._texto_elementos(s.ceros))
        # plano s
        frontera = Curva(nombre="frontera de estabilidad (eje jω)",
                         puntos=((Decimal(0), ylo), (Decimal(0), yhi)), eje="izq",
                         estilo="discontinua", color=COLORES[2])
        ejes = Ejes(etiqueta_x="Re(s)", etiqueta_izq="Im(s)", x_min=xlo, x_max=xhi,
                    y_min=ylo, y_max=yhi)
        self.plano.fijar_elementos(ejes, (frontera,), s.polos, s.ceros)
        # Bode y escalón
        n_f, n_t = (31, 100) if self._rapido else (81, 240)
        wmax = max([abs(complex(float(e[0]), float(e[1]))) for e in (*s.polos, *s.ceros)] + [1.0])
        f0 = wmax / (2 * 3.141592653589793)
        freqs = [Decimal(repr(f0 * 10 ** (-2 + 4 * k / (n_f - 1)))) for k in range(n_f)]
        try:
            self.bode_datos = bode(s, freqs)
        except (EntradaInvalida, ArithmeticError) as exc:
            self.bode_datos = None
            self.estado.setText(f"Bode no disponible: {exc}")
        self.bode.fijar(Ejes(etiqueta_x="f (Hz)", etiqueta_izq="dB", etiqueta_der="rad",
                             x_log=True), self._curvas_bode())
        t_fin = self._t_final(s)
        tiempos = [Decimal(repr(t_fin * k / (n_t - 1))) for k in range(n_t)]
        self.escalon_datos = None
        try:
            t, v, tags = escalon(s, tiempos)
            self.escalon_datos = (t, v, tags)
        except (EntradaInvalida, ArithmeticError) as exc:
            self.estado.setText(f"escalón no disponible: {exc}")
        self.escalon.fijar(Ejes(etiqueta_x="t", unidad_x="s", etiqueta_izq="y"),
                           self._curvas_escalon())
        self._texto(s)
        self.cambiado.emit()

    @staticmethod
    def _t_final(s) -> float:
        """Unas 6 constantes de tiempo del polo más lento (o 10/ωmax si no hay)."""
        lentos = [abs(float(p[0])) for p in s.polos if p[0] != 0]
        base = min(lentos) if lentos else None
        wmax = max([abs(complex(float(e[0]), float(e[1]))) for e in (*s.polos, *s.ceros)] + [1.0])
        return 6.0 / base if base else 20.0 / wmax

    def _curvas_bode(self) -> tuple:
        if self.bode_datos is None:
            return ()
        d = self.bode_datos
        return (Curva("magnitud", tuple(zip(d.frecuencias, d.db)), "izq", "continua", COLORES[0]),
                Curva("fase", tuple(zip(d.frecuencias, d.fase_rad)), "der", "discontinua",
                      COLORES[1]))

    def _curvas_escalon(self) -> tuple:
        if self.escalon_datos is None:
            return ()
        t, v, _tags = self.escalon_datos
        return (Curva("escalón", tuple(zip(t, v)), "izq", "continua", COLORES[0]),)

    @staticmethod
    def _texto_elementos(elementos) -> str:
        """Texto que ``parsea`` vuelve a leer (un representante por par)."""
        partes, vistos = [], set()
        for re, im in elementos:
            if im == 0:
                partes.append(f"{float(re):.6g}")
            elif (re, -im) not in vistos:
                partes.append(f"{float(re):.6g}{'+' if im > 0 else '-'}{abs(float(im)):.6g}j")
            vistos.add((re, im))
        return " ".join(partes)

    def _texto(self, s) -> None:
        estado = s.estado()
        leyenda = {"estable": "todos los polos en el semiplano izquierdo (Re s < 0)",
                   "marginal": "hay polos sobre el eje jω: oscilación sostenida o integrador",
                   "inestable": "hay polos en el semiplano derecho (Re s > 0): la respuesta crece"}[estado]
        extra = ""
        if self.escalon_datos is not None:
            valores = self.escalon_datos[1]
            final = float(valores[-1])
            mp = max(float(v) for v in valores)
            if estado == "estable" and abs(final) > 1e-9:
                extra = f" · valor final ≈ {final:.4g} · pico {mp:.4g} ({(mp / final - 1) * 100:+.3g} %)"
        self.estado.setText(f"Sistema {estado}: {leyenda}{extra}")
        self.lectura.setText(
            "polos: " + "; ".join(f"p{i + 1} = {float(r):.5g}{float(m):+.5g}j"
                                  for i, (r, m) in enumerate(s.polos))
            + (" · ceros: " + "; ".join(f"z{i + 1} = {float(r):.5g}{float(m):+.5g}j"
                                        for i, (r, m) in enumerate(s.ceros)) if s.ceros else ""))
