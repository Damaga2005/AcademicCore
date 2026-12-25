# SPDX-License-Identifier: MIT
"""Jacobiana, cadena, implicita, hessiana y puntos criticos, en el bloque escindido de ``varias.py``.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculo_hessiano.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: jacobiana, cadena, implicita, hessiana, texto_coord, puntos_criticos.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.varias_base import (
    _d,
    _direcciones,
    _error,
    _es_cero_racional,
    _eval_exacta,
    _no,
    _nodos_mv,
)
from academic_core.errors import UnsupportedError


def jacobiana(fs: list[mx.Expr], vars: list[str],
              trace: Trace | None = None) -> list[list[mx.Expr]]:
    """Matriz de parciales con cada entrada derivada con pasos."""

    trace = trace if trace is not None else Trace()
    if not fs:
        raise _error("BAD_INPUT", "se necesita al menos una función")
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    J = [[_d(f, v, trace) for v in vars] for f in fs]
    trace.regla("mv.jacobiana", f"matriz {len(fs)}×{len(vars)} de derivadas parciales",
                why="cada fila es el gradiente de una componente")
    _verifica_jacobiana(fs, vars, J, trace)
    return J


def _verifica_jacobiana(fs, vars, J, trace) -> None:
    from academic_core.domain.circuits.mathlab import verify as V

    puntos = V.sampled_points(sorted(set(vars)), count=6)
    malos = 0
    for p in puntos:
        h = 1e-6
        for i, f in enumerate(fs):
            for j, v in enumerate(vars):
                try:
                    a = mx.valor_real(J[i][j], p)
                    f1 = mx.valor_real(f, {**p, v: p[v] + h})
                    f0 = mx.valor_real(f, {**p, v: p[v] - h})
                except (OverflowError, ValueError, ZeroDivisionError):
                    continue
                if None in (a, f1, f0):
                    continue
                if abs(a - (f1 - f0) / (2 * h)) > 1e-4 * max(1.0, abs(a)):
                    malos += 1
    if malos:
        raise _error("DISCREPANT", f"{malos} parciales no coinciden por diferencias")
    trace.verificacion("mv.jacobiana_num", "parciales frente a diferencias centradas")


def cadena(f: mx.Expr, sustituciones: dict[str, mx.Expr], t: str,
            trace: Trace | None = None) -> mx.Expr:
    """d/dt f(x(t)) = Σ ∂f/∂xᵢ·dxᵢ/dt, verificada contra derivar lo sustituido."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import verify as V

    trace = trace if trace is not None else Trace()
    total: mx.Expr = mx.Num(Fraction(0))
    for var, xt in sustituciones.items():
        parcial = _d(f, var, trace)
        en_curva = parcial
        for w, xw in sustituciones.items():
            en_curva = mx.substitute(en_curva, w, xw)
        dx = _d(xt, t)
        total = mx.Add(total, mx.Mul(en_curva, dx))
        trace.regla("mv.cadena_termino", f"∂f/∂{var}|curva·d{var}/dt",
                    why="cada variable intermedia aporta su eslabón evaluado en la curva")
    compuesta = f
    for var, xt in sustituciones.items():
        compuesta = mx.substitute(compuesta, var, xt)
    directa = _d(compuesta, t)
    total = LM._limpio(total)
    iguales, _, _ = V.check_equivalence(total, directa)
    if not iguales:
        raise _error("INTERNAL", "la cadena no coincide con derivar lo sustituido")
    trace.verificacion("mv.cadena_equiv", "cadena = derivada de la compuesta (exacto)")
    return total


def _reducida(e: mx.Expr) -> mx.Expr:
    """El cociente sin factor común (−2x/(2y) es −x/y), si la simplificación lo acorta."""
    from academic_core.domain.circuits.mathlab import contrato as C
    try:
        s = C.calcular(C.Peticion("simplificar", mx.text(e))).exacto_expr
    except Exception:  # noqa: BLE001 - sin simplificar también vale
        return e
    return s if isinstance(s, mx.Expr) and len(mx.text(s)) < len(mx.text(e)) else e


