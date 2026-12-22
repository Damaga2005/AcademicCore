# SPDX-License-Identifier: MIT
"""Comprobaciones independientes: ondas electromagnéticas, medios, guías, óptica y varios."""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.physics.comprobaciones_base import (
    C, EPS0, MU0, PI, _cte, cerca, nulo, punto, simpson,
)

ETA0 = math.sqrt(MU0 / EPS0)


def _frecuencia(e):
    return float(e["frecuencia_hz"] if "frecuencia_hz" in e else e["frecuencia"])


def _alias(e, a, b):
    return float(e[a] if a in e else e[b])


def _opcional(e, clave, omision=1.0):
    return float(e[clave]) if clave in e else omision


def _z(d):
    return complex(d["re"], d["im"])


def incidencia_dielectrica(e, v):
    n1, n2 = v["n1"], v["n2"]
    ci = math.cos(math.radians(v["angulo_incidencia_deg"]))
    si = math.sin(math.radians(v["angulo_incidencia_deg"]))
    if ci <= 1e-9:
        return False
    ct = cmath.sqrt(1 - (n1 * si / n2) ** 2)
    flujo = (n2 * ct).real / (n1 * ci)
    return all(cerca(abs(_z(v[f"rho_{m}"])) ** 2 + flujo * abs(_z(v[f"tau_{m}"])) ** 2, 1.0, 1e-7)
               for m in ("TE", "TM"))


def inversion_conductor(e, v):
    eta1 = ETA0 / float(e["n1"])
    k1 = float(e["n1"]) * 2 * PI * _frecuencia(e) / float(e["c"])
    e0 = v["amplitud_incidente_E0i_V_m"]
    return (cerca(math.hypot(v["k_1x_rad_m"], v["k_1z_rad_m"]), k1, 1e-7)
            and cerca(v["densidad_potencia_incidente_W_m2"] * 2 * eta1, e0 * e0, 2e-3)
            and cerca(v["distancia_minima_maximo_m"] * 2 * v["k_1z_rad_m"], PI))


def evanescente(e, v):
    z, ratio = float(e["distancia_z_m"]), float(e["ratio_potencia_evanescente"])
    k0 = 2 * PI * _frecuencia(e) / float(e["c"])
    a = v["alpha2_atenuacion_Np_m"]
    s = v["sin_theta_i"]
    return cerca(math.exp(-2 * a * z), ratio) and (
        s >= 1.0 or cerca(k0 * math.sqrt((float(e["n1"]) * s) ** 2 - float(e["n2"]) ** 2), a, 1e-7))


def conductor_directo(e, v):
    n1 = float(e["n1"])
    k1 = n1 * 2 * PI * _frecuencia(e) / float(e["c"])
    return (cerca(math.hypot(v["k1x_rad_m"], v["k1z_rad_m"]), k1, 1e-7)
            and cerca(v["distancia_entre_nulos_m"] * v["k1z_rad_m"], PI))


def guia_directa(e, v):
    velocidad = float(e["c"]) / math.sqrt(float(e["epsilon_r"]) * float(e["mu_r"]))
    a = v["dimension_a_m"]
    ok = cerca(v["margen_monomodo_GHz"][0] * 1e9 * 2 * a, velocidad, 1e-7)
    if v["propaga_modo"]:
        f, fc = v["frecuencia_GHz"], v["fc_modo_analizado_GHz"]
        ok = ok and cerca(v["velocidad_fase_m_s"] * v["velocidad_grupo_m_s"], velocidad**2, 1e-7)
        ok = ok and cerca(math.hypot(v["beta_rad_m"], 2 * PI * fc * 1e9 / velocidad),
                          2 * PI * f * 1e9 / velocidad, 1e-7)
    return ok


def guia_dos_lambdas(e, v):
    c = float(e["c"])
    f = _frecuencia(e)
    l0 = c / f
    return all(cerca((v[f"fc{m}_hz"] / f) ** 2 + (l0 / float(e[f"lambda_g{m}_m"])) ** 2, 1.0, 1e-7)
               for m in "AB")


