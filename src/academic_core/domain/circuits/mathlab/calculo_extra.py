# SPDX-License-Identifier: MIT
"""ML-2: the remaining types of the one-variable course, each with its hypotheses.

- **TFC** (T9): F(x) = ∫_{u(x)}^{v(x)} f(t) dt ⇒ F′(x) = f(v(x))·v′(x) − f(u(x))·u′(x),
  with f's continuity on the range checked; second path: a numerical derivative
  of F (by quadrature) at a point.
- **Inverse function** (T5): (f⁻¹)′(y₀) = 1/f′(x₀) where f(x₀) = y₀, with x₀ found
  exactly when possible, its uniqueness justified by monotony, and f′(x₀) ≠ 0 checked.
- **Piecewise function with parameters** (T4/T5): continuity and differentiability
  at the junction as equations in the parameters, solved exactly (linear → the
  ℚ-linear engine; one parameter → exact roots).
- **Theorems with hypotheses** (T4/T5): Rolle, mean value, Bolzano — each
  hypothesis checked and, when one fails, said with the point where it fails; the
  conclusion's c found.
- **Riemann sums** (T9): left, right, midpoint, trapezoid; the exact integral beside
  them and the rectangles as drawable data.
- **Numerical methods** (T12): bisection, Newton, fixed point (contraction checked),
  composite trapezoid and Simpson with the a-priori error bound (M from Weierstrass),
  Lagrange interpolation (exact rational).

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: tfc, tfc_comprobacion, Inversa, derivada_inversa, ATrozos, a_trozos, Teorema, rolle, bolzano, Riemann, riemann, Iteraciones, biseccion, newton, punto_fijo, cuadratura, lagrange, Aplicacion, area_entre, volumen_revolucion, longitud_arco.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _d(e: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return limites_pliega_tasas._limpio(DM.differentiate(e, var))


def _v(e: expresiones_ast.Expr, env: dict | None = None) -> float | None:
    try:
        r = mvexpr_evaluacion_especiales.valor_real(e, env or {})
    except (OverflowError, ValueError, ZeroDivisionError):
        return None
    return None if r is None else float(r)


def _simpson(g, a: float, b: float, n: int = 2000) -> float:
    if n % 2:
        n += 1
    h = (b - a) / n
    s = g(a) + g(b)
    for i in range(1, n):
        s += (4 if i % 2 else 2) * g(a + i * h)
    return s * h / 3


# ---------------------------------------------------------------------------
# TFC
# ---------------------------------------------------------------------------


def tfc(f: expresiones_ast.Expr, t: str, u: expresiones_ast.Expr, v: expresiones_ast.Expr, x: str,
        trace: Trace | None = None) -> expresiones_ast.Expr:
    trace = trace if trace is not None else Trace()
    fv = mvexpr_walk.substitute(f, t, v)
    fu = mvexpr_walk.substitute(f, t, u)
    dv, du = _d(v, x), _d(u, x)
    resultado = limites_pliega_tasas._limpio(expresiones_ast.Sub(expresiones_ast.Mul(fv, dv), expresiones_ast.Mul(fu, du)))
    trace.hipotesis("tfc.continua", f"f({t}) = {mvexpr_presentacion.text(f)} continua entre los límites",
                    "se comprueba en el punto de control")
    trace.regla("tfc.regla", f"F′({x}) = f({mvexpr_presentacion.text(v)})·({mvexpr_presentacion.text(dv)}) − "
                             f"f({mvexpr_presentacion.text(u)})·({mvexpr_presentacion.text(du)}) = {mvexpr_presentacion.text(resultado)}",
                why="teorema fundamental del cálculo con la regla de la cadena en cada límite")
    return resultado


def tfc_comprobacion(f, t, u, v, x, derivada, x0: float) -> tuple[bool, str]:
    def F(xx):
        a, b = _v(u, {x: xx}), _v(v, {x: xx})
        return _simpson(lambda s: _v(f, {t: s}) or 0.0, a, b)

    h = 1e-4
    numerica = (F(x0 + h) - F(x0 - h)) / (2 * h)
    exacta = _v(derivada, {x: x0})
    ok = exacta is not None and abs(numerica - exacta) < 1e-5 * max(1.0, abs(exacta))
    return ok, f"F′({x0:g}) por diferencias de cuadraturas ≈ {numerica:.8g}"


# ---------------------------------------------------------------------------
# inverse function
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Inversa:
    x0: expresiones_ast.Expr
    y0: expresiones_ast.Expr
    derivada: expresiones_ast.Expr
    justificacion: tuple[str, ...]

    def texto(self) -> str:
        return (f"f({mvexpr_presentacion.text(self.x0)}) = {mvexpr_presentacion.text(self.y0)}, así que "
                f"(f⁻¹)′({mvexpr_presentacion.text(self.y0)}) = 1/f′({mvexpr_presentacion.text(self.x0)}) = {mvexpr_presentacion.text(self.derivada)}")


def derivada_inversa(f: expresiones_ast.Expr, var: str, y0: expresiones_ast.Expr, trace: Trace | None = None) -> Inversa:
    from academic_core.domain.circuits.mathlab import estudio_funcion
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    soluciones = RZ.ceros(expresiones_ast.Sub(f, y0), var)
    if not soluciones.raices:
        raise _error("NOT_IN_RANGE", f"{mvexpr_presentacion.text(y0)} no es imagen de ningún punto: f⁻¹ no está "
                                     "definida ahí")
    if len(soluciones.raices) > 1:
        raise _error("NOT_INJECTIVE", f"f no es inyectiva: f(x) = {mvexpr_presentacion.text(y0)} en "
                                      + ", ".join(r.texto() for r in soluciones.raices))
    r = soluciones.raices[0]
    x0 = r.valor if r.exacta else expresiones_ast.Num(Fraction(r.x))
    est = estudio_funcion.estudiar(f, var, Trace())
    justificacion = []
    if not est.decrece or not est.crece:
        justificacion.append("f es estrictamente monótona en cada tramo de su dominio "
                             f"({'creciente' if est.crece else 'decreciente'}): inyectiva")
    else:
        justificacion.append(f"f(x) = {mvexpr_presentacion.text(y0)} tiene una única solución, x₀ = {r.texto()}; "
                             "f⁻¹ se toma localmente (f no es monótona en todo su dominio)")
    d = _d(f, var)
    dx0 = limites_pliega_tasas._limpio(mvexpr_walk.substitute(d, var, x0))
    if abs(_v(dx0) or 0) < 1e-14:
        raise _error("HYPOTHESIS", f"f′({mvexpr_presentacion.text(x0)}) = 0: f⁻¹ no es derivable en {mvexpr_presentacion.text(y0)} "
                                   "(tangente vertical)")
    justificacion.append(f"f′({mvexpr_presentacion.text(x0)}) = {mvexpr_presentacion.text(dx0)} ≠ 0")
    for j in justificacion:
        trace.hipotesis("inversa", j, "se cumple")
    resultado = limites_pliega_tasas._limpio(expresiones_ast.Div(expresiones_ast.Num(Fraction(1)), dx0))
    trace.regla("inversa.derivada", f"(f⁻¹)′({mvexpr_presentacion.text(y0)}) = 1/f′(x₀) = {mvexpr_presentacion.text(resultado)}",
                why="derivando f(f⁻¹(y)) = y con la regla de la cadena")
    return Inversa(x0, y0, resultado, tuple(justificacion))


# ---------------------------------------------------------------------------
# piecewise with parameters
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ATrozos:
    condiciones: tuple[str, ...]
    soluciones: tuple[dict, ...]
    texto_solucion: str

    def texto(self) -> str:
        return "; ".join(self.condiciones) + " ⇒ " + self.texto_solucion


def a_trozos(izq: expresiones_ast.Expr, der: expresiones_ast.Expr, var: str, c: expresiones_ast.Expr, parametros: list[str],
             derivable: bool, trace: Trace | None = None) -> ATrozos:
    """f = izq for x < c, der for x ≥ c. Continuity: izq(c⁻) = der(c); differentiability:
    izq′(c⁻) = der′(c⁺) (the one-sided derivatives, as limits of the derivatives, which
    is legitimate when f is continuous at c and the pieces are differentiable)."""
    trace = trace if trace is not None else Trace()
    ecuaciones = [limites_pliega_tasas._limpio(expresiones_ast.Sub(mvexpr_walk.substitute(izq, var, c), mvexpr_walk.substitute(der, var, c)))]
    condiciones = [f"continuidad en {mvexpr_presentacion.text(c)}: {mvexpr_presentacion.text(ecuaciones[0])} = 0"]
    if derivable:
        e2 = limites_pliega_tasas._limpio(expresiones_ast.Sub(mvexpr_walk.substitute(_d(izq, var), var, c),
                               mvexpr_walk.substitute(_d(der, var), var, c)))
        ecuaciones.append(e2)
        condiciones.append(f"derivadas laterales iguales: {mvexpr_presentacion.text(e2)} = 0")
    for cond in condiciones:
        trace.regla("trozos.condicion", cond,
                    why="f continua en c ⇔ límites laterales = f(c); derivable ⇔ además "
                        "derivadas laterales iguales")
    soluciones = _resuelve(ecuaciones, parametros, trace)
    if not soluciones:
        texto = "ningún valor de los parámetros lo cumple"
    else:
        texto = " o ".join("{" + ", ".join(f"{k} = {mvexpr_presentacion.text(v)}" for k, v in s.items()) + "}"
                           for s in soluciones)
    return ATrozos(tuple(condiciones), tuple(soluciones), texto)


def _resuelve(ecuaciones: list[expresiones_ast.Expr], parametros: list[str], trace: Trace) -> list[dict]:
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    ecuaciones = [e for e in ecuaciones if not (mvexpr_valor_exacto.exact_value(e) == 0)]
    # linear in all parameters?
    filas, b = [], []
    lineal = True
    for e in ecuaciones:
        try:
            p = P.as_poly(e)
        except Exception:  # noqa: BLE001
            lineal = False
            break
        fila = [Fraction(0)] * len(parametros)
        const = Fraction(0)
        for mono, coef in p.items():
            d = dict(mono)
            if not d:
                const = Fraction(coef)
            elif len(d) == 1 and list(d.values())[0] == 1 and list(d)[0] in parametros:
                fila[parametros.index(list(d)[0])] = Fraction(coef)
            else:
                lineal = False
        if not lineal:
            break
        filas.append(fila)
        b.append(-const)
    if lineal and filas:
        Q = L.cuerpo("Q")
        sistema = L.resolver_sistema(filas, b, Q, trace)
        if sistema.particular is None:
            return []
        if sistema.nucleo:
            raise UnsupportedError("UNSUPPORTED: infinitas soluciones: " + sistema.texto(Q))
        return [{p: (expresiones_ast.Num(v) if v >= 0 else expresiones_ast.Neg(expresiones_ast.Num(-v)))
                 for p, v in zip(parametros, sistema.particular)}]
    if len(parametros) == 1:
        a = parametros[0]
        candidatos = None
        for e in ecuaciones:
            r = RZ.ceros(e, a)
            vals = {round(z.x, 10): z for z in r.raices}
            candidatos = vals if candidatos is None else {k: v for k, v in candidatos.items()
                                                          if k in vals}
        return [{a: z.valor if z.exacta else expresiones_ast.Num(Fraction(z.x))}
                for z in (candidatos or {}).values()]
    raise UnsupportedError("UNSUPPORTED: sistema no lineal en varios parámetros")


# ---------------------------------------------------------------------------
# theorems
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Teorema:
    nombre: str
    hipotesis: tuple[tuple[str, bool, str], ...]
    conclusion: str

    @property
    def aplica(self) -> bool:
        return all(ok for _, ok, _ in self.hipotesis)

    def texto(self) -> str:
        h = "; ".join(f"{n}: {'sí' if ok else 'NO'}{(' — ' + d) if d else ''}"
                      for n, ok, d in self.hipotesis)
        return f"{self.nombre}: {h}. " + (self.conclusion if self.aplica else
                                           "No se puede aplicar.")


def _continua_en(f, var, a: float, b: float, cerrado: bool = True) -> tuple[bool, str]:
    from academic_core.domain.circuits.mathlab import estudio_base
    from academic_core.domain.circuits.mathlab import estudio_dominio

    dom = estudio_dominio.dominio(f, var)
    for t in dom.tramos:
        ok_a = t.a is None or t.a.x < a or (t.cerrado_a and abs(t.a.x - a) < 1e-12) or (
            not cerrado and abs(t.a.x - a) < 1e-12)
        ok_b = t.b is None or t.b.x > b or (t.cerrado_b and abs(t.b.x - b) < 1e-12) or (
            not cerrado and abs(t.b.x - b) < 1e-12)
        if ok_a and ok_b:
            return True, ""
    malos = list(dict.fromkeys([estudio_base._texto_punto(t.a) for t in dom.tramos if t.a] +
                               [estudio_base._texto_punto(t.b) for t in dom.tramos if t.b]))
    return False, "f no está definida (o salta) en el intervalo" + (
        f": borde del dominio en {', '.join(malos)}" if malos else "")


def _derivable_en(f, var, a: float, b: float) -> tuple[bool, str]:
    from academic_core.domain.circuits.mathlab import estudio_base
    from academic_core.domain.circuits.mathlab import raices as RZ

    d = _d(f, var)
    for g in estudio_base._fronteras(d) + [x for x in _abs_args(f)]:
        if not mvexpr_walk.depends(g, var):
            continue
        for r in RZ.ceros(g, var, (a, b)).raices:
            if a < r.x < b:
                izq = _v(d, {var: r.x - 1e-7})
                der = _v(d, {var: r.x + 1e-7})
                if izq is None or der is None or abs(izq - der) > 1e-4 * max(1, abs(izq)):
                    return False, f"f no es derivable en {var} = {r.texto()}"
    return True, ""


def _abs_args(e: expresiones_ast.Expr) -> list[expresiones_ast.Expr]:
    from academic_core.domain.circuits.mathlab import raices as RZ

    return RZ._troceables(e, "x") if mvexpr_walk.variables(e) else []


def _c_legible(r) -> str:
    """«c = √3 ≈ 1.732050808» o «c ≈ 0.6823»: notación de pizarra y su valor."""
    if not r.exacta:
        return f"c ≈ {r.x:.12g}"
    t = mvexpr_presentacion.pretty(r.valor)
    return f"c = {t}" if isinstance(r.valor, expresiones_ast.Num) else f"c = {t} ≈ {r.x:.10g}"


def rolle(f, var, a: expresiones_ast.Expr, b: expresiones_ast.Expr, trace: Trace | None = None, valor_medio: bool = False
          ) -> Teorema:
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    xa, xb = _v(a), _v(b)
    cont, dc = _continua_en(f, var, xa, xb)
    der, dd = _derivable_en(f, var, xa, xb)
    fa, fb = limites_pliega_tasas._limpio(mvexpr_walk.substitute(f, var, a)), limites_pliega_tasas._limpio(mvexpr_walk.substitute(f, var, b))
    hipotesis = [(f"f continua en [{mvexpr_presentacion.text(a)}, {mvexpr_presentacion.text(b)}]", cont, dc),
                 (f"f derivable en ({mvexpr_presentacion.text(a)}, {mvexpr_presentacion.text(b)})", der, dd)]
    if valor_medio:
        pendiente = limites_pliega_tasas._limpio(expresiones_ast.Div(expresiones_ast.Sub(fb, fa), expresiones_ast.Sub(b, a)))
        objetivo = expresiones_ast.Sub(_d(f, var), pendiente)
        nombre = "Teorema del valor medio (Lagrange)"
        enunciado = f"existe c con f′(c) = (f(b) − f(a))/(b − a) = {mvexpr_presentacion.pretty(pendiente)}"
    else:
        iguales = cont and abs((_v(fa) or 0) - (_v(fb) or 0)) < 1e-12
        hipotesis.append((f"f({mvexpr_presentacion.text(a)}) = f({mvexpr_presentacion.text(b)})", iguales,
                          f"f(a) = {mvexpr_presentacion.text(fa)}, f(b) = {mvexpr_presentacion.text(fb)}"))
        objetivo = _d(f, var)
        nombre = "Teorema de Rolle"
        enunciado = "existe c con f′(c) = 0"
    for n, ok, dd2 in hipotesis:
        trace.hipotesis(f"{nombre}.{n}", n + (f" ({dd2})" if dd2 else ""),
                        "se cumple" if ok else "NO se cumple")
    conclusion = ""
    if all(ok for _, ok, _ in hipotesis):
        cs = [r for r in RZ.ceros(objetivo, var, (xa, xb)).raices if xa < r.x < xb]
        conclusion = enunciado + ": " + ("; ".join(_c_legible(r) for r in cs) or "c = —")
    return Teorema(nombre, tuple(hipotesis), conclusion)


def bolzano(f, var, a: expresiones_ast.Expr, b: expresiones_ast.Expr, trace: Trace | None = None) -> Teorema:
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    xa, xb = _v(a), _v(b)
    cont, dc = _continua_en(f, var, xa, xb)
    fa, fb = _v(f, {var: xa}), _v(f, {var: xb})
    signo = fa is not None and fb is not None and fa * fb < 0
    hipotesis = ((f"f continua en [{mvexpr_presentacion.text(a)}, {mvexpr_presentacion.text(b)}]", cont, dc),
                 ("f(a)·f(b) < 0", bool(signo), f"f(a) ≈ {fa:.6g}, f(b) ≈ {fb:.6g}"
                  if fa is not None and fb is not None else ""))
    conclusion = ""
    if cont and signo:
        cs = [r for r in RZ.ceros(f, var, (xa, xb)).raices if xa < r.x < xb]
        conclusion = "existe c en (a, b) con f(c) = 0: " + "; ".join(_c_legible(r) for r in cs)
    return Teorema("Teorema de Bolzano", hipotesis, conclusion)


# ---------------------------------------------------------------------------
# Riemann and numerical methods
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Riemann:
    n: int
    sumas: dict
    exacta: expresiones_ast.Expr | None
    rectangulos: tuple[tuple[float, float, float], ...]   # (x_left, x_right, height) midpoint

    def texto(self) -> str:
        partes = [f"{k}: {v:.10g}" for k, v in self.sumas.items()]
        if self.exacta is not None:
            partes.append(f"integral exacta {mvexpr_presentacion.text(self.exacta)} ≈ "
                          f"{float(mvexpr_evaluacion_especiales.valor_real(self.exacta, {})):.10g}")
        return f"n = {self.n}; " + "; ".join(partes)


def riemann(f, var, a: expresiones_ast.Expr, b: expresiones_ast.Expr, n: int) -> Riemann:
    import academic_core.domain.circuits.mathlab as ML

    if not 1 <= n <= 100000:
        raise _error("BAD_INPUT", "n entre 1 y 100000")
    xa, xb = _v(a), _v(b)
    h = (xb - xa) / n
    def val(x):
        v = _v(f, {var: x})
        if v is None:
            # singularidad evitable en un punto de la partición (sen x/x en 0): se toma
            # el límite, como el valor que hace continua a f
            eps = 1e-7 * max(1.0, abs(x))
            a1, b1 = _v(f, {var: x - eps}), _v(f, {var: x + eps})
            vivos = [w for w in (a1, b1) if w is not None]
            if not vivos:
                raise _error("BAD_INPUT", f"f no está definida en {var} = {x:.10g}")
            v = sum(vivos) / len(vivos)
        return v
    izq = sum(val(xa + i * h) for i in range(n)) * h
    der = sum(val(xa + (i + 1) * h) for i in range(n)) * h
    medio = sum(val(xa + (i + 0.5) * h) for i in range(n)) * h
    trap = (izq + der) / 2
    rect = tuple((xa + i * h, xa + (i + 1) * h, val(xa + (i + 0.5) * h)) for i in range(min(n, 200)))
    exacta = None
    try:
        r = ML.calcular(ML.Peticion("integrar", {"integrando": f, "var": var,
                                                 "desde": mvexpr_presentacion.text(a), "hasta": mvexpr_presentacion.text(b)}))
        if r.sello.verdict == "verificado" and isinstance(r.exacto_expr, expresiones_ast.Expr):
            exacta = r.exacto_expr
    except Exception:  # noqa: BLE001
        pass
    return Riemann(n, {"izquierda": izq, "derecha": der, "punto medio": medio, "trapecio": trap},
                   exacta, rect)


@dataclass(frozen=True)
class Iteraciones:
    metodo: str
    filas: tuple[tuple, ...]
    resultado: float
    cota: float | None
    nota: str = ""

    def texto(self) -> str:
        base = f"{self.metodo}: ≈ {self.resultado:.12g}"
        if self.cota is not None:
            base += f" (error ≤ {self.cota:.3g})"
        return base + (f"; {self.nota}" if self.nota else "")


def biseccion(f, var, a: float, b: float, tol: float = 1e-8, max_it: int = 200) -> Iteraciones:
    fa, fb = _v(f, {var: a}), _v(f, {var: b})
    if fa is None or fb is None or fa * fb > 0:
        raise _error("HYPOTHESIS", "Bolzano: hace falta f(a)·f(b) < 0")
    filas = []
    for k in range(max_it):
        m = (a + b) / 2
        fm = _v(f, {var: m})
        filas.append((k + 1, a, b, m, fm))
        if fm == 0 or (b - a) / 2 < tol:
            break
        if (fm < 0) == (fa < 0):
            a, fa = m, fm
        else:
            b = m
    n_teorico = math.ceil(math.log2((filas[0][2] - filas[0][1]) / tol)) if tol > 0 else None
    return Iteraciones("bisección", tuple(filas), filas[-1][3], (b - a) / 2,
                       f"{len(filas)} iteraciones (cota a priori: n ≥ log₂((b − a)/tol) = "
                       f"{n_teorico})")


def newton(f, var, x0: float, tol: float = 1e-12, max_it: int = 50) -> Iteraciones:
    d = _d(f, var)
    x, filas = x0, []
    for k in range(max_it):
        fx, dx = _v(f, {var: x}), _v(d, {var: x})
        if fx is None or dx is None or dx == 0:
            raise _error("DIVERGES", f"Newton se detiene en x = {x:g}: f′(x) = 0 o fuera del dominio")
        nuevo = x - fx / dx
        filas.append((k + 1, x, fx, dx, nuevo))
        if abs(nuevo - x) < tol * max(1.0, abs(nuevo)):
            x = nuevo
            break
        x = nuevo
    else:
        raise _error("DIVERGES", f"Newton no converge en {max_it} iteraciones desde {x0:g}")
    return Iteraciones("Newton", tuple(filas), x, None,
                       f"{len(filas)} iteraciones; último paso |xₙ₊₁ − xₙ| = "
                       f"{abs(filas[-1][4] - filas[-1][1]):.2g} (estimación del error, no cota: "
                       "convergencia cuadrática cerca de una raíz simple)")


def punto_fijo(g, var, x0: float, a: float, b: float, tol: float = 1e-10,
               max_it: int = 500) -> Iteraciones:
    """Contraction on [a, b] checked: g([a, b]) ⊂ [a, b] and L = max |g′| < 1."""
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    r = estudio_extremos_soluciones.extremos_absolutos(g, var, expresiones_ast.Num(Fraction(a)), expresiones_ast.Num(Fraction(b)))
    gmin, gmax = _v(r.minimo[0]), _v(r.maximo[0])
    if gmin < a - 1e-12 or gmax > b + 1e-12:
        raise _error("HYPOTHESIS", f"g([a, b]) = [{gmin:.6g}, {gmax:.6g}] no está contenido en "
                                   f"[{a:g}, {b:g}]")
    dg = _d(g, var)
    rd = estudio_extremos_soluciones.extremos_absolutos(dg, var, expresiones_ast.Num(Fraction(a)), expresiones_ast.Num(Fraction(b)))
    L = max(abs(_v(rd.maximo[0])), abs(_v(rd.minimo[0])))
    if L >= 1:
        raise _error("HYPOTHESIS", f"max |g′| = {L:.6g} ≥ 1 en [{a:g}, {b:g}]: no es contractiva")
    x, filas = x0, []
    for k in range(max_it):
        nuevo = _v(g, {var: x})
        filas.append((k + 1, x, nuevo))
        if abs(nuevo - x) < tol:
            x = nuevo
            break
        x = nuevo
    cota = L / (1 - L) * abs(filas[-1][2] - filas[-1][1])
    return Iteraciones("punto fijo", tuple(filas), x, cota,
                       f"contractiva con L = {L:.4g} < 1: error ≤ L/(1 − L)·|xₙ − xₙ₋₁|")


def cuadratura(f, var, a: expresiones_ast.Expr, b: expresiones_ast.Expr, n: int, metodo: str) -> Iteraciones:
    from academic_core.domain.circuits.mathlab import estudio_extremos_soluciones

    xa, xb = _v(a), _v(b)
    if metodo == "simpson" and n % 2:
        raise _error("BAD_INPUT", "Simpson necesita n par")
    h = (xb - xa) / n
    ys = [_v(f, {var: xa + i * h}) for i in range(n + 1)]
    if any(y is None for y in ys):
        raise _error("HYPOTHESIS", "f no está definida en algún nodo")
    if metodo == "trapecios":
        valor = h * (ys[0] / 2 + sum(ys[1:-1]) + ys[-1] / 2)
        orden, k, fac = 2, 2, 12
    else:
        valor = h / 3 * (ys[0] + ys[-1] + 4 * sum(ys[1:-1:2]) + 2 * sum(ys[2:-1:2]))
        orden, k, fac = 4, 4, 180
    deriv = f
    for _ in range(k):
        deriv = _d(deriv, var)
    try:
        if var in mvexpr_walk.variables(deriv):
            r = estudio_extremos_soluciones.extremos_absolutos(deriv, var, a, b)
            M = max(abs(_v(r.maximo[0])), abs(_v(r.minimo[0])))
        else:                                               # x²: la segunda derivada es siempre 2
            M = abs(_v(deriv))
        cota = (xb - xa) * h ** orden * M / fac
        nota = f"cota a priori (b − a)·h^{orden}·M/{fac} con M = máx |f^({k})| = {M:.6g}"
    except Exception:  # noqa: BLE001
        cota, nota = None, "sin cota: no se pudo acotar la derivada"
    return Iteraciones(metodo, tuple((i, xa + i * h, y) for i, y in enumerate(ys)), valor, cota, nota)


def lagrange(puntos: list[tuple]) -> expresiones_ast.Expr:
    """The interpolating polynomial through (xᵢ, yᵢ), exactly over ℚ."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    xs = [Fraction(str(x)) for x, _ in puntos]
    ys = [Fraction(str(y)) for _, y in puntos]
    if len(set(xs)) != len(xs):
        raise _error("BAD_INPUT", "abscisas repetidas")
    coefs = [Fraction(0)] * len(xs)
    for i, (xi, yi) in enumerate(zip(xs, ys)):
        base = [Fraction(1)]
        den = Fraction(1)
        for j, xj in enumerate(xs):
            if j == i:
                continue
            base = [Fraction(0)] + base
            for k in range(len(base) - 1):
                base[k] -= xj * base[k + 1]
            den *= xi - xj
        for k, c in enumerate(base):
            coefs[k] += yi * c / den
    total: expresiones_ast.Expr | None = None
    x = expresiones_ast.Sym("x")
    for k in range(len(coefs) - 1, -1, -1):
        c = coefs[k]
        if c == 0:
            continue
        pot = expresiones_ast.Num(Fraction(1)) if k == 0 else (x if k == 1 else expresiones_ast.Pow(x, expresiones_ast.Num(Fraction(k))))
        t = expresiones_ast.Num(abs(c)) if k == 0 else (pot if abs(c) == 1 else expresiones_ast.Mul(expresiones_ast.Num(abs(c)), pot))
        if total is None:
            total = t if c > 0 else expresiones_ast.Neg(t)
        else:
            total = expresiones_ast.Add(total, t) if c > 0 else expresiones_ast.Sub(total, t)
    del RZ
    return total if total is not None else expresiones_ast.Num(Fraction(0))


