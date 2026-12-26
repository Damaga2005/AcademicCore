# SPDX-License-Identifier: MIT
"""Conjunto critico, clases por niveles, taylor de grado 2 y lagrange, en el bloque escindido de ``varias.py``.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``criticos_taylor_lagrange.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Curva, conjunto_critico, criticos_composicion, taylor2, lagrange, comprueba_constante.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.calculo_hessiano import (
    _clasifica,
    _coord,
    _float,
    texto_coord,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.varias_base import (
    _a_num,
    _acotada,
    _d,
    _error,
    _eval_exacta,
    _no,
    _num,
    _reemplaza,
    _subexpresiones,
)
from academic_core.errors import UnsupportedError, ValidationError


@dataclass
class Curva:
    ecuacion: mx.Expr          # h = 0: todos sus puntos son críticos
    valores: list              # valores (exactos) de f en puntos de la curva
    clase: str


def conjunto_critico(f: mx.Expr, vars: list[str], trace: Trace | None = None):
    """∇f = 0 con soluciones no aisladas: ∇f = h·(q₁, …, qₙ) con h = mcd de las
    componentes; {h = 0} es entera crítica y q = 0 da los puntos aislados que
    quedan. f es constante en cada componente conexa de la curva (∇f = 0 en
    ella); su valor se da exacto en puntos racionales de la curva y la clase se
    decide comparando f con su valor en un entorno."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm
    from academic_core.domain.circuits.mathlab import sistemas as S

    trace = trace if trace is not None else Trace()
    grad = [_d(f, v, trace) for v in vars]
    polis = [S.a_polinomio(g, list(vars), trace) for g in grad]
    polis_e = [S._a_exp(p, list(vars)) for p in polis if p]
    h, cof = S.factor_comun(polis_e)
    if len(h) == 1 and all(x == 0 for x in next(iter(h))):
        raise _no("las soluciones no están aisladas y no hay factor común en ∇f")
    # parte libre de cuadrados: x³y³ tiene ∇ con factor x²y², la curva es xy = 0
    derivadas = []
    for k in range(len(vars)):
        dk = {}
        for ex, c in h.items():
            if ex[k]:
                e2 = tuple(x - (1 if i == k else 0) for i, x in enumerate(ex))
                dk[e2] = dk.get(e2, Fraction(0)) + c * ex[k]
        if dk:
            derivadas.append(dk)
    g_rep, _ = S.factor_comun([h] + derivadas)
    if not (len(g_rep) == 1 and all(x == 0 for x in next(iter(g_rep)))):
        h = S.divide_exacto(h, g_rep) or h

    def a_expr(g):
        return MI._bonito(Pm.to_expr({tuple((nm, e) for nm, e in zip(vars, ex) if e): c
                                      for ex, c in g.items()}))
    he = a_expr(h)
    trace.regla("mv.factor_comun", f"∇f = ({mx.text(he)})·(" + ", ".join(
        mx.text(a_expr(q)) for q in cof) + ")",
        why="mcd de las componentes del gradiente (bases de Gröbner): donde se anula "
            "el factor común se anulan todas")
    # puntos aislados del resto
    pts = []
    if any(cof):
        try:
            sols = S.resolver([a_expr(q) for q in cof if q], list(vars), trace)
        except UnsupportedError:
            sols = []
        for s_ in sols:
            punto = tuple(_coord(s_[v]) for v in vars)
            env = {v: float(mx.valor_real(_a_num(c), {}) if not isinstance(c, float) else c)
                   for v, c in zip(vars, punto)}
            if abs(mx.valor_real(he, env) or 0) < 1e-12:
                continue        # ya está en la curva
            pts.append((punto, _clasifica(f, vars, punto, trace)))
    # puntos exactos de la curva: se fija todo menos la última variable
    import itertools

    from academic_core.domain.circuits.mathlab import raices as RZ

    muestras = []
    fijos = [Fraction(0), Fraction(1), Fraction(-1), Fraction(1, 2), Fraction(2),
             Fraction(-2), Fraction(1, 3)]
    for libre in reversed(vars):
        otros = [v for v in vars if v != libre]
        for combo in itertools.product(fijos, repeat=len(otros)):
            g = he
            for v, c in zip(otros, combo):
                g = mx.substitute(g, v, mx.Num(c))
            if not mx.depends(g, libre):
                continue
            try:
                cs = RZ.ceros(MI._limpio(g), libre)
            except Exception:  # noqa: BLE001
                continue
            for r in cs.raices:
                if r.exacta:
                    p = dict(zip(otros, (mx.Num(c) for c in combo)))
                    p[libre] = r.valor
                    muestras.append(p)
            if len(muestras) >= 8:
                break
        if len(muestras) >= 8:
            break
    if not muestras:
        raise _no(f"la curva crítica {mx.text(he)} = 0 no tiene puntos exactos sencillos")
    valores = []
    clases: dict[str, list] = {}
    fc = MI.compilar(f, list(vars))
    for p in muestras:
        v = MI._limpio(_sustituye_todo(f, p))
        valores.append(v)
        x0 = [float(mx.valor_real(p[v_], {})) for v_ in vars]
        f0 = fc(x0)
        signos = set()
        for k in range(24):
            ang = [math.cos(2 * math.pi * k / 24), math.sin(2 * math.pi * k / 24)]
            for paso in (1e-2, 1e-3):
                d = [paso * ang[i % 2] * (1 if i < 2 else (-1) ** k) for i in range(len(vars))]
                try:
                    df = fc([a + b for a, b in zip(x0, d)]) - f0
                except (ValueError, ZeroDivisionError, OverflowError):
                    continue
                escala = 1e-12 * max(1.0, abs(f0))
                signos.add(0 if abs(df) <= escala else (1 if df > 0 else -1))
        c_ = ("mínimos (no estrictos)" if signos <= {0, 1} else
              "máximos (no estrictos)" if signos <= {0, -1} else "ni máximos ni mínimos")
        clases.setdefault(c_, []).append(
            "(" + ", ".join(mx.text(p[v_]) for v_ in vars) + ")")
    if len(clases) == 1:
        clase = next(iter(clases))
    else:
        clase = "depende del tramo: " + "; ".join(
            f"{c_} p. ej. en {', '.join(ps[:3])}" for c_, ps in clases.items())
    exacta = _clase_exacta(f, vars, h, valores, trace)
    if exacta is None:
        exacta = _clase_por_nivel(f, vars, muestras, trace)
    if exacta is not None:
        clase = exacta
    else:
        clase += " (comparando f en un entorno)"
    distintos = []
    for v in valores:
        if not any(abs(float(mx.valor_real(v, {})) - float(mx.valor_real(w, {}))) < 1e-12
                   for w in distintos):
            distintos.append(v)
    trace.regla("mv.curva_critica", f"todos los puntos de {mx.text(he)} = 0 son críticos; "
                f"f = {', '.join(mx.text(v) for v in distintos)} en ellos: {clase}",
                why="∇f = 0 a lo largo de la curva, luego f es constante en cada "
                    "componente; la clase sale de comparar f con su valor en un entorno "
                    "de puntos de la curva (comprobación numérica)")
    return pts, [Curva(he, distintos, clase)]


