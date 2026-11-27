"""DL-0 y DL-1, regla 11 de AGENTS.md: el motor resuelve ejercicios con solución oficial.

Fuente: MIT OpenCourseWare 6.004 *Computation Structures*, primavera 2009,
soluciones de los tutoriales 3 (CMOS), 4 (puertas y lógica de Boole) y 5
(síntesis combinacional). Huellas SHA-256 y forma de descargarlas en
``docs/labs/DIGITAL_VALIDACION_OFICIAL.md``; los PDF no se versionan.

Cómo se transcribe:
- Datos del enunciado (tablas de verdad) y respuestas oficiales: tal cual, con
  la barra de negación del PDF escrita como ``'`` y ``*`` como AND (notación
  que el lector acepta). Las barras se leyeron sobre la página renderizada.
- Esquemas de puertas: se escriben como expresión en forma de función
  (``NAND(..)``, ``AND(..)``) según la lectura del dibujo. Esa lectura es
  nuestra, no oficial; un error de lectura daría una discrepancia, no un
  acierto falso, porque la respuesta oficial no se usa para construirla.

Qué hace el motor (entradas públicas): ``parse_expr``, ``truth_table``,
``truth_table_from_indices``, ``sop_canonica`` y, en DL-1, ``simplify.simplificar``. La respuesta oficial se lee
con ``parse_expr`` y además se evalúa con un oráculo de Python escrito aquí,
para que un fallo del lector no pueda dar por buena una discrepancia.

Tolerancia: ninguna (resultados booleanos exactos).
Lo que esto NO demuestra: corrección general. Valida solo estos ejercicios.
"""

from __future__ import annotations

import pathlib
import re

import pytest

from academic_core.domain.digital.boolean import (
    BoolExpr,
    parse_expr,
    sop_canonica,
    truth_table,
    truth_table_from_indices,
)

CATALOGO = pathlib.Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_VALIDACION_OFICIAL.md"
T03 = "MIT 6.004 S09, tutorial 3 (CMOS) sol."
T04 = "MIT 6.004 S09, tutorial 4 (Gates and Boolean logic) sol."
T05 = "MIT 6.004 S09, tutorial 5 (Synthesis of combinational logic) sol."


def table_rows(values: str) -> tuple[int, ...]:
    """'1101' (filas 0..n en binario natural, como en el enunciado) → minitérminos."""
    return tuple(i for i, ch in enumerate(values) if ch == "1")


# -- oráculo independiente del lector: tokens de la notación oficial → Python -----------

def py_minterms(official: str, names: tuple[str, ...]) -> tuple[int, ...]:
    """Evalúa una expresión en notación oficial (``*``, ``+``, ``'``, paréntesis) con Python."""
    src = official.replace(" ", "")
    out, i = [], 0
    while i < len(src):
        ch = src[i]
        if ch.isalpha():
            j = i + 1
            while j < len(src) and src[j].isdigit():
                j += 1
            out.append(f"v[{src[i:j]!r}]")
            i = j
        elif ch == "'":
            # niega el operando anterior: variable o paréntesis cerrado
            if out[-1] == ")":
                depth, k = 0, len(out) - 1
                while True:
                    depth += out[k] == ")"
                    depth -= out[k] == "("
                    if depth == 0:
                        break
                    k -= 1
                out[k:] = ["(1^", *out[k:], ")"]
            else:
                out[-1] = f"(1^{out[-1]})"
            i += 1
        else:
            out.append({"*": "&", "+": "|", "(": "(", ")": ")"}[ch])
            i += 1
    code = compile("".join(out), "<oficial>", "eval")
    n = len(names)
    return tuple(r for r in range(1 << n)
                 if eval(code, {"__builtins__": {}},
                         {"v": {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)}}))


def official_minterms(official: str, names) -> tuple[int, ...]:
    by_engine = truth_table(parse_expr(official), names).minterms()
    by_python = py_minterms(official, tuple(names))
    assert by_engine == by_python, f"el lector y el oráculo discrepan sobre «{official}»"
    return by_engine


# =====================================================================================
# Casos con soporte en DL-0
# =====================================================================================

