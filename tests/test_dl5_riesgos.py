# SPDX-License-Identifier: MIT
"""DL-5: riesgos estáticos (``boolean/hazards``), glitches por simulación (``digital2.analisis``)
y modelo de ventana tcd/tpd de 6.004 (puertas laxas y no laxas).

Oráculos:
- riesgos: fuerza bruta con ``evaluate`` término a término (sin los cubos del motor);
- arreglo: tabla de verdad igual y fuerza bruta sin riesgos;
- simulación: cada riesgo predicho produce un glitch con retardos elegidos para ello, y la
  cubierta arreglada no produce ninguno con retardos aleatorios (evidencia muestral, no prueba);
- ventana: caminos tcd más cortos y tpd más largos por programación dinámica aquí.
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from academic_core.domain.digital.boolean.expr import And, Const, Or, evaluate, to_text
from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.digital2.analisis import (
    cambios_efectivos,
    glitches,
    impulsos,
)
from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    Simulador,
)
from academic_core.errors import ValidationError

LETRAS = "ABCD"


def _sop_aleatoria(rnd, n):
    terminos = set()
    for _ in range(rnd.randrange(1, 5)):
        lits = []
        for v in LETRAS[:n]:
            r = rnd.random()
            if r < 0.35:
                lits.append(v)
            elif r < 0.7:
                lits.append(v + "'")
        if lits:
            terminos.add("".join(lits))
    return " + ".join(sorted(terminos)) if terminos else None


def _terminos(e, forma):
    tipo = Or if forma == "sop" else And
    return list(e.args) if isinstance(e, tipo) else [e]


def _oraculo(e, nombres, forma):
    """Pares de celdas adyacentes de la zona (ON en SOP, OFF en POS) sin un término común."""
    n = len(nombres)
    ts = _terminos(e, forma)
    activo = 1 if forma == "sop" else 0

    def env(m):
        return {v: (m >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}

    zona = {m for m in range(2 ** n) if evaluate(e, env(m)) == activo}
    out = set()
    for m in zona:
        for k, v in enumerate(nombres):
            m2 = m ^ (1 << (n - 1 - k))
            if m2 > m and m2 in zona and not any(
                    evaluate(t, env(m)) == activo and evaluate(t, env(m2)) == activo for t in ts):
                out.add((m, m2, v))
    return out, zona


@pytest.mark.parametrize("forma", ["sop", "pos"])
def test_riesgos_iguales_que_la_fuerza_bruta_y_arreglo_correcto(forma):
    rnd = random.Random(17 if forma == "sop" else 18)
    vistos = 0
    for _ in range(400):
        n = rnd.randrange(2, 5)
        sop = _sop_aleatoria(rnd, n)
        if sop is None:
            continue
        texto = sop
        if forma == "pos":                 # dualiza: producto de sumas con los mismos literales
            texto = "(" + ")(".join("+".join(_lits(t)) for t in sop.split(" + ")) + ")"
        e = parse_expr(texto)
        nombres = tuple(LETRAS[:n])
        try:
            inf = riesgos_estaticos(e, nombres, forma)
        except ValidationError:
            continue
        esperado, _zona = _oraculo(e, nombres, forma)
        assert {(r.celdas[0], r.celdas[1], r.variable) for r in inf.riesgos} == esperado, texto
        assert inf.verificado is True
        f = inf.arreglada()
        for m in range(2 ** n):
            env = {v: (m >> (n - 1 - k)) & 1 for k, v in enumerate(nombres)}
            assert evaluate(f, env) == evaluate(e, env)
        assert _oraculo(f, nombres, forma)[0] == set(), (texto, to_text(f, "ascii"))
        vistos += bool(esperado)
    assert vistos >= 30


def _lits(t):
    out, i = [], 0
    while i < len(t):
        if i + 1 < len(t) and t[i + 1] == "'":
            out.append(t[i:i + 2])
            i += 2
        else:
            out.append(t[i])
            i += 1
    return out


def test_ejemplos_clasicos():
    inf = riesgos_estaticos(parse_expr("A'B + AC"))
    assert [(r.variable, r.celdas) for r in inf.riesgos] == [("A", (3, 7))]
    assert to_text(inf.anadidos[0].expr(inf.nombres), "ascii") == "BC"
    inf = riesgos_estaticos(parse_expr("(A + B)(A' + C)"), forma="pos")
    assert [(r.variable, r.celdas, r.tipo) for r in inf.riesgos] == [("A", (0, 4), "estático de 0")]
    assert riesgos_estaticos(parse_expr("AB + CD")).sin_riesgos
    with pytest.raises(ValidationError):
        riesgos_estaticos(parse_expr("A(B + C)"))          # no es una SOP de literales
    with pytest.raises(ValidationError):
        riesgos_estaticos(parse_expr("AA'B + C"))
    with pytest.raises(ValidationError):
        riesgos_estaticos(parse_expr("A + B"), forma="xor")


# -- simulación con retardos -------------------------------------------------------------------

def _circuito_sop(e, nombres, contexto, var, de, a, t_not, t_and, t_or, t0=50):
    """NOT por variable, AND por producto y OR final (BUF si hay uno solo). La variable
    ``var`` pasa de ``de`` a ``a`` en ``t0``; las demás quedan con ``contexto``."""
    c = Circuito()
    for v in nombres:
        ini = de if v == var else contexto[v]
        c.red(v, ini)
        cambios = ((0, ini), (t0, a)) if v == var else ((0, ini),)
        c.estimulo(Estimulo(f"s_{v}", v, cambios))
        c.red(f"n_{v}", "U")
        c.puerta(Puerta(f"i_{v}", "NOT", (v,), f"n_{v}", t_not, t_not))
    salidas = []
    for k, t in enumerate(_terminos(e, "sop")):
        if isinstance(t, Const):                       # término constante (consenso de x + x')
            c.red(f"p{k}", str(t.value))
            c.estimulo(Estimulo(f"k{k}", f"p{k}", ((0, str(t.value)),)))
            salidas.append(f"p{k}")
            continue
        lits = t.args if isinstance(t, And) else (t,)
        ins = []
        for x in lits:
            nombre = x.name if hasattr(x, "name") else x.arg.name
            ins.append(nombre if hasattr(x, "name") else f"n_{nombre}")
        c.red(f"p{k}", "U")
        c.puerta(Puerta(f"a{k}", "AND" if len(ins) > 1 else "BUF", tuple(ins), f"p{k}", t_and, t_and))
        salidas.append(f"p{k}")
    c.red("F", "U")
    c.puerta(Puerta("o", "OR" if len(salidas) > 1 else "BUF", tuple(salidas), "F", t_or, t_or))
    return c


def test_cada_riesgo_predicho_se_ve_por_simulacion_y_el_arreglo_lo_quita():
    rnd = random.Random(23)
    casos = 0
    for _ in range(300):
        n = rnd.randrange(2, 5)
        sop = _sop_aleatoria(rnd, n)
        if sop is None:
            continue
        e = parse_expr(sop)
        nombres = tuple(LETRAS[:n])
        try:
            inf = riesgos_estaticos(e, nombres)
        except ValidationError:
            continue
        for r in inf.riesgos:
            ctx = dict(r.contexto)
            visto = False
            for de, a in (("0", "1"), ("1", "0")):
                c = _circuito_sop(e, nombres, ctx, r.variable, de, a, t_not=3, t_and=1, t_or=1)
                tr = Simulador(c).ejecutar()
                g = glitches(tr, "F", [50])
                visto |= any(x.tipo == "estático" for x in g)
            assert visto, (sop, r)
            casos += 1
            f = inf.arreglada()
            for _rep in range(4):
                tn, ta, to = (rnd.randrange(1, 6) for _ in range(3))
                for de, a in (("0", "1"), ("1", "0")):
                    c = _circuito_sop(f, nombres, ctx, r.variable, de, a, tn, ta, to)
                    assert glitches(Simulador(c).ejecutar(), "F", [50]) == [], (to_text(f, "ascii"), r)
    assert casos >= 20


def test_sop_sin_riesgos_no_da_glitches_en_cambios_de_una_variable():
    """Evidencia muestral (no una demostración): en SOP sin riesgos estáticos, ningún cambio de
    una sola variable produce glitches (ni estáticos ni dinámicos) con retardos al azar."""
    rnd = random.Random(29)
    probados = 0
    for _ in range(150):
        n = rnd.randrange(2, 4)
        sop = _sop_aleatoria(rnd, n)
        if sop is None:
            continue
        nombres = tuple(LETRAS[:n])
        try:
            f = riesgos_estaticos(parse_expr(sop), nombres).arreglada()
        except ValidationError:
            continue
        for m in range(2 ** n):
            for k, v in enumerate(nombres):
                ctx = {w: str((m >> (n - 1 - j)) & 1) for j, w in enumerate(nombres)}
                de = ctx[v]
                a = "1" if de == "0" else "0"
                tn, ta, to = (rnd.randrange(1, 6) for _ in range(3))
                tr = Simulador(_circuito_sop(f, nombres, ctx, v, de, a, tn, ta, to)).ejecutar()
                assert glitches(tr, "F", [50]) == [], (to_text(f, "ascii"), ctx, v)
                probados += 1
    assert probados > 500


def test_glitch_dinamico_y_analisis_de_la_traza():
    # Y = A ⊕ (retrasos distintos de A): a → (buf 1, buf 2, buf 3) → XOR de tres → dinámico.
    c = Circuito()
    c.red("a", "0")
    c.estimulo(Estimulo("s", "a", ((10, "1"),)))
    for k, d in ((1, 1), (2, 2), (3, 3)):
        c.red(f"b{k}", "0")
        c.puerta(Puerta(f"g{k}", "BUF", ("a",), f"b{k}", d, d, "transporte"))
    c.red("y", "0")
    c.puerta(Puerta("x", "XOR", ("b1", "b2", "b3"), "y", 0, 0, "transporte"))
    tr = Simulador(c).ejecutar()
    assert cambios_efectivos(tr, "y") == [(Decimal(11), "1"), (Decimal(12), "0"), (Decimal(13), "1")]
    g = glitches(tr, "y", [10])
    assert [x.tipo for x in g] == ["dinámico"]
    assert [(p.inicio, p.ancho, p.valor) for p in impulsos(tr, "y")] == [
        (Decimal(11), Decimal(1), "1"), (Decimal(12), Decimal(1), "0")]


# -- modelo de ventana tcd/tpd ------------------------------------------------------------------

def _dag_ventana(rnd, laxa):
    entradas = [f"i{k}" for k in range(rnd.randrange(1, 4))]
    nets = list(entradas)
    puertas = []
    for g in range(rnd.randrange(1, 8)):
        tipo = rnd.choice(["NOT", "AND", "OR", "XOR", "NAND", "NOR"])
        ins = tuple(rnd.choice(nets) for _ in range(1 if tipo == "NOT" else 2))
        tpd = rnd.randrange(2, 8)
        puertas.append(Puerta(f"c{g}", tipo, ins, f"g{g}", tpd, tpd, "ventana",
                              tcd=rnd.randrange(1, tpd + 1), laxa=laxa))
        nets.append(f"g{g}")
    return entradas, puertas


def _evalua(puertas, vals):
    from academic_core.domain.digital.digital2 import valores as V
    v = dict(vals)
    for p in puertas:
        v[p.salida] = V.puerta(p.tipo, [v[x] for x in p.entradas])
    return v


def test_ventana_cambia_solo_entre_el_tcd_mas_corto_y_el_tpd_mas_largo():
    rnd = random.Random(41)
    for _ in range(200):
        laxa = rnd.random() < 0.5
        entradas, puertas = _dag_ventana(rnd, laxa)
        antes = {i: rnd.choice("01") for i in entradas}
        i = rnd.choice(entradas)
        despues = dict(antes, **{i: "1" if antes[i] == "0" else "0"})
        v0, v1 = _evalua(puertas, antes), _evalua(puertas, despues)
        c = Circuito()
        for x in entradas:
            c.red(x, antes[x])
            c.estimulo(Estimulo(f"s_{x}", x, ((100, despues[x]),) if x == i else ((0, antes[x]),)))
        for p in puertas:
            c.red(p.salida, v0[p.salida])
            c.puerta(p)
        tcd, tpd = {i: Decimal(0)}, {i: Decimal(0)}
        for p in puertas:
            ds = [x for x in p.entradas if x in tcd]
            if ds:
                tcd[p.salida] = min(tcd[x] for x in ds) + p.tcd
                tpd[p.salida] = max(tpd[x] for x in ds) + p.tpd
        tr = Simulador(c).ejecutar()
        for p in puertas:
            r = p.salida
            assert tr.valor_en(r, 10**6) == v1[r]
            for t, _ in cambios_efectivos(tr, r):
                assert r in tcd and 100 + tcd[r] <= t <= 100 + tpd[r], (r, t, laxa)


def test_laxa_es_valida_al_menos_cuando_lo_es_la_no_laxa():
    rnd = random.Random(43)
    for _ in range(150):
        entradas, puertas = _dag_ventana(rnd, False)
        laxas = [Puerta(p.id, p.tipo, p.entradas, p.salida, p.tplh, p.tphl, "ventana", p.tcd, True)
                 for p in puertas]
        ests = {x: tuple((Decimal(t), rnd.choice("01")) for t in sorted(rnd.sample(range(1, 60), 3)))
                for x in entradas}
        trs = []
        for ps in (puertas, laxas):
            c = Circuito()
            for x in entradas:
                c.red(x, "0")
                c.estimulo(Estimulo(f"s_{x}", x, ests[x]))
            v0 = _evalua(ps, {x: "0" for x in entradas})
            for p in ps:
                c.red(p.salida, v0[p.salida])
                c.puerta(p)
            trs.append(Simulador(c).ejecutar())
        for p in puertas:
            for t in range(140):
                a, b = trs[0].valor_en(p.salida, t), trs[1].valor_en(p.salida, t)
                if a != "X":
                    assert b == a, (p.salida, t)


def test_ventana_entradas_invalidas():
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "b", 5, 5, "ventana")
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "b", 5, 5, "ventana", tcd=6)
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "b", 5, 5, "inercial", tcd=1)
    with pytest.raises(ValidationError):
        Puerta("g", "NOT", ("a",), "b", 5, 5, laxa=True)


def test_los_cambios_de_ancho_cero_en_ciclos_delta_no_cuentan():
    c = Circuito()
    c.red("a", "0")
    c.red("b", "0")
    c.red("y", "0")
    c.estimulo(Estimulo("s", "a", ((5, "1"),)))
    c.puerta(Puerta("g", "BUF", ("a",), "b"))
    c.puerta(Puerta("x", "XOR", ("a", "b"), "y"))
    tr = Simulador(c).ejecutar()
    assert tr.cambios["y"] == ((Decimal(5), "1"), (Decimal(5), "0"))     # la traza los guarda
    assert cambios_efectivos(tr, "y") == []
    assert glitches(tr, "y", [5]) == []
