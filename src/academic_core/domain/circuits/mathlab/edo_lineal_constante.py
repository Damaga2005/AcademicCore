# SPDX-License-Identifier: MIT
"""Lineales de coeficientes constantes, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Modo, base_homogenea, General, general, particular_indeterminados, variacion_parametros.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import cuasipolinomios as Q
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
    _a_sec,
    _coefs_q,
    _d,
    _det,
    _eq0,
    _error,
    _es_cardano,
    _es_modo,
    _es_modo_num,
    _no,
    _residuo,
    _residuo_nulo_num,
    _texto_poli,
    limpio,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError


@dataclass
class Modo:
    """tʲ·e^{αt}·f(βt) de la base de soluciones de la homogénea."""

    termino: Q.Termino
    texto_raiz: str




def _alinea(modos, simb_cubicas):
    """Lista simbólica completa: los modos no cúbicos tal cual, los cúbicos nombrados."""
    out = []
    it = iter(simb_cubicas)
    for x in modos:
        nombre_libre = mvexpr_walk.variables(x.alfa) or (x.tipo != "1" and mvexpr_walk.variables(x.beta))
        exacto_irracional = not nombre_libre and _es_cardano(x)
        out.append(next(it) if exacto_irracional else x)
    return out




def base_homogenea(p: list[Fraction], trace: Trace, simb: list | None = None,
                   defs: list | None = None) -> tuple[list[Q.Termino], list[str]]:
    """Modos de p(D)y = 0 y la descripción de cada raíz. ``simb`` recibe los mismos modos
    con las raíces de las cúbicas nombradas (r₁, α₁, β₁) y ``defs`` sus valores exactos."""
    from academic_core.domain.circuits.mathlab import factores_bloques
    from academic_core.domain.circuits.mathlab import cubica as CU

    simb = simb if simb is not None else []
    defs = defs if defs is not None else []

    cero = expresiones_ast.Num(Fraction(0))
    uno = expresiones_ast.Num(Fraction(1))
    modos: list[Q.Termino] = []
    raices: list[str] = []
    for q, m in factores_bloques.factores_irreducibles(p):
        if len(q) == 2:
            r = -q[0]
            raices.append(f"λ = {r}" + (" (doble)" if m == 2 else f" (multiplicidad {m})"
                                        if m > 2 else ""))
            modos.extend(Q.Termino(uno, j, Q.num(r), "1", cero) for j in range(m))
        elif len(q) == 3:
            c0, b = q[0], q[1]
            pr = -b / 2
            w2 = c0 - b * b / 4
            w = limpio(expresiones_ast.Root(2, Q.num(abs(w2))))
            if w2 > 0:
                raices.append(f"λ = {pr} ± {mvexpr_presentacion.text(w)}·i" + (f" (multiplicidad {m})" if m > 1
                                                               else ""))
                for j in range(m):
                    modos.append(Q.Termino(uno, j, Q.num(pr), "cos", w))
                    modos.append(Q.Termino(uno, j, Q.num(pr), "sin", w))
            else:
                raices.append(f"λ = {pr} ± {mvexpr_presentacion.text(w)}" + (f" (multiplicidad {m})" if m > 1
                                                             else ""))
                for j in range(m):
                    modos.append(Q.Termino(uno, j, limpio(expresiones_ast.Add(Q.num(pr), w)), "1", cero))
                    modos.append(Q.Termino(uno, j, limpio(expresiones_ast.Sub(Q.num(pr), w)), "1", cero))
        elif len(q) in (4, 5):
            # cúbica (Cardano / forma trigonométrica) o cuártica (Ferrari) irreducible, exacto
            for r in CU.raices_irreducible(q):
                if r[0] == "real":
                    n = f"r{1 + sum(1 for d in defs if d[0].startswith('r'))}"
                    defs.append((n, r[1]))
                    raices.append(f"λ = {n}" + (f" (multiplicidad {m})" if m > 1 else ""))
                    for j in range(m):
                        modos.append(Q.Termino(uno, j, r[1], "1", cero))
                        simb.append(Q.Termino(uno, j, expresiones_ast.Sym(n), "1", cero))
                else:
                    k = 1 + sum(1 for d in defs if d[0].startswith("α"))
                    an, bn = f"α{k}", f"β{k}"
                    defs += [(an, r[1]), (bn, r[2])]
                    raices.append(f"λ = {an} ± {bn}·i" + (f" (multiplicidad {m})" if m > 1 else ""))
                    for j in range(m):
                        for tipo in ("cos", "sin"):
                            modos.append(Q.Termino(uno, j, r[1], tipo, r[2]))
                            simb.append(Q.Termino(uno, j, expresiones_ast.Sym(an), tipo, expresiones_ast.Sym(bn)))
            trace.regla("edo.cardano", f"{_texto_poli(q)} = 0 es irreducible sobre ℚ: raíces "
                        "exactas por Cardano (o forma trigonométrica si las tres son reales): " +
                        "; ".join(f"{n} = {mvexpr_presentacion.text(e)}" for n, e in defs),
                        why="x = y − a/3 deja y³ + py + q; Δ = (q/2)² + (p/3)³ decide la fórmula")
            continue
        elif len(q) - 1 >= 5:
            # Abel–Ruffini prohíbe la fórmula por radicales, no la raíz exacta:
            # «la k-ésima raíz real de q» (expresiones_ast.RealRoot, índice certificado por Sturm).
            from academic_core.domain.circuits.mathlab import raices as RZ

            VAR = "x"
            grado = len(q) - 1
            ceros = RZ.raices_polinomio(q, var=VAR)
            if len(ceros.raices) != grado or any(not isinstance(r.valor, expresiones_ast.RealRoot)
                                                 for r in ceros.raices):
                raise _no(f"el factor irreducible {_texto_poli(q)} de grado {grado} tiene raíces "
                          "complejas: el motor no las representa como raíces reales exactas")
            # oráculo independiente: las raíces numéricas del camino anterior
            viejas = factores_bloques._raices_complejas([c / p[-1] for c in p])
            for r in ceros.raices:
                if not any(abs(complex(r.x) - z) < 1e-7 * max(1.0, abs(z)) for z in viejas):
                    raise _no(f"la raíz exacta {mvexpr_presentacion.text(r.valor)} no concuerda con las raíces "
                              "numéricas del polinomio característico")
            nombres = []
            for r in ceros.raices:
                nombre = f"r{1 + sum(1 for d in defs if d[0].startswith('r'))}"
                nombres.append(nombre)
                defs.append((nombre, r.valor))
                raices.append(f"λ = {nombre} (raíz {r.valor.indice} de {_texto_poli(q)}, "
                              f"≈ {r.x:.6g})" + (f" (multiplicidad {m})" if m > 1 else ""))
                for j in range(m):
                    modos.append(Q.Termino(uno, j, r.valor, "1", cero))
                    simb.append(Q.Termino(uno, j, expresiones_ast.Sym(nombre), "1", cero))
            trace.regla("edo.abel", f"{_texto_poli(q)} = 0 es irreducible de grado {grado}: "
                        "no hay fórmula por radicales (Abel–Ruffini), pero sus raíces reales "
                        "son exactas como «k-ésima raíz de q», con índice certificado por Sturm: " +
                        "; ".join(f"{n} = {mvexpr_presentacion.text(e)}" for n, e in defs[-len(nombres):]),
                        why="la raíz exacta es el propio polinomio más su índice; se comprueba "
                            "que cada raíz certificada coincide con una raíz numérica de p y que "
                            "todas las raíces de q son reales (las complejas no caben en RealRoot)")
            continue
        else:
            raise _no(f"el polinomio característico tiene el factor irreducible "
                      f"{_texto_poli(q)} sin representación exacta: no se devuelve un resultado "
                      "numérico etiquetado como exacto")
    if defs and len(simb) < len(modos):
        # los modos de factores lineales y cuadráticos son iguales en las dos listas
        simb[:] = _alinea(modos, simb)
    trace.regla("edo.caracteristico", f"p(λ) = {_texto_poli(p)} = 0: " + "; ".join(raices),
                why="y = e^(λt) es solución si y solo si p(λ) = 0; una raíz de multiplicidad "
                    "m da tʲe^(λt), j < m; un par complejo p ± iω da e^(pt)cos ωt y e^(pt)sen ωt")
    return modos, raices


def _modo_texto(x: Q.Termino, t: str) -> str:
    return mvexpr_presentacion.text(Q.a_expr([Q.Termino(expresiones_ast.Num(Fraction(1)), x.n, x.alfa, x.tipo, x.beta)], t))


# ---------------------------------------------------------------------------
# solución general (coeficientes constantes)
# ---------------------------------------------------------------------------


@dataclass
class General:
    homogenea: list           # modos
    particular: object        # Q.Cuasi o expresiones_ast.Expr
    metodo: str
    prueba: str = ""
    t: str = "t"
    aproximada: bool = False
    simbolicos: list = field(default_factory=list)
    definiciones: list = field(default_factory=list)

    def texto(self) -> str:
        t = self._texto()
        if self.definiciones:
            t += " donde " + "; ".join(f"{n} = {mvexpr_presentacion.text(e)}" for n, e in self.definiciones)
        if self.aproximada:
            t = laplace_base.decimales(t) + " (raíces del característico numéricas)"
        return t

    def _texto(self) -> str:
        base = self.simbolicos if self.simbolicos else self.homogenea
        yh = " + ".join(f"C{i + 1}·{_modo_texto(m, self.t)}" for i, m in enumerate(base))
        if isinstance(self.particular, list):
            yp = mvexpr_presentacion.text(Q.a_expr(self.particular, self.t)) if self.particular else "0"
        else:
            yp = mvexpr_presentacion.text(self.particular)
        if yp == "0":
            return f"y = {yh}"
        return f"y = {yh} + {yp}"










def general(ec: Ecuacion, trace: Trace | None = None) -> General:
    """Solución general de una lineal de coeficientes constantes."""
    trace = trace if trace is not None else Trace()
    if not ec.constantes():
        raise _no("la solución general por el característico necesita coeficientes constantes")
    p = _coefs_q(ec)
    simb: list = []
    defs: list = []
    try:
        modos, _ = base_homogenea(p, trace, simb, defs)
    except UnsupportedError as exc:
        if "grado ≥ 4" not in str(exc) and "grado ≥ 3" not in str(exc):
            raise
        return _general_numerica(ec, p, trace)
    if Q.es_cero(ec.f):
        trace.regla("edo.homogenea", "segundo miembro nulo: y = yₕ")
        return General(modos, [], "homogénea", t=ec.t, simbolicos=simb if defs else [],
                       definiciones=defs)
    try:
        fq = Q.leer(ec.f, ec.t)
    except UnsupportedError:
        fq = None
    if fq is not None:
        yp = particular_indeterminados(p, fq, modos, ec.t, trace)
        res = Q.normaliza(Q.suma(_residuo(p, yp), Q.escala(fq, expresiones_ast.Num(Fraction(-1)))))
        if res and not _residuo_nulo_num(res, ec.t):
            raise _error("DISCREPANT", "la particular no verifica la ecuación")
        trace.verificacion("edo.particular", "Σ aₖ·y_p⁽ᵏ⁾ = f exactamente (álgebra de "
                           "cuasipolinomios)", why="sustitución en la ecuación")
        return General(modos, yp, "coeficientes indeterminados", t=ec.t,
                       simbolicos=simb if defs else [], definiciones=defs)
    yp = variacion_parametros(ec, modos, trace)
    return General(modos, yp, "variación de parámetros", t=ec.t)


def _general_numerica(ec: Ecuacion, p: list[Fraction], trace: Trace) -> General:
    """Característico con un factor irreducible de grado ≥ 3: raíces numéricas
    (Durand-Kerner) y la particular por residuos numéricos de F/p."""
    from academic_core.domain.circuits.mathlab import factores_bloques

    cero = expresiones_ast.Num(Fraction(0))
    uno = expresiones_ast.Num(Fraction(1))
    raices = factores_bloques._raices_complejas([c / p[-1] for c in p])
    modos: list[Q.Termino] = []
    vistos: list[complex] = []
    for r in sorted(raices, key=lambda z: (round(z.real, 9), -z.imag)):
        if any(abs(r - v) < 1e-7 or abs(r.conjugate() - v) < 1e-7 for v in vistos):
            continue
        m = sum(1 for z in raices if abs(z - r) < 1e-6)
        vistos.append(r)
        if abs(r.imag) < 1e-12:
            modos.extend(Q.Termino(uno, j, expresiones_ast.Num(Fraction(r.real)), "1", cero) for j in range(m))
        else:
            b = expresiones_ast.Num(Fraction(abs(r.imag)))
            for j in range(m):
                modos.append(Q.Termino(uno, j, expresiones_ast.Num(Fraction(r.real)), "cos", b))
                modos.append(Q.Termino(uno, j, expresiones_ast.Num(Fraction(r.real)), "sin", b))
    trace.aviso("edo.caracteristico_numerico", f"p(λ) = {_texto_poli(p)} tiene un factor "
                "irreducible de grado ≥ 3: raíces numéricas " + ", ".join(
                    f"{z.real:.10g}" + (f" ± {abs(z.imag):.10g}i" if abs(z.imag) > 1e-12 else "")
                    for z in vistos))
    if Q.es_cero(ec.f):
        return General(modos, [], "homogénea (raíces numéricas)", t=ec.t, aproximada=True)
    fq = Q.leer(ec.f, ec.t)
    total: Q.Cuasi = []
    for x in fq:
        fr = laplace_base.transformada_termino(x)
        den = factores_bloques._p_mul(list(fr.den), list(p))
        total = Q.suma(total, laplace_inversa_parcial.inversa_numerica(fr.num, den))

    def es_modo(x):
        for m in modos:
            if m.n == x.n and abs(float(mvexpr_evaluacion_especiales.valor_real(m.alfa, {})) -
                                  float(mvexpr_evaluacion_especiales.valor_real(x.alfa, {}))) < 1e-7 and \
                    (m.tipo == "1") == (x.tipo == "1") and (
                        x.tipo == "1" or abs(float(mvexpr_evaluacion_especiales.valor_real(m.beta, {})) -
                                             float(mvexpr_evaluacion_especiales.valor_real(x.beta, {}))) < 1e-7):
                return True
        return False
    yp = Q.normaliza([x for x in total if not es_modo(x)])
    # comprobación numérica: Σaₖy_p⁽ᵏ⁾ − f en puntos
    res = Q.suma(_residuo(p, yp), Q.escala(fq, expresiones_ast.Num(Fraction(-1))))
    for tv in (0.3, 1.1, 2.2):
        v = mvexpr_evaluacion_especiales.valor_real(Q.a_expr(res, ec.t), {ec.t: tv}) if res else 0.0
        if v is not None and abs(v) > 1e-7:
            raise _error("DISCREPANT", "la particular numérica no verifica la ecuación")
    trace.verificacion("edo.particular_num", "Σaₖ·y_p⁽ᵏ⁾ − f ≈ 0 en 3 puntos (coeficientes "
                       "numéricos)", why="sustitución")
    return General(modos, yp, "residuos numéricos", t=ec.t, aproximada=True)


def particular_indeterminados(p: list[Fraction], fq: Q.Cuasi, modos: list[Q.Termino], t: str,
                              trace: Trace) -> Q.Cuasi:
    """y_p con la forma de prueba tˢ·Pₘ(t)·e^{αt}·(cos, sen): L⁻¹{F/p} sin los modos
    homogéneos (es la única particular de esa forma)."""
    from academic_core.domain.circuits.mathlab import factores_bloques

    # forma de prueba, por grupo (α, β) del segundo miembro
    grupos: dict[tuple, int] = {}
    for x in fq:
        clave = (mvexpr_presentacion.text(x.alfa), mvexpr_presentacion.text(x.beta) if x.tipo != "1" else "0")
        grupos[clave] = max(grupos.get(clave, 0), x.n)
    formas = []
    for (al, be), m in grupos.items():
        alfa = mvexpr_parser.parse(al)
        beta = mvexpr_parser.parse(be)
        s = sum(1 for x in modos if x.n == 0 and Q.es_cero(limpio(expresiones_ast.Sub(x.alfa, alfa))) and
                (x.tipo == "1" if be == "0" else x.tipo == "cos" and
                 Q.es_cero(limpio(expresiones_ast.Sub(x.beta, beta)))))
        mult = sum(1 for x in modos if Q.es_cero(limpio(expresiones_ast.Sub(x.alfa, alfa))) and
                   (x.tipo == "1" if be == "0" else x.tipo == "cos" and
                    Q.es_cero(limpio(expresiones_ast.Sub(x.beta, beta)))))
        poli = " + ".join(f"A{k}·t^{k}" if k > 1 else ("A1·t" if k == 1 else "A0")
                          for k in range(m + 1))
        trig = "" if be == "0" else f"·(cos({be}·t), sen({be}·t))"
        ex = "" if al == "0" else f"·e^({al}·t)"
        pre = "" if mult == 0 else f"t^{mult}·" if mult > 1 else "t·"
        formas.append(f"{pre}({poli}){ex}{trig}" + (
            f" — resonancia: {al}{' ± ' + be + 'i' if be != '0' else ''} es raíz de "
            f"multiplicidad {mult}" if mult else ""))
        _ = s
    trace.regla("edo.forma_prueba", "y_p = " + "; ".join(formas),
                why="coeficientes indeterminados: misma forma que f, multiplicada por tˢ con s la "
                    "multiplicidad de α ± iβ como raíz del característico")
    # coeficientes: L⁻¹{F(s)/p(s)} con condiciones nulas, sin los modos homogéneos
    total: Q.Cuasi = []
    for x in fq:
        fr = laplace_base.transformada_termino(x)
        if not isinstance(fr.den[0], Fraction):
            raise _no("exponente o frecuencia no racional en el segundo miembro: la forma de "
                      "prueba no tiene raíces exactas en ℚ[s]")
        den = factores_bloques._p_mul(list(fr.den), list(p))
        g, _, _, _, _ = laplace_inversa_parcial.inversa_racional(fr.num, den)
        total = Q.suma(total, g)
    yp = [x for x in total if not _es_modo(x, modos) and not _es_modo_num(x, modos)]
    yp = Q.normaliza(yp)
    trace.regla("edo.coeficientes", f"y_p = {mvexpr_presentacion.text(Q.a_expr(yp, t))}",
                why="los coeficientes A₀, A₁… se obtienen exactos (sistema lineal equivalente: "
                    "fracciones simples de F(s)/p(s) quitando los modos de la homogénea)")
    return yp


def variacion_parametros(ec: Ecuacion, modos: list[Q.Termino], trace: Trace) -> expresiones_ast.Expr:
    """y_p = Σ yᵢ·∫Wᵢ·f/(aₙ·W) (Cramer sobre el sistema del Wronskiano)."""
    from academic_core.domain.circuits.mathlab import integracion_metodos
    from academic_core.domain.circuits.mathlab import multiple as MI

    n = ec.orden
    if len(modos) != n:
        raise _error("INTERNAL", "la base de la homogénea no tiene n funciones")
    if all(isinstance(m, Q.Termino) for m in modos):
        ys = [[m] for m in modos]
        filas = []
        for i in range(n):
            filas.append([Q.a_expr(y, ec.t) for y in ys])
            ys = [Q.deriva(y) for y in ys]
        base_expr = [Q.a_expr([m], ec.t) for m in modos]
    else:
        base_expr = list(modos)
        filas = []
        actual = base_expr
        for i in range(n):
            filas.append(actual)
            actual = [_d(f, ec.t) for f in actual]
    W = MI._limpio(_det(filas))
    trace.regla("edo.wronskiano", f"W = {mvexpr_presentacion.text(W)}",
                why="Wronskiano de la base: no se anula, así que el sistema de Cramer es único")
    an = ec.coefs[n]
    total = None
    for i in range(n):
        Wi_filas = [list(f) for f in filas]
        for r in range(n):
            Wi_filas[r][i] = expresiones_ast.Num(Fraction(1 if r == n - 1 else 0))
        Wi = MI._limpio(_det(Wi_filas))
        bruto = expresiones_ast.Div(expresiones_ast.Mul(Wi, ec.f), expresiones_ast.Mul(an, W))
        integrando = _simplifica_trig(bruto)
        candidatos = [integrando]
        try:
            sc = _cancela_producto(_a_seno_coseno(MI._limpio(bruto)))
            candidatos.append(_pitagoras_partido(sc))
        except Exception:  # noqa: BLE001
            pass
        primitivas = []
        ultimo = None
        for cand in candidatos:
            try:
                primitivas.append((MI._limpio(integracion_metodos.primitiva(cand, ec.t)), cand))
            except Exception as exc:  # noqa: BLE001
                ultimo = exc
        if not primitivas:
            raise _no(f"variación de parámetros: sin primitiva exacta de "
                      f"{mvexpr_presentacion.text(integrando)} ({ultimo})")
        ci, integrando = min(primitivas, key=lambda p_: len(mvexpr_presentacion.text(p_[0])))
        trace.regla("edo.variacion", f"C{i + 1}′ = {mvexpr_presentacion.text(integrando)} ⇒ C{i + 1} = "
                    f"{mvexpr_presentacion.text(ci)}", why="Cramer: Cᵢ′ = Wᵢ·f/(aₙ·W)")
        term = expresiones_ast.Mul(ci, base_expr[i])
        total = term if total is None else expresiones_ast.Add(total, term)
    yp = _sin_modos(MI._limpio(total), modos, ec.t)
    _verifica_simbolica(ec, yp, trace)
    return yp


def _sin_modos(yp: expresiones_ast.Expr, modos: list, t: str) -> expresiones_ast.Expr:
    """Quita de y_p los sumandos c·(modo de la homogénea): ya están en C₁y₁ + C₂y₂."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    sumandos = []

    def aplana(e, signo):
        if isinstance(e, expresiones_ast.Add):
            aplana(e.left, signo)
            aplana(e.right, signo)
        elif isinstance(e, expresiones_ast.Sub):
            aplana(e.left, signo)
            aplana(e.right, -signo)
        elif isinstance(e, expresiones_ast.Neg):
            aplana(e.arg, -signo)
        else:
            sumandos.append(e if signo > 0 else expresiones_ast.Neg(e))
    aplana(yp, 1)
    fs = [Q.a_expr([m], t) if isinstance(m, Q.Termino) else m for m in modos]
    quedan = []
    for s_ in sumandos:
        absorbido = False
        for f in fs:
            try:
                ratio = MI._limpio(expresiones_ast.Div(s_, f))
            except Exception:  # noqa: BLE001
                continue
            if not mvexpr_walk.depends(ratio, t):
                absorbido = True
                break
        if not absorbido:
            quedan.append(s_)
    if not quedan:
        return expresiones_ast.Num(Fraction(0))
    r = quedan[0]
    for q in quedan[1:]:
        r = expresiones_ast.Add(r, q)
    return MI._limpio(r)


