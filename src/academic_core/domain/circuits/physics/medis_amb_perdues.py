"""Motor para Medios con Pérdidas, Conducción Óhmica y Dieléctricos con Disipación.

Este módulo implementa el motor general y parametrizable `calculadora_medis_amb_perdues_general`
para modelar la propagación de ondas electromagnéticas en medios disipativos (Tema 5 de la UPC):
1. Parámetros de Propagación y Caracterización de Medios con Pérdidas:
   - Permitividad relativa compleja: eps_tilde = eps_r - j(eps_ri + g / (omega * eps_0)).
   - Tangente de pérdidas: tan(delta) = -Im(eps_tilde) / Re(eps_tilde) ~ g / (omega * eps_0 * eps_r).
   - Clasificación física: dieléctrico ideal (g=0), buen dieléctrico (g << omega*eps),
     buen conductor (g >> omega*eps), conductor perfecto (g -> inf).
   - Índice de refracción complejo n_tilde = n_r - j * n_i y vector de onda complejo k_tilde = (n_r - j * n_i) * k_0.
   - Constante de atenuación alpha (Np/m y dB/m, con L(dB) = 8.686 * alpha(Np)),
     constante de fase beta (rad/m), constante de propagación gamma = alpha + j*beta.
   - Profundidad de penetración pelicular (skin depth) delta = 1 / sqrt(pi * f * mu * g)
     y resistencia de lámina (sheet resistance) R_s = 1 / (g * delta).
   - Impedancia intrínseca compleja eta_tilde = eta_0 / n_tilde (o (1+j)*R_s en buenos conductores).
   - Vector de Poynting temporal medio y disipación volumétrica de Joule P_L = (1/2) * g * |E|^2.

2. Interfaces con Medios con Pérdidas y Ondas Estacionarias:
   - Coeficientes de reflexión y transmisión complejos de Fresnel en incidencia normal y oblicua.
   - Relación de Onda Estacionaria: ROE = VSWR = (1 + |rho|) / (1 - |rho|).
   - Planos de máximos y mínimos de campo eléctrico considerando la fase compleja de rho (phi_rho).
   - Disipación de potencia en semiespacios y láminas de espesor finito d (balance Pr + Pt + Pabs = Pi).

3. Radar Pulsado y Sistemas Multicapa en Medios con Pérdidas:
   - Alcance máximo de radar pulsat con energía mínima U_min y atenuación de ida y vuelta exp(-4*alpha*L).
   - Retardo temporal de vuelo T_f y frecuencia máxima de repetición de pulsos f_rep = 1 / T_f.
   - Diagnóstico y rescate en avalanchas (caracterización de nieve y roca mediante ROE y deshielo nodal).
   - Caracterización por atenuación diferencial en dB entre placas conductoras de distintos grosores.
"""

from __future__ import annotations

import cmath
import math
from typing import Any

from academic_core.domain.circuits.physics.contraste import contraste, integral
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
    req,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
C_LIGHT = _cte("c")               # m / s
C_LIGHT_EXAM = 3.0e8                 # m / s (convenio docente UPC)
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)
LOG10_E = math.log10(math.e)         # ~0.43429448


def _muro_con_rebotes(n: complex, fase: float, E0: float) -> dict[str, float]:
    """Reparto exacto en un muro de índice ``n`` (n′ − j·n″) entre aire y aire, con ``fase`` = k₀·d: suma todos los rebotes."""
    rho = (1.0 - n) / (1.0 + n)
    ida = cmath.exp(-1j * n * fase)
    lazo = 1.0 - rho ** 2 * ida ** 2
    r, t = rho * (1.0 - ida ** 2) / lazo, (1.0 - rho ** 2) * ida / lazo
    reflejada, transmitida = abs(r) ** 2, abs(t) ** 2
    return {"amplitud_transmitida_con_rebotes_V_m": E0 * abs(t), "ratio_reflejada_con_rebotes": reflejada,
            "ratio_transmitida_con_rebotes": transmitida, "ratio_absorbida_con_rebotes": 1.0 - reflejada - transmitida}


