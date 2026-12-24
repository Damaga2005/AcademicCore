"""Motores de cálculo para Incidencia de Ondas, Guías Metálicas y Dieléctricas (Slab).

Este módulo implementa motores parametrizables de cálculo físico para:
1. Incidencia de Ondas Planas sobre Interfaces (Dieléctricos y Conductores Perfectos):
   - Incidencia normal y oblicua entre medios dieléctricos arbitrarios (pérdidas nulas o bajas).
   - Ley de Snell, ángulo crítico theta_c, reflexión total interna y ondas evanescentes.
   - Vector de Poynting evanescente (flujo neto perpendicular nulo, flujo longitudinal activo).
   - Coeficientes de Fresnel para polarización perpendicular (TE, s) y paralela (TM, p).
   - Ángulo de Brewster theta_B y filtrado polarimétrico.
   - Incidencia oblicua sobre conductores perfectos: ondas estacionarias, planos de nulos/máximos,
     relación de onda estacionaria (VSWR), densidades superficiales de carga sigma_f y corriente K_f.
   - Reconstrucción inversa a partir de medidas de sensores (sonda espacial, relación de potencias).

2. Guías de Ondas Metálicas Rectangulares:
   - Modos TE_mn y TM_mn, frecuencias de corte f_c,mn, constantes de fase beta_mn,
     longitudes de onda de guía lambda_g,mn, velocidades de fase/grupo e impedancias de modo Z_TE, Z_TM.
   - Margen frecuencial de régimen monomodo y optimización de factor de forma (b <= a/2).
   - Distribuciones fasoriales y espacio-temporales completas de campos E y H.
   - Potencia transmitida y densidades superficiales de carga y corriente en las cuatro paredes conductoras.
   - Identificación inversa de modos y dimensiones a partir de longitudes de onda medidas o expresiones de campo.

3. Guías de Ondas Dieléctricas Planas (Slab Waveguides):
   - Estructura asimétrica o simétrica de 3 capas (sustrato, película/core, cubierta/cladding).
   - Resonancia transversal y relación de dispersión para modos TE y TM (búsqueda de índice efectivo n_e).
   - Constantes transversales: k_2x en el núcleo, alpha_c en cubierta, alpha_s en sustrato.
   - Distribuciones de campo (continuidad tangencial de E_y y H_z en TE; salto dieléctrico de E_x en TM).
   - Vector de Poynting, factor de confinamiento y potencia captada por aperturas o detectores finitos.
   - Reconstrucción inversa a partir de medidas de atenuación exponencial por sondas de campo.
"""

from __future__ import annotations

import cmath
import math
import re
from typing import Any

from academic_core.domain.circuits.physics.contraste import contraste, integral
from academic_core.domain.circuits.physics.ona_plana_fasors import cruz, fasor3, modulo, poynting_medio, punto, real3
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
)

MU_0 = 4.0 * math.pi * 1e-7          # H / m
from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")         # F / m
C_LIGHT = _cte("c")               # m / s
C_LIGHT_EXAM = 3.0e8                 # m / s (convenio docente UPC)
ETA_0 = 120.0 * math.pi              # Ohm (~376.9911 Ohm)


# ===========================================================================
# MOTOR 1: INCIDÈNCIA OBLÍCUA I CONDUCTORS PERFECTES
# ===========================================================================

def _ante_el_metal(e_perp: float, e_par: float, theta: float, k: float, eta: float, z: float) -> tuple[list[complex], list[complex]]:
    """Onda que llega más onda que rebota en un metal, a la distancia z: los vectores E y H.

    Se suman las dos ondas planas como vectores, con H = u×E/η, en vez de usar las fórmulas de la onda estacionaria.
    """
    s, c = math.sin(theta), math.cos(theta)
    e, h = [0j, 0j, 0j], [0j, 0j, 0j]
    for u, campo in (((s, 0.0, c), (e_par * c, e_perp, -e_par * s)), ((s, 0.0, -c), (-e_par * c, -e_perp, -e_par * s))):
        fase = cmath.exp(1j * k * u[2] * z)                  # la pared está en z = 0 y se mide hacia atrás
        for i in range(3):
            j, n = (i + 1) % 3, (i + 2) % 3
            e[i] += campo[i] * fase
            h[i] += (u[j] * campo[n] - u[n] * campo[j]) / eta * fase
    return e, h


