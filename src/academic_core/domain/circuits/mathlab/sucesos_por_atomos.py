# SPDX-License-Identifier: MIT
"""Probabilidades de dos a cuatro sucesos a partir de los datos que haya, sin elegir fórmula.

Con los sucesos A, B y C hay ocho casos que no se pisan (los «átomos»: A y B sin C, solo A…). Cada dato es una ecuación de primer
grado en sus probabilidades: ``P(A∪B) = 0,7`` suma átomos, y ``P(A|C) = 0,6`` es ``P(A∩C) − 0,6·P(C) = 0``. Lo que se pide se sabe
solo si es combinación de esas ecuaciones; si no lo es, faltan datos y se dice. También se comprueba que exista algún reparto con
todos los átomos ≥ 0: si no, los datos se contradicen.
"""

from __future__ import annotations

import re
from fractions import Fraction
from functools import reduce

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.trace import Trace

Fila = list[Fraction]
Suceso = frozenset[int]
MAX_SUCESOS = 4


def _error(mensaje: str) -> Exception:
    return C.error("BAD_INPUT", mensaje)


class Atomos:
    """Los datos como ecuaciones sobre los átomos, reducidas a medida que llegan."""

    def __init__(self, nombres: tuple[str, ...]) -> None:
        if not 1 <= len(nombres) <= MAX_SUCESOS:
            raise _error(f"se admiten de uno a {MAX_SUCESOS} sucesos")
        self.nombres = nombres
        self.n = 1 << len(nombres)
        self.total: Suceso = frozenset(range(self.n))
        self.filas: list[Fila] = []
        self.exige([Fraction(1)] * self.n, Fraction(1), "la suma de todo")

    # -- sucesos
    def suceso(self, texto: str) -> Suceso:
        """«A ∩ (B ∪ no C)», «A − B»: el conjunto de átomos."""
        t = re.sub(r"\b(?:no|not)\b\s*|[¬~]", "¬", texto.strip())
        t = re.sub(r"([A-Za-z])\s*(?:[′'ᶜ\u0304\u0305]|\^c\b)", r"¬\1", t)
        t = t.replace("&", "∩").replace("∧", "∩").replace("∨", "∪").replace("−", "-").replace("\\", "-")
        t = re.sub(r"\s+(?:y|e)\s+", "∩", re.sub(r"\s+(?:o|u)\s+", "∪", t))
        piezas = re.findall(r"[A-Za-z]|[∩∪()¬-]|\S", t)
        i = 0

        def union() -> Suceso:
            nonlocal i
            s = corte()
            while i < len(piezas) and piezas[i] in "∪-":
                signo = piezas[i]
                i += 1
                otro = corte()
                s = s | otro if signo == "∪" else s - otro
            return s

        def corte() -> Suceso:
            nonlocal i
            s = pieza()
            while i < len(piezas) and piezas[i] == "∩":
                i += 1
                s &= pieza()
            return s

        def pieza() -> Suceso:
            nonlocal i
            if i >= len(piezas):
                raise _error(f"el suceso «{texto}» está a medias")
            p = piezas[i]
            i += 1
            if p == "¬":
                return self.total - pieza()
            if p == "(":
                s = union()
                if i >= len(piezas) or piezas[i] != ")":
                    raise _error(f"falta un paréntesis en «{texto}»")
                i += 1
                return s
            if p.upper() not in self.nombres:
                raise _error(f"no se entiende «{p}» en el suceso «{texto}»")
            k = self.nombres.index(p.upper())
            return frozenset(a for a in self.total if a >> k & 1)

        s = union()
        if i != len(piezas):
            raise _error(f"no se entiende el suceso «{texto}»")
        return s

    def fila(self, s: Suceso) -> Fila:
        return [Fraction(int(a in s)) for a in range(self.n)]

    # -- ecuaciones
    def _reduce(self, f: Fila) -> Fila:
        f = list(f)
        for g in self.filas:
            k = next(i for i, v in enumerate(g) if v)
            if f[k]:
                q = f[k]
                f = [a - q * b for a, b in zip(f, g)]
        return f

    def exige(self, coefs: Fila, valor: Fraction, que: str) -> None:
        f = self._reduce([*coefs, valor])
        k = next((i for i in range(self.n) if f[i]), None)
        if k is None:
            if f[-1]:
                raise _error(f"los datos se contradicen: {que} no cuadra con lo anterior")
            return
        f = [v / f[k] for v in f]
        self.filas = [[a - g[k] * b for a, b in zip(g, f)] for g in self.filas] + [f]
        self.filas.sort(key=lambda g: next(i for i, v in enumerate(g) if v))

    def valor(self, s: Suceso) -> Fraction | None:
        """P(s) si los datos la fijan."""
        f = self._reduce([*self.fila(s), Fraction(0)])
        return None if any(f[:-1]) else -f[-1]

    def condicionada(self, s: Suceso, dado: Suceso) -> Fraction | None:
        a, b = self.valor(s & dado), self.valor(dado)
        return None if a is None or b is None or b == 0 else a / b

    def posible(self) -> bool:
        """Si hay algún reparto con todos los átomos ≥ 0 (primera fase del símplex, con la regla de Bland)."""
        m, n = len(self.filas), self.n
        tabla = [[*(row if row[-1] >= 0 else [-v for v in row])] for row in self.filas]
        tabla = [[*row[:-1], *(Fraction(int(i == j)) for j in range(m)), row[-1]] for i, row in enumerate(tabla)]
        base = [n + i for i in range(m)]
        coste = [-sum((row[j] for row in tabla), Fraction(0)) for j in range(n)] + [Fraction(0)] * m + [-sum((row[-1] for row in tabla), Fraction(0))]
        while (entra := next((j for j in range(n + m) if coste[j] < 0), None)) is not None:
            opciones = [(row[-1] / row[entra], base[i], i) for i, row in enumerate(tabla) if row[entra] > 0]
            if not opciones:
                break
            _q, _b, sale = min(opciones)
            p = tabla[sale][entra]
            tabla[sale] = [v / p for v in tabla[sale]]
            for i, row in enumerate(tabla):
                if i != sale and row[entra]:
                    q = row[entra]
                    tabla[i] = [a - q * b for a, b in zip(row, tabla[sale])]
            q = coste[entra]
            coste = [a - q * b for a, b in zip(coste, tabla[sale])]
            base[sale] = entra
        return coste[-1] == 0


