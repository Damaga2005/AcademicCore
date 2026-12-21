# SPDX-License-Identifier: MIT
"""DL-12: ejercicios secuenciales «circuito digital» (``digital-seq-exercise/1``).

Oráculo independiente, escrito aquí:

- ``_sim_circuito``: simulador ciclo a ciclo del diseño **plano** (puertas por su tabla,
  biestables D/T/JK/SR por su ecuación característica, todos al flanco de CLK). No usa ni
  el motor ampliado, ni ``fsm_de_esquema``, ni ``distinguir``.
- ``_sim_fsm``: recorrido de la tabla de la FSM leída del **texto** del enunciado con un
  lector propio (no ``desde_texto``).

El corrector dice «correcto» si y solo si ninguna secuencia distingue; el oráculo lo
contrasta con **todas** las secuencias de hasta ``L`` pasos (exhaustivo en esa longitud,
no en general: una diferencia más larga solo la ve el corrector). Con «incorrecto», el
contraejemplo del corrector se reproduce con el oráculo y es el más corto (ninguna
secuencia más corta distingue según el oráculo).
"""

from __future__ import annotations

import itertools
import json
import random

import pytest
from test_dl12_corrector import _F

from academic_core.application import digital_ejercicios_seq as Q
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_ejercicios import DigitalExercisesService
from academic_core.domain.digital import conceptos as CO
from academic_core.errors import ValidationError

L = 6


def _lee_fsm(texto: str):
    cab, filas = {}, []
    for lin in texto.splitlines():
        lin = lin.strip()
        if not lin:
            continue
        if "|" in lin:
            filas.append([p.strip() for p in lin.split("|")])
        else:
            k, v = lin.split(":", 1)
            cab[k.strip()] = v.strip()
    ent = [] if cab["entradas"] in ("", "-") else cab["entradas"].split()
    sal = cab["salidas"].split()
    sig = {e: s.split() for e, s, _ in filas}
    out = {e: o.split() for e, _, o in filas}
    return cab["tipo"], ent, sal, cab["inicial"], sig, out


def _sim_fsm(texto: str, seq):
    """Salidas paso a paso (Moore: también la del estado final) como cadenas de bits."""
    tipo, _ent, _sal, e, sig, out = _lee_fsm(texto)
    r = []
    for c in seq:
        r.append(out[e][0] if tipo == "moore" else out[e][c])
        e = sig[e][c]
    if tipo == "moore":
        r.append(out[e][0])
    return r, tipo


_CARACT = {"DFF": lambda q, a: a[0], "TFF": lambda q, a: q ^ a[0],
           "JKFF": lambda q, a: (a[0] & (1 - q)) | ((1 - a[1]) & q),
           "SRFF": lambda q, a: a[0] | ((1 - a[1]) & q)}
_PINES = {"DFF": 1, "TFF": 1, "JKFF": 2, "SRFF": 2}


def _sim_circuito(dis: DigitalDesign, entradas: list[str], salidas: list[str], seq, moore):
    el, wires = dis.datos_planos()
    src = {(d, p): s for s, d, p in wires}
    ffs = sorted(k for k, e in el.items() if e["type"] in _CARACT)
    q = {f: int(el[f].get("inicial", 0)) for f in ffs}

    def val(x, env, memo):
        if x in memo:
            return memo[x]
        t = el[x]["type"]
        if t == "INPUT":
            v = env[x]
        elif t in ("CONST0", "CONST1"):
            v = int(t[-1])
        elif t in _CARACT:
            v = q[x]
        elif t == "OUTPUT":
            v = val(src[(x, 0)], env, memo)
        else:
            k = 1 if t == "NOT" else el[x]["n"]
            v = _F[t]([val(src[(x, p)], env, memo) for p in range(k)])
        memo[x] = v
        return v
    oid = {y: (f"out_{y}" if f"out_{y}" in el else y) for y in salidas}
    r = []
    for c in list(seq) + ([None] if moore else []):
        env = {x: (0 if c is None else (c >> (len(entradas) - 1 - i)) & 1)
               for i, x in enumerate(entradas)}
        memo: dict = {}
        r.append("".join(str(val(oid[y], env, memo)) for y in salidas))
        if c is None:
            break
        q = {f: _CARACT[el[f]["type"]](q[f], [val(src[(f, p)], env, memo)
                                               for p in range(_PINES[el[f]["type"]])])
             for f in ffs}
    return r


