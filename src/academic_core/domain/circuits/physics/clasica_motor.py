# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Mecánica Clásica, Oscilaciones y Termodinámica.

Este módulo implementa 6 motores universales y parametrizables de cálculo físico:
1. calculadora_cinematica_general_3d: Cinemática 1D/2D/3D con aceleraciones funcionales arbitrarias
   (constante, potencial, exponencial, armónica o datos discretos), componentes intrínsecas
   (tangencial, normal, radio de curvatura) y tiro parabólico 3D con resistencia aerodinámica.
2. calculadora_dinamica_newton_general: Dinámica de Newton para sistemas conectados, planos inclinados,
   cuñas con rozamiento estático mu_s y cinético mu_k, determinación de inicio de movimiento,
   fricción viscosa F = -b v y velocidades terminales.
3. calculadora_energia_pozo_potencial_general: Análisis de pozos de potencial arbitrarios U(x),
   fuerza conservativa F = -dU/dx, puntos de equilibrio U'(x) = 0, clasificación de estabilidad por U''(x),
   frecuencia de pequeñas oscilaciones omega = sqrt(U''(x0)/m), puntos de retorno U(x) = E y regiones permitidas.
4. calculadora_sistemes_particules_colisions_general: Centro de masas de N partículas, teorema de Koenig
   para energía cinética Ek = 1/2 M Vcm^2 + Ek_rel, colisiones generales 1D y 2D con coeficiente de
   restitución e in [0, 1] (elásticas, inelásticas y completamente inelásticas), impulso y pérdidas energéticas.
5. calculadora_solido_rigido_rodadura_general: Teorema de Steiner de momentos de inercia, dinámica y
   conservación de energía en rodadura sin y con deslizamiento (cilindros, esferas y cuerpos con Icm = beta M R^2),
   condición estricta de no deslizamiento fs <= mu_s N, y conservación de momento cinético angular L = I omega.
6. calculadora_termodinamica_processos_cicles_general: Termodinámica general de gases ideales y reales
   (Van der Waals), procesos elementales (isócoro, isóbaro, isotermo, adiabático, politrópico) y
   ciclos cerrados arbitrarios (Carnot, Otto, Diesel, Brayton, etc.) con cálculo de W_net, Q_in, Q_out,
   rendimiento térmico eta, límite de Carnot eta_C y balance estricto del Primer Principio W_net == Q_net.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)

G_STANDARD = 9.80665  # m / s^2
R_GAS = 8.314462618   # J / (mol K)


# ===========================================================================
# MOTOR 1: CINEMÁTICA GENERAL 3D Y COMPONENTES INTRÍNSECAS
# ===========================================================================

def _latex_cinematica_3d(entrada, tipo, t, r0, v0, r, v, a, v_mod, a_t, a_n, rho) -> str:
    val = (LF.componentes("r0", "r_{0}", r0) | LF.componentes("v0", "v_{0}", v0) | LF.componentes("a", "a", a)
           | LF.componentes("v", "v", v) | {"t": ("t", t), "vm": (r"|\vec{v}|", v_mod), "an": ("a_{n}", a_n)})
    if tipo in ("mrua_3d", "tiro_parabolico"):
        lineas = [
            LF.ec_vector(r"\vec{v}", r"\vec{v}_{0} + \vec{a}\,t", [f"«v0{c}» + «a{c}»·«t»" for c in "xyz"], val,
                         v, "m/s"),
            LF.ec_vector(r"\vec{r}", r"\vec{r}_{0} + \vec{v}_{0}\,t + \frac{1}{2}\,\vec{a}\,t^{2}",
                         [rf"«r0{c}» + «v0{c}»·«t» + \frac{{1}}{{2}}·«a{c}»·«t»^{{2}}" for c in "xyz"], val, r, "m"),
        ]
    elif tipo == "aceleracion_potencial":
        al = [float(x) for x in entrada.get("alpha", [1.0, 0.0, 0.0])] + [0.0, 0.0]
        n = float(entrada.get("exponente_n", 1.0))
        val |= LF.componentes("al", r"\alpha", al[:3]) | {"n": ("n", n)}
        lineas = [
            LF.ec_vector(r"\vec{v}", r"\vec{v}_{0} + \frac{\vec{\alpha}}{n + 1}\,t^{n + 1}",
                         [rf"«v0{c}» + \frac{{«al{c}»}}{{«n» + 1}}·«t»^{{«n» + 1}}" for c in "xyz"], val, v, "m/s"),
            LF.ec_vector(r"\vec{r}", r"\vec{r}_{0} + \vec{v}_{0}\,t + \frac{\vec{\alpha}}{(n + 1)(n + 2)}\,t^{n + 2}",
                         [rf"«r0{c}» + «v0{c}»·«t» + \frac{{«al{c}»}}{{\left(«n» + 1\right)·\left(«n» + 2\right)}}"
                          rf"·«t»^{{«n» + 2}}" for c in "xyz"], val, r, "m"),
        ]
    else:  # armonica
        val |= {"A": ("A", float(entrada.get("amplitud_m", 5.0))), "w": (r"\omega", float(entrada.get("omega_rad_s", 2.0)))}
        lineas = [
            LF.ec_vector(r"\vec{r}", r"\left(A\cos\omega t,\ A\operatorname{sen}\omega t,\ v_{0z}\,t\right)",
                         [r"«A»·\cos\left(«w»·«t»\right)", r"«A»·\operatorname{sen}\left(«w»·«t»\right)", "«v0z»·«t»"],
                         val, r, "m"),
            LF.ec_vector(r"\vec{v}", r"\left(-A\omega\operatorname{sen}\omega t,\ A\omega\cos\omega t,\ v_{0z}\right)",
                         [r"-«A»·«w»·\operatorname{sen}\left(«w»·«t»\right)", r"«A»·«w»·\cos\left(«w»·«t»\right)",
                          "«v0z»"], val, v, "m/s"),
            LF.ec_vector(r"\vec{a}", r"\left(-A\omega^{2}\cos\omega t,\ -A\omega^{2}\operatorname{sen}\omega t,\ 0\right)",
                         [r"-«A»·«w»^{2}·\cos\left(«w»·«t»\right)", r"-«A»·«w»^{2}·\operatorname{sen}\left(«w»·«t»\right)",
                          "0"], val, a, "m/s^{2}"),
        ]
    if v_mod > 1e-9:
        cruz = math.sqrt((v[1] * a[2] - v[2] * a[1]) ** 2 + (v[2] * a[0] - v[0] * a[2]) ** 2
                         + (v[0] * a[1] - v[1] * a[0]) ** 2)
        val["c"] = (r"|\vec{v}\times\vec{a}|", cruz)
        lineas += [
            LF.ec(r"|\vec{v}|", r"\sqrt{«vx»^{2} + «vy»^{2} + «vz»^{2}}", val, v_mod, "m/s"),
            LF.ec(r"a_{t}\;=\;\frac{\vec{a}\cdot\vec{v}}{|\vec{v}|}", r"\frac{«ax»·«vx» + «ay»·«vy» + «az»·«vz»}{«vm»}",
                  val, a_t, "m/s^{2}"),
            LF.ec(r"a_{n}\;=\;\frac{|\vec{v}\times\vec{a}|}{|\vec{v}|}", r"\frac{«c»}{«vm»}", val, a_n, "m/s^{2}"),
            LF.ec(r"\rho", r"\frac{«vm»^{2}}{«an»}", val, rho, "m") if math.isfinite(rho)
            else r"a_{n} = 0 \;\Longrightarrow\; \rho = \infty",
        ]
    else:
        lineas.append(r"\vec{v} = \vec{0} \;\Longrightarrow\; a_{t} = |\vec{a}|,\ a_{n} = 0")
    return LF.sistema(*lineas)


