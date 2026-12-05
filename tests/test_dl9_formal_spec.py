# SPDX-License-Identifier: MIT
"""DL-9: la **especificación** de la prueba formal, contrastada con otra escrita aparte.

Los cuatro demostradores (BDD del repositorio, segundo BDD, SAT de sympy, CDCL) comparten la
especificación por palabras de ``test_dl9_formal._spec``: un error en ella no lo vería
ninguno. Aquí esa especificación se **evalúa en puntos concretos** con :class:`Punto` (la
misma interfaz que el BDD, sobre bits 0/1) en las 3000 instancias de la prueba, poniendo en
las salidas (y en el siguiente estado de cada biestable) lo que dice un **modelo entero
independiente**: la especificación de ``test_dl9_msi._spec`` (escrita con aritmética de
Python, no con palabras de bits) para los combinacionales, y modelos de siguiente estado
escritos aquí para los secuenciales. Cada par (obtenido, esperado) de la especificación
tiene que cumplirse; las especificaciones que son relaciones (sumador/restador, Gray →
binario) se comprueban así también.

Control negativo: cambiar un bit de lo que dice el modelo tiene que romper algún par (si no,
la comprobación no estaría mirando esa salida).

Límite: son puntos (frontera y aleatorios con semilla fija), no todo el dominio; demuestra
que las dos especificaciones coinciden en esos puntos, no en general. Lo que sí queda
cubierto es el error grueso de especificación (una salida o un caso mal escritos).
"""

from __future__ import annotations

import random

import pytest
import test_dl9_formal as F
import test_dl9_msi as T


class Punto:
    """La interfaz del gestor de BDD que usa la prueba, sobre bits concretos."""

    def __init__(self, bits):
        self.bits = bits

    def var(self, nombre):
        return self.bits[nombre]

    def no(self, a):
        return 1 - a

    def y(self, a, b):
        return a & b

    def o(self, a, b):
        return a | b

    def xor(self, a, b):
        return a ^ b

    def ite(self, c, a, b):
        return a if c else b

    def nodos(self):
        return 0


def _src(c):
    return {(d, q): s for s, d, q in c.wires}


def _flops_en_orden(c):
    """Biestables de SCAN/COUNT/COUNTLD en el orden de los bits de Q."""
    src = _src(c)
    return [src[(o, 0)] for o in c.bits("Q")]


def _modelo(c, x, estado):
    """(salidas {pin: entero}, siguiente estado {biestable: bit}) según el modelo entero."""
    t, p = c.tipo, c.parametros
    if t == "SEXT":
        a, n, mm = x["A"], p["n"], p["m"]
        ext = ((1 << mm) - (1 << n)) if (p["signo"] and a >> (n - 1) & 1) else 0
        return {"Y": a | ext}, {}
    if t in ("SCAN", "COUNT", "COUNTLD"):
        n = p["n"]
        qs = _flops_en_orden(c)
        q = sum(estado[f] << k for k, f in enumerate(qs))
        if t == "SCAN":
            sig = x["D"] if x["TEST"] else ((q << 1) | x["SIN"]) & ((1 << n) - 1)
            sal = {"Q": q, "SOUT": q >> (n - 1) & 1}
        elif t == "COUNT":
            sig = 0 if x["RESET"] else (q + (1 if x["UP"] else -1)) % (1 << n)
            sal = {"Q": q}
        else:
            sig = 0 if x["RESET"] else (x["D"] if x["CARGA"] else (q + p["paso"]) % (1 << n))
            sal = {"Q": q}
        return sal, {f: sig >> k & 1 for k, f in enumerate(qs)}
    if t in ("RAM", "REGFILE"):
        mem = c.programa["memoria"]
        pal = [0 if fila is None else sum(estado[f] << j for j, f in enumerate(fila))
               for fila in mem]
        if t == "RAM":
            dir_esc, din, we, sal = x["A"], x["DIN"], x["WE"], {"DOUT": pal[x["A"]]}
        else:
            dir_esc, din, we = x["WA"], x["WD"], x["WE"]
            sal = {"RD1": pal[x["RA1"]], "RD2": pal[x["RA2"]]}
        sig = {}
        for i, fila in enumerate(mem):
            if fila is None:
                continue
            nuevo = din if (we and dir_esc == i) else pal[i]
            sig.update({f: nuevo >> j & 1 for j, f in enumerate(fila)})
        return sal, sig
    return T._spec(c, x), {}


