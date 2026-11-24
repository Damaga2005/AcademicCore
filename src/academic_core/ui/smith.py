# SPDX-License-Identifier: MIT
"""CI-7: la carta de Smith (§17.5).

La carta con la **carta de resistencia constante** y los **arcos de reactancia
constante** ✓, el punto de carga y el círculo de ROE ✓ — la geometría la da el
motor de RF (``rf.smith`` ✓) y aquí solo se pinta ✓.

Como en el resto del núcleo de gráficas (§17.5 ✓), la geometría es **pura**
(``layout_smith`` ✓, sin Qt ✓) para poder comprobarse exactamente ✓, y el color
nunca es la única señal ✓: la rejilla va en gris y el punto de carga lleva su
etiqueta ✓.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QLabel, QWidget

from academic_core.ui.dialogs import DialogFrame
from academic_core.ui.plot import color_de

#: Las resistencias normalizadas cuya circunferencia se dibuja ✓.
RESISTENCIAS = (Decimal(0), Decimal("0.2"), Decimal("0.5"), Decimal(1),
                 Decimal(2), Decimal(5))
#: Las reactancias normalizadas cuyo arco se dibuja ✓.
REACTANCIAS = (Decimal("0.2"), Decimal("0.5"), Decimal(1), Decimal(2), Decimal(5))


@dataclass(frozen=True)
class Circulo:
    """Un círculo o arco de la carta, en píxeles ✓."""

    cx: float
    cy: float
    radio: float
    etiqueta: str = ""
    completo: bool = True


@dataclass(frozen=True)
class TrazoSmith:
    """La geometría de la carta ✓ (puro, sin Qt ✓)."""

    circulos: tuple = ()
    eje_real: tuple = ()        # (x0, y0, x1, y1) del eje real
    unidad: tuple = ()          # (cx, cy, r) del círculo unidad
    carga: tuple | None = None  # (x, y, etiqueta)
    roe: tuple | None = None    # (x, y, r) del círculo de ROE (o VSWR)
    trayectoria: tuple = ()      # los puntos por los que pasa la carga
    especificacion: tuple | None = None   # (cx, cy, r) del círculo |Γ| = (S−1)/(S+1)
    rect: tuple = ()
    vacio: bool = True


def layout_smith(gamma, ancho: int = 480, alto: int = 480,
                 margenes: tuple = (30, 30, 30, 30),
                 trayectoria: tuple = (), gamma_lim=None,
                 admisible: bool = False) -> TrazoSmith:
    """La geometría de la carta de Smith ✓: círculos, ejes y punto de carga ✓.

    ``gamma`` es el coeficiente de reflexión (complejo ✓) del punto de carga ✓.

    ``admisible=True`` es la carta de **admitancia**: la rejilla de la Z girada 180°. Aquí
    se dibuja la misma rejilla sin girar y el punto en **−Γ**, que es lo mismo; así la
    circunferencia que pasa por el punto es la de conductancia g y el arco el de
    susceptancia b (``y = g + jb``; −Γ = (y − 1)/(y + 1)). CI-16 (2026-11-24): antes este
    modo se ignoraba y la carta «Y» era idéntica a la «Z» (``gamma_admisible`` da el mismo
    Γ que la Z, porque Γ no depende de cómo se escriba la carga).
    """
    signo_punto = -1.0 if admisible else 1.0
    letra_r, letra_x = ("G", "B") if admisible else ("R", "X")
    from academic_core.domain.circuits.rf.smith import (
        reactance_circle,
        resistance_circle,
    )
    izq, der, arriba, abajo = margenes
    cx = (ancho + izq - der) / 2.0
    cy = (alto + arriba - abajo) / 2.0
    radio = min(ancho - izq - der, alto - arriba - abajo) / 2.0
    if radio <= 0:
        return TrazoSmith(vacio=True)

    circulos = []
    for r in RESISTENCIAS:
        circulo = resistance_circle(r)
        circulos.append(Circulo(
            cx + float(circulo.center.re) * radio,
            cy - float(circulo.center.im) * radio,
            float(circulo.radius) * radio,
            f"{letra_r}={r}", completo=True))
    for x in REACTANCIAS:
        for signo in (1, -1):
            arco = reactance_circle(x * signo)
            circulos.append(Circulo(
                cx + float(arco.center.re) * radio,
                cy - float(arco.center.im) * radio,
                float(arco.radius) * radio,
                f"{letra_x}={signo * x}", completo=False))

    carga = None
    if gamma is not None:
        gx = cx + signo_punto * float(gamma.re) * radio
        gy = cy - signo_punto * float(gamma.im) * radio
        carga = (gx, gy, "carga")
        # El circulo de ROE (que es el de VSWR: 1/|Gamma|) pasa por la carga ✓.
        modulo = float(gamma.modulus())
        roe = (cx, cy, max(modulo * radio, 0.0))
    else:
        roe = None
    puntos_trayectoria = tuple(
        (cx + signo_punto * float(p.re) * radio, cy - signo_punto * float(p.im) * radio)
        for p in trayectoria)
    return TrazoSmith(
        circulos=tuple(circulos),
        eje_real=(cx - radio, cy, cx + radio, cy),
        unidad=(cx, cy, radio),
        carga=carga,
        roe=roe,
        trayectoria=puntos_trayectoria,
        especificacion=(None if gamma_lim is None
                        else (cx, cy, float(gamma_lim) * radio)),
        rect=(izq, arriba, ancho - der, alto - abajo),
        vacio=False)


class SmithPlot(QWidget):
    """La carta de Smith: la rejilla, el punto de carga y el círculo de ROE ✓."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Carta de Smith")
        self.gamma = None
        self.trayectoria = ()
        self.admisible = False
        # CI-7 ola 40 (§8.9.3): especificación ROE ≤ S sobre la carga y su trayectoria.
        self.roe_max = None
        self.resultado_roe = None
        self.etiqueta_roe = QLabel("")
        self.etiqueta_roe.setWordWrap(True)
        self.etiqueta_roe.setAccessibleName("Especificación de ROE")
        self.etiqueta = QLabel("")
        self.etiqueta.setWordWrap(True)
        self.etiqueta.setAccessibleName("Punto de carga")
        self.setMinimumSize(320, 320)

    def fijar(self, gamma, etiqueta: str = "", trayectoria=(),
             admisible: bool = False) -> None:
        """Fija el punto de carga (el coeficiente de reflexion ✓).

        ``admisible=True`` dibuja la carta de **admitancia** (Y ✓): la misma
        rejilla (girada 180 grados ✓) con el Gamma de admitancia ✓, que es el
        que pide el 17.5 (Smith en Z y en Y ✓).
        """
        """Fija el punto de carga (el coeficiente de reflexion ✓).

        ``trayectoria`` son los puntos por los que pasa la carga al moverse a lo
        largo de la línea sin pérdidas ✓ (el motor los da ✓).
        """
        self.gamma = gamma
        self.trayectoria = tuple(trayectoria)
        self.admisible = admisible
        self.etiqueta.setText(etiqueta)
        self._evalua_roe()
        self.update()

    def fijar_roe_max(self, roe_max) -> None:
        """``ROE ≤ roe_max`` (texto, ``Decimal`` o ``None`` para quitarla)."""
        self.roe_max = roe_max
        self._evalua_roe()
        self.update()

    def _evalua_roe(self) -> None:
        """Comprueba la ROE con el dominio (``anotaciones_vistas.comprueba_roe``)."""
        from academic_core.domain.circuits.circuits.anotaciones_vistas import comprueba_roe
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        self.resultado_roe = None
        if self.gamma is None:
            self.etiqueta_roe.setText("")
            return
        texto = self.roe_max
        if isinstance(texto, str):
            texto = texto.strip().replace(",", ".") or None
        puntos = (self.gamma,) + tuple(self.trayectoria)
        error = ""
        try:
            res = comprueba_roe(puntos, texto)
        except EntradaInvalida as exc:
            error = f"especificación de ROE no válida: {exc}"
            res, texto = comprueba_roe(puntos, None), None
        self.resultado_roe = res
        roe = "no finita" if res.roe is None else f"{float(res.roe):.4g}"
        donde = "la carga" if res.indice == 0 else f"el punto {res.indice} de la trayectoria"
        partes = [error] if error else []
        partes += [f"|Γ| máx = {float(res.gamma_max):.4g} (ROE = {roe}) en {donde}"]
        if texto is not None:
            veredicto = "CUMPLE" if res.cumple else "NO CUMPLE"
            partes.append(f"especificación ROE ≤ {texto}: {veredicto} "
                          f"(|Γ| límite {float(res.gamma_lim):.4g}, "
                          f"margen {float(res.margen):+.4g})")
        partes.extend(res.avisos)
        self.etiqueta_roe.setText(" · ".join(partes))

    def trazo(self) -> TrazoSmith:
        """La geometría actual ✓."""
        lim = None
        if self.resultado_roe is not None and self.resultado_roe.gamma_lim is not None:
            lim = self.resultado_roe.gamma_lim
        return layout_smith(self.gamma, max(1, self.width()), max(1, self.height()),
                            trayectoria=self.trayectoria, gamma_lim=lim,
                            admisible=self.admisible)

    def paintEvent(self, event) -> None:  # noqa: N802 — Qt override
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        trazo = self.trazo()
        if trazo.vacio:
            pintor.end()
            return
        pintor.fillRect(self.rect(), color_de("card"))
        # la rejilla en gris: el color nunca es la unica senal (17.7 ✓)
        pintor.setPen(QPen(color_de("border_control"), 1))  # se lee el valor en ella: ≥ 3:1 (CI-16 A8)
        for circulo in trazo.circulos:
            if circulo.completo:
                pintor.drawEllipse(QPointF(circulo.cx, circulo.cy),
                                   circulo.radio, circulo.radio)
            else:
                # el arco de reactancia se dibuja como un arco de 180 grados ✓
                pintor.drawArc(QRectF(circulo.cx - circulo.radio, circulo.cy - circulo.radio,
                                      2 * circulo.radio, 2 * circulo.radio),
                               0, 180 * 16)
        # el eje real y el circulo unidad
        pintor.setPen(QPen(color_de("secondary"), 1))
        x0, y0, x1, y1 = trazo.eje_real
        pintor.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        cx, cy, radio = trazo.unidad
        pintor.drawEllipse(QPointF(cx, cy), radio, radio)
        # el circulo de ROE
        if trazo.roe:
            ox, oy, oradio = trazo.roe
            pintor.setPen(QPen(color_de("series1"), 1, Qt.PenStyle.DashLine))
            pintor.drawEllipse(QPointF(ox, oy), oradio, oradio)
        # CI-7 ola 40: el círculo de la especificación de ROE (raya-punto)
        if trazo.especificacion:
            ex, ey, eradio = trazo.especificacion
            pintor.setPen(QPen(color_de("series5"), 1, Qt.PenStyle.DashDotLine))
            pintor.drawEllipse(QPointF(ex, ey), eradio, eradio)
        # el punto de carga: un punto con su etiqueta (no solo color ✓)
        if trazo.carga:
            px, py, etiqueta = trazo.carga
            pintor.setPen(QPen(color_de("series4"), 2))
            pintor.drawEllipse(QPointF(px, py), 5, 5)
            if etiqueta:
                pintor.drawText(QPointF(px + 8, py - 6), etiqueta)
        # la trayectoria de la carga al moverse por la linea (su propio estilo ✓)
        if trazo.trayectoria:
            pintor.setPen(QPen(color_de("series2"), 2, Qt.PenStyle.DotLine))
            poligono = QPolygonF([QPointF(px, py) for px, py in trazo.trayectoria])
            pintor.drawPolyline(poligono)
        pintor.end()


