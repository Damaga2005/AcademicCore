# SPDX-License-Identifier: MIT
"""Calculadoras de factorizar y polinomios, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_factorizar.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: factorizar, polinomios.
"""

from __future__ import annotations

from fractions import Fraction
from math import lcm, prod

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _expr,
    _expresion_de,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.calculadoras_series import _candidatas
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError

#: con más cifras, dividir por todos los números hasta la raíz tarda demasiado
MAYOR = 10 ** 12


def _poli_expr(c: list[Fraction], var: str) -> expresiones_ast.Expr:
    """Coeficientes (grado 0 primero) → expresión con potencias decrecientes."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    total: expresiones_ast.Expr | None = None
    x = expresiones_ast.Sym(var)
    for k in range(len(c) - 1, -1, -1):
        if c[k] == 0:
            continue
        t = expresiones_ast.Num(c[k]) if k == 0 else (
            (x if k == 1 else expresiones_ast.Pow(x, expresiones_ast.Num(Fraction(k)))) if c[k] == 1 else
            expresiones_ast.Mul(expresiones_ast.Num(c[k]), x if k == 1 else expresiones_ast.Pow(x, expresiones_ast.Num(Fraction(k)))))
        total = t if total is None else expresiones_ast.Add(total, t)
    return multiple_integrando._bonito(total) if total is not None else expresiones_ast.Num(Fraction(0))


def _kronecker_cuadratico(p: list[Fraction]) -> list[Fraction] | None:
    """Un factor x² + bx + c de p (entero, mónico tras escalar) por el método de
    Kronecker: q(0) | p(0), q(1) | p(1), q(−1) | p(−1)."""
    from itertools import product
    from math import lcm

    from academic_core.domain.circuits.mathlab import raices as RZ

    m = lcm(*(x.denominator for x in p))
    ent = [int(x * m) for x in p]

    def divisores(v):
        v = abs(v)
        if v == 0 or v > 10 ** 6:
            return None
        ds = [d for d in range(1, v + 1) if v % d == 0]
        return ds + [-d for d in ds]
    vals = [RZ._eval([Fraction(x) for x in ent], t) for t in (0, 1, -1)]
    ds = [divisores(int(v)) for v in vals]
    if any(d is None for d in ds):
        return None
    for q0, q1, qm in product(*ds):
        # q(t) = a t² + b t + c con q(0)=q0, q(1)=q1, q(−1)=qm
        c = Fraction(q0)
        a = Fraction(q1 + qm - 2 * q0, 2)
        b = Fraction(q1 - qm, 2)
        if a <= 0 or a.denominator != 1 or b.denominator != 1:
            continue
        cand = [c, b, a]
        cociente, resto = RZ._divmod([Fraction(x) for x in ent], cand)
        if all(r == 0 for r in RZ._recorta(resto) or [Fraction(0)]) and len(RZ._recorta(cociente)) > 1:
            return cand
    return None


def _factores_q(p: list[Fraction]) -> tuple[Fraction, list[tuple[list[Fraction], int]]]:
    """(constante, [(factor mónico, multiplicidad)]) sobre ℚ: raíces racionales,
    factores cuadráticos por Kronecker, y lo que quede como irreducible."""
    from collections import Counter

    from academic_core.domain.circuits.mathlab import raices as RZ

    p = RZ._recorta([Fraction(x) for x in p])
    lider = p[-1]
    resto = [x / lider for x in p]
    factores: Counter = Counter()
    while len(resto) > 1:
        r = next((c for c in _candidatas(resto) if RZ._eval(resto, c) == 0), None)
        if r is None:
            break
        factores[(-r, Fraction(1))] += 1
        resto = RZ._divmod(resto, [-r, Fraction(1)])[0]
    while len(resto) > 3:
        q = _kronecker_cuadratico(resto)
        if q is None:
            break
        q = [x / q[-1] for x in q]
        factores[tuple(q)] += 1
        resto = [x for x in RZ._divmod(resto, q)[0]]
        resto = [x / resto[-1] for x in RZ._recorta(resto)]
    if len(resto) > 1:
        factores[tuple(resto)] += 1
    return lider, [(list(f), m) for f, m in factores.items()]


def _factorizar(peticion: C.Peticion) -> C.Resultado:
    """``"x^4-1"`` o ``{"expr": ..., "var": "x", "cuerpo": "Q"|"R"|"C"}``: factorización
    exacta; la comprobación expande el producto y lo compara con el original."""
    from academic_core.domain.circuits.mathlab import multiple_integrando
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    e = peticion.entrada
    f = _expresion_de(e, "expr", "f") if isinstance(e, dict) else _expr(e)
    libres = sorted(mvexpr_walk.variables(f))
    var = str(e.get("var")) if isinstance(e, dict) and e.get("var") else (libres[0] if libres else "x")
    cuerpo = str(e.get("cuerpo", "Q")).upper() if isinstance(e, dict) else "Q"
    c = RZ._polinomio_de(f, var)
    if c is None and len(libres) > 1 and (hecho := _con_varias_letras(peticion, f, libres, cuerpo)) is not None:
        return hecho
    if c is None:
        raise C.unsupported(f"{C.NO_EXACT}: solo polinomios en {var} con coeficientes racionales")
    if not libres and (n := mvexpr_valor_exacto.exact_value(f)) is not None and Fraction(n).denominator == 1:
        return _en_primos(peticion, int(n))
    trace = Trace()
    trace.metodo("factorizar.q", "raíces racionales (Ruffini), factores cuadráticos por "
                 "Kronecker y, sobre ℝ o ℂ, las raíces de los cuadráticos",
                 why="un polinomio con coeficientes racionales se factoriza primero sobre ℚ; "
                     "lo que no se parte allí se parte en ℝ con el discriminante")
    lider, factores = _factores_q(c)
    if any(len(fac) > 6 for fac, _ in factores):            # grado 6 o más sin factores de grado 1 ni 2: aún puede ser 3 × 3
        from academic_core.domain.circuits.mathlab import factorizacion_enteros

        factores = [([Fraction(x, g[-1]) for x in g], k * m) for fac, m in factores for g, k in factorizacion_enteros.una([int(x * lcm(*(y.denominator for y in fac))) for x in fac])]
    if cuerpo == "Q":                                       # 3x·(2x + 3), y no 6x·(x + 3/2)
        enteros = [(lcm(*(x.denominator for x in fac)), fac, m) for fac, m in factores]
        lider /= prod(k**m for k, _fac, m in enteros)
        factores = [([k * x for x in fac], m) for k, fac, m in enteros]
    piezas: list[tuple[expresiones_ast.Expr, int]] = []
    for fac, m in factores:
        grado = len(fac) - 1
        if cuerpo in ("R", "ℝ", "C", "ℂ") and grado == 2:
            b, a2 = fac[1], fac[2]
            disc = b * b - 4 * a2 * fac[0]
            if disc >= 0 or cuerpo in ("C", "ℂ"):
                raiz = expresiones_ast.Root(2, expresiones_ast.Num(disc)) if disc >= 0 else \
                    expresiones_ast.Mul(expresiones_ast.Root(2, expresiones_ast.Num(-disc)), expresiones_ast.Const("i"))
                for sg in (1, -1):
                    r_ = multiple_integrando._limpio(expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Num(-b), expresiones_ast.Mul(expresiones_ast.Num(Fraction(sg)), raiz)),
                                           expresiones_ast.Num(2 * a2)))
                    piezas.append((multiple_integrando._bonito(expresiones_ast.Sub(expresiones_ast.Sym(var), r_)), m))
                continue
        if grado == 1:
            piezas.append((_poli_expr(fac, var), m))
        else:
            piezas.append((_poli_expr(fac, var), m))
    producto: expresiones_ast.Expr | None = None
    for fac, m in piezas:
        t = fac if m == 1 else expresiones_ast.Pow(fac, expresiones_ast.Num(Fraction(m)))
        producto = t if producto is None else expresiones_ast.Mul(producto, t)
    if lider != 1:
        producto = expresiones_ast.Mul(expresiones_ast.Num(lider), producto) if producto is not None else expresiones_ast.Num(lider)
    producto = producto if producto is not None else expresiones_ast.Num(lider)
    trace.regla("factorizar.resultado", mvexpr_presentacion.pretty(producto))
    # segundo camino: expandir y comparar (vale también con √ e i, numéricamente si hace falta)
    try:
        exacto = P.as_poly(multiple_integrando._limpio(expresiones_ast.Sub(producto, f))) == {}
    except Exception:  # noqa: BLE001
        exacto = False
    sello = V.Seal(V.VERIFIED, "producto expandido = original", "") if exacto else \
        V.verify_against(producto, f)
    avisos = ()
    if any(len(fac) > 3 for fac, _ in factores):
        avisos = ("los factores de grado ≥ 3 que quedan no tienen raíces racionales ni factores "
                  "cuadráticos racionales",)
    return _finalizar(peticion, trace, mvexpr_presentacion.pretty(producto), aproximado=None, sello=sello,
                      expr=producto, avisos=avisos)


def _con_varias_letras(peticion: C.Peticion, f: expresiones_ast.Expr, libres: list[str], cuerpo: str) -> C.Resultado | None:
    """a² − b² = (a − b)·(a + b); None si no es un polinomio en esas letras."""
    from academic_core.domain.circuits.mathlab import factorizacion_enteros as FE
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = P.as_poly(f)
    except AcademicCoreError:
        return None
    if not p or P.atoms_of(p) or cuerpo != "Q":
        return None
    numero, limpio = FE.en_enteros({tuple(P.mono_exp(m, v) for v in libres): c for m, c in p.items()})
    factores = sorted(FE.varias(limpio), key=lambda g: (len(g[0]), max(map(sum, g[0])), [(tuple(-e for e in m), g[0][m]) for m in sorted(g[0], reverse=True)]))
    bien = FE.multiplicado(factores) == limpio
    trace = Trace()
    trace.metodo("factorizar.varias", "Cada letra se cambia por una potencia de una sola, se factoriza y se deshace el cambio",
                 why="con potencias bastante separadas dos términos distintos no se mezclan, y así un polinomio de varias letras se parte como uno de una")
    producto: expresiones_ast.Expr | None = None if numero == 1 else expresiones_ast.Num(numero)
    for g, k in factores:
        t = P.ordenado({tuple((v, e) for v, e in zip(libres, m) if e): Fraction(c) for m, c in g.items()})
        t = t if k == 1 else expresiones_ast.Pow(t, expresiones_ast.Num(Fraction(k)))
        producto = t if producto is None else expresiones_ast.Mul(producto, t)
    entero = len(factores) == 1 and factores[0][1] == 1 and numero in (1, -1)
    if entero:
        producto = f
    trace.regla("factorizar.resultado", mvexpr_presentacion.pretty(producto))
    return _finalizar(peticion, trace, mvexpr_presentacion.pretty(producto), aproximado=None, expr=producto,
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "multiplicando los factores", "sale el polinomio de partida"),
                      avisos=("No se puede partir en factores con coeficientes racionales",) if entero else ())


def _en_primos(peticion: C.Peticion, n: int) -> C.Resultado:
    """360 = 2³·3²·5; de un primo se dice que lo es."""
    from academic_core.domain.circuits.mathlab import divisibilidad

    if abs(n) > MAYOR:
        raise C.unsupported(f"{C.NO_EXACT}: un número de más de {len(str(MAYOR)) - 1} cifras tarda demasiado en partirse en primos")
    trace = Trace()
    arbol = divisibilidad.factorizar(n, trace)
    producto = 1
    for p, k in arbol.factores:
        producto *= p ** k
    if n in (0, 1, -1):
        texto = f"{n} no se parte en primos"
    elif arbol.primo:
        texto = f"{n} es primo" if n > 0 else f"{n} = -1·{-n}, y {-n} es primo"
    else:
        texto = f"{n} = " + ("-1·" if n < 0 else "") + "·".join(f"{p}^{k}" if k > 1 else str(p) for p, k in arbol.factores)
    return _finalizar(peticion, trace, texto, aproximado=None, sello=V.Seal(V.VERIFIED if producto == abs(n) or n == 0 else V.DISCREPANT, "el producto de los factores vuelve a dar el número", ""))


def _con_letras_polinomios(peticion: C.Peticion, p, q, calculo: str, var: str) -> C.Resultado:
    """x³ − y³ entre x − y; mcd de a² − b² y a² + ab."""
    from academic_core.domain.circuits.mathlab import polinomios_con_letras as PL

    trace, bonito = Trace(), mvexpr_presentacion.pretty
    if calculo == "mcd":
        trace.metodo("polinomios.mcd", "se parten los dos en factores y se toman los comunes", why="el máximo común divisor es el producto de los factores que están en los dos, con el menor exponente")
        g, bien = PL.mcd(p, q, trace)
        return _finalizar(peticion, trace, f"mcd = {bonito(g)}", aproximado=None, sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "divide a los dos sin resto", ""))
    trace.metodo("polinomios.division", f"división larga respecto a {var}", why=f"las demás letras son números fijos; se para cuando el resto tiene menos grado en {var} que el divisor")
    c, r, condiciones, bien = PL.divide(p, q, var, trace)
    return _finalizar(peticion, trace, f"cociente = {bonito(c)}; resto = {bonito(r)}", aproximado=None, avisos=tuple(condiciones),
                      sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "q·c + r = p", ""))


def _dividir_polinomios(peticion: C.Peticion) -> C.Resultado:
    """``{"calculo": "dividir"|"mcd", "p": ..., "q": ..., "var": "x"}``."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    e = peticion.entrada
    if isinstance(e, dict) and str(e.get("calculo") or "dividir") not in ("dividir", "mcd", "mcm", "discriminante", "raices_coeficientes"):
        raise C.error("BAD_INPUT", f"cálculo desconocido «{e['calculo']}»; cálculos: dividir, mcd, mcm, discriminante, raices_coeficientes")
    if isinstance(e, dict) and e.get("calculo") == "discriminante":
        # {"calculo": "discriminante", "ecuacion": "x^2+m*x+4=0", "letra": "m"}
        from academic_core.domain.circuits.mathlab import segundo_grado_letra

        if not e.get("ecuacion") or not e.get("letra"):
            raise C.error("BAD_INPUT", "faltan la «ecuacion» o la «letra»")
        trace, letra = Trace(), str(e["letra"])
        out, disc, coefs = segundo_grado_letra.discute(str(e["ecuacion"]), str(e.get("var") or "x"), letra, trace)
        bien = segundo_grado_letra.comprueba(disc, coefs, letra)
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "b² − 4ac con números en cinco valores de la letra", ""))
    if isinstance(e, dict) and e.get("calculo") == "raices_coeficientes":      # {"calculo": "raices_coeficientes", "p": "x^2-5*x+6"}
        from academic_core.domain.circuits.mathlab import relaciones_entre_raices

        x = _expr(str(e.get("p") or ""))
        var = str(e.get("var") or next(iter(sorted(mvexpr_walk.variables(x))), "x"))
        cs = RZ._polinomio_de(x, var)
        if cs is None:
            raise C.error("BAD_INPUT", f"tiene que ser un polinomio en {var} con números")
        trace = Trace()
        out, bien = relaciones_entre_raices.calcula(RZ._recorta([Fraction(v) for v in cs]), trace)
        return _finalizar(peticion, trace, out, aproximado=None, sello=V.Seal(V.VERIFIED if bien else V.NUMERIC_ONLY, "las raíces, calculadas aparte con decimales, dan lo mismo" if bien else "sin comprobar con las raíces", ""))
    if not isinstance(e, dict) or "p" not in e or "q" not in e:
        raise C.error("BAD_INPUT", "se espera {'calculo': 'dividir'|'mcd', 'p': ..., 'q': ...}")
    var = str(e.get("var") or "x")
    p, q = _expr(str(e["p"])), _expr(str(e["q"]))
    letras = mvexpr_walk.variables(p) | mvexpr_walk.variables(q)
    if str(e.get("calculo")) == "mcm":
        from academic_core.domain.circuits.mathlab import polinomios_con_letras as PL

        trace = Trace()
        trace.metodo("polinomios.mcm", "se parten los dos en factores y se toman todos", why="el mínimo común múltiplo lleva cada factor con el mayor exponente que tenga en uno de los dos")
        g, bien = PL.mcm(p, q, trace)
        return _finalizar(peticion, trace, f"mcm = {mvexpr_presentacion.pretty(g)}", aproximado=None, sello=V.Seal(V.VERIFIED if bien else V.DISCREPANT, "los dos lo dividen sin resto, y mcm·mcd es su producto", ""))
    if len(letras) > 1:
        return _con_letras_polinomios(peticion, p, q, str(e.get("calculo", "dividir")), var if var in mvexpr_walk.variables(q) else sorted(mvexpr_walk.variables(q) or letras)[0])
    if len(letras) == 1 and var not in letras:
        var = next(iter(letras))
    a = RZ._polinomio_de(p, var)
    b = RZ._polinomio_de(q, var)
    if a is None or b is None:
        raise C.error("BAD_INPUT", f"p y q tienen que ser polinomios en {var}")
    a, b = RZ._recorta([Fraction(x) for x in a]), RZ._recorta([Fraction(x) for x in b])
    if not b or all(x == 0 for x in b):
        raise C.error("BAD_INPUT", "división por el polinomio nulo")
    trace = Trace()
    if str(e.get("calculo", "dividir")) == "mcd":
        trace.metodo("polinomios.euclides", "algoritmo de Euclides con restos",
                     why="mcd(p, q) = mcd(q, resto de p entre q) hasta resto 0")
        g = RZ._mcd(a, b)
        g = [x / g[-1] for x in RZ._recorta(g)]
        ok = all(x == 0 for x in RZ._recorta(RZ._divmod(a, g)[1]) or [0]) and \
            all(x == 0 for x in RZ._recorta(RZ._divmod(b, g)[1]) or [0])
        return _finalizar(peticion, trace, f"mcd = {mvexpr_presentacion.pretty(_poli_expr(g, var))}",
                          aproximado=None, sello=V.Seal(V.VERIFIED if ok else V.DISCREPANT,
                                                        "divide a los dos", ""))
    trace.metodo("polinomios.division", "división larga", why="p = q·c + r con grado r < grado q")
    cociente, resto = RZ._divmod(a, b)
    cociente, resto = RZ._recorta(cociente) or [Fraction(0)], RZ._recorta(resto) or [Fraction(0)]
    # comprobación: q·c + r = p
    prod = [Fraction(0)] * (len(b) + len(cociente))
    for i, x in enumerate(b):
        for j, y in enumerate(cociente):
            prod[i + j] += x * y
    for i, x in enumerate(resto):
        prod[i] += x
    ok = RZ._recorta(prod) == a
    texto = (f"cociente = {mvexpr_presentacion.pretty(_poli_expr(cociente, var))}; "
             f"resto = {mvexpr_presentacion.pretty(_poli_expr(resto, var))}")
    return _finalizar(peticion, trace, texto, aproximado=None,
                      sello=V.Seal(V.VERIFIED if ok else V.DISCREPANT, "q·c + r = p", ""))


C.registrar("factorizar", _factorizar)
C.registrar("polinomios", _dividir_polinomios)
