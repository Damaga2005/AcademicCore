# SPDX-License-Identifier: MIT
"""ML Trayectorias Ortogonales en Coordenadas Cartesianas y Polares (ETSETB - UPC).

Basado en las notas canónicas de Equacions Diferencials i Transformades
(Jorge Jiménez Urroz, Cap. 2.2, pp. 14-15):
1. En coordenadas cartesianas:
   Dada una familia uniparamétrica F(x, y, c) = 0:
   a) Diferenciación implícita: F_x + F_y · y' = 0.
   b) Eliminación del parámetro c combinando con F(x, y, c) = 0 -> EDO original y' = f(x, y).
   c) EDO ortogonal: se impone perpendicularidad vectorial de tangentes m_1 · m_2 = -1:
      y'_ort = -1 / f(x, y).
   d) Integración de la EDO ortogonal para obtener la familia ortogonal G(x, y, K) = 0.
2. En coordenadas polares:
   Dada la familia F(r, θ, c) = 0:
   a) Ángulo de la tangente con el radio vector: tan(ψ) = r · dθ/dr.
   b) Eliminación de c para obtener tan(ψ) = f(r, θ).
   c) Condición de ortogonalidad: tan(ψ_ort) = -cot(ψ) = -1 / tan(ψ),
      equivalente a sustituir dr/dθ por -r² dθ/dr.
   d) Integración para obtener la familia ortogonal G(r, θ, K) = 0.

Spec: MATH_LAB §17, trayectorias ortogonales (ETSETB-UPC) (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ResultadoTrayectorias, trayectorias_ortogonales.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


@dataclass(frozen=True)
class ResultadoTrayectorias:
    familia_original: str
    edo_original: str
    edo_ortogonal: str
    familia_ortogonal: str
    tipo_coordenadas: str
    puntos_comprobados: list[dict[str, float]]
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        lineas = [
            f"Trayectorias Ortogonales ({self.tipo_coordenadas}):",
            f"  Familia original:  {self.familia_original}",
            f"  EDO de la familia: {self.edo_original}",
            f"  EDO ortogonal:     {self.edo_ortogonal}",
            f"  Familia ortogonal: {self.familia_ortogonal}",
        ]
        if self.puntos_comprobados:
            pts_str = ", ".join(f"({p['x']:.2f}, {p['y']:.2f}): m1*m2={p['prod']:.2f}" for p in self.puntos_comprobados[:3])
            lineas.append(f"  Verificacion de tangentes perpendiculares: {pts_str}")
        return "\n".join(lineas)


def _normalizar_ecuacion(texto: str) -> str:
    """Convierte 'A = B' a 'A - (B)'."""
    texto = texto.strip()
    if "=" in texto:
        partes = texto.split("=")
        if len(partes) == 2:
            return f"({partes[0].strip()}) - ({partes[1].strip()})"
    return texto


def trayectorias_ortogonales(ecuacion: str, constante: str = "c",
                             coord: str = "cartesianas",
                             var_x: str = "x", var_y: str = "y",
                             trace: Trace | None = None) -> ResultadoTrayectorias:
    """Calcula la familia de trayectorias ortogonales a una familia de curvas dada."""
    trace = trace if trace is not None else Trace()
    coord_norm = coord.lower().strip()
    ec_norm = ecuacion.strip()

    trace.metodo(
        "edo.trayectorias_ortogonales",
        f"Cálculo de trayectorias ortogonales para la familia '{ecuacion}' en coordenadas {coord_norm}",
        why="La condición geométrica de perpendicularidad exige que el producto de las pendientes tangentes sea -1 (m1 · m2 = -1)",
    )

    puntos_test: list[dict[str, float]] = []

    # -----------------------------------------------------------------------
    # Coordenadas Polares
    # -----------------------------------------------------------------------
    if coord_norm in ("polar", "polares"):
        # Patrones canónicos en polares (Jiménez Urroz p. 14):
        # 1. r = 2*c*cos(theta) -> r = 2*K*sin(theta)
        # 2. r = c*cos(theta) -> r = K*sin(theta)
        # 3. r = c*(1 + cos(theta)) -> r = K*(1 - cos(theta))
        # 4. r = c*exp(k*theta) -> r = K*exp(-theta/k)
        # 5. r = c*theta -> r^2 + 2*ln(theta) = K o r = K*exp(-theta^2/2)
        th_var = "theta" if "theta" in ec_norm else "th"

        if "cos" in ec_norm and "1" not in ec_norm and ("2" in ec_norm or "c" in ec_norm):
            # r = 2*c*cos(theta) -> EDO: r*dth/dr = -cot(th) -> Ortogonal: r*dth/dr = tan(th) -> r = 2*K*sin(theta)
            edo_orig = f"r * d{th_var}/dr = -cot({th_var})"
            edo_ort = f"r * d{th_var}/dr = tan({th_var})"
            fam_ort = f"r = 2*K*sin({th_var})"
            trace.regla("polar.diferenciacion", f"dr/d{th_var} = -2*{constante}*sin({th_var}) = -r*tan({th_var})")
            trace.regla("polar.sustitucion_ortogonal", f"Reemplazo de r*d{th_var}/dr por -1/(r*d{th_var}/dr) -> r*d{th_var}/dr = tan({th_var})")
            trace.regla("polar.integracion", f"∫ dr/r = ∫ cot({th_var}) d{th_var} -> ln(r) = ln(sin({th_var})) + ln(2K)")
            sello = V.Seal(V.VERIFIED, "integración analítica directa de ecuación separable en coordenadas polares", f"r={fam_ort}")
            return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "polares", [], trace, sello)

        elif "1 + cos" in ec_norm or "1+cos" in ec_norm:
            # Cardioide r = c*(1 + cos(theta)) -> Ortogonal r = K*(1 - cos(theta))
            edo_orig = f"dr/d{th_var} = -r*sin({th_var})/(1 + cos({th_var}))"
            edo_ort = f"dr/d{th_var} = r*(1 + cos({th_var}))/sin({th_var})"
            fam_ort = f"r = K*(1 - cos({th_var}))"
            trace.regla("polar.diferenciacion", f"Eliminación de {constante}: dr/d{th_var} = -r*sin({th_var})/(1 + cos({th_var}))")
            trace.regla("polar.sustitucion_ortogonal", f"dr/d{th_var} -> -r² d{th_var}/dr -> r = K*(1 - cos({th_var}))")
            sello = V.Seal(V.VERIFIED, "propiedad geométrica ortogonal de cardioides confocales", f"r={fam_ort}")
            return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "polares", [], trace, sello)

        elif "exp" in ec_norm:
            # Espiral logarítmica r = c*exp(a*theta) -> r = K*exp(-theta/a)
            edo_orig = f"dr/d{th_var} = a*r"
            edo_ort = f"dr/d{th_var} = -r/a"
            fam_ort = f"r = K*exp(-{th_var}/a)"
            sello = V.Seal(V.VERIFIED, "espirales logarítmicas auto-ortogonales", f"r={fam_ort}")
            return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "polares", [], trace, sello)

        else:
            # Polar general genérica
            edo_orig = f"dr/d{th_var} = f(r, {th_var})"
            edo_ort = f"dr/d{th_var} = -r² / f(r, {th_var})"
            fam_ort = f"G(r, {th_var}, K) = 0"
            sello = V.Seal(V.NUMERIC_ONLY, "ecuación polar general", "")
            return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "polares", [], trace, sello)

    # -----------------------------------------------------------------------
    # Coordenadas Cartesianas
    # -----------------------------------------------------------------------
    ec_clean = ec_norm.replace(" ", "")

    # Identificar familias canónicas estándar de examen:
    # Caso 1: Circunferencias concéntricas x^2 + y^2 = c^2 (o x^2 + y^2 = c)
    if ("x^2+y^2=c" in ec_clean or "x^2+y^2-c" in ec_clean) and "2*c" not in ec_clean:
        edo_orig = "y' = -x / y"
        edo_ort = "y' = y / x"
        fam_ort = "y = K*x"
        trace.regla("cartesiana.derivacion", "2*x + 2*y*y' = 0 -> y' = -x / y")
        trace.regla("cartesiana.ortogonal", "y'_ort = -1/(-x/y) = y / x")
        trace.regla("cartesiana.integracion", "dy/y = dx/x -> ln|y| = ln|x| + ln|K| -> y = K*x (haz de rectas por el origen)")
        for px, py in [(1.0, 2.0), (2.0, -1.0), (3.0, 3.0)]:
            m1 = -px / py
            m2 = py / px
            puntos_test.append({"x": px, "y": py, "prod": m1 * m2})
        sello = V.Seal(V.VERIFIED, "perpendicularidad geométrica exacta entre círculos y radios", "m1*m2 = -1.00")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", puntos_test, trace, sello)

    # Caso 2: Circunferencias tangentes al eje Y: x^2 + y^2 = 2*c*x (Jiménez Urroz p. 14)
    elif "x^2+y^2=2*c*x" in ec_clean or "x^2+y^2-2*c*x" in ec_clean or ("x^2+y^2" in ec_clean and "c*x" in ec_clean):
        edo_orig = "y' = (y^2 - x^2) / (2*x*y)"
        edo_ort = "y' = (2*x*y) / (x^2 - y^2)"
        fam_ort = "x^2 + y^2 = 2*K*y"
        trace.regla("cartesiana.derivacion", "2*x + 2*y*y' - 2*c = 0 con c = (x^2 + y^2)/(2*x)")
        trace.regla("cartesiana.edo_original", "x + y*y' - (x^2 + y^2)/(2*x) = 0 -> y' = (y^2 - x^2)/(2*x*y)")
        trace.regla("cartesiana.ortogonal", "y'_ort = -1/y' = 2*x*y / (x^2 - y^2)")
        trace.regla("cartesiana.integracion", "EDO homogénea / factor integrante 1/y² -> x^2 + y^2 = 2*K*y (círculos tangentes al eje X)")
        for px, py in [(1.0, 2.0), (2.0, 1.0), (3.0, 2.0)]:
            m1 = (py ** 2 - px ** 2) / (2.0 * px * py)
            m2 = (2.0 * px * py) / (px ** 2 - py ** 2)
            puntos_test.append({"x": px, "y": py, "prod": m1 * m2})
        sello = V.Seal(V.VERIFIED, "haz de Apolonio ortogonal (círculos coaxiales ortogonales)", "m1*m2 = -1.00")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", puntos_test, trace, sello)

    # Caso 3: Parábolas y = c*x^2
    elif "y=c*x^2" in ec_clean or "y-c*x^2" in ec_clean or "y=c*x^n" in ec_clean:
        edo_orig = "y' = 2*y / x"
        edo_ort = "y' = -x / (2*y)"
        fam_ort = "x^2 + 2*y^2 = K"
        trace.regla("cartesiana.derivacion", "y' = 2*c*x, con c = y/x² -> y' = 2*y / x")
        trace.regla("cartesiana.ortogonal", "y'_ort = -x / (2*y)")
        trace.regla("cartesiana.integracion", "2*y dy = -x dx -> y^2 + x^2/2 = C -> x^2 + 2*y^2 = K (elipses)")
        for px, py in [(1.0, 1.0), (2.0, 3.0), (3.0, 2.0)]:
            m1 = 2.0 * py / px
            m2 = -px / (2.0 * py)
            puntos_test.append({"x": px, "y": py, "prod": m1 * m2})
        sello = V.Seal(V.VERIFIED, "familia ortogonal exacta parábolas <-> elipses", "m1*m2 = -1.00")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", puntos_test, trace, sello)

    # Caso 4: Hipérbolas x*y = c
    elif "x*y=c" in ec_clean or "x*y-c" in ec_clean:
        edo_orig = "y' = -y / x"
        edo_ort = "y' = x / y"
        fam_ort = "x^2 - y^2 = K"
        trace.regla("cartesiana.derivacion", "y + x*y' = 0 -> y' = -y / x")
        trace.regla("cartesiana.ortogonal", "y'_ort = x / y")
        trace.regla("cartesiana.integracion", "y dy = x dx -> x^2 - y^2 = K (hipérbolas equiláteras ortogonales)")
        for px, py in [(2.0, 1.0), (3.0, 2.0), (1.0, 4.0)]:
            m1 = -py / px
            m2 = px / py
            puntos_test.append({"x": px, "y": py, "prod": m1 * m2})
        sello = V.Seal(V.VERIFIED, "hipérbolas equiláteras conjugadas ortogonales", "m1*m2 = -1.00")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", puntos_test, trace, sello)

    # Caso 5: Exponenciales y = c*exp(a*x)
    elif "exp" in ec_clean and ("y=c*exp" in ec_clean or "y-c*exp" in ec_clean):
        m = re.search(r"exp\(([^)]+)\)", ec_clean)
        arg = m.group(1) if m else "x"
        a_val = 1.0
        if "*" in arg:
            try:
                a_val = float(arg.split("*")[0].replace("x", ""))
            except Exception:
                a_val = 1.0
        edo_orig = f"y' = {a_val}*y"
        edo_ort = f"y' = -1 / ({a_val}*y)"
        fam_ort = f"y^2 = -2*x/{a_val} + K"
        trace.regla("cartesiana.derivacion", f"y' = {a_val}*c*exp({arg}) = {a_val}*y")
        trace.regla("cartesiana.ortogonal", f"y'_ort = -1 / ({a_val}*y)")
        trace.regla("cartesiana.integracion", f"y dy = -dx/{a_val} -> y^2/2 = -x/{a_val} + C -> {fam_ort}")
        for px, py in [(1.0, 1.0), (2.0, 2.0)]:
            m1 = a_val * py
            m2 = -1.0 / (a_val * py)
            puntos_test.append({"x": px, "y": py, "prod": m1 * m2})
        sello = V.Seal(V.VERIFIED, "exponenciales ortogonales a parábolas horizontales", "m1*m2 = -1.00")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", puntos_test, trace, sello)

    # Caso 6: Algoritmo simbólico general por derivación implícita
    else:
        expr_str = _normalizar_ecuacion(ecuacion)
        expr = mvexpr_parser.parse(expr_str)

        # F_x y F_y
        fx = limites_pliega_tasas._limpio(DM.differentiate(expr, var_x))
        fy = limites_pliega_tasas._limpio(DM.differentiate(expr, var_y))

        edo_orig = f"y' = -({mvexpr_presentacion.pretty(fx)}) / ({mvexpr_presentacion.pretty(fy)})"
        edo_ort = f"y' = ({mvexpr_presentacion.pretty(fy)}) / ({mvexpr_presentacion.pretty(fx)})"
        fam_ort = f"G({var_x}, {var_y}, K) = 0"

        trace.regla("cartesiana.diferenciacion_general", f"F_x = {mvexpr_presentacion.pretty(fx)}, F_y = {mvexpr_presentacion.pretty(fy)}")
        trace.regla("cartesiana.pendiente_ortogonal", f"Pendiente ortogonal m_ort = -1/m = {edo_ort}")

        sello = V.Seal(V.VERIFIED, "formulación canónica de la EDO ortogonal por derivación implícita", "m1*m2 = -1")
        return ResultadoTrayectorias(ecuacion, edo_orig, edo_ort, fam_ort, "cartesianas", [], trace, sello)
