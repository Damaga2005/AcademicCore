# SPDX-License-Identifier: MIT
"""DL-5: motor ampliado (``domain/digital/digital2``).

Evidencia independiente:
- las tablas AND/OR/XOR/NOT y la resolución se comparan con las del cuerpo oficial del
  paquete IEEE ``std_logic_1164`` (transcritas abajo, restringidas a U X 0 1 Z), no con las
  reglas del motor;
- con retardo 0 y solo 0/1 el motor ampliado tiene que dar los mismos valores asentados que
  el motor certificado F8-Q en cada instante (circuitos aleatorios y el esquema de DL-3);
- los retardos se contrastan con caminos más largo y más corto calculados aquí;
- el filtrado inercial y el de transporte, con anchos de impulso exhaustivos.
"""

from __future__ import annotations

import itertools
import random
from decimal import Decimal

import pytest

from academic_core.domain.circuits.digital.components import DigitalComponent, GateKind
from academic_core.domain.circuits.digital.core import (
    DigitalCircuit,
    DigitalSimulator,
    LogicState,
)
from academic_core.domain.circuits.digital.stimuli import (
    PatternStimulus,
    ToggleStimulus,
)
from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
    Traza,
)
from academic_core.domain.digital.digital2.puente import desde_certificado, desde_plano
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

# -- IEEE 1164 ---------------------------------------------------------------------------------
# Fuente: cuerpo del paquete std_logic_1164 (IEEE P1076 WG, Apache-2.0), copia de GHDL
# libraries/ieee/std_logic_1164-body.vhdl, SHA-256
# 80fb36ca88562630b626912c0787643f190e4aa45ff68ba3b2b281de9464a6c9 (descargada 2026-11-29).
# Filas y columnas en el orden U X 0 1 Z (las cinco primeras del tipo std_ulogic).
_ORDEN = "UX01Z"
_IEEE = {
    "resolution": ["UUUUU", "UXXXX", "UX0X0", "UXX11", "UX01Z"],
    "and": ["UU0UU", "UX0XX", "00000", "UX01X", "UX0XX"],
    "or": ["UUU1U", "UXX1X", "UX01X", "11111", "UXX1X"],
    "xor": ["UUUUU", "UXXXX", "UX01X", "UX10X", "UXXXX"],
}
_NOT = "UX10X"


def _t(tabla, a, b):
    return _IEEE[tabla][_ORDEN.index(a)][_ORDEN.index(b)]


def _not(a):
    return _NOT[_ORDEN.index(a)]


def test_tablas_de_dos_entradas_iguales_a_ieee_1164():
    for a, b in itertools.product(_ORDEN, repeat=2):
        assert V.puerta("AND", [a, b]) == _t("and", a, b)
        assert V.puerta("OR", [a, b]) == _t("or", a, b)
        assert V.puerta("XOR", [a, b]) == _t("xor", a, b)
        assert V.puerta("NAND", [a, b]) == _not(_t("and", a, b))
        assert V.puerta("NOR", [a, b]) == _not(_t("or", a, b))
        assert V.puerta("XNOR", [a, b]) == _not(_t("xor", a, b))
    for a in _ORDEN:
        assert V.puerta("NOT", [a]) == _not(a)


def test_puertas_de_n_entradas_pliegan_la_tabla_oficial():
    for n in (3, 4):
        for ins in itertools.product(_ORDEN, repeat=n):
            for tipo, tabla in (("AND", "and"), ("OR", "or"), ("XOR", "xor")):
                r = ins[0]
                for x in ins[1:]:
                    r = _t(tabla, r, x)
                assert V.puerta(tipo, ins) == r
                assert V.puerta("N" + tipo if tipo != "XOR" else "XNOR", ins) == _not(r)


def test_resolucion_igual_a_la_funcion_resolved_oficial():
    for n in range(1, 5):
        for vs in itertools.product(_ORDEN, repeat=n):
            if n == 1:
                esperado = vs[0]
            else:
                esperado = "Z"
                for v in vs:
                    esperado = _t("resolution", esperado, v)
            assert V.resolver(vs) == esperado, vs
    assert V.resolver([]) == "Z"


