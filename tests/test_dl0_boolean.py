"""DL-0 (DIGITAL_DESIGN_LAB.md §19): expresiones, lector, tabla de verdad y canónicas.

Oráculos independientes usados (§11.3, AGENTS.md regla 5):

1. ``expr.evaluate`` (recursión fila a fila) frente a ``truth_table`` (máscaras
   de bits sobre todas las filas): dos caminos del mismo paquete; útil, pero
   no independiente del todo (comparten el AST).
2. ``eval`` de Python sobre una traducción escrita **en este fichero** con
   operadores de bits de Python.
3. El **motor certificado F8-Q** (``DigitalSimulator``): cada expresión se
   convierte en un circuito de puertas y se simula fila a fila. Es código
   ajeno a DL-0 y certificado por su propio gate.
4. Para los ejemplos de libro, la definición aritmética (suma binaria con
   enteros de Python), no una tabla copiada.

Nada de esto demuestra corrección general: cubre las expresiones generadas
(semilla fija) y los casos nombrados.
"""

from __future__ import annotations

import ast
import pathlib
import random
import time

import pytest

from academic_core.domain.circuits.digital import (
    DigitalCircuit,
    DigitalComponent,
    DigitalSimulator,
    GateKind,
    LogicState,
)
from academic_core.domain.digital.boolean import (
    MAX_DEPTH,
    MAX_TEXT,
    MAX_VARIABLES,
    And,
    BoolExpr,
    BoolParseError,
    Const,
    Iff,
    Implies,
    Nand,
    Nor,
    Not,
    Or,
    Var,
    Xnor,
    Xor,
    evaluate,
    expandir_a_canonica,
    gray_order,
    maxterm,
    minterm,
    parse_expr,
    parse_function,
    pi_texto,
    pos_canonica,
    sigma_a_pi,
    sigma_texto,
    sop_canonica,
    tabla_a_funcion_pasos,
    to_text,
    truth_table,
    truth_table_from_indices,
    variables,
)
from academic_core.domain.digital.boolean.canonical import (
    Paso,
    StepVerificationError,
    _verified,
)
from academic_core.domain.digital.boolean.truth import column_mask, intermediate_columns
from academic_core.errors import ValidationError

A, B, C, D = (Var(x) for x in "ABCD")
SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "academic_core" / "domain" / "digital"


# -- generador aleatorio con semilla --------------------------------------------------

def rand_expr(rng: random.Random, names: str, depth: int) -> BoolExpr:
    if depth == 0 or rng.random() < 0.25:
        return Const(rng.randint(0, 1)) if rng.random() < 0.08 else Var(rng.choice(names))
    k = rng.choice(["not", "and", "or", "xor", "xnor", "nand", "nor", "imp", "iff"])
    def sub():
        return rand_expr(rng, names, depth - 1)
    if k == "not":
        return Not(sub())
    if k in ("imp", "iff"):
        return (Implies if k == "imp" else Iff)(sub(), sub())
    cls = {"and": And, "or": Or, "xor": Xor, "xnor": Xnor, "nand": Nand, "nor": Nor}[k]
    return cls(*(sub() for _ in range(rng.randint(2, 3))))


def corpus(seed: int, count: int, names: str = "ABCD", depth: int = 4) -> list[BoolExpr]:
    rng = random.Random(seed)
    return [rand_expr(rng, names, depth) for _ in range(count)]


# -- oráculo 2: eval de Python ---------------------------------------------------------

def py_text(e: BoolExpr) -> str:
    t = type(e)
    if t is Const:
        return str(e.value)
    if t is Var:
        return f"v[{e.name!r}]"
    if t is Not:
        return f"(1 ^ {py_text(e.arg)})"
    xs = [py_text(a) for a in e.args]
    if t is And:
        return "(" + " & ".join(xs) + ")"
    if t is Or:
        return "(" + " | ".join(xs) + ")"
    if t is Xor:
        return "(" + " ^ ".join(xs) + ")"
    if t is Xnor:
        return "(1 ^ " + " ^ ".join(xs) + ")"
    if t is Nand:
        return "(1 ^ (" + " & ".join(xs) + "))"
    if t is Nor:
        return "(1 ^ (" + " | ".join(xs) + "))"
    if t is Implies:
        return f"((1 ^ {xs[0]}) | {xs[1]})"
    if t is Iff:
        return f"(1 ^ {xs[0]} ^ {xs[1]})"
    raise AssertionError(t)


