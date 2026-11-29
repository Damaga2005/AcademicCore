# SPDX-License-Identifier: MIT
"""DL-5, tercera vuelta: riesgos de una transición por análisis lógico (``carreras.py``).

Evidencia independiente del propio análisis:

- simulación dirigida por eventos (``motor.Simulador``, inercial) con retardos y desfases de
  entrada aleatorios: nunca ve más cambios de los que el análisis da como máximo ni acaba en un
  valor que no prevé (cota superior, contrastada en circuitos generados);
- búsqueda en una rejilla de retardos que **alcanza** el máximo en circuitos con nombre;
- el análisis de riesgos de dos niveles (``boolean.hazards``, por cubiertas) en SOP con un
  solo cambio;
- la caracterización clásica del riesgo estático de función (hay una celda del cubo de la
  transición con el otro valor);
- la simulación ternaria de Eichelberger frente a las carreras con cables (relación conocida
  de la literatura; aquí solo se contrasta en circuitos generados).
"""

from __future__ import annotations

import itertools as it
import random

import pytest

from academic_core.domain.digital.digital2 import valores as V
from academic_core.domain.digital.digital2.analisis import cambios_efectivos
from academic_core.domain.digital.digital2.carreras import (
    MAX_ESTADOS,
    cambios_de_funcion,
    carreras,
    ternario,
)
from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
)
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

TIPOS2 = ("AND", "OR", "NAND", "NOR", "XOR", "XNOR")


def _aleatorio(rng: random.Random, n_in: int, n_g: int):
    """Circuito sin realimentación: cada puerta toma redes anteriores."""
    c = Circuito()
    redes = [c.red(f"i{k}", "0") for k in range(n_in)]
    puertas = []
    for g in range(n_g):
        tipo = rng.choice(TIPOS2 + ("NOT", "MUX2"))
        ar = 1 if tipo == "NOT" else 3 if tipo == "MUX2" else rng.choice((2, 2, 3))
        ins = tuple(rng.choice(redes) for _ in range(ar))
        out = c.red(f"n{g}", "U")
        puertas.append((f"g{g}", tipo, ins, out))
        redes.append(out)
    return _con_puertas(c, puertas), puertas


def _con_puertas(c: Circuito, puertas, retardos=None, cables=None):
    """Copia ``c`` con las puertas y sus retardos; ``cables[(g, k)]`` inserta un BUF con ese
    retardo en el pin k de la puerta g."""
    d = Circuito()
    for r, v in c.redes.items():
        if not r.startswith("w_"):
            d.red(r, v)
    for g, tipo, ins, out in puertas:
        ins2 = []
        for k, r in enumerate(ins):
            if cables is not None:
                w = d.red(f"w_{g}_{k}", "U")
                t = cables[(g, k)]
                d.puerta(Puerta(f"b_{g}_{k}", "BUF", (r,), w, t, t))
                ins2.append(w)
            else:
                ins2.append(r)
        lh, hl = (retardos or {}).get(g, (0, 0))
        d.puerta(Puerta(g, tipo, tuple(ins2), out, lh, hl))
    return d


def _simular(c: Circuito, puertas, desde, hasta, retardos, desfase, cables=None):
    """Estado estable con ``desde`` (redes iniciales ya asentadas) y cada entrada que cambia
    lo hace en 10 + su desfase. Devuelve la traza."""
    v = dict(desde)
    for _, tipo, ins, out in puertas:
        v[out] = V.puerta(tipo, [v[r] for r in ins])
    d = _con_puertas(c, puertas, retardos, cables)
    for r in list(d.redes):
        if r in v:
            d.redes[r] = v[r]
        else:                                    # cable: el valor de su fuente
            g, k = r[2:].rsplit("_", 1)
            fuente = next(p for p in puertas if p[0] == g)[2][int(k)]
            d.redes[r] = v[fuente]
    for e in desde:
        cs = [(0, desde[e])] + ([(10 + desfase[e], hasta[e])] if hasta[e] != desde[e] else [])
        d.estimulo(Estimulo(f"s_{e}", e, tuple(cs)))
    return Simulador(d).ejecutar()


