# SPDX-License-Identifier: MIT
"""DL-9: componentes de la biblioteca (``MSI``) y subcircuitos (``SUB``) dentro de un
esquema: aplanado, DRC, modo en vivo, «abrir», JSON y el lienzo.

Oráculos: el diseño con el bloque se evalúa por el camino del esquema (``aplanar`` +
``evaluar_plano`` del modo en vivo, o el motor de eventos en lo secuencial) y se compara
con el componente evaluado aparte (``msi.evaluar_lote``, ya verificado contra su
especificación por BDD en ``test_dl9_formal``) o con un modelo en Python (la RAM). Esto
prueba el **cableado del bloque en el esquema** (pines, anchuras, prefijos, orden de
bits), no vuelve a probar el componente.
"""

from __future__ import annotations

import json
import random

import pytest

from academic_core.application.digital_design import DigitalDesign
from academic_core.domain.digital import esquema as E
from academic_core.domain.digital import msi as M
from academic_core.errors import ValidationError


def _con_bloque(tipo: str, params: dict):
    """Diseño: una entrada por pin (de su anchura) → bloque → una salida por pin."""
    d = DigitalDesign("t")
    b = d.add_msi(tipo, params, 10, 0)
    c = M.CATALOGO[tipo](**params)
    ent, sal = {}, {}
    for p, pin in enumerate(c.entradas):
        i = d.add_input(0, 3 * p, width=pin.anchura)
        d.connect(i, b, p)
        ent[pin.nombre] = i
    for k, pin in enumerate(c.salidas):
        o = d.add_output(20, 3 * k, width=pin.anchura)
        d.connect(f"{b}.{k}", o, 0)
        sal[pin.nombre] = o
    return d, b, c, ent, sal


def _salidas(d: DigitalDesign, b: str, c, vals: dict) -> dict:
    planos = d.evaluar(vals)
    return {pin.nombre: d.valor_de_ref(f"{b}.{k}", planos) for k, pin in enumerate(c.salidas)}


COMBINACIONALES = [(t, p) for t, p in M.PLANTILLAS.items()
                   if not M.CATALOGO[t](**p).biestables] + [
    ("ALU", {"n": 8}), ("MUL", {"n": 3}), ("SHIFT", {"k": 3, "modo": "aritmetico",
                                                    "sentido": "derecha"}),
    ("DIV", {"n": 3}), ("BIN2BCD", {"n": 6})]


@pytest.mark.parametrize("tipo, params", COMBINACIONALES,
                         ids=[f"{t}-{i}" for i, (t, _p) in enumerate(COMBINACIONALES)])
def test_bloque_en_el_esquema_da_lo_mismo_que_el_componente(tipo, params):
    d, b, c, ent, _sal = _con_bloque(tipo, params)
    assert [h for h in d.drc() if h.gravedad == "error"] == []
    assert [h for h in d.drc() if h.elemento == b] == []    # sin avisos internos
    rng = random.Random(tipo)
    bits = sum(p.anchura for p in c.entradas)
    if bits <= 10:
        vs = [{p.nombre: (x >> sum(q.anchura for q in c.entradas[:i])) & ((1 << p.anchura) - 1)
               for i, p in enumerate(c.entradas)} for x in range(1 << bits)]
    else:
        vs = [{p.nombre: rng.randrange(1 << p.anchura) for p in c.entradas} for _ in range(300)]
    if tipo == "ENC":                                      # dominio: una sola entrada a 1
        vs = [{"D": 1 << i} for i in range(1 << params["k"])]
    esp = M.evaluar_lote(c, vs)
    for v, e in zip(vs, esp, strict=True):
        assert _salidas(d, b, c, {ent[k]: x for k, x in v.items()}) == e, v


