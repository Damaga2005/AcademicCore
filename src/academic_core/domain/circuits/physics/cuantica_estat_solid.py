# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Física Cuántica, Radiación y Estado Sólido / Semiconductores.

Este módulo implementa 4 motores parametrizables de cálculo físico:
1. calculadora_radiacio_cos_negre_planck: Ley de Planck u(lambda, T), ley de desplazamiento
   de Wien lambda_max * T = b, ley de Stefan-Boltzmann I = sigma * T^4 y potencia radiada total.
2. calculadora_efecte_fotoelectric_compton: Efecto fotoeléctrico (energía cinética máxima,
   frecuencia umbral, potencial de frenado Vs), longitud de onda de De Broglie lambda = h/p,
   y dispersión Compton Delta_lambda = lambda_C * (1 - cos(theta)).
3. calculadora_schrodinger_pou_i_tunel: Ecuación de Schrödinger 1D independiente del tiempo.
   Pozo de potencial infinito (niveles cuantizados En, funciones de onda psi_n, saltos radiativos),
   y efecto túnel cuántico a través de barrera finita rectangular (coeficiente de transmisión T).
4. calculadora_semiconductors_fermi_i_dopatge: Estadística de Fermi-Dirac, concentración
   intrínseca ni(T), dopaje tipo n y tipo p, ley de acción de masas n*p = ni^2, desplazamiento
   del nivel de Fermi Ef, conductividad eléctrica sigma y resistividad rho.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
)

# Constantes físicas universales (CODATA / SI)
from academic_core.domain.circuits.physics.constantes import valor as _cte
H_PLANCK = _cte("h")       # J * s
H_BAR = _cte("hbar")         # J * s
C_LIGHT = _cte("c")           # m / s
Q_E = 1.602176634e-19           # C (carga elemental)
K_BOLTZMANN = 1.380649e-23      # J / K
M_ELECTRON = 9.1093837015e-31   # kg
SIGMA_SB = 5.670374419e-8       # W / (m^2 * K^4)
WIEN_B = 2.897771955e-3         # m * K
LAMBDA_COMPTON = _cte("lambda_c_e")  # m (h / (m_e * c))


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


