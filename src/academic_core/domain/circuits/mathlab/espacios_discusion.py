# SPDX-License-Identifier: MIT
"""Discusion con parametros y valores singulares, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_discusion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: invariante, discusion_parametro, PuntoExcepcional, RangoParametrico, FactorExcepcional, rango_parametrico, valores_singulares.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_parser,
    mvexpr_presentacion,
    mvexpr_walk,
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
from academic_core.domain.circuits.mathlab.espacios_ecuaciones import (
    ecuaciones_a_generadores,
)
from academic_core.domain.circuits.mathlab.trace import Trace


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
    from academic_core.domain.circuits.mathlab import factores_bloques
    if n <= 1:
        return False
    if n == 2:
        for i in range(2):
            for j in range(2):
                p = polys[i][j]
                if not p:
                    continue
                _, r = factores_bloques._p_divmod(p, q)
                if r and any(c != 0 for c in factores_bloques._p_recorta(r)):
                    return True
        return False
    if n == 3:
        for r_del in range(3):
            for c_del in range(3):
                sub = [[polys[i][j] for j in range(3) if j != c_del]
                       for i in range(3) if i != r_del]
                p1 = factores_bloques._p_mul(sub[0][0], sub[1][1])
                p2 = factores_bloques._p_mul(sub[0][1], sub[1][0])
                max_l = max(len(p1), len(p2))
                diff = [Fraction(0)] * max_l
                for idx, c in enumerate(p1):
                    diff[idx] += c
                for idx, c in enumerate(p2):
                    diff[idx] -= c
                diff = factores_bloques._p_recorta(diff)
                if not diff:
                    continue
                _, r = factores_bloques._p_divmod(diff, q)
                if r and any(c != 0 for c in factores_bloques._p_recorta(r)):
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
    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import calculo_extra as CX
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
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
            expr = mvexpr_parser.parse(str(e), nombres=nombres)
            if mvexpr_walk.variables(expr) - nombres:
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
        if abs(float(mvexpr_evaluacion_especiales.valor_real(det_poli, {"x": float(t)})) - float(det_en(Fraction(t)))) \
                > 1e-9 * max(1.0, abs(float(det_en(Fraction(t))))):
            raise _no("el determinante no es el polinomio interpolado: grado mayor "
                      "del previsto")
    trace.regla("espacios.det_param", f"det = {mvexpr_presentacion.text(det_poli)}",
                why=f"polinomio de grado ≤ {dmax}: {dmax + 1} valores lo fijan")
    coefs = RZ._polinomio_de(det_poli, "x")
    if coefs is None or all(c == 0 for c in RZ._recorta(coefs) or [Fraction(0)]):
        raise _no("determinante idénticamente nulo: el rango se discute por menores "
                  "con el cálculo «rango_parametrico» de esta calculadora")

    p_det = RZ._recorta([Fraction(c) for c in coefs])
    racionales, resto = autovalores_exactos._quitar_racionales(p_det)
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
    import itertools

    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    from academic_core.domain.circuits.mathlab import raices as RZ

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
            expr = mvexpr_parser.parse(str(e), nombres=nombres)
            otros = mvexpr_walk.variables(expr) - nombres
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
        racionales, resto = autovalores_exactos._quitar_racionales(list(g)) if g else ([], [])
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
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas

    if len(h) == 3:                                   # x² + b·x + c (mónico)
        b, c = h[1] / h[2], h[0] / h[2]
        centro, rad = -b / 2, b * b / 4 - c
        raiz = mvexpr_presentacion.pretty(limites_pliega_tasas._limpio(expresiones_ast.Root(2, expresiones_ast.Num(abs(rad)))))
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


def valores_singulares(A, trace: Trace | None = None) -> list[expresiones_ast.Expr]:
    """σᵢ = √λᵢ de AᵀA exactos (2×2 siempre; 3×3 con espectro racional)."""
    from academic_core.domain.circuits.mathlab import (
        autovalores_exactos,
        limites_pliega_tasas,
    )

    trace = trace if trace is not None else Trace()
    A = _fracs(A)
    m, n = len(A), len(A[0])
    AtA = [[sum(A[k][i] * A[k][j] for k in range(m)) for j in range(n)] for i in range(n)]
    vals = autovalores_exactos.autovalores(AtA, trace)
    if any(isinstance(v, tuple) for v in vals):
        raise _error("INTERNAL", "AᵀA simétrica con espectro complejo")
    sigmas = []
    for v in vals:
        if isinstance(v, Fraction):
            if v < 0:
                raise _error("INTERNAL", "autovalor negativo en AᵀA")
            rn, rd = math.isqrt(v.numerator), math.isqrt(v.denominator)
            s = expresiones_ast.Num(Fraction(rn, rd)) if rn * rn == v.numerator and \
                rd * rd == v.denominator else expresiones_ast.Root(2, expresiones_ast.Num(v))
        else:
            s = expresiones_ast.Root(2, v)
        sigmas.append(limites_pliega_tasas._limpio(s))
    sigmas.sort(key=lambda s: float(mvexpr_evaluacion_especiales.valor_real(s, {})), reverse=True)
    trace.regla("espacios.singulares", f"σ = {', '.join(mvexpr_presentacion.text(s) for s in sigmas)}",
                why="AᵀA simétrica semidefinida: σᵢ = √λᵢ ≥ 0")
    for s, v in zip(sigmas, sorted(vals, key=lambda z: float(mvexpr_evaluacion_especiales.valor_real(
            z if not isinstance(z, Fraction) else expresiones_ast.Num(z), {})), reverse=True)):
        if abs(float(mvexpr_evaluacion_especiales.valor_real(s, {})) ** 2 - float(mvexpr_evaluacion_especiales.valor_real(
                v if not isinstance(v, Fraction) else expresiones_ast.Num(v), {}))) > 1e-9:
            raise _error("INTERNAL", "σ² ≠ λ")
    trace.verificacion("espacios.sigma2", "σᵢ² = λᵢ comprobado")
    return sigmas
