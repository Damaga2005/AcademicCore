# SPDX-License-Identifier: MIT
"""DL-5: análisis de una traza ``digital-trace/2``: cambios efectivos, impulsos y glitches.

- **Cambios efectivos** de una red: los de la traza agrupados por instante (cuenta el último
  valor de cada instante; los de ancho cero de los ciclos delta no cuentan) y sin repetir
  valor.
- **Glitch** (por simulación, §7.5): entre dos instantes de estímulo consecutivos la red
  cambia más veces de las necesarias. Si acaba como empezó y cambió (≥ 2 cambios): glitch
  **estático** (manifestación de un riesgo estático). Si acaba distinto con ≥ 3 cambios:
  **dinámico**. La simulación solo ve los glitches que producen esos retardos: no
  encontrar ninguno no demuestra que el circuito no tenga riesgos.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal
from itertools import pairwise

from academic_core.domain.digital.digital2.motor import Traza, tiempo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.analisis.glitch_tras_estimulo_t": "glitch {tipo} en {red} tras el estímulo de t = {desde}: {seq}",
    "dd.d2.analisis.w.estatico": "estático",
    "dd.d2.analisis.w.dinamico": "dinámico",
}
#: la clase de un glitch, con plantilla para mostrarla
_CLASE = {"estático": "dd.d2.analisis.w.estatico", "dinámico": "dd.d2.analisis.w.dinamico"}
registrar(TEXTOS)


def cambios_efectivos(traza: Traza, red: str) -> list[tuple[Decimal, str]]:
    ultimo: dict[Decimal, str] = {}
    for t, v in traza.cambios[red]:
        ultimo[t] = v
    out, prev = [], traza.iniciales[red]
    for t in sorted(ultimo):
        if ultimo[t] != prev:
            out.append((t, ultimo[t]))
            prev = ultimo[t]
    return out


@dataclass(frozen=True)
class Impulso:
    inicio: Decimal
    fin: Decimal
    valor: str

    @property
    def ancho(self) -> Decimal:
        return self.fin - self.inicio


def impulsos(traza: Traza, red: str) -> list[Impulso]:
    """Tramos de valor constante entre dos cambios efectivos (sin el primero ni el último)."""
    cs = cambios_efectivos(traza, red)
    return [Impulso(a[0], b[0], a[1]) for a, b in pairwise(cs)]


@dataclass(frozen=True)
class Glitch:
    tipo: str                    # "estático" o "dinámico"
    desde: Decimal               # instante del estímulo que lo provoca
    cambios: tuple[tuple[Decimal, str], ...]

    def texto(self, red: str) -> str:
        seq = ", ".join(f"{v} en t = {t}" for t, v in self.cambios)
        return _m("dd.d2.analisis.glitch_tras_estimulo_t", tipo=_m(_CLASE[self.tipo]), red=_v(red), desde=_v(self.desde),
                  seq=_v(seq))


def glitches(traza: Traza, red: str, instantes: Iterable) -> list[Glitch]:
    ts = sorted({tiempo(t) for t in instantes})
    cs = cambios_efectivos(traza, red)
    out = []
    for k, t0 in enumerate(ts):
        t1 = ts[k + 1] if k + 1 < len(ts) else None
        tramo = [(t, v) for t, v in cs if t >= t0 and (t1 is None or t < t1)]
        if not tramo:
            continue
        antes = next((v for t, v in reversed(cs) if t < t0), traza.iniciales[red])
        if tramo[-1][1] == antes and len(tramo) >= 2:
            out.append(Glitch("estático", t0, tuple(tramo)))
        elif tramo[-1][1] != antes and len(tramo) >= 3:
            out.append(Glitch("dinámico", t0, tuple(tramo)))
    return out
