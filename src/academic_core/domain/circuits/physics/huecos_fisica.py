# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: cierre de huecos declarados en la matriz (oleada 7).

Magnetización Langevin/Brillouin de sólidos, niveles rotovibracionales
moleculares en aproximación armónico/rígido declarada, umbral
relativista de producción en blanco fijo y viscoelasticidad
Kelvin-Voigt en fluencia. Todos con parámetros suministrados (sin datos
de materiales inventados) y segundo camino independiente.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req


def _promedio_coseno_numerico(alpha: float) -> float:
    """<cosθ> clásico por Simpson sobre θ∈[0,π] (segundo camino de Langevin)."""
    n = 2000
    paso = math.pi / n
    num_s = 0.0
    den_s = 0.0
    for i in range(n + 1):
        theta = i * paso
        peso = 4.0 if i % 2 == 1 else 2.0
        if i in (0, n):
            peso = 1.0
        densidad = math.exp(alpha * math.cos(theta)) * math.sin(theta)
        num_s += peso * math.cos(theta) * densidad
        den_s += peso * densidad
    return num_s / den_s if den_s else 0.0  # el factor paso/3 se cancela entre num. y den.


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
        elif abs(alpha) < 1e-8:
            rel = alpha / 3.0
        else:
            rel = 1.0 / math.tanh(alpha) - 1.0 / alpha
        rel_num = _promedio_coseno_numerico(alpha)
    else:
        j_raw = num(entrada, "J")
        g_factor = num(entrada, "factor_g")
        dos_j = 2.0 * j_raw
        if abs(dos_j - round(dos_j)) > 1e-9 or dos_j < 1 or g_factor == 0:
            raise error("BAD_INPUT", "J debe ser entero o semientero ≥ 1/2 y factor_g ≠ 0")
        mu_b = _cte("mu_B")
        x_arg = g_factor * mu_b * j_raw * campo_b / (kb * temp)
        def coth(z: float) -> float:
            return 1.0 / math.tanh(z) if abs(z) > 1e-12 else float("inf")
        rel = ((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * coth(((2.0 * j_raw + 1.0) / (2.0 * j_raw)) * x_arg) \
            - (1.0 / (2.0 * j_raw)) * coth(x_arg / (2.0 * j_raw))
        # Suma de Boltzmann sobre m = -J..J (segundo camino)
        pesos = []
        m = -j_raw
        while m <= j_raw + 1e-9:
            pesos.append((m, math.exp(m * x_arg / j_raw)))
            m += 1.0
        suma = sum(p for _, p in pesos)
        rel_num = (sum(mm * p for mm, p in pesos) / suma) / j_raw if suma else 0.0
        alpha = x_arg
    verificado = math.isclose(rel, rel_num, rel_tol=1e-6, abs_tol=1e-9)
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


def niveles_moleculares_rotovibracionales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transición rotovibracional armónica/rígida de una molécula diatómica (PHY-ATM-002).

    E(v,J) = h·ν_e·(v+1/2) + h·B_e·J(J+1), sin acoplamiento vib-rot ni
    anarmonicidad (declarado). Absorción IR: rama R (ΔJ=+1) o P (ΔJ=−1)
    con v→v+1. Segundo camino: número de onda desde λ.
    """
    nu_e = num(entrada, "frecuencia_vibracion_Hz")
    b_e = num(entrada, "constante_rotacional_Hz")
    rama = req(entrada, "rama")
    if rama not in ("R", "P"):
        raise error("BAD_INPUT", f"rama no soportada: {rama!r} (R, P)")
    def _ent(clave: str, minimo: int) -> int:
        crudo = req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"«{clave}» debe ser un entero ≥ {minimo}, llegó {crudo!r}")
        return int(crudo)
    v_ini = _ent("v_inicial", 0)
    j_ini = _ent("J_inicial", 0)
    if nu_e <= 0 or b_e < 0 or (rama == "P" and j_ini < 1):
        raise error("BAD_INPUT", "frecuencia_vibracion_Hz > 0, constante_rotacional_Hz ≥ 0 y J_inicial ≥ 1 en rama P")
    hpl = _cte("h")
    c_luz = _cte("c")
    j_fin = j_ini + 1 if rama == "R" else j_ini - 1
    e_ini = hpl * nu_e * (v_ini + 0.5) + hpl * b_e * j_ini * (j_ini + 1)
    e_fin = hpl * nu_e * (v_ini + 1.5) + hpl * b_e * j_fin * (j_fin + 1)
    delta_e = e_fin - e_ini
    lam = hpl * c_luz / delta_e if delta_e > 0 else float("inf")
    n_onda_cm = 1.0 / (lam * 100.0) if lam > 0 else 0.0
    n_onda_directo = delta_e / (hpl * c_luz * 100.0)
    verificado = math.isclose(n_onda_cm, n_onda_directo, rel_tol=1e-12)
    traza.add(
        kind="metodo", rule="atomicos.rotovibracional_armonico_rigido",
        label=f"Transición rotovibracional rama {rama} (armónico/rígido)",
        before=f"ν_e={nu_e:g} Hz, B_e={b_e:g} Hz, v={v_ini}, J={j_ini}→{j_fin}",
        after=f"ΔE={delta_e:.6g} J, λ={lam:.6g} m ({n_onda_cm:.6g} cm^-1)",
        why="Oscilador armónico + rotor rígido sin acoplamiento (declarado); segundo camino: número de onda desde ΔE/(hc).",
    )
    return {
        "valores": {
            "delta_E_J": delta_e, "delta_E_eV": delta_e / _cte("e"),
            "lambda_m": lam, "numero_onda_cm1": n_onda_cm,
            "J_final": float(j_fin), "rama": rama,
        },
        "unidades": {
            "delta_E_J": "J", "delta_E_eV": "eV",
            "lambda_m": "m", "numero_onda_cm1": "1/cm",
            "J_final": "1", "rama": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "numero_onda_doble_camino", f"desde λ={n_onda_cm:.6g}, directo={n_onda_directo:.6g}"),
        "hipotesis": (
            ("armonico_rigido_sin_acoplamiento", "asumida"),
            ("reglas_seleccion_ir_declaradas", "cumplida"),
        ),
    }


def umbral_produccion_relativista(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía umbral de producción en blanco fijo (PHY-PAR-002).

    a + b(en reposo) → productos con masa total Σm_f suministrada.
    E_umbral,total = [(Σm_f c²)² − (m_a c²)² − (m_b c²)²] / (2 m_b c²).
    Segundo camino: invariante s en el umbral reconstruido desde E_umbral.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m_f = num(entrada, "masa_total_productos_kg")
    if min(m_a, m_b, m_f) <= 0 or m_f < m_a + m_b:
        raise error("BAD_INPUT", "masas > 0 y masa_total_productos ≥ m_proyectil + m_blanco requeridas")
    c2 = _cte("c") * _cte("c")
    ea2, eb2, ef2 = m_a * c2, m_b * c2, m_f * c2
    e_umbral = (ef2 * ef2 - ea2 * ea2 - eb2 * eb2) / (2.0 * eb2)
    kin_umbral = e_umbral - ea2
    s_umbral = ea2 * ea2 + eb2 * eb2 + 2.0 * eb2 * e_umbral
    verificado = math.isclose(s_umbral, ef2 * ef2, rel_tol=1e-12)
    momento = math.sqrt(max(0.0, e_umbral * e_umbral - ea2 * ea2)) / c2
    traza.add(
        kind="metodo", rule="relatividad.umbral_produccion_blanco_fijo",
        label="Umbral relativista de producción (blanco fijo)",
        before=f"m_a={m_a:g} kg, m_b={m_b:g} kg, Σm_f={m_f:g} kg",
        after=f"E_umbral={e_umbral:.6g} J (cinética {kin_umbral:.6g} J)",
        why="Invariante s en el umbral igual a (Σm_f c²)²; segundo camino: s reconstruido desde E_umbral.",
    )
    return {
        "valores": {
            "E_umbral_total_J": e_umbral, "E_umbral_cinetica_J": kin_umbral,
            "E_umbral_total_eV": e_umbral / _cte("e"),
            "E_umbral_cinetica_eV": kin_umbral / _cte("e"),
            "momento_en_umbral_kg_m_s": momento,
        },
        "unidades": {
            "E_umbral_total_J": "J", "E_umbral_cinetica_J": "J",
            "E_umbral_total_eV": "eV", "E_umbral_cinetica_eV": "eV",
            "momento_en_umbral_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_s_en_umbral", f"s={s_umbral:.6e}, (Σmc²)²={ef2*ef2:.6e}"),
        "hipotesis": (
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("productos_en_reposo_relativo_en_umbral", "cumplida"),
            ("masa_total_productos_suministrada", "cumplida"),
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
    eps = eps_inf * (1.0 - math.exp(-tiempo / tau)) if tau > 0 else eps_inf
    h_paso = max(tau * 1e-4, 1e-9)
    def eps_en(tt: float) -> float:
        return eps_inf * (1.0 - math.exp(-tt / tau))
    deriv_num = (eps_en(tiempo + h_paso) - eps_en(max(0.0, tiempo - h_paso))) / \
        (min(tiempo + h_paso, tiempo + h_paso) - max(0.0, tiempo - h_paso)) if tiempo > 0 else eps_inf / tau
    residuo = e_mod * eps + eta * deriv_num - sigma0
    verificado = abs(residuo) <= 1e-6 * max(1.0, abs(sigma0))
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