# SPDX-License-Identifier: MIT
"""Segundos caminos de ciclos, aletas, pérdidas en conductores, estadística térmica y balances abiertos."""

from __future__ import annotations

import cmath
import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import integral, raiz, rk4, segundo

PI = math.pi
R_GAS = 8.314462618
KB = 1.380649e-23
QE = 1.602176634e-19


@segundo("aleta_e_intercambiador_cruzado", "ecuación de la aleta resuelta por diferencias finitas", 1e-4)
def aleta(e, v):
    if e["modo"] != "aleta":
        return {}
    k, P, A, L, h, Tb, Tf = (float(e[c]) for c in ("k_W_mK", "perimetro_m", "area_transversal_m2", "longitud_m",
                                                  "h_W_m2K", "T_base_K", "T_fluido_K"))
    if h <= 0 or Tb == Tf:
        return {}
    Lc = L + A / P
    n = 400
    dx = Lc / n
    m2 = h * P / (k * A)
    M = np.zeros((n, n))
    b = np.zeros(n)
    for i in range(n):
        M[i, i] = -2 / dx ** 2 - m2
        if i:
            M[i, i - 1] = 1 / dx ** 2
        if i < n - 1:
            M[i, i + 1] = 1 / dx ** 2
    b[0] = -(Tb - Tf) / dx ** 2
    M[n - 1, n - 2] = 2 / dx ** 2  # extremo adiabático
    theta = np.concatenate(([Tb - Tf], np.linalg.solve(M, b)))
    calor = float(h * P * dx * (theta.sum() - 0.5 * (theta[0] + theta[-1])))
    return {"Q_aleta_W": calor, "eficiencia_aleta": calor / (h * P * Lc * (Tb - Tf)),
            "T_extremo_K": float(Tf + theta[-1])}


@segundo("ciclo_carnot", "integración de p·dV en las isotermas")
def carnot(e, v):
    if not e.get("en_kelvin") or "razon_expansion" not in e or "T_H" not in e:
        return {}
    TH, TC, n, r = (float(e[c]) for c in ("T_H", "T_C", "n", "razon_expansion"))
    QH = integral(lambda V: n * R_GAS * TH / V, 1.0, r)
    QC = integral(lambda V: n * R_GAS * TC / V, r, 1.0)
    W = QH + QC
    if W == 0:
        return {}
    return {"calor_absorbido_QH_J": QH, "calor_cedido_QC_J": QC, "trabajo_util_J": W, "rendimiento_carnot": W / QH,
            "COP_refrigerador": -QC / W, "COP_bomba_calor": QH / W}


@segundo("destruccion_exergia_proceso", "balance de exergía despejado numéricamente", 1e-9)
def exergia(e, v):
    ent, sal, w = (float(e[c]) for c in ("exergia_entrada_J", "exergia_salida_J", "trabajo_util_J"))
    escala = abs(ent) + abs(sal) + abs(w) + 1
    return {"destruccion_exergia_J": raiz(lambda x: ent - sal - w - x, -2 * escala, 2 * escala)}


@segundo("balance_volumen_control_abierto", "suma vectorial de flujos por las superficies", 1e-9)
def abierto(e, v):
    energia = {"entrada": 0.0, "salida": 0.0}  # claves de entrada: corrientes_entrada y corrientes_salida
    momento, presion = np.zeros(3), np.zeros(3)
    for lado, clave, signo in (("entrada", "corrientes_entrada", -1), ("salida", "corrientes_salida", 1)):
        for c in e[clave]:
            vel = np.array(c["velocidad_m_s"], float)
            m = float(c["flujo_masa_kg_s"])
            energia[lado] += m * (float(c["entalpia_J_kg"]) + float(vel @ vel) / 2 + 9.80665 * float(c["altura_m"]))
            momento += signo * m * vel
            presion -= float(c["presion_Pa"]) * float(c["area_m2"]) * np.array(c["direccion_normal"], float)
    pared = momento - presion
    salida = {"energia_entrada_W": energia["entrada"], "energia_salida_W": energia["salida"]}
    for i, eje in enumerate("xyz"):
        salida[f"flujo_momento_{eje}_kg_m_s2"] = float(momento[i])
        salida[f"fuerza_presion_{eje}_N"] = float(presion[i])
        salida[f"fuerza_pared_{eje}_N"] = float(pared[i])
    return salida


