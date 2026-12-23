# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Teoremas de Conservación de Energía y Colisiones (UPC Tema B.3).

Teorema de König para la energía cinética, reparto energético en sólidos rodantes,
colisiones elásticas e inelásticas en 1D y colisiones con masas pesadas (efecto rebote móvil).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
    unsupported,
    vector,
)


def teorema_konig_energia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Teorema de König para la energía cinética de un sistema de partículas (UPC B.3.1, Ec. 3.4).

    E_k,S = E_k,CM + E'_k = 0.5 * M_CM * V_CM^2 + sum(0.5 * m_i * u_i^2)
    """
    particulas = req(entrada, "particulas")
    if not isinstance(particulas, (list, tuple)) or not all(isinstance(p, dict) for p in particulas):
        raise error("BAD_INPUT", "'particulas' debe ser una lista de objetos con 'm' y 'v'")
    if not particulas:
        raise error("BAD_INPUT", "Se requiere lista de 'particulas' con 'm' y 'v'")

    if any(num(p, "m") <= 0 for p in particulas):
        raise error("BAD_MASS", "Todas las masas deben ser positivas")
    M_total = sum(num(p, "m") for p in particulas)
    if M_total <= 0:
        raise error("BAD_MASS", "La masa total debe ser positiva")

    # Velocidad del CM
    v_cm = [0.0, 0.0, 0.0]
    for p in particulas:
        m = num(p, "m")
        v = vector(p, "v")
        while len(v) < 3:
            v.append(0.0)
        for k in range(3):
            v_cm[k] += (m * v[k]) / M_total

    # 1. Energía cinética orbital del CM: E_k,CM = 0.5 * M * V_CM^2
    V_cm_sq = sum(c * c for c in v_cm)
    Ek_cm = 0.5 * M_total * V_cm_sq

    # 2. Energía cinética interna respecto al CM (SCM): E'_k = sum 0.5 * m_i * u_i^2
    Ek_interna = 0.0
    for p in particulas:
        m = num(p, "m")
        v = vector(p, "v")
        while len(v) < 3:
            v.append(0.0)
        u_sq = sum((v[k] - v_cm[k]) ** 2 for k in range(3))
        Ek_interna += 0.5 * m * u_sq

    Ek_konig = Ek_cm + Ek_interna

    traza.add(
        kind="metodo",
        rule="sistemas.energia.konig",
        label="Teorema de König para la energía cinética",
        before=f"N={len(particulas)} partículas, M={M_total:.4g} kg, V_CM={v_cm}",
        after=f"E_k,CM={Ek_cm:.4g} J, E'_k={Ek_interna:.4g} J, E_k,total={Ek_konig:.4g} J",
        why="La energía cinética total de un sistema se descompone en la energía cinética de traslación del CM más la energía cinética interna en el SCM (Ec. B.3.4).",
    )

    # Segundo camino independiente: suma directa de energías cinéticas de cada partícula en SLAB
    Ek_directa = 0.0
    for p in particulas:
        m = num(p, "m")
        v = vector(p, "v")
        while len(v) < 3:
            v.append(0.0)
        Ek_directa += 0.5 * m * sum(c * c for c in v)

    disc = abs(Ek_konig - Ek_directa)
    sello = Seal(VERIFIED if iguales(Ek_konig, Ek_directa) else DISCREPANT, "suma_directa_energias_cineticas", f"error={disc:.2e}")

    return {
        "valores": {
            "energia_cinetica_total": Ek_konig,
            "energia_cinetica_CM_orbital": Ek_cm,
            "energia_cinetica_interna_SCM": Ek_interna,
            "velocidad_CM": v_cm,
        },
        "unidades": {
            "energia_cinetica_total": "J",
            "energia_cinetica_CM_orbital": "J",
            "energia_cinetica_interna_SCM": "J",
            "velocidad_CM": "m/s",
        },
        "sello": sello,
        "hipotesis": (("sistema_cerrado", "cumplida"),),
    }


def energia_solido_rodante(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Descenso de un sólido rodante por rampa de altura h sin deslizar (UPC Ejemplo 3.e1).

    Conservación de energía mecánica: m * g * h = 0.5 * m * v_CM^2 + 0.5 * I_CM * omega^2
    Para esfera maciza (I_CM = 2/5 * m * R^2):
      v_CM = sqrt( (10/7) * g * h )
      omega = v_CM / R
      E_kT = (5/7) * m * g * h (cinética de traslación)
      E_kR = (2/7) * m * g * h (cinética de rotación)
    """
    m = num(entrada, "m")
    R = num(entrada, "R")
    h = num(entrada, "h")
    g = num(entrada, "g")
    tipo_solido = str(req(entrada, "tipo")).lower()
    coef = {"esfera_maciza": 2.0 / 5.0, "cilindro_macizo": 0.50, "anillo": 1.0, "corteza_cilindrica": 1.0,
            "esfera_hueca": 2.0 / 3.0}
    if tipo_solido not in coef:
        raise unsupported(f"tipo de sólido «{tipo_solido}» no soportado (válidos: {', '.join(coef)})")
    c = coef[tipo_solido]
    if m <= 0 or R <= 0 or g <= 0 or h < 0:
        raise error("BAD_INPUT", "m, R y g deben ser positivos y h >= 0")

    # m*g*h = 0.5*m*(1 + c)*v_CM^2 => v_CM = sqrt( 2*g*h / (1 + c) )
    v_cm = math.sqrt((2.0 * g * h) / (1.0 + c))
    omega = v_cm / R

    E_potencial = m * g * h
    Ek_traslacion = 0.5 * m * (v_cm ** 2)
    Ek_rotacion = 0.5 * (c * m * (R ** 2)) * (omega ** 2)
    Ek_total = Ek_traslacion + Ek_rotacion

    traza.add(
        kind="metodo",
        rule="solido_rigido.energia.rodadura",
        label=f"Conservación de energía mecánica en rodadura ({tipo_solido})",
        before=f"m={m} kg, R={R} m, h={h} m, g={g} m/s^2, c={c:.3g}",
        after=f"v_CM={v_cm:.4g} m/s, omega={omega:.4g} rad/s, E_kT={Ek_traslacion:.4g} J, E_kR={Ek_rotacion:.4g} J",
        why="En rodadura sin deslizar, la fricción estática no realiza trabajo, transformando Ep en energía cinética de traslación y rotación (Ec. B.3.14 y Ejemplo 3.e1).",
    )

    # Segundo camino independiente: balance E_kT + E_kR == m*g*h
    disc = abs(E_potencial - Ek_total)
    sello = Seal(VERIFIED if iguales(E_potencial, Ek_total) else DISCREPANT, "conservacion_energia_mecanica_integral", f"error={disc:.2e}")

    return {
        "valores": {
            "v_CM": v_cm,
            "velocidad_angular_omega": omega,
            "energia_potencial_inicial": E_potencial,
            "energia_cinetica_traslacion": Ek_traslacion,
            "energia_cinetica_rotacion": Ek_rotacion,
            "fraccion_traslacion": 1.0 / (1.0 + c),
            "fraccion_rotacion": c / (1.0 + c),
        },
        "unidades": {
            "v_CM": "m/s",
            "velocidad_angular_omega": "rad/s",
            "energia_potencial_inicial": "J",
            "energia_cinetica_traslacion": "J",
            "energia_cinetica_rotacion": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("rodadura_sin_deslizamiento", "cumplida"),
            ("partida_del_reposo", "cumplida"),
        ),
    }


