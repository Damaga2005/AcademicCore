# SPDX-License-Identifier: MIT
"""Los circuitos típicos con los que se empieza en Resolver: su netlist, dibujados a mano, y qué preguntar.

Son plantillas para editar: las respuestas las da siempre el motor. Las posiciones son las de la maqueta."""

from __future__ import annotations

from academic_core.application.circuit_sketch import PINS, Part, Sketch, read

_E = {  # clave: (netlist, pedidos, piezas, cables, masa, nombres)
    "divisor": ("V1 a 0 12\nR1 a b 10k\nR2 b 0 5k", "V(b), I(R1), P(R2)",
                {"V1": (3, 3, 3, 10), "R1": (3, 3, 13, 3), "R2": (13, 3, 13, 10)}, [(3, 10, 13, 10)], (8, 10),
                {"a": (3, 3), "b": (13, 3)}),
    "puente": ("V1 a 0 12\nR1 a b 2k\nR2 b 0 4k\nR3 b c 1k\nI1 0 c 2m\nR4 c 0 3k",
               "V(b), I(R3), Thevenin(b,0), Superposicion(V(b))",
               {"V1": (3, 3, 3, 10), "R1": (3, 3, 12, 3), "R2": (12, 3, 12, 10), "R3": (12, 3, 21, 3),
                "R4": (21, 3, 21, 10), "I1": (28, 10, 28, 3)}, [(21, 3, 28, 3), (3, 10, 28, 10)], (15, 10),
               {"a": (3, 3), "b": (12, 3), "c": (21, 3)}),
    "wheat": ("V1 a 0 10\nR1 a b 1k\nR2 b 0 2k\nR3 a c 1.5k\nR4 c 0 2.5k\nR5 b c 500", "V(b,c), I(R5), Thevenin(b,c)",
              {"V1": (3, 2, 3, 13), "R1": (10, 2, 10, 7), "R2": (10, 7, 10, 13), "R3": (19, 2, 19, 7),
               "R4": (19, 7, 19, 13), "R5": (10, 7, 19, 7)}, [(3, 2, 19, 2), (3, 13, 19, 13)], (14, 13),
              {"a": (6, 2), "b": (10, 7), "c": (19, 7)}),
    "rc": ("V1 in 0 10\nR1 in out 1k\nC1 out 0 1u", "x(C1), x(C1,1m), H(in,out), fc(in,out)",
           {"V1": (3, 3, 3, 10), "R1": (3, 3, 14, 3), "C1": (14, 3, 14, 10)}, [(3, 10, 14, 10)], (8, 10),
           {"in": (3, 3), "out": (14, 3)}),
    "rl": ("V1 in 0 10\nR1 in out 100\nL1 out 0 10m", "x(L1), x(L1,0.1m), H(in,out)",
           {"V1": (3, 3, 3, 10), "R1": (3, 3, 14, 3), "L1": (14, 3, 14, 10)}, [(3, 10, 14, 10)], (8, 10),
           {"in": (3, 3), "out": (14, 3)}),
    "rcpa": ("V1 in 0 AC 1\nC1 in out 100n\nR1 out 0 10k", "H(in,out), fc(in,out), V(out)@1kHz",
             {"V1": (3, 3, 3, 10), "C1": (3, 3, 14, 3), "R1": (14, 3, 14, 10)}, [(3, 10, 14, 10)], (8, 10),
             {"in": (3, 3), "out": (14, 3)}),
    "rlc": ("V1 in 0 AC 1\nC1 in a 1u\nL1 a out 1m\nR1 out 0 1k", "H(in,out), fc(in,out), V(out)@5kHz",
            {"V1": (3, 3, 3, 10), "C1": (3, 3, 11, 3), "L1": (11, 3, 19, 3), "R1": (19, 3, 19, 10)}, [(3, 10, 19, 10)],
            (11, 10), {"in": (3, 3), "a": (11, 3), "out": (19, 3)}),
    "diodo": ("V1 a 0 5\nR1 a b 1k\nD1 b 0 DMOD\n.model DMOD D(Is=1e-14)", "V(b), I(R1), Q",
              {"V1": (3, 3, 3, 10), "R1": (3, 3, 14, 3), "D1": (14, 3, 14, 10)}, [(3, 10, 14, 10)], (8, 10),
              {"a": (3, 3), "b": (14, 3)}),
    "bjt": ("VCC vcc 0 12\nRB1 vcc b 47k\nRB2 b 0 10k\nRC vcc c 2.2k\nRE e 0 1k\nQ1 c b e QN\nVin in 0 AC 1\n"
            "C1 in b 10u\nCE e 0 100u\n.model QN NPN(Bf=100)", "Q, Av(in,c)@1kHz, Zin(in,0)@1kHz",
            {"VCC": (33, 2, 33, 14), "RB1": (13, 2, 13, 8), "RB2": (13, 8, 13, 14), "RC": (21, 2, 21, 6), "RE": (21, 10, 21, 14),
             "CE": (27, 10, 27, 14), "Vin": (3, 8, 3, 14), "C1": (3, 8, 10, 8), "Q1": (21, 6, 17, 8, 21, 10)},
            [(13, 2, 33, 2), (10, 8, 17, 8), (21, 10, 27, 10), (3, 14, 33, 14), (21, 6, 25, 6)], (17, 14),
            {"vcc": (28, 2), "in": (3, 8), "b": (15, 8), "c": (25, 6), "e": (24, 10)}),
    "opamp": ("V1 in 0 1\nR1 in n 1k\nR2 n out 10k\nO1 0 n out", "V(out), I(R1)",
              {"V1": (3, 6, 3, 12), "R1": (3, 6, 11, 6), "R2": (11, 2, 21, 2), "O1": (13, 8, 13, 6, 20, 7)},
              [(11, 6, 13, 6), (11, 6, 11, 2), (21, 2, 21, 7), (20, 7, 24, 7), (13, 8, 12, 8, 12, 12), (3, 12, 12, 12)], (7, 12),
              {"in": (3, 6), "n": (11, 2), "out": (24, 7)}),
    "noinv": ("V1 in 0 1\nR1 n 0 1k\nR2 n out 9k\nO1 in n out", "V(out), I(R1), V(n)",
              {"V1": (10, 9, 10, 14), "R1": (6, 6, 6, 14), "R2": (6, 3, 19, 3), "O1": (12, 8, 12, 6, 19, 7)},
              [(12, 6, 6, 6), (6, 6, 6, 3), (19, 3, 19, 7), (19, 7, 23, 7), (12, 8, 10, 8, 10, 9), (6, 14, 10, 14)], (8, 14),
              {"in": (10, 8), "n": (6, 3), "out": (23, 7)}),
}
GROUPS = (("Resistivos", (("divisor", "Divisor de tensión"), ("puente", "Red con dos fuentes"), ("wheat", "Puente de Wheatstone"))),
          ("RC, RL y RLC", (("rc", "Carga de un RC"), ("rl", "Corriente en un RL"), ("rcpa", "RC paso alto"), ("rlc", "RLC serie"))),
          ("Diodos y transistores", (("diodo", "Diodo y resistencia"), ("bjt", "Emisor común (BJT)"))),
          ("Amplificador operacional", (("opamp", "Inversor"), ("noinv", "No inversor"))))
TITLES = {key: name for _g, items in GROUPS for key, name in items}


def example(key: str) -> tuple[str, Sketch, str]:
    """``(netlist, dibujo, pedidos)``."""
    text, asks, at, wires, ground, labels = _E[key]
    return text, placed(text, at, wires, ground, labels), asks


def placed(text: str, at: dict, wires: list, ground: tuple, labels: dict) -> Sketch:
    """El dibujo de ``text`` con cada pieza donde dice ``at``."""
    lines, extra, _problems = read(text)

    def pairs(flat) -> list:
        return [(float(flat[i]), float(flat[i + 1])) for i in range(0, len(flat), 2)]
    parts = [Part(x.ref, x.kind, dict(zip(PINS[x.kind], pairs(at[x.ref]), strict=True)), x.tail, x.bulk) for x in lines]
    return Sketch(parts, [pairs(w) for w in wires], pairs(ground), [(n, pairs(p)[0]) for n, p in labels.items()], extra)


__all__ = ["GROUPS", "TITLES", "example", "placed"]
