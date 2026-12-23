# SPDX-License-Identifier: MIT
"""Dibujos de rotación, sólidos y estática en el espacio."""

from __future__ import annotations

import math

from academic_core.application.physics_board import Board, Sketch, draws, num, polar, ring, span, sub

_SCALES = "La velocidad y la aceleración tienen escalas distintas"


@draws("calculadora_moviment_circular_mcu_mcua")
def _circular(e: dict, v: dict) -> Sketch | None:
    steady = v["modo"] == "mcu"
    w = v["omega_rad_s"] if steady else v["omega_final_rad_s"]
    if e["radio_m"] <= 0:
        return None
    b = Board()
    at = math.remainder(v["theta_actual_deg"] if steady else v["theta_final_deg"], 360)
    p = polar((0.0, 0.0), 4, at)
    b.circle((0.0, 0.0), 4, "soft", fill=False)
    b.line((0.0, 0.0), (4.0, 0.0), role="soft", dash=True)
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 4, at + 120), "soft", f"R = {num(e['radio_m'])} m", middle=True)
    b.line((0.0, 0.0), p, role="soft")
    if abs(at) > 25:
        b.angle((0.0, 0.0), 0.8, 0, at, f"{num(at)}°")
    b.circle(p, 0.25)
    b.vectors("m/s", 3.2, (p, at + 90, math.copysign(v["v_lineal_m_s"], w) if w else 0.0, "speed", "v"))
    inward = v["aceleracion_centripeta_m_s2"] if steady else v["aceleracion_normal_m_s2"]
    b.vectors("m/s²", 2.4, (p, at + 180, inward, "force", "aₙ"), *(() if steady else ((p, at + 90, v["aceleracion_tangencial_m_s2"], "friction", "aₜ"),)))
    b.notes.append(_SCALES)
    return b.done(f"Punto que gira {'a velocidad constante' if steady else 'cada vez a otra velocidad'}, en t = {num(e['t'])} s")


@draws("despegue_cupula_esferica")
def _dome(e: dict, v: dict) -> Sketch:
    b, R = Board(), 6.0
    th = v["angulo_despegue_grados"]
    b.line((-1.15 * R, 0.0), *(polar((0.0, 0.0), R, 180 - 3 * i) for i in range(61)), (1.15 * R, 0.0), role="ground", fill=True)
    b.line((0.0, 0.0), (0.0, R), role="soft", dash=True)
    p = polar((0.0, 0.0), R + 0.25, 90 - th)
    b.line((0.0, 0.0), p, role="soft", dash=True)
    b.angle((0.0, 0.0), 1.4, 90, 90 - th, f"{num(th)}°")
    b.arrow((0.0, 0.0), polar((0.0, 0.0), R, 150), "soft", f"R = {num(e['R'])} m", middle=True)
    b.circle((0.0, R + 0.25), 0.25, "soft")
    b.circle(p, 0.25)
    b.vectors("m/s", 3.0, (p, -th, v["velocidad_despegue_m_s"], "speed", "v"))
    b.vectors("N", 2.6, (p, -90, e["m"] * e["g"], "weight", "mg"))
    b.notes.append("En ese punto la normal vale cero: el peso solo ya no basta para seguir la curva")
    return b.done(f"Cuerpo que resbala por una cúpula lisa y se separa a {num(th)} grados de lo alto")


