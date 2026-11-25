# SPDX-License-Identifier: MIT
"""CI-16 B4: alternativa ASCII (`ohm`, `u`, `deg`) en las exportaciones, según el formato (§17.8).

Inventario de lo que exporta la página «Circuitos» (`ui/circuits.py`, `_SALIDA_FILTROS`
y los demás diálogos) y qué codificación pide cada formato:

* **ASCII**: netlist SPICE (`.cir`/`.sp`, ngspice, LTspice y PSpice) y netlist jerárquico
  (`.cir`/`.net`). LTspice y PSpice no leen UTF-8: antes salía «traducción de §7.6.3».
* **UTF-8 a propósito**: Markdown, HTML, LaTeX, DOCX, PDF, SVG, JSON, `circuits/1` y la
  lista de materiales en CSV (`kΩ`, fijado en `test_circuits_salidas.py`), que al guardarse
  lleva BOM para Excel (decisión del usuario, 2026-11-24).
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")   # también si se ejecuta sola

import os

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.salidas import a_ascii
from academic_core.domain.circuits.units import parse_quantity as q


def _es_ascii(texto: str) -> bool:
    return all(ord(ch) < 128 for ch in texto)


@pytest.mark.parametrize("entrada, salida", [
    ("* 4,7 µF ±5 % a 25 °C", "* 4,7 uF +-5 % a 25 degC"),
    ("* μ griega y Ω griega y Ω de ohmio", "* u griega y ohm griega y ohm de ohmio"),
    ("* traducción de §7.6.3, «medida» — sí", '* traduccion de sec. 7.6.3, "medida" - si'),
    ("* ☃ sin equivalente", "* ? sin equivalente"),
    ("R1 entrada salida_ñ 1kohm", "R1 entrada salida_n 1kohm"),
    ("R1 a ☃ 1k", "R1 a _ 1k"),
])
def test_transliteracion(entrada, salida):
    assert a_ascii(entrada) == salida


def test_un_netlist_ya_ascii_no_cambia():
    texto = "* div\nR1 in out 1k\nC1 out 0 4.7u\n.MODEL D1 D(IS=1e-14)\n.OP\n.end\n"
    assert a_ascii(texto) == texto


def test_dos_nombres_que_se_confunden_en_ascii_se_rechazan():
    with pytest.raises(EntradaInvalida, match="salida_n y salida_ñ"):
        a_ascii("R1 a salida_ñ 1k\nR2 a salida_n 1k\n")


def test_el_mismo_nombre_repetido_no_es_un_choque():
    assert a_ascii("R1 a señal 1k\nR2 señal 0 1k\n") == "R1 a senal 1k\nR2 senal 0 1k\n"


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    app.engineering.create_project("P")
    c = Circuit("divisor_señal")
    c.add(Component("V1", "V", q("5 V"), {"+": "entrada", "-": "0"}, {}, {}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "entrada", "2": "salida_ñ"}, {}, {}))
    c.add(Component("C1", "C", q("4.7 uF"), {"1": "salida_ñ", "2": "0"}, {}, {}))
    app.engineering.save_circuit("P", c)
    return app


@pytest.mark.parametrize("variante", ["ngspice", "ltspice", "pspice"])
def test_el_netlist_spice_exportado_es_ascii(core, variante):
    txt = core.engineering.spice_netlist("P", "divisor_señal", variante)
    assert _es_ascii(txt), sorted({ch for ch in txt if ord(ch) > 127})
    assert "salida_n" in txt and txt.rstrip().endswith(".end")


def test_el_netlist_jerarquico_exportado_es_ascii(core):
    txt = core.engineering.netlist_jerarquico("P", "divisor_señal")
    assert _es_ascii(txt)
    assert "salida_n" in txt


def test_la_lista_de_materiales_sigue_en_utf8(core):
    assert "kΩ" in core.engineering.bom_csv("P", "divisor_señal")


@pytest.mark.parametrize("clave, bom_esperada", [("bom", True), ("netlist", False), ("spice", False)])
def test_al_guardar_solo_la_lista_de_materiales_lleva_bom(qtbot, core, tmp_path, monkeypatch, clave,
                                                         bom_esperada):
    """La CSV de materiales en UTF-8 **con BOM** (decisión del usuario, 2026-11-24): sin ella
    Excel en Windows la lee en cp1252 y «kΩ» sale como «kÎ©». Los netlists, sin BOM."""
    pytest.importorskip("PySide6")
    from PySide6 import QtWidgets
    from academic_core.ui import circuits as C
    from academic_core.ui.circuits import EngineeringPanel
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(panel._pnames.index("P"))
    panel.circuits.setCurrentRow(0)
    ruta = tmp_path / f"salida.{clave}"
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: (str(ruta), "")))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem",
                        staticmethod(lambda *a, **k: (a[3][0] if len(a) > 3 else "ngspice", True)))
    errores = []
    monkeypatch.setattr(C, "show_ui_error", lambda *a, **k: errores.append(a))
    monkeypatch.setattr(C, "information", lambda *a, **k: None)
    textos = {"bom": core.engineering.bom_csv("P", "divisor_señal"),
              "netlist": core.engineering.netlist_jerarquico("P", "divisor_señal"),
              "spice": core.engineering.spice_netlist("P", "divisor_señal")}
    panel._exportar_salida(clave, textos[clave])
    assert errores == []
    crudo = ruta.read_bytes()
    assert crudo.startswith(b"\xef\xbb\xbf") is bom_esperada
    if clave == "bom":
        assert "kΩ" in crudo.decode("utf-8-sig") and "kΩ".encode("utf-8") in crudo
    else:
        assert all(b < 128 for b in crudo)