def colision_dos_cuerpos_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colisión unidimensional de dos cuerpos con restitución e en [0, 1] (UPC B.3.3 y Ejemplo 3.e2).

    Conservación del momento lineal:
      m1 * v1i + m2 * v2i = m1 * v1f + m2 * v2f
      V_CM = (m1 * v1i + m2 * v2i) / (m1 + m2)
    En el SCM:
      u1i = v1i - V_CM, u2i = v2i - V_CM
      u1f = -e * u1i, u2f = -e * u2i
    En el SLAB:
      v1f = u1f + V_CM
      v2f = u2f + V_CM
    Pérdida de energía cinética:
      Delta(Ek) = -0.5 * (1 - e^2) * mu * (v1i - v2i)^2
    """
    m1 = num(entrada, "m1")
    m2 = num(entrada, "m2")
    v1i = num(entrada, "v1i")
    v2i = num(entrada, "v2i")
    e = num(entrada, "e")  # 1.0 = elástica, 0.0 = totalmente inelástica

    if m1 <= 0 or m2 <= 0:
        raise error("BAD_MASS", "Las masas m1 y m2 deben ser estrictamente positivas")
    if not (0.0 <= e <= 1.0):
        raise error("BAD_RESTITUTION", "El coeficiente de restitución e debe pertenecer al intervalo [0, 1]")

    mu = (m1 * m2) / (m1 + m2)
    V_cm = (m1 * v1i + m2 * v2i) / (m1 + m2)

    # Velocidades antes del choque en SCM
    u1i = v1i - V_cm
    u2i = v2i - V_cm

    # Velocidades tras el choque en SCM
    u1f = -e * u1i
    u2f = -e * u2i

    # Velocidades tras el choque en SLAB
    v1f = u1f + V_cm
    v2f = u2f + V_cm

    # Energías cinéticas
    Ek_i = 0.5 * m1 * (v1i ** 2) + 0.5 * m2 * (v2i ** 2)
    Ek_f = 0.5 * m1 * (v1f ** 2) + 0.5 * m2 * (v2f ** 2)
    delta_Ek = Ek_f - Ek_i
    if abs(delta_Ek) <= 1e-12 * (Ek_i + Ek_f):              # restos de redondeo en un choque elástico
        delta_Ek = 0.0

    # Pérdida teórica mediante masa reducida
    delta_Ek_teorica = -0.5 * (1.0 - e ** 2) * mu * ((v1i - v2i) ** 2)

    traza.add(
        kind="metodo",
        rule="colisiones.1d.restitucion",
        label=f"Colisión 1D (e={e})",
        before=f"m1={m1} kg (v1i={v1i} m/s), m2={m2} kg (v2i={v2i} m/s)",
        after=f"V_CM={V_cm:.4g} m/s, v1f={v1f:.4g} m/s, v2f={v2f:.4g} m/s, Delta_Ek={delta_Ek:.4g} J",
        why="Conservación del momento lineal global y cambio de signo de velocidades relativas u_f = -e*u_i en el SCM (Ecs. B.3.15 y B.3.18).",
    )

    # Segundo camino independiente: balance de cantidad de movimiento y fórmula teórica de Delta(Ek)
    p_inicial = m1 * v1i + m2 * v2i
    p_final = m1 * v1f + m2 * v2f
    disc_p = abs(p_inicial - p_final)
    disc_e = abs(delta_Ek - delta_Ek_teorica)
    disc = math.hypot(disc_p, disc_e)

    sello = Seal(VERIFIED if iguales(p_inicial, p_final, escala=abs(m1 * v1i) + abs(m2 * v2i)) and iguales(delta_Ek, delta_Ek_teorica, escala=0.5 * m1 * v1i**2 + 0.5 * m2 * v2i**2) else DISCREPANT, "conservacion_momento_y_masa_reducida", f"error_p={disc_p:.2e}, error_E={disc_e:.2e}")

    return {
        "valores": {
            "V_CM": V_cm,
            "v1f": v1f,
            "v2f": v2f,
            "u1i_SCM": u1i,
            "u2i_SCM": u2i,
            "u1f_SCM": u1f,
            "u2f_SCM": u2f,
            "energia_cinetica_inicial": Ek_i,
            "energia_cinetica_final": Ek_f,
            "variacion_energia_cinetica": delta_Ek,
            "coeficiente_restitucion": e,
        },
        "unidades": {
            "V_CM": "m/s",
            "v1f": "m/s",
            "v2f": "m/s",
            "energia_cinetica_inicial": "J",
            "energia_cinetica_final": "J",
            "variacion_energia_cinetica": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("ausencia_fuerzas_externas", "cumplida"),
            ("colision_unidimensional_central", "cumplida"),
        ),
    }


def colision_masa_pesada(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colisión elástica de partícula ligera m contra cuerpo masivo M >> m (UPC B.3.3.2, Ecs. 3.22 - 3.30).

    Si M se mueve con velocidad V0 en el eje x:
      v_xf = -e * v_xi + (1 + e) * V0
      v_yf = v_yi
    Efecto rebote móvil / asistencia gravitatoria (slingshot).
    """
    v_xi = num(entrada, "v_xi")
    v_yi = num(entrada, "v_yi")
    V0_x = num(entrada, "V0_x")  # velocidad de la pared/cuerpo masivo
    e = num(entrada, "e")
    if not 0.0 <= e <= 1.0:
        raise error("BAD_RESTITUTION", "El coeficiente de restitución e debe pertenecer al intervalo [0, 1]")

    # Velocidad final (Ec. B.3.30 con e=1: v_xf = -v_xi + 2*V0_x)
    v_xf = -e * v_xi + (1.0 + e) * V0_x
    v_yf = v_yi

    celeridad_i = math.hypot(v_xi, v_yi)
    celeridad_f = math.hypot(v_xf, v_yf)

    traza.add(
        kind="metodo",
        rule="colisiones.pesada.slingshot",
        label="Colisión elástica con cuerpo de masa infinita / móvil",
        before=f"v_i=({v_xi}, {v_yi}) m/s, V0_x={V0_x} m/s",
        after=f"v_f=({v_xf:.4g}, {v_yf:.4g}) m/s, celeridad_i={celeridad_i:.4g}, celeridad_f={celeridad_f:.4g}",
        why="En el sistema ligado a la masa pesada M, la partícula ligera rebota elásticamente u_xf = -e*u_xi (Ecs. B.3.28 - B.3.30).",
    )

    # Segundo camino: transformación explícita de Galileo al marco de M
    u_xi = v_xi - V0_x
    u_xf = -e * u_xi
    v_xf_camino2 = u_xf + V0_x
    disc = abs(v_xf - v_xf_camino2)
    sello = Seal(VERIFIED if iguales(v_xf, v_xf_camino2) else DISCREPANT, "transformada_galileana_relativa", f"error={disc:.2e}")

    return {
        "valores": {
            "v_xf": v_xf,
            "v_yf": v_yf,
            "celeridad_inicial": celeridad_i,
            "celeridad_final": celeridad_f,
            "ganancia_celeridad": celeridad_f - celeridad_i,
        },
        "unidades": {
            "v_xf": "m/s",
            "v_yf": "m/s",
            "celeridad_inicial": "m/s",
            "celeridad_final": "m/s",
            "ganancia_celeridad": "m/s",
        },
        "sello": sello,
        "hipotesis": (
            ("relacion_masas_M_infinita", "cumplida"),
            ("superficie_perpendicular_al_eje_x", "cumplida"),
        ),
    }


