"""DL-7 sobre DL-4: «Muéstrame por qué» en equivalencia, banco de pruebas, aserciones y ATPG.

Las trazas E0 (``domain/execution/digital_verif.py``) anotan lo que dijo el motor de DL-4 y lo
contrastan con oráculos propios: un evaluador de puertas que no pasa por las expresiones ni por
F8-Q, y la enumeración de filas con la evaluación recursiva. Aquí se prueba:

1. el evaluador de puertas frente a las expresiones del circuito y a F8-Q (diseños aleatorios);
2. cada operación sobre casos con respuesta conocida, la reproducción desde las entradas y el
   contraejemplo de menor índice prometido por tabla, BDD y SAT;
3. que un resultado falseado (contraejemplo que no distingue, «equivalentes» cuando difieren,
   salidas de F8-Q cambiadas, vector de ATPG que no detecta, redundante que sí se detecta,
   fallo sin clase) hace fallar la traza;
4. los bordes: más de ``MAX_EXHAUSTIVO`` variables, no concluyente, bloque sin evaluador,
   motor que rechaza los datos, diseño distinto en la reproducción, textos largos por digest;
5. los botones de la UI.
"""

from __future__ import annotations

import dataclasses
import random

import pytest
from test_dl0_cierre import f8q_table, random_design
from test_dl4_ui_comprobacion import _diseno

from academic_core.application import digital_lab
from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.boolean import evaluate, parse_expr
from academic_core.domain.digital.boolean.equiv import Equivalencia, equivalencia
from academic_core.domain.digital.circuit_expr import design_to_exprs
from academic_core.domain.digital.drc import check_design
from academic_core.domain.digital.testability import Fallo, atpg
from academic_core.domain.digital.testbench import (
    con_referencia,
    ejecutar_diseno,
    exhaustivo,
)
from academic_core.domain.execution import digital_verif as V
from academic_core.domain.execution import replay
from academic_core.errors import AcademicCoreError, ValidationError


def _estados(tr):
    return [e.check.status.value for e in tr.checks()]


def _sin_errores(rng, n_in, n_g):
    while True:
        els, wires = random_design(rng, n_in, n_g)
        if not any(h.gravedad == "error" for h in check_design(els, wires)):
            return els, wires


# -- 1. el oráculo de puertas -------------------------------------------------------------------
def test_evaluador_de_puertas_frente_a_expresiones_y_f8q():
    rng = random.Random(707)
    for _ in range(40):
        els, wires = _sin_errores(rng, rng.randint(1, 4), rng.randint(1, 7))
        f = design_to_exprs(els, wires, todas=True)
        var_of = dict(f.variables)
        n = len(var_of)
        ins = list(var_of)
        tabla = f8q_table(els, wires, var_of, list(f.exprs))
        for fila in range(1 << n):
            env_id = {i: (fila >> (n - 1 - k)) & 1 for k, i in enumerate(ins)}
            vals = V.evaluar_plano(els, wires, env_id)
            env_v = {var_of[i]: b for i, b in env_id.items()}
            for g, e in f.exprs.items():
                assert vals[g] == evaluate(e, env_v) == int(fila in tabla[g]), (g, fila)


def test_evaluador_de_puertas_inyecta_fallos_y_rechaza_lo_que_no_conoce():
    els = {"A": {"type": "INPUT"}, "B": {"type": "INPUT"}, "g": {"type": "AND", "n": 2},
           "y": {"type": "OUTPUT"}}
    wires = [("A", "g", 0), ("B", "g", 1), ("g", "y", 0)]
    assert V.evaluar_plano(els, wires, {"A": 1, "B": 1})["y"] == 1
    assert V.evaluar_plano(els, wires, {"A": 1, "B": 1}, ("A", 0))["y"] == 0
    assert V.evaluar_plano(els, wires, {"A": 0, "B": 0}, ("g", 1))["y"] == 1
    raro = dict(els, g={"type": "MUX2", "n": 3})
    with pytest.raises(V.OraculoNoAplicable):
        V.evaluar_plano(raro, wires + [("A", "g", 2)], {"A": 1, "B": 1})
    bucle = {"A": {"type": "INPUT"}, "g": {"type": "AND", "n": 2}}
    with pytest.raises(V.OraculoNoAplicable):
        V.evaluar_plano(bucle, [("A", "g", 0), ("g", "g", 1)], {"A": 1})


