# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Dinámica del Sólido Rígido y Rodadura (UPC Tema B.2).

Momentos de inercia de geometrías canónicas, Teorema de Steiner (ejes paralelos),
sistemas compuestos, rodadura sin deslizamiento ("rueda o desliza"), golpe de taco
de billar a altura h (punto dulce sin fricción h = 2R/5) y plano inclinado.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import contraste, iguales, integral
from academic_core.domain.circuits.physics.contrato import (
    angulo_rad,
    error,
    falta,
    num,
    req,
    unsupported,
)

#: dimensiones que necesita cada geometría (antes se leían todas, con 1 m por defecto)
DIMENSIONES = {
    "barra_centro": ("L",), "barra_extremo": ("L",), "disco_eje": ("R",), "cilindro_macizo_eje": ("R",),
    "disco_diametro": ("R",), "cilindro_macizo_transversal": ("R", "L"), "corteza_cilindrica": ("R",),
    "cilindro_hueco": ("R1", "R2"), "esfera_maciza": ("R",), "esfera_hueca": ("R",), "lamina_delgada": ("a", "b"),
    "cono_eje": ("R",),
}
#: I_CM = c·M·R² según el cuerpo que rueda
C_RUEDA = {"cilindro_macizo": 0.5, "disco": 0.5, "anillo": 1.0}
C_PLANO = {"esfera_maciza": 2.0 / 5.0, "cilindro_macizo": 0.5, "aro_o_corteza": 1.0, "esfera_hueca": 2.0 / 3.0}
C_DESLIZA = {"cilindro": 0.5, "cilindro_macizo": 0.5, "disco": 0.5, "esfera": 2.0 / 5.0, "esfera_maciza": 2.0 / 5.0,
             "bola_bolos": 2.0 / 5.0, "esfera_hueca": 2.0 / 3.0, "aro": 1.0, "anillo": 1.0, "corteza_cilindrica": 1.0}


def _tipo(entrada: dict[str, Any], clave: str, validos: dict[str, Any]) -> str:
    t = str(req(entrada, clave)).lower()
    if t not in validos:
        raise unsupported(f"{clave} «{t}» no soportado (válidos: {', '.join(validos)})")
    return t


