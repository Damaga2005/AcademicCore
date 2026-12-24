# SPDX-License-Identifier: MIT
"""Cómo se dibuja un circuito digital: puertas IEC y ANSI, biestables, buses, visores y valores en vivo.

Solo pinta: lo usan el editor de widgets (``digital_editor.py``) y el logigrama en QML
(``qml_digital_canvas.py``) a través de ``digital_lienzo.LienzoDigital``.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPainterPath,
    QPen,
    QTransform,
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
)
from academic_core.domain.digital import visores as V
from academic_core.domain.digital.esquema import BLOQUES, MSI, SUB
from academic_core.domain.digital.esquema import interior as interior_de
from academic_core.ui import digital_geometria as G
from academic_core.ui import textos_digital as TX
from academic_core.ui.canvas import (
    MiniMap,
)
from academic_core.ui.canvas.geometry import Bounds
from academic_core.ui.theme import current_tokens

#: DL-13 (§16.1): cuánto más grueso es un cable a 1 que uno a 0 (en píxeles)
GROSOR_UNO = 1.4

INVERTED = {"NOT", "NAND", "NOR", "XNOR"}

SYMBOL = {"NOT": "1", "AND": "&", "NAND": "&", "OR": "≥1", "NOR": "≥1", "XOR": "=1", "XNOR": "=1"}

#: Por debajo de estos píxeles por celda se dibuja en modo simplificado (cajas y cables sin
#: símbolos, pines ni texto): con miles de elementos a la vista el detalle no se distingue.
LOD_PX = 7


class PinturaDigital:
    """La parte que pinta de ``LienzoDigital`` (necesita su estado)."""

    def tokens(self):
        """Los colores del tema; otro cliente puede traer los suyos."""
        return current_tokens()

    #: DL-13 (§16.1): la leyenda de los valores, en palabras
    @property
    def LEYENDA_VALORES(self) -> str:
        return TX.t("editor.leyenda_valores")

    def live_value(self, ref: str) -> int | str | None:
        """Valor en vivo de un cable: entero (0/1 o el valor del bus), o ``"X"``, ``"Z"`` o
        ``"U"`` si algún bit no es 0/1 (circuitos con tres estados)."""
        if not self.live or not self._live_values:
            return None
        bits = self._bits.get(ref)
        if not bits or any(b not in self._live_values for b in bits):
            return None
        vs = [self._live_values[b] for b in bits]
        if all(isinstance(v, int) or v in ("0", "1") for v in vs):
            return sum(int(v) << k for k, v in enumerate(vs))
        raros = [v for v in vs if not (isinstance(v, int) or v in ("0", "1"))]
        return raros[0] if len(vs) == 1 else "?"

    def _px(self, gx: float, gy: float) -> QPointF:
        x, y = self.vp.to_px(gx, gy)
        return QPointF(x, y)

    def _minimap(self) -> MiniMap | None:
        content = self._index.extent() if len(self._index) else None
        if content is None:
            return None
        view = self.vp.visible_grid_box(self.width(), self.height())
        if view.x0 <= content.x0 and view.y0 <= content.y0 and \
                content.x1 <= view.x1 and content.y1 <= view.y1:
            return None                              # todo a la vista: sin minimapa
        w, h = 160.0, 100.0
        return MiniMap(content.padded(2).union(view), view,
                       (self.width() - w - 8, self.height() - h - 8, w, h))

    def pintar(self, p: QPainter) -> None:
        """Todo el lienzo, con el color de ``palette()`` y el tamaño de ``width()`` y ``height()``."""
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        tk = self.tokens()
        p.fillRect(self.rect(), pal.base())
        ink, accent, muted = pal.text().color(), pal.highlight().color(), pal.mid().color()
        u = self.vp.unit()
        view = self.vp.visible_grid_box(self.width(), self.height()).padded(2)
        if self.show_grid and u >= 6:
            p.setPen(QPen(muted, 1))
            step = 2 if u >= 10 else 6
            gx0, gy0 = int(view.x0) // step * step, int(view.y0) // step * step
            for gx in range(gx0, int(view.x1) + 1, step):
                for gy in range(gy0, int(view.y1) + 1, step):
                    p.drawPoint(self._px(gx, gy))
        els = self.design.elements
        sev = {}
        for f in self._findings:
            if f.elemento in els and f.elemento not in sev:
                sev[f.elemento] = f.gravedad
        color_sev = {"error": QColor(tk.error_ink), "aviso": QColor(tk.warning_ink),
                     "info": QColor(tk.info_ink)}

        # cables (con culling por caja)
        if u < LOD_PX:
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        lod = u < LOD_PX
        if lod:
            self._pintar_simplificado(p, ink, accent, muted, tk)
        for (s, d, pin), pts in ([] if lod else self._rutas.items()):
            if not Bounds.of(pts).intersects(view):
                continue
            col, width, estilo, _raro, val = self._estilo_cable(s, d, ink, accent, muted, tk)
            p.setPen(QPen(col, width, estilo))
            path = QPainterPath(self._px(*pts[0]))
            for q in pts[1:]:
                path.lineTo(self._px(*q))
            p.drawPath(path)
            texto = self.etiqueta_valor(s, val)
            if texto:
                p.drawText(self._px(pts[0][0] + 0.3, pts[0][1] - 0.2), texto)
        p.setBrush(ink)
        p.setPen(Qt.PenStyle.NoPen)
        for (x, y) in self._uniones:
            if view.contains(x, y):
                p.drawEllipse(self._px(x, y), 3, 3)

        # elementos visibles (índice espacial)
        visibles = self._index.query(view)
        self.painted = len(visibles)
        self.simplificado = u < LOD_PX
        if self.simplificado:
            # DL-13 (R4): todas las cajas de una vez (trayecto en celdas, en caché) y,
            # encima, solo las que llevan color (selección, error o aviso)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            p.save()
            p.setTransform(QTransform(u, 0, 0, u, self.vp.pan_x, self.vp.pan_y))
            pluma = QPen(ink, 1)
            pluma.setCosmetic(True)
            p.setPen(pluma)
            p.setBrush(pal.window())
            p.drawPath(self._cache_lod["cajas"])
            p.restore()
            p.setBrush(pal.window())
            for eid in set(self.selection.ids) | {e for e, g in sev.items()
                                                   if g in ("error", "aviso")}:
                if eid not in els:
                    continue
                b = G.caja(els[eid])
                col = color_sev.get(sev.get(eid))
                p.setPen(QPen(accent if eid in self.selection.ids else col, 1))
                p.drawRect(QRectF(self._px(b.x0, b.y0), self._px(b.x1, b.y1)))
            visibles = []
        if self.resaltados:
            halo = QColor(tk.warning_ink)
            fondo = QColor(tk.warning_ink)      # translúcido: token de texto ya clasificado
            fondo.setAlpha(48)
            for eid in visibles:
                if eid in self.resaltados:
                    b = G.caja(els[eid])
                    p.setPen(QPen(halo, 3))
                    p.setBrush(fondo)
                    p.drawRoundedRect(QRectF(self._px(b.x0 - 0.3, b.y0 - 0.3),
                                             self._px(b.x1 + 0.3, b.y1 + 0.3)), 4, 4)
        for eid in visibles:
            el = els[eid]
            selected = eid in self.selection.ids or eid == (self._src or "").split(".")[0]
            col = color_sev.get(sev.get(eid)) if sev.get(eid) in ("error", "aviso") else None
            p.setPen(QPen(accent if selected else (col or ink), 2.4 if selected or col else 1.4))
            p.setBrush(pal.window())
            self._paint_element(p, eid, el, ink)
            if sev.get(eid) == "info":
                p.setBrush(color_sev["info"])
                p.setPen(Qt.PenStyle.NoPen)
                b = G.caja(el)
                p.drawEllipse(self._px(b.x1, b.y0), 3, 3)

        # cable en curso, marco de selección, cursor de teclado
        d = self._drag
        if d and d["kind"] == "marquee":
            p.setPen(QPen(accent, 1, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(d["a"], d["b"]).normalized())
        if self.hasFocus() and not self.selection and self.tool != "select":
            p.setPen(QPen(accent, 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self._px(*self._cursor), self._px(self._cursor[0] + 1, self._cursor[1] + 1)))
        if self.show_minimap and (mm := self._minimap()):
            self._paint_minimap(p, mm, ink, accent, pal)

    def _estilo_cable(self, s: str, d: str, ink, accent, muted, tk):
        """``(color, grosor, trazo, raro, valor)`` de un cable: el mismo en el dibujo
        detallado y en el simplificado.

        DL-13 (§16.1): los valores no se distinguen solo por el color. 1 es un trazo
        continuo **grueso**, 0 continuo fino, X (y U, «?») **raya y punto**, Z
        **discontinuo**; en el dibujo detallado cada cable lleva además su valor escrito
        (``etiqueta_valor``)."""
        hot = s == self._hover_net
        val = self.live_value(s)
        uno = self._width_of(s) == 1
        width = 1.6 if uno else 3.2
        raro = isinstance(val, str)                  # X, Z, U o «?» (tres estados)
        col = accent if hot or (not raro and val and uno) else ink
        if val is not None and not raro and not val and uno:
            col = muted
        if val is not None and not raro and val and uno:
            width += GROSOR_UNO                      # 1: más grueso que 0
        estilo = Qt.PenStyle.SolidLine
        if raro and val == "Z":
            col, estilo = muted, Qt.PenStyle.DashLine  # flotante: discontinuo
        elif raro:
            col, estilo = QColor(tk.error_ink), Qt.PenStyle.DashDotLine   # desconocido
        if s.split(".")[0] in self.resaltados and d in self.resaltados:
            col, width = QColor(tk.warning_ink), width + 1.4   # camino causal (DL-7)
        return col, width + (1.0 if hot else 0.0), estilo, raro, val

    def etiqueta_valor(self, s: str, val) -> str | None:
        """El valor escrito junto al cable en el dibujo detallado: ``0``, ``1``, ``X``,
        ``Z``… o ``Ah`` en un bus (DL-13: no solo por color)."""
        if val is None:
            return None
        if isinstance(val, str):
            return val
        if self._width_of(s) > 1:
            return f"{val:X}h"
        return str(int(val))

    def _pintar_simplificado(self, p: QPainter, ink, accent, muted, tk) -> None:
        """DL-13 (R4): cables con miles de elementos a la vista. Los trayectos se guardan
        en celdas (no en píxeles), agrupados por estilo, y se dibujan con una
        transformación y plumas cosméticas: al desplazar no se recalcula nada. La caché
        se rehace si cambia la geometría (``_rev_geom``) o el estilo de algún cable
        (valores en vivo, resaltado, cable bajo el ratón)."""
        estilos = []
        for (s, d, _pin) in self._rutas:
            col, width, estilo, raro, val = self._estilo_cable(s, d, ink, accent, muted, tk)
            estilos.append((col.rgba(), width, estilo, val if raro or
                            (val is not None and self._width_of(s) > 1) else None))
        clave_geom = (getattr(self, "_rev_geom", 0), id(self.design))
        c = getattr(self, "_cache_lod", None)
        if c is None or c["geom"] != clave_geom:
            cajas = QPainterPath()
            for e in self.design.elements.values():
                b = G.caja(e)
                cajas.addRect(QRectF(b.x0, b.y0, b.x1 - b.x0, b.y1 - b.y0))
            c = self._cache_lod = {"geom": clave_geom, "cajas": cajas, "estilos": None}
        if c["estilos"] != estilos:
            grupos: dict = {}
            for pts, (rgba, width, estilo, _t) in zip(self._rutas.values(), estilos, strict=True):
                path = grupos.setdefault((rgba, width, estilo), QPainterPath())
                path.moveTo(*pts[0])
                for q in pts[1:]:
                    path.lineTo(*q)
            c["estilos"], c["grupos"] = estilos, grupos
        u = self.vp.unit()
        p.save()
        p.setTransform(QTransform(u, 0, 0, u, self.vp.pan_x, self.vp.pan_y))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for (rgba, width, estilo), path in c["grupos"].items():
            pluma = QPen(QColor.fromRgba(rgba), width, estilo)
            pluma.setCosmetic(True)
            p.setPen(pluma)
            p.drawPath(path)
        p.restore()
        for pts, (rgba, _w, _e, texto) in zip(self._rutas.values(), estilos, strict=True):
            if texto is not None:                    # X/Z o valor de bus: como en detalle
                p.setPen(QPen(QColor.fromRgba(rgba), 1))
                p.drawText(self._px(pts[0][0] + 0.3, pts[0][1] - 0.2),
                           texto if isinstance(texto, str) else f"{texto:X}h")

    def _width_of(self, ref: str) -> int:
        bits = self._bits.get(ref)
        if bits:
            return len(bits)
        base, _, k = ref.partition(".")
        e = self.design.elements.get(base, {})
        if k and e.get("type") in BLOQUES:
            outs = G.pines_bloque(e)[1]
            return outs[int(k)][1] if int(k) < len(outs) else 1
        if k or e.get("type") not in (INPUT, JOIN):
            return 1
        return e.get("width", 1) if e.get("type") == INPUT else e.get("width", 2)

    def _paint_element(self, p: QPainter, eid: str, el: dict, ink: QColor) -> None:
        u = self.vp.unit()
        t = el["type"]
        w, h = G.tamano_local(el)
        b = G.caja(el)
        rect = QRectF(self._px(b.x0, b.y0), self._px(b.x1, b.y1))
        p.save()
        o = self._px(el["x"], el["y"])
        p.translate(o)
        rot = el.get("rot", 0)
        if rot == 90:
            p.translate(h * u, 0)
        elif rot == 180:
            p.translate(w * u, h * u)
        elif rot == 270:
            p.translate(0, w * u)
        p.rotate(rot)
        if el.get("flip"):
            p.translate(w * u, 0)
            p.scale(-1, 1)
        local = QRectF(0, 0, w * u, h * u)
        if t in TRISTATE:
            self._paint_tres_estados(p, t, local, u)
        elif t == PULLUP:
            self._paint_pullup(p, local, u)
        elif t in FLIPFLOPS:
            self._paint_biestable(p, el, local, u)
        elif t in GATES:
            self._paint_gate(p, t, el["n"], local, u)
        elif t == INPUT:
            p.drawRoundedRect(local, 4, 4)
            p.drawLine(QPointF(local.right(), local.center().y()),
                       QPointF(local.right() + 0.3 * u, local.center().y()))
        elif t == OUTPUT and self._es_visor(el):
            self._paint_visor(p, eid, el, local, u, ink)
        elif t == OUTPUT:
            path = QPainterPath(QPointF(0, local.center().y()))
            path.lineTo(0.6 * u, 0)
            path.lineTo(local.right(), 0)
            path.lineTo(local.right(), local.bottom())
            path.lineTo(0.6 * u, local.bottom())
            path.closeSubpath()
            p.drawPath(path)
        elif t in (CONST0, CONST1):
            p.drawRect(local.adjusted(0.3 * u, 0.3 * u, -0.3 * u, -0.3 * u))
        elif t == LABEL:
            path = QPainterPath(QPointF(0, local.center().y()))
            path.lineTo(0.8 * u, 0.3 * u)
            path.lineTo(local.right(), 0.3 * u)
            path.lineTo(local.right(), local.bottom() - 0.3 * u)
            path.lineTo(0.8 * u, local.bottom() - 0.3 * u)
            path.closeSubpath()
            p.drawPath(path)
        elif t in (SPLIT, JOIN):
            p.drawRect(QRectF(0.35 * u, 0.2 * u, 0.3 * u, local.height() - 0.4 * u))
        elif t == NOTE:
            p.setPen(QPen(ink, 1, Qt.PenStyle.DotLine))
            p.drawRect(local)
        elif t in BLOQUES:
            self._paint_bloque(p, el, local, u)
        for k, (lx, ly) in enumerate(G.pines_locales(el)):
            q = QPointF(lx * u, ly * u)
            p.drawLine(QPointF(q.x() - 0.3 * u, q.y()), QPointF(q.x() + self._entrante(t, ly, h) * u, q.y()))
            if (t in GATES or t in FLIPFLOPS or t in BLOQUES) \
                    and self.design.source_of(eid, k) is None:
                p.save()
                p.setPen(QPen(QColor(self.tokens().error_ink), 1.6))
                p.drawEllipse(QPointF(q.x() - 0.4 * u, q.y()), 3, 3)
                p.restore()
        p.restore()
        # texto sin girar, centrado en la caja
        if u >= 8:
            self._rotular(p, eid, el, rect, ink)

    def _rotular(self, p: QPainter, eid: str, el: dict, rect: QRectF, ink: QColor) -> None:
        p.save()
        p.setPen(QPen(ink, 1))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._label(eid, el))
        p.restore()

    @staticmethod
    def _es_visor(el: dict) -> bool:
        v = el.get("vista", "sonda")
        return v != "sonda" and not V.comprobar(v, V.anchura(el), el.get("filas"), el.get("base"))

    def visor(self, eid: str) -> dict:
        """Lo que muestra ahora la salida ``eid`` (``visores.mostrar``; desconocido si no
        está en vivo o la red no tiene valor 0/1)."""
        el = self.design.elements[eid]
        src = self.design.source_of(eid, 0)
        val = self.live_value(src) if (src and self.live) else None
        return V.mostrar(el, val)

    @property
    def LUZ(self) -> QColor:
        """Color de un visor encendido: token ``error_ink`` del tema (rojo en todos)."""
        return QColor(self.tokens().error_ink)

    def _paint_visor(self, p: QPainter, eid: str, el: dict, r: QRectF, u: float,
                     ink: QColor) -> None:
        """LED, barra, 7 segmentos, hexadecimal o matriz (§9.5): encendido en rojo, apagado
        en gris; un valor desconocido se dibuja en discontinuo con «?»."""
        m = self.visor(eid)
        off = QColor(ink)
        off.setAlpha(40)
        desconocido = m.get("desconocido", False)
        p.save()
        p.setPen(QPen(ink, 1, Qt.PenStyle.DashLine if desconocido else Qt.PenStyle.SolidLine))
        p.drawRoundedRect(r, 3, 3)

        def luz(on: bool):
            p.setBrush(self.LUZ if on and not desconocido else off)

        v = m["vista"]
        if v == "led":
            luz(m.get("luces", (False,))[0])
            p.drawEllipse(r.center(), 0.6 * u, 0.6 * u)
        elif v == "barra":
            luces = m.get("luces") or (False,) * V.anchura(el)
            for k, on in enumerate(luces):                 # bit 0 abajo
                y = r.bottom() - (k + 1) * u
                luz(on)
                p.drawRect(QRectF(0.5 * u, y + 0.15 * u, r.width() - 1.0 * u, 0.7 * u))
        elif v in ("7seg", "hex"):
            segs = m.get("segmentos", frozenset())
            x0, x1 = 0.9 * u, r.width() - 0.9 * u
            ya, yg, yd = 0.8 * u, r.height() / 2, r.height() - 0.8 * u
            lineas = {"a": ((x0, ya), (x1, ya)), "b": ((x1, ya), (x1, yg)),
                      "c": ((x1, yg), (x1, yd)), "d": ((x0, yd), (x1, yd)),
                      "e": ((x0, yg), (x0, yd)), "f": ((x0, ya), (x0, yg)),
                      "g": ((x0, yg), (x1, yg))}
            for s_, (a, b) in lineas.items():
                col = self.LUZ if s_ in segs and not desconocido else off
                p.setPen(QPen(col, max(2.0, 0.3 * u), Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(*a), QPointF(*b))
            if V.anchura(el) == 8:
                luz("dp" in segs)
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(x1 + 0.45 * u, yd), 0.18 * u, 0.18 * u)
        elif v == "matriz":
            f = el["filas"]
            c = V.anchura(el) // f
            filas = m.get("matriz") or ((False,) * c,) * f
            for i, fila in enumerate(filas):
                for j, on in enumerate(fila):
                    luz(on)
                    p.drawEllipse(QPointF((j + 1) * u, (i + 1) * u), 0.35 * u, 0.35 * u)
        p.restore()
        if u >= 8:
            f_ = p.font()
            f_.setPointSizeF(max(5.0, min(8.0, u * 0.3)))
            p.setFont(f_)
            p.setPen(QPen(ink, 1))
            txt = "?" if desconocido else ""
            p.drawText(QRectF(0, -0.9 * u, r.width() + 2 * u, 0.9 * u),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                       f"{eid} {txt}".strip())

    def _paint_bloque(self, p: QPainter, el: dict, r: QRectF, u: float) -> None:
        """Caja con el nombre (y la anchura) de cada pin: entradas a la izquierda y salidas
        ``.j`` a la derecha, con una línea corta hacia fuera en cada salida."""
        p.drawRect(r)
        if el["type"] == SUB:                                # doble borde: es tuyo y se abre
            p.drawRect(r.adjusted(0.15 * u, 0.15 * u, -0.15 * u, -0.15 * u))
        ent, sal = G.pines_bloque(el)
        if u < 10:
            return
        f = p.font()
        f.setPointSizeF(max(5.0, min(8.0, u * 0.3)))
        p.setFont(f)
        for k, (n, w) in enumerate(ent):
            txt = f"{n}[{w - 1}:0]" if w > 1 else n
            p.drawText(QRectF(0.25 * u, (k + 0.5) * u, r.width() / 2, u),
                       Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, txt)
        for k, (n, w) in enumerate(sal):
            txt = f"{n}[{w - 1}:0]" if w > 1 else n
            y = (k + 1) * u
            p.drawText(QRectF(r.width() / 2, y - 0.5 * u, r.width() / 2 - 0.25 * u, u),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, txt)
            p.drawLine(QPointF(r.right(), y), QPointF(r.right() + 0.3 * u, y))

    def _label(self, eid: str, el: dict) -> str:
        t = el["type"]
        val = self._live_values.get(eid) if self.live else None
        if t in BLOQUES:
            inn = interior_de(el)
            if isinstance(inn, str):
                return TX.t("editor.no_valido", eid=eid)
            nombre = el.get("componente") if t == MSI else (el.get("nombre") or "SUB")
            return f"{nombre}\n{eid}"
        if t in FLIPFLOPS:
            nombre = {"DFF": "D", "TFF": "T", "JKFF": "JK", "SRFF": "SR", "DLATCH": TX.t("editor.latch_d")}[t]
            return f"{nombre}\n{eid}" + (f"\nQ = {val}" if val is not None else "")
        if t in TRISTATE:
            return f"EN{'' if t == 'BUFIF1' else '̅'}\n{eid}"
        if t == PULLUP:
            return f"VCC\n{eid}"
        if t in GATES:
            sym = SYMBOL[t] if self.style_id == "iec" else ""
            od = " OD" if el.get("od") else ""                  # drenador abierto
            return f"{sym}{od}\n{eid}" if sym or od else eid
        if t == INPUT:
            w = el.get("width", 1)
            if self.live:
                v = self.live_inputs.get(eid, 0)
                return f"{eid}\n= {v:X}h" if w > 1 else f"{eid}\n= {v}"
            mode = {"const": TX.t("editor.cte") + ("1" if el["initial"] == "HIGH" else "0"),
                    "toggle": "∿", "pattern": el["states"][:6]}[el["mode"]]
            return f"{eid}[{w - 1}:0]\n{mode}" if w > 1 else f"{eid}\n{mode}"
        if t == OUTPUT:
            if self._es_visor(el):
                return ""                                # el visor lleva su nombre dentro
            w = el.get("width", 1)
            src = self.design.source_of(eid, 0)
            v = self.live_value(src) if src else None
            name = f"{eid}[{w - 1}:0]" if w > 1 else eid
            if isinstance(v, str):
                return f"{name}\n= {v}"
            if v is not None and "base" in el and not V.comprobar("sonda", w, None, el["base"]):
                return f"{name}\n= {V.texto(v, w, el['base'])}"
            if v is not None:
                return f"{name}\n= {v:X}h" if w > 1 else f"{name}\n= {v}"
            return name
        if t in (CONST0, CONST1):
            return t[-1]
        if t == LABEL:
            return el["net"]
        if t == NOTE:
            return el.get("text", "")
        if t == SPLIT:
            return ""
        if t == JOIN:
            return ""
        return eid if val is None else f"{eid}={val}"

    def _entrante(self, t: str, ly: float, h: float) -> float:
        """Cuánto se mete la curva cóncava del fondo de OR/NOR/XOR/XNOR en ANSI a la altura
        ``ly`` (en celdas): el pin se prolonga hasta tocarla. La curva es la cuadrática de
        ``_paint_gate`` con control en (0,3·w, h/2): x(t) = 0,6·w·t·(1 − t), y lineal en t."""
        if self.style_id != "ansi" or t not in ("OR", "NOR", "XOR", "XNOR"):
            return 0.0
        w = 4.0 - (0.4 if t in INVERTED else 0.0)
        f = ly / h
        return 0.6 * w * f * (1 - f)

    def _paint_biestable(self, p: QPainter, el: dict, r: QRectF, u: float) -> None:
        """Caja con el nombre de cada pin, el triángulo de reloj (con círculo de negación si
        es de flanco descendente; en un latch, «EN» o «EN̅») y Q a la derecha."""
        from academic_core.domain.digital.drc import pines_biestable
        p.drawRect(r.adjusted(0, 0.2 * u, -0.3 * u, -0.2 * u))
        f = p.font()
        f.setPointSizeF(max(5.0, 0.42 * u))
        p.save()
        p.setFont(f)
        for k, nombre in enumerate(pines_biestable(el)):
            y = (k + 1.0) * u
            if nombre == "CLK" and el.get("type") == "DLATCH":
                # latch por nivel: habilitación EN (EN̅ si es transparente con EN = 0)
                p.drawText(QRectF(0.1 * u, y - 0.4 * u, 1.6 * u, 0.8 * u),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           "EN̅" if el.get("flanco") == "desc" else "EN")
            elif nombre == "CLK":
                tri = QPainterPath(QPointF(0, y - 0.3 * u))
                tri.lineTo(0.35 * u, y)
                tri.lineTo(0, y + 0.3 * u)
                p.drawPath(tri)
                if el.get("flanco") == "desc":
                    p.drawEllipse(QPointF(-0.15 * u, y), 0.15 * u, 0.15 * u)
            else:
                p.drawText(QRectF(0.1 * u, y - 0.4 * u, 1.6 * u, 0.8 * u),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, nombre)
        p.drawText(QRectF(r.right() - 1.3 * u, r.center().y() - 0.4 * u, 0.9 * u, 0.8 * u),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Q")
        p.restore()

    def _paint_pullup(self, p: QPainter, r: QRectF, u: float) -> None:
        """Resistencia en zigzag del pin (izquierda) a la línea de alimentación (arriba)."""
        cy = r.center().y()
        x0, x1 = r.left() + 0.3 * u, r.right() - 0.5 * u
        path = QPainterPath(QPointF(r.left(), cy))
        path.lineTo(x0, cy)
        n = 6
        for k in range(1, n + 1):
            path.lineTo(x0 + (x1 - x0) * k / n, cy + (0.3 * u if k % 2 else -0.3 * u))
        path.lineTo(x1, cy)
        p.drawPath(path)
        p.drawLine(QPointF(x1, cy), QPointF(x1, r.top() + 0.2 * u))
        p.drawLine(QPointF(x1 - 0.3 * u, r.top() + 0.2 * u), QPointF(x1 + 0.3 * u, r.top() + 0.2 * u))

    def _paint_tres_estados(self, p: QPainter, t: str, r: QRectF, u: float) -> None:
        """Triángulo de buffer con la salida en el centro; el pin 0 (dato) y el pin 1
        (habilitación, rotulado «EN» y con círculo de negación en BUFIF0) entran por la
        izquierda."""
        x0, y0, x1, y1 = r.left(), r.top(), r.right(), r.bottom()
        cy = r.center().y()
        path = QPainterPath(QPointF(x0, y0 + 0.3 * u))
        path.lineTo(x1 - 0.4 * u, cy)
        path.lineTo(x0, y1 - 0.3 * u)
        path.closeSubpath()
        p.drawPath(path)
        ey = y0 + 2.0 * u
        if t == "BUFIF0":
            p.drawEllipse(QPointF(x0 + 0.2 * u, ey), 0.2 * u, 0.2 * u)
        p.drawLine(QPointF(x1 - 0.4 * u, cy), QPointF(x1 + 0.3 * u, cy))

    def _paint_gate(self, p: QPainter, t: str, n: int, r: QRectF, u: float) -> None:
        inv = t in INVERTED
        if self.style_id == "iec":
            p.drawRect(r)
        else:                                          # ANSI/IEEE: forma distintiva
            x0, y0, x1, y1 = r.left(), r.top(), r.right() - (0.4 * u if inv else 0), r.bottom()
            path = QPainterPath()
            if t in ("AND", "NAND"):
                mx = x0 + (x1 - x0) * 0.45
                path.moveTo(x0, y0)
                path.lineTo(mx, y0)
                path.arcTo(QRectF(mx - (x1 - mx), y0, 2 * (x1 - mx), y1 - y0), 90, -180)
                path.lineTo(x0, y1)
                path.closeSubpath()
            elif t == "NOT":
                path.moveTo(x0, y0 + 0.2 * u)
                path.lineTo(x1, (y0 + y1) / 2)
                path.lineTo(x0, y1 - 0.2 * u)
                path.closeSubpath()
            else:                                      # OR, NOR, XOR, XNOR
                path.moveTo(x0, y0)
                path.quadTo(x0 + (x1 - x0) * 0.6, y0, x1, (y0 + y1) / 2)
                path.quadTo(x0 + (x1 - x0) * 0.6, y1, x0, y1)
                path.quadTo(x0 + (x1 - x0) * 0.3, (y0 + y1) / 2, x0, y0)
                if t in ("XOR", "XNOR"):
                    back = QPainterPath()
                    back.moveTo(x0 - 0.25 * u, y0)
                    back.quadTo(x0 + (x1 - x0) * 0.3 - 0.25 * u, (y0 + y1) / 2, x0 - 0.25 * u, y1)
                    p.drawPath(back)
            p.drawPath(path)
        cy = r.center().y()
        if inv:
            p.drawEllipse(QPointF(r.right() + (0.2 * u if self.style_id == "iec" else -0.2 * u), cy),
                          0.2 * u, 0.2 * u)
        p.drawLine(QPointF(r.right() + (0.4 * u if inv and self.style_id == "iec" else 0), cy),
                   QPointF(r.right() + 0.3 * u + (0.4 * u if inv and self.style_id == "iec" else 0), cy))

    def _paint_minimap(self, p: QPainter, mm: MiniMap, ink, accent, pal) -> None:
        x, y, w, h = mm.rect
        p.setPen(QPen(ink, 1))
        p.setBrush(pal.window())
        p.drawRect(QRectF(x, y, w, h))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ink)
        for eid in list(self.design.elements)[:2000]:
            bx, by, bw, bh = mm.device_box(G.caja(self.design.elements[eid]))
            p.drawRect(QRectF(bx, by, max(1.0, bw), max(1.0, bh)))
        p.setPen(QPen(accent, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        vx, vy, vw, vh = mm.view_rect()
        p.drawRect(QRectF(vx, vy, vw, vh))
