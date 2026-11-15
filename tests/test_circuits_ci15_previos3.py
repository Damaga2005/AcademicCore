# SPDX-License-Identifier: MIT
"""CI-15 3.ª pasada: reauditoría de «previo» (imágenes del esquema, versionado y comparación).

Oráculos independientes: **Pillow** decodifica el PNG (no el escritor de Qt), `xml.etree` lee el
SVG, un modelo en Python puro (lista de versiones con tope) para el versionado, y un diff de firmas
de pieza calculado aparte para la comparación.

Límites: Qt sin pantalla; no se compara el dibujo píxel a píxel con una referencia (solo tamaño,
modo, que no sea uniforme y que contenga los textos de las piezas en el SVG).
"""

from __future__ import annotations

import os
import random
import xml.etree.ElementTree as ET

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _div(r2="2 kohm", nombre="div", extra=()) -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    for ref, val in extra:
        c.add(Component(ref, "R", q(val), {"1": "out", "2": "0"}, {}, {"x": 30, "y": 0}))
    return c


def _lienzo(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _div())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.select_project("P") if hasattr(panel, "select_project") else None
    return panel.schematic.canvas


# -- imágenes del esquema ----------------------------------------------------------------------------
def test_png_y_svg_del_esquema_se_decodifican_con_otro_lector(qtbot, core, tmp_path):
    Image = pytest.importorskip("PIL.Image", reason="Pillow no está instalado")
    canvas = _lienzo(qtbot, core)
    png, svg = tmp_path / "e.png", tmp_path / "e.svg"
    canvas.exporta_imagen(str(png))
    canvas.exporta_imagen(str(svg))
    with Image.open(png) as im:
        im.load()
        assert im.format == "PNG" and im.size[0] >= canvas.width() and im.size[1] >= canvas.height()
        assert im.convert("RGB").getcolors(maxcolors=1 << 24) is not None and len(im.convert("RGB").getcolors(maxcolors=1 << 24)) > 1          # no es una imagen lisa
    raiz = ET.parse(svg).getroot()
    assert raiz.tag.endswith("svg")
    import re
    assert float(re.match(r"[\d.]+", raiz.get("width", "0")).group()) > 0 and raiz.get("viewBox")
    titulos = [e.text for e in raiz.iter() if e.tag.endswith("title")]
    assert any(t and t.strip() for t in titulos)


def test_exportar_imagen_destino_malo_falla_y_no_deja_nada(qtbot, core, tmp_path):
    """Defecto hallado: el SVG a una carpeta inexistente «salía bien» (sin fichero) y la
    interfaz decía «Guardado en …»."""
    canvas = _lienzo(qtbot, core)
    for ext in ("svg", "png"):
        with pytest.raises(FileNotFoundError):
            canvas.exporta_imagen(str(tmp_path / "no_existe" / f"x.{ext}"))
        assert not (tmp_path / "no_existe").exists()
    for malo in ("x.bmp", "x", "x.svg.txt"):
        with pytest.raises(ValueError):
            canvas.exporta_imagen(str(tmp_path / malo))
    assert [p.name for p in tmp_path.iterdir() if p.is_file()] == []


def test_exportar_imagen_no_pisa_un_enlace_simbolico_ni_una_carpeta_y_es_atomico(qtbot, core, tmp_path, monkeypatch):
    canvas = _lienzo(qtbot, core)
    objetivo = tmp_path / "real.png"
    objetivo.write_bytes(b"importante")
    enlace = tmp_path / "enlace.png"
    enlace.symlink_to(objetivo)
    with pytest.raises(OSError):
        canvas.exporta_imagen(str(enlace))
    assert objetivo.read_bytes() == b"importante"
    carpeta = tmp_path / "c.png"
    carpeta.mkdir()
    with pytest.raises(OSError):
        canvas.exporta_imagen(str(carpeta))
    # si falla a mitad (os.replace), el fichero anterior queda intacto y no sobra un temporal
    destino = tmp_path / "ok.svg"
    destino.write_text("anterior", encoding="utf-8")

    def falla(*a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(os, "replace", falla)
    with pytest.raises(OSError, match="disco lleno"):
        canvas.exporta_imagen(str(destino))
    monkeypatch.undo()
    assert destino.read_text(encoding="utf-8") == "anterior"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".circuits-")] == []
    canvas.exporta_imagen(str(destino))                             # y sobrescribe cuando se puede
    assert destino.read_bytes().startswith(b"<?xml")


