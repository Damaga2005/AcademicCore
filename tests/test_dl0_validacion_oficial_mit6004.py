"""DL-0, DL-1 y DL-2, regla 11 de AGENTS.md: el motor resuelve ejercicios con solución oficial.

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
``truth_table_from_indices``, ``sop_canonica``, en DL-1 ``simplify.simplificar`` y en
DL-2 ``qm.quine_mccluskey``, ``qm.primos_de`` y ``synth.sintetizar``. La respuesta oficial se lee
con ``parse_expr`` y además se evalúa con un oráculo de Python escrito aquí,
para que un fallo del lector no pueda dar por buena una discrepancia.

Tolerancia: ninguna (resultados booleanos exactos).
Lo que esto NO demuestra: corrección general. Valida solo estos ejercicios.
"""

from __future__ import annotations

import pathlib
import re
from fractions import Fraction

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


# DL-7: los mismos ejercicios por las trazas E0 («Muéstrame por qué», ``digital_lab.por_que``).
# Entrada: la tabla del enunciado (Σm de las filas a 1) o el circuito; se compara lo que
# registra la traza (la SOP canónica del RESULT, o su Σm) con la respuesta oficial.
E0_CANONICAS = [(c[0] + "-E0", *c[1:]) for c in CANONICAS]


@pytest.mark.parametrize("cid,src,names,rows,official", E0_CANONICAS, ids=[c[0] for c in E0_CANONICAS])
def test_dl7_canonica_por_la_traza_e0(cid, src, names, rows, official):
    from academic_core.application import digital_lab
    texto = f"F({','.join(names)}) = Σm({','.join(map(str, table_rows(rows)))})"
    v = digital_lab.por_que("canonica", texto)
    assert v.traza.verification.status.value == "PASS" and v.reproduccion == "EQUIVALENT"
    res = next(e for e in v.traza.events if e.kind.value == "RESULT")
    sop = dict(res.values)["sop"].text
    assert parse_expr(sop) == parse_expr(official), f"{cid}: traza «{sop}» ≠ oficial «{official}»"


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


E0_TABLAS = [(c[0] + "-E0", *c[1:]) for c in TABLAS]


@pytest.mark.parametrize("cid,src,names,circuit,rows", E0_TABLAS, ids=[c[0] for c in E0_TABLAS])
def test_dl7_tabla_por_la_traza_e0(cid, src, names, circuit, rows):
    from academic_core.application import digital_lab
    v = digital_lab.por_que("tabla", f"F({','.join(names)}) = {circuit}")
    assert v.traza.verification.status.value == "PASS" and v.reproduccion == "EQUIVALENT"
    filas = "".join(e.result.text for e in v.traza.events
                    if e.kind.value == "STEP" and e.title.startswith("Fila "))
    assert filas == rows, f"{cid}: traza {filas} ≠ oficial {rows}"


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
# DL-2: Quine-McCluskey + Petrick, Karnaugh y síntesis (``qm``, ``synth``)
# =====================================================================================
# Segunda fuente: MIT 6.004 primavera 2017, *Combinational Logic Worksheet* (L04) con
# sus respuestas manuscritas, y la transcripción del vídeo 04-02-08-04. Las barras de
# las respuestas se leyeron sobre la página renderizada.
#
# Comparación: el motor calcula **todas** las soluciones mínimas certificadas; la
# respuesta oficial debe ser una de ellas (mismo árbol) y tener el coste mínimo. Si la
# fuente da todas las soluciones (vídeo), el conjunto debe coincidir exactamente.

W17 = "MIT 6.004 S17, Combinational Logic Worksheet (L04), respuestas"
V17 = "MIT 6.004 S17, vídeo 04-02-08-04 (Karnaugh maps), transcripción"


def _qm(names, ones, forma="sop"):
    from academic_core.domain.digital.boolean.qm import quine_mccluskey
    return quine_mccluskey(len(names), ones, nombres=tuple(names), forma=forma)


def _ones_de(names, entrada: str) -> tuple[int, ...]:
    if entrada.startswith("T:"):           # columna de la tabla del enunciado
        return table_rows(entrada[2:])
    return truth_table(parse_expr(entrada), tuple(names)).minterms()


# (id, fuente, variables, entrada al motor, forma, respuesta oficial)
MINIMAS = [
    ("W17-P1", f"{W17} P1 (tabla de 16 filas)", "ABCD", "T:1111111111101010", "sop",
     "A' + D' + B'*C'"),
    ("W17-P3-F", f"{W17} P3 (F)", "ABC", "T:11011001", "sop", "A'*B' + B*C + B'*C'"),
    ("W17-P3-G", f"{W17} P3 (G)", "ABC", "T:11101010", "sop", "A'*B' + C'"),
    ("W17-P5-C", f"{W17} P5.C (forma simplificada)", "ABC", "(A + B*C)'", "pos",
     "A'*(B' + C')"),
    ("W17-P5-E", f"{W17} P5.E (forma simplificada)", "ABC", "(A + B)' + (B + C)' + (A + C)'",
     "sop", "A'*B' + B'*C' + A'*C'"),
    ("W17-P5-F", f"{W17} P5.F (forma simplificada)", "ABC", "((A + C)*B)'", "sop", "A'*C' + B'"),
    ("W17-P6-A", f"{W17} P6.A", "ABC", "A' + B'*C' + A*B*C'", "sop", "A' + C'"),
    ("W17-P7-A", f"{W17} P7.A (puerta de minoría)", "ABC", "T:11101000", "sop",
     "A'*B' + A'*C' + B'*C'"),
    ("W17-P8-B", f"{W17} P8.B", "ABC", "T:00100110", "sop", "A*B'*C + B*C'"),
    ("W17-P9-A", f"{W17} P9.A (B = B_IN)", "XYB", "T:01110001", "sop",
     "X'*B + Y*B + X'*Y"),
    ("W17-P10-B", f"{W17} P10.B", "ABC", "A'*C' + A*B' + B'*C'", "sop", "A'*C' + A*B'"),
]


@pytest.mark.parametrize("cid,src,names,entrada,forma,official", MINIMAS,
                         ids=[c[0] for c in MINIMAS])
def test_dl2_minima_oficial_es_una_solucion_minima_certificada(cid, src, names, entrada, forma,
                                                              official):
    ones = _ones_de(names, entrada)
    r = _qm(names, ones, forma)
    oficial = parse_expr(official)
    assert r.certificado
    assert oficial in [s.expr for s in r.soluciones], \
        f"{cid}: oficial «{official}» no está entre {[s.texto() for s in r.soluciones]}"
    # la respuesta oficial es la función del enunciado (en POS también: se comparan sus unos)
    assert official_minterms(official, tuple(names)) == ones


def test_dl2_v17_las_dos_soluciones_minimas_del_video():
    """Vídeo 04-02-08-04: F = A'B'C' + A'BC + AB'C' + AB'C + ABC; «either combination of
    terms is a valid minimal sum of products»: BC + AB' + B'C' y BC + AC + B'C'."""
    ones = truth_table(parse_expr("A'*B'*C' + A'*B*C + A*B'*C' + A*B'*C + A*B*C"),
                       ("A", "B", "C")).minterms()
    r = _qm("ABC", ones)
    assert {s.expr for s in r.soluciones} == {parse_expr("B*C + A*B' + B'*C'"),
                                              parse_expr("B*C + A*C + B'*C'")}


def test_dl2_w17_p3_lenient_es_la_suma_de_todos_los_primos():
    """P3: lenient de F = A'B' + BC + B'C' + A'C («extra implicant»); G: «SAME»."""
    from academic_core.domain.digital.boolean import Or
    from academic_core.domain.digital.boolean.qm import primos_de
    ps = primos_de(3, table_rows("11011001"))
    assert Or(*(p.expr("ABC") for p in ps)) == parse_expr("A'*B' + B*C + B'*C' + A'*C")
    pg = primos_de(3, table_rows("11101010"))
    assert Or(*(p.expr("ABC") for p in pg)) == parse_expr("A'*B' + C'")


def test_dl2_w17_p6_b_y_t05_p2c_maximo_de_terminos_con_3_variables_es_4():
    """W17 P6.B y T05 P2.C: el mayor número de términos de una SOP mínima de 3 variables
    es 4. El motor lo obtiene minimizando las 256 funciones."""
    assert max(_qm("ABC", [r for r in range(8) if (f >> r) & 1]).minima.coste.terminos
               for f in range(256)) == 4


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_dl2_t05_p2d_mas_de_2_elevado_n_menos_1_terminos_siempre_se_reduce(n):
    """T05 P2.D y W17 P10.D: con N variables, más de 2^(N-1) términos siempre se puede
    reducir, es decir, ninguna SOP mínima tiene más de 2^(N-1) términos. Exhaustivo
    hasta N = 4 (65 536 funciones, ~25 s)."""
    names = "ABCD"[:n]
    peor = max(_qm(names, [r for r in range(1 << n) if (f >> r) & 1]).minima.coste.terminos
               for f in range(1 << (1 << n)))
    assert peor == 2 ** (n - 1)


def test_dl2_t05_p2e_cinco_nand_bastan_para_cualquier_funcion_de_2_entradas():
    """T05 P2.E: «Yes»: con cinco NAND se construye cualquier función de 2 entradas."""
    from academic_core.domain.digital.boolean.synth import sintetizar
    peor = 0
    for f in range(16):
        s = sintetizar("AB", [r for r in range(4) if (f >> r) & 1], objetivo="nand")
        assert {p.tipo for p in s.red.puertas} <= {"NAND"}
        peor = max(peor, len(s.red.puertas))
    assert peor == 5


def test_dl2_w17_p8_a_tabla_del_circuito():
    """P8.A: MUX con selección A, entrada 0 = B·C', entrada 1 = B ⊕ C (lectura nuestra; la
    primera lectura, OR, discrepaba de la tabla oficial: el dibujo es una XOR)."""
    tabla = truth_table(parse_expr("A'*(B*C') + A*XOR(B, C)"), ("A", "B", "C")).minterms()
    assert tabla == table_rows("00100110")


def test_dl2_w17_p10_a_numero_de_unos():
    """P10.A: la columna de G tiene 4 unos."""
    assert len(truth_table(parse_expr("A'*C' + A*B' + B'*C'"), ("A", "B", "C")).minterms()) == 4


# Universalidad (P7.B, P8.C, P9.B, P10.C): el testigo oficial es un cofactor.
COFACTORES = [
    ("W17-P7-B", "T:11101000", "ABC", {"C": 1}, "(A + B)'"),
    ("W17-P8-C-1", "A'*(B*C') + A*XOR(B, C)", "ABC", {"A": 1, "B": 1}, "C'"),
    ("W17-P8-C-2", "A'*(B*C') + A*XOR(B, C)", "ABC", {"B": 0}, "A*C"),
    ("W17-P9-B-OR", "T:01110001", "XYB", {"X": 0}, "Y + B"),
    ("W17-P9-B-AND", "T:01110001", "XYB", {"X": 1}, "Y*B"),
    ("W17-P9-B-NOT", "T:01101001", "XYB", {"X": 0, "Y": 1}, "B'"),
    pytest.param("W17-P10-C", "A'*C' + A*B' + B'*C'", "ABC", {"B": 1}, "(A*C)'",
                 marks=pytest.mark.xfail(strict=True, reason=(
                     "discrepa: la respuesta manuscrita dice G(A,1,C) = NAND(A,C), pero con B=1 "
                     "el enunciado da G = A'·C' = NOR(A,C) (también lo dice el oráculo de "
                     "Python); la conclusión «G es universal» sigue siendo cierta"))),
]
#: Casos en los que el motor no coincide con la respuesta oficial (catálogo: «discrepa»).
DISCREPAN = {"HH2E-5-19-EXACTO", "HH2E-5-43", "HH2E-5-53A", "HH2E-5-53C", "W17-P10-C", "OAK5736-HW1-P5-S6", "HH2E-5-57C-HOLD", "HH2E-3-29", "WUSTL-T-EX2C",
             "TI-SDYA006-EQ16"}


@pytest.mark.parametrize("cid,entrada,names,fijas,official", COFACTORES,
                         ids=[c.values[0] if hasattr(c, "marks") else c[0] for c in COFACTORES])
def test_dl2_testigo_de_universalidad_es_el_cofactor(cid, entrada, names, fijas, official):
    from academic_core.domain.digital.boolean.rewrite import cofactor
    if entrada.startswith("T:"):
        e = sop_canonica(truth_table_from_indices(tuple(names), table_rows(entrada[2:])))
    else:
        e = parse_expr(entrada)
    for v, val in fijas.items():
        e = cofactor(e, v, val)
    libres = tuple(v for v in names if v not in fijas)
    assert truth_table(e, libres).minterms() == official_minterms(official, libres), cid


def test_dl2_w17_p10_c_el_oraculo_de_python_confirma_la_discrepancia():
    """El oráculo independiente da el mismo cofactor que el motor: G(A,1,C) = NOR(A,C)."""
    g = py_minterms("A'*C' + A*B' + B'*C'", ("A", "B", "C"))
    cof = tuple(r for r in range(4) if ((r >> 1) << 2 | 2 | (r & 1)) in g)   # B = 1
    assert cof == py_minterms("(A + C)'", ("A", "C")) != py_minterms("(A*C)'", ("A", "C"))


# Cierre de DL-2 (2026-11-28): multiplexor (Shannon), PLA y ROM.
MUX = [
    ("T04-P2B", "AB", "T:0110", ("A", "B"), ("0", "1", "1", "0")),
    ("W17-P9-C", "XYB", "T:01110001", ("X", "Y"), ("B", "1", "0", "B")),
    ("T05-P1C-MUX", "ABC", "T:10011101", ("A", "B"), ("C'", "C", "1", "C")),
]


