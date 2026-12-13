# SPDX-License-Identifier: MIT
"""PHY-VIS-007 + exportacion §9.15.6: banda de incertidumbre y residuos
en la regresion experimental, pestana Incertidumbre de la UI y
exportacion real de la grafica a SVG/PDF/PNG/CSV."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import calcular, muestras
from academic_core.domain.circuits.physics.graficas import (
    csv_de_grafica,
    grafica_con_banda,
    serie_residuos,
)
from academic_core.ui import physics_lab as PL
from PySide6.QtCore import Qt


def test_grafica_con_banda_y_residuos_helpers():
    g = grafica_con_banda("ajuste", [0.0, 1.0, 2.0], [1.0, 3.0, 5.0], 0.5,
                          "x", "y", "banda de prueba")
    assert [s.name for s in g.series] == ["ajuste", "ajuste +1σ", "ajuste -1σ"]
    assert g.series[1].ys == (1.5, 3.5, 5.5)
    assert g.series[2].ys == (0.5, 2.5, 4.5)
    r = serie_residuos([0.0, 1.0], [2.0, 5.0], [1.5, 4.0])
    assert r.ys == (0.5, 1.0)
    with pytest.raises(ValueError):
        grafica_con_banda("a", [0.0], [1.0, 2.0], 0.1, "x", "y", "d")
    with pytest.raises(ValueError):
        serie_residuos([0.0], [1.0, 2.0], [1.0])


def test_regresion_emite_banda_y_residuos_reales():
    datos = dict(muestras.MUESTRAS["regresion_experimental"])
    r = calcular({"operacion": "regresion_experimental", "entrada": datos})
    assert r.ok
    nombres = [s.name for s in r.grafica.series]
    assert nombres == ["datos", "ajuste", "ajuste +1σ", "ajuste -1σ", "residuos"]
    ajuste = r.grafica.series[1].ys
    sup = r.grafica.series[2].ys
    inf = r.grafica.series[3].ys
    assert all(u >= m >= l for u, m, l in zip(sup, ajuste, inf))
    # Oraculo OLS independiente (sumas explicitas, sin usar el motor)
    xs, ys = datos["x_datos"], datos["y_datos"]
    n = len(xs)
    xm = sum(xs) / n
    ym = sum(ys) / n
    b = sum((xs[i] - xm) * (ys[i] - ym) for i in range(n)) / sum(
        (x - xm) ** 2 for x in xs)
    a = ym - b * xm
    esperados = tuple(ys[i] - (a + b * xs[i]) for i in range(n))
    assert r.grafica.series[4].ys == pytest.approx(esperados)
    assert r.grafica.series[4].xs == tuple(xs)


def test_csv_de_grafica_con_metadatos():
    r = calcular({"operacion": "regresion_experimental",
                  "entrada": dict(muestras.MUESTRAS["regresion_experimental"])})
    texto = csv_de_grafica(r.grafica)
    assert "# serie: datos" in texto and "# serie: residuos" in texto
    assert "# x: x" in texto
    filas_datos = sum(1 for ln in texto.splitlines()
                      if ln and (ln[0].isdigit() or ln[0] == "-"))
    assert filas_datos == sum(len(s.xs) for s in r.grafica.series)


def _panel_regresion(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(1000, 760)
    panel.show()
    idx_bloque = panel.bloque_combo.findText(
        "Metrolog", Qt.MatchFlag.MatchContains)
    assert idx_bloque >= 0
    panel.bloque_combo.setCurrentIndex(idx_bloque)
    idx = panel.op_combo.findText("regresion_experimental")
    assert idx >= 0
    panel.op_combo.setCurrentIndex(idx)
    panel.cargar_muestra_actual()
    panel.ejecutar_calculo()
    qtbot.wait(80)
    return panel


def test_panel_incertidumbre_y_exportacion(qtbot, tmp_path):
    panel = _panel_regresion(qtbot)
    nombres_banda = [n for n, *_ in panel.grafica_banda.series]
    assert nombres_banda == ["datos", "ajuste", "ajuste +1σ", "ajuste -1σ"]
    nombres_res = [n for n, *_ in panel.grafica_residuos.series]
    assert nombres_res == ["residuos", "cero"]
    assert "residuos (observado" in panel.lbl_incert_desc.text()

    ruta_svg = str(tmp_path / "grafica.svg")
    assert panel._renderizar_grafica_a(ruta_svg, "svg")
    assert "<svg" in open(ruta_svg, encoding="utf-8").read()

    ruta_pdf = str(tmp_path / "grafica.pdf")
    assert panel._renderizar_grafica_a(ruta_pdf, "pdf")
    assert open(ruta_pdf, "rb").read(4) == b"%PDF"

    ruta_png = str(tmp_path / "grafica.png")
    assert panel._renderizar_grafica_a(ruta_png, "png")
    assert open(ruta_png, "rb").read(8) == b"\x89PNG\r\n\x1a\n"

    ruta_csv = str(tmp_path / "grafica.csv")
    assert panel._renderizar_grafica_a(ruta_csv, "csv")
    assert "# serie: residuos" in open(ruta_csv, encoding="utf-8").read()
    panel.deleteLater()