_P = re.compile(r"[Pp]\s*\(((?:[^()]|\([^()]*\))*)\)")


def _partido(dentro: str) -> tuple[str, str]:
    a, _s, b = dentro.replace("∣", "|").replace("/", "|").partition("|")
    return a, b


def _numero(t: str) -> Fraction:
    t = t.strip()
    pc = t.endswith("%")
    try:
        v = Fraction(*map(Fraction, t.rstrip("% ").replace(",", ".").split("/"))) if t.count("/") <= 1 else None
    except (ValueError, ZeroDivisionError):
        v = None
    if v is None:
        raise _error(f"«{t}» no es un número")
    return v / 100 if pc else v


def _exige_condicionada(m: Atomos, s: Suceso, dado: Suceso | None, v: Fraction, texto: str) -> None:
    if not 0 <= v <= 1:
        raise _error(f"{texto}: una probabilidad está entre 0 y 1")
    if dado is None:
        m.exige(m.fila(s), v, texto)
    else:
        m.exige([a - v * b for a, b in zip(m.fila(s & dado), m.fila(dado))], Fraction(0), texto)


def _producto(m: Atomos, texto: str) -> Fraction | None:
    """El valor de «P(A|C)·P(B|C)» si ya se sabe cada factor."""
    if _P.sub("", texto).strip(" ·*×"):
        raise _error(f"no se entiende «{texto.strip()}»")
    vals = []
    for f in _P.finditer(texto):
        a, b = _partido(f[1])
        vals.append(m.condicionada(m.suceso(a), m.suceso(b)) if b else m.valor(m.suceso(a)))
    return None if None in vals or not vals else reduce(lambda p, q: p * q, vals)


def independientes(m: Atomos, grupo: list[Suceso]) -> bool | None:
    """Mutuamente independientes: cada producto de dos o más tiene que coincidir."""
    claro = True
    for mascara in range(1, 1 << len(grupo)):
        parte = [s for i, s in enumerate(grupo) if mascara >> i & 1]
        if len(parte) < 2:
            continue
        junto, sueltos = m.valor(reduce(lambda a, b: a & b, parte)), [m.valor(s) for s in parte]
        if junto is None or None in sueltos:
            claro = False
        elif junto != reduce(lambda a, b: a * b, sueltos):
            return False
    return True if claro else None


