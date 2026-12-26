# SPDX-License-Identifier: MIT
"""Clasificacion de conicas y cuadricas, curvas de nivel, en el bloque escindido de ``algebra_lineal.py``.

Spec: MATH_LAB ML-3, álgebra lineal exacta (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``algebra_lineal.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: ConicaResultado, clasificar_conica, CuadricaResultado, clasificar_cuadrica, potencia_simbolica, CurvasNivel, curvas_nivel.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab.algebra_lineal_base import _error, _no
from academic_core.domain.circuits.mathlab.autovalores_exactos import (
    _det_frac,
    _float,
    autovalores,
    autovectores,
    texto_autovalor,
)
from academic_core.domain.circuits.mathlab.gram_schmidt_proyectores import (
    gram_schmidt,
)
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


@dataclass(frozen=True)
class ConicaResultado:
    tipo: str               # "elipse", "hiperbola", "parabola", "rectas_secantes", "rectas_paralelas", "punto", "vacia"
    degenerada: bool        # True si I3 == 0
    I1: Fraction
    I2: Fraction
    I3: Fraction
    centro: list[Fraction] | None
    autovalores: list
    ejes_principales: list[list[Fraction]]
    ecuacion_reducida: str
    sello: str = "verificado"


def clasificar_conica(
    A_coef, B_coef, C_coef, D_coef, E_coef, F_coef,
    trace: Trace | None = None
) -> ConicaResultado:
    """Clasificación afín y métrica de la cónica general en ℝ²:
    Ax² + 2Bxy + Cy² + 2Dx + 2Ey + F = 0.
    Calcula:
    1. Invariantes métricos: I₁ = tr(A₃₃), I₂ = det(A₃₃), I₃ = det(M).
    2. Centro de la cónica si I₂ ≠ 0.
    3. Autovalores y ejes principales de A₃₃.
    4. Ecuación reducida normalizada.
    Doble vía: Invariantes métricos vs Diagonalización explícita y traslación."""
    trace = trace if trace is not None else Trace()
    A, B, C = Fraction(str(A_coef)), Fraction(str(B_coef)), Fraction(str(C_coef))
    D, E, F = Fraction(str(D_coef)), Fraction(str(E_coef)), Fraction(str(F_coef))

    A33 = [
        [A, B],
        [B, C],
    ]

    I1 = A + C
    I2 = A * C - B * B
    I3 = (
        A * (C * F - E * E)
        - B * (B * F - E * D)
        + D * (B * E - C * D)
    )

    trace.regla("conica.invariantes",
                f"I₁ = tr(A₃₃) = {I1}, I₂ = det(A₃₃) = {I2}, I₃ = det(M) = {I3}",
                why="los invariantes ortogonales caracterizan unívocamente la cónica euclídea")

    degenerada = (I3 == 0)
    centro: list[Fraction] | None = None
    ejes: list[list[Fraction]] = []
    autovs = autovalores(A33, trace)

    if I2 != 0:
        # Cónica con centro único: A33 * [x0, y0]^T = -[D, E]^T
        x0 = (-D * C - (-E) * B) / I2
        y0 = (A * (-E) - B * (-D)) / I2
        centro = [x0, y0]
        trace.regla("conica.centro", f"Centro C = ({x0}, {y0})",
                    why="resolución exacta de gradiente = 0: A₃₃·X₀ + [D, E]ᵀ = 0")

        # Comprobación de traslación (Camino Dual): F' = D·x0 + E·y0 + F == I3 / I2
        F_prima = D * x0 + E * y0 + F
        if F_prima != I3 / I2:
            raise _error("INTERNAL", "discrepancia en término independiente: F' ≠ I₃/I₂")
        trace.verificacion("conica.termino_independiente", f"F' = D·x₀ + E·y₀ + F = {F_prima} == I₃/I₂ comprobado")

        if I2 > 0:
            if degenerada:
                tipo = "punto"
            elif (I1 * I3) < 0:
                tipo = "elipse"
            else:
                tipo = "vacia"
        else:
            tipo = "rectas_secantes" if degenerada else "hiperbola"

        l1, l2 = autovs[0], autovs[1]
        ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {I3 / I2} = 0"

        for lam in set(autovs):
            try:
                base_propia = autovectores(A33, lam, trace)
                for v in base_propia:
                    ejes.append([Fraction(x) for x in v])
            except Exception:
                pass
    else:
        centro = None
        if not degenerada:
            tipo = "parabola"
            ecuacion_red = "Y^2 = 2*p*X con p^2 = -I₃ / I₁^3"
        else:
            K3 = I1 * F - (D * D + E * E)                   # decide si son dos, una doble o ninguna
            tipo = "rectas_paralelas" if K3 < 0 else "recta_doble" if K3 == 0 else "vacia"
            ecuacion_red = "rectas paralelas o coincidentes"

    return ConicaResultado(
        tipo=tipo,
        degenerada=degenerada,
        I1=I1,
        I2=I2,
        I3=I3,
        centro=centro,
        autovalores=autovs,
        ejes_principales=ejes,
        ecuacion_reducida=ecuacion_red,
    )


@dataclass(frozen=True)
class CuadricaResultado:
    tipo: str               # "elipsoide", "esfera", "hiperboloide_1_hoja", "hiperboloide_2_hojas",
                            # "cono", "paraboloide_eliptico", "paraboloide_hiperbolico",
                            # "cilindro_eliptico", "cilindro_hiperbolico", "cilindro_parabolico",
                            # "planos_secantes", "planos_paralelos", "punto", "vacia"
    degenerada: bool        # True si I4 == 0 (cono, cilindro con base degenerada, planos, punto)
    I1: Fraction            # tr(A44)
    I2: Fraction            # suma menores 2x2 principales de A44
    I3: Fraction            # det(A44)
    I4: Fraction            # det(M)
    centro: list[Fraction] | None
    autovalores: list
    direcciones_principales: list[list[Fraction]]
    ecuacion_reducida: str
    sello: str = "verificado"


def _degenerada(A44, G, H, I, J) -> str:
    from academic_core.domain.circuits.mathlab import cuadricas_por_ecuacion

    que = cuadricas_por_ecuacion.tipo(A44, [2 * G, 2 * H, 2 * I], J)
    return {"cilindro elíptico": "cilindro_eliptico", "cilindro hiperbólico": "cilindro_hiperbolico", "una recta": "recta", "dos planos que se cortan": "planos_secantes",
            "dos planos paralelos": "planos_paralelos", "un plano doble": "plano_doble", "no tiene ningún punto real": "vacia"}[que]


def clasificar_cuadrica(
    *args,
    trace: Trace | None = None,
    **kwargs
) -> CuadricaResultado:
    """Clasificación afín y métrica de la cuádrica general en ℝ³:
    Ax² + By² + Cz² + 2Dxy + 2Exz + 2Fyz + 2Gx + 2Hy + 2Iz + J = 0.

    Acepta:
    - O bien los 10 coeficientes ordenados: (A, B, C, D, E, F, G, H, I, J)
    - O bien la matriz afín 4×4 simétrica M.

    Calcula:
    1. Invariantes métricos: I₁ = tr(A₄₄), I₂ = suma menores 2×2, I₃ = det(A₄₄), I₄ = det(M).
    2. Centro de la cuádrica si I₃ ≠ 0.
    3. Autovalores y direcciones principales ortogonales de A₄₄.
    4. Ecuación reducida normalizada.

    Doble vía: Invariantes métricos euclídeos vs Diagonalización espectral y traslación exacta."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L

    trace = trace if trace is not None else Trace()

    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        mat = args[0]
        if len(mat) != 4 or any(len(row) != 4 for row in mat):
            raise _error("BAD_INPUT", "la matriz de la cuádrica debe ser 4×4")
        for i in range(4):
            for j in range(4):
                if Fraction(str(mat[i][j])) != Fraction(str(mat[j][i])):
                    raise _error("NOT_SYMMETRIC", f"la matriz M de la cuádrica debe ser simétrica (M[{i}][{j}] ≠ M[{j}][{i}])")
        A, D, E, G = [Fraction(str(x)) for x in mat[0]]
        _, B, F, H = [Fraction(str(x)) for x in mat[1]]
        _, _, C, I = [Fraction(str(x)) for x in mat[2]]
        _, _, _, J = [Fraction(str(x)) for x in mat[3]]
    elif len(args) == 10:
        A, B, C, D, E, F, G, H, I, J = [Fraction(str(x)) for x in args]
    elif "M" in kwargs:
        mat = kwargs["M"]
        if len(mat) != 4 or any(len(row) != 4 for row in mat):
            raise _error("BAD_INPUT", "la matriz de la cuádrica debe ser 4×4")
        for i in range(4):
            for j in range(4):
                if Fraction(str(mat[i][j])) != Fraction(str(mat[j][i])):
                    raise _error("NOT_SYMMETRIC", f"la matriz M de la cuádrica debe ser simétrica (M[{i}][{j}] ≠ M[{j}][{i}])")
        A, D, E, G = [Fraction(str(x)) for x in mat[0]]
        _, B, F, H = [Fraction(str(x)) for x in mat[1]]
        _, _, C, I = [Fraction(str(x)) for x in mat[2]]
        _, _, _, J = [Fraction(str(x)) for x in mat[3]]
    elif all(k in kwargs for k in ("A", "B", "C", "D", "E", "F", "G", "H", "I", "J")):
        A = Fraction(str(kwargs["A"]))
        B = Fraction(str(kwargs["B"]))
        C = Fraction(str(kwargs["C"]))
        D = Fraction(str(kwargs["D"]))
        E = Fraction(str(kwargs["E"]))
        F = Fraction(str(kwargs["F"]))
        G = Fraction(str(kwargs["G"]))
        H = Fraction(str(kwargs["H"]))
        I = Fraction(str(kwargs["I"]))
        J = Fraction(str(kwargs["J"]))
    else:
        raise _error("BAD_INPUT", "clasificar_cuadrica requiere 10 coeficientes (A..J) o matriz simétrica 4×4 M")

    A44 = [
        [A, D, E],
        [D, B, F],
        [E, F, C],
    ]
    M = [
        [A, D, E, G],
        [D, B, F, H],
        [E, F, C, I],
        [G, H, I, J],
    ]

    def _det3(m):
        return (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )

    I1 = A + B + C
    I2 = (A * B - D * D) + (A * C - E * E) + (B * C - F * F)
    I3 = _det3(A44)
    I4 = _det_frac(M)

    trace.regla("cuadrica.invariantes",
                f"I₁ = {I1}, I₂ = {I2}, I₃ = {I3}, I₄ = {I4}",
                why="los invariantes ortogonales caracterizan unívocamente la clase métrica de la cuádrica")

    degenerada = (I4 == 0)
    centro: list[Fraction] | None = None
    direcciones: list[list[Fraction]] = []
    autovs = autovalores(A44, trace)

    # Direcciones principales ortogonales
    vistos = set()
    for lam in autovs:
        if lam in vistos:
            continue
        vistos.add(lam)
        if isinstance(lam, Fraction):
            try:
                base_propia = autovectores(A44, lam, trace)
                if len(base_propia) > 1:
                    base_propia = gram_schmidt(base_propia)
                for v in base_propia:
                    direcciones.append([Fraction(x) for x in v])
            except Exception:
                pass

    if len(direcciones) == 3:
        for i in range(3):
            for j in range(i + 1, 3):
                prod = sum(direcciones[i][k] * direcciones[j][k] for k in range(3))
                if prod != 0:
                    raise _error("INTERNAL", f"direcciones principales {i} y {j} no son ortogonales")
        trace.verificacion("cuadrica.direcciones_ortogonales",
                           "direcciones principales mutuamente ortogonales comprobadas")

    if I3 != 0:
        # Cuádrica con centro único: A44 * [x0, y0, z0]^T = -[G, H, I]^T
        mx = [[-G, D, E], [-H, B, F], [-I, F, C]]
        my = [[A, -G, E], [D, -H, F], [E, -I, C]]
        mz = [[A, D, -G], [D, B, -H], [E, F, -I]]
        x0 = _det3(mx) / I3
        y0 = _det3(my) / I3
        z0 = _det3(mz) / I3
        centro = [x0, y0, z0]
        trace.regla("cuadrica.centro", f"Centro C = ({x0}, {y0}, {z0})",
                    why="resolución exacta del gradiente nulo: A₄₄·X₀ + [G, H, I]ᵀ = 0")

        # Comprobación de traslación (Camino Dual): J' = G·x0 + H·y0 + I·z0 + J == I4 / I3
        J_prima = G * x0 + H * y0 + I * z0 + J
        if J_prima != I4 / I3:
            raise _error("INTERNAL", "discrepancia en término independiente: J' ≠ I₄/I₃")
        trace.verificacion("cuadrica.termino_independiente",
                           f"J' = G·x₀ + H·y₀ + I·z₀ + J = {J_prima} == I₄/I₃ comprobado")

        l1, l2, l3 = autovs[0], autovs[1], autovs[2]

        if degenerada:
            signos = [1 if _float(v) > 0 else (-1 if _float(v) < 0 else 0) for v in autovs]
            if all(s > 0 for s in signos) or all(s < 0 for s in signos):
                tipo = "punto"
            else:
                tipo = "cono"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {texto_autovalor(l3)}*Z^2 = 0"
        else:
            q1 = -_float(l1) / float(J_prima)
            q2 = -_float(l2) / float(J_prima)
            q3 = -_float(l3) / float(J_prima)
            positivos = sum(1 for q in (q1, q2, q3) if q > 0)

            if positivos == 3:
                if l1 == l2 == l3:
                    tipo = "esfera"
                else:
                    tipo = "elipsoide"
            elif positivos == 0:
                tipo = "vacia"
            elif positivos == 2:
                tipo = "hiperboloide_1_hoja"
            elif positivos == 1:
                tipo = "hiperboloide_2_hojas"
            else:
                tipo = "cuadrica_con_centro"

            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + {texto_autovalor(l3)}*Z^2 + {J_prima} = 0"

    elif I2 != 0:
        centro = None
        no_nulos = [v for v in autovs if _float(v) != 0]
        l1 = no_nulos[0] if len(no_nulos) > 0 else Fraction(0)
        l2 = no_nulos[1] if len(no_nulos) > 1 else Fraction(0)

        if not degenerada:
            if I2 > 0:
                tipo = "paraboloide_eliptico"
            else:
                tipo = "paraboloide_hiperbolico"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + 2*p*Z = 0 con p² = -I₄ / I₂"
        else:
            tipo = _degenerada(A44, G, H, I, J)
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + {texto_autovalor(l2)}*Y^2 + C' = 0"
    else:
        centro = None
        no_nulos = [v for v in autovs if _float(v) != 0]
        l1 = no_nulos[0] if len(no_nulos) > 0 else Fraction(0)
        K = L.cuerpo("Q")
        r_M = L.rango([[K.de(x) for x in fila] for fila in M], K)
        if r_M >= 3:
            tipo = "cilindro_parabolico"
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + 2*p*Y = 0"
        elif r_M == 2 or r_M == 1:
            tipo = _degenerada(A44, G, H, I, J)
            ecuacion_red = f"{texto_autovalor(l1)}*X^2 + C' = 0"
        else:
            tipo = "degenerada"
            ecuacion_red = "sin terminos cuadraticos"

    return CuadricaResultado(
        tipo=tipo,
        degenerada=degenerada,
        I1=I1,
        I2=I2,
        I3=I3,
        I4=I4,
        centro=centro,
        autovalores=autovs,
        direcciones_principales=direcciones,
        ecuacion_reducida=ecuacion_red,
    )


