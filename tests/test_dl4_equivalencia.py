"""DL-4 (DIGITAL_DESIGN_LAB.md §11, §7.2, §7.6): equivalencia por tabla, BDD y SAT,
contraejemplo mínimo, circuitos por miter, banco de pruebas, aserciones y ATPG.

Oráculos independientes (sin usar el método probado):
- equivalencia y contraejemplo: búsqueda fila a fila con ``evaluate`` (recursión);
- los tres métodos entre sí: deben dar el mismo veredicto y la misma fila;
- SAT: fuerza bruta sobre CNF aleatorias;
- BDD: número de soluciones frente al recuento por fuerza bruta;
- circuitos y bancos: motor certificado F8-Q;
- ATPG: simulación exhaustiva de cada fallo (un fallo es detectable si alguna fila
  distingue el circuito bueno del malo).
"""

from __future__ import annotations

import random

import pytest
from test_dl0_boolean import corpus

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital.boolean import (
    And,
    Const,
    Or,
    Var,
    Xor,
    evaluate,
    parse_expr,
    variables,
)
from academic_core.domain.digital.boolean.bdd import BDD, BDDDemasiadoGrande, bdd_de
from academic_core.domain.digital.boolean.equiv import (
    equivalencia,
    equivalencia_de_circuitos,
)
from academic_core.domain.digital.boolean.sat import CNF, resolver, tseitin
from academic_core.domain.digital.testability import (
    _traducir,
    atpg,
    fallos_stuck_at,
    soporte,
)
from academic_core.domain.digital.testbench import (
    aleatorio,
    comprobar_asercion,
    con_referencia,
    ejecutar_diseno,
    ejecutar_expr,
    exhaustivo,
    leer_csv,
)
from academic_core.errors import ValidationError

P = parse_expr


def fila_minima_distinta(a, b, names):
    n = len(names)
    for r in range(1 << n):
        env = {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)}
        if evaluate(a, env) != evaluate(b, env):
            return r
    return None


# -- 1. los tres métodos frente al oráculo ----------------------------------------------

def test_tabla_bdd_y_sat_coinciden_con_la_busqueda_fila_a_fila():
    exprs = corpus(seed=171, count=160, names="ABCDE", depth=3)
    pares = list(zip(exprs[::2], exprs[1::2]))
    rng = random.Random(173)
    # también pares equivalentes: una expresión y una forma reescrita de ella
    from academic_core.domain.digital.boolean.simplify import simplificar
    pares += [(e, simplificar(e).final) for e in rng.sample(exprs, 25)]
    iguales = distintos = 0
    for a, b in pares:
        names = tuple(sorted(set(variables(a)) | set(variables(b))))
        oraculo = fila_minima_distinta(a, b, names)
        for m in ("tabla", "bdd", "sat"):
            r = equivalencia(a, b, m, nombres=names)
            assert r.equivalentes == (oraculo is None), (m, a, b)
            if oraculo is not None:
                assert r.fila == oraculo, (m, a, b)
        iguales += oraculo is None
        distintos += oraculo is not None
    assert iguales >= 25 and distintos >= 50


def test_auto_elige_tabla_hasta_16_variables_y_bdd_despues():
    assert equivalencia(P("A + B"), P("B + A")).metodo == "tabla"
    xs = [Var(f"x{i}") for i in range(30)]
    a = Xor(*xs)
    b = Xor(*reversed(xs))
    r = equivalencia(a, b)
    assert r.metodo == "bdd" and r.equivalentes and "Equivalente (BDD)" in r.sello


