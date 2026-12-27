# SPDX-License-Identifier: MIT
"""Estado de los condensadores y las bobinas justo después de un salto (t = 0⁺).

El motor arranca cambiando cada condensador por una fuente de tensión y cada bobina por una de corriente. Con dos
condensadores en paralelo, o uno sobre una fuente, eso es un bucle de fuentes: o sobra una ecuación o se contradicen.
Aquí se decide, con fracciones:

* si las tensiones ya cuadran, la de los condensadores que cierran bucle se deduce de las demás y no se impone;
* si no cuadran (la fuente se enciende con el condensador descargado), la carga se reparte en el acto: en cada grupo de
  nodos unidos por fuentes la carga total no cambia, y las tensiones quedan como manda la malla.

Lo mismo con las bobinas en serie, o con una fuente de corriente, cambiando carga por flujo.

Donde un salto dependería de un amplificador ideal, de una fuente dependiente o de bobinas acopladas no se toca nada:
el motor dirá que no puede, como antes."""

from __future__ import annotations

from collections.abc import Hashable
from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit

_PIN = {"V": ("+", "-"), "E": ("+", "-"), "H": ("+", "-"), "I": ("+", "-"), "G": ("+", "-"), "F": ("+", "-")}


class _Union:
    """Conjuntos de nodos, con la tensión de cada uno respecto al que lo representa (None si no se sabe)."""

    def __init__(self):
        self.padre: dict = {}
        self.salto: dict = {}

    def raiz(self, a: Hashable) -> tuple:
        self.padre.setdefault(a, a)
        self.salto.setdefault(a, Fraction(0))
        v: Fraction | None = Fraction(0)
        while self.padre[a] != a:
            v = None if v is None or self.salto[a] is None else v + self.salto[a]
            a = self.padre[a]
        return a, v

    def une(self, a: Hashable, b: Hashable, v: Fraction | None) -> bool:
        """``v(a) − v(b) = v``. Devuelve False si ya estaban unidos."""
        (ra, va), (rb, vb) = self.raiz(a), self.raiz(b)
        if ra == rb:
            return False
        self.padre[ra] = rb                                   # v(ra) = v(a) − va = v(b) + v − va = v(rb) + vb + v − va
        self.salto[ra] = None if None in (v, va, vb) else vb + v - va
        return True


def _resuelve(a: list, b: list) -> list | None:
    n = len(a)
    m = [[*fila, x] for fila, x in zip(a, b, strict=True)]
    for k in range(n):
        p = next((i for i in range(k, n) if m[i][k]), None)
        if p is None:
            return None
        m[k], m[p] = m[p], m[k]
        m[k] = [x / m[k][k] for x in m[k]]
        for i in range(n):
            if i != k and m[i][k]:
                f = m[i][k]
                m[i] = [x - f * y for x, y in zip(m[i], m[k], strict=True)]
    return [fila[-1] for fila in m]


def _decimal(x: Fraction) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return Decimal(x.numerator) / Decimal(x.denominator)


def _islas(aristas: list) -> list:
    """Las aristas ``(ref, a, b, …)``, por trozos conexos."""
    u = _Union()
    for arista in aristas:
        u.une(arista[1], arista[2], None)
    out: dict = {}
    for arista in aristas:
        out.setdefault(u.raiz(arista[1])[0], []).append(arista)
    return list(out.values())


def _potenciales(isla: list, entra: dict) -> dict | None:
    """Potencial de cada grupo con ``Σ peso·(p_a − p_b) = entra`` en todos: el primero, a cero."""
    grupos = list(dict.fromkeys(g for x in isla for g in x[1:3]))
    if sum(entra.values(), Fraction(0)):
        return None
    k = {g: i for i, g in enumerate(grupos[1:])}
    m = [[Fraction(0)] * len(k) for _ in k]
    for _ref, a, b, peso, *_ in isla:
        for p, q in ((a, b), (b, a)):
            if p in k:
                m[k[p]][k[p]] += peso
                if q in k:
                    m[k[p]][k[q]] -= peso
    x = _resuelve(m, [entra.get(g, Fraction(0)) for g in k])
    return None if x is None else {grupos[0]: Fraction(0), **{g: x[i] for g, i in k.items()}}


def _valor(c) -> Fraction:
    return Fraction(c.value.to_base())


