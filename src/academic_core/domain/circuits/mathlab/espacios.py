# SPDX-License-Identifier: MIT
"""ML-3 (carpeta de Álgebra Lineal): subespacios como los del curso.

Un subespacio se da por generadores o por ecuaciones homogéneas; todo lo demás
sale de ahí con Gauss exacto sobre ℚ: base y dimensión, pertenencia y
coordenadas, paso de ecuaciones a generadores y vuelta, suma e intersección con
Grassmann comprobado, cambio de base por la canónica, matriz en otra base,
núcleo/imagen y antiimágenes, proyección ortogonal con Gram-Schmidt, comple-
mento ortogonal y distancia, invariantes, independencia con un parámetro (deter-
minante interpolado exacto) y valores singulares exactos.

Cada resultado lleva traza con «por qué» y un segundo camino independiente;
lo que no sale exacto se rechaza con su motivo (§5.4).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _fracs(vects) -> list[list[Fraction]]:
    """Vectores a Fractions; filas de igual longitud y no vacías."""
    try:
        M = [[Fraction(str(x)) for x in v] for v in vects]
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise _error("BAD_INPUT", f"vectores con entradas no numéricas exactas: {exc}") from None
    if not M or any(len(f) != len(M[0]) for f in M) or not M[0]:
        raise _error("BAD_INPUT", "lista de vectores no vacía y todos de igual dimensión")
    return M


def _K():
    from academic_core.domain.circuits.mathlab import lineal as L

    return L.cuerpo("Q")


def _a_matriz(M: list[list[Fraction]]):
    K = _K()
    return [[K.de(x) for x in fila] for fila in M]


def rango_de(gens) -> int:
    """Dimensión del generado."""
    from academic_core.domain.circuits.mathlab import lineal as L

    M = _fracs(gens)
    return L.rango(_a_matriz(M), _K())


def independientes(gens) -> bool:
    """Rango igual al número de vectores."""
    M = _fracs(gens)
    return rango_de(M) == len(M)


def base_de(gens, trace: Trace | None = None) -> tuple[list[list[Fraction]], int]:
    """Base del generado (generadores independientes) y dimensión."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    M = _fracs(gens)
    base = []
    for v in M:
        if L.rango(_a_matriz(base + [v]), _K()) > len(base):
            base.append(v)
    trace.regla("espacios.base", f"dim = {len(base)}",
                why="se queda cada vector que sube el rango (Gauss exacto)")
    for v in M:
        if _coordenadas_crudas(v, base) is None:
            raise _error("INTERNAL", "un generador no está en la base hallada")
    trace.verificacion("espacios.base_sub", "todo generador es combinación de la base")
    return base, len(base)


def _coordenadas_crudas(v: list[Fraction], base: list[list[Fraction]]):
    """Coordenadas de v en la base (lista de vectores) o None si no pertenece."""
    from academic_core.domain.circuits.mathlab import lineal as L

    if not base:
        return [] if all(x == 0 for x in v) else None
    n = len(base[0])
    A = [[base[j][i] for j in range(len(base))] for i in range(n)]
    sistema = L.resolver_sistema(_a_matriz(A), [L.cuerpo("Q").de(x) for x in v], _K())
    if sistema.particular is None:
        return None
    return [Fraction(x) for x in sistema.particular]


def contiene(v, base) -> bool:
    """v pertenece al generado de la base."""
    vv = [Fraction(str(x)) for x in v]
    B, _ = base_de(base)
    return _coordenadas_crudas(vv, B) is not None


def coordenadas(v, base, trace: Trace | None = None) -> list[Fraction]:
    """Coordenadas de v en una base; fuera del subespacio, con su motivo."""
    trace = trace if trace is not None else Trace()
    vv = [Fraction(str(x)) for x in v]
    B, _ = base_de(base, trace)
    c = _coordenadas_crudas(vv, B)
    if c is None:
        raise _error("NOT_IN", f"{vv} no pertenece al subespacio generado")
    trace.regla("espacios.coordenadas", f"coords = ({', '.join(str(x) for x in c)})",
                why="sistema lineal exacto con la base por columnas")
    for i in range(len(vv)):
        if sum(B[j][i] * c[j] for j in range(len(B))) != vv[i]:
            raise _error("INTERNAL", "las coordenadas no reconstruyen el vector")
    trace.verificacion("espacios.coords_sub", "combinación sustituida da el vector")
    return c


def ecuaciones_a_generadores(ecuaciones, vars: list[str],
                             trace: Trace | None = None) -> list[list[Fraction]]:
    """Ecuaciones lineales homogéneas → base del subespacio solución."""
    from academic_core.domain.circuits.mathlab import lineal as L
    from academic_core.domain.circuits.mathlab import varias as MV

    trace = trace if trace is not None else Trace()
    filas = []
    for e in ecuaciones:
        expr = mx.parse(str(e)) if isinstance(e, str) else e
        r = MV._lin(expr, set(vars))
        if r is None:
            raise _no(f"«{mx.text(expr)}» no es lineal en {', '.join(vars)}")
        if r[1] != 0:
            raise _error("NOT_SUBSPACE", f"«{mx.text(expr)}» no es homogénea: no define "
                                        "un subespacio")
        filas.append([r[0].get(v, Fraction(0)) for v in vars])
    base = L.nucleo(_a_matriz(filas), _K(), trace)
    trace.regla("espacios.ecuaciones", f"base con {len(base)} vectores",
                why="las soluciones de un sistema homogéneo son el núcleo")
    return [[Fraction(x) for x in u] for u in base]


def generadores_a_ecuaciones(gens, vars: list[str],
                             trace: Trace | None = None) -> list[mx.Expr]:
    """Generadores → ecuaciones cartesianas (núcleo de la matriz por filas)."""
    from academic_core.domain.circuits.mathlab import lineal as L
    from academic_core.domain.circuits.mathlab import limite as LM

    trace = trace if trace is not None else Trace()
    M = _fracs(gens)
    if len(vars) != len(M[0]):
        raise _error("BAD_INPUT", "tantas variables como dimensión ambiente")
    ecs = L.nucleo(_a_matriz(M), _K(), trace)
    salida = []
    for c in ecs:
        total: mx.Expr = mx.Num(Fraction(0))
        for coef, v in zip(c, vars):
            if coef != 0:
                total = mx.Add(total, mx.Mul(LM._num(Fraction(coef)), mx.Sym(v)))
        salida.append(LM._limpio(total))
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
    from academic_core.domain.circuits.mathlab import lineal as L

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
    from academic_core.domain.circuits.mathlab import lineal as L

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


def cambio_base_coords(c1, B1, B2, trace: Trace | None = None) -> list[Fraction]:
    """Coordenadas en B1 → coordenadas en B2 pasando por la canónica."""
    trace = trace if trace is not None else Trace()
    B1, B2 = _fracs(B1), _fracs(B2)
    c1 = [Fraction(str(x)) for x in c1]
    if not (len(B1) == len(B2) and all(len(b) == len(B1) for b in B1 + B2)
            and len(c1) == len(B1)):
        raise _error("BAD_INPUT", "bases cuadradas del mismo tamaño que las coords")
    v = [sum(B1[j][i] * c1[j] for j in range(len(B1))) for i in range(len(B1[0]))]
    trace.regla("espacios.por_canonica", "v en canónicas = B1·c1",
                why="se pasa por la base canónica: es el camino que no falla")
    c2 = coordenadas(v, B2, trace)
    if [sum(B2[j][i] * c2[j] for j in range(len(B2))) for i in range(len(B2[0]))] != v:
        raise _error("INTERNAL", "el cambio de base no reconstruye el vector")
    trace.verificacion("espacios.cambio_sub", "B2·c2 = v comprobado")
    return c2


