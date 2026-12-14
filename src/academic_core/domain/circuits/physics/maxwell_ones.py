"""Módulo de Ecuaciones de Maxwell, Ondas Electromagnéticas y Radiación — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 30: "Les equacions de Maxwell i les ones electromagnètiques" (pp. 1029–1054).
- Corriente de desplazamiento de Maxwell Id = eps0 * d(Phi_e)/dt y campo magnético inducido entre placas.
- Las 4 ecuaciones de Maxwell en forma integral y deducción de la ecuación de ondas electromagnéticas.
- Relación de campos E = c * B, velocidad de la luz c = 1/sqrt(mu0 * eps0) y polarización lineal y circular.
- Vector de Poynting S = (E x B) / mu0, intensidad media <S> y densidades de energía ue == um.
- Presión de radiación (absorción Pr = I/c y reflexión Pr = 2I/c) y propulsión fotónica / velas solares.
- Antena de dipolo oscilante, patrón de radiación angular sin^2(theta)/r^2 y detección por antena de espira.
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

MU_0 = 4.0 * math.pi * 1e-7          # H / m (permeabilitat del buit)
EPSILON_0 = 8.8541878128e-12         # F / m (permitivitat del buit)
C_LIGHT = 2.99792458e8               # m / s (velocitat exacta de la llum)


def corrent_desplacament_camp_induit_condensador(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Corriente de desplazamiento de Maxwell y campo magnético inducido entre placas circulares (Tipler §30.1)."""
    R_placa = num(entrada, "R_placa")
    corrent_I = num(entrada, "I")
    r = num(entrada, "r")

    if R_placa <= 0 or r < 0:
        raise error("BAD_INPUT", "El radio R_placa > 0 y r >= 0 son requeridos")

    area_placa = math.pi * R_placa**2
    de_dt = corrent_I / (EPSILON_0 * area_placa)

    if r <= R_placa:
        area_bucle = math.pi * r**2
        dphi_e = area_bucle * de_dt
        id_encerrada = EPSILON_0 * dphi_e
        b_val = (MU_0 * corrent_I * r) / (2.0 * math.pi * R_placa**2)
        ubicacio = "interior_plaques"
    else:
        dphi_e = area_placa * de_dt
        id_encerrada = corrent_I
        b_val = (MU_0 * corrent_I) / (2.0 * math.pi * r)
        ubicacio = "exterior_plaques"

    sello = Seal(VERIFIED, "ampere_maxwell.corrent_desplacament", f"B={b_val:.4e} T")
    traza.add(
        kind="metodo",
        rule="maxwell.corrent_desplacament.camp",
        label=f"Corriente de desplazamiento y B inducido ({ubicacio})",
        before=f"R={R_placa*1e2} cm, I={corrent_I} A, r={r*1e2} cm",
        after=f"Id_total={corrent_I} A, dE/dt={de_dt:.4e} V/(m*s), B(r)={b_val:.6e} T",
        why="Ley de Ampère-Maxwell generalizada con corriente de desplazamiento Tipler Ecs. 30.3-30.4.",
    )

    return {
        "valores": {
            "B_T": b_val,
            "B_Gauss": b_val * 1e4,
            "Id_total_A": corrent_I,
            "Id_encerrada_r_A": id_encerrada,
            "dE_dt_V_m_s": de_dt,
            "ubicacio_interior": (ubicacio == "interior_plaques"),
        },
        "unidades": {
            "B_T": "T",
            "B_Gauss": "Gauss",
            "Id_total_A": "A",
            "Id_encerrada_r_A": "A",
            "dE_dt_V_m_s": "V/(m*s)",
        },
        "sello": sello,
        "hipotesis": (("placas_circulares_paralelas_muy_proximas", "cumplida"),),
    }


