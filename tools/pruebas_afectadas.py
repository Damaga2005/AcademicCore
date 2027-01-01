# SPDX-License-Identifier: MIT
"""Comprobación local antes de subir: ``compileall`` y solo los tests afectados por lo cambiado.

No sustituye a la CI. La selección mira las referencias **directas** de cada test a lo
cambiado: un test que use un módulo a través de otro no se detecta. Tampoco cubre las
``slow`` ni las ``external``, ni otro sistema que el de esta máquina.

Uso:  python tools/pruebas_afectadas.py [--base origin/main] [--lista] [--procesos 3]
Activar en cada ``git push`` a main (una vez):  git config core.hooksPath tools/hooks
Saltarlo en un push concreto:                   git push --no-verify
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SIEMPRE = "tests/test_architecture.py"


def _git(*args: str) -> list[str]:
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=RAIZ, check=True,
                       capture_output=True, text=True, encoding="utf-8")
    return [x for x in r.stdout.splitlines() if x]


def cambiados(base: str) -> list[str]:
    """Lo cambiado desde la base común, más lo que hay sin confirmar."""
    desde = _git("merge-base", base, "HEAD")[0]
    return sorted(set(_git("diff", "--name-only", desde)) | set(_git("ls-files", "--others", "--exclude-standard")))


def _camel_to_snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def patron(ruta: str) -> re.Pattern[str] | None:
    """Cómo nombra un test el fichero ``ruta``; ``None`` si no se sabe relacionar."""
    p = Path(ruta)
    if p.suffix == ".py" and ruta.startswith("src/"):
        partes = list(p.with_suffix("").parts[1:])
        if partes[-1] == "__init__":
            partes.pop()
        padre, nombre = r"\.".join(partes[:-1]), re.escape(partes[-1])
        entero = r"\.".join(partes)
        # ``import a.b.c``, o ``from a.b import x, c`` (también entre paréntesis)
        return re.compile(rf"\b{entero}\b|from {padre} import (?:\([^)]*|[^\n(]*)\b{nombre}\b")
    if p.suffix == ".qml":
        stem = p.stem
        snake = _camel_to_snake(stem)
        partes_qml = [re.escape(stem), rf"qml_{re.escape(snake)}"]
        if "_" in snake:
            # p. ej. ExamSolver.qml -> exam_solver; LibrarySide.qml -> qml_library
            partes_qml.extend([re.escape(snake), rf"qml_{re.escape(snake.split('_', 1)[0])}"])
        # Componentes compartidos (Ac*, Theme, Shell) afectan a las pruebas de shell/inicio
        if stem.startswith("Ac") or stem in {"Theme", "Shell"}:
            partes_qml.extend([r"Shell\.qml", r"qml_shell", r"qml_home"])
        return re.compile("|".join(rf"\b{tok}\b" for tok in dict.fromkeys(partes_qml)))
    if ruta.startswith(("src/", "tools/", "tests/")):
        return re.compile(rf"\b{re.escape(p.name)}\b|\b{re.escape(p.stem)}\b")
    return None


def seleccion(rutas: list[str], tests: dict[str, str]) -> tuple[list[str], list[str]]:
    """``(tests a ejecutar, ficheros de código que ningún test nombra)``."""
    elegidos, sueltos = {SIEMPRE} & set(tests), []
    for ruta in rutas:
        if ruta in tests:
            elegidos.add(ruta)
            continue
        busca = patron(ruta)
        # además del texto, el nombre: ``test_<módulo>*.py`` prueba a menudo a través de otro módulo
        propio = f"tests/test_{Path(ruta).stem}"
        hallados = [t for t, texto in tests.items()
                    if (busca and busca.search(texto)) or (ruta.startswith("src/") and t.startswith(propio))]
        elegidos.update(hallados)
        if not hallados and ruta.startswith(("src/", "tools/")):
            sueltos.append(ruta)
    return sorted(elegidos), sueltos


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--lista", action="store_true", help="solo decir qué se ejecutaría")
    ap.add_argument("--out", default="", help="escribe la lista de tests afectados a un fichero y sale")
    ap.add_argument("--procesos", default="auto", help="con pytest-xdist; 1 = en serie")
    a = ap.parse_args()
    rutas = cambiados(a.base)
    tests = {f"tests/{f.name}": f.read_text(encoding="utf-8", errors="replace") for f in (RAIZ / "tests").glob("test_*.py")}
    elegidos, sueltos = seleccion(rutas, tests)
    print(f"{len(rutas)} ficheros cambiados desde {a.base}; {len(elegidos)} ficheros de test afectados.")
    for s in sueltos:
        print(f"  AVISO: ningún test nombra {s}: queda sin probar.")
    if a.out:
        Path(a.out).write_text("\n".join(elegidos) + ("\n" if elegidos else ""), encoding="utf-8")
        return 0
    if a.lista:
        print("\n".join(elegidos))
        return 0
    entorno = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONUTF8": "1",
               "PYTHONPATH": str(RAIZ / "src")}
    if subprocess.run([sys.executable, "-m", "compileall", "-q", "src"], cwd=RAIZ, env=entorno).returncode:
        return 1
    reparto = []
    if a.procesos != "1" and importlib.util.find_spec("xdist"):
        reparto = ["-n", a.procesos, "--dist", "worksteal"]
    with tempfile.TemporaryDirectory() as d:             # la lista no cabe en la línea de órdenes de Windows
        lista = Path(d, "tests.txt")
        lista.write_text("\n".join(elegidos), encoding="utf-8")
        estado = subprocess.run([sys.executable, "-m", "pytest", f"@{lista}", "-m", "not external and not slow",
                                 "-q", "-rfE", "-p", "no:cacheprovider", *reparto], cwd=RAIZ, env=entorno).returncode
    print("Tests afectados: OK" if estado == 0 else "Tests afectados: FALLAN")
    return estado


if __name__ == "__main__":
    sys.exit(main())
