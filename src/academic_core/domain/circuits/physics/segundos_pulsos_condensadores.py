# SPDX-License-Identifier: MIT
"""Segundos caminos de pulsos, ondas, conductores y condensadores: los modos sueltos que ninguna otra comprobación mira."""

from __future__ import annotations

import cmath
import math

from .constantes import CATALOGO
from .segundo_camino import derivada, integral, otro_modo, raiz, rk4
from .segundos_otros_modos import _nums, _solo

PI = math.pi
_c = lambda k: CATALOGO[k].valor  # noqa: E731
_FORMAS = {"sech": lambda u: 1 / math.cosh(u), "sech2": lambda u: 1 / math.cosh(u) ** 2}


def _escala(forma, ancho: float) -> float:
    """El T0 con el que la forma mide ``ancho`` a media altura."""
    return ancho / 2 / raiz(lambda u: forma(u) - 0.5, 0.0, 10.0)


@otro_modo("calculadora_polsos_electromagnetics", "integral de la envolvente", 1e-6)
def pulso(e, v):
    cual = _solo(e, "envolvente", "sech", "sech2", "rectangular")
    fw, U, fr, A = _nums(e, "T_fwhm_s", "energia_pulso_J", "f_rep_hz", "area_m2")
    T0 = fw if cual == "rectangular" else _escala(_FORMAS[cual], fw)
    ancho = fw if cual == "rectangular" else T0 * integral(lambda u: _FORMAS[cual](u) ** 2, -25.0, 25.0, 1000)       # la forma es la del campo; la potencia va con su cuadrado
    P = U / ancho
    return {"T0_s": T0, "duracion_efectiva_s": ancho, "potencia_pico_W": P, "potencia_media_W": U * fr, "fluencia_J_m2": U / A,
            "densidad_poynting_pico_W_m2": P / A}


@otro_modo("ona_pulsada_parametres_i_fwhm", "integral de la envolvente sobre el haz", 1e-6)
def pulso_haz(e, v):
    cual = _solo(e, "perfil", "sech", "sech2")
    fw, fr, Pm, D, n = _nums(e, "T_fwhm", "f_rep", "potencia_mitjana_W", "diametre_mm", "n")
    T0 = _escala(_FORMAS[cual], fw)
    P = Pm / fr / (T0 * integral(_FORMAS[cual], -30.0, 30.0, 1500))                                                  # aquí la forma es la de la potencia
    A = integral(lambda r: 2 * PI * r, 0.0, D / 2000.0)
    return {"T0_s": T0, "energia_pols_J": Pm / fr, "potencia_pic_W": P, "fluencia_J_m2": Pm / fr / A, "densitat_poynting_pic_W_m2": P / A}


@otro_modo("calculadora_poynting_i_medis_general", "campos E y H derivados para que cumplan Faraday y Ampère", 1e-6)
def onda_plana(e, v):
    _solo(e, "tipo", "onda_electromagnetica_plana")
    B0, w, er, mr = _nums(e, "B0", "omega", "eps_r", "mu_r")
    eps, mu = er * _c("eps0"), mr * _c("mu0")
    # E = E0·cos(kz − ωt), B = B0·cos(kz − ωt): ∂E/∂z = −∂B/∂t y −∂B/∂z = με·∂E/∂t. Se busca la k que cumple las dos
    def amplitudes(k):
        z = PI / 2 / k                                                    # donde la pendiente es máxima
        dz = derivada(lambda s: math.cos(k * s), z, 1e-3 / k)
        dt = derivada(lambda s: math.cos(k * z - w * s), 0.0, 1e-3 / w)
        E0 = -B0 * dt / dz                                                # Faraday
        return E0, -B0 * dz - mu * eps * E0 * dt                          # lo que le falta a Ampère
    k0 = w / _c("c")
    k = raiz(lambda q: amplitudes(q)[1], 1e-3 * k0, 1e3 * k0 * math.sqrt(er * mr))
    E0 = amplitudes(k)[0]
    return {"numero_onda_k_rad_m": k, "velocidad_luz_m_s": w / k, "longitud_onda_m": 2 * PI / k, "amplitud_E0_V_m": E0, "vector_poynting_maxim_W_m2": E0 * B0 / mu,
            "vector_poynting_mitja_W_m2": integral(lambda q: E0 * B0 / mu * math.cos(q) ** 2, 0.0, 2 * PI) / (2 * PI)}


