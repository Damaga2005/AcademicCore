# SPDX-License-Identifier: MIT
"""Dibujos de circuitos de Física: resistencias, condensadores, pilas, mallas y transitorios, con las corrientes en su sentido."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Point, Sketch, draws, num, sub

_TOP, _LOW = 2.4, -2.4
_MANY = 5                                                   # con más elementos los rótulos no caben


def _part(b: Board, a: Point, c: Point, kind: str, text: str, side: int = 1) -> None:
    """Un elemento entre dos puntos, con sus hilos. ``side``: a qué lado va el rótulo, mirando de ``a`` a ``c``. La pila tiene el + en ``c``."""
    n = math.dist(a, c)
    u = (c[0] - a[0]) / n, (c[1] - a[1]) / n
    w = -u[1], u[0]

    def at(along: float, across: float) -> Point:            # medido desde el centro
        return (a[0] + c[0]) / 2 + along * u[0] + across * w[0], (a[1] + c[1]) / 2 + along * u[1] + across * w[1]
    half = {"R": 0.8, "C": 0.16, "V": 0.16, "L": 0.9, "wire": 0.0}[kind]
    if kind == "wire":
        b.line(a, c)
    else:
        b.line(a, at(-half, 0.0))
        b.line(at(half, 0.0), c)
    if kind == "R":
        b.line(at(-half, 0.28), at(half, 0.28), at(half, -0.28), at(-half, -0.28), at(-half, 0.28), fill=True)
    elif kind == "C":
        b.line(at(-half, 0.65), at(-half, -0.65))
        b.line(at(half, 0.65), at(half, -0.65))
    elif kind == "V":
        b.line(at(-half, 0.35), at(-half, -0.35))
        b.line(at(half, 0.75), at(half, -0.75))
        b.text(at(half + 0.4, -0.55 * side), "+")
    elif kind == "L":
        r = half / 4
        b.line(*(at(-half + r * (2 * k + 1) - r * math.cos(math.radians(t)), r * 1.4 * math.sin(math.radians(t))) for k in range(4) for t in range(0, 181, 15)))
    if text:
        b.label(at(0.0, side * (0.75 if kind in "CV" else 0.35)), (side * w[0], side * w[1]), text)


def _source(b: Board, x: float, v: float, text: str) -> None:
    """La pila de la izquierda, de abajo arriba; con tensión negativa se le da la vuelta."""
    a, c = ((x, _LOW), (x, _TOP)) if v >= 0 else ((x, _TOP), (x, _LOW))
    _part(b, a, c, "V", text, 1 if v >= 0 else -1)


def _current(b: Board, a: Point, c: Point, value: float, name: str, unit: str = "A") -> None:
    """La flecha de una corriente, en su sentido verdadero: si sale negativa se dibuja al revés, con su valor sin signo."""
    text = f"{name} = {num(abs(value))} {unit}"
    if value == 0:
        b.notes.append(f"{name} vale cero y no se dibuja")
        return
    b.arrow(*((a, c) if value > 0 else (c, a)), "speed", text, middle=True)
    b.said.append(text)


def _series(kind: str, unit: str, values: list, volts: list, v: float, current: float | None, what: str) -> Sketch | None:
    n = len(values)
    if not 1 <= n <= _MANY or v == 0:
        return None
    b, right = Board(), 2.9 * n
    _source(b, 0.0, v, f"{num(abs(v))} V")
    for i, (x, u) in enumerate(zip(values, volts, strict=True)):
        _part(b, (2.9 * i, _TOP), (2.9 * (i + 1), _TOP), kind, f"{kind}{sub(i + 1)} = {num(x)} {unit}")
        b.label((2.9 * i + 1.45, _TOP - 0.7), (0.0, -1.0), f"{num(abs(u))} V")
        b.said.append(f"{kind}{sub(i + 1)}, de {num(x)} {unit}, se queda {num(abs(u))} V")
    b.line((right, _TOP), (right, _LOW))
    b.line((right, _LOW), (0.0, _LOW))
    if current is not None:
        mid = right / 2
        _current(b, (mid + 1.0, _LOW + 0.55), (mid - 1.0, _LOW + 0.55), current, "I")
    return b.done(what)


def _parallel(kind: str, unit: str, values: list, v: float, currents: list | None, tags: list[str], what: str) -> Sketch | None:
    n = len(values)
    if not 1 <= n <= _MANY or v == 0:
        return None
    b, step = Board(), 3.6
    _source(b, 0.0, v, f"{num(abs(v))} V")
    b.line((0.0, _TOP), (step * n, _TOP))
    b.line((0.0, _LOW), (step * n, _LOW))
    for i, x in enumerate(values):
        at = step * (i + 1)
        _part(b, (at, _TOP), (at, _LOW), kind, f"{kind}{sub(i + 1)} = {num(x)} {unit}")
        if i < n - 1:
            b.dot((at, _TOP))
            b.dot((at, _LOW))
        if currents:
            _current(b, (at - 0.55, _TOP - 0.3), (at - 0.55, _TOP - 1.7), currents[i], f"I{sub(i + 1)}")
        else:
            b.label((at - 0.8, 0.0), (-1.0, 0.0), tags[i])
            b.said.append(f"{kind}{sub(i + 1)}, de {num(x)} {unit}, guarda {tags[i]}")
    return b.done(what)


@draws("associacio_resistencies_xarxes")
def _resistors(e: dict, v: dict) -> Sketch | None:
    mode = e["mode"]
    if mode == "serie" and min(e["resistencies"]) > 0:
        return _series("R", "Ω", e["resistencies"], v["caigudes_tensio_V"], e["V"], v["corrent_total_A"], "Resistencias en serie")
    if mode == "paral_lel" and min(e["resistencies"]) > 0:
        return _parallel("R", "Ω", e["resistencies"], e["V"], v["corrents_branques_A"], [], "Resistencias en paralelo")
    if mode == "divisor_tensio" and min(e["R1"], e["R2"]) > 0 and e["Vin"]:
        b = Board()
        _source(b, 0.0, e["Vin"], f"{num(abs(e['Vin']))} V")
        b.line((0.0, _TOP), (3.6, _TOP))
        b.line((0.0, _LOW), (5.8, _LOW))
        _part(b, (3.6, _TOP), (3.6, 0.0), "R", f"R₁ = {num(e['R1'])} Ω", -1)
        _part(b, (3.6, 0.0), (3.6, _LOW), "R", f"R₂ = {num(e['R2'])} Ω", -1)
        b.line((3.6, 0.0), (5.8, 0.0))
        b.dot((3.6, 0.0))
        b.dot((5.8, 0.0), "force")
        b.dot((5.8, _LOW), "force")
        b.label((5.8, _LOW / 2), (1.0, 0.0), f"{num(v['Vout_V'])} V")
        b.said.append(f"en R₂ quedan {num(v['Vout_V'])} V de los {num(e['Vin'])} V")
        return b.done("Divisor de tensión")
    if mode == "escala_infinita" and min(e["R1"], e["R2"]) > 0:
        b = Board()
        for i in range(3):
            x = 3.4 * i
            _part(b, (x, _TOP), (x + 3.4, _TOP), "R", f"{num(e['R1'])} Ω")
            _part(b, (x + 3.4, _TOP), (x + 3.4, _LOW), "R", f"{num(e['R2'])} Ω")
            b.dot((x + 3.4, _TOP))
            b.dot((x + 3.4, _LOW))
        b.line((0.0, _LOW), (10.2, _LOW))
        b.line((10.2, _TOP), (12.6, _TOP), dash=True)
        b.line((10.2, _LOW), (12.6, _LOW), dash=True)
        b.dot((0.0, _TOP), "force")
        b.dot((0.0, _LOW), "force")
        b.label((0.0, 0.0), (1.0, 0.0), f"{num(v['Req_Ohm'])} Ω")
        b.said.append(f"entre los dos bornes hay {num(v['Req_Ohm'])} Ω")
        b.notes.append("Sigue igual sin fin: quitar el primer tramo no cambia la resistencia")
        return b.done("Escalera infinita de resistencias")
    return None


@draws("associacio_condensadors_circuits")
def _capacitors(e: dict, v: dict) -> Sketch | None:
    c = e["capacidades_uF"]
    if min(c) <= 0:
        return None
    if e["conexion"] == "serie":
        s = _series("C", "µF", c, v["voltajes_individuales_V"], e["V_total"], None, "Condensadores en serie")
        return s and Sketch(s.items, s.about[:-1] + f". Todos guardan la misma carga, {num(v['carga_total_uC'])} µC.", (f"En serie todos guardan la misma carga: {num(v['carga_total_uC'])} µC", *s.notes))
    return _parallel("C", "µF", c, e["V_total"], None, [f"{num(q)} µC" for q in v["cargas_individuales_uC"]], "Condensadores en paralelo")


@draws("reconnexio_condensadors_dissipacio")
def _joined(e: dict, v: dict) -> Sketch | None:
    if min(e["C1_uF"], e["C2_uF"]) <= 0:
        return None
    b = Board()
    b.line((0.0, _TOP), (5.0, _TOP))
    b.line((0.0, _LOW), (5.0, _LOW))
    for i, (x, side) in enumerate(((0.0, -1), (5.0, 1)), 1):
        _part(b, (x, _TOP), (x, _LOW), "C", f"C{sub(i)} = {num(e[f'C{i}_uF'])} µF", side)
        q = v[f"carga_final_C{i}_uC"]
        b.label((x - side * 0.8, 0.0), (-float(side), 0.0), f"{num(q)} µC")
        b.said.append(f"C{sub(i)} acaba con {num(q)} µC")
    b.label((2.5, _TOP), (0.0, 1.0), f"{num(v['voltaje_comun_final_V'])} V en los dos")
    b.said.append(f"los dos a {num(v['voltaje_comun_final_V'])} V")
    b.notes.append(f"Por el camino se pierden {num(v['energia_disipada_uJ'])} µJ en los cables, por poca resistencia que tengan")
    return b.done("Dos condensadores cargados que se unen")


@draws("lleis_kirchhoff_malles_nusos")
def _meshes(e: dict, v: dict) -> Sketch | None:
    if min(e["R1"], e["R2"], e["R3"]) <= 0:
        return None
    b, wide = Board(), 4.6
    top, low = 3.6, -3.6
    b.line((0.0, top), (2 * wide, top))
    b.line((0.0, low), (2 * wide, low))
    for i in (1, 2, 3):
        x, fem, r = wide * (i - 1), e[f"E{i}"], e[f"R{i}"]
        _part(b, (x, 0.0), (x, top), "R", f"R{sub(i)} = {num(r)} Ω", -1)
        if fem:
            a, c = ((x, low), (x, 0.0)) if fem > 0 else ((x, 0.0), (x, low))
            _part(b, a, c, "V", f"E{sub(i)} = {num(abs(fem))} V", -1 if fem > 0 else 1)
        else:
            b.line((x, low), (x, 0.0))
        # la corriente de cada rama se cuenta hacia el nodo de arriba
        _current(b, (x - 0.55, 0.9), (x - 0.55, 2.7), v[f"I{i}_A"], f"I{sub(i)}")
    b.dot((wide, top), "force", f"{num(v['V_nodo_superior_V'])} V")
    b.dot((wide, low), "body", "0 V")
    b.said.append(f"el nodo de arriba está a {num(v['V_nodo_superior_V'])} V")
    b.notes.append("Las flechas llevan el sentido real de cada corriente")
    return b.done("Dos mallas con tres ramas entre dos nodos")


def _loop(b: Board, first: tuple[str, str], second: tuple[str, str], fem: float | None) -> None:
    """Una malla: pila (o un hilo), un elemento arriba y otro a la derecha."""
    if fem:
        _source(b, 0.0, fem, f"{num(abs(fem))} V")
    else:
        b.line((0.0, _LOW), (0.0, _TOP))
    _part(b, (0.0, _TOP), (4.4, _TOP), *first)
    _part(b, (4.4, _TOP), (4.4, _LOW), *second)
    b.line((4.4, _LOW), (0.0, _LOW))


@draws("transitori_circuit_rc_carrega_descarrega")
def _rc(e: dict, v: dict) -> Sketch | None:
    if min(e["R"], e["C"]) <= 0 or e["t"] < 0:
        return None
    b, load = Board(), e["mode"] == "carrega"
    _loop(b, ("R", f"R = {num(e['R'])} Ω"), ("C", f"C = {num(1e6 * e['C'])} µF"), e["fem"] if load else None)
    b.label((3.6, 0.0), (-1.0, 0.0), f"{num(v['V_C_V'])} V")
    now = v["I_t_A"] if load else -abs(v["I_t_A"]) * math.copysign(1.0, e["V0"])     # al descargarse, la corriente sale de la placa de arriba
    _current(b, (1.2, _TOP - 0.75), (3.0, _TOP - 0.75), 1e3 * now, "I", "mA")
    b.said.append(f"el condensador está a {num(v['V_C_V'])} V")
    b.notes.append(f"Es la foto en t = {num(1e3 * e['t'])} ms; τ = {num(1e3 * v['tau_s'])} ms")
    return b.done("Condensador que se carga" if load else "Condensador que se descarga")


@draws("transitori_circuit_rl_i_superconductivitat")
def _rl(e: dict, v: dict) -> Sketch | None:
    if e["mode"] != "transitori_rl" or min(e["R"], e["L"]) <= 0 or e["t"] < 0:
        return None
    b, on = Board(), e["tipus"] == "establiment"
    _loop(b, ("R", f"R = {num(e['R'])} Ω"), ("L", f"L = {num(1e3 * e['L'])} mH"), e["fem"] if on else None)
    b.label((3.9, 0.0), (-1.0, 0.0), f"{num(abs(v['V_L_V']))} V")
    _current(b, (1.2, _TOP - 0.75), (3.0, _TOP - 0.75), v["I_t_A"], "I")
    b.said.append(f"la bobina tiene {num(abs(v['V_L_V']))} V")
    b.notes.append(f"Es la foto en t = {num(1e3 * e['t'])} ms; τ = {num(1e3 * v['tau_s'])} ms")
    return b.done("Bobina a la que se le da corriente" if on else "Bobina que se queda sin pila")


def _battery(fem: float, r: float, load: float, current: float, volts: float, what: str) -> Sketch | None:
    if fem <= 0 or r < 0 or load <= 0:
        return None
    b = Board()
    top, low = 3.4, -3.4
    b.line((-2.6, low + 0.7), (1.0, low + 0.7), (1.0, top - 0.7), (-2.6, top - 0.7), (-2.6, low + 0.7), role="soft", dash=True)
    _part(b, (0.0, low), (0.0, 0.0), "V", f"{num(fem)} V")
    _part(b, (0.0, 0.0), (0.0, top), "R" if r else "wire", f"r = {num(r)} Ω" if r else "")
    b.line((0.0, top), (5.2, top))
    b.line((0.0, low), (5.2, low))
    _part(b, (5.2, top), (5.2, low), "R", f"R = {num(load)} Ω")
    b.dot((1.0, top), "force")
    b.dot((1.0, low), "force")
    b.label((2.0, 0.0), (1.0, 0.0), f"{num(volts)} V")
    _current(b, (2.0, top - 0.7), (4.0, top - 0.7), current, "I")
    b.said.append(f"entre los bornes hay {num(volts)} V de los {num(fem)} V de la pila")
    b.notes.append("Lo que va dentro de la línea a trazos es la pila de verdad, con su resistencia interna")
    return b.done(what)


@draws("balanc_potencia_fem_bateria")
def _cell(e: dict, v: dict) -> Sketch | None:
    return _battery(e["fem"], e["r_int"], e["R_carrega"], v["corrent_A"], v["voltatge_borns_V"], "Pila con resistencia interna que alimenta una carga")


@draws("maxima_transferencia_potencia")
def _best_load(e: dict, v: dict) -> Sketch | None:
    s = _battery(e["fem"], e["r_int"], v["R_optima_Ohm"], v["corrent_a_Pmax_A"], v["voltatge_carrega_a_Pmax_V"], "Pila con la carga que más potencia le saca")
    return s and Sketch(s.items, s.about, (*s.notes, f"Con esa carga se aprovechan {num(v['potencia_maxima_W'])} W y otros tantos se quedan en la pila"))


@draws("adaptacio_galvanometre_amperimetre_voltimetre")
def _meter(e: dict, v: dict) -> Sketch | None:
    if min(e["Rg"], e["Ifs"], e["escala_max"]) <= 0:
        return None
    b = Board()

    def needle(x: float, y: float) -> None:
        b.circle((x, y), 0.75)
        b.arrow((x - 0.4, y - 0.4), (x + 0.45, y + 0.45), "body")
    if e["tipus"] == "amperimetre":
        b.line((-1.6, 0.0), (0.0, 0.0), (0.0, 1.8), (1.85, 1.8))
        b.line((3.35, 1.8), (5.2, 1.8), (5.2, 0.0), (6.8, 0.0))
        needle(2.6, 1.8)
        b.label((2.6, 2.55), (0.0, 1.0), f"{num(e['Rg'])} Ω, {num(1e6 * e['Ifs'])} µA")
        b.line((0.0, 0.0), (0.0, -1.8), (0.6, -1.8))
        _part(b, (0.6, -1.8), (4.6, -1.8), "R", f"{num(v['R_shunt_Ohm'])} Ω", -1)
        b.line((4.6, -1.8), (5.2, -1.8), (5.2, 0.0))
        b.dot((0.0, 0.0))
        b.dot((5.2, 0.0))
        b.arrow((-1.5, 0.5), (-0.3, 0.5), "speed", f"{num(e['escala_max'])} A")
        b.said.append(f"en paralelo con el galvanómetro van {num(v['R_shunt_Ohm'])} Ω")
        b.notes.append("Casi toda la corriente se desvía por la resistencia de abajo")
        return b.done("Galvanómetro convertido en amperímetro")
    b.line((-1.6, 0.0), (-0.75, 0.0))
    needle(0.0, 0.0)
    b.label((0.0, 0.75), (0.0, 1.0), f"{num(e['Rg'])} Ω, {num(1e6 * e['Ifs'])} µA")
    _part(b, (0.75, 0.0), (5.6, 0.0), "R", f"{num(v['R_serie_Ohm'])} Ω")
    b.dot((-1.6, 0.0), "force")
    b.dot((5.6, 0.0), "force")
    b.line((-1.6, -0.3), (-1.6, -1.5), role="soft")
    b.line((5.6, -0.3), (5.6, -1.5), role="soft")
    b.arrow((2.0, -1.3), (-1.6, -1.3), "soft")
    b.arrow((-1.6, -1.3), (5.6, -1.3), "soft", f"{num(e['escala_max'])} V", middle=True)
    b.said.append(f"en serie con el galvanómetro van {num(v['R_serie_Ohm'])} Ω")
    b.notes.append("La resistencia en serie se queda con casi toda la tensión")
    return b.done("Galvanómetro convertido en voltímetro")
