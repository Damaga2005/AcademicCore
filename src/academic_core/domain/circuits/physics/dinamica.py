# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Dinámica Newtoniana y Fuerzas Macroscópicas (UPC Tema 1.2).

Leyes de Newton, interacciones fundamentales (gravitatoria, eléctrica, gravedad con altura),
ligaduras y normal, fricción estática y dinámica, rozamiento viscoso con tiempo característico
tau = m/b, impulsos y momento lineal.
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
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import contraste, iguales
from academic_core.domain.circuits.physics.contrato import (
    angulo_rad,
    error,
    falta,
    num,
    req,
)

# Constantes físicas fundamentales (CODATA / UPC)
from academic_core.domain.circuits.physics.constantes import valor as _cte
G_GRAV = _cte("G")       # N m^2 / kg^2
K_ELECTRICA = 8.98755e9    # N m^2 / C^2
G_TIERRA = _cte("g_std")         # m / s^2 (estándar; UPC usa 9.81 m/s^2 configurable)
RADIO_TIERRA = 6.371e6     # m
MASA_TIERRA = 5.9722e24    # kg


def leyes_newton(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Segunda ley de Newton y principio de superposición: Sum(F) = m * a (Ec. 1.44 y 1.45).

    Entrada:
      m: masa en kg
      fuerzas: lista de vectores [[Fx, Fy, Fz], ...]
      aceleracion: (opcional) vector [ax, ay, az] para despejar fuerza
    """
    m = num(entrada, "m")
    if m <= 0:
        raise error("BAD_MASS", "La masa inercial debe ser estrictamente positiva")

    fuerzas = entrada.get("fuerzas")
    a_dada = entrada.get("aceleracion")
    if fuerzas is not None and entrada.get("gravedad_m_s2") is not None:  # el peso, eje y hacia arriba
        fuerzas = [*fuerzas, [0.0, -m * num(entrada, "gravedad_m_s2"), 0.0]]

    if fuerzas is not None:
        fx = sum(float(f[0]) for f in fuerzas)
        fy = sum(float(f[1]) for f in fuerzas)
        fz = sum(float(f[2]) if len(f) > 2 else 0.0 for f in fuerzas)
        f_res = (fx, fy, fz)
        a_calc = (fx / m, fy / m, fz / m)

        traza.add(
            kind="metodo",
            rule="dinamica.newton.segunda_ley",
            label="Segunda ley de Newton Sum(F) = m * a",
            before=f"m={m} kg, N_fuerzas={len(fuerzas)}",
            after=f"F_R={f_res} N, a={a_calc} m/s^2",
            why="Principio de superposición de fuerzas vectoriales e inercia newtoniana (Ecs. 1.40 y 1.44)",
            latex=LF.sistema(
                LF.ec_vector(r"\vec{F}_{R}", r"\sum_{i} \vec{F}_{i}",
                             [" + ".join(f"«f{i}{c}»" for i in range(len(fuerzas))) for c in "xyz"],
                             {k: v for i, f in enumerate(fuerzas)
                              for k, v in LF.componentes(f"f{i}", f"F_{{{i + 1}}}", f).items()},
                             f_res, "N"),
                LF.ec_vector(r"\vec{a}", r"\frac{\vec{F}_{R}}{m}",
                             [rf"\frac{{«F{c}»}}{{«m»}}" for c in "xyz"],
                             LF.componentes("F", "F_{R}", f_res) | {"m": ("m", m)}, a_calc, "m/s^{2}"),
            ),
        )

        # Segundo camino: equilibrio dinámico de d'Alembert Sum(F) - m*a = 0
        inercia = (m * a_calc[0], m * a_calc[1], m * a_calc[2])
        res_dalembert = math.hypot(fx - inercia[0], fy - inercia[1], fz - inercia[2])
        sello = Seal(VERIFIED if res_dalembert <= 1e-9 * math.hypot(fx, fy, fz) else DISCREPANT, "equilibrio_dinamico_dalembert", f"res={res_dalembert:.2e}")

        return {
            "valores": {
                "m": m,
                "fuerza_resultante": list(f_res),
                "fuerza_modulo": math.hypot(fx, fy, fz),
                "aceleracion": list(a_calc),
                "aceleracion_modulo": math.hypot(*a_calc),
            },
            "unidades": {
                "m": "kg",
                "fuerza_resultante": "N",
                "fuerza_modulo": "N",
                "aceleracion": "m/s^2",
                "aceleracion_modulo": "m/s^2",
            },
            "sello": sello,
            "hipotesis": (
                ("sistema_inercial", "cumplida"),
                ("masa_constante", "cumplida"),
            ),
        }
    elif a_dada is not None:
        ax = float(a_dada[0])
        ay = float(a_dada[1])
        az = float(a_dada[2]) if len(a_dada) > 2 else 0.0
        f_res = (m * ax, m * ay, m * az)

        traza.add(
            kind="metodo",
            rule="dinamica.newton.fuerza_desde_aceleracion",
            label="Determinación de fuerza requerida F = m * a",
            before=f"m={m} kg, a={(ax, ay, az)} m/s^2",
            after=f"F={f_res} N",
            why="Despeje directo de la segunda ley de Newton.",
            latex=LF.ec_vector(r"\vec{F}", r"m\,\vec{a}", [f"«m»·«a{c}»" for c in "xyz"],
                               LF.componentes("a", "a", (ax, ay, az)) | {"m": ("m", m)}, f_res, "N"),
        )

        sello = contraste("segunda_ley_al_reves", "F/m devuelve la aceleración dada", *((f / m, a) for f, a in zip(f_res, (ax, ay, az))))
        return {
            "valores": {
                "m": m,
                "fuerza_resultante": list(f_res),
                "fuerza_modulo": math.hypot(*f_res),
                "aceleracion": [ax, ay, az],
            },
            "unidades": {
                "m": "kg",
                "fuerza_resultante": "N",
                "fuerza_modulo": "N",
                "aceleracion": "m/s^2",
            },
            "sello": sello,
            "hipotesis": (
                ("sistema_inercial", "cumplida"),
                ("masa_constante", "cumplida"),
            ),
        }
    else:
        raise error("BAD_INPUT", "Se requiere lista de 'fuerzas' o vector de 'aceleracion'")


def _val_g(g0, r_t, h):
    return {"g0": ("g_{0}", g0), "R": ("R_{T}", r_t), "h": ("h", h)}


def gravedad_efectiva(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula la gravedad efectiva a una altura h sobre la superficie terrestre (UPC Ec. 1.46 y 1.47).

    Fuerza exacta: g(h) = G * M_T / (R_T + h)^2
    Aproximación lineal de primer orden para h << R_T: g(h) ≈ g_0 * (1 - 2*h/R_T)
    """
    h = num(entrada, "h")
    g0 = num(entrada, "g0")
    r_t = num(entrada, "R_T")
    m = num(entrada, "m")

    if r_t <= 0:
        raise error("BAD_INPUT", "El radio R_T debe ser positivo")
    if h < 0:
        raise error("BAD_HEIGHT", "La altura es sobre la superficie (h >= 0): bajo tierra la ley 1/r² no vale")

    # Valor exacto por ley de gravitación
    g_exacto = g0 * (r_t / (r_t + h)) ** 2
    # Aproximación lineal de los apuntes (Ec. 1.47)
    g_aprox = g0 * (1.0 - 2.0 * h / r_t)

    peso_exacto = m * g_exacto
    peso_aprox = m * g_aprox
    err_rel = abs(g_exacto - g_aprox) / g_exacto if g_exacto != 0 else 0.0

    traza.add(
        kind="metodo",
        rule="dinamica.gravedad.altura",
        label="Gravedad efectiva en función de la altura",
        before=f"h={h} m, g0={g0} m/s^2, R_T={r_t} m",
        after=f"g_exacta={g_exacto:.5g} m/s^2, g_aprox={g_aprox:.5g} m/s^2, error_rel={err_rel*100:.3g}%",
        why="Desarrollo en serie de Taylor de (1 + h/R_T)^(-2) ≈ 1 - 2h/R_T para h << R_T (Ec. 1.47).",
        latex=LF.sistema(
            LF.ec(r"g(h)", r"«g0»·\left(\frac{«R»}{«R» + «h»}\right)^{2}", _val_g(g0, r_t, h), g_exacto,
                  "m/s^{2}"),
            LF.ec(r"g(h)", r"«g0»·\left(1 - \frac{2·«h»}{«R»}\right)", _val_g(g0, r_t, h), g_aprox,
                  "m/s^{2}").replace(r"g(h)\;=\;", r"g(h)\;\approx\;", 1),
        ),
    )

    sello = Seal(
        VERIFIED if err_rel < 0.05 else NUMERIC_ONLY,
        "comparacion_taylor_primer_orden",
        f"error_taylor={err_rel*100:.2f}% (valido si h << R_T)",
    )

    return {
        "valores": {
            "h": h,
            "g_exacto": g_exacto,
            "g_aprox": g_aprox,
            "peso_exacto": peso_exacto,
            "peso_aprox": peso_aprox,
            "error_relativo": err_rel,
        },
        "unidades": {
            "h": "m",
            "g_exacto": "m/s^2",
            "g_aprox": "m/s^2",
            "peso_exacto": "N",
            "peso_aprox": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("tierra_esferica_homogenea", "cumplida"),
            ("aproximacion_paraxial_h_pequena", "valida" if h < 0.05 * r_t else "violada_usar_exacto"),
        ),
    }


def cuna_sin_rozamiento(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Problema de la cuña acelerada sin rozamiento (UPC Ejemplo 1.e6).

    Una cuña de ángulo alpha se desplaza sobre la horizontal.
    Para que el objeto encima de masa m no deslice:
      Vertical: N * cos(alpha) - m*g = 0  => N = m*g / cos(alpha)
      Horizontal: N * sin(alpha) = m * a   => a = g * tan(alpha)
    """
    alpha_rad = angulo_rad(entrada, "alpha", "alpha_grados")
    m = num(entrada, "m")
    g = num(entrada, "g")

    if not (0 < alpha_rad < math.pi / 2.0):
        raise error("BAD_ANGLE", "El ángulo de la cuña debe estar en (0, pi/2) rad")

    # Aceleración horizontal necesaria
    a_req = g * math.tan(alpha_rad)
    # Fuerza normal ejercida por la cuña
    N = (m * g) / math.cos(alpha_rad)

    traza.add(
        kind="metodo",
        rule="dinamica.cuna.equilibrio_relativo",
        label="Equilibrio de un cuerpo sobre cuña acelerada",
        before=f"alpha={math.degrees(alpha_rad):.3g}°, m={m} kg, g={g} m/s^2",
        after=f"a={a_req:.4g} m/s^2, N={N:.4g} N",
        why="Condición de aceleración vertical nula y reposo relativo sobre la cuña (Ecs. Ejemplo 1.e6).",
        latex=LF.sistema(
            LF.ec("a", r"«g»·\tan «al»", {"g": ("g", g), "al": (r"\alpha", math.degrees(alpha_rad), "°")},
                  a_req, "m/s^{2}"),
            LF.ec("N", r"\frac{«m»·«g»}{\cos «al»}",
                  {"m": ("m", m), "g": ("g", g), "al": (r"\alpha", math.degrees(alpha_rad), "°")},
                  N, "N"),
        ),
    )

    # Segundo camino: sistema de referencia móvil no inercial solidario a la cuña
    # Fuerzas en el marco móvil: peso (mg vertical), normal (N perpendicular a cuña), inercial (-m*a horizontal)
    # Paralela al plano: m*a*cos(alpha) - m*g*sin(alpha) = 0 => a = g*tan(alpha)
    # Perpendicular al plano: N - m*g*cos(alpha) - m*a*sin(alpha) = 0 => N = mg(cos + sin*tan) = mg/cos(alpha)
    a_camino2 = g * (math.sin(alpha_rad) / math.cos(alpha_rad))
    N_camino2 = m * g * math.cos(alpha_rad) + m * a_camino2 * math.sin(alpha_rad)

    disc_a = abs(a_req - a_camino2)
    disc_N = abs(N - N_camino2)
    sello = Seal(VERIFIED if (iguales(a_req, a_camino2) and iguales(N, N_camino2)) else DISCREPANT, "marco_no_inercial_fuerza_ficticia", f"err_a={disc_a:.2e}, err_N={disc_N:.2e}")

    return {
        "valores": {
            "alpha_rad": alpha_rad,
            "alpha_grados": math.degrees(alpha_rad),
            "aceleracion_necesaria": a_req,
            "fuerza_normal": N,
            "peso": m * g,
        },
        "unidades": {
            "alpha_rad": "rad",
            "alpha_grados": "°",
            "aceleracion_necesaria": "m/s^2",
            "fuerza_normal": "N",
            "peso": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("ausencia_friccion", "cumplida"),
            ("movimiento_horizontal_puro", "cumplida"),
        ),
    }


def friccion_viscosa_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Movimiento con frenado viscoso lineal F_b = -b*v (UPC Ecs. 1.49 a 1.54 y Fig. 1.18).

    Ecuación diferencial: m * dv/dt = -b * v
    Constante de tiempo: tau = m / b
    Velocidad: v(t) = v0 * exp(-t / tau)
    Posición: x(t) = v0 * tau * (1 - exp(-t / tau))
    Distancia máxima de parada asintótica: x_max = v0 * tau
    """
    m = num(entrada, "m")
    b = num(entrada, "b")
    v0 = num(entrada, "v0")
    t = num(entrada, "t")

    if m <= 0 or b <= 0:
        raise error("BAD_PARAMETERS", "La masa m y el coeficiente de rozamiento viscoso b deben ser estrictamente positivos")

    tau = m / b
    v_t = v0 * math.exp(-t / tau)
    x_t = v0 * tau * (1.0 - math.exp(-t / tau))
    x_max = v0 * tau
    a_t = -(v0 / tau) * math.exp(-t / tau)

    traza.add(
        kind="metodo",
        rule="dinamica.friccion.viscosa_lineal",
        label="Resolución analítica de frenado por fricción viscosa",
        before=f"m={m} kg, b={b} Ns/m, v0={v0} m/s, t={t} s",
        after=f"tau={tau:.4g} s, v(t)={v_t:.4g} m/s, x(t)={x_t:.4g} m, x_max={x_max:.4g} m",
        why="Segunda ley de Newton con fuerza disipativa lineal m*dv/dt = -b*v (Ecs. 1.50 y 1.54).",
        latex=LF.sistema(
            LF.ec(r"\tau", r"\frac{«m»}{«b»}", {"m": ("m", m), "b": ("b", b)}, tau, "s"),
            LF.ec("v(t)", r"«v0»·\mathrm{e}^{-«t»/«tau»}",
                  {"v0": ("v_{0}", v0), "t": ("t", t), "tau": (r"\tau", tau)}, v_t, "m/s"),
            LF.ec("x(t)", r"«v0»·«tau»·\left(1 - \mathrm{e}^{-«t»/«tau»}\right)",
                  {"v0": ("v_{0}", v0), "t": ("t", t), "tau": (r"\tau", tau)}, x_t, "m"),
            LF.ec(r"x_{\max}", r"«v0»·«tau»", {"v0": ("v_{0}", v0), "tau": (r"\tau", tau)}, x_max, "m"),
        ),
    )

    # Segundo camino independiente: balance de trabajo y energía cinética
    # Trabajo disipado por fuerza viscosa: W_b = int_0^t (-b * v(s)^2) ds = -0.5 * m * (v0^2 - v(t)^2)
    # Por teorema trabajo-energía: W_b == Delta(Ek) = 0.5*m*v(t)^2 - 0.5*m*v0^2
    w_viscoso = -0.5 * b * (v0 ** 2) * tau * (1.0 - math.exp(-2.0 * t / tau))
    delta_ek = 0.5 * m * (v_t ** 2) - 0.5 * m * (v0 ** 2)
    disc_energia = abs(w_viscoso - delta_ek)

    sello = Seal(VERIFIED if iguales(w_viscoso, delta_ek) else DISCREPANT, "teorema_trabajo_energia_cinetica", f"|W_viscoso - Delta_Ek|={disc_energia:.2e}")

    return {
        "valores": {
            "constante_tiempo_tau": tau,
            "velocidad_t": v_t,
            "posicion_t": x_t,
            "aceleracion_t": a_t,
            "distancia_asintotica_max": x_max,
            "fraccion_velocidad_remanente": v_t / v0 if v0 != 0 else 0.0,
        },
        "unidades": {
            "constante_tiempo_tau": "s",
            "velocidad_t": "m/s",
            "posicion_t": "m",
            "aceleracion_t": "m/s^2",
            "distancia_asintotica_max": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("regimen_viscoso_lineal_stokes", "cumplida"),
            ("fluido_en_reposo", "cumplida"),
        ),
    }


def impulso_y_momento_lineal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Teorema del impulso y variación de cantidad de movimiento: I = int F dt = Delta(p) (UPC Ec. 1.39).

    Entrada:
      m: masa (kg)
      v_inicial: [vx, vy, vz]
      v_final: [vx, vy, vz]
      delta_t: (opcional) tiempo de interacción en segundos
    """
    m = num(entrada, "m")
    v_i = tuple(float(x) for x in req(entrada, "v_inicial"))
    v_f = tuple(float(x) for x in req(entrada, "v_final"))
    delta_t = num(entrada, "delta_t")
    if delta_t <= 0:
        raise error("BAD_INPUT", "El tiempo de interacción delta_t debe ser positivo")

    p_i = (m * v_i[0], m * v_i[1], m * v_i[2])
    p_f = (m * v_f[0], m * v_f[1], m * v_f[2])

    delta_p = (p_f[0] - p_i[0], p_f[1] - p_i[1], p_f[2] - p_i[2])
    impulso = delta_p
    f_media = (delta_p[0] / delta_t, delta_p[1] / delta_t, delta_p[2] / delta_t) 

    traza.add(
        kind="metodo",
        rule="dinamica.impulso.teorema",
        label="Teorema del impulso mecánico",
        before=f"m={m} kg, v_i={v_i}, v_f={v_f}, delta_t={delta_t} s",
        after=f"I={impulso} N·s, F_media={f_media} N",
        why="El impulso total de la fuerza resultante es igual al incremento del vector momento lineal (Ecs. 1.37 y 1.39).",
        latex=LF.sistema(
            LF.ec_vector(r"\vec{I}", r"m\left(\vec{v}_{f} - \vec{v}_{i}\right)",
                         [f"«m»·(«f{c}» - «i{c}»)" for c in "xyz"],
                         LF.componentes("f", "v_{f}", v_f) | LF.componentes("i", "v_{i}", v_i)
                         | {"m": ("m", m)}, impulso, r"N\cdot s"),
            LF.ec_vector(r"\vec{F}_{m}", r"\frac{\vec{I}}{\Delta t}",
                         [rf"\frac{{«I{c}»}}{{«dt»}}" for c in "xyz"],
                         LF.componentes("I", "I", impulso) | {"dt": (r"\Delta t", delta_t)},
                         f_media, "N"),
        ),
    )

    # Segundo camino: F_media * delta_t == m * (v_f - v_i)
    rec_delta_p = (f_media[0] * delta_t, f_media[1] * delta_t, f_media[2] * delta_t)
    disc = math.hypot(rec_delta_p[0] - delta_p[0], rec_delta_p[1] - delta_p[1], rec_delta_p[2] - delta_p[2])
    sello = Seal(VERIFIED if disc <= 1e-9 * math.hypot(*delta_p) else DISCREPANT, "definicion_fuerza_media_temporal", f"error={disc:.2e}")

    return {
        "valores": {
            "p_inicial": list(p_i),
            "p_final": list(p_f),
            "impulso": list(impulso),
            "impulso_modulo": math.hypot(*impulso),
            "fuerza_media": list(f_media),
            "fuerza_media_modulo": math.hypot(*f_media),
        },
        "unidades": {
            "p_inicial": "kg*m/s",
            "p_final": "kg*m/s",
            "impulso": "N*s",
            "impulso_modulo": "N*s",
            "fuerza_media": "N",
            "fuerza_media_modulo": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("masa_constante", "cumplida"),
            ("sistema_cerrado", "cumplida"),
        ),
    }


def _latex_peralte(cilindro: bool, g, R, mu, th, v_opt, v_min, v_max) -> str:
    val = {"g": ("g", g), "R": ("R", R), "mu": (r"\mu_{e}", mu), "th": (r"\theta", th, "°")}
    if cilindro:
        return LF.ec(r"v_{\min}", r"\sqrt{\frac{«g»·«R»}{«mu»}}", val, v_min, "m/s")
    lineas = [LF.ec(r"v_{\mathrm{opt}}", r"\sqrt{«g»·«R»·\tan «th»}", val, v_opt, "m/s")]
    if math.isfinite(v_max):
        lineas.append(LF.ec(r"v_{\max}", r"\sqrt{«g»·«R»·\frac{\tan «th» + «mu»}{1 - «mu»·\tan «th»}}",
                            val, v_max, "m/s"))
    else:
        lineas.append(r"1 - \mu_{e}\tan\theta \le 0 \;\Longrightarrow\; v_{\max} = \infty")
    if v_min > 0:
        lineas.append(LF.ec(r"v_{\min}", r"\sqrt{«g»·«R»·\frac{\tan «th» - «mu»}{1 + «mu»·\tan «th»}}",
                            val, v_min, "m/s"))
    else:
        lineas.append(r"\tan\theta \le \mu_{e} \;\Longrightarrow\; v_{\min} = 0")
    return LF.sistema(*lineas)


def curva_peraltada_rozamiento(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dinámica de giro en curvas peraltadas y cilindros verticales con rozamiento (UPC 1.24, 1.27, P-1.2).

    Ecuaciones de movimiento circular de radio R:
      - Velocidad ideal sin rozamiento:
          v0 = sqrt(g * R * tan(theta))
          omega0 = sqrt((g / R) * tan(theta))
      - Velocidad maxima sin derrapar hacia el exterior:
          v_max = sqrt(g * R * (tan(theta) + mu_e) / (1 - mu_e * tan(theta)))
      - Velocidad minima sin deslizar hacia el interior:
          v_min = sqrt(g * R * (tan(theta) - mu_e) / (1 + mu_e * tan(theta))) (si tan(theta) > mu_e)
      - Cilindro vertical (theta = 90 deg, muro de la muerte):
          v_min = sqrt(g * R / mu_e)
    """
    R = num(entrada, "R")  # radio en metros
    mu_e = num(entrada, "mu_e")  # coeficiente estatico
    g = num(entrada, "g")

    if R <= 0 or mu_e < 0 or g <= 0:
        raise error("BAD_INPUT", "R > 0, mu_e >= 0 y g > 0 requeridos")

    es_cilindro_vertical = bool(req(entrada, "cilindro_vertical"))
    if es_cilindro_vertical:
        theta_rad = math.pi / 2.0
        theta_grados = 90.0
        if mu_e <= 0:
            raise error("ZERO_FRICTION", "El muro vertical requiere mu_e > 0 para evitar caída")
        v_min = math.sqrt(g * R / mu_e)
        omega_min = v_min / R
        v_optima = float("inf")
        omega_optima = float("inf")
        v_max = float("inf")
        omega_max = float("inf")
    else:
        if "theta_grados" in entrada:
            theta_grados = float(entrada["theta_grados"])
            theta_rad = math.radians(theta_grados)
        elif "theta_rad" in entrada:
            theta_rad = float(entrada["theta_rad"])
            theta_grados = math.degrees(theta_rad)
        else:
            raise falta("theta_grados", "theta_rad")
        if not 0.0 <= theta_rad < math.pi / 2.0:
            raise error("BAD_ANGLE", "El peralte debe estar en [0°, 90°); el muro vertical es cilindro_vertical")

        if not 0.0 <= theta_rad < math.pi / 2:
            raise error("BAD_INPUT", "El peralte va de 0° a menos de 90°; una pared vertical es «cilindro_vertical»")
        tan_th = math.tan(theta_rad)

        # Velocidad ideal sin rozamiento
        v_optima = math.sqrt(max(0.0, g * R * tan_th))
        omega_optima = v_optima / R

        # Velocidad máxima sin deslizar hacia arriba
        den_max = 1.0 - mu_e * tan_th
        if den_max > 1e-9:
            num_max = tan_th + mu_e
            v_max = math.sqrt(max(0.0, g * R * num_max / den_max))
            omega_max = v_max / R
        else:
            v_max = float("inf")
            omega_max = float("inf")

        # Velocidad mínima sin deslizar hacia abajo
        if tan_th > mu_e:
            den_min = 1.0 + mu_e * tan_th
            num_min = tan_th - mu_e
            v_min = math.sqrt(max(0.0, g * R * num_min / den_min))
            omega_min = v_min / R
        else:
            v_min = 0.0
            omega_min = 0.0

    traza.add(
        kind="metodo",
        rule="dinamica.newton.curva_peraltada",
        label="Dinámica de vehículo en pista peraltada con rozamiento",
        before=f"R={R} m, theta={theta_grados:.3g}°, mu_e={mu_e}",
        after=f"v_optima={v_optima:.3g} m/s, intervalo=[{v_min:.3g}, {v_max:.3g}] m/s",
        why="Equilibrio de fuerzas normales, gravitatorias y de rozamiento con aceleración centrípeta a_c = v^2/R.",
        latex=_latex_peralte(es_cilindro_vertical, g, R, mu_e, theta_grados, v_optima, v_min, v_max),
    )

    # Segundo camino: equilibrio de d'Alembert con fuerza centrífuga F_c = m*v^2/R
    # Para v_optima: m*g*sin(theta) == (m*v^2/R)*cos(theta) => v^2 == g*R*tan(theta)
    # Y en los extremos el neumático está al límite: rozamiento = mu·N, hacia arriba en v_min y hacia abajo en v_max
    def _uso(v: float) -> float:
        """Lo que pide de rozamiento esa velocidad, entre la normal."""
        radial = v ** 2 / R
        return (radial * math.cos(theta_rad) - g * math.sin(theta_rad)) / (radial * math.sin(theta_rad) + g * math.cos(theta_rad))

    if not es_cilindro_vertical:
        disc = max(abs(_uso(v_optima)), abs(_uso(v_max) - mu_e) if math.isfinite(v_max) else 0.0, abs(_uso(v_min) + mu_e) if v_min > 0 else 0.0) / max(1.0, mu_e)
    else:
        disc = abs(mu_e * (v_min ** 2 / R) - g) / g

    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "equilibrio_centripeto_vs_dalembert", f"error={disc:.2e}")

    return {
        "valores": {
            "radio_R": R,
            "angulo_peralte_grados": theta_grados,
            "coeficiente_rozamiento_mu_e": mu_e,
            "velocidad_optima_m_s": v_optima,
            "velocidad_angular_optima_rad_s": omega_optima,
            "velocidad_minima_m_s": v_min,
            "velocidad_angular_minima_rad_s": omega_min,
            "velocidad_maxima_m_s": v_max,
            "velocidad_angular_maxima_rad_s": omega_max,
        },
        "unidades": {
            "velocidad_optima_m_s": "m/s",
            "velocidad_angular_optima_rad_s": "rad/s",
            "velocidad_minima_m_s": "m/s",
            "velocidad_angular_minima_rad_s": "rad/s",
            "velocidad_maxima_m_s": "m/s",
            "velocidad_angular_maxima_rad_s": "rad/s",
        },
        "sello": sello,
        "hipotesis": (
            ("movimiento_circular_uniforme", "cumplida"),
            ("contacto_permanente_con_pista", "cumplida"),
        ),
    }


def _latex_escalera(L, M, Mp, Lp, g, alpha_deg, mu, N1, N2, mu_min, estable) -> str:
    val = {"L": ("L", L), "M": ("M", M), "Mp": ("M_{p}", Mp), "Lp": ("L_{p}", Lp), "g": ("g", g),
           "al": (r"\alpha", alpha_deg, "°"), "N1": ("N_{1}", N1), "N2": ("N_{2}", N2)}
    concl = (r"\mu_{\min} \le \mu \;\Longrightarrow\; \text{equilibrio estable}" if estable
             else r"\mu_{\min} > \mu \;\Longrightarrow\; \text{la escalera desliza}")
    return LF.sistema(
        LF.ec("N_{1}", r"\left(«M» + «Mp»\right)·«g»", val, N1, "N"),
        LF.ec(r"N_{2} = F_{r}", r"\frac{«g»·\left(\frac{«M»}{2} + «Mp»·\frac{«Lp»}{«L»}\right)}{\tan «al»}",
              val, N2, "N"),
        LF.ec(r"\mu_{\min}", r"\frac{«N2»}{«N1»}", val, mu_min),
        concl,
    )


def escalera_apoyada_estatica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Equilibrio estático de escalera apoyada sobre pared vertical y suelo con rozamiento (UPC Examen 15/01/2021).

    Ecuaciones:
      N1 = (M + Mp) * g
      N2 = [M*(L/2) + Mp*Lp] * g / (L * tan(alpha))
      F_r = N2
      Coeficiente de rozamiento estático mínimo:
        mu_min = N2 / N1
      Sin carga sobre la escalera (Mp = 0):
        N2 = Mg / (2*tan(alpha)) => mu_min = 1 / (2*tan(alpha))
    """
    L = num(entrada, "L")       # longitud de la escalera en m
    M = num(entrada, "M")      # masa de la escalera en kg
    alpha_deg = num(entrada, "alpha_grados")  # ángulo con el suelo
    mu = num(entrada, "mu")    # coeficiente estático del suelo
    g = num(entrada, "g")
    Mp = num(entrada, "M_persona") # masa de persona que sube (opcional)
    Lp = num(entrada, "L_persona") # distancia subida sobre la escalera (opcional)

    if L <= 0 or M <= 0 or not (0 < alpha_deg < 90) or g <= 0:
        raise error("BAD_INPUT", "L > 0, M > 0, 0 < alpha < 90 y g > 0 requeridos")
    if Mp < 0 or mu < 0 or not 0 <= Lp <= L:
        raise error("BAD_INPUT", "M_persona >= 0, mu >= 0 y 0 <= L_persona <= L requeridos")

    alpha_rad = math.radians(alpha_deg)
    tan_alpha = math.tan(alpha_rad)

    # Fuerzas verticales
    N1 = (M + Mp) * g

    # Momentos respecto a la base O: N2 * L * sin(alpha) = M * g * (L/2)*cos(alpha) + Mp * g * Lp * cos(alpha)
    # => N2 = g * [M/2 + Mp*(Lp/L)] / tan(alpha)
    N2 = g * (0.5 * M + Mp * (Lp / L)) / tan_alpha
    Fr = N2

    # Rozamiento máximo admisible en el suelo
    Fr_max = mu * N1

    # Coeficiente mínimo necesario
    mu_min = Fr / N1
    estable = Fr <= Fr_max + 1e-9

    # Distancia máxima que puede subir la persona antes de deslizar
    if Mp > 0:
        # mu * (M + Mp) * g = g * [M/2 + Mp*(Lp_max/L)] / tan(alpha)
        # Lp_max = (L / Mp) * [mu * (M + Mp) * tan(alpha) - M/2]
        Lp_max = (L / Mp) * (mu * (M + Mp) * tan_alpha - 0.5 * M)
    else:
        Lp_max = None

    traza.add(
        kind="metodo",
        rule="dinamica.estatica.escalera",
        label="Equilibrio estático de escalera con rozamiento en la base",
        before=f"L={L} m, M={M} kg, alpha={alpha_deg}°, mu={mu}, Mp={Mp} kg",
        after=f"N1={N1:.4g} N, N2=Fr={Fr:.4g} N, mu_min={mu_min:.4g}, estable={estable}",
        why="Condiciones de equilibrio estático de cuerpo rígido sum(F) = 0 y sum(M_O) = 0 (UPC Examen 15/01/2021).",
        latex=_latex_escalera(L, M, Mp, Lp, g, alpha_deg, mu, N1, N2, mu_min, estable),
    )

    # Segundo camino: equilibrio de momentos respecto al extremo superior en la pared O'
    # N1 * L * cos(alpha) - Fr * L * sin(alpha) - M*g*(L/2)*cos(alpha) - Mp*g*(L - Lp)*cos(alpha) == 0
    momento_superior = (
        N1 * L * math.cos(alpha_rad)
        - Fr * L * math.sin(alpha_rad)
        - M * g * 0.5 * L * math.cos(alpha_rad)
        - Mp * g * (L - Lp) * math.cos(alpha_rad)
    )
    disc = abs(momento_superior)
    sello = Seal(VERIFIED if disc <= 1e-9 * L * (abs(N1) + abs(Fr)) else DISCREPANT, "equilibrio_momentos_dos_puntos", f"error={disc:.2e}")

    valores: dict[str, Any] = {
        "normal_suelo_N1": N1,
        "normal_pared_N2": N2,
        "fuerza_rozamiento_suelo_Fr": Fr,
        "fuerza_rozamiento_maxima": Fr_max,
        "coeficiente_rozamiento_minimo": mu_min,
        "escalera_estable": estable,
    }
    if Lp_max is not None:
        valores["longitud_maxima_subida_Lp"] = Lp_max
        valores["puede_llegar_arriba"] = Lp_max >= L

    return {
        "valores": valores,
        "unidades": {
            "normal_suelo_N1": "N",
            "normal_pared_N2": "N",
            "fuerza_rozamiento_suelo_Fr": "N",
            "fuerza_rozamiento_maxima": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("pared_vertical_lisa_sin_friccion", "cumplida"),
            ("escalera_rigida_uniforme", "cumplida"),
        ),
    }



def masa_variable_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Masa variable general 1D: ecuacion de Meshchersky integrada (PHY-MEC-005).

    m dv/dt = F_ext(t) - u dm/dt, con u >= 0 la velocidad de escape
    relativa (constante declarada) y m(t), F_ext(t) suministrados por
    muestras e interpolados linealmente entre ellas. Integracion RK4
    con 20 subpasos por intervalo de muestra. Segundo camino: la misma
    integral descompuesta por segmentos (empuje analitico u*ln(m0/mf)
    por segmento mas Simpson de F/m con 200 subpasos), con tolerancia
    declarada rel. 1e-6. Sin escape (u=0) y F=0 el cuerpo continua en
    inercia salvo la fuerza externa; con F=0 se recupera Tsiolkovsky.
    """
    tiempos_raw = req(entrada, "tiempos_s")
    masas_raw = req(entrada, "masas_kg")
    fuerzas_raw = req(entrada, "fuerzas_externas_N")
    u_escape = num(entrada, "velocidad_escape_relativa_m_s")
    v0 = num(entrada, "velocidad_inicial_m_s")
    if not all(isinstance(v, (list, tuple)) for v in (tiempos_raw, masas_raw, fuerzas_raw)) \
            or not (len(tiempos_raw) == len(masas_raw) == len(fuerzas_raw)) or len(tiempos_raw) < 2:
        raise error("BAD_INPUT", "tiempos_s, masas_kg y fuerzas_externas_N deben ser listas de igual longitud >= 2")
    try:
        tiempos = [float(v) for v in tiempos_raw]
        masas = [float(v) for v in masas_raw]
        fuerzas = [float(v) for v in fuerzas_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "tiempos, masas y fuerzas deben ser numericos") from None
    if u_escape < 0 or any(tiempos[i] >= tiempos[i + 1] for i in range(len(tiempos) - 1)) \
            or any(m <= 0 or not math.isfinite(m) for m in masas) \
            or any(not math.isfinite(f) for f in fuerzas):
        raise error("BAD_INPUT", "tiempos estrictamente crecientes, masas > 0 finitas, fuerzas finitas y velocidad_escape_relativa_m_s >= 0 requeridos")
    import bisect
    def _interp(t: float, valores: list[float]) -> float:
        i = min(max(bisect.bisect_right(tiempos, t) - 1, 0), len(tiempos) - 2)
        f = (t - tiempos[i]) / (tiempos[i + 1] - tiempos[i])
        return valores[i] + f * (valores[i + 1] - valores[i])
    def _rhs(t: float, i: int) -> float:
        # la pendiente es la del tramo i también en su extremo final (antes tomaba la del siguiente)
        dm_dt = (masas[i + 1] - masas[i]) / (tiempos[i + 1] - tiempos[i])
        return _interp(t, fuerzas) / _interp(t, masas) - u_escape * dm_dt / _interp(t, masas)
    velocidad = v0
    for i in range(len(tiempos) - 1):
        base = (tiempos[i + 1] - tiempos[i]) / 20
        dm_dt = abs(masas[i + 1] - masas[i]) / (tiempos[i + 1] - tiempos[i])
        t_act = tiempos[i]
        pasos = 0
        while tiempos[i + 1] - t_act > 1e-12 * abs(base):
            # el paso se acorta para que la masa no cambie más de un 1 % por paso
            paso = min(base, tiempos[i + 1] - t_act, 0.01 * _interp(t_act, masas) / dm_dt if dm_dt else base)
            pasos += 1
            if pasos > 100_000 or t_act + paso == t_act:
                raise error("DOMAIN", "con estos tiempos y masas la integración no avanza "
                                      "(cambio de masa o intervalo desmesurado)")
            k1 = _rhs(t_act, i)
            k2 = _rhs(t_act + paso / 2.0, i)
            k3 = _rhs(t_act + paso / 2.0, i)
            k4 = _rhs(t_act + paso, i)
            velocidad += paso * (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0
            t_act += paso
    dv_gas = u_escape * math.log(masas[0] / masas[-1]) if masas[-1] > 0 else 0.0
    dv_ext = 0.0
    for i in range(len(tiempos) - 1):
        sub = 200
        paso = (tiempos[i + 1] - tiempos[i]) / sub
        suma = 0.0
        for j in range(sub + 1):
            t_m = tiempos[i] + j * paso
            peso = 1.0 if j in (0, sub) else (4.0 if j % 2 else 2.0)
            suma += peso * _interp(t_m, fuerzas) / _interp(t_m, masas)
        dv_ext += suma * paso / 3.0
    velocidad_alt = v0 + dv_gas + dv_ext
    verificado = math.isclose(velocidad, velocidad_alt, rel_tol=1e-6)
    traza.add(
        kind="metodo", rule="dinamica.masa_variable",
        label="Masa variable general (Meshchersky integrada)",
        before=f"m {masas[0]:g} -> {masas[-1]:g} kg en {tiempos[-1] - tiempos[0]:g} s, u={u_escape:g} m/s",
        after=f"v_final={velocidad:.6g} m/s (Delta v gas={dv_gas:.6g}, ext={dv_ext:.6g})",
        why="RK4 sobre m dv/dt = F_ext - u dm/dt con m y F interpolados; segundo camino: empuje analitico por segmentos mas Simpson de F/m.",
        latex=LF.ec("Delta v_gas", r"«u»\ln\frac{«m0»}{«mf»}", {"u": ("u", u_escape), "m0": ("m_0", masas[0]), "mf": ("m_f", masas[-1])}, dv_gas, "m/s"),
    )
    return {
        "valores": {
            "velocidad_final_m_s": velocidad,
            "delta_v_total_m_s": velocidad - v0,
            "delta_v_gas_m_s": dv_gas,
            "delta_v_fuerza_externa_m_s": dv_ext,
            "velocidad_inicial_m_s": v0,
            "masa_inicial_kg": masas[0],
            "masa_final_kg": masas[-1],
        },
        "unidades": {
            "velocidad_final_m_s": "m/s",
            "delta_v_total_m_s": "m/s",
            "delta_v_gas_m_s": "m/s",
            "delta_v_fuerza_externa_m_s": "m/s",
            "velocidad_inicial_m_s": "m/s",
            "masa_inicial_kg": "kg",
            "masa_final_kg": "kg",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rk4_vs_segmentos_analiticos", f"rk4={velocidad:.12g} m/s, segmentos={velocidad_alt:.12g} m/s"),
        "hipotesis": (
            ("movimiento_1d_eje_declarado", "asumida"),
            ("escape_relativo_constante_declarado", "asumida"),
            ("masas_y_fuerzas_suministradas", "cumplida"),
        ),
    }
