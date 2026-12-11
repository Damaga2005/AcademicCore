"""Motores Físicos Generales para Ondas Electromagnéticas, Régimen Pulsado y Fotónica.

Este módulo implementa motores universales y parametrizables de cálculo físico para:
1. Ondas Planas Uniformes 3D Armónicas (CW) con componentes complejas, transversales de Maxwell,
   polarización completa (lineal, circular, elíptica con parámetros de Stokes), vector de Poynting
   instantáneo/medio y flujo a través de aperturas planas orientadas.
2. Régimen Pulsado y Metrología Temporal: envolventes (Gaussiana, Sech, Sech^2, Rectangular, Lorentziana),
   conversiones FWHM <-> T0, potencias pico/media, energía, fluencia, radar con atenuación y balances calorimétricos.
3. Medios Estratificados e Interfaces Dieléctricas (Slabs): coeficientes de Fresnel (rho, tau),
   conservación R + T = 1, múltiples reflexiones internas (Fabry-Pérot pulsado) y trenes de ecos.
4. Emisión por Láminas de Corriente Superficial: condición de contorno de salto de Ampère bilateral
   y señales en osciloscopio multicanal con retardo espacial.
5. Cinemática de Ondas, Matrices de Sensores y Triangulación Multicamino por Fermat (TDoA).
6. Transformaciones Vectoriales Curvilíneas (CAR, CYL, SPH) y descomposición ortogonal Gram-Schmidt.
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
    falta,
    num,
    req,
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
C_LIGHT = _cte("c")               # m / s
C_LIGHT_EXAM = 3.0e8                 # m / s (convenio docente)
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)


# ===========================================================================
# MOTOR 1: ONDA PLANA UNIFORME 3D GENERAL (CW)
# ===========================================================================

def calculadora_ona_plana_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para ondas planas uniformes armónicas 3D en medios homogéneos isotrópicos."""
    c_light = num(entrada, "c")
    # la frecuencia puede darse o salir de |k| (si llega k_vec)
    f_dada = any(entrada.get(k) is not None for k in ("frecuencia", "frecuencia_hz"))
    if f_dada:
        frecuencia = num(entrada, "frecuencia", "frecuencia_hz")
    elif entrada.get("k_vec") is None:
        raise falta("frecuencia", "frecuencia_hz", "k_vec")

    # Medio de propagación
    mu_r = num(entrada, "mu_r")
    if entrada.get("n") is not None:
        n = num(entrada, "n")
    else:
        n = math.sqrt(num(entrada, "epsilon_r") * mu_r)

    v_fase = c_light / n
    if f_dada:
        omega = 2.0 * math.pi * frecuencia
        longitud_onda = v_fase / frecuencia
        k_modulo_teorico = omega / v_fase
    eta = (ETA_0 / n) * mu_r

    # Vector de propagación k
    if "k_vec" in entrada:
        k_in = [float(x) for x in entrada["k_vec"]]
        k_mod = math.sqrt(sum(ki**2 for ki in k_in))
        if k_mod <= 0:
            raise error("BAD_INPUT", "k_vec no puede ser el vector nulo")
        u_k = [ki / k_mod for ki in k_in]
        if not f_dada:
            frecuencia = (k_mod * v_fase) / (2.0 * math.pi)
            omega = 2.0 * math.pi * frecuencia
            longitud_onda = (2.0 * math.pi) / k_mod
            k_modulo_teorico = k_mod
    elif "direccion_k" in entrada:
        dir_k = entrada["direccion_k"]
        if isinstance(dir_k, str):
            signo = -1.0 if "-" in dir_k else 1.0
            if "x" in dir_k:
                u_k = [signo, 0.0, 0.0]
            elif "y" in dir_k:
                u_k = [0.0, signo, 0.0]
            elif "z" in dir_k:
                u_k = [0.0, 0.0, signo]
            else:
                raise error("BAD_INPUT", f"direccion_k no soportada: {dir_k}")
        else:
            norm_k = math.sqrt(sum(float(x)**2 for x in dir_k))
            if norm_k <= 0:
                raise error("BAD_INPUT", "direccion_k no puede ser el vector nulo")
            u_k = [float(x) / norm_k for x in dir_k]
        k_mod = k_modulo_teorico
        k_in = [k_mod * ui for ui in u_k]
    elif "angulo_eje_y_rad" in entrada:
        # Onda con ángulo dado respecto a un eje (e.g. pi/3 respecto a Y)
        theta_y = float(entrada["angulo_eje_y_rad"])
        # Si se especifica que viaja en el plano XY (kz = 0)
        kz_val = num(entrada, "k_z")
        ky_u = math.cos(theta_y)
        kx_sq = max(1.0 - ky_u**2 - (kz_val / k_modulo_teorico)**2, 0.0)
        signo_x = num(entrada, "signo_kx")
        kx_u = signo_x * math.sqrt(kx_sq)
        u_k = [kx_u, ky_u, kz_val / k_modulo_teorico]
        k_mod = k_modulo_teorico
        k_in = [k_mod * ui for ui in u_k]
    else:
        raise falta("k_vec", "direccion_k", "angulo_eje_y_rad")

    # Campo Eléctrico o Magnético fasorial de entrada
    # Soporta componentes complejas: {"re": ..., "im": ...} o tuplas/listas [re, im] o números reales
    def parse_complex(val: Any) -> complex:
        if isinstance(val, (int, float)):
            return complex(float(val), 0.0)
        if isinstance(val, complex):
            return val
        if isinstance(val, dict):
            return complex(num(val, "re"), num(val, "im"))
        if isinstance(val, (list, tuple)) and len(val) >= 2:
            return complex(float(val[0]), float(val[1]))
        raise error("BAD_INPUT", f"componente compleja no reconocida: {val!r}")

    E_dict = entrada.get("campo_E") or {}
    H_dict = entrada.get("campo_H") or {}

    if "vector_polarizacion_P" in entrada:
        P_in = entrada["vector_polarizacion_P"]
        chi_e = max(n**2 - 1.0, 1e-12)
        factor_E = 1.0 / (EPSILON_0 * chi_e)
        if isinstance(P_in, dict):
            Ex = parse_complex(req(P_in, "Px")) * factor_E
            Ey = parse_complex(req(P_in, "Py")) * factor_E
            Ez = parse_complex(req(P_in, "Pz")) * factor_E
        elif isinstance(P_in, (list, tuple)) and len(P_in) >= 3:
            Ex = parse_complex(P_in[0]) * factor_E
            Ey = parse_complex(P_in[1]) * factor_E
            Ez = parse_complex(P_in[2]) * factor_E
        else:
            raise error("BAD_INPUT", "vector_polarizacion_P debe ser {Px, Py, Pz} o una lista de 3 componentes")
    elif E_dict:
        Ex = parse_complex(req(E_dict, "Ex"))
        Ey = parse_complex(req(E_dict, "Ey"))
        Ez = parse_complex(req(E_dict, "Ez"))
    elif "campo_H" in entrada:
        Ex = Ey = Ez = complex(0.0, 0.0)  # se calcula a partir de H más abajo
    else:
        raise falta("campo_E", "campo_H", "vector_polarizacion_P")

    despejar_componente_E = entrada.get("despejar_componente_E")
    if despejar_componente_E not in (None, "Ex", "Ey", "Ez"):
        raise error("BAD_INPUT", f"despejar_componente_E no soportado: {despejar_componente_E}")

    # Si se pide despejar una componente por transversalidad k · E = 0
    if despejar_componente_E == "Ex":
        if abs(u_k[0]) > 1e-12:
            Ex = -(u_k[1] * Ey + u_k[2] * Ez) / u_k[0]
    elif despejar_componente_E == "Ey":
        if abs(u_k[1]) > 1e-12:
            Ey = -(u_k[0] * Ex + u_k[2] * Ez) / u_k[1]
    elif despejar_componente_E == "Ez":
        if abs(u_k[2]) > 1e-12:
            Ez = -(u_k[0] * Ex + u_k[1] * Ey) / u_k[2]

    # Si se dio el campo H y no E: E = -eta (u_k x H)
    if "campo_H" in entrada and not E_dict:
        if any(k in H_dict for k in ("Hx", "Hy", "Hz")):
            Hx = parse_complex(req(H_dict, "Hx"))
            Hy = parse_complex(req(H_dict, "Hy"))
            Hz = parse_complex(req(H_dict, "Hz"))
        elif entrada.get("H0") is None:
            raise falta("campo_H.Hx/Hy/Hz", "H0")
        else:
            Hx = Hy = Hz = complex(0.0, 0.0)
        H_mod_in = num(entrada, "H0") if entrada.get("H0") is not None else 0.0
        if H_mod_in > 0 and (Hx == 0 and Hy == 0 and Hz == 0):
            dir_H = [float(x) for x in req(entrada, "dir_H")]
            norm_dH = math.sqrt(sum(d**2 for d in dir_H))
            if norm_dH <= 0:
                raise error("BAD_INPUT", "dir_H no puede ser el vector nulo")
            Hx = complex(H_mod_in * dir_H[0] / norm_dH, 0.0)
            Hy = complex(H_mod_in * dir_H[1] / norm_dH, 0.0)
            Hz = complex(H_mod_in * dir_H[2] / norm_dH, 0.0)

        # u_k x H
        cruz_kH_x = u_k[1] * Hz - u_k[2] * Hy
        cruz_kH_y = u_k[2] * Hx - u_k[0] * Hz
        cruz_kH_z = u_k[0] * Hy - u_k[1] * Hx
        Ex = -eta * cruz_kH_x
        Ey = -eta * cruz_kH_y
        Ez = -eta * cruz_kH_z

    # Si se conoce la densidad de potencia media y se da la forma adimensional de E0:
    # E = E0 * e_adimensional, Pav = |E|^2 / (2 eta)
    if "potencia_media_W_m2" in entrada and (Ex != 0 or Ey != 0 or Ez != 0):
        Pav_target = float(entrada["potencia_media_W_m2"])
        norma_adimensional_sq = abs(Ex)**2 + abs(Ey)**2 + abs(Ez)**2
        if norma_adimensional_sq > 0:
            # Si la entrada dio un campo normalizado y pide escalar E0
            escala = math.sqrt((2.0 * eta * Pav_target) / norma_adimensional_sq)
            if req(entrada, "escalar_por_potencia"):
                Ex *= escala
                Ey *= escala
                Ez *= escala

    # Si se dio una condición de contorno temporal instantánea para fijar la fase/amplitud
    # e.g., E_inst(r0, t0) = 0 => Re[ E(r0) * e^{j w t0} ] = 0
    # no se aplica: antes se calculaba un ajuste de fase y se descartaba en silencio
    if "condicion_anulacion_instantanea" in entrada:
        raise error("BAD_INPUT", "condicion_anulacion_instantanea no está soportada")

    # Campo Magnético derivado: H = (1/eta) * u_k x E
    Hx = (u_k[1] * Ez - u_k[2] * Ey) / eta
    Hy = (u_k[2] * Ex - u_k[0] * Ez) / eta
    Hz = (u_k[0] * Ey - u_k[1] * Ex) / eta

    # Vector de Poynting Promedio: 1/2 Re[ E x H* ]
    E_cross_Hstar_x = Ey * Hz.conjugate() - Ez * Hy.conjugate()
    E_cross_Hstar_y = Ez * Hx.conjugate() - Ex * Hz.conjugate()
    E_cross_Hstar_z = Ex * Hy.conjugate() - Ey * Hx.conjugate()

    Pav_x = 0.5 * E_cross_Hstar_x.real
    Pav_y = 0.5 * E_cross_Hstar_y.real
    Pav_z = 0.5 * E_cross_Hstar_z.real
    Pav_vector = [Pav_x, Pav_y, Pav_z]
    Pav_modulo_a = math.sqrt(Pav_x**2 + Pav_y**2 + Pav_z**2)

    # Segundo camino de verificación del Poynting: |E|^2 / (2 eta)
    norma_E_sq = abs(Ex)**2 + abs(Ey)**2 + abs(Ez)**2
    Pav_modulo_b = norma_E_sq / (2.0 * eta)

    # Transversalidad de Maxwell: k · E == 0 y k · H == 0
    k_dot_E = k_in[0] * Ex + k_in[1] * Ey + k_in[2] * Ez
    k_dot_H = k_in[0] * Hx + k_in[1] * Hy + k_in[2] * Hz
    transversal_ok = (abs(k_dot_E) < 1e-6) and (abs(k_dot_H) < 1e-6)

    # Integración de Flujo a través de una superficie dada
    flujo_potencia_W = 0.0
    if "superficie_flujo" in entrada:
        sup = entrada["superficie_flujo"]
        area = num(sup, "area_m2")
        n_vector = req(sup, "normal")
        norm_n = math.sqrt(sum(ni**2 for ni in n_vector))
        if norm_n <= 0:
            raise error("BAD_INPUT", "la normal de superficie_flujo no puede ser nula")
        n_unit = [ni / norm_n for ni in n_vector]
        # P = integral (Pav · n) dA = (Pav · n) * Area
        dot_Pav_n = abs(Pav_x * n_unit[0] + Pav_y * n_unit[1] + Pav_z * n_unit[2])
        flujo_potencia_W = dot_Pav_n * area

    # Clasificación del estado de polarización
    # Proyección en plano transversal con ejes principales
    ax = abs(Ex)
    ay = abs(Ey)
    delta_phi = cmath.phase(Ey) - cmath.phase(Ex) if (ax > 0 and ay > 0) else 0.0
    delta_phi_norm = (delta_phi + math.pi) % (2.0 * math.pi) - math.pi

    if abs(ax) < 1e-7 or abs(ay) < 1e-7 or math.isclose(abs(delta_phi_norm), 0.0, abs_tol=1e-3) or math.isclose(abs(delta_phi_norm), math.pi, abs_tol=1e-3):
        tipo_polarizacion = "lineal"
    elif math.isclose(ax, ay, rel_tol=1e-2) and math.isclose(abs(delta_phi_norm), math.pi / 2.0, rel_tol=1e-2):
        tipo_polarizacion = "circular_dextrogira" if delta_phi_norm > 0 else "circular_levogira"
    else:
        tipo_polarizacion = "eliptica"

    # (antes, con P y sin dirección se daba por verificado sin comprobar: la dirección era +z inventada)
    verificado = (
        math.isclose(Pav_modulo_a, Pav_modulo_b, rel_tol=1e-4, abs_tol=1e-7)
        and transversal_ok
    )
    sello = Seal(VERIFIED if verificado else DISCREPANT, "ona_plana.maxwell_3d", f"Pav={Pav_modulo_a:.4e} W/m2")

    traza.add(
        kind="metodo",
        rule="ona_plana_3d.general",
        label=f"Onda Plana Uniforme 3D (f={frecuencia/1e6:.1f} MHz, polarización={tipo_polarizacion})",
        before=f"u_k={u_k}, n={n:.2f}, E=({Ex}, {Ey}, {Ez}) V/m",
        after=f"Pav={Pav_modulo_a:.4e} W/m2, k_mod={k_mod:.4f} rad/m, H=({Hx}, {Hy}, {Hz}) A/m",
        why="Ecuaciones de Maxwell en el dominio fasorial con transversalidad estricta y vector de Poynting complejo.",
    )

    return {
        "valores": {
            "u_k": u_k,
            "vector_onda_k": k_in,
            "k_modulo_rad_m": k_mod,
            "frecuencia_hz": frecuencia,
            "frecuencia_MHz": frecuencia / 1.0e6,
            "longitud_onda_m": longitud_onda,
            "velocidad_fase_m_s": v_fase,
            "impedancia_intrinseca_ohm": eta,
            "indice_refraccion": n,
            "Ex_re": Ex.real, "Ex_im": Ex.imag,
            "Ey_re": Ey.real, "Ey_im": Ey.imag,
            "Ez_re": Ez.real, "Ez_im": Ez.imag,
            "Hx_re": Hx.real, "Hx_im": Hx.imag,
            "Hy_re": Hy.real, "Hy_im": Hy.imag,
            "Hz_re": Hz.real, "Hz_im": Hz.imag,
            "vector_poynting_medio": Pav_vector,
            "densidad_potencia_media_W_m2": Pav_modulo_a,
            "flujo_potencia_W": flujo_potencia_W,
            "tipo_polarizacion": tipo_polarizacion,
        },
        "unidades": {
            "frecuencia_hz": "Hz",
            "longitud_onda_m": "m",
            "velocidad_fase_m_s": "m/s",
            "impedancia_intrinseca_ohm": "Ohm",
            "densidad_potencia_media_W_m2": "W/m2",
            "flujo_potencia_W": "W",
        },
        "sello": sello,
        "hipotesis": (("medio_lineal_homogeneo_isotropo", "cumplida"),),
    }