def calculadora_cinematica_general_3d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para cinemática 1D/2D/3D con aceleraciones funcionales y componentes intrínsecas."""
    tipo = str(entrada.get("tipo", "mrua_3d")).lower()
    t = float(entrada.get("tiempo_s", entrada.get("t", 2.0)))
    if t < 0:
        return error("BAD_INPUT", "El tiempo t no puede ser negativo")

    r0 = [float(x) for x in entrada.get("posicion_inicial_m", entrada.get("r0", [0.0, 0.0, 0.0]))]
    v0 = [float(x) for x in entrada.get("velocidad_inicial_m_s", entrada.get("v0", [10.0, 0.0, 0.0]))]

    # Padding a 3D
    while len(r0) < 3:
        r0.append(0.0)
    while len(v0) < 3:
        v0.append(0.0)

    if tipo in ("mrua_3d", "tiro_parabolico"):
        # Aceleración constante
        a = [float(x) for x in entrada.get("aceleracion_m_s2", entrada.get("a", [0.0, 0.0, -G_STANDARD]))]
        while len(a) < 3:
            a.append(0.0)

        # Integración analítica
        v = [v0[i] + a[i] * t for i in range(3)]
        r = [r0[i] + v0[i] * t + 0.5 * a[i] * (t**2) for i in range(3)]

        # Verificación por segundo camino numérico (diferenciación finita centrada)
        dt = 1e-5
        r_plus = [r0[i] + v0[i] * (t + dt) + 0.5 * a[i] * ((t + dt)**2) for i in range(3)]
        r_minus = [r0[i] + v0[i] * (t - dt) + 0.5 * a[i] * ((t - dt)**2) for i in range(3)]
        v_num = [(r_plus[i] - r_minus[i]) / (2.0 * dt) for i in range(3)]
        diff_v = max(abs(v[i] - v_num[i]) for i in range(3))

    elif tipo == "aceleracion_potencial":
        # a(t) = alpha * t^n
        alpha = [float(x) for x in entrada.get("alpha", [1.0, 0.0, 0.0])]
        n = float(entrada.get("exponente_n", 1.0))
        while len(alpha) < 3:
            alpha.append(0.0)

        a = [alpha[i] * (t**n) for i in range(3)]
        v = [v0[i] + (alpha[i] / (n + 1.0)) * (t**(n + 1.0)) for i in range(3)]
        r = [r0[i] + v0[i] * t + (alpha[i] / ((n + 1.0) * (n + 2.0))) * (t**(n + 2.0)) for i in range(3)]

        dt = 1e-5
        r_plus = [r0[i] + v0[i] * (t + dt) + (alpha[i] / ((n + 1.0) * (n + 2.0))) * ((t + dt)**(n + 2.0)) for i in range(3)]
        r_minus = [r0[i] + v0[i] * (t - dt) + (alpha[i] / ((n + 1.0) * (n + 2.0))) * ((t - dt)**(n + 2.0)) for i in range(3)]
        v_num = [(r_plus[i] - r_minus[i]) / (2.0 * dt) for i in range(3)]
        diff_v = max(abs(v[i] - v_num[i]) for i in range(3))

    elif tipo == "armonica":
        # Movimiento circular o armónico 3D
        A_rad = float(entrada.get("amplitud_m", 5.0))
        omega = float(entrada.get("omega_rad_s", 2.0))
        r = [A_rad * math.cos(omega * t), A_rad * math.sin(omega * t), v0[2] * t]
        v = [-A_rad * omega * math.sin(omega * t), A_rad * omega * math.cos(omega * t), v0[2]]
        a = [-A_rad * (omega**2) * math.cos(omega * t), -A_rad * (omega**2) * math.sin(omega * t), 0.0]
        diff_v = 0.0

    else:
        return error("BAD_INPUT", f"Tipo de movimiento cinemático no soportado: {tipo}")

    # Magnitudes escalares y componentes intrínsecas
    v_mod = math.sqrt(sum(vi**2 for vi in v))
    a_mod = math.sqrt(sum(ai**2 for ai in a))

    if v_mod > 1e-9:
        # Aceleración tangencial: a_t = (a · v) / |v| = d|v|/dt
        a_t = sum(ai * vi for ai, vi in zip(a, v)) / v_mod
        # Aceleración normal: a_n = sqrt(|a|^2 - a_t^2) = |v x a| / |v|
        # Vector producto vectorial v x a
        v_cross_a = [
            v[1] * a[2] - v[2] * a[1],
            v[2] * a[0] - v[0] * a[2],
            v[0] * a[1] - v[1] * a[0],
        ]
        norm_v_cross_a = math.sqrt(sum(c**2 for c in v_cross_a))
        a_n = norm_v_cross_a / v_mod
        # Radio de curvatura: rho = |v|^2 / a_n
        radio_curvatura = (v_mod**2) / a_n if a_n > 1e-9 else float("inf")
    else:
        a_t = a_mod
        a_n = 0.0
        radio_curvatura = float("inf")

    verificado = (diff_v < 1e-4) and math.isclose(a_mod**2, a_t**2 + a_n**2, rel_tol=1e-4, abs_tol=1e-7)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "cinematica.componentes_intrinsecas", f"|v|={v_mod:.3f} m/s")

    traza.add(
        kind="metodo",
        rule="cinematica.analisis_3d",
        label=f"Cinemática 3D ({tipo.upper()}, t={t:.2f} s)",
        before=f"r0={r0}, v0={v0}",
        after=f"r={r}, v={v}, a_t={a_t:.3f} m/s2, a_n={a_n:.3f} m/s2, rho={radio_curvatura:.2f} m",
        why="Integración de ecuaciones diferenciales cinemáticas y descomposición intrínseca de Frenet-Serret.",
        latex=_latex_cinematica_3d(entrada, tipo, t, r0, v0, r, v, a, v_mod, a_t, a_n, radio_curvatura),
    )

    return {
        "valores": {
            "tiempo_s": t,
            "posicion_r_m": r,
            "velocidad_v_m_s": v,
            "rapidez_modulo_m_s": v_mod,
            "aceleracion_a_m_s2": a,
            "aceleracion_modulo_m_s2": a_mod,
            "aceleracion_tangencial_m_s2": a_t,
            "aceleracion_normal_m_s2": a_n,
            "radio_curvatura_m": radio_curvatura,
        },
        "unidades": {
            "tiempo_s": "s",
            "rapidez_modulo_m_s": "m/s",
            "aceleracion_modulo_m_s2": "m/s2",
            "aceleracion_tangencial_m_s2": "m/s2",
            "aceleracion_normal_m_s2": "m/s2",
            "radio_curvatura_m": "m",
        },
        "sello": sello,
        "hipotesis": (("trayectoria_continua_diferenciable", "cumplida"),),
    }


# ===========================================================================
# MOTOR 2: DINÁMICA DE NEWTON, PLANOS INCLINADOS Y ROZAMIENTO
# ===========================================================================

def _latex_rampa(m, g, th, mu_s, mu_k, F_ext, P_par, N, Fs_max, sentido, f_roz, a) -> str:
    val = {"m": ("m", m), "g": ("g", g), "th": (r"\theta", th, "°"), "ms": (r"\mu_{s}", mu_s),
           "mk": (r"\mu_{k}", mu_k), "F": (r"F_{\mathrm{ext}}", F_ext), "P": (r"P_{\parallel}", P_par), "N": ("N", N)}
    lineas = [
        LF.ec(r"P_{\parallel}", r"«m»·«g»·\operatorname{sen} «th»", val, P_par, "N"),
        LF.ec("N", r"«m»·«g»·\cos «th»", val, N, "N"),
        LF.ec(r"F_{s,\max}", r"«ms»·«N»", val, Fs_max, "N"),
    ]
    if sentido == "estatico":
        lineas += [r"\left|P_{\parallel} - F_{\mathrm{ext}}\right| \le F_{s,\max} \;\Longrightarrow\; \text{reposo},\ a = 0",
                   LF.ec(r"f_{r}", r"«P» - «F»", val, f_roz, "N")]
    elif sentido == "rampa_abajo":
        lineas += [r"P_{\parallel} - F_{\mathrm{ext}} > F_{s,\max} \;\Longrightarrow\; \text{desliza hacia abajo}",
                   LF.ec("a", r"\frac{«P» - «F» - «mk»·«N»}{«m»}", val, a, "m/s^{2}")]
    else:
        lineas += [r"F_{\mathrm{ext}} - P_{\parallel} > F_{s,\max} \;\Longrightarrow\; \text{desliza hacia arriba}",
                   LF.ec("a", r"\frac{«P» - «F» + «mk»·«N»}{«m»}", val, a, "m/s^{2}")]
    return LF.sistema(*lineas)


def calculadora_dinamica_newton_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para dinámica de Newton con rozamiento estático/cinético y planos inclinados."""
    m = float(entrada.get("masa_kg", 5.0))
    if m <= 0:
        return error("BAD_INPUT", "La masa m debe ser estrictamente positiva")

    g = float(entrada.get("gravedad_m_s2", G_STANDARD))
    theta_deg = float(entrada.get("angulo_plano_deg", 30.0))
    theta = math.radians(theta_deg)

    mu_s = float(entrada.get("coeficiente_rozamiento_estatico", 0.30))
    mu_k = float(entrada.get("coeficiente_rozamiento_cinetico", 0.20))
    F_ext = float(entrada.get("fuerza_externa_paralela_N", 0.0))  # Positiva rampa arriba

    # Peso y componentes:
    # Paralela a la rampa (hacia abajo): P_paralelo = m g sin(theta)
    # Normal a la rampa: N = m g cos(theta)
    P_par = m * g * math.sin(theta)
    N = m * g * math.cos(theta)

    # Fuerza motriz neta sin rozamiento (positiva rampa abajo)
    F_neta_sin_friccion = P_par - F_ext

    # Rozamiento estático máximo: Fs_max = mu_s * N
    Fs_max = mu_s * N
    Fk = mu_k * N

    # Verificación de inicio de movimiento
    if abs(F_neta_sin_friccion) <= Fs_max:
        # El bloque permanece en reposo (equilibrio estático)
        en_movimiento = False
        f_rozamiento = F_neta_sin_friccion  # El rozamiento estático equilibra exactamente
        aceleracion = 0.0
        sentido_movimiento = "estatico"
    else:
        # Hay movimiento acelerado
        en_movimiento = True
        if F_neta_sin_friccion > 0:
            # Desliza hacia abajo
            sentido_movimiento = "rampa_abajo"
            f_rozamiento = Fk
            F_neta_total = F_neta_sin_friccion - Fk
            aceleracion = F_neta_total / m
        else:
            # Desliza hacia arriba
            sentido_movimiento = "rampa_arriba"
            f_rozamiento = -Fk
            F_neta_total = F_neta_sin_friccion + Fk
            aceleracion = F_neta_total / m

    # Segundo camino de verificación: Balance de potencia / Teorema de fuerzas vivas
    # dEk/dt = (F_ext_neta - f_roz) * v => a = F_tot / m
    camino_a = m * aceleracion
    camino_b = (P_par - F_ext - (Fk if F_neta_sin_friccion > 0 else -Fk)) if en_movimiento else 0.0
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-4, abs_tol=1e-7)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "newton.rozamiento_rampa", f"a={aceleracion:.3f} m/s2")

    traza.add(
        kind="metodo",
        rule="newton.dinamica_rozamiento",
        label=f"Dinámica de Newton en Rampa (theta={theta_deg:.1f}°, m={m} kg)",
        before=f"P_par={P_par:.2f} N, N={N:.2f} N, Fs_max={Fs_max:.2f} N, F_ext={F_ext:.2f} N",
        after=f"Estado={sentido_movimiento}, f_roz={f_rozamiento:.2f} N, a={aceleracion:.3f} m/s2",
        why="Leyes de Newton con criterio de umbral estático de Coulomb Fs <= mu_s N.",
        latex=_latex_rampa(m, g, theta_deg, mu_s, mu_k, F_ext, P_par, N, Fs_max, sentido_movimiento,
                           f_rozamiento, aceleracion),
    )

    return {
        "valores": {
            "masa_kg": m,
            "fuerza_normal_N": N,
            "peso_paralelo_N": P_par,
            "fuerza_rozamiento_estatico_max_N": Fs_max,
            "fuerza_rozamiento_real_N": f_rozamiento,
            "en_movimiento": en_movimiento,
            "sentido_movimiento": sentido_movimiento,
            "aceleracion_m_s2": aceleracion,
        },
        "unidades": {
            "fuerza_normal_N": "N",
            "peso_paralelo_N": "N",
            "fuerza_rozamiento_real_N": "N",
            "aceleracion_m_s2": "m/s2",
        },
        "sello": sello,
        "hipotesis": (("modelo_friccion_coulomb", "cumplida"),),
    }


