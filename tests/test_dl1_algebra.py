"""DL-1 (DIGITAL_DESIGN_LAB.md §4.3–§4.7, Anexo A): leyes, reescritura con traza,
estrategia por fases, modo asistido y contrato de traza de MATH_LAB §5.9.

Oráculos independientes:
- leyes: cada ley se comprueba aquí con un evaluador de Python sobre todas las
  asignaciones de sus metavariables (no con ``truth_table`` del motor);
- coincidencias y pasos: cada resultado se evalúa con ``expr.evaluate`` (recursión
  fila a fila), distinta de las máscaras de bits que usa el motor al verificar;
- mínimo: un buscador de cubiertas por fuerza bruta escrito en este fichero (solo
  mide; el motor no certifica mínimos hasta DL-2).
"""

from __future__ import annotations

import itertools
import random

import pytest
from test_dl0_boolean import corpus, py_text

from academic_core.domain.digital.boolean import (
    And,
    Const,
    Nand,
    Not,
    Or,
    Var,
    Xnor,
    evaluate,
    parse_expr,
    sop_canonica,
    to_text,
    truth_table_from_indices,
    variables,
)
from academic_core.domain.digital.boolean.canonical import StepVerificationError
from academic_core.domain.digital.boolean.laws import (
    LEYES,
    MAX_ARGS_MATCH,
    POR_ID,
    LawCatalogError,
    Ley,
    _validar_catalogo,
    coincidencias,
    dual_de,
)
from academic_core.domain.digital.boolean.rewrite import (
    PasoAlgebra,
    a_traza,
    comprobar_paso,
    coste,
    expansion_shannon,
    formatear_paso,
    leyes_aplicables,
    paso,
    resultado_contrato,
)
from academic_core.domain.digital.boolean.simplify import AVISO_MINIMO, simplificar
from academic_core.errors import ValidationError

A, B, C = Var("A"), Var("B"), Var("C")


def same_function(a, b) -> bool:
    names = sorted(set(variables(a)) | set(variables(b)))
    n = len(names)
    for r in range(1 << n):
        env = {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)}
        if evaluate(a, env) != evaluate(b, env):
            return False
    return True


# =====================================================================================
# 1. Catálogo (§4.3, Anexo A)
# =====================================================================================

FAMILIAS_ESPERADAS = {"identidad", "nulo", "idempotencia", "complemento", "involucion",
                      "distributiva", "absorcion", "absorcion_gen", "adyacencia", "demorgan",
                      "consenso", "xor", "implicacion", "nand_nor"}


def test_catalogo_cubre_las_familias_de_4_3():
    assert FAMILIAS_ESPERADAS <= {ley.familia for ley in LEYES}
    assert len(POR_ID) == len(LEYES) >= 35
    for ley in LEYES:
        assert ley.nombre and ley.patron_txt and ley.reemplazo_txt
        assert not any(w in ley.nombre.lower() for w in ("law", "rule", "identity"))


def _py_valid(pat, rep) -> bool:
    names = sorted(set(variables(pat)) | set(variables(rep)))
    cp = compile(py_text(pat), "<p>", "eval")
    cr = compile(py_text(rep), "<r>", "eval")
    for vals in itertools.product((0, 1), repeat=len(names)):
        v = dict(zip(names, vals))
        if eval(cp, {"__builtins__": {}}, {"v": v}) != eval(cr, {"__builtins__": {}}, {"v": v}):
            return False
    return True


@pytest.mark.parametrize("ley", [ley for ley in LEYES if not ley.nario], ids=lambda x: x.id)
def test_cada_ley_es_valida_con_un_oraculo_independiente(ley):
    assert _py_valid(ley.patron, ley.reemplazo)


@pytest.mark.parametrize("n", [2, 3, 4])
def test_leyes_narias_validas(n):
    xs = [Var(c) for c in "ABCD"[:n]]
    assert _py_valid(Not(And(*xs)), Or(*(Not(x) for x in xs)))
    assert _py_valid(Not(Or(*xs)), And(*(Not(x) for x in xs)))
    assert _py_valid(Nand(*xs), Not(And(*xs)))
    assert _py_valid(Xnor(*xs), Not(parse_expr(" ^ ".join("ABCD"[:n]))))


def test_dualidad_de_las_leyes_and_or():
    """El dual de toda ley válida (con solo AND/OR/NOT/constantes) es válido."""
    checked = 0
    for ley in LEYES:
        if ley.nario or ley.familia in ("xor", "implicacion", "nand_nor"):
            continue
        assert _py_valid(dual_de(ley.patron), dual_de(ley.reemplazo)), ley.id
        if ley.dual:
            assert POR_ID[ley.dual].dual == ley.id
        checked += 1
    assert checked >= 20