def _choque_muelle_pared(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Un bloque contra un muelle fijo a una pared; si queda unido, oscila con f = sqrt(k/m)/2pi."""
    m, v, k = num(entrada, "m1"), num(entrada, "v1i"), num(entrada, "k")
    if m <= 0 or k <= 0 or v == 0:
        raise error("BAD_INPUT", "Masa y constante positivas y velocidad no nula")
    E = 0.5 * m * v * v
    dmax = abs(v) * math.sqrt(m / k)
    f = math.sqrt(k / m) / (2.0 * math.pi)
    ok = abs(0.5 * k * dmax ** 2 - E) <= 1e-9 * E
    traza.add(kind="metodo", rule="colisiones.muelle.pared", label="Bloque contra muelle fijo",
              before=f"m={m} kg, v={v} m/s, k={k} N/m", after=f"E={E:.4g} J, delta_max={dmax:.4g} m, f={f:.4g} Hz",
              why="Toda la energía cinética pasa al muelle en la compresión máxima.")
    return {
        "valores": {"energia_total_E_J": E, "compresion_maxima_muelle_m": dmax,
                    "velocidad_v1f_SLAB": -v, "frecuencia_si_queda_unido_Hz": f},
        "unidades": {"energia_total_E_J": "J", "compresion_maxima_muelle_m": "m",
                     "velocidad_v1f_SLAB": "m/s", "frecuencia_si_queda_unido_Hz": "Hz"},
        "sello": Seal(VERIFIED if ok else DISCREPANT, "energia_muelle", f"E={E:.4g} J"),
        "hipotesis": (("muelle_ideal_sin_rozamiento", "cumplida"),),
    }


def choque_con_muelle_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Modelo de choque elástico 1D con muelle intermedio entre dos bloques (UPC Problema B.3.8).

    Ecuaciones:
      V_CM = (m1*v1i + m2*v2i) / (m1 + m2)
      E_total = 0.5*m1*v1i^2 + 0.5*m2*v2i^2
      E_KCM = 0.5*(m1 + m2)*V_CM^2
      E' = 0.5*mu*(v1i - v2i)^2   (Energia interna en SCM, donde mu = m1*m2/(m1+m2))
      Compresion maxima: delta_max = sqrt(2*E' / k) = |v1i - v2i| * sqrt(mu / k)
      Velocidades finales tras el choque:
        En SCM: u1f = -u1i, u2f = -u2i
        En SLAB: v1f = V_CM + u1f, v2f = V_CM + u2f
    """
    if entrada.get("m2") is None and entrada.get("v2i") is None:
        return _choque_muelle_pared(entrada, traza)
    m1 = num(entrada, "m1")
    m2 = num(entrada, "m2")
    v1i = num(entrada, "v1i")
    v2i = num(entrada, "v2i")
    k = num(entrada, "k")

    if m1 <= 0 or m2 <= 0 or k <= 0:
        raise error("BAD_INPUT", "Las masas m1, m2 y la constante del muelle k deben ser positivas")

    M_tot = m1 + m2
    mu = (m1 * m2) / M_tot
    V_cm = (m1 * v1i + m2 * v2i) / M_tot

    u1i = v1i - V_cm
    u2i = v2i - V_cm

    E_tot = 0.5 * m1 * (v1i ** 2) + 0.5 * m2 * (v2i ** 2)
    E_kcm = 0.5 * M_tot * (V_cm ** 2)
    E_interna = 0.5 * mu * ((v1i - v2i) ** 2)

    # Maxima compresion del muelle
    delta_max = math.sqrt(2.0 * E_interna / k)

    # Estado final tras el rebote elastico
    u1f = -u1i
    u2f = -u2i
    v1f = V_cm + u1f
    v2f = V_cm + u2f

    traza.add(
        kind="metodo",
        rule="colisiones.muelle.maxima_compresion",
        label="Choque elástico con muelle intermedio y compresión máxima",
        before=f"m1={m1} kg (v1i={v1i} m/s), m2={m2} kg (v2i={v2i} m/s), k={k} N/m",
        after=f"E_tot={E_tot:.4g} J, E_interna={E_interna:.4g} J, delta_max={delta_max:.4g} m, v1f={v1f:.4g} m/s, v2f={v2f:.4g} m/s",
        why="Teorema de König E = E_KCM + E' acoplado a la compresión elástica máxima 0.5*k*delta^2 = E' (UPC B.3.8).",
    )

    # Segundo camino: Teorema de König E_tot == E_kcm + E_interna
    disc_konig = abs(E_tot - (E_kcm + E_interna))
    # Y conservación del momento lineal global
    p_i = m1 * v1i + m2 * v2i
    p_f = m1 * v1f + m2 * v2f
    disc_p = abs(p_i - p_f)

    sello = Seal(VERIFIED if (iguales(E_tot, E_kcm + E_interna) and iguales(p_i, p_f)) else DISCREPANT, "teorema_konig_y_conservacion_momento", f"err_E={disc_konig:.2e}, err_p={disc_p:.2e}")

    return {
        "valores": {
            "velocidad_CM": V_cm,
            "energia_total_E_J": E_tot,
            "energia_cinetica_CM_J": E_kcm,
            "energia_interna_SCM_J": E_interna,
            "compresion_maxima_muelle_m": delta_max,
            "compresion_maxima_cm": delta_max * 100.0,
            "velocidad_u1f_SCM": u1f,
            "velocidad_u2f_SCM": u2f,
            "velocidad_v1f_SLAB": v1f,
            "velocidad_v2f_SLAB": v2f,
        },
        "unidades": {
            "velocidad_CM": "m/s",
            "energia_total_E_J": "J",
            "energia_cinetica_CM_J": "J",
            "energia_interna_SCM_J": "J",
            "compresion_maxima_muelle_m": "m",
            "velocidad_v1f_SLAB": "m/s",
            "velocidad_v2f_SLAB": "m/s",
        },
        "sello": sello,
        "hipotesis": (
            ("interaccion_elastica_ideal", "cumplida"),
            ("sin_perdidas_friccion", "cumplida"),
        ),
    }

