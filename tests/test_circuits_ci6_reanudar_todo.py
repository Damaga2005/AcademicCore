# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2: reanudación de los análisis que hasta el 2026-12-02 se
repetían enteros: OP no lineal, barrido DC, paramétrico de rejilla, AC rápido,
Monte Carlo nativo, TF, LAZO, SENS (continua y alterna), OBJETIVO y OPTIM.

Dos mecanismos de `sim_control`:

- `recorre` (elementos independientes: bloques de frecuencias del AC rápido y
  de la ganancia de lazo): la reanudada salta los bloques hechos.
- `memoria`/`memo` (bucles secuenciales: Newton y rescates, arranque en
  caliente del barrido, búsqueda, optimizador, refinados): la reanudada repite
  el algoritmo y saca de la memoria cada evaluación ya hecha.

Oráculo: la corrida **entera** sin control, del mismo circuito y análisis.
Se corta en el punto de control número `corte` (el progreso pide cancelar ahí),
se reanuda con el estado guardado y el resultado tiene que ser igual: puntos,
medidas, huella del resultado y huella del informe. Además se comprueba:

- que la reanudada **no repite** lo hecho: hace exactamente `total − corte`
  evaluaciones del motor (se cuentan sus puntos de control);
- que un estado de otro circuito u otros ajustes **no se usa** (fallo cerrado);
- que el Monte Carlo nativo **no** compara su repetición contra la memoria de
  la primera pasada (si lo hiciera, la prueba de reproducibilidad sería trivial);
- que el DC no lineal reanudado sigue la misma cadena de arranques en caliente.

Límites: circuitos concretos. El OP **lineal** es una sola resolución exacta
sin puntos intermedios: no guarda estado porque no hay nada a medias.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits.sim_control import Control, SimulacionCancelada
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def _c(nombre, *piezas) -> Circuit:
    c = Circuit(nombre)
    for ref, tipo, valor, pines, *extra in piezas:
        c.add(Component(ref, tipo, q(valor), pines, *(extra or [])))
    return c


def divisor() -> Circuit:
    return _c("divisor", ("V1", "V", "12 V", {"+": "n1", "-": "0"}),
              ("R1", "R", "2 kohm", {"1": "n1", "2": "n2"}),
              ("R2", "R", "4 kohm", {"1": "n2", "2": "0"}))


def rc() -> Circuit:
    return _c("rc", ("V1", "V", "1 V", {"+": "in", "-": "0"}),
              ("R1", "R", "1 kohm", {"1": "in", "2": "out"}),
              ("C1", "C", "100 nF", {"1": "out", "2": "0"}))


def serie_diodo(r="1 kohm") -> Circuit:
    c = _c("diodo", ("V1", "V", "5 V", {"+": "a", "-": "0"}),
           ("R1", "R", r, {"1": "a", "2": "k"}))
    c.add(Component("D1", "D", None, {"A": "k", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    return c


def lazo() -> Circuit:
    k = Circuit("lazo")
    k.add(Component("E1", "E", q("1000"), {"+": "o", "-": "0"}, {"cp": "0", "cn": "m"}))
    k.add(Component("R3", "R", q("100 ohm"), {"1": "o", "2": "a"}))
    k.add(Component("V9", "V", q("0 V"), {"+": "b", "-": "a"}))
    k.add(Component("R1", "R", q("9 kohm"), {"1": "b", "2": "m"}))
    k.add(Component("R2", "R", q("1 kohm"), {"1": "m", "2": "0"}))
    k.add(Component("C2", "C", q("10 nF"), {"1": "m", "2": "0"}))
    return k


MC = {"vars": {"R1": {"media": 2000, "dev": 40, "min": 1880, "max": 2120},
               "R2": {"tipo": "uniforme", "min": 3900, "max": 4100}},
      "n": 12, "semilla": 5, "mira": ["n2"]}

#: (nombre, circuito, análisis, prefijo de la etiqueta del punto de control)
CASOS = [
    ("DC lineal", divisor, Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10, "paso": 1,
                                           "mira": ["n2"]}), "DC:"),
    ("DC no lineal", serie_diodo, Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 2,
                                                  "paso": "0.25", "mira": ["k"]}), "DC:"),
    ("PARAM rejilla", divisor, Analisis("PARAM", {"barre": "R1", "desde": 1000, "hasta": 5000,
                                                  "paso": 500, "mira": ["n2"]}), "PARAM:"),
    ("MC nativo", divisor, Analisis("MC", MC), "MC"),
    ("AC rápido", rc, Analisis("AC", {"f1": 10, "f2": 100000, "n": 30, "fuente": "V1",
                                      "entrada": "in", "salida": "out", "motor": "rapido"}),
     "AC rápido"),
    ("TF", rc, Analisis("TF", {"fuente": "V1", "entrada": "in", "salida": "out"}), ".tf:"),
    ("LAZO", lazo, Analisis("LAZO", {"sonda": "V9", "f1": 10, "f2": 1e8, "n": 30}), "LAZO"),
    ("SENS continua", divisor, Analisis("SENS", {"vars": ["R1", "R2"], "mira": ["n2"]}),
     "SENS:"),
    ("SENS alterna", rc, Analisis("SENS", {"vars": ["R1", "C1"], "mira": ["out"], "f": 1000,
                                           "fuente": "V1", "entrada": "in"}), "SENS:"),
    ("OBJETIVO", divisor, Analisis("OBJETIVO", {
        "analisis": {"tipo": "OP"}, "medida": "V(n2)", "parametro": "R1",
        "desde": 100, "hasta": 100000, "objetivo": 8}), "OBJETIVO:"),
    ("OPTIM", divisor, Analisis("OPTIM", {
        "analisis": {"tipo": "OP"}, "medida": "V(n2)", "objetivo": 8,
        "limites": {"R1": (100, 100000)}, "barridas": 1}), "OPTIM:"),
    # en el OP cuentan los Newton (cada uno es una evaluación del motor); los puntos
    # «OP: GMIN g» y «OP: semilla» marcan el paso del algoritmo, no una evaluación
    ("OP con GMIN stepping", serie_diodo, Analisis("OP", {"max_iter": 7}), "OP: Newton"),
    ("OP buscando soluciones", serie_diodo, Analisis("OP", {"buscar_soluciones": True}),
     "OP: Newton"),
]


