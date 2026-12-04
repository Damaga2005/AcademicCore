# SPDX-License-Identifier: MIT
"""DL-8b novena vuelta: temporización con varias fases de reloj y latches (``seq.sta``).

Oráculos:

- **diferencial** contra ``seq.temporizacion`` (un solo reloj, biestables de subida), que
  tiene sus propios casos oficiales (regla 11): mismas holguras de setup y hold y el periodo
  mínimo exacto igual al suyo;
- **desenrollado en tiempo absoluto**: las salidas de cada elemento en cada uno de K ciclos
  por relajación sobre el grafo (elemento, ciclo); a mitad del recorrido tienen que valer
  lo mismo que el punto fijo del periodo base desplazado k·T. Comparte la regla de qué
  ventana captura cada dato (la del primer cierre posterior), no el cálculo;
- **fórmulas cerradas** de dos fases sin solapamiento (Harris & Harris, §3.5): con préstamo,
  Tc ≥ 2·tpdq + tpd1 + tpd2; hold, tccq + tcd ≥ th − t_nonoverlap;
- monotonía de la viabilidad en T en redes aleatorias sin salidas externas (el caso general,
  no monótono, en ``test_dl8b_sta_periodo_exacto.py``).
"""

from __future__ import annotations

import random
from fractions import Fraction as Fr
from math import floor

import pytest

from academic_core.domain.digital.seq import sta as S
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.errors import ValidationError

# -- redes aleatorias -------------------------------------------------------------------------

def _red_aleatoria(rng, latches=True, fases=True, periodo=20):
    nr = rng.randint(1, 3) if fases else 1
    rel = []
    for i in range(nr):
        s, b = rng.sample(range(periodo), 2)
        rel.append(S.reloj(f"P{i}", periodo, s, b))
    ns, nc = rng.randint(1, 4), rng.randint(0, 4)
    els, nombres = [], []
    for i in range(ns):
        tcd = rng.randint(0, 3)
        tpd = tcd + rng.randint(0, 3)
        ts, th = rng.randint(0, 3), rng.randint(0, 3)
        r = rng.choice(rel).nombre
        if latches and rng.random() < 0.5:
            tcdq = rng.randint(0, 3)
            els.append(S.latch(f"S{i}", tcd, tpd, tcdq, tcdq + rng.randint(0, 3), ts, th, r,
                               rng.choice(("alto", "bajo"))))
        else:
            els.append(S.ff(f"S{i}", tcd, tpd, ts, th, r,
                            rng.choice(("asc", "desc")) if fases else "asc"))
        nombres.append(f"S{i}")
    fuentes = ["E", *nombres]
    cons = []
    for i in range(nc):
        tcd = rng.randint(0, 4)
        els.append(S.comb(f"C{i}", tcd, tcd + rng.randint(0, 6)))
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [f"C{i}" for i in range(nc)]
    for n in nombres:
        cons.append((rng.choice(todos), n))
    return S.crear_red(rel, els, ["E"], cons), (rel, els, cons)


# -- diferencial contra el análisis de un solo reloj -------------------------------------------

def test_un_reloj_coincide_con_temporizacion():
    rng = random.Random(9)
    vistos_hold_malo = vistos_periodo = 0
    for _ in range(300):
        red, (_rel, els, cons) = _red_aleatoria(rng, latches=False, fases=False)
        T0 = red.periodo
        comps = [T.registro(e.nombre, *map(str, (e.tcd, e.tpd, e.ts, e.th))) if e.tipo == "ff"
                 else T.combinacional(e.nombre, str(e.tcd), str(e.tpd)) for e in els]
        vieja = T.crear_red(comps, ["E"], [], cons)
        a, b = T.analizar(vieja), S.analizar(red)
        assert b.converge
        sv = sorted((r.origen, r.destino, Fr(r.valor)) for r in a.setup)
        sn = sorted((p.origen, p.destino, T0 - p.holgura) for p in b.setup)
        assert sv == sn
        hv = sorted((r.origen, r.destino, Fr(r.valor)) for r in a.hold)
        hn = sorted((p.origen, p.destino, p.holgura) for p in b.hold)
        assert hv == hn
        pm = S.periodo_minimo(red, "1/64")
        if not a.hold_ok:
            vistos_hold_malo += 1
            assert pm is None
        elif a.periodo_minimo is not None and a.periodo_minimo > 0:
            vistos_periodo += 1
            lo, hi = pm
            assert lo < Fr(a.periodo_minimo) == hi and hi - lo <= Fr(1, 64)
    assert vistos_hold_malo > 10 and vistos_periodo > 100