def implicita(F: mx.Expr, x: str, y: str, trace: Trace | None = None) -> mx.Expr:
    """y′ = −Fx/Fy con Fy ≠ 0 comprobado; identidad Fx + Fy·y′ = 0 exacta."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    trace = trace if trace is not None else Trace()
    Fx, Fy = _d(F, x, trace), _d(F, y, trace)
    if LM._identico_cero(Fy):
        raise _error("HYPOTHESIS", "Fy es idénticamente 0: no hay función implícita")
    trace.hipotesis("implicita.fy", "Fy ≠ 0 en el punto",
                    "se cumple si el punto no anula Fy (se comprueba al evaluar)")
    yp = _reducida(LM._limpio(mx.Div(mx.Neg(Fx), Fy)))
    trace.regla("mv.implicita", f"y′ = −Fx/Fy = {mx.text(yp)}",
                why="derivar F(x, y(x)) = 0 y despejar y′")
    resto = LM._limpio(mx.Add(Fx, mx.Mul(Fy, yp)))
    if not _es_cero_racional(resto):
        raise _error("INTERNAL", "Fx + Fy·y′ no se anula idénticamente")
    trace.verificacion("mv.implicita_id", "Fx + Fy·y′ = 0 idéntico")
    return yp


# ---------------------------------------------------------------------------
# Hessiana, Sylvester, puntos críticos, Taylor-2
# ---------------------------------------------------------------------------


def hessiana(f: mx.Expr, vars: list[str], punto: dict | None = None,
             trace: Trace | None = None, simbolica: bool = False
             ) -> tuple[list[list[mx.Expr]], str]:
    """Hessiana exacta y clase por Sylvester (2×2 completa; n > 2 solo definida).

    Sin punto y con entradas que dependen de él, ``simbolica`` devuelve la matriz
    general en vez de negarse: la clase queda para cuando se dé el punto.
    """

    trace = trace if trace is not None else Trace()
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    H = [[_d(_d(f, a), b) for b in vars] for a in vars]
    trace.regla("mv.hessiana", "matriz de segundas derivadas (Schwarz: simétrica)",
                why="el orden de derivación no importa con parciales continuas")
    from academic_core.domain.circuits.mathlab import verify as V

    for i in range(len(vars)):
        for j in range(i + 1, len(vars)):
            iguales, _, _ = V.check_equivalence(H[i][j], H[j][i])
            if not iguales:
                raise _error("INTERNAL", "Hessiana no simétrica (Schwarz falla)")
    trace.verificacion("mv.hessiana_sim", "Hxy = Hyx exacta (Schwarz)")
    if punto is None and any(mx.exact_value(h) is None for fila in H for h in fila):
        if simbolica:
            return H, "la clase depende del punto: da «punto» para aplicar Sylvester"
        raise _no("la Hessiana depende del punto: el criterio de segundo orden no "
                  "decide sin evaluar en el punto crítico")
    M = [[_eval_exacta(h, punto or {}) if punto else mx.exact_value(h) for h in fila]
         for fila in H]
    if any(v is None for fila in M for v in fila):
        raise _no("la Hessiana no es exacta en el punto")
    M = [[Fraction(v) for v in fila] for fila in M]
    donde = (" en (" + ", ".join(str(punto[v]) for v in vars) + ")") if punto else ""
    menores = _menores(M)
    trace.regla("mv.hessiana_valor",
                f"H{donde} = [" + "; ".join(", ".join(str(x) for x in fila) for fila in M) + "]; "
                + ", ".join(f"Δ{k + 1} = {d}" for k, d in enumerate(menores)),
                why="menores principales de la esquina superior izquierda")
    try:
        clase = _sylvester(M)
    except UnsupportedError:
        trace.regla("mv.sylvester", "el criterio de segundo orden no decide",
                    why="algún menor es nulo y no hay autovalores de signos opuestos")
        raise
    trace.regla("mv.sylvester", f"menores principales → {clase}",
                why={"mínimo": "todos los Δk > 0: definida positiva",
                     "máximo": "Δk alternan empezando por Δ1 < 0: definida negativa"}.get(
                    clase, "hay autovalores de los dos signos: indefinida"))
    return H, clase


def _menores(M: list[list[Fraction]]) -> list[Fraction]:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    K = L.cuerpo("Q")
    return [Fraction(L.determinante([[K.de(M[i][j]) for j in range(k)] for i in range(k)], K))
            for k in range(1, len(M) + 1)]


def _sylvester(M: list[list[Fraction]]) -> str:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    n = len(M)
    K = L.cuerpo("Q")
    menores = []
    for k in range(1, n + 1):
        menores.append(L.determinante([[K.de(M[i][j]) for j in range(k)] for i in range(k)], K))
    if all(d > 0 for d in menores):
        return "mínimo"
    if all(((-1) ** (k + 1)) * menores[k] > 0 for k in range(n)):
        return "máximo"
    if n == 2 and menores[1] < 0:
        return "punto de silla"
    if n == 2 and menores[1] == 0:
        raise _no("menor principal nulo (semidefinida): el criterio de segundo orden "
                  "no decide")
    if n == 2:
        raise _no("Hessiana indefinida no silla en 2×2: caso imposible (error interno)")
    # n > 2: H simétrica tiene todos sus autovalores reales, así que la regla de
    # Descartes sobre det(λI − H) cuenta exactamente los positivos y los negativos
    pos, neg = _signos_autovalores(M)
    if pos and neg:
        return "punto de silla"
    raise _no("Hessiana semidefinida (autovalor nulo): el criterio de segundo orden "
              "no decide")


def _signos_autovalores(M: list[list[Fraction]]) -> tuple[int, int]:
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

    c = AL.polinomio_caracteristico(M)
    while c and c[0] == 0:
        c = c[1:]

    def cambios(seq):
        s = [x for x in seq if x != 0]
        return sum(1 for a, b in zip(s, s[1:]) if (a > 0) != (b > 0))
    pos = cambios(c)
    neg = cambios([x * (-1) ** k for k, x in enumerate(c)])
    return pos, neg


def _coord(z):
    """Valor de :mod:`sistemas` → Fraction si es racional, expresión si es exacto
    irracional, float si solo se conoce numérico."""
    q = z.fraccion
    if q is not None:
        return q
    return z.expr if z.exacto else z.x


def texto_coord(c) -> str:
    if isinstance(c, Fraction):
        return str(c)
    if isinstance(c, float):
        return f"≈ {c:.10g}"
    return mx.text(c)


def _float(c) -> float:
    if isinstance(c, (Fraction, float, int)):
        return float(c)
    return float(mx.valor_real(c, {}))


def _clasifica(f: mx.Expr, vars: list[str], punto: tuple, trace: Trace) -> str:
    clase = _clasifica_hessiana(f, vars, punto, trace)
    if clase.startswith("sin clasificar"):
        otra = _clasifica_entorno(f, vars, punto, trace)
        if otra is not None:
            return otra
    return clase


def _clasifica_entorno(f, vars, punto, trace) -> str | None:
    """Hessiana degenerada: signo de f(p + h) − f(p) en muchas direcciones y radios.
    Valores mayores y menores ⇒ silla; si no, extremo (comprobación numérica)."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    fc = MI.compilar(f, list(vars))
    if fc is None:
        return None
    x0 = [_float(c) for c in punto]
    try:
        f0 = fc(x0)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    n = len(vars)
    if n > 3:
        return None
    dirs = _direcciones(n) if n > 1 else [(1.0,), (-1.0,)]
    signos = set()
    for paso in (1e-1, 3e-2, 1e-2):
        for u in dirs:
            try:
                d = fc([a + paso * b for a, b in zip(x0, u)]) - f0
            except (ValueError, ZeroDivisionError, OverflowError):
                continue
            if abs(d) > 1e-13 * max(1.0, abs(f0)):
                signos.add(1 if d > 0 else -1)
    if signos == {1, -1}:
        clase = "punto de silla (f toma valores mayores y menores muy cerca)"
    elif signos == {1}:
        clase = "mínimo (Hessiana degenerada; comparando f en un entorno)"
    elif signos == {-1}:
        clase = "máximo (Hessiana degenerada; comparando f en un entorno)"
    else:
        return None
    trace.regla("mv.orden_superior", f"Hessiana degenerada: f(p + h) − f(p) en "
                f"{len(dirs)} direcciones y 3 radios → {clase}",
                why="el criterio de segundo orden no decide; se compara f con su valor "
                    "en el punto (comprobación numérica en un entorno)")
    return clase


