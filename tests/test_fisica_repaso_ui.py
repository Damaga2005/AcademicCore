"""Regresiones de los dibujos y tablas editables del Laboratorio de Física."""
import math

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication

from academic_core.ui import physics_lab as ui


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("s, f", [(0.30, 0.10), (0.05, 0.10), (0.30, -0.10)])
def test_rayo_focal_pasa_por_el_foco_y_sale_paralelo(app, s, f):
    lienzo = ui.LienzoRayosOptica()
    lienzo.fijar(s, f, 0.04)
    central, paralelo, focal = lienzo._rayos()
    (x0, y0), (x1, y1), (_x2, y2) = focal
    assert x1 == 0.0 and y2 == pytest.approx(y1)
    pendiente = (y1 - y0) / (x1 - x0)
    assert y0 + pendiente * (-f - x0) == pytest.approx(0.0, abs=1e-12)
    assert focal != central and focal != paralelo


def test_isoterma_y_adiabatica_se_dibujan_curvas(app):
    lienzo = ui.LienzoCicloPV()
    lienzo.gamma = 1.4
    for k, b in ((1.0, ("2", 1e5, 2e-3)), (1.4, ("2", 2e5 * 0.5 ** 1.4, 2e-3))):
        puntos = lienzo._trayectoria(("1", 2e5, 1e-3), b)
        assert len(puntos) > 10
        for v, p in puntos:
            assert p * v ** k == pytest.approx(2e5 * 1e-3 ** k)
    assert len(lienzo._trayectoria(("1", 1e5, 1e-3), ("2", 1e5, 2e-3))) == 2


def test_celdas_admiten_coma_decimal_y_rechazan_no_finitos():
    assert ui._num(" 4,5 ") == 4.5
    for malo in ("nan", "inf", "abc", ""):
        with pytest.raises(ValueError):
            ui._num(malo)


def test_dcl_avisa_de_celda_no_numerica_en_vez_de_declarar_equilibrio(app):
    panel = ui.PhysicsLabPanel()
    panel.tabla_dcl.item(0, 2).setText("-49,0")
    assert "en equilibrio" in panel.lbl_resultante_dcl.text()
    panel.tabla_dcl.item(1, 2).setText("cuarenta")
    panel.tabla_dcl.item(0, 2).setText("0")
    assert "no numéricos" in panel.lbl_resultante_dcl.text()
    assert "en equilibrio" not in panel.lbl_resultante_dcl.text()
    for lienzo in (panel.lienzo_rayos, panel.lienzo_ciclo, panel.lienzo_esquemas_em):
        lienzo.resize(420, 300)
        assert not lienzo.grab().isNull()
    panel.combo_esquema_em.setCurrentText("conductor")
    assert not panel.lienzo_esquemas_em.grab().isNull()
    panel.deleteLater()
