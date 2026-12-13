# SPDX-License-Identifier: MIT
"""DL-14 corte 1: pruebas del motor de modo fundamental con evidencia independiente.

Oráculos (escritos aquí, sin llamar al código que comprueban):

- carreras: caminos aleatorios con retardos aleatorios (cualquier subconjunto de las
  variables excitadas cambia en cada paso) y una búsqueda en anchura propia de los
  alcanzables; los caminos testigo del motor se reproducen paso a paso;
- reducción: con tablas completamente especificadas, el número de estados de
  ``seq.fsm.minimizar`` (particiones, otro algoritmo); con tablas incompletas pequeñas,
  la cubierta cerrada mínima por fuerza bruta sobre todas las familias de subconjuntos,
  desde la definición (sin la tabla de pares); y una comprobación de que la tabla reducida
  cubre la original (cada estado, cada casilla especificada);
- asignación: además de ``verificar_asignacion``, caminos aleatorios sobre la tabla de
  transición desde cada estado estable;
- ecuaciones: cada función cubre sus unos y ningún cero; sin riesgos, ningún riesgo
  estático según ``boolean.hazards`` (otro código);
- prueba de Unger en tablas pequeñas hechas a mano; errores que fallan cerrado.

Los casos aleatorios usan semillas fijas: son ejemplos, no una prueba general.
"""

from __future__ import annotations

import itertools
import random
from collections import deque

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
from academic_core.domain.digital.seq import fsm as FSM
from academic_core.domain.digital.seq import fundamental as F
from academic_core.errors import ValidationError

GRAY2 = ["00", "01", "11", "10"]


# -- carreras ------------------------------------------------------------------------------

def _funcion_aleatoria(rng, k, ncomb):
    tabla = {(v, c): rng.randrange(1 << k) for v in range(1 << k) for c in range(ncomb)}
    return lambda v, c: tabla[(v, c)]


def _subconjuntos(mask):
    s = mask
    while s:
        yield s
        s = (s - 1) & mask


def _alcanzables(f, v, c):
    vistos, cola = {v}, deque([v])
    while cola:
        u = cola.popleft()
        for s in _subconjuntos(f(u, c) ^ u):
            w = u ^ s
            if w not in vistos:
                vistos.add(w)
                cola.append(w)
    return vistos


@pytest.mark.parametrize("semilla", range(40))
def test_destinos_contra_caminos_aleatorios_y_alcanzables(semilla):
    rng = random.Random(semilla)
    k = rng.choice([1, 2, 3])
    f = _funcion_aleatoria(rng, k, 2)
    for v in range(1 << k):
        d = F.destinos(f, v, 1)
        alc = _alcanzables(f, v, 1)
        # los estables alcanzables son exactamente los destinos estables
        assert set(d.estables) == {u for u in alc if f(u, 1) == u}
        finales = [(e,) for e in d.estables] + list(d.ciclos)
        # finales = componentes fuertemente conexas sin salida (calculadas aquí aparte)
        terminales = {u for u in alc
                      if all(u in _alcanzables(f, w, 1) for w in _alcanzables(f, u, 1))}
        assert terminales == {u for fin in finales for u in fin}
        # cada camino aleatorio solo puede acabar en un final o de camino hacia uno
        for _ in range(30):
            u = v
            for _ in range(60):
                exc = f(u, 1) ^ u
                if not exc:
                    break
                u ^= rng.choice(list(_subconjuntos(exc)))
            assert u in alc
            if f(u, 1) == u:
                assert u in d.estables
            else:
                assert _alcanzables(f, u, 1) & terminales
        # los caminos testigo son pasos válidos y acaban en su final
        assert len(d.caminos) == len(finales)
        for cam in d.caminos:
            assert cam[0] == v
            for a, b in itertools.pairwise(cam):
                s = a ^ b
                assert s and (s & ~(f(a, 1) ^ a)) == 0
            assert any(cam[-1] in fin for fin in finales)
        # tipo coherente con los finales
        if len(finales) > 1:
            assert d.tipo == "critica"
        elif d.ciclos:
            assert d.tipo == "oscila"