def _clase_por_composicion(f, vars, h, c, trace) -> str | None:
    """f = φ(w) con w(x, y) y la curva w = w₀ (φ′(w₀) = 0): el signo de φ″(w₀) decide."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm
    from academic_core.domain.circuits.mathlab import sistemas as S

    he = Pm.to_expr({tuple((nm, e) for nm, e in zip(vars, ex_) if e): cc for ex_, cc in h.items()})
    for w in _subexpresiones(f, set(vars)):
        phi = _reemplaza(f, w, mx.Sym("W__"))
        if mx.variables(phi) - {"W__"}:
            continue
        # la curva es un conjunto de nivel de w: h divide a w − w₀ con w₀ = w en un punto
        try:
            pw = S._a_exp(S.a_polinomio(w, list(vars), Trace()), list(vars))
        except Exception:  # noqa: BLE001
            continue
        const = pw.get(tuple(0 for _ in vars), Fraction(0))
        for w0c in range(-6, 7):
            cand = dict(pw)
            cero = tuple(0 for _ in vars)
            cand[cero] = const - w0c
            cand = {k: v for k, v in cand.items() if v}
            if cand and S.divide_exacto(cand, h) is not None and S.divide_exacto(h, cand) is not None:
                w0 = mx.Num(Fraction(w0c))
                d1 = MI._limpio(mx.substitute(_d(phi, "W__"), "W__", w0))
                d2 = MI._limpio(mx.substitute(_d(_d(phi, "W__"), "W__"), "W__", w0))
                v1, v2 = mx.valor_real(d1, {}), mx.valor_real(d2, {})
                if v1 is None or abs(v1) > 1e-12 or v2 is None or v2 == 0:
                    continue
                clase = "máximos (no estrictos)" if v2 < 0 else "mínimos (no estrictos)"
                trace.regla("mv.curva_composicion", f"f = φ(w) con w = {mx.text(w)}; la curva es "
                            f"w = {w0c}; φ′({w0c}) = 0 y φ″({w0c}) = {mx.text(d2)}: {clase}",
                            why="f solo depende de w: su clase en la curva es la de φ en w₀")
                _ = he
                return clase + f" (exacto: f = φ({mx.text(w)}), φ″ = {mx.text(d2)})"
    return None


def criticos_composicion(f: mx.Expr, vars: list[str], trace: Trace | None = None):
    """f = φ(w) con w polinómica y φ de una variable (sen, exp, …): ∇f = φ′(w)·∇w,
    luego los críticos son ∇w = 0 (puntos, por Gröbner) y los conjuntos de nivel
    w = w₀ con φ′(w₀) = 0 (curvas enteras), clasificadas por el signo de φ″(w₀)."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import raices as RZ
    from academic_core.domain.circuits.mathlab import sistemas as S

    trace = trace if trace is not None else Trace()
    W = "w__"
    for w in _subexpresiones(f, set(vars)):
        phi = _reemplaza(f, w, mx.Sym(W))
        if mx.variables(phi) - {W} or not mx.depends(phi, W):
            continue
        try:
            S.a_polinomio(w, list(vars), Trace())
        except Exception:  # noqa: BLE001
            continue
        d1 = MI._limpio(_d(phi, W, Trace()))
        d2 = MI._limpio(_d(d1, W, Trace()))
        trace.regla("mv.composicion", f"f = φ(w) con w = {mx.text(w)}, φ(W) = "
                    f"{mx.text(mx.substitute(phi, W, mx.Sym('W')))}: ∇f = φ′(w)·∇w",
                    why="regla de la cadena: ∇f = 0 ⇔ ∇w = 0 o φ′(w) = 0")
        gw = [_d(w, v, trace) for v in vars]
        pts = []
        try:
            sols = S.resolver(gw, list(vars), trace)
        except UnsupportedError:
            sols = None
        if sols is None:
            continue
        for s_ in sols:
            punto = tuple(_coord(s_[v]) for v in vars)
            pts.append((punto, _clase_compuesta(f, w, phi, d1, d2, W, vars, punto, trace)))
        ceros = RZ.ceros(mx.substitute(d1, W, mx.Sym("w")), "w")
        curvas = []
        aislados_w = []
        for punto, _ in pts:
            env = dict(zip(vars, (mx.Num(c) if isinstance(c, Fraction) else
                                  c if isinstance(c, mx.Expr) else mx.Num(Fraction(c))
                                  for c in punto)))
            try:
                cl = _clasifica(w, vars, punto, Trace())
            except Exception:  # noqa: BLE001
                continue
            if cl.startswith(("mínimo", "máximo")) and "no estricto" not in cl:
                aislados_w.append(mx.valor_real(_sustituye_todo(w, env), {}))
        for r in sorted(ceros.raices, key=lambda r: (abs(r.x), r.x)):
            if not r.exacta:
                continue
            if any(a is not None and abs(a - r.x) < 1e-12 for a in aislados_w):
                continue        # el nivel es un único punto (extremo de w), ya listado
            # ¿alcanza w el valor w₀ en ℝⁿ? se busca un punto real del nivel
            nivel = MI._limpio(mx.Sub(w, r.valor))
            alcanza = False
            for c in (0, 1, -1, 2, -2):
                g = nivel
                for v in vars[:-1]:
                    g = mx.substitute(g, v, mx.Num(c))
                try:
                    cs = RZ.ceros(MI._limpio(g), vars[-1])
                except Exception:  # noqa: BLE001
                    continue
                if cs.raices:
                    alcanza = True
                    break
            if not alcanza:
                continue
            v2 = mx.valor_real(MI._limpio(mx.substitute(d2, W, r.valor)), {})
            clase = ("ni máximos ni mínimos" if v2 is None or abs(v2) < 1e-12 and False else
                     "máximos (no estrictos)" if v2 < -1e-12 else
                     "mínimos (no estrictos)" if v2 > 1e-12 else "φ″(w₀) = 0: clase sin decidir")
            curvas.append(Curva(nivel, [MI._limpio(mx.substitute(phi, W, r.valor))],
                                clase + " (exacto: signo de φ″ en el nivel)"))
            if len(curvas) >= 6:
                break
        familia = None
        if not ceros.completo:
            familia = _familia_niveles(w, phi, d2, W, vars, ceros, aislados_w, trace) or \
                "… (infinitos niveles críticos: φ′ es periódica)"
            if "con k par" in familia:
                curvas = []                                      # ya están todas en la familia
        return pts, curvas, familia
    raise _no("f no es composición φ(w) con w polinómica")


