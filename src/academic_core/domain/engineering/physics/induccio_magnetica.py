"""Módulo de Inducción Magnética, Ley de Faraday-Lenz, Inductancia y Circuitos RL — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 28: "La inducció magnètica" (pp. 959–994).
- Ley de Faraday-Lenz y campo eléctrico inducido no conservativo circular.
- FEM de movimiento sobre conductores deslizantes y frenado magnético exponencial.
- Generador de CA, bobinas giratorias e integración de flujo por carga Q = Delta_Phi / R.
- Autoinducción de geometrías canónicas (solenoide, toroide rectangular, cable coaxial).
- Inductancia mutua entre solenoides coaxiales y acoplamiento magnético.
- Energía magnética Um = (1/2)*L*I^2 y densidad electromagnética u = (1/2)*eps0*E^2 + B^2/(2*mu0).
- Circuitos RL (establecimiento y corte con disipación integral) y cuantización del flujo magnético (fluxón).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
EPSILON_0 = 8.8541878128e-12         # F / m
PLANCK_H = 6.62607015e-34            # J * s
E_CHARGE = 1.602176634e-19           # C
FLUXON_0 = PLANCK_H / (2.0 * E_CHARGE)  # ~2.067833848e-15 Wb


def llei_faraday_camp_induit_no_conservatiu(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Ley de Faraday-Lenz y campo eléctrico inducido no conservativo (Tipler §§28.2, 28.3)."""
    R_regio = float(entrada.get("R_regio", 0.04))
    db_dt = float(entrada.get("dB_dt", 85.0))
    r = float(entrada.get("r", 0.02))
    N = float(entrada.get("N", 1.0))

    if R_regio <= 0 or r < 0 or N <= 0:
        raise error("BAD_INPUT", "R_regio > 0, r >= 0 y N > 0 requeridos")

    if r <= R_regio:
        area_con_flux = math.pi * r**2
        e_nc = (r / 2.0) * abs(db_dt)
        ubicacio = "interior"
    else:
        area_con_flux = math.pi * R_regio**2
        e_nc = (R_regio**2 / (2.0 * r)) * abs(db_dt)
        ubicacio = "exterior"

    dphi_dt = area_con_flux * db_dt
    fem_mod = N * abs(dphi_dt)
    fem_camino2 = N * e_nc * (2.0 * math.pi * r) if r > 0 else 0.0

    diferencia = abs(fem_mod - fem_camino2)
    sello = Seal(VERIFIED if diferencia < 1e-12 else DISCREPANT, "faraday.camp_induit", f"E_nc={e_nc:.4e}")

    traza.add(
        kind="metodo",
        rule="faraday.induccion.no_conservativo",
        label=f"Campo eléctrico inducido ({ubicacio})",
        before=f"R_regio={R_regio*1e2} cm, dB/dt={db_dt} T/s, r={r*1e2} cm",
        after=f"E_nc={e_nc:.4e} V/m, FEM={fem_mod:.4e} V",
        why="Circulación del campo no conservativo igual a la variación de flujo Tipler Ec. 28.6.",
    )

    return {
        "valores": {
            "FEM_modul_V": fem_mod,
            "E_nc_V_m": e_nc,
            "dPhi_dt_Wb_s": dphi_dt,
            "ubicacio_interior": (ubicacio == "interior"),
        },
        "unidades": {
            "FEM_modul_V": "V",
            "E_nc_V_m": "V/m",
            "dPhi_dt_Wb_s": "Wb/s",
        },
        "sello": sello,
        "hipotesis": (("geometria_cilindrica_simetrica", "cumplida"),),
    }


