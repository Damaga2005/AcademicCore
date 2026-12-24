# SPDX-License-Identifier: MIT
"""Problema de valores iniciales por laplace, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: PVI, pvi_laplace, inversa_fracciones.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
from academic_core.domain.circuits.mathlab import edo_pasos
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import laplace_base
from academic_core.domain.circuits.mathlab import laplace_directa
from academic_core.domain.circuits.mathlab import laplace_inversa_parcial
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.edo_base import (
    Ecuacion,
    _coefs_q,
    _error,
    _es_cardano,
    _no,
    _nodos,
    _residuo,
    _texto_poli,
    limpio,
)
from academic_core.domain.circuits.mathlab.edo_pasos import paso
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


@dataclass
class PVI:
    inversa: object           # laplace_inversa_parcial.Inversa
    t: str
    piezas_tramos: list       # [(desde, hasta, expr)] solución por tramos
    Y: str                    # Y(s) en texto

    def texto(self) -> str:
        cuerpo = self.inversa.texto().replace("f(t) =", "y(t) =")
        if len(self.piezas_tramos) > 1:
            trozos = "; ".join(f"{laplace_base.decimales(mvexpr_presentacion.text(e)) if self.inversa.aproximada else mvexpr_presentacion.text(e)} si {a} ≤ t < {b}"
                               for a, b, e in self.piezas_tramos)
            cuerpo += f"; a trozos: {trozos}"
        return cuerpo


def pvi_laplace(ec: Ecuacion, iniciales: list, trace: Trace | None = None) -> PVI:
    """y(0), y′(0), …, y⁽ⁿ⁻¹⁾(0) dados; L{y⁽ᵏ⁾} = sᵏY − Σ s^{k−1−j}y⁽ʲ⁾(0)."""
    from academic_core.domain.circuits.mathlab import factores_bloques

    trace = trace if trace is not None else Trace()
    if not ec.constantes():
        raise _no("el PVI por Laplace necesita coeficientes constantes")
    p = _coefs_q(ec)
    n = ec.orden
    if len(iniciales) != n:
        raise _error("BAD_INPUT", f"hacen falta {n} condiciones iniciales y(0)…y^({n - 1})(0)")
    y0 = [limpio(c if isinstance(c, expresiones_ast.Expr) else mvexpr_parser.parse(str(c))) for c in iniciales]
    # I(s) = Σₖ aₖ Σ_{j<k} s^{k−1−j}·y⁽ʲ⁾(0)
    I = [expresiones_ast.Num(Fraction(0))] * max(1, n)
    for k in range(1, n + 1):
        for j in range(k):
            pot = k - 1 - j
            I[pot] = limpio(expresiones_ast.Add(I[pot], expresiones_ast.Mul(Q.num(p[k]), y0[j])))
    libre = all(Q.es_cero(c) for c in I)
    Ie = laplace_base._p_expr(I)
    suelto = not isinstance(Ie, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Neg)) and not mvexpr_presentacion.text(Ie).startswith("-")
    izq, der = r"\left(", r"\right)"
    hay_f = not Q.es_cero(ec.f)
    derecha = "F(s)" if hay_f else "0"
    paso(trace, "edo.laplace", "Se transforma la ecuación con sus valores iniciales", rf"\left(<p>\right)Y(s) = {derecha}" if libre else rf"\left(<p>\right)Y(s) - {'<I>' if suelto else izq + '<I>' + der} = {derecha}",
         f"({_texto_poli(p, 's')})·Y(s)" + ("" if libre else f" − {laplace_base._poli_txt(I) if suelto else '(' + laplace_base._poli_txt(I) + ')'}") + f" = {derecha}", p=edo_pasos.polinomio(p, "s"), I=Ie,
         why="L{y⁽ᵏ⁾} = sᵏ·Y(s) − s^(k−1)·y(0) − … − y⁽ᵏ⁻¹⁾(0): derivar pasa a ser multiplicar por s, y los valores iniciales entran solos")
    fracs: list[laplace_base.Fraccion] = []
    if not Q.es_cero(ec.f):
        dentro = Trace()
        F = laplace_directa.transformada(ec.f_texto, ec.t, dentro)
        for x in dentro.steps:                              # cómo sale F(s), solo para quien pide el detalle
            if x.rule != "laplace.resultado":
                trace.add(x.kind, x.rule, x.label, before=x.before, after=x.after, why=x.why, detail="detallado", latex=x.latex)
        paso(trace, "edo.F", "Transformada del segundo miembro", "F(s) = <F>", F=F.expr())
        for fr in F.fracciones:
            if not isinstance(fr.den[0], Fraction):
                raise _no("segundo miembro con exponentes o frecuencias no racionales")
            fracs.append(laplace_base.Fraccion(fr.retardo, fr.num, factores_bloques._p_mul(list(fr.den), p)))
        senal = F.señal
    else:
        senal = None
    if any(not Q.es_cero(c) for c in I):
        fracs.append(laplace_base.Fraccion(expresiones_ast.Num(Fraction(0)), I, list(p)))
    paso(trace, "edo.Y", "Se despeja la transformada de la solución", "Y(s) = <Y>", Y=laplace_directa.Directa(fracs, None, "", None).expr())
    try:
        return _resuelto(ec, p, y0, senal, inversa_fracciones(fracs, ec.t, trace), trace)
    except ValidationError as exc:
        if not str(exc).startswith("EXPRESSION_LIMIT"):
            raise
    # y‴ − y′ + 2y = 0: las raíces por Cardano llenan páginas. La solución se da con decimales, y se dice.
    trace.aviso("edo.larga", "con las raíces exactas de la cúbica la solución ocupa páginas: se escribe con decimales")
    return _resuelto(ec, p, y0, senal, inversa_fracciones(fracs, ec.t, trace, numerica=True), trace)


def _resuelto(ec, p, y0, senal, inv, trace) -> PVI:
    r = PVI(inv, ec.t, _por_tramos(inv, ec.t), "")
    _verifica_pvi(ec, p, y0, inv, senal, trace)
    if len(r.piezas_tramos) > 1:
        trace.regla("edo.solucion", "Escrita por tramos", after="; ".join(f"{mvexpr_presentacion.text(e)} si {a} ≤ {ec.t} < {b}" for a, b, e in r.piezas_tramos), latex=_tramos_tex(r.piezas_tramos, ec.t) if not inv.aproximada else "")
    return r


def inversa_fracciones(fracs: list, t: str, trace: Trace, numerica: bool = False):
    grupos: dict[str, list] = {}
    aproximada = False
    definiciones: list = []
    for fr in fracs:
        grupos.setdefault(mvexpr_presentacion.text(fr.retardo), [fr.retardo, [], []])
        g = grupos[mvexpr_presentacion.text(fr.retardo)]
        cuasi, simb, defs, entera, aprox = (laplace_inversa_parcial.inversa_con_decimales if numerica
                                             else laplace_inversa_parcial.inversa_racional)(fr.num, fr.den)
        g[1] = Q.suma(g[1], cuasi)
        aproximada = aproximada or aprox
        for d in defs:
            if all(mvexpr_presentacion.text(d[1]) != mvexpr_presentacion.text(e) for _, e in definiciones):
                definiciones.append(d)
        for k, c in enumerate(entera):
            if not Q.es_cero(c):
                g[2].append((k, c))
    piezas = sorted(((a, Q.normaliza(c), imp) for a, c, imp in grupos.values()),
                    key=lambda g: float(mvexpr_evaluacion_especiales.valor_real(g[0], {})))
    inv = laplace_inversa_parcial.Inversa(piezas, t, aproximada=aproximada)
    if definiciones:
        if any(isinstance(e, expresiones_ast.RealRoot) for _, e in definiciones):
            trace.regla("edo.abel", "raíces reales exactas del factor irreducible de grado ≥ 5: " +
                        "; ".join(f"{n} = {mvexpr_presentacion.text(e)}" for n, e in definiciones),
                        why="el polinomio y el índice certificados por Sturm definen la raíz; "
                            "residuos A = N(r)/P′(r) calculados en ℚ[r]/(P)")
        else:
            trace.regla("edo.cardano", "raíces exactas de la cúbica irreducible: " + "; ".join(
                f"{n} = {mvexpr_presentacion.text(e)}" for n, e in definiciones),
                why="Cardano o forma trigonométrica; residuos A = N(r)/P′(r)")
    if aproximada:
        trace.aviso("edo.numerica", "un factor irreducible sin raíces reales exactas: residuos "
                    "en raíces numéricas (coeficientes decimales)")
    if not aproximada and not definiciones:
        juntas: dict = {}                                   # el seno y el coseno de la misma frecuencia, en una sola fracción
        for a, cuasi, _ in piezas:
            for x in map(laplace_base.transformada_termino, cuasi):
                clave = mvexpr_presentacion.text(a), " ".join(map(str, x.den))
                juntas[clave] = laplace_base.Fraccion(a, laplace_base._p_suma(juntas[clave].num, x.num) if clave in juntas else x.num, x.den)
        partes = [laplace_directa.Directa([x], None, "", None).expr() for x in juntas.values()]
        if len(partes) > 1:
            suma = partes[0]
            for x in partes[1:]:
                suma = expresiones_ast.Sub(suma, x.arg) if isinstance(x, expresiones_ast.Neg) else expresiones_ast.Add(suma, x)
            if 0 < len(LX.latex_o_vacio(suma)) < 700:
                paso(trace, "edo.simples", "Se parte en fracciones de la tabla", "Y(s) = <Y>", Y=suma)
    escrita = inv.texto().replace("f(t)", "y(t)")
    trace.regla("edo.inversa", "Se vuelve al tiempo con la tabla", after=escrita, latex=_inversa_tex(piezas, t) if not aproximada else "",
                why="cada retraso e^(−as) es un escalón: lo que sigue empieza en t = a" if any(not Q.es_cero(a) for a, _, _ in piezas) else "")
    return inv


def _tramos_tex(tramos: list, t: str) -> str:
    filas = [(LX.latex_o_vacio(e), LX.de_texto(a), "" if b == "+∞" else LX.de_texto(b)) for a, b, e in tramos]
    if any(not e or not a for e, a, _ in filas):
        return ""
    return f"y({t}) = " + r"\begin{cases}" + r" \\ ".join(rf"{e} & {a} \le {t}" + (f" < {b}" if b else "") for e, a, b in filas) + r"\end{cases}"


def _inversa_tex(piezas: list, t: str) -> str:
    """y(t) = … con u(t − a) delante de lo que empieza en a."""
    out = ""
    for a, cuasi, impulsos in piezas:
        if impulsos:
            return ""
        if not cuasi:
            continue
        cero = Q.es_cero(a)
        tiempo = expresiones_ast.Sym(t) if cero else expresiones_ast.Sub(expresiones_ast.Sym(t), a)
        cuerpo = LX.latex_o_vacio(mvexpr_walk.substitute(Q.a_expr(cuasi, t), t, tiempo))
        if not cuerpo:
            return ""
        trozo = cuerpo if cero else rf"u\left({LX.latex_o_vacio(tiempo)}\right)\left({cuerpo}\right)"
        out += (" + " if out else "") + trozo
    return f"y({t}) = {out or '0'}"


def _numero(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    v = None if mvexpr_valor_exacto.exact_value(e) is not None and len(mvexpr_presentacion.text(e)) < 12 else mvexpr_evaluacion_especiales.valor_real(e, {})
    return e if v is None else expresiones_ast.Num(Fraction(v))


def _por_tramos(inv, t: str) -> list:
    cortes = sorted({float(mvexpr_evaluacion_especiales.valor_real(a, {})) for a, _, _ in inv.piezas} | {0.0})
    textos = {float(mvexpr_evaluacion_especiales.valor_real(a, {})): a for a, _, _ in inv.piezas}
    out = []
    for i, c in enumerate(cortes):
        activo: Q.Cuasi = []
        for a, cuasi, _ in inv.piezas:
            av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
            if av <= c + 1e-12:
                activo = Q.suma(activo, Q.desplaza(cuasi, limpio(expresiones_ast.Neg(a))) if av else cuasi)
        hasta = "+∞" if i + 1 == len(cortes) else mvexpr_presentacion.text(textos.get(cortes[i + 1],
                                                                     expresiones_ast.Num(Fraction(0))))
        desde = mvexpr_presentacion.text(textos.get(c, expresiones_ast.Num(Fraction(0))))
        if inv.aproximada:                                  # los números, ya hechos: no e^0,06·cos(0,71) por fracciones de 17 cifras
            activo = [Q.Termino(_numero(x.coef), x.n, x.alfa, x.tipo, x.beta) for x in activo]
        out.append((desde, hasta, Q.a_expr(activo, t)))
    return out


def _verifica_pvi(ec, p, y0, inv, senal, trace) -> None:
    """Exacto en cada tramo: Σaₖy⁽ᵏ⁾ = f; condiciones iniciales; saltos en las deltas."""
    cortes = sorted({float(mvexpr_evaluacion_especiales.valor_real(a, {})) for a, _, _ in inv.piezas} | {0.0} |
                    ({pnt.x for tr in senal.tramos for pnt in (tr.desde, tr.hasta)
                      if pnt is not None and pnt.x > 0} if senal is not None else set()) |
                    ({i.posicion.x for i in senal.impulsos if i.posicion.x > 0}
                     if senal is not None else set()))

    def activo_en(x: float) -> Q.Cuasi:
        y: Q.Cuasi = []
        for a, cuasi, _ in inv.piezas:
            av = float(mvexpr_evaluacion_especiales.valor_real(a, {}))
            if av <= x:
                y = Q.suma(y, Q.desplaza(cuasi, limpio(expresiones_ast.Neg(a))) if av else cuasi)
        return y

    for i, c in enumerate(cortes):
        medio = c + 0.5 if i + 1 == len(cortes) else (c + cortes[i + 1]) / 2
        y = activo_en(medio)
        lhs = _residuo(p, y)
        f_tramo: Q.Cuasi = []
        if senal is not None:
            for tr in senal.tramos:
                if tr.contiene(medio):
                    f_tramo = Q.suma(f_tramo, Q.leer(tr.expr, ec.t))
        dif = Q.normaliza(Q.suma(lhs, Q.escala(f_tramo, expresiones_ast.Num(Fraction(-1)))))
        if dif and (inv.aproximada or any(_es_cardano(x) or any(
                isinstance(n, expresiones_ast.RealRoot) or isinstance(n, expresiones_ast.Root) and n.degree == 3 or
                isinstance(n, expresiones_ast.Call) and n.name == "acos" for n in _nodos(x.coef)) for x in dif)):
            vals = [mvexpr_evaluacion_especiales.valor_real(Q.a_expr(dif, ec.t), {ec.t: medio + d}) for d in (0, 0.1, 0.2)]
            if all(v is not None and abs(v) < 1e-7 for v in vals):
                dif = []
        if dif:
            raise _error("DISCREPANT", f"la solución no verifica la ecuación en el tramo que "
                         f"empieza en {c:g}")
    # condiciones iniciales (en 0⁺, salvo deltas en 0, que saltan y⁽ⁿ⁻¹⁾)
    y = activo_en(0.0)
    d = y
    salto0 = Fraction(0)
    if senal is not None:
        for imp in senal.impulsos:
            if abs(imp.posicion.x) < 1e-12 and imp.orden == 0:
                salto0 = Fraction(mvexpr_valor_exacto.exact_value(imp.area) or 0)
    for j, c in enumerate(y0):
        v = limpio(mvexpr_walk.substitute(Q.a_expr(d, ec.t), ec.t, expresiones_ast.Num(Fraction(0))))
        esperado = c
        if j == ec.orden - 1 and salto0:
            esperado = limpio(expresiones_ast.Add(c, Q.num(salto0 / p[-1])))
        dif0 = limpio(expresiones_ast.Sub(v, esperado))
        v0 = mvexpr_evaluacion_especiales.valor_real(dif0, {})
        if not Q.es_cero(dif0) and not (v0 is not None and abs(v0) < 1e-10):
            raise _error("DISCREPANT", f"y^({j})(0) = {mvexpr_presentacion.text(v)} ≠ {mvexpr_presentacion.text(esperado)}")
        d = Q.deriva(d)
    trace.verificacion("edo.pvi", "Se comprueba: cumple la ecuación" + (f" en cada uno de sus {len(cortes)} tramos" if len(cortes) > 1 else "") + " y los valores iniciales")
    # saltos en las deltas: y⁽ⁿ⁻¹⁾(t₀⁺) − y⁽ⁿ⁻¹⁾(t₀⁻) = A/aₙ
    if senal is not None:
        for imp in senal.impulsos:
            x0 = imp.posicion.x
            if x0 <= 0 or imp.orden:
                continue
            antes, despues = activo_en(x0 - 1e-9), activo_en(x0 + 1e-9)
            for _ in range(ec.orden - 1):
                antes, despues = Q.deriva(antes), Q.deriva(despues)
            va = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(antes, ec.t), {ec.t: x0})
            vd = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(despues, ec.t), {ec.t: x0})
            esperado = float(mvexpr_evaluacion_especiales.valor_real(imp.area, {})) / float(p[-1])
            if va is None or vd is None or abs((vd - va) - esperado) > 1e-9:
                raise _error("DISCREPANT", f"el salto en t = {imp.posicion} no es el de la delta")
        if any(imp.posicion.x > 0 for imp in senal.impulsos):
            trace.verificacion("edo.saltos", "Se comprueba: en cada impulso, la derivada más alta que no es un impulso salta lo que debe",
                               why="se integra la ecuación a través del impulso: el salto es su área entre el primer coeficiente")