def calculadora_incidencia_oblicua_i_conductors(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para reflexión y refracción sobre interfaces dieléctricas y conductores."""
    c_light = num(entrada, "c")
    if c_light <= 0:
        raise error("BAD_INPUT", "c debe ser positiva")
    frecuencia = num(entrada, "frecuencia_hz", "frecuencia")
    omega = 2.0 * math.pi * frecuencia
    k0 = omega / c_light
    lambda0 = c_light / frecuencia

    tipo_medio_2 = str(req(entrada, "tipo_medio_2")).lower()
    if tipo_medio_2 not in ("dielectrico", "conductor_perfecte"):
        raise error("BAD_INPUT", f"tipo_medio_2 no soportado: {tipo_medio_2}")
    if entrada.get("modo") not in (None, "inversion_conductor_sensor", "inversion_evanescente_potencia"):
        raise error("BAD_INPUT", f"modo no soportado: {entrada.get('modo')}")
    n1 = num(entrada, "n1")
    k1 = n1 * k0
    eta1 = ETA_0 / n1

    # Modo inverso 1: Sensor mide sensor_Emax, sensor_Lz (distancia entre nulos), y sigma_f = 0 en conductor
    if entrada.get("modo") == "inversion_conductor_sensor" or ("sensor_Lz_m" in entrada and tipo_medio_2 == "conductor_perfecte"):
        Lz = num(entrada, "sensor_Lz_m", "Lz")
        Emax = num(entrada, "sensor_Emax_V_m", "Emax")
        sigma_f_nula = bool(req(entrada, "sigma_f_nula"))

        if Lz <= 0 or Emax <= 0:
            raise error("BAD_INPUT", "Lz y Emax deben ser > 0")
        k_1z = math.pi / Lz
        cos_theta = k_1z / k1
        if not 0.0 < cos_theta <= 1.0 + 1e-9:
            raise error("PHYSICAL_LIMIT", f"Los nulos no pueden estar más juntos que media longitud de onda ({lambda0 / (2.0 * n1):.4g} m)")
        cos_theta = min(1.0, cos_theta)
        theta_i_rad = math.acos(cos_theta)
        theta_i_deg = math.degrees(theta_i_rad)

        sin_theta = math.sin(theta_i_rad)
        k_1x = k1 * sin_theta
        L_max = Lz / 2.0

        E0i = Emax / 2.0
        potencia_incidente_W_m2 = (E0i**2) / (2.0 * eta1)

        polarizacion = "perpendicular_TE" if sigma_f_nula else "paralela_TM"
        u_pol = [0.0, 1.0, 0.0] if sigma_f_nula else [cos_theta, 0.0, -sin_theta]

        # con E en el plano de incidencia, H va entero a lo largo de la pared: no lleva el coseno
        K_f_amplitud_A_m = (2.0 * E0i / eta1) * (cos_theta if sigma_f_nula else 1.0)
        P_av_x_max_W_m2 = (2.0 * (E0i**2) / eta1) * sin_theta

        valores = {
            "modo": "inversion_conductor_sensor",
            "polarizacion_detectada": polarizacion,
            "vector_polarizacion_unitario": u_pol,
            "distancia_minima_maximo_m": L_max,
            "angulo_incidencia_deg": theta_i_deg,
            "angulo_incidencia_rad": theta_i_rad,
            "k_1z_rad_m": k_1z,
            "k_1x_rad_m": k_1x,
            "amplitud_incidente_E0i_V_m": E0i,
            "densidad_potencia_incidente_W_m2": potencia_incidente_W_m2,
            "corriente_superficial_K_f_amplitud_A_m": K_f_amplitud_A_m,
            "flujo_poynting_z_neto_W_m2": 0.0,
            "flujo_poynting_x_max_W_m2": P_av_x_max_W_m2,
        }
        unidades = {
            "distancia_minima_maximo_m": "m",
            "angulo_incidencia_deg": "°",
            "k_1z_rad_m": "rad/m",
            "k_1x_rad_m": "rad/m",
            "amplitud_incidente_E0i_V_m": "V/m",
            "densidad_potencia_incidente_W_m2": "W/m²",
            "corriente_superficial_K_f_amplitud_A_m": "A/m",
            "flujo_poynting_z_neto_W_m2": "W/m²",
            "flujo_poynting_x_max_W_m2": "W/m²",
        }
        detalle = f"theta_i={theta_i_deg:.2f}°, K_f={K_f_amplitud_A_m*1e3:.2f} mA/m"
        if sigma_f_nula:
            cerca, lejos, pared = (_ante_el_metal(E0i, 0.0, theta_i_rad, k1, eta1, z) for z in (L_max, Lz, 0.0))
            sello = contraste("incidencia.inversion_conductor", detalle, (Emax, abs(cerca[0][1])), (0.0, abs(lejos[0][1]), Emax), (K_f_amplitud_A_m, abs(pared[1][0]), Emax / eta1), (k1**2, k_1x**2 + k_1z**2), (P_av_x_max_W_m2, 0.5 * abs(cerca[0][1] * cerca[1][2])))
        else:                                                # |E| no se anula en ningún sitio: depende de qué componente mida la sonda
            sello = Seal(NUMERIC_ONLY, "incidencia.inversion_conductor", detalle + "; se toma Emax = 2·E0, sin saber qué componente mide el sensor")
        traza.add(
            kind="metodo",
            rule="incidencia.conductor_inversion",
            label="Inversión Sensor Conductor Perfecto",
            before=f"Emax={Emax} V/m, Lz={Lz*100} cm, f={frecuencia/1e9} GHz",
            after=f"theta_i={theta_i_deg:.1f}°, Pin={potencia_incidente_W_m2*1e3:.2f} mW/m², Kf={K_f_amplitud_A_m*1e3:.2f} mA/m",
            why="Condición de contorno de nulo tangencial y estacionariedad pura.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Conductor eléctrico perfecto", "Medio 1 no magnético sin pérdidas", "Régimen armónico"),
        }

    # Modo inverso 2: Atenuación de onda evanescente (P(z)/P(0) = ratio a distancia z_m)
    if entrada.get("modo") == "inversion_evanescente_potencia" or "ratio_potencia_evanescente" in entrada:
        ratio_P = float(entrada["ratio_potencia_evanescente"])
        distancia_z = num(entrada, "distancia_z_m")
        n2 = num(entrada, "n2")

        if not 0.0 < ratio_P < 1.0 or distancia_z <= 0:
            raise error("BAD_INPUT", "La onda se apaga al alejarse: «ratio_potencia_evanescente» está entre 0 y 1, a una «distancia_z_m» positiva")
        alpha2 = -math.log(ratio_P) / (2.0 * distancia_z)
        sin2_theta = ((alpha2 / k0)**2 + n2**2) / (n1**2)
        if sin2_theta > 1.0 + 1e-9:
            raise error("PHYSICAL_LIMIT", "Con esos índices la onda no puede apagarse tan deprisa, ni entrando rasante")
        sin2_theta = min(1.0, sin2_theta)
        sin_theta = math.sqrt(sin2_theta)
        theta_i_rad = math.asin(sin_theta)
        theta_i_deg = math.degrees(theta_i_rad)
        theta_critico_deg = math.degrees(math.asin(n2 / n1)) if n1 > n2 else 90.0

        valores = {
            "modo": "inversion_evanescente_potencia",
            "alpha2_atenuacion_Np_m": alpha2,
            "profundidad_penetracion_m": 1.0 / alpha2 if alpha2 > 0 else float("inf"),
            "angulo_incidencia_deg": theta_i_deg,
            "angulo_incidencia_rad": theta_i_rad,
            "angulo_critico_deg": theta_critico_deg,
            "sin_theta_i": sin_theta,
        }
        unidades = {
            "alpha2_atenuacion_Np_m": "Np/m",
            "profundidad_penetracion_m": "m",
            "angulo_incidencia_deg": "°",
            "angulo_critico_deg": "°",
        }
        # de vuelta: con ese ángulo, la componente k_z del segundo medio sale imaginaria
        kz2 = k0 * cmath.sqrt(n2**2 - (n1 * math.sin(theta_i_rad)) ** 2)
        sello = contraste("incidencia.evanescente_inversion", f"alpha={alpha2:.3f} Np/m, theta_i={theta_i_deg:.2f}°", (ratio_P, abs(cmath.exp(1j * kz2 * distancia_z)) ** 2), rel=1e-6)
        traza.add(
            kind="metodo",
            rule="incidencia.evanescente_atenuacio",
            label="Inversión Atenuación Onda Evanescente",
            before=f"ratio_P={ratio_P}, z={distancia_z} m, n1={n1}, n2={n2}",
            after=f"alpha2={alpha2:.3f} Np/m, theta_i={theta_i_deg:.2f}°",
            why="Decaimiento exponencial de campo evanescente transmitido más allá del ángulo crítico.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Reflexión total interna", "Medio 2 no magnético sin pérdidas", "Onda evanescente pura"),
        }

    # Caso directo general
    theta_i_deg = num(entrada, "angulo_incidencia_deg", "theta_i_deg")
    theta_i_rad = math.radians(theta_i_deg)
    sin_theta_i = math.sin(theta_i_rad)
    cos_theta_i = math.cos(theta_i_rad)

    k1x = k1 * sin_theta_i
    k1z = k1 * cos_theta_i

    # amplitud incidente: E0i o la densidad de potencia incidente
    if "E0i" in entrada:
        E0i = float(entrada["E0i"])
        potencia_incidente = (E0i**2) / (2.0 * eta1)
    elif any(entrada.get(k) is not None for k in ("potencia_incidente_W_m2", "S_incidente")):
        potencia_incidente = num(entrada, "potencia_incidente_W_m2", "S_incidente")
        E0i = math.sqrt(2.0 * eta1 * potencia_incidente)
    else:
        raise falta("E0i", "potencia_incidente_W_m2", "S_incidente")

    alpha_i_deg = num(entrada, "alpha_i_deg")
    alpha_i_rad = math.radians(alpha_i_deg)
    E0i_perp = E0i * math.cos(alpha_i_rad)
    E0i_par = E0i * math.sin(alpha_i_rad)

    if tipo_medio_2 == "conductor_perfecte":
        Lz_nulos = math.pi / k1z if k1z > 0 else float("inf")
        L_primer_maximo = Lz_nulos / 2.0
        # Componentes paralelas a la pared (E_y y E_x) van como el seno: máximas a un cuarto de vuelta. La
        # perpendicular (E_z, solo si E tiene parte en el plano) va como el coseno: máxima en la propia pared.
        lateral, vertical = 2.0 * math.hypot(E0i_perp, E0i_par * cos_theta_i), 2.0 * abs(E0i_par) * sin_theta_i
        E_max_total = max(lateral, vertical)
        if vertical > lateral * (1.0 + 1e-12):
            L_primer_maximo = 0.0

        epsilon1 = (n1**2) * EPSILON_0
        sigma_f_amplitud_C_m2 = 2.0 * epsilon1 * abs(E0i_par) * sin_theta_i
        K_f_amplitud_y_A_m = (2.0 * abs(E0i_perp) / eta1) * cos_theta_i
        K_f_amplitud_x_A_m = (2.0 * abs(E0i_par) / eta1)

        # Segundo camino: K = n × H y sigma = eps·n·E con los vectores incidente y reflejado en z = 0 (n = -z)
        def _cruz(a, b):
            return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

        k_i, k_r = (sin_theta_i, 0.0, cos_theta_i), (sin_theta_i, 0.0, -cos_theta_i)
        E_i = (E0i_par * cos_theta_i, E0i_perp, -E0i_par * sin_theta_i)
        E_r = (-E0i_par * cos_theta_i, -E0i_perp, -E0i_par * sin_theta_i)
        H = [(p + q) / eta1 for p, q in zip(_cruz(k_i, E_i), _cruz(k_r, E_r))]
        K_vec = _cruz((0.0, 0.0, -1.0), H)
        escala_K = 2.0 * abs(E0i) / eta1
        verificado = (abs(E_i[0] + E_r[0]) + abs(E_i[1] + E_r[1]) <= 1e-12 * abs(E0i)
                      and abs(abs(K_vec[0]) - K_f_amplitud_x_A_m) <= 1e-9 * escala_K
                      and abs(abs(K_vec[1]) - K_f_amplitud_y_A_m) <= 1e-9 * escala_K
                      and abs(epsilon1 * abs(E_i[2] + E_r[2]) - sigma_f_amplitud_C_m2) <= 1e-9 * epsilon1 * 2.0 * abs(E0i))
        valores = {
            "tipo_interfaz": "conductor_perfecto",
            "angulo_incidencia_deg": theta_i_deg,
            "coeficiente_reflexion_TE": {"re": -1.0, "im": 0.0},
            "coeficiente_reflexion_TM": {"re": -1.0, "im": 0.0},
            "vswr": float("inf"),
            "distancia_entre_nulos_m": Lz_nulos,
            "distancia_primer_maximo_m": L_primer_maximo,
            "E_max_amplitud_V_m": E_max_total,
            "sigma_f_amplitud_C_m2": sigma_f_amplitud_C_m2,
            "K_f_amplitud_x_A_m": K_f_amplitud_x_A_m,
            "K_f_amplitud_y_A_m": K_f_amplitud_y_A_m,
            "k1x_rad_m": k1x,
            "k1z_rad_m": k1z,
            "potencia_incidente_W_m2": potencia_incidente,
        }
        unidades = {
            "angulo_incidencia_deg": "°",
            "distancia_entre_nulos_m": "m",
            "distancia_primer_maximo_m": "m",
            "E_max_amplitud_V_m": "V/m",
            "sigma_f_amplitud_C_m2": "C/m²",
            "K_f_amplitud_x_A_m": "A/m",
            "K_f_amplitud_y_A_m": "A/m",
            "potencia_incidente_W_m2": "W/m²",
        }
        # en un metal perfecto E no puede ir a lo largo de la pared; la corriente es el H que hay en ella y la carga, su E_z
        e_pared, h_pared = _ante_el_metal(E0i_perp, E0i_par, theta_i_rad, k1, eta1, 0.0)
        pico = max(math.hypot(*map(abs, _ante_el_metal(E0i_perp, E0i_par, theta_i_rad, k1, eta1, z)[0])) for z in (0.0, 0.5 * math.pi / k1z)) if k1z > 1e-9 * k1 else E_max_total
        sello = contraste("incidencia.conductor_directo", f"theta_i={theta_i_deg:.1f}°, Emax={E_max_total:.2f} V/m",
                          (E_max_total, pico), (K_f_amplitud_y_A_m, abs(h_pared[0]), E0i / eta1), (K_f_amplitud_x_A_m, abs(h_pared[1]), E0i / eta1), (sigma_f_amplitud_C_m2, epsilon1 * abs(e_pared[2]), epsilon1 * E0i), (0.0, math.hypot(abs(e_pared[0]), abs(e_pared[1])), E0i))
        traza.add(
            kind="metodo",
            rule="incidencia.conductor_estacionaria",
            label="Incidencia en Conductor Eléctrico Perfecto",
            before=f"theta_i={theta_i_deg}°, f={frecuencia/1e9} GHz, Pin={potencia_incidente} W/m²",
            after=f"Emax={E_max_total:.2f} V/m, Lz_nulos={Lz_nulos*100:.2f} cm, VSWR=inf",
            why="Reflexión total en pared metálica con onda estacionaria nodal.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Conductor eléctrico perfecto", "Medio 1 dieléctrico ideal"),
        }

    # Interfaz entre dos dieléctricos
    n2 = num(entrada, "n2")
    k2 = n2 * k0

    es_reflexio_total = False
    theta_c_deg = None
    if n1 > n2:
        sin_tc = n2 / n1
        theta_c_deg = math.degrees(math.asin(sin_tc))
        if sin_theta_i > sin_tc + 1e-9:
            es_reflexio_total = True

    theta_B_deg = math.degrees(math.atan(n2 / n1))

    sin_theta_t = (n1 / n2) * sin_theta_i
    if not es_reflexio_total:
        cos_theta_t = complex(math.sqrt(max(0.0, 1.0 - sin_theta_t**2)), 0.0)
        theta_t_deg = math.degrees(math.asin(min(1.0, sin_theta_t)))
        alpha2 = 0.0
    else:
        arg_im = math.sqrt((n1 / n2)**2 * (sin_theta_i**2) - 1.0)
        cos_theta_t = complex(0.0, -arg_im)
        theta_t_deg = None
        alpha2 = k0 * math.sqrt(n1**2 * (sin_theta_i**2) - n2**2)

    denom_perp = (n1 * cos_theta_i) + (n2 * cos_theta_t)
    rho_perp = ((n1 * cos_theta_i) - (n2 * cos_theta_t)) / denom_perp
    tau_perp = (2.0 * n1 * cos_theta_i) / denom_perp

    denom_par = (n1 * cos_theta_t) + (n2 * cos_theta_i)
    rho_par = ((n1 * cos_theta_t) - (n2 * cos_theta_i)) / denom_par
    tau_par = (2.0 * n1 * cos_theta_i) / denom_par

    R_perp = abs(rho_perp)**2
    R_par = abs(rho_par)**2

    E0r_perp = E0i_perp * rho_perp
    E0r_par = E0i_par * rho_par

    if abs(rho_perp) > 1e-12 and abs((rho_par / rho_perp).imag) > 1e-9:
        alpha_r_deg = None  # reflexión total con desfase TE/TM: polarización elíptica
    elif abs(rho_perp) > 1e-12:
        ratio_rho = rho_par / rho_perp
        tan_alpha_r = ratio_rho.real * math.tan(alpha_i_rad)
        alpha_r_deg = math.degrees(math.atan(tan_alpha_r))
    else:
        alpha_r_deg = 90.0

    mod_rho_eff = (abs(E0r_perp) + abs(E0r_par)) / (abs(E0i_perp) + abs(E0i_par)) if E0i > 0 else 0.0
    if mod_rho_eff < 1.0 - 1e-6:
        vswr = (1.0 + mod_rho_eff) / (1.0 - mod_rho_eff)
    else:
        vswr = float("inf")

    valores = {
        "tipo_interfaz": "dielectrico_dielectrico",
        "n1": n1,
        "n2": n2,
        "angulo_incidencia_deg": theta_i_deg,
        "angulo_refraccion_deg": theta_t_deg,
        "angulo_critico_deg": theta_c_deg,
        "angulo_brewster_deg": theta_B_deg,
        "es_reflexio_total": es_reflexio_total,
        "alpha2_evanescente_Np_m": alpha2,
        "profundidad_penetracion_m": 1.0 / alpha2 if alpha2 > 0 else float("inf"),
        "rho_TE": {"re": rho_perp.real, "im": rho_perp.imag, "modulo": abs(rho_perp), "fase_deg": math.degrees(cmath.phase(rho_perp))},
        "tau_TE": {"re": tau_perp.real, "im": tau_perp.imag, "modulo": abs(tau_perp), "fase_deg": math.degrees(cmath.phase(tau_perp))},
        "rho_TM": {"re": rho_par.real, "im": rho_par.imag, "modulo": abs(rho_par), "fase_deg": math.degrees(cmath.phase(rho_par))},
        "tau_TM": {"re": tau_par.real, "im": tau_par.imag, "modulo": abs(tau_par), "fase_deg": math.degrees(cmath.phase(tau_par))},
        "reflectividad_TE_R": R_perp,
        "reflectividad_TM_R": R_par,
        "alpha_r_polarizacion_reflejada_deg": alpha_r_deg,
        "vswr": vswr,
        "k1_rad_m": k1,
        "k2_rad_m": k2,
        "potencia_incidente_W_m2": potencia_incidente,
    }
    unidades = {
        "angulo_incidencia_deg": "°",
        "angulo_refraccion_deg": "°",
        "angulo_critico_deg": "°",
        "angulo_brewster_deg": "°",
        "alpha2_evanescente_Np_m": "Np/m",
        "profundidad_penetracion_m": "m",
        "potencia_incidente_W_m2": "W/m²",
    }
    # a los dos lados de la frontera, E y H a lo largo de ella tienen que ser iguales; y la potencia, la misma
    fronteras = (
        (1.0 + rho_perp) - tau_perp, (n1 * cos_theta_i * (1.0 - rho_perp) - n2 * cos_theta_t * tau_perp) / (n1 + n2),
        cos_theta_i * (1.0 + rho_par) - cos_theta_t * tau_par, (n1 * (1.0 - rho_par) - n2 * tau_par) / (n1 + n2),
    )
    pasa = n2 * cos_theta_t.real
    sello = contraste("incidencia.dielectrico", f"theta_i={theta_i_deg:.1f}°, R_TE={R_perp:.3f}, R_TM={R_par:.3f}", *((abs(x), 0.0, 1.0) for x in fronteras),
                      (n1 * cos_theta_i * (1.0 - R_perp), pasa * abs(tau_perp) ** 2, n1), (n1 * cos_theta_i * (1.0 - R_par), pasa * abs(tau_par) ** 2, n1), (k1x, k2 * sin_theta_t))
    traza.add(
        kind="metodo",
        rule="incidencia.fresnel_dielectrics",
        label="Incidencia en Interfaz Dieléctrica",
        before=f"n1={n1}, n2={n2}, theta_i={theta_i_deg}°, f={frecuencia/1e9} GHz",
        after=f"theta_t={theta_t_deg if theta_t_deg is not None else 'Evanescente'}, R_TE={R_perp:.3f}, R_TM={R_par:.3f}",
        why="Ecuaciones de Fresnel para ondas armónicas con continuidad tangencial en la interfaz.",
    )
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": sello,
        "hipotesis": ("Dieléctricos homogéneos isotrópicos sin pérdidas", "Frente de onda plano uniforme"),
    }


# ===========================================================================
# MOTOR 2: GUIA DE ONDAS RECTANGULAR I SLAB DIELECTRICO
# ===========================================================================

def calculadora_guia_ones_rectangular_i_slab(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para guías rectangulares conductoras y guías dieléctricas planas."""
    c_light = num(entrada, "c")
    if c_light <= 0:
        raise error("BAD_INPUT", "c debe ser positiva")
    frecuencia = num(entrada, "frecuencia_hz", "frecuencia")
    omega = 2.0 * math.pi * frecuencia
    k0 = omega / c_light
    lambda0 = c_light / frecuencia

    tipo_guia = str(req(entrada, "tipo_guia")).lower()
    es_rectangular = "rectangular" in tipo_guia or "metalica" in tipo_guia
    if not es_rectangular and "slab" not in tipo_guia and "dielectric" not in tipo_guia:
        raise error("BAD_INPUT", f"tipo_guia no soportado: {tipo_guia}")

    if es_rectangular:
        epsilon_r = num(entrada, "epsilon_r")
        mu_r = num(entrada, "mu_r")
        n = math.sqrt(epsilon_r * mu_r)
        v = c_light / n
        eta = (ETA_0 / n) * mu_r

        # Diseño: dimensiones para que solo se propague TE10 entre f1 = fc10 y f2 = fc01
        if entrada.get("banda_monomodo_hz") is not None:
            banda = entrada["banda_monomodo_hz"]
            if not isinstance(banda, (list, tuple)) or len(banda) != 2:
                raise error("BAD_INPUT", "banda_monomodo_hz debe ser [f_min, f_max]")
            f1, f2 = num({"f": banda[0]}, "f"), num({"f": banda[1]}, "f")
            if not 0 < f1 < f2 <= 2.0 * f1:
                raise error("PHYSICAL_LIMIT", "se requiere 0 < f_min < f_max <= 2·f_min (si no, TE20 entra en la banda)")
            entrada = {k: w for k, w in entrada.items() if k != "banda_monomodo_hz"}
            entrada.update(a_m=v / (2.0 * f1), b_m=v / (2.0 * f2))

        # Modo inverso A1: Deducción de dimensiones a partir de dos longitudes de onda medidas lambda_gA, lambda_gB
        if "lambda_gA_m" in entrada and "lambda_gB_m" in entrada:
            lgA = float(entrada["lambda_gA_m"])
            lgB = float(entrada["lambda_gB_m"])
            if min(lgA, lgB) < lambda0:
                raise error("BAD_INPUT", "lambda_g no puede ser menor que la longitud de onda en vacío dada")

            # la longitud de onda libre es la del relleno (antes se usaba la del vacío, que solo vale con aire)
            lambda_libre = v / frecuencia
            if min(lgA, lgB) <= lambda_libre:
                raise error("PHYSICAL_LIMIT", f"Dentro de la guía la longitud de onda siempre es mayor que fuera ({lambda_libre:.4g} m)")
            fcA = frecuencia * math.sqrt(1.0 - (lambda_libre / lgA)**2)
            fcB = frecuencia * math.sqrt(1.0 - (lambda_libre / lgB)**2)
            f_low, f_high = min(fcA, fcB), max(fcA, fcB)

            fc10_cand1 = f_low / 2.0
            fc11_cand1 = math.hypot(fc10_cand1, f_high)

            fc10_cand2 = f_high / 2.0
            fc11_cand2 = math.hypot(fc10_cand2, f_low)

            num_modos_objetivo = int(req(entrada, "num_modos_propagandose"))

            if fc11_cand1 > frecuencia and num_modos_objetivo == 3:
                fc10 = fc10_cand1
                fc20 = f_low
                fc01 = f_high
                modo_A = "TE20" if math.isclose(fcA, fc20, rel_tol=1e-2) else "TE01"
                modo_B = "TE01" if modo_A == "TE20" else "TE20"
                f_min_mas_modos = fc11_cand1
            else:
                fc10 = fc10_cand2
                fc20 = f_high
                fc01 = f_low
                modo_A = "TE01" if math.isclose(fcA, fc01, rel_tol=1e-2) else "TE20"
                modo_B = "TE20" if modo_A == "TE01" else "TE01"
                f_min_mas_modos = fc11_cand2

            a = v / (2.0 * fc10)
            b = v / (2.0 * fc01)

            Z_A = eta / math.sqrt(max(1e-9, 1.0 - (fcA / frecuencia)**2))
            Z_B = eta / math.sqrt(max(1e-9, 1.0 - (fcB / frecuencia)**2))

            valores = {
                "subtipo": "identificacion_modos_medidos",
                "fcA_hz": fcA,
                "fcB_hz": fcB,
                "fcA_GHz": fcA / 1.0e9,
                "fcB_GHz": fcB / 1.0e9,
                "modo_A": modo_A,
                "modo_B": modo_B,
                "tercer_modo": "TE10",
                "fc_tercer_modo_GHz": fc10 / 1.0e9,
                "f_minima_mas_de_3_modos_GHz": f_min_mas_modos / 1.0e9,
                "dimension_a_m": a,
                "dimension_b_m": b,
                "dimension_a_cm": a * 100.0,
                "dimension_b_cm": b * 100.0,
                "impedancia_modo_A_ohm": Z_A,
                "impedancia_modo_B_ohm": Z_B,
                "margen_sin_propagacion_GHz": [0.0, fc10 / 1.0e9],
            }
            unidades = {
                "fcA_GHz": "GHz",
                "fcB_GHz": "GHz",
                "fc_tercer_modo_GHz": "GHz",
                "f_minima_mas_de_3_modos_GHz": "GHz",
                "dimension_a_cm": "cm",
                "dimension_b_cm": "cm",
                "impedancia_modo_A_ohm": "Ω",
                "impedancia_modo_B_ohm": "Ω",
            }
            # de vuelta: con esas medidas, los dos modos dan las longitudes medidas y se propagan tantos como se dijo
            def _lg(nombre: str) -> float:
                return 2.0 * math.pi / math.sqrt((omega / v) ** 2 - (int(nombre[2]) * math.pi / a) ** 2 - (int(nombre[3]) * math.pi / b) ** 2)

            pasan = sum((2 if m and n_idx else 1) for m in range(8) for n_idx in range(8) if (m or n_idx) and (v / 2.0) * math.hypot(m / a, n_idx / b) < frecuencia)
            sello = contraste("guies.identificacio_dos_lambda_g", f"a={a*100:.2f} cm, b={b*100:.2f} cm, modos={modo_A},{modo_B}, se propagan {pasan}",
                              (lgA, _lg(modo_A)), (lgB, _lg(modo_B)), (pasan, num_modos_objetivo), (Z_A, eta * v / (frecuencia * _lg(modo_A)) * (lgA * frecuencia / v) ** 2), rel=1e-7)
            traza.add(
                kind="metodo",
                rule="guia_rectangular.identificacio_lambda_g",
                label="Identificación Inversa de Guía a partir de dos lambda_g",
                before=f"lambda_gA={lgA*100} cm, lambda_gB={lgB*100} cm, f={frecuencia/1e9} GHz",
                after=f"Modos={modo_A},{modo_B}, a={a*100:.2f} cm, b={b*100:.2f} cm",
                why="Relación de dispersión en guía metálica y condición de corte transversal.",
            )
            return {
                "valores": valores,
                "unidades": unidades,
                "sello": sello,
                "hipotesis": ("Paredes conductoras ideales", "Guía rellena de medio homogéneo"),
            }

        # Modo inverso A2: Deducción de dimensiones a partir de fc_TM_min y lambda_g de TE10
        if "fc_TM_min_hz" in entrada and "lambda_g_TE10_m" in entrada:
            fc_TM = float(entrada["fc_TM_min_hz"])
            lg_TE10 = float(entrada["lambda_g_TE10_m"])
            f_op = num(entrada, "frecuencia_operacion_hz")
            l0_op = v / f_op                                 # la del relleno, no la del vacío
            if lg_TE10 <= l0_op:
                raise error("PHYSICAL_LIMIT", f"Dentro de la guía la longitud de onda siempre es mayor que fuera ({l0_op:.4g} m)")

            fc10 = f_op * math.sqrt(1.0 - (l0_op / lg_TE10)**2)
            a = v / (2.0 * fc10)
            if fc_TM <= fc10:
                raise error("PHYSICAL_LIMIT", f"El primer TM (el 11) corta por encima del TE10, que aquí corta a {fc10:.4g} Hz")
            fc01 = math.sqrt(fc_TM**2 - fc10**2)
            b = v / (2.0 * fc01)

            f_test = num(entrada, "frecuencia_test_hz")
            modos_test = []
            if (2.0 * a * f_test / v) * (2.0 * b * f_test / v) > 10000:
                raise error("BAD_INPUT", "A «frecuencia_test_hz» se propagan miles de modos: es demasiado alta para esta guía")
            for m in range(0, int(2.0 * a * f_test / v) + 1):
                for n_idx in range(0, int(2.0 * b * f_test / v) + 1):
                    if m == 0 and n_idx == 0:
                        continue
                    fc_cand = (v / 2.0) * math.hypot(m / a, n_idx / b)
                    if fc_cand < f_test:
                        if m > 0 and n_idx > 0:
                            modos_test.append(f"TE{m}{n_idx}")
                            modos_test.append(f"TM{m}{n_idx}")
                        else:
                            modos_test.append(f"TE{m}{n_idx}")

            valores = {
                "subtipo": "inversion_dimensiones_fc_TM",
                "fc10_GHz": fc10 / 1.0e9,
                "fc01_GHz": fc01 / 1.0e9,
                "fc11_GHz": fc_TM / 1.0e9,
                "dimension_a_cm": a * 100.0,
                "dimension_b_cm": b * 100.0,
                "modos_a_frecuencia_test": sorted(list(set(modos_test))),
            }
            unidades = {
                "fc10_GHz": "GHz",
                "fc01_GHz": "GHz",
                "fc11_GHz": "GHz",
                "dimension_a_cm": "cm",
                "dimension_b_cm": "cm",
            }
            # de vuelta: esa guía da la longitud medida del TE10 y el corte medido del TM11
            sello = contraste("guies.inversion_fc_TM", f"a={a*100:.2f} cm, b={b*100:.2f} cm", (lg_TE10, 2.0 * math.pi / math.sqrt((2.0 * math.pi * f_op / v) ** 2 - (math.pi / a) ** 2)), (fc_TM, 0.5 * v * math.hypot(1.0 / a, 1.0 / b)), rel=1e-7)
            traza.add(
                kind="metodo",
                rule="guia_rectangular.inversion_fc_tm",
                label="Inversión Guía por fc_TM y lambda_g(TE10)",
                before=f"fc_TM={fc_TM/1e9} GHz, lg_TE10={lg_TE10*100} cm",
                after=f"a={a*100:.2f} cm, b={b*100:.2f} cm",
                why="Modo TM11 como primer modo TM y relación cuadrática pitagórica de frecuencias de corte.",
            )
            return {
                "valores": valores,
                "unidades": unidades,
                "sello": sello,
                "hipotesis": ("Paredes conductoras ideales", "Guía rectangular aire"),
            }

        # Modo directo general para guía rectangular
        a = num(entrada, "a_m", "a")
        b = num(entrada, "b_m", "b")
        if a < b:
            a, b = b, a

        tabla_modos = []
        m_max = max(3, int(2.0 * a * frecuencia / v) + 1)
        n_max_modo = max(3, int(2.0 * b * frecuencia / v) + 1)
        if m_max * n_max_modo > 10000:
            raise error("BAD_INPUT", "demasiados modos a esta frecuencia (> 10000)")
        for m in range(0, m_max + 1):
            for n_idx in range(0, n_max_modo + 1):
                if m == 0 and n_idx == 0:
                    continue
                fc_val = (v / 2.0) * math.hypot(m / a, n_idx / b)
                tabla_modos.append({
                    "modo": f"TE{m}{n_idx}",
                    "tipo": "TE",
                    "m": m,
                    "n": n_idx,
                    "fc_hz": fc_val,
                    "fc_GHz": fc_val / 1.0e9,
                    "propaga": fc_val < frecuencia,
                })
                if m >= 1 and n_idx >= 1:
                    tabla_modos.append({
                        "modo": f"TM{m}{n_idx}",
                        "tipo": "TM",
                        "m": m,
                        "n": n_idx,
                        "fc_hz": fc_val,
                        "fc_GHz": fc_val / 1.0e9,
                        "propaga": fc_val < frecuencia,
                    })

        tabla_modos.sort(key=lambda item: item["fc_hz"])
        modos_propagantes = [m for m in tabla_modos if m["propaga"]]

        fc10 = v / (2.0 * a)
        fc20 = v / a
        fc01 = v / (2.0 * b)
        fc_segundo = min(fc20, fc01)
        segundo_modo_nombre = "TE20" if fc20 < fc01 else "TE01"
        monomodo_BW = fc_segundo - fc10

        modo_solicitado = str(req(entrada, "modo_operacion")).upper()
        if not re.fullmatch(r"(TE|TM)\d\d", modo_solicitado):
            raise error("BAD_INPUT", f"modo_operacion debe ser TEmn o TMmn (p. ej. TE10): {modo_solicitado}")
        m_req = int(modo_solicitado[2])
        n_req = int(modo_solicitado[3])
        tipo_req = modo_solicitado[:2]
        if (m_req, n_req) == (0, 0) or (tipo_req == "TM" and (m_req == 0 or n_req == 0)):
            raise error("BAD_INPUT", f"modo_operacion no existe en guía rectangular: {modo_solicitado}")

        fc_req = (v / 2.0) * math.hypot(m_req / a, n_req / b)
        propaga_req = frecuencia > fc_req

        if propaga_req:
            factor_corte = math.sqrt(1.0 - (fc_req / frecuencia)**2)
            beta_req = (omega / v) * factor_corte
            lambda_g_req = (2.0 * math.pi) / beta_req
            vf_req = omega / beta_req
            vg_req = v * factor_corte

            if tipo_req == "TE":
                Z_req = eta / factor_corte
            else:
                Z_req = eta * factor_corte
        else:
            beta_req = 0.0
            lambda_g_req = float("inf")
            vf_req = 0.0
            vg_req = 0.0
            Z_req = 0.0

        # Forma del campo: kx = m·pi/a, ky = n·pi/b. En TE, Ex ~ ky·cos·sin y Ey ~ kx·sin·cos; en TM, al revés.
        # E0 es el pico de |E| transversal (la suma de cuadrados es bilineal en cos²: su máximo es el mayor de los dos).
        kx, ky = m_req * math.pi / a, n_req * math.pi / b
        kc2, mayor = kx * kx + ky * ky, max(kx, ky)
        ex, ey = (ky / mayor, kx / mayor) if tipo_req == "TE" else (kx / mayor, ky / mayor)
        seccion = a * b * (ex * ex * (1.0 if m_req == 0 else 0.5) + ey * ey * (1.0 if n_req == 0 else 0.5)) / 2.0   # integral de |E|²/E0²
        hay_fuente = any(entrada.get(k) is not None for k in ("E0_pico_V_m", "potencia_W", "potencia_transmesa_W"))
        # Sin campo ni potencia en el enunciado, los modos de dos índices se dan sin amplitudes
        con_campos = hay_fuente or 0 in (m_req, n_req)
        if not con_campos:
            E0_pico = potencia_W = 0.0
        elif "E0_pico_V_m" in entrada:
            E0_pico = float(entrada["E0_pico_V_m"])
            potencia_W = seccion * E0_pico**2 / (2.0 * Z_req) if Z_req > 0 else 0.0
        else:
            if not hay_fuente:
                raise falta("E0_pico_V_m", "potencia_W", "potencia_transmesa_W")
            potencia_W = num(entrada, "potencia_W", "potencia_transmesa_W")
            E0_pico = math.sqrt(2.0 * potencia_W * Z_req / seccion) if Z_req > 0 else 0.0

        Hx_amplitud = ey * E0_pico / Z_req if Z_req > 0 else 0.0
        Hy_amplitud = ex * E0_pico / Z_req if Z_req > 0 else 0.0
        # La componente a lo largo de la guía: H en los TE, E en los TM
        largo = E0_pico * kc2 / mayor
        Hz_amplitud = largo * v / (omega * eta) if tipo_req == "TE" else 0.0
        Ez_amplitud = largo / beta_req if tipo_req == "TM" and beta_req > 0 else 0.0

        # Segundo camino: P = v_g · (energía por metro). La energía eléctrica media iguala a la magnética; se toma
        # la que incluye la componente longitudinal.
        media_z = a * b * (1.0 if 0 in (m_req, n_req) else 0.5) / 2.0
        if tipo_req == "TE":
            energia_m = eta / (2.0 * v) * (seccion * (E0_pico / Z_req) ** 2 + media_z * Hz_amplitud**2) if Z_req > 0 else 0.0
        else:
            energia_m = (seccion * E0_pico**2 + media_z * Ez_amplitud**2) / (2.0 * eta * v)
        cuadra = not propaga_req or math.isclose(vg_req * energia_m, potencia_W, rel_tol=1e-9)

        valores = {
            "subtipo": "guia_rectangular_metalica",
            "dimension_a_m": a,
            "dimension_b_m": b,
            "dimension_a_cm": a * 100.0,
            "dimension_b_cm": b * 100.0,
            "frecuencia_GHz": frecuencia / 1.0e9,
            "margen_monomodo_GHz": [fc10 / 1.0e9, fc_segundo / 1.0e9],
            "ancho_banda_monomodo_GHz": monomodo_BW / 1.0e9,
            "segundo_modo": segundo_modo_nombre,
            "modo_analizado": modo_solicitado,
            "fc_modo_analizado_GHz": fc_req / 1.0e9,
            "propaga_modo": propaga_req,
            "beta_rad_m": beta_req,
            "lambda_g_m": lambda_g_req,
            "lambda_g_cm": lambda_g_req * 100.0,
            "velocidad_fase_m_s": vf_req,
            "velocidad_grupo_m_s": vg_req,
            "impedancia_modo_ohm": Z_req,
            "potencia_W": potencia_W,
            "potencia_mW": potencia_W * 1000.0,
            "E0_pico_V_m": E0_pico,
            "Hx_pico_A_m": Hx_amplitud,
            "Hy_pico_A_m": Hy_amplitud,
            "Hz_pico_A_m": Hz_amplitud,
            "Ez_pico_V_m": Ez_amplitud,
            "K_pared_vertical_A_m": max(Hz_amplitud, Hy_amplitud),
            "K_pared_horizontal_longitudinal_A_m": Hx_amplitud,
            "tabla_modos_corte": tabla_modos[:8],
            "modos_propagantes": [m["modo"] for m in modos_propagantes],
        }
        if not con_campos:
            for clave in ("potencia_W", "potencia_mW", "E0_pico_V_m", "Hx_pico_A_m", "Hy_pico_A_m", "Hz_pico_A_m",
                          "Ez_pico_V_m", "K_pared_vertical_A_m", "K_pared_horizontal_longitudinal_A_m"):
                del valores[clave]
        unidades = {
            "frecuencia_GHz": "GHz",
            "ancho_banda_monomodo_GHz": "GHz",
            "fc_modo_analizado_GHz": "GHz",
            "beta_rad_m": "rad/m",
            "lambda_g_cm": "cm",
            "velocidad_fase_m_s": "m/s",
            "velocidad_grupo_m_s": "m/s",
            "impedancia_modo_ohm": "Ω",
            "potencia_mW": "mW",
            "E0_pico_V_m": "V/m",
            "Hx_pico_A_m": "A/m",
            "Hy_pico_A_m": "A/m",
            "Hz_pico_A_m": "A/m",
            "Ez_pico_V_m": "V/m",
        }
        sello = Seal(VERIFIED if cuadra else DISCREPANT, "guies.rectangular_directe", f"{modo_solicitado}, fc={fc_req/1e9:.2f} GHz, Z={Z_req:.1f} Ω" + (f", P={potencia_W*1e3:.2f} mW" if con_campos else ""))
        traza.add(
            kind="metodo",
            rule="guia_rectangular.analisi_modes",
            label="Análisis de Guía de Ondas Rectangular Metálica",
            before=f"a={a*100} cm, b={b*100} cm, f={frecuencia/1e9} GHz, Modo={modo_solicitado}",
            after=f"fc={fc_req/1e9:.2f} GHz, lambda_g={lambda_g_req*100:.2f} cm, Z={Z_req:.1f} Ω",
            why="Condición de contorno de Dirichlet y Neumann en paredes metálicas y relación de dispersión.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Paredes conductoras ideales sin pérdidas ohmicas", "Régimen armónico estacionario"),
        }

    # -----------------------------------------------------------------------
    # SUBTIPO B: GUÍA DIELÉCTRICA PLANA (SLAB WAVEGUIDE)
    # -----------------------------------------------------------------------
    else:
        nf = num(entrada, "nf", "n2")
        ns = num(entrada, "ns", "n1")
        nc = num(entrada, "nc", "n3")
        d = num(entrada, "d_m", "d")

        modo_tipo = str(req(entrada, "polarizacion_modo")).upper()
        if modo_tipo not in ("TE", "TM"):
            raise error("BAD_INPUT", f"polarizacion_modo no soportado: {modo_tipo}")

        # Modo inverso B1: Sonda de campo mide atenuación exponencial a dos distancias L1, L2
        if "sonda_Ey1_V_m" in entrada and "sonda_Ey2_V_m" in entrada:
            Ey1 = float(entrada["sonda_Ey1_V_m"])
            Ey2 = float(entrada["sonda_Ey2_V_m"])
            L1 = num(entrada, "sonda_L1_m")
            L2 = num(entrada, "sonda_L2_m")

            if not (Ey1 > Ey2 > 0 and L2 > L1 >= 0):
                raise error("BAD_INPUT", "se requiere Ey1 > Ey2 > 0 y L2 > L1 >= 0 (decaimiento evanescente)")
            alpha_c = math.log(Ey1 / Ey2) / (L2 - L1)
            A_const = Ey1 * math.exp(alpha_c * (d / 2.0 + L1))

            ne = math.sqrt(nc**2 + (alpha_c / k0)**2)
            beta = ne * k0
            lambda_g = lambda0 / ne
            if alpha_c <= 0 or not max(nc, ns) < ne < nf:
                raise error("PHYSICAL_LIMIT", f"Esas medidas dan un índice efectivo de {ne:.4g}, y una onda guiada lo tiene entre {max(nc, ns):.4g} y {nf:.4g}")
            kc = k0 * math.sqrt(nf**2 - ne**2)

            E_interfaz = A_const * math.exp(-alpha_c * (d / 2.0))
            cos_val = math.cos(kc * (d / 2.0))
            B_const = E_interfaz / cos_val if abs(cos_val) > 1e-9 else 0.0

            valores = {
                "subtipo": "inversion_slab_sonda",
                "alpha_cubierta_Np_m": alpha_c,
                "constante_A_V_m": A_const,
                "indice_efectivo_ne": ne,
                "beta_rad_m": beta,
                "lambda_g_m": lambda_g,
                "lambda_g_cm": lambda_g * 100.0,
                "kc_nucleo_rad_m": kc,
                "constante_B_nucleo_V_m": B_const,
            }
            unidades = {
                "alpha_cubierta_Np_m": "Np/m",
                "constante_A_V_m": "V/m",
                "beta_rad_m": "rad/m",
                "lambda_g_cm": "cm",
                "kc_nucleo_rad_m": "rad/m",
                "constante_B_nucleo_V_m": "V/m",
            }
            # de vuelta: el campo en las dos sondas, y la ecuación de onda en la cubierta y en el núcleo
            sello = contraste("slab.inversion_sonda", f"ne={ne:.3f}, alpha={alpha_c:.2f} Np/m", *((e, A_const * math.exp(-alpha_c * (d / 2.0 + x))) for e, x in ((Ey1, L1), (Ey2, L2))), ((beta - alpha_c) * (beta + alpha_c), (nc * k0) ** 2, beta**2), (math.hypot(beta, kc), nf * k0))
            traza.add(
                kind="metodo",
                rule="slab_dielectric.inversion_sonda",
                label="Reconstrucción Inversa de Slab con Sonda Exponencial",
                before=f"Ey1={Ey1} V/m, Ey2={Ey2} V/m, L1={L1*100} cm, L2={L2*100} cm",
                after=f"alpha={alpha_c:.2f} Np/m, ne={ne:.3f}, B={B_const:.2f} V/m",
                why="Decaimiento evanescente transversal puro fuera del núcleo dieléctrico.",
            )
            return {
                "valores": valores,
                "unidades": unidades,
                "sello": sello,
                "hipotesis": ("Dieléctricos planos simétricos/asimétricos sin pérdidas", "Modo guiado estacionario"),
            }

        # Modo inverso B2: Medida de detector de potencia sobre apertura finita en cubierta
        if "detector_apertura" in entrada or "lambda_g_medida_m" in entrada:
            lg_med = num(entrada, "lambda_g_medida_m")
            ne = lambda0 / lg_med
            beta = ne * k0

            if not max(nc, ns) < ne < nf:
                raise error("PHYSICAL_LIMIT", f"Esa longitud de onda da un índice efectivo de {ne:.4g}, y una onda guiada lo tiene entre {max(nc, ns):.4g} y {nf:.4g}")
            alpha_c = k0 * math.sqrt(ne**2 - nc**2)
            alpha_s = k0 * math.sqrt(ne**2 - ns**2)
            kf = k0 * math.sqrt(nf**2 - ne**2)

            detector = req(entrada, "detector_apertura")
            x_min = num(detector, "x_min_m")
            x_max = num(detector, "x_max_m")
            y_min = num(detector, "y_min_m")
            y_max = num(detector, "y_max_m")
            E0_c = num(detector, "E0_cubierta_V_m")

            delta_y = y_max - y_min
            coef_Sz = (beta * (E0_c**2)) / (2.0 * omega * MU_0)
            int_x = (math.exp(-2.0 * alpha_c * x_min) - math.exp(-2.0 * alpha_c * x_max)) / (2.0 * alpha_c) if alpha_c > 0 else (x_max - x_min)
            P_captada = delta_y * coef_Sz * int_x

            valores = {
                "subtipo": "inversion_slab_detector",
                "indice_efectivo_ne": ne,
                "beta_rad_m": beta,
                "alpha_cubierta_Np_m": alpha_c,
                "alpha_sustrato_Np_m": alpha_s,
                "kf_nucleo_rad_m": kf,
                "potencia_captada_detector_W": P_captada,
                "potencia_captada_detector_mW": P_captada * 1000.0,
            }
            unidades = {
                "beta_rad_m": "rad/m",
                "alpha_cubierta_Np_m": "Np/m",
                "alpha_sustrato_Np_m": "Np/m",
                "kf_nucleo_rad_m": "rad/m",
                "potencia_captada_detector_mW": "mW",
            }
            # sumando la potencia por la ventana del detector; más allá de 20 distancias de apagado ya no llega nada
            fin = min(x_max, x_min + 20.0 / alpha_c)
            suma = delta_y * integral(lambda x: 0.5 * beta / (omega * MU_0) * (E0_c * math.exp(-alpha_c * x)) ** 2, x_min, fin)
            sello = contraste("slab.detector_potencia", f"ne={ne:.3f}, P_det={P_captada*1e3:.4f} mW", (P_captada, suma), ((beta - alpha_c) * (beta + alpha_c), (nc * k0) ** 2, beta**2), (math.hypot(beta, kf), nf * k0))
            traza.add(
                kind="metodo",
                rule="slab_dielectric.flujo_detector",
                label="Cálculo de Flujo de Potencia Evanescente Captado por Apertura",
                before=f"lambda_g={lg_med*100} cm, Area=[{x_min*100},{x_max*100}]x[{y_min*100},{y_max*100}] cm²",
                after=f"ne={ne:.3f}, Potencia captada={P_captada*1e3:.4f} mW",
                why="Integración de superficie del vector de Poynting evanescente longitudinal.",
            )
            return {
                "valores": valores,
                "unidades": unidades,
                "sello": sello,
                "hipotesis": ("Medios dieléctricos sin pérdidas", "Apertura en campo evanescente puro"),
            }

        # Modo directo: Búsqueda del índice efectivo ne mediante ecuación de resonancia transversal
        n_min, n_max = max(ns, nc), nf
        if min(ns, nc) <= 0 or d <= 0:
            raise error("BAD_INPUT", "se requiere ns > 0, nc > 0 y d > 0")
        if n_min >= n_max:
            raise error("PHYSICAL_LIMIT", "Para guiar la luz, el índice del núcleo tiene que ser mayor que los de los dos lados")

        def dispersion_residuo(n_eff: float, m_idx: int) -> float:
            k2x = k0 * math.sqrt(max(0.0, nf**2 - n_eff**2))
            al_s = k0 * math.sqrt(max(0.0, n_eff**2 - ns**2))
            al_c = k0 * math.sqrt(max(0.0, n_eff**2 - nc**2))

            if modo_tipo == "TE":
                phi_s = 2.0 * math.atan2(al_s, k2x)
                phi_c = 2.0 * math.atan2(al_c, k2x)
            else:
                phi_s = 2.0 * math.atan2((nf**2 * al_s), (ns**2 * k2x))
                phi_c = 2.0 * math.atan2((nf**2 * al_c), (nc**2 * k2x))

            return (2.0 * k2x * d) - phi_s - phi_c - (2.0 * m_idx * math.pi)

        modos_encontrados = []
        for m_idx in range(0, 2001):
            if dispersion_residuo(n_min, m_idx) > 0:  # residuo decreciente en ne y negativo en ne = nf
                low, high = n_min, n_max
                for _ in range(60):
                    mid = (low + high) / 2.0
                    r_mid = dispersion_residuo(mid, m_idx)
                    if r_mid * dispersion_residuo(low, m_idx) <= 0:
                        high = mid
                    else:
                        low = mid
                ne_sol = (low + high) / 2.0
                modos_encontrados.append({
                    "modo": f"{modo_tipo}{m_idx}",
                    "m": m_idx,
                    "ne": ne_sol,
                    "beta_rad_m": ne_sol * k0,
                    "lambda_g_m": lambda0 / ne_sol,
                    "k2x_rad_m": k0 * math.sqrt(nf**2 - ne_sol**2),
                    "alpha_s_rad_m": k0 * math.sqrt(ne_sol**2 - ns**2),
                    "alpha_c_rad_m": k0 * math.sqrt(ne_sol**2 - nc**2),
                })
            else:
                break
        if len(modos_encontrados) > 2000:
            raise error("BAD_INPUT", "la lámina guía más de 2000 modos: fuera del alcance (óptica de rayos)")

        if "ne_manual" in entrada:
            ne_calc = float(entrada["ne_manual"])
            k2x_calc = k0 * math.sqrt(max(0.0, nf**2 - ne_calc**2))
            alpha_s_calc = k0 * math.sqrt(max(0.0, ne_calc**2 - ns**2))
            alpha_c_calc = k0 * math.sqrt(max(0.0, ne_calc**2 - nc**2))
        elif modos_encontrados:
            ne_calc = modos_encontrados[0]["ne"]
            k2x_calc = modos_encontrados[0]["k2x_rad_m"]
            alpha_s_calc = modos_encontrados[0]["alpha_s_rad_m"]
            alpha_c_calc = modos_encontrados[0]["alpha_c_rad_m"]
        else:
            raise error("PHYSICAL_LIMIT", "la guía no tiene modos guiados a esta frecuencia (o da ne_manual)")

        valores = {
            "subtipo": "slab_dielectrico_planar",
            "nf_core": nf,
            "ns_sustrato": ns,
            "nc_cubierta": nc,
            "espesor_d_m": d,
            "frecuencia_hz": frecuencia,
            "longitud_onda_vacio_m": lambda0,
            "polarizacion_modo": modo_tipo,
            "modos_guiados": modos_encontrados,
            "num_modos_guiados": len(modos_encontrados),
            "modo_fundamental_ne": ne_calc,
            "modo_fundamental_beta_rad_m": ne_calc * k0,
            "modo_fundamental_lambda_g_m": lambda0 / ne_calc,
            "k2x_core_rad_m": k2x_calc,
            "alpha_sustrato_Np_m": alpha_s_calc,
            "alpha_cubierta_Np_m": alpha_c_calc,
        }
        unidades = {
            "espesor_d_m": "m",
            "frecuencia_hz": "Hz",
            "longitud_onda_vacio_m": "m",
            "modo_fundamental_beta_rad_m": "rad/m",
            "modo_fundamental_lambda_g_m": "m",
            "k2x_core_rad_m": "rad/m",
            "alpha_sustrato_Np_m": "Np/m",
            "alpha_cubierta_Np_m": "Np/m",
        }
        # Otra forma de la misma condición, sin arcotangentes: la matriz de la lámina se anula en cada modo.
        # Y la cuenta de modos sale aparte, del grosor y los índices.
        detalle = f"{modo_tipo}, ne={ne_calc:.4f}, {len(modos_encontrados)} modos guiados"
        peso_s, peso_c = (1.0, 1.0) if modo_tipo == "TE" else ((nf / ns) ** 2, (nf / nc) ** 2)

        def _anula(kf: float, als: float, alc: float) -> tuple[float, float, float]:
            als, alc = peso_s * als, peso_c * alc
            return math.sin(kf * d) * (kf * kf - als * alc) - math.cos(kf * d) * kf * (als + alc), 0.0, math.hypot(kf, als) * math.hypot(kf, alc)

        grueso = k0 * d * math.sqrt(nf**2 - n_min**2)
        peso, baja = (peso_c, nc) if ns >= nc else (peso_s, ns)
        caben = math.floor((grueso - math.atan(peso * math.sqrt((n_min**2 - baja**2) / (nf**2 - n_min**2)))) / math.pi) + 1
        if "ne_manual" in entrada:
            detalle += "; se comprueba la lista de modos: el índice efectivo es el que has escrito, no uno calculado"
        if modos_encontrados:
            sello = contraste("slab.directo", detalle, *(_anula(x["k2x_rad_m"], x["alpha_s_rad_m"], x["alpha_c_rad_m"]) for x in modos_encontrados), (len(modos_encontrados), caben), rel=1e-7)
        else:
            sello = Seal(NUMERIC_ONLY, "slab.directo", detalle)
        traza.add(
            kind="metodo",
            rule="slab_dielectric.resonancia_transversal",
            label="Resonancia Transversal en Guía Dieléctrica Slab",
            before=f"nf={nf}, ns={ns}, nc={nc}, d={d*1e6:.2f} um, lambda0={lambda0*1e9:.1f} nm",
            after=f"ne={ne_calc:.4f}, Modos guiados={len(modos_encontrados)}",
            why="Condición de resonancia transversal de fase de ida y vuelta con saltos de reflexión total interna.",
        )
        return {
            "valores": valores,
            "unidades": unidades,
            "sello": sello,
            "hipotesis": ("Estructura planar infinita en y y z", "Medios dieléctricos no magnéticos sin pérdidas"),
        }


