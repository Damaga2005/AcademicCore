# SPDX-License-Identifier: MIT
"""Dibujos de gravitación: órbitas, transferencias y campo de varias masas."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Point, Sketch, draws, num, polar, span, sub


def _ellipse(peri: float, apo: float, start: int = 0, stop: int = 360) -> list[Point]:
    """Con el foco en el origen y el periapsis a la derecha."""
    a, c = (peri + apo) / 2, (apo - peri) / 2
    q = math.sqrt(max(peri * apo, 0.0))
    return [(a * math.cos(math.radians(t)) - c, q * math.sin(math.radians(t))) for t in range(start, stop + 1, 3)]


def masses(bodies: list, spot: list, field: list, strong: float, back: list | None = None, title: str = "Varias masas y el campo que crean en el punto P", name: str = "P") -> Sketch | None:
    """Masas y lo que pasa en P; ``back`` es de dónde sale lo que se lleva hasta P."""
    places = [(*m["pos"], 0.0, 0.0)[:3] for m in bodies]
    p = (*spot, 0.0, 0.0)[:3]
    seen = (*places, p, *([(*back, 0.0, 0.0)[:3]] if back else []))
    if any(q[2] for q in seen) or len(places) > 8:
        return None
    size = max(max(q[k] for q in seen) - min(q[k] for q in seen) for k in (0, 1))
    top = max(m["m_kg"] for m in bodies)
    if size <= 0 or top <= 0:
        return None
    b = Board()
    for i, (m, q) in enumerate(zip(bodies, places, strict=True), 1):
        b.line(p[:2], q[:2], role="soft", dash=True)
        b.circle(q[:2], 0.07 * size * (m["m_kg"] / top) ** (1 / 3))
        level = sum(abs(q[1] - o[1]) < 0.3 * size for o in places[:i - 1])      # a la misma altura, una etiqueta debajo y otra encima, o más abajo si por encima pasa la línea a P
        b.text((q[0], q[1] + (-0.15 if level % 2 == 0 else 0.15 if p[1] - q[1] < 0.1 * size else -0.27) * size), f"m{sub(i)} = {num(m['m_kg'])} kg")
    if back:
        b.arrow(seen[-1][:2], p[:2], "speed", "")
        b.dot(seen[-1][:2], "ray", "sale")
    tight = any(0 < q[0] - p[0] < 0.25 * size and abs(q[1] - p[1]) < 0.1 * size for q in places)      # una masa pegada a su derecha taparía el nombre
    b.dot(p[:2], "force", "" if tight else name)
    if tight:
        b.text((p[0], p[1] - 0.15 * size), name)
    if strong:
        b.arrow(p[:2], (p[0] + 0.4 * size * field[0] / strong, p[1] + 0.4 * size * field[1] / strong), "force", f"g = {num(strong)} m/s²")
        b.said.append(f"campo de {num(strong)} m/s²")
    return b.done(title)


@draws("calculadora_camp_gravitatori_newtonia")
def _satellite(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["modo"] == "superposicion_masas":
        return masses(e["masas"], e["punto_eval"], v["g_vector_m_s2"], v["g_modulo_m_s2"])
    R, r = e["R_cuerpo_m"], v["radio_orbita_r_m"]
    if not 0 < R < r:
        return None
    k = 5.0 / r
    b.circle((0.0, 0.0), k * R, "ground")
    b.circle((0.0, 0.0), 5.0, "soft", fill=False, dash=True)
    p = polar((0.0, 0.0), 5.0, 40)
    b.circle(p, 0.18)
    b.vectors("km/s", 3.0, (p, 130, v["velocidad_orbital_m_s"] / 1e3, "speed", "v"))
    b.vectors("m/s²", 1.8, (p, 220, v["gravedad_altura_gh_m_s2"], "force", "g"))
    b.line(polar((0.0, 0.0), k * R, -90), polar((0.0, 0.0), 5.0, -90), role="force")
    b.text((0.0, -5.7), f"altura: {num(v['altura_h_km'])} km")
    b.said.append(f"altura {num(v['altura_h_km'])} km, una vuelta en {num(v['periodo_orbital_h'])} h")
    b.notes.append("El planeta y la órbita están a escala; el satélite, no")
    return b.done("Satélite en órbita circular")


@draws("calculadora_maniobres_hohmann")
def _hohmann(e: dict, v: dict) -> Sketch | None:
    r1, r2 = e["r_inicial_m"], e["r_final_m"]
    if min(r1, r2) <= 0 or r1 == r2:
        return None
    k = 5.0 / max(r1, r2)
    a, c = k * r1, k * r2
    b = Board()
    b.circle((0.0, 0.0), 0.2, "ground")
    b.circle((0.0, 0.0), a, "soft", fill=False)
    b.circle((0.0, 0.0), c, "soft", fill=False)
    half = _ellipse(a, c, 0, 180) if a < c else [(-x, y) for x, y in reversed(_ellipse(c, a, 0, 180))]
    b.line(*half, role="ray")
    up = 1 if r2 > r1 else -1
    b.arrow((a, 0.0), (a, up * 1.8), "force", f"Δv₁ = {num(v['delta_v1_m_s'] / 1e3)} km/s")
    b.arrow((-c, 0.0), (-c, -up * 1.8), "force", f"Δv₂ = {num(v['delta_v2_m_s'] / 1e3)} km/s")
    b.dot((a, 0.0), "speed")
    b.dot((-c, 0.0), "speed")
    b.said += [f"Δv₁ = {num(v['delta_v1_m_s'])} m/s", f"Δv₂ = {num(v['delta_v2_m_s'])} m/s", f"{num(v['tiempo_transferencia_h'])} h de viaje"]
    b.notes.append("Las órbitas están a escala. Las flechas marcan hacia dónde se empuja, no cuánto" + ("" if up > 0 else ": al bajar, las dos frenan"))
    return b.done("Paso de una órbita circular a otra por media elipse")


@draws("calculadora_gravitacio_kepler_orbites")
def _kepler(e: dict, v: dict) -> Sketch | None:
    peri, apo = sorted((e["r_periapsis_m"], e["r_apoapsis_m"]))
    if peri <= 0:
        return None
    k = 5.0 / apo
    p, a = k * peri, k * apo
    b = Board()
    b.line(*_ellipse(p, a), role="ray")
    b.line((-a, 0.0), (p, 0.0), role="soft", dash=True)
    b.circle((0.0, 0.0), 0.3, "ground")
    b.vectors("km/s", 2.4, ((p, 0.0), 90, v["v_periapsis_m_s"] / 1e3, "speed", "v"), ((-a, 0.0), -90, v["v_apoapsis_m_s"] / 1e3, "speed", "v"))
    span(b, (0.0, -0.9), (p, -0.9), f"{num(peri / 1e3)} km")
    span(b, (-a, -0.9 if a > 1.5 * p else -1.9), (0.0, -0.9 if a > 1.5 * p else -1.9), f"{num(apo / 1e3)} km")
    b.said.append(f"excentricidad {num(v['excentricidad'])}")
    b.notes.append("La órbita está a escala; el cuerpo central, en un foco, no")
    return b.done("Órbita elíptica, con el punto más cercano a la derecha y el más lejano a la izquierda")