# -- versionado ligero -------------------------------------------------------------------------------
def _tuplas(c: Circuit) -> dict:
    return {x.ref.upper(): (x.type, str(x.value), tuple(sorted(x.pins.items()))) for x in c.components}


@pytest.mark.parametrize("semilla", range(8))
@pytest.mark.parametrize("keep", [0, 3, 50])
def test_versionado_contra_un_modelo_de_lista_con_tope(core, semilla, keep):
    rnd = random.Random(semilla)
    e = core.engineering
    e.create_project("P")
    e.save_circuit("P", _div())
    modelo: list = []                    # [(numero, etiqueta, netlist, notas)] viejo -> nuevo
    siguiente = 1
    for paso in range(30):
        accion = rnd.choice(["edita", "snap", "snap", "restaura", "nota"])
        if accion == "edita":
            e.save_circuit("P", _div(f"{rnd.randint(1, 99)} kohm",
                                     extra=[(f"R{3 + k}", f"{rnd.randint(1, 9)} kohm")
                                            for k in range(rnd.randint(0, 3))]))
        elif accion == "nota":
            c = e.repo.load_circuit("P", "div")
            e.save_circuit("P", c, notes=f"nota {paso}")
        elif accion == "snap":
            fila = e.repo.get_circuit_row("P", "div")
            n = e.snapshot_circuit("P", "div", f"v{paso}", keep=keep)
            assert n == siguiente
            modelo.append((n, f"v{paso}", fila["netlist"], fila["notes"] or ""))
            siguiente += 1
            if keep > 0:
                modelo = [m for m in modelo if m[0] > n - keep]
        elif accion == "restaura" and modelo:
            n, _, netlist, notas = rnd.choice(modelo)
            actuales = e.repo.get_circuit_row("P", "div")["notes"] or ""
            r = e.restore_version("P", "div", n)
            fila = e.repo.get_circuit_row("P", "div")
            # una versión sin notas guardadas no borra las actuales (ver la prueba de las antiguas)
            assert fila["netlist"] == netlist and (fila["notes"] or "") == (notas or actuales)
            assert r.to_storage() == netlist
        lista = e.list_versions("P", "div")
        assert [v["version"] for v in lista] == [m[0] for m in reversed(modelo)]      # más nueva primero
        assert [v["label"] for v in lista] == [m[1] for m in reversed(modelo)]
    for n, _, netlist, notas in modelo:
        fila = e.repo.get_version("P", "div", n)
        assert fila["netlist"] == netlist and (fila["notes"] or "") == notas
    with pytest.raises(ValueError):
        e.restore_version("P", "div", 10_000)


@pytest.mark.parametrize("semilla", range(20))
def test_comparar_versiones_dice_exactamente_lo_que_cambio(core, semilla):
    rnd = random.Random(500 + semilla)
    e = core.engineering
    e.create_project("P")

    def azar():
        refs = rnd.sample(["R1", "R2", "R3", "R4", "R5"], rnd.randint(2, 5))
        c = Circuit("div")
        c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
        for r in refs:
            c.add(Component(r, "R", q(f"{rnd.randint(1, 5)} kohm"),
                            {"1": rnd.choice(["in", "out"]), "2": rnd.choice(["out", "0"])}, {}, {"x": 5, "y": 0}))
        return c
    a, b = azar(), azar()
    e.save_circuit("P", a)
    va = e.snapshot_circuit("P", "div", "a")
    e.save_circuit("P", b)
    vb = e.snapshot_circuit("P", "div", "b")
    texto = " | ".join(e.compare_versions("P", "div", va, vb))
    ta, tb = _tuplas(a), _tuplas(b)
    for ref in sorted(set(ta) | set(tb)):
        if ref in ta and ref in tb and ta[ref] == tb[ref]:
            assert ref not in texto.replace("→", " "), (ref, texto)       # no se menciona lo que no cambió
    for ref in set(ta) & set(tb):
        if ta[ref] != tb[ref]:
            assert f"componente cambiado: {ref}" in texto
    # lo quitado/añadido sin pareja de renombrado se nombra; con ella, aparece como «renombrado»
    for ref in set(ta) - set(tb):
        assert ref in texto
    for ref in set(tb) - set(ta):
        assert ref in texto
    if ta == tb:
        assert texto == ""
    # comparar una versión con ella misma no dice nada; las versiones inexistentes se rehúsan
    assert e.compare_versions("P", "div", va, va) == ()
    with pytest.raises(ValueError):
        e.compare_versions("P", "div", va, 999)
    with pytest.raises(ValueError):
        e.compare_versions("P", "div", 999, vb)
    # y la comparación con el actual coincide con la de las dos versiones cuando el actual es b
    assert e.compare_version("P", "div", va) == e.compare_versions("P", "div", va, vb)