def py_minterms(e: BoolExpr, names) -> tuple[int, ...]:
    code = compile(py_text(e), "<oráculo>", "eval")
    n = len(names)
    out = []
    for i in range(1 << n):
        v = {x: (i >> (n - 1 - k)) & 1 for k, x in enumerate(names)}
        if eval(code, {"__builtins__": {}}, {"v": v}):
            out.append(i)
    return tuple(out)


# -- oráculo 3: motor certificado F8-Q -------------------------------------------------

_KIND = {And: GateKind.AND, Or: GateKind.OR, Xor: GateKind.XOR, Xnor: GateKind.XNOR,
         Nand: GateKind.NAND, Nor: GateKind.NOR}


def _gate_net(c: DigitalCircuit, node: BoolExpr, counter: list[int]) -> str:
    """Añade a ``c`` las puertas de ``node`` y devuelve la red de su salida."""
    t = type(node)
    if t is Var:
        return f"in_{node.name}"
    if t is Const:
        return f"k{node.value}"
    counter[0] += 1
    out_net = f"g{counter[0]}"
    if t is Not:
        ins, kind = (_gate_net(c, node.arg, counter),), GateKind.NOT
    elif t is Implies:
        na = _gate_net(c, Not(node.args[0]), counter)
        ins, kind = (na, _gate_net(c, node.args[1], counter)), GateKind.OR
    elif t is Iff:
        ins, kind = tuple(_gate_net(c, a, counter) for a in node.args), GateKind.XNOR
    else:
        ins, kind = tuple(_gate_net(c, a, counter) for a in node.args), _KIND[t]
    c.add_net(out_net, LogicState.LOW)
    c.add_component(DigitalComponent(f"c_{out_net}", kind, ins, out_net))
    return out_net


def f8q_minterms(e: BoolExpr, names) -> tuple[int, ...]:
    """Construye el circuito de puertas de ``e`` y lo simula con el motor F8-Q, fila a fila."""
    n = len(names)
    out = []
    for i in range(1 << n):
        c = DigitalCircuit()
        bits = {x: (i >> (n - 1 - k)) & 1 for k, x in enumerate(names)}
        for x, b in bits.items():
            c.add_net(f"in_{x}", LogicState.HIGH if b else LogicState.LOW)
        c.add_net("k0", LogicState.LOW)
        c.add_net("k1", LogicState.HIGH)
        top = _gate_net(c, e, [0])
        DigitalSimulator(c).run()
        if c.state(top) == LogicState.HIGH:
            out.append(i)
    return tuple(out)


# =====================================================================================
# 1. Representación (§4.1)
# =====================================================================================

def test_and_or_xor_aplanan_y_ordenan():
    assert And(A, And(B, C)) == And(C, B, A) == And(And(A, B), C)
    assert hash(Or(A, Or(B, C))) == hash(Or(C, A, B))
    assert Xor(A, Xor(B, C)) == Xor(C, B, A)
    assert And(A, B).args == (A, B)


def test_xnor_nand_nor_ordenan_sin_aplanar():
    assert Xnor(B, A) == Xnor(A, B)
    assert Xnor(Xnor(A, B), C) != Xnor(A, B, C)
    assert Nand(Nand(A, B), C) != Nand(A, B, C)
    assert Implies(A, B) != Implies(B, A)


def test_no_se_simplifica_al_construir():
    assert And(A, A).args == (A, A)              # idempotencia: es una ley de DL-1
    assert Or(A, Const(0)).args == (Const(0), A)  # identidad: también
    assert Not(Not(A)) != A


def test_inmutable_y_validaciones():
    with pytest.raises(AttributeError):
        A.name = "B"
    for bad in ("AB", "1", "", "A_", "A12345", "ä"):
        with pytest.raises(ValidationError):
            Var(bad)
    for bad in (2, True, "1"):
        with pytest.raises(ValidationError):
            Const(bad)
    with pytest.raises(ValidationError):
        And(A)
    with pytest.raises(ValidationError):
        Implies(A, B, C)
    with pytest.raises(ValidationError):
        Not("A")


