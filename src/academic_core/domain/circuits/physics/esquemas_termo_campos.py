# SPDX-License-Identifier: MIT
"""Esquemas de termodinámica (diagramas p-V y T-S, paredes), cargas y niveles de energía."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, con_prefijo, numero)


def _ejes_grafica(l: Lienzo, x: str, y: str) -> None:
    l.flecha(70, 370, 610, 370, NEGRO, grosor=1.4)
    l.flecha(70, 370, 70, 40, NEGRO, grosor=1.4)
    l.texto(606, 390, x, ancla="end")
    l.texto(78, 46, y)


def carnot_ts(entrada, v) -> Esquema:
    TH, TC, Q = v["T_H_Kelvin"], v["T_C_Kelvin"], v["calor_absorbido_QH_J"]
    dS = Q / TH
    l, ejes = Lienzo(), Ejes(-0.25 * dS, 1.45 * dS, 0.0, 1.2 * TH, (70, 45, 600, 370))
    _ejes_grafica(l, "S (J/K)", "T (K)")
    esquinas = [ejes.p(0, TC), ejes.p(0, TH), ejes.p(dS, TH), ejes.p(dS, TC)]
    l.poligono(esquinas, "#d5f0dd", VERDE, 2, nombre="ciclo")
    for i in range(4):
        (ax, ay), (bx, by) = esquinas[i], esquinas[(i + 1) % 4]
        l.flecha(ax, ay, (ax + bx) / 2, (ay + by) / 2, VERDE)
    for x, y, t, color in ((dS / 2, TH, f"isoterma caliente: QH = {numero(Q, 'J')}", ROJO),
                           (dS / 2, TC, f"isoterma fría: QC = {numero(v['calor_cedido_QC_J'], 'J')}", AZUL)):
        l.texto(ejes.x(x), ejes.y(y) + (-10 if y == TH else 20), t, color, ancla="middle")
    l.texto(ejes.x(dS / 2), ejes.y((TH + TC) / 2), f"W = área = {numero(v['trabajo_util_J'], 'J')}", VERDE,
            ancla="middle")
    for T in (TH, TC):
        l.linea(70, ejes.y(T), ejes.x(0), ejes.y(T), GRIS, 1, True)
        l.texto(64, ejes.y(T) + 4, numero(T), GRIS, 12, "end")
    l.texto(ejes.x(dS), ejes.y(TC) + 38, f"ΔS = {numero(dS, 'J/K')}", GRIS, ancla="middle")
    return l.esquema("Ciclo de Carnot en el diagrama T-S", f"Rectángulo entre {numero(TC, 'K')} y {numero(TH, 'K')} "
                     f"con ΔS={numero(dS, 'J/K')}; el área es el trabajo {numero(v['trabajo_util_J'], 'J')}.")


def _pv(tramos, puntos, titulo, descripcion, unidad_v, unidad_p) -> Esquema:
    """``tramos``: (color, lista de (V, p)); ``puntos``: (rótulo, V, p)."""
    vs = [q[0] for _, t in tramos for q in t]
    ps = [q[1] for _, t in tramos for q in t]
    l = Lienzo()
    ejes = Ejes(0.0, 1.12 * max(vs), 0.0, 1.12 * max(ps), (70, 45, 600, 370))
    _ejes_grafica(l, f"V ({unidad_v})", f"p ({unidad_p})")
    for color, tramo in tramos:
        xy = [ejes.p(*q) for q in tramo]
        l.curva(xy, color, 2.4, nombre="tramo")
        i = len(xy) // 2
        l.flecha(*xy[max(0, i - 5)], *xy[i], color)
    for rotulo, V, p in puntos:
        x, y = ejes.p(V, p)
        l.circulo(x, y, 4.5, NEGRO, nombre=rotulo)
        # si hay otro estado justo encima, este se rotula por debajo
        tapado = any(abs(ejes.x(W) - x) < 1 and 0 < y - ejes.y(q) < 20 for _, W, q in puntos)
        l.texto(x + 8, y + 15 if tapado else y - 7, f"{rotulo} ({numero(V)}; {numero(p)})", NEGRO, 12)
    return l.esquema(titulo, descripcion)


def otto(entrada, v) -> Esquema:
    e = {k: (q["V_cm3"], q["P_kPa"]) for k, q in v["estados"].items()}
    gamma = (entrada["grados_libertad"] + 2) / entrada["grados_libertad"]

    def adiabata(a, b):
        (V0, p0), (V1, _) = e[a], e[b]
        return [(V, p0 * (V0 / V) ** gamma) for V in (V0 + (V1 - V0) * i / 60 for i in range(61))]

    tramos = [(AZUL, adiabata("a", "b")), (ROJO, [e["b"], e["c"]]), (VERDE, adiabata("c", "d")),
              (NARANJA, [e["d"], e["a"]])]
    return _pv(tramos, [(k, *e[k]) for k in "abcd"], "Ciclo Otto (p-V)",
               f"Dos adiabáticas y dos isócoras; rendimiento {numero(v['rendimiento_porcentaje'], '%')}, trabajo "
               f"{numero(v['trabajo_util_neto_J'], 'J')}.", "cm³", "kPa")


def proceso(entrada, v) -> Esquema | None:
    V1, V2 = v["V1_m3"] * 1000, v["V2_m3"] * 1000
    p1, p2 = v["p1_Pa"] / 1000, v["p2_Pa"] / 1000
    nombre = str(v["proceso"])
    gamma = (entrada["grados_libertad"] + 2) / entrada["grados_libertad"]
    exponente = 1.0 if nombre.startswith("isoterm") else gamma if nombre.startswith("adiab") else None
    if exponente is None:
        curva = [(V1, p1), (V2, p2)]
    else:
        curva = [(V, p1 * (V1 / V) ** exponente) for V in (V1 + (V2 - V1) * i / 60 for i in range(61))]
    if not math.isclose(curva[-1][1], p2, rel_tol=1e-6):
        return None  # la curva dibujada no llega al estado final calculado: mejor no dibujar
    return _pv([(AZUL, curva)], [("1", V1, p1), ("2", V2, p2)], f"Proceso {nombre} (p-V)",
               f"De ({numero(V1, 'L')}, {numero(p1, 'kPa')}) a ({numero(V2, 'L')}, {numero(p2, 'kPa')}); trabajo "
               f"del gas {numero(v['trabajo_realizado_por_gas_J'], 'J')}.", "L", "kPa")


def pared(entrada, v) -> Esquema:
    e, k, dT, S = entrada["espesor"], entrada["conductividad"], entrada["delta_T"], entrada["S"]
    I = v["corriente_termica_I_W"]
    l = Lienzo()
    l.rect(250, 80, 140, 260, "#f2d7b6", NEGRO, nombre="pared")
    izquierda, derecha = ("caliente", "fría") if I >= 0 else ("fría", "caliente")
    l.texto(235, 130, f"cara {izquierda}", ROJO if I >= 0 else AZUL, ancla="end")
    l.texto(405, 130, f"cara {derecha}", AZUL if I >= 0 else ROJO)
    hacia = 1 if I >= 0 else -1
    l.flecha(320 - 190 * hacia, 210, 320 + 190 * hacia, 210, ROJO, nombre="calor")
    l.texto(520, 198, f"{numero(abs(I), 'W')}", ROJO, ancla="middle")
    l.texto(320, 62, f"ΔT = {numero(dT, 'K')}", NEGRO, ancla="middle")
    l.texto(320, 362, f"espesor {numero(e, 'm')};  k = {numero(k, 'W/(m·K)')};  S = {numero(S, 'm²')}", GRIS,
            ancla="middle")
    return l.esquema("Conducción a través de una pared", f"Pared de {numero(e, 'm')} con ΔT={numero(dT, 'K')}: "
                     f"fluyen {numero(I, 'W')}; resistencia térmica {numero(v['resistencia_termica_total'], 'K/W')}.")


def _cargas(cargas, punto, titulo, descripcion) -> Esquema | None:
    """Cargas (q, (x,y,z)) proyectadas en el plano de los dos ejes con más extensión."""
    if not cargas or len(cargas) > 12:
        return None
    todos = [p for _, p in cargas] + [punto]
    extension = [max(p[i] for p in todos) - min(p[i] for p in todos) for i in range(3)]
    i, j = sorted(sorted(range(3), key=lambda k: -extension[k])[:2])
    k = 3 - i - j
    if extension[k] > 1e-12:
        return None  # no caben en un plano de coordenadas: la proyección engañaría
    xs, ys = [p[i] for p in todos], [p[j] for p in todos]
    margen = 0.25 * max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
    l = Lienzo()
    ejes = Ejes(min(xs) - margen, max(xs) + margen, min(ys) - margen, max(ys) + margen, igual=True)
    nombres = "xyz"
    l.texto(600, 390, f"plano {nombres[i]}{nombres[j]}", GRIS, ancla="end")
    px, py = ejes.p(punto[i], punto[j])
    for n, (q, pos) in enumerate(cargas, 1):
        x, y = ejes.p(pos[i], pos[j])
        color = ROJO if q >= 0 else AZUL
        l.linea(x, y, px, py, GRIS, 1, True)
        l.circulo(x, y, 12, color, color, nombre="carga")
        l.texto(x, y + 5, "+" if q >= 0 else "−", "#ffffff", 16, "middle", True)
        l.texto(x, y + 30, f"q{n} = {con_prefijo(q, 'C')}", color, 12, "middle")
    l.circulo(px, py, 5, NEGRO, nombre="punto")
    l.texto(px, py - 12, f"P ({numero(punto[i])}; {numero(punto[j])}) m", NEGRO, ancla="middle")
    return l.esquema(titulo, descripcion, "Posiciones a escala.")


def potencial_cargas(entrada, v) -> Esquema | None:
    cargas = [(c["q"], tuple(c["pos"])) for c in entrada["cargas"]]
    return _cargas(cargas, tuple(entrada["punto"]), "Cargas puntuales y punto de cálculo",
                   f"{len(cargas)} cargas; en P el potencial es {numero(v['potencial_V'], 'V')} y el campo "
                   f"{numero(v['campo_electrico_modulo_N_C'], 'N/C')}.")


def cuerpos_en_el_plano(entrada, v) -> Esquema | None:
    """Las cargas y el punto; con masas no hay signo que pintar y lo dibuja la app."""
    if "cargas" not in entrada:
        return None
    cargas = [(c["q"], tuple(c["pos"])) for c in entrada["cargas"]]
    if entrada["modo"] == "componente_nula":
        cargas.append((v["carga_desconocida_C"], tuple(entrada["posicion_desconocida"])))
    punto = v["punto_de_equilibrio_m"] if entrada["modo"] == "equilibrio_cargas" else entrada["punto"]
    return _cargas(cargas, tuple(punto), "Cargas puntuales y punto que se estudia", f"{len(cargas)} cargas; en P el potencial es {numero(v['potencial_V'], 'V')}.")


def multipolos(entrada, v) -> Esquema | None:
    cargas = list(zip(entrada["cargas_C"], (tuple(p) for p in entrada["posiciones_m"])))
    return _cargas(cargas, tuple(entrada["punto_campo_m"]), "Distribución de cargas y punto de campo",
                   f"{len(cargas)} cargas; potencial exacto en P {numero(v['potencial_exacto_V'], 'V')}.")


def _niveles(niveles, salto, titulo, descripcion) -> Esquema:
    """``niveles``: (rótulo, energía); ``salto``: (desde, hasta) índices."""
    es = [e for _, e in niveles]
    l = Lienzo()
    margen = 0.18 * (max(es) - min(es) or 1.0)
    ejes = Ejes(0, 1, min(es) - margen, max(es) + margen, (120, 45, 520, 370))
    for rotulo, e in niveles:
        y = ejes.y(e)
        l.linea(150, y, 440, y, NEGRO, 2.4, nombre=rotulo)
        l.texto(142, y + 4, rotulo, NEGRO, ancla="end")
        l.texto(448, y + 4, numero(e, "eV"), GRIS)
    a, b = salto
    l.flecha(300, ejes.y(es[a]), 300, ejes.y(es[b]), MORADO, nombre="salto")
    l.texto(310, (ejes.y(es[a]) + ejes.y(es[b])) / 2, f"ΔE = {numero(abs(es[b] - es[a]), 'eV')}", MORADO)
    return l.esquema(titulo, descripcion, "Altura proporcional a la energía.")


def hidrogenoide(entrada, v) -> Esquema | None:
    Z, n1, n2 = entrada["Z"], int(entrada["n1"]), int(entrada["n2"])
    if n1 == n2:
        return None
    E1 = v["E_n1_eV"]
    niveles = sorted({n1, n2} | {n for n in range(1, 5)})
    tabla = [(f"n = {n}", E1 * n1 * n1 / (n * n)) for n in niveles]
    absorbe = n2 > n1
    return _niveles(tabla, (niveles.index(n1), niveles.index(n2)), f"Niveles del átomo hidrogenoide (Z = {Z})",
                    f"Transición n={n1} → n={n2} ({'absorción' if absorbe else 'emisión'}) de "
                    f"{numero(abs(v['delta_E_eV']), 'eV')}.")


def pozo_infinito(entrada, v) -> Esquema | None:
    n, E, L = int(entrada["nivel_n"]), v["energia_nivel_ev"], entrada["ancho_pozo_nm"]
    if not 1 <= n <= 6:
        return None
    l = Lienzo()
    l.linea(170, 50, 170, 370, NEGRO, 4)
    l.linea(470, 50, 470, 370, NEGRO, 4)
    l.linea(170, 370, 470, 370, NEGRO, 2)
    top = max(n, 3) ** 2
    for k in range(1, max(n, 3) + 1):
        y = 370 - 290 * k * k / top
        l.linea(170, y, 470, y, NEGRO if k == n else GRIS, 2 if k == n else 1, k != n, nombre=f"n{k}")
        l.texto(478, y + 4, f"n={k}: {numero(E * k * k / n ** 2, 'eV')}", NEGRO if k == n else GRIS, 12)
    y0 = 370 - 290 * n * n / top
    onda = [(170 + 300 * i / 120, y0 - 34 * math.sin(n * math.pi * i / 120)) for i in range(121)]
    l.curva(onda, MORADO, 2.2, nombre="psi")
    l.texto(178, y0 - 40, "ψ(x)", MORADO)
    l.texto(320, 392, f"L = {numero(L, 'nm')}", GRIS, ancla="middle")
    return l.esquema("Pozo de potencial infinito", f"Nivel n={n} con energía {numero(E, 'eV')} en un pozo de "
                     f"{numero(L, 'nm')}; la función de onda tiene {n - 1} nodos interiores.",
                     "ψ se dibuja sobre su nivel; su amplitud no está a escala.")
