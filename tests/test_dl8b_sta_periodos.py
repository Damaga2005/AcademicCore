# SPDX-License-Identifier: MIT
"""DL-8b décima vuelta: relojes de **periodos distintos** en ``seq.sta`` (hiperperiodo).

Oráculos (independientes del cálculo por instancias de ``sta.analizar``):

- **desenrollado en tiempo absoluto** con cada reloj a su periodo: lista explícita de las
  ventanas de cada elemento en K hiperperiodos; para cada lanzamiento se busca *por
  recorrido* la ventana que lo captura (el primer cierre estrictamente posterior) y las
  salidas de los latches se relajan sobre ese grafo. En el hiperperiodo del medio las
  salidas tienen que coincidir con las del punto fijo, y la peor holgura de setup y de hold
  de cada par, calculada lanzamiento a lanzamiento, con la que da el análisis. Comparte con
  el código la regla de captura (es la definición del modelo), no el cálculo;
- **caso a mano**: reloj dividido por dos;
- monotonía de la viabilidad en la escala (supuesto de ``periodo_minimo``) con periodos
  distintos.
"""

from __future__ import annotations

import random
from fractions import Fraction as Fr

import pytest

from academic_core.domain.digital.seq import sta as S
from academic_core.errors import ValidationError

PERIODOS = (4, 6, 8, 10, 12)


def _red(rng, latches=True):
    nr = rng.randint(2, 3)
    rel = []
    for i in range(nr):
        T_ = rng.choice(PERIODOS)
        s, b = rng.sample(range(T_), 2)
        rel.append(S.reloj(f"P{i}", T_, s, b))
    ns, nc = rng.randint(2, 4), rng.randint(0, 3)
    els, nombres = [], []
    for i in range(ns):
        tcd = rng.randint(0, 2)
        tpd = tcd + rng.randint(0, 2)
        ts, th = rng.randint(0, 2), rng.randint(0, 2)
        r = rng.choice(rel).nombre
        if latches and rng.random() < 0.5:
            tcdq = rng.randint(0, 2)
            els.append(S.latch(f"S{i}", tcd, tpd, tcdq, tcdq + rng.randint(0, 2), ts, th, r,
                               rng.choice(("alto", "bajo"))))
        else:
            els.append(S.ff(f"S{i}", tcd, tpd, ts, th, r, rng.choice(("asc", "desc"))))
        nombres.append(f"S{i}")
    fuentes = ["E", *nombres]
    cons = []
    for i in range(nc):
        tcd = rng.randint(0, 3)
        els.append(S.comb(f"C{i}", tcd, tcd + rng.randint(0, 5)))
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [f"C{i}" for i in range(nc)]
    for n in nombres:
        cons.append((rng.choice(todos), n))
    return S.crear_red(rel, els, ["E"], cons)


def _ventanas(red, hiper):
    """Lista explícita (apertura, cierre) de cada elemento secuencial en ``hiper``
    hiperperiodos, con las fases tal como se dieron (sin pasar por ``sta.ventana``)."""
    out = {}
    for n, e in red.elementos.items():
        if e.tipo == "comb":
            continue
        r = red.relojes[e.reloj]
        T_ = r.periodo
        if e.tipo in ("ff", "ent", "sal"):
            flanco = r.subida if e.modo == "asc" else r.bajada
            o = c = flanco
        else:
            o, c = (r.subida, r.bajada) if e.modo == "alto" else (r.bajada, r.subida)
            if c <= o:
                c += T_
        out[n] = [(o + m * T_, c + m * T_) for m in range(int(hiper * red.hiper / T_))]
    return out


def _desenrollado(red, K):
    els = red.elementos
    win = _ventanas(red, K)
    cam = S.caminos(red)

    def captura(j, lanza):
        # recorrido: la primera ventana de j cuyo cierre es estrictamente posterior
        for m, (_o, c) in enumerate(win[j]):
            if c > lanza:
                return m
        return None

    entra = {(j, m): [] for j in win for m in range(len(win[j]))}
    for j in win:
        for i, (S_, L) in cam[j].items():
            for mi, (o, _c) in enumerate(win[i]):
                m = captura(j, o)
                if m is not None:
                    entra[(j, m)].append((i, mi, L, S_))
    Q = {(j, m): win[j][m][0] + els[j].tpd for j, m in entra}
    for _ in range(len(Q) + 2):
        cambio = False
        for (j, m), lista in entra.items():
            if els[j].tipo != "latch" or not lista:
                continue
            v = max(win[j][m][0] + els[j].tpd,
                    max(Q[(i, mi)] + L for i, mi, L, _s in lista) + els[j].tpdq)
            if v != Q[(j, m)]:
                Q[(j, m)] = v
                cambio = True
        if not cambio:
            return Q, win, entra
    return None, win, entra


