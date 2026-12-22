"""Catálogo de fórmulas, desarrollo paso a paso, errores legibles y pestaña «Fórmulas»."""

import pytest

from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar
from academic_core.domain.circuits.physics import formulas
from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.errors import AcademicCoreError


def test_todas_las_operaciones_tienen_formula_y_bloque():
    en_menu = [op for _, ops in BLOQUES_FISICA for op in ops]
    assert sorted(en_menu) == sorted(OPERACIONES)
    assert set(formulas.FORMULAS) == set(OPERACIONES)
    assert all(formulas.FORMULAS[op] for op in OPERACIONES)
    assert len(formulas.catalogo()) == len(OPERACIONES)


def test_filtrar_por_texto_bloque_y_area():
    assert any("oscilador" in e.operacion for e in formulas.filtrar("OSCILADOR"))
    assert formulas.filtrar("oscilación") == formulas.filtrar("oscilacion")
    bloque = formulas.bloques()[0]
    assert {e.bloque for e in formulas.filtrar(bloque=bloque)} == {bloque}
    area = formulas.areas()[0]
    assert {e.area for e in formulas.filtrar(area=area)} == {area}
    assert formulas.filtrar("zzzz-no-existe") == ()


@pytest.mark.parametrize("op", sorted(MUESTRAS))
def test_desarrollo_conserva_los_pasos_del_motor_y_anade_los_suyos(op):
    res = calcular({"operacion": op, "entrada": MUESTRAS[op]})
    reglas = [p.rule for p in res.desarrollo().steps]
    motor = [p.rule for p in res.traza.steps]
    cabecera = ["fisica.guia.datos", "fisica.guia.formula"] if res.entrada else ["fisica.guia.formula"]
    assert reglas[:len(cabecera)] == cabecera
    assert reglas[len(cabecera):len(cabecera) + len(motor)] == motor
    assert reglas[-2:] == ["fisica.guia.resultados", "fisica.guia.comprobacion"]


def test_un_fallo_interno_sale_como_rechazo_legible(monkeypatch):
    def rota(entrada, traza):
        return 1 / 0

    monkeypatch.setitem(OPERACIONES, "_rota", rota)
    with pytest.raises(AcademicCoreError, match="«_rota».*división por cero"):
        calcular({"operacion": "_rota", "entrada": {}})


def test_la_pestana_filtra_y_abre_la_operacion(qtbot):
    from academic_core.ui.physics_lab import PhysicsLabPanel

    panel = PhysicsLabPanel()
    qtbot.addWidget(panel)
    vista = panel.panel_formulas
    vista.buscar.setText("kepler")
    assert vista.lista.count() > 0
    vista.lista.setCurrentRow(0)
    op = vista.operacion_actual()
    vista.boton_abrir.click()
    assert panel.op_combo.currentText() == op


@pytest.mark.parametrize("op", sorted(MUESTRAS))
def test_cada_operacion_muestra_sustituciones_que_cuadran(op):
    from academic_core.domain.circuits.mathlab.trace import Trace
    from academic_core.domain.circuits.physics import sustituciones
    from academic_core.domain.circuits.physics.contrato import normalizar_entradas

    pasos = sustituciones.pasos(OPERACIONES[op], normalizar_entradas(dict(MUESTRAS[op])), Trace())
    assert pasos, op
    for paso in pasos:
        if not paso["latex"]:
            continue
        ambito = {**paso["ambito"], **{k: v for k, v in paso["antes"].items() if k.isidentifier()}}
        assert eval(paso["expresion"], ambito) == pytest.approx(paso["valor"], rel=1e-12, nan_ok=True)
        # el intérprete sin eval que usa el corrector da lo mismo
        assert evaluar(paso["expresion"], ambito) == pytest.approx(paso["valor"], rel=1e-12, nan_ok=True)
