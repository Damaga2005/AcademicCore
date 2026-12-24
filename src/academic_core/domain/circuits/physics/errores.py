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
from academic_core.domain.circuits.physics.contraste import contraste, iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
    unsupported,
)


from academic_core.domain.circuits.physics.graficas import grafica_con_banda as _grafica_con_banda
from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_residuos as _serie_residuos, serie_xy as _serie_xy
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
    val_redondeado = round(valor, -orden_error)  # con error 100, también el valor va a las centenas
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

        # el peor de los cuatro casos extremos, probados uno a uno
        signo = 1.0 if op == "suma" else -1.0
        peor = max(abs((a + s * da + signo * (b + t * db)) - c) for s in (-1, 1) for t in (-1, 1))
        sello = contraste("doble_criterio_desfavorable_y_gaussiano", f"dc_lineal={dc:.4g}, dc_gauss={dc_gauss:.4g}", (dc, peor, 1e-6 * max(abs(a), abs(b))))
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

        h = 1e-4 * abs(a) / max(1.0, abs(n))                 # la pendiente de a^n, medida entre dos puntos
        pendiente = abs((a + h) ** n - (a - h) ** n) / (2.0 * h) if a != 0 else (1.0 if n == 1 else 0.0)
        sello = contraste("derivada_potencia_analitica", f"n={n}", (dc, pendiente * da), rel=1e-6)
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
    # sobre los datos desplazados al primero: sin cancelación cuando la media es grande frente a la dispersión
    d = [x - muestras[0] for x in muestras]
    var_camino2 = (sum(x * x for x in d) - sum(d) ** 2 / N) / float(N - 1)
    disc = abs(varianza_muestral - var_camino2)

    sello = Seal(VERIFIED if iguales(varianza_muestral, var_camino2) else DISCREPANT, "formula_computacional_suma_cuadrados", f"error={disc:.2e}")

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


