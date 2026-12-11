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
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.fmt.tabla_csv.contenido_tiene_ser_texto": "el contenido tiene que ser texto",
    "dd.fmt.tabla_csv.demasiado_grande_mas_caracteres": "demasiado grande (más de {max_texto} caracteres)",
    "dd.fmt.tabla_csv.vacio": "vacío",
    "dd.fmt.tabla_csv.cabecera_empieza_fila": "la cabecera empieza por «fila»",
    "dd.fmt.tabla_csv.filas_no_son_2": "{n} filas no son 2^n: da el número de entradas",
    "dd.fmt.tabla_csv.1_entradas": "de 1 a {max_entradas} entradas",
    "dd.fmt.tabla_csv.cabecera_necesita_variables_menos": "la cabecera necesita {n} variables y al menos una salida",
    "dd.fmt.tabla_csv.nombres_columna_repetidos": "nombres de columna repetidos",
    "dd.fmt.tabla_csv.mas_salidas": "más de {max_salidas} salidas",
    "dd.fmt.tabla_csv.hay_filas_tienen_ser": "hay {n} filas y tienen que ser {v}",
    "dd.fmt.tabla_csv.columnas_cabecera_tiene": "{n} columnas y la cabecera tiene {n2}",
    "dd.fmt.tabla_csv.bits_variables_son_0": "los bits de las variables son 0 o 1",
    "dd.fmt.tabla_csv.fila_dice_bits_son": "«fila» dice {v} y los bits son la combinación {m}",
    "dd.fmt.tabla_csv.combinacion_esta_repetida": "la combinación {m} está repetida",
    "dd.fmt.tabla_csv.valor_salida_0_1": "valor de salida {v}: 0, 1 o X",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.fmt.tabla_csv.b.linea": " (línea {linea})",
}
registrar(TEXTOS)

MAX_ENTRADAS = 16
MAX_SALIDAS = 64
MAX_TEXTO = 8_000_000


def _bad(msg: str, linea: int | None = None) -> ValidationError:
    donde = _m("dd.fmt.tabla_csv.b.linea", linea=_v(linea)) if linea is not None else ""
    return _con_detalle(ValidationError(f"INVALID_CSV: {msg}{donde}"), _junto(msg, donde))


def leer_tabla_csv(texto: str, n_entradas: int | None = None) -> TruthTable:
    if not isinstance(texto, str):
        raise _bad(_m("dd.fmt.tabla_csv.contenido_tiene_ser_texto"))
    if len(texto) > MAX_TEXTO:
        raise _bad(_m("dd.fmt.tabla_csv.demasiado_grande_mas_caracteres", max_texto=_v(MAX_TEXTO)))
    lineas = [(k, ln.strip()) for k, ln in enumerate(texto.splitlines(), 1) if ln.strip()]
    if not lineas:
        raise _bad(_m("dd.fmt.tabla_csv.vacio"))
    cab = [c.strip() for c in lineas[0][1].split(",")]
    if not cab or cab[0] != "fila":
        raise _bad(_m("dd.fmt.tabla_csv.cabecera_empieza_fila"), lineas[0][0])
    filas = lineas[1:]
    if n_entradas is None:
        n = len(filas).bit_length() - 1
        if len(filas) != 1 << n:
            raise _bad(_m("dd.fmt.tabla_csv.filas_no_son_2", n=_v(len(filas))))
    else:
        n = n_entradas
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MAX_ENTRADAS:
        raise _bad(_m("dd.fmt.tabla_csv.1_entradas", max_entradas=_v(MAX_ENTRADAS)))
    variables, salidas = cab[1:1 + n], cab[1 + n:]
    if len(variables) != n or not salidas:
        raise _bad(_m("dd.fmt.tabla_csv.cabecera_necesita_variables_menos", n=_v(n)), lineas[0][0])
    if len(set(cab)) != len(cab):
        raise _bad(_m("dd.fmt.tabla_csv.nombres_columna_repetidos"), lineas[0][0])
    if len(salidas) > MAX_SALIDAS:
        raise _bad(_m("dd.fmt.tabla_csv.mas_salidas", max_salidas=_v(MAX_SALIDAS)))
    if len(filas) != 1 << n:
        raise _bad(_m("dd.fmt.tabla_csv.hay_filas_tienen_ser", n=_v(len(filas)), v=_v(1 << n)))
    unos = [0] * len(salidas)
    indif = [0] * len(salidas)
    vistas: set[int] = set()
    for num, ln in filas:
        celdas = [c.strip() for c in ln.split(",")]
        if len(celdas) != len(cab):
            raise _bad(_m("dd.fmt.tabla_csv.columnas_cabecera_tiene", n=_v(len(celdas)), n2=_v(len(cab))), num)
        bits = celdas[1:1 + n]
        if any(b not in ("0", "1") for b in bits):
            raise _bad(_m("dd.fmt.tabla_csv.bits_variables_son_0"), num)
        m = int("".join(bits), 2)
        if celdas[0] != str(m):
            raise _bad(_m("dd.fmt.tabla_csv.fila_dice_bits_son", v=_campo(celdas[0], repr), m=_v(m)), num)
        if m in vistas:
            raise _bad(_m("dd.fmt.tabla_csv.combinacion_esta_repetida", m=_v(m)), num)
        vistas.add(m)
        for j, v in enumerate(celdas[1 + n:]):
            if v == "1":
                unos[j] |= 1 << m
            elif v.upper() == "X":
                indif[j] |= 1 << m
            elif v != "0":
                raise _bad(_m("dd.fmt.tabla_csv.valor_salida_0_1", v=_campo(v, repr)), num)
    try:
        return TruthTable(tuple(variables), tuple(salidas), tuple(unos), tuple(indif))
    except ValidationError as e:
        raise _bad(str(e)) from e


__all__ = ["leer_tabla_csv"]
