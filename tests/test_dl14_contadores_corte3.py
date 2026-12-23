# SPDX-License-Identifier: MIT
"""DL-14 corte 3: pruebas de lo nuevo de ``seq.contadores`` con oráculos independientes.

- **Autoarranque exacto** contra fuerza bruta: se prueban todas las asignaciones de
  siguientes a los códigos no usados; para cada una, mínimo de cada función, y se toma el
  menor coste entre las que arrancan solas (autoarranque comprobado con un recorrido
  propio). El motor tiene que dar ese coste (no una realización concreta: puede haber
  empates).
- **Alternativas entre coberturas mínimas** contra una caracterización independiente: una
  función completa g es realizable por una cobertura mínima de la especificación si y solo
  si su mínimo coincide con el de la especificación. Se enumeran todas las g (todas las
  formas de fijar las indiferencias) y de ahí salen los siguientes posibles de cada código
  no usado.
- **Entradas** (sentido, habilitación, acciones), **tipos mezclados** y **salidas de
  Moore**: simulación propia con las características escritas aquí.
- **Temporización**: periodo y hold calculados a mano para circuitos pequeños.
- **Borrado asíncrono**: secuencias conocidas (mod-6 y década con borrado por decodificación).
- Errores (fail closed).

Quine-McCluskey sí es del motor (está certificado y validado en DL-3); lo independiente es
la búsqueda, el autoarranque y la simulación.
"""

from __future__ import annotations

import itertools
import random
from decimal import Decimal

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.seq.contadores import (
    MAX_FILAS_EXACTO,
    alternativas_minimas,
    con_asincrona,
    disenar_contador,
    especificacion,
    fsm_secuencia,
    temporizacion_contador,
)
from academic_core.errors import ValidationError

# -- oráculos propios ------------------------------------------------------------------------

PINES = {"D": ("D",), "T": ("T",), "JK": ("J", "K"), "SR": ("S", "R")}


def _car(tipo, q, p):
    if tipo == "D":
        return p["D"]
    if tipo == "T":
        return q ^ p["T"]
    if tipo == "JK":
        return (p["J"] & (1 - q)) | ((1 - p["K"]) & q)
    if p["S"] and p["R"]:
        return None
    return p["S"] | ((1 - p["R"]) & q)


#: excitación escrita aquí: (q, q+) → valores de los pines (None = indiferente)
EXC = {
    "D": {(0, 0): {"D": 0}, (0, 1): {"D": 1}, (1, 0): {"D": 0}, (1, 1): {"D": 1}},
    "T": {(0, 0): {"T": 0}, (0, 1): {"T": 1}, (1, 0): {"T": 1}, (1, 1): {"T": 0}},
    "JK": {(0, 0): {"J": 0, "K": None}, (0, 1): {"J": 1, "K": None},
           (1, 0): {"J": None, "K": 1}, (1, 1): {"J": None, "K": 0}},
}


def _nombre(pin, b):
    return f"{pin}{b[1:]}" if b.startswith("Q") else f"{pin}_{b}"


def _simular(d, codigo, entradas=None):
    s = d.sintesis
    env = {b: int(codigo[i]) for i, b in enumerate(s.bits)}
    env.update(entradas or {})
    out = ""
    for k, b in enumerate(s.bits):
        t = s.biestable[k]
        p = {pin: evaluate(d.ecuaciones[_nombre(pin, b)], env) for pin in PINES[t]}
        q = _car(t, env[b], p)
        if q is None:
            return None
        out += str(q)
    return out


def _arranca(sig, usados):
    """Sin entradas: desde cada código se llega a uno usado (recorrido propio)."""
    for x in sig:
        c, pasos = x, 0
        while c not in usados:
            c = sig[c]
            pasos += 1
            if c is None or pasos > len(sig):
                return False
    return True


def _coste_spec(n, unos, indif, nombres):
    r = quine_mccluskey(n, sorted(unos), sorted(set(indif) - set(unos)), nombres=nombres)
    assert r.certificado
    return r.minima.coste.clave("literales")