def test_el_catalogo_rechaza_una_ley_falsa_al_cargar():
    falsa = Ley("falsa", "Falsa", "x", "A + B", "A")
    with pytest.raises(LawCatalogError, match="no es válida"):
        _validar_catalogo((falsa,))
    with pytest.raises(LawCatalogError, match="dual"):
        _validar_catalogo((Ley("i", "I", "x", "A + 0", "A", dual="j"),
                           Ley("j", "J", "x", "A·0", "0", dual="i")))
    with pytest.raises(LawCatalogError, match="metavariables"):
        _validar_catalogo((Ley("k", "K", "x", "A·A", "B"),))


# =====================================================================================
# 2. Emparejamiento con metavariables
# =====================================================================================

def test_ejemplo_4_6_absorcion_con_a_igual_a_ab_negada():
    e = parse_expr("A·B' + A·B'·C + A'·B")
    cs = coincidencias(e, POR_ID["absorcion_or"])
    assert len(cs) == 1
    c = cs[0]
    assert to_text(c.antes) == "AB' + AB'C" and to_text(c.despues) == "AB'"
    assert c.sustitucion_texto == "A := AB', B := C"
    assert c.resultado == parse_expr("A·B' + A'·B")


def test_de_morgan_nario_y_definiciones():
    (c,) = coincidencias(parse_expr("(ABC)'"), POR_ID["demorgan_and"])
    assert c.resultado == parse_expr("A' + B' + C'")
    (c,) = coincidencias(parse_expr("NOR(A, B, C)"), POR_ID["nor_def"])
    assert c.resultado == parse_expr("(A + B + C)'")
    (c,) = coincidencias(parse_expr("A → B"), POR_ID["implicacion"])
    assert c.resultado == parse_expr("A' + B")


def test_coincidencia_en_un_subconjunto_del_nodo():
    e = parse_expr("X + A + AB + Y")
    (c,) = coincidencias(e, POR_ID["absorcion_or"])
    assert c.resultado == parse_expr("X + A + Y")


def test_sin_coincidencias_y_nodos_grandes_no_bloquean():
    assert coincidencias(parse_expr("A + B"), POR_ID["absorcion_or"]) == []
    big = Or(*(Var(f"x{i}") for i in range(MAX_ARGS_MATCH + 6)))
    assert coincidencias(big, POR_ID["consenso_or"]) == []


def test_toda_coincidencia_es_equivalente_propiedad():
    total = 0
    for e in corpus(seed=53, count=60, names="ABC", depth=3):
        for c in leyes_aplicables(e, limite=60):
            assert same_function(e, c.resultado), (c.ley.id, to_text(e), to_text(c.resultado))
            assert same_function(c.antes, c.despues)
            total += 1
    assert total > 250


def test_leyes_aplicables_en_un_subtermino():
    e = parse_expr("(A + A)·(B·1)")
    ruta = (e.args.index(Or(A, A)),)
    ids = {c.ley.id for c in leyes_aplicables(e, ruta=ruta)}
    assert "idempotencia_or" in ids and "identidad_and" not in ids


# =====================================================================================
# 3. Pasos verificados y formato de §4.6
# =====================================================================================

def test_un_paso_falso_no_se_construye():
    with pytest.raises(StepVerificationError):
        paso(POR_ID["absorcion_or"], parse_expr("A + B"), A, parse_expr("A + B"), A)


def test_formato_del_paso_4_6():
    e = parse_expr("A·B' + A·B'·C + A'·B")
    (c,) = coincidencias(e, POR_ID["absorcion_or"])
    p = paso(c.ley, e, c.resultado, c.antes, c.despues, c.sustitucion_texto)
    txt = formatear_paso(p, 3, 7)
    lines = txt.splitlines()
    assert lines[0].startswith("Paso 3 de 7") and "[Ley: Absorción  A + A·B = A]" in lines[0]
    assert lines[1] == "Antes:   F = A'B + AB' + AB'C"
    assert lines[2].strip() == "└" + "─" * 8 + "┘"
    assert lines[2].index("└") == len("Antes:   F = A'B + ")
    assert "subtérmino afectado: AB' + AB'C  (A := AB', B := C)" in lines[3]
    assert lines[4] == "Después: F = A'B + AB'"
    assert lines[5] == "Justificación: AB' + AB'C = AB' por absorción con A := AB', B := C"
    assert lines[6] == "Comprobación: equivalente ✔ (8/8 combinaciones)"
    assert lines[7] == "Literales: 7 → 4 · Puertas: 6 → 5"