def _transicion(rng, n_in):
    while True:
        a = {f"i{k}": rng.choice("01") for k in range(n_in)}
        b = {f"i{k}": rng.choice("01") for k in range(n_in)}
        if a != b:
            return a, b


# ------------------------------------------------------------------ circuitos con nombre

def _x_y_no_x(tipo):
    c = Circuito()
    c.red("x", "0")
    c.red("a")
    c.red("y")
    c.puerta(Puerta("inv", "NOT", ("x",), "a"))
    c.puerta(Puerta("g", tipo, ("a", "x"), "y"))
    return c


def _abc():
    """F = A'B + AC (riesgo estático de 1 al cambiar A con B = C = 1)."""
    c = Circuito()
    for n in "abc":
        c.red(n, "0")
    for n in ("na", "p", "q", "f"):
        c.red(n)
    c.puerta(Puerta("inv", "NOT", ("a",), "na"))
    c.puerta(Puerta("g1", "AND", ("na", "b"), "p"))
    c.puerta(Puerta("g2", "AND", ("a", "c"), "q"))
    c.puerta(Puerta("o", "OR", ("p", "q"), "f"))
    return c


def _dinamico():
    """f = x·(x' + x''): f = x, pero por tres caminos de longitudes distintas."""
    c = Circuito()
    c.red("x", "0")
    for n in ("n1", "n2", "o", "f"):
        c.red(n)
    c.puerta(Puerta("inv1", "NOT", ("x",), "n1"))
    c.puerta(Puerta("inv2", "NOT", ("n1",), "n2"))
    c.puerta(Puerta("or", "OR", ("n1", "n2"), "o"))
    c.puerta(Puerta("and", "AND", ("x", "o"), "f"))
    return c


def test_x_y_no_x_por_direcciones():
    for tipo, sube, baja in (("NAND", "estático", "ninguno"), ("NOR", "ninguno", "estático")):
        c = _x_y_no_x(tipo)
        assert carreras(c, {"x": "0"}, {"x": "1"}, redes=["y"]).veredictos["y"].tipo == sube
        assert carreras(c, {"x": "1"}, {"x": "0"}, redes=["y"]).veredictos["y"].tipo == baja
        # Con retardos en los cables, las dos direcciones tienen riesgo.
        for d, h in (("0", "1"), ("1", "0")):
            v = carreras(c, {"x": d}, {"x": h}, "puertas_y_cables", ["y"]).veredictos["y"]
            assert v.tipo == "estático" and v.origen == "lógico" and v.max_cambios == 2


def test_abc_un_cambio_y_varios():
    c = _abc()
    v = carreras(c, {"a": "1", "b": "1", "c": "1"}, {"a": "0", "b": "1", "c": "1"}).veredictos["f"]
    assert (v.tipo, v.origen, v.max_cambios, v.finales) == ("estático", "lógico", 2, ("1",))
    assert v.testigo[0] == ("a",) and "riesgo estático (lógico)" in v.texto()
    # Con B = 0 no hay riesgo al cambiar A.
    assert carreras(c, {"a": "1", "b": "0", "c": "1"},
                    {"a": "0", "b": "0", "c": "1"}).veredictos["f"].tipo == "ninguno"
    # Varios cambios: f(001) = f(110) = 0 pero por el camino puede valer 1: de función.
    v2 = carreras(c, {"a": "0", "b": "0", "c": "1"}, {"a": "1", "b": "1", "c": "0"}).veredictos["f"]
    assert v2.tipo == "estático" and v2.origen == "función"
    assert cambios_de_funcion(c, "f", {"a": "0", "b": "0", "c": "1"}, {"a": "1", "b": "1", "c": "0"}) == 2