def guia_fc_tm(e, v):
    velocidad = float(e["c"]) / math.sqrt(_opcional(e, "epsilon_r") * _opcional(e, "mu_r"))
    a, b = v["dimension_a_cm"] / 100, v["dimension_b_cm"] / 100
    fc11 = velocidad / 2 * math.hypot(1 / a, 1 / b)
    return cerca(fc11, float(e["fc_TM_min_hz"]), 1e-7)


def slab_sonda(e, v):
    d = float(e["d_m"])
    a, alfa = v["constante_A_V_m"], v["alpha_cubierta_Np_m"]
    return all(cerca(a * math.exp(-alfa * (d / 2 + float(e[f"sonda_L{i}_m"]))),
                     float(e[f"sonda_Ey{i}_V_m"]), 1e-7) for i in (1, 2))


def slab_modos(e, v):
    """Cada modo cumple la dispersión de la lámina y no falta ninguno de los que predice el corte."""
    nf, ns, nc, d = v["nf_core"], v["ns_sustrato"], v["nc_cubierta"], v["espesor_d_m"]
    tm = v["polarizacion_modo"] == "TM"
    k0 = 2 * PI / v["longitud_onda_vacio_m"]
    for modo in v["modos_guiados"]:
        kx, beta = modo["k2x_rad_m"], modo["beta_rad_m"]
        a_s, a_c = modo["alpha_s_rad_m"], modo["alpha_c_rad_m"]
        fase = (math.atan((nf / ns) ** 2 * a_s / kx if tm else a_s / kx)
                + math.atan((nf / nc) ** 2 * a_c / kx if tm else a_c / kx))
        if not (cerca(kx * d, fase + modo["m"] * PI, 1e-6)
                and cerca(math.hypot(kx, beta), nf * k0, 1e-7)):
            return False
    alto, bajo = max(ns, nc), min(ns, nc)
    if nf <= alto:
        return not v["modos_guiados"]
    razon = (nf / bajo) ** 2 if tm else 1.0
    corte = math.atan(razon * math.sqrt((alto**2 - bajo**2) / (nf**2 - alto**2)))
    frecuencia_normalizada = k0 * d * math.sqrt(nf**2 - alto**2)
    esperados = max(0, math.floor((frecuencia_normalizada - corte) / PI) + 1) if frecuencia_normalizada > corte else 0
    return len(v["modos_guiados"]) == esperados


def slab_detector(e, v):
    f = _frecuencia(e)
    beta, alfa = v["beta_rad_m"], v["alpha_cubierta_Np_m"]
    det = e["detector_apertura"] if "detector_apertura" in e else e
    e0 = float(det["E0_cubierta_V_m"])
    integral = simpson(lambda x: math.exp(-2 * alfa * x), float(det["x_min_m"]), float(det["x_max_m"]), 512)
    potencia = beta * e0 * e0 / (2 * 2 * PI * f * MU0) * integral * (float(det["y_max_m"]) - float(det["y_min_m"]))
    return cerca(v["potencia_captada_detector_W"], potencia, 1e-6)


def slab_multiple(e, v):
    r, e_in = v["rho_10"], float(e["E_in_V"])
    eco_r, eco_t = v["ecos_reflexio_CH1_V"], v["ecos_transmissio_CH2_V"]
    total_r = eco_r[0] + eco_r[1] / (1 - r * r)
    total_t = eco_t[0] / (1 - r * r)
    return nulo(total_r, e_in) and cerca(total_t, e_in)


def semiespacio_perdidas(e, v):
    eta = _z(v["impedancia_intrinseca_ohm"])
    rho = _z(v["coeficiente_reflexion_rho"])
    tau = _z(v["coeficiente_transmision_tau"])
    n1, mu_r = _opcional(e, "n1"), _opcional(e, "mu_r")
    eta_vacio = eta * _z(v["n_tilde"]) / mu_r  # debe ser real: la impedancia del vacío
    if not (376.5 < eta_vacio.real < 377.1 and abs(eta_vacio.imag) < 1e-9):
        return False
    eta1 = eta_vacio.real / n1
    # continuidad tangencial: E (1+rho = tau) y H ((1-rho)/eta1 = tau/eta)
    return (abs(1 + rho - tau) <= 1e-9
            and abs((1 - rho) / eta1 - tau / eta) <= 1e-9 * abs(tau / eta))