def _clasifica_hessiana(f: mx.Expr, vars: list[str], punto: tuple, trace: Trace) -> str:
    if all(isinstance(c, Fraction) for c in punto):
        try:
            return hessiana(f, vars, dict(zip(vars, punto)), trace)[1]
        except UnsupportedError:
            return "sin clasificar (segundo orden no decide)"
    # coordenadas irracionales o numéricas: la Hessiana se evalúa en coma flotante
    env = {v: _float(c) for v, c in zip(vars, punto)}
    H = [[float(mx.valor_real(_d(_d(f, a), b), env)) for b in vars] for a in vars]
    n = len(vars)
    escala = max(1.0, max(abs(h) for fila in H for h in fila))
    menores = [_det_float([fila[:k] for fila in H[:k]]) for k in range(1, n + 1)]
    tol = 1e-9 * escala ** n
    trace.regla("mv.hessiana_valor",
                "H en (" + ", ".join(texto_coord(c) for c in punto) + ") ≈ [" + "; ".join(
                    ", ".join(f"{x:.6g}" for x in fila) for fila in H) + "]; " + ", ".join(
                    f"Δ{k + 1} ≈ {d:.6g}" for k, d in enumerate(menores)),
                why="coordenadas con raíces: la Hessiana se evalúa en coma flotante")
    if abs(menores[-1]) <= tol:
        return "sin clasificar (Hessiana casi singular en coma flotante)"
    if any(abs(d) <= tol for d in menores):
        clase = "punto de silla"     # no singular y no definida ⇒ indefinida
    elif all(d > 0 for d in menores):
        clase = "mínimo"
    elif all(((-1) ** (k + 1)) * menores[k] > 0 for k in range(n)):
        clase = "máximo"
    else:
        clase = "punto de silla"
    trace.regla("mv.sylvester_num", f"Hessiana evaluada en coma flotante → {clase}",
                why="punto con coordenadas irracionales: signo de menores con margen")
    return clase