def test_ram_en_el_esquema_contra_un_modelo():
    d, b, _c, ent, _sal = _con_bloque("RAM", {"a": 2, "w": 4})
    assert [h for h in d.drc() if h.gravedad == "error"] == []
    rng = random.Random(9)
    mem = [0] * 4
    historia = [{}]
    for _ in range(30):
        a, din, we = rng.randrange(4), rng.randrange(16), rng.randrange(2)
        base = {ent["A"]: a, ent["DIN"]: din, ent["WE"]: we}
        historia += [{**base, ent["CLK"]: 0}, {**base, ent["CLK"]: 1}]
        if we:
            mem[a] = din
        # lectura asíncrona de la dirección que se pide, tras el flanco
        lee = rng.randrange(4)
        historia.append({ent["A"]: lee, ent["CLK"]: 1})
        out = d.evaluar_secuencial(historia)
        planos = {k: int(v) for k, v in out.items() if v in ("0", "1")}
        assert d.valor_de_ref(f"{b}.0", planos) == mem[lee]


def test_errores_de_pines_y_parametros():
    d = DigitalDesign("t")
    b = d.add_msi("RCA", {"n": 4})
    a = d.add_input(width=3)
    d.connect(a, b, 0)                                     # A es de 4 bits
    reglas = {(h.regla, h.elemento) for h in d.drc() if h.gravedad == "error"}
    assert ("DRC-08", b) in reglas and ("DRC-01", b) in reglas
    with pytest.raises(ValidationError):
        d.add_msi("RCA", {"n": 0})
    with pytest.raises(ValidationError):
        d.add_msi("NOEXISTE", {})
    # parámetros mal formados que harían saltar ValueError dentro del constructor
    for params in ({"n": 3, "funciones": [["F"]]}, {"n": 3, "funciones": 5}, {"x": 1}):
        assert isinstance(E.interior({"type": "MSI", "componente": "PLA", "params": params}), str)
    # el esquema con un bloque malo da DRC-11 y no lanza
    d.elements["malo"] = {"type": "MSI", "x": 0, "y": 0, "componente": "PLA",
                          "params": {"n": 3, "funciones": [["F"]]}}
    assert any(h.regla == "DRC-11" and h.elemento == "malo" for h in d.drc())


def test_set_msi_recorta_los_cables_de_pines_que_desaparecen():
    d, b, *_ = _con_bloque("DEC", {"k": 2})
    n_antes = len(d.wires)
    d.set_msi(b, {"k": 2, "habilitacion": False})         # quita el pin EN
    assert len(d.wires) == n_antes - 1
    with pytest.raises(ValidationError):
        d.set_msi(b, {"k": 99})
    assert d.elements[b]["params"] == {"k": 2, "habilitacion": False}


def _semisumador() -> DigitalDesign:
    h = DigitalDesign("ha")
    a, b_ = h.add_input(), h.add_input()
    x, y = h.add_gate("XOR"), h.add_gate("AND")
    for g in (x, y):
        h.connect(a, g, 0)
        h.connect(b_, g, 1)
    s, c = h.add_output(), h.add_output()
    h.connect(x, s, 0)
    h.connect(y, c, 0)
    return h


def test_subcircuito_anidado_y_su_limite():
    ha = _semisumador()
    d = DigitalDesign("fa")
    s1 = d.add_sub(ha, "ha")
    s2 = d.add_sub(ha, "ha")
    a, b, ci = d.add_input(), d.add_input(), d.add_input()
    d.connect(a, s1, 0)
    d.connect(b, s1, 1)
    d.connect(f"{s1}.0", s2, 0)
    d.connect(ci, s2, 1)
    o = d.add_gate("OR")
    d.connect(f"{s1}.1", o, 0)
    d.connect(f"{s2}.1", o, 1)
    s, co = d.add_output(), d.add_output()
    d.connect(f"{s2}.0", s, 0)
    d.connect(o, co, 0)
    assert [h for h in d.drc() if h.gravedad == "error"] == []
    for x in range(8):
        v = d.evaluar({a: x & 1, b: x >> 1 & 1, ci: x >> 2})
        tot = (x & 1) + (x >> 1 & 1) + (x >> 2)
        assert (d.valor_de_ref(f"{s2}.0", v), d.valor_de_ref(o, v)) == (tot & 1, tot >> 1)
    # el sumador completo como subcircuito de otro diseño (dos niveles) sigue sumando
    top = DigitalDesign("top")
    f = top.add_sub(d, "fa")
    ins = [top.add_input() for _ in range(3)]
    for p, i in enumerate(ins):
        top.connect(i, f, p)
    for k in range(2):
        top.connect(f"{f}.{k}", top.add_output(), 0)
    for x in range(8):
        v = top.evaluar({ins[0]: x & 1, ins[1]: x >> 1 & 1, ins[2]: x >> 2})
        tot = (x & 1) + (x >> 1 & 1) + (x >> 2)
        assert top.valor_de_ref(f"{f}.0", v) == tot & 1
        assert top.valor_de_ref(f"{f}.1", v) == tot >> 1
    # anidar más de MAX_ANIDADO niveles falla cerrado (no se coloca)
    cur = ha
    with pytest.raises(ValidationError, match="anidados"):
        for _ in range(E.MAX_ANIDADO + 2):
            nxt = DigitalDesign("n")
            s = nxt.add_sub(cur, "s")
            i1, i2 = nxt.add_input(), nxt.add_input()
            nxt.connect(i1, s, 0)
            nxt.connect(i2, s, 1)
            o1 = nxt.add_output()
            nxt.connect(f"{s}.0", o1, 0)
            cur = nxt