class SmithDialog(DialogFrame):
    """El diálogo de la carta de Smith ✓."""

    def __init__(self, parent, gamma, etiqueta: str = "", trayectoria=(),
                 admisible: bool = False):
        # CI-16 (2026-11-24): ``admisible`` faltaba aquí, y la página «Circuitos» lo pasa
        # siempre: el botón «Carta de Smith…» acababa en ``TypeError`` en las dos cartas.
        super().__init__(
            parent, "Carta de Smith",
            context="La impedancia de carga sobre la carta, con la rejilla de "
                    "resistencias y reactancias constantes, el círculo de ROE (VSWR) y la "
                    "trayectoria si la carga se mueve por una línea sin pérdidas (§17.5).",
            primary="Cerrar", secondary=None, min_width=560)
        self.grafica = SmithPlot()
        self.grafica.fijar(gamma, etiqueta, trayectoria, admisible=admisible)
        self.body.addWidget(self.grafica)
        # CI-7 ola 40 (§8.9.3): especificación de ROE máxima.
        from PySide6.QtWidgets import QHBoxLayout, QLineEdit
        self.roe_max = QLineEdit()
        self.roe_max.setAccessibleName("ROE máxima (especificación)")
        self.roe_max.setPlaceholderText("ROE máxima, p. ej. 2 (vacío: sin especificación)")
        self.roe_max.editingFinished.connect(
            lambda: self.grafica.fijar_roe_max(self.roe_max.text() or None))
        fila = QHBoxLayout()
        fila.addWidget(QLabel("Especificación ROE ≤"))
        fila.addWidget(self.roe_max)
        self.body.addLayout(fila)
        self.body.addWidget(self.grafica.etiqueta_roe)
