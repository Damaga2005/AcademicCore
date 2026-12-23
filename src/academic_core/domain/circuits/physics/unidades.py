# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: adaptador al motor comun de unidades (CORE-002, §9.3.3).

Las dimensiones y factores de los tokens simples salen del motor comun
``domain/circuits/units.py`` (`parse_unit`); este modulo solo anade el
parseo de cadenas compuestas de aula (``m/s``, ``kg/m3``, ``rad/s2``...)
y los tokens escolares que el motor no registra (``eV``, ``MeV``,
``cal``, ``atm``, ``bar``, ``kPa``, ``rpm``, ``rev``, ``deg``/grados,
``%``, ``mol``, ``min``, ``d``, imperiales (``in``/``ft``/``yd``/``mi``), ``cd``/``lm``/``lx``, ``T``/``Wb``, ``torr``/``psi``, ``hp``/``CV``, ``Ah``/``mAh``, ``grad``, ``ha``/``L``/``gal``, ``°F`` afine (como ``°C``) y la hora ``h`` — el motor reserva ``h``/``H``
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
_LENGTH = (0, 1, 0, 0, 0, 0, 0)
_MASS = (1, 0, 0, 0, 0, 0, 0)
_CHARGE = (0, 0, 1, 1, 0, 0, 0)
_TESLA = (1, 0, -2, -1, 0, 0, 0)
_WEBER = (1, 2, -2, -1, 0, 0, 0)
_LUM = (0, 0, 0, 0, 0, 0, 1)
_LUX = (0, -2, 0, 0, 0, 0, 1)
_AREA = (0, 2, 0, 0, 0, 0, 0)
_VOL = (0, 3, 0, 0, 0, 0, 0)
_POWER = (1, 2, -3, 0, 0, 0, 0)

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
    "in": (_LENGTH, 0.0254), "ft": (_LENGTH, 0.3048), "yd": (_LENGTH, 0.9144),
    "mi": (_LENGTH, 1609.344), "au": (_LENGTH, 149597870700.0),
    "ly": (_LENGTH, 9460730472580800.0), "angstrom": (_LENGTH, 1e-10), "å": (_LENGTH, 1e-10),
    "lb": (_MASS, 453.59237), "oz": (_MASS, 28.349523125),
    "da": (_MASS, 1.66053906660e-24),  # Da dalton (exacto via 12C: valor CODATA redondeado)
    "d": (_TIME, 86400.0),
    "cd": (_LUM, 1.0), "lm": (_LUM, 1.0), "lx": (_LUX, 1.0),
    "wb": (_WEBER, 1.0), "gauss": (_TESLA, 1e-4),
    "torr": (_PRESSURE, 101325.0 / 760.0), "mmhg": (_PRESSURE, 101325.0 / 760.0),
    "psi": (_PRESSURE, 0.45359237 * 9.80665 / 0.0254 ** 2),
    "erg": (_ENERGY, 1e-7), "kwh": (_ENERGY, 3.6e6), "btu": (_ENERGY, 1055.05585262),
    "hp": (_POWER, 550 * 0.45359237 * 9.80665 * 0.3048), "cv": (_POWER, 735.49875),
    "ah": (_CHARGE, 3600.0), "mah": (_CHARGE, 3.6), "e": (_CHARGE, 1.602176634e-19),
    "grad": (_ADIM, math.pi / 200.0), "gon": (_ADIM, math.pi / 200.0),
    "ha": (_AREA, 1e4), "l": (_VOL, 1e-3), "gal": (_VOL, 0.003785411784),
    "celsius": (_TEMP, 1.0), "fahrenheit": (_TEMP, 1.0), "°f": (_TEMP, 1.0),
    "sr": (_ADIM, 1.0), "bq": (_FREQ, 1.0),
    "gy": ((0, 2, -2, 0, 0, 0, 0), 1.0), "sv": ((0, 2, -2, 0, 0, 0, 0), 1.0),
    "kat": ((0, 0, -1, 0, 0, 1, 0), 1.0),
    "arcmin": (_ADIM, math.pi / 10800.0), "arcsec": (_ADIM, math.pi / 648000.0),
}
_PREFIJOS = {"k": 1e3, "M": 1e6, "m": 1e-3, "c": 0.01, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "G": 1e9,
             "h": 1e2, "d": 1e-1, "a": 1e-18, "z": 1e-21, "y": 1e-24, "r": 1e-27, "q": 1e-30,
             "P": 1e15, "E": 1e18, "Z": 1e21, "Y": 1e24, "R": 1e27, "Q": 1e30}
_BASES_MAGNITUD = ("kg", "m", "s", "A", "K", "mol", "cd")