@draws("rotacion_radio_variable")
def _pull(e: dict, v: dict) -> Sketch | None:
    big = max(e["R1"], e["R2"])
    if min(e["R1"], e["R2"]) <= 0:
        return None
    b, k = Board(), 4 / big
    b.dot((0.0, 0.0))
    speeds = []
    for R, angle, speed, i in ((e["R1"], 60, v["v1"], 1), (e["R2"], 200, v["v2"], 2)):
        p = polar((0.0, 0.0), k * R, angle)
        b.circle((0.0, 0.0), k * R, "ray" if i == 2 else "soft", fill=False, dash=i == 1)
        b.arrow((0.0, 0.0), p, "body", f"R{sub(i)} = {num(R)} m", middle=True)
        b.circle(p, 0.25)
        speeds.append((p, angle + 90, speed, "speed", f"v{sub(i)}"))
    b.vectors("m/s", 3.6, *speeds)
    b.notes.append("La cuerda tira hacia el centro: no hace momento, y m·R²·ω no cambia")
    return b.done(f"Cuerpo que gira atado a una cuerda, con radio {num(e['R1'])} m y después {num(e['R2'])} m")


@draws("cilindro_deslizamiento_a_rodadura")
def _skid(e: dict, v: dict) -> Sketch | None:
    if e["v0"] <= 0 or v["distancia_deslizada_m"] <= 0:
        return None
    b = Board()
    b.line((-2.0, 0.0), (15.0, 0.0), role="ground")
    top = e["v0"]
    for x, speed, title in ((0.0, e["v0"], "Desliza"), (9.0, v["velocidad_rodadura_final_m_s"], f"Ya rueda, ω = {num(v['velocidad_angular_final_rad_s'])} rad/s")):
        c = (x, 1.0)
        b.circle(c, 1.0, fill=e["tipo"] not in ("anillo", "esfera_hueca"))
        b.arrow(c, (x + 4.0 * speed / top, 1.0), "speed", f"{num(speed)} m/s")
        b.text((x, 2.8), title)
        b.said.append(f"{title.lower()} a {num(speed)} m/s")
    b.arrow((0.0, 0.0), (-1.8, 0.0), "friction", "Fr")
    b.arrow(*(polar((9.0, 1.0), 0.6, a) for a in (150, 40)), "soft", "")
    span(b, (0.0, -1.0), (9.0, -1.0), f"{num(v['distancia_deslizada_m'])} m en {num(v['tiempo_hasta_rodadura_s'])} s")
    b.notes.append("El tamaño del cuerpo y la distancia tienen escalas distintas")
    return b.done("Cuerpo redondo que se lanza sin girar y acaba rodando")


@draws("frenado_zapata_cilindro")
def _brake(e: dict, v: dict) -> Sketch:
    b = Board()
    b.circle((0.0, 0.0), 3.0)
    b.dot((0.0, 0.0))
    b.arrow((0.0, 0.0), polar((0.0, 0.0), 3.0, 200), "soft", f"R = {num(e['R'])} m", middle=True)
    b.line((3.0, -0.9), (3.9, -0.9), (3.9, 0.9), (3.0, 0.9), (3.0, -0.9), role="ground", fill=True)
    b.arrow(polar((0.0, 0.0), 3.5, 60), polar((0.0, 0.0), 3.5, 100), "speed", f"{num(e['rpm'])} rpm")
    b.vectors("N", 3.0, ((6.9, 0.0), 180, e["F"], "force", "F"))
    size = 3.0 * min(1.0, max(0.25, e["mu"]))
    b.arrow((3.0, 0.0), (3.0, -size - 0.9), "friction", f"Fr = {num(v['fuerza_friccion_Fr_N'])} N")
    b.said.append(f"rozamiento {num(v['fuerza_friccion_Fr_N'])} N, {num(v['tiempo_frenado_segundos'])} s y {num(v['numero_vueltas'])} vueltas hasta parar")
    return b.done("Cilindro que gira y una zapata que lo frena")