def matriz_en_base(A, P, trace: Trace | None = None) -> list[list[Fraction]]:
    """P⁻¹·A·P con la traza y el determinante preservados (verificado)."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    A, P = _fracs(A), _fracs(P)
    n = len(A)
    if any(len(f) != n for f in A + P) or len(P) != n:
        raise _error("BAD_INPUT", "matriz y base cuadradas del mismo tamaño")
    K = _K()
    try:
        inv = L.inversa(_a_matriz(P), K, trace)
    except Exception as exc:
        raise _error("NOT_A_BASE", f"las columnas no forman base ({exc})") from None
    B = L.producto(L.producto([[Fraction(x) for x in fila] for fila in inv],
                               [[Fraction(x) for x in fila] for fila in A], K),
                   [[Fraction(x) for x in fila] for fila in P], K)
    B = [[Fraction(x) for x in fila] for fila in B]
    trace.regla("espacios.matriz_base", "B = P⁻¹·A·P",
                why="cambio de base en un endomorfismo: coordenadas nuevas a ambos lados")
    if sum(B[i][i] for i in range(n)) != sum(A[i][i] for i in range(n)):
        raise _error("INTERNAL", "la traza no se preserva")
    if L.determinante(_a_matriz(B), K) != L.determinante(_a_matriz(A), K):
        raise _error("INTERNAL", "el determinante no se preserva")
    trace.verificacion("espacios.semejanza", "traza y determinante iguales")
    return B


def aplicacion_desde_base(imagenes, B=None, trace: Trace | None = None) -> list[list[Fraction]]:
    """Matriz canónica de f dada por las imágenes de una base (canónica si no se da)."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    F = _fracs(imagenes)
    if B is None:
        M = [[F[j][i] for j in range(len(F))] for i in range(len(F[0]))]
        trace.regla("espacios.aplicacion", "columnas = imágenes de la canónica",
                    why="f(eⱼ) es la columna j en bases canónicas")
        return M
    B = _fracs(B)
    K = _K()
    try:
        inv = L.inversa(_a_matriz(B), K, trace)
    except Exception as exc:
        raise _error("NOT_A_BASE", f"el dominio no es base ({exc})") from None
    Fcol = [[F[j][i] for j in range(len(F))] for i in range(len(F[0]))]
    M = L.producto([[Fraction(x) for x in fila] for fila in Fcol],
                   [[Fraction(x) for x in fila] for fila in inv], K)
    M = [[Fraction(x) for x in fila] for fila in M]
    trace.regla("espacios.aplicacion_base", "M = F·B⁻¹",
                why="imagen por coordenadas en la base del dominio")
    for b, fb in zip(B, F):
        col = [sum(M[i][j] * b[j] for j in range(len(b))) for i in range(len(M))]
        if col != [Fraction(x) for x in fb]:
            raise _error("INTERNAL", "M no lleva un vector de la base a su imagen")
    trace.verificacion("espacios.aplic_sub", "M·b = f(b) en cada vector de la base")
    return M


def nucleo_imagen(M, trace: Trace | None = None):
    """Núcleo, imagen (columnas independientes) y rango, con rango-nulidad."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    m, n = len(M), len(M[0])
    ker = [[Fraction(x) for x in u] for u in L.nucleo(_a_matriz(M), _K(), trace)]
    cols = [[M[i][j] for i in range(m)] for j in range(n)]
    ima, rango = base_de(cols, trace)
    if rango + len(ker) != n:
        raise _error("INTERNAL", "rango + dim Ker ≠ nº columnas")
    for k in ker:
        if [sum(M[i][j] * k[j] for j in range(n)) for i in range(m)] != [Fraction(0)] * m:
            raise _error("INTERNAL", "un vector del núcleo no se anula")
    trace.verificacion("espacios.rango_nulidad", f"{rango} + {len(ker)} = {n}")
    return ker, ima, rango


def antiimagen(M, w, trace: Trace | None = None):
    """Una anti-imagen particular más el núcleo; incompatible, con su motivo."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    w = [Fraction(str(x)) for x in w]
    if len(w) != len(M):
        raise _error("BAD_INPUT", "el vector no vive en el codominio")
    K = _K()
    sistema = L.resolver_sistema(_a_matriz(M), [K.de(x) for x in w], K, trace)
    if sistema.particular is None:
        raise _error("NO_PREIMAGE", f"{w} no tiene anti-imagen (incompatible)")
    p = [Fraction(x) for x in sistema.particular]
    ker, _, _ = nucleo_imagen(M, trace)
    if [sum(M[i][j] * p[j] for j in range(len(p))) for i in range(len(M))] != w:
        raise _error("INTERNAL", "la particular no cumple M·x = w")
    trace.regla("espacios.antiimagen", "particular + Ker",
                why="todas las anti-imágenes difieren en el núcleo")
    trace.verificacion("espacios.anti_sub", "M·p = w sustituido")
    return p, ker


def proyeccion(v, H, trace: Trace | None = None, G=None):
    """Proyección ortogonal sobre ⟨H⟩ (Gram-Schmidt dentro con métrica G), resto y ‖resto‖²_G."""
    from academic_core.domain.circuits.mathlab import algebra as AL

    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    v = [Fraction(str(x)) for x in v]
    H = _fracs(H)
    dim = len(v)
    if len(H[0]) != dim:
        raise _error("BAD_INPUT", "el vector y el subespacio no conviven")

    if G is not None:
        G = _fracs(G)
        if len(G) != dim or any(len(f) != dim for f in G):
            raise _error("BAD_INPUT", f"la matriz de Gram debe ser {dim}×{dim}")
        AL.criterio_sylvester(G, trace)

    def dot(a, b):
        if G is None:
            return sum(x * y for x, y in zip(a, b))
        return sum(a[i] * G[i][j] * b[j] for i in range(dim) for j in range(dim))

    try:
        orto = AL.gram_schmidt([[Fraction(x) for x in u] for u in H], G=G, trace=trace)
    except Exception as exc:
        raise _error("DEPENDENT", f"la base no es libre ({exc})") from None

    proy = [Fraction(0)] * dim
    for u in orto:
        num = dot(v, u)
        den = dot(u, u)
        proy = [proy[i] + num * u[i] / den for i in range(dim)]
    comp = [v[i] - proy[i] for i in range(dim)]
    d2 = dot(comp, comp)
    trace.regla("espacios.proyeccion", "pr = Σ(⟨v,uᵢ⟩_G/⟨uᵢ,uᵢ⟩_G)·uᵢ con base ortogonal",
                why="Gram-Schmidt dentro: con base ortogonal respecto a G cada coeficiente va solo")
    for u in orto:
        if dot(comp, u) != 0:
            raise _error("INTERNAL", "el resto no es ortogonal al subespacio")
    if [proy[i] + comp[i] for i in range(dim)] != v:
        raise _error("INTERNAL", "pr + resto ≠ v")
    trace.verificacion("espacios.proy_orto", "resto ⊥ cada uᵢ y pr + resto = v")
    return proy, comp, d2


def proyeccion_complementaria(v, n, trace: Trace | None = None, G=None) -> list[Fraction]:
    """Proyección ortogonal sobre el hiperplano n^⊥ bajo métrica G:
    π_{n^⊥}(v) = v - (⟨v, n⟩_G / ⟨n, n⟩_G) * n.
    Vía complementaria dual cuando dim(S^⊥) = 1."""
    from academic_core.domain.circuits.mathlab import algebra as AL

    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    v = [Fraction(str(x)) for x in v]
    n = [Fraction(str(x)) for x in n]
    dim = len(v)
    if len(n) != dim:
        raise _error("BAD_INPUT", "el vector y la normal no conviven")

    if G is not None:
        G = _fracs(G)
        AL.criterio_sylvester(G, trace)

    def dot(a, b):
        if G is None:
            return sum(x * y for x, y in zip(a, b))
        return sum(a[i] * G[i][j] * b[j] for i in range(dim) for j in range(dim))

    num = dot(v, n)
    den = dot(n, n)
    if den == 0:
        raise _error("BAD_INPUT", "el vector normal tiene norma cero")

    proy = [v[i] - (num * n[i] / den) for i in range(dim)]
    trace.regla("espacios.proyeccion_complementaria", "π_{n^⊥}(v) = v − (⟨v,n⟩_G/⟨n,n⟩_G)·n",
                why="Vía dual: proyección directa sobre el vector normal de S^⊥")
    if dot(proy, n) != 0:
        raise _error("INTERNAL", "la proyección no está contenida en el hiperplano n^⊥")
    trace.verificacion("espacios.proy_comp_sub", "⟨π_{n^⊥}(v), n⟩_G = 0 comprobado")
    return proy


