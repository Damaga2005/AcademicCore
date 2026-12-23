# SPDX-License-Identifier: MIT
"""Esquemas de campos: ecuaciones de Maxwell, operadores diferenciales, gauge y contorno."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.esquemas_lienzo import (
    AZUL, GRIS, MORADO, NARANJA, NEGRO, ROJO, VERDE, Ejes, Esquema, Lienzo, numero)
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar

_FUNCIONES = {f: getattr(math, f) for f in ("sin", "cos", "tan", "exp", "log", "sqrt", "atan")} | {
    "pi": math.pi, "ln": math.log}


def _anillo(lienzo, x, y, r, color) -> None:
    lienzo.circulo(x, y, r, "none", color, 1.6)


def maxwell(entrada, v) -> Esquema:
    """Las cuatro ecuaciones en su forma integral, una por cuadrante."""
    lienzo = Lienzo()
    lienzo.linea(320, 35, 320, 385, GRIS, 1)
    lienzo.linea(20, 212, 620, 212, GRIS, 1)
    for x, y, t in ((30, 52, "Gauss: ∮E·dS = Q/ε₀"), (330, 52, "Gauss magnético: ∮B·dS = 0"),
                    (30, 232, "Faraday: ∮E·dl = −dΦB/dt"),
                    (330, 232, "Ampère-Maxwell: ∮B·dl = μ₀(I + ε₀ dΦE/dt)")):
        lienzo.fijo(x, y, t, NEGRO, 12, negrita=True)
    # carga positiva: el campo sale por toda la superficie cerrada
    _anillo(lienzo, 170, 130, 48, GRIS)
    lienzo.circulo(170, 130, 10, "#f6d5d1", ROJO)
    lienzo.fijo(170, 134, "+", ROJO, 13, "middle")
    for a in range(0, 360, 45):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        lienzo.flecha(170 + 14 * c, 130 - 14 * s, 170 + 68 * c, 130 - 68 * s, ROJO, grosor=1.4, nombre="E")
    # líneas de B cerradas: entran en la superficie tanto como salen
    _anillo(lienzo, 470, 130, 48, GRIS)
    for dy, etiqueta in ((-26, "B_sale"), (0, "B_medio"), (26, "B_entra")):
        lienzo.flecha(390, 130 + dy, 560, 130 + dy, AZUL, grosor=1.4, nombre=etiqueta)
    # flujo de B entrando en el papel y creciendo: E inducido antihorario (Lenz)
    _anillo(lienzo, 170, 305, 50, NARANJA)
    for dx in (-22, 0, 22):
        for dy in (-18, 12):
            lienzo.fijo(170 + dx, 309 + dy, "×", AZUL, 15, "middle")
    for desde in (20, 140, 260):
        a, b = math.radians(desde), math.radians(desde + 35)
        lienzo.flecha(170 + 50 * math.cos(a), 305 - 50 * math.sin(a), 170 + 50 * math.cos(b),
                      305 - 50 * math.sin(b), NARANJA, nombre="E_inducido")
    lienzo.fijo(235, 372, "B entrante y creciente", AZUL, 11, "middle")
    # corriente saliente (·): B antihorario
    _anillo(lienzo, 470, 305, 50, AZUL)
    lienzo.circulo(470, 305, 10, "#f6d5d1", ROJO)
    lienzo.circulo(470, 305, 2.5, ROJO, ROJO)
    for desde in (20, 140, 260):
        a, b = math.radians(desde), math.radians(desde + 35)
        lienzo.flecha(470 + 50 * math.cos(a), 305 - 50 * math.sin(a), 470 + 50 * math.cos(b),
                      305 - 50 * math.sin(b), AZUL, nombre="B_corriente")
    lienzo.fijo(535, 372, "I saliendo del papel", ROJO, 11, "middle")
    c = v["c_m_s"]
    return lienzo.esquema("Ecuaciones de Maxwell (forma integral)",
                          f"Las cuatro leyes; juntas dan ondas a c = {numero(c, 'm/s')}.",
                          f"Esquema cualitativo. c = 1/√(μ₀ε₀) = {numero(c, 'm/s')}.")


def operadores(entrada, v) -> Esquema | None:
    """El campo en el plano z = 0, evaluado en una rejilla dentro del cuadrado [0, a]²."""
    a = float(entrada["a"])
    expresiones = [str(e).replace("^", "**") for e in v["camp_vectorial"]]
    if not a > 0:
        return None
    n, muestras = 6, []
    for i in range(n):
        for j in range(n):
            x, y = a * (i + 0.5) / n, a * (j + 0.5) / n
            ambito = {**_FUNCIONES, "x": x, "y": y, "z": 0.0}
            fx, fy = (float(evaluar(e, ambito)) for e in expresiones[:2])
            if not (math.isfinite(fx) and math.isfinite(fy)):
                return None
            muestras.append((x, y, fx, fy))
    tope = max(math.hypot(fx, fy) for _x, _y, fx, fy in muestras)
    if not tope > 0:
        return None
    lienzo, ejes = Lienzo(), Ejes(0, a, 0, a, (60, 55, 360, 355), igual=True)
    lienzo.rect(ejes.x(0), ejes.y(a), ejes.x(a) - ejes.x(0), ejes.y(0) - ejes.y(a), "none", GRIS, 1.2)
    largo = 0.9 * (ejes.x(a) - ejes.x(0)) / n
    for x, y, fx, fy in muestras:
        px, py = ejes.p(x, y)
        dx, dy = largo * fx / tope, -largo * fy / tope
        lienzo.flecha(px - dx / 2, py - dy / 2, px + dx / 2, py + dy / 2, AZUL, grosor=1.4, nombre="campo")
    lienzo.texto(ejes.x(a), ejes.y(0) + 16, f"x = {numero(a)}", GRIS, 12, "end")
    lienzo.texto(ejes.x(0) - 4, ejes.y(a) + 4, f"y = {numero(a)}", GRIS, 12, "end")
    def legible(t):
        return str(t).replace("^2", "²").replace("^3", "³").replace("*", "·")

    filas = [f"div = {legible(v['divergencia_text'])}", f"rot z = {legible(v['rotacional_z_text'])}",
             "solenoidal" if v["es_solenoidal"] else "no solenoidal",
             "conservativo" if v["es_conservatiu"] else "no conservativo"]
    if v.get("potencial_escalar_text"):
        filas.append(f"potencial: {legible(v['potencial_escalar_text'])}")
    for k, fila in enumerate(filas):
        lienzo.texto(400, 100 + 30 * k, fila[:34], NEGRO)
    return lienzo.esquema("Campo vectorial en el plano z = 0", "; ".join(filas) + ".",
                          "Longitud de las flechas proporcional al módulo.")


def gauge(entrada, v) -> Esquema | None:
    """A y A' = A + ∇χ en el plano xy: cambia el potencial, no los campos."""
    ax, ay = v["A_x_T_m"], v["A_y_T_m"]
    bx, by = v["A_prima_x_T_m"], v["A_prima_y_T_m"]
    tope = max(math.hypot(ax, ay), math.hypot(bx, by))
    if not tope > 0:
        return None
    lienzo, k = Lienzo(), 130.0 / tope
    ox, oy = 210.0, 225.0
    lienzo.linea(60, oy, 360, oy, GRIS, 1)
    lienzo.linea(ox, 75, ox, 375, GRIS, 1)
    lienzo.texto(362, oy + 4, "x", GRIS)
    lienzo.texto(ox + 4, 72, "y", GRIS)
    punta, punta2 = (ox + k * ax, oy - k * ay), (ox + k * bx, oy - k * by)
    lienzo.flecha(ox, oy, *punta, AZUL, "A", grosor=6, nombre="A")
    lienzo.flecha(ox, oy, *punta2, MORADO, "A′ = A + ∇χ", nombre="A_prima", lado=-1)
    lienzo.linea(*punta, *punta2, NARANJA, 1.4, True, "grad_chi")
    E = [v[f"E_pred_{i}_V_m"] for i in "xyz"]
    B = [v[f"B_pred_{i}_T"] for i in "xyz"]
    for i, (rotulo, vector, unidad, color) in enumerate((("E", E, "V/m", ROJO), ("B", B, "T", VERDE))):
        lienzo.texto(400, 140 + 40 * i, f"{rotulo} = ({', '.join(numero(c) for c in vector)}) {unidad}", color)
    lienzo.texto(400, 230, "iguales con A y con A′", NEGRO)
    return lienzo.esquema("Transformación gauge", "El potencial vector cambia en ∇χ y los campos E y B no cambian.",
                          "Componentes x, y del potencial vector en el punto, a escala.")