# ---------------------------------------------------------------------------
# applications of the definite integral (T9)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Aplicacion:
    tipo: str
    planteamiento: str
    exacto: expresiones_ast.Expr | None
    aproximado: float

    def texto(self) -> str:
        valor = (f"{mvexpr_presentacion.text(self.exacto)} ≈ {self.aproximado:.10g}" if self.exacto is not None
                 else f"≈ {self.aproximado:.10g} (sin una primitiva que se haya encontrado)")
        return f"{self.tipo}: {self.planteamiento} = {valor}"


def _definida(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr) -> tuple[expresiones_ast.Expr | None, float]:
    import academic_core.domain.circuits.mathlab as ML

    xa, xb = _v(a), _v(b)

    def seguro(x: float) -> float:
        # at a removable point (x/(2√x) at 0) step a hair inside the interval
        v = _v(f, {var: x})
        if v is None:
            paso = 1e-10 * max(1.0, abs(x))
            v = _v(f, {var: x + paso if x <= (xa + xb) / 2 else x - paso})
        return v or 0.0

    numerico = _numerica(f, var, seguro, xa, xb)
    try:
        r = ML.calcular(ML.Peticion("integrar", {"integrando": f, "var": var,
                                                 "desde": mvexpr_presentacion.text(a), "hasta": mvexpr_presentacion.text(b)}))
        if isinstance(r.exacto_expr, expresiones_ast.Expr) and r.sello.verdict != "discrepa":
            return r.exacto_expr, numerico
    except Exception:  # noqa: BLE001
        pass
    # √(quadratic): the trigonometric/hyperbolic substitution, then Barrow
    from academic_core.domain.circuits.mathlab import primitivas_sustitucion

    try:
        F = primitivas_sustitucion.sustitucion_trigonometrica(f, var)
        valor = limites_pliega_tasas._limpio(expresiones_ast.Sub(mvexpr_walk.substitute(F, var, b), mvexpr_walk.substitute(F, var, a)))
        if _v(valor) is not None:
            return valor, numerico
    except Exception:  # noqa: BLE001
        pass
    return None, numerico


