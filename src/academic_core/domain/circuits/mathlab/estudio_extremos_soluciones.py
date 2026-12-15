# SPDX-License-Identifier: MIT
"""Extremos absolutos, numero de soluciones e inecuaciones, en el bloque escindido de ``estudio.py``.

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``estudio_extremos_soluciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Absolutos, extremos_absolutos, Soluciones, numero_de_soluciones, Conjunto, desigualdad.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.estudio_base import (
    Tramo,
    _error,
    _fronteras,
    _limpio,
    _texto_punto,
    _valor,
)
from academic_core.domain.circuits.mathlab.estudio_dominio import (
    Dominio,
    _tabla,
    dominio,
)
from academic_core.domain.circuits.mathlab.estudio_funcion import _f_en
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Absolutos:
    maximo: tuple[expresiones_ast.Expr, list[str]]
    minimo: tuple[expresiones_ast.Expr, list[str]]
    candidatos: list[tuple[str, expresiones_ast.Expr]]

    def texto(self) -> str:
        return (f"máximo absoluto {mvexpr_presentacion.pretty(self.maximo[0])} en x = {', '.join(self.maximo[1])}; "
                f"mínimo absoluto {mvexpr_presentacion.pretty(self.minimo[0])} en x = {', '.join(self.minimo[1])}")


def extremos_absolutos(e: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
                       trace: Trace | None = None) -> Absolutos:
    """Weierstrass on [a, b]: hypothesis checked (continuity on the closed interval),
    candidates = ends + critical points + points where f′ does not exist."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    trace = trace if trace is not None else Trace()
    xa, xb = float(mvexpr_evaluacion_especiales.valor_real(a, {})), float(mvexpr_evaluacion_especiales.valor_real(b, {}))
    if xa >= xb:
        raise _error("BAD_INPUT", "el intervalo tiene que cumplir a < b")
    dom = dominio(e, var, trace)
    tramo = next((t for t in dom.tramos
                  if (t.a is None or t.a.x < xa or (t.cerrado_a and t.a.x <= xa))
                  and (t.b is None or t.b.x > xb or (t.cerrado_b and t.b.x >= xb))), None)
    if tramo is None:
        raise _error("HYPOTHESIS", f"f no es continua en [{mvexpr_presentacion.pretty(a)}, {mvexpr_presentacion.pretty(b)}]: el "
                                   "intervalo sale del dominio o lo cruza un borde, así que "
                                   "Weierstrass no garantiza extremos absolutos")
    trace.hipotesis("weierstrass", f"f continua en el cerrado [{mvexpr_presentacion.pretty(a)}, {mvexpr_presentacion.pretty(b)}]",
                    "se cumple: el intervalo está dentro de un tramo del dominio")
    d1 = _limpio(DM.differentiate(e, var))
    candidatos: list[tuple[str, expresiones_ast.Expr, float]] = []
    for x in (a, b):
        candidatos.append((mvexpr_presentacion.text(x), _limpio(mvexpr_walk.substitute(e, var, x)),
                           float(mvexpr_evaluacion_especiales.valor_real(x, {}))))
    crit = RZ.ceros(d1, var, (xa, xb))
    for r in crit.raices:
        if xa < r.x < xb:
            candidatos.append((_texto_punto(r), _f_en(e, var, r), r.x))
    for g in _fronteras(d1):
        if mvexpr_walk.depends(g, var):
            for r in RZ.ceros(g, var, (xa, xb)).raices:
                if xa < r.x < xb and _valor(e, var, r.x) is not None:
                    candidatos.append((_texto_punto(r) + " (f′ no existe)", _f_en(e, var, r), r.x))
    valores = [(t, y, float(mvexpr_evaluacion_especiales.valor_real(y, {}))) for t, y, _ in candidatos]
    for t, y, v in valores:
        trace.regla("weierstrass.candidato", f"f({t}) = {mvexpr_presentacion.pretty(y)} ≈ {v:.10g}")
    vmax = max(v for _, _, v in valores)
    vmin = min(v for _, _, v in valores)
    tol = 1e-12 * max(abs(vmax), abs(vmin))        # relativa a la escala de la funcion (con max(1.0, ...) las funciones de orden < 1e-12 daban maximo = minimo)
    maximo = next(y for _, y, v in valores if abs(v - vmax) <= tol)
    minimo = next(y for _, y, v in valores if abs(v - vmin) <= tol)
    return Absolutos((maximo, [t for t, _, v in valores if abs(v - vmax) <= tol]),
                     (minimo, [t for t, _, v in valores if abs(v - vmin) <= tol]),
                     [(t, y) for t, y, _ in valores])


@dataclass(frozen=True)
class Soluciones:
    numero: int
    raices: tuple[RZ.Raiz, ...]
    justificacion: tuple[str, ...]
    completo: bool

    def texto(self) -> str:
        return (f"{self.numero} " + ("solución" if self.numero == 1 else "soluciones") + ": "
                + (", ".join(_texto_punto(r) for r in self.raices) or "—"))


