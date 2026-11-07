# SPDX-License-Identifier: MIT
"""CI-4 §7.9: el informe de práctica en DOCX y PDF.

* DOCX (`documents/render_docx.py`, stdlib): se lee con **dos** lectores que no
  son el escritor —el adaptador DOCX del propio repositorio y `python-docx`
  (si está instalado)— y se comprueba que títulos, secciones, tabla de
  materiales y netlist están donde deben; bytes deterministas; XML escapado.
* PDF (`ui/informe_pdf.py`, Qt): se extrae el texto con `pypdf` y se buscan los
  mismos contenidos; tamaño A4.

Qué **no** se prueba: que Word o LibreOffice lo abran (no están en el entorno),
ni el aspecto tipográfico.
"""

from __future__ import annotations

import io
import os
import zipfile

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.documents import render_docx
from academic_core.documents.docx_adapter import parse_docx
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.salidas import informe_practica
from academic_core.domain.circuits.units import parse_quantity as q


def _div():
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "out", "2": "0"}))
    return c


def _doc():
    return informe_practica(_div(), titulo="Práctica <1> & divisor", enunciado="Mide V(out).",
                            hipotesis="Régimen lineal.", resultados=[("V(out)", "6 V")],
                            pasos=["Abrir C", "Cortocircuitar L"])


def _textos(nodos):
    out = []
    for n in nodos:
        if n.kind == "text":
            out.append(n.attrs["value"])
        out.extend(_textos(n.children))
    return out


def test_docx_determinista_y_paquete_valido():
    b = render_docx.render(_doc())
    assert b == render_docx.render(_doc())
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        assert z.testzip() is None
        assert {"[Content_Types].xml", "word/document.xml", "word/styles.xml"} <= set(z.namelist())
        assert "Práctica &lt;1&gt; &amp; divisor" in z.read("word/document.xml").decode()


def test_docx_leido_por_el_adaptador_del_repositorio():
    doc, avisos = parse_docx(render_docx.render(_doc()))
    assert avisos == []
    cab = [(n.attrs["level"], "".join(_textos(n.children))) for n in doc.children
           if n.kind == "heading"]
    assert cab[0] == (1, "Práctica <1> & divisor")
    assert [t for nivel, t in cab if nivel == 2][:4] == ["Enunciado", "Componentes", "Netlist",
                                                         "Hipótesis"]
    tablas = [n for n in doc.children if n.kind == "table"]
    filas = [[" ".join(_textos(c.children)) for c in r.children] for r in tablas[0].children]
    assert filas[0] == ["Tipo", "Valor", "Unidad", "Cantidad", "Referencias"]
    assert filas[1][0] == "R" and filas[1][3] == "2" and filas[1][4] == "R1, R2"


def test_docx_leido_por_python_docx():
    docx = pytest.importorskip("docx")
    d = docx.Document(io.BytesIO(render_docx.render(_doc())))
    estilos = [(p.style.name, p.text) for p in d.paragraphs]
    assert ("Heading 1", "Práctica <1> & divisor") in estilos
    assert ("Code", "R1 in out 4.7kohm") in estilos
    assert any(t.startswith("1. ") and "Abrir C" in t for _s, t in estilos)
    assert [c.text for c in d.tables[0].rows[1].cells][:4] == ["R", "4.7", "kΩ", "2"]
    assert [c.text for c in d.tables[1].rows[1].cells] == ["V(out)", "6 V"]


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _panel(qtbot, core):
    from academic_core.ui.circuits import EngineeringPanel
    core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", _div())
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


def test_pdf_del_informe(qtbot, core, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / "informe"), "PDF (*.pdf)")
    assert ruta.suffix == ".pdf" and ruta.read_bytes()[:5] == b"%PDF-"
    lector = pypdf.PdfReader(str(ruta))
    # pypdf devuelve los espacios a veces como tabuladores: se normaliza el blanco
    texto = " ".join(" ".join(p.extract_text() for p in lector.pages).split())
    for buscado in ("div", "Componentes", "Netlist", "R1, R2", "R1 in out 4.7kohm"):
        assert buscado in texto, (buscado, texto[:400])
    caja = lector.pages[0].mediabox
    assert abs(float(caja.width) - 595.3) < 2 and abs(float(caja.height) - 841.9) < 2  # A4 en pt


@pytest.mark.parametrize("nombre, filtro, inicio", [
    ("a.docx", "", b"PK"), ("b", "Word (*.docx)", b"PK"), ("c.md", "", b"# div"),
    ("d", "HTML (*.html)", b"<!DOCTYPE html>"), ("e.tex", "", b"% !TEX"),
])
def test_guardar_informe_por_formato(qtbot, core, tmp_path, nombre, filtro, inicio):
    panel = _panel(qtbot, core)
    ruta = panel.guardar_informe(str(tmp_path / nombre), filtro)
    assert ruta.exists() and ruta.read_bytes().startswith(inicio)


def test_pdf_sin_fuentes_falla_cerrado(monkeypatch, tmp_path):
    """Si Qt no tiene ninguna fuente (offscreen en Windows), no se escribe un PDF sin texto."""
    from academic_core.ui import informe_pdf

    class _SinFuentes:
        families = staticmethod(lambda: [])
        addApplicationFont = staticmethod(lambda ruta: -1)

    monkeypatch.setattr(informe_pdf, "QFontDatabase", _SinFuentes)
    with pytest.raises(RuntimeError, match="fuente"):
        informe_pdf.html_a_pdf("<p>x</p>", tmp_path / "x.pdf")
    assert not (tmp_path / "x.pdf").exists()
