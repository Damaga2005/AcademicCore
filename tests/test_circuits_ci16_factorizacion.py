# SPDX-License-Identifier: MIT
"""CI-16 E4 (§19.4 «reutilización de factorización»): la caché de `hp_solve` no cambia ningún resultado.

`hp_solve` guarda la eliminación de la última A (escalado, pivotes y multiplicadores) y, si vuelve la
misma A, repite esas operaciones sobre el nuevo b. La prueba compara, **campo a campo y con igualdad
exacta de representación**, el resultado repetido con el de una eliminación completa (caché vaciada)
para muchas A y varios b por A:
- reales y complejas;
- dispersas, con ceros exactos;
- de 1 a 9 incógnitas;
- singulares e inconsistentes (no se guardan);
- mal condicionadas (estado `NUMERICALLY_UNCERTAIN` con solución);
- b nulo.

Es una prueba diferencial: muestra que la repetición es idéntica en estos casos sembrados, no lo
demuestra para toda entrada. El argumento de por qué lo es (mismas operaciones `Decimal`, en el mismo
orden y con el mismo contexto) está en el módulo.
"""

from __future__ import annotations

import random
import threading
from decimal import Decimal

import pytest

from academic_core.domain.circuits.math.decimal_complex import DecimalComplex as DC
from academic_core.domain.circuits.math.linsolve import high_precision as HP


def _sin_cache(A, b):
    HP._CACHE.__dict__.pop("entry", None)
    out = HP.hp_solve(A, b)
    HP._CACHE.__dict__.pop("entry", None)
    return out


def _con_cache(A, b_previo, b):
    HP._CACHE.__dict__.pop("entry", None)
    HP.hp_solve(A, b_previo)                  # deja la eliminación de A guardada
    guardada = getattr(HP._CACHE, "entry", None)
    out = HP.hp_solve(A, b)
    return out, guardada


def _num(rng, complejo, ceros):
    if rng.random() < ceros:
        return DC.zero()
    def d():
        return Decimal(rng.randint(-999, 999)) / Decimal(rng.choice([1, 7, 13, 1000, 3]))
    return DC(d(), d() if complejo else Decimal(0))


def _caso(semilla):
    rng = random.Random(semilla)
    n = rng.randint(1, 9)
    complejo = rng.random() < 0.4
    ceros = rng.choice([0, 0.3, 0.6])
    A = [[_num(rng, complejo, ceros) for _ in range(n)] for _ in range(n)]
    tipo = rng.choice(["normal"] * 6 + ["singular", "mal_condicionada"])
    if tipo == "singular" and n >= 2:
        A[1] = list(A[0])                     # dos filas iguales
    if tipo == "mal_condicionada" and n >= 2:
        eps = Decimal("1e-45")
        A[1] = [DC(x.re + eps, x.im) for x in A[0]]
    A = tuple(tuple(f) for f in A)
    bs = [tuple(_num(rng, complejo, 0.2) for _ in range(n)) for _ in range(3)]
    bs.append(tuple(DC.zero() for _ in range(n)))
    return A, bs


@pytest.mark.parametrize("semilla", range(120))
def test_la_repeticion_da_lo_mismo_que_la_eliminacion_completa(semilla):
    A, bs = _caso(semilla)
    for i, b in enumerate(bs):
        esperado = _sin_cache(A, b)
        obtenido, guardada = _con_cache(A, bs[i - 1], b)
        assert obtenido.keys() == esperado.keys()
        for k in esperado:
            # `repr`: igualdad de **representación** (exponente y signo del cero incluidos);
            # `==` de Decimal diría que 1.0 y 1.00 son iguales
            assert repr(obtenido[k]) == repr(esperado[k]), (semilla, i, k)
        if guardada is None:                  # rango deficiente: no se guarda nada
            assert esperado["rank_A"] is not None and esperado["rank_A"] < len(A) \
                or _sin_cache(A, bs[i - 1])["rank_A"] < len(A)


def test_la_cache_se_usa_de_verdad_y_solo_con_la_misma_A():
    A, bs = _caso(3)
    HP._CACHE.__dict__.pop("entry", None)
    HP.hp_solve(A, bs[0])
    entrada = HP._CACHE.entry
    llamadas = []
    real = HP._hp_solve_full
    HP._hp_solve_full = lambda *a: (llamadas.append(1), real(*a))[1]
    try:
        HP.hp_solve(A, bs[1])                 # misma A: no elimina de nuevo
        assert llamadas == []
        otra = tuple(tuple(DC(x.re + 1, x.im) for x in f) for f in A)
        HP.hp_solve(otra, bs[1])              # otra A: elimina
        assert llamadas == [1] and HP._CACHE.entry is not entrada
    finally:
        HP._hp_solve_full = real
        HP._CACHE.__dict__.pop("entry", None)


def test_otra_representacion_del_mismo_valor_no_comparte_entrada():
    """`-0` frente a `0` y `1.0` frente a `1.00` valen lo mismo pero son otra A para la caché."""
    def m(x01, x00):
        return ((DC(x00, Decimal(0)), DC(x01, Decimal(0))),
                (DC(Decimal(0), Decimal(0)), DC(Decimal(2), Decimal(0))))
    b = (DC(Decimal(3), Decimal(0)), DC(Decimal(4), Decimal(0)))
    for A1, A2 in ((m(Decimal("0"), Decimal("1")), m(Decimal("-0"), Decimal("1"))),
                   (m(Decimal("0"), Decimal("1.0")), m(Decimal("0"), Decimal("1.00")))):
        assert A1 == A2 and HP._representation(A1) != HP._representation(A2)
        HP._CACHE.__dict__.pop("entry", None)
        HP.hp_solve(A1, b)
        obtenido = HP.hp_solve(A2, b)             # no debe reutilizar la entrada de A1
        esperado = _sin_cache(A2, b)
        assert all(repr(obtenido[k]) == repr(esperado[k]) for k in esperado)


def test_representaciones_aleatorias_del_mismo_valor():
    """Mismas A en valor con exponentes cambiados: cada una da lo mismo que su eliminación completa."""
    rng = random.Random(77)
    for _ in range(40):
        A, bs = _caso(rng.randint(0, 10**6))
        otra = tuple(tuple(DC(x.re.quantize(Decimal("1e-3")) if x.re == x.re.quantize(Decimal("1e-3"))
                              else x.re, x.im) for x in f) for f in A)
        HP._CACHE.__dict__.pop("entry", None)
        HP.hp_solve(A, bs[0])
        obtenido = HP.hp_solve(otra, bs[1])
        esperado = _sin_cache(otra, bs[1])
        assert all(repr(obtenido[k]) == repr(esperado[k]) for k in esperado)


def test_cada_hilo_tiene_su_propia_entrada():
    A, bs = _caso(5)
    HP._CACHE.__dict__.pop("entry", None)
    HP.hp_solve(A, bs[0])
    visto = []
    t = threading.Thread(target=lambda: visto.append(getattr(HP._CACHE, "entry", None)))
    t.start()
    t.join()
    assert visto == [None]
    HP._CACHE.__dict__.pop("entry", None)
