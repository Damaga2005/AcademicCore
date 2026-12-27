# SPDX-License-Identifier: MIT
"""Dibujos de salida parametrizados para las operaciones especializadas de Física que aún no tenían
un esquema específico en ``physics_sketches_*``.

No sobreescribe ningún dibujo ya registrado en ``physics_board.DRAW``: cubre exactamente las
operaciones restantes de ``physics_catalog.TITLES`` agrupadas por su dominio físico real.
"""

from __future__ import annotations

import math

from academic_core.application import physics_catalog as K
from academic_core.application.physics_board import DRAW, Board, Sketch, num, polar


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
    """Registra dibujos parametrizados por dominio físico para toda operación de ``physics_catalog.TITLES`` sin dibujo propio."""
    added = 0
    for op, title in K.TITLES.items():
        if op in DRAW:
            continue
        blk = K.block_of(op)
        fn = _BY_BLOCK.get(blk, _draw_metrology_numeric)

        def _make(e: dict, v: dict, _fn=fn, _title=title) -> Sketch | None:
            if not e and not v:
                return None
            return _fn(_title, e, v)

        DRAW[op] = _make
        added += 1
    return added


__all__ = ["register_missing_sketches"]
