# SPDX-License-Identifier: MIT
"""Ola 50 (§6.8.2): comparación lado a lado ``M0 | Mx`` y flecha de correspondencia.

Tres cosas:

1. **Defecto previo, corregido.** En los modos ``laplace`` y
   ``laplace_simbolico`` el paso intermedio era el transformado a medio montar:
   faltaban las piezas aún no tratadas (en un RC, el paso 1 dibujaba solo
   ``V1``). §6.10 pide estados completos. La prueba de regresión exige que, si
   un paso sustituye una pieza existente, todo lo demás del paso anterior siga.
2. **Correspondencia** (``circuits.correspondencia``), deducida recorriendo los
   pasos. Oráculo: el grafo transformado de §6.4, que la deduce por otro camino
   (de las ``Sustitucion``, no de los estados).
3. **La vista**: dos lienzos con pan/zoom sincronizados y las flechas
   opcionales.
"""

from __future__ import annotations

import os
from decimal import Decimal as D
from fractions import Fraction as F

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from academic_core.domain.circuits.circuit import Circuit, Component  # noqa: E402
from academic_core.domain.circuits.circuits import correspondencia as K  # noqa: E402
from academic_core.domain.circuits.circuits import dibujo as B  # noqa: E402
from academic_core.domain.circuits.circuits import grafo_transformado as G  # noqa: E402
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida  # noqa: E402
from academic_core.domain.circuits.units import parse_quantity as q  # noqa: E402


def c_(ref, tipo, valor, pines, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, params or {})


def rc(orden=None):
    piezas = [c_("V1", "V", "12 V", {"+": "a", "-": "0"}),
              c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}),
              c_("C1", "C", "1 uF", {"1": "o", "2": "0"})]
    c = Circuit("rc")
    for i in (orden or range(3)):
        c.add(piezas[i])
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
             {"ac_mag": q("1 V"), "ac_phase": D(0)}))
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
             {"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(c_("V2", "V", "12 V", {"+": "vcc", "-": "0"}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("R1", "R", "220 kohm", {"1": "vcc", "2": "b"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"),
                     "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                     "Vt": q("25.85 mV")}))
    return c


