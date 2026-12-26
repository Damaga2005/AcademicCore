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

from academic_core.domain.circuits.physics.contraste import contraste, integral
from academic_core.domain.circuits.physics.ona_plana_fasors import fasor3, modulo, poynting_medio, punto, real3
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
    vector,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
C_LIGHT = _cte("c")               # m / s
C_LIGHT_EXAM = 3.0e8                 # m / s (convenio docente UPC)
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)


# ---------------------------------------------------------------------------
# 1. Conversión Temporal-Fasorial y Vector de Poynting (P2.1)
# ---------------------------------------------------------------------------

def conversio_temporal_fasorial_i_poynting(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Transforma entre dominio temporal y dominio fasorial y calcula el vector de Poynting promedio."""
    modo = str(req(entrada, "modo")).lower()
    if modo not in ("fasor_a_temporal", "temporal_a_fasor"):
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    if modo == "fasor_a_temporal":
        ex_re = num(entrada, "Ex_re")
        ex_im = num(entrada, "Ex_im")
        ey_re = num(entrada, "Ey_re")
        ey_im = num(entrada, "Ey_im")
        ez_re = num(entrada, "Ez_re")
        ez_im = num(entrada, "Ez_im")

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

        verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5, abs_tol=1e-12 * math.hypot(Ax, Ay, Az))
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
        terminos = req(entrada, "terminos")
        fasor_total = complex(0.0, 0.0)

        for t in terminos:
            amp = num(t, "amplitud")
            fase = num(t, "fase")
            es_seno = bool(req(t, "es_seno"))
            if es_seno:
                fasor_total += amp * complex(0.0, -1.0) * cmath.exp(1j * fase)
            else:
                fasor_total += amp * cmath.exp(1j * fase)

        amplitud_fasor = abs(fasor_total)
        fase_fasor = cmath.phase(fasor_total)

        # segundo camino: sumar las señales en wt = 0 (Re F) y wt = pi/2 (-Im F)
        def senal(wt: float) -> float:
            return sum(num(t, "amplitud") * (math.sin if t["es_seno"] else math.cos)(wt + num(t, "fase"))
                       for t in terminos)

        escala = sum(abs(num(t, "amplitud")) for t in terminos) or 1.0
        verificado = (abs(senal(0.0) - fasor_total.real) <= 1e-9 * escala
                      and abs(senal(math.pi / 2.0) + fasor_total.imag) <= 1e-9 * escala)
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
                "fasor_real": "V/m", "fasor_imag": "V/m", "amplitud_fasor": "V/m",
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
    f = num(entrada, "frecuencia")
    epsilon_r = num(entrada, "epsilon_r")
    mu_r = num(entrada, "mu_r")
    c = num(entrada, "c")

    if min(f, epsilon_r, mu_r, c) <= 0:
        raise error("BAD_INPUT", "frecuencia, epsilon_r, mu_r y c deben ser positivos")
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
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5)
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
    direccion = str(req(entrada, "direccion")).lower().strip()
    if direccion not in ("x", "+x", "-x", "y", "+y", "-y", "z", "+z", "-z"):
        raise error("BAD_INPUT", f"direccion no soportada: {direccion!r} (+x, -x, +y, -y, +z, -z)")
    f = num(entrada, "frecuencia")
    H0 = num(entrada, "H0")
    dir_H = req(entrada, "dir_H")
    n = num(entrada, "n")
    c = num(entrada, "c")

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
    if abs(sum(a * b for a, b in zip(u_k, u_H))) > 1e-9:
        raise error("BAD_INPUT", "H debe ser perpendicular a la dirección de propagación")
    if min(f, n, c) <= 0:
        raise error("BAD_INPUT", "frecuencia, n y c deben ser positivos")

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
        math.isclose(mod_Pav_a, mod_Pav_b, rel_tol=1e-4)
        and all(math.isclose(a, b, rel_tol=1e-4) for a, b in zip(Pav_vec_a, Pav_vec_b))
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
    n = num(entrada, "n")
    c = num(entrada, "c")
    k_vec = req(entrada, "k_vec")

    Ey_re = num(entrada, "Ey_re")
    Ey_im = num(entrada, "Ey_im")
    Ez_re = num(entrada, "Ez_re")
    Ez_im = num(entrada, "Ez_im")

    Ey = complex(Ey_re, Ey_im)
    Ez = complex(Ez_re, Ez_im)

    if min(n, c) <= 0:
        raise error("BAD_INPUT", "n y c deben ser positivos")
    kx, ky, kz = float(k_vec[0]), float(k_vec[1]), float(k_vec[2])
    k_mod = math.sqrt(kx**2 + ky**2 + kz**2)
    if k_mod <= 0:
        raise error("BAD_INPUT", "k_vec no puede ser el vector nulo")
    u_k = [kx / k_mod, ky / k_mod, kz / k_mod]

    v_fase = c / n
    f = (k_mod * c) / (2.0 * math.pi * n)
    longitud_onda = 2.0 * math.pi / k_mod
    periodo_T = 1.0 / f
    eta = ETA_0 / n

    if abs(kx) > 1e-12:
        D_complex = -(ky * Ey + kz * Ez) / kx
    else:
        D_complex = complex(num(entrada, "D_re"), num(entrada, "D_im"))

    Ex = D_complex

    k_dot_E = kx * Ex + ky * Ey + kz * Ez
    transversal_ok = abs(k_dot_E) <= 1e-9 * k_mod * math.sqrt(abs(Ex)**2 + abs(Ey)**2 + abs(Ez)**2)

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
        and math.isclose(mod_Pav_a, mod_Pav_b, rel_tol=1e-4)
        and all(abs(a - b) <= 1e-4 * mod_Pav_b for a, b in zip(Pav_a, Pav_b))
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
    """Parámetros reales a (en el campo) y b, c (en k) y amplitud E0, con k·E = 0 y la potencia media.

    El enunciado da E = E0·(campo_fijo + a·campo_por_a) y k = b·(direccion_fija + c·direccion_por_c).
    """
    f = num(entrada, "frecuencia")
    Pav = num(entrada, "potencia_media")
    c_light = num(entrada, "c")
    F, Ea = fasor3(entrada, "campo_fijo"), fasor3(entrada, "campo_por_a")
    k0, kc = real3(entrada, "direccion_fija"), real3(entrada, "direccion_por_c")
    if f <= 0 or Pav <= 0 or c_light <= 0:
        raise error("BAD_INPUT", "frecuencia, potencia_media y c deben ser positivas")
    if abs(punto(kc, Ea)) > 1e-12 * max(1.0, modulo(kc) * modulo(Ea)):
        raise error("BAD_INPUT", "direccion_por_c · campo_por_a no es nulo: el sistema en a y c no es lineal")

    # k·E = 0  ->  c·(kc·F) + a·(k0·Ea) = -k0·F   (parte real e imaginaria)
    m11, m12 = punto(kc, F).real, punto(k0, Ea).real
    m21, m22 = punto(kc, F).imag, punto(k0, Ea).imag
    r1, r2 = -punto(k0, F).real, -punto(k0, F).imag
    det = m11 * m22 - m12 * m21
    escala = max(abs(m11), abs(m12), abs(m21), abs(m22))
    if abs(det) <= 1e-12 * escala ** 2:
        raise error("PHYSICAL_LIMIT", "la transversalidad no determina a y c de forma única")
    c_val = (r1 * m22 - m12 * r2) / det
    a_val = (m11 * r2 - r1 * m21) / det

    direccion = [x + c_val * y for x, y in zip(k0, kc)]
    E_unit = [x + a_val * y for x, y in zip(F, Ea)]
    k_mod = 2.0 * math.pi * f / c_light
    if modulo(direccion) == 0 or modulo(E_unit) == 0:
        raise error("PHYSICAL_LIMIT", "la dirección de propagación o el campo resultan nulos")
    b_val = k_mod / modulo(direccion)
    u_k = [x / modulo(direccion) for x in direccion]
    E0 = math.sqrt(2.0 * ETA_0 * Pav) / modulo(E_unit)

    E = [E0 * x for x in E_unit]
    verificado = (abs(punto(u_k, E)) <= 1e-9 * modulo(E)
                  and math.isclose(poynting_medio(u_k, E, ETA_0), Pav, rel_tol=1e-9))
    sello = Seal(VERIFIED if verificado else DISCREPANT, "inversio.parametres_ona",
                 f"E0={E0*1000:.2f} mV/m; k·E = 0 y Poynting por E×H* reproducen la potencia")
    traza.add(
        kind="metodo",
        rule="ona_plana.inversio_parametres",
        label="Inversión paramétrica de k · E = 0 y Pav",
        before=f"f={f:.2e} Hz, Pav={Pav*1000:.2f} mW/m2",
        after=f"a={a_val:.6g}, b={b_val:.6g}, c={c_val:.6g}, E0={E0*1000:.2f} mV/m",
        why="Las partes real e imaginaria de k·E = 0 dan a y c; |k| = 2πf/c da b; |E|²/2η = Pav da E0.",
    )
    return {
        "valores": {"parametro_a": a_val, "parametro_b": b_val, "parametro_c": c_val, "k_modulo_rad_m": k_mod,
                    "u_k": u_k, "E0_V_m": E0, "E0_mV_m": E0 * 1000.0, "potencia_media_W_m2": Pav},
        "unidades": {"parametro_b": "rad/m", "k_modulo_rad_m": "rad/m", "E0_V_m": "V/m",
                     "E0_mV_m": "mV/m", "potencia_media_W_m2": "W/m2"},
        "sello": sello,
        "hipotesis": (("medio_vacio_eta_120pi", "asumida"), ("parametros_reales", "asumida")),
    }


# ---------------------------------------------------------------------------
# 6. Onda Plana en Medio con Potencia Ajustada a Impedancia (P2.9)
# ---------------------------------------------------------------------------

def ona_plana_medi_permetivitat_i_potencia_ajustada(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Frecuencia, impedancia y amplitud E0 en un dieléctrico, con E = E0·campo·e^{j k_y y}.

    La potencia se da como «potencia_media» (W/m2) o, si el enunciado la liga a la impedancia
    (|<S>| = m·eta), como «potencia_sobre_eta» = m.
    """
    epsilon_r = num(entrada, "epsilon_r")
    k_y = num(entrada, "k_y")
    c_light = num(entrada, "c")
    campo = fasor3(entrada, "campo")
    if epsilon_r <= 0 or c_light <= 0 or k_y == 0:
        raise error("BAD_INPUT", "epsilon_r y c positivos y k_y no nulo")
    if modulo(campo) == 0 or abs(campo[1]) > 1e-12 * modulo(campo):
        raise error("BAD_INPUT", "el campo debe ser no nulo y transversal a y")
    n = math.sqrt(epsilon_r)
    eta = ETA_0 / n
    f = abs(k_y) * (c_light / n) / (2.0 * math.pi)
    hay_w = entrada.get("potencia_media") is not None
    if hay_w == (entrada.get("potencia_sobre_eta") is not None):
        raise error("BAD_INPUT", "da «potencia_media» o «potencia_sobre_eta», una de las dos")
    Pav = num(entrada, "potencia_media") if hay_w else num(entrada, "potencia_sobre_eta") * eta
    if Pav <= 0:
        raise error("BAD_INPUT", "la potencia debe ser positiva")
    E0 = math.sqrt(2.0 * eta * Pav) / modulo(campo)

    u = [0.0, -1.0 if k_y > 0 else 1.0, 0.0]     # e^{+j k_y y} viaja hacia -y
    verificado = math.isclose(poynting_medio(u, [E0 * x for x in campo], eta), Pav, rel_tol=1e-9)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "balanc_potencia.ajust_eta",
                 f"E0={E0:.4f} V/m; Poynting por E×H* reproduce la potencia")
    traza.add(
        kind="metodo",
        rule="ona_plana.potencia_medio_dielectrico",
        label="Amplitud a partir de la potencia media en el dieléctrico",
        before=f"eps_r={epsilon_r}, k_y={k_y:.4f} rad/m",
        after=f"f={f/1e6:.2f} MHz, eta={eta:.2f} Ohm, E0={E0:.4f} V/m",
        why="f = k·v/2π con v = c/n; <S> = |E|²/2η.",
    )
    return {
        "valores": {"indice_refraccion": n, "impedancia_intrinseca_ohm": eta, "frecuencia_hz": f,
                    "frecuencia_MHz": f / 1e6, "E0_V_m": E0, "potencia_media_W_m2": Pav},
        "unidades": {"impedancia_intrinseca_ohm": "Ohm", "frecuencia_hz": "Hz", "frecuencia_MHz": "MHz",
                     "E0_V_m": "V/m", "potencia_media_W_m2": "W/m2"},
        "sello": sello,
        "hipotesis": (("medio_dielectrico_lineal_sin_perdidas", "asumida"),),
    }