def test_profundidad_maxima_al_construir_no_desborda_la_pila():
    e = A
    with pytest.raises(ValidationError, match="profundidad"):
        for _ in range(10_000):
            e = Not(e)


def test_variables_en_orden_natural():
    e = parse_expr("x10 + x2 + B + a + A")
    assert variables(e) == ("A", "B", "a", "x2", "x10")


def test_evaluate_rechaza_valores_no_binarios_y_variables_sin_valor():
    with pytest.raises(ValidationError):
        evaluate(And(A, B), {"A": 1, "B": 2})
    with pytest.raises(ValidationError, match="falta el valor"):
        evaluate(And(A, B), {"A": 1})


# =====================================================================================
# 2. Lector: notaciones de §4.2
# =====================================================================================

@pytest.mark.parametrize("text", ["A'", "A’", "A′", "!A", "~A", "¬A", "NOT A", "not A",
                                  "Ā", "Ā", "A̅", "NOT(A)"])
def test_notaciones_de_not(text):
    assert parse_expr(text) == Not(A)


@pytest.mark.parametrize("text", ["A·B", "A⋅B", "A∙B", "A*B", "A&B", "AB", "A B", "A AND B",
                                  "A and B", "A∧B", "AND(A,B)", "B·A"])
def test_notaciones_de_and(text):
    assert parse_expr(text) == And(A, B)


@pytest.mark.parametrize("text", ["A+B", "A|B", "A OR B", "A or B", "A∨B", "OR(A, B)"])
def test_notaciones_de_or(text):
    assert parse_expr(text) == Or(A, B)


@pytest.mark.parametrize("text", ["A⊕B", "A^B", "A XOR B", "XOR(A,B)"])
def test_notaciones_de_xor(text):
    assert parse_expr(text) == Xor(A, B)


@pytest.mark.parametrize("text,expected", [
    ("A⊙B", Xnor(A, B)), ("A XNOR B", Xnor(A, B)), ("XNOR(A,B,C)", Xnor(A, B, C)),
    ("NAND(A,B,C)", Nand(A, B, C)), ("NOR(A,B)", Nor(A, B)),
    ("A→B", Implies(A, B)), ("A->B", Implies(A, B)), ("A=>B", Implies(A, B)),
    ("A IMPLIES B", Implies(A, B)), ("A↔B", Iff(A, B)), ("A<->B", Iff(A, B)),
    ("A<=>B", Iff(A, B)), ("A IFF B", Iff(A, B)), ("IMPLIES(A,B)", Implies(A, B)),
])
def test_otras_notaciones(text, expected):
    assert parse_expr(text) == expected


def test_constantes_y_agrupacion():
    assert parse_expr("0") == Const(0) and parse_expr("1'") == Not(Const(1))
    assert parse_expr("[A+B](C+D)") == And(Or(A, B), Or(C, D))
    assert parse_expr("A·1 + 0") == Or(And(A, Const(1)), Const(0))


def test_letras_constantes_solo_si_se_piden():
    assert parse_expr("V·A") == And(Var("V"), A)
    assert parse_expr("V·A + F", letras_constantes=True) == Or(And(Const(1), A), Const(0))
    assert parse_expr("H L", letras_constantes=True) == And(Const(1), Const(0))


@pytest.mark.parametrize("text,expected", [
    ("A + B·C", Or(A, And(B, C))),                 # AND > OR
    ("A ⊕ B·C", Xor(A, And(B, C))),                # AND > XOR
    ("A + B ⊕ C", Or(A, Xor(B, C))),               # XOR > OR
    ("A'B", And(Not(A), B)),                      # NOT > AND
    ("(AB)'", Not(And(A, B))),
    ("A → B + C", Implies(A, Or(B, C))),           # OR > →
    ("A → B → C", Implies(A, Implies(B, C))),       # → asocia a la derecha
    ("A ↔ B → C", Iff(A, Implies(B, C))),           # → > ↔
    ("A ⊕ B ⊙ C", Xnor(Xor(A, B), C)),             # izquierda a derecha
    ("A''", Not(Not(A))),
    ("!!A", Not(Not(A))),
])
def test_precedencia(text, expected):
    assert parse_expr(text) == expected


