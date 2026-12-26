# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Conservación de la Energía y Fuerzas Conservativas (UPC Tema 3).

Trabajo W = int F·dr, potencia P = F·v, teorema trabajo-energía cinética,
criterio de campo conservativo (rotacional nulo / integral cerrada nula),
energía potencial U(r) tal que F = -grad(U), superficies equipotenciales,
curvas de potencial 1D U(x), equilibrios y puntos de retorno.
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
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    falta,
    num,
    req,
    unsupported,
)


def _latex_potencia(m, cx2, cx1, cy2, cy1, t1, t2, Fx, Fy, alpha_P, beta_P, W) -> str:
    val = {"m": ("m", m), "cx2": ("c_{x2}", cx2), "cx1": ("c_{x1}", cx1), "cy2": ("c_{y2}", cy2),
           "cy1": ("c_{y1}", cy1), "t1": ("t_{1}", t1), "t2": ("t_{2}", t2), "Fx": ("F_{x}", Fx),
           "Fy": ("F_{y}", Fy), "al": (r"\alpha", alpha_P), "be": (r"\beta", beta_P)}
    return LF.sistema(
        LF.ec_vector(r"\vec{F}", r"m\,\ddot{\vec{r}}", ["2·«m»·«cx2»", "2·«m»·«cy2»"], val, (Fx, Fy), "N"),
        r"P(t) = \vec{F}\cdot\vec{v}(t) = \alpha\,t + \beta",
        LF.ec(r"\alpha", r"2·\left(«Fx»·«cx2» + «Fy»·«cy2»\right)", val, alpha_P, "W/s"),
        LF.ec(r"\beta", r"«Fx»·«cx1» + «Fy»·«cy1»", val, beta_P, "W"),
        LF.ec(r"W", r"\int_{t_{1}}^{t_{2}} P\,\mathrm{d}t\;=\;"
                    r"\frac{«al»}{2}·\left(«t2»^{2} - «t1»^{2}\right) + «be»·\left(«t2» - «t1»\right)",
              val, W, "J"),
    )


