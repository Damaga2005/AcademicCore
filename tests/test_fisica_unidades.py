# SPDX-License-Identifier: MIT
"""Unidades de FISICA_LAB: prefijos SI completos y magnitudes ampliadas.

Cubre las incorporaciones de 2026-12-13 sobre el adaptador de
unidades.py (prefijos Q/R/Y/Z/E/P/h/da/d/a/z/y/r/q, tesla/weber,
candela/lumen/lux, Fahrenheit afine, dia, tonelada/libra, torr/psi,
erg/kWh/BTU, hp/CV, Ah/mAh/carga elemental, grad, ha/L/gal e imperiales).
Sin prefijo/unidad aqui, parse_unidad debe seguir devolviendo None.
Origen: auditoria de cobertura SI sobre el adaptador (seccion 9.177).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.unidades import a_si, convertir, parse_unidad

_LENGTH = (0, 1, 0, 0, 0, 0, 0)
_MASS = (1, 0, 0, 0, 0, 0, 0)
_TIME = (0, 0, 1, 0, 0, 0, 0)
_TEMP = (0, 0, 0, 0, 1, 0, 0)
_CHARGE = (0, 0, 1, 1, 0, 0, 0)
_TESLA = (1, 0, -2, -1, 0, 0, 0)
_WEBER = (1, 2, -2, -1, 0, 0, 0)
_LUM = (0, 0, 0, 0, 0, 0, 1)
_LUX = (0, -2, 0, 0, 0, 0, 1)
_ENERGY = (1, 2, -2, 0, 0, 0, 0)
_PRESSURE = (1, -1, -2, 0, 0, 0, 0)
_AREA = (0, 2, 0, 0, 0, 0, 0)
_VOL = (0, 3, 0, 0, 0, 0, 0)


def test_prefijos_si_completos():
    casos = {"Qm": 1e30, "Rm": 1e27, "Ym": 1e24, "Zm": 1e21, "Em": 1e18, "Pm": 1e15,
             "Tm": 1e12, "Gm": 1e9, "Mm": 1e6, "km": 1e3, "hm": 1e2, "dam": 10.0,
             "dm": 0.1, "cm": 0.01, "mm": 1e-3, "um": 1e-6, "nm": 1e-9, "pm": 1e-12,
             "fm": 1e-15, "am": 1e-18, "zm": 1e-21, "ym": 1e-24, "rm": 1e-27, "qm": 1e-30}
    for token, factor in casos.items():
        info = parse_unidad(token)
        assert info is not None, token
        assert info[0] == _LENGTH, token
        assert info[1] == pytest.approx(factor, rel=1e-12), token


def test_desambiguaciones_da_dalton_y_mayusculas():
    assert parse_unidad("Da") == (_MASS, pytest.approx(1.66053906660e-27, rel=1e-9))
    assert parse_unidad("dam") == (_LENGTH, pytest.approx(10.0, rel=1e-12))
    assert parse_unidad("T") == (_TESLA, 1.0)
    assert parse_unidad("t") == (_MASS, 1000.0)
    assert parse_unidad("mT") == (_TESLA, 1e-3)
    assert parse_unidad("Mt") == (_TESLA, 1e6)


def test_magnitudes_ampliadas_parsean():
    assert parse_unidad("cd") == (_LUM, 1.0)
    assert parse_unidad("lm") == (_LUM, 1.0)
    assert parse_unidad("lx") == (_LUX, 1.0)
    assert parse_unidad("Wb") == (_WEBER, 1.0)
    assert parse_unidad("d") == (_TIME, 86400.0)
    assert parse_unidad("in") == (_LENGTH, 0.0254)
    assert parse_unidad("mi") == (_LENGTH, 1609.344)
    assert parse_unidad("lb") == (_MASS, pytest.approx(0.45359237))
    assert parse_unidad("ha") == (_AREA, 1e4)
    assert parse_unidad("L") == (_VOL, 1e-3)


def test_conversiones_ampliadas():
    assert convertir(1, "in", "cm") == pytest.approx(2.54, rel=1e-12)
    assert convertir(1, "mi", "km") == pytest.approx(1.609344, rel=1e-12)
    assert convertir(1, "lb", "kg") == pytest.approx(0.45359237, rel=1e-12)
    assert convertir(760, "torr", "Pa") == pytest.approx(101325.0, rel=1e-12)
    assert convertir(1, "erg", "J") == pytest.approx(1e-7, rel=1e-12)
    assert convertir(1, "kWh", "J") == pytest.approx(3.6e6, rel=1e-12)
    assert convertir(1, "hp", "W") == pytest.approx(745.6998715822702, rel=1e-12)
    assert convertir(1, "Ah", "C") == pytest.approx(3600.0, rel=1e-12)
    assert convertir(2, "e", "C") == pytest.approx(2 * 1.602176634e-19, rel=1e-12)
    assert convertir(1, "T", "mT") == pytest.approx(1000.0, rel=1e-12)
    assert convertir(1, "lx", "lm/m^2") == pytest.approx(1.0, rel=1e-12)
    assert convertir(1, "gal", "L") == pytest.approx(3.785411784, rel=1e-12)


def test_fahrenheit_afine_y_celsius_en_palabra():
    assert convertir(32, "\u00b0F", "K") == pytest.approx(273.15, rel=1e-12)
    assert a_si(212, "\u00b0F") == pytest.approx(373.15, rel=1e-12)
    assert convertir(100, "celsius", "K") == pytest.approx(373.15, rel=1e-12)
    assert convertir(0, "\u00b0C", "\u00b0F") == pytest.approx(32.0, rel=1e-12)


def test_sin_inventar_unidades_inexistentes():
    assert parse_unidad("yr") is None
    assert parse_unidad("blorp") is None
    assert convertir(1, "m", "s") is None


def test_unidades_derivadas_con_nombre_si():
    assert parse_unidad("sr") == ((0, 0, 0, 0, 0, 0, 0), 1.0)
    assert parse_unidad("Bq") == ((0, 0, -1, 0, 0, 0, 0), 1.0)
    assert parse_unidad("Gy") == ((0, 2, -2, 0, 0, 0, 0), 1.0)
    assert parse_unidad("Sv") == parse_unidad("Gy")
    assert parse_unidad("kat") == ((0, 0, -1, 0, 0, 1, 0), 1.0)
    assert parse_unidad("arcmin") == ((0, 0, 0, 0, 0, 0, 0), pytest.approx(math.pi / 10800.0))
    assert parse_unidad("arcsec") == ((0, 0, 0, 0, 0, 0, 0), pytest.approx(math.pi / 648000.0))