def test_dinamico_detectado_y_alcanzado_con_retardos():
    c = _dinamico()
    v = carreras(c, {"x": "0"}, {"x": "1"}).veredictos["f"]
    assert (v.tipo, v.origen, v.max_cambios) == ("dinámico", "lógico", 3)
    assert cambios_de_funcion(c, "f", {"x": "0"}, {"x": "1"}) == 1
    # El motor de eventos alcanza los 3 cambios con algún retardo de la rejilla {1, 2, 3}.
    puertas = [(p.id, p.tipo, p.entradas, p.salida) for p in c.puertas.values()]
    vistos = set()
    for ds in it.product((1, 2, 3), repeat=4):
        ret = {g[0]: (d, d) for g, d in zip(puertas, ds)}
        tr = _simular(c, puertas, {"x": "0"}, {"x": "1"}, ret, {"x": 0})
        vistos.add(len(cambios_efectivos(tr, "f")))
    assert max(vistos) == 3 and vistos <= {1, 3}
    # Al bajar x no hay riesgo: f = x·(…) cae con x.
    assert carreras(c, {"x": "1"}, {"x": "0"}).veredictos["f"].tipo == "ninguno"


def test_abc_maximo_alcanzado_en_rejilla():
    c = _abc()
    puertas = [(p.id, p.tipo, p.entradas, p.salida) for p in c.puertas.values()]
    a, b = {"a": "1", "b": "1", "c": "1"}, {"a": "0", "b": "1", "c": "1"}
    vistos = set()
    for ds in it.product((1, 2), repeat=4):
        ret = {g[0]: (d, d) for g, d in zip(puertas, ds)}
        tr = _simular(c, puertas, a, b, ret, dict.fromkeys(a, 0))
        vistos.add(len(cambios_efectivos(tr, "f")))
    assert vistos == {0, 2}


# ------------------------------------------------- cota superior frente a la simulación

@pytest.mark.parametrize("semilla", range(6))
def test_simulacion_nunca_supera_el_analisis(semilla):
    rng = random.Random(1000 + semilla)
    for _ in range(25):
        n_in = rng.choice((2, 3))
        c, puertas = _aleatorio(rng, n_in, rng.choice((2, 3, 4)))
        a, b = _transicion(rng, n_in)
        inf = carreras(c, a, b)
        cab = carreras(c, a, b, "puertas_y_cables")
        ta, tb = ternario(c, a, b)
        for _ in range(6):
            ret = {g[0]: (rng.randint(0, 4), rng.randint(0, 4)) for g in puertas}
            des = {e: rng.randint(0, 3) for e in a}
            tr = _simular(c, puertas, a, b, ret, des)
            cables = {(g[0], k): rng.randint(0, 3) for g in puertas for k in range(len(g[2]))}
            tr2 = _simular(c, puertas, a, b, ret, des, cables)
            for r, v in inf.veredictos.items():
                n1, n2 = len(cambios_efectivos(tr, r)), len(cambios_efectivos(tr2, r))
                assert n1 <= v.max_cambios, (semilla, r)
                assert tr.valor_en(r, 1000) in v.finales
                w = cab.veredictos[r]
                assert n2 <= w.max_cambios and v.max_cambios <= w.max_cambios
                assert tr2.valor_en(r, 1000) in w.finales
                if ta[r] != "X":                         # ternario: estable
                    assert n1 == n2 == 0
                assert tb[r] == tr.valor_en(r, 1000)


# ------------------------------------------------- ternario frente a carreras con cables

def _latch_nor():
    c = Circuito()
    c.red("s", "0")
    c.red("r", "0")
    c.red("q", "1")
    c.red("qn", "0")
    c.puerta(Puerta("g1", "NOR", ("r", "qn"), "q"))
    c.puerta(Puerta("g2", "NOR", ("s", "q"), "qn"))
    return c


