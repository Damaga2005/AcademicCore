"""DL-2 (DIGITAL_DESIGN_LAB.md §4.8–§4.10, §5.3, §5.4, §5.6): Quine-McCluskey + Petrick,
mapas de Karnaugh, multisalida, síntesis NAND/NOR y certificado de mínimo.

Oráculos independientes (escritos en este fichero, sin usar ``qm``):
- mínimo y **todas** las soluciones mínimas: búsqueda exhaustiva de coberturas con
  *cualquier* implicante (no solo primos), por fuerza bruta sobre los cubos;
- valor de una expresión: ``evaluate`` (recursión fila a fila), no las máscaras de bits;
- redes sintetizadas: simuladas con el motor certificado F8-Q (``f8q_table``).
Límites: las búsquedas exhaustivas cubren 2 y 3 variables completas y muestras con
semilla fija de 4 variables.
"""

from __future__ import annotations

import itertools
import random

import pytest
from test_dl0_cierre import f8q_table

from academic_core.application.digital_lab import diseno_de_red
from academic_core.domain.digital.boolean import (
    Const,
    evaluate,
    parse_expr,
    sop_canonica,
    truth_table_from_indices,
)
from academic_core.domain.digital.boolean import qm as qm_mod
from academic_core.domain.digital.boolean.kmap import (
    MapaK,
    explicar_grupo,
    explicar_solucion,
    mapa,
    revisar_grupos,
)
from academic_core.domain.digital.boolean.qm import (
    CRITERIOS,
    Implicante,
    coste_de,
    implicante_de_celdas,
    primos_de,
    qm_multisalida,
    quine_mccluskey,
)
from academic_core.domain.digital.boolean.rewrite import coste
from academic_core.domain.digital.boolean.simplify import simplificar
from academic_core.domain.digital.boolean.synth import (
    OBJETIVOS_SINTESIS,
    sintetizar,
    sintetizar_multisalida,
)
from academic_core.domain.digital.drc import check_design
from academic_core.errors import ValidationError

# -- oráculos ----------------------------------------------------------------------------


def cubos(n, permitidas):
    """Todos los cubos (tuplas 0/1/None) contenidos en ``permitidas``."""
    out = []
    for c in itertools.product((0, 1, None), repeat=n):
        rows = frozenset(r for r in range(1 << n)
                         if all(v is None or ((r >> (n - 1 - k)) & 1) == v for k, v in enumerate(c)))
        if rows <= permitidas:
            out.append((rows, c))
    return out


def lits(c):
    return sum(v is not None for v in c)


def oraculo_minimos(n, ones, dc=(), forma="sop"):
    """(mínimo (literales, términos), conjunto de soluciones mínimas como conjuntos de patrones).

    Recorre coberturas con cualquier implicante, de 0 a 5 términos (en ≤4 variables una
    cobertura mínima en literales tiene a lo sumo 8 términos, pero las muestras de este
    fichero se eligen con ≤5; se comprueba que el óptimo no está en el borde)."""
    ones = frozenset(ones)
    if forma == "pos":
        ones = frozenset(r for r in range(1 << n) if r not in ones and r not in dc)
    perm = ones | frozenset(dc)
    cs = [c for c in cubos(n, perm) if c[0] & ones]
    if not ones:
        return (0, 0), {frozenset()}
    best, sols = None, set()
    for k in range(1, 6):
        for comb in itertools.combinations(cs, k):
            cov = frozenset().union(*(c[0] for c in comb))
            if ones <= cov:
                key = (sum(lits(c[1]) for c in comb), k)
                pat = frozenset("".join("-" if v is None else str(v) for v in c[1]) for c in comb)
                if best is None or key < best:
                    best, sols = key, {pat}
                elif key == best:
                    sols.add(pat)
        if best is not None and best[1] < k:
            break
    assert best is not None and best[1] < 5, "muestra fuera del alcance del oráculo"
    return best, sols


def py_eval(e, names, r):
    n = len(names)
    return evaluate(e, {x: (r >> (n - 1 - k)) & 1 for k, x in enumerate(names)})


def patrones(sol):
    return frozenset(p.patron for p in sol.implicantes)


# -- 1. implicantes ----------------------------------------------------------------------

def test_implicante_basico():
    p = Implicante(4, 0b1000, 0b0011)
    assert p.patron == "10--" and p.literales == 2
    assert p.minterminos() == (8, 9, 10, 11)
    assert p.cubre(9) and not p.cubre(12)
    assert p.eliminadas("ABCD") == ("C", "D")
    assert p.literales_de("ABCD") == (("A", False), ("B", True))
    assert p.literales_de("ABCD", "pos") == (("A", True), ("B", False))


