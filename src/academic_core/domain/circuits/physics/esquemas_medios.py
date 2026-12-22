# SPDX-License-Identifier: MIT
"""Esquemas de calor, gases, ciclos, semiconductores y materiales."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def calentamiento(entrada, v) -> Esquema:
    """Curva de calentamiento: temperatura frente a calor aportado."""
    Ti, Tf, Tfin = entrada["T_inicial_K"], entrada["T_fusion_K"], entrada["T_final_K"]
    q1, q2, q3 = v["Q_sensible_liquido_J"], v["Q_latente_J"], v["Q_sensible_vapor_J"]
    total = q1 + q2 + q3
    lienzo, ejes = Lienzo(), Ejes(0, total, min(Ti, Tfin) - 15, max(Ti, Tfin) + 15, (90, 50, 600, 340))
    lienzo.linea(90, 340, 600, 340, GRIS)
    lienzo.linea(90, 50, 90, 340, GRIS)
    puntos = [ejes.p(0, Ti), ejes.p(q1, Tf), ejes.p(q1 + q2, Tf), ejes.p(total, Tfin)]
    for (a, b), color, rotulo, q in zip(zip(puntos, puntos[1:]), (AZUL, VERDE, ROJO),
                                        ("calienta el líquido", "cambia de fase", "calienta el vapor"), (q1, q2, q3)):
        lienzo.linea(*a, *b, color=color, grosor=3, nombre=rotulo)
        lienzo.texto((a[0] + b[0]) / 2, min(a[1], b[1]) - 10, f"{rotulo}: {numero(q, 'J')}", color, 12, "middle")
    for t in (Ti, Tf, Tfin):
        lienzo.texto(84, ejes.y(t) + 4, numero(t, "K"), NEGRO, 12, "end")
    lienzo.texto(600, 362, f"calor total {numero(v['Q_total_J'], 'J')}", GRIS, ancla="end")
    return lienzo.esquema("Curva de calentamiento", f"De {numero(Ti, 'K')} a {numero(Tfin, 'K')} hacen falta "
                          f"{numero(v['Q_total_J'], 'J')}; en el cambio de fase no sube la temperatura.",
                          "Calores a escala en el eje horizontal.")


def diesel(entrada, v) -> Esquema | None:
    if entrada["modo"] != "diesel":
        return None
    r, rc, g = entrada["relacion_compresion"], entrada["relacion_corte"], entrada["gamma"]
    V1, V2 = 1.0, 1.0 / r
    V3 = V2 * rc
    p2 = r ** g
    lienzo, ejes = Lienzo(), Ejes(0, 1.1, 0, p2 * 1.12, (70, 50, 600, 345))
    lienzo.linea(70, 345, 600, 345, GRIS)
    lienzo.linea(70, 50, 70, 345, GRIS)

    def tramo(a, b, f, color, nombre):
        lienzo.curva([ejes.p(x, f(x)) for x in (a + (b - a) * i / 60 for i in range(61))], color, 2.2, nombre=nombre)

    tramo(V1, V2, lambda x: (V1 / x) ** g, AZUL, "compresión")
    tramo(V2, V3, lambda x: p2, ROJO, "combustión")
    tramo(V3, V1, lambda x: p2 * (V3 / x) ** g, NARANJA, "expansión")
    lienzo.linea(*ejes.p(V1, p2 * (V3 / V1) ** g), *ejes.p(V1, 1.0), color=MORADO, grosor=2.2, nombre="escape")
    for n, x, y, T in ((1, V1, 1.0, entrada["T1_K"]), (2, V2, p2, v["T2_K"]), (3, V3, p2, v["T3_K"]),
                       (4, V1, p2 * (V3 / V1) ** g, v["T4_K"])):
        lienzo.circulo(*ejes.p(x, y), 4, NEGRO, NEGRO, nombre=f"estado {n}")
        lienzo.texto(ejes.x(x) + 6, ejes.y(y) - 8, f"{n}: {numero(T, 'K')}", NEGRO, 12)
    lienzo.texto(600, 40, f"rendimiento {numero(v['rendimiento'])}", VERDE, ancla="end")
    lienzo.texto(600, 362, "V / V1", GRIS, 12, "end")
    lienzo.texto(76, 58, "p / p1", GRIS, 12)
    return lienzo.esquema("Ciclo Diesel", f"Compresión {numero(r)}:1 y corte {numero(rc)}: rendimiento "
                          f"{numero(v['rendimiento'])}.", "Diagrama p–V a escala.")


def rankine(entrada, v) -> Esquema:
    lienzo = Lienzo()
    cajas = (("caldera", 270, 60), ("turbina", 470, 190), ("condensador", 270, 320), ("bomba", 70, 190))
    for nombre, x, y in cajas:
        lienzo.rect(x, y, 100, 50, "#eeeeee", NEGRO, 2, nombre)
        lienzo.texto(x + 50, y + 30, nombre, NEGRO, ancla="middle")
    lienzo.curva([(370, 85), (520, 85), (520, 190)], ROJO, 2.5, nombre="vapor")
    lienzo.curva([(520, 240), (520, 345), (370, 345)], NARANJA, 2.5, nombre="escape")
    lienzo.curva([(270, 345), (120, 345), (120, 240)], AZUL, 2.5, nombre="condensado")
    lienzo.curva([(120, 190), (120, 85), (270, 85)], AZUL, 2.5, nombre="alimentación")
    lienzo.texto(530, 140, f"{numero(entrada['presion_caldera_MPa'], 'MPa')}, "
                           f"{numero(entrada['temperatura_sobrecalentada_C'], '°C')}", ROJO, 12)
    lienzo.texto(530, 290, f"título {numero(v['titulo_salida_turbina'])}", NARANJA, 12)
    lienzo.flecha(575, 215, 625, 215, VERDE, nombre="Wt")
    lienzo.texto(625, 180, f"Wt = {numero(v['trabajo_turbina_kJ_kg'], 'kJ/kg')}", VERDE, 12, "end")
    lienzo.texto(320, 45, f"q = {numero(v['calor_suministrado_kJ_kg'], 'kJ/kg')}", ROJO, 12, "middle")
    lienzo.texto(320, 390, f"condensa a {numero(entrada['temperatura_condensador_C'], '°C')}; rendimiento "
                           f"{numero(v['rendimiento'])}", NEGRO, ancla="middle")
    return lienzo.esquema("Ciclo Rankine", f"Planta de vapor con rendimiento {numero(v['rendimiento'])}.",
                          "Esquema de la instalación.")


def piston(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.linea(220, 80, 220, 370, NEGRO, 4)
    lienzo.linea(420, 80, 420, 370, NEGRO, 4)
    lienzo.linea(220, 370, 420, 370, NEGRO, 4)
    lienzo.rect(223, 200, 194, 168, "#e3eefb", "none", nombre="gas")
    lienzo.rect(223, 170, 194, 30, "#999999", NEGRO, nombre="pistón")
    lienzo.flecha(320, 120, 320, 168, ROJO, nombre="peso")
    lienzo.flecha(380, 190, 380, 120, VERDE, nombre="vaivén")
    lienzo.flecha(380, 130, 380, 196, VERDE)
    lienzo.texto(312, 112, f"m = {numero(entrada['m'], 'kg')}", ROJO, ancla="end")
    lienzo.texto(440, 200, f"área {numero(entrada['A'], 'm²')}")
    lienzo.texto(440, 290, f"h = {numero(entrada['h'], 'm')}")
    lienzo.texto(440, 225, f"p = {numero(v['presion_equilibrio_Pa'], 'Pa')}", AZUL)
    lienzo.texto(200, 250, f"f adiabática {numero(v['frecuencia_lineal_adiabatica_Hz'], 'Hz')}", NEGRO, ancla="end")
    lienzo.texto(200, 275, f"f isoterma {numero(v['frecuencia_lineal_isoterma_Hz'], 'Hz')}", NEGRO, ancla="end")
    return lienzo.esquema("Pistón sobre un gas", "El pistón oscila sobre el gas como sobre un muelle.")


def gas(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(130, 80, 300, 270, "#f4f8fd", NEGRO, 4, "recipiente")
    for i in range(40):
        x = 145 + (i * 97) % 270
        y = 95 + (i * 61) % 240
        lienzo.circulo(x, y, 4, AZUL, AZUL, nombre="molécula")
        a = i * 2.39996
        lienzo.linea(x, y, x + 14 * math.cos(a), y + 14 * math.sin(a), GRIS, 1)
    y = 130
    for clave, rotulo, unidad in (("presion_Pa", "p", "Pa"), ("volumen_m3", "V", "m³"), ("temperatura_K", "T", "K"),
                                  ("moles_n", "n", "mol"), ("energia_interna_U_J", "U", "J"),
                                  ("grados_libertad_f", "grados de libertad", "")):
        if clave in v:
            lienzo.texto(450, y, f"{rotulo} = {numero(v[clave], unidad)}", NEGRO)
            y += 26
    return lienzo.esquema("Gas ideal", "Moléculas en movimiento dentro de un recipiente; a mayor temperatura, "
                          "más rápidas.", "Dibujo simbólico.")


def contacto_termico(entrada, v) -> Esquema:
    lienzo = Lienzo()
    TA = entrada["T_A"] + (0 if entrada["en_kelvin"] else 273.15)
    TB = entrada["T_B"] + (0 if entrada["en_kelvin"] else 273.15)
    caliente_a = TA > TB
    for x, T, C, nombre, caliente in ((130, TA, entrada["C_A"], "A", caliente_a),
                                      (320, TB, entrada["C_B"], "B", not caliente_a)):
        lienzo.rect(x, 130, 190, 160, "#f9d9d6" if caliente else "#d6e4f9", NEGRO, 2, nombre)
        lienzo.texto(x + 95, 180, nombre, NEGRO, 18, "middle", True)
        lienzo.texto(x + 95, 220, numero(T, "K"), NEGRO, ancla="middle")
        lienzo.texto(x + 95, 250, f"C = {numero(C, 'J/K')}", GRIS, ancla="middle")
    a, b = (260, 380) if caliente_a else (380, 260)
    lienzo.flecha(a, 100, b, 100, ROJO, nombre="calor")
    lienzo.texto(320, 85, "calor", ROJO, ancla="middle")
    lienzo.texto(320, 340, f"equilibrio a {numero(v['temperatura_equilibrio_K'], 'K')}", VERDE, 15, "middle")
    return lienzo.esquema("Contacto térmico", f"El calor pasa del cuerpo caliente al frío hasta "
                          f"{numero(v['temperatura_equilibrio_K'], 'K')}.")


def conveccion(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(80, 90, 90, 260, "#f9d9d6", NEGRO, 2, "superficie")
    for y in (130, 190, 250, 310):
        lienzo.curva([(180 + 4 * i, y + 8 * math.sin(i / 3)) for i in range(50)], ROJO, 1.6, nombre="calor")
        lienzo.flecha(376, y + 8 * math.sin(49 / 3), 400, y + 8 * math.sin(50 / 3), ROJO)
    lienzo.texto(125, 215, numero(entrada["T_H"], "°C"), ROJO, ancla="middle")
    lienzo.texto(480, 150, f"aire a {numero(entrada['T_0'], '°C')}", AZUL)
    lienzo.texto(480, 180, f"h = {numero(entrada['h'])} W/m²K")
    lienzo.texto(480, 210, f"S = {numero(entrada['S'], 'm²')}")
    lienzo.texto(480, 250, f"P = {numero(v['potencia_convectiva_W'], 'W')}", VERDE)
    return lienzo.esquema("Convección", f"La superficie cede {numero(v['potencia_convectiva_W'], 'W')} al fluido.")


def radiacion(entrada, v) -> Esquema:
    lienzo, cx, cy = Lienzo(), 270.0, 215.0
    lienzo.rect(cx - 45, cy - 100, 90, 200, "#f9d9d6", NEGRO, 2, "cuerpo")
    for a in range(0, 360, 45):
        ux, uy = math.cos(math.radians(a)), math.sin(math.radians(a))
        lienzo.flecha(cx + 80 * ux, cy + 120 * uy, cx + 135 * ux, cy + 165 * uy, ROJO, nombre="emitida")
    lienzo.texto(cx, cy + 5, numero(v["temperatura_caliente_K"], "K"), NEGRO, ancla="middle")
    lienzo.texto(450, 140, f"entorno {numero(v['temperatura_fria_K'], 'K')}", AZUL)
    lienzo.texto(450, 170, f"emite {numero(v['potencia_emitida_W'], 'W')}", ROJO)
    lienzo.texto(450, 200, f"absorbe {numero(v['potencia_absorbida_W'], 'W')}", AZUL)
    lienzo.texto(450, 230, f"neta {numero(v['potencia_neta_radiada_W'], 'W')}", VERDE)
    return lienzo.esquema("Radiación térmica", f"Potencia neta {numero(v['potencia_neta_radiada_W'], 'W')}.")


def aleta(entrada, v) -> Esquema | None:
    if entrada["modo"] != "aleta":
        return None
    lienzo = Lienzo()
    lienzo.rect(70, 90, 60, 250, "#f9d9d6", NEGRO, 2, "base")
    lienzo.rect(130, 190, 400, 50, "#fde9d0", NARANJA, 2, "aleta")
    for x in range(170, 520, 70):
        lienzo.flecha(x, 188, x, 130, ROJO, nombre="calor")
        lienzo.flecha(x, 242, x, 300, ROJO)
    lienzo.texto(100, 75, numero(entrada["T_base_K"], "K"), ROJO, ancla="middle")
    lienzo.texto(330, 220, f"L = {numero(entrada['longitud_m'], 'm')}", NEGRO, ancla="middle")
    lienzo.texto(560, 130, f"Q = {numero(v['Q_aleta_W'], 'W')}", VERDE, ancla="end")
    lienzo.texto(560, 340, f"eficiencia {numero(v['eficiencia_aleta'])}", NEGRO, ancla="end")
    return lienzo.esquema("Aleta de refrigeración", f"La aleta disipa {numero(v['Q_aleta_W'], 'W')} con "
                          f"eficiencia {numero(v['eficiencia_aleta'])}.")


def bandas(entrada, v) -> Esquema | None:
    """Unión p-n: bandas dobladas por la barrera."""
    if "Vbi_V" not in v:
        return None
    Vbi, Eg = v["Vbi_V"], v["Eg_eV"]
    inversa = entrada["V_aplicada_V"]  # el motor la define como tensión inversa (>= 0)
    total = Vbi + inversa
    lienzo = Lienzo()
    k = min(150 / (Eg + total or 1), 110.0)
    for base, nombre, color in ((90.0, "banda de conducción", AZUL), (90.0 + Eg * k, "banda de valencia", ROJO)):
        puntos = [(60, base)] + [(230 + 180 * i / 40, base + total * k * (1 - math.cos(math.pi * i / 40)) / 2)
                                 for i in range(41)] + [(580, base + total * k)]
        lienzo.curva(puntos, color, 2.5, nombre=nombre)
        lienzo.texto(64, base - 8, nombre, color, 12)
    lienzo.linea(230, 60, 230, 360, GRIS, 1, True)
    lienzo.linea(410, 60, 410, 360, GRIS, 1, True)
    lienzo.texto(150, 385, f"zona p: Na = {numero(entrada['Na_m3'])} m⁻³", NEGRO, ancla="middle")
    lienzo.texto(500, 385, f"zona n: Nd = {numero(entrada['Nd_m3'])} m⁻³", NEGRO, ancla="middle")
    lienzo.texto(320, 45, f"W = {numero(v['anchura_W_m'], 'm')}, Vbi = {numero(Vbi, 'V')}", VERDE, ancla="middle")
    return lienzo.esquema("Unión p-n", f"Barrera interna {numero(Vbi, 'V')}; anchura de la zona de carga "
                          f"{numero(v['anchura_W_m'], 'm')}.",
                          f"Barrera = Vbi + tensión inversa ({numero(inversa, 'V')}), a escala con Eg. Forma esquemática.")


def heterounion(entrada, v) -> Esquema:
    E1, E2, dc = v["Eg1_eV"], v["Eg2_eV"], v["dEc_eV"]
    dv = v["dEv2_menos_Ev1_eV"]
    lienzo = Lienzo()
    k = 190 / max(E1, E2, E1 + abs(dc), E2 + abs(dv), 0.1)
    ev1 = 300.0
    ec1 = ev1 - E1 * k
    ev2 = ev1 - dv * k
    ec2 = ev2 - E2 * k
    for x0, ec, ev, nombre in ((60, ec1, ev1, entrada["material1_id"]), (330, ec2, ev2, entrada["material2_id"])):
        lienzo.linea(x0, ec, x0 + 250, ec, AZUL, 3, nombre=f"Ec {nombre}")
        lienzo.linea(x0, ev, x0 + 250, ev, ROJO, 3, nombre=f"Ev {nombre}")
        lienzo.texto(x0 + 125, 350, nombre, NEGRO, 15, "middle", True)
        lienzo.texto(x0 + 125, (ec + ev) / 2, f"Eg = {numero((ev - ec) / k, 'eV')}", GRIS, ancla="middle")
    lienzo.texto(320, 45, f"ΔEc = {numero(dc, 'eV')}, ΔEv = {numero(dv, 'eV')}: {v['tipo_alineamiento']}", VERDE,
                 ancla="middle")
    return lienzo.esquema("Heterounión", f"Alineamiento de bandas entre {entrada['material1_id']} y "
                          f"{entrada['material2_id']}.", "Gaps y saltos a escala.")


def celda(entrada, v) -> Esquema:
    tipo = entrada["estructura"]
    lienzo = Lienzo()

    def proy(x, y, z):
        return 140 + 190 * x + 90 * y, 320 - 190 * z - 70 * y

    esquinas = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
    for a in esquinas:
        for b in esquinas:
            if a < b and sum(abs(i - j) for i, j in zip(a, b)) == 1:
                lienzo.linea(*proy(*a), *proy(*b), color=GRIS, grosor=1.2, nombre="arista")
    atomos = list(esquinas)
    if tipo == "bcc":
        atomos.append((0.5, 0.5, 0.5))
    elif tipo in ("fcc", "diamond", "diamante"):
        atomos += [(0.5, 0.5, 0), (0.5, 0.5, 1), (0.5, 0, 0.5), (0.5, 1, 0.5), (0, 0.5, 0.5), (1, 0.5, 0.5)]
    if tipo in ("diamond", "diamante"):
        atomos += [(0.25, 0.25, 0.25), (0.75, 0.75, 0.25), (0.75, 0.25, 0.75), (0.25, 0.75, 0.75)]
    for p in sorted(atomos, key=lambda p: -p[1]):
        lienzo.circulo(*proy(*p), 13, AZUL, NEGRO, 1, nombre="átomo")
    lienzo.texto(440, 130, f"estructura {tipo}")
    lienzo.texto(440, 155, f"a = {numero(entrada['constante_red_m'], 'm')}")
    lienzo.texto(440, 180, f"{numero(v['atomos_por_celda'])} átomos por celda", AZUL)
    lienzo.texto(440, 205, f"empaquetamiento {numero(v['factor_empaquetamiento'])}", VERDE)
    lienzo.texto(440, 230, f"d({entrada['h']}{entrada['k']}{entrada['l']}) = "
                           f"{numero(v['espaciado_d_hkl_m'], 'm')}", NEGRO)
    return lienzo.esquema("Celda cristalina", f"Celda {tipo} con {numero(v['atomos_por_celda'])} átomos.",
                          "Átomos reducidos para que se vean todos.")


def perdida_carga(entrada, v) -> Esquema:
    lienzo = Lienzo()
    lienzo.rect(60, 180, 520, 80, "#cfe2f9", NEGRO, 2, "tubería")
    for i, f in enumerate((0.25, 0.75, 1.0, 0.75, 0.25)):
        y = 190 + 15 * i
        lienzo.flecha(100, y, 100 + 90 * (f if v["regimen"] == "laminar" else 0.8 + 0.2 * f), y, AZUL,
                      grosor=1.4, nombre="perfil")
    lienzo.texto(320, 285, f"L = {numero(entrada['longitud_m'], 'm')}, D = {numero(entrada['diametro_m'], 'm')}",
                 NEGRO, ancla="middle")
    lienzo.texto(320, 150, f"Re = {numero(v['numero_reynolds'])} ({v['regimen']}), f = "
                           f"{numero(v['factor_friccion'])}", NEGRO, ancla="middle")
    lienzo.texto(320, 340, f"caída de presión {numero(v['caida_presion_Pa'], 'Pa')} "
                           f"({numero(v['perdida_carga_m'], 'm')} de columna)", ROJO, ancla="middle")
    return lienzo.esquema("Pérdida de carga", f"Régimen {v['regimen']}: se pierden "
                          f"{numero(v['caida_presion_Pa'], 'Pa')}.", "Perfil de velocidades cualitativo.")


def elasticidad(entrada, v) -> Esquema | None:
    if "modo" in entrada and entrada["modo"] != "traccion":
        return None
    lienzo = Lienzo()
    lienzo.linea(90, 100, 90, 330, NEGRO, 5)
    lienzo.rect(90, 180, 340, 70, "#e3eefb", AZUL, 2, "barra")
    lienzo.rect(430, 190, 50, 50, "none", AZUL, 1.4, "alargada", True)
    lienzo.flecha(485, 215, 580, 215, ROJO, nombre="N")
    lienzo.texto(590, 195, f"N = {numero(entrada['N'], 'N')}", ROJO, ancla="end")
    lienzo.texto(260, 165, f"L = {numero(entrada['L_m'], 'm')}, A = {numero(entrada['area_m2'], 'm²')}", NEGRO,
                 ancla="middle")
    lienzo.texto(455, 270, f"ΔL = {numero(v['alargamiento_m'], 'm')}", AZUL, ancla="middle")
    lienzo.texto(260, 330, f"σ = {numero(v['tension_Pa'], 'Pa')}, ε = {numero(v['deformacion_unitaria'])}", VERDE,
                 ancla="middle")
    return lienzo.esquema("Tracción", f"La barra se alarga {numero(v['alargamiento_m'], 'm')}.",
                          "Alargamiento muy exagerado.")


def tension_superficial(entrada, v) -> Esquema:
    gota = entrada["modo"] == "gota"
    lienzo, cx, cy = Lienzo(), 280.0, 215.0
    if not gota:
        lienzo.rect(60, 70, 440, 300, "#ffffff", GRIS)
    lienzo.circulo(cx, cy, 110, "#cfe2f9" if gota else "#ffffff", AZUL, 3, nombre="interfaz")
    for a in range(0, 360, 45):
        ux, uy = math.cos(math.radians(a)), math.sin(math.radians(a))
        lienzo.flecha(cx + 40 * ux, cy + 40 * uy, cx + 100 * ux, cy + 100 * uy, ROJO, nombre="presión")
    lienzo.texto(440, 140, f"R = {numero(entrada['radio_m'], 'm')}")
    lienzo.texto(440, 165, f"γ = {numero(entrada['gamma_N_m'], 'N/m')}", AZUL)
    lienzo.texto(440, 190, f"Δp = {numero(v['presion_interior_exceso_Pa'], 'Pa')}", ROJO)
    return lienzo.esquema("Tensión superficial", f"Dentro hay {numero(v['presion_interior_exceso_Pa'], 'Pa')} más "
                          f"que fuera ({entrada['modo']}).", {"gota": "La gota tiene una superficie.", "burbuja_jabon": "La pompa tiene dos superficies.",
                           "chorro_cilindrico": "Sección del chorro: curvatura en una sola dirección."}[entrada["modo"]])