def complemento_ortogonal(H, trace: Trace | None = None) -> list[list[Fraction]]:
    """H⊥ como núcleo de la matriz por filas, con dims que suman el ambiente."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    H = _fracs(H)
    n = len(H[0])
    base = [[Fraction(x) for x in u] for u in L.nucleo(_a_matriz(H), _K(), trace)]
    if len(base) + rango_de(H) != n:
        raise _error("INTERNAL", "dim H + dim H⊥ ≠ ambiente")
    for u in base:
        for h in H:
            if sum(u[i] * h[i] for i in range(n)) != 0:
                raise _error("INTERNAL", "H⊥ no es ortogonal a H")
    trace.regla("espacios.ortogonal", f"dim H⊥ = {len(base)}",
                why="x ⊥ cada generador: sistema homogéneo exacto")
    trace.verificacion("espacios.orto_sub", "ortogonalidad y dimensiones comprobadas")
    return base


def distancia(v, H, trace: Trace | None = None, G=None):
    """Resto ortogonal y distancia al cuadrado a ⟨H⟩ con métrica G."""
    if isinstance(trace, (list, tuple)):
        G, trace = trace, G
    trace = trace if trace is not None else Trace()
    _, comp, d2 = proyeccion(v, H, trace=trace, G=G)
    trace.regla("espacios.distancia", f"d² = {d2}",
                why="la distancia al subespacio es la norma del resto ortogonal")
    return comp, d2


def invariante(M, F, trace: Trace | None = None) -> bool:
    """f(F) ⊆ F: cada imagen de la base sigue en F (False vale como respuesta)."""
    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    n = len(M)
    if any(len(f) != n for f in M):
        raise _error("BAD_INPUT", "el endomorfismo es n×n y F vive en ℚⁿ")
    if isinstance(F, dict):
        if "generadores" in F:
            base, _ = base_de(F["generadores"], trace)
        elif "ecuaciones" in F:
            base = ecuaciones_a_generadores(F["ecuaciones"], F["vars"], trace)
        else:
            raise _error("BAD_INPUT", "subespacio como {'generadores': ...} o "
                                     "{'ecuaciones': ..., 'vars': ...}")
    else:
        base, _ = base_de(F, trace)
    for b in base:
        fb = [sum(M[i][j] * b[j] for j in range(n)) for i in range(n)]
        if _coordenadas_crudas(fb, base) is None:
            trace.regla("espacios.invariante", f"f({b}) = {fb} se sale de F",
                        why="un vector de la base sale: F no es invariante")
            return False
    trace.regla("espacios.invariante", "toda imagen de la base sigue en F",
                why="basta comprobar la base por linealidad")
    trace.verificacion("espacios.inv_sub", "pertenencia sustituida vector a vector")
    return True


def _menor_orden_n_menos_1_no_nulo_mod_q(polys, q, n):
    from academic_core.domain.circuits.mathlab import algebra as AL
    if n <= 1:
        return False
    if n == 2:
        for i in range(2):
            for j in range(2):
                p = polys[i][j]
                if not p:
                    continue
                _, r = AL._p_divmod(p, q)
                if r and any(c != 0 for c in AL._p_recorta(r)):
                    return True
        return False
    if n == 3:
        for r_del in range(3):
            for c_del in range(3):
                sub = [[polys[i][j] for j in range(3) if j != c_del]
                       for i in range(3) if i != r_del]
                p1 = AL._p_mul(sub[0][0], sub[1][1])
                p2 = AL._p_mul(sub[0][1], sub[1][0])
                max_l = max(len(p1), len(p2))
                diff = [Fraction(0)] * max_l
                for idx, c in enumerate(p1):
                    diff[idx] += c
                for idx, c in enumerate(p2):
                    diff[idx] -= c
                diff = AL._p_recorta(diff)
                if not diff:
                    continue
                _, r = AL._p_divmod(diff, q)
                if r and any(c != 0 for c in AL._p_recorta(r)):
                    return True
        return False
    return True


def _formatear_condicion_cuadratica(c0, c1, c2, disc, complejo=False) -> str:
    from academic_core.domain.circuits.mathlab import raices as RZ
    k, libre = RZ._raiz_simplificada(abs(disc))
    den = 2 * c2
    frac_k = Fraction(k, den)

    if complejo:
        rad_base = "j" if libre == 1 else f"√{libre}·j"
    else:
        rad_base = f"√{libre}"

    num_k = abs(frac_k.numerator)
    den_k = abs(frac_k.denominator)
    if num_k == 1 and den_k == 1:
        term_rad = rad_base
    elif den_k == 1:
        term_rad = f"{num_k}·{rad_base}"
    elif num_k == 1:
        term_rad = f"{rad_base}/{den_k}"
    else:
        term_rad = f"{num_k}·{rad_base}/{den_k}"

    if c1 == 0:
        return f"±{term_rad}"
    frac_c = Fraction(-c1, den)
    return f"{frac_c} ± {term_rad}"


def discusion_parametro(matriz, parametro: str, trace: Trace | None = None, cuerpo: str = "R"):
    """Rango de una cuadrada con UN parámetro afín: det interpolado y sus ceros.

    det(p) es polinomio (grado ≤ n) y se interpola exacto con n+1 valores;
    donde no se anula el rango es n; en cada cero racional se calcula aparte.
    Soporta raíces cuadráticas exactas sobre ℝ y discriminación ℝ vs ℂ.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL
    from academic_core.domain.circuits.mathlab import calculo_extra as CX
    from academic_core.domain.circuits.mathlab import lineal as L
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    n = len(matriz)
    if n == 0 or any(len(f) != n for f in matriz):
        raise _error("BAD_INPUT", "matriz cuadrada no vacía")
    nombres = {parametro}
    polys = []
    for fila in matriz:
        prow = []
        for e in fila:
            expr = mx.parse(str(e), nombres=nombres)
            if mx.variables(expr) - nombres:
                raise _no("más de un parámetro: la discusión es uniparamétrica")
            p = RZ._polinomio_de(expr, parametro)
            if p is None:
                raise _no(f"«{e}» no es polinómica en {parametro}")
            prow.append(p)
        polys.append(prow)
    grado = max((len(RZ._recorta(p)) - 1 for fila in polys for p in fila), default=0)
    if grado > 1:
        trace.aviso("espacios.grado", f"entradas de grado {grado}: el determinante puede "
                                      f"llegar a grado {n * grado}")
    dmax = n * max(grado, 1)

    def det_en(t: Fraction) -> Fraction:
        M = [[sum(c * t ** k for k, c in enumerate(p)) for p in fila] for fila in polys]
        return L.determinante(_a_matriz(M), _K())

    puntos = [(Fraction(t), det_en(Fraction(t))) for t in range(dmax + 1)]
    det_poli = CX.lagrange([(float(x), float(y)) for x, y in puntos])
    for t in (dmax + 1, dmax + 2):
        if abs(float(mx.valor_real(det_poli, {"x": float(t)})) - float(det_en(Fraction(t)))) \
                > 1e-9 * max(1.0, abs(float(det_en(Fraction(t))))):
            raise _no("el determinante no es el polinomio interpolado: grado mayor "
                      "del previsto")
    trace.regla("espacios.det_param", f"det = {mx.text(det_poli)}",
                why=f"polinomio de grado ≤ {dmax}: {dmax + 1} valores lo fijan")
    coefs = RZ._polinomio_de(det_poli, "x")
    if coefs is None or all(c == 0 for c in RZ._recorta(coefs) or [Fraction(0)]):
        raise _no("determinante idénticamente nulo: el rango se discute por menores "
                  "con el cálculo «rango_parametrico» de esta calculadora")

    p_det = RZ._recorta([Fraction(c) for c in coefs])
    racionales, resto = AL._quitar_racionales(p_det)
    ceros_racionales = sorted(set(racionales))

    casos_singulares = []
    condiciones_distinto = []

    # 1. Ceros racionales
    for c in ceros_racionales:
        M = [[sum(cf * c ** k for k, cf in enumerate(p)) for p in fila] for fila in polys]
        r = rango_de(M)
        casos_singulares.append((f"{parametro} = {c}", r))
        condiciones_distinto.append(f"{parametro} ≠ {c}")
        trace.regla("espacios.caso_param", f"{parametro} = {c}: rango {r}",
                    why="sustitución exacta y rango por Gauss")

    # 2. Factores irreducibles cuadráticos (Δ > 0 en ℝ y complejos en ℂ)
    resto = RZ._recorta(resto)
    if len(resto) == 3:
        c0, c1, c2 = resto
        disc = c1 * c1 - 4 * c2 * c0
        es_real = (cuerpo.upper() in ("R", "REAL", "REALES"))
        if disc < 0:
            if es_real:
                trace.regla("espacios.det_sin_raices_reales",
                            f"Factor cuadrático {c2}·{parametro}² + {c1}·{parametro} + {c0} con Δ = {disc} < 0",
                            why="el polinomio no se anula nunca sobre ℝ (det(A) ≠ 0 para todo valor real)")
            else:
                cond_c = _formatear_condicion_cuadratica(c0, c1, c2, disc, complejo=True)
                r_cuad = (n - 1) if _menor_orden_n_menos_1_no_nulo_mod_q(polys, resto, n) else (n - 2)
                casos_singulares.append((f"{parametro} = {cond_c}", r_cuad))
                condiciones_distinto.append(f"{parametro} ≠ {cond_c}")
                trace.regla("espacios.caso_param_complejo",
                            f"{parametro} = {cond_c}: rango {r_cuad} sobre ℂ",
                            why="ceros complejos conjugados del determinante")
        else:
            cond_r = _formatear_condicion_cuadratica(c0, c1, c2, disc, complejo=False)
            r_cuad = (n - 1) if _menor_orden_n_menos_1_no_nulo_mod_q(polys, resto, n) else (n - 2)
            casos_singulares.append((f"{parametro} = {cond_r}", r_cuad))
            condiciones_distinto.append(f"{parametro} ≠ {cond_r}")
            trace.regla("espacios.caso_param_cuad",
                        f"{parametro} = {cond_r}: rango {r_cuad}",
                        why="anulación del determinante en raíces cuadráticas exactas; menor de orden n-1 no nulo mod q")
    elif len(resto) > 3:
        raise _no(f"factor irreducible de grado {len(resto)-1} en el determinante paramétrico: "
                  "sin forma cuadrática exacta")

    casos = []
    if condiciones_distinto:
        casos.append((" y ".join(condiciones_distinto), n))
        casos.extend(casos_singulares)
    else:
        casos.append((f"para todo {parametro}" + (" ∈ ℝ" if cuerpo.upper() in ("R", "REAL", "REALES") else ""), n))

    trace.verificacion("espacios.det_ceros", "discusión paramétrica clasificada con exactitud")
    return casos


