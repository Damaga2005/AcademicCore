"""CI-R.5: un proyecto guardado antes del renombrado sigue abriendo y resolviendo.

``fixtures/ci_r_previo/academic.sql`` es el volcado (``iterdump``) de la base que
escribió el código de ``064961a`` (último commit con el paquete antiguo):
proyecto, circuito con notas, una versión y un cálculo. Se generó con aquel
código, no con el actual, así que es un dato independiente del renombrado.
"""
import sqlite3
from fractions import Fraction
from pathlib import Path

from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.domain.circuits.circuits.solver import resolver_dc

VOLCADO = Path(__file__).parent / "fixtures" / "ci_r_previo" / "academic.sql"
NETLIST = "* divisor [engcircuit/6.0]\nR1 IN OUT 10kohm\nR2 OUT 0 10kohm\nV1 IN 0 5V\n.end\n"
DIGEST = "55f407e9fe65244d0536ef465f8f3bfa05720b69c6ddc9dbeec363180c8cb80c"


def _app(tmp_path, monkeypatch):
    datos = tmp_path / "data"
    datos.mkdir()
    cx = sqlite3.connect(datos / "academic.db")
    cx.executescript(VOLCADO.read_text(encoding="utf-8"))
    cx.close()
    monkeypatch.setenv("ACORE_DATA_DIR", str(datos))
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def test_abre_el_proyecto_y_su_circuito(tmp_path, monkeypatch):
    e = _app(tmp_path, monkeypatch).engineering
    assert [p.name for p in e.repo.list_projects()] == ["ci_r_previo"]
    assert e.netlist("ci_r_previo", "divisor") == NETLIST
    # ``load_circuit`` no devuelve las notas (antes ni después de CI-R): se leen de la fila.
    cx = e.repo.db.connect()
    fila = cx.execute("SELECT notes FROM circuits WHERE name='divisor'").fetchone()
    cx.close()
    assert fila["notes"] == "nota previa"


def test_resuelve_el_circuito_guardado(tmp_path, monkeypatch):
    e = _app(tmp_path, monkeypatch).engineering
    inf = resolver_dc(e.repo.load_circuit("ci_r_previo", "divisor"))
    # Divisor 10k/10k con 5 V: 5/2 V a mano, sin el motor.
    assert inf.solucion.tensiones["OUT"] == Fraction(5, 2)


def test_versiones_y_calculos_previos(tmp_path, monkeypatch):
    e = _app(tmp_path, monkeypatch).engineering
    assert [v["label"] for v in e.list_versions("ci_r_previo", "divisor")] == ["v1"]
    assert e.compare_version("ci_r_previo", "divisor", 1) == ()
    fila = e.repo.get_calculation(DIGEST)
    assert fila["equation"] == "I = V / R" and fila["value"] == "0.005"
    # El mismo cálculo hoy da el mismo digest: el renombrado no lo ha cambiado.
    r = e.calculate({"V": "5 V", "R": "1 kohm"}, "I = V / R")
    assert r.digest == DIGEST
