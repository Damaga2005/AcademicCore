# SPDX-License-Identifier: MIT
"""Segundos caminos de cuántica de sistemas finitos, datos nucleares, colisiones relativistas e histéresis."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics import datos_nucleares as _ame
from academic_core.domain.circuits.physics.segundo_camino import derivada, raiz, rk4, segundo

PI = math.pi
HBAR, C0, QE, ME = 1.054571817e-34, 299792458.0, 1.602176634e-19, 9.1093837015e-31
EPS0 = 8.8541878128e-12


# ── Cuántica ────────────────────────────────────────────────────────────────
@segundo("operadores_momento_angular", "matrices de momento angular en la base |l, m⟩", 1e-9)
def matrices(e, v):
    l, m = int(e["l"]), int(e["m"])
    if not 0 <= abs(m) <= l <= 60:
        return {}
    ms = np.arange(-l, l + 1)
    Lz = np.diag(ms.astype(float))
    sube = np.diag(np.sqrt((l - ms[:-1]) * (l + ms[:-1] + 1.0)), -1)
    L2 = Lz @ Lz + (sube @ sube.T + sube.T @ sube) / 2
    i = m + l
    return {"L2_valor_propio": float(L2[i, i]) * HBAR ** 2, "Lz_valor_propio": m * HBAR,
            "coeficiente_Lmas": float(np.linalg.norm(sube[:, i])) * HBAR,
            "coeficiente_Lmenos": float(np.linalg.norm(sube.T[:, i])) * HBAR}


@segundo("particula_caja_3d", "tiro numérico en cada dirección y recuento de ternas", 1e-7)
def caja(e, v):
    m, L = float(e["masa_kg"]), [float(e[f"longitud_{c}_m"]) for c in "xyz"]
    n = [int(e[f"n{c}"]) for c in "xyz"]
    if m <= 0 or min(L) <= 0 or not all(1 <= k <= 5 for k in n):
        return {}

    def nivel(k):
        final = lambda q: rk4(lambda s, y: [y[1], -q * q * y[0]], [0.0, 1.0], 1.0, 300)[0]  # noqa: E731
        q = raiz(final, (k - 0.5) * PI, (k + 0.5) * PI, 50)
        return q * q

    E = HBAR ** 2 / (2 * m) * sum(nivel(k) / a ** 2 for k, a in zip(n, L))
    w = sum((k / a) ** 2 for k, a in zip(n, L))
    ejes = [(np.arange(1, 26) / a) ** 2 for a in L]
    todas = ejes[0][:, None, None] + ejes[1][None, :, None] + ejes[2][None, None, :]
    deg = int(np.sum(np.abs(todas - w) <= 1e-12 * w))
    return {"energia_J": E, "energia_eV": E / QE, "degeneracion_enumerada": float(deg)}


@segundo("esperanzas_hidrogenoides", "teorema de Hellmann–Feynman y relación de Kramers", 1e-6)
def hidrogenoide(e, v):
    Z, n, l = int(e["Z"]), int(e["n"]), int(e["l"])
    if not (Z >= 1 and 0 <= l < n):
        return {}
    k = QE * QE / (4 * PI * EPS0)
    nr = n - l - 1
    E = lambda g, L: -ME * g * g / (2 * HBAR ** 2 * (nr + L + 1) ** 2)  # noqa: E731  g = Z e²/4πε0
    g = Z * k
    a0 = HBAR ** 2 / (ME * k)
    inv = -derivada(lambda x: E(x, l), g, g * 1e-3)
    inv2 = derivada(lambda L: E(g, L), float(l), 1e-3) / (HBAR ** 2 / (2 * ME) * (2 * l + 1))
    r = n * n / 2 * (3 * a0 / Z - ((2 * l + 1) ** 2 - 1) / 4 * (a0 / Z) ** 2 * inv)
    return {"uno_sobre_r_medio_1_m": inv, "uno_sobre_r2_medio_1_m2": inv2, "r_medio_m": r,
            "energia_cinetica_media_J": -E(g, l), "energia_nivel_eV": E(g, l) / QE, "radio_bohr_a0_m": a0}


@segundo("pozo_finito_1d_enlazados", "integración de la función de onda y empalme con la cola evanescente", 1e-6)
def pozo(e, v):
    m, a, V0, s = float(e["masa_kg"]), float(e["semi_ancho_a_m"]), float(e["profundidad_v0_J"]), int(
        e["indice_estado_s"])
    if m <= 0 or a <= 0 or V0 <= 0 or s < 0:
        return {}
    R = a * math.sqrt(2 * m * V0) / HBAR
    if s * PI / 2 >= R or R > 40:
        return {}

    def fallo(xi):
        eta = math.sqrt(max(R * R - xi * xi, 0.0))
        ini = [1.0, 0.0] if s % 2 == 0 else [0.0, 1.0]
        psi, d = rk4(lambda u, y: [y[1], -xi * xi * y[0]], ini, 1.0, 200)
        return d + eta * psi

    xi = raiz(fallo, s * PI / 2 + 1e-9, min((s + 1) * PI / 2, R), 60)
    fondo = (HBAR * xi / a) ** 2 / (2 * m)
    return {"energia_desde_fondo_J": fondo, "energia_J": fondo - V0, "xi": xi, "k_interior_1_m": xi / a,
            "kappa_exterior_1_m": math.sqrt(R * R - xi * xi) / a, "numero_estados_ligados": float(
                math.floor(2 * R / PI) + 1)}


@segundo("oscilador_3d_isotropo", "recuento cartesiano de estados y teorema de Hellmann–Feynman", 1e-7)
def oscilador(e, v):
    m, w, nr, l = float(e["masa_kg"]), float(e["frecuencia_angular_rad_s"]), int(e["nr"]), int(e["l"])
    N = 2 * nr + l
    if m <= 0 or w <= 0 or not 0 <= N <= 60:
        return {}
    E = lambda om: HBAR * om * sum(c + 0.5 for c in (N, 0, 0))  # noqa: E731
    deg = sum(1 for a in range(N + 1) for b in range(N + 1 - a))
    return {"energia_J": E(w), "degeneracion_total_enumerada": float(deg),
            "r2_medio_m2": derivada(E, w, w * 1e-3) / (m * w), "longitud_oscilador_b_m": math.sqrt(HBAR / m / w)}


@segundo("acoplamiento_momento_angular", "recuento de las proyecciones m1 + m2", 1e-9)
def acoplamiento(e, v):
    d1, d2 = int(round(2 * float(e["j1"]))), int(round(2 * float(e["j2"])))
    if not (0 <= d1 <= 400 and 0 <= d2 <= 400):
        return {}
    cuenta: dict[int, int] = {}
    for a in range(-d1, d1 + 1, 2):
        for b in range(-d2, d2 + 1, 2):
            cuenta[a + b] = cuenta.setdefault(a + b, 0) + 1
    presentes = []
    for M in sorted((k for k in cuenta if k >= 0), reverse=True):
        arriba = cuenta[M + 2] if M + 2 in cuenta else 0
        if cuenta[M] > arriba:
            presentes.append(M / 2)
    return {"J_minimo": min(presentes), "J_maximo": max(presentes), "numero_valores_J": float(len(presentes)),
            "dimension_total_producto": float(sum(cuenta.values()))}


def _schrodinger(Hm, c0, t):
    """Integra i ħ dc/dt = H c con la energía en unidades de la mayor entrada de H."""
    esc = float(np.max(np.abs(Hm))) or 1.0
    A = Hm / esc
    tau = esc * t / HBAR
    pasos = min(int(abs(tau) * len(c0) * 12) + 100, 4000)
    c = np.array(c0, complex)
    h = tau / pasos
    f = lambda y: -1j * (A @ y)  # noqa: E731
    for _ in range(pasos):
        k1 = f(c)
        k2 = f(c + h / 2 * k1)
        k3 = f(c + h / 2 * k2)
        k4 = f(c + h * k3)
        c = c + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    return c


def _niveles(Hm):
    return sorted(float(x.real) for x in np.roots(np.poly(Hm / np.max(np.abs(Hm)))) * np.max(np.abs(Hm)))


def _salida_niveles(Hm, c0, t):
    Hm = np.array(Hm, float)
    c0 = np.array(c0, float)
    c0 = c0 / np.linalg.norm(c0)
    c = _schrodinger(Hm, c0, t)
    salida = {}
    for i, z in enumerate(c):
        salida[f"amplitud{i + 1}_real_tiempo"] = float(z.real)
        salida[f"amplitud{i + 1}_imaginaria_tiempo"] = float(z.imag)
    return salida


@segundo("sistema_dos_estados_cuantico", "integración de la ecuación de Schrödinger", 1e-6)
def dos(e, v):
    a, b, d = (float(e[c]) for c in ("h11_J", "h22_J", "h12_J"))
    Hm = [[a, d], [d, b]]
    E = _niveles(np.array(Hm))
    salida = _salida_niveles(Hm, [e["amplitud1_inicial"], e["amplitud2_inicial"]], float(e["tiempo_s"]))
    salida.update(energia_nivel_menos_J=E[0], energia_nivel_mas_J=E[1], frecuencia_rabi_rad_s=(E[1] - E[0]) / HBAR)
    return salida


@segundo("sistema_tres_niveles_cuantico", "integración de Schrödinger y polinomio característico", 1e-6)
def tres(e, v):
    h = {k: float(e[f"h{k}_J"]) for k in ("11", "22", "33", "12", "13", "23")}
    Hm = [[h["11"], h["12"], h["13"]], [h["12"], h["22"], h["23"]], [h["13"], h["23"], h["33"]]]
    salida = _salida_niveles(Hm, [e[f"amplitud{i}_inicial"] for i in (1, 2, 3)], float(e["tiempo_s"]))
    salida.update({f"energia_nivel{i + 1}_J": x for i, x in enumerate(_niveles(np.array(Hm)))})
    return salida


@segundo("sistema_n_niveles_cuantico", "integración de Schrödinger y polinomio característico", 1e-6)
def enes(e, v):
    Hm = np.array(e["hamiltoniano_J"], float)
    if not 2 <= len(Hm) <= 8:
        return {}
    salida = _salida_niveles(Hm, e["amplitudes_iniciales"], float(e["tiempo_s"]))
    salida.update({f"energia_nivel{i + 1}_J": x for i, x in enumerate(_niveles(Hm))})
    return salida


# ── Datos nucleares ─────────────────────────────────────────────────────────
def _masa_u(a, z):
    from academic_core.domain.circuits.physics import datos_nucleares as ame

    return ame.entrada_nucleido(a, z)["masa_atomica_micro_u"] * 1e-6


U_MEV = 931.49410242


@segundo("energia_enlace_desde_ame", "balance de masas atómicas del hidrógeno, el neutrón y el nucleido", 1e-4)
def enlace(e, v):
    A, Z = int(e["A"]), int(e["Z"])
    B = (Z * _masa_u(1, 1) + (A - Z) * _masa_u(1, 0) - _masa_u(A, Z)) * U_MEV
    return {"energia_enlace_MeV": B, "energia_enlace_por_nucleon_MeV": B / A}


@segundo("valor_q_ame", "diferencia de masas atómicas", 1e-5)
def valor_q(e, v):
    Q = (sum(_masa_u(*p) for p in e["iniciales"]) - sum(_masa_u(*p) for p in e["finales"])) * U_MEV
    return {"Q_MeV": Q, "Q_J": Q * 1e6 * QE}


# ── Colisiones relativistas ─────────────────────────────────────────────────
def _boost(beta):
    """Matriz de Lorentz que lleva del sistema que se mueve con velocidad beta·c al laboratorio."""
    b = np.array(beta, float)
    b2 = float(b @ b)
    L = np.eye(4)
    if b2 == 0:
        return L
    g = 1 / math.sqrt(1 - b2)
    L[0, 0] = g
    L[0, 1:] = L[1:, 0] = g * b
    L[1:, 1:] += (g - 1) * np.outer(b, b) / b2
    return L


def _p4(m, p):
    """Cuadrivector en julios: (E, pc) de una masa m con momento p."""
    pc = np.array(p, float) * C0
    return np.concatenate(([math.hypot(m * C0 ** 2, float(np.linalg.norm(pc)))], pc))


def _pcm(W, m1, m2):
    """pc en el centro de masas, buscando el que hace que las energías sumen W."""
    a, b = m1 * C0 ** 2, m2 * C0 ** 2
    if W <= a + b:
        raise KeyError("canal cerrado")
    return raiz(lambda p: math.hypot(a, p) + math.hypot(b, p) - W, 0.0, W, 100)


def _inicial(e):
    m1, m2, E1 = (float(e[c]) for c in ("masa_proyectil_kg", "masa_blanco_kg", "energia_proyectil_total_J"))
    p = math.sqrt(E1 ** 2 - (m1 * C0 ** 2) ** 2)
    total = np.array([E1 + m2 * C0 ** 2, p, 0.0, 0.0])
    W = math.sqrt(total[0] ** 2 - p * p)
    return total, W, total[1:] / total[0]


def _dos_cuerpos(W, beta, m3, m4, ang):
    p = _pcm(W, m3, m4)
    n = np.array([math.cos(ang), 0.0, math.sin(ang)])
    L = _boost(beta)
    return p, L @ _p4(m3, p * n / C0), L @ _p4(m4, -p * n / C0)


def _salida_dos(p, a, b):
    salida = {"momento_cm_magnitud_kg_m_s": p / C0, "energia_producto1_lab_J": float(a[0]),
              "energia_producto2_lab_J": float(b[0])}
    for i, q in ((1, a), (2, b)):
        for k, eje in enumerate("xz"):
            x = float(q[1 + 2 * k]) / C0
            if abs(x) > 1e-30:
                salida[f"momento_producto{i}_{eje}_kg_m_s"] = x
    return salida


@segundo("colision_relativista_dinamica", "transformación matricial de Lorentz", 1e-7)
def elastica(e, v):
    total, W, beta = _inicial(e)
    m1, m2 = float(e["masa_proyectil_kg"]), float(e["masa_blanco_kg"])
    return {"sqrt_s_J": W, **_salida_dos(*_dos_cuerpos(W, beta, m1, m2, float(e["angulo_cm_rad"])))}


@segundo("colision_relativista_dinamica_inelastica", "transformación matricial de Lorentz", 1e-7)
def inelastica(e, v):
    total, W, beta = _inicial(e)
    m3, m4 = float(e["masa_producto1_kg"]), float(e["masa_producto2_kg"])
    disp = W - (m3 + m4) * C0 ** 2
    return {"sqrt_s_J": W, "energia_disponible_cm_J": disp,
            **_salida_dos(*_dos_cuerpos(W, beta, m3, m4, float(e["angulo_cm_rad"])))}


@segundo("colision_relativista_creacion", "transformación matricial de Lorentz", 1e-7)
def creacion(e, v):
    total, W, beta = _inicial(e)
    m3, m4 = float(e["masa_producto1_kg"]), float(e["masa_producto2_kg"])
    p = _pcm(W, m3, m4)
    a, b = (_boost(beta) @ _p4(m, [s * p / C0, 0, 0]) for m, s in ((m3, 1), (m4, -1)))
    return {"momento_cm_producto_kg_m_s": p / C0, "energia_producto1_cm_J": math.hypot(m3 * C0 ** 2, p),
            "energia_producto2_cm_J": math.hypot(m4 * C0 ** 2, p), "energia_producto1_lab_J": float(a[0]),
            "energia_producto2_lab_J": float(b[0]), "energia_disponible_cm_J": W - (m3 + m4) * C0 ** 2}


@segundo("colision_relativista_multicuerpo", "transformación matricial de Lorentz", 1e-7)
def multicuerpo(e, v):
    total, W, beta = _inicial(e)
    L = _boost(beta)
    finales = [L @ _p4(float(m), p) for m, p in zip(e["masas_productos_kg"], e["momentos_cm_kg_m_s"])]
    salida = {"sqrt_s_J": W, "energia_total_lab_J": float(total[0]), "numero_productos": float(len(finales))}
    salida["energia_producto1_lab_J"] = float(finales[0][0])
    salida["suma_energias_lab_J"] = float(sum(q[0] for q in finales))
    return salida


@segundo("colision_relativista_multicuerpo_laboratorio", "invariantes del cuadrivector total", 1e-7)
def laboratorio(e, v):
    ini = sum(_p4(float(m), p) for m, p in zip(e["masas_iniciales_kg"], e["momentos_iniciales_kg_m_s"]))
    W = math.sqrt(ini[0] ** 2 - float(ini[1:] @ ini[1:]))
    beta = ini[1:] / ini[0]
    salida = {"energia_total_J": float(ini[0]), "sqrt_s_J": W,
              "Q_J": (sum(map(float, e["masas_iniciales_kg"])) - sum(map(float, e["masas_finales_kg"]))) * C0 ** 2}
    inv = _boost(-beta)
    for i, (m, p) in enumerate(zip(e["masas_finales_kg"], e["momentos_finales_kg_m_s"])):
        q = inv @ _p4(float(m), p)
        salida[f"energia_cm_producto{i + 1}_J"] = float(q[0])
    return salida


@segundo("decaimiento_cascada_tres_cuerpos", "dos transformaciones de Lorentz sucesivas", 1e-7)
def cascada(e, v):
    M, mi, m1, m2, m3 = (float(e[c]) for c in ("masa_padre_kg", "masa_intermedia_kg", "masa_producto1_kg",
                                               "masa_producto2_kg", "masa_producto3_kg"))
    padre = _p4(M, e["momento_padre_kg_m_s"])

    def direccion(th, ph, madre):
        # base declarada: z según el momento de la madre; x, el eje cartesiano menos alineado con z
        z = madre / np.linalg.norm(madre) if np.linalg.norm(madre) else np.array([0.0, 0.0, 1.0])
        eje = np.eye(3)[int(np.argmin(np.abs(z)))]
        x = eje - (eje @ z) * z
        x = x / np.linalg.norm(x)
        return math.sin(th) * math.cos(ph) * x + math.sin(th) * math.sin(ph) * np.cross(z, x) + math.cos(th) * z

    p = _pcm(M * C0 ** 2, m1, mi)
    n = direccion(float(e["angulo1_cm_rad"]), float(e["azimut1_rad"]), padre[1:])
    L = _boost(padre[1:] / padre[0])
    uno, inter = L @ _p4(m1, p * n / C0), L @ _p4(mi, -p * n / C0)
    q = _pcm(mi * C0 ** 2, m2, m3)
    n2 = direccion(float(e["angulo2_cm_rad"]), float(e["azimut2_rad"]), inter[1:])
    L2 = _boost(inter[1:] / inter[0])
    dos_, tres_ = L2 @ _p4(m2, q * n2 / C0), L2 @ _p4(m3, -q * n2 / C0)
    salida = {"energia_intermedia_lab_J": float(inter[0])}
    for i, x in ((1, uno), (2, dos_), (3, tres_)):
        salida[f"energia_producto{i}_lab_J"] = float(x[0])
        salida[f"momento_producto{i}_x_kg_m_s"] = float(x[1]) / C0
    return salida


# ── Histéresis ──────────────────────────────────────────────────────────────
@segundo("histeresis_play_preisach_elemental", "último cruce de umbral de cada relé en la historia", 1e-9)
def preisach(e, v):
    H = np.array(e["historia_campo_T"], float)
    c = np.array(e["anchos_coercitivos_T"], float)
    w = np.array(e["pesos_hysterones"], float)
    Ms = float(e["magnetizacion_saturacion_A_m"])
    marcas = np.where(H[:, None] > c, 1, np.where(H[:, None] < -c, -1, 0))
    filas = np.maximum.accumulate(np.where(marcas != 0, np.arange(len(H))[:, None], -1), axis=0)
    estados = np.where(filas < 0, -1, marcas[np.maximum(filas, 0), np.arange(len(c))])
    M = Ms * (estados @ w) / w.sum()
    previo = np.vstack([-np.ones(len(c)), estados[:-1]])
    return {"magnetizacion_final_A_m": float(M[-1]), "magnetizacion_relativa_final": float(M[-1] / Ms),
            "numero_conmutaciones": float(np.sum(estados != previo)),
            "trabajo_neto_historia_J_m3": float(H @ np.diff(np.concatenate(([-Ms], M))))}


@segundo("histeresis_preisach_campo_medio", "relajación relé a relé hasta el equilibrio", 1e-9)
def campo_medio(e, v):
    c = [float(x) for x in e["anchos_coercitivos_T"]]
    w = [float(x) for x in e["pesos_hysterones"]]
    Ms, lam = float(e["magnetizacion_saturacion_A_m"]), float(e["acoplamiento_campo_medio_T_por_A_m"])
    s = [-1] * len(c)
    M = lambda: Ms * sum(a * b for a, b in zip(w, s)) / sum(w)  # noqa: E731
    previa, trabajo = -Ms, 0.0
    for H in map(float, e["historia_campo_T"]):
        for _ in range(4 * len(c) + 4):
            u = H + lam * M()
            cambia = [i for i, (si, ci) in enumerate(zip(s, c)) if (u > ci and si < 0) or (u < -ci and si > 0)]
            if not cambia:
                break
            s[cambia[0]] *= -1
        else:
            return {}
        trabajo += H * (M() - previa)
        previa = M()
    return {"magnetizacion_final_A_m": M(), "trabajo_neto_historia_J_m3": trabajo}


@segundo("calculadora_fisica_nuclear_i_particules", "energía de enlace evaluada en AME2020 para ese nucleido", 1e-4)
def enlace_ame(e, v):
    if str(e["modo"]).lower() != "defecto_masa" or "masa_nucleo_u" not in e:
        return {}
    A, Z = int(e["A_nucleones"]), int(e["Z_protones"])
    try:
        atomo_u = A + _ame.entrada_nucleido(A, Z)["exceso_masa_keV"] / 931494.10242
        B = _ame.energia_enlace_keV(A, Z) / 1000.0
    except ValueError:
        return {}
    # la masa dada debe ser la nuclear de ese nucleido (átomo menos electrones); si no, no aplica
    if abs(float(e["masa_nucleo_u"]) - (atomo_u - Z * 5.48579909065e-4)) > 2e-6:
        return {}
    return {"energia_enlace_total_MeV": B, "energia_enlace_por_nucleon_MeV": B / A,
            "defecto_masa_u": B / 931.49410242}