@draws("momento_inercia_geometrias")
def _inertia(e: dict, v: dict) -> Sketch | None:
    kind, b = e["tipo"], Board()
    if any(e.get(k, 1.0) <= 0 for k in ("R", "R1", "R2", "L", "a", "b")):
        return None
    axis = "El eje sale del papel, por el centro"
    if kind in ("esfera_maciza", "esfera_hueca", "disco_diametro"):
        if kind == "esfera_hueca":
            ring(b, 2.8, 3.0)
        else:
            b.circle((0.0, 0.0), 3.0)
        b.line((0.0, -4.0), (0.0, 4.0), role="force", dash=True)
        b.arrow((0.0, 0.0), (3.0, 0.0), "soft", f"R = {num(e['R'])} m")
        axis = "El eje es la línea a trazos"
    elif kind in ("cilindro_macizo_eje", "disco_eje", "corteza_cilindrica", "cilindro_hueco"):
        R = e["R2"] if kind == "cilindro_hueco" else e["R"]
        if kind == "cilindro_hueco" and not e["R1"] < R:
            return None
        if kind == "cilindro_hueco":
            ring(b, 3.0 * e["R1"] / R, 3.0)
        else:
            b.circle((0.0, 0.0), 3.0, fill=kind != "corteza_cilindrica")
        b.arrow((0.0, 0.0), polar((0.0, 0.0), 3.0, 20), "soft", f"{'R₂' if kind == 'cilindro_hueco' else 'R'} = {num(R)} m")
        if kind == "cilindro_hueco":
            b.arrow((0.0, 0.0), polar((0.0, 0.0), 3.0 * e["R1"] / R, 200), "soft", f"R₁ = {num(e['R1'])} m")
        b.dot((0.0, 0.0), "force")
    elif kind in ("cilindro_macizo_transversal", "barra_centro", "barra_extremo"):
        long = 8.0
        thick = min(3.0, long * e["R"] / e["L"]) if "R" in e and "L" in e else 0.18
        b.line((-long / 2, -thick), (long / 2, -thick), (long / 2, thick), (-long / 2, thick), (-long / 2, -thick), fill=True)
        x = -long / 2 if kind == "barra_extremo" else 0.0
        b.line((x, -thick - 1.4), (x, thick + 1.4), role="force", dash=True)
        span(b, (-long / 2, -thick - 0.8), (long / 2, -thick - 0.8), f"L = {num(e['L'])} m")
        if kind == "cilindro_macizo_transversal":
            b.arrow((long / 4, 0.0), (long / 4, thick), "soft", f"R = {num(e['R'])} m")
        axis = "El eje es la línea a trazos"
    elif kind == "lamina_delgada":
        k = 6.0 / max(e["a"], e["b"])
        x, y = k * e["a"] / 2, k * e["b"] / 2
        b.line((-x, -y), (x, -y), (x, y), (-x, y), (-x, -y), fill=True)
        b.dot((0.0, 0.0), "force")
        span(b, (-x, -y - 0.7), (x, -y - 0.7), f"a = {num(e['a'])} m")
        span(b, (x + 0.7, -y), (x + 0.7, y), f"b = {num(e['b'])} m")
    elif kind == "cono_eje":
        b.line((-2.4, -2.6), (2.4, -2.6), (0.0, 3.2), (-2.4, -2.6), fill=True)
        b.line((0.0, -3.6), (0.0, 4.2), role="force", dash=True)
        b.arrow((0.0, -2.6), (2.4, -2.6), "soft", f"R = {num(e['R'])} m")
        b.notes.append("La altura del cono es de muestra: no cambia el resultado")
        axis = "El eje es la línea a trazos"
    else:
        return None
    b.notes.insert(0, axis)
    b.said.append(f"I = {num(v['momento_inercia_I'])} kg·m²")
    return b.done("El cuerpo y el eje alrededor del que gira")


