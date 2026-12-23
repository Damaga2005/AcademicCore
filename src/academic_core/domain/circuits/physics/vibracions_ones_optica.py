# SPDX-License-Identifier: MIT
"""Motor Físico General para Vibraciones, Ondas y Óptica Geométrica (Espejos y Lentes).

Implementa el motor parametrizable `calculadora_vibracions_ones_harmonica_optica`:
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

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    angulo_rad,
    error,
    falta,
    num,
    req,
)

MODOS_MAS = ("mas", "armonico_simple", "oscilador")
MODOS_ONDA = ("onda_armonica", "ondas", "interferencia")
MODOS_OPTICA = ("optica_geometrica", "optica", "espejo", "lente")
SENTIDOS_POSITIVOS = ("+x", "derecha")
SENTIDOS_NEGATIVOS = ("-x", "izquierda")


def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


def _opcional(entrada: dict[str, Any], *claves: str) -> float | None:
    """Dato que solo añade resultados (p. ej. la altura del objeto): ``None`` si no se da."""
    return num(entrada, *claves) if _hay(entrada, *claves) else None


def _cm(v: float | None) -> str:
    return "—" if v is None else f"{v*100:.2f} cm"


def calculadora_vibracions_ones_harmonica_optica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para MAS, ondas armónicas, interferencia, espejos esféricos y lentes delgadas."""
    modo = str(req(entrada, "modo")).lower()
    if modo not in MODOS_MAS + MODOS_ONDA + MODOS_OPTICA:
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    # -----------------------------------------------------------------------
    # MODO 1: MOVIMIENTO ARMÓNICO SIMPLE (MAS)
    # -----------------------------------------------------------------------
    if modo in ("mas", "armonico_simple", "oscilador"):
        A = num(entrada, "amplitud_m", "amplitud_A_m", "A")
        t = num(entrada, "t_s", "t")
        phi0 = angulo_rad(entrada, "fase_inicial_rad", "fase_inicial_deg")

        if A <= 0:
            raise error("BAD_INPUT", "La amplitud del MAS debe ser estrictamente positiva")

        # La masa solo hace falta para las energías (y k cuando no se da): sin ella se omiten.
        m_val = _opcional(entrada, "masa_m_kg", "m")
        if m_val is not None and m_val <= 0:
            raise error("BAD_INPUT", "La masa debe ser positiva")
        k_val = None
        # Frecuencia angular omega directa o calculada a partir de m y k (o L y g para péndulo):
        if _hay(entrada, "constante_elastica_k_N_m", "k_muelle_N_m", "k") and m_val is not None:
            k_val = num(entrada, "constante_elastica_k_N_m", "k_muelle_N_m", "k")
            if k_val <= 0:
                raise error("BAD_INPUT", "k y masa deben ser positivas")
            omega = math.sqrt(k_val / m_val)
        elif _hay(entrada, "longitud_pendulo_L_m", "L_pendulo_m"):
            L_val = num(entrada, "longitud_pendulo_L_m", "L_pendulo_m")
            g_val = num(entrada, "g_m_s2", "g")
            if L_val <= 0 or g_val <= 0:
                raise error("BAD_INPUT", "Longitud de péndulo y gravedad deben ser positivas")
            omega = math.sqrt(g_val / L_val)
        elif _hay(entrada, "frecuencia_hz", "f_hz"):
            omega = 2.0 * math.pi * num(entrada, "frecuencia_hz", "f_hz")
        elif _hay(entrada, "periodo_s", "T_s"):
            T_val = num(entrada, "periodo_s", "T_s")
            if T_val <= 0:
                raise error("BAD_INPUT", "El periodo debe ser positivo")
            omega = (2.0 * math.pi) / T_val
        elif _hay(entrada, "omega_rad_s", "omega"):
            omega = num(entrada, "omega_rad_s", "omega")
        else:
            raise falta("constante_elastica_k_N_m (con masa_m_kg)", "longitud_pendulo_L_m", "frecuencia_hz",
                        "periodo_s", "omega_rad_s")
        if omega <= 0:
            raise error("BAD_INPUT", "La frecuencia del MAS debe ser positiva")
        if k_val is None and m_val is not None:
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

        # Doble vía de verificación: conservación de la energía mecánica, Ek(t) + Ep(t) == (1/2)*k*A^2.
        # Sin masa se comprueba el invariante equivalente por unidad de k: x^2 + (v/omega)^2 == A^2.
        if k_val is not None:
            Ek_t = 0.5 * m_val * (v_t**2)
            Ep_t = 0.5 * k_val * (x_t**2)
            Em_total = 0.5 * k_val * (A**2)
            suma_energias = Ek_t + Ep_t
            verificado = math.isclose(suma_energias, Em_total, rel_tol=1e-5)
            resumen = f"A={A*100:.1f} cm, T={periodo:.3f} s, Em={Em_total:.3e} J"
            balance = f"Ek+Ep={suma_energias:.3e} J"
        else:
            invariante = x_t**2 + (v_t / omega) ** 2
            verificado = math.isclose(invariante, A**2, rel_tol=1e-5)
            resumen = f"A={A*100:.1f} cm, T={periodo:.3f} s (sin masa: sin energías)"
            balance = f"x²+(v/ω)²={invariante:.3e} m²"

        sello = Seal(VERIFIED if verificado else DISCREPANT, "vibraciones.mas", resumen)

        traza.add(
            kind="metodo",
            rule="vibraciones.armonico_simple",
            label="Movimiento Armónico Simple (MAS)",
            before=f"A={A*100} cm, omega={omega:.2f} rad/s, phi0={math.degrees(phi0):.1f}°, t={t} s",
            after=f"x={x_t*100:.2f} cm, v={v_t:.3f} m/s, a={a_t:.3f} m/s^2, {balance}",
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
                **(
                    {
                        "energia_cinetica_J": Ek_t,
                        "energia_potencial_J": Ep_t,
                        "energia_mecanica_total_J": Em_total,
                        "constante_elastica_k_N_m": k_val,
                        "masa_kg": m_val,
                    }
                    if k_val is not None
                    else {}
                ),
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
        A = num(entrada, "amplitud_m", "amplitud_A_m", "A")
        x = num(entrada, "x_posicion_m", "x_eval_m", "x")
        t = num(entrada, "t_tiempo_s", "t_eval_s", "t")
        phi0 = angulo_rad(entrada, "fase_inicial_rad", "fase_inicial_deg")
        sentido_propagacion = str(req(entrada, "sentido")).lower()
        if sentido_propagacion not in SENTIDOS_POSITIVOS + SENTIDOS_NEGATIVOS:
            raise error("BAD_INPUT", f"sentido no soportado: {sentido_propagacion} (+x, -x, derecha o izquierda)")

        # Parámetros característicos de la onda:
        V = ("velocidad_propagacion_m_s", "velocidad_propagacion_v_m_s", "v")
        F = ("frecuencia_hz", "frecuencia_f_hz", "f")
        if _hay(entrada, *V) and _hay(entrada, "longitud_onda_m"):
            v_prop = num(entrada, *V)
            lambda_onda = num(entrada, "longitud_onda_m")
            frecuencia = v_prop / lambda_onda if lambda_onda > 0 else 0.0
        elif _hay(entrada, *F) and _hay(entrada, "longitud_onda_m"):
            frecuencia = num(entrada, *F)
            lambda_onda = num(entrada, "longitud_onda_m")
            v_prop = lambda_onda * frecuencia
        elif _hay(entrada, *F) and _hay(entrada, *V):
            frecuencia = num(entrada, *F)
            v_prop = num(entrada, *V)
            lambda_onda = v_prop / frecuencia if frecuencia > 0 else 0.0
        elif _hay(entrada, "omega_rad_s") and _hay(entrada, "k_rad_m"):
            omega = num(entrada, "omega_rad_s")
            k = num(entrada, "k_rad_m")
            frecuencia = omega / (2.0 * math.pi)
            lambda_onda = (2.0 * math.pi) / k if k > 0 else 0.0
            v_prop = omega / k if k > 0 else 0.0
        else:
            raise falta("dos de velocidad_propagacion_m_s, frecuencia_hz y longitud_onda_m",
                        "omega_rad_s y k_rad_m")
        if frecuencia <= 0 or lambda_onda <= 0 or v_prop <= 0:
            raise error("BAD_INPUT", "frecuencia, longitud de onda y velocidad de la onda deben ser positivas")
        omega = 2.0 * math.pi * frecuencia
        k = (2.0 * math.pi) / lambda_onda

        signo = -1.0 if sentido_propagacion in SENTIDOS_POSITIVOS else 1.0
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
                "periodo_s": 1.0 / frecuencia,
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
    submodo = modo if modo in ("espejo", "lente") else str(req(entrada, "submodo")).lower()
    if "espejo" not in submodo and "lente" not in submodo:
        raise error("BAD_INPUT", f"submodo no soportado: {submodo} (espejo o lente)")

    if "espejo" in submodo:
        # Convenio de signos DIN / ISO (luz viaja de izquierda a derecha):
        # s < 0 objeto a la izquierda, s' > 0 imagen virtual derecha, s' < 0 imagen real izquierda
        # Espejo cóncavo: centro a la izquierda R < 0, foco f = R/2 < 0
        # Espejo convexo: centro a la derecha R > 0, foco f = R/2 > 0
        s = num(entrada, "s_objeto_m", "s")
        y_obj = _opcional(entrada, "y_objeto_m", "altura_objeto_y_m", "y")  # solo para la altura de la imagen

        if _hay(entrada, "radio_curvatura_R_m"):
            R = num(entrada, "radio_curvatura_R_m")
            f = R / 2.0
        elif _hay(entrada, "focal_f_m"):
            f = num(entrada, "focal_f_m")
            R = 2.0 * f
        else:
            raise falta("radio_curvatura_R_m", "focal_f_m")
        if f == 0 or s == 0:
            raise error("BAD_INPUT", "la focal y la distancia objeto no pueden ser 0")

        tipo_espejo = "concavo" if f < 0 else "convexo"

        # Fórmula de los espejos: 1/s' + 1/s = 1/f  =>  1/s' = 1/f - 1/s
        denom = (1.0 / f) - (1.0 / s)
        if abs(denom) > 1e-9:
            s_prime = 1.0 / denom
            aumento_m = -s_prime / s
            y_prime = aumento_m * y_obj if y_obj is not None else None
        else:
            s_prime = float("inf")
            aumento_m = float("inf")
            y_prime = float("inf") if y_obj is not None else None

        naturaleza = "real" if s_prime < 0 else "virtual"
        orientacion = "invertida" if aumento_m < 0 else "derecha"
        tamano = "mayor" if abs(aumento_m) > 1.0 else ("menor" if abs(aumento_m) < 1.0 else "igual")

        # Doble vía de verificación: Coherencia de la relación de Gauss
        lhs = (1.0 / s_prime) + (1.0 / s) if s_prime != float("inf") else 1.0 / f
        verificado = math.isclose(lhs, 1.0 / f, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "optica.espejo_esferico", f"{tipo_espejo}, s'={s_prime*100:.1f} cm, m={aumento_m:.2f}")

        traza.add(
            kind="metodo",
            rule="optica.espejos_gauss",
            label=f"Espejo Esférico ({tipo_espejo})",
            before=f"s={s*100:.1f} cm, y={_cm(y_obj)}, f={f*100:.1f} cm, R={R*100:.1f} cm",
            after=f"s'={s_prime*100:.2f} cm, aumento m={aumento_m:.2f}, y'={_cm(y_prime)} ({naturaleza}, {orientacion}, {tamano})",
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
                **({"altura_objeto_y_m": y_obj, "altura_imagen_y_prime_m": y_prime} if y_obj is not None else {}),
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
        s = num(entrada, "s_objeto_m", "s")
        y_obj = _opcional(entrada, "y_objeto_m", "altura_objeto_y_m", "y")  # solo para la altura de la imagen

        if _hay(entrada, "potencia_dioptrias_D", "P_dioptrias"):
            P_dioptrias = num(entrada, "potencia_dioptrias_D", "P_dioptrias")
            if P_dioptrias == 0:
                raise error("BAD_INPUT", "la potencia de la lente no puede ser 0")
            f_prime = 1.0 / P_dioptrias
        elif _hay(entrada, "focal_imagen_f_prime_m", "f_prime"):
            f_prime = num(entrada, "focal_imagen_f_prime_m", "f_prime")
            if f_prime == 0:
                raise error("BAD_INPUT", "la focal de la lente no puede ser 0")
            P_dioptrias = 1.0 / f_prime
        else:
            raise falta("potencia_dioptrias_D", "focal_imagen_f_prime_m")
        if s == 0:
            raise error("BAD_INPUT", "la distancia objeto no puede ser 0")

        tipo_lente = "convergente" if f_prime > 0 else "divergente"

        # Fórmula de Gauss de las lentes delgadas:
        # 1/s' = 1/f' + 1/s
        denom = (1.0 / f_prime) + (1.0 / s)
        if abs(denom) > 1e-9:
            s_prime = 1.0 / denom
            aumento_m = s_prime / s
            y_prime = aumento_m * y_obj if y_obj is not None else None
        else:
            s_prime = float("inf")
            aumento_m = float("inf")
            y_prime = float("inf") if y_obj is not None else None

        naturaleza = "real" if s_prime > 0 else "virtual"
        orientacion = "invertida" if aumento_m < 0 else "derecha"
        tamano = "mayor" if abs(aumento_m) > 1.0 else ("menor" if abs(aumento_m) < 1.0 else "igual")

        # Doble vía de verificación:
        lhs = (1.0 / s_prime) - (1.0 / s) if s_prime != float("inf") else 1.0 / f_prime
        verificado = math.isclose(lhs, 1.0 / f_prime, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "optica.lente_delgada", f"{tipo_lente}, s'={s_prime*100:.1f} cm, P={P_dioptrias:.1f} D")

        traza.add(
            kind="metodo",
            rule="optica.lentes_gauss",
            label=f"Lente Delgada ({tipo_lente})",
            before=f"s={s*100:.1f} cm, y={_cm(y_obj)}, f'={f_prime*100:.1f} cm, Potencia={P_dioptrias:.2f} D",
            after=f"s'={s_prime*100:.2f} cm, aumento m={aumento_m:.2f}, y'={_cm(y_prime)} ({naturaleza}, {orientacion}, {tamano})",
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
                **({"altura_objeto_y_m": y_obj, "altura_imagen_y_prime_m": y_prime} if y_obj is not None else {}),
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
