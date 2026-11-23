# SPDX-License-Identifier: MIT
"""Ayudante de `test_circuits_ci16_dependencias.py`: importa módulos con las dependencias
científicas **bloqueadas** (como si no estuvieran instaladas). Se ejecuta en un subproceso.

Uso: ``python circuits_sin_cientificas.py [modulo ...]`` → JSON {modulo: null | "error"}. Sin
argumentos recorre todo el paquete ``academic_core``.
"""

from __future__ import annotations

import importlib
import importlib.abc
import json
import os
import pkgutil
import sys

BLOQUEADAS = ("numpy", "scipy", "sympy", "mpmath")


class _Bloqueo(importlib.abc.MetaPathFinder):
    def find_spec(self, nombre, path=None, target=None):
        if nombre.split(".")[0] in BLOQUEADAS:
            raise ModuleNotFoundError(f"No module named {nombre!r} (bloqueado)", name=nombre)


def instala() -> None:
    """Bloquea las dependencias científicas en este proceso."""
    for m in list(sys.modules):
        if m.split(".")[0] in BLOQUEADAS:
            del sys.modules[m]
    sys.meta_path.insert(0, _Bloqueo())


def main(argv: list[str]) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    instala()
    import academic_core
    nombres = argv or sorted(m.name for m in pkgutil.walk_packages(
        academic_core.__path__, "academic_core."))
    salida = {}
    for n in nombres:
        try:
            importlib.import_module(n)
            salida[n] = None
        except BaseException as exc:  # noqa: BLE001 — se informa, no se oculta
            salida[n] = f"{type(exc).__name__}: {exc}"[:300]
    print(json.dumps(salida))


if __name__ == "__main__":
    main(sys.argv[1:])
