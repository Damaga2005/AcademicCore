# SPDX-License-Identifier: MIT
"""CI-15 §18.1: «recuperación tras cierre inesperado», acotada a lo que se puede probar aquí.

Cada edición de la interfaz se escribe en SQLite al momento (`ui/circuits._save_view`) y las
escrituras de esta fase van en transacciones. Lo que se prueba, con **procesos reales** que
mueren sin limpiar nada:

* un proceso que sale con `os._exit` **a mitad de una transacción** no deja filas a medias;
* un proceso que escribe sin parar y muere con **SIGKILL** deja una base íntegra
  (`PRAGMA integrity_check`), con todos los circuitos completos y legibles, y la
  aplicación vuelve a abrirla y trabajar;
* lo que ya estaba confirmado antes del corte sigue ahí.

Límites: es la muerte del **proceso**, no un corte de energía ni un fallo del disco (no se
puede simular aquí el contenido de la caché del sistema operativo); un solo proceso
escritor; Linux.
"""

from __future__ import annotations

import os
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

SRC = str(Path(__file__).resolve().parents[1] / "src")

PREAMBULO = """
import os, sys
os.environ["ACORE_DATA_DIR"] = sys.argv[1]
from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q
app = AcademicApp(Settings.load()); app.settings.ensure_dirs()
e = app.engineering
if e.repo.get_project("P") is None:
    e.create_project("P")
def circuito(n):
    c = Circuit(n)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "out", "2": "0"}))
    return c
"""


def _corre(codigo: str, datos: Path, *args, **kw):
    return subprocess.Popen([sys.executable, "-c", PREAMBULO + codigo, str(datos), *args],
                            env=dict(os.environ, PYTHONPATH=SRC), stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, **kw)


def _abre(datos: Path):
    os.environ["ACORE_DATA_DIR"] = str(datos)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


def test_salir_a_mitad_de_una_transaccion_no_deja_filas_a_medias(tmp_path):
    datos = tmp_path / "d"
    p = _corre("""
e.save_circuit("P", circuito("confirmado"))                  # esto sí queda
cx = e.repo.db.connect()
cx.execute("BEGIN IMMEDIATE")
cx.execute("INSERT INTO circuits(project, name, netlist, notes) VALUES ('P','a-medias','x','')")
cx.execute("INSERT INTO circuit_versions(project,name,version,netlist,timestamp)"
           " VALUES ('P','a-medias',1,'x','t')")
print("listo", flush=True)
os._exit(1)                                                   # sin COMMIT, sin cerrar nada
""", datos)
    salida, err = p.communicate(timeout=60)
    assert b"listo" in salida and p.returncode == 1, err.decode()[-400:]
    app = _abre(datos)
    assert app.engineering.repo.circuits_of("P") == ["confirmado"]
    cx = sqlite3.connect(app.db.path)
    assert cx.execute("SELECT COUNT(*) FROM circuit_versions WHERE name='a-medias'").fetchone()[0] == 0
    assert cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    cx.close()


@pytest.mark.skipif(not hasattr(signal, "SIGKILL"), reason="sin SIGKILL en esta plataforma")
def test_sigkill_en_pleno_bucle_de_escritura_deja_una_base_integra_y_legible(tmp_path):
    datos = tmp_path / "d"
    marca = tmp_path / "escribiendo"
    p = _corre("""
import pathlib, itertools
e.save_circuit("P", circuito("base"))
for i in itertools.count():
    e.save_circuit("P", circuito(f"c{i}"), notes="n" * 200)
    e.snapshot_circuit("P", f"c{i}", "v")
    e.repo.save_project_bloques("P", "[]")
    if i == 5:
        pathlib.Path(sys.argv[2]).write_text("ya")
""", datos, str(marca))
    inicio = time.monotonic()
    while not marca.exists():
        assert p.poll() is None and time.monotonic() - inicio < 60, p.stderr.read().decode()[-400:]
        time.sleep(0.02)
    time.sleep(0.05)                                              # que haya más escritura en curso
    p.send_signal(signal.SIGKILL)
    p.wait(timeout=30)
    assert p.returncode == -signal.SIGKILL
    app = _abre(datos)
    cx = sqlite3.connect(app.db.path)
    assert cx.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    cx.close()
    e = app.engineering
    nombres = e.repo.circuits_of("P")
    assert "base" in nombres and len(nombres) >= 6
    for n in nombres:                                             # cada circuito está completo
        c = e.repo.load_circuit("P", n)
        assert {x.ref for x in c.components} == {"V1", "R1", "R2"}
        assert e.exportar_circuits1("P", n)                      # y se puede volver a sacar
    # una versión sin su circuito (el corte cayó entre las dos escrituras) es recuperable
    huerfanos = e.borrados_recuperables("P")
    for n in huerfanos:
        e.recupera_borrado("P", n)
    assert e.exportar_proyecto("P")
    e.save_circuit("P", e.new_circuit("despues"))                 # y se puede seguir trabajando
    assert "despues" in e.repo.circuits_of("P")
