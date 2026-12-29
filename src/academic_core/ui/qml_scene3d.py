# SPDX-License-Identifier: MIT
"""UI-23: 3D acelerado por hardware en QML (``qml/AcScene3D.qml``) con ``QtQuick3D`` (``View3D`` + ``QQuick3DGeometry``).

Mantiene además ``PlotView3D`` como modelo de marco/leyenda/accesibilidad y proyección de respaldo para pruebas.
"""

from __future__ import annotations

import math
import os
import struct

from PySide6.QtCore import Property, QByteArray, QObject, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QVector3D
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick3D import QQuick3DGeometry

from .lab_view import PlotView3D

_SCALE = 110.0


def _bounds(curvas, mallas) -> tuple[tuple[float, float, float], float]:
    """Centro y semiamplitud máxima de todos los puntos finitos para normalizar al cubo [-110, 110]³."""
    xs: list[float] = []
    ys: list[float] = []
    zs: list[float] = []
    for _n, cx, cy, cz in curvas:
        for x, y, z in zip(cx, cy, cz):
            if math.isfinite(x) and math.isfinite(y) and math.isfinite(z):
                xs.append(float(x))
                ys.append(float(y))
                zs.append(float(z))
    for _n, _nu, _nv, pts in mallas:
        for x, y, z in pts:
            if math.isfinite(x) and math.isfinite(y) and math.isfinite(z):
                xs.append(float(x))
                ys.append(float(y))
                zs.append(float(z))
    if not xs:
        return (0.0, 0.0, 0.0), 1.0
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    cz = 0.5 * (min(zs) + max(zs))
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-9)
    return (cx, cy, cz), 0.5 * span


def _norm(p: tuple[float, float, float], center: tuple[float, float, float], half: float) -> tuple[float, float, float]:
    return (
        (p[0] - center[0]) / half * _SCALE,
        (p[2] - center[2]) / half * _SCALE,  # z matemático -> Y arriba en QtQuick3D
        -(p[1] - center[1]) / half * _SCALE,  # y matemático -> -Z profundidad en QtQuick3D
    )


def _triangle_normal(a: tuple[float, float, float], b: tuple[float, float, float], c: tuple[float, float, float]) -> tuple[float, float, float]:
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / mag, ny / mag, nz / mag) if mag > 1e-12 else (0.0, 1.0, 0.0)