def test_destinos_tipos_basicos():
    # una variable excitada y estable al cambiar: directa
    assert F.destinos(lambda v, c: 1, 0, 0).tipo == "directa"
    assert F.destinos(lambda v, c: v, 2, 0).tipo == "estable"
    # 00 → 11 con 01 y 10 estables: crítica
    t = {0: 3, 1: 1, 2: 2, 3: 3}
    d = F.destinos(lambda v, c: t[v], 0, 0)
    assert d.tipo == "critica" and set(d.estables) == {1, 2, 3}
    # 00 → 11 con 01 y 10 que siguen a 11: no crítica
    t = {0: 3, 1: 3, 2: 3, 3: 3}
    assert F.destinos(lambda v, c: t[v], 0, 0).tipo == "no_critica"
    # oscilación de una variable
    d = F.destinos(lambda v, c: 1 - v, 0, 0)
    assert d.tipo == "oscila" and not d.estables


# -- tablas aleatorias ---------------------------------------------------------------------

def _tabla_aleatoria(rng, n, nent, dash=0.25, salidas=True):
    cols = [format(c, f"0{nent}b") for c in range(1 << nent)]
    est = [chr(ord("a") + i) for i in range(n)]
    filas = {}
    for e in est:
        fila = []
        for _ in cols:
            if rng.random() < dash:
                fila.append("-,-" if salidas else "-")
            else:
                s = rng.choice(est)
                fila.append(f"{s},{rng.choice('01-')}" if salidas else s)
        filas[e] = fila
    return F.tabla_flujo([f"x{i + 1}" for i in range(nent)], filas, cols, ["z"] if salidas else [])


def _flujo_normal(rng, n, nent):
    """Tabla de flujo «normal»: cada casilla inestable va a un estado estable en esa columna."""
    cols = list(range(1 << nent))
    est = [chr(ord("A") + i) for i in range(n)]
    while True:
        estable = {(e, c): rng.random() < 0.4 for e in est for c in cols}
        if all(any(estable[(e, c)] for c in cols) for e in est) and \
                all(any(estable[(e, c)] for e in est) for c in cols):
            break
    filas = {}
    for e in est:
        fila = []
        for c in cols:
            if estable[(e, c)]:
                fila.append(e)
            elif rng.random() < 0.3:
                fila.append("-")
            else:
                fila.append(rng.choice([s for s in est if estable[(s, c)]]))
        filas[e] = fila
    return F.tabla_flujo([f"x{i + 1}" for i in range(nent)], filas,
                         [format(c, f"0{nent}b") for c in cols])


def _clase_valida(t, cl):
    for c in t.columnas:
        bits = {}
        for e in cl:
            for i, ch in enumerate(t.salida[(e, c)]):
                if ch != "-" and bits.setdefault(i, ch) != ch:
                    return False
    return True


def _minimo_bruto(t):
    """Cubierta cerrada mínima desde la definición: familias de subconjuntos válidos."""
    es = t.estados
    validos = [frozenset(s) for r in range(1, len(es) + 1) for s in itertools.combinations(es, r)
               if _clase_valida(t, s)]
    for k in range(1, len(es) + 1):
        for fam in itertools.combinations(validos, k):
            if set().union(*fam) != set(es):
                continue
            ok = True
            for cl in fam:
                for c in t.columnas:
                    nxt = {s for e in cl if (s := t.siguiente[(e, c)]) is not None}
                    if nxt and not any(nxt <= o for o in fam):
                        ok = False
                        break
                if not ok:
                    break
            if ok:
                return k
    raise AssertionError("sin cubierta")


