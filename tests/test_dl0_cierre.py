"""DL-0, cierre de huecos: notación de origen, tabla desde circuito, DRC-10 por tabla,
exportación CSV/LaTeX y expansión POS (DIGITAL_DESIGN_LAB.md §4.1, §5.1, §5.2, §6.4).

Oráculo independiente para «tabla desde circuito»: el motor certificado F8-Q simula
el mismo diseño fila a fila (código ajeno a DL-0). Semillas fijas; no demuestra
corrección general.
"""

from __future__ import annotations

import random

import pytest
from test_dl0_boolean import corpus

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.circuits.digital import (
    DigitalCircuit,
    DigitalComponent,
    DigitalSimulator,
    GateKind,
    LogicState,
)
from academic_core.domain.digital.boolean import (
    And,
    BoolParseError,
    Not,
    Notacion,
    Or,
    Var,
    expandir_a_canonica_pos,
    parse_con_notacion,
    parse_expr,
    pos_canonica,
    to_text,
    truth_table,
    truth_table_from_indices,
)
from academic_core.domain.digital.boolean.expr import SIMBOLOS
from academic_core.domain.digital.circuit_expr import (
    design_to_exprs,
    nombres_de_variables,
)
from academic_core.domain.digital.drc import check_design
from academic_core.errors import ValidationError

IN = {"type": "INPUT", "mode": "const", "initial": "LOW"}

# =====================================================================================
# 1. Notación de origen (§4.1)
# =====================================================================================


@pytest.mark.parametrize("text,expected_out,nota", [
    ("¬A ∧ (B ∨ C)", "¬A∧(B ∨ C)", ("¬", "∧", "∨")),
    ("!A & B | C", "C | !A&B", ("!", "&", "|")),
    ("NOT A AND B OR C", "C OR NOT A AND B", ("NOT", "AND", "OR")),
    ("a and not b or c", "c or a and not b", ("not", "and", "or")),
    ("Ā B̄ + C", "C + A\u0305B\u0305", ("\u0305", "", "+")),
    ("A'B + AB'", "A'B + AB'", ("'", "", "+")),
    ("~A·B", "~A·B", ("~", "·", "+")),
    ("A’ * B", "A’*B", ("’", "*", "+")),
])
def test_notacion_detectada_y_reimpresa(text, expected_out, nota):
    e, n = parse_con_notacion(text)
    assert (n.not_, n.and_, n.or_) == nota
    out = to_text(e, notacion=n)
    assert out == expected_out
    assert parse_expr(out) == e


def test_notacion_primer_simbolo_y_yuxtaposicion():
    _, n = parse_con_notacion("AB + A·C")
    assert n.and_ == ""            # la yuxtaposición aparece antes que «·»
    _, n = parse_con_notacion("A·C + AB")
    assert n.and_ == "·"
    _, n = parse_con_notacion("A ^ B XNOR C -> D <=> E")
    assert (n.xor, n.xnor, n.imp, n.iff) == ("^", "XNOR", "->", "<=>")


def test_notacion_barra_sobre_subexpresion_usa_apostrofo():
    n = Notacion(not_="\u0305")
    e = Not(Or(Var("A"), Var("B")))
    assert to_text(e, notacion=n) == "(A + B)'"
    assert to_text(Not(Not(Var("A"))), notacion=n) == "A\u0305\u0305"


def test_notacion_rechaza_simbolos_no_admitidos():
    with pytest.raises(ValidationError):
        Notacion(and_="@")
    with pytest.raises(ValidationError):
        to_text(Var("A"), notacion="¬")  # type: ignore[arg-type]
    with pytest.raises(AttributeError):
        Notacion().or_ = "|"


def test_notacion_ida_y_vuelta_propiedad():
    rng = random.Random(31)
    exprs = corpus(seed=37, count=150, names="ABCDNORx", depth=4)
    for e in exprs:
        for _ in range(4):
            n = Notacion(**{("not_" if k == "not" else "and_" if k == "and" else
                             "or_" if k == "or" else k): rng.choice(v)
                            for k, v in SIMBOLOS.items()})
            txt = to_text(e, notacion=n)
            assert parse_expr(txt) == e, (txt, n)


def test_parse_con_notacion_propaga_errores():
    with pytest.raises(BoolParseError):
        parse_con_notacion("(A+")


# =====================================================================================
# 2. Tabla desde circuito dibujado (§5.1; criterio 4 de §18.2)
# =====================================================================================