def test_buffer_de_tres_estados_convenio_declarado():
    for d in _ORDEN:
        assert V.triestado("BUFIF1", d, "0") == "Z"
        assert V.triestado("BUFIF0", d, "1") == "Z"
        assert V.triestado("BUFIF1", d, "1") == {"Z": "X", "X": "X"}.get(d, d)
        assert V.triestado("BUFIF0", d, "0") == {"Z": "X", "X": "X"}.get(d, d)
        for en in "XZ":
            assert V.triestado("BUFIF1", d, en) == "X"
            assert V.triestado("BUFIF0", d, en) == "X"
        assert V.triestado("BUFIF1", d, "U") == "U"
    with pytest.raises(ValidationError):
        V.triestado("BUFIF2", "0", "1")
    with pytest.raises(ValidationError):
        V.valor("W")
    with pytest.raises(ValidationError):
        V.puerta("AND", ["1"])


# -- equivalencia con el motor certificado ------------------------------------------------------

_KINDS = [k for k in GateKind]


def _circuito_aleatorio(rnd: random.Random):
    n_in, n_g = rnd.randrange(1, 5), rnd.randrange(1, 12)
    c = DigitalCircuit()
    nets = []
    for i in range(n_in):
        nid = f"i{i}"
        c.add_net(nid, rnd.choice([LogicState.LOW, LogicState.HIGH]))
        if rnd.random() < 0.5:
            c.add_stimulus(ToggleStimulus(f"s{i}", nid, rnd.choice(list(LogicState)),
                                          Decimal(rnd.randrange(0, 3)), Decimal(rnd.randrange(1, 4)),
                                          rnd.randrange(1, 8)))
        else:
            states = tuple(rnd.choice(list(LogicState)) for _ in range(rnd.randrange(1, 8)))
            c.add_stimulus(PatternStimulus(f"s{i}", nid, Decimal(rnd.randrange(0, 3)),
                                           Decimal(rnd.randrange(1, 3)), states))
        nets.append(nid)
    for g in range(n_g):
        kind = rnd.choice(_KINDS)
        ar = 1 if kind is GateKind.NOT else rnd.randrange(2, 4)
        ins = tuple(rnd.choice(nets) for _ in range(ar))
        out = f"g{g}"
        c.add_net(out, rnd.choice(list(LogicState)))
        c.add_component(DigitalComponent(f"c{g}", kind, ins, out))
        nets.append(out)
    return c


def _instantes(c: DigitalCircuit):
    return sorted({Decimal(0)} | {t for s in c.stimuli() for t, _ in s.edges()})


@pytest.mark.parametrize("semilla", range(120))
def test_con_retardo_cero_coincide_con_el_motor_certificado(semilla):
    rnd = random.Random(semilla)
    cert = _circuito_aleatorio(rnd)
    ampliado = desde_certificado(cert)
    traza = Simulador(ampliado).ejecutar()
    sim = DigitalSimulator(cert)
    for t in _instantes(cert):
        sim.run_until(t)
        for n in cert.nets():
            assert traza.valor_en(n.net_id, t) == str(int(n.state)), (semilla, t, n.net_id)


def test_esquema_de_dl3_con_retardo_cero_igual_que_build():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("x")
    a, b = d.add_input(), d.add_input()
    d.set_stimulus(a, mode="toggle", first="HIGH", start="1", period="2", count=6)
    d.set_stimulus(b, mode="pattern", start="0", step="3", states="HLHH")
    g1, g2, g3 = d.add_gate("NAND"), d.add_gate("XOR"), d.add_gate("NOT")
    d.connect(a, g1, 0)
    d.connect(b, g1, 1)
    d.connect(g1, g2, 0)
    d.connect(a, g2, 1)
    d.connect(g2, g3, 0)
    o = d.add_output()
    d.connect(g3, o, 0)
    cert = d.build()
    els, wires = d.datos_planos()
    amp, alias = desde_plano(els, wires)
    traza = Simulador(amp).ejecutar()
    sim = DigitalSimulator(cert)
    for t in _instantes(cert):
        sim.run_until(t)
        for n in cert.nets():
            assert traza.valor_en(n.net_id, t) == str(int(n.state)), (t, n.net_id)
    assert alias == {o: g3}


# -- retardos -----------------------------------------------------------------------------------

def _cadena(w, d, modelo):
    c = Circuito()
    c.red("a", "0")
    c.red("y", "0")
    c.estimulo(Estimulo("s", "a", ((10, "1"), (10 + w, "0"))))
    c.puerta(Puerta("g", "BUF", ("a",), "y", d, d, modelo))
    return Simulador(c).ejecutar().cambios["y"]


@pytest.mark.parametrize("d", range(6))
def test_inercial_filtra_impulsos_mas_cortos_que_el_retardo(d):
    for w in range(1, 9):
        cambios = _cadena(w, d, "inercial")
        if w >= d:
            assert cambios == ((Decimal(10 + d), "1"), (Decimal(10 + w + d), "0")), (w, d)
        else:
            assert cambios == (), (w, d)