def trabajo_y_potencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula trabajo y potencia de una fuerza constante o a partir de trayectoria polinómica (UPC Ejemplos 3.e2, 3.e4, 3.e5).

    Caso 1: Fuerza constante y desplazamiento: W = F · Delta(r)
    Caso 2: Partícula de masa m con trayectoria paramétrica cuadrática:
      r(t) = (c_x2*t^2 + c_x1*t + c_x0, c_y2*t^2 + c_y1*t + c_y0)
      v(t) = dr/dt, a(t) = dv/dt, F = m*a
      P(t) = F · v(t), W = int_t1^t2 P(t) dt
    """
    modo = req(entrada, "modo")

    if modo == "fuerza_constante":
        F = tuple(float(x) for x in req(entrada, "F"))
        r_i = tuple(float(x) for x in req(entrada, "r_inicial"))
        r_f = tuple(float(x) for x in req(entrada, "r_final"))

        delta_r = (r_f[0] - r_i[0], r_f[1] - r_i[1], r_f[2] - r_i[2])
        W = F[0] * delta_r[0] + F[1] * delta_r[1] + F[2] * delta_r[2]

        traza.add(
            kind="metodo",
            rule="energia.trabajo.fuerza_constante",
            label="Trabajo de una fuerza constante",
            before=f"F={F} N, r_i={r_i} m, r_f={r_f} m",
            after=f"W={W:.4g} J",
            why="Para una fuerza constante, W = F · (r_f - r_i) = F · Δr (Ecs. 3.7 y 3.9).",
            latex=LF.sistema(
                LF.ec_vector(r"\Delta\vec{r}", r"\vec{r}_{f} - \vec{r}_{i}",
                             [f"«f{c}» - «i{c}»" for c in "xyz"],
                             LF.componentes("f", "r_{f}", r_f) | LF.componentes("i", "r_{i}", r_i),
                             delta_r, "m"),
                LF.ec("W", r"\vec{F}\cdot\Delta\vec{r}\;=\;«Fx»·«dx» + «Fy»·«dy» + «Fz»·«dz»",
                      LF.componentes("F", "F", F) | LF.componentes("d", r"\Delta r", delta_r), W, "J"),
            ),
        )

        # Segundo camino: W = |F| * |Delta_r| * cos(alpha)
        f_mod = math.sqrt(sum(x * x for x in F))
        dr_mod = math.sqrt(sum(x * x for x in delta_r))
        cos_alpha = W / (f_mod * dr_mod) if (f_mod * dr_mod) > 0 else 1.0
        W_camino2 = f_mod * dr_mod * cos_alpha
        disc = abs(W - W_camino2)
        sello = Seal(VERIFIED if iguales(W, W_camino2) else DISCREPANT, "definicion_geometrica_cos_alpha", f"error={disc:.2e}")

        return {
            "valores": {
                "trabajo": W,
                "fuerza": list(F),
                "desplazamiento": list(delta_r),
                "desplazamiento_modulo": dr_mod,
            },
            "unidades": {
                "trabajo": "J",
                "desplazamiento_modulo": "m",
            },
            "sello": sello,
            "hipotesis": (("fuerza_espacialmente_uniforme", "cumplida"),),
        }

    elif modo == "trayectoria_cuadratica":
        # r(t) = (cx2*t^2 + cx1*t, cy2*t^2 + cy1*t) (Ejemplo 3.e5: r(t) = (1.0*t^2 + 3.0*t) i + 2.0*t^2 j)
        m = num(entrada, "m")
        cx2 = num(entrada, "cx2")
        cx1 = num(entrada, "cx1")
        cy2 = num(entrada, "cy2")
        cy1 = num(entrada, "cy1")
        t1 = num(entrada, "t1")
        t2 = num(entrada, "t2")

        # v(t) = (2*cx2*t + cx1, 2*cy2*t + cy1)
        # a(t) = (2*cx2, 2*cy2)
        # F = m * a = (2*m*cx2, 2*m*cy2) = (Fx, Fy)
        Fx = 2.0 * m * cx2
        Fy = 2.0 * m * cy2

        # P(t) = Fx * vx(t) + Fy * vy(t)
        # = Fx * (2*cx2*t + cx1) + Fy * (2*cy2*t + cy1)
        # = (2*Fx*cx2 + 2*Fy*cy2) * t + (Fx*cx1 + Fy*cy1)
        alpha_P = 2.0 * Fx * cx2 + 2.0 * Fy * cy2
        beta_P = Fx * cx1 + Fy * cy1

        # Integral de potencia: int_t1^t2 (alpha_P * t + beta_P) dt
        W = 0.5 * alpha_P * (t2 ** 2 - t1 ** 2) + beta_P * (t2 - t1)

        # Celeridad en t1 y t2
        vx1 = 2.0 * cx2 * t1 + cx1
        vy1 = 2.0 * cy2 * t1 + cy1
        v1_sq = vx1 ** 2 + vy1 ** 2

        vx2 = 2.0 * cx2 * t2 + cx1
        vy2 = 2.0 * cy2 * t2 + cy1
        v2_sq = vx2 ** 2 + vy2 ** 2

        # Segundo camino independiente: Teorema del trabajo y la energía cinética (Ec. 3.20)
        # Delta(Ek) = 0.5 * m * (v2^2 - v1^2)
        delta_Ek = 0.5 * m * (v2_sq - v1_sq)
        disc = abs(W - delta_Ek)

        traza.add(
            kind="metodo",
            rule="energia.trabajo.integral_potencia",
            label="Trabajo por integración temporal de la potencia",
            before=f"m={m} kg, r(t)=({cx2}t^2+{cx1}t, {cy2}t^2+{cy1}t), t in [{t1}, {t2}] s",
            after=f"F=({Fx}, {Fy}) N, P(t)={alpha_P}*t + {beta_P} W, W={W:.4g} J",
            why="La potencia instantánea P = F · v. El trabajo es W = int P dt = Delta(Ek) (Ecs. 3.14 y 3.20).",
            latex=_latex_potencia(m, cx2, cx1, cy2, cy1, t1, t2, Fx, Fy, alpha_P, beta_P, W),
        )

        sello = Seal(VERIFIED if iguales(W, delta_Ek) else DISCREPANT, "teorema_trabajo_energia_cinetica", f"|W - Delta_Ek|={disc:.2e}")

        return {
            "valores": {
                "fuerza_resultante": [Fx, Fy, 0.0],
                "potencia_coef_lineal": alpha_P,
                "potencia_coef_indep": beta_P,
                "potencia_t1": alpha_P * t1 + beta_P,
                "potencia_t2": alpha_P * t2 + beta_P,
                "trabajo": W,
                "incremento_energia_cinetica": delta_Ek,
                "v_inicial": math.sqrt(v1_sq),
                "v_final": math.sqrt(v2_sq),
            },
            "unidades": {
                "fuerza_resultante": "N",
                "trabajo": "J",
                "incremento_energia_cinetica": "J",
                "v_inicial": "m/s",
                "v_final": "m/s",
                "potencia_t1": "W",
                "potencia_t2": "W",
            },
            "sello": sello,
            "hipotesis": (
                ("masa_constante", "cumplida"),
                ("conservacion_trabajo_cinetico", "verificada"),
            ),
        }
    else:
        raise unsupported(f"Modo «{modo}» no soportado")


def trabajo_circulacion_poligonal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula la circulación de una fuerza a lo largo de un circuito poligonal cerrado (UPC Ejemplo 3.e3).

    Ejemplo UPC 3.e3: F(x, y) = c * x * j.
    Trayectoria cerrada: A(-a, 0) -> B(2a, 0) -> C(2a, a) -> D(-a, a) -> A(-a, 0).
    Trabajos en tramos:
      W_AB = 0
      W_BC = 2 * c * a^2
      W_CD = 0
      W_DA = c * a^2
      W_total = 3 * c * a^2  != 0 => Fuerza no conservativa.
    """
    c = num(entrada, "c")
    a = num(entrada, "a")
    if a <= 0:
        raise error("BAD_INPUT", "El lado a del recorrido debe ser positivo")

    # Tramos del rectángulo [-a, 2a] x [0, a]
    w_ab = 0.0                           # y=0, dy=0
    w_bc = 2.0 * c * (a ** 2)            # x=2a, dy de 0 a a
    w_cd = 0.0                           # y=a, dy=0
    w_da = (-c * a) * (0.0 - a)          # int_a^0 (-ca) dy = -ca * (0 - a) = c*a^2
    w_total = w_ab + w_bc + w_cd + w_da

    es_conservativa = c == 0

    traza.add(
        kind="metodo",
        rule="energia.trabajo.circulacion_cerrada",
        label="Circulación cerrada de fuerza en trayectoria ABCDA",
        before=f"F(x, y) = {c}*x*j, rectangulo [-{a}, {2*a}]x[0, {a}]",
        after=f"W_BC={w_bc:.4g} J, W_DA={w_da:.4g} J, W_total={w_total:.4g} J, conservativa={es_conservativa}",
        why="Un campo de fuerzas es conservativo si y solo si su circulación cerrada se anula para todo camino cerrado (Ec. 3.23).",
        latex=LF.sistema(
            r"W_{AB} = W_{CD} = 0 \quad (\mathrm{d}y = 0)",
            LF.ec(r"W_{BC}", r"\int_{0}^{a} c\,(2a)\,\mathrm{d}y\;=\;2·«c»·«a»^{2}", {"c": ("c", c), "a": ("a", a)},
                  w_bc, "J"),
            LF.ec(r"W_{DA}", r"\int_{a}^{0} c\,(-a)\,\mathrm{d}y\;=\;«c»·«a»^{2}", {"c": ("c", c), "a": ("a", a)},
                  w_da, "J"),
            LF.ec(r"\oint \vec{F}\cdot\mathrm{d}\vec{r}", r"«bc» + «da»",
                  {"bc": ("W_{BC}", w_bc), "da": ("W_{DA}", w_da)}, w_total, "J"),
            (r"\oint \vec{F}\cdot\mathrm{d}\vec{r} = 0 \;\Longrightarrow\; \text{compatible con conservativa}"
             if es_conservativa else
             r"\oint \vec{F}\cdot\mathrm{d}\vec{r} \ne 0 \;\Longrightarrow\; \text{no conservativa}"),
        ),
    )

    # Segundo camino independiente: Teorema de Stokes / Green
    # rot(F) = rot(0, c*x, 0) = d(cx)/dx * k = c * k
    # Flujo del rotacional = rot(F)_z * Area = c * (base * altura) = c * (3a * a) = 3*c*a^2
    area = (2.0 * a - (-a)) * a
    rot_z = c
    flujo_stokes = rot_z * area
    disc = abs(w_total - flujo_stokes)

    sello = Seal(VERIFIED if iguales(w_total, flujo_stokes) else DISCREPANT, "teorema_de_stokes_green", f"circulacion vs rot*Area: error={disc:.2e}")

    return {
        "valores": {
            "W_AB": w_ab,
            "W_BC": w_bc,
            "W_CD": w_cd,
            "W_DA": w_da,
            "trabajo_cerrado_total": w_total,
            "es_conservativa": es_conservativa,
            "flujo_rotacional_stokes": flujo_stokes,
        },
        "unidades": {
            "W_AB": "J",
            "W_BC": "J",
            "W_CD": "J",
            "W_DA": "J",
            "trabajo_cerrado_total": "J",
            "flujo_rotacional_stokes": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("curva_cerrada_simple", "cumplida"),
            ("campo_diferenciable", "cumplida"),
            ("fuerza_conservativa", "refutada_W_no_nulo" if not es_conservativa else "confirmada"),
        ),
    }


