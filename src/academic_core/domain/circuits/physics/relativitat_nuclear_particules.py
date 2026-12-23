# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Física Relativista, Cuántica, Nuclear y de Partículas.

Implementa los motores parametrizables:
1. `calculadora_fisica_relativista_especial`:
   - Factor de Lorentz: gamma = 1 / sqrt(1 - (v/c)^2).
   - Dilatación del tiempo propio: Delta_t = gamma * Delta_t0.
   - Contracción de la longitud propia: L = L0 / gamma.
   - Masa relativista y momento lineal: m = gamma * m0, p = gamma * m0 * v.
   - Energía en reposo E0 = m0 * c^2, energía total E = gamma * m0 * c^2.
   - Energía cinética relativista: Ek = (gamma - 1) * m0 * c^2.
   - Relación relativista momento-energía: E^2 = (p*c)^2 + (m0*c^2)^2.
2. `calculadora_fisica_nuclear_i_particules`:
   - Modelo atómico de Bohr y espectros: radios rn = n^2 * a0, niveles En = -13.6 eV / n^2,
     fórmula de Rydberg 1/lambda = R_H * (1/n1^2 - 1/n2^2), series espectrales.
   - Hipótesis de De Broglie lambda = h/p = h / sqrt(2*m*q*V) e incertidumbre de Heisenberg.
   - Estructura nuclear y defecto de masa: Delta_m = (Z*mp + N*mn) - M_nucleo,
     energía de enlace nuclear Eb = Delta_m * c^2, energía de enlace por nucleón Eb / A.
   - Ley de desintegración radiactiva: N(t) = N0 * exp(-lambda*t), actividad A(t) = lambda * N(t),
     periodo de semidesintegración T_1/2 = ln(2) / lambda, vida media tau = 1 / lambda.
   - Reacciones nucleares: balance de masa y energía liberada Q = Delta_m * c^2 (fisión y fusión).
   - Física de partículas y Modelo Estándar: quarks (u, d, c, s, t, b), leptones (e, mu, tau, neutrinos),
     bosones mediadores (gamma, g, W, Z, H), bariones (qqq), mesones (qq_bar), y leyes de conservación.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics.contraste import contraste
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
)

# Constantes físicas universales (CODATA / SI)
from academic_core.domain.circuits.physics.constantes import valor as _cte
C_LIGHT = _cte("c")           # m / s
H_PLANCK = _cte("h")       # J * s
H_BAR = _cte("hbar")         # J * s
Q_E = 1.602176634e-19           # C (1 eV en Joules)
U_MASS_KG = 1.66053906660e-27   # kg (1 uma)
U_MASS_MEV = _cte("u_mev")       # MeV / c^2
M_ELECTRON_KG = 9.1093837015e-31 # kg
M_PROTON_KG = 1.67262192369e-27  # kg (~1.007276 u)
M_NEUTRON_KG = 1.67492749804e-27 # kg (~1.008665 u)
M_PROTON_U = 1.007276466621     # u
M_NEUTRON_U = 1.00866491595     # u
RYDBERG_CONST = _cte("rydberg") # m^-1
BOHR_RADIUS_A0 = 5.29177210903e-11 # m