def _alcanza(w, w0, vars) -> bool:
    """¿Toma w el valor w₀ en algún punto real? (se fijan las demás variables)."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import raices as RZ

    nivel = MI._limpio(mx.Sub(w, w0))
    for c in (0, 1, -1, 2, -2):
        g = nivel
        for v in vars[:-1]:
            g = mx.substitute(g, v, mx.Num(c))
        try:
            if RZ.ceros(MI._limpio(g), vars[-1]).raices:
                return True
        except Exception:  # noqa: BLE001
            continue
    return False


def _clase_compuesta(f, w, phi, d1, d2, W, vars, punto, trace) -> str:
    """Punto con ∇w = 0: si w tiene ahí un extremo estricto y φ es estrictamente monótona
    o tiene extremo estricto en w₀ = w(p), la clase de f sale exacta de los signos."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        cw = _clasifica(w, vars, punto, Trace())
    except Exception:  # noqa: BLE001
        cw = ""
    if cw.startswith(("mínimo", "máximo")) and "no estricto" not in cw and "comparando" not in cw:
        env = dict(zip(vars, (c if isinstance(c, mx.Expr) else mx.Num(Fraction(c))
                              for c in punto)))
        w0 = MI._limpio(_sustituye_todo(w, env))
        v1 = mx.valor_real(MI._limpio(mx.substitute(d1, W, w0)), {})
        v2 = mx.valor_real(MI._limpio(mx.substitute(d2, W, w0)), {})
        s = None
        if v1 is not None and abs(v1) > 1e-12:
            s = 1 if v1 > 0 else -1
        elif v1 is not None and v2 is not None and abs(v2) > 1e-12:
            s = 1 if v2 > 0 else -1
        if s is not None:
            sube = cw.startswith("mínimo")        # w crece al alejarse del punto
            clase = "mínimo" if (s > 0) == sube else "máximo"
            trace.regla("mv.composicion_punto", f"w = {mx.text(w)} tiene un {cw.split(' ')[0]} "
                        f"estricto en el punto y φ en w₀ = {mx.text(w0)} "
                        + ("es monótona" if v1 and abs(v1) > 1e-12 else "tiene un extremo")
                        + f": f tiene un {clase}", why="f = φ(w) compone los dos sentidos")
            return clase + " (exacto: f = φ(w), w con extremo estricto)"
    return _clasifica(f, vars, punto, trace)


