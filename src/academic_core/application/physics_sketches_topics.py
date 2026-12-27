# SPDX-License-Identifier: MIT
"""Dibujos de salida para ``despeje_de_formulas`` (trazado de rayos en una y dos lentes, plano inclinado, tiro parabólico,
péndulo electrostático, dos masas gravitatorias, refracción, muelle, prensa, órbita) y operaciones directas de Física
que aún no contaban con esquema geométrico.
"""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, polar


def _val(e: dict, v: dict, *keys: str) -> float | None:
    """Devuelve el primer valor numérico finito presente en valores de salida o entrada (acepta sufijos _en_<tema>)."""
    for src in (v, e):
        for k in keys:
            x = src.get(k)
            if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x):
                return float(x)
            base, _, unit = k.rpartition("_")
            if base:
                for sk, sx in src.items():
                    if sk.startswith(base + "_en_") and sk.endswith("_" + unit) and isinstance(sx, (int, float)) and not isinstance(sx, bool) and math.isfinite(sx):
                        return float(sx)
    return None


def _draw_lens_symbol(b: Board, x: float, h: float, converging: bool, label: str) -> None:
    b.line((x, -h), (x, h), role="body")
    tip = 0.14 * h
    if converging:
        b.line((x - tip, h - tip), (x, h), (x + tip, h - tip), role="body")
        b.line((x - tip, -h + tip), (x, -h), (x + tip, -h + tip), role="body")
    else:
        b.line((x - tip, h + tip), (x, h), (x + tip, h + tip), role="body")
        b.line((x - tip, -h - tip), (x, -h), (x + tip, -h - tip), role="body")
    b.text((x, h + 0.18 * h), label, role="body")


def _sketch_single_lens(e: dict, v: dict) -> Sketch | None:
    f = _val(e, v, "distancia_focal_m", "focal_m")
    s = _val(e, v, "distancia_objeto_m")
    si = _val(e, v, "distancia_imagen_m")
    y = _val(e, v, "tamano_objeto_m") or 0.05
    yi = _val(e, v, "tamano_imagen_m")
    if f is None or s is None or si is None or not f or not s:
        return None
    if yi is None:
        yi = -y * si / s
    span = max(abs(s), abs(si), abs(f), 0.1)
    h = max(abs(y), abs(yi), 0.25 * span) * 1.35
    b = Board(free=True)
    x_min = min(-s, si, -abs(f)) - 0.35 * span
    x_max = max(-s, si, abs(f)) + 0.35 * span
    b.line((x_min, 0.0), (x_max, 0.0), role="soft", dash=True)
    _draw_lens_symbol(b, 0.0, h, f > 0, f"f'={num(f)} m")
    for fx, lbl in ((-abs(f), "F"), (abs(f), "F'")):
        b.dot((fx, 0.0), role="body", text=lbl)
    b.arrow((-s, 0.0), (-s, y), "force", f"y={num(y)} m")
    b.arrow((si, 0.0), (si, yi), "speed", f"y'={num(yi)} m")
    b.line((-s, y), (0.0, y), (si, yi), role="ray")
    b.line((-s, y), (0.0, 0.0), (si, yi), role="ray")
    return b.done(f"Trazado de rayos en lente {'convergente' if f > 0 else 'divergente'} (f' = {num(f)} m)")