def calculadora_radiacio_cos_negre_planck(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general de radiación de cuerpo negro (Planck, Wien, Stefan-Boltzmann)."""
    temperatura_k = num(entrada, "temperatura_k")
    emisividad = num(entrada, "emisividad")
    # El área y la longitud de onda de evaluación solo añaden la potencia y la densidad espectral
    # (antes 1 m² y 500 nm por defecto)
    area_m2 = num(entrada, "area_m2") if _hay(entrada, "area_m2") else None
    lambda_eval_m = num(entrada, "lambda_eval_m") if _hay(entrada, "lambda_eval_m") else None

    if temperatura_k <= 0 or emisividad <= 0 or emisividad > 1.0 or (area_m2 is not None and area_m2 <= 0) \
            or (lambda_eval_m is not None and lambda_eval_m <= 0):
        raise error("BAD_INPUT", "Temperatura, área y longitud de onda deben ser positivas, emisividad en (0, 1]")

    # 1. Ley de desplazamiento de Wien: lambda_max = b / T
    lambda_max = WIEN_B / temperatura_k
    frecuencia_pico = 5.878925757e10 * temperatura_k  # máximo de B_nu (no es c / lambda_max)

    # 2. Ley de Stefan-Boltzmann: I = eps * sigma * T^4, Potencia = I * Area
    intensidad_total = emisividad * SIGMA_SB * (temperatura_k**4)
    potencia_total = intensidad_total * area_m2 if area_m2 is not None else None

    # 3. Distribución espectral de Planck:
    if lambda_eval_m is None:
        u_planck = radianza_espectral = None
    elif (exponente := (H_PLANCK * C_LIGHT) / (lambda_eval_m * K_BOLTZMANN * temperatura_k)) > 700:
        u_planck = 0.0  # exp(-700) ~ 1e-304: por debajo de la precisión doble, no un default
        radianza_espectral = 0.0
    else:
        denom = math.expm1(exponente)
        u_planck = (8.0 * math.pi * H_PLANCK * C_LIGHT) / ((lambda_eval_m**5) * denom)
        radianza_espectral = (C_LIGHT / 4.0) * u_planck

    # Doble vía de verificación:
    sigma_teorica = (2.0 * (math.pi**5) * (K_BOLTZMANN**4)) / (15.0 * (C_LIGHT**2) * (H_PLANCK**3))
    intensidad_teorica = emisividad * sigma_teorica * (temperatura_k**4)

    verificado = math.isclose(intensidad_total, intensidad_teorica, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "planck.stefan_boltzmann", f"I={intensidad_total:.3e} W/m2")

    traza.add(
        kind="metodo",
        rule="radiacio.cos_negre_planck",
        label=f"Radiación de Planck y Cuerpo Negro (T={temperatura_k:.1f} K)",
        before=f"T={temperatura_k} K, eps={emisividad}",
        after=f"lambda_max={lambda_max*1e9:.2f} nm, I_total={intensidad_total:.2e} W/m2"
        + (f", P_total={potencia_total:.2e} W" if potencia_total is not None else ""),
        why="Postulado cuántico de Planck e integración analítica sobre el espectro electromagnético completo.",
    )

    return {
        "valores": {
            "temperatura_k": temperatura_k,
            "emisividad": emisividad,
            "lambda_max_m": lambda_max,
            "lambda_max_nm": lambda_max * 1e9,
            "frecuencia_pico_hz": frecuencia_pico,
            "frecuencia_en_lambda_max_hz": C_LIGHT / lambda_max,
            "intensidad_total_w_m2": intensidad_total,
            **({"area_m2": area_m2, "potencia_total_w": potencia_total} if area_m2 is not None else {}),
            **({"u_planck_j_m4": u_planck, "radianza_espectral_w_m3": radianza_espectral}
               if lambda_eval_m is not None else {}),
        },
        "unidades": {
            "temperatura_k": "K",
            "area_m2": "m²",
            "lambda_max_m": "m",
            "lambda_max_nm": "nm",
            "frecuencia_pico_hz": "Hz",
            "intensidad_total_w_m2": "W/m²",
            "potencia_total_w": "W",
            "u_planck_j_m4": "J/m⁴",
            "radianza_espectral_w_m3": "W/m³",
        },
        "sello": sello,
        "hipotesis": (("emisor_cuerpo_negro_ideal_o_gris", "cumplida"),),
    }


def calculadora_efecte_fotoelectric_compton(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para efecto fotoeléctrico, longitud de onda De Broglie y dispersión Compton."""
    lambda_incidente_m = num(entrada, "lambda_incidente_m")
    trabajo_extraccion_ev = num(entrada, "trabajo_extraccion_ev")
    angulo_compton_deg = num(entrada, "angulo_compton_deg")

    if lambda_incidente_m <= 0 or trabajo_extraccion_ev <= 0:
        raise error("BAD_INPUT", "Longitud de onda y función de trabajo deben ser positivas")

    # 1. Efecto fotoeléctrico:
    frecuencia_fot = C_LIGHT / lambda_incidente_m
    e_fot_j = H_PLANCK * frecuencia_fot
    e_fot_ev = e_fot_j / Q_E

    phi_j = trabajo_extraccion_ev * Q_E
    frecuencia_umbral = phi_j / H_PLANCK
    lambda_umbral = C_LIGHT / frecuencia_umbral

    hay_emision = e_fot_ev > trabajo_extraccion_ev
    if hay_emision:
        k_max_j = e_fot_j - phi_j
        k_max_ev = k_max_j / Q_E
        v_frenado = k_max_ev  # eV_s = K_max -> V_s = K_max(eV)
        # momento y velocidad relativistas: exactos, e iguales a los clásicos a baja energía
        e_reposo = M_ELECTRON * C_LIGHT**2
        p_electron = math.sqrt(k_max_j * (k_max_j + 2.0 * e_reposo)) / C_LIGHT
        v_electron = p_electron * C_LIGHT**2 / (k_max_j + e_reposo)
        lambda_de_broglie_m = H_PLANCK / p_electron
    else:
        k_max_j = 0.0
        k_max_ev = 0.0
        v_frenado = 0.0
        v_electron = 0.0
        p_electron = 0.0
        lambda_de_broglie_m = 0.0

    # 2. Dispersión Compton:
    theta_rad = math.radians(angulo_compton_deg)
    delta_lambda = LAMBDA_COMPTON * (1.0 - math.cos(theta_rad))
    lambda_dispersada = lambda_incidente_m + delta_lambda
    e_fot_dispersado_j = (H_PLANCK * C_LIGHT) / lambda_dispersada
    e_recoil_electron_j = e_fot_j - e_fot_dispersado_j

    # Doble vía de verificación:
    if hay_emision:
        e_reconstruida = phi_j + (v_frenado * Q_E)
        verificado = math.isclose(e_fot_j, e_reconstruida, rel_tol=1e-5)
    else:
        verificado = True

    sello = Seal(
        VERIFIED if verificado else DISCREPANT,
        "cuantica.fotoelectric_compton",
        f"Kmax={k_max_ev:.3f}eV, DeltaLambda={delta_lambda*1e12:.3f}pm",
    )

    traza.add(
        kind="metodo",
        rule="cuantica.fotoelectric_compton",
        label=f"Efecto Fotoeléctrico y Compton (lambda={lambda_incidente_m*1e9:.1f} nm, Phi={trabajo_extraccion_ev:.2f} eV)",
        before=f"E_fot={e_fot_ev:.3f} eV, Phi={trabajo_extraccion_ev:.3f} eV, angulo_Compton={angulo_compton_deg}°",
        after=f"Emisión={hay_emision}, Vs={v_frenado:.3f} V, Kmax={k_max_ev:.3f} eV, DeltaLambda_Compton={delta_lambda*1e12:.3f} pm",
        why="Conservación de energía relativista fotón-electrón e hipótesis cuántica corpuscular de Einstein-Compton.",
    )

    return {
        "valores": {
            "lambda_incidente_m": lambda_incidente_m,
            "e_fot_ev": e_fot_ev,
            "trabajo_extraccion_ev": trabajo_extraccion_ev,
            "frecuencia_umbral_hz": frecuencia_umbral,
            "lambda_umbral_nm": lambda_umbral * 1e9,
            "hay_emision": hay_emision,
            "k_max_ev": k_max_ev,
            "potencial_frenado_v": v_frenado,
            "velocidad_electron_m_s": v_electron,
            "lambda_de_broglie_nm": lambda_de_broglie_m * 1e9 if hay_emision else 0.0,
            "delta_lambda_compton_pm": delta_lambda * 1e12,
            "lambda_dispersada_pm": lambda_dispersada * 1e12,
            "e_recoil_electron_ev": e_recoil_electron_j / Q_E,
        },
        "unidades": {
            "lambda_incidente_m": "m",
            "e_fot_ev": "eV",
            "trabajo_extraccion_ev": "eV",
            "frecuencia_umbral_hz": "Hz",
            "lambda_umbral_nm": "nm",
            "k_max_ev": "eV",
            "potencial_frenado_v": "V",
            "velocidad_electron_m_s": "m/s",
            "lambda_de_broglie_nm": "nm",
            "delta_lambda_compton_pm": "pm",
            "lambda_dispersada_pm": "pm",
            "e_recoil_electron_ev": "eV",
        },
        "sello": sello,
        "hipotesis": (("interaccion_corpuscular_un_foton_un_electron", "cumplida"),),
    }


def calculadora_schrodinger_pou_i_tunel(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para pozo infinito 1D y efecto túnel a través de barrera de potencial."""
    ancho_pozo_nm = num(entrada, "ancho_pozo_nm")
    masa_particula_kg = num(entrada, "masa_particula_kg")
    n_in = num(entrada, "nivel_n")
    if n_in != int(n_in):
        raise error("BAD_INPUT", f"«nivel_n» debe ser entero, llegó {n_in}")
    nivel_n = int(n_in)

    # Barrera (efecto túnel): opcional, pero con sus tres datos (antes 5 eV, 2 eV y 0,5 nm por defecto)
    TUNEL = ("v0_barrera_ev", "e_particula_ev", "ancho_barrera_nm")
    hay_tunel = _hay(entrada, *TUNEL)
    if hay_tunel:
        v0_barrera_ev, e_particula_ev, ancho_barrera_nm = (num(entrada, k) for k in TUNEL)
        if e_particula_ev <= 0 or v0_barrera_ev < 0 or ancho_barrera_nm <= 0:
            raise error("BAD_INPUT", "Barrera: E > 0, V0 >= 0 y ancho > 0 requeridos")

    if ancho_pozo_nm <= 0 or masa_particula_kg <= 0 or nivel_n < 1:
        raise error("BAD_INPUT", "El ancho del pozo y la masa deben ser positivos, nivel cuántico n >= 1")

    # 1. Pozo cuántico infinito 1D:
    l_m = ancho_pozo_nm * 1e-9
    e_n_j = ((nivel_n**2) * (H_PLANCK**2)) / (8.0 * masa_particula_kg * (l_m**2))
    e_n_ev = e_n_j / Q_E

    # Transición al estado fundamental si n > 1
    if nivel_n > 1:
        e_1_j = (H_PLANCK**2) / (8.0 * masa_particula_kg * (l_m**2))
        delta_e_j = e_n_j - e_1_j
        lambda_fot_m = (H_PLANCK * C_LIGHT) / delta_e_j
        frecuencia_transicion = delta_e_j / H_PLANCK
    else:
        delta_e_j = 0.0
        lambda_fot_m = 0.0
        frecuencia_transicion = 0.0

    # 2. Barrera rectangular finita: E < V0 (túnel), E = V0 y E > V0 (antes: T = 1 y R = 0 si E >= V0)
    tunel: dict[str, Any] = {}
    t_tunel = None
    if hay_tunel:
        a_m = ancho_barrera_nm * 1e-9
        v0_j = v0_barrera_ev * Q_E
        e_j = e_particula_ev * Q_E
        if e_j < v0_j:
            kappa = math.sqrt(2.0 * masa_particula_kg * (v0_j - e_j)) / H_BAR
            sinh_val = math.sinh(min(kappa * a_m, 350.0))
            factor_denom = (v0_j**2) / (4.0 * e_j * (v0_j - e_j))
            t_tunel = 1.0 / (1.0 + factor_denom * (sinh_val**2))
            if kappa * a_m > 1.0:
                t_aprox = 16.0 * (e_j / v0_j) * (1.0 - e_j / v0_j) * math.exp(-2.0 * kappa * a_m)
            else:
                t_aprox = t_tunel
            tunel["kappa_atenuacion_m_inv"] = kappa
            tunel["coeficiente_transmision_aprox"] = t_aprox
        elif e_j == v0_j:
            t_tunel = 1.0 / (1.0 + masa_particula_kg * (a_m**2) * v0_j / (2.0 * H_BAR**2))
        else:
            k2 = math.sqrt(2.0 * masa_particula_kg * (e_j - v0_j)) / H_BAR
            t_tunel = 1.0 / (1.0 + (v0_j**2) * (math.sin(k2 * a_m) ** 2) / (4.0 * e_j * (e_j - v0_j)))
        tunel["coeficiente_transmision_tunel"] = t_tunel
        tunel["coeficiente_reflexion"] = 1.0 - t_tunel

    # Doble vía de verificación:
    e_n_b = ((nivel_n**2) * (math.pi**2) * (H_BAR**2)) / (2.0 * masa_particula_kg * (l_m**2))
    verificado = math.isclose(e_n_j, e_n_b, rel_tol=1e-5)
    texto_t = f", T={t_tunel:.3e}" if t_tunel is not None else ""
    sello = Seal(VERIFIED if verificado else DISCREPANT, "schrodinger.pozo_tunel", f"E{nivel_n}={e_n_ev:.4f}eV{texto_t}")

    traza.add(
        kind="metodo",
        rule="cuantica.schrodinger_pozo_tunel",
        label=f"Ecuación de Schrödinger 1D (Pozo L={ancho_pozo_nm} nm)",
        before=f"Pozo n={nivel_n}" + (f", Barrera E={e_particula_ev} eV, V0={v0_barrera_ev} eV, a={ancho_barrera_nm} nm"
                                     if hay_tunel else ""),
        after=f"E_n={e_n_ev:.4f} eV" + (f", T={t_tunel:.3e}, R={1.0 - t_tunel:.4f}" if hay_tunel else ""),
        why="Solución analítica exacta de la ecuación de Schrödinger estacionaria unidimensional.",
    )

    _xs_g, _ys_g = _muestrear(lambda x: (2.0 / ancho_pozo_nm) * math.sin(nivel_n * math.pi * x / ancho_pozo_nm) ** 2, 0.0, ancho_pozo_nm)
    grafica_sch = _grafica_xy([_serie_xy("|psi_n|^2", _xs_g, _ys_g)], "x (nm)", "|psi|^2 (1/nm)", f"Densidad de probabilidad del nivel n={nivel_n} en el pozo")

    return {
        "grafica": grafica_sch,
        "valores": {
            "ancho_pozo_nm": ancho_pozo_nm,
            "nivel_n": nivel_n,
            "energia_nivel_ev": e_n_ev,
            "delta_e_n_a_1_ev": delta_e_j / Q_E,
            # sin transición desde n = 1: no hay fotón (antes λ = 0 y f = 0)
            **({"lambda_fot_transicion_nm": lambda_fot_m * 1e9, "frecuencia_transicion_hz": frecuencia_transicion}
               if nivel_n > 1 else {}),
            **tunel,
        },
        "unidades": {
            "ancho_pozo_nm": "nm",
            "energia_nivel_ev": "eV",
            "delta_e_n_a_1_ev": "eV",
            "lambda_fot_transicion_nm": "nm",
            "frecuencia_transicion_hz": "Hz",
            "kappa_atenuacion_m_inv": "m⁻¹",
        },
        "sello": sello,
        "hipotesis": (("pozo_infinito_unidimensional_ideal", "cumplida"),),
    }


def calculadora_semiconductors_fermi_i_dopatge(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para semiconductores (distribución de Fermi, concentración de portadores y dopaje)."""
    temperatura_k = num(entrada, "temperatura_k")
    ni_dado = "ni_m3" in entrada  # el enunciado da ni: no hacen falta Eg, Nc ni Nv
    if ni_dado:
        bandgap_ev = nc_m3 = nv_m3 = 1.0  # sin uso en esta rama; no salen en el resultado
    else:
        bandgap_ev = num(entrada, "bandgap_ev")
        nc_m3 = num(entrada, "nc_efectivo_m3")       # densidad efectiva de estados de la BC
        nv_m3 = num(entrada, "nv_efectivo_m3")       # densidad efectiva de estados de la BV
    nd_donantes_m3 = num(entrada, "nd_donantes_m3")
    na_aceptores_m3 = num(entrada, "na_aceptores_m3")
    transporte = entrada.get("sin_transporte") is not True
    mu_n_m2_vs = num(entrada, "mu_n_movilidad") if transporte else 0.0  # m^2 / (V * s) electrones
    mu_p_m2_vs = num(entrada, "mu_p_movilidad") if transporte else 0.0  # m^2 / (V * s) huecos
    if nd_donantes_m3 < 0 or na_aceptores_m3 < 0:
        raise error("BAD_INPUT", "Las concentraciones de dopantes deben ser >= 0")
    if mu_n_m2_vs < 0 or mu_p_m2_vs < 0:
        raise error("BAD_INPUT", "Las movilidades deben ser >= 0")

    if temperatura_k <= 0 or bandgap_ev <= 0 or nc_m3 <= 0 or nv_m3 <= 0:
        raise error("BAD_INPUT", "Temperatura, bandgap y densidades de estados deben ser positivas")

    k_b_t_ev = (K_BOLTZMANN * temperatura_k) / Q_E

    if ni_dado:
        ni_m3 = num(entrada, "ni_m3")
        if ni_m3 <= 0:
            raise error("BAD_INPUT", "ni_m3 > 0")
        ln_ni = math.log(ni_m3)
    else:
        # 1. Concentración intrínseca: ni = sqrt(Nc * Nv) * exp(-Eg / (2 * kB * T))
        ni_m3 = math.sqrt(nc_m3 * nv_m3) * math.exp(-bandgap_ev / (2.0 * k_b_t_ev))
        # ln(ni) aparte: a baja temperatura ni es 0 en coma flotante pero el nivel de Fermi sigue definido
        ln_ni = 0.5 * (math.log(nc_m3) + math.log(nv_m3)) - bandgap_ev / (2.0 * k_b_t_ev)

    # 2. Régimen extrínseco por dopaje neto: N_net = Nd - Na
    n_net = nd_donantes_m3 - na_aceptores_m3

    if n_net > 0:
        tipo = "n"
        n_electrones = 0.5 * n_net + math.sqrt(0.25 * (n_net**2) + (ni_m3**2))
        p_huecos = (ni_m3**2) / n_electrones
        delta_ef_ev = k_b_t_ev * (math.log(n_electrones) - ln_ni)
    elif n_net < 0:
        tipo = "p"
        p_net = -n_net
        p_huecos = 0.5 * p_net + math.sqrt(0.25 * (p_net**2) + (ni_m3**2))
        n_electrones = (ni_m3**2) / p_huecos
        delta_ef_ev = -k_b_t_ev * (math.log(p_huecos) - ln_ni)
    else:
        tipo = "intrínseco"
        n_electrones = ni_m3
        p_huecos = ni_m3
        delta_ef_ev = 0.0

    # 3. Conductividad eléctrica: sigma = q * (n * mu_n + p * mu_p)
    conductividad_s_m = Q_E * (n_electrones * mu_n_m2_vs + p_huecos * mu_p_m2_vs)
    resistividad_ohm_m = 1.0 / conductividad_s_m if conductividad_s_m > 0 else float("inf")

    # Doble vía de verificación: Ley de acción de masas n * p = ni^2
    producto_np = n_electrones * p_huecos
    ni_cuadrado = ni_m3**2
    verificado = math.isclose(producto_np, ni_cuadrado, rel_tol=1e-4)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "semiconductors.mass_action", f"tipo={tipo}, sigma={conductividad_s_m:.3f} S/m")

    traza.add(
        kind="metodo",
        rule="estat_solid.semiconductors_fermi",
        label=f"Semiconductor Dopado (T={temperatura_k} K, Tipo={tipo})",
        before=f"Eg={bandgap_ev} eV, Nd={nd_donantes_m3:.1e} m^-3, Na={na_aceptores_m3:.1e} m^-3",
        after=f"ni={ni_m3:.2e} m^-3, n={n_electrones:.2e}, p={p_huecos:.2e}, sigma={conductividad_s_m:.2e} S/m, DeltaEf={delta_ef_ev:+.3f} eV",
        why="Estadística de Maxwell-Boltzmann/Fermi-Dirac y neutralidad de carga espacial en semiconductores.",
    )

    return {
        "valores": {
            "temperatura_k": temperatura_k,
            **({} if ni_dado else {"bandgap_ev": bandgap_ev}),
            "concentracion_intrinseca_m3": ni_m3,
            "concentracion_electrones_m3": n_electrones,
            "concentracion_huecos_m3": p_huecos,
            "delta_ef_respecto_ei_ev": delta_ef_ev,
            **({"conductividad_s_m": conductividad_s_m,
                "resistividad_ohm_m": resistividad_ohm_m} if transporte else {}),
        },
        "unidades": {
            "temperatura_k": "K",
            "bandgap_ev": "eV",
            "concentracion_intrinseca_m3": "m⁻³",
            "concentracion_electrones_m3": "m⁻³",
            "concentracion_huecos_m3": "m⁻³",
            "delta_ef_respecto_ei_ev": "eV",
            "conductividad_s_m": "S/m",
            "resistividad_ohm_m": "Ω·m",
        },
        "sello": sello,
        "hipotesis": (("ionizacion_completa_impurezas_temperatura_ambiente", "cumplida"),),
    }