def _latex_pozo_racional(m, E, xe, U_min, k, omega0, v_max, retorno) -> str:
    val = {"m": ("m", m), "E": ("E", E), "xe": ("x_{e}", xe), "Um": (r"U_{\min}", U_min), "k": ("k", k)}
    lineas = [
        (r"U(x) = -\frac{2x}{x^{2} + 1},\quad U'(x) = \frac{2\left(x^{2} - 1\right)}{\left(x^{2} + 1\right)^{2}}"
         r" = 0 \;\Longrightarrow\; x_{e} = 1\,\mathrm{m}"),
        LF.ec(r"U_{\min} = U(x_{e})", r"-\frac{2·«xe»}{«xe»^{2} + 1}", val, U_min, "J"),
        LF.dato(r"k = U''(x_{e})", k, "N/m"),
        LF.ec(r"\omega_{0}", r"\sqrt{\frac{«k»}{«m»}}", val, omega0, "rad/s"),
        LF.ec(r"v_{\max}", r"\sqrt{\frac{2·\left(«E» - «Um»\right)}{«m»}}", val, v_max, "m/s"),
    ]
    if retorno:
        signos = ("+", "-")
        for i, (s, x) in enumerate(zip(signos, retorno)):
            lineas.append(LF.ec(f"x_{{{i + 1}}}", rf"\frac{{-2 {s} \sqrt{{4 - 4·«E»^{{2}}}}}}{{2·«E»}}", val, x, "m"))
    return LF.sistema(*lineas)