def test_yuxtaposicion_y_subindices():
    assert parse_expr("ABC") == And(A, B, C)
    assert parse_expr("A1B") == And(Var("A1"), B)
    assert parse_expr("x_1x_2'") == And(Var("x_1"), Not(Var("x_2")))
    assert parse_expr("A(B+C)") == And(A, Or(B, C))
    assert parse_expr("(A)(B)") == And(A, B)
    assert parse_expr("A¬B") == And(A, Not(B))
    assert parse_expr("A̅B̅") == And(Not(A), Not(B))       # barra por letra, no larga
    # Un tramo que coincide con palabra clave es operador; si no, son variables.
    assert parse_expr("NOTA") == And(*(Var(x) for x in "NOTA"))
    assert parse_expr("O R") == And(Var("O"), Var("R"))


# =====================================================================================
# 3. Lector: errores en español con posición (nunca una excepción cruda)
# =====================================================================================

@pytest.mark.parametrize("text,pos,fragment", [
    ("(A+B", 1, "falta cerrar el paréntesis abierto en la posición 1"),
    ("A·(B+(C", 6, "falta cerrar el paréntesis abierto en la posición 6"),
    ("A+", 2, "falta un operando después de «+»"),
    ("+A", 1, "falta un operando antes de «+» en la posición 1"),
    ("A++B", 3, "falta un operando antes de «+» en la posición 3"),
    ("A+B)", 4, "sobra el «)» de la posición 4"),
    ("(A]", 3, "no cierra el «(» de la posición 1"),
    ("A % B", 3, "carácter no reconocido «%»"),
    ("", None, "la expresión está vacía"),
    ("   ", None, "la expresión está vacía"),
    ("()", 1, "paréntesis vacío"),
    ("A = B", 3, "«=» solo se admite en la cabecera"),
    ("A NAND B", 3, "NAND(A, B)"),
    ("A12345", 2, "subíndice no válido"),
    ("2A", 1, "las constantes son 0 y 1"),
    ("A'' '", None, None),  # válido: tres negaciones
    ("NAND(A)", 1, "NAND necesita al menos 2"),
    ("IMPLIES(A,B,C)", 1, "IMPLIES necesita 2"),
    ("A,B", 2, "sobra «,» en la posición 2"),
    ("̄A", 1, "la barra de negación debe ir sobre una letra"),
    ("A ∧", 3, "falta un operando después de «∧»"),
])
def test_errores_con_posicion(text, pos, fragment):
    if fragment is None:
        parse_expr(text)
        return
    with pytest.raises(BoolParseError) as info:
        parse_expr(text)
    assert fragment in info.value.mensaje
    assert info.value.posicion == pos
    assert isinstance(info.value, ValidationError) and info.value.code == "AC-VAL-001"


def test_mensajes_sin_ingles():
    english = ("expected", "missing", "unexpected", "invalid", "error at", "token")
    for text in ("(A+B", "A+", "+A", "A+B)", "(A]", "A%", "", "()", "NAND(A)"):
        with pytest.raises(BoolParseError) as info:
            parse_expr(text)
        assert not any(w in info.value.mensaje.lower() for w in english), info.value.mensaje


def test_entradas_hostiles_fallan_con_error_seguro():
    with pytest.raises(BoolParseError, match="demasiado larga"):
        parse_expr("A+" * (MAX_TEXT // 2) + "A")
    with pytest.raises(BoolParseError, match="anida demasiado"):
        parse_expr("(" * (MAX_DEPTH + 1) + "A" + ")" * (MAX_DEPTH + 1))
    with pytest.raises(BoolParseError, match="anida demasiado"):
        parse_expr("!" * (MAX_DEPTH + 1) + "A")
    with pytest.raises(BoolParseError, match="anida demasiado"):
        parse_expr("A→" * (MAX_DEPTH + 1) + "A")
    parse_expr("(" * (MAX_DEPTH - 1) + "A" + ")" * (MAX_DEPTH - 1))  # justo por debajo
    with pytest.raises(BoolParseError):
        parse_expr(None)  # type: ignore[arg-type]
    # Postfijos encadenados no son anidamiento del lector, pero sí del árbol:
    with pytest.raises(BoolParseError, match="profundidad máxima"):
        parse_expr("A" + "'" * 1000)


def test_fuzz_solo_lanza_boolparseerror():
    """Texto aleatorio con el alfabeto del lector: o expresión o BoolParseError."""
    alphabet = list("ABCabc01()[]+*·'!~¬⊕^|&, ") + ["AND", "OR", "NOT", "NAND", "->", "<->", "Σ"]
    rng = random.Random(20261127)
    ok = bad = 0
    for _ in range(3000):
        text = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 25)))
        try:
            e = parse_expr(text)
            assert parse_expr(to_text(e)) == e
            ok += 1
        except BoolParseError as exc:
            assert exc.mensaje
            bad += 1
    assert ok > 50 and bad > 50  # el fuzz ejercita los dos caminos


