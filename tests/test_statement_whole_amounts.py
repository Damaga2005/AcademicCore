# SPDX-License-Identifier: MIT
"""«2 horas y media» es una sola cantidad: Física leía 2 horas, y de «1:30 h», 30 horas."""

import pytest

from academic_core.application import physics_desk, physics_detect
from academic_core.application.statement_text import whole_amounts


@pytest.mark.parametrize("said, whole", [
    ("2 horas y media", "2,5 horas"), ("hora y media", "1,5 hora"), ("dos horas y cuarto", "2,25 horas"), ("un cuarto de hora", "15 min"), ("tres cuartos de hora", "45 min"),
    ("3 min 26 s", "206 s"), ("1 h 20 min", "80 min"), ("1 h 20 min 5 s", "4805 s"), ("1:30 h", "90 min"), ("3:26 min", "206 s"), ("2 kilos y medio", "2,5 kilos"),
])
def test_one_amount(said, whole):
    assert whole_amounts(said) == whole


@pytest.mark.parametrize("said", ["sale a las 10:30 h", "a los 5 s y 10 s", "2 h y 90 min", "30 m/s y medio", "5 min y 30 s/m", "un cuarto de los alumnos"])
def test_two_amounts_or_none(said):
    assert whole_amounts(said) == said


@pytest.mark.parametrize("time, metres", [("2 horas y media", 225000), ("hora y media", 135000), ("1:30 h", 135000), ("tres cuartos de hora", 67500), ("2 min y 15 s", 3375), ("2 minutos y medio", 3750)])
def test_a_trip(time, metres):
    r = physics_detect.detect(f"Un coche va a 90 km/h. ¿Qué distancia recorre en {time}?")[0]
    assert not r.missing and not r.spare
    assert physics_desk.solve(r.op, r.entry, r.case).rows[0].value == pytest.approx(metres)


@pytest.mark.parametrize("text", ["Volumen de una esfera de 3 cm de radio", "La superficie de una esfera de 2 m de radio"])
def test_the_volume_of_a_sphere_is_not_its_capacitance(text):
    assert not any(r.op == "capacitat_geometries_fonamentals" for r in physics_detect.detect(text))