def _det_float(M: list[list[float]]) -> float:
    M = [list(f) for f in M]
    n, det = len(M), 1.0
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(M[i][k]))
        if M[piv][k] == 0:
            return 0.0
        if piv != k:
            M[k], M[piv] = M[piv], M[k]
            det = -det
        det *= M[k][k]
        for i in range(k + 1, n):
            r = M[i][k] / M[k][k]
            for j in range(k, n):
                M[i][j] -= r * M[k][j]
    return det


def puntos_criticos(f: mx.Expr, vars: list[str],
                    trace: Trace | None = None) -> list[tuple[tuple, str]]:
    """Todos los puntos críticos aislados (∇f = 0, también no lineal) y su clase
    por la Hessiana; coordenadas exactas (racionales o con √) o numéricas."""
    from academic_core.domain.circuits.mathlab import sistemas as S

    trace = trace if trace is not None else Trace()
    if not vars:
        raise _error("BAD_INPUT", "se necesita al menos una variable")
    grad = [_d(f, v, trace) for v in vars]
    trace.regla("mv.sistema", "∇f = 0: " + "; ".join(
        f"∂f/∂{v} = {mx.text(g)} = 0" for v, g in zip(vars, grad)),
        why="un extremo interior de una función diferenciable anula el gradiente")
    trace.metodo("mv.criticos", "el sistema se resuelve por bases de Gröbner",
                 why="eliminación exacta: no se pierde ninguna solución ni se inventa")
    try:
        sols = S.resolver(grad, list(vars), trace)
    except UnsupportedError as exc:
        if "no es polinómico" not in str(exc):
            raise
        if (fracciones := [_fraccion(g) for g in grad]) and all(q is not None for q in fracciones):
            sols = _sin_denominadores(fracciones, list(vars), trace)
        elif any(isinstance(n, mx.Call) and n.name in ("sin", "cos") for n in _nodos_mv(f)):
            return _criticos_trigonometricos(f, list(vars), grad, trace)
        else:
            raise
    if not sols:
        trace.regla("mv.criticos", "∇f = 0 no tiene solución real: sin puntos críticos")
        return []
    out = []
    for s in sols:
        punto = tuple(_coord(s[v]) for v in vars)
        clase = _clasifica(f, vars, punto, trace)
        trace.regla("mv.criticos", f"({', '.join(texto_coord(c) for c in punto)}): {clase}")
        out.append((punto, clase))
    return out


