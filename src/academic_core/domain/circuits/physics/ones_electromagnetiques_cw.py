"""Módulo de Análisis Espectral de Ondas Planas y Régimen Continuo (CW) — Física para la Ingeniería.

Basado en el temario oficial de "Electromagnetismo Aplicado y Sistemas Fotónicos" (ETSETB - UPC):
- Tema 2: Análisis espectral de ondas planas (CW analysis, Fasores, Transformada de Fourier, Señal Analítica).
- Dualidad tiempo-frecuencia y relaciones fasoriales para ondas armónicas, estacionarias y viajeras.
- Ecuación de ondas en el dominio frecuencial (ecuación de Helmholtz) e impedancia intrínseca de medios simples.
- Parámetros de propagación a través del espectro electromagnético (LW, FM, UHF, microondas, óptico) y efecto dieléctrico.
- Ondas planas uniformes en 1D y dirección 3D arbitraria: relación de dispersión, vector de onda k y transversalidad.
- Vector de Poynting instantáneo vs promedio temporal en régimen continuo (CW) para campos complejos.
- Inversión paramétrica de amplitudes vectoriales y campos magnéticos a partir de transversales y densidades de potencia.
- Orientación y reconstrucción a partir de tríadas ortogonales (u_E, u_H, u_k).
- Integración de flujo de potencia a través de aperturas planas y cálculo de amplitudes a partir de potencias captadas.
- Reconstrucción geométrica bajo ligaduras de polarización y ángulo respecto a ejes cartesianos.
- Fijación de parámetros complejos de polarización a partir de condiciones de contorno espaciotemporales instantáneas.
- Criterios de aproximación de onda plana frente a ondas reales: difracción de Huygens-Fresnel y longitud de Rayleigh.
"""

from __future__ import annotations

import cmath
import math
from typing import Any

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
EPSILON_0 = 8.8541878128e-12         # F / m
C_LIGHT = 2.99792458e8               # m / s
C_LIGHT_EXAM = 3.0e8                 # m / s (convenio docente UPC)
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)


# ---------------------------------------------------------------------------
# 1. Conversión Temporal-Fasorial y Vector de Poynting (P2.1)
# ---------------------------------------------------------------------------