@pytest.mark.parametrize("semilla", range(4))
def test_ternario_coincide_con_carreras_con_cables(semilla):
    rng = random.Random(7 + semilla)
    casos = 0
    for _ in range(40):
        n_in = rng.choice((2, 3))
        c, _ = _aleatorio(rng, n_in, rng.choice((2, 3, 4)))
        a, b = _transicion(rng, n_in)
        ta, tb = ternario(c, a, b)
        inf = carreras(c, a, b, "puertas_y_cables")
        for r, v in inf.veredictos.items():
            assert (ta[r] == "X") == (v.max_cambios != 0), (semilla, r)
            assert (tb[r] != "X") == (len(v.finales) == 1 and v.tipo != "oscilación")
            if tb[r] != "X":
                assert v.finales == (tb[r],)
            casos += 1
    assert casos > 100


def test_latch_nor_carrera_y_oscilacion():
    c = _latch_nor()
    # Mantener (S = R = 0) y poner S = 1: Q pasa a 1 limpio… ya está a 1; R = 1: Q baja.
    v = carreras(c, {"s": "0", "r": "0"}, {"s": "0", "r": "1"}).veredictos
    assert v["q"].tipo == "ninguno" and v["q"].finales == ("0",) and v["qn"].finales == ("1",)
    # Desde S = R = 1 (Q = QN = 0) a S = R = 0: carrera; con varios ganadores, oscilación.
    c.redes["q"] = "0"
    v = carreras(c, {"s": "1", "r": "1"}, {"s": "0", "r": "0"}).veredictos
    assert v["q"].tipo == "oscilación" and v["q"].max_cambios is None
    assert set(v["q"].finales) == {"0", "1"}
    _ta, tb = ternario(c, {"s": "1", "r": "1"}, {"s": "0", "r": "0"})
    assert tb["q"] == tb["qn"] == "X"
    with pytest.raises(ValidationError):
        cambios_de_funcion(c, "q", {"s": "1", "r": "1"}, {"s": "0", "r": "0"})


# ------------------------------------------------------------- riesgo de función

@pytest.mark.parametrize("semilla", range(3))
def test_funcion_estatica_coincide_con_la_caracterizacion_clasica(semilla):
    rng = random.Random(55 + semilla)
    for _ in range(60):
        c, puertas = _aleatorio(rng, 3, rng.choice((2, 3, 4)))
        a, b = _transicion(rng, 3)
        out = puertas[-1][3]
        cambian = [e for e in a if a[e] != b[e]]

        def f(ins, puertas=puertas, out=out):
            v = dict(ins)
            for _, tipo, xs, o in puertas:
                v[o] = V.puerta(tipo, [v[x] for x in xs])
            return v[out]

        cubo = [f({**a, **{e: b[e] for e, s in zip(cambian, bits) if s}})
                for bits in it.product((0, 1), repeat=len(cambian))]
        n = cambios_de_funcion(c, out, a, b)
        assert n % 2 == (f(a) != f(b)) and n <= len(cambian)
        if f(a) == f(b):
            assert (n >= 2) == any(x != f(a) for x in cubo)


# ------------------------------------------------- dos niveles frente a boolean.hazards

def _sop(cubos, nombres="abc"):
    c = Circuito()
    for x in nombres:
        c.red(x, "0")
        c.red(f"n{x}")
        c.puerta(Puerta(f"inv_{x}", "NOT", (x,), f"n{x}"))
    prods = []
    for k, cubo in enumerate(cubos):
        lits = [x if s == "1" else f"n{x}" for x, s in zip(nombres, cubo) if s != "-"]
        p = c.red(f"p{k}")
        c.puerta(Puerta(f"and{k}", "AND" if len(lits) > 1 else "BUF", tuple(lits), p))
        prods.append(p)
    c.red("f")
    c.puerta(Puerta("or", "OR" if len(prods) > 1 else "BUF", tuple(prods), "f"))
    return c


