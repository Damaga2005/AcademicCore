# SPDX-License-Identifier: MIT
"""DL-9: retardos de componentes (``msi_retardos``).

Oráculos independientes:

- el análisis simbólico (máximo de combinaciones lineales) contra la **enumeración de todos
  los caminos** de la red, evaluada con valores de retardo aleatorios (el máximo simbólico
  tiene que dar el mismo número que el camino más largo para cualquier asignación);
- el camino crítico numérico de un componente de puertas contra el **motor de eventos de
  DL-5** (el tiempo en que la salida deja de cambiar no puede pasar de la cota, y en el
  cambio que sensibiliza la cadena de acarreo la alcanza).
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.digital import msi as M
from academic_core.domain.digital import msi_retardos as R
from academic_core.errors import ValidationError

NOMBRES = ("t_puerta", "t_FA", "t_MUX")


def _caminos_max(nodos, salidas, valores):
    """Camino más largo por enumeración explícita de caminos (sin programación dinámica
    compartida con ``sta``): DFS desde cada salida hasta las entradas."""
    por_id = {n.id: n for n in nodos}
    memo = {}

    def largo(i):            # memoriza por nodo, pero recorre todos los predecesores
        if i in memo:
            return memo[i]
        n = por_id[i]
        if n.tipo == "entrada":
            memo[i] = Fraction(0)
        else:
            memo[i] = max(largo(x) for x in n.entradas) + valores[R.TIPOS[n.tipo]]
        return memo[i]
    return max(largo(s) for s in salidas)


def _todos_los_caminos(nodos, salidas):
    """Lista de caminos (como multiconjunto de tipos) de entradas a salidas, para redes
    pequeñas."""
    por_id = {n.id: n for n in nodos}

    def caminos(i):
        n = por_id[i]
        if n.tipo == "entrada":
            return [()]
        return [(n.tipo,) + c for x in n.entradas for c in caminos(x)]
    return [c for s in salidas for c in caminos(s)]


REDES = ([("rizado", n, R.red_rizado(n)) for n in (1, 2, 3, 5, 8)]
         + [("cla", (n, k), R.red_cla_bloques(n, k)) for n, k in ((4, 1), (4, 2), (8, 4), (12, 3), (16, 4))]
         + [("prefijo", n, R.red_prefijo(n)) for n in (1, 2, 4, 8, 16)]
         + [("divisor", n, R.red_divisor(n)) for n in (1, 2, 3, 4, 5)]
         + [("fila", n, R.red_fila_divisor(n)) for n in (1, 3, 4)])


@pytest.mark.parametrize("nombre, n, red", REDES, ids=[f"{a}-{b}" for a, b, _ in REDES])
def test_sta_simbolico_contra_caminos(nombre, n, red):
    nodos, salidas = red
    t, _ = R.sta(nodos, salidas)
    rng = random.Random(str(n) + nombre)
    for _ in range(200):
        vals = {k: Fraction(rng.randint(0, 1000), rng.randint(1, 7)) for k in NOMBRES}
        assert t.valor(**vals) == _caminos_max(nodos, salidas, vals)
    # y en las redes pequeñas, contra la enumeración de verdad de todos los caminos
    if len(nodos) < 60:
        cams = _todos_los_caminos(nodos, salidas)
        for _ in range(50):
            vals = {k: Fraction(rng.randint(0, 50)) for k in NOMBRES}
            esp = max(sum(vals[R.TIPOS[x]] for x in c) for c in cams)
            assert t.valor(**vals) == esp


def test_formulas_cerradas_de_las_redes():
    for n in (1, 2, 7, 64):
        assert R.sta(*R.red_rizado(n))[0].coeficientes == {"t_FA": n}
    for n in (1, 2, 4, 8, 16, 64):
        k = n.bit_length() - 1
        assert R.sta(*R.red_prefijo(n))[0].coeficientes == {"t_puerta": 2 + 2 * k}
        assert R.en_puertas(R.formula_prefijo(n), 4).coeficientes == {"t_puerta": 2 + 2 * k}
    for n in (1, 2, 3, 4, 8):
        assert R.por_etapas(*R.red_fila_divisor(n), n).coeficientes == {"t_FA": n * n, "t_MUX": n}
        # el camino exacto no es mayor que el modelo por filas (cota) y, con n > 1, es menor
        exacto = R.sta(*R.red_divisor(n))[0].coeficientes
        assert exacto["t_MUX"] == n and exacto["t_FA"] == n + (n - 1) ** 2


def test_cla_depende_de_los_valores_y_cuando_la_ecuacion_del_libro_acota():
    t, _ = R.sta(*R.red_cla_bloques(64, 4))
    assert not t.cerrado                       # max(38·tp, 4·tFA + 36·tp)
    with pytest.raises(ValidationError, match="depende de los valores"):
        _ = t.coeficientes
    rng = random.Random(5)
    f = R.en_puertas(R.formula_cla(64, 4), 4)
    for _ in range(300):
        v = {"t_puerta": Fraction(rng.randint(0, 500)), "t_FA": Fraction(rng.randint(0, 2000))}
        # estructura: max(38·tp, 4·tFA + 36·tp); libro: 4·tFA + 37·tp. El libro es cota
        # si y solo si 4·tFA ≥ tp (si no, manda el camino al acarreo de salida, que no cuenta)
        assert (t.valor(**v) <= f.valor(**v)) == (4 * v["t_FA"] >= v["t_puerta"])


def test_retardo_algebra():
    a = R.Retardo.de(x=1, y=2)
    b = R.Retardo.de(x=2, y=1)
    m = a.max(b)
    assert not m.cerrado and m.valor(x=1, y=0) == 2 and m.valor(x=0, y=1) == 2
    assert a.max(R.Retardo.de(x=1, y=1)).cerrado          # dominado: se poda
    assert a.mas(b).coeficientes == {"x": 3, "y": 3}
    assert R.Retardo.cero().texto() == "0"
    with pytest.raises(ValidationError, match="falta el valor"):
        a.valor(x=1)
    with pytest.raises(ValidationError, match="negativo"):
        a.valor(x=-1, y=0)


@pytest.mark.parametrize("malo", [
    lambda: R.red_rizado(0), lambda: R.red_rizado(True), lambda: R.red_cla_bloques(8, 3),
    lambda: R.red_prefijo(6), lambda: R.formula_cla(8, 5), lambda: R.formula_prefijo(12),
    lambda: R.por_etapas(*R.red_fila_divisor(2), 0),
    lambda: R.sta([R.Nodo("x", "puerta", ("y",))], ["x"]),
    lambda: R.sta([R.Nodo("x", "rara", ())], ["x"]),
    lambda: R.sta([R.Nodo("x", "entrada", ())], ["z"]),
])
def test_entradas_invalidas(malo):
    with pytest.raises(ValidationError, match="INVALID_RETARDO"):
        malo()


# --- camino crítico de los componentes contra el motor de eventos (DL-5) --------------------

def _asentamiento(c, antes: dict, despues: dict) -> dict[str, Decimal]:
    """Último instante en que cambia cada bit de salida con retardo 1 por puerta, al pasar
    las entradas de ``antes`` a ``despues`` en t = 1000 (con tiempo para asentarse)."""
    from academic_core.domain.digital.digital2.motor import Simulador
    from academic_core.domain.digital.digital2.puente import desde_plano
    el = {k: dict(v) for k, v in c.elements.items()}
    for pin in c.entradas:
        for k, i in enumerate(c.bits(pin.nombre)):
            st = "".join("H" if (x[pin.nombre] >> k) & 1 else "L" for x in (antes, despues))
            el[i] = {"type": "INPUT", "mode": "pattern", "start": 0, "step": 1000, "states": st}
    circ, alias = desde_plano(el, c.wires, retardo=1)
    traza = Simulador(circ).ejecutar(Decimal(3000))
    out = {}
    for pin in c.salidas:
        for i in c.bits(pin.nombre):
            cambios = [t for t, _v in traza.cambios.get(alias[i], ()) if t > 1000]
            out[i] = (max(cambios) - 1000) if cambios else Decimal(0)
    return out


@pytest.mark.parametrize("n", [2, 4, 8])
def test_camino_critico_del_rizado_contra_eventos(n):
    c = M.sumador_rizado(n)
    cota, camino = R.camino_critico(c)
    assert cota == 2 * n + 1 and camino[-1] == "Cout"
    # B pasa de 0 a todo unos con A = 0 y Cin = 1: el acarreo recorre toda la cadena
    t = _asentamiento(c, {"A": 0, "B": 0, "Cin": 1}, {"A": 0, "B": (1 << n) - 1, "Cin": 1})
    assert max(t.values()) == cota
    rng = random.Random(n)
    for _ in range(40):
        x = {"A": rng.randrange(1 << n), "B": rng.randrange(1 << n), "Cin": rng.randrange(2)}
        y = {"A": rng.randrange(1 << n), "B": rng.randrange(1 << n), "Cin": rng.randrange(2)}
        assert max(_asentamiento(c, x, y).values()) <= cota


@pytest.mark.parametrize("c", [M.sumador_cla(8, 4), M.sumador_prefijo(8), M.alu(4),
                               M.multiplicador(3), M.divisor(3)], ids=lambda c: c.tipo)
def test_ningun_cambio_pasa_de_la_cota(c):
    cota, _ = R.camino_critico(c)
    rng = random.Random(11)
    for _ in range(25):
        x = {p.nombre: rng.randrange(1 << p.anchura) for p in c.entradas}
        y = {p.nombre: rng.randrange(1 << p.anchura) for p in c.entradas}
        assert max(_asentamiento(c, x, y).values()) <= cota


def test_el_cla_y_el_prefijo_tienen_menos_camino_que_el_rizado():
    r = R.camino_critico(M.sumador_rizado(32))[0]
    assert R.camino_critico(M.sumador_cla(32, 4, 2))[0] < R.camino_critico(M.sumador_cla(32, 4))[0] < r
    assert R.camino_critico(M.sumador_prefijo(32))[0] < r


def test_camino_critico_por_tipo():
    c = M.sumador_rizado(4)
    t1, _ = R.camino_critico(c, {"XOR": 3, "AND": 1, "OR": 1})
    t2, _ = R.camino_critico(c, comun=1)
    assert t1 > t2
    with pytest.raises(ValidationError):
        R.camino_critico(c, {"AND": -1})


@pytest.mark.parametrize("nombre, n, red", REDES, ids=[f"{a}-{b}" for a, b, _ in REDES])
def test_segmentado_contra_sta_y_contra_caminos(nombre, n, red):
    """Con todo en una etapa, el ciclo es el de ``sta``; con etapas al azar (respetando el
    orden), cada etapa es el camino más largo que no cruza un registro, contado aparte."""
    nodos, salidas = red
    bloques = [x for x in nodos if x.tipo != "entrada"]
    t, _ = R.sta(nodos, salidas)
    una = R.etapas(nodos, salidas, {x.id: 0 for x in bloques})
    rng = random.Random(nombre + str(n))
    vals = {k: Fraction(rng.randint(1, 50)) for k in NOMBRES}
    assert una[0].valor(**vals) == t.valor(**vals)
    # etapas al azar: etapa de un bloque ≥ la de sus entradas
    et = {}
    for x in bloques:
        base = max((et.get(i, 0) for i in x.entradas), default=0)
        et[x.id] = base + rng.randint(0, 1)
    obt = R.etapas(nodos, salidas, et)
    por_id = {x.id: x for x in nodos}
    memo = {}

    def largo(i, k):                        # camino más largo que acaba en i dentro de k
        if (i, k) not in memo:
            x = por_id[i]
            dentro = [largo(j, k) for j in x.entradas if et.get(j) == k]
            memo[(i, k)] = max(dentro, default=Fraction(0)) + vals[R.TIPOS[x.tipo]]
        return memo[(i, k)]
    for k, r in enumerate(obt):
        esp = max((largo(x.id, k) for x in bloques if et[x.id] == k), default=Fraction(0))
        assert r.valor(**vals) == esp


def test_segmentado_entradas_invalidas():
    nodos, salidas = R.red_rizado(2)
    et = {x.id: 0 for x in nodos if x.tipo != "entrada"}
    with pytest.raises(ValidationError, match="sin etapa"):
        R.etapas(nodos, salidas, {})
    with pytest.raises(ValidationError, match="de la etapa"):
        R.etapas(nodos, salidas, {**et, "s0": 0, "c1": 1, "s1": 0})
    with pytest.raises(ValidationError, match="negativo"):
        R.ciclo_segmentado(nodos, salidas, et, -1, t_FA=1)