@pytest.mark.parametrize("d", range(6))
def test_transporte_deja_pasar_todos_los_impulsos(d):
    for w in range(1, 9):
        assert _cadena(w, d, "transporte") == ((Decimal(10 + d), "1"), (Decimal(10 + w + d), "0"))


def test_retardos_de_subida_y_bajada_distintos():
    c = Circuito()
    c.red("a", "1")
    c.red("y", "0")
    c.estimulo(Estimulo("s", "a", ((5, "0"), (20, "1"))))
    c.puerta(Puerta("g", "NOT", ("a",), "y", tplh=3, tphl=7))
    assert Simulador(c).ejecutar().cambios["y"] == ((Decimal(8), "1"), (Decimal(27), "0"))


def _dag_con_retardos(rnd):
    c = Circuito()
    entradas = [f"i{k}" for k in range(rnd.randrange(1, 4))]
    nets = list(entradas)
    for i in entradas:
        c.red(i, "0")
    puertas = []
    for g in range(rnd.randrange(1, 9)):
        tipo = rnd.choice(["NOT", "AND", "OR", "XOR", "NAND", "NOR", "XNOR"])
        ar = 1 if tipo == "NOT" else 2
        ins = tuple(rnd.choice(nets) for _ in range(ar))
        d = rnd.randrange(1, 6)
        out = f"g{g}"
        c.red(out, "U")
        puertas.append(Puerta(f"c{g}", tipo, ins, out, d, d, "transporte"))
        nets.append(out)
    for p in puertas:
        c.puerta(p)
    return c, entradas, puertas


def test_cambios_de_salida_entre_el_camino_mas_corto_y_el_mas_largo():
    """Oráculo: caminos más largo y más corto de cada entrada a cada red, por programación
    dinámica aquí (no la usa el motor). Tras un cambio de una entrada con el circuito asentado,
    todo cambio de una red ocurre entre el camino más corto y el más largo desde esa entrada."""
    rnd = random.Random(5)
    for _ in range(150):
        c, entradas, puertas = _dag_con_retardos(rnd)
        largo = {i: {i: 0} for i in entradas}
        corto = {i: {i: 0} for i in entradas}
        for i in entradas:
            for p in puertas:                       # están en orden topológico
                ds = [largo[i][x] for x in p.entradas if x in largo[i]]
                if ds:
                    largo[i][p.salida] = max(ds) + int(p.tplh)
                    corto[i][p.salida] = min(corto[i][x] for x in p.entradas if x in corto[i]) + int(p.tplh)
        for i in entradas:
            t0 = 100
            vals = {x: "0" for x in entradas}
            for e in entradas:
                c.estimulos.pop(f"s_{e}", None)
            c.estimulo(Estimulo(f"s_{i}", i, ((t0, "1"),)))
            for e in entradas:
                if e != i:
                    c.estimulo(Estimulo(f"s_{e}", e, ((0, rnd.choice("01")),)))
            del vals
            tr = Simulador(c).ejecutar()
            for red, cs in tr.cambios.items():
                for t, _ in cs:
                    if t >= t0 and red != i:
                        assert red in largo[i], (red, i)
                        assert t0 + corto[i][red] <= t <= t0 + largo[i][red], (red, t)


# -- tres estados, U y bucles --------------------------------------------------------------------

def test_bus_con_dos_buffers_de_tres_estados():
    for d1, d2, e1, e2 in itertools.product("01", "01", "01", "01"):
        c = Circuito()
        for r, v in (("d1", d1), ("d2", d2), ("e1", e1), ("e2", e2)):
            c.red(r, v)
            c.estimulo(Estimulo(f"s_{r}", r, ((0, v),)))
        c.red("bus", "Z")
        c.puerta(Puerta("b1", "BUFIF1", ("d1", "e1"), "bus", 1, 1))
        c.puerta(Puerta("b2", "BUFIF1", ("d2", "e2"), "bus", 1, 1))
        v = Simulador(c).ejecutar().valor_en("bus", 5)
        esperado = "Z"
        for d, e in ((d1, e1), (d2, e2)):
            esperado = _t("resolution", esperado, d if e == "1" else "Z")
        assert v == esperado, (d1, d2, e1, e2)


