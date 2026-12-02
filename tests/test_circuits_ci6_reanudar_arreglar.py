# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2/§8.14: resultados parciales, reanudación y «arreglar»
(dominio y cola de `application`; la pantalla, en `test_circuits_ci6_ui_cola.py`).

Oráculos:

- **reanudar**: la corrida entera, sin cortes, del mismo circuito y análisis.
  Se corta en un punto de control **elegido** (el callback de progreso pide
  cancelar al llegar a él), se reanuda con el estado guardado y el resultado
  tiene que ser **el mismo** (puntos, medidas y huella) con el motor exacto;
  con el motor rápido el Monte Carlo coincide a 10⁻¹² relativo (su
  `OpRepetido` corrige sellos sobre la primera muestra que ve: otra base,
  otro redondeo, y se dice). Además: la corrida reanudada no repite lo hecho
  (cuenta de puntos de control) y un estado de otro circuito no se usa;
- **parciales**: los parciales que llegan son prefijos del resultado final;
- **arreglar**: el DRC (§7.8), que es otro código que el MNA: tras aplicar
  el arreglo ya no sale el error que lo propuso y la simulación corre; la
  R añadida está donde dice su descripción y el original no cambia.

Límites: circuitos concretos; aquí la reanudación de TRAN y del Monte Carlo
ampliado (la del AC exacto, el peor caso y el paramétrico por familias, en
`test_circuits_ci6_reanudar_otros.py`); el OP y el barrido DC se repiten
enteros y se prueba que no recuperan nada.
"""

from __future__ import annotations

import time
from decimal import Decimal as D

import pytest

from academic_core.application.simulacion_cola import ColaSimulacion
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_arreglos as A
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.drc_electrico import reglas
from academic_core.domain.circuits.circuits.sim_control import (
    Control, SimulacionCancelada, SimulacionTiempoAgotado,
)
from academic_core.domain.circuits.circuits.simulacion import (
    Analisis, SimulacionSinSolucion, corre,
)
from academic_core.domain.circuits.units import parse_quantity as q


def rc() -> Circuit:
    c = Circuit("rc")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"),
                              "freq": D(500), "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "i", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    return c


def divisor() -> Circuit:
    c = Circuit("div")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "n", "2": "0"}))
    return c


def escalera(n: int) -> Circuit:
    c = Circuit(f"escalera{n}")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        c.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return c


TRAN = {"mira": "out", "tstop": "0.001", "h": "0.000005", "motor": "exacto"}
TRAN_BDF2 = {**TRAN, "metodo": "BDF2", "paso": "adaptativo", "h": "0.00005"}
MC = {"vars": {"R1": {"tipo": "triangular", "min": 900, "moda": 1000, "max": 1100},
               "R2": {"tipo": "uniforme", "min": 950, "max": 1050}},
      "n": 30, "semilla": 5, "mira": ["n"], "motor": "exacto"}


def _corta_en(circuito, analisis, etiqueta: str, cuantos: int) -> Control:
    """Corre hasta el punto `cuantos` con esa etiqueta y cancela allí."""
    vistos = []
    ctl = Control()

    def progreso(e, h, n):
        if e.startswith(etiqueta):
            vistos.append(h)
            if len(vistos) == cuantos:
                ctl.cancelar.set()
    ctl.progreso = progreso
    with pytest.raises(SimulacionCancelada):
        corre(circuito, analisis, control=ctl)
    return ctl


def _igual(a, b) -> None:
    assert a.puntos == b.puntos
    assert a.medidas == b.medidas
    assert a.digest == b.digest
    assert a.informe.digest == b.informe.digest     # el informe no cuenta el reanudado


@pytest.mark.parametrize("params", [TRAN, TRAN_BDF2], ids=["TR", "BDF2-adaptativo"])
@pytest.mark.parametrize("corte", [1, 4, 9, 13])
def test_tran_reanudado_igual_que_entero(params, corte):
    a = Analisis("TRAN", params)
    entero = corre(rc(), a)
    ctl = _corta_en(rc(), a, "TRAN: trozo", corte)
    assert ctl.reanudacion, "el corte tiene que dejar estado"
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    otra = corre(rc(), a, control=sigue)
    _igual(entero, otra)
    assert otra.informe.reanudado and set(otra.informe.reanudado) <= set(ctl.reanudacion)
    # no repite lo hecho: entre las dos hay como mucho un trozo repetido (el cortado)
    total = Control()
    corre(rc(), a, control=total)
    assert ctl.puntos + sigue.puntos <= total.puntos + 2


def test_tran_rapido_reanudado_igual_que_entero():
    a = Analisis("TRAN", {**TRAN, "motor": "rapido"})
    entero = corre(rc(), a)
    ctl = _corta_en(rc(), a, "TRAN: trozo", 6)
    otra = corre(rc(), a, control=Control(reanudacion=dict(ctl.reanudacion)))
    _igual(entero, otra)


@pytest.mark.parametrize("corte", [1, 7, 29])
def test_mc_reanudado_igual_que_entero(corte):
    a = Analisis("MC", MC)
    entero = corre(divisor(), a)
    ctl = _corta_en(divisor(), a, "MC: muestra", corte)   # cancela en el punto siguiente
    (estado,) = ctl.reanudacion.values()
    assert estado.n == corte
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    otra = corre(divisor(), a, control=sigue)
    _igual(entero, otra)
    assert sigue.puntos == MC["n"] - corte                  # no repite muestras


def test_mc_rapido_reanudado_coincide_a_1e12():
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(4)}
    a = Analisis("MC", {"vars": vars_, "n": 12, "semilla": 3, "mira": ["n42"],
                        "motor": "rapido"})
    entero = corre(escalera(42), a)
    ctl = _corta_en(escalera(42), a, "MC: muestra", 6)
    otra = corre(escalera(42), a, control=Control(reanudacion=dict(ctl.reanudacion)))
    for clave in ("media", "sigma", "min", "max"):
        x, y = entero.medidas[clave], otra.medidas[clave]
        assert abs(x - y) <= abs(x) * D("1e-12") + D("1e-15"), clave


def test_estado_de_otro_circuito_u_otros_ajustes_no_se_usa():
    a = Analisis("TRAN", TRAN)
    ctl = _corta_en(rc(), a, "TRAN: trozo", 5)
    otro = rc()
    otro.components[1] = Component("R1", "R", q("2 kohm"), {"1": "i", "2": "out"})
    c2 = Control(reanudacion=dict(ctl.reanudacion))
    r = corre(otro, a, control=c2)
    assert c2.reanudados == [] and r.informe.reanudado == ()
    _igual(r, corre(otro, a))
    c3 = Control(reanudacion=dict(ctl.reanudacion))
    corre(rc(), Analisis("TRAN", {**TRAN, "h": "0.0000025"}), control=c3)
    assert c3.reanudados == []
    # Monte Carlo: otra semilla, otro n u otra medida no casan
    mc = _corta_en(divisor(), Analisis("MC", MC), "MC: muestra", 10)
    for cambio in ({"semilla": 6}, {"n": 31}, {"mira": ["a"]}, {"lhs": True}):
        c4 = Control(reanudacion=dict(mc.reanudacion))
        an = Analisis("MC", {**MC, **cambio})
        _igual(corre(divisor(), an, control=c4), corre(divisor(), an))
        assert c4.reanudados == [], cambio


def test_el_op_lineal_no_guarda_estado():
    """El OP lineal es una sola resolución exacta de CI-1, sin puntos intermedios:
    no hay nada que guardar. El barrido DC, que antes estaba aquí, se reanuda
    desde el 2026-12-02 (`test_circuits_ci6_reanudar_todo.py`)."""
    ctl = Control()
    corre(divisor(), Analisis("OP"), control=ctl)
    assert ctl.reanudacion == {} and ctl.reanudados == []


def test_parciales_son_prefijos_del_resultado():
    a = Analisis("TRAN", TRAN)
    vistos = []
    ctl = Control(al_parcial=lambda k, e: vistos.append(e.parcial("out")))
    r = corre(rc(), a, control=ctl)
    final = [y for _t, y in r.puntos]
    tiempos = [t for t, _y in r.puntos]
    total = vistos[0]["total"]
    assert len(vistos) == 2 * total               # trozos de la corrida y de h/2
    assert vistos[total - 1]["tiempos"] == tiempos    # la principal acaba completa
    n_prev = 0
    for p in vistos[:total]:                      # la corrida principal va primero
        n = len(p["tiempos"])
        assert n > n_prev and p["tiempos"] == tiempos[:n] and p["valores"] == final[:n]
        n_prev = n
    m = []
    corre(divisor(), Analisis("MC", MC), control=Control(
        al_parcial=lambda k, e: m.append(e.parcial())))
    assert [p["hecho"] for p in m] == list(range(1, MC["n"] + 1))
    assert m[-1]["salidas"][:5] == m[4]["salidas"]
    assert "sigma" not in m[0] and "sigma" in m[1]


# ------------------------------------------------------------- arreglar ----

def flotante() -> Circuit:
    c = Circuit("flot")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "b", "2": "x"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "x", "2": "y"}))   # x-y sin camino DC
    return c


def corte_i() -> Circuit:
    c = Circuit("corte")
    c.add(Component("I1", "I", q("1 mA"), {"+": "0", "-": "p"}))
    c.add(Component("I2", "I", q("1 mA"), {"+": "p", "-": "0"}))
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    return c


def lazo_v() -> Circuit:
    c = Circuit("lazo")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "a", "2": "b"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "b", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    return c


@pytest.mark.parametrize("fabrica,codigo", [(flotante, "E-FLOTANTE"),
                                            (corte_i, "E-CORTE-I"), (lazo_v, "E-LAZO-V")])
def test_arreglar_un_circuito_sin_solucion(fabrica, codigo):
    c = fabrica()
    with pytest.raises(SimulacionSinSolucion) as e:
        corre(c, Analisis("OP"))
    arr = SC.arreglos(e.value)
    assert arr and all(a["por"] == codigo for a in arr)
    antes = c.to_netlist()
    for a in arr:
        c2, an = A.aplica(c, Analisis("OP"), a)
        assert an == Analisis("OP")
        assert not [h for h in reglas(c2) if h.codigo == codigo and h.severidad == "error"]
        r = corre(c2, an)                                   # ya corre (y se sella)
        assert r.tipo == "OP" and r.puntos
        nuevas = [x for x in c2.components if x.metadata.get("arreglo")]
        assert len(nuevas) == 1 and nuevas[0].type == "R"
        assert str(nuevas[0].value.to_base()) == a["valor"]
        texto = A.describe(a)
        assert "cambia el circuito" in texto and a["valor"] in texto
    assert c.to_netlist() == antes                          # el original no cambia


def test_r_en_serie_queda_en_serie_con_la_pieza():
    c2, _ = A.aplica(lazo_v(), Analisis("OP"),
                     {"circuito": "r_en_serie", "ref": "V2", "valor": "0.001"})
    v2 = next(x for x in c2.components if x.ref == "V2")
    r = next(x for x in c2.components if x.metadata.get("arreglo"))
    assert set(r.pins.values()) == {"b", v2.pins["+"]} and v2.pins["+"] not in lazo_v().nets
    # la corriente de V2 sale de la nueva R: (5 − 3) V / 1 mΩ
    res = corre(c2, Analisis("OP"))
    assert dict(res.puntos)[v2.pins["+"]] == D(3)


def test_arreglos_de_parametros_y_reducir():
    a = Analisis("MC", {**MC, "n": 1000})
    _c, b = A.aplica(divisor(), a, {"reducir": "n"})
    assert b.params["n"] == 100 and a.params["n"] == 1000
    _c, b = A.aplica(divisor(), Analisis("MC", {**MC, "n": 5}), {"reducir": "n"})
    assert b.params["n"] == 2
    _c, b = A.aplica(divisor(), Analisis("TRAN", TRAN), {"metodo": "BE"})
    assert b.params["metodo"] == "BE" and b.params["tstop"] == TRAN["tstop"]
    with pytest.raises(EntradaInvalida):
        A.aplica(divisor(), Analisis("OP"), {"reducir": "n"})
    with pytest.raises(EntradaInvalida):
        A.aplica(divisor(), Analisis("OP"), {})
    with pytest.raises(EntradaInvalida):
        A.aplica(divisor(), Analisis("OP"), {"circuito": "r_a_tierra", "nudo": "zz",
                                             "valor": "1e9"})
    with pytest.raises(EntradaInvalida):
        A.aplica(divisor(), Analisis("OP"), {"circuito": "r_a_tierra", "nudo": "n",
                                             "valor": "0"})
    assert A.aplicables(divisor(), Analisis("OP"), [{"reducir": "n"}, {"motor": "rapido"}]) \
        == [{"motor": "rapido"}]
    assert A.describe({"metodo": "BE"}) == "método de integración = BE"


def test_sin_convergencia_propone_newton_mas_largo():
    from academic_core.domain.circuits.circuits import sim_op
    from academic_core.domain.circuits.circuits.pasos import Traza
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "k"}))
    c.add(Component("D1", "D", None, {"A": "k", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    with pytest.raises(sim_op.SimulacionSinConvergencia) as e:
        sim_op.op_no_lineal(c, {"max_iter": 1}, Traza())
    assert SC.arreglos(e.value)[0] == {"max_iter": 4}
    _c, b = A.aplica(c, Analisis("OP", {"max_iter": 1}), SC.arreglos(e.value)[0])
    assert b.params["max_iter"] == 4


# ------------------------------------------------------------- la cola ----

def _espera(pred, limite=30.0):
    t0 = time.monotonic()
    while not pred():
        if time.monotonic() - t0 > limite:
            raise AssertionError("no llegó")
        time.sleep(0.01)


def test_cola_cancelar_parcial_y_reanudar():
    a = Analisis("MC", {**MC, "n": 400})
    entero = corre(divisor(), a)
    cola = ColaSimulacion()
    try:
        tid = cola.encola(divisor(), a)
        _espera(lambda: (cola.parcial(tid) or {}).get("hecho", 0) >= 5)
        assert cola.cancela(tid)
        t = cola.espera(tid, 60)
        assert t.estado == "cancelado"
        p = cola.parcial(tid)
        assert 5 <= p["hecho"] < 400 and len(p["salidas"]) == p["hecho"]
        nuevo = cola.reanuda(tid)
        t2 = cola.espera(nuevo, 120)
        assert t2.estado == "hecho"
        _igual(entero, t2.resultado)
        assert t2.resultado.informe.reanudado
        with pytest.raises(ValueError):
            cola.reanuda(nuevo)                      # acabó: nada que reanudar
    finally:
        assert cola.cierra()


def test_cola_plazo_agotado_se_reanuda():
    a = Analisis("MC", {**MC, "n": 3000})
    cola = ColaSimulacion()
    try:
        tid = cola.encola(divisor(), a, plazo_s=0.3)
        t = cola.espera(tid, 60)
        assert t.codigo == "AC-SIM-003"
        hecho = cola.parcial(tid)["hecho"]
        assert 0 < hecho < 3000
        t2 = cola.espera(cola.reanuda(tid, plazo_s=600), 300)
        assert t2.estado == "hecho"
        _igual(corre(divisor(), a), t2.resultado)
    finally:
        assert cola.cierra()


def test_cola_arregla_un_fallido():
    cola = ColaSimulacion()
    try:
        tid = cola.encola(flotante(), Analisis("OP"))
        t = cola.espera(tid, 60)
        assert t.estado == "fallido" and t.codigo == "AC-SIM-001" and t.arreglos
        t2 = cola.espera(cola.arregla(tid, 0), 60)
        assert t2.estado == "hecho"
        with pytest.raises(ValueError):
            cola.arregla(tid, 99)
        with pytest.raises(ValueError):
            cola.reanuda(tid)                        # un AC-SIM-001 no se reanuda
        # «reducir n» se filtra donde no aplica (un OP no tiene n)
        lento = cola.encola(divisor(), Analisis("MC", {**MC, "n": 100000}), plazo_s=0.05)
        t3 = cola.espera(lento, 60)
        assert {"reducir": "n"} in t3.arreglos
    finally:
        assert cola.cierra()


def test_plazo_en_op_no_propone_reducir():
    exc = SimulacionTiempoAgotado("x")
    assert A.aplicables(divisor(), Analisis("OP"), SC.arreglos(exc)) == [{"motor": "rapido"}]
