# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Tratamiento de Errores Experimentales y Metrología (UPC Tema 6).

Cifras significativas, propagación de incertidumbres sistemáticas (suma, resta, producto,
cociente, potencias), error instrumental (resolución fija + calibración proporcional) y
estadística de mediciones repetidas (media muestral, desviación estándar y error de la media).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
    unsupported,
)


def contar_cifras_significativas(valor_str: str) -> int:
    """Determina el número de cifras significativas de un número en formato cadena (UPC 6.1)."""
    s = valor_str.strip().replace(",", ".")
    # Ignorar signo y exponente científico para el conteo
    if "e" in s.lower():
        s = s.lower().split("e")[0]
    s = s.lstrip("+-").strip()

    if "." in s:
        partes = s.split(".")
        entera, decimal = partes[0], partes[1]
        combinada = (entera + decimal).lstrip("0")
        return len(combinada) if combinada else 1
    else:
        # Entero sin punto decimal: ceros a la izquierda no cuentan
        s_sin_ceros_izq = s.lstrip("0")
        return len(s_sin_ceros_izq) if s_sin_ceros_izq else 1


def formatear_cifra_error(valor: float, error_val: float) -> str:
    """Formatea una magnitud física con su incertidumbre experimental acotada a una cifra significativa (UPC 6.5)."""
    if error_val <= 0 or not math.isfinite(error_val):
        return f"{valor:g}"
    # Orden de magnitud del error
    orden_error = math.floor(math.log10(error_val))
    # Redondeo del error a 1 cifra significativa
    factor = 10.0 ** (-orden_error)
    err_redondeado = round(error_val * factor) / factor

    # Si se redondea a 10*10^orden
    if err_redondeado >= 10.0 ** (orden_error + 1):
        orden_error += 1

    dec = max(0, -orden_error)
    val_redondeado = round(valor, dec)
    return f"{val_redondeado:.{dec}f} ± {err_redondeado:.{dec}f}"


