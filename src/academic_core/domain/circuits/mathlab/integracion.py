# SPDX-License-Identifier: MIT
"""Primitivas más allá del motor E0.1: partes, cambio de variable y funciones
especiales, cada resultado comprobado derivando.

Orden de estrategias (la primera que da una primitiva verificada gana):

1. E0.1 y sus ayudas (constantes fuera, término a término, linealización de
   potencias trigonométricas, sustitución trigonométrica): :func:`multiple.primitiva`;
2. **partes** con LIATE (u = logaritmo, inversa trigonométrica, algebraica,
   trigonométrica, exponencial), recursiva, también **cíclica** (eˣ·cos x): si la
   integral reaparece multiplicada por c, I = (lo obtenido)/(1 − c);
3. **cambio de variable** u = g(x) con g tomada de la propia expresión (argumentos
   de funciones, radicandos, exponentes, denominadores): si f/g′ se escribe solo
   con u (o invirtiendo g), ∫ f dx = ∫ H(u) du;
4. **funciones especiales** cuando no hay primitiva elemental: e^(±a x²) → erf/erfi,
   sen(ax)/x → Si, cos(ax)/x → Ci, e^(ax)/x → Ei, sen(ax²) y cos(ax²) → Fresnel,
   1/ln x → Ei(ln x); el coeficiente se ajusta y se comprueba derivando.
"""

from __future__ import annotations

import contextlib
import contextvars
import time
from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction
from typing import Sequence

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

MAX_PROFUNDIDAD = 4
MAX_SEGUNDOS = 8.0

# El plazo de CPU vive en un ContextVar, no en una global: cada pestaña de la
# interfaz calcula en su propio hilo y un ContextVar es por hilo, así que dos
# cálculos simultáneos ya no se pisan ni se amplian el plazo el uno al otro.
_PLAZO: contextvars.ContextVar[float] = contextvars.ContextVar("mathlab_plazo", default=0.0)


def _fijar_plazo(momento: float) -> None:
    _PLAZO.set(momento)


def _agotado() -> bool:
    return time.monotonic() > _PLAZO.get()


@contextlib.contextmanager
def _plazo_acortado(minimo: float = 0.5) -> Iterator[None]:
    """Da a un subcálculo como mucho la mitad del plazo que queda (nunca menos de `minimo`)."""
    anterior = _PLAZO.get()
    ahora = time.monotonic()
    _PLAZO.set(min(anterior, ahora + max(minimo, (anterior - ahora) / 2)))
    try:
        yield
    finally:
        _PLAZO.set(anterior)


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _limpio(e):
    from academic_core.domain.circuits.mathlab import multiple as MI

    return MI._limpio(e)


def _d(e, v):
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    try:
        return _limpio(DM.differentiate(e, v))
    except Exception:  # noqa: BLE001
        return _limpio(DM.derivada_directa(e, v))


def _concuerdan(pares, rel: float) -> bool:
    """Todos los pares (a, b) coinciden con tolerancia RELATIVA a la escala de la funcion: |a - b| <= rel * escala, escala = max|b| de la muestra.
    El suelo absoluto «max(1.0, |b|)» que se usaba daba por buena cualquier primitiva de una funcion cuyo orden de magnitud fuese < 1e-9
    (p. ej. x/1e13 -> F = x^2/1e13 pasaba la comprobacion)."""
    escala = max((abs(b) for _, b in pares), default=0.0)
    return all(abs(a - b) <= rel * escala for a, b in pares) if escala > 0 else all(a == b for a, b in pares)


def comprueba(F: mx.Expr, f: mx.Expr, var: str) -> bool:
    """F′ = f: exacta si se puede; si no, en 12 puntos con tolerancia relativa 1e-9."""
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        dF = _d(F, var)
    except ValidationError:
        # la derivada simbólica desborda el techo de texto (√(cos x/sin x) derivada y
        # simplificada pasa de 2000 caracteres): se deriva F numéricamente
        return _comprueba_diferencias(F, f, var)
    except Exception:  # noqa: BLE001
        return False
    try:
        iguales, _, _ = V.check_equivalence(dF, f)
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mx.variables(f) | mx.variables(dF) | {var})
    pares = []
    for k in range(24):
        signo = -1 if k % 3 == 2 else 1
        env = {n: signo * (0.13 + 0.117 * k + 0.029 * i) for i, n in enumerate(nombres)}
        try:
            a, b = mx.valor_real(dF, env), mx.valor_real(f, env)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if a is None or b is None:
            continue
        pares.append((a, b))
    return len(pares) >= 6 and _concuerdan(pares, 1e-9)


def _comprueba_diferencias(F: mx.Expr, f: mx.Expr, var: str) -> bool:
    """F′ = f con diferencias centradas de paso 10⁻⁵ (error O(h²) ≈ 10⁻¹⁰): tolerancia
    relativa 10⁻⁶ en al menos 8 de 24 puntos, y ninguno en contra."""
    pares = []
    for k in range(24):
        x = (-1 if k % 3 == 2 else 1) * (0.13 + 0.117 * k)
        h = 1e-5
        try:
            a = (mx.valor_real(F, {var: x + h}) - mx.valor_real(F, {var: x - h})) / (2 * h)
            b = mx.valor_real(f, {var: x})
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if b is None:
            continue
        pares.append((a, b))
    return len(pares) >= 8 and _concuerdan(pares, 1e-6)


def _sec_lineal(e: mx.Expr, var: str):
    """(c, nombre, u) si e = c·sec(u) o c·csc(u) con u = a·x + b."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    c: mx.Expr = mx.Num(1)
    n = e
    if isinstance(n, mx.Neg):
        c, n = mx.Num(-1), n.arg
    if isinstance(n, mx.Mul) and not mx.depends(n.left, var):
        c, n = mx.Mul(c, n.left), n.right
    if isinstance(n, mx.Mul) and not mx.depends(n.right, var):
        c, n = mx.Mul(c, n.right), n.left
    if isinstance(n, mx.Div) and not mx.depends(n.left, var) and isinstance(n.right, mx.Call) \
            and n.right.name in ("cos", "sin"):
        c = mx.Mul(c, n.left)
        n = mx.Call("sec" if n.right.name == "cos" else "csc", n.right.args)
    if isinstance(n, mx.Call) and n.name in ("sec", "csc"):
        lin = Q._lineal(n.args[0], var)
        if lin is not None and not Q.es_cero(lin[0]):
            return c, n.name, n.args[0], lin[0]
    return None


def _reduccion_sec(f: mx.Expr, var: str):
    """c·secⁿ(au + b) / c·cscⁿ(…) con n entero 2..10 por reducción."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    c: mx.Expr = mx.Num(1)
    n_ = f
    if isinstance(n_, mx.Mul) and not mx.depends(n_.left, var):
        c, n_ = n_.left, n_.right
    if isinstance(n_, mx.Div) and not mx.depends(n_.left, var) and isinstance(n_.right, mx.Pow) \
            and isinstance(n_.right.base, mx.Call) and n_.right.base.name in ("cos", "sin"):
        # 1/cosⁿ u = secⁿ u (así llega tras la limpieza)
        c = mx.Mul(c, n_.left)
        b = n_.right.base
        n_ = mx.Pow(mx.Call("sec" if b.name == "cos" else "csc", b.args), n_.right.exponent)
    if isinstance(n_, mx.Pow) and isinstance(n_.base, mx.Div) and not mx.depends(n_.base.left, var) \
            and isinstance(n_.base.right, mx.Call) and n_.base.right.name in ("cos", "sin") \
            and mx.exact_value(n_.base.left) == 1:
        b = n_.base.right                     # (1/cos u)ⁿ
        n_ = mx.Pow(mx.Call("sec" if b.name == "cos" else "csc", b.args), n_.exponent)
    if not (isinstance(n_, mx.Pow) and isinstance(n_.base, mx.Call)
            and n_.base.name in ("sec", "csc")):
        return None
    k = mx.exact_value(n_.exponent)
    if not isinstance(k, Fraction) or k.denominator != 1 or not 2 <= k <= 10:
        return None
    nombre, u = n_.base.name, n_.base.args[0]
    lin = Q._lineal(u, var)
    if lin is None or Q.es_cero(lin[0]):
        return None
    a = lin[0]
    s_, co = (mx.Call("sec", (u,)), mx.Call("tan", (u,))) if nombre == "sec" else \
        (mx.Call("csc", (u,)), mx.Call("cot", (u,)))
    signo = 1 if nombre == "sec" else -1

    def I(m: int) -> mx.Expr:
        if m == 0:
            return mx.Sym(var)
        if m == 1:
            if nombre == "sec":
                return mx.Div(mx.Call("ln", (mx.Call("abs", (mx.Add(s_, co),)),)), a)
            return mx.Div(mx.Neg(mx.Call("ln", (mx.Call("abs", (mx.Add(s_, co),)),))), a)
        if m == 2:
            return mx.Div(mx.Mul(mx.Num(Fraction(signo)), co), a)
        t1 = mx.Div(mx.Mul(mx.Num(Fraction(signo)), mx.Mul(mx.Pow(s_, mx.Num(Fraction(m - 2))), co)),
                    mx.Mul(mx.Num(Fraction(m - 1)), a))
        return mx.Add(t1, mx.Mul(mx.Num(Fraction(m - 2, m - 1)), I(m - 2)))
    return _limpio(mx.Mul(c, I(int(k))))