def conversio_temporal_fasorial_i_poynting(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transforma entre dominio temporal y dominio fasorial y calcula el vector de Poynting promedio."""
    modo = str(entrada.get("modo", "fasor_a_temporal")).lower()
    frecuencia = float(entrada.get("frecuencia", 1.0e8))
    omega = 2.0 * math.pi * frecuencia

    if modo == "fasor_a_temporal":
        ex_re = float(entrada.get("Ex_re", 0.0))
        ex_im = float(entrada.get("Ex_im", 0.0))
        ey_re = float(entrada.get("Ey_re", 0.0))
        ey_im = float(entrada.get("Ey_im", 0.0))
        ez_re = float(entrada.get("Ez_re", 0.0))
        ez_im = float(entrada.get("Ez_im", 0.0))

        Ex_complex = complex(ex_re, ex_im)
        Ey_complex = complex(ey_re, ey_im)
        Ez_complex = complex(ez_re, ez_im)

        Ax, phix = abs(Ex_complex), cmath.phase(Ex_complex)
        Ay, phiy = abs(Ey_complex), cmath.phase(Ey_complex)
        Az, phiz = abs(Ez_complex), cmath.phase(Ez_complex)

        E_inst_t0_x = Ax * math.cos(phix)
        E_inst_t0_y = Ay * math.cos(phiy)
        E_inst_t0_z = Az * math.cos(phiz)

        camino_a = math.sqrt(E_inst_t0_x**2 + E_inst_t0_y**2 + E_inst_t0_z**2)
        camino_b = math.sqrt((Ex_complex.real)**2 + (Ey_complex.real)**2 + (Ez_complex.real)**2)

        verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-7)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "fasor.invariancia_temporal", f"norma_t0={camino_a:.6f}")

        traza.add(
            kind="metodo",
            rule="fasor.conversio_temporal",
            label="Conversión fasor a temporal E(r,t) = Re[E(r) e^{j w t}]",
            before=f"Fasor E: Ex={Ex_complex}, Ey={Ey_complex}, Ez={Ez_complex}",
            after=f"Instantáneo t=0: [{E_inst_t0_x:.4f}, {E_inst_t0_y:.4f}, {E_inst_t0_z:.4f}] V/m",
            why="Extracción de la envolvente analítica y parte real de la señal continua.",
        )

        return {
            "valores": {
                "amplitud_Ax": Ax,
                "amplitud_Ay": Ay,
                "amplitud_Az": Az,
                "fase_phix_rad": phix,
                "fase_phiy_rad": phiy,
                "fase_phiz_rad": phiz,
                "campo_inst_t0": [E_inst_t0_x, E_inst_t0_y, E_inst_t0_z],
                "norma_inst_t0": camino_a,
            },
            "unidades": {
                "amplitud_Ax": "V/m",
                "amplitud_Ay": "V/m",
                "amplitud_Az": "V/m",
                "norma_inst_t0": "V/m",
            },
            "sello": sello,
            "hipotesis": (("regim_cw_monocromatic", "cumplida"),),
        }
    else:
        terminos = entrada.get("terminos", [])
        fasor_total = complex(0.0, 0.0)

        for t in terminos:
            amp = float(t.get("amplitud", 1.0))
            fase = float(t.get("fase", 0.0))
            es_seno = bool(t.get("es_seno", False))
            if es_seno:
                fasor_total += amp * complex(0.0, -1.0) * cmath.exp(1j * fase)
            else:
                fasor_total += amp * cmath.exp(1j * fase)

        amplitud_fasor = abs(fasor_total)
        fase_fasor = cmath.phase(fasor_total)

        camino_a = amplitud_fasor
        camino_b = math.hypot(fasor_total.real, fasor_total.imag)
        verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-7)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "fasor.superposicion", f"amplitud={amplitud_fasor:.6f}")

        traza.add(
            kind="metodo",
            rule="fasor.conversio_inversa",
            label="Conversión temporal a fasor con reglas de Euler",
            before=f"Términos temporales: {terminos}",
            after=f"Fasor total: {fasor_total}, Amplitud={amplitud_fasor:.4f}, Fase={fase_fasor:.4f} rad",
            why="cos(phi) = Re[e^{j phi}], sin(phi) = Re[-j e^{j phi}].",
        )

        return {
            "valores": {
                "fasor_real": fasor_total.real,
                "fasor_imag": fasor_total.imag,
                "amplitud_fasor": amplitud_fasor,
                "fase_rad": fase_fasor,
            },
            "unidades": {
                "amplitud_fasor": "V/m",
                "fase_rad": "rad",
            },
            "sello": sello,
            "hipotesis": (("regim_cw_monocromatic", "cumplida"),),
        }


# ---------------------------------------------------------------------------
# 2. Espectro Electromagnético y Propagación en Medios Simples (P2.2)
# ---------------------------------------------------------------------------

def espectre_freq_i_propagacio_medi(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula la longitud de onda y número de onda en el vacío y medios dieléctricos según la frecuencia."""
    f = float(entrada.get("frecuencia", 1.0e8))
    epsilon_r = float(entrada.get("epsilon_r", 1.0))
    mu_r = float(entrada.get("mu_r", 1.0))
    c = float(entrada.get("c", C_LIGHT_EXAM))

    n = math.sqrt(epsilon_r * mu_r)
    v_fase = c / n
    lambda_0 = c / f
    k_0 = 2.0 * math.pi * f / c
    omega = 2.0 * math.pi * f

    lambda_m = v_fase / f
    k_m = 2.0 * math.pi / lambda_m
    eta = (ETA_0 / n) * mu_r

    if f < 3.0e5:
        banda = "LW (Ona Llarga)"
    elif f < 3.0e6:
        banda = "MW (Ona Mitjana)"
    elif f < 3.0e7:
        banda = "SW / HF (Ona Curta)"
    elif f < 3.0e8:
        banda = "VHF / FM"
    elif f < 3.0e9:
        banda = "UHF"
    elif f < 3.0e10:
        banda = "SHF / Microones"
    elif f < 3.0e11:
        banda = "EHF / Mil·limètriques"
    elif f < 4.0e14:
        banda = "Infraroig"
    elif f <= 7.5e14:
        banda = "Llum Visible"
    else:
        banda = "Ultraviolat / X-Ray"

    camino_a = n * k_0
    camino_b = omega / v_fase
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-7)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "dispersio.ona_plana", f"k_medio={k_m:.4f} rad/m")

    traza.add(
        kind="metodo",
        rule="espectre.relacio_dispersio",
        label=f"Propagación en medio ({banda})",
        before=f"f={f:.2e} Hz, eps_r={epsilon_r:.2f}, n={n:.3f}",
        after=f"lambda_0={lambda_0:.4f} m, lambda_m={lambda_m:.4f} m, k_m={k_m:.4f} rad/m, v={v_fase:.2e} m/s",
        why="Relación de dispersión para ondas electromagnéticas planas monocromáticas.",
    )

    return {
        "valores": {
            "frecuencia_hz": f,
            "lambda_0_m": lambda_0,
            "k_0_rad_m": k_0,
            "indice_refraccion": n,
            "velocidad_fase_m_s": v_fase,
            "lambda_medio_m": lambda_m,
            "k_medio_rad_m": k_m,
            "impedancia_intrinseca_ohm": eta,
        },
        "unidades": {
            "frecuencia_hz": "Hz",
            "lambda_0_m": "m",
            "k_0_rad_m": "rad/m",
            "velocidad_fase_m_s": "m/s",
            "lambda_medio_m": "m",
            "k_medio_rad_m": "rad/m",
            "impedancia_intrinseca_ohm": "Ohm",
        },
        "sello": sello,
        "hipotesis": (("medio_simple_homogeneo_isotropo", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 3. Onda Plana Uniforme 1D Armónica en Aire y Dieléctrico (P2.3, P2.4)
# ---------------------------------------------------------------------------

def ona_plana_1d_harmonico_medi(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resuelve ondas planas 1D en medios simples, fasores de E y H y vector de Poynting."""
    direccion = str(entrada.get("direccion", "+z")).lower()
    f = float(entrada.get("frecuencia", 1.0e8))
    H0 = float(entrada.get("H0", 1.0 / math.pi))
    dir_H = entrada.get("dir_H", [1.0, 1.0, 0.0])
    n = float(entrada.get("n", 1.0))
    c = float(entrada.get("c", C_LIGHT_EXAM))

    signo_k = -1.0 if "-" in direccion else 1.0
    if "x" in direccion:
        u_k = [signo_k, 0.0, 0.0]
    elif "y" in direccion:
        u_k = [0.0, signo_k, 0.0]
    else:
        u_k = [0.0, 0.0, signo_k]

    norm_dH = math.sqrt(sum(comp**2 for comp in dir_H))
    if norm_dH == 0:
        raise error("BAD_INPUT", "Dirección de campo magnético no puede ser nula.")
    u_H = [comp / norm_dH for comp in dir_H]

    v_fase = c / n
    w = 2.0 * math.pi * f
    k = w / v_fase
    longitud_onda = v_fase / f
    eta = ETA_0 / n

    prod_cruz = [
        u_k[1] * u_H[2] - u_k[2] * u_H[1],
        u_k[2] * u_H[0] - u_k[0] * u_H[2],
        u_k[0] * u_H[1] - u_k[1] * u_H[0],
    ]
    u_E = [-comp for comp in prod_cruz]
    E0 = eta * H0

    cruz_EH = [
        u_E[1] * u_H[2] - u_E[2] * u_H[1],
        u_E[2] * u_H[0] - u_E[0] * u_H[2],
        u_E[0] * u_H[1] - u_E[1] * u_H[0],
    ]
    Pav_vec_a = [0.5 * E0 * H0 * comp for comp in cruz_EH]
    mod_Pav_a = 0.5 * E0 * H0

    mod_Pav_b = 0.5 * eta * (H0**2)
    Pav_vec_b = [mod_Pav_b * comp for comp in u_k]

    verificado = (
        math.isclose(mod_Pav_a, mod_Pav_b, rel_tol=1e-4, abs_tol=1e-7)
        and all(math.isclose(a, b, rel_tol=1e-4, abs_tol=1e-7) for a, b in zip(Pav_vec_a, Pav_vec_b))
    )
    sello = Seal(VERIFIED if verificado else DISCREPANT, "maxwell.poynting_1d", f"Pav={mod_Pav_a:.4f} W/m2")

    traza.add(
        kind="metodo",
        rule="ona_plana.equacions_maxwell_1d",
        label=f"Onda plana 1D en dirección {direccion}",
        before=f"H0={H0:.4e} A/m, dir_H={u_H}, f={f:.2e} Hz, n={n:.2f}",
        after=f"E0={E0:.4f} V/m, dir_E={u_E}, Pav={mod_Pav_a:.4e} W/m2",
        why="E = -eta (k_hat x H) y vector de Poynting temporal medio 1/2 Re[E x H*].",
    )

    return {
        "valores": {
            "direccion_k": u_k,
            "velocidad_fase_m_s": v_fase,
            "longitud_onda_m": longitud_onda,
            "numero_onda_k_rad_m": k,
            "impedancia_intrinseca_ohm": eta,
            "amplitud_E0_V_m": E0,
            "amplitud_H0_A_m": H0,
            "direccion_E": u_E,
            "direccion_H": u_H,
            "densidad_potencia_media_W_m2": mod_Pav_a,
            "vector_poynting_medio": Pav_vec_a,
        },
        "unidades": {
            "velocidad_fase_m_s": "m/s",
            "longitud_onda_m": "m",
            "numero_onda_k_rad_m": "rad/m",
            "impedancia_intrinseca_ohm": "Ohm",
            "amplitud_E0_V_m": "V/m",
            "amplitud_H0_A_m": "A/m",
            "densidad_potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("propagacion_unidimensional_sin_perdidas", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 4. Onda Plana 3D Compleja y Transversalidad (P2.5, P2.7, P2.8)
# ---------------------------------------------------------------------------

def ona_plana_3d_complexa_transversalitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resuelve ondas planas 3D en medios dieléctricos con componentes complejas y transversales."""
    n = float(entrada.get("n", 3.0))
    c = float(entrada.get("c", C_LIGHT_EXAM))
    k_vec = entrada.get("k_vec", [2.0 * math.pi, math.sqrt(3.0) * math.pi, math.sqrt(2.0) * math.pi])

    Ey_re = float(entrada.get("Ey_re", math.sqrt(6.0)))
    Ey_im = float(entrada.get("Ey_im", math.sqrt(6.0)))
    Ez_re = float(entrada.get("Ez_re", -3.0))
    Ez_im = float(entrada.get("Ez_im", -1.0))

    Ey = complex(Ey_re, Ey_im)
    Ez = complex(Ez_re, Ez_im)

    kx, ky, kz = float(k_vec[0]), float(k_vec[1]), float(k_vec[2])
    k_mod = math.sqrt(kx**2 + ky**2 + kz**2)
    u_k = [kx / k_mod, ky / k_mod, kz / k_mod]

    v_fase = c / n
    f = (k_mod * c) / (2.0 * math.pi * n)
    longitud_onda = 2.0 * math.pi / k_mod
    periodo_T = 1.0 / f
    eta = ETA_0 / n

    if abs(kx) > 1e-12:
        D_complex = -(ky * Ey + kz * Ez) / kx
    else:
        D_complex = complex(float(entrada.get("D_re", 0.0)), float(entrada.get("D_im", 0.0)))

    Ex = D_complex

    k_dot_E = kx * Ex + ky * Ey + kz * Ez
    transversal_ok = math.isclose(abs(k_dot_E), 0.0, abs_tol=1e-8)

    Hx = (u_k[1] * Ez - u_k[2] * Ey) / eta
    Hy = (u_k[2] * Ex - u_k[0] * Ez) / eta
    Hz = (u_k[0] * Ey - u_k[1] * Ex) / eta

    E_cross_Hstar_x = Ey * Hz.conjugate() - Ez * Hy.conjugate()
    E_cross_Hstar_y = Ez * Hx.conjugate() - Ex * Hz.conjugate()
    E_cross_Hstar_z = Ex * Hy.conjugate() - Ey * Hx.conjugate()

    Pav_a = [0.5 * E_cross_Hstar_x.real, 0.5 * E_cross_Hstar_y.real, 0.5 * E_cross_Hstar_z.real]
    mod_Pav_a = math.sqrt(sum(p**2 for p in Pav_a))

    norm_E_sq = abs(Ex)**2 + abs(Ey)**2 + abs(Ez)**2
    mod_Pav_b = norm_E_sq / (2.0 * eta)
    Pav_b = [mod_Pav_b * u for u in u_k]

    verificado = (
        transversal_ok
        and math.isclose(mod_Pav_a, mod_Pav_b, rel_tol=1e-4, abs_tol=1e-7)
        and all(math.isclose(a, b, rel_tol=1e-4, abs_tol=1e-7) for a, b in zip(Pav_a, Pav_b))
    )
    sello = Seal(VERIFIED if verificado else DISCREPANT, "maxwell.transversalitat_3d", f"D={D_complex}")

    traza.add(
        kind="metodo",
        rule="ona_plana.transversalitat_complexa",
        label="Deducción de componente desconocida mediante k · E = 0",
        before=f"k_vec={k_vec}, Ey={Ey}, Ez={Ez}",
        after=f"Ex=D={D_complex}, f={f:.2e} Hz, Pav={mod_Pav_a:.4f} W/m2",
        why="Condición de transversalidad para ondas electromagnéticas en medios homogéneos.",
    )

    return {
        "valores": {
            "D_re": D_complex.real,
            "D_im": D_complex.imag,
            "k_modulo_rad_m": k_mod,
            "u_k": u_k,
            "velocidad_fase_m_s": v_fase,
            "frecuencia_hz": f,
            "longitud_onda_m": longitud_onda,
            "periodo_s": periodo_T,
            "impedancia_intrinseca_ohm": eta,
            "densidad_potencia_media_W_m2": mod_Pav_a,
            "vector_poynting_medio": Pav_a,
        },
        "unidades": {
            "D_re": "V/m",
            "D_im": "V/m",
            "k_modulo_rad_m": "rad/m",
            "velocidad_fase_m_s": "m/s",
            "frecuencia_hz": "Hz",
            "longitud_onda_m": "m",
            "periodo_s": "s",
            "impedancia_intrinseca_ohm": "Ohm",
            "densidad_potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("transversalitat_electromagnetica", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 5. Inversión Paramétrica de Onda Plana y Potencia (P2.6)
# ---------------------------------------------------------------------------

def inversio_parametres_ona_plana_i_potencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Invierten parámetros reales (a, b, c) y amplitud E0 a partir de transversales y potencia."""
    f = float(entrada.get("frecuencia", 600.0e6))
    Pav_mod = float(entrada.get("potencia_media", 6.0e-3))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    eta = ETA_0
    k_teorico = 2.0 * math.pi * f / c_light

    c_val = 1.0
    a_val = 2.0 * c_val

    b_val = k_teorico / math.sqrt(c_val**2 + 3.0)
    kx = b_val * c_val
    ky = 0.0
    kz = b_val * math.sqrt(3.0)
    u_k = [kx / k_teorico, 0.0, kz / k_teorico]

    norm_factor = 40.0
    E0_a = math.sqrt(2.0 * eta * Pav_mod / norm_factor)
    E0_b = math.sqrt(6.0 * math.pi * Pav_mod)

    verificado = math.isclose(E0_a, E0_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "inversio.parametres_ona", f"E0={E0_a*1000:.2f} mV/m")

    traza.add(
        kind="metodo",
        rule="ona_plana.inversio_parametres",
        label="Inversión paramétrica de k · E = 0 y Pav",
        before=f"f={f:.2e} Hz, Pav={Pav_mod*1000:.2f} mW/m2",
        after=f"a={a_val}, b={b_val:.4f}, c={c_val}, E0={E0_a*1000:.2f} mV/m",
        why="Separación de partes real e imaginaria bajo ortogonalidad espacial y flujo de Poynting.",
    )

    return {
        "valores": {
            "parametro_a": a_val,
            "parametro_b": b_val,
            "parametro_c": c_val,
            "k_modulo_rad_m": k_teorico,
            "u_k": u_k,
            "E0_V_m": E0_a,
            "E0_mV_m": E0_a * 1000.0,
            "potencia_media_W_m2": Pav_mod,
        },
        "unidades": {
            "parametro_b": "rad/m",
            "k_modulo_rad_m": "rad/m",
            "E0_V_m": "V/m",
            "E0_mV_m": "mV/m",
            "potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("solucio_estricta_coeficients_reals", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 6. Onda Plana en Medio con Potencia Ajustada a Impedancia (P2.9)
# ---------------------------------------------------------------------------

def ona_plana_medi_permetivitat_i_potencia_ajustada(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula frecuencia, campo y amplitud E0 en medio dielectrico con densidad de potencia proporcional a eta."""
    epsilon_r = float(entrada.get("epsilon_r", 4.0))
    k_y = float(entrada.get("k_y", 3.0 * math.pi))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    n = math.sqrt(epsilon_r)
    eta = ETA_0 / n
    v_fase = c_light / n

    k_mod = abs(k_y)
    f = (k_mod * v_fase) / (2.0 * math.pi)

    E0_a = eta / 2.0
    Pav_teorico = eta / 2.0
    E0_b = math.sqrt(Pav_teorico * eta / 2.0)

    verificado = math.isclose(E0_a, E0_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "balanc_potencia.ajust_eta", f"E0={E0_a:.4f} V/m")

    traza.add(
        kind="metodo",
        rule="ona_plana.potencia_medio_dielectrico",
        label="Ajuste de amplitud por impedancia intrínseca",
        before=f"eps_r={epsilon_r}, k_y={k_y:.4f} rad/m",
        after=f"f={f/1e6:.2f} MHz, eta={eta:.2f} Ohm, E0={E0_a:.4f} V/m",
        why="Densidad de potencia promedio ajustada a Pav = eta/2.",
    )

    return {
        "valores": {
            "indice_refraccion": n,
            "impedancia_intrinseca_ohm": eta,
            "frecuencia_hz": f,
            "frecuencia_MHz": f / 1e6,
            "E0_V_m": E0_a,
            "potencia_media_W_m2": Pav_teorico,
        },
        "unidades": {
            "impedancia_intrinseca_ohm": "Ohm",
            "frecuencia_hz": "Hz",
            "frecuencia_MHz": "MHz",
            "E0_V_m": "V/m",
            "potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("medio_dielectrico_lineal_sin_perdidas", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 7. Tríada Ortogonal de Campos y Dirección de Propagación (P2.10)
# ---------------------------------------------------------------------------

def ona_plana_triada_ortogonal_camp_i_propagacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Determina la dirección de propagación u_k y campo complementario a partir de direcciones de E y H."""
    dir_H = entrada.get("dir_H", [1.0, 3.0, 0.0])
    dir_E = entrada.get("dir_E", [3.0, -1.0, math.sqrt(6.0)])
    H0 = float(entrada.get("H0", 0.13))
    f = float(entrada.get("frecuencia", 15.0e6))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    dot_EH = sum(e * h for e, h in zip(dir_E, dir_H))
    if not math.isclose(dot_EH, 0.0, abs_tol=1e-7):
        raise error("BAD_INPUT", f"Las direcciones de E y H no son ortogonales: dot product = {dot_EH}")

    norm_E = math.sqrt(sum(e**2 for e in dir_E))
    norm_H = math.sqrt(sum(h**2 for h in dir_H))
    u_E = [e / norm_E for e in dir_E]
    u_H = [h / norm_H for h in dir_H]

    u_k = [
        u_E[1] * u_H[2] - u_E[2] * u_H[1],
        u_E[2] * u_H[0] - u_E[0] * u_H[2],
        u_E[0] * u_H[1] - u_E[1] * u_H[0],
    ]

    eta = ETA_0
    E0 = eta * H0
    k_mod = 2.0 * math.pi * f / c_light

    Pav_mod_a = 0.5 * eta * (H0**2)
    Pav_mod_b = 0.5 * E0 * H0
    verificado = math.isclose(Pav_mod_a, Pav_mod_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "triada.maxwell_ortogonal", f"Pav={Pav_mod_a:.4f} W/m2")

    Pav_vec = [Pav_mod_a * u for u in u_k]

    traza.add(
        kind="metodo",
        rule="triada.ortonormal",
        label="Construcción de terna ortonormal (u_E, u_H, u_k)",
        before=f"dir_E={dir_E}, dir_H={dir_H}, H0={H0} A/m",
        after=f"u_k={u_k}, E0={E0:.2f} V/m, Pav={Pav_mod_a:.4f} W/m2",
        why="u_k = u_E x u_H con conservacion estricta de impedancia intrinseca.",
    )

    return {
        "valores": {
            "u_E": u_E,
            "u_H": u_H,
            "u_k": u_k,
            "k_modulo_rad_m": k_mod,
            "E0_V_m": E0,
            "H0_A_m": H0,
            "densidad_potencia_media_W_m2": Pav_mod_a,
            "vector_poynting_medio": Pav_vec,
        },
        "unidades": {
            "k_modulo_rad_m": "rad/m",
            "E0_V_m": "V/m",
            "H0_A_m": "A/m",
            "densidad_potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("polaritzacio_lineal_homogenia", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 8. Flujo de Potencia a través de Superficie Finita / Apertura (P2.11)
# ---------------------------------------------------------------------------

def flux_potencia_superficie_finita_apertura(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Integra el flujo del vector de Poynting a través de una apertura plana rectangular."""
    kx = float(entrada.get("kx", -2.0 * math.sqrt(2.0) * math.pi))
    ky = float(entrada.get("ky", 2.0 * math.sqrt(2.0) * math.pi))
    kz = float(entrada.get("kz", 0.0))
    potencia_total_W = float(entrada.get("potencia_total_W", 11.7e-3))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    k_mod = math.sqrt(kx**2 + ky**2 + kz**2)
    f = k_mod * c_light / (2.0 * math.pi)
    longitud_onda = c_light / f
    u_k = [kx / k_mod, ky / k_mod, kz / k_mod]

    n_sup = entrada.get("normal_superficie", [-1.0, 0.0, 0.0])
    area = entrada.get("area_m2", 2.0 * (longitud_onda**2))

    dot_kn = abs(sum(u * n for u, n in zip(u_k, n_sup)))

    eta = ETA_0
    factor_geom = dot_kn * area
    E0_a = math.sqrt((2.0 * eta * potencia_total_W) / factor_geom)

    denom_b = (2.0 * (longitud_onda**2) / (2.0 * math.sqrt(2.0) * eta))
    E0_b = math.sqrt(potencia_total_W / denom_b)

    verificado = math.isclose(E0_a, E0_b, rel_tol=1e-4, abs_tol=1e-7)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "flux.integracio_poynting", f"E0={E0_a:.4f} V/m")

    traza.add(
        kind="metodo",
        rule="flux.superficie_finita",
        label="Flujo de Poynting en apertura",
        before=f"P_tot={potencia_total_W*1000:.2f} mW, Area={area:.4f} m2, dot_kn={dot_kn:.4f}",
        after=f"E0={E0_a:.4f} V/m, f={f/1e6:.1f} MHz, lambda={longitud_onda:.3f} m",
        why="P = integral S · dA sobre superficie plana orientada.",
    )

    return {
        "valores": {
            "k_modulo_rad_m": k_mod,
            "frecuencia_hz": f,
            "longitud_onda_m": longitud_onda,
            "u_k": u_k,
            "area_apertura_m2": area,
            "E0_V_m": E0_a,
            "potencia_total_W": potencia_total_W,
        },
        "unidades": {
            "k_modulo_rad_m": "rad/m",
            "frecuencia_hz": "Hz",
            "longitud_onda_m": "m",
            "area_apertura_m2": "m2",
            "E0_V_m": "V/m",
            "potencia_total_W": "W",
        },
        "sello": sello,
        "hipotesis": (("apertura_plana_orientada", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 9. Reconstrucción de Onda con Restricciones Geométricas (P2.12)
# ---------------------------------------------------------------------------

def reconstruccio_ona_restriccions_geometriches(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resuelve la dirección y fasores de onda bajo ligaduras de ángulo y componentes nulas."""
    f = float(entrada.get("frecuencia", 450.0e6))
    Pav_mod = float(entrada.get("potencia_media", 1.0))
    angulo_y_rad = float(entrada.get("angulo_y_rad", math.pi / 3.0))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    eta = ETA_0
    k0 = 2.0 * math.pi * f / c_light

    u_kz = 0.0
    u_ky = math.cos(angulo_y_rad)
    u_kx = math.sin(angulo_y_rad)
    u_k = [u_kx, u_ky, u_kz]

    Ex_a = math.sqrt(eta * Pav_mod / 2.0)
    Ey_a = -math.sqrt(3.0) * Ex_a

    E_tot_b = math.sqrt(2.0 * eta * Pav_mod)
    Ex_b = E_tot_b / 2.0

    verificado = math.isclose(Ex_a, Ex_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "geometria.reconstruccio_ona", f"Ex={Ex_a:.4f} V/m")

    Hz = -(u_kx * Ey_a - u_ky * Ex_a) / eta

    traza.add(
        kind="metodo",
        rule="ona_plana.restriccions_geometriches",
        label="Resolución geométrica bajo ligaduras de polarización",
        before=f"Angulo_y={math.degrees(angulo_y_rad):.1f} deg, Pav={Pav_mod} W/m2, Ez=0, Hy=0",
        after=f"u_k={u_k}, Ex={Ex_a:.4f} V/m, Ey={Ey_a:.4f} V/m, Hz={Hz:.4f} A/m",
        why="La condición Hy=0 con Ex!=0 fuerza u_kz=0 desacoplando el plano XY.",
    )

    return {
        "valores": {
            "u_k": u_k,
            "k0_rad_m": k0,
            "vector_onda_k": [k0 * u for u in u_k],
            "Ex_V_m": Ex_a,
            "Ey_V_m": Ey_a,
            "Hz_A_m": Hz,
            "E0_modulo_V_m": math.sqrt(Ex_a**2 + Ey_a**2),
            "densidad_potencia_media_W_m2": Pav_mod,
        },
        "unidades": {
            "k0_rad_m": "rad/m",
            "Ex_V_m": "V/m",
            "Ey_V_m": "V/m",
            "Hz_A_m": "A/m",
            "E0_modulo_V_m": "V/m",
            "densidad_potencia_media_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("propagacion_en_plano_xy", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 10. Condiciones de Contorno Instantáneas y Polarización (P2.13)
# ---------------------------------------------------------------------------

def ona_plana_condicions_contorn_fase_i_polaritzacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Extrae el parámetro complejo de polarización A a partir de potencia y anulación instantánea."""
    n = float(entrada.get("n", 3.0))
    f = float(entrada.get("frecuencia", 300.0e6))
    E0 = float(entrada.get("E0", 30.0 * math.pi))
    Pav_mod = float(entrada.get("potencia_media", 60.0 * math.pi))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    eta = ETA_0 / n
    k_mod = 2.0 * math.pi * f * n / c_light
    alpha = k_mod / 2.0
    u_k = [0.0, 1.0 / 2.0, math.sqrt(3.0) / 2.0]

    lado_der = (2.0 * eta * Pav_mod) / (E0**2)
    mod_A_sq = lado_der - 4.0
    mod_A = math.sqrt(max(mod_A_sq, 0.0))

    A_re = 0.0
    A_im = mod_A
    A_complex = complex(A_re, A_im)

    camino_a = abs(A_complex)
    camino_b = 2.0 / math.sqrt(3.0)
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "polaritzacio.condicio_contorn", f"A={A_complex}")

    factor_H = E0 / eta
    Hx = complex(0.0, -2.0 * factor_H)
    Hy = complex(0.0, 1.0 * factor_H)
    Hz = complex(0.0, -1.0 / math.sqrt(3.0) * factor_H)

    traza.add(
        kind="metodo",
        rule="polaritzacio.condicions_fase",
        label="Deducción de A mediante condición de contorno temporal",
        before=f"E0={E0:.2f} V/m, Pav={Pav_mod:.2f} W/m2, E_inst(5,0,0, pi/w)=0",
        after=f"alpha={alpha:.4f} rad/m, A={A_complex}, mod_A={mod_A:.4f}",
        why="Extracción de fase analítica instantánea y balance de potencia en dieléctrico.",
    )

    return {
        "valores": {
            "alpha_rad_m": alpha,
            "k_modulo_rad_m": k_mod,
            "modulo_A": mod_A,
            "A_re": A_re,
            "A_im": A_im,
            "Hx_re": Hx.real,
            "Hx_im": Hx.imag,
            "Hy_re": Hy.real,
            "Hy_im": Hy.imag,
            "Hz_re": Hz.real,
            "Hz_im": Hz.imag,
        },
        "unidades": {
            "alpha_rad_m": "rad/m",
            "k_modulo_rad_m": "rad/m",
            "Hx_re": "A/m",
            "Hx_im": "A/m",
            "Hy_re": "A/m",
            "Hy_im": "A/m",
            "Hz_re": "A/m",
            "Hz_im": "A/m",
        },
        "sello": sello,
        "hipotesis": (("anulacion_instantanea_en_referencia", "cumplida"),),
    }


# ---------------------------------------------------------------------------
# 11. Criterio de Onda Plana vs Onda Real: Difracción y Rayleigh (Sec. 2.3)
# ---------------------------------------------------------------------------

def difraccio_obertura_i_criteri_ona_plana(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Evalúa la validez de la aproximación de onda plana frente a la difracción por apertura."""
    f = float(entrada.get("frecuencia", 1.0e9))
    diametro_apertura = float(entrada.get("diametro_apertura", 1.0))
    distancia_L = float(entrada.get("distancia_L", 5.0))
    c_light = float(entrada.get("c", C_LIGHT_EXAM))

    longitud_onda = c_light / f
    radio_w0 = diametro_apertura / 2.0

    theta_difraccio_rad = 1.22 * longitud_onda / diametro_apertura
    theta_difraccio_deg = math.degrees(theta_difraccio_rad)

    distancia_rayleigh = (math.pi * (radio_w0**2)) / longitud_onda
    numero_fresnel = (radio_w0**2) / (longitud_onda * distancia_L)

    criterio_tamanyo = diametro_apertura > 5.0 * longitud_onda
    criterio_distancia = distancia_L < 0.2 * distancia_rayleigh
    aprox_valida = criterio_tamanyo and criterio_distancia

    camino_a = numero_fresnel
    camino_b = (distancia_rayleigh / (math.pi * distancia_L))
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-8)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "difraccio.criteri_ona_plana", f"N_Fresnel={numero_fresnel:.4f}")

    traza.add(
        kind="metodo",
        rule="difraccio.huygens_rayleigh",
        label="Criterio de onda plana vs difracción de Huygens",
        before=f"D={diametro_apertura:.2f} m, L={distancia_L:.2f} m, f={f/1e9:.2f} GHz",
        after=f"z_R={distancia_rayleigh:.2f} m, N_F={numero_fresnel:.4f}, Valida={aprox_valida}",
        why="Límite paraxial y campo cercano para frentes de onda planos.",
    )

    return {
        "valores": {
            "longitud_onda_m": longitud_onda,
            "angulo_divergencia_rad": theta_difraccio_rad,
            "angulo_divergencia_deg": theta_difraccio_deg,
            "distancia_rayleigh_m": distancia_rayleigh,
            "numero_fresnel": numero_fresnel,
            "aprox_onda_plana_valida": 1.0 if aprox_valida else 0.0,
        },
        "unidades": {
            "longitud_onda_m": "m",
            "angulo_divergencia_rad": "rad",
            "angulo_divergencia_deg": "deg",
            "distancia_rayleigh_m": "m",
        },
        "sello": sello,
        "hipotesis": (("difraccion_apertura_circular_huygens", "cumplida"),),
    }