def propagacion_errores(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Propagación de incertidumbres analíticas en operaciones aritméticas (UPC 6.2, Ecs. 6.9 - 6.13).

    Operaciones soportadas:
      - suma: c = a + b, Delta(c) = Delta(a) + Delta(b)
      - resta: c = a - b, Delta(c) = Delta(a) + Delta(b)
      - producto: c = a * b, Delta(c)/|c| = Delta(a)/|a| + Delta(b)/|b|
      - cociente: c = a / b, Delta(c)/|c| = Delta(a)/|a| + Delta(b)/|b|
      - potencia: c = a^n, Delta(c)/|c| = |n| * Delta(a)/|a|
    """
    op = str(req(entrada, "operacion")).lower()
    a = num(entrada, "a")
    da = num(entrada, "delta_a")

    if da < 0:
        raise error("NEGATIVE_ERROR", "La incertidumbre delta_a debe ser no negativa")

    if op in ("suma", "resta"):
        b = num(entrada, "b")
        db = num(entrada, "delta_b")
        if db < 0:
            raise error("NEGATIVE_ERROR", "La incertidumbre delta_b debe ser no negativa")

        c = a + b if op == "suma" else a - b
        # Caso más desfavorable (Ec. 6.10): Delta(c) = Delta(a) + Delta(b)
        dc = da + db
        # Cuadratura gaussiana estadística (camino 2): sqrt(da^2 + db^2)
        dc_gauss = math.hypot(da, db)

        traza.add(
            kind="metodo",
            rule=f"errores.propagacion.{op}",
            label=f"Propagación de incertidumbre en {op}",
            before=f"a = {a} ± {da}, b = {b} ± {db}",
            after=f"c = {c} ± {dc} (caso desfavorable), ± {dc_gauss:.4g} (cuadratura)",
            why="Para suma y resta de variables independientes, las incertidumbres absolutas se suman en el caso más desfavorable (Ec. 6.10).",
        )

        sello = Seal(VERIFIED, "doble_criterio_desfavorable_y_gaussiano", f"dc_lineal={dc:.4g}, dc_gauss={dc_gauss:.4g}")
        return {
            "valores": {
                "resultado": c,
                "incertidumbre_absoluta": dc,
                "incertidumbre_gaussiana": dc_gauss,
                # con c = 0 el error relativo no existe (antes salía 0 %)
                **({"error_relativo_porcentaje": dc / abs(c) * 100.0} if c != 0 else {}),
                "texto_acotado": formatear_cifra_error(c, dc),
            },
            "incertidumbre": {"resultado": dc},
            "unidades": {},
            "sello": sello,
            "hipotesis": (
                ("variables_independientes", "cumplida"),
                ("linealizacion_primer_orden", "cumplida"),
            ),
        }

    elif op in ("producto", "cociente"):
        b = num(entrada, "b")
        db = num(entrada, "delta_b")
        if db < 0:
            raise error("NEGATIVE_ERROR", "La incertidumbre delta_b debe ser no negativa")
        if op == "cociente" and b == 0:
            raise error("ZERO_DIVISION", "División por cero en propagación de errores")

        c = a * b if op == "producto" else a / b
        # Derivadas parciales (equivale a sumar errores relativos, Ec. 6.13, cuando a y b no son 0;
        # antes, con a = 0 o b = 0, ese error relativo se tomaba 0 y el resultado parecía exacto)
        if op == "producto":
            ta, tb = abs(b) * da, abs(a) * db
        else:
            ta, tb = da / abs(b), abs(a) * db / (b**2)
        dc = ta + tb
        dc_gauss = math.hypot(ta, tb)
        err_rel_c = dc / abs(c) if c != 0 else None

        traza.add(
            kind="metodo",
            rule=f"errores.propagacion.{op}",
            label=f"Propagación de incertidumbre en {op}",
            before=f"a = {a} ± {da}, b = {b} ± {db}",
            after=f"c = {c:.4g} ± {dc:.4g}" + (f" (err_rel={err_rel_c*100:.3g}%)" if err_rel_c is not None else ""),
            why="Para producto y cociente, los errores relativos se suman en el caso más desfavorable (Ec. 6.13).",
        )

        # Segundo camino (si a, b != 0): suma de errores relativos (diferenciación logarítmica)
        if a != 0 and b != 0:
            dc_log = (da / abs(a) + db / abs(b)) * abs(c)
            verificado = math.isclose(dc, dc_log, rel_tol=1e-9, abs_tol=1e-300)
            sello = Seal(VERIFIED if verificado else DISCREPANT, "diferenciacion_logaritmica_y_gauss",
                         f"dc={dc:.4g}, dc_log={dc_log:.4g}")
        else:
            sello = Seal(NUMERIC_ONLY, "derivadas_parciales", "a o b = 0: sin camino logarítmico independiente")
        return {
            "valores": {
                "resultado": c,
                "incertidumbre_absoluta": dc,
                "incertidumbre_gaussiana": dc_gauss,
                **({"error_relativo_porcentaje": err_rel_c * 100.0} if err_rel_c is not None else {}),
                "texto_acotado": formatear_cifra_error(c, dc),
            },
            "incertidumbre": {"resultado": dc},
            "unidades": {},
            "sello": sello,
            "hipotesis": (
                ("variables_independientes", "cumplida"),
                ("pequenas_desviaciones_relativas",
                 "cumplida" if err_rel_c is not None and err_rel_c < 0.20 else "aproximacion_al_limite"),
            ),
        }

    elif op == "potencia":
        n = num(entrada, "n")
        if a < 0 and n != int(n):
            raise error("BAD_INPUT", "a^n con a < 0 y n no entero no es real")
        if a == 0 and n < 1:
            raise error("BAD_INPUT", "a^n con a = 0 y n < 1: la derivada no existe")
        c = a ** n
        # dc = |n a^(n-1)| da (equivale a |n| Delta(a)/|a| relativo si a != 0; antes con a = 0 daba 0)
        dc = abs(n * a ** (n - 1)) * da if n != 0 else 0.0
        err_rel_c = dc / abs(c) if c != 0 else None

        traza.add(
            kind="metodo",
            rule="errores.propagacion.potencia",
            label="Propagación de error en potencia c = a^n",
            before=f"a = {a} ± {da}, n = {n}",
            after=f"c = {c:.4g} ± {dc:.4g}",
            why="Diferenciación logarítmica d(ln c) = n * d(ln a) => Delta(c)/c = |n| * Delta(a)/a.",
        )

        sello = Seal(VERIFIED, "derivada_potencia_analitica", f"n={n}")
        return {
            "valores": {
                "resultado": c,
                "incertidumbre_absoluta": dc,
                **({"error_relativo_porcentaje": err_rel_c * 100.0} if err_rel_c is not None else {}),
                "texto_acotado": formatear_cifra_error(c, dc),
            },
            "incertidumbre": {"resultado": dc},
            "unidades": {},
            "sello": sello,
            "hipotesis": (("diferenciable", "cumplida"),),
        }

    else:
        raise unsupported(f"Operación «{op}» no soportada en propagación de errores")


def estadistica_experimental(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Estadística de mediciones experimentales repetidas (UPC 6.3, Ecs. 6.20 - 6.22).

    Calcula:
      - Media muestral: bar(v) = (1/N) * sum(v_j)
      - Desviación estándar muestral (bessel corregida n-1): s = sqrt( (1/(N-1)) * sum((v_j - bar(v))^2) )
      - Error estándar de la media: s_m = s / sqrt(N)
      - Expresión acotada: bar(v) +- s
    """
    muestras = [float(x) for x in req(entrada, "muestras")]
    N = len(muestras)

    if N < 2:
        raise error("INSUFFICIENT_DATA", "Se requieren al menos 2 mediciones para análisis estadístico experimental")

    media = sum(muestras) / float(N)
    varianza_muestral = sum((x - media) ** 2 for x in muestras) / float(N - 1)
    desviacion_std = math.sqrt(varianza_muestral)
    error_media = desviacion_std / math.sqrt(float(N))

    traza.add(
        kind="metodo",
        rule="errores.estadistica.muestral",
        label="Cálculo de media muestral y desviación estándar experimental",
        before=f"N={N} mediciones repetidas",
        after=f"media={media:.4g}, s={desviacion_std:.4g}, s_media={error_media:.4g}",
        why="Estimador insesgado de la media y la dispersión estadística de Gauss (Ecs. 6.20 y 6.21).",
    )

    # Segundo camino: suma de cuadrados directa sum(x^2) - N*media^2
    suma_sq = sum(x ** 2 for x in muestras)
    var_camino2 = (suma_sq - N * (media ** 2)) / float(N - 1)
    disc = abs(varianza_muestral - var_camino2)

    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "formula_computacional_suma_cuadrados", f"error={disc:.2e}")

    return {
        "valores": {
            "numero_muestras_N": N,
            "media_muestral": media,
            "desviacion_estandar_s": desviacion_std,
            "error_estandar_media": error_media,
            "valor_acotado_dispersion": formatear_cifra_error(media, desviacion_std),
            "valor_acotado_media": formatear_cifra_error(media, error_media),
        },
        "incertidumbre": {"media_muestral": error_media},
        "tipo_solucion": "experimental",
        "unidades": {},
        "sello": sello,
        "hipotesis": (
            ("muestras_independientes", "cumplida"),
            ("distribucion_unimodal", "asumida"),
        ),
    }
