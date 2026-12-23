# SPDX-License-Identifier: MIT
"""ML Espacios de Hilbert y Aproximación Funcional en L²[a, b] (ETSETB - UPC).

Basado en las notas canónicas de Equacions Diferencials i Transformades
(Josep M. Aroca, UPC Maig 2023 y Jorge Jiménez Urroz, Cap. 3):
1. Espacio de Hilbert L²[a, b] con producto escalar continuo:
   ⟨f, g⟩ = ∫_a^b f(x) · g(x)* dx
   ||f|| = √(⟨f, f⟩)
2. Ortogonalización de Gram-Schmidt continua sobre bases de funciones:
   ϕ_0 = y_0
   ϕ_k = y_k - ∑_{j=0}^{k-1} (⟨y_k, ϕ_j⟩ / ||ϕ_j||²) ϕ_j
3. Proyección ortogonal y mejor aproximación en norma cuadrática media:
   λ_k = ⟨f, ϕ_k⟩ / ||ϕ_k||²
   f_a(x) = ∑_{k=0}^n λ_k ϕ_k(x)
4. Error cuadrático medio y teorema de Parseval / Bessel:
   ||f - f_a||² = ||f||² - ∑_{k=0}^n |λ_k|² ||ϕ_k||²
5. Comparación formal con el polinomio de Taylor:
   Demuestra cómo la proyección en L² minimiza el error medio en todo el intervalo
   frente al polinomio de Taylor que solo minimiza el error local en el entorno del centro.

Spec: MATH_LAB §17, espacios de Hilbert y aproximación funcional en L2 (ETSETB-UPC) (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ResultadoHilbert, proyeccion_l2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


from academic_core.domain.circuits.mathlab.laplace_inversa_parcial import _cuadratura as cuadratura_l2


@dataclass(frozen=True)
class ResultadoHilbert:
    funcion: str
    intervalo: tuple[float, float]
    grado: int
    base_ortogonal: list[str]
    normas_cuadradas: list[float]
    coeficientes_fourier: list[float]
    polinomio_aproximacion: str
    error_cuadratico_medio: float
    polinomio_taylor: str | None
    error_taylor: float | None
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [
            f"Aproximación en espacio de Hilbert L^2[{self.intervalo[0]}, {self.intervalo[1]}]:",
            f"  Función objetivo f(x) = {self.funcion}",
            f"  Grado del subespacio = {self.grado}",
            "  Base ortogonal {phi_k}:",
        ]
        for k, (phi, n2) in enumerate(zip(self.base_ortogonal, self.normas_cuadradas)):
            coef = self.coeficientes_fourier[k]
            lineas.append(f"    phi_{k}(x) = {phi}  (||phi_{k}||^2 = {n2:.6f}, lambda_{k} = {coef:.6f})")
        lineas.append(f"  Mejor aproximacion f_a(x) = {self.polinomio_aproximacion}")
        lineas.append(f"  Error cuadratico medio ||f - f_a||^2 = {self.error_cuadratico_medio:.6e}")
        if self.polinomio_taylor is not None and self.error_taylor is not None:
            lineas.append(f"  Polinomio de Taylor p_{self.grado}(x) = {self.polinomio_taylor}")
            lineas.append(f"  Error cuadratico de Taylor ||f - p_{self.grado}||^2 = {self.error_taylor:.6e}")
            ratio = self.error_taylor / max(1e-14, self.error_cuadratico_medio)
            lineas.append(f"  Ventaja de Hilbert en L^2: Taylor tiene {ratio:.1f}x mas error cuadratico")
        return "\n".join(lineas)


def _resolver_sistema_lineal(A: list[list[float]], b: list[float]) -> list[float]:
    """Eliminación Gaussiana con pivoteo parcial."""
    n = len(b)
    M = [A[i][:] + [b[i]] for i in range(n)]
    for i in range(n):
        max_row = i
        max_val = abs(M[i][i])
        for r in range(i + 1, n):
            if abs(M[r][i]) > max_val:
                max_val = abs(M[r][i])
                max_row = r
        if max_row != i:
            M[i], M[max_row] = M[max_row], M[i]
        pivote = M[i][i]
        if abs(pivote) < 1e-14:
            continue
        for r in range(i + 1, n):
            factor = M[r][i] / pivote
            for c in range(i, n + 1):
                M[r][c] -= factor * M[i][c]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        s = sum(M[i][j] * x[j] for j in range(i + 1, n))
        x[i] = (M[i][n] - s) / M[i][i]
    return x


def _coeficientes_a_polinomio_str(coefs: list[float], var: str = "x") -> str:
    """Convierte coeficientes [c0, c1, ..., cn] a formato legible c0 + c1*x + ..."""
    terminos = []
    for k, c in enumerate(coefs):
        if abs(c) < 1e-9:
            continue
        c_str = f"{c:.6f}".rstrip("0").rstrip(".")
        if k == 0:
            terminos.append(c_str)
        elif k == 1:
            terminos.append(f"{c_str}*{var}" if c_str != "1" else var)
        else:
            terminos.append(f"{c_str}*{var}^{k}" if c_str != "1" else f"{var}^{k}")
    if not terminos:
        return "0"
    res = terminos[0]
    for t in terminos[1:]:
        if t.startswith("-"):
            res += " - " + t[1:]
        else:
            res += " + " + t
    return res


def proyeccion_l2(f_str: str, a: float, b: float, grado: int = 2,
                  var: str = "x", comparar_taylor: bool = True,
                  trace: Trace | None = None) -> ResultadoHilbert:
    """Calcula la mejor aproximación de f(x) en L²[a, b] mediante proyección ortogonal."""
    trace = trace if trace is not None else Trace()
    if a >= b:
        raise _error("BAD_INPUT", f"el intervalo [a, b] debe ser válido con a < b, dados a={a}, b={b}")
    if grado < 0 or grado > 8:
        raise _error("BAD_INPUT", f"el grado debe estar entre 0 y 8, dado grado={grado}")

    f_expr = mvexpr_parser.parse(f_str)

    def f_eval(x_val: float) -> float:
        v = mvexpr_evaluacion_especiales.valor_real(f_expr, {var: x_val})
        if v is None:
            raise _error("BAD_INPUT", f"f no está definida en {var} = {x_val:.6g} del intervalo")
        return float(v)

    trace.metodo(
        "hilbert.proyeccion",
        f"Proyección ortogonal de f({var}) = {f_str} en el espacio de Hilbert L²[{a}, {b}] sobre polinomios de grado ≤ {grado}",
        why="El teorema de la mejor aproximación garantiza que la proyección ortogonal minimiza la distancia cuadrática media ||f - f_a||²",
    )

    # 1. Construir base monómica y aplicar Gram-Schmidt en L²[a, b]
    # Representamos polinomios por sus coeficientes en potencias de x: [c0, c1, ..., ck]
    phi_coefs: list[list[float]] = []
    normas_cuadradas: list[float] = []

    def poly_eval(coefs: list[float], x_val: float) -> float:
        return sum(c * (x_val ** i) for i, c in enumerate(coefs))

    for k in range(grado + 1):
        # Monomio y_k(x) = x^k
        yk_coefs = [0.0] * (k + 1)
        yk_coefs[k] = 1.0

        current_phi = [c for c in yk_coefs]

        # Restar proyecciones sobre los anteriores
        for j in range(k):
            phi_j = phi_coefs[j]
            n2_j = normas_cuadradas[j]

            # Producto escalar ⟨y_k, ϕ_j⟩ = ∫_a^b x^k · ϕ_j(x) dx
            prod = cuadratura_l2(lambda x, k=k, pj=phi_j: (x ** k) * poly_eval(pj, x), a, b)
            factor = prod / n2_j

            # current_phi -= factor * phi_j
            for idx, c in enumerate(phi_j):
                current_phi[idx] -= factor * c

        n2 = cuadratura_l2(lambda x, cp=current_phi: poly_eval(cp, x) ** 2, a, b)
        phi_coefs.append(current_phi)
        normas_cuadradas.append(n2)

    base_strings = [_coeficientes_a_polinomio_str(c, var) for c in phi_coefs]
    trace.regla("hilbert.gram_schmidt", f"Base ortogonal construida en [{a}, {b}]: " + ", ".join(base_strings))

    # 2. Coeficientes de Fourier generalizados λ_k = ⟨f, ϕ_k⟩ / ||ϕ_k||²
    coefs_fourier: list[float] = []
    fa_coefs = [0.0] * (grado + 1)

    for k in range(grado + 1):
        phi_k = phi_coefs[k]
        n2_k = normas_cuadradas[k]
        prod_f = cuadratura_l2(lambda x, pk=phi_k: f_eval(x) * poly_eval(pk, x), a, b)
        lam_k = prod_f / n2_k
        coefs_fourier.append(lam_k)

        # fa(x) = ∑ λ_k ϕ_k(x)
        for idx, c in enumerate(phi_k):
            fa_coefs[idx] += lam_k * c

    polinomio_aprox_str = _coeficientes_a_polinomio_str(fa_coefs, var)
    trace.regla("hilbert.fourier_coefs", f"Coeficientes de Fourier: {[round(c, 6) for c in coefs_fourier]}")
    trace.regla("hilbert.mejor_aproximacion", f"f_a({var}) = {polinomio_aprox_str}")

    # 3. Error cuadrático medio: ||f - f_a||²
    # Camino 1: Bessel / Parseval ||f||² - ∑ |λ_k|² ||ϕ_k||²
    norma2_f = cuadratura_l2(lambda x: f_eval(x) ** 2, a, b)
    energia_proy = sum((lam ** 2) * n2 for lam, n2 in zip(coefs_fourier, normas_cuadradas))
    ecm_parseval = max(0.0, norma2_f - energia_proy)

    # Camino 2: Integración directa del residuo ∫_a^b (f(x) - f_a(x))² dx
    ecm_directo = cuadratura_l2(lambda x: (f_eval(x) - poly_eval(fa_coefs, x)) ** 2, a, b)

    # Comprobación de ortogonalidad del residuo: ⟨f - f_a, ϕ_k⟩ ≈ 0
    residuos_ortogonales = True
    for k in range(grado + 1):
        prod_res = cuadratura_l2(lambda x, pk=phi_coefs[k]: (f_eval(x) - poly_eval(fa_coefs, x)) * poly_eval(pk, x), a, b)
        if abs(prod_res) > 1e-6:
            residuos_ortogonales = False

    # 4. Comparación con Taylor (si procede)
    poly_taylor_str = None
    error_taylor = None
    if comparar_taylor:
        # Taylor en x0 = (a + b) / 2 o en 0 si 0 está en [a, b]
        x0 = 0.0 if (a <= 0.0 <= b) else a
        taylor_coefs = [0.0] * (grado + 1)
        d_expr = f_expr
        for k in range(grado + 1):
            val_d = float(mvexpr_evaluacion_especiales.valor_real(d_expr, {var: x0}))
            taylor_coefs[k] = val_d / math.factorial(k)
            d_expr = limites_pliega_tasas._limpio(DM.differentiate(d_expr, var))

        # Convertir Taylor en potencias de (x - x0) a potencias de x
        t_expanded = [0.0] * (grado + 1)
        for k, tk in enumerate(taylor_coefs):
            # tk * (x - x0)^k = tk * ∑ binom(k, j) x^j (-x0)^(k-j)
            for j in range(k + 1):
                comb = math.comb(k, j)
                t_expanded[j] += tk * comb * ((-x0) ** (k - j))

        poly_taylor_str = _coeficientes_a_polinomio_str(t_expanded, var)
        error_taylor = cuadratura_l2(lambda x: (f_eval(x) - poly_eval(t_expanded, x)) ** 2, a, b)
        trace.regla("hilbert.comparacion_taylor",
                    f"Taylor p_{grado}({var}) = {poly_taylor_str} en {var}_0={x0} con ||f - p_{grado}||^2 = {error_taylor:.6e}")

    diff_ecm = abs(ecm_parseval - ecm_directo)
    verificado = diff_ecm < 1e-5 and residuos_ortogonales
    sello = V.Seal(
        V.VERIFIED if verificado else V.NUMERIC_ONLY,
        "ortogonalidad estricta del residuo <f - f_a, phi_k> = 0 y teorema de Pitagoras en L^2",
        f"ECM_Parseval={ecm_parseval:.6e}, ECM_Directo={ecm_directo:.6e}, diff={diff_ecm:.2e}",
    )

    return ResultadoHilbert(
        funcion=f_str,
        intervalo=(float(a), float(b)),
        grado=grado,
        base_ortogonal=base_strings,
        normas_cuadradas=normas_cuadradas,
        coeficientes_fourier=coefs_fourier,
        polinomio_aproximacion=polinomio_aprox_str,
        error_cuadratico_medio=ecm_directo,
        polinomio_taylor=poly_taylor_str,
        error_taylor=error_taylor,
        traza=trace,
        sello=sello,
    )