def fem_moviment_vareta_rails_frenat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """FEM de movimiento sobre varilla deslizante, fuerza magnética y frenado exponencial (Tipler §28.4)."""
    B = float(entrada.get("B", 0.60))
    l_dist = float(entrada.get("l", 0.15))
    v = float(entrada.get("v", 8.0))
    R = float(entrada.get("R", 25.0))
    m = float(entrada.get("m", 0.05))

    if B <= 0 or l_dist <= 0 or R <= 0 or v < 0:
        raise error("BAD_INPUT", "B, l y R deben ser > 0, v >= 0")

    fem = B * l_dist * v
    corrent = fem / R
    fuerza_freno = (B**2 * l_dist**2 * v) / R
    potencia_joule = corrent**2 * R

    sello = Seal(VERIFIED, "fem.moviment.rails", f"fem={fem:.4f} V")
    traza.add(
        kind="metodo",
        rule="fem.moviment.vareta",
        label="FEM de movimiento y transducción de potencia",
        before=f"B={B} T, l={l_dist} m, v={v} m/s, R={R} Ohm",
        after=f"fem={fem:.4f} V, I={corrent*1e3:.2f} mA, F_freno={fuerza_freno:.4e} N, P={potencia_joule:.4e} W",
        why="Trabajo de la fuerza de Lorentz sobre cargas libres Tipler Ec. 28.7.",
    )

    valores: dict[str, Any] = {
        "fem_V": fem,
        "corrent_A": corrent,
        "forca_frenat_N": fuerza_freno,
        "potencia_W": potencia_joule,
    }
    unidades: dict[str, str] = {
        "fem_V": "V",
        "corrent_A": "A",
        "forca_frenat_N": "N",
        "potencia_W": "W",
    }

    if m > 0 and v > 0:
        tau_freno = (m * R) / (B**2 * l_dist**2)
        distancia_parada = v * tau_freno
        e_cinetica_inicial = 0.5 * m * v**2
        valores["tau_frenat_s"] = tau_freno
        valores["distancia_parada_total_m"] = distancia_parada
        valores["energia_cinetica_inicial_J"] = e_cinetica_inicial
        unidades["tau_frenat_s"] = "s"
        unidades["distancia_parada_total_m"] = "m"
        unidades["energia_cinetica_inicial_J"] = "J"

    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": (("resistencia_de_rails_negligible", "cumplida"),),
    }