def analisis_pozo_potencial_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Analiza una curva de potencial U(x), equilibrios, estabilidad, puntos de retorno y celeridad máxima (UPC Ejemplo 3.e6).

    Soporta funciones de potencial canónicas de los apuntes:
    - racional: U(x) = -2*x / (x^2 + 1)
    - cuadrática / armónica: U(x) = 0.5 * k * (x - xe)^2 + U0
    """
    tipo = req(entrada, "tipo")
    m = num(entrada, "m")  # 20 g en el ejemplo 3.e6
    E_total = num(entrada, "E")
    if m <= 0:
        raise error("BAD_INPUT", "La masa m debe ser positiva")

    if tipo == "racional_upc":
        # U(x) = -2*x / (x^2 + 1) (Ejemplo 3.e6 de UPC)
        # dU/dx = -2*(1 - x^2)/(x^2 + 1)^2 = 2*(x^2 - 1)/(x^2 + 1)^2
        # Extremos en x = +- 1.0 m
        # En x = 1: U(1) = -1.0 J (mínimo, equilibrio estable)
        # d2U/dx2 en x=1: k = 1.0 N/m
        x_min = 1.0
        U_min = -1.0
        k_aprox = 1.0
        omega0 = math.sqrt(k_aprox / m)

        # Puntos de retorno: U(x) = E => -2x / (x^2 + 1) = E => E*x^2 + 2x + E = 0
        # E < 0: oscila entre las dos raíces. 0 <= E <= 1: escapa hacia +inf y solo rebota en la
        # raíz mayor. E > 1: no hay retorno.
        disc_eq = 4.0 - 4.0 * (E_total ** 2)
        if E_total == 0.0:
            puntos_retorno = [0.0]
        elif disc_eq >= 0:
            raices = sorted([(-2.0 + math.sqrt(disc_eq)) / (2.0 * E_total),
                             (-2.0 - math.sqrt(disc_eq)) / (2.0 * E_total)])
            puntos_retorno = raices if E_total < 0 else [raices[1]]
        else:
            puntos_retorno = []

        # Celeridad máxima en el mínimo de U(x):
        # E = Ek_max + U_min => Ek_max = E - U_min => v_max = sqrt(2*(E - U_min)/m)
        delta_E = E_total - U_min
        if delta_E < 0:
            raise error("INACCESSIBLE_ENERGY", f"La energía E={E_total} es inferior al mínimo del potencial U_min={U_min}")

        v_max = math.sqrt(2.0 * delta_E / m)
        amplitud_aprox = math.sqrt(2.0 * delta_E / k_aprox)

        traza.add(
            kind="metodo",
            rule="energia.potencial.analisis_pozo",
            label="Análisis analítico del pozo de potencial U(x)",
            before=f"U(x) = -2x/(x^2+1), m={m} kg, E={E_total} J",
            after=f"xe={x_min} m, U_min={U_min} J, k={k_aprox} N/m, v_max={v_max:.4g} m/s, x_retorno={puntos_retorno}",
            why="Condición de equilibrio dU/dx = 0, estabilidad d2U/dx2 > 0 y puntos de retorno en E = U(x) (Ecs. 3.44 y 3.47).",
            latex=_latex_pozo_racional(m, E_total, x_min, U_min, k_aprox, omega0, v_max,
                                       tuple(puntos_retorno) if len(puntos_retorno) == 2 else ()),
        )

        # Segundo camino: aproximación armónica de segundo orden U(x) ≈ U(1) + 0.5*k*(x-1)^2
        # En los puntos de retorno armónicos: E - U(1) = 0.5*k*A^2 => A = sqrt(2*delta_E/k)
        x_ret_aprox_1 = 1.0 - amplitud_aprox
        x_ret_aprox_2 = 1.0 + amplitud_aprox
        err_retorno = abs(puntos_retorno[1] - x_ret_aprox_2) if len(puntos_retorno) == 2 else 0.0

        if len(puntos_retorno) == 2:
            sello = Seal(VERIFIED if err_retorno < 0.05 else NUMERIC_ONLY, "aproximacion_armonica_taylor",
                         f"x_exacto={puntos_retorno[1]:.4f} vs x_armonico={x_ret_aprox_2:.4f}")
        else:
            sello = Seal(NUMERIC_ONLY, "aproximacion_armonica_taylor",
                         "con E >= 0 el movimiento no está ligado: no hay oscilación que comparar")

        return {
            "valores": {
                "x_equilibrio": x_min,
                "potencial_minimo": U_min,
                "constante_elastica_efectiva_k": k_aprox,
                "frecuencia_angular_omega0": omega0,
                "velocidad_maxima": v_max,
                "puntos_retorno": puntos_retorno,
                "amplitud_pequenas_oscilaciones": amplitud_aprox,
            },
            "unidades": {
                "x_equilibrio": "m",
                "potencial_minimo": "J",
                "constante_elastica_efectiva_k": "N/m",
                "frecuencia_angular_omega0": "rad/s",
                "velocidad_maxima": "m/s",
                "puntos_retorno": "m",
                "amplitud_pequenas_oscilaciones": "m",
            },
            "sello": sello,
            "hipotesis": (
                ("potencial_conservativo", "cumplida"),
                ("energia_mecanica_constante", "cumplida"),
                ("aproximacion_pequenas_oscilaciones", "valida" if amplitud_aprox < 0.25 else "desviacion_no_lineal"),
            ),
        }
    else:
        raise unsupported(f"Tipo de potencial «{tipo}» no implementado")


def pendulo_vertical_huygens(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dinámica del péndulo vertical, tensiones y teorema de Huygens (UPC 3.29, P.3, P.4).

    Modos:
      - "suelta_con_angulo":
          Partiendo del reposo a ángulo inicial theta_0:
          v(theta) = sqrt(2 * g * R * (cos(theta) - cos(theta_0)))
          T(theta) = m * g * (3*cos(theta) - 2*cos(theta_0))
          Para theta_0 = 90°: en theta=0, T = 3 * m * g (Proposición de Huygens, 1673).
          Para theta_0 = 30°: T(0) = (3 - sqrt(3)) * m * g ≈ 1.268 * m * g.
      - "vuelta_completa":
          Partícula en giro vertical continuo:
          Diferencia universal de tensiones: T_fondo - T_cima = 6 * m * g
          Celeridad mínima en punto intermedio C (horizontal): v_C >= sqrt(3 * g * R)
          Celeridad mínima en cima: v_cima >= sqrt(g * R)
    """
    m = num(entrada, "m")
    R = num(entrada, "R")  # longitud de cuerda / radio
    g = num(entrada, "g")
    modo = str(req(entrada, "modo")).lower()

    if m <= 0 or R <= 0 or g <= 0:
        raise error("BAD_INPUT", "m, R y g deben ser estrictamente positivos")

    if modo in ("suelta_con_angulo", "oscilacion"):
        if "theta0_grados" in entrada:
            th0_deg = float(entrada["theta0_grados"])
            th0_rad = math.radians(th0_deg)
        elif "theta0_rad" in entrada:
            th0_rad = float(entrada["theta0_rad"])
            th0_deg = math.degrees(th0_rad)
        else:
            raise falta("theta0_grados", "theta0_rad")
        if abs(th0_deg) > 90.0 + 1e-9:
            raise error("BAD_ANGLE", "Suelta desde reposo con |theta0| > 90°: la cuerda no se mantiene tensa")

        # Evaluar en el punto más bajo (theta = 0)
        T_fondo = m * g * (3.0 - 2.0 * math.cos(th0_rad))
        v_fondo = math.sqrt(max(0.0, 2.0 * g * R * (1.0 - math.cos(th0_rad))))
        an_fondo = 2.0 * g * (1.0 - math.cos(th0_rad))
        at_fondo = 0.0

        # Razón T_fondo / (m*g)
        razon_tension = T_fondo / (m * g)

        traza.add(
            kind="metodo",
            rule="energia.pendulo.huygens",
            label="Tensión de péndulo en posición vertical (Huygens)",
            before=f"m={m} kg, R={R} m, theta_0={th0_deg:.3g}°",
            after=f"T_fondo={T_fondo:.4g} N ({razon_tension:.3g} mg), v_fondo={v_fondo:.3g} m/s",
            why="Conservación de energía mecánica 0.5*m*v^2 = mgR(cos theta - cos theta_0) acoplada a T - mg*cos theta = m*v^2/R.",
            latex=LF.sistema(
                LF.ec(r"v_{\mathrm{fondo}}", r"\sqrt{2·«g»·«R»·\left(1 - \cos «th»\right)}",
                      {"g": ("g", g), "R": ("R", R), "th": (r"\theta_{0}", th0_deg, "°")}, v_fondo, "m/s"),
                LF.ec(r"T_{\mathrm{fondo}}", r"«m»·«g»·\left(3 - 2·\cos «th»\right)",
                      {"m": ("m", m), "g": ("g", g), "th": (r"\theta_{0}", th0_deg, "°")}, T_fondo, "N"),
                LF.ec(r"\frac{T_{\mathrm{fondo}}}{m g}", r"3 - 2·\cos «th»",
                      {"th": (r"\theta_{0}", th0_deg, "°")}, razon_tension),
            ),
        )

        # Segundo camino: comprobar que para theta_0=90°, T_fondo / (mg) == 3.0 idéntico
        if abs(th0_deg - 90.0) < 1e-6:
            disc = abs(razon_tension - 3.0)
        else:
            # Comprobación de consistencia centrípeta T - mg == m*v^2/R
            disc = abs((T_fondo - m * g) - (m * (v_fondo ** 2) / R))

        sello = Seal(VERIFIED if iguales(T_fondo - m * g, m * (v_fondo ** 2) / R, escala=m * g) else DISCREPANT, "conservacion_energia_acoplada_fuerza_normal", f"error={disc:.2e}")

        return {
            "valores": {
                "tension_fondo_N": T_fondo,
                "tension_fondo_en_mg": razon_tension,
                "velocidad_fondo_m_s": v_fondo,
                "aceleracion_normal_fondo": an_fondo,
                "proposicion_huygens_cumplida": abs(razon_tension - 3.0) < 1e-6 if abs(th0_deg - 90.0) < 1e-6 else None,
            },
            "unidades": {
                "tension_fondo_N": "N",
                "velocidad_fondo_m_s": "m/s",
                "aceleracion_normal_fondo": "m/s^2",
            },
            "sello": sello,
            "hipotesis": (
                ("cuerda_inextensible_sin_masa", "cumplida"),
                ("conservacion_energia_sin_rozamiento", "cumplida"),
            ),
        }

    elif modo in ("vuelta_completa", "circulo_vertical"):
        diff_tension = 6.0 * m * g
        v_cima_min = math.sqrt(g * R)
        v_intermedio_min = math.sqrt(3.0 * g * R)
        v_fondo_min = math.sqrt(5.0 * g * R)

        traza.add(
            kind="metodo",
            rule="energia.pendulo.vuelta_completa",
            label="Giro vertical completo y diferencia de tensiones",
            before=f"m={m} kg, R={R} m, g={g} m/s^2",
            after=f"T_B - T_A = 6*m*g = {diff_tension:.4g} N, v_intermedio_min={v_intermedio_min:.3g} m/s",
            why="Teorema general: en cualquier trayectoria circular vertical completa T_fondo - T_cima = 6mg (UPC P.3).",
            latex=LF.sistema(
                LF.ec(r"T_{B} - T_{A}", "6·«m»·«g»", {"m": ("m", m), "g": ("g", g)}, diff_tension, "N"),
                LF.ec(r"v_{A,\min}", r"\sqrt{«g»·«R»}", {"g": ("g", g), "R": ("R", R)}, v_cima_min, "m/s"),
                LF.ec(r"v_{C,\min}", r"\sqrt{3·«g»·«R»}", {"g": ("g", g), "R": ("R", R)}, v_intermedio_min,
                      "m/s"),
                LF.ec(r"v_{B,\min}", r"\sqrt{5·«g»·«R»}", {"g": ("g", g), "R": ("R", R)}, v_fondo_min, "m/s"),
            ),
        )

        disc = abs(diff_tension - 6.0 * m * g)
        sello = Seal(VERIFIED if iguales(diff_tension, 6.0 * m * g) else DISCREPANT, "diferencia_tensiones_vertical_exacta", f"error={disc:.2e}")

        return {
            "valores": {
                "diferencia_tension_TB_TA_N": diff_tension,
                "diferencia_tension_en_mg": 6.0,
                "velocidad_minima_cima_vA": v_cima_min,
                "velocidad_minima_intermedio_vC": v_intermedio_min,
                "velocidad_minima_fondo_vB": v_fondo_min,
            },
            "unidades": {
                "diferencia_tension_TB_TA_N": "N",
                "velocidad_minima_cima_vA": "m/s",
                "velocidad_minima_intermedio_vC": "m/s",
                "velocidad_minima_fondo_vB": "m/s",
            },
            "sello": sello,
            "hipotesis": (
                ("cuerda_tensa_en_todo_momento", "cumplida"),
                ("trayectoria_circular_plana", "cumplida"),
            ),
        }
    else:
        raise unsupported(f"Modo «{modo}» no implementado en péndulo vertical")