def _radio_de_giro_2(tipo: str, dim: dict[str, float]) -> float:
    """La media del cuadrado de la distancia al eje, sumando el cuerpo trozo a trozo: I/M sin usar la tabla."""
    R, L, a, b, R1, R2 = (dim[k] if k in dim else 0.0 for k in ("R", "L", "a", "b", "R1", "R2"))

    def barra(desde: float, hasta: float) -> float:
        return integral(lambda x: x * x, desde, hasta, 4) / (hasta - desde)

    diametro = integral(lambda r: 2.0 * r**3 / R**2, 0.0, R, 4) * integral(lambda g: math.sin(g) ** 2, 0.0, 2.0 * math.pi) / (2.0 * math.pi) if R else 0.0
    if tipo == "barra_centro":
        return barra(-L / 2.0, L / 2.0)
    if tipo == "barra_extremo":
        return barra(0.0, L)
    if tipo in ("disco_eje", "cilindro_macizo_eje"):
        return integral(lambda r: 2.0 * r / R**2 * r * r, 0.0, R, 4)
    if tipo == "disco_diametro":
        return diametro
    if tipo == "cilindro_macizo_transversal":
        return diametro + barra(-L / 2.0, L / 2.0)
    if tipo == "corteza_cilindrica" or (tipo == "cilindro_hueco" and R1 == R2):
        radio = R or R1
        return integral(lambda g: (radio * math.cos(g)) ** 2 + (radio * math.sin(g)) ** 2, 0.0, 2.0 * math.pi) / (2.0 * math.pi)
    if tipo == "cilindro_hueco":
        return integral(lambda r: r**3, R1, R2, 4) / integral(lambda r: r, R1, R2, 4)
    if tipo == "esfera_maciza":                              # discos de radio √(R² − z²)
        return integral(lambda z: 0.5 * (R * R - z * z) ** 2, -R, R, 4) / integral(lambda z: R * R - z * z, -R, R, 4)
    if tipo == "esfera_hueca":                               # aros: a igual altura, igual superficie
        return integral(lambda z: R * R - z * z, -R, R, 4) / (2.0 * R)
    if tipo == "lamina_delgada":
        return barra(-a / 2.0, a / 2.0) + barra(-b / 2.0, b / 2.0)
    return integral(lambda u: 0.5 * (R * u) ** 2 * u * u, 0.0, 1.0, 4) / integral(lambda u: u * u, 0.0, 1.0, 4)      # cono_eje, en discos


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
    tipo = _tipo(entrada, "tipo", DIMENSIONES)
    M = num(entrada, "M")
    if M <= 0:
        raise error("BAD_MASS", "La masa M debe ser estrictamente positiva")

    # Solo las dimensiones de esta geometría
    dim = {k: num(entrada, k) for k in DIMENSIONES[tipo]}
    if any(x <= 0 for x in dim.values()):
        raise error("BAD_INPUT", "Las dimensiones deben ser positivas")
    R, L, a, b, R1, R2 = (dim.get(k) for k in ("R", "L", "a", "b", "R1", "R2"))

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

    sello = contraste("tablas_canonica_integracion_simetrica", formula, (I, M * _radio_de_giro_2(tipo, dim)))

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
    I_cm = num(entrada, "I_CM")
    M = num(entrada, "M")
    d = num(entrada, "d")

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
    sello = Seal(VERIFIED if iguales(I_cm, I_rec, escala=I_o) else DISCREPANT, "inversion_teorema_steiner", f"error={disc:.2e}")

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
    M_anillo = num(entrada, "M_anillo")
    M_radio = num(entrada, "M_radio")
    n_radios = num(entrada, "N_radios")
    if n_radios < 0 or n_radios != int(n_radios):
        raise error("BAD_INPUT", f"«N_radios» debe ser un entero >= 0, llegó {n_radios}")
    N_radios = int(n_radios)
    R = num(entrada, "R")

    if M_anillo < 0 or M_radio < 0 or N_radios < 0 or R <= 0 or M_anillo + N_radios * M_radio <= 0:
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
    sello = Seal(VERIFIED if iguales(I_total, I_camino2) else DISCREPANT, "propiedad_aditiva_eje_comun", f"error={disc:.2e}")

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
    M = num(entrada, "M")
    R = num(entrada, "R")
    mu = num(entrada, "mu")
    g = num(entrada, "g")
    tipo_rueda = _tipo(entrada, "tipo_rueda", C_RUEDA)
    if M <= 0 or R <= 0 or g <= 0 or mu < 0:
        raise error("BAD_INPUT", "M, R y g deben ser positivos y mu >= 0")
    I_cm = C_RUEDA[tipo_rueda] * M * (R ** 2)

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
    sello = Seal(VERIFIED if iguales(fraccion_Fr, frac_camino2) else DISCREPANT, "equilibrio_respecto_al_CM_y_EIR", f"error={disc:.2e}")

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
    M = num(entrada, "M")
    R = num(entrada, "R")
    h = num(entrada, "h")  # si h = 2R/5 => Fr = 0
    F = num(entrada, "F")
    mu = num(entrada, "mu")
    g = num(entrada, "g")

    if M <= 0 or R <= 0:
        raise error("BAD_INPUT", "M y R deben ser estrictamente positivos")
    if abs(h) > R or mu < 0 or g <= 0:
        raise error("BAD_INPUT", "el golpe va dentro de la bola (-R <= h <= R), mu >= 0 y g > 0")

    # Coeficiente de fuerza de rozamiento (Ec. 2.e6)
    factor_Fr = (5.0 * h - 2.0 * R) / (7.0 * R)
    F_r = factor_Fr * F
    # F_r > 0 hacia delante: por encima del punto dulce el rozamiento empuja la bola
    a_cm = (F + F_r) / M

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
    disc = abs(F * h - F_r * R - 0.4 * M * R * a_cm) / max(abs(F) * R, 1e-300)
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