def random_design(rng: random.Random, n_in: int, n_gates: int):
    els = {f"in{i}": dict(IN) for i in range(n_in)}
    wires = []
    kinds = ["NOT", "AND", "OR", "XOR", "NAND", "NOR", "XNOR"]
    for k in range(n_gates):
        gid = f"g{k}"
        kind = rng.choice(kinds)
        n = 1 if kind == "NOT" else rng.randint(2, 3)
        els[gid] = {"type": kind, "n": n}
        pool = [e for e in els if e != gid]
        for p in range(n):
            wires.append((rng.choice(pool), gid, p))
    return els, wires


def f8q_table(els, wires, var_of, outputs):
    """Simula el diseño con el motor certificado, una vez por fila."""
    ins = sorted(var_of, key=lambda i: list(var_of).index(i))
    n = len(ins)
    src = {(d, p): s for s, d, p in wires}
    res = {o: [] for o in outputs}
    for row in range(1 << n):
        c = DigitalCircuit()
        for k, i in enumerate(ins):
            c.add_net(i, LogicState.HIGH if (row >> (n - 1 - k)) & 1 else LogicState.LOW)
        for g, e in els.items():
            if e["type"] != "INPUT":
                c.add_net(g, LogicState.LOW)
        for g, e in els.items():
            if e["type"] != "INPUT":
                c.add_component(DigitalComponent(
                    f"c_{g}", GateKind(e["type"]), tuple(src[(g, p)] for p in range(e["n"])), g))
        DigitalSimulator(c).run()
        for o in outputs:
            if c.state(o) == LogicState.HIGH:
                res[o].append(row)
    return {o: tuple(v) for o, v in res.items()}


def test_tabla_desde_circuito_coincide_con_el_motor_certificado():
    rng = random.Random(41)
    checked = 0
    for _ in range(80):
        els, wires = random_design(rng, rng.randint(1, 4), rng.randint(1, 7))
        f = design_to_exprs(els, wires)
        tt = f.tabla()
        var_of = dict(f.variables)
        sim = f8q_table(els, wires, var_of, f.salidas)
        for o in f.salidas:
            assert tt.minterms(o) == sim[o], (els, wires, o)
            checked += 1
    assert checked >= 80


def test_criterio_4_tabla_desde_expresion_y_desde_circuito_coinciden():
    """Sumador completo dibujado frente a sus expresiones escritas."""
    d = DigitalDesign()
    for name in ("A", "B", "C"):
        d.rename(d.add_input(), name)
    x1, x2 = d.add_gate("XOR"), d.add_gate("XOR")
    a1, a2, o = d.add_gate("AND"), d.add_gate("AND"), d.add_gate("OR")
    for src, dst, pin in [("A", x1, 0), ("B", x1, 1), (x1, x2, 0), ("C", x2, 1),
                          ("A", a1, 0), ("B", a1, 1), (x1, a2, 0), ("C", a2, 1),
                          (a1, o, 0), (a2, o, 1)]:
        d.connect(src, dst, pin)
    tt = d.tabla_de_verdad()
    assert tt.variables == ("A", "B", "C")
    ref = truth_table({x2: parse_expr("A ⊕ B ⊕ C"), o: parse_expr("AB + AC + BC")}, "ABC")
    assert tt.minterms(x2) == ref.minterms(x2) == (1, 2, 4, 7)
    assert tt.minterms(o) == ref.minterms(o) == (3, 5, 6, 7)


def test_nombres_de_variables():
    assert nombres_de_variables(["in2", "in1", "B"]) == (("B", "B"), ("in1", "A"), ("in2", "C"))
    assert nombres_de_variables(["x1", "y"]) == (("x1", "x1"), ("y", "y"))


def test_tabla_desde_circuito_falla_cerrada():
    with pytest.raises(ValidationError, match="errores de diseño"):
        design_to_exprs({"a": IN, "x": {"type": "AND", "n": 2}}, [("a", "x", 0)])
    with pytest.raises(ValidationError, match="errores de diseño"):
        design_to_exprs({"x": {"type": "NOT", "n": 1}, "y": {"type": "NOT", "n": 1}},
                        [("x", "y", 0), ("y", "x", 0)])
    with pytest.raises(ValidationError, match="al menos una puerta"):
        design_to_exprs({"a": IN}, [])


