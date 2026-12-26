# SPDX-License-Identifier: MIT
"""Guardar lo que se exporta desde una pantalla: entero o nada. Si falla a mitad (disco lleno), el fichero que hubiera sigue como estaba."""

from __future__ import annotations

import os
from pathlib import Path


def save(path: str | Path, data: str | bytes) -> None:
    """El diálogo ya ha preguntado si se sustituye. El texto va en UTF-8 con ``\\n``; en bytes, tal cual."""
    from academic_core.application.circuits_archivos import escribe_fichero
    path = Path(path)
    if path.is_symlink():                                   # se escribe donde apunta, como hacía antes
        path = Path(os.path.realpath(path))
    if not path.parent.is_dir():                            # no se inventa carpetas: suele ser un disco que ya no está
        raise FileNotFoundError(f"no existe la carpeta de {path.name}")
    mode = path.stat().st_mode & 0o777 if path.exists() else None
    escribe_fichero(path, data if isinstance(data, str) else bytes(data), sobrescribir=True)
    if os.name == "posix":                                  # el temporal nace solo para su dueño
        if mode is None:
            mask = os.umask(0)
            os.umask(mask)
            mode = 0o666 & ~mask
        os.chmod(path, mode)


__all__ = ["save"]