def test_u_se_propaga_salvo_que_un_cero_mande():
    c = Circuito()
    c.red("q", "U")
    c.red("a", "0")
    c.red("y", "U")
    c.red("z", "U")
    c.estimulo(Estimulo("sa", "a", ((5, "1"),)))
    c.puerta(Puerta("g", "AND", ("q", "a"), "y", 1, 1))
    c.puerta(Puerta("h", "OR", ("q", "a"), "z", 1, 1))
    tr = Simulador(c).ejecutar()
    assert tr.valor_en("y", 2) == "0" and tr.valor_en("y", 7) == "U"
    assert tr.valor_en("z", 2) == "U" and tr.valor_en("z", 7) == "1"


def test_bucle_de_retardo_cero_y_oscilador_con_retardo():
    c = Circuito()
    c.red("x", "0")
    c.puerta(Puerta("g", "NOT", ("x",), "x"))
    with pytest.raises(DomainError, match="INVALID_CYCLE"):
        Simulador(c, max_delta=1000).ejecutar()
    c = Circuito()
    for r, v in (("a", "0"), ("b", "1"), ("c", "0")):      # un único frente circulando
        c.red(r, v)
    c.red("e", "1")
    c.estimulo(Estimulo("se", "e", ((0, "1"),)))
    c.puerta(Puerta("g1", "NAND", ("c", "e"), "a", 1, 1))
    c.puerta(Puerta("g2", "NOT", ("a",), "b", 1, 1))
    c.puerta(Puerta("g3", "NOT", ("b",), "c", 1, 1))
    tr = Simulador(c).ejecutar(hasta=60)
    flancos = [t for t, v in tr.cambios["a"] if v == "1"]
    assert len(flancos) >= 5
    assert {b - a for a, b in itertools.pairwise(flancos[2:])} == {Decimal(6)}
    with pytest.raises(DomainError, match="EVENT_LIMIT"):
        Simulador(c, max_eventos=50).ejecutar()


def test_traza_json_ida_y_vuelta_y_digest_determinista():
    rnd = random.Random(9)
    c, _, _ = _dag_con_retardos(rnd)
    for e in [x for x in c.redes if x.startswith("i")]:
        c.estimulo(Estimulo(f"s_{e}", e, ((1, "1"), (4, "0"), (9, "1"))))
    t1, t2 = Simulador(c).ejecutar(), Simulador(c).ejecutar()
    assert t1.digest == t2.digest
    t3 = Traza.desde_json(t1.a_json())
    assert t3 == t1 and t3.digest == t1.digest
    p = next(iter(c.puertas.values()))
    c.puertas[p.id] = Puerta(p.id, p.tipo, p.entradas, p.salida, p.tplh + 1, p.tphl + 1, p.modelo)
    assert Simulador(c).ejecutar().digest != t1.digest
    with pytest.raises(ValidationError):
        Traza.desde_json('{"schema": "digital-trace/1"}')


def test_entradas_invalidas():
    c = Circuito()
    c.red("a")
    with pytest.raises(ValidationError):
        c.red("a")
    with pytest.raises(ValidationError):
        Puerta("g", "AND", ("a",), "a")
    with pytest.raises(ValidationError):
        Puerta("g", "BUFIF1", ("a",), "a")
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "a", tplh=-1)
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "a", modelo="otro")
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "a", tplh=1.5)
    with pytest.raises(ValidationError):
        Estimulo("s", "a", ((2, "1"), (2, "0")))
    with pytest.raises(ValidationError):
        c.puerta(Puerta("g", "NOT", ("a",), "nada"))


def test_transporte_anula_lo_programado_despues_con_subida_y_bajada_distintas():
    """VHDL ``transport``: un cambio nuevo borra los pendientes del conductor en su instante o
    después. Con tplh = 5 y tphl = 1, subir en 10 programa 1 en 15; bajar en 12 programa 0 en 13
    y borra el de 15, así que la salida nunca sube."""
    c = Circuito()
    c.red("a", "0")
    c.red("y", "0")
    c.estimulo(Estimulo("s", "a", ((10, "1"), (12, "0"))))
    c.puerta(Puerta("g", "BUF", ("a",), "y", 5, 1, "transporte"))
    assert Simulador(c).ejecutar().cambios["y"] == ()


def test_el_cambio_a_desconocido_usa_el_retardo_menor():
    c = Circuito()
    c.red("a", "1")
    c.red("y", "0")
    c.estimulo(Estimulo("s", "a", ((10, "X"),)))
    c.puerta(Puerta("g", "NOT", ("a",), "y", tplh=3, tphl=7))
    assert Simulador(c).ejecutar().cambios["y"] == ((Decimal(13), "X"),)