# (id, fuente, variables, tabla del enunciado, respuesta oficial canónica)
CANONICAS = [
    ("T04-P1B", f"{T04} P1.B", "AB", "1101", "A'*B' + A'*B + A*B"),
    ("T04-P2E-F", f"{T04} P2.E (F)", "ABC", "10001101",
     "A'*B'*C' + A*B'*C' + A*B'*C + A*B*C"),
    ("T04-P2E-G", f"{T04} P2.E (G)", "ABC", "00010111",
     "A'*B*C + A*B'*C + A*B*C' + A*B*C"),
    ("T04-P3B-P1", f"{T04} P3.B (P1)", "ABC", "00111111",
     "A'*B*C' + A'*B*C + A*B'*C' + A*B'*C + A*B*C' + A*B*C"),
    ("T04-P3B-P0", f"{T04} P3.B (P0)", "ABC", "01001111",
     "A'*B'*C + A*B'*C' + A*B'*C + A*B*C' + A*B*C"),
    ("T05-P1A", f"{T05} P1.A", "ABC", "10011101",
     "A'*B'*C' + A'*B*C + A*B'*C' + A*B'*C + A*B*C"),
]


@pytest.mark.parametrize("cid,src,names,rows,official", CANONICAS, ids=[c[0] for c in CANONICAS])
def test_tabla_del_enunciado_a_sop_canonica(cid, src, names, rows, official):
    table = truth_table_from_indices(tuple(names), table_rows(rows))
    engine = sop_canonica(table)
    # Igualdad estructural: la SOP canónica es única salvo orden, que el árbol normaliza.
    assert engine == parse_expr(official), f"{cid}: motor {engine!r} ≠ oficial «{official}»"
    assert official_minterms(official, tuple(names)) == table.minterms()


# Simplificaciones oficiales que acompañan a P3.B: se comprueba la equivalencia con la
# canónica del motor (producir la forma simplificada es DL-2 y no se reclama).
EQUIV_P3B = [("T04-P3B-P1", "A + B"), ("T04-P3B-P0", "A + B'*C")]


@pytest.mark.parametrize("cid,official", EQUIV_P3B, ids=[c[0] for c in EQUIV_P3B])
def test_p3b_simplificada_oficial_equivale_a_la_canonica_del_motor(cid, official):
    rows = {c[0]: c[3] for c in CANONICAS}[cid]
    engine = sop_canonica(truth_table_from_indices(("A", "B", "C"), table_rows(rows)))
    assert truth_table(engine, "ABC").minterms() == official_minterms(official, ("A", "B", "C"))


# (id, fuente, variables, esquema leído del dibujo como expresión, tabla oficial)
TABLAS = [
    ("T04-P1A", f"{T04} P1.A", "AB",
     "NAND(NOR(NOR(A, B'), AND(A, B)), OR(A, B))", "1101"),
    ("T05-P1C", f"{T05} P1.C (MUX 4:1, selección A,B; datos C', C, 1, C)", "ABC",
     "A'*B'*C' + A'*B*C + A*B'*1 + A*B*C", "10011101"),
]


@pytest.mark.parametrize("cid,src,names,circuit,rows", TABLAS, ids=[c[0] for c in TABLAS])
def test_esquema_a_tabla_de_verdad(cid, src, names, circuit, rows):
    assert truth_table(parse_expr(circuit), tuple(names)).minterms() == table_rows(rows), cid


# Circuito X (multiplicador 2×2): tabla oficial de 16 filas, columnas P8 P4 P2 P1,
# entradas A2 A1 B2 B1.
CIRCUITO_X = {
    "P1": "AND(A1, B1)",
    "P2": "XOR(AND(B1, A2), AND(B2, A1))",
    "P4": "XOR(AND(A2, B2), AND(AND(B1, A2), AND(B2, A1)))",
    "P8": "AND(AND(B1, A2), AND(B2, A1))",
}
TABLA_X = ["0000", "0000", "0000", "0000", "0000", "0001", "0010", "0011",
           "0000", "0010", "0100", "0110", "0000", "0011", "0110", "1001"]  # P8 P4 P2 P1
ORDEN_X = ("A2", "A1", "B2", "B1")
EXPR_X = {  # respuestas oficiales de P6.A (formas SOP)
    "P8": "A2*A1*B2*B1",
    "P4": "A2*B2*B1' + A2*A1'*B2",
    "P2": "A2*B2'*B1 + A2*A1'*B1 + A1*B2*B1' + A2'*A1*B2",
    "P1": "A1*B1",
}