def _cubre(t, r):
    """La tabla reducida reproduce cada casilla especificada de la original."""
    clases = dict(zip(r.tabla.estados, r.clases, strict=True))
    for nom, cl in clases.items():
        for e in cl:
            for c in t.columnas:
                s = t.siguiente[(e, c)]
                if s is not None:
                    rs = r.tabla.siguiente[(nom, c)]
                    assert rs is not None and s in clases[rs], (e, c, nom, rs)
                for a, b in zip(t.salida[(e, c)], r.tabla.salida[(nom, c)], strict=True):
                    assert a == "-" or a == b, (e, c)


@pytest.mark.parametrize("semilla", range(60))
def test_reduccion_minima_contra_fuerza_bruta(semilla):
    rng = random.Random(1000 + semilla)
    t = _tabla_aleatoria(rng, rng.choice([3, 4, 5]), rng.choice([1, 2]))
    r = F.reducir(t)
    assert r.certificada
    assert len(r.tabla.estados) == _minimo_bruto(t)
    _cubre(t, r)
    for cub in r.cubiertas:
        assert len(cub) == len(r.tabla.estados)


@pytest.mark.parametrize("semilla", range(40))
def test_reduccion_completa_contra_fsm_minimizar(semilla):
    rng = random.Random(2000 + semilla)
    n, nent = rng.choice([3, 4, 5, 6]), rng.choice([1, 2])
    t = _tabla_aleatoria(rng, n, nent, dash=0.0)
    # sin indiferencias en las salidas tampoco
    t = F.tabla_flujo(t.entradas, {e: [f"{t.siguiente[(e, c)]},{rng.choice('01')}" for c in t.columnas]
                                   for e in t.estados}, [format(c, f"0{nent}b") for c in t.columnas], ["z"])
    m = FSM.desde_tabla("mealy", list(t.entradas), ["z"], list(t.estados), t.estados[0],
                        {e: [t.siguiente[(e, c)] for c in t.columnas] for e in t.estados},
                        {e: [t.salida[(e, c)] for c in t.columnas] for e in t.estados})
    mn = FSM.minimizar(m)
    r = F.reducir(t)
    assert len(r.tabla.estados) == len(mn.clases)
    # las clases estrictas (también estables en las mismas columnas) refinan las de la FSM
    for c in F.equivalencias(t)[-1]:
        assert any(set(c) <= set(m) for m in mn.clases)
    _cubre(t, r)


# -- asignación ----------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(30))
def test_asignacion_sin_carreras_por_caminos_aleatorios(semilla):
    rng = random.Random(3000 + semilla)
    t = _flujo_normal(rng, rng.choice([2, 3, 4]), rng.choice([1, 2]))
    a = F.asignar(t)
    if a is None:
        pytest.skip("sin asignación en el modelo (caso no generado como válido)")
    assert F.verificar_asignacion(a) == ()
    assert len(set(a.codigos.values())) == len(t.estados)

    def sig(v, c):
        s = a.transicion[(v, c)]
        return v if s is None else s

    for e in t.estados:
        for c in t.columnas:
            if not t.estable(e, c):
                continue
            for c2 in t.columnas:
                if c2 == c or t.siguiente[(e, c2)] is None:
                    continue
                fin = a.codigos[t.asentar(e, c2)]
                for _ in range(20):
                    u = a.codigos[e]
                    for _ in range(40):
                        exc = sig(u, c2) ^ u
                        if not exc:
                            break
                        u ^= rng.choice(list(_subconjuntos(exc)))
                    assert u == fin and sig(u, c2) == u


def test_verificar_asignacion_detecta_una_carrera_critica():
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["A", "B"]}, ["0", "1"])
    a = F.asignacion_dada(t, {"A": "00", "B": "11"})
    # de 00 a 11 en un paso no es una ruta de una variable: el motor la rechaza o la arregla
    if a is not None:
        assert F.verificar_asignacion(a) == ()
    # una tabla de transición dada con una carrera crítica sí da fallos
    mala = F.excitacion_de_tabla(["x"], ["y1", "y2"], {"00": ["00", "11"], "01": ["00", "01"],
                                                     "10": ["00", "10"], "11": ["00", "11"]}, ["0", "1"])
    an = F.analizar_tabla(mala)
    assert any(tr.destinos.critica for tr in an.transiciones)


