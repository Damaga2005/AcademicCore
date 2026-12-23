# SPDX-License-Identifier: MIT
"""Segundos caminos de campos con geometría: dieléctricos, conductores, coaxiales, inducción y contorno."""

from __future__ import annotations

import ast
import math
import operator

from academic_core.domain.circuits.physics.segundo_camino import cruz, derivada, integral, norma, raiz, rk4, segundo

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

PI = math.pi
EPS0 = 8.8541878128e-12
MU0 = 1.25663706212e-6
KE = 1 / (4 * PI * EPS0)


def _v(x):
    return np.array([float(c) for c in x] + [0.0] * (3 - len(x)))


@segundo("potenciales_gauge", "rotacional y gradiente numéricos del potencial devuelto", 1e-7)
def gauge(e, v):
    M = np.array(e["matriz_M_3x3"], float)
    A0, r = _v(e["A0"]), _v(e["punto_r_m"])
    A = lambda p: A0 + M @ p  # noqa: E731
    h = 1e-3
    d = [[derivada(lambda s, i=i, j=j: float(A(r + s * np.eye(3)[j])[i]), 0.0, h) for j in range(3)] for i in range(3)]
    rot = [d[2][1] - d[1][2], d[0][2] - d[2][0], d[1][0] - d[0][1]]
    a = A(r)
    ap = a + _v(e["gradiente_chi"])
    return {"B_pred_x_T": rot[0], "B_pred_y_T": rot[1], "B_pred_z_T": rot[2], "A_x_T_m": float(a[0]),
            "A_prima_x_T_m": float(ap[0]),
            "phi_en_punto_V": float(e["phi_en_origen_V"]) + integral(lambda s: float(_v(e["grad_phi_V_m"]) @ r), 0, 1, 2)}


@segundo("verificacion_contorno_interfaz", "descomposición en normal y tangente por proyectores", 1e-9)
def contorno(e, v):
    n = _v(e["normal"])
    n = n / np.linalg.norm(n)
    P = np.eye(3) - np.outer(n, n)
    E1, E2, B1, B2 = (_v(e[k]) for k in ("E1_V_m", "E2_V_m", "B1_T", "B2_T"))
    res = {
        "residuo_E_tangencial_V_m": float(np.linalg.norm(P @ (E2 - E1))),
        "residuo_H_tangencial_A_m": float(np.linalg.norm(P @ (B2 / float(e["mu2_H_m"]) - B1 / float(e["mu1_H_m"])))),
        "residuo_D_normal_C_m2": abs(float(n @ (float(e["eps2_F_m"]) * E2 - float(e["eps1_F_m"]) * E1))
                                     - float(e["sigma_libre_C_m2"])),
        "residuo_B_normal_T": abs(float(n @ (B2 - B1))),
    }
    escala = {"residuo_E_tangencial_V_m": np.linalg.norm(E1) + np.linalg.norm(E2),
              "residuo_H_tangencial_A_m": np.linalg.norm(B1) / float(e["mu1_H_m"]) + 1e-30,
              "residuo_D_normal_C_m2": float(e["eps2_F_m"]) * np.linalg.norm(E2) + abs(float(e["sigma_libre_C_m2"])),
              "residuo_B_normal_T": np.linalg.norm(B1) + np.linalg.norm(B2)}
    return {k: (0.0 if x <= 1e-9 * escala[k] else x) for k, x in res.items()}


@segundo("campo_cercano_lejano_dipolo", "amplitudes de los tres términos del campo del dipolo", 1e-9)
def dipolo_zonas(e, v):
    lam, r, D = float(e["lambda_m"]), float(e["distancia_m"]), float(e["tamano_apertura_m"])
    kr = 2 * PI / lam * r
    radiante, induccion, estatico = abs(1 / kr), abs(1 / (1j * kr) ** 2), abs(1 / (1j * kr) ** 3)
    return {"kr": kr, "termino_inductivo_relativo": induccion / radiante,
            "termino_capacitivo_relativo": estatico / radiante, "frontera_fraunhofer_m": 2 * D * D / lam}