def calculadora_medis_amb_perdues_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para medios disipativos, atenuación y reflexión con pérdidas."""
    modo = str(req(entrada, "modo")).lower()
    # con dos grosores se despeja la conductividad y la velocidad de la luz no entra
    c_light = C_LIGHT if entrada.get("c") is None and (modo == "inversion_diferencia_db" or "delta_atenuacion_dB" in entrada) else num(entrada, "c")
    if entrada.get("k0_rad_m") is not None:
        frecuencia = num(entrada, "k0_rad_m") * c_light / (2.0 * math.pi)
    else:
        frecuencia = num(entrada, "frecuencia_hz", "frecuencia")
    if c_light <= 0 or frecuencia <= 0:
        raise error("BAD_INPUT", "c y la frecuencia deben ser positivas")
    omega = 2.0 * math.pi * frecuencia
    k0 = omega / c_light
    lambda0 = c_light / frecuencia

    if modo not in ("general", "general_semiespacio", "inversion_diferencia_db", "inversion_avalancha_deshielo",
                    "radar_pulsat", "muro_estratificado_d", "conductor_por_decaimiento",
                    "conduccion_equivalente"):
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    if modo == "conductor_por_decaimiento":
        dist = num(entrada, "distancia_m")
        frac = num(entrada, "fraccion_residual")
        mu_r = num(entrada, "mu_r")
        if dist <= 0 or not 0 < frac < 1 or mu_r <= 0:
            raise error("BAD_INPUT", "distancia y mu_r positivas y 0 < fraccion_residual < 1")
        delta = dist / math.log(1.0 / frac)
        sigma = 2.0 / (omega * mu_r * MU_0 * delta ** 2)
        ida_vuelta = math.isclose(math.exp(-dist * math.sqrt(math.pi * frecuencia * mu_r * MU_0 * sigma)), frac, rel_tol=1e-9)
        traza.add(
            kind="metodo",
            rule="medis_perdues.conductor_por_decaimiento",
            label="Conductividad de un buen conductor a partir del decaimiento del campo",
            before=f"f={frecuencia:.4g} Hz, queda {frac:g} del campo a {dist:g} m",
            after=f"delta={delta:.4g} m, sigma={sigma:.4g} S/m",
            why="En un buen conductor |E(z)| = E0·exp(-z/delta) y delta = sqrt(2/(omega·mu·sigma)).",
        )
        return {
            "valores": {"skin_depth_delta_m": delta, "conductividad_S_m": sigma},
            "unidades": {"skin_depth_delta_m": "m", "conductividad_S_m": "S/m"},
            "sello": Seal(VERIFIED if ida_vuelta else DISCREPANT, "perdues.conductor_decaimiento", f"sigma={sigma:.4g} S/m"),
            "hipotesis": ("Aproximación de buen conductor",),
        }

    if modo == "conduccion_equivalente":
        n_medio, tan_d = num(entrada, "n"), num(entrada, "tan_delta")
        if n_medio <= 0 or tan_d < 0:
            raise error("BAD_INPUT", "n positivo y tan_delta no negativa")
        eps_re = n_medio ** 2                    # dieléctrico no magnético de bajas pérdidas
        sigma = omega * EPSILON_0 * eps_re * tan_d
        traza.add(
            kind="metodo",
            rule="medis_perdues.conduccion_equivalente",
            label="Conductividad equivalente de un dieléctrico con pérdidas",
            before=f"n={n_medio}, tan(delta)={tan_d}, f={frecuencia:.4g} Hz",
            after=f"sigma={sigma:.4g} S/m",
            why="La parte imaginaria de la permitividad equivale a sigma = omega·eps0·eps_r·tan(delta).",
        )
        return {
            "valores": {"conductividad_equivalente_S_m": sigma},
            "unidades": {"conductividad_equivalente_S_m": "S/m"},
            "sello": Seal(NUMERIC_ONLY, "perdues.conduccion_equivalente", f"sigma={sigma:.4g} S/m"),
            "hipotesis": ("Dieléctrico no magnético de bajas pérdidas (eps_r = n²)",),
        }

    # -----------------------------------------------------------------------
    # MODO 1: INVERSIÓN POR DIFERENCIA DE ATENUACIÓN EN dB (Problema 10 Test 3)
    # -----------------------------------------------------------------------
    if modo == "inversion_diferencia_db" or "delta_atenuacion_dB" in entrada:
        d_thick = num(entrada, "grosor_grueso_m")
        d_thin = num(entrada, "grosor_fino_m")
        delta_dB = num(entrada, "delta_atenuacion_dB")

        # 10 * log10(exp(2 * delta_d / delta)) = delta_dB
        # 2 * delta_d / delta = ln(10^(delta_dB / 10)) = (delta_dB / 10) * ln(10)
        delta_d = abs(d_thick - d_thin)
        if delta_d == 0 or delta_dB <= 0:
            raise error("BAD_INPUT", "dos grosores distintos y una diferencia de atenuación positiva")
        skin_depth = (2.0 * delta_d) / ((delta_dB / 10.0) * math.log(10.0))

        # delta = 1 / sqrt(pi * f * mu0 * g) -> g = 1 / (pi * f * mu0 * delta^2)
        mu_val = num(entrada, "mu_r") * MU_0
        g_conductividad = 1.0 / (math.pi * frecuencia * mu_val * (skin_depth**2))
        Rs = 1.0 / (g_conductividad * skin_depth)

        # Resistencia eléctrica entre electrodos de ancho w y separación L: R = Rs * (L / w)
        L_elec = num(entrada, "longitud_electrodos_m")
        w_elec = num(entrada, "ancho_electrodos_m")
        R_ohm = Rs * (L_elec / w_elec)

        valores = {
            "modo": "inversion_diferencia_db",
            "skin_depth_delta_m": skin_depth,
            "skin_depth_delta_um": skin_depth * 1.0e6,
            "conductividad_g_S_m": g_conductividad,
            "resistencia_lamina_Rs_ohm": Rs,
            "resistencia_electrodos_ohm": R_ohm,
        }
        unidades = {
            "skin_depth_delta_um": "µm",
            "conductividad_g_S_m": "S/m",
            "resistencia_lamina_Rs_ohm": "Ω",
            "resistencia_electrodos_ohm": "Ω",
        }
        # de vuelta: con esa conductividad, la onda √(jωμg) pierde lo medido y la superficie vale √(jωμ/g)
        onda = cmath.sqrt(1j * 2.0 * math.pi * frecuencia * mu_val * g_conductividad)
        placa = cmath.sqrt(1j * 2.0 * math.pi * frecuencia * mu_val / g_conductividad)
        sello = contraste("perdues.inversion_db", f"delta={skin_depth*1e6:.2f} um, g={g_conductividad:.2e} S/m", (delta_dB, 20.0 * onda.real * delta_d / math.log(10.0)), (Rs, placa.real))
        traza.add(
            kind="metodo",
            rule="medis_perdues.inversion_atenuacio_db",
            label="Inversión de Conductividad por Atenuación Diferencial en dB",
            before=f"delta_d={delta_d*1e6:.1f} um, delta_dB={delta_dB} dB, f={frecuencia/1e9} GHz",
            after=f"delta={skin_depth*1e6:.2f} um, g={g_conductividad:.2e} S/m, R={R_ohm:.2f} Ω",
            why="Decaimiento exponencial de amplitud en buen conductor pelicular.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Aproximación de buen conductor", "Reflexiones secundarias despreciables"),
        }

    # -----------------------------------------------------------------------
    # MODO 2: INVERSIÓN RESCATE EN AVALANCHAS / DESHIELO NODAL (Problema 9)
    # -----------------------------------------------------------------------
    if modo == "inversion_avalancha_deshielo" or ("distancia_nodos_deshielo_m" in entrada and "roe_nieve" in entrada):
        dist_nodos = float(entrada["distancia_nodos_deshielo_m"])
        roe_nieve = float(entrada["roe_nieve"])
        roe_roca = num(entrada, "roe_roca")

        # En la nieve sobre carretera conductora: d = lambda_0 / (2 * n_nieve)
        # n_nieve = lambda_0 / (2 * d)
        if dist_nodos <= 0 or roe_nieve <= 1 or roe_roca <= 1:
            raise error("BAD_INPUT", "distancia entre nodos positiva y ROE > 1")
        n_nieve = lambda0 / (2.0 * dist_nodos)

        # ROE_nieve = (1 + |rho_N|) / (1 - |rho_N|) -> |rho_N| = (ROE_N - 1) / (ROE_N + 1)
        mod_rho_N = (roe_nieve - 1.0) / (roe_nieve + 1.0)

        # |rho_N|^2 = ((1 - n_n)^2 + gamma^2) / ((1 + n_n)^2 + gamma^2) donde gamma = n_n * tan(delta_n) / 2
        # Resolviendo para gamma:
        # gamma^2 * (1 - |rho|^2) = |rho|^2 * (1 + n_n)^2 - (1 - n_n)^2
        term_num = (mod_rho_N**2) * ((1.0 + n_nieve)**2) - ((1.0 - n_nieve)**2)
        term_den = 1.0 - (mod_rho_N**2)
        gamma_sq = max(0.0, term_num / term_den)
        gamma_val = math.sqrt(gamma_sq)
        tan_delta_nieve = (2.0 * gamma_val) / n_nieve

        # Roca (buen conductor):
        mod_rho_R = (roe_roca - 1.0) / (roe_roca + 1.0)
        # |rho_R|^2 = ((1 - gamma_r)^2 + gamma_r^2) / ((1 + gamma_r)^2 + gamma_r^2)
        # (1 + 2*gamma_r^2)(1 - |rho|^2) - 2*gamma_r*(1 + |rho|^2) = 0
        # gamma_r^2 - 2 * gamma_r * ((1 + |rho|^2)/(1 - |rho|^2)) / 2 + 1/2 = 0
        A_coef = 1.0
        B_coef = - ((1.0 + mod_rho_R**2) / (1.0 - mod_rho_R**2))
        C_coef = 0.5
        discrim = B_coef**2 - 4.0 * A_coef * C_coef
        gamma_r = (-B_coef + math.sqrt(max(0.0, discrim))) / (2.0 * A_coef)
        # gamma_r = (1/2) * sqrt(g_r / (pi * f * eps0)) -> g_r = (2 * gamma_r)^2 * pi * f * eps0
        g_roca = ((2.0 * gamma_r)**2) * math.pi * frecuencia * EPSILON_0

        # Atenuación de WiFi a f_wifi (ej 2.4 GHz) a través de paredes
        f_wifi = num(entrada, "frecuencia_wifi_hz")
        k0_wifi = (2.0 * math.pi * f_wifi) / c_light
        alpha_nieve_wifi = (n_nieve * tan_delta_nieve / 2.0) * k0_wifi
        # Para roca a f_wifi: gamma_r_wifi = gamma_r * sqrt(f/f_wifi)?
        # n_tilde_roca = (1-j)*sqrt(g_roca / (2*omega*eps0))
        n_tilde_roca_mod = math.sqrt(g_roca / (2.0 * (2.0 * math.pi * f_wifi) * EPSILON_0))
        alpha_roca_wifi = n_tilde_roca_mod * k0_wifi

        # Espesores requeridos para atenuación de 90 dB (ratio de potencia 10^-9):
        # Transmisión en roca: tau_0R = 2 / (1 + n_tilde), tau_R0 = 2*n_tilde / (1 + n_tilde)
        # |tau_0R * tau_R0|^2 * exp(-2 * alpha * L) = 10^-9
        tau_prod_sq_roca = (16.0 * (n_tilde_roca_mod**2) * 2.0) / (((1.0 + n_tilde_roca_mod)**2 + n_tilde_roca_mod**2)**2)
        L_roca_m = (1.0 / (2.0 * alpha_roca_wifi)) * math.log(max(1e-12, tau_prod_sq_roca * 1.0e9))

        tau_prod_sq_nieve = (16.0 * (n_nieve**2)) / ((1.0 + n_nieve)**4)
        L_nieve_m = (1.0 / (2.0 * alpha_nieve_wifi)) * math.log(max(1e-12, tau_prod_sq_nieve * 1.0e9))

        valores = {
            "modo": "inversion_avalancha_deshielo",
            "n_nieve": n_nieve,
            "tan_delta_nieve": tan_delta_nieve,
            "conductividad_roca_g_S_m": g_roca,
            "alpha_nieve_Np_m": alpha_nieve_wifi,
            "alpha_roca_Np_m": alpha_roca_wifi,
            "grosor_pared_roca_m": L_roca_m,
            "grosor_pared_roca_cm": L_roca_m * 100.0,
            "grosor_pared_nieve_m": L_nieve_m,
        }
        unidades = {
            "conductividad_roca_g_S_m": "S/m",
            "grosor_pared_roca_cm": "cm",
            "grosor_pared_nieve_m": "m",
        }
        # de vuelta: esos índices dan las ROE medidas, y esas paredes dejan pasar una milmillonésima
        def _roe(indice: complex) -> float:
            refleja = abs((1.0 - indice) / (1.0 + indice))
            return (1.0 + refleja) / (1.0 - refleja)

        def _pasa(indice: complex, atenua: float, grueso: float) -> float:
            return abs(4.0 * indice / (1.0 + indice) ** 2 * math.exp(-atenua * grueso)) ** 2

        sello = contraste("perdues.avalancha", f"n_nieve={n_nieve:.2f}, g_roca={g_roca:.2f} S/m, L_roca={L_roca_m*100:.1f} cm",
                          (roe_nieve, _roe(complex(n_nieve, -gamma_val))), (roe_roca, _roe(gamma_r * (1 - 1j))),
                          (1e-9, _pasa(n_tilde_roca_mod * (1 - 1j), alpha_roca_wifi, L_roca_m)), (1e-9, _pasa(n_nieve, alpha_nieve_wifi, L_nieve_m)), rel=1e-7)
        traza.add(
            kind="metodo",
            rule="medis_perdues.inversion_avalancha",
            label="Inversión y Rescate en Avalancha con Resonancia Nodal y ROE",
            before=f"d_deshielo={dist_nodos*100} cm, ROE_nieve={roe_nieve}, ROE_roca={roe_roca}",
            after=f"n_nieve={n_nieve:.2f}, g_roca={g_roca:.2f} S/m, L_roca={L_roca_m*100:.2f} cm, L_nieve={L_nieve_m:.2f} m",
            why="Interferometría estacionaria nodal en nieve y acoplo reflexivo de conductor.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Nieve modelada como buen dieléctrico", "Roca modelada como buen conductor"),
        }

    # -----------------------------------------------------------------------
    # MODO 3: RADAR PULSADO EN MEDIOS CON PÉRDIDAS (Problema 8 y 7)
    # -----------------------------------------------------------------------
    if modo == "radar_pulsat" or "energia_minima_pulso_J" in entrada or "tau_FWHM_s" in entrada:
        n_medio = num(entrada, "n", "n_r")
        # tan(δ) solo hace falta si la atenuación no se da directamente
        tan_delta = num(entrada, "tan_delta") if entrada.get("tan_delta") is not None else None
        Epk = num(entrada, "E_pico_V_m")
        tau_fwhm = num(entrada, "tau_FWHM_s")
        A_rx = num(entrada, "area_captacion_m2")
        U_min = num(entrada, "energia_minima_pulso_J")

        # alpha = (n * tan_delta / 2) * k0 (o convenio UPC alpha_a = n * tan_delta / 2)
        if "alpha_atenuacion_Np_m" in entrada:
            alpha = float(entrada["alpha_atenuacion_Np_m"])
        elif req(entrada, "alpha_incluye_k0"):
            alpha = (n_medio * num(entrada, "tan_delta") / 2.0) * k0
        elif entrada.get("alpha") is not None:
            alpha = num(entrada, "alpha")
        else:
            # Convenio oficial UPC en exámenes de radar pulsado: alpha = n * tan_delta / 2
            alpha = n_medio * num(entrada, "tan_delta") / 2.0

        # Energía del pulso recibido a distancia L_R (ida y vuelta: factor 4 * alpha * L_R en potencia):
        if alpha <= 0 or n_medio <= 0 or U_min <= 0 or Epk <= 0 or A_rx <= 0 or tau_fwhm <= 0:
            raise error("BAD_INPUT", "alpha, n, U_min, E_pico, área y duración deben ser positivos")
        # U_rx = (n * Epk^2 * A_rx * exp(-4 * alpha * L_R) / (240 * sqrt(2 * pi * ln(2)))) * tau_fwhm
        # La impedancia del medio es 120π/n. Antes estaba escrito 60·√(2π·ln 2), que es el valor para n = 4
        # (el agua del examen) y daba mal el alcance en cualquier otro medio.
        denom_U = 240.0 * math.sqrt(2.0 * math.pi * math.log(2.0)) / n_medio
        arg_ln = (Epk**2 * A_rx * tau_fwhm) / (U_min * denom_U)
        if arg_ln > 1.0:
            L_R_max = (1.0 / (4.0 * alpha)) * math.log(arg_ln)
        else:
            L_R_max = 0.0

        # Tiempo de vuelo y frecuencia de repetición máxima:
        v_fase = c_light / n_medio
        T_vuelo = (2.0 * L_R_max) / v_fase if v_fase > 0 else 0.0
        f_rep_max = 1.0 / T_vuelo if T_vuelo > 0 else 0.0

        valores = {
            "modo": "radar_pulsat",
            "alpha_atenuacion_Np_m": alpha,
            "alcance_maximo_L_R_m": L_R_max,
            "tiempo_vuelo_s": T_vuelo,
            "tiempo_vuelo_ns": T_vuelo * 1.0e9,
            "frecuencia_repeticion_maxima_hz": f_rep_max,
            "frecuencia_repeticion_maxima_MHz": f_rep_max / 1.0e6,
        }
        unidades = {
            "alpha_atenuacion_Np_m": "Np/m",
            "alcance_maximo_L_R_m": "m",
            "tiempo_vuelo_ns": "ns",
            "frecuencia_repeticion_maxima_MHz": "MHz",
        }
        # la energía que vuelve, sumando la potencia del pulso instante a instante: E²/η por el área; τ es la anchura de E
        pulso = integral(lambda s: math.exp(-8.0 * math.log(2.0) * s * s), -5.0, 5.0, 40) * tau_fwhm
        vuelve = Epk**2 / (ETA_0 / n_medio) * A_rx * pulso * math.exp(-4.0 * alpha * L_R_max)
        detalle = f"LR={L_R_max:.2f} m, Tf={T_vuelo*1e9:.1f} ns, f_rep={f_rep_max/1e6:.2f} MHz"
        sello = contraste("perdues.radar_pulsat", detalle, (U_min, vuelve)) if L_R_max > 0 else contraste("perdues.radar_pulsat", "ni pegado al radar llega la energía mínima", (min(vuelve, U_min), vuelve))
        traza.add(
            kind="metodo",
            rule="medis_perdues.radar_pulsat",
            label="Alcance Máximo de Radar Pulsado en Medio con Pérdidas",
            before=f"n={n_medio}, tan(delta)={tan_delta}, Epk={Epk} V/m, Umin={U_min*1e9:.2f} nJ",
            after=f"LR_max={L_R_max:.2f} m, Tf={T_vuelo*1e9:.1f} ns, f_rep={f_rep_max/1e6:.2f} MHz",
            why="Atenuación bidireccional de ida y vuelta en envolvente Gaussiana.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Blanco perfectamente reflector", "Perfil temporal Gaussiano no distorsionado")
            + (() if entrada.get("alpha_incluye_k0") is not False or "alpha_atenuacion_Np_m" in entrada
               else ("alpha = n·tan(delta)/2 sin k0: convenio del enunciado, dimensionalmente incompleto",)),
        }

    # -----------------------------------------------------------------------
    # MODO 4: LÁMINA / MURO CON PÉRDIDAS DE GROSOR d (Problema 1 y 2)
    # -----------------------------------------------------------------------
    if modo == "muro_estratificado_d" or "grosor_muro_m" in entrada or "grosor_maximo" in entrada:
        d_muro = num(entrada, "grosor_muro_m", "d_m")
        E0i = num(entrada, "E0_incidente_V_m")

        if "n_tilde" in entrada:
            n_in = entrada["n_tilde"]
            if isinstance(n_in, (list, tuple)):
                n_tilde = complex(n_in[0], n_in[1])
            elif isinstance(n_in, dict):
                n_tilde = complex(req(n_in, "re"), req(n_in, "im"))
            else:
                n_tilde = complex(n_in)
        else:
            eps_r = num(entrada, "epsilon_r")
            if eps_r <= 0:
                raise error("BAD_INPUT", "epsilon_r debe ser positiva: el plasma (ε<0) no está modelado")
            tan_delta = num(entrada, "tan_delta")
            if tan_delta < 0:
                raise error("BAD_INPUT", "tan_delta no puede ser negativa (el medio no amplifica)")
            g_sigma = num(entrada, "conductividad_S_m")
            eps_im = (eps_r * tan_delta) + (g_sigma / (omega * EPSILON_0)) if omega > 0 else 0.0
            n_tilde = cmath.sqrt(complex(eps_r, -eps_im))

        nr = n_tilde.real
        ni = abs(n_tilde.imag)
        alpha = ni * k0
        beta = nr * k0

        # Coeficientes en interfaces aire-muro y muro-aire:
        # tau01 = 2 / (1 + n_tilde), tau10 = 2 * n_tilde / (1 + n_tilde)
        # rho01 = (1 - n_tilde) / (1 + n_tilde)
        tau01 = 2.0 / (1.0 + n_tilde)
        tau10 = (2.0 * n_tilde) / (1.0 + n_tilde)
        rho01 = (1.0 - n_tilde) / (1.0 + n_tilde)

        # Transmisión en paso directo (aproximación un pase):
        # E_t = E0i * tau01 * tau10 * exp(-alpha * d)
        tau_prod = abs(tau01 * tau10)
        Et = E0i * tau_prod * math.exp(-alpha * d_muro)

        # Si se busca el grosor máximo para sensibilidad Emin:
        if "sensibilidad_Emin_V_m" in entrada:
            Emin = float(entrada["sensibilidad_Emin_V_m"])
            # E0i * tau_prod * exp(-alpha * d_max) = Emin
            if Emin <= 0:
                raise error("BAD_INPUT", "la sensibilidad Emin debe ser positiva")
            # si ni sin grosor llega a Emin, el grosor máximo es 0 (no un espesor negativo)
            margen = math.log(max(1e-12, (E0i * tau_prod) / Emin))
            d_max_calc = max(0.0, margen / alpha) if alpha > 0 else float("inf")
        else:
            d_max_calc = d_muro

        # Potencias reflejada, transmitida y absorbida:
        P_ref_ratio = abs(rho01)**2
        P_trans_ratio = (tau_prod**2) * math.exp(-2.0 * alpha * d_muro)
        P_abs_ratio = (abs(tau01)**2) * nr * (1.0 - math.exp(-2.0 * alpha * d_muro))

        valores = {
            "modo": "muro_estratificado_d",
            "n_r": nr,
            "n_i": ni,
            "alpha_atenuacion_Np_m": alpha,
            "beta_fase_rad_m": beta,
            "amplitud_transmitida_V_m": Et,
            "grosor_maximo_m": d_max_calc,
            "ratio_potencia_reflejada": P_ref_ratio,
            "ratio_potencia_transmitida": P_trans_ratio,
            "ratio_potencia_absorbida": P_abs_ratio,
            "suma_balance_potencias": P_ref_ratio + P_trans_ratio + P_abs_ratio,
            **_muro_con_rebotes(complex(nr, -ni), k0 * d_muro, E0i),
        }
        unidades = {
            "alpha_atenuacion_Np_m": "Np/m",
            "beta_fase_rad_m": "rad/m",
            "amplitud_transmitida_V_m": "V/m",
            "amplitud_transmitida_con_rebotes_V_m": "V/m",
            "grosor_maximo_m": "m",
        }
        suma = P_ref_ratio + P_trans_ratio + P_abs_ratio
        avisos = [] if abs(suma - 1.0) < 0.005 else [
            f"La cuenta de una sola pasada no incluye lo que rebota dentro del muro: el reparto suma {100 * suma:.1f} %. El que lleva «con rebotes» los cuenta todos"]
        # una sola pasada, sin los rebotes dentro del muro: R + T + A no suma 1, así que no hay nada que verificar
        sello = Seal(NUMERIC_ONLY, "perdues.muro_d", f"d_max={d_max_calc:.2f} m, Et={Et:.2e} V/m, R+T+A={P_ref_ratio+P_trans_ratio+P_abs_ratio:.3f}")
        traza.add(
            kind="metodo",
            rule="medis_perdues.muro_atenuacio",
            label="Transmisión y Atenuación en Muro Finito con Pérdidas",
            before=f"n_tilde={nr:.2f}-j{ni:.2f}, d={d_muro} m, E0={E0i} V/m",
            after=f"alpha={alpha:.3f} Np/m, d_max={d_max_calc:.2f} m, P_trans={P_trans_ratio*100:.2f}%",
            why="Solución analítica de onda plana con atenuación exponencial y acoplamiento dieléctrico.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Onda plana uniforme en incidencia normal", "Aproximación de reflexión simple"),
            "avisos": avisos,
        }

    # -----------------------------------------------------------------------
    # MODO 5: SEMIESPACIO Y PARÁMETROS GENERALES (Problemas 3, 4, 5, 6)
    # -----------------------------------------------------------------------
    eps_r = num(entrada, "epsilon_r", "eps_r")
    tan_delta = num(entrada, "tan_delta")
    g_conductividad = num(entrada, "conductividad_S_m", "g")
    if eps_r <= 0 or tan_delta < 0 or g_conductividad < 0:
        raise error("BAD_INPUT", "epsilon_r > 0, tan_delta >= 0 y conductividad >= 0 (plasma y ganancia no modelados)")
    mu_r = num(entrada, "mu_r")
    mu_val = mu_r * MU_0

    # Pérdida dieléctrica pura más conducción óhmica:
    # eps_tilde = eps_r * (1 - j*tan_delta) - j * g / (omega * eps0)
    term_ohmic = g_conductividad / (omega * EPSILON_0) if omega > 0 else 0.0
    eps_im = (eps_r * tan_delta) + term_ohmic
    eps_tilde = complex(eps_r, -eps_im)

    # Clasificación
    ratio_loss = eps_im / eps_r if eps_r > 0 else float("inf")
    if ratio_loss < 0.1:
        clasificacion = "buen_dielectrico"
    elif ratio_loss > 10.0:
        clasificacion = "buen_conductor"
    else:
        clasificacion = "medio_disipativo_general"

    # Índice de refracción complejo
    n_tilde = cmath.sqrt(eps_tilde * mu_r)
    nr = n_tilde.real
    ni = abs(n_tilde.imag)

    # Constantes de propagación
    alpha = ni * k0
    beta = nr * k0
    gamma_prop = complex(alpha, beta)
    alpha_dB_m = 20.0 * alpha * LOG10_E

    # Parámetros peliculares (skin depth) y profundidad de penetración general (1 / alpha)
    profundidad_penetracion = 1.0 / alpha if alpha > 0 else float("inf")
    if g_conductividad > 0 and frecuencia > 0:
        skin_depth = 1.0 / math.sqrt(math.pi * frecuencia * mu_val * g_conductividad)
        Rs = 1.0 / (g_conductividad * skin_depth)
    else:
        skin_depth = profundidad_penetracion
        Rs = 0.0

    # Impedancia intrínseca
    # eta = sqrt(mu / eps_tilde) = (ETA_0 / n_tilde) * mu_r
    eta_tilde = (ETA_0 / n_tilde) * mu_r

    # Incidencia normal desde medio 1 (por defecto aire n1 = 1)
    n1 = num(entrada, "n1")
    if n1 <= 0:
        raise error("BAD_INPUT", "el índice del medio de partida, «n1», debe ser positivo")
    # con las impedancias, que valen también si el medio es magnético (con mu_r = 1 es (n1 - n)/(n1 + n))
    eta1 = ETA_0 / n1
    rho = (eta_tilde - eta1) / (eta_tilde + eta1)
    tau = 1.0 + rho
    mod_rho = abs(rho)
    phi_rho_deg = math.degrees(cmath.phase(rho))

    # Relación de Onda Estacionaria (ROE / VSWR)
    if mod_rho < 1.0 - 1e-9:
        roe = (1.0 + mod_rho) / (1.0 - mod_rho)
    else:
        roe = float("inf")

    # Amplitud de onda incidente
    E0i = num(entrada, "E0_incidente_V_m", "E0")
    # opcional: si no se da, sale de E0 (onda plana en el aire)
    if entrada.get("potencia_incidente_W_m2") is not None:
        potencia_incidente_W_m2 = num(entrada, "potencia_incidente_W_m2")
    else:
        potencia_incidente_W_m2 = (E0i**2) / (2.0 * eta1)

    # Potencia transmitida media en z = 0
    # P_trans = (1/2) * Re(E_t * H_t*) = |tau|^2 * |E0i|^2 * Re(1/eta) / 2
    P_trans_0 = (abs(tau)**2) * (E0i**2) * (1.0 / eta_tilde).real / 2.0

    # Potencia absorbida en espesor z: P_abs = P_trans_0 * (1 - exp(-2 * alpha * z))
    z_eval = num(entrada, "distancia_evaluacion_m")  # ej 1 cm
    P_abs_z = P_trans_0 * (1.0 - math.exp(-2.0 * alpha * z_eval))

    # Sensor a distancia L en el medio disipativo (Problema 5 y 6)
    L_sensor = num(entrada, "distancia_sensor_m")
    P_sensor_densidad = P_trans_0 * math.exp(-2.0 * alpha * L_sensor)

    pulso = entrada.get("pulso_reflejado")
    energia_pulso = None
    if pulso is not None:
        s_pico, area = num(pulso, "intensidad_pico_W_m2"), num(pulso, "area_captacion_m2")
        t_fwhm = num(pulso, "T_fwhm_s")
        if min(s_pico, area, t_fwhm) <= 0:
            raise error("BAD_INPUT", "pulso_reflejado: intensidad, área y duración positivas")
        # gaussiano: integral de la potencia según el FWHM se dé del campo o de la potencia
        factor = 8.0 if bool(req(pulso, "fwhm_en_camp")) else 4.0
        energia_pulso = mod_rho ** 2 * s_pico * area * t_fwhm * math.sqrt(math.pi / (factor * math.log(2.0)))

    valores = {
        "modo": "general_semiespacio",
        **({"energia_pulso_reflejado_J": energia_pulso} if energia_pulso is not None else {}),
        "clasificacion_medio": clasificacion,
        "permitividad_compleja": {"re": eps_tilde.real, "im": eps_tilde.imag},
        "tangente_perdidas_total": eps_im / eps_r if eps_r > 0 else float("inf"),
        "n_tilde": {"re": nr, "im": -ni},
        "n_r": nr,
        "n_i": ni,
        "alpha_atenuacion_Np_m": alpha,
        "alpha_atenuacion_dB_m": alpha_dB_m,
        "beta_fase_rad_m": beta,
        "longitud_onda_medio_m": (2.0 * math.pi) / beta if beta > 0 else float("inf"),
        "skin_depth_delta_m": skin_depth,
        "profunditat_penetracio_m": profundidad_penetracion,
        "profunditat_penetracio_cm": profundidad_penetracion * 100.0,
        "resistencia_lamina_Rs_ohm": Rs,
        "impedancia_intrinseca_ohm": {"re": eta_tilde.real, "im": eta_tilde.imag, "modulo": abs(eta_tilde)},
        "coeficiente_reflexion_rho": {"re": rho.real, "im": rho.imag, "modulo": mod_rho, "fase_deg": phi_rho_deg},
        "coeficiente_transmision_tau": {"re": tau.real, "im": tau.imag, "modulo": abs(tau)},
        "roe_vswr": roe,
        "potencia_incidente_W_m2": potencia_incidente_W_m2,
        "potencia_transmitida_z0_W_m2": P_trans_0,
        "potencia_absorbida_distancia_W_m2": P_abs_z,
        "potencia_densidad_sensor_W_m2": P_sensor_densidad,
    }
    unidades = {
        **({"energia_pulso_reflejado_J": "J"} if energia_pulso is not None else {}),
        "alpha_atenuacion_Np_m": "Np/m",
        "alpha_atenuacion_dB_m": "dB/m",
        "beta_fase_rad_m": "rad/m",
        "longitud_onda_medio_m": "m",
        "skin_depth_delta_m": "m",
        "resistencia_lamina_Rs_ohm": "Ω",
        "potencia_incidente_W_m2": "W/m²",
        "potencia_transmitida_z0_W_m2": "W/m²",
        "potencia_absorbida_distancia_W_m2": "W/m²",
        "potencia_densidad_sensor_W_m2": "W/m²",
    }
    # segundo camino: lo que entra es lo que llega menos lo que se refleja (el campo E0 lleva E0²/2·eta1)
    llega = E0i**2 / (2.0 * eta1)
    verificado = math.isclose(P_trans_0, (1.0 - mod_rho**2) * llega, rel_tol=1e-9, abs_tol=1e-12 * llega)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "perdues.semiespacio", f"{clasificacion}, n={nr:.3f}-j{ni:.3f}, alpha={alpha:.2f} Np/m, ROE={roe:.2f}")
    traza.add(
        kind="metodo",
        rule="medis_perdues.analisi_complexa",
        label=f"Análisis General de Medio con Pérdidas ({clasificacion})",
        before=f"eps_r={eps_r}, tan_delta={tan_delta}, g={g_conductividad:.2e} S/m, f={frecuencia/1e9:.2f} GHz",
        after=f"n_tilde={nr:.3f}-j{ni:.3f}, alpha={alpha:.3f} Np/m, ROE={roe:.2f}, delta={skin_depth*1e6:.1f} um",
        why="Ecuaciones de Maxwell en régimen sinusoidal permanente con constante dieléctrica compleja.",
    )
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": ("Medio homogéneo e isotrópico", "Régimen armónico estacionario"),
    }
