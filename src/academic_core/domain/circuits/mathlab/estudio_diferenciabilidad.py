# SPDX-License-Identifier: MIT
"""Continuidad, derivabilidad y diferenciabilidad en ℝ y ℝⁿ, con pasos.

Tres piezas:

* :func:`derivada_parcial` y :func:`derivadas_orden`: derivadas parciales de
  cualquier orden en n variables (∂³f/∂x∂y∂z, todas las de orden k…), cada
  paso comprobado con el cociente incremental y el orden de derivación
  contrastado por Schwarz.
* :func:`estudio_punto`: el estudio clásico de examen en un punto ``a`` de una
  función que puede estar definida aparte en ``a`` («f = expr si x ≠ a,
  f(a) = valor»): continuidad, parciales **por definición**, derivadas
  direccionales, diferenciabilidad por el resto
  ``[f(a+h) − f(a) − ∇f(a)·h]/‖h‖ → 0`` y clase C¹.
* :func:`estudio_global_1v`: los puntos de discontinuidad y de no
  derivabilidad de f(x) en ℝ, clasificados (evitable, salto, infinita,
  punto anguloso, tangente vertical).

Regla de honestidad (§5.4): cada conclusión es **probada** (``True`` o
``False``) o **no decidida** (``None``) y se dice cuál. Dos caminos con
distinto límite prueban que no existe; que coincidan solo es un indicio, y la
existencia se prueba con la cota en polares del motor de varias variables
(solo en dos variables). En tres o más variables se refuta por rectas y, si
no se refuta, se dice que no está decidido.

Spec: MATH_LAB §5.4 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Lim, limite_nv, Parcial, derivada_parcial, derivadas_orden, EstudioPunto, estudio_punto, PuntoEspecial, EstudioGlobal, estudio_global_1v.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import precondiciones_barrow as K
from academic_core.domain.circuits.mathlab import derive_mv as D
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

_T = "t_"           # parámetro de las rectas: no choca con nombres de usuario
_TOL = 1e-12


def _error(mensaje: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {mensaje}")


# ---------------------------------------------------------------------------
# utilidades exactas
# ---------------------------------------------------------------------------

def _a_expr(v) -> expresiones_ast.Expr:
    if isinstance(v, expresiones_ast.Expr):
        return v
    if isinstance(v, bool):
        raise _error(f"coordenada no numérica: {v!r}")
    if isinstance(v, int):
        return expresiones_ast.Num(Fraction(v))
    if isinstance(v, Fraction):
        return expresiones_ast.Num(v)
    if isinstance(v, float):
        if not math.isfinite(v):
            raise _error(f"coordenada no finita: {v!r}")
        return expresiones_ast.Num(Fraction(v).limit_denominator(10 ** 12))
    try:
        e = mvexpr_parser.parse(str(v))
    except Exception as exc:  # noqa: BLE001
        raise _error(f"coordenada ilegible «{v}»: {exc}") from exc
    if mvexpr_walk.variables(e):
        raise _error(f"la coordenada «{v}» no es un número")
    return e


def _real(e: expresiones_ast.Expr, env: dict[str, float] | None = None) -> float | None:
    try:
        x = mvexpr_evaluacion_especiales.valor_real(e, env or {})
    except Exception:  # noqa: BLE001 - fuera del dominio
        return None
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _sustituye(e: expresiones_ast.Expr, valores: dict[str, expresiones_ast.Expr]) -> expresiones_ast.Expr:
    for v, val in valores.items():
        e = mvexpr_walk.substitute(e, v, val)
    return e


def _mismo_valor(a: expresiones_ast.Expr, b: expresiones_ast.Expr) -> bool:
    """Igualdad de dos constantes: exacta si se puede, si no a 10⁻¹²."""
    try:
        if V.check_equivalence(a, b)[0]:
            return True
    except Exception:  # noqa: BLE001
        pass
    x, y = _real(a), _real(b)
    return x is not None and y is not None and abs(x - y) <= _TOL * max(1.0, abs(y))


def _texto(e: expresiones_ast.Expr | None) -> str:
    return "—" if e is None else mvexpr_presentacion.pretty(e)


def _limpia(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    """Forma corta de una constante o expresión, solo si vale lo mismo."""
    try:
        from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
        from academic_core.domain.circuits.mathlab import trig_motor_reglas

        c = trig_motor_reglas.simplify(P.to_expr(P.as_poly(trig_motor_reglas.simplify(e))))
    except Exception:  # noqa: BLE001
        return e
    for pt in V.sampled_points(sorted(mvexpr_walk.variables(e))) if mvexpr_walk.variables(e) else [{}]:
        a, b = _real(e, pt), _real(c, pt)
        if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-9 * max(1.0, abs(a))):
            return e
    return c


@dataclass(frozen=True)
class Lim:
    """Resultado de un límite: ``existe`` probado (True/False) o no decidido (None)."""

    existe: bool | None
    valor: expresiones_ast.Expr | None = None   # finito y exacto cuando existe
    texto: str = ""


def _mapea(e: expresiones_ast.Expr, fn) -> expresiones_ast.Expr:
    """Reconstruye el árbol aplicando ``fn`` de abajo arriba."""
    import dataclasses

    if not dataclasses.is_dataclass(e):
        return e
    cambios = {}
    for f_ in dataclasses.fields(e):
        v = getattr(e, f_.name)
        if isinstance(v, expresiones_ast.Expr):
            cambios[f_.name] = _mapea(v, fn)
        elif isinstance(v, tuple) and v and all(isinstance(x, expresiones_ast.Expr) for x in v):
            cambios[f_.name] = tuple(_mapea(x, fn) for x in v)
    nuevo = dataclasses.replace(e, **cambios) if cambios else e
    return fn(nuevo)


def _tiene_abs(e: expresiones_ast.Expr) -> bool:
    return any(n in mvexpr_presentacion.text(e) for n in ("abs(", "sign("))


def _sin_abs(e: expresiones_ast.Expr, var: str, c: float, lado: int) -> expresiones_ast.Expr | None:
    """|u| → ±u y sign(u) → ±1 según el signo de u justo a un lado de c.

    Solo si el signo es el mismo y no nulo en tres distancias (10⁻³, 10⁻⁵,
    10⁻⁷); si no, ``None``: no se sabe quitar el valor absoluto.
    """
    fallo = []

    def fn(n):
        if isinstance(n, expresiones_ast.Call) and n.name in ("abs", "valor_abs", "sign") and n.args:
            u = n.args[-1]
            if var not in mvexpr_walk.variables(u):
                return n
            signos = set()
            for d in (1e-3, 1e-5, 1e-7):
                v = _real(u, {var: c + lado * d})
                signos.add(None if v is None or v == 0 else (v > 0))
            if len(signos) != 1 or None in signos:
                fallo.append(n)
                return n
            pos = signos.pop()
            if n.name == "sign":
                return expresiones_ast.Num(Fraction(1 if pos else -1))
            return u if pos else expresiones_ast.Neg(u)
        return n

    r = _mapea(e, fn)
    return None if fallo else r


def _lim_1v(e: expresiones_ast.Expr, var: str, punto: str = "0", lado: str = "",
            _partido: bool = False) -> Lim:
    from academic_core.domain.circuits.mathlab import limites_motor

    if not _partido and _tiene_abs(e) and mvexpr_walk.variables(e) == {var}:
        c = _real(mvexpr_parser.parse(punto))
        if c is not None:
            lados = {"+": [1], "-": [-1]}.get(lado, [1, -1])
            res = []
            for sgn in lados:
                e2 = _sin_abs(e, var, c, sgn)
                if e2 is None:
                    break
                res.append(_lim_1v(e2, var, punto, "+" if sgn > 0 else "-", _partido=True))
            else:
                if len(res) == 1:
                    return res[0]
                iz, de = res[1], res[0]
                if iz.existe and de.existe and _mismo_valor(iz.valor, de.valor):
                    return Lim(True, de.valor, de.texto)
                if iz.existe is None or de.existe is None:
                    return Lim(None, None, f"no decidido: por la derecha {de.texto}, "
                                           f"por la izquierda {iz.texto}")
                return Lim(False, None, f"no existe: por la derecha {de.texto}, "
                                        f"por la izquierda {iz.texto}")
    try:
        r = limites_motor.limite(e, var, punto, lado)
    except Exception as exc:  # noqa: BLE001 - el motor no decide
        return Lim(None, None, f"no decidido ({str(exc)[:80]})")
    t = r.texto()
    if r.expr is None:
        # «no existe», laterales distintos o ±∞: el límite finito no existe
        return Lim(False, None, t)
    if _real(r.expr) is None:
        return Lim(False, None, t)
    return Lim(True, r.expr, t)


def _direcciones(n: int) -> list[tuple[int, ...]]:
    base = [tuple(1 if j == i else 0 for j in range(n)) for i in range(n)]
    mezcla = [tuple(1 for _ in range(n))]
    for i, j in itertools.combinations(range(n), 2):
        for s in (1, -1, 2):
            v = [0] * n
            v[i], v[j] = 1, s
            mezcla.append(tuple(v))
    vistos, salida = set(), []
    for v in base + mezcla:
        if v not in vistos:
            vistos.add(v)
            salida.append(v)
    return salida


def _por_recta(f: expresiones_ast.Expr, vars: list[str], a: dict[str, expresiones_ast.Expr], v) -> expresiones_ast.Expr:
    t = expresiones_ast.Sym(_T)
    return _sustituye(f, {x: expresiones_ast.Add(a[x], expresiones_ast.Mul(expresiones_ast.Num(Fraction(c)), t)) if c else a[x]
                          for x, c in zip(vars, v)})


def _polar(f: expresiones_ast.Expr, x: str, y: str, a: dict[str, expresiones_ast.Expr], trace: Trace) -> Lim | None:
    """Prueba en polares cuando el ángulo desaparece: entonces el límite es uniforme."""
    from academic_core.domain.circuits.mathlab import multiple_integrando

    r, ph = expresiones_ast.Sym("r_"), expresiones_ast.Sym("phi_")
    g = _sustituye(f, {x: expresiones_ast.Add(a[x], expresiones_ast.Mul(r, expresiones_ast.Call("cos", (ph,)))),
                       y: expresiones_ast.Add(a[y], expresiones_ast.Mul(r, expresiones_ast.Call("sin", (ph,))))})
    try:
        g = multiple_integrando._limpio(g)
    except Exception:  # noqa: BLE001
        return None
    if mvexpr_walk.variables(g) != {"r_"}:
        return None
    rr = _lim_1v(g, "r_", "0", "+")
    trace.regla("dif.polar", f"en polares f = {mvexpr_presentacion.pretty(g)} no depende del ángulo",
                after=rr.texto,
                why="si la expresión en polares solo depende de r, el límite r → 0⁺ "
                    "es el mismo en todas las direcciones: prueba de existencia")
    if rr.existe is None:
        return None
    return Lim(rr.existe, rr.valor, f"{rr.texto} (en polares, independiente del ángulo)")


def limite_nv(f: expresiones_ast.Expr, vars: list[str], a: dict[str, expresiones_ast.Expr],
              trace: Trace | None = None) -> Lim:
    """Límite de f(x) cuando x → a en ℝⁿ.

    n = 1: bilateral con el motor exacto. n = 2: caminos y cota en polares
    (``varias.limites_direccionales``). n ≥ 3: rectas por el punto; dos rectas
    con distinto valor prueban que no existe, si coinciden queda sin decidir.
    """
    trace = trace if trace is not None else Trace()
    if len(vars) == 1:
        (x,) = vars
        r = _lim_1v(f, x, mvexpr_presentacion.text(a[x]))
        trace.regla("dif.limite_1v", f"lim f cuando {x} → {_texto(a[x])}", after=r.texto)
        return r
    if len(vars) == 2:
        from academic_core.domain.circuits.mathlab import limites_direccionales

        x, y = vars
        try:
            d = limites_direccionales.limites_direccionales(f, vars, {x: a[x], y: a[y]}, trace)
        except Exception as exc:  # noqa: BLE001
            return Lim(None, None, f"no decidido ({str(exc)[:80]})")
        if d.existe is False:
            return Lim(False, None, d.texto())
        if d.existe is None:
            polar = _polar(f, x, y, a, trace)
            if polar is not None:
                return polar
        if d.existe is True and d.caminos:
            try:
                val = mvexpr_parser.parse(d.caminos[0][1])
            except Exception:  # noqa: BLE001
                val = None
            if val is not None and _real(val) is not None:
                return Lim(True, val, d.texto())
            return Lim(False, None, d.texto())
        return Lim(None, None, d.texto())
    # n ≥ 3: refutación por rectas
    from academic_core.domain.circuits.mathlab import limites_completo

    valores: list[tuple[str, expresiones_ast.Expr | None, str]] = []
    for v in _direcciones(len(vars)):
        nombre = "x = a + t·(" + ", ".join(str(c) for c in v) + ")"
        sust = {x: (expresiones_ast.Add(a[x], expresiones_ast.Mul(expresiones_ast.Num(Fraction(c)), expresiones_ast.Sym(_T))) if c else a[x])
                for x, c in zip(vars, v)}
        try:
            proc = limites_completo.resolver_limite_camino(f, tuple(vars), {_T: "0"}, nombre, sust,
                                              var_camino=_T)
        except Exception:  # noqa: BLE001
            proc = None
        r = _lim_1v(_por_recta(f, vars, a, v), _T)
        if proc is not None and r.existe:
            for p in proc.pasos[:3]:
                trace.regla(p.regla or "dif.recta", p.titulo, before=p.antes, after=p.despues,
                            why=p.justificacion)
        trace.regla("dif.recta", f"por {nombre}: {r.texto}")
        if r.existe is False:
            return Lim(False, None, f"por {nombre}: {r.texto}")
        if r.existe is None:
            continue
        valores.append((nombre, r.valor, r.texto))
        if not _mismo_valor(valores[0][1], r.valor):
            return Lim(False, None, f"por {valores[0][0]}: {valores[0][2]}; "
                                    f"por {nombre}: {r.texto}")
    if not valores:
        return Lim(None, None, "ninguna recta decidida")
    return Lim(None, valores[0][1],
               f"todas las rectas dan {_texto(valores[0][1])} (indicio, no prueba en ℝ^{len(vars)})")


# ---------------------------------------------------------------------------
# derivadas parciales de cualquier orden
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Parcial:
    orden: tuple[str, ...]          # variables en el orden en que se deriva
    expr: expresiones_ast.Expr
    sello: V.Seal

    def nombre(self) -> str:
        k = len(self.orden)
        if k == 1:
            return f"∂f/∂{self.orden[0]}"
        abajo = "".join(f"∂{v}" for v in reversed(self.orden))
        return f"∂^{k}f/{abajo}"


def derivada_parcial(f: expresiones_ast.Expr, orden: list[str] | tuple[str, ...],
                     trace: Trace | None = None) -> Parcial:
    """Deriva sucesivamente respecto a ``orden[0]``, luego ``orden[1]``…

    Cada derivada se comprueba con :func:`derive_mv.verify_derivative`; el
    sello final es el peor de los pasos. Si cambiar el orden da otra
    expresión, se dice (Schwarz solo lo garantiza con clase C^k).
    """
    trace = trace if trace is not None else Trace()
    orden = tuple(str(v) for v in orden)
    if not orden:
        raise _error("indica al menos una variable de derivación")
    for v in orden:
        if not v.isidentifier():
            raise _error(f"variable no válida «{v}»")
    trace.metodo("dif.parcial", f"derivación sucesiva respecto a {', '.join(orden)}",
                 why="cada derivada parcial trata las demás variables como constantes")
    actual = f
    peor = V.Seal(V.VERIFIED, "cada paso comprobado con el cociente incremental")
    for i, v in enumerate(orden, 1):
        sig = D.differentiate(actual, v)
        try:
            s = D.verify_derivative(actual, sig, v)
        except Exception as exc:  # noqa: BLE001
            s = V.Seal(V.NUMERIC_ONLY, f"sin comprobación del paso {i}: {str(exc)[:60]}")
        if s.verdict == V.DISCREPANT or (s.verdict == V.NUMERIC_ONLY and peor.verdict == V.VERIFIED):
            peor = s
        sig = _limpia(sig)
        trace.regla("dif.parcial.paso", f"paso {i}: ∂/∂{v}", before=mvexpr_presentacion.pretty(actual),
                    after=mvexpr_presentacion.pretty(sig), why=f"comprobado: {s.verdict}")
        actual = sig
    if len(set(orden)) > 1:
        otra = f
        for v in reversed(orden):
            otra = D.differentiate(otra, v)
        try:
            igual = V.check_equivalence(actual, otra)[0] or V.numeric_agreement(actual, otra)[0]
        except Exception:  # noqa: BLE001
            igual = None
        if igual:
            trace.verificacion("dif.schwarz", "el orden inverso da la misma derivada (Schwarz)")
        elif igual is False:
            trace.aviso("dif.schwarz", "el orden inverso da otra expresión: f no es de clase "
                                       f"C^{len(orden)} en todo su dominio")
    return Parcial(orden, actual, peor)


def derivadas_orden(f: expresiones_ast.Expr, vars: list[str], k: int,
                    trace: Trace | None = None) -> list[Parcial]:
    """Todas las derivadas parciales de orden k (multi-índices sin repetir el orden)."""
    trace = trace if trace is not None else Trace()
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise _error("el orden k debe ser un entero ≥ 1")
    if not vars:
        raise _error("faltan las variables")
    total = math.comb(len(vars) + k - 1, k)
    if total > 64:
        raise UnsupportedError(f"UNSUPPORTED: {total} derivadas de orden {k}; el máximo son 64")
    trace.metodo("dif.orden_k", f"las {total} derivadas parciales de orden {k} en "
                                f"{len(vars)} variables",
                 why="con clase C^k el orden de derivación no importa (Schwarz): basta un "
                     "representante por multi-índice")
    return [derivada_parcial(f, comb, trace)
            for comb in itertools.combinations_with_replacement(vars, k)]


# ---------------------------------------------------------------------------
# estudio en un punto
# ---------------------------------------------------------------------------

@dataclass
class EstudioPunto:
    vars: tuple[str, ...]
    punto: dict[str, expresiones_ast.Expr]
    f_a: expresiones_ast.Expr | None
    regular: bool
    limite: Lim
    continua: bool | None
    parciales: dict[str, Lim]                 # por definición
    laterales: dict[str, tuple[Lim, Lim]]     # solo en una variable: f'(a⁻), f'(a⁺)
    direccionales: list[tuple[tuple, Lim]]
    diferenciable: bool | None
    c1: bool | None
    motivos: list[str] = field(default_factory=list)

    def texto(self) -> str:
        def si(b):
            return "sí" if b is True else "no" if b is False else "no decidido"

        n = len(self.vars)
        punto = "(" + ", ".join(_texto(self.punto[v]) for v in self.vars) + ")"
        der = "derivable" if n == 1 else "diferenciable"
        partes = [f"En {punto}: continua: {si(self.continua)}"]
        if n == 1:
            p = self.parciales[self.vars[0]]
            partes.append(f"{der}: {si(self.diferenciable)}"
                          + (f" (f′ = {_texto(p.valor)})" if p.existe else ""))
        else:
            grad = ", ".join(_texto(self.parciales[v].valor) if self.parciales[v].existe
                             else "∄" for v in self.vars)
            partes.append(f"∇f = ({grad})")
            partes.append(f"{der}: {si(self.diferenciable)}")
        partes.append(f"C¹: {si(self.c1)}")
        return "; ".join(partes)


def _dangers(f: expresiones_ast.Expr, vars: list[str]) -> list[expresiones_ast.Expr]:
    salida, vistos = [], set()
    for v in vars:
        for g in K.peligros(f, v):
            t = mvexpr_presentacion.text(g)
            if t not in vistos:
                vistos.add(t)
                salida.append(g)
    return salida


def _lados(f: expresiones_ast.Expr, var: str, c: float) -> tuple[bool, bool]:
    """¿Está f definida justo a la izquierda y justo a la derecha de c?"""
    def ok(sgn):
        return all(_real(f, {var: c + sgn * d}) is not None for d in (1e-3, 1e-5, 1e-7))
    return ok(-1), ok(1)


def _es_regular(f: expresiones_ast.Expr, vars: list[str], a: dict[str, expresiones_ast.Expr]) -> tuple[bool, str]:
    """¿f es C¹ en un entorno de a por ser elemental y estar lejos de sus singularidades?

    Se exige que f y sus parciales estén definidas en a y que ninguna de las
    expresiones peligrosas (denominadores, radicandos, argumentos de ln, sign…)
    de f ni de sus parciales se anule allí. Entonces, por continuidad, tampoco
    se anulan cerca, y las funciones elementales son C¹ en su dominio abierto.
    """
    env = {v: _real(a[v]) for v in vars}
    if any(x is None for x in env.values()):
        return False, "coordenadas no reales"
    if _real(f, env) is None:
        return False, "f no está definida por su fórmula en el punto"
    try:
        exprs = [f] + [D.differentiate(f, v) for v in vars]
    except Exception:  # noqa: BLE001 - sin regla de derivación: estudio por definición
        return False, "no hay regla de derivación para alguna función de f"
    for e in exprs:
        if _real(e, env) is None:
            return False, f"«{mvexpr_presentacion.pretty(e)}» no está definida en el punto"
        for g in _dangers(e, vars):
            val = _real(g, env)
            if val is None or abs(val) <= _TOL:
                return False, f"«{mvexpr_presentacion.pretty(g)}» se anula en el punto"
    return True, ""


def estudio_punto(f: expresiones_ast.Expr, vars: list[str], punto: dict, valor=None,
                  trace: Trace | None = None, direcciones: bool = True) -> EstudioPunto:
    """Continuidad, derivadas parciales, diferenciabilidad y C¹ de f en ``punto``.

    ``valor`` es f(a) cuando la función se define aparte en el punto; si es
    ``None``, f(a) es lo que da la fórmula (y si la fórmula no está definida,
    f no está definida en a).
    """
    trace = trace if trace is not None else Trace()
    vars = [str(v) for v in vars]
    if not vars or len(set(vars)) != len(vars):
        raise _error("variables vacías o repetidas")
    if not isinstance(punto, dict) or any(v not in punto for v in vars):
        raise _error(f"el punto debe dar valor a {', '.join(vars)}")
    extra = mvexpr_walk.variables(f) - set(vars)
    if extra:
        raise _error(f"f depende de {', '.join(sorted(extra))}, que no están en las variables")
    a = {v: _a_expr(punto[v]) for v in vars}
    n = len(vars)
    pt_txt = "(" + ", ".join(_texto(a[v]) for v in vars) + ")"
    motivos: list[str] = []

    # f(a)
    if valor is not None:
        f_a = _a_expr(valor)
        trace.regla("dif.valor", f"f{pt_txt} = {_texto(f_a)} (definida aparte en el punto)")
        regular, por_que = False, "f está definida aparte en el punto"
        if _real(_sustituye(f, a)) is not None:
            r2, _ = _es_regular(f, vars, a)
            if r2 and _mismo_valor(_limpia(_sustituye(f, a)), f_a):
                regular, por_que = True, ""
    else:
        fa = _sustituye(f, a)
        f_a = _limpia(fa) if _real(fa) is not None else None
        regular, por_que = _es_regular(f, vars, a)
        trace.regla("dif.valor", f"f{pt_txt} = {_texto(f_a)}"
                    + ("" if f_a is not None else " (la fórmula no está definida)"))

    # --- punto regular: el teorema de las parciales continuas lo decide todo
    if regular:
        trace.metodo("dif.regular", "punto regular: f es elemental y ningún denominador, "
                                    "radicando o argumento crítico se anula",
                     why="las funciones elementales son C^∞ en su dominio abierto; con "
                         "parciales continuas, f es diferenciable (condición suficiente)")
        trace.hipotesis("dif.regular", "f y sus parciales definidas cerca del punto", "cumplida")
        grad = {}
        for v in vars:
            g = _limpia(_sustituye(D.differentiate(f, v), a))
            grad[v] = Lim(True, g, mvexpr_presentacion.text(g))
            trace.regla("dif.parcial_valor", f"∂f/∂{v}{pt_txt} = {_texto(g)}")
        lat = {}
        if n == 1:
            lat[vars[0]] = (grad[vars[0]], grad[vars[0]])
        motivos.append("punto regular: parciales continuas ⇒ diferenciable")
        return EstudioPunto(tuple(vars), a, f_a, True, Lim(True, f_a, mvexpr_presentacion.text(f_a)), True,
                            grad, lat, [], True, True, motivos)

    trace.metodo("dif.singular", f"punto singular ({por_que}): estudio por definición",
                 why="donde la fórmula falla o la función se define aparte, las reglas de "
                     "derivación no valen y hay que ir a los límites")

    # --- continuidad
    borde = ""
    if n == 1:
        li, ld = _lados(f, vars[0], _real(a[vars[0]]))
        if li != ld:
            borde = "+" if ld else "-"
            trace.aviso("dif.borde", "borde del dominio: f solo está definida "
                                     + ("a la derecha" if ld else "a la izquierda")
                                     + "; continuidad y derivada son laterales")
            motivos.append("borde del dominio: estudio lateral")
        elif not li and not ld:
            raise _error("f no está definida en ningún entorno del punto")
    lim = (_lim_1v(f, vars[0], mvexpr_presentacion.text(a[vars[0]]), borde) if borde
           else limite_nv(f, vars, a, trace))
    if f_a is None:
        continua = False
        motivos.append("f no está definida en el punto")
        if lim.existe:
            motivos.append(f"el límite existe y vale {_texto(lim.valor)}: discontinuidad evitable")
    elif lim.existe is True:
        continua = _mismo_valor(lim.valor, f_a)
        if not continua:
            motivos.append(f"lím = {_texto(lim.valor)} ≠ f(a) = {_texto(f_a)}: "
                           "discontinuidad evitable")
    elif lim.existe is False:
        continua = False
        motivos.append(f"el límite no existe: {lim.texto}")
    else:
        continua = None
        motivos.append(f"límite no decidido: {lim.texto}")
    trace.hipotesis("dif.continuidad", f"lím f = f(a) en {pt_txt}",
                    {True: "cumplida", False: "no cumplida"}.get(continua, "no decidida"))

    # --- parciales por definición: lim (f(a + t·e_i) − f(a)) / t
    t = expresiones_ast.Sym(_T)
    parciales: dict[str, Lim] = {}
    laterales: dict[str, tuple[Lim, Lim]] = {}
    for i, v in enumerate(vars):
        if f_a is None:
            parciales[v] = Lim(False, None, "f(a) no existe")
            continue
        e_i = tuple(1 if j == i else 0 for j in range(n))
        q = expresiones_ast.Div(expresiones_ast.Sub(_por_recta(f, vars, a, e_i), f_a), t)
        r = _lim_1v(q, _T, "0", borde)
        if n == 1 and not borde:
            der = _lim_1v(q, _T, "0", "+")
            izq = _lim_1v(q, _T, "0", "-")
            laterales[v] = (izq, der)
            trace.regla("dif.lateral", f"f′({_texto(a[v])}⁻) = {izq.texto}; "
                                       f"f′({_texto(a[v])}⁺) = {der.texto}",
                        why="cociente incremental por cada lado")
        parciales[v] = r
        trace.regla("dif.parcial_def",
                    f"∂f/∂{v}{pt_txt} = lím_(t→0) [f(a + t·e_{v}) − f(a)]/t = {r.texto}",
                    before=mvexpr_presentacion.pretty(q), why="definición de derivada parcial")

    # --- diferenciabilidad
    diferenciable: bool | None
    direccionales: list[tuple[tuple, Lim]] = []
    if continua is False:
        diferenciable = False
        motivos.append("no es continua ⇒ no es diferenciable")
    elif any(p.existe is False for p in parciales.values()):
        diferenciable = False
        falta = [v for v, p in parciales.items() if p.existe is False]
        motivos.append(f"no existe ∂f/∂{', ∂f/∂'.join(falta)} ⇒ no es diferenciable")
    elif any(p.existe is None for p in parciales.values()):
        diferenciable = None
        motivos.append("alguna derivada parcial no está decidida")
    elif n == 1:
        diferenciable = True if continua else None
        if continua:
            motivos.append(f"f′(a) = {_texto(parciales[vars[0]].valor)} existe")
    else:
        diferenciable = None
        grad = {v: parciales[v].valor for v in vars}
        # 1) derivadas direccionales: si f es diferenciable, D_v f = ∇f · v
        if direcciones:
            for v_dir in _direcciones(n)[n:]:
                q = expresiones_ast.Div(expresiones_ast.Sub(_por_recta(f, vars, a, v_dir), f_a), t)
                r = _lim_1v(q, _T)
                direccionales.append((v_dir, r))
                esperado = _limpia(_suma([expresiones_ast.Mul(expresiones_ast.Num(Fraction(c)), grad[x])
                                          for x, c in zip(vars, v_dir) if c]))
                trace.regla("dif.direccional",
                            f"D_v f con v = {v_dir}: {r.texto}; ∇f·v = {_texto(esperado)}")
                if r.existe is False or (r.existe and not _mismo_valor(r.valor, esperado)):
                    diferenciable = False
                    motivos.append(f"D_v f con v = {v_dir} es {r.texto} y ∇f·v = "
                                   f"{_texto(esperado)}: no es lineal en v ⇒ no diferenciable")
                    break
        # 2) el resto: [f(a+h) − f(a) − ∇f(a)·h] / ‖h‖ → 0
        if diferenciable is None:
            h = {v: expresiones_ast.Sub(expresiones_ast.Sym(v), a[v]) for v in vars}
            lineal = _suma([expresiones_ast.Mul(grad[v], h[v]) for v in vars])
            norma = expresiones_ast.Root(2, _suma([expresiones_ast.Pow(h[v], expresiones_ast.Num(Fraction(2))) for v in vars]))
            resto = expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Sub(f, f_a), lineal), norma)
            trace.metodo("dif.resto", "definición: el resto dividido por ‖h‖ tiende a 0",
                         why="f es diferenciable en a si y solo si "
                             "[f(a+h) − f(a) − ∇f(a)·h]/‖h‖ → 0")
            trace.regla("dif.resto", "R(h)/‖h‖", after=mvexpr_presentacion.pretty(resto))
            r = limite_nv(resto, vars, a, trace)
            if r.existe is True and _mismo_valor(r.valor, expresiones_ast.Num(Fraction(0))):
                diferenciable = True
                motivos.append("el resto entre ‖h‖ tiende a 0 (probado)")
            elif r.existe is True or r.existe is False:
                diferenciable = False
                motivos.append(f"el resto entre ‖h‖ no tiende a 0: {r.texto}")
            else:
                motivos.append(f"resto no decidido: {r.texto}")

    # --- C¹: ¿las parciales (de la fórmula) tienden a las parciales en a?
    c1: bool | None
    if diferenciable is False:
        c1 = False
    elif any(p.existe is not True for p in parciales.values()):
        c1 = None
    else:
        c1 = True
        for v in vars:
            dv = D.differentiate(f, v)
            r = limite_nv(dv, vars, a, Trace())
            trace.regla("dif.c1", f"lím ∂f/∂{v} en {pt_txt}: {r.texto}; "
                                  f"∂f/∂{v}(a) = {_texto(parciales[v].valor)}")
            if r.existe is True and _mismo_valor(r.valor, parciales[v].valor):
                continue
            if r.existe is None:
                c1 = None if c1 is not False else c1
                continue
            c1 = False
            motivos.append(f"∂f/∂{v} no es continua en el punto ({r.texto})")
        if c1 is True and diferenciable is None:
            diferenciable = True
            motivos.append("parciales continuas en el punto ⇒ diferenciable (condición suficiente)")
    return EstudioPunto(tuple(vars), a, f_a, False, lim, continua, parciales, laterales,
                        direccionales, diferenciable, c1, motivos)


def _suma(terminos: list[expresiones_ast.Expr]) -> expresiones_ast.Expr:
    if not terminos:
        return expresiones_ast.Num(Fraction(0))
    s = terminos[0]
    for t in terminos[1:]:
        s = expresiones_ast.Add(s, t)
    return s


# ---------------------------------------------------------------------------
# estudio global en una variable
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PuntoEspecial:
    x: expresiones_ast.Expr
    tipo: str          # «evitable», «salto», «infinita», «esencial», «anguloso», «vertical», …
    detalle: str


@dataclass(frozen=True)
class EstudioGlobal:
    discontinuidades: tuple[PuntoEspecial, ...]
    no_derivable: tuple[PuntoEspecial, ...]
    completo: bool
    avisos: tuple[str, ...] = ()
    paso: expresiones_ast.Expr | None = None                # si f se repite, lo que hay entre dos vueltas
    var: str = "x"

    def _repetidos(self, ps) -> list[str] | None:
        """x = π/2 + π·k en vez de los treinta que caen en la ventana; solo si f se repite y cada familia tiene más de tres."""
        p = _real(self.paso) if self.paso is not None else None
        if p is None or len(ps) < 4:
            return None
        grupos: dict[tuple, list] = {}
        for q in ps:
            grupos.setdefault((round(_real(q.x) % p, 6) % round(p, 6), q.tipo), []).append(q)
        if any(len(g) < 3 for g in grupos.values()):
            return None
        paso = mvexpr_presentacion.pretty(self.paso)
        base = [(min(g, key=lambda q: (_real(q.x) < -1e-9, abs(_real(q.x)))), t) for (_r, t), g in grupos.items()]
        return [f"{self.var} = {paso}·k, k ∈ ℤ ({t})" if abs(_real(b.x)) < 1e-9 else f"{self.var} = {_texto(b.x)} + {paso}·k, k ∈ ℤ ({t})" for b, t in sorted(base, key=lambda z: _real(z[0].x))]

    def texto(self) -> str:
        def lista(ps):
            if (r := self._repetidos(ps)) is not None:
                return "; ".join(r)
            return "; ".join(f"{self.var} = {_texto(p.x)} ({p.tipo})" for p in ps) or "ninguno"

        t = (f"discontinuidades: {lista(self.discontinuidades).replace('ninguno', 'ninguna')}; "
             f"no derivable en: {lista(self.no_derivable)}")
        return t + ("" if self.completo else " (lista posiblemente incompleta)")


def _candidatos(f: expresiones_ast.Expr, var: str) -> tuple[list, bool, list[str]]:
    from academic_core.domain.circuits.mathlab import estudio_dominio

    try:
        exprs = [f, D.differentiate(f, var)]
    except Exception:  # noqa: BLE001 - floor, ceil…: solo los peligros de f
        exprs = [f]
    puntos: dict[float, expresiones_ast.Expr] = {}
    completo, avisos = True, []
    for e in exprs:
        for g in K.peligros(e, var):
            try:
                c = estudio_dominio._ceros_exactos(g, var)
            except Exception as exc:  # noqa: BLE001
                completo = False
                avisos.append(f"ceros de «{mvexpr_presentacion.pretty(g)}» no calculados ({str(exc)[:50]})")
                continue
            if not c.completo:
                completo = False
                avisos.append(f"ceros de «{mvexpr_presentacion.pretty(g)}»: solo los de la ventana")
            for r in c.raices:
                puntos.setdefault(round(r.x, 9), r.valor if r.exacta else expresiones_ast.Num(
                    Fraction(r.x).limit_denominator(10 ** 9)))
    if len(puntos) > 40:
        raise UnsupportedError("UNSUPPORTED: más de 40 puntos candidatos (función periódica "
                               "con infinitos puntos singulares): estudia un punto concreto")
    return [puntos[k] for k in sorted(puntos)], completo, avisos


def estudio_global_1v(f: expresiones_ast.Expr, var: str = "x", trace: Trace | None = None) -> EstudioGlobal:
    """Puntos de discontinuidad y de no derivabilidad de f en ℝ, clasificados."""
    trace = trace if trace is not None else Trace()
    if mvexpr_walk.variables(f) - {var}:
        raise _error("el estudio global es de una variable")
    trace.metodo("dif.global", "candidatos: ceros de denominadores, radicandos, argumentos de "
                               "ln y de |·| en f y en f′",
                 why="fuera de esos puntos f es elemental y derivable; solo ahí puede fallar")
    cands, completo, avisos = _candidatos(f, var)
    trace.regla("dif.candidatos", ", ".join(_texto(c) for c in cands) or "ninguno")
    disc, nod = [], []
    for c in cands:
        a_txt = mvexpr_presentacion.text(c)
        cx = _real(c)
        f_a_expr = _sustituye(f, {var: c})
        definida = _real(f_a_expr) is not None
        li, ld = _lados(f, var, cx)
        if not li and not ld:
            continue   # fuera del dominio por los dos lados: no es un punto de estudio
        izq = _lim_1v(f, var, a_txt, "-") if li else None
        der = _lim_1v(f, var, a_txt, "+") if ld else None
        lados = [l for l in (izq, der) if l is not None]
        detalle = (f"f(a⁻): {izq.texto if izq else 'no definida'}; "
                   f"f(a⁺): {der.texto if der else 'no definida'}")
        continua = definida and all(l.existe and _mismo_valor(l.valor, f_a_expr) for l in lados)
        if not continua:
            if any(l.existe is None for l in lados):
                tipo = "no decidida"
            elif all(l.existe for l in lados) and (
                    len(lados) == 1 or _mismo_valor(lados[0].valor, lados[1].valor)):
                tipo = "evitable"
            elif all(l.existe for l in lados):
                tipo = "salto finito"
            elif any("∞" in l.texto for l in lados):
                tipo = "infinita (asíntota vertical)"
            else:
                tipo = "esencial"
            disc.append(PuntoEspecial(c, tipo, detalle))
            trace.regla("dif.discontinuidad", f"{var} = {_texto(c)}: {tipo}", why=detalle)
            continue
        e = estudio_punto(f, [var], {var: c}, trace=Trace(), direcciones=False)
        if len(lados) == 1:
            p = e.parciales[var]
            if p.existe is not True:
                tipo = ("tangente vertical (borde del dominio)" if "∞" in p.texto
                        else "derivada lateral no existe (borde del dominio)")
                nod.append(PuntoEspecial(c, tipo, f"derivada lateral: {p.texto}"))
                trace.regla("dif.no_derivable", f"{var} = {_texto(c)}: {tipo}")
            continue
        if e.diferenciable is False:
            iz, de = e.laterales.get(var, (None, None))
            if iz and de and iz.existe and de.existe:
                tipo = "punto anguloso"
            elif iz and de and ("∞" in iz.texto or "∞" in de.texto):
                tipo = "tangente vertical" if iz.texto == de.texto else "punto de retroceso"
            else:
                tipo = "derivada no existe"
            nod.append(PuntoEspecial(c, tipo, f"f′(a⁻) {iz.texto if iz else '—'}; "
                                              f"f′(a⁺) {de.texto if de else '—'}"))
            trace.regla("dif.no_derivable", f"{var} = {_texto(c)}: {tipo}")
        elif e.diferenciable is None:
            nod.append(PuntoEspecial(c, "no decidido", "; ".join(e.motivos)))
    return EstudioGlobal(tuple(disc), tuple(nod), completo, tuple(avisos), _vuelta(f, var), var)


def _vuelta(f: expresiones_ast.Expr, var: str) -> expresiones_ast.Expr | None:
    """π/2, π o 2π, si f(x + eso) = f(x) en doce puntos cualesquiera y f lleva alguna función trigonométrica de x."""
    from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales

    if not any(isinstance(n, expresiones_ast.Call) and n.name in ("sin", "cos", "tan") for n in mvexpr_walk._walk(f)):
        return None
    pi = expresiones_ast.Const("pi")
    for paso in (expresiones_ast.Div(pi, expresiones_ast.Num(Fraction(2))), pi, expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), pi)):
        p, iguales = _real(paso), 0
        for k in range(24):
            x = -7.31 + 0.6173 * k
            a, b = (mvexpr_evaluacion_especiales.valor_real(f, {var: t}) for t in (x, x + p))
            if (a is None) != (b is None) or a is not None and abs(a - b) > 1e-8 * max(1.0, abs(a)):
                break
            iguales += a is not None
        else:
            if iguales >= 8:
                return paso
    return None