def _familia_niveles(w, phi, d2, W, vars, ceros, aislados_w, trace) -> str | None:
    """Ceros de φ′ en progresión aritmética w₀ = a + k·d: describe la familia entera de
    niveles críticos con su clase según la paridad de k."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    rs = sorted((r for r in ceros.raices if r.exacta), key=lambda r: r.x)
    if len(rs) < 4:
        return None
    d = rs[1].x - rs[0].x
    if d <= 0 or any(abs((b.x - a.x) - d) > 1e-9 for a, b in zip(rs, rs[1:])):
        return None
    base = min(rs, key=lambda r: (abs(r.x), -r.x))
    i0 = rs.index(base)
    if i0 + 1 >= len(rs):
        return None
    a, dd = base.valor, MI._limpio(mx.Sub(rs[i0 + 1].valor, base.valor))

    def nivel(k):
        return MI._limpio(mx.Add(a, mx.Mul(mx.Num(k), dd)))

    def ok(k):
        n_ = nivel(k)
        x_ = mx.valor_real(n_, {})
        if any(v is not None and abs(v - x_) < 1e-12 for v in aislados_w):
            return False
        return _alcanza(w, n_, vars)
    if ok(-3) and ok(3):
        rango = "k ∈ ℤ"
    elif ok(3):
        kmin = next((k for k in range(-3, 4) if ok(k)), None)
        if kmin is None:
            return None
        rango = f"k ≥ {kmin}"
    elif ok(-3):
        kmax = next((k for k in range(3, -4, -1) if ok(k)), None)
        if kmax is None:
            return None
        rango = f"k ≤ {kmax}"
    else:
        return None

    def clase(k):
        v2 = mx.valor_real(MI._limpio(mx.substitute(d2, W, nivel(k))), {})
        if v2 is None or abs(v2) < 1e-12:
            return None
        return "máximos (no estrictos)" if v2 < 0 else "mínimos (no estrictos)"

    def valor(k):
        return mx.text(MI._limpio(mx.substitute(phi, W, nivel(k))))
    cp, ci = clase(0), clase(1)
    if cp is None or ci is None or clase(2) != cp or clase(3) != ci or \
            valor(2) != valor(0) or valor(3) != valor(1):
        return None
    k = mx.Sym("k")
    donde = f"{mx.text(MI._limpio(w))} = {mx.text(MI._limpio(mx.Add(a, mx.Mul(k, dd))))}"
    texto = "; ".join(f"{c.replace(' (no estrictos)', ', no estrictos').capitalize()}: f = {v} en {donde} con k {p} ({rango})"
                      for c, p, v in ((cp, "par", valor(0)), (ci, "impar", valor(1))))
    trace.regla("mv.composicion_familia", texto,
                why="los ceros de φ′ forman una progresión aritmética y φ″ alterna con k")
    return texto


def _clase_por_nivel(f, vars, muestras, trace) -> str | None:
    """f = φ(w) (∇f ∥ ∇w idénticamente) con w polinómica: en un punto crítico de la
    curva φ′(w₀) = 0, luego ∂²f/∂v² = φ″(w₀)·(∂w/∂v)² y el signo de φ″ sale exacto."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import sistemas as S

    if len(vars) < 2:
        return None
    pruebas = [[0.37 * (i + 1) * (-1) ** (i + j) + 0.11 * j for i in range(len(vars))]
               for j in range(6)]
    for w in _subexpresiones(f, set(vars)):
        try:
            S.a_polinomio(w, list(vars), Trace())
        except Exception:  # noqa: BLE001
            continue
        if not all(mx.variables(w) >= {v} for v in vars):
            continue
        gf = [_d(f, v, Trace()) for v in vars]
        gw = [_d(w, v, Trace()) for v in vars]
        paralelo = True
        for i in range(len(vars)):
            for j in range(i + 1, len(vars)):
                cruz = mx.Sub(mx.Mul(gf[i], gw[j]), mx.Mul(gf[j], gw[i]))
                for punto_ in pruebas:
                    env = dict(zip(vars, punto_))
                    try:
                        val = mx.valor_real(cruz, env)
                    except (ValueError, ZeroDivisionError, OverflowError):
                        continue
                    if val is None or abs(val) > 1e-9 * (1 + abs(mx.valor_real(gf[i], env) or 0)):
                        paralelo = False
                        break
                if not paralelo:
                    break
            if not paralelo:
                break
        if not paralelo:
            continue
        clases = []
        for p in muestras:
            signo = None
            for v, dwv in zip(vars, gw):
                a = MI._limpio(_sustituye_todo(dwv, p))
                av = mx.valor_real(a, {})
                if av is None or abs(av) < 1e-12:
                    continue
                fvv = MI._limpio(_sustituye_todo(_d(_d(f, v, Trace()), v, Trace()), p))
                fv = mx.valor_real(fvv, {})
                if fv is None:
                    continue
                signo = 0 if abs(fv) < 1e-12 else (1 if fv > 0 else -1)
                break
            if signo is None or signo == 0:
                break
            clases.append("mínimos (no estrictos)" if signo > 0 else "máximos (no estrictos)")
        if len(clases) != len(muestras) or len(set(clases)) != 1:
            continue
        trace.regla("mv.curva_composicion", f"f depende solo de w = {mx.text(w)} (∇f ∥ ∇w); "
                    f"en la curva φ′(w₀) = 0 y ∂²f/∂v² = φ″(w₀)(∂w/∂v)²: {clases[0]}",
                    why="el signo de φ″ en el nivel crítico decide la clase")
        return clases[0] + f" (exacto: f = φ({mx.text(w)}), signo de φ″ en la curva)"
    return None


