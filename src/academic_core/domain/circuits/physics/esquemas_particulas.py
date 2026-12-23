# SPDX-License-Identifier: MIT
"""Esquemas de colisiones, desintegraciones, reacciones y núcleos."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)

_COLORES = (AZUL, ROJO, VERDE, MORADO, NARANJA, GRIS)


def _bola(lienzo, x, y, r, color, rotulo, nombre) -> None:
    lienzo.circulo(x, y, r, color, NEGRO, nombre=nombre)
    if rotulo:
        lienzo.texto(x, y - r - 8, rotulo, color, ancla="middle")


def creacion(entrada, v) -> Esquema:
    """Lo que entra (proyectil y blanco, o una partícula que se desintegra) y los productos que salen."""
    lienzo = Lienzo()
    desintegra = len(entrada["masas_iniciales_kg"]) == 1 if "masas_iniciales_kg" in entrada else False
    lienzo.texto(160, 60, "antes", NEGRO, 14, "middle", True)
    lienzo.texto(480, 60, "después", NEGRO, 14, "middle", True)
    lienzo.linea(320, 70, 320, 360, GRIS, 1, True)
    if desintegra:
        _bola(lienzo, 160, 215, 18, GRIS, "partícula inicial", "inicial")
    else:
        _bola(lienzo, 70, 215, 14, AZUL, "proyectil", "proyectil")
        lienzo.flecha(88, 215, 180, 215, AZUL, nombre="v proyectil")
        _bola(lienzo, 250, 215, 14, GRIS, "blanco en reposo", "blanco")
    # con los momentos del enunciado las direcciones son las reales (en su sistema de referencia)
    momentos = next((entrada[k] for k in ("momentos_cm_kg_m_s", "momentos_finales_kg_m_s") if k in entrada), None)
    del_lab = [v[k] for k in (f"energia_producto{i}_lab_J" for i in range(1, 9)) if k in v]
    del_cm = [v[k] for k in (f"energia_cm_producto{i}_J" for i in range(1, 9)) if k in v]
    energias = del_cm if "momentos_finales_kg_m_s" in entrada else del_lab
    masas = next((entrada[k] for k in ("masas_productos_kg", "masas_finales_kg") if k in entrada), None)
    n = len(momentos or masas or del_lab) or 2
    for i in range(min(n, 5)):
        if momentos:
            angulo = math.atan2(-momentos[i][1], momentos[i][0])
        else:
            angulo = math.radians(-35 + 70 * i / max(min(n, 5) - 1, 1))
        x, y = 470 + 90 * math.cos(angulo), 215 + 90 * math.sin(angulo)
        lienzo.flecha(470, 215, x - 14 * math.cos(angulo), y - 14 * math.sin(angulo), _COLORES[(i + 1) % len(_COLORES)],
                      nombre=f"v {i + 1}")
        _bola(lienzo, x, y, 12, _COLORES[(i + 1) % len(_COLORES)], "", f"producto {i + 1}")
        if i < len(energias):
            lienzo.texto(x, y + 30, numero(energias[i], "J"), _COLORES[(i + 1) % len(_COLORES)], 12, "middle")
    if "E_umbral_cinetica_J" in v:
        lienzo.texto(320, 385, f"umbral: Ec = {numero(v['E_umbral_cinetica_J'], 'J')}", ROJO, ancla="middle")
    elif "energia_disponible_cm_J" in v:
        lienzo.texto(320, 385, f"disponible en el CM: {numero(v['energia_disponible_cm_J'], 'J')}", ROJO,
                     ancla="middle")
    elif "sqrt_s_J" in v:
        lienzo.texto(320, 385, f"√s = {numero(v['sqrt_s_J'], 'J')}", ROJO, ancla="middle")
    if "momentos_cm_kg_m_s" in entrada:
        nota = "Direcciones en el centro de masas; la energía rotulada es la del laboratorio."
    elif momentos:
        nota = "Direcciones de los momentos dados; las energías son las del centro de masas."
    else:
        nota = "Ángulos de salida ilustrativos; las energías son las del laboratorio."
    que = "Una partícula se desintegra" if desintegra else "Un proyectil golpea un blanco en reposo"
    return lienzo.esquema("Reacción relativista", f"{que} y salen {n} productos.", nota)

def relativista_1d(entrada, v) -> Esquema:
    lienzo = Lienzo()
    for y, rotulo, v1, v2 in ((130, "antes", entrada["v1_m_s"], entrada["v2_m_s"]),
                              (290, "después", v["v1_final_m_s"], v["v2_final_m_s"])):
        # el ruido de redondeo de una partícula que queda parada no es una velocidad
        v1, v2 = (0.0 if abs(vel) < 1.0 else vel for vel in (v1, v2))
        lienzo.texto(30, y - 40, rotulo, NEGRO, 14, negrita=True)
        lienzo.linea(30, y + 20, 610, y + 20, GRIS, 1)
        for x, vel, color, n in ((200, v1, AZUL, 1), (440, v2, ROJO, 2)):
            _bola(lienzo, x, y, 18, color, f"m{n}", f"m{n} {rotulo}")
            if vel:
                lienzo.flecha(x, y, x + 110 * vel / 2.998e8 * 2, y, NEGRO, nombre=f"v{n} {rotulo}")
            lienzo.texto(x, y + 44, numero(vel, "m/s"), color, ancla="middle")
    return lienzo.esquema("Choque relativista en una dimensión", "Velocidades antes y después del choque.",
                          "Flechas proporcionales a v/c.")


def cascada(entrada, v) -> Esquema:
    lienzo = Lienzo()
    if "Q_MeV" in v:  # desintegración en dos cuerpos: productos en sentidos opuestos
        _bola(lienzo, 320, 215, 24, GRIS, "madre en reposo", "madre")
        for lado, color, i in ((-1, AZUL, 1), (1, ROJO, 2)):
            x = 320 + lado * 200
            lienzo.flecha(320 + lado * 28, 215, x - lado * 18, 215, color, nombre=f"p {i}")
            _bola(lienzo, x, 215, 15, color, f"producto {i}", f"producto {i}")
            energia = v[f"energia_cinetica_producto{i}_MeV"]
            lienzo.texto(x, 255, numero(energia, "MeV"), color, 12, "middle")
        return lienzo.esquema("Desintegración en dos cuerpos",
                              "La partícula madre en reposo da dos productos con momentos iguales y opuestos; "
                              "bajo cada uno, su energía cinética.", "Sin escala.")
    _bola(lienzo, 110, 215, 24, GRIS, "padre", "padre")
    lienzo.flecha(136, 215, 230, 215, NEGRO, nombre="desintegración 1")
    for x, y, color, rotulo, clave, desde in ((300, 110, AZUL, "producto 1", "energia_producto1_lab_J", (230, 215)),
                                              (330, 280, GRIS, "intermedia", None, (230, 215)),
                                              (520, 200, ROJO, "producto 2", "energia_producto2_lab_J", (345, 275)),
                                              (520, 340, VERDE, "producto 3", "energia_producto3_lab_J", (345, 285))):
        lienzo.flecha(*desde, x - 16, y, color, nombre=rotulo)
        _bola(lienzo, x, y, 15, color, rotulo, rotulo)
        if clave:
            lienzo.texto(x + 22, y + 5, numero(v[clave], "J"), color, 12)
    return lienzo.esquema("Desintegración en cascada", "La partícula madre se desintegra en el producto 1 y una "
                          "intermedia, que a su vez da los productos 2 y 3.", "Árbol de la reacción; sin ángulos.")


def nuclear(entrada, v) -> Esquema | None:
    if "N_neutrones" in v:
        Z, N = int(v["Z_protones"]), int(v["N_neutrones"])
    elif "N" in v and "Z" in v:
        Z, N = int(v["Z"]), int(v["N"])
    else:
        return None
    lienzo, cx, cy = Lienzo(), 190.0, 215.0
    total = min(Z + N, 120)
    protones = round(total * Z / max(Z + N, 1))
    r = min(14.0, 90.0 / math.sqrt(max(total, 1)))
    for i in range(total):
        d, a = 1.7 * r * math.sqrt(i), 2.39996 * i
        color = ROJO if (i * protones) % total < protones else GRIS
        lienzo.circulo(cx + d * math.cos(a), cy + d * math.sin(a), r, color, NEGRO, 0.8, nombre="nucleón")
    lienzo.texto(380, 120, f"Z = {Z} protones (rojo)", ROJO)
    lienzo.texto(380, 145, f"N = {N} neutrones (gris)", GRIS)
    y = 180
    for clave, rotulo, unidad in (("defecto_masa_u", "defecto de masa", "u"),
                                  ("energia_enlace_total_MeV", "energía de enlace", "MeV"),
                                  ("energia_enlace_por_nucleon_MeV", "por nucleón", "MeV"),
                                  ("energia_enlace_MeV", "energía de enlace", "MeV")):
        if clave in v:
            lienzo.texto(380, y, f"{rotulo}: {numero(v[clave], unidad)}", NEGRO)
            y += 24
    return lienzo.esquema("Núcleo atómico", f"Núcleo con {Z} protones y {N} neutrones.",
                          "Dibujo simbólico (si hay más de 120 nucleones se muestran en proporción).")


def valor_q(entrada, v) -> Esquema:
    lienzo = Lienzo()
    for x, lado, clave in ((150, "reactivos", "iniciales"), (490, "productos", "finales")):
        lienzo.texto(x, 70, lado, NEGRO, 14, "middle", True)
        lista = entrada[clave]
        for i, (A, Z) in enumerate(lista[:5]):
            y = 215 + 80 * (i - (min(len(lista), 5) - 1) / 2)
            _bola(lienzo, x, y, 12 + 3 * A ** (1 / 3), AZUL if lado == "reactivos" else VERDE, "", clave)
            lienzo.texto(x + 45, y + 5, f"A={A}, Z={Z}", NEGRO)
    lienzo.flecha(270, 215, 380, 215, NEGRO, nombre="reacción")
    lienzo.texto(325, 200, f"Q = {numero(v['Q_MeV'], 'MeV')}", ROJO, ancla="middle")
    lienzo.texto(325, 240, "libera energía" if v["Q_MeV"] > 0 else "necesita energía", GRIS, ancla="middle")
    return lienzo.esquema("Balance de una reacción nuclear", f"Energía liberada en la reacción: Q = {numero(v['Q_MeV'], 'MeV')}.",
                          "Tamaño de cada núcleo según A^(1/3).")


def centro_de_masas(entrada, v) -> Esquema:
    ps = entrada["particulas"]
    xs = [p["r"][0] for p in ps] + [v["r_CM"][0]]
    ys = [(p["r"][1] if len(p["r"]) > 1 else 0.0) for p in ps] + [v["r_CM"][1]]
    ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
    k = min(460 / ancho if ancho else 1e18, 240 / alto if alto else 1e18)
    k = 1.0 if k >= 1e18 else k
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    lienzo = Lienzo()
    mayor = max(p["m"] for p in ps)
    for i, p in enumerate(ps):
        x = 320 + (p["r"][0] - mx) * k
        y = 215 - ((p["r"][1] if len(p["r"]) > 1 else 0.0) - my) * k
        _bola(lienzo, x, y, 8 + 14 * (p["m"] / mayor) ** (1 / 3), _COLORES[i % 5], f"m = {numero(p['m'])}",
              "partícula")
    cx, cy = 320 + (v["r_CM"][0] - mx) * k, 215 - (v["r_CM"][1] - my) * k
    lienzo.circulo(cx, cy, 7, "#ffffff", NEGRO, 2.5, nombre="CM")
    lienzo.linea(cx - 12, cy, cx + 12, cy, NEGRO, 1.5)
    lienzo.linea(cx, cy - 12, cx, cy + 12, NEGRO, 1.5)
    lienzo.texto(cx, cy + 30, "CM", NEGRO, 13, "middle", True)
    return lienzo.esquema("Centro de masas", f"{len(ps)} partículas; el CM queda en "
                          f"({numero(v['r_CM'][0])}; {numero(v['r_CM'][1])}).", "Posiciones a escala.")


def nivel_cascada_energias(entrada, v) -> Esquema | None:
    """Choque de dos cuerpos en el plano (CM → laboratorio)."""
    claves = ("momento_producto1_x_kg_m_s", "momento_producto1_y_kg_m_s",
              "momento_producto2_x_kg_m_s", "momento_producto2_y_kg_m_s")
    if not all(k in v for k in claves):
        return None
    p1x, p1y, p2x, p2y = (v[k] for k in claves)
    mayor = max(math.hypot(p1x, p1y), math.hypot(p2x, p2y)) or 1.0
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.linea(30, cy, 610, cy, GRIS, 1, True)
    _bola(lienzo, 60, cy, 13, AZUL, "proyectil", "proyectil")
    lienzo.flecha(78, cy, cx - 12, cy, AZUL, nombre="p inicial")
    for i, (px, py) in enumerate(((p1x, p1y), (p2x, p2y))):
        x, y = cx + 250 * px / mayor, cy - 250 * py / mayor + (6 * i if abs(p1y) + abs(p2y) < 1e-9 * mayor else 0)
        y = max(50.0, min(380.0, y))
        lienzo.flecha(cx, cy, x, y, _COLORES[i + 1], nombre=f"p{i + 1}")
        lienzo.texto(x + 6, y, f"producto {i + 1}: {numero(v[f'energia_producto{i + 1}_lab_J'], 'J')}",
                     _COLORES[i + 1], 12)
    return lienzo.esquema("Colisión en el plano", "Momentos de los dos productos en el laboratorio.",
                          "Flechas proporcionales al momento lineal.")
