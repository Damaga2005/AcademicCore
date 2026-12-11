# SPDX-License-Identifier: MIT
"""Asistente de enunciado de Fisica: recomendador de operacion + borrador de datos.

Casos nombrados acotados (rio, pendulo de Huygens, ciclo Otto, efecto
fotoelectrico, RC, pozo de Schrodinger) y bordes: texto vacio, texto sin
coincidencias, datos insuficientes (no inventa) y panel Qt real.
"""

from __future__ import annotations

import json

import pytest

from academic_core.domain.circuits.physics import calcular, muestras
from academic_core.domain.circuits.physics.enunciado import (
    extraer_datos,
    proponer_borrador,
    proponer_borrador_apartados,
    recomendar_operaciones,
    recomendar_por_apartados,
)
from academic_core.ui import physics_lab as PL

TEXTO_SCHRODINGER = (
    "Pozo infinito: masa de la partícula 9,1093837015e-31 kg, ancho del pozo 1 nm, "
    "nivel n=2, altura de la barrera 4 eV, energía de la partícula 1,5 eV "
    "y ancho de la barrera 0,3 nm."
)


def test_recomienda_cruce_del_rio():
    b = proponer_borrador(
        "Una barca cruza el río Ebro con una corriente. La barca va más "
        "rápido en el agua que la corriente respecto a la orilla."
    )
    assert b.operacion == "cruce_rio_relativo"


def test_recomienda_pendulo_de_huygens():
    b = proponer_borrador(
        "Un péndulo vertical se suelta desde 90 grados sin velocidad "
        "inicial. Calcula la tensión en el punto más bajo."
    )
    assert b.operacion == "pendulo_vertical_huygens"


def test_recomienda_ciclo_otto():
    b = proponer_borrador(
        "Ciclo Otto de un motor de explosión con relación de compresión 8: "
        "calcula presiones, temperaturas y rendimiento."
    )
    assert b.operacion == "ciclo_otto"


def test_recomienda_efecto_fotoelectrico():
    b = proponer_borrador(
        "En el efecto fotoeléctrico se ilumina un metal con luz monocromática "
        "y se mide la energía cinética de los electrones emitidos."
    )
    assert b.operacion == "calculadora_efecte_fotoelectric_compton"


def test_recomienda_circuito_rc():
    b = proponer_borrador(
        "Un circuito RC se carga a través de una resistencia desde una "
        "fuente continua. Calcula la corriente en función del tiempo."
    )
    assert b.operacion == "transitori_circuit_rc_carrega_descarrega"


def test_texto_vacio_o_sin_coincidencias_sin_sugerencia():
    for texto in ("", "   ", "xyz qqq wwww zzz"):
        b = proponer_borrador(texto)
        assert b.operacion is None
        assert b.candidatos == ()


def test_recomendar_respeta_limite_y_explica_terminos():
    sug = recomendar_operaciones("Un péndulo vertical con un oscilador armónico", limite=2)
    assert 1 <= len(sug) <= 2
    assert sug[0].operacion == "pendulo_vertical_huygens"
    assert sug[0].terminos


def test_extraccion_schrodinger_completa_y_calcula():
    b = proponer_borrador(TEXTO_SCHRODINGER)
    assert b.operacion == "calculadora_schrodinger_pou_i_tunel"
    assert b.faltantes == ()
    assert b.sin_asignar == ()
    assert b.entrada_extraida["ancho_pozo_nm"] == pytest.approx(1.0)
    assert b.entrada_extraida["ancho_barrera_nm"] == pytest.approx(0.3)
    assert b.entrada_extraida["nivel_n"] == 2
    assert b.entrada_extraida["e_particula_ev"] == pytest.approx(1.5)
    assert b.entrada_extraida["v0_barrera_ev"] == pytest.approx(4.0)
    assert b.entrada_extraida["masa_particula_kg"] == pytest.approx(9.1093837015e-31, rel=1e-9)
    res = calcular({"operacion": b.operacion, "entrada": b.entrada_extraida})
    assert res.ok