# -- oráculo desenrollado ---------------------------------------------------------------------

def _desenrollado(red, ciclos):
    """Q[(elemento, ciclo)] absolutas por relajación; None si no se estabiliza."""
    els = red.elementos
    Tp = red.periodo
    seq = [n for n, e in els.items() if e.tipo != "comb"]
    cam = S.caminos(red)
    ap = {n: S.ventana(red, n)[0] for n in seq}
    ci = {n: S.ventana(red, n)[1] for n in seq}
    Q = {(n, m): ap[n] + m * Tp + els[n].tpd for n in seq for m in range(ciclos)}
    for _ in range(len(Q) + 2):
        cambio = False
        for j in seq:
            if els[j].tipo != "latch":
                continue
            for m in range(ciclos):
                abre, cierra = ap[j] + m * Tp, ci[j] + m * Tp
                llegadas = []
                for i, (_s, L) in cam[j].items():
                    for mi in range(ciclos):
                        lanza = ap[i] + mi * Tp
                        # la ventana de j que captura: el primer cierre posterior al lanzamiento
                        if cierra > lanza >= cierra - Tp:
                            llegadas.append(Q[(i, mi)] + L)
                if llegadas:
                    v = max(abre + els[j].tpd, max(llegadas) + els[j].tpdq)
                    if v != Q[(j, m)]:
                        Q[(j, m)] = v
                        cambio = True
        if not cambio:
            return Q
    return None


def test_punto_fijo_contra_desenrollado_en_tiempo_absoluto():
    rng = random.Random(10)
    convergen = divergen = prestan = 0
    for _ in range(250):
        red, _ = _red_aleatoria(rng)
        inf = S.analizar(red)
        n = len(red.elementos) + 2
        K = 4 * n
        Q = _desenrollado(red, K)
        if not inf.converge:
            divergen += 1
            assert Q is None
            continue
        convergen += 1
        assert Q is not None
        m = K // 2
        for j, q in inf.salida.items():
            assert Q[(j, m)] - m * red.periodo == q
        prestan += any(v > 0 for v in inf.prestamo.values())
        # setup absoluto en el ciclo del medio
        for p in inf.setup:
            L = S.caminos(red)[p.destino][p.origen][1]
            cierre = S.ventana(red, p.destino)[1] + (m + p.k) * red.periodo
            assert cierre - red.elementos[p.destino].ts - (Q[(p.origen, m)] + L) == p.holgura
    assert convergen > 150 and divergen > 5 and prestan > 20


# -- fórmulas de dos fases (Harris & Harris §3.5) ---------------------------------------------

def _dos_fases(T_, no_solape, tpd1, tpd2, tcd1, tcd2, lat):
    tccq, tpcq, tcdq, tpdq, ts, th = lat
    medio = Fr(T_) / 2
    rel = [S.reloj("P1", T_, 0, medio - no_solape), S.reloj("P2", T_, medio, (T_ - no_solape) % T_)]
    els = [S.latch("L1", tccq, tpcq, tcdq, tpdq, ts, th, "P1"),
           S.latch("L2", tccq, tpcq, tcdq, tpdq, ts, th, "P2"),
           S.comb("C1", tcd1, tpd1), S.comb("C2", tcd2, tpd2)]
    return S.crear_red(rel, els, [], [("L1", "C1"), ("C1", "L2"), ("L2", "C2"), ("C2", "L1")])


