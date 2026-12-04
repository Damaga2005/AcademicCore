# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04: entradas y salidas externas con restricción en ``seq.sta``.

``sta.entrada_ext`` (cambia entre mínimo y máximo tras un flanco, como ``set_input_delay``) y
``sta.salida_ext`` (exige el dato ``máximo`` antes del flanco y estable hasta ``mínimo`` antes
de él, como ``set_output_delay``).

Oráculos:

- **diferencial** contra ``seq.temporizacion`` (otro módulo, un solo reloj), que da los
  requisitos de las entradas (setup y hold respecto al flanco) y el tpd/tcd de las salidas y
  de los caminos entrada → salida, sin saber nada de restricciones externas. Con un reloj y
  biestables de subida, las holguras de ``sta`` tienen que ser las de esos requisitos
  trasladadas a mano: setup de entrada = T − máx_ent − setup_entrada, hold de entrada =
  mín_ent − hold_entrada, setup de salida = T − máx_sal − tpd_salida, hold de salida =
  tcd_salida + mín_sal, y en un camino entrada → salida T − máx_ent − tpd − máx_sal y
  mín_ent + tcd + mín_sal;
- **desenrollado** de varios periodos (el de ``test_dl8b_sta_periodos``) con entradas y
  salidas externas en relojes de periodos distintos, ventana a ventana;
