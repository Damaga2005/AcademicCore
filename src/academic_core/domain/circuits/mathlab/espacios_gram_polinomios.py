# SPDX-License-Identifier: MIT
"""Operaciones en k, gram-schmidt con producto y nucleos iterados, en el bloque escindido de ``espacios.py``.

Spec: MATH_LAB ML-3 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``espacios_gram_polinomios.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: suma_interseccion_en, descomposicion, gram_schmidt_producto, producto_escalar_parametro, polinomio_a_vector, vector_a_polinomio, matriz_gram_polinomios, cambio_base_polinomios, nucleos_iterados.
"""

from __future__ import annotations

import math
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
)
from academic_core.domain.circuits.mathlab.espacios_bases import base_de, contiene
from academic_core.domain.circuits.mathlab.trace import Trace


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
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    A = [[V[j][i] for j in range(len(V))] for i in range(len(V[0]))]
    E = L.escalonar(A, K)
    return [V[j] for j in E.pivotes]


def suma_interseccion_en(F, G, cuerpo: str = "C", trace: Trace | None = None) -> dict:
    """F + G y F ∩ G sobre el cuerpo dado (ℂ = ℚ(i) exacto), con Grassmann.

    Igual que :func:`suma_interseccion` pero con escalares de ``cuerpo``.
    Segundo camino: cada vector de F ∩ G no sube el rango de F ni el de G, y
    dim F + dim G − dim(F∩G) = dim(F+G).
    """
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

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
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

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
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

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
    from academic_core.domain.circuits.mathlab import (
        autovalores_exactos,
        multiple_base,
        multiple_integrando,
    )

    trace = trace if trace is not None else Trace()
    E = [[multiple_base.leer(str(x)) for x in f] for f in gram]
    n = len(E)
    if any(len(f) != n for f in E):
        raise _error("BAD_INPUT", "matriz cuadrada")
    for i in range(n):
        for j in range(i + 1, n):
            if mvexpr_presentacion.text(multiple_integrando._limpio(expresiones_ast.Sub(E[i][j], E[j][i]))) != "0":
                raise _error("BAD_INPUT", "G no es simétrica: no hay producto escalar para ningún valor")

    def det(M):
        if len(M) == 1:
            return M[0][0]
        s = expresiones_ast.Num(Fraction(0))
        for j in range(len(M)):
            menor = [f[:j] + f[j + 1:] for f in M[1:]]
            t = expresiones_ast.Mul(M[0][j], det(menor))
            s = expresiones_ast.Add(s, t) if j % 2 == 0 else expresiones_ast.Sub(s, t)
        return multiple_integrando._limpio(s)
    menores = [det([f[:k] for f in E[:k]]) for k in range(1, n + 1)]
    trace.regla("espacios.sylvester_param",
                "Δ = " + ", ".join(mvexpr_presentacion.text(d) for d in menores),
                why="Sylvester sobre los menores principales, que dependen del parámetro")
    cortes: dict[float, str] = {}      # valor → texto exacto del cero
    for d in menores:
        if parametro not in mvexpr_walk.variables(d):
            continue
        from academic_core.domain.circuits.mathlab import contrato as C

        try:
            sol = C.calcular(C.Peticion("resolver", {"ecuacion": f"{mvexpr_presentacion.text(d)} = 0",
                                                     "var": parametro})).exacto
        except Exception as exc:  # noqa: BLE001
            raise _error("UNSUPPORTED", f"no se saben los ceros de {mvexpr_presentacion.text(d)}") from exc
        for z in (sol if isinstance(sol, (list, tuple)) else [sol]):
            ze = multiple_base.leer(str(z))
            v = mvexpr_evaluacion_especiales.valor_real(ze, {})
            if v is None or mvexpr_walk.variables(ze):
                continue                                    # ceros no reales
            cortes.setdefault(round(float(v), 12), mvexpr_presentacion.text(ze))

    def ok(a: float) -> bool:
        vals = [mvexpr_evaluacion_especiales.valor_real(d, {parametro: a}) for d in menores]
        return all(v is not None and v > 0 for v in vals)
    bordes = [-math.inf] + sorted(cortes) + [math.inf]
    tramos = []
    for lo, hi in zip(bordes, bordes[1:]):
        t = (lo + hi) / 2 if math.isfinite(lo) and math.isfinite(hi) else \
            (hi - 1 if math.isfinite(hi) else (lo + 1 if math.isfinite(lo) else 0.0))
        if ok(t):
            Gn = [[mvexpr_evaluacion_especiales.valor_real(x, {parametro: t}) for x in f] for f in E]
            if any(z.real <= 0 for z in autovalores_exactos.autovalores_numericos(
                    [[Fraction(v).limit_denominator(10 ** 12) for v in f] for f in Gn])):
                raise _error("INTERNAL", "Sylvester y los autovalores no concuerdan")
            tramos.append((lo, hi))
    def fmt(v):
        return "−∞" if v == -math.inf else "+∞" if v == math.inf else cortes[v]
    texto = " ∪ ".join(f"({fmt(a)}, {fmt(b)})" for a, b in tramos) or "ningún valor"
    trace.verificacion("espacios.sylvester_param_ok",
                       f"{parametro} ∈ {texto}; autovalores positivos en cada tramo")
    return {"menores": [mvexpr_presentacion.text(d) for d in menores], "valores": texto}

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

    expr = p if isinstance(p, expresiones_ast.Expr) else mvexpr_parser.parse(str(p))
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
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores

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

    es_pos, menores = gram_schmidt_proyectores.criterio_sylvester(G, trace)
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
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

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
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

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