# --- Movida a este modulo por dominio (2026-12-13): incidencia_normal_dielectric_reflexio_transmissio desde ones_electromagnetiques_pulsades ---
def incidencia_normal_dielectric_reflexio_transmissio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Incidencia normal en frontera plana entre dos dieléctricos, coeficientes Fresnel y retardos."""
    n1 = num(entrada, "n1")
    n2 = num(entrada, "n2")
    pulso = entrada.get("pulso")
    if pulso is not None:
        # amplitud de pico a partir de la energía de un pulso con envolvente de campo sech
        t_fwhm, energia = num(pulso, "T_fwhm_s"), num(pulso, "energia_J")
        d_haz = num(pulso, "diametro_haz_m")
        if min(t_fwhm, energia, d_haz) <= 0 or str(req(pulso, "perfil_campo")).lower() != "sech" or n1 <= 0:
            raise error("BAD_INPUT", "pulso: perfil_campo «sech» y T_fwhm_s, energia_J, diametro_haz_m positivos")
        t0 = t_fwhm / 2.62      # convenio del curso: FWHM = 2,62·T para sech(t/T)
        area = math.pi * (d_haz / 2.0) ** 2
        e_inc_pic = math.sqrt(energia * (ETA_0 / n1) / (area * 2.0 * t0))
    else:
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
    # y continuidad: E y H son iguales a los dos lados de la frontera
    sello = contraste("fresnel.energy_conservation", f"R+T={reflectancia_r+transmitancia_t:.4f}", (reflectancia_r + transmitancia_t, 1.0), (1.0 + rho, tau), (n1 * (1.0 - rho), n2 * tau))

    traza.add(
        kind="metodo",
        rule="optica_fisica.fresnel_normal",
        label="Incidencia normal en interfaz dieléctrica",
        before=f"n1={n1}, n2={n2}, E_inc={e_inc_pic} V/m",
        after=f"rho={rho:.4f}, tau={tau:.4f}, R={reflectancia_r:.4f}, T={transmitancia_t:.4f}, dt_eco={retard_eco_s*1e9:.3f} ns",
        why="Condiciones de contorno de Maxwell para componentes tangenciales continuas de E y H.",
    )

    extra: dict[str, float] = {}
    unidades_extra: dict[str, str] = {}
    if pulso is not None:
        extra.update(T0_s=t0, E_inc_pic_V_m=e_inc_pic)
        unidades_extra.update(T0_s="s", E_inc_pic_V_m="V/m")
        if pulso.get("diametro_sensor_m") is not None:
            d_s = num(pulso, "diametro_sensor_m")
            if not 0 < d_s <= d_haz:
                raise error("BAD_INPUT", "el sensor debe ser positivo y no mayor que el haz")
            extra["energia_sensor_J"] = transmitancia_t * energia * (d_s / d_haz) ** 2
            unidades_extra["energia_sensor_J"] = "J"

    return {
        "valores": {
            **extra,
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
            **unidades_extra,
            "E_ref_pic_V_m": "V/m",
            "E_tra_pic_V_m": "V/m",
            "v1_m_s": "m/s",
            "v2_m_s": "m/s",
            "retard_eco_s": "s",
        },
        "sello": sello,
        "hipotesis": (("medios_dielectricos_sin_perdidas_no_magneticos", "cumplida"),),
    }


# --- Movida a este modulo por dominio (2026-12-13): multiples_reflexions_slab_dielectric desde ones_electromagnetiques_pulsades ---
def multiples_reflexions_slab_dielectric(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tren de pulsos por múltiples reflexiones internas en una lámina dieléctrica de grosor d."""
    n0 = num(entrada, "n0")
    n1 = num(entrada, "n1")
    d_m = num(entrada, "grosor_d_m")
    l_antenas_m = num(entrada, "distancia_antenas_m")
    e_in = num(entrada, "E_in_V")

    if l_antenas_m < d_m:
        raise error("BAD_INPUT", "La lámina no cabe entre las antenas: «distancia_antenas_m» tiene que ser al menos «grosor_d_m»")
    if d_m <= 0 or n1 <= 0 or n0 <= 0:
        raise error("BAD_INPUT", "Grosor e índices deben ser positivos")
    if l_antenas_m < d_m:
        raise error("BAD_INPUT", "la distancia entre antenas no puede ser menor que el grosor")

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

    # Segundo camino: sumando todos los ecos, que son infinitos, la energía que sale por los dos lados es la que
    # entra; y sus amplitudes se cancelan en la reflexión y dan la entrante en la transmisión (lámina invisible a f = 0)
    suma_e, suma_a = 1.0 / (1.0 - rho_10**4), 1.0 / (1.0 - rho_10**2)
    sello = contraste("dielectric_slab.multiple_reflections", f"E_t1={e_t1:.4f} V", (e_r1**2 + (e_r2**2 + e_t1**2) * suma_e, e_in**2), (e_r1 + e_r2 * suma_a, 0.0, e_in), (e_t1 * suma_a, e_in), (e_t2**2, e_t1 * e_t3), (e_r3**2, e_r2 * e_r4))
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