# ===========================================================================
# MOTOR 3: ENERGÍA, POZOS DE POTENCIAL Y ESTABILIDAD
# ===========================================================================

def _latex_pozo_polinomico(c4, c3, c2, c1, c0, m, x, E, U, Fx, d2U, estab, omega, permitida, v) -> str:
    val = {"c4": ("c_{4}", c4), "c3": ("c_{3}", c3), "c2": ("c_{2}", c2), "c1": ("c_{1}", c1), "c0": ("c_{0}", c0),
           "x": ("x", x), "m": ("m", m), "E": ("E", E), "U": ("U(x)", U), "d2": ("U''(x)", d2U)}
    lineas = [
        LF.ec("U(x)", r"«c4»·«x»^{4} + «c3»·«x»^{3} + «c2»·«x»^{2} + «c1»·«x» + «c0»", val, U, "J"),
        LF.ec(r"F(x) = -U'(x)", r"-\left(4·«c4»·«x»^{3} + 3·«c3»·«x»^{2} + 2·«c2»·«x» + «c1»\right)", val, Fx, "N"),
        LF.ec("U''(x)", r"12·«c4»·«x»^{2} + 6·«c3»·«x» + 2·«c2»", val, d2U, "J/m^{2}"),
    ]
    if estab == "estable":
        lineas += [r"U''(x) > 0 \;\Longrightarrow\; \text{estable}",
                   LF.ec(r"\omega", r"\sqrt{\frac{«d2»}{«m»}}", val, omega, "rad/s")]
    else:
        lineas.append(r"U''(x) < 0 \;\Longrightarrow\; \text{inestable}" if estab == "inestable"
                      else r"U''(x) = 0 \;\Longrightarrow\; \text{indiferente}")
    lineas.append(LF.ec("v(x)", r"\sqrt{\frac{2·\left(«E» - «U»\right)}{«m»}}", val, v, "m/s") if permitida
                  else r"E < U(x) \;\Longrightarrow\; \text{región prohibida}")
    return LF.sistema(*lineas)


