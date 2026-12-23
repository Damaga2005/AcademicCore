"""Corrector de desarrollos: primer error propio, arrastre, signo, factor, redondeo y aritmética."""

import pytest

from academic_core.domain.circuits.physics.corrector_procedimiento import (
    corregir_procedimiento, plantilla,
)
from academic_core.errors import AcademicCoreError

OP = "ciclo_carnot"


@pytest.fixture(scope="module")
def datos():
    from academic_core.domain.circuits.physics.muestras import MUESTRAS

    return dict(MUESTRAS[OP])


@pytest.fixture(scope="module")
def buenos(datos):
    from academic_core.domain.circuits.physics.corrector_procedimiento import _referencia

    return {p["nombre"]: p["valor"] for p in _referencia(OP, datos)}


def _resp(valores):
    return [{"nombre": k, "valor": v} for k, v in valores.items()]


def test_plantilla_no_revela_valores(datos):
    pasos = plantilla(OP, datos)
    assert pasos and all(p["valor"] is None and set(p) == {"nombre", "valor"} for p in pasos)


def test_todo_bien(datos, buenos):
    res = corregir_procedimiento(OP, datos, _resp(buenos))
    assert res.veredicto == "correcto" and not res.primer_error and not res.omitidos


@pytest.mark.parametrize("factor, categoria", [(-1.0, "signo"), (2.0, "factor"), (1.008, "redondeo"),
                                               (1000.0, "factor"), (1e5, "orden_de_magnitud"), (1.3, "valor")])
def test_clases_de_error(datos, buenos, factor, categoria):
    res = corregir_procedimiento(OP, datos, _resp({**buenos, "eta_carnot": buenos["eta_carnot"] * factor}))
    assert next(p for p in res.pasos if p.nombre == "eta_carnot").categoria == categoria


def test_el_arrastre_no_cuenta_como_error_propio(datos, buenos):
    qh = buenos["QH"] * 1.5
    trabajo = -(qh + buenos["QC"])
    res = corregir_procedimiento(OP, datos, _resp({"QH": qh, "W_neto": trabajo, "trabajo_util": abs(trabajo)}))
    assert res.primer_error == "QH" and res.veredicto == "parcial"
    assert [p.categoria for p in res.pasos[1:]] == ["arrastre", "arrastre"]


def test_error_de_calculo_frente_a_la_expresion_propia(datos, buenos):
    respuesta = [{"nombre": "eta_carnot", "valor": 0.9, "expresion": "1 - TC/TH"}]
    res = corregir_procedimiento(OP, datos, respuesta)
    assert res.pasos[0].categoria == "aritmetico" and res.veredicto == "incorrecto"


@pytest.mark.parametrize("expresion", ["__import__('os')", "TC.real", "[1]*10**9", "9**9**9"])
def test_expresiones_peligrosas_no_se_ejecutan(datos, expresion):
    res = corregir_procedimiento(OP, datos, [{"nombre": "eta_carnot", "valor": 1.7, "expresion": expresion}])
    assert "no se puede evaluar" in res.pasos[0].mensaje


def test_entradas_invalidas(datos):
    with pytest.raises(AcademicCoreError):
        corregir_procedimiento(OP, datos, "texto libre")
    with pytest.raises(AcademicCoreError):
        corregir_procedimiento("no_existe", datos, [])


def test_la_pestana_corrige_sobre_lo_escrito(qtbot):
    from academic_core.ui.physics_lab import PhysicsLabPanel

    panel = PhysicsLabPanel()
    qtbot.addWidget(panel)
    panel.abrir_operacion("ciclo_carnot")
    corrector = panel.panel_corrector
    corrector.crear_plantilla()
    assert "η carnot = " in corrector.editor.toPlainText()
    corrector.editor.setPlainText("QH = n R TH log10(2) = 1501,6 J")
    corrector.corregir()
    informe = corrector.informe.toPlainText()
    assert "log10" in informe and "Veredicto:" in informe


def test_el_evaluador_rechaza_lo_que_no_es_una_expresion_del_motor():
    from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar

    for mala in ("__import__('os')", "open('x')", "x.__class__"):
        with pytest.raises((NameError, ValueError)):
            evaluar(mala, {"x": 1.0})
