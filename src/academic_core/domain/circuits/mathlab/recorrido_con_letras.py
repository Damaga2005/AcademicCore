# SPDX-License-Identifier: MIT
"""El recorrido de una función con letras positivas: a·x² + b → [b, +∞), √(a² − x²) → [0, a].

En cada tramo donde la función solo sube o solo baja toma todos los valores entre lo que vale (o a lo que tiende) en sus dos puntas; el
recorrido es la unión. El orden de esas puntas se mira con números en las letras: si cambia de unos a otros, no se contesta.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import tramos_con_letras as T
from academic_core.domain.circuits.mathlab.cuasipolinomios import limpio
from academic_core.domain.circuits.mathlab.fracciones_con_letras import presentable
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError

INF = float("inf")


@dataclass(frozen=True)
class _Punta:
    vale: tuple[float, ...]                                 # con cada juego de números en las letras
    texto: str                                              # "" si solo se conoce con decimales
    dentro: bool                                            # si la función llega a tomar ese valor


def _compara(a: _Punta, b: _Punta) -> int:
    signos = {0 if u == v or abs(u) != INF and abs(v) != INF and abs(u - v) < 1e-7 * (1 + abs(u)) else 1 if u > v else -1 for u, v in zip(a.vale, b.vale, strict=True)}
    if len(signos) != 1:
        raise T._no("qué valor es mayor depende de los números que lleven las letras")
    return signos.pop()


def _infinita(sube: bool, n: int) -> _Punta:
    return _Punta(((INF if sube else -INF),) * n, "+∞" if sube else "−∞", False)


def _en_el_borde(f: A.Expr, x: str, c: A.Expr, lado: int, arriba: bool, letras: list[str]) -> _Punta:
    """A lo que tiende al acercarse a un punto donde no existe."""
    entornos = T._entornos(letras)
    if T._explota(f, x, c, lado, letras):
        return _infinita(arriba, len(entornos))
    vale = []
    for env in entornos:
        a = T._valor(c, env)
        ys = [T._valor(f, {**env, x: a + lado * h * max(abs(a), 0.1)}) for h in (1e-6, 1e-8, 1e-10)]
        if None in ys or abs(ys[2] - ys[1]) > 1e-5 * (1 + abs(ys[1])):
            raise T._no("no sé a qué se acerca la función en el borde de su dominio")
        vale.append(ys[2])
    return _Punta(tuple(vale), "", False)


def _lejos(f: A.Expr, x: str, hacia: int, arriba: bool, letras: list[str]) -> _Punta:
    entornos = T._entornos(letras)
    try:
        r = T.lejos(f, x, hacia)
    except UnsupportedError:
        for env in entornos:
            ys = [T._valor(f, {**env, x: hacia * v}) for v in (1e3, 1e6, 1e9)]
            if None in ys or abs(ys[2] - ys[1]) < 0.5 * abs(ys[1] - ys[0]) or abs(ys[2] - ys[1]) < 1e-3:
                raise
        return _infinita(arriba, len(entornos))
    if r is None or mvexpr_walk.depends(r, x):
        return _infinita(arriba, len(entornos))
    r = T._sin_cuadrados(r)
    return _Punta(tuple(T._valor(r, env) for env in entornos), T._p(r), False)


def recorrido(f: A.Expr, x: str, trace: Trace) -> str:
    from academic_core.domain.circuits.mathlab.estudio_con_letras import _en

    letras = sorted(mvexpr_walk.variables(f) - {x})
    m = T.mapa(f, T._derivada(f, x), x, trace)
    entornos = T._entornos(letras)

    def punta(k: int | None, lado: int, arriba: bool) -> _Punta:
        if k is None:
            return _lejos(f, x, -lado, arriba, letras)
        c = m.cortes[k]
        if not m.dentro[k]:
            return _en_el_borde(f, x, c, lado, arriba, letras)
        y = presentable(limpio(T._sin_cuadrados(_en(f, x, c))))
        vale = tuple(T._valor(y, env) for env in entornos)
        if None in vale:
            raise T._no("no sé cuánto vale la función en un extremo")
        return _Punta(vale, T._p(y), True)

    trozos: list[tuple[_Punta, _Punta]] = []
    for t in m.tramos:
        if t.signo is None:
            continue
        izq, der = punta(t.lo, 1, t.signo < 0), punta(t.hi, -1, t.signo > 0)
        lo, hi = (izq, der) if t.signo >= 0 else (der, izq)
        if t.signo and _compara(lo, hi) >= 0:
            raise T._no("los valores de las puntas no cuadran con el crecimiento")
        trozos.append((lo, hi))
        trace.regla("recorrido.tramo", f"En un tramo donde {'sube' if t.signo > 0 else 'baja' if t.signo else 'no cambia'} va de {izq.texto or 'un borde'} a {der.texto or 'un borde'}")
    if not trozos:
        raise T._no("la función no existe en ningún tramo")
    from functools import cmp_to_key

    trozos.sort(key=cmp_to_key(lambda p, q: _compara(p[0], q[0]) or q[0].dentro - p[0].dentro))
    juntos = [trozos[0]]
    for lo, hi in trozos[1:]:
        alo, ahi = juntos[-1]
        c = _compara(lo, ahi)
        if c < 0 or c == 0 and (lo.dentro or ahi.dentro):
            d = _compara(hi, ahi)
            juntos[-1] = (alo, hi if d > 0 or d == 0 and (hi.dentro or not ahi.texto) else ahi)
        else:
            juntos.append((lo, hi))
    if any(not p.texto for t in juntos for p in t):
        raise T._no("un extremo del recorrido solo se conoce con decimales")
    _comprueba(f, x, juntos, letras)
    if len(juntos) == 1 and juntos[0][0].texto == "−∞" and juntos[0][1].texto == "+∞":
        return "ℝ"
    return " ∪ ".join(f"{'[' if lo.dentro else '('}{lo.texto}, {hi.texto}{']' if hi.dentro else ')'}" if _compara(lo, hi) else f"{{{lo.texto}}}" for lo, hi in juntos)


def _comprueba(f: A.Expr, x: str, trozos: list[tuple[_Punta, _Punta]], letras: list[str]) -> None:
    """Ningún valor probado cae fuera, y se llega cerca de cada punta que tiene número."""
    for i, env in enumerate(T._entornos(letras)):
        ys = [y for k in range(-400, 401) if (y := T._valor(f, {**env, x: k * abs(k) / 1600 + 0.00137})) is not None]
        for y in ys:
            if not any(lo.vale[i] - 1e-7 * (1 + abs(y)) <= y <= hi.vale[i] + 1e-7 * (1 + abs(y)) for lo, hi in trozos):
                raise T._no("el recorrido no ha pasado la comprobación")


__all__ = ["recorrido"]
