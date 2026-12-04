# SPDX-License-Identifier: MIT
"""DL-7: simulación paso a paso con causas (``digital2/pasos.py``), traza E0
``digital.simulate`` (``execution/digital2.py``), fachada y pestaña «Paso a paso».

Oráculos (independientes del texto de las explicaciones):

- la traza ``digital-trace/2`` que guarda el motor por su cuenta: el estado repuesto desde la
  historia tiene que darla en cada instante;
- una tabla de verdad escrita aquí para puertas binarias (no usa ``valores.py``): el valor que
  aporta cada evento de puerta con entradas 0/1 tiene que ser el de la tabla;
- la semántica de retardos declarada: instante del evento = instante en que se programó +
  ``tplh`` (hacia 1) o ``tphl`` (hacia 0) en inercial y transporte;
- otra ejecución del motor **sin** registro: mismo digest (registrar no altera nada).
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
    circuito_a_json,
    circuito_desde_json,
    circuito_digest,
)
from academic_core.domain.digital.digital2.pasos import (
    Estudio,
    Reproductor,
    camino_causal,
    explicar,
    exportar,
    historia,
)
from academic_core.errors import ValidationError

D = Decimal
_TABLA = {
    "AND": lambda xs: int(all(xs)), "OR": lambda xs: int(any(xs)),
    "NAND": lambda xs: 1 - int(all(xs)), "NOR": lambda xs: 1 - int(any(xs)),
    "XOR": lambda xs: sum(xs) % 2, "XNOR": lambda xs: 1 - sum(xs) % 2,
    "NOT": lambda xs: 1 - xs[0], "BUF": lambda xs: xs[0],
}


def _aleatorio(rng: random.Random, modelo: str | None = None) -> Circuito:
    c = Circuito()
    redes = [c.red(f"i{k}", rng.choice("01")) for k in range(3)]
    for k in range(3):
        ts = sorted(rng.sample(range(40), rng.randint(1, 5)))
        c.estimulo(Estimulo(f"s{k}", f"i{k}", tuple((t, rng.choice("01")) for t in ts)))
    for g in range(rng.randint(2, 7)):
        t = rng.choice(tuple(_TABLA))
        ins = (rng.choice(redes),) if t in ("NOT", "BUF") else tuple(rng.sample(redes, 2))
        out = c.red(f"n{g}", "U")
        lh, hl = D(rng.randint(0, 6)) / 2, D(rng.randint(0, 6)) / 2
        c.puerta(Puerta(f"g{g}", t, ins, out, lh, hl, modelo or rng.choice(("inercial", "transporte"))))
        redes.append(out)
    return c


def _pulso() -> Circuito:
    """a sube en 1 y baja en 2: un impulso de 1 ns ante un NOT de 3 ns (inercial) se filtra."""
    c = Circuito()
    c.red("a", "0")
    c.red("y", "U")
    c.estimulo(Estimulo("sa", "a", ((1, "1"), (2, "0"))))
    c.puerta(Puerta("inv", "NOT", ("a",), "y", 3, 3))
    return c


def _cadena() -> Circuito:
    c = Circuito()
    for r in "ab":
        c.red(r, "0")
    c.red("n", "U")
    c.red("y", "U")
    c.estimulo(Estimulo("sa", "a", ((1, "1"), (6, "0"))))
    c.estimulo(Estimulo("sb", "b", ((0, "1"),)))
    c.puerta(Puerta("g1", "AND", ("a", "b"), "n", 2, 1))
    c.puerta(Puerta("g2", "NOT", ("n",), "y", 1, 1))
    return c


# -- la historia frente a oráculos independientes ---------------------------------------------
@pytest.mark.parametrize("semilla", range(40))
def test_historia_frente_a_traza_tabla_de_verdad_y_retardos(semilla):
    rng = random.Random(semilla)
    c = _aleatorio(rng)
    h = historia(c)
    sim = Simulador(c)
    tr = sim.ejecutar()
    assert tr.digest == h.traza.digest                       # registrar no altera
    for t, est in h.tabla():                                 # estado repuesto = traza
        assert all(est[r] == tr.valor_en(r, t) for r in c.redes), (semilla, t)
    assert h.estado(len(h)) == sim.valor
    for p in h.pasos:
        assert p.causa is None or p.causa < p.i
        if p.tipo != "puerta":
            assert p.causa is None and p.conductor in c.estimulos
            continue
        g = c.puertas[p.conductor]
        ins = [v for _, v in p.entradas]
        if all(v in "01" for v in ins):                      # tabla de verdad propia
            assert p.valor == str(_TABLA[g.tipo]([int(v) for v in ins]))
        prog = p.programado if p.programado is not None else D(0)
        assert p.t - prog == {"1": g.tplh, "0": g.tphl}.get(p.valor, min(g.tplh, g.tphl))
        est = h.inicio if p.causa is None else h.estado(p.causa + 1)
        assert all(est[r] == v for r, v in p.entradas)       # entradas = estado tras la causa
        if p.causa is not None:
            assert h.pasos[p.causa].t == p.programado and h.pasos[p.causa].cambia
            assert h.pasos[p.causa].red in g.entradas        # la causa es una entrada suya


@pytest.mark.parametrize("semilla", range(10))
def test_registrar_no_altera_ventana_ni_tres_estados(semilla):
    rng = random.Random(100 + semilla)
    c = Circuito()
    for r in ("d0", "d1", "e0", "e1", "x"):
        c.red(r, rng.choice("01"))
    c.red("bus", "U")
    c.red("y", "U")
    for r in ("d0", "d1", "e0", "e1", "x"):
        ts = sorted(rng.sample(range(1, 30), 3))
        c.estimulo(Estimulo(f"s_{r}", r, tuple((t, rng.choice("01")) for t in ts)))
    c.puerta(Puerta("b0", "BUFIF1", ("d0", "e0"), "bus", 1, 2))
    c.puerta(Puerta("b1", "BUFIF0", ("d1", "e1"), "bus", 2, 1))
    c.puerta(Puerta("w", "XOR", ("x", "bus"), "y", 4, 4, "ventana", tcd=1))
    h = historia(c)
    assert Simulador(c).ejecutar().digest == h.traza.digest
    assert all(est[r] == h.traza.valor_en(r, t) for t, est in h.tabla() for r in c.redes)
    assert {p.tipo for p in h.pasos} >= {"estimulo", "puerta", "control"}


def test_impulso_filtrado_se_explica_y_no_llega():
    h = historia(_pulso())
    # arranque: NOT(0) = 1 para t = 3; en 1, a = 1 lo anula y pide 0 para 4; en 2, a = 0
    # anula ese 0 y pide 1 para 5. y pasa de U a 1 en 5 y nunca baja.
    assert [(p.t, p.despues) for p in h.pasos if p.red == "y"] == [(5, "1")]
    anuladas = [(a.valor, a.previsto) for p in h.pasos for a in p.anuladas]
    assert anuladas == [("1", 3), ("0", 4)]
    j = [p.i for p in h.pasos if p.anuladas][-1]
    txt = explicar(h, j, "detallado")
    assert "Se anula el cambio pendiente de inv a 0 previsto en t = 4" in txt
    assert "Se anula" not in explicar(h, j, "paso")


def test_niveles_de_explicacion():
    h = historia(_cadena())
    i = next(p.i for p in h.pasos if p.red == "n" and p.despues == "1")
    assert explicar(h, i, "resumen") == "t = 3 · paso 5: n: 0 → 1 (AND g1)"
    paso = explicar(h, i, "paso")
    assert "La puerta g1 (AND) calculó 1 con las entradas (a=1, b=1) en t = 1, al cambiar a (paso 3)" in paso
    assert "El cambio llega 2 después" in paso
    det = explicar(h, i, "detallado", {"g1": "and1", "n": "and1"})
    assert "Modelo inercial; tplh = 2, tphl = 1." in det
    assert "Se reevalúan las puertas que la leen: g2." in det
    assert "La puerta and1 (AND)" in det
    with pytest.raises(ValidationError):
        explicar(h, i, "mucho")
    with pytest.raises(ValidationError):
        explicar(h, len(h), "paso")


def test_resolucion_con_varios_conductores_y_pull_up():
    c = Circuito()
    for r in ("d", "e"):
        c.red(r, "0")
    c.red("bus", "Z")
    c.pullup("bus")
    c.estimulo(Estimulo("s_e", "e", ((2, "1"),)))
    c.puerta(Puerta("b0", "BUFIF1", ("d", "e"), "bus", 1, 1))
    c.puerta(Puerta("od", "NOT", ("e",), "bus", 1, 1, od=True))
    h = historia(c)
    i = next(p.i for p in h.pasos if p.red == "bus" and p.cambia)
    txt = explicar(h, i, "detallado")
    assert "conductor(es)" in txt and "resolución IEEE 1164" in txt


def test_camino_causal_hasta_el_estimulo():
    h = historia(_cadena())
    i = next(p.i for p in h.pasos if p.red == "y" and p.despues == "0")
    cam = camino_causal(h, i)
    assert cam.conductores == ("sa", "g1", "g2") and cam.redes == ("a", "n", "y")
    assert [h.pasos[k].t for k in cam.pasos] == sorted(h.pasos[k].t for k in cam.pasos)
    with pytest.raises(ValidationError):
        camino_causal(h, -1)


# -- reproductor ---------------------------------------------------------------------------------
def test_avanzar_y_retroceder_reponen_el_mismo_estado():
    rng = random.Random(7)
    h = historia(_aleatorio(rng))
    r = Reproductor(h)
    vistos = [r.estado()]
    while r.siguiente():
        vistos.append(r.estado())
    assert not r.siguiente() and r.pos == len(h)
    while r.anterior():
        assert r.estado() == vistos[r.pos]
    assert r.pos == 0 and not r.anterior() and r.estado() == h.inicio


def test_estado_con_puntos_guardados_largos():
    c = Circuito()
    c.red("a", "0")
    c.red("y", "U")
    c.estimulo(Estimulo("sa", "a", tuple((k + 1, "01"[(k + 1) % 2]) for k in range(700))))
    c.puerta(Puerta("inv", "NOT", ("a",), "y", D("0.5"), D("0.5")))
    c.red("b", "0")                       # cambia una sola vez, antes del primer punto guardado
    c.estimulo(Estimulo("sb", "b", ((D("0.25"), "1"),)))
    h = historia(c)
    assert len(h) > 1000 and h.estado(len(h))["b"] == "1"
    ref = dict(h.inicio)
    for k in range(len(h) + 1):
        if k:
            ref[h.pasos[k - 1].red] = h.pasos[k - 1].despues
        if k % 97 == 0 or k == len(h):
            assert h.estado(k) == ref


def test_instantes_cambios_flancos_y_paradas():
    h = historia(_cadena())
    r = Reproductor(h)
    assert r.siguiente_instante() and r.ahora == 0 and r.pos == h.fin_de_instante(D(0))
    assert r.siguiente_instante() and r.ahora == 1
    assert r.instante_anterior() and r.pos == h.fin_de_instante(D(0))
    assert r.instante_anterior() and r.pos == 0 and not r.instante_anterior()
    # arranque: AND(0, 0) = 0 llega en 1 (tphl = 1) antes que el estímulo del mismo instante
    assert r.hasta_cambio("y") and r.paso_actual.despues == "1" and r.ahora == 2
    assert r.hasta_flanco("y", "subida") and r.paso_actual.antes == "0" and r.ahora == 8
    assert not r.hasta_flanco("y", "subida") and r.pos == len(h)
    assert r.cambio_anterior("n") and r.paso_actual.red == "n" and r.ahora == 7
    assert r.cambio_anterior("n") and r.ahora == 3          # no se queda en el actual
    r.ir(0)
    assert r.hasta_flanco("y", "subida") and r.ahora == 8   # U → 1 en t = 2 no es flanco
    r.ir(0)
    assert r.hasta_flanco("n", "bajada") and r.ahora == 7
    r.ir(0)
    r.paradas = {"n"}
    for t in (1, 3, 7):
        assert r.continuar() and r.paso_actual.red == "n" and r.ahora == t
    assert not r.continuar() and r.pos == len(h)
    r.ir(0)
    r.paradas = set()
    assert not r.continuar() and r.pos == len(h)
    for mal in (lambda: r.hasta_cambio("nada"), lambda: r.hasta_flanco("y", "lado"),
                lambda: r.ir(len(h) + 1), lambda: h.estado(-1)):
        with pytest.raises(ValidationError):
            mal()


# -- modo estudio --------------------------------------------------------------------------------
def test_estudio_corrige_y_cuenta():
    h = historia(_cadena())
    e = Estudio(h)
    q = e.pregunta()
    assert q.startswith("En t = 1 cambia la salida de g1 (AND) con entradas a=0, b=0")
    c = e.responder("1")
    assert not c.acierto and c.correcto == "0" and c.explicacion.startswith("✘ era 0.")
    assert e.responder(" 1 ").acierto                       # y: NOT de 0
    while e.pregunta() is not None:
        e.responder(e._siguiente().despues)
    assert e.preguntas == 6 and e.aciertos == 5
    with pytest.raises(ValidationError):
        e.responder("1")
    with pytest.raises(ValidationError):
        Estudio(h).responder("7")
    sin = Estudio(h, con_entradas=False, solo_puertas=False)
    assert "con entradas" not in sin.pregunta() and "estímulo" in sin.pregunta()


# -- exportar ------------------------------------------------------------------------------------
def test_exportar_markdown_y_latex():
    h = historia(_cadena())
    md = exportar(h, "markdown")
    assert md.count("\n## ") == sum(p.cambia for p in h.pasos)
    assert h.traza.digest in md
    tex = exportar(h, "latex", "detallado", {"g1": "and_1"})
    assert r"\begin{enumerate}" in tex and r"$\to$" in tex and r"and\_1" in tex
    assert "→" not in tex and "_1" not in tex.replace(r"\_1", "")
    with pytest.raises(ValidationError):
        exportar(h, "pdf")


def test_limite_de_pasos():
    with pytest.raises(ValidationError):
        historia(_cadena(), max_pasos=3)


# -- circuito digital-circuit/2 y E0 -------------------------------------------------------------
@pytest.mark.parametrize("semilla", range(5))
def test_circuito_ida_y_vuelta(semilla):
    c = _aleatorio(random.Random(semilla))
    c2 = circuito_desde_json(circuito_a_json(c))
    assert circuito_digest(c2) == circuito_digest(c)
    assert Simulador(c2).ejecutar().digest == Simulador(c).ejecutar().digest
    for mal in ("no json", '{"schema": "otro"}', '{"schema": "digital-circuit/2"}'):
        with pytest.raises(ValidationError):
            circuito_desde_json(mal)


def test_traza_e0_comprueba_y_se_reproduce():
    from academic_core.domain.execution import ExecutionTrace, replay
    from academic_core.domain.execution.digital2 import explicar_simulacion, reproducir
    c = _cadena()
    tr = explicar_simulacion(c, nombres={"g1": "and1"})
    assert tr.outcome.value == "SUCCESS" and tr.verification.status.value == "PASS"
    assert tr.verification.checks == 4
    pasos = [e for e in tr.events if e.kind.value == "STEP"][1:]
    assert len(pasos) == sum(p.cambia for p in historia(c).pasos)
    y = next(e for e in pasos if e.title.startswith("t = 4"))
    n = next(e for e in pasos if e.title.startswith("t = 3"))
    assert n.event_id in y.refs                               # la causa enlazada
    assert ExecutionTrace.from_json(tr.to_json()).digest() == tr.digest()
    rep = replay(tr, lambda t: reproducir(t, circuito_desde_json(circuito_a_json(c)), {"g1": "and1"}))
    assert rep.status == "EQUIVALENT"
    otro = _pulso()
    with pytest.raises(ValidationError):
        reproducir(tr, otro)
    with pytest.raises(ValidationError):
        explicar_simulacion("no")
    assert explicar_simulacion(c, hasta="2").events[1].values[0][1].text == "2"


def test_traza_e0_falla_cerrado_si_la_historia_no_cuadra(monkeypatch):
    """Si el registro causal mintiera (entradas cambiadas), la comprobación falla."""
    import dataclasses

    from academic_core.domain.execution import digital2 as e0
    real = e0.historia

    def amanada(c, hasta=None):
        h = real(c, hasta)
        h.pasos = tuple(dataclasses.replace(p, entradas=tuple((r, "X") for r, _ in p.entradas))
                        if p.tipo == "puerta" else p for p in h.pasos)
        return h

    monkeypatch.setattr(e0, "historia", amanada)
    tr = e0.explicar_simulacion(_cadena())
    assert tr.verification.status.value == "FAIL" and tr.verification.failed == 1


def test_traza_e0_error_del_motor():
    from academic_core.domain.execution.digital2 import explicar_simulacion
    c = Circuito()
    c.red("a", "0")
    c.puerta(Puerta("anillo", "NOT", ("a",), "a"))           # bucle de retardo cero
    tr = explicar_simulacion(c)
    assert tr.outcome.value == "FAILED"


# -- fachada y pestaña ---------------------------------------------------------------------------
def _diseno():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="10", states="LHL")
    n = d.add_gate("NOT")
    d.connect(a, n, 0)
    o = d.add_output()
    d.connect(n, o, 0)
    return d, a, n, o


def test_fachada_paso_a_paso():
    from academic_core.application import digital_lab
    d, a, n, o = _diseno()
    v = digital_lab.preparar_paso_a_paso(d, "2", "inercial")
    assert v.total == len(v.historia) > 0
    i = next(p.i for p in v.historia.pasos if p.red == n and p.despues == "0")
    assert digital_lab.resaltado(v, i) == [a, n]
    assert f"La puerta {n} (NOT)" in digital_lab.explicar_paso(v, i)
    assert any(nombre.endswith(f"→{o}") or nombre == o for nombre, _ in v.redes)
    md = digital_lab.exportar_demostracion(v, "markdown")
    assert md.startswith("# Simulación paso a paso")
    txt = digital_lab.comprobar_paso_a_paso(v)
    assert "PASS (4 comprobaciones, 0 fallidas)" in txt and "EQUIVALENT" in txt
    v2 = digital_lab.preparar_paso_a_paso(d, "2", "inercial", hasta="12")
    assert v2.historia.traza.fin == 12 and "EQUIVALENT" in digital_lab.comprobar_paso_a_paso(v2)


def test_pestana_paso_a_paso(qtbot):
    from academic_core.ui.digital_step_view import DigitalStepView
    d, _a, n, _o = _diseno()
    marcados = []
    v = DigitalStepView(diseno=lambda: d, resaltar=marcados.append)
    qtbot.addWidget(v)
    assert not v.btn_sig.isEnabled() and v.demostracion("markdown") is None
    v.btn_preparar.click()
    assert v.btn_sig.isEnabled() and v.posicion.text().startswith("evento 0/")
    v.btn_sig.click()
    assert v.rep.pos == 1 and marcados[-1]
    v.btn_fin.click()
    assert v.rep.pos == v.vista.total
    v.btn_ant.click()
    assert v.rep.pos == v.vista.total - 1
    v.btn_inicio.click()
    assert v.rep.pos == 0 and marcados[-1] == []
    v.red.setCurrentIndex(v.red.findData(n))
    v.btn_cambio.click()
    assert v.rep.paso_actual.red == n
    assert v.tabla.rowCount() == len(v.vista.historia.inicio)
    v.paradas.setText("nada")
    v.btn_continuar.click()
    assert v.texto.toPlainText().startswith("✘")
    v.modo_estudio.setChecked(True)
    assert v.estudio is not None and v.pregunta.text()
    pos = v.rep.pos
    v.btn_sig.click()                                   # en estudio no se avanza a mano
    assert v.rep.pos == pos
    v.respuesta.setText(v.estudio._siguiente().despues)
    v.btn_responder.click()
    assert v.marcador.text() == "1/1" and v.texto.toPlainText().startswith("✔")
    v.modo_estudio.setChecked(False)
    v.btn_e0.click()
    assert "EQUIVALENT" in v.texto.toPlainText()
    assert v.demostracion("latex").startswith(r"\section*")
    v.retardo.setText("x")
    v.btn_preparar.click()
    assert v.texto.toPlainText().startswith("✘") and not v.btn_sig.isEnabled()


def test_traza_e0_falla_cerrado_si_la_historia_no_repone_la_traza(monkeypatch):
    """Si la historia repusiera otro estado (un ``despues`` cambiado), la comprobación
    frente a ``digital-trace/2`` falla."""
    import dataclasses

    from academic_core.domain.execution import digital2 as e0
    real = e0.historia

    def amanada(c, hasta=None):
        h = real(c, hasta)
        k = [p.i for p in h.pasos if p.red == "y"][-1]
        h.pasos = tuple(dataclasses.replace(p, despues="X") if p.i == k else p for p in h.pasos)
        return h

    monkeypatch.setattr(e0, "historia", amanada)
    tr = e0.explicar_simulacion(_cadena())
    malos = [e.check.what for e in tr.checks() if e.check.status.value == "FAIL"]
    assert malos == ["historia repuesta = digital-trace/2 en cada instante"]