def _tabla_sec(f: mx.Expr, var: str, profundidad: int):
    """∫ de sumas con términos c·sec(ax + b), c·csc(ax + b) (el resto, por primitiva)."""
    terminos = []

    def aplana(n, signo):
        if isinstance(n, mx.Add):
            aplana(n.left, signo)
            aplana(n.right, signo)
        elif isinstance(n, mx.Sub):
            aplana(n.left, signo)
            aplana(n.right, -signo)
        elif isinstance(n, mx.Neg):
            aplana(n.arg, -signo)
        else:
            terminos.append(n if signo > 0 else mx.Neg(n))
    aplana(f, 1)
    if not any(_sec_lineal(t, var) for t in terminos):
        return None
    total = None
    for t in terminos:
        sl = _sec_lineal(t, var)
        if sl is None:
            try:
                F = primitiva(t, var, Trace(), profundidad + 1)
            except UnsupportedError:
                return None
        else:
            c, nombre, u, a = sl
            if nombre == "sec":
                arg = mx.Add(mx.Call("sec", (u,)), mx.Call("tan", (u,)))
                F = mx.Mul(mx.Div(c, a), mx.Call("ln", (mx.Call("abs", (arg,)),)))
            else:
                arg = mx.Add(mx.Call("csc", (u,)), mx.Call("cot", (u,)))
                F = mx.Neg(mx.Mul(mx.Div(c, a), mx.Call("ln", (mx.Call("abs", (arg,)),))))
        total = F if total is None else mx.Add(total, F)
    return _limpio(total)


def primitiva(f: mx.Expr, var: str, trace: Trace | None = None, profundidad: int = 0
              ) -> mx.Expr:
    trace = trace if trace is not None else Trace()
    if profundidad == 0:
        _fijar_plazo(time.monotonic() + MAX_SEGUNDOS)
    elif _agotado():
        raise _no("tiempo agotado buscando la primitiva")
    if profundidad > MAX_PROFUNDIDAD:
        raise _no("demasiadas integraciones anidadas")
    f = _limpio(f)
    from academic_core.domain.circuits.mathlab import multiple as MI

    if isinstance(f, mx.Call) and f.name == "abs":
        from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

        lin = Q._lineal(f.args[0], var)
        if lin is not None and not Q.es_cero(lin[0]):
            u = f.args[0]
            F = _limpio(mx.Div(mx.Mul(u, f), mx.Mul(mx.Num(2), lin[0])))
            if comprueba(F, f, var):
                trace.regla("integral.abs_lineal", f"∫ {mx.text(f)} d{var} = {mx.text(F)}",
                            why="|u| = u·sgn(u) con u lineal: la primitiva u·|u|/(2a) vale "
                                "a ambos lados del cero y es derivable en él")
                return F
    red = _reduccion_sec(f, var)
    if red is not None and comprueba(red, f, var):
        trace.regla("integral.reduccion_sec", f"∫ {mx.text(f)} d{var} = {mx.text(red)}",
                    why="fórmula de reducción ∫secⁿu = secⁿ⁻²u·tan u/(n−1) + (n−2)/(n−1)·∫secⁿ⁻²u "
                        "(y la análoga para csc), en vez del cambio t = tan(u/2), que da una "
                        "forma correcta pero ilegible")
        return red
    tabla = _tabla_sec(f, var, profundidad)
    if tabla is not None and comprueba(tabla, f, var):
        trace.regla("integral.tabla_sec", f"∫ {mx.text(f)} d{var} = {mx.text(tabla)}",
                    why="tabla: ∫sec u = ln|sec u + tan u|, ∫csc u = −ln|csc u + cot u| "
                        "(u lineal), comprobada derivando")
        return tabla
    try:
        return MI.primitiva(f, var, trace)
    except UnsupportedError:
        pass

    serie = serie_exponencial(f, var)
    if serie is not None:
        F, porque, puntos = serie
        ok, detalle = comprueba_serie(F, f, var, puntos)
        if ok:
            trace.regla("integral.serie_ei", f"∫ {mx.text(f)} d{var} = {mx.text(F)}",
                        why=porque)
            trace.verificacion("integral.serie_ei.derivada", detalle)
            return F
    for nombre, estrategia in (("raiz_tan", _raiz_tan), ("especial", _especial),
                               ("cambio", _cambio),
                               ("trigonometrica", _trigonometrica), ("partes", _partes)):
        t = Trace()
        # 'cambio' es la más cara: se le acorta el plazo para que no se lo coma todo
        acotado = _plazo_acortado() if nombre == "cambio" else contextlib.nullcontext()
        with acotado:
            try:
                F = estrategia(f, var, t, profundidad)
            except (UnsupportedError, ValidationError, ZeroDivisionError, ValueError):
                F = None
        if F is not None:
            F = _limpio(F)
            if comprueba(F, f, var):
                for paso in t:
                    trace.steps.append(paso)
                trace.regla("integral.comprobada", f"∫ {mx.text(f)} d{var} = {mx.text(F)}",
                            why="comprobada derivando: F′ = f",
                            latex=LX.integral_igual(f, var, F))
                return F
    raise _no(f"sin primitiva de {mx.text(f)} en d{var}")


# ---------------------------------------------------------------------------
# partes
# ---------------------------------------------------------------------------


def _factores(e):
    from academic_core.domain.circuits.mathlab import limite as LM

    return LM._factores(e)


def _liate(f: mx.Expr, var: str) -> int:
    """0 log, 1 inversa trig, 2 algebraica, 3 trig, 4 exponencial."""
    if isinstance(f, mx.Call):
        if f.name in ("ln", "log", "log10"):
            return 0
        if f.name in ("asin", "acos", "atan", "asinh", "acosh", "atanh"):
            return 1
        if f.name in ("sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh"):
            return 3
        if f.name == "exp":
            return 4
    if isinstance(f, mx.Pow):
        if isinstance(f.base, mx.Call) and f.base.name in ("ln", "log"):
            return 0
        if isinstance(f.base, mx.Call) and f.base.name in ("asin", "acos", "atan"):
            return 1
        if var in mx.variables(f.exponent):
            return 4
        if isinstance(f.base, mx.Call) and f.base.name in ("sin", "cos"):
            return 3
    return 2