@segundo("antena_dipol_radiacio_i_espectre", "derivada numérica del flujo que atraviesa la espira", 1e-6)
def antena(e, v):
    if e["mode"] != "deteccio_espira":
        return {}
    R, E, f = float(e["radi_espira_m"]), float(e["E_rms"]), float(e["frequencia_Hz"])
    w, c = 2 * PI * f, 299792458.0
    B = E / c
    A = integral(lambda r: 2 * PI * r, 0, R, 20)
    fem = lambda t: -derivada(lambda s: math.sqrt(2) * B * A * math.sin(w * s), t, 1e-4 / f)  # noqa: E731
    rms = math.sqrt(integral(lambda t: fem(t) ** 2, 0, 1 / f, 200) * f)
    return {"B_rms_T": B, "area_espira_m2": A, "fem_rms_V": rms}


_BINARIAS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _valor(nodo, variables: dict[str, float]) -> float:
    """Evalúa un polinomio o cociente en x, y, z recorriendo su árbol; cualquier otra cosa, ValueError."""
    if isinstance(nodo, ast.Constant) and type(nodo.value) in (int, float):
        return float(nodo.value)
    if isinstance(nodo, ast.Name) and nodo.id in variables:
        return variables[nodo.id]
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.USub, ast.UAdd)):
        x = _valor(nodo.operand, variables)
        return -x if isinstance(nodo.op, ast.USub) else x
    if isinstance(nodo, ast.BinOp):
        x, y = _valor(nodo.left, variables), _valor(nodo.right, variables)
        if type(nodo.op) in _BINARIAS:
            return _BINARIAS[type(nodo.op)](x, y)
        if isinstance(nodo.op, ast.Pow) and abs(y) <= 12:  # sin torres de potencias
            return x ** y
    raise ValueError("expresión no admitida")


@segundo("operadors_diferencials_maxwell", "diferencias finitas y flujo numérico sobre el cubo", 1e-6)
def operadores(e, v):
    exprs = [str(s).replace("^", "**") for s in e["camp"]]
    if any(ch not in "0123456789xyz+-*/(). " for s in exprs for ch in s):
        return {}
    arboles = [ast.parse(s.strip(), mode="eval").body for s in exprs]
    F = lambda x, y, z: [_valor(t, {"x": x, "y": y, "z": z}) for t in arboles]  # noqa: E731
    a = float(e["a"])
    div = lambda x, y, z: (derivada(lambda s: F(x + s, y, z)[0], 0, 1e-3)  # noqa: E731
                           + derivada(lambda s: F(x, y + s, z)[1], 0, 1e-3)
                           + derivada(lambda s: F(x, y, z + s)[2], 0, 1e-3))
    g = lambda f: integral(lambda u: integral(lambda w: f(u, w), 0, a, 4), 0, a, 4)  # noqa: E731
    flujo = (g(lambda y, z: F(a, y, z)[0] - F(0, y, z)[0]) + g(lambda x, z: F(x, a, z)[1] - F(x, 0, z)[1])
             + g(lambda x, y: F(x, y, a)[2] - F(x, y, 0)[2]))
    volumen = integral(lambda x: g(lambda y, z: div(x, y, z)), 0, a, 4)
    return {"flux_superficie_cub": flujo, "flux_total_cub": volumen}


@segundo("condensador_multicapa_dielectrics", "integración del campo capa a capa", 1e-9)
def multicapa(e, v):
    A, d1, d2, e1, e2, Q = (float(e[c]) for c in ("A", "d1", "d2", "eps_r1", "eps_r2", "Q"))
    if Q == 0:
        return {}
    D = Q / A
    V = integral(lambda x: D / (EPS0 * (e1 if x < d1 else e2)), 0, d1 * (1 - 1e-15), 20) + integral(
        lambda x: D / (EPS0 * e2), 0, d2, 20)
    return {"diferencia_potencial_V": V, "capacitat_F": Q / V, "energia_J": 0.5 * Q * V,
            "desplacament_D_C_m2": D}


@segundo("escorca_dielectrica_carrega_puntual", "integración del campo desde el infinito", 1e-7)
def escorza(e, v):
    R1, R2, er, Q = (float(e[c]) for c in ("R1", "R2", "eps_r", "Q"))
    if Q == 0 or R2 <= R1 <= 0:
        return {}
    # con u = 1/r, V = k Q ∫ du / εr
    V2 = integral(lambda u: KE * Q, 0, 1 / R2, 20)
    dV = integral(lambda u: KE * Q / er, 1 / R2, 1 / R1, 20)
    E = lambda r: KE * Q / (er * r * r)  # noqa: E731
    P = lambda r: EPS0 * (er - 1) * E(r)  # noqa: E731
    return {"V_R2_V": V2, "delta_V_diel_V": dV, "V_R1_V": V2 + dV, "sigma_b_R1_C_m2": -P(R1),
            "sigma_b_R2_C_m2": P(R2)}