def test_t04_p6a_circuito_x_tabla_oficial():
    tt = truth_table({k: parse_expr(v) for k, v in CIRCUITO_X.items()}, ORDEN_X)
    for col, out in enumerate(("P8", "P4", "P2", "P1")):
        oficial = tuple(r for r, fila in enumerate(TABLA_X) if fila[col] == "1")
        assert tt.minterms(out) == oficial, out


def test_t04_p6a_expresiones_oficiales_equivalen_al_circuito():
    tt = truth_table({k: parse_expr(v) for k, v in CIRCUITO_X.items()}, ORDEN_X)
    for out, official in EXPR_X.items():
        assert tt.minterms(out) == official_minterms(official, ORDEN_X), out


# (id, fuente, variables, entrada al motor, respuesta oficial) → equivalencia exacta
EQUIVALENTES = [
    ("T04-P2D-a", f"{T04} P2.D (a)", "ABC", "NAND(NAND(A', B), AND(B, C'))", "A'*B + B' + C"),
    ("T04-P2D-b", f"{T04} P2.D (b)", "ABC", "NAND(NAND(A', C), NAND(B', C))", "A'*C + B'*C"),
    ("T04-P2D-c", f"{T04} P2.D (c)", "ABC", "OR(NAND(A', C)', NAND(B, C')')", "A'*C + B*C'"),
    ("T04-P2D-d", f"{T04} P2.D (d)", "ABCD",
     "OR(AND(A', B), AND(A, C', D), AND(A, B', C))", "A'*B + A*C'*D + A*B'*C"),
    ("T04-P2D-e", f"{T04} P2.D (e)", "ABCD",
     "OR(AND(A', D'), OR(AND(B, C), AND(D', B)))", "A'*D' + B*C + B*D'"),
    ("T04-P4D", f"{T04} P4.D (tabla oficial A B | OUT = 1,0,1,0)", "AB",
     "Σ:1010", "B'"),
    ("T03-P2B", f"{T03} P2.B (desconexión PARALLEL(SERIES(A,D),SERIES(B,C)))", "ABCD",
     "NOT(OR(AND(A, D), AND(B, C)))", "A'*B' + A'*C' + B'*D' + C'*D'"),
    ("T03-P2B-POS", f"{T03} P2.B (forma producto)", "ABCD",
     "NOT(OR(AND(A, D), AND(B, C)))", "(A' + D')*(B' + C')"),
    ("T03-P3A", f"{T03} P3.A (desconexión SERIES(A,B) en paralelo con C)", "ABC",
     "NOT(OR(AND(A, B), C))", "A'*C' + B'*C'"),
    ("T03-P6B", f"{T03} P6.B (tabla oficial Y = 0,1,1,0)", "AB", "Σ:0110", "A*B' + A'*B"),
]


def _engine_minterms(entrada: str, names: tuple[str, ...]) -> tuple[int, ...]:
    if entrada.startswith("Σ:"):  # tabla oficial → canónica del motor → su tabla
        expr: BoolExpr = sop_canonica(truth_table_from_indices(names, table_rows(entrada[2:])))
        return truth_table(expr, names).minterms()
    return truth_table(parse_expr(entrada), names).minterms()


@pytest.mark.parametrize("cid,src,names,entrada,official", EQUIVALENTES,
                         ids=[c[0] for c in EQUIVALENTES])
def test_funcion_equivale_a_la_respuesta_oficial(cid, src, names, entrada, official):
    names = tuple(names)
    assert _engine_minterms(entrada, names) == official_minterms(official, names), cid


# =====================================================================================
# DL-1: simplificación algebraica con pasos (``simplify.simplificar``, objetivo SOP)
# =====================================================================================
# El motor parte del dato del enunciado (tabla → SOP canónica, o la expresión/red
# leída) y reduce con leyes verificadas. Se exige que el resultado sea **el mismo
# árbol** que la respuesta oficial. El motor no certifica que sea mínimo (DL-2):
# lo que se comprueba es que coincide con la respuesta mínima oficial.

