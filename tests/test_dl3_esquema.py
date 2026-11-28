"""DL-3: esquema ampliado (salidas, constantes, buses, etiquetas), edición y galería.

Evidencia independiente:
- la galería se simula con el motor certificado F8-Q en todas las combinaciones y se
  compara con oráculos aritméticos en Python (sumas y comparaciones de enteros);
- el aplanado se prueba de forma metamórfica: a circuitos aleatorios se les meten
  etiquetas y pares separador/unión en los cables y la función no debe cambiar
  (equivalencia por tabla de DL-4 y simulación F8-Q).
"""

from __future__ import annotations

import json
import random

import pytest

from academic_core.application.digital_design import DigitalDesign, default_stim
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.domain.digital.boolean.equiv import equivalencia_de_circuitos
from academic_core.domain.digital.drc import check_design
from academic_core.domain.digital.esquema import aplanar, drc_esquema, usa_v2
from academic_core.domain.digital.testability import atpg, fallos_stuck_at
from academic_core.domain.digital.testbench import Vector, ejecutar_diseno, exhaustivo
from academic_core.errors import ValidationError

STIM = default_stim(0)


def _inp(**kw):
    return {"type": "INPUT", **STIM, **kw}


def _reglas(hs):
    return {(h.regla, h.elemento, h.gravedad) for h in hs}


# -- galería: F8-Q frente a oráculos aritméticos --------------------------------------------

@pytest.mark.parametrize("ej", EJEMPLOS, ids=[e.id for e in EJEMPLOS])
def test_galeria_simulada_con_f8q_frente_al_oraculo_aritmetico(ej):
    d = ej.construir()
    assert [h for h in d.drc() if h.gravedad in ("error", "aviso")] == []
    els, wires = d.datos_planos()
    f = d.funcion()
    vs = [Vector(v.entradas, tuple(sorted(ej.oraculo(v.env).items())))
          for v in exhaustivo([i for i, _ in f.variables])]
    r = ejecutar_diseno(els, wires, vs)
    assert r.fallan == 0 and r.pasan == len(vs) == 2 ** len(f.variables)
    assert set(ej.oraculo(vs[0].env)) == set(f.salidas)
    d.build()                                            # cabe en el motor y en el analizador
    otra = DigitalDesign.from_json(d.to_json())
    assert equivalencia_de_circuitos(otra.datos_planos(), (els, wires), "tabla").equivalentes


def test_galeria_usa_lo_nuevo_y_rechaza_ejemplos_desconocidos():
    tipos = {e["type"] for ej in EJEMPLOS for e in ej.construir().elements.values()}
    assert {"OUTPUT", "SPLIT", "JOIN", "LABEL", "CONST1"} <= tipos
    assert json.loads(ejemplo("sumador4").to_json())["schema"] == "digital-design/2"
    with pytest.raises(ValidationError):
        ejemplo("alu")


@pytest.mark.parametrize("eid", ["sumador4", "comparador", "mux4"])
def test_modo_en_vivo_coincide_con_el_oraculo(eid):
    ej = next(e for e in EJEMPLOS if e.id == eid)
    d = ej.construir()
    rng = random.Random(7)
    ins = {k: e.get("width", 1) for k, e in d.elements.items() if e["type"] == "INPUT"}
    for _ in range(30):
        vals = {k: rng.randrange(1 << w) for k, w in ins.items()}
        planos = {}
        for k, w in ins.items():
            if w == 1:
                planos[k] = vals[k]
            else:
                planos.update({f"{k}_{b}": (vals[k] >> b) & 1 for b in range(w)})
        got = d.evaluar(vals)
        assert {k: got[k] for k in ej.oraculo(planos)} == ej.oraculo(planos)
    if eid == "sumador4":
        s = d.source_of("S", 0)
        got = d.evaluar({"A": 9, "B": 5, "C": 1})
        assert d.valor_de_ref(s, got) == 15


# -- aplanado -------------------------------------------------------------------------------

def test_un_diseno_de_dl0_se_aplana_sin_cambios():
    els = {"A": _inp(), "B": _inp(), "g": {"type": "NAND", "n": 2}}
    w = [("A", "g", 0), ("B", "g", 1)]
    a = aplanar(els, w)
    assert a.elements == els and a.wires == w and a.hallazgos == []
    assert drc_esquema(els, w) == check_design(els, w)
    assert not usa_v2(els, w)