def test_coste():
    assert coste(parse_expr("AB' + A'B")) == coste(parse_expr("A'B + AB'"))
    assert coste(parse_expr("A")).puertas == 0 and coste(parse_expr("A'")).puertas == 1


def test_shannon():
    p = expansion_shannon(parse_expr("AB + A'C"), "A")
    assert p.ley.id == "shannon" and same_function(p.antes, p.despues)
    with pytest.raises(ValidationError):
        expansion_shannon(A, "B")


# =====================================================================================
# 4. Estrategia por fases (§4.4) y ejemplo de aceptación (§4.7)
# =====================================================================================

def test_aceptacion_4_7():
    r = simplificar(parse_expr("A'BC + AB'C + ABC' + ABC"))
    assert r.final == parse_expr("AB + AC + BC")
    assert all(same_function(p.antes, p.despues) for p in r.pasos)
    assert r.pasos[0].ley.id == "idempotencia_or" and r.pasos[0].sentido == "←"
    assert {p.ley.id for p in r.pasos} >= {"adyacencia_or", "absorcion_or"}
    # DL-2: el resultado se compara con el mínimo certificado de Quine-McCluskey
    assert r.minima is True and AVISO_MINIMO not in r.avisos
    assert any("mínimo certificado" in a for a in r.avisos)
    assert all(r.pasos[i].despues == r.pasos[i + 1].antes for i in range(len(r.pasos) - 1))


@pytest.mark.parametrize("text,objetivo,expected", [
    ("A·B' + A·B'·C + A'·B", "sop", "A'B + AB'"),
    ("(A + B)(A + B')", "sop", "A"),
    ("A ⊕ B", "sop", "A'B + AB'"),
    ("NOT(A AND B) OR C", "sop", "A' + B' + C"),
    ("(A → B)·(B → A)", "sop", "A'B' + AB"),
    ("BC + AB'C", "sop", "AC + BC"),
    ("A + A'B", "sop", "A + B"),
    ("(A + B)(A' + C)(B + C)", "pos", "(A' + C)(A + B)"),
    ("AB + A'C + BC", "sop", "AB + A'C"),
    ("A·0 + B·1 + (C + C')·D", "sop", "B + D"),
    ("NAND(A, B, C)", "sop", "A' + B' + C'"),
    ("A ⊙ B", "sop", "A'B' + AB"),
])
def test_ejemplos_dorados(text, objetivo, expected):
    r = simplificar(parse_expr(text), objetivo)
    assert r.final == parse_expr(expected), to_text(r.final)
    assert same_function(parse_expr(text), r.final)


def test_determinista():
    e = parse_expr("A'B'C' + A'BC + AB'C' + AB'C + ABC")
    r1, r2 = simplificar(e), simplificar(e)
    assert [(p.ley.id, p.despues) for p in r1.pasos] == [(p.ley.id, p.despues) for p in r2.pasos]


def test_limites_y_objetivos():
    with pytest.raises(ValidationError, match="síntesis"):
        simplificar(A, "nand")
    with pytest.raises(ValidationError, match="desconocido"):
        simplificar(A, "xyz")
    with pytest.raises(ValidationError, match="20 variables"):
        simplificar(Or(*(Var(f"x{i}") for i in range(21))))
    r = simplificar(parse_expr("A'BC + AB'C + ABC' + ABC"), max_pasos=2)
    assert r.parcial and len(r.pasos) == 2 and same_function(r.original, r.final)
    r = simplificar(parse_expr("(A+B)(C+D)(E+F)(G+H)(I+J)"), max_terminos=8)
    assert r.parcial and any("términos" in a for a in r.avisos)


def test_todos_los_pasos_verificados_propiedad():
    n_steps = 0
    for e in corpus(seed=59, count=120, names="ABCD", depth=3):
        for objetivo in ("sop", "pos"):
            r = simplificar(e, objetivo)
            assert same_function(e, r.final)
            for p in r.pasos:
                assert same_function(p.antes, p.despues)
                n_steps += 1
    assert n_steps > 500


def _min_literales(ones, n):
    """Oráculo de prueba: mínimo de literales de una SOP (cubiertas de primos, fuerza bruta)."""
    cubes = []
    for c in itertools.product((0, 1, None), repeat=n):
        rows = frozenset(r for r in range(1 << n)
                         if all(v is None or ((r >> (n - 1 - k)) & 1) == v for k, v in enumerate(c)))
        if rows and rows <= set(ones):
            cubes.append((rows, sum(v is not None for v in c)))
    primes = [c for c in cubes if not any(c[0] < d[0] for d in cubes)]
    best = None
    for k in range(1, len(primes) + 1):
        for comb in itertools.combinations(primes, k):
            if frozenset().union(*(c[0] for c in comb)) == frozenset(ones):
                lits = sum(c[1] for c in comb)
                best = lits if best is None else min(best, lits)
    return best