def test_implicante_de_celdas_con_bordes_que_se_tocan():
    assert implicante_de_celdas(4, [0, 2, 8, 10]).patron == "-0-0"   # las 4 esquinas
    assert implicante_de_celdas(3, [0, 4]).patron == "-00"
    assert implicante_de_celdas(3, [0, 1, 2]) is None                  # no es potencia de 2
    assert implicante_de_celdas(3, [0, 3]) is None                     # diagonal
    assert implicante_de_celdas(3, []) is None


# -- 2. QM frente a fuerza bruta --------------------------------------------------------

def test_qm_todas_las_funciones_de_3_variables_y_todas_sus_soluciones():
    for f in range(256):
        ones = [r for r in range(8) if (f >> r) & 1]
        res = quine_mccluskey(3, ones)
        best, sols = oraculo_minimos(3, ones)
        assert res.certificado
        assert (res.minima.coste.literales, res.minima.coste.terminos) == best, ones
        assert {patrones(s) for s in res.soluciones} == sols, ones
        for s in res.soluciones:
            for r in range(8):
                assert py_eval(s.expr, "ABC", r) == (r in ones)


def test_qm_todas_las_funciones_de_2_variables():
    for f in range(16):
        ones = [r for r in range(4) if (f >> r) & 1]
        res = quine_mccluskey(2, ones)
        best, sols = oraculo_minimos(2, ones)
        assert (res.minima.coste.literales, res.minima.coste.terminos) == best
        assert {patrones(s) for s in res.soluciones} == sols


def test_qm_muestra_de_4_variables_con_indiferentes():
    rng = random.Random(73)
    probadas = 0
    while probadas < 60:
        celdas = list(range(16))
        rng.shuffle(celdas)
        k1, k2 = rng.randint(1, 8), rng.randint(0, 4)
        ones, dc = sorted(celdas[:k1]), sorted(celdas[k1:k1 + k2])
        try:
            best, sols = oraculo_minimos(4, ones, dc)
        except AssertionError:
            continue
        res = quine_mccluskey(4, ones, dc)
        assert (res.minima.coste.literales, res.minima.coste.terminos) == best, (ones, dc)
        assert {patrones(s) for s in res.soluciones} == sols, (ones, dc)
        for s in res.soluciones:
            for r in range(16):
                if r not in dc:
                    assert py_eval(s.expr, "ABCD", r) == (r in ones)
            tomados = {x for x in dc if py_eval(s.expr, "ABCD", x)}
            assert set(s.indiferentes_a_1) == tomados
        probadas += 1


def test_pos_es_el_dual_y_coincide_con_la_fuerza_bruta():
    rng = random.Random(79)
    for _ in range(40):
        ones = sorted(rng.sample(range(16), rng.randint(9, 15)))
        try:
            best, sols = oraculo_minimos(4, ones, forma="pos")
        except AssertionError:
            continue
        res = quine_mccluskey(4, ones, forma="pos")
        assert (res.minima.coste.literales, res.minima.coste.terminos) == best
        assert {patrones(s) for s in res.soluciones} == sols
        for s in res.soluciones:
            for r in range(16):
                assert py_eval(s.expr, "ABCD", r) == (r in ones)


def test_ciclico_clasico_con_petrick_y_dos_soluciones():
    """m(0,1,2,5,6,7): seis primos, ninguno esencial, núcleo cíclico."""
    res = quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert len(res.primos) == 6 and not res.esenciales
    assert res.petrick and "Petrick" in res.petrick[0]
    assert len(res.soluciones) == 2
    assert {s.texto() for s in res.soluciones} == {"A'B' + AC + BC'", "A'C' + AB + B'C"}
    txt = res.explicacion()
    assert "Columna 1" in txt and "Tabla de cobertura" in txt and "Solución 2" in txt
    assert "2 soluciones mínimas" in res.sello


def test_esenciales_y_dominancia_se_explican():
    res = quine_mccluskey(4, [4, 8, 10, 11, 12, 15], [9, 14])
    assert {res.etiquetas[p] for p in res.esenciales} == {"P1", "P4"}
    assert any("es esencial" in p for p in res.pasos)
    assert {s.texto() for s in res.soluciones} == {"AB' + AC + BC'D'", "AC + AD' + BC'D'"}


