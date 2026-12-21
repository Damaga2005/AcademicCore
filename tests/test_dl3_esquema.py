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


# -- oráculo independiente: evaluar el esquema sin aplanarlo ------------------------------------
# Interpreta buses, separadores, uniones y etiquetas directamente, con tuplas de bits, sin
# usar ``esquema.py``. Se compara con aplanado + F8-Q y con ``DigitalDesign.evaluar``.

_OPS = {"AND": lambda b: int(all(b)), "OR": lambda b: int(any(b)),
        "NAND": lambda b: 1 - int(all(b)), "NOR": lambda b: 1 - int(any(b)),
        "XOR": lambda b: sum(b) % 2, "XNOR": lambda b: 1 - sum(b) % 2,
        "NOT": lambda b: 1 - b[0]}


def _oraculo_esquema(els, wires, valores):
    src = {(d, p): s for s, d, p in wires}
    memo = {}

    def ev(ref):
        if ref in memo:
            return memo[ref]
        base, _, k = ref.partition(".")
        e = els[base]
        t = e["type"]
        if k:
            r = (ev(src[(base, 0)])[int(k)],)
        elif t == "INPUT":
            w = e.get("width", 1)
            r = tuple((valores[base] >> i) & 1 for i in range(w))
        elif t in ("CONST0", "CONST1"):
            r = (int(t == "CONST1"),)
        elif t == "JOIN":
            r = tuple(ev(src[(base, i)])[0] for i in range(e["width"]))
        elif t == "LABEL":
            drv = next(x for x, v in els.items() if v["type"] == "LABEL"
                       and v["net"] == e["net"] and (x, 0) in src)
            r = ev(src[(drv, 0)])
        else:
            r = (_OPS[t]([ev(src[(base, p)])[0] for p in range(e["n"])]),)
        memo[ref] = r
        return r

    out = {}
    for y, e in els.items():
        if e["type"] == "OUTPUT":
            bits = ev(src[(y, 0)])
            if e.get("width", 1) == 1:
                out[y] = bits[0]
            else:
                out.update({f"{y}_{i}": b for i, b in enumerate(bits)})
    return out


def _esquema_aleatorio(rng: random.Random):
    els, wires, sig = {}, [], []          # sig: (ref, anchura)
    for k in range(rng.randint(1, 2)):
        els[f"a{k}"] = _inp()
        sig.append((f"a{k}", 1))
    for k in range(rng.randint(1, 2)):
        w = rng.randint(2, 3)
        els[f"B{k}"] = _inp(width=w)
        sig.append((f"B{k}", w))
    if rng.random() < 0.5:
        els["k"] = {"type": rng.choice(["CONST0", "CONST1"])}
        sig.append(("k", 1))
    for n in range(1, rng.randint(3, 9) + 1):
        uno = [r for r, w in sig if w == 1]
        bus = [(r, w) for r, w in sig if w > 1]
        op = rng.choice(["gate", "gate", "split", "join", "label"])
        rot = {"rot": rng.choice([0, 90, 180, 270])} if rng.random() < 0.3 else {}
        if op == "split" and bus:
            r, w = rng.choice(bus)
            els[f"s{n}"] = {"type": "SPLIT", "width": w, **rot}
            wires.append((r, f"s{n}", 0))
            sig += [(f"s{n}.{i}", 1) for i in range(w)]
        elif op == "join" and len(uno) >= 2:
            w = rng.randint(2, min(3, len(uno)))
            els[f"j{n}"] = {"type": "JOIN", "width": w, **rot}
            for i in range(w):
                wires.append((rng.choice(uno), f"j{n}", i))
            sig.append((f"j{n}", w))
        elif op == "label":
            r, w = rng.choice(sig)
            els[f"ld{n}"] = {"type": "LABEL", "net": f"r{n}"}
            els[f"lr{n}"] = {"type": "LABEL", "net": f"r{n}", **rot}
            wires.append((r, f"ld{n}", 0))
            sig.append((f"lr{n}", w))
        elif uno:
            kind = rng.choice(list(_OPS))
            m = 1 if kind == "NOT" else rng.randint(2, 3)
            els[f"g{n}"] = {"type": kind, "n": m, **rot}
            for p in range(m):
                wires.append((rng.choice(uno), f"g{n}", p))
            sig.append((f"g{n}", 1))
    if rng.random() < 0.3:
        els["nota"] = {"type": "NOTE", "text": "comentario"}
    for k, (r, w) in enumerate(rng.sample(sig, min(3, len(sig)))):
        els[f"Y{k}"] = {"type": "OUTPUT", **({"width": w} if w > 1 else {})}
        wires.append((r, f"Y{k}", 0))
    return els, wires