def test_periodos_distintos_contra_desenrollado():
    rng = random.Random(1010)
    convergen = divergen = varias = prestan = varias_ventanas = mixtos = 0
    for _ in range(200):
        red = _red(rng)
        inf = S.analizar(red)
        H = red.hiper
        if not inf.converge:
            divergen += 1
            continue
        convergen += 1
        K = 6 * (len(red.elementos) + 2)
        Q, win, entra = _desenrollado(red, K)
        assert Q is not None
        mid = K // 2
        varias += len({r.periodo for r in red.relojes.values()}) > 1
        prestan += any(v > 0 for v in inf.prestamo.values())
        for (j, n), q in inf.salidas.items():
            N = len(win[j]) // K
            assert Q[(j, mid * N + n)] - mid * H == q
        # peor holgura de setup y hold de cada par sobre los lanzamientos del hiperperiodo
        # del medio
        peor_s: dict = {}
        peor_h: dict = {}
        por_ventana: dict = {}
        for (j, m), lista in entra.items():
            e = els_j = red.elementos[j]
            c = win[j][m][1]
            c0 = c - red.relojes[e.reloj].periodo        # el cierre anterior de j
            for i, mi, L, S_ in lista:
                Ni = len(win[i]) // K
                if not mid * Ni <= mi < (mid + 1) * Ni:
                    continue
                ei = red.elementos[i]
                hs = c - e.ts - (Q[(i, mi)] + L)
                temprano = min(ei.tcd, ei.tcdq) if ei.tipo == "latch" else ei.tcd
                hh = win[i][mi][0] + temprano + S_ - (c0 + els_j.th)
                peor_s[(i, j)] = min(peor_s.get((i, j), hs), hs)
                peor_h[(i, j)] = min(peor_h.get((i, j), hh), hh)
                N = len(win[j]) // K
                por_ventana[(i, mi - mid * Ni, j, m % N)] = (hs, hh)
        # préstamo de cada latch: el mayor de sus ventanas del hiperperiodo del medio
        for j, v in inf.prestamo.items():
            N = len(win[j]) // K
            pres = [max(Fr(0), max(Q[(i, mi)] + L for i, mi, L, _s in entra[(j, m)])
                        - win[j][m][0])
                    for m in range(mid * N, (mid + 1) * N) if entra[(j, m)]]
            assert v == max(pres, default=Fr(0))
            varias_ventanas += N > 1 and len(set(pres)) > 1
        assert {(p.origen, p.destino): p.holgura for p in inf.setup} == peor_s
        assert {(p.origen, p.destino): p.holgura for p in inf.hold} == peor_h
        # holgura de cada ventana (desde 2026-12-04): la misma lista, lanzamiento a lanzamiento
        clave = lambda p: (p.origen, p.ventana_origen, p.destino, p.ventana_destino)
        assert {clave(p): p.holgura for p in inf.setup_ventanas} == {
            k: v[0] for k, v in por_ventana.items()}
        assert {clave(p): p.holgura for p in inf.hold_ventanas} == {
            k: v[1] for k, v in por_ventana.items()}
        mixtos += any(min(v) < 0 for v in por_ventana.values()) and any(
            len({por_ventana[k][0] < 0 for k in por_ventana if k[0] == i and k[2] == j}) > 1
            for i, j in peor_s)
        for p in inf.setup + inf.hold:
            # la ventana señalada es real: el lanzamiento es una apertura de i
            assert any((p.lanzamiento - o) % H == 0 for o, _c in win[p.origen])
    assert convergen > 120 and divergen > 3 and varias > 100 and prestan > 10
    assert varias_ventanas > 5        # préstamo distinto según la ventana
    assert mixtos > 5                 # pares que cumplen el setup en unas ventanas y no en otras