def _filas_funcion(tipo, k, bi, tabla):
    """Unos e indiferencias de cada pin del bit bi para la tabla completa o parcial
    (código entero → siguiente entero o None)."""
    unos = {p: set() for p in PINES[tipo]}
    indif = {p: set() for p in PINES[tipo]}
    for x in range(1 << k):
        n = tabla.get(x)
        for p in PINES[tipo]:
            if n is None:
                indif[p].add(x)
                continue
            v = EXC[tipo][((x >> (k - 1 - bi)) & 1, (n >> (k - 1 - bi)) & 1)][p]
            if v is None:
                indif[p].add(x)
            elif v:
                unos[p].add(x)
    return unos, indif


def _secuencia_aleatoria(rng, k, largo):
    return [format(x, f"0{k}b") for x in rng.sample(range(1 << k), largo)]


# -- autoarranque exacto ---------------------------------------------------------------------

def _minimo_fuerza_bruta(sec, tipo, nombres):
    k = len(sec[0])
    usados = [int(c, 2) for c in sec]
    base = {usados[i]: usados[(i + 1) % len(usados)] for i in range(len(usados))}
    libres = [x for x in range(1 << k) if x not in base]
    mejor = None
    for asig in itertools.product(range(1 << k), repeat=len(libres)):
        tabla = {**base, **dict(zip(libres, asig, strict=True))}
        sig = {format(x, f"0{k}b"): format(n, f"0{k}b") for x, n in tabla.items()}
        if not _arranca(sig, set(sec)):
            continue
        c = [0, 0]
        for bi in range(k):
            unos, indif = _filas_funcion(tipo, k, bi, tabla)
            for p in PINES[tipo]:
                cc = _coste_spec(k, unos[p], indif[p], nombres)
                c = [c[0] + cc[0], c[1] + cc[1]]
        if mejor is None or tuple(c) < mejor:
            mejor = tuple(c)
    return mejor


@pytest.mark.parametrize("semilla", range(10))
@pytest.mark.parametrize("tipo", ["D", "T", "JK"])
def test_exacto_igual_a_fuerza_bruta(semilla, tipo):
    rng = random.Random(1000 * semilla + len(tipo))
    sec = _secuencia_aleatoria(rng, 3, rng.choice([5, 6]))
    d = disenar_contador(sec, tipo, tuple("ABC"), no_usados="autoarranque_exacto")
    assert d.cumple and d.autoarranque
    # independiente: la simulación propia recorre la secuencia y arranca sola
    sig = {format(x, "03b"): _simular(d, format(x, "03b")) for x in range(8)}
    assert all(sig[sec[i]] == sec[(i + 1) % len(sec)] for i in range(len(sec)))
    assert _arranca(sig, set(sec))
    assert d.coste == _minimo_fuerza_bruta(sec, tipo, tuple("ABC"))


def test_exacto_johnson_3_bits_fuerza_bruta():
    sec = ["000", "001", "011", "111", "110", "100"]
    d = disenar_contador(sec, "D", tuple("ABC"), no_usados="autoarranque_exacto")
    assert d.coste == _minimo_fuerza_bruta(sec, "D", tuple("ABC")) == (5, 4)


@pytest.mark.parametrize("semilla", range(12))
def test_exacto_no_peor_que_voraz(semilla):
    rng = random.Random(semilla)
    k = rng.choice([3, 4])
    largo = rng.randint(max(2, (1 << k) - 4), (1 << k) - 1) if k == 4 else rng.randint(3, 7)
    sec = _secuencia_aleatoria(rng, k, largo)
    tipo = rng.choice(["D", "T", "JK"])
    nb = tuple("ABCD"[:k])
    voraz = disenar_contador(sec, tipo, nb, no_usados="autoarranque")
    exacto = disenar_contador(sec, tipo, nb, no_usados="autoarranque_exacto")
    assert voraz.autoarranque and exacto.autoarranque
    assert exacto.coste <= voraz.coste