def test_subcircuito_con_errores_o_sin_salidas_no_se_coloca():
    malo = DigitalDesign("m")
    g = malo.add_gate("AND")
    o = malo.add_output()
    malo.connect(g, o, 0)                                 # puerta sin entradas
    d = DigitalDesign("t")
    with pytest.raises(ValidationError, match="errores"):
        d.add_sub(malo, "m")
    sin = DigitalDesign("s")
    sin.add_input()
    with pytest.raises(ValidationError, match="salidas"):
        d.add_sub(sin, "s")


def test_choque_de_nombres_con_el_prefijo_interno():
    d, *_ = _con_bloque("HA", {})
    interno = next(iter(E.aplanar(d.elements, d.wires).elements))
    assert interno.startswith("_0_")
    d.elements[interno] = {"type": "CONST0", "x": 30, "y": 30}
    assert any(h.regla == "DRC-07" for h in d.drc())


def test_json_y_abrir():
    d, b, c, ent, _sal = _con_bloque("ALU", {"n": 4})
    d2 = DigitalDesign.from_json(d.to_json())
    assert d2.elements[b] == d.elements[b]
    vals = {ent["A"]: 9, ent["B"]: 3, ent["F"]: 2}
    assert _salidas(d2, b, c, vals) == _salidas(d, b, c, vals) == M.evaluar(c, A=9, B=3, F=2)
    # «abrir» un componente: su red de puertas con pines de bus, sin errores y equivalente
    dentro = d.abrir(b)
    assert [h for h in dentro.drc() if h.gravedad == "error"] == []
    ins = {e: x for e, x in dentro.elements.items() if x["type"] == "INPUT"}
    outs = sorted(e for e, x in dentro.elements.items() if x["type"] == "OUTPUT")
    assert sorted(ins) == ["in_A", "in_B", "in_F"]
    rng = random.Random(3)
    for _ in range(100):
        a, bb, f = rng.randrange(16), rng.randrange(16), rng.randrange(8)
        v = dentro.evaluar({"in_A": a, "in_B": bb, "in_F": f})
        esp = M.evaluar(c, A=a, B=bb, F=f)
        for o in outs:
            src = dentro.source_of(o, 0)
            assert dentro.valor_de_ref(src, v) == esp[o.removeprefix("out_")]
    # «abrir» un subcircuito: una copia de su diseño; editarlo no cambia el original
    ha = _semisumador()
    s = d.add_sub(ha, "ha")
    copia = d.abrir(s)
    assert copia.elements == d.elements[s]["diseno"]["elements"]
    copia.elements.clear()
    assert d.elements[s]["diseno"]["elements"]
    json.loads(d.to_json())


def test_set_sub_escribe_el_interior_y_recorta_pines():
    ha = _semisumador()
    d = DigitalDesign("t")
    s = d.add_sub(ha, "ha")
    i1, i2 = d.add_input(), d.add_input()
    d.connect(i1, s, 0)
    d.connect(i2, s, 1)
    o = d.add_output()
    d.connect(f"{s}.1", o, 0)
    nuevo = d.abrir(s)
    salida_c = sorted(e for e, x in nuevo.elements.items() if x["type"] == "OUTPUT")[1]
    nuevo.delete(salida_c)                                  # queda una sola salida
    d.set_sub(s, nuevo)
    assert not any(w[0] == f"{s}.1" for w in d.wires)
    nuevo.elements.clear()
    with pytest.raises(ValidationError):
        d.set_sub(s, nuevo)