@pytest.mark.parametrize("cid,names,entrada,sel,official", MUX, ids=[c[0] for c in MUX])
def test_dl2_entradas_de_datos_del_multiplexor(cid, names, entrada, sel, official):
    """T04 P2.B (XOR con C0..C3 constantes; la respuesta no depende del orden A/B, que es
    simétrica en XOR), W17 P9.C (B_OUT con un MUX 4:1, B = B_IN), T05 P1.C (F con un MUX
    4:1 y selección A, B). El motor calcula las entradas con la expansión de Shannon."""
    from academic_core.domain.digital.boolean.techmap import a_multiplexor
    m = a_multiplexor(tuple(names), _ones_de(names, entrada), seleccion=sel)
    assert tuple(e.dato for e in m.entradas) == tuple(parse_expr(x) for x in official), cid


def test_dl2_t04_p2c_cualquier_funcion_de_2_variables_con_constantes():
    """T04 P2.C: «Yes»: con la selección en A y B, las 16 funciones se hacen con constantes."""
    from academic_core.domain.digital.boolean.techmap import a_multiplexor
    for f in range(16):
        m = a_multiplexor("AB", [r for r in range(4) if (f >> r) & 1], seleccion=("A", "B"))
        assert all(e.tipo == "constante" for e in m.entradas)


def test_dl2_t05_p5a_pla_minima():
    """T05 P5.A: términos de la PLA A y A'·B·C (lectura oficial) → mínima oficial A + B·C."""
    ones = truth_table(parse_expr("A + A'*B*C"), ("A", "B", "C")).minterms()
    assert parse_expr("A + B*C") in [s.expr for s in _qm("ABC", ones).soluciones]


#: lectura nuestra de la ROM de T05 P6: filas con transistor en la columna de Z
#: (de arriba abajo: ABC, ABC', AB'C, AB'C', A'BC, A'BC', A'B'C, A'B'C')
ROM_T05_P6 = (1, 1, 1, 0, 1, 1, 0, 0)


def test_dl2_t05_p6b_rom_a_funcion():
    filas = (7, 6, 5, 4, 3, 2, 1, 0)
    ones = sorted(f for f, b in zip(filas, ROM_T05_P6) if b)
    engine = sop_canonica(truth_table_from_indices(("A", "B", "C"), ones))
    assert engine == parse_expr("A*B*C + A*B*C' + A*B'*C + A'*B*C + A'*B*C'")


def test_dl2_t05_p6d_quedan_dos_lineas_de_palabra():
    """T05 P6.D: la función se reduce a B + AC: quedan dos líneas de palabra."""
    ones = official_minterms("A*B*C + A*B*C' + A*B'*C + A'*B*C + A'*B*C'", ("A", "B", "C"))
    r = _qm("ABC", ones)
    assert r.minima.expr == parse_expr("B + A*C") and r.minima.coste.terminos == 2


# =====================================================================================
# DL-4: los ejercicios oficiales de equivalencia, por la entrada pública de DL-4
# =====================================================================================
# El motor decide la equivalencia (``equiv.equivalencia``) entre la función del enunciado
# (red leída del dibujo o tabla oficial) y la respuesta oficial, por los tres métodos
# independientes. La respuesta oficial afirma la equivalencia; un «difiere» fallaría.

@pytest.mark.parametrize("metodo", ["tabla", "bdd", "sat"])
@pytest.mark.parametrize("cid,src,names,entrada,official", EQUIVALENTES,
                         ids=[c[0] for c in EQUIVALENTES])
def test_dl4_equivalencia_oficial_por_tabla_bdd_y_sat(cid, src, names, entrada, official, metodo):
    from academic_core.domain.digital.boolean.equiv import equivalencia
    names = tuple(names)
    engine = _entrada_expr(entrada, names)
    r = equivalencia(engine, parse_expr(official), metodo, nombres=names)
    assert r.equivalentes is True, f"{cid} ({metodo}): {r.sello}"


@pytest.mark.parametrize("metodo", ["tabla", "bdd", "sat"])
def test_dl4_w17_p10_c_la_discrepancia_se_ve_igual_por_los_tres_metodos(metodo):
    """Mismo caso que W17-P10-C (no es un caso nuevo): los tres métodos dicen que el
    cofactor no es NAND(A,C) y dan el mismo contraejemplo mínimo."""
    from academic_core.domain.digital.boolean.equiv import equivalencia
    from academic_core.domain.digital.boolean.rewrite import cofactor
    g = cofactor(parse_expr("A'*C' + A*B' + B'*C'"), "B", 1)
    r = equivalencia(g, parse_expr("(A*C)'"), metodo, nombres=("A", "C"))
    assert r.equivalentes is False and r.contraejemplo == {"A": 0, "C": 1}


DL4_IDS = {f"{c[0]}-DL4" for c in EQUIVALENTES}


# =====================================================================================
# DL-3: esquemas oficiales dibujados en el editor con buses, etiquetas y constantes
# =====================================================================================
# El esquema del enunciado se dibuja con la API del editor (``DigitalDesign``) usando lo
# nuevo de DL-3; el editor lo aplana (``esquema.aplanar``) y el motor certificado F8-Q lo
# simula fila a fila. Lo esperado es la tabla oficial impresa, no la salida de otro motor.

def _dl3_t04_p6a():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("circuito-x")
    a, b = d.add_input(0, 0, width=2), d.add_input(0, 6, width=2)   # bit 1 = A2/B2, bit 0 = A1/B1
    d.rename(a, "A")
    d.rename(b, "B")
    sa, sb = d.add_split(2, 4, 0), d.add_split(2, 4, 6)
    d.connect("A", sa, 0)
    d.connect("B", sb, 0)

    def g(kind, *ins):
        gid = d.add_gate(kind, 10, len(d.elements))
        for p, x in enumerate(ins):
            d.connect(x, gid, p)
        return gid
    p1 = g("AND", f"{sa}.0", f"{sb}.0")
    x1, x2 = g("AND", f"{sb}.0", f"{sa}.1"), g("AND", f"{sb}.1", f"{sa}.0")
    p2 = g("XOR", x1, x2)
    y = g("AND", x1, x2)
    p4 = g("XOR", g("AND", f"{sa}.1", f"{sb}.1"), y)
    lbl = d.add_label("p8", 20, 0)
    d.connect(y, lbl, 0)
    j = d.add_join(4, 24, 0)
    for k, s in enumerate((p1, p2, p4, d.add_label("p8", 22, 4))):
        d.connect(s, j, k)
    o = d.add_output(28, 0, width=4)
    d.rename(o, "P")
    d.connect(j, "P", 0)
    filas = []
    for r, fila in enumerate(TABLA_X):                     # entradas A2 A1 B2 B1
        a2, a1, b2, b1 = (r >> 3) & 1, (r >> 2) & 1, (r >> 1) & 1, r & 1
        ent = {"A_1": a2, "A_0": a1, "B_1": b2, "B_0": b1}
        esp = {"P_3": int(fila[0]), "P_2": int(fila[1]), "P_1": int(fila[2]), "P_0": int(fila[3])}
        filas.append((ent, esp))
    return d, filas


def _dl3_t04_p1a():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("t04-p1a")
    for n, y in (("A", 0), ("B", 6)):
        i = d.add_input(0, y)
        d.rename(i, n)
        d.connect(n, d.add_label(n.lower(), 4, y), 0)

    def red(n):
        return d.add_label(n, 8, len(d.elements))

    def g(kind, *ins):
        gid = d.add_gate(kind, 12, len(d.elements))
        if kind != "NOT" and len(ins) != d.elements[gid]["n"]:
            d.set_arity(gid, len(ins))
        for p, x in enumerate(ins):
            d.connect(x, gid, p)
        return gid
    nb = g("NOT", red("b"))
    f = g("NAND", g("NOR", g("NOR", red("a"), nb), g("AND", red("a"), red("b"))),
          g("OR", red("a"), red("b")))
    o = d.add_output(30, 0)
    d.rename(o, "F")
    d.connect(f, "F", 0)
    filas = [({"A": r >> 1, "B": r & 1}, {"F": int(c)}) for r, c in enumerate("1101")]
    return d, filas


def _dl3_t05_p1c():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("t05-p1c")
    for n, y in (("A", 0), ("B", 4), ("C", 8)):
        i = d.add_input(0, y)
        d.rename(i, n)
    uno = d.add_const(1, 0, 12)
    nc = d.add_gate("NOT", 4, 8)
    d.connect("C", nc, 0)
    na, nb = d.add_gate("NOT", 4, 0), d.add_gate("NOT", 4, 4)
    d.connect("A", na, 0)
    d.connect("B", nb, 0)
    datos = [nc, "C", uno, "C"]                            # entradas 0..3 del MUX (oficial)
    sel = [(na, nb), (na, "B"), ("A", nb), ("A", "B")]
    ands = []
    for k in range(4):
        gid = d.add_gate("AND", 10, 4 * k)
        d.set_arity(gid, 3)
        for p, x in enumerate((*sel[k], datos[k])):
            d.connect(x, gid, p)
        ands.append(gid)
    o = d.add_gate("OR", 16, 6)
    d.set_arity(o, 4)
    for p, x in enumerate(ands):
        d.connect(x, o, p)
    y = d.add_output(22, 6)
    d.rename(y, "Y")
    d.connect(o, "Y", 0)
    filas = [({"A": r >> 2, "B": (r >> 1) & 1, "C": r & 1}, {"Y": int(c)})
             for r, c in enumerate("10011101")]
    return d, filas


DL3_CASOS = [("T04-P6A-DL3", _dl3_t04_p6a), ("T04-P1A-DL3", _dl3_t04_p1a),
             ("T05-P1C-DL3", _dl3_t05_p1c)]
DL3_IDS = {c[0] for c in DL3_CASOS}


@pytest.mark.parametrize("cid,construir", DL3_CASOS, ids=[c[0] for c in DL3_CASOS])
def test_dl3_esquema_oficial_dibujado_con_buses_etiquetas_y_constantes(cid, construir):
    from academic_core.domain.digital.testbench import Vector, ejecutar_diseno
    d, filas = construir()
    assert not [h for h in d.drc() if h.gravedad == "error"], cid
    vs = [Vector(tuple(sorted(e.items())), tuple(sorted(x.items()))) for e, x in filas]
    r = ejecutar_diseno(*d.datos_planos(), vs)
    assert r.fallan == 0 and r.pasan == len(filas), f"{cid}: {r.sello}"


# =====================================================================================
# DL-6: calculadoras (tutorial 1 de 2009 y hoja L01 de 2017)
# =====================================================================================
# Cada caso llama a la calculadora pública con el enunciado y compara con la respuesta
# impresa (2009) o manuscrita (2017). Las respuestas de 2017 se leyeron sobre las páginas
# renderizadas (son escaneos). Tolerancia: ninguna (enteros y bits exactos).