# -- 2. operaciones -----------------------------------------------------------------------------
def test_equivalencia_texto_en_los_tres_metodos_y_reproduccion():
    for metodo in ("tabla", "bdd", "sat", "auto"):
        v = digital_lab.por_que_comprobacion("equivalencia", a="A + B", b="AB", metodo=metodo)
        assert v.traza.verification.status.value == "PASS", v.texto
        assert v.reproduccion == "EQUIVALENT"
        assert "Contraejemplo: fila 1 = 01" in v.texto
        v = digital_lab.por_que_comprobacion("equivalencia", a="(A+B)(A+C)", b="A + BC",
                                             metodo=metodo)
        assert v.traza.result.text == "equivalentes" and _estados(v.traza) == ["PASS"]


def test_el_contraejemplo_es_el_de_menor_indice_en_expresiones_aleatorias():
    """La traza contrasta la promesa del motor (contraejemplo de menor índice) con la
    enumeración: debe pasar con tabla, BDD y SAT."""
    rng = random.Random(11)
    letras = "ABCDE"

    def expr(d=0):
        if d > 2 or rng.random() < 0.3:
            v = rng.choice(letras)
            return v + ("'" if rng.random() < 0.4 else "")
        op = rng.choice([" + ", "·", " ⊕ "])
        return "(" + expr(d + 1) + op + expr(d + 1) + ")"
    probados = 0
    for _ in range(30):
        a, b = expr(), expr()
        for metodo in ("tabla", "bdd", "sat"):
            v = digital_lab.por_que_comprobacion("equivalencia", a=a, b=b, metodo=metodo)
            assert v.traza.verification.status.value == "PASS", (a, b, metodo, v.texto)
            assert v.reproduccion == "EQUIVALENT"
            probados += 1
    assert probados == 90


def test_equivalencia_con_indiferentes_y_circuitos():
    v = digital_lab.por_que_comprobacion("equivalencia", a="F(A,B) = Σm(3) + d(2)", b="A")
    assert v.traza.result.text == "equivalentes" and "indiferentes" in v.texto
    assert v.traza.verification.status.value == "PASS"
    d = _diseno()
    v = digital_lab.por_que_comprobacion("equivalencia", d, origen="circuito", b="A + C",
                                         metodo="sat")
    assert v.traza.result.text == "difieren en 100" and _estados(v.traza) == ["PASS", "PASS"]
    otro = _diseno()
    otro.disconnect("or1", 1)
    otro.connect("A", "or1", 1)
    v = digital_lab.por_que_comprobacion("equivalencia", d, origen="diseno",
                                         diseno_b=otro.to_json())
    assert v.traza.result.text.startswith("difieren") and "Primera red común" in v.texto
    assert v.traza.verification.status.value == "PASS" and v.reproduccion == "EQUIVALENT"
    with pytest.raises(ValidationError):
        digital_lab.por_que_comprobacion("equivalencia", d, origen="diseno")


def test_banco_exhaustivo_csv_y_aleatorio():
    d = _diseno()
    v = digital_lab.por_que_comprobacion("banco", d, referencia="A + C")
    assert v.traza.result.text == "7 pasan, 1 fallan"
    assert "Vector 4: A=1 B=0 C=0 → falla" in v.texto and _estados(v.traza) == ["PASS", "PASS"]
    v = digital_lab.por_que_comprobacion("banco", d, vectores="A,B,C,or1\n1,1,0,1\n0,0,1,X")
    assert v.traza.result.text == "2 pasan, 0 fallan" and v.reproduccion == "EQUIVALENT"
    v = digital_lab.por_que_comprobacion("banco", d, vectores="aleatorio", referencia="AB + C",
                                         semilla=3, cantidad=10)
    assert v.traza.result.text == "10 pasan, 0 fallan" and v.reproduccion == "EQUIVALENT"