def _clase_exacta(f, vars, h, valores, trace) -> str | None:
    """f − c = h^m·g con g de signo constante (polinomio sin ceros reales comprobado como
    constante, o exponencial): prueba exacta de máximo/mínimo no estricto o silla."""
    from academic_core.domain.circuits.mathlab import sistemas as S

    unicos = []
    for v in valores:
        if not any(abs(float(mx.valor_real(v, {})) - float(mx.valor_real(w, {}))) < 1e-12
                   for w in unicos):
            unicos.append(v)
    if len(unicos) != 1:
        return None
    c = unicos[0]
    ex = []
    resto_f = f
    # factor exponencial positivo fuera: f = e^u·P no se trata; solo polinomios
    try:
        p = S._a_exp(S.a_polinomio(mx.Sub(f, c if isinstance(c, mx.Expr) else mx.Num(c)),
                                   list(vars), Trace()), list(vars))
    except Exception:  # noqa: BLE001
        return _clase_por_composicion(f, vars, h, c, trace)
    m = 0
    while True:
        q = S.divide_exacto(p, h)
        if q is None or not q:
            break
        p, m = q, m + 1
    if m == 0:
        return None
    if all(sum(e) == 0 for e in p):            # g constante
        g = next(iter(p.values()))
        if m % 2 == 0:
            clase = "mínimos (no estrictos)" if g > 0 else "máximos (no estrictos)"
        else:
            clase = "ni máximos ni mínimos (h cambia de signo a través de la curva)"
        trace.regla("mv.curva_exacta", f"f − ({mx.text(c) if isinstance(c, mx.Expr) else c}) = "
                    f"{g}·h^{m} con h = 0 la curva: {clase}",
                    why="la potencia de h y el signo de la constante deciden exactamente")
        _ = resto_f, ex
        return clase + " (exacto: f − c = constante·hᵐ)"
    if m % 2 == 0:
        from academic_core.domain.circuits.mathlab import multiple as MI
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

        g = MI._bonito(Pm.to_expr({tuple((nm, e) for nm, e in zip(vars, ex_) if e): cc
                                   for ex_, cc in p.items()}))
        trace.regla("mv.curva_exacta", f"f − c = h^{m}·g con g = {mx.text(g)}: en la curva hay "
                    "mínimos donde g > 0 y máximos donde g < 0",
                    why="h^m ≥ 0 (m par): el signo de f − c es el de g")
        return (f"mínimos (no estrictos) donde {mx.text(g)} > 0 y máximos (no estrictos) donde "
                f"{mx.text(g)} < 0 (exacto: f − c = h^{m}·({mx.text(g)}))")
    return None


def _sustituye_todo(f, p):
    for v, c in p.items():
        f = mx.substitute(f, v, c)
    return f


