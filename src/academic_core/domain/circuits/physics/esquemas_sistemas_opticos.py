# SPDX-License-Identifier: MIT
"""Esquemas de sistemas ópticos: superficies trazadas, aberraciones, matrices ABCD, láminas y guías."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Esquema, Lienzo, numero)

_VIDRIO = "#e3eefb"


def _superficies(lienzo, entrada, x0=300.0, ancho=170.0, cy=215.0, semi=95.0) -> list[float]:
    """Dibuja las superficies del sistema (curvatura según el signo del radio) y devuelve sus x."""
    radios = entrada["radios_m"]
    espesores = entrada["espesores_siguientes_m"] if "espesores_siguientes_m" in entrada else []
    total = sum(espesores[:len(radios) - 1])
    xs = [x0]
    for i in range(1, len(radios)):
        xs.append(x0 + ancho * sum(espesores[:i]) / total if total else x0 + ancho * i / len(radios))
    for i, (x, r) in enumerate(zip(xs, radios), 1):
        flecha = 0.0 if not r else math.copysign(22.0, r)
        lienzo.curva([(x + flecha * ((k / 20) ** 2), cy + semi * k / 20) for k in range(-20, 21)], AZUL, 2.2,
                     nombre=f"superficie {i}")
        lienzo.texto(x + flecha, cy - semi - 8, f"R{i} = {numero(r, 'm')}" if r else f"R{i} plana", AZUL, 12,
                     "middle")
    return xs


def trazado(entrada, v) -> Esquema | None:
    lienzo, cy = Lienzo(), 215.0
    lienzo.linea(20, cy, 620, cy, GRIS, 1, True, nombre="eje")
    xs = _superficies(lienzo, entrada)
    def primero(*claves):
        return next(v[k] for k in claves if k in v)

    h1 = primero("altura_marginal_primera_superficie_m", "altura_radial_marginal_primera_superficie_m",
                 "altura_marginal_en_stop_m")
    hs = primero("altura_marginal_salida_m", "altura_radial_marginal_salida_m", "altura_principal_en_stop_m")
    rotulo_salida = "h salida" if "altura_marginal_en_stop_m" not in v else "h principal en el stop"
    escala = 75.0 / max(abs(h1), abs(hs), 1e-12)
    puntos = [(60, cy), (xs[0], cy - h1 * escala), (xs[-1], cy - hs * escala)]  # con signo: puede cruzar el eje
    lienzo.curva(puntos, NARANJA, 2, nombre="rayo marginal")
    lienzo.flecha(*puntos[-1], puntos[-1][0] + 90, puntos[-1][1], NARANJA, nombre="salida")
    lienzo.circulo(60, cy, 4, VERDE, VERDE, nombre="objeto")
    if "distancia_objeto_m" in entrada:
        lienzo.texto(60, cy + 22, f"objeto a {numero(entrada['distancia_objeto_m'], 'm')}", VERDE, ancla="middle")
    lienzo.texto(xs[0] - 8, cy - h1 * escala - 6, f"h = {numero(h1, 'm')}", NARANJA, ancla="end")
    lienzo.texto(xs[-1] + 40, cy - hs * escala - 8, f"{rotulo_salida} = {numero(hs, 'm')}", NARANJA)
    n = entrada["indices_despues"]
    lienzo.texto(320, 385, "índices tras cada superficie: " + ", ".join(numero(x) for x in n), GRIS,
                 ancla="middle")
    return lienzo.esquema("Trazado de rayos", f"{len(entrada['radios_m'])} superficie(s): el rayo marginal entra "
                          f"a {numero(h1, 'm')} del eje y sale a {numero(hs, 'm')}.",
                          "Alturas entre sí a escala; posiciones y curvaturas, esquemáticas. Salida no prolongada.")


def seidel(entrada, v) -> Esquema | None:
    nombres = [k for k in ("S_I_esferica_m", "S_II_coma_m", "S_III_astigmatismo_m", "S_IV_petzval_1_m",
                           "S_V_distorsion_m") if k in v]
    if not nombres:
        return None
    lienzo = Lienzo()
    lienzo.linea(20, 130, 620, 130, GRIS, 1, True)
    _superficies(lienzo, entrada, cy=130.0, semi=60.0)
    sumas = [k for k in nombres if k != "S_IV_petzval_1_m"]
    tope = max((abs(v[k]) for k in sumas), default=0.0) or 1.0
    for i, k in enumerate(sumas):
        y = 235 + 36 * i
        largo = 190 * v[k] / tope
        lienzo.rect(330 + min(largo, 0), y, abs(largo), 20, MORADO if largo >= 0 else ROJO, "none", nombre=k)
        lienzo.texto(130, y + 15, k.replace("_m", "").replace("_", " "), NEGRO, ancla="end")
        lienzo.texto(330 + max(largo, 0) + 8, y + 15, numero(v[k], "m"), GRIS)
    lienzo.linea(330, 228, 330, 232 + 36 * len(sumas), NEGRO, 1.5)
    if "S_IV_petzval_1_m" in v:
        lienzo.texto(620, 40, f"Petzval S_IV = {numero(v['S_IV_petzval_1_m'], '1/m')}", AZUL, ancla="end")
    return lienzo.esquema("Aberraciones de Seidel", "Sistema y tamaño relativo de cada suma de Seidel.",
                          "Barras a escala entre sí; hacia la izquierda, negativas.")


def abcd(entrada, v) -> Esquema:
    elementos = entrada["elementos"]
    lienzo, cy = Lienzo(), 200.0
    lienzo.linea(20, cy, 620, cy, GRIS, 1, True)
    paso = 560.0 / max(len(elementos), 1)
    for i, e in enumerate(elementos):
        x = 40 + paso * (i + 0.5)
        if e["tipo"] == "propagacion":
            lienzo.flecha(x - paso / 2 + 8, cy + 90, x + paso / 2 - 8, cy + 90, GRIS, nombre="propagación")
            lienzo.texto(x, cy + 112, f"d = {numero(e['d'], 'm')}" if "d" in e else "propagación", GRIS,
                         ancla="middle")
        else:
            lienzo.linea(x, cy - 80, x, cy + 80, AZUL, 3, nombre=e["tipo"])
            dato = next((f"{k} = {numero(val)}" for k, val in e.items() if isinstance(val, (int, float))), "")
            lienzo.texto(x, cy - 92, f"{e['tipo']} {dato}", AZUL, 12, "middle")
    lienzo.texto(320, 355, f"A = {numero(v['A'])}   B = {numero(v['B'])}   C = {numero(v['C'])}   "
                           f"D = {numero(v['D'])}", NEGRO, ancla="middle")
    estable = "estable" if v["cavidad_resonadora_estable"] else "inestable"
    lienzo.texto(320, 378, f"focal efectiva {numero(v['distancia_focal_efectiva_m'], 'm')}; cavidad {estable}",
                 VERDE, ancla="middle")
    return lienzo.esquema("Sistema óptico por matrices", f"{len(elementos)} elementos en orden; matriz total "
                          f"A={numero(v['A'])}, B={numero(v['B'])}, C={numero(v['C'])}, D={numero(v['D'])}.",
                          "La luz va de izquierda a derecha; separaciones no a escala.")


def aberracion_cromatica(entrada, v) -> Esquema:
    lienzo, cy, x0 = Lienzo(), 215.0, 180.0
    fr, fa = v["focal_roja_m"], v["focal_azul_m"]
    k = 360.0 / max(abs(fr), abs(fa))
    lienzo.linea(20, cy, 620, cy, GRIS, 1, True)
    lienzo.curva([(x0 + 18 * (1 - (t / 20) ** 2), cy + 110 * t / 20) for t in range(-20, 21)], AZUL, 2)
    lienzo.curva([(x0 - 18 * (1 - (t / 20) ** 2), cy + 110 * t / 20) for t in range(-20, 21)], AZUL, 2)
    for f, color, rotulo, dy in ((fa, AZUL, "azul", -30), (fr, ROJO, "rojo", 40)):
        for signo in (1, -1):
            lienzo.curva([(30, cy - 70 * signo), (x0, cy - 70 * signo), (x0 + abs(f) * k, cy)], color, 1.6,
                         nombre=f"rayo {rotulo}")
        lienzo.circulo(x0 + abs(f) * k, cy, 4, color, color, nombre=f"foco {rotulo}")
        lienzo.texto(x0 + abs(f) * k, cy + dy, f"f {rotulo} = {numero(f, 'm')}", color, ancla="middle")
    lienzo.texto(320, 385, f"separación de focos {numero(v['delta_focal_m'], 'm')}", NEGRO, ancla="middle")
    return lienzo.esquema("Aberración cromática", f"El azul enfoca en {numero(fa, 'm')} y el rojo en "
                          f"{numero(fr, 'm')}.", "Focales a escala entre sí.")


def aberracion_esferica(entrada, v) -> Esquema:
    lienzo, cy, x0 = Lienzo(), 215.0, 180.0
    fp, fm = v["focal_paraxial_m"], v["focal_marginal_m"]
    k = 360.0 / max(abs(fp), abs(fm))
    lienzo.linea(20, cy, 620, cy, GRIS, 1, True)
    lienzo.linea(x0, cy - 120, x0, cy + 120, AZUL, 4, nombre="lente")
    for f, h, color, rotulo, dy in ((fm, 90, ROJO, "marginal", -30), (fp, 30, VERDE, "paraxial", 40)):
        for signo in (1, -1):
            lienzo.curva([(30, cy - h * signo), (x0, cy - h * signo), (x0 + abs(f) * k, cy)], color, 1.6,
                         nombre=f"rayo {rotulo}")
        lienzo.texto(x0 + abs(f) * k, cy + dy, f"foco {rotulo} {numero(f, 'm')}", color, ancla="middle")
    lienzo.texto(320, 385, f"aberración longitudinal {numero(v['aberracion_longitudinal_m'], 'm')}", NEGRO,
                 ancla="middle")
    return lienzo.esquema("Aberración esférica", f"Los rayos marginales cortan el eje en {numero(fm, 'm')} y los "
                          f"paraxiales en {numero(fp, 'm')}.", "Focales a escala entre sí.")


def lente_de_modo(entrada, v) -> Esquema | None:
    """La lente de «vibraciones, ondas y óptica»: reutiliza el dibujo de la lente delgada."""
    from academic_core.domain.circuits.physics.esquemas_optica import lente

    if "distancia_imagen_s_prime_m" not in v or entrada["submodo"] != "lente":
        return None
    return lente({"altura_objeto_y_m": v["altura_objeto_y_m"]} if "altura_objeto_y_m" in v else {}, {"distancia_focal_f_m": v["distancia_focal_imagen_f_prime_m"],
                           "posicion_objeto_s_m": v["distancia_objeto_s_m"],
                           "posicion_imagen_s_prima_m": v["distancia_imagen_s_prime_m"],
                           "aumento_lateral": v["aumento_lateral_m"]})


def telescopio(entrada, v) -> Esquema | None:
    if entrada["modo"] != "telescopio":
        return None
    fo, fe, m = entrada["focal_objetivo_m"], entrada["focal_ocular_m"], v["aumento"]
    if fo <= 0 or fe <= 0:
        return None
    lienzo, cy = Lienzo(), 215.0
    k = 440.0 / (fo + fe)
    xo, xe, xf = 90.0, 90.0 + (fo + fe) * k, 90.0 + fo * k
    lienzo.linea(20, cy, 620, cy, GRIS, 1, True)
    for x, rotulo, f, alto in ((xo, "objetivo", fo, 110), (xe, "ocular", fe, 80)):
        lienzo.linea(x, cy - alto, x, cy + alto, AZUL, 4, nombre=rotulo)
        lienzo.texto(x, cy - alto - 8, f"{rotulo} f = {numero(f, 'm')}", AZUL, ancla="middle")
    lienzo.circulo(xf, cy, 4, NEGRO, NEGRO, nombre="foco común")
    lienzo.curva([(20, cy - 45), (xo, cy - 45), (xe, cy + 45 * fe / fo), (620, cy + 45 * fe / fo)], NARANJA, 2,
                 nombre="rayo")
    lienzo.texto(320, 375, f"aumento = {numero(m)} (invierte la imagen)", NEGRO, ancla="middle")
    return lienzo.esquema("Instrumento de dos lentes", f"Objetivo de {numero(fo, 'm')} y ocular de "
                          f"{numero(fe, 'm')}: aumento {numero(m)}.", "Separación y focales a escala.")


def lamina(entrada, v) -> Esquema:
    """Lámina entre dos medios: incidente, ecos reflejados y transmitidos."""
    n0, n1, d = entrada["n0"], entrada["n1"], entrada["grosor_d_m"]
    n2 = entrada["n2"] if "n2" in entrada else n0
    lienzo = Lienzo()
    lienzo.rect(230, 60, 180, 300, _VIDRIO, AZUL, nombre="lámina")
    for x, n in ((120, n0), (320, n1), (520, n2)):
        lienzo.texto(x, 80, f"n = {numero(n)}", NEGRO, ancla="middle")
    lienzo.flecha(40, 110, 230, 150, NARANJA, nombre="incidente")
    y = 150.0
    for i in range(3):
        lienzo.flecha(230, y, 60, y + 36, ROJO, nombre=f"eco {i + 1}")
        lienzo.linea(230, y, 410, y + 32, NARANJA, 1.6)
        lienzo.flecha(410, y + 32, 580, y + 68, VERDE, nombre=f"transmitido {i + 1}")
        lienzo.linea(410, y + 32, 230, y + 64, NARANJA, 1.6)
        y += 64
    lienzo.texto(320, 378, f"d = {numero(d, 'm')}", AZUL, ancla="middle")
    if "rho_01" in v:
        lienzo.texto(20, 395, f"ρ01 = {numero(v['rho_01'])}, τ01 = {numero(v['tau_01'])}", GRIS)
    return lienzo.esquema("Lámina con ecos múltiples", f"Lámina de índice {numero(n1)} y grosor {numero(d, 'm')}: "
                          "parte se refleja y parte se transmite en cada cara.",
                          "Rayos inclinados solo para separar los ecos; la incidencia del problema es normal.")


def guia_dielectrica(entrada, v) -> Esquema:
    n1, n2, d = entrada["n_nucleo"], entrada["n_revestimiento"], entrada["espesor_m"]
    lienzo, cy = Lienzo(), 215.0
    lienzo.rect(60, 90, 520, 250, "#eef2f7", "none")
    lienzo.rect(60, 165, 520, 100, _VIDRIO, AZUL, nombre="núcleo")
    u = v["u_modo_fundamental"]
    w = math.sqrt(max(v["parametro_V"] ** 2 - u ** 2, 0.0))

    def campo(s):  # s en semiespesores desde el centro
        return math.cos(u * s) if abs(s) <= 1 else math.cos(u) * math.exp(-w * (abs(s) - 1))

    lienzo.curva([(320 + 180 * campo(k / 50), cy + 50 * k / 50) for k in range(-125, 126)], ROJO, 2.2,
                 nombre="modo")
    lienzo.linea(320, 90, 320, 340, GRIS, 1, True)
    lienzo.texto(70, 188, f"núcleo n = {numero(n1)}, d = {numero(d, 'm')}", AZUL)
    lienzo.texto(70, 120, f"revestimiento n = {numero(n2)}", GRIS)
    lienzo.texto(320, 375, f"V = {numero(v['parametro_V'])}, u = {numero(u)}, "
                           f"n_eff = {numero(v['indice_efectivo_TE0'])}", NEGRO, ancla="middle")
    return lienzo.esquema("Guía de ondas plana", f"Modo fundamental TE0 con índice efectivo "
                          f"{numero(v['indice_efectivo_TE0'])}.", "Perfil del campo del modo frente a la posición.")