def test_asercion_y_atpg():
    v = digital_lab.por_que_comprobacion("asercion", texto_asercion="Y -> A",
                                         definiciones="Y = A·B + C")
    assert v.traza.result.text == "no se cumple en 001" and _estados(v.traza) == ["PASS"]
    v = digital_lab.por_que_comprobacion("asercion", texto_asercion="si A·B entonces A + B")
    assert v.traza.result.text == "se cumple" and v.reproduccion == "EQUIVALENT"
    assert _estados(v.traza) == ["PASS"]
    d = _diseno()
    v = digital_lab.por_que_comprobacion("atpg", d)
    assert v.traza.result.text == "10/10 detectados, 4 vectores"
    assert _estados(v.traza) == ["PASS", "PASS", "PASS"] and v.reproduccion == "EQUIVALENT"


def test_atpg_con_redundante_y_disenos_aleatorios():
    d = DigitalDesign()
    for e in "ABC":
        d.rename(d.add_input(), e)
    for gid, kind, ins in [("na", "NOT", ("A",)), ("t1", "AND", "AB"), ("t2", "AND", ("na", "C")),
                           ("t3", "AND", "BC"), ("y", "OR", ("t1", "t2", "t3"))]:
        g = d.add_gate(kind)
        d.rename(g, gid)
        if kind != "NOT":
            d.set_arity(gid, len(ins))
        for p, s in enumerate(ins):
            d.connect(s, gid, p)
    v = digital_lab.por_que_comprobacion("atpg", d)
    assert "Redundantes: " in v.texto and "t3 s-a-0" in v.texto
    assert v.traza.verification.status.value == "PASS"
    rng = random.Random(4)
    for _ in range(12):
        els, wires = _sin_errores(rng, rng.randint(2, 4), rng.randint(2, 6))
        f = design_to_exprs(els, wires)
        tr = V.explicar_atpg((), lambda e=els, w=wires, s=f.salidas: (atpg(e, w), e, w, s))
        assert tr.verification.status.value == "PASS", tr


# -- 3. resultados falseados --------------------------------------------------------------------
def _eq_caso(a, b, metodo="tabla"):
    ea, eb = parse_expr(a), parse_expr(b)
    r = equivalencia(ea, eb, metodo)
    return r, V.oraculo_expr([ea]), V.oraculo_expr([eb]), set()


def test_equivalencia_falseada_falla():
    r, fa, fb, dc = _eq_caso("A + B", "AB")
    # contraejemplo que no distingue (fila 3: los dos valen 1)
    malo = dataclasses.replace(r, contraejemplo={"A": 1, "B": 1})
    tr = V.explicar_equivalencia((), lambda: (malo, fa, fb, dc))
    assert _estados(tr) == ["FAIL", "FAIL"] and tr.verification.status.value == "FAIL"
    # otro contraejemplo válido pero no el de menor índice (fila 2)
    malo = dataclasses.replace(r, contraejemplo={"A": 1, "B": 0})
    tr = V.explicar_equivalencia((), lambda: (malo, fa, fb, dc))
    assert _estados(tr) == ["PASS", "FAIL"]
    # «equivalentes» cuando difieren
    malo = Equivalencia(True, "bdd", r.variables, "inventado")
    tr = V.explicar_equivalencia((), lambda: (malo, fa, fb, dc))
    assert _estados(tr) == ["FAIL"]
    # «difieren» cuando son equivalentes
    r2, fa2, fb2, _ = _eq_caso("(A+B)(A+C)", "A + BC")
    malo = Equivalencia(False, "sat", r2.variables, "inventado", {"A": 0, "B": 0, "C": 0},
                        ("F",), {"F": (0, 1)})
    tr = V.explicar_equivalencia((), lambda: (malo, fa2, fb2, set()))
    assert _estados(tr) == ["FAIL", "FAIL"]


def test_banco_falseado_falla():
    d = _diseno()
    els, wires = d.datos_planos()
    inf = ejecutar_diseno(els, wires, con_referencia(exhaustivo("ABC"), {"or1": parse_expr("AB + C")}))
    oraculo = lambda env: V.evaluar_plano(els, wires, env)
    assert V.explicar_banco((), lambda: (inf, oraculo)).verification.status.value == "PASS"
    rv = inf.resultados[3]
    cambiado = dataclasses.replace(rv, obtenidas=tuple((k, 1 - v) if k == "or1" else (k, v)
                                                       for k, v in rv.obtenidas))
    inf2 = dataclasses.replace(inf, resultados=inf.resultados[:3] + (cambiado,) + inf.resultados[4:])
    tr = V.explicar_banco((), lambda: (inf2, oraculo))
    assert _estados(tr) == ["FAIL", "FAIL"]       # F8-Q «cambiado» y el veredicto ya no cuadra
    juez = dataclasses.replace(rv, ok=False, fallos=("or1",))
    inf3 = dataclasses.replace(inf, resultados=inf.resultados[:3] + (juez,) + inf.resultados[4:])
    assert _estados(V.explicar_banco((), lambda: (inf3, oraculo))) == ["PASS", "FAIL"]