def _sketch_two_lenses(e: dict, v: dict) -> Sketch | None:
    f1 = _val(e, v, "focal_1_m", "focal_m")
    f2 = _val(e, v, "focal_2_m", "focal_m")
    L = _val(e, v, "separacion_m")
    s1 = _val(e, v, "distancia_objeto_m")
    i1 = _val(e, v, "distancia_imagen_1_m")
    i2 = _val(e, v, "distancia_imagen_final_m")
    y = _val(e, v, "tamano_objeto_m") or 0.1
    y1 = _val(e, v, "tamano_imagen_1_m")
    y2 = _val(e, v, "tamano_imagen_final_m")
    if None in (f1, f2, L, s1, i1, i2) or not s1 or not L:
        return None
    if y1 is None:
        y1 = -y * i1 / s1
    if y2 is None:
        s2 = L - i1
        y2 = -y1 * i2 / s2 if s2 else y1
    x_obj = -s1
    x_im1 = i1
    x_im2 = L + i2
    span = max(L, abs(x_obj), abs(x_im2), 0.2)
    h = max(abs(y), abs(y1), abs(y2), 0.2 * span) * 1.45
    b = Board(free=True)
    x_min = min(x_obj, 0.0, x_im1, x_im2) - 0.25 * span
    x_max = max(x_obj, L, x_im1, x_im2) + 0.25 * span
    b.line((x_min, 0.0), (x_max, 0.0), role="soft", dash=True)
    _draw_lens_symbol(b, 0.0, h, f1 > 0, f"L₁ (f={num(f1)} m)")
    _draw_lens_symbol(b, L, h, f2 > 0, f"L₂ (f={num(f2)} m)")
    for fx, lbl in ((-f1, "F₁"), (f1, "F₁'"), (L - f2, "F₂"), (L + f2, "F₂'")):
        b.dot((fx, 0.0), role="body", text=lbl)
    b.arrow((x_obj, 0.0), (x_obj, y), "force", f"y={num(y)} m")
    b.arrow((x_im1, 0.0), (x_im1, y1), "soft", f"y₁={num(y1)} m")
    b.arrow((x_im2, 0.0), (x_im2, y2), "speed", f"y₂={num(y2)} m")
    b.line((x_obj, y), (0.0, y), (x_im1, y1), role="ray")
    b.line((x_obj, y), (0.0, 0.0), (x_im1, y1), role="ray")
    b.line((x_im1, y1), (L, y1), (x_im2, y2), role="ray")
    b.line((x_im1, y1), (L, 0.0), (x_im2, y2), role="ray")
    return b.done(f"Trazado de rayos en sistema de dos lentes separadas {num(L)} m")


def _sketch_refraction(e: dict, v: dict) -> Sketch | None:
    n1 = _val(e, v, "indice_1") or 1.0
    n2 = _val(e, v, "indice_2", "indice_refraccion")
    ang_i = _val(e, v, "angulo_incidencia_deg", "angulo_limite_deg")
    ang_r = _val(e, v, "angulo_refraccion_deg")
    if n2 is None or not n2:
        return None
    if ang_i is None:
        ang_i = 35.0
    if ang_r is None:
        s = n1 * math.sin(math.radians(ang_i)) / n2
        ang_r = math.degrees(math.asin(s)) if abs(s) <= 1.0 else 90.0
    b = Board()
    b.line((-5.0, 0.0), (5.0, 0.0), role="body")
    b.line((0.0, -4.2), (0.0, 4.2), role="soft", dash=True)
    p_in = polar((0.0, 0.0), 4.0, 90.0 + ang_i)
    p_out = polar((0.0, 0.0), 4.0, -90.0 + ang_r)
    b.arrow(p_in, (0.0, 0.0), "ray", f"i={num(ang_i)}°")
    b.arrow((0.0, 0.0), p_out, "speed", f"r={num(ang_r)}°")
    b.text((-3.4, 2.6), f"n₁ = {num(n1)}", role="soft")
    b.text((-3.4, -2.6), f"n₂ = {num(n2)}", role="soft")
    return b.done(f"Refracción entre n₁={num(n1)} y n₂={num(n2)}")


def _sketch_parabolic(e: dict, v: dict) -> Sketch | None:
    R = _val(e, v, "alcance_m", "alcance_horizontal_m")
    H = _val(e, v, "altura_maxima_m", "altura_m")
    if R is None or H is None or R <= 0 or H <= 0:
        return None
    b = Board(free=True)
    pts = [(R * i / 40, 4 * H * (i / 40) * (1 - i / 40)) for i in range(41)]
    b.line((0.0, 0.0), (R * 1.1, 0.0), role="ground")
    b.line(*pts, role="ray")
    b.dot((R / 2, H), role="body", text=f"H={num(H)} m")
    b.dot((R, 0.0), role="body", text=f"R={num(R)} m")
    return b.done(f"Trayectoria parabólica (H={num(H)} m, R={num(R)} m)")