def inversion_db(e, v):
    delta = v["skin_depth_delta_m"]
    grosor = abs(float(e["grosor_grueso_m"]) - float(e["grosor_fino_m"]))
    f = _frecuencia(e)
    mu = float(e["mu_r"]) * MU0
    return (cerca(20 * math.log10(math.exp(grosor / delta)), float(e["delta_atenuacion_dB"]), 1e-7)
            and cerca(1 / math.sqrt(PI * f * mu * v["conductividad_g_S_m"]), delta, 1e-7))


def avalancha(e, v):
    n = v["n_nieve"] * complex(1.0, -v["tan_delta_nieve"] / 2)
    rho = abs((1 - n) / (1 + n))
    roe = float(e["roe_nieve"])
    return cerca(rho, (roe - 1) / (roe + 1), 1e-6)


def muro(e, v):
    n = complex(v["n_r"], -v["n_i"])
    alfa, d = v["alpha_atenuacion_Np_m"], float(e["grosor_muro_m"])
    e0 = float(e["E0_incidente_V_m"])
    rho = (1 - n) / (1 + n)
    paso = abs(1 - rho * rho)  # tau01·tau10 = 1 − rho01²
    ok = (cerca(alfa * float(e["c"]), 2 * PI * _frecuencia(e) * v["n_i"], 1e-7)
          and cerca(v["amplitud_transmitida_V_m"], e0 * paso * math.exp(-alfa * d), 1e-7))
    if "sensibilidad_Emin_V_m" in e:
        ok = ok and cerca(e0 * paso * math.exp(-alfa * v["grosor_maximo_m"]),
                          float(e["sensibilidad_Emin_V_m"]), 1e-7)
    return ok


def plana_relaciones(e, v):
    return (cerca(v["B0_T"] * C, v["E0_V_m"]) and cerca(v["longitud_ona_m"] * v["frequencia_Hz"], C)
            and cerca(v["k_rad_m"] * C, v["omega_rad_s"]))


def poynting(e, v):
    medio = sum(v["E0_V_m"] * v["B0_T"] * math.cos(2 * PI * k / 8) ** 2 for k in range(8)) / 8 / MU0
    u = v["densitat_electrica_J_m3"] + v["densitat_magnetica_J_m3"]
    return (cerca(v["intensitat_W_m2"], medio, 1e-6) and cerca(u * C, v["intensitat_W_m2"], 1e-6)
            and cerca(u, v["densitat_energia_mitjana_J_m3"], 1e-6))


def retardos(e, v):
    u = v["u_p"]
    ref = e["sensores_posiciones"][0]
    velocidad = float(e["c"]) / _opcional(e, "n")
    for pos, t in zip(e["sensores_posiciones"], v["retardos_relativos_s"]):
        camino = punto([a - b for a, b in zip(pos, ref)], u)
        if not cerca(camino, velocidad * t, 1e-9, 1e-12):
            return False
    return cerca(punto(u, u), 1.0)


def laser(e, v):
    a, f, t = v["acceleracio_m_s2"], v["forca_fotonica_N"], v["temps_arribada_s"]
    masa, dist = float(e["massa_kg"]), float(e["distancia_m"])
    factor = f * C / float(e["potencia_W"])
    return (cerca(masa * a, f) and cerca(0.5 * a * t * t, dist) and 1 - 1e-9 <= factor <= 2 + 1e-9)


def presion_radiacion(e, v):
    i, p, u = v["intensitat_W_m2"], v["pressio_radiacio_Pa"], v["densitat_energia_J_m3"]
    ok = cerca(u * C, i) and 1 - 1e-9 <= p * C / i <= 2 + 1e-9
    if "potencia_emisor_W" in e:
        ok = ok and cerca(i * 4 * PI * float(e["distancia_m"]) ** 2, float(e["potencia_emisor_W"]))
    return ok