def _oraculo(crudo, dis, L=L):
    """Primera secuencia (más corta, en orden) que distingue según el oráculo, o None."""
    tipo, ent, sal, *_ = _lee_fsm(crudo["fsm"])
    ncomb = 1 << len(ent)
    for k in range(L + 1):
        for seq in itertools.product(range(ncomb), repeat=k):
            a, _ = _sim_fsm(crudo["fsm"], seq)
            b = _sim_circuito(dis, ent, sal, seq, tipo == "moore")
            if a != b:
                return list(seq), a, b
    return None


SEMILLAS = range(6)


@pytest.mark.parametrize("plantilla", list(Q.PLANTILLAS))
@pytest.mark.parametrize("nivel", [1, 2, 3])
def test_solucion_generada_correcta_segun_el_oraculo(plantilla, nivel):
    for s in SEMILLAS:
        c = Q.generar(plantilla, s, nivel)
        dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
        assert Q.corregir(Q.cargar(c), dis).veredicto == "correcto"
        assert _oraculo(c, dis) is None, (plantilla, nivel, s)
        el, _ = dis.datos_planos()
        ffs = [e["type"] for e in el.values() if e["type"] in _CARACT]
        r = c["restricciones"]
        assert set(ffs) <= set(r["biestables"]) and len(ffs) <= r["max_biestables"]


def _mutantes(dis: DigitalDesign, rng, n=6):
    """Mutantes: tipo de puerta cambiado, cable de entrada cambiado, inicial cambiado."""
    el, _ = dis.datos_planos()
    out = []
    puertas = [k for k, e in el.items() if e["type"] in ("AND", "OR", "NAND", "NOR", "XOR")]
    ffs = [k for k, e in el.items() if e["type"] in _CARACT]
    for _ in range(n):
        m = DigitalDesign.from_json(dis.to_json())
        op = rng.randrange(3)
        if op == 0 and puertas:
            g = rng.choice(puertas)
            m.elements[g]["type"] = {"AND": "OR", "OR": "AND", "NAND": "NOR", "NOR": "NAND",
                                     "XOR": "AND"}[m.elements[g]["type"]]
        elif op == 1:
            f = rng.choice(ffs)
            m.elements[f]["inicial"] = 1 - int(m.elements[f].get("inicial", 0))
        else:
            fuentes = [k for k, e in m.elements.items()
                       if e["type"] in ("INPUT", "DFF", "TFF", "JKFF", "SRFF")
                       or e["type"] in ("AND", "OR", "NOT")]
            ws = [w for w in m.wires if m.elements[w[1]]["type"] not in ("OUTPUT",)
                  and w[0] != "CLK" and not (m.elements[w[1]]["type"] in _CARACT
                                             and w[2] == _PINES[m.elements[w[1]]["type"]])]
            if not ws:
                continue
            w = rng.choice(ws)
            nuevo = rng.choice([x for x in fuentes if x not in ("CLK", w[1])])
            m.wires = [(nuevo, w[1], w[2]) if x == tuple(w) else tuple(x) for x in m.wires]
        out.append(m)
    return out


@pytest.mark.parametrize("plantilla", list(Q.PLANTILLAS))
def test_mutantes_frente_al_oraculo(plantilla):
    rng = random.Random(3)
    vistos = {"incorrecto": 0, "correcto": 0, "ilegible": 0}
    for s in range(5):
        for nivel in (1, 2):
            c = Q.generar(plantilla, s, nivel)
            ej = Q.cargar(c)
            dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
            for m in _mutantes(dis, rng):
                r = Q.corregir(ej, m)
                vistos[r.veredicto] = vistos.get(r.veredicto, 0) + 1
                if r.veredicto == "ilegible":
                    continue                      # p. ej. un bucle combinacional creado
                o = _oraculo(c, m)
                if r.veredicto == "incorrecto":
                    assert o is not None, (s, nivel)       # el oráculo ve la diferencia…
                    seq, _esp, _dado = o
                    assert len(seq) == len(r.secuencia)    # …con la misma longitud mínima
                    k = len(seq)
                    # el contraejemplo del corrector distingue también para el oráculo
                    _t, ent, sal, *_ = _lee_fsm(c["fsm"])
                    cs = [int(x, 2) if ent else 0 for x in r.secuencia]
                    a, tipo = _sim_fsm(c["fsm"], cs)
                    b = _sim_circuito(m, ent, sal, cs, tipo == "moore")
                    if len(r.esperado) == k and len(a) == k + 1:
                        a, b = a[:k], b[:k]     # tipos distintos: se comparan como Mealy
                    assert a != b and list(r.esperado) == a and list(r.dado) == b, k
                else:
                    assert r.veredicto in ("correcto", "incumple")
                    assert o is None                       # hasta L pasos, ninguna diferencia
    assert vistos["incorrecto"] >= 10


