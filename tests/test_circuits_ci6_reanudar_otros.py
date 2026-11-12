# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.2: reanudación del barrido AC exacto, del peor caso por
esquinas y del paramétrico por familias (`sim_control.recorre`).

Oráculo: la corrida **entera**, sin cortes, del mismo circuito y análisis. Se
corta en un punto de control elegido (el progreso pide cancelar), se reanuda
con el estado guardado y el resultado tiene que ser el mismo: puntos, medidas
y huellas. Además:

- la corrida reanudada no repite los elementos hechos (cuenta de puntos);
- un estado de otro circuito u otro análisis no se usa;
- AC: el barrido por bloques da lo mismo que una sola llamada a
  `frequency_response` con todas las frecuencias (el motor, sin bloques);
- PARAM con un TRAN dentro: el corte a mitad de una combinación reanuda
  también el transitorio de esa combinación (las dos claves).

Límites: circuitos concretos. Siguen sin reanudar (se repiten enteros) el OP,
el barrido DC y el paramétrico de rejilla (un solo `solve_*_sweep` con
arranque en caliente: cortar cambiaría la semilla de Newton), el AC rápido
(una llamada), el MC nativo y TF/LAZO/SENS/OBJETIVO/OPTIM.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.application.simulacion_cola import ColaSimulacion
from academic_core.domain.circuits.ac.response import (
    Endpoint, ResponseDefinition, frequency_response,
)
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits import simulacion as S
from academic_core.domain.circuits.circuits.sim_control import Control, SimulacionCancelada
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q


def rc(r="1 kohm", onda=False) -> Circuit:
    """Con `onda`, la fuente senoidal del TRAN; sin ella, 1 V (AC: entrada ≠ 0)."""
    c = Circuit("rc")
    if onda:
        c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                        {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"),
                                  "freq": D(500), "td": D(0)}}, {}))
    else:
        c.add(Component("V1", "V", q("1 V"), {"+": "i", "-": "0"}))
    c.add(Component("R1", "R", q(r), {"1": "i", "2": "out"}))
    c.add(Component("C1", "C", q("100 nF"), {"1": "out", "2": "0"}))
    return c


def puente() -> Circuit:
    c = Circuit("puente")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "n"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "n", "2": "0"}))
    c.add(Component("R3", "R", q("3 kohm"), {"1": "n", "2": "m"}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "m", "2": "0"}))
    return c


AC = Analisis("AC", {"f1": 10, "f2": 100000, "n": 30, "fuente": "V1", "entrada": "i",
                     "salida": "out", "motor": "exacto"})
WORST = Analisis("WORST", {"vars": {"R1": [900, 1100], "R2": [1800, 2200],
                                    "R3": [2700, 3300]}, "mira": ["m"]})
PARAM = Analisis("PARAM", {"analisis": {"tipo": "TRAN", "params": {
    "mira": "out", "tstop": "0.0005", "h": "0.000005", "motor": "exacto"}},
    "pasos": [{"parametro": "R1", "valores": ["1000", "1500", "2000"]}]})


def _corta_en(circuito, analisis, etiqueta: str, cuantos: int) -> Control:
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
    assert a.informe.digest == b.informe.digest


def _cuenta(etiqueta, ctl_progreso_de):
    n = [0]
    prev = ctl_progreso_de.progreso

    def p(e, h, t):
        if e.startswith(etiqueta):
            n[0] += 1
        if prev is not None:
            prev(e, h, t)
    ctl_progreso_de.progreso = p
    return n


@pytest.mark.parametrize("corte", [1, 2, 3])
def test_ac_exacto_reanudado_igual_que_entero(corte):
    entero = corre(rc(), AC)
    ctl = _corta_en(rc(), AC, "AC: bloque", corte)
    (estado,) = ctl.reanudacion.values()
    assert isinstance(estado, SC.EstadoLista) and estado.tipo == "AC"
    # cancela al llegar al punto `corte`: se nota en el siguiente (el bloque se acaba)
    assert estado.n == corte and estado.total == 4              # 30 frecuencias, bloques de 8
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    n = _cuenta("AC: bloque", sigue)
    otra = corre(rc(), AC, control=sigue)
    _igual(entero, otra)
    assert n[0] == 4 - corte                                    # no repite bloques
    assert otra.informe.reanudado


def test_ac_por_bloques_igual_que_el_motor_sin_bloques():
    r = corre(rc(), AC)
    d = ResponseDefinition("transfer", (Endpoint("voltage", "i", "0"),
                                        Endpoint("voltage", "out", "0"), "V1"))
    freqs = [S._f_hz(D(10) * (D(100000) / D(10)) ** (D(i) / 29)) for i in range(30)]
    solo = frequency_response(rc(), d, freqs).points
    assert len(solo) == 30 > S.BLOQUE_AC
    from academic_core.domain.circuits.circuits.sim_ac import _a_decimal_complex
    from academic_core.domain.circuits.math.logarithm import decimal_log10
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    mags = [D(20) * decimal_log10(_a_decimal_complex(p.value.value).modulus(), ctx)
            for p in solo]
    assert [m for _f, m in r.puntos] == mags


