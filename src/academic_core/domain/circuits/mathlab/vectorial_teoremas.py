# SPDX-License-Identifier: MIT
"""Green, stokes y gauss, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_teoremas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Teorema, green, stokes, gauss.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import (
    multiple_base,
    multiple_cuadratura,
    multiple_iterada_coordenadas,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.vectorial_base import (
    COORDS,
    Valor,
    _error,
    _vec,
)
from academic_core.domain.circuits.mathlab.vectorial_curvas import circulacion
from academic_core.domain.circuits.mathlab.vectorial_potencial import (
    divergencia,
    rotacional,
)
from academic_core.domain.circuits.mathlab.vectorial_superficies import (
    _superficie,
    flujo,
)
from academic_core.errors import UnsupportedError, ValidationError


@dataclass(frozen=True)
class Teorema:
    nombre: str
    lado_a: tuple[str, Valor]
    lado_b: tuple[str, Valor] | None
    coinciden: bool | None

    def texto(self) -> str:
        t = f"{self.lado_a[0]} = {self.lado_a[1].texto()}"
        if self.lado_b is not None:
            t += f"; {self.lado_b[0]} = {self.lado_b[1].texto()}"
            t += "; coinciden" if self.coinciden else "; NO coinciden"
        return t


def _compara(nombre, a, b, trace) -> Teorema:
    if b is None:
        return Teorema(nombre, a, None, None)
    ok = abs(a[1].numerico - b[1].numerico) <= 1e-7 * max(1.0, abs(a[1].numerico))
    if ok:
        trace.verificacion(f"vect.{nombre.lower()}", f"{a[0]} = {b[0]}: los dos lados coinciden",
                           why=f"{nombre} comprobado calculando las dos integrales")
    else:
        trace.aviso(f"vect.{nombre.lower()}_discrepa",
                    f"{a[0]} ≈ {a[1].numerico:.10g} pero {b[0]} ≈ {b[1].numerico:.10g}: revisa "
                    "orientación, que la frontera sea completa o las hipótesis (C¹, "
                    "singularidades dentro de la región)")
    return Teorema(nombre, a, b, ok)


def _malla(L, nombres_salida, mapa, n: int = 16):
    """Puntos (cartesianos) de la región CERRADA: rejilla con los extremos incluidos.

    ``L`` = [(var, lo, hi)] de dentro hacia fuera (límites que pueden depender de
    las variables exteriores); ``mapa`` = expresiones de x, y, z en esas variables.
    Devuelve (puntos, evalua) con ``evalua(params) -> punto`` para refinar."""
    nombres = [v for v, _, _ in L]
    lims = [(multiple_cuadratura.compilar(lo, nombres), multiple_cuadratura.compilar(hi, nombres)) for _, lo, hi in L]
    comp = [multiple_cuadratura.compilar(m, nombres) for m in mapa]
    if any(a is None or b is None for a, b in lims) or any(c is None for c in comp):
        return None, None
    v = [0.0] * len(L)
    params: list[tuple[float, ...]] = []

    def rec(k: int):
        if k < 0:
            params.append(tuple(v))
            return
        a, b = lims[k][0](v), lims[k][1](v)
        for i in range(n + 1):
            v[k] = a + (b - a) * i / n
            rec(k - 1)
    try:
        rec(len(L) - 1)
    except (ValueError, OverflowError, ZeroDivisionError, TypeError):
        return None, None

    def evalua(pt):
        w = list(pt)
        return {c: f(w) for c, f in zip(nombres_salida, comp)}

    def acota(pt):
        """El punto devuelto a la región (límites dependientes incluidos)."""
        w = list(pt)
        for k in range(len(L) - 1, -1, -1):
            a, b = lims[k][0](w), lims[k][1](w)
            lo_, hi_ = min(a, b), max(a, b)
            w[k] = min(max(w[k], lo_), hi_)
        return tuple(w)
    return params, (evalua, acota)


def _region_cerrada(region, sistema: str):
    """Rejilla de la región de Green/Gauss en cartesianas."""
    if sistema == "cartesianas":
        L = multiple_base._norm_limites(region)
        nombres = [v for v, _, _ in L]
        salida = [c for c in COORDS if c in nombres]
        return _malla(L, salida, [mx.Sym(c) for c in salida])
    cambio, _, _ = multiple_iterada_coordenadas._CAMBIOS[sistema]
    L = multiple_base._norm_limites([[multiple_iterada_coordenadas._con_alias(x, sistema) for x in item] for item in region])
    salida = list(cambio)
    return _malla(L, salida, [multiple_base.leer(cambio[c]) for c in salida])


def _superficie_cerrada(S):
    piezas = S if isinstance(S, list) else [S]
    todos = []
    for Sk in piezas:
        Sk = _superficie(Sk)
        L = multiple_base._norm_limites(Sk["limites"])
        pts, fn = _malla(L, list(COORDS), Sk["r"])
        if pts is None:
            return None
        todos.append((pts, fn))
    return todos


def _singularidades(F, trace, mallas=None) -> None:
    """F tiene que ser C¹ en la región CERRADA (o sobre la superficie): se buscan
    los ceros de cada «frontera» de F (denominadores, argumentos de ln, radicandos
    de raíces pares, cos de una tangente…) en una rejilla con los extremos
    incluidos, por cambio de signo y refinando el mínimo de |g| (un cero aislado
    como el origen de x² + y² no cambia de signo). Si se encuentra uno, el
    teorema NO se aplica y se dice dónde."""
    from academic_core.domain.circuits.mathlab import estudio as ES

    fronteras = []
    for c in F:
        for g, _ in ES._fronteras_con_tipo(c):
            if mx.variables(g) & set(COORDS) and all(mx.text(g) != mx.text(h) for h in fronteras):
                fronteras.append(g)
    if not fronteras:
        trace.hipotesis("vect.c1", "F de clase C¹", "componentes sin denominadores, "
                        "logaritmos ni raíces: C¹ en todo el espacio")
        return
    if not mallas:
        trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                        "F tiene denominadores, logaritmos o raíces y la región no se ha "
                        "podido muestrear: compruébalo a mano")
        trace.aviso("vect.c1_sin_comprobar", "no se ha podido comprobar que F sea C¹ en la "
                    "región: el teorema se aplica bajo esa hipótesis")
        return
    nombres = sorted(set(COORDS))
    for g in fronteras:
        gc = multiple_cuadratura.compilar(g, nombres)
        if gc is None:
            continue
        for pts, (evalua, acota) in mallas:
            def val(pt):
                try:
                    p = evalua(pt)
                    r = gc([p.get(c, 0.0) for c in nombres])
                except (ValueError, OverflowError, ZeroDivisionError, TypeError):
                    return 0.0
                return r if isinstance(r, float) and math.isfinite(r) else 0.0
            vals = [(abs(val(pt)), val(pt), pt) for pt in pts]
            escala = max(1.0, max(a for a, _, _ in vals))
            signos = {1 if x > 0 else -1 for a, x, _ in vals if a > 1e-12 * escala}
            peor = min(vals, key=lambda t: t[0])
            sitio = peor[2]
            singular = peor[0] <= 1e-12 * escala or len(signos) > 1
            if not singular:
                # un cero aislado: búsqueda por patrones desde los mejores puntos
                for _, _, pt in sorted(vals, key=lambda t: t[0])[:4]:
                    w, f0, paso = list(pt), abs(val(pt)), 0.25
                    for _ in range(200):
                        mejor = False
                        for k in range(len(w)):
                            for s in (paso, -paso):
                                z = list(w)
                                z[k] += s
                                z = list(acota(tuple(z)))
                                fz = abs(val(tuple(z)))
                                if fz < f0:
                                    w, f0, mejor = z, fz, True
                        if not mejor:
                            paso /= 2
                            if paso < 1e-12:
                                break
                    if f0 <= 1e-9 * escala:
                        singular, sitio = True, tuple(w)
                        break
            if singular:
                p = evalua(sitio)
                donde = ", ".join(f"{c} ≈ {p[c]:.6g}" for c in COORDS if c in p)
                trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                                f"FALLA: {mx.text(g)} se anula en ({donde}), dentro de la "
                                "región cerrada")
                raise _error("HYPOTHESIS", f"F no es C¹ en la región: {mx.text(g)} se anula en "
                             f"({donde}). El teorema no se aplica tal cual; si la singularidad "
                             "es aislada, se excluye con un entorno pequeño (región con agujero) "
                             "y se suma su contribución por separado")
    trace.hipotesis("vect.c1", "F de clase C¹ en toda la región",
                    "ningún denominador, logaritmo ni raíz de F se anula en la región cerrada "
                    "(rejilla con extremos + refinamiento del mínimo; comprobación numérica)")


def _rejillas(fabrica):
    try:
        m = fabrica()
    except (ValidationError, UnsupportedError, KeyError, IndexError, TypeError):
        return None
    if not m or any(x is None or x[0] is None for x in m):
        return None
    return m


def green(F, region, sistema: str = "cartesianas", borde=None,
          trace: Trace | None = None) -> Teorema:
    """∮_C P dx + Q dy = ∬_D (Q_x − P_y) dA (C con orientación positiva)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 2:
        raise _error("BAD_INPUT", "Green es en el plano: F = [P, Q]")
    _singularidades(F, trace, _rejillas(lambda: [_region_cerrada(region, sistema)]))
    trace.hipotesis("vect.green", "D acotada con frontera C¹ a trozos recorrida en sentido "
                    "positivo (la región a la izquierda)", "la da el enunciado")
    rot = rotacional(F, trace)[0]
    dobles = (multiple_iterada_coordenadas.iterada(rot, region, trace) if sistema == "cartesianas"
              else multiple_iterada_coordenadas.en_coordenadas(rot, sistema, region, trace))
    a = ("∬ (Q_x − P_y) dA", Valor(dobles.exacto, dobles.numerico))
    b = ("∮ F·dr", circulacion(F, borde, trace)) if borde else None
    return _compara("Green", a, b, trace)


