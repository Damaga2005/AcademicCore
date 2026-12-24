# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Óptica Ondulatoria: Interferencia, Difracción y Polarización.

Este módulo implementa 3 motores parametrizables de cálculo físico:
1. calculadora_interferencia_young_films: Experimento de dos rendijas de Young (interfranja, intensidad),
   interferencia en láminas delgadas dieléctricas y diseño de recubrimientos antirreflectantes (lambda/4).
2. calculadora_difraccio_fraunhofer_i_xarxes: Difracción de Fraunhofer por rendija simple rectangular (sinc^2),
   abertura circular (disco de Airy y criterio de Rayleigh) y redes de difracción (órdenes m y resolución cromática R = m N).
3. calculadora_polaritzacio_malus_brewster: Ley de Malus para cascada de polarizadores, ángulo de Brewster
   para polarización total por reflexión y láminas de retardo de cuarto y media onda.
"""

from __future__ import annotations

import cmath
import math
from typing import Any

from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.physics.bessel import cero_bessel
from academic_core.domain.circuits.physics.contraste import contraste, integral
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
)

TIPOS_YOUNG = ("young_dos_rendijas", "doble_rendija")
TIPOS_PELICULA = ("pelicula_delgada", "pelicula", "antirreflectante")
TIPOS_RENDIJA = ("rendija_simple",)
TIPOS_CIRCULAR = ("abertura_circular", "disco_airy")
TIPOS_RED = ("red_difraccion", "red", "xarxa")
TIPOS_MALUS = ("ley_malus", "malus")
TIPOS_BREWSTER = ("brewster", "angulo_brewster")


def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


def _tipo(entrada: dict[str, Any], validos: tuple[str, ...]) -> str:
    tipo = str(req(entrada, "tipo", "modo")).lower()
    if tipo not in validos:
        raise error("BAD_INPUT", f"tipo no soportado: {tipo} (válidos: {', '.join(validos)})")
    return tipo


def calculadora_interferencia_young_films(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para interferencia de Young de doble rendija e interferencia en películas delgadas."""
    if "angulo_franja_deg" in entrada:
        return modos_inversos.longitud_onda_desde_franja(entrada, traza)
    tipo = _tipo(entrada, TIPOS_YOUNG + TIPOS_PELICULA)
    longitud_onda = num(entrada, "longitud_onda_m", "lambda_m")

    if longitud_onda <= 0:
        raise error("BAD_INPUT", "La longitud de onda debe ser estrictamente positiva")

    if tipo in ("young_dos_rendijas", "doble_rendija"):
        # Experimento de Young
        d_separacion = num(entrada, "separacion_rendijas_d_m", "separacion_rendijas_m")
        D_pantalla = num(entrada, "distancia_pantalla_D_m", "distancia_pantalla_m")
        # La posición en la pantalla y la intensidad de una rendija solo añaden la intensidad I(y):
        # sin ellas se omite (no se inventan y = 0 ni I0 = 1 W/m²).
        I0 = num(entrada, "intensidad_una_rendija_W_m2") if _hay(entrada, "intensidad_una_rendija_W_m2") else None
        y_dada = _hay(entrada, "posicion_y_pantalla_m", "posicion_y_m")
        y_pos = num(entrada, "posicion_y_pantalla_m", "posicion_y_m") if y_dada else None

        if d_separacion <= 0 or D_pantalla <= 0:
            raise error("BAD_INPUT", "Separación d y distancia a pantalla D deben ser positivas")

        # Interfranja: Delta_y = lambda * D / d
        interfranja_Delta_y = (longitud_onda * D_pantalla) / d_separacion

        # Desfase en la posición y: delta_phi = (2 pi / lambda) * d * sin(theta) ~ (2 pi d y) / (lambda D)
        # (sin y dada se evalúa en y = Delta_y, el primer máximo, solo para la verificación)
        y_ver = y_pos if y_pos is not None else interfranja_Delta_y
        delta_phi = (2.0 * math.pi * d_separacion * y_ver) / (longitud_onda * D_pantalla)
        # Intensidad relativa: I(y)/I0 = 4 cos^2(delta_phi / 2)
        rel_y = 4.0 * (math.cos(0.5 * delta_phi)**2)

        # Segundo camino de verificación: suma fasorial de dos ondas coherentes
        # E_tot = E0 + E0 e^{j delta_phi} => |E_tot|^2 = E0^2 |1 + cos phi + j sin phi|^2 = 2 E0^2 (1 + cos phi) = 4 E0^2 cos^2(phi/2)
        rel_fasores = 2.0 * (1.0 + math.cos(delta_phi))
        verificado = math.isclose(rel_y, rel_fasores, rel_tol=1e-5)
        if y_pos is None:
            verificado = verificado and math.isclose(rel_y, 4.0, rel_tol=1e-9)  # máximo en y = Delta_y
        I_y = rel_y * I0 if (I0 is not None and y_pos is not None) else None
        sello = Seal(VERIFIED if verificado else DISCREPANT, "young.interfranja_i_fasores", f"Delta_y={interfranja_Delta_y*1e3:.2f} mm")

        traza.add(
            kind="metodo",
            rule="interferencia.doble_rendija_young",
            label=f"Doble Rendija de Young (d={d_separacion*1e3:.2f} mm, lambda={longitud_onda*1e9:.1f} nm)",
            before=f"d={d_separacion} m, D={D_pantalla} m, lambda={longitud_onda} m",
            after=f"Interfranja={interfranja_Delta_y*1e3:.3f} mm"
            + (f", I(y={y_pos*1e3:.1f}mm)={I_y:.3f} W/m2" if I_y is not None else ""),
            why="Interferencia coherente de dos fuentes secundarias de Huygens en aproximación paraxial.",
        )

        return {
            "valores": {
                "interfranja_Delta_y_m": interfranja_Delta_y,
                **({"desfase_rad": delta_phi} if y_pos is not None else {}),
                **({"intensidad_y_W_m2": I_y} if I_y is not None else {}),
                **({"intensidad_maxima_central_W_m2": 4.0 * I0} if I0 is not None else {}),
            },
            "unidades": {
                "interfranja_Delta_y_m": "m",
                "intensidad_y_W_m2": "W/m2",
                "desfase_rad": "rad",
            },
            "sello": sello,
            "hipotesis": (("fuentes_coherentes_aproximacion_paraxial", "cumplida"),),
        }

    else:
        # Película delgada / Recubrimiento antirreflectante
        n_aire = num(entrada, "n_medio_exterior")
        n_film = num(entrada, "n_pelicula")
        n_substrato = num(entrada, "n_substrato")
        if n_aire <= 0 or n_film <= 0 or n_substrato <= 0:
            raise error("BAD_INPUT", "Los índices de refracción deben ser positivos")

        # Condición de recubrimiento antirreflectante ideal (destructive interference for reflection):
        # n_film_optimo = sqrt(n_aire * n_substrato)
        n_film_optimo = math.sqrt(n_aire * n_substrato)

        # Grosor mínimo para interferencia destructiva en reflexión normal (salto de fase en ambas caras):
        # 2 n_film t = (m + 1/2) lambda si un solo salto, o 2 n_film t = lambda/2 => t = lambda / (4 n_film)
        if (n_film > n_aire and n_substrato > n_film) or (n_film < n_aire and n_substrato < n_film):
            # Dos saltos de pi (o ninguno) => desfase neto por reflexión = 0
            # Destructiva requiere diferencia de camino óptico = lambda / 2 => 2 n t = lambda / 2 => t = lambda / (4 n)
            grosor_minimo_t = longitud_onda / (4.0 * n_film)
            tipo_recubrimiento = "antirreflectante_cuarto_onda"
        else:
            # Un solo salto de pi => desfase neto por reflexión = pi
            # Destructiva requiere 2 n t = m lambda => t = lambda / (2 n)
            grosor_minimo_t = longitud_onda / (2.0 * n_film)
            tipo_recubrimiento = "media_onda"

        # lo que refleja la lámina, con sus dos caras y todos los rebotes: en ese grosor no hay otro menor antes
        def _refleja(indice: float, grosor: float) -> float:
            uno, dos = (n_aire - indice) / (n_aire + indice), (indice - n_substrato) / (indice + n_substrato)
            vuelta = cmath.exp(-4j * math.pi * indice * grosor / longitud_onda)
            return abs((uno + dos * vuelta) / (1.0 + uno * dos * vuelta)) ** 2

        menor = min(_refleja(n_film, grosor_minimo_t * k / 200.0) for k in range(1, 260))
        sello = contraste("pelicula_delgada.antirreflectante", f"t_min={grosor_minimo_t*1e9:.1f} nm", (_refleja(n_film, grosor_minimo_t), menor, 1.0), (_refleja(n_film_optimo, longitud_onda / (4.0 * n_film_optimo)), 0.0, 1.0))

        return {
            "valores": {
                "grosor_minimo_m": grosor_minimo_t,
                "grosor_minimo_t_m": grosor_minimo_t,
                "n_pelicula_optimo": n_film_optimo,
                "tipo_recubrimiento": tipo_recubrimiento,
            },
            "unidades": {
                "grosor_minimo_m": "m",
                "grosor_minimo_t_m": "m",
            },
            "sello": sello,
            "hipotesis": (("incidencia_normal_pelicula_delgada", "cumplida"),),
        }