class Mesh3DGeometry(QQuick3DGeometry):
    """Geometría GPU de triángulos (posición + normal + color RGBA) para mallas 3D en ``QtQuick3D``."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._empty = True

    def rebuild(self, mallas, colors: list[str], center: tuple[float, float, float], half: float) -> bool:
        self.clear()
        buf = bytearray()
        pack = struct.Struct("<10f").pack
        for idx, (_name, nu, nv, pts) in enumerate(mallas):
            if nu < 2 or nv < 2 or len(pts) < nu * nv:
                continue
            col = QColor(colors[idx % len(colors)]) if colors else QColor.fromRgbF(0.23, 0.51, 0.96)
            r, g, b, a = col.redF(), col.greenF(), col.blueF(), 0.92
            for i in range(nu - 1):
                for j in range(nv - 1):
                    p00 = pts[i * nv + j]
                    p10 = pts[(i + 1) * nv + j]
                    p11 = pts[(i + 1) * nv + (j + 1)]
                    p01 = pts[i * nv + (j + 1)]
                    if not all(math.isfinite(c) for p in (p00, p10, p11, p01) for c in p):
                        continue
                    v00 = _norm(p00, center, half)
                    v10 = _norm(p10, center, half)
                    v11 = _norm(p11, center, half)
                    v01 = _norm(p01, center, half)
                    for ta, tb, tc in ((v00, v10, v11), (v00, v11, v01)):
                        nx, ny, nz = _triangle_normal(ta, tb, tc)
                        buf += pack(ta[0], ta[1], ta[2], nx, ny, nz, r, g, b, a)
                        buf += pack(tb[0], tb[1], tb[2], nx, ny, nz, r, g, b, a)
                        buf += pack(tc[0], tc[1], tc[2], nx, ny, nz, r, g, b, a)
        self._empty = len(buf) == 0
        if not self._empty:
            self.setVertexData(QByteArray(bytes(buf)))
            self.setStride(40)  # 10 floats * 4 bytes
            self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
            self.addAttribute(QQuick3DGeometry.Attribute.Semantic.PositionSemantic, 0, QQuick3DGeometry.Attribute.ComponentType.F32Type)
            self.addAttribute(QQuick3DGeometry.Attribute.Semantic.NormalSemantic, 12, QQuick3DGeometry.Attribute.ComponentType.F32Type)
            self.addAttribute(QQuick3DGeometry.Attribute.Semantic.ColorSemantic, 24, QQuick3DGeometry.Attribute.ComponentType.F32Type)
            self.setBounds(QVector3D(-_SCALE, -_SCALE, -_SCALE), QVector3D(_SCALE, _SCALE, _SCALE))
        self.update()
        return not self._empty


class Curve3DGeometry(QQuick3DGeometry):
    """Geometría GPU de líneas (posición + color RGBA) para curvas 3D y ejes en ``QtQuick3D``."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._empty = True

    def rebuild(self, curvas, colors: list[str], center: tuple[float, float, float], half: float, with_axes: bool) -> bool:
        self.clear()
        buf = bytearray()
        pack = struct.Struct("<7f").pack
        for idx, (_name, xs, ys, zs) in enumerate(curvas):
            col = QColor(colors[idx % len(colors)]) if colors else QColor.fromRgbF(0.15, 0.39, 0.92)
            r, g, b, a = col.redF(), col.greenF(), col.blueF(), 1.0
            pts = [(float(x), float(y), float(z)) for x, y, z in zip(xs, ys, zs)]
            for p0, p1 in zip(pts, pts[1:]):
                if not all(math.isfinite(c) for p in (p0, p1) for c in p):
                    continue
                v0 = _norm(p0, center, half)
                v1 = _norm(p1, center, half)
                buf += pack(v0[0], v0[1], v0[2], r, g, b, a)
                buf += pack(v1[0], v1[1], v1[2], r, g, b, a)
        if with_axes:
            # Ejes coordenados 3D (X rojo, Y verde, Z azul) en el espacio normalizado
            axis_len = _SCALE * 1.12
            for end, (r, g, b) in (
                ((axis_len, 0.0, 0.0), (0.85, 0.25, 0.25)),
                ((0.0, 0.0, -axis_len), (0.20, 0.70, 0.35)),
                ((0.0, axis_len, 0.0), (0.25, 0.45, 0.90)),
            ):
                buf += pack(0.0, 0.0, 0.0, r, g, b, 0.85)
                buf += pack(end[0], end[1], end[2], r, g, b, 0.85)
        self._empty = len(buf) == 0
        if not self._empty:
            self.setVertexData(QByteArray(bytes(buf)))
            self.setStride(28)  # 7 floats * 4 bytes
            self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Lines)
            self.addAttribute(QQuick3DGeometry.Attribute.Semantic.PositionSemantic, 0, QQuick3DGeometry.Attribute.ComponentType.F32Type)
            self.addAttribute(QQuick3DGeometry.Attribute.Semantic.ColorSemantic, 12, QQuick3DGeometry.Attribute.ComponentType.F32Type)
            self.setBounds(QVector3D(-_SCALE * 1.2, -_SCALE * 1.2, -_SCALE * 1.2), QVector3D(_SCALE * 1.2, _SCALE * 1.2, _SCALE * 1.2))
        self.update()
        return not self._empty