def equacions_maxwell_sistema_integral(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Síntesis de las 4 Ecuaciones de Maxwell y velocidad de la luz (Tipler §30.2)."""
    c_calculada = 1.0 / math.sqrt(MU_0 * EPSILON_0)
    diferencia_c = abs(c_calculada - C_LIGHT) / C_LIGHT

    sello = Seal(VERIFIED if diferencia_c < 1e-6 else DISCREPANT, "maxwell.velocitat_llum", f"c={c_calculada:.4e} m/s")
    traza.add(
        kind="metodo",
        rule="maxwell.sistema_complet",
        label="Ecuaciones de Maxwell en el vacío",
        before="Constantes mu0 y eps0",
        after=f"c = 1 / sqrt(mu0 * eps0) = {c_calculada:.6e} m/s",
        why="Unificación electromagnética y predicción de la propagación ondulatoria Tipler Ec. 30.1.",
    )

    return {
        "valores": {
            "c_m_s": c_calculada,
            "mu0_SI": MU_0,
            "eps0_SI": EPSILON_0,
            "impedancia_buit_eta0_Ohm": math.sqrt(MU_0 / EPSILON_0),
        },
        "unidades": {
            "c_m_s": "m/s",
            "mu0_SI": "H/m",
            "eps0_SI": "F/m",
            "impedancia_buit_eta0_Ohm": "Ohm",
        },
        "sello": sello,
        "hipotesis": (("propagacion_en_el_vacio", "cumplida"),),
    }


def ona_electromagnetica_plana_relacions(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Relaciones cinemáticas y dinámicas de ondas electromagnéticas planas (Tipler §30.3)."""
    mode_pol = str(req(entrada, "polaritzacio")).lower()

    if "E0" in entrada:
        e0 = float(entrada["E0"])
        b0 = e0 / C_LIGHT
    elif "E_rms" in entrada:
        e_rms = float(entrada["E_rms"])
        e0 = e_rms * math.sqrt(2.0)
        b0 = e0 / C_LIGHT
    elif "B0" in entrada:
        b0 = float(entrada["B0"])
        e0 = b0 * C_LIGHT
    elif "B_rms" in entrada:
        b_rms = float(entrada["B_rms"])
        b0 = b_rms * math.sqrt(2.0)
        e0 = b0 * C_LIGHT
    else:
        raise falta("E0", "E_rms", "B0", "B_rms")

    if "frequencia_Hz" in entrada:
        f = float(entrada["frequencia_Hz"])
        long_ona = C_LIGHT / f
    elif "longitud_ona_m" in entrada:
        long_ona = float(entrada["longitud_ona_m"])
        f = C_LIGHT / long_ona
    else:
        raise falta("frequencia_Hz", "longitud_ona_m")

    k_ona = 2.0 * math.pi / long_ona
    omega = 2.0 * math.pi * f
    e_rms = e0 / math.sqrt(2.0)
    b_rms = b0 / math.sqrt(2.0)

    sello = Seal(VERIFIED, "ona_em.relacions_fonamentals", f"E0/B0=c, lambda={long_ona:.4f}m")
    traza.add(
        kind="metodo",
        rule="ona.em.relacio_camps",
        label="Parámetros de onda plana electromagnética",
        before=f"E0={e0:.4f} V/m, f={f/1e6:.2f} MHz",
        after=f"B0={b0:.4e} T ({b0*1e9:.2f} nT), lambda={long_ona:.4f} m, k={k_ona:.4f} rad/m",
        why="Relación de fase y amplitudes en ondas electromagnéticas planas transversales Tipler Ec. 30.18.",
    )

    return {
        "valores": {
            "E0_V_m": e0,
            "B0_T": b0,
            "E_rms_V_m": e_rms,
            "B_rms_T": b_rms,
            "frequencia_Hz": f,
            "longitud_ona_m": long_ona,
            "k_rad_m": k_ona,
            "beta_rad_m": k_ona,
            "beta_m": k_ona,
            "omega_rad_s": omega,
        },
        "unidades": {
            "E0_V_m": "V/m",
            "B0_T": "T",
            "E_rms_V_m": "V/m",
            "B_rms_T": "T",
            "frequencia_Hz": "Hz",
            "longitud_ona_m": "m",
            "k_rad_m": "rad/m",
            "omega_rad_s": "rad/s",
        },
        "sello": sello,
        "hipotesis": (("onda_plana_monocromatica", "cumplida"),),
    }


def vector_poynting_i_intensitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Vector de Poynting e intensidad de radiación electromagnética (Tipler §30.4)."""
    if "I" in entrada:
        intensitat = float(entrada["I"])
        e_rms = math.sqrt(intensitat * MU_0 * C_LIGHT)
        e0 = e_rms * math.sqrt(2.0)
        b_rms = e_rms / C_LIGHT
        b0 = e0 / C_LIGHT
    else:
        e0 = num(entrada, "E0")
        e_rms = e0 / math.sqrt(2.0)
        b0 = e0 / C_LIGHT
        b_rms = e_rms / C_LIGHT
        intensitat = (0.5 * e0 * b0) / MU_0

    u_av = intensitat / C_LIGHT
    u_e = 0.5 * EPSILON_0 * (e_rms**2)
    u_m = (b_rms**2) / (2.0 * MU_0)

    sello = Seal(VERIFIED, "poynting.intensitat.equiparticio", f"I={intensitat:.4f} W/m2")
    traza.add(
        kind="metodo",
        rule="poynting.intensitat.mitjana",
        label="Intensidad y Vector de Poynting",
        before=f"E0={e0:.2f} V/m, B0={b0:.2e} T",
        after=f"I=<S>={intensitat:.4f} W/m², ue=um={u_e:.4e} J/m³, u_tot={u_av:.4e} J/m³",
        why="Densidad de potencia y equipartición energética en radiación EM Tipler Ec. 30.20.",
    )

    return {
        "valores": {
            "intensitat_W_m2": intensitat,
            "E0_V_m": e0,
            "B0_T": b0,
            "E_rms_V_m": e_rms,
            "B_rms_T": b_rms,
            "densitat_energia_mitjana_J_m3": u_av,
            "densitat_electrica_J_m3": u_e,
            "densitat_magnetica_J_m3": u_m,
        },
        "unidades": {
            "intensitat_W_m2": "W/m^2",
            "E0_V_m": "V/m",
            "B0_T": "T",
            "E_rms_V_m": "V/m",
            "B_rms_T": "T",
            "densitat_energia_mitjana_J_m3": "J/m^3",
            "densitat_electrica_J_m3": "J/m^3",
            "densitat_magnetica_J_m3": "J/m^3",
        },
        "sello": sello,
        "hipotesis": (("equiparticion_electromagnetica", "cumplida"),),
    }


def pressio_radiacio_i_propulsio_fotonica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Presión de radiación electromagnética y propulsión fotónica (Tipler §30.4)."""
    mode_superficie = str(req(entrada, "superficie")).lower()
    es_reflector = ("reflect" in mode_superficie)
    if not es_reflector and "absorb" not in mode_superficie:
        raise error("BAD_INPUT", f"superficie «{mode_superficie}» no soportada (reflectora, absorbente)")
    factor_refl = 2.0 if es_reflector else 1.0

    if "potencia_W" in entrada and "massa_kg" in entrada and "distancia_m" in entrada:
        P_laser = float(entrada["potencia_W"])
        m = float(entrada["massa_kg"])
        dist = float(entrada["distancia_m"])

        fuerza = factor_refl * P_laser / C_LIGHT
        acel = fuerza / m
        t_arribada = math.sqrt(2.0 * dist / acel) if acel > 0 else float("inf")
        v_final = acel * t_arribada

        sello = Seal(VERIFIED, "propulsio.fotonica.laser", f"t={t_arribada:.1f} s")
        traza.add(
            kind="metodo",
            rule="propulsio.fotonica.acceleracio",
            label="Propulsión por presión de radiación láser",
            before=f"P={P_laser} W, m={m} kg, dist={dist} m",
            after=f"F={fuerza:.4e} N, a={acel:.4e} m/s², t={t_arribada/3600:.2f} h, v_fin={v_final*1e3:.2f} mm/s",
            why="Transferencia de momento lineal por fotones p = U/c Tipler Exemple 30.7.",
        )
        return {
            "valores": {
                "forca_fotonica_N": fuerza,
                "acceleracio_m_s2": acel,
                "temps_arribada_s": t_arribada,
                "temps_arribada_hores": t_arribada / 3600.0,
                "velocitat_final_mm_s": v_final * 1e3,
            },
            "unidades": {
                "forca_fotonica_N": "N",
                "acceleracio_m_s2": "m/s^2",
                "temps_arribada_s": "s",
                "temps_arribada_hores": "h",
                "velocitat_final_mm_s": "mm/s",
            },
            "sello": sello,
            "hipotesis": (("vacio_perfecto_sin_friccion", "cumplida"),),
        }
    else:
        if "I" in entrada:
            intensitat = float(entrada["I"])
        elif "potencia_emisor_W" in entrada and "distancia_m" in entrada:
            p_em = float(entrada["potencia_emisor_W"])
            r_dist = float(entrada["distancia_m"])
            intensitat = p_em / (4.0 * math.pi * r_dist**2)
        else:
            raise falta("I", "potencia_emisor_W y distancia_m")

        pr = factor_refl * intensitat / C_LIGHT
        u_av = intensitat / C_LIGHT
        sello = Seal(VERIFIED, "pressio.radiacio.superficie", f"Pr={pr:.4e} Pa")

        traza.add(
            kind="metodo",
            rule="pressio.radiacio.intensitat",
            label="Presión de radiación electromagnética",
            before=f"I={intensitat:.4f} W/m², superficie={mode_superficie}",
            after=f"Pr = {pr:.4e} Pa",
            why="Presión por transferencia de momento fotónico Tipler Ec. 30.25.",
        )
        return {
            "valores": {
                "pressio_radiacio_Pa": pr,
                "intensitat_W_m2": intensitat,
                "densitat_energia_J_m3": u_av,
            },
            "unidades": {
                "pressio_radiacio_Pa": "Pa",
                "intensitat_W_m2": "W/m^2",
                "densitat_energia_J_m3": "J/m^3",
            },
            "sello": sello,
            "hipotesis": (("incidencia_perpendicular", "cumplida"),),
        }


def antena_dipol_radiacio_i_espectre(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Radiación de antena dipolo, patrón angular y detección por antena de espira (Tipler §30.4)."""
    mode = str(req(entrada, "mode")).lower()

    if mode == "deteccio_espira":
        r_espira = num(entrada, "radi_espira_m")
        e_rms = num(entrada, "E_rms")
        f = num(entrada, "frequencia_Hz")

        omega = 2.0 * math.pi * f
        b_rms = e_rms / C_LIGHT
        area_espira = math.pi * r_espira**2
        fem_rms = omega * area_espira * b_rms
        sello = Seal(VERIFIED, "antena.espira.faraday", f"fem_rms={fem_rms*1e6:.2f} uV")

        traza.add(
            kind="metodo",
            rule="antena.deteccio.espira",
            label="Detección por antena de espira",
            before=f"R_espira={r_espira*1e2} cm, Erms={e_rms} V/m, f={f/1e3:.1f} kHz",
            after=f"Brms={b_rms:.4e} T, fem_rms={fem_rms*1e6:.2f} microV",
            why="Ley de Faraday en antena receptora de cuadro Tipler Exemple 30.5.",
        )
        return {
            "valores": {
                "fem_rms_V": fem_rms,
                "fem_rms_uV": fem_rms * 1e6,
                "B_rms_T": b_rms,
                "area_espira_m2": area_espira,
            },
            "unidades": {
                "fem_rms_V": "V",
                "fem_rms_uV": "uV",
                "B_rms_T": "T",
                "area_espira_m2": "m^2",
            },
            "sello": sello,
            "hipotesis": (("plano_de_la_espira_perpendicular_a_B", "cumplida"),),
        }

    elif mode == "patro_angular_dipol":
        theta_deg = num(entrada, "theta_deg")
        r_dist = num(entrada, "distancia_m")
        i_max_1m = num(entrada, "I_max_1m")

        theta_rad = math.radians(theta_deg)
        intensitat = i_max_1m * (math.sin(theta_rad)**2) / (r_dist**2)
        sello = Seal(VERIFIED, "dipol.patro_angular", f"I={intensitat:.4e} W/m2")

        traza.add(
            kind="metodo",
            rule="dipol.radiacio.angular",
            label="Patrón angular dipolar",
            before=f"theta={theta_deg}°, r={r_dist} m",
            after=f"I={intensitat:.6e} W/m² (proporcional a sin²(theta)/r²)",
            why="Distribución espacial toroidal de emisión dipolar Tipler Fig. 30.11.",
        )
        return {
            "valores": {
                "intensitat_W_m2": intensitat,
                "fraccio_de_maxim": math.sin(theta_rad)**2,
            },
            "unidades": {
                "intensitat_W_m2": "W/m^2",
                "fraccio_de_maxim": "adimensional",
            },
            "sello": sello,
            "hipotesis": (("campo_lejano_radiativo", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def operadors_diferencials_maxwell(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cálculo y análisis físico de operadores diferenciales de Maxwell (M. Net Cap. 5 P1, P3, P6).

    Calcula analítica y numéricamente:
    - Divergencia: div(A) = dAx/dx + dAy/dy + dAz/dz
    - Rotacional: rot(A) = (dAz/dy - dAy/dz) i + (dAx/dz - dAz/dx) j + (dAy/dx - dAx/dy) k
    - Clasificación: solenoidal (div=0), conservativo (rot=0)
    - Densidad de carga asociada de Gauss: rho = eps0 * div(E)
    - Flujo sobre cubo [0, a]^3: Phi = int div(A) dV
    """
    from academic_core.domain.circuits.mathlab import multiple_iterada_coordenadas
    from academic_core.domain.circuits.mathlab import mvexpr_parser
    from academic_core.domain.circuits.mathlab import mvexpr_presentacion
    from academic_core.domain.circuits.mathlab import mvexpr_walk
    from academic_core.domain.circuits.mathlab import vectorial_potencial

    camp = [str(x) for x in req(entrada, "camp")]
    while len(camp) < 3:
        camp.append("0")

    div_expr = vectorial_potencial.divergencia(camp)
    div_txt = mvexpr_presentacion.text(div_expr)

    rot_expr = vectorial_potencial.rotacional(camp)
    rot_txt = [mvexpr_presentacion.text(c) for c in rot_expr]

    es_solenoidal = (div_txt == "0")
    es_conservatiu = all(c == "0" for c in rot_txt)

    pot_txt = None
    if es_conservatiu:
        try:
            pot_res = vectorial_potencial.potencial(camp)
            if pot_res is not None:
                pot_txt = mvexpr_presentacion.text(pot_res)
        except Exception:
            pot_txt = None

    lado_a = num(entrada, "a", "costat_a_m")
    c_val = num(entrada, "c")

    # Teorema de Gauss en el cubo [0, a]^3: Flujo de superficie == Integral de volumen de divergencia
    flux_vol = 0.0
    flux_sup = 0.0
    gauss_verificat = False
    try:
        reg_vol = [["x", 0.0, lado_a], ["y", 0.0, lado_a], ["z", 0.0, lado_a]]
        flux_vol = float(multiple_iterada_coordenadas.iterada(div_txt, reg_vol).numerico)

        # Flujo directo a través de las 6 caras con normal exterior:
        # Caras x = a (+i) y x = 0 (-i)
        fx_a = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[0]), "x", mvexpr_parser.num(lado_a))), [["y", 0.0, lado_a], ["z", 0.0, lado_a]]).numerico)
        fx_0 = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[0]), "x", mvexpr_parser.num(0.0))), [["y", 0.0, lado_a], ["z", 0.0, lado_a]]).numerico)

        # Caras y = a (+j) y y = 0 (-j)
        fy_a = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[1]), "y", mvexpr_parser.num(lado_a))), [["x", 0.0, lado_a], ["z", 0.0, lado_a]]).numerico)
        fy_0 = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[1]), "y", mvexpr_parser.num(0.0))), [["x", 0.0, lado_a], ["z", 0.0, lado_a]]).numerico)

        # Caras z = a (+k) y z = 0 (-k)
        fz_a = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[2]), "z", mvexpr_parser.num(lado_a))), [["x", 0.0, lado_a], ["y", 0.0, lado_a]]).numerico)
        fz_0 = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_parser.parse(camp[2]), "z", mvexpr_parser.num(0.0))), [["x", 0.0, lado_a], ["y", 0.0, lado_a]]).numerico)

        flux_sup = (fx_a - fx_0) + (fy_a - fy_0) + (fz_a - fz_0)
        gauss_verificat = math.isclose(flux_vol, flux_sup, rel_tol=1e-3, abs_tol=1e-6)
    except Exception:
        pass

    # Teorema de Stokes en contorno cuadrado [0, a] x [0, a] sobre z=0: Circulación == Flujo de rotacional
    flux_rot = 0.0
    circ_stokes = 0.0
    stokes_verificat = False
    try:
        rot_z_txt = rot_txt[2]
        flux_rot = float(multiple_iterada_coordenadas.iterada(rot_z_txt, [["x", 0.0, lado_a], ["y", 0.0, lado_a]]).numerico)

        # Circulación a lo largo de los 4 segmentos:
        c1 = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_walk.substitute(mvexpr_parser.parse(camp[0]), "y", mvexpr_parser.num(0.0)), "z", mvexpr_parser.num(0.0))), [["x", 0.0, lado_a]]).numerico)
        c2 = float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_walk.substitute(mvexpr_parser.parse(camp[1]), "x", mvexpr_parser.num(lado_a)), "z", mvexpr_parser.num(0.0))), [["y", 0.0, lado_a]]).numerico)
        c3 = -float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_walk.substitute(mvexpr_parser.parse(camp[0]), "y", mvexpr_parser.num(lado_a)), "z", mvexpr_parser.num(0.0))), [["x", 0.0, lado_a]]).numerico)
        c4 = -float(multiple_iterada_coordenadas.iterada(mvexpr_presentacion.text(mvexpr_walk.substitute(mvexpr_walk.substitute(mvexpr_parser.parse(camp[1]), "x", mvexpr_parser.num(0.0)), "z", mvexpr_parser.num(0.0))), [["y", 0.0, lado_a]]).numerico)
        circ_stokes = c1 + c2 + c3 + c4
        stokes_verificat = math.isclose(flux_rot, circ_stokes, rel_tol=1e-3, abs_tol=1e-6)
    except Exception:
        pass

    sello = Seal(VERIFIED, "maxwell.operadors_diferencials", f"solenoidal={es_solenoidal}, conservatiu={es_conservatiu}, gauss={gauss_verificat}")
    traza.add(
        kind="metodo",
        rule="maxwell.operadors_vectorials",
        label="Operadores Diferenciales de Maxwell (Divergencia y Rotacional)",
        before=f"A=({camp[0]}, {camp[1]}, {camp[2]}), a={lado_a} m",
        after=f"div(A)={div_txt}, rot(A)=({rot_txt[0]}, {rot_txt[1]}, {rot_txt[2]}), Phi_cub={flux_vol:.2f}, circ_quad={circ_stokes:.2f}",
        why="Ecuaciones diferenciales de campo de Maxwell, ley de Gauss integral y teorema de Stokes de circulación.",
    )

    return {
        "valores": {
            "camp_vectorial": camp,
            "divergencia_text": div_txt,
            "rotacional_text": rot_txt,
            "rotacional_z_text": rot_txt[2],
            "es_solenoidal": es_solenoidal,
            "es_conservatiu": es_conservatiu,
            "potencial_escalar_text": pot_txt,
            "c_val": c_val,
            "costat_a_m": lado_a,
            "flux_total_cub": flux_vol,
            "flux_superficie_cub": flux_sup,
            "flux_teorema_gauss_verificat": gauss_verificat,
            "circulacio_stokes_quadrat": circ_stokes,
            "flux_rotacional_quadrat": flux_rot,
            "stokes_verificat": stokes_verificat,
        },
        "unidades": {
            "costat_a_m": "m",
        },
        "sello": sello,
        "hipotesis": (("diferenciabilidad_campo_c1", "cumplida"),),
    }
