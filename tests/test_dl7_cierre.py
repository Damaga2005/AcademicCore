# SPDX-License-Identifier: MIT
"""DL-7, cierre: trazas E0 de la lógica combinacional (``execution/digital_logica.py``),
«Muéstrame por qué», reproducción animada, PDF y resaltado con color propio.

Oráculos independientes de las explicaciones:

- ``eval`` de Python sobre la expresión traducida a ``and/or/not`` (no usa el lector ni el
  motor del laboratorio) para la tabla y las formas canónicas;
- fuerza bruta de los 3ⁿ cubos (escrita aquí, aparte de la del módulo) para los primos;
- ``pypdf`` (fijado en ``requirements-lock.txt``) para leer el PDF.
"""

from __future__ import annotations

import random
import re
from itertools import product

import pytest

from academic_core.domain.execution import ExecutionTrace, replay
from academic_core.domain.execution import digital_logica as L
from academic_core.errors import ValidationError


def _py(expr: str, nombres: tuple[str, ...]) -> list[int]:
    """Valor por fila con ``eval`` de Python: ``A'`` → ``(not A)``, yuxtaposición → ``and``."""
    t = expr.replace(" ", "").replace("·", "")
    t = re.sub(r"([A-Z])'", r"(not \1)", t)
    t = re.sub(r"\)\(", ") and (", t)
    t = re.sub(r"([A-Z\)])(?=[A-Z\(])", r"\1 and ", t)
    t = t.replace("+", " or ")
    out = []
    for i in range(2 ** len(nombres)):
        env = {v: bool((i >> (len(nombres) - 1 - k)) & 1) for k, v in enumerate(nombres)}
        out.append(int(eval(t, {"__builtins__": {}}, env)))
    return out


def _sop_aleatoria(rng, nombres):
    terminos = []
    for _ in range(rng.randint(1, 4)):
        vs = rng.sample(nombres, rng.randint(1, len(nombres)))
        terminos.append("".join(v + ("'" if rng.random() < 0.5 else "") for v in sorted(vs)))
    return " + ".join(terminos)


def _fila(tr, i):
    return next(e for e in tr.events if e.kind.value == "STEP"
                and any(n == "fila" and int(v.number) == i for n, v in e.values))


@pytest.mark.parametrize("semilla", range(25))
def test_tabla_y_canonicas_frente_a_eval_de_python(semilla):
    rng = random.Random(semilla)
    nombres = ("A", "B", "C", "D")[: rng.randint(2, 4)]
    expr = _sop_aleatoria(rng, list(nombres))
    texto = f"F({','.join(nombres)}) = {expr}"
    ref = _py(expr, nombres)
    tr = L.explicar_tabla(texto)
    assert tr.verification.status.value == "PASS" and tr.verification.failed == 0
    for i, v in enumerate(ref):
        assert _fila(tr, i).result.text == str(v), (texto, i)
    unos = [i for i, v in enumerate(ref) if v]
    res = next(e for e in tr.events if e.kind.value == "RESULT")
    assert res.result.text == "Σm(" + ",".join(map(str, unos)) + ")"
    can = L.explicar_canonica(texto)
    assert can.verification.status.value == "PASS"
    filas_m = [int(v.number) for e in can.events for n, v in e.values if n == "fila"
               and e.title.endswith(tuple("'ABCD"))]
    assert sorted(set(filas_m)) == unos
    for t in (tr, can):
        assert replay(t, L.reproducir).status == "EQUIVALENT"
        assert ExecutionTrace.from_json(t.to_json()).digest() == t.digest()


def _primos(n, objetivo, dc):
    cubos = []
    for trits in product("01-", repeat=n):
        cs = {int("".join(b), 2) for b in product(*[("0", "1") if t == "-" else (t,) for t in trits])}
        if cs <= objetivo | dc:            # convenio clásico: también primos solo de d
            cubos.append(frozenset(cs))
    return {c for c in cubos if not any(c < o for o in cubos)}


