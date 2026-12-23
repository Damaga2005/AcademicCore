# SPDX-License-Identifier: MIT
"""Comprobaciones independientes: ondas electromagnéticas, medios, guías, óptica y varios."""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.physics.comprobaciones_base import (
    C, EPS0, MU0, PI, cerca, nulo, simpson,
)

ETA0 = math.sqrt(MU0 / EPS0)


def _frecuencia(e):
    return float(e["frecuencia_hz"] if "frecuencia_hz" in e else e["frecuencia"])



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


def antena(e, v):
    b, area = v["B_rms_T"], v["area_espira_m2"]
    f = float(e["frequencia_Hz"])
    w = 2 * PI * f
    h = 1e-7 / f
    derivada = [area * math.sqrt(2) * b * (math.cos(w * (t + h)) - math.cos(w * (t - h))) / (2 * h)
                for t in (k / (8 * f) for k in range(8))]
    rms = math.sqrt(sum(x * x for x in derivada) / 8)
    return cerca(v["fem_rms_V"], rms, 1e-6) and cerca(b * C, float(e["E_rms"]))


def rendija(e, v):
    lam, a = float(e["longitud_onda_m"]), float(e["ancho_rendija_a_m"])
    seno = lam / a  # a·sen(θ) = λ, sin aproximar el ángulo
    ok = (cerca(math.sin(v["angulo_primer_minimo_rad"]) * a, lam)
          and cerca(v["ancho_lineal_central_m"], 2 * float(e["distancia_pantalla_D_m"]) * seno / math.sqrt(1 - seno * seno)))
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


def brewster(e, v):
    n1, n2 = float(e["n1"]), float(e["n2"])
    ti = math.radians(v["angulo_brewster_deg"])
    seno_t = n1 * math.sin(ti) / n2
    if seno_t > 0.999999:
        raise ValueError("ángulo transmitido casi rasante: comprobación mal condicionada")
    tt = math.asin(seno_t)
    r_p = (n2 * math.cos(ti) - n1 * math.cos(tt)) / (n2 * math.cos(ti) + n1 * math.cos(tt))
    return abs(r_p) <= 1e-9 and cerca(math.degrees(tt), v["angulo_transmitido_deg"])


ONDAS = {
    "incidencia.dielectrico": incidencia_dielectrica,
    "incidencia.inversion_conductor": inversion_conductor,
    "incidencia.evanescente_inversion": evanescente,
    "incidencia.conductor_directo": conductor_directo,
    "guies.rectangular_directe": guia_directa,
    "slab.directo": slab_modos,
    "slab.detector_potencia": slab_detector,
    "dielectric_slab.multiple_reflections": slab_multiple,
    "perdues.semiespacio": semiespacio_perdidas,
    "antena.espira.faraday": antena,
    "fraunhofer.rendija_simple": rendija,
    "airy.criterio_rayleigh": airy,
    "brewster.polaritzacio_total": brewster,
}
