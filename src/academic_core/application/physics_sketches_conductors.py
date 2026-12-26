# SPDX-License-Identifier: MIT
"""Dibujos de piezas con su geometría: condensadores, dieléctricos, resistencias, bobinas y cables coaxiales."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, into, metres, num, out_of, polar, ring, span


def _power(value: float, unit: str) -> str:
    """Un valor con el prefijo que lo deja entre 1 y 1000."""
    for size, prefix in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= size:
            return f"{num(value / size)} {prefix}{unit}"
    return f"{num(value)} {unit}"


def _capped(k: float, R: float, least: float) -> float:
    """Un radio a escala, con un mínimo para que se vea."""
    return max(least, k * R)


@draws("capacitat_geometries_fonamentals")
def _capacitor(e: dict, v: dict) -> Sketch | None:
    b, kind, C = Board(), v["tipo_geometria"], f"C = {_power(v['capacidad_F'], 'F')}"
    b.said.append(C)
    if kind == "plaques_paraleles":
        b.line((-4.0, 1.0), (4.0, 1.0), (4.0, 1.3), (-4.0, 1.3), (-4.0, 1.0), role="plus", fill=True)
        b.line((-4.0, -1.0), (4.0, -1.0), (4.0, -1.3), (-4.0, -1.3), (-4.0, -1.0), role="minus", fill=True)
        for x in range(-3, 4):
            b.arrow((x, 0.9), (x, -0.9), "force", "")
        span(b, (4.7, -1.0), (4.7, 1.0), f"d = {metres(e['d'])}")
        b.text((0.0, 2.1), f"A = {num(1e4 * e['area'])} cm²", role="body")
        b.text((0.0, -2.1), C, role="body")
        b.notes.append("Las placas se ven de canto. La separación no va a la escala de su tamaño")
        return b.done("Condensador de placas paralelas")
    if kind == "esfera_aillada":
        b.circle((0.0, 0.0), 2.5, "plus")
        for a in range(0, 360, 45):
            b.arrow(polar((0.0, 0.0), 2.6, a), polar((0.0, 0.0), 4.4, a), "force", "")
        b.text((0.0, 0.0), f"R = {metres(e['R'])}", role="body")
        b.text((0.0, -5.0), C, role="body")
        b.notes.append("La otra placa está en el infinito")
        return b.done("Esfera conductora aislada")
    if not 0 < e["R1"] < e["R2"]:
        return None
    k = 4.0 / e["R2"]
    ring(b, 4.0, 4.35, "minus")
    r = _capped(k, e["R1"], 0.4)
    b.circle((0.0, 0.0), r, "plus")
    if 4.0 - r > 0.5:
        for a in range(0, 360, 45):
            b.arrow(polar((0.0, 0.0), r + 0.1, a + 22.5), polar((0.0, 0.0), 3.9, a + 22.5), "force", "")
    b.label((0.0, 0.0), (0.0, 0.2), f"R₁ = {metres(e['R1'])}")
    b.label((0.0, -4.35), (0.0, -0.6), f"R₂ = {metres(e['R2'])}")
    b.text((0.0, 5.3), C, role="body")
    if kind == "cilindric":
        b.notes.append(f"Corte de los dos cilindros, de {metres(e['L'])} de largo")
    return b.done("Condensador cilíndrico" if kind == "cilindric" else "Condensador esférico")


@draws("condensador_amb_dielectric_polaritzacio")
def _filled(e: dict, v: dict) -> Sketch | None:
    b, wired = Board(), v["regimen"] == "bateria_connectada"
    before, after = v["voltaje_inicial_V"], v["voltaje_final_V"]
    top = max(abs(before), abs(after))
    if not top:
        return None
    for x, name, volts, charge, C, U, full in ((-4.4, "Vacío", before, v["carga_inicial_nC"], v["capacidad_inicial_pF"], v["energia_inicial_nJ"], False),
                                               (4.4, f"Con κ = {num(e['kappa'])}", after, v["carga_final_nC"], v["capacidad_final_pF"], v["energia_final_nJ"], True)):
        if full:
            b.line((x - 2.6, -1.4), (x + 2.6, -1.4), (x + 2.6, 1.4), (x - 2.6, 1.4), (x - 2.6, -1.4), role="ground", fill=True)
        b.line((x - 2.6, 1.4), (x + 2.6, 1.4), (x + 2.6, 1.7), (x - 2.6, 1.7), (x - 2.6, 1.4), role="plus", fill=True)
        b.line((x - 2.6, -1.4), (x + 2.6, -1.4), (x + 2.6, -1.7), (x - 2.6, -1.7), (x - 2.6, -1.4), role="minus", fill=True)
        n = max(1, round(7 * abs(volts) / top))              # las flechas, tantas como fuerte es el campo V/d
        for j in range(n):
            at = x - 2.6 + 5.2 * (j + 1) / (n + 1)
            b.arrow((at, 1.25), (at, -1.25), "force", "")
        b.text((x, 2.6), name, role="body")
        for y, text in ((-2.6, f"C = {num(C)} pF"), (-3.5, f"V = {num(volts)} V"), (-4.4, f"Q = {num(charge)} nC"), (-5.3, f"U = {num(U)} nJ")):
            b.text((x, y), text)
        b.said.append(f"{name}: {num(C)} pF, {num(volts)} V, {num(charge)} nC y {num(U)} nJ")
    b.arrow((-1.2, 0.0), (1.2, 0.0), "soft")
    b.notes.append("Pila conectada: el voltaje no cambia y entra carga" if wired else "Pila desconectada: la carga no puede irse y baja el voltaje")
    b.notes.append("Hay más flechas donde el campo es más fuerte")
    return b.done("El condensador antes y después de meter el dieléctrico")


@draws("indicador_capacitiu_combustible")
def _gauge(e: dict, v: dict) -> Sketch | None:
    full = v["fraccion_combustible_h_H"]
    if not 0 <= full <= 1:
        return None
    b, h = Board(), 6.0 * full
    if h:
        b.line((-1.2, 0.0), (1.2, 0.0), (1.2, h), (-1.2, h), (-1.2, 0.0), role="ground", fill=True)
    b.line((-1.2, 0.0), (-1.2, 6.0), role="plus")
    b.line((1.2, 0.0), (1.2, 6.0), role="minus")
    span(b, (-2.2, 0.0), (-2.2, h), f"{num(v['porcentaje_combustible'])} %")
    b.label((1.2, 3.0), (0.6, 0.0), f"Mide {num(v['capacidad_leida_pF'])} pF")
    b.label((1.2, 0.3), (0.6, 0.0), f"Vacío, {num(v['capacidad_vacio_C0_pF'])} pF")
    b.label((1.2, 5.7), (0.6, 0.0), f"Lleno, {num(e['kappa'] * v['capacidad_vacio_C0_pF'])} pF")
    b.said.append(f"depósito al {num(v['porcentaje_combustible'])} %")
    b.notes.append("Lo mojado y lo seco son dos condensadores en paralelo: la capacidad sube en línea recta con el nivel")
    return b.done("Dos placas dentro del depósito")


@draws("escorca_dielectrica_carrega_puntual")
def _shell(e: dict, v: dict) -> Sketch | None:
    if not 0 < e["R1"] < e["R2"] or not e["Q"]:
        return None
    b, k, up = Board(), 4.0 / e["R2"], e["Q"] > 0
    r = _capped(k, e["R1"], 0.9)
    ring(b, r, 4.0, "ground")
    b.circle((0.0, 0.0), 0.35, "plus" if up else "minus")
    b.text((0.0, 0.0), "+" if up else "−", role="body")
    for a in range(0, 360, 45):                              # cargas ligadas: por dentro, del signo contrario
        b.text(polar((0.0, 0.0), r + 0.3, a), "−" if up else "+", role="minus" if up else "plus")
        b.text(polar((0.0, 0.0), 3.7, a), "+" if up else "−", role="plus" if up else "minus")
    b.label((0.0, r), (0.0, 0.8), f"V = {_power(v['V_R1_V'], 'V')}")
    b.label((0.0, 4.0), (0.0, 0.8), f"V = {_power(v['V_R2_V'], 'V')}")
    b.label((0.0, -4.0), (0.0, -0.7), f"R₁ = {metres(e['R1'])}, R₂ = {metres(e['R2'])}")
    b.said.append(f"entre las dos caras hay {_power(v['delta_V_diel_V'], 'V')}")
    b.notes.append("El dieléctrico se carga por sus dos caras con cargas que no se pueden mover: la de dentro, del signo contrario a Q")
    return b.done("Carga en el centro de una corteza dieléctrica")


@draws("resistencia_geometria_temperatura")
def _resistor(e: dict, v: dict) -> Sketch | None:
    b, R = Board(), f"R = {_power(v['resistencia_Ohm'], 'Ω')}"
    b.said.append(R)
    if e["geometria"] == "fil_longitudinal":
        b.line((-4.5, -0.6), (4.5, -0.6), (4.5, 0.6), (-4.5, 0.6), (-4.5, -0.6), role="ground", fill=True)
        b.arrow((-3.6, 0.0), (3.6, 0.0), "speed", f"I = {_power(e['I'], 'A')}", middle=True)
        span(b, (-4.5, -1.5), (4.5, -1.5), f"L = {metres(e['L'])}")
        b.text((0.0, 1.5), R, role="body")
        b.notes.append(f"Sección de {num(1e6 * e['area'])} mm², a {num(e['T'])} °C. Caen {_power(v['caiguda_potencial_V'], 'V')}")
        return b.done("Hilo con corriente a lo largo")
    if not 0 < e["R1"] < e["R2"]:
        return None
    k = 4.0 / e["R2"]
    r = _capped(k, e["R1"], 0.5)
    ring(b, r, 4.0, "ground")
    b.circle((0.0, 0.0), r, "body", fill=False)
    b.circle((0.0, 0.0), 4.0, "body", fill=False)
    for a in range(0, 360, 45):
        if 4.0 - r > 0.5:
            b.arrow(polar((0.0, 0.0), r + 0.1, a + 22.5), polar((0.0, 0.0), 3.9, a + 22.5), "speed", "")
    b.label((0.0, 0.0), (0.0, 0.2), f"R₁ = {metres(e['R1'])}")
    b.label((0.0, -4.0), (0.0, -0.6), f"R₂ = {metres(e['R2'])}")
    b.text((0.0, 5.0), R, role="body")
    b.notes.append("La corriente sale del centro hacia fuera" + (f", en {metres(e['h'])} de largo" if e["geometria"] == "cilindrica_radial" else ""))
    return b.done("Resistencia entre dos cilindros" if e["geometria"] == "cilindrica_radial" else "Resistencia entre dos esferas")


@draws("conductor_bimetal_lic_coaxial_paral_lel")
def _two_metals(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["mode"] == "serie":
        top = max(e["R1"], e["R2"])
        h1, h2 = (max(0.25, 1.8 * e[r] / top) for r in ("R1", "R2"))
        b.line((-4.5, -h1), (0.0, -h1), (0.0, h1), (-4.5, h1), (-4.5, -h1), role="ground", fill=True)
        b.line((0.0, -h2), (4.5, -h2), (4.5, h2), (0.0, h2), (0.0, -h2), role="ground", fill=True)
        for x, E, R, i in ((-2.25, v["E1_V_m"], e["R1"], "₁"), (2.25, v["E2_V_m"], e["R2"], "₂")):
            b.text((x, 2.6), f"R{i} = {metres(R)}", role="body")
            b.text((x, -2.6), f"E{i} = {num(E)} V/m")
        size = max(abs(v["E1_V_m"]), abs(v["E2_V_m"]))
        for x, E in ((-4.0, v["E1_V_m"]), (0.5, v["E2_V_m"])):
            b.arrow((x, 0.0), (x + max(0.4, 3.4 * abs(E) / size), 0.0), "force", "")
        b.said.append(f"campo de {num(v['E1_V_m'])} V/m en el primero y {num(v['E2_V_m'])} V/m en el segundo")
        b.notes.append("Pasa la misma corriente por los dos: en el más fino el campo es mayor")
        return b.done("Dos hilos de distinto grosor, uno detrás de otro")
    r = 4.0 * e["R1"] / (e["R1"] + e["gruix"])
    ring(b, r, 4.0, "ground")
    b.circle((0.0, 0.0), r, "body")
    b.text((0.0, 0.4), "I₁", role="body")
    b.text((0.0, -0.5), _power(v["I1_A"], "A"))
    b.label((0.0, 4.0), (0.0, 0.7), f"I₂ = {_power(v['I2_A'], 'A')} por el recubrimiento")
    b.label((0.0, -4.0), (0.0, -0.7), f"Radio {metres(e['R1'])} y {metres(e['gruix'])} de capa")
    b.said.append(f"{_power(v['I1_A'], 'A')} por dentro y {_power(v['I2_A'], 'A')} por fuera")
    b.notes.append("Cortado de través. El mismo campo en los dos metales: la corriente se reparte según lo que conduce cada uno")
    return b.done("Hilo recubierto de otro metal")


def _coil(b: Board, half: float, high: float, turns: int, role: str = "body", size: float = 0.22) -> None:
    for j in range(turns):
        x = -half + 2 * half * (j + 0.5) / turns
        out_of(b, (x, high), size, role)
        into(b, (x, -high), size, role)


@draws("autoinduccio_geometries_canoniques")
def _inductor(e: dict, v: dict) -> Sketch | None:
    b = Board()
    if e["tipo"] == "solenoide":
        b.line((-4.5, -1.2), (4.5, -1.2), (4.5, 1.2), (-4.5, 1.2), (-4.5, -1.2), role="ground", fill=True)
        _coil(b, 4.5, 1.5, 15)
        for y in (-0.6, 0.0, 0.6):
            b.arrow((-4.2, y), (4.2, y), "force", "")
        span(b, (-4.5, -2.4), (4.5, -2.4), f"{metres(e['l'])}")
        b.text((0.0, 2.6), f"L = {_power(v['L_H'], 'H')}", role="body")
        b.notes.append(f"Cortada a lo largo. Se dibujan 15 vueltas de {num(e['N'])}; sección de {num(1e4 * e['area'])} cm²")
        b.said.append(f"autoinducción de {_power(v['L_H'], 'H')}")
        return b.done("Bobina larga y su campo")
    inner, outer = (e["a"], e["b"]) if e["tipo"] == "toroide_rectangular" else (e["r1"], e["r2"])
    if not 0 < inner < outer:
        return None
    k = 4.0 / outer
    r = _capped(k, inner, 0.5)
    if e["tipo"] == "toroide_rectangular":
        ring(b, r, 4.0, "ground")
        for a in range(0, 360, 15):
            b.line(polar((0.0, 0.0), r - 0.15, a), polar((0.0, 0.0), 4.15, a), role="body")
        text, about = f"L = {_power(v['L_H'], 'H')}", "Bobina en forma de rosquilla, vista de frente"
        b.notes.append(f"Se dibujan 24 vueltas de {num(e['N'])}. Sección rectangular de {metres(outer - inner)} por {metres(e['H'])}")
    else:
        ring(b, 4.0, 4.3, "body")
        out_of(b, (0.0, 0.0), r, "body")
        text, about = f"L = {_power(v['L_per_metre_H_m'], 'H')} por metro", "Cable coaxial, cortado de través"
        b.notes.append("La corriente va por el centro y vuelve por la malla: solo hay campo entre los dos")
    for radius in ((r + 4.0) / 2,) if 4.0 - r < 1.6 else (r + (4.0 - r) / 3, r + 2 * (4.0 - r) / 3):
        b.circle((0.0, 0.0), radius, "force", fill=False)
        for a in (45, 225):
            b.arrow(polar((0.0, 0.0), radius, a - 3), polar((0.0, 0.0), radius, a), "force", "")
    b.label((0.0, -4.3), (0.0, -0.6), f"Radios de {metres(inner)} y {metres(outer)}")
    b.text((0.0, 5.3), text, role="body")
    b.said.append(text)
    return b.done(about)


@draws("inductancia_mutua_solenoides")
def _mutual(e: dict, v: dict) -> Sketch | None:
    big, small = max(e["r1"], e["r2"]), min(e["r1"], e["r2"])
    if small <= 0:
        return None
    b, high = Board(), 2.6
    low = min(high - 0.6, max(0.5, high * small / big))
    inner_first = e["r1"] <= e["r2"]
    _coil(b, 4.5, high, 15, "soft")
    _coil(b, 4.5, low, 15, "body", 0.18)
    b.arrow((-4.2, 0.0), (4.2, 0.0), "force", "")
    span(b, (-4.5, -high - 1.0), (4.5, -high - 1.0), metres(e["l"]))
    b.text((8.4, high), f"{num(e['N2' if inner_first else 'N1'])} vueltas, radio {metres(big)}")
    b.text((8.4, low), f"{num(e['N1' if inner_first else 'N2'])} vueltas, radio {metres(small)}")
    b.text((0.0, high + 1.0), f"M = {_power(v['M_H'], 'H')}, k = {num(v['coeficient_acoblament_k'])}", role="body")
    b.said.append(f"inducción mutua de {_power(v['M_H'], 'H')}")
    b.notes.append("Cortadas a lo largo. Solo el campo que cabe en la de dentro cruza las dos: por eso cuenta su sección, y no la de fuera")
    return b.done("Dos bobinas largas, una dentro de la otra")


@draws("cable_coaxial_energia_magnetica_densitat")
def _coax_energy(e: dict, v: dict) -> Sketch | None:
    if not 0 < e["a"] < e["b"] or not e["I"]:
        return None
    b, k = Board(), 4.0 / e["b"]
    r = _capped(k, e["a"], 0.6)
    solid = e["tipus_interior"] == "massis"
    ring(b, 4.0, 4.3, "body")
    if solid:
        b.circle((0.0, 0.0), r, "ground")
    b.circle((0.0, 0.0), r, "body", fill=False)
    (out_of if e["I"] > 0 else into)(b, (0.0, 0.0), 0.25)
    way = 1 if e["I"] > 0 else -1
    for i in range(1, 4):
        radius = r + (4.0 - r) * i / 4
        b.circle((0.0, 0.0), radius, "force", fill=False)
        b.arrow(polar((0.0, 0.0), radius, 60 - 3 * way), polar((0.0, 0.0), radius, 60), "force", "")
    inside, between = v["energia_magnetica_interna_per_L_J_m"], v["energia_magnetica_gap_per_L_J_m"]
    b.label((0.0, 4.3), (0.0, 0.7), f"Entre los dos: {_power(between, 'J')} por metro")
    b.label((0.0, -4.3), (0.0, -0.7), f"En el metal del centro: {_power(inside, 'J')} por metro" if inside else "El conductor del centro es hueco: dentro no hay campo")
    b.said.append(f"{_power(v['energia_magnetica_total_per_L_J_m'], 'J')} por metro en total")
    b.notes.append(f"Radios de {metres(e['a'])} y {metres(e['b'])}. Fuera de la malla no hay campo ni energía")
    return b.done("Energía del campo magnético en un cable coaxial")


@draws("corrent_desplacament_camp_induit_condensador", "llei_faraday_camp_induit_no_conservatiu")
def _changing(e: dict, v: dict) -> Sketch | None:
    """Lo que cambia sale del papel y lo que nace da vueltas a su alrededor: B alrededor de un E que crece, E alrededor de un B que crece."""
    electric = "R_placa" in e
    region, rate = (e["R_placa"], e["I"]) if electric else (e["R_regio"], e["dB_dt"])
    if min(region, e["r"]) <= 0 or not rate:
        return None
    b, k = Board(), 4.0 / max(region, e["r"])
    R, r = k * region, k * e["r"]
    b.circle((0.0, 0.0), R, "ground")
    step = R / 2.5
    for i in range(-2, 3):
        for j in range(-2, 3):
            if math.hypot(i, j) * step < 0.95 * R:
                out_of(b, (i * step, j * step), min(0.16, step / 4), "soft")
    b.circle((0.0, 0.0), r, "force", fill=False, dash=True)
    way = (1 if rate > 0 else -1) * (1 if electric else -1)   # Ampère-Maxwell lleva +, Faraday lleva −
    for a in (0, 120, 240):
        p = polar((0.0, 0.0), r, a)
        b.arrow(p, polar(p, 1.5, a + 90 * way), "force", (f"B = {_power(v['B_T'], 'T')}" if electric else f"E = {_power(v['E_nc_V_m'], 'V/m')}") if a == 0 else "")
    b.label((0.0, -max(R, r)), (0.0, -0.7), f"r = {metres(e['r'])}, región de {metres(region)}")
    if electric:
        b.said.append(f"campo magnético de {_power(v['B_T'], 'T')}")
        b.notes.append("Entre las placas, vistas de frente, el campo eléctrico " + ("sale del papel y crece" if rate > 0 else "sale del papel y mengua") + ": hace lo mismo que una corriente")
        return b.done("Campo magnético dentro de un condensador que se carga")
    b.said.append(f"campo eléctrico de {_power(v['E_nc_V_m'], 'V/m')} y {_power(v['FEM_modul_V'], 'V')} por vuelta entera")
    b.notes.append("El campo magnético sale del papel y " + ("crece" if rate > 0 else "mengua") + ": el eléctrico gira en el sentido que se opone a ese cambio (Lenz)")
    return b.done("Campo eléctrico que nace de un campo magnético que cambia")