def stokes(F, S, borde=None, trace: Trace | None = None) -> Teorema:
    """∬_S (∇×F)·dS = ∮_∂S F·dr (borde orientado con la normal: regla de la mano derecha)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "Stokes es en ℝ³: F = [P, Q, R]")
    _singularidades(F, trace, _rejillas(lambda: _superficie_cerrada(S)))
    trace.hipotesis("vect.stokes", "S orientable, borde orientado según la normal (mano "
                    "derecha)", "la normal es r_u × r_v por la orientación dada")
    rot = rotacional(F, trace)
    a = ("∬ (∇×F)·dS", flujo(rot, S, trace))
    b = ("∮ F·dr", circulacion(F, borde, trace)) if borde else None
    return _compara("Stokes", a, b, trace)


def gauss(F, region, sistema: str = "cartesianas", superficies=None,
          trace: Trace | None = None) -> Teorema:
    """∭_V ∇·F dV = ∯_∂V F·dS (normal exterior)."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "Gauss es en ℝ³: F = [P, Q, R]")
    _singularidades(F, trace, _rejillas(lambda: [_region_cerrada(region, sistema)]))
    trace.hipotesis("vect.gauss", "V acotado, frontera cerrada a trozos con normal exterior",
                    "cada tapa de la frontera tiene que ir con la normal hacia fuera")
    d = divergencia(F, trace)
    triple = (multiple_iterada_coordenadas.iterada(d, region, trace) if sistema == "cartesianas"
              else multiple_iterada_coordenadas.en_coordenadas(d, sistema, region, trace))
    a = ("∭ ∇·F dV", Valor(triple.exacto, triple.numerico))
    b = ("∯ F·dS", flujo(F, superficies, trace)) if superficies else None
    return _compara("Gauss", a, b, trace)
