# SPDX-License-Identifier: MIT
"""Comprobaciones independientes: gravitación, electromagnetismo básico, magnetostática e inducción.

Cada función recibe la entrada normalizada ``e`` y los resultados ``v`` y vuelve a obtenerlos por
otra relación (inversa, balance o cuadratura). Devuelve ``True`` si cuadran.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.comprobaciones_base import (
    C, EPS0, MU0, PI, _cte, area_de, cerca, cruz, nulo, punto, simpson,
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


def _fuerza(e, v, factor, velocidad):
    th = math.radians(float(e["theta_deg"]))
    u = (velocidad, 0.0, 0.0)
    b = (float(e["B"]) * math.cos(th), float(e["B"]) * math.sin(th), 0.0)
    f = cruz(u, b)
    return cerca(v["F_modul_N"], abs(factor) * math.sqrt(punto(f, f)), ab=1e-300)


def lorentz_particula(e, v):
    return _fuerza(e, v, float(e["q"]), float(e["v"]))


def lorentz_hilo(e, v):
    return _fuerza(e, v, float(e["I"]), float(e["L"]))


def thomson_medida(e, v):
    t1 = float(e["x1"]) / v["v0_m_s"]
    a = v["relacio_qm_C_kg"] * float(e["E"])
    return cerca(0.5 * a * t1**2 + a * t1 * float(e["x2"]) / v["v0_m_s"], float(e["delta_y"]))


def thomson_teorica(e, v):
    a = abs(float(e["q"])) / float(e["m"]) * float(e["E"])
    t1, t2 = float(e["x1"]) / v["v0_m_s"], float(e["x2"]) / v["v0_m_s"]
    return cerca(v["delta_y_total_m"], a * (t1 * t1 / 2 + t1 * t2), ab=1e-300)


def dipolo_espira(e, v):
    mu_b = v["moment_dipolar_mu_A_m2"] * float(e["B"])
    return cerca(math.hypot(v["parell_torsio_tau_N_m"], v["energia_potencial_U_J"]), abs(mu_b))


def _hall(e, v, n, vh):
    q = float(e["q"])
    t = float(e["gruix_t"] if "gruix_t" in e else e["t"])
    w = float(e["amplada_w"] if "amplada_w" in e else e["w"])
    vd = v["velocitat_deriva_vd_m_s"]
    # la corriente vuelve a salir de n·q·v_d·(w·t) y el campo Hall equilibra: V_H = v_d·B·w
    return (cerca(abs(n * q * vd * w * t), abs(float(e["I"])), 1e-9)
            and cerca(abs(vh), abs(vd * float(e["B"]) * w), 1e-9))


def hall_densidad(e, v):
    return _hall(e, v, v["densitat_portadors_n_m3"], float(e["VH"]))


def hall_voltaje(e, v):
    return _hall(e, v, float(e["n"]), v["voltatge_Hall_V"])


def divisor_vacio(e, v):
    vin, r1, r2 = float(e["Vin"]), float(e["R1"]), float(e["R2"])
    vo = v["Vout_en_buit_V"] if "Vout_en_buit_V" in v else v["Vout_V"]
    return cerca((vin - vo) / r1, vo / r2, ab=1e-15)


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


def hilo_infinito(e, v):
    return cerca(v["B_T"] * 2 * PI * float(e["R"]), MU0 * abs(float(e["I"])))


def espira_cuadrada(e, v):
    i, lado = float(e["I"]), float(e["L"])
    uno = _segmento(i, lado / 2, -lado / 2, lado / 2)
    return cerca(v["B_total_T"], 4 * uno, 1e-7) and cerca(v["B_per_costat_T"], uno, 1e-7)


def poligono(e, v):
    n, i, ap = int(e["N"]), float(e["I"]), float(e["R"])
    medio = ap * math.tan(PI / n)
    return cerca(v["B_poligon_T"], n * _segmento(i, ap, -medio, medio), 1e-7)


def balanza(e, v):
    i, d, lado, g = (float(e[k]) for k in ("I", "distancia", "L", "g"))
    fuerza = i * lado * (MU0 * i / (2 * PI * d))
    return cerca(v["massa_equilibri_kg"] * g, fuerza) and cerca(v["forca_repulsio_N"], fuerza)


def ampere_cilindro(e, v):
    i, radio, r = float(e["I"]), float(e["R"]), float(e["r"])
    j = i / (PI * radio**2)
    encerrada = simpson(lambda s: j * 2 * PI * s, 0.0, min(r, radio))
    return (cerca(v["corrent_tancat_A"], encerrada, ab=1e-300)
            and cerca(v["B_T"] * 2 * PI * r, MU0 * encerrada, ab=1e-300))


def ampere_toroide(e, v):
    n, i, r = float(e["N"]), float(e["I"]), float(e["r"])
    encerrada = n * i if v["ubicacio_interior"] else 0.0
    return cerca(v["B_T"] * 2 * PI * r, MU0 * encerrada, ab=1e-300)


def ampere_lamina(e, v):
    largo = 2.0  # circuito rectangular que abraza la lámina
    return cerca(2 * v["B_T"] * largo, MU0 * abs(float(e["js"])) * largo)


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


def curie(e, v):
    t, b, mu, n = (float(e[k]) for k in ("T", "B_app", "mu_atom", "n_atom"))
    constante = MU0 * n * mu * mu / (3 * _cte("k_B"))  # ley de Curie: χ·T = C
    chi = v["susceptibilitat_chi_m"]
    return cerca(chi * t, constante) and cerca(v["magnetitzacio_M_A_m"], chi * b / MU0)


def hilos(e, v):
    d = float(e["distancia_d_m"])
    i1, i2 = float(e["I1_A"]), float(e["I2_A"])
    b1 = MU0 * i1 / (2 * PI * d)
    return cerca(v["campo_B_hilo1_T"] * 2 * PI * d, MU0 * i1) and cerca(
        abs(v["fuerza_por_longitud_N_m"]), abs(i2 * b1))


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


def auto_solenoide(e, v):
    n_total, largo = float(e["N"]), float(e["l"])
    km = float(e["Km"]) if "Km" in e else 1.0
    seccion = PI * float(e["radi"]) ** 2 if "radi" in e else float(e["A"] if "A" in e else e["area"])
    b_por_amperio = km * MU0 * n_total / largo
    return cerca(v["L_H"], n_total * b_por_amperio * seccion)  # enlace de flujo por amperio


def auto_toroide(e, v):
    n, a, b, h = (float(e[k]) for k in ("N", "a", "b", "H"))
    cortes = max(1, math.ceil(math.log2(b / a)))  # por octavas: 1/r varía mucho cerca de a
    razon = (b / a) ** (1 / cortes)
    flujo = sum(simpson(lambda r: MU0 * n / (2 * PI * r) * h, a * razon**k, a * razon ** (k + 1), 64)
                for k in range(cortes))
    return cerca(v["L_H"], n * flujo, 1e-6)


def auto_coaxial(e, v):
    a, b = float(e["r1"]), float(e["r2"])
    flujo = simpson(lambda u: MU0 / (2 * PI), math.log(a), math.log(b))  # u = ln r
    return cerca(v["L_per_metre_H_m"], flujo)


def mutua_coaxial(e, v):
    r1, r2 = float(e["r1"]), float(e["r2"])
    n2_total, n1 = float(e["N2"]), float(e["N1"]) / float(e["l"])
    enlace = n2_total * MU0 * n1 * PI * r1**2
    return cerca(v["M_H"], enlace) and cerca(v["coeficient_acoblament_k"], r1 / r2)


def energia_inductor(e, v):
    ell, i = float(e["L"]), float(e["I"])
    return cerca(v["energia_magnetica_J"], simpson(lambda x: ell * x, 0.0, i), ab=1e-300)


def densidad_energia(e, v):
    b, campo, vol = float(e["B"]), float(e["E"]), float(e["volum"])
    um = simpson(lambda x: x / MU0, 0.0, b)
    ue = simpson(lambda x: EPS0 * x, 0.0, campo)
    return (cerca(v["densitat_magnetica_J_m3"], um, ab=1e-300)
            and cerca(v["densitat_electrica_J_m3"], ue, ab=1e-300)
            and cerca(v["energia_volum_J"], (um + ue) * vol, ab=1e-300))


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


def fluxon(e, v):
    return cerca(v["flux_total_Wb"], int(e["n"]) * _cte("h") / (2 * _cte("e")), 1e-8)


def desplazamiento(e, v):
    radio, i, r = float(e["R_placa"]), float(e["I"]), float(e["r"])
    encerrada = i * min(1.0, (r / radio) ** 2)
    return cerca(v["Id_encerrada_r_A"], encerrada, ab=1e-300) and cerca(
        v["B_T"] * 2 * PI * r, MU0 * encerrada, ab=1e-300)


def bimetal_serie(e, v):
    largo, sigma, i = float(e["l"]), float(e["sigma"]), float(e["I"])
    resistencia = sum(largo / (sigma * PI * float(e[k]) ** 2) for k in ("R1", "R2"))
    return cerca(v["Delta_V_total_V"], i * resistencia)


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
    "lorentz.particula.escalar": lorentz_particula,
    "lorentz.fil.escalar": lorentz_hilo,
    "thomson.qm.mesura": thomson_medida,
    "thomson.desviacio.teorica": thomson_teorica,
    "dipol.magnetic.espira": dipolo_espira,
    "efecte.hall.densitat_n": hall_densidad,
    "efecte.hall.voltatge": hall_voltaje,
    "divisor.tensio.buit": divisor_vacio,
    "biot_savart.carrega_mobil": biot_movil,
    "espira.circular.eix": espira_eje,
    "biot_savart.segment_rectilini": segmento,
    "fil.infinitament.llarg": hilo_infinito,
    "espira.quadrada.centre": espira_cuadrada,
    "poligon.regular.camp": poligono,
    "balanca.corrent.equilibri": balanza,
    "ampere.cilindre_massis": ampere_cilindro,
    "ampere.toroide": ampere_toroide,
    "ampere.lamina_plana": ampere_lamina,
    "solenoide.finit.biot_savart": solenoide_finito,
    "magnetisme.curie.paramagnetisme": curie,
    "magnetismo.hilos": hilos,
    "induccion.alternador": alternador,
    "fem.moviment.rails": rails,
    "generador.ca.sinusoidal": generador,
    "bobina.giratoria.integrador": bobina_integrador,
    "autoinduccio.solenoide": auto_solenoide,
    "autoinduccio.toroide_rectangular": auto_toroide,
    "autoinduccio.cable_coaxial": auto_coaxial,
    "inductancia.mutua.coaxial": mutua_coaxial,
    "energia.magnetica.inductor": energia_inductor,
    "densitat.energia.electromagnetica": densidad_energia,
    "transitori.rl.establiment": rl_establecimiento,
    "transitori.rl.desconnexio": rl_desconexion,
    "superconductor.fluxo": fluxon,
    "ampere_maxwell.corrent_desplacament": desplazamiento,
    "barretes.serie.seccio_variable": bimetal_serie,
    "integracion_doble_polar": semicirculo,
    "teorema_de_konig_y_particulas_directas": konig,
    "tablas_canonica_integracion_simetrica": inercia,
}