def taylor2(f: mx.Expr, vars: list[str], centro: dict[str, mx.Expr],
            trace: Trace | None = None) -> mx.Expr:
    """P₂ = f(a) + ∇f·h + ½hᵀHh exacto; sin cota inventada (se dice)."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    trace = trace if trace is not None else Trace()
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    faltan = [v for v in vars if v not in centro]
    if faltan:
        raise _error("BAD_INPUT", f"falta el centro de {', '.join(faltan)}")
    a = {v: centro[v] for v in vars}
    f0 = _eval_exacta(f, a)
    if f0 is None:
        raise _no("f no es exacta en el centro")
    h = {v: LM._limpio(mx.Sub(mx.Sym(v), _a_num(a[v]))) for v in vars}
    P: mx.Expr = _num(Fraction(f0))
    for v in vars:
        g = _eval_exacta(_d(f, v), a)
        if g is None:
            raise _no(f"∂f/∂{v} no es exacta en el centro")
        P = mx.Add(P, mx.Mul(_num(Fraction(g)), h[v]))
    for i, vi in enumerate(vars):
        for j, vj in enumerate(vars):
            hij = _eval_exacta(_d(_d(f, vi), vj), a)
            if hij is None:
                raise _no("la Hessiana no es exacta en el centro")
            # ½hᵀHh sumando sobre todos los pares (la simetría ya cuenta 2)
            P = mx.Add(P, mx.Mul(_num(Fraction(hij) / 2), mx.Mul(h[vi], h[vj])))
    P = LM._limpio(P)
    trace.regla("mv.taylor2", f"P₂ = {mx.text(P)}",
                why="Taylor de grado 2: constante, lineal con el gradiente y "
                    "cuadrática con la Hessiana")
    trace.hipotesis("mv.taylor2_cota", "sin cota de error declarada",
                    "haría falta acotar las terceras derivadas en un disco (§5.4)")
    _verifica_taylor2(f, vars, a, P, trace)
    return P


def _verifica_taylor2(f, vars, a, P, trace) -> None:
    base = {}
    for v in vars:
        w = mx.valor_real(_a_num(a[v]), {})
        base[v] = float(w) + 0.1 if w is not None else 0.1
    cerca = base
    try:
        real = mx.valor_real(f, cerca)
        aprox = mx.valor_real(P, cerca)
    except (OverflowError, ValueError, ZeroDivisionError):
        real = aprox = None
    if None in (real, aprox):
        trace.verificacion("mv.taylor2_num", "no evaluable cerca del centro")
        return
    trace.verificacion("mv.taylor2_num",
                       f"|f − P₂| = {abs(real - aprox):.3g} a distancia 0,1 del centro")


# ---------------------------------------------------------------------------
# Lagrange y extremos en recintos
# ---------------------------------------------------------------------------


def lagrange(f: mx.Expr, g, vars: list[str],
             trace: Trace | None = None,
             no_regulares: list | None = None) -> list[tuple[tuple, object]]:
    """∇f = Σλᵢ∇gᵢ, gᵢ = 0 (una o varias ligaduras); todos los candidatos aislados
    con el valor de f en cada uno (exacto si las coordenadas lo son).

    Los puntos de la ligadura donde ∇g = 0 (ligadura no regular) son candidatos
    que el sistema de Lagrange no ve —el mínimo de x sobre la cúspide y² = x³
    está en (0, 0)—: se AÑADEN a la lista y, si se pasa ``no_regulares``, se
    anotan ahí para que quien presente el resultado lo diga."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import sistemas as S

    trace = trace if trace is not None else Trace()
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    gs = list(g) if isinstance(g, (list, tuple)) else [g]
    if not gs or len(gs) >= len(vars):
        raise _error("BAD_INPUT", "hacen falta entre 1 y n − 1 ligaduras")
    lams = []
    for k in range(len(gs)):
        nombre = "lam" + ("" if len(gs) == 1 else str(k + 1))
        while nombre in vars:
            nombre += "_"
        lams.append(nombre)
    ecuaciones = []
    for v in vars:
        e = _d(f, v, trace)
        for lam, gi in zip(lams, gs):
            e = mx.Sub(e, mx.Mul(mx.Sym(lam), _d(gi, v)))
        ecuaciones.append(MI._bonito(MI._canon(LM._limpio(e))))
    ecuaciones.extend(gs)
    trace.regla("mv.sistema", "L = f − " + " − ".join(f"{l}·({mx.text(gi)})"
                                                     for l, gi in zip(lams, gs)) +
                "; ∇L = 0: " + "; ".join(f"{mx.text(e)} = 0" for e in ecuaciones),
                why="en un extremo condicionado regular ∇f es combinación de los ∇gᵢ")
    trace.metodo("mv.lagrange", "∇f = Σλᵢ∇gᵢ más las ligaduras, por bases de Gröbner",
                 why="los extremos condicionados regulares anulan el gradiente del "
                     "lagrangiano")
    singulares = _avisa_singulares(gs, vars, trace)
    try:
        sols = S.resolver(ecuaciones, list(vars) + lams, trace)
    except UnsupportedError as exc:
        if singulares:
            sols = []
        else:
            c = _constante_en_ligadura(f, gs, vars)
            if c is None:
                raise
            trace.regla("mv.lagrange_constante", f"f vale {texto_coord(c)} en toda la ligadura",
                        why="los candidatos no están aislados porque f es constante sobre la "
                            "ligadura: todo punto es a la vez máximo y mínimo condicionado")
            raise _no(f"f es constante (= {texto_coord(c)}) sobre la ligadura: todos sus "
                      "puntos son extremos, no hay candidatos aislados") from exc
    out = []
    for s in sols:
        punto = tuple(_coord(s[v]) for v in vars)
        valor = _valor_f(f, vars, punto)
        es_singular = any(tuple(_coord(sing[v]) for v in vars) == punto for sing in singulares)
        if not es_singular:
            rg = _rango_jacobiana_en_punto(gs, vars, s)
            if rg is not None and rg < len(gs):
                es_singular = True
        if es_singular:
            trace.regla("mv.lagrange_no_regular",
                        f"({', '.join(texto_coord(c) for c in punto)}): f = {texto_coord(valor)} "
                        f"(rg(Dg) < {len(gs)}: ligadura no regular, hipótesis de Lagrange no aplicable)",
                        why="Teorema 5.17 (Pau Martín): Lagrange exige rg(Dg) = m")
            if no_regulares is not None and punto not in no_regulares:
                no_regulares.append(punto)
        else:
            trace.regla("mv.lagrange", f"({', '.join(texto_coord(c) for c in punto)}): "
                                       f"f = {texto_coord(valor)}")
        out.append((punto, valor))
    for s in singulares:
        punto = tuple(_coord(s[v]) for v in vars)
        if any(punto == p for p, _ in out):
            continue
        valor = _valor_f(f, vars, punto)
        trace.regla("mv.lagrange_no_regular",
                    f"({', '.join(texto_coord(c) for c in punto)}): f = {texto_coord(valor)} "
                    f"(rg(Dg) < {len(gs)}: ligadura no regular, hipótesis de Lagrange no aplicable)",
                    why="Lagrange solo vale donde la ligadura es regular; los puntos donde "
                        "rg(Dg) < m se añaden como candidatos y se comparan con los demás")
        out.append((punto, valor))
        if no_regulares is not None and punto not in no_regulares:
            no_regulares.append(punto)
    if not out:
        trace.regla("mv.lagrange", "sistema sin solución real: sin candidatos")
        return out
    vmax = max(out, key=lambda c: _float(c[1]))
    vmin = min(out, key=lambda c: _float(c[1]))
    acotada = len(vars) in (2, 3) and len(gs) == 1 and _es_acotada(gs[0], vars)
    trace.regla("mv.lagrange_resumen",
                f"mayor valor {texto_coord(vmax[1])} en ({', '.join(texto_coord(c) for c in vmax[0])}); "
                f"menor {texto_coord(vmin[1])} en ({', '.join(texto_coord(c) for c in vmin[0])})",
                why=("la ligadura es compacta (Weierstrass): son el máximo y el mínimo absolutos"
                     " (más los puntos singulares avisados, si los hay)") if acotada else
                    "comparación de candidatos; sin compacidad comprobada no se afirma que "
                    "sean extremos absolutos")
    return out