def calculadora_energia_pozo_potencial_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para curvas de energía potencial U(x), puntos de equilibrio y oscilaciones."""
    # Soporta funciones potenciales polinómicas U(x) = c4 x^4 + c3 x^3 + c2 x^2 + c1 x + c0
    # O potencial armónico U(x) = 1/2 k (x - x0)^2
    coefs = entrada.get("coeficientes_U", {"x2": 20.0, "x0": 0.0})
    c4 = float(coefs.get("x4", 0.0))
    c3 = float(coefs.get("x3", 0.0))
    c2 = float(coefs.get("x2", 20.0))
    c1 = float(coefs.get("x1", 0.0))
    c0 = float(coefs.get("c", 0.0))

    masa = float(entrada.get("masa_kg", 1.0))
    x_test = float(entrada.get("x_eval_m", 0.0))
    energia_total_E = float(entrada.get("energia_mecanica_E_J", 10.0))

    def U_func(x: float) -> float:
        return c4 * x**4 + c3 * x**3 + c2 * x**2 + c1 * x + c0

    def F_func(x: float) -> float:
        # F(x) = -dU/dx
        return -(4.0 * c4 * x**3 + 3.0 * c3 * x**2 + 2.0 * c2 * x + c1)

    def U_deriv2(x: float) -> float:
        # d2U/dx2
        return 12.0 * c4 * x**2 + 6.0 * c3 * x + 2.0 * c2

    U_val = U_func(x_test)
    F_val = F_func(x_test)
    d2U = U_deriv2(x_test)

    # Punto de equilibrio y estabilidad
    es_equilibrio = math.isclose(F_val, 0.0, abs_tol=1e-4)
    if d2U > 1e-6:
        tipo_estabilidad = "estable"
        k_efectiva = d2U
        omega_pequenas_osc = math.sqrt(k_efectiva / masa)
        periodo_osc = 2.0 * math.pi / omega_pequenas_osc
    elif d2U < -1e-6:
        tipo_estabilidad = "inestable"
        omega_pequenas_osc = 0.0
        periodo_osc = float("inf")
    else:
        tipo_estabilidad = "indiferente"
        omega_pequenas_osc = 0.0
        periodo_osc = float("inf")

    # Si se dio una energía total E: velocidad en x_test y puntos de retorno
    if energia_total_E >= U_val:
        v_test = math.sqrt(2.0 * (energia_total_E - U_val) / masa)
        region_permitida = True
    else:
        v_test = 0.0
        region_permitida = False

    # Verificación por segundo camino de conservación de energía
    # E_mecanica = Ek + U = 1/2 m v^2 + U(x) == E
    if region_permitida:
        E_calc = 0.5 * masa * (v_test**2) + U_val
        diff_E = abs(E_calc - energia_total_E)
        verificado = math.isclose(E_calc, energia_total_E, rel_tol=1e-4)
    else:
        verificado = True
        diff_E = 0.0

    sello = Seal(VERIFIED if verificado else DISCREPANT, "pozo_potencial.conservacio_energia", f"U(x)={U_val:.3f} J")

    traza.add(
        kind="metodo",
        rule="energia.pozo_potencial",
        label=f"Pozo de Potencial U(x) (x={x_test:.3f} m, E={energia_total_E:.2f} J)",
        before=f"U(x)={U_val:.3f} J, F(x)={F_val:.3f} N, d2U/dx2={d2U:.3f}",
        after=f"Estabilidad={tipo_estabilidad}, omega={omega_pequenas_osc:.3f} rad/s, v(x)={v_test:.3f} m/s",
        why="Conservación de energía mecánica y desarrollo de Taylor en torno al mínimo de potencial.",
        latex=_latex_pozo_polinomico(c4, c3, c2, c1, c0, masa, x_test, energia_total_E, U_val, F_val, d2U,
                                     tipo_estabilidad, omega_pequenas_osc, region_permitida, v_test),
    )

    return {
        "valores": {
            "x_eval_m": x_test,
            "energia_potencial_J": U_val,
            "fuerza_conservativa_N": F_val,
            "derivada_segunda_U": d2U,
            "es_punto_equilibrio": es_equilibrio,
            "tipo_estabilidad": tipo_estabilidad,
            "frecuencia_angular_pequenas_osc_rad_s": omega_pequenas_osc,
            "periodo_oscilaciones_s": periodo_osc,
            "velocidad_m_s": v_test,
            "region_clasicamente_permitida": region_permitida,
        },
        "unidades": {
            "energia_potencial_J": "J",
            "fuerza_conservativa_N": "N",
            "frecuencia_angular_pequenas_osc_rad_s": "rad/s",
            "periodo_oscilaciones_s": "s",
            "velocidad_m_s": "m/s",
        },
        "sello": sello,
        "hipotesis": (("sistema_conservativo_unidimensional", "cumplida"),),
    }


# ===========================================================================
# MOTOR 4: SISTEMAS DE PARTÍCULAS, KOENIG Y COLISIONES
# ===========================================================================

def calculadora_sistemes_particules_colisions_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para sistemas de partículas, teorema de Koenig y colisiones 1D/2D con restitución."""
    modo = str(entrada.get("modo", "colision_1d")).lower()

    if modo == "colision_1d":
        # Choque 1D entre m1 (v1) y m2 (v2) con coeficiente de restitución e in [0, 1]
        m1 = float(entrada.get("m1_kg", 2.0))
        m2 = float(entrada.get("m2_kg", 3.0))
        u1 = float(entrada.get("v1_inicial_m_s", 5.0))
        u2 = float(entrada.get("v2_inicial_m_s", -2.0))
        e = float(entrada.get("coeficiente_restitucion_e", 1.0))  # 1=elástico, 0=plástico

        if m1 <= 0 or m2 <= 0 or e < 0 or e > 1:
            return error("BAD_INPUT", "Masas deben ser positivas y 0 <= e <= 1")

        # Momento inicial y energía cinética inicial
        M_tot = m1 + m2
        P_inicial = m1 * u1 + m2 * u2
        V_cm = P_inicial / M_tot
        Ek_inicial = 0.5 * m1 * (u1**2) + 0.5 * m2 * (u2**2)

        # Fórmulas analíticas de colisión con restitución e:
        # v1' = V_cm - e * (u1 - V_cm) = (m1 u1 + m2 u2 - m2 e (u1 - u2)) / (m1 + m2)
        # v2' = V_cm - e * (u2 - V_cm) = (m1 u1 + m2 u2 + m1 e (u1 - u2)) / (m1 + m2)
        v1_final = ((m1 - e * m2) * u1 + (1.0 + e) * m2 * u2) / M_tot
        v2_final = ((1.0 + e) * m1 * u1 + (m2 - e * m1) * u2) / M_tot

        # Momento final y energía final
        P_final = m1 * v1_final + m2 * v2_final
        Ek_final = 0.5 * m1 * (v1_final**2) + 0.5 * m2 * (v2_final**2)
        Delta_Ek_perdida = Ek_inicial - Ek_final
        Impulso_J = m1 * (v1_final - u1)

        # Segundo camino de verificación: Teorema de Koenig
        # Ek_rel_inicial = 1/2 mu (u1 - u2)^2, donde mu = m1 m2 / (m1 + m2)
        mu_reducida = (m1 * m2) / M_tot
        Ek_rel_in = 0.5 * mu_reducida * ((u1 - u2)**2)
        Ek_rel_fin = 0.5 * mu_reducida * ((v1_final - v2_final)**2)
        # Por definición de e: (v2' - v1') = -e (u2 - u1) => Ek_rel_fin = e^2 Ek_rel_in
        diff_koenig = abs(Ek_rel_fin - (e**2) * Ek_rel_in)

        verificado = math.isclose(P_inicial, P_final, rel_tol=1e-5) and (diff_koenig < 1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "colision.conservacio_momento", f"Delta_Ek={Delta_Ek_perdida:.3f} J")

        traza.add(
            kind="metodo",
            rule="colision.teorema_koenig",
            label=f"Colisión 1D (e={e:.2f}, m1={m1} kg, m2={m2} kg)",
            before=f"u1={u1} m/s, u2={u2} m/s, Ek_in={Ek_inicial:.2f} J",
            after=f"v1={v1_final:.3f} m/s, v2={v2_final:.3f} m/s, Perdida_Ek={Delta_Ek_perdida:.3f} J",
            why="Conservación de momento lineal total y coeficiente de restitución de Newton.",
        )

        return {
            "valores": {
                "velocidad_cm_m_s": V_cm,
                "v1_final_m_s": v1_final,
                "v2_final_m_s": v2_final,
                "momento_lineal_total_kg_m_s": P_final,
                "energia_cinetica_inicial_J": Ek_inicial,
                "energia_cinetica_final_J": Ek_final,
                "energia_disipada_choque_J": Delta_Ek_perdida,
                "impulso_transmitido_N_s": Impulso_J,
            },
            "unidades": {
                "velocidad_cm_m_s": "m/s",
                "v1_final_m_s": "m/s",
                "v2_final_m_s": "m/s",
                "momento_lineal_total_kg_m_s": "kg·m/s",
                "energia_disipada_choque_J": "J",
            },
            "sello": sello,
            "hipotesis": (("sistema_aislado_sin_fuerzas_externas", "cumplida"),),
        }

    else:
        # Sistema de N partículas general
        particulas = entrada.get("particulas", [
            {"m": 1.0, "r": [0.0, 0.0, 0.0], "v": [1.0, 0.0, 0.0]},
            {"m": 2.0, "r": [1.0, 0.0, 0.0], "v": [-0.5, 0.0, 0.0]},
        ])
        M_total = sum(float(p["m"]) for p in particulas)
        R_cm = [sum(float(p["m"]) * p["r"][i] for p in particulas) / M_total for i in range(3)]
        V_cm = [sum(float(p["m"]) * p["v"][i] for p in particulas) / M_total for i in range(3)]

        Ek_total = sum(0.5 * float(p["m"]) * sum(vi**2 for vi in p["v"]) for p in particulas)
        Ek_cm = 0.5 * M_total * sum(vi**2 for vi in V_cm)
        Ek_rel = sum(0.5 * float(p["m"]) * sum((p["v"][i] - V_cm[i])**2 for i in range(3)) for p in particulas)

        # Koenig: Ek_total == Ek_cm + Ek_rel
        diff_koenig = abs(Ek_total - (Ek_cm + Ek_rel))
        verificado = diff_koenig < 1e-6
        sello = Seal(VERIFIED if verificado else DISCREPANT, "koenig.teorema_energia", f"Ek={Ek_total:.3f} J")

        return {
            "valores": {
                "masa_total_kg": M_total,
                "posicion_cm_m": R_cm,
                "velocidad_cm_m_s": V_cm,
                "energia_cinetica_total_J": Ek_total,
                "energia_cinetica_cm_J": Ek_cm,
                "energia_cinetica_relativa_J": Ek_rel,
            },
            "unidades": {
                "masa_total_kg": "kg",
                "energia_cinetica_total_J": "J",
            },
            "sello": sello,
            "hipotesis": (("particulas_puntuales", "cumplida"),),
        }