def test_atpg_falseado_falla():
    d = _diseno()
    els, wires = d.datos_planos()
    inf = atpg(els, wires)
    sal = d.funcion().salidas
    f0, k0 = inf.detectados[0]
    # el vector 0 (A=1 B=1 C=0) no detecta C s-a-0
    malo = dataclasses.replace(inf, detectados=((Fallo("C", 0), 0),) + inf.detectados[1:]
                               + ((f0, k0),))
    malo = dataclasses.replace(malo, detectados=tuple(x for x in malo.detectados
                                                      if x[0] != Fallo("C", 0) or x[1] == 0))
    tr = V.explicar_atpg((), lambda: (malo, els, wires, sal))
    assert _estados(tr)[0] == "FAIL"
    # un fallo detectable declarado redundante
    f = inf.detectados[-1][0]
    malo = dataclasses.replace(inf, detectados=inf.detectados[:-1], redundantes=(f,))
    tr = V.explicar_atpg((), lambda: (malo, els, wires, sal))
    assert _estados(tr) == ["PASS", "FAIL", "PASS"]
    # un fallo que desaparece de las clases
    malo = dataclasses.replace(inf, detectados=inf.detectados[:-1])
    assert _estados(V.explicar_atpg((), lambda: (malo, els, wires, sal)))[-1] == "FAIL"


def test_asercion_falseada_falla():
    from academic_core.domain.digital.testbench import comprobar_asercion
    a = comprobar_asercion(parse_expr("A + B"), parse_expr("AB"))
    assert _estados(V.explicar_asercion((), lambda: a)) == ["PASS"]
    malo = dataclasses.replace(a, resultado=dataclasses.replace(a.resultado, equivalentes=True,
                                                                contraejemplo=None))
    assert _estados(V.explicar_asercion((), lambda: malo)) == ["FAIL"]
    otro = dataclasses.replace(a, resultado=dataclasses.replace(
        a.resultado, contraejemplo={"A": 1, "B": 0}))          # viola, pero no es la primera
    assert _estados(V.explicar_asercion((), lambda: otro)) == ["FAIL"]


# -- 4. bordes ----------------------------------------------------------------------------------
def test_mas_variables_que_la_enumeracion_no_se_da_por_verificado():
    vs = [chr(ord("A") + k) for k in range(V.MAX_EXHAUSTIVO + 1)]
    a = " + ".join(vs)
    v = digital_lab.por_que_comprobacion("equivalencia", a=a, b=a, metodo="bdd")
    assert _estados(v.traza) == ["NOT_APPLICABLE"]
    assert v.traza.verification.status.value == "NONE"
    v = digital_lab.por_que_comprobacion("equivalencia", a=a, b="·".join(vs), metodo="bdd")
    assert _estados(v.traza) == ["PASS", "NOT_APPLICABLE"]    # el contraejemplo sí se comprueba
    v = digital_lab.por_que_comprobacion("asercion", texto_asercion=f"{a} -> A")
    assert _estados(v.traza) == ["NOT_APPLICABLE"] and v.traza.verification.status.value == "NONE"


def test_no_concluyente_y_bloque_sin_evaluador():
    r = Equivalencia(None, "sat", ("A", "B"), "tope de conflictos")
    fa = fb = V.oraculo_expr([parse_expr("A")])
    tr = V.explicar_equivalencia((), lambda: (r, fa, fb, set()))
    assert tr.result.text == "no concluyente" and _estados(tr) == ["NOT_APPLICABLE"]
    assert tr.verification.status.value == "NONE"

    def no_sabe(env):
        raise V.OraculoNoAplicable("tipo de bloque MUX2 sin evaluador independiente")
    r2, fa2, _, _ = _eq_caso("A", "A")
    tr = V.explicar_equivalencia((), lambda: (r2, fa2, no_sabe, set()))
    assert _estados(tr) == ["NOT_APPLICABLE"] and "MUX2" in tr.checks()[0].check.detail


