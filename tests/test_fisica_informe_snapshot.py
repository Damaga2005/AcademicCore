# SPDX-License-Identifier: MIT
"""VIS-006: informe completo (§9.15.6), snapshot de regresion visual
por huella de datos e indicadores de rendimiento (smoke con umbrales
generosos; medido en esta maquina: auditoria 261 ops ~1 s)."""

from __future__ import annotations

import time

from academic_core.domain.circuits.physics import audita_laboratorio_fisica, calcular, muestras
from academic_core.domain.circuits.physics.graficas import (
    grafica_xy,
    huella_grafica,
    informe_grafica_texto,
    muestrear,
    serie_xy,
)
from academic_core.ui import physics_lab as PL

# Golden masters de datos (fijados el 2026-12-22 al pasar la huella a 12 cifras): si cambian, revisar
# si el cambio en la grafica es intencionado. No prueban correccion
# fisica (eso es la matriz de validacion externa).
HUELLAS_DORADAS = {
    "oscilador_armonico_simple":
        "6ecdef4351c5d4b986686e3eecaf80358eebc9ee149011d42b5e18c37b019d9a",
    "regresion_experimental":
        "f75ef1c471f5c1b4fb11f3f8f3d35e707b713f3e1406086f11e2ac7a0a66a23b",
}


def test_huella_estable_y_sensible():
    g1 = grafica_xy([serie_xy("s", [0.0, 1.0], [0.0, 1.0])], "x", "y", "desc")
    g2 = grafica_xy([serie_xy("s", [0.0, 1.0], [0.0, 1.0])], "x", "y", "desc")
    g3 = grafica_xy([serie_xy("s", [0.0, 1.0], [0.0, 2.0])], "x", "y", "desc")
    assert huella_grafica(g1) == huella_grafica(g2)
    assert huella_grafica(g1) != huella_grafica(g3)
    assert len(huella_grafica(g1)) == 64


def test_snapshots_dorados_de_graficas_canonicas():
    for op, esperada in HUELLAS_DORADAS.items():
        r = calcular({"operacion": op, "entrada": dict(muestras.MUESTRAS[op])})
        assert r.ok and r.grafica is not None
        assert huella_grafica(r.grafica) == esperada, op


def test_huella_ignora_el_ultimo_bit_y_no_un_cambio_real():
    import math

    def huella(ys):
        return huella_grafica(grafica_xy([serie_xy("s", [0.0, 1.0, 2.0], ys)], "x", "y", "d"))

    base = [0.1, 6.1e-18, -0.1]
    otra_libm = [math.nextafter(0.1, 1.0), -6.1e-18, math.nextafter(-0.1, 0.0)]
    assert huella(base) == huella(otra_libm)
    assert huella(base) != huella([0.1, 1e-9, -0.1])
    assert huella(base) != huella([0.1 * (1 + 1e-9), 6.1e-18, -0.1])
    assert huella(base) != huella(base[:2])


def test_informe_texto_completo():
    g = grafica_xy([serie_xy("x(t)", [0.0, 1.0], [1.0, 0.0])],
                   "t (s)", "x (m)", "Posición frente al tiempo")
    texto = informe_grafica_texto(
        g, "oscilador_armonico_simple", "VERIFIED: energia",
        {"x (m)": "m"}, [("hipotesis_lineal", "cumplida")],
        fuente="Prueba VIS-006", version="registro de 261 operaciones")
    for fragmento in ("oscilador_armonico_simple", "Prueba VIS-006",
                      "registro de 261 operaciones", "## Figura",
                      "Posición frente al tiempo", "x(t): 2 puntos",
                      "hipotesis_lineal: cumplida", "VERIFIED: energia"):
        assert fragmento in texto, fragmento


def _panel_oscilador(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.resize(1000, 740)
    panel.show()
    panel.bloque_combo.setCurrentIndex(5)
    idx = panel.op_combo.findText("oscilador_armonico_simple")
    assert idx >= 0
    panel.op_combo.setCurrentIndex(idx)
    panel.cargar_muestra_actual()
    panel.ejecutar_calculo()
    qtbot.wait(80)
    return panel


def test_informe_html_con_figura_embebida(qtbot, tmp_path):
    panel = _panel_oscilador(qtbot)
    html_doc = panel._construir_informe_html()
    assert "oscilador_armonico_simple" in html_doc
    assert "data:image/png;base64," in html_doc
    assert "## Hipótesis" in html_doc
    from academic_core.domain.circuits.physics import OPERACIONES
    assert f"registro de {len(OPERACIONES)} operaciones" in html_doc
    ruta = str(tmp_path / "informe.html")
    assert panel._exportar_informe_a(ruta)
    contenido = open(ruta, encoding="utf-8").read()
    assert contenido.startswith("<!doctype html>")
    assert "data:image/png;base64," in contenido
    panel.deleteLater()


def test_rendimiento_muestreo_y_auditoria_smoke():
    t0 = time.perf_counter()
    xs, ys = muestrear(lambda x: x * x, 0.0, 10.0, 10000)
    assert time.perf_counter() - t0 < 2.0
    assert len(xs) == 10000
    del xs, ys
    import gc
    gc.collect()
    t0 = time.perf_counter()
    informe = audita_laboratorio_fisica()
    assert time.perf_counter() - t0 < 30.0  # cota de humo generosa bajo carga (referencia ~1 s en reposo)
    assert informe["certifica"] is True