# SPDX-License-Identifier: MIT
"""Estudio completo de una funcion, en el bloque escindido de ``estudio.py``.

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``estudio_funcion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Punto, Estudio, estudiar.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.estudio_base import (
    Tramo,
    _limpio,
    _texto_punto,
    _valor,
)
from academic_core.domain.circuits.mathlab.estudio_dominio import (
    Dominio,
    _ceros_exactos,
    _exactifica,
    _sin_repetir,
    _singulares,
    _tabla,
    dominio,
)
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Punto:
    x: RZ.Raiz
    y: expresiones_ast.Expr
    tipo: str

    def texto(self) -> str:
        y = mvexpr_evaluacion_especiales.valor_real(self.y, {})
        yt = mvexpr_presentacion.pretty(self.y) if self.x.exacta else f"≈{y:.10g}"
        return f"{self.tipo} en ({_texto_punto(self.x)}, {yt})"


def _llamadas_limpias(v: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Sin letras: |0| es 0 y e^(−π/π), e⁻¹. Se ordena lo de dentro de cada función."""
    from academic_core.domain.circuits.mathlab import ecuacion_general
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    if isinstance(v, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(v)(_llamadas_limpias(v.left), _llamadas_limpias(v.right))
    if isinstance(v, expresiones_ast.Neg):
        return expresiones_ast.Neg(_llamadas_limpias(v.arg))
    if not isinstance(v, expresiones_ast.Call) or len(v.args) != 1:
        return v
    try:
        dentro = _limpio(P.to_expr(P.as_poly(v.args[0])))
        q = Fraction(float(mvexpr_evaluacion_especiales.valor_real(dentro, {}))).limit_denominator(1000)
        if mvexpr_valor_exacto.exact_value(dentro) is None and ecuacion_general._es_cero_exacto(expresiones_ast.Sub(dentro, expresiones_ast.Num(q))):
            dentro = expresiones_ast.Num(q)
    except Exception:  # noqa: BLE001 - se deja como estaba
        return v
    if v.name in ("abs", "valor_abs") and (x := mvexpr_valor_exacto.exact_value(dentro)) is not None:
        return expresiones_ast.Num(abs(Fraction(x)))
    return expresiones_ast.Call(v.name, (dentro,)) if len(mvexpr_presentacion.text(dentro)) < len(mvexpr_presentacion.text(v.args[0])) else v


def _f_en(e: expresiones_ast.Expr, var: str, r: RZ.Raiz) -> expresiones_ast.Expr:
    if r.exacta:
        from academic_core.domain.circuits.mathlab import multiple_integrando

        v = _limpio(mvexpr_walk.substitute(e, var, r.valor))
        v = _llamadas_limpias(v)
        try:
            w = multiple_integrando._limpio(v)
            return w if len(mvexpr_presentacion.text(w)) <= len(mvexpr_presentacion.text(v)) else v
        except Exception:  # noqa: BLE001
            return v
    return expresiones_ast.Num(Fraction(_valor(e, var, r.x) or 0))


# ---------------------------------------------------------------------------
# the study
# ---------------------------------------------------------------------------


@dataclass
class Estudio:
    f: expresiones_ast.Expr
    var: str
    dominio: Dominio
    simetria: str = ""
    cortes: list[str] = field(default_factory=list)
    asintotas: list[str] = field(default_factory=list)
    crece: list[str] = field(default_factory=list)
    decrece: list[str] = field(default_factory=list)
    extremos: list[Punto] = field(default_factory=list)
    concava_arriba: list[str] = field(default_factory=list)
    concava_abajo: list[str] = field(default_factory=list)
    inflexiones: list[Punto] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    completo: bool = True
    periodo: str = ""
    dominio_texto: str = ""

    def texto(self) -> str:
        lineas = [f"dominio: {self.dominio_texto or self.dominio.texto()}"]
        if self.periodo:
            lineas.append(f"periodo: {self.periodo}")
        if self.simetria:
            lineas.append(f"simetría: {self.simetria}")
        lineas.append("cortes: " + ("; ".join(self.cortes) or "ninguno"))
        lineas.append("asíntotas: " + ("; ".join(self.asintotas) or "ninguna"))
        lineas.append("crece en: " + (" ∪ ".join(self.crece) or "—"))
        lineas.append("decrece en: " + (" ∪ ".join(self.decrece) or "—"))
        lineas.append("extremos relativos: " + ("; ".join(p.texto() for p in self.extremos)
                                                or "ninguno"))
        lineas.append("cóncava hacia arriba (∪) en: " + (" ∪ ".join(self.concava_arriba) or "—"))
        lineas.append("cóncava hacia abajo (∩) en: " + (" ∪ ".join(self.concava_abajo) or "—"))
        lineas.append("puntos de inflexión: " + ("; ".join(p.texto() for p in self.inflexiones)
                                                 or "ninguno"))
        return "\n".join(lineas)


def _simetria(e: expresiones_ast.Expr, var: str, dom: Dominio) -> str:
    """Compared on points of the domain whose opposite is also in it — the symbolic
    equivalence check samples on the whole line, and √(4 − x²) is not defined there."""
    from academic_core.domain.circuits.mathlab import verify as V

    xs = [x for x in V.sample_values(count=24) + [0.37, 1.29, 2.71, 0.05]
          if dom.contiene(x) and dom.contiene(-x) and abs(x) > 1e-9]
    pares = [(_valor(e, var, x), _valor(e, var, -x)) for x in xs]
    pares = [(a, b) for a, b in pares if a is not None and b is not None]
    if len(pares) < 4:
        return "ni par ni impar (el dominio no es simétrico)" if not xs else ""
    tol = lambda a, b: abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))   # noqa: E731
    if all(tol(a, b) for a, b in pares):
        return "par: f(−x) = f(x), simétrica respecto del eje Y"
    if all(tol(a, -b) for a, b in pares):
        return "impar: f(−x) = −f(x), simétrica respecto del origen"
    return "ni par ni impar"