def test_sumador_de_24_bits_rizado_frente_a_anticipacion_por_bdd_y_sat():
    """Más allá de la tabla: el acarreo de salida de un sumador de 12 bits (24 entradas)
    por rizado frente a la fórmula de generación/propagación expandida."""
    n = 12
    a = [Var(f"a{i}") for i in range(n)]
    b = [Var(f"b{i}") for i in range(n)]
    c = Const(0)
    for i in range(n):          # rizado
        c = Or(And(a[i], b[i]), And(Xor(a[i], b[i]), c))
    g = [And(a[i], b[i]) for i in range(n)]
    p = [Or(a[i], b[i]) for i in range(n)]
    terminos = []
    for i in range(n):          # G_i · P_{i+1} · … · P_{n-1}
        terminos.append(And(g[i], *p[i + 1:]) if i < n - 1 else g[i])
    cla = Or(*terminos)
    orden = [x for i in reversed(range(n)) for x in (f"a{i}", f"b{i}")]
    assert equivalencia(c, cla, "bdd", nombres=orden).equivalentes
    assert equivalencia(c, cla, "sat", nombres=orden).equivalentes
    roto = Or(*terminos[:-1], And(a[n - 1], Var("b0")))
    r_bdd = equivalencia(c, roto, "bdd", nombres=orden)
    r_sat = equivalencia(c, roto, "sat", nombres=orden)
    assert r_bdd.equivalentes is False and r_bdd.contraejemplo == r_sat.contraejemplo
    env = r_bdd.contraejemplo
    assert evaluate(c, env) != evaluate(roto, env)


def test_no_concluyente_nunca_se_convierte_en_equivalente():
    a, b = P("(A + B)(C + D)"), P("AC + AD + BC + BD")
    r = equivalencia(a, b, "bdd", max_nodos_bdd=4)
    assert r.equivalentes is None and r.sello.startswith("⚠ No concluyente")
    assert r.resultado_contrato().sello.verdict == "solo_numerico"
    r = equivalencia(Xor(*[Var(f"x{i}") for i in range(14)]),
                     Xor(*[Var(f"x{i}") for i in reversed(range(14))]), "sat", max_conflictos=1)
    assert r.equivalentes is None
    r = equivalencia(a, b, "auto")   # con auto y BDD grande se pasa a SAT (no aquí: 4 vars)
    assert r.equivalentes is True


def test_indiferentes_y_salidas_multiples():
    r = equivalencia(P("AB"), P("A"), indiferentes=[2])
    assert r.equivalentes and "indiferentes" in r.avisos[0]
    r = equivalencia({"F": P("A + B"), "G": P("AB")}, {"F": P("B + A"), "G": P("A")})
    assert r.equivalentes is False and r.salidas_que_difieren == ("G",)
    assert r.valores["G"] == (0, 1) and r.fila == 2
    with pytest.raises(ValidationError):
        equivalencia({"F": P("A")}, {"G": P("A")})
    with pytest.raises(ValidationError):
        equivalencia(P("A"), P("A"), "magia")
    with pytest.raises(ValidationError):
        equivalencia(P("A"), P("A"), nombres=["B"])
    assert equivalencia(Const(1), Const(1)).equivalentes


def test_sellos_y_contrato():
    ok = equivalencia(P("A + A'B"), P("A + B"), "sat")
    assert ok.sello == "✔ Equivalente (SAT)"
    assert ok.resultado_contrato().sello.verdict == "verificado"
    no = equivalencia(P("A + B"), P("AB"))
    assert no.sello == "✘ Difiere en la combinación 01 (A=0, B=1)"
    assert no.resultado_contrato().sello.verdict == "discrepa"
    assert equivalencia(P("A"), P("A"), "tabla").sello == "✔ Verificado (tabla 2/2)"


# -- 2. BDD y SAT por separado ----------------------------------------------------------

def test_bdd_canonico_y_recuento():
    for e in corpus(seed=179, count=80, names="ABCD", depth=3):
        names = ("A", "B", "C", "D")
        b = BDD(names)
        f = b.desde_expr(e)
        cuenta = sum(evaluate(e, {x: (r >> (3 - k)) & 1 for k, x in enumerate(names)})
                     for r in range(16))
        assert b.cuenta(f) == cuenta
    b, d = bdd_de({"x": P("(A+B)(A+C)"), "y": P("A+BC")})
    assert d["x"] == d["y"]
    with pytest.raises(BDDDemasiadoGrande):
        BDD(["A", "B", "C"], max_nodos=3).desde_expr(P("A xor B xor C"))


