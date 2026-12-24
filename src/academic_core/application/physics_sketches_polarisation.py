# SPDX-License-Identifier: MIT
"""Dibujos de luz polarizada: la curva que recorre el campo, los polarizadores y láminas que cruza, y el giro en una sustancia activa."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Item, Sketch, draws, num, polar


def _frame(k: list) -> tuple[list, list, str, str] | None:
    """Dos ejes del papel con la onda viniendo hacia quien mira; con la onda por z, «x» queda a la derecha."""
    if abs(k[0]) + abs(k[1]) < 1e-9:
        s = 1.0 if k[2] > 0 else -1.0
        return [1.0, 0.0, 0.0], [0.0, s, 0.0], "x", "y" if s > 0 else "−y"
    return None


def _flow(p: float) -> str:
    return f"{num(p)} W/m²" if p >= 1 or not p else f"{num(1e3 * p)} mW/m²"


@draws("calculadora_polaritzacio_i_cascada_retardadors")
def _state(e: dict, v: dict) -> Sketch | None:
    b = Board()
    one, two = (complex(v[f"E{i}_proyeccion"]["re"], v[f"E{i}_proyeccion"]["im"]) for i in (1, 2))
    right, up, name_r, name_u = _frame(v["u_k"]) or (v["base_e1"], v["base_e2"], "e₁", "e₂")
    field = [one * v["base_e1"][j] + two * v["base_e2"][j] for j in range(3)]
    X, Y = (sum(field[j] * axis[j] for j in range(3)) for axis in (right, up))
    if not abs(X) + abs(Y):
        return None
    turn = [((X * w).real, (Y * w).real) for w in (complex(math.cos(t), math.sin(t)) for t in (2 * math.pi * i / 72 for i in range(73)))]
    top = max(math.hypot(*p) for p in turn)
    curve = [(3.0 * x / top, 3.0 * y / top) for x, y in turn]
    b.arrow((-3.6, 0.0), (3.8, 0.0), "soft", name_r)
    b.arrow((0.0, -3.4), (0.0, 3.6), "soft", name_u)
    b.line(*curve, role="force")
    spins = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(curve, curve[1:], strict=False))
    if abs(spins) > 0.05:                                    # con giro: puntas de flecha en la curva
        for i in (9, 45):
            b.items.append(Item("arrow", (curve[i], curve[i + 3]), "force"))
        b.notes.append("La onda viene hacia ti. " + ("Así, girar en contra del reloj es a derechas" if spins > 0 else "Así, girar como el reloj es a izquierdas") + ", porque el sentido se nombra mirando hacia donde va la onda")
    else:
        b.notes.append("La onda viene hacia ti: el campo va y viene siempre por la misma recta")
    kind = {"lineal": "lineal", "circular": "circular", "eliptica": "elíptica"}[v["tipo_polarizacion"]]
    b.label(max(curve, key=lambda p: p[0] + p[1]), (0.5, 0.5), f"{num(top)} V/m")
    b.said.append(f"polarización {kind}, con el campo de hasta {num(top)} V/m")
    steps = v["trazado_etapas"][:5]
    if steps:
        y, gap = -5.8, 4.8
        x = -gap * len(steps) / 2
        b.arrow((x - 2.4, y), (x + 0.6, y), "ray", f"{_flow(v['potencia_inicial_W_m2'])}", middle=True)
        for s in steps:
            x += 1.5
            plate = s["tipo"] == "retardador"
            angle = s["eje_rapido_deg"] if plate else s["angulo_eje_deg"]
            b.circle((x, y), 0.8, "ground")
            b.line(polar((x, y), 0.8, angle), polar((x, y), -0.8, angle), role="normal")
            b.text((x, y - 1.6), f"{'Lámina' if plate else 'Polarizador'}, {num(angle)}°")
            b.arrow((x + 0.9, y), (x + gap - 0.9, y), "ray", f"{_flow(s['P_out_W_m2'])}", middle=True)
            b.said.append(f"tras {'la lámina' if plate else 'el polarizador'} a {num(angle)}° quedan {_flow(s['P_out_W_m2'])}")
            x += gap - 1.5
    return b.done("Lo que recorre la punta del campo eléctrico en un ciclo")


@draws("actividad_optica")
def _activity(e: dict, v: dict) -> Sketch | None:
    b, turn = Board(), v["angulo_rotacion_grados"]
    b.line((-2.6, -1.0), (2.6, -1.0), (2.6, 1.0), (-2.6, 1.0), (-2.6, -1.0), role="ground", fill=True)
    b.text((0.0, 0.0), f"{num(e['concentracion_g_ml'])} g/mL")
    b.label((0.0, -1.0), (0.0, -0.6), f"{num(10 * e['longitud_dm'])} cm")
    for x, angle, name in ((-5.2, 90.0, "Entra"), (5.2, 90.0 - turn, "Sale")):
        b.circle((x, 0.0), 1.4, "soft", fill=False)
        b.line(polar((x, 0.0), 1.4, angle), polar((x, 0.0), -1.4, angle), role="force")
        b.text((x, 2.3), name)
    b.line((5.2, -1.4), (5.2, 1.4), role="soft", dash=True)
    b.arrow((-3.7, 0.0), (-2.7, 0.0), "ray")
    b.arrow((2.7, 0.0), (3.7, 0.0), "ray")
    b.text((5.2, -2.3), f"{num(abs(turn))}°")
    b.said.append(f"el plano gira {num(abs(turn))}° {'como el reloj' if turn > 0 else 'en contra del reloj'}")
    b.notes.append("Visto por quien recibe la luz: " + ("gira como el reloj, es dextrógira" if turn > 0 else "gira en contra del reloj, es levógira" if turn < 0 else "no gira"))
    if abs(turn) > 180:
        b.notes.append("Más de media vuelta: con una sola medida no se distingue de un giro menor")
    return b.done("Luz polarizada que cruza una disolución")
