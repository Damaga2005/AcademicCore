# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: adaptador al motor comun de unidades (CORE-002, §9.3.3).

Las dimensiones y factores de los tokens simples salen del motor comun
``domain/circuits/units.py`` (`parse_unit`); este modulo solo anade el
parseo de cadenas compuestas de aula (``m/s``, ``kg/m3``, ``rad/s2``...)
y los tokens escolares que el motor no registra (``eV``, ``MeV``,
``cal``, ``atm``, ``bar``, ``kPa``, ``rpm``, ``rev``, ``deg``/grados,
``%``, ``mol``, ``min`` y la hora ``h`` — el motor reserva ``h``/``H``
para el henry, aqui ``h`` minuscula es hora y ``H`` sigue siendo henry).
"""

from __future__ import annotations

import math
import re

from academic_core.domain.circuits.units import parse_unit

_ADIM = (0, 0, 0, 0, 0, 0, 0)
_TIME = (0, 0, 1, 0, 0, 0, 0)
_ENERGY = (1, 2, -2, 0, 0, 0, 0)
_PRESSURE = (1, -1, -2, 0, 0, 0, 0)
_FREQ = (0, 0, -1, 0, 0, 0, 0)
_AMOUNT = (0, 0, 0, 0, 0, 1, 0)
_TEMP = (0, 0, 0, 0, 1, 0, 0)
_OHM = (1, 2, -3, -2, 0, 0, 0)

_ESPECIALES: dict[str, tuple[tuple[int, ...], float]] = {
    "ev": (_ENERGY, 1.602176634e-19),
    "mev": (_ENERGY, 1.602176634e-13),
    "cal": (_ENERGY, 4.184),
    "atm": (_PRESSURE, 101325.0),
    "bar": (_PRESSURE, 1e5),
    "kpa": (_PRESSURE, 1000.0),
    "mpa": (_PRESSURE, 1e6),
    "pa": (_PRESSURE, 1.0),
    "rpm": (_FREQ, 2.0 * math.pi / 60.0),
    "rev": (_ADIM, 1.0),
    "deg": (_ADIM, math.pi / 180.0),
    "grados": (_ADIM, math.pi / 180.0),
    "grado": (_ADIM, math.pi / 180.0),
    "%": (_ADIM, 0.01),
    "mol": (_AMOUNT, 1.0),
    "min": (_TIME, 60.0),
    "ohm": (_OHM, 1.0),
    "ω": (_OHM, 1.0),
    "k": (_TEMP, 1.0),
    "°c": (_TEMP, 1.0),
}
_PREFIJOS = {"k": 1e3, "M": 1e6, "m": 1e-3, "c": 0.01, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "G": 1e9}
_BASES_MAGNITUD = ("kg", "m", "s", "A", "K", "mol", "cd")


def _info_token(token: str) -> tuple[tuple[int, ...], float] | None:
    if token == "h":  # hora escolar; el motor reserva h/H para el henry
        return _TIME, 3600.0
    try:
        unidad_motor = parse_unit(token)
        return tuple(unidad_motor.dimension), float(unidad_motor.factor)
    except Exception:
        pass
    clave = token.lower()
    if clave in _ESPECIALES:
        return _ESPECIALES[clave]
    if len(token) >= 2 and token[0] in _PREFIJOS:
        resto = _info_token(token[1:])
        if resto is not None:
            return resto[0], _PREFIJOS[token[0]] * resto[1]
    return None


def parse_unidad(unidad: str) -> tuple[tuple[int, ...], float] | None:
    """(dimension, factor a SI) de una cadena de unidad, o None si no se reconoce."""
    if not unidad:
        return None
    texto = unidad.strip().replace("**", "^").replace(" ", "*")
    partes = re.findall(r"[A-Za-zµμΩω%°]+(?:\^-?\d+)?|[/\*]", texto)
    if not partes:
        return None
    dim = [0] * 7
    factor = 1.0
    signo = 1
    for parte in partes:
        if parte == "/":
            signo = -1
            continue
        if parte == "*":
            signo = 1
            continue
        if "^" in parte:
            base, exp_txt = parte.split("^", 1)
            try:
                exp = int(exp_txt)
            except ValueError:
                return None
        else:
            base, exp = parte, 1
        info = _info_token(base)
        if info is None:
            return None
        dim_tok, factor_tok = info
        potencia = signo * exp
        for i in range(7):
            dim[i] += dim_tok[i] * potencia
        factor *= factor_tok ** potencia
    return tuple(dim), factor


def convertir(valor: float, unidad_origen: str, unidad_destino: str) -> float | None:
    """Convierte entre unidades de la misma dimension; None si no comparables."""
    if not unidad_origen or not unidad_destino:
        return None
    info_o = parse_unidad(unidad_origen)
    info_d = parse_unidad(unidad_destino)
    if info_o is None or info_d is None or info_o[0] != info_d[0]:
        return None
    uo = unidad_origen.strip().lower()
    ud = unidad_destino.strip().lower()
    if uo in ("°c", "celsius") and ud in ("k", "kelvin"):
        return valor + 273.15
    if ud in ("°c", "celsius") and uo in ("k", "kelvin"):
        return valor - 273.15
    return valor * info_o[1] / info_d[1]


def unidad_esperada_de_clave(clave: str) -> str | None:
    """Unidad indicada por el sufijo de una clave de entrada (_nm, _rad_s...), o None."""
    partes = clave.lower().split("_")
    if len(partes) < 2:
        return None
    compuesta = partes[-2] + "/" + partes[-1]
    if parse_unidad(compuesta) is not None:
        return compuesta
    sufijo = partes[-1]
    if parse_unidad(sufijo) is not None:
        return sufijo
    return None


def unidad_base_de_dimension(dim: tuple[int, ...]) -> str:
    num: list[str] = []
    den: list[str] = []
    for simbolo, exp in zip(_BASES_MAGNITUD, dim):
        if exp > 0:
            num.append(simbolo if exp == 1 else f"{simbolo}^{exp}")
        elif exp < 0:
            den.append(simbolo if exp == -1 else f"{simbolo}^{-exp}")
    cabeza = "·".join(num) if num else "1"
    if den:
        return cabeza + "/" + "·".join(den)
    return cabeza


def a_si(valor: float, unidad: str) -> float | None:
    """Valor en unidades base SI (temperatura: kelvin), o None si no se reconoce."""
    info = parse_unidad(unidad)
    if info is None:
        return None
    if unidad.strip().lower() in ("°c", "celsius"):
        return valor + 273.15
    return valor * info[1]