- caso escrito a mano.
"""

from __future__ import annotations

import random
from fractions import Fraction as Fr

import pytest
from test_dl8b_sta_periodos import PERIODOS, _desenrollado

from academic_core.application import digital_seq as SV
from academic_core.domain.digital.seq import sta as S
from academic_core.domain.digital.seq import temporizacion as T
from academic_core.errors import ValidationError


def _red_un_reloj(rng):
    T0 = 30
    ns, nc = rng.randint(1, 3), rng.randint(0, 4)
    ne, no = rng.randint(1, 2), rng.randint(1, 2)
    regs = []
    for i in range(ns):
        tcd = rng.randint(0, 3)
        regs.append((f"R{i}", tcd, tcd + rng.randint(0, 3), rng.randint(0, 3), rng.randint(0, 3)))
    ent = [f"E{i}" for i in range(ne)]
    sal = [f"O{i}" for i in range(no)]
    combs, cons = [], []
    fuentes = ent + [r[0] for r in regs]
    for i in range(nc):
        tcd = rng.randint(0, 3)
        combs.append((f"C{i}", tcd, tcd + rng.randint(0, 5)))
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [c[0] for c in combs]
    for n in [r[0] for r in regs] + sal:
        cons.append((rng.choice(todos), n))
    return T0, regs, combs, ent, sal, cons


def test_un_reloj_contra_temporizacion():
    rng = random.Random(2026)
    vistos = {"ent_reg": 0, "reg_sal": 0, "ent_sal": 0, "falla": 0}
    for _ in range(300):
        T0, regs, combs, ent, sal, cons = _red_un_reloj(rng)
        dmin = rng.randint(0, 4)
        dmax = dmin + rng.randint(0, 6)
        omin = rng.randint(-3, 3)
        omax = omin + rng.randint(0, 6)
        vieja = T.crear_red([T.registro(n, *map(str, v)) for n, *v in regs]
                            + [T.combinacional(n, str(a), str(b)) for n, a, b in combs],
                            ent, sal, cons)
        a = T.analizar(vieja)
        red = S.crear_red(
            [S.reloj("P", T0, 0, T0 // 2)],
            [S.ff(n, *v, "P") for n, *v in regs] + [S.comb(n, a_, b_) for n, a_, b_ in combs]
            + [S.entrada_ext(e, "P", dmin, dmax) for e in ent]
            + [S.salida_ext(o, "P", omax, omin) for o in sal],
            [], cons)
        b = S.analizar(red)
        assert b.converge
        tipo = {e.nombre: e.tipo for e in red.elementos.values()}
        su = {(p.origen, p.destino): p.holgura for p in b.setup}
        ho = {(p.origen, p.destino): p.holgura for p in b.hold}
        # entrada → registro: la peor de todas contra los requisitos agregados
        er = [k for k in su if tipo[k[0]] == "ent" and tipo[k[1]] == "ff"]
        if a.setup_entrada is not None:
            vistos["ent_reg"] += 1
            assert min(su[k] for k in er) == T0 - dmax - Fr(a.setup_entrada)
            assert min(ho[k] for k in er) == dmin - Fr(a.hold_entrada)
        else:
            assert not er
        # registro → salida, por salida
        for o in sal:
            rs = [k for k in su if k[1] == o and tipo[k[0]] == "ff"]
            if o in a.tpd_salida:
                vistos["reg_sal"] += 1
                assert min(su[k] for k in rs) == T0 - omax - Fr(a.tpd_salida[o])
                assert min(ho[k] for k in rs) == Fr(a.tcd_salida[o]) + omin
            else:
                assert not rs
        # entrada → salida (combinacional)
        es = {k for k in su if tipo[k[0]] == "ent" and tipo[k[1]] == "sal"}
        assert es == set(a.combinacional)
        for (e, o), (tcd, tpd) in a.combinacional.items():
            vistos["ent_sal"] += 1
            assert su[(e, o)] == T0 - dmax - Fr(tpd) - omax
            assert ho[(e, o)] == dmin + Fr(tcd) + omin
        # registro → registro: sin cambios respecto a la prueba de la novena vuelta
        assert sorted((p.origen, p.destino, T0 - p.holgura) for p in b.setup
                      if tipo[p.origen] == tipo[p.destino] == "ff") == sorted(
            (r.origen, r.destino, Fr(r.valor)) for r in a.setup)
        vistos["falla"] += not b.cumple
    assert vistos["ent_reg"] > 150 and vistos["reg_sal"] > 150 and vistos["ent_sal"] > 50
    assert vistos["falla"] > 30


def _red_periodos_io(rng):
    nr = rng.randint(2, 3)
    rel = []
    for i in range(nr):
        T_ = rng.choice(PERIODOS)
        s, b = rng.sample(range(T_), 2)
        rel.append(S.reloj(f"P{i}", T_, s, b))
    els, nombres, cons = [], [], []
    for i in range(rng.randint(1, 3)):
        tcd = rng.randint(0, 2)
        r = rng.choice(rel).nombre
        if rng.random() < 0.5:
            tcdq = rng.randint(0, 2)
            els.append(S.latch(f"S{i}", tcd, tcd + rng.randint(0, 2), tcdq,
                               tcdq + rng.randint(0, 2), rng.randint(0, 2), rng.randint(0, 2),
                               r, rng.choice(("alto", "bajo"))))
        else:
            els.append(S.ff(f"S{i}", tcd, tcd + rng.randint(0, 2), rng.randint(0, 2),
                            rng.randint(0, 2), r, rng.choice(("asc", "desc"))))
        nombres.append(f"S{i}")
    ent = [f"E{i}" for i in range(rng.randint(1, 2))]
    for e in ent:
        mn = rng.randint(0, 2)
        els.append(S.entrada_ext(e, rng.choice(rel).nombre, mn, mn + rng.randint(0, 3),
                                 rng.choice(("asc", "desc"))))
    fuentes = ent + nombres
    nc = rng.randint(0, 3)
    for i in range(nc):
        tcd = rng.randint(0, 2)
        els.append(S.comb(f"C{i}", tcd, tcd + rng.randint(0, 4)))
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [f"C{i}" for i in range(nc)]
    for n in nombres:
        cons.append((rng.choice(todos), n))
    for k in range(rng.randint(1, 2)):
        mn = rng.randint(-2, 2)
        els.append(S.salida_ext(f"O{k}", rng.choice(rel).nombre, mn + rng.randint(0, 3), mn,
                                rng.choice(("asc", "desc"))))
        cons.append((rng.choice(todos), f"O{k}"))
    return S.crear_red(rel, els, [], cons)


def test_periodos_distintos_con_externas_contra_desenrollado():
    """Ventana a ventana: la holgura de cada lanzamiento del hiperperiodo del medio en el
    recorrido desenrollado (lista explícita de ventanas; la del primer cierre posterior
    captura) es la que da ``setup_ventanas`` / ``hold_ventanas``."""
    rng = random.Random(404)
    comparadas = con_externas = 0
    for _ in range(200):
        red = _red_periodos_io(rng)
        inf = S.analizar(red)
        if not inf.converge:
            continue
        K = 6 * (len(red.elementos) + 2)
        Q, win, entra = _desenrollado(red, K)
        assert Q is not None
        mid = K // 2
        esperado_s, esperado_h = {}, {}
        for (j, m), lista in entra.items():
            e = red.elementos[j]
            c = win[j][m][1]
            c0 = c - red.relojes[e.reloj].periodo
            N = len(win[j]) // K
            for i, mi, L, S_ in lista:
                Ni = len(win[i]) // K
                if not mid * Ni <= mi < (mid + 1) * Ni:
                    continue
                ei = red.elementos[i]
                temprano = min(ei.tcd, ei.tcdq) if ei.tipo == "latch" else ei.tcd
                clave = (i, mi - mid * Ni, j, m % N)
                esperado_s[clave] = c - e.ts - (Q[(i, mi)] + L)
                esperado_h[clave] = win[i][mi][0] + temprano + S_ - (c0 + e.th)
        clave = lambda p: (p.origen, p.ventana_origen, p.destino, p.ventana_destino)
        assert {clave(p): p.holgura for p in inf.setup_ventanas} == esperado_s
        assert {clave(p): p.holgura for p in inf.hold_ventanas} == esperado_h
        comparadas += 1
        con_externas += any(red.elementos[k[0]].tipo == "ent" or red.elementos[k[2]].tipo == "sal"
                            for k in esperado_s)
    assert comparadas > 120 and con_externas > 100


def test_caso_a_mano():
    """Reloj de 10 (sube en 0). E cambia entre 1 y 3 tras el flanco, pasa por C (tcd 1,
    tpd 4) a R (ts 2, th 1); R (tcd 1, tpd 2) sale directo por O, que pide el dato 3 antes
    del flanco y estable hasta 1 después (mínimo −1).

    - E→R setup: 10 − 2 − (3 + 4) = 1; hold: 1 + 1 − (0 + 1) = 1.
    - R→O setup: 10 − 3 − 2 = 5; hold: 1 − (0 + 1) = 0 (justo).
    """
    red = S.crear_red([S.reloj("P", 10, 0, 5)],
                      [S.entrada_ext("E", "P", 1, 3), S.comb("C", 1, 4),
                       S.ff("R", 1, 2, 2, 1, "P"), S.salida_ext("O", "P", 3, -1)],
                      [], [("E", "C"), ("C", "R"), ("R", "O")])
    inf = S.analizar(red)
    su = {(p.origen, p.destino): p.holgura for p in inf.setup}
    ho = {(p.origen, p.destino): p.holgura for p in inf.hold}
    assert su == {("E", "R"): 1, ("R", "O"): 5}
    assert ho == {("E", "R"): 1, ("R", "O"): 0}
    assert inf.cumple
    # periodo mínimo: 9 (E→R: T − 2 − 7 ≥ 0); el hold de R→O no depende del periodo
    lo, hi = S.periodo_minimo(red, "1/16")
    assert S.mas_simple(lo, hi) == 9 and S.analizar(red, Fr(9, 10)).cumple
    assert not S.analizar(red, Fr(9, 10) - Fr(1, 1000)).cumple
    # con el mínimo de O a −2 el hold falla y ningún periodo lo arregla
    red2 = S.crear_red([S.reloj("P", 10, 0, 5)],
                       [S.ff("R", 1, 2, 2, 1, "P"), S.salida_ext("O", "P", 3, -2), S.comb("C", 1, 1)],
                       ["X"], [("X", "C"), ("C", "R"), ("R", "O")])
    assert S.analizar(red2).hold[-1].holgura == -1
    assert S.periodo_minimo(red2) is None


def test_errores_de_externas():
    with pytest.raises(ValidationError, match="mínimo mayor"):
        S.entrada_ext("E", "P", 3, 1)
    with pytest.raises(ValidationError, match="mínimo mayor"):
        S.salida_ext("O", "P", 1, 3)
    with pytest.raises(ValidationError, match="flanco"):
        S.entrada_ext("E", "P", 0, 1, "medio")
    with pytest.raises(ValidationError, match="negativo"):
        S.entrada_ext("E", "P", -1, 1)
    rel = [S.reloj("P", 10, 0, 5)]
    with pytest.raises(ValidationError, match="salida externa"):
        S.crear_red(rel, [S.entrada_ext("E", "P", 0, 1), S.salida_ext("O", "P", 1),
                          S.ff("R", 0, 1, 1, 0, "P")], [], [("E", "O"), ("O", "R")])
    with pytest.raises(ValidationError, match="entrada externa"):
        S.crear_red(rel, [S.entrada_ext("E", "P", 0, 1), S.ff("R", 0, 1, 1, 0, "P")], [],
                    [("R", "E"), ("E", "R")])
    with pytest.raises(ValidationError, match="ninguna entrada"):
        S.crear_red(rel, [S.salida_ext("O", "P", 1)], [], [])
    with pytest.raises(ValidationError, match="reloj desconocido"):
        S.crear_red(rel, [S.entrada_ext("E", "Q", 0, 1), S.salida_ext("O", "P", 1)], [],
                    [("E", "O")])


def test_servicio_con_externas_y_por_ventana():
    texto = """reloj P periodo=10 subida=0 bajada=5
