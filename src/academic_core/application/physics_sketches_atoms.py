# SPDX-License-Identifier: MIT
"""Dibujos de física moderna: niveles del hidrógeno, efecto fotoeléctrico y Compton."""

from __future__ import annotations

from academic_core.application.physics_board import Board, Sketch, draws, num, polar


@draws("calculadora_fisica_nuclear_i_particules")
def _bohr(e: dict, v: dict) -> Sketch | None:
    if e["modo"] != "bohr":
        return None
    lo, hi = sorted((int(e["n1"]), int(e["n2"])))
    if not 1 <= lo < hi <= 12:
        return None
    one = v["energia_nivel_n1_eV"] * v["nivel_inferior_n1"] ** 2                    # el nivel 1, del propio resultado
    b = Board(free=True)
    levels = sorted({*range(1, min(5, hi) + 1), lo, hi})

    def high(n: int) -> float:                               # energías a escala, con el suelo comprimido para ver los de arriba
        return -((1 / n) ** 1.0) * 10
    for n in levels:
        y = high(n)
        role = "force" if n in (lo, hi) else "soft"
        b.line((0.0, y), (6.0, y), role=role)
        b.text((-0.9, y), f"n = {n}")
        if n in (lo, hi) or n <= 2:
            b.text((7.4, y), f"{num(one / n**2)} eV", role="body" if n in (lo, hi) else "soft")
    b.line((0.0, 0.0), (6.0, 0.0), role="ground", dash=True)
    b.text((7.4, 0.0), "0 eV")
    b.arrow((3.0, high(hi)), (3.0, high(lo)), "speed", f"{num(v['longitud_onda_foton_nm'])} nm", middle=True)
    b.said.append(f"fotón de {num(v['delta_energia_eV'])} eV y {num(v['longitud_onda_foton_nm'])} nm")
    b.notes.append("La separación entre niveles no está a escala: en realidad los de arriba están mucho más juntos")
    return b.done(f"Electrón del hidrógeno que cae del nivel {hi} al {lo}")


@draws("calculadora_efecte_fotoelectric_compton")
def _photo(e: dict, v: dict) -> Sketch | None:
    E, W = v["e_fot_ev"], e["trabajo_extraccion_ev"]
    if min(E, W) <= 0:
        return None
    b, k = Board(), 6.0 / max(E, W)
    b.line((-3.0, 0.0), (6.0, 0.0), role="ground")
    b.line((-3.0, k * W), (6.0, k * W), role="soft", dash=True)
    b.arrow((-1.4, 0.0), (-1.4, k * E), "ray", f"fotón, {num(E)} eV")
    b.arrow((2.0, 0.0), (2.0, k * W), "weight", f"extraer, {num(W)} eV", middle=True)
    if v["hay_emision"]:
        b.arrow((2.0, k * W), (2.0, k * E), "speed", f"sobra, {num(v['k_max_ev'])} eV", middle=True)
        said = f"Salen electrones con hasta {num(v['k_max_ev'])} eV"
    else:
        said = f"No sale ningún electrón: faltan {num(W - E)} eV"
    b.notes.append(said)
    # la parte de Compton, al lado
    o, th = (14.0, 2.4), e["angulo_compton_deg"]
    b.arrow((9.6, 2.4), (13.7, 2.4), "ray", "")
    b.dot(o, "minus")
    if 0 < th <= 180:
        b.arrow(o, polar(o, 4.0, th), "speed", f"Δλ = {num(v['delta_lambda_compton_pm'])} pm")
        b.line(o, (17.0, 2.4), role="soft", dash=True)
        b.angle(o, 1.3, 0, th, f"{num(th)}°")
    b.notes.append("A la izquierda, las energías del efecto fotoeléctrico, a escala; a la derecha, el mismo fotón al chocar con un electrón libre (Compton)")
    return b.done("Un fotón que arranca un electrón de un metal, y uno que choca con un electrón. " + said)