def _a_seno_coseno(e):
    """tan, sec, csc, cot → cocientes de sen y cos (para poder cancelar)."""
    if isinstance(e, expresiones_ast.Call) and len(e.args) == 1:
        a = _a_seno_coseno(e.args[0])
        s_, c_ = expresiones_ast.Call("sin", (a,)), expresiones_ast.Call("cos", (a,))
        uno = expresiones_ast.Num(Fraction(1))
        tabla = {"tan": expresiones_ast.Div(s_, c_), "sec": expresiones_ast.Div(uno, c_), "csc": expresiones_ast.Div(uno, s_),
                 "cot": expresiones_ast.Div(c_, s_)}
        return tabla.get(e.name, expresiones_ast.Call(e.name, (a,)))
    if isinstance(e, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return type(e)(_a_seno_coseno(e.left), _a_seno_coseno(e.right))
    if isinstance(e, expresiones_ast.Neg):
        return expresiones_ast.Neg(_a_seno_coseno(e.arg))
    if isinstance(e, expresiones_ast.Pow):
        return expresiones_ast.Pow(_a_seno_coseno(e.base), e.exponent)
    return e


def _cancela_producto(e):
    """Producto/cociente de factores: los factores iguales arriba y abajo se cancelan."""
    coef = Fraction(1)
    exps: dict[str, list] = {}

    def recoge(n, k):
        nonlocal coef
        if isinstance(n, expresiones_ast.Mul):
            recoge(n.left, k)
            recoge(n.right, k)
        elif isinstance(n, expresiones_ast.Div):
            recoge(n.left, k)
            recoge(n.right, -k)
        elif isinstance(n, expresiones_ast.Neg):
            coef = -coef
            recoge(n.arg, k)
        elif isinstance(n, expresiones_ast.Pow) and mvexpr_valor_exacto.exact_value(n.exponent) is not None and \
                not mvexpr_walk.variables(n.exponent):
            recoge(n.base, k * Fraction(mvexpr_valor_exacto.exact_value(n.exponent)))
        elif mvexpr_valor_exacto.exact_value(n) is not None and not mvexpr_walk.variables(n):
            coef *= Fraction(mvexpr_valor_exacto.exact_value(n)) ** int(k) if Fraction(k).denominator == 1 else 1
            if Fraction(k).denominator != 1:
                exps.setdefault(mvexpr_presentacion.text(n), [n, Fraction(0)])[1] += k
        else:
            exps.setdefault(mvexpr_presentacion.text(n), [n, Fraction(0)])[1] += k
    recoge(e, Fraction(1))
    num: expresiones_ast.Expr = Q.num(coef)
    den: expresiones_ast.Expr = expresiones_ast.Num(Fraction(1))
    for base, k in exps.values():
        if k > 0:
            num = expresiones_ast.Mul(num, base if k == 1 else expresiones_ast.Pow(base, Q.num(k)))
        elif k < 0:
            den = expresiones_ast.Mul(den, base if k == -1 else expresiones_ast.Pow(base, Q.num(-k)))
    return limpio(Q.pliega(expresiones_ast.Div(num, den)))


def _pitagoras_partido(e):
    """sen²u/cos u → 1/cos u − cos u (y cos²u/sen u igual): integrandos de tabla."""
    def cambia(n):
        if isinstance(n, expresiones_ast.Pow) and isinstance(n.base, expresiones_ast.Call) and n.base.name == "sin" and \
                mvexpr_valor_exacto.exact_value(n.exponent) == 2:
            c = expresiones_ast.Call("cos", n.base.args)
            return expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), expresiones_ast.Pow(c, expresiones_ast.Num(2)))
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
            return type(n)(cambia(n.left), cambia(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(cambia(n.arg))
        return n
    partes = []

    def aplana(n, signo):
        if isinstance(n, expresiones_ast.Add):
            aplana(n.left, signo)
            aplana(n.right, signo)
        elif isinstance(n, expresiones_ast.Sub):
            aplana(n.left, signo)
            aplana(n.right, -signo)
        elif isinstance(n, expresiones_ast.Neg):
            aplana(n.arg, -signo)
        else:
            partes.append(n if signo > 0 else expresiones_ast.Neg(n))
    def reparte(n):
        """a·(b ± c)/d → a·b/d ± a·c/d (también con denominador variable)."""
        n = laplace_directa._expande(n)
        if isinstance(n, expresiones_ast.Div):
            num = reparte(n.left)
            if isinstance(num, (expresiones_ast.Add, expresiones_ast.Sub)):
                return type(num)(reparte(expresiones_ast.Div(num.left, n.right)),
                                 reparte(expresiones_ast.Div(num.right, n.right)))
            if isinstance(num, expresiones_ast.Neg):
                return expresiones_ast.Neg(reparte(expresiones_ast.Div(num.arg, n.right)))
            return expresiones_ast.Div(num, n.right)
        if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub)):
            return type(n)(reparte(n.left), reparte(n.right))
        if isinstance(n, expresiones_ast.Neg):
            return expresiones_ast.Neg(reparte(n.arg))
        return n
    aplana(reparte(cambia(e)), 1)
    if not partes:
        return e
    total = None
    for p_ in partes:
        q = _cancela_producto(p_)
        total = q if total is None else expresiones_ast.Add(total, q)
    return _a_sec(limpio(total))