@pytest.mark.parametrize("semilla", range(20))
@pytest.mark.parametrize("forma", ["sop", "pos"])
def test_karnaugh_y_qm_frente_a_fuerza_bruta(semilla, forma):
    rng = random.Random(1000 + semilla)
    n = rng.randint(2, 4)
    filas = list(range(2 ** n))
    unos = sorted(rng.sample(filas, rng.randint(1, 2 ** n - 1)))
    resto = [i for i in filas if i not in unos]
    dc = sorted(rng.sample(resto, min(len(resto) - 1, rng.randint(0, 2)))) if len(resto) > 1 else []
    nombres = "ABCD"[:n]
    texto = f"F({','.join(nombres)}) = Σm({','.join(map(str, unos))})" + (
        f" + d({','.join(map(str, dc))})" if dc else "")
    objetivo = set(unos) if forma == "sop" else set(filas) - set(unos) - set(dc)
    km, qm = L.explicar_karnaugh(texto, forma), L.explicar_qm(texto, forma)
    for t in (km, qm):
        assert t.outcome.value == "SUCCESS" and t.verification.status.value == "PASS", texto
        assert replay(t, L.reproducir).status == "EQUIVALENT"
    primos = next(e for e in qm.events if e.title.startswith("Primos: "))
    assert int(primos.values[0][1].number) == len(_primos(n, objetivo, set(dc)))
    # la solución (texto del RESULT) se vuelve a evaluar con eval de Python
    sol = next(e for e in km.events if e.kind.value == "RESULT").result.text
    val = _py(sol, tuple(nombres))
    assert all(val[i] == (i in unos) for i in filas if i not in dc), (texto, forma, sol)


def test_errores_y_casos_limite():
    assert L.explicar_tabla("A +").outcome.value == "FAILED"
    assert L.explicar_karnaugh("F(A) = Σm(1)").outcome.value == "FAILED"      # 1 variable: sin mapa
    for mal in ("", "x" * 401):
        with pytest.raises(ValidationError):
            L.explicar_tabla(mal)
    with pytest.raises(ValidationError):
        L.reproducir(L.explicar_tabla("A")._replace() if False else "no")
    sig = L.explicar_tabla("F(A,B) = Σm(1,2)")
    na = [e for e in sig.checks() if e.check.status.value == "NOT_APPLICABLE"]
    # dada por índices no hay expresión que comprobar: la verificación queda en NONE, no en PASS
    assert len(na) == 1 and sig.verification.status.value == "NONE"
    grande = L.explicar_tabla("F(A,B,C,D,E,G,H) = A")
    assert any(e.kind.value == "WARNING" for e in grande.events)
    nueve = L.explicar_qm("F(A,B,C,D,E,G,H,I,J) = Σm(0,1,3)")
    assert any(e.check.status.value == "NOT_APPLICABLE" for e in nueve.checks())


def test_traza_falla_cerrado_si_el_motor_mintiera(monkeypatch):
    """Si ``tabla_a_funcion_pasos`` y ``sop_canonica`` dieran otra función, las comprobaciones
    por evaluación fila a fila fallan."""
    from academic_core.domain.digital.boolean import parse_expr
    monkeypatch.setattr(L, "sop_canonica", lambda t: parse_expr("A"))
    tr = L.explicar_canonica("F(A,B) = Σm(1,2)")
    assert tr.verification.status.value == "FAIL"
    monkeypatch.setattr(L, "intermediate_columns", lambda e, n: (("A'B", (0, 1, 2, 3)),))
    assert L.explicar_tabla("A'B + AB'").verification.status.value == "FAIL"


def test_por_que_de_la_fachada():
    from academic_core.application import digital_lab
    v = digital_lab.por_que("tabla", "A'B + AC", fila=5)
    assert v.texto.startswith("Fila 5 = 101: F = 1\n    A' = 0; AC = 1; A'B = 0; A'B + AC = 1")
    assert v.reproduccion == "EQUIVALENT" and "verificación PASS" in v.texto
    assert "Fila 0" not in v.texto
    assert "Petrick" in digital_lab.por_que("qm", "F(A,B,C)=Σm(0,1,2,5,6,7)").texto
    with pytest.raises(ValidationError):
        digital_lab.por_que("nada", "A")
    with pytest.raises(ValidationError):
        digital_lab.por_que("tabla", "A", fila=9)


# -- interfaz -------------------------------------------------------------------------------------
def _diseno():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="10", states="LHLH")
    n = d.add_gate("NOT")
    d.connect(a, n, 0)
    o = d.add_output()
    d.connect(n, o, 0)
    return d, a, n, o