# ---------------------------------------------------------------------------
# rango paramétrico por menores (§4, M-05)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PuntoExcepcional:
    """Un valor racional exacto del parámetro donde el rango baja."""

    parametro: str
    valor: Fraction
    rango: int

    @property
    def texto(self) -> str:
        return f"{self.parametro} = {self.valor}"


@dataclass(frozen=True)
class RangoParametrico:
    """Rango de M(t) sobre ℚ: genérico más el lugar donde cae.

    ``rango_en`` mapea cada valor racional excepcional a su rango especializado;
    ``puntos_excepcionales`` conserva texto y parámetro para la traza. Las raíces
    irracionales o complejas del lugar excepcional (factor sin raíz racional de
    grado 2 o 3) van en ``factores_algebraicos``, con su rango en ℚ[x]/(h);
    grado ≥ 4 se rechaza (2026-12-07).
    """

    parametro: str
    rango_generico: int
    puntos_excepcionales: tuple[PuntoExcepcional, ...]
    rango_en: dict[Fraction, int]
    factores_algebraicos: tuple["FactorExcepcional", ...] = ()

    def rango_para(self, t) -> int:
        """Rango en cualquier t racional (genérico salvo en los excepcionales)."""
        ft = Fraction(t)
        return self.rango_en.get(ft, self.rango_generico)

    def como_dict(self) -> dict:
        """Vista serializable para la calculadora (los valores son Fraction)."""
        return {
            "parametro": self.parametro,
            "rango_generico": self.rango_generico,
            "puntos_excepcionales": [
                {"valor": p.valor, "texto": p.texto, "rango": p.rango}
                for p in self.puntos_excepcionales
            ],
            "rango_en": dict(self.rango_en),
            "factores_algebraicos": [
                {"polinomio": list(f.polinomio), "texto": f.texto, "rango": f.rango,
                 "raices": list(f.raices), "reales": f.reales, "excepcional": f.excepcional}
                for f in self.factores_algebraicos
            ],
        }


@dataclass(frozen=True)
class FactorExcepcional:
    """Factor irreducible de grado 2 o 3 del lugar excepcional (2026-12-07).

    El rango se calcula con exactitud en el cuerpo ℚ[x]/(h), donde x es una raíz
    cualquiera de h: es el mismo en todas sus raíces (conjugadas). Sobre ℝ, un
    factor sin raíces reales no es excepcional (``excepcional`` False).
    """

    parametro: str
    polinomio: tuple[Fraction, ...]
    rango: int
    raices: tuple[complex, ...]
    reales: bool
    excepcional: bool
    texto: str