def test_dos_fases_contra_las_formulas_cerradas():
    rng = random.Random(11)
    for _ in range(150):
        tpd1, tpd2 = rng.randint(4, 20), rng.randint(4, 20)
        tcd1, tcd2 = rng.randint(0, 3), rng.randint(0, 3)
        tccq, tcdq = rng.randint(0, 2), rng.randint(0, 2)
        tpcq, tpdq = tccq + rng.randint(0, 2), tcdq + rng.randint(1, 3)
        ts, th = rng.randint(0, 2), rng.randint(0, 4)
        lat = (tccq, tpcq, tcdq, tpdq, ts, th)
        no_solape = rng.randint(0, 2)
        lazo = 2 * tpdq + tpd1 + tpd2
        red = _dos_fases(200, no_solape, tpd1, tpd2, tcd1, tcd2, lat)   # periodo holgado
        inf = S.analizar(red)
        h = {(p.origen, p.destino): p.holgura for p in inf.hold}
        # hold: tccq + tcd ≥ th − t_nonoverlap (con mín(tccq, tcdq): el latch transparente)
        assert h[("L1", "L2")] == min(tccq, tcdq) + tcd1 - (th - no_solape)
        assert h[("L2", "L1")] == min(tccq, tcdq) + tcd2 - (th - no_solape)
        # setup: por debajo del lazo no hay solución; el periodo mínimo nunca baja del lazo
        T_ = Fr(lazo) - Fr(1, 4)
        corto = _dos_fases(T_, Fr(no_solape) * T_ / 200, tpd1, tpd2, tcd1, tcd2, lat)
        assert not S.analizar(corto).converge
        if inf.cumple:
            lo, _hi = S.periodo_minimo(red, "1/128")
            assert lo >= lazo - Fr(1, 128)


def test_dos_fases_presta_tiempo_y_un_biestable_no():
    # Con préstamo el lazo cabe en 2·tpdq + tpd1 + tpd2 aunque C1 no quepa en su medio ciclo
    lat = (0, 1, 0, 1, 1, 0)
    red = _dos_fases(20, 0, 14, 2, 0, 0, lat)          # lazo 2 + 14 + 2 = 18 ≤ 20
    inf = S.analizar(red)
    assert inf.cumple and inf.prestamo["L2"] == 5 and inf.prestamo["L1"] == 0
    # el mismo camino entre dos biestables de flancos opuestos (medio ciclo) no cabe
    rel = [S.reloj("P", 20, 0, 10)]
    els = [S.ff("F1", 0, 1, 1, 0, "P", "asc"), S.ff("F2", 0, 1, 1, 0, "P", "desc"),
           S.comb("C1", 0, 14), S.comb("C2", 0, 2)]
    red_ff = S.crear_red(rel, els, [], [("F1", "C1"), ("C1", "F2"), ("F2", "C2"), ("C2", "F1")])
    setups = {(p.origen, p.destino): p.holgura for p in S.analizar(red_ff).setup}
    assert setups[("F1", "F2")] == 10 - (1 + 14 + 1)       # medio ciclo: −6
    assert setups[("F2", "F1")] == 10 - (1 + 2 + 1)


def test_biestable_de_bajada_tiene_medio_ciclo():
    for duty in (5, 10, 15):
        rel = [S.reloj("CLK", 20, 0, duty)]
        els = [S.ff("A", 1, 2, 3, 1, "CLK", "asc"), S.ff("B", 1, 2, 3, 1, "CLK", "desc"),
               S.comb("X", 1, 4)]
        red = S.crear_red(rel, els, [], [("A", "X"), ("X", "B"), ("B", "A")])
        s = {(p.origen, p.destino): p.holgura for p in S.analizar(red).setup}
        h = {(p.origen, p.destino): p.holgura for p in S.analizar(red).hold}
        assert s[("A", "B")] == duty - (2 + 4 + 3)
        assert s[("B", "A")] == (20 - duty) - (2 + 3)
        # hold contra el flanco anterior del otro reloj
        assert h[("A", "B")] == (20 - duty) + 1 + 1 - 1
        assert h[("B", "A")] == duty + 1 - 1


# -- supuesto de monotonía del periodo mínimo ------------------------------------------------

def test_viabilidad_monotona_en_el_periodo():
    rng = random.Random(12)
    probados = 0
    for _ in range(150):
        red, _ = _red_aleatoria(rng)
        pm = S.periodo_minimo(red, "1/16")
        if pm is None:
            # ni muy grande cumple: tampoco cualquier otro de una rejilla
            assert not any(S.analizar(red, Fr(t, 20)).cumple for t in range(1, 400, 7))
            continue
        lo, hi = pm
        probados += 1
        for t in range(1, 400):
            x = Fr(t, 4)
            if x >= hi:
                assert S.analizar(red, x / red.periodo).cumple
            if x <= lo:
                assert not S.analizar(red, x / red.periodo).cumple
    assert probados > 60


# -- bordes y errores ------------------------------------------------------------------------