def test_extraccion_no_inventa_datos():
    b = proponer_borrador("Un oscilador armónico simple")
    assert b.operacion == "oscilador_armonico_simple"
    assert b.entrada_extraida == {}
    assert set(b.faltantes) == set(muestras.MUESTRAS["oscilador_armonico_simple"])


def test_extraccion_deja_sin_asignar_lo_ambiguo():
    ext = extraer_datos(
        "Pozo infinito: ancho del pozo 1 nm y un valor suelto 42 sin nombre.",
        "calculadora_schrodinger_pou_i_tunel",
    )
    assert ext.entrada["ancho_pozo_nm"] == pytest.approx(1.0)
    assert any(s.startswith("42") for s in ext.sin_asignar)
    assert "masa_particula_kg" in ext.faltantes


def test_panel_sugiere_y_prerrellena_desde_el_enunciado(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.editor_enunciado.setPlainText(
        "Un péndulo vertical se suelta desde 90 grados sin velocidad inicial."
    )
    panel.btn_sugerir_enunciado.click()
    assert panel.op_combo.currentText() == "pendulo_vertical_huygens"
    assert "pendulo_vertical_huygens" in panel.lbl_sello.text()
    entrada = json.loads(panel.editor_entrada.toPlainText())
    assert set(entrada) == set(muestras.MUESTRAS["pendulo_vertical_huygens"])
    panel.deleteLater()


def test_recomienda_en_ingles_muelle_y_masa():
    b = proponer_borrador(
        "A mass of 0.5 kg attached to a spring oscillates freely. "
        "Find the period and the frequency."
    )
    assert b.operacion == "oscilador_armonico_simple"
    assert b.entrada_extraida["m"] == pytest.approx(0.5)


def test_recomienda_en_catala_pendol():
    b = proponer_borrador(
        "Un pèndol vertical es deixa anar des de 90 graus sense velocitat "
        "inicial. Calcula la tensió en el punt més baix."
    )
    assert b.operacion == "pendulo_vertical_huygens"


def test_extrae_numeros_en_palabras():
    ext = extraer_datos(
        "Un oscilador armónico simple tiene una masa de dos kg y una "
        "velocidad máxima de tres m/s.",
        "oscilador_armonico_simple",
    )
    assert ext.entrada["m"] == pytest.approx(2.0)
    assert ext.entrada["v0"] == pytest.approx(3.0)


def test_extrae_grados_centigrados_y_litros():
    b = proponer_borrador(
        "Un gas ideal ocupa 10 litros a 27 grados centígrados y se "
        "expande isotérmicamente."
    )
    assert b.operacion == "gas_ideal_estado"
    assert b.entrada_extraida["V"] == pytest.approx(0.01)
    assert b.entrada_extraida["T"] == pytest.approx(300.15)


def test_extrae_fraccion():
    ext = extraer_datos(
        "La velocidad máxima es de 3/4 m/s en un oscilador armónico.",
        "oscilador_armonico_simple",
    )
    assert ext.entrada["v0"] == pytest.approx(0.75)


def test_periodo_no_se_asigna_a_omega():
    ext = extraer_datos(
        "Movimiento circular: radio 0,5 m y periodo 2 s.",
        "calculadora_moviment_circular_mcu_mcua",
    )
    assert ext.entrada["radio_m"] == pytest.approx(0.5)
    assert ext.entrada["t"] == pytest.approx(2.0)
    assert "omega0_rad_s" in ext.faltantes


def test_siglas_mas_extrae_m_y_v0():
    ext = extraer_datos("MAS: m=2 kg, v0=4 m/s.", "oscilador_armonico_simple")
    assert ext.entrada["m"] == pytest.approx(2.0)
    assert ext.entrada["v0"] == pytest.approx(4.0)


def test_recomendar_por_apartados():
    b = proponer_borrador(
        "(a) Calcula el centro de masas de las tres partículas. "
        "(b) Calcula el ciclo Otto con relación de compresión 8."
    )
    apartados = {lab: sug.operacion for lab, sug in b.apartados if sug}
    assert apartados == {"a": "centro_de_masas_discreto", "b": "ciclo_otto"}


def test_panel_muestra_apartados_en_el_estado(qtbot):
    panel = PL.PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.editor_enunciado.setPlainText(
        "(a) Calcula el centro de masas de las tres partículas. "
        "(b) Calcula el ciclo Otto con relación de compresión 8."
    )
    panel.btn_sugerir_enunciado.click()
    assert "apartados:" in panel.lbl_sello.text()
    assert "centro_de_masas_discreto" in panel.lbl_sello.text()
    panel.deleteLater()


def test_extrae_notacion_cientifica():
    ext = extraer_datos(
        "Un oscilador armónico tiene una masa de 2x10^3 kg y una velocidad "
        "máxima de 3x10^2 m/s.",
        "oscilador_armonico_simple",
    )
    assert ext.entrada["m"] == pytest.approx(2000.0)
    assert ext.entrada["v0"] == pytest.approx(300.0)


def test_extrae_miles_con_punto():
    ext = extraer_datos(
        "Un oscilador armónico simple tiene una masa de 1.500 kg y una "
        "velocidad máxima de 4 m/s.",
        "oscilador_armonico_simple",
    )
    assert ext.entrada["m"] == pytest.approx(1500.0)


def test_extrae_pi_sobre_tres_con_simbolos_griegos():
    ext = extraer_datos(
        "Movimiento circular con ω = 8 rad/s y θ = π/3 rad.",
        "calculadora_moviment_circular_mcu_mcua",
    )
    assert ext.entrada["omega0_rad_s"] == pytest.approx(8.0)
    assert ext.entrada["theta0_deg"] == pytest.approx(60.0)
    assert not any(s.startswith("3 ") for s in ext.sin_asignar)


def test_selector_modo_mcua_desde_el_texto():
    b = proponer_borrador(
        "Movimiento circular uniformemente acelerado: radio 0,5 m, "
        "velocidad angular inicial 2 rad/s y aceleración angular "
        "1,5 rad/s2. Halla el ángulo en t = 3 s."
    )
    assert b.operacion == "calculadora_moviment_circular_mcu_mcua"
    assert b.entrada_extraida["modo"] == "mcua"
    assert "modo" not in b.faltantes


def test_dos_masas_con_subindices_sin_ruido():
    b = proponer_borrador(
        "Dos cuerpos de masas m1 = 2 kg y m2 = 3 kg unidos por un muelle. "
        "Calcula la frecuencia de oscilación."
    )
    assert b.operacion == "masa_reducida_y_dos_cuerpos"
    assert b.entrada_extraida["m1"] == pytest.approx(2.0)
    assert b.entrada_extraida["m2"] == pytest.approx(3.0)
    assert b.sin_asignar == ()


def test_apartados_numericos_y_borrador_por_apartado():
    texto = (
        "1) Calcula el centro de masas de las tres partículas. "
        "2) Halla el rendimiento del ciclo Otto con relación de compresión 8."
    )
    apartados = {
        lab: sug.operacion for lab, sug in recomendar_por_apartados(texto) if sug
    }
    assert apartados == {"1": "centro_de_masas_discreto", "2": "ciclo_otto"}
    borradores = dict(proponer_borrador_apartados(texto))
    assert borradores["2"].entrada_extraida["r"] == pytest.approx(8.0)


def test_conceptual_radio_variable():
    b = proponer_borrador(
        "Una patinadora gira sin rozamiento y acerca los brazos al cuerpo "
        "reduciendo el radio de giro. ¿Qué pasa con su velocidad angular?"
    )
    assert b.operacion == "rotacion_radio_variable"