def test_defecto_previo_la_version_guarda_las_notas_y_restaurar_no_las_borra(core):
    """Antes: `snapshot_circuit` leía las notas del modelo (siempre vacías) y restaurar una
    versión **borraba** las notas actuales; la comparación tampoco veía las notas."""
    e = core.engineering
    e.create_project("P")
    e.save_circuit("P", _div(), notes="mis notas")
    v1 = e.snapshot_circuit("P", "div", "uno")
    assert e.repo.get_version("P", "div", v1)["notes"] == "mis notas"
    e.save_circuit("P", _div(), notes="otras notas")
    v2 = e.snapshot_circuit("P", "div", "dos")
    assert "notas cambiadas" in e.compare_versions("P", "div", v1, v2)
    assert "notas cambiadas" in e.compare_version("P", "div", v1)
    assert "notas cambiadas" not in e.compare_version("P", "div", v2)
    e.restore_version("P", "div", v1)
    assert e.repo.get_circuit_row("P", "div")["notes"] == "mis notas"


# -- tablas (§18.4): nombres reales, columnas y claves ----------------------------------------------------
def test_las_tablas_de_circuitos_tienen_las_columnas_y_las_claves_que_usa_el_codigo(core):
    import sqlite3
    cx = sqlite3.connect(core.engineering.repo.db.path)
    try:
        def cols(t):
            return {r[1]: r[5] for r in cx.execute(f"PRAGMA table_info({t})")}
        assert {"project", "name", "version", "netlist", "notes", "bloques", "label",
                "timestamp"} <= set(cols("circuit_versions"))
        assert {"digest", "project", "circuit", "analisis", "circuit_hash", "payload",
                "payload_sha", "creado"} == set(cols("circuit_results"))
        assert cols("circuit_results")["digest"] == 1                       # clave primaria
        assert {k for k, v in cols("circuit_exercise_attempts").items() if v} == {
            "student_id", "digest", "correccion_digest"}
        assert {k for k, v in cols("circuit_project_items").items() if v} == {"project", "kind", "ref"}
        assert "lab" in cols("engineering_projects")
        # los nombres del texto de la especificación (singular) NO existen: se usan los plurales
        existentes = {r[0] for r in cx.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"circuit_versions", "circuit_results", "circuit_exercise_attempts"} <= existentes
        assert not ({"circuit_version", "circuit_result", "exercise_attempt_circuit"} & existentes)
        # claves únicas: una versión repetida y un resultado repetido se rehúsan
        core.engineering.create_project("P")
        core.engineering.save_circuit("P", _div())
        core.engineering.snapshot_circuit("P", "div", "a")
        with pytest.raises(sqlite3.IntegrityError):
            cx.execute("INSERT INTO circuit_versions(project, name, version, netlist, notes, bloques,"
                       " label, timestamp) VALUES ('P','div',1,'','','','','')")
        cx.execute("INSERT INTO circuit_results(digest, project, circuit, analisis, circuit_hash,"
                   " payload, payload_sha, creado) VALUES ('d','P','div','{}','h','{}','s','t')")
        with pytest.raises(sqlite3.IntegrityError):
            cx.execute("INSERT INTO circuit_results(digest, project, circuit, analisis, circuit_hash,"
                       " payload, payload_sha, creado) VALUES ('d','P','div','{}','h','{}','s','t')")
    finally:
        cx.close()


# -- §18.3 fin de línea `\n`: simulación de Windows --------------------------------------------------------
@pytest.fixture()
def eol_windows(monkeypatch):
    """Simula la traducción de Windows en Linux: la implementación en Python puro de `io`
    (`_pyio`) mira `os.linesep` **en tiempo de ejecución**, así que con `os.linesep = "\\r\\n"` y
    `_pyio.open` en lugar de `open` un `write_text` sin `newline` escribe `\\r\\n` (la de C lo
    fija al compilar). No es Windows, pero sí el mismo mecanismo de traducción."""
    import _pyio
    import builtins
    import io
    monkeypatch.setattr(os, "linesep", "\r\n")
    monkeypatch.setattr(builtins, "open", _pyio.open)
    monkeypatch.setattr(io, "open", _pyio.open)