# =====================================================================================
# 4. Ida y vuelta texto ↔ árbol (propiedad, semilla fija)
# =====================================================================================

@pytest.mark.parametrize("style", ["unicode", "ascii"])
@pytest.mark.parametrize("compact", [True, False])
def test_parse_de_to_text_es_identidad(style, compact):
    for e in corpus(seed=7, count=400, names="ABCDNORTx", depth=4):
        txt = to_text(e, style=style, compact=compact)
        assert parse_expr(txt) == e, (txt, e)


def test_to_text_no_genera_palabras_clave_por_yuxtaposicion():
    for letters in ("NOT", "OR", "NOR", "XOR", "IFF"):
        e = And(*(Var(x) for x in letters)) if len(set(letters)) == len(letters) else None
        if e is None:
            continue
        assert parse_expr(to_text(e)) == e
    assert to_text(And(Var("O"), Var("R"))) == "O·R"
    assert to_text(And(Var("O"), Not(Var("R")))) == "O·R'"


def test_to_text_ejemplos():
    assert to_text(parse_expr("A'B + AB'")) == "A'B + AB'"
    assert to_text(parse_expr("(A+B)'·C")) == "C·(A + B)'"
    assert to_text(Xnor(A, B, C)) == "XNOR(A, B, C)"
    assert to_text(parse_expr("A→B→C"), style="ascii") == "A -> (B -> C)"
    with pytest.raises(ValidationError):
        to_text(A, style="latex")


# =====================================================================================
# 5. Tabla de verdad frente a oráculos independientes
# =====================================================================================

def test_tabla_coincide_con_evaluacion_recursiva_y_eval_de_python():
    for e in corpus(seed=11, count=300, names="ABCDE", depth=5):
        names = variables(e)
        tt = truth_table(e, names)
        rec = tuple(i for i in range(1 << len(names))
                    if evaluate(e, dict(zip(names, tt.bits(i)))))
        assert tt.minterms() == rec == py_minterms(e, names), to_text(e)


def test_tabla_coincide_con_el_motor_certificado_f8q():
    count = 0
    for e in corpus(seed=13, count=60, names="ABCD", depth=3):
        names = variables(e)
        assert truth_table(e, names).minterms() == f8q_minterms(e, names), to_text(e)
        count += 1
    assert count == 60


def test_convenio_de_filas_msb_a_la_izquierda():
    tt = truth_table(parse_expr("A B' C"), ("A", "B", "C"))
    assert tt.minterms() == (5,) and tt.bits(5) == (1, 0, 1)
    assert truth_table(A, ("A", "B", "C")).minterms() == (4, 5, 6, 7)
    assert truth_table(C, ("A", "B", "C")).minterms() == (1, 3, 5, 7)


def test_column_mask_por_definicion():
    for n in range(9):
        for k in range(n):
            m = column_mask(n, k)
            assert m == sum(1 << i for i in range(1 << n) if (i >> (n - 1 - k)) & 1)


def test_orden_gray():
    assert gray_order(3) == (0, 1, 3, 2, 6, 7, 5, 4)
    for n in range(1, 11):
        g = gray_order(n)
        assert sorted(g) == list(range(1 << n))
        assert all((g[i] ^ g[i + 1]).bit_count() == 1 for i in range(len(g) - 1))
    tt = truth_table(Xor(A, B))
    assert [r[0] for r in tt.rows("gray")] == [0, 1, 3, 2]
    with pytest.raises(ValidationError):
        list(tt.rows("decimal"))


def test_variables_extra_y_orden_explicito():
    tt = truth_table(A, ("B", "A"))
    assert tt.minterms() == (1, 3)
    with pytest.raises(ValidationError, match="no está entre las columnas"):
        truth_table(And(A, C), ("A", "B"))
    with pytest.raises(ValidationError, match="repetida"):
        truth_table(A, ("A", "A"))