# -- ecuaciones ----------------------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(20))
def test_ecuaciones_cubren_y_sin_riesgos(semilla):
    rng = random.Random(4000 + semilla)
    t = _flujo_normal(rng, rng.choice([2, 3, 4]), rng.choice([1, 2]))
    a = F.asignar(t)
    if a is None:
        pytest.skip("sin asignación")
    for sr in (False, True):
        eq = F.ecuaciones(a, sin_riesgos=sr)
        n = len(eq.nombres)
        for fn in (*eq.excitacion, *eq.salidas):
            unos, indif = set(fn.unos), set(fn.indiferentes)
            for idx in range(1 << n):
                env = dict(zip(eq.nombres, (int(b) for b in format(idx, f"0{n}b")), strict=True))
                val = evaluate(fn.expr, env)
                if idx in unos:
                    assert val == 1, (fn.nombre, idx)
                elif idx not in indif:
                    assert val == 0, (fn.nombre, idx)
            if sr and fn.unos:
                inf = riesgos_estaticos(fn.expr, list(eq.nombres))
                # riesgos de 1 entre unos adyacentes (los de una indiferencia no cuentan)
                malos = [r for r in inf.riesgos if all(cel in unos for cel in r.celdas)]
                assert not malos, (fn.nombre, malos)


def test_ecuaciones_sr_sin_conflictos():
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["C", "B"], "C": ["C", "D"], "D": ["A", "D"]},
                      ["0", "1"], ["z"], moore={"A": "0", "B": "1", "C": "1", "D": "0"})
    a = F.asignar(t)
    for latch in F.excitacion_sr(a):
        assert latch.conflictos == ()


# -- Unger -----------------------------------------------------------------------------------

def test_unger_detecta_riesgo_esencial():
    # contador de paridad (A → B → C → D): un cambio de x lleva a B, tres a D
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["C", "B"], "C": ["C", "D"], "D": ["A", "D"]}, ["0", "1"])
    r = {(x.estado, x.comb): (x.una, x.tres) for x in F.riesgos_esenciales(t)}
    assert r[("A", 0)] == ("B", "D")
    assert len(r) == 4


def test_unger_sin_riesgo_esencial():
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["A", "B"]}, ["0", "1"])
    assert F.riesgos_esenciales(t) == ()


# -- errores (fallan cerrado) --------------------------------------------------------------

@pytest.mark.parametrize("llamada", [
    lambda: F.tabla_flujo(["x"], {"A": ["A"]}, ["0", "1"]),                     # fila corta
    lambda: F.tabla_flujo(["x"], {"A": ["A", "Z"]}, ["0", "1"]),                # destino raro
    lambda: F.tabla_flujo(["x"], {"1A": ["A", "A"]}, ["0", "1"]),               # nombre
    lambda: F.tabla_flujo(["x"], {"A": ["A", "A"]}, ["0", "0"]),                # columnas
    lambda: F.tabla_flujo(["x", "x"], {"A": ["A"] * 4}, GRAY2),                 # repetidos
    lambda: F.tabla_flujo(["x"], {"A": ["A,2", "A,0"]}, ["0", "1"], ["z"]),     # bits de salida
    lambda: F.excitacion(["x"], ["y"], {}),                                     # falta ecuación
    lambda: F.excitacion(["x"], ["y"], {"y": "x", "w": "x"}),                   # sobra
    lambda: F.excitacion(["x"], ["y"], {"y": "x + q"}),                         # nombres raros
    lambda: F.excitacion(["x"], [], {}),                                        # sin variables
    lambda: F.desde_latches(["x"], {"y": ("x", "x'")}, "XOR"),                  # latch
    lambda: F.asignar(F.tabla_flujo(["x"], {"A": ["A", "A"]}, ["0", "1"]), bits=9),
    lambda: F.asignacion_dada(F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["A", "B"]}, ["0", "1"]),
                              {"A": "0", "B": "0"}),
])
def test_entradas_invalidas_fallan_cerrado(llamada):
    with pytest.raises(ValidationError, match="INVALID_ASYNC"):
        llamada()