def _dl6(cid):
    from academic_core.domain.digital.calc import bases as B
    from academic_core.domain.digital.calc import codigos as C
    from academic_core.domain.digital.calc import enteros as E
    from academic_core.domain.digital.calc import varias as V
    c2 = lambda v, n: E.codificar(v, n, "c2").datos
    s = lambda a, b, n, r=False: E.suma_c2(a, b, n, r).datos
    casos = {
        "T01-P4A": lambda: "2^32 = 4294967296" in V.tamanos(32).valor,
        "T01-P4B-CERO": lambda: c2(0, 32)["bits"] == "0" * 32,
        "T01-P4B-MAX": lambda: c2(2**31 - 1, 32)["bits"] == "0" + "1" * 31 and E.rango(32)[1] == 2**31 - 1,
        "T01-P4B-MIN": lambda: c2(-2**31, 32)["bits"] == "1" + "0" * 31 and E.rango(32)[0] == -2**31,
        "T01-P4C-37": lambda: c2(37, 32)["hex"] == "00000025",
        "T01-P4C-32768": lambda: c2(-32768, 32)["hex"] == "FFFF8000",
        "T01-P4C-BIN": lambda: B.convertir("11011110101011011011111011101111", 2, 16).valor == "DEADBEEF",
        "T01-P4D-1": lambda: s("13", "10", 6)["bits"] == "010111" and s("13", "10", 6)["valor"] == 23,
        "T01-P4D-2": lambda: s("15", "18", 6, True)["bits"] == "111101" and c2(-18, 6)["bits"] == "101110",
        "T01-P4D-3": lambda: s("27", "6", 6, True)["bits"] == "010101" and c2(-6, 6)["bits"] == "111010",
        "T01-P4D-4": lambda: s("-6", "15", 6, True)["bits"] == "101011" and c2(-15, 6)["bits"] == "110001",
        "T01-P4D-5": lambda: s("21", "-21", 6)["bits"] == "000000" and c2(-21, 6)["bits"] == "101011",
        "T01-P4D-6": lambda: s("31", "12", 6)["bits"] == "101011" and s("31", "12", 6)["V"] == 1,
        "T01-P5A": lambda: [C.paridad(b).datos["comprueba"] for b in (
            "11101101111011011", "11011110101011110", "10111110111011110",
            "00000000000000000")] == [False, True, False, True],
        "T01-P5B-1": lambda: C.paridad_2d(["1011", "0110", "0011", "011"]).datos["corregido"]
        == ["0011", "0110", "0011", "011"],
        "T01-P5B-2": lambda: C.paridad_2d(["1100", "0000", "0101", "100"]).datos["estado"] == "sin errores",
        "T01-P5B-3": lambda: C.paridad_2d(["000", "111", "10"]).datos["corregido"] == ["000", "101", "10"],
        "T01-P5B-4": lambda: (C.paridad_2d(["0111", "1001", "0110", "100"]).datos["corregido"]
                              == ["0110", "1001", "0110", "100"]
                              and C.paridad_2d(["0111", "1001", "0110", "100"]).datos["posicion"][0] == "fila"),
        "T01-P5D": lambda: C.codigo(["11000", "10100", "01100", "10010", "01010", "00110",
                                     "10001", "01001", "00101", "00011"]).datos["dmin"] == 2,
        "T01-P6B": lambda: C.posicion_por_fallos([0, 2, 3], 5).valor == "13",
        "W17-L01-2A": lambda: c2(-21, 6)["bits"] == "101011",
        "W17-L01-2B": lambda: c2(-51, 8)["hex"] == "CD",
        "W17-L01-2C": lambda: E.decodificar(format(0xD6, "08b"), "c2").valor == "-42",
        "W17-L01-2D": lambda: E.bits_necesarios(172).valor == "9",
        "W17-L01-2E": lambda: s("0xB3", "0x47", 8)["hex"] == "FA" and s("0xB3", "0x47", 8)["V"] == 0,
        "W17-L01-2F": lambda: s("0xB3", "0xB1", 8)["V"] == 1,
        "W17-L01-2G": lambda: s("0xBB", "8", 8, True)["valor"] == -77,
        "W17-L01-2H": lambda: E.rango(8)[0] == -128,
        "W17-L01-2I-1": lambda: s("0xF0", "0x34", 8)["hex"] == "24",
        "W17-L01-2I-2": lambda: s("0xF0", "0x80", 8)["hex"] == "70",
        "W17-L01-2J": lambda: E.rango(5) == (-16, 15),
        "W17-L01-2K": lambda: s("0b10101", "0b00011", 5, True)["valor"] == -14,
        "W17-L01-4A": lambda: _cap(C.codigo(["000", "011", "101", "110"])) == (2, 1, 0),
        "W17-L01-4B": lambda: {"11011", "01001"} <= set(
            C.codigo(["00000", "11001", "10111", "01011"]).datos["ambiguas"]),
        "W17-L01-4C": lambda: _cap(C.codigo(["11111", "01101", "00000"])) == (2, 1, 0),
        "W17-L01-4D": lambda: _cap(C.codigo(["0101010", "1001100", "0110001", "1010010"])) == (4, 3, 1),
        "W17-L01-4E": lambda: C.codigo(["00000", "11100", "11011", "10111"]).datos["corrige"] == 0,
        "W17-L01-4F": lambda: (C.distancia("010010", "110101").valor == "4"
                               and _cap(C.codigo(["010010", "110101"]))[1:] == (3, 1)),
        "W17-L01-4G": lambda: C.codigo(_sudoku_todas()).datos["dmin"] == 4,
        "W17-L01-4H": lambda: C.paridad_2d(["1011", "0111", "1101", "1111"], True).datos["estado"]
        == "sin errores",
        "W17-L01-4I": lambda: C.paridad_2d(["1011", "1101", "0111", "1011"], True).datos["posicion"]
        == ("columna", 1),
        "W17-L01-4J": lambda: C.paridad_2d(["0101", "0010", "1101", "1100"], True).datos["posicion"]
        == ("dato", 0, 0),
        "W17-L01-4K": lambda: C.paridad_2d(["0100", "1011", "0111", "0111"], True).datos["posicion"]
        == ("esquina",),
    }
    casos.update(_uw351())
    casos.update(_otras())
    casos.update(_tercera())
    casos.update(_cuarta())
    casos.update(_quinta())
    casos.update(_hh2e_cap5())
    return casos[cid]


def _hh2e_cap5():
    """Harris & Harris, *DDCA* 2.ª ed., soluciones impares del cap. 5 (coma flotante). Los
    datos son los que escribe la solución: en 5.29, el real en binario (con el subíndice 2,
    como en el libro); en 5.35, los patrones hexadecimales. En 5.35(c) la suma de tres
    números se hace en dos operaciones de la calculadora, la segunda con el patrón que da la
    primera (como hace la solución)."""
    from academic_core.domain.digital.calc import ieee754 as I

    def cod(v):
        return f"0x{I.codificar(v, 'single').datos['patron']:08X}"

    def suma(a, b):
        return f"0x{I.operacion(a, b, '+', 'single').datos['patron']:08X}"
    return {
        "HH2E-5-29A": lambda: cod("-1101.1001₂") == "0xC1590000",
        "HH2E-5-29B": lambda: cod("101010.0101₂") == "0x42294000",
        "HH2E-5-29C": lambda: cod("-10001.00101₂") == "0xC1894000",
        "HH2E-5-35A": lambda: suma("0xC0D20004", "0x72407020") == "0x72407020",
        "HH2E-5-35B": lambda: suma("0xC0D20004", "0x40DC0004") == "0x3EA00000",
        "HH2E-5-35C": lambda: suma(suma("0x5FBE4000", "0x3FF80000"), "0xDFDE4000") == "0xDE800000",
    }


def _uw351():
    """CSE 351 (U. de Washington), sección 3, soluciones de otoño de 2020 (I1: operandos de
    la de otoño de 2022, mismo ejercicio). Todo pasa por las calculadoras públicas de DL-6."""
    from academic_core.domain.digital.calc import enteros as E
    from academic_core.domain.digital.calc import ieee754 as I
    s = lambda a, b, n: E.suma_c2(a, b, n).datos

    def suma6(a, b, bits, desb):
        d = s(a, b, 6)
        return d["bits"] == bits and d["V"] == desb

    def hx(r):                       # patrón de un resultado, como entrada de la siguiente operación
        return f"0x{r.datos['patron']:08X}"

    def op(a, b, o):
        return I.operacion(a, b, o, "single")

    def e_campo(valor, fmt):
        f = I.formato(fmt)
        return I.codificar(valor, fmt).datos["bits"][1:1 + f.e]

    def cumulativa():
        acc = "33554432"                                  # 2^25
        for _ in range(4):
            acc = hx(op(acc, "1", "+"))
        return (I.decodificar(acc).valor == "33554432"
                and op("33554432", "4", "+").datos["valor"] == 2**25 + 4)

    def distributiva():
        izq = op("100", hx(op("0.1", "0.2", "+")), "*")
        der = op(hx(op("100", "0.1", "*")), hx(op("100", "0.2", "*")), "+")
        return izq.datos["patron"] != der.datos["patron"]

    f34 = I.formato("e3m4")
    return {
        "UW351-S3-I1A": lambda: suma6("0b001001", "0b110110", "111111", 0),
        "UW351-S3-I1B": lambda: suma6("0b110001", "0b111011", "101100", 0),
        "UW351-S3-I1C": lambda: suma6("0b011001", "0b001100", "100101", 1),
        "UW351-S3-I1D": lambda: suma6("0b101111", "0b011111", "001110", 0),
        # búsquedas: el motor decide C y V de cada candidato; la prueba solo recorre los 256
        "UW351-S3-I2": lambda: max(c for c in range(256)
                                   if s(c, 0x80, 8)["C"] == 0 and s(c, 0x80, 8)["V"] == 0) == 0x7F,
        "UW351-S3-I3": lambda: min(c for c in range(256)
                                   if s(c, 0x71, 8)["C"] == 0 and s(c, 0x71, 8)["V"] == 1) == 0xF,
        "UW351-S3-F1": lambda: I.formato("e4m3").bias == 7,
        "UW351-S3-F2": lambda: ([e_campo(v, "e4m3") for v in ("2", "1", "0.5")] == ["1000", "0111", "0110"]
                                and [e_campo(v, "single") for v in ("2", "1", "0.5")]
                                == ["10000000", "01111111", "01111110"]),
        "UW351-S3-F3": lambda: I.codificar("3145728.125", "single").datos["bits"]
        == "0" + "10010100" + "1" + "0" * 22,
        "UW351-S3-F4A": lambda: I.decodificar("0x80000000").valor == "-0",
        "UW351-S3-F4B": lambda: "nan" in I.decodificar("0xFF94BEEF").datos["clase"],
        "UW351-S3-F4C": lambda: I.decodificar("0x41180000").valor == "9.5",
        "UW351-S3-F5E": lambda: I.decodificar("0b10101000", "e3m4").valor == "-0.75",
        "UW351-S3-F5F": lambda: I.codificar(f"-{f34.maximo}", "e3m4").datos["bits"] == "11101111",
        "UW351-S3-F5G": lambda: I.codificar("-88", "e3m4").datos["banderas"]["overflow"] is True,
        "UW351-S3-F6-ASOC": lambda: (op(hx(op("2", "1125899906842624", "+")), "1125899906842624", "-")
                                     .datos["valor"] == 0
                                     and op("2", hx(op("1125899906842624", "1125899906842624", "-")), "+")
                                     .datos["valor"] == 2),
        "UW351-S3-F6-DIST": distributiva,
        "UW351-S3-F6-CUM": cumulativa,
    }


def _otras():
    """Códigos, Booth y división: CSUN COMP 222 (Quiz 3 y hoja de Booth, primavera de 2016),
    UW-Madison ECE/CS 552 (HW5), Pitt CS 0447 (examen 2 de ejemplo, primavera de 2011) y MTSU
    CSCI 3080 (Quiz 8). Convenios de orden de bits (no cálculo): el motor numera las
    posiciones de Hamming de izquierda a derecha empezando por la 1 y recibe los datos en
    orden D1, D2, …; CSUN escribe la palabra de la posición 12 a la 1 y los datos de D8 a D1,
    así que la prueba invierte la cadena. Los registros de Booth del motor llevan A con un bit
    más (para que −M quepa siempre); la prueba compara los n bits bajos, que son el A de
    n bits de las soluciones."""
    from academic_core.domain.digital.calc import codigos as C
    from academic_core.domain.digital.calc import enteros as E
    from academic_core.domain.digital.calc import multiplicacion as M

    def ham12(dato_hex, palabra_hex):
        datos = format(dato_hex, "08b")[::-1]                   # D1…D8
        r = C.hamming_codificar(datos)
        return r.verificado is True and int(r.valor[::-1], 2) == palabra_hex

    def ham12_dec(palabra_hex, posicion, dato_hex):
        d = C.hamming_decodificar(format(palabra_hex, "012b")[::-1]).datos
        return d["sindrome"] == posicion and int(d["datos"][::-1], 2) == dato_hex

    def filas(r, esperadas):
        regs = [(a[1:], q, q1) for a, q, q1 in r.datos["registros"]]
        return regs == [(a.replace(" ", ""), q.replace(" ", ""), q1) for a, q, q1 in esperadas]

    def booth_ok(m, q, n, producto, esperadas):
        r = M.booth(m, q, n)
        return r.datos["producto"] == producto and filas(r, esperadas)

    def recod(v):                                   # cifras de Booth de b7 a b0
        return list(reversed(M.booth(1, v, 8).datos["cifras"]))

    c1 = lambda v: E.codificar(v, 5, "c1").datos["bits"]
    c2 = lambda v, n=5: E.codificar(v, n, "c2").datos["bits"]
    gray4 = ["0000", "0001", "0011", "0010", "0110", "0111", "0101", "0100",
             "1100", "1101", "1111", "1110", "1010", "1011", "1001", "1000"]

    def div(a, b, n, restauradora=True):
        d = M.division(a, b, n, restauradora).datos
        return d["cociente"], d["resto"]

    def ham7(recibida):
        d = C.hamming_decodificar(recibida).datos
        return d["sindrome"], d["corregida"], d["datos"]
    return {
        "CSUN222-Q3-P1": lambda: ham12(0x57, 0x536),
        "CSUN222-Q3-P2": lambda: ham12(0xAB, 0xA5F),
        "CSUN222-Q3-P3": lambda: ham12_dec(0x7C1, 6, 0x7C),
        "CSUN222-Q3-P4": lambda: ham12_dec(0x9DD, 9, 0x8B),
        "CSUN222-BOOTH-3X7": lambda: booth_ok(7, 3, 4, 21, [
            ("1100", "1001", 1), ("1110", "0100", 1), ("0010", "1010", 0), ("0001", "0101", 0)]),
        "CSUN222-BOOTH-3XM7": lambda: booth_ok(-7, 3, 4, -21, [
            ("0011", "1001", 1), ("0001", "1100", 1), ("1101", "0110", 0), ("1110", "1011", 0)]),
        "W552-HW5-P1A": lambda: booth_ok("0b00101001", "0b10011011", 8, -4141, [
            ("1110 1011", "1100 1101", 1), ("1111 0101", "1110 0110", 1),
            ("0000 1111", "0111 0011", 0), ("1111 0011", "0011 1001", 1),
            ("1111 1001", "1001 1100", 1), ("0001 0001", "0100 1110", 0),
            ("0000 1000", "1010 0111", 0), ("1110 1111", "1101 0011", 1)]),
        "W552-HW5-P1B": lambda: (M.booth("0b00101001", "0b10011011", 8, radix=4).datos["cifras"]
                                 == [-1, -1, 2, -2]
                                 and M.booth("0b00101001", "0b10011011", 8, radix=4)
                                 .datos["bits"] == "1110111111010011"),
        "W552-HW5-P2A": lambda: div(0b10110101, 0b1010, 8) == (18, 1),
        "W552-HW5-P2B": lambda: div(0b10110101, 0b1010, 8, False) == (18, 1),
        "PITT0447-E2-Q2": lambda: booth_ok(17, 3, 6, 51, [
            ("110111", "100001", 1), ("111011", "110000", 1), ("000110", "011000", 0),
            ("000011", "001100", 0), ("000001", "100110", 0), ("000000", "110011", 0)])
        and M.booth(17, 3, 6).datos["bits"] == "000000110011",
        "PITT0447-E2-Q4": lambda: div(17, 3, 5) == (5, 2),
        "PITT0447-E2-Q6": lambda: [c1(-5), c1(-10), c1(15)] == ["11010", "10101", "01111"],
        "PITT0447-E2-Q7": lambda: [c2(-11), c2(-15), c2(13)] == ["10101", "10001", "01101"],
        "PITT0447-E2-Q8": lambda: (recod(-19) == [0, 0, -1, 1, 0, -1, 1, -1]
                                   and recod(27) == [0, 0, 1, 0, -1, 1, 0, -1]
                                   and recod(62) == [0, 1, 0, 0, 0, 0, -1, 0]),
        "MTSU3080-Q8-1": lambda: C.lista_gray(4).datos["lista"] == gray4,
        "MTSU3080-Q8-2": lambda: C.gray_a_bin("10011010").valor == "11101100",
        "MTSU3080-Q8-3": lambda: C.bin_a_gray("10011010").valor == "11010111",
        "MTSU3080-Q8-4": lambda: (ham7("0101101") == (4, "0100101", "0101")
                                  and int(ham7("0101101")[2], 2) == 5),
        "MTSU3080-Q8-5": lambda: c2(-15, 8) == "11110001",
        "MTSU3080-Q8-6": lambda: E.decodificar("11110001", "c2").valor == "-15",
        "MTSU3080-Q8-7": lambda: (c2(4, 4) == "0100" and C.bcd("4").valor == "0100"
                                  and C.bin_a_gray("0100").valor == "0110"
                                  and C.bcd("4", "exceso3").valor == "0111"
                                  and C.hamming_codificar("0100").valor == "1001100"),
        "MTSU3080-Q8-8": lambda: C.bcd("7", "aiken").valor == "1101" and C.bcd("2", "aiken").valor == "0010",
    }


