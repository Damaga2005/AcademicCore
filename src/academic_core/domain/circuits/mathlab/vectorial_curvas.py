# SPDX-License-Identifier: MIT
"""Curvas, circulacion y graficas, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_curvas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: grafica_curva, grafica_superficie, circulacion, linea_escalar, circulacion_por_potencial.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    multiple_base,
    multiple_integrando,
    multiple_iterada_coordenadas,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.vectorial_base import (
    Valor,
    _d,
    _error,
    _norma,
    _producto_escalar,
    _suma_valores,
    _sustituye,
    _txt,
    _vec,
)
from academic_core.domain.circuits.mathlab.vectorial_potencial import potencial
from academic_core.domain.circuits.mathlab.vectorial_superficies import _superficie
from academic_core.errors import UnsupportedError, ValidationError


def _piezas(curva) -> list[dict]:
    flat = []

    def rec(it):
        if isinstance(it, (list, tuple)):
            for x in it:
                rec(x)
        elif isinstance(it, dict):
            flat.append(it)
        else:
            raise _error("BAD_INPUT", f"elemento de curva desconocido: {it}")

    rec(curva if isinstance(curva, (list, tuple)) else [curva])
    out = []
    for p in flat:
        if not isinstance(p, dict) or "r" not in p:
            raise _error("BAD_INPUT", "cada pieza de curva es {'r': [...], 't', 'a', 'b'}")
        out.append({"r": _vec(p["r"]), "t": str(p.get("t", "t")),
                    "a": multiple_base.leer(p.get("a", 0)), "b": multiple_base.leer(p.get("b", 1))})
    return out


def _flotante(e) -> float | None:
    """Un límite o coordenada a número, o None si no se deja."""
    v = mx.valor_real(e, {})
    return None if v is None else float(v)


def _muestra_punto(exprs: list[mx.Expr], var: str, t: float) -> tuple[float | None, ...]:
    """[exprs](t) con None donde no hay valor real (misma disciplina que grafica())."""
    out = []
    for e in exprs:
        v = mx.evaluate(e, {var: t})
        out.append(None if v is None or v.imag != 0 else v.real)
    return tuple(out)


def _roto_3d(a: tuple, b: tuple) -> bool:
    """Corte entre dos muestras: NaN o salto mayor que 1e12 (el polo que llega
    como valor finito enorme, igual que en 2D)."""
    for x, y in zip(a, b):
        if x is None or y is None or x != x or y != y:
            return True
        if abs(x) > 1e12 or abs(y) > 1e12:
            return True
    return False


def grafica_curva(curva, puntos: int = 200) -> list:
    """Cada pieza muestreada como polilínea 3D (las planas, en z = 0).

    De la misma entrada parametrizada que se integra: lo que se dibuja es el
    camino recorrido, no una reconstrucción. Sin puntos válidos no hay serie.
    """
    from academic_core.domain.circuits.mathlab import contrato as C

    series = []
    for k, p in enumerate(_piezas(curva)):
        a, b = _flotante(p["a"]), _flotante(p["b"])
        if a is None or b is None or not (a < b):
            continue
        r = list(p["r"]) + [mx.Num(0)] * (3 - len(p["r"]))
        mus = [_muestra_punto(r, p["t"], a + (b - a) * j / puntos) for j in range(puntos + 1)]
        xs = tuple(v[0] if v[0] is not None else float("nan") for v in mus)
        ys = tuple(v[1] if v[1] is not None else float("nan") for v in mus)
        zs = tuple(v[2] if v[2] is not None else float("nan") for v in mus)
        if all(v != v for v in xs):
            continue
        rotos = tuple(i for i in range(puntos) if _roto_3d(mus[i], mus[i + 1]))
        series.append(C.Serie3D(f"tramo {k + 1}", xs, ys, zs, rotos))
    return series


def grafica_superficie(S, nu: int = 25, nv: int = 25) -> list:
    """Cada superficie muestreada en malla nu×nv sobre (u, v).

    Los puntos finitos están en r(u, v) por construcción; el visor decide qué
    cuadriláteros pinta (todos los finitos) y cómo los sombrea (normales por
    producto vectorial). Sin puntos válidos no hay malla.
    """
    from academic_core.domain.circuits.mathlab import contrato as C

    mallas = []
    piezas = S if isinstance(S, list) else [S]
    for k, Sk in enumerate(piezas):
        try:
            Sk = _superficie(Sk)
        except (ValidationError, UnsupportedError):
            continue
        lim = Sk["limites"]
        # los límites vienen crudos (0, "2*pi"): se leen como en _piezas, y si no
        # se dejan poner en número no hay malla honesta que muestre
        a, b = _flotante(multiple_base.leer(lim[0][1])), _flotante(multiple_base.leer(lim[0][2]))
        c, d = _flotante(multiple_base.leer(lim[1][1])), _flotante(multiple_base.leer(lim[1][2]))
        if None in (a, b, c, d) or not (a < b and c < d):
            continue
        pts = []
        for iu in range(nu):
            u = a + (b - a) * iu / (nu - 1)
            for iv in range(nv):
                v = c + (d - c) * iv / (nv - 1)
                fila = []
                for e in Sk["r"]:
                    w = mx.evaluate(e, {Sk["u"]: u, Sk["v"]: v})
                    fila.append(None if w is None or w.imag != 0 else w.real)
                pts.append((fila[0] if fila[0] is not None else float("nan"),
                            fila[1] if fila[1] is not None else float("nan"),
                            fila[2] if fila[2] is not None else float("nan")))
        if all(all(x != x for x in p) for p in pts):
            continue
        mallas.append(C.Malla3D(f"superficie {k + 1}", nu, nv, tuple(pts)))
    return mallas


def circulacion(F, curva, trace: Trace | None = None) -> Valor:
    """∫_C F·dr = Σ ∫ F(r(t))·r′(t) dt."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    vals = []
    for k, p in enumerate(_piezas(curva)):
        r, t = p["r"], p["t"]
        if len(r) != len(F):
            raise _error("BAD_INPUT", "el campo y la curva tienen dimensiones distintas")
        dr = [_d(c, t) for c in r]
        integrando = multiple_integrando._limpio(_producto_escalar([_sustituye(c, r) for c in F], dr))
        trace.regla("vect.linea", f"pieza {k + 1}: r({t}) = {_txt(r)}, r′ = {_txt(dr)}, "
                    f"F(r)·r′ = {mx.text(integrando)}",
                    why="∫ F·dr = ∫ F(r(t))·r′(t) dt sobre el parámetro")
        vals.append(multiple_iterada_coordenadas.iterada(integrando, [[t, p["a"], p["b"]]], trace))
    v = _suma_valores(vals)
    trace.regla("vect.circulacion", f"∫ F·dr = {v.texto()}")
    return v