def _sketch_inclined_plane(e: dict, v: dict) -> Sketch | None:
    al = _val(e, v, "angulo_deg")
    m = _val(e, v, "masa_kg")
    g = _val(e, v, "gravedad_m_s2") or 9.8
    if al is None or not 0 < al < 90:
        return None
    c, s = math.cos(math.radians(al)), math.sin(math.radians(al))
    b = Board()
    foot, top = (0.0, 0.0), (10 * c, 10 * s)
    b.line(foot, (top[0], 0.0), top, foot, role="ground", fill=True)
    b.angle(foot, 1.8, 0, al, f"{num(al)}°")
    x, y = 5.5 * c, 5.5 * s
    up = al + 90
    corners = [polar(polar((x, y), dx, al), dy, up) for dx, dy in ((-0.9, 0.0), (0.9, 0.0), (0.9, 1.2), (-0.9, 1.2))]
    b.line(*corners, corners[0], fill=True)
    mid = polar((x, y), 0.6, up)
    N = _val(e, v, "fuerza_normal_N") or ((m or 1.0) * g * c)
    Fr = _val(e, v, "fuerza_rozamiento_N") or 0.0
    vecs = [(mid, -90, (m or 1.0) * g, "weight", "mg"), (polar((x, y), 1.2, up), up, N, "normal", "N")]
    if Fr > 0:
        vecs.append(((x, y), al, Fr, "friction", "Fr"))
    b.vectors("N", 4.0, *vecs)
    return b.done(f"Plano inclinado {num(al)}°")


def _sketch_electrostatic_pendulum(e: dict, v: dict) -> Sketch | None:
    th = _val(e, v, "angulo_vertical_deg")
    L = _val(e, v, "longitud_hilo_m") or 0.3
    Fe = _val(e, v, "fuerza_electrica_N") or 1.0
    m = _val(e, v, "masa_esfera_kg") or 1e-4
    g = _val(e, v, "gravedad_m_s2") or 9.8
    if th is None or not 0 < th < 85:
        return None
    b = Board()
    vis_th = max(th, 14.0)
    pivot = (0.0, 5.0)
    b.line((-3.0, 5.0), (3.0, 5.0), role="ground")
    b.line(pivot, (0.0, 0.5), role="soft", dash=True)
    p_l = polar(pivot, 4.2, -90 - vis_th)
    p_r = polar(pivot, 4.2, -90 + vis_th)
    b.line(pivot, p_l, role="body")
    b.line(pivot, p_r, role="body")
    b.circle(p_l, 0.35, role="plus")
    b.circle(p_r, 0.35, role="plus")
    b.text((0.6, 3.6), f"θ={num(th)}°", role="soft")
    b.vectors("N", 2.0, (p_r, -90, m * g, "weight", "mg"), (p_r, 0, Fe, "force", "Fe"))
    return b.done(f"Péndulo electrostático (L={num(L)} m, θ={num(th)}°)")


def _sketch_two_masses(e: dict, v: dict) -> Sketch | None:
    m1 = _val(e, v, "masa_1_kg")
    m2 = _val(e, v, "masa_2_kg")
    r2 = _val(e, v, "distancia_final_m", "distancia_inicial_m")
    x1 = _val(e, v, "distancia_equilibrio_m1_m")
    if None in (m1, m2, r2) or not r2:
        return None
    b = Board()
    b.line((0.0, 0.0), (8.0, 0.0), role="soft", dash=True)
    b.circle((0.0, 0.0), 0.55, role="body")
    b.text((0.0, 0.9), f"m₁={num(m1)} kg", role="body")
    b.circle((8.0, 0.0), 0.38, role="body")
    b.text((8.0, 0.9), f"m₂={num(m2)} kg", role="body")
    if x1 is not None and 0 < x1 < r2:
        px = 8.0 * x1 / r2
        b.dot((px, 0.0), role="force", text=f"F=0 (x={num(x1)} m)")
    return b.done(f"Dos masas separadas {num(r2)} m")


def _sketch_spring(e: dict, v: dict) -> Sketch | None:
    k = _val(e, v, "constante_N_m")
    x = _val(e, v, "alargamiento_m")
    F = _val(e, v, "fuerza_N")
    if k is None and x is None:
        return None
    b = Board()
    b.line((0.0, -1.5), (0.0, 1.5), role="ground")
    pts = [(0.0, 0.0)] + [(0.6 + 0.5 * i, 0.45 if i % 2 else -0.45) for i in range(8)] + [(4.8, 0.0)]
    b.line(*pts, role="body")
    b.line((4.8, -0.7), (6.2, -0.7), (6.2, 0.7), (4.8, 0.7), (4.8, -0.7), fill=True)
    if F is not None and F != 0:
        b.arrow((6.2, 0.0), (8.2, 0.0), "force", f"F={num(F)} N")
    b.text((2.5, -1.2), f"k={num(k)} N/m" if k is not None else "muelle", role="soft")
    return b.done("Sistema masa-muelle (ley de Hooke)")