def comprueba_constante(f, gs, vars, c, trace) -> None:
    """f − c ∈ ⟨g₁, …⟩ (forma normal 0 respecto de su base de Gröbner): f = c en
    TODA la ligadura, exacto (no solo en los puntos de prueba)."""
    from academic_core.domain.circuits.mathlab import sistemas as S

    try:
        polis = [S._a_exp(S.a_polinomio(g, list(vars), Trace()), list(vars)) for g in gs]
        dif = S._a_exp(S.a_polinomio(mx.Sub(f, _a_num(c)), list(vars), Trace()), list(vars))
        G = S.grobner(polis, S.grevlex)
        if S._reduce(dif, G):
            raise _no("f − c no está en el ideal de la ligadura: f no es constante en ella")
    except UnsupportedError as exc:
        if "no está en el ideal" in str(exc):
            raise
        trace.aviso("mv.constante_muestreo", "f = c comprobado en muchos puntos de la "
                    "ligadura (no polinómico: sin prueba por ideales)")
        return
    trace.verificacion("mv.constante_ideal", f"f − {texto_coord(c)} pertenece al ideal de "
                       "las ligaduras: f es constante en toda la ligadura",
                       why="forma normal 0 respecto de una base de Gröbner")


def _es_acotada(g, vars) -> bool:
    try:
        _acotada(g, vars, Trace())
        return True
    except (UnsupportedError, ValidationError):
        return False