def _simplifica_trig(e):
    from academic_core.domain.circuits.mathlab import fourier as FO
    from academic_core.domain.circuits.mathlab import multiple as MI

    base = MI._limpio(e)
    candidatas = [base]
    try:
        sc = _a_seno_coseno(base)
        candidatas.append(_cancela_producto(sc))
        candidatas.append(FO.cancela(sc))
        candidatas.append(_pitagoras_partido(_cancela_producto(sc)))
    except Exception:  # noqa: BLE001
        pass
    from academic_core.domain.circuits.mathlab import verify as V

    buenas = [c for c in candidatas if c is base or V.numeric_agreement(c, base)[0]]
    return min(buenas, key=lambda c: len(mvexpr_presentacion.text(c)))


def _verifica_diferencias(ec: Ecuacion, y: expresiones_ast.Expr, trace: Trace) -> None:
    """Σ aₖ·y⁽ᵏ⁾ − f en puntos con derivadas por diferencias centrales (h = 10⁻³)."""
    h = 1e-3
    probados = malos = 0
    for tv in (0.31, 0.47, 0.62):
        def yv(x):
            v = mvexpr_evaluacion_especiales.valor_real(y, {ec.t: x})
            if v is None:
                raise ValueError
            return v
        try:
            ders = [yv(tv)]
            for k in range(1, ec.orden + 1):
                # k-ésima diferencia central
                tot = 0.0
                for j in range(k + 1):
                    tot += (-1) ** j * math.comb(k, j) * yv(tv + (k / 2 - j) * h)
                ders.append(tot / h ** k)
            lhs = sum(float(mvexpr_evaluacion_especiales.valor_real(a, {ec.t: tv})) * d for a, d in zip(ec.coefs, ders))
            rhs = float(mvexpr_evaluacion_especiales.valor_real(ec.f, {ec.t: tv}))
        except (ValueError, TypeError):
            continue
        probados += 1
        if abs(lhs - rhs) > 1e-4 * max(1.0, abs(rhs), abs(lhs)):
            malos += 1
    if malos or probados < 2:
        raise _error("DISCREPANT", "la solución no verifica la ecuación (diferencias finitas)")
    trace.verificacion("edo.diferencias", f"la ecuación se cumple en {probados} puntos con "
                       "derivadas por diferencias centrales", why="comprobación numérica: las "
                       "derivadas simbólicas crecían demasiado")