def test_mas_simple_contra_fuerza_bruta():
    rng = random.Random(13)
    for _ in range(2000):
        a = Fr(rng.randint(0, 200), rng.randint(1, 30))
        b = a + Fr(rng.randint(1, 50), rng.randint(1, 400))
        q = 1
        while floor(a * q) + 1 > b * q:
            q += 1
        assert S.mas_simple(a, b) == Fr(floor(a * q) + 1, q)
    assert S.mas_simple(Fr(0), Fr(1, 3)) == Fr(1, 3)
    assert S.mas_simple(Fr(2), Fr(3)) == 3
    with pytest.raises(ValidationError):
        S.mas_simple(Fr(1), Fr(1))


def test_texto_de_tiempos():
    assert S.texto(Fr(3)) == "3" and S.texto(Fr(5, 2)) == "2.5" and S.texto(Fr(1, 3)) == "1/3"
    assert S.texto(Fr(-7, 4)) == "-1.75"


@pytest.mark.parametrize(("fn", "trozo"), [
    (lambda: S.reloj("P", 0, 0, 1), "positivo"),
    (lambda: S.reloj("P", 10, 3, 3), "distintas"),
    (lambda: S.reloj("P", 10, 0, 10), "dentro"),
    (lambda: S.reloj("P", 10.0, 0, 5), "número exacto"),
    (lambda: S.reloj("P", "x", 0, 5), "no es un número"),
    (lambda: S.ff("F", 1, 2, 1, 1, "P", "medio"), "flanco"),
    (lambda: S.ff("F", 3, 2, 1, 1, "P"), "tcd > tpd"),
    (lambda: S.latch("L", 1, 2, 3, 2, 1, 1, "P"), "un tcd mayor"),
    (lambda: S.latch("L", 1, 2, 1, 2, 1, 1, "P", "medio"), "alto o bajo"),
    (lambda: S.comb("C", 1, 0), "tcd > tpd"),
    (lambda: S.ff("F", 1, 2, -1, 1, "P"), "negativo"),
    (lambda: S.crear_red([], [], [], []), "al menos un reloj"),
    (lambda: S.crear_red([S.reloj("P", 1, 0, "1/2"), S.reloj("Q", 65, 0, 5)], [], [], []),
     "más de 64 periodos de P"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)] * 2, [], [], []), "reloj repetido"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.ff("F", 1, 2, 1, 1, "Q")], [], []),
     "reloj desconocido"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.ff("F", 1, 2, 1, 1, "P")], [],
                         [("X", "F")]), "origen desconocido"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.ff("F", 1, 2, 1, 1, "P")], ["E"],
                         [("E", "Y")]), "destino desconocido"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.ff("F", 1, 2, 1, 1, "P")], [], []),
     "ninguna entrada"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.comb("A", 1, 2), S.comb("B", 1, 2)], ["E"],
                         [("E", "A"), ("A", "B"), ("B", "A")]), "bucle combinacional"),
    (lambda: S.crear_red([S.reloj("P", 10, 0, 5)], [S.ff("P", 1, 2, 1, 1, "P")], [], []),
     "nombres repetidos"),
    (lambda: S.periodo_minimo(_dos_fases(20, 0, 4, 4, 0, 0, (0, 1, 0, 1, 1, 0)), "0"),
     "positiva"),
])
def test_errores(fn, trozo):
    with pytest.raises(ValidationError, match=trozo):
        fn()


def test_latch_sin_dato_secuencial_y_hold_imposible():
    # latch alimentado solo desde una entrada: sin llegada ni préstamo, nada que comprobar
    red = S.crear_red([S.reloj("P", 10, 0, 5)], [S.latch("L", 1, 2, 1, 2, 1, 1, "P")], ["E"],
                      [("E", "L")])
    inf = S.analizar(red)
    assert inf.cumple and inf.llegada["L"] is None and inf.prestamo["L"] == 0
    assert S.periodo_minimo(red) is not None
    # un hold que falla con cualquier periodo: sin periodo mínimo
    red = S.crear_red([S.reloj("P", 10, 0, 5)],
                      [S.ff("A", 0, 1, 1, 5, "P"), S.ff("B", 0, 1, 1, 5, "P")], ["E"],
                      [("E", "A"), ("A", "B")])
    assert S.periodo_minimo(red) is None and "fallan: A→B" in S.analizar(red).motivo