def antena(e, v):
    b, area = v["B_rms_T"], v["area_espira_m2"]
    f = float(e["frequencia_Hz"])
    w = 2 * PI * f
    h = 1e-7 / f
    derivada = [area * math.sqrt(2) * b * (math.cos(w * (t + h)) - math.cos(w * (t - h))) / (2 * h)
                for t in (k / (8 * f) for k in range(8))]
    rms = math.sqrt(sum(x * x for x in derivada) / 8)
    return cerca(v["fem_rms_V"], rms, 1e-6) and cerca(b * C, float(e["E_rms"]))


def patron_dipolo(e, v):
    th = math.radians(float(e["theta_deg"]))
    imax, r = float(e["I_max_1m"]), float(e["distancia_m"])
    return cerca(v["intensitat_W_m2"] * r * r, imax * (1 - math.cos(th) ** 2), 1e-9, 1e-15 * abs(imax))


def operadores_maxwell(e, v):
    return bool(v["flux_teorema_gauss_verificat"]) and bool(v["stokes_verificat"])


def dioptrio(e, v):
    n1, n2 = float(e["n1"]), float(e["n2"])
    r, s = float(e["radio_curvatura_R_m"]), float(e["posicion_objeto_s_m"])
    sp = v["posicion_imagen_s_prima_m"]
    h = 1e-3
    return cerca(n1 * (h / r - h / s), n2 * (h / r - h / sp), 1e-9, 1e-15)


def pelicula(e, v):
    lam = _alias(e, "longitud_onda_m", "lambda_m")
    fase = 4 * PI * float(e["n_pelicula"]) * v["grosor_minimo_m"] / lam
    esperado = -1.0 if "antirreflect" in v["tipo_recubrimiento"] else 1.0
    n0, ns = _alias(e, "n_medio_exterior", "n_aire"), float(e["n_substrato"])
    return cerca(math.cos(fase), esperado) and cerca(v["n_pelicula_optimo"] ** 2, n0 * ns)


def rendija(e, v):
    lam, a = float(e["longitud_onda_m"]), float(e["ancho_rendija_a_m"])
    ok = cerca(v["angulo_primer_minimo_rad"] * a, lam)
    if "intensidad_eval_W_m2" in v:
        th = math.radians(float(e["angulo_eval_deg"]))
        k = 2 * PI / lam * math.sin(th)
        if abs(k * a) > 2000:
            raise ValueError("demasiadas oscilaciones para la cuadratura")
        re = simpson(lambda x: math.cos(k * x), -a / 2, a / 2, 2048) / a
        im = simpson(lambda x: math.sin(k * x), -a / 2, a / 2, 2048) / a
        ok = ok and cerca(v["intensidad_eval_W_m2"], float(e["intensidad_central_W_m2"]) * (re * re + im * im),
                          1e-5, 1e-9 * abs(float(e["intensidad_central_W_m2"])))
    return ok


def airy(e, v):
    # primer cero de J1 por bisección de su serie: θ = x1·λ/(π·D) ≈ 1.22·λ/D
    def j1(x):
        return sum((-1) ** k * (x / 2) ** (2 * k + 1) / (math.factorial(k) * math.factorial(k + 1))
                   for k in range(30))
    lo, hi = 3.0, 4.5
    for _ in range(60):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if j1(m) > 0 else (lo, m)
    lam, d = float(e["longitud_onda_m"]), float(e["diametro_apertura_D_m"])
    return cerca(v["angulo_resolucion_rayleigh_rad"], lo * lam / (PI * d), 1e-3)


def red_cromatica(e, v):
    d = v["espaciado_red_d_m"]
    ok = cerca(d * _alias(e, "lineas_por_mm", "densidad_lineas_por_mm"), 1e-3)
    if "angulo_orden_m_deg" in v and v["orden_difraccion_visible"]:
        ok = ok and cerca(d * math.sin(math.radians(v["angulo_orden_m_deg"])),
                          int(e["orden_m"]) * float(e["longitud_onda_m"]), 1e-9)
    return ok


