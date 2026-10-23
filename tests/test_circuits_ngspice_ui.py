# SPDX-License-Identifier: MIT
"""CI-5: «Punto de trabajo» — el motor nuevo y el contraste con ngspice.

El motor exacto (MNA) manda; ngspice es una implementación independiente que se
**compara**, nunca se copia. La prueba corre con ngspice de verdad donde esté
instalado y, donde no, comprueba que degrada a ``unavailable`` sin fallar.
"""

from __future__ import annotations

import os
from decimal import Decimal
from fractions import Fraction

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _div():
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("2 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("4 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _panel(qtbot, core, circuit):
    from academic_core.ui.engineering import EngineeringPanel
    if core.engineering.repo.get_project("P") is None:
        core.engineering.create_project("P")
    core.engineering.repo.save_circuit("P", circuit)
    panel = EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.resize(1300, 800)
    panel.show()
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    panel.circuits.setCurrentRow(0)
    return panel


# ---------------------------------------------------------------------------
# El adaptador de tensiones y el oráculo
# ---------------------------------------------------------------------------

def test_nodos_de_solucion_adaptan_las_tensiones():
    from academic_core.application import oracle
    from academic_core.domain.engineering.circuits.metodo_comun import SolucionDC
    sol = SolucionDC(tensiones={"0": Fraction(0), "a": Fraction(12),
                                "b": Fraction(3, 2)})
    nodos = {n.node: n.voltage.to_base() for n in oracle.nodos_de_solucion(sol)}
    assert nodos["a"] == Decimal(12)
    assert nodos["b"] == Decimal("1.5")


def test_compare_op_dice_no_comparable_sin_equivalente_fiel():
    from academic_core.application import oracle
    from academic_core.domain.engineering.circuit import Circuit, Component
    from academic_core.domain.engineering.units import parse_quantity as q
    c = Circuit("oa")  # el op-amp ideal no tiene SPICE fiel: se dice, no se aproxima
    c.add(Component("O1", "O", q("100000"), {"+": "a", "-": "b", "o": "c"}))
    v = oracle.compare_op(c, [], None)
    assert v.status == "unsupported" and "O" in v.detail


# ---------------------------------------------------------------------------
# El servicio: el motor nuevo + el veredicto de ngspice
# ---------------------------------------------------------------------------

def test_contraste_ngspice_da_el_punto_de_trabajo_y_el_veredicto(core):
    core.engineering.create_project("P")
    core.engineering.save_circuit("P", _div())
    informe, veredicto = core.engineering.contraste_ngspice("P", "div")
    assert informe.solucion.tensiones["in"] == Fraction(12)
    assert informe.solucion.tensiones["out"] == Fraction(8)
    assert "V(out) = 8" in informe.texto()
    from academic_core.infrastructure.ngspice import NgSpiceBackend
    if NgSpiceBackend("").detect().available:
        assert veredicto.status == "match", veredicto
        assert veredicto.version
    else:
        assert veredicto.status == "unavailable"


# ---------------------------------------------------------------------------
# El veredicto en una línea y el diálogo
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("estado,fragmento", [
    ("match", "coincide"), ("differs", "DIFIERE"),
    ("unavailable", "no está instalado"), ("unsupported", "no comparable"),
])
def test_linea_veredicto(estado, fragmento):
    from academic_core.application.oracle import OracleView
    from academic_core.ui.oracle import linea_veredicto
    assert fragmento in linea_veredicto(OracleView(estado, "detalle", "47", 1, "0.0"))


def test_el_dialogo_muestra_el_informe_y_el_veredicto(qtbot):
    from academic_core.application.oracle import OracleView
    from academic_core.ui.oracle import OracleDialog

    class _Informe:
        def texto(self):
            return "objetivo: DC_OP · método: SERIE_PARALELO\n  V(out) = 8"

    dlg = OracleDialog(None, _Informe(), OracleView("match", "2 nodos", "47", 2, "0"))
    qtbot.addWidget(dlg)
    t = dlg.text.toPlainText()
    assert "V(out) = 8" in t and "coincide" in t
    assert dlg.seal.property("state") == "SUCCESS"


def test_el_dialogo_marca_el_sello_en_rojo_si_difiere(qtbot):
    from academic_core.application.oracle import OracleView
    from academic_core.ui.oracle import OracleDialog

    class _Informe:
        def texto(self):
            return "objetivo: DC_OP"

    dlg = OracleDialog(None, _Informe(), OracleView("differs", "difieren en: out", "47", 1, "0.5"))
    qtbot.addWidget(dlg)
    assert dlg.seal.property("state") == "ERROR"
    assert "out" in dlg.text.toPlainText()


# ---------------------------------------------------------------------------
# El panel
# ---------------------------------------------------------------------------

def test_el_panel_abre_el_punto_de_trabajo(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    abierto = {}

    class _Falso:
        def __init__(self, parent, informe, veredicto):
            abierto["informe"], abierto["veredicto"] = informe, veredicto

        def exec(self):
            return 0

    monkeypatch.setattr("academic_core.ui.engineering.OracleDialog", _Falso)
    panel._contrastar_ngspice()
    assert abierto["informe"].solucion.tensiones["out"] == Fraction(8)
    assert abierto["veredicto"].status in {"match", "unavailable"}


def test_el_panel_muestra_el_error_si_el_motor_falla(qtbot, core, monkeypatch):
    panel = _panel(qtbot, core, _div())
    errores = []

    def _revienta(*_a, **_k):
        raise ValueError("el nudo 0 no está")

    monkeypatch.setattr(panel.eng, "contraste_ngspice", _revienta)
    monkeypatch.setattr("academic_core.ui.engineering.show_ui_error",
                        lambda *a, **k: errores.append(a))
    monkeypatch.setattr("academic_core.ui.engineering.OracleDialog",
                        lambda *a, **k: pytest.fail("no debía abrir el diálogo"))
    panel._contrastar_ngspice()
    assert errores


def test_el_boton_pide_circuito(qtbot, core):
    panel = _panel(qtbot, core, _div())
    assert panel.btn_oracle.isEnabled()
    panel.circuit_name = None
    panel._sync_actions()
    assert not panel.btn_oracle.isEnabled()