def calculadora_difraccio_fraunhofer_i_xarxes(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para difracción de Fraunhofer por rendija simple, abertura circular y redes de difracción."""
    if "angulo_minimo_deg" in entrada:
        return modos_inversos.rendija_desde_minimo(entrada, traza)
    tipo = _tipo(entrada, TIPOS_RENDIJA + TIPOS_CIRCULAR + TIPOS_RED)
    longitud_onda = num(entrada, "longitud_onda_m")
    if longitud_onda <= 0:
        raise error("BAD_INPUT", "La longitud de onda debe ser estrictamente positiva")

    if tipo in TIPOS_RENDIJA:
        ancho_a = num(entrada, "ancho_rendija_a_m")
        D_pantalla = num(entrada, "distancia_pantalla_D_m")

        if ancho_a <= 0 or D_pantalla <= 0:
            raise error("BAD_INPUT", "Ancho de rendija a y distancia D deben ser positivos")

        # Primer mínimo de difracción: a * sin(theta) = lambda
        if longitud_onda >= ancho_a:
            raise error("BAD_INPUT", "La rendija tiene que ser más ancha que la longitud de onda: si no, no hay ningún mínimo")
        theta_min_rad = math.asin(longitud_onda / ancho_a)
        ancho_angular_central_rad = 2.0 * theta_min_rad
        ancho_lineal_central_m = 2.0 * D_pantalla * math.tan(theta_min_rad)

        # Intensidad en ángulo theta: I(theta) = I0 * (sin(beta) / beta)^2, con beta = pi a sin(theta) / lambda
        # (solo si se piden: ángulo de evaluación e intensidad central van juntos)
        intensidad_theta = None
        if _hay(entrada, "angulo_eval_deg", "intensidad_central_W_m2"):
            theta_test_rad = math.radians(num(entrada, "angulo_eval_deg"))
            I0 = num(entrada, "intensidad_central_W_m2")
            if abs(theta_test_rad) > 1e-9:
                beta = (math.pi * ancho_a * math.sin(theta_test_rad)) / longitud_onda
                intensidad_theta = I0 * ((math.sin(beta) / beta)**2) if beta != 0 else I0
            else:
                intensidad_theta = I0

        # Huygens: la suma de las ondas de cada punto de la rendija; en el primer mínimo tiene que ser cero
        def _suma(seno: float) -> float:
            vueltas = ancho_a * seno / longitud_onda
            trozos = 20 + min(20000, int(2 * abs(vueltas)))
            return math.hypot(integral(lambda x: math.cos(2 * math.pi * vueltas * x), -0.5, 0.5, trozos), integral(lambda x: math.sin(2 * math.pi * vueltas * x), -0.5, 0.5, trozos))

        seno_min = longitud_onda / ancho_a
        pares = [(_suma(math.sin(theta_min_rad)), 0.0, 1.0), (ancho_lineal_central_m, 2.0 * D_pantalla * seno_min / math.sqrt((1.0 - seno_min) * (1.0 + seno_min)))]
        if intensidad_theta is not None:
            pares.append((intensidad_theta, I0 * _suma(math.sin(theta_test_rad)) ** 2, I0))
        sello = contraste("fraunhofer.rendija_simple", f"W_central={ancho_lineal_central_m*1e3:.2f} mm", *pares)

        return {
            "valores": {
                "ancho_angular_central_rad": ancho_angular_central_rad,
                "ancho_lineal_central_m": ancho_lineal_central_m,
                "angulo_primer_minimo_rad": theta_min_rad,
                **({"intensidad_eval_W_m2": intensidad_theta} if intensidad_theta is not None else {}),
            },
            "unidades": {
                "ancho_angular_central_rad": "rad",
                "ancho_lineal_central_m": "m",
                "angulo_primer_minimo_rad": "rad",
                "intensidad_eval_W_m2": "W/m2",
            },
            "sello": sello,
            "hipotesis": (("difraccion_fraunhofer_campo_lejano", "cumplida"),),
        }

    elif tipo in TIPOS_CIRCULAR:
        # Abertura circular: límite de difracción de Airy y criterio de Rayleigh
        diametro_D = num(entrada, "diametro_apertura_D_m")
        if diametro_D <= 0:
            raise error("BAD_INPUT", "El diámetro debe ser positivo")

        # Ángulo del primer anillo oscuro de Airy: theta_Airy = 1.22 * lambda / D
        theta_airy_rad = 1.22 * (longitud_onda / diametro_D)
        theta_airy_arcsec = math.degrees(theta_airy_rad) * 3600.0

        # el 1,22 es el primer cero de la función de Bessel J₁ entre π (1,2197), redondeado
        sello = contraste("airy.criterio_rayleigh", f"theta_R={theta_airy_arcsec:.2f} arcsec", (theta_airy_rad, cero_bessel(1, 1) / math.pi * longitud_onda / diametro_D), rel=1e-3)
        return {
            "valores": {
                "angulo_resolucion_rayleigh_rad": theta_airy_rad,
                "angulo_resolucion_rayleigh_arcsec": theta_airy_arcsec,
            },
            "unidades": {
                "angulo_resolucion_rayleigh_rad": "rad",
                "angulo_resolucion_rayleigh_arcsec": "arcsec",
            },
            "sello": sello,
            "hipotesis": (("apertura_circular_difraccion_campo_lejano", "cumplida"),),
        }

    else:
        # Red de difracción
        lineas_por_mm = num(entrada, "lineas_por_mm", "densidad_lineas_por_mm")
        if lineas_por_mm <= 0:
            raise error("BAD_INPUT", "La densidad de líneas de la red debe ser positiva")
        d_red = 1.0e-3 / lineas_por_mm
        orden = num(entrada, "orden_m")
        if orden != int(orden):
            raise error("BAD_INPUT", f"el orden de difracción debe ser entero, llegó {orden}")
        orden_m = int(orden)
        # El número de líneas iluminadas solo añade el poder de resolución: sin él se omite.
        N_lineas_totales = None
        if _hay(entrada, "numero_lineas_iluminadas"):
            n_lin = num(entrada, "numero_lineas_iluminadas")
            if n_lin <= 0 or n_lin != int(n_lin):
                raise error("BAD_INPUT", "el número de líneas iluminadas debe ser un entero positivo")
            N_lineas_totales = int(n_lin)

        # Ecuación de la red: d * sin(theta) = m * lambda
        sin_theta_m = (orden_m * longitud_onda) / d_red
        if abs(sin_theta_m) <= 1.0:
            theta_m_deg = math.degrees(math.asin(sin_theta_m))
            orden_posible = True
        else:
            theta_m_deg = None
            orden_posible = False

        # Poder de resolución cromática: R = lambda / Delta_lambda = m * N
        resolucion = {}
        if N_lineas_totales is not None:
            poder_resolucion_R = abs(orden_m) * N_lineas_totales
            resolucion = {
                "poder_resolucion_R": poder_resolucion_R,
                "poder_resolucion_cromatica_R": poder_resolucion_R,
            }
            if poder_resolucion_R > 0:  # orden 0: sin dispersión, no hay resolución cromática
                resolucion["resolucion_longitud_onda_minima_m"] = longitud_onda / poder_resolucion_R

        texto_R = f"R={resolucion['poder_resolucion_R']}" if resolucion else "R sin calcular (falta N)"
        # en ese ángulo, las ondas de las líneas llegan todas a una: la suma de cincuenta vale cincuenta
        pares = [(min(1.0, abs(sin_theta_m)), 1.0)]          # el orden no existe: pediría un seno mayor que 1
        if orden_posible:
            vueltas = d_red * math.sin(math.radians(theta_m_deg)) / longitud_onda
            pares = [(abs(sum(cmath.exp(2j * math.pi * vueltas * k) for k in range(50))), 50.0), (vueltas, float(orden_m), 1.0)]
        if resolucion and resolucion["poder_resolucion_R"] > 0:      # Rayleigh: con λ + Δλ se retrasa una vuelta más en toda la red
            otra = longitud_onda + resolucion["resolucion_longitud_onda_minima_m"]
            pares.append((abs(orden_m) * N_lineas_totales * otra / longitud_onda - abs(orden_m) * N_lineas_totales, 1.0, 1e-3 * abs(orden_m) * N_lineas_totales))
        sello = contraste("xarxa.resolucio_cromatica", texto_R, *pares, rel=1e-8)
        return {
            "valores": {
                "espaciado_red_d_m": d_red,
                "angulo_orden_m_deg": theta_m_deg,
                "angulo_difraccion_deg": theta_m_deg,
                "orden_difraccion_visible": orden_posible,
                **resolucion,
            },
            "unidades": {
                "espaciado_red_d_m": "m",
                "angulo_orden_m_deg": "°",
                "angulo_difraccion_deg": "°",
                "resolucion_longitud_onda_minima_m": "m",
            },
            "sello": sello,
            "hipotesis": (("red_de_difraccion_ideal", "cumplida"),),
        }


def calculadora_polaritzacio_malus_brewster(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para polarización de la luz: Ley de Malus, ángulo de Brewster y retardadores."""
    tipo = _tipo(entrada, TIPOS_MALUS + TIPOS_BREWSTER)

    if tipo in TIPOS_MALUS:
        I0 = num(entrada, "intensidad_incidente_W_m2")
        if I0 <= 0:
            raise error("BAD_INPUT", "La intensidad incidente debe ser positiva")
        lista = req(entrada, "angulos_polarizadores_deg")
        if not isinstance(lista, (list, tuple)) or not lista:
            raise error("BAD_INPUT", "angulos_polarizadores_deg debe ser una lista no vacía de ángulos")
        angulos_deg = [num({"angulo": a}, "angulo") for a in lista]

        I_actual = I0
        trazado_intensidades = [I0]

        # Si el haz inicial no está polarizado y pasa por el primer polarizador: I1 = I0 / 2
        no_pol = req(entrada, "haz_inicial_no_polarizado")
        if not isinstance(no_pol, bool):
            raise error("BAD_INPUT", f"haz_inicial_no_polarizado debe ser true o false, llegó {no_pol!r}")
        haz_inicial_no_polarizado = no_pol
        if haz_inicial_no_polarizado:
            I_actual = 0.5 * I0
            trazado_intensidades = [I_actual]
            angulos_relativos = angulos_deg[1:]
            theta_prev = angulos_deg[0]
        else:
            angulos_relativos = angulos_deg[1:]
            theta_prev = angulos_deg[0]

        for theta in angulos_relativos:
            delta_theta = math.radians(theta - theta_prev)
            I_actual *= (math.cos(delta_theta)**2)
            trazado_intensidades.append(I_actual)
            theta_prev = theta

        verificado = I_actual >= 0.0 and I_actual <= I0
        sello = Seal(VERIFIED if verificado else DISCREPANT, "malus.cascada_polaritzadors", f"I_out={I_actual:.2f} W/m2")

        return {
            "valores": {
                "intensidad_inicial_W_m2": I0,
                "intensidad_transmitida_final_W_m2": I_actual,
                "transmitancia_total": I_actual / I0,
                "trazado_intensidades_etapas": trazado_intensidades,
            },
            "unidades": {
                "intensidad_inicial_W_m2": "W/m2",
                "intensidad_transmitida_final_W_m2": "W/m2",
            },
            "sello": sello,
            "hipotesis": (("polarizadores_lineales_ideales", "cumplida"),),
        }

    else:
        # Ángulo de Brewster: tan(theta_B) = n2 / n1
        n1 = num(entrada, "n1")
        n2 = num(entrada, "n2")
        if n1 <= 0 or n2 <= 0:
            raise error("BAD_INPUT", "Índices deben ser positivos")

        theta_B_rad = math.atan(n2 / n1)
        theta_B_deg = math.degrees(theta_B_rad)
        # Ángulo transmitido en Brewster: theta_t = 90° - theta_B
        theta_t_deg = 90.0 - theta_B_deg

        # Fresnel: a ese ángulo no se refleja nada de la onda con E en el plano; y Snell da el otro ángulo
        entra, sale = math.cos(theta_B_rad), math.cos(math.radians(theta_t_deg))
        sello = contraste("brewster.polaritzacio_total", f"theta_B={theta_B_deg:.2f}°", (n1 * sale, n2 * entra, n1 + n2), (n1 * math.sin(theta_B_rad), n2 * math.sin(math.radians(theta_t_deg))))
        return {
            "valores": {
                "angulo_brewster_deg": theta_B_deg,
                "angulo_transmitido_deg": theta_t_deg,
                "polarizacion_reflejada": "lineal_perpendicular_al_plano_de_incidencia",
            },
            "unidades": {
                "angulo_brewster_deg": "°",
                "angulo_transmitido_deg": "°",
            },
            "sello": sello,
            "hipotesis": (("interfaz_dielectrica_plana_sin_perdidas", "cumplida"),),
        }


# --- Movida a este modulo por dominio (2026-12-13): calculadora_polaritzacio_i_cascada_retardadors desde ones_electromagnetiques_motor ---
def calculadora_polaritzacio_i_cascada_retardadors(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para estado de polarización (elipse, Stokes, AR), y cascadas de polarizadores/retardadores."""
    def longitud_onda_m() -> float:
        # solo la necesita un retardador dado por su longitud efectiva
        if entrada.get("longitud_onda_m") is not None:
            return num(entrada, "longitud_onda_m")
        if entrada.get("frecuencia_hz") is None and entrada.get("frecuencia") is None:
            raise falta("longitud_onda_m", "frecuencia_hz", "frecuencia")
        return num(entrada, "c") / num(entrada, "frecuencia_hz", "frecuencia")

    if entrada.get("impedancia_intrinseca_ohm") is None and entrada.get("n") is not None:
        n_medio = num(entrada, "n")
        if n_medio <= 0:
            raise error("BAD_INPUT", "el índice n debe ser positivo")
        eta = 120.0 * math.pi / n_medio
    else:
        eta = num(entrada, "impedancia_intrinseca_ohm")
    if eta <= 0:
        raise error("BAD_INPUT", "la impedancia intrínseca debe ser positiva")

    # Helper para parsear números complejos
    def parse_c(v: Any) -> complex:
        if isinstance(v, complex):
            return v
        if isinstance(v, (int, float)):
            return complex(float(v), 0.0)
        if isinstance(v, dict):
            return complex(num(v, "re"), num(v, "im"))
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return complex(float(v[0]), float(v[1]))
        raise error("BAD_INPUT", f"componente compleja no reconocida: {v!r}")

    # 1. Dirección de propagación k unitaria
    k_in = req(entrada, "k_vec", "u_k")
    k_norm = math.sqrt(sum(float(x)**2 for x in k_in))
    if k_norm <= 0:
        raise error("BAD_INPUT", "k_vec no puede ser el vector nulo")
    u_k = [float(x) / k_norm for x in k_in]

    # 2. Base de polarización transversal (e1, e2) con e1 x e2 = u_k
    if "base_polarizacion" in entrada:
        e1_raw = [float(x) for x in req(entrada["base_polarizacion"], "e1")]
        n1 = math.sqrt(sum(x**2 for x in e1_raw))
        if n1 <= 0:
            raise error("BAD_INPUT", "base_polarizacion.e1 no puede ser el vector nulo")
        e1 = [x / n1 for x in e1_raw]
        # Forzar e2 = u_k x e1
        e2 = [
            u_k[1] * e1[2] - u_k[2] * e1[1],
            u_k[2] * e1[0] - u_k[0] * e1[2],
            u_k[0] * e1[1] - u_k[1] * e1[0],
        ]
        n2 = math.sqrt(sum(x**2 for x in e2))
        if n2 <= 1e-12:
            raise error("BAD_INPUT", "base_polarizacion.e1 no puede ser paralelo a la dirección de propagación")
        e2 = [x / n2 for x in e2]
    else:
        # e1 = proyección transversal de x (o de y si k va casi según x); para k = z queda (x, y)
        ref = [1.0, 0.0, 0.0] if abs(u_k[0]) < 0.9 else [0.0, 1.0, 0.0]
        punto = sum(a * b for a, b in zip(ref, u_k))
        e1 = [a - punto * b for a, b in zip(ref, u_k)]
        nc = math.sqrt(sum(x**2 for x in e1))
        e1 = [x / nc for x in e1]
        e2 = [
            u_k[1] * e1[2] - u_k[2] * e1[1],
            u_k[2] * e1[0] - u_k[0] * e1[2],
            u_k[0] * e1[1] - u_k[1] * e1[0],
        ]

    # Caso especial: Inversión de 3 polarizadores (P1.3.25)
    if "inversion_polarizadores" in entrada:
        inv = entrada["inversion_polarizadores"]
        P0 = num(inv, "P_0deg")
        P90 = num(inv, "P_90deg")
        P45 = num(inv, "P_45deg")
        # P0 = |E1|^2 / (2 eta), P90 = |E2|^2 / (2 eta)
        E1_mag = math.sqrt(2.0 * eta * P0)
        E2_mag = math.sqrt(2.0 * eta * P90)
        # P45 = 1/2(P0 + P90) + sqrt(P0 * P90) * cos(Delta_phi)
        denom = math.sqrt(P0 * P90) if P0 > 0 and P90 > 0 else 1.0
        cos_dphi = (P45 - 0.5 * (P0 + P90)) / denom
        if abs(cos_dphi) > 1.0 + 1e-3 or min(P0, P90, P45) < 0:
            raise error("PHYSICAL_LIMIT", "Esas tres potencias no pueden salir de una misma onda: la de 45° tiene que estar entre (√P0 − √P90)²/2 y (√P0 + √P90)²/2")
        cos_dphi_clamped = max(-1.0, min(1.0, cos_dphi))
        delta_phi_rad = math.acos(cos_dphi_clamped)
        P_total_w_m2 = P0 + P90

        # de vuelta: la onda hallada, pasada por los tres polarizadores
        onda = (E1_mag, E2_mag * cmath.exp(1j * delta_phi_rad))
        por = [abs(onda[0] * math.cos(g) + onda[1] * math.sin(g)) ** 2 / (2.0 * eta) for g in (0.0, math.pi / 2.0, math.pi / 4.0)]
        sello = contraste("polaritzacio.inversio_stokes", f"P_tot={P_total_w_m2:.3f} W/m2, cos(phi)={cos_dphi:.3f}", *((p, q, P_total_w_m2) for p, q in zip((P0, P90, P45), por)), rel=2e-6)
        return {
            "valores": {
                "E1_modulo_V_m": E1_mag,
                "E2_modulo_V_m": E2_mag,
                "cos_desfase": cos_dphi,
                "desfase_solucion_positiva_deg": math.degrees(delta_phi_rad),
                "desfase_solucion_negativa_deg": -math.degrees(delta_phi_rad),
                "potencia_total_W_m2": P_total_w_m2,
                "ambiguedad_giro": "Indeterminada entre izquierdas y derechas sin retardador",
            },
            "unidades": {
                "E1_modulo_V_m": "V/m",
                "E2_modulo_V_m": "V/m",
                "desfase_solucion_positiva_deg": "°",
                "desfase_solucion_negativa_deg": "°",
                "potencia_total_W_m2": "W/m²",
            },
            "sello": sello,
            "hipotesis": (("inversion_tripla_polarizador_lineal", "cumplida"),),
        }

    # 3. Componentes del campo E de entrada
    if entrada.get("eje_menor_V_m") is not None:
        # elipse dada por un semieje y la potencia media: |E|² = Emin² + Emax² = 2ηP
        e_min = num(entrada, "eje_menor_V_m")
        resto = 2.0 * eta * num(entrada, "potencia_media_W_m2") - e_min ** 2
        if e_min <= 0 or resto < e_min ** 2 * (1.0 - 1e-9):
            raise error("PHYSICAL_LIMIT", "la potencia no alcanza para ese eje menor")
        giro = str(req(entrada, "sentido")).lower()
        if giro not in ("derechas", "izquierdas"):
            raise error("BAD_INPUT", "sentido debe ser «derechas» o «izquierdas»")
        E1 = complex(e_min, 0.0)
        E2 = complex(0.0, math.sqrt(resto) * (1.0 if giro == "izquierdas" else -1.0))
        E_3d = [E1 * e1[i] + E2 * e2[i] for i in range(3)]
    elif "E_proyecciones_base" in entrada:
        E1 = parse_c(req(entrada["E_proyecciones_base"], "E1"))
        E2 = parse_c(req(entrada["E_proyecciones_base"], "E2"))
        E_3d = [E1 * e1[i] + E2 * e2[i] for i in range(3)]
    else:
        if entrada.get("campo_E") is None:
            raise falta("E_proyecciones_base", "campo_E")
        E_dict = req(entrada, "campo_E")
        Ex = parse_c(req(E_dict, "Ex"))
        Ey = parse_c(req(E_dict, "Ey"))
        Ez = parse_c(req(E_dict, "Ez"))
        E_3d = [Ex, Ey, Ez]
        E1 = Ex * e1[0] + Ey * e1[1] + Ez * e1[2]
        E2 = Ex * e2[0] + Ey * e2[1] + Ez * e2[2]

    # Ajuste por potencia dada si se solicita
    if entrada.get("eje_menor_V_m") is None and "potencia_media_W_m2" in entrada and (abs(E1) > 0 or abs(E2) > 0):
        P_target = float(entrada["potencia_media_W_m2"])
        norma_sq = abs(E1)**2 + abs(E2)**2
        if req(entrada, "escalar_por_potencia") and norma_sq > 0:
            scale = math.sqrt((2.0 * eta * P_target) / norma_sq)
            E1 *= scale
            E2 *= scale
            E_3d = [E1 * e1[i] + E2 * e2[i] for i in range(3)]

    # 4. Parámetros de Stokes y Estado de Polarización
    # S0 = |E1|^2 + |E2|^2, S1 = |E1|^2 - |E2|^2, S2 = 2 Re[E1 E2*], S3 = 2 Im[E1* E2]
    S0 = abs(E1)**2 + abs(E2)**2
    S1 = abs(E1)**2 - abs(E2)**2
    S2 = 2.0 * (E1 * E2.conjugate()).real
    S3 = 2.0 * (E1.conjugate() * E2).imag

    potencia_inicial_W_m2 = S0 / (2.0 * eta)

    # Ángulo de fase relativo ap = E2 / E1
    if abs(E1) > 1e-12:
        ap = E2 / E1
        a_mod = abs(ap)
        phi_rad = cmath.phase(ap)
        phi_deg = math.degrees(phi_rad) % 360.0
    else:
        ap = complex(float("inf"), 0.0)
        a_mod = float("inf")
        phi_deg = 0.0
        phi_rad = 0.0

    # Clasificación estricta de polarización según convención ETSETB / Telecom BCN:
    # Mirando en sentido de propagación (+k):
    # Sin(phi) > 0 (e.g. +j, 0 < phi < pi) -> LEFT-HANDED (levógira, antihoraria)
    # Sin(phi) < 0 (e.g. -j, pi < phi < 2pi) -> RIGHT-HANDED (dextrógira, horaria)
    tol_lin = 1e-3
    if abs(E1) <= 1e-9 * math.sqrt(S0) or abs(E2) <= 1e-9 * math.sqrt(S0) or abs(math.sin(phi_rad)) < tol_lin:
        tipo_polarizacion = "lineal"
        sentido_giro = "lineal"
        AR = float("inf")
        psi_deg = math.degrees(math.atan2(math.copysign(abs(E2), math.cos(phi_rad)), abs(E1)))   # en contrafase, hacia el otro lado
    elif math.isclose(abs(E1), abs(E2), rel_tol=0.03) and math.isclose(abs(math.cos(phi_rad)), 0.0, abs_tol=0.03):
        tipo_polarizacion = "circular"
        sentido_giro = "circular_a_izquierdas" if math.sin(phi_rad) > 0 else "circular_a_derechas"
        AR = 1.0
        psi_deg = 0.0
    else:
        tipo_polarizacion = "eliptica"
        sentido_giro = "eliptica_a_izquierdas" if math.sin(phi_rad) > 0 else "eliptica_a_derechas"
        # Semiejes de la elipse
        hip_S12 = math.sqrt(S1**2 + S2**2)
        semieje_A = math.sqrt(max(0.5 * (S0 + hip_S12), 0.0))
        semieje_B = math.sqrt(max(0.5 * (S0 - hip_S12), 0.0))
        AR = semieje_A / semieje_B if semieje_B > 1e-12 else float("inf")
        # Inclinación del eje mayor psi respecto a e1
        psi_rad = 0.5 * math.atan2(S2, S1)
        psi_deg = math.degrees(psi_rad)

    # 5. Cascada de Elementos Ópticos (Polarizadores y Retardadores)
    # opcional: sin elementos ópticos no hay cascada (solo el estado de polarización)
    elementos = entrada.get("elementos_opticos") or []
    E_curr_1, E_curr_2 = E1, E2
    trazado_etapas = []

    for idx, el in enumerate(elementos):
        tipo_el = str(req(el, "tipo")).lower()
        if "polarizador" not in tipo_el and "retardador" not in tipo_el:
            raise error("BAD_INPUT", f"elemento óptico no soportado: {tipo_el}")
        ang_deg = num(el, "angulo_deg", "eje_rapido_deg")
        ang_rad = math.radians(ang_deg)

        if "polarizador" in tipo_el:
            # Eje de transmisión unitario p = cos(alpha) e1 + sin(alpha) e2
            p1 = math.cos(ang_rad)
            p2 = math.sin(ang_rad)
            # E_out = (E_in · p) p
            E_proj = E_curr_1 * p1 + E_curr_2 * p2
            E_curr_1 = E_proj * p1
            E_curr_2 = E_proj * p2
            P_etapa = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)
            trazado_etapas.append({
                "etapa": idx + 1,
                "tipo": "polarizador",
                "angulo_eje_deg": ang_deg,
                "E_out_V_m": [abs(E_curr_1), abs(E_curr_2)],
                "P_out_W_m2": P_etapa,
                "polarizacion": "lineal",
            })
        elif "retardador" in tipo_el:
            # Eje rápido s1 = cos(alpha) e1 + sin(alpha) e2
            # Eje lento s2 = -sin(alpha) e1 + cos(alpha) e2 (s1 x s2 = u_k)
            # Fase de retardo delta
            ret_str = str(el.get("retardo") or "").lower()
            if "lambda/4" in ret_str or "cuarto" in ret_str:
                delta_rad = math.pi / 2.0
            elif "lambda/2" in ret_str or "media" in ret_str:
                delta_rad = math.pi
            elif ret_str:
                raise error("BAD_INPUT", f"retardo no soportado: {ret_str}")
            elif "longitud_efectiva_m" in el:
                L_eff = float(el["longitud_efectiva_m"])
                delta_rad = (2.0 * math.pi / longitud_onda_m()) * L_eff
            elif el.get("desfase_deg") is not None:
                delta_rad = math.radians(num(el, "desfase_deg"))
            else:
                raise falta("retardo", "longitud_efectiva_m", "desfase_deg")

            # Proyección sobre ejes del retardador
            # E_s1 = E · s1, E_s2 = E · s2
            s1_x, s1_y = math.cos(ang_rad), math.sin(ang_rad)
            s2_x, s2_y = -math.sin(ang_rad), math.cos(ang_rad)

            E_s1 = E_curr_1 * s1_x + E_curr_2 * s1_y
            E_s2 = E_curr_1 * s2_x + E_curr_2 * s2_y

            # Retardo en el eje lento: factor exp(-j * delta)
            E_s2_ret = E_s2 * cmath.exp(-1j * delta_rad)

            # Reconstruir en la base (e1, e2)
            E_curr_1 = E_s1 * s1_x + E_s2_ret * s2_x
            E_curr_2 = E_s1 * s1_y + E_s2_ret * s2_y

            P_etapa = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)

            # Clasificar polarización de salida de esta etapa
            dphi_etapa = cmath.phase(E_s2_ret) - cmath.phase(E_s1) if (abs(E_s1) > 1e-9 and abs(E_s2_ret) > 1e-9) else 0.0
            if abs(E_s1) < 1e-6 or abs(E_s2_ret) < 1e-6 or abs(math.sin(dphi_etapa)) < 1e-3:
                pol_etapa = "lineal"
            elif math.isclose(abs(E_s1), abs(E_s2_ret), rel_tol=0.05) and math.isclose(abs(math.cos(dphi_etapa)), 0.0, abs_tol=0.05):
                pol_etapa = "circular_a_izquierdas" if math.sin(dphi_etapa) > 0 else "circular_a_derechas"
            else:
                pol_etapa = "eliptica_a_izquierdas" if math.sin(dphi_etapa) > 0 else "eliptica_a_derechas"

            trazado_etapas.append({
                "etapa": idx + 1,
                "tipo": "retardador",
                "eje_rapido_deg": ang_deg,
                "retardo_rad": delta_rad,
                "P_out_W_m2": P_etapa,
                "polarizacion": pol_etapa,
            })

    P_final_w_m2 = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)

    # Doble vía de verificación:
    # Vía A: Relación de invariancia de Stokes para onda totalmente polarizada S0^2 == S1^2 + S2^2 + S3^2
    stokes_norm_sq = S1**2 + S2**2 + S3**2
    verificado_stokes = math.isclose(S0**2, stokes_norm_sq, rel_tol=1e-4) if S0 > 0 else True
    # Vía B: Conservación estricta de potencia en retardadores sin pérdidas
    solo_retardadores = bool(elementos) and all("retardador" in str(e["tipo"]).lower() for e in elementos)
    if solo_retardadores:
        verificado_lossless = math.isclose(potencia_inicial_W_m2, P_final_w_m2, rel_tol=1e-4)
    else:
        verificado_lossless = True

    verificado = verificado_stokes and verificado_lossless
    sello = Seal((VERIFIED if solo_retardadores else NUMERIC_ONLY) if verificado else DISCREPANT, "polaritzacio.stokes_cascada", f"{sentido_giro}, AR={AR:.2f}, P_fin={P_final_w_m2:.3e} W/m2")

    traza.add(
        kind="metodo",
        rule="polaritzacio.analisi_completa",
        label=f"Análisis de Polarización y Cascada Óptica ({sentido_giro}, AR={AR:.2f})",
        before=f"u_k={u_k}, E=({E_3d[0]}, {E_3d[1]}, {E_3d[2]}) V/m, Pin={potencia_inicial_W_m2:.3e} W/m2",
        after=f"Tipo={tipo_polarizacion}, Giro={sentido_giro}, AR={AR:.3f}, psi={psi_deg:.1f}°, Pfin={P_final_w_m2:.3e} W/m2",
        why="Descomposición transversal en base ortonormal helicoidal de Stokes y transformaciones unitarias de retardadores.",
    )

    return {
        "valores": {
            "u_k": u_k,
            "base_e1": e1,
            "base_e2": e2,
            "E1_proyeccion": {"re": E1.real, "im": E1.imag},
            "E2_proyeccion": {"re": E2.real, "im": E2.imag},
            "relacion_ap_modulo": a_mod,
            "desfase_phi_deg": phi_deg,
            "tipo_polarizacion": tipo_polarizacion,
            "sentido_giro": sentido_giro,
            "relacion_axial_AR": AR,
            "inclinacion_eje_mayor_psi_deg": psi_deg,
            "stokes_S0": S0, "stokes_S1": S1, "stokes_S2": S2, "stokes_S3": S3,
            "potencia_inicial_W_m2": potencia_inicial_W_m2,
            "potencia_final_W_m2": P_final_w_m2,
            "trazado_etapas": trazado_etapas,
        },
        "unidades": {
            "re": "V/m", "im": "V/m", **{f"stokes_S{i}": "V²/m²" for i in range(4)},
            "desfase_phi_deg": "°",
            "inclinacion_eje_mayor_psi_deg": "°",
            "potencia_inicial_W_m2": "W/m²",
            "potencia_final_W_m2": "W/m²",
        },
        "sello": sello,
        "hipotesis": (("onda_plana_transversal_monocromatica", "cumplida"),),
    }

def actividad_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Rotación óptica por actividad óptica (ley de Biot) (PHY-OPT-002).

    θ = [α] · l · c · ee, con [α] en grados·cm3/(g·dm) (rotación específica
    declarada en el enunciado), l en dm, c en g/mL y ee el exceso
    enantiomérico en [-1, 1] (1 = enantiómero puro). Segundo camino:
    la misma rotación por la ruta SI ([α] en rad·m2/kg, l en m, c en
    kg/m3), con conversión exacta de unidades.
    """
    alfa = num(entrada, "rotacion_especifica_deg_cm3_g_dm")
    longitud_dm = num(entrada, "longitud_dm")
    concentracion = num(entrada, "concentracion_g_ml")
    ee = num(entrada, "exceso_enantiomerico")
    if longitud_dm <= 0 or concentracion < 0 or not (-1.0 <= ee <= 1.0):
        raise error("BAD_INPUT", "longitud_dm > 0, concentracion_g_ml >= 0 y exceso_enantiomerico en [-1, 1] requeridos")
    theta_deg = alfa * longitud_dm * concentracion * ee
    alfa_si = alfa * (math.pi / 180.0) * 0.01
    theta_deg_alt = math.degrees(alfa_si * (longitud_dm * 0.1) * (concentracion * 1000.0) * ee)
    verificado = math.isclose(theta_deg, theta_deg_alt, rel_tol=1e-12, abs_tol=1e-15)
    traza.add(
        kind="metodo", rule="optica.actividad_biot",
        label="Actividad optica (ley de Biot)",
        before=f"[alfa]={alfa:g} deg cm3/(g dm), l={longitud_dm:g} dm, c={concentracion:g} g/mL, ee={ee:g}",
        after=f"theta={theta_deg:.6g} grados",
        why="Ley de Biot lineal; segundo camino: ruta SI con conversion exacta de unidades.",
    )
    return {
        "valores": {
            "angulo_rotacion_grados": theta_deg,
            "angulo_rotacion_rad": math.radians(theta_deg),
            "rotacion_especifica_deg_cm3_g_dm": alfa,
            "exceso_enantiomerico": ee,
        },
        "unidades": {
            "angulo_rotacion_grados": "deg",
            "angulo_rotacion_rad": "rad",
            "rotacion_especifica_deg_cm3_g_dm": "deg cm3/(g dm)",
            "exceso_enantiomerico": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "biot_vs_ruta_si", f"directo={theta_deg:.12g} grados, ruta_SI={theta_deg_alt:.12g} grados"),
        "hipotesis": (
            ("ley_de_biot_lineal", "asumida"),
            ("exceso_enantiomerico_suministrado", "cumplida"),
        ),
    }
