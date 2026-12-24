# SPDX-License-Identifier: MIT
"""Dibujos de partículas cargadas en campos, de la celda de un cristal y de los niveles de una molécula."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Point, Sketch, draws, into, metres, num, out_of, polar, span


def _crosses(b: Board, xs: tuple, ys: tuple) -> None:
    for x in xs:
        for y in ys:
            into(b, (x, y), 0.13, "soft")


@draws("selector_velocitats_wien")
def _selector(e: dict, v: dict) -> Sketch | None:
    q, vel, ok = e["q"], e["v_particula"], v["velocitat_selector_m_s"]
    if not q or vel <= 0 or not ok or e["E"] <= 0 or e["B"] <= 0:
        return None
    b, ratio, side = Board(), vel / ok, 1 if q > 0 else -1
    b.line((-4.5, 2.4), (4.5, 2.4), (4.5, 2.7), (-4.5, 2.7), (-4.5, 2.4), role="plus", fill=True)
    b.line((-4.5, -2.4), (4.5, -2.4), (4.5, -2.7), (-4.5, -2.7), (-4.5, -2.4), role="minus", fill=True)
    _crosses(b, (-1.0, 0.8, 2.6, 4.2), (-1.7, 1.7))
    b.arrow((-6.5, 0.0), (-3.2, 0.0), "speed", f"v = {num(vel / 1e3)} km/s", middle=True)
    b.dot((-3.0, 0.0), "plus" if q > 0 else "minus")
    size = 1.7 / max(ratio, 1.0)
    b.arrow((-3.0, 0.0), (-3.0, -size * side), "weight", "qE")
    b.arrow((-3.0, 0.0), (-3.0, size * ratio * side), "force", "qvB")
    straight = not v["desviacio_detectada"]
    bend = 0.0 if straight else max(-2.0, min(2.0, 2.0 * (ratio - 1) * side)) or 0.4 * side
    b.line(*((-3.0 + 7.5 * t / 20, bend * (t / 20) ** 2) for t in range(21)), role="ray", dash=True)
    b.text((0.0, 3.5), f"Pasa recta la que va a {num(ok / 1e3)} km/s", role="body")
    said = "las dos fuerzas se anulan y sigue recta" if straight else "va demasiado rápida: gana la fuerza magnética" if ratio > 1 else "va demasiado lenta: gana la eléctrica"
    b.said.append(said)
    b.notes.append("El campo magnético entra en el papel. " + said[0].upper() + said[1:])
    return b.done("Selector de velocidades")


@draws("ciclotro_energia_i_frequencia")
def _cyclotron(e: dict, v: dict) -> Sketch | None:
    if not e["q"] or e["R"] <= 0 or e["B"] <= 0:
        return None
    gaps = 2 * v["n_voltes_requerides"]                       # cruza el hueco dos veces por vuelta
    b, n = Board(), max(1, min(24, math.ceil(gaps - 1e-9)))
    for s in (1, -1):
        b.line(*(polar((0.0, 0.25 * s), 4.6, a * s) for a in range(0, 181, 5)), (4.6, 0.25 * s), role="ground", fill=True)
    way = 1 if e["q"] > 0 else -1                            # con B hacia dentro, las positivas giran en contra del reloj
    radii = [4.2 * math.sqrt((i + 1) / n) for i in range(n)]
    x, half = -4.2 * (-1) ** n * 1.0, []
    for i in range(n - 1, -1, -1):                           # de fuera adentro, para acabar en el borde
        up = (n - 1 - i) % 2 == 0
        side = 1 if up else -1
        x_end = x
        x = x_end + 2 * radii[i] * (1 if (up == (way > 0)) else -1)
        c = (x + x_end) / 2
        start = 0 if x > x_end else 180
        sweep = 1 if (start == 0) == (side > 0) else -1
        half.append([polar((c, 0.25 * side), radii[i], start + sweep * a) for a in range(0, 181, 10)])
    path = [p for h in reversed(half) for p in h]
    shift = (max(p[0] for p in half[0]) + min(p[0] for p in half[0])) / 2      # la última media vuelta, centrada
    path = [(p[0] - shift, p[1]) for p in path]
    b.line(*path, role="ray")
    b.dot(path[0], "plus" if e["q"] > 0 else "minus")
    b.arrow(path[-2], path[-1], "speed", f"{num(v['K_max_MeV'])} MeV")
    b.label((0.0, -4.9), (0.0, -0.6), f"R = {metres(e['R'])}")
    b.text((0.0, 5.5), f"El voltaje cambia de signo a {num(v['frequencia_MHz'])} MHz", role="body")
    b.said.append(f"sale con {num(v['K_max_MeV'])} MeV")
    b.notes.append("El campo magnético entra en el papel. Cada vez que cruza el hueco gana energía y el radio crece; el tiempo de media vuelta no cambia")
    if gaps > 24:
        b.notes.append(f"Se dibujan 24 medias vueltas de unas {num(gaps)}")
    return b.done("Ciclotrón visto desde arriba")


@draws("experiment_thomson_relacio_qm")
def _thomson(e: dict, v: dict) -> Sketch | None:
    x1, x2 = e["x1"], e["x2"]
    y1, y = abs(v["delta_y1_mm"]), abs(v["delta_y_total_mm"])
    if min(x1, x2) <= 0 or not y:
        return None
    b = Board(free=True)
    a, whole, k = 9.0 * x1 / (x1 + x2), 9.0, 5.0 / y
    up = 1 if e["q"] < 0 else -1                             # la placa de arriba, positiva: tira de los electrones
    for s, role in ((1, "plus"), (-1, "minus")):
        b.line((0.0, 6.0 * s), (a, 6.0 * s), (a, 6.4 * s), (0.0, 6.4 * s), (0.0, 6.0 * s), role=role, fill=True)
    b.line((whole, -6.5), (whole, 6.5), role="ground")
    b.line((-1.5, 0.0), (whole, 0.0), role="soft", dash=True)
    b.arrow((-1.5, 0.0), (-0.1, 0.0), "speed", f"{num(v['v0_m_s'] / 1e6)} Mm/s")
    b.line(*((a * t / 12, up * k * y1 * (t / 12) ** 2) for t in range(13)), (whole, up * k * y), role="ray")
    b.dot((whole, up * k * y), "ray", f"{num(y)} mm")
    b.said.append(f"se desvía {num(y1)} mm entre las placas y llega a la pantalla a {num(y)} mm")
    b.notes.append(f"Placas de {metres(x1)} y {metres(x2)} hasta la pantalla. En vertical está muy ampliado")
    b.notes.append(f"Entre las placas es una parábola ({num(y1)} mm); después sigue recto")
    return b.done("Haz que se desvía entre dos placas cargadas")


@draws("moment_dipolar_magnetic_i_efecte_hall")
def _hall(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["mode"] == "dipol_espira":
        if not e["I"] or e["B"] <= 0:
            return None
        th = e["theta_deg"]
        for y in (-3.6, 3.6):
            b.arrow((-4.5, y), (4.5, y), "ray", f"B = {num(e['B'])} T" if y > 0 else "")
        ends = polar((0.0, 0.0), 2.0, th + 90), polar((0.0, 0.0), -2.0, th + 90)
        b.line(*ends)
        out_of(b, ends[0], 0.25)
        into(b, ends[1], 0.25)
        b.arrow((0.0, 0.0), polar((0.0, 0.0), 2.8, th), "force", f"μ = {num(v['moment_dipolar_mu_A_m2'])} A·m²")
        b.line((0.0, 0.0), (2.8, 0.0), role="soft", dash=True)
        b.angle((0.0, 0.0), 1.0, 0, th, f"{num(th)}°")
        b.said.append(f"par de {num(abs(v['parell_torsio_tau_N_m']))} N·m")
        b.notes.append(f"La espira se ve de canto. El par, de {num(abs(v['parell_torsio_tau_N_m']))} N·m, la gira hasta poner μ con B")
        return b.done("Espira con corriente dentro de un campo magnético")
    if not e["I"] or not e["B"] or not e["q"]:
        return None
    b.line((-4.5, -1.8), (4.5, -1.8), (4.5, 1.8), (-4.5, 1.8), (-4.5, -1.8), role="ground", fill=True)
    _crosses(b, (-3.6, -1.2, 1.2, 3.6), (-1.0, 1.0))
    b.arrow((-6.5, 0.0), (-4.6, 0.0), "speed", f"I = {num(e['I'])} A", middle=True)
    plus = e["q"] > 0
    # la fuerza sobre los portadores va con I×B sea cual sea su signo: se juntan arriba
    b.dot((0.0, 0.0), "plus" if plus else "minus")
    b.arrow((0.0, 0.0), (2.0, 0.0) if plus else (-2.0, 0.0), "speed", "v")
    b.arrow((0.0, 0.0), (0.0, 1.5), "force", "F")
    for x in range(-4, 5):
        b.text((x, 2.2), "+" if plus else "−", role="plus" if plus else "minus")
        b.text((x, -2.2), "−" if plus else "+", role="minus" if plus else "plus")
    span(b, (5.2, -1.8), (5.2, 1.8), f"{num(1e6 * abs(v['voltatge_Hall_V']))} µV")
    b.said.append(f"voltaje de Hall de {num(1e6 * abs(v['voltatge_Hall_V']))} µV")
    b.notes.append("B entra en el papel. Los portadores se juntan arriba tengan el signo que tengan: por eso el signo del voltaje dice qué carga se mueve")
    return b.done("Efecto Hall en una lámina con corriente")


# -- cristales y moléculas ------------------------------------------------------------------------------------------------

#: Dónde van los átomos de la celda, en partes de su lado.
_CORNERS = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
_FACES = [(0.5, 0.5, 0), (0.5, 0.5, 1), (0.5, 0, 0.5), (0.5, 1, 0.5), (0, 0.5, 0.5), (1, 0.5, 0.5)]
CELLS = {"sc": _CORNERS, "bcc": [*_CORNERS, (0.5, 0.5, 0.5)], "fcc": _CORNERS + _FACES,
         "diamante": [*_CORNERS, *_FACES, (0.25, 0.25, 0.25), (0.75, 0.75, 0.25), (0.75, 0.25, 0.75), (0.25, 0.75, 0.75)]}


def _seen(p: tuple) -> Point:
    """Perspectiva sin fuga: x viene hacia quien mira, y a la derecha y z arriba, como se dibujan las celdas."""
    return 5.0 * p[1] - 2.2 * p[0], 5.0 * p[2] - 1.7 * p[0]


def cut(h: int, k: int, l: int) -> list[tuple]:
    """El trozo del plano hx + ky + lz = c dentro de la celda, con el primer c que la corta sin pasar por un solo punto."""
    low, high = sum(min(0, i) for i in (h, k, l)), sum(max(0, i) for i in (h, k, l))
    for c in sorted(range(low, high + 1), key=lambda c: (c <= 0, abs(c - 1))):
        pts = []
        for i in range(3):                                   # cortes con las doce aristas
            for a in (0, 1):
                for d in (0, 1):
                    o = [a, d]
                    o.insert(i, 0)
                    n = (h, k, l)
                    if n[i]:
                        t = (c - sum(n[j] * o[j] for j in range(3))) / n[i]
                        if -1e-9 <= t <= 1 + 1e-9:
                            o[i] = t
                            if not any(math.dist(o, p) < 1e-6 for p in pts):
                                pts.append(tuple(o))
        if len(pts) >= 3:
            m = [sum(p[j] for p in pts) / len(pts) for j in range(3)]
            size = math.sqrt(h * h + k * k + l * l)
            n = (h / size, k / size, l / size)
            u = [pts[0][j] - m[j] for j in range(3)]
            w = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
            return sorted(pts, key=lambda p: math.atan2(sum((p[j] - m[j]) * w[j] for j in range(3)), sum((p[j] - m[j]) * u[j] for j in range(3))))
    return []


@draws("cristalografia_reticular")
def _cell(e: dict, v: dict) -> Sketch | None:
    atoms, plane = CELLS.get(e["estructura"]), (int(e["h"]), int(e["k"]), int(e["l"]))
    if atoms is None:
        return None
    b = Board()
    face = cut(*plane)
    if face:
        b.line(*(_seen(p) for p in face), _seen(face[0]), role="force", fill=True)
    for p in _CORNERS:
        for i in range(3):
            if not p[i]:
                q = tuple(1 if j == i else p[j] for j in range(3))
                b.line(_seen(p), _seen(q), role="soft", dash=0 in (p[0], q[0]) and p[1] == q[1] == 0 or p[2] == q[2] == 0 and p[1] == q[1] == 0)
    for p in atoms:
        corner, middle = p in _CORNERS, p in _FACES
        b.circle(_seen(p), 0.28, "body" if corner else "minus" if middle else "plus")
    name = "".join(str(i) if i >= 0 else f"{-i}\u0305" for i in plane)
    b.label(_seen((1, 0.5, 0)), (0.0, -0.7), f"a = {num(1e10 * e['constante_red_m'])} Å")
    b.text((1.4, 6.3), f"Planos ({name}), cada {num(1e10 * v['espaciado_d_hkl_m'])} Å", role="body")
    b.said.append(f"los planos ({name}) están cada {num(1e10 * v['espaciado_d_hkl_m'])} Å")
    shared = {"sc": "8 esquinas de un octavo: 1 átomo", "bcc": "8 esquinas de un octavo y el del centro: 2 átomos", "fcc": "8 esquinas de un octavo y 6 caras de medio: 4 átomos", "diamante": "los 4 de la cúbica de caras centradas y 4 dentro: 8 átomos"}
    b.notes.append(f"Por celda, {shared[e['estructura']]}. Los átomos se dibujan pequeños: en realidad se tocan")
    if any(i < 0 for i in plane):
        b.notes.append("La raya encima del número quiere decir que es negativo")
    kinds = {"sc": "cúbica simple", "bcc": "cúbica centrada en el cuerpo", "fcc": "cúbica centrada en las caras", "diamante": "de diamante"}
    return b.done(f"Celda {kinds[e['estructura']]}")


@draws(*(f"niveles_moleculares_{x}" for x in ("rotovibracionales", "acoplados", "anarmonicos", "distorsion_centrifuga", "orden_superior", "tercer_orden", "cuarto_orden", "quinto_orden", "sexto_orden", "dunham_completo")))
def _molecule(e: dict, v: dict) -> Sketch | None:
    J, end, level = int(e["J_inicial"]), int(v["J_final"]), int(e["v_inicial"])
    top = max(J, end, 3)
    if top > 9:
        return None
    b = Board(free=True)
    for base, vib in ((0.0, level), (8.0, level + 1)):
        for j in range(top + 1):
            y = base + 5.6 * j * (j + 1) / (top * (top + 1))
            on = (vib == level and j == J) or (vib == level + 1 and j == end)
            b.line((0.0, y), (6.0, y), role="force" if on else "soft")
            if on or j in (0, top):
                b.text((-0.8, y), f"J = {j}", role="body" if on else "soft")
        b.text((7.0, base + 2.8), f"v = {vib}", role="body")
    y0, y1 = 5.6 * J * (J + 1) / (top * (top + 1)), 8.0 + 5.6 * end * (end + 1) / (top * (top + 1))
    b.arrow((3.0, y0), (3.0, y1), "speed", f"{num(1e6 * v['lambda_m'])} µm", middle=True)
    b.said.append(f"absorbe a {num(1e6 * v['lambda_m'])} µm")
    b.notes.append(f"Rama {v['rama']}: J pasa de {J} a {end}. Los escalones de giro están muy ampliados frente al de vibración")
    return b.done("Niveles de vibración y de giro de una molécula, y la luz que absorbe")
