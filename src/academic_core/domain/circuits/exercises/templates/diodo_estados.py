# SPDX-License-Identifier: MIT
"""Plantilla ``diodo-estados``: estados ON/OFF y corriente (§15.3).

Tres topologías (el nivel elige cuál y lo cerca que está V del umbral):

1. fuente – R – diodo a tierra: ON si V > Vγ;
2. recortador: D1 y D2 antiparalelo en el nudo A: |V| > Vγ enciende uno;
3. dos diodos en serie, siempre con V > 2·Vγ + 0,5 V (cortados, el nudo central flota y
   el estado no es único).

La **clave de estados** sale de la regla a mano de cada topología (no del
motor). Segundo camino: el motor de diodos a tramos exhaustivo (único estado
consistente) — `carga` ya lo comprueba contra la clave por el campo
``circuito`` — y las corrientes del motor (`Fraction`) frente a la fórmula.
Se evita V a menos de 0,15 V del umbral.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo, solve_piecewise
from academic_core.domain.circuits.exercises.templates import (
    Plantilla, cerca, dec, e12, registra, texto,
)

VG = Fraction(7, 10)
TOPOLOGIAS = {1: (1,), 2: (1, 2), 3: (1, 2, 3), 4: (2, 3), 5: (2, 3)}


def _tension(rng, umbral: Fraction, nivel: int) -> Fraction:
    margen = Fraction(15, 100) if nivel >= 4 else Fraction(1, 2)
    for _ in range(100):
        v = Fraction(rng.randint(-120, 120), 10)
        if abs(abs(v) - umbral) >= margen and abs(v) >= Fraction(1, 10):
            return v
    return umbral + 5                                        # pragma: no cover


def _genera(rng, nivel, trampas):
    top = rng.choice(TOPOLOGIAS[nivel])
    r = e12(rng, 2, 3)
    if top == 1:
        v = _tension(rng, VG, nivel)
        net = f"t\nV1 IN 0 {dec(v)}\nR1 IN A {dec(r)}\nD1 A 0 DM\n.MODEL DM D\n"
        estados = {"D1": "on" if v > VG else "off"}
        formula = "I = (V-Vg)/R1" if v > VG else None
    elif top == 2:
        v = _tension(rng, VG, nivel)
        net = (f"t\nV1 IN 0 {dec(v)}\nR1 IN A {dec(r)}\nD1 A 0 DM\nD2 0 A DM\n"
               ".MODEL DM D\n")
        estados = {"D1": "on" if v > VG else "off", "D2": "on" if v < -VG else "off"}
        formula = "I = (V-Vg)/R1" if v > VG else "I = (V+Vg)/R1" if v < -VG else None
    else:
        # Con V < 2Vγ el nudo entre los dos diodos queda flotante y el motor ve más de un
        # estado consistente (ambigüedad real del modelo): solo se generan los casos en ON.
        v = 2 * VG + Fraction(rng.randint(5, 100), 10)
        net = (f"t\nV1 IN 0 {dec(v)}\nR1 IN A {dec(r)}\nD1 A B DM\nD2 B 0 DM\n"
               ".MODEL DM D\n")
        on = v > 2 * VG
        estados = {"D1": "on" if on else "off", "D2": "on" if on else "off"}
        formula = "I = (V-2*Vg)/R1" if on else None
    disp = {k: {"clase": "diodo", "estado": e} for k, e in estados.items()}
    return {"enunciado": f"En el circuito (fuente de {texto(v, 'V')}, R1 = {texto(r, 'ohm')}, diodos con "
                         "Vγ = 0,7 V) indica el estado de cada diodo y la corriente por R1 "
                         "(sentido de la fuente hacia el nudo A).",
            "datos": {"V": texto(v, "V"), "R1": texto(r, "ohm"), "Vg": "0.7 V"},
            "objetivos": [
                {"id": "estados", "tipo": "region-de-trabajo", "puntos": 5, "dispositivos": disp,
                 "circuito": net, "modelos": {k: {"kind": "VGAMMA", "vgamma": "0.7"} for k in disp},
                 "pista": "Supón un estado, calcula y comprueba i ≥ 0 (ON) o v ≤ Vγ (OFF)."},
                dict({"id": "i", "magnitud": "I", "unidad": "mA", "puntos": 5, "arrastre": False,
                      "tipo_magnitud": "dc", "tol": "1%"},
                     **({"formula": formula} if formula else {"esperado": "0 A", "tol": "1 uA"}),
                     pista="I = (V − n·Vγ)/R1 si conducen n diodos en serie; 0 si están cortados.")],
            "solucion": {"topologia": top, "r": str(r), "v": str(v)},
            "dificultad": nivel, "bloque": "CI-FE-DIODO"}


def _verifica(ej, crudo):
    sol = crudo["solucion"]
    net = ej.crudo["objetivos"][0]["circuito"]
    c, _ = parse_spice(net)
    disp = [d for d in ("D1", "D2") if any(x.ref == d for x in c.components)]
    s = solve_piecewise(c, {d: ModeloDiodo(d, "VGAMMA", vgamma=VG) for d in disp}, exhaustivo=True)
    assert s.alternativas == 0, "el motor ve más de un estado"
    if all(e == "OFF" for e in s.estados.values()):
        i_motor = s.solucion.corrientes.get("R1", Fraction(0))    # todo cortado: no hay corriente
    else:
        i_motor = s.solucion.corrientes["R1"]    # IN → A, el sentido de la pregunta
    ref = Fraction(ej.objetivo("i").referencia)
    assert abs(ref - i_motor) <= Fraction(1, 10 ** 12) + Fraction(1, 10 ** 9) * abs(i_motor), \
        f"I: clave {float(ref)}, motor {float(i_motor)} (V={sol['v']})"


registra(Plantilla("diodo-estados", 1, (), _genera, _verifica,
                   "topología (1 a 3 con 1–2 diodos) y margen de V al umbral (0,5 V; 0,15 V desde el nivel 4)"))
