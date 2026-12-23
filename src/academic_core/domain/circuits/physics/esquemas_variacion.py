# SPDX-License-Identifier: MIT
"""«Cómo varía»: la curva de un resultado frente a un dato, calculada punto a punto por el motor."""

from __future__ import annotations

import copy
import math
import time

from academic_core.domain.circuits.physics import simbolos_nombres as simbolos
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.esquemas_dependencias import aplanados
from academic_core.domain.circuits.physics.esquemas_lienzo import AZUL, GRIS, NEGRO, ROJO, Ejes, Esquema, Lienzo, numero
from academic_core.errors import AcademicCoreError

#: puntos como mucho en una curva
PUNTOS = 81
#: segundos como mucho calculando una curva
PRESUPUESTO_CURVA_S = 1.5


def datos_variables(resultado) -> list[str]:
    """Datos numéricos sueltos (no listas), que son los que se pueden barrer."""
    return [k for k, v in resultado.entrada.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)]


def resultados_variables(resultado) -> list[str]:
    return list(aplanados(resultado.valores, resultado.unidades))


def _valor_en(operacion, entrada, dato, x, nombre) -> float | None:
    otra = copy.deepcopy(entrada)
    otra[dato] = x
    try:
        r = calcular({"operacion": operacion, "entrada": otra})
    except (AcademicCoreError, ArithmeticError, ValueError, TypeError, KeyError, IndexError):
        return None
    valores = aplanados(r.valores, r.unidades)
    return valores[nombre] if nombre in valores else None


def puntos(resultado, dato: str, nombre: str) -> list[tuple[float, float | None]]:
    """(dato, resultado) entre ×0,25 y ×2,5 del valor actual; ``None`` donde el motor no admite el dato."""
    v = resultado.entrada[dato]
    entero = isinstance(v, int)
    if entero:
        xs = list(range(max(v - 10, 0 if v >= 0 else v - 10), v + 21))
    else:
        a, b = (0.25 * v, 2.5 * v) if v else (-1.0, 1.0)
        a, b = min(a, b), max(a, b)
        xs = sorted({a + (b - a) * i / (PUNTOS - 1) for i in range(PUNTOS)} | {float(v)})
    limite = time.monotonic() + PRESUPUESTO_CURVA_S
    hechos: dict[float, float | None] = {}
    # primero un barrido grueso de todo el intervalo y luego se rellena mientras haya tiempo
    for paso in (8, 4, 2, 1):
        for x in xs[::paso] + [v]:
            if x not in hechos:
                if time.monotonic() > limite and len(hechos) >= 8:
                    return sorted(hechos.items())
                hechos[x] = _valor_en(resultado.operacion, resultado.entrada, dato, x, nombre)
    return sorted(hechos.items())


def pareja_por_defecto(resultado) -> tuple[str, str] | None:
    """El primer dato y resultado que de verdad se mueven juntos."""
    antes = aplanados(resultado.valores, resultado.unidades)
    for dato in datos_variables(resultado):
        v = resultado.entrada[dato]
        x = v + 1 if isinstance(v, int) else (v * 1.3 if v else 0.3)
        otra = copy.deepcopy(resultado.entrada)
        otra[dato] = x
        try:
            r = calcular({"operacion": resultado.operacion, "entrada": otra})
        except (AcademicCoreError, ArithmeticError, ValueError, TypeError, KeyError, IndexError):
            continue
        ahora = aplanados(r.valores, r.unidades)
        for nombre, valor in antes.items():
            if (nombre in ahora and not math.isclose(ahora[nombre], valor, rel_tol=1e-6)
                    and not nombre.startswith(("residuo", "error")) and ahora[nombre] != x):
                return dato, nombre
    return None


def variacion(resultado, dato: str, nombre: str) -> Esquema | None:
    serie = puntos(resultado, dato, nombre)
    buenos = [(x, y) for x, y in serie if y is not None]
    if len(buenos) < 3:
        return None
    xs, ys = [x for x, _ in buenos], [y for _, y in buenos]
    ymin, ymax = min(ys), max(ys)
    margen = 0.08 * (ymax - ymin) or 0.1 * abs(ymax) or 1.0
    lienzo = Lienzo()
    ejes = Ejes(min(xs), max(xs), ymin - margen, ymax + margen, (90, 50, 610, 345))
    lienzo.linea(90, 345, 610, 345, GRIS)
    lienzo.linea(90, 50, 90, 345, GRIS)
    for i in range(5):
        x = min(xs) + (max(xs) - min(xs)) * i / 4
        y = ymin + (ymax - ymin) * i / 4
        lienzo.linea(ejes.x(x), 345, ejes.x(x), 350, GRIS, 1)
        lienzo.fijo(ejes.x(x), 363, numero(x), GRIS, 11, "middle")
        if ymax > ymin:
            lienzo.linea(85, ejes.y(y), 90, ejes.y(y), GRIS, 1)
            lienzo.fijo(82, ejes.y(y) + 4, numero(y), GRIS, 11, "end")
    tramo: list[tuple[float, float]] = []
    for x, y in [*serie, (None, None)]:  # un hueco del motor parte la curva: no se une por encima
        if y is None:
            if len(tramo) > 1:
                lienzo.curva(tramo, AZUL, nombre="curva")
            tramo = []
        else:
            tramo.append(ejes.p(x, y))
    actual_x = float(resultado.entrada[dato])
    actual_y = aplanados(resultado.valores, resultado.unidades)[nombre]
    if min(xs) <= actual_x <= max(xs):
        px, py = ejes.p(actual_x, actual_y)
        lienzo.linea(px, py, px, 345, ROJO, 1, True)
        lienzo.linea(px, py, 90, py, ROJO, 1, True)
        lienzo.circulo(px, py, 5, ROJO, ROJO, nombre="actual")
        lienzo.texto(px + 8, py - 8, f"({numero(actual_x)}; {numero(actual_y)})", ROJO)
    a, b = simbolos.texto(dato), simbolos.texto(nombre)
    lienzo.fijo(610, 385, a, NEGRO, 13, "end")
    lienzo.fijo(12, 40, b, NEGRO, 13)
    huecos = len(serie) - len(buenos)
    nota = "Calculada por el motor; los demás datos, fijos." + (
        f" Sin curva donde el motor rechaza el valor ({huecos} puntos)." if huecos else "")
    return lienzo.esquema(f"Cómo varía {b} con {a}", f"{b} frente a {a}: vale {numero(actual_y)} cuando {a} es "
                          f"{numero(actual_x)}; en el intervalo va de {numero(ymin)} a {numero(ymax)}.", nota)
