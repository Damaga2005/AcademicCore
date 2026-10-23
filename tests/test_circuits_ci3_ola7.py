# SPDX-License-Identifier: MIT
"""CI-3 ola 7: las dos capas que faltaban — **L10 (ruido)** y **L12 (anotaciones)**.

La ola 5 y la ola 6 dejaron declaradas dos capas de §6.8.1 sin implementar. Aquí
se cierran, cada una con su verdad:

- **L10 Ruido** (`contribución por fuente`, §6.8.1) es una capa que **solo llena
  el modo M11**, que no existe todavía (el ruido es hoy especificación y parser
  de ngspice, CI-9). Se implementa la capa y su **enganche de datos**
  (`dibujo.ruido_de`, `capas["ruido"]`); ningún modo lo emite por sí solo y así
  se comprueba.
- **L12 Anotaciones** (texto, flechas, regiones del usuario, §6.3/§6.8.1) es del
  **documento** (`SchematicDoc.anotaciones` → clave `annotations`), solo dibujo:
  no cambia lo que se simula. El lienzo las dibuja por defecto (ON).
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.engineering.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.engineering.circuits import dibujo as B  # noqa: E402
from academic_core.domain.engineering.circuits.contrato import (  # noqa: E402
    EntradaInvalida,
)
from academic_core.domain.engineering.circuits.schematic import (  # noqa: E402
    ANOTACION_KINDS, EsquemaEntry, SchematicDoc,
)
from academic_core.domain.engineering.units import parse_quantity as q  # noqa: E402


def c_(ref, tipo, valor, pines, params=None, md=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


# --- circuitos de prueba ---------------------------------------------------

def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def divisor():
    c = Circuit("div")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def acoplada():
    c = Circuit("ac")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "1 uF", {"1": "i", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def con_diodo():
    c = Circuit("d")
    c.add(c_("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def bjt_ac():
    c = Circuit("q")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(c_("V2", "V", "12 V", {"+": "vcc", "-": "0"}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("R1", "R", "220 kohm", {"1": "vcc", "2": "b"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"),
                     "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                     "Vt": q("25.85 mV")}))
    return c


#: los 11 modos, cada uno con circuito y parámetros válidos
CASOS = (
    ("continua", rc, {}),
    ("media_banda", acoplada, {}),
    ("transitorio", rc, {"condiciones": {"C1": "5 V"}}),
    ("conmutacion", rc, {"condiciones": {"C1": "0 V"}, "tramo": "t1"}),
    ("pequena_senal", bjt_ac, {}),
    ("thevenin", divisor, {"polo_a": "o", "polo_b": "0"}),
    ("fasores", rc, {"f": "1 kHz"}),
    ("laplace", rc, {"s": "8"}),
    ("laplace_simbolico", rc, {}),
    ("dos_puertos", divisor, {"a1": "a", "b1": "0", "a2": "o", "b2": "0"}),
    ("diodo_tramos", con_diodo, {"estados": {"D1": "ON"}}),
)


# ---------------------------------------------------------------------------
# L10: la capa de ruido y su enganche de datos
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("modo,fab,kw", CASOS)
def test_ningun_modo_emite_ruido_por_si_solo(modo, fab, kw):
    """L10 solo la llena M11: sin pedirla, la capa va vacía en los 11 modos."""
    capas = B.pasos(fab(), modo, **kw)[-1].capas
    assert (capas.get("ruido") or {}) == {}


def test_el_paso_de_resultado_siempre_lleva_la_capa_de_ruido():
    """El contrato de datos: la capa L10 existe (vacía) en el paso de resultado."""
    capas = B.pasos(rc(), "fasores", f="1 kHz")[-1].capas
    assert capas["ruido"] == {}


def test_ruido_de_normaliza_una_lista():
    assert B.ruido_de([("R1", "4kTR"), ("R2", "4kTR")]) == \
        {"R1": "4kTR", "R2": "4kTR"}


def test_ruido_de_normaliza_un_mapa():
    assert B.ruido_de({"R1": "4kTR"}) == {"R1": "4kTR"}


def test_la_contribucion_de_ruido_llega_a_las_capas_del_paso_final():
    capas = B.pasos(rc(), "fasores", f="1 kHz",
                    ruido={"R1": "4kTR = 6,4 nV/√Hz"})[-1].capas
    assert capas["ruido"] == {"R1": "4kTR = 6,4 nV/√Hz"}


# ---------------------------------------------------------------------------
# L12: las anotaciones del documento
# ---------------------------------------------------------------------------

def _texto(t, x=2, y=2):
    return {"kind": "text", "anchor": [x, y], "data": {"texto": t}}


def test_los_tipos_de_anotacion_son_los_de_la_spec():
    assert ANOTACION_KINDS == ("text", "arrow", "region", "probe", "note")


def test_sin_anotaciones_no_aparece_la_clave():
    doc = SchematicDoc.from_circuit(divisor())
    assert '"annotations"' not in doc.to_json()


def test_las_anotaciones_van_y_vuelven_por_el_documento():
    doc = SchematicDoc.from_circuit(divisor())
    doc.anotaciones = [_texto("punto de trabajo"),
                       {"kind": "arrow", "anchor": [1, 1],
                        "data": {"a": [1, 1], "b": [5, 3], "texto": "i1"}},
                       {"kind": "region", "anchor": [0, 0],
                        "data": {"puntos": [[0, 0], [4, 0], [4, 3]],
                                 "texto": "zona activa"}}]
    vuelta = SchematicDoc.from_json(doc.to_json())
    assert vuelta.anotaciones == doc.anotaciones
    assert vuelta.valida() == []


def test_las_anotaciones_son_dibujo_no_semantica():
    sin = SchematicDoc.from_circuit(divisor())
    con = SchematicDoc.from_circuit(divisor())
    con.anotaciones = [_texto("nota")]
    # lo que se simula no cambia…
    assert con.digest_funcional() == sin.digest_funcional()
    # …pero lo que se ve, sí
    assert con.digest_dibujo() != sin.digest_dibujo()


@pytest.mark.parametrize("anotacion,esperado", [
    ({"kind": "garañato", "data": {"texto": "x"}}, "kind"),
    ({"kind": "text", "data": {"texto": "  "}}, "texto vacío"),
    ({"kind": "arrow", "data": {"a": [1, 1]}}, "'a' y 'b'"),
    ({"kind": "region", "data": {"puntos": [[0, 0], [1, 1]]}}, "menos de 3"),
    ("no soy un objeto", "no es un objeto"),
])
def test_una_anotacion_mala_se_rechaza(anotacion, esperado):
    doc = SchematicDoc.from_circuit(divisor())
    doc.anotaciones = [anotacion]
    fallos = doc.valida()
    assert fallos and any(esperado in f for f in fallos)


def test_from_json_rechaza_anotaciones_malas():
    doc = SchematicDoc.from_circuit(divisor())
    doc.anotaciones = [{"kind": "text", "data": {"texto": ""}}]
    texto = doc.to_json()
    with pytest.raises(EntradaInvalida):
        SchematicDoc.from_json(texto)


def test_el_esquema_plano_sigue_sin_la_clave_y_con_su_digest():
    plano = SchematicDoc(componentes=[EsquemaEntry("R1", "R", ["a", "b"])])
    assert plano.anotaciones == []
    assert plano.valida() == []
    assert '"annotations"' not in plano.to_json()


# ---------------------------------------------------------------------------
# UI: las dos capas existen, se encienden y se dibujan
# ---------------------------------------------------------------------------

def _view(qtbot, circuit, anotaciones=None):
    from academic_core.ui.schematic import SchematicView
    v = SchematicView()
    qtbot.addWidget(v)
    v.resize(520, 400)
    v.set_circuit(circuit, fit=True)
    if anotaciones is not None:
        v.set_anotaciones(anotaciones)
    v.show()
    return v


def test_las_capas_nuevas_estan_registradas(qtbot):
    from academic_core.ui.schematic import LAYER_LABELS, TransformPage
    nombres = {k for k, _l, _d in LAYER_LABELS}
    assert {"ruido", "anotaciones"} <= nombres
    page = TransformPage()
    qtbot.addWidget(page)
    assert page.layers["ruido"].isChecked() is False       # L10: solo M11
    assert page.layers["anotaciones"].isChecked() is True  # L12: ON


def test_los_defectos_llegan_al_lienzo(qtbot):
    from academic_core.ui.schematic import TransformPage
    page = TransformPage()
    qtbot.addWidget(page)
    assert page.canvas.layers["ruido"] is False
    assert page.canvas.layers["anotaciones"] is True


def test_apagar_l12_no_dibuja_las_anotaciones(qtbot):
    notas = [_texto("etiqueta")]
    v = _view(qtbot, rc(), anotaciones=notas)
    v.set_layers(anotaciones=True)
    encendido = v.grab().toImage()
    v.set_layers(anotaciones=False)
    apagado = v.grab().toImage()
    assert encendido != apagado


def test_los_tres_tipos_de_anotacion_se_dibujan(qtbot):
    notas = [
        _texto("nota"),
        {"kind": "arrow", "anchor": [1, 1],
         "data": {"a": [1, 1], "b": [6, 4], "texto": "i1"}},
        {"kind": "region", "anchor": [0, 0],
         "data": {"puntos": [[0, 0], [4, 0], [4, 3]], "texto": "zona"}},
    ]
    limpio = _view(qtbot, rc()).grab().toImage()
    con_notas = _view(qtbot, rc(), anotaciones=notas).grab().toImage()
    assert con_notas != limpio               # texto, flecha y región se dibujan
    assert len(_view(qtbot, rc(), anotaciones=notas).anotaciones) == 3


def test_una_anotacion_de_forma_rara_se_ignora_sin_reventar(qtbot):
    v = _view(qtbot, rc(), anotaciones=[
        {"kind": "text"},                      # sin anchor
        {"kind": "region", "data": {"puntos": [[0, 0]]}},   # < 3 puntos
        {"kind": "arrow", "data": {}},         # sin a/b
        "ni siquiera soy un objeto",
    ])
    v.grab()
    assert v.anotaciones                        # se guardan; el pintado las salta


def test_encender_l10_dibuja_la_contribucion_de_ruido(qtbot):
    v = _view(qtbot, rc())
    v.set_capas({"ruido": {"R1": "4kTR = 6,4 nV/√Hz"}})
    v.set_layers(ruido=True)
    encendido = v.grab().toImage()
    v.set_layers(ruido=False)
    apagado = v.grab().toImage()
    assert encendido != apagado
