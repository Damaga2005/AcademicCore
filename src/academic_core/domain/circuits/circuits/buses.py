# SPDX-License-Identifier: MIT
"""Buses (CI-4 ola 11, §7.2): grupos de redes nombrados `A[3]`, `A[2]`, …

En el modelo canónico (P8) la conexión *es* el nombre de red, así que un **bus**
no es un objeto con identidad propia que se declare aparte: es un **grupo de
redes** cuyo nombre lleva el índice entre corchetes (`A[3]`, `A[2]`, `A[1]`,
`A[0]`). El nombre ya es la etiqueta; por eso los buses se **deducen** de las
redes, sin tocar el netlist ni el formato `circuits/1`: cada línea del bus sigue
siendo una red normal y el solver la resuelve igual (por eso también se exportan
a SPICE sin aplanar nada).

Este módulo reconoce esos nombres, los agrupa por base, da la etiqueta del grupo
(`A[3:0]`) y **denuncia los huecos**: un bus al que le falta una línea en medio
—`A[0]` y `A[2]` pero no `A[1]`— se señala en el DRC en vez de dibujarse como si
estuviera completo. Todo son funciones puras: nada de Qt, E/S ni estado global.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["Bus", "es_nombre_de_bus", "descompone", "miembro", "buses_de",
           "revisa_buses", "comprueba_buses"]

#: `BASE[índice]`: la base es un nombre de red y el índice un entero sin signo
#: (sin ceros a la izquierda, para que el nombre sea canónico).
_MIEMBRO_RE = re.compile(r"^(?P<base>[A-Za-z_][A-Za-z0-9_]*)\[(?P<idx>0|[1-9]\d*)\]$")


def es_nombre_de_bus(texto: str) -> bool:
    """¿``texto`` tiene forma de miembro de bus (``A[3]``)?"""
    return bool(_MIEMBRO_RE.match(str(texto)))


def descompone(texto: str) -> tuple[str, int] | None:
    """``A[3]`` -> ``("A", 3)``; ``None`` si no es un miembro de bus."""
    m = _MIEMBRO_RE.match(str(texto))
    return None if m is None else (m.group("base"), int(m.group("idx")))


def miembro(base: str, indice: int) -> str:
    """El nombre canónico de la línea ``indice`` del bus ``base`` (``A[3]``)."""
    return f"{base}[{int(indice)}]"


@dataclass(frozen=True)
class Bus:
    """Un grupo de redes ``BASE[msb..lsb]`` y los índices que existen de verdad."""

    nombre: str
    msb: int
    lsb: int
    presentes: tuple[int, ...]      # índices usados, de mayor a menor

    @property
    def ancho(self) -> int:
        """Cuántas líneas anuncia el bus (de ``msb`` a ``lsb``, ambos incluidos)."""
        return self.msb - self.lsb + 1

    @property
    def etiqueta(self) -> str:
        """La etiqueta del grupo: ``A[3:0]`` (o ``A[2]`` si es de una sola línea)."""
        if self.msb == self.lsb:
            return miembro(self.nombre, self.msb)
        return f"{self.nombre}[{self.msb}:{self.lsb}]"

    @property
    def completa(self) -> bool:
        """¿Están conectadas todas las líneas que anuncia el bus?"""
        return not self.faltan

    @property
    def faltan(self) -> tuple[int, ...]:
        """Los índices que el bus anuncia y no están en el circuito (los huecos)."""
        hay = set(self.presentes)
        return tuple(i for i in range(self.msb, self.lsb - 1, -1) if i not in hay)

    def contiene(self, red: str) -> bool:
        d = descompone(red)
        return d is not None and d[0] == self.nombre and self.lsb <= d[1] <= self.msb


def buses_de(redes) -> dict[str, Bus]:
    """Agrupa las redes con forma de miembro de bus: ``{base: Bus}`` ordenado.

    El rango lo fijan los índices **presentes**: ``{A[0], A[2], A[3]}`` da el
    bus ``A[3:0]`` con la línea ``A[1]`` como hueco (``faltan``). Una base sin
    ninguna red con corchetes no es un bus y no aparece.
    """
    por_base: dict[str, set[int]] = {}
    for red in redes:
        d = descompone(red)
        if d is not None:
            por_base.setdefault(d[0], set()).add(d[1])
    out: dict[str, Bus] = {}
    for base in sorted(por_base):
        idx = por_base[base]
        out[base] = Bus(base, max(idx), min(idx),
                        tuple(sorted(idx, reverse=True)))
    return out


def revisa_buses(redes) -> list[tuple[str, str, str]]:
    """Hallazgos de buses como ``(código, ref, motivo)``, para quien los formatee.

    Hoy solo hay uno: ``SCHEMATIC_BUS_GAP``, un hueco dentro del grupo (el bus
    anuncia más líneas de las que el circuito conecta). Devolverlos sin texto
    deja que el DRC del editor y el informe los escriban a su manera.
    """
    out: list[tuple[str, str, str]] = []
    for bus in buses_de(redes).values():
        n_faltan = bus.ancho - len(set(bus.presentes))
        if n_faltan > 0:
            # se nombran como mucho 8 huecos: A[0] y A[100000000] tardaban más de
            # un minuto y el mensaje pesaba decenas de MB
            hay, primeros = set(bus.presentes), []
            for i in range(bus.msb, bus.lsb - 1, -1):
                if i not in hay:
                    primeros.append(miembro(bus.nombre, i))
                    if len(primeros) == 8:
                        break
            lineas = ", ".join(primeros) + (f" y {n_faltan - 8} más" if n_faltan > 8 else "")
            out.append(("SCHEMATIC_BUS_GAP", bus.etiqueta,
                        f"el bus salta {lineas} "
                        f"({bus.ancho} líneas con {len(bus.presentes)} conectadas)"))
    return out


def comprueba_buses(redes) -> list[str]:
    """Los hallazgos de :func:`revisa_buses` en texto plano."""
    return [f"{cod}: {ref}: {motivo}" for cod, ref, motivo in revisa_buses(redes)]
