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
    recomendar_operaciones,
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