def _fraccion(e: mx.Expr) -> tuple[dict, dict] | None:
    """(arriba, abajo), dos polinomios, de una expresión con divisiones; None si hay algo más que cuentas."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    if isinstance(e, mx.Num):
        return Pm.const(e.value), Pm.const(1)
    if isinstance(e, mx.Sym):
        return Pm.variable(e.name), Pm.const(1)
    if isinstance(e, mx.Neg):
        return None if (q := _fraccion(e.arg)) is None else (Pm.scale(q[0], -1), q[1])
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        a, b = _fraccion(e.left), _fraccion(e.right)
        if a is None or b is None:
            return None
        if isinstance(e, mx.Mul):
            return Pm.mul(a[0], b[0]), Pm.mul(a[1], b[1])
        if isinstance(e, mx.Div):
            return None if Pm.is_zero(b[0]) else (Pm.mul(a[0], b[1]), Pm.mul(a[1], b[0]))
        if a[1] == b[1]:
            return Pm.add(a[0], b[0], 1 if isinstance(e, mx.Add) else -1), a[1]
        return Pm.add(Pm.mul(a[0], b[1]), Pm.mul(b[0], a[1]), 1 if isinstance(e, mx.Add) else -1), Pm.mul(a[1], b[1])
    if isinstance(e, mx.Pow) and isinstance(e.exponent, mx.Num) and Fraction(e.exponent.value).denominator == 1 and abs(e.exponent.value) <= 8:
        n, q = int(e.exponent.value), _fraccion(e.base)
        if q is None or n < 0 and Pm.is_zero(q[0]):
            return None
        arriba, abajo = (q if n >= 0 else q[::-1])
        a, b = Pm.const(1), Pm.const(1)
        for _ in range(abs(n)):
            a, b = Pm.mul(a, arriba), Pm.mul(b, abajo)
        return a, b
    return None


def _sin_denominadores(fracciones: list, vars: list[str], trace: Trace) -> list[dict]:
    """El gradiente es 0 donde lo es cada numerador y no lo es ningún denominador."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales as ev
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm
    from academic_core.domain.circuits.mathlab import sistemas as S

    arriba = [Pm.to_expr(n) for n, _d in fracciones]
    abajo = [Pm.to_expr(d) for _n, d in fracciones]
    trace.regla("mv.denominadores", "Se quitan los denominadores: " + "; ".join(f"{mx.text(n)} = 0" for n in arriba), why="una fracción es 0 cuando lo es lo de arriba y lo de abajo no")
    out = []
    for s in S.resolver(arriba, vars, trace):
        en = {v: float(ev.valor_real(c, {}) if isinstance(c := _coord(q), mx.Expr) else c) for v, q in s.items()}
        if all(abs(ev.valor_real(d, en) or 0.0) > 1e-9 for d in abajo):
            out.append(s)
    return out