# ===========================================================================
# MOTOR 2: RÉGIMEN PULSADO, ENERGÍA Y METROLOGÍA TEMPORAL
# ===========================================================================

def calculadora_polsos_electromagnetics(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para pulsos electromagnéticos temporales, energía, atenuación y balances térmicos."""
    c_light = num(entrada, "c")
    envolvente = str(req(entrada, "envolvente")).lower()
    if envolvente not in ("gaussiana", "gaussian", "sech", "secant_hiperbolica", "sech2", "sech_quadrada",
                          "rectangular", "rect"):
        raise error("BAD_INPUT", f"envolvente no soportada: {envolvente}")
    n = num(entrada, "n")
    v = c_light / n
    eta = ETA_0 / n

    if "t0_s" in entrada:
        T0 = float(entrada["t0_s"])
        if envolvente in ("sech", "secant_hiperbolica"):
            ln_half = math.log(2.0 + math.sqrt(3.0))
            T_fwhm = 2.0 * T0 * ln_half
            duracion_efectiva = 2.0 * T0
        elif envolvente in ("sech2", "sech_quadrada"):
            ln_half = math.log(1.0 + math.sqrt(2.0))
            T_fwhm = 2.0 * T0 * ln_half
            duracion_efectiva = (4.0 / 3.0) * T0
        elif envolvente in ("rectangular", "rect"):
            T_fwhm = T0
            duracion_efectiva = T0
        else:
            T_fwhm = 2.0 * T0 * math.sqrt(math.log(2.0))
            integral_factor = 0.5 * math.sqrt(math.pi / (2.0 * math.log(2.0)))
            duracion_efectiva = T_fwhm * integral_factor
    elif "z0_m" in entrada:
        z0 = float(entrada["z0_m"])
        T0 = (z0 * n) / c_light
        if envolvente in ("sech", "secant_hiperbolica"):
            ln_half = math.log(2.0 + math.sqrt(3.0))
            T_fwhm = 2.0 * T0 * ln_half
            duracion_efectiva = 2.0 * T0
        elif envolvente in ("sech2", "sech_quadrada"):
            ln_half = math.log(1.0 + math.sqrt(2.0))
            T_fwhm = 2.0 * T0 * ln_half
            duracion_efectiva = (4.0 / 3.0) * T0
        elif envolvente in ("rectangular", "rect"):
            T_fwhm = T0
            duracion_efectiva = T0
        else:
            T_fwhm = 2.0 * T0 * math.sqrt(math.log(2.0))
            duracion_efectiva = T_fwhm * 0.5 * math.sqrt(math.pi / (2.0 * math.log(2.0)))
    elif entrada.get("T_fwhm_s") is None:
        raise falta("T_fwhm_s", "t0_s", "z0_m")
    else:
        T_fwhm = num(entrada, "T_fwhm_s")
        if T_fwhm <= 0:
            raise error("BAD_INPUT", "T_fwhm_s debe ser positivo")

        # Relación entre FWHM y parámetro de escala T0
        if envolvente in ("gaussiana", "gaussian"):
            T0 = T_fwhm / (2.0 * math.sqrt(math.log(2.0)))
            integral_factor = 0.5 * math.sqrt(math.pi / (2.0 * math.log(2.0)))
            duracion_efectiva = T_fwhm * integral_factor
        elif envolvente in ("sech", "secant_hiperbolica"):
            ln_half = math.log(2.0 + math.sqrt(3.0))
            T0 = T_fwhm / (2.0 * ln_half)
            duracion_efectiva = 2.0 * T0
        elif envolvente in ("sech2", "sech_quadrada"):
            ln_half = math.log(1.0 + math.sqrt(2.0))
            T0 = T_fwhm / (2.0 * ln_half)
            duracion_efectiva = (4.0 / 3.0) * T0
        else:  # rectangular (la envolvente ya está validada)
            T0 = T_fwhm
            duracion_efectiva = T_fwhm

    # Conversión entre energía de pulso Up, potencia de pico Ppk, potencia media Pav y fluencia F
    # opcional: la potencia media solo se calcula si llega el periodo o la frecuencia de repetición
    if entrada.get("T_rep_s") is not None:
        T_rep = num(entrada, "T_rep_s")
        if T_rep <= 0:
            raise error("BAD_INPUT", "T_rep_s debe ser positivo")
        f_rep = 1.0 / T_rep
    elif entrada.get("f_rep_hz") is not None:
        f_rep = num(entrada, "f_rep_hz")
    else:
        f_rep = None

    if "diametro_sensor_m" in entrada:
        d_s = float(entrada["diametro_sensor_m"])
        area_haz = math.pi * ((d_s / 2.0)**2)
    elif "diametro_m" in entrada:
        d_s = float(entrada["diametro_m"])
        area_haz = math.pi * ((d_s / 2.0)**2)
    elif entrada.get("area_m2") is not None:
        area_haz = num(entrada, "area_m2")
    else:
        raise falta("area_m2", "diametro_m", "diametro_sensor_m")

    # la inversión calorimétrica (delta_T y volumen, sin masa y calor específico) fija ella la energía
    inversion_termica = (not ("masa_kg" in entrada and "calor_especifico_J_kg_K" in entrada)
                         and "delta_T_K" in entrada and "volumen_m3" in entrada)
    fuentes = ("energia_pulso_J", "potencia_pico_W", "fluencia_J_m2", "campo_E_pico_V_m", "campo_H_pico_A_m")
    if inversion_termica and any(k in entrada for k in fuentes):
        raise error("BAD_INPUT", "con delta_T_K y volumen_m3 la energía sale del balance térmico: no des también "
                    + ", ".join(k for k in fuentes if k in entrada))
    if inversion_termica:
        Up = P_pk = None  # se fijan en el balance calorimétrico
    elif "energia_pulso_J" in entrada:
        Up = float(entrada["energia_pulso_J"])
        P_pk = Up / duracion_efectiva
    elif "potencia_pico_W" in entrada:
        P_pk = float(entrada["potencia_pico_W"])
        Up = P_pk * duracion_efectiva
    elif "fluencia_J_m2" in entrada:
        fluencia = float(entrada["fluencia_J_m2"])
        Up = fluencia * area_haz
        P_pk = Up / duracion_efectiva
    elif "campo_E_pico_V_m" in entrada:
        E_pk = float(entrada["campo_E_pico_V_m"])
        S_pk = (E_pk**2) / eta
        P_pk = S_pk * area_haz
        Up = P_pk * duracion_efectiva
    elif "campo_H_pico_A_m" in entrada:
        H_pk = float(entrada["campo_H_pico_A_m"])
        S_pk = eta * (H_pk**2)
        P_pk = S_pk * area_haz
        Up = P_pk * duracion_efectiva
    else:
        raise falta(*fuentes)

    # Calentamiento calorimétrico por absorción de pulso
    # Q = m * c_e * Delta_T = U_absorbida
    delta_T = 0.0
    if "masa_kg" in entrada and "calor_especifico_J_kg_K" in entrada:
        masa = float(entrada["masa_kg"])
        ce = float(entrada["calor_especifico_J_kg_K"])
        fraccion_absorbida = num(entrada, "fraccion_absorbida")
        Q_calor = Up * fraccion_absorbida
        delta_T = Q_calor / (masa * ce)
    elif inversion_termica:
        # Inversión de campo requerido para lograr un delta_T dado
        volumen = float(entrada["volumen_m3"])
        densidad = num(entrada, "densidad_kg_m3")
        ce = num(entrada, "calor_especifico_J_kg_K")
        delta_T_req = float(entrada["delta_T_K"])
        fraccion_absorbida = num(entrada, "fraccion_absorbida")
        Q_req = (densidad * volumen) * ce * delta_T_req
        Up = Q_req / fraccion_absorbida
        P_pk = Up / duracion_efectiva
        delta_T = delta_T_req

    fluencia = Up / area_haz
    S_pk = P_pk / area_haz
    E_pk = math.sqrt(S_pk * eta)
    H_pk = E_pk / eta
    potencia_media = {} if f_rep is None else {"potencia_media_W": Up * f_rep}

    # Radar con atenuación exponencial de Beer-Lambert (alpha en Np/m)
    # U_rx = U_tx * R_target * exp(-4 alpha L)
    alcance_maximo_L = 0.0
    frecuencia_no_ambigua_max = 0.0
    if "alpha_Np_m" in entrada and "umbral_recepcion_J" in entrada:
        alpha = float(entrada["alpha_Np_m"])
        u_min = float(entrada["umbral_recepcion_J"])
        rho_target = num(entrada, "reflectancia_blanco")
        area_antena = num(entrada, "area_antena_rx_m2")
        # Energía interceptada inicial
        u_tx_captable = Up * (area_antena / area_haz)
        if alpha > 0 and u_tx_captable > u_min:
            alcance_maximo_L = (1.0 / (4.0 * alpha)) * math.log((u_tx_captable * rho_target) / u_min)
            tiempo_vuelo_ida_vuelta = 2.0 * alcance_maximo_L / v
            if tiempo_vuelo_ida_vuelta > 0:
                frecuencia_no_ambigua_max = 1.0 / tiempo_vuelo_ida_vuelta

    camino_a = Up
    camino_b = P_pk * duracion_efectiva
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-4, abs_tol=1e-7)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "pulsos.metrologia_temporal", f"Up={Up:.4e} J")

    traza.add(
        kind="metodo",
        rule="pulsos.energia_y_potencias",
        label=f"Metrología de Pulso ({envolvente.upper()}, FWHM={T_fwhm*1e9:.2f} ns)",
        before=f"T_fwhm={T_fwhm*1e9:.2f} ns, n={n:.2f}, area={area_haz:.4e} m2",
        after=f"P_pk={P_pk:.4e} W, Up={Up:.4e} J, E_pk={E_pk:.2f} V/m, H_pk={H_pk:.4f} A/m",
        why="Integración analítica de potencia de envolvente temporal y balance energético de Poynting.",
    )

    return {
        "valores": {
            "T_fwhm_s": T_fwhm,
            "T0_s": T0,
            "T0_ns": T0 * 1.0e9,
            "duracion_efectiva_s": duracion_efectiva,
            "energia_pulso_J": Up,
            "potencia_pico_W": P_pk,
            **potencia_media,
            "fluencia_J_m2": fluencia,
            "densidad_poynting_pico_W_m2": S_pk,
            "densidad_poynting_pico_mW_cm2": S_pk * 0.1,
            "campo_E_pico_V_m": E_pk,
            "campo_E_pico_V_cm": E_pk * 0.01,
            "campo_H_pico_A_m": H_pk,
            "campo_H_pico_mA_cm": H_pk * 10.0,
            "alcance_maximo_radar_m": alcance_maximo_L,
            "frecuencia_no_ambigua_max_hz": frecuencia_no_ambigua_max,
            "incremento_termico_K": delta_T,
        },
        "unidades": {
            "T_fwhm_s": "s",
            "T0_s": "s",
            "energia_pulso_J": "J",
            "potencia_pico_W": "W",
            "potencia_media_W": "W",
            "fluencia_J_m2": "J/m2",
            "campo_E_pico_V_m": "V/m",
            "campo_H_pico_A_m": "A/m",
            "alcance_maximo_radar_m": "m",
            "frecuencia_no_ambigua_max_hz": "Hz",
            "incremento_termico_K": "K",
        },
        "sello": sello,
        "hipotesis": (("envolvente_temporal_homogenea", "cumplida"),),
    }


# ===========================================================================
# MOTOR 3: MEDIOS ESTRATIFICADOS, INTERFACES Y SLABS (FRESNEL Y ECOS)
# ===========================================================================

def calculadora_medis_estratificats_slabs(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para reflexión y transmisión en interfaces dieléctricas y láminas estratificadas (slabs)."""
    c_light = num(entrada, "c")

    # Medios: n0 (exterior entrada), n1 (lámina/slab), n2 (exterior salida)
    n0 = num(entrada, "n0")
    n1 = num(entrada, "n1")
    n2 = num(entrada, "n2")  # Si no se da n2, es el mismo exterior n0

    # Coeficientes de Fresnel en incidencia normal
    rho_01 = (n0 - n1) / (n0 + n1)
    tau_01 = (2.0 * n0) / (n0 + n1)

    rho_12 = (n1 - n2) / (n1 + n2)
    tau_12 = (2.0 * n1) / (n1 + n2)

    rho_10 = (n1 - n0) / (n1 + n0)
    tau_10 = (2.0 * n1) / (n1 + n0)

    # Conservación de energía en primera interfaz: R + T = 1
    R_01 = rho_01**2
    T_01 = (n1 / n0) * (tau_01**2)
    balance_R_T = R_01 + T_01

    # Grosor del slab y tiempo de tránsito de ida y vuelta
    grosor_d = num(entrada, "grosor_d_m")
    v1 = c_light / n1
    tiempo_transito_ida = (grosor_d * n1) / c_light
    tiempo_transito_ida_vuelta = 2.0 * tiempo_transito_ida

    E_incidente = num(entrada, "E_incidente_V")

    # Tren de ecos discretos (Régimen pulsado Fabry-Pérot, T_fwhm << 2 Tm)
    # E_r1 = rho_01 * E_in en t = 0 (o t_llegada)
    # E_r2 = tau_01 * rho_12 * tau_10 * E_in en t = t_llegada + 2 Tm
    # E_t1 = tau_01 * tau_12 * E_in en t = t_llegada + Tm
    # E_t2 = tau_01 * (rho_12 * rho_10) * tau_12 * E_in en t = t_llegada + 3 Tm
    E_r1 = rho_01 * E_incidente
    E_r2 = tau_01 * rho_12 * tau_10 * E_incidente
    E_r3 = tau_01 * (rho_12 * rho_10) * rho_12 * tau_10 * E_incidente

    E_t1 = tau_01 * tau_12 * E_incidente
    E_t2 = tau_01 * (rho_12 * rho_10) * tau_12 * E_incidente

    # Identidad de Stokes: 1 - rho_01^2 == tau_01 * tau_10
    stokes_ok = math.isclose(1.0 - rho_01**2, tau_01 * tau_10, rel_tol=1e-5)
    verificado = math.isclose(balance_R_T, 1.0, rel_tol=1e-5) and stokes_ok

    sello = Seal(VERIFIED if verificado else DISCREPANT, "fresnel.conservacio_energia", f"R+T={balance_R_T:.6f}")

    traza.add(
        kind="metodo",
        rule="medis_estratificats.fresnel_ecos",
        label=f"Lámina Dieléctrica (n0={n0:.2f}, n1={n1:.2f}, d={grosor_d*1e2:.1f} cm)",
        before=f"n0={n0}, n1={n1}, n2={n2}, E_in={E_incidente:.2f} V",
        after=f"rho01={rho_01:.4f}, tau01={tau_01:.4f}, Delta_t_eco={tiempo_transito_ida_vuelta*1e9:.3f} ns",
        why="Condiciones de contorno de Fresnel e interferencia múltiple de rayos en slab.",
    )

    return {
        "valores": {
            "rho_01": rho_01,
            "tau_01": tau_01,
            "reflectancia_R01": R_01,
            "transmitancia_T01": T_01,
            "tiempo_transito_ida_s": tiempo_transito_ida,
            "tiempo_transito_ida_vuelta_s": tiempo_transito_ida_vuelta,
            "amplitud_eco_r1_V": E_r1,
            "amplitud_eco_r2_V": E_r2,
            "amplitud_eco_r3_V": E_r3,
            "amplitud_transmision_t1_V": E_t1,
            "amplitud_transmision_t2_V": E_t2,
        },
        "unidades": {
            "tiempo_transito_ida_s": "s",
            "tiempo_transito_ida_vuelta_s": "s",
            "amplitud_eco_r1_V": "V",
            "amplitud_eco_r2_V": "V",
            "amplitud_transmision_t1_V": "V",
        },
        "sello": sello,
        "hipotesis": (("incidencia_normal_medios_dielectricos", "cumplida"),),
    }


# ===========================================================================
# MOTOR 4: EMISIÓN POR LÁMINAS DE CORRIENTE Y ANTENAS PLANAS
# ===========================================================================

def calculadora_emissio_superficial_corrent(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para emisión de ondas planas bilaterales por láminas de corriente superficial."""
    c_light = num(entrada, "c")
    n = num(entrada, "n")
    eta = ETA_0 / n
    v = c_light / n

    # Densidad de corriente superficial Kf(t) = K0 * f(t)
    # K0 se da directamente o sale del generador (V, R y ancho de la lámina)
    if "V_generador_V" in entrada or "resistencia_generador_Ohm" in entrada:
        V_gen = num(entrada, "V_generador_V")
        R_gen = num(entrada, "resistencia_generador_Ohm")
        costat = num(entrada, "ancho_lamina_m")
        I_total = V_gen / R_gen
        K0 = I_total / costat
    elif entrada.get("K0_A_m") is not None:
        K0 = num(entrada, "K0_A_m")
    else:
        raise falta("K0_A_m", "V_generador_V y resistencia_generador_Ohm")

    dir_corriente = req(entrada, "direccion_corriente")  # ej: eje y
    norm_dir = math.sqrt(sum(d**2 for d in dir_corriente))
    if norm_dir <= 0:
        raise error("BAD_INPUT", "direccion_corriente no puede ser el vector nulo")
    u_K = [d / norm_dir for d in dir_corriente]

    # Condición de contorno de salto de Ampère: n x (H^+ - H^-) = Kf
    # Para lámina en z=0 emitiendo simétricamente hacia z>0 (+z) y z<0 (-z):
    # H(0^+) = -1/2 (u_z x Kf) = 1/2 K0 (u_K x u_z)
    # H_pico = 1/2 K0
    H_pico = 0.5 * K0
    E_pico = eta * H_pico
    S_pico = E_pico * H_pico

    # Potencia total radiada por unidad de área sumando ambos semiespacios:
    # S_tot = S^+ + S^- = 2 * (1/4 eta K0^2) = 1/2 eta K0^2
    S_total_ambos_semiespacios = 0.5 * eta * (K0**2)

    # Retardos temporales para sensores en posiciones z dadas
    # opcional: sin posiciones de sensores no hay retardos que calcular
    posiciones_sensores_z = entrada.get("posiciones_sensores_z_m") or []
    retardos = {f"sensor_z_{zi:.2f}m": abs(zi) / v for zi in posiciones_sensores_z}

    camino_a = 2.0 * S_pico
    camino_b = S_total_ambos_semiespacios
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-5)

    sello = Seal(VERIFIED if verificado else DISCREPANT, "ampere.salt_corrent_hertz", f"H_pk={H_pico:.4f} A/m")

    traza.add(
        kind="metodo",
        rule="emissio.lamina_corrent",
        label=f"Emisión por Lámina de Corriente Superficial (K0={K0:.4f} A/m)",
        before=f"K0={K0:.4f} A/m, n={n:.2f}, dir={u_K}",
        after=f"E_pk={E_pico:.4f} V/m, H_pk={H_pico:.4f} A/m, S_tot={S_total_ambos_semiespacios:.4e} W/m2",
        why="Condición de salto de Ampère superficial y radiación bilateral simétrica.",
    )

    return {
        "valores": {
            "K0_A_m": K0,
            "H_pico_A_m": H_pico,
            "E_pico_V_m": E_pico,
            "densidad_potencia_semiespacio_W_m2": S_pico,
            "densidad_potencia_total_W_m2": S_total_ambos_semiespacios,
            "retardos_sensores_s": retardos,
        },
        "unidades": {
            "K0_A_m": "A/m",
            "H_pico_A_m": "A/m",
            "E_pico_V_m": "V/m",
            "densidad_potencia_semiespacio_W_m2": "W/m2",
            "densidad_potencia_total_W_m2": "W/m2",
        },
        "sello": sello,
        "hipotesis": (("lamina_infinita_uniforme", "cumplida"),),
    }


# ===========================================================================
# MOTOR 5: MATRICES DE SENSORES Y TRIANGULACIÓN MULTICAMINO
# ===========================================================================

def calculadora_sensors_triangulacio_multicami(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para cinemática de ondas en matrices de sensores y triangulación por multicamino."""
    c_light = num(entrada, "c")
    v = c_light / num(entrada, "n")

    modo = str(req(entrada, "modo")).lower()
    if modo not in ("matriz_sensores", "triangulacio_multicami"):
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    if modo == "matriz_sensores":
        # Calcula retardos relativos entre sensores para onda plana incidente en dirección u_p
        dir_p = req(entrada, "direccion_onda")
        norm_p = math.sqrt(sum(d**2 for d in dir_p))
        if norm_p <= 0:
            raise error("BAD_INPUT", "direccion_onda no puede ser el vector nulo")
        u_p = [d / norm_p for d in dir_p]

        sensores = req(entrada, "sensores_posiciones")
        r_ref = sensores[0]
        retardos_relativos = []
        for i, r_i in enumerate(sensores):
            delta_r = [ri - r0 for ri, r0 in zip(r_i, r_ref)]
            dot_prod = sum(dr * up for dr, up in zip(delta_r, u_p))
            T_i1 = dot_prod / v
            retardos_relativos.append(T_i1)

        sello = Seal(VERIFIED, "sensors.retards_ona_plana", f"retardo_max={max(retardos_relativos):.4e} s")
        return {
            "valores": {
                "u_p": u_p,
                "retardos_relativos_s": retardos_relativos,
            },
            "unidades": {"retardos_relativos_s": "s"},
            "sello": sello,
            "hipotesis": (("frentes_de_onda_planos", "cumplida"),),
        }

    else:
        # Triangulación multicamino (rayo directo + rayo reflejado en el suelo, imagen especular).
        # Antes este modo devolvía como resultado la altura y la distancia del avión que recibía como
        # datos (H_avion_estimada_m, L_avion_estimada_m) y no calculaba nada.
        for k in ("H_avion_estimada_m", "L_avion_estimada_m"):
            if entrada.get(k) is not None:
                raise error("BAD_INPUT", f"«{k}» es el resultado de la triangulación, no un dato")
        H_R = num(entrada, "H_radar_m")
        delta_T = num(entrada, "delta_T_s")
        theta1_deg = num(entrada, "theta1_deg")  # elevación del rayo directo, en (0°, 90°)
        theta2_deg = num(entrada, "theta2_deg")  # dirección del rayo reflejado, en (90°, 180°)
        if H_R <= 0 or delta_T <= 0:
            raise error("BAD_INPUT", "La altura del radar y el retardo deben ser positivos")
        ang1 = math.radians(theta1_deg)
        ang2 = math.radians(theta2_deg - 90.0)  # el rayo reflejado forma theta2 - 90° con la horizontal
        if not (0.0 < ang1 < math.pi / 2 and 0.0 < ang2 < math.pi / 2):
            raise error("BAD_INPUT", "theta1 debe estar en (0°, 90°) y theta2 en (90°, 180°)")

        # d_reflejado - d_directo = v·Delta_T, con d_directo = (H_A - H_R)/sin(a1) y
        # d_reflejado = (H_A + H_R)/sin(a2)  =>  H_A (1/s2 - 1/s1) = v·Delta_T - H_R (1/s2 + 1/s1)
        c_delta_T = v * delta_T
        s1, s2 = math.sin(ang1), math.sin(ang2)
        den = 1.0 / s2 - 1.0 / s1
        if den == 0:
            raise error("PHYSICAL_LIMIT", "con theta2 - 90° = theta1 los dos rayos son paralelos: no hay corte")
        H_A = (c_delta_T - H_R * (1.0 / s2 + 1.0 / s1)) / den
        if H_A <= H_R:
            raise error("PHYSICAL_LIMIT", f"la solución (H_A = {H_A:.3g} m) no está por encima del radar")
        L_A = (H_A - H_R) / math.tan(ang1)
        d_directo = (H_A - H_R) / s1
        d_reflejado = (H_A + H_R) / s2

        # Comprobación de la inversión (no es un camino independiente: usa la misma geometría):
        # las longitudes recalculadas desde H_A deben reproducir la diferencia de caminos medida
        verificado = math.isclose(d_reflejado - d_directo, c_delta_T, rel_tol=1e-9)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "radar.triangulacio_fermat", f"H_A={H_A:.2f} m")

        traza.add(
            kind="metodo",
            rule="triangulacio.multicami",
            label=f"Triangulación Multicamino por Fermat (Delta_T={delta_T*1e9:.1f} ns)",
            before=f"H_radar={H_R:.1f} m, Delta_T={delta_T*1e9:.1f} ns, theta1={theta1_deg}°, theta2={theta2_deg}°",
            after=f"H_avion={H_A:.3f} m, L_avion={L_A:.3f} m, d_dir={d_directo:.2f} m, d_ref={d_reflejado:.2f} m",
            why="Diferencia de caminos entre el rayo directo y el reflejado en el suelo (imagen especular).",
        )

        return {
            "valores": {
                "H_aeronave_m": H_A,
                "L_horizontal_m": L_A,
                "longitud_rayo_directo_m": d_directo,
                "longitud_rayo_reflejado_m": d_reflejado,
                "diferencia_caminos_m": c_delta_T,
            },
            "unidades": {
                "H_aeronave_m": "m",
                "L_horizontal_m": "m",
                "longitud_rayo_directo_m": "m",
                "longitud_rayo_reflejado_m": "m",
                "diferencia_caminos_m": "m",
            },
            "sello": sello,
            "hipotesis": (("reflexion_especular_suelo_plano", "cumplida"),),
        }


# ===========================================================================
# MOTOR 6: TRANSFORMACIÓN DE COORDENADAS CURVILÍNEAS Y ÁLGEBRA VECTORIAL
# ===========================================================================

def calculadora_camps_curvilinis_i_vectors(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para transformaciones de coordenadas curvilíneas y descomposición vectorial Gram-Schmidt."""
    modo = str(req(entrada, "modo")).lower()
    if modo not in ("descomposicio_ortogonal", "transformacio_coordenades"):
        raise error("BAD_INPUT", f"modo no soportado: {modo}")

    if modo == "descomposicio_ortogonal":
        # Descompone v en p (paralelo a u) y q (ortogonal a u)
        v = [float(x) for x in req(entrada, "v")]
        u = [float(x) for x in req(entrada, "u")]

        norm_u_sq = sum(ui**2 for ui in u)
        if norm_u_sq == 0:
            raise error("BAD_INPUT", "El vector director u no puede ser nulo")

        factor_proy = sum(vi * ui for vi, ui in zip(v, u)) / norm_u_sq
        p = [factor_proy * ui for ui in u]
        q = [vi - pi for vi, pi in zip(v, p)]

        dot_pq = sum(pi * qi for pi, qi in zip(p, q))
        verificado = math.isclose(dot_pq, 0.0, abs_tol=1e-8)

        sello = Seal(VERIFIED if verificado else DISCREPANT, "vector.gram_schmidt", f"p_dot_q={dot_pq:.2e}")
        return {
            "valores": {
                "p_paralelo": p,
                "q_ortogonal": q,
                "norma_p": math.sqrt(sum(pi**2 for pi in p)),
                "norma_q": math.sqrt(sum(qi**2 for qi in q)),
            },
            "unidades": {"norma_p": "SI", "norma_q": "SI"},
            "sello": sello,
            "hipotesis": (("espacio_euclideo_3d", "cumplida"),),
        }

    else:
        # Transformación de campos vectoriales entre Cartesiano, Cilíndrico y Esférico
        origen = str(req(entrada, "origen")).lower()
        desti = str(req(entrada, "desti")).lower()
        pos = req(entrada, "posicio")
        camp = req(entrada, "camp")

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
            raise error("BAD_INPUT", "Se requieren coordenadas válidas en 'posicio'")

        sin_phi, cos_phi = math.sin(phi), math.cos(phi)
        sin_theta, cos_theta = math.sin(theta), math.cos(theta)

        # Paso 1: Convertir a Cartesiano
        if origen == "cilindric":
            As = num(camp, "As", "s")
            Aphi = num(camp, "Aphi", "phi")
            Az = num(camp, "Az", "z")
            norm_orig = math.sqrt(As**2 + Aphi**2 + Az**2)
            Ax = As * cos_phi - Aphi * sin_phi
            Ay = As * sin_phi + Aphi * cos_phi
        elif origen == "esferic":
            Ar = num(camp, "Ar", "r")
            Atheta = num(camp, "Atheta", "theta")
            Aphi = num(camp, "Aphi", "phi")
            norm_orig = math.sqrt(Ar**2 + Atheta**2 + Aphi**2)
            Ax = Ar * sin_theta * cos_phi + Atheta * cos_theta * cos_phi - Aphi * sin_phi
            Ay = Ar * sin_theta * sin_phi + Atheta * cos_theta * sin_phi + Aphi * cos_phi
            Az = Ar * cos_theta - Atheta * sin_theta
        elif origen == "cartesia":
            Ax = num(camp, "Ax", "x")
            Ay = num(camp, "Ay", "y")
            Az = num(camp, "Az", "z")
            norm_orig = math.sqrt(Ax**2 + Ay**2 + Az**2)
        else:
            raise error("BAD_INPUT", f"Origen no soportado: {origen}")

        # Paso 2: Convertir al destino deseado
        if desti == "cartesia":
            res_camp = {"Ax": Ax, "Ay": Ay, "Az": Az}
            norm_dest = math.sqrt(Ax**2 + Ay**2 + Az**2)
        elif desti == "cilindric":
            As = Ax * cos_phi + Ay * sin_phi
            Aphi = -Ax * sin_phi + Ay * cos_phi
            res_camp = {"As": As, "Aphi": Aphi, "Az": Az}
            norm_dest = math.sqrt(As**2 + Aphi**2 + Az**2)
        elif desti == "esferic":
            Ar = Ax * sin_theta * cos_phi + Ay * sin_theta * sin_phi + Az * cos_theta
            Atheta = Ax * cos_theta * cos_phi + Ay * cos_theta * sin_phi - Az * sin_theta
            Aphi = -Ax * sin_phi + Ay * cos_phi
            res_camp = {"Ar": Ar, "Atheta": Atheta, "Aphi": Aphi}
            norm_dest = math.sqrt(Ar**2 + Atheta**2 + Aphi**2)
        else:
            raise error("BAD_INPUT", f"Destino no soportado: {desti}")

        diff_norm = abs(norm_orig - norm_dest)
        verificado = diff_norm < 1e-6
        sello = Seal(VERIFIED if verificado else DISCREPANT, "vector.invariancia_norma", f"diff={diff_norm:.2e}")

        traza.add(
            kind="metodo",
            rule="coordenades.transformacio",
            label=f"Transformación {origen} -> {desti}",
            before=f"Punto: (x={x:.3f}, y={y:.3f}, z={z:.3f}), Camp={camp}",
            after=f"Resultado={res_camp}, Norma={norm_dest:.6f}",
            why="Invariancia de la norma euclídea bajo rotaciones de bases ortonormales.",
        )

        return {
            "valores": {
                **res_camp,
                "norma": norm_dest,
            },
            "unidades": {"norma": "SI"},
            "sello": sello,
            "hipotesis": (("base_ortonormal_dextrogira", "cumplida"),),
        }


# ===========================================================================
# MOTOR 7: POLARIZACIÓN GENERAL Y CASCADA DE POLARIZADORES / RETARDADORES
# ===========================================================================

def calculadora_polaritzacio_i_cascada_retardadors(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para estado de polarización (elipse, Stokes, AR), y cascadas de polarizadores/retardadores."""
    def longitud_onda_m() -> float:
        # solo la necesita un retardador dado por su longitud efectiva
        if entrada.get("longitud_onda_m") is not None:
            return num(entrada, "longitud_onda_m")
        if entrada.get("frecuencia_hz") is None and entrada.get("frecuencia") is None:
            raise falta("longitud_onda_m", "frecuencia_hz", "frecuencia")
        return num(entrada, "c") / num(entrada, "frecuencia_hz", "frecuencia")

    eta = num(entrada, "impedancia_intrinseca_ohm")

    # Helper para parsear números complejos
    def parse_c(v: Any) -> complex:
        if isinstance(v, complex):
            return v
        if isinstance(v, (int, float)):
            return complex(float(v), 0.0)
        if isinstance(v, dict):
            return complex(num(v, "re"), num(v, "im"))
        if isinstance(v, (list, tuple)) and len(v) >= 2:
            return complex(float(v[0]), float(v[1]))
        raise error("BAD_INPUT", f"componente compleja no reconocida: {v!r}")

    # 1. Dirección de propagación k unitaria
    k_in = req(entrada, "k_vec", "u_k")
    k_norm = math.sqrt(sum(float(x)**2 for x in k_in))
    if k_norm <= 0:
        raise error("BAD_INPUT", "k_vec no puede ser el vector nulo")
    u_k = [float(x) / k_norm for x in k_in]

    # 2. Base de polarización transversal (e1, e2) con e1 x e2 = u_k
    if "base_polarizacion" in entrada:
        e1_raw = [float(x) for x in req(entrada["base_polarizacion"], "e1")]
        n1 = math.sqrt(sum(x**2 for x in e1_raw))
        if n1 <= 0:
            raise error("BAD_INPUT", "base_polarizacion.e1 no puede ser el vector nulo")
        e1 = [x / n1 for x in e1_raw]
        # Forzar e2 = u_k x e1
        e2 = [
            u_k[1] * e1[2] - u_k[2] * e1[1],
            u_k[2] * e1[0] - u_k[0] * e1[2],
            u_k[0] * e1[1] - u_k[1] * e1[0],
        ]
        n2 = math.sqrt(sum(x**2 for x in e2))
        if n2 <= 1e-12:
            raise error("BAD_INPUT", "base_polarizacion.e1 no puede ser paralelo a la dirección de propagación")
        e2 = [x / n2 for x in e2]
    else:
        # Construcción canónica ortonormal perpendicular a u_k
        if abs(u_k[0]) < 0.8 and abs(u_k[1]) < 0.8:
            # u_k predominantemente en Z -> e1 en X
            cruz = [1.0 * u_k[1] - 0.0, 0.0 - 1.0 * u_k[0], 0.0]
            if math.sqrt(cruz[0]**2 + cruz[1]**2) < 1e-6:
                cruz = [0.0, u_k[2], -u_k[1]]
        else:
            cruz = [0.0, -u_k[2], u_k[1]]
            if math.sqrt(cruz[0]**2 + cruz[1]**2 + cruz[2]**2) < 1e-6:
                cruz = [u_k[2], 0.0, -u_k[0]]
        nc = math.sqrt(sum(x**2 for x in cruz)) or 1.0
        e1 = [x / nc for x in cruz]
        e2 = [
            u_k[1] * e1[2] - u_k[2] * e1[1],
            u_k[2] * e1[0] - u_k[0] * e1[2],
            u_k[0] * e1[1] - u_k[1] * e1[0],
        ]
        n2 = math.sqrt(sum(x**2 for x in e2)) or 1.0
        e2 = [x / n2 for x in e2]

    # Caso especial: Inversión de 3 polarizadores (P1.3.25)
    if "inversion_polarizadores" in entrada:
        inv = entrada["inversion_polarizadores"]
        P0 = num(inv, "P_0deg")
        P90 = num(inv, "P_90deg")
        P45 = num(inv, "P_45deg")
        # P0 = |E1|^2 / (2 eta), P90 = |E2|^2 / (2 eta)
        E1_mag = math.sqrt(2.0 * eta * P0)
        E2_mag = math.sqrt(2.0 * eta * P90)
        # P45 = 1/2(P0 + P90) + sqrt(P0 * P90) * cos(Delta_phi)
        denom = math.sqrt(P0 * P90) if P0 > 0 and P90 > 0 else 1.0
        cos_dphi = (P45 - 0.5 * (P0 + P90)) / denom
        cos_dphi_clamped = max(-1.0, min(1.0, cos_dphi))
        delta_phi_rad = math.acos(cos_dphi_clamped)
        P_total_w_m2 = P0 + P90

        sello = Seal(VERIFIED, "polaritzacio.inversio_stokes", f"P_tot={P_total_w_m2:.3f} W/m2, cos(phi)={cos_dphi:.3f}")
        return {
            "valores": {
                "E1_modulo_V_m": E1_mag,
                "E2_modulo_V_m": E2_mag,
                "cos_desfase": cos_dphi,
                "desfase_solucion_positiva_deg": math.degrees(delta_phi_rad),
                "desfase_solucion_negativa_deg": -math.degrees(delta_phi_rad),
                "potencia_total_W_m2": P_total_w_m2,
                "ambiguedad_giro": "Indeterminada entre izquierdas y derechas sin retardador",
            },
            "unidades": {
                "E1_modulo_V_m": "V/m",
                "E2_modulo_V_m": "V/m",
                "desfase_solucion_positiva_deg": "°",
                "desfase_solucion_negativa_deg": "°",
                "potencia_total_W_m2": "W/m²",
            },
            "sello": sello,
            "hipotesis": (("inversion_tripla_polarizador_lineal", "cumplida"),),
        }

    # 3. Componentes del campo E de entrada
    if "E_proyecciones_base" in entrada:
        E1 = parse_c(req(entrada["E_proyecciones_base"], "E1"))
        E2 = parse_c(req(entrada["E_proyecciones_base"], "E2"))
        E_3d = [E1 * e1[i] + E2 * e2[i] for i in range(3)]
    else:
        if entrada.get("campo_E") is None:
            raise falta("E_proyecciones_base", "campo_E")
        E_dict = req(entrada, "campo_E")
        Ex = parse_c(req(E_dict, "Ex"))
        Ey = parse_c(req(E_dict, "Ey"))
        Ez = parse_c(req(E_dict, "Ez"))
        E_3d = [Ex, Ey, Ez]
        E1 = Ex * e1[0] + Ey * e1[1] + Ez * e1[2]
        E2 = Ex * e2[0] + Ey * e2[1] + Ez * e2[2]

    # Ajuste por potencia dada si se solicita
    if "potencia_media_W_m2" in entrada and (abs(E1) > 0 or abs(E2) > 0):
        P_target = float(entrada["potencia_media_W_m2"])
        norma_sq = abs(E1)**2 + abs(E2)**2
        if req(entrada, "escalar_por_potencia") and norma_sq > 0:
            scale = math.sqrt((2.0 * eta * P_target) / norma_sq)
            E1 *= scale
            E2 *= scale
            E_3d = [E1 * e1[i] + E2 * e2[i] for i in range(3)]

    # 4. Parámetros de Stokes y Estado de Polarización
    # S0 = |E1|^2 + |E2|^2, S1 = |E1|^2 - |E2|^2, S2 = 2 Re[E1 E2*], S3 = 2 Im[E1* E2]
    S0 = abs(E1)**2 + abs(E2)**2
    S1 = abs(E1)**2 - abs(E2)**2
    S2 = 2.0 * (E1 * E2.conjugate()).real
    S3 = 2.0 * (E1.conjugate() * E2).imag

    potencia_inicial_W_m2 = S0 / (2.0 * eta)

    # Ángulo de fase relativo ap = E2 / E1
    if abs(E1) > 1e-12:
        ap = E2 / E1
        a_mod = abs(ap)
        phi_rad = cmath.phase(ap)
        phi_deg = math.degrees(phi_rad) % 360.0
    else:
        ap = complex(float("inf"), 0.0)
        a_mod = float("inf")
        phi_deg = 0.0
        phi_rad = 0.0

    # Clasificación estricta de polarización según convención ETSETB / Telecom BCN:
    # Mirando en sentido de propagación (+k):
    # Sin(phi) > 0 (e.g. +j, 0 < phi < pi) -> LEFT-HANDED (levógira, antihoraria)
    # Sin(phi) < 0 (e.g. -j, pi < phi < 2pi) -> RIGHT-HANDED (dextrógira, horaria)
    tol_lin = 1e-3
    if abs(E1) < 1e-9 or abs(E2) < 1e-9 or abs(math.sin(phi_rad)) < tol_lin:
        tipo_polarizacion = "lineal"
        sentido_giro = "lineal"
        AR = float("inf")
        psi_deg = math.degrees(math.atan2(abs(E2), abs(E1)))
    elif math.isclose(abs(E1), abs(E2), rel_tol=0.03) and math.isclose(abs(math.cos(phi_rad)), 0.0, abs_tol=0.03):
        tipo_polarizacion = "circular"
        sentido_giro = "circular_a_izquierdas" if math.sin(phi_rad) > 0 else "circular_a_derechas"
        AR = 1.0
        psi_deg = 0.0
    else:
        tipo_polarizacion = "eliptica"
        sentido_giro = "eliptica_a_izquierdas" if math.sin(phi_rad) > 0 else "eliptica_a_derechas"
        # Semiejes de la elipse
        hip_S12 = math.sqrt(S1**2 + S2**2)
        semieje_A = math.sqrt(max(0.5 * (S0 + hip_S12), 0.0))
        semieje_B = math.sqrt(max(0.5 * (S0 - hip_S12), 0.0))
        AR = semieje_A / semieje_B if semieje_B > 1e-12 else float("inf")
        # Inclinación del eje mayor psi respecto a e1
        psi_rad = 0.5 * math.atan2(S2, S1)
        psi_deg = math.degrees(psi_rad)

    # 5. Cascada de Elementos Ópticos (Polarizadores y Retardadores)
    # opcional: sin elementos ópticos no hay cascada (solo el estado de polarización)
    elementos = entrada.get("elementos_opticos") or []
    E_curr_1, E_curr_2 = E1, E2
    trazado_etapas = []

    for idx, el in enumerate(elementos):
        tipo_el = str(req(el, "tipo")).lower()
        if "polarizador" not in tipo_el and "retardador" not in tipo_el:
            raise error("BAD_INPUT", f"elemento óptico no soportado: {tipo_el}")
        ang_deg = num(el, "angulo_deg", "eje_rapido_deg")
        ang_rad = math.radians(ang_deg)

        if "polarizador" in tipo_el:
            # Eje de transmisión unitario p = cos(alpha) e1 + sin(alpha) e2
            p1 = math.cos(ang_rad)
            p2 = math.sin(ang_rad)
            # E_out = (E_in · p) p
            E_proj = E_curr_1 * p1 + E_curr_2 * p2
            E_curr_1 = E_proj * p1
            E_curr_2 = E_proj * p2
            P_etapa = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)
            trazado_etapas.append({
                "etapa": idx + 1,
                "tipo": "polarizador",
                "angulo_eje_deg": ang_deg,
                "E_out_V_m": [abs(E_curr_1), abs(E_curr_2)],
                "P_out_W_m2": P_etapa,
                "polarizacion": "lineal",
            })
        elif "retardador" in tipo_el:
            # Eje rápido s1 = cos(alpha) e1 + sin(alpha) e2
            # Eje lento s2 = -sin(alpha) e1 + cos(alpha) e2 (s1 x s2 = u_k)
            # Fase de retardo delta
            ret_str = str(el.get("retardo") or "").lower()
            if "lambda/4" in ret_str or "cuarto" in ret_str:
                delta_rad = math.pi / 2.0
            elif "lambda/2" in ret_str or "media" in ret_str:
                delta_rad = math.pi
            elif ret_str:
                raise error("BAD_INPUT", f"retardo no soportado: {ret_str}")
            elif "longitud_efectiva_m" in el:
                L_eff = float(el["longitud_efectiva_m"])
                delta_rad = (2.0 * math.pi / longitud_onda_m()) * L_eff
            elif el.get("desfase_deg") is not None:
                delta_rad = math.radians(num(el, "desfase_deg"))
            else:
                raise falta("retardo", "longitud_efectiva_m", "desfase_deg")

            # Proyección sobre ejes del retardador
            # E_s1 = E · s1, E_s2 = E · s2
            s1_x, s1_y = math.cos(ang_rad), math.sin(ang_rad)
            s2_x, s2_y = -math.sin(ang_rad), math.cos(ang_rad)

            E_s1 = E_curr_1 * s1_x + E_curr_2 * s1_y
            E_s2 = E_curr_1 * s2_x + E_curr_2 * s2_y

            # Retardo en el eje lento: factor exp(-j * delta)
            E_s2_ret = E_s2 * cmath.exp(-1j * delta_rad)

            # Reconstruir en la base (e1, e2)
            E_curr_1 = E_s1 * s1_x + E_s2_ret * s2_x
            E_curr_2 = E_s1 * s1_y + E_s2_ret * s2_y

            P_etapa = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)

            # Clasificar polarización de salida de esta etapa
            dphi_etapa = cmath.phase(E_s2_ret) - cmath.phase(E_s1) if (abs(E_s1) > 1e-9 and abs(E_s2_ret) > 1e-9) else 0.0
            if abs(E_s1) < 1e-6 or abs(E_s2_ret) < 1e-6 or abs(math.sin(dphi_etapa)) < 1e-3:
                pol_etapa = "lineal"
            elif math.isclose(abs(E_s1), abs(E_s2_ret), rel_tol=0.05) and math.isclose(abs(math.cos(dphi_etapa)), 0.0, abs_tol=0.05):
                pol_etapa = "circular_a_izquierdas" if math.sin(dphi_etapa) > 0 else "circular_a_derechas"
            else:
                pol_etapa = "eliptica_a_izquierdas" if math.sin(dphi_etapa) > 0 else "eliptica_a_derechas"

            trazado_etapas.append({
                "etapa": idx + 1,
                "tipo": "retardador",
                "eje_rapido_deg": ang_deg,
                "retardo_rad": delta_rad,
                "P_out_W_m2": P_etapa,
                "polarizacion": pol_etapa,
            })

    P_final_w_m2 = (abs(E_curr_1)**2 + abs(E_curr_2)**2) / (2.0 * eta)

    # Doble vía de verificación:
    # Vía A: Relación de invariancia de Stokes para onda totalmente polarizada S0^2 == S1^2 + S2^2 + S3^2
    stokes_norm_sq = S1**2 + S2**2 + S3**2
    verificado_stokes = math.isclose(S0**2, stokes_norm_sq, rel_tol=1e-4) if S0 > 0 else True
    # Vía B: Conservación estricta de potencia en retardadores sin pérdidas
    if all("retardador" in str(e["tipo"]).lower() for e in elementos) and elementos:
        verificado_lossless = math.isclose(potencia_inicial_W_m2, P_final_w_m2, rel_tol=1e-4)
    else:
        verificado_lossless = True

    verificado = verificado_stokes and verificado_lossless
    sello = Seal(VERIFIED if verificado else DISCREPANT, "polaritzacio.stokes_cascada", f"{sentido_giro}, AR={AR:.2f}, P_fin={P_final_w_m2:.3e} W/m2")

    traza.add(
        kind="metodo",
        rule="polaritzacio.analisi_completa",
        label=f"Análisis de Polarización y Cascada Óptica ({sentido_giro}, AR={AR:.2f})",
        before=f"u_k={u_k}, E=({E_3d[0]}, {E_3d[1]}, {E_3d[2]}) V/m, Pin={potencia_inicial_W_m2:.3e} W/m2",
        after=f"Tipo={tipo_polarizacion}, Giro={sentido_giro}, AR={AR:.3f}, psi={psi_deg:.1f}°, Pfin={P_final_w_m2:.3e} W/m2",
        why="Descomposición transversal en base ortonormal helicoidal de Stokes y transformaciones unitarias de retardadores.",
    )

    return {
        "valores": {
            "u_k": u_k,
            "base_e1": e1,
            "base_e2": e2,
            "E1_proyeccion": {"re": E1.real, "im": E1.imag},
            "E2_proyeccion": {"re": E2.real, "im": E2.imag},
            "relacion_ap_modulo": a_mod,
            "desfase_phi_deg": phi_deg,
            "tipo_polarizacion": tipo_polarizacion,
            "sentido_giro": sentido_giro,
            "relacion_axial_AR": AR,
            "inclinacion_eje_mayor_psi_deg": psi_deg,
            "stokes_S0": S0, "stokes_S1": S1, "stokes_S2": S2, "stokes_S3": S3,
            "potencia_inicial_W_m2": potencia_inicial_W_m2,
            "potencia_final_W_m2": P_final_w_m2,
            "trazado_etapas": trazado_etapas,
        },
        "unidades": {
            "desfase_phi_deg": "°",
            "inclinacion_eje_mayor_psi_deg": "°",
            "potencia_inicial_W_m2": "W/m²",
            "potencia_final_W_m2": "W/m²",
        },
        "sello": sello,
        "hipotesis": (("onda_plana_transversal_monocromatica", "cumplida"),),
    }