@segundo("condensador_amb_placa_conductora_intermitja", "energía del campo en los huecos y trabajo de inserción", 1e-8)
def placa(e, v):
    L, d, t, V0 = float(e["L"]), float(e["d"]), float(e["t"]), float(e["V0"])
    x = float(e["x"])
    if e["mode"] != "desconnectat" or V0 == 0 or not 0 <= x <= L or t >= d or t <= 0:
        return {}
    ancho = L  # armaduras cuadradas de lado L
    C = lambda s: EPS0 * ancho * (s / (d - t) + (L - s) / d)  # noqa: E731
    Q = C(0.0) * V0
    U = lambda s: Q * Q / (2 * C(s))  # noqa: E731
    return {"C0_F": C(0.0), "C_total_F": C(x), "V_final_V": Q / C(x), "energia_inicial_J": U(0.0),
            "energia_final_J": U(x)}


@segundo("conductor_bimetal_lic_coaxial_paral_lel", "resistencias integradas anillo a anillo", 1e-9)
def bimetal(e, v):
    if e["mode"] != "paral_lel":
        return {}
    L, R1, g, s1, s2, V = (float(e[c]) for c in ("L", "R1", "gruix", "sigma1", "sigma2", "Delta_V"))
    G1 = integral(lambda r: s1 * 2 * PI * r / L, 0, R1, 20)
    G2 = integral(lambda r: s2 * 2 * PI * r / L, R1, R1 + g, 20)
    return {"I1_A": G1 * V, "I2_A": G2 * V, "I_total_A": (G1 + G2) * V, "resistencia_total_Ohm": 1 / (G1 + G2)}


@segundo("cable_coaxial_energia_magnetica_densitat", "integración de la densidad de energía magnética", 1e-7)
def coaxial_energia(e, v):
    a, b, I, L = (float(e[c]) for c in ("a", "b", "I", "L"))
    if e["tipus_interior"] != "massis" or I == 0 or not 0 < a < b:
        return {}
    u = lambda B: B * B / (2 * MU0)  # noqa: E731
    dentro = integral(lambda r: u(MU0 * I * r / (2 * PI * a * a)) * 2 * PI * r, 0, a, 200)
    hueco = integral(lambda s: u(MU0 * I / (2 * PI * math.exp(s))) * 2 * PI * math.exp(2 * s),
                     math.log(a), math.log(b), 200)
    total = dentro + hueco
    return {"energia_magnetica_interna_per_L_J_m": dentro, "energia_magnetica_gap_per_L_J_m": hueco,
            "energia_magnetica_total_J": total * L, "autoinduccio_total_H": 2 * total * L / I ** 2}


@segundo("cable_coaxial_poynting_dissipacio", "flujo de E×H por la superficie del conductor interior", 1e-9)
def coaxial_poynting(e, v):
    a, s, I, L = (float(e[c]) for c in ("a", "sigma", "I", "L"))
    if I == 0:
        return {}
    b = float(e["b"])  # la corriente circula por el tubo a < r < b y vuelve por el interior
    R = integral(lambda x: 1 / (s * integral(lambda r: 2 * PI * r, a, b, 4)), 0, L, 4)
    E = I * R / L
    H = I / (2 * PI * a)
    return {"camp_electric_E_V_m": E, "vector_poynting_S_a_W_m2": E * H,
            "potencia_poynting_entrant_W": integral(lambda x: E * H * 2 * PI * a, 0, L, 4),
            "potencia_joule_dissipada_W": I * I * R, "resistencia_Ohm": R}


@segundo("cilindre_corrent_azimutal_faraday_poynting", "derivada numérica del flujo y de la energía", 1e-6)
def cilindro_faraday(e, v):
    R, L, a, t = (float(e[c]) for c in ("R", "L", "a", "t"))
    if t <= 0 or a == 0:
        return {}
    B = lambda s: MU0 * a * s  # noqa: E731  densidad superficial de corriente azimutal K = a·t
    flujo = lambda s: B(s) * PI * R * R  # noqa: E731
    E = derivada(flujo, t, t * 1e-3) / (2 * PI * R)
    U = lambda s: B(s) ** 2 / (2 * MU0) * PI * R * R * L  # noqa: E731
    return {"camp_magnetic_interior_B_T": B(t), "camp_electric_induit_E_R_V_m": abs(E),
            "vector_poynting_S_R_W_m2": abs(E) * B(t) / MU0,
            "taxa_energia_magnetica_dUm_dt_W": derivada(U, t, t * 1e-3)}