def test_petrick_con_tope_falla_cerrado(monkeypatch):
    # DL-13: superar el tope de Petrick pasa a la ramificación y poda; solo si esta
    # también supera el suyo el resultado queda sin certificar
    monkeypatch.setattr(qm_mod, "MAX_PETRICK_ESCRITO", 1)
    monkeypatch.setattr(qm_mod, "MAX_NODOS", 1)
    # sin el solver entero opcional (DL-13 corte 25), que certificaría con HiGHS
    monkeypatch.setattr(qm_mod, "_cobertura_highs", lambda *a: None)
    res = quine_mccluskey(3, [0, 1, 2, 5, 6, 7])
    assert not res.certificado and "no certificada" in res.sello
    s = res.minima
    for r in range(8):
        assert py_eval(s.expr, "ABC", r) == (r in [0, 1, 2, 5, 6, 7])


def test_constantes_y_casos_limite():
    assert quine_mccluskey(3, []).minima.expr == Const(0)
    assert quine_mccluskey(3, range(8)).minima.expr == Const(1)
    assert quine_mccluskey(3, [], range(8)).minima.expr == Const(0)
    assert quine_mccluskey(3, [5], [0, 1, 2, 3, 4, 6, 7]).minima.expr == Const(1)
    assert quine_mccluskey(3, range(8), forma="pos").minima.expr == Const(1)
    assert quine_mccluskey(3, [], forma="pos").minima.expr == Const(0)
    assert quine_mccluskey(1, [1]).minima.texto() == "A"


@pytest.mark.parametrize("args,kw", [
    ((0, [0]), {}), ((13, [0]), {}), ((3, [8]), {}), ((3, [-1]), {}),
    ((3, [1], [1]), {}), ((3, [1]), {"criterio": "nada"}), ((3, [1]), {"forma": "xor"}),
    ((3, [1]), {"nombres": "AB"}), ((True, [0]), {}),
])
def test_entradas_invalidas(args, kw):
    with pytest.raises(ValidationError):
        quine_mccluskey(*args, **kw)


def coste_oraculo(cs, n, forma, not_gratis):
    """El modelo de coste de §5.4 reescrito aquí (términos, literales, puertas, entradas)."""
    t = len(cs)
    ls = [lits(c) for c in cs]
    neg = set()
    for c in cs:
        for k, v in enumerate(c):
            if v is not None and ((v == 0) if forma == "sop" else (v == 1)):
                neg.add(k)
    nots = 0 if not_gratis else len(neg)
    puertas = sum(1 for x in ls if x >= 2) + (1 if t >= 2 else 0) + nots
    entradas = sum(x for x in ls if x >= 2) + (t if t >= 2 else 0) + nots
    return {"literales": (sum(ls), t), "terminos": (t, sum(ls)),
            "puertas": (puertas, entradas, sum(ls)), "entradas": (entradas, puertas, sum(ls)),
            "ponderado": (puertas + entradas, sum(ls))}


@pytest.mark.parametrize("criterio", sorted(CRITERIOS))
@pytest.mark.parametrize("not_gratis", [True, False])
def test_criterios_de_coste_frente_a_todas_las_coberturas(criterio, not_gratis):
    """Con cada criterio, el mínimo de QM es el mínimo sobre coberturas con cualquier
    implicante (también no primos), en todas las funciones de 3 variables."""
    for f in range(1, 255):
        ones = frozenset(r for r in range(8) if (f >> r) & 1)
        cs = [c for c in cubos(3, ones) if c[0]]
        best = None
        for k in range(1, 5):
            for comb in itertools.combinations(cs, k):
                if ones <= frozenset().union(*(c[0] for c in comb)):
                    key = coste_oraculo([c[1] for c in comb], 3, "sop", not_gratis)[criterio]
                    best = key if best is None else min(best, key)
        res = quine_mccluskey(3, ones, criterio=criterio, not_gratis=not_gratis)
        assert res.minima.coste.clave(criterio) == best, (sorted(ones), criterio)


def test_primos_de_es_la_forma_lenient():
    ps = primos_de(3, [0, 1, 3, 4, 7])
    assert {p.patron for p in ps} == {"00-", "-00", "0-1", "-11"}


# -- 3. multisalida ----------------------------------------------------------------------

def test_multisalida_comparte_terminos_y_no_empeora():
    res = qm_multisalida(3, [("F", [0, 3, 4, 5, 7], []), ("G", [3, 5, 7], [])])
    assert res.certificado
    assert dict(res.exprs)["G"] == parse_expr("AC + BC")
    assert res.coste_compartido < res.coste_separado
    assert {p.patron for p in res.compartidos} == {"-11", "1-1"}
    assert "con compartición" in res.explicacion()


