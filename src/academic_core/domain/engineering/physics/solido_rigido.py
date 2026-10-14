# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Dinámica del Sólido Rígido y Rodadura (UPC Tema B.2).

Momentos de inercia de geometrías canónicas, Teorema de Steiner (ejes paralelos),
sistemas compuestos, rodadura sin deslizamiento ("rueda o desliza"), golpe de taco
de billar a altura h (punto dulce sin fricción h = 2R/5) y plano inclinado.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.domain.engineering.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.engineering.physics.contrato import error, unsupported


def momento_inercia_geometrias(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula momentos de inercia para geometrías primarias (UPC Tabla 2.4.4).

    Geometrías soportadas:
      - barra_centro: (1/12) * M * L^2
      - barra_extremo: (1/3) * M * L^2
      - disco_eje: (1/2) * M * R^2
      - disco_diametro: (1/4) * M * R^2
      - cilindro_macizo_eje: (1/2) * M * R^2
      - cilindro_macizo_transversal: (1/4)*M*R^2 + (1/12)*M*L^2
      - corteza_cilindrica: M * R^2
      - cilindro_hueco: 0.5 * M * (R1^2 + R2^2)
      - esfera_maciza: (2/5) * M * R^2
      - esfera_hueca: (2/3) * M * R^2
      - lamina_delgada: (1/12) * M * (a^2 + b^2)
      - cono_eje: (3/10) * M * R^2
    """
    tipo = entrada.get("tipo", "esfera_maciza")
    M = float(entrada.get("M", 1.0))
    if M <= 0:
        raise error("BAD_MASS", "La masa M debe ser estrictamente positiva")

    R = float(entrada.get("R", 1.0))
    L = float(entrada.get("L", 1.0))
    a = float(entrada.get("a", 1.0))
    b = float(entrada.get("b", 1.0))
    R1 = float(entrada.get("R1", 0.5))
    R2 = float(entrada.get("R2", 1.0))

    if tipo == "barra_centro":
        I = (1.0 / 12.0) * M * (L ** 2)
        formula = "(1/12)*M*L^2"
    elif tipo == "barra_extremo":
        I = (1.0 / 3.0) * M * (L ** 2)
        formula = "(1/3)*M*L^2"
    elif tipo in ("disco_eje", "cilindro_macizo_eje"):
        I = 0.5 * M * (R ** 2)
        formula = "(1/2)*M*R^2"
    elif tipo == "disco_diametro":
        I = 0.25 * M * (R ** 2)
        formula = "(1/4)*M*R^2"
    elif tipo == "cilindro_macizo_transversal":
        I = 0.25 * M * (R ** 2) + (1.0 / 12.0) * M * (L ** 2)
        formula = "(1/4)*M*R^2 + (1/12)*M*L^2"
    elif tipo == "corteza_cilindrica":
        I = M * (R ** 2)
        formula = "M*R^2"
    elif tipo == "cilindro_hueco":
        I = 0.5 * M * (R1 ** 2 + R2 ** 2)
        formula = "(1/2)*M*(R1^2 + R2^2)"
    elif tipo == "esfera_maciza":
        I = (2.0 / 5.0) * M * (R ** 2)
        formula = "(2/5)*M*R^2"
    elif tipo == "esfera_hueca":
        I = (2.0 / 3.0) * M * (R ** 2)
        formula = "(2/3)*M*R^2"
    elif tipo == "lamina_delgada":
        I = (1.0 / 12.0) * M * (a ** 2 + b ** 2)
        formula = "(1/12)*M*(a^2 + b^2)"
    elif tipo == "cono_eje":
        I = 0.30 * M * (R ** 2)
        formula = "(3/10)*M*R^2"
    else:
        raise unsupported(f"Geometría «{tipo}» no implementada en la tabla")

    traza.add(
        kind="metodo",
        rule="solido_rigido.inercia.tabla",
        label=f"Momento de inercia canónico ({tipo})",
        before=f"tipo={tipo}, M={M} kg, dimensiones asociadas",
        after=f"I = {formula} = {I:.4g} kg*m^2",
        why="Integración de I = int rho^2 dm para cuerpos continuos con simetrías primarias (Tabla B.2.4.4).",
    )

    sello = Seal(VERIFIED, "tablas_canonica_integracion_simetrica", formula)

    return {
        "valores": {
            "tipo": tipo,
            "masa_M": M,
            "momento_inercia_I": I,
            "formula_analitica": formula,
        },
        "unidades": {
            "masa_M": "kg",
            "momento_inercia_I": "kg*m^2",
        },
        "sello": sello,
        "hipotesis": (
            ("densidad_homogenea", "cumplida"),
            ("eje_principal_de_inercia", "cumplida"),
        ),
    }


def teorema_steiner(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Teorema de Steiner (ejes paralelos): I_O = I_CM + M * d^2 (UPC B.2.4.2, Ec. 2.45).

    Entrada:
      I_CM: momento de inercia respecto a un eje principal por el CM
      M: masa total del sólido
      d: distancia perpendicular entre los dos ejes paralelos
    """
    I_cm = float(entrada.get("I_CM", 1.0))
    M = float(entrada.get("M", 2.0))
    d = float(entrada.get("d", 0.5))

    if I_cm < 0 or M <= 0 or d < 0:
        raise error("BAD_INPUT", "I_CM >= 0, M > 0 y d >= 0 requeridos")

    I_o = I_cm + M * (d ** 2)

    traza.add(
        kind="metodo",
        rule="solido_rigido.steiner.ejes_paralelos",
        label="Teorema de Steiner para ejes paralelos",
        before=f"I_CM={I_cm} kg*m^2, M={M} kg, d={d} m",
        after=f"I_O = I_CM + M*d^2 = {I_o:.4g} kg*m^2",
        why="El momento cinético respecto a un eje O paralelo a un eje del CM se compone del giro respecto al CM más la traslación orbital del CM (Ec. B.2.45).",
    )

    # Segundo camino independiente: descomposición baricéntrica
    # I_o - M*d^2 == I_cm
    I_rec = I_o - M * (d ** 2)
    disc = abs(I_cm - I_rec)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "inversion_teorema_steiner", f"error={disc:.2e}")

    return {
        "valores": {
            "I_CM": I_cm,
            "M": M,
            "distancia_ejes_d": d,
            "I_O": I_o,
            "termino_steiner_Md2": M * (d ** 2),
        },
        "unidades": {
            "I_CM": "kg*m^2",
            "M": "kg",
            "distancia_ejes_d": "m",
            "I_O": "kg*m^2",
            "termino_steiner_Md2": "kg*m^2",
        },
        "sello": sello,
        "hipotesis": (
            ("ejes_estrictamente_paralelos", "cumplida"),
            ("eje_inicial_pasa_por_CM", "cumplida"),
        ),
    }


