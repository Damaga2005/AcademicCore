# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Cinemática Elemental 1D/2D y Movimiento Circular.

Implementa los motores parametrizables de cinemática clásica:
1. `calculadora_cinematica_mru_mrua_parabolico`:
   - Movimiento Rectilíneo Uniforme (MRU): x(t) = x0 + v*t, problemas de encuentro y alcance.
   - Movimiento Rectilíneo Uniformemente Acelerado (MRUA): v(t) = v0 + a*t,
     x(t) = x0 + v0*t + (1/2)*a*t^2, v^2 - v0^2 = 2*a*Delta_x, distancia de frenado.
   - Caída libre y tiro vertical: y(t) = y0 + v0*t - (1/2)*g*t^2, altura máxima y tiempo de vuelo.
   - Tiro parabólico 2D: trayectoria balística, alcance máximo, altura máxima y ecuación cartesiana.
2. `calculadora_moviment_circular_mcu_mcua`:
   - Movimiento Circular Uniforme (MCU): omega = 2*pi*f = 2*pi/T, theta(t) = theta0 + omega*t,
     v = omega*R, aceleración centrípeta a_c = v^2/R = omega^2*R.
   - Movimiento Circular Uniformemente Acelerado (MCUA): omega(t) = omega0 + alpha*t,
     theta(t) = theta0 + omega0*t + (1/2)*alpha*t^2, aceleraciones tangencial, normal y total.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import modos_inversos
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import iguales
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

from academic_core.domain.circuits.physics.constantes import valor as _cte
G_STANDARD = _cte("g_std")  # m/s^2


def _latex_vertical(y0, v0, g, t, y_t, v_t, t_subida, y_max) -> str:
    val = {"y0": ("y_{0}", y0), "v0": ("v_{0}", v0), "g": ("g", g), "t": ("t", t)}
    lineas = [
        LF.ec("y(t)", r"«y0» + «v0»·«t» - \frac{1}{2}·«g»·«t»^{2}", val, y_t, "m"),
        LF.ec("v(t)", "«v0» - «g»·«t»", val, v_t, "m/s"),
    ]
    if v0 > 0:
        lineas += [LF.ec(r"t_{\mathrm{sub}}", r"\frac{«v0»}{«g»}", val, t_subida, "s"),
                   LF.ec(r"y_{\max}", r"«y0» + \frac{«v0»^{2}}{2·«g»}", val, y_max, "m")]
    else:
        lineas.append(r"v_{0} \le 0 \;\Longrightarrow\; y_{\max} = y_{0},\ t_{\mathrm{sub}} = 0")
    return LF.sistema(*lineas)


def _latex_parabolico(x0, y0, v0, ang, g, v0x, v0y, y_max, t_vuelo, alcance) -> str:
    val = {"x0": ("x_{0}", x0), "y0": ("y_{0}", y0), "v0": ("v_{0}", v0), "th": (r"\theta", ang, "°"),
           "g": ("g", g), "vx": ("v_{0x}", v0x), "vy": ("v_{0y}", v0y), "tv": (r"t_{v}", t_vuelo)}
    lineas = [
        LF.ec("v_{0x}", r"«v0»·\cos «th»", val, v0x, "m/s"),
        LF.ec("v_{0y}", r"«v0»·\operatorname{sen} «th»", val, v0y, "m/s"),
        LF.ec(r"y_{\max}", r"«y0» + \frac{«vy»^{2}}{2·«g»}", val, y_max, "m") if v0y > 0
        else r"v_{0y} \le 0 \;\Longrightarrow\; y_{\max} = y_{0}",
    ]
    if math.isfinite(t_vuelo):
        lineas += [
            LF.ec(r"t_{v}", r"\frac{«vy» + \sqrt{«vy»^{2} + 2·«g»·«y0»}}{«g»}", val, t_vuelo, "s"),
            LF.ec(r"x_{\max}", r"«x0» + «vx»·«tv»", val, alcance, "m"),
        ]
    else:
        lineas.append(r"v_{0y}^{2} + 2 g y_{0} < 0 \;\Longrightarrow\; \text{no llega al suelo}")
    return LF.sistema(*lineas)