def rlh():
    """RL con una H controlada por la bobina: el amperímetro de §4.8 entra en juego."""
    c = Circuit("h")
    c.add(c_("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(c_("L1", "L", "1 H", {"1": "b", "2": "0"}))
    c.add(Component("H1", "H", q("500 ohm"), {"+": "d", "-": "0"}, {"control_ref": "L1"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "d", "2": "0"}))
    return c


#: los 11 modos con un circuito que vale, más casos de Laplace que tocan el arreglo
CASOS = (
    ("continua", rc, {}),
    ("media_banda", acoplada, {}),
    ("transitorio", rc, {"condiciones": {"C1": "5 V"}}),
    ("conmutacion", rc, {"condiciones": {"C1": "0 V"}, "tramo": "t1"}),
    ("pequena_senal", bjt_ac, {}),
    ("thevenin", divisor, {"polo_a": "o", "polo_b": "0"}),
    ("fasores", rc, {"f": "1 kHz"}),
    ("laplace", rc, {"s": "8"}),
    ("laplace", rc, {"s": "8", "condiciones": {"C1": "2 V"}}),
    ("laplace", lambda: rc((2, 1, 0)), {"s": "3"}),
    ("laplace", rlh, {"s": "5", "condiciones": {"L1": F(2, 1000)}}),
    ("laplace_simbolico", rc, {}),
    ("laplace_simbolico", lambda: rc((1, 2, 0)), {}),
    ("laplace_simbolico", rlh, {"condiciones": {"L1": F(2, 1000)}}),
    ("dos_puertos", divisor, {"a1": "a", "b1": "0", "a2": "o", "b2": "0"}),
    ("diodo_tramos", con_diodo, {"estados": {"D1": "ON"}}),
)
IDS = [f"{m}-{i}" for i, (m, _f, _k) in enumerate(CASOS)]


def _refs(circ):
    return {c.ref.upper() for c in circ.components}


# ---------------------------------------------------------------------------
# 1. Defecto previo: cada paso es un estado completo
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(("modo", "fab", "kw"), CASOS, ids=IDS)
def test_cada_paso_conserva_lo_que_no_sustituye(modo, fab, kw):
    pasos = B.pasos(fab(), modo, **kw)
    for prev, p in zip(pasos, pasos[1:]):
        origen = (p.origen or "").upper()
        if origen and origen in _refs(prev.circuito):
            faltan = _refs(prev.circuito) - {origen} - _refs(p.circuito)
            assert not faltan, (p.indice, p.titulo, faltan)


@pytest.mark.parametrize(("modo", "fab", "kw"), CASOS, ids=IDS)
def test_lo_sustituido_ya_no_esta_en_su_paso(modo, fab, kw):
    pasos = B.pasos(fab(), modo, **kw)
    for prev, p in zip(pasos, pasos[1:]):
        origen = (p.origen or "").upper()
        destinos = {d.upper() for d in p.destinos}
        if origen in _refs(prev.circuito) and destinos and origen not in destinos:
            assert origen not in _refs(p.circuito), (p.indice, p.titulo)
        assert len(p.circuito.components) == len(_refs(p.circuito))   # sin refs repetidas


@pytest.mark.parametrize(("modo", "fab", "kw"), CASOS, ids=IDS)
def test_lo_que_ningun_paso_sustituye_no_cambia_en_silencio(modo, fab, kw):
    """Una pieza solo cambia en el paso que la sustituye (o en el resultado final)."""
    pasos = B.pasos(fab(), modo, **kw)
    tocadas = {(p.origen or "").upper() for p in pasos} | {
        d.upper() for p in pasos for d in p.destinos}
    intermedios = [p for p in pasos[1:-1]] if len(pasos) > 2 else []
    for prev, p in zip(intermedios, intermedios[1:]):
        a = {c.ref.upper(): c for c in prev.circuito.components}
        b = {c.ref.upper(): c for c in p.circuito.components}
        for ref in set(a) & set(b) - tocadas:
            assert a[ref] == b[ref], (p.indice, ref)


def test_regresion_laplace_rc_el_paso_1_trae_las_tres_piezas():
    pasos = B.pasos(rc(), "laplace", s="8")
    assert pasos[1].origen == "V1"
    assert _refs(pasos[1].circuito) == {"V1", "R1", "C1"}
    # lo pendiente sigue tal cual: C1 es aún un condensador de 1 µF
    c1 = next(c for c in pasos[1].circuito.components if c.ref == "C1")
    assert c1.type == "C" and c1.value == q("1 uF")
    # y V1 ya está transformada (12 V / 8 = 1,5 V)
    v1 = next(c for c in pasos[1].circuito.components if c.ref == "V1")
    assert v1.value.to_base() == D("1.5")


def test_regresion_laplace_simbolico_el_paso_1_trae_las_tres_piezas():
    pasos = B.pasos(rc(), "laplace_simbolico")
    assert _refs(pasos[1].circuito) == {"V1", "R1", "C1"}
    c1 = next(c for c in pasos[1].circuito.components if c.ref == "C1")
    assert c1.type == "C"          # pendiente: aún sin etiqueta simbólica


def test_el_resultado_de_laplace_no_cambia_con_el_arreglo():
    # el estado final es el certificado: misma netlist que la transformación
    for fab, kw in ((rc, {"s": "8"}), (rlh, {"s": "5", "condiciones": {"L1": F(2, 1000)}})):
        assert (B.pasos(fab(), "laplace", **kw)[-1].circuito.to_storage()
                == B.transformacion(fab(), "laplace", **kw).circuito.to_storage())


# ---------------------------------------------------------------------------
# 2. Correspondencia contra el grafo de §6.4
# ---------------------------------------------------------------------------

def _oraculo(original, g):
    """``{destino: (orígenes, cambia)}`` desde el grafo, por su propio camino."""
    origs = _refs(original)
    out = {}
    for e in g.elementos:
        srcs = {s for s in e.origin.source_refs if s in origs}
        if not srcs:                    # sustitución colectiva (Thévenin)
            srcs = {f.source_ref for f in g.eliminados
                    if f.rule_id == e.origin.rule_id}
        out[e.id] = (srcs, e.style != "unchanged")
    return out


@pytest.mark.parametrize(("modo", "fab", "kw"), CASOS, ids=IDS)
def test_la_correspondencia_coincide_con_el_grafo_transformado(modo, fab, kw):
    corr = K.correspondencia(B.pasos(fab(), modo, **kw))
    oraculo = _oraculo(fab(), G.construye(fab(), modo, **kw))
    mia = {}
    for f in corr.flechas:
        srcs, cambia = mia.setdefault(f.destino, (set(), f.cambia))
        srcs.add(f.origen)
        assert cambia == f.cambia
    assert mia == oraculo


@pytest.mark.parametrize(("modo", "fab", "kw"), CASOS, ids=IDS)
def test_origenes_y_sin_destino_reparten_el_original(modo, fab, kw):
    corr = K.correspondencia(B.pasos(fab(), modo, **kw))
    origs = _refs(fab())
    con = {f.origen for f in corr.flechas}
    assert con | set(corr.sin_destino) == origs
    assert not con & set(corr.sin_destino)
    # todo lo del transformado tiene al menos una flecha (T6-10 en la vista)
    final = _refs(B.pasos(fab(), modo, **kw)[-1].circuito)
    assert {f.destino for f in corr.flechas} == final


def test_casos_concretos():
    c = K.correspondencia(B.pasos(rc(), "continua"))
    assert c.sin_destino == ("C1",) and not c.cambios()
    c = K.correspondencia(B.pasos(bjt_ac(), "pequena_senal"))
    assert {f.destino for f in c.desde("Q1")} == {"R9101", "G9102"}
    assert all(f.regla == "TR-SS-5-Q" and not f.colectiva for f in c.desde("Q1"))
    assert [f.origen for f in c.hacia("V2")] == ["V2"] and c.hacia("V2")[0].cambia
    c = K.correspondencia(B.pasos(divisor(), "thevenin", polo_a="o", polo_b="0"))
    assert {f.origen for f in c.hacia("V1")} == {"V1", "R1", "R2"}
    assert all(f.colectiva for f in c.flechas)
    c = K.correspondencia(B.pasos(con_diodo(), "diodo_tramos", estados={"D1": "ON"}))
    assert c.sin_destino == ("D1",)


def test_metamorfico_el_orden_de_las_piezas_no_cambia_la_correspondencia():
    def conjunto(fab):
        c = K.correspondencia(B.pasos(fab(), "laplace", s="8"))
        return {(f.origen, f.destino, f.cambia) for f in c.flechas}, set(c.sin_destino)
    base = conjunto(rc)
    for orden in ((2, 1, 0), (1, 0, 2), (0, 2, 1)):
        a, sin = conjunto(lambda o=orden: rc(o))
        # el nombre de la R nueva puede cambiar con el orden: se compara la forma
        assert sin == base[1]
        assert {(o, cam) for o, _d, cam in a} == {(o, cam) for o, _d, cam in base[0]}
        assert len(a) == len(base[0])


# --- falla cerrado ---------------------------------------------------------

def _paso(i, circ, origen="", destinos=()):
    return B.Paso(i, f"p{i}", "", circ, origen=origen, destinos=tuple(destinos))


def test_sin_pasos_se_rechaza():
    with pytest.raises(EntradaInvalida):
        K.correspondencia(())


def test_una_pieza_sin_procedencia_se_rechaza():
    a = divisor()
    b = divisor()
    b.add(c_("R9", "R", "1 kohm", {"1": "o", "2": "0"}))       # aparece de la nada
    with pytest.raises(EntradaInvalida, match="R9"):
        K.correspondencia((_paso(0, a), _paso(1, b)))


def test_una_colectiva_que_no_quita_nada_se_rechaza():
    a = divisor()
    b = divisor()
    b.add(c_("R9", "R", "1 kohm", {"1": "o", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="no quita"):
        K.correspondencia((_paso(0, a), _paso(1, b, "red", ("R9",))))


def test_un_nombre_reutilizado_sin_sustitucion_se_rechaza():
    # R2 desaparece en el paso 1 y reaparece en el 2 sin que nada la cree
    a = divisor()
    sin_r2 = Circuit("x")
    for comp in a.components:
        if comp.ref != "R2":
            sin_r2.add(comp)
    with pytest.raises(EntradaInvalida, match="R2"):
        K.correspondencia((_paso(0, a), _paso(1, sin_r2), _paso(2, divisor())))


# ---------------------------------------------------------------------------
# 3. La vista
# ---------------------------------------------------------------------------

@pytest.fixture
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    w.resize(1500, 760)
    w.show()
    qtbot.waitExposed(w)
    return w


def _rueda(w, ctrl=True, dy=120):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    mods = Qt.KeyboardModifier.ControlModifier if ctrl else Qt.KeyboardModifier.NoModifier
    ev = QWheelEvent(QPointF(80, 90), QPointF(80, 90), QPoint(0, 0), QPoint(0, dy),
                     Qt.MouseButton.NoButton, mods, Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(w, ev)


def test_el_boton_solo_se_activa_con_pasos(page):
    assert not page.btn_lado.isEnabled()
    assert not page.chk_flecha.isEnabled()
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    assert page.btn_lado.isEnabled()
    page.set_pasos(())
    assert not page.btn_lado.isEnabled()


def test_lado_a_lado_muestra_original_y_transformado(page):
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page.set_pasos(pasos)
    page.btn_lado.setChecked(True)
    assert page.pila.currentWidget() is page.lado
    assert page.lado.izq.circuit.to_storage() == pasos[0].circuito.to_storage()
    assert page.lado.der.circuit.to_storage() == pasos[-1].circuito.to_storage()
    assert page.lado.der.highlights == {"V2": "changed", "R9101": "new", "G9102": "new"}
    page.btn_lado.setChecked(False)
    assert page.pila.currentWidget() is page.canvas


def test_lo_que_desaparece_se_marca_a_la_izquierda(page):
    page.set_pasos(B.pasos(rc(), "continua"))
    page.btn_lado.setChecked(True)
    assert page.lado.izq.highlights == {"C1": "removed"}
    assert page.lado.der.highlights == {}


def test_las_flechas_son_opcionales_y_unen_cada_cambio(page, qtbot):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    qtbot.wait(20)
    assert page.lado.segmentos() == []                  # por defecto, sin flechas
    page.chk_flecha.setChecked(True)
    segs = page.lado.segmentos()
    assert {(f.origen, f.destino) for _a, _b, f in segs} == {
        ("V2", "V2"), ("Q1", "R9101"), ("Q1", "G9102")}
    izq = page.lado.izq.geometry()
    der = page.lado.der.geometry()
    for a, b, _f in segs:
        assert izq.contains(a.toPoint()) and der.contains(b.toPoint())
    page.chk_flecha.setChecked(False)
    assert page.lado.segmentos() == []


def test_lo_nuevo_se_coloca_en_el_sitio_de_su_origen(page):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    q1 = page.lado.izq.layout["Q1"]
    assert page.lado.der.layout["R9101"][:2] == (q1[0], q1[1])
    assert page.lado.der.layout["G9102"][:2] == (q1[0] + 2, q1[1] + 2)


def test_zoom_y_pan_sincronizados_en_los_dos_sentidos(page, qtbot):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    qtbot.wait(20)
    lado = page.lado
    assert lado.izq.estado_vista() == lado.der.estado_vista()
    z0 = lado.izq.estado_vista()[0]
    _rueda(lado.izq)                                     # zoom en la izquierda
    assert lado.izq.estado_vista()[0] > z0
    assert lado.der.estado_vista() == lado.izq.estado_vista()
    _rueda(lado.der, ctrl=False, dy=-240)                # pan en la derecha
    assert lado.izq.estado_vista() == lado.der.estado_vista()
    _rueda(lado.der, dy=-120)                            # zoom fuera en la derecha
    assert lado.izq.estado_vista() == lado.der.estado_vista()


def test_copiar_la_vista_no_rebota(page):
    lado = page.lado
    avisos = []
    lado.izq.vista_movida.connect(lambda: avisos.append("izq"))
    lado.der.vista_movida.connect(lambda: avisos.append("der"))
    page.set_pasos(B.pasos(rc(), "continua"))
    page.btn_lado.setChecked(True)
    avisos.clear()
    lado.der.pon_vista(2.0, 10.0, 20.0)
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QApplication
    QApplication.sendEvent(lado.der, QEvent(QEvent.Type.User))   # cualquier evento
    assert avisos == []
    _rueda(lado.izq)
    assert avisos == ["izq"]                              # el otro lado copia, no avisa


def test_tras_hacer_zoom_las_flechas_siguen_a_las_piezas(page, qtbot):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    page.chk_flecha.setChecked(True)
    qtbot.wait(20)
    antes = {(f.origen, f.destino): (a, b) for a, b, f in page.lado.segmentos()}
    _rueda(page.lado.izq, ctrl=False, dy=-60)            # pan vertical de 60 px
    despues = {(f.origen, f.destino): (a, b) for a, b, f in page.lado.segmentos()}
    for k, (a, b) in despues.items():
        assert abs((a.y() - antes[k][0].y()) - (-60)) < 1.5, k
        assert abs((b.y() - antes[k][1].y()) - (-60)) < 1.5, k


def test_una_flecha_fuera_de_la_vista_no_se_dibuja(page, qtbot):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    page.chk_flecha.setChecked(True)
    qtbot.wait(20)
    z, px, py = page.lado.izq.estado_vista()
    page.lado.izq.pon_vista(z, px, py + 5000)            # todo fuera, por abajo
    page.lado.der.pon_vista(z, px, py + 5000)
    assert page.lado.segmentos() == []


def test_sin_correspondencia_no_hay_flechas_y_se_dice(page, monkeypatch):
    from academic_core.domain.circuits.circuits import correspondencia as mod

    def falla(_pasos):
        raise EntradaInvalida("no consta")
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    assert page.lado.der.highlights                       # antes del fallo, resaltado
    monkeypatch.setattr(mod, "correspondencia", falla)
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.chk_flecha.setChecked(True)
    assert page.lado.segmentos() == []
    assert "no consta" in page.lado.aviso
    assert page.lado.der.highlights == {}


def test_bloques_y_lado_a_lado_se_excluyen(page):
    page.set_pasos(B.pasos(divisor(), "continua"))
    page.btn_lado.setChecked(True)
    if page.btn_bloques.isEnabled():
        page.btn_bloques.setChecked(True)
        assert not page.btn_lado.isChecked()
        assert page.pila.currentWidget() is page.bloques
        page.btn_lado.setChecked(True)
        assert not page.btn_bloques.isChecked()
    assert page.pila.currentWidget() is page.lado


def test_cambiar_de_pasos_con_la_comparacion_abierta_la_refresca(page):
    page.set_pasos(B.pasos(rc(), "continua"))
    page.btn_lado.setChecked(True)
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    assert "R9101" in page.lado.der.layout
    assert page.pila.currentWidget() is page.lado
    assert page.lado.izq.estado_vista() == page.lado.der.estado_vista()
    page.set_pasos(B.pasos(rc(), "continua"))              # extensiones distintas
    assert page.lado.izq.estado_vista() == page.lado.der.estado_vista()


# ---------------------------------------------------------------------------
# Ola 53: la comparación sigue al paso actual; pan arrastrando
# ---------------------------------------------------------------------------

def test_la_derecha_sigue_al_paso_actual(page):
    from academic_core.domain.circuits.circuits.correspondencia import correspondencia
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page.set_pasos(pasos)
    page.btn_lado.setChecked(True)
    assert page.lado.hasta == len(pasos) - 1                 # en el original: el último
    izq_antes = page.lado.izq.circuit.to_storage()
    for i in range(1, len(pasos)):
        page.go(i)
        assert page.lado.hasta == i
        assert page.lado.der.circuit.to_storage() == pasos[i].circuito.to_storage()
        assert page.lado.izq.circuit.to_storage() == izq_antes
        esperado = {(f.origen, f.destino) for f in correspondencia(pasos[:i + 1]).cambios()}
        assert {(f.origen, f.destino) for f in page.lado.corr.cambios()} == esperado
    page.go(1)
    assert page.lado.der.highlights == {"V2": "changed"}      # en el paso 1 solo V2
    assert "paso 1 de" in page.lado.titulo_der.text()
    page.go(len(pasos) - 1)
    assert "paso" not in page.lado.titulo_der.text()


def test_cambiar_de_paso_no_mueve_la_vista(page, qtbot):
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page.set_pasos(pasos)
    page.btn_lado.setChecked(True)
    qtbot.wait(20)
    _rueda(page.lado.izq)
    vista = page.lado.izq.estado_vista()
    page.go(2)
    assert page.lado.izq.estado_vista() == vista == page.lado.der.estado_vista()


def test_cerrada_la_comparacion_ir_a_un_paso_no_la_toca(page):
    pasos = B.pasos(bjt_ac(), "pequena_senal")
    page.set_pasos(pasos)
    page.btn_lado.setChecked(True)
    page.btn_lado.setChecked(False)
    page.go(1)
    assert page.lado.hasta == len(pasos) - 1


def _arrastra(w, desde, hasta):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    def ev(tipo, pos, botones):
        return QMouseEvent(tipo, QPointF(*pos), QPointF(*pos), Qt.MouseButton.MiddleButton,
                           botones, Qt.KeyboardModifier.NoModifier)
    from PySide6.QtCore import QEvent
    QApplication.sendEvent(w, ev(QEvent.Type.MouseButtonPress, desde, Qt.MouseButton.MiddleButton))
    QApplication.sendEvent(w, ev(QEvent.Type.MouseMove, hasta, Qt.MouseButton.MiddleButton))
    QApplication.sendEvent(w, ev(QEvent.Type.MouseButtonRelease, hasta, Qt.MouseButton.NoButton))


@pytest.mark.parametrize("lado_guia", ["izq", "der"])
def test_pan_arrastrando_tambien_se_sincroniza(page, qtbot, lado_guia):
    page.set_pasos(B.pasos(bjt_ac(), "pequena_senal"))
    page.btn_lado.setChecked(True)
    qtbot.wait(20)
    guia = getattr(page.lado, lado_guia)
    otro = page.lado.der if lado_guia == "izq" else page.lado.izq
    antes = guia.estado_vista()
    _arrastra(guia, (100, 100), (160, 130))
    despues = guia.estado_vista()
    assert despues != antes                                   # el arrastre movió la vista
    assert despues[0] == antes[0]                            # sin zoom
    assert otro.estado_vista() == despues