def _cerca(valor, oficial: str) -> bool:
    """El valor exacto del motor frente a un decimal impreso en la solución: tolerancia de
    **una unidad de la última cifra impresa** (las soluciones de Oakland truncan unas veces y
    redondean otras; media unidad no bastaría con el truncado)."""
    from decimal import Decimal
    d = Decimal(oficial)
    unidad = Fraction(1) * Fraction(Decimal(1).scaleb(d.as_tuple().exponent))
    return abs(Fraction(valor) - Fraction(d)) <= unidad


def _tercera():
    """Tercera vuelta de DL-6 (2026-11-29): CRC (TUM INHN0012 tutorial 5, KFUPM COE-540
    quiz 3), coma fija e IEEE 754 con subnormales, double y NaN (Oakland ECE-5736 HW1, otoño
    de 2018), códigos de línea (UBC ELEX 3525 quiz 2, 2022), temporización (6.004 2009
    tutorial 4), distancia (UCSD CSE 123 HW1, 2014) y bases (CSUN COMP 222 quiz 1). Los
    circuitos del tutorial 4 se dibujan con la API del editor (lectura nuestra del esquema)."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.calc import bases as B
    from academic_core.domain.digital.calc import codigos as C
    from academic_core.domain.digital.calc import enteros as E
    from academic_core.domain.digital.calc import ieee754 as I
    from academic_core.domain.digital.calc import lineas as L
    from academic_core.domain.digital.calc import varias as V

    div = lambda a, g: C.division_mod2(a, g).datos
    cf = lambda v, m, n: V.coma_fija(v, m, n).datos

    def rango_ok(m, n, lo, hi, lsb):
        d = cf("0", m, n)
        return d["rango"][0] == Fraction(lo) and _cerca(d["rango"][1], hi) and d["lsb"] == Fraction(lsb)

    def dec(hexa, nombre, oficial):
        d = I.decodificar(hexa, nombre).datos
        if oficial == "NaN":
            return "nan" in d["clase"]
        return d["clase"] in ("normal", "subnormal") and _cerca(d["valor"], oficial)

    def fmt(nombre, mn, mx, e, sig):
        f = I.formato(nombre)
        return (_cerca(f.minimo_normal, mn) and _cerca(f.maximo, mx)
                and (f.emin, f.emax) == e and _cerca(f.significando_max, sig))

    def nrzi(datos, esperados):
        r = L.codificar_linea(datos, "nrz_i", relleno=6)
        niveles = ["H" if v > 0 else "L" for v in r.datos["niveles"][::2]]
        return r.verificado is True and "".join(niveles) == esperados and r.datos["rellenos"] == [10]

    def t04_p1():
        d = DigitalDesign()
        a, b = d.add_input(), d.add_input()
        inv, n1, an, n2, o, nd = (d.add_gate(t) for t in ("NOT", "NOR", "AND", "NOR", "OR", "NAND"))
        out = d.add_output()
        for s_, g, p in ((b, inv, 0), (a, n1, 0), (inv, n1, 1), (a, an, 0), (b, an, 1), (n1, n2, 0),
                         (an, n2, 1), (a, o, 0), (b, o, 1), (n2, nd, 0), (o, nd, 1), (nd, out, 0)):
            d.connect(s_, g, p)
        return d.datos_planos()

    def t04_p4():
        d = DigitalDesign()
        a, b = d.add_input(), d.add_input()
        g1, g2, g3, g4 = (d.add_gate("NAND") for _ in range(4))
        inv, out = d.add_gate("NOT"), d.add_output()
        for s_, g, p in ((a, g1, 0), (b, g1, 1), (a, g2, 0), (g1, g2, 1), (b, inv, 0), (g1, g3, 0),
                         (inv, g3, 1), (g2, g4, 0), (g3, g4, 1), (g4, out, 0)):
            d.connect(s_, g, p)
        return d.datos_planos()

    def circuito_x(extra=False):
        d = DigitalDesign()
        a1, b1, a2, b2 = (d.add_input() for _ in range(4))
        g1, g2, g3, g4, g5 = (d.add_gate("AND") for _ in range(5))
        x1, x2 = d.add_gate("XOR"), d.add_gate("XOR")
        p1, p2, p4, p8 = (d.add_output() for _ in range(4))
        for s_, g, p in ((a1, g1, 0), (b1, g1, 1), (a2, g2, 0), (b1, g2, 1), (a1, g3, 0), (b2, g3, 1),
                         (a2, g4, 0), (b2, g4, 1), (g2, x1, 0), (g3, x1, 1), (g2, g5, 0), (g3, g5, 1),
                         (g4, x2, 0), (g5, x2, 1), (x1, p2, 0), (x2, p4, 0)):
            d.connect(s_, g, p)
        if extra:                       # P1 → AND → AND → P1' y P8 → AND → P8' (entradas unidas)
            h1, h2, h3 = (d.add_gate("AND") for _ in range(3))
            for s_, g in ((g1, h1), (h1, h2), (g5, h3)):
                d.connect(s_, g, 0)
                d.connect(s_, g, 1)
            d.connect(h2, p1, 0)
            d.connect(h3, p8, 0)
        else:
            d.connect(g1, p1, 0)
            d.connect(g5, p8, 0)
        return d.datos_planos()

    tp1 = {"NOT": 15, "NAND": 30, "AND": 50, "NOR": 30, "OR": 50}
    tc1 = {"NOT": 3, "NAND": 5, "AND": 12, "NOR": 5, "OR": 12}
    tr1 = {"NOT": 8, "NAND": 11, "AND": 13, "NOR": 7, "OR": 9}
    tp4 = {"NOT": 1, "NAND": 2, "NOR": 2}
    tc4 = {"NOT": Fraction(1, 2), "NAND": Fraction(1, 2), "NOR": Fraction(1, 2)}
    tr4 = {"NOT": Fraction(7, 10), "NAND": Fraction(6, 5), "NOR": Fraction(6, 5)}
    txp, txc = {"AND": 2, "XOR": 3}, {"AND": 1, "XOR": 2}

    def _t(r, *claves):
        return tuple(list(r.datos[k].values()) if k == "subida" else r.datos[k] for k in claves)

    def tiempos(circ, tp, tc, tr=None, est=None):
        return V.retardo(*circ, tp, tc, tr, est)

    def t04_p4d():
        from academic_core.domain.digital.boolean.simplify import simplificar
        mini = simplificar(parse_expr("NAND(NAND(A,NAND(A,B)),NAND(NAND(A,B),B'))"))
        d = DigitalDesign()
        b_, inv, out = d.add_input(), d.add_gate("NOT"), d.add_output()
        d.connect(b_, inv, 0)
        d.connect(inv, out, 0)
        return mini.final == parse_expr("B'") and V.retardo(*d.datos_planos(), tp4).datos["total"] == 1

    return {
        "TUM-T5-1B": lambda: (C.crc("10101100", width=3, poly=0b001).datos["bits"] == "011"
                              and div("10101100000", "1001") == {"cociente": "10111011", "resto": "011",
                                                                 "multiplo": False}),
        "TUM-T5-1C": lambda: C.crc("10101100", width=3, poly=0b001).datos["trama"] == "10101100011",
        "TUM-T5-1E": lambda: div("10001100011", "1001")["resto"] == "100",
        "TUM-T5-1F": lambda: div("10010000000", "1001")["multiplo"] is True,
        "TUM-T5-1G": lambda: div("00001000000", "1001")["resto"] == div("00000001000", "1001")["resto"] == "001",
        "KFUPM540-Q3-B": lambda: div("11010111110010", "10011") == {
            "cociente": "1100001110", "resto": "0000", "multiplo": True},
        "KFUPM540-Q3-D": lambda: div("11110111110110", "10011") == {
            "cociente": "1110010100", "resto": "1010", "multiplo": False},
        "OAK5736-HW1-P3A": lambda: (V.formato_minimo("-128.87", "127.12", "0.0015").datos["n"],
                                    V.formato_minimo("-128.87", "127.12", "0.0015").datos["p"]) == (19, 10),
        "OAK5736-HW1-P3B": lambda: (V.formato_minimo("-255.12", "256.91", "0.0025").datos["n"],
                                    V.formato_minimo("-255.12", "256.91", "0.0025").datos["p"]) == (19, 9),
        "OAK5736-HW1-P3C": lambda: ([cf("-128.1875", 8, 4)["bits"], cf("-78.1255", 7, 3)["bits"],
                                     cf("-34.625", 6, 3)["bits"], cf("207.3125", 8, 4)["bits"]]
                                    == ["1011111111101", "10110001111", "1011101011", "0110011110101"]),
        "OAK5736-HW1-P4A": lambda: (rango_ok(2, 9, -4, "3.998046875", "0.001953125")
                                    and rango_ok(4, 11, -16, "15.99951171", "0.00048828125")
                                    and rango_ok(8, 15, -256, "255.999969", "0.000030517578125")),
        "OAK5736-HW1-P4B": lambda: (fmt("e8m6", "1.1754E-38", "3.37623E38", (-126, 127), "1.984375")
                                    and fmt("e10m13", "2.9833E-154", "1.34069E154", (-510, 511),
                                            "1.9998779296875")
                                    and I.formato("e15m32").minimo_normal == Fraction(1, 2**16382)
                                    and I.formato("e15m32").maximo == (2 - Fraction(1, 2**32)) * 2**16383
                                    and (I.formato("e15m32").emin, I.formato("e15m32").emax) == (-16382, 16383)
                                    and _cerca(I.formato("e15m32").significando_max, "1.9999999997671")),
        "OAK5736-HW1-P5-S1": lambda: dec("0x90DBD800", "single", "-8.6713E-29"),
        "OAK5736-HW1-P5-S2": lambda: (dec("0x800BEEF0", "single", "-1.09590508E-39")
                                      and I.decodificar("0x800BEEF0").datos["clase"] == "subnormal"),
        "OAK5736-HW1-P5-S3": lambda: dec("0x3CF398C0", "single", "0.029735922"),
        "OAK5736-HW1-P5-S4": lambda: dec("0x7F85B0AC", "single", "NaN"),
        "OAK5736-HW1-P5-S5": lambda: dec("0x70DECADE", "single", "5.5160738E29"),
        "OAK5736-HW1-P5-S6": lambda: dec("0x90BEE950", "single", "-7.53008094E-29"),
        "OAK5736-HW1-P5-D1": lambda: dec("0xDECAFC0FFEE80000", "double", "-4.3130468E148"),
        "OAK5736-HW1-P5-D2": lambda: dec("0x49A5DEAF8FAD8000", "double", "6.24274325E46"),
        "OAK5736-HW1-P5-D3": lambda: dec("0xFFFACADE19801990", "double", "NaN"),
        "OAK5736-HW1-P5-D4": lambda: dec("0xACCEDE90BEAD5000", "double", "-7.3994507E-93"),
        "OAK5736-HW1-P5-D5": lambda: (dec("0x8009BEBEFACE8000", "double", "-1.35522317E-308")
                                      and I.decodificar("0x8009BEBEFACE8000", "double").datos["clase"]
                                      == "subnormal"),
        "OAK5736-HW1-P5-D6": lambda: dec("0x70800FEDCAB09000", "double", "7.97980496E233"),
        "UBC3525-Q2-2": lambda: L.decodificar_linea(
            [-1, 1, -1, 1, 1, -1, 1, -1, -1, 1, -1, 1, -1, 1, 1, -1], "manchester_dif")[1:]
        == [0, 1, 0, 1, 0, 0, 1],
        "UBC3525-Q2-3A": lambda: nrzi("00110000000101", "LLHLLLLLLLHHLLH"),
        "UBC3525-Q2-3B": lambda: nrzi("01010000000101", "LHHLLLLLLLHHLLH"),
        "T04-P1C": lambda: _t(tiempos(t04_p1(), tp1, tc1, tr1), "total", "t_cd", "subida")
        == (110, 15, [11]),
        "T04-P4ABC": lambda: _t(tiempos(t04_p4(), tp4, tc4, tr4), "total", "t_cd", "subida")
        == (6, 1, [Fraction(6, 5)]),
        "T04-P4D-TPD": t04_p4d,
        "T04-P6B": lambda: _t(tiempos(circuito_x(), txp, txc, est=5), "t_cd", "total", "periodo_entradas")
        == (1, 7, 11),
        "T04-P6C": lambda: _t(tiempos(circuito_x(True), txp, txc, est=5), "t_cd", "total",
                              "periodo_entradas") == (3, 7, 9),
        "UCSD123-HW1-7": lambda: _cap(C.codigo(["00000", "10101", "11010", "01111"])) == (3, 2, 1),
        "CSUN222-Q1-1A4": lambda: ([B.convertir("1111000", 2, b).valor for b in (10, 8, 16)]
                                   == ["120", "170", "78"]),
        "CSUN222-Q1-5A6": lambda: (B.convertir("FE4A", 16, 2).valor == "1111111001001010"
                                   and B.convertir("FE4A", 16, 8).valor == "177112"),
        "Q09-1B": lambda: E.codificar(-6, 4, "c2").datos["bits"] == "1010",
        "Q09-1C": lambda: sum(C.distancia("10110010", format(w, "08b")).valor == "1" for w in range(256)) == 8,
    }


def _cuarta():
    """Cuarta vuelta de DL-6 (2026-11-29): aritmética en coma fija y rango dinámico (Oakland
    ECE-5736 HW1 2018 y ECE-4710 parcial 2024), operaciones single con truncado y con un
    subnormal (ECE-4710), UTF-8 (UBC ELEX 3525, 2014–2022) y codificación en formatos
    pequeños con subnormales, redondeo al par y hacia arriba (CMU 15-213, 2005–2012)."""
    from academic_core.domain.digital.calc import ieee754 as I
    from academic_core.domain.digital.calc import lineas as L
    from academic_core.domain.digital.calc import varias as V

    def fx(a, b, op, bits, signo=True, x=None):
        return V.fx_operacion(a, b, op, signo, x).datos["bits"] == bits

    def fx_valor(a, b, op, valor, x):
        return V.fx_operacion(a, b, op, True, x).datos["valor"] == Fraction(valor)

    def utf8(cp, hexa):
        return L.texto_a_bytes(chr(cp)).valor == hexa

    def dec_utf8(hexa, puntos, saltados):
        d = L.bytes_a_texto(hexa, "saltar").datos
        return d["puntos"] == puntos and d["saltados"] == saltados

    def op32(a, b, o, esperado):
        return I.operacion(a, b, o, "single", "rtz").datos["patron"] == esperado

    def sin_signo(valor, fmt, modo, bits):
        """Formato sin bit de signo (CMU): se codifica el valor no negativo en el formato con
        signo del motor y se quita el bit de signo, que vale 0."""
        b = I.codificar(valor, fmt, modo).datos["bits"]
        return b[0] == "0" and b[1:] == bits

    def valor_de(bits_sin_signo, fmt):
        return I.decodificar("0b0" + bits_sin_signo, fmt).datos["valor"]

    def cmu_f05():
        filas = (("1011110", "15/2", "1001111", "15/2"), ("0101001", "25/32", "0110101", "13/16"),
                 ("1101111", "31/2", "1011000", "16"), ("0000001", "1/64", "0001000", "1/64"))
        for a, va, b, vb in filas:
            v = valor_de(a, "e3m4")
            if v != Fraction(va) or not sin_signo(str(v), "e4m3", "rup", b):
                return False
            if valor_de(b, "e4m3") != Fraction(vb):
                return False
        return True

    def tabla_rne(fmt, filas):
        for valor, bits, redondeado in filas:
            if not sin_signo(valor, fmt, "rne", bits) or valor_de(bits, fmt) != Fraction(redondeado):
                return False
        return True

    def cmu_f12():
        filas = (("1", "001100", "001000"), ("1/2", "001000", "000100"), ("11/8", "001110", "001011"))
        return all(I.codificar(v, "e3m2").datos["bits"] == a and I.codificar(v, "e2m3").datos["bits"] == b
                   for v, a, b in filas)

    def mt_p2d():
        d = I.decodificar("0xECE4710A").datos
        return d["bits"] == "1" + "11011001" + "11001000111000100001010"

    return {
        "OAK5736-HW1-P1-U1": lambda: fx("1.10010", "0.101001", "+", "10.001101", False),
        "OAK5736-HW1-P1-U2": lambda: fx("1.10101", "0.0100111", "-", "1.0101101", False),
        "OAK5736-HW1-P1-U3": lambda: fx("10.1011", "1.1101", "+", "100.1000", False),
        "OAK5736-HW1-P1-U4": lambda: fx("100.1", "0.0100101", "+", "100.1100101", False),
        "OAK5736-HW1-P1-S1": lambda: fx("10.101", "1.10101", "+", "10.01001"),
        "OAK5736-HW1-P1-S2": lambda: fx("0.0011", "1.101101", "-", "0.011111"),
        "OAK5736-HW1-P1-S3": lambda: fx("1001.0111", "111.01001", "-", "1010.00101"),
        "OAK5736-HW1-P1-S4": lambda: fx("101.1101", "1.1010011", "+", "101.0111011"),
        "OAK5736-HW1-P2-M1": lambda: fx("01.101", "1.101001", "*", "1.011010101"),
        "OAK5736-HW1-P2-M2": lambda: fx("100.001", "01.10001", "*", "1010.00010001"),
        "OAK5736-HW1-P2-M3": lambda: fx("110.000", "10.10101", "*", "010.10110000"),
        "OAK5736-HW1-P2-M4": lambda: fx("0.11001", "11.11011", "*", "1.1110000011"),
        "OAK5736-HW1-P2-D1": lambda: fx("101.0101", "1.101", "/", "0111.0010", x=4),
        "OAK5736-HW1-P2-D2": lambda: fx("1.1011", "1.01101", "/", "0.1000", x=4),
        "OAK5736-HW1-P2-D3": lambda: fx("10.0101", "01.11", "/", "1.0001", x=4),
        "OAK5736-HW1-P2-D4": lambda: fx("0.10100", "110.101", "/", "1.1001", x=4),
        "OAK5736-HW1-P4A-DB": lambda: all(_cerca(V.coma_fija("0", m, n).datos["rango_dinamico_db"], db)
                                          for m, n, db in ((2, 9, "66.2266"), (4, 11, "90.3089"),
                                                           (8, 15, "138.4738"))),
        "OAK4710-MT-P1A": lambda: fx("1.0111", "1.101010", "+", "1.000110"),
        "OAK4710-MT-P1B": lambda: fx("1.010110", "1000.0101", "-", "0111.000010"),
        "OAK4710-MT-P1C": lambda: fx("01.11111", "0.10011", "+", "010.10010"),
        "OAK4710-MT-P1D": lambda: fx("10.101", "1.01101", "*", "0.11010001"),
        "OAK4710-MT-P1E": lambda: fx("0.111", "1.0101", "*", "1.0110011"),
        "OAK4710-MT-P1F": lambda: fx_valor("01.011", "1.011", "/", "-2.1875", 5),
        "OAK4710-MT-P2A": lambda: V.coma_fija("-33.375", 3, 4, True, "truncar").datos["bits"] == "10000000",
        "OAK4710-MT-P2B": lambda: V.coma_fija("17.875", 3, 4, True, "truncar").datos["bits"] == "01111111",
        "OAK4710-MT-P2C": lambda: (V.coma_fija("0", 5, 4).datos["rango"] == (-32, 32 - Fraction(1, 16))
                                   and V.coma_fija("0", 5, 4).datos["lsb"] == Fraction(1, 16)),
        "OAK4710-MT-P2D": mt_p2d,
        "OAK4710-MT-P3A": lambda: op32("0x4F480000", "0xD0A90000", "+", 0xD0900000),
        "OAK4710-MT-P3B": lambda: op32("0xC1500000", "0xC36A0000", "-", 0x435D0000),
        "OAK4710-MT-P3C": lambda: (op32("0xFABC0000", "0x80400000", "*", 0x3B3C0000)
                                   and I.decodificar("0x80400000").datos["clase"] == "subnormal"),
        "OAK4710-MT-P3D-SIG": lambda: fx("1.0111", "1.1", "/", "0.1111", False, x=4),
        "UBC3525-A1-14-Q3": lambda: utf8(0x7334, "E7 8C B4"),
        "UBC3525-A1-14-Q4": lambda: dec_utf8("95 94 D3 82 81", [0x04C2], [0, 1, 4]),
        "UBC3525-S1-15-Q3": lambda: utf8(0x1234, "E1 88 B4"),
        "UBC3525-S1-15-Q4": lambda: dec_utf8("E5 93 B2", [0x54F2], []),
        "UBC3525-EX-17-1": lambda: utf8(0x00B5, "C2 B5") and utf8(0x00C6, "C3 86"),
        "UBC3525-M1-18-2": lambda: utf8(0x263A, "E2 98 BA") and utf8(0x23F0, "E2 8F B0"),
        "UBC3525-S1-18-3": lambda: dec_utf8("E1 A2 84 BE E3 81 AE 45 8A D0 B7",
                                            [0x1884, 0x306E, 0x45, 0x437], [3, 8]),
        "UBC3525-Q1-20-3": lambda: utf8(0x0416, "D0 96"),
        "UBC3525-M1-22-2": lambda: utf8(0x5353, "E5 8D 93") and utf8(0x96FB, "E9 9B BB"),
        "UBC3525-Q1-22-1": lambda: utf8(0x16B4, "E1 9A B4") and utf8(0x16E0, "E1 9B A0"),
        "CMU213-F05-P2": cmu_f05,
        "CMU213-F10-P2": lambda: tabla_rne("e3m2", (("1", "01100", "1"), ("12", "11010", "12"),
                                                    ("11", "11010", "12"), ("1/8", "00010", "1/8"),
                                                    ("7/32", "00100", "1/4"))),
        "CMU213-F11-P3": lambda: tabla_rne("e3m2", (("3", "10010", "3"), ("9", "11000", "8"),
                                                    ("3/16", "00011", "3/16"), ("15/2", "11000", "8"))),
        "CMU213-F12-P3": cmu_f12,
    }


def _quinta():
    """Quinta vuelta de DL-6 (2026-11-29): código 2-de-5 (Universität Bremen, Channel Coding I,
    soluciones SS 2015, ejercicio 3.1) y codificación BCD de una suma hexadecimal (University of
    Utah ECE 1250, Practice Exam #3, Prob 3a)."""
    from academic_core.domain.digital.calc import bases as B
    from academic_core.domain.digital.calc import codigos as C

    # Orden de la tabla de la solución (índices 1…10) y su matriz de distancias.
    palabras = ["11000", "10100", "10010", "10001", "01100",
                "01010", "01001", "00110", "00101", "00011"]
    matriz = ["0222222444", "2022244224", "2202424242", "2220442422", "2244022224",
              "2424202242", "2442220422", "4224224022", "4242242202", "4422422220"]

    def bremen_a():
        r = C.codigo(palabras)
        motor = {C.bcd(str(d), "2de5").valor for d in range(10)}
        return (motor == set(palabras) and r.datos["lineal"] is False
                and C.codigo(["11000", "00011", "11011"]).datos["lineal"] is False
                and "11011" not in motor)

    def bremen_b():
        d = [[int(C.distancia(a, b).valor) for b in palabras] for a in palabras]
        return (d == [[int(c) for c in fila] for fila in matriz]
                and all(fila.count(2) == 6 and fila.count(4) == 3 for fila in d)
                and C.codigo(palabras).datos["dmin"] == 2)

    def utah():
        suma = B.aritmetica("A3", "7F", "+", 16)
        return (suma.datos["valor"] == 290 and C.bcd("290").valor == "0010 1001 0000"
                and B.convertir(suma.valor, 16, 2).valor == "100100010")

    return {"BREMEN-CC1-31A": bremen_a, "BREMEN-CC1-31B": bremen_b, "UTAH1250-PX3-3A": utah}


def _cap(r):
    return r.datos["dmin"], r.datos["detecta"], r.datos["corrige"]


def _sudoku_todas():
    """Las 512 palabras válidas del código de la hoja L01 (3×3 datos, paridad impar por
    filas, columnas y global), construidas por la definición del enunciado."""
    out = []
    for u in range(512):
        d = [[(u >> (3 * i + j)) & 1 for j in range(3)] for i in range(3)]
        filas = [r + [(sum(r) + 1) % 2] for r in d]
        col = [(sum(d[i][j] for i in range(3)) + 1) % 2 for j in range(3)]
        tot = (sum(sum(f) for f in filas) + sum(col) + 1) % 2
        out.append("".join("".join(map(str, f)) for f in filas) + "".join(map(str, col)) + str(tot))
    return out


DL6_IDS = ["T01-P4A", "T01-P4B-CERO", "T01-P4B-MAX", "T01-P4B-MIN", "T01-P4C-37", "T01-P4C-32768",
           "T01-P4C-BIN", "T01-P4D-1", "T01-P4D-2", "T01-P4D-3", "T01-P4D-4", "T01-P4D-5",
           "T01-P4D-6", "T01-P5A", "T01-P5B-1", "T01-P5B-2", "T01-P5B-3", "T01-P5B-4", "T01-P5D",
           "T01-P6B", "W17-L01-2A", "W17-L01-2B", "W17-L01-2C", "W17-L01-2D", "W17-L01-2E",
           "W17-L01-2F", "W17-L01-2G", "W17-L01-2H", "W17-L01-2I-1", "W17-L01-2I-2", "W17-L01-2J",
           "W17-L01-2K", "W17-L01-4A", "W17-L01-4B", "W17-L01-4C", "W17-L01-4D", "W17-L01-4E",
           "W17-L01-4F", "W17-L01-4G", "W17-L01-4H", "W17-L01-4I", "W17-L01-4J", "W17-L01-4K",
           "UW351-S3-I1A", "UW351-S3-I1B", "UW351-S3-I1C", "UW351-S3-I1D", "UW351-S3-I2",
           "UW351-S3-I3", "UW351-S3-F1", "UW351-S3-F2", "UW351-S3-F3", "UW351-S3-F4A",
           "UW351-S3-F4B", "UW351-S3-F4C", "UW351-S3-F5E", "UW351-S3-F5F", "UW351-S3-F5G",
           "UW351-S3-F6-ASOC", "UW351-S3-F6-DIST", "UW351-S3-F6-CUM",
           "CSUN222-Q3-P1", "CSUN222-Q3-P2", "CSUN222-Q3-P3", "CSUN222-Q3-P4",
           "CSUN222-BOOTH-3X7", "CSUN222-BOOTH-3XM7", "W552-HW5-P1A", "W552-HW5-P1B",
           "W552-HW5-P2A", "W552-HW5-P2B", "PITT0447-E2-Q2", "PITT0447-E2-Q4", "PITT0447-E2-Q6",
           "PITT0447-E2-Q7", "PITT0447-E2-Q8", "MTSU3080-Q8-1", "MTSU3080-Q8-2", "MTSU3080-Q8-3",
           "MTSU3080-Q8-4", "MTSU3080-Q8-5", "MTSU3080-Q8-6", "MTSU3080-Q8-7", "MTSU3080-Q8-8",
           "TUM-T5-1B", "TUM-T5-1C", "TUM-T5-1E", "TUM-T5-1F", "TUM-T5-1G", "KFUPM540-Q3-B",
           "KFUPM540-Q3-D", "OAK5736-HW1-P3A", "OAK5736-HW1-P3B", "OAK5736-HW1-P3C",
           "OAK5736-HW1-P4A", "OAK5736-HW1-P4B", "OAK5736-HW1-P5-S1", "OAK5736-HW1-P5-S2",
           "OAK5736-HW1-P5-S3", "OAK5736-HW1-P5-S4", "OAK5736-HW1-P5-S5", "OAK5736-HW1-P5-S6",
           "OAK5736-HW1-P5-D1", "OAK5736-HW1-P5-D2", "OAK5736-HW1-P5-D3", "OAK5736-HW1-P5-D4",
           "OAK5736-HW1-P5-D5", "OAK5736-HW1-P5-D6", "UBC3525-Q2-2", "UBC3525-Q2-3A",
           "UBC3525-Q2-3B", "T04-P1C", "T04-P4ABC", "T04-P4D-TPD", "T04-P6B", "T04-P6C",
           "UCSD123-HW1-7", "CSUN222-Q1-1A4", "CSUN222-Q1-5A6", "Q09-1B", "Q09-1C",
           "OAK5736-HW1-P1-U1", "OAK5736-HW1-P1-U2", "OAK5736-HW1-P1-U3", "OAK5736-HW1-P1-U4",
           "OAK5736-HW1-P1-S1", "OAK5736-HW1-P1-S2", "OAK5736-HW1-P1-S3", "OAK5736-HW1-P1-S4",
           "OAK5736-HW1-P2-M1", "OAK5736-HW1-P2-M2", "OAK5736-HW1-P2-M3", "OAK5736-HW1-P2-M4",
           "OAK5736-HW1-P2-D1", "OAK5736-HW1-P2-D2", "OAK5736-HW1-P2-D3", "OAK5736-HW1-P2-D4",
           "OAK5736-HW1-P4A-DB", "OAK4710-MT-P1A", "OAK4710-MT-P1B", "OAK4710-MT-P1C",
           "OAK4710-MT-P1D", "OAK4710-MT-P1E", "OAK4710-MT-P1F", "OAK4710-MT-P2A",
           "OAK4710-MT-P2B", "OAK4710-MT-P2C", "OAK4710-MT-P2D", "OAK4710-MT-P3A",
           "OAK4710-MT-P3B", "OAK4710-MT-P3C", "OAK4710-MT-P3D-SIG", "UBC3525-A1-14-Q3",
           "UBC3525-A1-14-Q4", "UBC3525-S1-15-Q3", "UBC3525-S1-15-Q4", "UBC3525-EX-17-1",
           "UBC3525-M1-18-2", "UBC3525-S1-18-3", "UBC3525-Q1-20-3", "UBC3525-M1-22-2",
           "UBC3525-Q1-22-1", "CMU213-F05-P2", "CMU213-F10-P2", "CMU213-F11-P3", "CMU213-F12-P3",
           "BREMEN-CC1-31A", "BREMEN-CC1-31B", "UTAH1250-PX3-3A",
           "HH2E-5-29A", "HH2E-5-29B", "HH2E-5-29C", "HH2E-5-35A", "HH2E-5-35B", "HH2E-5-35C"]


_DL6_DISCREPA = {
    "OAK5736-HW1-P5-S6": ("discrepa: la solución da −1.491486191 × 2^−94 = −7.53008094e−29, pero su "
                          "propia mantisa 1.0111110111010010101 vale 1.4914951324…; el motor y la "
                          "FPU (struct) dan −7.5301260820e−29"),
}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=pytest.mark.xfail(strict=True, reason=_DL6_DISCREPA[c]))
                                 if c in _DL6_DISCREPA else c for c in DL6_IDS])