def _condensadores(circuito: Circuit, estado: dict, fuentes: dict) -> tuple[dict, set]:
    """Tensiones nuevas y condensadores cuya tensión no hay que imponer."""
    u = _Union()
    for c in circuito.components:
        t = c.type.upper()
        if t in ("V", "E", "H"):
            u.une(c.pins["+"], c.pins["-"], fuentes[c.ref.upper()] if t == "V" else None)
    blandos = {u.raiz(n)[0] for c in circuito.components if c.type.upper() == "O" for n in c.pins.values()}
    nuevo, sobra, aristas = {}, set(), []
    for c in circuito.components:
        ref = c.ref.upper()
        if c.type.upper() != "C" or ref not in estado:
            continue
        (a, va), (b, vb) = u.raiz(c.pins["1"]), u.raiz(c.pins["2"])
        dentro = None if va is None or vb is None else va - vb
        if a == b:                                           # sobre fuentes: la tensión la ponen ellas
            sobra.add(ref)
            if dentro is not None:
                nuevo[ref] = dentro
            continue
        aristas.append((ref, a, b, _valor(c), estado[ref], dentro))
    for isla in _islas(aristas):
        arbol, cierran, cuadra = _Union(), [], True
        for ref, a, b, _peso, v, dentro in isla:
            salto = None if dentro is None else v - dentro     # potencial del grupo a menos el del b
            if not arbol.une(a, b, salto):
                cierran.append(ref)
                va, vb = arbol.raiz(a)[1], arbol.raiz(b)[1]
                cuadra = cuadra and None not in (va, vb, salto) and va - vb == salto
        if not cierran:
            continue
        if not cuadra:
            if any(x[5] is None for x in isla) or any(g in blandos for x in isla for g in x[1:3]):
                continue
            entra: dict = {}
            for _ref, a, b, peso, v, dentro in isla:
                entra[a] = entra.get(a, Fraction(0)) + peso * (v - dentro)
                entra[b] = entra.get(b, Fraction(0)) - peso * (v - dentro)
            p = _potenciales(isla, entra)
            if p is None:
                continue
            nuevo |= {ref: p[a] - p[b] + dentro for ref, a, b, _peso, _v, dentro in isla}
        sobra |= set(cierran)
    return nuevo, sobra


def _bobinas(circuito: Circuit, estado: dict, fuentes: dict) -> tuple[dict, set]:
    """Corrientes nuevas y bobinas cuya corriente sale de las demás."""
    u = _Union()
    corrientes, acopladas = [], set()
    for c in circuito.components:
        t, ref = c.type.upper(), c.ref.upper()
        if t in ("I", "G", "F"):
            corrientes.append((c.pins["-"], c.pins["+"], fuentes.get(ref) if t == "I" else None))   # entra en «+»
        elif t == "L" and ref in estado:
            continue
        elif t == "K":
            acopladas |= {str(x).upper() for x in (c.parameters or {}).values()} | {str(x).upper() for x in c.pins.values()}
        elif t == "O":
            u.une(c.pins["o"], "0", None)
        else:
            patas = list(c.pins.values())
            for q in patas[1:]:
                u.une(patas[0], q, None)
    aristas = []
    for c in circuito.components:
        ref = c.ref.upper()
        if c.type.upper() == "L" and ref in estado:
            a, b = u.raiz(c.pins["1"])[0], u.raiz(c.pins["2"])[0]
            if a != b:
                aristas.append((ref, a, b, 1 / _valor(c), estado[ref]))
    nuevo, sobra = {}, set()
    for isla in _islas(aristas):
        grupos = {g for x in isla for g in x[1:3]}
        falta: dict = {g: Fraction(0) for g in grupos}         # lo que entra en cada grupo sin contar cómo cambian las bobinas
        for _ref, a, b, _peso, i in isla:
            falta[a] -= i
            falta[b] += i
        sabido = True
        for a, b, i in corrientes:
            a, b = u.raiz(a)[0], u.raiz(b)[0]
            if a != b and (a in grupos or b in grupos):
                if i is None or not (a in grupos and b in grupos):
                    sabido = False
                    break
                falta[a] -= i
                falta[b] += i
        if not sabido:
            continue
        if any(falta.values()):
            if any(x[0] in acopladas for x in isla):
                continue
            p = _potenciales(isla, falta)
            if p is None:
                continue
            nuevo |= {ref: i + peso * (p[a] - p[b]) for ref, a, b, peso, i in isla}
        arbol = _Union()
        sobra |= {ref for ref, a, b, *_ in isla if arbol.une(a, b, None)}
    return nuevo, sobra


def arranque(circuito: Circuit, estado: dict, fuentes: dict) -> tuple[dict, dict]:
    """``(lo que hay que imponer, los saltos)``: ``saltos`` da, de cada pieza que cambia de golpe, su valor de antes y de después.

    ``estado``: tensión de los condensadores y corriente de las bobinas por referencia. ``fuentes``: valor de cada V e I
    en ese instante."""
    antes = {k: Fraction(v) for k, v in estado.items() if isinstance(v, Decimal)}
    valores = {k: Fraction(v) for k, v in fuentes.items()}
    impuesto, saltos = dict(estado), {}
    for parte in (_condensadores, _bobinas):
        nuevo, sobra = parte(circuito, antes, valores)
        for ref, v in nuevo.items():
            if abs(v - antes[ref]) > Fraction(1, 10**12) * max(abs(v), abs(antes[ref])):
                saltos[ref] = (estado[ref], _decimal(v))
                impuesto[ref] = saltos[ref][1]
        for ref in sobra:
            impuesto.pop(ref)
    return impuesto, saltos