# --- el lienzo ---------------------------------------------------------------------------

@pytest.fixture
def pagina(qapp):
    from academic_core.ui.digital_editor import DigitalEditorPage

    class S:
        def register_design(self, d):
            return "k"
    return DigitalEditorPage(S())


def test_lienzo_coloca_abre_y_aplica(pagina, tmp_path):
    from academic_core.ui import digital_geometria as G
    cv = pagina.canvas
    eid = pagina.insertar_bloque("ALU")
    el = cv.design.elements[eid]
    assert el["params"] == M.PLANTILLAS["ALU"]
    assert G.tamano_local(el) == (G.ANCHO_BLOQUE, 6.0)      # 5 salidas (Y Z N C V) + 1
    assert len(G.pines_locales(el)) == 3
    assert [s for s, _p in G.salidas(el)] == [".0", ".1", ".2", ".3", ".4"]
    assert cv._width_of(f"{eid}.0") == 4 and cv._width_of(f"{eid}.1") == 1
    assert cv.set_msi_params(eid, '{"n": 8}') and cv.design.elements[eid]["params"] == {"n": 8}
    assert not cv.set_msi_params(eid, "{no es json")
    assert not cv.set_msi_params(eid, '{"n": 0}')
    assert cv.design.elements[eid]["params"] == {"n": 8}
    cv.grab()                                               # pinta sin lanzar
    v = pagina.abrir_bloque(eid)
    assert v.canvas.solo_lectura and not v.aplicar()
    n = len(v.canvas.design.elements)
    assert v.canvas.place("AND", 1, 1) is None and len(v.canvas.design.elements) == n
    v.close()
    # subcircuito desde un archivo
    f = tmp_path / "ha.json"
    f.write_text(_semisumador().to_json(), encoding="utf-8")
    s = pagina.insertar_sub_de_archivo(str(f))
    assert cv.design.elements[s]["type"] == "SUB"
    assert pagina.insertar_sub_de_archivo(str(tmp_path / "no.json")) is None
    w = pagina.abrir_bloque(s)
    assert not w.canvas.solo_lectura
    salida = sorted(e for e, x in w.canvas.design.elements.items() if x["type"] == "OUTPUT")[1]
    assert w.canvas._do("Borrar", w.canvas.design.delete, salida)
    assert w.aplicar()
    assert len(E.interior(cv.design.elements[s]).salidas) == 1
    assert cv.undo()                                        # un paso de deshacer
    assert len(E.interior(cv.design.elements[s]).salidas) == 2
    w.close()


@pytest.mark.parametrize("tipo", sorted(M.PLANTILLAS))
def test_plantillas_y_abrir_todos_los_tipos(tipo):
    """Cada tipo del catálogo tiene plantilla, se coloca, se abre sin errores y su interior
    abierto tiene un pin de bus por cada pin del componente."""
    assert set(M.PLANTILLAS) == set(M.CATALOGO)
    d = DigitalDesign("t")
    b = d.add_msi(tipo, M.PLANTILLAS[tipo])
    c = M.CATALOGO[tipo](**M.PLANTILLAS[tipo])
    dentro = d.abrir(b)
    assert [h for h in dentro.drc() if h.gravedad == "error"] == []
    ins = sorted(e for e, x in dentro.elements.items() if x["type"] == "INPUT")
    outs = sorted(e for e, x in dentro.elements.items() if x["type"] == "OUTPUT")
    assert ins == sorted(f"in_{p.nombre}" for p in c.entradas)
    assert outs == sorted(f"out_{p.nombre}" for p in c.salidas)


def test_ayuda_de_cada_componente():
    for tipo, f in M.CATALOGO.items():
        assert f.__doc__ and len(f.__doc__.split()) >= 5, tipo      # documentado
        txt = M.ayuda(tipo)
        c = f(**M.PLANTILLAS[tipo])
        assert txt.startswith(tipo) and all(f"{p.nombre}[{p.anchura}]" in txt
                                            for p in (*c.entradas, *c.salidas))
    with pytest.raises(ValidationError):
        M.ayuda("NOEXISTE")


