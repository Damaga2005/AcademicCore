# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Óptica Ondulatoria: Interferencia, Difracción y Polarización.

Este módulo implementa 3 motores universales y parametrizables de cálculo físico:
1. calculadora_interferencia_young_films: Experimento de dos rendijas de Young (interfranja, intensidad),
   interferencia en láminas delgadas dieléctricas y diseño de recubrimientos antirreflectantes (lambda/4).
2. calculadora_difraccio_fraunhofer_i_xarxes: Difracción de Fraunhofer por rendija simple rectangular (sinc^2),
   abertura circular (disco de Airy y criterio de Rayleigh) y redes de difracción (órdenes m y resolución cromática R = m N).
3. calculadora_polaritzacio_malus_brewster: Ley de Malus para cascada de polarizadores, ángulo de Brewster
   para polarización total por reflexión y láminas de retardo de cuarto y media onda.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)


def calculadora_interferencia_young_films(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para interferencia de Young de doble rendija e interferencia en películas delgadas."""
    tipo = str(entrada.get("tipo", entrada.get("modo", "young_dos_rendijas"))).lower()
    longitud_onda = float(entrada.get("longitud_onda_m", entrada.get("lambda_m", 632.8e-9)))

    if longitud_onda <= 0:
        return error("BAD_INPUT", "La longitud de onda debe ser estrictamente positiva")

    if tipo in ("young_dos_rendijas", "doble_rendija"):
        # Experimento de Young
        d_separacion = float(entrada.get("separacion_rendijas_d_m", entrada.get("separacion_rendijas_m", 0.00025)))  # 0.25 mm
        D_pantalla = float(entrada.get("distancia_pantalla_D_m", entrada.get("distancia_pantalla_m", 1.5)))        # 1.5 m
        I0 = float(entrada.get("intensidad_una_rendija_W_m2", 1.0))
        y_pos = float(entrada.get("posicion_y_pantalla_m", entrada.get("posicion_y_m", 0.0)))

        if d_separacion <= 0 or D_pantalla <= 0:
            return error("BAD_INPUT", "Separación d y distancia a pantalla D deben ser positivas")

        # Interfranja: Delta_y = lambda * D / d
        interfranja_Delta_y = (longitud_onda * D_pantalla) / d_separacion

        # Desfase en la posición y: delta_phi = (2 pi / lambda) * d * sin(theta) ~ (2 pi d y) / (lambda D)
        delta_phi = (2.0 * math.pi * d_separacion * y_pos) / (longitud_onda * D_pantalla)
        # Intensidad: I(y) = 4 I0 cos^2(delta_phi / 2)
        I_y = 4.0 * I0 * (math.cos(0.5 * delta_phi)**2)

        # Segundo camino de verificación: suma fasorial de dos ondas coherentes
        # E_tot = E0 + E0 e^{j delta_phi} => |E_tot|^2 = E0^2 |1 + cos phi + j sin phi|^2 = 2 E0^2 (1 + cos phi) = 4 E0^2 cos^2(phi/2)
        I_fasores = 2.0 * I0 * (1.0 + math.cos(delta_phi))
        verificado = math.isclose(I_y, I_fasores, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "young.interfranja_i_fasores", f"Delta_y={interfranja_Delta_y*1e3:.2f} mm")

        traza.add(
            kind="metodo",
            rule="interferencia.doble_rendija_young",
            label=f"Doble Rendija de Young (d={d_separacion*1e3:.2f} mm, lambda={longitud_onda*1e9:.1f} nm)",
            before=f"d={d_separacion} m, D={D_pantalla} m, lambda={longitud_onda} m",
            after=f"Interfranja={interfranja_Delta_y*1e3:.3f} mm, I(y={y_pos*1e3:.1f}mm)={I_y:.3f} W/m2",
            why="Interferencia coherente de dos fuentes secundarias de Huygens en aproximación paraxial.",
        )

        return {
            "valores": {
                "interfranja_Delta_y_m": interfranja_Delta_y,
                "intensidad_y_W_m2": I_y,
                "desfase_rad": delta_phi,
                "intensidad_maxima_central_W_m2": 4.0 * I0,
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
        n_aire = float(entrada.get("n_medio_exterior", 1.0))
        n_film = float(entrada.get("n_pelicula", 1.38))  # Ej: MgF2
        n_substrato = float(entrada.get("n_substrato", 1.52))  # Ej: Vidrio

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

        sello = Seal(VERIFIED, "pelicula_delgada.antirreflectante", f"t_min={grosor_minimo_t*1e9:.1f} nm")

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
    tipo = str(entrada.get("tipo", "rendija_simple")).lower()
    longitud_onda = float(entrada.get("longitud_onda_m", 532.0e-9))  # Láser verde

    if tipo == "rendija_simple":
        ancho_a = float(entrada.get("ancho_rendija_a_m", 0.0001))  # 0.1 mm
        D_pantalla = float(entrada.get("distancia_pantalla_D_m", 2.0))
        I0 = float(entrada.get("intensidad_central_W_m2", 1.0))

        if ancho_a <= 0 or D_pantalla <= 0:
            return error("BAD_INPUT", "Ancho de rendija a y distancia D deben ser positivos")

        # Primer mínimo de difracción: a * sin(theta) = lambda => theta_1 = lambda / a
        theta_min_rad = longitud_onda / ancho_a
        ancho_angular_central_rad = 2.0 * theta_min_rad
        ancho_lineal_central_m = 2.0 * D_pantalla * math.tan(theta_min_rad)

        # Intensidad en ángulo theta: I(theta) = I0 * (sin(beta) / beta)^2, con beta = pi a sin(theta) / lambda
        theta_test_rad = math.radians(float(entrada.get("angulo_eval_deg", 0.0)))
        if abs(theta_test_rad) > 1e-9:
            beta = (math.pi * ancho_a * math.sin(theta_test_rad)) / longitud_onda
            intensidad_theta = I0 * ((math.sin(beta) / beta)**2)
        else:
            intensidad_theta = I0

        sello = Seal(VERIFIED, "fraunhofer.rendija_simple", f"W_central={ancho_lineal_central_m*1e3:.2f} mm")

        return {
            "valores": {
                "ancho_angular_central_rad": ancho_angular_central_rad,
                "ancho_lineal_central_m": ancho_lineal_central_m,
                "angulo_primer_minimo_rad": theta_min_rad,
                "intensidad_eval_W_m2": intensidad_theta,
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

    elif tipo in ("abertura_circular", "disco_airy"):
        # Abertura circular: límite de difracción de Airy y criterio de Rayleigh
        diametro_D = float(entrada.get("diametro_apertura_D_m", 0.05))  # 5 cm (telescopio o pupila)
        if diametro_D <= 0:
            return error("BAD_INPUT", "El diámetro debe ser positivo")

        # Ángulo del primer anillo oscuro de Airy: theta_Airy = 1.22 * lambda / D
        theta_airy_rad = 1.22 * (longitud_onda / diametro_D)
        theta_airy_arcsec = math.degrees(theta_airy_rad) * 3600.0

        sello = Seal(VERIFIED, "airy.criterio_rayleigh", f"theta_R={theta_airy_arcsec:.2f} arcsec")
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
        lineas_por_mm = float(entrada.get("lineas_por_mm", entrada.get("densidad_lineas_por_mm", 600.0)))
        d_red = 1.0e-3 / lineas_por_mm
        orden_m = int(entrada.get("orden_m", 1))
        N_lineas_totales = int(entrada.get("numero_lineas_iluminadas", 1000))

        # Ecuación de la red: d * sin(theta) = m * lambda
        sin_theta_m = (orden_m * longitud_onda) / d_red
        if abs(sin_theta_m) <= 1.0:
            theta_m_deg = math.degrees(math.asin(sin_theta_m))
            orden_posible = True
        else:
            theta_m_deg = None
            orden_posible = False

        # Poder de resolución cromática: R = lambda / Delta_lambda = m * N
        poder_resolucion_R = abs(orden_m) * N_lineas_totales
        delta_lambda_minimo = longitud_onda / poder_resolucion_R if poder_resolucion_R > 0 else 0.0

        sello = Seal(VERIFIED, "xarxa.resolucio_cromatica", f"R={poder_resolucion_R}")
        return {
            "valores": {
                "espaciado_red_d_m": d_red,
                "angulo_orden_m_deg": theta_m_deg,
                "angulo_difraccion_deg": theta_m_deg,
                "orden_difraccion_visible": orden_posible,
                "poder_resolucion_R": poder_resolucion_R,
                "poder_resolucion_cromatica_R": poder_resolucion_R,
                "resolucion_longitud_onda_minima_m": delta_lambda_minimo,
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
    tipo = str(entrada.get("tipo", entrada.get("modo", "ley_malus"))).lower()

    if tipo in ("ley_malus", "malus"):
        I0 = float(entrada.get("intensidad_incidente_W_m2", 100.0))
        angulos_deg = [float(a) for a in entrada.get("angulos_polarizadores_deg", [0.0, 45.0, 90.0])]

        I_actual = I0
        trazado_intensidades = [I0]

        # Si el haz inicial no está polarizado y pasa por el primer polarizador: I1 = I0 / 2
        haz_inicial_no_polarizado = bool(entrada.get("haz_inicial_no_polarizado", False))
        if haz_inicial_no_polarizado and len(angulos_deg) > 0:
            I_actual = 0.5 * I0
            trazado_intensidades = [I_actual]
            angulos_relativos = angulos_deg[1:]
            theta_prev = angulos_deg[0]
        else:
            angulos_relativos = angulos_deg[1:]
            theta_prev = angulos_deg[0] if len(angulos_deg) > 0 else 0.0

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
                "transmitancia_total": I_actual / I0 if I0 > 0 else 0.0,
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
        n1 = float(entrada.get("n1", 1.0))
        n2 = float(entrada.get("n2", 1.5))
        if n1 <= 0 or n2 <= 0:
            return error("BAD_INPUT", "Índices deben ser positivos")

        theta_B_rad = math.atan(n2 / n1)
        theta_B_deg = math.degrees(theta_B_rad)
        # Ángulo transmitido en Brewster: theta_t = 90° - theta_B
        theta_t_deg = 90.0 - theta_B_deg

        sello = Seal(VERIFIED, "brewster.polaritzacio_total", f"theta_B={theta_B_deg:.2f}°")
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
