# SPDX-License-Identifier: MIT
"""Esquemas de materia y radiación térmica: curva de Planck y regla de la palanca."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)


def cuerpo_negro(entrada, v) -> Esquema:
    T, pico = v["temperatura_k"], v["lambda_max_nm"]
    c2 = 1.438776877e-2  # segunda constante de radiación, h·c/k (m·K)

    def forma(lam_nm):
        x = c2 / (lam_nm * 1e-9 * T)
        return 0.0 if x > 700 else (lam_nm ** -5) / math.expm1(x)

    fin = 4 * pico
    maximo = forma(pico)
    lienzo, ejes = Lienzo(), Ejes(0, fin, 0, 1.15, (60, 60, 600, 355))
    lienzo.linea(60, 355, 600, 355, GRIS)
    lienzo.linea(60, 60, 60, 355, GRIS)
    if 380 < fin:
        lienzo.rect(ejes.x(380), ejes.y(1.1), ejes.x(min(750, fin)) - ejes.x(380), ejes.y(0) - ejes.y(1.1),
                    "#f4eefa", "none", nombre="visible")
        lienzo.texto(ejes.x((380 + min(750, fin)) / 2), ejes.y(1.1) + 14, "visible", MORADO, 12, "middle")
    lienzo.curva([ejes.p(x, forma(x) / maximo) for x in (fin * i / 300 for i in range(1, 301))], AZUL,
                 nombre="Planck")
    lienzo.linea(ejes.x(pico), ejes.y(0), ejes.x(pico), ejes.y(1), ROJO, 1.2, True, nombre="pico")
    lienzo.texto(ejes.x(pico) + 6, ejes.y(1) - 4, f"λ máx = {numero(pico, 'nm')}", ROJO)
    lienzo.texto(600, 375, f"λ (nm), hasta {numero(fin)}", GRIS, 12, "end")
    lienzo.texto(600, 45, f"T = {numero(T, 'K')}, I = {numero(v['intensidad_total_w_m2'], 'W/m²')}", NEGRO,
                 ancla="end")
    return lienzo.esquema("Radiación de cuerpo negro", f"A {numero(T, 'K')} el máximo está en {numero(pico, 'nm')}.",
                          "Forma de la curva de Planck, normalizada a su máximo.")


def palanca(entrada, v) -> Esquema:
    c, a, b = entrada["composicion_global"], entrada["composicion_fase_alfa"], entrada["composicion_fase_beta"]
    lienzo, ejes = Lienzo(), Ejes(min(a, c) - 0.05, max(b, c) + 0.05, 0, 1, (60, 100, 580, 300))
    y = 220.0
    lienzo.linea(ejes.x(a), y, ejes.x(b), y, NEGRO, 5, nombre="palanca")
    for x, color, rotulo in ((a, AZUL, "α"), (b, VERDE, "β"), (c, ROJO, "global")):
        lienzo.circulo(ejes.x(x), y, 7, color, color, nombre=rotulo)
        lienzo.texto(ejes.x(x), y + 28, f"{rotulo}: {numero(x)}", color, ancla="middle")
    lienzo.poligono([(ejes.x(c), y + 40), (ejes.x(c) - 14, y + 64), (ejes.x(c) + 14, y + 64)], "#dddddd", NEGRO,
                    nombre="apoyo")
    lienzo.texto(ejes.x((a + c) / 2), y - 20, f"fracción β = {numero(v['fraccion_beta'])}", VERDE, ancla="middle")
    lienzo.texto(ejes.x((b + c) / 2), y - 20, f"fracción α = {numero(v['fraccion_alfa'])}", AZUL, ancla="middle")
    return lienzo.esquema("Regla de la palanca", f"α = {numero(v['fraccion_alfa'])} y β = "
                          f"{numero(v['fraccion_beta'])}: cada fracción es el brazo opuesto.",
                          "Composiciones a escala.")