def test_restricciones_y_veredictos():
    c = Q.generar("contador", 1, 1)
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    estricto = {**c, "restricciones": {"biestables": ["JKFF"], "max_biestables": 1,
                                       "max_puertas": 1, "tipos": ["NAND"]}}
    r = Q.corregir(Q.cargar(estricto), dis)
    assert r.veredicto == "incumple" and len(r.incumplimientos) == 4
    assert r.pistas and r.funcion_correcta is True
    # sin CLK: ilegible, nunca correcto
    sin = DigitalDesign.from_json(dis.to_json())
    sin.rename("CLK", "RELOJ")
    assert Q.corregir(Q.cargar(c), sin).veredicto == "ilegible"
    # un diseño combinacional (sin biestables): ilegible
    comb = DigitalDesign("c")
    a = comb.add_input()
    comb.connect(a, comb.add_output(), 0)
    assert Q.corregir(Q.cargar(c), comb).veredicto == "ilegible"
    assert Q.corregir(Q.cargar(c), "{roto").veredicto == "ilegible"


def test_inicial_distinto_se_ve_sin_entradas():
    c = Q.generar("contador", 2, 1)
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    ffs = [k for k, e in dis.elements.items() if e["type"] == "DFF"]
    dis.elements[ffs[0]]["inicial"] = 1
    r = Q.corregir(Q.cargar(c), dis)
    assert r.veredicto == "incorrecto" and r.secuencia == ()
    assert "estado inicial" in r.mensaje


@pytest.mark.parametrize("malo", [
    {"esquema": "x"}, {"esquema": Q.ESQUEMA, "id": "a", "fsm": 3},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "tipo: moore"},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "tipo: moore\nentradas: B A\nsalidas: Y\n"
     "inicial: S\nS | S S S S | 0\n"},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "tipo: moore\nentradas: CLK\nsalidas: Y\n"
     "inicial: S\nS | S S | 0\n"},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "tipo: moore\nentradas: -\nsalidas: Y\n"
     "inicial: S\nS | S | 0\n", "restricciones": {"max_biestables": 0}},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "tipo: moore\nentradas: -\nsalidas: Y\n"
     "inicial: S\nS | S | 0\n", "restricciones": {"biestables": ["LATCH"]}},
    {"esquema": Q.ESQUEMA, "id": "a", "fsm": "x", "otra": 1},
])
def test_carga_falla_cerrado(malo):
    with pytest.raises(ValidationError):
        Q.cargar(malo)


def test_generador_reproducible_y_cerrado():
    a = json.dumps(Q.generar("detector", 9, 3), sort_keys=True)
    assert a == json.dumps(Q.generar("detector", 9, 3), sort_keys=True)
    assert len({json.dumps(Q.generar("detector", s, 2)["fsm"]) for s in range(30)}) >= 6
    assert len({Q.generar("contador", s, 3)["fsm"] for s in range(30)}) >= 6
    for malo in (("nada", 1, 1), ("contador", 1, 4), ("contador", True, 1), ("contador", 1.5, 1)):
        with pytest.raises(ValidationError):
            Q.generar(*malo)


def test_servicio_y_maestria():
    svc = DigitalExercisesService()
    assert {"contador", "detector"} <= {k for k, _ in svc.plantillas()}
    c = svc.genera("detector", 4, 2)
    d = svc.solucion_como_diseno(c)
    assert svc.corrige(c, d)["veredicto"] == "correcto"
    assert svc.corrige(c, d.to_json())["veredicto"] == "correcto"
    with pytest.raises(ValidationError):
        svc.corrige(c, "A + B" if False else 42)
    ev = svc.evidencia(c, d, student_id="a", session_id="s", assessment_id="q")
    it = ev.items[0]
    assert it.is_correct is True and it.concepts == (CO.concepto_de("detector"),)
    assert it.qtype == "digital-circuito" and it.topic_ref == CO.tema_de("detector")
    roto = DigitalDesign.from_json(d.to_json())
    ffs = [k for k, e in roto.elements.items() if e["type"] == "DFF"]
    roto.elements[ffs[0]]["inicial"] = 1
    assert svc.evidencia(c, roto, student_id="a", session_id="s",
                         assessment_id="q").items[0].is_correct is False


