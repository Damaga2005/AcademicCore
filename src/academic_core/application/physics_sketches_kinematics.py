# SPDX-License-Identifier: MIT
"""Dibujos de vectores en el plano: polares, tangente y normal, momento de una fuerza, impulso, ejes que giran, hodógrafa y centro de masas."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Point, Sketch, draws, into, metres, num, out_of, polar, sub


def _flat(*vectors: list) -> bool:
    """Si todos caben en el papel: los que salen de él no se dibujan, porque la flecha engañaría."""
    return all(len(v) < 3 or abs(v[2]) <= 1e-9 * math.hypot(*v) for v in vectors)


def _way(v: list) -> tuple[float, float]:
    """Dirección en grados y módulo."""
    return math.degrees(math.atan2(v[1], v[0])), math.hypot(v[0], v[1])


def _turn(b: Board, at: Point, value: float, name: str, unit: str) -> None:
    """Un vector perpendicular al papel."""
    if value:
        (out_of if value > 0 else into)(b, at, 0.28, "normal")
        b.label(at, (0.0, -0.5), f"{name} = {num(abs(value))} {unit}")
        b.said.append(f"{name} de {num(abs(value))} {unit}, {'hacia fuera del papel' if value > 0 else 'hacia dentro del papel'}")
    else:
        b.notes.append(f"{name} vale cero")


def _axes(b: Board, size: float) -> None:
    b.arrow((-0.6, 0.0), (size, 0.0), "soft", "x")
    b.arrow((0.0, -0.6), (0.0, size), "soft", "y")
    b.text((-0.45, -0.45), "O")


@draws("cinematica_polar")
def _polar(e: dict, v: dict) -> Sketch | None:
    if v["r"] <= 0:
        return None
    b, phi = Board(), math.degrees(v["phi"])
    p = polar((0.0, 0.0), 5.0, phi)
    _axes(b, 3.5)
    b.line((0.0, 0.0), p, role="body")
    b.angle((0.0, 0.0), 1.2, 0, math.remainder(phi, 360), f"φ = {num(math.remainder(phi, 360))}°")
    b.label(polar((0.0, 0.0), 2.8, phi), polar((0.0, 0.0), 0.6, phi + 90), f"r = {metres(v['r'])}")
    b.dot(p, "body")
    for radial, across, role, name, unit, size in ((v["v_r"], v["v_phi"], "speed", "v", "m/s", 3.2), (v["a_r"], v["a_phi"], "force", "a", "m/s²", 2.6)):
        whole = math.hypot(radial, across)
        if not whole:
            b.notes.append(f"{name} vale cero y no se dibuja")
            continue
        k = size / whole
        one, two = polar(p, k * radial, phi), polar(p, k * across, phi + 90)
        tip = one[0] + two[0] - p[0], one[1] + two[1] - p[1]
        if min(abs(radial), abs(across)) > 0.02 * whole:     # las dos componentes, y el rectángulo que cierran
            b.arrow(p, one, role, f"{name}_r".replace("_r", "ᵣ"), dash=True)
            b.arrow(p, two, role, f"{name}ᵩ", dash=True)
            b.line(one, tip, two, role="soft", dash=True)
        b.arrow(p, tip, role, f"{name} = {num(whole)} {unit}")
        b.said.append(f"{name} de {num(whole)} {unit}, con {num(radial)} hacia fuera y {num(across)} de través")
    b.notes.append("Velocidad y aceleración tienen cada una su escala. A trazos, sus componentes: la radial y la que es perpendicular al radio")
    return b.done(f"Punto en polares, a {metres(v['r'])} del origen")


@draws("componentes_intrinsecas")
def _intrinsic(e: dict, v: dict) -> Sketch | None:
    if not _flat(e["v"], e["a"]) or not v["v_modulo"]:
        return None
    b = Board()
    along = _way(v["e_t"])[0]
    if v["a_n"] > 1e-9 * (v["a_modulo"] or 1.0):
        inward = _way(v["e_n"])[0]
        c = polar((0.0, 0.0), 4.0, inward)
        b.line(*(polar(c, 4.0, inward + 180 + t) for t in range(-60, 61, 4)), role="body")
        b.line(c, (0.0, 0.0), role="soft", dash=True)
        b.dot(c, "soft", f"centro, a ρ = {metres(v['radio_curvatura_rho'])}")
        b.notes.append("El arco es el círculo que mejor se ciñe a la trayectoria en ese punto; no está a la escala de las flechas")
    else:
        b.line(polar((0.0, 0.0), -4.0, along), polar((0.0, 0.0), 4.0, along))
        b.notes.append("La aceleración va con la velocidad: la trayectoria es recta en ese instante")
        inward = along + 90
    b.dot((0.0, 0.0), "body")
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 3.0, along), "speed", f"v = {num(v['v_modulo'])} m/s")
    b.said.append(f"velocidad de {num(v['v_modulo'])} m/s")
    b.vectors("m/s²", 2.6, ((0.0, 0.0), *_way(e["a"]), "force", "a"), ((0.0, 0.0), along, v["a_t"], "friction", "aₜ"), ((0.0, 0.0), inward, v["a_n"], "normal", "aₙ"))
    return b.done("Velocidad y aceleración de un punto, con la parte tangente y la normal")


@draws("momento_cinetico_particula", "momento_fuerza_y_fuerzas_centrales")
def _moment(e: dict, v: dict) -> Sketch | None:
    if not _flat(e["r"], e["v"], *([e["F"]] if "F" in e else [])):
        return None
    where, far = _way(e["r"])
    if not far:
        return None
    b, k = Board(), 5.0 / far
    p = polar((0.0, 0.0), 5.0, where)
    b.dot((0.0, 0.0), "body", "O")
    b.arrow((0.0, 0.0), p, "body", f"r = {metres(far)}", middle=True)
    todo = [("speed", "p" if "F" not in e else "v", _way(e["v"]), "kg·m/s" if "F" not in e else "m/s", e["m"] if "F" not in e else 1.0)]
    if "F" in e:
        todo.append(("force", "F", _way(e["F"]), "N", 1.0))
    for role, name, (angle, size), unit, times in todo:
        if not size:
            b.notes.append(f"{name} vale cero y no se dibuja")
            continue
        foot_at = 5.0 * math.cos(math.radians(where - angle))
        foot = p[0] - polar((0.0, 0.0), foot_at, angle)[0], p[1] - polar((0.0, 0.0), foot_at, angle)[1]
        arm = math.hypot(*foot)
        if role == todo[-1][0] and arm > 0.35 and abs(foot_at) < 14:      # el brazo: lo que dista O de la recta
            b.line(p, foot, role="soft", dash=True)
            b.line((0.0, 0.0), foot, role="normal", dash=True)
            b.label((foot[0] / 2, foot[1] / 2), polar((0.0, 0.0), 0.5, angle), f"d = {metres(arm / k)}")
        b.arrow(p, polar(p, 2.8, angle), role, f"{name} = {num(size * times)} {unit}")
        b.said.append(f"{name} de {num(size * times)} {unit}")
    aside = polar((0.0, 0.0), -1.6, where)
    if "F" in e:
        _turn(b, aside, v["momento_fuerza"][2], "M", "N·m")
        if v["es_fuerza_central"]:
            b.notes.append("La fuerza apunta a O o se aleja de él: su momento es cero y L se conserva")
    else:
        _turn(b, aside, v["momento_cinetico"][2], "L", "kg·m²/s")
    b.notes.append("d es lo que dista O de la recta a trazos: el momento es ese brazo por el módulo del vector")
    return b.done("Momento respecto a O" if "F" in e else "Momento cinético de una partícula respecto a O")


@draws("leyes_newton")
def _forces(e: dict, v: dict) -> Sketch | None:
    forces = e["fuerzas"]
    if not _flat(*forces) or len(forces) > 8:
        return None
    b, o = Board(), (0.0, 0.0)
    b.circle(o, 0.4)
    some = [(o, *_way(f), "weight", f"F{sub(i)}" if len(forces) > 1 else "F") for i, f in enumerate(forces, 1)]
    if len(forces) > 1:
        some.append((o, *_way(v["fuerza_resultante"]), "force", "Suma"))
    b.vectors("N", 4.0, *some)
    if v["aceleracion_modulo"]:
        b.notes.append(f"La aceleración va con la suma de fuerzas: {num(v['fuerza_modulo'])} N entre {num(v['m'])} kg son {num(v['aceleracion_modulo'])} m/s²")
    return b.done("Fuerzas sobre un cuerpo y su suma")


@draws("impulso_y_momento_lineal")
def _impulse(e: dict, v: dict) -> Sketch | None:
    p, q, j = v["p_inicial"], v["p_final"], v["impulso"]
    if not _flat(p, q, j):
        return None
    top = max(math.hypot(*p), math.hypot(*q), math.hypot(*j))
    if not top:
        return None
    b, k = Board(), 5.0 / top
    one, two = (k * p[0], k * p[1]), (k * q[0], k * q[1])
    if abs(one[0] * two[1] - one[1] * two[0]) < 1.5:          # casi en línea: uno debajo de otro, para que se lean
        side = _way(j if math.hypot(*j) else p)[0] - 90
        at = [polar((0.0, 0.0), 1.1 * i, side) for i in range(3)]
        b.vectors("kg·m/s", 5.0, (at[0], *_way(p), "soft", "p antes"), ((at[1][0] + one[0], at[1][1] + one[1]), *_way(j), "force", "Impulso"), (at[2], *_way(q), "speed", "p después"))
    else:
        b.vectors("kg·m/s", 5.0, ((0.0, 0.0), *_way(p), "soft", "p antes"), (one, *_way(j), "force", "Impulso"), ((0.0, 0.0), *_way(q), "speed", "p después"))
    if v["fuerza_media_modulo"]:
        b.notes.append(f"Ese impulso en {num(e['delta_t'])} s es una fuerza media de {num(v['fuerza_media_modulo'])} N")
    return b.done("El impulso es lo que cambia la cantidad de movimiento")


@draws("movimiento_relativo_rotatorio")
def _turning(e: dict, v: dict) -> Sketch | None:
    w = e["omega"]
    if not _flat(e["r_prime"], e["v_rel"], v["v_absoluta"], v["a_absoluta"]) or math.hypot(w[0], w[1]) > 1e-9 * (abs(w[2]) or 1.0):
        return None
    where, far = _way(e["r_prime"])
    if not far:
        return None
    b, o, p = Board(), (0.0, 0.0), polar((0.0, 0.0), 4.0, where)
    b.circle(o, 5.4, "ground")
    b.dot(o, "body")
    b.line(o, p, role="soft", dash=True)
    b.label(polar(o, 2.0, where), polar(o, 0.6, where + 90), f"r′ = {metres(far)}")
    if w[2]:
        turn = [polar(o, 5.9, where + 180 + s * math.copysign(1, w[2])) for s in range(-22, 23, 4)]
        b.line(*turn[:-1], role="speed")
        b.arrow(turn[-2], turn[-1], "speed", f"ω = {num(abs(w[2]))} rad/s")
        b.said.append(f"gira a {num(abs(w[2]))} rad/s")
    b.dot(p, "body")
    still = math.hypot(*e["v_rel"])
    b.vectors("m/s", 2.8, (p, *_way(v["v_absoluta"]), "speed", "v"), *([(p, *_way(e["v_rel"]), "ray", "v relativa")] if still else []))
    b.vectors("m/s²", 2.4, *((p, *_way(v[key]), role, name) for key, role, name in (("a_centripeta", "force", "a centrípeta"), ("a_coriolis", "friction", "a de Coriolis")) if math.hypot(*v[key])))
    if not still:
        b.notes.append("El cuerpo está quieto respecto a la plataforma: no hay Coriolis")
    b.notes.append("Visto desde arriba y desde fuera. Velocidades y aceleraciones tienen cada una su escala")
    return b.done("Un cuerpo sobre una plataforma que gira")


@draws("hodografa_trayectoria")
def _hodograph(e: dict, v: dict) -> Sketch | None:
    all_v = e["velocidades_m_s"]
    if len(all_v) > 12:
        return None
    b, k = Board(), 5.0 / v["rapidez_maxima_m_s"]
    b.arrow((-0.5, 0.0), (5.6, 0.0), "soft", "vₓ")
    b.arrow((0.0, -0.5), (0.0, 5.6), "soft", "v_y".replace("_y", "ᵧ"))
    tips = [(k * x, k * y) for x, y, *_ in all_v]
    for i, tip in enumerate(tips, 1):
        b.arrow((0.0, 0.0), tip, "speed", f"v{sub(i)} = {num(math.hypot(*tip) / k)} m/s")
    b.line(*tips, role="force")
    b.said.append(f"la curva mide {num(v['longitud_hodografa_m_s'])} m/s")
    b.notes.append("Todas las velocidades desde el mismo punto. La línea que une sus puntas es la hodógrafa")
    return b.done(f"Hodógrafa de {len(all_v)} velocidades")


@draws("centro_de_masas_continuo")
def _centre(e: dict, v: dict) -> Sketch | None:
    if e["R"] <= 0:
        return None
    b, k = Board(), 5.0 / e["R"]
    arc = [polar((0.0, 0.0), 5.0, a) for a in range(0, 181, 5)]
    if e["geometria"] == "alambre_semicircular":
        b.line(*arc)
        b.line((-5.0, 0.0), (5.0, 0.0), role="soft", dash=True)
    else:
        b.line(*arc, arc[0], fill=True)
    c = (k * v["r_CM"][0], k * v["r_CM"][1])
    b.line((0.0, 0.0), c, role="force")
    b.dot(c, "force", f"CM, a {metres(v['y_CM'])}")
    b.dot((0.0, 0.0), "soft")
    b.line((0.0, 0.0), polar((0.0, 0.0), 5.0, 30), role="soft")
    b.label(polar((0.0, 0.0), 3.0, 30), (0.3, -0.6), f"R = {metres(e['R'])}")
    b.said.append(f"el centro de masas está a {metres(v['y_CM'])} del centro del círculo")
    if e["geometria"] == "alambre_semicircular":
        b.notes.append("En el alambre, el centro de masas queda fuera del material")
    return b.done("Alambre en semicírculo" if e["geometria"] == "alambre_semicircular" else "Placa en semicírculo")


@draws("colision_masa_pesada")
def _wall(e: dict, v: dict) -> Sketch | None:
    b, o = Board(), (0.0, 0.0)
    came, went = (e["v_xi"], e["v_yi"]), (v["v_xf"], v["v_yf"])
    side = 1 if came[0] >= e["V0_x"] else -1                 # el muro está hacia donde va la bola
    b.line((0.0, -4.0), (1.4 * side, -4.0), (1.4 * side, 4.0), (0.0, 4.0), (0.0, -4.0), role="ground", fill=True)
    b.dot(o, "body")
    k = 5.0 / max(math.hypot(*came), math.hypot(*went), abs(e["V0_x"]))
    for vel, name, start in ((came, "Antes", True), (went, "Después", False)):
        angle, size = _way(vel)
        a, c = (polar(o, -k * size, angle), o) if start else (o, polar(o, k * size, angle))
        b.arrow(a, c, "soft" if start else "speed", f"{name}: {num(size)} m/s", middle=True)
        b.said.append(f"{name.lower()}, {num(size)} m/s")
    if e["V0_x"]:
        b.arrow((0.7 * side, 3.2), (0.7 * side + k * e["V0_x"], 3.2), "force", f"Muro: {num(abs(e['V0_x']))} m/s")
    b.notes.append("Lo que va a lo largo del muro no cambia; lo que va contra él, sí")
    return b.done("Rebote en algo mucho más pesado")