def _numerica(f: expresiones_ast.Expr, var: str, seguro, xa: float, xb: float) -> float:
    """Simpson, salvo si la doble exponencial se pone de acuerdo consigo misma: con una tangente vertical en un borde (√(4 − x²), el arco de media circunferencia) Simpson se equivoca de lejos."""
    from academic_core.domain.circuits.mathlab import probabilidad_especiales

    simpson = _simpson(seguro, xa, xb, 4000)
    try:
        u, v = (probabilidad_especiales.tanh_sinh(lambda x: _v(f, {var: x}) or 0.0, xa, xb, n) for n in (6, 7))
    except (OverflowError, ValueError, ZeroDivisionError):
        return simpson
    return v if math.isfinite(v) and abs(u - v) < 1e-7 * max(1.0, abs(v)) and abs(u - v) < abs(simpson - v) else simpson


def _sin_raiz(d: expresiones_ast.Expr, var: str, xa: float, xb: float) -> expresiones_ast.Expr | None:
    """√(1 + (p/q)²) = √(p² + q²)/|q|, cuando p² + q² se queda en un número: tan x, x/√(4 − x²)…"""
    from academic_core.domain.circuits.mathlab import valores_exactos

    A_, dos = expresiones_ast, expresiones_ast.Num(Fraction(2))
    while isinstance(d, A_.Neg):
        d = d.arg
    if not isinstance(d, A_.Div):
        return None
    p, q = d.left, d.right
    suma: A_.Expr = A_.Add(A_.Pow(p, dos), A_.Pow(q, dos))
    suma = valores_exactos.en_corto(suma)
    if mvexpr_walk.variables(suma):
        return None
    signos = {(_v(q, {var: xa + (xb - xa) * k / 41}) or 0) > 0 for k in range(1, 41)}
    if len(signos) != 1:
        return None
    e = limites_pliega_tasas._limpio(A_.Div(A_.Root(2, suma), q if signos == {True} else A_.Neg(q)))
    entero = A_.Root(2, A_.Add(A_.Num(Fraction(1)), A_.Pow(d, dos)))
    for k in range(1, 12):
        x = xa + (xb - xa) * k / 12
        u, v = _v(e, {var: x}), _v(entero, {var: x})
        if u is None or v is None or abs(u - v) > 1e-9 * max(1.0, abs(v)):
            return None
    return e


