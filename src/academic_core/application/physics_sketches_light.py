# SPDX-License-Identifier: MIT
"""Dibujos de luz: dioptrio, rendijas, redes, películas y polarizadores."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, polar, span


def _wave(m: float) -> str:
    return f"λ = {num(1e9 * m)} nm"


def dioptre(e: dict, v: dict) -> Sketch | None:
    """Una superficie esférica entre dos medios. La llama el dibujo de las lentes."""
    n1, n2, R, s, s2 = e["n1"], e["n2"], e["radio_curvatura_R_m"], e["posicion_objeto_s_m"], v.get("posicion_imagen_s_prima_m")
    if s >= 0 or not R or s2 is None or not math.isfinite(s2) or abs(s2) > 40 * abs(s):
        return None
    m = v["aumento_lateral"]
    b = Board(free=True)
    reach = 1.15 * max(abs(s), abs(s2), 1.3 * abs(R))
    tall = 1.35 * max(1.0, abs(m))
    bend = math.copysign(0.06 * reach, R)
    face = [(bend * (k / 12) ** 2, tall * k / 12) for k in range(-12, 13)]
    b.line(*face, (reach, tall), (reach, -tall), face[0], role="ground", fill=True)
    b.line((-reach, 0.0), (reach, 0.0), role="soft")
    b.line(*face)
    b.dot((R, 0.0), "soft", "C")
    b.text((-0.8 * reach, 0.88 * tall), f"n₁ = {num(n1)}")
    b.text((0.8 * reach, 0.88 * tall), f"n₂ = {num(n2)}")
    top, tip = (s, 1.0), (s2, m)
    b.arrow((s, 0.0), top, "force", "Objeto")
    for hit in (1.0, 0.0):
        b.line(top, (0.0, hit), role="ray")
        end_x = s2 if s2 > 0 else reach
        y = hit + (m - hit) * end_x / s2
        if abs(y) > tall:
            end_x, y = end_x * (math.copysign(tall, y) - hit) / (y - hit), math.copysign(tall, y)
        b.line((0.0, hit), (end_x, y), role="ray")
        if s2 < 0:
            b.line((0.0, hit), tip, role="ray", dash=True)
    b.arrow((s2, 0.0), tip, "speed", "Imagen", dash=s2 < 0)
    said = f"imagen {'real' if s2 > 0 else 'virtual'} a {num(abs(s2))} m, {'derecha' if m > 0 else 'invertida'}, con aumento {num(abs(m))}"
    b.notes.append("Las alturas y las distancias van a escalas distintas; la altura del objeto es de muestra")
    if s2 < 0:
        b.notes.append("La imagen es virtual: los rayos no pasan por ella, lo parece al prolongarlos hacia atrás (a trazos)")
    return b.done(f"Superficie {'convexa' if R > 0 else 'cóncava'} de radio {num(abs(R))} m con el objeto a {num(-s)} m: {said}")


@draws("calculadora_interferencia_young_films")
def _films(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["modo"] == "doble_rendija":
        gap = v["interfranja_Delta_y_m"]
        if gap <= 0:
            return None
        for lo, hi in ((-4.4, -1.0), (-0.6, 0.6), (1.0, 4.4)):
            b.line((0.0, lo), (0.0, hi))
        b.arrow((-3.6, 0.0), (-0.4, 0.0), "ray", _wave(e["longitud_onda_m"]), middle=True)
        b.line((8.0, -4.4), (8.0, 4.4), role="ground")
        half = 60
        wave = [(8.0 + 1.5 * math.cos(math.pi * (y := 4.2 * k / half) / 1.4) ** 2, y) for k in range(-half, half + 1)]
        b.line(*wave, role="speed")                          # una franja cada 1,4 unidades
        for y in (0.8, -0.8):
            b.line((0.0, y), (8.0, 1.4), role="ray")
        span(b, (10.1, 0.0), (10.1, 1.4), f"Δy = {num(1e3 * gap)} mm")
        span(b, (0.0, -5.0), (8.0, -5.0), f"L = {num(e['distancia_pantalla_m'])} m")
        b.text((-2.2, 2.0), f"d = {num(1e3 * e['separacion_rendijas_d_m'])} mm")
        b.said.append(f"franjas brillantes cada {num(1e3 * gap)} mm")
        b.notes.append("No está a escala. A la derecha, la intensidad de la luz en la pantalla")
        return b.done("Doble rendija y sus franjas")
    n0, n1, n2 = e["n_medio_exterior"], e["n_pelicula"], e["n_substrato"]
    for y0, y1, role in ((-3.6, -1.2, "ground"), (-1.2, 1.2, "force")):
        b.line((-5.0, y0), (5.0, y0), (5.0, y1), (-5.0, y1), (-5.0, y0), role=role, fill=True)
    for y, text in ((3.4, f"n₀ = {num(n0)}"), (0.0, f"n = {num(n1)}"), (-2.4, f"n₂ = {num(n2)}")):
        b.text((-3.8, y), text)
    b.arrow((-1.6, 4.4), (-0.6, 1.2), "ray", _wave(e["longitud_onda_m"]))
    b.arrow((-0.6, 1.2), (0.4, 4.4), "speed", "1")
    b.line((-0.6, 1.2), (0.0, -1.2), (0.6, 1.2), role="ray")
    b.arrow((0.6, 1.2), (1.6, 4.4), "speed", "2")
    span(b, (4.0, -1.2), (4.0, 1.2), f"{num(1e9 * v['grosor_minimo_m'])} nm")
    b.said.append(f"grosor mínimo de {num(1e9 * v['grosor_minimo_m'])} nm")
    b.notes.append("Los rayos 1 y 2 se anulan entre sí. La luz llega de frente: se dibuja inclinada para separar los rayos")
    return b.done("Capa delgada que quita el reflejo")


@draws("calculadora_difraccio_fraunhofer_i_xarxes")
def _diffraction(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["tipo"] == "red_difraccion":
        d, lam = v["espaciado_red_d_m"], e["longitud_onda_m"]
        if d <= 0:
            return None
        for k in range(-9, 10):
            b.line((0.0, 0.45 * k - 0.13), (0.0, 0.45 * k + 0.13))
        b.arrow((-4.0, 0.0), (-0.4, 0.0), "ray", _wave(lam), middle=True)
        top = min(4, int(d / lam))
        for m in range(-top, top + 1):
            a = math.degrees(math.asin(m * lam / d))
            asked = m == e["orden_m"]
            if asked or abs(m) <= 1 or top <= 2:
                b.arrow((0.0, 0.0), polar((0.0, 0.0), 6.5, a), "speed" if asked else "ray", f"m = {m}".replace("-", "−"))
            else:
                b.arrow((0.0, 0.0), polar((0.0, 0.0), 6.5, a), "ray", "")
        if v["orden_difraccion_visible"] and v["angulo_orden_m_deg"]:
            b.angle((0.0, 0.0), 2.6, 0, v["angulo_orden_m_deg"], f"{num(v['angulo_orden_m_deg'])}°")
            b.said.append(f"el orden {e['orden_m']} sale a {num(v['angulo_orden_m_deg'])} grados")
        b.notes.append("Los ángulos son los de verdad. " + (f"Hay más órdenes, hasta el {int(d / lam)}" if d / lam >= 5 else f"No hay más órdenes: con esta red y esta luz, el último es el {top}"))
        return b.done("Red de difracción y los rayos que salen de ella")
    if e["tipo"] == "abertura_circular":
        th = v["angulo_resolucion_rayleigh_rad"]
        if th <= 0:
            return None
        for lo, hi in ((-3.4, -0.9), (0.9, 3.4)):
            b.line((0.0, lo), (0.0, hi))
        b.text((0.0, 4.0), f"D = {num(1e3 * e['diametro_apertura_D_m'])} mm")
        b.arrow((-3.8, 0.0), (-0.5, 0.0), "ray", _wave(e["longitud_onda_m"]), middle=True)
        for a in (-1, 1):
            b.line((0.0, 0.0), (6.6, 1.6 * a), role="soft", dash=True)
        b.circle((9.6, 0.0), 1.6, "ray", fill=True)
        for r in (2.1, 2.6):
            b.circle((9.6, 0.0), r, "soft", fill=False)
        b.label((3.3, 0.8), (0.0, 1.0), f"θ = {num(v['angulo_resolucion_rayleigh_arcsec'])}″")
        b.said.append(f"el primer anillo oscuro está a {num(v['angulo_resolucion_rayleigh_arcsec'])} segundos de arco")
        b.notes += ["La mancha, vista de frente: un disco claro rodeado de anillos. El ángulo está muy exagerado", "Dos puntos más juntos que ese ángulo se ven como uno (criterio de Rayleigh)"]
        return b.done("Luz que pasa por un agujero redondo y la mancha que deja")
    if e["tipo"] == "rendija_simple":
        for lo, hi in ((-4.4, -0.5), (0.5, 4.4)):
            b.line((0.0, lo), (0.0, hi))
        b.arrow((-3.8, 0.0), (-0.4, 0.0), "ray", _wave(e["longitud_onda_m"]), middle=True)
        b.line((8.0, -4.4), (8.0, 4.4), role="ground")

        def light(y: float) -> float:
            x = math.pi * y / 1.4
            return (math.sin(x) / x) ** 2 if x else 1.0
        b.line(*((8.0 + 2.2 * light(4.2 * k / 70), 4.2 * k / 70) for k in range(-70, 71)), role="speed")
        for y in (1.4, -1.4):
            b.line((0.0, 0.0), (8.0, y), role="ray")
        b.angle((0.0, 0.0), 4.6, 0, math.degrees(math.atan2(1.4, 8.0)), f"{num(math.degrees(v['angulo_primer_minimo_rad']))}°")
        span(b, (10.8, -1.4), (10.8, 1.4), f"{num(1e3 * v['ancho_lineal_central_m'])} mm")
        span(b, (0.0, -5.0), (8.0, -5.0), f"D = {num(e['distancia_pantalla_D_m'])} m")
        b.text((-1.6, 1.4), f"a = {num(1e3 * e['ancho_rendija_a_m'])} mm")
        b.said.append(f"franja central de {num(1e3 * v['ancho_lineal_central_m'])} mm")
        b.notes.append("No está a escala. A la derecha, la intensidad de la luz en la pantalla")
        return b.done("Una rendija y su franja central")
    return None


@draws("fibra_optica_parametros")
def _fiber(e: dict, v: dict) -> Sketch | None:
    n1, n2 = e["n1"], e["n2"]
    if not n1 > n2 >= 1 or e["radio_nucleo_m"] <= 0:
        return None
    b, long = Board(), 14.0
    for y, h, role in ((-2.2, 1.0, "soft"), (-1.2, 2.4, "body"), (1.2, 1.0, "soft")):
        b.line((0.0, y), (long, y), (long, y + h), (0.0, y + h), (0.0, y), role=role, fill=True)
    x, y, way, path = 0.0, 0.0, 1, [(0.0, 0.0)]
    while x < long:                                          # rebota con el mismo ángulo en las dos paredes
        x2 = x + (1.2 - way * y) / 0.6
        path.append((x2, 1.2 * way) if x2 < long else (long, y + way * 0.6 * (long - x)))
        x, y, way = x2, 1.2 * way, -way
    b.line((-3.2, -2.4), (0.0, 0.0), role="ray")
    b.line((-3.2, 2.4), (0.0, 0.0), role="soft", dash=True)
    b.line((-3.2, 0.0), (0.0, 0.0), role="soft", dash=True)
    b.line(*path, role="ray")
    b.label((-2.2, -0.7), (-1.0, 0.0), f"{num(math.degrees(v['angulo_aceptacion_rad']))}°")
    b.text((long - 2.0, 1.7), f"n₂ = {num(n2)}")
    b.label((long, 0.0), (1.0, 0.0), f"n₁ = {num(n1)}")
    b.label((long / 2, -2.2), (0.0, -1.0), f"núcleo de {num(2e6 * e['radio_nucleo_m'])} µm")
    b.said.append(f"entra la luz que llega a menos de {num(math.degrees(v['angulo_aceptacion_rad']))} grados del eje")
    b.notes += [f"Lo que llegue con más de {num(math.degrees(v['angulo_aceptacion_rad']))}° respecto al eje se escapa por la pared", "Los ángulos están exagerados"]
    return b.done("Fibra óptica cortada a lo largo, con un rayo que rebota dentro")


@draws("calculadora_incidencia_oblicua_i_conductors")
def _oblique(e: dict, v: dict) -> Sketch | None:
    i = v["angulo_incidencia_deg"]
    if not 0 <= i < 90:
        return None
    b, metal = Board(), v["tipo_interfaz"] == "conductor_perfecto"
    b.line((-5.0, 0.0), (5.0, 0.0), (5.0, -4.6), (-5.0, -4.6), (-5.0, 0.0), role="ground", fill=True)
    b.line((0.0, 4.6), (0.0, 0.0 if metal else -4.6), role="soft", dash=True)
    b.arrow(polar((0.0, 0.0), 4.4, 90 + i), (0.0, 0.0), "ray")
    b.angle((0.0, 0.0), 1.5, 90, 90 + i, f"{num(i)}°")
    if metal:
        b.arrow((0.0, 0.0), polar((0.0, 0.0), 4.4, 90 - i), "friction", "reflejada")
        b.text((0.0, -2.3), "conductor perfecto")
        b.notes.append("El metal la devuelve entera: delante se forma una onda parada, con nulos cada " + f"{num(100 * v['distancia_entre_nulos_m'])} cm")
        b.said.append(f"nulos cada {num(100 * v['distancia_entre_nulos_m'])} cm")
        return b.done("Onda que llega inclinada a un metal")
    b.text((-4.0, 0.6), f"n₁ = {num(v['n1'])}")
    b.text((-4.0, -0.7), f"n₂ = {num(v['n2'])}")
    te, tm = 100 * v["reflectividad_TE_R"], 100 * v["reflectividad_TM_R"]
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 4.4, 90 - i), "friction", "reflejada")
    if v["es_reflexio_total"]:
        b.notes.append(f"Reflexión total: al otro lado solo hay un campo que se apaga en {num(1e3 * v['profundidad_penetracion_m'])} mm")
        return b.done("Onda que llega inclinada y se refleja entera")
    out = v["angulo_refraccion_deg"]
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 4.4, -90 + out), "ray", "transmitida")
    b.angle((0.0, 0.0), 1.5, -90, -90 + out, f"{num(out)}°")
    b.said += [f"pasa a {num(out)} grados", f"se refleja el {num(te)} % en TE y el {num(tm)} % en TM"]
    b.notes.append(f"Se refleja el {num(te)} % de la potencia con el campo eléctrico perpendicular al papel (TE) y el {num(tm)} % con el campo en el papel (TM)")
    return b.done("Onda que llega inclinada a la frontera de dos medios")


@draws("calculadora_polaritzacio_malus_brewster")
def _polarizers(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["modo"] == "brewster":
        i, r = v["angulo_brewster_deg"], v["angulo_transmitido_deg"]
        b.line((-5.0, 0.0), (5.0, 0.0), (5.0, -4.4), (-5.0, -4.4), (-5.0, 0.0), role="ground", fill=True)
        b.line((0.0, 4.4), (0.0, -4.4), role="soft", dash=True)
        b.text((-4.0, 0.6), f"n₁ = {num(e['n1'])}")
        b.text((-4.0, -0.7), f"n₂ = {num(e['n2'])}")
        b.arrow(polar((0.0, 0.0), 4.6, 90 + i), (0.0, 0.0), "ray")
        b.arrow((0.0, 0.0), polar((0.0, 0.0), 4.6, 90 - i), "speed", "reflejado, polarizado")
        b.arrow((0.0, 0.0), polar((0.0, 0.0), 4.2, r - 90), "ray", "refractado")
        b.angle((0.0, 0.0), 1.5, 90, 90 + i, f"{num(i)}°")
        b.angle((0.0, 0.0), 1.5, -90, r - 90, f"{num(r)}°")
        b.notes.append("A este ángulo, el rayo reflejado y el refractado forman 90°")
        return b.done(f"Luz que llega al ángulo de Brewster, {num(i)} grados")
    angles, light = e["angulos_polarizadores_deg"], v["trazado_intensidades_etapas"]
    if not 1 <= len(angles) <= 5:
        return None
    step = 5.0
    b.text((0.0, 2.7), f"{num(v['intensidad_inicial_W_m2'])} W/m²", role="body")
    b.arrow((-1.4, 0.0), (step - 1.6, 0.0), "ray", "")
    for k, (a, I) in enumerate(zip(angles, light, strict=True), 1):
        c = (k * step, 0.0)
        b.circle(c, 1.5, "ground")
        b.line(polar(c, 1.5, 90 - a), polar(c, -1.5, 90 - a), role="force")
        b.text((c[0], -2.3), f"{num(a)}°")
        b.arrow((c[0] + 1.6, 0.0), (c[0] + step - 1.6, 0.0), "ray", "")
        b.text((c[0] + step / 2, 2.7), f"{num(I)} W/m²", role="body")
        b.said.append(f"tras el polarizador a {num(a)} grados quedan {num(I)} W/m²")
    b.notes.append("La raya de cada polarizador es la dirección que deja pasar, medida desde la vertical")
    return b.done("Luz que atraviesa varios polarizadores")
