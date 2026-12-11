# SPDX-License-Identifier: MIT
"""DL-10: oráculos externos **opcionales** (Espresso, ABC, Yosys).

No son dependencias del proyecto: se buscan en el ``PATH`` (o en la variable de entorno
``ACADEMICCORE_<HERRAMIENTA>``, p. ej. ``ACADEMICCORE_ABC=/opt/abc/abc``) y, si no están, el
resultado es ``no_disponible``: nada se da por comprobado.

- :func:`espresso_externo`: minimiza un PLA con ``espresso`` y devuelve la tabla leída de su
  salida (``formatos.pla``), para compararla con la del motor.
- :func:`abc_cec`: equivalencia de dos BLIF con ``cec`` de ABC.
- :func:`yosys_acepta_blif`: ¿lee Yosys el BLIF (``read_blif`` + ``check -assert``)?

Falla cerrado: un código de salida distinto de 0, un tiempo agotado o una salida que no se
reconoce dan ``error`` (con el detalle), nunca un éxito. Los ficheros temporales van a un
directorio propio que se borra al terminar; los argumentos se pasan como lista (sin shell).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.formatos.pla import leer_pla
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.externos.herramienta_desconocida": "herramienta desconocida: {herramienta}",
    "app.externos.tiempo_agotado_s": "tiempo agotado ({tiempo} s)",
    "app.externos.no_pudo_ejecutar": "no se pudo ejecutar: {e}",
    "app.externos.salida_no_reconocida": "salida no reconocida: {e}",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.externos.a.espresso_no_esta_instalado": "espresso no está instalado",
    "app.externos.a.abc_no_esta_instalado": "ABC no está instalado",
    "app.externos.a.yosys_no_esta_instalado": "Yosys no está instalado",
    # añadidas con el convertidor (DL-13 corte 21)
    # añadidas con el convertidor (DL-13 corte 21)
    "app.externos.b.codigo": "código {returncode}: {v}",
    "app.externos.b.codigo_2": "código {cod}: {v}",
}
registrar(TEXTOS)

TIEMPO = 60                 # segundos (entero: el dominio digital no usa float)
NOMBRES = {"espresso": ("espresso",), "abc": ("abc", "yosys-abc", "berkeley-abc"),
           "yosys": ("yosys",)}
ESTADOS = ("no_disponible", "error", "equivalentes", "distintos", "aceptado", "rechazado",
           "hecho")


@dataclass(frozen=True)
class Resultado:
    estado: str
    detalle: str = ""
    tabla: TruthTable | None = None

    @property
    def comprobado(self) -> bool:
        """¿Dio la herramienta una respuesta reconocida? (no dice cuál)."""
        return self.estado not in ("no_disponible", "error")


def buscar(herramienta: str) -> str | None:
    """Ruta del ejecutable o ``None``."""
    if herramienta not in NOMBRES:
        raise ValueError(_m("app.externos.herramienta_desconocida", herramienta=_v(herramienta)))
    propio = os.environ.get(f"ACADEMICCORE_{herramienta.upper()}")
    if propio:
        return propio if os.path.isfile(propio) and os.access(propio, os.X_OK) else None
    for n in NOMBRES[herramienta]:
        r = shutil.which(n)
        if r:
            return r
    return None


def herramientas() -> dict[str, str | None]:
    return {h: buscar(h) for h in NOMBRES}


def _ejecutar(args, cwd) -> tuple[int | None, str]:
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=TIEMPO,
                           check=False)
    except subprocess.TimeoutExpired:
        return None, _m("app.externos.tiempo_agotado_s", tiempo=_v(TIEMPO))
    except OSError as e:
        return None, _m("app.externos.no_pudo_ejecutar", e=_v(e))
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def espresso_externo(texto_pla: str) -> Resultado:
    exe = buscar("espresso")
    if exe is None:
        return Resultado("no_disponible", _m("app.externos.a.espresso_no_esta_instalado"))
    with tempfile.TemporaryDirectory() as d:
        Path(d, "f.pla").write_text(texto_pla, encoding="utf-8")
        try:
            p = subprocess.run([exe, "f.pla"], cwd=d, capture_output=True, text=True,
                               timeout=TIEMPO, check=False)
        except (subprocess.TimeoutExpired, OSError) as e:
            return Resultado("error", str(e))
    if p.returncode != 0:
        return Resultado("error", _m("app.externos.b.codigo", returncode=_v(p.returncode),
                                     v=_v(p.stderr.strip()[:500])))
    try:
        tabla = leer_pla(p.stdout).tabla
    except ValidationError as e:               # salida que no se reconoce: no es un éxito
        return Resultado("error", _m("app.externos.salida_no_reconocida", e=_v(e)))
    return Resultado("hecho", "", tabla)


def abc_cec(blif_a: str, blif_b: str) -> Resultado:
    exe = buscar("abc")
    if exe is None:
        return Resultado("no_disponible", _m("app.externos.a.abc_no_esta_instalado"))
    with tempfile.TemporaryDirectory() as d:
        Path(d, "a.blif").write_text(blif_a, encoding="utf-8")
        Path(d, "b.blif").write_text(blif_b, encoding="utf-8")
        cod, sal = _ejecutar([exe, "-c", "cec a.blif b.blif"], d)
    if cod is None:
        return Resultado("error", sal)
    baja = sal.lower()
    if cod == 0 and "networks are equivalent" in baja:
        return Resultado("equivalentes", sal.strip()[-500:])
    if cod == 0 and "networks are not equivalent" in baja:
        return Resultado("distintos", sal.strip()[-500:])
    return Resultado("error", _m("app.externos.b.codigo_2", cod=_v(cod), v=_v(sal.strip()[-500:])))


def yosys_acepta_blif(blif: str) -> Resultado:
    exe = buscar("yosys")
    if exe is None:
        return Resultado("no_disponible", _m("app.externos.a.yosys_no_esta_instalado"))
    with tempfile.TemporaryDirectory() as d:
        Path(d, "f.blif").write_text(blif, encoding="utf-8")
        guion = "read_blif f.blif; hierarchy -auto-top; check -assert"
        cod, sal = _ejecutar([exe, "-q", "-p", guion], d)
    if cod is None:
        return Resultado("error", sal)
    return Resultado("aceptado" if cod == 0 else "rechazado", sal.strip()[-500:])


__all__ = ["ESTADOS", "Resultado", "abc_cec", "buscar", "espresso_externo", "herramientas",
           "yosys_acepta_blif"]
