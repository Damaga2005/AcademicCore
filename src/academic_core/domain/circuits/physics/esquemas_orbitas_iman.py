# SPDX-License-Identifier: MIT
"""Esquemas de órbitas y de cargas y corrientes en campo magnético."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def _campo(lienzo, x0, y0, x1, y1, paso=55) -> None:
    """Campo saliendo del papel: puntos en rejilla."""
    for x in range(int(x0), int(x1), paso):
        for y in range(int(y0), int(y1), paso):
            lienzo.circulo(x, y, 2, GRIS, GRIS, nombre="B")


def hohmann(entrada, v) -> Esquema:
    r1, r2 = entrada["r_inicial_m"], entrada["r_final_m"]
    R = max(r1, r2)
    lienzo, cx, cy, k = Lienzo(), 320.0, 215.0, 160.0 / R
    lienzo.circulo(cx, cy, r1 * k, color=AZUL, nombre="órbita inicial")
    lienzo.circulo(cx, cy, r2 * k, color=VERDE, nombre="órbita final")
    a, c = (r1 + r2) / 2 * k, (r2 - r1) / 2 * k
    b = math.sqrt(a ** 2 - c ** 2)
    lienzo.curva([(cx - c + a * math.cos(u), cy - b * math.sin(u)) for u in (math.pi * i / 90 for i in range(91))],
                 ROJO, 2.2, True, nombre="transferencia")
    lienzo.circulo(cx, cy, 7, NARANJA, NARANJA, nombre="cuerpo central")
    sube = 1 if r2 > r1 else -1  # al bajar de órbita los dos impulsos frenan
    for x, dv, rotulo, lado in ((cx + r1 * k, abs(v["delta_v1_m_s"]), "Δv1", sube),
                                (cx - r2 * k, abs(v["delta_v2_m_s"]), "Δv2", -sube)):
        lienzo.circulo(x, cy, 4, ROJO, ROJO, nombre=rotulo)
        lienzo.flecha(x, cy, x, cy - 55 * lado, ROJO, nombre=f"impulso {rotulo}")
        lienzo.texto(x + 6, cy - 55 * lado, f"{rotulo} = {numero(dv, 'm/s')}", ROJO)
    lienzo.texto(20, 45, f"r inicial {numero(v['r_inicial_km'], 'km')}", AZUL)
    lienzo.texto(20, 63, f"r final {numero(v['r_final_km'], 'km')}", VERDE)
    lienzo.texto(620, 385, f"viaje {numero(v['tiempo_transferencia_h'], 'h')}", ROJO, ancla="end")
    return lienzo.esquema("Transferencia de Hohmann", f"De {numero(v['r_inicial_km'], 'km')} a "
                          f"{numero(v['r_final_km'], 'km')} con dos impulsos que suman "
                          f"{numero(v['delta_v_total_m_s'], 'm/s')}.", "Radios a escala.")


def kepler(entrada, v) -> Esquema:
    a, e = v["semieje_mayor_km"], v["excentricidad"]
    lienzo, cx, cy = Lienzo(), 320.0, 215.0
    A = 220.0
    B = min(160.0, A * math.sqrt(1 - e ** 2))
    A = B / math.sqrt(1 - e ** 2)
    if A > 250:
        A, B = 250.0, 250.0 * math.sqrt(1 - e ** 2)
    c = A * e
    lienzo.curva([(cx + A * math.cos(u), cy - B * math.sin(u)) for u in (2 * math.pi * i / 180 for i in range(181))],
                 AZUL, nombre="órbita")
    lienzo.circulo(cx + c, cy, 7, NARANJA, NARANJA, nombre="foco")
    for x, vel, rotulo, sentido, ancla in ((cx + A, v["v_periapsis_m_s"], "periapsis", 1, "end"),
                                           (cx - A, v["v_apoapsis_m_s"], "apoapsis", -1, "start")):
        largo = 70 * vel / v["v_periapsis_m_s"]
        lienzo.circulo(x, cy, 4, ROJO, ROJO, nombre=rotulo)
        lienzo.flecha(x, cy, x, cy - largo * sentido, ROJO, nombre=f"v {rotulo}")
        lienzo.texto(x, cy - (largo + 10) * sentido + 4, numero(vel, "m/s"), ROJO, ancla=ancla)
        lienzo.texto(x - 8 * sentido, cy + 18, rotulo, GRIS, 12, ancla)
    lienzo.texto(320, 45, f"a = {numero(a, 'km')}, e = {numero(e)}, T = "
                          f"{numero(v['periodo_orbital_min'], 'min')}", NEGRO, ancla="middle")
    return lienzo.esquema("Órbita elíptica", f"Semieje {numero(a, 'km')}, excentricidad {numero(e)}; más rápido "
                          f"en el periapsis.", "La elipse tiene su excentricidad real.")


def carga_en_campo(entrada, v) -> Esquema:
    lienzo, cx, cy, r = Lienzo(), 320.0, 225.0, 130.0
    _campo(lienzo, 70, 70, 600, 390)
    lienzo.circulo(cx, cy, r, color=AZUL, grosor=2, nombre="órbita")
    q = entrada["q"]
    giro = -1 if q > 0 else 1  # con B saliente, una carga positiva gira en sentido horario
    lienzo.circulo(cx, cy - r, 11, ROJO if q > 0 else AZUL, NEGRO, nombre="carga")
    lienzo.texto(cx, cy - r + 4.5, "+" if q > 0 else "−", "#ffffff", 14, "middle")
    lienzo.flecha(cx, cy - r, cx - 100 * giro, cy - r, VERDE, nombre="velocidad")
    lienzo.texto(cx - 105 * giro, cy - r - 8, f"v = {numero(entrada['v'], 'm/s')}", VERDE,
                 ancla="start" if giro < 0 else "end")
    lienzo.flecha(cx, cy - r + 12, cx, cy - r + 70, ROJO, "F", nombre="fuerza")
    lienzo.linea(cx, cy, cx + r, cy, GRIS, 1, True)
    lienzo.texto(cx + r / 2, cy - 8, f"r = {numero(v['radi_orbita_m'], 'm')}", NEGRO, ancla="middle")
    lienzo.texto(30, 45, f"B = {numero(entrada['B'], 'T')} saliendo del papel", GRIS)
    lienzo.texto(620, 45, f"f = {numero(v['frequencia_Hz'], 'Hz')}", NEGRO, ancla="end")
    return lienzo.esquema("Carga en un campo magnético", f"Gira con radio {numero(v['radi_orbita_m'], 'm')} a "
                          f"{numero(v['frequencia_Hz'], 'Hz')}; la fuerza apunta al centro.",
                          "Se dibuja la proyección perpendicular a B.")


def selector(entrada, v) -> Esquema:
    E, B, q = entrada["E"], entrada["B"], entrada["q"]
    lienzo = Lienzo()
    lienzo.linea(130, 110, 510, 110, AZUL, 6, nombre="placa -")
    lienzo.linea(130, 320, 510, 320, ROJO, 6, nombre="placa +")
    _campo(lienzo, 160, 140, 500, 310)
    for x in (200, 440):
        lienzo.flecha(x, 312, x, 240, NARANJA, nombre="E")
    lienzo.texto(208, 290, f"E = {numero(E, 'V/m')}", NARANJA)
    lienzo.texto(320, 345, f"B = {numero(B, 'T')} saliendo del papel", GRIS, ancla="middle")
    desvia = bool(v["desviacio_detectada"])
    # E hacia arriba y B saliendo: qvB empuja abajo y qE arriba si q > 0; al revés si q < 0
    abajo = (entrada["v_particula"] > v["velocitat_selector_m_s"]) == (q > 0)
    camino = [(30.0, 215.0), (130.0, 215.0)]
    camino += [(130 + 380 * t, 215 + ((80 if abajo else -80) if desvia else 0) * t * t)
               for t in (i / 30 for i in range(1, 31))]
    lienzo.curva(camino, VERDE, 2.4, nombre="trayectoria")
    (x0, y0), (x1, y1) = camino[-2], camino[-1]
    lienzo.flecha(x1, y1, x1 + 3 * (x1 - x0), y1 + 3 * (y1 - y0), VERDE, nombre="salida")
    lienzo.texto(320, 80, f"pasa recto con v = E/B = {numero(v['velocitat_selector_m_s'], 'm/s')}", VERDE,
                 ancla="middle")
    estado = ("se desvía hacia " + ("abajo" if abajo else "arriba")) if desvia else "pasa recto"
    lienzo.texto(30, 362, f"esta partícula (q {'> 0' if q > 0 else '< 0'}, "
                          f"{numero(entrada['v_particula'], 'm/s')}) {estado}", NEGRO)
    return lienzo.esquema("Selector de velocidades", f"Solo pasa recto quien va a "
                          f"{numero(v['velocitat_selector_m_s'], 'm/s')}; esta partícula {estado}.",
                          "La curvatura es esquemática; el sentido de la desviación, no.")


def espectrometro(entrada, v) -> Esquema:
    r1, r2 = v["r1_m"], v["r2_m"]
    R = max(r1, r2)
    lienzo, x0, y0, k = Lienzo(), 90.0, 330.0, 240.0 / R
    _campo(lienzo, 70, 60, 600, 320)
    lienzo.linea(40, y0, 610, y0, NEGRO, 3, nombre="detector")
    for r, color, rotulo in ((r1, AZUL, "m1"), (r2, ROJO, "m2")):
        lienzo.curva([(x0 + r * k * (1 - math.cos(u)), y0 - r * k * math.sin(u))
                      for u in (math.pi * i / 90 for i in range(91))], color, 2, nombre=rotulo)
        lienzo.texto(x0 + 2 * r * k, y0 + (20 if rotulo == "m1" else 38), f"{rotulo}: r = {numero(r, 'm')}", color,
                     ancla="middle")
    lienzo.flecha(x0, 390, x0, y0 + 4, VERDE, nombre="haz")
    lienzo.texto(620, 45, f"separación en el detector {numero(v['separacio_impacte_detector_mm'], 'mm')}",
                 NEGRO, ancla="end")
    return lienzo.esquema("Espectrómetro de masas", f"Radios {numero(r1, 'm')} y {numero(r2, 'm')}: se separan "
                          f"{numero(v['separacio_impacte_detector_mm'], 'mm')}.", "Semicircunferencias a escala.")


def hilos(entrada, v) -> Esquema | None:
    if entrada["mode"] != "dos_fils":
        return None
    atrae = bool(v["tipus_interaccio_atraccio"])
    lienzo = Lienzo()
    for x, I, hacia in ((230, entrada["I1"], 1), (410, entrada["I2"], 1 if atrae else -1)):
        lienzo.linea(x, 70, x, 340, NEGRO, 4, nombre="hilo")
        lienzo.flecha(x - 16, 205 + 55 * hacia, x - 16, 205 - 55 * hacia, NARANJA, nombre="corriente")
        lienzo.texto(x - 24, 130, f"I = {numero(abs(I), 'A')}", NARANJA, ancla="end")
    d = 1 if atrae else -1
    lienzo.flecha(232, 230, 232 + 60 * d, 230, ROJO, nombre="F1")
    lienzo.flecha(408, 230, 408 - 60 * d, 230, ROJO, nombre="F2")
    lienzo.texto(320, 370, f"distancia {numero(entrada['distancia'], 'm')}", GRIS, ancla="middle")
    lienzo.texto(320, 45, f"se {'atraen' if atrae else 'repelen'}: F/L = {numero(v['dF_dl_N_m'], 'N/m')}", ROJO,
                 ancla="middle")
    return lienzo.esquema("Dos hilos con corriente", f"Los hilos se {'atraen' if atrae else 'repelen'} con "
                          f"{numero(v['dF_dl_N_m'], 'N/m')}.", "Disposición; la separación no está a escala.")


def varilla(entrada, v) -> Esquema:
    B, l, vel = entrada["B"], entrada["l"], entrada["v"]
    lienzo = Lienzo()
    _campo(lienzo, 110, 110, 560, 330)
    lienzo.linea(90, 100, 580, 100, NEGRO, 3, nombre="rail")
    lienzo.linea(90, 330, 580, 330, NEGRO, 3, nombre="rail")
    lienzo.linea(90, 100, 90, 180, NEGRO, 3)
    lienzo.linea(90, 250, 90, 330, NEGRO, 3)
    lienzo.rect(75, 180, 30, 70, "#ffffff", NEGRO, nombre="R")
    lienzo.texto(68, 220, f"R = {numero(entrada['R'], 'Ω')}", NEGRO, ancla="end")
    lienzo.linea(360, 90, 360, 340, AZUL, 8, nombre="varilla")
    lienzo.flecha(364, 180, 460, 180, VERDE, nombre="velocidad")
    lienzo.texto(466, 184, f"v = {numero(vel, 'm/s')}", VERDE)
    lienzo.flecha(356, 260, 260, 260, ROJO, nombre="frenado")
    lienzo.texto(254, 264, f"F = {numero(v['forca_frenat_N'], 'N')}", ROJO, ancla="end")
    lienzo.texto(372, 320, f"l = {numero(l, 'm')}", AZUL)
    lienzo.texto(320, 60, f"fem = {numero(v['fem_V'], 'V')}, I = {numero(v['corrent_A'], 'A')}, "
                          f"B = {numero(B, 'T')}", NEGRO, ancla="middle")
    return lienzo.esquema("Varilla sobre raíles", f"La fem es {numero(v['fem_V'], 'V')} y la fuerza de frenado "
                          f"{numero(v['forca_frenat_N'], 'N')}, contra la velocidad.", "B sale del papel.")