@segundo("ciclo_otto", "integración de las adiabáticas y del trabajo del ciclo", 1e-7)
def otto(e, v):
    f, Va, Pa, Ta, r, Tc = (float(e[c]) for c in ("grados_libertad", "Va", "Pa", "Ta", "r", "Tc"))
    if r <= 1:
        return {}
    n = Pa * Va / (R_GAS * Ta)
    Vb = Va / r

    def adiabatica(T0, V0, V1):
        fin = rk4(lambda s, y: [-(2 / f) * y[0] / (V0 + (V1 - V0) * s) * (V1 - V0)], [T0], 1.0, 400)
        return fin[0]

    Tb = adiabatica(Ta, Va, Vb)
    Td = adiabatica(Tc, Vb, Va)
    cv = n * R_GAS * f / 2
    Qin, Qout = cv * (Tc - Tb), cv * (Td - Ta)
    if Qin <= 0:
        return {}
    return {"moles_n": n, "calor_absorbido_Q_in_J": Qin, "calor_cedido_Q_out_J": Qout,
            "trabajo_util_neto_J": Qin - Qout, "rendimiento_otto": 1 - Qout / Qin,
            "estados.b.T_K": Tb, "estados.d.T_K": Td, "estados.b.P_kPa": n * R_GAS * Tb / Vb / 1000}


@segundo("profundidad_penetracion_em", "raíz compleja de la constante de propagación", 1e-7)
def penetracion(e, v):
    f, s, er, mr = (float(e[c]) for c in ("frecuencia_Hz", "conductividad_S_m", "permitividad_relativa",
                                          "permeabilidad_relativa"))
    if f <= 0 or s <= 0:
        return {}
    w, eps, mu = 2 * PI * f, er * 8.8541878128e-12, mr * 1.25663706212e-6
    gamma = cmath.sqrt(1j * w * mu * (s + 1j * w * eps))
    return {"constante_atenuacion_1_m": gamma.real, "constante_fase_rad_m": gamma.imag,
            "profundidad_penetracion_m": 1 / gamma.real, "tangente_perdidas": s / (w * eps)}


@segundo("variacion_entropia_gas_ideal", "integración de dQ/T por un camino isócoro e isotermo", 1e-8)
def entropia_gas(e, v):
    n, T1, V1, T2, V2, f = (float(e[c]) for c in ("n", "T1", "V1", "T2", "V2", "grados_libertad"))
    if e.get("expansion_libre"):
        T2 = T1
    dS = integral(lambda T: n * f / 2 * R_GAS / T, T1, T2, 600) + integral(lambda V: n * R_GAS / V, V1, V2, 600)
    return {"delta_S_J_K": dS}


@segundo("distribucion_maxwell_boltzmann_energias", "integración numérica de la distribución de energías", 1e-5)
def mb_energias(e, v):
    T, U0 = float(e["T"]), float(e["U0"])
    if "unidades_energia" not in e or str(e["unidades_energia"]).lower() != "ev" or T <= 0 or U0 < 0:
        return {}
    kt = KB * T / QE
    x0 = U0 / kt
    if x0 > 60:
        return {}
    # con E = kT·s², la densidad es proporcional a s²·exp(−s²)
    dens = lambda s: s * s * math.exp(-s * s)  # noqa: E731
    total = integral(dens, 0, 9, 2000)
    return {"energia_media_eV": kt * integral(lambda s: s * s * dens(s), 0, 9, 2000) / total,
            "probabilidad_superar_barrera": integral(dens, math.sqrt(x0), 9, 2000) / total, "k_B_T_eV": kt}


def _cartesiano(sistema, p):
    a, b, c = p
    if sistema == "cartesiana":
        return np.array([a, b, c])
    if sistema == "cilindrica":
        return np.array([a * math.cos(b), a * math.sin(b), c])
    return np.array([a * math.sin(b) * math.cos(c), a * math.sin(b) * math.sin(c), a * math.cos(b)])


@segundo("canvi_base_cilindriques_esferiques", "base local obtenida derivando las coordenadas", 1e-6)
def base_local(e, v):
    origen, destino = e["sistema_origen"], e["sistema_destino"]
    nombres = ("cartesiana", "cilindrica", "esferica")
    if origen not in nombres or destino not in nombres:
        return {}

    def base(sistema, q):
        h = 1e-6
        cols = []
        for i in range(3):
            d = np.zeros(3)
            d[i] = h
            t = (_cartesiano(sistema, q + d) - _cartesiano(sistema, q - d)) / (2 * h)
            cols.append(t / np.linalg.norm(t))
        return cols

    q = np.array(e["posicion"], float)
    x = _cartesiano(origen, q)
    vec = sum(c * u for c, u in zip(e["vector"], base(origen, q)))
    r, z = math.hypot(x[0], x[1]), x[2]
    if r < 1e-9:
        return {}
    qd = x if destino == "cartesiana" else np.array(
        [r, math.atan2(x[1], x[0]), z] if destino == "cilindrica" else
        [math.hypot(r, z), math.atan2(r, z), math.atan2(x[1], x[0])])
    return {"vector_destino": [float(vec @ u) for u in base(destino, qd)], "norma_vector": float(np.linalg.norm(vec))}