@pytest.mark.parametrize("corte", [1, 3, 7])
def test_worst_reanudado_igual_que_entero(corte):
    entero = corre(puente(), WORST)
    ctl = _corta_en(puente(), WORST, "WORST: esquina", corte)
    estado = next(e for e in ctl.reanudacion.values() if isinstance(e, SC.EstadoLista))
    assert estado.tipo == "WORST" and estado.n == corte and estado.total == 8
    assert estado.parcial()["valores"] == list(estado.items[:corte])
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    n = _cuenta("WORST: esquina", sigue)
    otra = corre(puente(), WORST, control=sigue)
    _igual(entero, otra)
    assert n[0] == 8 - corte


@pytest.mark.parametrize("etiqueta,corte", [("PARAM: combinación", 2),
                                            ("PARAM: combinación", 3),
                                            ("TRAN: trozo", 1),
                                            ("TRAN: trozo", 7)])
def test_param_familia_reanudada_igual_que_entera(etiqueta, corte):
    entero = corre(rc(onda=True), PARAM)
    ctl = _corta_en(rc(onda=True), PARAM, etiqueta, corte)
    principal = next(iter(ctl.reanudacion.values()))
    assert isinstance(principal, SC.EstadoLista) and principal.tipo == "PARAM"
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    n = _cuenta("PARAM: combinación", sigue)
    otra = corre(rc(onda=True), PARAM, control=sigue)
    _igual(entero, otra)
    assert n[0] == 3 - principal.n                              # no repite combinaciones
    assert len(entero.medidas["curvas"]) == 3


def test_param_cortado_dentro_de_un_tran_reanuda_tambien_el_tran():
    ctl = _corta_en(rc(onda=True), PARAM, "TRAN: trozo", 7)
    tipos = sorted(type(e).__name__ for e in ctl.reanudacion.values())
    assert tipos == ["EstadoLista", "EstadoTran"]
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    corre(rc(onda=True), PARAM, control=sigue)
    assert set(sigue.reanudados) == set(ctl.reanudacion)        # las dos claves


@pytest.mark.parametrize("otro", [
    lambda: (rc("2 kohm"), AC),
    lambda: (rc(), Analisis("AC", {**AC.params, "n": 31})),
    lambda: (rc(), Analisis("AC", {**AC.params, "salida": "i"})),
])
def test_estado_de_otro_circuito_o_analisis_no_se_usa(otro):
    ctl = _corta_en(rc(), AC, "AC: bloque", 3)
    c, a = otro()
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    corre(c, a, control=sigue)
    assert sigue.reanudados == []


def test_worst_estado_con_otros_limites_no_se_usa():
    ctl = _corta_en(puente(), WORST, "WORST: esquina", 4)
    a = Analisis("WORST", {**WORST.params, "vars": {**WORST.params["vars"], "R3": [2700, 3400]}})
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    corre(puente(), a, control=sigue)
    assert sigue.reanudados == []


def test_estado_lista_parcial():
    e = SC.EstadoLista("PARAM", 1, 3, [("R1 = 1", {}, None), ("R1 = 2", {}, None)])
    assert e.parcial() == {"tipo": "PARAM", "hecho": 1, "total": 3, "leyendas": ["R1 = 1"]}
    assert SC.recorre("X", (), 3, lambda i: i * i, "X") == [0, 1, 4]   # sin control


def test_cola_reanuda_un_ac_cancelado_y_da_lo_mismo():
    entero = corre(rc(), AC)
    cola = ColaSimulacion()
    try:
        ctl_ext = {}

        def progreso(_tid, e, h, n):
            if e.startswith("AC: bloque") and h == 1:
                cola.cancela(ctl_ext["id"])
        ctl_ext["id"] = cola.encola(rc(), AC, al_progreso=progreso)
        t = cola.espera(ctl_ext["id"], 60)
        assert t.estado == "cancelado"
        p = cola.parcial(ctl_ext["id"])
        assert p["tipo"] == "AC" and p["hecho"] == 2 and len(p["frecuencias"]) == 16
        nuevo = cola.reanuda(ctl_ext["id"])
        t2 = cola.espera(nuevo, 60)
        assert t2.estado == "hecho"
        _igual(entero, t2.resultado)
    finally:
        assert cola.cierra()


def test_param_estado_con_otros_valores_no_se_usa():
    ctl = _corta_en(rc(onda=True), PARAM, "PARAM: combinación", 2)
    otros = Analisis("PARAM", {**PARAM.params,
                               "pasos": [{"parametro": "R1", "valores": ["1100", "1500", "2000"]}]})
    sigue = Control(reanudacion=dict(ctl.reanudacion))
    r = corre(rc(onda=True), otros, control=sigue)
    principal = ctl.reanudacion[next(iter(ctl.reanudacion))]
    assert all(k not in sigue.reanudados for k in ctl.reanudacion
               if ctl.reanudacion[k] is principal)
    assert r.medidas["curvas"][0]["leyenda"] == "R1 = 1100"
