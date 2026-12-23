# SPDX-License-Identifier: MIT
"""Dibujos de fluidos: flotación, compuertas, tuberías y tubos en U."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, polar, span


@draws("calculadora_hidrostatica_arquimedes")
def _float(e: dict, v: dict) -> Sketch | None:
    if e["volumen_cuerpo_m3"] <= 0 or v["peso_real_cuerpo_n"] <= 0:
        return None
    b, side = Board(), 2.6
    b.line((-6.0, 0.0), (6.0, 0.0), (6.0, -7.0), (-6.0, -7.0), (-6.0, 0.0), role="ground", fill=True)
    under = v["fraccion_sumergida_pct"] / 100
    floats = under < 1 - 1e-9
    y = -side * under if floats else -4.2                    # la base del cuerpo
    x = -1.8
    b.line((x - side / 2, y), (x + side / 2, y), (x + side / 2, y + side), (x - side / 2, y + side), (x - side / 2, y), fill=True)
    if floats:
        b.line((x - side / 2, 0.0), (x + side / 2, 0.0), role="soft", dash=True)
    mid = y + side / 2
    b.vectors("N", 3.0, ((x - 0.35, mid), -90, v["peso_real_cuerpo_n"], "weight", "Peso"), ((x + 0.35, mid), 90, v["empuje_arquimedes_n"], "force", "Empuje"))
    b.dot((4.3, -6.0), "speed", f"{num(v['presion_absoluta_kpa'])} kPa")
    b.arrow((4.3, 0.0), (4.3, -5.8), "soft", f"h = {num(e['profundidad_h_m'])} m", middle=True)
    if floats:
        b.said.append(f"flota con el {num(100 * under)} % sumergido")
    b.notes.append("El tamaño del cuerpo y la profundidad del punto tienen escalas distintas")
    return b.done("Cuerpo en un líquido y la presión en un punto")


@draws("fuerza_hidrostatica_plana")
def _gate(e: dict, v: dict) -> Sketch | None:
    a, L, h = e["angulo_inclinacion_grados"], e["longitud_m"], e["profundidad_centroide_m"]
    s = math.sin(math.radians(a))
    if not 5 <= a <= 90 or L <= 0 or h - L * s / 2 < -1e-9:
        return None
    b = Board()
    k = 6.0 / max(h + L * s / 2, 1e-12)

    def at(deep: float) -> tuple[float, float]:              # el punto de la recta de la compuerta a esa profundidad
        return deep * k / math.tan(math.radians(a)), -deep * k
    top, low, c, cp = at(h - L * s / 2), at(h + L * s / 2), at(h), at(v["profundidad_centro_presion_m"])
    floor = low[1] - 1.4
    b.line((-5.0, 0.0), (0.0, 0.0), low, (low[0], floor), (-5.0, floor), (-5.0, 0.0), role="ground", fill=True)
    b.line((0.0, 0.0), top, role="soft", dash=True)
    b.line(top, low)
    b.dot(c, "body")
    b.text((c[0] + 0.9, c[1] + 0.25), "centro")
    for i in range(6):                                       # la presión crece con la profundidad
        d = h - L * s / 2 + L * s * i / 5
        if d > 0:
            p = at(d)
            b.arrow(polar(p, 2.2 * d / (h + L * s / 2), 90 + 90 - a + 90), p, "soft", "")
    b.arrow(polar(cp, 3.4, 270 - a), cp, "force", f"F = {num(v['fuerza_N'] / 1e3)} kN")
    b.arrow((-4.6, 0.0), (-4.6, cp[1]), "soft", f"{num(v['profundidad_centro_presion_m'])} m", middle=True)
    b.said.append(f"fuerza de {num(v['fuerza_N'] / 1e3)} kN a {num(v['profundidad_centro_presion_m'])} m de profundidad")
    b.notes.append("La fuerza actúa por debajo del centro de la compuerta, porque abajo hay más presión")
    return b.done("Compuerta que aguanta el agua")


@draws("vasos_comunicantes_estratificados")
def _u_tube(e: dict, v: dict) -> Sketch | None:
    # la rama 2 lleva encima el líquido ligero
    h1, h2, light = v["altura_interfaz_rama1_m"], v["altura_interfaz_rama2_m"], v["altura_columna_ligera_m"]
    if min(h1, h2) <= 0 or light <= 0:
        return None
    top = max(h1, h2 + light)
    k, w, t = 7.0 / top, 1.0, 0.5
    b = Board()
    y1, y2, y3 = k * h1, k * h2, k * (h2 + light)
    b.line((0.0, y1), (0.0, -t), (4 + w, -t), (4 + w, y2), (4.0, y2), (4.0, t - 0.1), (w, t - 0.1), (w, y1), (0.0, y1), role="ground", fill=True)
    b.line((4.0, y2), (4 + w, y2), (4 + w, y3), (4.0, y3), (4.0, y2), role="force", fill=True)
    b.line((0.0, 8.0), (0.0, -t), (4 + w, -t), (4 + w, 8.0))
    b.line((w, 8.0), (w, t - 0.1), (4.0, t - 0.1), (4.0, 8.0))
    b.line((-1.0, y2), (6.0, y2), role="soft", dash=True)
    span(b, (-1.6, y2), (-1.6, y1), f"{num(h1 - h2)} m")
    span(b, (6.4, y2), (6.4, y3), f"{num(light)} m")
    b.notes.append("A la altura de la línea a trazos la presión es la misma en las dos ramas")
    b.said.append(f"el nivel del denso queda {num(h1 - h2)} m más alto en la rama sin líquido ligero")
    return b.done("Tubo en U con dos líquidos que no se mezclan")


@draws("calculadora_hidrodinamica_bernoulli_poiseuille")
def _pipe(e: dict, v: dict) -> Sketch | None:
    d1, d2 = e["diametro_1_m"], e["diametro_2_m"]
    if min(d1, d2) <= 0 or e["velocidad_1_m_s"] <= 0:
        return None
    b, k = Board(), 1.5 / max(d1, d2)
    rise = e["altura_2_m"] - e["altura_1_m"]
    y2 = 0.0 if not rise else math.copysign(3.0, rise)
    r1, r2 = k * d1, k * d2
    b.line((-6.0, r1), (-1.0, r1), (1.0, y2 + r2), (6.0, y2 + r2), (6.0, y2 - r2), (1.0, y2 - r2), (-1.0, -r1), (-6.0, -r1), (-6.0, r1), role="ground", fill=True)
    b.vectors("m/s", 3.2, ((-5.4, 0.0), 0, v["velocidad_1_m_s"], "speed", "v₁"), ((1.8, y2), 0, v["velocidad_2_m_s"], "speed", "v₂"))
    b.text((-3.5, r1 + 0.9), f"p₁ = {num(v['presion_1_kpa'])} kPa")
    b.text((3.8, y2 + max(r2, 0.4) + 0.9), f"p₂ = {num(v['presion_2_kpa'])} kPa")
    b.text((-3.5, -r1 - 0.8), f"⌀ {num(100 * d1)} cm")
    b.text((3.8, y2 - max(r2, 0.4) - 0.8), f"⌀ {num(100 * d2)} cm")
    b.said += [f"presión 1: {num(v['presion_1_kpa'])} kPa", f"presión 2: {num(v['presion_2_kpa'])} kPa"]
    if rise:
        b.notes.append(f"El segundo tramo está {num(abs(rise))} m más {'arriba' if rise > 0 else 'abajo'}; esa altura no va a escala")
    if v["presion_2_kpa"] < 0:
        b.notes.append("La presión 2 sale negativa: con esos datos el líquido no llegaría así, herviría antes")
    return b.done("Tubería que cambia de sección")
