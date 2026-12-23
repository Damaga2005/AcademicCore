"""CI-13 §15.7: UI del asistente (texto/PDF/imagen + crear) y fidelidad de dominio."""
import importlib.util
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.infrastructure.circuit_exercises import CircuitExercisesRepository
from academic_core.infrastructure.database import Database
from academic_core.ui import circuits_ejercicios as UI
from academic_core.ui.circuits_ejercicios import EjerciciosPanel


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def panel(qapp, tmp_path):
    svc = CircuitExercisesService(
        CircuitExercisesRepository(Database(tmp_path / "ui.db")))
    return EjerciciosPanel(svc)


def _pdf_minimo(lineas):
    spec = importlib.util.spec_from_file_location(
        "tabtest", "tests/test_circuits_ci13_enunciado_tablas.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod._pdf_minimo(lineas)


def test_html_colspan_y_anidada_sin_colgar():
    txt = ("<table><tr><th>Magnitud</th><th>Valor</th><th>Unidad</th></tr>"
           "<tr><td colspan='2'>R1</td><td>kohm</td></tr></table>\nCalcula I1.")
    b = EN.analiza(txt)
    assert isinstance(b, EN.Borrador)
    txt2 = ("<table><tr><td><table><tr><td>R1</td><td>1 kohm</td></tr></table></td></tr></table>"
            "\nCalcula I1.")
    b2 = EN.analiza(txt2)
    assert isinstance(b2, EN.Borrador)


def test_compacta_pelada_se_resuelve_por_el_simbolo():
    b = EN.analiza("R1 = 4k7, C1 = 4u7 y X1 = 2M2. Calcula I1.")
    got = {d.nombre: d.texto for d in b.datos}
    assert got == {"R1": "4.7 kohm", "C1": "4.7 uF"}
    assert any("X1" in a for a in b.avisos)


def test_relativos_en_prosa():
    b = EN.analiza("R1 = 1 kohm y R2 es el doble de R1 y R3 es la mitad de R1. Calcula V_o.")
    got = {d.nombre: d.texto for d in b.datos}
    assert got["R2"] == "2 kohm" and got["R3"] == "0.5 kohm"
    b2 = EN.analiza("R9 es el doble de R1. Calcula I1.")
    assert b2.datos == () and any("falta R1" in a for a in b2.avisos)


def test_transpuesta_multifila_en_conflicto():
    txt = ("| R1 | R2 |\n|---|---|\n| 1 kohm | 2 kohm |\n| 3 kohm | 2 kohm |\nCalcula V_o.")
    b = EN.analiza(txt)
    assert ("R1", ("1 kohm", "3 kohm")) in b.conflictos


def test_ui_asistente_texto_y_crear_ejercicio(panel, monkeypatch):
    monkeypatch.setattr(
        UI.QInputDialog, "getMultiLineText", staticmethod(
            lambda *a, **k: ("Con Vs = 12 V y R1 = 1 kohm, calcula I1.", True)))
    panel.btn_asist_texto.click()
    assert "Vs = 12 V" in panel.resultado.toPlainText()
    assert panel.btn_asist_crear.isEnabled()
    monkeypatch.setattr(
        UI.QInputDialog, "getText", staticmethod(lambda *a, **k: ("I1 = Vs/R1", True)))
    panel.btn_asist_crear.click()
    assert panel.crudo is not None
    assert panel.campos
    oid = next(iter(panel.campos))
    panel.campos[oid].setText("12 mA")
    panel.btn_corregir.click()
    assert "correcto" in panel.resultado.toPlainText()


def test_ui_asistente_pdf(panel, monkeypatch, tmp_path):
    ruta = tmp_path / "enunciado.pdf"
    ruta.write_bytes(_pdf_minimo(
        ["Con Vs = 12 V y R1 = 1 kohm, calcula I1.", "| Magnitud | Valor |",
         "|---|---|", "| R2 | 3.3 kohm |"]))
    monkeypatch.setattr(
        UI.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(ruta), "PDF")))
    panel.btn_asist_pdf.click()
    assert "R2 = 3.3 kohm" in panel.resultado.toPlainText()


def test_ui_asistente_imagen_sin_ocr_declara(panel, monkeypatch, tmp_path):
    ruta = tmp_path / "foto.png"
    ruta.write_bytes(b"\x89PNG falso")
    monkeypatch.setattr(AR.shutil, "which", lambda _: None)
    monkeypatch.setattr(
        UI.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(ruta), "Imágenes")))
    panel.btn_asist_imagen.click()
    assert "OCR no disponible" in panel.estado.text()