def test_reproduccion_animada(qtbot):
    from academic_core.ui.digital_step_view import DigitalStepView
    d, *_ = _diseno()
    v = DigitalStepView(diseno=lambda: d)
    qtbot.addWidget(v)
    assert not v.btn_reproducir.isEnabled()
    v.btn_preparar.click()
    v.velocidad.setValue(50)
    v.btn_reproducir.click()
    assert v.btn_reproducir.text() == "Pausa"
    qtbot.waitUntil(lambda: v.rep.pos == v.vista.total, timeout=10_000)
    qtbot.waitUntil(lambda: not v.btn_reproducir.isChecked(), timeout=2_000)
    assert v.btn_reproducir.text() == "Reproducir"
    v.btn_reproducir.click()                         # desde el final vuelve a empezar
    assert v.rep.pos == 0
    qtbot.waitUntil(lambda: 0 < v.rep.pos, timeout=2_000)
    v.btn_reproducir.click()                         # pausa
    pos = v.rep.pos
    qtbot.wait(200)
    assert v.rep.pos == pos and not v._timer.isActive()
    v.modo_estudio.setChecked(True)
    v.btn_reproducir.click()                         # en modo estudio no se reproduce
    assert not v.btn_reproducir.isChecked()


def test_pdf_de_la_demostracion(qtbot, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from academic_core.ui.digital_step_view import DigitalStepView
    d, _a, n, _o = _diseno()
    v = DigitalStepView(diseno=lambda: d)
    qtbot.addWidget(v)
    assert v.demostracion_pdf(tmp_path / "x.pdf") is None
    v.btn_preparar.click()
    ruta = v.demostracion_pdf(tmp_path / "demo.pdf")
    texto = " ".join(" ".join(p.extract_text() for p in pypdf.PdfReader(ruta).pages).split())
    # pypdf devuelve algunos signos (paréntesis, «=») como glifos privados: se buscan palabras
    assert "Simulación paso a paso" in texto and f"La puerta {n}" in texto
    assert v.vista.historia.traza.digest[:16] in texto


def test_resaltado_con_color_propio(qtbot):
    from PySide6.QtGui import QColor

    from academic_core.ui.digital_editor import DigitalEditorView
    from academic_core.ui.digital_step_view import DigitalStepView
    from academic_core.ui.theme import current_tokens
    d, a, n, _o = _diseno()
    canvas = DigitalEditorView()
    qtbot.addWidget(canvas)
    canvas.set_design(d)
    canvas.resize(900, 600)
    canvas.show()
    v = DigitalStepView(diseno=lambda: canvas.design, resaltar=canvas.resaltar)
    qtbot.addWidget(v)
    v.btn_preparar.click()
    v.red.setCurrentIndex(v.red.findData(n))
    v.btn_cambio.click()                         # U → 1 del arranque: sin causa, solo la puerta
    assert canvas.resaltados == {n}
    v.btn_cambio.click()                         # el siguiente lo causa la entrada
    assert canvas.resaltados == {a, n} and not canvas.selection   # no toca la selección
    img = canvas.grab().toImage()
    halo = QColor(current_tokens().warning_ink)
    cerca = sum(1 for x in range(0, img.width(), 2) for y in range(0, img.height(), 2)
                if all(abs(c1 - c2) < 40 for c1, c2 in zip(img.pixelColor(x, y).getRgb()[:3],
                                                           halo.getRgb()[:3])))
    assert cerca > 20
    canvas.resaltar([])
    img = canvas.grab().toImage()
    assert not any(img.pixelColor(x, y) == halo for x in range(0, img.width(), 2)
                   for y in range(0, img.height(), 2))


def test_muestrame_por_que_en_las_pestanas(qtbot):
    from academic_core.ui.digital_karnaugh_view import DigitalKarnaughView
    from academic_core.ui.digital_truth_view import DigitalTruthTableView
    t = DigitalTruthTableView()
    qtbot.addWidget(t)
    assert t.por_que() is None
    t.entrada.setText("A'B + AC")
    t.btn.click()
    t.tabla.selectRow(5)
    assert t.por_que().startswith("Fila 5 = 101")
    t.tabla.clearSelection()
    assert "Fila 7" in t.por_que()
    t.btn_por_que_canon.click()
    assert "suma de los minitérminos" in t.por_que_txt.toPlainText()
    k = DigitalKarnaughView()
    qtbot.addWidget(k)
    k.entrada.setText("F(A,B,C,D) = Σm(0,1,2,5,8,9,10)")
    k.btn_por_que.click()
    txt = k.detalle.toPlainText()
    assert "— Mapa de Karnaugh —" in txt and "primos = fuerza bruta" in txt and "✘" not in txt


def test_por_que_desde_temporizacion_abre_el_paso_a_paso(qtbot):
    from academic_core.ui.digital_check_view import DigitalCheckView
    from academic_core.ui.digital_step_view import DigitalStepView
    d, _a, n, _o = _diseno()
    c = DigitalCheckView(diseno=lambda: d)
    s = DigitalStepView(diseno=lambda: d)
    qtbot.addWidget(c)
    qtbot.addWidget(s)
    c.por_que_simulacion.connect(s.desde_simulacion)
    c.retardo.setText("3")
    c.btn_por_que.click()
    assert s.vista is not None and s.retardo.text() == "3"
    assert s.rep.paso_actual.red == n                   # el último cambio de la salida
    assert s.rep.paso_actual.i == max(p.i for p in s.vista.historia.pasos if p.red == n and p.cambia)


def test_comprobaciones_de_mapa_qm_y_canonica_fallan_cerrado(monkeypatch):
    import dataclasses

    from academic_core.domain.digital.boolean.qm import Implicante
    real_mapa, real_qm = L.mapa, L.quine_mccluskey

    class _Mapa:                       # el mapa real con una solución amañada (todo el mapa)
        def __init__(self, m):
            self.m = m

        def __getattr__(self, k):
            return getattr(self.m, k)

        def resolver(self, *a):
            r = self.m.resolver(*a)
            todo = Implicante(self.m.n, 0, (1 << self.m.n) - 1)
            sol = dataclasses.replace(r.soluciones[0], implicantes=(todo,))
            return dataclasses.replace(r, soluciones=(sol, *r.soluciones[1:]))

    monkeypatch.setattr(L, "mapa", lambda *a: _Mapa(real_mapa(*a)))
    tr = L.explicar_karnaugh("F(A,B,C) = Σm(1,3)")
    assert [e.check.what for e in tr.checks() if e.check.status.value == "FAIL"] == [
        "cada grupo: 2^k celdas de un cubo, sin celdas prohibidas"]
    monkeypatch.setattr(L, "mapa", real_mapa)

    def qm_sin_un_primo(*a, **k):
        r = real_qm(*a, **k)
        return dataclasses.replace(r, primos=r.primos[1:])

    monkeypatch.setattr(L, "quine_mccluskey", qm_sin_un_primo)
    tr = L.explicar_qm("F(A,B,C) = Σm(0,1,2,5,6,7)")
    assert [e.check.what for e in tr.checks() if e.check.status.value == "FAIL"] == [
        "primos = fuerza bruta sobre los 3^n cubos"]
    monkeypatch.setattr(L, "quine_mccluskey", real_qm)

    real_parse = L.parse_function

    class _Tabla:                      # una tabla que da una fila como 1 y como 0 a la vez
        def __init__(self, t):
            self.t = t

        def __getattr__(self, k):
            return getattr(self.t, k)

        def maxterms(self, *a):
            return (*self.t.maxterms(*a), self.t.minterms(*a)[0])

    class _Spec:
        def __init__(self, sp):
            self.sp = sp

        def __getattr__(self, k):
            return getattr(self.sp, k)

        def table(self):
            return _Tabla(self.sp.table())

    monkeypatch.setattr(L, "parse_function", lambda t: _Spec(real_parse(t)))
    tr = L.explicar_canonica("F(A,B) = Σm(1,2)")
    assert "Σm, ΠM y d parten las filas" in [e.check.what for e in tr.checks()
                                               if e.check.status.value == "FAIL"]


def test_la_traza_del_mapa_da_la_solucion_1_de_la_pestana():
    from academic_core.application import digital_lab
    texto = "F(A,B,C) = Σm(0,1,2,5,6,7)"                    # dos soluciones mínimas
    v = digital_lab.karnaugh(texto)
    assert len(v.soluciones) == 2
    res = next(e for e in L.explicar_karnaugh(texto).events if e.kind.value == "RESULT")
    assert res.title == f"F = {v.soluciones[0]}"


def test_por_que_va_al_ultimo_cambio_de_una_salida_no_al_final(qtbot):
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.ui.digital_step_view import DigitalStepView
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    d.set_stimulus(a, mode="pattern", start="0", step="10", states="LHLH")   # b = 0: la AND no cambia
    g = d.add_gate("AND")
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    o = d.add_output()
    d.connect(g, o, 0)
    s = DigitalStepView(diseno=lambda: d)
    qtbot.addWidget(s)
    s.desde_simulacion("1", "inercial")
    assert s.rep.paso_actual.red == g and s.rep.pos < s.vista.total


# -- calculadoras (digital.calc.*) ---------------------------------------------------------------
def _defectos(cid):
    from academic_core.application import digital_calc as C
    return {c[0]: c[3] for c in C.calculadora(cid).campos}


def test_todas_las_calculadoras_tienen_traza_e0_reproducible():
    """Con sus valores por defecto: la traza registra el mismo valor y el mismo sello que la
    calculadora llamada directamente, y se reproduce desde sus entradas."""
    from academic_core.application import digital_calc as C
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input()
    g = d.add_gate("NOT")
    d.connect(a, g, 0)
    o = d.add_output()
    d.connect(g, o, 0)
    for c in C.CALCULADORAS:
        vals = _defectos(c.id)
        dis = d if c.circuito else None
        directo = C.calcular(c.id, vals, dis)
        v = C.por_que(c.id, vals, dis)
        assert v.traza.operation == f"digital.calc.{c.id}" and v.reproduccion == "EQUIVALENT", c.id
        res = next(e for e in v.traza.events if e.kind.value == "RESULT")
        assert res.result.text == directo.valor[:512], c.id
        esperado = {True: "PASS", False: "FAIL", None: "NONE"}[directo.verificado]
        assert v.traza.verification.status.value == esperado, c.id
        pasos = [e.title for e in v.traza.events if e.kind.value == "STEP"]
        assert len(pasos) == min(len(directo.pasos), 400), c.id


def test_calculo_tipos_errores_y_diseno():
    import json

    from academic_core.application import digital_calc as C
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.execution.digital_calc import reproducir_calculo
    v = C.por_que("hamming", {**_defectos("hamming"), "secded": True})
    assert "SECDED" in v.texto or "(8,4)" in v.texto
    assert dict(v.traza.inputs)["v.secded"].text == json.dumps(True)        # el tipo no se pierde
    mal = C.por_que("bases", {**_defectos("bases"), "numero": "zz"})
    assert mal.traza.outcome.value == "FAILED" and mal.texto.startswith("✘")
    with pytest.raises(ValidationError):
        reproducir_calculo(L.explicar_tabla("A"), lambda *a: None)
    d = DigitalDesign()
    d.add_input()
    with pytest.raises(ValidationError):
        C.por_que("costes", _defectos("costes"))                           # sin diseño


def test_muestrame_por_que_en_calculadoras(qtbot):
    from academic_core.ui.digital_calc_view import DigitalCalcView
    v = DigitalCalcView()
    qtbot.addWidget(v)
    v.elegir("gray")
    v.btn_por_que.click()
    assert "Traza E0 digital.calc.gray" in v.pasos.toPlainText()


def test_subtermino_resaltado_en_el_algebra(qtbot):
    from academic_core.application import digital_lab
    from academic_core.ui.digital_boolean_view import DigitalBooleanView
    r = digital_lab.reducir("A'BC + AB'C + ABC' + ABC")
    con = [p for p in r.pasos if p.pos_sub >= 0]
    assert con
    for p in con:                                  # la posición señala de verdad el subtérmino
        assert p.antes[p.pos_sub:p.pos_sub + len(p.subtermino)] == p.subtermino
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.entrada.setText("A'BC + AB'C + ABC' + ABC")
    v.btn.click()
    k = r.pasos.index(con[0])
    v.lista.setCurrentRow(k)
    html = v.expr_paso.text()
    from html import escape
    assert "<span" in html and ">" + escape(con[0].subtermino) + "</span>" in html


def test_calculo_sello_discrepa_sin_segundo_camino_y_otro_diseno():
    from academic_core.application import digital_calc as C
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.calc.comun import Resultado
    from academic_core.domain.execution.digital_calc import explicar_calculo
    for ver, estado, check in ((False, "FAIL", "FAIL"), (None, "NONE", "NOT_APPLICABLE")):
        tr = explicar_calculo("x", {}, lambda v=ver: Resultado("T", "1", ["p"], v, "m" if v is not None else ""))
        assert tr.verification.status.value == estado
        assert tr.checks()[0].check.status.value == check
    d1, d2 = DigitalDesign(), DigitalDesign()
    for d in (d1, d2):
        a = d.add_input()
        g = d.add_gate("NOT")
        d.connect(a, g, 0)
        o = d.add_output()
        d.connect(g, o, 0)
    d2.add_gate("AND")
    v = C.por_que("costes", _defectos("costes"), d1)
    assert v.reproduccion == "EQUIVALENT" and C.reproducir(v.traza, d1).digest() == v.traza.digest()
    otro = C.reproducir(v.traza, d2)            # con otro diseño la reproducción falla (cerrado)
    assert otro.outcome.value == "FAILED" and "diseño" in otro.events[-1].error.message