def calculadora_cinematica_mru_mrua_parabolico(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para cinemática 1D/2D (MRU, MRUA, caída libre y tiro parabólico)."""
    if "altura_objetivo_m" in entrada:
        return modos_inversos.paso_por_altura(entrada, traza)
    if "tiempo_vuelo_s" in entrada:
        return modos_inversos.vuelo_vertical(entrada, traza)
    modo = str(req(entrada, "modo")).lower()

    # -----------------------------------------------------------------------
    # MODO 1: MOVIMIENTO RECTILÍNEO UNIFORME (MRU)
    # -----------------------------------------------------------------------
    if modo == "mru":
        x0 = num(entrada, "x0")
        v = num(entrada, "v", "velocidad")
        t = num(entrada, "t", "tiempo")

        x_final = x0 + v * t
        distancia_recorrida = abs(v * t)

        # Encuentro con un segundo móvil si se proporcionan parámetros
        encuentro = None
        if "movil2" in entrada:
            m2 = entrada["movil2"]
            x0_2 = num(m2, "x0")
            v_2 = num(m2, "v")
            # x0 + v*t_enc = x0_2 + v_2*t_enc  =>  t_enc = (x0_2 - x0) / (v - v_2)
            denom = v - v_2
            if abs(denom) > 1e-9:
                t_enc = (x0_2 - x0) / denom
                x_enc = x0 + v * t_enc
                encuentro = {"t_encuentro_s": t_enc, "x_encuentro_m": x_enc}

        # Doble vía de verificación:
        v_recalc = (x_final - x0) / t if t != 0 else v
        verificado = math.isclose(v, v_recalc, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "cinematica.mru", f"x={x_final:.2f} m, v={v:.2f} m/s")

        traza.add(
            kind="metodo",
            rule="cinematica.mru",
            label="Movimiento Rectilíneo Uniforme (MRU)",
            before=f"x0={x0} m, v={v} m/s, t={t} s",
            after=f"x={x_final:.3f} m, Delta_x={x_final - x0:.3f} m",
            why="Velocidad vectorial constante con aceleración nula.",
            latex=LF.ec("x(t)", "«x0» + «v»·«t»", {"x0": ("x_{0}", x0), "v": ("v", v), "t": ("t", t)}, x_final, "m"),
        )

        valores: dict[str, Any] = {
            "modo": "mru",
            "x0_m": x0,
            "v_m_s": v,
            "t_s": t,
            "x_final_m": x_final,
            "distancia_recorrida_m": distancia_recorrida,
        }
        if encuentro:
            valores["encuentro"] = encuentro

        return {
            "valores": valores,
            "unidades": {
                "x0_m": "m",
                "v_m_s": "m/s",
                "t_s": "s",
                "x_final_m": "m",
                "distancia_recorrida_m": "m",
            },
            "sello": sello,
            "hipotesis": (("velocidad_constante", "cumplida"), ("aceleracion_nula", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: CAÍDA LIBRE Y TIRO VERTICAL
    # -----------------------------------------------------------------------
    if modo in ("caida_libre", "tiro_vertical"):
        y0 = num(entrada, "y0", "altura_inicial")
        v0 = num(entrada, "v0", "velocidad_inicial")
        g = num(entrada, "g")
        t = num(entrada, "t")

        if g <= 0:
            raise error("BAD_INPUT", "La aceleración gravitatoria g debe ser estrictamente positiva")

        # y(t) = y0 + v0*t - (1/2)*g*t^2
        # v(t) = v0 - g*t
        y_t = y0 + v0 * t - 0.5 * g * (t**2)
        v_t = v0 - g * t

        # Altura máxima y tiempo de subida: v = 0 => t_sub = v0 / g
        if v0 > 0:
            t_subida = v0 / g
            y_max = y0 + (v0**2) / (2.0 * g)
        else:
            t_subida = 0.0
            y_max = y0

        # Tiempo de impacto contra el suelo (y = 0):
        # 0 = y0 + v0*t - (1/2)*g*t^2  =>  (1/2)*g*t^2 - v0*t - y0 = 0
        discrim = (v0**2) + 2.0 * g * y0
        if discrim >= 0:
            t_impacto = (v0 + math.sqrt(discrim)) / g
            v_impacto = -(math.sqrt(discrim))
        else:
            t_impacto = float("nan")
            v_impacto = float("nan")

        # Doble vía de verificación: Teorema de conservación de la energía mecánica
        # E_m / m = (1/2)*v^2 + g*y  debe ser constante
        em_inicial = 0.5 * (v0**2) + g * y0
        em_actual = 0.5 * (v_t**2) + g * y_t
        verificado = math.isclose(em_inicial, em_actual, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "cinematica.caida_libre", f"y={y_t:.2f} m, y_max={y_max:.2f} m")

        traza.add(
            kind="metodo",
            rule="cinematica.caida_libre",
            label="Caída Libre y Tiro Vertical",
            before=f"y0={y0} m, v0={v0} m/s, g={g} m/s^2, t={t} s",
            after=f"y={y_t:.3f} m, v={v_t:.3f} m/s, y_max={y_max:.3f} m, t_subida={t_subida:.3f} s",
            why="Conservación de energía mecánica y aceleración de la gravedad constante.",
            latex=_latex_vertical(y0, v0, g, t, y_t, v_t, t_subida, y_max),
        )

        return {
            "valores": {
                "modo": modo,
                "y0_m": y0,
                "v0_m_s": v0,
                "g_m_s2": g,
                "t_s": t,
                "y_actual_m": y_t,
                "v_actual_m_s": v_t,
                "altura_maxima_y_max_m": y_max,
                "tiempo_subida_s": t_subida,
                "tiempo_impacto_suelo_s": t_impacto,
                "velocidad_impacto_m_s": v_impacto,
            },
            "unidades": {
                "y0_m": "m",
                "v0_m_s": "m/s",
                "g_m_s2": "m/s²",
                "t_s": "s",
                "y_actual_m": "m",
                "v_actual_m_s": "m/s",
                "altura_maxima_y_max_m": "m",
                "tiempo_subida_s": "s",
                "tiempo_impacto_suelo_s": "s",
                "velocidad_impacto_m_s": "m/s",
            },
            "sello": sello,
            "hipotesis": (("rozamiento_del_aire_despreciable", "cumplida"), ("campo_gravitatorio_uniforme", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 3: TIRO PARABÓLICO 2D (BALÍSTICA)
    # -----------------------------------------------------------------------
    if modo == "tiro_parabolico":
        x0 = num(entrada, "x0")
        y0 = num(entrada, "y0")
        v0 = num(entrada, "v0")
        angulo_deg = num(entrada, "angulo_deg", "theta_deg")
        g = num(entrada, "g")
        t = num(entrada, "t")

        if g <= 0 or v0 < 0:
            raise error("BAD_INPUT", "Gravedad y velocidad inicial deben ser positivas")

        theta_rad = math.radians(angulo_deg)
        v0x = v0 * math.cos(theta_rad)
        v0y = v0 * math.sin(theta_rad)

        # Posición y velocidad en tiempo t:
        x_t = x0 + v0x * t
        y_t = y0 + v0y * t - 0.5 * g * (t**2)
        vx_t = v0x
        vy_t = v0y - g * t
        v_total_t = math.sqrt(vx_t**2 + vy_t**2)

        # Tiempo a altura máxima (vy = 0):
        t_y_max = v0y / g if v0y > 0 else 0.0
        y_max = y0 + (v0y**2) / (2.0 * g) if v0y > 0 else y0
        x_at_y_max = x0 + v0x * t_y_max

        # Tiempo de vuelo e impacto en suelo (y = 0):
        discrim = (v0y**2) + 2.0 * g * y0
        if discrim >= 0:
            t_vuelo = (v0y + math.sqrt(discrim)) / g
            alcance_max = x0 + v0x * t_vuelo
            vy_impacto = -(math.sqrt(discrim))
            v_impacto = math.sqrt(v0x**2 + vy_impacto**2)
            angulo_impacto_deg = math.degrees(math.atan2(vy_impacto, v0x))
        else:
            t_vuelo = float("nan")
            alcance_max = float("nan")
            v_impacto = float("nan")
            angulo_impacto_deg = float("nan")

        # Doble vía de verificación:
        # Independencia de movimientos y conservación de energía mecánica: E_m/m = (1/2)*v^2 + g*y = cte
        em_0 = 0.5 * (v0**2) + g * y0
        em_t = 0.5 * (v_total_t**2) + g * y_t
        verificado = math.isclose(em_0, em_t, rel_tol=1e-5, abs_tol=1e-12 * (g * abs(y_t - y0) + v0 ** 2))

        sello = Seal(VERIFIED if verificado else DISCREPANT, "cinematica.parabolico", f"X_max={alcance_max:.2f} m, Y_max={y_max:.2f} m")

        traza.add(
            kind="metodo",
            rule="cinematica.tiro_parabolico",
            label="Tiro Parabólico 2D",
            before=f"v0={v0} m/s, angulo={angulo_deg}°, y0={y0} m, g={g} m/s^2",
            after=f"X_max={alcance_max:.2f} m, Y_max={y_max:.2f} m, t_vuelo={t_vuelo:.2f} s",
            why="Composición de MRU horizontal y MRUA vertical bajo campo gravitatorio constante.",
            latex=_latex_parabolico(x0, y0, v0, angulo_deg, g, v0x, v0y, y_max, t_vuelo, alcance_max),
        )

        return {
            "valores": {
                "modo": "tiro_parabolico",
                "x0_m": x0,
                "y0_m": y0,
                "v0_m_s": v0,
                "angulo_lanzamiento_deg": angulo_deg,
                "v0x_m_s": v0x,
                "v0y_m_s": v0y,
                "x_actual_m": x_t,
                "y_actual_m": y_t,
                "vx_actual_m_s": vx_t,
                "vy_actual_m_s": vy_t,
                "v_magnitud_m_s": v_total_t,
                "altura_maxima_y_max_m": y_max,
                "tiempo_altura_maxima_s": t_y_max,
                "alcance_maximo_x_max_m": alcance_max,
                "tiempo_vuelo_total_s": t_vuelo,
                "velocidad_impacto_m_s": v_impacto,
                "angulo_impacto_deg": angulo_impacto_deg,
            },
            "unidades": {
                "x0_m": "m",
                "y0_m": "m",
                "v0_m_s": "m/s",
                "angulo_lanzamiento_deg": "°",
                "x_actual_m": "m",
                "y_actual_m": "m",
                "v_magnitud_m_s": "m/s",
                "altura_maxima_y_max_m": "m",
                "alcance_maximo_x_max_m": "m",
                "tiempo_vuelo_total_s": "s",
            },
            "sello": sello,
            "hipotesis": (("resistencia_del_aire_nula", "cumplida"), ("aceleracion_gravitatoria_constante", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 4: MRUA GENERAL 1D
    # -----------------------------------------------------------------------
    if modo != "mrua":
        raise error("BAD_INPUT", f"modo «{modo}» no soportado (mru, mrua, caida_libre, tiro_vertical, tiro_parabolico)")
    x0 = num(entrada, "x0")
    v0 = num(entrada, "v0")
    a = num(entrada, "a", "aceleracion")
    t = num(entrada, "t", "tiempo")

    # v(t) = v0 + a*t
    # x(t) = x0 + v0*t + (1/2)*a*t^2
    v_final = v0 + a * t
    x_final = x0 + v0 * t + 0.5 * a * (t**2)
    delta_x = x_final - x0

    # Distancia de frenado si a y v0 tienen signos opuestos (o frenado a v=0 con |a|):
    distancia_frenado = None
    if a != 0:
        distancia_frenado = (v0**2) / (2.0 * abs(a))

    # Doble vía de verificación: Relación de Torricelli v^2 - v0^2 = 2*a*Delta_x
    torricelli_lhs = v_final**2 - v0**2
    torricelli_rhs = 2.0 * a * delta_x
    verificado = iguales(torricelli_lhs, torricelli_rhs, escala=v_final**2 + v0**2)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "cinematica.mrua", f"x={x_final:.2f} m, v={v_final:.2f} m/s")

    traza.add(
        kind="metodo",
        rule="cinematica.mrua",
        label="Movimiento Rectilíneo Uniformemente Acelerado (MRUA)",
        before=f"x0={x0} m, v0={v0} m/s, a={a} m/s^2, t={t} s",
        after=f"x={x_final:.3f} m, v={v_final:.3f} m/s, Torricelli={torricelli_lhs:.3f}==(2*a*dx)={torricelli_rhs:.3f}",
        why="Integración de aceleración constante e identidad de Torricelli.",
        latex=LF.sistema(
            LF.ec("v(t)", "«v0» + «a»·«t»", {"v0": ("v_{0}", v0), "a": ("a", a), "t": ("t", t)}, v_final, "m/s"),
            LF.ec("x(t)", r"«x0» + «v0»·«t» + \frac{1}{2}·«a»·«t»^{2}",
                  {"x0": ("x_{0}", x0), "v0": ("v_{0}", v0), "a": ("a", a), "t": ("t", t)}, x_final, "m"),
            LF.ec(r"v^{2} - v_{0}^{2}", r"2\,a\,\Delta x\;=\;2·«a»·«dx»", {"a": ("a", a), "dx": (r"\Delta x", delta_x)},
                  torricelli_rhs, "m^{2}/s^{2}"),
        ),
    )

    return {
        "valores": {
            "modo": "mrua",
            "x0_m": x0,
            "v0_m_s": v0,
            "a_m_s2": a,
            "t_s": t,
            "x_final_m": x_final,
            "v_final_m_s": v_final,
            "delta_x_desplazamiento_m": delta_x,
            "distancia_frenado_m": distancia_frenado,
        },
        "unidades": {
            "x0_m": "m",
            "v0_m_s": "m/s",
            "a_m_s2": "m/s²",
            "t_s": "s",
            "x_final_m": "m",
            "v_final_m_s": "m/s",
            "delta_x_desplazamiento_m": "m",
        },
        "sello": sello,
        "hipotesis": (("aceleracion_constante", "cumplida"), ("trayectoria_rectilinea", "cumplida")),
    }


def _val_mcua(w0, al, t, R, w):
    return {"w0": (r"\omega_{0}", w0), "al": (r"\alpha", al), "t": ("t", t), "R": ("R", R), "w": (r"\omega", w)}


def _latex_mcu(entrada, R, t, omega, v, a_c, T, vueltas) -> str:
    val = {"R": ("R", R), "t": ("t", t), "w": (r"\omega", omega)}
    if "omega_rad_s" in entrada:
        lw = LF.dato(r"\omega", omega, "rad/s")
    elif "rpm" in entrada:
        lw = LF.ec(r"\omega", r"\frac{2\pi·«n»}{60}", {"n": ("n", float(entrada["rpm"]))}, omega, "rad/s")
    elif "frecuencia_hz" in entrada:
        lw = LF.ec(r"\omega", r"2\pi·«f»", {"f": ("f", float(entrada["frecuencia_hz"]))}, omega, "rad/s")
    elif "periodo_s" in entrada:
        lw = LF.ec(r"\omega", r"\frac{2\pi}{«T»}", {"T": ("T", float(entrada["periodo_s"]))}, omega, "rad/s")
    elif "v_lineal_m_s" in entrada:
        lw = LF.ec(r"\omega", r"\frac{«v»}{«R»}", {"v": ("v", float(entrada["v_lineal_m_s"])), "R": ("R", R)},
                   omega, "rad/s")
    else:
        lw = LF.dato(r"\omega", omega, "rad/s")
    return LF.sistema(
        lw,
        LF.ec("v", "«w»·«R»", val, v, "m/s"),
        LF.ec(r"a_{c}", "«w»^{2}·«R»", val, a_c, "m/s^{2}"),
        LF.ec("T", r"\frac{2\pi}{«w»}", val, T, "s") if omega else "",
        LF.ec("N", r"\frac{«w»·«t»}{2\pi}", val, vueltas),
    )


def calculadora_moviment_circular_mcu_mcua(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para movimiento circular uniforme (MCU) y acelerado (MCUA)."""
    modo = str(req(entrada, "modo")).lower()
    r = num(entrada, "radio_m", "R")

    if r <= 0:
        raise error("BAD_INPUT", "El radio de la trayectoria circular debe ser estrictamente positivo")

    # -----------------------------------------------------------------------
    # MODO 1: MOVIMIENTO CIRCULAR UNIFORME (MCU)
    # -----------------------------------------------------------------------
    if modo == "mcu":
        theta0_rad = angulo_rad(entrada, "theta0_rad", "theta0_deg")
        t = num(entrada, "t")

        if "omega_rad_s" in entrada:
            omega = float(entrada["omega_rad_s"])
        elif "rpm" in entrada:
            omega = float(entrada["rpm"]) * (2.0 * math.pi / 60.0)
        elif "frecuencia_hz" in entrada:
            omega = 2.0 * math.pi * float(entrada["frecuencia_hz"])
        elif "periodo_s" in entrada:
            omega = (2.0 * math.pi) / float(entrada["periodo_s"])
        elif "v_lineal_m_s" in entrada:
            omega = float(entrada["v_lineal_m_s"]) / r
        else:
            raise falta("omega_rad_s", "rpm", "frecuencia_hz", "periodo_s", "v_lineal_m_s")

        theta_t_rad = theta0_rad + omega * t
        theta_t_deg = math.degrees(theta_t_rad)
        v_lineal = omega * r
        periodo = (2.0 * math.pi) / omega if omega != 0 else float("inf")
        frecuencia = omega / (2.0 * math.pi)
        rpm = frecuencia * 60.0
        vueltas = (theta_t_rad - theta0_rad) / (2.0 * math.pi)
        a_centripeta = (omega**2) * r

        # Fuerza centrípeta opcional si se da la masa
        fuerza_centripeta = None
        if "masa_kg" in entrada:
            m = float(entrada["masa_kg"])
            fuerza_centripeta = m * a_centripeta

        # Doble vía de verificación:
        # a_c = omega^2 * R == v^2 / R
        a_c_v = (v_lineal**2) / r
        verificado = math.isclose(a_centripeta, a_c_v, rel_tol=1e-5)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "circular.mcu", f"omega={omega:.2f} rad/s, v={v_lineal:.2f} m/s, ac={a_centripeta:.2f} m/s2")

        traza.add(
            kind="metodo",
            rule="circular.mcu",
            label="Movimiento Circular Uniforme (MCU)",
            before=f"R={r} m, omega={omega:.3f} rad/s, t={t} s",
            after=f"v={v_lineal:.3f} m/s, ac={a_centripeta:.3f} m/s^2, vueltas={vueltas:.2f}, T={periodo:.3f} s",
            why="Velocidad angular constante con aceleración normal exclusivamente centrípeta.",
            latex=_latex_mcu(entrada, r, t, omega, v_lineal, a_centripeta, periodo, vueltas),
        )

        valores: dict[str, Any] = {
            "modo": "mcu",
            "radio_m": r,
            "omega_rad_s": omega,
            "frecuencia_hz": frecuencia,
            "periodo_s": periodo,
            "rpm": rpm,
            "v_lineal_m_s": v_lineal,
            "aceleracion_centripeta_m_s2": a_centripeta,
            "theta_actual_rad": theta_t_rad,
            "theta_actual_deg": theta_t_deg,
            "vueltas_recorridas": vueltas,
        }
        if fuerza_centripeta is not None:
            valores["fuerza_centripeta_N"] = fuerza_centripeta

        return {
            "valores": valores,
            "unidades": {
                "radio_m": "m",
                "omega_rad_s": "rad/s",
                "frecuencia_hz": "Hz",
                "periodo_s": "s",
                "v_lineal_m_s": "m/s",
                "aceleracion_centripeta_m_s2": "m/s²",
                "theta_actual_deg": "°",
            },
            "sello": sello,
            "hipotesis": (("velocidad_angular_constante", "cumplida"), ("trayectoria_circular_rigida", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: MOVIMIENTO CIRCULAR UNIFORMEMENTE ACELERADO (MCUA)
    # -----------------------------------------------------------------------
    if modo != "mcua":
        raise error("BAD_INPUT", f"modo «{modo}» no soportado (mcu, mcua)")
    theta0_rad = angulo_rad(entrada, "theta0_rad", "theta0_deg")
    omega0 = num(entrada, "omega0_rad_s")
    alpha = num(entrada, "alpha_rad_s2", "aceleracion_angular")
    t = num(entrada, "t")

    omega_t = omega0 + alpha * t
    theta_t_rad = theta0_rad + omega0 * t + 0.5 * alpha * (t**2)
    delta_theta_rad = theta_t_rad - theta0_rad
    vueltas = delta_theta_rad / (2.0 * math.pi)

    # Componentes cinemáticas lineales:
    v_lineal = omega_t * r
    a_tangencial = alpha * r
    a_normal = (omega_t**2) * r
    a_total = math.sqrt(a_tangencial**2 + a_normal**2)
    angulo_aceleracion_deg = math.degrees(math.atan2(a_tangencial, a_normal)) if a_normal > 0 else 90.0

    # Doble vía de verificación: Relación de Torricelli angular omega^2 - omega0^2 = 2*alpha*Delta_theta
    torricelli_ang_lhs = omega_t**2 - omega0**2
    torricelli_ang_rhs = 2.0 * alpha * delta_theta_rad
    verificado = iguales(torricelli_ang_lhs, torricelli_ang_rhs, escala=omega_t**2 + omega0**2)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "circular.mcua", f"omega={omega_t:.2f} rad/s, at={a_tangencial:.2f}, an={a_normal:.2f} m/s2")

    traza.add(
        kind="metodo",
        rule="circular.mcua",
        label="Movimiento Circular Uniformemente Acelerado (MCUA)",
        before=f"omega0={omega0} rad/s, alpha={alpha} rad/s^2, R={r} m, t={t} s",
        after=f"omega={omega_t:.3f} rad/s, a_t={a_tangencial:.3f} m/s^2, a_n={a_normal:.3f} m/s^2, a_tot={a_total:.3f} m/s^2",
        why="Integración angular de aceleración constante y descomposición intrínseca tangencial-normal.",
        latex=LF.sistema(
            LF.ec(r"\omega(t)", "«w0» + «al»·«t»", _val_mcua(omega0, alpha, t, r, omega_t), omega_t, "rad/s"),
            LF.ec(r"a_{t}", "«al»·«R»", _val_mcua(omega0, alpha, t, r, omega_t), a_tangencial, "m/s^{2}"),
            LF.ec(r"a_{n}", "«w»^{2}·«R»", _val_mcua(omega0, alpha, t, r, omega_t), a_normal, "m/s^{2}"),
            LF.ec("|a|", r"\sqrt{a_{t}^{2} + a_{n}^{2}}\;=\;\sqrt{«at»^{2} + «an»^{2}}",
                  {"at": ("a_{t}", a_tangencial), "an": ("a_{n}", a_normal)}, a_total, "m/s^{2}"),
        ),
    )

    return {
        "valores": {
            "modo": "mcua",
            "radio_m": r,
            "omega0_rad_s": omega0,
            "alpha_rad_s2": alpha,
            "t_s": t,
            "omega_final_rad_s": omega_t,
            "theta_final_rad": theta_t_rad,
            "theta_final_deg": math.degrees(theta_t_rad),
            "vueltas_recorridas": vueltas,
            "v_lineal_m_s": v_lineal,
            "aceleracion_tangencial_m_s2": a_tangencial,
            "aceleracion_normal_m_s2": a_normal,
            "aceleracion_total_m_s2": a_total,
            "angulo_aceleracion_vector_deg": angulo_aceleracion_deg,
        },
        "unidades": {
            "radio_m": "m",
            "omega0_rad_s": "rad/s",
            "alpha_rad_s2": "rad/s²",
            "t_s": "s",
            "omega_final_rad_s": "rad/s",
            "v_lineal_m_s": "m/s",
            "aceleracion_tangencial_m_s2": "m/s²",
            "aceleracion_normal_m_s2": "m/s²",
            "aceleracion_total_m_s2": "m/s²",
            "angulo_aceleracion_vector_deg": "°",
        },
        "sello": sello,
        "hipotesis": (("aceleracion_angular_constante", "cumplida"), ("radio_de_curvatura_constante", "cumplida")),
    }