def test_fsm_sin_salidas_no_se_carga():
    sin = {"esquema": Q.ESQUEMA, "id": "a",
           "fsm": "tipo: moore\nentradas: -\nsalidas: -\ninicial: S\nS | S | -\n"}
    with pytest.raises(ValidationError):
        Q.cargar(sin)


def test_generador_no_entrega_si_el_corrector_rechaza(monkeypatch):
    """Autocomprobación del generador (falla cerrado): si el corrector no da «correcto»
    con la solución, el ejercicio no sale."""
    real = Q.corregir

    def rechaza(ej, d):
        r = real(ej, d)
        return Q.CorreccionSeq("incorrecto", (), (), (), (), r.biestables, r.puertas, (),
                               "forzado", r.digest, r.ejercicio)
    monkeypatch.setattr(Q, "corregir", rechaza)
    with pytest.raises(ValidationError, match="no pasa el corrector"):
        Q.generar("contador", 1, 1)


def _secuencia_de(c) -> list[int]:
    texto = dict(c.contraejemplo[0])["secuencia"]
    return [] if texto == "(arranque)" else [0 if t == "·" else int(t, 2) for t in texto.split()]


@pytest.mark.parametrize("plantilla", list(Q.PLANTILLAS))
def test_comparar_disenos_secuenciales_frente_al_oraculo(plantilla):
    """``compara_disenos`` con dos esquemas secuenciales (DL-12 §15.1) contra el oráculo de
    este fichero (ecuaciones características, otro código): «equivalentes» ⇒ el oráculo no
    distingue ninguna secuencia de hasta L pasos; «distintos» ⇒ la secuencia dada distingue
    según el oráculo y ninguna más corta lo hace. Acotado a L: no es una prueba general."""
    from academic_core.application.digital_proyectos import compara_disenos
    rng = random.Random(11)
    vistos = {"equivalentes": 0, "distintos": 0, "sin_verificar": 0}
    for s in range(4):
        for nivel in (1, 2):
            c = Q.generar(plantilla, s, nivel)
            _t, ent, sal, *_ = _lee_fsm(c["fsm"])
            dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
            ncomb = 1 << len(ent)
            for m in [DigitalDesign.from_json(dis.to_json())] + _mutantes(dis, rng):
                r = compara_disenos(dis, m)
                vistos[r.funcional] += 1
                if r.funcional == "equivalentes":
                    for k in range(L + 1):
                        for seq in itertools.product(range(ncomb), repeat=k):
                            assert _sim_circuito(dis, ent, sal, seq, False) == \
                                _sim_circuito(m, ent, sal, seq, False), (plantilla, seq)
                elif r.funcional == "distintos":
                    seq = _secuencia_de(r)
                    assert _sim_circuito(dis, ent, sal, seq, True) != \
                        _sim_circuito(m, ent, sal, seq, True), (plantilla, seq)
                    for k in range(len(seq)):
                        for corta in itertools.product(range(ncomb), repeat=k):
                            assert _sim_circuito(dis, ent, sal, corta, False) == \
                                _sim_circuito(m, ent, sal, corta, False), (plantilla, corta)
    assert vistos["equivalentes"] >= 8 and vistos["distintos"] >= 5, vistos


def test_comparar_secuencial_sin_verificar_cuando_no_se_decide():
    from academic_core.application.digital_proyectos import compara_disenos
    c = Q.generar("detector", 1, 2)
    dis = DigitalDesign.from_json(json.dumps(c["solucion"]["diseno"]))
    otro = DigitalDesign.from_json(dis.to_json())
    ff = next(k for k, e in otro.elements.items() if e["type"] == "DFF")
    otro.elements[ff]["inicial"] = "X"
    assert compara_disenos(dis, otro).funcional == "sin_verificar"
    igual = compara_disenos(dis, DigitalDesign.from_json(dis.to_json()))
    assert (igual.funcional, igual.metodo) == ("equivalentes", "FSM desde el estado inicial")
    renombrada = DigitalDesign.from_json(dis.to_json())
    o = next(k for k, e in renombrada.elements.items() if e["type"] == "OUTPUT")
    renombrada.rename(o, "out_Z")
    r = compara_disenos(dis, renombrada)
    assert r.funcional == "sin_verificar" and "salidas" in r.motivo