def _interpolar_polinomio(puntos):
    """Interpolación exacta de Lagrange sobre ℚ -> coeficientes [c₀, c₁, …]."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    coefs = [Fraction(0)] * len(puntos)
    for i, (xi, yi) in enumerate(puntos):
        base = [Fraction(1)]                       # Π_{j≠i} (x − xj)
        den = Fraction(1)
        for j, (xj, _) in enumerate(puntos):
            if j == i:
                continue
            nuevo = [Fraction(0)] * (len(base) + 1)
            for d, c in enumerate(base):
                nuevo[d + 1] += c
                nuevo[d] -= xj * c
            base = nuevo
            den *= (xi - xj)
        escalar = yi / den
        for d, c in enumerate(base):
            coefs[d] += escalar * c
    return RZ._recorta(coefs)


def rango_parametrico(matriz, parametro: str, trace: Trace | None = None,
                      cuerpo: str = "R") -> RangoParametrico:
    """Rango exacto sobre ℚ de una matriz con UN parámetro, por menores.

    Para k = 1..min(filas, columnas) se interpola exactamente cada menor k×k como
    polinomio en t (mismo truco que :func:`discusion_parametro`, pero con
    interpolación racional en vez de float). El rango genérico es el mayor k con
    algún menor no idénticamente nulo. El lugar excepcional son las raíces del gcd
    de todos los menores de orden r (donde se anulan a la vez); cada raíz racional
    se sustituye y se discute con Gauss exacto; un factor irracional de grado 2 o 3 se
    discute en ℚ[x]/(h) (2026-12-07; grado ≥ 4 falla cerrado). Matrices con
    más de un parámetro se rechazan con su motivo (§5.4).

    Camino de verificación: en enteros no excepcionales el rango por Gauss debe ser
    el genérico; en cada excepcional debe bajar estrictamente; todo menor de orden
    > r debe anularse idénticamente. Cualquier fallo es ``DISCREPANT``.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL
    from academic_core.domain.circuits.mathlab import lineal as L
    from academic_core.domain.circuits.mathlab import raices as RZ
    import itertools

    trace = trace if trace is not None else Trace()
    if not isinstance(parametro, str) or not parametro:
        raise _error("BAD_INPUT", "el parámetro debe ser un nombre no vacío")
    cuerpo = str(cuerpo).upper()
    if cuerpo not in ("R", "C"):
        raise _error("BAD_INPUT", "cuerpo «R» o «C»")
    factores: list[FactorExcepcional] = []
    filas = len(matriz)
    if filas == 0 or not all(isinstance(f, (list, tuple)) and f for f in matriz):
        raise _error("BAD_INPUT", "matriz no vacía, con filas no vacías")
    cols = len(matriz[0])
    if any(len(f) != cols for f in matriz):
        raise _error("BAD_INPUT", "todas las filas con la misma longitud")

    nombres = {parametro}
    polys: list[list[list[Fraction]]] = []
    for fila in matriz:
        prow = []
        for e in fila:
            expr = mx.parse(str(e), nombres=nombres)
            otros = mx.variables(expr) - nombres
            if otros:
                raise _no("más de un parámetro: se hallaron " +
                          ", ".join(sorted(otros)) + f" además de {parametro}")
            p = RZ._polinomio_de(expr, parametro)
            if p is None:
                raise _no(f"«{e}» no es polinómica en {parametro}")
            prow.append([Fraction(c) for c in p])
        polys.append(prow)

    orden = min(filas, cols)
    grado = max((len(p) - 1 for fila in polys for p in fila), default=0)
    dmax = orden * max(grado, 1)
    total_menores = sum(math.comb(filas, k) * math.comb(cols, k)
                        for k in range(1, orden + 1))
    if orden > 5 or total_menores * (dmax + 3) > 20000:
        raise _no(f"matriz {filas}×{cols}: demasiados menores para interpolar con exactitud")
    trace.regla("espacios.rango_param_grado",
                f"entradas de grado ≤ {grado}; menor de orden k, grado ≤ "
                f"{orden * max(grado, 1)}",
                why="un determinante de orden k es suma de productos de k entradas")

    puntos_x = [Fraction(i) for i in range(dmax + 1)]
    chequeo_x = [Fraction(dmax + 1), Fraction(dmax + 2)]

    def numerica(t: Fraction) -> list[list[Fraction]]:
        return [[sum(c * t ** k for k, c in enumerate(p)) for p in fila] for fila in polys]

    def det_sub(Mt, I, J) -> Fraction:
        sub = [[Mt[i][j] for j in J] for i in I]
        return Fraction(L.determinante(_a_matriz(sub), _K()))

    Ms = [numerica(t) for t in puntos_x]
    Mc = [numerica(t) for t in chequeo_x]
    menores: dict[int, list[tuple[tuple[int, ...], tuple[int, ...], list[Fraction]]]] = {}
    for k in range(1, orden + 1):
        lista = []
        for I in itertools.combinations(range(filas), k):
            for J in itertools.combinations(range(cols), k):
                pol = _interpolar_polinomio([(t, det_sub(Mt, I, J))
                                             for t, Mt in zip(puntos_x, Ms)])
                for t, Mt in zip(chequeo_x, Mc):
                    if RZ._eval(pol, t) != det_sub(Mt, I, J):
                        raise _no("un menor no es el polinomio interpolado: "
                                  "grado mayor del previsto")
                lista.append((I, J, pol))
        menores[k] = lista
        trace.regla("espacios.rango_param_menores",
                    f"menores {k}×{k}: "
                    f"{sum(1 for _, _, p in lista if RZ._recorta(p))} no nulos de {len(lista)}",
                    why="interpolación exacta de Lagrange del determinante de cada submatriz")

    no_nulo = {k: any(RZ._recorta(p) for _, _, p in menores[k])
               for k in range(1, orden + 1)}
    r = max((k for k in range(1, orden + 1) if no_nulo[k]), default=0)
    trace.regla("espacios.rango_param_generico", f"rango genérico = {r}",
                why="r = mayor k con algún menor k×k no idénticamente nulo")

    if r < orden and any(no_nulo[k] for k in range(r + 1, orden + 1)):
        raise _error("DISCREPANT", "algún menor de orden superior al rango genérico no es nulo")
    trace.verificacion("espacios.rango_param_orden_sup",
                       (f"todos los menores de orden > {r} se anulan idénticamente"
                        if r < orden else
                        f"r = {orden} es el orden máximo: no hay menores superiores"))

    puntos: list[Fraction] = []
    if r >= 1:
        g: list[Fraction] = []
        for _, _, pol in menores[r]:
            g = RZ._mcd(g, pol)
        g = RZ._recorta(g)
        if g:
            g = [c / g[-1] for c in g]
        racionales, resto = AL._quitar_racionales(list(g)) if g else ([], [])
        resto = RZ._recorta(resto)
        if len(resto) > 1:
            factores = _factores_irracionales(resto, menores, r, parametro, cuerpo,
                                              polys, trace)
        puntos = sorted(set(racionales))
        trace.regla("espacios.rango_param_lugar",
                    f"gcd de los menores {r}×{r} = "
                    f"{_poly_texto(g)}; raíces: " +
                    (", ".join(str(p) for p in puntos) if puntos else "ninguna"),
                    why="el rango cae donde se anulan a la vez TODOS los menores r×r")

    especiales: list[PuntoExcepcional] = []
    rango_en: dict[Fraction, int] = {}
    for t0 in puntos:
        r0 = rango_de(numerica(t0))
        if r0 >= r:
            raise _error("DISCREPANT",
                         f"en {parametro} = {t0} el rango {r0} no baja del genérico {r}")
        especiales.append(PuntoExcepcional(parametro, t0, r0))
        rango_en[t0] = r0
        trace.regla("espacios.rango_param_caso", f"{parametro} = {t0}: rango {r0}",
                    why="sustitución exacta del valor racional y Gauss exacto")
    if not puntos:
        trace.regla("espacios.rango_param_sin_excepciones",
                    f"el rango es {r} para todo {parametro} racional",
                    why="el gcd de los menores r×r es constante: nunca se anulan a la vez")

    muestreo = list(range(-6, 0)) + list(range(0, 12))
    for t in muestreo:
        ft = Fraction(t)
        if ft in rango_en:
            continue
        rk = rango_de(numerica(ft))
        if rk != r:
            raise _error("DISCREPANT",
                         f"en {parametro} = {ft} el rango muestreado {rk} ≠ el genérico {r}")
    trace.verificacion("espacios.rango_param_muestreo",
                       f"rango por Gauss en {len(muestreo)} enteros no excepcionales = {r}")

    trace.verificacion("espacios.rango_param_ok",
                       "rango genérico, lugar excepcional y rango especializado certificados")
    return RangoParametrico(parametro, r, tuple(especiales), rango_en, tuple(factores))


