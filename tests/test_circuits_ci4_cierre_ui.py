# SPDX-License-Identifier: MIT
"""CI-4 cierre: teclado de §7.11/§17.6, ayudas de §7.2 y salidas nuevas.

* Teclado: `F` refleja, `V` muestra/oculta valores, flechas mueven la
  selección (un paso de deshacer), `Intro` edita, `Ctrl+0/+/-` zoom, `/`
  abre la paleta de órdenes, `Ctrl+F` busca, `F5` calcula.
* Ayudas: `editor_ayudas.orden_paleta`, `sugerencias`, `busca`, `arbol`.
* Salidas: árbol y LaTeX `circuitikz` en «Salidas…», esquema a SVG/PNG.

La UI se prueba con `pytest-qt` sin pantalla (offscreen), no con una persona.
La compilación del LaTeX se comprueba con `pdflatex` cuando está instalado.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import editor_ayudas as EA
from academic_core.domain.circuits.units import parse_quantity as q


def _div():
    c = Circuit("div")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("4700 ohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _panel(qtbot, core, circuit=None):
    from academic_core.ui.circuits import EngineeringPanel
    if core.engineering.repo.get_project("P") is None:
        core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", circuit or _div())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


# ------------------------------------------------------------- dominio ----

@pytest.mark.parametrize("texto, orden", [
    ("r", ("colocar", "R")), ("a", ("colocar", "O")), ("gnd", ("herramienta", "ground")),
    ("Resistencia", ("colocar", "R")), ("conden", ("colocar", "C")),
    ("net", ("etiqueta", "")), ("", None), ("zzz", None),
])
def test_orden_paleta(texto, orden):
    assert EA.orden_paleta(texto) == orden


def test_paleta_port_dice_por_que_no():
    accion, motivo = EA.orden_paleta("port")
    assert accion == "no_disponible" and "Thévenin" in motivo


def test_sugerencias_autocompletan():
    assert EA.sugerencias("co")[:1] == ["condensador"]
    assert "transistor bipolar" in EA.sugerencias("tra")


def test_busca_por_valor_compara_la_magnitud():
    c = _div()
    assert [(h.ref, h.por) for h in EA.busca(c, "4k7")] == [("R1", "valor")]
    assert [(h.ref, h.por) for h in EA.busca(c, "4.7 kohm")] == [("R1", "valor")]
    assert {h.ref for h in EA.busca(c, "out")} == {"R1", "R2"}
    assert [h.ref for h in EA.busca(c, "V1")] == ["V1"]
    assert EA.busca(c, "") == [] and EA.busca(c, "inexistente") == []


def test_arbol_baja_por_los_bloques_y_corta_ciclos():
    from academic_core.domain.circuits.circuits.bloques import SubSheet
    interior = Circuit("A")
    interior.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    interior.add(Component("X1", "X", None, {"a": "a"},
                           {"sheet": "A", "pins": [["a", "l"]]}))
    top = _div()
    top.add(Component("X1", "X", None, {"a": "out"}, {"sheet": "A", "pins": [["a", "l"]]}))
    lineas = EA.arbol(top, {"A": SubSheet("A", (("a", "l"),), interior)})
    texto = "\n".join(lineas)
    assert "X1 → bloque «A»" in texto and "R1 1 kΩ (a – 0)" in texto
    assert "ciclo: A → A" in texto
    sin = "\n".join(EA.arbol(top, {}))
    assert "no está en la biblioteca" in sin


# ------------------------------------------------------------- teclado ----

def _canvas(qtbot, core):
    panel = _panel(qtbot, core)
    canvas = panel.schematic.canvas
    canvas.setFocus()
    return panel, canvas


def test_f_refleja_y_v_oculta_los_valores(qtbot, core):
    _, canvas = _canvas(qtbot, core)
    canvas.selected = "R1"
    with qtbot.waitSignal(canvas.arrange_requested) as sig:
        qtbot.keyClick(canvas, Qt.Key.Key_F)
    assert sig.args == ["mirror:h"]
    antes = canvas.layers["valores"]
    qtbot.keyClick(canvas, Qt.Key.Key_V)
    assert canvas.layers["valores"] is (not antes)


def test_flechas_mueven_la_seleccion_en_un_paso_de_deshacer(qtbot, core):
    panel, canvas = _canvas(qtbot, core)
    canvas.selected = "R1"
    qtbot.keyClick(canvas, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    r1 = next(c for c in panel._view_circuit().components if c.ref == "R1")
    assert r1.metadata["x"] == 15
    panel._undo()
    r1 = next(c for c in panel._view_circuit().components if c.ref == "R1")
    assert r1.metadata["x"] == 10


def test_intro_edita_y_barra_abre_la_paleta(qtbot, core):
    _, canvas = _canvas(qtbot, core)
    canvas.selected = "R2"
    editados, paletas = [], []
    canvas.edit_requested.disconnect()              # sin abrir los diálogos de verdad
    canvas.palette_requested.disconnect()
    canvas.edit_requested.connect(editados.append)
    canvas.palette_requested.connect(lambda: paletas.append(1))
    qtbot.keyClick(canvas, Qt.Key.Key_Return)
    qtbot.keyClick(canvas, Qt.Key.Key_Slash)
    assert editados == ["R2"] and paletas == [1]


def test_ctrl_mas_menos_y_cero(qtbot, core):
    _, canvas = _canvas(qtbot, core)
    z0 = canvas.viewport.zoom
    qtbot.keyClick(canvas, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
    z1 = canvas.viewport.zoom
    assert z1 < z0
    qtbot.keyClick(canvas, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
    assert canvas.viewport.zoom > z1
    qtbot.keyClick(canvas, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)
    assert canvas._auto_fit is True


def test_la_paleta_elige_la_herramienta(qtbot, core, monkeypatch):
    panel, canvas = _canvas(qtbot, core)
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getItem",
                        lambda *a, **k: ("condensador", True))
    panel._paleta_ordenes()
    assert canvas.tool == "C"
    monkeypatch.setattr("PySide6.QtWidgets.QInputDialog.getItem",
                        lambda *a, **k: ("gnd", True))
    panel._paleta_ordenes()
    assert canvas.tool == "ground"


def test_buscar_selecciona_las_coincidencias(qtbot, core, monkeypatch):
    panel, canvas = _canvas(qtbot, core)
    monkeypatch.setattr("academic_core.ui.circuits.prompt_form",
                        lambda *a, **k: {"texto": "out"})
    panel._buscar_en_esquema()
    assert canvas.selected_refs == ("R1", "R2")


def test_f5_pulsa_calcular(qtbot, core, monkeypatch):
    panel, _ = _canvas(qtbot, core)
    pulsado = []
    monkeypatch.setattr(panel.btn_calc, "click", lambda: pulsado.append(1))
    panel._f5()
    assert pulsado == [1] or not panel.btn_calc.isEnabled()


# ------------------------------------------------------------- salidas ----

def test_salidas_traen_arbol_y_circuitikz(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core)
    abierto = {}

    class _Falso:
        def __init__(self, _parent, textos, **_k):
            abierto.update(textos)

        def exec(self):
            return 0

    monkeypatch.setattr("academic_core.ui.circuits.OutputsDialog", _Falso)
    panel._outputs()
    assert "R1 4700 Ω (in – out)" in abierto["arbol"]
    assert r"\begin{circuitikz}[european" in abierto["circuitikz"]
    assert r"to[R, l={R1}, a={4.7 k$\Omega$}]" in abierto["circuitikz"]


def test_exportar_esquema_a_svg_y_png(qtbot, core, tmp_path):
    panel = _panel(qtbot, core)
    canvas = panel.schematic.canvas
    svg, png = tmp_path / "e.svg", tmp_path / "e.png"
    canvas.exporta_imagen(str(svg))
    canvas.exporta_imagen(str(png))
    raiz = ET.parse(svg).getroot()
    assert raiz.tag.endswith("svg") and len(list(raiz.iter())) > 10
    assert png.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.raises(ValueError, match="formato"):
        canvas.exporta_imagen(str(tmp_path / "e.bmp"))


@pytest.mark.skipif(shutil.which("pdflatex") is None, reason="pdflatex no está instalado")
@pytest.mark.parametrize("estilo", ["iec", "ansi"])
def test_el_latex_compila(tmp_path, estilo):
    from academic_core.application.circuitikz import circuitikz
    from academic_core.domain.circuits.circuits.spice import parse_spice
    c, _ = parse_spice("t\nV1 vcc 0 DC 12\nR1 vcc b 47k\nR2 b 0 10k\nRC vcc c 2.2k\n"
                       "Q1 c b e QN\nRE e 0 1k\nC1 e 0 10u\nE1 x 0 c 0 2\nRL x 0 1k\n"
                       "M1 c b e e NM\nJ1 c b e JN\nD1 b 0 DM\nI1 vcc c 1m\nG1 x 0 b 0 1m\n"
                       "L1 x y 1m\nR3 y 0 1k_\n"
                       ".model QN NPN\n.model NM NMOS(VTO=1 KP=1m)\n.model JN NJF\n"
                       ".model DM D\n.end\n".replace("1k_", "1k"))
    (tmp_path / "a.tex").write_text(circuitikz(c, estilo), encoding="utf-8")
    r = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "a.tex"],
                       cwd=tmp_path, capture_output=True, text=True, timeout=120, check=False)
    assert r.returncode == 0, r.stdout[-2000:]
    assert (tmp_path / "a.pdf").stat().st_size > 1000
