#!/bin/sh
# SPDX-License-Identifier: MIT
# Lanza LTspice (Windows) en modo batch con wine y salida .raw en ASCII.
#
#   LTSPICE_EXE=/ruta/LTspice.exe tests/circuits_ltspice_wine.sh /ruta/absoluta/circuito.net
#
# Lo usan las pruebas `tests/test_circuits_ci4_ltspice.py` a través de
# ACORE_LTSPICE=tests/circuits_ltspice_wine.sh. LTspice no se distribuye con el
# laboratorio (licencia de Analog Devices): se descarga aparte. La primera vez
# LTspice pregunta por enviar datos de uso; con `CaptureAnalytics=false` en
# %APPDATA%/LTspice.ini (lo crea al contestar) ya no pregunta y el batch no se
# queda esperando. Sin DISPLAY se usa xvfb-run.
set -eu
: "${LTSPICE_EXE:?falta LTSPICE_EXE (ruta de LTspice.exe)}"
WINE="${WINE:-wine64}"
command -v "$WINE" >/dev/null 2>&1 || WINE=/usr/lib/wine/wine64
ruta="Z:$(printf '%s' "$1" | sed 's#/#\\#g')"
dir=$(dirname "$LTSPICE_EXE")
cd "$dir"
if [ -z "${DISPLAY:-}" ]; then
  exec xvfb-run -a "$WINE" "$LTSPICE_EXE" -b -ascii "$ruta"
fi
exec "$WINE" "$LTSPICE_EXE" -b -ascii "$ruta"
