# SPDX-License-Identifier: MIT
"""Cada operación tiene un área de las 36 o consta como fuera; ninguna área queda vacía."""

from academic_core.domain.circuits.physics import areas
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES


def test_las_36_areas_tienen_operaciones():
    usadas = {areas.area_de_operacion(op) for op in OPERACIONES}
    assert len(areas.AREAS) == 36
    assert usadas == set(areas.AREAS) | {areas.FUERA}


def test_fuera_solo_queda_experimentacion_computo_fabricacion_y_fotonica():
    fuera = sorted(op for op in OPERACIONES if areas.area_de_operacion(op) == areas.FUERA)
    assert len(fuera) == 10 and "propagacion_errores" in fuera and "fibra_optica_parametros" in fuera
