# SPDX-License-Identifier: MIT
"""Esquemas de cuántica y semiconductores: momentos acoplados, degeneración y masa efectiva."""

from __future__ import annotations

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def _fraccion(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{int(round(2 * x))}/2"


def momentos_acoplados(entrada, v) -> Esquema | None:
    """Una columna por J, con un punto por cada M = −J…J."""
    jmin, jmax, total = v["J_minimo"], v["J_maximo"], int(v["dimension_total_producto"])
    cuantos = int(v["numero_valores_J"])
    if cuantos > 12 or jmax > 10:
        return None
    lienzo, ejes = Lienzo(), Ejes(-0.6, cuantos - 0.4, -jmax - 0.6, jmax + 0.6, (90, 60, 600, 360))
    lienzo.linea(70, ejes.y(-jmax - 0.4), 70, ejes.y(jmax + 0.4), GRIS)
    lienzo.texto(56, ejes.y(jmax + 0.4) - 6, "M", GRIS, ancla="middle")
    for k in range(int(round(2 * jmax)) + 1):
        m = -jmax + k
        lienzo.linea(66, ejes.y(m), 74, ejes.y(m), GRIS)
        if jmax <= 6:
            lienzo.fijo(60, ejes.y(m) + 4, _fraccion(m), GRIS, 11, "end")
    for i in range(cuantos):
        J = jmin + i
        for k in range(int(round(2 * J)) + 1):
            lienzo.circulo(ejes.x(i), ejes.y(-J + k), 5, AZUL, AZUL, nombre=f"J{i}")
        lienzo.texto(ejes.x(i), 382, f"J = {_fraccion(J)} ({int(round(2 * J)) + 1})", NEGRO, 12, "middle")
    cabecera = f"j₁ = {_fraccion(v['j1'])}, j₂ = {_fraccion(v['j2'])}: {total} estados"
    lienzo.texto(628, 36, cabecera, NEGRO, ancla="end")
    return lienzo.esquema("Acoplamiento de momentos angulares",
                          f"{cabecera}, repartidos en J de {_fraccion(jmin)} a {_fraccion(jmax)}.",
                          "Cada punto es un estado |J, M⟩; no se representan energías.")


def degeneracion(entrada, v) -> Esquema | None:
    """Los estados de un nivel, una casilla por estado."""
    g = int(v["degeneracion_enumerada"])
    if not 0 < g <= 120:
        return None
    lienzo = Lienzo()
    columnas = min(g, 12)
    filas = (g + columnas - 1) // columnas
    lado = min(40.0, 480 / columnas, 250 / filas)
    x0, y0 = 320 - lado * columnas / 2, 215 - lado * filas / 2
    for i in range(g):
        lienzo.rect(x0 + lado * (i % columnas) + 2, y0 + lado * (i // columnas) + 2, lado - 4, lado - 4,
                    "#dbe8f8", AZUL, 1.2, "estado")
    sistema = str(v["sistema"]).replace("_", " ")
    lienzo.texto(320, 55, f"{sistema}: g = {str(v['formula']).replace('^2', '²')} = {g}", NEGRO, ancla="middle")
    return lienzo.esquema("Degeneración de un nivel", f"El nivel de {sistema} tiene {g} estados con la misma "
                          "energía.", "Una casilla por estado.")


def masa_efectiva(entrada, v) -> Esquema | None:
    """E(k) del electrón libre y de la banda con la masa efectiva calculada."""
    m = v["masa_dos_relativa_me"]
    if not m > 0:
        return None
    techo = 1.1 * max(1.0, 1.0 / m)
    lienzo, ejes = Lienzo(), Ejes(-1, 1, 0, techo, (70, 60, 600, 350))
    lienzo.linea(ejes.x(-1), ejes.y(0), ejes.x(1), ejes.y(0), GRIS)
    lienzo.linea(ejes.x(0), ejes.y(0), ejes.x(0), ejes.y(techo), GRIS)
    ks = [-1 + i / 50 for i in range(101)]
    lienzo.curva([ejes.p(k, k * k) for k in ks], GRIS, 1.6, True, "libre")
    lienzo.curva([ejes.p(k, k * k / m) for k in ks], ROJO, 2.4, nombre="banda")
    lienzo.texto(ejes.x(1), ejes.y(1) - 6, "electrón libre (mₑ)", GRIS, ancla="end")
    lienzo.texto(ejes.x(-1), ejes.y(1 / m) - 6, f"banda (m* = {numero(m)} mₑ)", ROJO)
    lienzo.texto(ejes.x(1), ejes.y(0) + 16, "k", GRIS, ancla="end")
    lienzo.texto(ejes.x(0) + 6, ejes.y(techo) + 4, "E", GRIS)
    lienzo.texto(628, 36, f"Nc = {numero(entrada['Nc_m3'], 'm⁻³')} a {numero(entrada['T_K'], 'K')}", VERDE,
                 ancla="end")
    return lienzo.esquema("Masa efectiva de densidad de estados", f"La banda se curva como una partícula de "
                          f"{numero(m)} masas del electrón.",
                          "Parábolas con la misma escala: a más masa, más plana.")