def test_aplanado_frente_al_oraculo_independiente_del_esquema():
    import itertools
    rng = random.Random(28112026)
    probados = vectores = 0
    for _ in range(250):
        els, wires = _esquema_aleatorio(rng)
        a = aplanar(els, wires)
        assert a.errores == [], (els, wires, a.errores)
        entradas = {k: v.get("width", 1) for k, v in els.items() if v["type"] == "INPUT"}
        d = DigitalDesign()
        d.elements, d.wires = {k: dict(v) for k, v in els.items()}, list(wires)
        vs, esperados = [], []
        for combo in itertools.product(*(range(1 << w) for w in entradas.values())):
            valores = dict(zip(entradas, combo))
            esp = _oraculo_esquema(els, wires, valores)
            planos = {}
            for k, w in entradas.items():
                if w == 1:
                    planos[k] = valores[k]
                else:
                    planos.update({f"{k}_{i}": (valores[k] >> i) & 1 for i in range(w)})
            vs.append(Vector(tuple(sorted(planos.items())), tuple(sorted(esp.items()))))
            got = d.evaluar(valores)
            assert {y: got[y] for y in esp} == esp
            esperados.append(esp)
        r = ejecutar_diseno(a.elements, a.wires, vs)       # motor certificado F8-Q
        assert r.fallan == 0, (els, wires, r.primer_fallo)
        probados += 1
        vectores += len(vs)
    assert probados == 250 and vectores > 5000


def test_exhaustivo_todas_las_permutaciones_de_bits_de_buses_de_2_a_4():
    """Alcance finito enumerado entero: para w = 2, 3, 4 y **cada** permutación π de los
    bits, A[w] → separador → unión con el pin i desde el bit π(i) → salida Y[w] debe dar
    Y_i = A_π(i) en las 2^w entradas (simulado con F8-Q). 2 + 6 + 24 = 32 esquemas."""
    import itertools
    total = 0
    for w in (2, 3, 4):
        for perm in itertools.permutations(range(w)):
            els = {"A": _inp(width=w), "sp": {"type": "SPLIT", "width": w},
                   "j": {"type": "JOIN", "width": w}, "Y": {"type": "OUTPUT", "width": w}}
            wires = [("A", "sp", 0), ("j", "Y", 0)] + [(f"sp.{perm[i]}", "j", i) for i in range(w)]
            a = aplanar(els, wires)
            assert a.errores == []
            vs = []
            for v in range(1 << w):
                ent = tuple((f"A_{i}", (v >> i) & 1) for i in range(w))
                esp = tuple((f"Y_{i}", (v >> perm[i]) & 1) for i in range(w))
                vs.append(Vector(ent, esp))
            assert ejecutar_diseno(a.elements, a.wires, vs).fallan == 0, perm
            total += 1
    assert total == 32


# -- enumeración completa en un alcance finito ----------------------------------------------------
# Alcance: entradas a (1 bit) y B (2 bits); todas las secuencias de 0 a 3 operaciones, cada una
# elegida entre separar un bus, NOT de un bit, AND y unión de cualquier par ordenado de bits,
# etiquetar (fuente + lectora) cualquier señal, y dos operaciones **inválidas** (NOT de un bus,
# separar un bit). Al final, una salida en cada señal. Toda secuencia se genera (2 712).

