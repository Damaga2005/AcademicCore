# SPDX-License-Identifier: MIT
"""Ecuaciones, generadores, suma e interseccion, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_ecuaciones.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ecuaciones_a_generadores, generadores_a_ecuaciones, SumaInterseccion, suma_interseccion, DescomposicionSuma, descomponer_en_suma.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_parser,
    mvexpr_presentacion,
)
from academic_core.domain.circuits.mathlab.espacios_base import (
    _K,
    _a_matriz,
    _error,
    _fracs,
    _no,
)
from academic_core.domain.circuits.mathlab.espacios_bases import (
    _coordenadas_crudas,
    base_de,
    rango_de,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def ecuaciones_a_generadores(ecuaciones, vars: list[str],
                             trace: Trace | None = None) -> list[list[Fraction]]:
    """Ecuaciones lineales homogéneas → base del subespacio solución."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import varias_base

    trace = trace if trace is not None else Trace()
    filas = []
    for e in ecuaciones:
        expr = mvexpr_parser.parse(str(e)) if isinstance(e, str) else e
        r = varias_base._lin(expr, set(vars))
        if r is None:
            raise _no(f"«{mvexpr_presentacion.text(expr)}» no es lineal en {', '.join(vars)}")
        if r[1] != 0:
            raise _error("NOT_SUBSPACE", f"«{mvexpr_presentacion.text(expr)}» no es homogénea: no define "
                                        "un subespacio")
        filas.append([r[0].get(v, Fraction(0)) for v in vars])
    base = L.nucleo(_a_matriz(filas), _K(), trace)
    trace.regla("espacios.ecuaciones", f"base con {len(base)} vectores",
                why="las soluciones de un sistema homogéneo son el núcleo")
    return [[Fraction(x) for x in u] for u in base]


def generadores_a_ecuaciones(gens, vars: list[str],
                             trace: Trace | None = None) -> list[expresiones_ast.Expr]:
    """Generadores → ecuaciones cartesianas (núcleo de la matriz por filas)."""
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    M = _fracs(gens)
    if len(vars) != len(M[0]):
        raise _error("BAD_INPUT", "tantas variables como dimensión ambiente")
    ecs = L.nucleo(_a_matriz(M), _K(), trace)
    salida = []
    for c in ecs:
        total: expresiones_ast.Expr = expresiones_ast.Num(Fraction(0))
        for coef, v in zip(c, vars):
            if coef != 0:
                total = expresiones_ast.Add(total, expresiones_ast.Mul(limites_pliega_tasas._num(Fraction(coef)), expresiones_ast.Sym(v)))
        salida.append(limites_pliega_tasas._limpio(total))
    trace.regla("espacios.cartesianas", f"{len(salida)} ecuaciones independientes",
                why="c·v = 0 para todo generador v: el núcleo de la matriz por filas")
    for e, c in zip(salida, ecs):
        for g in M:
            if sum(c[i] * g[i] for i in range(len(g))) != 0:
                raise _error("INTERNAL", "una ecuación no anula un generador")
    trace.verificacion("espacios.cart_sub", "cada ecuación se anula en cada generador")
    return salida


@dataclass(frozen=True)
class SumaInterseccion:
    base_suma: tuple
    base_int: tuple
    dim_f: int
    dim_g: int
    dim_suma: int
    dim_int: int
    directa: bool
    suma_total: bool

    def texto(self) -> str:
        return (f"dim F = {self.dim_f}, dim G = {self.dim_g}; "
                f"dim(F+G) = {self.dim_suma}, dim(F∩G) = {self.dim_int}"
                + ("; suma directa" if self.directa else "")
                + ("; F+G = todo el espacio" if self.suma_total else ""))