def _cuenta(circuito, analisis, prefijo, control=None) -> tuple:
    """La corrida con un `Control` que cuenta los puntos con el prefijo."""
    ctl = control or Control()
    n = [0]

    def p(e, _h, _t):
        if e.startswith(prefijo):
            n[0] += 1
    ctl.progreso = p
    return corre(circuito, analisis, control=ctl), n[0], ctl


def _corta(circuito, analisis, prefijo, corte) -> Control:
    ctl = Control()
    vistos = [0]

    def p(e, _h, _t):
        if e.startswith(prefijo):
            vistos[0] += 1
            if vistos[0] == corte:
                ctl.cancelar.set()
    ctl.progreso = p
    with pytest.raises(SimulacionCancelada):
        corre(circuito, analisis, control=ctl)
    return ctl


def _igual(a, b) -> None:
    assert a.puntos == b.puntos
    assert a.medidas == b.medidas
    assert a.digest == b.digest
    assert a.informe.digest == b.informe.digest


@pytest.mark.parametrize("nombre,hace,analisis,prefijo", CASOS, ids=[c[0] for c in CASOS])
def test_reanudada_igual_que_entera_y_sin_repetir(nombre, hace, analisis, prefijo):
    entero = corre(hace(), analisis)                       # sin control: el motor de siempre
    con_control, total, _ = _cuenta(hace(), analisis, prefijo)
    _igual(entero, con_control)
    assert total >= 2, f"{nombre}: hace falta más de un punto de control para cortar"
    for corte in sorted({1, total // 2, total - 1} - {0}):
        ctl = _corta(hace(), analisis, prefijo, corte)
        assert ctl.reanudacion, f"{nombre}: no guardó estado"
        otra, hechas, sigue = _cuenta(hace(), analisis, prefijo,
                                      Control(reanudacion=dict(ctl.reanudacion)))
        _igual(entero, otra)
        assert sigue.reanudados and otra.informe.reanudado
        assert hechas == total - corte, (nombre, corte, hechas, total)


@pytest.mark.parametrize("nombre,hace,analisis,prefijo", CASOS, ids=[c[0] for c in CASOS])
def test_estado_de_otro_circuito_no_se_usa(nombre, hace, analisis, prefijo):
    total = _cuenta(hace(), analisis, prefijo)[1]
    ctl = _corta(hace(), analisis, prefijo, max(1, total // 2))
    otro = hace()
    i = next(k for k, c in enumerate(otro.components) if c.ref == "R1")
    c = otro.components[i]
    otro.components[i] = Component("R1", "R", q("2.2 kohm"), dict(c.pins))
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    r = corre(otro, analisis, control=sigue)
    assert sigue.reanudados == [] and r.informe.reanudado == ()
    _igual(r, corre(otro, analisis))


def test_otros_ajustes_no_casan():
    a = Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10, "paso": 1, "mira": ["n2"]})
    ctl = _corta(divisor(), a, "DC:", 4)
    b = Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 10, "paso": 2, "mira": ["n2"]})
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    _igual(corre(divisor(), b, control=sigue), corre(divisor(), b))
    assert sigue.reanudados == []


