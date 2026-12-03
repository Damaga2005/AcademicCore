# SPDX-License-Identifier: MIT
"""DL-8b décima vuelta: latch D por nivel (``DLATCH``) en el lienzo y en el motor de eventos.

Oráculos:

- **latch ideal sobre formas de onda escalonadas**: un recorrido de los cambios de D y EN
  (independiente del motor) da la salida de un latch sin retardo, L(t); con retardo d igual
  de subida y bajada, el motor tiene que dar Q(t) = L(t − d) en cada punto medio de la
  rejilla. Se excluyen de este oráculo los cambios de D justo en un cierre (prueba aparte:
  dan X sea cual sea el orden de la cola);
- **cinco valores**: EN desconocido con D ≠ Q da X; con D = Q, Q no cambia;
- **ida y vuelta** en JSON del diseño y del circuito ampliado;
- **temporización del lienzo con latches** contra el motor de eventos: si el análisis da
  holguras estrictamente positivas, la simulación con retardos captura como el latch ideal.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as Fr

import pytest

from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
)
from academic_core.errors import ValidationError


def _latch_motor(d_cambios, en_cambios, retardo, flanco="asc", q0="0", ids=("ed", "een")):
    c = Circuito()
    c.red("d", d_cambios[0][1])
    c.red("en", en_cambios[0][1])
    c.red("q", q0)
    c.estimulo(Estimulo(ids[0], "d", tuple((Decimal(t), v) for t, v in d_cambios)))
    c.estimulo(Estimulo(ids[1], "en", tuple((Decimal(t), v) for t, v in en_cambios)))
    r = Decimal(retardo)
    c.puerta(Puerta("L", "DLATCH", ("d", "en"), "q", r, r, flanco=flanco))
    return c


def _ideal(d_cambios, en_cambios, q0, activo):
    """L(t) por tramos: [(t, valor)] de un latch sin retardo."""
    tiempos = sorted({t for t, _ in d_cambios} | {t for t, _ in en_cambios})
    d = en = None
    q = q0
    out = []
    for t in tiempos:
        d = next((v for tt, v in reversed(d_cambios) if tt <= t), d)
        en = next((v for tt, v in reversed(en_cambios) if tt <= t), en)
        if en == activo:
            q = d
        out.append((t, q))
    return out


def _valor_en(tramos, t, q0):
    v = q0
    for tt, x in tramos:
        if tt <= t:
            v = x
    return v


def _onda(rng, n, prohibidos=()):
    t, v, out = 0, rng.choice("01"), []
    out.append((0, v))
    for _ in range(n):
        t += rng.randint(1, 5)
        while t in prohibidos:
            t += 1
        v = "1" if v == "0" else "0"
        out.append((t, v))
    return out


def test_latch_del_motor_contra_el_latch_ideal():
    rng = random.Random(1020)
    transparentes = cerrados = 0
    for _ in range(300):
        flanco = rng.choice(("asc", "desc"))
        activo = "1" if flanco == "asc" else "0"
        en = _onda(rng, 12)
        cierres = {t for k, (t, v) in enumerate(en) if k and v != activo}
        d = _onda(rng, 25, prohibidos=cierres)
        ret = rng.randint(1, 3)
        q0 = rng.choice("01")
        c = _latch_motor(d, en, ret, flanco, q0)
        fin = max(d[-1][0], en[-1][0]) + 10
        tr = Simulador(c).ejecutar(Decimal(fin))
        ideal = _ideal(d, en, q0, activo)
        for k in range(fin):
            s = Fr(2 * k + 1, 2)
            esperado = q0 if s < ret else _valor_en(ideal, s - ret, q0)
            assert tr.valor_en("q", Decimal(2 * k + 1) / 2) == esperado, (flanco, d, en, ret, s)
        for t, v in en:
            transparentes += v == activo
            cerrados += v != activo
    assert transparentes > 500 and cerrados > 500


@pytest.mark.parametrize("ids", [("ed", "een"), ("zd", "aen")])
def test_dato_que_cambia_al_cerrar_da_x_sea_cual_sea_el_orden(ids):
    # EN baja en 10 (cierra) y D cambia en 10: X en los dos órdenes de la cola
    c = _latch_motor([(0, "0"), (10, "1")], [(0, "1"), (10, "0")], 1, ids=ids)
    tr = Simulador(c).ejecutar(Decimal(20))
    assert tr.valor_en("q", Decimal("10.5")) == "0"
    assert tr.valor_en("q", Decimal(15)) == "X"
    # al abrir con un cambio simultáneo de D no hay ambigüedad: pasa el D nuevo
    c = _latch_motor([(0, "0"), (10, "1")], [(0, "0"), (10, "1")], 1, ids=ids)
    assert Simulador(c).ejecutar(Decimal(20)).valor_en("q", Decimal(15)) == "1"


@pytest.mark.parametrize("ids", [("ed", "een"), ("zd", "aen")])
def test_cierre_desde_en_desconocido_con_cambio_de_d_da_x(ids):
    # EN pasa a X (con D = Q, Q no cambia) y en 10 baja a 0 a la vez que cambia D: X
    c = _latch_motor([(0, "0"), (10, "1")], [(0, "0"), (5, "X"), (10, "0")], 1, ids=ids)
    tr = Simulador(c).ejecutar(Decimal(20))
    assert tr.valor_en("q", Decimal(8)) == "0"
    assert tr.valor_en("q", Decimal(15)) == "X"


def test_cinco_valores_en_desconocido():
    # EN = X: con D ≠ Q, X; con D = Q, nada cambia
    assert V.biestable("DLATCH", "0", ("1",), "0", "X") == "X"
    assert V.biestable("DLATCH", "1", ("1",), "0", "X") == "1"
    assert V.biestable("DLATCH", "0", ("1",), "0", "1") == "1"
    assert V.biestable("DLATCH", "0", ("1",), "1", "0") == "0"     # cerrado: se queda
    assert V.biestable("DLATCH", "0", ("1",), "1", "1", flanco="desc") == "0"
    assert V.biestable("DLATCH", "0", ("1",), "1", "0", flanco="desc") == "1"
    assert V.biestable("DLATCH", "0", ("X",), "0", "1") == "X"
    assert V.biestable("DLATCH", "1", ("0",), "0", "1", clr_n="0") == "0"
    c = _latch_motor([(0, "1")], [(0, "0"), (5, "X")], 1)
    assert Simulador(c).ejecutar(Decimal(10)).valor_en("q", Decimal(8)) == "X"
    c = _latch_motor([(0, "0")], [(0, "0"), (5, "X")], 1)
    assert Simulador(c).ejecutar(Decimal(10)).valor_en("q", Decimal(8)) == "0"


def test_latch_en_el_lienzo_y_json():
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.digital2.motor import (
        circuito_a_json,
        circuito_desde_json,
    )
    from academic_core.domain.digital.digital2.puente import desde_plano
    from academic_core.domain.digital.drc import pines_biestable
    d = DigitalDesign()
    en, dd = d.add_input(0, 0), d.add_input(0, 40)
    lt = d.add_gate("DLATCH", 60, 0)
    assert pines_biestable(d.elements[lt]) == ("D", "CLK")
    d.set_flipflop(lt, flanco="desc", inicial=1)
    d.set_delay(lt, 2)
    d.connect(dd, lt, 0)
    d.connect(en, lt, 1)
    d2 = DigitalDesign.from_json(d.to_json())
    assert d2.elements[lt] == d.elements[lt]
    els, w = d2.datos_planos()
    c, _ = desde_plano(els, w)
    c2 = circuito_desde_json(circuito_a_json(c))
    assert circuito_a_json(c2) == circuito_a_json(c)
    assert d2.es_secuencial()


def test_fsm_del_lienzo_rechaza_latches():
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    d.rename(clk, "CLK")
    lt = d.add_gate("DLATCH", 60, 0)
    g = d.add_gate("NOT", 120, 0)
    d.connect("CLK", lt, 1)
    d.connect(lt, g, 0)
    d.connect(g, lt, 0)
    with pytest.raises(ValidationError, match="latch por nivel"):
        Q.fsm_de_esquema(d, "CLK")


# -- temporización del lienzo con latches contra el motor -------------------------------------

_OPS = {"AND": lambda v: int(all(v)), "OR": lambda v: int(any(v)),
        "NAND": lambda v: 1 - int(all(v)), "NOR": lambda v: 1 - int(any(v)),
        "XOR": lambda v: sum(v) % 2, "NOT": lambda v: 1 - v[0]}


def _lienzo_con_latches(rng, T_, ciclos):
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    d.set_stimulus(clk, mode="toggle", first="HIGH", start=str(2 * T_), period=str(Fr(T_, 2)),
                   count=2 * ciclos)
    seq = []
    for i in range(rng.randint(2, 4)):
        tipo = "DLATCH" if i == 0 or rng.random() < 0.5 else "DFF"
        f = d.add_gate(tipo, 100, 60 * i)
        d.set_flipflop(f, flanco=rng.choice(("asc", "desc")), inicial=rng.randint(0, 1))
        d.set_delay(f, rng.randint(1, 2))
        d.connect(clk, f, 1)
        seq.append(f)
    puertas = []
    for i in range(rng.randint(1, 3)):
        tipo = rng.choice(list(_OPS))
        g = d.add_gate(tipo, 200, 60 * i)
        d.set_delay(g, rng.randint(1, 3))
        for p in range(d.elements[g]["n"]):
            d.connect(rng.choice(seq + puertas), g, p)
        puertas.append(g)
    for f in seq:
        d.connect(rng.choice([x for x in seq + puertas if x != f]), f, 0)
    return d, clk, seq


def _ideal_cierres(d, seq, T_, ciclos):
    """Valor que guarda cada elemento en cada cierre (latch) o flanco (biestable), en un
    modelo ideal sin retardos en el que los latches transparentes propagan al instante.
    Entre sucesos se busca el punto fijo combinacional (si no lo hay, se descarta)."""
    els, wires = d.datos_planos()
    src = {(dd, p): s for s, dd, p in wires}
    q = {f: els[f]["inicial"] for f in seq}

    def valor(n, cache):
        if n in q:
            return q[n]
        if n not in cache:
            e = els[n]
            cache[n] = _OPS[e["type"]]([valor(src[(n, p)], cache) for p in range(e["n"])])
        return cache[n]

    hist = {f: [] for f in seq}
    for i in range(-1, 2 * ciclos):
        t = 2 * T_ + i * Fr(T_, 2)
        nivel = 1 if i % 2 == 0 else 0                  # el reloj tras este cambio
        flanco = "asc" if nivel else "desc"
        cache: dict = {}
        # i = −1: el tramo inicial, con el reloj en 0 desde el arranque (sin flanco)
        captura = {f: valor(src[(f, 0)], cache) for f in seq
                   if i >= 0 and els[f]["type"] == "DFF" and els[f]["flanco"] == flanco}
        q.update(captura)
        for f, v in captura.items():
            hist[f].append((t, v))
        # latches transparentes en este tramo: punto fijo
        abiertos = [f for f in seq if els[f]["type"] == "DLATCH"
                    and (els[f]["flanco"] == "asc") == bool(nivel)]
        for _ in range(len(seq) + 2):
            cache = {}
            nuevos = {f: valor(src[(f, 0)], cache) for f in abiertos}
            if all(q[f] == v for f, v in nuevos.items()):
                break
            q.update(nuevos)
        else:
            return None
        # los que se cierran en este cambio guardan lo que tenían
        for f in seq:
            if i >= 0 and els[f]["type"] == "DLATCH" and (els[f]["flanco"] == "asc") != bool(nivel):
                hist[f].append((t, q[f]))
    return hist


def test_temporizacion_del_lienzo_con_latches_contra_el_motor():
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.digital2.motor import Simulador as Sim
    from academic_core.domain.digital.digital2.puente import desde_plano
    from academic_core.domain.digital.seq import sta as S
    rng = random.Random(1021)
    seguros = prestan = con_fallo = 0
    for _ in range(200):
        T_ = rng.choice((10, 12, 16, 20, 30))
        ciclos = 8
        d, _clk, seq = _lienzo_con_latches(rng, T_, ciclos)
        red = Q.red_sta_de_esquema(d, str(T_), "0", "0")
        assert any(e.tipo == "latch" for e in red.elementos.values())
        inf = S.analizar(red)
        estricto = inf.converge and all(p.holgura > 0 for p in inf.setup + inf.hold)
        ideal = _ideal_cierres(d, seq, T_, ciclos)
        if ideal is None:
            continue
        els, wires = d.datos_planos()
        c, _ = desde_plano(els, wires)
        tr = Sim(c).ejecutar(2 * T_ + (ciclos + 1) * T_)
        if not estricto:
            # el oráculo distingue: sin holgura, a menudo el motor no coincide con el ideal
            con_fallo += not all(
                tr.valor_en(f, Decimal((t + Fr(T_, 2) - Fr(1, 100)).numerator)
                            / (t + Fr(T_, 2) - Fr(1, 100)).denominator) == str(v)
                for f in seq for t, v in ideal[f] if t >= 3 * T_)
            continue
        seguros += 1
        prestan += any(v > 0 for v in inf.prestamo.values())
        # tras el primer ciclo (los latches transparentes al arrancar ya se asentaron), lo
        # que guarda cada elemento en cada cierre: se lee justo antes del cambio siguiente
        for f in seq:
            for t, v in ideal[f]:
                if t < 3 * T_:
                    continue
                lee = t + Fr(T_, 2) - Fr(1, 100)
                got = tr.valor_en(f, Decimal(lee.numerator) / lee.denominator)
                assert got == str(v), (T_, els, f, t)
    assert seguros > 60 and prestan > 30 and con_fallo > 10