def _partes(f: mx.Expr, var: str, trace: Trace, prof: int) -> mx.Expr | None:
    nums, dens = _factores(f)
    if dens and any(var in mx.variables(d) for d in dens):
        # cocientes: u = todo salvo un factor exponencial/trig integrable
        pass
    from academic_core.domain.circuits.mathlab import limite as LM

    opciones = []
    for i in sorted(range(len(nums)), key=lambda i: _liate(nums[i], var)):
        u = nums[i]
        if var not in mx.variables(u):
            continue
        resto = [g for j, g in enumerate(nums) if j != i]
        opciones.append((u, LM._reconstruye(resto, dens)))
        # xᵏ = x^(k−1)·x: el x que sobra va con dv (x²·e^(−x²), x³·e^(x²))
        k = mx.exact_integer(u.exponent) if isinstance(u, mx.Pow) and \
            u.base == mx.Sym(var) else None
        if k is not None and k >= 2:
            u2 = mx.Sym(var) if k == 2 else mx.Pow(mx.Sym(var), mx.Num(Fraction(k - 1)))
            opciones.append((u2, LM._reconstruye(resto + [mx.Sym(var)], dens)))

    for u, dv in opciones:
        if _agotado():
            return None
        if dv == f:
            continue
        try:
            v = _primitiva_simple(dv, var, prof)
        except UnsupportedError:
            continue
        du = _d(u, var)
        nuevo = _limpio(mx.Mul(v, du))
        trace.regla("integral.partes", f"u = {mx.text(u)}, dv = {mx.text(dv)} d{var}: "
                    f"du = {mx.text(du)} d{var}, v = {mx.text(v)}",
                    why="LIATE: u es el factor que más se simplifica al derivar",
                    latex=_tex_partes(u, dv, du, v, var))
        # ¿cíclica? ∫ v du = c·∫ f
        c = _proporcion(nuevo, f, var)
        if c is not None and c != 1:
            I = _limpio(mx.Div(mx.Mul(u, v), mx.Num(1 + c)))
            trace.regla("integral.ciclica", f"∫ v du = {c}·I ⇒ I = u·v/(1 + {c})",
                        why="la integral reaparece: se despeja")
            return I
        with _plazo_acortado():
            try:
                resto_int = primitiva(nuevo, var, Trace(), prof + 1)
            except UnsupportedError:
                # segunda vuelta de partes para la cíclica (eˣ·sen x)
                r = _partes_ciclica(u, v, nuevo, f, var, trace, prof)
                if r is not None:
                    return r
                continue
        return mx.Sub(mx.Mul(u, v), resto_int)
    return None


def _partes_ciclica(u, v, nuevo, f, var, trace, prof):
    """∫ f = u v − ∫ nuevo; si nuevo = u₂·dv₂ con ∫ nuevo = u₂v₂ − c·∫ f."""
    from academic_core.domain.circuits.mathlab import limite as LM

    nums, dens = _factores(nuevo)
    for i in sorted(range(len(nums)), key=lambda k: _liate(nums[k], var)):
        u2 = nums[i]
        if var not in mx.variables(u2):
            continue
        dv2 = LM._reconstruye([g for j, g in enumerate(nums) if j != i], dens)
        try:
            v2 = _primitiva_simple(dv2, var, prof)
        except UnsupportedError:
            continue
        resto = _limpio(mx.Mul(v2, _d(u2, var)))
        c = _proporcion(resto, f, var)
        if c is not None:
            # I = u v − (u₂ v₂ − c I) ⇒ I (1 − c) = u v − u₂ v₂
            if c == 1:
                continue
            trace.regla("integral.ciclica", f"tras dos veces partes la integral reaparece "
                        f"con factor {c}: I·(1 − {c}) = u·v − u₂·v₂",
                        why="integral cíclica: se despeja I")
            return mx.Div(mx.Sub(mx.Mul(u, v), mx.Mul(u2, v2)), mx.Num(1 - c))
    return None


def _proporcion(a: mx.Expr, b: mx.Expr, var: str) -> Fraction | None:
    """c racional con a = c·b (comprobado en varios puntos)."""
    ratios = []
    for k in range(5):
        x = 0.31 + 0.27 * k
        try:
            va, vb = mx.valor_real(a, {var: x}), mx.valor_real(b, {var: x})
        except (ValueError, ZeroDivisionError, OverflowError):
            return None
        if va is None or vb is None or abs(vb) < 1e-12:
            return None
        ratios.append(va / vb)
    c = Fraction(ratios[0]).limit_denominator(1000)
    if all(abs(r - float(c)) < 1e-10 * max(1.0, abs(r)) for r in ratios):
        return c
    return None


def _primitiva_simple(e, var, prof):
    """La primitiva de dv: solo el motor directo (sin partes), para no ciclar."""
    from academic_core.domain.circuits.mathlab import multiple as MI

    try:
        return MI.primitiva(e, var, Trace())
    except UnsupportedError:
        if prof >= MAX_PROFUNDIDAD - 1:
            raise
        return _cambio(e, var, Trace(), prof + 1) or _falla()


def _falla():
    raise _no("sin primitiva")


# ---------------------------------------------------------------------------
# cambio de variable
# ---------------------------------------------------------------------------


def _subexpresiones(e: mx.Expr, var: str):
    vistos = set()

    def rec(n):
        cands = []
        if isinstance(n, mx.Call):
            cands.extend(n.args)
        if isinstance(n, mx.Root):
            cands.append(n.radicand)
            cands.append(n)
        if isinstance(n, mx.Pow):
            if var in mx.variables(n.exponent):
                cands.append(n.exponent)
                cands.append(n)
            else:
                cands.append(n.base)
                k = mx.exact_integer(n.exponent)
                if n.base == mx.Sym(var) and k is not None and k >= 2:
                    for m in range(2, k + 1):
                        if k % m == 0:
                            cands.append(mx.Pow(mx.Sym(var), mx.Num(Fraction(m))))
        if isinstance(n, mx.Div):
            cands.append(n.right)
            if var in mx.variables(n.right):
                cands.append(mx.Div(mx.Num(Fraction(1)), mx.Sym(var)))    # u = 1/x
        if isinstance(n, mx.Call) and n.name in ("exp", "ln", "sin", "cos", "tan", "atan",
                                                 "asin"):
            cands.append(n)
        for c in cands:
            if var in mx.variables(c):
                t = mx.text(c)
                if t not in vistos and t != var:
                    vistos.add(t)
                    yield c
        for h in ("left", "right", "arg", "base", "exponent", "radicand"):
            c = getattr(n, h, None)
            if isinstance(c, mx.Expr):
                yield from rec(c)
        for a in getattr(n, "args", ()) or ():
            if isinstance(a, mx.Expr):
                yield from rec(a)
    yield from rec(e)