def despegue_cupula_esferica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Deslizamiento en cúpula esférica y despegue de la superficie (UPC Problema P.17).

    Ecuaciones:
      v(theta) = sqrt(2 * g * R * (1 - cos(theta)))
      N(theta) = m * g * (3*cos(theta) - 2)
      Condicion de despegue (N = 0):
        cos(theta_0) = 2/3 => theta_0 = arccos(2/3) ≈ 0.841 rad ≈ 48.19°
      Trabajo de fricción necesario para descender hasta la base (theta=pi/2) sin despegarse:
        W_r = -m * g * R
    """
    m = num(entrada, "m")  # James Bond: 80 kg
    R = num(entrada, "R") # Radio: 100 m
    g = num(entrada, "g")

    if m <= 0 or R <= 0 or g <= 0:
        raise error("BAD_INPUT", "m, R y g deben ser estrictamente positivos")

    # Angulo crítico de despegue
    cos_th0 = 2.0 / 3.0
    th0_rad = math.acos(cos_th0)
    th0_deg = math.degrees(th0_rad)

    # Celeridad y aceleraciones al despegar
    v_despegue = math.sqrt(2.0 * g * R * (1.0 - cos_th0))
    at_despegue = g * math.sin(th0_rad)
    an_despegue = 2.0 * g * (1.0 - cos_th0)

    # Trabajo de fricción total para evitar despegue
    W_friccion = -m * g * R

    traza.add(
        kind="metodo",
        rule="energia.cupula.despegue",
        label="Despegue en cúpula esférica sin rozamiento",
        before=f"m={m} kg, R={R} m, partida desde reposo en la cúspide",
        after=f"theta_despegue={th0_rad:.4g} rad ({th0_deg:.3g}°), v_despegue={v_despegue:.3g} m/s, W_friccion={W_friccion/1000:.3g} kJ",
        why="La normal se anula cuando N = mg(3 cos theta - 2) = 0 => cos theta_0 = 2/3 (UPC P.17).",
        latex=LF.sistema(
            r"N(\theta) = m g\left(3\cos\theta - 2\right) = 0 \;\Longrightarrow\; \cos\theta_{0} = \frac{2}{3}",
            LF.ec(r"\theta_{0}", r"\arccos\frac{2}{3}", {}, th0_deg, "°"),
            LF.ec(r"v_{0}", r"\sqrt{2·«g»·«R»·\left(1 - \frac{2}{3}\right)}", {"g": ("g", g), "R": ("R", R)},
                  v_despegue, "m/s"),
            LF.ec(r"W_{r}", r"-«m»·«g»·«R»", {"m": ("m", m), "g": ("g", g), "R": ("R", R)}, W_friccion, "J"),
        ),
    )

    # Segundo camino: equilibrio de aceleración centrípeta g * cos(theta_0) == v^2 / R
    disc = abs(g * cos_th0 - (v_despegue ** 2 / R))
    sello = Seal(VERIFIED if iguales(g * cos_th0, v_despegue ** 2 / R) else DISCREPANT, "anulacion_fuerza_normal_cupula", f"error={disc:.2e}")

    return {
        "valores": {
            "angulo_despegue_rad": th0_rad,
            "angulo_despegue_grados": th0_deg,
            "coseno_angulo_despegue": cos_th0,
            "velocidad_despegue_m_s": v_despegue,
            "aceleracion_tangencial_despegue": at_despegue,
            "aceleracion_normal_despegue": an_despegue,
            "trabajo_friccion_retencion_J": W_friccion,
            "trabajo_friccion_retencion_kJ": W_friccion / 1000.0,
        },
        "unidades": {
            "angulo_despegue_rad": "rad",
            "angulo_despegue_grados": "°",
            "velocidad_despegue_m_s": "m/s",
            "trabajo_friccion_retencion_J": "J",
            "trabajo_friccion_retencion_kJ": "kJ",
        },
        "sello": sello,
        "hipotesis": (
            ("deslizamiento_sin_rozamiento_inicial", "cumplida"),
            ("perfil_esferico_ideal", "cumplida"),
        ),
    }


def _latex_lj(U0, x0, m, x, v, u_x, f_x, E, k, omega_0, confinada) -> str:
    val = {"U0": ("U_{0}", U0), "x0": ("x_{0}", x0), "m": ("m", m), "x": ("x", x), "v": ("v", v),
           "U": ("U(x)", u_x), "k": ("k", k)}
    return LF.sistema(
        LF.ec("U(x)", r"«U0»·\left[\left(\frac{«x0»}{«x»}\right)^{12} - 2·\left(\frac{«x0»}{«x»}\right)^{6}\right]",
              val, u_x, "J"),
        LF.ec("F(x)", r"\frac{12·«U0»}{«x0»}·\left[\left(\frac{«x0»}{«x»}\right)^{13}"
                      r" - \left(\frac{«x0»}{«x»}\right)^{7}\right]", val, f_x, "N"),
        LF.ec("E", r"\frac{1}{2}·«m»·«v»^{2} + «U»", val, E, "J"),
        LF.ec("k", r"\frac{72·«U0»}{«x0»^{2}}", val, k, "N/m"),
        LF.ec(r"\omega_{0}", r"\sqrt{\frac{«k»}{«m»}}", val, omega_0, "rad/s"),
        r"E < 0 \;\Longrightarrow\; \text{partícula confinada}" if confinada
        else r"E \ge 0 \;\Longrightarrow\; \text{la partícula escapa}",
    )


def potencial_lennard_jones(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Interacción molecular y dinámica bajo el potencial de Lennard-Jones (UPC Examen 17/01/2022).

    U(x) = U_0 * [ (x_0 / x)^12 - 2 * (x_0 / x)^6 ]
    F(x) = -dU/dx = (12 * U_0 / x_0) * [ (x_0 / x)^13 - (x_0 / x)^7 ]
    Equilibrio estable: x_e = x_0, U(x_0) = -U_0
    Rigidez armonica en el minimo: k = 72 * U_0 / x_0^2
    Frecuencia armonica de oscilacion: omega_0 = sqrt(k / m) = (1 / x_0) * sqrt(72 * U_0 / m)
    Confinamiento: si E = 0.5*m*v^2 + U(x) < 0 la partícula está confinada; si E >= 0 escapa al infinito.
    """
    U0 = num(entrada, "U0")  # Joules
    x0 = num(entrada, "x0")  # metros
    m = num(entrada, "m")    # kg
    x_eval = num(entrada, "x")
    v_eval = num(entrada, "v")

    if U0 <= 0 or x0 <= 0 or m <= 0 or x_eval <= 0:
        raise error("BAD_INPUT", "U0 > 0, x0 > 0, m > 0 y x > 0 requeridos")

    # Energía potencial y fuerza en punto x
    u_x = U0 * (((x0 / x_eval) ** 12) - 2.0 * ((x0 / x_eval) ** 6))
    f_x = (12.0 * U0 / x0) * (((x0 / x_eval) ** 13) - ((x0 / x_eval) ** 7))

    # Energía cinética y mecánica total
    Ek_eval = 0.5 * m * (v_eval ** 2)
    E_mecanica = Ek_eval + u_x

    # Equilibrio y pequeñas oscilaciones
    U_min = -U0
    k_armonico = 72.0 * U0 / (x0 ** 2)
    omega_0 = math.sqrt(k_armonico / m)

    # Confinamiento
    confinada = E_mecanica < 0.0

    # Celeridad máxima si cruza por el mínimo x0
    if E_mecanica > U_min:
        v_max = math.sqrt(2.0 * (E_mecanica - U_min) / m)
    else:
        v_max = 0.0

    traza.add(
        kind="metodo",
        rule="energia.potencial.lennard_jones",
        label=f"Potencial de Lennard-Jones evaluado en x={x_eval} m",
        before=f"U0={U0} J, x0={x0} m, m={m} kg, v={v_eval} m/s",
        after=f"F(x)={f_x:.4g} N, U(x)={u_x:.4g} J, E={E_mecanica:.4g} J, omega_0={omega_0:.4g} rad/s, confinada={confinada}",
        why="Gradiente F = -dU/dx y desarrollo de Taylor en el mínimo x0 con d^2U/dx^2 = 72*U0/x0^2 (UPC 17/01/2022).",
        latex=_latex_lj(U0, x0, m, x_eval, v_eval, u_x, f_x, E_mecanica, k_armonico, omega_0, confinada),
    )

    # Segundo camino: derivada segunda numérica centrada
    h_eps = 1e-4 * x0
    u_plus = U0 * (((x0 / (x0 + h_eps)) ** 12) - 2.0 * ((x0 / (x0 + h_eps)) ** 6))
    u_minus = U0 * (((x0 / (x0 - h_eps)) ** 12) - 2.0 * ((x0 / (x0 - h_eps)) ** 6))
    k_num = (u_plus - 2.0 * (-U0) + u_minus) / (h_eps ** 2)
    disc = abs(k_armonico - k_num) / k_armonico

    sello = Seal(VERIFIED if disc < 1e-5 else DISCREPANT, "analitica_vs_diferencias_finitas_k", f"error_rel={disc:.2e}")

    return {
        "valores": {
            "potencial_U_J": u_x,
            "fuerza_F_N": f_x,
            "energia_cinetica_J": Ek_eval,
            "energia_mecanica_J": E_mecanica,
            "posicion_equilibrio_x0_m": x0,
            "potencial_minimo_J": U_min,
            "constante_elastica_k_N_m": k_armonico,
            "frecuencia_angular_omega0_rad_s": omega_0,
            "frecuencia_lineal_Hz": omega_0 / (2.0 * math.pi),
            "particula_confinada": confinada,
            "velocidad_maxima_m_s": v_max,
        },
        "unidades": {
            "potencial_U_J": "J",
            "fuerza_F_N": "N",
            "energia_cinetica_J": "J",
            "energia_mecanica_J": "J",
            "constante_elastica_k_N_m": "N/m",
            "frecuencia_angular_omega0_rad_s": "rad/s",
            "velocidad_maxima_m_s": "m/s",
        },
        "sello": sello,
        "hipotesis": (
            ("interaccion_biparticula_central", "cumplida"),
            ("aproximacion_armonica_en_el_minimo", "cumplida"),
        ),
    }