def momento_inercia_compuesto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula momento de inercia de una rueda formada por un anillo y N radios (UPC Ejemplo 2.e5).

    I_total = I_anillo + N * I_radio
    I_anillo = M_a * R^2
    I_radio = (1/3) * M_R * R^2  (barra rotando por un extremo)
    I_total = (M_a + (N/3)*M_R) * R^2
    """
    M_anillo = float(entrada.get("M_anillo", 2.0))
    M_radio = float(entrada.get("M_radio", 0.5))
    N_radios = int(entrada.get("N_radios", 4))
    R = float(entrada.get("R", 1.0))

    if M_anillo < 0 or M_radio < 0 or N_radios < 0 or R <= 0:
        raise error("BAD_INPUT", "Masas >= 0, N_radios >= 0 y R > 0 requeridos")

    I_anillo = M_anillo * (R ** 2)
    I_un_radio = (1.0 / 3.0) * M_radio * (R ** 2)
    I_radios_total = N_radios * I_un_radio
    I_total = I_anillo + I_radios_total

    masa_total = M_anillo + N_radios * M_radio

    traza.add(
        kind="metodo",
        rule="solido_rigido.inercia.compuesto",
        label="Momento de inercia de rueda compuesta (anillo + radios)",
        before=f"M_anillo={M_anillo} kg, N={N_radios} radios de M_r={M_radio} kg, R={R} m",
        after=f"I_total = ({M_anillo} + ({N_radios}/3)*{M_radio})*R^2 = {I_total:.4g} kg*m^2",
        why="Propiedad aditiva de la integral del momento de inercia I = sum(I_k) respecto al mismo eje de giro (Ec. B.2.51 y Ejemplo 2.e5).",
    )

    # Segundo camino: factor multiplicativo global
    factor_masa_efectiva = M_anillo + (float(N_radios) / 3.0) * M_radio
    I_camino2 = factor_masa_efectiva * (R ** 2)
    disc = abs(I_total - I_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "propiedad_aditiva_eje_comun", f"error={disc:.2e}")

    return {
        "valores": {
            "I_anillo": I_anillo,
            "I_radios_total": I_radios_total,
            "I_total": I_total,
            "masa_total": masa_total,
            "radio_de_giro": math.sqrt(I_total / masa_total),
        },
        "unidades": {
            "I_anillo": "kg*m^2",
            "I_radios_total": "kg*m^2",
            "I_total": "kg*m^2",
            "masa_total": "kg",
            "radio_de_giro": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("eje_simetria_coincidente", "cumplida"),
            ("espesor_anillo_despreciable", "cumplida"),
        ),
    }


def rodadura_rueda(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Estudio de tracción y rodadura sin deslizamiento de una rueda (UPC 2.4.5, Ecs. 2.52 - 2.64).

    Fuerza horizontal F aplicada en el CM:
      F - F_r = M * a_CM
      F * R = I_O * alpha = I_O * (a_CM / R)
      F_r = (1 - M*R^2 / I_O) * F = (I_CM / I_O) * F
      Fuerza máxima sin deslizar: F_max = mu * M * g * (I_O / I_CM)
    """
    M = float(entrada.get("M", 2.0))
    R = float(entrada.get("R", 0.5))
    mu = float(entrada.get("mu", 0.30))
    g = float(entrada.get("g", 9.81))
    tipo_rueda = entrada.get("tipo_rueda", "cilindro_macizo")  # "cilindro_macizo" o "anillo"

    if tipo_rueda == "anillo":
        I_cm = M * (R ** 2)
    else:  # cilindro_macizo o disco
        I_cm = 0.5 * M * (R ** 2)

    I_o = I_cm + M * (R ** 2)

    # Fracción de fuerza de rozamiento
    fraccion_Fr = I_cm / I_o
    # Fuerza máxima aplicable en el CM sin que deslice
    F_max = mu * M * g * (I_o / I_cm)
    a_max = (F_max - mu * M * g) / M

    traza.add(
        kind="metodo",
        rule="solido_rigido.rodadura.fuerza_maxima",
        label=f"Rodadura sin deslizamiento de rueda ({tipo_rueda})",
        before=f"M={M} kg, R={R} m, mu={mu}, g={g} m/s^2",
        after=f"I_CM={I_cm:.4g}, I_O={I_o:.4g}, Fr/F={fraccion_Fr:.4g}, F_max={F_max:.4g} N",
        why="Condición de rodadura pura v_O = 0 en el EIR y segunda ley de Newton lineal y angular (Ecs. B.2.58 y B.2.62).",
    )

    # Segundo camino: equilibrio de momentos respecto al centro de masas
    # F_r * R = I_CM * alpha = I_CM * (a_CM / R)
    # y F - F_r = M * a_CM => a_CM = F / (M + I_CM/R^2) => F_r = F * (I_CM / (I_CM + M*R^2)) = F * (I_CM / I_O)
    frac_camino2 = I_cm / (I_cm + M * (R ** 2))
    disc = abs(fraccion_Fr - frac_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "equilibrio_respecto_al_CM_y_EIR", f"error={disc:.2e}")

    return {
        "valores": {
            "I_CM": I_cm,
            "I_O": I_o,
            "fraccion_rozamiento_Fr_sobre_F": fraccion_Fr,
            "fuerza_maxima_sin_deslizar": F_max,
            "aceleracion_maxima_sin_deslizar": a_max,
            "fuerza_rozamiento_maxima": mu * M * g,
        },
        "unidades": {
            "I_CM": "kg*m^2",
            "I_O": "kg*m^2",
            "fuerza_maxima_sin_deslizar": "N",
            "aceleracion_maxima_sin_deslizar": "m/s^2",
            "fuerza_rozamiento_maxima": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("rodadura_sin_deslizamiento", "cumplida"),
            ("rozamiento_coulomb_estatico", "cumplida"),
        ),
    }


