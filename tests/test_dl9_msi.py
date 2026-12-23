# SPDX-License-Identifier: MIT
"""DL-9: biblioteca MSI y aritmética hecha de puertas.

Oráculo: especificaciones de comportamiento escritas aquí con aritmética entera de Python,
independientes de las redes de puertas. Cada componente se simula puerta a puerta
(``msi.evaluar_lote``) y, por un segundo camino independiente, traduciendo la red a
expresiones (``circuit_expr.design_to_exprs``, que además pasa el DRC) y evaluándolas en
paralelo (``truth._mask``). Exhaustivo hasta 17 bits de entrada; por encima, muestras
aleatorias con semilla fija y casos frontera (lo dice cada test).

Límites: lo exhaustivo prueba los tamaños listados, no todos los ``n``; lo aleatorio solo las
muestras. Las mutaciones (cambiar el tipo de una puerta) miden la sensibilidad de estos
tests, no la corrección.
"""

from __future__ import annotations

import itertools
import random

import pytest

from academic_core.domain.digital import msi as M
from academic_core.domain.digital.boolean.truth import _mask
from academic_core.domain.digital.circuit_expr import design_to_exprs
from academic_core.domain.digital.drc import check_design
from academic_core.errors import ValidationError

MAX_EXHAUSTIVO = 17


# --- especificaciones (oráculo independiente) -------------------------------------------

def _pc(x: int) -> int:
    return x.bit_count()


def _con_signo(x: int, n: int) -> int:
    return x - (1 << n) if x >> (n - 1) & 1 else x


def _gray_a_bin(g: int) -> int:
    b = 0
    while g:
        b ^= g
        g >>= 1
    return b


def _rot(x, s, n, izq):
    m = (1 << n) - 1
    s %= n
    return ((x << s) | (x >> (n - s))) & m if izq else ((x >> s) | (x << (n - s))) & m


SEG7_ESTANDAR = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F,
                 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71]   # gfedcba, tabla habitual de hex