def potencia_simbolica(A, trace=None):
    """Calcula la potencia simbólica A^n para exponente natural n (vía matrices_avanzadas)."""
    from academic_core.domain.circuits.mathlab import potencia_simbolica_matrices
    return potencia_simbolica_matrices.potencia_simbolica(A, trace=trace)




# ---------------------------------------------------------------------------
# curvas de nivel f(x, y) = k de un polinomio de grado 2 (auditoría 2026-12-07)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CurvasNivel:
    forma_canonica: str          # f = A(x − x₀)² + C(y − y₀)² + m  (B = 0) o con la rotación
    centro: list[Fraction]
    valor_centro: Fraction       # m = f(x₀, y₀)
    familias: list[tuple[str, str]]   # (condición sobre k, tipo de curva)
    radio: str | None            # √((k − m)/A) cuando son circunferencias
    conica: "ConicaResultado"


def curvas_nivel(f: str, variables=("x", "y"), k: str = "k",
                 trace: Trace | None = None) -> CurvasNivel:
    """Las curvas f(x, y) = k de un polinomio de grado 2 con centro (I₂ ≠ 0):
    completa cuadrados (exacto), da el centro, el valor m = f(centro), el tipo de
    curva según k y, si son circunferencias, el radio. La forma canónica se
    comprueba como identidad de polinomios exacta. Sin centro (familias
    parabólicas) se declara no soportado."""
    from academic_core.domain.circuits.mathlab import mvexpr as mx
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
    from academic_core.domain.circuits.mathlab import sistemas as SI

    trace = trace if trace is not None else Trace()
    x, y = (str(v) for v in variables)
    e = mx.parse(str(f))
    libres = mx.variables(e) - {x, y}
    if libres:
        raise _error("BAD_INPUT", f"letras sin valor en f: {', '.join(sorted(libres))}")
    try:
        p = SI._a_exp(P.as_poly(e), [x, y])
    except (ValidationError, UnsupportedError) as exc:
        raise _no(f"f no es un polinomio en {x}, {y}: {exc}") from None
    if any(sum(m) > 2 for m in p) or not any(sum(m) == 2 for m in p):
        raise _no("f no es un polinomio de grado exactamente 2: sus curvas de nivel no son "
                  "cónicas")
    c = lambda i, j: p.get((i, j), Fraction(0))  # noqa: E731
    A, B, C_ = c(2, 0), c(1, 1) / 2, c(0, 2)
    D, E, F0 = c(1, 0) / 2, c(0, 1) / 2, c(0, 0)
    trace.regla("nivel.coeficientes", f"f = {A}{x}² + {2 * B}{x}{y} + {C_}{y}² + {2 * D}{x} + "
                                      f"{2 * E}{y} + {F0}",
                why="f = k es la cónica A x² + 2B xy + C y² + 2D x + 2E y + (F − k) = 0: "
                    "solo el término independiente depende de k")
    con = clasificar_conica(A, B, C_, D, E, F0, trace=trace)
    if con.centro is None:
        raise _no("las curvas de nivel no tienen centro (I₂ = 0, familia parabólica): "
                  "la forma canónica por completación de cuadrados no está implementada")
    x0, y0 = con.centro
    m = A * x0 ** 2 + 2 * B * x0 * y0 + C_ * y0 ** 2 + 2 * D * x0 + 2 * E * y0 + F0

    def _t(v: Fraction) -> str:
        return f"({v})" if v.denominator != 1 or v < 0 else str(v)

    def _desp(var: str, v: Fraction) -> str:
        return var if v == 0 else (f"({var} - {_t(v)})" if v > 0 else f"({var} + {_t(-v)})")

    X, Y = _desp(x, x0), _desp(y, y0)
    canon = ""
    for coef, cuerpo in ((A, f"{X}^2"), (2 * B, f"{X}*{Y}"), (C_, f"{Y}^2"), (m, "")):
        if coef == 0:
            continue
        mag = abs(coef)
        termino = (str(mag) if not cuerpo else
                   cuerpo if mag == 1 else
                   f"{mag}*{cuerpo}" if mag.denominator == 1 else f"({mag})*{cuerpo}")
        canon += (("-" if coef < 0 else "") + termino if not canon else
                  (" - " if coef < 0 else " + ") + termino)
    dif = P.as_poly(mx.Sub(mx.parse(canon), e))
    if any(cf != 0 for cf in dif.values()):
        raise _error("DISCREPANT", f"la forma canónica {canon} no coincide con f")
    trace.regla("nivel.cuadrados", f"f = {canon}",
                why="completar cuadrados es trasladar al centro, donde se anula el gradiente; "
                    "el término que queda es m = f(centro)")
    trace.verificacion("nivel.identidad", "f − (forma canónica) = 0 como polinomio (exacto)")
    I2 = A * C_ - B * B
    circ = A == C_ and B == 0
    radio = None
    if I2 > 0:
        pos = A > 0
        mayor, menor = (">", "<") if pos else ("<", ">")
        nombre = "circunferencias" if circ else "elipses"
        familias = [(f"{k} {mayor} {m}", nombre), (f"{k} = {m}", f"el punto ({x0}, {y0})"),
                    (f"{k} {menor} {m}", "vacío")]
        if circ:
            dentro = f"{k} - {m}" if m > 0 else (f"{k} + {-m}" if m < 0 else k)
            radio = f"sqrt({dentro})" if A == 1 else f"sqrt(({dentro})/{_t(A)})"
            rv = mx.valor_real(mx.parse(radio), {k: float(m) + 7.0})
            if rv is None or abs(rv * rv * float(A) - 7.0) > 1e-9:
                raise _error("DISCREPANT", f"radio {radio} incoherente con la forma canónica")
    else:
        familias = [(f"{k} ≠ {m}", "hipérbolas"),
                    (f"{k} = {m}", "dos rectas que se cortan en el centro")]
    trace.regla("nivel.familias", "; ".join(f"{cond}: {tipo}" for cond, tipo in familias)
                + (f"; radio = {radio}" if radio else ""),
                why="en la forma canónica, f = k equivale a la cuadrática del centro igual a "
                    "k − m: su signo frente a la signatura decide el tipo")
    return CurvasNivel(canon, [x0, y0], m, familias, radio, con)