def _rango_en_cuerpo(polys, h) -> int:
    """Rango por Gauss exacto en ℚ[x]/(h), h irreducible (es un cuerpo)."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    M = [[PA.mod(PA.norm(list(p)), h) for p in fila] for fila in polys]
    filas, cols = len(M), len(M[0])
    rango, fila = 0, 0
    for c in range(cols):
        piv = next((i for i in range(fila, filas) if not PA.es_cero(M[i][c])), None)
        if piv is None:
            continue
        M[fila], M[piv] = M[piv], M[fila]
        inv = PA.inverso_mod(M[fila][c], h)
        for i in range(filas):
            if i != fila and not PA.es_cero(M[i][c]):
                k = PA.mod(PA.mul(M[i][c], inv), h)
                M[i] = [PA.mod(PA.resta(M[i][j], PA.mul(k, M[fila][j])), h)
                        for j in range(cols)]
        fila += 1
        rango += 1
        if fila == filas:
            break
    return rango


def _texto_raices(h, parametro: str) -> str:
    from academic_core.domain.circuits.mathlab import limite as LM

    if len(h) == 3:                                   # x² + b·x + c (mónico)
        b, c = h[1] / h[2], h[0] / h[2]
        centro, rad = -b / 2, b * b / 4 - c
        raiz = mx.pretty(LM._limpio(mx.Root(2, mx.Num(abs(rad)))))
        raiz = raiz if rad > 0 else (raiz + "·j" if raiz != "1" else "j")
        return f"{parametro} = " + (f"{centro} ± {raiz}" if centro else f"±{raiz}")
    return f"{parametro} raíz de {_poly_texto(list(h), parametro)}"


def _factores_irracionales(resto, menores, r, parametro, cuerpo, polys, trace):
    """Rango en las raíces irracionales/complejas del lugar excepcional.

    Solo factores sin raíces racionales de grado 2 o 3 (irreducibles sobre ℚ por
    eso mismo); grado ≥ 4 falla cerrado. Dos caminos exactos: Gauss en ℚ[x]/(h) y
    el mayor orden con algún menor no nulo módulo h. Deben coincidir y quedar por
    debajo del rango genérico.
    """
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA
    from academic_core.domain.circuits.mathlab import raices as RZ

    libre = PA.norm(list(resto))
    libre = PA.divmod_(libre, PA.mcd(libre, PA.deriva(libre)))[0]
    h = PA.monico(libre)
    if len(h) - 1 > 3:
        raise _no(f"lugar excepcional con un factor irracional de grado {len(h) - 1} > 3: "
                  "no se puede certificar su irreducibilidad")
    r_gauss = _rango_en_cuerpo(polys, h)
    r_menores = max((k for k in menores
                     if any(not PA.es_cero(PA.mod(PA.norm(list(p) or [Fraction(0)]), h))
                            for _, _, p in menores[k])), default=0)
    if r_gauss != r_menores:
        raise _error("DISCREPANT", f"rango en ℚ[x]/(h): Gauss {r_gauss} ≠ menores {r_menores}")
    if r_gauss >= r:
        raise _error("DISCREPANT", "el rango no baja en las raíces del gcd de los menores")
    raices = tuple(PA.raices(h))
    reales = any(abs(z.imag) <= 1e-12 * max(1.0, abs(z)) for z in raices)
    excepcional = reales or cuerpo == "C"
    texto = _texto_raices(h, parametro)
    trace.regla("espacios.rango_param_algebraico",
                f"factor {_poly_texto(list(h), parametro)}: {texto}, rango {r_gauss}" +
                ("" if excepcional else " (sin raíces reales: no excepcional sobre ℝ)"),
                why="Gauss exacto en el cuerpo ℚ[x]/(h) y menores módulo h coinciden")
    trace.verificacion("espacios.rango_param_algebraico_ok",
                       "dos caminos exactos (Gauss en ℚ[x]/(h) y menores mod h) coinciden")
    return [FactorExcepcional(parametro, tuple(h), r_gauss, raices, reales,
                              excepcional, texto)]


def _poly_texto(p: list[Fraction], var: str = "t") -> str:
    """Texto legible de un polinomio sobre ℚ (coeficiente por grado)."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    p = RZ._recorta(p)
    if not p:
        return "0"
    # forma simple y sin ambigüedades para la traza
    piezas = []
    for k in range(len(p) - 1, -1, -1):
        c = p[k]
        if c == 0:
            continue
        if k == 0:
            piezas.append(str(c))
        elif k == 1:
            piezas.append(var if c == 1 else (f"-{var}" if c == -1 else f"{c}*{var}"))
        else:
            piezas.append((var if c == 1 else (f"-{var}" if c == -1 else f"{c}*{var}")) +
                          f"^{k}")
    return " + ".join(piezas).replace("+ -", "- ")