def calculadora_fisica_relativista_especial(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para cinemática y dinámica de la Relatividad Especial de Einstein."""
    m0 = num(entrada, "masa_en_reposo_kg", "m0")

    if m0 < 0:
        raise error("BAD_INPUT", "La masa en reposo debe ser no negativa")

    # Obtención de la velocidad v o del parámetro beta = v/c:
    if "beta" in entrada:
        beta = float(entrada["beta"])
        v = beta * C_LIGHT
    elif "velocidad_m_s" in entrada or "v" in entrada:
        v = num(entrada, "velocidad_m_s", "v")
        beta = v / C_LIGHT
    elif "factor_gamma" in entrada:
        gamma_in = float(entrada["factor_gamma"])
        if gamma_in < 1.0:
            raise error("BAD_INPUT", "El factor gamma debe ser >= 1")
        beta = math.sqrt(1.0 - (1.0 / (gamma_in**2)))
        v = beta * C_LIGHT
    elif entrada.get("energia_cinetica_J") is not None or entrada.get("energia_cinetica_eV") is not None:
        if entrada.get("energia_cinetica_J") is not None:
            Ek_in = num(entrada, "energia_cinetica_J")
        else:
            Ek_in = num(entrada, "energia_cinetica_eV") * Q_E
        E0 = m0 * (C_LIGHT**2)
        if E0 <= 0:
            raise error("BAD_INPUT", "con energía cinética hace falta una masa en reposo positiva")
        if Ek_in < 0:
            raise error("BAD_INPUT", "la energía cinética no puede ser negativa")
        gamma_in = 1.0 + (Ek_in / E0)
        beta = math.sqrt(1.0 - (1.0 / (gamma_in**2)))
        v = beta * C_LIGHT
    else:
        raise falta("beta", "velocidad_m_s", "factor_gamma", "energia_cinetica_J", "energia_cinetica_eV")

    if abs(beta) >= 1.0:
        raise error("PHYSICAL_LIMIT", "Una partícula con masa en reposo no puede alcanzar o superar la velocidad de la luz c")

    # 1. Factor de Lorentz:
    gamma = 1.0 / math.sqrt(1.0 - beta**2)

    # 2. Dilatación del tiempo propio: Delta_t = gamma * Delta_t0
    # (el tiempo y la longitud propios solo añaden su resultado: antes 1 µs y 100 m por defecto)
    t0 = num(entrada, "tiempo_propio_s", "t0") if _hay(entrada, "tiempo_propio_s", "t0") else None
    t_dilatado = gamma * t0 if t0 is not None else None

    # 3. Contracción de la longitud propia: L = L0 / gamma
    L0 = num(entrada, "longitud_propia_m", "L0") if _hay(entrada, "longitud_propia_m", "L0") else None
    L_contraida = L0 / gamma if L0 is not None else None

    # 4. Masa relativista y momento lineal relativista:
    m_relativista = gamma * m0
    p_relativista = gamma * m0 * v

    # 5. Energías relativistas:
    # E0 = m0 * c^2
    # E_total = gamma * m0 * c^2
    # E_cinetica = (gamma - 1) * m0 * c^2
    E0_J = m0 * (C_LIGHT**2)
    E_total_J = gamma * E0_J
    E_cinetica_J = E0_J * (gamma * beta) ** 2 / (gamma + 1.0)  # = (gamma-1)E0 sin cancelación a baja velocidad

    E0_eV = E0_J / Q_E
    E0_MeV = E0_eV / 1.0e6
    E_total_MeV = (E_total_J / Q_E) / 1.0e6
    E_cinetica_MeV = (E_cinetica_J / Q_E) / 1.0e6

    # 6. Aproximación clásica no relativista de energía cinética: Ek_clásica = (1/2)*m0*v^2
    Ek_clasica_J = 0.5 * m0 * (v**2)

    # Doble vía de verificación:
    # Relación relativista invariante estricta: E^2 == (p*c)^2 + (m0*c^2)^2
    lhs_E2 = E_total_J**2
    rhs_E2 = ((p_relativista * C_LIGHT)**2) + (E0_J**2)
    diff_rel = abs(lhs_E2 - rhs_E2) / lhs_E2 if lhs_E2 > 0 else 0.0

    verificado = diff_rel < 1e-5
    sello = Seal(VERIFIED if verificado else DISCREPANT, "relatividad.lorentz_invariante", f"gamma={gamma:.3f}, beta={beta:.3f}, Ek={E_cinetica_MeV:.2f} MeV")

    traza.add(
        kind="metodo",
        rule="relatividad.lorentz_einstein",
        label=f"Relatividad Especial de Einstein (v={beta:.3f} c)",
        before=f"m0={m0:.2e} kg, v={v:.2e} m/s, beta={beta:.4f}",
        after=f"gamma={gamma:.4f}"
        + (f", Delta_t={t_dilatado*1e6:.2f} µs" if t_dilatado is not None else "")
        + (f", L={L_contraida:.2f} m" if L_contraida is not None else "")
        + f", Ek={E_cinetica_MeV:.3f} MeV",
        why="Invarianza de la velocidad de la luz en todos los sistemas inerciales y cuadrivector momento-energía.",
    )

    return {
        "valores": {
            "velocidad_m_s": v,
            "velocidad_fraccion_c_beta": beta,
            "factor_lorentz_gamma": gamma,
            **({"tiempo_propio_s": t0, "tiempo_dilatado_s": t_dilatado} if t0 is not None else {}),
            **({"longitud_propia_m": L0, "longitud_contraida_m": L_contraida} if L0 is not None else {}),
            "masa_en_reposo_kg": m0,
            "masa_relativista_kg": m_relativista,
            "momento_lineal_relativista_kg_m_s": p_relativista,
            "momento_lineal_p_kg_m_s": p_relativista,
            "energia_en_reposo_J": E0_J,
            "energia_reposo_E0_J": E0_J,
            "energia_en_reposo_MeV": E0_MeV,
            "energia_total_J": E_total_J,
            "energia_total_E_J": E_total_J,
            "energia_total_MeV": E_total_MeV,
            "energia_cinetica_relativista_J": E_cinetica_J,
            "energia_cinetica_Ek_J": E_cinetica_J,
            "energia_cinetica_relativista_MeV": E_cinetica_MeV,
            "energia_cinetica_clasica_J": Ek_clasica_J,
            "error_relativo_formula_clasica": abs(E_cinetica_J - Ek_clasica_J) / E_cinetica_J if E_cinetica_J > 0 else 0.0,
        },
        "unidades": {
            "velocidad_m_s": "m/s",
            "tiempo_dilatado_s": "s",
            "longitud_contraida_m": "m",
            "energia_en_reposo_MeV": "MeV",
            "energia_total_MeV": "MeV",
            "energia_cinetica_relativista_MeV": "MeV",
        },
        "sello": sello,
        "hipotesis": (("sistema_inercial", "cumplida"), ("velocidad_de_la_luz_invariante", "cumplida")),
    }


MODOS_NUCLEAR = ("bohr", "cuantica_bohr", "espectros", "de_broglie", "bohr_atomo", "defecto_masa", "energia_enlace",
                 "nuclear_estructura", "reaccion_nuclear", "fision", "fusion", "desintegracion_alfa", "particulas",
                 "modelo_estandar", "quarks", "radiactividad", "desintegracion", "decaimiento")


def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


CARGA_QUARK = {"u": 2.0 / 3.0, "d": -1.0 / 3.0, "s": -1.0 / 3.0, "c": 2.0 / 3.0, "b": -1.0 / 3.0, "t": 2.0 / 3.0,
               "anti_u": -2.0 / 3.0, "anti_d": 1.0 / 3.0, "anti_s": 1.0 / 3.0}
#: números cuánticos (Q, B, L_e, L_mu, extrañeza S; los que faltan valen 0 por definición, no por defecto)
CATALOGO_PARTICULAS: dict[str, dict[str, Any]] = {
    "e-": {"Q": -1.0, "L_e": 1}, "e+": {"Q": 1.0, "L_e": -1},
    "nu_e": {"Q": 0.0, "L_e": 1}, "anti_nu_e": {"Q": 0.0, "L_e": -1},
    "mu-": {"Q": -1.0, "L_mu": 1}, "mu+": {"Q": 1.0, "L_mu": -1},
    "nu_mu": {"Q": 0.0, "L_mu": 1}, "anti_nu_mu": {"Q": 0.0, "L_mu": -1},
    "foton": {"Q": 0.0},
    "proton": {"Q": 1.0, "B": 1.0, "quarks": ("u", "u", "d")},
    "neutron": {"Q": 0.0, "B": 1.0, "quarks": ("u", "d", "d")},
    "pion+": {"Q": 1.0, "B": 0.0, "quarks": ("u", "anti_d")},
    "pion-": {"Q": -1.0, "B": 0.0, "quarks": ("anti_u", "d")},
    "pion0": {"Q": 0.0, "B": 0.0},  # superposición uū/dd̄: sin un par de quarks único
    "antiproton": {"Q": -1.0, "B": -1.0, "quarks": ("anti_u", "anti_u", "anti_d")},
    "kaon+": {"Q": 1.0, "B": 0.0, "S": 1.0, "quarks": ("u", "anti_s")},
    "kaon-": {"Q": -1.0, "B": 0.0, "S": -1.0, "quarks": ("anti_u", "s")},
}
PROCESOS_PARTICULAS = {
    "desintegracion_beta_menos": (("neutron",), ("proton", "e-", "anti_nu_e")),
    "desintegracion_beta_mas": (("proton",), ("neutron", "e+", "nu_e")),
    "desintegracion_muon": (("mu-",), ("e-", "anti_nu_e", "nu_mu")),
    "desintegracion_pion_mas": (("pion+",), ("mu+", "nu_mu")),
}


def calculadora_fisica_nuclear_i_particules(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para física cuántica (Bohr/De Broglie), física nuclear y partículas fundamentales."""
    modo = str(req(entrada, "modo")).lower()
    if modo not in MODOS_NUCLEAR:
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    # -----------------------------------------------------------------------
    # MODO 1: MODELO ATÓMICO DE BOHR, RYDBERG Y DE BROGLIE
    # -----------------------------------------------------------------------
    if modo in ("bohr", "cuantica_bohr", "espectros", "de_broglie", "bohr_atomo"):
        n_a = int(req(entrada, "n1", "n_final", "nivel_inferior"))
        n_b = int(req(entrada, "n2", "n_inicial", "nivel_superior"))
        n1 = min(n_a, n_b)
        n2 = max(n_a, n_b)

        if n1 <= 0 or n2 <= n1:
            raise error("BAD_INPUT", "Los niveles cuánticos deben ser enteros positivos con n2 > n1")

        # Radios de órbitas de Bohr: rn = n^2 * a0
        r_n1 = (n1**2) * BOHR_RADIUS_A0
        r_n2 = (n2**2) * BOHR_RADIUS_A0

        # Energías de los niveles: En = -13.6 eV / n^2
        E_n1_eV = -13.605693 / (n1**2)
        E_n2_eV = -13.605693 / (n2**2)
        delta_E_eV = abs(E_n2_eV - E_n1_eV)
        delta_E_J = delta_E_eV * Q_E

        # Fórmula de Rydberg: 1/lambda = R_H * (1/n1^2 - 1/n2^2)
        inv_lambda = RYDBERG_CONST * ((1.0 / (n1**2)) - (1.0 / (n2**2)))
        lambda_foton_m = 1.0 / inv_lambda if inv_lambda > 0 else float("inf")
        frecuencia_foton_hz = C_LIGHT / lambda_foton_m

        # Nombre de la serie espectral según n1:
        series_map = {1: "Lyman (Ultravioleta)", 2: "Balmer (Visible)", 3: "Paschen (Infrarrojo)", 4: "Brackett", 5: "Pfund"}
        serie_nombre = series_map[n1] if n1 in series_map else f"Serie n1={n1}"  # noqa: SIM401 (sin .get con valor)

        # Hipótesis de De Broglie para partícula si se proporciona velocidad o voltaje acelerador:
        de_broglie_info = None
        if "particula_m_kg" in entrada and ("particula_v_m_s" in entrada or "particula_V_acelerador" in entrada):
            m_p = float(entrada["particula_m_kg"])
            if "particula_V_acelerador" in entrada:
                V_acel = float(entrada["particula_V_acelerador"])
                q_p = num(entrada, "particula_q_C")
                p_p = math.sqrt(2.0 * m_p * abs(q_p * V_acel))  # módulo: el electrón tiene q < 0
            else:
                v_p = float(entrada["particula_v_m_s"])
                p_p = m_p * v_p
            lambda_db = H_PLANCK / p_p if p_p > 0 else float("inf")
            de_broglie_info = {
                "momento_p_kg_m_s": p_p,
                "lambda_de_broglie_m": lambda_db,
                "lambda_de_broglie_nm": lambda_db * 1e9,
            }

        # Doble vía de verificación: Delta_E == h * c / lambda
        delta_E_recalc = (H_PLANCK * C_LIGHT) / lambda_foton_m
        verificado = math.isclose(delta_E_J, delta_E_recalc, rel_tol=1e-4)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "cuantica.bohr_rydberg", f"lambda={lambda_foton_m*1e9:.2f} nm, {serie_nombre}")

        traza.add(
            kind="metodo",
            rule="cuantica.bohr_transicion",
            label=f"Transición Cuántica de Bohr ({n2} -> {n1}, {serie_nombre})",
            before=f"n1={n1}, n2={n2}, r1={r_n1*1e10:.2f} Å, r2={r_n2*1e10:.2f} Å",
            after=f"Delta_E={delta_E_eV:.3f} eV, lambda={lambda_foton_m*1e9:.2f} nm, f={frecuencia_foton_hz:.2e} Hz",
            why="Cuantización del momento angular orbital y postulado cuántico de Bohr.",
        )

        res_val: dict[str, Any] = {
            "modo": "bohr_espectros",
            "nivel_inferior_n1": n1,
            "nivel_superior_n2": n2,
            "serie_espectral": serie_nombre,
            "radio_orbita_n1_m": r_n1,
            "radio_orbita_n2_m": r_n2,
            "energia_nivel_n1_eV": E_n1_eV,
            "energia_nivel_n2_eV": E_n2_eV,
            "delta_energia_eV": delta_E_eV,
            "delta_energia_J": delta_E_J,
            "longitud_onda_foton_m": lambda_foton_m,
            "longitud_onda_foton_nm": lambda_foton_m * 1e9,
            "frecuencia_foton_hz": frecuencia_foton_hz,
        }
        if de_broglie_info:
            res_val["de_broglie"] = de_broglie_info

        return {
            "valores": res_val,
            "unidades": {
                "delta_energia_eV": "eV",
                "longitud_onda_foton_nm": "nm",
                "frecuencia_foton_hz": "Hz",
            },
            "sello": sello,
            "hipotesis": (("modelo_atomico_de_bohr_hidrogenoide", "cumplida"), ("emision_espontanea_monofotonica", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: ESTRUCTURA NUCLEAR, DEFECTO DE MASA Y ENERGÍA DE ENLACE
    # -----------------------------------------------------------------------
    if modo in ("defecto_masa", "energia_enlace", "nuclear_estructura"):
        Z = int(req(entrada, "Z_protones", "Z"))
        A = int(req(entrada, "A_nucleones", "A"))
        N = A - Z

        # Masa medida experimental del núcleo en uma (u):
        if "masa_nucleo_u" in entrada:
            M_nucleo_u = float(entrada["masa_nucleo_u"])
        elif "masa_atomo_u" in entrada:
            # Restar masa de Z electrones
            M_atomo_u = float(entrada["masa_atomo_u"])
            M_nucleo_u = M_atomo_u - Z * (M_ELECTRON_KG / U_MASS_KG)
        else:
            raise falta("masa_nucleo_u", "masa_atomo_u")

        # Defecto de masa en uma:
        # Delta_m = (Z * mp + N * mn) - M_nucleo
        masa_nucleones_separados_u = (Z * M_PROTON_U) + (N * M_NEUTRON_U)
        delta_m_u = masa_nucleones_separados_u - M_nucleo_u
        delta_m_kg = delta_m_u * U_MASS_KG

        # Energía de enlace nuclear total Eb:
        Eb_MeV = delta_m_u * U_MASS_MEV
        Eb_J = Eb_MeV * 1.0e6 * Q_E

        # Energía de enlace por nucleón: Eb / A
        Eb_por_nucleon_MeV = Eb_MeV / A if A > 0 else 0.0

        # Doble vía de verificación: Eb == Delta_m * c^2 en Joules
        Eb_J_recalc = delta_m_kg * (C_LIGHT**2)
        verificado = math.isclose(Eb_J, Eb_J_recalc, rel_tol=1e-4)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "nuclear.defecto_masa", f"Eb={Eb_MeV:.2f} MeV, Eb/A={Eb_por_nucleon_MeV:.2f} MeV/nuc")

        traza.add(
            kind="metodo",
            rule="nuclear.defecto_y_enlace",
            label=f"Defecto de Masa y Energía de Enlace (Z={Z}, A={A})",
            before=f"Z={Z}, N={N}, A={A}, M_nucleo={M_nucleo_u:.6f} u",
            after=f"Delta_m={delta_m_u:.6f} u, Eb={Eb_MeV:.3f} MeV, Eb/A={Eb_por_nucleon_MeV:.3f} MeV/nucleón",
            why="Equivalencia masa-energía de Einstein en el confinamiento nuclear por fuerza fuerte.",
        )

        return {
            "valores": {
                "modo": "estructura_nuclear",
                "Z_protones": Z,
                "N_neutrones": N,
                "A_nucleones": A,
                "masa_nucleo_u": M_nucleo_u,
                "masa_nucleones_separados_u": masa_nucleones_separados_u,
                "defecto_masa_u": delta_m_u,
                "defecto_masa_kg": delta_m_kg,
                "energia_enlace_total_MeV": Eb_MeV,
                "energia_enlace_total_J": Eb_J,
                "energia_enlace_por_nucleon_MeV": Eb_por_nucleon_MeV,
            },
            "unidades": {
                "defecto_masa_u": "u",
                "energia_enlace_total_MeV": "MeV",
                "energia_enlace_por_nucleon_MeV": "MeV/nucleón",
            },
            "sello": sello,
            "hipotesis": (("fuerza_nuclear_fuerte_confinante", "cumplida"), ("equivalencia_masa_energia_einstein", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 3: REACCIONES NUCLEARES (FISIÓN, FUSIÓN, DESINTEGRACIÓN ALFA/BETA)
    # -----------------------------------------------------------------------
    if modo in ("reaccion_nuclear", "fision", "fusion", "desintegracion_alfa"):
        masas_reactivos_u = [float(x) for x in req(entrada, "masas_reactivos_u")] # D + T
        masas_productos_u = [float(x) for x in req(entrada, "masas_productos_u")] # He-4 + n

        suma_reactivos_u = sum(masas_reactivos_u)
        suma_productos_u = sum(masas_productos_u)

        # Balance de masa Delta_m = m_reactivos - m_productos
        delta_m_u = suma_reactivos_u - suma_productos_u
        Q_valor_MeV = delta_m_u * U_MASS_MEV
        Q_valor_J = Q_valor_MeV * 1.0e6 * Q_E

        tipo_reaccion = "exoenergetica" if Q_valor_MeV > 0 else "endoenergetica"

        sello = contraste("nuclear.balance_q", f"Q={Q_valor_MeV:.2f} MeV ({tipo_reaccion})", (Q_valor_J, delta_m_u * U_MASS_KG * C_LIGHT**2), rel=1e-6)      # E = m·c², en kilos

        traza.add(
            kind="metodo",
            rule="nuclear.reaccion_balance",
            label=f"Balance Energético de Reacción Nuclear ({tipo_reaccion})",
            before=f"M_reactivos={suma_reactivos_u:.6f} u, M_productos={suma_productos_u:.6f} u",
            after=f"Delta_m={delta_m_u:.6f} u, Q={Q_valor_MeV:.3f} MeV ({Q_valor_J:.3e} J)",
            why="Conservación relativista de la energía total y balance de masa en física nuclear.",
        )

        return {
            "valores": {
                "modo": "reaccion_nuclear",
                "suma_masas_reactivos_u": suma_reactivos_u,
                "suma_masas_productos_u": suma_productos_u,
                "defecto_masa_reaccion_u": delta_m_u,
                "energia_liberada_Q_MeV": Q_valor_MeV,
                "energia_liberada_Q_J": Q_valor_J,
                "tipo_reaccion": tipo_reaccion,
            },
            "unidades": {
                "defecto_masa_reaccion_u": "u",
                "energia_liberada_Q_MeV": "MeV",
                "energia_liberada_Q_J": "J",
            },
            "sello": sello,
            "hipotesis": (("conservacion_numero_barionico", "cumplida"), ("conservacion_carga_electrica", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 4: FÍSICA DE PARTÍCULAS Y MODELO ESTÁNDAR
    # -----------------------------------------------------------------------
    if modo in ("particulas", "modelo_estandar", "quarks"):
        # Reacción: un proceso con nombre o las listas de reactivos y productos (antes se daba por
        # permitido cualquier «proceso», con beta menos por defecto, sin comprobar nada).
        if entrada.get("proceso") is not None:
            proceso = str(entrada["proceso"]).lower()
            if proceso not in PROCESOS_PARTICULAS:
                raise error("BAD_INPUT", f"proceso no soportado: {proceso} (válidos: {', '.join(PROCESOS_PARTICULAS)};"
                            " o da «reactivos» y «productos»)")
            reactivos, productos = PROCESOS_PARTICULAS[proceso]
        elif entrada.get("reactivos") is not None or entrada.get("productos") is not None:
            reactivos, productos = req(entrada, "reactivos"), req(entrada, "productos")
            proceso = " + ".join(map(str, reactivos)) + " -> " + " + ".join(map(str, productos))
        else:
            raise falta("proceso", "reactivos y productos")
        for lista in (reactivos, productos):
            if not isinstance(lista, (list, tuple)) or not lista:
                raise error("BAD_INPUT", "«reactivos» y «productos» deben ser listas no vacías de partículas")
            for p in lista:
                if p not in CATALOGO_PARTICULAS:
                    raise error("BAD_INPUT", f"partícula desconocida: {p} (catálogo: {', '.join(CATALOGO_PARTICULAS)})")

        numeros = ("Q", "B", "L_e", "L_mu")

        def _suma(lista: list[str], q: str) -> float:
            return sum(float(CATALOGO_PARTICULAS[p][q]) for p in lista if q in CATALOGO_PARTICULAS[p])

        balance = {q: (_suma(reactivos, q), _suma(productos, q)) for q in numeros}
        conserva = {q: math.isclose(a, b, abs_tol=1e-12) for q, (a, b) in balance.items()}
        permitida = all(conserva.values())
        # la extrañeza se informa aparte: la interacción débil puede no conservarla
        extraneza = (_suma(reactivos, "S"), _suma(productos, "S"))
        conserva_s = math.isclose(*extraneza, abs_tol=1e-12)

        # Segundo camino: la carga de cada hadrón implicado, sumada desde sus quarks, coincide con el catálogo
        hadrones = {p for p in list(reactivos) + list(productos) if "quarks" in CATALOGO_PARTICULAS[p]}
        cargas_quarks_ok = all(
            math.isclose(sum(CARGA_QUARK[qk] for qk in CATALOGO_PARTICULAS[h]["quarks"]),
                         CATALOGO_PARTICULAS[h]["Q"], abs_tol=1e-12)
            for h in hadrones
        )
        sello = Seal(VERIFIED if cargas_quarks_ok else DISCREPANT, "particulas.conservacion",
                     f"{'permitida' if permitida else 'prohibida'} por números cuánticos: "
                     + ", ".join(f"{q} {'sí' if c else 'no'}" for q, c in conserva.items())
                     + ("" if conserva_s else "; no conserva la extrañeza: solo posible por interacción débil"))

        traza.add(
            kind="metodo",
            rule="particulas.modelo_estandar",
            label=f"Análisis de Física de Partículas ({proceso})",
            before=f"Reactivos={list(reactivos)}, productos={list(productos)}",
            after=", ".join(f"{q}: {a:g} -> {b:g}" for q, (a, b) in balance.items()),
            why="Conservación de la carga Q, del número bariónico B y de los números leptónicos L_e y L_mu.",
        )

        return {
            "valores": {
                "modo": "fisica_particulas",
                "proceso_analizado": proceso,
                "reactivos": list(reactivos),
                "productos": list(productos),
                "balance_numeros_cuanticos": {q: {"reactivos": a, "productos": b} for q, (a, b) in balance.items()},
                "conservacion_carga_Q": conserva["Q"],
                "conservacion_numero_barionico_B": conserva["B"],
                "conservacion_numero_leptonico_L": conserva["L_e"] and conserva["L_mu"],
                "conservacion_extraneza": conserva_s,
                "conserva_carga": conserva["Q"],
                "conserva_barionico": conserva["B"],
                "conserva_leptonico": conserva["L_e"] and conserva["L_mu"],
                "reaccion_permitida": permitida,
            },
            "unidades": {},
            "sello": sello,
            "hipotesis": (("solo_numeros_cuanticos_no_balance_energetico", "cumplida"),),
        }

    # -----------------------------------------------------------------------
    # MODO 5: RADIACTIVIDAD Y LEY DE DESINTEGRACIÓN EXPONENCIAL (Por defecto)
    # -----------------------------------------------------------------------
    # N(t) = N0 * exp(-lambda * t)
    # A(t) = lambda * N(t) = A0 * exp(-lambda * t)
    t = num(entrada, "t_tiempo_s", "tiempo_t_s", "t")

    if "actividad_medida_Bq" in entrada:  # dos actividades: lambda se despeja y N0 = A0 / lambda
        A0 = num(entrada, "actividad_inicial_Bq")
        A1 = num(entrada, "actividad_medida_Bq")
        t1 = num(entrada, "t_medida_s")
        if not (0 < A1 < A0 and t1 > 0):
            raise error("BAD_INPUT", "La actividad medida debe ser positiva, menor que la inicial y posterior")
        const_lambda = math.log(A0 / A1) / t1
        T_half = math.log(2.0) / const_lambda
        entrada = {**entrada, "N0": A0 / const_lambda}
    elif "periodo_semidesintegracion_s" in entrada or "T_half_s" in entrada:
        T_half = num(entrada, "periodo_semidesintegracion_s", "T_half_s")
        const_lambda = math.log(2.0) / T_half if T_half > 0 else 0.0
    elif "periodo_anos" in entrada or "T_half_anos" in entrada:
        T_anos = num(entrada, "periodo_anos", "T_half_anos")  # C-14
        T_half = T_anos * 365.25 * 86400.0
        const_lambda = math.log(2.0) / T_half if T_half > 0 else 0.0
    elif "constante_desintegracion_s1" in entrada or "lambda_s1" in entrada:
        const_lambda = num(entrada, "constante_desintegracion_s1", "lambda_s1")
        T_half = math.log(2.0) / const_lambda if const_lambda > 0 else float("inf")
    else:
        raise falta("periodo_semidesintegracion_s", "periodo_anos", "constante_desintegracion_s1")

    if const_lambda <= 0 or T_half <= 0:
        raise error("BAD_INPUT", "el periodo (o la constante) de desintegración debe ser positivo")
    vida_media_tau = 1.0 / const_lambda if const_lambda > 0 else float("inf")

    N0 = num(entrada, "N0_nucleos_iniciales", "N0_nucleos", "N0")
    Nt = N0 * math.exp(-const_lambda * t)
    nucleos_desintegrados = N0 - Nt

    # Actividad inicial y actual en Bq (Becquerels = desintegraciones / s) y Ci (Curie):
    A0_Bq = const_lambda * N0
    At_Bq = const_lambda * Nt
    At_Ci = At_Bq / 3.7e10

    # Fracción remanente:
    fraccion_remanente = Nt / N0 if N0 > 0 else 0.0

    # Doble vía de verificación:
    # Nt == N0 * (1/2)^(t / T_half)
    Nt_recalc = N0 * (0.5 ** (t / T_half))
    verificado = math.isclose(Nt, Nt_recalc, rel_tol=1e-5)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "radiactividad.decaimiento", f"Nt={Nt:.2e}, T_half={T_half:.1f} s, At={At_Bq:.2e} Bq")

    traza.add(
        kind="metodo",
        rule="radiactividad.ley_exponencial",
        label=f"Desintegración Radiactiva (T_half={T_half:.2f} s)",
        before=f"N0={N0:.2e}, lambda={const_lambda:.2e} s^-1, t={t} s",
        after=f"N(t)={Nt:.2e} ({fraccion_remanente*100:.2f}%), A(t)={At_Bq:.2e} Bq ({At_Ci:.2e} Ci), tau={vida_media_tau:.2f} s",
        why="Proceso estadístico estocástico de decaimiento radiactivo independiente del tiempo pasado.",
    )

    return {
        "valores": {
            "modo": "desintegracion_radiactiva",
            "tiempo_s": t,
            "periodo_semidesintegracion_T_half_s": T_half,
            "vida_media_tau_s": vida_media_tau,
            "constante_radiactiva_lambda_s1": const_lambda,
            "nucleos_iniciales_N0": N0,
            "nucleos_remanentes_N_t": Nt,
            "nucleos_restantes_N": Nt,
            "nucleos_desintegrados": nucleos_desintegrados,
            "fraccion_remanente": fraccion_remanente,
            "porcentaje_restante_pct": fraccion_remanente * 100.0,
            "actividad_inicial_A0_Bq": A0_Bq,
            "actividad_actual_A_t_Bq": At_Bq,
            "actividad_actual_Ci": At_Ci,
        },
        "unidades": {
            "periodo_semidesintegracion_T_half_s": "s",
            "vida_media_tau_s": "s",
            "constante_radiactiva_lambda_s1": "s⁻¹",
            "actividad_actual_A_t_Bq": "Bq (desintegraciones/s)",
            "actividad_actual_Ci": "Ci",
        },
        "sello": sello,
        "hipotesis": (("decaimiento_radiactivo_puro", "cumplida"), ("estadistica_de_poisson", "cumplida")),
    }