def _verifica_simbolica(ec: Ecuacion, y: expresiones_ast.Expr, trace: Trace) -> None:
    """Σ aₖ·y⁽ᵏ⁾ − f ≡ 0 (equivalencia exacta, o en puntos si no se puede)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import verify as V

    d = y
    total = None
    try:
        for k, a in enumerate(ec.coefs):
            term = expresiones_ast.Mul(a, d)
            total = term if total is None else expresiones_ast.Add(total, term)
            if k < ec.orden:
                d = DM.differentiate(d, ec.t)
        ok = _eq0(expresiones_ast.Sub(total, ec.f))
    except Exception:  # noqa: BLE001 - las derivadas crecen demasiado: diferencias finitas
        _verifica_diferencias(ec, y, trace)
        return
    if not ok:
        # exponentes irracionales (t^(√2 − 1)) que la equivalencia exacta no cierra:
        # el residuo en cinco puntos del dominio, relativo al tamaño de los términos
        malos = probados = 0
        for tv in (0.37, 0.81, 1.3, 2.2, 2.9):
            env = {ec.t: tv}
            for v in mvexpr_walk.variables(total) - {ec.t}:
                env[v] = 1.1
            r1, r2 = mvexpr_evaluacion_especiales.valor_real(total, env), mvexpr_evaluacion_especiales.valor_real(ec.f, env)
            if r1 is None or r2 is None:
                continue
            probados += 1
            if abs(r1 - r2) > 1e-9 * max(1.0, abs(r2), abs(r1)):
                malos += 1
        if malos or probados < 3:
            raise _error("DISCREPANT", "la solución no verifica la ecuación")
        trace.verificacion("edo.sustitucion_puntos", "la solución sustituida da el segundo "
                           f"miembro en {probados} puntos (la equivalencia simbólica no cierra "
                           "con exponentes irracionales)", why="definición de solución")
        return
    _ = V
    trace.verificacion("edo.sustitucion", "la solución sustituida da el segundo miembro "
                       "(equivalencia exacta)", why="definición de solución")