def test_sat_frente_a_fuerza_bruta():
    rng = random.Random(181)
    for _ in range(300):
        n = rng.randint(1, 8)
        cnf = CNF()
        cnf.nvars = n
        for _ in range(rng.randint(1, 35)):
            cnf.add(*[rng.choice((1, -1)) * rng.randint(1, n) for _ in range(rng.randint(1, 3))])
        r, modelo, _ = resolver(cnf)
        bruto = any(all(any((lit > 0) == bool((x >> (abs(lit) - 1)) & 1) for lit in c)
                        for c in cnf.clausulas) for x in range(1 << n))
        assert r == bruto
        if r:
            assert all(any(modelo[abs(lit)] == (lit > 0) for lit in c) for c in cnf.clausulas)


def test_tseitin_equisatisfacible():
    for e in corpus(seed=191, count=60, names="ABCD", depth=3):
        cnf, lits = tseitin({"e": e})
        r, _, _ = resolver(cnf, [lits["e"]])
        names = tuple(sorted(variables(e)))
        hay = any(evaluate(e, {x: (k >> (len(names) - 1 - j)) & 1 for j, x in enumerate(names)})
                  for k in range(1 << len(names))) if names else bool(evaluate(e, {}))
        assert r == hay


# -- 3. circuitos ---------------------------------------------------------------------

def _diseno(gates, entradas=("A", "B", "C")):
    d = DigitalDesign()
    for e in entradas:
        d.rename(d.add_input(), e)
    for gid, kind, ins in gates:
        g = d.add_gate(kind)
        d.rename(g, gid)
        d.set_arity(gid, len(ins)) if kind != "NOT" else None
        for p, s in enumerate(ins):
            d.connect(s, gid, p)
    return d


def test_dos_circuitos_equivalentes_y_distintos_con_la_primera_red():
    a = _diseno([("x", "AND", "AB"), ("y", "OR", ("x", "C"))])
    b = _diseno([("x", "NAND", "AB"), ("nc", "NOT", ("C",)), ("y", "NAND", ("x", "nc"))])
    r = equivalencia_de_circuitos((a.elements, a.wires), (b.elements, b.wires))
    assert r.equivalentes
    c = _diseno([("x", "OR", "AB"), ("y", "OR", ("x", "C"))])
    r = equivalencia_de_circuitos((a.elements, a.wires), (c.elements, c.wires), "sat")
    assert r.equivalentes is False and r.contraejemplo == {"A": 0, "B": 1, "C": 0}
    assert r.primera_red_distinta == "x" and r.redes_a["x"] == 0 and r.redes_b["x"] == 1


def test_circuitos_salidas_por_orden_y_errores():
    a = _diseno([("x", "AND", "AB"), ("y", "OR", ("x", "C"))])
    b = _diseno([("p", "AND", "AB"), ("q", "OR", ("p", "C"))])
    r = equivalencia_de_circuitos((a.elements, a.wires), (b.elements, b.wires))
    assert r.equivalentes and "por orden" in r.avisos[0]
    d = _diseno([("x", "AND", "AB")], entradas=("A", "B"))
    with pytest.raises(ValidationError):
        equivalencia_de_circuitos((a.elements, a.wires), (d.elements, d.wires))


# -- 4. banco de pruebas y aserciones ------------------------------------------------------

def test_banco_con_el_motor_certificado():
    d = _diseno([("x", "AND", "AB"), ("y", "OR", ("x", "C"))])
    vs = con_referencia(exhaustivo("ABC"), {"y": P("AB + C")})
    r = ejecutar_diseno(d.elements, d.wires, vs)
    assert r.pasan == 8 and r.sello.startswith("✔ 8/8") and r.motor == "F8-Q"
    malo = con_referencia(exhaustivo("ABC"), {"y": P("A + C")})
    r = ejecutar_diseno(d.elements, d.wires, malo)
    assert r.fallan == 1 and r.primer_fallo.indice == 4 and "se esperaba 1" in r.sello
    assert ejecutar_expr({"y": P("AB + C")}, vs).pasan == 8


