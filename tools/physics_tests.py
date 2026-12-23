"""Pruebas de Física (con arquitectura y LaTeX), en paralelo y sin recorrer el repositorio por cada fichero.

Uso: ``python tools/physics_tests.py [argumentos de pytest]``; por ejemplo ``-k esquemas`` o ``-x``.

Pasarle a pytest decenas de ficheros sueltos le hace recorrer ``tests/`` una vez por fichero (con unos
1500 ficheros, más de diez segundos antes de empezar, en cada proceso). Aquí se le da la carpeta y se
filtra por nombre: se recogen las mismas pruebas.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FICHEROS = "test_fisica_*.py test_physics_*.py test_architecture.py test_*latex*.py"


def orden(argumentos: list[str]) -> list[str]:
    paralelo = [] if importlib.util.find_spec("xdist") is None or "-n" in argumentos else ["-n", "auto"]
    return [sys.executable, "-m", "pytest", "tests", "-o", f"python_files={FICHEROS}", *paralelo, *argumentos]


def main() -> int:
    entorno = dict(os.environ)
    entorno.setdefault("QT_QPA_PLATFORM", "offscreen")
    entorno["PYTHONPATH"] = os.pathsep.join(filter(None, [str(RAIZ / "src"), entorno.get("PYTHONPATH")]))
    return subprocess.call(orden(sys.argv[1:]), cwd=RAIZ, env=entorno)


if __name__ == "__main__":
    sys.exit(main())
