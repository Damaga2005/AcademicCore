# SPDX-License-Identifier: MIT
"""DL-5: exportar una traza ``digital-trace/2`` a VCD (*Value Change Dump*, el formato de
volcado de cambios de Verilog, IEEE 1364 §18), para abrirla en visores como GTKWave.

Decisiones (declaradas):

- Valores: ``0``, ``1``, ``Z`` → ``0``, ``1``, ``z``; ``X`` y ``U`` → ``x`` (VCD tiene cuatro
  valores; ``U`` no existe y se pierde la distinción, que sí guarda la traza).
- Por instante se escribe el **último** valor de cada red (los cambios de ancho cero de los
  ciclos delta no se vuelcan, como en la forma de onda); lo que pasa en t = 0 va en los
  valores iniciales (``$dumpvars``).
- Escala de tiempo: la menor potencia de 10 de la unidad pedida que hace enteros todos los
  instantes (1 ns, 100 ps, 10 ps, …, hasta 1 fs); si no basta, ``ValidationError``.
- Sin fecha (o la que se pase): la salida es determinista y reproducible.
- Nombres: los caracteres fuera de ``[A-Za-z0-9_]`` pasan a ``_``; si dos chocan, sufijo.
"""

from __future__ import annotations

import re
from decimal import Decimal

from academic_core.domain.digital.digital2.motor import Traza
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.vcd.unidad": "unidad «{unidad}» ({v})",
    "dd.d2.vcd.hay_instantes_mas_decimales": "hay instantes con más decimales de los que admite la escala (hasta 1 fs)",
    "dd.d2.vcd.no_hay_senales_exportar": "no hay señales que exportar",
    "dd.d2.vcd.red_no_esta_traza": "la red {red} no está en la traza",
}
registrar(TEXTOS)

_VCD = {"0": "0", "1": "1", "Z": "z", "X": "x", "U": "x"}
_UNIDADES = ("s", "ms", "us", "ns", "ps", "fs")


def _codigo(k: int) -> str:
    """Identificador corto de VCD: ASCII imprimible de ``!`` a ``~`` en base 94."""
    out = ""
    k += 1
    while k:
        k, r = divmod(k - 1, 94)
        out = chr(33 + r) + out
    return out


def _escala(instantes, unidad: str) -> tuple[str, int]:
    """(texto de ``$timescale``, factor entero por el que se multiplican los instantes)."""
    if unidad not in _UNIDADES:
        raise _err(ValidationError, "INVALID_VCD", _m("dd.d2.vcd.unidad", unidad=_v(unidad),
                                                      v=_v(', '.join(_UNIDADES))))
    for k in range(3 * (len(_UNIDADES) - _UNIDADES.index(unidad) - 1) + 1):
        f = Decimal(10) ** k
        if all((t * f) == (t * f).to_integral_value() for t in instantes):
            u = _UNIDADES.index(unidad) + (k + 2) // 3
            mult = 10 ** ((3 - k % 3) % 3)
            return f"{mult} {_UNIDADES[u]}", 10 ** k
    raise _err(ValidationError, "INVALID_VCD", _m("dd.d2.vcd.hay_instantes_mas_decimales"))


def a_vcd(traza: Traza, redes, unidad: str = "ns", fecha: str | None = None,
          modulo: str = "circuito") -> str:
    """``redes``: lista de ``(nombre visible, red de la traza)``."""
    redes = list(redes)
    if not redes:
        raise _err(ValidationError, "INVALID_VCD", _m("dd.d2.vcd.no_hay_senales_exportar"))
    nombres, usados = [], set()
    for nombre, red in redes:
        if red not in traza.iniciales:
            raise _err(ValidationError, "INVALID_VCD", _m("dd.d2.vcd.red_no_esta_traza", red=_v(red)))
        n = re.sub(r"[^A-Za-z0-9_]", "_", str(nombre)) or "s"
        base, j = n, 2
        while n in usados:
            n, j = f"{base}_{j}", j + 1
        usados.add(n)
        nombres.append(n)
    ultimo: dict[Decimal, dict[str, str]] = {}
    for _, red in redes:
        for t, v in traza.cambios[red]:
            ultimo.setdefault(t, {})[red] = v
    ts, factor = _escala(list(ultimo) + [traza.fin], unidad)
    lineas = []
    if fecha:
        lineas += ["$date", f"  {fecha}", "$end"]
    lineas += ["$version", "  AcademicCore DL-5 (digital-trace/2)", "$end",
               f"$timescale {ts} $end", f"$scope module {modulo} $end"]
    codigos = {}
    for (_, red), n in zip(redes, nombres):
        codigos.setdefault(red, _codigo(len(codigos)))
        lineas.append(f"$var wire 1 {codigos[red]} {n} $end")
    lineas += ["$upscope $end", "$enddefinitions $end", "#0", "$dumpvars"]
    actual = {}
    cero = ultimo.get(Decimal(0), {})            # lo de t = 0 va en los valores iniciales
    for red, c in codigos.items():
        actual[red] = cero.get(red, traza.iniciales[red])
        lineas.append(_VCD[actual[red]] + c)
    lineas.append("$end")
    for t in sorted(x for x in ultimo if x > 0):
        cambios = [(red, v) for red, v in sorted(ultimo[t].items())
                   if red in codigos and _VCD[v] != _VCD[actual[red]]]
        for red, v in cambios:
            actual[red] = v
        if cambios:
            lineas.append(f"#{int(t * factor)}")
            lineas += [_VCD[v] + codigos[red] for red, v in cambios]
    if traza.fin * factor > (max(ultimo) * factor if ultimo else 0):
        lineas.append(f"#{int(traza.fin * factor)}")
    return "\n".join(lineas) + "\n"
