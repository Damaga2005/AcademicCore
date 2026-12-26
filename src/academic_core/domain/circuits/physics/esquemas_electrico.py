# SPDX-License-Identifier: MIT
"""Esquemas de electrostática, condensadores, conductores, bobinas y campos magnéticos."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, con_prefijo, numero)


def condensador_placas(entrada, v) -> Esquema | None:
    if "tipo" in entrada and entrada["tipo"] != "plaques_paraleles":
        return None
    area = entrada["area"] if "area" in entrada else entrada["area_m2"]
    d = entrada["d"] if "d" in entrada else entrada["d_m"] if "d_m" in entrada else v["d_m"] if "d_m" in v else entrada["d0"]
    lienzo = Lienzo()
    lienzo.linea(140, 140, 500, 140, ROJO, 8, nombre="placa +")
    lienzo.linea(140, 290, 500, 290, AZUL, 8, nombre="placa -")
    for x in range(180, 480, 60):
        lienzo.flecha(x, 148, x, 282, NARANJA, grosor=1.4, nombre="E")
    lienzo.texto(512, 220, f"d = {numero(d, 'm')}")
    lienzo.texto(320, 120, f"área A = {numero(area, 'm²')}", NEGRO, ancla="middle")
    escrito = []
    for clave, rotulo in (("capacidad_pF", "C"), ("capacidad_inicial_pF", "C inicial"),
                          ("capacidad_final_pF", "C final")):
        if clave in v:
            escrito.append(f"{rotulo} = {numero(v[clave], 'pF')}")
    for i, texto in enumerate(escrito):
        lienzo.texto(320, 330 + 20 * i, texto, VERDE, ancla="middle")
    if "constante_dielectrica_kappa" in v and v["constante_dielectrica_kappa"] != 1:
        lienzo.rect(141, 146, 358, 139, "none", MORADO, 1.4, "dieléctrico", True)
        lienzo.texto(150, 270, f"dieléctrico κ = {numero(v['constante_dielectrica_kappa'])}", MORADO)
    return lienzo.esquema("Condensador de placas paralelas", f"Placas de {numero(area, 'm²')} separadas "
                          f"{numero(d, 'm')}; " + ", ".join(escrito) + ".", "Sin escala; E entre placas.")


def multicapa(entrada, v) -> Esquema:
    d1, d2, e1, e2 = entrada["d1"], entrada["d2"], entrada["eps_r1"], entrada["eps_r2"]
    E1, E2 = v["camps_E_V_m"][:2]
    lienzo = Lienzo()
    total = 420.0
    w1 = total * d1 / (d1 + d2)
    lienzo.rect(100, 90, w1, 250, "#e3eefb", "none", nombre="capa 1")
    lienzo.rect(100 + w1, 90, total - w1, 250, "#eaf5ea", "none", nombre="capa 2")
    lienzo.linea(100, 90, 100, 340, ROJO, 8, nombre="placa +")
    lienzo.linea(520, 90, 520, 340, AZUL, 8, nombre="placa -")
    tope = max(abs(E1), abs(E2)) or 1.0
    for x, w, E, e, d in ((100, w1, E1, e1, d1), (100 + w1, total - w1, E2, e2, d2)):
        largo = (w - 24) * abs(E) / tope
        lienzo.flecha(x + 12, 210, x + 12 + largo, 210, NARANJA, nombre="E")
        lienzo.texto(x + w / 2, 120, f"εr = {numero(e)}", NEGRO, ancla="middle")
        lienzo.texto(x + w / 2, 240, f"E = {numero(E, 'V/m')}", NARANJA, 12, "middle")
        lienzo.texto(x + w / 2, 362, f"d = {numero(d, 'm')}", GRIS, ancla="middle")
    lienzo.texto(320, 50, f"ΔV = {numero(v['diferencia_potencial_V'], 'V')}, C = {con_prefijo(v['capacitat_F'], 'F')}",
                 VERDE, ancla="middle")
    return lienzo.esquema("Condensador de dos capas", f"Capas εr = {numero(e1)} y {numero(e2)} en serie: el campo "
                          f"es {numero(E1)} y {numero(E2)} V/m.", "Espesores a escala.")


def esfera_cargada(entrada, v) -> Esquema | None:
    for clave, esperado in (("geometria", "esfera"), ("simetria", "esferica")):
        if clave in entrada and entrada[clave] != esperado:
            return None
    radios = [(k, entrada[k]) for k in ("R1", "R2", "R3", "R", "a", "radio_interior_m", "radio_exterior_m") if k in entrada
              and isinstance(entrada[k], (int, float)) and entrada[k] > 0]
    if not radios or (len(radios) == 1 and radios[0][0] == "a"):
        return None
    radios = [r for r in radios if r[0] != "a"]
    mayor = max(r for _, r in radios)
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    for i, (nombre, r) in enumerate(sorted(radios, key=lambda p: -p[1])):
        lienzo.circulo(cx, cy, 160 * r / mayor, "#e3eefb" if i % 2 == 0 else "#ffffff", AZUL, 2, nombre=nombre)
        a = math.radians(25 + 35 * i)
        lienzo.linea(cx, cy, cx + 160 * r / mayor * math.cos(a), cy - 160 * r / mayor * math.sin(a), GRIS, 1, True)
        lienzo.texto(440, 100 + 24 * i, f"{nombre} = {numero(r, 'm')}", AZUL)
    y = 100 + 24 * len(radios) + 16
    for clave in ("Q", "Q1", "Q2", "Q_total"):
        if clave in entrada and isinstance(entrada[clave], (int, float)):
            lienzo.texto(440, y, f"{clave} = {con_prefijo(entrada[clave], 'C')}", ROJO)
            y += 22
    return lienzo.esquema("Geometría esférica", "Superficies concéntricas de radios "
                          + ", ".join(numero(r, "m") for _, r in radios) + ".",
                          "Radios a escala (sección).")


def conductores_conectados(entrada, v) -> Esquema:
    R1, R2 = entrada["R1"], entrada["R2"]
    k = 90 / max(R1, R2)
    lienzo = Lienzo()
    lienzo.linea(170, 215, 470, 215, NEGRO, 2, nombre="hilo")
    for x, r, q, E, nombre in ((170, R1, v["carga_esfera_1_C"], v["campo_superficial_1_V_m"], "esfera 1"),
                               (470, R2, v["carga_esfera_2_C"], v["campo_superficial_2_V_m"], "esfera 2")):
        lienzo.circulo(x, 215, r * k, "#fdf0ee", ROJO, 2.2, nombre=nombre)
        lienzo.texto(x, 215 - r * k - 12, f"R = {numero(r, 'm')}", NEGRO, ancla="middle")
        lienzo.texto(x, 215 + r * k + 22, f"Q = {con_prefijo(q, 'C')}", ROJO, ancla="middle")
        lienzo.texto(x, 215 + r * k + 42, f"E = {numero(E, 'V/m')}", NARANJA, ancla="middle")
    lienzo.texto(320, 50, f"potencial común {numero(v['potencial_comun_V'], 'V')}", VERDE, ancla="middle")
    return lienzo.esquema("Esferas conductoras unidas", f"Al unirlas quedan al mismo potencial "
                          f"({numero(v['potencial_comun_V'], 'V')}); la pequeña tiene más campo.",
                          "Radios a escala.")


def dipolo(entrada, v) -> Esquema:
    Q, a, P = entrada["Q"], entrada["a"], entrada["punto"]
    z, rho = P[2], math.hypot(P[0], P[1])
    E = v["campo_electrico_vector_N_C"]
    Erho = (E[0] * P[0] + E[1] * P[1]) / rho if rho else 0.0
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    k = min(140.0 / max(abs(z), a), 260.0 / max(rho, a))
    sa = max(a * k, 28.0)  # las cargas, separadas al menos para distinguirse
    lienzo.linea(cx, 50, cx, 380, GRIS, 1, True, nombre="eje z")
    lienzo.texto(cx - 10, 58, "z", GRIS, ancla="end")
    for y, signo, color in ((cy - sa, "+", ROJO), (cy + sa, "−", AZUL)):
        lienzo.circulo(cx, y, 13, color, NEGRO, nombre=f"carga {signo}")
        lienzo.texto(cx, y + 5, signo, "#ffffff", 18, "middle")
    lienzo.flecha(cx - 30, cy + sa, cx - 30, cy - sa, VERDE, nombre="p")
    lienzo.texto(cx - 38, cy + 4, "p", VERDE, ancla="end")
    px, py = cx + rho * k, cy - z * k
    lienzo.circulo(px, py, 5, NEGRO, NEGRO, nombre="P")
    lienzo.texto(px + 10, py + 16, "P", NEGRO)
    m = math.hypot(Erho, E[2])
    if m:
        lienzo.flecha(px, py, px + 55 * Erho / m, py - 55 * E[2] / m, NARANJA, nombre="E")
        lienzo.texto(px + 55 * Erho / m + 10, py - 55 * E[2] / m, "E", NARANJA)
    lienzo.texto(620, 50, f"±{con_prefijo(abs(Q), 'C')}, a = {numero(a, 'm')}", NEGRO, ancla="end")
    lienzo.texto(620, 72, f"p = {numero(v['momento_dipolar_p_C_m'], 'C·m')}", VERDE, ancla="end")
    lienzo.texto(620, 94, f"|E(P)| = {numero(v['campo_electrico_modulo_N_C'], 'N/C')}", NARANJA, ancla="end")
    return lienzo.esquema("Dipolo eléctrico", f"Cargas ±{con_prefijo(abs(Q), 'C')} en z = ±a; campo en P "
                          f"{numero(v['campo_electrico_modulo_N_C'], 'N/C')}.",
                          "Posiciones a escala" + ("." if a * k >= 28 else " salvo la separación de las cargas."))


def cargas_en_el_espacio(entrada, v) -> Esquema:
    cargas = entrada["cargas"]
    xs = [c["pos"][0] for c in cargas]
    ys = [c["pos"][1] if len(c["pos"]) > 1 else 0.0 for c in cargas]
    ancho, alto = max(xs) - min(xs), max(ys) - min(ys)
    k = min(440 / ancho if ancho else 1e18, 260 / alto if alto else 1e18)
    k = 1.0 if k >= 1e18 else k
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    puntos = [(320 + (x - cx) * k, 210 - (y - cy) * k) for x, y in zip(xs, ys)]
    lienzo = Lienzo()
    for i, p in enumerate(puntos):
        for q in puntos[i + 1:]:
            lienzo.linea(*p, *q, color=GRIS, grosor=1, trazos=True, nombre="par")
    for c, (px, py) in zip(cargas, puntos):
        color = ROJO if c["q"] >= 0 else AZUL
        lienzo.circulo(px, py, 13, color, NEGRO, nombre="carga")
        lienzo.texto(px, py + 5, "+" if c["q"] >= 0 else "−", "#ffffff", 15, "middle")
        lienzo.texto(px, py - 20, con_prefijo(c["q"], "C"), color, ancla="middle")
    lienzo.texto(320, 385, f"U = {numero(v['energia_electrostatica_U_J'], 'J')}", VERDE, ancla="middle")
    return lienzo.esquema("Sistema de cargas", f"{len(cargas)} cargas; energía electrostática "
                          f"{numero(v['energia_electrostatica_U_J'], 'J')}.",
                          "Posiciones a escala (proyección en xy); cada línea es un par que interacciona.")


def van_de_graaff(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.circulo(320, 160, 100, "#eeeeee", NEGRO, 2.5, nombre="cúpula")
    lienzo.rect(285, 260, 70, 120, "#cccccc", NEGRO, nombre="columna")
    for a in range(0, 360, 45):
        x, y = math.cos(math.radians(a)), -math.sin(math.radians(a))
        if y < 0.9:
            lienzo.flecha(320 + 104 * x, 160 + 104 * y, 320 + 145 * x, 160 + 145 * y, NARANJA, nombre="E")
    lienzo.texto(470, 110, f"R = {numero(entrada['R'], 'm')}")
    lienzo.texto(470, 135, f"E máx = {numero(entrada['E_max'], 'V/m')}", NARANJA)
    lienzo.texto(470, 160, f"Q máx = {con_prefijo(v['carga_maxima_C'], 'C')}", ROJO)
    lienzo.texto(470, 185, f"V máx = {numero(v['potencial_maximo_kV'], 'kV')}", VERDE)
    return lienzo.esquema("Generador de Van de Graaff", f"La cúpula admite hasta "
                          f"{numero(v['potencial_maximo_kV'], 'kV')} antes de la ruptura del aire.")


def solenoide(entrada, v) -> Esquema | None:
    if "tipo" in entrada and "solenoide" not in entrada["tipo"]:
        return None
    lienzo = Lienzo()
    for i in range(14):
        x = 150 + 24 * i
        lienzo.curva([(x + 9 * math.sin(math.radians(a)), 215 - 70 * math.cos(math.radians(a)))
                      for a in range(0, 361, 15)], NARANJA, 2, nombre="espira")
    for y in (190, 215, 240):
        lienzo.flecha(110, y, 540, y, AZUL, grosor=1.6, nombre="B")
    lienzo.texto(548, 219, "B", AZUL)
    if "resistencia_espira_Ohm" in entrada:  # espira que gira dentro del solenoide
        lienzo.poligono([(300, 170), (345, 185), (345, 260), (300, 245)], "none", VERDE, 3.5, nombre="espira interior")
        lienzo.arco(322, 165, 34, 30, 150, VERDE, "espira que gira", 16)
    datos = []
    for clave, rotulo, unidad in (("N", "N", ""), ("n", "n", "1/m"), ("n_espiras_por_metro", "n", "1/m"),
                                  ("L", "L", "m"), ("l", "l", "m"), ("R", "R", "m"), ("I", "I", "A"),
                                  ("area", "A", "m²"), ("N1", "N1", ""), ("N2", "N2", "")):
        if clave in entrada and isinstance(entrada[clave], (int, float)):
            datos.append(f"{rotulo} = {numero(entrada[clave], unidad)}")
    lienzo.texto(320, 330, ", ".join(datos[:5]), NEGRO, ancla="middle")
    salida = []
    for clave, rotulo, unidad in (("B_z_T", "B", "T"), ("B_centro_T", "B centro", "T"), ("B_total_T", "B", "T"),
                                  ("campo_solenoide_T", "B", "T"), ("fem_maxima_rotacio_V", "fem máx", "V"),
                                  ("inductancia_mutua_maxima_H", "M máx", "H"), ("L_mH", "L", "mH"), ("M_mH", "M", "mH"), ("energia_magnetica_J", "U", "J")):
        if clave in v:
            salida.append(f"{rotulo} = {numero(v[clave], unidad)}")
    if salida:
        lienzo.texto(320, 355, ", ".join(salida[:4]), VERDE, ancla="middle")
    return lienzo.esquema("Bobina", "Solenoide con su campo axial: " + ", ".join(datos[:5] + salida[:3]) + ".",
                          "Número de espiras dibujadas simbólico; dentro, el campo es casi uniforme.")


def espira(entrada, v) -> Esquema | None:
    R, I = entrada["R"], entrada["I"]
    lados = int(entrada["n"]) if "n" in entrada else 0
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    if lados >= 3:
        puntos = [(cx + 120 * math.cos(2 * math.pi * i / lados), cy - 120 * math.sin(2 * math.pi * i / lados))
                  for i in range(lados)]
        lienzo.poligono(puntos, "none", NARANJA, 3, nombre="espira")
    else:
        lienzo.circulo(cx, cy, 120, color=NARANJA, grosor=3, nombre="espira")
    lienzo.circulo(cx, cy, 14, color=AZUL, nombre="B saliente")
    lienzo.circulo(cx, cy, 3, AZUL, AZUL)
    lienzo.flecha(cx + 20, cy - 126, cx - 40, cy - 124, NARANJA, nombre="corriente")
    lienzo.linea(cx, cy, cx + 120, cy, GRIS, 1, True)
    lienzo.texto(cx + 60, cy - 8, f"R = {numero(R, 'm')}", GRIS, ancla="middle")
    lienzo.texto(400, 140, f"I = {numero(I, 'A')}", NARANJA)
    B = next((v[k] for k in ("B_centre_T", "campo_B_centro_T", "B_eix_T") if k in v), None)
    if B is None:
        return None
    lienzo.texto(400, 170, f"B en el centro = {numero(B, 'T')}", AZUL)
    return lienzo.esquema("Espira con corriente", f"Espira de radio {numero(R, 'm')} con {numero(I, 'A')}: campo "
                          f"en el centro {numero(B, 'T')}, saliendo del papel.",
                          "Corriente antihoraria: el campo sale hacia quien mira.")


def hilo_recto(entrada, v) -> Esquema | None:
    if "tipo" in entrada and entrada["tipo"] != "fil_cilindric":
        return None
    R, r, I = entrada["R"], entrada["r"], entrada["I"] if "I" in entrada else entrada["I_total_A"]
    mayor = max(R, r)
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.circulo(cx, cy, 150 * R / mayor, "#fde9d0", NARANJA, 2, nombre="conductor")
    lienzo.circulo(cx, cy, 150 * r / mayor, color=AZUL, grosor=2, nombre="línea de Ampère")
    for a in (0, 90, 180, 270):
        x, y = cx + 150 * r / mayor * math.cos(math.radians(a)), cy - 150 * r / mayor * math.sin(math.radians(a))
        tx, ty = -math.sin(math.radians(a)), -math.cos(math.radians(a))
        lienzo.flecha(x, y, x + 34 * tx, y + 34 * ty, AZUL, nombre="B")
    lienzo.circulo(cx, cy, 4, NEGRO, NEGRO, nombre="I saliente")
    lienzo.texto(450, 130, f"R = {numero(R, 'm')}", NARANJA)
    lienzo.texto(450, 155, f"r = {numero(r, 'm')}", AZUL)
    lienzo.texto(450, 180, f"I = {numero(I, 'A')} (sale)", NEGRO)
    if "B_T" in v:
        lienzo.texto(450, 205, f"B(r) = {numero(v['B_T'], 'T')}", AZUL)
    return lienzo.esquema("Campo de un conductor recto", f"Sección del hilo de radio {numero(R, 'm')}; B se mide "
                          f"a {numero(r, 'm')} del eje y es tangente.", "Radios a escala.")


def desplazamiento(entrada, v) -> Esquema:
    Rp, r, I = entrada["R_placa"], entrada["r"], entrada["I"]
    mayor = max(Rp, r)
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.circulo(cx, cy, 150 * Rp / mayor, "#e3eefb", AZUL, 2, nombre="placa")
    lienzo.circulo(cx, cy, 150 * r / mayor, color=NARANJA, grosor=2.5, nombre="trayectoria")
    lienzo.flecha(cx, cy - 150 * r / mayor, cx - 50, cy - 150 * r / mayor, NARANJA, nombre="B")
    for x in range(-2, 3):
        for y in range(-2, 3):
            if math.hypot(x, y) * 36 < 150 * Rp / mayor - 8:
                lienzo.circulo(cx + 36 * x, cy + 36 * y, 2.5, AZUL, AZUL, nombre="E")
    lienzo.texto(440, 130, f"R placa = {numero(Rp, 'm')}", AZUL)
    lienzo.texto(440, 155, f"r = {numero(r, 'm')}", NARANJA)
    lienzo.texto(440, 180, f"I = {numero(I, 'A')}", NEGRO)
    lienzo.texto(440, 205, f"B = {numero(v['B_T'], 'T')}", NARANJA)
    return lienzo.esquema("Corriente de desplazamiento", f"Entre las placas E crece (sale del papel) y crea un B "
                          f"circular de {numero(v['B_T'], 'T')} a {numero(r, 'm')}.", "Radios a escala.")


def induccion_hilo_espira(entrada, v) -> Esquema:
    a, b, c, I1 = entrada["a"], entrada["b"], entrada["c"], entrada["I1"]
    lienzo = Lienzo()
    k = 380.0 / (a + b)
    xh = 110.0
    lienzo.linea(xh, 50, xh, 380, NARANJA, 4, nombre="hilo")
    if I1:  # corriente positiva: hacia arriba
        lienzo.flecha(xh - 16, 300 if I1 > 0 else 160, xh - 16, 160 if I1 > 0 else 300, NARANJA, nombre="I1")
    x = xh + a * k
    alto = min(c * k, 270.0)
    lienzo.rect(x, 215 - alto / 2, b * k, alto, "none", AZUL, 3, "espira")
    I2 = entrada["I2"] if "I2" in entrada else 0.0
    F = v["fuerza_neta_N"] if "fuerza_neta_N" in v else 0.0
    if I2:  # I2 > 0: en el lado cercano, en el sentido de la I1 positiva
        sube, baja = 215 - alto / 6, 215 + alto / 6
        lienzo.flecha(x + 10, baja if I2 > 0 else sube, x + 10, sube if I2 > 0 else baja, AZUL, nombre="I2")
        lienzo.texto(x + 18, 219, f"I2 = {numero(I2, 'A')}", AZUL, 12)
    if F:  # F > 0: atracción hacia el hilo
        medio = x + b * k / 2
        lienzo.flecha(medio + (30 if F > 0 else -30), 215 + alto / 4, medio - (30 if F > 0 else -30),
                      215 + alto / 4, ROJO, nombre="fuerza")
        lienzo.texto(medio, 215 + alto / 4 + 20, f"F = {numero(abs(F), 'N')} "
                     f"({'atracción' if F > 0 else 'repulsión'})", ROJO, 12, "middle")
    lienzo.texto(xh - 24, 140, f"I1 = {numero(I1, 'A')}", NARANJA, ancla="end")
    lienzo.texto((xh + x) / 2, 225 + alto / 2 + 18, f"a = {numero(a, 'm')}", GRIS, ancla="middle")
    lienzo.texto(x + b * k / 2, 215 - alto / 2 - 10, f"b = {numero(b, 'm')}", AZUL, ancla="middle")
    lienzo.texto(x + b * k + 8, 219, f"c = {numero(c, 'm')}", AZUL)
    lienzo.texto(620, 45, f"M = {numero(v['inductancia_mutua_M_nH'], 'nH')}, Φ = "
                          f"{numero(v['flujo_magnetico_Wb'], 'Wb')}", VERDE, ancla="end")
    return lienzo.esquema("Hilo indefinido y espira rectangular", f"Espira a {numero(a, 'm')} del hilo; "
                          f"inductancia mutua {numero(v['inductancia_mutua_M_nH'], 'nH')}.",
                          "Distancia y anchura a escala.")


def coaxial(entrada, v) -> Esquema:
    a, b = entrada["a"], entrada["b"]
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    lienzo.circulo(cx, cy, 150, "#eeeeee", NEGRO, 3, nombre="exterior")
    lienzo.circulo(cx, cy, 150 * a / b, "#fde9d0", NARANJA, 3, nombre="interior")
    r = 150 * (a + b) / (2 * b)
    lienzo.circulo(cx, cy, r, color=AZUL, grosor=1.4, nombre="B")
    lienzo.flecha(cx, cy - r, cx - 45, cy - r, AZUL, nombre="sentido B")
    lienzo.texto(430, 140, f"a = {numero(a, 'm')}", NARANJA)
    lienzo.texto(430, 165, f"b = {numero(b, 'm')}", NEGRO)
    if "I" in entrada:
        lienzo.texto(430, 190, f"I = {numero(entrada['I'], 'A')}", NEGRO)
    lienzo.texto(430, 215, "B circular entre ambos", AZUL)
    lienzo.texto(430, 240, "(corriente interior saliendo)", GRIS, 12)
    return lienzo.esquema("Cable coaxial", f"Conductor interior de radio {numero(a, 'm')} dentro de otro de radio "
                          f"{numero(b, 'm')}; la energía viaja por el hueco.", "Sección con radios a escala.")


def generador(entrada, v) -> Esquema | None:
    if "fem_max_V" not in v:
        return None
    lienzo = Lienzo()
    lienzo.rect(40, 90, 40, 230, "#f5c2bd", ROJO, nombre="polo N")
    lienzo.rect(230, 90, 40, 230, "#c5d6f0", AZUL, nombre="polo S")
    lienzo.texto(60, 210, "N", ROJO, 18, "middle")
    lienzo.texto(250, 210, "S", AZUL, 18, "middle")
    lienzo.poligono([(115, 140), (195, 170), (195, 280), (115, 250)], "none", NARANJA, 3, nombre="bobina")
    lienzo.arco(155, 110, 40, 20, 160, VERDE, "ω", 14)
    pico = v["fem_max_V"]
    lienzo.linea(330, 210, 620, 210, GRIS)
    lienzo.curva([(330 + 290 * i / 100, 210 - 100 * math.sin(4 * math.pi * i / 100)) for i in range(101)], AZUL,
                 nombre="fem")
    lienzo.texto(340, 95, f"fem máx = {numero(pico, 'V')}", AZUL)
    lienzo.texto(340, 340, f"f = {numero(v['frequencia_Hz'], 'Hz')}", NEGRO)
    return lienzo.esquema("Generador de corriente alterna", f"Bobina que gira en un campo: fem sinusoidal de "
                          f"{numero(pico, 'V')} de amplitud.")


def faraday_region(entrada, v) -> Esquema:
    R, r = entrada["R_regio"], entrada["r"]
    mayor = max(R, r)
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.circulo(cx, cy, 150 * R / mayor, "#e3eefb", AZUL, 2, nombre="región con B")
    lienzo.circulo(cx, cy, 150 * r / mayor, color=NARANJA, grosor=2.5, nombre="trayectoria")
    for x in range(-2, 3):
        for y in range(-2, 3):
            if math.hypot(x, y) * 40 < 150 * R / mayor - 8:
                lienzo.circulo(cx + 40 * x, cy + 40 * y, 2.5, AZUL, AZUL, nombre="B")
    d = 1 if entrada["dB_dt"] >= 0 else -1
    lienzo.flecha(cx, cy - 150 * r / mayor, cx + 50 * d, cy - 150 * r / mayor, NARANJA, nombre="E inducido")
    lienzo.texto(440, 130, f"R = {numero(R, 'm')}", AZUL)
    lienzo.texto(440, 155, f"r = {numero(r, 'm')}", NARANJA)
    lienzo.texto(440, 180, f"dB/dt = {numero(entrada['dB_dt'], 'T/s')}", NEGRO)
    lienzo.texto(440, 205, f"E = {numero(v['E_nc_V_m'], 'V/m')}", NARANJA)
    return lienzo.esquema("Campo eléctrico inducido", f"B sale del papel y cambia a {numero(entrada['dB_dt'])} T/s: "
                          f"aparece E circular de {numero(v['E_nc_V_m'], 'V/m')} a {numero(r, 'm')}.",
                          "Sentido del campo inducido según Lenz (se opone al cambio de flujo).")


def lorentz_vectores(entrada, v) -> Esquema | None:
    if not entrada["mode"].startswith("particula"):
        return None
    vel, B = entrada["v_vec"], entrada["B_vec"]
    F = [v["F_x_N"], v["F_y_N"], v["F_z_N"]]
    lienzo, cx, cy = Lienzo(), 300.0, 230.0

    def proy(p):  # isométrica: x hacia delante-izquierda, y a la derecha, z arriba
        return cx + 130 * (p[1] - 0.6 * p[0]), cy - 130 * (p[2] - 0.45 * p[0])

    for eje, nombre in (((1.1, 0, 0), "x"), ((0, 1.3, 0), "y"), ((0, 0, 1.2), "z")):
        lienzo.linea(cx, cy, *proy(eje), color=GRIS, grosor=1, nombre=nombre)
        lienzo.texto(*proy(eje), nombre, GRIS)
    for vector, color, rotulo in ((vel, VERDE, "v"), (B, AZUL, "B"), (F, ROJO, "F")):
        modulo = math.sqrt(sum(c * c for c in vector))
        if modulo:
            lienzo.flecha(cx, cy, *proy([c / modulo for c in vector]), color, rotulo, nombre=rotulo)
    lienzo.texto(620, 45, f"|F| = {numero(v['F_modul_N'], 'N')}", ROJO, ancla="end")
    return lienzo.esquema("Fuerza de Lorentz", f"Direcciones de v, B y F; |F| = {numero(v['F_modul_N'], 'N')}.",
                          "Vectores unitarios en perspectiva: indican dirección, no módulo.")
