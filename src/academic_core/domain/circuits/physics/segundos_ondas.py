# SPDX-License-Identifier: MIT
"""Segundos caminos de acústica, ondas mecánicas y fibra."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, segundo

PI = math.pi


@segundo("calculadora_acustica_i_decibels", "c desde dp/dρ de la adiabática e intensidad repartida en la esfera")
def acustica(e, v):
    g, M, p0, T = (float(e[k]) for k in ("coeficiente_adiabatico_gamma", "masa_molar_kg_mol",
                                          "presion_estatica_Pa", "temperatura_K"))
    rho = raiz(lambda d: d * 8.31446261815324 * T / M - p0, 1e-6, 1e4)
    c = math.sqrt(derivada(lambda d: p0 * (d / rho) ** g, rho, rho * 1e-3))
    r, P = float(e["distancia_m"]), float(e["potencia_acustica_W"])
    esfera = integral(lambda th: 2 * PI * r * r * math.sin(th), 0.0, PI)
    I = P / esfera
    return {"velocidad_sonido_m_s": c, "densidad_aire_kg_m3": rho, "impedancia_acustica_Pa_s_m": rho * c,
            "intensidad_I_W_m2": I, "presion_acustica_rms_Pa": math.sqrt(I * rho * c),
            "nivel_intensidad_dB": 10 * math.log(I / 1e-12) / math.log(10)}


@segundo("calculadora_doppler_acustic", "instantes de llegada de dos frentes emitidos con un periodo de diferencia")
def doppler(e, v):
    c, f, vo, vf = (float(e[k]) for k in ("velocidad_sonido_m_s", "frecuencia_fuente_hz",
                                          "velocidad_observador_m_s", "velocidad_fuente_m_s"))
    so = 1.0 if e["observador_se_acerca"] else -1.0
    sf = 1.0 if e["fuente_se_acerca"] else -1.0
    L = 1000.0 * c / f

    def llegada(emision):
        # fuente en sf·vf·t, observador en L − so·vo·t: el frente alcanza cuando las distancias cuadran
        xf = sf * vf * emision
        return raiz(lambda t: c * (t - emision) - ((L - so * vo * t) - xf), emision, emision + 2 * L / (c - vo - vf))

    T_llegada = llegada(1.0 / f) - llegada(0.0)
    fp = 1.0 / T_llegada
    # separación entre frentes emitidos hacia el observador
    return {"frecuencia_percibida_hz": fp, "corrimiento_doppler_delta_f_hz": fp - f,
            "longitud_onda_aparente_m": (c - sf * vf) / f}


@segundo("calculadora_ona_mecanica_corda", "velocidad de la ecuación de ondas y energía integrada en una longitud")
def cuerda(e, v):
    T, mu, f, A = (float(e[k]) for k in ("tension_T_N", "densidad_lineal_mu_kg_m", "frecuencia_hz", "amplitud_A_m"))
    w = 2 * PI * f

    # k tal que y = A·sin(kx − wt) cumple T·y_xx = μ·y_tt
    def residuo(k):
        y = lambda x, t: A * math.sin(k * x - w * t)  # noqa: E731
        x0, t0 = 0.3 / k, 0.0
        yxx = derivada(lambda x: derivada(lambda z: y(z, t0), x, 1e-3 / k), x0, 1e-3 / k)
        ytt = derivada(lambda t: derivada(lambda s: y(x0, s), t, 1e-3 / w), t0, 1e-3 / w)
        return T * yxx - mu * ytt

    k = raiz(residuo, 0.5 * w * math.sqrt(mu / T), 2.0 * w * math.sqrt(mu / T), 60)
    lam = 2 * PI / k
    dens = lambda x: 0.5 * mu * (A * w * math.cos(k * x)) ** 2 + 0.5 * T * (A * k * math.cos(k * x)) ** 2  # noqa: E731
    u = integral(dens, 0.0, lam) / lam
    return {"numero_onda_k_rad_m": k, "longitud_onda_m": lam, "velocidad_fase_m_s": w / k,
            "frecuencia_angular_omega_rad_s": w, "densidad_energia_lineal_J_m": u, "potencia_media_W": u * w / k}


@segundo("calculadora_ones_estacionaries_tubs", "modo n como raíz de las condiciones de contorno")
def tubos(e, v):
    if str(e["sistema"]) != "tub_obert_obert":
        raise ValueError("solo tubo abierto por los dos extremos")
    L, c, n = float(e["longitud_L_m"]), float(e["velocidad_propagacion_m_s"]), int(e["armonico_n"])
    # presión nula en x=0 y x=L: sin(kL)=0; la raíz n-ésima
    k = raiz(lambda q: math.sin(q * L), (n - 0.5) * PI / L, (n + 0.5) * PI / L)
    k1 = raiz(lambda q: math.sin(q * L), 0.5 * PI / L, 1.5 * PI / L)
    return {"frecuencia_armonico_hz": c * k / (2 * PI), "frecuencia_fundamental_hz": c * k1 / (2 * PI),
            "longitud_onda_armonico_m": 2 * PI / k}


@segundo("acustica_potencia_directividad", "potencia integrada sobre la superficie de radiación")
def directividad(e, v):
    p, r, rho, c, Q = (float(e[k]) for k in ("presion_rms_Pa", "distancia_m", "densidad_kg_m3",
                                             "velocidad_sonido_m_s", "factor_directividad"))
    I = p * p / (rho * c)
    # Q = 4π / ángulo sólido: casquete de semiángulo th0
    th0 = raiz(lambda t: 2 * PI * (1 - math.cos(t)) - 4 * PI / Q, 0.0, PI)
    P = integral(lambda th: I * 2 * PI * r * r * math.sin(th), 0.0, th0)
    return {"intensidad_W_m2": I, "potencia_fuente_W": P,
            "nivel_presion_dB": 20 * math.log10(p / 20e-6), "nivel_potencia_dB": 10 * math.log10(P / 1e-12)}


@segundo("fibra_optica_parametros", "trazado del rayo límite con Snell y atenuación integrada por tramos", 1e-4)
def fibra(e, v):
    n1, n2, a, lam, L, aten = (float(e[k]) for k in ("n1", "n2", "radio_nucleo_m", "lambda_vacio_m",
                                                     "longitud_m", "atenuacion_db_km"))
    theta_c = math.asin(n2 / n1)
    aceptacion = math.asin(n1 * math.sin(PI / 2 - theta_c))
    AN = math.sin(aceptacion)
    V = 2 * PI * a * AN / lam
    # potencia que queda: dP/dz = −α P
    alfa = aten * math.log(10) / 10.0 / 1000.0
    queda = math.exp(-integral(lambda _z: alfa, 0.0, L))
    return {"apertura_numerica": AN, "angulo_aceptacion_rad": aceptacion, "parametro_V": V,
            "modos_aprox": V * V / 2, "lambda_corte_m": 2 * PI * a * AN / 2.404825557695773,
            "perdida_total_dB": -10 * math.log10(queda)}