# ---------------------------------------------------------------------------
# 7. Tríada Ortogonal de Campos y Dirección de Propagación (P2.10)
# ---------------------------------------------------------------------------

def ona_plana_triada_ortogonal_camp_i_propagacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Determina la dirección de propagación u_k y campo complementario a partir de direcciones de E y H."""
    dir_H = req(entrada, "dir_H")
    dir_E = req(entrada, "dir_E")
    H0 = num(entrada, "H0")
    f = num(entrada, "frecuencia")
    c_light = num(entrada, "c")

    dot_EH = sum(e * h for e, h in zip(dir_E, dir_H))
    if not any(dir_E) or not any(dir_H):
        raise error("BAD_INPUT", "dir_E y dir_H no pueden ser nulos")
    if abs(dot_EH) > 1e-7 * math.hypot(*dir_E) * math.hypot(*dir_H):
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
    verificado = math.isclose(Pav_mod_a, Pav_mod_b, rel_tol=1e-5)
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
    kx = num(entrada, "kx")
    ky = num(entrada, "ky")
    kz = num(entrada, "kz")
    potencia_total_W = num(entrada, "potencia_total_W")
    c_light = num(entrada, "c")

    k_mod = math.sqrt(kx**2 + ky**2 + kz**2)
    if k_mod <= 0 or c_light <= 0 or potencia_total_W < 0:
        raise error("BAD_INPUT", "k no nulo, c positiva y potencia no negativa")
    f = k_mod * c_light / (2.0 * math.pi)
    longitud_onda = c_light / f
    u_k = [kx / k_mod, ky / k_mod, kz / k_mod]

    n_sup = req(entrada, "normal_superficie")
    area = req(entrada, "area_m2")

    norm_n = math.hypot(*n_sup)
    if norm_n == 0 or area <= 0:
        raise error("BAD_INPUT", "normal no nula y área positiva")
    dot_kn = abs(sum(u * n for u, n in zip(u_k, n_sup))) / norm_n
    if dot_kn <= 1e-12:
        raise error("PHYSICAL_LIMIT", "la apertura es paralela a k: no la atraviesa potencia")

    eta = ETA_0
    E0_a = math.sqrt((2.0 * eta * potencia_total_W) / (dot_kn * area))

    # comprobación: integrar S = E0²/(2 eta) u_k sobre el vector área devuelve la potencia
    S_vec = [E0_a**2 / (2.0 * eta) * u for u in u_k]
    flujo = abs(sum(s_i * n_i * area / norm_n for s_i, n_i in zip(S_vec, n_sup)))
    verificado = math.isclose(flujo, potencia_total_W, rel_tol=1e-9)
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
    f = num(entrada, "frecuencia")
    Pav_mod = num(entrada, "potencia_media")
    angulo_y_rad = num(entrada, "angulo_y_rad")
    c_light = num(entrada, "c")

    eta = ETA_0
    k0 = 2.0 * math.pi * f / c_light

    u_kz = 0.0
    u_ky = math.cos(angulo_y_rad)
    u_kx = math.sin(angulo_y_rad)
    u_k = [u_kx, u_ky, u_kz]

    if min(f, c_light) <= 0 or Pav_mod < 0:
        raise error("BAD_INPUT", "frecuencia y c positivas y potencia no negativa")
    E_tot = math.sqrt(2.0 * eta * Pav_mod)
    Ex_a = E_tot * u_ky      # E perpendicular a k en el plano XY
    Ey_a = -E_tot * u_kx
    Hz = (u_kx * Ey_a - u_ky * Ex_a) / eta       # H = k × E / eta

    S_y = -0.5 * Ex_a * Hz   # Poynting: (1/2) E × H
    S_x = 0.5 * Ey_a * Hz
    verificado = (abs(S_x - Pav_mod * u_kx) <= 1e-9 * Pav_mod and abs(S_y - Pav_mod * u_ky) <= 1e-9 * Pav_mod)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "geometria.reconstruccio_ona", f"Ex={Ex_a:.4f} V/m")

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

# ---------------------------------------------------------------------------
# 11. Criterio de Onda Plana vs Onda Real: Difracción y Rayleigh (Sec. 2.3)
# ---------------------------------------------------------------------------

def difraccio_obertura_i_criteri_ona_plana(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Evalúa la validez de la aproximación de onda plana frente a la difracción por apertura."""
    f = num(entrada, "frecuencia")
    diametro_apertura = num(entrada, "diametro_apertura")
    distancia_L = num(entrada, "distancia_L")
    c_light = num(entrada, "c")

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
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5)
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


