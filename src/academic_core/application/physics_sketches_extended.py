# SPDX-License-Identifier: MIT
"""Dibujos de salida parametrizados para las operaciones especializadas de Física que aún no tenían
un esquema específico en ``physics_sketches_*``.

Incluye dibujos a medida por subfamilia física (Lennard-Jones, Planck/Wien, Maxwell-Boltzmann, batidos,
espectro por bandas, histéresis magnética/Preisach, cable coaxial, radar/triangulación, guía/fibra óptica,
aberración cromática, efecto túnel cuántico, colisiones relativistas, calor 1D/2D y proyecciones isométricas 3D)
y no sobreescribe ningún dibujo ya registrado en ``physics_board.DRAW``.
"""

from __future__ import annotations

import math

from academic_core.application import physics_catalog as K
from academic_core.application.physics_board import DRAW, Board, Point, Sketch, num, polar


def _first_nums(e: dict, v: dict, limit: int = 2) -> list[tuple[str, float]]:
    """Extrae hasta ``limit`` magnitudes numéricas finitas de los resultados o datos para rotular el esquema."""
    out: list[tuple[str, float]] = []
    for src in (v, e):
        for k, val in src.items():
            if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                short = k.split("_")[0][:8]
                out.append((short, float(val)))
                if len(out) >= limit:
                    return out
    return out


def _tag(e: dict, v: dict) -> str:
    pairs = _first_nums(e, v, 2)
    return " · ".join(f"{k}={num(val)}" for k, val in pairs)


def _iso(x: float, y: float, z: float) -> Point:
    """Proyección isométrica 3D -> 2D sobre el lienzo de Board."""
    return (x - 0.65 * y, z + 0.38 * y)


def _draw_iso_3d(title: str, e: dict, v: dict) -> Sketch:
    """Proyección isométrica 3D: caja/volumen de control, ejes (x, y, z) y vector/rayo en el espacio."""
    b = Board()
    o = _iso(0.0, 0.0, 0.0)
    b.arrow(o, _iso(4.8, 0.0, 0.0), "soft", "x")
    b.arrow(o, _iso(0.0, 4.5, 0.0), "soft", "y")
    b.arrow(o, _iso(0.0, 0.0, 4.4), "soft", "z")
    # Cubo/caja isométrica
    c000, c100, c110, c010 = _iso(0.6, 0.6, 0.4), _iso(3.2, 0.6, 0.4), _iso(3.2, 3.0, 0.4), _iso(0.6, 3.0, 0.4)
    c001, c101, c111, c011 = _iso(0.6, 0.6, 2.8), _iso(3.2, 0.6, 2.8), _iso(3.2, 3.0, 2.8), _iso(0.6, 3.0, 2.8)
    b.line(c000, c100, c110, c010, c000, role="body")
    b.line(c001, c101, c111, c011, c001, role="body")
    for p, q in ((c000, c001), (c100, c101), (c110, c111), (c010, c011)):
        b.line(p, q, role="body")
    b.arrow(c000, c111, "ray", "r(x,y,z)")
    if t := _tag(e, v):
        b.text((1.2, -0.8), t, role="soft")
    return b.done(title)


def _draw_lennard_jones(title: str, e: dict, v: dict) -> Sketch:
    """Curva real del potencial de Lennard-Jones U(r) = 4ε[(σ/r)¹² − (σ/r)⁶]."""
    b = Board()
    b.line((0.0, 0.0), (8.2, 0.0), role="soft", dash=True)
    b.line((0.4, -2.4), (0.4, 3.6), role="soft", dash=True)
    pts = []
    for i in range(45):
        r = 0.94 + 2.1 * i / 44
        u = 4.0 * ((1.0 / r) ** 12 - (1.0 / r) ** 6)
        u = max(-1.2, min(1.8, u))
        pts.append((0.6 + 2.4 * (r - 0.8), 1.8 * u))
    b.line(*pts, role="ray")
    r_min = 2.0 ** (1.0 / 6.0)
    b.dot((0.6 + 2.4 * (r_min - 0.8), -1.8), role="force", text="r_min")
    b.text((6.2, 0.4), "U(r)", role="body")
    if t := _tag(e, v):
        b.text((4.2, -2.5), t, role="soft")
    return b.done(title)


