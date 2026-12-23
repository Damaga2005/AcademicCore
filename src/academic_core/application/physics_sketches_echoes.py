# SPDX-License-Identifier: MIT
"""Dibujos de ondas que encuentran materiales: ecos en una lámina, un cambio de medio y el campo dentro de una guía."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, span


def _slab(names: tuple[str, str, str], thick: float, first: float, back: list[float], through: list[float], about: str) -> Sketch:
    """El rayo que entra por arriba a la izquierda y rebota dentro. Va recto; se dibuja inclinado para separar los ecos."""
    b, w, fall, out = Board(), 3.0, 1.1, 3.4
    bounces = max(len(back), len(through) + 1)
    low = -2 * fall * (bounces - 1) - 1.6
    b.line((0.0, 1.2), (w, 1.2), (w, low), (0.0, low), (0.0, 1.2), role="minus", fill=True)
    slope = fall / w
    b.arrow((-out, slope * out), (0.0, 0.0), "ray", f"{num(abs(first))} V")
    for i, v in enumerate(back):
        y = -2 * fall * i
        b.arrow((0.0, y), (-out, y - slope * out), "force", f"{num(v)} V")
    for i in range(max(len(back) - 1, len(through))):
        y = -2 * fall * i
        b.line((0.0, y), (w, y - fall), *([(0.0, y - 2 * fall)] if i < len(back) - 1 else []), role="ray")
    for i, v in enumerate(through):
        y = -2 * fall * i - fall
        b.arrow((w, y), (w + out, y - slope * out), "speed", f"{num(v)} V")
    for x, name in ((-out + 0.4, names[0]), (w / 2, names[1]), (w + out - 0.4, names[2])):
        b.text((x, 2.0), name)
    span(b, (0.0, low - 0.6), (w, low - 0.6), f"{num(100 * thick)} cm")
    b.said.append("vuelven " + ", ".join(f"{num(v)} V" for v in back) + "; pasan " + ", ".join(f"{num(v)} V" for v in through))
    b.notes.append("La onda entra de frente: los rayos van inclinados solo para que se vea cada eco")
    if any(v < 0 for v in back + through):
        b.notes.append("Un valor negativo quiere decir que la onda sale invertida")
    return b.done(about)


@draws("multiples_reflexions_slab_dielectric")
def _pulses(e: dict, v: dict) -> Sketch | None:
    return _slab(tuple(f"n = {num(e[k])}" for k in ("n0", "n1", "n0")), e["grosor_d_m"], e["E_in_V"], v["ecos_reflexio_CH1_V"][:4], v["ecos_transmissio_CH2_V"][:3], "Ecos en una lámina")


@draws("calculadora_medis_estratificats_slabs")
def _layers(e: dict, v: dict) -> Sketch | None:
    if e["n1"] <= 0 or e["grosor_d_m"] <= 0:
        return None
    return _slab(tuple(f"n = {num(e[k])}" for k in ("n0", "n1", "n2")), e["grosor_d_m"], e["E_incidente_V"], [v[f"amplitud_eco_r{i}_V"] for i in (1, 2, 3)], [v[f"amplitud_transmision_t{i}_V"] for i in (1, 2)], "Ecos en una lámina entre dos medios")


@draws("incidencia_normal_dielectric_reflexio_transmissio")
def _border(e: dict, v: dict) -> Sketch | None:
    """Las tres ondas, con su altura y su longitud de onda a escala. En la frontera, incidente + reflejada = transmitida."""
    top = max(abs(e["E_inc_pic"]), abs(v["E_tra_pic_V_m"]), abs(v["E_ref_pic_V_m"]))
    if not top or not 0.1 <= e["n2"] / e["n1"] <= 10:
        return None
    b = Board(free=True)
    slow = 2.5 * min(1.0, e["n2"] / e["n1"])                 # longitud de onda a la izquierda; a la derecha, n1/n2 veces
    b.line((0.0, -4.2), (6.0, -4.2), (6.0, 1.8), (0.0, 1.8), (0.0, -4.2), role="minus", fill=True)

    def wave(x0: float, x1: float, size: float, lam: float, y: float, role: str) -> None:
        b.line((x0, y), (x1, y), role="soft")
        b.line(*((x0 + (x1 - x0) * i / 240, y + size / top * math.cos(2 * math.pi * (x0 + (x1 - x0) * i / 240) / lam)) for i in range(241)), role=role)
    wave(-6.0, 0.0, e["E_inc_pic"], slow, 0.0, "ray")
    wave(-6.0, 0.0, v["E_ref_pic_V_m"], slow, -2.9, "force")
    wave(0.0, 6.0, v["E_tra_pic_V_m"], slow * e["n1"] / e["n2"], 0.0, "speed")
    b.arrow((-4.4, 1.35), (-3.0, 1.35), "ray", f"llega {num(e['E_inc_pic'])} V/m")
    b.arrow((-3.0, -1.55), (-4.4, -1.55), "force", f"vuelve {num(abs(v['E_ref_pic_V_m']))} V/m")
    b.arrow((2.2, 1.35), (3.6, 1.35), "speed", f"pasa {num(v['E_tra_pic_V_m'])} V/m")
    b.text((-3.0, -4.0), f"n = {num(e['n1'])}")
    b.text((3.0, -4.0), f"n = {num(e['n2'])}")
    b.said.append(f"vuelve el {num(100 * v['reflectancia_R'])} % de la potencia y pasa el {num(100 * v['transmitancia_T'])} %")
    b.notes.append(f"Vuelve el {num(100 * v['reflectancia_R'])} % de la potencia y pasa el {num(100 * v['transmitancia_T'])} %")
    if v["E_ref_pic_V_m"] * e["E_inc_pic"] < 0:
        b.notes.append("La que vuelve sale invertida: en la frontera baja donde la otra sube")
    b.notes.append("Dentro del segundo medio la onda se " + ("acorta" if e["n2"] > e["n1"] else "alarga" if e["n2"] < e["n1"] else "queda igual"))
    return b.done("Onda que cambia de medio")


@draws("calculadora_guia_ones_rectangular_i_slab")
def _guide(e: dict, v: dict) -> Sketch | None:
    """El campo eléctrico en la sección de la guía, de las fórmulas del modo; cada flecha a escala de la mayor."""
    name = str(v.get("modo_analizado") or "")
    if v.get("subtipo") != "guia_rectangular_metalica" or len(name) != 4 or not name[2:].isdigit():
        return None
    m, n, magnetic = int(name[2]), int(name[3]), name.startswith("TM")
    a, h = v["dimension_a_m"], v["dimension_b_m"]
    w, t = 10.0, 10.0 * h / a
    if t < 1.5:
        return None
    b = Board()
    b.line((-0.3, -0.3), (w + 0.3, -0.3), (w + 0.3, t + 0.3), (-0.3, t + 0.3), (-0.3, -0.3), role="ground", fill=True)
    b.line((0.0, 0.0), (w, 0.0), (w, t), (0.0, t), (0.0, 0.0))
    kx, ky = m * math.pi / w, n * math.pi / t
    cx, cy = (kx, ky) if magnetic else (ky, -kx)
    many, rows = max(11, 6 * m + 1), max(3, round(max(11, 6 * m + 1) * t / w), 5 * n)
    field = [(x, y, cx * math.cos(kx * x) * math.sin(ky * y), cy * math.sin(kx * x) * math.cos(ky * y)) for i in range(many) for j in range(rows)
             for x, y in [(w * (i + 0.5) / many, t * (j + 0.5) / rows)]]
    top = max(math.hypot(p, q) for _x, _y, p, q in field)
    size = 0.85 * min(w / many, t / rows)
    for x, y, p, q in field:
        p, q = size * p / top, size * q / top
        if math.hypot(p, q) > 0.12 * size:
            b.arrow((x - p / 2, y - q / 2), (x + p / 2, y + q / 2), "force")
    span(b, (0.0, -1.0), (w, -1.0), f"{num(100 * a)} cm")
    span(b, (-1.0, 0.0), (-1.0, t), f"{num(100 * h)} cm")
    if v["propaga_modo"]:
        b.said.append(f"a {num(v['frecuencia_GHz'])} GHz el modo {name} se propaga")
        b.notes.append(f"El {name} viaja por encima de {num(v['fc_modo_analizado_GHz'])} GHz")
    else:
        b.said.append(f"a {num(v['frecuencia_GHz'])} GHz el modo {name} no se propaga")
        b.notes.append(f"A {num(v['frecuencia_GHz'])} GHz el {name} no viaja: necesita más de {num(v['fc_modo_analizado_GHz'])} GHz")
    b.notes.append("Flechas: el campo eléctrico en la sección, en un instante. Junto a una pared es perpendicular a ella o vale cero")
    return b.done(f"Guía rectangular vista de frente, modo {name}")
