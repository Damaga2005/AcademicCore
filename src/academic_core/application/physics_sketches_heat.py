# SPDX-License-Identifier: MIT
"""Dibujos de calor: paredes, tubos, convección, intercambiadores, aletas y cuerpos que se tocan."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, ring, span


@draws("conduccion_termica_fourier")
def _wall(e: dict, v: dict) -> Sketch | None:
    drop, layers = e["delta_T"], v["resistencias_capas"]
    if drop <= 0 or not layers or min(layers) <= 0 or len(layers) > 5:
        return None
    thick = [c["espesor"] for c in e["capas"]] if e.get("capas") else [e["espesor"]]
    if len(thick) != len(layers) or min(thick) <= 0:
        return None
    b, k = Board(), 6.0 / sum(thick)
    total, x, t = sum(layers), 0.0, 0.0
    path = [(-1.8, 5.0), (0.0, 5.0)]
    for d, r in zip(thick, layers, strict=True):
        b.line((x, 0.0), (x + k * d, 0.0), (x + k * d, 6.0), (x, 6.0), (x, 0.0), role="ground", fill=True)
        span(b, (x, -0.8), (x + k * d, -0.8), f"{num(100 * d)} cm")
        x, t = x + k * d, t + r / total
        path.append((x, 5.0 - 4.0 * t))
    path.append((7.8, 1.0))
    b.line(*path, role="minus")
    b.arrow((1.2, 6.9), (4.8, 6.9), "weight", f"{num(v['corriente_termica_I_W'])} W")
    b.said.append(f"pasan {num(v['corriente_termica_I_W'])} W del lado caliente al frío, con {num(drop)} °C de diferencia")
    b.notes.append(f"La línea es la temperatura: cae {num(drop)} °C" + (", más en la capa que peor conduce" if len(layers) > 1 else ", a ritmo constante dentro de la pared"))
    return b.done("Pared que deja pasar calor")


@draws("conduccion_cilindrica_transitorio")
def _tube(e: dict, v: dict) -> Sketch | None:
    inner, outer = e["R1"], e["R2"]
    if not 0 < inner < outer or e["T_inicial"] == e["T_exterior"]:
        return None
    b, big = Board(), 3.0
    small = min(big * inner / outer, 0.93 * big)
    ring(b, small, big, "ground")
    out = e["T_inicial"] > e["T_exterior"]
    for a in (0, 90, 180, 270):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        near, far = small - 0.9, big + 1.2
        b.arrow((near * c, near * s) if out else (far * c, far * s), (far * c, far * s) if out else (near * c, near * s), "weight", "" if a else f"{num(abs(v['corriente_termica_inicial_W']))} W")
    b.text((0.0, 0.35), "dentro")
    b.text((0.0, -0.35), f"{num(e['T_inicial'])} °C")
    b.text((3.6, 3.2), f"fuera, {num(e['T_exterior'])} °C")
    b.said.append(f"al empezar pasan {num(abs(v['corriente_termica_inicial_W']))} W hacia {'fuera' if out else 'dentro'}")
    b.notes.append(f"La pared mide {num(1e3 * (outer - inner))} mm" + ("" if small < 0.93 * big else "; se dibuja más gruesa para que se vea"))
    b.notes.append("El calor va aflojando según se igualan las temperaturas")
    return b.done("Tubo visto de frente, con el calor cruzando la pared")


@draws("conveccion_termica")
def _breeze(e: dict, v: dict) -> Sketch | None:
    power = v["potencia_convectiva_W"]
    if not power:
        return None
    b = Board()
    b.line((-5.0, -1.4), (5.0, -1.4), (5.0, 0.0), (-5.0, 0.0), (-5.0, -1.4), role="ground", fill=True)
    b.text((0.0, -0.7), f"superficie a {num(e['T_H'])} °C")
    b.text((-3.4, 3.6), f"aire a {num(e['T_0'])} °C")
    for i, x in enumerate((-3.5, 0.0, 3.5)):
        wave = [(x + 0.25 * math.sin(2 * math.pi * t / 12), 0.3 + 1.9 * t / 24) for t in range(25)]
        b.line(*wave, role="weight")
        a, c = (wave[-1], (x, 2.9)) if power > 0 else (wave[0], (x, 0.05))
        b.arrow(a, c, "weight", f"{num(abs(power))} W" if i == 1 else "")
    b.said.append(f"{'salen' if power > 0 else 'entran'} {num(abs(power))} W por {num(e['S'])} m²")
    return b.done("Superficie que cede calor al aire" if power > 0 else "Superficie que recoge calor del aire")


def _exchange(e: dict, v: dict, against: bool | None) -> Sketch | None:
    """Las temperaturas de los dos líquidos a lo largo del cambiador; ``against``: van en contra."""
    hot, cold = e["m_caliente_kg_s"] * e["cp_caliente_J_kgK"], e["m_frio_kg_s"] * e["cp_frio_J_kgK"]
    ua, th, tc = e["UA_WK"], e["T_caliente_in_K"], e["T_frio_in_K"]
    if min(hot, cold, ua) <= 0 or th <= tc:
        return None
    b = Board()
    b.line((0.0, 0.0), (10.0, 0.0), (10.0, 1.2), (0.0, 1.2), (0.0, 0.0), role="minus", fill=True)
    b.line((0.0, 1.2), (10.0, 1.2), (10.0, 2.4), (0.0, 2.4), (0.0, 1.2), role="plus", fill=True)
    b.arrow((-1.6, 1.8), (1.2, 1.8), "plus")
    b.arrow((8.8, 1.8), (11.6, 1.8), "plus")
    ends = ((11.6, 0.6), (8.8, 0.6), (1.2, 0.6), (-1.6, 0.6)) if against else ((-1.6, 0.6), (1.2, 0.6), (8.8, 0.6), (11.6, 0.6))
    b.arrow(ends[0], ends[1], "minus")
    b.arrow(ends[2], ends[3], "minus")
    ho, co = v["T_caliente_out_K"], v["T_frio_out_K"]
    b.label((-1.6, 1.8), (0.0, 1.0), f"{num(th)} K")
    b.label((11.6, 1.8), (0.0, 1.0), f"{num(ho)} K")
    b.label(ends[0], (0.0, -1.0), f"{num(tc)} K")
    b.label(ends[3], (0.0, -1.0), f"{num(co)} K")
    b.label((5.0, 2.4), (0.0, 1.0), f"pasan {num(v['Q_W'] / 1e3)} kW")
    # el reparto a lo largo: dT/dx con el salto local, en unidades de temperatura propias
    m, start = ua * (1 / hot - 1 / cold if against else 1 / hot + 1 / cold), th - (co if against else tc)
    done = [i / 40 if abs(m) < 1e-9 else (1 - math.exp(-m * i / 40)) / m for i in range(41)]
    scale = 4.0 / (th - tc)
    b.line(*((10 * i / 40, 4.4 + scale * (th - tc - ua / hot * start * g)) for i, g in enumerate(done)), role="plus")
    b.line(*((10 * i / 40, 4.4 + scale * ((co - tc if against else 0.0) + (-1 if against else 1) * ua / cold * start * g)) for i, g in enumerate(done)), role="minus")
    b.said.append(f"el caliente baja de {num(th)} a {num(ho)} K y el frío sube de {num(tc)} a {num(co)} K")
    b.notes.append("Arriba, la temperatura de cada líquido a lo largo del recorrido")
    if co > ho:
        b.notes.append("El frío sale más caliente que el otro: solo es posible porque van en contra")
    return b.done("Intercambiador con los líquidos en contra" if against else "Intercambiador con los líquidos en el mismo sentido")


@draws("intercambiador_calor_ntu")
def _exchanger(e: dict, v: dict) -> Sketch | None:
    return _exchange(e, v, e["tipo_flujo"] == "contracorriente") if e["tipo_flujo"] in ("contracorriente", "paralelo") else None


@draws("aleta_e_intercambiador_cruzado")
def _fin(e: dict, v: dict) -> Sketch | None:
    if e["modo"] == "aleta":
        m, long = v["parametro_m_1_m"], e["longitud_m"]
        if min(m, long) <= 0 or e["T_base_K"] == e["T_fluido_K"]:
            return None
        b = Board()
        b.line((-1.6, -2.4), (0.0, -2.4), (0.0, 2.4), (-1.6, 2.4), (-1.6, -2.4), role="ground", fill=True)
        b.line((0.0, -0.45), (8.0, -0.45), (8.0, 0.45), (0.0, 0.45), (0.0, -0.45), role="ground", fill=True)
        out = e["T_base_K"] > e["T_fluido_K"]
        for i in range(5):                                   # lo que cede cada trozo, según lo caliente que está
            x = 0.8 + 1.6 * i
            left = math.cosh(m * long * (1 - x / 8)) / math.cosh(m * long)
            for s in (1, -1):
                a, c = (x, 0.5 * s), (x, (0.5 + 1.8 * left) * s)
                b.arrow(*((a, c) if out else (c, a)), "weight")
        b.text((-0.8, 0.0), f"{num(e['T_base_K'])} K")
        b.text((4.0, 3.0), f"aire a {num(e['T_fluido_K'])} K")
        span(b, (0.0, -3.0), (8.0, -3.0), f"{num(100 * long)} cm")
        b.said.append(f"la aleta {'suelta' if out else 'recoge'} {num(abs(v['Q_aleta_W']))} W, el {num(100 * v['eficiencia_aleta'])} % de lo que daría si estuviera toda a la temperatura de la base")
        b.notes.append(f"{'Suelta' if out else 'Recoge'} {num(abs(v['Q_aleta_W']))} W. Cada flecha es más corta cuanto más se parece la aleta al aire en ese punto")
        return b.done("Aleta que sale de una pared")
    th, tc = e["T_caliente_in_K"], e["T_frio_in_K"]
    if th <= tc:
        return None
    b = Board()
    b.line((-3.0, -3.0), (3.0, -3.0), (3.0, 3.0), (-3.0, 3.0), (-3.0, -3.0), role="ground", fill=True)
    for q in (-1.8, 0.0, 1.8):
        b.arrow((-4.6, q), (4.6, q), "plus")
        b.arrow((q, -4.6), (q, 4.6), "minus")
    b.label((-4.6, 0.0), (-1.0, 0.0), f"{num(th)} K")
    b.label((4.6, 0.0), (1.0, 0.0), f"{num(v['T_caliente_out_K'])} K")
    b.label((0.0, -4.6), (0.0, -1.0), f"{num(tc)} K")
    b.label((0.0, 4.6), (0.0, 1.0), f"{num(v['T_frio_out_K'])} K")
    b.said.append(f"pasan {num(v['Q_W'] / 1e3)} kW: el caliente sale a {num(v['T_caliente_out_K'])} K y el frío a {num(v['T_frio_out_K'])} K")
    b.notes.append(f"Pasan {num(v['Q_W'] / 1e3)} kW. Las temperaturas de salida son medias: cada hilo de líquido sale a la suya")
    return b.done("Intercambiador con los líquidos cruzados")


@draws("equilibrio_termico_contacto")
def _touch(e: dict, v: dict) -> Sketch | None:
    heat, unit = v["calores_transferidos_J"]["B"], "K" if e["en_kelvin"] else "°C"
    if not heat:
        return None
    b = Board()
    for x, role, name in ((-3.4, "plus" if heat > 0 else "minus", "A"), (0.0, "minus" if heat > 0 else "plus", "B")):
        b.line((x, -1.7), (x + 3.4, -1.7), (x + 3.4, 1.7), (x, 1.7), (x, -1.7), role=role, fill=True)
        b.text((x + 1.7, 1.1), name)
        b.text((x + 1.7, -1.1), f"{num(e['T_' + name])} {unit}")
    b.arrow(*(((-1.5, 0.0), (1.5, 0.0)) if heat > 0 else ((1.5, 0.0), (-1.5, 0.0))), "weight", "")
    end = v["temperatura_equilibrio_K" if e["en_kelvin"] else "temperatura_equilibrio_C"]
    b.label((0.0, 1.7), (0.0, 1.0), f"{num(abs(heat) / 1e3)} kJ")
    b.label((0.0, -1.7), (0.0, -1.0), f"acaban a {num(end)} {unit}")
    b.said.append(f"pasan {num(abs(heat) / 1e3)} kJ de {'A a B' if heat > 0 else 'B a A'} y los dos acaban a {num(end)} {unit}")
    return b.done("Dos cuerpos que se tocan")