def test_motor_que_rechaza_y_reproduccion_con_otro_diseno():
    v = digital_lab.por_que_comprobacion("equivalencia", a="A +", b="A")
    assert v.traza.outcome.value == "FAILED" and v.texto.splitlines()[0].startswith("✘")
    d = _diseno()
    v = digital_lab.por_que_comprobacion("atpg", d)
    otro = _diseno()
    otro.disconnect("or1", 1)
    otro.connect("A", "or1", 1)
    rep = replay(v.traza, lambda t: V.reproducir(
        t, lambda op, ent: digital_lab._ejecutar_comprobacion(op, dict(ent), otro, {})))
    assert rep.status == "RESULT_DIFFERS"
    movido = _diseno()                       # misma función, otro archivo: tampoco vale
    movido.elements["and1"]["x"] = 40
    rep = replay(v.traza, lambda t: V.reproducir(
        t, lambda op, ent: digital_lab._ejecutar_comprobacion(op, dict(ent), movido, {})))
    assert rep.status == "RESULT_DIFFERS"
    with pytest.raises(ValidationError):
        digital_lab.por_que_comprobacion("atpg")
    with pytest.raises(ValidationError):
        digital_lab.por_que_comprobacion("riesgos")
    with pytest.raises(AcademicCoreError):
        V.reproducir("no es una traza", lambda *a: None)


def test_textos_largos_van_por_digest():
    d = _diseno()
    filas = "\n".join([f"{(i >> 2) & 1},{(i >> 1) & 1},{i & 1},{int(((i >> 2) & (i >> 1) & 1) or i & 1)}"
                       for i in range(8)] * 8)
    csv = "A,B,C,or1\n" + filas
    assert len(csv) > 200
    v = digital_lab.por_que_comprobacion("banco", d, vectores=csv)
    nombres = [k for k, _ in v.traza.inputs]
    assert "vectores.sha256" in nombres and "vectores" not in nombres
    assert v.traza.result.text == "64 pasan, 0 fallan" and v.reproduccion == "EQUIVALENT"
    rep = replay(v.traza, lambda t: V.reproducir(
        t, lambda op, ent: digital_lab._ejecutar_comprobacion(op, dict(ent), d, {})))
    assert rep.status == "RESULT_DIFFERS"     # sin el texto original no se reproduce


# -- 5. UI --------------------------------------------------------------------------------------
def test_botones_de_la_ui(qtbot):
    from academic_core.ui.digital_check_view import DigitalCheckView
    d = _diseno()
    v = DigitalCheckView(diseno=lambda: d)
    qtbot.addWidget(v)
    v.a.setText("A + B")
    v.b.setText("AB")
    v.btn_por_que_eq.click()
    assert "Contraejemplo: fila 1" in v.eq_txt.toPlainText()
    assert "verificación PASS" in v.eq_txt.toPlainText()
    v.referencia.setText("A + C")
    v.btn_por_que_banco.click()
    assert "Vector 4" in v.banco_txt.toPlainText()
    v.asercion.setText("si A·B entonces Y")
    v.defs.setPlainText("Y = A·B + C")
    v.btn_por_que_aser.click()
    assert "Resultado: ✔ Se cumple siempre" in v.aser_txt.toPlainText()
    v.btn_por_que_test.click()
    assert "Cobertura 100.0 %" in v.test_txt.toPlainText()
    sin = DigitalCheckView()
    qtbot.addWidget(sin)
    sin.btn_por_que_test.click()
    assert sin.test_txt.toPlainText().startswith("✘")


