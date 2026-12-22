# SPDX-License-Identifier: MIT
"""Esquemas de medidas y análisis: propagación de errores, números adimensionales y pozo racional."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)

_SIGNOS = {"suma": "a + b", "resta": "a − b", "producto": "a · b", "cociente": "a / b", "potencia": "aⁿ"}


def errores(entrada, v) -> Esquema | None:
    """El resultado sobre una recta, con las dos incertidumbres."""
    c, lineal = v["resultado"], v["incertidumbre_absoluta"]
    cuadratura = v.get("incertidumbre_gaussiana")
    ancho = 1.6 * max(lineal, cuadratura or 0.0)
    if not ancho > 0 or not math.isfinite(c):
        return None
    lienzo, ejes = Lienzo(), Ejes(c - ancho, c + ancho, 0, 1, (70, 100, 570, 300))
    base = 300
    lienzo.linea(50, base, 590, base, GRIS)
    for x in (c - lineal, c, c + lineal):
        lienzo.linea(ejes.x(x), base - 5, ejes.x(x), base + 5, GRIS)
        lienzo.texto(ejes.x(x), base + 24, numero(x), NEGRO, 12, "middle")
    barras = [("caso desfavorable", lineal, ROJO, 160)]
    if cuadratura is not None:
        barras.append(("en cuadratura", cuadratura, AZUL, 220))
    for rotulo, delta, color, y in barras:
        lienzo.linea(ejes.x(c - delta), y, ejes.x(c + delta), y, color, 4, nombre=rotulo)
        for x in (ejes.x(c - delta), ejes.x(c + delta)):
            lienzo.linea(x, y - 9, x, y + 9, color, 2)
        lienzo.circulo(ejes.x(c), y, 5, color, color)
        lienzo.texto(ejes.x(c), y - 16, f"{rotulo}: ± {numero(delta)}", color, ancla="middle")
    operacion = str(entrada["operacion"]).lower()
    signo = _SIGNOS[operacion] if operacion in _SIGNOS else operacion
    lienzo.texto(320, 60, f"c = {signo} = {v['texto_acotado'] if 'texto_acotado' in v else numero(c)}", NEGRO, ancla="middle")
    return lienzo.esquema("Propagación de errores", f"Resultado {numero(c)} con incertidumbre {numero(lineal)}.",
                          "Intervalos a escala entre sí.")


def adimensionales(entrada, v) -> Esquema | None:
    """Barras en escala logarítmica: cada número frente a 1."""
    claves = ("Biot", "Fourier", "Nusselt", "Prandtl", "Reynolds", "Grashof", "Peclet")
    datos = [(k, v[k]) for k in claves if isinstance(v.get(k), (int, float)) and v[k] > 0]
    if not datos:
        return None
    logs = [math.log10(x) for _k, x in datos]
    lo, hi = math.floor(min(0.0, *logs)), math.ceil(max(0.0, *logs))
    lienzo, ejes = Lienzo(), Ejes(lo, hi + 1e-9, 0, 1, (130, 60, 540, 350))
    paso = 270 / len(datos)
    for d in range(lo, hi + 1):
        lienzo.linea(ejes.x(d), 55, ejes.x(d), 345, "#dddddd", 1)
        lienzo.fijo(ejes.x(d), 362, "10" + str(d).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")), GRIS, 11, "middle")
    lienzo.linea(ejes.x(0), 55, ejes.x(0), 345, NEGRO, 1.6)
    for i, ((nombre, x), e) in enumerate(zip(datos, logs)):
        y = 60 + paso * i
        izquierda, derecha = sorted((ejes.x(0), ejes.x(e)))
        lienzo.rect(izquierda, y, max(derecha - izquierda, 1.0), paso * 0.62, AZUL if e >= 0 else NARANJA,
                    "none", nombre=nombre)
        lienzo.fijo(120, y + paso * 0.45, nombre, NEGRO, 12, "end")
        lienzo.fijo(628, y + paso * 0.45, numero(x), NEGRO, 12, "end")
    return lienzo.esquema("Números adimensionales",
                          "Orden de magnitud de cada número frente a 1: "
                          + ", ".join(f"{k} {numero(x)}" for k, x in datos) + ".",
                          "Escala logarítmica; la línea negra es el valor 1.")


def pozo_racional(entrada, v) -> Esquema | None:
    """U(x) = −2x/(x²+1) con la energía, el mínimo y los puntos de retorno."""
    if entrada.get("tipo") != "racional_upc":
        return None
    E, retornos = entrada["E"], list(v["puntos_retorno"])
    fin = max([4.0] + [1.15 * abs(x) for x in retornos if abs(x) < 12])
    abajo, arriba = -1.25, max(1.25, E + 0.25)
    if arriba > 4:
        return None
    lienzo, ejes = Lienzo(), Ejes(-fin, fin, abajo, arriba, (60, 55, 600, 355))
    lienzo.linea(ejes.x(-fin), ejes.y(0), ejes.x(fin), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(abajo), ejes.x(0), ejes.y(arriba), GRIS)
    xs = [-fin + 2 * fin * i / 300 for i in range(301)]
    lienzo.curva([ejes.p(x, -2 * x / (x * x + 1)) for x in xs], AZUL, nombre="U")
    lienzo.linea(ejes.x(-fin), ejes.y(E), ejes.x(fin), ejes.y(E), ROJO, 1.4, True, "energia")
    lienzo.texto(ejes.x(-fin) + 4, ejes.y(E) - 6, f"E = {numero(E, 'J')}", ROJO)
    xm, um = v["x_equilibrio"], v["potencial_minimo"]
    lienzo.circulo(ejes.x(xm), ejes.y(um), 5, VERDE, VERDE, nombre="minimo")
    lienzo.texto(ejes.x(xm), ejes.y(um) + 20, f"equilibrio estable x = {numero(xm, 'm')}", VERDE, ancla="middle")
    for x in retornos:
        if abs(x) <= fin:
            lienzo.circulo(ejes.x(x), ejes.y(E), 4, ROJO, ROJO, nombre="retorno")
            lienzo.texto(ejes.x(x), ejes.y(E) - 10, numero(x, "m"), NEGRO, 12, "middle")
    lienzo.texto(600, 45, "U(x) = −2x/(x² + 1)", AZUL, ancla="end")
    return lienzo.esquema("Pozo de potencial", f"Energía {numero(E, 'J')} sobre U(x); velocidad máxima "
                          f"{numero(v['velocidad_maxima'], 'm/s')} en x = {numero(xm, 'm')}.", "Curva y energía a escala.")