def test_multisalida_aleatoria_correcta_y_no_peor_que_por_separado():
    rng = random.Random(83)
    for _ in range(40):
        fs = []
        for nombre in ("F", "G", "H")[:rng.randint(2, 3)]:
            cel = list(range(16))
            rng.shuffle(cel)
            k1, k2 = rng.randint(0, 9), rng.randint(0, 3)
            fs.append((nombre, cel[:k1], cel[k1:k1 + k2]))
        res = qm_multisalida(4, fs)
        assert res.coste_compartido <= res.coste_separado
        ex = dict(res.exprs)
        for nombre, ones, dc in fs:
            for r in range(16):
                if r not in dc:
                    assert py_eval(ex[nombre], "ABCD", r) == (r in ones)


def test_multisalida_minimo_frente_a_fuerza_bruta():
    """Funciones pequeñas: se prueban todas las combinaciones de coberturas por salida con
    cualquier implicante y se compara el mínimo (puertas, entradas)."""
    rng = random.Random(89)
    for _ in range(25):
        fs = [(s, sorted(rng.sample(range(8), rng.randint(1, 3))), []) for s in ("F", "G")]
        opciones = []
        for _, ones, _ in fs:
            o = frozenset(ones)
            cs = [c for c in cubos(3, o) if c[0]]
            covs = [comb for k in range(1, 4) for comb in itertools.combinations(cs, k)
                    if o <= frozenset().union(*(c[0] for c in comb))]
            opciones.append(covs)
        best = None
        for a, b in itertools.product(*opciones):
            distintos = {c[1] for c in a} | {c[1] for c in b}
            anchos = [c for c in distintos if lits(c) >= 2]
            p = len(anchos) + (len(a) >= 2) + (len(b) >= 2)
            e = sum(lits(c) for c in anchos) + (len(a) if len(a) >= 2 else 0) + \
                (len(b) if len(b) >= 2 else 0)
            best = (p, e) if best is None else min(best, (p, e))
        assert qm_multisalida(3, fs).coste_compartido == best, fs


def test_multisalida_limites():
    with pytest.raises(ValidationError):
        qm_multisalida(3, [])
    with pytest.raises(ValidationError):
        qm_multisalida(3, [("F", [1], []), ("F", [2], [])])
    with pytest.raises(ValidationError):
        qm_multisalida(3, [(c, [1], []) for c in "FGHIJ"])


# -- 4. mapas de Karnaugh ----------------------------------------------------------------

@pytest.mark.parametrize("n", [2, 3, 4, 5, 6])
def test_disposicion_biyectiva_y_adyacencias_de_hamming_1(n):
    m = mapa("ABCDEF"[:n], [])
    vistos = set()
    for s in range(m.submapas):
        for f in range(m.filas):
            for c in range(m.columnas):
                i = m.indice(s, f, c)
                assert m.posicion(i) == (s, f, c)
                vistos.add(i)
                vecinos = []
                if m.columnas > 1:
                    vecinos.append(m.indice(s, f, (c + 1) % m.columnas))
                if m.filas > 1:
                    vecinos.append(m.indice(s, (f + 1) % m.filas, c))
                if m.submapas > 1:
                    vecinos.append(m.indice((s + 1) % m.submapas, f, c))
                for j in vecinos:
                    assert (i ^ j).bit_count() == 1, (n, i, j)
    assert vistos == set(range(1 << n))


def test_disposicion_como_mit_6004():
    m = mapa("ABC", [])
    assert m.vars_col == ("A", "B") and m.vars_fil == ("C",)
    assert m.etiquetas_col() == ("00", "01", "11", "10")
    assert m.indice(0, 1, 2) == 0b111 and m.indice(0, 0, 3) == 0b100
    m4 = mapa("ABCD", [])
    assert m4.vars_col == ("A", "B") and m4.vars_fil == ("C", "D")
    m5 = mapa("ABCDE", [])
    assert m5.vars_sub == ("A",) and "apilados" in m5.aviso
    assert "Cuatro mapas" in mapa("ABCDEF", []).aviso