def test_reloj_dividido_por_dos_a_mano():
    # A: periodo 10, sube en 0. B = A/2: periodo 20, sube en 0. F1 (A) → C (1..7) → F2 (B)
    # y F2 → F1 directo. tcd 1, tpd 2, ts 1, th 1.
    rel = [S.reloj("A", 10, 0, 5), S.reloj("B", 20, 0, 10)]
    els = [S.ff("F1", 1, 2, 1, 1, "A"), S.ff("F2", 1, 2, 1, 1, "B"), S.comb("C", 1, 7)]
    red = S.crear_red(rel, els, [], [("F1", "C"), ("C", "F2"), ("F2", "F1")])
    assert red.hiper == 20 and red.periodo == 10
    inf = S.analizar(red)
    s = {(p.origen, p.destino): p for p in inf.setup}
    h = {(p.origen, p.destino): p for p in inf.hold}
    # F1→F2: lanzamientos en 0 y 10, los dos los captura el flanco de B en 20. Peor: el de 10
    # (20 − 1 − (10 + 2 + 7) = 0). Hold: contra el flanco anterior de B (0); peor el de 0
    # (0 + 1 + 1 − (0 + 1) = 1).
    assert s[("F1", "F2")].holgura == 0 and s[("F1", "F2")].lanzamiento == 10
    assert s[("F1", "F2")].cierre == 20
    assert h[("F1", "F2")].holgura == 1 and h[("F1", "F2")].lanzamiento == 0
    # F2→F1: lanza en 0, lo captura el flanco de A en 10: 10 − 1 − 2 = 7; hold 1 + 0 − 1 = 0
    assert s[("F2", "F1")].holgura == 7 and h[("F2", "F1")].holgura == 0
    assert inf.cumple
    # periodo mínimo del reloj de referencia (A; B escala con él): F1→F2 pide 20s ≥ 10s + 10
    lo, hi = S.periodo_minimo(red, "1/64")
    assert lo < 10 <= hi and S.mas_simple(lo, hi) == 10
    assert not S.analizar(red, Fr(99, 100)).cumple and S.analizar(red, Fr(1)).cumple


def test_periodos_iguales_dan_una_sola_ventana():
    rel = [S.reloj("A", 10, 0, 5), S.reloj("B", 10, 3, 8)]
    red = S.crear_red(rel, [S.ff("F", 1, 2, 1, 1, "A"), S.ff("G", 1, 2, 1, 1, "B")], [],
                      [("F", "G"), ("G", "F")])
    assert red.hiper == 10 and S.instancias(red, "F") == 1 and S.instancias(red, "G") == 1


def test_mcm_racional():
    assert S._mcm([Fr(10), Fr(4)]) == 20
    assert S._mcm([Fr(1, 2), Fr(1, 3)]) == 1
    assert S._mcm([Fr(3, 4), Fr(1, 2)]) == Fr(3, 2)


def test_demasiadas_ventanas_se_rechazan():
    with pytest.raises(ValidationError, match="más de 64 periodos de P"):
        S.crear_red([S.reloj("P", 1, 0, "1/2"), S.reloj("Q", 65, 0, 5)], [], [], [])
    S.crear_red([S.reloj("P", 1, 0, "1/2"), S.reloj("Q", 64, 0, 5)], [], [], [])


def test_viabilidad_monotona_con_periodos_distintos():
    rng = random.Random(1011)
    vistos = 0
    for _ in range(120):
        red = _red(rng, latches=rng.random() < 0.5)
        pm = S.periodo_minimo(red, "1/16")
        if pm is None:
            continue
        lo, hi = pm
        vistos += 1
        T0 = red.periodo
        assert S.analizar(red, hi / T0).cumple
        if lo > 0:
            assert not S.analizar(red, lo / T0).cumple
        for f in (Fr(5, 4), Fr(3, 2), Fr(2), Fr(3)):
            assert S.analizar(red, hi / T0 * f).cumple
    assert vistos > 30


# -- lienzo con dos relojes de periodos T y 2T, contra el motor de eventos -------------------

_OPS = {"AND": lambda v: int(all(v)), "OR": lambda v: int(any(v)),
        "NAND": lambda v: 1 - int(all(v)), "NOR": lambda v: 1 - int(any(v)),
        "XOR": lambda v: sum(v) % 2, "NOT": lambda v: 1 - v[0]}


def _lienzo_dos_relojes(rng, T_, ciclos):
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    ca, cb = d.add_input(0, 0), d.add_input(0, 40)
    # A: periodo T (cambia cada T/2); B: periodo 2T (cambia cada T); los dos suben en 2T
    d.set_stimulus(ca, mode="toggle", first="HIGH", start=str(2 * T_), period=str(Fr(T_, 2)),
                   count=2 * ciclos)
    d.set_stimulus(cb, mode="toggle", first="HIGH", start=str(2 * T_), period=str(T_),
                   count=ciclos)
    ffs = []
    for i in range(rng.randint(2, 4)):
        f = d.add_gate("DFF", 100, 60 * i)
        d.set_flipflop(f, flanco=rng.choice(("asc", "desc")), inicial=rng.randint(0, 1))
        d.set_delay(f, rng.randint(1, 3))
        d.connect(ca if i == 0 else cb if i == 1 else rng.choice((ca, cb)), f, 1)
        ffs.append(f)
    puertas = []
    for i in range(rng.randint(1, 4)):
        tipo = rng.choice(list(_OPS))
        g = d.add_gate(tipo, 200, 60 * i)
        a = rng.randint(1, 4)
        d.set_delay(g, a, a + rng.randint(0, 2))
        for p in range(d.elements[g]["n"]):
            d.connect(rng.choice(ffs + puertas), g, p)
        puertas.append(g)
    for f in ffs:
        d.connect(rng.choice([x for x in ffs + puertas if x != f]), f, 0)
    return d, ca, cb, ffs


