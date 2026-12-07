# SPDX-License-Identifier: MIT
"""AerospaceLab: banco persistente de ejercicios propios e intentos (migración 033)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.application.aero_exercises import AeroExerciseService
from academic_core.errors import ConfigurationError, ValidationError
from academic_core.infrastructure.aero_exercises import AeroExercisesRepository
from academic_core.infrastructure.database import Database

_GM = "3.986004418E14 m^3/s^2"
_RE = "6378.137 km"
_DATA = {"mu": _GM, "body_radius": _RE, "altitude_1": "400 km", "altitude_2": "1000 km"}


def _svc(tmp_path):
    return AeroExerciseService(AeroExercisesRepository(Database(tmp_path / "aero.db")))


def test_saved_exercise_survives_a_new_service_and_is_solved_by_engine(tmp_path):
    svc = _svc(tmp_path)
    ex = svc.save_own("ana", "mi-hohmann", "Hohmann de 400 a 1000 km: ¿Δv total?", "hohmann",
                      _DATA, "dv_total_m_s", "m/s")
    assert ex.key == "mi-hohmann"
    svc2 = _svc(tmp_path)  # misma base de datos, servicio nuevo: persiste
    assert "mi-hohmann" in svc2.keys("ana")
    assert "mi-hohmann" not in svc2.keys("otro")  # por alumno
    assert "mi-hohmann" not in svc2.keys()
    value, verified, _ = svc2.engine_value("mi-hohmann", "ana")
    assert verified
    # Oráculo float independiente de Hohmann.
    mu, r1, r2 = 3.986004418e14, 6778137.0, 7378137.0
    at = (r1 + r2) / 2
    dv = ((mu / r1) ** .5 * ((r2 / at) ** .5 - 1)) + ((mu / r2) ** .5 * (1 - (r1 / at) ** .5))
    assert abs(float(value) - dv) < 1e-6
    good = svc2.check("mi-hohmann", f"{dv:.1f}", "ana")
    bad = svc2.check("mi-hohmann", f"{dv * 1.05:.1f}", "ana")
    assert good.correct and not bad.correct
    hist = svc2.attempts("ana")
    assert [h["correcta"] for h in hist] == [0, 1]  # más reciente primero
    assert Decimal(hist[1]["valor_motor"]) == value


def test_save_fails_closed(tmp_path):
    svc = _svc(tmp_path)
    with pytest.raises(ValidationError):
        svc.save_own("ana", "Mal Clave", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):  # clave del banco fijo
        svc.save_own("ana", "hohmann-leo-meo", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):
        svc.save_own("ana", "k", "x", "no-existe", _DATA, "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):  # el motor no da esa magnitud
        svc.save_own("ana", "k", "x", "hohmann", _DATA, "no_existe", "m/s")
    with pytest.raises(ValidationError):  # el motor rechaza el enunciado
        svc.save_own("ana", "k", "x", "hohmann", {**_DATA, "altitude_1": "-9000 km"},
                     "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):
        svc.save_own("ana", "k", "", "hohmann", _DATA, "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):
        svc.save_own("", "k", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")
    assert svc.own("ana") == ()  # nada se guardó
    svc.save_own("ana", "k", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")
    with pytest.raises(ValidationError):  # no duplica ni sobrescribe
        svc.save_own("ana", "k", "otro", "hohmann", _DATA, "dv_total_m_s", "m/s")
    assert svc.own("ana")[0].statement == "x"
    assert svc.delete_own("ana", "k") and not svc.delete_own("ana", "k")
    with pytest.raises(ConfigurationError):
        svc.get("k", "ana")


def test_without_repository_only_the_fixed_bank():
    svc = AeroExerciseService()
    assert len(svc.keys("ana")) == 9 and svc.attempts("ana") == []
    with pytest.raises(ConfigurationError):
        svc.save_own("ana", "k", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")


def test_evidence_uses_own_exercise(tmp_path):
    svc = _svc(tmp_path)
    svc.save_own("ana", "k", "x", "hohmann", _DATA, "dv_total_m_s", "m/s")
    value, _, _ = svc.engine_value("k", "ana")
    ev = svc.evidence("k", str(value), student_id="ana", session_id="s", assessment_id="a")
    assert ev.items[0].question_id == "aero-exercise:k" and ev.items[0].is_correct is True