def _es_recta(e: expresiones_ast.Expr, var: str) -> bool:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return var not in mvexpr_walk.variables(_limpio(DM.differentiate(e, var)))


def estudiar(e: expresiones_ast.Expr, var: str = "x", trace: Trace | None = None) -> Estudio:
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import limites_motor

    trace = trace if trace is not None else Trace()
    dom = dominio(e, var, trace)
    est = Estudio(e, var, dom, avisos=list(dom.avisos), completo=dom.completo)
    est.simetria = _simetria(e, var, dom)
    # periódica: se estudia un periodo [0, T) y todo se repite sumando k·T. Sin esto
    # se listaban 31 ceros de [−50, 50] y el primer tramo se alargaba a (−∞, …), lo
    # que hacía decir que sen x crece en (−∞, −31π/2)
    per = None
    try:
        from academic_core.domain.circuits.mathlab import dominio as DOM
        if var in mvexpr_walk.variables(e):
            per = DOM.periodo_minimo(e, var)
    except Exception:  # noqa: BLE001
        per = None
    T = Texpr = None
    if per is not None and per > 0:
        Texpr = _limpio(expresiones_ast.Mul(expresiones_ast.Num(Fraction(per)), expresiones_ast.Const("pi")))
        T = float(per) * math.pi
        est.periodo = (f"T = {mvexpr_presentacion.pretty(Texpr)}: se estudia en [0, {mvexpr_presentacion.pretty(Texpr)}) y cada "
                       f"resultado se repite sumando k·{mvexpr_presentacion.pretty(Texpr)}, k ∈ ℤ")
        trace.regla("estudio.periodo", f"f({var} + T) = f({var}) con T = {mvexpr_presentacion.pretty(Texpr)}",
                    why="una función periódica se estudia en un periodo: fuera de él todo "
                        "se repite, y listar copias no añade nada (ni da intervalos infinitos)")
    # las búsquedas internas miran [−50, 50]: con T < 50 un periodo entero está dentro,
    # y lo que quedó «incompleto» son solo las copias de fuera, que no se listan
    periodo_cubierto = T is not None and T < 50

    def en_periodo(x: float) -> bool:
        return T is None or (-1e-9 <= x < T - 1e-9)

    def recorta(tramo):
        """El tramo intersecado con [0, T); None si queda vacío."""
        if tramo is None:
            return None
        if T is None:
            return tramo
        a = tramo.a.x if tramo.a is not None else -math.inf
        b = tramo.b.x if tramo.b is not None else math.inf
        lo, hi = max(a, 0.0), min(b, T)
        if not hi > lo + 1e-12:
            return None
        ra = tramo.a if (tramo.a is not None and a >= -1e-12) else RZ.Raiz(expresiones_ast.Num(Fraction(0)), 0.0)
        rb = tramo.b if (tramo.b is not None and b <= T + 1e-12) else RZ.Raiz(Texpr, T)
        return Tramo(ra, rb, tramo.cerrado_a and ra is tramo.a, tramo.cerrado_b and rb is tramo.b)
    if T is not None:
        piezas = [p for p in map(recorta, dom.tramos) if p is not None]
        if len(dom.tramos) == 1 and dom.tramos[0].a is None and dom.tramos[0].b is None and not dom.puntos_aislados:
            est.dominio_texto = "ℝ"
        else:                                               # el 0 es del dominio aunque el periodo se corte ahí
            piezas = [Tramo(p.a, p.b, p.cerrado_a or p.a.x == 0.0 and dom.contiene(0.0), p.cerrado_b) for p in piezas]
            est.dominio_texto = " ∪ ".join(p.texto() for p in piezas) + f" y sus traslados k·{mvexpr_presentacion.pretty(Texpr)}"
        if periodo_cubierto:
            est.completo = True
            est.avisos = []
    # intercepts
    if dom.contiene(0.0):
        est.cortes.append(f"eje Y en (0, {mvexpr_presentacion.pretty(_f_en(e, var, RZ.Raiz(expresiones_ast.Num(Fraction(0)), 0.0)))})")
    ceros = _ceros_exactos(e, var)
    for r in ceros.raices:
        if dom.contiene(r.x) and en_periodo(r.x):
            if not r.exacta:
                r = _exactifica(e, var, r)
            est.cortes.append(f"eje X en ({_texto_punto(r)}, 0)")
    if not periodo_cubierto:
        est.completo &= ceros.completo
        est.avisos += list(ceros.avisos)
    # vertical asymptotes: at the finite ends of the domain pieces
    vistos = set()
    for t in dom.tramos:
        for punto, lado in ((t.a, "+"), (t.b, "-")):
            if punto is None or round(punto.x, 9) in vistos and lado == "-":
                continue
            p = mvexpr_presentacion.text(punto.valor) if punto.exacta else repr(punto.x)
            try:
                lim = limites_motor.limite(e, var, p, lado)
            except Exception:  # noqa: BLE001
                continue
            if lim.valor in ("+∞", "−∞") and en_periodo(punto.x):
                vistos.add(round(punto.x, 9))
                est.asintotas.append(f"vertical {var} = {_texto_punto(punto)} "
                                     f"(por la {'derecha' if lado == '+' else 'izquierda'} "
                                     f"→ {lim.valor})")
    # horizontal / oblique (una periódica no constante no tiene: oscila sin límite; una recta tampoco: es ella misma)
    for inf, nombre in (() if T is not None or _es_recta(e, var) else (("oo", "+∞"), ("-oo", "−∞"))):
        extremo = dom.tramos[-1].b if inf == "oo" else dom.tramos[0].a if dom.tramos else 0
        if not dom.tramos or extremo is not None:
            continue
        try:
            L = limites_motor.limite(e, var, inf)
        except Exception:  # noqa: BLE001
            est.avisos.append(f"no sé el límite en {nombre}")
            continue
        if L.expr is not None:
            est.asintotas.append(f"horizontal y = {L.valor} en {nombre}")
        elif L.valor in ("+∞", "−∞"):
            try:
                m = limites_motor.limite(expresiones_ast.Div(e, expresiones_ast.Sym(var)), var, inf)
                if m.expr is not None and mvexpr_valor_exacto.exact_value(m.expr) != 0:
                    n = limites_motor.limite(expresiones_ast.Sub(e, expresiones_ast.Mul(m.expr, expresiones_ast.Sym(var))), var, inf)
                    if n.expr is not None:
                        recta = _limpio(expresiones_ast.Add(expresiones_ast.Mul(m.expr, expresiones_ast.Sym(var)), n.expr))
                        est.asintotas.append(f"oblicua y = {mvexpr_presentacion.pretty(recta)} en {nombre}")
            except Exception:  # noqa: BLE001
                est.avisos.append(f"no sé si hay asíntota oblicua en {nombre}")
    trace.regla("estudio.asintotas", "; ".join(est.asintotas) or "ninguna",
                why="vertical: límite lateral infinito en un borde del dominio; horizontal "
                    "u oblicua: m = lím f/x, n = lím (f − m·x) en ±∞")
    # monotony
    d1 = _limpio(DM.differentiate(e, var))
    trace.regla("estudio.derivada", f"f′({var}) = {mvexpr_presentacion.pretty(d1)}")
    tabla, criticos, comp1, av1 = _tabla(d1, var, dom)
    if not periodo_cubierto:
        est.completo &= comp1
        est.avisos += av1
    for ts in tabla:
        pieza = recorta(ts.tramo)
        if pieza is not None:
            (est.crece if ts.signo > 0 else est.decrece if ts.signo < 0 else []).append(
                pieza.texto())
    for r in _sin_repetir(list(criticos) + _singulares(d1, var, dom)):
        if not dom.contiene(r.x):
            continue
        antes = next((ts.signo for ts in tabla if ts.tramo.b is not None
                      and abs(ts.tramo.b.x - r.x) < 1e-12), None)
        despues = next((ts.signo for ts in tabla if ts.tramo.a is not None
                        and abs(ts.tramo.a.x - r.x) < 1e-12), None)
        if antes is None or despues is None or antes == despues or not en_periodo(r.x):
            continue
        tipo = "máximo relativo" if antes > despues else "mínimo relativo"
        est.extremos.append(Punto(r, _f_en(e, var, r), tipo))
    trace.regla("estudio.monotonia", "crece en " + (" ∪ ".join(est.crece) or "—")
                + "; decrece en " + (" ∪ ".join(est.decrece) or "—"),
                why="signo de f′ en cada tramo entre sus ceros y los bordes del dominio")
    # concavity
    d2 = _limpio(DM.differentiate(d1, var))
    trace.regla("estudio.segunda", f"f″({var}) = {mvexpr_presentacion.pretty(d2)}")
    tabla2, puntos2, comp2, av2 = _tabla(d2, var, dom)
    if not periodo_cubierto:
        est.completo &= comp2
        est.avisos += av2
    for ts in tabla2:
        pieza = recorta(ts.tramo)
        if pieza is not None:
            (est.concava_arriba if ts.signo > 0 else est.concava_abajo if ts.signo < 0
             else []).append(pieza.texto())
    for r in _sin_repetir(list(puntos2) + _singulares(d2, var, dom)):
        if not dom.contiene(r.x):
            continue
        antes = next((ts.signo for ts in tabla2 if ts.tramo.b is not None
                      and abs(ts.tramo.b.x - r.x) < 1e-12), None)
        despues = next((ts.signo for ts in tabla2 if ts.tramo.a is not None
                        and abs(ts.tramo.a.x - r.x) < 1e-12), None)
        if antes is not None and despues is not None and antes != despues and antes and despues \
                and en_periodo(r.x):
            est.inflexiones.append(Punto(r, _f_en(e, var, r), "inflexión"))
    est.avisos = list(dict.fromkeys(est.avisos))
    return est
