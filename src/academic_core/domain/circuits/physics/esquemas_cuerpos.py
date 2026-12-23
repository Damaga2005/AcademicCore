# SPDX-License-Identifier: MIT
"""Esquemas de sólidos que giran, membranas, osciladores y vectores."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)


def inercia(entrada, v) -> Esquema:
    tipo, M = entrada["tipo"], entrada["M"]
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    if tipo.startswith("barra"):
        eje = cx if tipo == "barra_centro" else 90.0
        lienzo.rect(90, cy - 10, 340, 20, "#e3eefb", AZUL, nombre="cuerpo")
    elif tipo.startswith("esfera"):
        eje = cx
        lienzo.circulo(cx, cy, 110, "#e3eefb" if "maciza" in tipo else "none", AZUL, 3, nombre="cuerpo")
        lienzo.curva([(cx + 110 * math.cos(a / 20), cy + 30 * math.sin(a / 20)) for a in range(126)], AZUL, 1, True)
    elif tipo == "lamina_delgada":
        eje = cx
        lienzo.poligono([(120, 250), (340, 270), (400, 180), (180, 160)], "#e3eefb", AZUL, nombre="cuerpo")
    elif tipo == "cilindro_macizo_transversal":
        eje = cx
        lienzo.rect(110, cy - 45, 300, 90, "#e3eefb", AZUL, nombre="cuerpo")
    elif tipo != "disco_diametro" and tipo != "cono_eje":  # eje del cilindro o perpendicular al disco
        eje = cx
        alto = 30 if tipo.startswith("disco") else 180
        arriba, abajo = cy - alto / 2, cy + alto / 2
        for y in (abajo, arriba):
            lienzo.poligono([(cx + 110 * math.cos(a / 10), y + 32 * math.sin(a / 10)) for a in range(63)],
                            "#e3eefb", AZUL, nombre="cuerpo")
            if "hueco" in tipo or "corteza" in tipo:
                lienzo.curva([(cx + 70 * math.cos(a / 10), y + 20 * math.sin(a / 10)) for a in range(64)], AZUL, 1.4)
        for x in (cx - 110, cx + 110):
            lienzo.linea(x, arriba, x, abajo, AZUL, 2)
    elif tipo == "cono_eje":
        eje = cx
        lienzo.poligono([(cx, 100), (cx - 100, 320), (cx + 100, 320)], "#e3eefb", AZUL, nombre="cuerpo")
    else:
        eje = cx
        lienzo.circulo(cx, cy, 110, "#e3eefb", AZUL, 2, nombre="cuerpo")
    lienzo.linea(eje, 60, eje, 370, ROJO, 2, True, nombre="eje")
    lienzo.arco(eje, 80, 30, 200, 340, ROJO)
    lienzo.texto(eje + 8, 66, "eje", ROJO)
    y = 130
    for clave in ("M", "R", "L", "R1", "R2", "a", "b"):
        if clave in entrada:
            lienzo.texto(470, y, f"{clave} = {numero(entrada[clave], 'kg' if clave == 'M' else 'm')}")
            y += 22
    lienzo.texto(470, y + 8, f"I = {numero(v['momento_inercia_I'], 'kg·m²')}", VERDE)
    lienzo.texto(470, y + 30, v["formula_analitica"].replace("*", "·").replace("^2", "²"), GRIS)
    return lienzo.esquema("Momento de inercia", f"{tipo.replace('_', ' ')} de {numero(M, 'kg')}: I = "
                          f"{numero(v['momento_inercia_I'], 'kg·m²')} respecto al eje dibujado.", "Forma, sin escala.")


def rueda(entrada, v) -> Esquema:
    lienzo, cx, cy, r = Lienzo(), 260.0, 250.0, 100.0
    lienzo.linea(40, cy + r, 600, cy + r, NEGRO, 3, nombre="suelo")
    lienzo.circulo(cx, cy, r, "#eeeeee", NEGRO, 3, nombre="rueda")
    for a in range(0, 360, 60):
        lienzo.linea(cx, cy, cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)), GRIS, 1)
    lienzo.circulo(cx, cy, 4, NEGRO, NEGRO, nombre="CM")
    h = entrada["h"] if "h" in entrada else 0.0
    R = entrada["R"]
    y = cy - r * max(-1.0, min(1.0, h / R if R else 0.0))
    lienzo.flecha(cx - 190, y, cx - 4, y, ROJO, "F", nombre="F")
    # En el billar el motor da F_r positiva en el sentido de F; en la rueda (F en el centro) se opone a F.
    sentido = -1 if "fuerza_rozamiento_Fr" not in v else (v["fuerza_rozamiento_Fr"] > 0) - (v["fuerza_rozamiento_Fr"] < 0)
    if sentido:
        lienzo.flecha(cx, cy + r, cx + 70 * sentido, cy + r, VERDE, nombre="rozamiento")
        lienzo.texto(cx + 76 * sentido, cy + r + 20, "rozamiento", VERDE, ancla="end" if sentido < 0 else "start")
    else:
        lienzo.texto(cx, cy + r + 20, "sin rozamiento", VERDE, ancla="middle")
    lienzo.texto(cx + r + 12, cy - 30, f"R = {numero(R, 'm')}")
    if h:
        lienzo.texto(cx - 195, y - 8, f"h = {numero(h, 'm')}", ROJO)
    y = 60
    for clave, rotulo, unidad in (("aceleracion_CM", "a", "m/s²"), ("fuerza_maxima_sin_deslizar", "F máx", "N"),
                                  ("aceleracion_maxima_sin_deslizar", "a máx", "m/s²"),
                                  ("fuerza_rozamiento_Fr", "Fr", "N")):
        if clave in v:
            valor = "sin límite" if math.isinf(v[clave]) else numero(v[clave], unidad)
            lienzo.texto(620, y, f"{rotulo} = {valor}", NEGRO, ancla="end")
            y += 20
    return lienzo.esquema("Rodadura con una fuerza aplicada", f"Fuerza sobre una rueda de radio {numero(R, 'm')}; "
                          "el rozamiento actúa en el punto de contacto.",
                          "La flecha de rozamiento indica su sentido, no su módulo.")


def desliza_a_rodadura(entrada, v) -> Esquema:
    lienzo = Lienzo()
    for x, rotulo, vel, gira in ((140, "al principio: desliza", entrada["v0"], False),
                                 (470, "al final: rueda", v["velocidad_rodadura_final_m_s"], True)):
        lienzo.circulo(x, 230, 55, "#e3eefb", AZUL, 2.5, nombre="cilindro")
        if vel:
            lienzo.flecha(x, 230, x + 110 * vel / max(abs(entrada["v0"]), abs(v["velocidad_rodadura_final_m_s"])), 230, ROJO,
                          nombre=f"v {rotulo[:3]}")
        lienzo.texto(x, 150, f"v = {numero(vel, 'm/s')}", ROJO, ancla="middle")
        lienzo.texto(x, 320, rotulo, NEGRO, ancla="middle")
        if gira:
            lienzo.arco(x, 230, 70, 150, 30, VERDE, f"ω = {numero(v['velocidad_angular_final_rad_s'], 'rad/s')}", 14)
    lienzo.linea(30, 286, 610, 286, NEGRO, 3, nombre="suelo")
    lienzo.texto(320, 385, f"tarda {numero(v['tiempo_hasta_rodadura_s'], 's')} y desliza "
                           f"{numero(v['distancia_deslizada_m'], 'm')}; μ = {numero(entrada['mu'])}", GRIS,
                 ancla="middle")
    return lienzo.esquema("De deslizar a rodar", f"De {numero(entrada['v0'], 'm/s')} deslizando a "
                          f"{numero(v['velocidad_rodadura_final_m_s'], 'm/s')} rodando.")


def zapata(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 280.0, 230.0
    lienzo.circulo(cx, cy, 110, "#eeeeee", NEGRO, 3, nombre="cilindro")
    lienzo.circulo(cx, cy, 5, NEGRO, NEGRO)
    lienzo.rect(cx - 35, cy - 138, 70, 28, "#999999", NEGRO, nombre="zapata")
    lienzo.flecha(cx, cy - 210, cx, cy - 140, ROJO, nombre="F")
    lienzo.texto(cx + 8, cy - 190, f"F = {numero(entrada['F'], 'N')}", ROJO)
    lienzo.flecha(cx, cy - 110, cx - 80, cy - 110, VERDE, nombre="Fr")
    lienzo.texto(cx - 86, cy - 114, f"Fr = {numero(v['fuerza_friccion_Fr_N'], 'N')}", VERDE, ancla="end")
    lienzo.arco(cx, cy, 70, 210, 330, AZUL, f"{numero(entrada['rpm'], 'rpm')}" if "rpm" in entrada else "giro", 16)
    lienzo.flecha(cx - 51.6, cy + 50.6, cx - 60.6, cy + 35, AZUL, nombre="sentido de giro")
    lienzo.texto(450, 200, f"R = {numero(entrada['R'], 'm')}, M = {numero(entrada['M'], 'kg')}")
    lienzo.texto(450, 224, f"frena en {numero(v['tiempo_frenado_segundos'], 's')}", NEGRO)
    lienzo.texto(450, 248, f"{numero(v['numero_vueltas'])} vueltas", NEGRO)
    return lienzo.esquema("Freno de zapata", f"Una zapata aprieta el cilindro con {numero(entrada['F'], 'N')} y lo "
                          f"para en {numero(v['tiempo_frenado_segundos'], 's')}.")


def anillo_radios(entrada, v) -> Esquema:
    n = int(entrada["N_radios"])
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    lienzo.circulo(cx, cy, 140, color=AZUL, grosor=7, nombre="anillo")
    for i in range(min(n, 36)):
        a = 2 * math.pi * i / min(n, 36)
        lienzo.linea(cx, cy, cx + 138 * math.cos(a), cy - 138 * math.sin(a), NARANJA, 3, nombre="radio")
    lienzo.circulo(cx, cy, 7, NEGRO, NEGRO, nombre="eje")
    lienzo.texto(420, 140, f"anillo {numero(entrada['M_anillo'], 'kg')}", AZUL)
    lienzo.texto(420, 164, f"{n} radios de {numero(entrada['M_radio'], 'kg')}", NARANJA)
    lienzo.texto(420, 188, f"R = {numero(entrada['R'], 'm')}")
    lienzo.texto(420, 222, f"I = {numero(v['I_total'], 'kg·m²')}", VERDE)
    return lienzo.esquema("Rueda con radios", f"Anillo y {n} radios: I total {numero(v['I_total'], 'kg·m²')}.")


def steiner(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.poligono([(150, 160), (260, 110), (390, 140), (420, 260), (290, 320), (170, 280)], "#e3eefb", AZUL,
                    nombre="cuerpo")
    for x, rotulo, color in ((260, "eje por el CM", VERDE), (400, "eje paralelo", ROJO)):
        lienzo.linea(x, 60, x, 370, color, 2, True, nombre=rotulo)
        lienzo.texto(x, 52, rotulo, color, ancla="middle")
    lienzo.circulo(260, 215, 6, NEGRO, NEGRO, nombre="CM")
    lienzo.flecha(262, 340, 398, 340, NEGRO, nombre="d")
    lienzo.texto(330, 362, f"d = {numero(entrada['d'], 'm')}", NEGRO, ancla="middle")
    lienzo.texto(470, 180, f"I_CM = {numero(entrada['I_CM'], 'kg·m²')}", VERDE)
    lienzo.texto(470, 205, f"I = {numero(v['I_O'], 'kg·m²')}", ROJO)
    lienzo.texto(470, 230, f"M = {numero(entrada['M'], 'kg')}")
    return lienzo.esquema("Teorema de Steiner", f"I = I_CM + M·d²: {numero(v['I_O'], 'kg·m²')} con los ejes a "
                          f"{numero(entrada['d'], 'm')}.")


def radio_variable(entrada, v) -> Esquema:
    R1, R2 = entrada["R1"], entrada["R2"]
    mayor = max(R1, R2)
    lienzo, cx, cy = Lienzo(), 280.0, 215.0
    for R, color, w, nombre in ((R1, AZUL, v["omega1_rad_s"], "inicial"), (R2, ROJO, v["omega2_rad_s"], "final")):
        r = 150 * R / mayor
        lienzo.circulo(cx, cy, r, color=color, grosor=2, nombre=nombre)
        lienzo.circulo(cx + r, cy, 11, color, NEGRO, nombre=f"masa {nombre}")
        lienzo.flecha(cx + r, cy, cx + r, cy - 60, color, nombre=f"v {nombre}")
        lienzo.texto(470, 130 if nombre == "inicial" else 200, f"{nombre}: R = {numero(R, 'm')}", color)
        lienzo.texto(470, 150 if nombre == "inicial" else 220, f"ω = {numero(w, 'rad/s')}", color)
    lienzo.circulo(cx, cy, 6, NEGRO, NEGRO, nombre="centro")
    lienzo.texto(320, 390, f"L constante = {numero(v['momento_cinetico_L'], 'kg·m²/s')}", VERDE, ancla="middle")
    return lienzo.esquema("Giro con radio variable", f"Al pasar de {numero(R1, 'm')} a {numero(R2, 'm')} la "
                          "velocidad angular cambia y el momento angular se conserva.", "Radios a escala.")


def _vectores(titulo, descripcion, lista, nota) -> Esquema | None:
    """lista: (vector (x, y[, z]), color, rótulo). Proyección xy, o isométrica si hay z."""
    utiles = [(list(vec) + [0.0, 0.0, 0.0], color, rotulo) for vec, color, rotulo in lista]
    mayor = max((math.sqrt(sum(c * c for c in vec[:3])) for vec, _, _ in utiles), default=0.0)
    if not mayor:
        return None
    hay_z = any(vec[2] for vec, _, _ in utiles)
    lienzo, cx, cy = Lienzo(), 320.0, 225.0

    def proy(vec):
        x, y, z = vec[:3]
        if hay_z:
            return cx + 140 * (y - 0.6 * x) / mayor, cy - 140 * (z - 0.45 * x) / mayor
        return cx + 150 * x / mayor, cy - 150 * y / mayor

    ejes = (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")) if hay_z else (((1, 0, 0), "x"), ((0, 1, 0), "y"))
    for eje, nombre in ejes:
        punta = proy([c * mayor * 1.15 for c in eje])
        lienzo.linea(cx, cy, *punta, color=GRIS, grosor=1, nombre=f"eje {nombre}")
        lienzo.texto(*punta, nombre, GRIS)
    dibujados: list[tuple[float, float]] = []
    for vec, color, rotulo in utiles:
        if any(vec[:3]):
            px, py = proy(vec)
            dx, dy = px - cx, py - cy
            largo = math.hypot(dx, dy) or 1.0
            ux, uy = dx / largo, dy / largo
            iguales = sum(1 for a, b in dibujados if abs(a * uy - b * ux) < 0.02)
            dibujados.append((ux, uy))
            ox, oy = -uy * 9 * iguales, ux * 9 * iguales  # paralelos: se desplazan para que se vean todos
            lienzo.flecha(cx + ox, cy + oy, px + ox, py + oy, color, rotulo, nombre=rotulo.split(" ")[0])
    return lienzo.esquema(titulo, descripcion, nota + (" Perspectiva isométrica." if hay_z else " Plano xy."))


def impulso(entrada, v) -> Esquema | None:
    return _vectores("Impulso y momento lineal", "Momento antes, después y el impulso que los une.",
                     [(v["p_inicial"], AZUL, "p inicial"), (v["p_final"], VERDE, "p final"),
                      (v["impulso"], ROJO, "impulso")], "Vectores a escala.")


def intrinsecas(entrada, v) -> Esquema | None:
    return _vectores("Componentes intrínsecas", f"a_t = {numero(v['a_t'])}, a_n = {numero(v['a_n'])}; radio de "
                     f"curvatura {numero(v['radio_curvatura_rho'])}.",
                     [(entrada["v"], VERDE, "v"), (entrada["a"], ROJO, "a"),
                      ([v["a_t"] * c for c in v["e_t"]], NARANJA, "a_t"),
                      ([v["a_n"] * c for c in v["e_n"]], MORADO, "a_n")],
                     "a_t + a_n = a. v y a tienen unidades distintas: sus longitudes no se comparan.")


def proyeccion(entrada, v) -> Esquema | None:
    if "u" not in entrada:
        return None
    p = v["p_paralelo"] if "p_paralelo" in v else v["p_paral_lel"]
    return _vectores("Proyección y componente ortogonal", "v se descompone en una parte paralela a u y otra "
                     "perpendicular.", [(entrada["u"], AZUL, "u"), (entrada["v"], NEGRO, "v"),
                                        (p, VERDE, "p paralelo"), (v["q_ortogonal"], ROJO, "q ortogonal")],
                     "Vectores a escala.")


def relativo(entrada, v) -> Esquema | None:
    return _vectores("Movimiento relativo en un sistema que gira", "Velocidad absoluta como suma de la de arrastre "
                     "y la relativa.", [(v["v_arrastre"], AZUL, "v arrastre"), (entrada["v_rel"], VERDE, "v rel"),
                                        (v["v_absoluta"], ROJO, "v absoluta")], "Velocidades a escala.")


def momento_fuerza(entrada, v) -> Esquema | None:
    return _vectores("Momento de una fuerza y momento angular", f"Posición, velocidad y fuerza: |M| = "
                     f"{numero(v['momento_fuerza_modulo'])}, |L| = {numero(v['momento_cinetico_modulo'])}.",
                     [(entrada["r"], AZUL, "r"), (entrada["v"], VERDE, "v"), (entrada["F"], ROJO, "F")],
                     "r, v y F con sus componentes; cada uno en sus unidades.")


def momento_particula(entrada, v) -> Esquema | None:
    return _vectores("Momento angular de una partícula", f"|L| = {numero(v['momento_cinetico_modulo'])} respecto "
                     "al origen.", [(entrada["r"], AZUL, "r"), (entrada["v"], VERDE, "v"),
                                    (v["momento_cinetico"], ROJO, "L")], "Cada vector en sus unidades.")


def membrana_rectangular(entrada, v) -> Esquema:
    m, n = int(entrada["modo_m"]), int(entrada["modo_n"])
    a, b = entrada["ancho_m"], entrada["alto_m"]
    k = min(420 / a, 270 / b)
    w, h = a * k, b * k
    x0, y0 = 320 - w / 2, 210 - h / 2
    lienzo = Lienzo()
    for i in range(m):
        for j in range(n):
            color = "#f5c2bd" if (i + j) % 2 == 0 else "#c5d6f0"
            lienzo.rect(x0 + w * i / m, y0 + h * j / n, w / m, h / n, color, GRIS, 1, "vientre")
            lienzo.texto(x0 + w * (i + 0.5) / m, y0 + h * (j + 0.5) / n + 5, "+" if (i + j) % 2 == 0 else "−",
                         NEGRO, 16, "middle")
    lienzo.rect(x0, y0, w, h, "none", NEGRO, 3, "borde")
    lienzo.texto(320, y0 + h + 24, f"{numero(a, 'm')} × {numero(b, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(320, 45, f"modo ({m}, {n}): f = {numero(v['frecuencia_Hz'], 'Hz')}", AZUL, ancla="middle")
    return lienzo.esquema("Membrana rectangular", f"Modo ({m}, {n}) a {numero(v['frecuencia_Hz'], 'Hz')}: las "
                          "zonas contiguas vibran en contrafase.", "Líneas nodales y proporciones a escala.")


def membrana_circular(entrada, v) -> Esquema:
    m, n = int(entrada["modo_angular"]), int(entrada["modo_radial"])
    lienzo, cx, cy, R = Lienzo(), 280.0, 215.0, 150.0
    lienzo.circulo(cx, cy, R, "#eeeeee", NEGRO, 3, nombre="borde")
    for j in range(1, n):
        lienzo.circulo(cx, cy, R * j / n, color=ROJO, grosor=1.4, nombre="círculo nodal")
    for i in range(m):
        a = math.pi * i / m + math.pi / 2
        lienzo.linea(cx - R * math.cos(a), cy + R * math.sin(a), cx + R * math.cos(a), cy - R * math.sin(a), ROJO,
                     1.4, nombre="diámetro nodal")
    lienzo.texto(460, 150, f"modo ({m}, {n})", AZUL)
    lienzo.texto(460, 175, f"f = {numero(v['frecuencia_Hz'], 'Hz')}", AZUL)
    lienzo.texto(460, 200, f"radio {numero(entrada['radio_m'], 'm')}")
    return lienzo.esquema("Membrana circular", f"{m} diámetro(s) y {n - 1} círculo(s) nodales interiores; f = "
                          f"{numero(v['frecuencia_Hz'], 'Hz')}.",
                          "Posición de los círculos nodales aproximada (la exacta sale de la función de Bessel).")


def _muelle(lienzo, x1, x2, y) -> None:
    puntos = [(x1, y)] + [(x1 + (x2 - x1) * i / 14, y + (9 if i % 2 else -9)) for i in range(1, 14)] + [(x2, y)]
    lienzo.curva(puntos, NEGRO, 1.5, nombre="muelle")


def acoplados(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(40, 80, 40, 160, NEGRO, 4)
    lienzo.linea(600, 80, 600, 160, NEGRO, 4)
    for x1, x2, k in ((40, 190, "k1_N_m"), (250, 390, "k2_N_m"), (450, 600, "k3_N_m")):
        _muelle(lienzo, x1, x2, 120)
        lienzo.texto((x1 + x2) / 2, 96, f"{k[:2]} = {numero(entrada[k], 'N/m')}", NEGRO, 12, "middle")
    for x, m in ((190, entrada["m1_kg"]), (390, entrada["m2_kg"])):
        lienzo.rect(x, 95, 60, 50, "#e3eefb", AZUL, nombre="masa")
        lienzo.texto(x + 30, 125, numero(m, "kg"), AZUL, 12, "middle")
    for y, f, razon, nombre in ((250, v["frecuencia_modo1_Hz"], v["relacion_modo1_x2_x1"], "modo 1"),
                                (340, v["frecuencia_modo2_Hz"], v["relacion_modo2_x2_x1"], "modo 2")):
        lienzo.texto(40, y + 4, f"{nombre}: {numero(f, 'Hz')}", NEGRO)
        tope = max(1.0, abs(razon))
        for x, amp in ((220, 1.0), (420, razon)):
            lienzo.flecha(x, y, x + 60 * amp / tope, y, ROJO, nombre=nombre)
        lienzo.texto(560, y + 4, f"x2/x1 = {numero(razon)}", ROJO, ancla="middle")
    return lienzo.esquema("Osciladores acoplados", "Dos modos normales: en uno las masas van juntas y en otro "
                          "opuestas, según el signo de x2/x1.", "Flechas proporcionales a las amplitudes.")


def forzado(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(50, 150, 50, 290, NEGRO, 4)
    _muelle(lienzo, 50, 290, 190)
    lienzo.linea(50, 250, 150, 250, NEGRO, 1.5)
    lienzo.rect(150, 236, 60, 28, "none", NEGRO, nombre="amortiguador")
    lienzo.linea(182, 250, 290, 250, NEGRO, 1.5)
    lienzo.rect(290, 165, 110, 110, "#e3eefb", AZUL, nombre="masa")
    lienzo.texto(345, 225, numero(entrada["m"], "kg"), AZUL, ancla="middle")
    lienzo.flecha(400, 220, 500, 220, ROJO, nombre="fuerza")
    lienzo.texto(505, 224, f"F0 cos(ωt), F0 = {numero(entrada['F0'], 'N')}", ROJO, 12)
    lienzo.texto(170, 170, f"k = {numero(entrada['k'], 'N/m')}", NEGRO, ancla="middle")
    lienzo.texto(180, 290, f"b = {numero(entrada['b'])}", NEGRO, ancla="middle")
    lienzo.texto(320, 350, f"ω = {numero(entrada['omega'], 'rad/s')}, ω0 = "
                           f"{numero(v['frecuencia_propia_omega0'], 'rad/s')}, Q = {numero(v['factor_calidad_Q'])}",
                 NEGRO, ancla="middle")
    return lienzo.esquema("Oscilador forzado", "Masa con muelle, amortiguador y una fuerza periódica.")
