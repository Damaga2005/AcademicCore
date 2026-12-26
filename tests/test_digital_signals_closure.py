# SPDX-License-Identifier: MIT
"""Pruebas de cierre para Lógica digital (DG-10 lazos con paso CMOS) y Señales (exercise_service + síntesis de Fourier)."""

from __future__ import annotations

import pytest

from academic_core.application import cmos_circuit as C
from academic_core.application import fourier_study as F
from academic_core.application.exercise_service import ExerciseService
from academic_core.domain.digital import redes_cmos as R
from academic_core.errors import ValidationError


# --- Lógica digital: DG-10 (lazos con transistores de paso) ---------------------------------

def test_dg10_transmission_gate_ring_oscillates_when_enabled_and_stops_when_open():
    written = C.read("a = TG(V3, EN)\nV1 = a'\nV2 = V1'\nV3 = V2' [C=50f]")
    d = R.Datos(cargas=written.loads)
    osc_on = R.oscila(written.circuit, d, {"EN": 1})
    assert osc_on is not None
    assert osc_on.periodo > 0
    assert len(osc_on.cambios) >= 4
    # Con EN = 0 la puerta de transmisión queda flotante y abre el lazo: no oscila
    assert R.oscila(written.circuit, d, {"EN": 0}) is None


def test_dg10_degraded_nmos_pass_loop_fails_closed():
    written = C.read("a = PASO(V3, EN)\nV1 = a'\nV2 = V1'\nV3 = V2' [C=50f]")
    d = R.Datos(cargas=written.loads)
    # Un NMOS de paso degrada el nivel alto (alto_bajo): debe fallar cerrado (None)
    assert R.oscila(written.circuit, d, {"EN": 1}) is None


# --- Señales: integración en ExerciseService ------------------------------------------------

def test_exercise_service_signals_generation_and_grading():
    svc = ExerciseService(engineering=None)
    fams = svc.signals_families()
    assert len(fams) == 10
    ex = svc.generate_signals_exercise("SS-1", seed=42, level=1)
    assert ex.family == "SS-1"
    report = svc.grade_signals_exercise(ex, ex.expected_answer)
    assert report.passed and report.score == pytest.approx(1.0)
    with pytest.raises(ValidationError):
        svc.generate_signals_exercise("NO_EXISTE", seed=1)


# --- Señales: síntesis de Fourier desde coeficientes ----------------------------------------

def test_fourier_synthesis_parseval_and_validation():
    res = F.synthesize_series("0: 0,5; 1: 0,6366∠-90°; 3: 0,2122∠-90°; 5: 0,1273∠-90°", "10", "ms")
    assert res["ready"] is True and res["error"] == ""
    assert res["check"]["ok"] is True
    assert len(res["x"]) == len(res["y"]) == 400
    assert res["count"] == 7  # k = 0, ±1, ±3, ±5 por simetría hermítica

    # Entradas inválidas
    assert F.synthesize_series("", "10", "ms")["ready"] is False
    assert F.synthesize_series("sin_dos_puntos", "10", "ms")["ready"] is False
    assert F.synthesize_series("500: 1", "10", "ms")["ready"] is False
    assert F.synthesize_series("0: 1", "10", "badunit")["ready"] is False