@otro_modo("calculadora_poynting_i_medis_general", "conductancia sumada anillo a anillo", 1e-9)
def bimetal(e, v):
    _solo(e, "tipo", "conductor_bimetal_lic")
    R1, R2, s1, s2, I, L = _nums(e, "R1_m", "R2_m", "sigma1_S_m", "sigma2_S_m", "corriente_total_A", "longitud_m")
    G1, G2 = (integral(lambda r, s=s: s * 2 * PI * r / L, a, b, 20) for a, b, s in ((0.0, R1, s1), (R1, R2, s2)))
    V = raiz(lambda q: (G1 + G2) * q - I, -abs(I) / G1, abs(I) / G1)
    return {"resistencia_equivalente_Ohm": 1 / (G1 + G2), "corriente_nucleo_I1_A": G1 * V, "corriente_vaina_I2_A": G2 * V, "campo_electrico_comun_V_m": V / L, "potencia_disipada_W": V * I}


@otro_modo("conductor_bimetal_lic_coaxial_paral_lel", "caída de tensión sumada tramo a tramo con la sección de cada barra", 1e-9)
def barras_en_serie(e, v):
    _solo(e, "mode", "serie")
    largo, R1, R2, s, I = _nums(e, "l", "R1", "R2", "sigma", "I")
    j1, j2 = (I / integral(lambda r: 2 * PI * r, 0.0, R, 4) for R in (R1, R2))
    caida = lambda j, x: rk4(lambda _s, _y: [j / s], [0.0], x, 4)[0]  # noqa: E731
    return {"j1_A_m2": j1, "j2_A_m2": j2, "E1_V_m": derivada(lambda x: caida(j1, x), largo, largo / 10), "E2_V_m": derivada(lambda x: caida(j2, x), largo, largo / 10),
            "Delta_V_total_V": caida(j1, largo) + caida(j2, largo)}


@otro_modo("energia_densitat_i_forca_condensador", "energía integrada en el hueco y fuerza por la que cambia al moverlo", 1e-6)
def condensador_conectado(e, v):
    _solo(e, "regimen", "connectat", "bateria_connectada")
    A, d0, V0, df = _nums(e, "area", "d0", "v0", "d_final")
    e0 = _c("eps0")
    U = lambda d: integral(lambda _z: 0.5 * e0 * (V0 / d) ** 2 * A, 0.0, d, 4)  # noqa: E731
    Q = lambda d: raiz(lambda q: integral(lambda x: x, 0.0, q, 4) * d / (e0 * A) - U(d), 0.0, 10 * e0 * A * V0 / d)  # noqa: E731  carga cuya energía es esa
    # con la pila puesta, lo que da la pila (V·dQ) menos lo que gana el campo es lo que tira de las placas
    F = derivada(lambda d: U(d) - V0 * Q(d), d0, d0 * 1e-3)
    return {"energia_inicial_J": U(d0), "energia_final_J": U(df), "variacion_energia_J": U(df) - U(d0), "carga_C": Q(d0), "carga_final_C": Q(df), "fuerza_atraccion_N": F}