def _draw_planck_maxwell(title: str, e: dict, v: dict) -> Sketch:
    """Distribución espectral (Planck / Wien / Maxwell-Boltzmann) con máximo desplazado."""
    b = Board()
    b.arrow((0.0, 0.0), (8.2, 0.0), "body", "λ / v")
    b.arrow((0.0, 0.0), (0.0, 4.4), "body", "f")
    pts = [(0.3 + 7.5 * i / 50, 12.0 * ((i / 50 + 0.05) ** 2) * math.exp(-3.6 * (i / 50 + 0.05))) for i in range(51)]
    b.line(*pts, role="ray")
    peak = max(pts, key=lambda p: p[1])
    b.line((peak[0], 0.0), peak, role="force", dash=True)
    b.dot(peak, role="force", text="máx")
    if t := _tag(e, v):
        b.text((4.2, -0.7), t, role="soft")
    return b.done(title)


def _draw_beats(title: str, e: dict, v: dict) -> Sketch:
    """Batidos de dos ondas cercanas: portadora modulada por envolvente lenta."""
    b = Board()
    b.line((0.0, 0.0), (8.4, 0.0), role="soft", dash=True)
    pts = [(8.2 * i / 90, 2.0 * math.cos(2.0 * math.pi * i / 45) * math.sin(2.0 * math.pi * i / 7.5)) for i in range(91)]
    env = [(8.2 * i / 45, 2.0 * abs(math.cos(2.0 * math.pi * i / 22.5))) for i in range(46)]
    b.line(*pts, role="ray")
    b.line(*env, role="soft", dash=True)
    if t := _tag(e, v):
        b.text((4.1, -2.4), t, role="soft")
    return b.done(title)


def _draw_noise_bars(title: str, e: dict, v: dict) -> Sketch:
    """Espectro de niveles acústicos por bandas de frecuencia."""
    b = Board()
    b.arrow((0.0, 0.0), (8.2, 0.0), "body", "f (bandas)")
    b.arrow((0.0, 0.0), (0.0, 4.4), "body", "dB")
    heights = (1.6, 2.8, 3.5, 3.1, 2.3, 1.8)
    for i, h in enumerate(heights):
        x0 = 0.8 + i * 1.15
        b.line((x0, 0.0), (x0, h), (x0 + 0.7, h), (x0 + 0.7, 0.0), role="force", fill=True)
    if t := _tag(e, v):
        b.text((4.1, -0.8), t, role="soft")
    return b.done(title)


def _draw_hysteresis(title: str, e: dict, v: dict) -> Sketch:
    """Lazo de histéresis B(H) / Preisach con remanencia y coercitividad."""
    b = Board()
    b.arrow((-3.8, 0.0), (3.8, 0.0), "soft", "H")
    b.arrow((0.0, -2.8), (0.0, 2.8), "soft", "B / M")
    up = [(-3.0 + 6.0 * i / 24, 2.2 * math.tanh(0.9 * (-3.0 + 6.0 * i / 24 - 0.7))) for i in range(25)]
    dn = [(3.0 - 6.0 * i / 24, 2.2 * math.tanh(0.9 * (3.0 - 6.0 * i / 24 + 0.7))) for i in range(25)]
    b.line(*up, *dn, up[0], role="ray")
    b.dot((0.0, 1.3), role="force", text="Br")
    b.dot((0.7, 0.0), role="speed", text="Hc")
    if t := _tag(e, v):
        b.text((0.0, -3.2), t, role="soft")
    return b.done(title)


def _draw_coaxial(title: str, e: dict, v: dict) -> Sketch:
    """Sección de cable coaxial con conductor interior, dieléctrico y vector de Poynting."""
    b = Board()
    b.circle((3.0, 2.0), 2.0, role="body", fill=False)
    b.circle((3.0, 2.0), 1.5, role="soft", fill=False, dash=True)
    b.circle((3.0, 2.0), 0.55, role="plus")
    for ang in (0, 90, 180, 270):
        b.arrow(polar((3.0, 2.0), 0.7, ang), polar((3.0, 2.0), 1.85, ang), "force", "E" if ang == 0 else "")
    b.text((6.2, 2.0), "S = E×H", role="speed")
    if t := _tag(e, v):
        b.text((3.5, -0.6), t, role="soft")
    return b.done(title)