def test_sop_un_cambio_coincide_con_el_analisis_por_cubiertas():
    from academic_core.domain.digital.boolean import parse_expr
    from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
    rng = random.Random(3)
    comprobados = 0
    for _ in range(60):
        cubos = sorted({"".join(rng.choice("01-") for _ in range(3))
                        for _ in range(rng.randint(1, 4))} - {"---"})
        if not cubos:
            continue
        texto = " + ".join("*".join(f"{x}'" if s == "0" else x for x, s in zip("abc", cb) if s != "-")
                           for cb in cubos)
        inf = riesgos_estaticos(parse_expr(texto), "abc")
        pares = {frozenset(r.celdas) for r in inf.riesgos}
        c = _sop(cubos)
        on = {m for m in range(8) for cb in cubos
              if all(s == "-" or int(s) == (m >> (2 - j)) & 1 for j, s in enumerate(cb))}
        for m in on:
            for j in range(3):
                m2 = m ^ (1 << (2 - j))
                if m2 not in on or m2 < m:
                    continue
                a = {x: str((m >> (2 - i)) & 1) for i, x in enumerate("abc")}
                b = {x: str((m2 >> (2 - i)) & 1) for i, x in enumerate("abc")}
                v = carreras(c, a, b, redes=["f"]).veredictos["f"]
                assert (v.tipo == "estático") == (frozenset((m, m2)) in pares), (texto, m, m2)
                comprobados += 1
    assert comprobados > 30


# ------------------------------------------------------------------ entradas no válidas

def test_entradas_no_validas_y_topes():
    c = _abc()
    a, b = {"a": "1", "b": "1", "c": "1"}, {"a": "0", "b": "1", "c": "1"}
    for malo in ({"a": "1"}, {**a, "z": "1"}, {**a, "a": "X"}):
        with pytest.raises(ValidationError):
            carreras(c, malo, b)
    with pytest.raises(ValidationError):
        carreras(c, a, a)                                     # no cambia nada
    with pytest.raises(ValidationError):
        carreras(c, a, b, "otro")
    with pytest.raises(ValidationError):
        carreras(c, a, b, redes=["nada"])
    t = Circuito()
    t.red("d", "0")
    t.red("e", "1")
    t.red("bus", "Z")
    t.puerta(Puerta("b", "BUFIF1", ("d", "e"), "bus"))
    with pytest.raises(ValidationError):
        carreras(t, {"d": "0", "e": "1"}, {"d": "1", "e": "1"})
    m = Circuito()
    m.red("x", "0")
    m.red("y")
    m.puerta(Puerta("g1", "NOT", ("x",), "y"))
    m.puerta(Puerta("g2", "BUF", ("x",), "y"))
    with pytest.raises(ValidationError):
        carreras(m, {"x": "0"}, {"x": "1"})
    lt = _latch_nor()
    lt.redes["q"] = "0"                                       # Q = QN = 0 con S = R = 0
    with pytest.raises(ValidationError):
        carreras(lt, {"s": "0", "r": "0"}, {"s": "1", "r": "0"})
    lt.redes["q"] = "U"
    with pytest.raises(ValidationError):
        carreras(lt, {"s": "0", "r": "0"}, {"s": "1", "r": "0"})
    # Tope de estados: muchas puertas independientes excitadas a la vez.
    g = Circuito()
    g.red("x", "0")
    for k in range(13):
        g.red(f"y{k}")
        g.puerta(Puerta(f"n{k}", "NOT", ("x",), f"y{k}"))
    with pytest.raises(DomainError):
        carreras(g, {"x": "0"}, {"x": "1"})
    assert MAX_ESTADOS >= 100_000


# --------------------------------------------------------- retardos de transporte

def _con_transporte(puertas_lista):
    import functools

    from academic_core.domain.digital.digital2 import motor as M
    return functools.partial(M.Puerta, modelo="transporte")


def _mux_or():
    """n0 = MUX2(i1, i0, i1), n1 = OR(i1, n0): con transporte n1 puede cambiar 3 veces; con
    retardos inerciales, como mucho 1 (contraejemplo encontrado al buscarlo)."""
    c = Circuito()
    for r in ("i0", "i1"):
        c.red(r, "0")
    c.red("n0")
    c.red("n1")
    c.puerta(Puerta("g0", "MUX2", ("i1", "i0", "i1"), "n0"))
    c.puerta(Puerta("g1", "OR", ("i1", "n0"), "n1"))
    return c


