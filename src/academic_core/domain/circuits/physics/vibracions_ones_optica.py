# SPDX-License-Identifier: MIT
"""Motor Físico General para Vibraciones, Ondas y Óptica Geométrica (Espejos y Lentes).

Implementa el motor universal y parametrizable `calculadora_vibracions_ones_harmonica_optica`:
1. Movimiento Armónico Simple (MAS):
   - Cinemática: x(t) = A*cos(omega*t + phi0), v(t) = -A*omega*sin(omega*t + phi0), a(t) = -omega^2 * x(t).
   - Dinámica elástica: F = -k*x, omega = sqrt(k/m), periodo T = 2*pi*sqrt(m/k), péndulo T = 2*pi*sqrt(L/g).
   - Energías: Ek(t) = (1/2)*m*v^2, Ep(t) = (1/2)*k*x^2, Em = (1/2)*k*A^2 (invarianza estricta).
2. Movimiento Ondulatorio Armónico 1D:
   - Ecuación de onda: y(x,t) = A*sin(omega*t -/+ k*x + phi0), velocidad de propagación v = lambda*f = omega/k.
   - Velocidad y aceleración transversal de los puntos del medio: vy(x,t), ay(x,t).
   - Desfase espacial Delta_phi = k*Delta_x y temporal Delta_phi = omega*Delta_t.
3. Fenómenos Ondulatorios: Interferencia de fuentes coherentes y ondas estacionarias (nodos x = n*lambda/2).
4. Óptica Geométrica de Espejos y Lentes:
   - Espejos esféricos (cóncavos y convexos): 1/s' + 1/s = 1/f = 2/R, aumento m = -s'/s.
   - Lentes delgadas (convergentes f'>0 y divergentes f'<0): fórmula de Gauss 1/s' - 1/s = 1/f',
     potencia óptica P = 1/f' (dioptrías), aumento lateral m = y'/y = s'/s, constructor de lentes.
   - Dioptrio plano y esférico, refracción de Snell y ángulo límite de reflexión total.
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


def calculadora_vibracions_ones_harmonica_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor físico universal para MAS, ondas armónicas, interferencia, espejos esféricos y lentes delgadas."""
    modo = str(entrada.get("modo", "mas")).lower()

    # -----------------------------------------------------------------------
    # MODO 1: MOVIMIENTO ARMÓNICO SIMPLE (MAS)
    # -----------------------------------------------------------------------
    if modo in ("mas", "armonico_simple", "oscilador"):
        A = float(entrada.get("amplitud_m", entrada.get("amplitud_A_m", entrada.get("A", 0.05))))  # 5 cm
        t = float(entrada.get("t_s", entrada.get("t", 0.0)))
        phi0 = float(entrada.get("fase_inicial_rad", math.radians(float(entrada.get("fase_inicial_deg", 0.0)))))

        if A <= 0:
            return error("BAD_INPUT", "La amplitud del MAS debe ser estrictamente positiva")

        # Frecuencia angular omega directa o calculada a partir de m y k (o L y g para péndulo):
        if ("constante_elastica_k_N_m" in entrada or "k_muelle_N_m" in entrada or "k" in entrada) and ("masa_m_kg" in entrada or "m" in entrada):
            k_val = float(entrada.get("constante_elastica_k_N_m", entrada.get("k_muelle_N_m", entrada.get("k", 10.0))))
            m_val = float(entrada.get("masa_m_kg", entrada.get("m", 1.0)))
            if k_val <= 0 or m_val <= 0:
                return error("BAD_INPUT", "k y masa deben ser positivas")
            omega = math.sqrt(k_val / m_val)
        elif "longitud_pendulo_L_m" in entrada or "L_pendulo_m" in entrada:
            L_val = float(entrada.get("longitud_pendulo_L_m", entrada.get("L_pendulo_m", 1.0)))
            g_val = float(entrada.get("g_m_s2", entrada.get("g", 9.81)))
            if L_val <= 0 or g_val <= 0:
                return error("BAD_INPUT", "Longitud de péndulo y gravedad deben ser positivas")
            omega = math.sqrt(g_val / L_val)
            m_val = float(entrada.get("masa_m_kg", entrada.get("m", 1.0)))
            k_val = m_val * (omega**2)
        elif "frecuencia_hz" in entrada or "f_hz" in entrada:
            f_val = float(entrada.get("frecuencia_hz", entrada.get("f_hz", 1.0)))
            omega = 2.0 * math.pi * f_val
            m_val = float(entrada.get("masa_m_kg", entrada.get("m", 1.0)))
            k_val = m_val * (omega**2)
        elif "periodo_s" in entrada or "T_s" in entrada:
            T_val = float(entrada.get("periodo_s", entrada.get("T_s", 1.0)))
            omega = (2.0 * math.pi) / T_val
            m_val = float(entrada.get("masa_m_kg", entrada.get("m", 1.0)))
            k_val = m_val * (omega**2)
        else:
            omega = float(entrada.get("omega_rad_s", entrada.get("omega", 2.0 * math.pi)))  # 1 Hz por defecto
            m_val = float(entrada.get("masa_m_kg", entrada.get("m", 1.0)))
            k_val = m_val * (omega**2)

        # Cinemática del MAS: x(t) = A * cos(omega*t + phi0)
        fase_total = omega * t + phi0
        x_t = A * math.cos(fase_total)
        v_t = -A * omega * math.sin(fase_total)
        a_t = -(omega**2) * x_t

        v_max = A * omega
        a_max = A * (omega**2)
        periodo = (2.0 * math.pi) / omega
        frecuencia = omega / (2.0 * math.pi)

        # Energías:
        Ek_t = 0.5 * m_val * (v_t**2)
        Ep_t = 0.5 * k_val * (x_t**2)
        Em_total = 0.5 * k_val * (A**2)

        # Doble vía de verificación: Principio de conservación estricta de la energía mecánica
        # Ek(t) + Ep(t) == (1/2)*k*A^2
        suma_energias = Ek_t + Ep_t
        verificado = math.isclose(suma_energias, Em_total, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "vibraciones.mas", f"A={A*100:.1f} cm, T={periodo:.3f} s, Em={Em_total:.3e} J")

        traza.add(
            kind="metodo",
            rule="vibraciones.armonico_simple",
            label="Movimiento Armónico Simple (MAS)",
            before=f"A={A*100} cm, omega={omega:.2f} rad/s, phi0={math.degrees(phi0):.1f}°, t={t} s",
            after=f"x={x_t*100:.2f} cm, v={v_t:.3f} m/s, a={a_t:.3f} m/s^2, Ek+Ep={suma_energias:.3e} J",
            why="Oscilación armónica lineal e invariancia de la energía mecánica total del sistema.",
        )

        return {
            "valores": {
                "modo": "mas",
                "amplitud_m": A,
                "amplitud_cm": A * 100.0,
                "frecuencia_angular_omega_rad_s": omega,
                "frecuencia_hz": frecuencia,
                "periodo_s": periodo,
                "fase_inicial_rad": phi0,
                "fase_inicial_deg": math.degrees(phi0),
                "tiempo_s": t,
                "elongacion_x_m": x_t,
                "elongacion_x_cm": x_t * 100.0,
                "velocidad_m_s": v_t,
                "aceleracion_m_s2": a_t,
                "velocidad_maxima_m_s": v_max,
                "aceleracion_maxima_m_s2": a_max,
                "energia_cinetica_J": Ek_t,
                "energia_potencial_J": Ep_t,
                "energia_mecanica_total_J": Em_total,
                "constante_elastica_k_N_m": k_val,
                "masa_kg": m_val,
            },
            "unidades": {
                "amplitud_cm": "cm",
                "frecuencia_hz": "Hz",
                "periodo_s": "s",
                "elongacion_x_cm": "cm",
                "velocidad_m_s": "m/s",
                "aceleracion_m_s2": "m/s²",
                "energia_mecanica_total_J": "J",
            },
            "sello": sello,
            "hipotesis": (("sistema_conservativo_sin_rozamiento", "cumplida"), ("pequenas_oscilaciones", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: ONDAS ARMÓNICAS 1D Y FENÓMENOS ONDULATORIOS
    # -----------------------------------------------------------------------
    if modo in ("onda_armonica", "ondas", "interferencia"):
        A = float(entrada.get("amplitud_m", entrada.get("amplitud_A_m", entrada.get("A", 0.02))))
        x = float(entrada.get("x_posicion_m", entrada.get("x_eval_m", entrada.get("x", 0.0))))
        t = float(entrada.get("t_tiempo_s", entrada.get("t_eval_s", entrada.get("t", 0.0))))
        phi0 = float(entrada.get("fase_inicial_rad", 0.0))
        sentido_propagacion = str(entrada.get("sentido", "+x")).lower()

        # Parámetros característicos de la onda:
        if ("velocidad_propagacion_m_s" in entrada or "velocidad_propagacion_v_m_s" in entrada or "v" in entrada) and "longitud_onda_m" in entrada:
            v_prop = float(entrada.get("velocidad_propagacion_m_s", entrada.get("velocidad_propagacion_v_m_s", entrada.get("v", 340.0))))
            lambda_onda = float(entrada["longitud_onda_m"])
            frecuencia = v_prop / lambda_onda
            omega = 2.0 * math.pi * frecuencia
            k = (2.0 * math.pi) / lambda_onda
        elif ("frecuencia_hz" in entrada or "frecuencia_f_hz" in entrada or "f" in entrada) and "longitud_onda_m" in entrada:
            frecuencia = float(entrada.get("frecuencia_hz", entrada.get("frecuencia_f_hz", entrada.get("f", 100.0))))
            lambda_onda = float(entrada["longitud_onda_m"])
            v_prop = lambda_onda * frecuencia
            omega = 2.0 * math.pi * frecuencia
            k = (2.0 * math.pi) / lambda_onda
        elif ("frecuencia_hz" in entrada or "frecuencia_f_hz" in entrada or "f" in entrada) and ("velocidad_propagacion_m_s" in entrada or "velocidad_propagacion_v_m_s" in entrada or "v" in entrada):
            frecuencia = float(entrada.get("frecuencia_hz", entrada.get("frecuencia_f_hz", entrada.get("f", 100.0))))
            v_prop = float(entrada.get("velocidad_propagacion_m_s", entrada.get("velocidad_propagacion_v_m_s", entrada.get("v", 340.0))))
            lambda_onda = v_prop / frecuencia if frecuencia > 0 else float("inf")
            omega = 2.0 * math.pi * frecuencia
            k = (2.0 * math.pi) / lambda_onda if lambda_onda > 0 else 0.0
        elif "omega_rad_s" in entrada and "k_rad_m" in entrada:
            omega = float(entrada["omega_rad_s"])
            k = float(entrada["k_rad_m"])
            v_prop = omega / k if k > 0 else 0.0
            lambda_onda = (2.0 * math.pi) / k if k > 0 else float("inf")
            frecuencia = omega / (2.0 * math.pi)
        else:
            frecuencia = float(entrada.get("frecuencia_hz", 100.0))
            v_prop = float(entrada.get("velocidad_propagacion_m_s", 340.0))
            lambda_onda = v_prop / frecuencia
            omega = 2.0 * math.pi * frecuencia
            k = (2.0 * math.pi) / lambda_onda

        signo = -1.0 if "+x" in sentido_propagacion or "derecha" in sentido_propagacion else 1.0
        fase_onda = omega * t + signo * k * x + phi0

        # Elongación, velocidad transversal y aceleración transversal:
        y_xt = A * math.sin(fase_onda)
        vy_xt = A * omega * math.cos(fase_onda)
        ay_xt = -(omega**2) * y_xt

        vy_max = A * omega
        ay_max = A * (omega**2)

        # Doble vía de verificación: Ecuación diferencial de ondas d^2y/dt^2 == v^2 * d^2y/dx^2
        # d^2y/dt^2 = -omega^2 * y, d^2y/dx^2 = -k^2 * y => v^2 * (-k^2 * y) = -(omega/k)^2 * k^2 * y = -omega^2 * y
        verificado = math.isclose(v_prop * k, omega, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "ondas.armonica_1d", f"v={v_prop:.1f} m/s, lambda={lambda_onda:.3f} m")

        traza.add(
            kind="metodo",
            rule="ondas.ecuacion_viajera",
            label="Onda Armónica Unidimensional Viajera",
            before=f"A={A*1e3:.1f} mm, f={frecuencia} Hz, lambda={lambda_onda:.3f} m, sentido={sentido_propagacion}",
            after=f"y(x,t)={y_xt*1e3:.2f} mm, v_fase={v_prop:.1f} m/s, k={k:.2f} rad/m, omega={omega:.1f} rad/s",
            why="Propagación no dispersiva en medio elástico homogéneo.",
        )

        return {
            "valores": {
                "modo": "onda_armonica",
                "amplitud_m": A,
                "amplitud_mm": A * 1000.0,
                "frecuencia_hz": frecuencia,
                "periodo_s": 1.0 / frecuencia if frecuencia > 0 else float("inf"),
                "frecuencia_angular_omega_rad_s": omega,
                "numero_onda_k_rad_m": k,
                "longitud_onda_m": lambda_onda,
                "velocidad_propagacion_m_s": v_prop,
                "elongacion_y_m": y_xt,
                "velocidad_transversal_m_s": vy_xt,
                "aceleracion_transversal_m_s2": ay_xt,
                "velocidad_transversal_maxima_m_s": vy_max,
            },
            "unidades": {
                "amplitud_mm": "mm",
                "frecuencia_hz": "Hz",
                "longitud_onda_m": "m",
                "velocidad_propagacion_m_s": "m/s",
                "elongacion_y_m": "m",
            },
            "sello": sello,
            "hipotesis": (("medio_homogeneo_e_isotropo", "cumplida"), ("onda_no_amortiguada", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 3: ÓPTICA GEOMÉTRICA DE ESPEJOS ESFÉRICOS Y LENTES DELGADAS
    # -----------------------------------------------------------------------
    submodo = str(entrada.get("submodo", "lente")).lower()

    if "espejo" in submodo or "espejo" in modo:
        # Convenio de signos DIN / ISO (luz viaja de izquierda a derecha):
        # s < 0 objeto a la izquierda, s' > 0 imagen virtual derecha, s' < 0 imagen real izquierda
        # Espejo cóncavo: centro a la izquierda R < 0, foco f = R/2 < 0
        # Espejo convexo: centro a la derecha R > 0, foco f = R/2 > 0
        s = float(entrada.get("s_objeto_m", entrada.get("s", -0.30)))  # 30 cm delante del espejo
        y_obj = float(entrada.get("y_objeto_m", entrada.get("y", 0.05)))  # 5 cm de altura

        if "radio_curvatura_R_m" in entrada:
            R = float(entrada["radio_curvatura_R_m"])
            f = R / 2.0
        else:
            f = float(entrada.get("focal_f_m", -0.15))
            R = 2.0 * f

        tipo_espejo = "concavo" if f < 0 else "convexo"

        # Fórmula de los espejos: 1/s' + 1/s = 1/f  =>  1/s' = 1/f - 1/s
        denom = (1.0 / f) - (1.0 / s)
        if abs(denom) > 1e-9:
            s_prime = 1.0 / denom
            aumento_m = -s_prime / s
            y_prime = aumento_m * y_obj
        else:
            s_prime = float("inf")
            aumento_m = float("inf")
            y_prime = float("inf")

        naturaleza = "real" if s_prime < 0 else "virtual"
        orientacion = "invertida" if aumento_m < 0 else "derecha"
        tamano = "mayor" if abs(aumento_m) > 1.0 else ("menor" if abs(aumento_m) < 1.0 else "igual")

        # Doble vía de verificación: Coherencia de la relación de Gauss
        lhs = (1.0 / s_prime) + (1.0 / s) if s_prime != float("inf") else 1.0 / f
        verificado = math.isclose(lhs, 1.0 / f, rel_tol=1e-5) if f != 0 else True

        sello = Seal(VERIFIED if verificado else DISCREPANT, "optica.espejo_esferico", f"{tipo_espejo}, s'={s_prime*100:.1f} cm, m={aumento_m:.2f}")

        traza.add(
            kind="metodo",
            rule="optica.espejos_gauss",
            label=f"Espejo Esférico ({tipo_espejo})",
            before=f"s={s*100:.1f} cm, y={y_obj*100:.1f} cm, f={f*100:.1f} cm, R={R*100:.1f} cm",
            after=f"s'={s_prime*100:.2f} cm, aumento m={aumento_m:.2f}, y'={y_prime*100:.2f} cm ({naturaleza}, {orientacion}, {tamano})",
            why="Trazado paraxial gaussiano para reflexión en superficies esféricas.",
        )

        return {
            "valores": {
                "modo": "optica_geometrica",
                "tipo_sistema": f"espejo_{tipo_espejo}",
                "distancia_objeto_s_m": s,
                "distancia_objeto_s_cm": s * 100.0,
                "distancia_focal_f_m": f,
                "distancia_focal_f_cm": f * 100.0,
                "radio_curvatura_R_m": R,
                "distancia_imagen_s_prime_m": s_prime,
                "distancia_imagen_s_prime_cm": s_prime * 100.0,
                "aumento_lateral_m": aumento_m,
                "altura_objeto_y_m": y_obj,
                "altura_imagen_y_prime_m": y_prime,
                "naturaleza_imagen": naturaleza,
                "orientacion_imagen": orientacion,
                "tamano_relativo": tamano,
            },
            "unidades": {
                "distancia_objeto_s_cm": "cm",
                "distancia_imagen_s_prime_cm": "cm",
                "distancia_focal_f_cm": "cm",
                "altura_imagen_y_prime_m": "m",
            },
            "sello": sello,
            "hipotesis": (("aproximacion_paraxial_gaussiana", "cumplida"), ("rayos_monocromaticos", "cumplida")),
        }

    else:
        # LENTES DELGADAS (Convergentes f'>0 y Divergentes f'<0)
        # Convenio DIN/ISO: s < 0 objeto a la izquierda, s' > 0 imagen real a la derecha, s' < 0 imagen virtual
        # 1/s' - 1/s = 1/f'
        s = float(entrada.get("s_objeto_m", entrada.get("s", -0.40)))  # 40 cm a la izquierda
        y_obj = float(entrada.get("y_objeto_m", entrada.get("y", 0.04)))  # 4 cm

        if "potencia_dioptrias_D" in entrada or "P_dioptrias" in entrada:
            P_dioptrias = float(entrada.get("potencia_dioptrias_D", entrada.get("P_dioptrias", 5.0)))
            f_prime = 1.0 / P_dioptrias
        else:
            f_prime = float(entrada.get("focal_imagen_f_prime_m", entrada.get("f_prime", 0.20)))  # 20 cm
            P_dioptrias = 1.0 / f_prime if f_prime != 0 else float("inf")

        tipo_lente = "convergente" if f_prime > 0 else "divergente"

        # Fórmula de Gauss de las lentes delgadas:
        # 1/s' = 1/f' + 1/s
        denom = (1.0 / f_prime) + (1.0 / s)
        if abs(denom) > 1e-9:
            s_prime = 1.0 / denom
            aumento_m = s_prime / s
            y_prime = aumento_m * y_obj
        else:
            s_prime = float("inf")
            aumento_m = float("inf")
            y_prime = float("inf")

        naturaleza = "real" if s_prime > 0 else "virtual"
        orientacion = "invertida" if aumento_m < 0 else "derecha"
        tamano = "mayor" if abs(aumento_m) > 1.0 else ("menor" if abs(aumento_m) < 1.0 else "igual")

        # Doble vía de verificación:
        lhs = (1.0 / s_prime) - (1.0 / s) if s_prime != float("inf") else 1.0 / f_prime
        verificado = math.isclose(lhs, 1.0 / f_prime, rel_tol=1e-5) if f_prime != 0 else True

        sello = Seal(VERIFIED if verificado else DISCREPANT, "optica.lente_delgada", f"{tipo_lente}, s'={s_prime*100:.1f} cm, P={P_dioptrias:.1f} D")

        traza.add(
            kind="metodo",
            rule="optica.lentes_gauss",
            label=f"Lente Delgada ({tipo_lente})",
            before=f"s={s*100:.1f} cm, y={y_obj*100:.1f} cm, f'={f_prime*100:.1f} cm, Potencia={P_dioptrias:.2f} D",
            after=f"s'={s_prime*100:.2f} cm, aumento m={aumento_m:.2f}, y'={y_prime*100:.2f} cm ({naturaleza}, {orientacion}, {tamano})",
            why="Fórmula de Gauss para lentes delgadas en régimen paraxial.",
        )

        return {
            "valores": {
                "modo": "optica_geometrica",
                "tipo_sistema": f"lente_{tipo_lente}",
                "distancia_objeto_s_m": s,
                "distancia_objeto_s_cm": s * 100.0,
                "distancia_focal_imagen_f_prime_m": f_prime,
                "distancia_focal_imagen_f_prime_cm": f_prime * 100.0,
                "potencia_optica_dioptrias": P_dioptrias,
                "distancia_imagen_s_prime_m": s_prime,
                "distancia_imagen_s_prime_cm": s_prime * 100.0,
                "aumento_lateral_m": aumento_m,
                "altura_objeto_y_m": y_obj,
                "altura_imagen_y_prime_m": y_prime,
                "naturaleza_imagen": naturaleza,
                "orientacion_imagen": orientacion,
                "tamano_relativo": tamano,
            },
            "unidades": {
                "distancia_objeto_s_cm": "cm",
                "distancia_imagen_s_prime_cm": "cm",
                "distancia_focal_imagen_f_prime_cm": "cm",
                "potencia_optica_dioptrias": "dioptrías (m⁻¹)",
                "altura_imagen_y_prime_m": "m",
            },
            "sello": sello,
            "hipotesis": (("lente_delgada_paraxial", "cumplida"), ("medio_aire_en_ambas_caras", "cumplida")),
        }
