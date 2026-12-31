# SPDX-License-Identifier: MIT
"""CI-16 A12 (§17.7): al 200 % los diagramas se redibujan, no se pixelan.

Qt escala la interfaz con el escalado de pantalla del sistema: los tamaños de la hoja de estilo
son píxeles lógicos. Lo que puede pixelarse es lo que se pinta en un mapa de bits a 1× y se
amplía. La prueba pinta los mismos widgets en **dos procesos**, uno con `QT_SCALE_FACTOR=1` y
otro con `QT_SCALE_FACTOR=2` (Qt `offscreen`), y compara:

- la imagen al 200 % mide el doble en píxeles físicos y su `devicePixelRatio` es 2;
- **no es** la imagen a 1× ampliada (vecino más cercano): eso es lo que se vería pixelado, y
  una buena parte de los píxeles difiere de ella;
- **es** el mismo dibujo: reducida a la mitad (promediando), se parece a la de 1×;
- el texto mide el doble de alto en píxeles físicos.

Widgets: el lienzo del esquema (con un divisor), la gráfica común (`PlotWidget`), la carta de
Smith y una etiqueta de texto; y los iconos (`icon_pixmap`), que se pintan a 2× físico.

Qué **no** demuestra:
- escalas intermedias (125 %, 150 %, 175 %) ni mayores del 200 % (los iconos se verían borrosos por
  encima de 2×);
- que la página entera quepa o no se recorte al 200 %: solo se mira cómo se pinta cada widget;
- una pantalla real: `QT_SCALE_FACTOR` en `offscreen` reproduce el `devicePixelRatio`, no un monitor.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_PINTA = textwrap.dedent('''
    import json, os, sys
    from decimal import Decimal as D
    from pathlib import Path
    from PySide6.QtWidgets import QApplication, QLabel
    app = QApplication([])
    import academic_core.ui.theme as T
    T.ORG = "AcademicCore-prueba-escalado"     # ajustes propios: otra prueba puede estar cambiando los reales
    from academic_core.ui.theme import apply_theme
    apply_theme(app, "light", "normal", "normal")
    sal = Path(sys.argv[1]); sal.mkdir(parents=True, exist_ok=True)
    info = {}

    def guarda(nombre, w, ancho=420, alto=300):
        w.resize(ancho, alto)
        w.show()
        app.processEvents()
        pm = w.grab()
        pm.save(str(sal / f"{nombre}.png"))
        info[nombre] = {"dpr": pm.devicePixelRatio(), "w": pm.width(), "h": pm.height()}

    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    from academic_core.ui.schematic import SchematicView
    c = Circuit("d")
    c.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}, {}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "0"}, {}, {}))
    v = SchematicView(); v.resize(420, 300); v.show(); v.set_circuit(c, fit=True)
    guarda("esquema", v)

    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    g = PlotWidget()
    g.fijar(Ejes(), (Curva("V(out)", tuple((D(k) / 10, D(k * k) / 100) for k in range(40))),))
    guarda("grafica", g)

    from academic_core.ui.smith import SmithPlot
    guarda("smith", SmithPlot(), 320, 320)

    e = QLabel("Resistencia R2, 4,7 kΩ"); e.setStyleSheet("font-size: 14px; color: black; background: white")
    guarda("texto", e, 220, 40)

    from academic_core.ui.icons import icon_pixmap
    pm = icon_pixmap("copy", "#000000", 16)
    info["icono"] = {"dpr": pm.devicePixelRatio(), "w": pm.width(), "h": pm.height()}
    (sal / "info.json").write_text(json.dumps(info))
''')


def _pinta(tmp: Path, escala: int) -> tuple[Path, dict]:
    sal = tmp / f"x{escala}"
    script = tmp / "pinta.py"
    script.write_text(_PINTA, encoding="utf-8")
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(escala),
               QT_ENABLE_HIGHDPI_SCALING="1")
    r = subprocess.run([sys.executable, str(script), str(sal)], env=env, capture_output=True, check=False,
                       text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    return sal, json.loads((sal / "info.json").read_text())


@pytest.fixture(scope="module")
def imagenes(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("escala")
    return _pinta(tmp, 1), _pinta(tmp, 2)


def _img(ruta):
    from PySide6.QtGui import QImage
    im = QImage(str(ruta))
    assert not im.isNull()
    return im.convertToFormat(QImage.Format.Format_RGB32)


def _gris(im, x, y):
    c = im.pixel(x, y)
    return ((c >> 16 & 255) + (c >> 8 & 255) + (c & 255)) / 3


def _compara(a1, a2):
    """(fracción de píxeles de 2× que difieren de la ampliación de 1×,
        diferencia media de la reducción de 2× frente a 1×, en niveles de gris)."""
    w, h = a1.width(), a1.height()
    distintos = total = 0
    for y in range(0, 2 * h, 2):
        for x in range(0, 2 * w, 2):
            base = _gris(a1, x // 2, y // 2)
            for dx in (0, 1):
                for dy in (0, 1):
                    total += 1
                    distintos += abs(_gris(a2, x + dx, y + dy) - base) > 24
    dif = 0.0
    for y in range(h):
        for x in range(w):
            media = sum(_gris(a2, 2 * x + dx, 2 * y + dy) for dx in (0, 1) for dy in (0, 1)) / 4
            dif += abs(media - _gris(a1, x, y))
    return distintos / total, dif / (w * h)


def _tinta(im):
    """Fracción de píxeles no blancos (que se ha dibujado algo)."""
    n = sum(_gris(im, x, y) < 200 for y in range(0, im.height(), 2) for x in range(0, im.width(), 2))
    return n / ((im.height() // 2 + 1) * (im.width() // 2 + 1))


@pytest.mark.parametrize("nombre", ["esquema", "grafica", "smith"])
def test_al_200_se_redibuja(imagenes, nombre):
    (d1, i1), (d2, i2) = imagenes
    assert i1[nombre]["dpr"] == 1 and i2[nombre]["dpr"] == 2
    assert (i2[nombre]["w"], i2[nombre]["h"]) == (2 * i1[nombre]["w"], 2 * i1[nombre]["h"])
    a1, a2 = _img(d1 / f"{nombre}.png"), _img(d2 / f"{nombre}.png")
    tinta = _tinta(a1)
    assert tinta > 0.003, "no se ha dibujado nada: la prueba no miraría nada"
    distintos, dif = _compara(a1, a2)
    # relativo a lo dibujado: medido 0,4 (esquema), 0,9 (gráfica) y 1,0 (Smith); pixelada, 0
    assert distintos / tinta > 0.1, f"{nombre}: al 200 % es la imagen a 1× ampliada (pixelada)"
    assert dif < 12, f"{nombre}: reducida a la mitad no se parece a la de 1× ({dif:.1f})"


def test_el_texto_mide_el_doble(imagenes):
    (d1, _i1), (d2, _i2) = imagenes

    def alto(im):
        filas = [y for y in range(im.height()) if any(_gris(im, x, y) < 128 for x in range(im.width()))]
        return filas[-1] - filas[0] + 1
    h1, h2 = alto(_img(d1 / "texto.png")), alto(_img(d2 / "texto.png"))
    assert 1.7 <= h2 / h1 <= 2.35, (h1, h2)


def test_los_iconos_se_pintan_a_2x_fisico(imagenes):
    (_d1, i1), (_d2, i2) = imagenes
    for info in (i1["icono"], i2["icono"]):
        assert info["dpr"] == 2 and (info["w"], info["h"]) == (32, 32)


def test_la_comparacion_detecta_una_imagen_pixelada(imagenes, tmp_path):
    """Contraejemplo: la ampliación «vecino más cercano» de 1× no pasa la prueba."""
    from PySide6.QtCore import Qt
    (d1, _i1), _ = imagenes
    a1 = _img(d1 / "esquema.png")
    ampliada = a1.scaled(2 * a1.width(), 2 * a1.height(), Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.FastTransformation)
    distintos, dif = _compara(a1, ampliada)
    assert distintos == 0 and dif < 1


#: los pintores de Circuitos (inventario de A8) y cuántos mapas de bits crean; solo el lienzo del
#: esquema los usa (sprites y caché, con el `devicePixelRatio` real: lo cubre la prueba del 200 %)
MAPAS_DE_BITS = {"schematic": 4, "bloques": 0, "plot": 0, "smith": 0, "lab_view": 0, "control": 0,
                 "waveform": 0, "digital_editor": 0, "digital_pintura": 0}


def _cuenta_mapas(fuente: str) -> tuple[int, int]:
    import re
    return (len(re.findall(r"\bQ(?:Pixmap|Image)\(", fuente)), fuente.count("devicePixelRatio"))


@pytest.mark.parametrize("modulo", sorted(MAPAS_DE_BITS))
def test_los_pintores_no_pintan_en_mapas_de_bits_a_1x(modulo):
    """Un pintor que pinta directamente sobre el widget se escala como vector. Uno que pinta en
    un mapa de bits tiene que crearlo a la escala de la pantalla: si aparece uno nuevo, esta
    prueba falla hasta que se revise y se cuente."""
    from academic_core import ui
    fuente = (Path(ui.__file__).parent / f"{modulo}.py").read_text(encoding="utf-8")
    mapas, dpr = _cuenta_mapas(fuente)
    assert mapas == MAPAS_DE_BITS[modulo], f"{modulo}: {mapas} QPixmap/QImage; revisa la escala"
    if mapas:
        assert dpr >= mapas, f"{modulo}: mapas de bits sin devicePixelRatio"


def test_el_recuento_de_mapas_no_es_ciego():
    assert _cuenta_mapas("pm = QPixmap(10, 10)\nim = QImage(4, 4, f)\n") == (2, 0)
    assert _cuenta_mapas("x = QPixmapCache()\n") == (0, 0)