def suma_interseccion(F, G, trace: Trace | None = None) -> SumaInterseccion:
    """Bases de F+G y F∩G con Grassmann comprobado: dimF + dimG − dimI = dimS."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    F, G = _fracs(F), _fracs(G)
    if len(F[0]) != len(G[0]):
        raise _error("BAD_INPUT", "F y G tienen que vivir en el mismo ambiente")
    n = len(F[0])
    dim_f, dim_g = rango_de(F), rango_de(G)
    base_suma, dim_suma = base_de(F + G, trace)
    trace.regla("espacios.suma", f"base de F+G con {dim_suma} vectores",
                why="juntar generadores y quedarse los independientes")
    # F∩G: núcleo de [F | −G] por columnas; la parte en F da el vector común
    k, m = len(F), len(G)
    A = [[(F[j][i] if j < k else -G[j - k][i]) for j in range(k + m)] for i in range(n)]
    ker = L.nucleo(_a_matriz(A), _K(), trace)
    comunes = []
    for w in ker:
        a = [Fraction(x) for x in w[:k]]
        comunes.append([sum(a[j] * F[j][i] for j in range(k)) for i in range(n)])
    base_int, dim_int = base_de(comunes, trace) if comunes else ([], 0)
    trace.regla("espacios.interseccion", f"base de F∩G con {dim_int} vectores",
                why="F·a = G·b por el núcleo de [F|−G]; la parte en F es el vector común")
    if dim_f + dim_g - dim_int != dim_suma:
        raise _error("INTERNAL", "Grassmann no cuadra")
    for v in base_int:
        if _coordenadas_crudas(v, base_de(F)[0]) is None or \
                _coordenadas_crudas(v, base_de(G)[0]) is None:
            raise _error("INTERNAL", "un vector de F∩G no está en F o en G")
    trace.verificacion("espacios.grassmann",
                       f"{dim_f} + {dim_g} − {dim_int} = {dim_suma} (Grassmann)")
    return SumaInterseccion(tuple(tuple(u) for u in base_suma),
                            tuple(tuple(u) for u in base_int),
                            dim_f, dim_g, dim_suma, dim_int,
                            dim_int == 0, dim_suma == n)


@dataclass(frozen=True)
class DescomposicionSuma:
    directa: bool
    v_f_particular: list[Fraction]
    v_g_particular: list[Fraction]
    base_int: tuple[tuple[Fraction, ...], ...]
    parametros: tuple[str, ...]

    def texto(self) -> str:
        vf_str = "(" + ", ".join(str(x) for x in self.v_f_particular) + ")"
        vg_str = "(" + ", ".join(str(x) for x in self.v_g_particular) + ")"
        if self.directa:
            return f"Suma directa: v = v_F + v_G única con v_F = {vf_str}, v_G = {vg_str}"
        base_int_str = "⟨" + ", ".join("(" + ", ".join(str(x) for x in u) + ")" for u in self.base_int) + "⟩"
        return (f"Suma no directa (dim F∩G = {len(self.base_int)}): familia infinita de descomposiciones; "
                f"particular: v_F,0 = {vf_str}, v_G,0 = {vg_str}; "
                f"general: v_F(λ) = v_F,0 + Σ λ_k·u_k, v_G(λ) = v_G,0 - Σ λ_k·u_k con F∩G = {base_int_str}")


def descomponer_en_suma(
    v, F, G, trace: Trace | None = None
) -> DescomposicionSuma:
    """Descompone un vector v en suma de un vector en F y otro en G: v = v_F + v_G.
    - Si F ∩ G = {0} (suma directa): la descomposición es única.
    - Si dim(F ∩ G) ≥ 1: parametriza la familia continua de infinitas descomposiciones
      v_F(λ) = v_{F,0} + Σ λ_k·u_k,  v_G(λ) = v_{G,0} − Σ λ_k·u_k.
    Verifica formalmente:
    1. v_{F,0} ∈ F, v_{G,0} ∈ G.
    2. v_{F,0} + v_{G,0} = v.
    3. Cada u_k ∈ F ∩ G."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()
    F, G = _fracs(F), _fracs(G)
    v = [Fraction(str(x)) for x in v]
    dim = len(v)
    if len(F[0]) != dim or len(G[0]) != dim:
        raise _error("BAD_INPUT", "el vector y los subespacios no conviven en el mismo ambiente")

    # Verificar pertenencia a F + G
    base_sum, dim_sum = base_de(F + G, trace)
    if _coordenadas_crudas(v, base_sum) is None:
        raise _error("NOT_IN_SUBSPACE", f"el vector {v} no pertenece a F + G")

    k, m = len(F), len(G)
    K = L.cuerpo("Q")
    M_aug = [[K.de(F[j][i] if j < k else G[j - k][i]) for j in range(k + m)] + [K.de(v[i])]
             for i in range(dim)]
    esc = L.escalonar(M_aug, K, trace, columnas=k + m)

    for fila in esc.matriz[esc.rango:]:
        if not K.es_cero(fila[-1]):
            raise _error("INTERNAL", "Gauss reporta sistema incompatible para vector en F+G")

    sol = [Fraction(0)] * (k + m)
    for r, c in enumerate(esc.pivotes):
        sol[c] = Fraction(esc.matriz[r][-1])

    alpha = sol[:k]
    beta = sol[k:]

    v_f_part = [sum(alpha[j] * F[j][i] for j in range(k)) for i in range(dim)]
    v_g_part = [sum(beta[j] * G[j][i] for j in range(m)) for i in range(dim)]

    if [v_f_part[i] + v_g_part[i] for i in range(dim)] != v:
        raise _error("INTERNAL", "v_F,0 + v_G,0 ≠ v")

    base_f, _ = base_de(F, trace)
    base_g, _ = base_de(G, trace)
    if _coordenadas_crudas(v_f_part, base_f) is None or _coordenadas_crudas(v_g_part, base_g) is None:
        raise _error("INTERNAL", "v_F,0 ∉ F o v_G,0 ∉ G")

    trace.verificacion("espacios.descomp_suma_part", "v_F,0 ∈ F, v_G,0 ∈ G y v_F,0 + v_G,0 = v comprobado")

    r_sum = suma_interseccion(F, G, trace)
    if r_sum.directa:
        trace.regla("espacios.descomp_directa", "dim(F ∩ G) = 0: la descomposición v = v_F + v_G es única",
                    why="la intersección trivial garantiza unicidad por teorema de suma directa")
        return DescomposicionSuma(
            directa=True,
            v_f_particular=v_f_part,
            v_g_particular=v_g_part,
            base_int=(),
            parametros=(),
        )

    trace.regla("espacios.descomp_familia",
                f"dim(F ∩ G) = {r_sum.dim_int} ≥ 1: familia infinita de descomposiciones",
                why="no hay unicidad: cualquier múltiplo de vectores de F∩G puede sumarse a v_F y restarse a v_G")

    u0 = list(r_sum.base_int[0])
    v_f_test = [v_f_part[i] + u0[i] for i in range(dim)]
    v_g_test = [v_g_part[i] - u0[i] for i in range(dim)]
    if [v_f_test[i] + v_g_test[i] for i in range(dim)] != v or \
            _coordenadas_crudas(v_f_test, base_f) is None or \
            _coordenadas_crudas(v_g_test, base_g) is None:
        raise _error("INTERNAL", "la familia parametrizada no preserva pertenencia o suma")
    trace.verificacion("espacios.descomp_familia_inv", "v_F(λ) ∈ F, v_G(λ) ∈ G y v_F(λ) + v_G(λ) = v verificado")

    return DescomposicionSuma(
        directa=False,
        v_f_particular=v_f_part,
        v_g_particular=v_g_part,
        base_int=r_sum.base_int,
        parametros=tuple(f"λ_{i+1}" for i in range(r_sum.dim_int)),
    )