SECUENCIALES = [(t, p) for t, p in M.PLANTILLAS.items() if M.CATALOGO[t](**p).biestables]


@pytest.mark.parametrize("tipo, params", SECUENCIALES, ids=[t for t, _p in SECUENCIALES])
def test_bloques_secuenciales_en_el_esquema(tipo, params):
    """El bloque con biestables, simulado por el esquema en el motor de eventos (modo en
    vivo, ``evaluar_secuencial``), contra ``msi.simular_ciclos`` del componente: tras cada
    ciclo (CLK a 0 con los datos y luego a 1), las salidas coinciden."""
    d, b, c, ent, _sal = _con_bloque(tipo, params)
    assert [h for h in d.drc() if h.gravedad == "error"] == []
    rng = random.Random(tipo)
    datos = [p for p in c.entradas if p.nombre != "CLK"]
    pasos = [{p.nombre: rng.randrange(1 << p.anchura) for p in datos} for _ in range(25)]
    historia = [{}]
    for k, paso in enumerate(pasos):
        base = {ent[n]: v for n, v in paso.items()}
        historia += [{**base, ent["CLK"]: 0}, {**base, ent["CLK"]: 1}]
        if k % 5 == 4 or k == len(pasos) - 1:
            # salidas tras el flanco k: las de simular_ciclos en el paso k+1 con las mismas
            # entradas (se leen antes del flanco siguiente)
            esp = M.simular_ciclos(c, [*pasos[:k + 1], paso])[0][-1]
            out = d.evaluar_secuencial(historia)
            planos = {x: int(v) for x, v in out.items() if v in ("0", "1")}
            obt = {p.nombre: d.valor_de_ref(f"{b}.{j}", planos) for j, p in enumerate(c.salidas)}
            assert obt == esp, (k, obt, esp)


# --- programables: autocomprobación en la construcción --------------------------------------

def test_programables_se_autocomprueban_en_todas_sus_entradas(monkeypatch):
    """PLA, PAL, ROM, LUT y celda simulan su red en todas las entradas al construirse y la
    comparan con la función o el contenido pedidos. Si el constructor se equivocara (aquí,
    estropeado a propósito), la construcción falla en vez de devolver el circuito."""
    import random as _r
    rng = _r.Random(3)
    # sin estropear: tamaños grandes y contenidos al azar se construyen
    M.rom(8, 16, [rng.randrange(1 << 16) for _ in range(256)])
    M.pla(5, [("F", rng.sample(range(32), 11), rng.sample(range(32), 0)),
              ("G", rng.sample(range(32), 14))])
    M.pal(6, [("F", [0, 63])], terminos=2)
    # un producto al que le falta un literal
    real = M._producto

    def producto_roto(r, x, nx, imp, n):
        g = real(r, x, nx, imp, n)
        return r.o(g, x[0])
    monkeypatch.setattr(M, "_producto", producto_roto)
    for crea in (lambda: M.pla(3, [("F", [6])]), lambda: M.pal(3, [("F", [6])])):
        with pytest.raises(ValidationError, match="autocomprobación"):
            crea()
    monkeypatch.setattr(M, "_producto", real)
    # un decodificador de direcciones que se equivoca en una línea
    real_m = M._minterm

    def minterm_roto(r, ad, na, i):
        lits = real_m(r, ad, na, i)
        return lits[:-1] if i == 3 else lits
    monkeypatch.setattr(M, "_minterm", minterm_roto)
    for crea in (lambda: M.rom(2, 2, [0, 0, 0, 1]), lambda: M.lut(2, [0, 0, 0, 1]),
                 lambda: M.celda_logica([0, 0, 0, 1] + [0] * 12),
                 lambda: M.celda_logica([0, 0, 0, 1] + [0] * 12, False)):
        with pytest.raises(ValidationError, match="autocomprobación"):
            crea()


# --- todas las instancias dentro del esquema: el aplanado es el componente ----------------

