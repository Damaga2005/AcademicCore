"""Globo 3D texturizado con landmask real (Natural Earth 110 m).

Capa 264: la textura es un raster equirectangular 1440x720 derivado de
los contornos reales de Natural Earth 110 m (dominio p\u00fablico;
fuente y hashes en `data/earth_landmask_PROVENANCE.txt`); no hay
ning\u00fan dato inventado. Si Qt3D no est\u00e1 disponible, el widget degrada
a una etiqueta informativa (la vista 2D sigue siendo la principal).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QUrl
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


class Globe3DWidget(QWidget):
    """Esfera Qt3D con la textura landmask y c\u00e1mara orbital."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._available = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        try:
            from PySide6.Qt3DCore import Qt3DCore as C3
            from PySide6.Qt3DExtras import Qt3DExtras as E3
            from PySide6.Qt3DRender import Qt3DRender as R3

            view = E3.Qt3DWindow()
            root = C3.QEntity()
            view.setRootEntity(root)
            sphere = C3.QEntity(root)
            mesh = E3.QSphereMesh()
            mesh.setRadius(1.0)
            mesh.setRings(48)
            mesh.setSlices(96)
            tex = R3.QTexture2D()
            img = R3.QTextureImage()
            img.setSource(QUrl.fromLocalFile(str(_TEXTURE_PATH)))
            tex.addTextureImage(img)
            mat = E3.QTextureMaterial()
            mat.setTexture(tex)
            sphere.addComponent(mesh)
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

