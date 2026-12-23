# SPDX-License-Identifier: MIT
"""Desintegración en dos cuerpos en reposo: conservación, dominio, dibujo y paso a paso."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import calculadoras, esquemas
from academic_core.domain.circuits.physics.correccion_guiada import guiar
from academic_core.errors import ValidationError

_OP = "decaimiento_cascada_tres_cuerpos"


def _calcular(M, m1, m2):
    entrada = {"masa_padre_MeV": M, "masa_producto1_MeV": m1, "masa_producto2_MeV": m2}
    return calculadoras.calcular({"operacion": _OP, "entrada": entrada})


@pytest.mark.parametrize("M,m1,m2", [(139.6, 105.7, 0.0), (135.0, 0.0, 0.0), (497.6, 139.6, 139.6),
                                     (1189.4, 939.6, 139.6)])
def test_conserva_energia_y_momento(M, m1, m2):
    r = _calcular(M, m1, m2)
    v = r.valores
    p = v["momento_MeV_c"]
    assert math.hypot(p, m1) + math.hypot(p, m2) == pytest.approx(M, rel=1e-12)
    assert v["energia_cinetica_producto1_MeV"] + v["energia_cinetica_producto2_MeV"] == pytest.approx(v["Q_MeV"])
    assert r.sello.verdict == "verificado"


@pytest.mark.parametrize("M,m1,m2", [(100.0, 105.7, 0.0), (139.6, -1.0, 0.0), (0.0, 0.0, 0.0), (2.0, 1.0, 1.0)])
def test_rechaza_lo_imposible(M, m1, m2):
    with pytest.raises(ValidationError):
        _calcular(M, m1, m2)


def test_dibujo_y_paso_a_paso():
    r = _calcular(139.6, 105.7, 0.0)
    dibujo = esquemas.esquema(r)
    assert dibujo is not None and "dos cuerpos" in dibujo.titulo
    guia = guiar(_OP, dict(r.entrada), "Q = 33,9 MeV")
    assert any(p.estado == "bien" for p in guia.pasos)
