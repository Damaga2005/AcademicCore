# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.7, reauditoría de la exportación «por paso» (SVG, PDF, GIF y MP4), 2026-11-23.

Defectos previos hallados con una sonda y corregidos. Cada prueba de abajo falla con el código anterior:

1. SVG, PDF y GIF escribían **a través de un enlace simbólico** y pisaban el fichero de fuera.
2. La serie SVG (`x_00.svg`…) **pisaba sin confirmar**: el diálogo solo pregunta por `x.svg`, que
   nunca se escribe.
3. Un fallo a mitad del dibujo dejaba un **PDF a medias** en lugar del anterior y una **serie SVG
   mezclada**, con unos pasos nuevos y otros viejos.

Oráculos: los bytes del fichero previo (deben seguir iguales) y lectores ajenos (`xml.etree`, `pypdf`,
Pillow) para lo que sí se escribe. No se prueba un disco lleno a mitad de la serie: es un límite
declarado en el módulo.
"""

from __future__ import annotations

import shutil
import xml.etree.ElementTree as ET

import pytest

pytest.importorskip("PySide6")

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits import dibujo as B  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as q  # noqa: E402
from academic_core.ui import exporta_pasos as E  # noqa: E402

FORMATOS = [".svg", ".pdf", ".gif",
            pytest.param(".mp4", marks=pytest.mark.skipif(shutil.which("ffmpeg") is None,
                                                          reason="sin ffmpeg"))]


def rc():
    c = Circuit("rc")
    c.add(Component("V1", "V", q("12 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


def _pasos():
    return B.pasos(rc(), "continua")


def _destinos(ruta, n):
    return E.nombres_svg(ruta, n) if ruta.suffix == ".svg" else [ruta]


KW = {"ancho": 320, "alto": 200}


@pytest.mark.parametrize("ext", FORMATOS)
def test_no_escribe_a_traves_de_un_enlace_simbolico(qapp, tmp_path, ext):
    pasos = _pasos()
    fuera = tmp_path / "fuera.bin"
    fuera.write_bytes(b"ORIGINAL")
    ruta = tmp_path / f"e{ext}"
    _destinos(ruta, len(pasos))[0].symlink_to(fuera)
    with pytest.raises(OSError, match="enlace simbólico"):
        E.exporta_pasos(pasos, ruta, sobrescribir=True, **KW)
    assert fuera.read_bytes() == b"ORIGINAL"
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["fuera.bin", _destinos(ruta, 1)[0].name])


@pytest.mark.parametrize("ext", FORMATOS)
def test_no_pisa_sin_confirmar_y_con_confirmacion_si(qapp, tmp_path, ext):
    pasos = _pasos()
    ruta = tmp_path / f"p{ext}"
    destinos = _destinos(ruta, len(pasos))
    destinos[-1].write_bytes(b"VIEJO")
    with pytest.raises(FileExistsError, match="confirma"):
        E.exporta_pasos(pasos, ruta, **KW)
    assert destinos[-1].read_bytes() == b"VIEJO"
    assert [d for d in destinos if d.exists()] == [destinos[-1]], "no escribió ninguno"
    salida = E.exporta_pasos(pasos, ruta, sobrescribir=True, **KW)
    assert salida == destinos and all(d.read_bytes() != b"VIEJO" for d in destinos)


@pytest.mark.parametrize("ext", [".svg", ".pdf", ".gif"])
def test_un_fallo_a_mitad_deja_los_ficheros_anteriores_intactos(qapp, tmp_path, monkeypatch, ext):
    from academic_core.ui.schematic import TransformPage
    pasos = _pasos()
    assert len(pasos) >= 3
    ruta = tmp_path / f"v{ext}"
    destinos = _destinos(ruta, len(pasos))
    for d in destinos:
        d.write_bytes(b"VIEJO")
    real = TransformPage.go

    def go_roto(self, i):
        if i == len(pasos) - 1:
            raise RuntimeError("fallo sembrado")
        return real(self, i)
    monkeypatch.setattr(TransformPage, "go", go_roto)
    with pytest.raises(RuntimeError, match="sembrado"):
        E.exporta_pasos(pasos, ruta, sobrescribir=True, **KW)
    assert [d.read_bytes() for d in destinos] == [b"VIEJO"] * len(destinos)
    assert sorted(tmp_path.iterdir()) == sorted(destinos), "sin temporales sueltos"


@pytest.mark.parametrize("ext", FORMATOS)
def test_carpeta_inexistente_o_destino_carpeta(qapp, tmp_path, ext):
    with pytest.raises(FileNotFoundError, match="carpeta de destino"):
        E.exporta_pasos(_pasos(), tmp_path / "no" / f"x{ext}", **KW)
    pasos = _pasos()
    ruta = tmp_path / f"d{ext}"
    _destinos(ruta, len(pasos))[0].mkdir()
    with pytest.raises(IsADirectoryError):
        E.exporta_pasos(pasos, ruta, sobrescribir=True, **KW)


def test_lo_escrito_en_memoria_lo_leen_lectores_ajenos(qapp, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    image = pytest.importorskip("PIL.Image")
    pasos = _pasos()
    for i, f in enumerate(E.exporta_pasos(pasos, tmp_path / "s.svg", **KW)):
        raiz = ET.parse(f).getroot()
        assert raiz.tag.endswith("svg")
        assert any((t.text or "").startswith(f"{pasos[i].indice}.") for t in raiz.iter()
                   if t.tag.endswith("title"))
    (pdf,) = E.exporta_pasos(pasos, tmp_path / "s.pdf", **KW)
    assert len(pypdf.PdfReader(pdf).pages) == len(pasos)
    (gif,) = E.exporta_pasos(pasos, tmp_path / "s.gif", **KW)
    with image.open(gif) as im:
        assert im.n_frames == len(pasos) and im.size == (320, 200)


# -- en la página: pregunta antes de pisar la serie -----------------------------------------------

@pytest.fixture
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    w.set_pasos(_pasos())
    return w


@pytest.mark.parametrize("respuesta", [False, True])
def test_la_pagina_pregunta_antes_de_pisar_y_respeta_la_respuesta(page, tmp_path, respuesta):
    preguntas = []
    page.confirma_sobrescribir = lambda m: preguntas.append(m) or respuesta
    ruta = tmp_path / "p.svg"
    destinos = E.nombres_svg(ruta, len(page.pasos))
    destinos[0].write_bytes(b"VIEJO")
    out = page.exportar_pasos(str(ruta))
    assert len(preguntas) == 1 and "serie" in preguntas[0]
    if respuesta:
        assert out == destinos and destinos[0].read_bytes() != b"VIEJO"
    else:
        assert out == [] and destinos[0].read_bytes() == b"VIEJO"
        assert not destinos[1].exists()


def test_la_pagina_no_pregunta_si_no_hay_nada_que_pisar(page, tmp_path):
    page.confirma_sobrescribir = lambda m: pytest.fail(f"preguntó sin motivo: {m}")
    assert page.exportar_pasos(str(tmp_path / "p.gif"))[0].exists()


@pytest.mark.parametrize("tecla, esperado", [("escape", False), ("intro", True)])
def test_la_pregunta_real_es_el_dialogo_de_la_app_y_empieza_en_cancelar(page, tecla, esperado):
    """CI-16: `confirma_sobrescribir` sin sustituir (las pruebas de arriba la sustituyen).

    Es el `confirm` destructivo de `ui/dialogs.py`, no un cuadro genérico de Qt: Escape responde que
    no, y el botón de la acción («Sobrescribir») responde que sí.
    """
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton

    vistos = []

    def responde():
        dlg = QApplication.activeModalWidget()
        vistos.append(dlg)
        if tecla == "escape":
            QTest.keyClick(dlg, Qt.Key.Key_Escape)
        else:
            boton = next(b for b in dlg.findChildren(QPushButton) if b.text() == "Sobrescribir")
            boton.click()

    QTimer.singleShot(50, responde)
    assert page.confirma_sobrescribir("Ya existen 2 ficheros de la serie") is esperado
    assert vistos and vistos[0] is not None and vistos[0].windowTitle() == "Exportar pasos"