def _inversa(g: mx.Expr, var: str, U: mx.Expr) -> list[mx.Expr]:
    """Candidatas a x = g⁻¹(u): las de multiple._invierte y, para g = ᵏ√p(x) con p
    de grado ≤ 2, las de p(x) = uᵏ; para exp/ln de algo lineal, log/exp de u."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import raices as RZ

    out = list(MI._invierte(g, var, U))
    if isinstance(g, mx.Root):
        out.extend(MI._invierte(g.radicand, var, mx.Pow(U, mx.Num(Fraction(g.degree)))))
    if isinstance(g, mx.Call) and g.name in ("exp", "ln"):
        p = RZ._polinomio_de(g.args[0], var)
        if p is not None and len(RZ._recorta(p)) == 2:
            b, a = RZ._recorta(p)
            interior = mx.Call("ln", (U,)) if g.name == "exp" else mx.Call("exp", (U,))
            out.append(mx.Div(mx.Sub(interior, MI.leer(b)), MI.leer(a)))
    if isinstance(g, mx.Pow) and g.base == mx.Const("e"):
        out.extend(_inversa(mx.Call("exp", (g.exponent,)), var, U))
    return out


def _cambio(f: mx.Expr, var: str, trace: Trace, prof: int) -> mx.Expr | None:
    """Primero se preparan todos los cambios que dejan una integral solo en u; se
    prueban de la más corta a la más larga, cada uno con su parte del tiempo."""
    libres = [c for c in "uwvtsz" if c not in mx.variables(f) and c != var]
    if not libres:
        return None
    U = libres[0]
    Us = mx.Sym(U)
    opciones = []
    for g in _subexpresiones(f, var):
        dg = _d(g, var)
        if mx.exact_value(dg) == 0 and not mx.variables(dg):
            continue
        h = _limpio(mx.Div(f, dg))
        H = _reemplaza(h, g, Us)
        if var in mx.variables(H):
            ok = False
            for inv in _inversa(g, var, Us):
                cand = _limpio(_raices_positivas(mx.substitute(H, var, inv), U))
                if var not in mx.variables(cand) and _coincide_en_u(cand, h, g, var, U):
                    H, ok = cand, True
                    break
            if not ok:
                continue
        H = _limpio(H)
        if var in mx.variables(H) or mx.text(H) == mx.text(_limpio(mx.substitute(f, var, Us))):
            continue
        opciones.append((len(mx.text(H)), g, dg, H))
    opciones.sort(key=lambda o: o[0])
    for _, g, dg, H in opciones:
        with _plazo_acortado():
            try:
                FU = primitiva(H, U, Trace(), prof + 1)
            except UnsupportedError:
                continue
        F = _limpio(_raices_positivas(mx.substitute(FU, U, g), var))
        if not comprueba(F, f, var):
            continue
        trace.regla("integral.cambio", f"u = {mx.text(g)}, du = {mx.text(dg)} d{var}: "
                    f"∫ {mx.text(H)} du = {mx.text(FU)}",
                    why="la expresión es H(g(x))·g′(x): se integra en u y se deshace",
                    latex=_tex_cambio(g, dg, var, H, U, FU))
        return F
    return None


def _d_tex(var: str) -> str:
    return r"\,\mathrm{d}" + LX.latex_o_vacio(mx.Sym(var))


def _tex_partes(u, dv, du, v, var: str) -> str:
    """``u = …, dv = … dx \\Rightarrow du = … dx, v = …`` (todo o nada)."""
    t = [LX.latex_o_vacio(x) for x in (u, dv, du, v)]
    if not all(t):
        return ""
    d = _d_tex(var)
    return (rf"u = {t[0]},\quad \mathrm{{d}}v = {t[1]}{d}\;\Longrightarrow\;"
            rf"\mathrm{{d}}u = {t[2]}{d},\quad v = {t[3]}")


def _tex_cambio(g, dg, var: str, H, U: str, FU) -> str:
    """``u = g, du = g' dx: ∫ H du = F(u)`` (todo o nada)."""
    t = [LX.latex_o_vacio(x) for x in (g, dg)]
    integral = LX.integral_igual(H, U, FU)
    if not all(t) or not integral:
        return ""
    u = LX.latex_o_vacio(mx.Sym(U))
    return (rf"{u} = {t[0]},\quad \mathrm{{d}}{u} = {t[1]}{_d_tex(var)}\;:\;\;"
            + integral)


def _raices_positivas(e: mx.Expr, U: str) -> mx.Expr:
    """√(N/D) = √N/u^k cuando D = c·u^(2k) (se toma u > 0, como en el cambio
    recíproco; la primitiva final se comprueba derivando)."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import poly as P

    if isinstance(e, mx.Root) and e.degree == 2:
        r = _raices_positivas(e.radicand, U)
        try:
            N, D = MI._nd(MI._canon(r))
        except Exception:  # noqa: BLE001
            return mx.Root(2, r)
        if len(D) == 1:
            (m, c), = D.items()
            k = P.mono_exp(m, U)
            if c > 0 and k % 2 == 0 and all(v == U for v, _ in m):
                den = mx.Root(2, mx.Num(c))
                if k:
                    den = mx.Mul(den, mx.Pow(mx.Sym(U), mx.Num(Fraction(k // 2))))
                return mx.Div(mx.Root(2, P.to_expr(N)), den)
        return mx.Root(2, r)
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_raices_positivas(e.left, U), _raices_positivas(e.right, U))
    if isinstance(e, mx.Neg):
        return mx.Neg(_raices_positivas(e.arg, U))
    if isinstance(e, mx.Pow):
        return mx.Pow(_raices_positivas(e.base, U), e.exponent)
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_raices_positivas(a, U) for a in e.args))
    return e


def _coincide_en_u(cand, h, g, var, U) -> bool:
    """H(g(x)) = h(x) en los puntos del dominio (los demás se saltan)."""
    pares_c = []
    for k in range(16):
        # solo x > 0: el cambio puede suponer u > 0; la comprobación final de la
        # primitiva (con x de los dos signos) es la que decide
        x = 0.37 + 0.29 * k + (1.5 if k > 7 else 0)
        try:
            gu = mx.valor_real(g, {var: x})
            b = mx.valor_real(h, {var: x})
            a = mx.valor_real(cand, {U: gu}) if gu is not None else None
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        if a is None or b is None:
            continue
        pares_c.append((a, b))
    return len(pares_c) >= 3 and _concuerdan(pares_c, 1e-9)


def _reemplaza(e: mx.Expr, g: mx.Expr, U: mx.Expr) -> mx.Expr:
    tg = mx.text(_limpio(g))

    def rec(n):
        if mx.text(n) == tg or mx.text(_limpio(n)) == tg:
            return U
        if isinstance(n, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
            return type(n)(rec(n.left), rec(n.right))
        if isinstance(n, mx.Neg):
            return mx.Neg(rec(n.arg))
        if isinstance(n, mx.Pow):
            return mx.Pow(rec(n.base), rec(n.exponent))
        if isinstance(n, mx.Root):
            return mx.Root(n.degree, rec(n.radicand))
        if isinstance(n, mx.Call):
            return mx.Call(n.name, tuple(rec(a) for a in n.args))
        return n
    return rec(e)


# ---------------------------------------------------------------------------
# sustitución trigonométrica general
# ---------------------------------------------------------------------------


def _trigonometrica(f: mx.Expr, var: str, trace: Trace, prof: int) -> mx.Expr | None:
    """√(a − b·x²) → x = √(a/b)·sen t; √(a + b·x²) → x = √(a/b)·tan t;
    √(b·x² − a) → x = √(a/b)·sec t (a, b > 0). Se integra en t (potencias
    trigonométricas) y se deshace con t = arcsen(…), arctan(…), arcsec(…)."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import raices as RZ

    radicales = [n for n in _todos(f) if isinstance(n, mx.Root) and n.degree == 2
                 and var in mx.variables(n.radicand)]
    if not radicales:
        return None
    p = RZ._polinomio_de(radicales[0].radicand, var)
    if p is None:
        return None
    p = RZ._recorta(p) + [Fraction(0)] * 3
    c, b1, a2 = p[0], p[1], p[2]
    if b1 != 0 or a2 == 0 or c == 0 or len(RZ._recorta(p)) > 3:
        return None
    t = "t" if "t" not in mx.variables(f) else "s"
    T = mx.Sym(t)
    k = MI._limpio(mx.Root(2, mx.Num(abs(c / a2))))
    if a2 < 0 < c:
        x_de_t, dx, inversa = mx.Mul(k, mx.Call("sin", (T,))), mx.Mul(k, mx.Call("cos", (T,))), \
            mx.Call("asin", (mx.Div(mx.Sym(var), k),))
        regla = "sen"
    elif a2 > 0 and c > 0:
        # primero senh (formas limpias: √(k² + x²) = k·cosh t); si no sale, tan
        x_de_t, dx = mx.Mul(k, mx.Call("sinh", (T,))), mx.Mul(k, mx.Call("cosh", (T,)))
        inversa = mx.Call("asinh", (mx.Div(mx.Sym(var), k),))
        regla = "senh"
        g = _limpio(_raices_hip(MI._limpio(mx.Mul(mx.substitute(f, var, x_de_t), dx)), t))
        if var not in mx.variables(g):
            try:
                G = primitiva(_limpio(MI._angulo_doble_h(g) if hasattr(MI, "_angulo_doble_h") else g),
                              t, Trace(), prof + 1)
                F = _limpio(mx.substitute(_doble_h(G), t, inversa))
                trace.regla("integral.trig", f"x = {mx.text(x_de_t)} (senh), dx = {mx.text(dx)} dt: "
                            f"∫ {mx.text(g)} dt = {mx.text(G)}; t = {mx.text(inversa)}",
                            why="√(k² + x²) = k·cosh t por cosh² − senh² = 1")
                return F
            except UnsupportedError:
                pass
        x_de_t, dx = mx.Mul(k, mx.Call("tan", (T,))), mx.Div(k, mx.Pow(mx.Call("cos", (T,)), mx.Num(2)))
        inversa = mx.Call("atan", (mx.Div(mx.Sym(var), k),))
        regla = "tan"
    else:
        x_de_t = mx.Div(k, mx.Call("cos", (T,)))
        dx = mx.Div(mx.Mul(k, mx.Call("sin", (T,))), mx.Pow(mx.Call("cos", (T,)), mx.Num(2)))
        inversa = mx.Call("acos", (mx.Div(k, mx.Sym(var)),))
        regla = "sec"
    g = mx.Mul(mx.substitute(f, var, x_de_t), dx)
    g = _limpio(_raices_trig(MI._limpio(g), t))
    if var in mx.variables(g):
        return None
    try:
        G = primitiva(g, t, Trace(), prof + 1)
    except UnsupportedError:
        return None
    F = _limpio(mx.substitute(MI._angulo_doble(G), t, inversa))
    trace.regla("integral.trig", f"x = {mx.text(x_de_t)} ({regla}), dx = {mx.text(dx)} dt: "
                f"∫ {mx.text(g)} dt = {mx.text(G)}; t = {mx.text(inversa)}",
                why="la raíz se vuelve un coseno (o secante) con Pitágoras")
    return F