def test_todas_las_puertas_y_salidas():
    els = {"a": IN, "b": IN, "n": {"type": "NOT", "n": 1}, "x": {"type": "AND", "n": 2}}
    w = [("a", "n", 0), ("n", "x", 0), ("b", "x", 1)]
    f = design_to_exprs(els, w)
    assert f.salidas == ("x",) and f.exprs["x"] == And(Not(Var("a")), Var("b"))
    assert design_to_exprs(els, w, todas=True).salidas == ("n", "x")


# =====================================================================================
# 3. DRC-10 por tabla
# =====================================================================================

def test_drc10_puerta_igual_a_una_entrada_y_constante_profunda():
    els = {"a": IN, "b": IN, "o": {"type": "OR", "n": 2}, "x": {"type": "AND", "n": 2}}
    w = [("a", "o", 0), ("b", "o", 1), ("a", "x", 0), ("o", "x", 1)]  # a·(a+b) = a
    found = [h for h in check_design(els, w) if h.regla == "DRC-10"]
    assert [h.elemento for h in found] == ["x"] and "equivale a la entrada a" in found[0].mensaje
    els["o"] = {"type": "NOR", "n": 2}                                   # a·(a+b)' = 0
    found = [h for h in check_design(els, w) if h.regla == "DRC-10"]
    assert "vale siempre 0" in found[0].mensaje


def test_drc10_no_marca_inversores_ni_logica_util():
    els = {"a": IN, "b": IN, "n": {"type": "NOT", "n": 1}, "x": {"type": "XOR", "n": 2}}
    w = [("a", "n", 0), ("n", "x", 0), ("b", "x", 1)]
    assert "DRC-10" not in [h.regla for h in check_design(els, w)]


# =====================================================================================
# 4. Exportación CSV / LaTeX (§5.1)
# =====================================================================================

def test_exportacion_csv_y_latex():
    t = truth_table_from_indices(("A", "x_1"), (1,), (3,))
    assert t.to_csv() == "fila,A,x_1,F\n0,0,0,0\n1,0,1,1\n2,1,0,0\n3,1,1,X\n"
    assert t.to_latex() == (
        "\\begin{tabular}{r|cc|c}\n\\# & A & x\\_1 & F \\\\ \\hline\n"
        "0 & 0 & 0 & 0 \\\\\n1 & 0 & 1 & 1 \\\\\n2 & 1 & 0 & 0 \\\\\n"
        "3 & 1 & 1 & $\\times$ \\\\\n\\end{tabular}")
    assert t.to_csv("gray").splitlines()[3].startswith("3,")


# =====================================================================================
# 5. Expansión POS con X·X' (§5.2)
# =====================================================================================

def test_expandir_pos_pasos_dorados():
    final, pasos = expandir_a_canonica_pos(parse_expr("(A+B)(A'+C)"))
    assert [p.texto for p in pasos] == [
        "Expresión de partida (producto de sumas): (A' + C)·(A + B)",
        ("A cada suma se le añade X·X' = 0 por cada variable X que le falta: "
         "(A' + C + B'B)·(A + B + C'C)"),
        ("Se aplica la distributiva A + BC = (A + B)(A + C): cada suma queda como producto "
         "de maxitérminos: (A' + B' + C)·(A' + B + C)·(A + B + C')·(A + B + C)"),
        "Forma canónica ΠM(0,1,4,6): (A' + B' + C)·(A' + B + C)·(A + B + C')·(A + B + C)",
    ]
    assert final == pos_canonica(truth_table(parse_expr("(A+B)(A'+C)")))


def test_expandir_pos_casos_especiales_y_propiedad():
    _, p = expandir_a_canonica_pos(parse_expr("(A + A' + B)(A + C)"))
    assert "vale 1 (X + X' = 1)" in p[1].descripcion
    _, p = expandir_a_canonica_pos(parse_expr("AB + C"))
    # desde el cierre de 2026-11-28 se lleva a producto de sumas con las leyes de DL-1
    assert p[1].descripcion.startswith("Distributiva") and not any(
        "tabla de verdad" in x.descripcion for x in p)
    rng = random.Random(43)
    for _ in range(150):
        sums = []
        for _ in range(rng.randint(1, 4)):
            lits = [Var(x) if rng.random() < 0.5 else Not(Var(x))
                    for x in rng.sample("ABCD", rng.randint(1, 4))]
            sums.append(lits[0] if len(lits) == 1 else Or(*lits))
        e = sums[0] if len(sums) == 1 else And(*sums)
        final, _ = expandir_a_canonica_pos(e, "ABCD")
        assert final == pos_canonica(truth_table(e, "ABCD"))