@segundo("esferes_conductores_closca_connexio_terra", "sistema lineal de cargas y potenciales", 1e-8)
def esferas(e, v):
    R1, R2, R3, Q1, Q2 = (float(e[c]) for c in ("R1", "R2", "R3", "Q1", "Q2"))
    if e["accio"] != "terra_interior":
        return {}
    # V interior = 0 con la carga exterior Q2 fija: incógnita, la carga interior q
    V1 = lambda q: KE * (q / R1 - q / R2 + (q + Q2) / R3)  # noqa: E731
    escala = abs(Q1) + abs(Q2) + 1e-12
    q = raiz(V1, -100 * escala, 100 * escala)
    return {"Q1_final_C": q, "V2_final_V": KE * (q + Q2) / R3}


@segundo("densitat_volum_no_uniforme_esfera_cilindre", "integración de la densidad y del campo", 1e-7)
def densidad(e, v):
    n, a, R2, r = float(e["n"]), float(e["a"]), float(e["R2"]), float(e["r_eval_m"])
    R1 = float(e["R1"])
    if e["geometria"] != "esfera" or R1 != 0 or n != 2 or not 0 < r <= R2:
        return {}
    rho0 = v["rho_0_C_m3"]
    rho = lambda s: a * s ** n  # noqa: E731
    if abs(rho(R2) - rho0) > 1e-9 * abs(rho0):
        return {}
    carga = lambda x: integral(lambda s: rho(s) * 4 * PI * s * s, 0, x, 400)  # noqa: E731
    E = lambda x: KE * carga(x) / (x * x)  # noqa: E731
    Vs = KE * carga(R2) / R2
    return {"carga_total_Q": carga(R2), "E_eval_V_m": E(r), "E_superficie_V_m": E(R2),
            "V_eval_V": Vs + integral(E, r, R2, 100), "V_superficie_V": Vs}


@segundo("distribucio_lineal_no_uniforme_arc_varetes", "suma de los elementos de carga del arco", 1e-7)
def arco(e, v):
    if e["mode"] != "arc_sin_theta_4":
        return {}
    t1, t2, R, a = (float(e[c]) for c in ("theta_1", "theta_2", "R", "a"))
    lam = lambda t: a * math.sin(t / 4)  # noqa: E731  densidad a·sen(θ/4)
    Q = integral(lambda t: lam(t) * R, t1, t2, 400)
    Ex = integral(lambda t: -KE * lam(t) * math.cos(t) / R, t1, t2, 400)
    Ey = integral(lambda t: -KE * lam(t) * math.sin(t) / R, t1, t2, 400)
    return {"carrega_total_Q_C": Q, "potencial_centre_V": KE * Q / R, "Ex_centre_V_m": Ex, "Ey_centre_V_m": Ey}


@segundo("potencial_polinomic_i_flux_cub", "derivadas numéricas del potencial y flujo por las seis caras", 1e-6)
def polinomico(e, v):
    al, be, ga, a = (float(e[c]) for c in ("alpha", "beta", "gamma", "a"))
    if be or any(float(x) for x in e["coeficientes"].values()) or a <= 0:
        return {}
    pot = lambda x, y, z: al * x ** 3 + ga * z  # noqa: E731  V = αx³ + βy² + γz
    punto = [float(c) for c in e["punto_evaluacion"]]
    E = [-derivada(lambda s, i=i: pot(*[c + (s if k == i else 0.0) for k, c in enumerate(punto)]), 0.0, 1e-3)
         for i in range(3)]
    cara = lambda i, s: integral(lambda u: integral(  # noqa: E731
        lambda w: -derivada(lambda t: pot(*[(s + t if k == i else (u if k == (i + 1) % 3 else w)) for k in range(3)]),
                            0.0, 1e-3), 0, a, 4), 0, a, 4)
    flujo = sum(cara(i, a) - cara(i, 0.0) for i in range(3))
    return {"potencial_V": pot(*punto), "campo_E_modulo_V_m": norma(E), "flujo_electrico_total_V_m": flujo,
            "carga_neta_encerrada_C": EPS0 * flujo}


