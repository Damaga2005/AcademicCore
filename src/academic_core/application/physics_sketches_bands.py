# SPDX-License-Identifier: MIT
"""Diagramas de energía: bandas de un semiconductor, uniones, contactos y pozos. En vertical, la energía en eV."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, metres, num, span
from academic_core.domain.circuits.physics.constantes import valor

_KT = valor("k_B") / valor("e")                             # eV/K


def _band(b: Board, xs: tuple[float, float], conduction: float, valence: float, tall: float) -> None:
    """Las dos bandas planas, con lo permitido relleno."""
    a, c = xs
    b.line((a, conduction), (c, conduction), (c, conduction + 0.2 * tall), (a, conduction + 0.2 * tall), (a, conduction), role="ground", fill=True)
    b.line((a, valence), (c, valence), (c, valence - 0.2 * tall), (a, valence - 0.2 * tall), (a, valence), role="ground", fill=True)
    b.line((a, conduction), (c, conduction))
    b.line((a, valence), (c, valence))


def _semiconductor(gap: float, below: float, middle: float, n: float, p: float) -> Sketch | None:
    """``below``: lo que queda el nivel de Fermi por debajo de la banda de conducción; ``middle``, lo mismo con el nivel intrínseco."""
    if gap <= 0:
        return None
    b = Board(free=True)
    ec, ev, ef = gap, 0.0, gap - below
    _band(b, (0.0, 10.0), ec, ev, gap)
    b.line((0.0, gap - middle), (10.0, gap - middle), role="soft", dash=True)
    b.line((0.0, ef), (10.0, ef), role="force")
    b.label((10.0, ec), (1.0, 0.0), "Ec")
    b.label((10.0, ev), (1.0, 0.0), "Ev")
    if abs(below - middle) > 0.07 * gap:
        b.label((10.0, gap - middle), (1.0, 0.0), "Ei")
        b.label((10.0, ef), (1.0, 0.0), "EF")
        span(b, (6.5, gap - middle), (6.5, ef), f"{num(abs(middle - below))} eV")
    else:
        b.label((10.0, ef), (1.0, 0.0), "EF ≈ Ei")
    span(b, (2.0, ev), (2.0, ec), f"Eg = {num(gap)} eV")
    b.text((5.0, ec + 0.1 * gap), f"n = {num(n)} m⁻³")
    b.text((5.0, ev - 0.1 * gap), f"p = {num(p)} m⁻³")
    kind = "tipo n" if n > 1.001 * p else "tipo p" if p > 1.001 * n else "sin dopar"
    b.said.append(f"el nivel de Fermi queda {num(below)} eV por debajo de la banda de conducción")
    b.notes.append(f"Es {kind}: " + ("el nivel de Fermi sube hacia la banda de conducción" if kind == "tipo n" else "el nivel de Fermi baja hacia la banda de valencia" if kind == "tipo p" else "el nivel de Fermi queda casi en el centro"))
    return b.done(f"Bandas de un semiconductor {kind}")


@draws("semiconductor_canonico")
def _canonical(e: dict, v: dict) -> Sketch | None:
    kt = _KT * e["T_K"]
    return _semiconductor(v["Eg_eV"], kt * math.log(v["Nc_m3"] / v["n_m3"]), kt * math.log(v["Nc_m3"] / v["ni_m3"]), v["n_m3"], v["p_m3"])


@draws("calculadora_semiconductors_fermi_i_dopatge")
def _doped(e: dict, v: dict) -> Sketch | None:
    kt, n = _KT * e["temperatura_k"], v["concentracion_electrones_m3"]
    return _semiconductor(v["bandgap_ev"], kt * math.log(e["nc_efectivo_m3"] / n), kt * math.log(e["nc_efectivo_m3"] / v["concentracion_intrinseca_m3"]), n, v["concentracion_huecos_m3"])


@draws("union_pn_canonica")
def _junction(e: dict, v: dict) -> Sketch | None:
    """Con x = 0 en la unión, el lado p a la izquierda. La banda sigue a −V(x): dos parábolas que empalman en 0."""
    xp, xn, wide, gap = v["xp_m"], v["xn_m"], v["anchura_W_m"], v["Eg_eV"]
    step = v["Vbi_V"] + e["V_aplicada_V"]
    if step <= 0 or wide <= 0:
        return None
    b, k = Board(free=True), 6.0 / wide
    a, c = k * xp, k * xn                                    # la zona vacía ocupa 6

    def drop(x: float) -> float:                             # lo que ha bajado la banda en x
        if x <= -a:
            return 0.0
        if x >= c:
            return step
        return step * (x + a) ** 2 / (6 * a) if x < 0 else step - step * (c - x) ** 2 / (6 * c)
    xs = [-a - 3 + (12.0 * i / 120) for i in range(121)]
    top, low = step + gap, 0.0
    tall = top - low
    b.line((-a, low - 0.1 * tall), (c, low - 0.1 * tall), (c, top + 0.1 * tall), (-a, top + 0.1 * tall), (-a, low - 0.1 * tall), role="ground", fill=True)
    b.line((0.0, low - 0.1 * tall), (0.0, top + 0.1 * tall), role="soft", dash=True)
    b.line(*((x, top - drop(x)) for x in xs))
    b.line(*((x, step - drop(x)) for x in xs))
    b.label((-a - 3, top), (0.0, 1.0), "Ec")
    b.label((-a - 3, step), (0.0, 1.0), "Ev")
    b.text((-a - 1.7, top + 0.17 * tall), "lado p")
    b.text((c + 1.7, top + 0.17 * tall), "lado n")
    span(b, (c + 1.6, gap), (c + 1.6, top), f"{num(step)} eV")
    b.line((-a - 3, top), (c + 2.0, top), role="soft", dash=True)
    for x0, x1, size in ((-a, 0.0, xp), (0.0, c, xn)):
        if x1 - x0 > 1.2:
            span(b, (x0, low - 0.22 * tall), (x1, low - 0.22 * tall), metres(size))
        else:
            b.notes.append(f"El lado {'p' if x0 < 0 else 'n'} solo se vacía {metres(size)}")
    b.said.append(f"la zona vacía mide {metres(wide)} y las bandas bajan {num(step)} eV")
    b.notes.append(f"Sombreada, la zona vacía: {metres(wide)}. Se mete más en el lado menos dopado")
    if e["V_aplicada_V"]:
        b.notes.append(f"Los {num(step)} eV son los {num(v['Vbi_V'])} del contacto más los {num(e['V_aplicada_V'])} V aplicados al revés")
    return b.done("Bandas de una unión pn")


@draws("heterounion_bandas")
def _hetero(e: dict, v: dict) -> Sketch | None:
    c1, c2 = -e["afinidad1_eV"], -e["afinidad2_eV"]
    v1, v2 = c1 - v["Eg1_eV"], c2 - v["Eg2_eV"]
    b = Board(free=True)
    tall = max(c1, c2) - min(v1, v2)
    _band(b, (0.0, 5.0), c1, v1, tall)
    _band(b, (5.0, 10.0), c2, v2, tall)
    b.line((5.0, c1), (5.0, c2))
    b.line((5.0, v1), (5.0, v2))
    for x, c, w, gap, name in ((1.5, c1, v1, v["Eg1_eV"], e["material1_id"]), (8.5, c2, v2, v["Eg2_eV"], e["material2_id"])):
        span(b, (x, w), (x, c), f"{num(gap)} eV")
        b.text((x, c + 0.1 * tall), name)
    b.label((5.0, (c1 + c2) / 2), (-1.0, -0.12 * tall), f"ΔEc = {num(v['dEc_eV'])} eV")
    b.label((5.0, (v1 + v2) / 2), (1.0, 0.12 * tall), f"ΔEv = {num(v['dEv2_menos_Ev1_eV'])} eV")
    b.said.append(f"la de conducción salta {num(v['dEc_eV'])} eV y la de valencia {num(v['dEv2_menos_Ev1_eV'])} eV al pasar de {e['material1_id']} a {e['material2_id']}")
    b.notes.append("Las bandas se dibujan planas: aquí solo se calcula el escalón")
    return b.done("Escalones entre las bandas de dos semiconductores")


@draws("contacto_metal_semiconductor")
def _contact(e: dict, v: dict) -> Sketch | None:
    gap, deep, n = e["Eg_eV"], e["posicion_fermi_desde_banda_eV"], e["tipo"] == "n"
    at, far = v["barrera_n_eV"], deep if n else gap - deep    # Ec sobre el nivel de Fermi, en el contacto y lejos
    b, bend = Board(free=True), 3.0

    def ec(x: float) -> float:
        return far + (at - far) * (max(0.0, 1 - x / bend)) ** 2
    xs = [7.0 * i / 70 for i in range(71)]
    top, low = max(at, far), min(at, far) - gap
    tall = max(top, 0.0) - min(low, 0.0)
    b.line((-3.0, 0.0), (0.0, 0.0), (0.0, low - 0.15 * tall), (-3.0, low - 0.15 * tall), (-3.0, 0.0), role="ground", fill=True)
    b.line((0.0, max(top, 0.0) + 0.08 * tall), (0.0, low - 0.15 * tall))
    b.line(*((x, ec(x)) for x in xs))
    b.line(*((x, ec(x) - gap) for x in xs))
    b.line((-3.0, 0.0), (7.0, 0.0), role="force", dash=True)
    b.text((-1.5, -0.25 * tall), "metal")
    b.label((7.0, 0.0), (1.0, 0.0), "EF")
    b.label((7.0, far), (1.0, 0.0), "Ec")
    b.label((7.0, far - gap), (1.0, 0.0), "Ev")
    wall = at if n else at - gap
    if abs(wall) > 0.03 * tall:
        span(b, (-0.5, 0.0), (-0.5, wall), f"{num(abs(wall))} eV")
    b.said.append(f"la barrera para los {'electrones' if n else 'huecos'} es de {num(v['barrera_n_eV' if n else 'barrera_p_eV'])} eV")
    b.notes.append(f"Barrera para los {'electrones' if n else 'huecos'}: {num(v['barrera_n_eV' if n else 'barrera_p_eV'])} eV. Las bandas se doblan {num(abs(at - far))} eV")
    b.notes.append("Lo ancho de la curva es orientativo: depende del dopaje, que aquí no se da")
    return b.done(f"Contacto de un metal con un semiconductor tipo {e['tipo']}")


@draws("cuasi_fermi_no_equilibrio")
def _split(e: dict, v: dict) -> Sketch | None:
    up, down = v["EF_n_menos_Ei_eV"], -v["Ei_menos_EF_p_eV"]
    if abs(up - down) < 1e-6:
        return None
    b = Board(free=True)
    b.line((0.0, 0.0), (10.0, 0.0), role="soft", dash=True)
    b.line((0.0, up), (10.0, up), role="minus")
    b.line((0.0, down), (10.0, down), role="plus")
    b.label((10.0, 0.0), (1.0, 0.0), "Ei")
    b.label((10.0, up), (1.0, 0.0), "EFn")
    b.label((10.0, down), (1.0, 0.0), "EFp")
    span(b, (7.0, down), (7.0, up), f"{num(abs(v['delta_EF_eV']))} eV")
    b.said.append(f"los dos niveles se separan {num(abs(v['delta_EF_eV']))} eV")
    b.notes.append("Azul, el nivel de los electrones; rojo, el de los huecos. En equilibrio coinciden" + (". Aquí sobran portadores: n·p > nᵢ²" if v["delta_EF_eV"] > 0 else ". Aquí faltan portadores: n·p < nᵢ²"))
    return b.done("Niveles de Fermi separados de electrones y huecos")


@draws("pozo_finito_1d_enlazados")
def _well(e: dict, v: dict) -> Sketch | None:
    half, deep = e["semi_ancho_a_m"], e["profundidad_v0_J"] / valor("e")
    energy, xi, eta, even = v["energia_eV"], v["xi"], v["eta"], v["es_par"] == 1
    if xi > 40:
        return None
    b, a = Board(free=True), 3.0
    b.line((-8.0, 0.0), (-a, 0.0), (-a, -deep), (a, -deep), (a, 0.0), (8.0, 0.0))
    b.line((-8.0, energy), (8.0, energy), role="soft", dash=True)
    edge = math.cos(xi) if even else math.sin(xi)

    def psi(x: float) -> float:
        u = x / a
        if abs(u) <= 1:
            return math.cos(xi * u) if even else math.sin(xi * u)
        return edge * math.exp(-eta * (abs(u) - 1)) * (1 if even or u > 0 else -1)
    b.line(*((-8 + 16 * i / 320, energy + 0.16 * deep * psi(-8 + 16 * i / 320)) for i in range(321)), role="speed")
    b.label((8.0, energy), (0.0, -1.0), f"E = {num(energy)} eV")
    span(b, (-6.6, -deep), (-6.6, 0.0), f"{num(deep)} eV")
    span(b, (-a, -1.13 * deep), (a, -1.13 * deep), f"2a = {metres(2 * half)}")
    count = int(v["numero_estados_ligados"])
    b.said.append(f"nivel {int(v['indice_estado_s']) + 1} de {count}, a {num(energy)} eV")
    b.notes.append(f"Morada, la función de onda: se sale un poco de las paredes. {'Cabe un solo nivel' if count == 1 else f'Caben {count} niveles'}")
    return b.done("Pozo de energía con una partícula atrapada")
