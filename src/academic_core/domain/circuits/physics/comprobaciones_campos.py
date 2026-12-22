# SPDX-License-Identifier: MIT
"""Comprobaciones independientes: gravitación, electromagnetismo básico, magnetostática e inducción.

Cada función recibe la entrada normalizada ``e`` y los resultados ``v`` y vuelve a obtenerlos por
otra relación (inversa, balance o cuadratura). Devuelve ``True`` si cuadran.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.comprobaciones_base import (
    EPS0, MU0, PI, _cte, area_de, cerca, cruz, nulo, punto, simpson,
)


def _gradiente(potencial, p, h):
    g = []
    for i in range(len(p)):
        a, b = list(p), list(p)
        a[i] += h
        b[i] -= h
        g.append((potencial(a) - potencial(b)) / (2 * h))
    return g


def _campo_potencial(fuentes, p, campo, k):
    """``campo`` debe ser −∇(Σ k·q/r), calculado por diferencias centradas."""
    def phi(x):
        return sum(k * q / math.dist(x, pos) for q, pos in fuentes)
    h = 1e-5 * min(math.dist(p, pos) for _, pos in fuentes)
    grad = _gradiente(phi, p, h)
    norma = math.sqrt(punto(campo, campo))
    return all(abs(-g - c) <= 1e-5 * max(norma, 1e-300) for g, c in zip(grad, campo))


def gravitacion(e, v):
    fuentes = [(float(c["m_kg"] if "m_kg" in c else c["m"]), [float(x) for x in c["pos"]]) for c in e["masas"]]
    p = [float(x) for x in v["punto_evaluacion"]]
    g = v["g_vector_m_s2"]
    # V = -ΣGm/r, g = -∇V  ⇒  g = -∇(Σ(-G)m/r)
    return _campo_potencial(fuentes, p, g, -_cte("G"))


def electrostatica(e, v):
    fuentes = [(float(c["q_C"] if "q_C" in c else c["q"]), [float(x) for x in c["pos"]]) for c in e["cargas"]]
    p = [float(x) for x in v["punto_evaluacion"]]
    ke = 1.0 / (4 * PI * EPS0)
    ke = float(e["Ke"]) if "Ke" in e else ke
    return _campo_potencial(fuentes, p, v["campo_E_vector_V_m"], ke)


def biot_movil(e, v):
    q = float(e["q"])
    u = [float(x) for x in e["v_vec"]]
    r = [float(x) for x in e["r_vec"]]
    b = (v["B_x_T"], v["B_y_T"], v["B_z_T"])
    norma_b, rm = math.sqrt(punto(b, b)), math.sqrt(punto(r, r))
    seno2 = punto(u, u) * punto(r, r) - punto(u, r) ** 2  # identidad de Lagrange
    return (nulo(punto(b, u), norma_b * math.sqrt(punto(u, u)))
            and nulo(punto(b, r), norma_b * rm)
            and cerca(norma_b * 4 * PI * rm**3 / MU0, abs(q) * math.sqrt(max(0.0, seno2)), 1e-7, 1e-300))


def espira_eje(e, v):
    n, i, r, z = (float(e[k]) for k in ("N", "I", "R", "z"))
    pasos, bz = 24, 0.0
    for k in range(pasos):
        a = 2 * PI * k / pasos
        dl = (-r * math.sin(a), r * math.cos(a), 0.0)
        sep = (-r * math.cos(a), -r * math.sin(a), z)
        bz += cruz(dl, sep)[2] / math.sqrt(punto(sep, sep)) ** 3
    return cerca(v["B_eix_T"], MU0 * n * i / (4 * PI) * bz * 2 * PI / pasos, ab=1e-300)


def _segmento(i, d, s1, s2):
    """Cuadratura de Biot-Savart de un hilo recto a distancia ``d``, en el ángulo u = atan(s/d)."""
    return MU0 * i / (4 * PI * d) * simpson(math.cos, math.atan(s1 / d), math.atan(s2 / d))


def segmento(e, v):
    i, r = float(e["I"]), float(e["R"])
    t1, t2 = math.radians(float(e["theta1_deg"])), math.radians(float(e["theta2_deg"]))
    return cerca(v["B_T"], MU0 * i / (4 * PI * r) * simpson(math.cos, t1, t2, 256), 1e-7, 1e-300)


def espira_cuadrada(e, v):
    i, lado = float(e["I"]), float(e["L"])
    uno = _segmento(i, lado / 2, -lado / 2, lado / 2)
    return cerca(v["B_total_T"], 4 * uno, 1e-7) and cerca(v["B_per_costat_T"], uno, 1e-7)


def poligono(e, v):
    n, i, ap = int(e["N"]), float(e["I"]), float(e["R"])
    medio = ap * math.tan(PI / n)
    return cerca(v["B_poligon_T"], n * _segmento(i, ap, -medio, medio), 1e-7)


def ampere_cilindro(e, v):
    i, radio, r = float(e["I"]), float(e["R"]), float(e["r"])
    j = i / (PI * radio**2)
    encerrada = simpson(lambda s: j * 2 * PI * s, 0.0, min(r, radio))
    return (cerca(v["corrent_tancat_A"], encerrada, ab=1e-300)
            and cerca(v["B_T"] * 2 * PI * r, MU0 * encerrada, ab=1e-300))


def solenoide_finito(e, v):
    n, largo, r, i, z = (float(e[k]) for k in ("N", "L", "R", "I", "z"))
    densidad = n / largo

    def b(x):
        return _segmento_solenoide(densidad, i, r, x - largo / 2, x + largo / 2)

    return (cerca(v["B_z_T"], b(z), 1e-7, 1e-300) and cerca(v["B_centro_T"], b(0.0), 1e-7)
            and cerca(v["B_extremo_T"], b(largo / 2), 1e-7))


def _segmento_solenoide(n, i, r, a, b):
    """Suma de espiras: ∫ μ0·n·I·R²/(2(R²+s²)^{3/2}) ds, con s = R·tan u."""
    return MU0 * n * i / 2 * simpson(math.cos, math.atan(a / r), math.atan(b / r))


def alternador(e, v):
    w = v["omega_rad_s"]
    flujo = float(e["num_espiras_N"]) * float(e["B_T"]) * float(e["area_espira_S_m2"])
    h = 1e-6 / w
    t = PI / (2 * w)
    pico = abs(flujo * math.cos(w * (t + h)) - flujo * math.cos(w * (t - h))) / (2 * h)
    eficaz = math.sqrt(sum((v["fem_pico_V"] * math.sin(2 * PI * k / 8)) ** 2 for k in range(8)) / 8)
    return cerca(abs(v["fem_pico_V"]), pico, 1e-6) and cerca(abs(v["fem_eficaz_rms_V"]), eficaz)


def rails(e, v):
    f, i = v["forca_frenat_N"], v["corrent_A"]
    r, vel = float(e["R"]), float(e["v"])
    return cerca(f * vel, i * i * r, ab=1e-300) and cerca(f, i * float(e["l"]) * float(e["B"]), ab=1e-300)


def generador(e, v):
    f = v["frequencia_Hz"]
    w = v["omega_rad_s"]
    flujo = float(e["N"]) * float(e["B"]) * area_de(e)
    h = 1e-6 / w
    pico = abs(flujo * math.sin(w * h) - flujo * math.sin(-w * h)) / (2 * h)
    return cerca(w, 2 * PI * f) and cerca(v["fem_max_V"], pico, 1e-6) and cerca(
        v["fem_rms_V"] ** 2 * 2, v["fem_max_V"] ** 2)


def bobina_integrador(e, v):
    theta = math.radians(float(e["angle_deg"]))
    nba = float(e["N"]) * float(e["B"]) * area_de(e)
    flujo = simpson(lambda x: nba * math.sin(x), 0.0, theta, 256)  # ∫ fem dt
    return cerca(v["Delta_Phi_Wb"], flujo, 1e-6, 1e-15) and cerca(
        v["Q_total_C"] * float(e["R_circuit"]), flujo, 1e-6, 1e-15)


def auto_toroide(e, v):
    n, a, b, h = (float(e[k]) for k in ("N", "a", "b", "H"))
    cortes = max(1, math.ceil(math.log2(b / a)))  # por octavas: 1/r varía mucho cerca de a
    razon = (b / a) ** (1 / cortes)
    flujo = sum(simpson(lambda r: MU0 * n / (2 * PI * r) * h, a * razon**k, a * razon ** (k + 1), 64)
                for k in range(cortes))
    return cerca(v["L_H"], n * flujo, 1e-6)


def _rk4(f, y, t, pasos=400):
    h = t / pasos
    for _ in range(pasos):
        k1 = f(y)
        k2 = f(y + h * k1 / 2)
        k3 = f(y + h * k2 / 2)
        k4 = f(y + h * k3)
        y += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    return y


def rl_establecimiento(e, v):
    ell, r, fem, t = (float(e[k]) for k in ("L", "R", "fem", "t"))
    final = fem / r
    i = final if t * r / ell > 30 else _rk4(lambda i: (fem - r * i) / ell, 0.0, t)
    return cerca(v["I_t_A"], i, 1e-6, 1e-12) and cerca(v["V_L_V"] + v["V_R_V"], fem, ab=1e-12)


def rl_desconexion(e, v):
    ell, r, i0, t = (float(e[k]) for k in ("L", "R", "I0", "t"))
    i = 0.0 if t * r / ell > 30 else _rk4(lambda i: -r * i / ell, i0, t)
    calor = v["energia_dissipada_J"]
    return (cerca(v["I_t_A"], i, 1e-6, 1e-9 * abs(i0))
            and cerca(v["energia_restant_J"] + calor, ell * i0 * i0 / 2, ab=1e-15))


def semicirculo(e, v):
    r = float(e["R"])
    momento = simpson(math.sin, 0.0, PI, 256) * simpson(lambda s: s * s, 0.0, r)
    return cerca(v["y_CM"], momento / (PI * r * r / 2), 1e-7)


def konig(e, v):
    m, r, w = float(e["m_particula"]), float(e["R"]), float(e["omega_z"])
    rc = [float(x) for x in e["r_CM"]]
    vc = [float(x) for x in e["v_CM"]]
    total = [0.0, 0.0, 0.0]
    for signo in (1.0, -1.0):
        pos = (rc[0], rc[1] + signo * r, rc[2])
        vel = (vc[0] - signo * w * r, vc[1], vc[2])
        total = [a + m * b for a, b in zip(total, cruz(pos, vel))]
    escala = max(1.0, max(map(abs, total)))
    return all(abs(a - b) <= 1e-9 * escala for a, b in zip(total, v["L_total_SLAB"]))


def inercia(e, v):
    tipo, m = str(e["tipo"]), float(e["M"])
    p = {k: float(e[k]) for k in ("R", "L", "a", "b", "R1", "R2") if k in e}
    q = lambda f, a, b: simpson(f, a, b, 128)  # noqa: E731
    if tipo in ("barra_centro", "barra_extremo"):
        lo = -p["L"] / 2 if tipo == "barra_centro" else 0.0
        momento = q(lambda x: x * x, lo, lo + p["L"]) / p["L"]
    elif tipo in ("disco_eje", "cilindro_macizo_eje"):
        momento = q(lambda r: r**3, 0, p["R"]) / q(lambda r: r, 0, p["R"])
    elif tipo == "disco_diametro":
        ang = q(lambda t: math.sin(t) ** 2, 0, 2 * PI) / (2 * PI)
        momento = ang * q(lambda r: r**3, 0, p["R"]) / q(lambda r: r, 0, p["R"])
    elif tipo == "cilindro_macizo_transversal":
        momento = p["R"] ** 2 / 4 + q(lambda z: z * z, -p["L"] / 2, p["L"] / 2) / p["L"]
    elif tipo == "corteza_cilindrica":
        momento = q(lambda t: (p["R"] * math.cos(t)) ** 2 + (p["R"] * math.sin(t)) ** 2, 0, 2 * PI) / (2 * PI)
    elif tipo == "cilindro_hueco":
        momento = q(lambda r: r**3, p["R1"], p["R2"]) / q(lambda r: r, p["R1"], p["R2"])
    elif tipo == "esfera_maciza":
        momento = q(lambda r: 2 / 3 * r**4, 0, p["R"]) / q(lambda r: r * r, 0, p["R"])
    elif tipo == "esfera_hueca":
        momento = q(lambda t: (p["R"] * math.sin(t)) ** 2 * math.sin(t), 0, PI) / 2
    elif tipo == "lamina_delgada":
        momento = sum(q(lambda x: x * x, -p[k] / 2, p[k] / 2) / p[k] for k in ("a", "b"))
    elif tipo == "cono_eje":
        momento = q(lambda z: (p["R"] * z) ** 4 / 2, 0, 1) / q(lambda z: (p["R"] * z) ** 2, 0, 1)
    else:
        return False
    clave = next(k for k in ("momento_inercia_I", "I", "I_kg_m2") if k in v)
    return cerca(v[clave], m * momento, 1e-6)


CAMPOS = {
    "gravitacion.superposicion": gravitacion,
    "electromagnetismo.electrostatica": electrostatica,
    "biot_savart.carrega_mobil": biot_movil,
    "espira.circular.eix": espira_eje,
    "biot_savart.segment_rectilini": segmento,
    "espira.quadrada.centre": espira_cuadrada,
    "poligon.regular.camp": poligono,
    "ampere.cilindre_massis": ampere_cilindro,
    "solenoide.finit.biot_savart": solenoide_finito,
    "induccion.alternador": alternador,
    "fem.moviment.rails": rails,
    "generador.ca.sinusoidal": generador,
    "bobina.giratoria.integrador": bobina_integrador,
    "autoinduccio.toroide_rectangular": auto_toroide,
    "transitori.rl.establiment": rl_establecimiento,
    "transitori.rl.desconnexio": rl_desconexion,
    "integracion_doble_polar": semicirculo,
    "teorema_de_konig_y_particulas_directas": konig,
    "tablas_canonica_integracion_simetrica": inercia,
}