def resuelve(datos: list[str], pide: list[str], trace: Trace) -> dict[str, str]:
    """``datos``: «P(A) = 0,4», «P(A∩B|C) = P(A|C)·P(B|C)», «A y B independientes»; ``pide``: «A|C», «independientes A, B»."""
    letras = sorted({c.upper() for t in datos + pide for d in ([f[1] for f in _P.finditer(t)] or [re.sub(r"\b(?:independientes|incompatibles|no|not|y|e|o|u)\b", " ", t)]) for c in re.findall(r"(?<![a-z])[A-Za-z](?![a-z])", re.sub(r"\b(?:no|not|y|e|o|u)\b", " ", d))})
    m = Atomos(tuple(letras))
    trace.metodo("sucesos.atomos", f"Se parte todo en los {m.n} casos que no se pisan de {', '.join(letras)}; cada dato es una ecuación de primer grado en sus probabilidades",
                 why="así no hay que elegir fórmula: probabilidad total, Bayes y la de la unión salen de las mismas ecuaciones")
    pendientes: list[tuple[str, object]] = []
    for t in datos:
        if "=" in t:
            izq, der = (x.strip() for x in t.split("=", 1))
            f = _P.fullmatch(izq)
            if not f:
                raise _error(f"no se entiende el dato «{t}»")
            a, b = _partido(f[1])
            s, dado = m.suceso(a), m.suceso(b) if b else None
            if _P.search(der):
                pendientes.append((t, (s, dado, der)))
            else:
                _exige_condicionada(m, s, dado, _numero(der), t)
                trace.regla("sucesos.dato", f"Dato: {t}")
        elif g := re.fullmatch(r"(.+?)\s+(independientes|incompatibles|disjuntos)", t.strip()):
            grupo = [m.suceso(x) for x in re.split(r"\s*,\s*|\s+[ye]\s+", g[1])]
            if g[2] == "independientes":
                for mascara in range(1, 1 << len(grupo)):
                    parte = [s for i, s in enumerate(grupo) if mascara >> i & 1]
                    if len(parte) > 1:
                        pendientes.append((t, (reduce(lambda x, y: x & y, parte), None, parte)))
            else:
                for i, s in enumerate(grupo):
                    for q in grupo[i + 1:]:
                        m.exige(m.fila(s & q), Fraction(0), t)
                trace.regla("sucesos.dato", f"Dato: {t}: no pueden pasar a la vez")
        else:
            raise _error(f"no se entiende el dato «{t}»")
    avanza = True
    while pendientes and avanza:
        avanza = False
        for item in list(pendientes):
            t, (s, dado, der) = item                           # type: ignore[misc]
            if isinstance(der, str):
                v = _producto(m, der)
            else:
                sueltos = [m.valor(x) for x in der]
                v = None if None in sueltos else reduce(lambda x, y: x * y, sueltos)
            if v is not None:
                _exige_condicionada(m, s, dado, v, t)
                trace.regla("sucesos.producto", f"Dato: {t}; ese producto vale {v}")
                pendientes.remove(item)
                avanza = True
    if not m.posible():
        raise _error("los datos se contradicen: alguna probabilidad saldría negativa")
    out: dict[str, str] = {}
    for q in pide:
        if g := re.fullmatch(r"(?:¿?\s*)independientes\??\s*(.*)", q.strip()):
            nombres = [x for x in re.split(r"\s*,\s*|\s+[ye]\s+", g[1]) if x] or letras[:2]
            r = independientes(m, [m.suceso(x) for x in nombres])
            if r is None:
                raise _error("con esos datos no se sabe si son independientes" + _pendiente(pendientes))
            if len(nombres) == 2:
                a, b = (m.suceso(x) for x in nombres)
                va, vb, vab = m.valor(a), m.valor(b), m.valor(a & b)
                out["¿Independientes?"] = f"{'sí' if r else 'no'}: P({nombres[0]})·P({nombres[1]}) = {va * vb}, y P({nombres[0]}∩{nombres[1]}) = {vab}"   # type: ignore[operator]
                trace.regla("sucesos.independientes", f"P({nombres[0]}∩{nombres[1]}) = {vab}; el producto P({nombres[0]})·P({nombres[1]}) = {va * vb}")   # type: ignore[operator]
            else:
                out["¿Independientes?"] = "sí" if r else "no: algún producto no coincide"
            continue
        a, b = _partido(q)
        s = m.suceso(a)
        if b:
            dado = m.suceso(b)
            arriba, abajo = m.valor(s & dado), m.valor(dado)
            if abajo == 0:
                raise _error(f"P({b.strip()}) = 0: no se puede condicionar a algo que no pasa")
            if arriba is None or abajo is None:
                raise _error(f"faltan datos para P({q.strip()})" + _pendiente(pendientes))
            trace.regla("sucesos.condicionada", f"P({q.strip()}) = P({a.strip()} ∩ {b.strip()})/P({b.strip()}) = ({arriba})/({abajo})")
            v = arriba / abajo
        else:
            v = m.valor(s)
            if v is None:
                raise _error(f"faltan datos para P({q.strip()})" + _pendiente(pendientes))
            trace.regla("sucesos.suma", f"P({q.strip()}) = {v}, sumando sus casos")
        decimal = f"{float(v):.6g}".replace(".", ",")
        out[f"P({q.strip()})"] = str(v) if v.denominator == 1 else f"{v} = {decimal}" if _exacto(v) else f"{v} ≈ {decimal}"
    return out


def _exacto(v: Fraction) -> bool:
    return Fraction(f"{float(v):.6g}") == v


def _pendiente(p: list) -> str:
    return f"; no se ha podido usar «{p[0][0]}», porque no se sabe cuánto vale su producto" if p else ""


__all__ = ["Atomos", "independientes", "resuelve"]