def _instancias_todas():
    import test_dl9_formal as F
    grupos: dict[str, list] = {}
    for inst in [*F._dominio(), *F._exhaustivos()]:
        grupos.setdefault(inst[0], []).append(inst)
    # programables: su contenido no se puede recorrer; 20 contenidos al azar de cada uno
    rng = random.Random(77)
    for _ in range(20):
        n = rng.randint(1, 4)
        f = ("F", rng.sample(range(1 << n), rng.randint(0, 1 << n)))
        grupos.setdefault("PLA", []).append(("PLA", n, [f]))
        grupos.setdefault("PAL", []).append(("PAL", n, [f], 16))
        a, w = rng.randint(1, 5), rng.randint(1, 8)
        grupos.setdefault("ROM", []).append(("ROM", a, w, [rng.randrange(1 << w)
                                                            for _ in range(1 << a)]))
        grupos.setdefault("LUT", []).append(("LUT", a, [rng.randrange(2) for _ in range(1 << a)]))
        grupos.setdefault("CELL", []).append(("CELL", [rng.randrange(2) for _ in range(16)],
                                              rng.random() < 0.5))
    return grupos


_TODAS = _instancias_todas()


def _aplanado_es_el_componente(c) -> list[str]:
    """Diferencias entre el bloque aplanado en un esquema y la red del componente. Vacío =
    el aplanado tiene exactamente las mismas puertas, constantes y biestables (con el
    prefijo del bloque) y los mismos cables, con cada bit de pin de entrada sustituido por el
    bit externo que le llega y cada bit de salida llevado a la salida del esquema."""
    d = DigitalDesign("t")
    b = d.add_msi(c.tipo, json.loads(json.dumps(c.parametros)), 10, 0)
    ent, sal = {}, {}
    for p, pin in enumerate(c.entradas):
        ent[pin.nombre] = d.add_input(0, 3 * p, width=pin.anchura)
        d.connect(ent[pin.nombre], b, p)
    for k, pin in enumerate(c.salidas):
        sal[pin.nombre] = d.add_output(20, 3 * k, width=pin.anchura)
        d.connect(f"{b}.{k}", sal[pin.nombre], 0)
    a = E.aplanar(d.elements, d.wires)
    dif = [f"hallazgo {h.regla}: {h.mensaje}" for h in a.errores]
    externo = {}
    for pin in c.entradas:
        for k, i in enumerate(c.bits(pin.nombre)):
            externo[i] = ent[pin.nombre] if pin.anchura == 1 else E.bit(ent[pin.nombre], k)

    def f(i):
        return externo.get(i, "_0_" + i)
    internos = {i: e for i, e in c.elements.items() if e["type"] not in ("INPUT", "OUTPUT")}
    flat_bloque = {i: e for i, e in a.elements.items() if i.startswith("_0_")}
    if set(flat_bloque) != {"_0_" + i for i in internos}:
        dif.append("elementos distintos")
    dif += [i for i, e in internos.items() if flat_bloque.get("_0_" + i) != e]
    esperado = {(f(s), "_0_" + t, p) for s, t, p in c.wires
                if c.elements[t]["type"] != "OUTPUT"}
    obtenido = {w for w in a.wires if w[1].startswith("_0_")}
    if esperado != obtenido:
        dif.append(f"cables: faltan {len(esperado - obtenido)}, sobran {len(obtenido - esperado)}")
    fuente = {(t, p): s for s, t, p in c.wires}
    plano = {(t, p): s for s, t, p in a.wires}
    for pin in c.salidas:
        o = sal[pin.nombre]
        for k, i in enumerate(c.bits(pin.nombre)):
            ob = o if pin.anchura == 1 else E.bit(o, k)
            if plano.get((ob, 0)) != f(fuente[(i, 0)]):
                dif.append(f"salida {pin.nombre}[{k}]")
    return dif


@pytest.mark.parametrize("tipo", sorted(_TODAS))
def test_todas_las_instancias_aplanadas_son_el_componente(tipo):
    import test_dl9_formal as F
    malos = []
    for inst in _TODAS[tipo]:
        dif = _aplanado_es_el_componente(F._crea(*inst))
        if dif:
            malos.append((inst, dif[:3]))
    assert malos == [], malos[:3]