@otro_modo("condensador_amb_dielectric_polaritzacio", "energía integrada en el dieléctrico y carga que entrega la pila", 1e-8)
def dielectrico_conectado(e, v):
    _solo(e, "regimen", "bateria_connectada")
    C0, V0, A, kappa = _nums(e, "C0_pF", "V0", "area_m2", "kappa")
    e0 = _c("eps0")
    d = raiz(lambda q: e0 * A - C0 * 1e-12 * q, 0.0, 10 * e0 * A / (C0 * 1e-12))
    E = V0 / d
    U = lambda k: integral(lambda _z: 0.5 * k * e0 * E * E * A, 0.0, d, 4)  # noqa: E731
    libre = lambda k: k * e0 * E  # noqa: E731                          Gauss en la placa
    Q0, Q1 = libre(1.0) * A, libre(kappa) * A
    return {"capacidad_final_pF": Q1 / V0 * 1e12, "carga_inicial_nC": Q0 * 1e9, "carga_final_nC": Q1 * 1e9, "energia_inicial_nJ": U(1.0) * 1e9, "energia_final_nJ": U(kappa) * 1e9,
            "trabajo_bateria_nJ": integral(lambda _q: V0, Q0, Q1, 4) * 1e9, "campo_neto_V_m": E, "E0_V_m": libre(kappa) / e0, "densidad_carga_ligada_C_m2": libre(kappa) - e0 * E}


@otro_modo("associacio_resistencies_xarxes", "corriente buscada hasta que las caídas suman la tensión", 1e-9)
def serie(e, v):
    _solo(e, "mode", "serie")
    V, Rs = float(e["V"]), [float(r) for r in e["resistencies"]]
    tope = abs(V) / min(Rs)
    I = raiz(lambda q: sum(q * r for r in Rs) - V, -tope, tope)
    return {"corrent_total_A": I, "Req_Ohm": V / I, "potencia_total_W": V * I}


@otro_modo("calculadora_medis_amb_perdues_general", "difusión del campo en el metal: la conductividad que atenúa lo medido", 1e-6)
def lamina_db(e, v):
    _solo(e, "modo", "inversion_diferencia_db")
    f, mr, d1, d2, dB, L, W = _nums(e, "frecuencia_hz", "mu_r", "grosor_grueso_m", "grosor_fino_m", "delta_atenuacion_dB", "longitud_electrodos_m", "ancho_electrodos_m")
    w, mu, salto = 2 * PI * f, mr * _c("mu0"), abs(d1 - d2)
    # E″ = jωμσ·E: la solución que decae cumple E′ = −√(jωμσ)·E. Se integra por el grosor de más y se miran los dB
    def decibelios(log_s):
        g = cmath.sqrt(1j * w * mu * math.exp(log_s)) * salto
        if g.real > 40:
            return 1e9
        re, im = rk4(lambda _s, y: [-(g.real * y[0] - g.imag * y[1]), -(g.real * y[1] + g.imag * y[0])], [1.0, 0.0], 1.0, 200)
        return -20 * math.log10(math.hypot(re, im))
    s = math.exp(raiz(lambda q: decibelios(q) - dB, math.log(1e-2), math.log(1e12), 60))
    # la corriente J ∝ e^{−γz}: su suma en profundidad da la parte resistiva de la impedancia
    g = cmath.sqrt(1j * w * mu * s)
    return {"conductividad_g_S_m": s, "skin_depth_delta_m": 1 / g.real, "resistencia_electrodos_ohm": (g / s).real * L / W}


@otro_modo("propagacion_errores", "cociente evaluado moviendo cada dato en su margen", 1e-6)
def cociente(e, v):
    _solo(e, "operacion", "cociente")
    a, b, da, db = _nums(e, "a", "b", "delta_a", "delta_b")
    fa, fb = derivada(lambda x: x / b, a, 1e-3 * abs(a)), derivada(lambda x: a / x, b, 1e-3 * abs(b))
    u = abs(fa) * da + abs(fb) * db
    return {"resultado": a / b, "incertidumbre_absoluta": u, "incertidumbre_gaussiana": math.hypot(fa * da, fb * db), "error_relativo_porcentaje": 100 * u / abs(a / b)}