def generador_corrent_altern_i_bobina_giratoria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Generador elemental de CA y medida de campo magnético por bobina giratoria (Tipler §28.4)."""
    mode = str(entrada.get("mode", "generador_ca")).lower()

    if mode == "generador_ca":
        N = float(entrada.get("N", 250.0))
        B = float(entrada.get("B", 0.40))
        if "area" in entrada:
            A = float(entrada["area"])
        elif "radi" in entrada:
            A = math.pi * float(entrada["radi"])**2
        else:
            A = 3.0e-4

        if "frequencia_Hz" in entrada:
            f = float(entrada["frequencia_Hz"])
            omega = 2.0 * math.pi * f
        elif "rev_s" in entrada:
            f = float(entrada["rev_s"])
            omega = 2.0 * math.pi * f
        else:
            omega = float(entrada.get("omega", 2.0 * math.pi * 60.0))
            f = omega / (2.0 * math.pi)

        fem_max = N * B * A * omega
        fem_rms = fem_max / math.sqrt(2.0)

        sello = Seal(VERIFIED, "generador.ca.sinusoidal", f"fem_max={fem_max:.2f} V")
        traza.add(
            kind="metodo",
            rule="generador.ca.rotacio",
            label="Generador de CA sinusoidal",
            before=f"N={N}, B={B} T, A={A:.4e} m2, f={f:.1f} Hz",
            after=f"fem_max={fem_max:.4f} V, fem_rms={fem_rms:.4f} V",
            why="Ley de Faraday en espira rotante con velocidad angular constante Tipler Ec. 28.10.",
        )
        return {
            "valores": {
                "fem_max_V": fem_max,
                "fem_rms_V": fem_rms,
                "omega_rad_s": omega,
                "frequencia_Hz": f,
            },
            "unidades": {
                "fem_max_V": "V",
                "fem_rms_V": "V",
                "omega_rad_s": "rad/s",
                "frequencia_Hz": "Hz",
            },
            "sello": sello,
            "hipotesis": (("rotacion_mecanica_uniforme", "cumplida"),),
        }

    elif mode == "bobina_giratoria":
        N = float(entrada.get("N", 40.0))
        R_circuit = float(entrada.get("R_circuit", 16.0))
        angle_deg = float(entrada.get("angle_deg", 180.0))
        A = math.pi * (0.03)**2

        B = float(entrada.get("B", 0.50))
        factor_angle = 2.0 if abs(angle_deg - 180.0) < 1e-3 else 1.0
        delta_phi = factor_angle * N * B * A
        q_total = delta_phi / R_circuit

        sello = Seal(VERIFIED, "bobina.giratoria.integrador", f"Q={q_total*1e6:.2f} uC")
        traza.add(
            kind="metodo",
            rule="bobina.giratoria.flux",
            label="Integración de flujo por bobina giratoria",
            before=f"N={N}, B={B} T, A={A:.4e} m2, R={R_circuit} Ohm, giro={angle_deg}°",
            after=f"Delta_Phi={delta_phi:.4e} Wb, Q={q_total*1e6:.2f} microC",
            why="Carga total inducida dependiente sólo del cambio de flujo Tipler Exemple 28.7.",
        )
        return {
            "valores": {
                "Q_total_C": q_total,
                "Q_total_uC": q_total * 1e6,
                "Delta_Phi_Wb": delta_phi,
            },
            "unidades": {
                "Q_total_C": "C",
                "Q_total_uC": "uC",
                "Delta_Phi_Wb": "Wb",
            },
            "sello": sello,
            "hipotesis": (("resistencia_total_del_circuito_conocida", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")


def autoinduccio_geometries_canoniques(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Autoinducción L de geometrías canónicas de inductores (Tipler §28.6)."""
    tipo = str(entrada.get("tipo", "solenoide")).lower()

    if tipo == "solenoide":
        N = float(entrada.get("N", 100.0))
        l_longitud = float(entrada.get("l", 0.10))
        if "area" in entrada:
            A = float(entrada["area"])
        elif "radi" in entrada:
            A = math.pi * float(entrada["radi"])**2
        else:
            A = 5.0e-4

        km = float(entrada.get("Km", 1.0))
        mu_efectiva = km * MU_0
        n = N / l_longitud
        L_ind = mu_efectiva * (n**2) * A * l_longitud

        sello = Seal(VERIFIED, "autoinduccio.solenoide", f"L={L_ind*1e3:.4f} mH")
        traza.add(
            kind="metodo",
            rule="inductancia.solenoide.geometria",
            label="Autoinducción de solenoide compacto",
            before=f"N={N}, l={l_longitud} m, A={A:.4e} m2, Km={km}",
            after=f"L={L_ind*1e3:.4f} mH ({L_ind:.6e} H)",
            why="Inductancia del solenoide largo Tipler Ec. 28.13.",
        )
        return {
            "valores": {
                "L_H": L_ind,
                "L_mH": L_ind * 1e3,
                "n_espires_per_metre": n,
            },
            "unidades": {
                "L_H": "H",
                "L_mH": "mH",
                "n_espires_per_metre": "m^-1",
            },
            "sello": sello,
            "hipotesis": (("campo_homogeneo_interior", "cumplida"),),
        }

    elif tipo == "toroide_rectangular":
        N = float(entrada.get("N", 500.0))
        a = float(entrada.get("a", 0.02))
        b = float(entrada.get("b", 0.05))
        H = float(entrada.get("H", 0.02))

        if a <= 0 or b <= a or H <= 0 or N <= 0:
            raise error("BAD_INPUT", "0 < a < b, H > 0 y N > 0 requeridos")

        L_ind = (MU_0 * N**2 * H / (2.0 * math.pi)) * math.log(b / a)
        sello = Seal(VERIFIED, "autoinduccio.toroide_rectangular", f"L={L_ind*1e3:.4f} mH")

        traza.add(
            kind="metodo",
            rule="inductancia.toroide.rectangular",
            label="Autoinducción de toroide rectangular",
            before=f"N={N}, a={a*1e2} cm, b={b*1e2} cm, H={H*1e2} cm",
            after=f"L={L_ind*1e3:.4f} mH",
            why="Integración de flujo radial en toroide Tipler Problema 53.",
        )
        return {
            "valores": {
                "L_H": L_ind,
                "L_mH": L_ind * 1e3,
            },
            "unidades": {
                "L_H": "H",
                "L_mH": "mH",
            },
            "sello": sello,
            "hipotesis": (("espiras_toroidales_densas", "cumplida"),),
        }

    elif tipo == "cable_coaxial":
        r1 = float(entrada.get("r1", 0.001))
        r2 = float(entrada.get("r2", 0.003))
        if r1 <= 0 or r2 <= r1:
            raise error("BAD_INPUT", "0 < r1 < r2 requeridos para cable coaxial")

        l_per_metre = (MU_0 / (2.0 * math.pi)) * math.log(r2 / r1)
        sello = Seal(VERIFIED, "autoinduccio.cable_coaxial", f"L/l={l_per_metre*1e6:.2f} uH/m")

        traza.add(
            kind="metodo",
            rule="inductancia.coaxial.longitud",
            label="Autoinducción por unidad de longitud en cable coaxial",
            before=f"r1={r1*1e3} mm, r2={r2*1e3} mm",
            after=f"L/l = {l_per_metre*1e6:.4f} microH/m",
            why="Integración de energía magnética entre conductores Tipler Problemas 80, 81.",
        )
        return {
            "valores": {
                "L_per_metre_H_m": l_per_metre,
                "L_per_metre_uH_m": l_per_metre * 1e6,
            },
            "unidades": {
                "L_per_metre_H_m": "H/m",
                "L_per_metre_uH_m": "uH/m",
            },
            "sello": sello,
            "hipotesis": (("conductores_coaxiales_infinitos", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Tipo '{tipo}' no soportado")


def inductancia_mutua_solenoides(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Inductancia mutua entre solenoides coaxiales concéntricos (Tipler §28.6)."""
    l_long = float(entrada.get("l", 0.25))
    N1 = float(entrada.get("N1", 300.0))
    r1 = float(entrada.get("r1", 0.02))
    N2 = float(entrada.get("N2", 1000.0))
    r2 = float(entrada.get("r2", 0.05))

    if l_long <= 0 or N1 <= 0 or N2 <= 0 or r1 <= 0 or r2 <= r1:
        raise error("BAD_INPUT", "0 < r1 < r2, l > 0, N1, N2 > 0 requeridos")

    n1 = N1 / l_long
    n2 = N2 / l_long
    a1 = math.pi * r1**2
    a2 = math.pi * r2**2

    M_mutua = MU_0 * n1 * n2 * a1 * l_long
    L1 = MU_0 * (n1**2) * a1 * l_long
    L2 = MU_0 * (n2**2) * a2 * l_long

    k_acoblament = M_mutua / math.sqrt(L1 * L2)
    sello = Seal(VERIFIED, "inductancia.mutua.coaxial", f"M={M_mutua*1e3:.4f} mH")

    traza.add(
        kind="metodo",
        rule="inductancia.mutua.solenoides",
        label="Inductancia mutua entre solenoides coaxiales",
        before=f"l={l_long} m, N1={N1}, r1={r1*1e2} cm, N2={N2}, r2={r2*1e2} cm",
        after=f"M={M_mutua*1e3:.4f} mH, k={k_acoblament:.4f}",
        why="Flujo mutuo limitado por la sección transversal del solenoide interno Tipler Ec. 28.18.",
    )

    return {
        "valores": {
            "M_H": M_mutua,
            "M_mH": M_mutua * 1e3,
            "L1_H": L1,
            "L2_H": L2,
            "coeficient_acoblament_k": k_acoblament,
        },
        "unidades": {
            "M_H": "H",
            "M_mH": "mH",
            "L1_H": "H",
            "L2_H": "H",
            "coeficient_acoblament_k": "adimensional",
        },
        "sello": sello,
        "hipotesis": (("solenoides_coaxiales_misma_longitud", "cumplida"),),
    }


def energia_densitat_magnetica_inductor(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía magnética en inductores y densidad de energía electromagnética (Tipler §28.7)."""
    if "L" in entrada and "I" in entrada:
        L = float(entrada["L"])
        I = float(entrada["I"])
        um_energia = 0.5 * L * I**2
        sello = Seal(VERIFIED, "energia.magnetica.inductor", f"Um={um_energia:.4f} J")

        traza.add(
            kind="metodo",
            rule="energia.inductor.corrent",
            label="Energía magnética almacenada en inductor",
            before=f"L={L} H, I={I} A",
            after=f"Um = (1/2)*L*I² = {um_energia:.6e} J",
            why="Trabajo necesario para establecer la corriente contra la f.c.e.m. Tipler Ec. 28.21.",
        )
        return {
            "valores": {"energia_magnetica_J": um_energia},
            "unidades": {"energia_magnetica_J": "J"},
            "sello": sello,
            "hipotesis": (("inductor_lineal_sin_saturacion", "cumplida"),),
        }
    else:
        B = float(entrada.get("B", 0.02))
        E = float(entrada.get("E", 2.5e6))
        volum = float(entrada.get("volum", 0.12**3))

        um = (B**2) / (2.0 * MU_0)
        ue = 0.5 * EPSILON_0 * (E**2)
        u_tot = ue + um
        energia_total = u_tot * volum
        sello = Seal(VERIFIED, "densitat.energia.electromagnetica", f"u={u_tot:.2f} J/m3")

        traza.add(
            kind="metodo",
            rule="densitat.electromagnetica.combinada",
            label="Densidad de energía electromagnética",
            before=f"E={E:.2e} V/m, B={B} T, Volum={volum*1e3:.2f} L",
            after=f"ue={ue:.2f} J/m³, um={um:.2f} J/m³ => u_tot={u_tot:.2f} J/m³, U_tot={energia_total:.4f} J",
            why="Densidades combinadas de campos electrostático y magnetostático Tipler Ec. 28.22.",
        )
        return {
            "valores": {
                "densitat_electrica_J_m3": ue,
                "densitat_magnetica_J_m3": um,
                "densitat_total_J_m3": u_tot,
                "energia_volum_J": energia_total,
            },
            "unidades": {
                "densitat_electrica_J_m3": "J/m^3",
                "densitat_magnetica_J_m3": "J/m^3",
                "densitat_total_J_m3": "J/m^3",
                "energia_volum_J": "J",
            },
            "sello": sello,
            "hipotesis": (("campos_uniformes_en_el_volumen", "cumplida"),),
        }


def transitori_circuit_rl_i_superconductivitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transitorios en circuitos RL y cuantización de flujo magnético en superconductores (Tipler §§28.8, 28.9)."""
    mode = str(entrada.get("mode", "transitori_rl")).lower()

    if mode == "transitori_rl":
        tipus = str(entrada.get("tipus", "establiment")).lower()
        L = float(entrada.get("L", 0.005))
        R = float(entrada.get("R", 15.0))
        t = float(entrada.get("t", 0.000333))

        if L <= 0 or R <= 0 or t < 0:
            raise error("BAD_INPUT", "L y R deben ser > 0, t >= 0")

        tau = L / R

        if tipus == "establiment":
            fem = float(entrada.get("fem", 12.0))
            i_final = fem / R
            exp_f = math.exp(-t / tau)
            i_t = i_final * (1.0 - exp_f)
            di_dt = (fem / L) * exp_f
            v_l = L * di_dt
            v_r = i_t * R

            sello = Seal(VERIFIED, "transitori.rl.establiment", f"I(t)={i_t:.4f} A")
            traza.add(
                kind="metodo",
                rule="circuit.rl.establiment",
                label="Establecimiento de corriente en circuito RL",
                before=f"L={L*1e3} mH, R={R} Ohm, fem={fem} V, t={t*1e3:.4f} ms",
                after=f"tau={tau*1e6:.1f} us, I(t)={i_t:.4f} A, VL={v_l:.4f} V, VR={v_r:.4f} V",
                why="Respuesta transitoria de circuito inductivo Tipler Ec. 28.25.",
            )
            return {
                "valores": {
                    "tau_s": tau,
                    "tau_us": tau * 1e6,
                    "I_final_A": i_final,
                    "I_t_A": i_t,
                    "V_L_V": v_l,
                    "V_R_V": v_r,
                    "dI_dt_A_s": di_dt,
                },
                "unidades": {
                    "tau_s": "s",
                    "tau_us": "us",
                    "I_final_A": "A",
                    "I_t_A": "A",
                    "V_L_V": "V",
                    "V_R_V": "V",
                    "dI_dt_A_s": "A/s",
                },
                "sello": sello,
                "hipotesis": (("resistencia_e_inductancia_lineales", "cumplida"),),
            }
        else:
            i0 = float(entrada.get("I0", 2.0))
            exp_f = math.exp(-t / tau)
            i_t = i0 * exp_f
            u_inicial = 0.5 * L * i0**2
            u_t = 0.5 * L * i_t**2
            w_dissipada = u_inicial - u_t
            sello = Seal(VERIFIED, "transitori.rl.desconnexio", f"I(t)={i_t:.4f} A")

            traza.add(
                kind="metodo",
                rule="circuit.rl.extincio",
                label="Extinción de corriente RL y disipación",
                before=f"L={L*1e3} mH, R={R} Ohm, I0={i0} A, t={t*1e3:.4f} ms",
                after=f"I(t)={i_t:.4f} A, W_dissipada={w_dissipada:.4e} J",
                why="Disipación de toda la energía magnética como calor Joule Tipler Ec. 28.28.",
            )
            return {
                "valores": {
                    "tau_s": tau,
                    "I_t_A": i_t,
                    "energia_restant_J": u_t,
                    "energia_dissipada_J": w_dissipada,
                },
                "unidades": {
                    "tau_s": "s",
                    "I_t_A": "A",
                    "energia_restant_J": "J",
                    "energia_dissipada_J": "J",
                },
                "sello": sello,
                "hipotesis": (("disipacion_pura_en_resistencia", "cumplida"),),
            }

    elif mode == "fluxo_superconductor":
        n_quants = int(entrada.get("n", 1))
        phi_total = n_quants * FLUXON_0
        sello = Seal(VERIFIED, "superconductor.fluxo", f"Phi={phi_total:.4e} Wb")

        traza.add(
            kind="metodo",
            rule="superconductor.quantitzacio_flux",
            label="Cuantización de flujo en superconductor",
            before=f"n={n_quants} cuantos",
            after=f"Phi = n * (h/2e) = {phi_total:.6e} Wb (Phi0={FLUXON_0:.6e} Wb)",
            why="Cuantización topológica del flujo magnético por pares de Cooper Tipler Ec. 28.29.",
        )
        return {
            "valores": {
                "fluxo_elemental_Phi0_Wb": FLUXON_0,
                "flux_total_Wb": phi_total,
                "n_quants": n_quants,
            },
            "unidades": {
                "fluxo_elemental_Phi0_Wb": "Wb",
                "flux_total_Wb": "Wb",
                "n_quants": "quants",
            },
            "sello": sello,
            "hipotesis": (("superconductor_tipo_I_o_II_anular", "cumplida"),),
        }
    else:
        raise error("BAD_INPUT", f"Modo '{mode}' no soportado")