# -- 6. traza E0 de la simplificación algebraica (DL-1) -----------------------------------------
def test_simplificacion_e0_en_expresiones_y_funciones():
    from academic_core.domain.execution import digital_logica as L
    rng = random.Random(23)
    casos = ["A'BC + AB'C + ABC' + ABC", "F(A,B,C) = Σm(1,3) + d(5,7)", "A + A", "A·1",
             "F(A,B,C,D) = ΠM(0,2,8,10)", "(A + B)(A + C)"]
    for _ in range(15):
        casos.append(" + ".join("".join(v + ("'" if rng.random() < 0.5 else "")
                                        for v in rng.sample("ABCD", rng.randint(1, 3)))
                                for _ in range(rng.randint(1, 4))))
    for t in casos:
        for objetivo in ("sop", "pos"):
            tr = L.explicar_simplificacion(t, objetivo)
            assert tr.verification.status.value == "PASS", (t, objetivo)
            assert _estados(tr) == ["PASS"] * 3
            assert replay(tr, L.reproducir).status == "EQUIVALENT"
            vista = digital_lab.reducir(t, objetivo)
            assert tr.result.text == vista.final        # la misma reducción que la pestaña
            assert sum(e.kind.value == "STEP" for e in tr.events) == len(vista.pasos) + 1
    v = digital_lab.por_que("algebra", "A + A")
    assert "Idempotencia" in v.texto and v.reproduccion == "EQUIVALENT"
    tr = L.explicar_simplificacion("A +")
    assert tr.outcome.value == "FAILED"
    with pytest.raises(AcademicCoreError):
        L.explicar_simplificacion("A", "xor")


def test_simplificacion_falseada_falla(monkeypatch):
    from academic_core.domain.execution import digital_logica as L
    real = L.resolver_simplificacion

    def amanar(cambio):
        def f(texto, objetivo="sop"):
            r, nota, names, unos, dc = real(texto, objetivo)
            return cambio(r), nota, names, unos, dc
        return f
    # un paso que no es equivalente (el «después» del paso 1 cambiado, cadena incluida)
    def paso_malo(r):
        p = r.pasos[0]
        malo = dataclasses.replace(p, despues=parse_expr("A"))
        r.pasos = [malo] + r.pasos[1:]
        return r
    monkeypatch.setattr(L, "resolver_simplificacion", amanar(paso_malo))
    tr = L.explicar_simplificacion("A'BC + AB'C + ABC' + ABC")
    assert _estados(tr)[:2] == ["FAIL", "FAIL"]
    # un subtérmino que no es equivalente, con la cadena intacta
    def sub_malo(r):
        r.pasos = [dataclasses.replace(r.pasos[0], sub_despues=parse_expr("B'"))] + r.pasos[1:]
        return r
    monkeypatch.setattr(L, "resolver_simplificacion", amanar(sub_malo))
    assert _estados(L.explicar_simplificacion("A + A")) == ["PASS", "FAIL", "PASS"]
    # un resultado que no da la función
    def final_malo(r):
        r.final = parse_expr("A'")
        return r
    monkeypatch.setattr(L, "resolver_simplificacion", amanar(final_malo))
    assert _estados(L.explicar_simplificacion("A + A")) == ["FAIL", "PASS", "FAIL"]


def test_simplificacion_con_muchas_variables_no_se_da_por_verificada():
    from academic_core.domain.execution import digital_logica as L
    vs = [chr(ord("A") + k) for k in range(L.MAX_ENUMERAR + 1)]
    tr = L.explicar_simplificacion(" + ".join(vs))
    assert _estados(tr) == ["PASS", "NOT_APPLICABLE", "NOT_APPLICABLE"]


def test_boton_por_que_del_algebra(qtbot):
    from academic_core.ui.digital_boolean_view import DigitalBooleanView
    v = DigitalBooleanView()
    qtbot.addWidget(v)
    v.entrada.setText("A + A")
    v.btn_por_que.click()
    assert "Traza E0 digital.boolean-simplify" in v.detalle.toPlainText()
    v.entrada.setText("A +")
    v.btn_por_que.click()
    assert v.detalle.toPlainText().startswith("✘") or "✘" in v.detalle.toPlainText()


# -- 7. contraejemplo en el esquema (DL-4 §11.2) ------------------------------------------------
def test_contraejemplo_en_esquema_de_la_fachada():
    d = _diseno()
    r = digital_lab.comprobar_circuito(d, "A + C")
    entradas, ids = digital_lab.contraejemplo_en_esquema(r, d, "circuito", "A + C")
    assert entradas == {"A": 1, "B": 0, "C": 0} and ids == ["or1"]
    vals = V.evaluar_plano(*d.datos_planos(), entradas)       # el circuito da 0 donde A + C da 1
    assert vals["or1"] == 0
    otro = _diseno()
    otro.disconnect("or1", 1)
    otro.connect("A", "or1", 1)
    r = digital_lab.comprobar_circuitos(d.to_json(), otro.to_json())
    entradas, ids = digital_lab.contraejemplo_en_esquema(r, d, "diseno")
    va = V.evaluar_plano(*d.datos_planos(), entradas)
    vb = V.evaluar_plano(*otro.datos_planos(), entradas)
    assert ids and all(va[g] != vb[g] for g in ids) and "or1" in ids
    assert all(va[g] == vb[g] for g in va if g in vb and g not in ids)
    assert digital_lab.contraejemplo_en_esquema(r, d, "texto") is None
    igual = digital_lab.comprobar_circuito(d, "AB + C")
    assert digital_lab.contraejemplo_en_esquema(igual, d, "circuito", "AB + C") is None