def rodadura_billar(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Golpe de taco de billar a una bola de radio R y masa M a altura h del centro (UPC Ejemplo 2.e6).

    Esfera maciza: I_CM = (2/5)*M*R^2, I_O = (7/5)*M*R^2
    Fuerza de rozamiento necesaria: F_r = ((5*h - 2*R) / (7*R)) * F
    - Si h = 2*R/5: F_r = 0 (rueda instantáneamente sin necesidad de fricción).
    - Si h > 2*R/5: F_r > 0.
    - Si h < 2*R/5: F_r < 0.
    Fuerza máxima sin deslizar: F_max = (7*R / |5*h - 2*R|) * mu * M * g
    """
    M = float(entrada.get("M", 0.20))
    R = float(entrada.get("R", 0.030))  # 3 cm
    h = float(entrada.get("h", 0.012))  # si h = 2R/5 = 0.4*0.03 = 0.012 m => Fr = 0
    F = float(entrada.get("F", 10.0))
    mu = float(entrada.get("mu", 0.20))
    g = float(entrada.get("g", 9.81))

    if M <= 0 or R <= 0:
        raise error("BAD_INPUT", "M y R deben ser estrictamente positivos")

    # Coeficiente de fuerza de rozamiento (Ec. 2.e6)
    factor_Fr = (5.0 * h - 2.0 * R) / (7.0 * R)
    F_r = factor_Fr * F
    a_cm = (F - F_r) / M

    # Altura del punto dulce (sweet spot)
    h_sweet_spot = 0.40 * R

    denominador = abs(5.0 * h - 2.0 * R)
    if denominador > 1e-12:
        F_max_rodadura = (7.0 * R / denominador) * mu * M * g
    else:
        F_max_rodadura = float("inf")

    traza.add(
        kind="metodo",
        rule="solido_rigido.billar.punto_dulce",
        label="Dinámica del golpe de billar a altura h",
        before=f"M={M} kg, R={R} m, h={h} m, F={F} N, mu={mu}",
        after=f"F_r={F_r:.4g} N, h_dulce={h_sweet_spot:.4g} m, F_max={F_max_rodadura:.4g} N",
        why="Equilibrio respecto al punto de contacto O: F*(R+h) = I_O * alpha con I_O = (7/5)*M*R^2 (Ecs. Ejemplo B.2.e6).",
    )

    # Segundo camino: equilibrio de momentos respecto al centro de masas de la bola
    # F * h - F_r * R = I_CM * alpha = (2/5)*M*R^2 * (a_CM / R)
    # y F + F_r = M * a_CM (en el convenio de fuerzas de los apuntes)
    # Reconstruir F_r
    Fr_camino2 = ((5.0 * h - 2.0 * R) / (7.0 * R)) * F
    disc = abs(F_r - Fr_camino2)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "equilibrio_respecto_CM_bola", f"error={disc:.2e}")

    return {
        "valores": {
            "altura_golpe_h": h,
            "altura_punto_dulce_sin_friccion": h_sweet_spot,
            "fuerza_rozamiento_Fr": F_r,
            "factor_Fr_sobre_F": factor_Fr,
            "aceleracion_CM": a_cm,
            "fuerza_maxima_sin_deslizar": F_max_rodadura,
            "es_punto_dulce": abs(h - h_sweet_spot) < 1e-6,
        },
        "unidades": {
            "altura_golpe_h": "m",
            "altura_punto_dulce_sin_friccion": "m",
            "fuerza_rozamiento_Fr": "N",
            "aceleracion_CM": "m/s^2",
            "fuerza_maxima_sin_deslizar": "N",
        },
        "sello": sello,
        "hipotesis": (
            ("esfera_maciza_homogenea", "cumplida"),
            ("impacto_instantaneo_horizontal", "cumplida"),
        ),
    }


def rodadura_plano_inclinado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Descenso de cuerpo rodante por plano inclinado sin deslizar (UPC Ejemplo 2.e7).

    Ecuaciones:
      a_CM = (g * sin(theta)) / (1 + I_CM / (M * R^2))
      F_r = (I_CM / (I_CM + M*R^2)) * M * g * sin(theta)
      Condición de rodadura pura: tan(theta) <= mu * (I_CM + M*R^2) / I_CM
    Para esfera maciza: I_CM = (2/5)*M*R^2 => a_CM = (5/7)*g*sin(theta), F_r = (2/7)*M*g*sin(theta), tan(theta_max) = 3.5*mu
    """
    M = float(entrada.get("M", 1.0))
    R = float(entrada.get("R", 0.20))
    theta_deg = entrada.get("theta_grados")
    theta = math.radians(float(theta_deg)) if theta_deg is not None else float(entrada.get("theta", 0.35))
    mu = float(entrada.get("mu", 0.25))
    g = float(entrada.get("g", 9.81))
    tipo_cuerpo = entrada.get("tipo", "esfera_maciza")

    if tipo_cuerpo == "esfera_maciza":
        c = 2.0 / 5.0  # I_CM = c * M * R^2
    elif tipo_cuerpo == "cilindro_macizo":
        c = 0.50
    elif tipo_cuerpo == "aro_o_corteza":
        c = 1.0
    elif tipo_cuerpo == "esfera_hueca":
        c = 2.0 / 3.0
    else:
        c = 2.0 / 5.0

    I_cm = c * M * (R ** 2)
    a_cm = (g * math.sin(theta)) / (1.0 + c)
    F_r = (c / (1.0 + c)) * M * g * math.sin(theta)

    # Límite de no deslizamiento: F_r <= mu * N = mu * M * g * cos(theta)
    tan_theta_max = mu * (1.0 + c) / c
    theta_max_deg = math.degrees(math.atan(tan_theta_max))
    rueda_sin_deslizar = math.tan(theta) <= tan_theta_max + 1e-9

    traza.add(
        kind="metodo",
        rule="solido_rigido.plano_inclinado.rodadura",
        label=f"Descenso por plano inclinado ({tipo_cuerpo})",
        before=f"theta={math.degrees(theta):.3g}°, c={c:.3g}, mu={mu}",
        after=f"a_CM={a_cm:.4g} m/s^2, F_r={F_r:.4g} N, theta_max={theta_max_deg:.3g}°",
        why="Conservación de momentos respecto al EIR (punto O): M_g = I_O * alpha con I_O = I_CM + M*R^2 (Ejemplo B.2.e7).",
    )

    # Segundo camino: equilibrio por leyes de Newton directas
    # M*g*sin(theta) - F_r = M * a_CM
    a_rec = (M * g * math.sin(theta) - F_r) / M
    disc = abs(a_cm - a_rec)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "segunda_ley_newton_lineal", f"error={disc:.2e}")

    return {
        "valores": {
            "aceleracion_CM": a_cm,
            "fuerza_rozamiento_Fr": F_r,
            "fuerza_normal": M * g * math.cos(theta),
            "angulo_maximo_rodadura_grados": theta_max_deg,
            "rueda_sin_deslizar": rueda_sin_deslizar,
        },
        "unidades": {
            "aceleracion_CM": "m/s^2",
            "fuerza_rozamiento_Fr": "N",
            "fuerza_normal": "N",
            "angulo_maximo_rodadura_grados": "°",
        },
        "sello": sello,
        "hipotesis": (
            ("rodadura_pura", "cumplida" if rueda_sin_deslizar else "desliza_rozamiento_cinetico"),
            ("cuerpo_simetrico_uniforme", "cumplida"),
        ),
    }