def test_bus_separador_union_etiquetas_y_constantes():
    els = {"A": _inp(width=2), "sp": {"type": "SPLIT", "width": 2},
           "g": {"type": "AND", "n": 2}, "L1": {"type": "LABEL", "net": "x"},
           "L2": {"type": "LABEL", "net": "x"}, "j": {"type": "JOIN", "width": 2},
           "k": {"type": "CONST1"}, "S": {"type": "OUTPUT", "width": 2},
           "nota": {"type": "NOTE", "text": "hola", "rot": 90}}
    w = [("A", "sp", 0), ("sp.0", "g", 0), ("sp.1", "g", 1), ("g", "L1", 0),
         ("L2", "j", 0), ("k", "j", 1), ("j", "S", 0)]
    a = aplanar(els, w)
    assert a.hallazgos == []
    assert set(a.elements) == {"A_0", "A_1", "g", "k", "S_0", "S_1"}
    assert sorted(a.wires) == sorted([("A_0", "g", 0), ("A_1", "g", 1), ("g", "S_0", 0),
                                      ("k", "S_1", 0)])
    assert a.origen["A_1"] == "A" and a.origen["S_0"] == "S"
    assert a.bits["j"] == ["g", "k"] and a.bits["sp.1"] == ["A_1"]
    d = DigitalDesign()
    d.elements, d.wires = {k: dict(v) for k, v in els.items()}, list(w)
    f = d.funcion()
    assert f.salidas == ("S_0", "S_1")
    tt = f.tabla()
    assert tt.ones[tt.outputs.index("S_1")] == tt.full           # la constante 1
    # el periodo de cada bit de un bus alternante se dobla: el bus cuenta
    assert a.elements["A_1"]["period"] == str(2 * __import__("decimal").Decimal(STIM["period"]))


@pytest.mark.parametrize("caso, esperado", [
    ("bus_en_pin_de_un_bit", ("DRC-08", "g", "error")),
    ("separador_de_otra_anchura", ("DRC-08", "sp", "error")),
    ("union_con_bus_en_un_pin", ("DRC-08", "j", "error")),
    ("etiqueta_sin_fuente", ("DRC-12", "L2", "error")),
    ("etiqueta_que_nadie_lee", ("DRC-12", "L1", "aviso")),
    ("dos_fuentes_en_una_red", ("DRC-03", "L3", "error")),
    ("bucle_de_cableado", ("DRC-04", None, "error")),
    ("bit_que_choca", ("DRC-07", "A", "error")),
    ("giro_no_valido", ("DRC-11", "g", "error")),
    ("anchura_no_valida", ("DRC-11", "A", "error")),
    ("salida_sin_conectar", ("DRC-01", "Y", "error")),
    ("puerta_sin_uso_con_salidas", ("DRC-02", "g2", "aviso")),
    ("constante_sin_uso", ("DRC-02b", "k", "aviso")),
    ("cable_desde_una_salida", ("DRC-07", "g", "error")),
    ("separador_sin_bit", ("DRC-07", "g", "error")),
])
def test_reglas_del_esquema(caso, esperado):
    A1, B1 = _inp(), _inp()
    base = {"A": A1, "B": B1, "g": {"type": "AND", "n": 2}, "Y": {"type": "OUTPUT"}}
    w = [("A", "g", 0), ("B", "g", 1), ("g", "Y", 0)]
    els = dict(base)
    if caso == "bus_en_pin_de_un_bit":
        els["A"] = _inp(width=2)
    elif caso == "separador_de_otra_anchura":
        els.update(A=_inp(width=3), sp={"type": "SPLIT", "width": 2})
        w = [("A", "sp", 0), ("sp.0", "g", 0), ("B", "g", 1), ("g", "Y", 0)]
    elif caso == "union_con_bus_en_un_pin":
        els.update(C=_inp(width=2), j={"type": "JOIN", "width": 2}, Z={"type": "OUTPUT", "width": 2})
        w += [("C", "j", 0), ("A", "j", 1), ("j", "Z", 0)]
    elif caso == "etiqueta_sin_fuente":
        els.update(L2={"type": "LABEL", "net": "q"})
        w = [("A", "g", 0), ("L2", "g", 1), ("g", "Y", 0)]
    elif caso == "etiqueta_que_nadie_lee":
        els.update(L1={"type": "LABEL", "net": "q"})
        w += [("g", "L1", 0)]
    elif caso == "dos_fuentes_en_una_red":
        els.update(L1={"type": "LABEL", "net": "q"}, L3={"type": "LABEL", "net": "q"},
                   L2={"type": "LABEL", "net": "q"}, Z={"type": "OUTPUT"})
        w += [("A", "L1", 0), ("B", "L3", 0), ("L2", "Z", 0)]
    elif caso == "bucle_de_cableado":
        els.update(L1={"type": "LABEL", "net": "q"}, L2={"type": "LABEL", "net": "q"},
                   j={"type": "JOIN", "width": 2}, sp={"type": "SPLIT", "width": 2})
        w = [("j", "L1", 0), ("L2", "sp", 0), ("sp.0", "j", 0), ("A", "j", 1),
             ("sp.1", "g", 0), ("B", "g", 1), ("g", "Y", 0)]
    elif caso == "bit_que_choca":
        els.update(A=_inp(width=2), A_0=_inp(), sp={"type": "SPLIT", "width": 2})
        w = [("A", "sp", 0), ("sp.0", "g", 0), ("A_0", "g", 1), ("g", "Y", 0)]
    elif caso == "giro_no_valido":
        els["g"] = {"type": "AND", "n": 2, "rot": 45}
    elif caso == "anchura_no_valida":
        els["A"] = _inp(width=99)
    elif caso == "salida_sin_conectar":
        w = w[:2]
    elif caso == "puerta_sin_uso_con_salidas":
        els["g2"] = {"type": "OR", "n": 2}
        w += [("A", "g2", 0), ("B", "g2", 1)]
    elif caso == "constante_sin_uso":
        els["k"] = {"type": "CONST0"}
    elif caso == "cable_desde_una_salida":
        w = [("A", "g", 0), ("Y", "g", 1), ("g", "Y", 0)]
    elif caso == "separador_sin_bit":
        els.update(A=_inp(width=2), sp={"type": "SPLIT", "width": 2})
        w = [("A", "sp", 0), ("sp", "g", 0), ("B", "g", 1), ("g", "Y", 0)]
    hs = drc_esquema(els, w)
    regla, el, grav = esperado
    assert any(h.regla == regla and h.gravedad == grav and (el is None or h.elemento == el)
               for h in hs), [h for h in hs]
    if grav == "error":
        d = DigitalDesign()
        d.elements, d.wires = els, w
        with pytest.raises(ValidationError):
            d.funcion()