def _constante_en_ligadura(f, gs, vars):
    """Valor de f si es el mismo en muchos puntos de la ligadura (una ligadura
    polinómica en 2 o 3 variables: se fijan todas menos la primera en una rejilla y
    se resuelve en ella)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    if len(gs) != 1 or len(vars) not in (2, 3):
        return None
    x, resto = vars[0], vars[1:]
    valores = []
    rejilla = [Fraction(k, 7) for k in range(-20, 21)]
    combos = ([(a,) for a in rejilla] if len(resto) == 1 else
              [(a, b) for a in rejilla[::3] for b in rejilla[::3]])
    for combo in combos:
        h = gs[0]
        for v, c in zip(resto, combo):
            h = mx.substitute(h, v, _num(c))
        coefs = RZ._polinomio_de(h, x)
        if coefs is None or len(RZ._recorta(coefs)) < 2:
            continue
        for r in RZ.raices_polinomio(coefs).raices:
            v = mx.valor_real(f, {x: r.x, **{u: float(c) for u, c in zip(resto, combo)}})
            if v is not None:
                valores.append(float(v))
    if len(valores) < 4 or max(valores) - min(valores) > 1e-9 * max(1.0, abs(valores[0])):
        return None
    q = Fraction(valores[0]).limit_denominator(10 ** 6)
    return q if abs(float(q) - valores[0]) < 1e-12 else valores[0]


def _valor_f(f: mx.Expr, vars: list[str], punto: tuple):
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import trig as T

    if all(isinstance(c, Fraction) for c in punto):
        v = _eval_exacta(f, dict(zip(vars, punto)))
        if v is not None:
            return Fraction(v)
    if all(not isinstance(c, float) for c in punto):
        e = f
        for v, c in zip(vars, punto):
            e = mx.substitute(e, v, _a_num(c))
        e = LM._limpio(T.simplify(e))
        q = mx.exact_value(e)
        return Fraction(q) if q is not None else e
    return float(mx.valor_real(f, {v: _float(c) for v, c in zip(vars, punto)}))


def _det_simbolico(mat: list[list[mx.Expr]]) -> mx.Expr:
    k = len(mat)
    if k == 1:
        return mat[0][0]
    if k == 2:
        return mx.Sub(mx.Mul(mat[0][0], mat[1][1]), mx.Mul(mat[0][1], mat[1][0]))
    res: mx.Expr = mx.Num(Fraction(0))
    for j in range(k):
        sub = [row[:j] + row[j + 1:] for row in mat[1:]]
        cofactor = _det_simbolico(sub)
        termino = mx.Mul(mat[0][j], cofactor)
        if j % 2 == 1:
            res = mx.Sub(res, termino)
        else:
            res = mx.Add(res, termino)
    return res


def _rango_jacobiana_en_punto(gs, vars, s: dict) -> int | None:
    env = {}
    for v in vars:
        val = s.get(v)
        if val is None:
            return None
        if isinstance(val, (int, float, Fraction)):
            env[v] = float(val)
        else:
            c = _coord(val)
            if c is None:
                return None
            env[v] = _float(c)
    m = len(gs)
    n = len(vars)
    M = []
    for gi in gs:
        fila = []
        for v in vars:
            dgi = _d(gi, v)
            try:
                der_val = mx.valor_real(dgi, env)
            except Exception:
                return None
            if der_val is None:
                return None
            fila.append(float(der_val))
        M.append(fila)
    A = [list(row) for row in M]
    rank = 0
    tol = 1e-9
    col = 0
    for row in range(m):
        while col < n:
            piv = max(range(row, m), key=lambda r: abs(A[r][col]))
            if abs(A[piv][col]) > tol:
                A[row], A[piv] = A[piv], A[row]
                piv_val = A[row][col]
                for r in range(row + 1, m):
                    factor = A[r][col] / piv_val
                    for c in range(col, n):
                        A[r][c] -= factor * A[row][c]
                rank += 1
                col += 1
                break
            col += 1
    return rank


def _avisa_singulares(gs, vars, trace) -> list:
    """Lagrange exige ∇g ≠ 0 (o rango completo m) en la ligadura: se comprueba si hay
    puntos de la ligadura donde falla rg(Dg) < m, que serían candidatos extra (Teorema 5.17 y Lema 9.3)."""
    import itertools

    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import sistemas as S

    m = len(gs)
    n = len(vars)
    if m == 1:
        try:
            sing = S.resolver([gs[0]] + [_d(gs[0], v) for v in vars], list(vars), Trace())
        except UnsupportedError:
            sing = None
    else:
        J = [[_d(gi, v) for v in vars] for gi in gs]
        menores = []
        for cols in itertools.combinations(range(n), m):
            submat = [[J[i][c] for c in cols] for i in range(m)]
            menores.append(LM._limpio(_det_simbolico(submat)))
        eqs_sing = list(gs) + menores
        try:
            sing = S.resolver(eqs_sing, list(vars), Trace())
        except UnsupportedError:
            sing = None

    if sing:
        trace.aviso("mv.lagrange_singular", f"la ligadura tiene puntos con rg(Dg) < {m}: " + "; ".join(
            "(" + ", ".join(texto_coord(_coord(s[v])) for v in vars) + ")" for s in sing) +
            " — son candidatos que Lagrange no ve; evalúa f en ellos")
    elif sing == []:
        trace.verificacion("mv.lagrange_regular", f"rg(Dg) = {m} en toda la variedad de ligaduras")
    else:
        trace.aviso("mv.lagrange_regular_no_decidida", "no se ha podido decidir si la "
                    f"ligadura tiene puntos con rg(Dg) < {m} (serían candidatos extra)")
    return list(sing or [])