def numero_de_soluciones(e: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr | None = None,
                         b: expresiones_ast.Expr | None = None, trace: Trace | None = None) -> Soluciones:
    """How many solutions f = 0 has (on [a, b] or on the domain), justified as an exam
    asks: Bolzano for existence on each interval of strict monotony, monotony for
    uniqueness."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    trace = trace if trace is not None else Trace()
    xa = float(mvexpr_evaluacion_especiales.valor_real(a, {})) if a is not None else -RZ.VENTANA
    xb = float(mvexpr_evaluacion_especiales.valor_real(b, {})) if b is not None else RZ.VENTANA
    dom = dominio(e, var, trace)
    d1 = _limpio(DM.differentiate(e, var))
    tabla, _, completo, _ = _tabla(d1, var, dom)
    raices = [r for r in RZ.ceros(e, var, (xa, xb)).raices
              if xa <= r.x <= xb and dom.contiene(r.x)]
    justificacion = []
    for ts in tabla:
        t = ts.tramo
        lo = max(xa, t.a.x if t.a else xa)
        hi = min(xb, t.b.x if t.b else xb)
        if lo >= hi or ts.signo == 0:
            continue
        dentro = [r for r in raices if lo <= r.x <= hi]
        mono = "estrictamente creciente" if ts.signo > 0 else "estrictamente decreciente"
        if dentro:
            justificacion.append(
                f"en {t.texto()} f es {mono} (f′ {'>' if ts.signo > 0 else '<'} 0): a lo sumo un "
                f"cero; hay cambio de signo, y por Bolzano exactamente uno, en "
                f"{_texto_punto(dentro[0])}")
        else:
            justificacion.append(f"en {t.texto()} f es {mono} y no cambia de signo: ningún cero")
    for linea in justificacion:
        trace.regla("bolzano.tramo", linea, why="Bolzano da existencia; la monotonía estricta, "
                                                "unicidad")
    return Soluciones(len(raices), tuple(raices), tuple(justificacion), completo)



# ---------------------------------------------------------------------------
# inequalities by sign chart (T1)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Conjunto:
    tramos: tuple[Tramo, ...]
    puntos: tuple[RZ.Raiz, ...]
    completo: bool

    def texto(self) -> str:
        partes = [t.texto() for t in self.tramos] + ["{" + _texto_punto(p) + "}" for p in self.puntos]
        if not partes:
            return "∅"
        t = " ∪ ".join(partes)
        return "ℝ" if t == "(−∞, +∞)" else t

    def contiene(self, x: float) -> bool:
        return Dominio(self.tramos, self.puntos, True, ()).contiene(x)


def desigualdad(g: expresiones_ast.Expr, var: str, operador: str, trace: Trace | None = None) -> Conjunto:
    """{x : g(x) op 0} with op in <, ≤, >, ≥: domain pieces cut at the zeros of g,
    one test point per piece (every boundary and zero is known), the zeros added
    for ≤ and ≥."""
    trace = trace if trace is not None else Trace()
    dom = dominio(g, var, trace)
    tabla, ceros, completo, _ = _tabla(g, var, dom)
    quiere = {"<": -1, "<=": -1, "≤": -1, ">": 1, ">=": 1, "≥": 1}[operador]
    con_igual = operador in ("<=", ">=", "≤", "≥")
    tramos: list[Tramo] = []
    for ts in tabla:
        if ts.signo != quiere:
            continue
        t = ts.tramo
        ca = t.cerrado_a or (con_igual and t.a is not None and abs(_valor(g, var, t.a.x)) < 1e-12
                             if t.a is not None and _valor(g, var, t.a.x) is not None else False)
        cb = t.cerrado_b or (con_igual and t.b is not None and abs(_valor(g, var, t.b.x)) < 1e-12
                             if t.b is not None and _valor(g, var, t.b.x) is not None else False)
        # a closed end must still satisfy the inequality
        if ca and t.a is not None:
            v = _valor(g, var, t.a.x)
            ca = v is not None and (abs(v) < 1e-12 and con_igual or v * quiere > 0)
        if cb and t.b is not None:
            v = _valor(g, var, t.b.x)
            cb = v is not None and (abs(v) < 1e-12 and con_igual or v * quiere > 0)
        nuevo = Tramo(t.a, t.b, ca, cb)
        if tramos and tramos[-1].b is not None and t.a is not None and \
                abs(tramos[-1].b.x - t.a.x) < 1e-12 and (tramos[-1].cerrado_b or ca):
            prev = tramos.pop()
            nuevo = Tramo(prev.a, t.b, prev.cerrado_a, cb)
        tramos.append(nuevo)
    puntos = []
    if con_igual:
        for r in ceros:
            if not dom.contiene(r.x):
                continue
            dentro = any((t.a is None or t.a.x < r.x or (t.cerrado_a and abs(t.a.x - r.x) < 1e-12))
                         and (t.b is None or r.x < t.b.x or (t.cerrado_b and abs(t.b.x - r.x) < 1e-12))
                         for t in tramos)
            if dentro:
                continue
            for i, t in enumerate(tramos):     # a zero at an open end closes that end
                if t.a is not None and abs(t.a.x - r.x) < 1e-12:
                    tramos[i] = t = Tramo(t.a, t.b, True, t.cerrado_b)
                    break
                if t.b is not None and abs(t.b.x - r.x) < 1e-12:
                    tramos[i] = Tramo(t.a, t.b, t.cerrado_a, True)
                    break
            else:
                puntos.append(r)
    trace.regla("inecuacion.signos", "signo de g en cada tramo entre ceros y bordes del dominio",
                why="g continua en cada tramo y sin ceros dentro: no cambia de signo")
    return Conjunto(tuple(tramos), tuple(puntos), completo)
