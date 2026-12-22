# SPDX-License-Identifier: MIT
"""Segunda tanda de visualizacion (§9.48, PHY-VIS-002..005): DCL editable,
campo 3D reutilizando PlotView3D, animacion temporal por fotogramas
prefijo y paneles coordinados (un indice temporal sincroniza grafica
y lectura). GaN/Rankine siguen excluidos declarados (sin fuente)."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.graficas import (
    fotogramas_prefijo,
    lineas_campo_carga_puntual,
)
from academic_core.ui import physics_lab as PL


def test_fotogramas_prefijo_crecientes_sin_interpolacion():
    xs = tuple(range(101))
    ys = tuple(float(x * x) for x in xs)
    frames = fotogramas_prefijo(xs, ys, 25)
    assert len(frames) == 25
    lens = [len(f[0]) for f in frames]
    assert lens[0] == 2 and lens[-1] == 101
    assert lens == sorted(lens)
    assert frames[-1] == (xs, ys)
    with pytest.raises(ValueError):
        fotogramas_prefijo(xs, ys[:-1])
    with pytest.raises(ValueError):
        fotogramas_prefijo(xs, ys, 1)


def test_lineas_campo_puntual_radiales_y_signo():
    curvas = lineas_campo_carga_puntual(1e-9)
    assert len(curvas) == 12
    assert all("saliente" in nombre for nombre, *_ in curvas)
    for _nombre, xs, ys, zs in curvas:
        assert len(xs) == 25
        radios = [math.sqrt(x * x + y * y + z * z) for x, y, z in zip(xs, ys, zs)]
        assert radios == pytest.approx(sorted(radios))
        assert radios[0] == pytest.approx(1.0) and radios[-1] == pytest.approx(5.0)
    assert lineas_campo_carga_puntual(0.0) == ()
    assert all("entrante" in n for n, *_ in lineas_campo_carga_puntual(-1e-9))
    with pytest.raises(ValueError):
        lineas_campo_carga_puntual(1e-9, r_min=5.0, r_max=1.0)


def _panel_oscilador(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.bloque_combo.setCurrentIndex(5)
    idx = panel.op_combo.findText("oscilador_armonico_simple")
    assert idx >= 0
    panel.op_combo.setCurrentIndex(idx)
    panel.cargar_muestra_actual()
    panel.ejecutar_calculo()
    assert panel.grafica.series, "el oscilador debe emitir grafica"
    return panel


def test_dcl_editable_resultante_y_equilibrio(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    # Preset Peso/Normal equilibrado
    assert "en equilibrio" in panel.lbl_resultante_dcl.text()
    assert len(panel.lienzo_dcl.fuerzas) == 2
    # Editar una celda actualiza resultante y lienzo (paneles coordinados)
    panel.tabla_dcl.item(1, 2).setText("40")
    assert "no equilibrado" in panel.lbl_resultante_dcl.text()
    assert "ΣFy=-9" in panel.lbl_resultante_dcl.text()
    panel._anadir_fuerza_dcl("Empuje", 10.0, 0.0)
    assert "ΣFx=10" in panel.lbl_resultante_dcl.text()
    panel.tabla_dcl.selectRow(2)
    panel._eliminar_fuerza_dcl()
    assert panel.tabla_dcl.rowCount() == 2
    panel.deleteLater()


def test_campo3d_reutiliza_plotview3d_y_signo(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    assert len(panel.vista3d.curvas) == 12
    assert "saliente" in panel.lbl_campo_desc.text()
    panel.spin_carga.setValue(-5.0)
    assert all("entrante" in n for n, *_ in panel.vista3d.curvas)
    assert "entrante" in panel.lbl_campo_desc.text()
    panel.spin_carga.setValue(0.0)
    assert panel.vista3d.curvas == []
    panel.deleteLater()


def test_animacion_y_paneles_coordinados(qtbot):
    panel = _panel_oscilador(qtbot)
    n_total = len(panel.grafica.series[0][1])
    assert panel.slider_anim.value() == 100
    panel.slider_anim.setValue(50)
    xs_vis, ys_vis = panel.grafica.series[0][1], panel.grafica.series[0][2]
    assert 2 <= len(xs_vis) < n_total
    # La lectura coordinada muestra el ultimo punto visible calculado
    assert f"{xs_vis[-1]:.6g}" in panel.lbl_lectura.text()
    assert "fotograma" in panel.lbl_lectura.text()
    # Paso discreto y reproduccion con temporizador real
    panel._paso_animacion()
    assert panel.slider_anim.value() == 55
    panel.slider_anim.setValue(0)
    panel._alternar_reproduccion()
    assert panel._timer_anim.isActive()
    assert panel.btn_reproducir.text() == "Pausar" and not panel.btn_reproducir.icon().isNull()
    qtbot.wait(300)
    assert panel.slider_anim.value() > 0
    panel._alternar_reproduccion()
    assert not panel._timer_anim.isActive()
    assert panel.btn_reproducir.text() == "Reproducir"  # sin «▶»: el icono va aparte (D17)
    assert not panel.btn_reproducir.icon().isNull()
    panel.deleteLater()