def _ideal_dos(d, ca, cb, ffs, T_, ciclos):
    """Captura instantánea en cada flanco de cada reloj (los simultáneos, a la vez)."""
    els, wires = d.datos_planos()
    src = {(dd, p): s for s, dd, p in wires}
    q = {f: els[f]["inicial"] for f in ffs}
    sucesos: dict = {}
    for i in range(2 * ciclos):
        sucesos.setdefault(2 * T_ + i * Fr(T_, 2), []).append((ca, "asc" if i % 2 == 0 else "desc"))
    for i in range(ciclos):
        sucesos.setdefault(2 * T_ + i * T_, []).append((cb, "asc" if i % 2 == 0 else "desc"))

    def valor(n, cache):
        if n in q:
            return q[n]
        if n not in cache:
            e = els[n]
            cache[n] = _OPS[e["type"]]([valor(src[(n, p)], cache) for p in range(e["n"])])
        return cache[n]

    hist = {f: [] for f in ffs}
    for t in sorted(sucesos):
        activos = set(sucesos[t])
        cache: dict = {}
        nuevos = {f: valor(src[(f, 0)], cache) for f in ffs
                  if (src[(f, 1)], els[f]["flanco"]) in activos}
        q.update(nuevos)
        for f, v in nuevos.items():
            hist[f].append((t, v))
    return hist


def test_lienzo_con_dos_periodos_contra_el_motor_de_eventos():
    from decimal import Decimal

    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    rng = random.Random(1012)
    seguros = con_fallo_visible = 0
    for _ in range(200):
        T_ = rng.choice((8, 10, 12, 16))
        ciclos = 8
        d, ca, cb, ffs = _lienzo_dos_relojes(rng, T_, ciclos)
        origen = d.plano().origen
        nb = origen.get(cb, cb)
        red = Q.red_sta_de_esquema(d, str(T_), "0", "0", f"{nb}=0/{T_}@{2 * T_}")
        assert red.hiper == 2 * T_ and red.periodo == T_
        inf = S.analizar(red)
        estricto = inf.converge and all(p.holgura > 0 for p in inf.setup + inf.hold)
        els, wires = d.datos_planos()
        c, _ = desde_plano(els, wires)
        tr = Simulador(c).ejecutar(2 * T_ + (ciclos + 1) * T_)
        ideal = _ideal_dos(d, ca, cb, ffs, T_, ciclos)
        lee = Fr(T_, 2) - Fr(1, 100)          # antes de cualquier flanco siguiente
        coincide = all(tr.valor_en(f, Decimal((t + lee).numerator) / (t + lee).denominator)
                       == str(v) for f in ffs for t, v in ideal[f])
        if estricto:
            seguros += 1
            assert coincide, (T_, els, [(p.origen, p.destino, p.holgura) for p in inf.setup])
        elif not coincide:
            con_fallo_visible += 1
    assert seguros > 40 and con_fallo_visible > 10


def test_lienzo_periodo_propio_en_fases_y_errores():
    from academic_core.application import digital_seq as Q
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    ca, cb = d.add_input(0, 0), d.add_input(0, 40)
    f, g = d.add_gate("DFF", 60, 0), d.add_gate("DFF", 60, 60)
    d.connect(ca, f, 1)
    d.connect(cb, g, 1)
    d.connect(f, g, 0)
    d.connect(g, f, 0)
    na, nb = (d.plano().origen.get(x, x) for x in (ca, cb))
    red = Q.red_sta_de_esquema(d, "10", "1", "0", f"{na}=0/5@30; {nb}=0/5")
    # la referencia es la que lleva el periodo general, aunque se declare después
    assert next(iter(red.relojes)) == nb and red.periodo == 10 and red.hiper == 30
    with pytest.raises(ValidationError, match="periodo de"):
        Q.red_sta_de_esquema(d, "10", "1", "0", f"{na}=0/5@x")
    with pytest.raises(ValidationError, match="más de 64"):
        Q.red_sta_de_esquema(d, "1", "0", "0", f"{na}=0/1@65")