def test_mux2_igual_que_la_sop_sin_riesgos_con_las_tablas_oficiales():
    """Con datos 0/1 y cualquier s, MUX2(d0, d1, s) = d0·s' + d1·s + d0·d1 evaluada con las
    tablas IEEE 1164 transcritas; con s conocido y dato desconocido, buffer del elegido."""
    for d0, d1, s in itertools.product("01", "01", _ORDEN):
        t1 = _t("and", d0, _not(s))
        t2 = _t("and", d1, s)
        t3 = _t("and", d0, d1)
        esperado = _t("or", _t("or", t1, t2), t3)
        assert V.puerta("MUX2", [d0, d1, s]) == esperado, (d0, d1, s)
    for d0, d1 in itertools.product(_ORDEN, repeat=2):
        assert V.puerta("MUX2", [d0, d1, "0"]) == V.buf(d0)
        assert V.puerta("MUX2", [d0, d1, "1"]) == V.buf(d1)
    with pytest.raises(ValidationError):
        V.puerta("MUX2", ["0", "1"])


def test_equivalencia_exhaustiva_con_el_certificado_en_un_alcance_finito():
    """Todos los circuitos de 1 y 2 puertas sobre 2 entradas (las 7 clases de F8-Q, aridad
    1 en NOT y 2 en las demás, cualquier conexión, pines repetidos incluidos), con los 4
    estados iniciales de las entradas y una secuencia de Gray: mismos valores asentados que
    el motor certificado en cada instante (retardo 0)."""
    L, H = LogicState.LOW, LogicState.HIGH

    def opciones(redes):
        for k in GateKind:
            if k is GateKind.NOT:
                for a in redes:
                    yield k, (a,)
            else:
                for a, b in itertools.product(redes, repeat=2):
                    yield k, (a, b)

    circuitos = [[g] for g in opciones(["i0", "i1"])]
    circuitos += [[g1, g2] for g1 in opciones(["i0", "i1"]) for g2 in opciones(["i0", "i1", "g0"])]
    gray = {"i0": (L, H, H, L, L), "i1": (L, L, H, H, L)}
    n = 0
    for puertas in circuitos:
        for ini in itertools.product((L, H), repeat=2):
            cert = DigitalCircuit()
            for k, nid in enumerate(("i0", "i1")):
                cert.add_net(nid, ini[k])
                cert.add_stimulus(PatternStimulus(f"s{k}", nid, Decimal(1), Decimal(1), gray[nid]))
            for j, (kind, ins) in enumerate(puertas):
                cert.add_net(f"g{j}", L)
                cert.add_component(DigitalComponent(f"c{j}", kind, ins, f"g{j}"))
            traza = Simulador(desde_certificado(cert)).ejecutar()
            sim = DigitalSimulator(cert)
            for t in _instantes(cert):
                sim.run_until(t)
                for net in cert.nets():
                    assert traza.valor_en(net.net_id, t) == str(int(net.state)), (puertas, ini, t)
            n += 1
    assert n == 4 * (26 + 26 * 57)


@pytest.mark.parametrize("x_primero", [True, False])
def test_transporte_con_entradas_simultaneas_no_depende_del_orden(x_primero):
    """Regresión (encontrada en DL-10): AND de transporte con tplh = 1 y tphl = 3; x sube y y
    baja en el mismo instante (01 → 10, la salida sigue en 0). Si la cola procesaba antes x,
    la puerta programaba un 1 en t + 1 y el 0 en t + 3, y anular «desde t + 3» dejaba un
    impulso de 1 que con el otro orden no salía. Como en VHDL (los cambios de un ciclo delta
    se aplican juntos), ahora lo programado en el mismo ciclo se retira al reevaluar."""
    c = Circuito()
    c.red("x", "0")
    c.red("y", "1")
    c.red("o", "0")
    c.puerta(Puerta("g", "AND", ("x", "y"), "o", tplh=Decimal(1), tphl=Decimal(3),
                    modelo="transporte"))
    primero, segundo = (("x", "1"), ("y", "0")) if x_primero else (("y", "0"), ("x", "1"))
    c.estimulo(Estimulo("a_" + primero[0], primero[0], ((Decimal(5), primero[1]),)))
    c.estimulo(Estimulo("b_" + segundo[0], segundo[0], ((Decimal(5), segundo[1]),)))
    tr = Simulador(c).ejecutar()
    assert [tr.valor_en("o", Decimal(t)) for t in range(12)] == ["0"] * 12