def test_tope_de_20_variables():
    names = [f"x{i}" for i in range(MAX_VARIABLES)]
    t0 = time.perf_counter()
    tt = truth_table(Xor(*(Var(x) for x in names)), names)
    elapsed = time.perf_counter() - t0
    assert tt.size == 1 << 20
    assert tt.ones[0].bit_count() == 1 << 19           # paridad: la mitad de las filas
    assert tt.value(0) == 0 and tt.value((1 << 20) - 1) == 0 and tt.value(1) == 1
    assert elapsed < 30  # holgado: solo detecta un cambio de complejidad
    with pytest.raises(ValidationError, match="máximo 20"):
        truth_table(Var("x0"), names + ["x20"])


def test_salidas_multiples_y_columnas_intermedias():
    tt = truth_table({"S": Xor(A, B), "C": And(A, B)}, ("A", "B"))
    assert tt.minterms("S") == (1, 2) and tt.minterms("C") == (3,)
    assert [r[2] for r in tt.rows()] == [(0, 0), (1, 0), (1, 0), (0, 1)]
    with pytest.raises(ValidationError, match="varias salidas"):
        tt.minterms()
    cols = intermediate_columns(parse_expr("(A+B)·C'"))
    assert cols == (("C'", (0, 2, 4, 6)), ("A + B", (2, 3, 4, 5, 6, 7)),
                    ("C'·(A + B)", (2, 4, 6)))


def test_indiferentes_y_tabla_desde_indices():
    tt = truth_table_from_indices("ABC", (1, 3), (5, 7))
    assert tt.minterms() == (1, 3) and tt.dont_cares() == (5, 7)
    assert tt.maxterms() == (0, 2, 4, 6)
    assert tt.value(5) is None and tt.value(1) == 1 and tt.value(0) == 0
    assert "| 5 | 1 | 0 | 1 | X |" in tt.to_markdown()
    for bad in ((8,), (1, 1), (-1,)):
        with pytest.raises(ValidationError):
            truth_table_from_indices("ABC", bad)
    with pytest.raises(ValidationError):
        truth_table_from_indices("ABC", (1,), (1,))


def test_digest_determinista_y_sensible():
    e = parse_expr("A'B + AB'")
    assert truth_table(e).digest() == truth_table(parse_expr("A ⊕ B")).digest()
    assert truth_table(e).digest() != truth_table(parse_expr("A ⊙ B")).digest()
    assert truth_table(e, ("B", "A")).digest() != truth_table(e).digest()  # otro orden
    assert len(truth_table(e).digest()) == 64


# =====================================================================================
# 6. Formas canónicas (§5.2)
# =====================================================================================

def test_minterm_y_maxterm_por_definicion_e_identidad_m_igual_M_negado():
    for n in range(1, 5):
        names = "ABCD"[:n]
        for i in range(1 << n):
            m, M = minterm(i, names), maxterm(i, names)
            rows_m = [r for r in range(1 << n) if evaluate(m, dict(zip(names, _bits(r, n))))]
            rows_M = [r for r in range(1 << n) if not evaluate(M, dict(zip(names, _bits(r, n))))]
            assert rows_m == [i] and rows_M == [i]
            assert truth_table(m, names).same_function(truth_table(Not(M), names))


def _bits(r, n):
    return tuple((r >> (n - 1 - k)) & 1 for k in range(n))


def test_canonicas_equivalen_a_la_expresion():
    for e in corpus(seed=17, count=200, names="ABCD", depth=4):
        names = variables(e)
        tt = truth_table(e, names)
        for canon in (sop_canonica(tt), pos_canonica(tt)):
            got = tuple(i for i in range(1 << len(names))
                        if evaluate(canon, dict(zip(names, _bits(i, len(names))))))
            assert got == tt.minterms()


def test_canonicas_casos_limite():
    assert sop_canonica(truth_table_from_indices("AB", ())) == Const(0)
    assert pos_canonica(truth_table_from_indices("AB", (0, 1, 2, 3))) == Const(1)
    assert sop_canonica(truth_table_from_indices("A", (1,))) == A
    assert to_text(pos_canonica(truth_table(Xor(A, B)))) == "(A' + B')·(A + B)"