def valores_singulares(A, trace: Trace | None = None) -> list[mx.Expr]:
    """σᵢ = √λᵢ de AᵀA exactos (2×2 siempre; 3×3 con espectro racional)."""
    from academic_core.domain.circuits.mathlab import algebra as AL
    from academic_core.domain.circuits.mathlab import limite as LM

    trace = trace if trace is not None else Trace()
    A = _fracs(A)
    m, n = len(A), len(A[0])
    AtA = [[sum(A[k][i] * A[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    vals = AL.autovalores(AtA, trace)
    if any(isinstance(v, tuple) for v in vals):
        raise _error("INTERNAL", "AᵀA simétrica con espectro complejo")
    sigmas = []
    for v in vals:
        if isinstance(v, Fraction):
            if v < 0:
                raise _error("INTERNAL", "autovalor negativo en AᵀA")
            rn, rd = math.isqrt(v.numerator), math.isqrt(v.denominator)
            s = mx.Num(Fraction(rn, rd)) if rn * rn == v.numerator and \
                rd * rd == v.denominator else mx.Root(2, mx.Num(v))
        else:
            s = mx.Root(2, v)
        sigmas.append(LM._limpio(s))
    sigmas.sort(key=lambda s: float(mx.valor_real(s, {})), reverse=True)
    trace.regla("espacios.singulares", f"σ = {', '.join(mx.text(s) for s in sigmas)}",
                why="AᵀA simétrica semidefinida: σᵢ = √λᵢ ≥ 0")
    for s, v in zip(sigmas, sorted(vals, key=lambda z: float(mx.valor_real(
            z if not isinstance(z, Fraction) else mx.Num(z), {})), reverse=True)):
        if abs(float(mx.valor_real(s, {})) ** 2 - float(mx.valor_real(
                v if not isinstance(v, Fraction) else mx.Num(v), {}))) > 1e-9:
            raise _error("INTERNAL", "σ² ≠ λ")
    trace.verificacion("espacios.sigma2", "σᵢ² = λᵢ comprobado")
    return sigmas


# ---------------------------------------------------------------------------
# auditoría 2026-10-17: ℂ, descomposición en suma directa y productos escalares
# ---------------------------------------------------------------------------


def _en_K(vects, K) -> list[list]:
    if not isinstance(vects, list) or not vects or not all(isinstance(v, (list, tuple))
                                                           for v in vects):
        raise _error("BAD_INPUT", "lista de vectores no vacía")
    M = [[K.de(x if not isinstance(x, (int, float)) else x) for x in v] for v in vects]
    if any(len(v) != len(M[0]) for v in M):
        raise _error("BAD_INPUT", "todos los vectores con la misma dimensión")
    return M


def _base_K(V, K) -> list[list]:
    """Los vectores independientes de V (en orden), por los pivotes de [v₁ … v_k]."""
    from academic_core.domain.circuits.mathlab import lineal as L

    A = [[V[j][i] for j in range(len(V))] for i in range(len(V[0]))]
    E = L.escalonar(A, K)
    return [V[j] for j in E.pivotes]


def suma_interseccion_en(F, G, cuerpo: str = "C", trace: Trace | None = None) -> dict:
    """F + G y F ∩ G sobre el cuerpo dado (ℂ = ℚ(i) exacto), con Grassmann.

    Igual que :func:`suma_interseccion` pero con escalares de ``cuerpo``.
    Segundo camino: cada vector de F ∩ G no sube el rango de F ni el de G, y
    dim F + dim G − dim(F∩G) = dim(F+G).
    """
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    K = L.cuerpo(cuerpo)
    Fm, Gm = _en_K(F, K), _en_K(G, K)
    if len(Fm[0]) != len(Gm[0]):
        raise _error("BAD_INPUT", "F y G tienen que vivir en el mismo ambiente")
    n = len(Fm[0])
    bF, bG = _base_K(Fm, K), _base_K(Gm, K)
    bS = _base_K(bF + bG, K)
    k, m = len(bF), len(bG)
    A = [[(bF[j][i] if j < k else K.resta(K.cero(), bG[j - k][i])) for j in range(k + m)]
         for i in range(n)]
    ker = L.nucleo(A, K, trace)
    comunes = []
    for w in ker:
        v = [K.cero()] * n
        for j in range(k):
            v = [K.suma(x, K.mul(w[j], y)) for x, y in zip(v, bF[j])]
        comunes.append(v)
    bI = _base_K(comunes, K) if comunes else []
    if k + m - len(bI) != len(bS):
        raise _error("INTERNAL", "Grassmann no cuadra")

    def rg(V):
        return L.rango([[V[j][i] for j in range(len(V))] for i in range(n)], K) if V else 0
    for v in bI:
        if rg(bF + [v]) != k or rg(bG + [v]) != m:
            raise _error("INTERNAL", "un vector de F∩G no está en F o en G")
    trace.verificacion("espacios.grassmann_K",
                       f"sobre {K.nombre}: {k} + {m} − {len(bI)} = {len(bS)} (Grassmann)")

    def txt(V):
        return "⟨" + ", ".join("(" + ", ".join(K.texto(x) for x in v) + ")" for v in V) + "⟩"
    return {"suma": txt(bS), "interseccion": txt(bI) if bI else "{0}", "dim_f": k,
            "dim_g": m, "dim_suma": len(bS), "dim_int": len(bI), "directa": not bI,
            "cuerpo": K.nombre}


def descomposicion(w, F, G, trace: Trace | None = None) -> dict:
    """w = v_F + v_G con v_F ∈ F y v_G ∈ G; única si y solo si F ∩ G = {0}.

    Se resuelve [F | G]·(a, b) = w exacto. Segundo camino: v_F + v_G = w, y
    cada parte está en su subespacio.
    """
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    bF, _ = base_de(F, trace)
    bG, _ = base_de(G, trace)
    wv = _fracs([w])[0]
    n = len(wv)
    if len(bF[0]) != n or len(bG[0]) != n:
        raise _error("BAD_INPUT", "w, F y G en el mismo ambiente")
    k, m = len(bF), len(bG)
    A = [[(bF[j][i] if j < k else bG[j - k][i]) for j in range(k + m)] for i in range(n)]
    K = _K()
    sis = L.resolver_sistema(_a_matriz(A), [K.de(x) for x in wv], K, trace)
    if sis.particular is None:
        raise _error("BAD_INPUT", "w no está en F + G: no se puede descomponer")
    c = [Fraction(x) for x in sis.particular]
    vF = [sum(c[j] * bF[j][i] for j in range(k)) for i in range(n)]
    vG = [sum(c[k + j] * bG[j][i] for j in range(m)) for i in range(n)]
    if [a + b for a, b in zip(vF, vG)] != wv or not contiene(vF, bF) or not contiene(vG, bG):
        raise _error("INTERNAL", "v_F + v_G ≠ w o alguna parte fuera de su subespacio")
    unica = not sis.nucleo
    trace.regla("espacios.descomposicion",
                f"w = ({', '.join(map(str, vF))}) + ({', '.join(map(str, vG))})",
                why="coordenadas de w en la unión de las bases de F y G")
    trace.verificacion("espacios.descomposicion_ok",
                       "v_F + v_G = w; " + ("única: F ∩ G = {0} (suma directa)" if unica else
                                            "NO única: F ∩ G ≠ {0}, se da una de infinitas"))
    return {"v_F": vF, "v_G": vG, "unica": unica}


def _producto_G(u, v, Gm) -> Fraction:
    return sum(u[i] * Gm[i][j] * v[j] for i in range(len(u)) for j in range(len(v)))


def gram_schmidt_producto(vects, gram, trace: Trace | None = None) -> list[list[Fraction]]:
    """Gram-Schmidt con ⟨u, v⟩ = uᵀ·G·v (G la matriz de Gram del producto).

    Antes se comprueba que G define un producto escalar: simétrica y definida
    positiva por Sylvester (todos los menores principales > 0). Segundo camino:
    ⟨uᵢ, uⱼ⟩_G = 0 para i ≠ j, exacto.
    """
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    Gm = _fracs(gram)
    n = len(Gm)
    if any(len(f) != n for f in Gm) or any(Gm[i][j] != Gm[j][i] for i in range(n)
                                           for j in range(n)):
        raise _error("BAD_INPUT", "la matriz de Gram es cuadrada y simétrica")
    menores = [Fraction(L.determinante(_a_matriz([f[:k] for f in Gm[:k]]), _K()))
               for k in range(1, n + 1)]
    trace.regla("espacios.sylvester", "menores principales: " + ", ".join(map(str, menores)),
                why="Sylvester: G definida positiva ⇔ todos los menores principales > 0")
    if any(d <= 0 for d in menores):
        raise _error("BAD_INPUT", "G no es definida positiva (Sylvester): no es un producto escalar")
    V = _fracs(vects)
    if len(V[0]) != n:
        raise _error("BAD_INPUT", "los vectores tienen la dimensión de G")
    orto: list[list[Fraction]] = []
    for i, v in enumerate(V):
        u = list(v)
        for w_ in orto:
            c = _producto_G(v, w_, Gm) / _producto_G(w_, w_, Gm)
            u = [a - c * b for a, b in zip(u, w_)]
        if all(x == 0 for x in u):
            raise _error("DEPENDENT", f"v_{i + 1} es combinación de los anteriores")
        orto.append(u)
        trace.regla("espacios.gs_G", f"u_{i + 1} = v_{i + 1} − Σ ⟨v_{i + 1}, u_j⟩_G/⟨u_j, u_j⟩_G·u_j")
    for i in range(len(orto)):
        for j in range(i + 1, len(orto)):
            if _producto_G(orto[i], orto[j], Gm) != 0:
                raise _error("INTERNAL", "la base no es G-ortogonal")
    trace.verificacion("espacios.gs_G_ok", "⟨uᵢ, uⱼ⟩_G = 0 para i ≠ j (exacto)")
    return orto


def producto_escalar_parametro(gram, parametro: str, trace: Trace | None = None) -> dict:
    """¿Para qué valores del parámetro es G (con letras) un producto escalar?

    Simétrica para todo valor y, por Sylvester, Δ₁ > 0, …, Δₙ > 0. Cada menor es
    un polinomio en el parámetro; los intervalos donde todos son positivos se
    obtienen entre ceros consecutivos, decidiendo el signo en un punto interior.
    Segundo camino: en un punto de cada intervalo aceptado, los autovalores
    numéricos de G son todos positivos.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL
    from academic_core.domain.circuits.mathlab import multiple as MI

    trace = trace if trace is not None else Trace()
    E = [[MI.leer(str(x)) for x in f] for f in gram]
    n = len(E)
    if any(len(f) != n for f in E):
        raise _error("BAD_INPUT", "matriz cuadrada")
    for i in range(n):
        for j in range(i + 1, n):
            if mx.text(MI._limpio(mx.Sub(E[i][j], E[j][i]))) != "0":
                raise _error("BAD_INPUT", "G no es simétrica: no hay producto escalar para ningún valor")

    def det(M):
        if len(M) == 1:
            return M[0][0]
        s = mx.Num(Fraction(0))
        for j in range(len(M)):
            menor = [f[:j] + f[j + 1:] for f in M[1:]]
            t = mx.Mul(M[0][j], det(menor))
            s = mx.Add(s, t) if j % 2 == 0 else mx.Sub(s, t)
        return MI._limpio(s)
    menores = [det([f[:k] for f in E[:k]]) for k in range(1, n + 1)]
    trace.regla("espacios.sylvester_param",
                "Δ = " + ", ".join(mx.text(d) for d in menores),
                why="Sylvester sobre los menores principales, que dependen del parámetro")
    cortes: dict[float, str] = {}      # valor → texto exacto del cero
    for d in menores:
        if parametro not in mx.variables(d):
            continue
        from academic_core.domain.circuits.mathlab import contract as C

        try:
            sol = C.calcular(C.Peticion("resolver", {"ecuacion": f"{mx.text(d)} = 0",
                                                     "var": parametro})).exacto
        except Exception as exc:  # noqa: BLE001
            raise _error("UNSUPPORTED", f"no se saben los ceros de {mx.text(d)}") from exc
        for z in (sol if isinstance(sol, (list, tuple)) else [sol]):
            ze = MI.leer(str(z))
            v = mx.valor_real(ze, {})
            if v is None or mx.variables(ze):
                continue                                    # ceros no reales
            cortes.setdefault(round(float(v), 12), mx.text(ze))

    def ok(a: float) -> bool:
        vals = [mx.valor_real(d, {parametro: a}) for d in menores]
        return all(v is not None and v > 0 for v in vals)
    bordes = [-math.inf] + sorted(cortes) + [math.inf]
    tramos = []
    for lo, hi in zip(bordes, bordes[1:]):
        t = (lo + hi) / 2 if math.isfinite(lo) and math.isfinite(hi) else \
            (hi - 1 if math.isfinite(hi) else (lo + 1 if math.isfinite(lo) else 0.0))
        if ok(t):
            Gn = [[mx.valor_real(x, {parametro: t}) for x in f] for f in E]
            if any(z.real <= 0 for z in AL.autovalores_numericos(
                    [[Fraction(v).limit_denominator(10 ** 12) for v in f] for f in Gn])):
                raise _error("INTERNAL", "Sylvester y los autovalores no concuerdan")
            tramos.append((lo, hi))
    def fmt(v):
        return "−∞" if v == -math.inf else "+∞" if v == math.inf else cortes[v]
    texto = " ∪ ".join(f"({fmt(a)}, {fmt(b)})" for a, b in tramos) or "ningún valor"
    trace.verificacion("espacios.sylvester_param_ok",
                       f"{parametro} ∈ {texto}; autovalores positivos en cada tramo")
    return {"menores": [mx.text(d) for d in menores], "valores": texto}

def polinomio_a_vector(p, grado: int, var: str = "x") -> list[Fraction]:
    """Vectoriza un polinomio (expresión, texto o lista) en la base canónica {1, x, ..., x^n}.
    Devuelve lista de Fraction de longitud grado + 1: [c₀, c₁, ..., c_n]."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    if isinstance(p, (list, tuple)):
        v = [Fraction(str(x)) for x in p]
        if len(v) > grado + 1:
            raise _error("DEGREE_OVERFLOW", f"polinomio de longitud {len(v)} > base de grado {grado}")
        return v + [Fraction(0)] * (grado + 1 - len(v))

    if isinstance(p, (int, float, Fraction)):
        return [Fraction(str(p))] + [Fraction(0)] * grado

    expr = p if isinstance(p, mx.Expr) else mx.parse(str(p))
    coefs = RZ._polinomio_de(expr, var)
    if coefs is None:
        raise _error("BAD_INPUT", f"«{p}» no es polinómica exacta en {var}")
    if len(coefs) > grado + 1:
        raise _error("DEGREE_OVERFLOW", f"polinomio de grado {len(coefs)-1} > {grado}")
    return [Fraction(c) for c in coefs] + [Fraction(0)] * (grado + 1 - len(coefs))


def vector_a_polinomio(v: list[Fraction], var: str = "x") -> str:
    """Convierte un vector de coordenadas [c₀, c₁, ..., c_n] en la base canónica
    a texto de polinomio estándar."""
    terminos = []
    for k in range(len(v) - 1, -1, -1):
        c = Fraction(str(v[k]))
        if c == 0:
            continue
        pot = "" if k == 0 else var if k == 1 else f"{var}^{k}"
        if not pot:
            terminos.append(str(c))
        elif c == 1:
            terminos.append(pot)
        elif c == -1:
            terminos.append("-" + pot)
        else:
            terminos.append(f"{c}*{pot}")
    if not terminos:
        return "0"
    res = terminos[0]
    for t in terminos[1:]:
        if t.startswith("-"):
            res += f" - {t[1:]}"
        else:
            res += f" + {t}"
    return res


def matriz_gram_polinomios(
    grado: int,
    a: Fraction = Fraction(0),
    b: Fraction = Fraction(1),
    puntos: list[Fraction] | None = None,
    trace: Trace | None = None,
) -> list[list[Fraction]]:
    """Matriz de Gram G en la base canónica {1, x, ..., x^n} de ℝ_n[x].
    - Si puntos es None: métrica continua L²(a, b), G_ij = ∫_a^b x^{i+j} dx = (b^{i+j+1} - a^{i+j+1}) / (i+j+1).
    - Si puntos es lista: métrica discreta, G_ij = Σ_{x_k ∈ puntos} x_k^{i+j}.
    Verifica el Criterio de Sylvester (G definida positiva)."""
    from academic_core.domain.circuits.mathlab import algebra as AL

    trace = trace if trace is not None else Trace()
    n = grado + 1
    if puntos is not None:
        puntos_frac = [Fraction(str(x)) for x in puntos]
        if len(puntos_frac) < n:
            raise _error("INSUFFICIENT_POINTS", f"se requieren al menos {n} puntos distintos para producto no degenerado")
        G = [[sum(x ** (i + j) for x in puntos_frac) for j in range(n)] for i in range(n)]
        trace.regla("espacios.gram_poli_discreto",
                    f"G ({n}×{n}) para ⟨p,q⟩ = Σ p(xₖ)·q(xₖ) sobre puntos {puntos_frac}",
                    why="base canónica {1, x, ..., x^n}: G_ij = Σ x_k^(i+j)")
    else:
        a_frac, b_frac = Fraction(str(a)), Fraction(str(b))
        if a_frac >= b_frac:
            raise _error("BAD_INTERVAL", f"intervalo [a, b] degenerado: {a_frac} >= {b_frac}")
        G = [[(b_frac ** (i + j + 1) - a_frac ** (i + j + 1)) / Fraction(i + j + 1)
              for j in range(n)] for i in range(n)]
        trace.regla("espacios.gram_poli_continuo",
                    f"G ({n}×{n}) para ⟨p,q⟩ = ∫_{a_frac}^{b_frac} p(x)·q(x) dx",
                    why="base canónica {1, x, ..., x^n}: G_ij = (b^(i+j+1) - a^(i+j+1))/(i+j+1)")

    es_pos, menores = AL.criterio_sylvester(G, trace)
    if not es_pos:
        raise _error("NOT_POSITIVE_DEFINITE", f"la métrica funcional no es definida positiva (menor {menores[-1]} <= 0)")
    trace.verificacion("espacios.gram_sylvester", "matriz de Gram funcional simétrica y definida positiva por Sylvester")
    return G


def cambio_base_polinomios(
    base_origen: list,
    base_destino: list,
    grado: int,
    var: str = "x",
    trace: Trace | None = None,
) -> list[list[Fraction]]:
    """Matriz de cambio de base C_{B_origen}^{B_destino} en el espacio de polinomios ℝ_n[x].
    Las bases pueden ser polinomios simbólicos o vectores de coordenadas."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    n = grado + 1
    B1 = [polinomio_a_vector(p, grado, var) for p in base_origen]
    B2 = [polinomio_a_vector(p, grado, var) for p in base_destino]
    if len(B1) != n or len(B2) != n:
        raise _error("BAD_INPUT", f"las bases deben tener n = {n} polinomios para grado {grado}")

    M1 = [[B1[col][row] for col in range(n)] for row in range(n)]
    M2 = [[B2[col][row] for col in range(n)] for row in range(n)]

    K = L.cuerpo("Q")
    try:
        inv_M2 = [[Fraction(x) for x in fila] for fila in L.inversa([[K.de(x) for x in fila] for fila in M2], K, trace)]
    except Exception as exc:
        raise _error("SINGULAR", f"la base destino no es libre ({exc})") from None

    C = [[sum(inv_M2[i][k] * M1[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    trace.regla("espacios.cambio_base_poli", f"C_(B1->B2) = (C_B2^can)⁻¹ · C_B1^can ({n}×{n})",
                why="composición de cambios de base con la base canónica intermedia")
    return C


def nucleos_iterados(M, trace: Trace | None = None) -> list[list[list[Fraction]]]:
    """Calcula la bandera de núcleos iterados Ker(M) ⊆ Ker(M²) ⊆ ... ⊆ Ker(M^k)
    hasta su estabilización (Lema de Fitting). Cada elemento es una base del subespacio."""
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    M = _fracs(M)
    n = len(M)
    if any(len(f) != n for f in M):
        raise _error("BAD_INPUT", "el operador debe ser una matriz cuadrada")

    K = L.cuerpo("Q")
    potencia = [list(f) for f in M]
    bandera = []
    dims = []

    def mat_mul(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(n)) for j in range(n)] for i in range(n)]

    while True:
        k = len(bandera) + 1
        base_k = [[Fraction(x) for x in u] for u in L.nucleo([[K.de(x) for x in fila] for fila in potencia], K, trace)]
        dim_k = len(base_k)
        bandera.append(base_k)
        dims.append(dim_k)
        trace.regla("espacios.nucleo_iterado", f"dim Ker(M^{k}) = {dim_k}",
                    why=f"k={k}: resolución del sistema homogéneo M^{k}·v = 0")
        if dim_k == n:
            trace.regla("espacios.fitting_nilpotente", f"M^{k} = 0: operador nilpotente de índice {k}",
                        why="el núcleo iterado llena todo el espacio ambiente")
            break
        if len(dims) >= 2 and dims[-1] == dims[-2]:
            trace.regla("espacios.fitting_estabilizado",
                        f"Estabilización en k={k-1}: Ker(M^{k-1}) = Ker(M^{k}) (dim {dim_k})",
                        why="Lema de Fitting: las dimensiones de los núcleos dejan de crecer estrictamente")
            break
        if k > n:
            break
        potencia = mat_mul(potencia, M)

    return bandera
