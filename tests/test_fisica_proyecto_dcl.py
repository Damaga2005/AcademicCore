# SPDX-License-Identifier: MIT
"""Proyecto DCL JSON (§9.15.6) y selección de punto en Campo 3D (§9.15.4):
ida y vuelta de fuerzas/elementos, validación de formato y consulta
de V/E de una carga puntual en un punto suministrado."""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics.graficas import (
    ELEMENTOS_PROYECTO_VALIDOS,
    campo_carga_puntual_en,
    proyecto_dcl_a_texto,
    proyecto_dcl_desde_texto,
)
from academic_core.ui import physics_lab as PL

KE_LIT = 8.9875517923e9  # 1/(4 pi eps0) literal independiente


def test_proyecto_dcl_ida_y_vuelta():
    fuerzas = [("Peso", 0.0, -49.0), ("Empuje", 10.5, 3.25)]
    elementos = ["apoyo_simple", "polea_fija"]
    texto = proyecto_dcl_a_texto(fuerzas, elementos)
    assert proyecto_dcl_desde_texto(texto) == (fuerzas, elementos)
    assert ELEMENTOS_PROYECTO_VALIDOS == PL.TIPOS_ELEMENTO_DCL


def test_proyecto_dcl_formatos_invalidos():
    for malo in ("no json",
                 '{"version": 2, "fuerzas": [], "elementos": []}',
                 '{"version": 1, "fuerzas": [], "elementos": ["resorte"]}',
                 '{"version": 1, "fuerzas": [{"nombre": "F", "fx": "x", "fy": 0}], "elementos": []}'):
        with pytest.raises(ValueError):
            proyecto_dcl_desde_texto(malo)


def test_campo_en_punto_valores_a_mano():
    v, campo, modulo = campo_carga_puntual_en(1e-9, (3.0, 0.0, 0.0))
    assert v == pytest.approx(KE_LIT * 1e-9 / 3.0)
    assert campo[0] == pytest.approx(KE_LIT * 1e-9 / 9.0)
    assert campo[1] == 0.0 and campo[2] == 0.0
    assert modulo == pytest.approx(abs(v) / 3.0)
    with pytest.raises(ValueError):
        campo_carga_puntual_en(1e-9, (0.0, 0.0, 0.0))


def test_panel_proyecto_y_punto(qtbot, tmp_path):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.combo_elemento.setCurrentText("polea_fija")
    panel.btn_anadir_elemento.click()
    ruta = str(tmp_path / "proyecto.json")
    assert panel._exportar_proyecto_dcl_a(ruta)
    # Vaciar y recargar: debe restaurar fuerzas y elementos
    panel.tabla_dcl.setRowCount(0)
    panel.lienzo_dcl.elementos.clear()
    panel.lista_elementos.clear()
    assert panel._importar_proyecto_dcl_desde(ruta)
    assert panel.tabla_dcl.rowCount() == 2
    assert panel.lienzo_dcl.elementos == ["polea_fija"]
    assert "en equilibrio" in panel.lbl_resultante_dcl.text()
    # Consulta de punto: carga por defecto 10 nC en (3,0,0)
    panel._consultar_punto_campo()
    assert f"V={KE_LIT * 10e-9 / 3.0:.6g} V" in panel.lbl_punto_campo.text()
    panel.spin_punto_x.setValue(0.0)
    assert "singulares" in panel.lbl_punto_campo.text()
    # Fichero inválido: sin cambios y retorno False
    malo = tmp_path / "malo.json"
    malo.write_text("{}", encoding="utf-8")
    assert not panel._importar_proyecto_dcl_desde(str(malo))
    panel.deleteLater()