# --- Movida a este modulo por dominio (2026-12-13): calculadora_medis_estratificats_slabs desde ones_electromagnetiques_motor ---
def calculadora_medis_estratificats_slabs(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para reflexión y transmisión en interfaces dieléctricas y láminas estratificadas (slabs)."""
    c_light = num(entrada, "c")
    if c_light <= 0:
        raise error("BAD_INPUT", "c debe ser positiva")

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


# --- Movida a este modulo por dominio (2026-12-13): ona_plana_condicions_contorn_fase_i_polaritzacio desde ones_electromagnetiques_cw ---
def ona_plana_condicions_contorn_fase_i_polaritzacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Coeficiente complejo A de E = E0·(A·campo_por_A + campo_fijo)·e^{-jk·r}.

    |A| sale de la potencia media y su fase de anular el campo instantáneo en
    («contorno_posicion_m», «contorno_omega_t_rad»). Esa condición admite dos signos:
    se devuelven ambos y se toma como A el de parte imaginaria positiva (o real positiva).
    """
    n = num(entrada, "n")
    f = num(entrada, "frecuencia")
    E0 = num(entrada, "E0")
    Pav = num(entrada, "potencia_media")
    c_light = num(entrada, "c")
    if c_light <= 0:
        raise error("BAD_INPUT", "c debe ser positiva")
    a, B = fasor3(entrada, "campo_por_A"), fasor3(entrada, "campo_fijo")
    direccion = real3(entrada, "direccion_propagacion")
    r = real3(entrada, "contorno_posicion_m")
    wt = num(entrada, "contorno_omega_t_rad")
    if min(n, f, E0, Pav, c_light) <= 0 or modulo(direccion) == 0 or modulo(a) == 0:
        raise error("BAD_INPUT", "n, frecuencia, E0, potencia y c positivas; dirección y campo_por_A no nulos")
    u_k = [x / modulo(direccion) for x in direccion]
    tol = 1e-9 * max(modulo(a), modulo(B), 1.0)
    if any(abs(x.imag) > tol for x in a) or abs(punto(a, B)) > tol:
        raise error("BAD_INPUT", "campo_por_A debe ser real y ortogonal a campo_fijo")
    if abs(punto(u_k, a)) > tol or abs(punto(u_k, B)) > tol:
        raise error("BAD_INPUT", "el campo no es transversal a la dirección de propagación")

    eta = ETA_0 / n
    k_mod = 2.0 * math.pi * f * n / c_light
    mod_A_sq = (2.0 * eta * Pav / E0**2 - modulo(B) ** 2) / modulo(a) ** 2
    if mod_A_sq < -1e-9:
        raise error("BAD_INPUT", "potencia media incompatible con E0: |A|² saldría negativo")
    mod_A = math.sqrt(max(mod_A_sq, 0.0))

    fase = cmath.exp(1j * (wt - k_mod * punto(u_k, r)))
    for ai, bi in zip(a, B):
        if abs((bi * fase).real) > tol:
            raise error("PHYSICAL_LIMIT", "ningún A anula el campo en la condición dada")
    # Re(A·e^{jφ}) = 0  ->  A = ±j|A|e^{-jφ}
    cand = 1j * mod_A / fase
    cand = complex(0.0 if abs(cand.real) < 1e-9 * max(mod_A, 1.0) else cand.real,
                   0.0 if abs(cand.imag) < 1e-9 * max(mod_A, 1.0) else cand.imag)
    A = cand if (cand.imag, cand.real) > (0.0, 0.0) else -cand

    E = [E0 * (A * ai + bi) for ai, bi in zip(a, B)]
    H = [x / eta for x in cruz(u_k, E)]
    cumple = (max(abs((x * fase).real) for x in E) <= 1e-9 * modulo(E)
              and math.isclose(poynting_medio(u_k, E, eta), Pav, rel_tol=1e-9))
    sello = Seal(NUMERIC_ONLY if cumple else DISCREPANT, "polaritzacio.condicio_contorn",
                 f"A={A}; el signo no lo fija la condición dada")
    traza.add(
        kind="metodo",
        rule="polaritzacio.condicions_fase",
        label="Deducción de A mediante potencia y condición de contorno temporal",
        before=f"E0={E0:.2f} V/m, Pav={Pav:.2f} W/m2, E_inst(r={r}, ωt={wt:.4g})=0",
        after=f"|k|={k_mod:.4f} rad/m, A=±({A}), mod_A={mod_A:.4f}",
        why="<S> = |E|²/2η da |A|; anular Re(E·e^{jφ}) fija la fase salvo el signo.",
    )
    valores = {"k_modulo_rad_m": k_mod, "alpha_rad_m": k_mod / modulo(direccion),
               "modulo_A": mod_A, "A_re": A.real, "A_im": A.imag,
               "A_alternativa_re": -A.real + 0.0, "A_alternativa_im": -A.imag + 0.0}
    for eje, h in zip("xyz", H):
        valores[f"H{eje}_re"], valores[f"H{eje}_im"] = h.real + 0.0, h.imag + 0.0
    return {
        "valores": valores,
        "unidades": {"alpha_rad_m": "rad/m", "k_modulo_rad_m": "rad/m",
                     **{c: "1" for c in ("modulo_A", "A_re", "A_im", "A_alternativa_re", "A_alternativa_im")},
                     **{f"H{e}_{p}": "A/m" for e in "xyz" for p in ("re", "im")}},
        "sello": sello,
        "hipotesis": (("signo_de_A_por_convenio", "asumida"),),
    }


def condiciones_contorno_em_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Condiciones de contorno EM generales en una interfaz (PHY-MAX-002).

    Fasores E, H, D, B a ambos lados de una interfaz con normal unitaria
    n (del medio 1 al 2) y densidades superficiales suministradas
    (corriente K en A/m y carga sigma_s en C/m2). Se verifican las cuatro
    condiciones: n x (E2-E1) = 0, n x (H2-H1) = K, n·(D2-D1) = sigma_s y
    n·(B2-B1) = 0, reportando los residuos (magnitudes complejas) con
    tolerancia relativa 1e-9 por condicion (escala de cada campo). Sin
    ley constitutiva: los ocho campos son entrada declarada.
    """
    def _fasor3(clave):
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) != 3:
            raise error("BAD_INPUT", f"'{clave}' debe ser una lista de 3 parejas [re, im]")
        try:
            return tuple(complex(float(v[0]), float(v[1])) for v in crudo)
        except (TypeError, ValueError, IndexError):
            raise error("BAD_INPUT", f"'{clave}' debe contener parejas numericas [re, im]") from None
    def _fasor1(clave):
        crudo = req(entrada, clave)
        try:
            return complex(float(crudo[0]), float(crudo[1]))
        except (TypeError, ValueError, IndexError):
            raise error("BAD_INPUT", f"'{clave}' debe ser una pareja [re, im]") from None
    normal_raw = req(entrada, "normal")
    e1, h1, d1, b1 = _fasor3("E1"), _fasor3("H1"), _fasor3("D1"), _fasor3("B1")
    e2, h2, d2, b2 = _fasor3("E2"), _fasor3("H2"), _fasor3("D2"), _fasor3("B2")
    k_sup = _fasor3("corriente_superficial_A_m")
    sigma_s = _fasor1("carga_superficial_C_m2")
    try:
        normal = (float(normal_raw[0]), float(normal_raw[1]), float(normal_raw[2]))
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "'normal' debe ser una terna numerica") from None
    n_norma = math.sqrt(sum(c * c for c in normal))
    if abs(n_norma - 1.0) > 1e-6:
        raise error("BAD_INPUT", f"'normal' debe ser unitaria (|n|={n_norma:g}, tol. 1e-6)")
    def _cruz(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    def _punto(a, b):
        return sum(a[k] * b[k] for k in range(3))
    def _resta(a, b):
        return tuple(a[k] - b[k] for k in range(3))
    res_e_vec = _cruz(normal, _resta(e2, e1))
    res_h_vec = tuple(v - k_sup[k] for k, v in enumerate(_cruz(normal, _resta(h2, h1))))
    res_d = _punto(normal, _resta(d2, d1)) - sigma_s
    res_b = _punto(normal, _resta(b2, b1))
    def _mag(vec):
        return math.sqrt(sum(abs(v) ** 2 for v in vec))
    res_mag_e = _mag(res_e_vec)
    res_mag_h = _mag(res_h_vec)
    esc_e = max([abs(v) for v in e1 + e2] + [1e-300])
    esc_h = max([abs(v) for v in h1 + h2 + k_sup] + [1e-300])
    esc_d = max([abs(v) for v in d1 + d2] + [abs(sigma_s), 1e-300])
    esc_b = max([abs(v) for v in b1 + b2] + [1e-300])
    cumple = (res_mag_e <= 1e-9 * esc_e and res_mag_h <= 1e-9 * esc_h
              and abs(res_d) <= 1e-9 * esc_d and abs(res_b) <= 1e-9 * esc_b)
    traza.add(
        kind="metodo", rule="em_general.condiciones_contorno",
        label="Condiciones de contorno EM generales (interfaz)",
        before=f"normal={normal}, 4 condiciones con K y sigma_s suministrados",
        after=f"|resE|={res_mag_e:.6g}, |resH|={res_mag_h:.6g}, |resD|={abs(res_d):.6g}, |resB|={abs(res_b):.6g}",
        why="Las cuatro condiciones de contorno con residuos reportados; sello: cierre a tol. rel. 1e-9 por condicion.",
    )
    return {
        "valores": {
            "residuo_E_tangencial_V_m": res_mag_e,
            "residuo_H_tangencial_A_m": res_mag_h,
            "residuo_D_normal_C_m2": abs(res_d),
            "residuo_B_normal_T": abs(res_b),
            "cumple_condiciones": 1.0 if cumple else 0.0,
        },
        "unidades": {
            "residuo_E_tangencial_V_m": "V/m",
            "residuo_H_tangencial_A_m": "A/m",
            "residuo_D_normal_C_m2": "C/m2",
            "residuo_B_normal_T": "T",
            "cumple_condiciones": "1",
        },
        "sello": Seal(VERIFIED if cumple else DISCREPANT, "cuatro_condiciones_tol_1e-9", f"resE={res_mag_e:.6g} V/m, resH={res_mag_h:.6g} A/m, resD={abs(res_d):.6g} C/m2, resB={abs(res_b):.6g} T"),
        "hipotesis": (
            ("campos_fasoriales_suministrados", "cumplida"),
            ("convencion_normal_del_medio1_al_2", "asumida"),
        ),
    }
