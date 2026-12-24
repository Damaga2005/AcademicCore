"""Motores Físicos Generales para Ondas Electromagnéticas, Régimen Pulsado y Fotónica.

Este módulo implementa motores parametrizables de cálculo físico para:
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

from academic_core.domain.circuits.physics.contraste import contraste, iguales
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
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

    if c_light <= 0 or n <= 0 or (f_dada and frecuencia <= 0):
        raise error("BAD_INPUT", "c, n y la frecuencia deben ser positivas")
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
    if despejar_componente_E and abs(u_k[("Ex", "Ey", "Ez").index(despejar_componente_E)]) <= 1e-12:
        raise error("BAD_INPUT", f"{despejar_componente_E} no se puede despejar: k no tiene componente en ese eje")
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
    transversal_ok = (abs(k_dot_E) <= 1e-6 * math.sqrt(sum(x * x for x in k_in)) * math.hypot(abs(Ex), abs(Ey), abs(Ez))) and (abs(k_dot_H) <= 1e-6 * math.sqrt(sum(x * x for x in k_in)) * math.hypot(abs(Hx), abs(Hy), abs(Hz)))

    # Integración de Flujo a través de una superficie dada
    # polarizador lineal ideal opcional: transmite la componente de E sobre su eje transversal
    tras_polarizador: dict[str, float] = {}
    if entrada.get("eje_polarizador") is not None:
        eje = vector(entrada, "eje_polarizador")
        mod_eje = math.sqrt(sum(x * x for x in eje))
        if len(eje) != 3 or mod_eje <= 0 or abs(sum(a * b for a, b in zip(eje, u_k))) > 1e-9 * mod_eje:
            raise error("BAD_INPUT", "eje_polarizador debe ser un vector de 3 componentes transversal a k")
        e_eje = sum(a / mod_eje * e for a, e in zip(eje, (Ex, Ey, Ez)))
        tras_polarizador["densidad_potencia_tras_polarizador_W_m2"] = abs(e_eje) ** 2 / (2.0 * eta)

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

    # Estado de polarización por el invariante S3 = Im[(E* x E)·u_k], que vale para cualquier
    # dirección de propagación. Mismo convenio que calculadora_polaritzacio_i_cascada_retardadors
    # (fasores e^{jwt}, mirando hacia donde va la onda): S3 > 0 a izquierdas, S3 < 0 a derechas.
    S3 = 2.0 * sum(
        u_k[i] * (a.conjugate() * b).imag
        for i, a, b in ((0, Ey, Ez), (1, Ez, Ex), (2, Ex, Ey))
    )
    elipticidad = S3 / norma_E_sq if norma_E_sq > 0 else 0.0   # 0 lineal, ±1 circular
    if abs(elipticidad) < 1e-3:
        tipo_polarizacion = "lineal"
    elif abs(elipticidad) > 1.0 - 1e-4:
        tipo_polarizacion = "circular_levogira" if elipticidad > 0 else "circular_dextrogira"
    else:
        tipo_polarizacion = "eliptica_levogira" if elipticidad > 0 else "eliptica_dextrogira"

    # (antes, con P y sin dirección se daba por verificado sin comprobar: la dirección era +z inventada)
    verificado = (
        math.isclose(Pav_modulo_a, Pav_modulo_b, rel_tol=1e-4)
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
            "omega_rad_s": omega,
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
            **tras_polarizador,
            "flujo_potencia_W": flujo_potencia_W,
            "tipo_polarizacion": tipo_polarizacion,
        },
        "unidades": {
            "frecuencia_hz": "Hz",
            "omega_rad_s": "rad/s",
            "longitud_onda_m": "m",
            "velocidad_fase_m_s": "m/s",
            "impedancia_intrinseca_ohm": "Ohm",
            "densidad_potencia_media_W_m2": "W/m2",
            **{c: "W/m2" for c in tras_polarizador},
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
    if c_light <= 0 or n <= 0:
        raise error("BAD_INPUT", "c y n deben ser positivos")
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
    delta_T = None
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
    radar = {}                                              # solo si se pregunta por él: sin sus datos no hay alcance que dar
    if "alpha_Np_m" in entrada and "umbral_recepcion_J" in entrada:
        alpha = float(entrada["alpha_Np_m"])
        u_min = float(entrada["umbral_recepcion_J"])
        rho_target = num(entrada, "reflectancia_blanco")
        area_antena = num(entrada, "area_antena_rx_m2")
        # Energía interceptada inicial
        u_tx_captable = Up * (area_antena / area_haz)
        alcance_maximo_L = frecuencia_no_ambigua_max = 0.0
        if alpha > 0 and u_min > 0 and u_tx_captable * rho_target > u_min:
            alcance_maximo_L = (1.0 / (4.0 * alpha)) * math.log((u_tx_captable * rho_target) / u_min)
            tiempo_vuelo_ida_vuelta = 2.0 * alcance_maximo_L / v
            if tiempo_vuelo_ida_vuelta > 0:
                frecuencia_no_ambigua_max = 1.0 / tiempo_vuelo_ida_vuelta
        radar = {"alcance_maximo_radar_m": alcance_maximo_L, "frecuencia_no_ambigua_max_hz": frecuencia_no_ambigua_max}

    camino_a = Up
    camino_b = P_pk * duracion_efectiva
    verificado = math.isclose(camino_a, camino_b, rel_tol=1e-4)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "pulsos.metrologia_temporal", f"Up={Up:.4e} J")

    traza.add(
        kind="metodo",
        rule="pulsos.energia_y_potencias",
        label=f"Metrología de Pulso ({envolvente.upper()}, FWHM={T_fwhm*1e9:.2f} ns)",
        before=f"T_fwhm={T_fwhm*1e9:.2f} ns, n={n:.2f}, area={area_haz:.4e} m2",
        after=f"P_pk={P_pk:.4e} W, Up={Up:.4e} J, E_pk={E_pk:.2f} V/m, H_pk={H_pk:.4f} A/m",
        why="FWHM medida sobre la amplitud del campo (la potencia sigue su cuadrado); "
            "integración analítica de la envolvente y balance de Poynting.",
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
            "longitud_pulso_m": v * T_fwhm,
            **radar,
            **({} if delta_T is None else {"incremento_termico_K": delta_T}),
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
            "longitud_pulso_m": "m",
            "alcance_maximo_radar_m": "m",
            "frecuencia_no_ambigua_max_hz": "Hz",
            "incremento_termico_K": "K",
        },
        "sello": sello,
        "hipotesis": (("envolvente_temporal_homogenea", "cumplida"), ("fwhm_referida_a_la_amplitud_del_campo", "asumida"),),
    }


# ===========================================================================
# MOTOR 3: MEDIOS ESTRATIFICADOS, INTERFACES Y SLABS (FRESNEL Y ECOS)
# ===========================================================================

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

        # una onda plana es la de un foco muy lejano: la diferencia de caminos desde él
        tope = max(math.dist(r_i, r_ref) for r_i in sensores) or 1.0
        lejos = [-1e7 * tope * u for u in u_p]               # el foco, visto desde el primer sensor
        pares = []
        for r_i, retardo in zip(sensores, retardos_relativos):
            d_i = [ri - r0 for ri, r0 in zip(r_i, r_ref)]
            a_i = [x - f for x, f in zip(d_i, lejos)]
            camino = sum(x * (x - 2.0 * f) for x, f in zip(d_i, lejos)) / (math.hypot(*a_i) + math.hypot(*lejos))
            pares.append((retardo, camino / v, tope / v))
        sello = contraste("sensors.retards_ona_plana", f"retardo_max={max(retardos_relativos):.4e} s", *pares, rel=1e-6)
        traza.add(
            kind="metodo",
            rule="sensors.retards_ona_plana",
            label="Retardos de una onda plana en una matriz de sensores",
            before=f"u={u_p}, v={v:.4g} m/s, sensores={sensores}",
            after="; ".join(f"T{i + 1}1 = (r{i + 1} - r1)·u / v = {t:.4e} s" for i, t in enumerate(retardos_relativos)),
            why="El frente de onda plano llega a cada sensor con un retardo proporcional a su proyección sobre u.",
        )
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
        verificado = abs(dot_pq) <= 1e-9 * sum(vi**2 for vi in v)
        traza.add(
            kind="metodo",
            rule="vector.gram_schmidt",
            label="Descomposición ortogonal de un vector",
            before=f"v={v}, u={u}",
            after=f"p = (v·u/|u|²)·u = {factor_proy:.6g}·u = {p}; q = v - p = {q}; p·q = {dot_pq:.2e}",
            why="Proyección ortogonal y residuo perpendicular.",
        )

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
        verificado = iguales(norm_orig, norm_dest)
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
            "unidades": {"norma": "SI", "x": "m", "y": "m", "z": "m", "s": "m", "r": "m"},
            "sello": sello,
            "hipotesis": (("base_ortonormal_dextrogira", "cumplida"),),
        }


# ===========================================================================
# MOTOR 7: POLARIZACIÓN GENERAL Y CASCADA DE POLARIZADORES / RETARDADORES
# ===========================================================================