def contorno(entrada, v) -> Esquema | None:
    """E a cada lado de la interfaz, descompuesto en normal y tangencial."""
    n = [float(c) for c in entrada["normal"]]
    modulo = math.sqrt(sum(c * c for c in n))
    n = [c / modulo for c in n]
    campos = []
    for clave in ("E1_V_m", "E2_V_m"):
        E = [float(c) for c in entrada[clave]]
        en = sum(a * b for a, b in zip(E, n))
        et = math.sqrt(sum((a - en * b) ** 2 for a, b in zip(E, n)))
        campos.append((et, en))
    tope = max(math.hypot(*c) for c in campos)
    if not tope > 0:
        return None
    k = 120.0 / tope
    lienzo = Lienzo()
    # la normal va del medio 1 (abajo) al medio 2 (arriba)
    lienzo.rect(30, 45, 580, 170, "#e3eefb", "none")
    lienzo.linea(30, 215, 610, 215, NEGRO, 2.5)
    lienzo.texto(40, 68, "medio 2", GRIS)
    lienzo.texto(40, 368, "medio 1", GRIS)
    lienzo.flecha(580, 215, 580, 150, GRIS, "n", nombre="normal")
    for (et, en), x0, y0, rotulo, color in ((campos[0], 170, 300, "E₁", ROJO), (campos[1], 400, 130, "E₂", AZUL)):
        cx, cy = x0 - k * et / 2, y0 + k * en / 2  # centrado en su medio
        x1, y1 = cx + k * et, cy - k * en
        lienzo.linea(cx, cy, x1, cy, color, 1.2, True, f"{rotulo}_t")
        lienzo.linea(x1, cy, x1, y1, color, 1.2, True, f"{rotulo}_n")
        lienzo.flecha(cx, cy, x1, y1, color, rotulo, nombre=rotulo)
        lienzo.texto(x0 if y0 > 215 else 180, 358 if y0 > 215 else 130, f"{rotulo}: tangencial {numero(et)}, normal {numero(en)} V/m",
                     color, 12, "middle")
    residuos = max(abs(v[c]) for c in ("residuo_E_tangencial_V_m", "residuo_H_tangencial_A_m",
                                       "residuo_D_normal_C_m2", "residuo_B_normal_T"))
    cumple = residuos <= 1e-9 * max(1.0, tope)
    veredicto = "se cumplen las condiciones" if cumple else "NO se cumplen (hay residuo)"
    lienzo.texto(628, 36, veredicto, VERDE if cumple else ROJO, ancla="end")
    return lienzo.esquema("Condiciones de contorno", f"E a ambos lados de la interfaz: {veredicto}.",
                          "Plano formado por la normal y la componente tangencial de cada campo.")