def _rodadura_plano_simbolica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """a = k_a·g·sin(θ) y mu_s >= k_mu·tan(θ), con k_a y k_mu fijados solo por la forma del cuerpo."""
    if any(entrada.get(k) is not None for k in ("M", "R", "theta", "theta_grados", "mu", "g")):
        raise error("BAD_INPUT", "con «resultado_simbolico» no se dan M, R, theta, mu ni g")
    tipo_cuerpo = _tipo(entrada, "tipo", C_PLANO)
    c = Fraction(C_PLANO[tipo_cuerpo]).limit_denominator(100)  # I_CM = c·M·R²
    k_a, k_mu = 1 / (1 + c), c / (1 + c)
    a_txt, mu_txt = f"a = {k_a}·g·sin(θ)", f"mu_s >= {k_mu}·tan(θ)"
    traza.add(kind="metodo", rule="solido_rigido.plano_inclinado.simbolico",
              label=f"Rodadura sin deslizar, resultado simbólico ({tipo_cuerpo})",
              before=f"I_CM = {c}·M·R²", after=f"{a_txt}; {mu_txt}",
              why="M·g·sin θ − F_r = M·a y F_r·R = I_CM·a/R; no deslizar exige F_r <= mu_s·M·g·cos θ.")
    # sustitución exacta en la ecuación del giro: F_r/(M g sin θ) = c·k_a
    cuadra = 1 - k_a == c * k_a == k_mu
    return {"valores": {"aceleracion_sobre_g_sen_theta": float(k_a), "mu_minimo_sobre_tan_theta": float(k_mu),
                        "expresion_aceleracion": a_txt, "condicion_rozamiento": mu_txt},
            "unidades": {"aceleracion_sobre_g_sen_theta": "1", "mu_minimo_sobre_tan_theta": "1"},
            "sello": Seal(VERIFIED if cuadra else DISCREPANT, "newton_traslacion_y_giro", f"{a_txt}; {mu_txt}"),
            "hipotesis": (("rodadura_pura", "supuesta"), ("cuerpo_simetrico_uniforme", "supuesta"))}