def test_explicacion_del_grupo_como_en_4_9():
    m = mapa("ABCD", [3, 7, 11, 15])
    res = m.resolver()
    assert explicar_solucion(m, res) == (
        "Grupo 1: celdas 3, 7, 11, 15 → CD (A y B cambian dentro del grupo y se eliminan)",)
    m2 = mapa("ABCD", [4, 8, 10, 11, 12, 15], [9, 14])
    r2 = m2.resolver()
    txt = explicar_grupo(m2, r2.minima.implicantes[1], 2)
    assert "usa el indiferente 9" in txt
    assert "a" in m2.texto(r2.minima.implicantes)


def test_mapa_rechaza_tamanos_fuera_de_2_a_6():
    for nombres in ("A", "ABCDEFG"):
        with pytest.raises(ValidationError):
            mapa(nombres, [])
    with pytest.raises(ValidationError):
        mapa("AB", [1], [1])
    with pytest.raises(ValidationError):
        MapaK(2, ("A", "B"), ("1", "0", "2", "0"))


def test_revisar_grupos_todos_los_diagnosticos():
    m = mapa("ABCD", [4, 8, 10, 11, 12, 15], [9, 14])
    ok = revisar_grupos(m, [[4, 12], [8, 9, 10, 11], [10, 11, 14, 15]])
    assert ok.correcta and ok.minima and "mínima" in ok.mensajes[0]
    no_max = revisar_grupos(m, [[4, 12], [8, 10], [11, 15]])
    assert no_max.correcta and no_max.minima is False
    assert "no es maximal" in no_max.grupos[1].mensajes[0]
    malo = revisar_grupos(m, [[4, 5], [8, 9, 10, 11, 12, 13], [0, 3]])
    assert not malo.correcta
    assert "vale 0" in malo.grupos[0].mensajes[0]
    assert "potencia de 2" in malo.grupos[1].mensajes[0]
    assert any("rectángulo" in x or "vale" in x for x in malo.grupos[2].mensajes)
    assert malo.sin_cubrir
    sobra = revisar_grupos(m, [[4, 12], [8, 9, 10, 11], [10, 11, 14, 15], [8, 10, 12, 14]])
    assert sobra.sobran == (4,) and not sobra.correcta
    solo_x = revisar_grupos(m, [[9]])
    assert "solo cubre indiferentes" in solo_x.grupos[0].mensajes[0]
    vacio = revisar_grupos(m, [[], [99]])
    assert "vacío" in vacio.grupos[0].mensajes[0] and "fuera" in vacio.grupos[1].mensajes[0]


def test_revisar_grupos_de_ceros_en_pos():
    m = mapa("ABC", [0, 1, 2, 4, 6])     # ceros: 3, 5, 7
    r = revisar_grupos(m, [[3, 7], [5, 7]], forma="pos")
    assert r.correcta and r.minima
    r2 = revisar_grupos(m, [[1, 3]], forma="pos")
    assert "vale 1" in r2.grupos[0].mensajes[0]


# -- 5. síntesis -------------------------------------------------------------------------

@pytest.mark.parametrize("objetivo", sorted(OBJETIVOS_SINTESIS))
def test_sintesis_todas_las_funciones_de_3_variables(objetivo):
    familia = {"nand": {"NAND"}, "nor": {"NOR"}, "and_or": {"AND", "OR", "NOT"},
               "or_and": {"AND", "OR", "NOT"}, "aoi": {"AND", "NOR", "NAND", "NOT"},
               "oai": {"OR", "NAND", "NOR", "NOT"}}[objetivo]
    for f in range(256):
        ones = [r for r in range(8) if (f >> r) & 1]
        s = sintetizar("ABC", ones, objetivo=objetivo)
        assert {p.tipo for p in s.red.puertas} <= familia
        e = s.red.exprs()["F"]
        for r in range(8):
            assert py_eval(e, "ABC", r) == (r in ones), (objetivo, ones)


def test_sintesis_con_indiferentes_respeta_las_filas_especificadas():
    rng = random.Random(97)
    for _ in range(30):
        cel = list(range(16))
        rng.shuffle(cel)
        ones, dc = cel[:6], cel[6:9]
        for obj in OBJETIVOS_SINTESIS:
            e = sintetizar("ABCD", ones, dc, objetivo=obj).red.exprs()["F"]
            for r in range(16):
                if r not in dc:
                    assert py_eval(e, "ABCD", r) == (r in ones)


@pytest.mark.parametrize("k", [2, 3])
def test_fan_in_respetado(k):
    rng = random.Random(101 + k)
    for _ in range(20):
        ones = sorted(rng.sample(range(32), rng.randint(1, 20)))
        for obj in OBJETIVOS_SINTESIS:
            s = sintetizar("ABCDE", ones, objetivo=obj, fan_in=k)
            assert all(len(p.entradas) <= k for p in s.red.puertas)
            e = s.red.exprs()["F"]
            assert all(py_eval(e, "ABCDE", r) == (r in ones) for r in range(32))