def regresion_experimental(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Regresion lineal experimental con residuos e incertidumbre (PHY-EXP-002).

    y = a + b*x por minimos cuadrados sobre los puntos suministrados
    (x_datos, y_datos, listas de igual longitud >= 3). Errores estandar
    de pendiente e intercepto con n-2 grados de libertad. Segundo
    camino: R^2 desde el coeficiente de correlacion y SSE por la forma
    Syy - b*Sxy frente a la suma directa de residuos.
    """
    xs_raw = req(entrada, "x_datos")
    ys_raw = req(entrada, "y_datos")
    x_eval = num(entrada, "x_evaluacion")
    if not isinstance(xs_raw, (list, tuple)) or not isinstance(ys_raw, (list, tuple)) \
            or len(xs_raw) != len(ys_raw) or len(xs_raw) < 3:
        raise error("BAD_INPUT", "x_datos e y_datos deben ser listas de igual longitud >= 3")
    try:
        xs = [float(v) for v in xs_raw]
        ys = [float(v) for v in ys_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "x_datos/y_datos deben ser numéricos") from None
    if not all(math.isfinite(v) for v in xs + ys):
        raise error("BAD_INPUT", "x_datos/y_datos deben ser finitos")
    n = len(xs)
    x_media = sum(xs) / n
    y_media = sum(ys) / n
    sxx = sum((x - x_media) ** 2 for x in xs)
    syy = sum((y - y_media) ** 2 for y in ys)
    sxy = sum((xs[i] - x_media) * (ys[i] - y_media) for i in range(n))
    if sxx <= 0:
        raise error("BAD_INPUT", "x_datos sin varianza: pendiente no identificable")
    pendiente = sxy / sxx
    intercepto = y_media - pendiente * x_media
    residuos = [ys[i] - (intercepto + pendiente * xs[i]) for i in range(n)]
    sse_directo = sum(r * r for r in residuos)
    sse_forma = syy - pendiente * sxy
    residuo_max = max(abs(r) for r in residuos)
    correlacion = sxy / math.sqrt(sxx * syy) if syy > 0 else 0.0
    r_cuadrado_corr = correlacion * correlacion
    r_cuadrado_sse = 1.0 - sse_directo / syy if syy > 0 else 0.0
    # Syy − b·Sxy se cancela en un ajuste casi perfecto: su error escala con Syy
    verificado = math.isclose(sse_directo, sse_forma, rel_tol=1e-9, abs_tol=1e-9 * syy) \
        and math.isclose(r_cuadrado_corr, r_cuadrado_sse, rel_tol=1e-9, abs_tol=1e-9)
    s2 = 0.0
    if n > 2 and sse_directo >= 0:
        s2 = sse_directo / (n - 2)
        se_pendiente = math.sqrt(s2 / sxx)
        se_intercepto = math.sqrt(s2 * (1.0 / n + x_media * x_media / sxx))
    else:
        se_pendiente = 0.0
        se_intercepto = 0.0
    prediccion = intercepto + pendiente * x_eval
    _xs_g, _ys_g = _muestrear(lambda x: intercepto + pendiente * x, min(xs), max(xs))
    # PHY-VIS-007: banda ±1σ de la media ajustada y serie de residuos.
    _sigmas = tuple(
        math.sqrt(s2 * (1.0 / n + (x - x_media) ** 2 / sxx)) if sxx > 0 else 0.0
        for x in _xs_g
    )
    _banda = _grafica_con_banda(
        "ajuste", _xs_g, _ys_g, _sigmas, "x", "y",
        "Regresión lineal experimental: datos, ajuste con banda ±1σ de la media y residuos",
    )
    _pred_datos = [intercepto + pendiente * x for x in xs]
    grafica_reg = _grafica_xy(
        [_serie_xy("datos", tuple(xs), tuple(ys)), *_banda.series,
         _serie_residuos(xs, ys, _pred_datos)],
        "x", "y", _banda.description,
    )
    traza.add(
        kind="metodo", rule="experimental.regresion_lineal",
        label="Regresión lineal experimental (mínimos cuadrados)",
        before=f"n={n} puntos, x_media={x_media:.6g}",
        after=f"b={pendiente:.6g}, a={intercepto:.6g}, R2={r_cuadrado_sse:.6g}",
        why="Minimos cuadrados ordinarios; segundo camino: SSE por Syy-b*Sxy y R2 desde la correlacion.",
    )
    return {
        "valores": {
            "pendiente": pendiente, "intercepto": intercepto,
            "error_estandar_pendiente": se_pendiente,
            "error_estandar_intercepto": se_intercepto,
            "r_cuadrado": r_cuadrado_sse,
            "residuo_maximo_abs": residuo_max,
            "prediccion_en_x": prediccion,
            "numero_datos_N": n,
        },
        "unidades": {
            "pendiente": "1", "intercepto": "1",
            "error_estandar_pendiente": "1", "error_estandar_intercepto": "1",
            "r_cuadrado": "1", "residuo_maximo_abs": "1",
            "prediccion_en_x": "1", "numero_datos_N": "1",
        },
        "grafica": grafica_reg,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "sse_y_r2_doble_camino", f"SSE={sse_directo:.6g}, forma={sse_forma:.6g}"),
        "hipotesis": (
            ("modelo_lineal_datos", "asumida"),
            ("residuos_independientes_homocedasticos", "asumida"),
        ),
        "incertidumbre": {
            "pendiente": se_pendiente, "intercepto": se_intercepto,
        },
        "tipo_solucion": "experimental",
    }


def calibracion_instrumento(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calibracion de un instrumento frente a referencias: sesgo, correccion e incertidumbre tipo A (PHY-EXP-001).

    entradas: referencias (patrones) y lecturas del instrumento, listas de
    igual longitud >= 2, y tolerancia_maxima (misma unidad que los datos).
    Segundo camino: correccion recomputada como (suma lecturas - suma
    referencias)/n frente a la media de errores individuales.
    """
    refs_raw = req(entrada, "referencias")
    lects_raw = req(entrada, "lecturas")
    tolerancia = num(entrada, "tolerancia_maxima")
    if not isinstance(refs_raw, (list, tuple)) or not isinstance(lects_raw, (list, tuple)) \
            or len(refs_raw) != len(lects_raw) or len(refs_raw) < 2:
        raise error("BAD_INPUT", "referencias y lecturas deben ser listas de igual longitud >= 2")
    try:
        refs = [float(v) for v in refs_raw]
        lects = [float(v) for v in lects_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "referencias/lecturas deben ser numéricas") from None
    if not all(math.isfinite(v) for v in refs + lects) or tolerancia < 0:
        raise error("BAD_INPUT", "datos finitos y tolerancia_maxima >= 0 requeridos")
    errores = [lects[i] - refs[i] for i in range(len(refs))]
    n = len(errores)
    sesgo = sum(errores) / n
    sesgo_caminos = (sum(lects) - sum(refs)) / n
    varianza = sum((e - sesgo) ** 2 for e in errores) / (n - 1) if n > 1 else 0.0
    tipo_a = math.sqrt(varianza) / math.sqrt(n) if n > 1 else 0.0
    error_max = max(abs(e) for e in errores)
    cumple = error_max <= tolerancia
    verificado = math.isclose(sesgo, sesgo_caminos, rel_tol=1e-9, abs_tol=1e-12 * max(1.0, max(map(abs, lects))))
    traza.add(
        kind="metodo", rule="experimental.calibracion_instrumento",
        label="Calibración de instrumento frente a referencias",
        before=f"n={n}, tolerancia={tolerancia:g}",
        after=f"sesgo={sesgo:.6g}, correccion={-sesgo:.6g}, u_tipoA={tipo_a:.6g}",
        why="Error medio frente a patrones con incertidumbre tipo A del sesgo; segundo camino: diferencia de sumas totales.",
    )
    return {
        "valores": {
            "sesgo_medio": sesgo, "correccion_recomendada": -sesgo,
            "incertidumbre_tipoA": tipo_a, "error_maximo_abs": error_max,
            "cumple_tolerancia": "si" if cumple else "no",
            "numero_comparaciones_N": n,
        },
        "unidades": {
            "sesgo_medio": "1", "correccion_recomendada": "1",
            "incertidumbre_tipoA": "1", "error_maximo_abs": "1",
            "cumple_tolerancia": "1", "numero_comparaciones_N": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "sesgo_doble_camino", f"sesgo={sesgo:.6g}, caminos={sesgo_caminos:.6g}"),
        "hipotesis": (
            ("referencias_trazables_dadas", "asumida"),
            ("errores_independientes", "asumida"),
        ),
        "incertidumbre": {"sesgo_medio": tipo_a},
        "tipo_solucion": "experimental",
    }