def _sketch_orbit(e: dict, v: dict) -> Sketch | None:
    R = _val(e, v, "radio_planeta_m", "radio_m")
    r = _val(e, v, "radio_orbita_m")
    if r is None and R is None:
        return None
    b = Board()
    b.circle((0.0, 0.0), 1.4, role="ground")
    b.circle((0.0, 0.0), 3.8, role="soft", fill=False, dash=True)
    b.dot((3.8, 0.0), role="body", text="satélite")
    b.arrow((3.8, 0.0), (3.8, 2.0), "speed", "v")
    b.arrow((3.8, 0.0), (2.2, 0.0), "force", "Fg")
    return b.done("Órbita circular gravitatoria")


def _sketch_hydraulic_press(e: dict, v: dict) -> Sketch | None:
    F1 = _val(e, v, "fuerza_1_N")
    F2 = _val(e, v, "fuerza_2_N")
    b = Board()
    b.line((0.0, 3.0), (0.0, 0.0), (6.0, 0.0), (6.0, 3.0), role="body")
    b.line((1.2, 3.0), (1.2, 1.0), (3.2, 1.0), (3.2, 3.0), role="body")
    b.arrow((0.6, 4.2), (0.6, 2.8), "force", f"F₁={num(F1)} N" if F1 else "F₁")
    b.arrow((4.6, 2.8), (4.6, 4.5), "speed", f"F₂={num(F2)} N" if F2 else "F₂")
    return b.done("Prensa hidráulica (principio de Pascal)")


@draws("despeje_de_formulas")
def _despeje(e: dict, v: dict) -> Sketch | None:
    tema = str(e.get("tema") or "")
    if tema in ("lente", "lente_dos_posiciones"):
        return _sketch_single_lens(e, v)
    if tema in ("dos_lentes", "dos_lentes_iguales"):
        return _sketch_two_lenses(e, v)
    if tema in ("refraccion", "angulo_limite", "luz_que_no_sale", "luz_en_un_medio"):
        return _sketch_refraction(e, v)
    if tema in ("parabolico", "horizontal"):
        return _sketch_parabolic(e, v)
    if tema == "plano_inclinado":
        return _sketch_inclined_plane(e, v)
    if tema == "pendulo_electrostatico":
        return _sketch_electrostatic_pendulum(e, v)
    if tema == "dos_masas_gravitacion":
        return _sketch_two_masses(e, v)
    if tema in ("muelle", "muelle_colgado"):
        return _sketch_spring(e, v)
    if tema in ("orbita", "planeta"):
        return _sketch_orbit(e, v)
    if tema == "prensa":
        return _sketch_hydraulic_press(e, v)
    return None


# -- operaciones directas sin dibujo previo -------------------------------------------------------------------------------

@draws("calculadora_cinematica_mru_mrua_parabolico")
def _kinematics_direct(e: dict, v: dict) -> Sketch | None:
    R = _val(e, v, "alcance_horizontal_m", "posicion_final_x_m", "desplazamiento_m")
    H = _val(e, v, "altura_maxima_m", "y0")
    if R is not None and H is not None and R > 0 and H > 0:
        return _sketch_parabolic({"alcance_m": R, "altura_maxima_m": H}, {})
    b = Board()
    b.line((0.0, 0.0), (8.0, 0.0), role="ground")
    b.dot((0.8, 0.0), role="body", text="x₀")
    b.dot((7.0, 0.0), role="body", text="x(t)")
    b.arrow((0.8, 0.6), (3.8, 0.6), "speed", "v")
    return b.done("Movimiento rectilíneo / parabólico")


@draws("trabajo_y_potencia")
def _work_power(e: dict, v: dict) -> Sketch | None:
    al = _val(e, v, "angulo_deg") or 0.0
    F = _val(e, v, "fuerza_N") or 10.0
    d = _val(e, v, "desplazamiento_m") or 5.0
    b = Board()
    b.line((-1.0, 0.0), (8.0, 0.0), role="ground")
    b.line((0.5, 0.0), (2.1, 0.0), (2.1, 1.2), (0.5, 1.2), (0.5, 0.0), fill=True)
    b.arrow((2.1, 0.6), polar((2.1, 0.6), 3.0, al), "force", f"F={num(F)} N")
    b.arrow((0.5, -0.5), (6.5, -0.5), "speed", f"d={num(d)} m")
    return b.done(f"Trabajo de fuerza F a {num(al)}°")


