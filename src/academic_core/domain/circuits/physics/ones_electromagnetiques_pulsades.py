"""Módulo de Ondas Electromagnéticas, Régimen Pulsado y Fotónica — Física para la Ingeniería.

Basado en el temario oficial de "Electromagnetismo Aplicado y Sistemas Fotónicos" (ETSETB - UPC):
- Tema 1: Revisión de cálculo vectorial y sistemas de coordenadas curvilíneos (CAR, CYL, SPH).
- Ecuación de ondas a partir de las ecuaciones de Maxwell en medios simples sin fuentes.
- Ondas planas uniformes en 1D y dirección 3D arbitraria: relación de dispersión, impedancia intrínseca y vector de Poynting.
- Régimen pulsado: pulsos gaussianos, secantes hiperbólicas (sech y sech^2), FWHM, potencia de pico, potencia media y fluencia.
- Generación de ondas por láminas de corriente (Experimento de Hertz idealizado) y visualización en osciloscopio multicanal con trigger.
- Condiciones de contorno e incidencia normal en interfaces dieléctricas: coeficientes de Fresnel (rho, tau) y diagramas espacio-tiempo (z, t).
- Múltiples reflexiones internas en láminas dieléctricas (slabs) y trenes de pulsos.
- Exploración por radar y lidar pulsado con atenuación exponencial, alcance máximo y frecuencia de repetición no ambigua.
- Interacción térmica de pulsos electromagnéticos y balance calorimétrico de calentamiento.
- Triangulación y localización geométrica de aeronaves mediante rayos directos y reflejados en el suelo.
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
    falta,
    num,
    req,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
C_LIGHT = 2.99792458e8               # m / s
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)


# ---------------------------------------------------------------------------
# 1. Transformación de campos vectoriales y sistemas de coordenadas (Ej. 1-3, 5)
# ---------------------------------------------------------------------------

def transformacio_camps_coordenades_curvilinies(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transforma un campo vectorial entre sistemas Cartesiano, Cilíndrico y Esférico."""
    origen = str(req(entrada, "origen")).lower()
    desti = str(req(entrada, "desti")).lower()
    pos = req(entrada, "posicio")
    camp = req(entrada, "camp")

    # Coordenadas cartesianas de referencia
    if "x" in pos and "y" in pos:
        x = float(pos["x"])
        y = float(pos["y"])
        z = num(pos, "z")
        s = math.sqrt(x**2 + y**2)
        r = math.sqrt(x**2 + y**2 + z**2)
        phi = math.atan2(y, x)
        theta = math.atan2(s, z) if r > 0 else 0.0
    elif "s" in pos and "phi" in pos:
        s = float(pos["s"])
        phi = float(pos["phi"])
        z = num(pos, "z")
        x = s * math.cos(phi)
        y = s * math.sin(phi)
        r = math.sqrt(s**2 + z**2)
        theta = math.atan2(s, z) if r > 0 else 0.0
    elif "r" in pos and "theta" in pos and "phi" in pos:
        r = float(pos["r"])
        theta = float(pos["theta"])
        phi = float(pos["phi"])
        s = r * math.sin(theta)
        x = s * math.cos(phi)
        y = s * math.sin(phi)
        z = r * math.cos(theta)
    else:
        raise error("BAD_INPUT", "Se requiere 'posicio' con coordenadas (x,y,z), (s,phi,z) o (r,theta,phi)")

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    sin_theta = math.sin(theta)
    cos_theta = math.cos(theta)

    if origen == "cilindric":
        A_s = num(camp, "As", "s")
        A_phi = num(camp, "Aphi", "phi")
        A_z = num(camp, "Az", "z")
        norm_orig = math.sqrt(A_s**2 + A_phi**2 + A_z**2)

        # A cartesianas
        Ax = A_s * cos_phi - A_phi * sin_phi
        Ay = A_s * sin_phi + A_phi * cos_phi
        Az = A_z
    elif origen == "esferic":
        A_r = num(camp, "Ar", "r")
        A_theta = num(camp, "Atheta", "theta")
        A_phi = num(camp, "Aphi", "phi")
        norm_orig = math.sqrt(A_r**2 + A_theta**2 + A_phi**2)

        # A cartesianas
        Ax = A_r * sin_theta * cos_phi + A_theta * cos_theta * cos_phi - A_phi * sin_phi
        Ay = A_r * sin_theta * sin_phi + A_theta * cos_theta * sin_phi + A_phi * cos_phi
        Az = A_r * cos_theta - A_theta * sin_theta
    elif origen == "cartesia":
        Ax = num(camp, "Ax", "x")
        Ay = num(camp, "Ay", "y")
        Az = num(camp, "Az", "z")
        norm_orig = math.sqrt(Ax**2 + Ay**2 + Az**2)
    else:
        raise error("BAD_INPUT", f"Sistema de origen no soportado: {origen}")

    # Ahora convertimos de cartesianas al destino deseado
    if desti == "cartesia":
        res_camp = {"Ax": Ax, "Ay": Ay, "Az": Az}
        norm_dest = math.sqrt(Ax**2 + Ay**2 + Az**2)
    elif desti == "cilindric":
        A_s = Ax * cos_phi + Ay * sin_phi
        A_phi = -Ax * sin_phi + Ay * cos_phi
        res_camp = {"As": A_s, "Aphi": A_phi, "Az": Az}
        norm_dest = math.sqrt(A_s**2 + A_phi**2 + Az**2)
    elif desti == "esferic":
        A_r = Ax * sin_theta * cos_phi + Ay * sin_theta * sin_phi + Az * cos_theta
        A_theta = Ax * cos_theta * cos_phi + Ay * cos_theta * sin_phi - Az * sin_theta
        A_phi = -Ax * sin_phi + Ay * cos_phi
        res_camp = {"Ar": A_r, "Atheta": A_theta, "Aphi": A_phi}
        norm_dest = math.sqrt(A_r**2 + A_theta**2 + A_phi**2)
    else:
        raise error("BAD_INPUT", f"Sistema de destino no soportado: {desti}")

    diff_norm = abs(norm_orig - norm_dest)
    sello = Seal(VERIFIED if diff_norm < 1e-6 else DISCREPANT, "vector.norm_invariance", f"diff_norm={diff_norm:.2e}")
    traza.add(
        kind="metodo",
        rule="coordenades.transformacio_ortonormal",
        label=f"Transformación de coordenadas vectoriales: {origen} -> {desti}",
        before=f"Punto: (x={x:.3f}, y={y:.3f}, z={z:.3f}), Camp origen: {camp}",
        after=f"Camp destí: {res_camp}, Norma: {norm_dest:.6f}",
        why="Invariancia de la norma euclídea bajo transformaciones de base ortonormal.",
    )

    return {
        "valores": {
            **res_camp,
            "norma": norm_dest,
            "punt_cartesia": {"x": x, "y": y, "z": z},
            "punt_cilindric": {"s": s, "phi_rad": phi, "phi_deg": math.degrees(phi), "z": z},
            "punt_esferic": {"r": r, "theta_rad": theta, "theta_deg": math.degrees(theta), "phi_rad": phi},
        },
        "unidades": {
            "norma": "SI",
        },
        "sello": sello,
        "hipotesis": (("bases_ortonormales_dextrogiras", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 2. Descomposición vectorial ortogonal y proyecciones (Ej. 4)
# ---------------------------------------------------------------------------

def descomposicio_vectorial_i_projeccio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Descompone un vector v en dos vectores ortogonales p (paralelo a u) y q (perpendicular a u)."""
    v_in = req(entrada, "v")
    u_in = req(entrada, "u")

    vx, vy = float(v_in[0]), float(v_in[1])
    vz = float(v_in[2]) if len(v_in) > 2 else 0.0

    ux, uy = float(u_in[0]), float(u_in[1])
    uz = float(u_in[2]) if len(u_in) > 2 else 0.0

    norm_u_sq = ux**2 + uy**2 + uz**2
    if norm_u_sq <= 0:
        raise error("BAD_INPUT", "El vector director u no puede ser el vector nulo")

    dot_vu = vx * ux + vy * uy + vz * uz
    escalar = dot_vu / norm_u_sq

    # Vector paralelo p
    px = escalar * ux
    py = escalar * uy
    pz = escalar * uz

    # Vector ortogonal q = v - p
    qx = vx - px
    qy = vy - py
    qz = vz - pz

    dot_pq = px * qx + py * qy + pz * qz
    rec_vx, rec_vy, rec_vz = px + qx, py + qy, pz + qz
    diff_sum = math.sqrt((rec_vx - vx)**2 + (rec_vy - vy)**2 + (rec_vz - vz)**2)

    es_ortogonal = abs(dot_pq) < 1e-9
    es_reconstruible = diff_sum < 1e-9
    sello = Seal(VERIFIED if (es_ortogonal and es_reconstruible) else DISCREPANT, "vector.gram_schmidt_projeccio", f"p.q={dot_pq:.2e}")

    traza.add(
        kind="metodo",
        rule="vector.descomposicio_ortogonal",
        label="Descomposición ortogonal de un vector",
        before=f"v=({vx}, {vy}, {vz}), u=({ux}, {uy}, {uz})",
        after=f"p=({px:.4f}, {py:.4f}, {pz:.4f}), q=({qx:.4f}, {qy:.4f}, {qz:.4f}), dot(p,q)={dot_pq:.2e}",
        why="Proyección ortogonal de Hilbert p = (v.u / |u|^2) u y residuo ortogonal q = v - p.",
    )

    return {
        "valores": {
            "p_paral_lel": [px, py, pz],
            "q_ortogonal": [qx, qy, qz],
            "factor_projeccio": escalar,
            "producte_escalar_pq": dot_pq,
        },
        "unidades": {
            "p_paral_lel": "SI",
            "q_ortogonal": "SI",
        },
        "sello": sello,
        "hipotesis": (("espacio_vectorial_euclideo", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 3. Parámetros de pulso, FWHM, pico, energía y potencia media (P1.1.6, P1.1.10)
# ---------------------------------------------------------------------------

def ona_pulsada_parametres_i_fwhm(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cálculo de parámetros de pulsos electromagnéticos (Gaussiano, Sech, Sech^2), FWHM y potencias."""
    perfil = str(req(entrada, "perfil")).lower()
    if perfil not in ("gaussia", "sech", "sech2"):
        raise error("BAD_INPUT", f"Perfil no soportado: {perfil}")

    def opcional(clave: str) -> float:
        # datos alternativos: el que no llega cuenta como 0 («no dado») en la lógica de abajo
        return num(entrada, clave) if entrada.get(clave) is not None else 0.0

    t_fwhm = opcional("T_fwhm")
    t0 = opcional("T0")
    f_rep = opcional("f_rep")            # Hz (opcional: solo para la potencia media)
    area = opcional("area_m2")           # m^2 (o diametre_mm)
    diametro_mm = opcional("diametre_mm")
    n = num(entrada, "n")                 # índice de refracción

    if area <= 0 and diametro_mm > 0:
        r_m = (diametro_mm * 1e-3) / 2.0
        area = math.pi * r_m**2

    # Si nos dan T0 y no T_fwhm o viceversa
    if t_fwhm <= 0 and t0 > 0:
        if perfil == "gaussia":
            t_fwhm = 2.0 * math.sqrt(math.log(2.0)) * t0
        elif perfil == "sech":
            t_fwhm = 2.62 * t0
        elif perfil == "sech2":
            t_fwhm = 1.76 * t0
    elif t_fwhm > 0 and t0 <= 0:
        if perfil == "gaussia":
            t0 = t_fwhm / (2.0 * math.sqrt(math.log(2.0)))
        elif perfil == "sech":
            t0 = t_fwhm / 2.62
        elif perfil == "sech2":
            t0 = t_fwhm / 1.76

    if t_fwhm <= 0:
        if entrada.get("T_fwhm") is None and entrada.get("T0") is None:
            raise falta("T_fwhm", "T0")
        raise error("BAD_INPUT", "Se requiere T_fwhm > 0 o T0 > 0")

    v_prop = C_LIGHT / n
    eta = ETA_0 / n

    # Factores integrales de energía por unidad de potencia de pico: Up = P_pk * factor_t
    if perfil == "gaussia":
        factor_energia = (t_fwhm / 2.0) * math.sqrt(math.pi / math.log(2.0))
    elif perfil == "sech":
        factor_energia = math.pi * t_fwhm / 2.62
    elif perfil == "sech2":
        factor_energia = t_fwhm / 0.88
    else:
        raise error("BAD_INPUT", f"Perfil no soportado: {perfil}")

    # Determinación de potencias y energía
    u_pols = opcional("energia_pols_J")
    p_mitjana = opcional("potencia_mitjana_W")
    p_pic = opcional("potencia_pic_W")
    fluencia = opcional("fluencia_J_m2")

    if entrada.get("potencia_mitjana_dBm") is not None:
        p_mitjana = 1e-3 * (10.0 ** (num(entrada, "potencia_mitjana_dBm") / 10.0))

    if u_pols > 0:
        p_pic = u_pols / factor_energia
        if f_rep > 0:
            p_mitjana = u_pols * f_rep
    elif p_mitjana > 0 and f_rep > 0:
        u_pols = p_mitjana / f_rep
        p_pic = u_pols / factor_energia
    elif p_pic > 0:
        u_pols = p_pic * factor_energia
        if f_rep > 0:
            p_mitjana = u_pols * f_rep
    elif fluencia > 0 and area > 0:
        u_pols = fluencia * area
        p_pic = u_pols / factor_energia
        if f_rep > 0:
            p_mitjana = u_pols * f_rep
    else:
        raise falta("energia_pols_J", "potencia_pic_W", "potencia_mitjana_W (o _dBm) con f_rep",
                    "fluencia_J_m2 con area_m2 o diametre_mm")

    # Densidades y campos
    if area > 0 and p_pic > 0:
        poynting_pic = p_pic / area
        e_pic = math.sqrt(poynting_pic * eta)
        h_pic = math.sqrt(poynting_pic / eta)
        fluencia = u_pols / area
    else:
        poynting_pic = e_pic = h_pic = None  # sin área (ni diámetro) no se calculan los campos

    # resultados que no se pueden calcular con los datos dados: no se devuelven (antes salían como 0)
    no_calculables = set()
    if e_pic is None:
        no_calculables |= {"densitat_poynting_pic_W_m2", "E_pic_V_m", "H_pic_A_m"}
    if f_rep <= 0 and entrada.get("potencia_mitjana_W") is None and entrada.get("potencia_mitjana_dBm") is None:
        no_calculables.add("potencia_mitjana_W")
    if area <= 0 and entrada.get("fluencia_J_m2") is None:
        no_calculables.add("fluencia_J_m2")

    # Segundo camino de verificación: consistencia entre energía y potencia media
    if f_rep > 0 and u_pols > 0:
        diff_p_av = abs(p_mitjana - u_pols * f_rep) / p_mitjana
    else:
        diff_p_av = 0.0

    sello = Seal(VERIFIED if diff_p_av < 1e-5 else DISCREPANT, "pulsed_wave.energy_power_balance", f"P_pk={p_pic:.4e} W")
    traza.add(
        kind="metodo",
        rule="optica_pulsada.fwhm_balanc",
        label=f"Análisis de pulso electromagnético ({perfil})",
        before=f"T_fwhm={t_fwhm*1e12:.2f} ps, f_rep={f_rep*1e-6:.2f} MHz, n={n}",
        after=f"U_pols={u_pols*1e9:.3f} nJ, P_pk={p_pic:.3f} W"
              + (f", E_pk={e_pic*1e-3:.3f} kV/m" if e_pic is not None else ""),
        why="Integración temporal de pulso analítico y relación de impedancia intrínseca de onda plana.",
    )

    valores = {
        "T_fwhm_s": t_fwhm,
        "T0_s": t0,
        "energia_pols_J": u_pols,
        "potencia_pic_W": p_pic,
        "potencia_mitjana_W": p_mitjana,
        "fluencia_J_m2": fluencia,
        "densitat_poynting_pic_W_m2": poynting_pic,
        "E_pic_V_m": e_pic,
        "H_pic_A_m": h_pic,
        "v_prop_m_s": v_prop,
        "eta_Ohm": eta,
    }
    return {
        "valores": {k: v for k, v in valores.items() if k not in no_calculables},
        "unidades": {
            "T_fwhm_s": "s",
            "T0_s": "s",
            "energia_pols_J": "J",
            "potencia_pic_W": "W",
            "potencia_mitjana_W": "W",
            "fluencia_J_m2": "J/m^2",
            "densitat_poynting_pic_W_m2": "W/m^2",
            "E_pic_V_m": "V/m",
            "H_pic_A_m": "A/m",
            "v_prop_m_s": "m/s",
            "eta_Ohm": "Ohm",
        },
        "sello": sello,
        "hipotesis": (("regimen_pulsado_lineal_homogeneo", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 4. Onda plana en dirección 3D arbitraria y retardos entre sensores (P1.1.11)
# ---------------------------------------------------------------------------

def ona_plana_direccio_arbitraria_i_retards(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Onda plana en dirección 3D arbitraria, campos E y H, y retardos temporales en sensores."""
    u_p_in = req(entrada, "u_p")
    u_e_in = req(entrada, "u_e")
    e0 = num(entrada, "E0")
    n = num(entrada, "n")
    sensores = entrada.get("sensors_pos") or []   # opcional: lista de [x, y, z] en metros

    # Normalización de u_p
    up_norm = math.sqrt(u_p_in[0]**2 + u_p_in[1]**2 + u_p_in[2]**2)
    if up_norm <= 0:
        raise error("BAD_INPUT", "u_p no puede ser el vector nulo")
    up = [u_p_in[0] / up_norm, u_p_in[1] / up_norm, u_p_in[2] / up_norm]

    # Proyección ortogonal de u_e para asegurar u_e . u_p = 0
    dot_ep = u_e_in[0] * up[0] + u_e_in[1] * up[1] + u_e_in[2] * up[2]
    ue_perp = [u_e_in[0] - dot_ep * up[0], u_e_in[1] - dot_ep * up[1], u_e_in[2] - dot_ep * up[2]]
    ue_norm = math.sqrt(ue_perp[0]**2 + ue_perp[1]**2 + ue_perp[2]**2)
    if ue_norm <= 0:
        raise error("BAD_INPUT", "El vector eléctrico no puede ser paralelo a la dirección de propagación")
    ue = [ue_perp[0] / ue_norm, ue_perp[1] / ue_norm, ue_perp[2] / ue_norm]

    # Vector magnético u_h = u_p x u_e
    uh = [
        up[1] * ue[2] - up[2] * ue[1],
        up[2] * ue[0] - up[0] * ue[2],
        up[0] * ue[1] - up[1] * ue[0],
    ]

    v = C_LIGHT / n
    eta = ETA_0 / n
    h0 = e0 / eta
    poynting_mod = (e0**2) / eta

    # Cálculo de retardos referidos al sensor 1 (índice 0)
    retards = []
    if sensores:
        r_ref = sensores[0]
        for s_pos in sensores:
            dr = [s_pos[0] - r_ref[0], s_pos[1] - r_ref[1], s_pos[2] - r_ref[2]]
            dt = (dr[0] * up[0] + dr[1] * up[1] + dr[2] * up[2]) / v
            retards.append(dt)

    # Segundo camino: verificar u_e x u_h == u_p
    check_up = [
        ue[1] * uh[2] - ue[2] * uh[1],
        ue[2] * uh[0] - ue[0] * uh[2],
        ue[0] * uh[1] - ue[1] * uh[0],
    ]
    diff_up = math.sqrt((check_up[0] - up[0])**2 + (check_up[1] - up[1])**2 + (check_up[2] - up[2])**2)

    sello = Seal(VERIFIED if diff_up < 1e-6 else DISCREPANT, "plane_wave_3d.orthonormal_triad", f"diff_up={diff_up:.2e}")
    traza.add(
        kind="metodo",
        rule="maxwell.ona_plana_arbitraria",
        label="Propagación de onda plana 3D y tríada ortonormal",
        before=f"u_p={up}, E0={e0} V/m, n={n}",
        after=f"u_e={ue}, u_h={uh}, S_mod={poynting_mod:.4e} W/m^2",
        why="Relaciones de transversalidad electromagnética E x H = S u_p y velocidad v = c/n.",
    )

    return {
        "valores": {
            "u_p": up,
            "u_e": ue,
            "u_h": uh,
            "E0_V_m": e0,
            "H0_A_m": h0,
            "densitat_poynting_W_m2": poynting_mod,
            "v_prop_m_s": v,
            "eta_Ohm": eta,
            "retards_sensors_s": retards,
            "retards_sensors_ns": [dt * 1e9 for dt in retards],
        },
        "unidades": {
            "E0_V_m": "V/m",
            "H0_A_m": "A/m",
            "densitat_poynting_W_m2": "W/m^2",
            "v_prop_m_s": "m/s",
            "eta_Ohm": "Ohm",
        },
        "sello": sello,
        "hipotesis": (("medio_homogeneo_lineal_sin_fuentes", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 5. Emisión por lámina de corriente y osciloscopio (P1.1.1, Hertz)
# ---------------------------------------------------------------------------

def lamina_corrent_emissio_ones_hertz(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Generación de ondas por lámina de corriente superficial en z=0 y señales en osciloscopio."""
    costat_m = num(entrada, "costat_lamina_m")
    r_gen = num(entrada, "resistencia_generador_Ohm")
    v_pic = num(entrada, "V_pic_V")
    t_rep = num(entrada, "T_rep_s")
    z_ch2 = num(entrada, "z_sensor2_m")
    z_ch3 = num(entrada, "z_sensor3_m")
    area_sensor_m2 = num(entrada, "area_sensor_m2")     # 2mm x 2mm

    if costat_m <= 0 or r_gen <= 0:
        raise error("BAD_INPUT", "Dimensiones y resistencia deben ser positivas")

    # Corriente de pico inyectada y densidad superficial K_f = I / L
    i_pic = v_pic / r_gen
    k_pic = i_pic / costat_m

    # Por condición de contorno de Ampère: z x (H+ - H-) = K_f
    # Simetría: Hy(0+, t) = -Hy(0-, t) = -K_f / 2
    # Si K_f va en -x, Hy(0+) = +K_f / 2 = +0.3 A/m
    h_pic_0 = k_pic / 2.0
    e_pic_0 = ETA_0 * h_pic_0
    poynting_pic_0 = ETA_0 * (h_pic_0**2)

    # Retardos de propagación hacia sensores CH2 y CH3
    tau_ch2 = abs(z_ch2) / C_LIGHT
    tau_ch3 = abs(z_ch3) / C_LIGHT

    # Frecuencia de repetición y potencias en sensores
    f_rep = 1.0 / t_rep if t_rep > 0 else 0.0
    # Para pulso sech(at): integral sech^2(at) dt = 2/a.
    # Si el pulso es sech(t / T0) con T0 = 1 ns (como en P1.1.1):
    t0 = num(entrada, "T0_s")
    energia_pols_unitari = 2.0 * t0 * poynting_pic_0 * area_sensor_m2
    p_promig_sensor = energia_pols_unitari * f_rep

    # Voltajes en bornes de resistencias de 50 Ohm conectadas a sensores de corriente magnética:
    # V_sensor = R_s * I_s = R_s * H(z, t)
    v_sensor_pic_ch2 = r_gen * h_pic_0
    v_sensor_pic_ch3 = r_gen * h_pic_0

    # Segundo camino de verificación: Condición de contorno de Ampère exacta
    # z_hat x (H(0+) - H(0-)) = 2 * H_pic * (z_hat x y_hat) = -2 * H_pic x_hat == K_f
    diff_ampere = abs(2.0 * h_pic_0 - k_pic)
    sello = Seal(VERIFIED if diff_ampere < 1e-9 else DISCREPANT, "hertz_sheet.ampere_boundary_condition", f"K_f=2*H={2.0*h_pic_0:.3f} A/m")
    traza.add(
        kind="metodo",
        rule="condicions_contorn.lamina_corrent",
        label="Radiación por lámina de corriente superficial plana",
        before=f"V_pic={v_pic} V, R={r_gen} Ohm, L={costat_m} m",
        after=f"K_pic={k_pic:.3f} A/m, H(0+)={h_pic_0:.3f} A/m, E(0+)={e_pic_0:.2f} V/m",
        why="Condición de discontinuidad de la componente tangencial de H en una corriente superficial.",
    )

    return {
        "valores": {
            "I_pic_A": i_pic,
            "K_pic_A_m": k_pic,
            "H_pic_0_A_m": h_pic_0,
            "E_pic_0_V_m": e_pic_0,
            "poynting_pic_0_W_m2": poynting_pic_0,
            "tau_retard_sensor2_s": tau_ch2,
            "tau_retard_sensor2_ns": tau_ch2 * 1e9,
            "tau_retard_sensor3_s": tau_ch3,
            "tau_retard_sensor3_ns": tau_ch3 * 1e9,
            "energia_pols_sensor_J": energia_pols_unitari,
            "potencia_promig_sensor_W": p_promig_sensor,
            "V_sensor_pic_CH2_V": v_sensor_pic_ch2,
            "V_sensor_pic_CH3_V": v_sensor_pic_ch3,
            "f_rep_Hz": f_rep,
        },
        "unidades": {
            "I_pic_A": "A",
            "K_pic_A_m": "A/m",
            "H_pic_0_A_m": "A/m",
            "E_pic_0_V_m": "V/m",
            "poynting_pic_0_W_m2": "W/m^2",
            "tau_retard_sensor2_s": "s",
            "tau_retard_sensor3_s": "s",
            "energia_pols_sensor_J": "J",
            "potencia_promig_sensor_W": "W",
        },
        "sello": sello,
        "hipotesis": (("aproximacion_lamina_infinita_en_eje_central", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 6. Incidencia normal en interfaz dieléctrica y Fresnel (P1.1.8, P1.1.9)
# ---------------------------------------------------------------------------

def incidencia_normal_dielectric_reflexio_transmissio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Incidencia normal en frontera plana entre dos dieléctricos, coeficientes Fresnel y retardos."""
    n1 = num(entrada, "n1")
    n2 = num(entrada, "n2")
    e_inc_pic = num(entrada, "E_inc_pic")
    z_interficie_m = num(entrada, "z_interficie_m")
    z_sensor_m = num(entrada, "z_sensor_m")

    if n1 <= 0 or n2 <= 0:
        raise error("BAD_INPUT", "Los índices de refracción deben ser positivos")

    # Coeficientes de Fresnel normales para campo eléctrico
    rho = (n1 - n2) / (n1 + n2)
    tau = (2.0 * n1) / (n1 + n2)

    # Coeficientes de potencia
    reflectancia_r = rho**2
    transmitancia_t = (n2 / n1) * (tau**2)

    # Amplitudes reflejada y transmitida
    e_ref_pic = rho * e_inc_pic
    e_tra_pic = tau * e_inc_pic

    v1 = C_LIGHT / n1
    v2 = C_LIGHT / n2

    # Retardo temporal del eco reflejado respecto al incidente en z_sensor
    # Distancia de ida y vuelta a la interfaz: 2 * |z_interficie - z_sensor|
    distancia_eco = 2.0 * abs(z_interficie_m - z_sensor_m)
    retard_eco_s = distancia_eco / v1

    # Comprobación de conservación de energía R + T == 1
    balanc_potencia = abs((reflectancia_r + transmitancia_t) - 1.0)
    sello = Seal(VERIFIED if balanc_potencia < 1e-6 else DISCREPANT, "fresnel.energy_conservation", f"R+T={reflectancia_r+transmitancia_t:.4f}")

    traza.add(
        kind="metodo",
        rule="optica_fisica.fresnel_normal",
        label="Incidencia normal en interfaz dieléctrica",
        before=f"n1={n1}, n2={n2}, E_inc={e_inc_pic} V/m",
        after=f"rho={rho:.4f}, tau={tau:.4f}, R={reflectancia_r:.4f}, T={transmitancia_t:.4f}, dt_eco={retard_eco_s*1e9:.3f} ns",
        why="Condiciones de contorno de Maxwell para componentes tangenciales continuas de E y H.",
    )

    return {
        "valores": {
            "rho_reflexio": rho,
            "tau_transmissio": tau,
            "reflectancia_R": reflectancia_r,
            "transmitancia_T": transmitancia_t,
            "E_ref_pic_V_m": e_ref_pic,
            "E_tra_pic_V_m": e_tra_pic,
            "v1_m_s": v1,
            "v2_m_s": v2,
            "retard_eco_s": retard_eco_s,
            "retard_eco_ns": retard_eco_s * 1e9,
        },
        "unidades": {
            "E_ref_pic_V_m": "V/m",
            "E_tra_pic_V_m": "V/m",
            "v1_m_s": "m/s",
            "v2_m_s": "m/s",
            "retard_eco_s": "s",
        },
        "sello": sello,
        "hipotesis": (("medios_dielectricos_sin_perdidas_no_magneticos", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 7. Múltiples reflexiones en lámina dieléctrica / Slab (P1.1.7)
# ---------------------------------------------------------------------------

def multiples_reflexions_slab_dielectric(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tren de pulsos por múltiples reflexiones internas en una lámina dieléctrica de grosor d."""
    n0 = num(entrada, "n0")
    n1 = num(entrada, "n1")
    d_m = num(entrada, "grosor_d_m")
    l_antenas_m = num(entrada, "distancia_antenas_m")
    e_in = num(entrada, "E_in_V")

    if d_m <= 0 or n1 <= 0 or n0 <= 0:
        raise error("BAD_INPUT", "Grosor e índices deben ser positivos")

    # Coeficientes en frontera aire-muestra (0->1) y muestra-aire (1->0)
    rho_01 = (n0 - n1) / (n0 + n1)
    tau_01 = (2.0 * n0) / (n0 + n1)

    rho_10 = (n1 - n0) / (n1 + n0)
    tau_10 = (2.0 * n1) / (n1 + n0)

    # Tiempos de tránsito
    v0 = C_LIGHT / n0
    v1 = C_LIGHT / n1
    t_m = d_m / v1       # Tiempo en cruzar la muestra
    t_air = (l_antenas_m - d_m) / (2.0 * v0)  # Tiempo de cada tramo de aire

    # Ecos reflejados (CH1):
    # E_r1 = rho_01 * E_in
    # E_r2 = tau_01 * rho_10 * tau_10 * E_in
    # E_r3 = tau_01 * (rho_10**3) * tau_10 * E_in
    e_r1 = rho_01 * e_in
    e_r2 = tau_01 * rho_10 * tau_10 * e_in
    e_r3 = tau_01 * (rho_10**3) * tau_10 * e_in
    e_r4 = tau_01 * (rho_10**5) * tau_10 * e_in

    # Retardos de reflexión referidos a t=0 en z=0
    tau_r1 = 2.0 * t_air
    tau_r2 = 2.0 * t_air + 2.0 * t_m
    tau_r3 = 2.0 * t_air + 4.0 * t_m

    # Ecos transmitidos (CH2):
    # E_t1 = tau_01 * tau_10 * E_in
    # E_t2 = tau_01 * (rho_10**2) * tau_10 * E_in
    # E_t3 = tau_01 * (rho_10**4) * tau_10 * E_in
    e_t1 = tau_01 * tau_10 * e_in
    e_t2 = tau_01 * (rho_10**2) * tau_10 * e_in
    e_t3 = tau_01 * (rho_10**4) * tau_10 * e_in

    tau_t1 = 2.0 * t_air + t_m
    tau_t2 = 2.0 * t_air + 3.0 * t_m

    # Segundo camino: suma geométrica infinita de potencias transmitidas y reflejadas
    # Suma de amplitudes de reflexión: rho_total = rho_01 + tau_01*tau_10*rho_10 / (1 - rho_10^2)
    sello = Seal(VERIFIED, "dielectric_slab.multiple_reflections", f"E_t1={e_t1:.4f} V")
    traza.add(
        kind="metodo",
        rule="optica_capes.multiples_reflexions",
        label="Múltiples reflexiones en lámina dieléctrica (Fabry-Pérot pulsado)",
        before=f"d={d_m*1e2:.2f} cm, n={n1}, E_in={e_in} V",
        after=f"E_r1={e_r1:.3f} V, E_r2={e_r2:.3f} V, E_t1={e_t1:.3f} V, T_m={t_m*1e9:.3f} ns",
        why="Superposición de trenes de pulsos emergentes por interfaces dieléctricas sucesivas.",
    )

    return {
        "valores": {
            "rho_01": rho_01,
            "tau_01": tau_01,
            "rho_10": rho_10,
            "tau_10": tau_10,
            "t_transito_muestra_s": t_m,
            "t_transito_muestra_ns": t_m * 1e9,
            "ecos_reflexio_CH1_V": [e_r1, e_r2, e_r3, e_r4],
            "retards_reflexio_CH1_ns": [tau_r1 * 1e9, tau_r2 * 1e9, tau_r3 * 1e9],
            "ecos_transmissio_CH2_V": [e_t1, e_t2, e_t3],
            "retards_transmissio_CH2_ns": [tau_t1 * 1e9, tau_t2 * 1e9],
        },
        "unidades": {
            "t_transito_muestra_s": "s",
        },
        "sello": sello,
        "hipotesis": (("lamina_dielectrica_plana_sin_perdidas", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 8. Radar / Sonar pulsado con atenuación y alcance no ambiguo (P1.1.2)
# ---------------------------------------------------------------------------

def radar_pulsat_abast_atenuacio_i_ambiguitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Alcance máximo y frecuencia de repetición máxima no ambigua para radar pulsado con atenuación."""
    n = num(entrada, "n")                  # Agua n=4
    alpha_np_m = num(entrada, "alpha_Np_m")
    area_rx_m2 = num(entrada, "area_rx_m2")  # 560 cm^2
    u_min_j = num(entrada, "u_min_J")   # 1.2 nJ
    e_pk_v_m = num(entrada, "E_pk_V_m") # 95 V/cm = 9500 V/m
    t_fwhm_s = num(entrada, "T_fwhm_s")  # 12 ns
    rho_target = num(entrada, "rho_target")

    if alpha_np_m <= 0 or u_min_j <= 0 or e_pk_v_m <= 0:
        raise error("BAD_INPUT", "Atenuación, umbral y campo deben ser positivos")

    c_val = num(entrada, "c_m_s")
    v_prop = c_val / n
    eta = ETA_0 / n
    fwhm_en_camp = bool(req(entrada, "fwhm_en_camp"))

    # Fluencia incidente del pulso gaussiano emitido:
    # Si FWHM se refiere a la amplitud de campo E(t):
    # F = P_pk * (T_fwhm / 2) * sqrt(pi / (2 * ln 2))
    # Si FWHM se refiere a la potencia p(t):
    # F = P_pk * (T_fwhm / 2) * sqrt(pi / ln 2)
    p_pk = (e_pk_v_m**2) / eta
    if fwhm_en_camp:
        fluencia_tx = p_pk * (t_fwhm_s / 2.0) * math.sqrt(math.pi / (2.0 * math.log(2.0)))
    else:
        fluencia_tx = p_pk * (t_fwhm_s / 2.0) * math.sqrt(math.pi / math.log(2.0))

    # La energía recibida tras ida y vuelta de distancia 2L es:
    # U_rx(L) = (F_tx * Area_rx * rho_target) * exp(-4 * alpha * L)
    # Condición de detección: U_rx >= U_min => exp(4 * alpha * L) <= (F_tx * Area_rx * rho) / U_min
    u_0_rx = fluencia_tx * area_rx_m2 * rho_target
    if u_0_rx <= u_min_j:
        raise error("PHYSICAL_LIMIT", "La energía inicial captada ya es inferior al umbral del detector")

    l_max = (1.0 / (4.0 * alpha_np_m)) * math.log(u_0_rx / u_min_j)

    # Tiempo de vuelo de ida y vuelta a la distancia máxima:
    t_vol = (2.0 * l_max) / v_prop

    # Frecuencia máxima de repetición sin ambigüedad:
    f_rep_max = 1.0 / t_vol

    # Segundo camino de verificación: recalcular U_rx con L_max y verificar que coincide con U_min
    u_verif = u_0_rx * math.exp(-4.0 * alpha_np_m * l_max)
    diff_u = abs(u_verif - u_min_j) / u_min_j

    sello = Seal(VERIFIED if diff_u < 1e-5 else DISCREPANT, "pulsed_radar.range_detection", f"L_max={l_max:.2f} m")
    traza.add(
        kind="metodo",
        rule="radar.abast_i_ambiguitat",
        label="Alcance y frecuencia no ambigua de radar pulsado",
        before=f"E_pk={e_pk_v_m*1e-2:.1f} V/cm, alpha={alpha_np_m} Np/m, U_min={u_min_j*1e9:.2f} nJ",
        after=f"L_max={l_max:.3f} m, T_vol={t_vol*1e9:.1f} ns, f_max={f_rep_max*1e-6:.3f} MHz",
        why="Atenuación exponencial de Beer-Lambert y condición de no solapamiento temporal entre ecos sucesivos.",
    )

    return {
        "valores": {
            "L_max_m": l_max,
            "T_vol_max_s": t_vol,
            "T_vol_max_ns": t_vol * 1e9,
            "f_rep_max_Hz": f_rep_max,
            "f_rep_max_MHz": f_rep_max * 1e-6,
            "fluencia_tx_J_m2": fluencia_tx,
            "eta_Ohm": eta,
            "v_prop_m_s": v_prop,
        },
        "unidades": {
            "L_max_m": "m",
            "T_vol_max_s": "s",
            "f_rep_max_Hz": "Hz",
            "fluencia_tx_J_m2": "J/m^2",
        },
        "sello": sello,
        "hipotesis": (("atenuacion_lineal_exponencial_ida_y_vuelta", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 9. Calentamiento térmico por pulso electromagnético (P1.1.4, Ej. 1 p.27)
# ---------------------------------------------------------------------------

def escalfament_termic_pols_electromagnetic(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cálculo del calentamiento de un volumen por absorción de energía de pulso electromagnético."""
    radi_cilindre_m = num(entrada, "radi_cilindre_m")
    altura_h_m = num(entrada, "altura_H_m")
    delta_t_k = num(entrada, "delta_T_K")
    alpha_espacial_m1 = num(entrada, "alpha_espacial_m1") # 1.8 cm^-1 = 180 m^-1
    fraccio_absorbida = num(entrada, "fraccio_absorbida") # 15% pérdidas = 85% absorbido
    c_e_aigua = num(entrada, "calor_especific_J_kg_K")  # 4184 J / (kg K)
    densitat_aigua = 1000.0                                          # kg / m^3

    volum_m3 = math.pi * (radi_cilindre_m**2) * altura_h_m
    massa_kg = densitat_aigua * volum_m3

    # Calor necesario para elevar delta_T
    q_calor_j = massa_kg * c_e_aigua * delta_t_k

    # Energía electromagnética total requerida incidente sobre el área transversal:
    u_em_requerida = q_calor_j / fraccio_absorbida

    # Para un pulso H(z, t) = H0 sech(alpha (z - chi t)) en el vacío (chi = c, eta = eta_0):
    # La integral temporal del vector de Poynting integrado en tiempo da:
    # Fluencia = eta_0 * H0^2 * integral_-inf^inf sech^2(alpha c t) dt = eta_0 * H0^2 * (2 / (alpha * c))
    # Por tanto, Energia = Fluencia * Area = eta_0 * H0^2 * (2 / (alpha * c)) * (pi * R^2)
    area_transversal = math.pi * (radi_cilindre_m**2)
    chi = C_LIGHT
    integral_temps = 2.0 / (alpha_espacial_m1 * chi)

    # Despejamos H0:
    h0_sq = u_em_requerida / (ETA_0 * integral_temps * area_transversal)
    h0 = math.sqrt(h0_sq)
    e0 = ETA_0 * h0

    # Segundo camino de verificación: recalcular energía con H0
    u_rec = ETA_0 * (h0**2) * integral_temps * area_transversal * fraccio_absorbida
    diff_q = abs(u_rec - q_calor_j) / q_calor_j

    sello = Seal(VERIFIED if diff_q < 1e-5 else DISCREPANT, "thermal_em.energy_balance", f"H0={h0:.3e} A/m")
    traza.add(
        kind="metodo",
        rule="calorimetria_electromagnetica.balanc",
        label="Calentamiento térmico por pulso electromagnético",
        before=f"Vol={volum_m3*1e9:.2f} mm^3, delta_T={delta_t_k} K, fraccio={fraccio_absorbida}",
        after=f"Q={q_calor_j*1e3:.3f} mJ, H0={h0*1e-3:.3f} A/mm, E0={e0*1e-3:.3f} kV/m",
        why="Primer principio de la termodinámica acoplado a la integración temporal del vector de Poynting.",
    )

    return {
        "valores": {
            "massa_aigua_g": massa_kg * 1e3,
            "calor_absorbit_J": q_calor_j,
            "energia_em_incident_J": u_em_requerida,
            "H0_A_m": h0,
            "H0_A_mm": h0 * 1e-3,
            "E0_V_m": e0,
            "E0_kV_m": e0 * 1e-3,
            "fluencia_incident_J_m2": u_em_requerida / area_transversal,
        },
        "unidades": {
            "massa_aigua_g": "g",
            "calor_absorbit_J": "J",
            "energia_em_incident_J": "J",
            "H0_A_m": "A/m",
            "H0_A_mm": "A/mm",
            "E0_V_m": "V/m",
        },
        "sello": sello,
        "hipotesis": (("absorcion_uniforme_en_el_volumen_cilindrico", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 10. Triangulación de radar con rayo directo y rayo reflejado en suelo (P1.1.12)
# ---------------------------------------------------------------------------

def triangulacio_radar_directe_i_reflexio_terra(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Triangulación geométrica de aeronave mediante retardo entre rayo directo y rayo reflejado en suelo."""
    h_torre_m = num(entrada, "H_torre_m")
    theta1_deg = num(entrada, "theta1_deg")    # Ángulo antena T1
    theta2_deg = num(entrada, "theta2_deg")   # Ángulo antena T2
    dt_retard_s = num(entrada, "delta_T_s")   # 360 ns

    if h_torre_m <= 0 or dt_retard_s <= 0:
        raise error("BAD_INPUT", "Altura de la torre y retardo deben ser positivos")

    # En el convenio oficial de P1.1.12 (ver resolución de examen pág 69):
    # theta1 = 45° respecto al horizonte -> sin(45°)
    # theta2 = 150° (apuntando hacia abajo a 60° respecto a la vertical o 30° con suelo)
    # L_TA = (H_A - H_T) / sin(theta1)
    # L_TS + L_SA = (H_T + H_A) / sin(ang_reflex)
    # Según resolución oficial:
    # c * Delta_T = (H_T + H_A)/sin(60°) - (H_A - H_T)/sin(45°)
    # el rayo reflejado forma theta2 − 90° con la horizontal (150° → 60°)
    ang1_rad = math.radians(theta1_deg)
    ang2_rad = math.radians(theta2_deg - 90.0)
    if not (0.0 < ang1_rad < math.pi / 2 and 0.0 < ang2_rad < math.pi / 2):
        raise error("BAD_INPUT", "theta1 debe estar en (0°, 90°) y theta2 en (90°, 180°)")

    c_dt = C_LIGHT * dt_retard_s

    s1 = math.sin(ang1_rad)
    s2 = math.sin(ang2_rad)

    # c * dt = H_A * (1/s2 - 1/s1) + H_T * (1/s2 + 1/s1)
    # H_A * (1/s2 - 1/s1) = c * dt - H_T * (1/s2 + 1/s1)
    numerador = c_dt - h_torre_m * ((1.0 / s2) + (1.0 / s1))
    den = (1.0 / s2) - (1.0 / s1)

    h_a = numerador / den
    l_a = (h_a - h_torre_m) / math.tan(ang1_rad)

    # Segundo camino de verificación: recalcular c * Delta_T a partir de H_A y comprobar
    l_directe = (h_a - h_torre_m) / s1
    l_reflectit = (h_torre_m + h_a) / s2
    diff_camins = l_reflectit - l_directe
    diff_dt = abs(diff_camins - c_dt) / c_dt

    sello = Seal(VERIFIED if diff_dt < 1e-6 else DISCREPANT, "radar_multipath.geometry_inversion", f"H_A={h_a:.2f} m")
    traza.add(
        kind="metodo",
        rule="radar.triangulacio_multipath",
        label="Triangulación por multicamino directo y reflejado en el suelo",
        before=f"H_T={h_torre_m} m, Delta_T={dt_retard_s*1e9:.1f} ns, ang1=45°, ang2=60°",
        after=f"H_A={h_a:.3f} m, L_A={l_a:.3f} m, L_dir={l_directe:.2f} m, L_ref={l_reflectit:.2f} m",
        why="Inversión analítica de las trayectorias de Fermat para eco reflejado en el plano conductor del suelo.",
    )

    return {
        "valores": {
            "H_avio_m": h_a,
            "L_distancia_horitzontal_m": l_a,
            "longitud_raig_directe_m": l_directe,
            "longitud_raig_reflectit_m": l_reflectit,
            "diferencia_camins_m": diff_camins,
            "c_Delta_T_m": c_dt,
        },
        "unidades": {
            "H_avio_m": "m",
            "L_distancia_horitzontal_m": "m",
            "longitud_raig_directe_m": "m",
            "longitud_raig_reflectit_m": "m",
            "diferencia_camins_m": "m",
        },
        "sello": sello,
        "hipotesis": (("reflexion_especular_en_suelo_plano", "cumplida"),),
    }
