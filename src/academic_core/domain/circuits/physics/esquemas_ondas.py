# SPDX-License-Identifier: MIT
"""Esquemas de oscilaciones y ondas: oscilador, tubos, Doppler, rendijas y fibra."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.ecuacion_de_onda import con_un_punto
from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def _muelle(lienzo, x1, x2, y, vueltas=10) -> None:
    puntos = [(x1, y)] + [(x1 + (x2 - x1) * i / (2 * vueltas + 2), y + (10 if i % 2 else -10))
                          for i in range(1, 2 * vueltas + 2)] + [(x2, y)]
    lienzo.curva(puntos, NEGRO, 1.5, nombre="muelle")


def oscilador(entrada, v) -> Esquema:
    A, T = v["amplitud_A"], v["periodo_T0"]
    lienzo = Lienzo()
    lienzo.linea(40, 70, 40, 150, NEGRO, 3)
    _muelle(lienzo, 40, 250, 115)
    lienzo.rect(250, 90, 60, 50, "#e3eefb", AZUL, nombre="masa")
    lienzo.texto(280, 120, numero(v["m"], "kg"), AZUL, 12, "middle")
    lienzo.texto(150, 85, f"k = {numero(v['k'], 'N/m')}", NEGRO, ancla="middle")
    ejes = Ejes(0.0, 2 * T, -1.25 * A, 1.25 * A, (60, 180, 600, 380))
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(2 * T), ejes.y(0), GRIS)
    lienzo.curva([ejes.p(t, A * math.cos(2 * math.pi * t / T)) for t in (2 * T * i / 160 for i in range(161))],
                 AZUL, nombre="x(t)")
    lienzo.linea(ejes.x(0), ejes.y(A), ejes.x(2 * T), ejes.y(A), ROJO, 1, True, nombre="+A")
    lienzo.texto(ejes.x(2 * T), ejes.y(A) - 5, f"A = {numero(A, 'm')}", ROJO, ancla="end")
    lienzo.flecha(ejes.x(0), ejes.y(-1.15 * A), ejes.x(T), ejes.y(-1.15 * A), VERDE, nombre="periodo")
    lienzo.texto(ejes.x(T / 2), ejes.y(-1.15 * A) - 6, f"T = {numero(T, 's')}", VERDE, ancla="middle")
    return lienzo.esquema("Oscilador armónico", f"Masa de {numero(v['m'], 'kg')} con un muelle de "
                          f"{numero(v['k'], 'N/m')}: amplitud {numero(A, 'm')} y periodo {numero(T, 's')}.",
                          "La curva empieza en el extremo: la fase inicial no es un dato del problema.")


def amortiguado(entrada, v) -> Esquema | None:
    tau, w0 = v["constante_tiempo_tau"], v["frecuencia_propia_omega0"]
    g = entrada["b"] / (2 * entrada["m"])
    if tau <= 0 or w0 <= 0 or g <= 0:
        return None
    fin = 4 * max(tau, 1 / g)

    def x(t):
        if g < w0 * 0.999:
            w = math.sqrt(w0 ** 2 - g ** 2)
            return math.exp(-g * t) * (math.cos(w * t) + g / w * math.sin(w * t))
        if g <= w0 * 1.001:
            return math.exp(-g * t) * (1 + g * t)
        r = math.sqrt(g ** 2 - w0 ** 2)
        return ((r + g) * math.exp((r - g) * t) + (r - g) * math.exp((-r - g) * t)) / (2 * r)

    lienzo, ejes = Lienzo(), Ejes(0.0, fin, -1.1, 1.15, (60, 50, 600, 370))
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(fin), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(-1.1), ejes.x(0), ejes.y(1.15), GRIS)
    ts = [fin * i / 300 for i in range(301)]
    lienzo.curva([ejes.p(t, x(t)) for t in ts], AZUL, nombre="x(t)")
    if g < w0:
        for signo in (1, -1):
            lienzo.curva([ejes.p(t, signo * math.exp(-g * t) * w0 / math.sqrt(w0 ** 2 - g ** 2)) for t in ts
                          if abs(math.exp(-g * t) * w0 / math.sqrt(w0 ** 2 - g ** 2)) <= 1.15],
                         ROJO, 1.2, True, nombre="envolvente")
    lienzo.texto(600, 60, f"régimen {v['regimen']}", NEGRO, ancla="end")
    lienzo.texto(600, 80, f"τ = {numero(tau, 's')}", ROJO, ancla="end")
    lienzo.texto(600, 390, f"t (s), hasta {numero(fin)}", GRIS, 12, "end")
    return lienzo.esquema("Oscilador amortiguado", f"Régimen {v['regimen']} con constante de tiempo "
                          f"{numero(tau, 's')}.", "Se suelta desde el reposo en x = 1 (amplitud relativa).")


def onda_viajera(entrada, v) -> Esquema:
    entrada = con_un_punto(entrada)
    A, lam, k = v["amplitud_m"], v["longitud_onda_m"], v["numero_onda_k_rad_m"]
    lado = -1.0 if entrada["sentido"] == "+x" else 1.0
    x0, t0 = entrada["x0_m"], entrada["t0_s"]
    inicio = lam * math.floor(x0 / lam)
    fase = v["frecuencia_angular_omega_rad_s"] * t0 + v["fase_inicial_rad"]
    lienzo, ejes = Lienzo(), Ejes(inicio, inicio + 2 * lam, -1.4 * A, 1.4 * A, (60, 60, 600, 360))
    lienzo.linea(ejes.x(inicio), ejes.y(0), ejes.x(inicio + 2 * lam), ejes.y(0), GRIS)
    lienzo.curva([ejes.p(x, A * math.sin(fase + lado * k * x)) for x in (inicio + 2 * lam * i / 200 for i in range(201))], AZUL, nombre="y(x)")
    lienzo.linea(ejes.x(inicio), ejes.y(A), ejes.x(inicio + 2 * lam), ejes.y(A), ROJO, 1, True, nombre="+A")
    lienzo.texto(ejes.x(inicio + 2 * lam), ejes.y(A) - 5, f"A = {numero(A, 'm')}", ROJO, ancla="end")
    desde, hasta = (inicio + 0.5 * lam, inicio + lam) if lado < 0 else (inicio + lam, inicio + 0.5 * lam)
    lienzo.flecha(ejes.x(desde), 40, ejes.x(hasta), 40, VERDE, nombre="sentido")
    lienzo.texto(ejes.x(inicio + 1.05 * lam), 45, f"v = {numero(v['velocidad_propagacion_m_s'], 'm/s')}", VERDE)
    lienzo.flecha(ejes.x(inicio), ejes.y(-1.2 * A), ejes.x(inicio + lam), ejes.y(-1.2 * A), MORADO, nombre="longitud de onda")
    lienzo.texto(ejes.x(inicio + 0.5 * lam), ejes.y(-1.2 * A) - 6, f"λ = {numero(lam, 'm')}", MORADO, ancla="middle")
    px, py = ejes.p(x0, entrada["elongacion_0_m"])
    punta = -28 if entrada["se_mueve"] == "sube" else 28
    lienzo.flecha(px, py, px, py + punta, NARANJA, nombre="el punto se mueve")
    return lienzo.esquema("Onda viajera", f"Onda de {numero(A, 'm')} de amplitud y {numero(lam, 'm')} de longitud de onda.", "Es una foto en el instante del dato; la flecha naranja es hacia dónde va el punto dado.")


def tubo(entrada, v) -> Esquema | None:
    sistema, n, L = entrada["sistema"], v["armonico_n"], v["longitud_L_m"]
    abierto_izq, abierto_der = {"tub_obert_obert": (True, True), "tub_obert_tancat": (True, False),
                                "tub_tancat_tancat": (False, False), "corda": (False, False)}[sistema]
    cuartos = 2 * n if abierto_izq == abierto_der else (2 * n - 1 if v["tipo_armonicos"] != "todos_los_enteros" else n)

    def forma(s):
        k = cuartos * math.pi / 2
        return math.cos(k * s) if abierto_izq else math.sin(k * s)

    lienzo, x0, x1, y = Lienzo(), 80.0, 560.0, 220.0
    lienzo.linea(x0, y - 80, x1, y - 80, NEGRO, 2.5)
    lienzo.linea(x0, y + 80, x1, y + 80, NEGRO, 2.5)
    for x, abierto in ((x0, abierto_izq), (x1, abierto_der)):
        if not abierto:
            lienzo.linea(x, y - 80, x, y + 80, NEGRO, 5, nombre="extremo cerrado")
    for signo in (1, -1):
        lienzo.curva([(x0 + (x1 - x0) * i / 200, y - signo * 68 * forma(i / 200)) for i in range(201)], AZUL,
                     nombre="onda", trazos=signo < 0)
    for i in range(201):
        if abs(forma(i / 200)) < 0.5 * math.pi * cuartos / 400:
            lienzo.circulo(x0 + (x1 - x0) * i / 200, y, 4, ROJO, ROJO, nombre="nodo")
    lienzo.texto((x0 + x1) / 2, y + 105, f"L = {numero(L, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(320, 60, f"armónico {n}: f = {numero(v['frecuencia_armonico_hz'], 'Hz')}, "
                          f"λ = {numero(v['longitud_onda_armonico_m'], 'm')}", AZUL, ancla="middle")
    return lienzo.esquema("Onda estacionaria", f"{sistema.replace('_', ' ')}, armónico {n}: "
                          f"{numero(v['frecuencia_armonico_hz'], 'Hz')}.",
                          "Amplitud de desplazamiento; los puntos rojos son nodos.")


def doppler(entrada, v) -> Esquema:
    vf, vo = entrada["velocidad_fuente_m_s"], entrada["velocidad_observador_m_s"]
    fa, oa = bool(entrada["fuente_se_acerca"]), bool(entrada["observador_se_acerca"])
    c = entrada["velocidad_sonido_m_s"]
    lienzo, y, x_f, x_o = Lienzo(), 210.0, 190.0, 500.0
    m = max(-0.8, min(0.8, (vf if fa else -vf) / c))
    for i in range(1, 6):  # cada frente salió de donde estaba la fuente entonces
        r = 28.0 * i
        lienzo.circulo(x_f - m * r, y, r, color="#b9cdea", grosor=1.2, nombre="frente")
    lienzo.circulo(x_f, y, 9, ROJO, ROJO, nombre="fuente")
    lienzo.circulo(x_o, y, 9, VERDE, VERDE, nombre="observador")
    for x, rapidez, hacia, color, rotulo in ((x_f, vf, 1 if fa else -1, ROJO, "fuente"),
                                             (x_o, vo, -1 if oa else 1, VERDE, "observador")):
        lienzo.texto(x, y - 16, rotulo, color, ancla="middle")
        if rapidez:
            lienzo.flecha(x, y + 26, x + 60 * hacia, y + 26, color, nombre=f"v {rotulo}")
        lienzo.texto(x, y + 48, numero(rapidez, "m/s"), color, ancla="middle")
    lienzo.texto(320, 45, f"emitida {numero(v['frecuencia_fuente_hz'], 'Hz')} → oída "
                          f"{numero(v['frecuencia_percibida_hz'], 'Hz')}", NEGRO, ancla="middle")
    return lienzo.esquema("Efecto Doppler", f"Fuente a {numero(vf, 'm/s')} y observador a {numero(vo, 'm/s')}: "
                          f"se oyen {numero(v['frecuencia_percibida_hz'], 'Hz')}.",
                          "Frentes de onda a escala respecto a la velocidad del sonido (hasta 0,8 c).")


def young(entrada, v) -> Esquema | None:
    if entrada["modo"] != "doble_rendija":
        return None
    d, D, dy = entrada["separacion_rendijas_d_m"], entrada["distancia_pantalla_m"], v["interfranja_Delta_y_m"]
    lienzo = Lienzo()
    for y1, y2 in ((60, 185), (195, 225), (235, 360)):
        lienzo.linea(130, y1, 130, y2, NEGRO, 5, nombre="pared")
    lienzo.linea(470, 50, 470, 370, NEGRO, 3, nombre="pantalla")
    for y in (190, 230):
        lienzo.linea(130, y, 470, 210, NARANJA, 1.2, nombre="rayo")
    lienzo.curva([(480 + 100 * math.cos(math.pi * (y - 210) / 48) ** 2, y) for y in range(60, 361, 2)], AZUL,
                 nombre="intensidad")
    lienzo.flecha(455, 210, 455, 162, ROJO, nombre="interfranja")
    if "posicion_y_m" in entrada:  # P a la misma escala que las franjas: 48 px por interfranja
        y = entrada["posicion_y_m"]
        py = 210 - 48 * y / dy
        dentro = 60 <= py <= 360
        lienzo.circulo(470, min(360, max(60, py)), 6, ROJO, NEGRO, nombre="punto P")
        lienzo.texto(445, min(372, max(52, py)) - 6, f"P: y = {numero(y, 'm')}" + ("" if dentro else " (fuera)"),
                     ROJO, ancla="end")
    lienzo.texto(445, 180, f"Δy = {numero(dy, 'm')}", ROJO, ancla="end")
    lienzo.texto(118, 215, f"d = {numero(d, 'm')}", NEGRO, ancla="end")
    lienzo.texto(300, 385, f"D = {numero(D, 'm')}", NEGRO, ancla="middle")
    return lienzo.esquema("Doble rendija", f"Rendijas separadas {numero(d, 'm')} y pantalla a {numero(D, 'm')}: "
                          f"franjas cada {numero(dy, 'm')}.", "Sin escala: se ve la disposición y las franjas.")


def red(entrada, v) -> Esquema | None:
    if entrada["tipo"] != "red_difraccion" or not v["orden_difraccion_visible"]:
        return None
    ang, m = v["angulo_orden_m_deg"], entrada["orden_m"]
    lienzo, cx, cy = Lienzo(), 180.0, 215.0
    for y in range(90, 345, 14):
        lienzo.linea(cx, y, cx, y + 7, NEGRO, 5, nombre="red")
    lienzo.flecha(30, cy, cx - 6, cy, NARANJA, nombre="incidente")
    lienzo.flecha(cx, cy, cx + 360, cy, GRIS, nombre="orden 0")
    lienzo.texto(cx + 365, cy + 4, "m = 0", GRIS)
    for signo in (1, -1):
        x, y = cx + 300 * math.cos(math.radians(ang)), cy - signo * 300 * math.sin(math.radians(ang))
        if not 40 <= y <= 390:
            largo = 170 / max(math.sin(math.radians(ang)), 1e-9)
            x, y = cx + largo * math.cos(math.radians(ang)), cy - signo * 170
        lienzo.flecha(cx, cy, x, y, AZUL, nombre=f"orden {signo * m}")
        lienzo.texto(x + 6, y, f"m = {signo * m}", AZUL)
    lienzo.arco(cx, cy, 70, 0, ang, ROJO, numero(ang, "°"))
    lienzo.texto(628, 36, f"d = {numero(v['espaciado_red_d_m'], 'm')}, λ = {numero(entrada['longitud_onda_m'], 'm')}",
                 NEGRO, ancla="end")
    return lienzo.esquema("Red de difracción", f"Orden {m} a {numero(ang, '°')} del haz central.",
                          "Ángulos a escala.")


def fibra(entrada, v) -> Esquema:
    n1, n2, ang = entrada["n1"], entrada["n2"], math.degrees(v["angulo_aceptacion_rad"])
    lienzo, cy = Lienzo(), 210.0
    lienzo.rect(160, 120, 460, 180, "#eef2f7", GRIS, nombre="revestimiento")
    lienzo.rect(160, 170, 460, 80, "#e3eefb", AZUL, nombre="núcleo")
    puntos = [(160, cy)] + [(160 + 57.5 * (2 * i + 1), 170 if i % 2 == 0 else 250) for i in range(4)] + [(620, cy)]
    lienzo.curva(puntos, NARANJA, 2.2, nombre="rayo")
    dy = 120 * math.tan(math.radians(min(ang, 40)))
    lienzo.flecha(40, cy + dy, 160, cy, NARANJA, nombre="entrada")
    lienzo.linea(40, cy, 160, cy, GRIS, 1, True)
    lienzo.texto(40, cy - 12, f"θ máx = {numero(ang, '°')}", ROJO)
    lienzo.texto(390, 145, f"revestimiento n₂ = {numero(n2)}", GRIS, ancla="middle")
    lienzo.texto(390, 285, f"núcleo n₁ = {numero(n1)}", AZUL, ancla="middle")
    lienzo.texto(320, 345, f"AN = {numero(v['apertura_numerica'])}, V = {numero(v['parametro_V'])}, "
                           f"modos = {v['modos_enteros_max']}", NEGRO, ancla="middle")
    return lienzo.esquema("Fibra óptica", f"Núcleo n₁ = {numero(n1)} dentro de n₂ = {numero(n2)}; ángulo de "
                          f"aceptación {numero(ang, '°')}.", "Sin escala: el recorrido del rayo es cualitativo.")


def brewster(entrada, v) -> Esquema | None:
    if entrada["modo"] != "brewster":
        return None
    t1, t2 = v["angulo_brewster_deg"], v["angulo_transmitido_deg"]
    lienzo, cx, cy, R = Lienzo(), 320.0, 220.0, 160.0
    lienzo.rect(20, cy, 600, 170, "#e3eefb", "#e3eefb")
    lienzo.linea(20, cy, 620, cy, NEGRO, 2.5)
    lienzo.linea(cx, 45, cx, 395, GRIS, 1, True)
    a, b = math.radians(t1), math.radians(t2)
    lienzo.flecha(cx - R * math.sin(a), cy - R * math.cos(a), cx, cy, NARANJA, nombre="incidente")
    lienzo.flecha(cx, cy, cx + R * math.sin(a), cy - R * math.cos(a), MORADO, nombre="reflejado")
    lienzo.flecha(cx, cy, cx + R * math.sin(b), cy + R * math.cos(b), AZUL, nombre="refractado")
    lienzo.arco(cx, cy, 45, 90, 90 + t1, NARANJA, numero(t1, "°"))
    lienzo.arco(cx, cy, 55, 270, 270 + t2, AZUL, numero(t2, "°"))
    lienzo.texto(30, cy - 10, f"n₁ = {numero(entrada['n1'])}")
    lienzo.texto(30, cy + 24, f"n₂ = {numero(entrada['n2'])}")
    lienzo.texto(cx + R * math.sin(a), cy - R * math.cos(a) - 8, "polarizado", MORADO, ancla="middle")
    return lienzo.esquema("Ángulo de Brewster", f"A {numero(t1, '°')} la luz reflejada sale polarizada; la "
                          f"refractada va a {numero(t2, '°')}.", "Reflejado y refractado son perpendiculares.")