def test_exacto_sin_tope_de_5_bits_pero_con_tope_de_filas():
    # 6 bits con 62 códigos usados: 2 filas libres, cabe
    sec = [format(x, "06b") for x in range(62)]
    d = disenar_contador(sec, "D", no_usados="autoarranque_exacto")
    assert d.cumple and d.autoarranque
    # demasiadas filas no usadas: falla cerrado
    with pytest.raises(ValidationError):
        disenar_contador([format(x, "04b") for x in range(16 - MAX_FILAS_EXACTO - 1)], "D",
                         no_usados="autoarranque_exacto")


# -- alternativas entre coberturas mínimas ---------------------------------------------------

def _funciones_minimas(k, unos, indif, nombres):
    """Todas las funciones completas realizables con una cobertura mínima."""
    objetivo = _coste_spec(k, unos, indif, nombres)
    libres = sorted(set(indif) - set(unos))
    out = []
    for r in range(len(libres) + 1):
        for extra in itertools.combinations(libres, r):
            g = set(unos) | set(extra)
            if _coste_spec(k, g, (), nombres) == objetivo:
                out.append(frozenset(g))
    return out


@pytest.mark.parametrize("semilla", range(15))
def test_alternativas_contra_caracterizacion(semilla):
    rng = random.Random(77 + semilla)
    sec = _secuencia_aleatoria(rng, 3, rng.choice([4, 5, 6]))
    nb = tuple("ABC")
    d = disenar_contador(sec, "D", nb)
    a = alternativas_minimas(d)
    assert a.completas
    usados = [int(c, 2) for c in sec]
    tabla = {usados[i]: usados[(i + 1) % len(usados)] for i in range(len(usados))}
    por_bit = []
    for bi in range(3):
        unos, indif = _filas_funcion("D", 3, bi, tabla)
        por_bit.append(_funciones_minimas(3, unos["D"], indif["D"], nb))
    assert a.combinaciones == len(por_bit[0]) * len(por_bit[1]) * len(por_bit[2])
    posibles = {}
    hay_si = hay_no = False
    for combo in itertools.product(*por_bit):
        sig = {}
        for x in range(8):
            sig[format(x, "03b")] = "".join("1" if x in g else "0" for g in combo)
        for c, n in sig.items():
            if c not in sec:
                posibles.setdefault(c, set()).add(n)
        if _arranca(sig, set(sec)):
            hay_si = True
        else:
            hay_no = True
    assert {c: set(v) for c, v in a.siguientes.items()} == posibles
    esperado = "a_veces" if hay_si and hay_no else ("siempre" if hay_si else "nunca")
    assert a.autoarranque == esperado
    if hay_si:
        d2 = disenar_contador(sec, "D", nb, preferir_autoarranque=True)
        assert d2.autoarranque and d2.coste == d.coste


def test_alternativas_johnson_nunca():
    a = alternativas_minimas(disenar_contador("000 001 011 111 110 100", "D", tuple("ABC")))
    assert (a.combinaciones, a.autoarranque, a.siguientes) == (1, "nunca", {"010": ("101",), "101": ("010",)})


# -- entradas: sentido, habilitación, acciones ------------------------------------------------

@pytest.mark.parametrize("semilla", range(12))
def test_arriba_abajo_con_habilitacion(semilla):
    rng = random.Random(500 + semilla)
    k = rng.choice([2, 3])
    sec = _secuencia_aleatoria(rng, k, rng.randint(3, 1 << k))
    tipo = rng.choice(["D", "T", "JK", "SR"])
    ad, ac = rng.choice([0, 1]), rng.choice([0, 1])
    nb = tuple("ABC"[:k])
    d = disenar_contador(sec, tipo, nb, sentido="X", habilitacion="E", adelante_con=ad, activa_con=ac)
    assert d.cumple
    for i, c in enumerate(sec):
        for x, e in itertools.product((0, 1), repeat=2):
            if e != ac:
                esperado = c
            else:
                esperado = sec[(i + (1 if x == ad else -1)) % len(sec)]
            assert _simular(d, c, {"X": x, "E": e}) == esperado