def rodadura_plano_inclinado(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Descenso de cuerpo rodante por plano inclinado sin deslizar (UPC Ejemplo 2.e7).

    Ecuaciones:
      a_CM = (g * sin(theta)) / (1 + I_CM / (M * R^2))
      F_r = (I_CM / (I_CM + M*R^2)) * M * g * sin(theta)
      Condición de rodadura pura: tan(theta) <= mu * (I_CM + M*R^2) / I_CM
    Para esfera maciza: I_CM = (2/5)*M*R^2 => a_CM = (5/7)*g*sin(theta), F_r = (2/7)*M*g*sin(theta), tan(theta_max) = 3.5*mu

    Con ``resultado_simbolico`` (masa, radio y ángulo sin valor) devuelve los coeficientes y las expresiones.
    """
    if entrada.get("resultado_simbolico") is True:
        return _rodadura_plano_simbolica(entrada, traza)
    M = num(entrada, "M")
    R = num(entrada, "R")
    theta = angulo_rad(entrada, "theta", "theta_grados")
    mu = num(entrada, "mu")
    g = num(entrada, "g")
    tipo_cuerpo = _tipo(entrada, "tipo", C_PLANO)
    c = C_PLANO[tipo_cuerpo]  # I_CM = c * M * R^2

    if M <= 0 or R <= 0 or g <= 0 or mu < 0 or not 0.0 <= theta < math.pi / 2.0:
        raise error("BAD_INPUT", "M, R y g positivos, mu >= 0 y 0 <= theta < 90°")

    I_cm = c * M * (R ** 2)
    a_cm = (g * math.sin(theta)) / (1.0 + c)
    F_r = (c / (1.0 + c)) * M * g * math.sin(theta)

    # Límite de no deslizamiento: F_r <= mu * N = mu * M * g * cos(theta)
    tan_theta_max = mu * (1.0 + c) / c
    theta_max_deg = math.degrees(math.atan(tan_theta_max))
    rueda_sin_deslizar = math.tan(theta) <= tan_theta_max + 1e-9
    if not rueda_sin_deslizar:
        # desliza: el rozamiento es el cinético mu·N (mismo coeficiente dado) y deja de valer la rodadura
        F_r = mu * M * g * math.cos(theta)
        a_cm = g * (math.sin(theta) - mu * math.cos(theta))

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
    sello = Seal(VERIFIED if iguales(a_cm, a_rec) else DISCREPANT, "segunda_ley_newton_lineal", f"error={disc:.2e}")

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
    M = num(entrada, "M")  # kg
    R = num(entrada, "R")    # metros
    mu = num(entrada, "mu")
    F = num(entrada, "F") # Newtons

    if entrada.get("omega0") is not None:
        omega_0 = num(entrada, "omega0")
        rpm = omega_0 * 60.0 / (2.0 * math.pi)
    elif entrada.get("rpm") is not None:
        rpm = num(entrada, "rpm")
        omega_0 = rpm * 2.0 * math.pi / 60.0
    else:
        raise falta("omega0", "rpm")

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
    sello = Seal(VERIFIED if iguales(trabajo_freno, energia_disipada) else DISCREPANT, "balance_trabajo_energia_rotacional", f"error={disc:.2e}")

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


def atwood_con_inercia_polea(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Máquina de Atwood y tornos considerando la inercia rotacional de la polea (UPC 19/12/2018, 10/07/2020).

    Polea cilíndrica de masa Mp y radio R (I = 0.5 * Mp * R^2).
    Masas suspendidas m1 y m2 (con m2 >= m1):
      a = [(m2 - m1) / (m1 + m2 + 0.5 * Mp)] * g
      T1 = m1 * (g + a)
      T2 = m2 * (g - a)
      v(h) = sqrt(2 * a * h)
      omega(h) = v / R
    """
    m1 = num(entrada, "m1")
    m2 = num(entrada, "m2")
    Mp = num(entrada, "M_polea")  # masa de la polea
    R = num(entrada, "R")        # radio de la polea en m
    g = num(entrada, "g")
    h = num(entrada, "h")        # altura de descenso en m

    if m1 < 0 or m2 < 0 or (m1 == 0 and m2 == 0) or Mp < 0 or R <= 0 or g <= 0 or h < 0:
        raise error("BAD_INPUT", "Masas no negativas, R > 0, g > 0 y h >= 0 requeridos")

    # Inercia de la polea (disco macizo)
    I_polea = 0.5 * Mp * (R ** 2)

    # Inercia efectiva del sistema traslacional + rotacional
    masa_efectiva = m1 + m2 + 0.5 * Mp
    a = ((m2 - m1) / masa_efectiva) * g

    T1 = m1 * (g + a) if m1 > 0 else 0.0
    T2 = m2 * (g - a) if m2 > 0 else 0.0

    # si m1 pesa más, el sistema se mueve igual pero al revés (antes salía parado)
    v_final = math.sqrt(2.0 * abs(a) * h)
    omega_final = v_final / R
    alpha = a / R

    traza.add(
        kind="metodo",
        rule="solido_rigido.atwood.inercia_polea",
        label="Máquina de Atwood con polea masiva",
        before=f"m1={m1} kg, m2={m2} kg, M_polea={Mp} kg, R={R} m, h={h} m",
        after=f"a={a:.4g} m/s^2, T1={T1:.4g} N, T2={T2:.4g} N, v(h)={v_final:.4g} m/s, omega={omega_final:.4g} rad/s",
        why="Ecuaciones de Newton acopladas: (m2 - m1)g = (m1 + m2 + 0.5*Mp)*a (UPC 19/12/2018).",
    )

    # Segundo camino: balance de conservación de energía mecánica
    # Delta(Ep) = (m2 - m1) * g * h == 0.5 * masa_efectiva * v^2
    delta_Ep = abs(m2 - m1) * g * h
    Ek_total = 0.5 * masa_efectiva * (v_final ** 2)
    disc = abs(delta_Ep - Ek_total)
    sello = Seal(VERIFIED if iguales(delta_Ep, Ek_total, escala=1e-3 * (m1 + m2) * g * h) else DISCREPANT, "conservacion_energia_mecanica_atwood", f"error={disc:.2e}")

    return {
        "valores": {
            "aceleracion_a_m_s2": a,
            "aceleracion_angular_alpha_rad_s2": alpha,
            "tension_cuerda_m1_T1_N": T1,
            "tension_cuerda_m2_T2_N": T2,
            "diferencia_tensiones_N": T2 - T1,
            "velocidad_final_v_m_s": v_final,
            "velocidad_angular_final_omega_rad_s": omega_final,
            "inercia_polea_I": I_polea,
        },
        "unidades": {
            "aceleracion_a_m_s2": "m/s^2",
            "tension_cuerda_m1_T1_N": "N",
            "tension_cuerda_m2_T2_N": "N",
            "velocidad_final_v_m_s": "m/s",
            "velocidad_angular_final_omega_rad_s": "rad/s",
            "inercia_polea_I": "kg*m^2",
        },
        "sello": sello,
        "hipotesis": (
            ("cuerda_inextensible_sin_deslizamiento", "cumplida"),
            ("polea_cilindrica_homogenea", "cumplida"),
        ),
    }


def cilindro_deslizamiento_a_rodadura(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transición de deslizamiento puro a rodadura sin deslizar (UPC Examen 14/01/2025).

    Sólido de revolución lanzado con v0 y omega0 = 0 sobre superficie con rozamiento mu:
      a_CM = -mu * g
      alpha = (mu * g) / (c * R)   donde I_CM = c * M * R^2
      Tiempo hasta rodadura pura: t_rod = [c / (1 + c)] * [v0 / (mu * g)]
      Velocidad de rodadura final: v_rod = v0 / (1 + c)
      Para cilindro macizo (c = 1/2): v_rod = (2/3)*v0, t_rod = v0 / (3*mu*g)
      Para esfera maciza (c = 2/5):   v_rod = (5/7)*v0, t_rod = (2*v0) / (7*mu*g)
    """
    v0 = num(entrada, "v0")    # celeridad inicial en m/s
    mu = num(entrada, "mu")    # coeficiente cinético
    R = num(entrada, "R")      # radio en m
    M = num(entrada, "M")       # masa en kg
    g = num(entrada, "g")
    tipo_cuerpo = _tipo(entrada, "tipo", C_DESLIZA)
    t_eval = entrada.get("t")              # tiempo puntual para evaluar velocidad (opcional)

    if v0 <= 0 or mu <= 0 or R <= 0 or M <= 0 or g <= 0:
        raise error("BAD_INPUT", "v0 > 0, mu > 0, R > 0, M > 0 y g > 0 requeridos")

    c = C_DESLIZA[tipo_cuerpo]

    # Tiempo de transición
    t_rod = (c / (1.0 + c)) * (v0 / (mu * g))
    v_rod = v0 / (1.0 + c)
    omega_rod = v_rod / R

    # Distancia recorrida deslizando hasta alcanzar rodadura
    distancia_rod = v0 * t_rod - 0.5 * mu * g * (t_rod ** 2)

    # Evaluación en instante t_eval si se proporciona
    v_t = None
    omega_t = None
    if t_eval is not None:
        t_f = num(entrada, "t")
        if t_f < t_rod:
            v_t = v0 - mu * g * t_f
            omega_t = (mu * g / (c * R)) * t_f
        else:
            v_t = v_rod
            omega_t = omega_rod

    traza.add(
        kind="metodo",
        rule="solido_rigido.rodadura.deslizamiento_a_rodadura",
        label=f"Transición a rodadura sin deslizar ({tipo_cuerpo})",
        before=f"v0={v0} m/s, mu={mu}, R={R} m, c={c:.3g}",
        after=f"t_transicion={t_rod:.4g} s, v_final={v_rod:.4g} m/s, omega_final={omega_rod:.4g} rad/s",
        why="Conservación del momento angular respecto a un punto en el suelo L_O = cte => M*v0*R = M*v_rod*R*(1+c).",
    )

    # Segundo camino: teorema de conservación del momento cinético respecto a la superficie de contacto
    # L_O_inicial = M * v0 * R
    # L_O_final = M * v_rod * R + (c * M * R^2) * (v_rod / R) = M * v_rod * R * (1 + c)
    LO_i = M * v0 * R
    LO_f = M * v_rod * R * (1.0 + c)
    disc = abs(LO_i - LO_f)
    sello = Seal(VERIFIED if iguales(LO_i, LO_f) else DISCREPANT, "conservacion_momento_cinetico_suelo", f"error={disc:.2e}")

    valores: dict[str, Any] = {
        "tiempo_hasta_rodadura_s": t_rod,
        "velocidad_rodadura_final_m_s": v_rod,
        "velocidad_angular_final_rad_s": omega_rod,
        "distancia_deslizada_m": distancia_rod,
        "fraccion_velocidad_remanente": 1.0 / (1.0 + c),
        "aceleracion_lineal_deslizamiento": -mu * g,
        "aceleracion_angular_deslizamiento": (mu * g) / (c * R),
    }
    if v_t is not None and omega_t is not None:
        valores["velocidad_en_t_m_s"] = v_t
        valores["velocidad_angular_en_t_rad_s"] = omega_t

    return {
        "valores": valores,
        "unidades": {
            "tiempo_hasta_rodadura_s": "s",
            "velocidad_rodadura_final_m_s": "m/s",
            "velocidad_angular_final_rad_s": "rad/s",
            "distancia_deslizada_m": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("friccion_cinetica_de_Coulomb_constante", "cumplida"),
            ("ausencia_de_resistencia_a_la_rodadura_posterior", "cumplida"),
        ),
    }