def test_textos_sigma_pi_y_complemento():
    assert sigma_texto((1, 3), (5, 7)) == "Σm(1,3) + d(5,7)"
    assert pi_texto((0, 2)) == "ΠM(0,2)"
    assert sigma_a_pi((1, 3), 3, (5, 7)) == (0, 2, 4, 6)
    with pytest.raises(ValidationError):
        sigma_a_pi((1,), 2, (1,))
    with pytest.raises(ValidationError):
        sigma_a_pi((9,), 3)


def test_parse_function_sigma_pi_y_cabecera():
    f = parse_function("F(A,B,C) = Σm(1,3,5,7)")
    assert (f.nombre, f.variables, f.unos, f.forma) == ("F", ("A", "B", "C"), (1, 3, 5, 7), "sigma")
    g = parse_function("F(A,B,C)=ΠM(0,2,4,6)")
    assert g.unos == f.unos and g.forma == "pi"
    h = parse_function("Σm(1,3)+d(5,7)")
    assert h.variables == ("A", "B", "C") and h.indiferentes == (5, 7) and h.avisos
    assert h.ceros == (0, 2, 4, 6)
    assert parse_function("F(A,B,C)=ΠM(0,2)·d(4)").unos == (1, 3, 5, 6, 7)
    assert parse_function("∑(0)").variables == ("A",)
    assert parse_function("F(A,B,C) = A'B + C").unos == (1, 2, 3, 5, 7)
    assert parse_function("A'B").unos == (1,)
    assert parse_function("G(x,y)=Σm(3)").table().minterms("G") == (3,)


@pytest.mark.parametrize("text,fragment", [
    ("F(A,B)=Σm(4)", "no existe con 2 variable"),
    ("Σm(1,1)", "repetido"),
    ("Σm(1,3)+d(3)", "a la vez"),
    ("Σm(1,,3)", "hueco"),
    ("F(A,A)=A", "repetida"),
    ("F(A,B)=A+C", "la variable C no está en la cabecera"),
    ("F(AB)=A", "variables válidas"),
    ("Σm(1) + x", "solo se admite"),
    ("F(A,B) = A +", "falta un operando"),
])
def test_parse_function_errores(text, fragment):
    with pytest.raises(BoolParseError, match=fragment):
        parse_function(text)


def test_parse_function_ajusta_la_posicion_del_error_al_texto_completo():
    with pytest.raises(BoolParseError) as info:
        parse_function("F(A,B) = (A+B")
    assert info.value.posicion == 10 and "posición 10" in info.value.mensaje


def test_tabla_a_funcion_pasos():
    pasos = tabla_a_funcion_pasos(truth_table(parse_expr("A'B + AB'")))
    assert [p.texto for p in pasos] == [
        "Filas con F = 1: 1, 2",
        "Fila 1 = 01 → m1 (0 = variable negada, 1 = sin negar): A'B",
        "Fila 2 = 10 → m2 (0 = variable negada, 1 = sin negar): AB'",
        "F = Σm(1,2), suma de los minitérminos: A'B + AB'",
    ]
    con_x = tabla_a_funcion_pasos(truth_table_from_indices("AB", (1,), (3,)))
    assert "indiferentes: 3, se toman como 0" in con_x[0].texto


def test_expandir_a_canonica_pasos_dorados():
    final, pasos = expandir_a_canonica(parse_expr("A + B'C"))
    assert [p.texto for p in pasos] == [
        "Expresión de partida (suma de productos): A + B'C",
        ("Cada término se multiplica por (X + X') = 1 por cada variable X que le falta: "
         "A·(B' + B)·(C' + C) + B'·C·(A' + A)"),
        ("Se aplica la distributiva: cada término queda como suma de minitérminos: "
         "A'B'C + AB'C' + AB'C + AB'C + ABC' + ABC"),
        ("Se quitan los minitérminos repetidos (X + X = X): m5: "
         "A'B'C + AB'C' + AB'C + ABC' + ABC"),
        "Forma canónica Σm(1,4,5,6,7): A'B'C + AB'C' + AB'C + ABC' + ABC",
    ]
    assert final == sop_canonica(truth_table(parse_expr("A + B'C")))


