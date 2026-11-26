# SPDX-License-Identifier: MIT
"""CI-16 D5 (§19.1): cómo se lanza ngspice, comprobado con un **proceso real**.

Las pruebas de F7-A (`test_f7a_runtime.py`) sustituyen `subprocess.Popen` por un objeto falso:
fijan los argumentos y `shell=False`, pero ningún proceso llega a existir. Aquí el ejecutable es
un guion de Python que se hace pasar por ngspice y anota lo que recibe (argumentos, directorio
de trabajo, ficheros que ve), así que `NgSpiceBackend` lanza un proceso de verdad.

Qué comprueba:
- **lista blanca de argumentos**: siempre `-b -o output.log input.cir`, también con un netlist
  lleno de metacaracteres de la shell (`; & | $( ) \\` > *`): el netlist va a un fichero, nunca a
  la línea de órdenes, y no se ejecuta nada (no aparece ningún fichero marca);
- **directorio aislado**: el proceso arranca en un directorio nuevo bajo `workspace_base` que
  solo contiene `input.cir` (con el netlist tal cual), distinto en cada ejecución, y que se borra
  al acabar, **también** tras agotar el plazo y tras cancelar;
- **tiempo máximo**: un proceso que no acaba se mata al vencer `timeout_seconds` (estado
  TIMEOUT, el proceso ya no vive) y «cancelar» lo mata antes (estado CANCELLED).

Qué **no** demuestra: el comportamiento del ngspice real (en este entorno no está instalado; lo
cubren las pruebas `external` de F7-A donde lo hay); el `.spiceinit` del directorio personal del
usuario, que ngspice lee por su cuenta (fuera del programa); el entorno (variables) que hereda
el proceso, que no se filtra; Windows (el guion falso necesita un ejecutable con `#!`).
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from academic_core.infrastructure.ngspice import NgSpiceBackend, RuntimeInfo

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="el ngspice falso usa #!")

HOSTIL = ("* prueba ; touch MARCA_PUNTO_Y_COMA & touch MARCA_AMP | touch MARCA_TUBO\n"
          "* $(touch MARCA_SUBORDEN) `touch MARCA_COMILLA` > MARCA_REDIR \\\n"
          "V1 a 0 1\nR1 a 0 1k\n.op\n.end\n")


def _ngspice_falso(tmp_path: Path) -> Path:
    exe = tmp_path / "bin" / "ngspice"
    exe.parent.mkdir()
    exe.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import json, os, sys, time
        deck = open("input.cir", encoding="ascii").read()
        rastro = {{"argv": sys.argv[1:], "cwd": os.getcwd(), "ficheros": sorted(os.listdir(".")),
                   "deck": deck, "pid": os.getpid()}}
        with open(os.environ["RASTRO_NGSPICE"], "a", encoding="utf-8") as f:
            f.write(json.dumps(rastro) + "\\n")
        if "DORMIR" in deck:
            time.sleep(60)
        open("output.log", "w").write("ngspice-47 falso\\n")
        """), encoding="utf-8")
    exe.chmod(0o755)
    return exe


@pytest.fixture()
def motor(tmp_path, monkeypatch):
    exe = _ngspice_falso(tmp_path)
    rastro = tmp_path / "rastro.jsonl"
    monkeypatch.setenv("RASTRO_NGSPICE", str(rastro))
    base = tmp_path / "trabajo"
    base.mkdir()
    b = NgSpiceBackend(str(exe), timeout_seconds=10, workspace_base=base)
    monkeypatch.setattr(b, "validate_runtime", lambda: RuntimeInfo(
        "ngspice", str(exe), "47", "prueba", True, True, "falso", sys.platform, "ahora"))

    def leidos():
        return [json.loads(x) for x in rastro.read_text(encoding="utf-8").splitlines()]

    return b, base, leidos


def _vivo(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:                                   # un zombi ya terminado cuenta como muerto
        estado = Path(f"/proc/{pid}/stat").read_text().split()[2]
    except OSError:
        return False
    return estado != "Z"


def test_los_argumentos_son_siempre_los_mismos_y_no_se_ejecuta_nada(motor, tmp_path):
    b, _base, leidos = motor
    r = b.run(HOSTIL)
    assert r.status == "COMPLETED", r.stderr
    (vista,) = leidos()
    assert vista["argv"] == ["-b", "-o", "output.log", "input.cir"]
    assert vista["deck"] == HOSTIL                         # el netlist llega entero, por fichero
    assert list(tmp_path.rglob("MARCA*")) == []
    assert "ngspice-47 falso" in r.stdout


def test_cada_ejecucion_tiene_su_directorio_y_se_borra(motor):
    b, base, leidos = motor
    b.run(HOSTIL)
    b.run(HOSTIL)
    a, c = leidos()
    for vista in (a, c):
        assert Path(vista["cwd"]).parent == base
        assert vista["ficheros"] == ["input.cir"]
        assert not Path(vista["cwd"]).exists()
    assert a["cwd"] != c["cwd"]
    assert list(base.iterdir()) == []


def test_el_plazo_mata_el_proceso_y_borra_el_directorio(motor):
    b, base, leidos = motor
    b.timeout_seconds = 1.0
    t = time.monotonic()
    r = b.run(HOSTIL.replace(".op", "* DORMIR\n.op"))
    assert r.status == "TIMEOUT"
    assert time.monotonic() - t < 15
    (vista,) = leidos()
    assert not _vivo(vista["pid"])
    assert list(base.iterdir()) == []


def test_cancelar_mata_el_proceso_y_borra_el_directorio(motor):
    b, base, leidos = motor
    hilo = threading.Timer(1.0, b.cancel)
    hilo.start()
    t = time.monotonic()
    r = b.run(HOSTIL.replace(".op", "* DORMIR\n.op"))
    hilo.join()
    assert r.status == "CANCELLED" and r.cancelled
    assert time.monotonic() - t < 8                       # mucho antes del plazo de 10 s
    (vista,) = leidos()
    assert not _vivo(vista["pid"])
    assert list(base.iterdir()) == []
