# SPDX-License-Identifier: MIT
"""Pruebas de la ampliación de Física:
1. Resolución de sistemas 2×2 con dos incógnitas en ``despeje_de_formulas``.
2. Nuevos temas de examen (``pendulo_electrostatico``, ``dos_lentes_iguales``, ``dos_masas_gravitacion``).
3. Encadenamiento asíncrono real de apartados a) -> b) en ``PhysicsBridge``.
4. Integración de ejercicios de Física (``PhysicsDrillBridge``) con Dominio (F10 Mastery).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.physics.despeje_de_formulas import despejar_formulas
from academic_core.domain.circuits.physics.formulas_por_tema import temas


def _claves(ident: str) -> dict[str, str]:
    return {v.letra: v.clave for v in temas()[ident].letras}


def test_sistema_2x2_encuentro_dos_incognitas():
    """Conociendo d = (v1 + v2)*t y x = v1*t, si se dan d=1000 m, x=400 m, v2=30 m/s,
    ninguna fórmula tiene 1 sola incógnita (faltan v1 y t en ambas): el motor 2×2 resuelve v1=20 m/s y t=20 s."""
    c = _claves("encuentro")
    res = despejar_formulas(
        {
            "tema": "encuentro",
            c["d"]: 1000.0,
            c["x"]: 400.0,
            c["v2"]: 30.0,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["v1"]] == pytest.approx(20.0, rel=1e-6)
    assert vals[c["t"]] == pytest.approx(20.0, rel=1e-6)


def test_sistema_2x2_dos_masas_gravitacion():
    """Tema dos_masas_gravitacion: energía potencial, trabajo y punto de equilibrio."""
    c = _claves("dos_masas_gravitacion")
    res = despejar_formulas(
        {
            "tema": "dos_masas_gravitacion",
            c["m1"]: 8.0,
            c["m2"]: 1.0,
            c["r1"]: 0.4,
            c["r2"]: 0.8,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["U1"]] == pytest.approx(-1.33486e-9, rel=1e-3)
    assert vals[c["W"]] == pytest.approx(-6.6743e-10, rel=1e-3)
    assert vals[c["x1"]] == pytest.approx(0.8 * (8**0.5) / (8**0.5 + 1.0), rel=1e-6)


def test_pendulo_electrostatico_directo_e_inverso():
    """Tema pendulo_electrostatico: equilibrio de dos esferas cargadas suspendidas."""
    c = _claves("pendulo_electrostatico")
    res = despejar_formulas(
        {
            "tema": "pendulo_electrostatico",
            c["D"]: 0.02,
            c["L"]: 0.29,
            c["m"]: 5e-5,
            c["th"]: 5.0,
            c["g"]: 9.8,
        },
        Trace(),
    )
    vals = res["valores"]
    assert vals[c["r"]] == pytest.approx(0.30, rel=1e-6)
    assert vals[c["d"]] == pytest.approx(0.052293, rel=1e-3)
    assert vals[c["q"]] == pytest.approx(3.612e-9, rel=1e-2)


def test_physics_bridge_chains_part_results_after_put(tmp_path, monkeypatch):
    """Tras resolver el apartado a) de forma asíncrona (_put), _parts_results[0] se guarda
    y el apartado b) puede encadenar esos resultados."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, physics_desk as P
    from academic_core.config import Settings
    from academic_core.ui import qml_nav, qml_physics

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_physics.PhysicsBridge(nav, None)

    enunciado = (
        "Un coche circula a 20 m/s durante 10 s. "
        "a) Calcula la distancia recorrida. "
        "b) Si luego frena con esa misma distancia hasta parar, calcula el tiempo."
    )
    bridge.detect(enunciado)
    assert len(bridge._parts) == 2
    bridge._solving_part = 0
    solved_a = P.solve("despeje_de_formulas", {"tema": "mru", "velocidad_m_s": 20.0, "tiempo_s": 10.0}, "mru")
    bridge._put(solved_a)

    assert 0 in bridge._parts_results
    assert any("200" in item for item in bridge._parts_results[0])
    bridge._part = 1
    chained = bridge._chained_text(bridge._parts[1].text)
    assert "Datos anteriores:" in chained
    assert "200" in chained


def test_physics_drill_records_attempt_in_mastery(tmp_path, monkeypatch):
    """Los ejercicios de Física hechos dentro del laboratorio suman a Dominio (F10 Mastery) de forma idempotente."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from academic_core.application import AcademicApp, physics_drill
    from academic_core.application.practice import STUDENT_ID
    from academic_core.config import Settings
    from academic_core.ui import qml_drill, qml_nav

    _app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path / "db"))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    nav = qml_nav.Nav(core=core)
    bridge = qml_drill.PhysicsDrillBridge(nav, None)

    drill = physics_drill.make(bridge._topic, bridge._level, 1)
    bridge._found = drill
    bridge._note(drill, "respuesta", True, "")
    obs = core.mastery.repo.observations_of(STUDENT_ID)
    assert len(obs) == 1
    assert float(obs[0]["alpha_delta"]) > 0
    assert float(obs[0]["beta_delta"]) == 0
    assert obs[0]["concept_ref"] == "concept:physics:c:00001"
    assert obs[0]["subject_id"] == "subject:physics"
    assert obs[0]["engine"] == "physics_drill/1"

    # Idempotencia: repetir la misma semilla no duplica observaciones
    bridge._note(drill, "respuesta", True, "")
    assert len(core.mastery.repo.observations_of(STUDENT_ID)) == 1