def test_expandir_a_canonica_casos_especiales():
    _, p = expandir_a_canonica(parse_expr("AA'B + AB + B A"))
    assert "contiene una variable y su negación" in p[1].descripcion
    assert "literal repetido" not in p[1].descripcion
    _, p = expandir_a_canonica(parse_expr("AAB + C"))
    assert "literal repetido" in p[1].descripcion
    _, p = expandir_a_canonica(parse_expr("(A+B)C"))
    # desde el cierre de 2026-11-28 se lleva a suma de productos con las leyes de DL-1
    assert p[1].descripcion.startswith("Distributiva") and not any(
        "tabla de verdad" in x.descripcion for x in p)
    _, p = expandir_a_canonica(Const(1), ("A",))
    assert to_text(p[0].expr) == "A' + A"
    final, p = expandir_a_canonica(parse_expr("ABC + A'B'C'"))
    assert final == parse_expr("ABC + A'B'C'") and len(p) == 2  # ya canónica
    with pytest.raises(ValidationError):
        expandir_a_canonica(And(A, C), ("A", "B"))


def test_expandir_a_canonica_propiedad():
    rng = random.Random(23)
    for _ in range(150):
        terms = []
        for _ in range(rng.randint(1, 4)):
            lits = [Var(x) if rng.random() < 0.5 else Not(Var(x))
                    for x in rng.sample("ABCD", rng.randint(1, 4))]
            terms.append(lits[0] if len(lits) == 1 else And(*lits))
        e = terms[0] if len(terms) == 1 else Or(*terms)
        final, pasos = expandir_a_canonica(e, "ABCD")
        assert final == sop_canonica(truth_table(e, "ABCD"))
        assert all(p.expr is not None for p in pasos)


def test_la_verificacion_de_pasos_falla_cerrada():
    ref = truth_table(Xor(A, B))
    with pytest.raises(StepVerificationError):
        _verified([Paso("paso falso", And(A, B))], ref)
    with pytest.raises(StepVerificationError):
        _verified([Paso("minitérmino falso", And(A, B), fila=1)], ref)
    _verified([Paso("bien", parse_expr("A'B + AB'"))], ref)


# =====================================================================================
# 7. Ejemplos de libro (§18 «doradas»): esperado = definición aritmética, no tabla copiada
# =====================================================================================

def _from_arith(names, fn):
    n = len(names)
    return tuple(i for i in range(1 << n) if fn(*_bits(i, n)))


def test_semisumador_y_sumador_completo():
    s = parse_expr("A ⊕ B")
    c = parse_expr("AB")
    assert truth_table(s, "AB").minterms() == _from_arith("AB", lambda a, b: (a + b) % 2)
    assert truth_table(c, "AB").minterms() == _from_arith("AB", lambda a, b: (a + b) // 2)
    fs = parse_expr("A ⊕ B ⊕ C")
    fc = parse_expr("AB + AC + BC")
    assert truth_table(fs, "ABC").minterms() == _from_arith("ABC", lambda a, b, ci: (a + b + ci) % 2)
    assert truth_table(fc, "ABC").minterms() == _from_arith("ABC", lambda a, b, ci: (a + b + ci) // 2)
    assert sigma_texto(truth_table(fs, "ABC").minterms()) == "Σm(1,2,4,7)"
    assert sigma_texto(truth_table(fc, "ABC").minterms()) == "Σm(3,5,6,7)"


def test_multiplexor_2_a_1_y_decodificador_2_a_4():
    mux = parse_expr("S'A + SB")
    assert truth_table(mux, "SAB").minterms() == _from_arith("SAB", lambda s, a, b: b if s else a)
    for k in range(4):
        e = minterm(k, ("S", "T"))
        assert truth_table(e, "ST").minterms() == _from_arith("ST", lambda s, t, k=k: 2 * s + t == k)


# =====================================================================================
# 8. Arquitectura y aritmética exacta
# =====================================================================================

def test_paquete_digital_puro_y_sin_float():
    files = list(SRC.rglob("*.py"))
    assert len(files) >= 6
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant):
                assert not isinstance(node.value, float), f"{f.name}: literal float"
            if isinstance(node, ast.Name):
                assert node.id != "float", f"{f.name}: usa float"
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                mod = node.module if isinstance(node, ast.ImportFrom) else node.names[0].name
                assert not (mod or "").startswith(("academic_core.application",
                                                   "academic_core.ui", "PySide6")), f.name