def _flops(c):
    if c.tipo in ("SCAN", "COUNT", "COUNTLD"):
        return _flops_en_orden(c)
    if c.tipo in ("RAM", "REGFILE"):
        return [f for fila in c.programa["memoria"] if fila for f in fila]
    return []


def _puntos(c, rng, k):
    pines = [p for p in c.entradas if p.nombre != "CLK"]
    flops = _flops(c)
    out = []
    for extremo in (0, 1):
        x = {p.nombre: ((1 << p.anchura) - 1) * extremo for p in pines}
        out.append((x, dict.fromkeys(flops, extremo)))
    for _ in range(k):
        x = {p.nombre: rng.randrange(1 << p.anchura) for p in pines}
        out.append((x, {f: rng.randrange(2) for f in flops}))
    return out


def _evalua(c, x, estado, sal, sig):
    """¿Cumplen las salidas ``sal`` y el siguiente estado ``sig`` la especificación?"""
    bits = dict(estado)
    for p in c.entradas:
        if p.nombre != "CLK":
            bits.update({b: x[p.nombre] >> k & 1 for k, b in enumerate(c.bits(p.nombre))})
    val = {}
    for p in c.salidas:
        val.update({b: sal[p.nombre] >> k & 1 for k, b in enumerate(c.bits(p.nombre))})
    src = _src(c)
    for f, b in sig.items():
        val[src[(f, 0)]] = b
    m = Punto(bits)
    return all(list(o) == list(e) for o, e in F._spec(c, m, F.V(m), val))


@pytest.mark.parametrize("grupo", sorted(F.GRUPOS))
def test_la_especificacion_formal_cumple_el_modelo_entero(grupo):
    rng = random.Random(grupo)
    malos, sin_control = [], []
    for inst in F.GRUPOS[grupo]:
        c = F._crea(*inst)
        for x, estado in _puntos(c, rng, 60):
            sal, sig = _modelo(c, x, estado)
            if not _evalua(c, x, estado, sal, sig):
                malos.append((inst, x))
                break
            # control negativo: un bit cambiado en una salida o en el siguiente estado
            opciones = [("s", p.nombre, k) for p in c.salidas for k in range(p.anchura)]
            opciones += [("q", f, 0) for f in sig]
            que, nombre, k = rng.choice(opciones)
            if que == "s":
                sal2, sig2 = {**sal, nombre: sal[nombre] ^ (1 << k)}, sig
            else:
                sal2, sig2 = sal, {**sig, nombre: sig[nombre] ^ 1}
            if _evalua(c, x, estado, sal2, sig2):
                sin_control.append((inst, que, nombre, k))
                break
    assert malos == [], f"la especificación formal no cumple el modelo entero: {malos[:3]}"
    assert sin_control == [], f"un bit cambiado no se nota: {sin_control[:3]}"


def test_cubre_todas_las_instancias_y_familias():
    todas = [i for g in F.GRUPOS.values() for i in g]
    assert len(todas) == 3000
    assert {i[0] for i in todas} == {i[0] for i in F._dominio()}


#: Bits de entrada + estado hasta los que el contraste es **exhaustivo** (todos los puntos).
MAX_EXHAUSTIVO = 14


def _bits_totales(c):
    return sum(p.anchura for p in c.entradas if p.nombre != "CLK") + len(_flops(c))


@pytest.mark.parametrize("grupo", sorted(F.GRUPOS))
def test_especificacion_exhaustiva_en_las_instancias_pequenas(grupo):
    """En las instancias con ≤ ``MAX_EXHAUSTIVO`` bits de entrada y estado, la especificación
    formal y el modelo entero coinciden en **todos** los puntos."""
    malos = []
    for inst in F.GRUPOS[grupo]:
        c = F._crea(*inst)
        if _bits_totales(c) > MAX_EXHAUSTIVO:
            continue
        pines = [p for p in c.entradas if p.nombre != "CLK"]
        flops = _flops(c)
        for v in range(1 << _bits_totales(c)):
            x, k = {}, 0
            for p in pines:
                x[p.nombre] = v >> k & ((1 << p.anchura) - 1)
                k += p.anchura
            estado = {f: v >> (k + j) & 1 for j, f in enumerate(flops)}
            if not _evalua(c, x, estado, *_modelo(c, x, estado)):
                malos.append((inst, x, estado))
                break
    assert malos == [], malos[:3]


def test_recuento_exhaustivo():
    n = sum(_bits_totales(F._crea(*i)) <= MAX_EXHAUSTIVO for g in F.GRUPOS.values() for i in g)
    assert n == N_EXHAUSTIVAS


N_EXHAUSTIVAS = 1115