entrada E reloj=P min=1 max=3
comb C tcd=1 tpd=4
ff R tcd=1 tpd=2 ts=2 th=1 reloj=P
salida O reloj=P max=3 min=-1
E -> C
C -> R
R -> O"""
    red = SV.red_sta_de_texto(texto)
    assert red.elementos["E"].tipo == "ent" and red.elementos["O"].tipo == "sal"
    out = SV.temporizacion(texto)
    assert "E→R: holgura 1 ✔" in out and "R→O: holgura 0 ✔" in out
    assert "entrada externa" in out.lower() and "salida externa" in out.lower()
    # dos periodos: G (periodo 4) lanza en 0 y en 4 y F (periodo 8) captura los dos en 8;
    # con 5 de camino, la ventana 0 tiene holgura 3 y la 1, −1
    texto2 = """reloj A periodo=4 subida=0 bajada=2
reloj B periodo=8 subida=0 bajada=4
ff F tcd=0 tpd=0 ts=0 th=0 reloj=B
comb C tcd=0 tpd=5
ff G tcd=0 tpd=0 ts=0 th=0 reloj=A
G -> C
C -> F
F -> G"""
    inf = S.analizar(SV.red_sta_de_texto(texto2))
    gf = {p.ventana_origen: p.holgura for p in inf.setup_ventanas if p.origen == "G"}
    assert gf == {0: 3, 1: -1}
    assert "G→F: holgura -1 ✘ (peor ventana: lanza en 4, captura en 8); falla en 1 de 2 ventanas" \
        in SV.temporizacion(texto2)
    for linea, err in (("entrada E reloj=P min=1", "max"), ("salida O reloj=P", "max"),
                       ("entrada E reloj=P min=1 max=0", "mínimo mayor")):
        with pytest.raises(ValidationError, match=err):
            SV.red_sta_de_texto("reloj P periodo=10 subida=0 bajada=5\n" + linea)
