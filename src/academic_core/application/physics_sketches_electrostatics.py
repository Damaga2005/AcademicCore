# SPDX-License-Identifier: MIT
"""Dibujos de conductores cargados: esferas unidas, corteza con toma de tierra y placa metálica dentro de un condensador."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, polar, ring, span


def _signs(b: Board, c: tuple[float, float], r: float, value: float, top: float) -> None:
    """Signos repartidos por la superficie, tantos más cuanta más carga hay por unidad de área."""
    if value and top:
        n = max(3, round(14 * abs(value) / top))
        for k in range(n):
            x, y = polar(c, r, 90 + 360 * k / n)
            role = "plus" if value > 0 else "minus"
            b.line((x - 0.12, y), (x + 0.12, y), role=role)
            if value > 0:
                b.line((x, y - 0.12), (x, y + 0.12), role=role)


@draws("equilibri_conductors_esferics_connectats")
def _joined_spheres(e: dict, v: dict) -> Sketch | None:
    r1, r2 = e["R1"], e["R2"]
    if min(r1, r2) <= 0 or not e["Q_total"]:
        return None
    b, k = Board(), 2.6 / max(r1, r2)
    a, c = max(k * r1, 0.35), max(k * r2, 0.35)
    x = a + c + 3.2
    b.line((a, 0.0), (x - c, 0.0))
    thick = [v["densidad_superficial_1_C_m2"], v["densidad_superficial_2_C_m2"]]
    for i, (at, r, s) in enumerate((((0.0, 0.0), a, thick[0]), ((x, 0.0), c, thick[1])), 1):
        b.circle(at, r)
        _signs(b, at, r + 0.3, s, max(map(abs, thick)))
        q = f"{num(1e9 * v[f'carga_esfera_{i}_C'])} nC"
        b.label((at[0], -r - 0.5), (0.0, -1.0), q)
        b.label((at[0], r + 0.5), (0.0, 1.0), f"E = {num(abs(v[f'campo_superficial_{i}_V_m']) / 1e3)} kV/m")
        b.said.append(f"la esfera {i} se queda {q} y tiene {num(abs(v[f'campo_superficial_{i}_V_m']) / 1e3)} kV/m en la superficie")
    b.label((a + 1.6, 0.0), (0.0, 1.0), f"{num(v['potencial_comun_V'] / 1e3)} kV")
    b.notes.append("Las dos están al mismo potencial; la pequeña tiene menos carga, pero más apretada, y por eso más campo" if r1 != r2 else "Son iguales: se reparten la carga a medias")
    if min(k * r1, k * r2) < 0.35:
        b.notes.append("La esfera pequeña se dibuja más grande de lo que le toca")
    return b.done("Dos esferas conductoras unidas por un hilo largo")


def _shell(r1: float, r2: float, r3: float, act: str, v: dict) -> Sketch | None:
    if not 0 < r1 < r2 < r3:
        return None
    b, k = Board(), 4.4 / r3
    ring(b, k * r2, k * r3, "ground")
    b.circle((0.0, 0.0), k * r1)
    q1, q2 = v["Q1_final_C"], v["Q2_final_C"]
    b.text((0.0, 0.0), f"{num(1e9 * q1)} nC")
    b.label((0.0, k * r3), (0.0, 1.0), f"corteza: {num(1e9 * q2)} nC")
    b.notes.append(f"Radios: {num(100 * r1)} cm la de dentro; la corteza, de {num(100 * r2)} a {num(100 * r3)} cm")
    b.label((k * r3, 0.6), (1.0, 0.3), f"{num(v['V2_final_V'] / 1e3)} kV")
    b.said += [f"la esfera de dentro acaba con {num(1e9 * q1)} nC y a {num(v['V1_final_V'] / 1e3)} kV", f"la corteza acaba con {num(1e9 * q2)} nC y a {num(v['V2_final_V'] / 1e3)} kV"]
    b.notes.append(f"La esfera de dentro queda a {num(v['V1_final_V'] / 1e3)} kV")
    if act in ("terra_interior", "terra_exterior"):
        inside = act == "terra_interior"
        start = -k * (r1 if inside else r3)
        b.line((0.0, start), (0.0, -6.2))
        for j, w in enumerate((0.9, 0.55, 0.2)):
            b.line((-w, -6.2 - 0.25 * j), (w, -6.2 - 0.25 * j))
        b.notes.append("El hilo a tierra " + ("sale de la esfera de dentro por un agujero, sin tocar la corteza" if inside else "sale de la corteza"))
    return b.done("Esfera conductora dentro de una corteza conductora" + ({"terra_interior": ", con la de dentro a tierra", "terra_exterior": ", con la corteza a tierra"}.get(act, "")))


@draws("esferes_conductores_closca_connexio_terra")
def _shell_a(e: dict, v: dict) -> Sketch | None:
    return _shell(e["R1"], e["R2"], e["R3"], e["accio"], v)


@draws("calculadora_conductors_i_capacitat_general")
def _shell_b(e: dict, v: dict) -> Sketch | None:
    if len(e["radios_m"]) != 3 or "Q1_final_C" not in v:
        return None
    return _shell(*e["radios_m"], {"tierra_interior": "terra_interior", "tierra_exterior": "terra_exterior"}.get(e["accion_tierra"], ""), v)


@draws("condensador_amb_placa_conductora_intermitja")
def _slab(e: dict, v: dict) -> Sketch | None:
    L, d, t, x = e["L"], e["d"], e["t"], e["x"]
    if min(L, d) <= 0 or not 0 < t < d or not 0 <= x <= L:
        return None
    b, wide, high = Board(), 9.0, 4.0
    for y in (0.0, high):
        b.line((0.0, y), (wide, y), (wide, y + (0.3 if y else -0.3)), (0.0, y + (0.3 if y else -0.3)), (0.0, y), fill=True)
    th, inside = high * t / d, wide * x / L
    y0 = (high - th) / 2
    right = max(inside, 0.0)
    b.line((right - wide, y0), (right, y0), (right, y0 + th), (right - wide, y0 + th), (right - wide, y0), role="ground", fill=True)
    b.label((wide / 2, high + 0.3), (0.0, 1.0), f"{num(abs(v['V_final_V']))} V, {num(1e9 * abs(v['Q_final_C']))} nC")
    span(b, (wide + 0.8, 0.0), (wide + 0.8, high), f"{num(1e3 * d)} mm")
    b.text((right - wide / 2, high / 2), f"metal, {num(1e3 * t)} mm")
    for j in range(5):                                       # dentro del metal no hay campo
        at = wide * (j + 0.5) / 5
        if at < inside:
            b.arrow((at, high), (at, y0 + th), "force", "")
            b.arrow((at, y0), (at, 0.0), "force", "")
        else:
            b.arrow((at, high), (at, 0.0), "force", "")
    b.said.append(f"la capacidad pasa de {num(1e12 * v['C0_F'])} a {num(1e12 * v['C_penetracio_x_F'])} pF")
    b.notes += [f"La capacidad pasa de {num(1e12 * v['C0_F'])} a {num(1e12 * v['C_penetracio_x_F'])} pF", "Dentro del metal no hay campo. El largo y la separación no van a la misma escala"]
    return b.done("Condensador plano con una placa metálica dentro" if math.isclose(x, L) else "Condensador plano con una placa metálica a medio meter")