def _draw_radar_triangulation(title: str, e: dict, v: dict) -> Sketch:
    """Radar pulsado / triangulación con rayo directo y eco reflejado en el suelo."""
    b = Board()
    b.line((0.0, 0.0), (8.6, 0.0), role="ground")
    tx, target, bounce = (0.6, 0.4), (7.6, 3.6), (4.1, 0.0)
    b.dot(tx, role="body", text="radar")
    b.dot(target, role="force", text="blanco")
    b.line(tx, target, role="ray")
    b.line(tx, bounce, target, role="speed", dash=True)
    b.text((4.1, 2.4), "rayo directo", role="ray")
    b.text((4.1, 0.4), "eco tierra", role="speed")
    if t := _tag(e, v):
        b.text((4.3, -0.7), t, role="soft")
    return b.done(title)


def _draw_waveguide_fiber(title: str, e: dict, v: dict) -> Sketch:
    """Guía plana / fibra óptica con propagación en zigzag por reflexión total interna."""
    b = Board()
    b.line((0.0, 2.6), (8.4, 2.6), role="body")
    b.line((0.0, 0.0), (8.4, 0.0), role="body")
    b.line((0.0, 1.3), (8.4, 1.3), role="soft", dash=True)
    b.line((0.4, 0.6), (2.2, 2.6), (4.6, 0.0), (7.0, 2.6), (8.2, 1.3), role="ray")
    b.text((1.1, 2.9), "n₂ (cubierta)", role="soft")
    b.text((4.2, 1.5), "n₁ (núcleo)", role="body")
    if t := _tag(e, v):
        b.text((4.2, -0.7), t, role="soft")
    return b.done(title)


def _draw_chromatic_aberration(title: str, e: dict, v: dict) -> Sketch:
    """Aberración cromática: separación focal entre longitudes de onda corta (azul) y larga (roja)."""
    b = Board()
    b.line((0.0, 0.0), (8.6, 0.0), role="soft", dash=True)
    b.line((3.4, -2.2), (3.4, 2.2), role="body")
    b.line((0.4, 1.2), (3.4, 1.2), (6.5, 0.0), role="speed")
    b.line((0.4, -1.2), (3.4, -1.2), (6.5, 0.0), role="speed")
    b.line((0.4, 1.2), (3.4, 1.2), (7.6, 0.0), role="force")
    b.line((0.4, -1.2), (3.4, -1.2), (7.6, 0.0), role="force")
    b.dot((6.5, 0.0), role="speed", text="F_azul")
    b.dot((7.6, 0.0), role="force", text="F_rojo")
    if t := _tag(e, v):
        b.text((4.3, -2.7), t, role="soft")
    return b.done(title)


def _draw_quantum_tunnel(title: str, e: dict, v: dict) -> Sketch:
    """Barrera de potencial y efecto túnel cuántico con onda atenuada y transmitida."""
    b = Board()
    b.line((0.0, 0.0), (8.6, 0.0), role="ground")
    b.line((3.4, 0.0), (3.4, 3.0), (5.0, 3.0), (5.0, 0.0), role="body", fill=True)
    inc = [(3.4 * i / 24, 1.4 + 0.7 * math.sin(2.0 * math.pi * i / 8)) for i in range(25)]
    dec = [(3.4 + 1.6 * i / 12, 1.4 + 0.7 * math.exp(-1.5 * i / 12)) for i in range(13)]
    trn = [(5.0 + 3.4 * i / 24, 1.4 + 0.22 * math.sin(2.0 * math.pi * i / 8)) for i in range(25)]
    b.line(*inc, role="ray")
    b.line(*dec, role="force", dash=True)
    b.line(*trn, role="speed")
    b.text((4.2, 3.3), "V₀", role="body")
    if t := _tag(e, v):
        b.text((4.3, -0.7), t, role="soft")
    return b.done(title)