def _enumerar(sig, prof, els, wires, invalido, out):
    out.append(({k: dict(v) for k, v in els.items()}, list(wires), list(sig), invalido))
    if prof == 0 or invalido:
        return
    k = len(els)
    uno = [r for r, w in sig if w == 1]
    bus = [(r, w) for r, w in sig if w > 1]
    opciones = ([("SPLIT", r, w) for r, w in bus] + [("NOT", r) for r in uno]
                + [(op, a, b) for a in uno for b in uno for op in ("AND", "JOIN")]
                + [("LABEL", r, w) for r, w in sig]
                + [("NOT!", r) for r, _w in bus] + [("SPLIT!", r) for r in uno])
    for o in opciones:
        e2, w2, s2, bad = dict(els), list(wires), list(sig), False
        if o[0] in ("SPLIT", "SPLIT!"):
            e2[f"s{k}"] = {"type": "SPLIT", "width": 2}
            w2.append((o[1], f"s{k}", 0))
            s2 += [(f"s{k}.0", 1), (f"s{k}.1", 1)]
            bad = o[0] == "SPLIT!"
        elif o[0] in ("NOT", "NOT!"):
            e2[f"g{k}"] = {"type": "NOT", "n": 1}
            w2.append((o[1], f"g{k}", 0))
            s2.append((f"g{k}", 1))
            bad = o[0] == "NOT!"
        elif o[0] == "AND":
            e2[f"g{k}"] = {"type": "AND", "n": 2}
            w2 += [(o[1], f"g{k}", 0), (o[2], f"g{k}", 1)]
            s2.append((f"g{k}", 1))
        elif o[0] == "JOIN":
            e2[f"j{k}"] = {"type": "JOIN", "width": 2}
            w2 += [(o[1], f"j{k}", 0), (o[2], f"j{k}", 1)]
            s2.append((f"j{k}", 2))
        else:
            e2[f"ld{k}"] = {"type": "LABEL", "net": f"n{k}"}
            e2[f"lr{k}"] = {"type": "LABEL", "net": f"n{k}"}
            w2.append((o[1], f"ld{k}", 0))
            s2.append((f"lr{k}", o[2]))
        _enumerar(s2, prof - 1, e2, w2, bad, out)


def test_enumeracion_completa_del_aplanado_en_un_alcance_finito():
    casos = []
    _enumerar([("a", 1), ("B", 2)], 3, {"a": _inp(), "B": _inp(width=2)}, [], False, casos)
    assert len(casos) == 2712
    validos = invalidos = vectores = 0
    for els, wires, sig, invalido in casos:
        for i, (r, w) in enumerate(sig):
            els[f"Y{i}"] = {"type": "OUTPUT", **({"width": w} if w > 1 else {})}
            wires.append((r, f"Y{i}", 0))
        a = aplanar(els, wires)
        if invalido:                     # falla cerrado: el error de anchura se detecta
            assert any(h.regla == "DRC-08" for h in a.errores), (els, wires)
            invalidos += 1
            continue
        assert a.errores == [], (els, wires, a.errores)
        d = DigitalDesign()
        d.elements, d.wires = els, wires
        vs = []
        for av in (0, 1):
            for bv in range(4):
                esp = _oraculo_esquema(els, wires, {"a": av, "B": bv})
                got = d.evaluar({"a": av, "B": bv})
                assert {y: got[y] for y in esp} == esp, (els, wires)
                vs.append(Vector((("B_0", bv & 1), ("B_1", bv >> 1), ("a", av)),
                                 tuple(sorted(esp.items()))))
        assert ejecutar_diseno(a.elements, a.wires, vs).fallan == 0, (els, wires)   # F8-Q
        vectores += len(vs)
        validos += 1
    # recuento del alcance (medido): 2 712 secuencias = 2 321 válidas + 391 inválidas
    assert (validos, invalidos, vectores) == (2321, 391, 2321 * 8)


def test_drc_de_una_cadena_profunda_declara_lo_no_comprobado():
    """Más de 400 niveles: la parte semántica de DRC-10 no se puede hacer y se dice; el resto
    de reglas sí se comprueba (antes la excepción se tragaba y el editor decía «sin hallazgos»)."""
    els = {"A": _inp()}
    wires = []
    prev = "A"
    for k in range(450):
        els[f"n{k}"] = {"type": "NOT", "n": 1}
        wires.append((prev, f"n{k}", 0))
        prev = f"n{k}"
    hs = check_design(els, wires)
    assert [(h.regla, h.elemento) for h in hs if "no hecha" in h.mensaje] == [("DRC-10", "*")]
    roto = dict(els, n3={"type": "NOT", "n": 1, "x": 0})
    assert any(h.regla == "DRC-01" for h in check_design(roto, wires[:3] + wires[4:]))