def test_latch_con_s_y_r_a_la_vez_se_avisa():
    _, malas = F.desde_latches(["S", "R"], {"y": ("S", "R")}, "NOR")
    assert malas and all(p.variable == "y" for p in malas)


# -- asignación: rutas, búsqueda y verificación (añadidas tras las mutaciones) -----------

def test_ruta_por_la_casilla_sin_especificar_de_otra_fila():
    """Sin códigos libres: A → C pasa por B (su casilla con x = 1 es «-») y C → A por D."""
    t = F.tabla_flujo(["x"], {"A": ["A", "C"], "B": ["B", "-"], "C": ["A", "C"], "D": ["-", "D"]}, ["0", "1"])
    a = F.asignacion_dada(t, {"A": "00", "B": "01", "C": "11", "D": "10"})
    assert a is not None and a.ciclos == 2
    assert a.transicion[(0b00, 1)] in (0b01, 0b10) and a.transicion[(0b11, 0)] in (0b01, 0b10)
    assert F.verificar_asignacion(a) == ()


def test_verificar_asignacion_encuentra_un_doble_cambio():
    """Una tabla de transición hecha a mano con 00 → 11 de golpe (01 y 10 sin especificar,
    que cuentan como estables): carrera crítica que la verificación tiene que señalar."""
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["A", "B"]}, ["0", "1"])
    trans = {(v, c): None for v in range(4) for c in range(2)}
    trans.update({(0, 0): 0, (0, 1): 3, (3, 1): 3, (3, 0): 0})
    a = F.Asignacion(t, 2, {"A": 0, "B": 3}, trans, {k: "" for k in trans}, 0, True)
    fallos = F.verificar_asignacion(a)
    assert {(f.estado, f.nueva) for f in fallos} == {("A", 1), ("B", 0)}
    assert all(f.destinos.critica for f in fallos)


@pytest.mark.parametrize("semilla", range(25))
def test_asignar_da_el_minimo_de_ciclos(semilla):
    """Contra todas las asignaciones con los mismos bits (``asignacion_dada`` de cada una)."""
    rng = random.Random(5000 + semilla)
    t = _flujo_normal(rng, rng.choice([3, 4]), rng.choice([1, 2]))
    a = F.asignar(t)
    if a is None:
        pytest.skip("sin asignación")
    k = a.bits
    costes = []
    for cods in itertools.permutations(range(1 << k), len(t.estados)):
        b = F.asignacion_dada(t, {e: format(v, f"0{k}b") for e, v in zip(t.estados, cods, strict=True)})
        if b is not None:
            costes.append(b.ciclos)
    assert a.ciclos == min(costes)


# -- verificación con retardos de puertas (digital2.carreras, otro modelo y otro código) ---

def _latch_d_reducido():
    t = F.tabla_flujo(["D", "G"], {"a": ["c,-", "a,0", "b,-", "-,-"], "b": ["-,-", "a,-", "b,1", "e,-"],
                                  "c": ["c,0", "a,-", "-,-", "d,-"], "d": ["c,-", "-,-", "b,-", "d,0"],
                                  "e": ["f,-", "-,-", "b,-", "e,1"], "f": ["f,1", "a,-", "-,-", "e,-"]},
                      GRAY2, ["Q"])
    return F.asignar(F.reducir(t).tabla)


