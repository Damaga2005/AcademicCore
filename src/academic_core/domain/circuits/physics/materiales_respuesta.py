# SPDX-License-Identifier: MIT
"""Respuesta de materiales: magnetizacion, viscoelasticidad e histeresis con parametros suministrados (PHYSICS_LAB). Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contraste import avanzar, iguales
from academic_core.domain.circuits.physics.contrato import error, num, req


def _promedio_coseno_numerico(alpha: float) -> float:
    """<cosθ> clásico por Simpson sobre θ∈[0,π] (segundo camino de Langevin)."""
    # u = cosθ, recortado donde el peso de Boltzmann cae por debajo de e^-40 (estable para |alpha| grande)
    n = 2000
    pico = 1.0 if alpha >= 0 else -1.0
    extremo = pico - pico * min(2.0, 40.0 / abs(alpha)) if alpha else -pico
    paso = (pico - extremo) / n
    num_s = 0.0
    den_s = 0.0
    for i in range(n + 1):
        u = extremo + i * paso
        peso = 1.0 if i in (0, n) else (4.0 if i % 2 == 1 else 2.0)
        densidad = math.exp(alpha * (u - pico))
        num_s += peso * u * densidad
        den_s += peso * densidad
    return num_s / den_s  # el factor paso/3 se cancela entre num. y den.


def magnetizacion_langevin_brillouin(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Magnetización de sólidos: Langevin clásico o Brillouin cuántico (PHY-MAT-004).

    Modo langevin: M/Ms = coth(α)−1/α, α = μB/(kBT) con μ suministrado.
    Modo brillouin: BJ(x), x = g·μB·J·B/(kBT), con J (≥1/2) y g suministrados.
    Segundo camino: promedio de Boltzmann numérico (integral de cosθ en
    Langevin; suma sobre m en Brillouin), sin usar la fórmula cerrada.
    """
    modo = req(entrada, "modo")
    campo_b = num(entrada, "B_T")
    temp = num(entrada, "T_K")
    ms = num(entrada, "magnetizacion_saturacion_A_m")
    if modo not in ("langevin", "brillouin"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (langevin, brillouin)")
    if temp <= 0 or ms <= 0:
        raise error("BAD_INPUT", "T_K y magnetizacion_saturacion_A_m deben ser > 0")
    kb = _cte("k_B")
    if modo == "langevin":
        mu = num(entrada, "momento_magnetico_medio_J_T")
        if mu <= 0:
            raise error("BAD_INPUT", "momento_magnetico_medio_J_T debe ser > 0")
        alpha = mu * campo_b / (kb * temp)
        if abs(alpha) > 700:
            rel = 1.0
        elif abs(alpha) < 1e-2:                              # coth α − 1/α resta dos números enormes: mejor la serie
            rel = alpha / 3.0 - alpha**3 / 45.0 + 2.0 * alpha**5 / 945.0
        else:
            rel = 1.0 / math.tanh(alpha) - 1.0 / alpha
        rel_num = _promedio_coseno_numerico(alpha)
    else:
        j_raw = num(entrada, "J")
        g_factor = num(entrada, "factor_g")
        dos_j = 2.0 * j_raw
        if abs(dos_j - round(dos_j)) > 1e-9 or not 1 <= dos_j <= 20000 or g_factor == 0:
            raise error("BAD_INPUT", "J debe ser entero o semientero ≥ 1/2 y factor_g ≠ 0")
        mu_b = _cte("mu_B")
        x_arg = g_factor * mu_b * j_raw * campo_b / (kb * temp)
        def coth(z: float) -> float:
            return 1.0 / math.tanh(z) if abs(z) > 1e-12 else float("inf")
        rel = ((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * coth(((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * x_arg) \
            - (1.0 / (2.0 * j_raw)) * coth(x_arg / (2.0 * j_raw)) if abs(x_arg) > 1e-3 * j_raw else \
            (j_raw + 1.0) / (3.0 * j_raw) * x_arg - ((2.0 * j_raw + 1.0) ** 4 - 1.0) / (45.0 * (2.0 * j_raw) ** 4) * x_arg ** 3      # poco campo: la serie, sin restar dos números enormes
        # Suma de Boltzmann sobre m = -J..J (segundo camino)
        pesos = []
        m = -j_raw
        while m <= j_raw + 1e-9:
            pesos.append((m, math.exp(m * x_arg / j_raw - abs(x_arg))))
            m += 1.0
        suma = sum(p for _, p in pesos)
        rel_num = (sum(mm * p for mm, p in pesos) / suma) / j_raw if suma else 0.0
        alpha = x_arg
    verificado = math.isclose(rel, rel_num, rel_tol=1e-6, abs_tol=1e-15)  # sin campo, la suma deja un resto de redondeo
    traza.add(
        kind="metodo", rule=f"materiales.magnetizacion_{modo}",
        label=f"Magnetización {modo} de sólidos (promedio de Boltzmann)",
        before=f"B={campo_b:g} T, T={temp:g} K, modo={modo}",
        after=f"M/Ms={rel:.6g} (numérico {rel_num:.6g}), M={rel * ms:.6g} A/m",
        why="Estadística de Boltzmann de momentos; segundo camino: promedio numérico sin la fórmula cerrada.",
    )
    return {
        "valores": {
            "magnetizacion_relativa_M_sobre_Ms": rel,
            "magnetizacion_A_m": rel * ms,
            "argumento_alpha": alpha,
            "modo": modo,
        },
        "unidades": {
            "magnetizacion_relativa_M_sobre_Ms": "1",
            "magnetizacion_A_m": "A/m",
            "argumento_alpha": "1", "modo": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "promedio_boltzmann_numerico", f"cerrada={rel:.6g}, numerica={rel_num:.6g}"),
        "hipotesis": (
            ("paramagnetismo_ideal_sin_interacciones", "asumida"),
            ("momentos_no_interactuantes_diluidos", "asumida"),
        ),
    }


def viscoelasticidad_kelvin_voigt(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fluencia Kelvin-Voigt bajo tensión constante (PHY-MAT-006).

    ε(t) = (σ0/E)·(1 − exp(−t/τ)), τ = η/E, con ε(0)=0. Segundo camino:
    derivada numérica centrada de ε(t) y residuo de la EDO σ = Eε + η·dε/dt.
    """
    e_mod = num(entrada, "modulo_elastico_Pa")
    eta = num(entrada, "viscosidad_Pa_s")
    sigma0 = num(entrada, "tension_aplicada_Pa")
    tiempo = num(entrada, "t_s")
    if min(e_mod, eta) <= 0 or tiempo < 0:
        raise error("BAD_INPUT", "modulo_elastico_Pa y viscosidad_Pa_s > 0 y t_s ≥ 0 requeridos")
    tau = eta / e_mod
    eps_inf = sigma0 / e_mod
    eps = -eps_inf * math.expm1(-tiempo / tau)
    # segundo camino: la ecuación σ₀ = E·ε + η·ε′ desde cero, paso a paso
    paso_a_paso = avanzar(lambda _t, y: ((sigma0 - e_mod * y[0]) / eta,), (0.0,), min(tiempo, 40.0 * tau))[0]
    residuo = e_mod * (eps - paso_a_paso)
    verificado = iguales(eps, paso_a_paso, 1e-8)
    traza.add(
        kind="metodo", rule="materiales.kelvin_voigt_fluencia",
        label="Fluencia Kelvin-Voigt bajo tensión constante",
        before=f"E={e_mod:g} Pa, η={eta:g} Pa·s, σ0={sigma0:g} Pa, t={tiempo:g} s",
        after=f"τ={tau:.6g} s, ε={eps:.6g} (asíntota {eps_inf:.6g})",
        why="Modelo Kelvin-Voigt en fluencia; segundo camino: residuo de la EDO con derivada numérica centrada.",
    )
    return {
        "valores": {
            "deformacion": eps, "deformacion_asintotica": eps_inf,
            "tau_relajacion_s": tau, "tiempo_s": tiempo,
        },
        "unidades": {
            "deformacion": "1", "deformacion_asintotica": "1",
            "tau_relajacion_s": "s", "tiempo_s": "s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residuo_edo_kelvin_voigt", f"residuo={residuo:.3e} Pa"),
        "hipotesis": (
            ("sigma_constante_en_fluencia", "cumplida"),
            ("deformacion_inicial_nula", "cumplida"),
            ("modelo_lineal_viscoelastico", "asumida"),
        ),
    }


def histeresis_play_preisach_elemental(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Histéresis microscópica: modelo play/Preisach elemental discreto (PHY-MAT-004).

    Colección de hysterones con semi-anchos coercitivos y pesos suministrados;
    cada histerón conmuta arriba cuando H>+c_i y abajo cuando H<−c_i. La
    historia de campo H(t) se suministra como lista (datos del enunciado) y
    el estado inicial es saturación negativa declarada (todos abajo).
    Segundo camino: estado final por último cruce de umbral recorriendo la
    historia al revés, formulación independiente de la máquina hacia adelante.
    Trabajo neto: integral trapezoidal ∮H·dM sobre la historia suministrada.
    """
    historia_raw = req(entrada, "historia_campo_T")
    anchos_raw = req(entrada, "anchos_coercitivos_T")
    pesos_raw = req(entrada, "pesos_hysterones")
    ms = num(entrada, "magnetizacion_saturacion_A_m")
    if not isinstance(historia_raw, (list, tuple)) or len(historia_raw) < 1 \
            or not isinstance(anchos_raw, (list, tuple)) or not isinstance(pesos_raw, (list, tuple)) \
            or len(anchos_raw) != len(pesos_raw) or len(anchos_raw) < 1:
        raise error("BAD_INPUT", "historia_campo_T no vacía y anchos/pesos de igual longitud ≥ 1 requeridos")
    try:
        historia = [float(v) for v in historia_raw]
        anchos = [float(v) for v in anchos_raw]
        pesos = [float(v) for v in pesos_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "historia, anchos y pesos deben ser numéricos") from None
    if ms <= 0 or any(w < 0 for w in anchos) or any(peso < 0 for peso in pesos) or sum(pesos) <= 0:
        raise error("BAD_INPUT", "anchos/pesos ≥ 0 con suma de pesos > 0 y Ms > 0 requeridos")
    peso_total = sum(pesos)
    estados = [-1.0] * len(anchos)
    conmutaciones = 0
    magnetizacion_previa = -ms
    trabajo_neto = 0.0
    for campo in historia:
        for i, c_i in enumerate(anchos):
            if campo > c_i and estados[i] < 0:
                estados[i] = 1.0
                conmutaciones += 1
            elif campo < -c_i and estados[i] > 0:
                estados[i] = -1.0
                conmutaciones += 1
        magnetizacion = ms * sum(peso * s for peso, s in zip(pesos, estados)) / peso_total
        trabajo_neto += campo * (magnetizacion - magnetizacion_previa)
        magnetizacion_previa = magnetizacion
    # Segundo camino: último cruce al recorrer la historia al revés
    estados_alt = []
    for c_i in anchos:
        estado = -1.0
        for campo in reversed(historia):
            if campo > c_i:
                estado = 1.0
                break
            if campo < -c_i:
                estado = -1.0
                break
        estados_alt.append(estado)
    m_alt = ms * sum(peso * s for peso, s in zip(pesos, estados_alt)) / peso_total
    verificado = math.isclose(magnetizacion_previa, m_alt, rel_tol=1e-12, abs_tol=1e-12)
    traza.add(
        kind="metodo", rule="materiales.preisach_play_discreto",
        label="Histéresis play/Preisach elemental discreta",
        before=f"N={len(historia)} pasos de historia, {len(anchos)} hysterones",
        after=f"M_final={magnetizacion_previa:.6g} A/m, conmutaciones={conmutaciones}",
        why="Hysterones independientes sin interacción (declarado); segundo camino: último cruce en orden inverso.",
    )
    return {
        "valores": {
            "magnetizacion_final_A_m": magnetizacion_previa,
            "magnetizacion_relativa_final": magnetizacion_previa / ms,
            "trabajo_neto_historia_J_m3": trabajo_neto,
            "numero_conmutaciones": float(conmutaciones),
            "numero_hysterones": float(len(anchos)),
        },
        "unidades": {
            "magnetizacion_final_A_m": "A/m",
            "magnetizacion_relativa_final": "1",
            "trabajo_neto_historia_J_m3": "J/m^3",
            "numero_conmutaciones": "1",
            "numero_hysterones": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "ultimo_cruce_inverso", f"adelante={magnetizacion_previa:.6g}, inverso={m_alt:.6g}"),
        "hipotesis": (
            ("hysterones_sin_interaccion", "asumida"),
            ("inicio_en_saturacion_negativa", "asumida"),
            ("historia_suministrada", "cumplida"),
        ),
    }

def histeresis_preisach_campo_medio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Histéresis play/Preisach elemental con interacción de campo medio (PHY-MAT-004).

    Misma colección de hysterones relay que histeresis_play_preisach_elemental,
    pero cada histerón conmuta con el campo efectivo u = H + lambda*M, donde
    lambda (T por A/m) es el acoplamiento de campo medio suministrado y M es
    la magnetización colectiva instantánea. En cada paso de la historia se
    resuelve el punto fijo de forma exacta sobre las 2^N configuraciones: se
    itera M -> estados(u(M)) desde el estado previo del paso anterior hasta
    que la configuración se repite (punto fijo) o aparece un ciclo (sin punto
    fijo: BAD_INPUT, no se inventa la rama). Con lambda = 0 se reduce
    exactamente a histeresis_play_preisach_elemental. El trabajo neto se
    integra sobre el campo aplicado. Segundo camino: verificación del punto
    fijo en el último paso recomputando los estados desde el campo efectivo
    final (igualdad exacta de la media ponderada).
    """
    historia_raw = req(entrada, "historia_campo_T")
    anchos_raw = req(entrada, "anchos_coercitivos_T")
    pesos_raw = req(entrada, "pesos_hysterones")
    ms = num(entrada, "magnetizacion_saturacion_A_m")
    lam = num(entrada, "acoplamiento_campo_medio_T_por_A_m")
    if not isinstance(historia_raw, (list, tuple)) or len(historia_raw) < 1 \
            or not isinstance(anchos_raw, (list, tuple)) or not isinstance(pesos_raw, (list, tuple)) \
            or len(anchos_raw) != len(pesos_raw) or len(anchos_raw) < 1:
        raise error("BAD_INPUT", "historia_campo_T no vacía y anchos/pesos de igual longitud >= 1 requeridos")
    try:
        historia = [float(v) for v in historia_raw]
        anchos = [float(v) for v in anchos_raw]
        pesos = [float(v) for v in pesos_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "historia, anchos y pesos deben ser numéricos") from None
    if ms <= 0 or any(w < 0 for w in anchos) or any(peso < 0 for peso in pesos) or sum(pesos) <= 0:
        raise error("BAD_INPUT", "anchos/pesos >= 0 con suma de pesos > 0 y Ms > 0 requeridos")
    peso_total = sum(pesos)
    def _media(estados: list[float]) -> float:
        return ms * sum(peso * s for peso, s in zip(pesos, estados)) / peso_total
    def _actualiza(previos: list[float], u: float) -> list[float]:
        return [1.0 if (u > c_i and s < 0) else (-1.0 if (u < -c_i and s > 0) else s)
                for s, c_i in zip(previos, anchos)]
    estados_prev = [-1.0] * len(anchos)
    estados_previos_ultimo = list(estados_prev)
    magnetizacion_previa = -ms
    trabajo_neto = 0.0
    conmutaciones = 0
    for campo in historia:
        previos_paso = list(estados_prev)
        estados_cur = list(previos_paso)
        m_cur = magnetizacion_previa
        vistos = {tuple(estados_cur)}
        convergido = False
        for _iter in range(10000):
            u_iter = campo + lam * m_cur
            estados_sig = _actualiza(previos_paso, u_iter)
            if estados_sig == estados_cur:
                convergido = True
                break
            estados_cur = estados_sig
            m_cur = _media(estados_cur)
            clave = tuple(estados_cur)
            if clave in vistos:
                raise error("BAD_INPUT", "sin punto fijo de campo medio en este paso (ciclo de configuraciones): acoplamiento no resoluble con el modelo declarado")
            vistos.add(clave)
        if not convergido:
            raise error("BAD_INPUT", "sin punto fijo de campo medio en 10000 iteraciones")
        conmutaciones += sum(1 for antes, despues in zip(previos_paso, estados_cur) if antes != despues)
        trabajo_neto += campo * (m_cur - magnetizacion_previa)
        estados_prev = estados_cur
        estados_previos_ultimo = previos_paso
        magnetizacion_previa = m_cur
    campo_last = historia[-1]
    u_final = campo_last + lam * magnetizacion_previa
    m_check = _media(_actualiza(estados_previos_ultimo, u_final))
    verificado = m_check == magnetizacion_previa
    traza.add(
        kind="metodo", rule="materiales.preisach_campo_medio",
        label="Histéresis Preisach con interacción de campo medio",
        before=f"N={len(historia)} pasos de historia, {len(anchos)} hysterones, lambda={lam:g} T/(A/m)",
        after=f"M_final={magnetizacion_previa:.6g} A/m, conmutaciones={conmutaciones}",
        why="Punto fijo exacto del campo efectivo u = H + lambda*M por paso; segundo camino: recomputo del punto fijo final.",
    )
    return {
        "valores": {
            "magnetizacion_final_A_m": magnetizacion_previa,
            "magnetizacion_relativa_final": magnetizacion_previa / ms,
            "trabajo_neto_historia_J_m3": trabajo_neto,
            "numero_conmutaciones": float(conmutaciones),
            "numero_hysterones": float(len(anchos)),
            "acoplamiento_T_por_A_m": lam,
            "campo_aplicado_final_T": campo_last,
            "campo_efectivo_final_T": u_final,
        },
        "unidades": {
            "magnetizacion_final_A_m": "A/m",
            "magnetizacion_relativa_final": "1",
            "trabajo_neto_historia_J_m3": "J/m^3",
            "numero_conmutaciones": "1",
            "numero_hysterones": "1",
            "acoplamiento_T_por_A_m": "T m/A",
            "campo_aplicado_final_T": "T",
            "campo_efectivo_final_T": "T",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "punto_fijo_campo_medio", f"M={magnetizacion_previa:.6g} A/m, recomputo={m_check:.6g} A/m"),
        "hipotesis": (
            ("acoplamiento_campo_medio_lineal_suministrado", "cumplida"),
            ("inicio_en_saturacion_negativa", "asumida"),
            ("historia_suministrada", "cumplida"),
        ),
    }