# (id, fuente, variables, entrada al motor, respuesta oficial)
SIMPLIFICACION = [
    ("T05-P1B", f"{T05} P1.B", "ABC", "Σ:10011101", "B'*C' + A*B' + B*C"),
    ("T05-P1D", f"{T05} P1.D (NOT F)", "ABC", "Σ:01100010", "B*C' + A'*B'*C"),
    ("T05-P2A-A", f"{T05} P2.A (A)", "AB", "(A + B)'", "A'*B'"),
    ("T05-P2A-B", f"{T05} P2.A (B)", "ABC",
     "A*B*C + A'*B*C + A'*B'*C + A'*B*C' + A*B'*C + A*B*C'", "B + C"),
    ("T04-P6A-MIN-P4", f"{T04} P6.A (SOP mínima de P4)", ORDEN_X, "Σ:0000000000110010",
     "A2*B2*B1' + A2*A1'*B2"),
    ("T04-P6A-MIN-P2", f"{T04} P6.A (SOP mínima de P2)", ORDEN_X, "Σ:0000001101010110",
     "A2*B2'*B1 + A2*A1'*B1 + A1*B2*B1' + A2'*A1*B2"),
    ("T04-P3B-P1-SIMP", f"{T04} P3.B (P1 = A + B)", "ABC", "Σ:00111111", "A + B"),
    ("T04-P3B-P0-SIMP", f"{T04} P3.B (P0 = A + B'C)", "ABC", "Σ:01001111", "A + B'*C"),
    ("T03-P2B-SOP", f"{T03} P2.B (de la forma producto a la SOP)", "ABCD",
     "(A' + D')*(B' + C')", "A'*B' + A'*C' + B'*D' + C'*D'"),
    ("T03-P3A-SOP", f"{T03} P3.A", "ABC", "NOT(OR(AND(A, B), C))", "A'*C' + B'*C'"),
    ("T05-P4B", f"{T05} P4.B (red de desconexión A·(B+C) en paralelo con C·D)", "ABCD",
     "NOT(OR(AND(A, OR(B, C)), AND(C, D)))", "A'*C' + A'*D' + B'*C'"),
]


def _entrada_expr(entrada: str, names: tuple[str, ...]) -> BoolExpr:
    if entrada.startswith("Σ:"):
        return sop_canonica(truth_table_from_indices(names, table_rows(entrada[2:])))
    return parse_expr(entrada)


@pytest.mark.parametrize("cid,src,names,entrada,official", SIMPLIFICACION,
                         ids=[c[0] for c in SIMPLIFICACION])
def test_dl1_simplificacion_coincide_con_la_respuesta_oficial(cid, src, names, entrada, official):
    from academic_core.domain.digital.boolean.simplify import simplificar

    names = tuple(names)
    r = simplificar(_entrada_expr(entrada, names))
    assert r.final == parse_expr(official), f"{cid}: motor {r.final!r} ≠ oficial «{official}»"
    assert truth_table(r.final, names).minterms() == official_minterms(official, names)
    assert not r.parcial and r.pasos


# =====================================================================================
# Catálogo sincronizado con los casos
# =====================================================================================

def test_catalogo_sincronizado():
    text = CATALOGO.read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `([A-Za-z0-9-]+)` \|.*\| (coincide|discrepa|sin soporte) \|$",
                           text, re.MULTILINE))
    soportados = ({c[0] for c in CANONICAS} | {c[0] for c in TABLAS}
                  | {c[0] for c in EQUIVALENTES} | {"T04-P6A", "T04-P6A-EXPR"}
                  | {c[0] for c in SIMPLIFICACION})
    assert {k for k, v in rows.items() if v == "coincide"} == soportados
    assert not [k for k, v in rows.items() if v in ("discrepa", "sin soporte")]
    assert f"| Con soporte y coinciden | {len(soportados)} |" in text
    assert "| Sin soporte | 0 |" in text


def test_el_oraculo_de_python_distingue_negaciones():
    """El oráculo no es un eco del lector: negar un paréntesis cambia el resultado."""
    assert py_minterms("(A + B)'", ("A", "B")) == (0,)
    assert py_minterms("A' + B'", ("A", "B")) == (0, 1, 2)
    assert py_minterms("A2*A1'", ("A2", "A1")) == (2,)