def test_el_diseno_correcto_de_las_reglas_no_da_hallazgos():
    els = {"A": _inp(), "B": _inp(), "g": {"type": "AND", "n": 2}, "Y": {"type": "OUTPUT"}}
    assert drc_esquema(els, [("A", "g", 0), ("B", "g", 1), ("g", "Y", 0)]) == ()


def _aleatorio(rng: random.Random, n_in: int, n_g: int):
    els = {f"I{k}": _inp() for k in range(n_in)}
    wires = []
    nets = list(els)
    for k in range(n_g):
        kind = rng.choice(["AND", "OR", "NAND", "NOR", "XOR", "XNOR", "NOT"])
        n = 1 if kind == "NOT" else rng.randint(2, 3)
        gid = f"g{k}"
        els[gid] = {"type": kind, "n": n}
        for p in range(n):
            wires.append((rng.choice(nets), gid, p))
        nets.append(gid)
    return els, wires


def _enredar(rng: random.Random, els: dict, wires: list):
    """Mete etiquetas y pares unión→separador en cables al azar (misma función)."""
    els = {k: dict(v) for k, v in els.items()}
    out = []
    for i, (s, d, p) in enumerate(wires):
        r = rng.random()
        if r < 0.3:
            els[f"Ld{i}"] = {"type": "LABEL", "net": f"n{i}"}
            els[f"Lr{i}"] = {"type": "LABEL", "net": f"n{i}"}
            out += [(s, f"Ld{i}", 0), (f"Lr{i}", d, p)]
        elif r < 0.6:
            otro = rng.choice([k for k, v in els.items() if v["type"] == "INPUT"])
            els[f"j{i}"] = {"type": "JOIN", "width": 2}
            els[f"sp{i}"] = {"type": "SPLIT", "width": 2}
            pos = rng.randint(0, 1)
            out += [(s, f"j{i}", pos), (otro, f"j{i}", 1 - pos), (f"j{i}", f"sp{i}", 0),
                    (f"sp{i}.{pos}", d, p)]
        else:
            out.append((s, d, p))
    return els, out


def test_metamorfico_etiquetas_y_buses_no_cambian_la_funcion():
    rng = random.Random(2026)
    for _ in range(60):
        els, wires = _aleatorio(rng, rng.randint(2, 4), rng.randint(2, 6))
        els2, wires2 = _enredar(rng, els, wires)
        a = aplanar(els2, wires2)
        assert a.errores == []
        assert equivalencia_de_circuitos((els, wires), (a.elements, a.wires), "tabla").equivalentes
        ins = [k for k, v in els.items() if v["type"] == "INPUT"]
        vs = exhaustivo(ins)
        r1, r2 = ejecutar_diseno(els, wires, vs), ejecutar_diseno(a.elements, a.wires, vs)
        assert [x.obtenidas for x in r1.resultados] == [x.obtenidas for x in r2.resultados]


