# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04 (tercera ronda): lo que el análisis de tiempos garantiza **fuera del
modelo ideal**: desfase/incertidumbre de reloj y variación de los retardos dentro de su rango.

El argumento (comentario de la sección «periodo exacto» de ``seq/sta.py``): cada salida real
está entre la temprana y la tardía del modelo porque es función monótona de las llegadas y de
los retardos; con incertidumbre u, cada captura real se mueve como mucho u respecto al
lanzamiento. Estas pruebas son **muestras** que podrían refutarlo, no la demostración:

- **motor de eventos** (DL-5) con retardos de subida y de bajada **distintos**, sorteados
  dentro del rango que se declara al análisis, y con el reloj de cada elemento retrasado de 0
  a u (su propia entrada de reloj, desplazada): si el análisis con incertidumbre u da holguras > 0, la simulación captura
  como el modelo ideal. El motor da un retardo por tipo de flanco, no uno distinto en cada
  suceso: esa variación más fina no se ejercita aquí;
- la incertidumbre de ``sta`` contra ``temporizacion.con_desfase`` (código independiente, un
  reloj) y el periodo exacto con incertidumbre contra una rejilla de ``analizar``;
- ``con_desfase``, los requisitos por entrada y el MTBF por periodos contra fórmulas y
  recorridos escritos aquí.