@draws("teorema_steiner")
def _steiner(e: dict, v: dict) -> Sketch | None:
    if e["d"] <= 0:
        return None
    b = Board()
    b.line(*((3.2 * math.cos(t := 2 * math.pi * k / 60) + 0.5 * math.cos(2 * t), 1.9 * math.sin(t) + 0.3 * math.sin(2 * t)) for k in range(61)), fill=True)
    for x, text in ((0.0, "Centro de masas"), (4.6, "Eje O")):
        b.line((x, -3.4), (x, 3.0), role="force" if x else "soft", dash=True)
        b.dot((x, 0.0), "force" if x else "body")
        b.text((x, 3.5), text)
    span(b, (0.0, -2.8), (4.6, -2.8), f"d = {num(e['d'])} m")
    b.said.append(f"I respecto al eje O = {num(v['I_O'])} kg·m²")
    b.notes.append("La forma del cuerpo es de muestra: solo cuentan su masa, su I y la distancia entre los ejes")
    return b.done("Un cuerpo, el eje por su centro de masas y otro paralelo")


@draws("centro_de_masas_discreto")
def _center(e: dict, v: dict) -> Sketch | None:
    places = [(*p["r"], 0.0, 0.0)[:3] for p in e["particulas"]]
    if any(p[2] for p in places) or len(places) > 10:
        return None
    b = Board()
    top = max(p["m"] for p in e["particulas"])
    size = max(max(p[k] for p in places) - min(p[k] for p in places) for k in (0, 1))
    if size <= 0 or top <= 0:
        return None
    for i, (p, at) in enumerate(zip(e["particulas"], places, strict=True), 1):
        b.circle(at[:2], 0.05 * size * (p["m"] / top) ** (1 / 3))
        b.text((at[0], at[1] - 0.12 * size), f"m{sub(i)} = {num(p['m'])} kg")
    c = v["r_CM"]
    b.line(*(q[:2] for q in places), role="soft", dash=True)
    b.dot((c[0], c[1]), "force", f"CM ({num(c[0])}; {num(c[1])}) m")
    b.said.append(f"centro de masas en ({num(c[0])}; {num(c[1])}) m")
    return b.done("Varias masas y su centro de masas")


@draws("elasticidad_deformacion")
def _strain(e: dict, v: dict) -> Sketch | None:
    b = Board()
    b.line((0.0, -2.4), (0.0, 2.4), role="ground")
    for k in range(8):
        b.line((0.0, -2.2 + 0.6 * k), (-0.5, -2.6 + 0.6 * k), role="ground")
    if e["modo"] == "traccion":
        grow = 0.9 if e["N"] >= 0 else -0.9
        b.line((0.0, -0.6), (8.0, -0.6), (8.0, 0.6), (0.0, 0.6), (0.0, -0.6), fill=True)
        b.line((8.0, -0.55), (8.0 + grow, -0.55), (8.0 + grow, 0.55), (8.0, 0.55), role="soft", dash=True)
        start = 8.0 + max(grow, 0.0) + 0.1
        b.arrow(*(((start, 0.0), (start + 2.2, 0.0)) if e["N"] >= 0 else ((start + 2.2, 0.0), (start, 0.0))), "force", f"N = {num(abs(e['N']))} N")
        span(b, (0.0, -1.5), (8.0, -1.5), f"L = {num(e['L_m'])} m")
        b.text((8.0 + grow / 2, 1.4), f"ΔL = {num(1e3 * v['alargamiento_m'])} mm")
        b.notes.append("El alargamiento está muy exagerado")
        return b.done("Barra sujeta por un extremo de la que se tira")
    if e["modo"] == "torsion":
        turn = math.degrees(v["angulo_giro_rad"])
        shown = math.copysign(min(max(abs(turn), 12.0), 80.0), turn)

        def rim(x: float, a: float) -> tuple[float, float]:      # un punto del borde, con el cilindro visto un poco de lado
            return max(0.0, x + 0.5 * math.cos(math.radians(a))), 1.6 * math.sin(math.radians(a))
        b.line((0.0, 1.6), (8.0, 1.6))
        b.line((0.0, -1.6), (8.0, -1.6))
        b.line(*(rim(8.0, a) for a in range(0, 361, 10)), fill=True)
        b.line((0.0, 0.0), (8.0, 0.0), role="soft", dash=True)
        b.line(*(rim(8.0 * k / 20, 180.0 + shown * k / 20) for k in range(21)), role="force")
        b.line((8.0, 0.0), rim(8.0, 180.0), role="soft", dash=True)
        b.line((8.0, 0.0), rim(8.0, 180.0 + shown), role="force")
        b.label((8.6, 0.0), (1.0, 0.0), f"{num(turn)}°")
        b.label((4.0, 1.6), (0.0, 1.0), f"par de {num(e['torque_N_m'])} N·m")
        span(b, (0.0, -2.9), (8.0, -2.9), f"L = {num(e['L_m'])} m")
        b.said.append(f"el extremo gira {num(turn)} grados")
        b.notes.append("El giro está exagerado" if abs(shown) > abs(turn) + 1e-9 else "La raya azul era recta antes de torcerlo")
        return b.done("Eje sujeto por un extremo que se retuerce por el otro") if turn else None
    if e["modo"] == "voladizo":
        bend = [(8.0 * k / 30, -2.0 * ((s := k / 30) ** 2 * (3 - s) / 2) * (1 if e["F_N"] >= 0 else -1)) for k in range(31)]
        b.line((0.0, 0.0), (8.0, 0.0), role="soft", dash=True)
        b.line(*bend)
        end = bend[-1]
        down = -1 if e["F_N"] >= 0 else 1
        b.arrow(end, (8.0, end[1] + 2.0 * down), "force", f"F = {num(abs(e['F_N']))} N")
        span(b, (8.7, 0.0), (8.7, end[1]), f"{num(1e3 * abs(v['flecha_extremo_m']))} mm")
        span(b, (0.0, -4.6), (8.0, -4.6), f"L = {num(e['L_m'])} m")
        b.said.append(f"flecha de {num(1e3 * v['flecha_extremo_m'])} mm")
        b.notes.append("La flecha está exagerada; la forma de la curva es la que tiene")
        return b.done("Viga empotrada por un extremo con una fuerza en el otro")
    return None


