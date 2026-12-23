# SPDX-License-Identifier: MIT
"""Montajes de mecánica, fluidos, termodinámica y materia."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


_CASTELLANO = {"absorbent": "absorbente", "reflectora": "reflectora", "reflectant": "reflectante"}


def _superficie(entrada) -> str:
    nombre = str(entrada["superficie"])
    return _CASTELLANO[nombre] if nombre in _CASTELLANO else nombre


def _datos(lienzo, filas, x=450, y=120) -> None:
    for i, (texto, color) in enumerate(filas):
        lienzo.texto(x, y + 24 * i, texto, color)


def volumen_control(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(220, 140, 200, 150, "#eef2f7", NEGRO, 2, "volumen de control", True)
    lienzo.flecha(80, 215, 218, 215, AZUL, nombre="entrada")
    lienzo.flecha(422, 215, 560, 215, ROJO, nombre="salida")
    Q = entrada["Q_dot_W"] if "Q_dot_W" in entrada else entrada["calor_suministrado_W"]
    W = entrada["W_dot_W"] if "W_dot_W" in entrada else entrada["trabajo_producido_W"]
    # cada flecha sigue el signo: calor positivo entra, trabajo positivo sale
    if Q:
        lienzo.flecha(*((320, 60, 320, 138) if Q > 0 else (320, 138, 320, 60)), NARANJA, nombre="calor")
    if W:
        lienzo.flecha(*((320, 292, 320, 370) if W > 0 else (320, 370, 320, 292)), VERDE, nombre="trabajo")
    m = (entrada["mdot_in_kg_s"] if "mdot_in_kg_s" in entrada else v["flujo_masa_entrada_kg_s"])
    lienzo.texto(330, 90, f"calor {'que entra' if Q >= 0 else 'que sale'}: {numero(abs(Q), 'W')}", NARANJA)
    lienzo.texto(330, 345, f"trabajo {'que sale' if W >= 0 else 'que entra'}: {numero(abs(W), 'W')}", VERDE)
    lienzo.texto(90, 200, f"entra {numero(m, 'kg/s')}", AZUL)
    lienzo.texto(450, 200, "sale", ROJO)
    if "h_out_J_kg" in v:
        lienzo.texto(450, 240, f"h = {numero(v['h_out_J_kg'], 'J/kg')}", ROJO)
    lienzo.texto(320, 220, "volumen de control", GRIS, ancla="middle")
    return lienzo.esquema("Balance en un volumen de control", "Masa y energía que entran y salen.",
                          "Cada flecha apunta en el sentido real del intercambio.")


def exergia(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(230, 160, 180, 110, "#eef2f7", NEGRO, 2, "proceso")
    if "exergia_entrada_J" in entrada:
        ent, sal = entrada["exergia_entrada_J"], entrada["exergia_salida_J"]
        W, I = entrada["trabajo_util_J"], v["destruccion_exergia_J"]
        lienzo.flecha(70, 215, 228, 215, AZUL, nombre="entra")
        lienzo.flecha(412, 215, 560, 215, ROJO, nombre="sale")
        lienzo.flecha(320, 158, 320, 70, VERDE, nombre="trabajo")
        lienzo.flecha(320, 272, 320, 350, GRIS, nombre="destruida")
        lienzo.texto(80, 200, numero(ent, "J"), AZUL)
        lienzo.texto(470, 200, numero(sal, "J"), ROJO)
        lienzo.texto(330, 90, f"trabajo {numero(W, 'J')}", VERDE)
        lienzo.texto(330, 340, f"destruida {numero(I, 'J')}", GRIS)
        texto = f"De {numero(ent, 'J')} se destruyen {numero(I, 'J')}."
    else:
        lienzo.flecha(70, 215, 228, 215, ROJO, nombre="corriente")
        lienzo.flecha(412, 215, 560, 215, AZUL, nombre="ambiente")
        lienzo.texto(80, 200, f"{numero(entrada['T_K'], 'K')}, {numero(entrada['p_Pa'], 'Pa')}", ROJO)
        lienzo.texto(430, 200, f"{numero(entrada['T0_K'], 'K')}, {numero(entrada['p0_Pa'], 'Pa')}", AZUL)
        lienzo.texto(320, 220, numero(v["exergia_total_J"], "J"), NEGRO, ancla="middle")
        texto = f"Trabajo máximo al llevar el gas al ambiente: {numero(v['exergia_total_J'], 'J')}."
    return lienzo.esquema("Exergía", texto, "Diagrama de flujos.")


def fuente_sonora(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 120.0, 215.0
    lienzo.circulo(cx, cy, 14, ROJO, NEGRO, nombre="fuente")
    for r in (60, 120, 180, 240, 300):
        lienzo.arco(cx, cy, r, -35, 35, AZUL)
    lienzo.circulo(cx + 300, cy, 8, VERDE, NEGRO, nombre="receptor")
    lienzo.linea(cx, cy + 40, cx + 300, cy + 40, GRIS, 1, True)
    r = entrada["distancia_m"]
    lienzo.texto(cx + 150, cy + 62, f"r = {numero(r, 'm')}", GRIS, ancla="middle")
    W = entrada["potencia_acustica_W"] if "potencia_acustica_W" in entrada else v["potencia_fuente_W"]
    nivel = v["nivel_intensidad_dB"] if "nivel_intensidad_dB" in v else v["nivel_presion_dB"]
    lienzo.texto(cx, cy - 30, f"fuente {numero(W, 'W')}", ROJO, ancla="middle")
    _datos(lienzo, [(numero(nivel, "dB"), VERDE), (f"I = {numero(v['intensidad_I_W_m2'] if 'intensidad_I_W_m2' in v else v['intensidad_W_m2'], 'W/m²')}", NEGRO)], 470, 200)
    return lienzo.esquema("Fuente sonora", f"A {numero(r, 'm')} el nivel es {numero(nivel, 'dB')}.",
                          "Frentes de onda esféricos; la intensidad cae con el cuadrado de la distancia.")


def satelite(entrada, v) -> Esquema | None:
    if "radio_orbita_r_m" not in v:
        return None
    R, r = v["R_cuerpo_m"], v["radio_orbita_r_m"]
    lienzo, cx, cy = Lienzo(), 230.0, 215.0
    k = 160 / r
    lienzo.circulo(cx, cy, R * k, "#cfe2f9", AZUL, 2, nombre="planeta")
    lienzo.circulo(cx, cy, r * k, color=GRIS, grosor=1.4, nombre="órbita")
    lienzo.circulo(cx + r * k, cy, 8, ROJO, NEGRO, nombre="satélite")
    lienzo.flecha(cx + r * k, cy, cx + r * k - 60, cy, NARANJA, nombre="g")
    lienzo.flecha(cx + r * k, cy, cx + r * k, cy - 75, VERDE, nombre="v")
    _datos(lienzo, [(f"altura {numero(v['altura_h_km'], 'km')}", NEGRO), (f"g = {numero(v['gravedad_altura_gh_m_s2'], 'm/s²')}", NARANJA),
                    (f"r = {numero(r, 'm')}", GRIS)])
    return lienzo.esquema("Satélite en órbita circular", f"Órbita a {numero(v['altura_h_km'], 'km')} de altura.",
                          "Radios del planeta y de la órbita a escala.")


def plano_rodante(entrada, v) -> Esquema:
    if "angulo_plano_deg" in entrada:
        theta = entrada["angulo_plano_deg"]
        filas = [(f"a = {numero(v['aceleracion_centro_masas_m_s2'], 'm/s²')}", NEGRO),
                 (f"Fr = {numero(v['fuerza_rozamiento_N'], 'N')}", VERDE),
                 ("desliza" if v["desliza"] else "rueda sin deslizar", GRIS)]
        forma = entrada["geometria"].replace("_", " ")
    else:
        theta = 30.0
        filas = [(f"v = {numero(v['v_CM'], 'm/s')} al bajar {numero(entrada['h'], 'm')}", NEGRO),
                 (f"ω = {numero(v['velocidad_angular_omega'], 'rad/s')}", NEGRO)]
        forma = entrada["tipo"].replace("_", " ")
    a = math.radians(theta)
    largo = min(360 / math.cos(a), 250 / math.sin(a) if a > 0 else 360)
    x0, y0 = 60.0, 350.0 - largo * math.sin(a)
    x1, y1 = x0 + largo * math.cos(a), 350.0
    lienzo = Lienzo()
    lienzo.poligono([(x0, y0), (x1, y1), (x0, y1)], "#eeeeee", NEGRO, 2, nombre="plano")
    r = 30.0
    px = x0 + 0.4 * largo * math.cos(a) + r * math.sin(a)
    py = y0 + 0.4 * largo * math.sin(a) - r * math.cos(a)
    lienzo.circulo(px, py, r, "#e3eefb", AZUL, 2.5, nombre=forma)
    lienzo.flecha(px, py, px + 80 * math.cos(a), py + 80 * math.sin(a), ROJO, nombre="v")
    if "angulo_plano_deg" in entrada:
        lienzo.arco(x1, y1, 45, 180 - theta, 180, NEGRO, numero(theta, "°"), 14)
    _datos(lienzo, filas, 430, 80)
    return lienzo.esquema("Rodadura en un plano inclinado", f"{forma} que baja rodando.",
                          "Ángulo a escala." if "angulo_plano_deg" in entrada else
                          "La pendiente es ilustrativa: la velocidad solo depende de la altura.")


def despegue(entrada, v) -> Esquema:
    alpha = v["angulo_despegue_rad"]
    lienzo, cx, cy, R = Lienzo(), 220.0, 300.0, 170.0
    lienzo.linea(30, cy + R * 0.35, 610, cy + R * 0.35, GRIS, 1, True)
    lienzo.arco(cx, cy, R, 0, 180, NEGRO)
    px, py = cx + R * math.cos(alpha), cy - R * math.sin(alpha)
    lienzo.circulo(cx, cy - R, 9, GRIS, NEGRO, nombre="salida")
    lienzo.circulo(px, py, 9, ROJO, NEGRO, nombre="despegue")
    lienzo.linea(cx, cy, px, py, GRIS, 1, True)
    lienzo.linea(cx, cy, cx + R, cy, GRIS, 1, True)
    lienzo.arco(cx, cy, 50, 0, math.degrees(alpha), NEGRO, numero(math.degrees(alpha), "°"), 16)
    lienzo.flecha(px, py, px + 90 * math.sin(alpha), py + 90 * math.cos(alpha), VERDE, nombre="vc")
    _datos(lienzo, [(f"vc = {numero(v['velocidad_despegue_vc_m_s'], 'm/s')}", VERDE),
                    (f"r = {numero(entrada['r'], 'm')}", GRIS)], 440, 110)
    return lienzo.esquema("Despegue de una superficie cilíndrica", f"Se separa a "
                          f"{numero(math.degrees(alpha), '°')} sobre la horizontal con "
                          f"{numero(v['velocidad_despegue_vc_m_s'], 'm/s')}.", "Ángulo a escala; velocidad tangente.")


def pared_movil(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(420, 70, 40, 290, "#999999", NEGRO, 2, "cuerpo pesado")
    mayor = max(v["celeridad_inicial"], v["celeridad_final"]) or 1.0
    k = 150 / mayor
    cx, cy = 418.0, 215.0
    for vx, vy, x0, y0, color, nombre in ((entrada["v_xi"], entrada["v_yi"], cx - entrada["v_xi"] * k,
                                            cy + entrada["v_yi"] * k, AZUL, "antes"),
                                           (v["v_xf"], v["v_yf"], cx, cy, ROJO, "después")):
        lienzo.flecha(x0, y0, x0 + vx * k, y0 - vy * k, color, nombre, nombre=nombre)
    if entrada["V0_x"]:
        lienzo.flecha(465, 215, 465 + 60 * math.copysign(1, entrada["V0_x"]), 215, NEGRO, "V0", nombre="V0")
    lienzo.texto(40, 60, f"final ({numero(v['v_xf'])}; {numero(v['v_yf'])}) m/s", ROJO)
    return lienzo.esquema("Choque contra un cuerpo muy pesado", f"La componente normal se invierte; la celeridad "
                          f"pasa a {numero(v['celeridad_final'], 'm/s')}.", "Velocidades a escala.")


def dos_masas_muelle(entrada, v) -> Esquema | None:
    if entrada["modo"] != "resorte_acoplado":
        return None
    lienzo = Lienzo()
    lienzo.linea(40, 260, 600, 260, NEGRO, 3)
    lienzo.rect(130, 190, 80, 70, "#e3eefb", AZUL, nombre="m1")
    lienzo.rect(400, 160, 110, 100, "#fde9d0", NARANJA, nombre="m2")
    puntos = [(210 + 190 * i / 16, 225 + (0 if i in (0, 16) else 10 if i % 2 else -10)) for i in range(17)]
    lienzo.curva(puntos, NEGRO, 1.6, nombre="muelle")
    lienzo.texto(170, 232, numero(entrada["m1"], "kg"), AZUL, ancla="middle")
    lienzo.texto(455, 215, numero(entrada["m2"], "kg"), NARANJA, ancla="middle")
    lienzo.texto(305, 195, f"k = {numero(entrada['k'], 'N/m')}", NEGRO, ancla="middle")
    lienzo.flecha(150, 150, 90, 150, AZUL, nombre="v1")
    lienzo.flecha(470, 130, 500, 130, NARANJA, nombre="v2")
    lienzo.texto(320, 330, f"μ = {numero(v['masa_reducida_mu'], 'kg')}, T = {numero(v['periodo_T'], 's')}", VERDE,
                 ancla="middle")
    return lienzo.esquema("Dos masas unidas por un muelle", f"Oscilan en sentidos opuestos con periodo "
                          f"{numero(v['periodo_T'], 's')}; el centro de masas no se mueve.",
                          "Flechas proporcionales a la velocidad máxima de cada masa.")


def konig(entrada, v) -> Esquema | None:
    ps = entrada["particulas"]
    if not ps or len(ps) > 6:
        return None
    lienzo = Lienzo()
    mayor = max((math.hypot(p["v"][0], p["v"][1]) for p in ps), default=0.0) or 1.0
    masa = max(p["m"] for p in ps)
    for i, p in enumerate(ps):
        x = 130 + 380 * i / max(len(ps) - 1, 1)
        lienzo.circulo(x, 200, 10 + 16 * (p["m"] / masa) ** (1 / 3), "#e3eefb", AZUL, 2, nombre="partícula")
        lienzo.flecha(x, 200, x + 90 * p["v"][0] / mayor, 200 - 90 * p["v"][1] / mayor, ROJO, nombre="v")
        lienzo.texto(x, 260, f"m = {numero(p['m'], 'kg')}", AZUL, ancla="middle")
    lienzo.texto(320, 330, f"Ec = {numero(v['energia_cinetica_CM_orbital'], 'J')} del CM + "
                           f"{numero(v['energia_cinetica_interna_SCM'], 'J')} interna = "
                           f"{numero(v['energia_cinetica_total'], 'J')}", NEGRO, ancla="middle")
    return lienzo.esquema("Teorema de König", "La energía cinética es la del centro de masas más la relativa a él.",
                          "Velocidades a escala (plano xy); posiciones ilustrativas.")


def momento_sistema(entrada, v) -> Esquema | None:
    R, w = entrada["R"], entrada["omega_z"]
    rc = (list(entrada["r_CM"]) + [0.0, 0.0, 0.0])[:3]
    vc = (list(entrada["v_CM"]) + [0.0, 0.0, 0.0])[:3]
    if rc[2] or vc[2]:
        return None  # fuera del plano xy: la proyección engañaría
    # el mismo montaje que calcula el motor: barra paralela a y, girando en torno a z
    partes = [((rc[0], rc[1] + s * R), (vc[0] - s * w * R, vc[1])) for s in (1, -1)]
    pts = [(0.0, 0.0), (rc[0], rc[1])] + [p for p, _ in partes]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    margen = 0.6 * max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    ejes = Ejes(min(xs) - margen, max(xs) + margen, min(ys) - margen, max(ys) + margen, (60, 45, 580, 345),
                igual=True)
    lienzo = Lienzo()
    lienzo.linea(40, ejes.y(0), 600, ejes.y(0), GRIS, 1, nombre="eje x")
    lienzo.linea(ejes.x(0), 40, ejes.x(0), 355, GRIS, 1, nombre="eje y")
    lienzo.linea(*ejes.p(*partes[0][0]), *ejes.p(*partes[1][0]), color=NEGRO, grosor=2, nombre="barra")
    tope = max([math.hypot(*u) for _, u in partes] + [math.hypot(vc[0], vc[1])]) or 1.0
    for n, (p, u) in enumerate(partes, 1):
        x, y = ejes.p(*p)
        lienzo.circulo(x, y, 9, AZUL, NEGRO, nombre="partícula")
        lienzo.texto(x - 14, y + 4, f"{n}", AZUL, ancla="end")
        lienzo.flecha(x, y, x + 70 * u[0] / tope, y - 70 * u[1] / tope, AZUL, nombre=f"v{n}")
    cx, cy = ejes.p(rc[0], rc[1])
    lienzo.circulo(cx, cy, 5, NEGRO, NEGRO, nombre="CM")
    lienzo.flecha(ejes.x(0), ejes.y(0), cx, cy, GRIS, "r_CM", nombre="r_CM")
    lienzo.flecha(cx, cy, cx + 70 * vc[0] / tope, cy - 70 * vc[1] / tope, ROJO, "v_CM", nombre="v_CM")
    lienzo.texto(320, 390, f"ω = {numero(w, 'rad/s')}; L total en z = {numero(v['L_total_SLAB'][2], 'kg·m²/s')}",
                 NEGRO, ancla="middle")
    return lienzo.esquema("Momento angular de un sistema", "L total = L del centro de masas + L respecto a él.",
                          "Posiciones a escala; velocidades a escala entre sí.")


def circulacion(entrada, v) -> Esquema:
    a, c = entrada["a"], entrada["c"]
    lienzo, k = Lienzo(), 120.0
    x0, y0 = 240.0, 300.0
    p = {n: (x0 + x * k, y0 - y * k) for n, x, y in (("A", -1, 0), ("B", 2, 0), ("C", 2, 1), ("D", -1, 1))}
    lienzo.linea(40, y0, 600, y0, GRIS)
    lienzo.linea(x0, 370, x0, 80, GRIS)
    for u, w, t in (("A", "B", v["W_AB"]), ("B", "C", v["W_BC"]), ("C", "D", v["W_CD"]), ("D", "A", v["W_DA"])):
        lienzo.flecha(*p[u], *p[w], AZUL, nombre=u + w)
        mx, my = (p[u][0] + p[w][0]) / 2, (p[u][1] + p[w][1]) / 2
        lienzo.texto(mx, my - 8, f"W{u}{w} = {numero(t, 'J')}", ROJO, ancla="middle")
    for n, (x, y) in p.items():
        lienzo.texto(x, y + 20, n, NEGRO, ancla="middle")
    lienzo.texto(320, 390, f"F = {numero(c)}·x ĵ, a = {numero(a, 'm')}; total "
                           f"{numero(v['trabajo_cerrado_total'], 'J')}", NEGRO, ancla="middle")
    return lienzo.esquema("Circulación en un recorrido cerrado", f"El trabajo al dar la vuelta es "
                          f"{numero(v['trabajo_cerrado_total'], 'J')}: la fuerza no es conservativa.",
                          "Rectángulo a escala en unidades de a.")


def trayectoria(entrada, v) -> Esquema | None:
    if "cx2" in entrada:
        if entrada["modo"] != "trayectoria_cuadratica":
            return None
        t1, t2 = entrada["t1"], entrada["t2"]

        def pos(t):
            return entrada["cx2"] * t * t + entrada["cx1"] * t, entrada["cy2"] * t * t + entrada["cy1"] * t

        pie = f"trabajo = {numero(v['trabajo'], 'J')}"
    else:
        t1, t2 = 0.0, entrada["tiempo_s"]
        r, vel, ac = (entrada["posicion_inicial_m"], entrada["velocidad_inicial_m_s"], entrada["aceleracion_m_s2"])
        eje = 1 if any(c[1] for c in (r, vel, ac)) and not any(c[2] for c in (vel, ac)) else 2

        def pos(t):  # proyección en el plano del movimiento
            p = [r[i] + vel[i] * t + 0.5 * ac[i] * t * t for i in range(3)]
            return p[0], p[eje]

        pie = f"rapidez en t = {numero(t2, 's')}: {numero(v['rapidez_modulo_m_s'], 'm/s')}"
    pts = [pos(t1 + (t2 - t1) * i / 60) for i in range(61)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
    k = min(480 / ancho if ancho else 1e18, 260 / alto if alto else 1e18)
    if k >= 1e18:
        return None
    lienzo = Lienzo()
    a_px = [(80 + (x - min(xs)) * k, 340 - (y - min(ys)) * k) for x, y in pts]
    lienzo.curva(a_px, AZUL, 2.2, nombre="trayectoria")
    lienzo.circulo(*a_px[0], 6, VERDE, NEGRO, nombre="inicio")
    lienzo.circulo(*a_px[-1], 6, ROJO, NEGRO, nombre="final")
    dx, dy = a_px[-1][0] - a_px[-2][0], a_px[-1][1] - a_px[-2][1]
    n = math.hypot(dx, dy) or 1.0
    lienzo.flecha(*a_px[-1], a_px[-1][0] + 50 * dx / n, a_px[-1][1] + 50 * dy / n, ROJO, nombre="velocidad")
    lienzo.texto(320, 380, pie, NEGRO, ancla="middle")
    return lienzo.esquema("Trayectoria", "Recorrido del punto entre el instante inicial (verde) y el final (rojo).",
                          "Misma escala en los dos ejes; la flecha es la dirección de la velocidad.")


def hodografa(entrada, v) -> Esquema | None:
    vel = entrada["velocidades_m_s"]
    mayor = max(math.hypot(p[0], p[1]) for p in vel) if vel else 0.0
    if not mayor or len(vel) > 30:
        return None
    lienzo, cx, cy = Lienzo(), 320.0, 215.0
    lienzo.linea(cx - 180, cy, cx + 180, cy, GRIS)
    lienzo.linea(cx, cy - 180, cx, cy + 180, GRIS)
    puntas = [(cx + 150 * p[0] / mayor, cy - 150 * p[1] / mayor) for p in vel]
    for i, p in enumerate(puntas):
        lienzo.flecha(cx, cy, *p, AZUL, nombre=f"v{i + 1}")
        lienzo.texto(p[0] + 6, p[1] - 6, f"v{i + 1}", AZUL)
    lienzo.curva(puntas, ROJO, 1.6, nombre="hodógrafa")
    return lienzo.esquema("Hodógrafa", f"Las puntas de la velocidad recorren "
                          f"{numero(v['longitud_hodografa_m_s'], 'm/s')}.", "Velocidades a escala (plano xy).")


def polares(entrada, v) -> Esquema:
    r, phi = entrada["r"], entrada["phi"]
    lienzo, cx, cy = Lienzo(), 200.0, 300.0
    px, py = cx + 170 * math.cos(phi), cy - 170 * math.sin(phi)
    lienzo.linea(40, cy, 420, cy, GRIS)
    lienzo.linea(cx, 380, cx, 60, GRIS)
    lienzo.linea(cx, cy, px, py, NEGRO, 1.4, True)
    lienzo.circulo(px, py, 7, NEGRO, NEGRO, nombre="partícula")
    lienzo.arco(cx, cy, 45, 0, math.degrees(phi), NEGRO, f"φ = {numero(phi, 'rad')}", 16)
    for vector, color, rotulo in ((v["v_cartesiana"], VERDE, "v"), (v["a_cartesiana"], ROJO, "a")):
        m = math.hypot(vector[0], vector[1])
        if m:
            lienzo.flecha(px, py, px + 95 * vector[0] / m, py - 95 * vector[1] / m, color, rotulo, nombre=rotulo)
    _datos(lienzo, [(f"r = {numero(r, 'm')}", NEGRO), (f"|v| = {numero(v['celeridad'], 'm/s')}", VERDE),
                    (f"|a| = {numero(v['a_modulo'], 'm/s²')}", ROJO)], 460, 100)
    return lienzo.esquema("Movimiento en coordenadas polares", "Posición, velocidad y aceleración del punto.",
                          "Ángulo a escala; v y a solo indican dirección.")


def caja_inercia(entrada, v) -> Esquema:
    lienzo = Lienzo()
    a, b, c = entrada["a_m"], entrada["b_m"], entrada["c_m"]
    k = 180 / max(a, b, c)

    def p(x, y, z):
        return 260 + k * (y - 0.6 * x), 215 - k * (z - 0.45 * x)

    vert = [(x, y, z) for x in (-a / 2, a / 2) for y in (-b / 2, b / 2) for z in (-c / 2, c / 2)]
    for u in vert:
        for w in vert:
            if u < w and sum(i != j for i, j in zip(u, w)) == 1:
                lienzo.linea(*p(*u), *p(*w), color=AZUL, grosor=1.6, nombre="arista")
    w = entrada["omega_rad_s"]
    m = math.sqrt(sum(x * x for x in w)) or 1.0
    lienzo.flecha(*p(0, 0, 0), *p(*[x / m * max(a, b, c) * 0.8 for x in w]), ROJO, "ω", nombre="ω")
    L = [v["Lx"], v["Ly"], v["Lz"]]
    m = math.sqrt(sum(x * x for x in L)) or 1.0
    lienzo.flecha(*p(0, 0, 0), *p(*[x / m * max(a, b, c) * 0.8 for x in L]), VERDE, "L", nombre="L")
    _datos(lienzo, [(f"{numero(a, 'm')} × {numero(b, 'm')} × {numero(c, 'm')}", NEGRO),
                    (f"Ixx = {numero(v['Ixx_kg_m2'])}", NEGRO), (f"Iyy = {numero(v['Iyy_kg_m2'])}", NEGRO),
                    (f"Izz = {numero(v['Izz_kg_m2'])} kg·m²", NEGRO)], 450, 100)
    return lienzo.esquema("Sólido que gira en 3D", "L no es paralelo a ω porque los tres momentos son distintos.",
                          "Caja a escala en perspectiva; ω y L solo indican dirección.")


def giro_libre(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 230.0, 225.0
    lienzo.curva([(cx + 120 * math.cos(t / 20), cy + 70 * math.sin(t / 20)) for t in range(127)], AZUL, 2.2,
                 nombre="cuerpo")
    w0 = entrada["omega_inicial_rad_s"]
    w = [v["omega1_en_t_rad_s"], v["omega2_en_t_rad_s"],
         v["omega3_en_t_rad_s"] if "omega3_en_t_rad_s" in v else v["omega3_rad_s"]]
    mayor = max(math.sqrt(sum(x * x for x in u)) for u in (w0, w)) or 1.0
    for vector, color, rotulo in ((w0, GRIS, "ω inicial"), (w, ROJO, "ω final")):
        x, y, z = (c / mayor for c in vector)
        lienzo.flecha(cx, cy, cx + 150 * (y - 0.6 * x), cy - 150 * (z - 0.45 * x), color, rotulo, nombre=rotulo)
    _datos(lienzo, [(f"I = {numero(entrada['I1_kg_m2'])}, {numero(entrada['I2_kg_m2'])}, "
                     f"{numero(entrada['I3_kg_m2'])} kg·m²", NEGRO), (f"t = {numero(entrada['t_evaluacion_s'], 's')}", NEGRO),
                    (f"Er = {numero(v['energia_rotacional_J'], 'J')}", VERDE)], 420, 100)
    return lienzo.esquema("Rotación libre", "Sin pares externos, ω cambia de dirección conservando energía y L.",
                          "Vectores en ejes del cuerpo, en perspectiva y a escala entre sí.")


def mohr_3d(entrada, v) -> Esquema:
    s1, s2, s3 = (v["tension_principal_max_Pa"], v["tension_principal_media_Pa"], v["tension_principal_min_Pa"])
    ancho = (s1 - s3) or 1.0
    k = min(440 / ancho, 2 * 150 / ancho)
    x0 = 320 - (s1 + s3) / 2 * k
    lienzo = Lienzo()
    lienzo.linea(30, 215, 610, 215, GRIS)
    for a, b, color in ((s1, s3, AZUL), (s1, s2, VERDE), (s2, s3, NARANJA)):
        lienzo.circulo(x0 + (a + b) / 2 * k, 215, (a - b) / 2 * k, color=color, grosor=2, nombre="Mohr")
    for s, rotulo in ((s1, "σ1"), (s2, "σ2"), (s3, "σ3")):
        lienzo.circulo(x0 + s * k, 215, 4, ROJO, ROJO, nombre=rotulo)
        lienzo.texto(x0 + s * k, 235 if rotulo != "σ2" else 200, f"{rotulo} = {numero(s, 'Pa')}", ROJO, ancla="middle")
    lienzo.texto(620, 45, f"von Mises {numero(v['tension_von_mises_Pa'], 'Pa')}", NEGRO, ancla="end")
    lienzo.texto(600, 210, "σ", GRIS)
    return lienzo.esquema("Círculos de Mohr en 3D", f"Tensiones principales {numero(s1)}, {numero(s2)} y "
                          f"{numero(s3)} Pa.", "A escala; el eje vertical es la tensión cortante.")


def cortante(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(100, 130, 160, 160, "none", GRIS, 1.4, "original", True)
    lienzo.poligono([(100, 290), (260, 290), (330, 110), (170, 110)], "#e3eefb", AZUL, nombre="deformado")
    lienzo.flecha(180, 95, 320, 95, ROJO, nombre="τ")
    lienzo.flecha(250, 70, 250, 25, VERDE, nombre="σ")
    _datos(lienzo, [(f"σ = {numero(entrada['tension_axial_Pa'], 'Pa')}", VERDE),
                    (f"τ = {numero(entrada['tension_cortante_Pa'], 'Pa')}", ROJO),
                    (f"G = {numero(v['modulo_corte_G_Pa'], 'Pa')}", NEGRO),
                    (f"γ = {numero(v['distorsion_cortante'])}", NEGRO),
                    (f"ε = {numero(v['deformacion_axial'])}", NEGRO)], 420, 140)
    return lienzo.esquema("Tensión axial y cortante", "El elemento se estira y se distorsiona.",
                          "Deformación muy exagerada.")


def viga_ondas(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(40, 215, 600, 215, GRIS, 1, True)
    lienzo.curva([(40 + i * 2.8, 215 - 70 * math.sin(2 * math.pi * i * 2.8 / 260)) for i in range(201)], AZUL, 6,
                 nombre="viga")
    lienzo.flecha(105, 90, 235, 90, VERDE, nombre="vf")
    lienzo.flecha(105, 340, 365, 340, ROJO, nombre="vg")
    lienzo.texto(245, 94, f"fase {numero(v['velocidad_fase_m_s'], 'm/s')}", VERDE)
    lienzo.texto(375, 344, f"grupo {numero(v['velocidad_grupo_m_s'], 'm/s')}", ROJO)
    lienzo.texto(620, 45, f"λ = {numero(v['longitud_onda_m'], 'm')}, f = {numero(v['frecuencia_Hz'], 'Hz')}", NEGRO,
                 ancla="end")
    return lienzo.esquema("Onda de flexión en una viga", "Onda dispersiva: la velocidad de grupo es el doble que "
                          "la de fase.", "Flechas proporcionales a las velocidades.")


def cuerda(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(40, 215, 600, 215, GRIS, 1, True)
    lienzo.curva([(40 + 2.8 * i, 215 - 80 * math.sin(4 * math.pi * i / 200)) for i in range(201)], AZUL, 3,
                 nombre="cuerda")
    lienzo.flecha(180, 100, 280, 100, VERDE, "v", nombre="v")
    lienzo.linea(40, 320, 320, 320, ROJO, 2, nombre="λ")
    lienzo.texto(180, 340, f"λ = {numero(v['longitud_onda_m'], 'm')}", ROJO, ancla="middle")
    lienzo.texto(620, 45, f"T = {numero(entrada['tension_T_N'], 'N')}, v = {numero(v['velocidad_fase_m_s'], 'm/s')}, "
                          f"A = {numero(entrada['amplitud_A_m'], 'm')}", NEGRO, ancla="end")
    return lienzo.esquema("Onda en una cuerda", f"Onda de {numero(entrada['frecuencia_hz'], 'Hz')} que avanza a "
                          f"{numero(v['velocidad_fase_m_s'], 'm/s')}.", "Dos longitudes de onda.")


def marea(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.circulo(200, 215, 80, "#cfe2f9", AZUL, 2, nombre="cuerpo")
    lienzo.curva([(200 + 120 * math.cos(t / 20), 215 + 82 * math.sin(t / 20)) for t in range(127)], AZUL, 1.4, True,
                 nombre="marea")
    lienzo.circulo(560, 215, 26, "#dddddd", NEGRO, 2, nombre="fuente")
    for x, d in ((280, 1), (120, -1)):
        lienzo.flecha(x, 215, x + 60 * d, 215, ROJO, nombre="marea axial")
    for y, d in ((135, 1), (295, -1)):
        lienzo.flecha(200, y, 200, y + 45 * d, VERDE, nombre="marea transversal")
    lienzo.texto(380, 205, f"d = {numero(entrada['distancia_m'], 'm')}", GRIS, ancla="middle")
    lienzo.texto(320, 370, f"axial {numero(v['aceleracion_marea_axial_m_s2'], 'm/s²')}, transversal "
                           f"{numero(v['aceleracion_marea_transversal_m_s2'], 'm/s²')}", NEGRO, ancla="middle")
    return lienzo.esquema("Fuerzas de marea", "El cuerpo se estira hacia la fuente y se comprime de lado.",
                          "Deformación y distancia no a escala.")


def vela(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(70, 190, 70, 50, "#999999", NEGRO, nombre="emisor")
    for y in (200, 215, 230):
        lienzo.flecha(145, y, 420, y, NARANJA, nombre="fotones")
    lienzo.linea(430, 140, 430, 290, NEGRO, 6, nombre="cuerpo")
    lienzo.flecha(440, 215, 540, 215, ROJO, "F", nombre="F")
    lienzo.texto(105, 265, numero(entrada["potencia_W"], "W"), NARANJA, ancla="middle")
    lienzo.texto(430, 320, f"{numero(entrada['massa_kg'], 'kg')}, superficie {_superficie(entrada)}", NEGRO,
                 ancla="middle")
    lienzo.texto(320, 370, f"F = {numero(v['forca_fotonica_N'], 'N')}; tarda "
                           f"{numero(v['temps_arribada_hores'], 'h')} en {numero(entrada['distancia_m'], 'm')}", NEGRO,
                 ancla="middle")
    return lienzo.esquema("Presión de radiación", f"La luz empuja con {numero(v['forca_fotonica_N'], 'N')}.")


def ciclo_carnot_gas(entrada, v) -> Esquema | None:
    if entrada["tipo"] != "ciclo_carnot":
        return None
    TH, TC = v["temperatura_caliente_K"], v["temperatura_fria_K"]
    V1, V2 = entrada["volumen_V1_m3"], entrada["volumen_V2_m3"]
    g = 5 / 3 if entrada["tipo_gas"] == "monoatomico" else 7 / 5
    estira = (TH / TC) ** (1 / (g - 1))
    V3, V4 = V2 * estira, V1 * estira
    p1 = TH / V1
    ejes = Ejes(0, V3 * 1.08, 0, p1 * 1.08, (70, 50, 600, 345))
    lienzo = Lienzo()
    lienzo.linea(70, 345, 600, 345, GRIS)
    lienzo.linea(70, 50, 70, 345, GRIS)
    for a, b, f, color, nombre in ((V1, V2, lambda x: TH / x, ROJO, "isoterma caliente"),
                                   (V2, V3, lambda x: TH / V2 * (V2 / x) ** g, GRIS, "adiabática 1"),
                                   (V3, V4, lambda x: TC / x, AZUL, "isoterma fría"),
                                   (V4, V1, lambda x: p1 * (V1 / x) ** g, GRIS, "adiabática 2")):
        lienzo.curva([ejes.p(x, f(x)) for x in (a + (b - a) * i / 60 for i in range(61))], color, 2.2, nombre=nombre)
    for n, x, p in ((1, V1, p1), (2, V2, TH / V2), (3, V3, TC / V3), (4, V4, TC / V4)):
        lienzo.circulo(*ejes.p(x, p), 4, NEGRO, NEGRO, nombre=f"estado {n}")
        lienzo.texto(ejes.x(x) + 6, ejes.y(p) - 8, str(n), NEGRO)
    lienzo.texto(600, 60, f"TH = {numero(TH, 'K')}", ROJO, ancla="end")
    lienzo.texto(600, 80, f"TC = {numero(TC, 'K')}", AZUL, ancla="end")
    lienzo.texto(600, 100, f"rendimiento {numero(v['rendimiento_termico'])}", VERDE, ancla="end")
    lienzo.texto(600, 362, "V", GRIS, ancla="end")
    lienzo.texto(78, 58, "p", GRIS)
    return lienzo.esquema("Ciclo de Carnot", f"Entre {numero(TH, 'K')} y {numero(TC, 'K')}: rendimiento "
                          f"{numero(v['rendimiento_termico'])}.", "Diagrama p–V a escala.")