@draws("cuna_sin_rozamiento")
def _wedge(e: dict, v: dict) -> Sketch | None:
    th = _val(e, v, "angulo_deg", "theta_deg") or 30.0
    return _sketch_inclined_plane({"angulo_deg": th, "masa_kg": _val(e, v, "masa_bloque_kg", "m") or 1.0}, {})


@draws("masa_reducida_y_dos_cuerpos")
def _two_bodies_cm(e: dict, v: dict) -> Sketch | None:
    m1 = _val(e, v, "m1_kg", "m1") or 2.0
    m2 = _val(e, v, "m2_kg", "m2") or 4.0
    cm = 8.0 * m2 / (m1 + m2)
    b = Board()
    b.line((0.0, 0.0), (8.0, 0.0), role="soft", dash=True)
    b.circle((0.0, 0.0), 0.45, role="body")
    b.circle((8.0, 0.0), 0.55, role="body")
    b.dot((cm, 0.0), role="force", text="CM")
    b.text((0.0, 0.9), f"m₁={num(m1)} kg", role="body")
    b.text((8.0, 0.9), f"m₂={num(m2)} kg", role="body")
    return b.done("Sistema de dos cuerpos y centro de masas")


@draws("talud_cilindrico_despegue")
def _cylinder_takeoff(e: dict, v: dict) -> Sketch | None:
    th = _val(e, v, "angulo_despegue_deg") or 48.2
    b = Board()
    pts = [polar((0.0, 0.0), 4.0, 90 - 90 * i / 30) for i in range(31)]
    b.line(*pts, role="ground")
    p = polar((0.0, 0.0), 4.0, 90 - th)
    b.line((0.0, 0.0), (0.0, 4.0), role="soft", dash=True)
    b.line((0.0, 0.0), p, role="soft")
    b.dot(p, role="force", text=f"despegue θ={num(th)}°")
    return b.done(f"Despegue en talud cilíndrico a θ={num(th)}°")


@draws("energia_solido_rodante")
def _rolling_energy(e: dict, v: dict) -> Sketch | None:
    b = Board()
    b.line((-1.0, 0.0), (8.0, 0.0), role="ground")
    b.circle((3.5, 1.5), 1.5, role="body", fill=False)
    b.arrow((3.5, 1.5), (6.0, 1.5), "speed", "v_cm")
    b.angle((3.5, 1.5), 0.8, 30, 150, "ω")
    return b.done("Sólido rígido en rodadura sin deslizamiento")


@draws("gravedad_efectiva")
def _effective_gravity(e: dict, v: dict) -> Sketch | None:
    lat = _val(e, v, "latitud_deg") or 45.0
    b = Board()
    b.circle((0.0, 0.0), 3.5, role="ground")
    b.line((0.0, -4.2), (0.0, 4.2), role="soft", dash=True)
    p = polar((0.0, 0.0), 3.5, lat)
    b.dot(p, role="body", text=f"φ={num(lat)}°")
    b.arrow(p, polar(p, 1.6, lat + 180), "weight", "g₀")
    b.arrow(p, polar(p, 1.1, 0), "force", "a_cf")
    return b.done(f"Gravedad efectiva a latitud {num(lat)}°")


@draws("calculadora_fisica_relativista_especial")
def _special_relativity(e: dict, v: dict) -> Sketch | None:
    gamma = _val(e, v, "gamma", "factor_lorentz") or 1.5
    b = Board()
    b.line((0.0, 1.6), (6.0, 1.6), role="soft")
    b.text((3.0, 2.0), "L₀ (reposo)", role="soft")
    L = 6.0 / max(gamma, 1.0)
    b.line((0.0, 0.0), (L, 0.0), role="body")
    b.text((L / 2, -0.6), f"L = L₀/γ (γ={num(gamma)})", role="body")
    b.arrow((L + 0.4, 0.0), (L + 2.2, 0.0), "speed", "v")
    return b.done(f"Contracción de Lorentz (γ={num(gamma)})")