def test_csv_aleatorio_sembrado_y_errores():
    vs = leer_csv("fila,A,B,C,y\n0,0,0,1,1\n1,1,1,0,X\n", "ABC", ["y"])
    assert vs[1].esperadas == (("y", None),)
    assert aleatorio("AB", 5, 7) == aleatorio("AB", 5, 7) != aleatorio("AB", 5, 8)
    for texto in ("A,B\n", "A,B,C,y\n0,0,2,1", "A,B,y\n0,0,1", "A,B,C,y\n0,0"):
        with pytest.raises(ValidationError):
            leer_csv(texto, "ABC", ["y"])
    with pytest.raises(ValidationError):
        exhaustivo("ABCDEFGHIJKLMNOPQ")


def test_asercion():
    ok = comprobar_asercion(P("AB"), P("A + B"))
    assert ok.cumple and ok.sello.startswith("✔ Se cumple siempre")
    no = comprobar_asercion(P("A + B"), P("AB"))
    assert no.cumple is False and "con A=0, B=1" in no.sello


# -- 5. testabilidad -------------------------------------------------------------------

def _detectable(d, f):
    bueno, names, salidas = _traducir(d.elements, d.wires, None)
    malo, _, _ = _traducir(d.elements, d.wires, f)
    vs = [v for _, v in names]
    n = len(vs)
    return any(any(evaluate(bueno[s], env) != evaluate(malo[s], env) for s in salidas)
               for env in ({x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(vs)}
                           for r in range(1 << n)))


@pytest.mark.parametrize("metodo", ["tabla", "bdd", "sat"])
def test_atpg_frente_a_simulacion_exhaustiva_de_fallos(metodo):
    rng = random.Random(193)
    from test_dl0_cierre import random_design
    probados = 0
    for _ in range(25):
        els, wires = random_design(rng, rng.randint(2, 4), rng.randint(2, 6))
        from academic_core.domain.digital.drc import check_design
        if any(h.gravedad == "error" for h in check_design(els, wires)):
            continue
        d = DigitalDesign()
        d.elements = {k: dict(v, x=0, y=0) for k, v in els.items()}
        d.wires = list(wires)
        rep = atpg(d.elements, d.wires, metodo)
        detect = {f for f, _ in rep.detectados}
        for f in fallos_stuck_at(d.elements):
            assert (f in detect) == _detectable(d, f), f
            assert (f in rep.redundantes) == (not _detectable(d, f))
        bueno, names, salidas = _traducir(d.elements, d.wires, None)
        id_a_var = {i: v for i, v in names}
        for f, k in rep.detectados:          # cada vector detecta de verdad su fallo
            env = {id_a_var[i]: x for i, x in rep.vectores[k].items()}
            malo, _, _ = _traducir(d.elements, d.wires, f)
            assert any(evaluate(bueno[s], env) != evaluate(malo[s], env) for s in salidas)
        probados += 1
    assert probados >= 10


def test_fallo_redundante_en_el_termino_de_consenso():
    """AB + A'C + BC: el término de consenso BC es redundante; su AND «s-a-0» no se
    detecta con ninguna entrada."""
    d = _diseno([("na", "NOT", ("A",)), ("t1", "AND", "AB"), ("t2", "AND", ("na", "C")),
                 ("t3", "AND", "BC"), ("y", "OR", ("t1", "t2", "t3"))])
    rep = atpg(d.elements, d.wires)
    nombres = {f.nombre for f in rep.redundantes}
    assert "t3 s-a-0" in nombres
    assert rep.cobertura < 1.0 and "Redundantes" in rep.explicacion()


def test_soporte():
    assert soporte(P("AB + AB' + CC'")) == (("A",), ("B", "C"))