def test_la_simulacion_de_windows_funciona_y_detecta_un_write_text_sin_newline(eol_windows, tmp_path):
    from pathlib import Path
    Path(tmp_path / "a.txt").write_text("a\nb\n", encoding="utf-8")
    assert (tmp_path / "a.txt").read_bytes() == b"a\r\nb\r\n"            # el defecto que se busca
    Path(tmp_path / "b.txt").write_text("a\nb\n", encoding="utf-8", newline="\n")
    assert (tmp_path / "b.txt").read_bytes() == b"a\nb\n"


def test_con_la_simulacion_de_windows_ninguna_exportacion_de_texto_lleva_cr(qtbot, core, tmp_path, eol_windows, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    from academic_core.ui import virtual_lab as VL
    from academic_core.ui.circuits import EngineeringPanel
    from academic_core.ui.plot import Curva, Ejes, PlotWidget
    from decimal import Decimal as D
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _div(), notes="línea 1\nlínea 2")
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    panel.circuits.setCurrentRow(0)
    escritos = []
    for ext in (".md", ".html", ".tex"):
        escritos.append(panel.guardar_informe(str(tmp_path / f"informe{ext}"), ""))
    # circuits/1, proyecto, CSV de materiales y de traza (por el servicio y `escribe_fichero`)
    from academic_core.application.circuits_archivos import escribe_fichero
    e = core.engineering
    for nombre, texto in (("c.json", e.exportar_circuits1("P", "div")), ("p.json", e.exportar_proyecto("P")),
                          ("bom.csv", e.bom_csv("P", "div"))):
        escritos.append(escribe_fichero(tmp_path / nombre, texto))
    g = PlotWidget()
    qtbot.addWidget(g)
    g.fijar(Ejes(), (Curva("V", ((D(1), D(2)), (D(3), D(4))), eje="izq"),))
    for ext in (".csv", ".tex", ".mat"):
        g.exportar(tmp_path / f"g{ext}")
        escritos.append(tmp_path / f"g{ext}")
    ruta = tmp_path / "sesion.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ruta), "")))

    class Falso:
        session = object()
        lab = type("L", (), {"save_text": lambda self, s: '{"schema":"f8n-lab/1"}\n{"x":1}\n'})()
        _render = lambda self, t: None  # noqa: E731
    VL.VirtualLabPanel._save(Falso())
    escritos.append(ruta)
    from academic_core.ui import circuits_tutor as CT

    class FalsoTutor:
        estado = type("E", (), {"setText": lambda self, t: None})()
        cuaderno_out = type("E", (), {"setText": lambda self, t: None})()
        svc = type("S", (), {"exporta_cuaderno": lambda self, c, f: "línea 1\nlínea 2\n"})()
        _crea_cuaderno = lambda self: None  # noqa: E731
        _error = lambda self, e: None  # noqa: E731
    CT.TutorPanel.exporta_a(FalsoTutor(), str(tmp_path / "c.md"), "md")
    escritos.append(tmp_path / "c.md")
    assert len(escritos) == 11
    for f in escritos:
        datos = f.read_bytes()
        assert datos and b"\r" not in datos, f"{f.name} lleva \\r bajo la simulación de Windows"


def test_una_version_anterior_a_la_correccion_sin_notas_ni_se_compara_en_notas_ni_borra_las_actuales(core):
    """Las versiones guardadas antes de la corrección tienen las notas vacías (no las guardaban):
    no se puede saber si cambiaron, así que no se avisa, y restaurarlas no borra las actuales."""
    e = core.engineering
    e.create_project("P")
    e.save_circuit("P", _div(), notes="notas actuales")
    e.repo.save_version("P", "div", e.repo.load_circuit("P", "div").to_storage(), "", "[]", "vieja",
                        "2026-01-01T00:00:00+00:00")           # como las de antes: notas vacías
    assert "notas cambiadas" not in e.compare_version("P", "div", 1)
    e.save_circuit("P", _div("9 kohm"), notes="notas actuales")
    e.restore_version("P", "div", 1)
    assert e.repo.get_circuit_row("P", "div")["notes"] == "notas actuales"
