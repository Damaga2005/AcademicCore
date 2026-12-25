# SPDX-License-Identifier: MIT
"""Dibujos de ondas y vibraciones: cuerdas, tubos, membranas, muelles, péndulos y el efecto Doppler."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Point, Sketch, draws, metres, num, polar, span
from academic_core.domain.circuits.physics.bessel import cero_bessel
from academic_core.domain.circuits.physics.ecuacion_de_onda import con_un_punto


def _coil(b: Board, x0: float, x1: float, y: float, turns: int = 7, r: float = 0.35) -> None:
    """Un muelle tumbado de ``x0`` a ``x1``."""
    n, lead = 2 * turns, 0.08 * (x1 - x0)
    step = (x1 - x0 - 2 * lead) / n
    b.line((x0, y), (x0 + lead, y), *((x0 + lead + (k + 0.5) * step, y + (r if k % 2 else -r)) for k in range(n)), (x1 - lead, y), (x1, y), role="soft")


def _wall(b: Board, x: float, y0: float, y1: float) -> None:
    b.line((x - 0.4, y0), (x, y0), (x, y1), (x - 0.4, y1), (x - 0.4, y0), role="ground", fill=True)


def _mass(b: Board, x: float, y: float, h: float, text: str) -> None:
    b.line((x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h), (x - h, y - h), fill=True)
    b.text((x, y), text)


@draws("calculadora_ones_estacionaries_tubs")
def _standing(e: dict, v: dict) -> Sketch | None:
    length, wave, kind = v["longitud_L_m"], v["longitud_onda_armonico_m"], e["sistema"]
    halves = 2 * length / wave
    if halves > 24:
        return None
    string = kind.startswith("corda")
    b, tall = Board(free=True), 1.0
    k = math.pi * halves / 10                               # el largo ocupa 10
    shape = math.sin if string else math.cos                # en un extremo abierto el aire se mueve lo máximo
    xs = [i / 20 for i in range(201)]
    if string:
        for x, side in ((0.0, -1), (10.0, 1)):
            b.line((x, -1.3), (x, 1.3), (x + 0.25 * side, 1.3), (x + 0.25 * side, -1.3), (x, -1.3), role="ground", fill=True)
    else:
        for y in (-1.25, 1.25):
            b.line((0.0, y), (10.0, y))
        if kind == "tub_obert_tancat":
            b.line((10.0, -1.25), (10.0, 1.25), (10.2, 1.25), (10.2, -1.25), (10.0, -1.25), role="ground", fill=True)
    b.line(*((x, tall * shape(k * x)) for x in xs), role="speed")
    b.line(*((x, -tall * shape(k * x)) for x in xs), role="speed", dash=True)
    start = 0.0 if string else math.pi / 2
    nodes = [(start + i * math.pi) / k for i in range(30) if (start + i * math.pi) / k <= 10 + 1e-9]
    for x in nodes:
        b.dot((x, 0.0), "weight")
    span(b, (0.0, -1.9), (10.0, -1.9), f"L = {metres(length)}")
    if halves >= 1:
        a = nodes[0] if len(nodes) > 1 else 0.0
        span(b, (a, 1.75), (a + math.pi / k, 1.75), f"λ/2 = {metres(wave / 2)}")
    b.said.append(f"{len(nodes)} {'nodos' if len(nodes) != 1 else 'nodo'}, vibra a {num(v['frecuencia_armonico_hz'])} Hz")
    b.notes.append(f"Los puntos son los nodos ({len(nodes)}): {'la cuerda' if string else 'el aire'} no se mueve ahí")
    if not string:
        b.notes.append("La curva es cuánto se mueve el aire a lo largo del tubo, no hacia los lados")
    return b.done(("Cuerda fija por los dos extremos" if string else "Tubo abierto por un lado" if kind == "tub_obert_tancat" else "Tubo abierto por los dos lados") + ", con su onda estacionaria")


def _travel(b: Board, amp: float, wave: float, speed: float, phase: float = 0.0, way: float = 1.0) -> None:
    """Dos longitudes de onda, de 0 a 10, con sus cotas. ``phase``: la de y = A·cos(k·x + phase)."""
    b.line((-0.4, 0.0), (10.4, 0.0), role="ground")
    b.line(*((i / 20, math.cos(2 * math.pi * i / 100 + phase)) for i in range(201)), role="speed")
    top = (-phase / (2 * math.pi)) % 1.0 * 5                # la primera cresta
    span(b, (top, 1.35), (top + 5, 1.35), f"λ = {metres(wave)}")
    x = top + 5
    span(b, (x, 0.0), (x, 1.0), f"A = {metres(amp)}")
    b.arrow((5 - 1.2 * way, -1.6), (5 + 1.2 * way, -1.6), "force", f"v = {num(speed)} m/s")
    b.said.append(f"avanza a {num(speed)} m/s, con λ = {metres(wave)} y A = {metres(amp)}")
    b.notes.append("A lo alto está ampliado: la amplitud y la longitud de onda no van a la misma escala")


@draws("calculadora_ona_mecanica_corda")
def _string(e: dict, v: dict) -> Sketch | None:
    b = Board(free=True)
    _travel(b, e["amplitud_A_m"], v["longitud_onda_m"], v["velocidad_fase_m_s"], -math.pi / 2)
    return b.done("Onda que viaja por una cuerda")


@draws("ecuacion_de_onda")
def _from_a_point(e: dict, v: dict) -> Sketch | None:
    """La foto en el instante del dato, con el punto y hacia dónde va."""
    e = con_un_punto(e)
    b, wave = Board(free=True), v["longitud_onda_m"]
    way = -1.0 if e["sentido"] == "-x" else 1.0
    height = e["elongacion_0_m"] / v["amplitud_m"]
    up = 1.0 if e["se_mueve"] == "sube" else -1.0
    turn = 2 * math.pi * e["x0_m"] / wave
    phase = math.atan2(way * up * math.sqrt(max(1 - height**2, 0.0)), height) - turn
    _travel(b, v["amplitud_m"], wave, v["velocidad_propagacion_m_s"], phase, way)
    x = 5 * (e["x0_m"] / wave % 1.0)
    b.dot((x, height), "weight")
    if abs(height) < 1 - 1e-9:
        b.arrow((x, height), (x, height + 0.7 * up), "force", "")
    b.notes.append(f"Es una foto en t = {num(e['t0_s'])} s; el punto rojo es el de x = {metres(e['x0_m'])}, que en ese momento {e['se_mueve'] if abs(height) < 1 - 1e-9 else 'está en un extremo'}" + (" (quitando vueltas enteras)" if e["x0_m"] >= wave or e["x0_m"] < 0 else ""))
    return b.done("Onda en el instante del dato")


def vibration(e: dict, v: dict) -> Sketch | None:
    """Los casos de «vibraciones y ondas» que no son de óptica."""
    if e.get("modo") == "onda_armonica":
        b, wave = Board(free=True), v["longitud_onda_m"]
        way = -1.0 if e["sentido"] == "-x" else 1.0
        turn = 2 * math.pi * e["x_posicion_m"] / wave
        # la foto en el instante pedido se fija con la altura y la velocidad que da el motor en el punto
        height, slope = v["elongacion_y_m"] / e["amplitud_m"], v["velocidad_transversal_m_s"] / v["velocidad_transversal_maxima_m_s"]
        phase = math.atan2(way * slope, height) - turn       # y = A·cos(kx + phase); ∂y/∂t = way·ωA·sen(kx + phase)
        _travel(b, e["amplitud_m"], wave, v["velocidad_propagacion_m_s"], phase, way)
        x = 5 * (e["x_posicion_m"] / wave % 1.0)
        b.dot((x, height), "weight")
        b.label((x, height), (-1.0, 1.0 if height < 0 else -1.0), f"y = {metres(v['elongacion_y_m'])}")
        b.notes.append(f"Es una foto en t = {num(e['t_tiempo_s'])} s; el punto rojo es el de x = {metres(e['x_posicion_m'])}" + (", quitando vueltas enteras" if e["x_posicion_m"] >= wave or e["x_posicion_m"] < 0 else ""))
        return b.done("Onda armónica")
    if e.get("modo") != "mas":
        return None
    amp, x = v["amplitud_m"], v["elongacion_x_m"]
    if e.get("longitud_pendulo_L_m"):
        return _pendulum(e["longitud_pendulo_L_m"], amp, x, v)
    if e.get("constante_elastica_k_N_m"):
        return _mass_spring(e["constante_elastica_k_N_m"], e["masa_m_kg"], amp, v["velocidad_maxima_m_s"], x, e["t_s"])
    return None


def _pendulum(length: float, amp: float, x: float, v: dict) -> Sketch | None:
    if amp <= 0 or amp > length:
        return None
    true = math.degrees(math.asin(amp / length))
    shown = max(true, 14.0)
    b, r = Board(), 6.0
    b.line((-2.0, 0.0), (2.0, 0.0), (2.0, 0.35), (-2.0, 0.35), (-2.0, 0.0), role="ground", fill=True)
    b.line((0.0, 0.0), (0.0, -r - 0.8), role="soft", dash=True)
    b.line(*(polar((0.0, 0.0), r, -90 + shown * k / 12) for k in range(-12, 13)), role="soft", dash=True)
    for s in (-1, 1):
        at = polar((0.0, 0.0), r, -90 + s * shown)
        b.line((0.0, 0.0), at, role="soft" if s < 0 else "body", dash=s < 0)
        b.circle(at, 0.35, "soft" if s < 0 else "body", fill=s > 0)
    b.label(polar((0.0, 0.0), r / 2, -90 + shown), (1.0, 0.3), f"L = {metres(length)}")
    end = r * math.sin(math.radians(shown))
    span(b, (0.0, -r - 1.0), (end, -r - 1.0), f"A = {metres(amp)}")
    if true > 25:
        b.angle((0.0, 0.0), 2.0, -90.0, -90.0 + shown, f"{num(true)}°")
    b.said.append(f"va y vuelve en {num(v['periodo_s'])} s")
    b.notes.append(f"Va y vuelve en {num(v['periodo_s'])} s")
    if shown > true:
        b.notes.append(f"El ángulo está exagerado: en realidad se separa {num(true)}°")
    elif true > 15:
        b.notes.append("Con un ángulo tan grande la fórmula del periodo ya no es exacta")
    return b.done("Péndulo en un extremo de su oscilación")


def _mass_spring(k: float, m: float, amp: float, top: float, x: float | None = None, t: float = 0.0) -> Sketch | None:
    if amp <= 0:
        return None
    b, out = Board(), 1.8
    b.line((-5.0, -0.8), (4.0, -0.8), role="ground")
    _wall(b, -5.0, -0.8, 1.6)
    at = out if x is None else out * x / amp
    _coil(b, -5.0, at - 0.8, 0.0)
    _mass(b, at, 0.0, 0.8, f"{num(m)} kg")
    b.text((-3.2, 0.9), f"k = {num(k)} N/m")
    for s in (-out, 0.0, out):
        b.line((s, -1.0), (s, -2.4), role="soft", dash=True)
    span(b, (0.0, -1.7), (out, -1.7), f"A = {metres(amp)}")
    b.text((0.0, -2.9), "equilibrio")
    b.said.append(f"pasa por el centro a {num(top)} m/s")
    if x is None:
        b.notes.append(f"Está en un extremo: la fuerza del muelle es la mayor, {num(k * amp)} N, y la velocidad es cero")
    else:
        b.notes.append(f"Está donde se encuentra en t = {num(t)} s: x = {metres(x) if x else '0'}")
    b.notes.append(f"Pasa por el centro a {num(top)} m/s, su velocidad máxima")
    return b.done("Masa unida a un muelle, oscilando")


@draws("oscilador_armonico_simple")
def _oscillator(e: dict, v: dict) -> Sketch | None:
    return _mass_spring(v["k"], v["m"], v["amplitud_A"], v["velocidad_maxima_v0"])


@draws("osciladores_acoplados_modos_normales")
def _coupled(e: dict, v: dict) -> Sketch | None:
    b = Board()
    for n, y in ((1, 0.0), (2, -4.2)):
        ratio = v[f"relacion_modo{n}_x2_x1"]
        if not math.isfinite(ratio):
            return None
        _wall(b, -6.0, y - 0.9, y + 0.9)
        b.line((6.0, y - 0.9), (6.4, y - 0.9), (6.4, y + 0.9), (6.0, y + 0.9), (6.0, y - 0.9), role="ground", fill=True)
        for x0, x1 in ((-6.0, -2.7), (-1.3, 1.3), (2.7, 6.0)):
            _coil(b, x0, x1, y, 5, 0.3)
        _mass(b, -2.0, y, 0.7, f"{num(e['m1_kg'])} kg")
        _mass(b, 2.0, y, 0.7, f"{num(e['m2_kg'])} kg")
        big = max(1.0, abs(ratio))
        for x, part in ((-2.0, 1.0), (2.0, ratio)):
            if abs(part) > 0.02 * big:
                b.arrow((x, y + 1.1), (x + 1.7 * part / big, y + 1.1), "speed")
        b.text((0.0, y + 1.9), f"modo {n}: {num(v[f'frecuencia_modo{n}_Hz'])} Hz")
        b.said.append(f"en el modo {n}, a {num(v[f'frecuencia_modo{n}_Hz'])} Hz, se mueven {'a la vez hacia el mismo lado' if ratio > 0 else 'en sentidos contrarios'}")
        if n == 1:
            for x, k in ((-4.35, "k1"), (0.0, "k2"), (4.35, "k3")):
                b.text((x, y - 0.75), f"{num(e[k + '_N_m'])} N/m")
    b.notes.append("Las flechas dicen hacia dónde y cuánto se mueve cada masa respecto a la otra")
    return b.done("Dos masas unidas por muelles, en sus dos modos")


def _signs(b: Board, spots: list[tuple[Point, bool]]) -> None:
    for at, up in spots:
        b.text(at, "+" if up else "−")


@draws("membrana_circular_modos")
def _drum(e: dict, v: dict) -> Sketch | None:
    m, n = int(e["modo_angular"]), int(e["modo_radial"])
    if m > 6 or n > 4:
        return None
    b, r = Board(), 4.0
    b.circle((0.0, 0.0), r)
    edges = [0.0, *(r * cero_bessel(m, i) / v["cero_de_bessel"] for i in range(1, n + 1))]
    for c in edges[1:-1]:
        b.circle((0.0, 0.0), c, "weight", fill=False, dash=True)
    for i in range(m):
        a = 90.0 + 90.0 / m + 180.0 * i / m
        b.line(polar((0.0, 0.0), r, a), polar((0.0, 0.0), -r, a), role="weight", dash=True)
    for ring in range(n):
        mid = (edges[ring] + edges[ring + 1]) / 2 if m or ring else 0.0
        _signs(b, [(polar((0.0, 0.0), mid, 90.0 + 180.0 * s / m), (s + ring) % 2 == 0) for s in range(2 * m)] if m else [((mid, 0.0), ring % 2 == 0)])
    span(b, (0.0, -r - 0.9), (r, -r - 0.9), f"{metres(e['radio_m'])}")
    _still(b, m, n - 1, v)
    return b.done(f"Membrana circular en el modo ({m}, {n})")


def _still(b: Board, lines: int, more: int, v: dict) -> None:
    b.said.append(f"vibra a {num(v['frecuencia_Hz'])} Hz")
    b.notes.append(f"Vibra a {num(v['frecuencia_Hz'])} Hz. Cuando lo marcado con + sube, lo marcado con − baja")
    if lines or more:
        b.notes.append("En las líneas discontinuas la membrana no se mueve")


@draws("membrana_rectangular_modos")
def _sheet(e: dict, v: dict) -> Sketch | None:
    m, n = int(e["modo_m"]), int(e["modo_n"])
    if m * n > 40:
        return None
    b = Board()
    k = 8.0 / max(e["ancho_m"], e["alto_m"])
    w, h = k * e["ancho_m"], k * e["alto_m"]
    if min(w, h) < 0.6:
        return None
    b.line((0.0, 0.0), (w, 0.0), (w, h), (0.0, h), (0.0, 0.0), fill=True)
    for i in range(1, m):
        b.line((w * i / m, 0.0), (w * i / m, h), role="weight", dash=True)
    for j in range(1, n):
        b.line((0.0, h * j / n), (w, h * j / n), role="weight", dash=True)
    _signs(b, [((w * (i + 0.5) / m, h * (j + 0.5) / n), (i + j) % 2 == 0) for i in range(m) for j in range(n)])
    span(b, (0.0, -0.8), (w, -0.8), metres(e["ancho_m"]))
    span(b, (-0.8, 0.0), (-0.8, h), metres(e["alto_m"]))
    _still(b, m - 1, n - 1, v)
    return b.done(f"Membrana rectangular en el modo ({m}, {n})")


@draws("calculadora_doppler_acustic")
def _doppler(e: dict, v: dict) -> Sketch | None:
    c, vs, vo = e["velocidad_sonido_m_s"], e["velocidad_fuente_m_s"], e["velocidad_observador_m_s"]
    if not 0 <= vs < c:
        return None
    toward = 1.0 if e["fuente_se_acerca"] else -1.0          # el que escucha está a la derecha
    b = Board()
    for i in range(1, 6):                                   # crestas emitidas hace i periodos
        b.circle((-toward * i * vs / c, 0.0), float(i), "ray", fill=False)
    b.dot((0.0, 0.0), "body")
    b.label((0.0, 0.0), (0.0, 1.0), f"{num(e['frecuencia_fuente_hz'])} Hz")
    b.dot((8.5, 0.0), "body")
    b.label((8.5, 0.0), (0.0, 1.0), f"oye {num(v['frecuencia_percibida_hz'])} Hz")
    b.vectors("m/s", 2.2, *([((0.0, -0.35), 0.0 if toward > 0 else 180.0, vs, "speed", "fuente")] if vs else []),
              *([((8.5, -0.35), 180.0 if e["observador_se_acerca"] else 0.0, vo, "speed", "oyente")] if vo else []))
    a = 4 - toward * 4 * vs / c
    span(b, (a, -0.0), (a + 1 - toward * vs / c, -0.0), "")
    b.label((a + 0.5, 0.0), (0.0, -1.0), f"{metres(v['longitud_onda_aparente_m'])}")
    b.said.append(f"el que escucha oye {num(v['frecuencia_percibida_hz'])} Hz en vez de {num(e['frecuencia_fuente_hz'])} Hz")
    b.notes.append("Los círculos son las crestas ya emitidas" + (": van más juntas por delante de la fuente y más separadas por detrás" if vs else ""))
    return b.done("Fuente de sonido y oyente")


__all__ = ["vibration"]
