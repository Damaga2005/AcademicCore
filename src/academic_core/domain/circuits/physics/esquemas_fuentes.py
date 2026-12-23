# SPDX-License-Identifier: MIT
"""Fuentes y campos electromagnéticos, circuitos y conductores."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, con_prefijo, numero)


def _datos(lienzo, filas, x=440, y=120) -> None:
    for i, (texto, color) in enumerate(filas):
        lienzo.texto(x, y + 24 * i, texto, color)


def arco_cargado(entrada, v) -> Esquema | None:
    if "tipo" in entrada and entrada["tipo"] != "arco":
        return None
    t1, t2, R = entrada["theta_1"], entrada["theta_2"], entrada["R"]
    lienzo, cx, cy = Lienzo(), 250.0, 230.0
    lienzo.linea(40, cy, 460, cy, GRIS)
    lienzo.linea(cx, 390, cx, 50, GRIS)
    lienzo.curva([(cx + 140 * math.cos(t1 + (t2 - t1) * i / 90), cy - 140 * math.sin(t1 + (t2 - t1) * i / 90))
                  for i in range(91)], ROJO, 7, nombre="arco")
    Ex, Ey = v["Ex_centre_V_m"], v["Ey_centre_V_m"]
    m = math.hypot(Ex, Ey)
    if m:
        lienzo.flecha(cx, cy, cx + 110 * Ex / m, cy - 110 * Ey / m, NARANJA, "E", nombre="E")
    lienzo.circulo(cx, cy, 5, NEGRO, NEGRO, nombre="centro")
    _datos(lienzo, [(f"R = {numero(R, 'm')}", NEGRO), (f"θ de {numero(t1, 'rad')} a {numero(t2, 'rad')}", NEGRO),
                    (f"|E| = {numero(m, 'V/m')}", NARANJA), (f"V = {numero(v['potencial_centre_V'], 'V')}", VERDE)], 480)
    return lienzo.esquema("Arco cargado", f"Campo en el centro del arco: {numero(m, 'V/m')}.",
                          "Ángulos a escala; la densidad de carga puede variar a lo largo del arco.")


def particula_en_B(entrada, v) -> Esquema | None:
    if "radio_curvatura_R_m" not in v:
        return None
    lienzo, cx, cy = Lienzo(), 280.0, 215.0
    for x in range(80, 500, 70):
        for y in range(70, 400, 70):
            lienzo.circulo(x, y, 2.5, AZUL, AZUL, nombre="B")
    lienzo.circulo(cx, cy, 120, color=ROJO, grosor=2, nombre="órbita")
    lienzo.circulo(cx, cy - 120, 8, ROJO, NEGRO, nombre="partícula")
    antihorario = v["carga_q_C"] < 0  # B saliendo: una carga positiva gira en sentido horario
    lienzo.flecha(cx, cy - 120, cx + (-80 if antihorario else 80), cy - 120, VERDE, "v", nombre="v")
    lienzo.flecha(cx, cy - 120, cx, cy - 60, NARANJA, "F", nombre="F")
    _datos(lienzo, [(f"B = {numero(v['campo_B_T'], 'T')} (sale)", AZUL),
                    (f"R = {numero(v['radio_curvatura_R_m'], 'm')}", ROJO),
                    (f"v = {numero(v['velocidad_m_s'], 'm/s')}", VERDE)], 500, 100)
    return lienzo.esquema("Carga en un campo magnético", f"Órbita circular de radio "
                          f"{numero(v['radio_curvatura_R_m'], 'm')}.", "B perpendicular al papel; fuerza hacia el centro.")


def ciclotron(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    lienzo.arco(cx - 12, cy, 160, 90, 270, NEGRO)
    lienzo.arco(cx + 12, cy, 160, -90, 90, NEGRO)
    lienzo.linea(cx - 12, cy - 160, cx - 12, cy + 160, NEGRO, 1.5)
    lienzo.linea(cx + 12, cy - 160, cx + 12, cy + 160, NEGRO, 1.5)
    puntos, r = [], 12.0
    for i in range(241):
        a = i / 20
        r = 12 + 140 * math.sqrt(i / 240)
        puntos.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    lienzo.curva(puntos, ROJO, 1.8, nombre="espiral")
    _datos(lienzo, [(f"B = {numero(entrada['B'], 'T')}", AZUL), (f"R = {numero(entrada['R'], 'm')}", NEGRO),
                    (f"f = {numero(v['frequencia_MHz'], 'MHz')}", NEGRO), (f"K máx = {numero(v['K_max_MeV'], 'MeV')}", ROJO),
                    *([(f"{numero(v['n_voltes_requerides'])} vueltas", GRIS)] if "n_voltes_requerides" in v else [])],
           455, 100)
    return lienzo.esquema("Ciclotrón", f"Sale con {numero(v['K_max_MeV'], 'MeV')} tras crecer en espiral.",
                          "La espiral es ilustrativa: no dibuja cada vuelta real.")


def thomson(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(160, 160, 280, 160, ROJO, 6, nombre="placa superior")
    lienzo.linea(160, 270, 280, 270, AZUL, 6, nombre="placa inferior")
    x1, x2 = entrada["x1"], entrada["x2"]
    tope = v["delta_y_total_m"] or 1.0
    y1, yt = 215 - 110 * abs(v["delta_y1_mm"] / 1000 / tope), 105.0
    lienzo.curva([(40, 215), (160, 215)] + [(160 + 120 * i / 30, 215 - (215 - y1) * (i / 30) ** 2) for i in range(31)]
                 + [(540, yt)], NARANJA, 2.2, nombre="haz")
    lienzo.linea(540, 60, 540, 370, NEGRO, 4, nombre="pantalla")
    lienzo.linea(40, 215, 540, 215, GRIS, 1, True)
    lienzo.flecha(560, 215, 560, yt, VERDE, nombre="Δy")
    lienzo.texto(570, 165, numero(v["delta_y_total_mm"], "mm"), VERDE)
    lienzo.texto(220, 145, f"x1 = {numero(x1, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(400, 240, f"x2 = {numero(x2, 'm')}", NEGRO, ancla="middle")
    lienzo.texto(320, 390, f"v0 = E/B = {numero(v['v0_m_s'], 'm/s')}", NEGRO, ancla="middle")
    return lienzo.esquema("Experimento de Thomson", f"El haz se desvía {numero(v['delta_y_total_mm'], 'mm')} en la "
                          "pantalla.", "Proporción entre desviaciones a escala; el sentido depende del signo de la carga.")


def pulso(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(40, 260, 600, 260, GRIS)
    env = [(320 + 260 * t / 100, 260 - 170 * math.exp(-((t / 38) ** 2))) for t in range(-100, 101)]
    lienzo.curva(env, ROJO, 1.6, True, nombre="envolvente")
    lienzo.curva([(320 + 260 * t / 100, 260 - 170 * math.exp(-((t / 38) ** 2)) * abs(math.cos(t / 4)))
                  for t in range(-100, 101)], AZUL, 1.4, nombre="pulso")
    fwhm = v["T_fwhm_s"]
    medio = 38 * math.sqrt(math.log(2)) * 2.6
    lienzo.linea(320 - medio, 175, 320 + medio, 175, VERDE, 2, nombre="FWHM")
    lienzo.texto(320 + medio + 8, 179, f"FWHM = {numero(fwhm, 's')}", VERDE)
    pico = v["potencia_pico_W"] if "potencia_pico_W" in v else v["potencia_pic_W"]
    energia = v["energia_pulso_J"] if "energia_pulso_J" in v else v["energia_pols_J"]
    lienzo.texto(320, 320, f"potencia de pico {numero(pico, 'W')}; energía por pulso {numero(energia, 'J')}", NEGRO,
                 ancla="middle")
    return lienzo.esquema("Pulso electromagnético", f"Pulso de anchura {numero(fwhm, 's')} y pico "
                          f"{numero(pico, 'W')}.", "Envolvente gaussiana ilustrativa; portadora no a escala.")


def fuente_plana(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(300, 70, 40, 290, "#fde9d0", NARANJA, 2, "lámina")
    for y in (120, 200, 280):
        lienzo.flecha(320, y + 30, 320, y - 30, NEGRO, nombre="K")
    for x0, x1 in ((295, 130), (345, 510)):
        for y in (150, 215, 280):
            lienzo.flecha(x0, y, x1, y, AZUL, nombre="onda")
    K = v["K0_A_m"] if "K0_A_m" in v else v["K_pic_A_m"]
    E = v["E_pico_V_m"] if "E_pico_V_m" in v else v["E_pic_0_V_m"]
    H = v["H_pico_A_m"] if "H_pico_A_m" in v else v["H_pic_0_A_m"]
    lienzo.texto(320, 50, f"K = {numero(K, 'A/m')}", NEGRO, ancla="middle")
    lienzo.texto(120, 330, f"E = {numero(E, 'V/m')}", AZUL)
    lienzo.texto(430, 330, f"H = {numero(H, 'A/m')}", AZUL)
    return lienzo.esquema("Lámina de corriente que emite", f"Lanza dos ondas planas iguales, con E = "
                          f"{numero(E, 'V/m')}.", "Emisión simétrica a ambos lados.")


def abertura(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(160, 60, 160, 170, NEGRO, 7, nombre="pantalla")
    lienzo.linea(160, 260, 160, 370, NEGRO, 7)
    for x in (60, 90, 120):
        lienzo.linea(x, 120, x, 310, AZUL, 2, nombre="frente")
    th = math.radians(min(v["angulo_divergencia_deg"], 60.0))
    for s in (-1, 1):
        lienzo.linea(160, 215 + s * 45, 560, 215 + s * (45 + 400 * math.tan(th)) if abs(400 * math.tan(th)) < 120
                     else 215 + s * 165, ROJO, 1.8, nombre="haz")
    lienzo.texto(170, 215, f"D = {numero(entrada['diametro_apertura'], 'm')}", NEGRO)
    _datos(lienzo, [(f"λ = {numero(v['longitud_onda_m'], 'm')}", AZUL),
                    (f"θ = {numero(v['angulo_divergencia_deg'], '°')}", ROJO),
                    (f"Rayleigh {numero(v['distancia_rayleigh_m'], 'm')}", NEGRO),
                    (f"Fresnel {numero(v['numero_fresnel'])}", GRIS)], 420, 60)
    return lienzo.esquema("Difracción en una abertura", f"El haz se abre {numero(v['angulo_divergencia_deg'], '°')}.",
                          "Apertura del haz limitada al lienzo.")


def antena(entrada, v) -> Esquema | None:
    if "kr" in v:
        lienzo = Lienzo()
        lienzo.linea(90, 150, 90, 280, NEGRO, 5, nombre="dipolo")
        for r, color in ((45, ROJO), (100, NARANJA), (190, AZUL), (280, AZUL)):
            lienzo.arco(90, 215, r, -40, 40, color)
        lienzo.texto(90, 320, f"λ = {numero(entrada['lambda_m'], 'm')}", NEGRO, ancla="middle")
        lienzo.texto(130, 90, "campo cercano", ROJO)
        lienzo.texto(330, 90, f"a {numero(entrada['distancia_m'], 'm')}: {v['regimen']}", AZUL)
        lienzo.texto(320, 370, f"frontera de Fraunhofer {numero(v['frontera_fraunhofer_m'], 'm')}, kr = "
                               f"{numero(v['kr'])}", NEGRO, ancla="middle")
        return lienzo.esquema("Campo cercano y lejano", f"A esa distancia el régimen es {v['regimen']}.",
                              "Distancias no a escala.")
    if entrada["mode"] != "deteccio_espira":
        return None
    lienzo = Lienzo()
    lienzo.circulo(360, 215, 100, color=NARANJA, grosor=4, nombre="espira")
    for y in (150, 215, 280):
        lienzo.flecha(40, y, 230, y, AZUL, nombre="onda")
    lienzo.texto(40, 130, f"E = {numero(entrada['E_rms'], 'V/m')}, f = {numero(entrada['frequencia_Hz'], 'Hz')}", AZUL)
    lienzo.texto(360, 220, f"r = {numero(entrada['radi_espira_m'], 'm')}", NEGRO, ancla="middle")
    lienzo.texto(360, 345, f"fem = {numero(v['fem_rms_uV'], 'μV')}", VERDE, ancla="middle")
    return lienzo.esquema("Antena de espira", f"La onda induce {numero(v['fem_rms_uV'], 'μV')} en la espira.",
                          "El plano de la espira debe contener la dirección de propagación.")


def biot_element(entrada, v) -> Esquema | None:
    if entrada["mode"] != "element_corrent":
        return None
    dl, r = entrada["dl_vec"], entrada["r_vec"]
    B = [v["dB_x_T"], v["dB_y_T"], v["dB_z_T"]]
    lienzo, cx, cy = Lienzo(), 250.0, 260.0

    def proy(p, largo):
        m = math.sqrt(sum(c * c for c in p)) or 1.0
        x, y, z = (c / m * largo for c in p)
        return cx + y - 0.6 * x, cy - z + 0.45 * x

    for eje, n in (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")):
        lienzo.linea(cx, cy, *proy(eje, 190), color=GRIS, grosor=1, nombre=n)
        lienzo.texto(*proy(eje, 200), n, GRIS)
    for vector, color, rotulo, largo in ((r, NEGRO, "r", 170), (dl, NARANJA, "I·dl", 80), (B, AZUL, "dB", 130)):
        if any(vector):
            lienzo.flecha(cx, cy, *proy(vector, largo), color, rotulo, nombre=rotulo)
    _datos(lienzo, [(f"I = {numero(entrada['I'], 'A')}", NARANJA), (f"|dB| = {numero(v['dB_modul_T'], 'T')}", AZUL)])
    return lienzo.esquema("Ley de Biot y Savart", "dB es perpendicular a la corriente y al vector posición.",
                          "Direcciones en perspectiva; longitudes no a escala.")


def espira_lados(entrada, v) -> Esquema | None:
    if "n_lados" in entrada:
        n, I = int(entrada["n_lados"]), entrada["corriente_I_A"]
        B = v["campo_B_centro_T"]
    else:
        if entrada["mode"] != "espira_quadrada":
            return None
        n, I, B = 4, entrada["I"], v["B_total_T"]
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    puntos = [(cx + 140 * math.cos(2 * math.pi * i / n + math.pi / n), cy - 140 * math.sin(2 * math.pi * i / n + math.pi / n))
              for i in range(n)]
    for a, b in zip(puntos, puntos[1:] + puntos[:1]):
        lienzo.flecha(*a, *b, NARANJA, grosor=2.5, nombre="lado")
    lienzo.circulo(cx, cy, 13, color=AZUL, nombre="B saliente")
    lienzo.circulo(cx, cy, 3, AZUL, AZUL)
    _datos(lienzo, [(f"{n} lados, I = {numero(I, 'A')}", NARANJA), (f"B centro = {numero(B, 'T')}", AZUL)], 450, 180)
    return lienzo.esquema("Espira poligonal", f"Cada lado aporta lo mismo en el centro: B = {numero(B, 'T')}.",
                          "Corriente antihoraria: B sale del papel.")


def conductores_concentricos(entrada, v) -> Esquema:
    radios = entrada["radios_m"]
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    mayor = max(radios)
    for i, r in enumerate(sorted(radios, reverse=True)):
        lienzo.circulo(cx, cy, 160 * r / mayor, "#e3eefb" if i % 2 == 0 else "#ffffff", AZUL, 2, nombre="superficie")
    _datos(lienzo, [(f"Q{i} = {numero(entrada[f'carga_Q{i}_C'], 'C')}", ROJO if entrada[f"carga_Q{i}_C"] >= 0
                     else AZUL) for i in (1, 2) if f"carga_Q{i}_C" in entrada]
           + [(f"R{i + 1} = {numero(r, 'm')}", AZUL) for i, r in enumerate(radios)]
           + [(f"V1 final = {numero(v['V1_final_V'], 'V')}", VERDE), (entrada["accion_tierra"].replace("_", " "), GRIS)], 440, 110)
    return lienzo.esquema("Conductores concéntricos", "Esfera y corteza conductoras con conexión a tierra.",
                          "Radios a escala (sección).")


def superficie_gauss(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(150, 130, 170, 170, "none", NEGRO, 2, "caja")
    lienzo.poligono([(150, 130), (210, 80), (380, 80), (320, 130)], "none", NEGRO, 1.6, nombre="tapa")
    lienzo.poligono([(320, 130), (380, 80), (380, 250), (320, 300)], "none", NEGRO, 1.6, nombre="lateral")
    flujo, Q = v["flujo_total_gauss"], v["carga_neta_encerrada_C"]
    neto = abs(flujo) > 1e-9  # sin flujo neto no se dibujan flechas que sugieran uno
    for a, b, c, d in ((150, 215, 80, 215), (320, 215, 440, 215), (260, 105, 260, 45), (235, 300, 235, 370)):
        if neto:
            if flujo < 0:
                a, b, c, d = c, d, a, b
            lienzo.flecha(a, b, c, d, NARANJA, nombre="flujo")
    if not neto:
        lienzo.texto(235, 350, "flujo neto nulo: lo que entra, sale", GRIS, ancla="middle")
    _datos(lienzo, [(f"V = {numero(v['potencial_V'], 'V')}", VERDE), (f"|E| = {numero(v['campo_E_modulo_V_m'], 'V/m')}", NARANJA),
                    (f"flujo = {numero(flujo)}", NEGRO),
                    (f"Q = {numero(Q, 'C')}", ROJO)], 455, 110)
    return lienzo.esquema("Gauss y Poisson", "El flujo que sale de la caja mide la carga que encierra.",
                          "Las flechas indican el sentido del flujo neto, no su reparto por caras.")


def hilo_poynting(entrada, v) -> Esquema | None:
    if "tipo" in entrada and entrada["tipo"] != "conductor_cilindrico_poynting":
        return None
    lienzo = Lienzo()
    lienzo.rect(100, 180, 400, 70, "#fde9d0", NARANJA, 2, "conductor")
    lienzo.flecha(130, 215, 440, 215, NEGRO, "I", nombre="I")
    for x in (180, 260, 340, 420):
        lienzo.flecha(x, 110, x, 176, ROJO, nombre="S")
        lienzo.flecha(x, 320, x, 254, ROJO, nombre="S")
    lienzo.texto(300, 95, f"Poynting {numero(v['poynting_superficie_W_m2'], 'W/m²')} hacia dentro", ROJO, ancla="middle")
    lienzo.texto(300, 350, f"disipa {numero(v['potencia_joule_disipada_W'], 'W')}; R = "
                           f"{numero(v['resistencia_conductor_Ohm'], 'Ω')}", NEGRO, ancla="middle")
    lienzo.texto(510, 219, f"L = {numero(entrada['longitud_m'], 'm')}", GRIS)
    return lienzo.esquema("Energía que entra en un conductor", "El vector de Poynting apunta hacia el eje y "
                          "repone lo que se disipa por Joule.")


def cilindro_azimutal(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 240.0, 215.0
    lienzo.circulo(cx, cy, 130, "#e3eefb", NARANJA, 4, nombre="corriente azimutal")
    lienzo.flecha(cx, cy - 130, cx - 60, cy - 130, NARANJA, "K", nombre="K")
    for x in (-50, 0, 50):
        for y in (-50, 0, 50):
            lienzo.circulo(cx + x, cy + y, 3, AZUL, AZUL, nombre="B")
    _datos(lienzo, [(f"R = {numero(entrada['R'], 'm')}", NEGRO), (f"t = {numero(entrada['t'], 's')}", NEGRO),
                    (f"B = {numero(v['camp_magnetic_interior_B_T'], 'T')}", AZUL),
                    (f"E = {numero(v['camp_electric_induit_E_R_V_m'], 'V/m')}", VERDE),
                    (f"P = {numero(v['potencia_entrant_Poynting_W'], 'W')}", ROJO)], 420, 130)
    return lienzo.esquema("Cilindro con corriente creciente", "El B axial crece e induce un E circular.",
                          "Sección del cilindro; corriente antihoraria, B saliendo.")


def condensador_con_placa(entrada, v) -> Esquema:
    d, t = entrada["d"], entrada["t"]
    lienzo = Lienzo()
    lienzo.linea(120, 110, 460, 110, ROJO, 8, nombre="placa +")
    lienzo.linea(120, 320, 460, 320, AZUL, 8, nombre="placa -")
    g = 200 * t / d
    lienzo.rect(120, 215 - g / 2, 340, g, "#bbbbbb", NEGRO, 1.5, "placa intermedia")
    lienzo.texto(470, 215, f"t = {numero(t, 'm')}", NEGRO)
    lienzo.texto(470, 130, f"d = {numero(d, 'm')}", NEGRO)
    lienzo.texto(290, 90, f"V0 = {numero(entrada['V0'], 'V')}, {entrada['mode']}", NEGRO, ancla="middle")
    lienzo.texto(290, 360, f"C: {numero(v['C0_F'], 'F')} → {numero(v['C_total_F'], 'F')}; V = "
                           f"{numero(v['V_final_V'], 'V')}", VERDE, ancla="middle")
    return lienzo.esquema("Conductor dentro de un condensador", "La placa intermedia reduce el espacio con campo y "
                          "sube la capacidad.", "Grosor relativo a la separación, a escala.")


def reconexion(entrada, v) -> Esquema:
    lienzo = Lienzo()
    for x, n in ((180, "C1"), (460, "C2")):
        lienzo.linea(x - 45, 200, x + 45, 200, NEGRO, 5, nombre=n)
        lienzo.linea(x - 45, 230, x + 45, 230, NEGRO, 5)
        lienzo.linea(x, 200, x, 110, NEGRO, 1.6)
        lienzo.linea(x, 230, x, 320, NEGRO, 1.6)
        lienzo.texto(x + 56, 219, f"{n} = {numero(v['capacidad_' + n + '_uF'], 'μF')}", NEGRO)
        lienzo.texto(x, 345, f"Q final {numero(v['carga_final_' + n + '_uC'], 'μC')}", VERDE, ancla="middle")
    lienzo.linea(180, 110, 460, 110, NEGRO, 1.6)
    lienzo.linea(180, 320, 460, 320, NEGRO, 1.6)
    lienzo.texto(320, 60, f"V común = {numero(v['voltaje_comun_final_V'], 'V')}; se pierden "
                          f"{numero(v['energia_disipada_uJ'], 'μJ')}", ROJO, ancla="middle")
    return lienzo.esquema("Reconexión de condensadores", "La carga se reparte hasta igualar la tensión.",
                          "Polaridades " + ("opuestas." if entrada["polaridad_invertida"] else "iguales."))


def medidor_combustible(entrada, v) -> Esquema:
    f = v["fraccion_combustible_h_H"]
    lienzo = Lienzo()
    lienzo.linea(220, 80, 220, 350, ROJO, 7, nombre="placa")
    lienzo.linea(360, 80, 360, 350, AZUL, 7, nombre="placa")
    h = 270 * max(0.0, min(1.0, f))
    lienzo.rect(224, 350 - h, 132, h, "#f6e7b0", NARANJA, 1.4, "combustible")
    lienzo.texto(380, 350 - h, f"nivel {numero(v['porcentaje_combustible'])} %", NARANJA)
    lienzo.texto(380, 110, f"C = {numero(v['capacidad_leida_pF'], 'pF')}", VERDE)
    lienzo.texto(380, 134, f"κ = {numero(entrada['kappa'])}", NEGRO)
    return lienzo.esquema("Indicador capacitivo", f"Con {numero(v['porcentaje_combustible'])} % de combustible la "
                          "capacidad sube en proporción al nivel.", "Nivel a escala.")


def amperimetro(entrada, v) -> Esquema:
    amp = entrada["tipus"] == "amperimetre"
    lienzo = Lienzo()
    lienzo.circulo(300, 160, 34, "#ffffff", NEGRO, 2, nombre="galvanómetro")
    lienzo.texto(300, 165, "G", NEGRO, 16, "middle", True)
    if amp:
        lienzo.linea(100, 160, 266, 160, NEGRO, 1.8)
        lienzo.linea(334, 160, 500, 160, NEGRO, 1.8)
        lienzo.curva([(180, 160), (180, 270), (260, 270)], NEGRO, 1.8)
        lienzo.curva([(340, 270), (420, 270), (420, 160)], NEGRO, 1.8)
        lienzo.rect(260, 256, 80, 28, "#fde9d0", NARANJA, 2, "shunt")
        lienzo.texto(300, 308, f"shunt {numero(v['R_shunt_Ohm'], 'Ω')} (en paralelo)", NARANJA, ancla="middle")
    else:
        lienzo.linea(100, 160, 150, 160, NEGRO, 1.8)
        lienzo.rect(150, 146, 80, 28, "#fde9d0", NARANJA, 2, "multiplicadora")
        lienzo.linea(230, 160, 266, 160, NEGRO, 1.8)
        lienzo.linea(334, 160, 500, 160, NEGRO, 1.8)
        lienzo.texto(190, 205, "resistencia en serie", NARANJA, ancla="middle")
    lienzo.texto(300, 100, f"Rg = {numero(entrada['Rg'], 'Ω')}, Ifs = {numero(entrada['Ifs'], 'A')}", NEGRO,
                 ancla="middle")
    lienzo.texto(300, 360, f"fondo de escala {numero(entrada['escala_max'], 'A' if amp else 'V')}", VERDE, ancla="middle")
    return lienzo.esquema("Adaptación de un galvanómetro", "Se convierte en " + ("amperímetro." if amp else "voltímetro."))


def bimetal(entrada, v) -> Esquema | None:
    if entrada["mode"] != "paral_lel":
        return None
    R1, g = entrada["R1"], entrada["gruix"]
    lienzo, cx, cy = Lienzo(), 230.0, 215.0
    lienzo.circulo(cx, cy, 150, "#fde9d0", NARANJA, 2, nombre="exterior")
    lienzo.circulo(cx, cy, 150 * R1 / (R1 + g), "#d9d9d9", NEGRO, 2, nombre="alma")
    _datos(lienzo, [(f"alma R = {numero(R1, 'm')}", NEGRO), (f"recubrimiento {numero(g, 'm')}", NARANJA),
                    (f"I1 = {numero(v['I1_A'], 'A')}", NEGRO), (f"I2 = {numero(v['I2_A'], 'A')}", NARANJA),
                    (f"R = {numero(v['resistencia_total_Ohm'], 'Ω')}", VERDE)], 420, 130)
    return lienzo.esquema("Conductor bimetálico", "Los dos metales conducen en paralelo con el mismo campo.",
                          "Sección con radios a escala.")


def resistencia(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(120, 185, 380, 60, "#fde9d0", NARANJA, 2, "conductor")
    for i in range(14):
        lienzo.circulo(140 + 26 * i, 200 + 30 * ((i * 7) % 3) / 2, 4, AZUL, AZUL, nombre="portador")
    lienzo.flecha(100, 275, 520, 275, NEGRO, "I", nombre="I")
    filas = []
    for clave, rotulo, unidad in (("resistencia_Ohm", "R", "Ω"), ("caiguda_potencial_V", "ΔV", "V"),
                                  ("potencia_dissipada_W", "P", "W"), ("velocidad_deriva_m_s", "v deriva", "m/s"), ("vd_m_s", "v deriva", "m/s"),
                                  ("densitat_corrent_J_A_m2", "J", "A/m²"),
                                  ("velocitat_deriva_m_s", "v deriva", "m/s"), ("v_deriva_m_s", "v deriva", "m/s"),
                                  ("densitat_corrent_A_m2", "J", "A/m²"), ("j_A_m2", "J", "A/m²")):
        if clave in v:
            filas.append(f"{rotulo} = {numero(v[clave], unidad)}")
    lienzo.texto(320, 330, ", ".join(filas[:4]), VERDE, ancla="middle")
    datos = [f"{rotulo} = {numero(entrada[k], unidad)}" for k, rotulo, unidad in
             (("L", "L", "m"), ("T", "T", "°C"), ("I", "I", "A"), ("radi", "radio", "m")) if k in entrada]
    lienzo.texto(320, 130, ", ".join(datos), NEGRO, ancla="middle")
    return lienzo.esquema("Conductor con corriente", "Portadores que se desplazan por el hilo.", "Esquema sin escala.")


def carga_puntual(entrada, v) -> Esquema | None:
    if entrada["tipo"] != "punto":
        return None
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    signo = 1 if entrada["carga_C"] >= 0 else -1
    for a in range(0, 360, 30):
        ux, uy = math.cos(math.radians(a)), math.sin(math.radians(a))
        r0, r1 = (22, 130) if signo > 0 else (130, 22)
        lienzo.flecha(cx + r0 * ux, cy + r0 * uy, cx + r1 * ux, cy + r1 * uy, NARANJA, grosor=1.3, nombre="E")
    lienzo.circulo(cx, cy, 15, ROJO if signo > 0 else AZUL, NEGRO, nombre="carga")
    _datos(lienzo, [(f"q = {con_prefijo(entrada['carga_C'], 'C')}", NEGRO), (f"r = {numero(entrada['radio_m'], 'm')}", GRIS),
                    (f"E = {numero(v['campo_electrico_V_m'], 'V/m')}", NARANJA), (f"V = {numero(v['potencial_V'], 'V')}", VERDE)], 440, 150)
    return lienzo.esquema("Carga puntual", "El campo crece como 1/r² y el potencial como 1/r al acercarse.")


def anillo_cargado(entrada, v) -> Esquema | None:
    g = entrada["geometria"]
    if g not in ("anell", "anillo", "disc", "disco"):
        return None
    lienzo, cx, cy = Lienzo(), 180.0, 215.0
    disco = g.startswith("dis")
    lienzo.poligono([(cx + 35 * math.cos(t / 10), cy + 120 * math.sin(t / 10)) for t in range(63)],
                    "#f9d9d6" if disco else "none", ROJO, 3, nombre=g)
    x = cx + 120 * min(entrada["distancia"] / entrada["radio"], 3.0)
    lienzo.linea(cx, cy, 600, cy, GRIS, 1, True)
    lienzo.circulo(x, cy, 6, NEGRO, NEGRO, nombre="punto")
    lienzo.flecha(x, cy, x + 90 * (1 if entrada["Q"] >= 0 else -1), cy, NARANJA, "E", nombre="E")
    lienzo.texto((cx + x) / 2, cy + 26, f"d = {numero(entrada['distancia'], 'm')}", GRIS, ancla="middle")
    lienzo.texto(cx, cy - 140, f"R = {numero(entrada['radio'], 'm')}, Q = {con_prefijo(entrada['Q'], 'C')}", ROJO,
                 ancla="middle")
    lienzo.texto(320, 385, f"E = {numero(v['campo_electrico_modulo_N_C'], 'N/C')}, V = {numero(v['potencial_V'], 'V')}",
                 VERDE, ancla="middle")
    return lienzo.esquema("Potencial en el eje", "Campo y potencial sobre el eje de una distribución con simetría.",
                          "Distancia a escala con el radio.")


def ferromagnetico(entrada, v) -> Esquema | None:
    if entrada["mode"] != "solenoide_nucli_ferro":
        return None
    lienzo = Lienzo()
    lienzo.rect(130, 180, 380, 70, "#d9d9d9", NEGRO, 2, "núcleo")
    for i in range(14):
        x = 150 + 26 * i
        lienzo.curva([(x + 8 * math.sin(math.radians(a)), 215 - 55 * math.cos(math.radians(a))) for a in range(0, 361, 15)],
                     NARANJA, 2, nombre="espira")
    lienzo.flecha(100, 215, 560, 215, AZUL, "B", nombre="B")
    lienzo.texto(320, 130, f"n = {numero(entrada['n'], '1/m')}, I = {numero(entrada['I'], 'A')}", NEGRO, ancla="middle")
    lienzo.texto(320, 320, f"B vacío {numero(v['B_app_T'], 'T')} → con hierro {numero(v['B_total_T'], 'T')}; Km = "
                           f"{numero(v['Km_permeabilitat_relativa'])}", VERDE, ancla="middle")
    return lienzo.esquema("Solenoide con núcleo de hierro", "El material multiplica el campo de la bobina.")


def dipolo_magnetico(entrada, v) -> Esquema | None:
    if entrada["mode"] != "dipol_espira":
        return None
    th = math.radians(entrada["theta_deg"])
    lienzo, cx, cy = Lienzo(), 260.0, 215.0
    for y in (100, 170, 260, 330):
        lienzo.flecha(60, y, 470, y, AZUL, grosor=1.2, nombre="B")
    lienzo.linea(cx - 90 * math.sin(th), cy - 90 * math.cos(th), cx + 90 * math.sin(th), cy + 90 * math.cos(th),
                 NARANJA, 7, nombre="espira")
    lienzo.flecha(cx, cy, cx + 140 * math.cos(th), cy - 140 * math.sin(th), ROJO, "μ", nombre="μ")
    lienzo.arco(cx, cy, 60, 0, entrada["theta_deg"], NEGRO, numero(entrada["theta_deg"], "°"), 16)
    _datos(lienzo, [(f"B = {numero(entrada['B'], 'T')}", AZUL), (f"μ = {numero(v['moment_dipolar_mu_A_m2'], 'A·m²')}", ROJO),
                    (f"τ = {numero(v['parell_torsio_tau_N_m'], 'N·m')}", NEGRO),
                    (f"U = {numero(v['energia_potencial_U_J'], 'J')}", VERDE)], 490, 140)
    return lienzo.esquema("Espira en un campo magnético", "El par tiende a alinear el momento magnético con B.",
                          "Espira vista de perfil; ángulo a escala.")


def vector_coordenadas(entrada, v) -> Esquema | None:
    if "vector_cartesiano" in v:
        r, a = v["posicion_cartesiana"], v["vector_cartesiano"]
        nombres = {"cartesia": "cartesianas", "cartesiana": "cartesianas", "cilindric": "cilíndricas", "cilindrica": "cilíndricas",
                   "esferic": "esféricas", "esferica": "esféricas"}
        sistemas = (str(entrada[k]) for k in ("sistema_origen", "sistema_destino"))
        origen = " → ".join(nombres[x] if x in nombres else x for x in sistemas)
    else:
        p = v["punt_cartesia"]
        r, a = [p["x"], p["y"], p["z"]], [v["Ax"], v["Ay"], v["Az"]]
        origen = f"{entrada['origen']} → {entrada['desti']}"
    lienzo, cx, cy = Lienzo(), 260.0, 270.0
    mayor = max(math.sqrt(sum(c * c for c in r)), 1e-30)

    def proy(x, y, z):
        return cx + y - 0.6 * x, cy - z + 0.45 * x

    for eje, n in (((1, 0, 0), "x"), ((0, 1, 0), "y"), ((0, 0, 1), "z")):
        lienzo.linea(cx, cy, *proy(*[c * 190 for c in eje]), color=GRIS, grosor=1, nombre=n)
        lienzo.texto(*proy(*[c * 202 for c in eje]), n, GRIS)
    base = proy(*[c / mayor * 130 for c in r])
    lienzo.linea(cx, cy, *base, color=NEGRO, grosor=1.4, trazos=True, nombre="posición")
    lienzo.circulo(*base, 6, NEGRO, NEGRO, nombre="punto")
    m = math.sqrt(sum(c * c for c in a))
    if m:
        punta = proy(*[r[i] / mayor * 130 + a[i] / m * 90 for i in range(3)])
        lienzo.flecha(*base, *punta, ROJO, "A", nombre="A")
    lienzo.texto(620, 45, origen, NEGRO, ancla="end")
    lienzo.texto(320, 390, f"|A| = {numero(m)}; punto ({numero(r[0])}; {numero(r[1])}; {numero(r[2])})", NEGRO,
                 ancla="middle")
    return lienzo.esquema("Cambio de coordenadas", "El mismo vector en el mismo punto, descrito en otra base.",
                          "Perspectiva; longitudes solo orientativas.")


def condiciones_contorno(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(40, 55, 560, 160, "#e3eefb", "none", nombre="medio 2")  # n va del medio 1 al 2
    lienzo.linea(40, 215, 600, 215, NEGRO, 3, nombre="interfaz")
    lienzo.flecha(320, 215, 320, 90, GRIS, "n", nombre="n")
    for E, y, color, rotulo in ((entrada["E1"], 290, ROJO, "E1"), (entrada["E2"], 150, AZUL, "E2")):
        n = entrada["normal"]
        E = [c[0] if isinstance(c, list) else c for c in E]  # parte real de cada fasor [re, im]
        nm = math.sqrt(sum(c * c for c in n)) or 1.0
        normal = sum(a * b for a, b in zip(E, n)) / nm
        tang = math.sqrt(max(sum(c * c for c in E) - normal * normal, 0.0))
        m = math.hypot(normal, tang)
        if m:
            lienzo.flecha(180, y, 180 + 80 * tang / m, y - 80 * normal / m, color, rotulo, nombre=rotulo)
    lienzo.texto(520, 190, "medio 2", NEGRO)
    lienzo.texto(520, 250, "medio 1", NEGRO)
    estado = "se cumplen" if v["cumple_condiciones"] else "no se cumplen"
    lienzo.texto(320, 395, f"las condiciones {estado}", VERDE if v["cumple_condiciones"] else ROJO, ancla="middle")
    return lienzo.esquema("Condiciones de contorno", f"Campos a ambos lados de la interfaz: las condiciones {estado}.",
                          "Partes normal y tangencial de la parte real de E.")