@segundo("fil_indefinit_espira_rectangular_forca_i_fem", "integración del campo del hilo sobre la espira", 1e-8)
def hilo_espira(e, v):
    I1, I2, a, b, c = (float(e[k]) for k in ("I1", "I2", "a", "b", "c"))
    B = lambda r: MU0 * I1 / (2 * PI * r)  # noqa: E731
    flujo = c * integral(B, a, a + b, 400)
    cerca, lejos = I2 * c * B(a), I2 * c * B(a + b)
    return {"flujo_magnetico_Wb": flujo, "inductancia_mutua_H": flujo / I1, "forca_costat_proper_N": abs(cerca),
            "forca_costat_llunya_N": abs(lejos), "fuerza_neta_N": abs(cerca - lejos)}


@segundo("solenoide_amb_espira_giratoria_acoblament", "derivada numérica del flujo de la espira girando", 1e-6)
def acoplamiento(e, v):
    L, N1, N2, A, I0, w, al = (float(e[c]) for c in ("L", "N1", "N2", "A", "I0", "omega", "alpha_deg"))
    dI, R = float(e["dI_dt_A_s"]), float(e["resistencia_espira_Ohm"])
    if dI or al or w == 0 or I0 == 0 or R <= 0:
        return {}
    B = MU0 * N1 / L * I0
    flujo = lambda t: N2 * B * A * math.cos(w * t)  # noqa: E731
    fem = lambda t: -derivada(flujo, t, 1e-4 / w)  # noqa: E731
    return {"campo_solenoide_T": B, "flujo_magnetico_Wb": flujo(0.0), "fem_maxima_rotacio_V": abs(fem(PI / (2 * w))),
            "inductancia_mutua_maxima_H": flujo(0.0) / I0}


@segundo("espira_poligonal_regular_biot_savart", "suma de Biot y Savart sobre los lados", 1e-5)
def poligono(e, v):
    z, n, R, I = float(e["distancia_eje_z_m"]), int(e["n"]), float(e["R"]), float(e["I"])
    if not 3 <= n <= 60 or R <= 0:
        return {}
    a = np.linspace(0, 2 * PI, n + 1)
    V = np.stack([R * np.cos(a), R * np.sin(a), np.zeros(n + 1)], axis=1)
    t = (np.arange(2000) + 0.5) / 2000

    def campo(h):
        total = 0.0
        for p, q in zip(V[:-1], V[1:]):
            r = np.array([0, 0, h]) - (p + t[:, None] * (q - p))
            total += np.sum(np.cross((q - p) / len(t), r)[:, 2] / np.linalg.norm(r, axis=1) ** 3)
        return float(MU0 * I / (4 * PI) * total)

    return {"campo_B_centro_T": campo(0.0), "campo_B_eje_T": campo(z), "apotema_m": norma((V[0] + V[1]) / 2),
            "longitud_costat_m": norma(V[1] - V[0])}


@segundo("transformacio_camps_coordenades_curvilinies", "matriz de rotación local obtenida por derivación", 1e-7)
def curvilineas(e, v):
    if e["origen"] != "cilindric" or e["desti"] != "cartesia":
        return {}
    x, y, z = (float(e["posicio"][k]) for k in ("x", "y", "z"))
    s, f = math.hypot(x, y), math.atan2(y, x)
    if s < 1e-9:
        return {}
    pos = lambda q: np.array([q[0] * math.cos(q[1]), q[0] * math.sin(q[1]), q[2]])  # noqa: E731
    q = np.array([s, f, z])
    cols = []
    for i in range(3):
        d = np.zeros(3)
        d[i] = 1e-6
        t = (pos(q + d) - pos(q - d)) / 2e-6
        cols.append(t / np.linalg.norm(t))
    campo = [float(e["camp"][k]) for k in ("As", "Aphi", "Az")]
    A = sum(c * u for c, u in zip(campo, cols))
    return {"Ax": float(A[0]), "Ay": float(A[1]), "norma": float(np.linalg.norm(A))}


@segundo("descomposicio_vectorial_i_projeccio", "proyección por mínimos cuadrados", 1e-9)
def proyeccion(e, v):
    w, u = _v(e["v"]), _v(e["u"])
    k = float(np.linalg.lstsq(u[:, None], w, rcond=None)[0][0])
    return {"factor_projeccio": k, "p_paral_lel": [float(k * c) for c in u],
            "q_ortogonal": [float(c) for c in w - k * u]}
