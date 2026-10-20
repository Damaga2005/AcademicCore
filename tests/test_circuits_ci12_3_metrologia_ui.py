# SPDX-License-Identifier: MIT
"""CI-12.3: la GUM con pasos en la interfaz.

El dominio ya está probado (`test_circuits_ci12_3_metrologia.py`). Aquí se
comprueba lo propio de la vista: que el diálogo **llama al dominio y muestra
su resultado** (no recalcula), que el balance se llena, que el Monte Carlo se
dispara, que la calculadora de tolerancias responde y que una entrada
inválida **se declara** en vez de romper la ventana.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _dialogo(qtbot):
    from academic_core.ui.metrology import MetrologyDialog
    dlg = MetrologyDialog()
    qtbot.addWidget(dlg)
    return dlg


def _modelo_resistencia(dlg):
    dlg.edit_magnitud.setText("R")
    dlg.edit_ecuacion.setText("V/I")
    dlg.edit_unidad.setText("ohm")
    dlg.anadir_entrada("V", "10", "0.05", "B", "rectangular", "", "V")
    dlg.anadir_entrada("I", "0.020", "0.0002", "B", "rectangular", "", "A")


def test_el_dialogo_tiene_los_cinco_pasos(qtbot):
    dlg = _dialogo(qtbot)
    titulos = [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())]
    assert titulos == ["1. Modelo", "2. Balance", "3. Resultado",
                       "4. Monte Carlo", "5. Tolerancias"]


def test_el_calculo_muestra_el_resultado_del_dominio(qtbot):
    dlg = _dialogo(qtbot)
    _modelo_resistencia(dlg)
    dlg.calcular()
    assert dlg.ultimo_resultado is not None
    texto = dlg.texto_resultado.toPlainText()
    assert "u_c" in texto and "U (incertidumbre expandida)" in texto
    # El valor que sale es el del motor, no uno redondado en la vista.
    assert str(dlg.ultimo_resultado.combined_standard_uncertainty) in texto


def test_el_balance_se_llena_con_la_dominancia(qtbot):
    dlg = _dialogo(qtbot)
    _modelo_resistencia(dlg)
    dlg.calcular()
    assert dlg.tabla_balance.rowCount() == 2
    # Con V = 10 ± 0,05 e I = 0,02 ± 0,0002, manda la corriente (el 80 %).
    assert "I" in dlg.etiqueta_dominancia.text()


def test_el_monte_carlo_verifica_el_gum(qtbot):
    dlg = _dialogo(qtbot)
    _modelo_resistencia(dlg)
    dlg.calcular()
    dlg.caja_muestras.setValue(2000)
    dlg.simular()
    assert dlg.ultimo_montecarlo is not None
    texto = dlg.texto_montecarlo.toPlainText()
    assert "u_MC" in texto and "Veredicto" in texto


def test_el_monte_carlo_sin_gum_avisa_en_lugar_de_fallar(qtbot):
    dlg = _dialogo(qtbot)
    dlg.simular()
    assert dlg.ultimo_montecarlo is None
    assert "primero hay que calcular" in dlg.texto_montecarlo.toPlainText()


def test_la_calculadora_de_tolerancias_responde(qtbot):
    dlg = _dialogo(qtbot)
    tabla = dlg.tabla_tolerancias
    tabla.insertRow(0)
    from PySide6.QtWidgets import QTableWidgetItem
    for columna, texto in enumerate(("R1", "10", "0.1", "1", "uniforme")):
        tabla.setItem(0, columna, QTableWidgetItem(texto))
    dlg.edit_limite.setText("10.2")
    dlg.calcular_tolerancias()
    assert dlg.ultimo_tolerancias is not None
    texto = dlg.texto_tolerancias.toPlainText()
    assert "Peor caso" in texto and "RSS" in texto and "Rendimiento" in texto


def test_una_entrada_invalida_se_declara_sin_romper(qtbot):
    dlg = _dialogo(qtbot)
    dlg.anadir_entrada("V", "no-es-un-numero", "0.05", "B", "rectangular", "", "V")
    dlg.calcular()
    assert dlg.ultimo_resultado is None
    assert "no son válidas" in dlg.texto_resultado.toPlainText()


def test_una_distribucion_desconocida_se_declara(qtbot):
    dlg = _dialogo(qtbot)
    dlg.anadir_entrada("V", "10", "0.05", "B", "gaussiana-de-jueves", "", "V")
    dlg.calcular()
    assert dlg.ultimo_resultado is None
    assert "distribución desconocida" in dlg.texto_resultado.toPlainText()


def test_el_tipo_a_pide_sus_grados_de_libertad(qtbot):
    dlg = _dialogo(qtbot)
    dlg.anadir_entrada("V", "10", "0.05", "A", "normal", "", "V")
    dlg.calcular()
    assert dlg.ultimo_resultado is None
    assert "grados de libertad" in dlg.texto_resultado.toPlainText()


def test_el_panel_tiene_el_boton_de_la_gum(qtbot, tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    from academic_core.ui.engineering import EngineeringPanel
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    assert panel.btn_gum.text().startswith("Incertidumbre")
    assert panel.btn_gum.toolTip()