def test_dl6_calculadoras_frente_a_las_respuestas_oficiales(cid):
    assert _dl6(cid)() is True, cid


# =====================================================================================
# DL-5: motor ampliado con retardos (tutorial 4, P5: formas de onda con puertas no laxas y laxas)
# =====================================================================================

def _dl5_t04_p5(laxa: bool):
    """Circuito de la figura de P5 (lectura nuestra del esquema): X = ¬A·¬D, Y = D·B,
    Z = ¬D·C, W = Y + Z, Q = X + W; tpd = 10 ns y tcd = 1 ns en cada componente; A, B, C y D
    a 1 mucho tiempo y D baja (aquí en t = 100). Devuelve, por señal, el valor justo antes y
    los cambios efectivos desde t = 100, desplazados a t = 0."""
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.digital2.analisis import cambios_efectivos
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    d = DigitalDesign("t04-p5")
    ent = {}
    for k in "ABCD":
        ent[k] = d.add_input()
        if k == "D":
            d.set_stimulus(ent[k], mode="pattern", start="0", step="100", states="HL")
        else:
            d.set_stimulus(ent[k], mode="const", initial="HIGH")
    na, nd = d.add_gate("NOT"), d.add_gate("NOT")
    d.connect(ent["A"], na, 0)
    d.connect(ent["D"], nd, 0)
    g = {k: d.add_gate(t) for k, t in (("X", "AND"), ("Y", "AND"), ("Z", "AND"), ("W", "OR"), ("Q", "OR"))}
    for (k, pin), src in {("X", 0): na, ("X", 1): nd, ("Y", 0): ent["D"], ("Y", 1): ent["B"],
                          ("Z", 0): nd, ("Z", 1): ent["C"], ("W", 0): g["Y"], ("W", 1): g["Z"],
                          ("Q", 0): g["X"], ("Q", 1): g["W"]}.items():
        d.connect(src, g[k], pin)
    els, wires = d.datos_planos()
    c, _ = desde_plano(els, wires, retardo=10, modelo="ventana", contaminacion=1, laxa=laxa)
    tr = Simulador(c).ejecutar()
    return {k: (tr.valor_en(g[k], 99),
                [(int(t) - 100, v) for t, v in cambios_efectivos(tr, g[k]) if t >= 100]) for k in g}