def test_la_comparacion_estructural_detecta_un_cambio():
    c = M.sumador_rizado(3)
    assert _aplanado_es_el_componente(c) == []
    g = next(i for i, e in c.elements.items() if e["type"] == "AND")
    otro = M.sumador_rizado(3)
    otro.elements[g] = {**otro.elements[g], "type": "OR"}      # lo que se compara es c
    assert _aplanado_es_el_componente(otro) != []


# --- los diálogos de Qt, con respuestas preparadas ------------------------------------------

def test_dialogos_del_lienzo(pagina, monkeypatch, tmp_path):
    """Los manejadores reales de los diálogos (no los métodos de debajo): el diálogo de
    parámetros de un componente, el de la vista de una salida (anchura, vista, filas,
    base), el combo de componentes, «Subcircuito…», «Abrir bloque» y el doble clic en un
    subcircuito. ``QInputDialog``/``QFileDialog`` devuelven respuestas preparadas."""
    from PySide6 import QtWidgets
    from PySide6.QtWidgets import QInputDialog
    respuestas: list = []

    def siguiente(*_a, **_k):
        return respuestas.pop(0)
    for nombre in ("getMultiLineText", "getInt", "getItem"):
        monkeypatch.setattr(QInputDialog, nombre, staticmethod(siguiente))
    cv = pagina.canvas
    # combo de componentes → coloca con la plantilla
    pagina.bloque.setCurrentIndex(pagina.bloque.findData("RCA"))
    pagina._bloque(0)
    eid = next(i for i, e in cv.design.elements.items() if e.get("componente") == "RCA")
    assert pagina.bloque.currentIndex() == 0
    # diálogo de parámetros: aceptar, JSON malo, cancelar
    respuestas += [('{"n": 6}', True)]
    cv.edit_properties(eid)
    assert cv.design.elements[eid]["params"] == {"n": 6}
    respuestas += [("{malo", True)]
    cv.edit_properties(eid)
    respuestas += [('{"n": 2}', False)]
    cv.edit_properties(eid)
    assert cv.design.elements[eid]["params"] == {"n": 6}
    # diálogo de la salida: anchura 8, matriz de 2 filas; luego sonda en decimal con signo
    o = cv.place("OUTPUT", 30, 30)
    respuestas += [(8, True), ("Matriz de LED", True), (2, True)]
    cv.edit_properties(o)
    assert cv.design.elements[o] == {**cv.design.elements[o], "width": 8, "vista": "matriz",
                                     "filas": 2}
    respuestas += [(8, True), ("Sonda (valor)", True), ("sdec", True)]
    cv.edit_properties(o)
    assert cv.design.elements[o].get("base") == "sdec" and "vista" not in cv.design.elements[o]
    respuestas += [(8, True), ("Matriz de LED", True), (3, True)]   # 3 no divide 8: no cambia
    cv.edit_properties(o)
    assert "vista" not in cv.design.elements[o]
    respuestas += [(4, True), ("Visor hexadecimal", False)]         # cancela tras la anchura
    cv.edit_properties(o)
    assert cv.design.elements[o]["width"] == 4 and "vista" not in cv.design.elements[o]
    assert respuestas == []
    # «Subcircuito…» con el diálogo de fichero
    f = tmp_path / "ha.json"
    f.write_text(_semisumador().to_json(), encoding="utf-8")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: (str(f), "JSON (*.json)")))
    pagina._insertar_sub()
    s = next(i for i, e in cv.design.elements.items() if e["type"] == "SUB")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName",
                        staticmethod(lambda *a, **k: ("", "")))
    n = len(cv.design.elements)
    pagina._insertar_sub()                                          # cancelado
    assert len(cv.design.elements) == n
    # doble clic (edit_properties) en un subcircuito abre su ventana; «Abrir bloque» igual
    antes = len(pagina.ventanas)
    cv.edit_properties(s)
    assert len(pagina.ventanas) == antes + 1 and pagina.ventanas[-1].es_sub
    cv.select([eid])
    pagina._abrir_seleccion()
    assert pagina.ventanas[-1].canvas.solo_lectura
    cv.select([])
    pagina._abrir_seleccion()
    assert "Elige" in pagina.hint.text()
    for v in pagina.ventanas:
        v.close()