def test_metrica_todas_las_funciones_de_3_variables_llegan_al_minimo():
    """Medido: 254/254 funciones no constantes de 3 variables alcanzan el mínimo de literales.
    Es una medida sobre ese conjunto, no una garantía para otras funciones."""
    hits = 0
    for f in range(1, 255):
        ones = [r for r in range(8) if (f >> r) & 1]
        r = simplificar(sop_canonica(truth_table_from_indices("ABC", ones)))
        hits += coste(r.final).literales == _min_literales(ones, 3)
    assert hits == 254


def test_metrica_muestra_de_4_variables():
    """Medido con semilla 61: 38 de 40 funciones de 4 variables llegan al mínimo; el resto
    queda reducido y se declara no certificado. Si cambia, actualizar la matriz DL-1.

    Antes de DL-13 (corte 5) eran 33: las 5 funciones de 13 y 14 mintérminos no se
    reducían, porque una suma de más de 12 términos no se emparejaba con ninguna ley."""
    rng = random.Random(61)
    hits = 0
    for _ in range(40):
        ones = sorted(rng.sample(range(16), rng.randint(2, 14)))
        r = simplificar(sop_canonica(truth_table_from_indices("ABCD", ones)))
        assert same_function(sop_canonica(truth_table_from_indices("ABCD", ones)), r.final)
        hits += coste(r.final).literales == _min_literales(ones, 4)
    assert hits == HITS_4V


HITS_4V = 38


# =====================================================================================
# 5. Modo asistido (§4.5)
# =====================================================================================

def test_paso_del_alumno_valido_con_la_ley():
    v = comprobar_paso("A·B' + A·B'·C + A'·B", "A·B' + A'·B", "absorcion_or")
    assert v.valido and v.es_la_ley and "A := AB', B := C" in v.mensaje
    assert isinstance(v.paso, PasoAlgebra)


def test_paso_del_alumno_ley_al_reves_y_equivalente_sin_ser_la_ley():
    v = comprobar_paso("A", "A + A", "idempotencia_or")
    assert v.valido and v.es_la_ley and "al revés" in v.mensaje
    v = comprobar_paso("A'BC + AB'C + ABC' + ABC", "AB + AC + BC", "absorcion_or")
    assert v.valido and v.es_la_ley is False and "no es una sola aplicación" in v.mensaje


def test_paso_del_alumno_invalido_con_contraejemplo():
    v = comprobar_paso("A + A'B", "A")
    assert not v.valido and v.contraejemplo == {"A": 0, "B": 1}
    assert v.mensaje == ("el paso no es válido: con A=0, B=1 la expresión de antes vale 1 "
                         "y la de después 0")
    v = comprobar_paso("A + (", "A")
    assert not v.valido and "no se puede leer" in v.mensaje
    with pytest.raises(ValidationError, match="ley desconocida"):
        comprobar_paso("A", "A", "inventada")


# =====================================================================================
# 6. Contrato de MATH_LAB §5.9
# =====================================================================================

def test_resultado_honra_el_contrato_de_mathlab():
    from academic_core.domain.circuits.mathlab.contract import validar_forma
    from academic_core.domain.circuits.mathlab.trace import Trace

    r = simplificar(parse_expr("A'BC + AB'C + ABC' + ABC"))
    res = r.resultado_contrato()
    assert validar_forma(res) == []
    assert res.sello.verdict == "verificado" and res.exacto == "AB + AC + BC"
    assert res.operacion == "digital.boolean-simplify"
    tr = Trace.from_text(res.traza.to_text())
    assert tr.steps[0].rule == "digital.idempotencia_or"
    assert tr.steps[-1].kind == "verificacion"


def test_contrato_sello_discrepa_y_sin_pasos():
    from academic_core.domain.circuits.mathlab.contract import validar_forma

    res = resultado_contrato(parse_expr("A + B"), parse_expr("A"), [])
    assert res.sello.verdict == "discrepa" and validar_forma(res) == []
    assert len(a_traza([])) == 0
    res = simplificar(A).resultado_contrato()
    assert validar_forma(res) == [] and res.sello.verdict == "verificado"


def test_constantes_triviales():
    assert simplificar(Const(1)).final == Const(1)
    assert simplificar(parse_expr("A + A'")).final == Const(1)
    assert simplificar(parse_expr("A·A'")).final == Const(0)
