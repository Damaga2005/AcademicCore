"""Globo 3D texturizado con landmask real (Natural Earth 110 m).

Capa 264: la textura es un raster equirectangular 1440x720 derivado de
los contornos reales de Natural Earth 110 m (dominio p\u00fablico;
fuente y hashes en `data/earth_landmask_PROVENANCE.txt`); no hay
ning\u00fan dato inventado. Si Qt3D no est\u00e1 disponible, el widget degrada
a una etiqueta informativa (la vista 2D sigue siendo la principal).
"""

from __future__ import annotations

from academic_core.ui import theme
import math
import struct
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QUrl
from PySide6.QtGui import QImage, QVector3D
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

_TEXTURE_PATH = Path(__file__).parent / "data" / "earth_landmask_1440x720.png"


@lru_cache(maxsize=1)
def _load_landmask() -> QImage:
    return QImage(str(_TEXTURE_PATH))


def is_land(lon_deg: float, lat_deg: float) -> bool:
    """True si el p\u00edxel del landmask en (lon, lat) es tierra."""
    img = _load_landmask()
    col = int((lon_deg + 180.0) / 360.0 * img.width()) % img.width()
    row = int((90.0 - lat_deg) / 180.0 * img.height())
    row = max(0, min(img.height() - 1, row))
    return img.pixelColor(col, row).red() > 128


def _float_buffer(C3, parent, vals):
    buf = C3.QBuffer(parent)
    buf.setData(QByteArray(struct.pack("<%df" % len(vals), *vals)))
    return buf


def _sphere_geometry(C3, R3, seg_lon=96, seg_lat=48):
    """Esfera propia en marco ECI (x: lon 0, y: lon 90E, z: polo N)
    con UV equirectangulares u=(lon+180)/360, v=(lat+90)/180,
    coherente por construcci\u00f3n con `is_land`."""
    cols, rows = seg_lon + 1, seg_lat + 1
    pos, nor, uv, idx = [], [], [], []
    for i in range(rows):
        lat = -90.0 + 180.0 * i / seg_lat
        la = math.radians(lat)
        for j in range(cols):
            lon = -180.0 + 360.0 * j / seg_lon
            lo = math.radians(lon)
            x = math.cos(la) * math.cos(lo)
            y = math.cos(la) * math.sin(lo)
            z = math.sin(la)
            pos += [x, y, z]
            nor += [x, y, z]
            uv += [j / seg_lon, (lat + 90.0) / 180.0]
    for i in range(rows - 1):
        for j in range(cols - 1):
            a = i * cols + j
            b = a + 1
            c = a + cols
            d = c + 1
            idx += [a, c, b, b, c, d]
    g = C3.QGeometry()
    for vals, name, comp in (
            (pos, "vertexPosition", 3), (nor, "vertexNormal", 3),
            (uv, "vertexTextureCoordinate", 2)):
        g.addAttribute(C3.QAttribute(_float_buffer(C3, g, vals), name,
                                     C3.QAttribute.Float, comp, 0, 0, g))
    ib = C3.QBuffer(g)
    ib.setData(QByteArray(struct.pack("<%dI" % len(idx), *idx)))
    ia = C3.QAttribute(ib, C3.QAttribute.UnsignedInt, 1, 0, 0, g)
    ia.setAttributeType(C3.QAttribute.IndexAttribute)
    g.addAttribute(ia)
    return g


def _track_geometry(C3, R3, points):
    """Geometr\u00eda de l\u00edneas (pares consecutivos) para la traza."""
    pos, nor = [], []
    for a, b in zip(points, points[1:]):
        for p in (a, b):
            pos += list(p)
            n = math.sqrt(sum(v * v for v in p)) or 1.0
            nor += [v / n for v in p]
    g = C3.QGeometry()
    for vals, name in ((pos, "vertexPosition"), (nor, "vertexNormal")):
        g.addAttribute(C3.QAttribute(_float_buffer(C3, g, vals), name,
                                     C3.QAttribute.Float, 3, 0, 0, g))
    return g