def test_acciones_con_carga_sincrona():
    sec = "00 01 11 10"
    acc = {"00": "quieto", "01": "adelante", "10": "atras", "11": "10"}
    d = disenar_contador(sec, "JK", ("A", "B"), entradas=("P", "Q"), acciones=acc)
    assert d.cumple
    s = sec.split()
    for i, c in enumerate(s):
        assert _simular(d, c, {"P": 0, "Q": 0}) == c
        assert _simular(d, c, {"P": 0, "Q": 1}) == s[(i + 1) % 4]
        assert _simular(d, c, {"P": 1, "Q": 0}) == s[(i - 1) % 4]
        assert _simular(d, c, {"P": 1, "Q": 1}) == "10"


def test_combinacion_que_falta_es_indiferente_y_fsm_exige_todas():
    e = especificacion("00 01 10", entradas=("X",), acciones={0: "adelante"})
    assert set(e.siguiente) == {(c, 0) for c in ("00", "01", "10")}
    with pytest.raises(ValidationError):
        fsm_secuencia("00 01 10", entradas=("X",), acciones={0: "adelante"})


def test_autoarranque_exacto_con_entradas():
    d = disenar_contador("00 01 10", "D", ("A", "B"), sentido="X", no_usados="autoarranque_exacto")
    assert d.cumple and d.autoarranque
    for x in (0, 1):
        n = _simular(d, "11", {"X": x})
        assert n is not None


# -- tipos mezclados y salidas --------------------------------------------------------------

@pytest.mark.parametrize("semilla", range(12))
def test_tipos_mezclados(semilla):
    rng = random.Random(900 + semilla)
    k = 3
    sec = _secuencia_aleatoria(rng, k, rng.randint(3, 8))
    tipos = tuple(rng.choice(["D", "T", "JK", "SR"]) for _ in range(k))
    d = disenar_contador(sec, tipos, tuple("ABC"))
    assert d.sintesis.biestable == tipos
    for i, c in enumerate(sec):
        assert _simular(d, c) == sec[(i + 1) % len(sec)]
    for u in d.no_usados:
        assert _simular(d, u.codigo) == u.siguiente


def test_salidas_de_moore():
    sec = ["000", "001", "011", "010", "110", "111", "101", "100"]
    d = disenar_contador(sec, "D", tuple("ABC"), salidas={"z": ["011", "110"], "w": "100"})
    for c in sec:
        env = {b: int(c[i]) for i, b in enumerate("ABC")}
        assert evaluate(d.sintesis.salidas["z"], env) == int(c in ("011", "110"))
        assert evaluate(d.sintesis.salidas["w"], env) == int(c == "100")
    with pytest.raises(ValidationError):
        disenar_contador("000 001 011", "D", tuple("ABC"), salidas={"z": ["111"]})


def test_no_usados_a_un_codigo():
    d = disenar_contador("110 011 001 100", "D", tuple("ABC"), no_usados="011")
    assert all(u.siguiente == "011" for u in d.no_usados)
    assert d.autoarranque


# -- temporización ---------------------------------------------------------------------------

FF = (1, 5, 2, 1)
PUERTAS = {"AND": (1, 3), "OR": (1, 4), "NOT": (1, 2)}


def test_periodo_contador_binario_mod4():
    # D_A = A'B + AB' (dos AND y un OR; A' y B' de Q'), D_B = B' (directo de Q')
    d = disenar_contador("00 01 10 11", "D", ("A", "B"))
    t = temporizacion_contador(d, FF, PUERTAS)
    # camino más largo FF → AND → OR → FF: tpd_FF + tpd_AND + tpd_OR + ts
    assert t.periodo_minimo == Decimal(5 + 3 + 4 + 2)
    assert t.frecuencia_maxima == Decimal(1) / Decimal(14)
    # camino más corto FF_B → FF_B: tcd_FF = 1 ≥ th = 1
    assert t.hold_ok
    assert not temporizacion_contador(d, (1, 5, 2, 2), PUERTAS).hold_ok