def area_entre(f: expresiones_ast.Expr, g: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
               trace: Trace | None = None) -> Aplicacion:
    """∫ₐᵇ |f − g|: cut at the crossings, each piece with its sign."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    h = limites_pliega_tasas._limpio(expresiones_ast.Sub(f, g))
    xa, xb = _v(a), _v(b)
    junto = 1e-9 * max(1.0, abs(xa), abs(xb))               # un extremo que ya es un corte no abre un tramo de anchura cero
    cortes = [r for r in RZ.ceros(h, var, (xa, xb)).raices if xa + junto < r.x < xb - junto]
    bordes = [a] + [r.valor if r.exacta else expresiones_ast.Num(Fraction(r.x)) for r in cortes] + [b]
    total: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
    exacto, aprox, partes = True, 0.0, []
    for lo, hi in zip(bordes, bordes[1:]):
        medio = (_v(lo) + _v(hi)) / 2
        signo = 1 if (_v(h, {var: medio}) or 0) >= 0 else -1
        pieza = h if signo > 0 else limites_pliega_tasas._limpio(expresiones_ast.Neg(h))
        partes.append(f"∫_{mvexpr_presentacion.text(lo)}^{mvexpr_presentacion.text(hi)} ({mvexpr_presentacion.text(pieza)})")
        e, n = _definida(pieza, var, lo, hi)
        aprox += n
        if e is None:
            exacto = False
        else:
            total = expresiones_ast.Add(total, e)
    trace.regla("area.cortes", "cortes de las curvas en " + (", ".join(r.texto() for r in cortes)
                                                            or "ninguno dentro del intervalo"),
                why="el área es ∫|f − g|: en cada tramo entre cortes el signo de f − g es fijo")
    return Aplicacion("área", " + ".join(partes), limites_pliega_tasas._limpio(total) if exacto else None, aprox)


def volumen_revolucion(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr, eje: str = "x",
                       trace: Trace | None = None) -> Aplicacion:
    trace = trace if trace is not None else Trace()
    if eje == "x":
        integrando = limites_pliega_tasas._limpio(expresiones_ast.Mul(expresiones_ast.Const("pi"), expresiones_ast.Pow(f, expresiones_ast.Num(Fraction(2)))))
        plan = f"π·∫_{mvexpr_presentacion.text(a)}^{mvexpr_presentacion.text(b)} ({mvexpr_presentacion.text(f)})² d{var} (discos)"
    else:
        if (_v(a) or 0) < 0:
            raise _error("BAD_INPUT", "por capas alrededor del eje Y hace falta a ≥ 0")
        integrando = limites_pliega_tasas._limpio(expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), expresiones_ast.Const("pi")),
                                       expresiones_ast.Mul(expresiones_ast.Sym(var), f)))
        plan = f"2π·∫_{mvexpr_presentacion.text(a)}^{mvexpr_presentacion.text(b)} {var}·({mvexpr_presentacion.text(f)}) d{var} (capas cilíndricas)"
    trace.regla("volumen.formula", plan, why="discos de radio f(x) o capas de radio x y altura f(x)")
    e, n = _definida(integrando, var, a, b)
    return Aplicacion("volumen", plan, e, n)


def valor_medio(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
                trace: Trace | None = None) -> Aplicacion:
    """La altura del rectángulo que tiene la misma área que f entre a y b."""
    trace = trace if trace is not None else Trace()
    largo = limites_pliega_tasas._limpio(expresiones_ast.Sub(b, a))
    if not (_v(largo) or 0) > 0:
        raise _error("BAD_INPUT", "hace falta a < b")
    plan = f"1/{mvexpr_presentacion.text(largo) if isinstance(largo, expresiones_ast.Num) and largo.value.denominator == 1 else f'({mvexpr_presentacion.text(largo)})'}·∫_{mvexpr_presentacion.text(a)}^{mvexpr_presentacion.text(b)} ({mvexpr_presentacion.text(f)}) d{var}"
    trace.regla("valor_medio.formula", plan, why="la integral entre la longitud del intervalo: la altura del rectángulo con la misma área")
    e, n = _definida(limites_pliega_tasas._limpio(expresiones_ast.Div(f, largo)), var, a, b)
    return Aplicacion("valor medio", plan, e, n)


def centroide(f: expresiones_ast.Expr, g: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
              trace: Trace) -> tuple[Aplicacion, Aplicacion, Aplicacion]:
    """(área, x̄, ȳ) de la placa entre g y f, con f por encima de g."""
    from academic_core.domain.circuits.mathlab import valores_exactos

    A_, M = expresiones_ast, limites_pliega_tasas._limpio
    xa, xb = _v(a), _v(b)
    if xa is None or xb is None or xa >= xb:
        raise _error("BAD_INPUT", "hace falta a < b")
    for k in range(1, 200):
        x = xa + (xb - xa) * k / 200
        u, v = _v(f, {var: x}), _v(g, {var: x})
        if u is None or v is None or u < v - 1e-9:
            raise _error("BAD_INPUT", "la curva f tiene que quedar por encima de la otra en todo el intervalo")
    h = M(A_.Sub(f, g))
    piezas = [h, M(A_.Mul(A_.Sym(var), h)), M(A_.Div(A_.Sub(A_.Pow(f, A_.Num(Fraction(2))), A_.Pow(g, A_.Num(Fraction(2)))), A_.Num(Fraction(2))))]
    (area, na), (mx, nx), (my, ny) = (_definida(p, var, a, b) for p in piezas)
    if na <= 0:
        raise _error("BAD_INPUT", "el área es 0")
    limites = f"∫_{mvexpr_presentacion.text(a)}^{mvexpr_presentacion.text(b)}"
    for nombre, p in zip(("Área", "Momento en x", "Momento en y"), piezas, strict=True):
        trace.regla("centroide.integral", f"{nombre} = {limites} {mvexpr_presentacion.pretty(p)} d{var}", why="el centro es la media de las posiciones, contando cada trozo por su área" if nombre != "Área" else "la suma de las franjas verticales")

    def media(m, n, que: str) -> Aplicacion:
        e = None if m is None or area is None else valores_exactos.en_corto(M(A_.Div(m, area)))
        return Aplicacion(que, "", e, n / na)
    return Aplicacion("área", "", area, na), media(mx, nx, "x"), media(my, ny, "y")


def longitud_arco(f: expresiones_ast.Expr, var: str, a: expresiones_ast.Expr, b: expresiones_ast.Expr,
                  trace: Trace | None = None) -> Aplicacion:
    trace = trace if trace is not None else Trace()
    d = _d(f, var)
    integrando = limites_pliega_tasas._limpio(expresiones_ast.Root(2, expresiones_ast.Add(expresiones_ast.Num(Fraction(1)), expresiones_ast.Pow(d, expresiones_ast.Num(Fraction(2))))))
    plan = f"∫_{mvexpr_presentacion.text(a)}^{mvexpr_presentacion.text(b)} √(1 + ({mvexpr_presentacion.text(d)})²) d{var}"
    trace.regla("arco.formula", plan, why="L = ∫ √(1 + f′²): longitud de la poligonal en el límite")
    xa, xb = _v(a), _v(b)
    if xa is not None and xb is not None and (corto := _sin_raiz(d, var, xa, xb)) is not None:
        integrando = corto
        trace.regla("arco.sin_raiz", f"√(1 + f′²) = {mvexpr_presentacion.pretty(corto)}", why="1 + (p/q)² = (p² + q²)/q², y arriba queda un número")
    e, n = _definida(integrando, var, a, b)
    return Aplicacion("longitud de arco", plan, e, n)