class Globe3DWidget(QWidget):
    """Esfera Qt3D con la textura landmask y c\u00e1mara orbital."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._available = False
        self._track_entity = None
        self.track_points = []
        self._root = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        try:
            from PySide6.Qt3DCore import Qt3DCore as C3
            from PySide6.Qt3DExtras import Qt3DExtras as E3
            from PySide6.Qt3DRender import Qt3DRender as R3

            view = E3.Qt3DWindow()
            root = C3.QEntity()
            self._root = root
            view.setRootEntity(root)
            sphere = C3.QEntity(root)
            renderer = R3.QGeometryRenderer()
            renderer.setGeometry(_sphere_geometry(C3, R3))
            tex = R3.QTexture2D()
            img = R3.QTextureImage()
            img.setSource(QUrl.fromLocalFile(str(_TEXTURE_PATH)))
            tex.addTextureImage(img)
            mat = E3.QTextureMaterial()
            mat.setTexture(tex)
            sphere.addComponent(renderer)
            sphere.addComponent(mat)
            cam = view.camera()
            cam.lens().setPerspectiveProjection(45, 16 / 9, 0.1, 1000)
            cam.setPosition(QVector3D(0, 0, 3))
            cam.setViewCenter(QVector3D(0, 0, 0))
            ctrl = E3.QOrbitCameraController(root)
            ctrl.setCamera(cam)
            light = C3.QEntity(root)
            dl = R3.QDirectionalLight(light)
            dl.setWorldDirection(QVector3D(-1, -1, -1))
            light.addComponent(dl)
            container = QWidget.createWindowContainer(view, self)
            layout.addWidget(container)
            self._view = view
            self._available = True
        except Exception:
            layout.addWidget(QLabel(
                "Vista 3D no disponible en este entorno (se usa el globo 2D)"))
    def set_track(self, points_units, radii_m):
        """Dibuja la traza como l\u00edneas 3D (segmentos entre muestras)
        a radio (r/R\u00b71,02) sobre la esfera. Sin Qt3D o con <2
        puntos, limpia la traza."""
        self.track_points = [tuple(float(v) for v in p) for p in points_units]
        radii = [float(r) for r in radii_m] if radii_m else []
        if not self._available or self._root is None or len(self.track_points) < 2:
            return
        from PySide6.Qt3DCore import Qt3DCore as C3
        from PySide6.Qt3DExtras import Qt3DExtras as E3
        from PySide6.Qt3DRender import Qt3DRender as R3
        from PySide6.QtGui import QColor

        pts = []
        for i, u in enumerate(self.track_points):
            r = radii[i] if i < len(radii) else 6371000.0
            s = (r / 6371000.0) * 1.02
            pts.append(tuple(v * s for v in u))
        if self._track_entity is not None:
            self._track_entity.setEnabled(False)
            self._track_entity.deleteLater()
        ent = C3.QEntity(self._root)
        rend = R3.QGeometryRenderer()
        rend.setPrimitiveType(R3.QGeometryRenderer.Lines)
        rend.setGeometry(_track_geometry(C3, R3, pts))
        from academic_core.ui.theme import current_tokens

        mat = E3.QPhongMaterial()
        accent = QColor(current_tokens().accent)
        mat.setAmbient(accent)
        mat.setDiffuse(accent)
        ent.addComponent(rend)
        ent.addComponent(mat)
        self._track_entity = ent

    def set_track_from_result(self, result):
        """Misma lectura que el globo 2D: `result.position_m`."""
        try:
            positions = [tuple(float(v) for v in p) for p in result.position_m]
        except Exception:
            return
        pts, radii = [], []
        for pos in positions:
            norm = math.sqrt(sum(v * v for v in pos))
            if norm > 0:
                pts.append(tuple(v / norm for v in pos))
                radii.append(norm)
        if pts:
            self.set_track(pts, radii)