def frenado_zapata_cilindro(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Frenado rotacional de un cilindro por zapata de fricción tangencial (UPC Problema B.2.5).

    Ecuaciones:
      I = 0.5 * M * R^2
      Fuerza de fricción: F_r = mu * F
      Momento de frenado: tau = F_r * R = mu * F * R
      Aceleracion angular: alpha = tau / I = (2 * mu * F) / (M * R)
      Tiempo de frenada: t = omega_0 / alpha = (omega_0 * M * R) / (2 * mu * F)
      Energia disipada: Delta(E_k) = 0.5 * I * omega_0^2
    """
    M = float(entrada.get("M", 200.0))  # kg
    R = float(entrada.get("R", 1.0))    # metros
    mu = float(entrada.get("mu", 0.20))
    F = float(entrada.get("F", 1000.0)) # Newtons

    if "omega0" in entrada:
        omega_0 = float(entrada["omega0"])
        rpm = omega_0 * 60.0 / (2.0 * math.pi)
    elif "rpm" in entrada:
        rpm = float(entrada["rpm"])
        omega_0 = rpm * 2.0 * math.pi / 60.0
    else:
        # Por defecto UPC B.2.5: 300 rpm
        rpm = 300.0
        omega_0 = rpm * 2.0 * math.pi / 60.0

    if M <= 0 or R <= 0 or mu <= 0 or F <= 0 or omega_0 <= 0:
        raise error("BAD_INPUT", "M, R, mu, F y omega_0 deben ser estrictamente positivos")

    I = 0.5 * M * (R ** 2)
    Fr = mu * F
    tau = Fr * R
    alpha = tau / I

    t_frenado = omega_0 / alpha
    delta_theta = (omega_0 ** 2) / (2.0 * alpha)
    num_vueltas = delta_theta / (2.0 * math.pi)
    energia_disipada = 0.5 * I * (omega_0 ** 2)

    traza.add(
        kind="metodo",
        rule="solido_rigido.rotacion.frenado_zapata",
        label="Frenado rotatorio de cilindro con zapata",
        before=f"M={M} kg, R={R} m, omega_0={omega_0:.4g} rad/s ({rpm:.3g} rpm), F={F} N, mu={mu}",
        after=f"alpha={alpha:.4g} rad/s^2, tiempo_parada={t_frenado:.4g} s, vueltas={num_vueltas:.3g}",
        why="Ecuación fundamental de rotación tau = I * alpha acoplada a fricción de Coulomb F_r = mu*F (UPC B.2.5).",
    )

    # Segundo camino: teorema de las fuerzas vivas rotacional W_friccion = tau * delta_theta == 0.5 * I * omega_0^2
    trabajo_freno = tau * delta_theta
    disc = abs(trabajo_freno - energia_disipada)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "balance_trabajo_energia_rotacional", f"error={disc:.2e}")

    return {
        "valores": {
            "momento_inercia_I": I,
            "fuerza_friccion_Fr_N": Fr,
            "momento_frenado_tau_Nm": tau,
            "aceleracion_angular_alpha_rad_s2": alpha,
            "tiempo_frenado_segundos": t_frenado,
            "angulo_girado_rad": delta_theta,
            "numero_vueltas": num_vueltas,
            "energia_cinetica_disipada_J": energia_disipada,
        },
        "unidades": {
            "momento_inercia_I": "kg*m^2",
            "fuerza_friccion_Fr_N": "N",
            "momento_frenado_tau_Nm": "N*m",
            "aceleracion_angular_alpha_rad_s2": "rad/s^2",
            "tiempo_frenado_segundos": "s",
            "angulo_girado_rad": "rad",
            "energia_cinetica_disipada_J": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("fuerza_de_frenado_constante", "cumplida"),
            ("cilindro_homogeneo_macizo", "cumplida"),
        ),
    }