def linea_escalar(f, curva, trace: Trace | None = None) -> Valor:
    """∫_C f ds = Σ ∫ f(r(t))·|r′(t)| dt."""
    trace = trace if trace is not None else Trace()
    f = multiple_base.leer(f)
    vals = []
    for k, p in enumerate(_piezas(curva)):
        r, t = p["r"], p["t"]
        dr = [_d(c, t) for c in r]
        norma = _norma(dr, [[t, p["a"], p["b"]]])
        integrando = multiple_integrando._limpio(mx.Mul(_sustituye(f, r), norma))
        trace.regla("vect.ds", f"pieza {k + 1}: |r′({t})| = {mx.text(norma)}, "
                    f"f(r)·|r′| = {mx.text(integrando)}", why="ds = |r′(t)| dt")
        vals.append(multiple_iterada_coordenadas.iterada(integrando, [[t, p["a"], p["b"]]], trace))
    return _suma_valores(vals)


def circulacion_por_potencial(F, curva, trace: Trace | None = None) -> Valor:
    """Segundo camino para un campo conservativo: φ(final) − φ(inicio)."""
    trace = trace if trace is not None else Trace()
    phi = potencial(F, trace)
    piezas = _piezas(curva)
    ini = [multiple_integrando._limpio(mx.substitute(c, piezas[0]["t"], piezas[0]["a"])) for c in piezas[0]["r"]]
    fin = [multiple_integrando._limpio(mx.substitute(c, piezas[-1]["t"], piezas[-1]["b"])) for c in piezas[-1]["r"]]
    a = multiple_integrando._limpio(_sustituye(phi, ini))
    b = multiple_integrando._limpio(_sustituye(phi, fin))
    val = multiple_integrando._limpio(mx.Sub(b, a))
    trace.regla("vect.barrow_linea", f"φ{_txt(fin)} − φ{_txt(ini)} = {mx.text(val)}",
                why="teorema fundamental de las integrales de línea")
    return Valor(val, float(mx.valor_real(val, {})))