def test_redes_sintetizadas_simuladas_con_el_motor_certificado():
    rng = random.Random(103)
    probadas = 0
    for _ in range(12):
        ones = sorted(rng.sample(range(16), rng.randint(2, 13)))
        for obj in OBJETIVOS_SINTESIS:
            s = sintetizar("ABCD", ones, objetivo=obj)
            if not s.red.puertas:
                continue
            d = diseno_de_red(s.red)
            errores = [h for h in check_design(d.elements, d.wires) if h.gravedad == "error"]
            assert not errores
            ruido = [h for h in check_design(d.elements, d.wires)
                     if h.regla in ("DRC-09", "DRC-10")]
            assert not ruido, ruido      # los inversores NAND(x,x) no son «redundancias»
            salida = dict(s.red.salidas)["F"]
            assert d.tabla_de_verdad().minterms(salida) == tuple(ones)
            sim = f8q_table(d.elements, d.wires, {v: v for v in "ABCD"}, [salida])
            assert sim[salida] == tuple(ones), (obj, ones)
            probadas += 1
    assert probadas >= 40


def test_pasos_nand_con_doble_negacion_y_de_morgan():
    s = sintetizar("ABCD", [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14], objetivo="nand")
    descs = [p.descripcion for p in s.pasos]
    assert descs[0].startswith("SOP mínima") and "doble negación" in descs
    assert any("De Morgan" in x for x in descs)
    assert s.informe.por_tipo == (("NAND", 4),)
    assert "NAND(A, D, NAND(NAND(B, B), NAND(C, C)))" in s.explicacion()


def test_sintesis_casos_sin_puertas_y_errores():
    s = sintetizar("ABC", [4, 5, 6, 7])
    assert not s.red.puertas and "un cable" in s.avisos[0]
    s0 = sintetizar("ABC", [], objetivo="nor")
    assert "constante" in s0.avisos[0]
    with pytest.raises(ValidationError):
        s.red.a_elementos()
    with pytest.raises(ValidationError):
        sintetizar("ABC", [1], objetivo="xor")
    with pytest.raises(ValidationError):
        sintetizar("ABC", [1], fan_in=1)


def test_sintesis_multisalida():
    fs = [("S", [1, 2, 4, 7], []), ("C", [3, 5, 6, 7], [])]   # sumador completo
    _, red = sintetizar_multisalida("ABC", fs)
    ex = red.exprs()
    for nombre, ones, _ in fs:
        assert all(py_eval(ex[nombre], "ABC", r) == (r in ones) for r in range(8))


# -- 6. certificado de mínimo en la reducción algebraica --------------------------------

def test_simplificar_certifica_las_254_funciones_de_3_variables():
    certificadas = 0
    for f in range(1, 255):
        ones = [r for r in range(8) if (f >> r) & 1]
        r = simplificar(sop_canonica(truth_table_from_indices("ABC", ones)))
        certificadas += r.minima is True
    assert certificadas == 254


def test_simplificar_muestra_de_4_variables_coincide_con_la_metrica_de_dl1():
    """La matriz DL-1 mide 38/40 con un oráculo de fuerza bruta (33/40 antes de DL-13
    corte 5); QM debe decir lo mismo."""
    rng = random.Random(61)
    si = no = 0
    for _ in range(40):
        ones = sorted(rng.sample(range(16), rng.randint(2, 14)))
        r = simplificar(sop_canonica(truth_table_from_indices("ABCD", ones)))
        if r.minima:
            si += 1
        else:
            no += 1
            assert r.minima is False and any("no mínima" in a for a in r.avisos)
            assert coste(r.final).literales > r.minimo.coste.literales or \
                len(r.final.args) > r.minimo.coste.terminos
    assert (si, no) == (38, 2)


def test_objetivos_de_sintesis_no_van_por_el_algebra():
    with pytest.raises(ValidationError, match="síntesis"):
        simplificar(parse_expr("A+B"), "nand")


def test_coste_de_cuenta_puertas_y_nots():
    a, b = Implicante(3, 0b000, 0b001), Implicante(3, 0b110, 0b000)   # A'B', ABC'
    c = coste_de([a, b], not_gratis=False)
    assert (c.terminos, c.literales, c.nots, c.puertas, c.entradas) == (2, 5, 3, 6, 10)
