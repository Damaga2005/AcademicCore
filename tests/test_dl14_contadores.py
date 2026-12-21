# SPDX-License-Identifier: MIT
"""DL-14 parte D: pruebas de ``seq.contadores`` con oráculos independientes.

- Simulación propia (características D/T/JK/SR escritas aquí, no ``seq.biestables``) de las
  ecuaciones que da el motor: recorren la secuencia y el ``siguiente`` de cada código no
  usado es el simulado.
- Autoarranque y ciclos de códigos no usados contra un recorrido por fuerza bruta del
  grafo de siguientes.
- Las ecuaciones respetan la tabla de excitación en los códigos usados (independiente de
  Quine-McCluskey).
- Errores: casos de cierre (fail closed).
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.digital.boolean.expr import evaluate
from academic_core.domain.digital.seq.contadores import (
    MAX_BITS_AUTOARRANQUE,
    analizar_contador,
    disenar_contador,
    fsm_secuencia,
    funciones_excitacion,
)
from academic_core.errors import ValidationError

LETRAS = "ABCDE"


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


PINES = {"D": "D", "T": "T", "JK": "JK", "SR": "SR"}


def _simular(ecs, tipo, bits, codigo):
    env = {b: int(codigo[i]) for i, b in enumerate(bits)}
    out = ""
    for b in bits:
        p = {pin: evaluate(ecs[f"{pin}_{b}"], env) for pin in PINES[tipo]}
        q = _car(tipo, env[b], p)
        if q is None:
            return None
        out += str(q)
    return out


def _destino(sig, usados, x):
    """Fuerza bruta: el primer usado que se alcanza desde x, o None."""
    vistos = set()
    while x is not None and x not in usados and x not in vistos:
        vistos.add(x)
        x = sig[x]
    return x if x in usados else None


def _secuencia(rng, n):
    todos = [format(i, f"0{n}b") for i in range(1 << n)]
    rng.shuffle(todos)
    return todos[:rng.randint(2, (1 << n) - 1)]


CASOS = [(seed, tipo, modo) for seed in range(12) for tipo in ("D", "T", "JK", "SR")
         for modo in ("indiferente", "inicial", "autoarranque")]


@pytest.mark.parametrize(("seed", "tipo", "modo"), CASOS)
def test_diseno_contra_simulacion_propia(seed, tipo, modo):
    rng = random.Random(1400 + seed)
    n = rng.randint(2, 4)
    sec = _secuencia(rng, n)
    bits = tuple(LETRAS[:n])
    d = disenar_contador(" ".join(sec), tipo, bits, no_usados=modo)
    usados = set(sec)
    for i, c in enumerate(sec):        # recorre la secuencia (también en el SR)
        assert _simular(d.ecuaciones, tipo, bits, c) == sec[(i + 1) % len(sec)]
    sig = {format(x, f"0{n}b"): _simular(d.ecuaciones, tipo, bits, format(x, f"0{n}b"))
           for x in range(1 << n)}
    assert d.siguiente == sig
    assert d.analisis.cumple and d.analisis.discrepancias == ()
    assert [u.codigo for u in d.no_usados] == sorted(set(sig) - usados)
    for u in d.no_usados:
        assert u.siguiente == sig[u.codigo]
        assert u.entra_en == _destino(sig, usados, u.codigo)
        assert u.camino[0] == u.codigo
        for a, b in zip(u.camino, u.camino[1:], strict=False):
            assert sig[a] == b
    assert d.autoarranque == all(_destino(sig, usados, u) is not None for u in set(sig) - usados)
    # ciclos de no usados: exactamente los códigos no usados que vuelven a sí mismos sin
    # pasar por un usado
    en_ciclo = set()
    for x in set(sig) - usados:
        y, k = sig[x], 0
        while y is not None and y not in usados and y != x and k <= 1 << n:
            y, k = sig[y], k + 1
        if y == x:
            en_ciclo.add(x)
    assert {c for ciclo in d.ciclos_ilegales for c in ciclo} == en_ciclo
    if modo == "inicial":
        assert all(sig[x] == sec[0] for x in set(sig) - usados)
    if modo == "autoarranque":
        assert d.autoarranque


def test_autoarranque_respeta_indiferente_si_ya_arranca():
    """Si con indiferencias ya arranca solo, el modo autoarranque da las mismas ecuaciones."""
    rng = random.Random(77)
    vistos = 0
    for _ in range(40):
        n = rng.randint(2, 4)
        sec = " ".join(_secuencia(rng, n))
        a = disenar_contador(sec, "D", no_usados="indiferente")
        if a.autoarranque:
            vistos += 1
            assert disenar_contador(sec, "D", no_usados="autoarranque").ecuaciones == a.ecuaciones
    assert vistos >= 5


def test_johnson_y_anillo():
    """Johnson de 3 bits: 010 y 101 se quedan en su ciclo; anillo de 4: 12 no usados que no
    vuelven; con autoarranque ambos arrancan solos."""
    j = disenar_contador("000 001 011 111 110 100", "D", tuple("ABC"))
    assert j.ciclos_ilegales == (("010", "101"),) and not j.autoarranque
    assert disenar_contador("000 001 011 111 110 100", "D", no_usados="autoarranque").autoarranque
    r = disenar_contador("0001 0010 0100 1000", "D")
    assert not r.autoarranque
    assert disenar_contador("0001 0010 0100 1000", "D", no_usados="autoarranque").autoarranque


def test_secuencia_completa_sin_no_usados():
    d = disenar_contador("00 01 11 10", "JK")
    assert d.no_usados == () and d.autoarranque and d.ciclos_ilegales == ()


def test_fsm_secuencia_enteros_y_texto():
    m = fsm_secuencia([0, 2, 5, 7])
    assert m.estados == ("000", "010", "101", "111") or list(m.estados) == ["000", "010", "101", "111"]
    assert m.siguiente[("111", 0)] == "000"
    assert list(fsm_secuencia([1, 2], bits=3).estados) == ["001", "010"]
    assert list(fsm_secuencia("01, 10").estados) == ["01", "10"]


def test_analizar_contador_dado():
    """Contador dado con un SR que recibe S = R = 1 en un código no usado: siguiente None,
    no entra y no arranca solo."""
    ecs = {"S_A": "B", "R_A": "A", "S_B": "A'B'", "R_B": "B"}
    a = analizar_contador("00 01 10", "SR", ecs, ("A", "B"))
    assert a.cumple
    u = {x.codigo: x for x in a.no_usados}["11"]
    assert u.siguiente is None and u.entra_en is None and u.camino == ("11",)
    assert not a.autoarranque
    mal = analizar_contador("00 01 10", "D", {"D_A": "0", "D_B": "A'B'"}, ("A", "B"))
    assert not mal.cumple and mal.discrepancias == (("01", "10", "00"),)


def test_funciones_excitacion():
    assert funciones_excitacion("JK", ("A", "B")) == ("J_A", "K_A", "J_B", "K_B")
    assert funciones_excitacion("d", ("Q1", "Q0")) == ("D1", "D0")


@pytest.mark.parametrize(("args", "kw"), [
    (("000",), {}),                                  # corta
    (("00 01 00",), {}),                             # repetido
    (("00 0a",), {}),                                # código no binario
    (("00 011",), {}),                               # anchos distintos
    (([0, 9],), {"bits": 3}),                        # no cabe en 3 bits
    (([0, -1],), {}),                                # negativo
    (([True, 0],), {}),                              # bool
    (("00 01",), {"bits": 3}),                       # ancho != bits
    (("0 1",), {"no_usados": "otro"}),               # modo desconocido
    ((" ".join(format(i, "06b") for i in range(3)),), {"no_usados": "autoarranque"}),
    (("",), {}),
    (("0" * 9 + " " + "1" * 9,), {}),               # más de MAX_BITS
])
def test_errores_de_entrada(args, kw):
    with pytest.raises(ValidationError):
        disenar_contador(*args, **kw)


@pytest.mark.parametrize("ecs", [
    {"D_A": "B"},                                    # falta una función
    {"D_A": "B", "D_B": "A", "D_C": "1"},            # sobra una
    {"D_A": "B +", "D_B": "A"},                      # no se lee
    {"D_A": "X", "D_B": "A"},                        # nombre que no es un bit
])
def test_errores_analizar(ecs):
    with pytest.raises(ValidationError):
        analizar_contador("00 01", "D", ecs, ("A", "B"))


def test_errores_nombres():
    with pytest.raises(ValidationError):
        analizar_contador("00 01", "D", {"D_A": "A", "D_B": "A"}, ("A", "A"))
    assert MAX_BITS_AUTOARRANQUE == 5
