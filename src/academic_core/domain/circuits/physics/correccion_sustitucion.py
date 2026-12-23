# SPDX-License-Identifier: MIT
"""Busca qué número está mal puesto en la sustitución que ha escrito el alumno."""

from __future__ import annotations

import math
from typing import Callable

from academic_core.domain.circuits.physics import correccion_lectura as lectura
from academic_core.domain.circuits.physics import simbolos_nombres as simbolos


def _porque(puesto: float, bueno: float) -> str:
    if math.isclose(puesto, bueno - 273.15, rel_tol=1e-3):
        return " Lo has puesto en °C: aquí va en kelvin."
    if puesto and bueno:
        k = math.log10(abs(puesto / bueno))
        if abs(k) >= 1 and abs(k - round(k)) < 1e-9:
            return " Es el mismo dato sin convertir las unidades."
    if math.isclose(puesto, 2 * bueno, rel_tol=1e-6):
        return " Es el doble: ¿diámetro por radio?"
    return ""


def numero_mal_puesto(expresion: str, datos: dict[str, float], evalua: Callable[[list[str]], float | None],
                      cuadra: Callable[[float], bool]) -> tuple[str, str] | None:
    """(explicación, número escrito) si cambiando un solo número por un dato sale el resultado.

    ``evalua`` calcula una lista de piezas; ``cuadra`` dice si es el resultado correcto.
    """
    partes = lectura.piezas(expresion)
    if not partes:
        return None
    hallados = []
    for i, pieza in enumerate(partes):
        if not pieza[0].isdigit():
            continue
        puesto = float(pieza)
        for nombre, bueno in datos.items():
            if math.isclose(puesto, abs(bueno), rel_tol=1e-6) or bueno <= 0:
                continue
            valor = evalua(partes[:i] + [f"{bueno:.15g}"] + partes[i + 1:])
            if valor is None or not cuadra(valor):
                continue
            porque = _porque(puesto, bueno)
            otro = next((n for n, x in datos.items() if n != nombre and math.isclose(puesto, x, rel_tol=1e-6)), None)
            # primero el que tiene explicación: es otro dato, o el mismo sin convertir; un 1 o un 2
            # sueltos suelen ser parte de la fórmula
            rango = 0 if otro and puesto not in (1.0, 2.0) else 1 if porque else 3 if puesto in (1.0, 2.0) else 2
            hallados.append((rango, len(hallados), pieza.replace(".", ","), nombre, bueno, porque,
                             otro if rango == 0 else None))
    if not hallados:
        return None
    _, _, escrito, nombre, bueno, porque, otro = min(hallados)
    if otro and not porque:
        porque = f" Ese {escrito} es {simbolos.texto(otro)}."
    return (f"Al sustituir has puesto {escrito} donde va {simbolos.texto(nombre)} = "
            f"{f'{bueno:.5g}'.replace('.', ',')}.{porque}", escrito)