class Scene3DModel(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.view = PlotView3D()  # estado de cámara, accesibilidad y proyección de respaldo
        self._figure = None
        self._size = (0.0, 0.0)
        self._mesh_geo = Mesh3DGeometry()
        self._curve_geo = Curve3DGeometry()
        self._has_mesh = False
        self._has_curves = False

    def _rebuild_gpu(self) -> None:
        curvas, mallas = self.view.curvas, self.view.mallas
        if not curvas and not mallas:
            self._has_mesh = self._mesh_geo.rebuild([], [], (0.0, 0.0, 0.0), 1.0)
            self._has_curves = self._curve_geo.rebuild([], [], (0.0, 0.0, 0.0), 1.0, False)
            return
        legend = self.view.leyenda()
        curve_colors = [c for _n, c in legend[: len(curvas)]]
        mesh_colors = [c for _n, c in legend[len(curvas) :]]
        center, half = _bounds(curvas, mallas)
        self._has_mesh = self._mesh_geo.rebuild(mallas, mesh_colors, center, half)
        self._has_curves = self._curve_geo.rebuild(curvas, curve_colors, center, half, True)

    def _get_figure(self):
        return self._figure

    def _set_figure(self, figure) -> None:
        """``(curvas, mallas)``, como ``PlotView3D.set_datos``."""
        self._figure = figure
        self.view.set_datos(*(figure or ([], [])))
        self._rebuild_gpu()
        self.changed.emit()

    figure = Property("QVariant", _get_figure, _set_figure, notify=changed)

    @Property(QObject, constant=True)
    def meshGeometry(self):  # noqa: N802
        return self._mesh_geo

    @Property(QObject, constant=True)
    def curveGeometry(self):  # noqa: N802
        return self._curve_geo

    @Property(bool, notify=changed)
    def hasMesh(self) -> bool:  # noqa: N802
        return self._has_mesh

    @Property(bool, notify=changed)
    def hasCurves(self) -> bool:  # noqa: N802
        return self._has_curves

    @Property(bool, constant=True)
    def softwareFallback(self) -> bool:  # noqa: N802
        """Usa respaldo Canvas 2D solo en plataformas sin GPU (offscreen/minimal/software); en escritorio usa QtQuick3D GPU."""
        return (
            QGuiApplication.platformName() in ("offscreen", "minimal")
            or os.environ.get("QT_QUICK_BACKEND", "").lower() == "software"
        )

    @Property(bool, notify=changed)
    def empty(self) -> bool:
        return not (self._has_mesh or self._has_curves)

    @Property(float, notify=changed)
    def yawDeg(self) -> float:  # noqa: N802
        return math.degrees(self.view.yaw)

    @Property(float, notify=changed)
    def pitchDeg(self) -> float:  # noqa: N802
        return math.degrees(self.view.pitch)

    @Property(float, notify=changed)
    def cameraZ(self) -> float:  # noqa: N802
        return 420.0 / max(0.25, self.view.zoom)

    @Property("QVariant", notify=changed)
    def legend(self) -> list[dict]:
        if self.empty:
            return []
        return [{"name": n, "color": c} for n, c in self.view.leyenda()]

    @Property(str, notify=changed)
    def summary(self) -> str:
        return self.view.accessibleDescription()

    @Property("QVariant", notify=changed)
    def scene(self) -> dict:
        faces, curves, axes = self.view.geometria(*self._size)
        return {
            "empty": not axes,
            "faces": [{"color": c, "points": [list(p) for p in pts]} for c, pts in faces],
            "curves": [{"color": c, "lines": [[list(p) for p in t] for t in lines]}
                       for c, lines in curves],
            "axes": [list(a) for a in axes],
            "legend": [{"name": n, "color": c} for n, c in self.view.leyenda()] if axes else [],
        }

    @Slot(float, float)
    def resize(self, width: float, height: float) -> None:
        self._size = (width, height)
        self.changed.emit()

    @Slot(float, float)
    def rotate(self, dx: float, dy: float) -> None:
        """Arrastre en píxeles, con los mismos factores que el widget."""
        self.view.yaw += dx / 120.0
        self.view.pitch = max(-1.45, min(1.45, self.view.pitch + dy / 120.0))
        self.changed.emit()

    @Slot(float)
    def zoomBy(self, steps: float) -> None:  # noqa: N802
        self.view.zoom = max(0.4, min(4.0, self.view.zoom * (1.12 if steps > 0 else 1 / 1.12)))
        self.changed.emit()

    @Slot()
    def resetView(self) -> None:  # noqa: N802
        self.view.yaw, self.view.pitch, self.view.zoom = -0.6, 0.5, 1.0
        self.changed.emit()


def register() -> None:
    qmlRegisterType(Scene3DModel, "AcademicCore", 1, 0, "Scene3DModel")
    qmlRegisterType(Mesh3DGeometry, "AcademicCore", 1, 0, "Mesh3DGeometry")
    qmlRegisterType(Curve3DGeometry, "AcademicCore", 1, 0, "Curve3DGeometry")


register()
