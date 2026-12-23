# SPDX-License-Identifier: MIT
"""Esquemas de mecánica dibujados con los datos y resultados de cada operación."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def _flechas_proporcionales(mayor: float, valor: float, largo: float = 110.0) -> float:
    """Longitud visible: proporcional, con un mínimo para que la flecha se vea."""
    return 0.0 if valor == 0 else max(22.0, largo * abs(valor) / mayor)


def _plano(theta_deg: float, fuerzas: list[tuple[str, float, float, str]], titulo: str, descripcion: str,
           cuerpo: str = "bloque") -> Esquema:
    """Plano que sube hacia la derecha. ``fuerzas``: (rótulo, módulo, dirección en grados, color)."""
    lienzo, th = Lienzo(), math.radians(theta_deg)
    x0, y0, largo = 90.0, 350.0, 440.0
    largo = min(largo, 280.0 / max(math.sin(th), 1e-6))
    x1, y1 = x0 + largo * math.cos(th), y0 - largo * math.sin(th)
    lienzo.poligono([(x0, y0), (x1, y0), (x1, y1)], "#eeeeee", GRIS, nombre="plano")
    lienzo.arco(x0, y0, 46, 0, theta_deg, rotulo=numero(theta_deg, "°"))
    t = (math.cos(th), -math.sin(th))  # hacia arriba del plano, en pantalla
    n = (-math.sin(th), -math.cos(th))
    medio = (x0 + 0.55 * (x1 - x0), y0 + 0.55 * (y1 - y0))
    cx, cy = medio[0] + 24 * n[0], medio[1] + 24 * n[1]
    if cuerpo == "rueda":
        lienzo.circulo(cx, cy, 24, "#d6e4f7", AZUL, nombre="cuerpo")
    else:
        lienzo.poligono([(cx + a * 30 * t[0] + b * 22 * n[0], cy + a * 30 * t[1] + b * 22 * n[1])
                         for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], "#d6e4f7", AZUL, nombre="cuerpo")
    mayor = max(abs(m) for _, m, _, _ in fuerzas) or 1.0
    for rotulo, modulo, angulo, color in fuerzas:
        lon = _flechas_proporcionales(mayor, modulo, 105.0)
        if lon:
            a = math.radians(angulo)
            px, py = cx + lon * math.cos(a), cy - lon * math.sin(a)
            paralela = abs(math.remainder(angulo - theta_deg, 180.0)) < 1e-6
            lienzo.flecha(cx, cy, px, py, color, "" if paralela else rotulo, nombre=rotulo.split()[0])
            if paralela:  # las que van a lo largo del plano se rotulan fuera del cuerpo, encima y debajo
                sube = math.cos(a - th) > 0
                lado = 72 if sube else -72
                lienzo.texto(cx + lado * math.cos(th) - 26 * math.sin(th),
                             cy - lado * math.sin(th) - 26 * math.cos(th), rotulo, color,
                             ancla="middle")
    return lienzo.esquema(titulo, descripcion, "Flechas proporcionales al módulo (con un mínimo visible).")


def cuna(entrada, v) -> Esquema:
    th, N, P, a = v["alpha_grados"], v["fuerza_normal"], v["peso"], v["aceleracion_necesaria"]
    esquema = _plano(th, [(f"N = {numero(N, 'N')}", N, 90 + th, VERDE), (f"P = {numero(P, 'N')}", P, -90, ROJO),
                          (f"a = {numero(a, 'm/s²')}", N * math.sin(math.radians(th)), 180, MORADO)],
                     "Cuña sin rozamiento acelerada",
                     f"Bloque sobre una cuña de {numero(th, '°')}: peso {numero(P, 'N')}, normal {numero(N, 'N')}; "
                     f"la cuña acelera a {numero(a, 'm/s²')} para que el bloque no deslice.")
    return esquema


def rodadura(entrada, v) -> Esquema:
    th, M, g = entrada["theta_grados"], entrada["M"], entrada["g"]
    N, fr, a = v["fuerza_normal"], v["fuerza_rozamiento_Fr"], v["aceleracion_CM"]
    return _plano(th, [(f"N = {numero(N, 'N')}", N, 90 + th, VERDE), (f"P = {numero(M * g, 'N')}", M * g, -90, ROJO),
                       (f"Fr = {numero(fr, 'N')}", fr, th, NARANJA),
                       (f"a = {numero(a, 'm/s²')}", 0.6 * M * a, 180 + th, MORADO)],
                  "Rodadura en un plano inclinado",
                  f"Cuerpo rodando en un plano de {numero(th, '°')}: peso, normal {numero(N, 'N')}, rozamiento "
                  f"{numero(fr, 'N')} plano arriba y aceleración {numero(a, 'm/s²')} plano abajo.", "rueda")


def plano_dinamica(entrada, v) -> Esquema:
    th = entrada["angulo_plano_deg"]
    N, fr, a = v["fuerza_normal_N"], v["fuerza_rozamiento_real_N"], v["aceleracion_m_s2"]
    P = entrada["masa_kg"] * entrada["gravedad_m_s2"]
    F = float(entrada["fuerza_externa_paralela_N"])
    sentido = str(v["sentido_movimiento"])
    if sentido == "rampa_abajo":
        roz_arriba, movimiento = True, 180 + th
    elif sentido == "rampa_arriba":
        roz_arriba, movimiento = False, th
    else:  # en reposo, se opone a lo que tiraría de él
        roz_arriba, movimiento = F < v["peso_paralelo_N"], None
    fuerzas = [(f"N = {numero(N, 'N')}", N, 90 + th, VERDE), (f"P = {numero(P, 'N')}", P, -90, ROJO),
               (f"Fr = {numero(fr, 'N')}", fr, th if roz_arriba else 180 + th, NARANJA)]
    if F:
        fuerzas.append((f"F = {numero(abs(F), 'N')}", abs(F), th if F > 0 else 180 + th, AZUL))
    if movimiento is not None and a:
        fuerzas.append((f"a = {numero(abs(a), 'm/s²')}", 0.6 * abs(a) * entrada["masa_kg"], movimiento, MORADO))
    estado = "en reposo" if movimiento is None else sentido.replace("_", " ")
    return _plano(th, fuerzas, "Bloque en un plano inclinado",
                  f"Plano de {numero(th, '°')}: peso {numero(P, 'N')}, normal {numero(N, 'N')}, rozamiento "
                  f"{numero(fr, 'N')} {'plano arriba' if roz_arriba else 'plano abajo'}; bloque {estado}.")


def _colision(m1, m2, u1, u2, w1, w2, titulo) -> Esquema:
    lienzo = Lienzo()
    mayor = max(abs(x) for x in (u1, u2, w1, w2)) or 1.0
    for y, rotulo, a, b in ((125, "Antes", u1, u2), (290, "Después", w1, w2)):
        lienzo.texto(20, y - 55, rotulo, NEGRO, 14, negrita=True)
        lienzo.linea(30, y + 30, 610, y + 30, GRIS)
        for x, m, vel, color, i in ((210, m1, a, AZUL, 1), (430, m2, b, VERDE, 2)):
            lienzo.rect(x - 30, y - 30, 60, 60, "#e8eef7", color)
            lienzo.texto(x, y + 5, f"m{i} = {numero(m)}", color, 12, "middle")
            if vel:
                lon = _flechas_proporcionales(mayor, vel, 95.0) * (1 if vel > 0 else -1)
                lienzo.flecha(x - lon / 2, y - 44, x + lon / 2, y - 44, color, nombre=f"v{i}_{rotulo}")
            lienzo.texto(x, y + 50, f"v{i} = {numero(vel, 'm/s')}", color, 12, "middle")
    return lienzo.esquema(titulo, f"Antes: m1={numero(m1, 'kg')} a {numero(u1, 'm/s')} y m2={numero(m2, 'kg')} a "
                          f"{numero(u2, 'm/s')}. Después: {numero(w1, 'm/s')} y {numero(w2, 'm/s')}. "
                          "Positivo hacia la derecha.", "Positivo hacia la derecha; masas en kg.")


def colision_1d(entrada, v) -> Esquema:
    return _colision(entrada["m1"], entrada["m2"], entrada["v1i"], entrada["v2i"], v["v1f"], v["v2f"],
                     "Choque en una dimensión")


def colision_sistemas(entrada, v) -> Esquema:
    return _colision(entrada["m1_kg"], entrada["m2_kg"], entrada["v1_inicial_m_s"], entrada["v2_inicial_m_s"],
                     v["v1_final_m_s"], v["v2_final_m_s"], "Choque en una dimensión")


def choque_muelle(entrada, v) -> Esquema:
    return _colision(entrada["m1"], entrada["m2"], entrada["v1i"], entrada["v2i"], v["velocidad_v1f_SLAB"],
                     v["velocidad_v2f_SLAB"], "Choque elástico a través de un muelle")


def parabola(entrada, v) -> Esquema:
    vx, vy, g = v["v0x_m_s"], v["v0y_m_s"], entrada["g"]
    x0, y0 = v["x0_m"], v["y0_m"]
    t_suelo = (vy + math.sqrt(vy * vy + 2 * g * max(y0, 0.0))) / g
    fin = max(t_suelo, entrada["t"])
    puntos = [(x0 + vx * t, y0 + vy * t - g * t * t / 2) for t in (fin * i / 120 for i in range(121))]
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    lienzo, ejes = Lienzo(), Ejes(min(xs), max(xs), min(0.0, min(ys)), max(ys) * 1.15 or 1.0)
    lienzo.linea(ejes.x(min(xs)), ejes.y(0), ejes.x(max(xs)), ejes.y(0), GRIS)
    lienzo.curva([ejes.p(*p) for p in puntos], nombre="trayectoria")
    px, py = ejes.p(v["x_actual_m"], v["y_actual_m"])
    lienzo.circulo(px, py, 6, ROJO, ROJO, nombre="posicion")
    escala = 70.0 / max(math.hypot(vx, vy), 1e-12)
    lienzo.flecha(px, py, px + escala * v["vx_actual_m_s"], py - escala * v["vy_actual_m_s"], ROJO,
                  f"v = {numero(v['v_magnitud_m_s'], 'm/s')}", nombre="velocidad")
    lienzo.texto(px + 8, py + 20, f"t = {numero(entrada['t'], 's')}: ({numero(v['x_actual_m'])}; "
                 f"{numero(v['y_actual_m'])}) m", ROJO)
    if vy > 0:
        ax, ay = ejes.p(x0 + vx * vy / g, y0 + vy * vy / (2 * g))
        lienzo.linea(ax, ay, ax, ejes.y(0), GRIS, trazos=True)
        lienzo.texto(ax + 6, ejes.y(0) - 12, f"altura máxima {numero(y0 + vy * vy / (2 * g), 'm')}", GRIS)
    lienzo.texto(ejes.x(max(xs)), ejes.y(0) + 18, f"x = {numero(max(xs), 'm')}", GRIS, ancla="end")
    return lienzo.esquema("Trayectoria del proyectil", f"Parábola desde ({numero(x0)}; {numero(y0)}) m; en "
                          f"t={numero(entrada['t'], 's')} está en ({numero(v['x_actual_m'])}; "
                          f"{numero(v['y_actual_m'])}) m a {numero(v['v_magnitud_m_s'], 'm/s')}.",
                          "Ejes con escala horizontal y vertical independientes.")


def atwood(entrada, v) -> Esquema:
    m1, m2, a = entrada["m1"], entrada["m2"], v["aceleracion_a_m_s2"]
    T1, T2, g = v["tension_cuerda_m1_T1_N"], v["tension_cuerda_m2_T2_N"], entrada["g"]
    lienzo = Lienzo()
    lienzo.linea(220, 45, 420, 45, NEGRO, 4)
    lienzo.linea(320, 45, 320, 90)
    lienzo.circulo(320, 100, 55, "#eeeeee")
    lienzo.circulo(320, 100, 4, NEGRO)
    for x, m, T, i, lado, y in ((265, m1, T1, 1, -1, 250), (375, m2, T2, 2, 1, 290)):
        lienzo.linea(x, 100, x, y - 28)
        lienzo.rect(x - 28, y - 28, 56, 56, "#d6e4f7", AZUL)
        lienzo.texto(x, y + 5, f"m{i}={numero(m)}", AZUL, 12, "middle")
        lienzo.flecha(x, y - 30, x, y - 90, VERDE, f"T{i} = {numero(T, 'N')}", nombre=f"T{i}", lado=lado)
        lienzo.flecha(x, y + 30, x, y + 80, ROJO, f"P{i} = {numero(m * g, 'N')}", nombre=f"P{i}", lado=lado)
        sube = (i == 1) == (m2 >= m1)
        if a:
            xa = x + lado * 150
            lienzo.flecha(xa, y + (25 if sube else -25), xa, y - (25 if sube else -25), MORADO,
                          f"a = {numero(abs(a), 'm/s²')}", nombre=f"a{i}", lado=lado)
    return lienzo.esquema("Máquina de Atwood con polea", f"m1={numero(m1, 'kg')} y m2={numero(m2, 'kg')} colgando "
                          f"de una polea con masa; aceleración {numero(a, 'm/s²')}, tensiones {numero(T1, 'N')} "
                          f"y {numero(T2, 'N')}.")


def viga(entrada, v) -> Esquema:
    L, cargas = float(entrada["L_m"]), [(float(x), float(f)) for x, f in entrada["cargas"]]
    R1, R2, xs = v["reaccion_izquierda_N"], v["reaccion_derecha_N"], float(entrada["x_seccion_m"])
    lienzo, x0, x1, y = Lienzo(), 90.0, 550.0, 220.0
    px = lambda x: x0 + (x1 - x0) * x / L
    lienzo.rect(x0, y - 8, x1 - x0, 16, "#d9d9d9")
    for x in (x0, x1):
        lienzo.poligono([(x, y + 8), (x - 14, y + 32), (x + 14, y + 32)], "#eeeeee")
    mayor = max([abs(R1), abs(R2)] + [abs(f) for _, f in cargas]) or 1.0
    for x, f in cargas:
        lon = _flechas_proporcionales(mayor, f, 90.0)
        ini, fin = (y - 8 - lon, y - 8) if f >= 0 else (y - 8, y - 8 - lon)
        lienzo.flecha(px(x), ini, px(x), fin, ROJO, nombre="carga")
        lienzo.texto(px(x), y - 16 - lon, f"{numero(abs(f), 'N')} en {numero(x, 'm')}", ROJO, 12, "middle")
    for x, r, nombre, lado in ((x0, R1, "RA", -1), (x1, R2, "RB", 1)):
        lon = _flechas_proporcionales(mayor, r, 80.0)
        if lon:
            ini, fin = (y + 34 + lon, y + 34) if r >= 0 else (y + 34, y + 34 + lon)
            lienzo.flecha(x, ini, x, fin, VERDE, nombre=nombre)
        lienzo.texto(x + 10 * lado, y + 60, f"{nombre} = {numero(r, 'N')}", VERDE, 12,
                     "start" if lado > 0 else "end")
    lienzo.linea(px(xs), y - 40, px(xs), y + 40, AZUL, trazos=True, nombre="seccion")
    lienzo.texto(px(xs), 372, f"Sección x = {numero(xs, 'm')}: V = {numero(v['cortante_en_x_N'], 'N')}, "
                 f"M = {numero(v['momento_en_x_N_m'], 'N·m')}", AZUL, ancla="middle")
    lienzo.linea(x0, 392, x1, 392, GRIS)
    lienzo.texto((x0 + x1) / 2, 406, f"L = {numero(L, 'm')}", GRIS, ancla="middle")
    return lienzo.esquema("Viga biapoyada", f"Viga de {numero(L, 'm')} con {len(cargas)} cargas; reacciones "
                          f"{numero(R1, 'N')} y {numero(R2, 'N')}.")


def escalera(entrada, v) -> Esquema:
    alpha, L = math.radians(entrada["alpha_grados"]), entrada["L"]
    N1, N2, fr = v["normal_suelo_N1"], v["normal_pared_N2"], v["fuerza_rozamiento_suelo_Fr"]
    peso = entrada["M"] * entrada["g"]
    persona = entrada["M_persona"] * entrada["g"]
    lienzo = Lienzo()
    largo = min(300.0, 290.0 / max(math.sin(alpha), 1e-6))
    pie, alto = (150.0 + largo * math.cos(alpha), 350.0), (150.0, 350.0 - largo * math.sin(alpha))
    lienzo.linea(150, 40, 150, 350, NEGRO, 4)
    lienzo.linea(150, 350, 600, 350, NEGRO, 4)
    lienzo.linea(*pie, *alto, color="#8b5a2b", grosor=7, nombre="escalera")
    lienzo.arco(*pie, 42, 180 - entrada["alpha_grados"], 180, rotulo=numero(entrada["alpha_grados"], "°"))
    centro = ((pie[0] + alto[0]) / 2, (pie[1] + alto[1]) / 2)
    lienzo.flecha(*centro, centro[0], centro[1] + 70, ROJO, f"P = {numero(peso, 'N')}", nombre="P", lado=-1)
    if persona:
        k = entrada["L_persona"] / L
        punto = (pie[0] + k * (alto[0] - pie[0]), pie[1] + k * (alto[1] - pie[1]))
        lienzo.flecha(*punto, punto[0], punto[1] + 60, MORADO, f"persona {numero(persona, 'N')}", nombre="persona")
    lienzo.flecha(*pie, pie[0], pie[1] - 100, VERDE, f"N1 = {numero(N1, 'N')}", nombre="N1")
    lienzo.flecha(pie[0], pie[1] + 2, pie[0] - 80, pie[1] + 2, NARANJA, nombre="Fr")
    lienzo.texto(pie[0] - 40, pie[1] + 22, f"Fr = {numero(fr, 'N')}", NARANJA, ancla="middle")
    lienzo.flecha(*alto, alto[0] + 80, alto[1], VERDE, f"N2 = {numero(N2, 'N')}", nombre="N2")
    estado = "estable" if v["escalera_estable"] else "resbala"
    lienzo.texto(600, 60, estado, VERDE if v["escalera_estable"] else ROJO, 15, "end", True)
    return lienzo.esquema("Escalera apoyada", f"Escalera de {numero(L, 'm')} a {numero(entrada['alpha_grados'], '°')}: "
                          f"N1={numero(N1, 'N')}, N2={numero(N2, 'N')}, rozamiento {numero(fr, 'N')}; {estado}.")


def _vectores(vectores: list[tuple[str, float, float, str]], titulo: str, descripcion: str) -> Esquema:
    lienzo, cx, cy = Lienzo(), 320.0, 225.0
    mayor = max(math.hypot(x, y) for _, x, y, _ in vectores) or 1.0
    lienzo.linea(120, cy, 520, cy, GRIS, 1, True)
    lienzo.linea(cx, 50, cx, 400, GRIS, 1, True)
    lienzo.texto(516, cy + 18, "x", GRIS)
    lienzo.texto(cx + 6, 54, "y", GRIS)
    for rotulo, x, y, color in vectores:
        k = 145.0 / mayor
        lienzo.flecha(cx, cy, cx + k * x, cy - k * y, color, rotulo, nombre=rotulo.split()[0])
    lienzo.circulo(cx, cy, 5, NEGRO)
    return lienzo.esquema(titulo, descripcion, "Vectores a la misma escala.")


def equilibrio(entrada, v) -> Esquema:
    vectores, texto = [], []
    for i, (fx, fy) in enumerate(entrada["fuerzas_conocidas_N"], 1):
        vectores.append((f"C{i} = {numero(math.hypot(fx, fy), 'N')}", fx, fy, ROJO))
        texto.append(f"conocida de {numero(math.hypot(fx, fy), 'N')}")
    for i, (dx, dy) in enumerate(entrada["direcciones"], 1):
        m, norma = v[f"magnitud_{i}_N"], math.hypot(dx, dy)
        vectores.append((f"F{i} = {numero(m, 'N')}", m * dx / norma, m * dy / norma, AZUL))
        texto.append(f"incógnita F{i}={numero(m, 'N')}")
    return _vectores(vectores, "Equilibrio de un punto", "Fuerzas concurrentes: " + ", ".join(texto) + ".")


def newton(entrada, v) -> Esquema:
    vectores = [(f"F{i} = {numero(math.hypot(*f[:2]), 'N')}", f[0], f[1], AZUL)
                for i, f in enumerate(entrada["fuerzas"], 1)]
    rx, ry = v["fuerza_resultante"][:2]
    vectores.append((f"R = {numero(v['fuerza_modulo'], 'N')}", rx, ry, ROJO))
    return _vectores(vectores, "Fuerzas y resultante (plano xy)",
                     f"{len(entrada['fuerzas'])} fuerzas y su resultante de {numero(v['fuerza_modulo'], 'N')}.")


def circular(entrada, v) -> Esquema:
    th, r = math.radians(v["theta_final_deg"]), entrada["radio_m"]
    at, an, vel = v["aceleracion_tangencial_m_s2"], v["aceleracion_normal_m_s2"], v["v_lineal_m_s"]
    lienzo, cx, cy, R = Lienzo(), 300.0, 220.0, 130.0
    lienzo.circulo(cx, cy, R, color=GRIS)
    px, py = cx + R * math.cos(th), cy - R * math.sin(th)
    lienzo.linea(cx, cy, px, py, GRIS, trazos=True, nombre="radio")
    lienzo.texto(cx - R - 12, cy, f"r = {numero(r, 'm')}", GRIS, ancla="end")
    lienzo.circulo(cx, cy, 3, NEGRO)
    lienzo.circulo(px, py, 7, NEGRO, nombre="particula")
    signo = 1.0 if vel >= 0 else -1.0
    tx, ty = -math.sin(th) * signo, -math.cos(th) * signo
    lienzo.flecha(px, py, px + 85 * tx, py + 85 * ty, AZUL, f"v = {numero(abs(vel), 'm/s')}", nombre="v")
    mayor = max(abs(at), abs(an)) or 1.0
    if an:
        k = _flechas_proporcionales(mayor, an, 80.0)
        lienzo.flecha(px, py, px - k * math.cos(th), py + k * math.sin(th), ROJO, nombre="an")
        lienzo.texto(px - k * math.cos(th), py + k * math.sin(th) + 20, f"an = {numero(an, 'm/s²')}", ROJO,
                     ancla="middle")
    if at:
        sentido = 1.0 if at >= 0 else -1.0
        k = _flechas_proporcionales(mayor, at, 80.0) * sentido
        lienzo.flecha(px, py, px - k * math.sin(th), py - k * math.cos(th), NARANJA,
                      f"at = {numero(abs(at), 'm/s²')}", nombre="at")
    lienzo.texto(620, 60, f"θ = {numero(v['theta_final_deg'], '°')}", NEGRO, ancla="end")
    return lienzo.esquema("Movimiento circular", f"Partícula en una circunferencia de {numero(r, 'm')}, ángulo "
                          f"{numero(v['theta_final_deg'], '°')}, v={numero(vel, 'm/s')}, "
                          f"an={numero(an, 'm/s²')}, at={numero(at, 'm/s²')}.")