def brewster(e, v):
    n1, n2 = float(e["n1"]), float(e["n2"])
    ti = math.radians(v["angulo_brewster_deg"])
    tt = math.asin(n1 * math.sin(ti) / n2)
    r_p = (n2 * math.cos(ti) - n1 * math.cos(tt)) / (n2 * math.cos(ti) + n1 * math.cos(tt))
    return abs(r_p) <= 1e-9 and cerca(math.degrees(tt), v["angulo_transmitido_deg"])


def stokes(e, v):
    det = e["inversion_polarizadores"] if "inversion_polarizadores" in e else e
    e = det
    p0, p45, p90 = float(e["P_0deg"]), float(e["P_45deg"]), float(e["P_90deg"])
    e1, e2, c = v["E1_modulo_V_m"], v["E2_modulo_V_m"], v["cos_desfase"]
    if p0 <= 0 or abs(c) > 1:
        return False
    eta = e1 * e1 / (2 * p0)
    fase = cmath.exp(1j * math.acos(c))
    return cerca(e2 * e2 / (2 * eta), p90) and cerca(abs(e1 + e2 * fase) ** 2 / (4 * eta), p45, 1e-9, 1e-12)


def amortiguado(e, v):
    m, b, k = float(e["m"]), float(e["b"]), float(e["k"])
    bc, w0 = v["coeficiente_amortiguamiento_critico_bcrit"], v["frecuencia_propia_omega0"]
    if not (cerca(w0 * w0 * m, k) and cerca(bc * bc, 4 * m * k)):
        return False
    wp = v.get("frecuencia_exacta_omega_prime")
    if wp and b < bc:
        s = complex(-b / (2 * m), wp)
        return abs(m * s * s + b * s + k) <= 1e-9 * k
    return b >= bc or b == 0


def balance_q(e, v):
    # u en kg a partir de la masa molar del 12C (1 g/mol) y N_A, sin pasar por u·c² en MeV
    q = v["defecto_masa_reaccion_u"] * (1e-3 / _cte("N_A")) * C * C
    return cerca(v["energia_liberada_Q_J"], q, 1e-6, 1e-25)


ONDAS = {
    "incidencia.dielectrico": incidencia_dielectrica,
    "incidencia.inversion_conductor": inversion_conductor,
    "incidencia.evanescente_inversion": evanescente,
    "incidencia.conductor_directo": conductor_directo,
    "guies.rectangular_directe": guia_directa,
    "guies.identificacio_dos_lambda_g": guia_dos_lambdas,
    "guies.inversion_fc_TM": guia_fc_tm,
    "slab.inversion_sonda": slab_sonda,
    "slab.directo": slab_modos,
    "slab.detector_potencia": slab_detector,
    "dielectric_slab.multiple_reflections": slab_multiple,
    "perdues.semiespacio": semiespacio_perdidas,
    "perdues.inversion_db": inversion_db,
    "perdues.avalancha": avalancha,
    "perdues.muro_d": muro,
    "ona_em.relacions_fonamentals": plana_relaciones,
    "poynting.intensitat.equiparticio": poynting,
    "sensors.retards_ona_plana": retardos,
    "propulsio.fotonica.laser": laser,
    "pressio.radiacio.superficie": presion_radiacion,
    "antena.espira.faraday": antena,
    "dipol.patro_angular": patron_dipolo,
    "maxwell.operadors_diferencials": operadores_maxwell,
    "dioptre.esferic": dioptrio,
    "pelicula_delgada.antirreflectante": pelicula,
    "fraunhofer.rendija_simple": rendija,
    "airy.criterio_rayleigh": airy,
    "xarxa.resolucio_cromatica": red_cromatica,
    "brewster.polaritzacio_total": brewster,
    "polaritzacio.inversio_stokes": stokes,
    "análisis_raices_caracteristicas": amortiguado,
    "nuclear.balance_q": balance_q,
}