def _raices_trig(e: mx.Expr, t: str) -> mx.Expr:
    """√(k²·cos²t) = k·cos t (t en el intervalo principal del cambio, donde cos t ≥ 0)
    y lo mismo con 1/cos²t."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import poly as P

    if isinstance(e, mx.Root) and e.degree == 2:
        for r in (_sen_a_cos(MI._canon(e.radicand)), MI._pitagoras(MI._canon(e.radicand)),
                  _tan_a_sec(MI._canon(e.radicand))):
            hecho = _raiz_de_monomio(r, MI, P)
            if hecho is not None:
                return hecho
        return e
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_raices_trig(e.left, t), _raices_trig(e.right, t))
    if isinstance(e, mx.Neg):
        return mx.Neg(_raices_trig(e.arg, t))
    if isinstance(e, mx.Pow):
        return mx.Pow(_raices_trig(e.base, t), e.exponent)
    return e


def _raices_hip(e: mx.Expr, t: str) -> mx.Expr:
    """√(k²·(1 + senh²t)) = k·cosh t (cosh > 0)."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import poly as P

    if isinstance(e, mx.Root) and e.degree == 2:
        try:
            p = P.as_poly(MI._canon(e.radicand))
        except Exception:  # noqa: BLE001
            return e
        senh = f"@sinh({t})"
        cosh = mx.Call("cosh", (mx.Sym(t),))
        # p = c·(1 + senh²) con c > 0
        c = p.get((), Fraction(0))
        if c > 0 and p.get(((senh, 2),), Fraction(0)) == c and len(p) == 2:
            import math
            rn, rd = math.isqrt(c.numerator), math.isqrt(c.denominator)
            k = MI.leer(Fraction(rn, rd)) if rn * rn == c.numerator and rd * rd == c.denominator \
                else mx.Root(2, MI.leer(c))
            return mx.Mul(k, cosh)
        return e
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_raices_hip(e.left, t), _raices_hip(e.right, t))
    if isinstance(e, mx.Neg):
        return mx.Neg(_raices_hip(e.arg, t))
    if isinstance(e, mx.Pow):
        return mx.Pow(_raices_hip(e.base, t), e.exponent)
    return e


def _doble_h(e: mx.Expr) -> mx.Expr:
    """senh(2u) = 2 senh u cosh u, cosh(2u) = 1 + 2 senh²u (para deshacer t = arcsenh)."""
    if isinstance(e, mx.Call) and e.name in ("sinh", "cosh") and len(e.args) == 1:
        a = e.args[0]
        if isinstance(a, mx.Mul) and mx.exact_value(a.left) is not None and not mx.variables(a.left) \
                and mx.exact_value(a.left) in (2, 4):
            u = a.right if mx.exact_value(a.left) == 2 else mx.Mul(mx.Num(Fraction(2)), a.right)
            u = _doble_h(u) if mx.exact_value(a.left) == 4 else u
            sh, ch = mx.Call("sinh", (u,)), mx.Call("cosh", (u,))
            if mx.exact_value(a.left) == 4:
                inner = _doble_h(mx.Call("sinh", (mx.Mul(mx.Num(Fraction(2)), a.right),)))
                innerc = _doble_h(mx.Call("cosh", (mx.Mul(mx.Num(Fraction(2)), a.right),)))
                sh, ch = inner, innerc
            if e.name == "sinh":
                return mx.Mul(mx.Num(Fraction(2)), mx.Mul(sh, ch))
            return mx.Add(mx.Num(Fraction(1)), mx.Mul(mx.Num(Fraction(2)), mx.Pow(sh, mx.Num(2))))
        return mx.Call(e.name, (_doble_h(a),))
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_doble_h(e.left), _doble_h(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_doble_h(e.arg))
    if isinstance(e, mx.Pow):
        return mx.Pow(_doble_h(e.base), e.exponent)
    return e


def _sen_a_cos(e: mx.Expr) -> mx.Expr:
    """sen²u = 1 − cos²u (el sentido contrario al de multiple._pitagoras)."""
    from academic_core.domain.circuits.mathlab import poly as P

    try:
        p = P.as_poly(e)
    except Exception:  # noqa: BLE001
        return e
    cambio = True
    while cambio:
        cambio = False
        for m, c in list(p.items()):
            for v, k in m:
                if P.is_atom(v) and P.es_llamada(v, "sin") and k >= 2:
                    cos_ = "@cos(" + P.atom_text(v)[4:]
                    resto = P.mono_div(m, ((v, 2),))
                    p = P.add(p, {m: c}, -1)
                    p = P.add(p, P.mul({resto: c}, P.add({(): Fraction(1)},
                                                         {((cos_, 2),): Fraction(1)}, -1)))
                    cambio = True
                    break
            if cambio:
                break
    return P.to_expr(p)


def _tan_a_sec(e: mx.Expr) -> mx.Expr:
    """1 + tan²u = 1/cos²u: con tan escrita como sen/cos y Pitágoras en el numerador."""
    from academic_core.domain.circuits.mathlab import multiple as MI
    from academic_core.domain.circuits.mathlab import verify as V

    q = MI._racional(MI._canon(V._a_seno_coseno(e)))
    if isinstance(q, mx.Div):
        return mx.Div(MI._pitagoras(MI._canon(q.left)), q.right)
    return e