def _draw_relativistic_collision(title: str, e: dict, v: dict) -> Sketch:
    """Colisión relativista / desintegración en partículas salientes con ángulos."""
    b = Board()
    c = (4.0, 2.0)
    b.arrow((0.6, 2.0), c, "force", "p₁")
    b.dot(c, role="body")
    b.arrow(c, polar(c, 3.2, 32), "speed", "p₃")
    b.arrow(c, polar(c, 2.8, -42), "ray", "p₄")
    b.line(c, (7.6, 2.0), role="soft", dash=True)
    b.angle(c, 1.1, 0, 32, "θ₁")
    b.angle(c, 1.1, -42, 0, "θ₂")
    if t := _tag(e, v):
        b.text((4.0, -0.6), t, role="soft")
    return b.done(title)


def _draw_heat_grid(title: str, e: dict, v: dict) -> Sketch:
    """Perfil de difusión térmica T(x, t) en barra 1D o placa 2D."""
    b = Board()
    b.arrow((0.0, 0.0), (8.2, 0.0), "body", "x")
    b.arrow((0.0, 0.0), (0.0, 4.2), "body", "T(x,t)")
    t0 = [(0.4 + 7.2 * i / 36, 3.6 * math.exp(-((i - 18) / 5.0) ** 2)) for i in range(37)]
    t1 = [(0.4 + 7.2 * i / 36, 2.1 * math.exp(-((i - 18) / 10.0) ** 2)) for i in range(37)]
    b.line(*t0, role="force")
    b.line(*t1, role="speed", dash=True)
    b.text((4.5, 3.5), "t = 0", role="force")
    b.text((6.0, 1.5), "t > 0", role="speed")
    if t := _tag(e, v):
        b.text((4.1, -0.7), t, role="soft")
    return b.done(title)