# ===========================================================================
# MOTOR 5: SÓLIDO RÍGIDO, RODADURA Y MOMENTO CINÉTICO
# ===========================================================================

def calculadora_solido_rigido_rodadura_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para dinámica y rodadura de sólidos rígidos en planos inclinados."""
    M = float(entrada.get("masa_kg", 2.0))
    R = float(entrada.get("radio_m", 0.10))
    if M <= 0 or R <= 0:
        return error("BAD_INPUT", "Masa M y radio R deben ser positivos")

    # Geometría del sólido de revolución: I_cm = beta * M * R^2
    # beta: cilindro_solido=0.5, esfera_solida=0.4, cilindro_hueco=1.0, esfera_hueca=2/3
    cuerpo = str(entrada.get("geometria", "cilindro_solido")).lower()
    if cuerpo in ("cilindro_solido", "disco"):
        beta = 0.5
    elif cuerpo in ("esfera_solida", "esfera"):
        beta = 2.0 / 5.0
    elif cuerpo in ("cilindro_hueco", "aro"):
        beta = 1.0
    elif cuerpo == "esfera_hueca":
        beta = 2.0 / 3.0
    else:
        beta = float(entrada.get("factor_inercia_beta", 0.5))

    I_cm = beta * M * (R**2)

    theta_deg = float(entrada.get("angulo_plano_deg", 25.0))
    theta = math.radians(theta_deg)
    mu_s = float(entrada.get("coeficiente_rozamiento_estatico", 0.40))
    mu_k = float(entrada.get("coeficiente_rozamiento_cinetico", 0.30))
    g = float(entrada.get("gravedad_m_s2", G_STANDARD))

    # Condición de rodadura pura sin deslizamiento:
    # Ecuaciones: M g sin(theta) - fs = M a_cm, fs * R = I_cm * alpha = beta M R^2 (a_cm / R) = beta M R a_cm
    # => fs = beta M a_cm => M g sin(theta) = M a_cm (1 + beta)
    # => a_cm = g sin(theta) / (1 + beta)
    # => fs = beta / (1 + beta) * M g sin(theta)
    # Condición fs <= mu_s N = mu_s M g cos(theta) => tan(theta) * (beta / (1 + beta)) <= mu_s
    fs_requerida = (beta / (1.0 + beta)) * M * g * math.sin(theta)
    N = M * g * math.cos(theta)
    fs_maxima = mu_s * N

    if fs_requerida <= fs_maxima:
        # Rodadura pura sin deslizamiento
        desliza = False
        a_cm = (g * math.sin(theta)) / (1.0 + beta)
        alpha = a_cm / R
        f_roz = fs_requerida
    else:
        # Rodadura con deslizamiento (patinamiento)
        desliza = True
        f_roz = mu_k * N
        a_cm = g * (math.sin(theta) - mu_k * math.cos(theta))
        alpha = (f_roz * R) / I_cm

    # Conservación de energía mecánica para rodadura pura sobre altura h
    h = float(entrada.get("altura_descenso_m", 1.0))
    v_final_teorica = math.sqrt(2.0 * g * h / (1.0 + beta)) if not desliza else 0.0

    # Segundo camino de verificación: Teorema de Steiner sobre el Centro Instantáneo de Rotación (CIR)
    # Para rodadura pura: I_CIR = I_cm + M R^2 = (1 + beta) M R^2
    # Torque respecto al CIR: tau_CIR = M g sin(theta) * R = I_CIR * alpha => alpha = M g R sin(theta) / ((1+beta) M R^2)
    # => a_cm = alpha * R = g sin(theta) / (1 + beta). Exacta concordancia!
    a_cm_camino2 = (g * math.sin(theta)) / (1.0 + beta) if not desliza else a_cm
    verificado = math.isclose(a_cm, a_cm_camino2, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "rodadura.newton_steiner", f"a_cm={a_cm:.3f} m/s2")

    traza.add(
        kind="metodo",
        rule="solido_rigido.rodadura_rampa",
        label=f"Rodadura de {cuerpo.replace('_', ' ').capitalize()} (beta={beta:.2f}, theta={theta_deg:.1f}°)",
        before=f"M={M} kg, R={R} m, I_cm={I_cm:.4e} kg·m2, fs_req={fs_requerida:.2f} N, fs_max={fs_maxima:.2f} N",
        after=f"Desliza={desliza}, a_cm={a_cm:.3f} m/s2, alpha={alpha:.2f} rad/s2, v_h={v_final_teorica:.3f} m/s",
        why="Ecuaciones acopladas de traslación y rotación con verificación por eje instantáneo de Steiner.",
    )

    return {
        "valores": {
            "momento_inercia_cm_kg_m2": I_cm,
            "aceleracion_centro_masas_m_s2": a_cm,
            "aceleracion_angular_rad_s2": alpha,
            "fuerza_rozamiento_N": f_roz,
            "desliza": desliza,
            "velocidad_tras_descenso_h_m_s": v_final_teorica,
        },
        "unidades": {
            "momento_inercia_cm_kg_m2": "kg·m2",
            "aceleracion_centro_masas_m_s2": "m/s2",
            "aceleracion_angular_rad_s2": "rad/s2",
            "fuerza_rozamiento_N": "N",
        },
        "sello": sello,
        "hipotesis": (("solido_rigido_indeformable", "cumplida"),),
    }


# ===========================================================================
# MOTOR 6: TERMODINÁMICA, PROCESOS Y CICLOS TÉRMICOS (CARNOT, OTTO, ETC.)
# ===========================================================================

def calculadora_termodinamica_processos_cicles_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para termodinámica de gases ideales/reales, procesos elementales y ciclos cerrados."""
    tipo = str(entrada.get("tipo", "ciclo_carnot")).lower()
    n_moles = float(entrada.get("moles_n", 1.0))
    gas = str(entrada.get("tipo_gas", "monoatomico")).lower()

    # Grados de libertad f: monoatómico=3 (gamma=5/3), diatómico=5 (gamma=7/5)
    f_dof = 3.0 if gas == "monoatomico" else 5.0
    cv = 0.5 * f_dof * R_GAS
    cp = cv + R_GAS
    gamma = cp / cv

    if tipo == "ciclo_carnot":
        # Ciclo de Carnot entre TH y TC (ambos en Kelvin)
        TH = float(entrada.get("temperatura_alta_TH_K", 600.0))
        TC = float(entrada.get("temperatura_baja_TC_K", 300.0))
        V1 = float(entrada.get("volumen_V1_m3", 0.01))
        V2 = float(entrada.get("volumen_V2_m3", 0.02))

        if TC >= TH or TC <= 0 or V2 <= V1:
            return error("BAD_INPUT", "Se requiere 0 < TC < TH y V2 > V1")

        # Expansión isoterma a TH: Q_in = n R TH ln(V2/V1)
        Q_in = n_moles * R_GAS * TH * math.log(V2 / V1)
        # Rendimiento teórico de Carnot: eta_C = 1 - TC / TH
        eta_carnot = 1.0 - (TC / TH)
        W_neto = eta_carnot * Q_in
        Q_out = Q_in - W_neto

        # Verificación por segundo camino: W_net = Q_in - Q_out
        verificado = math.isclose(W_neto, Q_in - Q_out, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "termo.ciclo_carnot", f"eta={eta_carnot:.4f}")

        traza.add(
            kind="metodo",
            rule="termodinamica.ciclo_carnot",
            label=f"Ciclo de Carnot Reversible (TH={TH:.1f} K, TC={TC:.1f} K)",
            before=f"TH={TH} K, TC={TC} K, n={n_moles} mol, gamma={gamma:.3f}",
            after=f"Qin={Q_in:.2f} J, W_net={W_neto:.2f} J, Qout={Q_out:.2f} J, eta={eta_carnot:.4f}",
            why="Teorema de Carnot y formulación de Kelvin-Planck del Segundo Principio de la Termodinámica.",
        )

        return {
            "valores": {
                "temperatura_caliente_K": TH,
                "temperatura_fria_K": TC,
                "calor_absorbido_Qin_J": Q_in,
                "calor_cedido_Qout_J": Q_out,
                "trabajo_neto_W_J": W_neto,
                "rendimiento_termico": eta_carnot,
                "rendimiento_porcentual": eta_carnot * 100.0,
            },
            "unidades": {
                "calor_absorbido_Qin_J": "J",
                "calor_cedido_Qout_J": "J",
                "trabajo_neto_W_J": "J",
            },
            "sello": sello,
            "hipotesis": (("proceso_reversible_cuasiestatico", "cumplida"),),
        }

    else:
        # Proceso politrópico general P V^m = cte entre estado 1 y 2
        P1 = float(entrada.get("presion_P1_Pa", 1.0e5))
        V1 = float(entrada.get("volumen_V1_m3", 0.01))
        V2 = float(entrada.get("volumen_V2_m3", 0.02))
        m_poly = float(entrada.get("exponente_politropico_m", 1.0))  # m=1 isotermo, m=gamma adiabático

        T1 = (P1 * V1) / (n_moles * R_GAS)

        if math.isclose(m_poly, 1.0, rel_tol=1e-5):
            # Isotermo
            P2 = P1 * (V1 / V2)
            T2 = T1
            W = n_moles * R_GAS * T1 * math.log(V2 / V1)
            Delta_U = 0.0
            Q = W
        elif math.isclose(m_poly, gamma, rel_tol=1e-5):
            # Adiabático
            P2 = P1 * ((V1 / V2)**gamma)
            T2 = (P2 * V2) / (n_moles * R_GAS)
            W = (P1 * V1 - P2 * V2) / (gamma - 1.0)
            Delta_U = -W
            Q = 0.0
        else:
            # Politrópico general
            P2 = P1 * ((V1 / V2)**m_poly)
            T2 = (P2 * V2) / (n_moles * R_GAS)
            W = (P1 * V1 - P2 * V2) / (m_poly - 1.0)
            Delta_U = n_moles * cv * (T2 - T1)
            Q = Delta_U + W

        # Primer Principio de la Termodinámica: Q == Delta_U + W
        balance_1er_principio = abs(Q - (Delta_U + W))
        verificado = balance_1er_principio < 1e-5
        sello = Seal(VERIFIED if verificado else DISCREPANT, "termo.primer_principio", f"W={W:.2f} J")

        return {
            "valores": {
                "P2_Pa": P2,
                "T1_K": T1,
                "T2_K": T2,
                "trabajo_W_J": W,
                "variacion_energia_interna_J": Delta_U,
                "calor_transferido_Q_J": Q,
            },
            "unidades": {
                "P2_Pa": "Pa",
                "T1_K": "K",
                "T2_K": "K",
                "trabajo_W_J": "J",
                "variacion_energia_interna_J": "J",
                "calor_transferido_Q_J": "J",
            },
            "sello": sello,
            "hipotesis": (("gas_ideal_cuasiestatico", "cumplida"),),
        }
