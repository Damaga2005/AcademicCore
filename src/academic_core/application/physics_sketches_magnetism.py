# SPDX-License-Identifier: MIT
"""Dibujos de campos: dipolo, condensador con dos capas, hilos, bobinas, fuerza de Lorentz e inducción."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Item, Sketch, draws, into, num, out_of, polar, ring, span
from academic_core.application.physics_fields import field_line


@draws("dipol_electric_eixos")
def _dipole(e: dict, v: dict) -> Sketch | None:
    Q, a = e["Q"], e["a"]
    x, y, z = (*e["punto"], 0.0, 0.0)[:3]
    at = math.hypot(x, y), z                                 # el dipolo va por z y hay simetría alrededor: basta un plano
    if not Q or a <= 0 or math.hypot(*at) > 14 * a:
        return None
    b, size = Board(), max(3 * a, 1.6 * math.hypot(*at))
    charges = [(Q, 0.0, a), (-Q, 0.0, -a)]
    sign = 1 if Q > 0 else -1
    for k in range(12):
        t = 2 * math.pi * (k + 0.5) / 12
        run = field_line(charges, size / 40 * math.cos(t), sign * a + size / 40 * math.sin(t), 1, size)
        if len(run) > 3:
            b.line(*run[::2], role="soft")
            mid = len(run) * 2 // 5
            b.items.append(Item("arrow", (run[mid - 1], run[mid]), "soft"))
    for q, _x, h in charges:
        b.circle((0.0, h), min(size / 28, 0.6 * a), "plus" if q > 0 else "minus")
        b.text((0.0, h), "+" if q > 0 else "−", role="body")
    E, strong = v["campo_electrico_vector_N_C"], v["campo_electrico_modulo_N_C"]
    rho = math.hypot(x, y)
    here = ((E[0] * x + E[1] * y) / rho if rho else 0.0, E[2])
    b.dot(at, "force", "P")
    if strong:
        k = 0.35 * size / strong
        b.arrow(at, (at[0] + k * here[0], at[1] + k * here[1]), "force", f"E = {num(strong)} N/C")
        b.said.append(f"campo en P de {num(strong)} N/C")
    b.notes.append("El eje del dipolo es z, hacia arriba. Las líneas marcan la dirección del campo")
    return b.done("Dipolo eléctrico, sus líneas de campo y el campo en el punto P")


@draws("condensador_multicapa_dielectrics")
def _layers(e: dict, v: dict) -> Sketch | None:
    if min(e["d1"], e["d2"], e["Q"]) <= 0:
        return None
    b, k = Board(), 6.0 / (e["d1"] + e["d2"])
    x1, x2 = k * e["d1"], 6.0
    b.line((-0.35, 0.0), (0.0, 0.0), (0.0, 6.0), (-0.35, 6.0), (-0.35, 0.0), role="plus", fill=True)
    b.line((x2, 0.0), (x2 + 0.35, 0.0), (x2 + 0.35, 6.0), (x2, 6.0), (x2, 0.0), role="minus", fill=True)
    b.line((0.0, 0.0), (x1, 0.0), (x1, 6.0), (0.0, 6.0), (0.0, 0.0), role="ground", fill=True)
    b.line((x1, 0.0), (x2, 0.0), (x2, 6.0), (x1, 6.0), role="ground")
    top = max(v["camps_E_V_m"])
    for i, (lo, hi, eps, field) in enumerate(((0.0, x1, e["eps_r1"], v["camps_E_V_m"][0]), (x1, x2, e["eps_r2"], v["camps_E_V_m"][1])), 1):
        mid = (lo + hi) / 2
        b.text((mid, 7.6 if i == 1 else 6.8), f"εᵣ = {num(eps)}, {num(1e3 * (hi - lo) / k)} mm")
        n = max(1, round(5 * field / top))                   # más flechas donde el campo es más fuerte
        for j in range(n):
            y = 6.0 * (j + 1) / (n + 1)
            b.arrow((lo + 0.12 * (hi - lo), y), (hi - 0.12 * (hi - lo), y), "force", "")
        b.text((mid, -0.7 if i == 1 else -1.5), f"E{'₁₂'[i - 1]} = {num(field)} V/m")
        b.said.append(f"capa {i}: campo de {num(field)} V/m")
    b.notes.append("Hay más flechas donde el campo es más fuerte. Los grosores están a escala")
    return b.done("Condensador plano con dos capas de dieléctrico")


@draws("camp_fil_rectilini_i_espira_poligonal")
def _wire(e: dict, v: dict) -> Sketch | None:
    b, I = Board(), e["I"]
    mode = e["mode"]
    if mode == "fil_infinit":
        (out_of if I > 0 else into)(b, (0.0, 0.0), 0.35)
        b.text((0.0, -0.9), f"I = {num(abs(I))} A")
        way = 1 if I > 0 else -1
        for r in (1.7, 3.0, 4.6):
            b.circle((0.0, 0.0), r, "ray", fill=False)
            for a in (90, 210, 330) if r != 3.0 else (150, 270):
                p = polar((0.0, 0.0), r, a)
                b.items.append(Item("arrow", (polar(p, 0.05, a - 90 * way), p), "ray"))
        p = (3.0, 0.0)
        b.line((0.35, 0.0), p, role="soft", dash=True)
        b.dot(p, "force")
        b.arrow(p, (3.0, 2.2 * way), "force", f"B = {num(1e6 * abs(v['B_T']))} µT")
        b.text((1.75, 0.45), f"{num(100 * e['R'])} cm")
        b.notes.append("El hilo se ve de punta: la corriente " + ("sale del papel" if I > 0 else "entra en el papel"))
        b.said.append(f"campo de {num(1e6 * abs(v['B_T']))} microteslas")
        return b.done("Hilo recto largo y las líneas de su campo magnético")
    if mode == "segment":
        t1, t2 = e["theta1_deg"], e["theta2_deg"]
        if not max(abs(t1), abs(t2)) < 80 or t1 == t2:
            return None
        d = 3.0
        p = (d, 0.0)
        y1, y2 = (d * math.tan(math.radians(t)) for t in (t1, t2))
        b.line((0.0, y1), (0.0, y2))
        b.arrow((0.0, y1), (0.0, y1 + 0.6 * (y2 - y1)), "speed", f"I = {num(I)} A", middle=True)
        for y, t in ((y1, t1), (y2, t2)):
            b.line(p, (0.0, y), role="soft", dash=True)
            b.angle(p, 0.9, 180, 180 - t, f"{num(t)}°")
        b.line(p, (0.0, 0.0), role="soft")
        b.dot(p, "force", f"B = {num(1e6 * abs(v['B_T']))} µT")
        b.said.append(f"campo de {num(1e6 * abs(v['B_T']))} microteslas")
        b.notes.append("El campo es perpendicular al papel en ese punto. Los ángulos se miden desde la perpendicular al hilo")
        return b.done("Tramo recto de hilo y un punto a su lado")
    n = 4 if mode == "espira_quadrada" else int(e["N"])
    if not 3 <= n <= 60:
        return None
    turn = 90 - 180 / n
    corners = [polar((0.0, 0.0), 4.0, turn + 360 * k / n) for k in range(n + 1)]
    b.line(*corners)
    way = 1 if I > 0 else -1
    a, c = corners[1], corners[2]
    b.arrow(*((a, c) if way > 0 else (c, a)), "speed", f"I = {num(abs(I))} A", middle=True)
    total = v["B_total_T"] if mode == "espira_quadrada" else v["B_poligon_T"]
    (out_of if way > 0 else into)(b, (0.0, 0.0), 0.35, "force")
    b.text((0.0, -1.0), f"B = {num(1e6 * abs(total))} µT")
    b.said.append(f"campo en el centro de {num(1e6 * abs(total))} microteslas")
    b.notes.append("En el centro, el campo " + ("sale del papel" if way > 0 else "entra en el papel"))
    return b.done(f"Espira de {n} lados y el campo en su centro")


@draws("forca_entre_fils_paral_lels_i_balanca_corrent")
def _two_wires(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["mode"] == "dos_fils":
        I1, I2 = e["I1"], e["I2"]
        if not I1 or not I2:
            return None
        pull = v["tipus_interaccio_atraccio"]
        for x, I, name in ((-2.5, I1, "I₁"), (2.5, I2, "I₂")):
            b.line((x, -4.0), (x, 4.0))
            b.arrow((x, -1.0), (x, 1.6) if I > 0 else (x, -3.4), "speed", f"{name} = {num(abs(I))} A")
            inward = (1 if x < 0 else -1) * (1 if pull else -1)
            b.arrow((x, 2.7), (x + 1.9 * inward, 2.7), "force", "F")
        span(b, (-2.5, -3.7), (2.5, -3.7), f"{num(1e3 * e['distancia'])} mm")
        b.said.append(f"se {'atraen' if pull else 'repelen'} con {num(abs(v['F_total_N']))} N")
        b.notes.append(f"{'Mismo sentido: se atraen' if pull else 'Sentidos contrarios: se repelen'}, con {num(abs(v['F_total_N']))} N cada uno")
        return b.done("Dos hilos paralelos con corriente")
    b.line((-5.0, 0.0), (5.0, 0.0))
    b.line((-4.0, 2.2), (4.0, 2.2))
    b.arrow((-4.6, 0.0), (-1.0, 0.0), "speed", f"I = {num(abs(e['I']))} A")
    b.arrow((3.6, 2.2), (0.4, 2.2), "speed", "I")
    b.arrow((2.6, 2.2), (2.6, 4.4), "force", f"F = {num(1e3 * v['forca_repulsio_N'])} mN")
    b.arrow((-2.6, 2.2), (-2.6, 0.5), "weight", f"mg, m = {num(v['massa_equilibri_g'])} g")
    span(b, (5.6, 0.0), (5.6, 2.2), f"{num(1e3 * e['distancia'])} mm")
    b.said.append(f"aguanta {num(v['massa_equilibri_g'])} g")
    return b.done("Balanza de corriente: el hilo de arriba flota porque los dos se repelen")


@draws("llei_ampere_geometries_simetriques")
def _ampere(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["tipo"] == "fil_cilindric":
        R, r = e["R"], e["r"]
        if min(R, r) <= 0:
            return None
        k = 4.0 / max(R, r)
        b.circle((0.0, 0.0), k * R, "ground")
        out_of(b, (0.0, 0.0), 0.12)
        b.text((0.0, k * R + 0.6 if r < R else -k * R - 0.6), f"R = {num(1e3 * R)} mm")
    elif e["tipo"] == "toroide":
        R, r = e["b"], e["r"]
        if not 0 < e["a"] < R or r <= 0:
            return None
        k = 4.0 / max(R, r)
        ring(b, k * e["a"], k * R, "ground")
        for j in range(36):
            b.line(polar((0.0, 0.0), k * e["a"], 10 * j), polar((0.0, 0.0), k * R, 10 * j), role="soft")
    elif e["tipo"] == "lamina_plana":
        if not e["js"]:
            return None
        way = 1 if e["js"] > 0 else -1                       # corriente que sale: por encima, el campo va a la izquierda
        for j in range(-4, 5):
            (out_of if way > 0 else into)(b, (1.2 * j, 0.0), 0.3)
        b.line((-5.6, 0.0), (5.6, 0.0), role="soft")
        for y in (1.4, 2.8):
            for x in (-3.4, 0.6, 4.6):
                b.arrow((x, y), (x - 2.4 * way, y), "force", f"B = {num(1e6 * abs(v['B_T']))} µT" if (x, y) == (0.6, 2.8) else "")
                b.arrow((x - 2.4 * way, -y), (x, -y), "force", "")
        b.line((-1.8, -2.1), (1.8, -2.1), (1.8, 2.1), (-1.8, 2.1), (-1.8, -2.1), role="soft", dash=True)
        b.said.append(f"campo de {num(1e6 * abs(v['B_T']))} microteslas a los dos lados, en sentidos contrarios")
        b.notes.append("A trazos, el camino de la ley de Ampère. El campo no depende de la distancia mientras la lámina se vea muy grande")
        return b.done("Lámina con corriente, vista de canto")
    else:
        return None
    b.circle((0.0, 0.0), k * r, "ray", fill=False, dash=True)
    p = polar((0.0, 0.0), k * r, 0)
    b.dot(p, "force")
    if v["B_T"]:
        b.arrow(p, (p[0], 2.6 if e["I"] > 0 else -2.6), "force", f"B = {num(1e6 * abs(v['B_T']))} µT")
    b.arrow((0.0, 0.0), polar((0.0, 0.0), k * r, 215), "soft", f"r = {num(1e3 * r)} mm", middle=True)
    b.said.append(f"campo de {num(1e6 * abs(v['B_T']))} microteslas a {num(1e3 * r)} mm")
    b.notes.append("A trazos, el camino de la ley de Ampère: el campo tiene el mismo valor en todo él")
    return b.done("Conductor cilíndrico visto de frente" if e["tipo"] == "fil_cilindric" else "Bobina en forma de rosquilla, vista de frente")


@draws("solenoide_camp_interior_i_extrems")
def _solenoid(e: dict, v: dict) -> Sketch | None:
    L, R = e["L"], e["R"]
    if min(L, R) <= 0 or not e["I"]:
        return None
    b = Board()
    k = 9.0 / L
    h = min(3.0, max(1.3, k * R))
    n = 15
    for j in range(n):
        x = -4.5 + 9.0 * (j + 0.5) / n
        (out_of if e["I"] > 0 else into)(b, (x, h), 0.24)
        (into if e["I"] > 0 else out_of)(b, (x, -h), 0.24)
    way = 1 if e["I"] > 0 else -1                            # arriba sale y abajo entra: por la mano derecha, B va a la derecha
    for y in (-0.45 * h, 0.0, 0.45 * h):
        b.arrow((-4.2 * way, y), (4.2 * way, y), "force", "")
    z = k * e["z"]
    if abs(z) <= 9:
        b.dot((z, 0.0), "speed")
        b.text((z, h + 1.0), f"B en el punto = {num(1e3 * abs(v['B_z_T']))} mT", role="body")
    span(b, (-4.5, -h - 1.0), (4.5, -h - 1.0), f"L = {num(100 * L)} cm")
    span(b, (5.3, 0.0), (5.3, h), "")
    b.text((7.0, h / 2), f"R = {num(100 * R)} cm")
    b.said.append(f"campo en el punto de {num(1e3 * abs(v['B_z_T']))} mT; en el centro, {num(1e3 * abs(v['B_centro_T']))} mT, y en los extremos, {num(1e3 * abs(v['B_extremo_T']))} mT")
    b.notes.append(f"Cortado a lo largo. Se dibujan 15 vueltas de {num(e['N'])}" + ("" if abs(h - k * R) < 1e-9 else "; el radio no va a escala"))
    return b.done("Solenoide y su campo por dentro")


def _charge_force(e: dict, v: dict) -> Sketch | None:
    """El plano del papel es el de la velocidad y el campo, con B hacia la derecha: la fuerza sale o entra."""
    q, u, f = e["q"], (*e["v_vec"], 0.0, 0.0)[:3], (*e["B_vec"], 0.0, 0.0)[:3]
    speed, field = math.hypot(*u), math.hypot(*f)
    if not q or not speed or not field:
        return None
    th = math.degrees(math.acos(max(-1.0, min(1.0, sum(a * c for a, c in zip(u, f, strict=True)) / speed / field))))
    b = Board()
    for y in (-2.4, -0.8, 0.8, 2.4):
        b.arrow((-5.0, y), (5.0, y), "ray", f"B = {num(1e3 * field)} mT" if y == 2.4 else "")
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 3.6, th), "speed", f"v = {num(speed / 1e3)} km/s")
    b.angle((0.0, 0.0), 1.1, 0, th, f"{num(th)}°")
    if v["F_modul_N"] <= 1e-12 * abs(q) * speed * field:
        b.dot((0.0, 0.0), "plus" if q > 0 else "minus")
        b.notes.append("Va en la dirección del campo: no hay fuerza")
        return b.done("Partícula que se mueve a lo largo de un campo magnético")
    enters = q > 0                                           # v × B, con v por encima de B: hacia dentro
    (into if enters else out_of)(b, (0.0, 0.0), 0.32, "force")
    b.text((1.2, -1.6), f"F = {num(v['F_modul_N'])} N")
    b.said.append(f"fuerza de {num(v['F_modul_N'])} N, con {num(th)} grados entre la velocidad y el campo")
    b.notes.append("El papel es el plano de la velocidad y el campo. La fuerza es perpendicular: " + ("entra" if enters else "sale"))
    b.notes.append("Da vueltas alrededor de las líneas de campo" + ("" if abs(th - 90) < 1e-6 else " y a la vez avanza a lo largo de ellas: una hélice"))
    return b.done(f"Partícula con carga {'positiva' if q > 0 else 'negativa'} dentro de un campo magnético")


@draws("forca_lorentz_particula_i_fil")
def _wire_force(e: dict, v: dict) -> Sketch | None:
    if e["mode"] == "particula" or e["mode"] == "particula_con_masa" and not any(e["E_vec"]):
        return _charge_force(e, v)
    if e["mode"] != "fil" or min(abs(e["I"]), abs(e["B"]), e["L"]) <= 0 or not 0 < e["theta_deg"] < 180:
        return None
    b, th = Board(), e["theta_deg"]
    for y in (-2.4, -0.8, 0.8, 2.4):
        b.arrow((-5.0, y), (5.0, y), "ray", "B" if y == 2.4 else "")
    a, c = polar((0.0, 0.0), 3.6, th + 180), polar((0.0, 0.0), 3.6, th)
    b.line(a, c)
    b.arrow(polar((0.0, 0.0), 0.6, th), polar((0.0, 0.0), 2.6, th), "speed", f"I = {num(abs(e['I']))} A")
    b.angle((0.0, 0.0), 0.9, 0, th, f"{num(th)}°")
    enters = e["I"] * e["B"] > 0                             # I × B, con I por encima de B: hacia dentro
    (into if enters else out_of)(b, (0.0, 0.0), 0.3, "force")
    b.text((0.9, -1.6), f"F = {num(abs(v['F_modul_N']))} N")
    b.said.append(f"fuerza de {num(abs(v['F_modul_N']))} N")
    b.notes.append("La fuerza es perpendicular al papel: " + ("entra" if enters else "sale"))
    return b.done("Hilo con corriente dentro de un campo magnético")


@draws("fem_moviment_vareta_rails_frenat")
def _rails(e: dict, v: dict) -> Sketch | None:
    if min(e["B"], e["l"], e["v"], e["R"]) <= 0:
        return None
    b = Board()
    for x in range(-3, 5):
        for y in (-1.5, 0.0, 1.5):
            b.text((1.4 * x + 0.3, y), "×")
    b.line((5.6, 2.4), (-5.0, 2.4), (-5.0, 1.1), role="body")
    b.line((-5.0, -1.1), (-5.0, -2.4), (5.6, -2.4))
    b.line((-5.0, 1.1), *((-5.0 + (0.3 if j % 2 else -0.3), 1.1 - 2.2 * (j + 0.5) / 6) for j in range(6)), (-5.0, -1.1))
    b.text((-3.6, 0.7), f"{num(e['R'])} Ω", role="body")
    b.line((2.4, 3.0), (2.4, -3.0), role="friction")
    b.arrow((2.4, 0.7), (5.0, 0.7), "speed", f"v = {num(e['v'])} m/s")
    b.arrow((2.4, -0.7), (0.4, -0.7), "force", f"F = {num(1e3 * v['forca_frenat_N'])} mN")
    b.arrow((1.4, 2.4), (-1.6, 2.4), "normal", f"I = {num(1e3 * v['corrent_A'])} mA", middle=True)
    span(b, (6.4, -2.4), (6.4, 2.4), f"{num(100 * e['l'])} cm")
    b.said += [f"fem de {num(v['fem_V'])} V", f"corriente de {num(1e3 * v['corrent_A'])} mA", f"fuerza que frena de {num(1e3 * v['forca_frenat_N'])} mN"]
    b.notes.append("Las × son el campo B, que entra en el papel. La corriente sale de forma que la fuerza frena la varilla")
    return b.done("Varilla que se mueve sobre dos raíles unidos por una resistencia")


@draws("espectrometre_masses_separacio_isotops")
def _spectrometer(e: dict, v: dict) -> Sketch | None:
    r1, r2 = sorted((v["r1_m"], v["r2_m"]))
    if r1 <= 0 or r1 == r2:
        return None
    b, k = Board(), 4.0 / r2
    shown1 = min(k * r1, 4.0 * 0.86)                         # si casi coinciden, se separan para que se vean
    names = (shown1, shown1 - 0.6), (4.0, 4.7)
    mark = "•" if e["q"] > 0 else "×"                        # una carga positiva que sube gira a la derecha si B sale del papel
    for x in range(0, 9):
        for y in range(1, 5):
            at = 1.05 * x, 1.05 * y
            if all(abs(at[0] - px) > 0.8 or abs(at[1] - py) > 0.8 for px, py in names):
                b.text(at, mark)
    b.line((-0.8, 0.0), (9.0, 0.0), role="ground")
    for r, role in ((shown1, "ray"), (4.0, "speed")):
        b.line(*((r - r * math.cos(math.radians(t)), r * math.sin(math.radians(t))) for t in range(0, 181, 4)), role=role)
        b.dot((2 * r, 0.0), role)
    b.arrow((0.0, -2.4), (0.0, 0.0), "force", f"{num(e['Delta_V'] / 1e3)} kV", middle=True)
    small, large = ("m₁", "m₂") if v["r1_m"] < v["r2_m"] else ("m₂", "m₁")
    b.text(names[0], small, role="body")
    b.text(names[1], large, role="body")
    span(b, (2 * shown1, -0.8), (8.0, -0.8), f"{num(v['separacio_impacte_detector_mm'])} mm")
    b.said.append(f"llegan separados {num(v['separacio_impacte_detector_mm'])} mm")
    b.notes.append(f"Las {mark} son el campo B, que {'sale del' if e['q'] > 0 else 'entra en el'} papel" + ("" if shown1 == k * r1 else ". La separación está exagerada: los radios casi coinciden"))
    return b.done("Dos iones que dan media vuelta en un campo magnético y llegan al detector")


@draws("espira_circular_i_bobina_helmholtz")
def _loop(e: dict, v: dict) -> Sketch | None:
    R = e["R"]
    if R <= 0 or not e["I"] or abs(e["z"]) > 4 * R:
        return None
    b, k = Board(), 3.0 / R
    places = (-1.5, 1.5) if e["helmholtz"] else (0.0,)      # separadas un radio
    for x in places:
        (out_of if e["I"] > 0 else into)(b, (x, 3.0), 0.28)
        (into if e["I"] > 0 else out_of)(b, (x, -3.0), 0.28)
        b.line((x, 2.72), (x, -2.72), role="soft", dash=True)
    z = k * e["z"]
    lo, hi = min(-5.0, z - 1.5), max(5.0, z + 1.5)
    b.line((lo, 0.0), (hi, 0.0), role="soft", dash=True)
    way = 1 if e["I"] > 0 else -1
    b.dot((z, 0.0), "force")
    b.arrow((z, 0.0), (z + 2.6 * way, 0.0), "force", f"B = {num(1e3 * abs(v['B_eix_T']))} mT")
    b.arrow((places[-1], 0.0), (places[-1], 2.7), "soft", f"R = {num(100 * R)} cm", middle=True)
    b.said.append(f"campo de {num(1e3 * abs(v['B_eix_T']))} mT en el eje")
    b.notes.append(f"Vista de lado: arriba la corriente {'sale del' if e['I'] > 0 else 'entra en el'} papel y abajo {'entra' if e['I'] > 0 else 'sale'}")
    return b.done("Par de bobinas de Helmholtz" if e["helmholtz"] else f"Bobina circular de {num(e['N'])} vueltas y el campo en su eje")