# -- dominio: salidas y constantes en DL-4 -----------------------------------------------------

def test_salidas_y_constantes_en_la_comprobacion_y_la_atpg():
    els = {"A": _inp(), "B": _inp(), "k": {"type": "CONST1"},
           "g": {"type": "AND", "n": 3}, "Y": {"type": "OUTPUT"}}
    w = [("A", "g", 0), ("B", "g", 1), ("k", "g", 2), ("g", "Y", 0)]
    sin = {"A": _inp(), "B": _inp(), "Y": {"type": "AND", "n": 2}}
    assert equivalencia_de_circuitos((els, w), (sin, [("A", "Y", 0), ("B", "Y", 1)]),
                                     "tabla").equivalentes
    r = ejecutar_diseno(els, w, [Vector((("A", 1), ("B", 1)), (("Y", 1),)),
                                 Vector((("A", 1), ("B", 0)), (("Y", 0),))])
    assert r.fallan == 0
    nombres = {f.red for f in fallos_stuck_at(els)}
    assert nombres == {"A", "B", "g"}
    inf = atpg(els, w, "tabla")
    assert inf.redundantes == () and len(inf.detectados) == 6
    assert any(h.regla == "DRC-10" for h in check_design(els, w))   # AND(…, 1) simplificable


# -- edición --------------------------------------------------------------------------------

def test_operaciones_nuevas_y_referencias_de_bits():
    d = DigitalDesign()
    a = d.add_input(0, 0, width=4)
    sp = d.add_split(4, 4, 0)
    g = d.add_gate("AND", 8, 0)
    y = d.add_output(12, 0)
    d.connect(a, sp, 0)
    d.connect(f"{sp}.3", g, 0)
    d.connect(f"{sp}.1", g, 1)
    d.connect(g, y, 0)
    d.rename(sp, "bus")
    assert ("bus.3", g, 0) in d.wires
    d.set_width("bus", 2)                         # el bit 3 deja de existir
    assert ("bus.3", g, 0) not in d.wires and ("bus.1", g, 1) in d.wires
    for bad in (lambda: d.connect(y, g, 0), lambda: d.connect("bus", g, 0),
                lambda: d.connect(a, a, 0), lambda: d.set_width(g, 2),
                lambda: d.add_split(1), lambda: d.add_label("1x"), lambda: d.add_const(2),
                lambda: d.set_text(g, "x"), lambda: d.add_note("x" * 501)):
        with pytest.raises(ValidationError):
            bad()
    d.delete("bus")
    assert all(not w[0].startswith("bus") for w in d.wires)
    d.rotate(g)
    d.rotate(g, 3)
    assert "rot" not in d.elements[g]
    d.flip(g)
    assert d.elements[g]["flip"] is True
    d.flip(g)
    assert "flip" not in d.elements[g]


def test_alinear_distribuir_y_mover_varios():
    d = DigitalDesign()
    ids = [d.add_gate("AND", x, y) for x, y in ((0, 0), (3, 7), (10, 2))]
    d.align(ids, "top")
    assert {d.elements[i]["y"] for i in ids} == {0}
    d.distribute(ids, "x")
    assert [d.elements[i]["x"] for i in ids] == [0, 5, 10]
    d.move_many(ids, 2, 1)
    assert [d.elements[i]["x"] for i in ids] == [2, 7, 12]
    with pytest.raises(ValidationError):
        d.move_many(ids, -10, 0)
    with pytest.raises(ValidationError):
        d.align(ids[:1], "left")
    with pytest.raises(ValidationError):
        d.distribute(ids[:2], "x")


def test_copiar_y_pegar_conserva_los_cables_internos_y_deshace_si_falla():
    d = ejemplo("semisumador")
    frag = d.fragment(list(d.elements))
    nuevos = d.paste(frag, 0, 20)
    assert len(nuevos) == 6 and len(d.elements) == 12 and len(d.wires) == 12
    # los ids nuevos son distintos y la copia es la misma función
    assert not set(nuevos) & set(frag["elements"])
    internos = [w for w in d.wires if w[1] in nuevos]
    assert len(internos) == 6 and all(w[0].split(".")[0] in nuevos for w in internos)
    antes = d.snapshot()
    malo = {"schema": "digital-fragment/1", "elements": {"x": {"type": "AND", "n": 99}},
            "wires": []}
    with pytest.raises(ValidationError):
        d.paste(malo)
    assert d.snapshot() == antes
    with pytest.raises(ValidationError):
        d.paste({"schema": "otro"})


