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
    for i, pieza in enumerate(partes):
        if not pieza[0].isdigit():
            continue
        puesto = float(pieza)
        for nombre, bueno in datos.items():
            if math.isclose(puesto, abs(bueno), rel_tol=1e-6) or bueno <= 0:
                continue
            valor = evalua(partes[:i] + [f"{bueno:.15g}"] + partes[i + 1:])
            if valor is not None and cuadra(valor):
                escrito = pieza.replace(".", ",")
                return (f"Al sustituir has puesto {escrito} donde va {simbolos.texto(nombre)} = "
                        f"{f'{bueno:.5g}'.replace('.', ',')}.{_porque(puesto, bueno)}", escrito)
    return None