# Respuesta oficial leída de las dos figuras (rejilla de 2 ns/div; lectura nuestra en píxeles):
# zona sombreada = salida no válida (X); valores antes y después de la transición.
T04_P5_NO_LAXA = {"X": ("0", [(2, "X"), (20, "0")]), "Y": ("1", [(1, "X"), (10, "0")]),
                  "Z": ("0", [(2, "X"), (20, "1")]), "W": ("1", [(2, "X"), (30, "1")]),
                  "Q": ("1", [(3, "X"), (40, "1")])}
T04_P5_LAXA = dict(T04_P5_NO_LAXA, X=("0", []))
T06 = "MIT 6.004 S09, tutorial 6 sol., P4 (latch con un MUX laxo)"
T11 = "MIT 6.004 S09, tutorial 11 sol., A (buffers de tres estados en un bus)"


def _mux_laxo(d0, d1, s, tpd=10, tcd=1, laxa=True, red_q=None):
    """MUX2 de modelo ventana. ``d0``/``d1``/``s``: listas de cambios (instante, valor) con el
    valor inicial en t = 0. Si ``red_q`` es ``"d0"`` la salida se realimenta a d0 (el latch
    de P4: Q por d0, D por d1, G por s). Devuelve la traza."""
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    c = Circuito()
    entradas = {"d1": d1, "s": s} if red_q == "d0" else {"d0": d0, "d1": d1, "s": s}
    for r, cs in entradas.items():
        c.red(r, cs[0][1])
        c.estimulo(Estimulo(f"e_{r}", r, tuple(cs[1:]) or ((0, cs[0][1]),)))
    salida = "d0" if red_q == "d0" else "q"
    c.red(salida, d0[0][1] if red_q == "d0" else "U")
    c.puerta(Puerta("m", "MUX2", ("d0", "d1", "s"), salida, tpd, tpd, "ventana", tcd=tcd, laxa=laxa))
    return Simulador(c).ejecutar(hasta=1000), salida


def _q_estable_desde(tr, red, t0):
    from academic_core.domain.digital.digital2.analisis import cambios_efectivos
    return not [x for x in cambios_efectivos(tr, red) if x[0] >= t0]


def _latch(ts=None, th=None, tpd=10, tcd=0, laxa=True):
    """Latch de P4: G baja en t = 100. Preparación: D pasa de 0 a 1 en 100 − ts. Mantenimiento:
    D (a 1 desde siempre) pasa a 0 en 100 + th. ¿Q queda estable (y a 1) desde t = 100?"""
    if ts is not None:
        tr, q = _mux_laxo([(0, "0")], [(0, "0"), (100 - ts, "1")], [(0, "1"), (100, "0")],
                          tpd, tcd, laxa, red_q="d0")
    else:
        tr, q = _mux_laxo([(0, "1")], [(0, "1"), (100 + th, "0")], [(0, "1"), (100, "0")],
                          tpd, tcd, laxa, red_q="d0")
    return _q_estable_desde(tr, q, 100) and tr.valor_en(q, 1000) == "1"


def _t06_p4a():
    # d0 = d1 = 1 estables mucho tiempo: s cambia y la salida no se mueve.
    tr, q = _mux_laxo([(0, "1")], [(0, "1")], [(0, "0"), (100, "1"), (103, "0"), (150, "1")])
    ok = _q_estable_desde(tr, q, 50) and tr.valor_en(q, 1000) == "1"
    # Necesidad: si d1 acaba de hacerse igual a d0 (menos de tpd antes), sí se invalida.
    tr2, q2 = _mux_laxo([(0, "1")], [(0, "0"), (95, "1")], [(0, "0"), (100, "1")])
    return ok and not _q_estable_desde(tr2, q2, 100)


def _t06_p4b():
    a, qa = _mux_laxo([(0, "1")], [(0, "0"), (100, "1"), (104, "0")], [(0, "0")])   # s = 0, d0 fijo
    b, qb = _mux_laxo([(0, "0"), (100, "1"), (104, "0")], [(0, "1")], [(0, "1")])   # s = 1, d1 fijo
    return _q_estable_desde(a, qa, 50) and _q_estable_desde(b, qb, 50)


def _t06_p4c():
    from academic_core.domain.digital.digital2.analisis import cambios_efectivos
    tr, q = _mux_laxo([(0, "0")], [(0, "0"), (100, "1")], [(0, "1")], tpd=10, tcd=2, red_q="d0")
    cs = [x for x in cambios_efectivos(tr, q) if x[0] >= 100]
    return tr.valor_en(q, 110) == "1" and all(102 <= t <= 110 for t, _ in cs)


def _t06_p4d():
    exacto = _latch(ts=21) and not _latch(ts=19)                    # tcd = 0: frontera en 2·tpd
    suficiente = all(_latch(ts=21, tcd=k) for k in range(11))      # ts > 2·tpd vale con cualquier tcd
    return exacto and suficiente and not _latch(ts=11)              # tpd < ts < 2·tpd no basta


def _t06_p4e():
    return (_latch(th=11) and not _latch(th=9)
            and all(_latch(th=11, tcd=k) for k in range(11)))


def _t06_p4f():
    return not _latch(ts=100, laxa=False) and not _latch(th=100, laxa=False)


def _t06_p4g():
    return all(_latch(ts=21, tcd=k) and _latch(th=11, tcd=k) for k in (0, 1, 3, 5, 10))