def _lineal_entera(e: mx.Expr, vars: list[str]) -> dict[str, int] | None:
    """e = Σ kᵢ·vᵢ con kᵢ enteros (sin término constante)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    try:
        p = Pm.as_poly(e)
    except Exception:  # noqa: BLE001
        return None
    out = {}
    for m, c in p.items():
        if len(m) != 1 or m[0][1] != 1 or m[0][0] not in vars or c.denominator != 1:
            return None
        out[m[0][0]] = int(c)
    return out


def _sc(nombre: str, comb: dict[str, int]) -> mx.Expr:
    """sin/cos de Σ kᵢvᵢ en polinomio de s_v = sen v, c_v = cos v (adición)."""
    items = [(v, k) for v, k in comb.items() if k]
    if not items:
        return mx.Num(Fraction(0 if nombre == "sin" else 1))
    v, k = items[0]
    resto = dict(items[1:])
    if k < 0:
        a_s, a_c = mx.Neg(_sc("sin", {v: -k})), _sc("cos", {v: -k})
    elif k == 1:
        a_s, a_c = mx.Sym("s_" + v), mx.Sym("c_" + v)
    else:
        p_s, p_c = _sc("sin", {v: k - 1}), _sc("cos", {v: k - 1})
        s1, c1 = mx.Sym("s_" + v), mx.Sym("c_" + v)
        a_s = mx.Add(mx.Mul(p_s, c1), mx.Mul(p_c, s1))
        a_c = mx.Sub(mx.Mul(p_c, c1), mx.Mul(p_s, s1))
    if not resto:
        return a_s if nombre == "sin" else a_c
    b_s, b_c = _sc("sin", resto), _sc("cos", resto)
    if nombre == "sin":
        return mx.Add(mx.Mul(a_s, b_c), mx.Mul(a_c, b_s))
    return mx.Sub(mx.Mul(a_c, b_c), mx.Mul(a_s, b_s))


def _a_seno_coseno(e: mx.Expr, vars: list[str]) -> mx.Expr:
    if isinstance(e, mx.Call) and e.name in ("sin", "cos") and len(e.args) == 1:
        comb = _lineal_entera(e.args[0], vars)
        if comb is None:
            raise _no(f"{mx.text(e)}: argumento no lineal entero en las variables")
        return _sc(e.name, comb)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_a_seno_coseno(e.left, vars), _a_seno_coseno(e.right, vars))
    if isinstance(e, mx.Neg):
        return mx.Neg(_a_seno_coseno(e.arg, vars))
    if isinstance(e, mx.Pow):
        return mx.Pow(_a_seno_coseno(e.base, vars), e.exponent)
    if isinstance(e, mx.Sym) and e.name in vars:
        raise _no(f"{e.name} aparece fuera de sen/cos: el sistema no es periódico")
    if isinstance(e, mx.Call):
        raise _no(f"{mx.text(e)}: solo se tratan sen y cos")
    return e


def _angulo(sv, cv) -> mx.Expr:
    """θ ∈ [0, 2π) con sen θ = s, cos θ = c: q·π si es notable; si no, arccos."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    sx, cx = sv.x, cv.x
    ang = math.atan2(sx, cx) % (2 * math.pi)
    q = Fraction(ang / math.pi).limit_denominator(12)
    if abs(float(q) * math.pi - ang) < 1e-12:
        return MI._limpio(mx.Mul(mx.Num(q), mx.Const("pi"))) if q else mx.Num(Fraction(0))
    c = cv.expr if cv.exacto else mx.Num(Fraction(cx))
    base = mx.Call("acos", (c,))
    return base if sx >= 0 else MI._limpio(mx.Sub(mx.Mul(mx.Num(2), mx.Const("pi")), base))


def _criticos_trigonometricos(f, vars, grad, trace):
    """∇f = 0 con sen/cos de combinaciones enteras: sᵥ = sen v, cᵥ = cos v con
    sᵥ² + cᵥ² = 1 lo vuelve polinómico; cada (s, c) da un ángulo único en [0, 2π)."""
    from academic_core.domain.circuits.mathlab import sistemas as S

    incog = [p + v for v in vars for p in ("s_", "c_")]
    ecs = [_a_seno_coseno(g, vars) for g in grad]
    ecs += [mx.Sub(mx.Add(mx.Pow(mx.Sym("s_" + v), mx.Num(2)),
                          mx.Pow(mx.Sym("c_" + v), mx.Num(2))), mx.Num(1)) for v in vars]
    trace.regla("mv.trig_poli", "sᵥ = sen v, cᵥ = cos v (fórmulas de adición) y "
                "sᵥ² + cᵥ² = 1: " + "; ".join(f"{mx.text(e)} = 0" for e in ecs),
                why="el sistema trigonométrico pasa a polinómico sin perder soluciones; "
                    "cada par (sen, cos) fija el ángulo en [0, 2π)")
    sols = S.resolver(ecs, incog, trace)
    out = []
    for s_ in sols:
        punto = tuple(_angulo(s_["s_" + v], s_["c_" + v]) for v in vars)
        punto = tuple(Fraction(0) if mx.exact_value(c) == 0 else c for c in punto)
        clase = _clasifica(f, vars, punto, trace)
        trace.regla("mv.criticos", f"({', '.join(texto_coord(c) for c in punto)}): {clase}")
        out.append((punto, clase))
    out.sort(key=lambda t: tuple(_float(c) for c in t[0]))
    trace.regla("mv.periodico", "f es 2π-periódica en cada variable: los puntos críticos "
                "son los de [0, 2π)ⁿ más múltiplos de 2π en cada coordenada")
    return out
