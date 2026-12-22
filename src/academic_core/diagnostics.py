# SPDX-License-Identifier: MIT
"""Registro en fichero y captura de errores no controlados (sin Qt).

La app instalada no tiene consola: sin esto, una excepción que escapa de un
manejador de la interfaz no deja rastro. :func:`install` escribe en
``<carpeta>/academic-core.log`` (con rotación), captura los errores no
controlados del hilo principal y de otros hilos, y vuelca los fallos duros
del intérprete en ``<carpeta>/crash.log``. Nada sale del equipo.
"""

from __future__ import annotations

import faulthandler
import logging
import sys
import threading
import traceback
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from academic_core import logging_config as L

LOG_NAME = "academic-core.log"
CRASH_NAME = "crash.log"
MAX_BYTES = 1_000_000
BACKUPS = 3

_FORMATO = ("%(asctime)s %(levelname)s %(event_code)s %(component)s %(operation)s "
            "[cid=%(correlation_id)s] %(message)s")


class _SinCarpetaPersonal(logging.Formatter):
    """La traza no pasa por ``redact`` (la truncaría): aquí se quita la carpeta personal."""

    def format(self, record: logging.LogRecord) -> str:
        texto = super().format(record)
        casa = str(Path.home())
        return texto.replace(casa, "<home>") if len(casa) > 1 else texto


def install(carpeta: str | Path,
            avisar: Callable[[str, Path], None] | None = None) -> Callable[[], None]:
    """Activa el registro y los capturadores; devuelve la función que los quita.

    ``avisar(firma, ruta_del_log)`` se llama por cada error no controlado; ``firma``
    identifica el tipo y la línea, para no repetir el mismo aviso. Si la carpeta no
    se puede escribir, la app sigue: se capturan y avisan los errores sin fichero.
    """
    carpeta = Path(carpeta)
    ruta = carpeta / LOG_NAME
    raiz = logging.getLogger(L.ROOT_NAME)
    nivel_previo = raiz.level
    handler = crash = None
    try:
        carpeta.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(ruta, maxBytes=MAX_BYTES, backupCount=BACKUPS,
                                      encoding="utf-8")
        handler.setFormatter(_SinCarpetaPersonal(_FORMATO))
        handler.addFilter(L._ContextFilter())
        raiz.addHandler(handler)
        raiz.setLevel(logging.INFO)
        if not faulthandler.is_enabled():
            crash = open(carpeta / CRASH_NAME, "a", encoding="utf-8")  # noqa: SIM115
            faulthandler.enable(crash)
    except OSError:
        pass
    log = L.get_logger(L.ROOT_NAME + ".diagnostics")
    previo_sys, previo_hilos = sys.excepthook, threading.excepthook

    def registra(tipo, valor, tb, donde: str) -> None:
        log.error("error no controlado (%s)", donde, exc_info=(tipo, valor, tb),
                  extra={"event_code": "AC-ERR-UNHANDLED", "operation": donde})
        if avisar is not None:
            pila = traceback.extract_tb(tb)
            sitio = f"{pila[-1].filename}:{pila[-1].lineno}" if pila else "?"
            try:
                avisar(f"{tipo.__name__}@{sitio}", ruta)
            except Exception:  # el aviso nunca puede provocar otro fallo en cadena
                log.exception("no se pudo mostrar el aviso de error")

    def gancho(tipo, valor, tb):
        if issubclass(tipo, KeyboardInterrupt):
            previo_sys(tipo, valor, tb)
            return
        registra(tipo, valor, tb, "principal")
        if sys.stderr is not None:
            previo_sys(tipo, valor, tb)

    def gancho_hilos(args):
        if args.exc_type is SystemExit:
            return
        registra(args.exc_type, args.exc_value, args.exc_traceback, "hilo")

    sys.excepthook, threading.excepthook = gancho, gancho_hilos

    def quitar() -> None:
        sys.excepthook, threading.excepthook = previo_sys, previo_hilos
        if handler is not None:
            raiz.removeHandler(handler)
            handler.close()
            raiz.setLevel(nivel_previo)
        if crash is not None:
            faulthandler.disable()
            crash.close()

    return quitar