def test_json_v1_sigue_siendo_v1_y_v2_ida_y_vuelta():
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    g = d.add_gate("NAND", 4, 0)
    d.connect(a, g, 0)
    d.connect(b, g, 1)
    doc = json.loads(d.to_json())
    assert doc["schema"] == "digital-design/1"
    d.add_output(9, 0)
    doc = json.loads(d.to_json())
    assert doc["schema"] == "digital-design/2"
    otra = DigitalDesign.from_json(d.to_json())
    assert otra.elements == d.elements and sorted(otra.wires) == sorted(d.wires)
    doc_v1 = dict(doc, schema="digital-design/1")      # un /1 no puede traer tipos de DL-3
    with pytest.raises(ValidationError):
        DigitalDesign.from_json(json.dumps(doc_v1))
    for corrupto in ({**doc, "elements": {**doc["elements"], "z": {"type": "SPLIT"}}},
                     {**doc, "elements": {**doc["elements"], "z": {"type": "AND", "n": 2, "rot": 7}}},
                     {**doc, "elements": {**doc["elements"], "z": {"type": "LABEL", "net": ""}}},
                     {**doc, "wires": [*doc["wires"], ["out1", g, 0]]},
                     {**doc, "wires": [*doc["wires"], [a, g, 0]]}):
        with pytest.raises(ValidationError):
            DigitalDesign.from_json(json.dumps(corrupto))


def test_sondas_limitadas_y_diseno_pequeno_igual_que_antes():
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    prev = a
    for k in range(40):                           # 42 elementos > 32 sondas del motor
        g = d.add_gate("NAND", 4 + k, 0)
        d.connect(prev, g, 0)
        d.connect(b, g, 1)
        prev = g
    c = d.build()
    sondas = [p.probe_id for p in c.probes()]
    assert len(sondas) == 32 and a in sondas and b in sondas and prev in sondas
    pequeno = ejemplo("semisumador")
    els, wires = pequeno.datos_planos()
    assert DigitalDesign._sondas(els, wires) == [e for e in els]


def test_el_limite_del_motor_se_explica():
    d = DigitalDesign()
    a = d.add_input()
    for k in range(1100):
        g = d.add_gate("NOT", k % 50, k // 50)
        d.connect(a, g, 0)
    assert any("motor certificado admite 1024" in p for p in d.problems())
    with pytest.raises(ValidationError):
        d.build()


# -- arreglos del DRC en vivo -----------------------------------------------------------------

def test_arreglos_conservan_la_funcion():
    d = DigitalDesign()
    a, b, c, e = d.add_input(), d.add_input(), d.add_input(), d.add_input()
    g = d.add_gate("AND", 4, 0)
    d.set_arity(g, 4)
    for p, s in enumerate((a, a, b, e)):
        d.connect(s, g, p)
    n = d.add_gate("NOT", 4, 6)
    d.connect(b, n, 0)
    k = d.add_gate("AND", 8, 6)
    d.connect(b, k, 0)
    d.connect(n, k, 1)                            # b·b' = 0
    o = d.add_gate("OR", 12, 0)
    d.connect(g, o, 0)
    d.connect(k, o, 1)
    y = d.add_output(16, 0)
    d.connect(o, y, 0)
    antes = d.datos_planos()
    hs = {h.regla: h for h in d.drc()}
    assert d.arreglable(hs["DRC-09"]) and d.arreglable(hs["DRC-02b"])
    d.arreglar(hs["DRC-09"])
    assert d.elements[g]["n"] == 3
    d.arreglar(next(h for h in d.drc() if h.regla == "DRC-10" and "vale siempre" in h.mensaje))
    assert d.elements[k]["type"] == "CONST0"
    eq = equivalencia_de_circuitos(antes, d.datos_planos(), "tabla")
    assert eq.equivalentes
    d.arreglar(next(h for h in d.drc() if h.regla == "DRC-02b"))   # entrada c sin uso
    assert c not in d.elements
    x = DigitalDesign()
    i1 = x.add_input()
    gx = x.add_gate("XOR", 3, 0)
    x.connect(i1, gx, 0)
    x.connect(i1, gx, 1)
    h = next(h for h in x.drc() if h.regla == "DRC-09")
    assert not x.arreglable(h)                    # en XOR se cancelarían: no se toca
    with pytest.raises(ValidationError):
        x.arreglar(h)