def test_mc_nativo_repite_la_segunda_pasada_aunque_la_primera_este_en_memoria():
    a = Analisis("MC", MC)
    _r, total, _ = _cuenta(divisor(), a, "MC")
    # la primera pasada son las muestras válidas; la repetición, otras tantas
    primera = _cuenta(divisor(), a, "MC: ")[1]
    repeticion = _cuenta(divisor(), a, "MC (repetición)")[1]
    assert primera == repeticion and primera + repeticion == total
    ctl = _corta(divisor(), a, "MC: ", primera)            # corta al acabar la primera
    _r, hechas, _ = _cuenta(divisor(), a, "MC (repetición)",
                            Control(reanudacion=dict(ctl.reanudacion)))
    assert hechas == repeticion                            # la repetición no sale de memoria


def test_dc_no_lineal_reanudado_sigue_la_misma_cadena_de_arranques():
    from academic_core.domain.circuits.circuits.simulacion import _resolutor_reanudable  # noqa
    from academic_core.domain.circuits.mna.analysis import (
        GridSpec, ObservableSpec, ParamAddress, SweepConfig, solve_dc_sweep,
    )
    cfg = SweepConfig(ParamAddress("V1", "value"), GridSpec.linear(D(0), D(2), D("0.25")),
                      (ObservableSpec("node_voltage", "k"),))
    solo = solve_dc_sweep(serie_diodo(), cfg)             # el motor sin enganche
    a = CASOS[1][2]
    ctl = _corta(serie_diodo(), a, "DC:", 4)
    r = corre(serie_diodo(), a, control=Control(reanudacion=dict(ctl.reanudacion)))
    assert [y for _x, y in r.puntos] == [p.observables["node_voltage:k"] for p in solo.points]
    assert [p.init_mode for p in solo.points][1:] == ["warm"] * (len(solo.points) - 1)


def test_sin_control_la_memoria_no_guarda_nada():
    from academic_core.domain.circuits.circuits.sim_control import memo, memoria
    llamadas = []
    with memoria("X", 1):
        assert memo(lambda: "k", lambda: llamadas.append(1) or 5) == 5
        assert memo(lambda: "k", lambda: llamadas.append(1) or 5) == 5
    assert llamadas == [1, 1]


def test_un_fallo_dentro_de_la_evaluacion_no_se_guarda():
    from academic_core.domain.circuits.circuits.sim_control import activa, desactiva, memo, memoria
    ctl = Control()
    token = activa(ctl)
    try:
        with memoria("X", 1):
            with pytest.raises(ZeroDivisionError):
                memo(lambda: "k", lambda: 1 / 0)
            assert memo(lambda: "k", lambda: 7) == 7
            assert memo(lambda: "k", lambda: 8) == 7          # la segunda sale de memoria
        (estado,) = ctl.reanudacion.values()
        assert isinstance(estado, SC.EstadoMemo) and estado.n == 1
    finally:
        desactiva(token)


def test_el_op_lineal_no_guarda_estado():
    ctl = Control()
    corre(divisor(), Analisis("OP"), control=ctl)
    assert ctl.reanudacion == {}


# ------------------------------------------ §19 E6: topes de la Monte Carlo ----

def test_monte_carlo_de_transitorio_con_tope_de_mil():
    """2026-12-02: la Monte Carlo ampliada no tenía tope; con un transitorio por
    muestra es 1 000 (§19 E6) y si no, 100 000 como la nativa."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits import simulacion as S
    medida = {"analisis": {"tipo": "TRAN", "params": {"mira": "out", "tstop": "0.0005",
                                                      "h": "0.000005"}}, "clave": "max"}
    v = {"R1": {"tipo": "uniforme", "min": 900, "max": 1100}}
    with pytest.raises(EntradaInvalida, match="1000 muestras cuando cada muestra es un "
                                              "transitorio"):
        corre(rc(), Analisis("MC", {"vars": v, "n": 1001, "medida": medida}))
    assert S._usa_transitorio({"analisis": {"tipo": "PARAM", "params": {
        "analisis": {"tipo": "TRAN", "params": {}}}}})
    assert not S._usa_transitorio({"analisis": {"tipo": "AC", "params": {}}})
    with pytest.raises(EntradaInvalida, match="100000"):
        corre(divisor(), Analisis("MC", {"vars": {"R1": {"tipo": "triangular", "min": 1900,
                                                         "moda": 2000, "max": 2100}},
                                         "n": 100_001, "mira": ["n2"]}))