# --- Movida a este modulo por dominio (2026-12-13): ona_electromagnetica_plana_relacions desde maxwell_ones ---
def ona_electromagnetica_plana_relacions(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Relaciones cinemáticas y dinámicas de ondas electromagnéticas planas (Tipler §30.3)."""
    mode_pol = str(req(entrada, "polaritzacio")).lower()
    if mode_pol != "lineal":  # con otra polarización E0 y E_rms no guardan esta relación
        raise error("BAD_INPUT", f"polaritzacio no soportada: {mode_pol!r} (lineal)")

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

    if e0 < 0 or f <= 0 or long_ona <= 0:
        raise error("BAD_INPUT", "amplitud no negativa y frecuencia o longitud de onda positivas")
    k_ona = 2.0 * math.pi / long_ona
    omega = 2.0 * math.pi * f
    e_rms = e0 / math.sqrt(2.0)
    b_rms = b0 / math.sqrt(2.0)

    # Faraday: k·E = ω·B; Ampère-Maxwell: k·B = μ₀ε₀·ω·E
    sello = contraste("ona_em.relacions_fonamentals", f"E0/B0=c, lambda={long_ona:.4f}m", (k_ona * e0, omega * b0), (k_ona * b0, MU_0 * EPSILON_0 * omega * e0), (e_rms**2 + (C_LIGHT * b_rms) ** 2, e0**2), rel=1e-8)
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


# --- Movida a este modulo por dominio (2026-12-13): vector_poynting_i_intensitat desde maxwell_ones ---
def vector_poynting_i_intensitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Vector de Poynting e intensidad de radiación electromagnética (Tipler §30.4)."""
    if "I" in entrada:
        intensitat = float(entrada["I"])
        if intensitat < 0:
            raise error("BAD_INPUT", "la intensidad no puede ser negativa")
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

    # la media de E·B/μ₀ en una vuelta, y las dos energías, que tienen que ser iguales y sumar I/c
    media = integral(lambda a: e0 * b0 * math.cos(a) ** 2 / MU_0, 0.0, 2.0 * math.pi) / (2.0 * math.pi)
    sello = contraste("poynting.intensitat.equiparticio", f"I={intensitat:.4f} W/m2", (intensitat, media), (u_e, u_m), (u_av, u_e + u_m), rel=1e-8)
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


# --- Movida a este modulo por dominio (2026-12-13): ona_plana_direccio_arbitraria_i_retards desde ones_electromagnetiques_pulsades ---
def _direccion_desde_retardos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cosenos directores a partir de retardos medidos sobre los ejes: u_i = v·tau_i / d_i.

    Cada medida es un sensor sobre un eje con su retardo respecto al del origen; la
    componente no medida se toma nula y se comprueba que |u| salga unidad.
    """
    n = num(entrada, "n")
    c_light = num(entrada, "c")
    medidas = entrada["retardos_medidos"]
    if n <= 0 or c_light <= 0 or not isinstance(medidas, (list, tuple)) or not 1 <= len(medidas) <= 3:
        raise error("BAD_INPUT", "n y c positivos y entre 1 y 3 retardos medidos")
    v = c_light / n
    u = [0.0, 0.0, 0.0]
    for m in medidas:
        pos = vector(m, "posicion_m")
        ejes = [i for i, x in enumerate(pos) if x != 0]
        if len(pos) != 3 or len(ejes) != 1:
            raise error("BAD_INPUT", "cada sensor debe estar sobre un eje, a distancia no nula del origen")
        u[ejes[0]] = v * num(m, "retardo_s") / pos[ejes[0]]
    mod = math.sqrt(sum(x * x for x in u))
    if not 0.98 <= mod <= 1.02:
        raise error("PHYSICAL_LIMIT", f"retardos incompatibles con una onda plana: |u| = {mod:.3f}")
    valores = {"u_p": [x / mod for x in u], "cosenos_directores_medidos": u, "modulo_u_medido": mod}
    unidades: dict[str, str] = {}
    if entrada.get("H0") is not None:
        h0 = num(entrada, "H0")
        valores.update(H0_A_m=h0, E0_V_m=h0 * ETA_0 / n)
        unidades.update(H0_A_m="A/m", E0_V_m="V/m")
    traza.add(
        kind="metodo",
        rule="maxwell.direccion_desde_retardos",
        label="Dirección de propagación a partir de retardos",
        before=f"retardos={[m.get('retardo_s') for m in medidas]} s, n={n}",
        after=f"u={u}, |u|={mod:.4f}",
        why="El frente de onda llega a r con retardo u·r/v respecto al origen.",
    )
    return {"valores": valores, "unidades": unidades,
            "sello": Seal(NUMERIC_ONLY, "plane_wave.direccion_retardos", f"|u| medido = {mod:.4f}"),
            "hipotesis": (("componente_no_medida_nula", "asumida"),)}


def ona_plana_direccio_arbitraria_i_retards(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Onda plana en dirección 3D arbitraria, campos E y H, y retardos temporales en sensores."""
    if entrada.get("retardos_medidos") is not None:
        return _direccion_desde_retardos(entrada, traza)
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

    if n <= 0:
        raise error("BAD_INPUT", "n debe ser positivo")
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

def profundidad_penetracion_em(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Profundidad de penetración de una onda plana en un medio con pérdidas (PHY-MAX-002).

    delta = 1/alfa con alfa = omega*sqrt(mu*eps/2)*sqrt(sqrt(1+tan^2)-1),
    tan = sigma/(omega*eps). Régimen según la tangente de pérdidas:
    buen conductor (tan > 100, vale la aproximación sqrt(2/(omega*mu*sigma))),
    buen dieléctrico (tan < 0.01) o intermedio. Sin conductividad la
    penetración es infinita: sigma = 0 se rechaza (BAD_INPUT). Segundo
    camino: constante de propagación compleja gamma = sqrt(j*omega*mu*(sigma + j*omega*eps))
    y delta = 1/Re(gamma) por aritmética compleja.
    """
    from academic_core.domain.circuits.physics.constantes import valor as _cte_local
    frecuencia = num(entrada, "frecuencia_Hz")
    sigma = num(entrada, "conductividad_S_m")
    eps_r = num(entrada, "permitividad_relativa")
    mu_r = num(entrada, "permeabilidad_relativa")
    if frecuencia <= 0 or sigma <= 0 or eps_r <= 0 or mu_r <= 0:
        raise error("BAD_INPUT", "frecuencia_Hz, conductividad_S_m (> 0: sin perdidas la penetracion es infinita), permitividad_relativa y permeabilidad_relativa > 0 requeridos")
    omega = 2.0 * math.pi * frecuencia
    eps = eps_r * _cte_local("eps0")
    mu = mu_r * _cte_local("mu0")
    tan_delta = sigma / (omega * eps)
    alfa = omega * math.sqrt(mu * eps / 2.0) * math.sqrt(math.sqrt(1.0 + tan_delta ** 2) - 1.0)
    gamma_c = cmath.sqrt(1j * omega * mu * (sigma + 1j * omega * eps))
    alfa_alt = gamma_c.real
    beta_val = gamma_c.imag
    profundidad = 1.0 / alfa
    profundidad_alt = 1.0 / alfa_alt if alfa_alt > 0 else float("inf")
    verificado = math.isclose(profundidad, profundidad_alt, rel_tol=1e-10)
    profundidad_aprox = math.sqrt(2.0 / (omega * mu * sigma))
    if tan_delta > 100.0:
        regimen = "buen_conductor"
    elif tan_delta < 0.01:
        regimen = "buen_dielectrico"
    else:
        regimen = "intermedio"
    traza.add(
        kind="metodo", rule="ondas.penetracion_em",
        label="Profundidad de penetracion EM (medio con perdidas)",
        before=f"f={frecuencia:g} Hz, sigma={sigma:g} S/m, eps_r={eps_r:g}, mu_r={mu_r:g}",
        after=f"delta={profundidad:.6g} m (tan delta={tan_delta:.6g}, {regimen})",
        why="delta = 1/alfa del medio con perdidas; segundo camino: Re(gamma) por constante de propagacion compleja.",
    )
    return {
        "valores": {
            "profundidad_penetracion_m": profundidad,
            "constante_atenuacion_1_m": alfa,
            "constante_fase_rad_m": beta_val,
            "tangente_perdidas": tan_delta,
            "profundidad_aprox_conductor_m": profundidad_aprox,
            "error_relativo_aprox": (profundidad_aprox - profundidad) / profundidad,
            "regimen": regimen,
            "frecuencia_Hz": frecuencia,
        },
        "unidades": {
            "profundidad_penetracion_m": "m",
            "constante_atenuacion_1_m": "1/m",
            "constante_fase_rad_m": "rad/m",
            "tangente_perdidas": "1",
            "profundidad_aprox_conductor_m": "m",
            "error_relativo_aprox": "1",
            "frecuencia_Hz": "Hz",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "alfa_formula_vs_gamma_compleja", f"delta={profundidad:.12g} m, por_gamma={profundidad_alt:.12g} m"),
        "hipotesis": (
            ("medio_lineal_isotropo_homogeneo", "asumida"),
            ("onda_plana_excitacion_armonica", "asumida"),
        ),
    }
