# SPDX-License-Identifier: MIT
"""CI-4 ola 11 (§7.2): buses (`A[3:0]`) — dominio, DRC y lienzo.

En el modelo canónico (P8) la conexión *es* el nombre de red, así que un bus no
se declara aparte: se **deduce** de las redes `A[3]`, `A[2]`, … El módulo
`circuits/buses` reconoce esos nombres, los agrupa y denuncia los huecos; el DRC
lo asume como aviso y el lienzo pinta cada línea del bus más gruesa con su
etiqueta `A[3:0]` y resalta el bus entero al pasar el ratón. La mitad son casos
malos (nombres que *no* son miembros, buses con hueco, sin buses).
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def comp(ref, tipo, valor, pines, md=None):
    from academic_core.domain.engineering.circuit import Component
    from academic_core.domain.engineering.units import parse_quantity as q
    return Component(ref, tipo, q(valor) if valor else None, pines, {},
                     md or {})


def circuito_bus(indices, base="A"):
    """Un divisor por cada línea `base[i]`, todas a tierra salvo la primera."""
    from academic_core.domain.engineering.circuit import Circuit
    c = Circuit("bus")
    for n, i in enumerate(indices):
        c.add(comp(f"R{n + 1}", "R", "1 kohm",
                   {"1": f"{base}[{i}]", "2": "0"}, {"x": 8 * n, "y": 0}))
    c.add(comp("V1", "V", "5 V",
               {"+": f"{base}[{indices[0]}]", "-": "0"}, {"x": -8, "y": 0}))
    return c


# ---------------------------------------------------------------------------
# Nombres: qué es un miembro de bus y qué no
# ---------------------------------------------------------------------------

def test_reconoce_miembros_de_bus():
    from academic_core.domain.engineering.circuits import buses as B
    assert B.es_nombre_de_bus("A[3]")
    assert B.es_nombre_de_bus("bus_lento[0]")
    assert B.descompone("A[3]") == ("A", 3)
    assert B.descompone("D[12]") == ("D", 12)


def test_no_son_miembros_los_nombres_normales_ni_el_rango():
    from academic_core.domain.engineering.circuits import buses as B
    for texto in ("A", "n1", "0", "A[3:0]", "A[]", "A[x]", "1A[3]", "A[03]",
                  "A[3]x"):
        assert not B.es_nombre_de_bus(texto), texto
        assert B.descompone(texto) is None, texto


def test_miembro_es_canonico():
    from academic_core.domain.engineering.circuits import buses as B
    assert B.miembro("A", 3) == "A[3]"
    assert B.descompone(B.miembro("A", 3)) == ("A", 3)


# ---------------------------------------------------------------------------
# Agrupación: `buses_de` deduce el rango de los índices presentes
# ---------------------------------------------------------------------------

def test_buses_de_agrupa_por_base_y_deduce_el_rango():
    from academic_core.domain.engineering.circuits import buses as B
    buses = B.buses_de(["A[0]", "A[2]", "A[3]", "B[1]", "n1", "0"])
    assert set(buses) == {"A", "B"}
    a = buses["A"]
    assert (a.msb, a.lsb, a.ancho) == (3, 0, 4)
    assert a.presentes == (3, 2, 0)
    assert a.etiqueta == "A[3:0]"
    assert buses["B"].etiqueta == "B[1]"      # un bus de una sola línea


def test_sin_buses_devuelve_vacio():
    from academic_core.domain.engineering.circuits import buses as B
    assert B.buses_de(["in", "out", "0", "GND"]) == {}


def test_completa_y_faltan():
    from academic_core.domain.engineering.circuits import buses as B
    entero = B.buses_de(["A[0]", "A[1]", "A[2]", "A[3]"])["A"]
    assert entero.completa and entero.faltan == ()
    roto = B.buses_de(["A[0]", "A[3]"])["A"]
    assert not roto.completa and roto.faltan == (2, 1)


def test_contiene():
    from academic_core.domain.engineering.circuits import buses as B
    a = B.buses_de(["A[0]", "A[3]"])["A"]
    assert a.contiene("A[2]") and not a.contiene("A[4]")
    assert not a.contiene("B[0]") and not a.contiene("A")


# ---------------------------------------------------------------------------
# Hallazgos: un hueco en el bus se denuncia
# ---------------------------------------------------------------------------

def test_revisa_buses_denuncia_el_hueco():
    from academic_core.domain.engineering.circuits import buses as B
    (cod, ref, motivo), = B.revisa_buses(["A[0]", "A[2]", "A[3]"])
    assert cod == "SCHEMATIC_BUS_GAP" and ref == "A[3:0]"
    assert "A[1]" in motivo


def test_comprueba_buses_en_texto_y_sin_bus_no_hay_nada():
    from academic_core.domain.engineering.circuits import buses as B
    (linea,) = B.comprueba_buses(["A[0]", "A[2]"])
    assert linea.startswith("SCHEMATIC_BUS_GAP: A[2:0]:")
    assert B.comprueba_buses(["A[0]", "A[1]"]) == []


def test_el_drc_avisa_del_bus_incompleto():
    from academic_core.domain.engineering.circuits import editor as E
    hallazgos = E.drc(circuito_bus([0, 2, 3]))
    hueco = [h for h in hallazgos if h.codigo == "SCHEMATIC_BUS_GAP"]
    assert len(hueco) == 1
    h = hueco[0]
    assert h.severidad == "aviso" and h.ref == "A[3:0]" and "A[1]" in h.motivo


def test_el_drc_no_avisa_si_el_bus_esta_completo():
    from academic_core.domain.engineering.circuits import editor as E
    codigos = [h.codigo for h in E.drc(circuito_bus([0, 1, 2, 3]))]
    assert "SCHEMATIC_BUS_GAP" not in codigos


# ---------------------------------------------------------------------------
# Aplicación: los buses salen del propio netlist
# ---------------------------------------------------------------------------

def test_la_aplicacion_deduce_los_buses_del_circuito():
    from academic_core.application import schematic as S
    buses = S.buses_de(circuito_bus([0, 1, 2, 3]))
    assert set(buses) == {"A"} and buses["A"].etiqueta == "A[3:0]"


def test_base_de_bus_por_red():
    from academic_core.application import schematic as S
    assert S.base_de_bus("A[2]") == "A"
    assert S.base_de_bus("n1") is None and S.base_de_bus("0") is None


# ---------------------------------------------------------------------------
# Lienzo: cada línea se pinta como bus y el resaltado abarca el bus entero
# ---------------------------------------------------------------------------

@pytest.fixture()
def core(tmp_path):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def _view(qtbot, circuit):
    from PySide6.QtCore import QPointF
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(700, 500)
    v.show()
    v.set_circuit(circuit)
    v._auto_fit, v._zoom = False, 1.0
    v._pan = QPointF(v.width() / 2, v.height() / 2)
    return v


def test_hovering_a_bus_line_reports_the_line_and_its_bus(qtbot, core):
    from academic_core.application import schematic as S
    v = _view(qtbot, circuito_bus([0, 1, 2, 3]))
    v._hover_pin = ("R2", "1")
    assert v._net_hover() == "A[1]"
    assert S.base_de_bus(v._net_hover()) == "A"


def test_el_bus_se_pinta_y_el_resaltado_lo_cambia(qtbot, core):
    v = _view(qtbot, circuito_bus([0, 1, 2, 3]))
    limpio = v.grab().toImage()
    v._hover_pin = ("R3", "1")             # toda la línea `A[2]` en acento
    caliente = v.grab().toImage()
    assert caliente != limpio