# -- red desde el lienzo contra el motor de eventos (DL-5) -----------------------------------

_OPS = {"AND": lambda v: int(all(v)), "OR": lambda v: int(any(v)), "XOR": lambda v: sum(v) % 2,
        "NAND": lambda v: 1 - int(all(v)), "NOR": lambda v: 1 - int(any(v)),
        "XNOR": lambda v: 1 - sum(v) % 2, "NOT": lambda v: 1 - v[0]}


def _lienzo_aleatorio(rng, T_, ciclos):
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    d.set_stimulus(clk, mode="toggle", first="HIGH", start=str(2 * T_), period=str(Fr(T_, 2)),
                   count=2 * ciclos)
    ffs = []
    for i in range(rng.randint(1, 3)):
        f = d.add_gate("DFF", 100, 60 * i)
        d.set_flipflop(f, flanco=rng.choice(("asc", "desc")), inicial=rng.randint(0, 1))
        d.set_delay(f, rng.randint(1, 3))
        d.connect(clk, f, 1)
        ffs.append(f)
    puertas = []
    for i in range(rng.randint(1, 4)):
        tipo = rng.choice(list(_OPS))
        g = d.add_gate(tipo, 200, 60 * i)
        a = rng.randint(1, 4)
        d.set_delay(g, a, a + rng.randint(-1, 2) if a > 1 else a + rng.randint(0, 2))
        for p in range(d.elements[g]["n"]):
            d.connect(rng.choice(ffs + puertas), g, p)      # puertas anteriores: sin bucles
        puertas.append(g)
    for f in ffs:
        d.connect(rng.choice([x for x in ffs + puertas if x != f] or puertas), f, 0)
    return d, clk, ffs, puertas


def _ideal(d, clk, ffs, puertas, T_, ciclos):
    """Q de cada biestable tras cada uno de sus flancos activos, con captura instantánea."""
    els, wires = d.datos_planos()
    src = {(dd, p): s for s, dd, p in wires}
    q = {f: els[f]["inicial"] for f in ffs}

    def valor(n, cache):
        if n in q:
            return q[n]
        if n not in cache:
            e = els[n]
            cache[n] = _OPS[e["type"]]([valor(src[(n, p)], cache) for p in range(e["n"])])
        return cache[n]

    hist = {f: [] for f in ffs}
    for i in range(2 * ciclos):
        t = 2 * T_ + i * Fr(T_, 2)
        flanco = "asc" if i % 2 == 0 else "desc"
        cache: dict = {}
        nuevos = {f: valor(src[(f, 0)], cache) for f in ffs if els[f]["flanco"] == flanco}
        q.update(nuevos)
        for f, v in nuevos.items():
            hist[f].append((t, v))
    return hist


def _dec(x):
    from decimal import Decimal
    return Decimal(x.numerator) / Decimal(x.denominator)


def test_red_del_lienzo_contra_el_motor_de_eventos():
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    rng = random.Random(14)
    seguros = con_fallo_visible = 0
    for _ in range(200):
        T_ = rng.choice((8, 10, 12, 16, 20, 30))
        ciclos = 6
        d, clk, ffs, puertas = _lienzo_aleatorio(rng, T_, ciclos)
        red = Q.red_sta_de_esquema(d, str(T_), "0", "0")
        inf = S.analizar(red)
        estricto = inf.converge and all(p.holgura > 0 for p in inf.setup + inf.hold)
        els, wires = d.datos_planos()
        c, _ = desde_plano(els, wires)
        tr = Simulador(c).ejecutar(2 * T_ + (ciclos + 1) * T_)
        ideal = _ideal(d, clk, ffs, puertas, T_, ciclos)
        coincide = all(tr.valor_en(f, _dec(t + T_ - Fr(1, 100))) == str(v)
                       for f in ffs for t, v in ideal[f])
        if estricto:
            seguros += 1
            assert coincide, (T_, els, [(p.origen, p.destino, p.holgura) for p in inf.setup])
        elif not coincide:
            con_fallo_visible += 1
    assert seguros > 60 and con_fallo_visible > 10


