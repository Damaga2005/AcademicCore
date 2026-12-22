# SPDX-License-Identifier: MIT
"""Esquemas de óptica: lente delgada, refracción e incidencia normal."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def lente(entrada, v) -> Esquema | None:
    f, s = v["distancia_focal_f_m"], v["posicion_objeto_s_m"]
    # sin altura de objeto en el enunciado se dibuja uno de referencia: posiciones y aumento no dependen de ella
    y = entrada["altura_objeto_y_m"] if "altura_objeto_y_m" in entrada else 0.1 * abs(f)
    si, m = v.get("posicion_imagen_s_prima_m"), v.get("aumento_lateral")
    if si is None or m is None or not math.isfinite(si) or not y:
        return None
    yi = m * y
    ancho = 1.15 * max(abs(s), abs(si), abs(f))
    alto = 1.25 * max(abs(y), abs(yi))
    lienzo, ejes = Lienzo(), Ejes(-ancho, ancho, -alto, alto, (30, 50, 610, 375))
    lienzo.linea(ejes.x(-ancho), ejes.y(0), ejes.x(ancho), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(-alto), ejes.x(0), ejes.y(alto), AZUL, 3, nombre="lente")
    lienzo.texto(ejes.x(0), ejes.y(alto) - 4, "lente " + ("convergente" if f > 0 else "divergente"), AZUL,
                 12, "middle")
    for x, rotulo in ((f, "F'"), (-f, "F")):
        lienzo.circulo(ejes.x(x), ejes.y(0), 3.5, NEGRO, nombre=rotulo)
        lienzo.texto(ejes.x(x), ejes.y(0) + 18, rotulo, NEGRO, ancla="middle")
    lienzo.flecha(ejes.x(s), ejes.y(0), ejes.x(s), ejes.y(y), VERDE, nombre="objeto")
    lienzo.texto(ejes.x(s), ejes.y(0) + 34, f"objeto s = {numero(s, 'm')}", VERDE, 12, "middle")
    real = si > 0
    lienzo.flecha(ejes.x(si), ejes.y(0), ejes.x(si), ejes.y(yi), ROJO, trazos=not real, nombre="imagen")
    lienzo.texto(ejes.x(si) - 6, ejes.y(0) + (50 if (si > 0) == (s > 0) else 34),
                 f"imagen s' = {numero(si, 'm')}", ROJO, 12, "end")
    # rayos principales: paralelo al eje (sale por F') y por el centro
    for i, altura in enumerate((y, 0.0)):
        lienzo.linea(*ejes.p(s, y), *ejes.p(0.0, altura), color=NARANJA if i == 0 else MORADO, nombre="incidente")
        color = NARANJA if i == 0 else MORADO
        pendiente = (yi - altura) / si
        x_fin = ancho
        if abs(altura + pendiente * x_fin) > alto:
            x_fin = (math.copysign(alto, pendiente) - altura) / pendiente
        lienzo.linea(*ejes.p(0.0, altura), *ejes.p(x_fin, altura + pendiente * x_fin), color=color,
                     nombre=f"saliente{i}")
        if not real:
            lienzo.linea(*ejes.p(0.0, altura), *ejes.p(si, yi), color=color, trazos=True, nombre=f"prolongado{i}")
    naturaleza = "real" if real else "virtual"
    derecha = "derecha" if m > 0 else "invertida"
    lienzo.texto(628, 36, f"imagen {naturaleza}, {derecha}, aumento {numero(m)}", NEGRO, ancla="end")
    return lienzo.esquema("Lente delgada", f"Lente de focal {numero(f, 'm')}; objeto en {numero(s, 'm')}; imagen "
                          f"{naturaleza} y {derecha} en {numero(si, 'm')} con aumento {numero(m)}.",
                          "Escalas horizontal y vertical distintas.")


def snell(entrada, v) -> Esquema:
    n1, n2, t1 = v["n1"], v["n2"], v["angulo_incidencia_deg"]
    total = bool(v["reflexion_total_interna"])
    lienzo, cx, cy, R = Lienzo(), 320.0, 220.0, 160.0
    lienzo.rect(20, cy, 600, 170, "#e3eefb", "#e3eefb")
    lienzo.linea(20, cy, 620, cy, NEGRO, 2.5)
    lienzo.linea(cx, 45, cx, 395, GRIS, 1, True)
    lienzo.texto(30, cy - 12, f"medio 1: n = {numero(n1)}", NEGRO)
    lienzo.texto(30, cy + 24, f"medio 2: n = {numero(n2)}", NEGRO)
    a = math.radians(t1)
    origen = (cx - R * math.sin(a), cy - R * math.cos(a))
    lienzo.linea(*origen, cx, cy, ROJO, 2.4, nombre="incidente")
    medio = (cx - 0.55 * R * math.sin(a), cy - 0.55 * R * math.cos(a))
    lienzo.flecha(*origen, *medio, ROJO)
    reflejado = "" if total else f"reflejado R = {numero(100 * v['reflectancia_R'], '%')}"
    lienzo.flecha(cx, cy, cx + R * math.sin(a), cy - R * math.cos(a), NARANJA, reflejado, nombre="reflejado")
    lienzo.arco(cx, cy, 50, 90, 90 + t1, rotulo=numero(t1, "°"), separa=40)
    if total:
        lienzo.texto(cx + 20, cy + 60, "reflexión total interna: no hay rayo transmitido", ROJO)
        detalle = "reflexión total interna"
    else:
        t2 = v["angulo_refraccion_deg"]
        b = math.radians(t2)
        lienzo.flecha(cx, cy, cx + R * math.sin(b), cy + R * math.cos(b), AZUL,
                      f"refractado T = {numero(100 * v['transmitancia_T'], '%')}", nombre="refractado")
        lienzo.arco(cx, cy, 62, 270, 270 + t2, rotulo=numero(t2, "°"), separa=40)
        detalle = f"refracción a {numero(t2, '°')}"
    critico = v.get("angulo_critico_deg")
    if critico:
        lienzo.texto(628, 40, f"ángulo crítico {numero(critico, '°')}", GRIS, ancla="end")
    return lienzo.esquema("Refracción (ley de Snell)", f"De n={numero(n1)} a n={numero(n2)} con incidencia "
                          f"{numero(t1, '°')}: {detalle}.")


def incidencia_normal(entrada, v) -> Esquema:
    n1, n2, E = entrada["n1"], entrada["n2"], entrada["E_inc_pic"]
    Er, Et = v["E_ref_pic_V_m"], v["E_tra_pic_V_m"]
    lienzo = Lienzo()
    lienzo.rect(320, 45, 300, 340, "#e3eefb", "#e3eefb")
    lienzo.linea(320, 45, 320, 385, NEGRO, 2.5)
    lienzo.texto(40, 65, f"n₁ = {numero(n1)}")
    lienzo.texto(600, 65, f"n₂ = {numero(n2)}", ancla="end")
    lienzo.flecha(80, 140, 300, 140, ROJO, nombre="incidente")
    lienzo.texto(190, 128, f"incidente E = {numero(E, 'V/m')}", ROJO, ancla="middle")
    lienzo.flecha(300, 240, 80, 240, NARANJA, nombre="reflejado")
    lienzo.texto(190, 228, f"reflejada E = {numero(Er, 'V/m')} (R = {numero(100 * v['reflectancia_R'], '%')})",
                 NARANJA, ancla="middle")
    lienzo.flecha(340, 140, 560, 140, AZUL, nombre="transmitido")
    lienzo.texto(450, 128, f"transmitida E = {numero(Et, 'V/m')} (T = {numero(100 * v['transmitancia_T'], '%')})",
                 AZUL, ancla="middle")
    if Er < 0:
        lienzo.texto(190, 262, "signo invertido (cambio de fase de 180°)", NARANJA, 12, "middle")
    return lienzo.esquema("Incidencia normal entre dos medios", f"Onda de {numero(E, 'V/m')} de n={numero(n1)} a "
                          f"n={numero(n2)}: reflejada {numero(Er, 'V/m')}, transmitida {numero(Et, 'V/m')}.")
