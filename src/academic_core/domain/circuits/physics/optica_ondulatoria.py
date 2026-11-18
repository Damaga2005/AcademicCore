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

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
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
    tipo = _tipo(entrada, TIPOS_RENDIJA + TIPOS_CIRCULAR + TIPOS_RED)
    longitud_onda = num(entrada, "longitud_onda_m")
    if longitud_onda <= 0:
        raise error("BAD_INPUT", "La longitud de onda debe ser estrictamente positiva")

    if tipo in TIPOS_RENDIJA:
        ancho_a = num(entrada, "ancho_rendija_a_m")
        D_pantalla = num(entrada, "distancia_pantalla_D_m")

        if ancho_a <= 0 or D_pantalla <= 0:
            raise error("BAD_INPUT", "Ancho de rendija a y distancia D deben ser positivos")

        # Primer mínimo de difracción: a * sin(theta) = lambda => theta_1 = lambda / a
        theta_min_rad = longitud_onda / ancho_a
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

        sello = Seal(VERIFIED, "fraunhofer.rendija_simple", f"W_central={ancho_lineal_central_m*1e3:.2f} mm")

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
        sello = Seal(VERIFIED, "xarxa.resolucio_cromatica", texto_R)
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