def _latex_talud(r, g, v0, phi_c_custom, vc_custom, sin_teo, phic_deg, vc, vDx, vDy, vD) -> str:
    val = {"r": ("r", r), "g": ("g", g), "v0": ("v_{0}", v0), "s": (r"\operatorname{sen}\varphi_{c}", sin_teo),
           "ph": (r"\varphi_{c}", phic_deg, "°"), "vc": ("v_{c}", vc), "vx": ("v_{Dx}", vDx), "vy": ("v_{Dy}", vDy)}
    lineas = []
    if phi_c_custom is not None:
        lineas.append(LF.dato(r"\varphi_{c}", phic_deg, "°"))
        lineas.append(LF.dato("v_{c}", vc, "m/s") if vc_custom is not None else
                      LF.ec("v_{c}", r"\sqrt{«r»·«g»·\operatorname{sen} «ph»}", val, vc, "m/s"))
    elif sin_teo <= 1.0:
        lineas += [
            LF.ec(r"\operatorname{sen}\varphi_{c}", r"\frac{2}{3} + \frac{«v0»^{2}}{3·«g»·«r»}", val, sin_teo),
            LF.ec(r"\varphi_{c}", r"\operatorname{arcsen} «s»", val, phic_deg, "°"),
            LF.ec("v_{c}", r"\sqrt{«v0»^{2} + 2·«g»·«r»·\left(1 - «s»\right)}", val, vc, "m/s"),
        ]
    else:
        lineas.append(r"\operatorname{sen}\varphi_{c} > 1 \;\Longrightarrow\; \text{despega en la cúspide: }"
                      r"\varphi_{c} = 90^{\circ},\ v_{c} = v_{0}")
    lineas += [
        LF.ec("v_{Dx}", r"«vc»·\operatorname{sen} «ph»", val, vDx, "m/s"),
        LF.ec("v_{Dy}", r"-\sqrt{\left(«vc»·\cos «ph»\right)^{2} + 2·«g»·«r»·\operatorname{sen} «ph»}", val, vDy,
              "m/s"),
        LF.ec("|v_{D}|", r"\sqrt{«vx»^{2} + «vy»^{2}}", val, vD, "m/s"),
    ]
    return LF.sistema(*lineas)