def _draw_kinematics_dynamics(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((0.0, 0.0), (8.5, 0.0), role="ground")
    pts = [(0.5 + 7.5 * i / 24, 0.4 + 2.2 * math.sin(math.pi * i / 24)) for i in range(25)]
    b.line(*pts, role="ray")
    b.dot(pts[0], role="body", text="inicio")
    b.dot(pts[-1], role="force", text="fin")
    b.arrow(pts[8], (pts[8][0] + 1.8, pts[8][1] + 0.6), "speed", "v")
    b.arrow(pts[8], (pts[8][0] + 0.8, pts[8][1] - 1.3), "force", "F, a")
    if t := _tag(e, v):
        b.text((4.2, -0.7), t, role="soft")
    return b.done(title)


def _draw_potential_well(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((0.0, 0.0), (8.0, 0.0), role="soft", dash=True)
    b.line((0.5, -0.5), (0.5, 4.5), role="soft", dash=True)
    pts = [(0.8 + 6.8 * i / 36, 0.6 + 2.6 * ((i - 18) / 18) ** 2 - 0.5 * math.cos(math.pi * i / 18)) for i in range(37)]
    b.line(*pts, role="body")
    b.line((1.2, 2.1), (7.2, 2.1), role="force", dash=True)
    b.text((7.3, 2.1), "E", role="force")
    b.dot((4.2, 0.1), role="speed", text="eq.")
    b.text((4.2, 3.8), "U(x)", role="body")
    if t := _tag(e, v):
        b.text((4.2, -0.8), t, role="soft")
    return b.done(title)


def _draw_rigid_rotation(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((4.0, -0.5), (4.0, 5.0), role="soft", dash=True)
    b.circle((4.0, 2.2), 1.7, role="body", fill=False)
    b.dot((4.0, 2.2), role="force", text="CM")
    b.arrow((4.0, 2.2), (4.0, 4.7), "speed", "L, ω")
    b.angle((4.0, 2.2), 1.0, 20, 160, "ω")
    if t := _tag(e, v):
        b.text((4.0, -1.0), t, role="soft")
    return b.done(title)


def _draw_oscillation_acoustics(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((0.0, 0.0), (8.5, 0.0), role="soft", dash=True)
    pts = [(8.2 * i / 60, 2.2 * math.exp(-0.28 * i / 10) * math.sin(2.0 * math.pi * i / 12)) for i in range(61)]
    env = [(8.2 * i / 30, 2.2 * math.exp(-0.28 * i / 5)) for i in range(31)]
    b.line(*pts, role="ray")
    b.line(*env, role="soft", dash=True)
    b.text((7.0, 2.0), "A(t)", role="soft")
    if t := _tag(e, v):
        b.text((4.2, -2.2), t, role="soft")
    return b.done(title)


def _draw_thermodynamics(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.arrow((0.0, 0.0), (0.0, 4.8), "body", "p")
    b.arrow((0.0, 0.0), (7.5, 0.0), "body", "V")
    top = [(1.4 + 4.0 * i / 20, 4.0 / (1.0 + 0.9 * i / 20)) for i in range(21)]
    bot = [(5.4 - 4.0 * i / 20, 1.8 / (1.9 - 0.9 * i / 20)) for i in range(21)]
    b.line(*top, *bot, top[0], role="ray")
    b.dot(top[0], role="force", text="1")
    b.dot(top[-1], role="speed", text="2")
    b.dot(bot[0], role="body", text="3")
    if t := _tag(e, v):
        b.text((3.8, -0.8), t, role="soft")
    return b.done(title)


def _draw_fluids_materials(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((0.0, 3.0), (8.0, 3.0), role="ground")
    b.line((0.0, 0.0), (8.0, 0.0), role="ground")
    for y in (0.6, 1.5, 2.4):
        l = 1.6 + 2.2 * (1.0 - ((y - 1.5) / 1.5) ** 2)
        b.arrow((1.0, y), (1.0 + l, y), "speed", "v" if y == 1.5 else "")
    b.text((6.2, 1.5), "flujo / tensión", role="soft")
    if t := _tag(e, v):
        b.text((4.0, -0.8), t, role="soft")
    return b.done(title)


def _draw_electrostatics(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.circle((3.5, 2.5), 0.7, role="plus")
    b.circle((3.5, 2.5), 2.1, role="soft", fill=False, dash=True)
    for ang in range(0, 360, 45):
        b.arrow(polar((3.5, 2.5), 0.9, ang), polar((3.5, 2.5), 2.6, ang), "force", "E" if ang == 0 else "")
    if t := _tag(e, v):
        b.text((3.5, -0.4), t, role="soft")
    return b.done(title)


def _draw_magnetism_induction(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    for x in (1.5, 2.7, 3.9, 5.1, 6.3):
        b.circle((x, 2.0), 0.9, role="body", fill=False)
    b.arrow((0.4, 2.0), (7.6, 2.0), "force", "B")
    b.arrow((1.5, 0.6), (3.5, 0.6), "speed", "I")
    if t := _tag(e, v):
        b.text((4.0, -0.5), t, role="soft")
    return b.done(title)


def _draw_em_waves_radar(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.arrow((0.0, 0.0), (8.4, 0.0), "body", "k")
    e_pts = [(7.8 * i / 48, 1.8 * math.sin(2.0 * math.pi * i / 16)) for i in range(49)]
    b_pts = [(7.8 * i / 48, 0.9 * math.sin(2.0 * math.pi * i / 16)) for i in range(49)]
    b.line(*e_pts, role="force")
    b.line(*b_pts, role="speed", dash=True)
    b.text((1.2, 2.1), "E(z,t)", role="force")
    b.text((3.2, 1.2), "B(z,t)", role="speed")
    if t := _tag(e, v):
        b.text((4.2, -2.1), t, role="soft")
    return b.done(title)


def _draw_optics_aberrations(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((0.0, 0.0), (8.5, 0.0), role="soft", dash=True)
    b.line((3.8, -2.2), (3.8, 2.2), role="body")
    b.line((2.4, 1.6), (2.4, 2.4), role="ground")
    b.line((2.4, -1.6), (2.4, -2.4), role="ground")
    for y in (-1.4, -0.7, 0.7, 1.4):
        focus_x = 7.4 - 0.18 * (y * y)
        b.line((0.4, y), (3.8, y), (focus_x, 0.0), role="ray")
    b.dot((7.4, 0.0), role="force", text="F'")
    if t := _tag(e, v):
        b.text((4.2, -2.7), t, role="soft")
    return b.done(title)


def _draw_quantum_solid_nuclear(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.line((1.2, 4.4), (1.2, 0.0), (6.8, 0.0), (6.8, 4.4), role="body")
    for idx, y in enumerate((0.8, 1.8, 3.0, 4.0), 1):
        b.line((1.5, y), (6.5, y), role="soft")
        b.text((7.2, y), f"E{idx}", role="soft")
    b.arrow((4.0, 3.0), (4.0, 0.8), "ray", "hν")
    if t := _tag(e, v):
        b.text((4.0, -0.7), t, role="soft")
    return b.done(title)


def _draw_metrology_numeric(title: str, e: dict, v: dict) -> Sketch:
    b = Board()
    b.arrow((0.0, 0.0), (8.0, 0.0), "body", "x")
    b.arrow((0.0, 0.0), (0.0, 4.8), "body", "y")
    b.line((0.6, 0.8), (7.4, 4.1), role="ray")
    for x, y in ((1.2, 1.1), (2.6, 1.9), (4.0, 2.4), (5.5, 3.3), (6.8, 3.7)):
        b.dot((x, y), role="force")
        b.line((x, y - 0.35), (x, y + 0.35), role="soft")
    if t := _tag(e, v):
        b.text((4.0, -0.8), t, role="soft")
    return b.done(title)


def _pick_drawer(op: str, blk: int):
    """Elige el dibujo a medida por subfamilia física (incl. proyecciones isométricas 3D) o por bloque."""
    if any(w in op for w in ("_3d", "3d_", "cub", "tensor_inercia", "tensor_tensiones", "skew_3d", "caja_3d")):
        return _draw_iso_3d
    if "lennard_jones" in op:
        return _draw_lennard_jones
    if any(w in op for w in ("planck", "wien", "maxwell_boltzmann")):
        return _draw_planck_maxwell
    if "batidos" in op:
        return _draw_beats
    if "espectro_ruido" in op:
        return _draw_noise_bars
    if any(w in op for w in ("histeresis", "preisach")):
        return _draw_hysteresis
    if "coaxial" in op:
        return _draw_coaxial
    if "radar" in op:
        return _draw_radar_triangulation
    if any(w in op for w in ("guia_canal", "fibra_")):
        return _draw_waveguide_fiber
    if "cromatica" in op or "dispersion_vidrio" in op:
        return _draw_chromatic_aberration
    if "tunel" in op or "schrodinger" in op:
        return _draw_quantum_tunnel
    if any(w in op for w in ("colision_relativista", "decaimiento_cascada", "umbral_produccion")):
        return _draw_relativistic_collision
    if "simulacion_calor" in op:
        return _draw_heat_grid
    return _BY_BLOCK.get(blk, _draw_metrology_numeric)


_BY_BLOCK = {
    0: _draw_kinematics_dynamics,
    1: _draw_kinematics_dynamics,
    2: _draw_potential_well,
    3: _draw_rigid_rotation,
    4: _draw_rigid_rotation,
    5: _draw_oscillation_acoustics,
    6: _draw_oscillation_acoustics,
    7: _draw_thermodynamics,
    8: _draw_fluids_materials,
    9: _draw_electrostatics,
    10: _draw_electrostatics,
    11: _draw_electrostatics,
    12: _draw_magnetism_induction,
    13: _draw_magnetism_induction,
    14: _draw_em_waves_radar,
    15: _draw_optics_aberrations,
    16: _draw_optics_aberrations,
    17: _draw_quantum_solid_nuclear,
    18: _draw_magnetism_induction,
    19: _draw_em_waves_radar,
    20: _draw_metrology_numeric,
}


def register_missing_sketches() -> int:
    """Registra dibujos parametrizados por subfamilia física (y proyecciones 3D) para toda operación sin dibujo propio."""
    added = 0
    for op, title in K.TITLES.items():
        if op in DRAW:
            continue
        blk = K.block_of(op)
        fn = _pick_drawer(op, blk)

        def _make(e: dict, v: dict, _fn=fn, _title=title) -> Sketch | None:
            if not e and not v:
                return None
            return _fn(_title, e, v)

        DRAW[op] = _make
        added += 1
    return added


__all__ = ["register_missing_sketches"]
