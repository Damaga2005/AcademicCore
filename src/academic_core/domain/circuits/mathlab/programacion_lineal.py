# SPDX-License-Identifier: MIT
"""Programación lineal con dos incógnitas: la región, sus vértices y dónde una función vale más o menos.

Todo va con fracciones exactas. Cada restricción es un semiplano ``a·x + b·y ≤ c`` (una igualdad son dos). Los vértices son los
cortes de dos bordes que cumplen todas las demás. La región se extiende sin fin si hay una dirección por la que se puede avanzar
siempre; esas direcciones van a lo largo de los bordes, así que basta mirar los bordes.

Que un vértice es el mejor no se da por bueno solo por haber comparado vértices: :func:`certificado` escribe la función como suma
de los bordes que pasan por él, con pesos no negativos, y eso acota la función en TODA la región (dualidad).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

Punto = tuple[Fraction, Fraction]
MAX_RESTRICCIONES = 30
MAX_COLUMNAS = 20000


@dataclass(frozen=True)
class Semiplano:
    """``a·x + b·y ≤ c`` (``<`` si es estricta), y cómo se escribió."""

    a: Fraction
    b: Fraction
    c: Fraction
    estricta: bool
    texto: str

    def holgura(self, p: Punto) -> Fraction:
        return self.c - self.a * p[0] - self.b * p[1]

    def cumple(self, p: Punto) -> bool:
        h = self.holgura(p)
        return h > 0 if self.estricta else h >= 0


@dataclass(frozen=True)
class Region:
    nombres: tuple[str, str]
    planos: tuple[Semiplano, ...]
    vertices: tuple[Punto, ...]                  # en orden, dando la vuelta
    rayos: tuple[Punto, ...]                     # direcciones por las que no se acaba

    @property
    def vacia(self) -> bool:
        """También si solo quedaba el borde y el borde no entra."""
        return not self.vertices or not all(s.cumple(self.dentro()) for s in self.planos)

    def dentro(self) -> Punto:
        n = len(self.vertices)
        return tuple(sum((v[i] for v in self.vertices), Fraction(0)) / n + sum((r[i] for r in self.rayos), Fraction(0)) for i in (0, 1))  # type: ignore[return-value]


def _error(mensaje: str) -> Exception:
    return C.error("BAD_INPUT", mensaje)


def lineal(e: mx.Expr, nombres: tuple[str, str], que: str) -> tuple[Fraction, Fraction, Fraction]:
    """(a, b, k) de ``a·x + b·y + k``; si no es de esa forma, se dice."""
    p = P.as_poly(e)
    claves = {((nombres[0], 1),): 0, ((nombres[1], 1),): 1, (): 2}
    if set(p) - set(claves):
        raise _error(f"{que} tiene que ser de primer grado en {nombres[0]} e {nombres[1]}, con números" if nombres[1] == "y" else f"{que} tiene que ser de primer grado en {nombres[0]} y {nombres[1]}, con números")
    out = [Fraction(0)] * 3
    for k, v in p.items():
        out[claves[k]] = v
    return out[0], out[1], out[2]


def _trozos(texto: str) -> list[str]:
    limpio = texto.replace("≤", "<=").replace("≥", ">=").replace("=<", "<=").replace("=>", ">=").replace("−", "-")
    return [t.strip() for t in re.split(r"[;\n]", limpio) if t.strip()]


def leer(restricciones: str, objetivo: str = "", nombres: tuple[str, ...] = ()) -> tuple[tuple[str, str], list[Semiplano]]:
    """Las restricciones separadas por «;»; se admite «0 <= x <= 6» y «x, y >= 0»."""
    leidas: list[tuple[str, mx.Expr, str, mx.Expr]] = []
    for t in _trozos(restricciones):
        partes = re.split(r"(<=|>=|<|>|=)", t)
        if len(partes) < 3 or not all(q.strip() for q in partes):
            raise _error(f"«{t}» no es una desigualdad")
        for i in range(0, len(partes) - 2, 2):
            izquierdas = partes[i].split(",") if i == 0 else [partes[i]]
            for izq in izquierdas:
                leidas.append((f"{izq.strip()} {partes[i + 1]} {partes[i + 2].strip()}", mx.parse(izq), partes[i + 1], mx.parse(partes[i + 2])))
    if not leidas:
        raise _error("faltan las restricciones, separadas por «;»")
    if len(leidas) > MAX_RESTRICCIONES:
        raise _error(f"son demasiadas restricciones (como mucho {MAX_RESTRICCIONES})")
    letras = {v for _t, a, _s, b in leidas for v in mx.variables(a) | mx.variables(b)}
    if objetivo:
        letras |= set(mx.variables(mx.parse(objetivo)))
    letras |= set(nombres)
    if len(letras) != 2:
        raise _error(f"hacen falta dos incógnitas, y aquí hay {len(letras)}: {', '.join(sorted(letras)) or 'ninguna'}")
    dos: tuple[str, str] = tuple(nombres) if len(nombres) == 2 else tuple(sorted(letras))  # type: ignore[assignment]
    planos = []
    for texto, a, signo, b in leidas:
        ca, cb, k = lineal(mx.Sub(a, b), dos, f"«{texto}»")
        escrito = re.sub(r"\s+", " ", texto).replace("<=", "≤").replace(">=", "≥").replace("*", "·")
        if signo in ("<=", "<", "="):
            planos.append(Semiplano(ca, cb, -k, signo == "<", escrito))
        if signo in (">=", ">", "="):
            planos.append(Semiplano(-ca, -cb, k, signo == ">", escrito))
    return dos, planos


def corte(s: Semiplano, t: Semiplano) -> Punto | None:
    d = s.a * t.b - s.b * t.a
    return None if d == 0 else ((s.c * t.b - s.b * t.c) / d, (s.a * t.c - s.c * t.a) / d)


def region(nombres: tuple[str, str], planos: list[Semiplano]) -> Region:
    """Los vértices y por dónde sigue sin fin. Hace falta que los bordes no sean todos paralelos."""
    reales = [s for s in planos if s.a or s.b]
    if any(not (s.a or s.b) and not s.cumple((Fraction(0), Fraction(0))) for s in planos):
        return Region(nombres, tuple(planos), (), ())                 # «0 ≤ −1»: no hay nada
    if not any(s.a * t.b != s.b * t.a for s in reales for t in reales):
        raise _error("todos los bordes son paralelos: la región es una banda o medio plano, y no tiene vértices")
    vertices = {p for i, s in enumerate(reales) for t in reales[i + 1:] if (p := corte(s, t)) and all(u.holgura(p) >= 0 for u in reales)}
    rayos = set()
    for s in reales:
        for d in ((-s.b, s.a), (s.b, -s.a)):
            if all(u.a * d[0] + u.b * d[1] <= 0 for u in reales):
                m = max(abs(d[0]), abs(d[1]))
                rayos.add((d[0] / m, d[1] / m))
    return Region(nombres, tuple(planos), _en_orden(vertices), tuple(sorted(rayos)) if vertices else ())


def _en_orden(puntos: set[Punto]) -> tuple[Punto, ...]:
    if len(puntos) < 3:
        return tuple(sorted(puntos))
    cx, cy = (float(sum(p[i] for p in puntos) / len(puntos)) for i in (0, 1))
    giro = sorted(puntos, key=lambda p: math.atan2(float(p[1]) - cy, float(p[0]) - cx))
    i = giro.index(min(puntos))
    return tuple(giro[i:] + giro[:i])


@dataclass(frozen=True)
class Optimo:
    """El mejor valor y dónde; ``rayo`` si además vale lo mismo siguiendo esa dirección. Sin ``valor``, crece sin límite."""

    valor: Fraction | None
    donde: tuple[Punto, ...] = ()
    rayo: Punto | None = None
    pesos: tuple[tuple[Fraction, Semiplano], ...] = ()
    alcanzado: bool = True


def optimo(r: Region, f: tuple[Fraction, Fraction, Fraction], mayor: bool) -> Optimo:
    g = f if mayor else (-f[0], -f[1], -f[2])
    if any(g[0] * d[0] + g[1] * d[1] > 0 for d in r.rayos):
        return Optimo(None)
    valores = {p: f[0] * p[0] + f[1] * p[1] + f[2] for p in r.vertices}
    mejor = (max if mayor else min)(valores.values())
    donde = tuple(p for p in r.vertices if valores[p] == mejor)
    rayo = next((d for d in r.rayos if g[0] * d[0] + g[1] * d[1] == 0), None)
    n = len(donde)
    medio = (sum((p[0] for p in donde), Fraction(0)) / n + (rayo[0] if rayo else 0), sum((p[1] for p in donde), Fraction(0)) / n + (rayo[1] if rayo else 0))
    return Optimo(mejor, donde, rayo, certificado(r, (g[0], g[1]), donde[0], donde[-1]), all(s.cumple(medio) for s in r.planos))


def certificado(r: Region, g: tuple[Fraction, Fraction], *puntos: Punto) -> tuple[tuple[Fraction, Semiplano], ...]:
    """Pesos λ ≥ 0 con ``g = Σ λ·(a, b)`` sobre bordes que pasan por ``puntos``: entonces ``g·p ≤ Σ λ·c`` en toda la región."""
    bordes = [s for s in r.planos if (s.a or s.b) and all(s.holgura(p) == 0 for p in puntos)]
    for s in bordes:
        if g[0] * s.b == g[1] * s.a and (k := g[0] / s.a if s.a else g[1] / s.b) >= 0:
            return ((k, s),)
    for i, s in enumerate(bordes):
        for t in bordes[i + 1:]:
            if d := s.a * t.b - s.b * t.a:
                k, m = (g[0] * t.b - g[1] * t.a) / d, (s.a * g[1] - s.b * g[0]) / d
                if k >= 0 and m >= 0:
                    return ((k, s), (m, t))
    return ()


def prueba(r: Region, f: tuple[Fraction, Fraction, Fraction], o: Optimo, mayor: bool) -> bool:
    """Se vuelve a sumar el certificado desde cero: tiene que dar la función y la cota exacta."""
    if o.valor is None or not o.pesos:
        return False
    signo = 1 if mayor else -1
    suma = [sum((k * v for k, v in ((k, (s.a, s.b, s.c)[i]) for k, s in o.pesos)), Fraction(0)) for i in range(3)]
    return all(k >= 0 for k, _s in o.pesos) and suma[0] == signo * f[0] and suma[1] == signo * f[1] and suma[2] == signo * (o.valor - f[2])


def enteros(r: Region, f: tuple[Fraction, Fraction, Fraction], mayor: bool) -> Optimo:
    """Solo con números enteros: se recorren todas las columnas ``x`` enteras; en cada una lo mejor está en un extremo."""
    if r.rayos:
        r = _recortada(r, f, mayor)
    primero, ultimo = math.ceil(min(p[0] for p in r.vertices)), math.floor(max(p[0] for p in r.vertices))
    if ultimo - primero > MAX_COLUMNAS:
        raise _error("la región es demasiado ancha para recorrer todos sus enteros")
    mejor: Fraction | None = None
    donde: list[Punto] = []
    for x in range(primero, ultimo + 1):
        abajo, arriba = None, None
        fuera = False
        for s in r.planos:
            resto = s.c - s.a * x
            if s.b == 0:
                fuera |= resto < 0 or (s.estricta and resto == 0)
                continue
            q = resto / s.b
            if s.b > 0:
                y = math.ceil(q) - 1 if s.estricta else math.floor(q)
                arriba = y if arriba is None else min(arriba, y)
            else:
                y = math.floor(q) + 1 if s.estricta else math.ceil(q)
                abajo = y if abajo is None else max(abajo, y)
        if fuera or abajo is None or arriba is None or abajo > arriba:
            continue
        for y in {abajo, arriba}:
            v = f[0] * x + f[1] * y + f[2]
            if mejor is None or (v > mejor if mayor else v < mejor):
                mejor, donde = v, []
            if v == mejor:
                donde.append((Fraction(x), Fraction(y)))
    return Optimo(mejor, tuple(sorted(donde)))


def _recortada(r: Region, f: tuple[Fraction, Fraction, Fraction], mayor: bool) -> Region:
    """Una región sin fin en la que la función empeora al alejarse: lo que no mejora a un punto entero conocido, sobra."""
    g = f if mayor else (-f[0], -f[1], -f[2])
    cerca = [(Fraction(math.floor(p[0]) + i), Fraction(math.floor(p[1]) + j)) for p in r.vertices for i in range(-3, 4) for j in range(-3, 4)]
    vale = [g[0] * p[0] + g[1] * p[1] for p in cerca if all(s.cumple(p) for s in r.planos)]
    if not vale or any(g[0] * d[0] + g[1] * d[1] >= 0 for d in r.rayos):
        raise _error("la región no se acaba: con enteros no se puede recorrer entera")
    return region(r.nombres, [*r.planos, Semiplano(-g[0], -g[1], -max(vale), False, "")])


def dibujo(r: Region) -> list[tuple[float, float]]:
    """El contorno; si la región no se acaba, hasta un marco algo mayor que sus vértices."""
    xs, ys = [float(p[0]) for p in r.vertices], [float(p[1]) for p in r.vertices]
    if not r.rayos:
        return [*zip(xs, ys), (xs[0], ys[0])]
    m = max(max(xs) - min(xs), max(ys) - min(ys), max(abs(v) for v in xs + ys) / 2, 1.0)
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    forma = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for s in r.planos:
        a, b, c = float(s.a), float(s.b), float(s.c)
        nueva: list[tuple[float, float]] = []
        for p, q in zip(forma, forma[1:] + forma[:1]):
            hp, hq = c - a * p[0] - b * p[1], c - a * q[0] - b * q[1]
            if hp >= 0:
                nueva.append(p)
            if hp * hq < 0:
                t = hp / (hp - hq)
                nueva.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
        forma = nueva
        if not forma:
            return []
    return [*forma, forma[0]]


__all__ = ["Optimo", "Region", "Semiplano", "certificado", "corte", "dibujo", "enteros", "leer", "lineal", "optimo", "prueba", "region"]
