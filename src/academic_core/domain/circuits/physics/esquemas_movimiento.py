# SPDX-License-Identifier: MIT
"""Esquemas de movimiento: peralte, cúpula, péndulo, frenado viscoso, río y potencial de Lennard-Jones."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def peralte(entrada, v) -> Esquema | None:
    if entrada["cilindro_vertical"]:
        return None
    ang = v["angulo_peralte_grados"]
    a = math.radians(ang)
    lienzo = Lienzo()
    x0, y0, largo = 130.0, 320.0, 380.0
    x1, y1 = x0 + largo * math.cos(a), y0 - largo * math.sin(a)
    if y1 < 60:
        largo = 260 / math.sin(a)
        x1, y1 = x0 + largo * math.cos(a), y0 - largo * math.sin(a)
    lienzo.poligono([(x0, y0), (x1, y0), (x1, y1)], "#eeeeee", NEGRO, nombre="peralte")
    lienzo.arco(x0, y0, 60, 0, ang, GRIS, numero(ang, "°"))
    mx, my = x0 + 0.55 * largo * math.cos(a), y0 - 0.55 * largo * math.sin(a)
    mx, my = mx - 20 * math.sin(a), my - 20 * math.cos(a)
    lienzo.circulo(mx, my, 18, "#e3eefb", AZUL, nombre="vehículo")
    lienzo.flecha(mx, my, mx, my + 80, ROJO, "P", nombre="peso")
    lienzo.flecha(mx, my, mx - 90 * math.sin(a), my - 90 * math.cos(a), VERDE, "N", nombre="normal")
    lienzo.texto(30, 50, f"R = {numero(v['radio_R'], 'm')}, μ = {numero(v['coeficiente_rozamiento_mu_e'])}")
    lienzo.texto(30, 70, f"v sin rozamiento: {numero(v['velocidad_optima_m_s'], 'm/s')}", VERDE)
    minimo, maximo = (v["velocidad_minima_m_s"] if "velocidad_minima_m_s" in v else None,
                      v["velocidad_maxima_m_s"] if "velocidad_maxima_m_s" in v else None)
    if minimo is not None and maximo is not None:
        lienzo.texto(30, 90, f"sin deslizar: entre {numero(minimo)} y {numero(maximo, 'm/s')}", MORADO)
    return lienzo.esquema("Curva peraltada", f"Peralte de {numero(ang, '°')} y radio {numero(v['radio_R'], 'm')}; "
                          f"velocidad sin rozamiento {numero(v['velocidad_optima_m_s'], 'm/s')}.",
                          "Sección de la carretera; el centro de la curva queda hacia la izquierda.")


def cupula(entrada, v) -> Esquema:
    ang = v["angulo_despegue_grados"]
    a = math.radians(ang)
    lienzo, cx, cy, r = Lienzo(), 260.0, 350.0, 230.0
    lienzo.arco(cx, cy, r, 0, 180, NEGRO)
    lienzo.linea(30, cy, 610, cy, NEGRO, 2)
    lienzo.linea(cx, cy, cx, cy - r, GRIS, 1, True)
    px, py = cx + r * math.sin(a), cy - r * math.cos(a)
    lienzo.linea(cx, cy, px, py, GRIS, 1.2, True, nombre="radio")
    lienzo.arco(cx, cy, 60, 90 - ang, 90, ROJO, numero(ang, "°"))
    lienzo.circulo(cx, cy - r - 10, 10, "#e3eefb", AZUL, nombre="arriba")
    lienzo.circulo(px + 10 * math.sin(a), py - 10 * math.cos(a), 10, ROJO, ROJO, nombre="despegue")
    lienzo.flecha(px, py, px + 90 * math.cos(a), py + 90 * math.sin(a), VERDE, nombre="velocidad")
    lienzo.texto(px + 95 * math.cos(a), py + 95 * math.sin(a), f"v = {numero(v['velocidad_despegue_m_s'], 'm/s')}",
                 VERDE)
    lienzo.texto(cx - 8, cy - r / 2, f"R = {numero(entrada['R'], 'm')}", GRIS, ancla="end")
    return lienzo.esquema("Despegue de una cúpula", f"Se separa a {numero(ang, '°')} de la vertical con "
                          f"{numero(v['velocidad_despegue_m_s'], 'm/s')}.", "Ángulo a escala.")


def pendulo(entrada, v) -> Esquema | None:
    if entrada["modo"] != "suelta_con_angulo":
        return None
    ang = entrada["theta0_grados"]
    a = math.radians(ang)
    lienzo, cx, cy, r = Lienzo(), 320.0, 180.0, 160.0
    lienzo.linea(cx - 60, cy, cx + 60, cy, NEGRO, 3)
    for angulo, color, nombre in ((a, AZUL, "inicio"), (0.0, ROJO, "fondo")):
        x, y = cx - r * math.sin(angulo), cy + r * math.cos(angulo)
        lienzo.linea(cx, cy, x, y, color, 1.8, nombre=nombre)
        lienzo.circulo(x, y, 12, color, color, nombre=f"masa {nombre}")
    lienzo.curva([(cx - r * math.sin(a * i / 40), cy + r * math.cos(a * i / 40)) for i in range(41)], GRIS, 1, True)
    lienzo.arco(cx, cy, 45, 270 - ang, 270, GRIS, numero(ang, "°"))
    lienzo.flecha(cx, cy + r, cx + 100, cy + r, VERDE, nombre="velocidad")
    lienzo.texto(cx + 105, cy + r + 4, f"v = {numero(v['velocidad_fondo_m_s'], 'm/s')}", VERDE)
    lienzo.texto(cx, cy + r + 35, f"T = {numero(v['tension_fondo_N'], 'N')} = "
                                  f"{numero(v['tension_fondo_en_mg'])} mg", ROJO, ancla="middle")
    return lienzo.esquema("Péndulo", f"Soltado a {numero(ang, '°')}: abajo lleva "
                          f"{numero(v['velocidad_fondo_m_s'], 'm/s')} y la tensión es "
                          f"{numero(v['tension_fondo_N'], 'N')}.", "Ángulo a escala.")


def frenado(entrada, v) -> Esquema | None:
    tau, v0, t = v["constante_tiempo_tau"], entrada["v0"], entrada["t"]
    if tau <= 0 or not v0:
        return None
    fin = max(5 * tau, 1.2 * t)
    lienzo, ejes = Lienzo(), Ejes(0, fin, min(0, v0), max(0, v0) * 1.1, (70, 60, 590, 360))
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(fin), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(min(0, v0)), ejes.x(0), ejes.y(max(0, v0) * 1.1), GRIS)
    lienzo.curva([ejes.p(s, v0 * math.exp(-s / tau)) for s in (fin * i / 200 for i in range(201))], AZUL,
                 nombre="v(t)")
    px, py = ejes.p(t, v["velocidad_t"])
    lienzo.circulo(px, py, 5, ROJO, ROJO, nombre="instante")
    lienzo.linea(px, py, px, ejes.y(0), ROJO, 1, True)
    lienzo.texto(px + 8, py - 8, f"t = {numero(t, 's')}: v = {numero(v['velocidad_t'], 'm/s')}", ROJO)
    lienzo.linea(*ejes.p(0, v0), *ejes.p(tau, 0), color=GRIS, grosor=1, trazos=True, nombre="tangente")
    lienzo.texto(ejes.x(tau), ejes.y(0) + 18, f"τ = {numero(tau, 's')}", GRIS, ancla="middle")
    lienzo.texto(ejes.x(0) - 6, ejes.y(v0), numero(v0), NEGRO, ancla="end")
    lienzo.texto(590, 45, f"recorre como mucho {numero(v['distancia_asintotica_max'], 'm')}", NEGRO, ancla="end")
    return lienzo.esquema("Frenado viscoso", f"La velocidad cae de {numero(v0, 'm/s')} con τ = {numero(tau, 's')}; "
                          f"en t = {numero(t, 's')} vale {numero(v['velocidad_t'], 'm/s')}.", "Gráfica v(t).")


def rio(entrada, v) -> Esquema:
    ancho, factor = entrada["ancho"], 1 / 3.6 if entrada["en_kmh"] else 1.0
    vr, vb = entrada["v_rio"] * factor, entrada["v_barca"] * factor
    lienzo = Lienzo()
    lienzo.rect(20, 100, 600, 220, "#e3eefb", "#e3eefb", nombre="río")
    lienzo.linea(20, 100, 620, 100, NEGRO, 3)
    lienzo.linea(20, 320, 620, 320, NEGRO, 3)
    deriva = v["menor_tiempo"]["desviacion_aguas_abajo_metros"]
    k = 220 / ancho
    if deriva * k > 420:
        k = 420 / deriva
    x0, y0 = 150.0, 320.0
    lienzo.linea(x0, y0, x0, y0 - ancho * k, GRIS, 1, True)
    lienzo.flecha(x0, y0, x0 + deriva * k, y0 - ancho * k, ROJO, nombre="trayectoria rápida")
    lienzo.texto(x0 + deriva * k + 8, y0 - ancho * k - 6, f"deriva {numero(deriva, 'm')}", ROJO)
    lienzo.flecha(520, 210, 520 + 80 * vr / max(vr, vb), 210, AZUL, nombre="corriente")
    lienzo.texto(520, 196, f"río {numero(vr, 'm/s')}", AZUL)
    lienzo.flecha(x0, y0, x0, y0 - 80 * vb / max(vr, vb), VERDE, nombre="barca")
    lienzo.texto(x0 - 8, y0 - 40, f"barca {numero(vb, 'm/s')}", VERDE, ancla="end")
    lienzo.texto(30, 215, f"ancho {numero(ancho, 'm')}")
    lienzo.texto(30, 60, f"cruce más rápido: {numero(v['menor_tiempo']['tiempo_segundos'], 's')}", ROJO)
    if v["posible_enfrente"]:
        lienzo.texto(30, 80, f"para llegar enfrente: remar "
                             f"{numero(v['cruce_enfrente']['angulo_aguas_arriba_grados'], '°')} aguas arriba", VERDE)
    return lienzo.esquema("Cruzar un río", f"Ancho {numero(ancho, 'm')}; apuntando de frente la corriente arrastra "
                          f"{numero(deriva, 'm')}.", "Deriva y ancho a escala.")


def lennard_jones(entrada, v) -> Esquema | None:
    U0, x0, x = entrada["U0"], entrada["x0"], entrada["x"]
    if U0 <= 0 or x0 <= 0 or x <= 0:
        return None

    def U(r):
        return U0 * ((x0 / r) ** 12 - 2 * (x0 / r) ** 6)

    fin = max(2.2 * x0, 1.2 * x)
    E = v["energia_mecanica_J"]
    techo = max(1.2 * U0, min(E, 4 * U0) * 1.2)
    lienzo, ejes = Lienzo(), Ejes(0.8 * x0, fin, -1.3 * U0, techo, (60, 50, 600, 370))
    lienzo.linea(ejes.x(0.8 * x0), ejes.y(0), ejes.x(fin), ejes.y(0), GRIS)
    lienzo.curva([ejes.p(r, U(r)) for r in (0.8 * x0 + (fin - 0.8 * x0) * i / 300 for i in range(301))
                  if U(r) <= techo], AZUL, nombre="U(x)")
    if -U0 * 1.3 <= E <= techo:
        lienzo.linea(ejes.x(0.8 * x0), ejes.y(E), ejes.x(fin), ejes.y(E), VERDE, 1.4, True, nombre="energía")
        lienzo.texto(ejes.x(fin), ejes.y(E) - 6, f"E = {numero(E, 'J')}", VERDE, ancla="end")
    if U(x) <= techo:
        px, py = ejes.p(x, U(x))
        lienzo.circulo(px, py, 6, ROJO, ROJO, nombre="partícula")
        lienzo.texto(px + 10, py, f"x = {numero(x, 'm')}", ROJO)
    px, py = ejes.p(x0, -U0)
    lienzo.circulo(px, py, 4, NEGRO, NEGRO, nombre="mínimo")
    lienzo.texto(px, py + 18, f"mínimo −{numero(U0, 'J')} en {numero(x0, 'm')}", NEGRO, ancla="middle")
    estado = "confinada" if v["particula_confinada"] else "no confinada"
    lienzo.texto(600, 45, f"partícula {estado}", NARANJA, ancla="end")
    return lienzo.esquema("Pozo de Lennard-Jones", f"Energía {numero(E, 'J')} en un pozo de "
                          f"{numero(U0, 'J')}: partícula {estado}.", "U(x) a escala.")


def mohr(entrada, v) -> Esquema | None:
    sx, sy, t = entrada["sigma_xx_Pa"] / 1e6, entrada["sigma_yy_Pa"] / 1e6, entrada["tau_xy_Pa"] / 1e6
    s1, s2 = v["sigma1_Pa"] / 1e6, v["sigma2_Pa"] / 1e6
    centro, R = (s1 + s2) / 2, (s1 - s2) / 2
    if R <= 0:
        return None  # el círculo es un punto
    lienzo = Lienzo()
    ejes = Ejes(min(s2, 0) - 0.3 * R, max(s1, 0) + 0.3 * R, -1.25 * R, 1.25 * R, (40, 45, 600, 375), igual=True)
    lienzo.linea(ejes.x(min(s2, 0) - 0.3 * R), ejes.y(0), ejes.x(max(s1, 0) + 0.3 * R), ejes.y(0), GRIS,
                 nombre="eje σ")
    lienzo.linea(ejes.x(0), ejes.y(-1.2 * R), ejes.x(0), ejes.y(1.2 * R), GRIS, nombre="eje τ")
    lienzo.circulo(ejes.x(centro), ejes.y(0), R * ejes.sx, color=AZUL, nombre="círculo")
    lienzo.linea(*ejes.p(sx, -t), *ejes.p(sy, t), color=NARANJA, nombre="diámetro")
    for s, tau, rotulo in ((sx, -t, "cara x"), (sy, t, "cara y")):
        lienzo.circulo(*ejes.p(s, tau), 4.5, NARANJA, NARANJA, nombre=rotulo)
        lienzo.texto(ejes.x(s) + 8, ejes.y(tau), rotulo, NARANJA)
    for s, rotulo in ((s1, "σ1"), (s2, "σ2")):
        lienzo.circulo(*ejes.p(s, 0), 4.5, ROJO, ROJO, nombre=rotulo)
        lienzo.texto(ejes.x(s), ejes.y(0) + 20, f"{rotulo} = {numero(s, 'MPa')}", ROJO, ancla="middle")
    lienzo.texto(ejes.x(centro), ejes.y(R) - 6, f"τ máx en el plano = {numero(R, 'MPa')}", AZUL, ancla="middle")
    return lienzo.esquema("Círculo de Mohr", f"Tensiones principales {numero(s1, 'MPa')} y {numero(s2, 'MPa')}; "
                          f"ángulo principal {numero(v['angulo_principal_grados'], '°')}.",
                          "σ horizontal y τ vertical, con la misma escala.")
