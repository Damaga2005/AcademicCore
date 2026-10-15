# SPDX-License-Identifier: MIT
"""Bloques (CI-4 A1, §7.7): una hoja con interfaz de pines vista como símbolo.

Un **bloque** es una `SubSheet`: un circuito con nombre, una interfaz de pines
(nombre y lado) y sus notas. En el esquema de arriba aparece como una instancia
`X<n>` —una sola pieza cuyos pines son los de la hoja— y la hoja se reutiliza
tantas veces como haga falta. Este módulo define la hoja, valida la interfaz,
exporta la hoja como `.subckt` y **aplana** una jerarquía a un circuito plano
listo para el solver.

Aplanar conserva las referencias del circuito de arriba y da referencias frescas
a lo que trae cada bloque; las redes internas se prefijan con el camino del
bloque (`X1_n1`) salvo las de la interfaz, que se **funden** con la red del
padre que las alimenta. Todo son funciones puras: nada de estado global.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.domain.engineering.circuit import (
    BLOCK, Circuit, Component,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

#: Profundidad de anidamiento por defecto (§7.14).
LIMITE_PROFUNDIDAD = 16

_NOMBRE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
#: Los pines son libres (``0``, ``+``, ``in``): se les prohíbe el espacio y el
#: ``=``, que son sintaxis del netlist de bloques.
_PIN_RE = re.compile(r"^[^\s=]+$")
_LADOS = ("l", "r")


@dataclass
class SubSheet:
    """Una hoja reutilizable: su interfaz de pines y el circuito de dentro."""

    name: str
    pins: tuple[tuple[str, str], ...]     # ((pin, "l"|"r"), ...), en orden
    circuito: Circuit
    notas: str = ""

    def __post_init__(self):
        if not _NOMBRE_RE.match(self.name or ""):
            raise EntradaInvalida(f"nombre de bloque inválido: {self.name!r}")
        if not self.pins:
            raise EntradaInvalida(f"{self.name!r}: un bloque necesita pines")
        nombres = [n for n, _ in self.pins]
        if len(set(nombres)) != len(nombres):
            raise EntradaInvalida(f"{self.name!r}: pines repetidos")
        for n, lado in self.pins:
            if not _PIN_RE.match(n or ""):
                raise EntradaInvalida(f"{self.name}.{n}: nombre de pin inválido")
            if lado not in _LADOS:
                raise EntradaInvalida(
                    f"{self.name}.{n}: lado {lado!r} inválido (l|r)")
        faltan = [n for n in nombres if n not in self.circuito.nets]
        if faltan:
            raise EntradaInvalida(
                f"{self.name!r}: la interfaz nombra redes que no existen: {faltan}")

    @property
    def interfaz(self) -> tuple[str, ...]:
        """Los nombres de pin, en orden (también son los nombres de red internos)."""
        return tuple(n for n, _ in self.pins)

    # -- formato `circuits/1` ---------------------------------------------------------------
    def entrada(self) -> dict:
        """Forma JSON pura para `circuits/1`: interfaz + netlist de dentro."""
        return {"nombre": self.name,
                "pines": [[n, lado] for n, lado in self.pins],
                "netlist": self.circuito.to_storage(),
                "notas": self.notas}

    @classmethod
    def desde_entrada(cls, d) -> "SubSheet":
        if not isinstance(d, dict):
            raise EntradaInvalida("bloque mal formado: no es un objeto")
        nombre = str(d.get("nombre") or "")
        crudos = d.get("pines") or []
        if not isinstance(crudos, (list, tuple)):
            raise EntradaInvalida(f"{nombre!r}: pines mal formados")
        pins = []
        for item in crudos:
            if not (isinstance(item, (list, tuple)) and len(item) == 2):
                raise EntradaInvalida(f"{nombre!r}: pin de bloque mal formado")
            pins.append((str(item[0]), str(item[1])))
        netlist = d.get("netlist")
        if not isinstance(netlist, str) or not netlist.strip():
            raise EntradaInvalida(f"{nombre!r}: falta el netlist de la hoja")
        circuito = Circuit.from_storage(netlist, name=nombre or "bloque")
        return cls(name=nombre, pins=tuple(pins), circuito=circuito,
                   notas=str(d.get("notas") or ""))


def subckt_text(hoja: SubSheet) -> str:
    """La hoja como `.subckt` (interfaz + cuerpo), sin el `.end` de arriba."""
    cuerpo = hoja.circuito.to_storage()
    lineas = [ln for ln in cuerpo.splitlines()
              if not ln.startswith("* ") and ln.strip() != ".end"]
    cab = " ".join(hoja.interfaz)
    return "\n".join([f".subckt {hoja.name} {cab}", *lineas,
                      f".ends {hoja.name}"]) + "\n"


def aplanar(circuito: Circuit, biblioteca: dict[str, SubSheet], *,
            limite: int = LIMITE_PROFUNDIDAD) -> Circuit:
    """Circuito plano equivalente: cada bloque sustituido por su hoja.

    Las referencias de arriba se conservan; lo que entra por un bloque recibe
    referencias frescas y redes prefijadas (`X1_n1`) salvo los pines de la
    interfaz, que se funden con la red del padre. Errores explicados: hoja
    desconocida, ciclo y profundidad mayor que ``limite`` (§7.14).
    """
    if not isinstance(limite, int) or limite < 1:
        raise EntradaInvalida("el límite de profundidad debe ser un entero positivo")
    destino = Circuit(circuito.name)
    destino.notes = circuito.notes
    _aplana(destino, circuito, biblioteca, "", limite, 0, (), {}, set())
    return destino


def _aplana(destino: Circuit, circuito: Circuit, biblioteca: dict,
            prefijo: str, limite: int, nivel: int, camino: tuple[str, ...],
            mapa_redes: dict[str, str], usado: set[str]) -> None:
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        pines = {p: mapa_redes.get(n, n) for p, n in c.pins.items()}
        if c.type.upper() != BLOCK:
            if prefijo:
                ref = _ref_libre(c.type, usado)
            else:
                ref = c.ref.upper()
                usado.add(ref)
            destino.add(Component(ref, c.type, c.value, pines,
                                  dict(c.parameters), dict(c.metadata)))
            continue
        nombre = str((c.parameters or {}).get("sheet", "")).strip()
        hoja = biblioteca.get(nombre)
        if hoja is None:
            raise EntradaInvalida(
                f"{c.ref}: la hoja {nombre!r} no está en la biblioteca")
        if nombre in camino:
            raise EntradaInvalida(
                f"{c.ref}: ciclo de bloques: {' -> '.join((*camino, nombre))}")
        if nivel + 1 > limite:
            raise EntradaInvalida(
                f"{c.ref}: anidamiento mayor que el límite de profundidad "
                f"({limite}, §7.14)")
        if set(hoja.interfaz) != set(pines):
            raise EntradaInvalida(
                f"{c.ref}: la interfaz no casa con la hoja {nombre!r}")
        sub = f"{prefijo}{c.ref.upper()}_"
        mapa = {nombre_pin: pines[nombre_pin] for nombre_pin in hoja.interfaz}
        for red in hoja.circuito.nets:
            mapa.setdefault(red, f"{sub}{red}")
        _aplana(destino, hoja.circuito, biblioteca, sub, limite, nivel + 1,
                (*camino, nombre), mapa, usado)


def _ref_libre(tipo: str, usado: set[str]) -> str:
    letra = (tipo or "?")[:1].upper()
    n = 1
    while f"{letra}{n}" in usado:
        n += 1
    usado.add(f"{letra}{n}")
    return f"{letra}{n}"


__all__ = ["SubSheet", "LIMITE_PROFUNDIDAD", "subckt_text", "aplanar"]