def test_red_del_lienzo_fases_y_errores():
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    a = d.add_input(0, 0)
    d.add_input(0, 40)                   # una entrada de dato que no se usa
    f = d.add_gate("DFF", 60, 0)
    g = d.add_gate("NOT", 120, 0)
    d.connect(g, f, 0)
    d.connect(f, g, 0)
    d.connect(a, f, 1)
    nom = d.plano().origen.get(a, a)
    red = Q.red_sta_de_esquema(d, "10", "1", "0", f"{nom}=2/7", "2")
    assert red.relojes[nom].subida == 2 and red.relojes[nom].bajada == 7
    assert red.elementos[g].tpd == 2 and red.elementos[f].ts == 1
    t = Q.temporizacion_lienzo(d, "10", "1", "0")
    # tpd del biestable 1 + NOT 1 + ts 1: holgura 10 − 3 = 7; periodo mínimo 3
    assert "Red leída del lienzo" in t and "dff1→dff1: holgura 7" in t and "(fases como fracciones del periodo, exacto): 3" in t
    with pytest.raises(ValidationError, match="NOMBRE=subida/bajada"):
        Q.red_sta_de_esquema(d, "10", "1", "0", "malo")
    with pytest.raises(ValidationError, match="no es una entrada de reloj"):
        Q.red_sta_de_esquema(d, "10", "1", "0", "XX=1/2")
    d.set_delay(g, 1, 3)
    assert Q.red_sta_de_esquema(d, "10", "1", "0").elementos[g].tcd == 1
    # reloj que pasa por una puerta: no se analiza
    d2 = DigitalDesign()
    a2 = d2.add_input(0, 0)
    n2 = d2.add_gate("NOT", 40, 0)
    f2 = d2.add_gate("DFF", 80, 0)
    d2.connect(a2, n2, 0)
    d2.connect(n2, f2, 1)
    n3 = d2.add_gate("NOT", 120, 0)
    d2.connect(f2, n3, 0)
    d2.connect(n3, f2, 0)
    with pytest.raises(ValidationError, match="no sale directamente de una entrada"):
        Q.red_sta_de_esquema(d2, "10", "1", "0")
    # el reloj usado también como dato
    d3 = DigitalDesign()
    a3 = d3.add_input(0, 0)
    f3 = d3.add_gate("DFF", 80, 0)
    d3.connect(a3, f3, 1)
    d3.connect(a3, f3, 0)
    with pytest.raises(ValidationError, match="también se usa como dato"):
        Q.red_sta_de_esquema(d3, "10", "1", "0")
    # sin biestables; asíncronas al aire
    d4 = DigitalDesign()
    d4.add_input(0, 0)
    with pytest.raises(ValidationError, match="no tiene biestables"):
        Q.red_sta_de_esquema(d4, "10", "1", "0")
    d.set_flipflop(f, asincronas=True)
    with pytest.raises(ValidationError, match="no está atada a una constante"):
        Q.red_sta_de_esquema(d, "10", "1", "0")
    c1 = d.add_const(1, 0, 80)
    d.connect(c1, f, 2)
    d.connect(c1, f, 3)
    assert Q.red_sta_de_esquema(d, "10", "1", "0").elementos[f].tipo == "ff"


def test_latch_transparente_con_el_reloj_bajo_a_mano():
    # P: sube en 2, baja en 7, T = 10. Latch «bajo»: abre en 7 y cierra en 12 (= 2 + T)
    rel = [S.reloj("P", 10, 2, 7)]
    els = [S.ff("A", 0, 1, 0, 0, "P", "asc"), S.latch("L", 0, 1, 0, 1, 1, 0, "P", "bajo"),
           S.comb("X", 0, 6)]
    red = S.crear_red(rel, els, ["E"], [("E", "A"), ("A", "X"), ("X", "L")])
    assert S.ventana(red, "L") == (7, 12) and S.ventana(red, "A") == (2, 2)
    inf = S.analizar(red)
    # A sale en 3, llega a L en 9: préstamo 9 − 7 = 2; setup 12 − 1 − 9 = 2; hold contra el
    # cierre anterior (2): 2 + 0 + 0 − 2 − 0 = 0
    assert inf.prestamo["L"] == 2
    assert [(p.k, p.holgura) for p in inf.setup] == [(0, 2)]
    assert [p.holgura for p in inf.hold] == [0]
    alto = S.crear_red(rel, [els[0], S.latch("L", 0, 1, 0, 1, 1, 0, "P", "alto"), els[2]],
                       ["E"], [("E", "A"), ("A", "X"), ("X", "L")])
    assert S.ventana(alto, "L") == (2, 7)
