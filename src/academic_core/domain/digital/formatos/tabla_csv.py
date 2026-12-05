# SPDX-License-Identifier: MIT
"""Tabla de verdad en CSV: la inversa de ``TruthTable.to_csv``.

Formato (el que escribe ``to_csv``): separador coma, cabecera ``fila,<variables>,<salidas>``
y una fila por combinación con los bits de las variables (0/1) y el valor de cada salida
(``0``, ``1`` o ``X`` = indiferente). Como la cabecera no dice dónde acaban las variables,
se pasa ``n_entradas``; si no se da, se toma el número de filas (tiene que ser potencia de
dos, 2^n) para deducirlo.

Comprobaciones (falla cerrado): las 2^n combinaciones están todas, una vez cada una, y la
columna ``fila`` coincide con la combinación (variable de la izquierda = bit más
significativo, como ``TruthTable``); los nombres son válidos y no se repiten. El orden de las
filas puede ser cualquiera (``to_csv`` en orden Gray también se lee).
"""

from __future__ import annotations

from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.errors import ValidationError

MAX_ENTRADAS = 16
MAX_SALIDAS = 64
MAX_TEXTO = 8_000_000


def _bad(msg: str, linea: int | None = None) -> ValidationError:
    donde = f" (línea {linea})" if linea is not None else ""
    return ValidationError(f"INVALID_CSV: {msg}{donde}")


def leer_tabla_csv(texto: str, n_entradas: int | None = None) -> TruthTable:
    if not isinstance(texto, str):
        raise _bad("el contenido tiene que ser texto")
    if len(texto) > MAX_TEXTO:
        raise _bad(f"demasiado grande (más de {MAX_TEXTO} caracteres)")
    lineas = [(k, ln.strip()) for k, ln in enumerate(texto.splitlines(), 1) if ln.strip()]
    if not lineas:
        raise _bad("vacío")
    cab = [c.strip() for c in lineas[0][1].split(",")]
    if not cab or cab[0] != "fila":
        raise _bad("la cabecera empieza por «fila»", lineas[0][0])
    filas = lineas[1:]
    if n_entradas is None:
        n = len(filas).bit_length() - 1
        if len(filas) != 1 << n:
            raise _bad(f"{len(filas)} filas no son 2^n: da el número de entradas")
    else:
        n = n_entradas
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_ENTRADAS:
        raise _bad(f"de 1 a {MAX_ENTRADAS} entradas")
    variables, salidas = cab[1:1 + n], cab[1 + n:]
    if len(variables) != n or not salidas:
        raise _bad(f"la cabecera necesita {n} variables y al menos una salida", lineas[0][0])
    if len(set(cab)) != len(cab):
        raise _bad("nombres de columna repetidos", lineas[0][0])
    if len(salidas) > MAX_SALIDAS:
        raise _bad(f"más de {MAX_SALIDAS} salidas")
    if len(filas) != 1 << n:
        raise _bad(f"hay {len(filas)} filas y tienen que ser {1 << n}")
    unos = [0] * len(salidas)
    indif = [0] * len(salidas)
    vistas: set[int] = set()
    for num, ln in filas:
        celdas = [c.strip() for c in ln.split(",")]
        if len(celdas) != len(cab):
            raise _bad(f"{len(celdas)} columnas y la cabecera tiene {len(cab)}", num)
        bits = celdas[1:1 + n]
        if any(b not in ("0", "1") for b in bits):
            raise _bad("los bits de las variables son 0 o 1", num)
        m = int("".join(bits), 2)
        if celdas[0] != str(m):
            raise _bad(f"«fila» dice {celdas[0]!r} y los bits son la combinación {m}", num)
        if m in vistas:
            raise _bad(f"la combinación {m} está repetida", num)
        vistas.add(m)
        for j, v in enumerate(celdas[1 + n:]):
            if v == "1":
                unos[j] |= 1 << m
            elif v.upper() == "X":
                indif[j] |= 1 << m
            elif v != "0":
                raise _bad(f"valor de salida {v!r}: 0, 1 o X", num)
    try:
        return TruthTable(tuple(variables), tuple(salidas), tuple(unos), tuple(indif))
    except ValidationError as e:
        raise _bad(str(e)) from e


__all__ = ["leer_tabla_csv"]