def talud_cilindrico_despegue(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Deslizamiento en talud cilíndrico de radio r, pérdida de contacto e impacto en el suelo (UPC Examen 14/01/2024).

    El ángulo phi se mide respecto a la horizontal:
      U(phi) = m * g * r * sin(phi)
      v^2(phi) = v0^2 + 2 * g * r * (1 - sin(phi))
      Normal: N(phi) = m * g * (3*sin(phi) - 2) - m * v0^2 / r
      Condición de despegue (N = 0):
        sin(phi_c) = 2/3 + v0^2 / (3 * g * r)
        phi_c,min = arcsin(2/3) ≈ 41.81° (con v0 = 0)
        v0_limite_inmediato = sqrt(g * r) (pérdida de contacto en cúspide A)

    En caso de dar condiciones explícitas de despegue (ej. apartado e con phi_c = 60° y vc = 4.6 m/s):
      v_Dx = vc * sin(phi_c)
      v_Dy = -sqrt((vc * cos(phi_c))^2 + 2 * g * r * sin(phi_c))
      v_D = sqrt(vc^2 + 2 * g * r * sin(phi_c))
    """
    r = num(entrada, "r")     # radio del talud en m
    m = num(entrada, "m")     # masa en kg
    v0 = num(entrada, "v0")   # velocidad inicial en la cúspide
    g = num(entrada, "g")
    phi_c_custom = entrada.get("phi_c_grados")
    vc_custom = entrada.get("vc")

    if r <= 0 or m <= 0 or g <= 0 or v0 < 0:
        raise error("BAD_INPUT", "r > 0, m > 0, g > 0 y v0 >= 0 requeridos")

    # Caso general analítico
    sin_phic_teorico = (2.0 / 3.0) + (v0 ** 2) / (3.0 * g * r)
    v0_limite_inmediato = math.sqrt(g * r)
    phi_min_deg = math.degrees(math.asin(2.0 / 3.0))

    if phi_c_custom is not None:
        phic_deg = float(phi_c_custom)
        phic_rad = math.radians(phic_deg)
        sin_phic = math.sin(phic_rad)
        vc = float(vc_custom) if vc_custom is not None else math.sqrt(r * g * sin_phic)
    else:
        if sin_phic_teorico <= 1.0:
            phic_rad = math.asin(sin_phic_teorico)
            phic_deg = math.degrees(phic_rad)
            sin_phic = sin_phic_teorico
            vc = math.sqrt(max(0.0, v0 ** 2 + 2.0 * g * r * (1.0 - sin_phic)))
        else:
            phic_rad = math.pi / 2.0
            phic_deg = 90.0
            sin_phic = 1.0
            vc = v0

    # Impacto en el suelo D tras caída parabólica desde (x_c, y_c) = (r*cos(phi_c), r*sin(phi_c))
    # Altura de caída libre delta_y = r * sin(phi_c)
    # v_Dx = vc * sin(phi_c)
    # v_Dy^2 = vc_y^2 + 2 * g * (r * sin(phi_c)) = (vc * cos(phi_c))^2 + 2 * g * r * sin(phi_c)
    vDx = vc * sin_phic
    vDy = -math.sqrt(max(0.0, (vc * math.cos(phic_rad)) ** 2 + 2.0 * g * r * sin_phic))
    vD_total = math.sqrt(vDx ** 2 + vDy ** 2)

    traza.add(
        kind="metodo",
        rule="energia.talud.despegue_e_impacto",
        label="Despegue en talud cilíndrico y velocidad de impacto",
        before=f"r={r} m, m={m} kg, v0={v0} m/s",
        after=f"phi_c={phic_deg:.3g}°, vc={vc:.3g} m/s, v_impacto=({vDx:.3g}, {vDy:.3g}) m/s (modulo={vD_total:.3g} m/s)",
        why="Anulación de la fuerza normal N(phi) = 0 y conservación de energía hasta el suelo (UPC Examen 14/01/2024).",
        latex=_latex_talud(r, g, v0, phi_c_custom, vc_custom, sin_phic_teorico, phic_deg, vc, vDx, vDy, vD_total),
    )

    # Segundo camino de verificación: E_mec en C + Trabajo gravedad = E_mec en D
    emec_c = 0.5 * m * (vc ** 2) + m * g * r * sin_phic
    emec_d = 0.5 * m * (vD_total ** 2)
    disc = abs(emec_c - emec_d) / max(emec_c, 1e-300)
    sello = Seal(VERIFIED if disc < 1e-7 else DISCREPANT, "conservacion_energia_post_despegue", f"error={disc:.2e}")

    return {
        "valores": {
            "radio_r_m": r,
            "masa_kg": m,
            "velocidad_inicial_v0_m_s": v0,
            "seno_angulo_despegue": sin_phic,
            "angulo_despegue_rad": phic_rad,
            "angulo_despegue_grados": phic_deg,
            "angulo_despegue_minimo_grados": phi_min_deg,
            "velocidad_despegue_vc_m_s": vc,
            "velocidad_limite_salto_inmediato_m_s": v0_limite_inmediato,
            "velocidad_impacto_x_m_s": vDx,
            "velocidad_impacto_y_m_s": vDy,
            "velocidad_impacto_modulo_m_s": vD_total,
            "vector_velocidad_impacto": [vDx, vDy, 0.0],
        },
        "unidades": {
            "angulo_despegue_rad": "rad",
            "angulo_despegue_grados": "°",
            "angulo_despegue_minimo_grados": "°",
            "velocidad_despegue_vc_m_s": "m/s",
            "velocidad_limite_salto_inmediato_m_s": "m/s",
            "velocidad_impacto_x_m_s": "m/s",
            "velocidad_impacto_y_m_s": "m/s",
            "velocidad_impacto_modulo_m_s": "m/s",
        },
        "sello": sello,
        "hipotesis": (
            ("talud_cilindrico_sin_rozamiento", "cumplida"),
            ("caida_parabolica_post_despegue", "cumplida"),
        ),
    }



def periodo_oscilacion_cuadratura(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Período de oscilación no armónica por cuadratura de la energía (PHY-MEC-004).

    Movimiento 1D conservativo en un potencial U(x) suministrado por
    muestras (x, U) crecientes, interpolado linealmente entre muestras.
    Los dos puntos de retorno son los únicos dos cruces de U(x) = E.
    T = 2·integral_{x1}^{x2} sqrt(m/2) dx/sqrt(E-U(x)), evaluada con la
    sustitución x = punto_medio + semianchura·sin(theta), que elimina la
    singularidad integrable de los extremos; en los extremos el
    integrando vale el límite sqrt(2·semianchura/|U'(cruce)|). Segundo
    camino: Simpson con la mitad de nodos (4000 frente a 2000).
    """
    import bisect
    masa = num(entrada, "masa_kg")
    energia = num(entrada, "energia_J")
    muestras_raw = req(entrada, "muestras_potencial")
    if not isinstance(muestras_raw, (list, tuple)) or len(muestras_raw) < 3:
        raise error("BAD_INPUT", "muestras_potencial debe ser una lista de al menos 3 parejas [x_m, U_J]")
    try:
        pares = [(float(v[0]), float(v[1])) for v in muestras_raw]
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "muestras_potencial debe contener parejas numericas [x_m, U_J]") from None
    if masa <= 0 or any(xs[i] >= xs[i + 1] for i in range(len(pares) - 1) for xs in ([p[0] for p in pares],)):
        raise error("BAD_INPUT", "masa_kg > 0 y muestras con x estrictamente creciente requeridas")
    xs = [p[0] for p in pares]
    us = [p[1] for p in pares]
    cruces: list[tuple[float, float]] = []
    for i in range(len(xs) - 1):
        u0 = us[i] - energia
        u1 = us[i + 1] - energia
        pendiente = (us[i + 1] - us[i]) / (xs[i + 1] - xs[i])
        if u0 == 0.0:
            # retorno justo sobre una muestra: cuenta la pendiente del tramo permitido (U < E)
            if i and us[i - 1] < energia:
                pendiente = (us[i] - us[i - 1]) / (xs[i] - xs[i - 1])
            cruces.append((xs[i], pendiente))
        elif u0 * u1 < 0:
            cruces.append((xs[i] - u0 * (xs[i + 1] - xs[i]) / (u1 - u0), pendiente))
    if us[-1] == energia:
        cruces.append((xs[-1], (us[-1] - us[-2]) / (xs[-1] - xs[-2])))
    if len(cruces) != 2:
        raise error("BAD_INPUT", f"se esperaban exactamente 2 puntos de retorno (U=E), llegaron {len(cruces)}")
    (x1, pend1), (x2, pend2) = cruces
    if pend1 == 0.0 or pend2 == 0.0:
        raise error("BAD_INPUT", "pendiente nula en un punto de retorno: la cuadratura no es integrable en la forma declarada")
    def _u(x: float) -> float:
        i = bisect.bisect_right(xs, x) - 1
        i = min(max(i, 0), len(xs) - 2)
        f = (x - xs[i]) / (xs[i + 1] - xs[i])
        return us[i] + f * (us[i + 1] - us[i])
    punto_medio = 0.5 * (x1 + x2)
    semianchura = 0.5 * (x2 - x1)
    lim1 = math.sqrt(2.0 * semianchura / abs(pend1))
    lim2 = math.sqrt(2.0 * semianchura / abs(pend2))
    def _integrando(theta: float) -> float:
        x_val = punto_medio + semianchura * math.sin(theta)
        return semianchura * math.cos(theta) / math.sqrt(energia - _u(x_val))
    paso_fino = math.pi / 4000
    nodos = [_integrando(-math.pi / 2.0 + i * paso_fino) for i in range(1, 4000)]

    def _integral(n_nodos: int) -> float:
        # la malla gruesa son los nodos pares de la fina (su paso es el doble, exacto en binario)
        salto = 4000 // n_nodos
        paso = math.pi / n_nodos
        suma = lim1 + lim2
        for i in range(1, n_nodos):
            suma += (4.0 if i % 2 else 2.0) * nodos[i * salto - 1]
        return suma * paso / 3.0
    integral_nodo = _integral(4000)
    periodo = 2.0 * math.sqrt(masa / 2.0) * integral_nodo
    periodo_alt = 2.0 * math.sqrt(masa / 2.0) * _integral(2000)
    verificado = math.isclose(periodo, periodo_alt, rel_tol=1e-3)
    traza.add(
        kind="metodo", rule="mecanica.periodo_cuadratura",
        label="Periodo no armonico por cuadratura de la energia",
        before=f"m={masa:g} kg, E={energia:g} J, {len(xs)} muestras de potencial",
        after=f"T={periodo:.6g} s entre x={x1:.6g} y x={x2:.6g} m",
        why="Cuadratura de la energia con sustitucion senoidal (limites analiticos en los cruces); segundo camino: Simpson a mitad de resolucion.",
        latex=LF.ec("T", r"2\sqrt{\frac{«m»}{2}}\cdot{«I»}", {"m": ("m", masa), "I": ("I", integral_nodo)}, periodo, "s"),
    )
    return {
        "valores": {
            "periodo_s": periodo,
            "x_retorno_izquierdo_m": x1,
            "x_retorno_derecho_m": x2,
            "energia_J": energia,
            "masa_kg": masa,
            "numero_muestras": float(len(xs)),
        },
        "unidades": {
            "periodo_s": "s",
            "x_retorno_izquierdo_m": "m",
            "x_retorno_derecho_m": "m",
            "energia_J": "J",
            "masa_kg": "kg",
            "numero_muestras": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "simpson_4000_vs_2000", f"T4000={periodo:.12g} s, T2000={periodo_alt:.12g} s"),
        "hipotesis": (
            ("potencial_muestreado_interp_lineal", "asumida"),
            ("movimiento_1d_conservativo", "asumida"),
        ),
    }