def _t11_a():
    """Tres buffers de tres estados (A, B y ALU) sobre un bus: con como mucho una habilitación
    no hay contención (nunca X); con dos o más, algún dato da X. Sin ninguna, el bus flota (Z)."""
    import itertools as it

    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    sin_conflicto, siempre_conflicto_posible = True, True
    for ens in it.product("01", repeat=3):
        xs = set()
        for ds in it.product("01", repeat=3):
            c = Circuito()
            c.red("bus", "Z")
            for k, (d, e) in enumerate(zip(ds, ens)):
                for r, v in ((f"d{k}", d), (f"e{k}", e)):
                    c.red(r, v)
                    c.estimulo(Estimulo(f"s_{r}", r, ((0, v),)))
                c.puerta(Puerta(f"b{k}", "BUFIF1", (f"d{k}", f"e{k}"), "bus", 1, 1))
            xs.add(Simulador(c).ejecutar().valor_en("bus", 10))
        n = ens.count("1")
        if n <= 1:
            sin_conflicto &= "X" not in xs and (xs == {"Z"} if n == 0 else xs == {"0", "1"})
        else:
            siempre_conflicto_posible &= "X" in xs
    return sin_conflicto and siempre_conflicto_posible


def _w17_p3(texto, lenient):
    from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
    inf = riesgos_estaticos(parse_expr(texto), "ABC")
    if lenient == "SAME":
        return inf.sin_riesgos
    return not inf.sin_riesgos and inf.arreglada() == parse_expr(lenient)


def _purdue_x_y_no_x(puerta, desde, hasta):
    """Purdue ECE 270 (primavera 2019), Practice Quiz 6 y Lab Quiz 6, preguntas 4 y 5: X entra
    a un inversor (A) y la puerta de dos entradas combina A y X. Se dibuja en el editor y se
    pregunta a la fachada por la transición de X (retardo en las puertas, como el cronograma
    de la solución). Devuelve la letra de la respuesta que corresponde al veredicto."""
    from academic_core.application import digital_lab
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    x, n, g = d.add_input(), d.add_gate("NOT"), d.add_gate(puerta)
    d.connect(x, n, 0)
    d.connect(n, g, 0)
    d.connect(x, g, 1)
    y = d.add_output()
    d.connect(g, y, 0)
    nx = d.plano().origen.get(x, x)
    t = digital_lab.analizar_transicion(d, f"{nx}={desde}", f"{nx}={hasta}")
    linea = next(ln for ln in t.splitlines() if ln.lstrip("⚠ ").startswith(d.plano().origen.get(y, y)))
    if "riesgo estático" in linea:
        return "B" if "(1 → 1" in linea else "A"          # (A) static-zero, (B) static-one
    if "riesgo dinámico" in linea:
        return "C"
    return "E" if "sin riesgo" in linea else "?"           # (E) none of the above


def _purdue_onda(puertas, entradas, esperado, desfase=100, via="simular"):
    """Cronograma oficial de Purdue ECE 270 con puertas de 10 ns (tPLH = tPHL), dibujado en el
    editor y simulado con ``digital_lab.simular_con_retardos`` (inercial). Las entradas se dan
    como (valor inicial, instantes de cambio) del cronograma; como la solución supone el estado
    inicial estable desde antes del cronograma, todo se desplaza ``desfase`` ns (el tiempo que
    tarda en asentarse el arranque) y se compara desde ahí. ``puertas``: nombre → (tipo,
    entradas por nombre). Devuelve True si todas las redes coinciden con el dibujo oficial.

    ``via="pasos"`` (DL-7): en lugar de la traza, usa la historia del paso a paso
    (``digital_lab.preparar_paso_a_paso``) y el estado de todas las redes al final de cada
    instante que repone ``Historia.tabla``; los cambios salen de comparar instantes seguidos."""
    from academic_core.application import digital_lab
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.digital2.analisis import cambios_efectivos
    d = DigitalDesign()
    ids = {}
    paso, n = 10, 26
    for nombre, (ini, cambios) in entradas.items():
        e = ids[nombre] = d.add_input()
        estados, v = [], ini
        for k in range(n):
            t = k * paso - desfase
            if t in cambios:
                v = 1 - v
            estados.append("H" if v else "L")
        d.set_stimulus(e, mode="pattern", start="0", step=str(paso), states="".join(estados))
    for nombre, (tipo, ins) in puertas.items():
        ids[nombre] = d.add_gate(tipo)
    for nombre, (_, ins) in puertas.items():
        for k, x in enumerate(ins):
            d.connect(ids[x], ids[nombre], k)
    if via == "pasos":
        h = digital_lab.preparar_paso_a_paso(d, "10", "inercial").historia
        tabla = h.tabla()
        ok = True
        for nombre, (ini, cambios) in esperado.items():
            red = ids[nombre]
            antes = [est[red] for t, est in tabla if t <= desfase][-1]
            cs, prev = [], antes
            for t, est in tabla:
                if t > desfase and est[red] != prev:
                    cs.append(int(t) - desfase)
                    prev = est[red]
            ok &= antes == str(ini) and cs == list(cambios)
        return ok
    r = digital_lab.simular_con_retardos(d, "10", "inercial")
    ok = True
    for nombre, (ini, cambios) in esperado.items():
        red = ids[nombre]
        cs = [(int(t) - desfase, v) for t, v in cambios_efectivos(r.traza, red) if t > desfase]
        ok &= r.traza.valor_en(red, desfase) == str(ini)
        ok &= [t for t, _ in cs] == list(cambios)
    return ok


_PURDUE_AB = {"W": ("NOT", ("A",)), "X": ("AND", ("W", "B")), "Y": ("NOT", ("B",)),
              "Z": ("AND", ("Y", "C")), "F": ("OR", ("X", "Z"))}
_PURDUE_XOR = {"A": ("NOT", ("X",)), "B": ("NOT", ("Y",)), "C": ("NAND", ("A", "Y")),
               "D": ("NAND", ("X", "B")), "F": ("NAND", ("C", "D"))}


def _purdue_xor_simultaneo():
    """Examen de práctica B, 16: X e Y cambian a la vez. El motor ve un riesgo estático de 1
    en las dos direcciones (y es de función: ninguna realización lo evita)."""
    from academic_core.domain.digital.digital2.carreras import carreras
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    c = Circuito()
    for r in ("X", "Y"):
        c.red(r, "0")
    for nombre, (tipo, ins) in _PURDUE_XOR.items():
        c.red(nombre)
    for nombre, (tipo, ins) in _PURDUE_XOR.items():
        c.puerta(Puerta(f"g{nombre}", tipo, ins, nombre))
    ok = True
    for a, b in (({"X": "0", "Y": "1"}, {"X": "1", "Y": "0"}),
                 ({"X": "1", "Y": "0"}, {"X": "0", "Y": "1"})):
        v = carreras(c, a, b, redes=["F"]).veredictos["F"]
        ok &= (v.tipo, v.inicial, v.finales) == ("estático", "1", ("1",))
        # Solo una cambiando: sin riesgo (no es «cualquier cambio», sino el simultáneo).
    for a, b in (({"X": "0", "Y": "1"}, {"X": "1", "Y": "1"}),
                 ({"X": "0", "Y": "1"}, {"X": "0", "Y": "0"})):
        ok &= carreras(c, a, b, redes=["F"]).veredictos["F"].tipo == "ninguno"
    return ok


def _purdue_xor_estatico():
    """Examen de práctica B, 15: con las entradas del cronograma (X ≠ Y siempre), F vale 1."""
    from academic_core.application import digital_lab
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    ids = {"X": d.add_input(), "Y": d.add_input()}
    for nombre, (tipo, _) in _PURDUE_XOR.items():
        ids[nombre] = d.add_gate(tipo)
    for nombre, (_, ins) in _PURDUE_XOR.items():
        for k, x in enumerate(ins):
            d.connect(ids[x], ids[nombre], k)
    o = d.add_output()
    d.connect(ids["F"], o, 0)
    nx, ny = (d.plano().origen.get(ids[k], ids[k]) for k in "XY")
    texto = digital_lab.analizar_transicion(d, f"{nx}=0, {ny}=1", f"{nx}=1, {ny}=0")
    return "(1 → 1" in texto and "riesgo estático (de función)" in texto


def _purdue_ph2_9_riesgo():
    """Deberes de práctica del módulo 2, 9: el riesgo marcado es el del cambio de B (1 → 0)
    con A = 0 y C = 1: estático de 1 y lógico (F = A'B + B'C, falta el consenso A'C)."""
    from academic_core.domain.digital.digital2.carreras import carreras
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    c = Circuito()
    for r in "ABC":
        c.red(r, "0")
    for nombre in _PURDUE_AB:
        c.red(nombre)
    for nombre, (tipo, ins) in _PURDUE_AB.items():
        c.puerta(Puerta(f"g{nombre}", tipo, ins, nombre))
    v = carreras(c, {"A": "0", "B": "1", "C": "1"}, {"A": "0", "B": "0", "C": "1"},
                 redes=["F"]).veredictos["F"]
    return (v.tipo, v.origen, v.inicial) == ("estático", "lógico", "1")


def _purdue_od(cual):
    """Purdue ECE 270 (2019), Practice Quiz 6 y Lab Quiz 6, 1–3: puertas NAND de drenador
    abierto (OD) con resistencias de pull-up, salidas unidas en F (AND cableado). Se dibuja en
    el editor (NAND_OD, PULLUP, etiquetas «F»), el motor ampliado da F para las 8 entradas
    (``evaluar5``) y Quine-McCluskey da las mínimas; se elige la opción que coincide."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    X, Y, Z = (d.add_input() for _ in range(3))

    def od(a, b):
        g = d.add("NAND_OD")
        d.connect(a, g, 0)
        d.connect(b, g, 1)
        return g

    def con_pullup(g):
        pu = d.add("PULLUP")
        d.connect(g, pu, 0)
        return g

    if cual == "PQ6":                       # X' (OD + pull-up); F = AND cableado de 3 NAND
        xn = con_pullup(od(X, X))
        fuentes = [od(xn, Z), od(X, Y), od(X, Z)]
    else:                                   # LQ6: Z' y X' (OD + pull-up)
        zn, xn = con_pullup(od(Z, Z)), con_pullup(od(X, X))
        fuentes = [od(zn, xn), od(xn, Y), od(X, Z)]
    for g in fuentes:
        lab = d.add_label("F")
        d.connect(g, lab, 0)
    con_pullup(d.add_label("F"))
    o = d.add_output()
    lf = d.add_label("F")
    d.connect(lf, o, 0)
    assert not [h for h in d.drc() if h.gravedad == "error"]
    vals = [d.evaluar5({X: m >> 2 & 1, Y: m >> 1 & 1, Z: m & 1})[o] for m in range(8)]
    assert set(vals) <= {"0", "1"}, vals
    unos = tuple(m for m in range(8) if vals[m] == "1")
    sop = [s.expr for s in _qm("XYZ", unos, "sop").soluciones]
    pos = [s.expr for s in _qm("XYZ", unos, "pos").soluciones]
    return unos, sop, pos


def _letra(motor, opciones):
    hits = [k for k, v in opciones.items() if v == motor or (isinstance(motor, list) and v in motor)]
    return hits[0] if len(hits) == 1 else "?"


_OD_OPCIONES = {
    # Opciones del enunciado (leídas de la imagen de la solución), en el formato del motor.
    "PQ6-1": {"A": (0, 2, 4), "B": (3, 5, 7), "C": (1, 3, 5, 6, 7), "D": (0, 1, 2, 4, 6)},
    "PQ6-2": {"A": "X*Y + X*Z + X'*Z", "B": "X'*Z' + Y'*Z'", "C": "Y*Z' + Y'*Z' + X'*Y'",
              "D": "Z + X*Y"},
    "PQ6-3": {"A": "(X + Z)*(Y + Z)", "B": "(X' + Y')*(X + Y)*(Y + Z')", "C": "Z'*(X' + Y')",
              "D": "(X' + Z')*(Y' + Z')"},
    # LQ6 1 da el conjunto OFF (ΠM): se compara con los ceros del motor.
    "LQ6-1": {"A": (0, 2, 4), "B": (1, 4, 6), "C": (0, 2, 3, 5, 7), "D": (1, 3, 5, 6, 7)},
    "LQ6-2": {"A": "X*Z' + X'*Y'*Z", "B": "X'*Z' + Y'*Z'", "C": "X'*Y + X'*Z' + X*Z",
              "D": "Z + X*Y"},
    "LQ6-3": {"A": "(X + Z)*(Y + Z)", "B": "(X + Y')*(X + Z)*(X' + Z')", "C": "Z'*(X' + Y')",
              "D": "(X' + Z')*(Y' + Z')"},
}


def _purdue_od_respuesta(cid):
    quiz, q = cid.split("-")
    unos, sop, pos = _purdue_od(quiz)
    ops = _OD_OPCIONES[cid]
    if q == "1":
        conjunto = unos if quiz == "PQ6" else tuple(m for m in range(8) if m not in unos)
        return _letra(conjunto, ops)
    exprs = {k: parse_expr(v) for k, v in ops.items()}
    return _letra(sop if q == "2" else pos, exprs)


def _maine_circuito(cubos, forma="sop"):
    """Realización en dos niveles (inversores para los literales negados, AND-OR u OR-AND)
    de una cubierta sobre A, B, C, en el motor ampliado."""
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    c = Circuito()
    for x in "ABC":
        c.red(x, "0")
        c.red(f"n{x}")
        c.puerta(Puerta(f"inv{x}", "NOT", (x,), f"n{x}"))
    terms = []
    for k, cubo in enumerate(cubos):
        lits = [x if v == "1" else f"n{x}" for x, v in zip("ABC", cubo) if v != "-"]
        if forma == "pos":                       # suma: literal negado donde el cubo dice 1
            lits = [f"n{x}" if v == "1" else x for x, v in zip("ABC", cubo) if v != "-"]
        t = c.red(f"t{k}")
        tipo = ("AND" if forma == "sop" else "OR") if len(lits) > 1 else "BUF"
        c.puerta(Puerta(f"g{k}", tipo, tuple(lits), t))
        terms.append(t)
    c.red("f")
    tipo = ("OR" if forma == "sop" else "AND") if len(terms) > 1 else "BUF"
    c.puerta(Puerta("salida", tipo, tuple(terms), "f"))
    return c


def _maine_transicion(cubos, desde, hasta):
    from academic_core.domain.digital.digital2.carreras import carreras
    a = dict(zip("ABC", desde))
    b = dict(zip("ABC", hasta))
    return carreras(_maine_circuito(cubos), a, b, redes=["f"]).veredictos["f"]


def _maine_dos_niveles(forma):
    """«SOP can only have static-1 hazards / POS can only have static-0 hazards» y «only
    circuits with more than two levels can have dynamic hazards»: comprobado para **todas**
    las cubiertas de 1, 2 y 3 términos sobre A, B, C (2 951) y todos los cambios de una
    variable."""
    import itertools as it

    from academic_core.domain.digital.digital2.carreras import carreras
    cubos = ["".join(t) for t in it.product("01-", repeat=3) if "".join(t) != "---"]
    tipos = set()
    for n in (1, 2, 3):
        for cub in it.combinations(cubos, n):
            c = _maine_circuito(cub, forma)
            for m in range(8):
                for j in range(3):
                    m2 = m ^ (1 << (2 - j))
                    a = {x: str(m >> (2 - i) & 1) for i, x in enumerate("ABC")}
                    b = {x: str(m2 >> (2 - i) & 1) for i, x in enumerate("ABC")}
                    v = carreras(c, a, b, redes=["f"]).veredictos["f"]
                    tipos.add((v.tipo, v.inicial if v.tipo == "estático" else None))
    return tipos


def _maine_a():
    """Ejemplo: f = AC' + BC, ABC de 111 a 110: «momentary 0»."""
    v = _maine_transicion(("1-0", "-11"), "111", "110")
    return (v.tipo, v.inicial, v.origen) == ("estático", "1", "lógico")