def _info_token(token: str) -> tuple[tuple[int, ...], float] | None:
    if token == "h":  # hora escolar; el motor reserva h/H para el henry
        return _TIME, 3600.0
    if token == "T":  # tesla (la t minuscula es tonelada, abajo)
        return _TESLA, 1.0
    if token == "t":  # tonelada (el motor no la registra)
        return _MASS, 1000000.0
    if token in ("mT", "mt"):  # militesla
        return _TESLA, 1e-3
    if token == "Mt":  # megatesla
        return _TESLA, 1e6
    try:
        unidad_motor = parse_unit(token)
        return tuple(unidad_motor.dimension), float(unidad_motor.factor)
    except Exception:
        pass
    clave = token.lower()
    if clave in _ESPECIALES:
        return _ESPECIALES[clave]
    if len(token) > 2 and token.startswith("da"):  # deca (Da solo es dalton, en _ESPECIALES)
        resto_da = _info_token(token[2:])
        if resto_da is not None:
            return resto_da[0], 10.0 * resto_da[1]
    if len(token) >= 2 and token[0] in _PREFIJOS:
        resto = _info_token(token[1:])
        if resto is not None:
            return resto[0], _PREFIJOS[token[0]] * resto[1]
    return None


def parse_unidad(unidad: str) -> tuple[tuple[int, ...], float] | None:
    """(dimension, factor a SI) de una cadena de unidad, o None si no se reconoce."""
    if not unidad:
        return None
    texto = unidad.strip().replace("**", "^").replace(" ", "*").replace("²", "^2").replace("³", "^3")
    # el exponente puede ir sin «^» (m2, cm3, s2): si no se lee, «g/cm3» se tomaba como g/cm
    partes = re.findall(r"[A-Za-zµμΩωÅå%°]+(?:\^?-?\d+)?|[/\*]", texto)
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
        base, exp_txt = re.fullmatch(r"(.+?)\^?(-?\d+)?", parte).groups()
        exp = int(exp_txt) if exp_txt else 1
        info = _info_token(base)
        if info is None:
            return None
        dim_tok, factor_tok = info
        if dim_tok == _MASS:
            factor_tok /= 1000.0  # el motor de unidades cuenta la masa en gramos; aquí la base SI es el kg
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
    if uo in ("°f", "fahrenheit") and ud in ("k", "kelvin"):
        return (valor - 32.0) * 5.0 / 9.0 + 273.15
    if ud in ("°f", "fahrenheit") and uo in ("k", "kelvin"):
        return (valor - 273.15) * 9.0 / 5.0 + 32.0
    if uo in ("°f", "fahrenheit") and ud in ("°c", "celsius"):
        return (valor - 32.0) * 5.0 / 9.0
    if ud in ("°f", "fahrenheit") and uo in ("°c", "celsius"):
        return valor * 9.0 / 5.0 + 32.0
    return valor * info_o[1] / info_d[1]


#: trozos que, delante de otra unidad, son casi siempre numerador («velocidad_m_s»): no se admite
#: ignorarlos. El resto son nombres de símbolo («particula_F_N», «f_MHz», «altura_H_m»)
_NUMERADORES = frozenset({"m", "km", "cm", "mm", "kg", "g", "J", "kJ", "mJ", "N", "V", "A", "C", "W", "mW",
                          "S", "Pa", "rad", "rev", "mol"})


def unidades_posibles_de_clave(clave: str) -> list[str]:
    """Unidades que puede declarar el sufijo de ``clave``, de la más a la menos probable."""
    partes = clave.split("_")
    if len(partes) < 2:
        return []
    # primero tal como está escrito (T tesla, H henrio, MHz); en minúsculas solo si así no existe
    for trozos in (partes, [p.lower() for p in partes]):
        previo, ultimo = trozos[-2], trozos[-1]
        compuesta = parse_unidad(previo + "/" + ultimo) is not None
        suelta = parse_unidad(ultimo) is not None
        salida = [previo + "/" + ultimo, previo + "*" + ultimo] if compuesta else []
        if suelta and not (compuesta and previo in _NUMERADORES):
            salida.append(ultimo)
        if salida:
            return salida
    return []


def unidad_esperada_de_clave(clave: str) -> str | None:
    """Unidad indicada por el sufijo de una clave de entrada (_nm, _rad_s...), o None."""
    posibles = unidades_posibles_de_clave(clave)
    return posibles[0] if posibles else None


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
    if unidad.strip().lower() in ("°f", "fahrenheit"):
        return (valor - 32.0) * 5.0 / 9.0 + 273.15
    if unidad.strip().lower() in ("°c", "celsius"):
        return valor + 273.15
    return valor * info[1]