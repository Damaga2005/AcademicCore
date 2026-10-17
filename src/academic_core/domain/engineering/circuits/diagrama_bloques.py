# SPDX-License-Identifier: MIT
"""TR-S-2 (§6.6.5, §13): vista de bloques / grafo de flujo de señal del
transformado en `s`.

El modo `laplace_simbolico` (TR-S-1) da el transformado con etiquetas
simbólicas (`s*L1`, `1/(s*C1)`, `V1/s`); esta vista lo reescribe como un
**grafo de flujo de señal** (Coates) sobre los nudos del circuito, del que se
obtiene la función de transferencia equivalente por la regla de Mason. Es el
segundo camino del §4.12 para control (CT).

Ola 1 (esta): estructura de datos + derivación desde el grafo simbólico +
serialización. La regla de Mason (ola 2), la simplificación de diagrama de
bloques (ola 3) y el render (ola 4) se declaran pendientes.

**Alcance honesto.** Elementos R, L, C, V, I (los que §4.11 soporta); lo demás
(dependientes, diodos, transistores, op-amp, transformadores) se declara
`UNSUPPORTED`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any

from academic_core.domain.engineering.circuits.grafo_simbolico import (
    ElementoSimbolico, GrafoSimbolico, construye_laplace,
)
from academic_core.domain.engineering.circuits import simbolico as S


VERSION = "block-view/1"


@dataclass(frozen=True)
class NodoSFG:
    """Un nudo del grafo de flujo de señal (una tensión de nodo)."""
    id: str
    etiqueta: str = ""

    def to_dict(self) -> dict:
        return {"id": self.id, "etiqueta": self.etiqueta}


@dataclass(frozen=True)
class RamaSFG:
    """Una rama del grafo de flujo: de `origen` a `destino` con ganancia `ganancia`
    (texto simbólico, p. ej. `1/R1`, `1/(s*C1)`)."""
    origen: str
    destino: str
    ganancia: str

    def to_dict(self) -> dict:
        return {"origen": self.origen, "destino": self.destino,
                "ganancia": self.ganancia}


@dataclass(frozen=True)
class DiagramaBloques:
    """Grafo de flujo de señal equivalente al transformado (versión del formato)."""
    nodos: tuple
    ramas: tuple
    entrada: str
    salida: str
    version: str = VERSION

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "nodos": [n.to_dict() for n in self.nodos],
            "ramas": [r.to_dict() for r in self.ramas],
            "entrada": self.entrada,
            "salida": self.salida,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "DiagramaBloques":
        nodos = tuple(NodoSFG(**n) for n in d.get("nodos", ()))
        ramas = tuple(RamaSFG(**r) for r in d.get("ramas", ()))
        return cls(nodos=nodos, ramas=ramas,
                   entrada=d.get("entrada", ""), salida=d.get("salida", ""),
                   version=d.get("version", VERSION))


def construye_bloques(circuito, iniciales=None, escalon: bool = True,
                      entrada: str | None = None, salida: str | None = None
                      ) -> DiagramaBloques:
    """Deriva el grafo de flujo de señal del transformado de Laplace.

    Construye el grafo simbólico (TR-S-1) y lo reescribe como un grafo de flujo
    de señal (Coates): los **nudos** son las tensiones de nodo del circuito y las
    **ramas** son las admitancias entre ellos (con su ganancia simbólica). La
    entrada y la salida son nudos (por defecto, el nudo de la fuente y el nudo
    de salida declarado, o el último nudo).

    Elementos fuera de R/L/C/V/I se declaran (no se convierten).
    """
    iniciales = iniciales or {}
    res = construye_laplace(circuito, iniciales, escalon)
    if not isinstance(res, tuple) or res[0] is None:
        raise ValueError("transformado no soportado: " + str(res))
    grafo = res[0]

    # nudos = todas las redes que aparecen en los pines
    nets = set()
    for e in grafo.elementos:
        for net in e.pines.values():
            nets.add(net)
    net_list = sorted(nets)
    nodos = tuple(NodoSFG(id=n, etiqueta=n) for n in net_list)

    # ramas Coates: para cada elemento entre a,b, rama b->a con ganancia Y
    # (admitancia) y rama a->b con ganancia -Y, según el tipo.
    ramas = []
    for e in grafo.elementos:
        tipo = e.tipo.upper()
        pins = e.pines
        if tipo in ("R", "L", "C"):
            # admitancia simbólica: 1/etiqueta
            a = pins.get("1") or pins.get("+")
            b = pins.get("2") or pins.get("-")
            if a is None or b is None:
                continue
            g = f"1/({e.etiqueta})" if tipo != "R" else f"1/({e.etiqueta})"
            # convención Coates: rama b->a = +Y, rama a->b = -Y
            ramas.append(RamaSFG(origen=b, destino=a, ganancia=g))
            ramas.append(RamaSFG(origen=a, destino=b, ganancia=f"-{g}"))
        elif tipo == "V":
            a = pins.get("+")
            b = pins.get("-")
            if a is None or b is None:
                continue
            # fuente de tensión: restricción V(a)-V(b)=V; se trata como entrada
            ramas.append(RamaSFG(origen=b, destino=a, ganancia="1"))
        elif tipo == "I":
            # fuente de corriente: inyección; se trata como entrada (sin rama)
            pass
        else:
            # declarado: no se convierte
            pass

    if entrada is None:
        # nudo conectado a una fuente de tensión/corriente de entrada
        src_nets = set()
        for e in grafo.elementos:
            if e.tipo.upper() in ("V", "I"):
                for net in e.pines.values():
                    src_nets.add(net)
        entrada = sorted(src_nets)[0] if src_nets else (net_list[0] if net_list else "")
    if salida is None:
        salida = net_list[-1] if net_list else ""

    return DiagramaBloques(
        nodos=nodos, ramas=tuple(ramas), entrada=entrada, salida=salida)
