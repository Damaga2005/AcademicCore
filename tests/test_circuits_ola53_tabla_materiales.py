# SPDX-License-Identifier: MIT
"""Ola 53: la «tabla de materiales editable» de §9 (Varshni opcional) se puede sustituir.

Varshni ya estaba probado contra ``mpmath`` con la tabla de Sze
(``test_circuits_ci9_1_semiconductores.py``). Lo que no tenía prueba era la
otra mitad de la frase del spec: «tabla de materiales **editable**». Aquí se
pasa una tabla propia y el resultado tiene que salir de **sus** constantes.

Oráculo: la fórmula ``n_i = √(NcNv)(T/300)^{3/2} exp(−Eg(T)/2kT)`` con
``Eg(T) = Eg0 − αT²/(T+β)``, escrita con ``math`` (coma flotante), otro
camino que el ``Decimal`` del módulo.
"""

from __future__ import annotations

import dataclasses
import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuits import fisica_semiconductores as F
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

K_EV = 8.617333262e-5


def _ni_cm3(m, t):
    e0, a, b = (float(x) for x in m.varshni)
    eg = e0 - a * t * t / (t + b)
    return math.sqrt(float(m.nc) * float(m.nv)) * (t / 300) ** 1.5 * math.exp(-eg / (2 * K_EV * t))


@pytest.mark.parametrize("t", [250, 300, 400, 500])
def test_una_tabla_propia_manda(t):
    propio = dataclasses.replace(F.MATERIALES["Si"], nombre="SiX",
                                 varshni=(D("1.30"), D("6e-4"), D("500")))
    tabla = {**F.MATERIALES, "SiX": propio}
    r = F.calc_portadores("SiX", f"{t} K", modelo="nc_nv", varshni=True, tabla=tabla)
    assert float(r.valor["ni_cm3"]) == pytest.approx(_ni_cm3(propio, t), rel=1e-6)
    base = F.calc_portadores("Si", f"{t} K", modelo="nc_nv", varshni=True)
    assert r.valor["ni_cm3"] != base.valor["ni_cm3"]          # no usa la de Sze


def test_un_material_que_no_esta_en_la_tabla_se_rehusa():
    with pytest.raises(EntradaInvalida, match="desconocido"):
        F.calc_portadores("SiX", "300 K", tabla={"Si": F.MATERIALES["Si"]})


def test_la_tabla_de_sze_no_cambia_al_pasar_otra():
    antes = dict(F.MATERIALES)
    F.calc_portadores("SiX", "300 K", modelo="nc_nv", tabla={
        "SiX": dataclasses.replace(F.MATERIALES["Si"], nombre="SiX")})
    assert F.MATERIALES == antes