def test_transporte_supera_al_inercial_y_la_cota_lo_cubre(monkeypatch):
    import test_dl5_carreras as T

    from academic_core.domain.digital.digital2.carreras import cambios_transporte
    c = _mux_or()
    a, b = {"i0": "0", "i1": "1"}, {"i0": "1", "i1": "0"}
    assert carreras(c, a, b).veredictos["n1"].max_cambios == 1
    assert cambios_transporte(c, a, b)["n1"] == 3
    puertas = [(p.id, p.tipo, p.entradas, p.salida) for p in c.puertas.values()]
    monkeypatch.setattr(T, "Puerta", _con_transporte(None))
    tr = _simular(c, puertas, a, b, {"g0": (3, 3), "g1": (1, 1)}, {"i0": 0, "i1": 2})
    assert len(cambios_efectivos(tr, "n1")) == 3                # se alcanza: la cota es justa aquí
    monkeypatch.undo()
    tr2 = _simular(c, puertas, a, b, {"g0": (3, 3), "g1": (1, 1)}, {"i0": 0, "i1": 2})
    assert len(cambios_efectivos(tr2, "n1")) <= 1               # inercial: se filtra


@pytest.mark.parametrize("semilla", range(4))
def test_ninguna_simulacion_de_transporte_supera_la_cota(semilla, monkeypatch):
    import test_dl5_carreras as T

    from academic_core.domain.digital.digital2.carreras import cambios_transporte
    monkeypatch.setattr(T, "Puerta", _con_transporte(None))
    rng = random.Random(300 + semilla)
    for _ in range(20):
        n_in = rng.choice((2, 3))
        c, puertas = _aleatorio(rng, n_in, rng.choice((2, 3, 4, 5)))
        a, b = _transicion(rng, n_in)
        g, w = cambios_transporte(c, a, b), cambios_transporte(c, a, b, "puertas_y_cables")
        inercial = carreras(c, a, b)
        for r, v in inercial.veredictos.items():
            assert g[r] >= v.max_cambios and w[r] >= g[r]       # transporte ⊇ inercial
        for _ in range(5):
            ret = {x[0]: (d := rng.randint(0, 6), d) for x in puertas}
            des = {e: rng.randint(0, 4) for e in a}
            cab = {(x[0], k): rng.randint(0, 5) for x in puertas for k in range(len(x[2]))}
            tr = _simular(c, puertas, a, b, ret, des)
            tr2 = _simular(c, puertas, a, b, ret, des, cab)
            for r in g:
                if r.startswith("n"):
                    assert len(cambios_efectivos(tr, r)) <= g[r]
                    assert len(cambios_efectivos(tr2, r)) <= w[r]


def test_cota_de_transporte_errores():
    from academic_core.domain.digital.digital2.carreras import cambios_transporte
    with pytest.raises(ValidationError):
        cambios_transporte(_latch_nor(), {"s": "0", "r": "0"}, {"s": "1", "r": "0"})
    with pytest.raises(ValidationError):
        cambios_transporte(_mux_or(), {"i0": "0", "i1": "1"}, {"i0": "1", "i1": "0"}, "otro")


def test_cota_de_transporte_distingue_cables_ideales():
    """XOR(x, x) = 0: con cables ideales los dos pines cambian a la vez (0 cambios); con
    retardo en cada pin pueden llegar separados y la salida da un impulso (2 cambios)."""
    from academic_core.domain.digital.digital2.carreras import cambios_transporte
    c = Circuito()
    c.red("x", "0")
    c.red("y")
    c.puerta(Puerta("g", "XOR", ("x", "x"), "y"))
    assert cambios_transporte(c, {"x": "0"}, {"x": "1"})["y"] == 0
    assert cambios_transporte(c, {"x": "0"}, {"x": "1"}, "puertas_y_cables")["y"] == 2