def test_ver_contraejemplo_en_el_editor(qtbot, tmp_path):
    from test_ux_engineering import _core

    from academic_core.ui.logic_analyzer import LogicAnalyzerPanel
    panel = LogicAnalyzerPanel(_core(tmp_path))
    qtbot.addWidget(panel)
    canvas = panel.editor.canvas
    canvas.set_design(_diseno())
    c = panel.check
    c.origen.setCurrentIndex(c.origen.findData("circuito"))
    c.b.setText("AB + C")
    c.btn_eq.click()
    assert not c.btn_contraejemplo.isEnabled()           # equivalentes: nada que ver
    c.b.setText("A + C")
    c.btn_eq.click()
    assert c.btn_contraejemplo.isEnabled()
    c.btn_contraejemplo.click()
    assert panel.tabs.currentWidget() is panel.editor
    assert canvas.live and canvas.resaltados == frozenset({"or1"})
    assert canvas.live_inputs == {"A": 1, "B": 0, "C": 0}
    assert canvas._live_values["or1"] == 0                # donde A + C valdría 1 (sin cable de salida)
    c.origen.setCurrentIndex(c.origen.findData("texto"))
    c.btn_eq.click()
    assert not c.btn_contraejemplo.isEnabled()


# -- 8. pulsador temporizado del modo en vivo (lo que DL-3 dejó para DL-7) ----------------------
def test_pulsador_temporizado(qtbot):
    from PySide6.QtCore import QPoint, Qt

    from academic_core.ui.digital_editor import DigitalEditorView
    v = DigitalEditorView()
    qtbot.addWidget(v)
    d = _diseno()
    for k, (x, y) in {"A": (0, 0), "B": (0, 6), "C": (0, 12), "and1": (8, 2), "or1": (16, 6)}.items():
        d.elements[k].update(x=x, y=y)
    v.set_design(d)
    v.set_live(True)
    v.flush_drc()
    assert v._live_values["or1"] == 0
    v.pulsar("C", 60)
    assert v.live_inputs["C"] == 1 and v._live_values["or1"] == 1
    v.pulsar("C", 60)                                   # pulsado: no se acumula
    assert v.live_inputs["C"] == 1
    qtbot.waitUntil(lambda: v.live_inputs["C"] == 0, timeout=2000)
    assert v._live_values["or1"] == 0
    v.toggle_input("A")
    v.toggle_input("B")
    v.pulsar("A", 60)                                   # vuelve al valor de antes (1), no a 0
    assert v.live_inputs["A"] == 0
    qtbot.waitUntil(lambda: v.live_inputs["A"] == 1, timeout=2000)
    v.pulsar("and1", 60)                                # no es una entrada: nada
    assert "and1" not in v.live_inputs
    # Mayús + clic sobre la entrada pulsa; clic normal conmuta
    v.PULSO_MS = 60
    caja = __import__("academic_core.ui.digital_geometria", fromlist=["caja"]).caja(
        v.design.elements["B"])
    u = v.vp.unit()
    p = QPoint(int(v.vp.pan_x + (caja.x0 + caja.x1) / 2 * u), int(v.vp.pan_y + (caja.y0 + caja.y1) / 2 * u))
    assert v.element_at(p) == "B"
    qtbot.mouseClick(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, p)
    assert v.live_inputs["B"] == 0
    qtbot.waitUntil(lambda: v.live_inputs["B"] == 1, timeout=2000)
    qtbot.mouseClick(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    assert v.live_inputs["B"] == 0                      # clic normal: conmuta y se queda
    qtbot.wait(150)
    assert v.live_inputs["B"] == 0