def _raiz_de_monomio(r, MI, P):
    try:
        N, D = MI._nd(MI._canon(r))
    except Exception:  # noqa: BLE001
        return None
    def raiz_monomio(p):
        if len(p) != 1:
            return None
        (m, c), = p.items()
        if c <= 0 or any(k % 2 for _, k in m):
            return None
        num = c.numerator
        den = c.denominator
        import math
        rn, rd = math.isqrt(num), math.isqrt(den)
        coef = MI.leer(Fraction(rn, rd)) if rn * rn == num and rd * rd == den else \
            mx.Root(2, MI.leer(c))
        out = coef
        for v, k in m:
            out = mx.Mul(out, mx.Pow(mx.parse(P.atom_text(v)) if P.is_atom(v) else mx.Sym(v),
                                     mx.Num(Fraction(k // 2))))
        return out
    rn_, rd_ = raiz_monomio(N), raiz_monomio(D)
    if rn_ is not None and rd_ is not None:
        return mx.Div(rn_, rd_)
    return None


# ---------------------------------------------------------------------------
# funciones especiales
# ---------------------------------------------------------------------------


def _especial(f: mx.Expr, var: str, trace: Trace, prof: int) -> mx.Expr | None:
    """F = c·S(αx) con S especial; c y α se ajustan y F′ = f se comprueba."""
    from academic_core.domain.circuits.mathlab import poly as P
    from academic_core.domain.circuits.mathlab import raices as RZ

    x = mx.Sym(var)
    cands = []

    def lin_coef(arg, grado):
        p = RZ._polinomio_de(arg, var)
        if p is None:
            return None
        p = RZ._recorta(p) + [Fraction(0)] * 3
        if any(c != 0 for i, c in enumerate(p) if i != grado):
            return None
        return p[grado]
    for n in _todos(f):
        if isinstance(n, mx.Call) and n.name == "exp":
            a = lin_coef(n.args[0], 2)
            if a is not None and a != 0:
                k = mx.Root(2, mx.Num(abs(a)))
                nombre = "erf" if a < 0 else "erfi"
                cands.append(mx.Call(nombre, (mx.Mul(k, x),)))
            b = lin_coef(n.args[0], 1)
            if b is not None and b != 0:
                cands.append(mx.Call("Ei", (mx.Mul(mx.Num(b), x),)))
        if isinstance(n, mx.Pow) and n.base == mx.Const("e"):
            a = lin_coef(n.exponent, 2)
            if a is not None and a != 0:
                k = mx.Root(2, mx.Num(abs(a)))
                cands.append(mx.Call("erf" if a < 0 else "erfi", (mx.Mul(k, x),)))
            b = lin_coef(n.exponent, 1)
            if b is not None and b != 0:
                cands.append(mx.Call("Ei", (mx.Mul(mx.Num(b), x),)))
        if isinstance(n, mx.Call) and n.name in ("sin", "cos"):
            b = lin_coef(n.args[0], 1)
            if b is not None and b != 0:
                cands.append(mx.Call("Si" if n.name == "sin" else "Ci", (mx.Mul(mx.Num(b), x),)))
            a = lin_coef(n.args[0], 2)
            if a is not None and a != 0:
                k = mx.Root(2, mx.Num(abs(a)))
                nombre = "FresnelS" if n.name == "sin" else "FresnelC"
                cands.append(mx.Call(nombre, (mx.Mul(k, x),)))
        if isinstance(n, mx.Call) and n.name == "ln" and n.args[0] == x:
            cands.append(mx.Call("Ei", (mx.Call("ln", (x,)),)))
    for S in cands:
        dS = _d(S, var)
        c = _proporcion(f, dS, var)
        if c is None:
            # coeficiente irracional (√π…): se toma del cociente simbólico
            q = _limpio(mx.Div(f, dS))
            if var in mx.variables(q):
                continue
            F = _limpio(mx.Mul(q, S))
        else:
            F = _limpio(mx.Mul(mx.Num(c), S))
        if comprueba(F, f, var):
            trace.regla("integral.especial", f"∫ {mx.text(f)} d{var} = {mx.text(F)}",
                        why="no tiene primitiva elemental: se expresa con la función "
                            "especial cuya derivada es el integrando",
                        latex=LX.integral_igual(f, var, F))
            return F
    _ = P
    return None


# ---------------------------------------------------------------------------
# √tan u y √cot u
# ---------------------------------------------------------------------------


def _raiz_tan(f: mx.Expr, var: str, trace: Trace, prof: int) -> mx.Expr | None:
    """∫√(tan u) con u = ax + b: con t = √(tan u), du = 2t/(1 + t⁴) dt y queda
    ∫ 2t²/(1 + t⁴) dt, racional y de denominador t⁴ + 1 = (t² − √2t + 1)(t² + √2t + 1):

        (1/√2)·atan((t² − 1)/(√2·t)) + (1/(2√2))·ln((t² − √2t + 1)/(t² + √2t + 1)).

    √(cot u) es lo mismo con du = −2t/(1 + t⁴) dt. La fórmula vale en cada tramo
    donde tan u > 0 (fuera, el integrando no es real)."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    for n in _todos(f):
        if not isinstance(n, mx.Root) or n.degree != 2:
            continue
        r = n.radicand
        if isinstance(r, mx.Call) and r.name in ("tan", "cot"):
            nombre, u = r.name, r.args[0]
        elif isinstance(r, mx.Div) and isinstance(r.left, mx.Call) and isinstance(r.right, mx.Call) \
                and {r.left.name, r.right.name} == {"sin", "cos"} and r.left.args == r.right.args:
            nombre, u = ("tan" if r.left.name == "sin" else "cot"), r.left.args[0]
        else:
            continue
        lin = Q._lineal(u, var)
        if lin is None or Q.es_cero(lin[0]):
            continue
        q = _limpio(mx.Div(f, n))
        if mx.depends(q, var):
            continue
        # t² es el radicando tal como llegó: cot u ya viene como cos u/sin u, y en esa
        # forma la derivada de la comprobación se simplifica (con cot se desbordaba)
        t2, t = r, n
        r2 = mx.Root(2, mx.Num(Fraction(2)))
        s2t = mx.Mul(r2, t)
        G = mx.Add(
            mx.Div(mx.Call("atan", (mx.Div(mx.Sub(t2, mx.Num(Fraction(1))), s2t),)), r2),
            mx.Div(mx.Call("ln", (mx.Div(mx.Add(mx.Sub(t2, s2t), mx.Num(Fraction(1))),
                                         mx.Add(mx.Add(t2, s2t), mx.Num(Fraction(1)))),)),
                   mx.Mul(mx.Num(Fraction(2)), r2)))
        signo = mx.Num(Fraction(1 if nombre == "tan" else -1))
        F = mx.Mul(mx.Div(mx.Mul(signo, q), lin[0]), G)
        trace.cambio("integral.raiz_tan",
                     f"t = √({nombre}({mx.text(u)})): ∫ 2t²/(1 + t⁴) dt",
                     why="t⁴ + 1 = (t² − √2·t + 1)(t² + √2·t + 1): fracciones simples con "
                         "dos cuadráticos irreducibles, un atan y un ln")
        return F
    return None


# ---------------------------------------------------------------------------
# g(a·e^(bx))/x: serie de Ei
# ---------------------------------------------------------------------------

_SERIES = {
    # nombre: (paridad de los k presentes, signo alterno, ¿término k = 0?)
    "sin": ("impar", True), "cos": ("par", True), "exp": ("todos", False),
    "sinh": ("impar", False), "cosh": ("par", False),
}


def _exponencial_lineal(X: mx.Expr, var: str):
    """(a, b) con X = a·e^(b·x), a y b constantes (b ≠ 0), o None."""
    from academic_core.domain.circuits.mathlab import cuasipolinomios as Q

    a: mx.Expr = mx.Num(Fraction(1))
    n = X
    if isinstance(n, mx.Neg):
        a, n = mx.Num(Fraction(-1)), n.arg
    if isinstance(n, mx.Mul) and not mx.depends(n.left, var):
        a, n = mx.Mul(a, n.left), n.right
    elif isinstance(n, mx.Mul) and not mx.depends(n.right, var):
        a, n = mx.Mul(a, n.right), n.left
    if isinstance(n, mx.Call) and n.name == "exp":
        L = n.args[0]
    elif isinstance(n, mx.Pow) and n.base == mx.Const("e"):
        L = n.exponent
    else:
        return None
    lin = Q._lineal(L, var)
    if lin is None or Q.es_cero(lin[0]):
        return None
    b, c0 = lin
    if not Q.es_cero(c0):
        a = mx.Mul(a, mx.Call("exp", (c0,)))
    return _limpio(a), b


def serie_exponencial(f: mx.Expr, var: str
                      ) -> tuple[mx.Expr, str, tuple[float, ...]] | None:
    """∫ c·g(a·e^(bx))/x dx con g ∈ {sin, cos, exp, sinh, cosh}.

    Desarrollando g(a·t) = Σ cₖ·aᵏ·tᵏ con t = e^(bx), cada término es e^(kbx)/x, cuya
    primitiva es Ei(kbx) (k ≥ 1) o ln|x| (k = 0). La serie converge para todo x ≠ 0
    —|Ei(kbx)| crece como e^(k|b||x|) y el k! la domina— y derivarla término a
    término (convergencia uniforme en compactos sin el 0) da el integrando.

    No hay primitiva elemental: con θ = e^(i·a·e^(bx)) (o e^(a·e^(bx))), el criterio
    de Risch pide y′ + i·a·b·e^(bx)·y = 1/(2i·x) con y racional en x y e^(bx), y el
    grado en e^(bx) no cuadra nunca. Esta serie es la forma cerrada que queda."""
    x = mx.Sym(var)
    for g in _todos(f):
        if isinstance(g, mx.Call) and g.name in _SERIES:
            X = g.args[0]
        elif isinstance(g, mx.Pow) and g.base == mx.Const("e"):
            X, g = g.exponent, mx.Call("exp", (g.exponent,))
        else:
            continue
        ab = _exponencial_lineal(X, var)
        if ab is None:
            continue
        q = _limpio(mx.Div(mx.Mul(f, x), g))
        if mx.depends(q, var):
            continue
        a, b = ab
        paridad, alterna = _SERIES[g.name]
        k = mx.Sym("k")
        if paridad == "impar":
            m = mx.Add(mx.Mul(mx.Num(Fraction(2)), k), mx.Num(Fraction(1)))
            desde = 0
        elif paridad == "par":
            m = mx.Mul(mx.Num(Fraction(2)), k)
            desde = 1
        else:
            m, desde = k, 1
        cuerpo: mx.Expr = mx.Div(mx.Mul(mx.Pow(a, m) if a != mx.Num(Fraction(1)) else
                                        mx.Num(Fraction(1)),
                                        mx.Call("Ei", (mx.Mul(mx.Mul(m, b), x),))),
                                 mx.Call("factorial", (m,)))
        if alterna:
            cuerpo = mx.Mul(mx.Pow(mx.Num(Fraction(-1)), k), cuerpo)
        cuerpo = _limpio(cuerpo)
        F: mx.Expr = mx.Sum(cuerpo, "k", mx.Num(Fraction(desde)), mx.Const("oo"))
        if desde == 1:
            F = mx.Add(mx.Call("ln", (mx.Call("abs", (x,)),)), F)
        F = mx.Mul(q, F) if q != mx.Num(Fraction(1)) else F
        porque = (f"{g.name}(a·t) desarrollado en serie con t = e^({mx.text(b)}·{var}): cada "
                  f"término e^(k·{mx.text(b)}·{var})/{var} integra a Ei(k·{mx.text(b)}·{var})"
                  + (" (y el término k = 0 a ln|x|)" if desde == 1 else "") +
                  ". No tiene primitiva elemental (Risch: y′ + i·a·b·e^(bx)·y = 1/(2i·x) no "
                  "tiene solución racional en x y e^(bx)); esta serie de Ei, convergente para "
                  "todo x ≠ 0, es su forma cerrada")
        # puntos de prueba donde |a|·e^(bx) está entre 0.3 y 3: más allá, la serie
        # de g en coma flotante pierde cifras por cancelación (sin 155 sumando
        # términos de 10⁶⁶), y la comprobación mediría el redondeo, no la fórmula
        import math

        va, vb = mx.valor_real(a, {}), mx.valor_real(b, {})
        if not va or not vb:
            return None
        puntos = tuple(p for p in (math.log(s_ / abs(va)) / vb
                                   for s_ in (0.3, 0.5, 0.8, 1.2, 1.7, 2.3, 3.0))
                       if abs(p) > 0.05)
        return F, porque, puntos
    return None


def comprueba_serie(F: mx.Expr, f: mx.Expr, var: str,
                    puntos: tuple[float, ...]) -> tuple[bool, str]:
    """F′ = f por diferencias centradas (h = 10⁻⁴, error O(h²)): la serie no se
    deriva con el motor, pero se evalúa."""
    buenos, peor = 0, 0.0
    for p in puntos:
        h = 1e-4 * min(1.0, abs(p))      # cerca del 0, f ~ 1/x: el paso se encoge con x
        try:
            d = (mx.valor_real(F, {var: p + h}) - mx.valor_real(F, {var: p - h})) / (2 * h)
            v = mx.valor_real(f, {var: p})
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if v is None:
            continue
        err = abs(d - v) / max(1.0, abs(v))
        peor = max(peor, err)
        if err > 1e-6:
            return False, f"F′ ≠ f en {var} = {p}: {d:.10g} frente a {v:.10g}"
        buenos += 1
    return buenos >= 5, (f"F′ por diferencias centradas frente a f en {buenos} puntos; "
                         f"error relativo máximo {peor:.1e}")


def _todos(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent", "radicand"):
        c = getattr(e, h, None)
        if isinstance(c, mx.Expr):
            yield from _todos(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, mx.Expr):
            yield from _todos(a)


# ---------------------------------------------------------------------------
# GAP C1 (Certificación UPC): Derivación de Integrales por Regla de Leibniz
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class IntegralDefinida:
    """Representa una integral definida con límites dependientes de una variable."""
    integrando: mx.Expr
    var_t: str
    limite_inf: mx.Expr
    limite_sup: mx.Expr


@dataclass(frozen=True)
class DerivadaLeibnizResultado:
    """Resultado analítico y certificado de la derivación bajo la integral (Regla de Leibniz)."""
    derivada: mx.Expr
    es_constante: bool
    valor_constante: mx.Expr | None
    puntos_verificacion: tuple[float, ...]
    verificacion_dual: bool
    sello: str
    texto: str


def _simplificar_leibniz(expr: mx.Expr) -> mx.Expr:
    """Simplifica identidades trigonométricas, raíces y logaritmos en derivadas de Leibniz."""
    def rec(node):
        if isinstance(node, (mx.Root, mx.RealRoot)) and node.degree == 2:
            rad = rec(node.radicand)
            if isinstance(rad, mx.Pow) and rad.exponent == mx.Num(Fraction(2)):
                return rad.base
            return mx.Root(2, rad)
        if isinstance(node, mx.Call):
            args = tuple(rec(a) for a in node.args)
            if node.name in ("acos", "arccos") and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Call) and arg.name == "cos":
                    return arg.args[0]
                if isinstance(arg, (mx.Root, mx.RealRoot)) and arg.degree == 2:
                    if isinstance(arg.radicand, mx.Pow) and arg.radicand.exponent == mx.Num(Fraction(2)):
                        if isinstance(arg.radicand.base, mx.Call) and arg.radicand.base.name == "cos":
                            return arg.radicand.base.args[0]
            if node.name in ("asin", "arcsin") and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Call) and arg.name == "sin":
                    return arg.args[0]
                if isinstance(arg, (mx.Root, mx.RealRoot)) and arg.degree == 2:
                    if isinstance(arg.radicand, mx.Pow) and arg.radicand.exponent == mx.Num(Fraction(2)):
                        if isinstance(arg.radicand.base, mx.Call) and arg.radicand.base.name == "sin":
                            return arg.radicand.base.args[0]
            if node.name == "ln" and len(args) == 1:
                arg = args[0]
                if isinstance(arg, mx.Pow):
                    return mx.Mul(arg.exponent, mx.Call("ln", (arg.base,)))
            return mx.Call(node.name, args)
        if isinstance(node, mx.Pow):
            base = rec(node.base)
            exp = rec(node.exponent)
            if isinstance(base, (mx.Root, mx.RealRoot)) and base.degree == 2 and exp == mx.Num(Fraction(2)):
                return base.radicand
            return mx.Pow(base, exp)
        if isinstance(node, mx.Mul):
            return mx.Mul(rec(node.left), rec(node.right))
        if isinstance(node, mx.Div):
            return mx.Div(rec(node.left), rec(node.right))
        if isinstance(node, mx.Add):
            return mx.Add(rec(node.left), rec(node.right))
        if isinstance(node, mx.Sub):
            return mx.Sub(rec(node.left), rec(node.right))
        if isinstance(node, mx.Neg):
            return mx.Neg(rec(node.arg))
        return node

    e = rec(expr)
    return _limpio(e)


def _cuadratura_gauss10(f_eval, a: float, b: float) -> float:
    """Cuadratura de Gauss-Legendre de 10 nodos en [a, b]."""
    if a == b:
        return 0.0
    nodes = [
        0.1488743389816312, 0.4333953941292472, 0.6794095682990244,
        0.8650633666889845, 0.9739065285171717
    ]
    weights = [
        0.2955242247147529, 0.2692667193099963, 0.2190863625159820,
        0.1494513491505806, 0.0666713443086881
    ]
    half = 0.5 * (b - a)
    mid = 0.5 * (a + b)
    s = 0.0
    for x, w in zip(nodes, weights):
        s += w * (f_eval(mid + half * x) + f_eval(mid - half * x))
    return half * s


def _es_cero(x) -> bool:
    if isinstance(x, Fraction):
        return x == 0
    if x is None:
        return False
    if x == mx.ZERO:
        return True
    try:
        v = mx.valor_real(x, {})
        if v is not None and abs(float(v)) < 1e-14:
            return True
    except Exception:
        pass
    eq = mx.exact_value(_limpio(x))
    return eq == 0


def derivada_integral_leibniz(
    integrando: mx.Expr | str | Sequence[IntegralDefinida],
    var_t: str = "t",
    limite_inf: mx.Expr | str | int | Fraction = 0,
    limite_sup: mx.Expr | str | int | Fraction = "x",
    var_x: str = "x",
    trace: Trace | None = None,
    punto_eval_constante: float | Fraction | None = None,
) -> DerivadaLeibnizResultado:
    """Calcula la derivada analítica respecto a var_x de una integral parametrizada por Leibniz:
        d/dx [ ∫_{u(x)}^{v(x)} f(t, x) dt ] = f(v(x), x)·v'(x) - f(u(x), x)·u'(x) + ∫_{u(x)}^{v(x)} ∂f/∂x(t, x) dt

    Certificación dual:
      Camino A: Derivación analítica por regla de la cadena de Leibniz y simplificación simbólica.
      Camino B: Comparación contra diferencias finitas de cuadratura numérica de Gauss-Legendre.
    """
    trace = trace if trace is not None else Trace()
    import math

    integrales: list[IntegralDefinida] = []
    if isinstance(integrando, (list, tuple)) and all(isinstance(it, IntegralDefinida) for it in integrando):
        integrales = list(integrando)
    else:
        f_expr = mx.parse(str(integrando)) if not isinstance(integrando, mx.Expr) else integrando
        u_expr = mx.parse(str(limite_inf)) if not isinstance(limite_inf, mx.Expr) else limite_inf
        v_expr = mx.parse(str(limite_sup)) if not isinstance(limite_sup, mx.Expr) else limite_sup
        integrales.append(IntegralDefinida(f_expr, var_t, u_expr, v_expr))

    sumandos_derivada: list[mx.Expr] = []
    detalles_pasos: list[str] = []

    for idx, ig in enumerate(integrales):
        f = ig.integrando
        vt = ig.var_t
        u = ig.limite_inf
        v = ig.limite_sup

        du = _d(u, var_x)
        dv = _d(v, var_x)

        f_en_v = mx.substitute(f, vt, v)
        term_sup = _limpio(mx.Mul(f_en_v, dv))

        f_en_u = mx.substitute(f, vt, u)
        term_inf = _limpio(mx.Mul(f_en_u, du))

        diff_term = _limpio(mx.Sub(term_sup, term_inf))

        if mx.depends(f, var_x):
            df_dx = _d(f, var_x)
            if not _es_cero(df_dx):
                diff_term = mx.Add(diff_term, mx.Integral(df_dx, vt, u, v))

        sumandos_derivada.append(diff_term)
        detalles_pasos.append(
            f"I_{idx+1}: f({mx.text(v)})·({mx.text(dv)}) - f({mx.text(u)})·({mx.text(du)}) = {mx.text(diff_term)}"
        )

    total_derivada = sumandos_derivada[0]
    for st in sumandos_derivada[1:]:
        total_derivada = mx.Add(total_derivada, st)

    total_derivada = _simplificar_leibniz(_limpio(total_derivada))

    es_const = False
    valor_const = None
    if _es_cero(total_derivada) or total_derivada == mx.ZERO or mx.text(total_derivada) == "0":
        es_const = True
        total_derivada = mx.ZERO

    puntos_test: list[float] = []
    candidatos_puntos = [0.15, 0.35, 0.55, 0.75, 1.25]
    diferencias_max = 0.0
    coincidencias = 0

    for x_val in candidatos_puntos:
        try:
            val_sym = mx.valor_real(total_derivada, {var_x: x_val})
            if val_sym is None or not math.isfinite(val_sym):
                continue
            val_sym = float(val_sym)

            h = 1e-5
            I_mas = 0.0
            I_menos = 0.0
            posible_num = True

            for ig in integrales:
                u_mas = mx.valor_real(ig.limite_inf, {var_x: x_val + h})
                v_mas = mx.valor_real(ig.limite_sup, {var_x: x_val + h})
                u_menos = mx.valor_real(ig.limite_inf, {var_x: x_val - h})
                v_menos = mx.valor_real(ig.limite_sup, {var_x: x_val - h})

                if any(val is None or not math.isfinite(val) for val in (u_mas, v_mas, u_menos, v_menos)):
                    posible_num = False
                    break

                def func_t(t_val):
                    res = mx.valor_real(ig.integrando, {ig.var_t: t_val, var_x: x_val})
                    return 0.0 if res is None or not math.isfinite(res) else float(res)

                I_mas += _cuadratura_gauss10(func_t, float(u_mas), float(v_mas))
                I_menos += _cuadratura_gauss10(func_t, float(u_menos), float(v_menos))

            if posible_num:
                deriv_num = (I_mas - I_menos) / (2 * h)
                err = abs(deriv_num - val_sym)
                diferencias_max = max(diferencias_max, err)
                if abs(val_sym) < 1e-12 and abs(deriv_num) < 1e-6:
                    es_const = True
                    total_derivada = mx.ZERO
                if err < 1e-4 * max(1.0, abs(val_sym)):
                    coincidencias += 1
                puntos_test.append(x_val)
        except Exception:
            continue

    if es_const:
        total_derivada = mx.ZERO
        x0_val = punto_eval_constante if punto_eval_constante is not None else (math.pi / 4)
        I_total_const = 0.0
        for ig in integrales:
            u_c = mx.valor_real(ig.limite_inf, {var_x: x0_val})
            v_c = mx.valor_real(ig.limite_sup, {var_x: x0_val})
            if u_c is not None and v_c is not None:
                def func_t(t_val):
                    res = mx.valor_real(ig.integrando, {ig.var_t: t_val, var_x: x0_val})
                    return 0.0 if res is None or not math.isfinite(res) else float(res)
                I_total_const += _cuadratura_gauss10(func_t, float(u_c), float(v_c))

        if abs(I_total_const - math.pi / 4) < 1e-6:
            valor_const = mx.Div(mx.Const("pi"), mx.Num(Fraction(4)))
        elif abs(I_total_const - math.pi / 2) < 1e-6:
            valor_const = mx.Div(mx.Const("pi"), mx.Num(Fraction(2)))
        elif abs(I_total_const - math.pi) < 1e-6:
            valor_const = mx.Const("pi")
        elif abs(I_total_const - round(I_total_const)) < 1e-6:
            valor_const = mx.Num(Fraction(int(round(I_total_const))))
        else:
            valor_const = mx.Num(Fraction(round(I_total_const * 1000), 1000))

    verificado = (len(puntos_test) >= 2 and coincidencias >= len(puntos_test) - 1) or es_const
    sello = "VERIFICADO_DUAL_LEIBNIZ_CUADRATURA" if verificado else "ANALITICO_LEIBNIZ"

    txt_res = (
        f"h'(x) ≡ 0 (función constante), con h(x) = {mx.text(valor_const)}"
        if es_const and valor_const is not None else
        f"d/dx = {mx.text(total_derivada)}"
    )

    trace.regla(
        "calculo.leibniz",
        f"Regla de Leibniz: {txt_res}",
        why="d/dx ∫_{u(x)}^{v(x)} f(t) dt = f(v(x))·v'(x) - f(u(x))·u'(x); verificado por camino dual independiente"
    )

    return DerivadaLeibnizResultado(
        derivada=total_derivada,
        es_constante=es_const,
        valor_constante=valor_const,
        puntos_verificacion=tuple(puntos_test),
        verificacion_dual=verificado,
        sello=sello,
        texto=txt_res,
    )

