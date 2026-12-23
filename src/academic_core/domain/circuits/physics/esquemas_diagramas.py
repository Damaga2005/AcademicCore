# SPDX-License-Identifier: MIT
"""Diagramas de bandas, cadenas ópticas y térmicas, y balances por barras."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)


def _datos(lienzo, filas, x=450, y=120) -> None:
    for i, (texto, color) in enumerate(filas):
        lienzo.texto(x, y + 24 * i, texto, color)


def niveles_fermi(entrada, v) -> Esquema:
    """Bandas con el nivel (o niveles cuasi) de Fermi respecto al intrínseco."""
    lienzo = Lienzo()
    Eg = v["Eg_eV"] if "Eg_eV" in v else entrada["bandgap_ev"] if "bandgap_ev" in entrada else None
    medio, k = 215.0, 220.0 / (Eg or 1.0)
    if Eg:
        for y, nombre, color in ((medio - Eg * k / 2, "Ec", AZUL), (medio + Eg * k / 2, "Ev", ROJO)):
            lienzo.linea(100, y, 420, y, color, 3, nombre=nombre)
            lienzo.texto(92, y + 4, nombre, color, ancla="end")
    else:
        k = 110 / max(abs(v["EF_n_menos_Ei_eV"]), abs(v["Ei_menos_EF_p_eV"]), 1e-9)
    lienzo.linea(100, medio, 420, medio, GRIS, 1.4, True, nombre="Ei")
    lienzo.texto(92, medio + 4, "Ei", GRIS, ancla="end")
    if "EF_n_menos_Ei_eV" in v:
        for nivel, nombre, color in ((v["EF_n_menos_Ei_eV"], "EF electrones", VERDE),
                                     (-v["Ei_menos_EF_p_eV"], "EF huecos", NARANJA)):
            lienzo.linea(100, medio - nivel * k, 420, medio - nivel * k, color, 2.2, True, nombre=nombre)
            lienzo.texto(430, medio - nivel * k + 4, f"{nombre}: {numero(nivel, 'eV')}", color, 12)
        texto = f"separación {numero(v['delta_EF_eV'], 'eV')}"
    else:
        nivel = v["EF_menos_Ei_eV"] if "EF_menos_Ei_eV" in v else v["delta_ef_respecto_ei_ev"]
        if "nd_donantes_m3" in entrada and entrada["na_aceptores_m3"] > entrada["nd_donantes_m3"]:
            nivel = -abs(nivel)
        lienzo.linea(100, medio - nivel * k, 420, medio - nivel * k, VERDE, 2.4, True, nombre="EF")
        lienzo.texto(430, medio - nivel * k + 4, f"EF − Ei = {numero(nivel, 'eV')}", VERDE)
        texto = f"EF queda {numero(abs(nivel), 'eV')} {'por encima' if nivel >= 0 else 'por debajo'} del intrínseco"
    lienzo.texto(260, 385, texto, NEGRO, ancla="middle")
    return lienzo.esquema("Nivel de Fermi", texto[0].upper() + texto[1:] + ".", "Energías a escala.")


def metal_semiconductor(entrada, v) -> Esquema:
    lienzo = Lienzo()
    phi = v["barrera_n_eV"] if entrada["tipo"] == "n" else v["barrera_p_eV"]
    Eg = entrada["Eg_eV"]
    k = 200 / (Eg + 0.3)
    ef = 215.0
    d = entrada["posicion_fermi_desde_banda_eV"]
    ec = ef - d * k if entrada["tipo"] == "n" else ef - (Eg - d) * k
    lienzo.rect(40, ef, 200, 160, "#d9d9d9", NEGRO, 1.4, "metal")
    lienzo.linea(40, ef, 600, ef, GRIS, 1.4, True, nombre="EF")
    borde = ef - v["barrera_n_eV"] * k
    for base, nombre, color in ((ec, "Ec", AZUL), (ec + Eg * k, "Ev", ROJO)):
        salto = borde - ec
        lienzo.curva([(240 + 6 * i, base + salto * (1 - i / 40) ** 2) for i in range(41)] + [(600, base)], color, 2.4,
                     nombre=nombre)
        lienzo.texto(606, base + 4, nombre, color)
    lienzo.texto(140, 260, "metal", NEGRO, ancla="middle")
    lienzo.texto(420, 395, f"semiconductor tipo {entrada['tipo']}", NEGRO, ancla="middle")
    lienzo.texto(250, 45, f"barrera {numero(phi, 'eV')}: {v['clasificacion']}", VERDE)
    return lienzo.esquema("Contacto metal-semiconductor", f"Barrera de {numero(phi, 'eV')}; {v['clasificacion']}.",
                          "Alturas de barrera y gap a escala; la curvatura es esquemática.")


def bandas_parabolicas(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 250.0, 340.0
    E, k1 = entrada["E_evaluacion_eV"], entrada["k_m1"]
    lienzo.linea(40, cy, 460, cy, GRIS)
    lienzo.linea(cx, 370, cx, 50, GRIS)
    Ek = v["energia_en_k_eV"]
    tope = max(E, Ek) * 1.4
    if not (k1 and Ek):
        return None  # en k = 0 no hay estado que situar sobre la parábola
    kmax = k1 * math.sqrt(tope / Ek)
    lienzo.curva([(cx + 190 * i / 50, cy - 270 * Ek * ((i / 50 * kmax) / k1) ** 2 / tope) for i in range(-50, 51)], AZUL,
                 2.4, nombre="E(k)")
    x = cx + 190 * k1 / kmax
    y = cy - 270 * Ek / tope
    lienzo.circulo(x, y, 6, ROJO, ROJO, nombre="estado")
    lienzo.linea(x, y, x, cy, ROJO, 1, True)
    lienzo.texto(x + 10, y, f"E(k) = {numero(Ek, 'eV')}", ROJO)
    lienzo.texto(cx + 8, 58, "E", GRIS)
    lienzo.texto(470, cy + 4, "k", GRIS)
    _datos(lienzo, [(f"m* = {numero(entrada['masa_efectiva_rel'])} me", NEGRO),
                    (f"vg = {numero(v['velocidad_grupo_m_s'], 'm/s')}", VERDE)], 470, 140)
    return lienzo.esquema("Banda parabólica", f"Energía {numero(Ek, 'eV')} en k = {numero(k1, '1/m')}.", "A escala.")


def cadena(entrada, v) -> Esquema | None:
    """Cadena de bloques: enlace óptico, polarizadores, rotación óptica y litografía."""
    lienzo = Lienzo()
    if "atenuacion_fibra_dB" in entrada:
        bloques = [("fuente", numero(entrada["potencia_fuente_dBm"], "dBm")), ("fibra", "−" + numero(entrada["atenuacion_fibra_dB"], "dB")),
                   ("inserción", "−" + numero(entrada["perdida_insercion_dB"], "dB")), ("ganancia", "+" + numero(entrada["ganancia_dB"], "dB")),
                   ("detector", numero(v["corriente_media_A"], "A"))]
        titulo, texto = "Enlace óptico", f"A la salida del enlace llegan {numero(v['potencia_salida_dBm'], 'dBm')}."
    elif "elementos_opticos" in entrada:
        polarizacion = str(v["tipo_polarizacion"]).replace("eliptica", "elíptica")
        bloques = [("onda", polarizacion)] + [(str(e["tipo"]).replace("_", " ")[:14], "") for e in entrada["elementos_opticos"][:4]] \
                  + [("salida", numero(v["potencia_final_W_m2"], "W/m²") if "potencia_final_W_m2" in v else "")]
        titulo, texto = "Cadena de elementos de polarización", f"Entra luz con polarización {polarizacion}."
    else:
        return None
    paso = 600 / len(bloques)
    for i, (nombre, valor) in enumerate(bloques):
        x = 20 + paso * i
        lienzo.rect(x + 6, 180, paso - 24, 60, "#eef2f7", AZUL, 2, nombre)
        lienzo.fijo(x + 6 + (paso - 24) / 2, 214, nombre, NEGRO, 11, "middle")
        lienzo.texto(x + 6 + (paso - 24) / 2, 265, valor, VERDE, 12, "middle")
        if i:
            lienzo.flecha(x - 18, 210, x + 6, 210, NARANJA, nombre="luz")
    lienzo.texto(320, 120, texto, NEGRO, ancla="middle")
    return lienzo.esquema(titulo, texto, "Diagrama de bloques en orden de paso.")


def actividad_optica(entrada, v) -> Esquema:
    a = math.radians(v["angulo_rotacion_grados"])
    lienzo = Lienzo()
    lienzo.rect(230, 165, 180, 100, "#eef2f7", AZUL, 2, "muestra")
    lienzo.flecha(60, 215, 228, 215, NARANJA, nombre="entra")
    lienzo.flecha(412, 215, 580, 215, NARANJA, nombre="sale")
    lienzo.flecha(110, 265, 110, 165, ROJO, nombre="E entrada")
    lienzo.flecha(500 - 50 * math.sin(a), 215 + 50 * math.cos(a), 500 + 50 * math.sin(a), 215 - 50 * math.cos(a), ROJO, nombre="E salida")
    lienzo.linea(500, 160, 500, 270, GRIS, 1, True)
    lienzo.texto(320, 220, f"{numero(entrada['longitud_dm'])} dm", NEGRO, ancla="middle")
    lienzo.texto(500, 130, f"giro {numero(v['angulo_rotacion_grados'], '°')}", ROJO, ancla="middle")
    return lienzo.esquema("Actividad óptica", f"El plano de polarización gira {numero(v['angulo_rotacion_grados'], '°')}.",
                          "Ángulo a escala.")


def prisma(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.poligono([(320, 80), (170, 340), (470, 340)], "#e3eefb", AZUL, 2, nombre="prisma")
    lienzo.flecha(50, 260, 232, 232, GRIS, nombre="incidente")
    lienzo.linea(232, 232, 408, 232, NARANJA, 2)
    for dy, color in ((40, ROJO), (70, NARANJA), (100, MORADO)):
        lienzo.flecha(408, 232, 590, 232 + dy, color, nombre="dispersado")
    lienzo.texto(320, 370, f"{entrada['vidrio']}: n = {numero(v['indice_n'])} a {numero(v['longitud_onda_um'], 'μm')}; "
                           f"Abbe {numero(v['Vd_calculado'])}", NEGRO, ancla="middle")
    return lienzo.esquema("Dispersión en un vidrio", f"Índice {numero(v['indice_n'])} del vidrio {entrada['vidrio']}.",
                          "Desviaciones ilustrativas, no calculadas.")


def fibra(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(40, 130, 560, 170, "#eef2f7", GRIS, 1.4, "revestimiento")
    lienzo.rect(40, 170, 560, 90, "#e3eefb", AZUL, 1.6, "núcleo")
    lienzo.flecha(40, 215, 600, 215, VERDE, nombre="modo axial")
    lienzo.curva([(40 + 56 * i, 172 if i % 2 else 258) for i in range(11)], NARANJA, 2, nombre="modo oblicuo")
    lienzo.texto(50, 150, f"n2 = {numero(entrada['n2'])}", GRIS)
    lienzo.texto(50, 190, f"n1 = {numero(entrada['n1'])}", AZUL)
    lienzo.texto(320, 340, f"NA = {numero(v['apertura_numerica'])}, V = {numero(v['parametro_V'])}, τ = "
                           f"{numero(v['tau_total_s'], 's')}", NEGRO, ancla="middle")
    return lienzo.esquema("Dispersión en una fibra", "El rayo que rebota recorre más camino y llega más tarde.",
                          "Trayectorias cualitativas.")


def litografia(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(200, 60, 240, 14, "#555555", NEGRO, 1, "máscara")
    lienzo.rect(300, 60, 40, 14, "#ffffff", NEGRO, 1, "abertura")
    lienzo.poligono([(180, 150), (460, 150), (430, 185), (210, 185)], "#e3eefb", AZUL, 2, nombre="lente")
    for x in (215, 425):
        lienzo.linea(x, 185, 320, 300, MORADO, 1.6, nombre="haz")
    lienzo.rect(150, 300, 340, 28, "#f6e7b0", NARANJA, 1.4, "resina")
    lienzo.rect(150, 328, 340, 40, "#cccccc", NEGRO, 1.4, "oblea")
    lienzo.texto(330, 100, f"λ = {numero(entrada['lambda_nm'], 'nm')}", MORADO)
    _datos(lienzo, [(f"NA = {numero(entrada['NA'])}", NEGRO), (f"CD = {numero(v['CD_min_nm'], 'nm')}", VERDE),
                    (f"DOF = {numero(v['DOF_total_nm'], 'nm')}", NEGRO), (f"dosis ×{numero(v['margen_dosis'])}", NARANJA)], 505, 200)
    return lienzo.esquema("Litografía", f"Detalle mínimo {numero(v['CD_min_nm'], 'nm')}.", "Columna óptica esquemática.")


def calor_cilindro(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 230.0, 215.0
    lienzo.circulo(cx, cy, 140, "#d9d9d9", NEGRO, 2, nombre="pared")
    lienzo.circulo(cx, cy, 140 * entrada["R1"] / entrada["R2"], "#cfe2f9", AZUL, 2, nombre="fluido")
    for a in range(0, 360, 60):
        ux, uy = math.cos(math.radians(a)), math.sin(math.radians(a))
        d = 1 if entrada["T_exterior"] >= entrada["T_inicial"] else -1
        r0, r1 = (185, 145) if d > 0 else (145, 185)
        lienzo.flecha(cx + r0 * ux, cy + r0 * uy, cx + r1 * ux, cy + r1 * uy, ROJO, nombre="calor")
    _datos(lienzo, [(f"dentro {numero(entrada['T_inicial'], '°C')}", AZUL), (f"fuera {numero(entrada['T_exterior'], '°C')}", ROJO),
                    (f"R térmica {numero(v['resistencia_termica'], 'K/W')}", NEGRO),
                    (f"τ = {numero(v['constante_tiempo_minutos'], 'min')}", VERDE)], 440, 150)
    return lienzo.esquema("Calentamiento de un recipiente cilíndrico", f"Constante de tiempo "
                          f"{numero(v['constante_tiempo_minutos'], 'min')}.", "Radios a escala (sección).")


def placa_termica(entrada, v) -> Esquema:
    lienzo = Lienzo()
    claves = [k for k in ("T_borde_izquierda_K", "T_borde_derecha_K", "T_borde_arriba_K", "T_borde_abajo_K",
                          "T_izquierda_K", "T_derecha_K") if k in entrada]
    media = sum(entrada[k] for k in claves) / len(claves)

    def tono(clave):  # rojo el borde más caliente que la media, azul el más frío
        return ROJO if entrada[clave] > media else AZUL if entrada[clave] < media else NEGRO

    if "n_puntos_y" in entrada:
        lienzo.rect(170, 90, 260, 260, "#fbeee0", NEGRO, 1.4, "placa")
        for x, y, clave, ancla in ((160, 224, "T_borde_izquierda_K", "end"), (440, 224, "T_borde_derecha_K", "start"),
                                   (300, 78, "T_borde_arriba_K", "middle"), (300, 374, "T_borde_abajo_K", "middle")):
            lienzo.texto(x, y, numero(entrada[clave], "K"), tono(clave), ancla=ancla)
    else:
        lienzo.rect(90, 190, 460, 50, "#fbeee0", NEGRO, 1.4, "barra")
        lienzo.texto(80, 220, numero(entrada["T_izquierda_K"], "K"), tono("T_izquierda_K"), ancla="end")
        lienzo.texto(560, 220, numero(entrada["T_derecha_K"], "K"), tono("T_derecha_K"))
    lienzo.circulo(300 if "n_puntos_y" in entrada else 320, 215, 6, NEGRO, NEGRO, nombre="centro")
    lienzo.texto(320, 130 if "n_puntos_y" not in entrada else 250, f"centro {numero(v['T_centro_K'], 'K')}", NEGRO, ancla="middle")
    lienzo.texto(620, 45, f"t = {numero(entrada['t_final_s'], 's')}", NEGRO, ancla="end")
    return lienzo.esquema("Conducción de calor", f"Temperatura en el centro tras {numero(entrada['t_final_s'], 's')}: "
                          f"{numero(v['T_centro_K'], 'K')}.", "Temperaturas de los bordes fijas.")


def dos_camaras(entrada, v) -> Esquema | None:
    V1 = entrada["V1"] if "V1" in entrada else None
    if V1 is None or "V2" not in entrada:
        return None
    V2 = entrada["V2"]
    k = 240 / max(V1, V2)
    lienzo = Lienzo()
    for x, V, rotulo, n in ((60, V1, "antes", 1), (340, V2, "después", 2)):
        ancho = V * k
        lienzo.rect(x, 140, ancho, 140, "#eef2f7", NEGRO, 2, rotulo)
        for i in range(18):
            lienzo.circulo(x + 10 + (i * 53) % max(ancho - 20, 1), 152 + (i * 37) % 116, 4, AZUL, AZUL, nombre="molécula")
        lienzo.texto(x + ancho / 2, 305, f"V{n} = {numero(V, 'm³')}", NEGRO, ancla="middle")
        if f"T{n}" in entrada:
            lienzo.texto(x + ancho / 2, 328, f"T{n} = {numero(entrada[f'T{n}'], 'K')}", ROJO, ancla="middle")
    lienzo.texto(320, 90, f"ΔS = {numero(v['delta_S_J_K'], 'J/K')}", VERDE, 16, "middle")
    return lienzo.esquema("Cambio de entropía de un gas", f"Del volumen {numero(V1, 'm³')} al {numero(V2, 'm³')}: ΔS = "
                          f"{numero(v['delta_S_J_K'], 'J/K')}.", "Volúmenes a escala.")


def vacantes(entrada, v) -> Esquema:
    lienzo = Lienzo()
    huecos = {(2, 3), (6, 1)}
    for i in range(9):
        for j in range(6):
            x, y = 90 + 45 * i, 90 + 45 * j
            if (i, j) in huecos:
                lienzo.circulo(x, y, 15, color=ROJO, grosor=2, nombre="vacante")
            else:
                lienzo.circulo(x, y, 15, AZUL, NEGRO, 1, nombre="átomo")
    _datos(lienzo, [(f"T = {numero(entrada['T_K'], 'K')}", NEGRO), (f"fracción {numero(v['fraccion_vacantes'])}", ROJO),
                    (f"{numero(v['numero_por_m3'])} por m³", NEGRO)], 490, 180)
    return lienzo.esquema("Vacantes en un cristal", f"A {numero(entrada['T_K'], 'K')} falta una fracción "
                          f"{numero(v['fraccion_vacantes'])} de los átomos.", "Proporción de huecos muy exagerada.")


def superconductor(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    meissner = v["estado"].startswith("superconductor")
    lienzo.circulo(cx, cy, 90, "#e3eefb", AZUL, 3, nombre="muestra")
    for y0 in (105, 160, 215, 270, 325):
        if meissner:
            s = 0 if y0 == 215 else math.copysign(1, y0 - 215)
            pts = [(50 + 7 * i, y0 + (s or 1) * max(0, 112 - abs(y0 - 215)) * math.exp(-(((50 + 7 * i) - cx) / 90) ** 2))
                   for i in range(61)]
            if y0 == 215:
                lienzo.linea(50, y0, cx - 92, y0, ROJO, 1.6, nombre="B")
                lienzo.linea(cx + 92, y0, 480, y0, ROJO, 1.6, nombre="B")
                continue
            lienzo.curva(pts, ROJO, 1.6, nombre="B")
        else:
            lienzo.flecha(50, y0, 480, y0, ROJO, grosor=1.6, nombre="B")
    _datos(lienzo, [(f"T = {numero(entrada['T_K'], 'K')}, Tc = {numero(entrada['Tc_K'], 'K')}", NEGRO),
                    (f"B = {numero(v['B_aplicado_T'], 'T')}", ROJO), (f"Bc = {numero(v['Bc_T'], 'T')}", NEGRO),
                    (v["estado"], VERDE)], 460, 60)
    return lienzo.esquema("Efecto Meissner", f"Estado: {v['estado']}.", "Líneas de campo cualitativas.")


def recombinacion(entrada, v) -> Esquema:
    lienzo = Lienzo()
    for y, nombre, color in ((90, "Ec", AZUL), (210, "trampa", GRIS), (330, "Ev", ROJO)):
        lienzo.linea(130, y, 430, y, color, 3 if nombre != "trampa" else 2, nombre == "trampa", nombre=nombre)
        lienzo.texto(122, y + 4, nombre, color, ancla="end")
    lienzo.circulo(280, 90, 8, AZUL, NEGRO, nombre="electrón")
    lienzo.circulo(280, 330, 8, "#ffffff", ROJO, 2, nombre="hueco")
    lienzo.flecha(280, 100, 280, 200, NEGRO, nombre="captura de electrón")
    lienzo.flecha(280, 220, 280, 320, NEGRO, nombre="captura de hueco")
    _datos(lienzo, [(f"n = {numero(entrada['n_m3'])} m⁻³", AZUL), (f"p = {numero(entrada['p_m3'])} m⁻³", ROJO),
                    (f"R = {numero(v['recombinacion_neta_m3_s'])} m⁻³/s", VERDE)], 445, 180)
    return lienzo.esquema("Recombinación por trampas", "Un electrón y un hueco se recombinan a través de un nivel "
                          "intermedio (Shockley-Read-Hall).", "Trampa dibujada a media banda.")


def efecto_hall(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.poligono([(120, 180), (460, 180), (520, 130), (180, 130)], "#e3eefb", AZUL, 2, nombre="cara superior")
    lienzo.rect(120, 180, 340, 60, "#cfe2f9", AZUL, 2, "lámina")
    lienzo.flecha(60, 210, 118, 210, NEGRO, "I", nombre="I")
    lienzo.flecha(320, 120, 320, 50, VERDE, "B", nombre="B")
    lienzo.texto(320, 290, f"V Hall = {numero(v['voltaje_hall_V'], 'V')}", ROJO, ancla="middle")
    lienzo.texto(320, 315, f"RH = {numero(v['coeficiente_hall_m3_C'], 'm³/C')}, σ = {numero(v['conductividad_S_m'], 'S/m')}",
                 NEGRO, ancla="middle")
    lienzo.texto(320, 340, f"v deriva = {numero(v['velocidad_deriva_electrones_m_s'], 'm/s')}", GRIS, ancla="middle")
    lienzo.texto(130, 265, f"I = {numero(entrada['corriente_A'], 'A')}, B = {numero(entrada['B_T'], 'T')}, grosor "
                           f"{numero(entrada['espesor_m'], 'm')}", NEGRO)
    return lienzo.esquema("Efecto Hall", f"Aparece una tensión transversal de {numero(v['voltaje_hall_V'], 'V')}.",
                          "B perpendicular a la lámina; el signo de V indica el portador.")


def triangulacion(entrada, v) -> Esquema | None:
    pos, d = entrada["sensores_posiciones"], entrada["direccion_onda"]
    centro = [sum(p[i] for p in pos) / len(pos) for i in range(3)]
    ancho = max(max(abs(p[i] - centro[i]) for p in pos) for i in range(3)) or 1.0
    lienzo, cx, cy = Lienzo(), 300.0, 230.0

    def proy(x, y, z):
        return cx + y - 0.6 * x, cy - z + 0.45 * x

    for eje, n in (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")):
        lienzo.linea(cx, cy, *proy(*[c * 170 for c in eje]), color=GRIS, grosor=1, nombre=n)
        lienzo.texto(*proy(*[c * 182 for c in eje]), n, GRIS)
    for i, p in enumerate(pos):
        x, y = proy(*[130 * (p[k] - centro[k]) / ancho for k in range(3)])
        lienzo.circulo(x, y, 9, AZUL, NEGRO, nombre="sensor")
        lienzo.texto(x + 14, y - 8, f"S{i + 1}: {numero(v['retardos_relativos_s'][i], 's')}", AZUL, 12)
    m = math.sqrt(sum(c * c for c in d))
    if m:
        px, py = proy(*[c / m * 90 for c in d])
        lienzo.flecha(110 - (px - cx) / 2, 100 - (py - cy) / 2, 110 + (px - cx) / 2, 100 + (py - cy) / 2, ROJO, "onda",
                      nombre="onda")
    return lienzo.esquema("Red de sensores", "Cada sensor recibe la onda con un retardo distinto; con ellos se "
                          "deduce la dirección.", "Posiciones a escala entre sí, en perspectiva.")


def _relojes(v, g) -> Esquema | None:
    """Sin longitudes en el enunciado: el mismo intervalo en el reloj propio y en el del laboratorio."""
    if "tiempo_dilatado_s" not in v:
        return None
    t0, t = v["tiempo_propio_s"], v["tiempo_dilatado_s"]
    lienzo = Lienzo()
    lienzo.rect(100, 120, 420 / g, 50, "#e3eefb", AZUL, 2, "propio")
    lienzo.rect(100, 260, 420, 50, "#f9d9d6", ROJO, 2, "laboratorio")
    lienzo.texto(100, 110, f"reloj que viaja: {numero(t0, 's')}", AZUL)
    lienzo.texto(100, 250, f"reloj del laboratorio: {numero(t, 's')}", ROJO)
    lienzo.texto(320, 370, f"β = {numero(v['velocidad_fraccion_c_beta'])}, γ = {numero(g)}", NEGRO, ancla="middle")
    return lienzo.esquema("Dilatación del tiempo", f"Con γ = {numero(g)}, {numero(t0, 's')} del reloj que viaja son "
                          f"{numero(t, 's')} en el laboratorio.", "Duraciones a escala.")


def longitudes_relativistas(entrada, v) -> Esquema:
    g = v["factor_lorentz_gamma"]
    if "longitud_propia_m" not in v:
        return _relojes(v, g)
    lienzo = Lienzo()
    lienzo.rect(100, 120, 420, 50, "#e3eefb", AZUL, 2, "en reposo")
    lienzo.rect(100, 260, 420 / g, 50, "#f9d9d6", ROJO, 2, "en movimiento")
    lienzo.flecha(110 + 420 / g, 285, 190 + 420 / g, 285, ROJO, "v", nombre="v")
    lienzo.texto(100, 110, f"en reposo: {numero(v['longitud_propia_m'], 'm')}", AZUL)
    lienzo.texto(100, 250, f"medida en movimiento: {numero(v['longitud_contraida_m'], 'm')}", ROJO)
    lienzo.texto(320, 370, f"β = {numero(v['velocidad_fraccion_c_beta'])}, γ = {numero(g)}", NEGRO, ancla="middle")
    return lienzo.esquema("Contracción de longitudes", f"Con γ = {numero(g)} la longitud se acorta a "
                          f"{numero(v['longitud_contraida_m'], 'm')}.", "Longitudes a escala.")


def radar_pulsado(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(60, 180, 70, 70, "#999999", NEGRO, nombre="radar")
    lienzo.circulo(500, 215, 26, "#f9d9d6", ROJO, 2, nombre="blanco")
    lienzo.flecha(135, 195, 470, 195, AZUL, nombre="ida")
    lienzo.flecha(470, 235, 135, 235, VERDE, nombre="eco")
    lienzo.texto(300, 180, "pulso", AZUL, ancla="middle")
    lienzo.texto(300, 260, "eco", VERDE, ancla="middle")
    lienzo.texto(320, 100, f"alcance máximo {numero(v['L_max_m'], 'm')}", NEGRO, 15, "middle")
    lienzo.texto(320, 340, f"ida y vuelta {numero(v['T_vol_max_ns'], 'ns')}; repetición máxima "
                           f"{numero(v['f_rep_max_MHz'], 'MHz')}", NEGRO, ancla="middle")
    return lienzo.esquema("Radar de pulsos", f"Alcance máximo {numero(v['L_max_m'], 'm')}.", "No a escala.")


def calentamiento_pulso(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(260, 140, 120, 170, "#cfe2f9", AZUL, 2, "agua")
    for y in (180, 225, 270):
        lienzo.curva([(60 + 2 * i, y + 9 * math.sin(i / 4)) for i in range(96)], ROJO, 1.8, nombre="onda")
    _datos(lienzo, [(f"radio {numero(entrada['radi_cilindre_m'], 'm')}", NEGRO), (f"altura {numero(entrada['altura_H_m'], 'm')}", NEGRO),
                    (f"ΔT = {numero(entrada['delta_T_K'], 'K')}", ROJO), (f"Q = {numero(v['calor_absorbit_J'], 'J')}", VERDE),
                    (f"E0 = {numero(v['E0_kV_m'], 'kV/m')}", ROJO)], 430, 150)
    return lienzo.esquema("Calentamiento por un pulso", f"Para subir {numero(entrada['delta_T_K'], 'K')} hacen falta "
                          f"{numero(v['calor_absorbit_J'], 'J')}.")


def amplitudes_fasoriales(entrada, v) -> Esquema | None:
    if "amplitud_Ax" not in v:
        return None
    Ax, Ay = v["amplitud_Ax"], v["amplitud_Ay"]
    k = 140 / max(Ax, Ay, 1e-30)
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.linea(cx - 170, cy, cx + 170, cy, GRIS)
    lienzo.linea(cx, cy - 170, cx, cy + 170, GRIS)
    px, py = v["fase_phix_rad"], v["fase_phiy_rad"]
    lienzo.curva([(cx + k * Ax * math.cos(t / 20 + px), cy - k * Ay * math.cos(t / 20 + py)) for t in range(127)], ROJO, 2.2,
                 nombre="elipse")
    t0 = v["campo_inst_t0"]
    if t0[0] or t0[1]:
        lienzo.flecha(cx, cy, cx + k * t0[0], cy - k * t0[1], AZUL, "E(0)", nombre="E")
    _datos(lienzo, [(f"Ax = {numero(Ax)}", NEGRO), (f"Ay = {numero(Ay)}", NEGRO),
                    (f"δ = {numero(py - px, 'rad')}", NEGRO)], 460, 160)
    return lienzo.esquema("Polarización", "Curva que describe la punta del campo eléctrico en el plano xy.",
                          "A escala; componente z no dibujada.")


def seidel_frente(entrada, v) -> Esquema:
    nombres = [k for k in v if k.startswith("W_borde") and k.endswith("_lambdas")]
    lienzo = Lienzo()
    lienzo.circulo(200, 215, 130, "#eef2f7", AZUL, 2, nombre="pupila")
    for k in nombres:
        ang = math.radians(float(k.split("theta")[1].split("_")[0]))
        x, y = 200 + 130 * math.cos(ang), 215 - 130 * math.sin(ang)
        lienzo.circulo(x, y, 6, ROJO, ROJO, nombre="borde")
        lienzo.texto(x, y - 12, f"{numero(v[k])} λ", ROJO, ancla="middle")
    _datos(lienzo, [(f"{k.replace('termino_', '').replace('_borde_lambdas', '').replace('_', ' ')}: {numero(v[k])} λ", NEGRO)
                    for k in v if k.startswith("termino_")], 390, 150)
    return lienzo.esquema("Frente de onda con aberraciones", "Error de frente de onda en el borde de la pupila según "
                          "la dirección.", "Pupila de salida vista de frente.")


def equilibrio_3d(entrada, v) -> Esquema | None:
    dirs = entrada["direcciones"]
    lienzo, cx, cy = Lienzo(), 300.0, 230.0

    def proy(d, largo):
        m = math.sqrt(sum(c * c for c in d)) or 1.0
        x, y, z = (c / m * largo for c in d)
        return cx + y - 0.6 * x, cy - z + 0.45 * x

    for eje, n in (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")):
        lienzo.linea(cx, cy, *proy(eje, 190), color=GRIS, grosor=1, nombre=n)
        lienzo.texto(*proy(eje, 202), n, GRIS)
    tope = max(abs(v[f"magnitud_{i}_N"]) for i in range(1, len(dirs) + 1))
    for i, d in enumerate(dirs, 1):
        mag = v[f"magnitud_{i}_N"]
        if abs(mag) <= 1e-9 * tope:  # nula: no se dibuja como si empujara
            lienzo.texto(440, 330 + 20 * i, f"F{i} = 0 N", GRIS)
            continue
        sentido = [c if mag >= 0 else -c for c in d]
        lienzo.flecha(cx, cy, *proy(sentido, 130), (AZUL, ROJO, VERDE)[(i - 1) % 3], f"F{i} = {numero(mag, 'N')}",
                      nombre=f"F{i}")
    for i, f in enumerate(entrada["fuerzas_conocidas_N"], 1):
        if any(f):
            lienzo.flecha(cx, cy, *proy(f, 110), NEGRO, f"conocida {i}", nombre="conocida")
    lienzo.circulo(cx, cy, 6, NEGRO, NEGRO, nombre="nudo")
    return lienzo.esquema("Equilibrio de un punto", "Las incógnitas se ajustan para que la suma de fuerzas sea cero.",
                          "Direcciones en perspectiva; longitudes iguales.")


def centro_masas_continuo(entrada, v) -> Esquema | None:
    lienzo = Lienzo()
    if "geometria" in entrada:
        if entrada["geometria"] != "alambre_semicircular":
            return None
        R = entrada["R"]
        lienzo.arco(320, 300, 180, 0, 180, AZUL)
        lienzo.linea(100, 300, 540, 300, GRIS, 1, True)
        y = 300 - 180 * v["y_CM"] / R
        lienzo.circulo(320, y, 7, ROJO, ROJO, nombre="CM")
        lienzo.texto(332, y + 4, f"CM a {numero(v['y_CM'], 'm')}", ROJO)
        lienzo.texto(320, 340, f"R = {numero(R, 'm')}", NEGRO, ancla="middle")
        texto = f"El centro de masas queda a {numero(v['y_CM'], 'm')} del diámetro, fuera del alambre."
    else:
        L = v["longitud_L"]
        for i in range(40):
            gris = 235 - int(160 * i / 39)
            lienzo.rect(80 + 12 * i, 190, 12.5, 40, f"#{gris:02x}{gris:02x}{gris:02x}", "none", nombre="barra")
        x = 80 + 480 * v["x_CM"] / L
        lienzo.circulo(x, 210, 8, ROJO, ROJO, nombre="CM")
        lienzo.flecha(x, 280, x, 236, ROJO, nombre="x_CM")
        lienzo.texto(x, 300, f"x_CM = {numero(v['x_CM'], 'm')}", ROJO, ancla="middle")
        lienzo.texto(80, 170, "0", NEGRO)
        lienzo.texto(560, 170, f"L = {numero(L, 'm')}", NEGRO, ancla="end")
        texto = f"La barra pesa más hacia un extremo: el CM está en {numero(v['x_CM'], 'm')}."
    return lienzo.esquema("Centro de masas de un cuerpo continuo", texto, "Posición a escala.")