def test_latch_d_sin_termino_de_consenso_falla_con_retardos():
    """Hecho de libro: Y = DG + G'y tiene un riesgo estático al bajar G con D = 1 (y = 1) y el
    latch puede perder el 1; con el término Dy no."""
    a = _latch_d_reducido()
    f = F.verificar_con_retardos(a, F.ecuaciones(a, ["y"]))
    assert [(x.comb, x.nueva, x.finales) for x in f] == [(0b11, 0b10, {"y": ("0", "1")})]
    assert F.verificar_con_retardos(a, F.ecuaciones(a, ["y"], sin_riesgos=True)) == ()
    dada = F.ecuaciones_dadas(a, {"y": "DG + G'y + Dy"})
    assert F.verificar_con_retardos(a, dada) == ()


@pytest.mark.parametrize("semilla", range(60))
def test_fallos_con_retardos_solo_donde_unger_avisa_o_no_decide(semilla):
    """Sin estados de paso y con la cubierta sin riesgos, lo que falla con retardos de puertas
    está entre los riesgos esenciales de Unger o sus casos sin decidir (casillas «-»). Es
    una relación observada en estas tablas, no un teorema demostrado aquí."""
    rng = random.Random(9000 + semilla)
    t = _flujo_normal(rng, rng.choice([2, 3, 4]), rng.choice([1, 2]))
    a = F.asignar(t)
    if a is None or a.ciclos:
        pytest.skip("con estados de paso o sin asignación")
    f = F.verificar_con_retardos(a, F.ecuaciones(a, sin_riesgos=True))
    ne = len(t.entradas)

    def otra(c, x):
        return c ^ (1 << (ne - 1 - t.entradas.index(x)))

    avisos = {(r.estado, r.comb, otra(r.comb, r.entrada)) for r in F.riesgos_esenciales(t)}
    avisos |= {(e, c, otra(c, x)) for e, c, x in F.unger_inconclusos(t)}
    assert {(x.estado, x.comb, x.nueva) for x in f if not x.solo_oscila} <= avisos


def test_unger_inconcluso_con_casilla_sin_especificar():
    # B no dice adónde va con x = 0: desde A, x 0 → 1 → 0 no se puede seguir
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["-", "B"]}, ["0", "1"])
    assert F.riesgos_esenciales(t) == ()
    assert ("A", 0, "x") in F.unger_inconclusos(t)
    # el tercer cambio cae en «-»: A → B → C y C no dice adónde va con x = 1
    t = F.tabla_flujo(["x"], {"A": ["A", "B"], "B": ["C", "B"], "C": ["C", "-"]}, ["0", "1"])
    assert ("A", 0, "x") in F.unger_inconclusos(t)
    assert all((r.estado, r.comb) != ("A", 0) for r in F.riesgos_esenciales(t))


def test_oscilacion_sin_otro_final_se_informa_aparte():
    """Una tabla al azar (semilla fija) con estados de paso: una transición solo puede
    oscilar con retardos adversos; se informa con ``solo_oscila``."""
    rng = random.Random(7024)
    t = _flujo_normal(rng, rng.choice([2, 3, 4]), rng.choice([1, 2]))
    a = F.asignar(t)
    f = F.verificar_con_retardos(a, F.ecuaciones(a, sin_riesgos=True))
    osc = [x for x in f if x.solo_oscila]
    assert osc and all(set(x.tipos.values()) == {"oscilación"} for x in osc)


def test_ecuaciones_dadas_fallan_cerrado():
    a = _latch_d_reducido()
    with pytest.raises(ValidationError, match="INVALID_ASYNC"):
        F.ecuaciones_dadas(a, {"y": "DG + q"})
    with pytest.raises(ValidationError, match="INVALID_ASYNC"):
        F.ecuaciones_dadas(a, {"y": "DG", "w": "G"})


def test_realizar_no_admite_excitacion_constante():
    t = F.tabla_flujo(["x"], {"A": ["B", "B"], "B": ["B", "B"]}, ["0", "1"])
    a = F.asignacion_dada(t, {"A": "0", "B": "1"})
    assert F.verificar_con_retardos(a, F.ecuaciones(a)) is None
