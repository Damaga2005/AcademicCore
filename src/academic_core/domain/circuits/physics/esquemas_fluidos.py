# SPDX-License-Identifier: MIT
"""Esquemas de fluidos y transporte: Venturi, flotación, compuerta, vasos comunicantes e intercambiador."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)

_AGUA = "#cfe2f9"


def venturi(entrada, v) -> Esquema:
    d1, d2 = entrada["diametro_1_m"], entrada["diametro_2_m"]
    h = max(d1, d2)
    a1, a2 = 70 * d1 / h, 70 * d2 / h
    lienzo, y = Lienzo(), 220.0
    arriba = [(30, y - a1), (230, y - a1), (330, y - a2), (610, y - a2)]
    lienzo.poligono(arriba + [(x, 2 * y - yy) for x, yy in reversed(arriba)], _AGUA, NEGRO, 2, nombre="tubería")
    for x, vel, presion, lado, d in ((60, v["velocidad_1_m_s"], v["presion_1_kpa"], 1, d1),
                                     (390, v["velocidad_2_m_s"], v["presion_2_kpa"], 2, d2)):
        largo = 150 * vel / max(v["velocidad_1_m_s"], v["velocidad_2_m_s"])
        lienzo.flecha(x, y, x + max(largo, 14), y, AZUL, nombre=f"v{lado}")
        lienzo.texto(x, y - 8, f"v{lado} = {numero(vel, 'm/s')}", AZUL)
        lienzo.texto(x, y + 105, f"p{lado} = {numero(presion, 'kPa')}", ROJO)
        lienzo.texto(x, y - 100, f"D{lado} = {numero(d, 'm')}")
    lienzo.texto(320, 385, f"Q = {numero(v['caudal_l_s'], 'L/s')}", NEGRO, ancla="middle")
    return lienzo.esquema("Flujo en una tubería", f"Al pasar de {numero(d1, 'm')} a {numero(d2, 'm')} la "
                          f"velocidad va de {numero(v['velocidad_1_m_s'])} a {numero(v['velocidad_2_m_s'], 'm/s')} "
                          f"y la presión a {numero(v['presion_2_kpa'], 'kPa')}.",
                          "Diámetros y flechas a escala entre sí; la longitud no.")


def flotacion(entrada, v) -> Esquema | None:
    pct = v["fraccion_sumergida_pct"]
    if not 0 < pct <= 100:
        return None
    lienzo, nivel, lado = Lienzo(), 170.0, 120.0
    lienzo.rect(120, nivel, 400, 210, _AGUA, "none", nombre="fluido")
    lienzo.linea(120, nivel, 520, nivel, AZUL, 2)
    lienzo.linea(120, 90, 120, 380, NEGRO, 3)
    lienzo.linea(520, 90, 520, 380, NEGRO, 3)
    lienzo.linea(120, 380, 520, 380, NEGRO, 3)
    hundido = lado * pct / 100
    top = nivel - (lado - hundido) if pct < 100 else 240
    lienzo.rect(260, top, lado, lado, "#e8d3b0", NEGRO, nombre="cuerpo")
    cx, cy = 320.0, top + lado / 2
    lienzo.flecha(cx - 20, cy, cx - 20, cy + 90, ROJO, nombre="peso")
    lienzo.texto(cx - 28, cy + 95, f"P = {numero(v['peso_real_cuerpo_n'], 'N')}", ROJO, ancla="end")
    largo = 90 * v["empuje_arquimedes_n"] / max(v["peso_real_cuerpo_n"], v["empuje_arquimedes_n"])
    lienzo.flecha(cx + 20, cy, cx + 20, cy - largo, VERDE, nombre="empuje")
    lienzo.texto(cx + 28, cy - largo, f"E = {numero(v['empuje_arquimedes_n'], 'N')}", VERDE)
    lienzo.texto(530, nivel + 20, f"{numero(pct)} % sumergido", AZUL, ancla="end")
    return lienzo.esquema("Flotación", f"Empuje {numero(v['empuje_arquimedes_n'], 'N')} frente a un peso de "
                          f"{numero(v['peso_real_cuerpo_n'], 'N')}; sumergido el {numero(pct)} %.",
                          "Fracción sumergida y flechas a escala.")


def compuerta(entrada, v) -> Esquema | None:
    hc, L, ang = (entrada["profundidad_centroide_m"], entrada["longitud_m"],
                  math.radians(entrada["angulo_inclinacion_grados"]))
    dh = L / 2 * math.sin(ang)
    dx = L * math.cos(ang)
    fondo = hc + dh
    if hc - dh < 0 or fondo <= 0:
        return None
    lienzo, ejes = Lienzo(), Ejes(-0.6 * L, dx + 0.6 * L, -1.15 * fondo, 0.25 * fondo, igual=True)
    lienzo.linea(ejes.x(-0.6 * L), ejes.y(0), ejes.x(dx + 0.6 * L), ejes.y(0), AZUL, 2, nombre="superficie")
    lienzo.linea(*ejes.p(0, -(hc - dh)), *ejes.p(dx, -fondo), color=NEGRO, grosor=6, nombre="compuerta")
    hp = v["profundidad_centro_presion_m"]
    t = (hp - (hc - dh)) / (2 * dh) if dh else 0.5
    for prof, color, rotulo, tt in ((hc, GRIS, "centroide", 0.5), (hp, ROJO, "centro de presión", t)):
        px, py = ejes.p(tt * dx, -prof)
        lienzo.circulo(px, py, 5, color, color, nombre=rotulo)
        lienzo.texto(px + 12, py, f"{rotulo}: {numero(prof, 'm')}", color)
    px, py = ejes.p(t * dx, -hp)
    nx, ny = math.sin(ang), -math.cos(ang)  # normal hacia la cara de arriba, en coordenadas de pantalla
    lienzo.flecha(px + 90 * nx, py + 90 * ny, px, py, ROJO, nombre="fuerza")
    lienzo.texto(px + 90 * nx, py + 90 * ny - 6, f"F = {numero(v['fuerza_N'], 'N')}", ROJO)
    return lienzo.esquema("Fuerza sobre una superficie plana", f"F = {numero(v['fuerza_N'], 'N')} aplicada a "
                          f"{numero(hp, 'm')} de profundidad, por debajo del centroide ({numero(hc, 'm')}).",
                          "Profundidades e inclinación a escala.")


def vasos(entrada, v) -> Esquema:
    # el motor llama «interfaz rama 1» a la superficie del denso; el ligero flota en la rama 2
    h1, h2, hl = v["altura_interfaz_rama1_m"], v["altura_interfaz_rama2_m"], v["altura_columna_ligera_m"]
    tope = 1.15 * max(h2 + hl, h1)
    lienzo, ejes = Lienzo(), Ejes(0, 1, 0, tope, (0, 60, 640, 360))
    lienzo.rect(180, 360, 280, 30, _AGUA, "none")
    for x, h in ((180, h1), (400, h2)):
        lienzo.rect(x, ejes.y(h), 60, 360 - ejes.y(h), _AGUA, AZUL, nombre=f"denso {1 if x == 180 else 2}")
        lienzo.linea(x, 50, x, 360, NEGRO, 2)
        lienzo.linea(x + 60, 50, x + 60, 360, NEGRO, 2)
    lienzo.rect(400, ejes.y(h2 + hl), 60, ejes.y(h2) - ejes.y(h2 + hl), "#fbe5c0", NARANJA, nombre="ligero")
    lienzo.linea(180, ejes.y(h2), 460, ejes.y(h2), GRIS, 1, True)
    lienzo.texto(470, ejes.y(h2 + hl / 2), f"ligero: {numero(hl, 'm')}", NARANJA)
    lienzo.texto(470, ejes.y(h2 / 2), f"denso: {numero(h2, 'm')}", AZUL)
    lienzo.texto(170, ejes.y(h1 / 2), f"denso: {numero(h1, 'm')}", AZUL, ancla="end")
    lienzo.texto(170, ejes.y(h1) - 4, f"desnivel {numero(v['diferencia_niveles_m'], 'm')}", GRIS, ancla="end")
    return lienzo.esquema("Vasos comunicantes", f"Columna ligera de {numero(hl, 'm')} en la rama 2; el denso "
                          f"queda a {numero(h1, 'm')} y {numero(h2, 'm')}.", "Alturas a escala.")


def intercambiador(entrada, v) -> Esquema:
    contra = entrada["tipo_flujo"] == "contracorriente"
    ce, cs = entrada["T_caliente_in_K"], v["T_caliente_out_K"]
    fe, fs = entrada["T_frio_in_K"], v["T_frio_out_K"]
    bajo, alto = min(fe, fs, cs), max(ce, fs)
    lienzo, ejes = Lienzo(), Ejes(0, 1, bajo - 0.12 * (alto - bajo), alto + 0.12 * (alto - bajo),
                                  (110, 60, 530, 340))
    lienzo.linea(110, 340, 530, 340, GRIS)
    lienzo.flecha(*ejes.p(0, ce), *ejes.p(1, cs), ROJO, nombre="caliente")
    izq, der = (fs, fe) if contra else (fe, fs)
    if contra:
        lienzo.flecha(*ejes.p(1, der), *ejes.p(0, izq), AZUL, nombre="frío")
    else:
        lienzo.flecha(*ejes.p(0, izq), *ejes.p(1, der), AZUL, nombre="frío")
    for x, t, color, ancla in ((104, ce, ROJO, "end"), (104, izq, AZUL, "end"), (536, cs, ROJO, "start"),
                               (536, der, AZUL, "start")):
        lienzo.texto(x, ejes.y(t) + 4, numero(t, "K"), color, ancla=ancla)
    lienzo.texto(320, 375, f"a lo largo del intercambiador; ε = {numero(v['efectividad'])}, "
                           f"Q = {numero(v['Q_W'], 'W')}", NEGRO, ancla="middle")
    return lienzo.esquema(f"Intercambiador en {entrada['tipo_flujo']}", f"El caliente baja de {numero(ce)} a "
                          f"{numero(cs, 'K')} y el frío sube de {numero(fe)} a {numero(fs, 'K')}.",
                          "Las rectas unen las temperaturas de entrada y salida; el perfil real es curvo.")