La metaestabilidad queda fuera del análisis por definición (ver el docstring de ``sta``): el
motor de eventos da X cuando un dato cambia en el instante de la captura y aquí solo se mira
que, con holguras positivas, no ocurra.
"""

from __future__ import annotations

import random
from decimal import Decimal, localcontext
from fractions import Fraction as Fr

import pytest
from test_dl8b_latch_lienzo import _OPS, _ideal_cierres
from test_dl8b_sta import _red_aleatoria
from test_dl8b_sta_periodo_exacto import _comprobar_intervalo

from academic_core.domain.digital.seq import metaestabilidad as MT
from academic_core.domain.digital.seq import sta as S
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.errors import ValidationError


def _con_u(red, u):
    cons = [(o, d) for d, ps in red.preds.items() for o in ps]
    return S.crear_red(red.relojes.values(), red.elementos.values(), red.entradas, cons,
                       incertidumbre=u)


# -- incertidumbre en sta ----------------------------------------------------------------------

def test_incertidumbre_un_reloj_contra_con_desfase():
    rng = random.Random(4101)
    autolazos = 0
    for _ in range(300):
        red, (_rel, els, cons) = _red_aleatoria(rng, latches=False, fases=False)
        u = Fr(rng.randint(0, 8), 2)
        T0 = red.periodo
        comps = [T.registro(e.nombre, *map(str, (e.tcd, e.tpd, e.ts, e.th))) if e.tipo == "ff"
                 else T.combinacional(e.nombre, str(e.tcd), str(e.tpd)) for e in els]
        vieja = T.con_desfase(T.crear_red(comps, ["E"], [], cons), str(Decimal(u.numerator)
                                                                          / u.denominator))
        b = S.analizar(_con_u(red, u))
        assert sorted((r.origen, r.destino, Fr(r.valor)) for r in vieja.hold) == \
            sorted((p.origen, p.destino, p.holgura) for p in b.hold)
        assert sorted(Fr(r.valor) for r in [vieja.critico] if r) == \
            ([max(T0 - p.holgura for p in b.setup)] if b.setup else [])
        autolazos += any(p.origen == p.destino for p in b.setup)
    assert autolazos > 30


def test_incertidumbre_resta_u_salvo_en_el_mismo_elemento():
    rng = random.Random(4102)
    for _ in range(200):
        red = _red_aleatoria(rng)[0]
        u = Fr(rng.randint(1, 6), 3)
        a, b = S.analizar(red), S.analizar(_con_u(red, u))
        if not a.converge:
            assert not b.converge
            continue
        for pa, pb in zip(a.setup_ventanas + a.hold_ventanas, b.setup_ventanas + b.hold_ventanas,
                          strict=True):
            assert (pa.origen, pa.destino) == (pb.origen, pb.destino)
            assert pb.holgura == pa.holgura - (u if pa.origen != pa.destino else 0)
        assert a.prestamo == b.prestamo            # no cambia la propagación


def test_periodo_exacto_con_incertidumbre():
    rng = random.Random(4103)
    for _ in range(120):
        red = _red_aleatoria(rng)[0]
        p0 = S.periodo_exacto(red)
        u = Fr(rng.randint(1, 6), 2)
        ru = _con_u(red, u)
        pu = S.periodo_exacto(ru)
        _comprobar_intervalo(ru, pu)
        if not p0.vacio and not pu.vacio:
            assert pu.minimo >= p0.minimo          # más incertidumbre, nunca menos periodo
        if p0.vacio:
            assert pu.vacio


def test_incertidumbre_negativa_es_error():
    red = _red_aleatoria(random.Random(1))[0]
    with pytest.raises(ValidationError, match="incertidumbre"):
        _con_u(red, -1)


# -- motor de eventos: retardos variables y relojes desfasados -----------------------------------

def _q(x):
    x = Fr(x)
    return str(Decimal(x.numerator) / Decimal(x.denominator))       # cuartos: decimal exacto


def _lienzos(rng, T_, ciclos, u):
    """El mismo circuito dos veces: ``rango`` con el retardo de cada elemento como intervalo
    [lo, hi] (subida lo, bajada hi: lo que ve el análisis) y ``real`` con subida y bajada
    sorteadas dentro de ese intervalo y el reloj de cada elemento retrasado entre 0 y u (una
    entrada de reloj propia con la misma onda, desplazada)."""
    from academic_core.application.digital_design import DigitalDesign
    dr, dv = DigitalDesign(), DigitalDesign()

    def ambos(fn, *a, **k):
        x, y = getattr(dr, fn)(*a, **k), getattr(dv, fn)(*a, **k)
        assert x == y
        return x

    clk = ambos("add_input", 0, 0)
    for d in (dr, dv):
        d.set_stimulus(clk, mode="toggle", first="HIGH", start=str(2 * T_),
                       period=str(Fr(T_, 2)), count=2 * ciclos)

    def retardo(x, lo_min):
        lo = Fr(rng.randint(lo_min * 4, 8), 4)
        hi = lo + Fr(rng.randint(0, 6), 4)
        dr.set_delay(x, _q(lo), _q(hi))
        a, b = (lo + (hi - lo) * Fr(rng.randint(0, 4), 4) for _ in range(2))
        dv.set_delay(x, _q(a), _q(b))

    seq = []
    for i in range(rng.randint(2, 4)):
        tipo = "DLATCH" if rng.random() < 0.5 else "DFF"
        f = ambos("add_gate", tipo, 100, 60 * i)
        fl, ini = rng.choice(("asc", "desc")), rng.randint(0, 1)
        for d in (dr, dv):
            d.set_flipflop(f, flanco=fl, inicial=ini)
        retardo(f, 1)
        seq.append(f)
    puertas = []
    for i in range(rng.randint(1, 3)):
        g = ambos("add_gate", rng.choice(list(_OPS)), 200, 60 * i)
        retardo(g, 0)
        for p in range(dr.elements[g]["n"]):
            ambos("connect", rng.choice(seq + puertas), g, p)
        puertas.append(g)
    for f in seq:
        ambos("connect", rng.choice([x for x in seq + puertas if x != f]), f, 0)
    desfase = {}
    for i, f in enumerate(seq):
        dr.connect(clk, f, 1)
        delta = u * Fr(rng.randint(0, 4), 4)
        desfase[f] = delta
        if delta == 0:
            dv.connect(clk, f, 1)
        else:
            # su propio reloj: la misma onda, δ más tarde (un buffer en el reloj arrancaría
            # con la salida desconocida hasta que pase su retardo)
            r = dv.add_input(0, 300 + 40 * i)
            dv.set_stimulus(r, mode="toggle", first="HIGH", start=_q(2 * T_ + delta),
                            period=str(Fr(T_, 2)), count=2 * ciclos)
            dv.connect(r, f, 1)
    return dr, dv, seq, desfase


def test_variacion_de_retardos_y_desfase_contra_el_motor_de_eventos():
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    rng = random.Random(4104)
    seguros = con_variacion = con_desfase = sin_u_falla = 0
    for _ in range(250):
        T_ = rng.choice((10, 12, 16, 20, 30))
        ciclos = 8
        u = Fr(rng.randint(0, 6), 2)
        dr, dv, seq, desfase = _lienzos(rng, T_, ciclos, u)
        red = Q.red_sta_de_esquema(dr, str(T_), "0", "0")
        inf = S.analizar(_con_u(red, u))
        estricto = inf.converge and all(p.holgura > 0 for p in inf.setup + inf.hold)
        inf0 = S.analizar(red)
        estricto0 = inf0.converge and all(p.holgura > 0 for p in inf0.setup + inf0.hold)
        ideal = _ideal_cierres(dr, seq, T_, ciclos)
        if ideal is None or not (estricto or estricto0):
            continue
        els, wires = dv.datos_planos()
        c, _ = desde_plano(els, wires)
        tr = Simulador(c).ejecutar(2 * T_ + (ciclos + 1) * T_)

        def leer(f, t, tr=tr, T_=T_):
            x = t + Fr(T_, 2) - Fr(1, 100)
            return tr.valor_en(f, Decimal(x.numerator) / x.denominator)

        coincide = all(leer(f, t) == str(v) for f in seq for t, v in ideal[f] if t >= 3 * T_)
        if estricto:
            seguros += 1
            con_variacion += any(el.get("retardo", [0, 0])[0] != el.get("retardo", [0, 0])[1]
                                 for el in els.values())
            con_desfase += len(set(desfase.values())) > 1
            assert coincide, (T_, u, desfase, els)
        elif not coincide:
            sin_u_falla += 1          # sin la incertidumbre el análisis habría dado por bueno
    assert seguros > 50 and con_variacion > 40 and con_desfase > 25
    assert sin_u_falla >= 3, "el desfase casi no se nota: la prueba no discrimina"


# -- temporizacion: con_desfase y requisitos por entrada ----------------------------------------

def _red_un_reloj(rng):
    n = rng.randint(1, 4)
    comps = [T.registro(f"R{i}", rng.randint(0, 3), rng.randint(3, 6), rng.randint(0, 3),
                        rng.randint(0, 3)) for i in range(n)]
    ents = [f"I{i}" for i in range(rng.randint(1, 3))]
    fuentes = ents + [f"R{i}" for i in range(n)]
    cons, nc = [], rng.randint(0, 4)
    for i in range(nc):
        t = rng.randint(0, 3)
        comps.append(T.combinacional(f"C{i}", t, t + rng.randint(0, 4)))
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [f"C{i}" for i in range(nc)]
    for i in range(n):
        cons.append((rng.choice(todos), f"R{i}"))
    for x in ents:                          # cada entrada alimenta algo
        if not any(o == x for o, _ in cons):
            cons.append((x, f"R{rng.randrange(n)}"))
    return T.crear_red(comps, ents, [], cons), comps, cons


def _caminos(cons, comps, x, destino):
    """(retardo corto, largo) de todos los caminos x → destino por DFS (sin programación
    dinámica): el oráculo de los requisitos por entrada."""
    por = {c.nombre: c for c in comps}
    sal: dict = {}
    for o, d in cons:
        sal.setdefault(o, []).append(d)
    out = []

    def ir(n, s, l_):
        for d in sal.get(n, []):
            if d == destino:
                out.append((s, l_))
            elif por[d].tipo == "comb":
                ir(d, s + por[d].tcd, l_ + por[d].tpd)
    ir(x, 0, 0)
    return out


def test_requisitos_por_entrada_contra_recorrido_de_caminos():
    rng = random.Random(4105)
    for _ in range(300):
        red, comps, cons = _red_un_reloj(rng)
        inf = T.analizar(red)
        for x in red.entradas:
            su, ho = [], []
            for c in comps:
                if c.tipo != "reg":
                    continue
                for s, l_ in _caminos(cons, comps, x, c.nombre):
                    su.append(l_ + c.ts)
                    ho.append(c.th - s)
            if su:
                assert inf.setup_por_entrada[x] == max(su)
                assert inf.hold_por_entrada[x] == max(ho)
            else:
                assert x not in inf.setup_por_entrada
        if inf.setup_por_entrada:
            assert inf.setup_entrada == max(inf.setup_por_entrada.values())
            assert inf.hold_entrada == max(inf.hold_por_entrada.values())


def test_con_desfase_propiedades():
    rng = random.Random(4106)
    for _ in range(300):
        red = _red_un_reloj(rng)[0]
        a = T.analizar(red)
        cero = T.con_desfase(red, 0)
        assert cero.periodo_minimo == (max(r.valor for r in a.setup) if a.setup else None)
        assert cero.hold_ok == a.hold_ok
        sk = Decimal(rng.randint(1, 8)) / 2
        c = T.con_desfase(red, sk)
        for r0, r in zip(a.hold, c.hold, strict=True):
            assert r.valor == r0.valor - (0 if r0.origen == r0.destino else sk)
        distintos = [r for r in a.setup if r.origen != r.destino]
        if distintos and not any(r.origen == r.destino for r in a.setup):
            # sin autolazos coincide con el convenio de desfase_tolerable
            assert T.desfase_tolerable(red, c.periodo_minimo).setup == sk
    with pytest.raises(ValidationError, match="reloj 0"):
        T.con_desfase(T.crear_red([T.registro("R", 0, 1, 0, 0, reloj=1)], ["E"], [],
                                  [("E", "R"), ("R", "R")]), 1)


# -- MTBF por periodos -----------------------------------------------------------------------------

def test_mtbf_periodos_contra_la_formula_de_las_transparencias():
    rng = random.Random(4107)
    for _ in range(200):
        T_ = Decimal(rng.randint(1, 100)) * Decimal("1e-9")
        tau = Decimal(rng.randint(1, 30)) * Decimal("1e-10")
        t0 = Decimal(rng.randint(1, 50)) * Decimal("1e-10")
        alfa = Decimal(rng.randint(1, 1000)) * Decimal("1e-6")
        m = MT.mtbf_periodos(T_, tau, t0, alfa).mtbf_s
        with localcontext() as ctx:
            ctx.prec = 28
            esperado = (alfa * T_ / t0) * (T_ / tau).exp()     # (α·T/T0)·e^(T/τ)
        assert abs(m - esperado) <= esperado * Decimal("1e-20")


def test_periodo_para_mtbf_es_el_menor_multiplo():
    rng = random.Random(4108)
    for _ in range(80):
        tau = Decimal(rng.randint(5, 30)) * Decimal("1e-10")
        t0 = Decimal(rng.randint(1, 50)) * Decimal("1e-10")
        alfa = Decimal(rng.randint(1, 1000)) * Decimal("1e-6")
        obj = Decimal(rng.randint(1, 10**6))
        h = Decimal("1e-9")
        p = MT.periodo_para_mtbf(obj, tau, t0, alfa, h)
        assert MT.mtbf_periodos(p, tau, t0, alfa).mtbf_s >= obj
        if p > h:
            assert MT.mtbf_periodos(p - h, tau, t0, alfa).mtbf_s < obj
    assert MT.periodo_para_mtbf("1e30", "1e-9", "1e-9", "1", "1e-9", maximo_pasos=10) is None
    with pytest.raises(ValidationError, match="unidad"):
        MT.periodo_para_mtbf(1, 1, 1, 1, 1, unidad="horas")


# -- incertidumbre en el texto y en el lienzo ---------------------------------------------------

_TEXTO_DOS = """reloj P periodo=10 subida=0 bajada=5
ff A tcd=1 tpd=2 ts=1 th=0 reloj=P
ff B tcd=1 tpd=2 ts=1 th=0 reloj=P
A -> B
B -> A
B -> B"""


def test_incertidumbre_en_el_texto():
    from academic_core.application import digital_seq as Q
    sin = S.analizar(Q.red_sta_de_texto(_TEXTO_DOS))
    con = Q.red_sta_de_texto(_TEXTO_DOS + "\nincertidumbre 3/2")
    assert con.incertidumbre == Fr(3, 2)
    ref = S.analizar(_con_u(Q.red_sta_de_texto(_TEXTO_DOS), Fr(3, 2)))
    assert [(p.origen, p.destino, p.holgura) for p in S.analizar(con).setup] == \
        [(p.origen, p.destino, p.holgura) for p in ref.setup]
    # B → B no pierde nada; A → B y B → A pierden 3/2
    d0 = {(p.origen, p.destino): p.holgura for p in sin.hold}
    d1 = {(p.origen, p.destino): p.holgura for p in S.analizar(con).hold}
    assert d1 == {k: v - (0 if k[0] == k[1] else Fr(3, 2)) for k, v in d0.items()}
    out = Q.temporizacion(_TEXTO_DOS + "\nincertidumbre=0.5")
    assert "Incertidumbre de reloj u = 0.5" in out
    # periodo mínimo: 2 + 1 + 1/2 entre A y B (el autolazo B → B pide 3)
    assert "Periodo mínimo (fases como fracciones del periodo, exacto): 3.5" in out
    assert "Incertidumbre" not in Q.temporizacion(_TEXTO_DOS)
    for malo, trozo in (("incertidumbre", "incertidumbre VALOR"),
                        ("incertidumbre 1 2", "incertidumbre VALOR"),
                        ("incertidumbre 1\nincertidumbre 2", "dos veces"),
                        ("incertidumbre -1", "negativ"),
                        ("incertidumbre x", "no es un número")):
        with pytest.raises(ValidationError, match=trozo):
            Q.red_sta_de_texto(_TEXTO_DOS + "\n" + malo)


def test_incertidumbre_en_el_lienzo():
    from academic_core.application import digital_seq as Q
    rng = random.Random(4109)
    for _ in range(40):
        dr, _dv, _seq, _desf = _lienzos(rng, 16, 4, Fr(0))
        u = Fr(rng.randint(1, 6), 2)
        red = Q.red_sta_de_esquema(dr, "16", "0", "0", "", "1", "", _q(u))
        assert red.incertidumbre == u
        ref = _con_u(Q.red_sta_de_esquema(dr, "16", "0", "0"), u)
        a, b = S.analizar(red), S.analizar(ref)
        assert a.converge == b.converge
        if a.converge:
            assert [p.holgura for p in a.setup_ventanas + a.hold_ventanas] == \
                [p.holgura for p in b.setup_ventanas + b.hold_ventanas]
    with pytest.raises(ValidationError, match="incertidumbre"):
        Q.red_sta_de_esquema(dr, "16", "0", "0", "", "1", "", "-1")


# -- retardo distinto en cada suceso ------------------------------------------------------------

def _por_suceso(rng, rangos, fuera=Fr(0)):
    """``retardo_de`` del motor: cada cambio programado toma un retardo sorteado en el rango
    [lo, hi] de su elemento (en cuartos), independiente del de cualquier otro suceso. Con
    ``fuera`` > 0, el rango se estira hasta hi + fuera (para ver que la prueba distingue)."""
    def f(p, _nuevo, nominal):
        r = rangos.get(p.id.removeprefix("c_"))
        if r is None:
            return nominal
        lo, hi = r[0], r[1] + fuera
        x = lo + (hi - lo) * Fr(rng.randint(0, 8), 8)
        return Decimal(x.numerator) / Decimal(x.denominator)
    return f


def _simula_por_suceso(dv, T_, ciclos, retardo_de):
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    els, wires = dv.datos_planos()
    c, _ = desde_plano(els, wires)
    return Simulador(c, retardo_de=retardo_de).ejecutar(2 * T_ + (ciclos + 1) * T_)


def test_retardo_distinto_en_cada_suceso_contra_el_motor_de_eventos():
    """Cada suceso de cada puerta, latch o biestable con su propio retardo, sorteado dentro
    del rango que ve el análisis, y relojes desplazados hasta u: si el análisis con u da
    holguras > 0, la simulación captura como el modelo ideal (8 sorteos por circuito)."""
    from academic_core.application import digital_seq as Q
    rng = random.Random(4110)
    seguros = simulaciones = fuera_falla = 0
    for _ in range(150):
        T_ = rng.choice((10, 12, 16, 20, 30))
        ciclos = 8
        u = Fr(rng.randint(0, 4), 2)
        dr, dv, seq, desf = _lienzos(rng, T_, ciclos, u)
        rangos = {k: tuple(Fr(x) for x in e["retardo"]) for k, e in dr.elements.items()
                  if "retardo" in e}
        inf = S.analizar(_con_u(Q.red_sta_de_esquema(dr, str(T_), "0", "0"), u))
        if not (inf.converge and all(p.holgura > 0 for p in inf.setup + inf.hold)):
            continue
        ideal = _ideal_cierres(dr, seq, T_, ciclos)
        if ideal is None:
            continue
        seguros += 1

        def coincide(tr, T_=T_, ideal=ideal, seq=seq, desf=desf):
            def leer(f, t):
                # justo antes del flanco siguiente de **su** reloj (desfasado desf[f]): sin
                # sumar el desfase, un biestable con desfase u y retardo T/2 − u cambiaba
                # justo después de la lectura (caso límite que el análisis no excluye)
                x = t + Fr(T_, 2) + desf[f] - Fr(1, 100)
                return tr.valor_en(f, Decimal(x.numerator) / x.denominator)
            return all(leer(f, t) == str(v) for f in seq for t, v in ideal[f] if t >= 3 * T_)

        for _k in range(8):
            simulaciones += 1
            tr = _simula_por_suceso(dv, T_, ciclos, _por_suceso(rng, rangos))
            assert coincide(tr), (T_, u, rangos)
        # fuera del rango declarado (hasta T/2 más) a veces falla: la prueba distingue
        tr = _simula_por_suceso(dv, T_, ciclos, _por_suceso(rng, rangos, Fr(T_, 2)))
        fuera_falla += not coincide(tr)
    assert seguros > 40 and simulaciones > 320
    assert fuera_falla >= 5, "salirse del rango no se nota: la prueba no discrimina"


def test_retardo_de_invalido_es_error():
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    dr, _dv, _seq, _d = _lienzos(random.Random(3), 10, 2, Fr(0))
    els, wires = dr.datos_planos()
    c, _ = desde_plano(els, wires)
    for malo in (-1, Decimal(-1), 1.5, Decimal("NaN")):
        with pytest.raises(ValidationError, match="retardo_de"):
            Simulador(c, retardo_de=lambda p, n, d, malo=malo: malo).ejecutar(40)


def test_retardo_de_se_aplica_suceso_a_suceso():
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    c = Circuito()
    c.red("a", "0")
    c.red("y")
    c.estimulo(Estimulo("ea", "a", ((Decimal(10), "1"), (Decimal(20), "0"), (Decimal(30), "1"))))
    c.puerta(Puerta("n", "NOT", ("a",), "y", Decimal(2), Decimal(2)))
    base = Simulador(c).ejecutar(50)
    assert Simulador(c, retardo_de=None).ejecutar(50).digest == base.digest
    vistos = []
    seq = iter([Decimal(1), Decimal(5), Decimal(3), Decimal(4)])

    def f(p, nuevo, nominal):
        assert nominal == Decimal(2)
        d = next(seq)
        vistos.append((p.id, nuevo, d))
        return d

    tr = Simulador(c, retardo_de=f).ejecutar(50)
    # arranque (y = 1 tras 1), luego 10 → 0 a los 5, 20 → 1 a los 3, 30 → 0 a los 4
    assert [d for _p, _n, d in vistos] == [1, 5, 3, 4]
    assert tr.valor_en("y", Decimal(14)) == "1" and tr.valor_en("y", Decimal(15)) == "0"
    assert tr.valor_en("y", Decimal(22)) == "0" and tr.valor_en("y", Decimal(23)) == "1"
    assert tr.valor_en("y", Decimal(33)) == "1" and tr.valor_en("y", Decimal(34)) == "0"


def test_retardo_de_en_un_biestable():
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    c = Circuito()
    for r in ("d", "clk"):
        c.red(r, "0")
    c.red("q", "0")
    c.estimulo(Estimulo("ed", "d", ((Decimal(5), "1"), (Decimal(25), "0"))))
    c.estimulo(Estimulo("ec", "clk", ((Decimal(10), "1"), (Decimal(20), "0"),
                                      (Decimal(30), "1"))))
    c.puerta(Puerta("f", "DFF", ("d", "clk"), "q", Decimal(1), Decimal(1)))
    seq = iter([Decimal(4), Decimal(2)])
    tr = Simulador(c, retardo_de=lambda p, n, nom: next(seq)).ejecutar(40)
    # subida en 10 captura 1 (retardo 4: Q = 1 en 14); subida en 30 captura 0 (retardo 2)
    assert tr.valor_en("q", Decimal(13)) == "0" and tr.valor_en("q", Decimal(14)) == "1"
    assert tr.valor_en("q", Decimal(31)) == "1" and tr.valor_en("q", Decimal(32)) == "0"