def _spec(c: M.Componente, v: dict) -> dict:
    t, p = c.tipo, c.parametros
    if t == "MUX":
        return {"Y": v["D"] >> v["S"] & 1}
    if t == "DEMUX":
        return {"Y": v["D"] << v["S"]}
    if t == "DEC":
        return {"Y": v.get("E", 1) << v["A"]}
    if t == "ENC":
        return {"Y": v["D"].bit_length() - 1}            # solo en el dominio one-hot
    if t == "PRIO":
        return {"Y": max(v["D"].bit_length() - 1, 0), "V": int(v["D"] != 0)}
    if t == "CMP":
        a, b = v["A"], v["B"]
        if p["signo"]:
            a, b = _con_signo(a, p["n"]), _con_signo(b, p["n"])
        return {"MAY": int(a > b), "IG": int(a == b), "MEN": int(a < b)}
    if t == "PARGEN":
        q = _pc(v["D"]) & 1
        return {"P": q if p["tipo"] == "par" else 1 - q}
    if t == "PARCHK":
        q = (_pc(v["D"]) + v["P"]) & 1
        return {"ERR": q if p["tipo"] == "par" else 1 - q}
    if t == "BIN2GRAY":
        return {"G": v["B"] ^ (v["B"] >> 1)}
    if t == "GRAY2BIN":
        return {"B": _gray_a_bin(v["G"])}
    if t == "SHIFT":
        n = 1 << p["k"]
        x, s, izq = v["D"], v["S"], p["sentido"] == "izquierda"
        if p["modo"] == "rotar":
            return {"Y": _rot(x, s, n, izq)}
        if p["modo"] == "aritmetico":
            return {"Y": (_con_signo(x, n) >> s) & ((1 << n) - 1)}
        return {"Y": ((x << s) if izq else (x >> s)) & ((1 << n) - 1)}
    if t == "BCD2XS3":
        x = sum((((v["D"] >> 4 * i) & 15) + 3 & 15) << 4 * i for i in range(p["cifras"]))
        return {"X": x}
    if t == "HA":
        s = v["A"] + v["B"]
        return {"S": s & 1, "C": s >> 1}
    if t == "FA":
        s = v["A"] + v["B"] + v["Cin"]
        return {"S": s & 1, "Cout": s >> 1}
    if t in ("RCA", "CLA", "CSEL"):
        n = p["n"]
        s = v["A"] + v["B"] + v["Cin"]
        return {"S": s & ((1 << n) - 1), "Cout": s >> n}
    if t == "ADDSUB":
        n = p["n"]
        m = (1 << n) - 1
        a, b = v["A"], v["B"]
        if v["M"]:
            bruto, ideal = a + (m ^ b) + 1, _con_signo(a, n) - _con_signo(b, n)
        else:
            bruto, ideal = a + b, _con_signo(a, n) + _con_signo(b, n)
        return {"S": bruto & m, "C": bruto >> n,
                "V": int(not -(1 << (n - 1)) <= ideal < 1 << (n - 1))}
    if t == "MUL":
        return {"P": v["A"] * v["B"]}
    if t == "ALU":
        n = p["n"]
        m = (1 << n) - 1
        a, b, f = v["A"], v["B"], v["F"]
        bb = b ^ m if f & 4 else b
        bruto = a + bb + (f >> 2)
        sa, sb = _con_signo(a, n), _con_signo(bb, n)
        ideal = sa + sb + (f >> 2)
        ov = int(not -(1 << (n - 1)) <= ideal < 1 << (n - 1))
        if p["slt"] == "con_signo":
            lt = int(ideal < 0)
        else:
            lt = bruto >> (n - 1) & 1
        y = [a & bb, a | bb, bruto & m, lt][f & 3]
        return {"Y": y, "Z": int(y == 0), "N": y >> (n - 1) & 1,
                "C": (bruto >> n) * (f >> 1 & 1), "V": ov * (f >> 1 & 1)}
    if t == "SEG7":
        d = v["D"]
        on = SEG7_ESTANDAR[d] if (p["modo"] == "hex" or d < 10) else 0
        if p["activo"] == "bajo":
            on ^= 0x7F
        return {s: on >> i & 1 for i, s in enumerate("abcdefg")}
    if t == "PREFIX":
        n = p["n"]
        s = v["A"] + v["B"] + v["Cin"]
        return {"S": s & ((1 << n) - 1), "Cout": s >> n}
    if t == "BOOTH":
        n = p["n"]
        return {"P": (_con_signo(v["A"], n) * _con_signo(v["B"], n)) % (1 << 2 * n)}
    if t == "DIV":
        n = p["n"]
        if v["B"] == 0:
            return {"Q": (1 << n) - 1, "R": v["A"]}
        return {"Q": v["A"] // v["B"], "R": v["A"] % v["B"]}
    if t == "BIN2BCD":
        return {"D": int(str(v["B"]), 16)}          # las cifras decimales leídas como hex
    if t == "BCD2BIN":
        w = (10 ** p["cifras"] - 1).bit_length()
        x = sum(((v["D"] >> 4 * i) & 15) * 10 ** i for i in range(p["cifras"]))
        return {"B": x % (1 << w)}
    if t in ("PLA", "PAL"):
        return {nombre: int(v["X"] in unos) for nombre, unos, _i in p["funciones"]}
    if t == "ROM":
        return {"D": p["contenido"][v["A"]]}
    if t == "LUT":
        return {"D": p["tabla"][v["A"]]}
    raise AssertionError(t)


# --- generación de vectores ----------------------------------------------------------------

def _anchuras(c):
    return {p.nombre: p.anchura for p in c.entradas}


def _todos(c):
    w = _anchuras(c)
    if c.tipo == "ENC":                         # dominio: exactamente un 1
        return [{"D": 1 << i} for i in range(w["D"])]
    nombres = list(w)
    return [dict(zip(nombres, xs, strict=True))
            for xs in itertools.product(*[range(1 << w[k]) for k in nombres])]


def _frontera(n):
    m = (1 << n) - 1
    return sorted(x for x in {0, 1, 2, m, m - 1, 1 << (n - 1), (1 << (n - 1)) - 1,
                              (1 << (n - 1)) + 1} if 0 <= x <= m)


def _aleatorios(c, k, rng):
    w = _anchuras(c)
    vs = [{x: rng.randrange(1 << w[x]) for x in w} for _ in range(k)]
    fronteras = {x: _frontera(w[x]) for x in w}
    vs += [dict(zip(w, xs, strict=True)) for xs in itertools.product(*fronteras.values())][:20000]
    return vs


def _vectores(c, rng=None, k=4000):
    if sum(_anchuras(c).values()) <= MAX_EXHAUSTIVO or c.tipo == "ENC":
        return _todos(c), True
    return _aleatorios(c, k, rng or random.Random(9)), False


def _fallos(c, vs, salida=None):
    obt = salida if salida is not None else M.evaluar_lote(c, vs)
    return [(v, o, _spec(c, v)) for v, o in zip(vs, obt, strict=True) if o != _spec(c, v)]


# --- instancias ---------------------------------------------------------------------------

PLA_EJ = [
    (3, [("F", [1, 2, 3, 7]), ("G", [0, 5, 7])]),
    (4, [("F", [0, 1, 2, 5, 8, 9, 10]), ("G", [2, 3, 6, 7, 10, 14, 15]), ("H", [])]),
    (5, [("F", [m for m in range(32) if m % 3 == 0]), ("G", [m for m in range(32) if m.bit_count() >= 3])]),
    (6, [("F", list(range(0, 64, 5))), ("G", [m for m in range(64) if m & 0b101010 == 0b101010])]),
]
PAL_EJ = [
    (3, [("F", [1, 2, 3, 7]), ("G", [0, 5, 7])], 4),
    (4, [("F", [0, 1, 2, 5, 8, 9, 10]), ("G", list(range(16)))], 3),
    (8, [("F", [m for m in range(256) if m & 0xC0 == 0xC0])], 1),
]

INSTANCIAS = (
    [M.multiplexor(k) for k in (1, 2, 3, 4)]
    + [M.demultiplexor(k) for k in (1, 2, 3, 4)]
    + [M.decodificador(k, h) for k in (1, 2, 3, 4) for h in (True, False)]
    + [M.codificador(k) for k in (1, 2, 3, 4, 5)]
    + [M.prioridad(k) for k in (1, 2, 3, 4)]
    + [M.comparador(n) for n in (1, 2, 3, 4, 8, 16)]
    + [M.generador_paridad(n, t) for n in (2, 5, 9, 16, 32) for t in ("par", "impar")]
    + [M.detector_paridad(n, t) for n in (2, 8, 16) for t in ("par", "impar")]
    + [M.binario_a_gray(n) for n in (2, 4, 8, 16)]
    + [M.gray_a_binario(n) for n in (2, 4, 8, 16)]
    + [M.desplazador(k, m, s) for k in (1, 2, 3, 4) for m in ("rotar", "logico")
       for s in ("izquierda", "derecha")]
    + [M.bcd_a_exceso3(c) for c in (1, 2, 3, 4)]
    + [M.semisumador(), M.sumador_completo()]
    + [M.sumador_rizado(n) for n in (1, 2, 4, 8, 16, 32)]
    + [M.sumador_cla(n, b) for n in (1, 3, 4, 8, 16, 32) for b in (1, 2, 4, 7)]
    + [M.sumador_seleccion(n, b) for n in (1, 4, 8, 16, 32) for b in (1, 3, 4, 16)]
    + [M.sumador_restador(n) for n in (2, 4, 8, 16, 32)]
    + [M.multiplicador(n) for n in (1, 2, 3, 4, 6, 8)]
    + [M.alu(n, s) for n in (2, 4, 6, 8, 16, 32) for s in M.ALU_SLT]
    + [M.siete_segmentos(m, a) for m in ("bcd", "hex") for a in ("alto", "bajo")]
    + [M.comparador(n, True) for n in (2, 3, 4, 8, 16)]
    + [M.desplazador(k, "aritmetico", "derecha") for k in (1, 2, 3, 4, 5)]
    + [M.sumador_cla(n, b, 2) for n in (1, 4, 8, 12, 16, 32) for b in (1, 2, 3, 4, 7)]
    + [M.sumador_prefijo(n, e) for n in (1, 2, 3, 5, 8, 16, 32) for e in ("sklansky", "kogge-stone")]
    + [M.multiplicador_booth(n) for n in (2, 3, 4, 5, 6, 8)]
    + [M.divisor(n) for n in (1, 2, 3, 4, 6, 8)]
    + [M.binario_a_bcd(n) for n in (1, 2, 4, 7, 10, 16)]
    + [M.bcd_a_binario(c) for c in (1, 2, 3, 4)]
    + [M.pla(*PLA_EJ[i]) for i in range(len(PLA_EJ))]
    + [M.pal(*PAL_EJ[i]) for i in range(len(PAL_EJ))]
    + [M.rom(a, w, [random.Random(a * 31 + w).randrange(1 << w) for _ in range(1 << a)])
       for a, w in ((1, 1), (3, 4), (4, 8), (6, 5), (8, 16))]
    + [M.lut(k, [random.Random(k).randrange(2) for _ in range(1 << k)]) for k in (1, 2, 4, 6)]
)


def _id(c):
    return f"{c.tipo}-" + "-".join(f"{v}" for v in c.parametros.values())


@pytest.mark.parametrize("c", INSTANCIAS, ids=_id)
def test_cumple_su_especificacion(c):
    vs, exh = _vectores(c)
    f = _fallos(c, vs)
    assert not f, f"{_id(c)}: {len(f)} fallos ({'exhaustivo' if exh else 'muestras'}), p.ej. {f[:2]}"


@pytest.mark.parametrize("c", INSTANCIAS, ids=_id)
def test_drc_sin_errores_y_aridad(c):
    hall = check_design(c.elements, c.wires)
    assert not [h for h in hall if h.gravedad == "error"], hall[:3]
    for e in c.elements.values():
        if e["type"] in M.GATES and e["type"] != "NOT":
            assert 2 <= e["n"] <= M.MAX_ARIDAD
    # sin lógica muerta: toda puerta llega a alguna salida
    usados = {w[0] for w in c.wires}
    for eid, e in c.elements.items():
        if e["type"] not in ("INPUT", "OUTPUT"):
            assert eid in usados, f"{eid} no alimenta nada"
    # pines completos
    for p in (*c.entradas, *c.salidas):
        for i in c.bits(p.nombre):
            assert i in c.elements


def _via_expresiones(c, vs):
    """Segundo evaluador: red → expresiones (pasa el DRC) → máscaras en paralelo."""
    f = design_to_exprs(c.elements, c.wires)
    var = dict(f.variables)
    full = (1 << len(vs)) - 1
    cols = {}
    for p in c.entradas:
        for k, i in enumerate(c.bits(p.nombre)):
            cols[var[i]] = sum(((v[p.nombre] >> k) & 1) << j for j, v in enumerate(vs))
    memo: dict = {}
    m = {s: _mask(f.exprs[s], cols, full, memo) for s in f.salidas}
    return [{p.nombre: sum(((m[i] >> j) & 1) << k for k, i in enumerate(c.bits(p.nombre)))
             for p in c.salidas} for j in range(len(vs))]


def _expresion_demasiado_grande(c):
    """La traducción a expresiones (DL-0) hace árboles sin compartir subexpresiones y tiene
    un tope de 200 000 nodos; estas instancias lo pasan. Es un límite de ese segundo
    evaluador, no del componente (el primero sí las comprueba)."""
    p = c.parametros
    return (c.tipo == "MUL" and p["n"] > 4
            or c.tipo == "CSEL" and p["bloque"] == 1 and p["n"] >= 16
            or c.tipo == "BOOTH" and p["n"] > 5 or c.tipo == "DIV" and p["n"] > 4
            or c.tipo == "BIN2BCD" and p["n"] > 7)


@pytest.mark.parametrize("c", [c for c in INSTANCIAS if not _expresion_demasiado_grande(c)],
                         ids=_id)
def test_segundo_evaluador_por_expresiones(c):
    vs, _ = _vectores(c, k=500)
    assert _fallos(c, vs, _via_expresiones(c, vs)) == []


@pytest.mark.parametrize("c", [c for c in INSTANCIAS if _expresion_demasiado_grande(c)
                               and c.tipo != "MUL"], ids=_id)
def test_segundo_evaluador_excluido_falla_cerrado(c):
    with pytest.raises(ValidationError, match="tamaño máximo"):
        design_to_exprs(c.elements, c.wires)


# --- mutaciones ----------------------------------------------------------------------------

_INV = {"AND": "NAND", "NAND": "AND", "OR": "NOR", "NOR": "OR", "XOR": "XNOR", "XNOR": "XOR"}


def _mutantes(c):
    for gid, e in c.elements.items():
        if e["type"] in _INV:
            alt = [{**e, "type": _INV[e["type"]]}]
            if e["type"] in ("AND", "OR") and e["n"] >= 2:
                alt.append({**e, "type": "OR" if e["type"] == "AND" else "AND"})
        elif e["type"] == "NOT":
            alt = [{"type": "AND", "n": 1}]            # el inversor pasa a ser un hilo
        else:
            continue
        for a in alt:
            yield gid, M.Componente(c.tipo, c.parametros, c.entradas, c.salidas,
                                    {**c.elements, gid: a}, c.wires)


MUTABLES = [M.multiplexor(2), M.demultiplexor(2), M.decodificador(2), M.prioridad(3),
            M.comparador(4), M.binario_a_gray(4), M.gray_a_binario(4),
            M.desplazador(3, "logico", "izquierda"), M.desplazador(2, "rotar", "derecha"),
            M.sumador_completo(), M.sumador_rizado(4), M.sumador_cla(4), M.sumador_cla(6, 4),
            M.sumador_seleccion(6, 3), M.sumador_restador(4), M.multiplicador(3), M.alu(4),
            M.alu(4, "bit_signo"), M.siete_segmentos("hex"), M.siete_segmentos("bcd", "bajo"),
            M.bcd_a_exceso3(1), M.comparador(4, True), M.desplazador(3, "aritmetico", "derecha"),
            M.sumador_cla(6, 2, 2), M.sumador_prefijo(5), M.sumador_prefijo(5, "kogge-stone"),
            M.multiplicador_booth(3), M.divisor(3), M.binario_a_bcd(6), M.bcd_a_binario(2),
            M.pla(*PLA_EJ[1]), M.pal(*PAL_EJ[0]), M.rom(3, 4, [3, 1, 4, 1, 5, 9, 2, 6])]


@pytest.mark.parametrize("c", MUTABLES, ids=_id)
def test_toda_mutacion_de_puerta_se_detecta(c):
    vs, exh = _vectores(c)
    assert exh
    vivos = [(g, m.elements[g]["type"]) for g, m in _mutantes(c) if not _fallos(m, vs)]
    assert vivos == [], f"mutantes no detectados: {vivos}"


# --- parámetros y entradas no válidos ------------------------------------------------------

@pytest.mark.parametrize("f, args", [
    (M.multiplexor, (0,)), (M.multiplexor, (6,)), (M.multiplexor, (True,)),
    (M.multiplexor, (2.0,)), (M.decodificador, (2, 1)), (M.comparador, (0,)),
    (M.generador_paridad, (4, "rara")), (M.desplazador, (2, "aritmetico")),
    (M.desplazador, (2, "rotar", "arriba")), (M.sumador_cla, (8, 0)),
    (M.sumador_restador, (1,)), (M.multiplicador, (9,)), (M.alu, (1,)), (M.alu, (4, "x")),
    (M.siete_segmentos, ("oct",)), (M.siete_segmentos, ("bcd", "medio")),
    (M.comparador, (1, True)), (M.comparador, (4, 1)), (M.desplazador, (2, "aritmetico", "izquierda")),
    (M.sumador_cla, (8, 4, 3)), (M.sumador_prefijo, (4, "brent")), (M.multiplicador_booth, (1,)),
    (M.multiplicador_booth, (9,)), (M.divisor, (0,)), (M.binario_a_bcd, (17,)), (M.bcd_a_binario, (5,)),
    (M.pla, (3, [])), (M.pla, (3, [("F", [8])])), (M.pla, (3, [("F", [1]), ("F", [2])])),
    (M.pla, (3, [("X", [1])])), (M.pla, (3, [("F", [1], [1])])), (M.pla, (3, [("1F", [1])])),
    (M.pla, (7, [("F", [1])])), (M.pal, (3, [("F", [1, 2, 4, 7])], 3)), (M.pal, (3, [("F", [True])])),
    (M.rom, (2, 4, [1, 2, 3])), (M.rom, (2, 4, [1, 2, 3, 16])), (M.rom, (9, 1, [0] * 512)),
    (M.lut, (2, [0, 1, 2, 0])), (M.celda_logica, ([0] * 15,)), (M.celda_logica, ([0] * 16, 1)),
    (M.celda_logica, ([2] + [0] * 15,)), (M.ram, (0, 4)), (M.ram, (2, 9)),
    (M.banco_registros, (5, 4)), (M.banco_registros, (2, 4, "si")),
])
def test_parametros_invalidos(f, args):
    with pytest.raises(ValidationError, match="INVALID_MSI"):
        f(*args)


def test_entradas_invalidas():
    c = M.sumador_rizado(4)
    with pytest.raises(ValidationError, match="faltan entradas"):
        M.evaluar(c, A=1, B=2)
    for malo in (16, -1, True, 1.0):
        with pytest.raises(ValidationError, match="INVALID_MSI"):
            M.evaluar(c, A=malo, B=0, Cin=0)
    with pytest.raises(ValidationError, match="pin"):
        c.bits("Q")


def test_codificador_fuera_del_dominio_one_hot_es_el_o_de_los_indices():
    # documentado: con varios 1, Y = OR bit a bit de los índices
    c = M.codificador(3)
    for d in range(256):
        y = 0
        for i in range(8):
            if d >> i & 1:
                y |= i
        assert M.evaluar(c, D=d)["Y"] == y


def test_el_cla_tiene_menos_niveles_que_el_rizado():
    """Profundidad lógica (en puertas) del camino más largo: evidencia estructural de que el
    CLA anticipa el acarreo; no es un modelo de retardo."""
    def prof(c):
        d = {}
        for eid, _t, ins in M._orden(c):
            d[eid] = 1 + max((d.get(i, 0) for i in ins), default=0)
        return max(d[i] for i in c.bits("Cout"))
    assert prof(M.sumador_cla(16, 4)) < prof(M.sumador_rizado(16))
    assert prof(M.sumador_seleccion(16, 4)) < prof(M.sumador_rizado(16))


def test_pla_comparte_productos_y_pal_no():
    c = M.pla(*PLA_EJ[0])
    prods = c.programa["productos"]
    assert len(prods) == len(set(prods))
    assert set(c.programa["or"]) == {"F", "G"}
    usados = sorted(i for v in c.programa["or"].values() for i in v)
    assert sorted(set(usados)) == list(range(len(prods)))
    d = M.pal(*PAL_EJ[0])
    assert {k: len(v) for k, v in d.programa["productos"].items()} == {"F": 3, "G": 2}
    # la función que necesita 4 productos no cabe en una PAL de 3 (falla, no recorta)
    with pytest.raises(ValidationError, match="necesita 4 productos"):
        M.pal(3, [("F", [1, 2, 4, 7])], 3)


def test_pla_y_pal_respetan_los_indiferentes():
    c = M.pla(4, [("F", [0, 2, 8, 10], [5, 7, 13, 15])])
    vs = [{"X": x} for x in range(16)]
    o = M.evaluar_lote(c, vs)
    assert all(o[x]["F"] == int(x in (0, 2, 8, 10)) for x in range(16) if x not in (5, 7, 13, 15))


# --- secuenciales: RAM, banco de registros, celda LUT4+FF ------------------------------------

def _modelo_ram(a, pasos):
    mem = [0] * (1 << a)
    out = []
    for p in pasos:
        out.append({"DOUT": mem[p["A"]]})
        if p["WE"]:
            mem[p["A"]] = p["DIN"]
    return out


def _modelo_rf(a, cero, pasos):
    reg = [0] * (1 << a)
    out = []
    for p in pasos:
        out.append({"RD1": reg[p["RA1"]], "RD2": reg[p["RA2"]]})
        if p["WE"] and not (cero and p["WA"] == 0):
            reg[p["WA"]] = p["WD"]
    return out


@pytest.mark.parametrize("a, w", [(1, 1), (2, 3), (3, 4), (4, 8)])
def test_ram_contra_modelo(a, w):
    rng = random.Random(a * 10 + w)
    c = M.ram(a, w)
    pasos = [{"A": rng.randrange(1 << a), "DIN": rng.randrange(1 << w), "WE": rng.randrange(2)}
             for _ in range(600)]
    assert M.simular_ciclos(c, pasos)[0] == _modelo_ram(a, pasos)
    assert len(c.biestables) == (1 << a) * w
    assert not [h for h in check_design(c.elements, c.wires) if h.gravedad == "error"]


@pytest.mark.parametrize("a, w, cero", [(1, 2, False), (2, 4, True), (2, 4, False), (3, 8, True)])
def test_banco_de_registros_contra_modelo(a, w, cero):
    rng = random.Random(a * 100 + w + cero)
    c = M.banco_registros(a, w, cero)
    pasos = [{"RA1": rng.randrange(1 << a), "RA2": rng.randrange(1 << a),
              "WA": rng.randrange(1 << a), "WD": rng.randrange(1 << w), "WE": rng.randrange(2)}
             for _ in range(600)]
    assert M.simular_ciclos(c, pasos)[0] == _modelo_rf(a, cero, pasos)
    assert len(c.biestables) == ((1 << a) - cero) * w
    assert not [h for h in check_design(c.elements, c.wires) if h.gravedad == "error"]


@pytest.mark.parametrize("registrada", [True, False])
def test_celda_logica_contra_modelo(registrada):
    rng = random.Random(7)
    for _ in range(20):
        t = [rng.randrange(2) for _ in range(16)]
        c = M.celda_logica(t, registrada)
        pasos = [{"I": rng.randrange(16)} for _ in range(40)]
        o, _ = M.simular_ciclos(c, pasos)
        esp = ([0] + [t[p["I"]] for p in pasos[:-1]]) if registrada else [t[p["I"]] for p in pasos]
        assert [x["Y"] for x in o] == esp


def test_secuenciales_no_se_evaluan_como_combinacionales():
    with pytest.raises(ValidationError, match="biestables"):
        M.evaluar_lote(M.ram(1, 1), [{"A": 0, "DIN": 0, "WE": 0, "CLK": 0}])
    with pytest.raises(ValidationError, match="estado no válido"):
        M.simular_ciclos(M.ram(1, 1), [], {"q99": 1})


def _por_eventos(c, pasos, periodo=100):
    """Segundo simulador: el motor de eventos de DL-5 con el diseño plano tal cual (reloj
    como patrón, entradas cambiando a mitad del ciclo bajo y retardo 1 por puerta)."""
    from decimal import Decimal

    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    el = {k: dict(v) for k, v in c.elements.items()}
    n = len(pasos)
    # CLK: 0 la primera mitad de cada ciclo, 1 la segunda; flanco de subida a mitad
    el["CLK"] = {"type": "INPUT", "mode": "pattern", "start": 0, "step": periodo // 2,
                 "states": "LH" * n}
    for pin in c.entradas:
        if pin.nombre == "CLK":
            continue
        for k, i in enumerate(c.bits(pin.nombre)):
            el[i] = {"type": "INPUT", "mode": "pattern", "start": 0, "step": periodo,
                     "states": "".join("H" if (p[pin.nombre] >> k) & 1 else "L" for p in pasos)}
    circ, alias = desde_plano(el, c.wires, retardo=1)
    traza = Simulador(circ).ejecutar(Decimal(n * periodo))
    out = []
    for j in range(n):
        t = Decimal(j * periodo + periodo // 2 - 1)          # justo antes del flanco
        fila = {}
        for pin in c.salidas:
            v = 0
            for k, i in enumerate(c.bits(pin.nombre)):
                x = traza.valor_en(alias[i], t)
                assert x in ("0", "1"), (i, x)
                v |= int(x) << k
            fila[pin.nombre] = v
        out.append(fila)
    return out


@pytest.mark.parametrize("c", [M.ram(2, 2), M.banco_registros(2, 2, True), M.celda_logica([1, 0] * 8)],
                         ids=_id)
def test_secuenciales_iguales_en_el_motor_de_eventos(c):
    rng = random.Random(3)
    nombres = [p for p in c.entradas if p.nombre != "CLK"]
    pasos = [{p.nombre: rng.randrange(1 << p.anchura) for p in nombres} for _ in range(30)]
    assert _por_eventos(c, pasos) == M.simular_ciclos(c, pasos)[0]


def _fraccion(x: str):
    from fractions import Fraction
    ent, _, fr = x.partition(".")
    return Fraction(int(ent + fr, 2), 1 << len(fr))


def test_dividir_fijo_contra_fraction():
    """Coma fija: cociente·divisor + resto = dividendo, resto < divisor·2^(−f_q), con
    racionales exactos (``Fraction``), en operandos al azar y en todos los de ≤ 4 bits."""
    rng = random.Random(523)
    casos = [(f"{d:0{nd}b}", f"{v:0{nv}b}", fd, fv)
             for nd in range(1, 5) for nv in range(1, 5) for d in range(1 << nd)
             for v in range(1, 1 << nv) for fd in (0, 1) for fv in (0, 1)
             if fd < nd and fv < nv]
    for _ in range(400):
        nd, nv = rng.randint(1, 9), rng.randint(1, 9)
        casos.append((f"{rng.randrange(1 << nd):0{nd}b}", f"{rng.randrange(1, 1 << nv):0{nv}b}",
                      rng.randint(0, nd - 1), rng.randint(0, nv - 1)))
    for d, v, fd, fv in casos:
        ds = d[:len(d) - fd] + ("." + d[len(d) - fd:] if fd else "")
        vs = v[:len(v) - fv] + ("." + v[len(v) - fv:] if fv else "")
        if max(len(d) + max(fv - fd, 0), len(v)) > 9:
            continue
        q, r = M.dividir_fijo(ds, vs)
        qf, rf, dv, vv = _fraccion(q), _fraccion(r), _fraccion(ds), _fraccion(vs)
        paso = _fraccion("0." + "0" * (max(fd, fv) - fv - 1) + "1") if fd > fv else 1
        assert qf * vv + rf == dv and 0 <= rf < vv * paso, (ds, vs, q, r)
        assert qf == (dv / vv // paso) * paso
    for malo in (("12", "1"), ("1.1.1", "1"), ("", "1"), (5, "1"), ("1", "0.00"),
                 ("1111111111", "1")):
        with pytest.raises(ValidationError):
            M.dividir_fijo(*malo)


def test_rom_de_funciones_contra_python():
    """Funciones al azar escritas como texto y, aparte, como funciones de Python: la ROM
    construida da en cada dirección (primera entrada = bit de más peso) lo mismo."""
    rng = random.Random(551)
    for _ in range(60):
        k = rng.randint(1, 5)
        vs = "ABCDE"[:k]
        funciones, py = {}, []
        for j in range(rng.randint(1, 4)):
            terminos = []
            lits_py = []
            for _ in range(rng.randint(1, 4)):
                sub = rng.sample(vs, rng.randint(1, k))
                negs = [rng.random() < 0.5 for _ in sub]
                terminos.append("".join(v + ("'" if n else "") for v, n in zip(sub, negs, strict=True)))
                lits_py.append(list(zip(sub, negs, strict=True)))
            funciones[f"F{j}"] = " + ".join(terminos)
            py.append(lits_py)
        c = M.rom_de_funciones(funciones, vs)
        for i in range(1 << k):
            env = {v: (i >> (k - 1 - p)) & 1 for p, v in enumerate(vs)}
            esp = sum(int(any(all(env[v] != n for v, n in t) for t in f)) << j
                      for j, f in enumerate(py))
            assert M.evaluar(c, A=i)["D"] == esp, (funciones, i)


def test_tamano_rom():
    assert M.tamano_rom(M.sumador_rizado(4)) == (2 ** 9, 5)
    assert M.tamano_rom(M.multiplexor(2)) == (2 ** 6, 1)
    assert M.tamano_rom(M.alu(8)) == (2 ** 19, 12)
    with pytest.raises(ValidationError):
        M.tamano_rom(M.registro_scan(4))
    for malo in (({"X": "A+Q"}, "AB"), ({"X": "A+"}, "AB"), ({}, "AB"), ({"X": "A"}, "AA"),
                 ({"X": "A"}, "")):
        with pytest.raises(ValidationError):
            M.rom_de_funciones(*malo)