def test_periodo_con_negadas_por_not():
    # contador de 1 bit de anillo: D_B = B' por un NOT si no se usa Q'
    d = disenar_contador("0 1", "D", ("B",))
    t1 = temporizacion_contador(d, FF, PUERTAS)
    t2 = temporizacion_contador(d, FF, PUERTAS, negadas_del_biestable=False)
    assert t1.periodo_minimo == Decimal(5 + 2)
    assert t2.periodo_minimo == Decimal(5 + 2 + 2)


def test_temporizacion_falta_retardo():
    d = disenar_contador("00 01 10 11", "D", ("A", "B"))
    with pytest.raises(ValidationError):
        temporizacion_contador(d, FF, {"AND": (1, 3)})


# -- entrada asíncrona -----------------------------------------------------------------------

def _binario(k):
    return {format(x, f"0{k}b"): format((x + 1) % (1 << k), f"0{k}b") for x in range(1 << k)}


def test_borrado_asincrono_mod6():
    r = con_asincrona(_binario(3), "AB", "000", tuple("ABC"), "000")
    assert r.secuencia == ("000", "001", "010", "011", "100", "101")
    assert r.transitorios == ("110",)


def test_borrado_asincrono_decada():
    # década con borrado al decodificar 1010 (A·C): 0…9 y 1010 transitorio
    r = con_asincrona(_binario(4), "AC", "0000", tuple("ABCD"), "0000")
    assert r.secuencia == tuple(format(x, "04b") for x in range(10))
    assert r.transitorios == ("1010",)


def test_borrado_asincrono_condicion_en_la_carga():
    with pytest.raises(ValidationError):
        con_asincrona(_binario(2), "A'", "00", ("A", "B"), "00")


# -- errores ---------------------------------------------------------------------------------

@pytest.mark.parametrize("kw", [
    {"sentido": "X", "entradas": ("Y",), "acciones": {0: "adelante"}},
    {"entradas": ("X",), "acciones": {"11": "adelante"}},
    {"entradas": ("X",), "acciones": {0: "saltar"}},
    {"entradas": ("X",), "acciones": {2: "adelante"}},
    {"sentido": "X", "habilitacion": "X"},
    {"sentido": "A"},
])
def test_errores_de_entradas(kw):
    with pytest.raises(ValidationError):
        disenar_contador("00 01 10", "D", ("A", "B"), **kw)


def test_error_tipos_por_bit():
    with pytest.raises(ValidationError):
        disenar_contador("000 001", ("D", "T"), tuple("ABC"))


def test_retencion_no_cuenta_como_ciclo():
    # habilitación: con E = 0 todo se queda quieto, también el no usado 11; con E = 1 el 11
    # entra (11 → 00). Arranca solo: la combinación de retención no se usa para decidirlo.
    assert especificacion("00 01 10", habilitacion="E").retencion == frozenset({0})
    from academic_core.domain.digital.seq.contadores import analizar_contador
    a = analizar_contador("00 01 10", "D", {"D_A": "E'A + EA'B", "D_B": "E'B + EA'B'"},
                          ("A", "B"), habilitacion="E")
    assert a.cumple and a.autoarranque


def test_salidas_usan_los_no_usados_como_indiferencias():
    # z = 1 solo en 011; con los 5 no usados indiferentes el mínimo es z = B
    d = disenar_contador("000 001 011", "D", tuple("ABC"), salidas={"z": ["011"]})
    z = d.sintesis.salidas["z"]
    assert [evaluate(z, {"A": x >> 2 & 1, "B": x >> 1 & 1, "C": x & 1}) for x in range(8)] == \
           [(x >> 1) & 1 for x in range(8)]