@draws("equilibrio_general_3d")
def _space(e: dict, v: dict) -> Sketch:
    b = Board()

    def flat(p) -> tuple[float, float]:                     # perspectiva caballera: x hacia quien mira, y a la derecha, z hacia arriba
        return p[1] - 0.45 * p[0], p[2] - 0.35 * p[0]
    for axis, name in (((5.0, 0, 0), "x"), ((0, 5.0, 0), "y"), ((0, 0, 5.0), "z")):
        b.arrow((0.0, 0.0), flat(axis), "soft", name, dash=True)
    known = [(f, f"F{sub(i)}" if len(e["fuerzas_conocidas_N"]) > 1 else "F", "force") for i, f in enumerate(e["fuerzas_conocidas_N"], 1)]
    for i, d in enumerate(e["direcciones"], 1):
        m = v[f"magnitud_{i}_N"]
        known.append(([m * c for c in d], f"T{sub(i)}", "normal"))
        if m < -1e-9 * max(abs(v[f"magnitud_{k}_N"]) for k in range(1, len(e["direcciones"]) + 1)):
            b.notes.append(f"T{sub(i)} sale negativa: tira al revés de la dirección que has dado")
    size = {name: math.hypot(*f) for f, name, _r in known}
    top = max(size.values()) or 1.0
    for f, name, role in known:
        if size[name] > 1e-9 * top:
            b.arrow((0.0, 0.0), flat([4.0 * c / top for c in f]), role, f"{name} = {num(size[name])} N")
            b.said.append(f"{name} = {num(size[name])} N")
        else:
            b.notes.append(f"{name} vale cero y no se dibuja")
    b.dot((0.0, 0.0))
    b.notes.append("En perspectiva: el eje x viene hacia ti, y las flechas que lo siguen se ven más cortas")
    return b.done("Fuerzas en el espacio sobre un punto en equilibrio")