def _maine_b():
    """Arreglo: añadir AB («hazard-free»); `riesgos_estaticos` propone ese término."""
    from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
    sin = _maine_transicion(("1-0", "-11", "11-"), "111", "110").tipo == "ninguno"
    arreglo = riesgos_estaticos(parse_expr("A*C' + B*C"), "ABC").arreglada()
    return sin and arreglo == parse_expr("A*C' + B*C + A*B")


def _maine_hay_dinamico_con_mas_niveles():
    """La otra mitad: con más de dos niveles sí puede haberlo (f = x·(x' + x''), 3 niveles)."""
    from academic_core.domain.digital.digital2.carreras import carreras
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    c = Circuito()
    c.red("x", "0")
    for n in ("n1", "n2", "o", "f"):
        c.red(n)
    c.puerta(Puerta("inv1", "NOT", ("x",), "n1"))
    c.puerta(Puerta("inv2", "NOT", ("n1",), "n2"))
    c.puerta(Puerta("or", "OR", ("n1", "n2"), "o"))
    c.puerta(Puerta("and", "AND", ("x", "o"), "f"))
    return carreras(c, {"x": "0"}, {"x": "1"}).veredictos["f"].tipo == "dinámico"


_DL5_CASOS = {
    "T06-P4A": _t06_p4a, "T06-P4B": _t06_p4b, "T06-P4C": _t06_p4c, "T06-P4D": _t06_p4d,
    "T06-P4E": _t06_p4e, "T06-P4F": _t06_p4f, "T06-P4G": _t06_p4g, "T11-A": _t11_a,
    # Hoja 2017, P3: la SOP mínima oficial de F no es laxa y la laxa añade A'C; G: «SAME».
    "W17-P3-F-DL5": lambda: _w17_p3("A'*B' + B*C + B'*C'", "A'*B' + B*C + B'*C' + A'*C"),
    "W17-P3-G-DL5": lambda: _w17_p3("A'*B' + C'", "SAME"),
    # Purdue ECE 270, primavera 2019: respuestas oficiales (B), (E), (E), (A).
    "PURDUE270-PQ6-4": lambda: _purdue_x_y_no_x("NAND", "0", "1") == "B",
    "PURDUE270-PQ6-5": lambda: _purdue_x_y_no_x("NAND", "1", "0") == "E",
    "PURDUE270-LQ6-4": lambda: _purdue_x_y_no_x("NOR", "0", "1") == "E",
    "PURDUE270-LQ6-5": lambda: _purdue_x_y_no_x("NOR", "1", "0") == "A",
    # Purdue ECE 270, Learning Outcome 2, exámenes de práctica A y B (2019).
    "PURDUE270-EXA-5": lambda: _purdue_x_y_no_x("AND", "0", "1") == "A",
    "PURDUE270-EXB-4": lambda: _purdue_x_y_no_x("NOR", "1", "0") == "A",
    "PURDUE270-EXB-15": _purdue_xor_estatico,
    "PURDUE270-EXB-16": _purdue_xor_simultaneo,
    "PURDUE270-EXB-16-ONDA": lambda: _purdue_onda(
        _PURDUE_XOR, {"X": (0, (30, 70)), "Y": (1, (30, 70))},
        {"A": (1, (40, 80)), "B": (0, (40, 80)), "C": (0, (40, 90)), "D": (1, (50, 80)),
         "F": (1, (50, 60, 90, 100))}),
    # Deberes de práctica del módulo 2, 9, y deberes 5, 6 (cronogramas con puertas de 10 ns).
    "PURDUE270-PH2-9-ONDA": lambda: _purdue_onda(
        _PURDUE_AB, {"A": (1, (40,)), "B": (0, (40, 70)), "C": (0, (40,))},
        {"W": (0, (50,)), "X": (0, (60, 80)), "Y": (1, (50, 80)), "Z": (0, (50, 60, 90)),
         "F": (0, (60, 90, 100))}),
    "PURDUE270-PH2-9": _purdue_ph2_9_riesgo,
    # Quizzes 6 (práctica y laboratorio), 1–3: drenador abierto con pull-up (AND cableado).
    "PURDUE270-PQ6-1": lambda: _purdue_od_respuesta("PQ6-1") == "A",
    "PURDUE270-PQ6-2": lambda: _purdue_od_respuesta("PQ6-2") == "B",
    "PURDUE270-PQ6-3": lambda: _purdue_od_respuesta("PQ6-3") == "C",
    "PURDUE270-LQ6-1": lambda: _purdue_od_respuesta("LQ6-1") == "C",
    "PURDUE270-LQ6-2": lambda: _purdue_od_respuesta("LQ6-2") == "A",
    "PURDUE270-LQ6-3": lambda: _purdue_od_respuesta("LQ6-3") == "B",
    # U. de Maine, ECE 275, notas de clase «Hazards» (ejemplo resuelto y afirmaciones).
    "MAINE275-A": lambda: _maine_a(),
    "MAINE275-B": lambda: _maine_b(),
    "MAINE275-C-SOP": lambda: _maine_dos_niveles("sop") == {("ninguno", None), ("estático", "1")},
    "MAINE275-C-POS": lambda: _maine_dos_niveles("pos") == {("ninguno", None), ("estático", "0")},
    "MAINE275-D": _maine_hay_dinamico_con_mas_niveles,
    "PURDUE270-LHW5-6-ONDA": lambda: _purdue_onda(
        _PURDUE_AB, {"A": (1, (20, 90)), "B": (0, (30, 60)), "C": (0, (50, 80))},
        {"W": (0, (30, 100)), "X": (0, (40, 70)), "Y": (1, (40, 70)), "Z": (0, (80, 90)),
         "F": (0, (50, 80, 90, 100))}),
}
# DL-7: los mismos cronogramas oficiales, recorridos con el paso a paso (otra entrada pública).
_DL7_ONDAS = {
    "PURDUE270-EXB-16-PASOS": (_PURDUE_XOR, {"X": (0, (30, 70)), "Y": (1, (30, 70))},
                               {"A": (1, (40, 80)), "B": (0, (40, 80)), "C": (0, (40, 90)),
                                "D": (1, (50, 80)), "F": (1, (50, 60, 90, 100))}),
    "PURDUE270-PH2-9-PASOS": (_PURDUE_AB, {"A": (1, (40,)), "B": (0, (40, 70)), "C": (0, (40,))},
                              {"W": (0, (50,)), "X": (0, (60, 80)), "Y": (1, (50, 80)),
                               "Z": (0, (50, 60, 90)), "F": (0, (60, 90, 100))}),
    "PURDUE270-LHW5-6-PASOS": (_PURDUE_AB, {"A": (1, (20, 90)), "B": (0, (30, 60)),
                                            "C": (0, (50, 80))},
                               {"W": (0, (30, 100)), "X": (0, (40, 70)), "Y": (1, (40, 70)),
                                "Z": (0, (80, 90)), "F": (0, (50, 80, 90, 100))}),
}
_DL5_CASOS.update({k: (lambda a=a: _purdue_onda(*a, via="pasos")) for k, a in _DL7_ONDAS.items()})
DL5_IDS = ["T04-P5-NOLAXA", "T04-P5-LAXA", *_DL5_CASOS]


@pytest.mark.parametrize("cid", DL5_IDS)
def test_dl5_casos_oficiales_con_retardos_riesgos_y_tres_estados(cid):
    if cid.startswith("T04-P5"):
        laxa = cid.endswith("-LAXA")
        assert _dl5_t04_p5(laxa) == (T04_P5_LAXA if laxa else T04_P5_NO_LAXA)
    else:
        assert _DL5_CASOS[cid]() is True, cid


def _dl8_ids() -> list[str]:
    """Casos de DL-8 (secuencial), que viven en su propio fichero de pruebas."""
    import importlib.util
    ruta = pathlib.Path(__file__).with_name("test_dl8_validacion_oficial.py")
    spec = importlib.util.spec_from_file_location("_dl8_oficial", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DL8_IDS


def _dl9_ids() -> list[str]:
    """Casos de DL-9 (MSI y aritmética), en su propio fichero de pruebas."""
    import importlib.util
    ruta = pathlib.Path(__file__).with_name("test_dl9_validacion_oficial.py")
    spec = importlib.util.spec_from_file_location("_dl9_oficial", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DL9_IDS


def _dl12_ids() -> list[str]:
    import importlib.util
    import sys
    ruta = pathlib.Path(__file__).with_name("test_dl12_validacion_oficial.py")
    sys.path.insert(0, str(ruta.parent))
    spec = importlib.util.spec_from_file_location("_dl12_oficial", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ruta = pathlib.Path(__file__).with_name("test_dl12_validacion_oficial_seq.py")
    spec = importlib.util.spec_from_file_location("_dl12_oficial_seq", ruta)
    seq = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seq)
    return mod.DL12_IDS + [c[0] for c in seq.CASOS]


def _dl10_ids() -> list[str]:
    """Casos de DL-10 (formatos de intercambio), en su propio fichero de pruebas."""
    import importlib.util
    ruta = pathlib.Path(__file__).with_name("test_dl10_validacion_oficial.py")
    spec = importlib.util.spec_from_file_location("_dl10_oficial", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.DL10_IDS


DL2_IDS = ({c[0] for c in MINIMAS}
           | {c.values[0] if hasattr(c, "marks") else c[0] for c in COFACTORES}
           | {"V17-KMAP", "W17-P3-LENIENT", "W17-P6-B", "T05-P2D", "T05-P2E", "W17-P8-A",
              "W17-P10-A"}
           | {c[0] for c in MUX} | {"T04-P2C", "T05-P5A", "T05-P6B", "T05-P6D"}
           | DL4_IDS | DL3_IDS | set(DL6_IDS) | set(DL5_IDS)
           | {c[0] for c in E0_CANONICAS} | {c[0] for c in E0_TABLAS}
           | set(_dl8_ids()) | set(_dl9_ids()) | set(_dl10_ids()) | set(_dl12_ids()))


# =====================================================================================
# Catálogo sincronizado con los casos
# =====================================================================================

def test_catalogo_sincronizado():
    text = CATALOGO.read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| `([A-Za-z0-9-]+)` \|.*\| (coincide|discrepa|sin soporte) \|$",
                           text, re.MULTILINE))
    soportados = ({c[0] for c in CANONICAS} | {c[0] for c in TABLAS}
                  | {c[0] for c in EQUIVALENTES} | {"T04-P6A", "T04-P6A-EXPR"}
                  | {c[0] for c in SIMPLIFICACION} | DL2_IDS)
    assert {k for k, v in rows.items() if v == "coincide"} == soportados - DISCREPAN
    assert {k for k, v in rows.items() if v == "discrepa"} == DISCREPAN
    assert not [k for k, v in rows.items() if v == "sin soporte"]
    assert f"| Con soporte y coinciden | {len(soportados - DISCREPAN)} |" in text
    assert f"| Con soporte y discrepan | {len(DISCREPAN)} |" in text
    assert "| Sin soporte | 0 |" in text
    seccion4 = text.split("\n## 4.", 1)[1].split("\n## 5.", 1)[0]
    filas = [x for x in seccion4.splitlines() if x.startswith("| ") and not x.startswith("|---")]
    assert f"| Excluidos (§4) | {len(filas) - 1} grupos |" in text      # sin la cabecera


def test_el_oraculo_de_python_distingue_negaciones():
    """El oráculo no es un eco del lector: negar un paréntesis cambia el resultado."""
    assert py_minterms("(A + B)'", ("A", "B")) == (0,)
    assert py_minterms("A' + B'", ("A", "B")) == (0, 1, 2)
    assert py_minterms("A2*A1'", ("A2", "A1")) == (2,)
