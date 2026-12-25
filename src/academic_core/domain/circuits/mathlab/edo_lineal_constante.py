# SPDX-License-Identifier: MIT
"""Lineales de coeficientes constantes, en el bloque escindido de ``edo.py``.

Spec: MATH_LAB ML-8, §4.5 ecuaciones diferenciales ordinarias (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Modo, base_homogenea, General, general, particular_indeterminados, variacion_parametros.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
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
    _a_sec,
    _bonito,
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
    trace.regla("edo.caracteristico", "Ecuación característica y sus raíces", after=f"{_texto_poli(p)} = 0: " + "; ".join(raices),
                latex=edo_pasos.polinomio(p) + r" = 0 \;\Rightarrow\; " + r",\ ".join(_raiz_tex(r) for r in raices) if all(map(_raiz_tex, raices)) else "",
                why="e^(λt) es solución si y solo si λ es raíz; una raíz de multiplicidad m da también t·e^(λt)… hasta t^(m − 1), y un par a ± bi da e^(at)·cos(bt) y e^(at)·sen(bt)")
    return modos, raices


def _por(k: str, t: str) -> str:
    """k·t sin el 1 delante."""
    return t if k == "1" else f"-{t}" if k == "-1" else f"({k})*{t}" if re.search(r"[+\-]", k[1:]) else f"{k}*{t}"


def _raiz_tex(raiz: str) -> str:
    """«λ = -2 (doble)» en fórmula, o vacío si no se puede leer."""
    m = re.fullmatch(r"λ = (.+?)(?: ± (.+?)(·i)?)?( \(.+\))?", raiz)
    if not m:
        return ""
    a, b = LX.de_texto(m[1].replace("·", "*")), LX.de_texto(m[2].replace("·", "*")) if m[2] else ""
    if not a or m[2] and not b:
        return ""
    par = (("" if a == "0" else a + " ") + r"\pm " + (b if not m[3] else r"\mathrm{i}" if b == "1" else b + r"\,\mathrm{i}")) if m[2] else a
    return r"\lambda = " + par + (rf"\text{{{m[4]}}}" if m[4] else "")


def _base_tex(modos: list, t: str = "t") -> str:
    partes = []
    for i, m in enumerate(modos):
        e = Q.a_expr([Q.Termino(expresiones_ast.Num(Fraction(1)), m.n, m.alfa, m.tipo, m.beta)], t)
        uno = not mvexpr_walk.depends(e, t)
        trozo = LX.latex_o_vacio(e)
        if not trozo:
            return ""
        partes.append(f"C_{{{i + 1}}}" + ("" if uno else r"\," + trozo))
    return "y_h = " + " + ".join(partes)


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
        return t + self.prueba

    def _texto(self) -> str:
        base = self.simbolicos if self.simbolicos else self.homogenea
        yh = " + ".join(f"C{i + 1}·{m}" if m != "1" else f"C{i + 1}" for i, m in enumerate(_modo_texto(m, self.t) for m in base))
        if isinstance(self.particular, list):
            yp = mvexpr_presentacion.text(Q.a_expr(self.particular, self.t)) if self.particular else "0"
        else:
            yp = mvexpr_presentacion.text(self.particular)
        if yp == "0":
            return f"y = {yh}"
        return f"y = {yh} + {yp}"










def _raiz_positiva(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """√e con los parámetros positivos: √(c·Π vᵃ) = √c·Π v^(a/2) si los exponentes son pares."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        R = multiple_integrando._racional(e)
        num, den = (R.left, R.right) if isinstance(R, expresiones_ast.Div) else (R, expresiones_ast.Num(Fraction(1)))
        pn, pd = P.as_poly(num), P.as_poly(den)
    except Exception:  # noqa: BLE001
        return _bonito(expresiones_ast.Root(2, e))
    if len(pn) == 1 and len(pd) == 1:
        (mn, cn), = pn.items()
        (md, cd), = pd.items()
        if all(k % 2 == 0 for _, k in mn) and all(k % 2 == 0 for _, k in md) and cn > 0 and cd > 0:
            raiz_n = P.to_expr({tuple((v, k // 2) for v, k in mn): Fraction(1)})
            raiz_d = P.to_expr({tuple((v, k // 2) for v, k in md): Fraction(1)})
            c = _bonito(expresiones_ast.Root(2, Q.num(cn / cd)))
            return _bonito(expresiones_ast.Div(expresiones_ast.Mul(c, raiz_n), raiz_d))
    return _bonito(expresiones_ast.Root(2, e))


def _con_letras(ec: Ecuacion, trace: Trace) -> General | None:
    """y″ + w²·y = 0, m·x″ + k·x = F: segundo orden sin término en y′ y con constantes sin valor, que se toman positivas."""
    A = expresiones_ast
    letras = sorted({v for c in ec.coefs if c is not None for v in mvexpr_walk.variables(c)})
    if not letras or ec.orden != 2:
        return None
    c, b, a = (Q.limpio(x) for x in ec.coefs)
    if not Q.es_cero(b):
        from academic_core.domain.circuits.mathlab import oscilador_con_letras

        return oscilador_con_letras.resuelve(a, b, c, ec.f, ec.t, trace)
    signos = set()
    for semilla in range(1, 13):
        env = {v: 0.17 + (semilla * (i + 2) * 0.7548) % 3 for i, v in enumerate(letras)}
        v = mvexpr_evaluacion_especiales.valor_real(A.Div(c, a), env)
        signos.add(0 if v is None or v == 0 else 1 if v > 0 else -1)
    if signos not in ({1}, {-1}) :
        raise _no(f"con {', '.join(letras)} sin valor no hay una sola solución general: dales un número")
    r = _raiz_positiva(Q.limpio(A.Div(c, a) if signos == {1} else A.Neg(A.Div(c, a))))
    cero, uno = A.Num(Fraction(0)), A.Num(Fraction(1))
    modos = [Q.Termino(uno, 0, cero, "cos", r), Q.Termino(uno, 0, cero, "sin", r)] if signos == {1} else \
        [Q.Termino(uno, 0, r, "1", cero), Q.Termino(uno, 0, Q.limpio(A.Neg(r)), "1", cero)]
    yp, donde = cero if Q.es_cero(ec.f) else Q.limpio(A.Div(ec.f, c)), []
    if mvexpr_walk.depends(ec.f, ec.t):
        from academic_core.domain.circuits.mathlab import edo_forzada_con_letras

        yp, donde = edo_forzada_con_letras.particular_o_no(a, b, c, ec.f, ec.t)
        letras = sorted({*letras, *(v for v in mvexpr_walk.variables(ec.f) - {ec.t} if any(re.search(rf"(?<![^\W\d_]){v}(?![^\W\d_])", d) for d in donde))})
        trace.regla("edo.particular", f"Solución particular: {mvexpr_presentacion.text(yp)}", why="se prueba una función de la misma forma que el segundo miembro y se igualan los coeficientes")
    y = A.Add(Q.a_expr([Q.Termino(A.Num(Fraction(2 + i)), m.n, m.alfa, m.tipo, m.beta) for i, m in enumerate(modos)], ec.t), yp)
    raiz = mvexpr_presentacion.text(r)
    trace.regla("edo.caracteristico", f"{mvexpr_presentacion.text(a)}·λ² + ({mvexpr_presentacion.text(c)}) = 0 ⇒ λ = ±{raiz}" + ("·i" if signos == {1} else ""),
                why="con las letras positivas, λ² " + ("es negativo: senos y cosenos" if signos == {1} else "es positivo: dos exponenciales"))
    _verifica_simbolica(ec, y, trace)
    return General(modos, yp, "característico con letras", t=ec.t, prueba=" (" + ", ".join(f"{v} > 0" for v in letras) + "".join(f", {d}" for d in donde) + ")")


def pvi_con_letras(ec: Ecuacion, iniciales: list, trace: Trace) -> str:
    """El mismo caso con y(0) e y′(0): x″ + w²·x = 0, x(0) = A, x′(0) = 0 ⇒ A·cos(wt)."""
    A = expresiones_ast
    g = _con_letras(ec, trace)
    if g is None or len(iniciales) != 2:
        raise _no("con constantes sin valor hacen falta y(0) e y′(0) de una ecuación de segundo orden: dales un número")
    if not g.homogenea:
        from academic_core.domain.circuits.mathlab import oscilador_con_letras

        return oscilador_con_letras.con_datos(ec, g, *(mvexpr_parser.parse(str(v)) for v in iniciales), trace)
    y0, v0 = (mvexpr_parser.parse(str(v)) for v in iniciales)
    if mvexpr_walk.depends(g.particular, ec.t):
        from academic_core.domain.circuits.mathlab.edo_forzada_con_letras import en_cero

        v0 = A.Sub(v0, en_cero(_d(g.particular, ec.t), ec.t))
        y0 = A.Sub(y0, en_cero(g.particular, ec.t))
        from academic_core.domain.circuits.mathlab.fracciones_con_letras import reducida

        y0, v0 = reducida(y0), reducida(v0)
    else:
        y0 = Q.limpio(A.Sub(y0, g.particular))
    m = g.homogenea[0]
    if m.tipo == "cos" and v0 == A.Num(Fraction(0)):
        cs = [y0, v0]
    elif m.tipo == "cos":
        cs = [y0, Q.limpio(A.Div(v0, m.beta))]
    else:
        cs = [Q.limpio(A.Div(op(y0, A.Div(v0, m.alfa)), A.Num(Fraction(2)))) for op in (A.Add, A.Sub)]
    con_algo = [Q.Termino(c, x.n, x.alfa, x.tipo, x.beta) for c, x in zip(cs, g.homogenea) if mvexpr_walk.variables(c) or not Q.es_cero(c)]
    y = A.Add(Q.a_expr(con_algo, ec.t), g.particular) if con_algo else g.particular
    y = Q.limpio(y) if mvexpr_walk.depends(g.particular, ec.t) else _bonito(y)
    trace.regla("edo.iniciales", f"C1 = {mvexpr_presentacion.text(cs[0])}, C2 = {mvexpr_presentacion.text(cs[1])}", why="y(0) e y′(0) fijan las dos constantes")
    _verifica_simbolica(ec, y, trace)
    return f"y(t) = {mvexpr_presentacion.text(y)}{g.prueba}"


def general(ec: Ecuacion, trace: Trace | None = None) -> General:
    """Solución general de una lineal de coeficientes constantes."""
    trace = trace if trace is not None else Trace()
    if not ec.constantes():
        raise _no("la solución general por el característico necesita coeficientes constantes")
    if (letras := _con_letras(ec, trace)) is not None:
        return letras
    p = _coefs_q(ec)
    simb: list = []
    defs: list = []
    try:
        modos, _ = base_homogenea(p, trace, simb, defs)
    except UnsupportedError as exc:
        if "grado ≥ 4" not in str(exc) and "grado ≥ 3" not in str(exc):
            raise
        return _general_numerica(ec, p, trace)
    if modos and not defs:
        trace.regla("edo.base", "Soluciones de la ecuación sin segundo miembro", after="y_h = " + " + ".join(f"C{i + 1}·{_modo_texto(m, ec.t)}" for i, m in enumerate(modos)),
                    latex=_base_tex(modos, ec.t), why="la ecuación es lineal: las combinaciones de esas soluciones son todas las de la homogénea")
    if Q.es_cero(ec.f):
        trace.regla("edo.homogenea", "No hay segundo miembro: esa ya es la solución")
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
        trace.verificacion("edo.particular", "Se comprueba: puesta en la ecuación, da el segundo miembro")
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
    formas: list[str] = []
    resonancias: list[str] = []
    for (al, be), m in grupos.items():
        alfa = mvexpr_parser.parse(al)
        beta = mvexpr_parser.parse(be)
        s = sum(1 for x in modos if x.n == 0 and Q.es_cero(limpio(expresiones_ast.Sub(x.alfa, alfa))) and
                (x.tipo == "1" if be == "0" else x.tipo == "cos" and
                 Q.es_cero(limpio(expresiones_ast.Sub(x.beta, beta)))))
        mult = sum(1 for x in modos if Q.es_cero(limpio(expresiones_ast.Sub(x.alfa, alfa))) and
                   (x.tipo == "1" if be == "0" else x.tipo == "cos" and
                    Q.es_cero(limpio(expresiones_ast.Sub(x.beta, beta)))))
        letras = iter("ABDEFGHJ"[2 * len(formas):] or "AB")
        polis = ["(" + "+".join(f"{c}{k}" + (f"*{t}^{k}" if k > 1 else f"*{t}" if k else "") for k in range(m + 1)) + ")" if m else f"{c}0"
                 for c in (next(letras), next(letras, "B"))]
        cuerpo = polis[0] if be == "0" else f"({polis[0]}*cos({_por(be, t)})+{polis[1]}*sin({_por(be, t)}))"
        formas.append((f"{t}^{mult}*" if mult > 1 else f"{t}*" if mult else "") + cuerpo + ("" if al == "0" else f"*exp({_por(al, t)})"))
        if mult:
            resonancias.append(f"{al if al != '0' or be == '0' else ''}{' ± ' + ('' if be == '1' else be) + 'i' if be != '0' else ''}".strip())
        _ = s
    forma = "+".join(formas)
    trace.regla("edo.forma_prueba", "Se prueba con una solución de la misma forma que el segundo miembro", after="y_p = " + forma, latex=LX.une("y_p", LX.de_texto(forma), sep=" = "),
                why=(f"{' y '.join(resonancias)} ya es raíz de la ecuación característica (resonancia), así que se multiplica por {t} las veces que lo sea" if resonancias
                     else "solo faltan los coeficientes: el exponente y la frecuencia no cambian al derivar"))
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
    ype = Q.a_expr(yp, t)
    trace.regla("edo.coeficientes", "Los coeficientes, al ponerla en la ecuación", after=f"y_p = {mvexpr_presentacion.text(ype)}", latex=edo_pasos.tex("y_p = <yp>", yp=ype),
                why="se igualan los términos semejantes de los dos lados")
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
    edo_pasos.paso(trace, "edo.wronskiano", "Variación de parámetros: el wronskiano de esas soluciones", "W = <W>", W=W, why="no se anula, así que el sistema para C1′ y C2′ tiene una sola solución")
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
        edo_pasos.paso(trace, "edo.variacion", f"La función que acompaña a la solución {i + 1}", rf"C_{{{i + 1}}}' = <d> \;\Rightarrow\; C_{{{i + 1}}} = <ci>", f"C{i + 1}′ = <d> ⇒ C{i + 1} = <ci>", d=integrando, ci=ci,
                       why="regla de Cramer: Cᵢ′ = Wᵢ·f/(aₙ·W)")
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
    trace.verificacion("edo.sustitucion", "Se comprueba: puesta en la ecuación, da el segundo miembro")
