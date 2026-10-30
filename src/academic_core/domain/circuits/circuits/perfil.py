# SPDX-License-Identifier: MIT
"""CI-1 (§4.2, fase 1): clasificar el circuito antes de resolverlo.

El perfil dice qué hay (nudos, ramas, fuentes, dependientes, reactivos),
qué se pide y qué coste aproximado tiene cada familia de métodos. Es
inmutable y no resuelve nada: solo mira.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.engineering.circuit import Circuit
from academic_core.domain.engineering.circuits.metodo_comun import (
    LINEALES, halla_ref,
)

#: objetivos que entiende CI-1
OBJETIVOS = ("DC_OP", "THEVENIN", "NORTON", "APORTES")


@dataclass(frozen=True)
class Perfil:
    """Fotografía del problema (fase CLASSIFY)."""

    ref: str
    nodos: tuple          # no referencia, ordenados
    n_ramas: int          # ramas de dos pines
    n_fuentes_v: int = 0
    n_fuentes_i: int = 0
    refs_v: tuple = ()
    refs_i: tuple = ()
    dependientes: tuple = ()   # E, G, H, F
    opamps: tuple = ()
    trafos: tuple = ()
    reactivos: tuple = ()      # C, L (van a CI-2, no aquí)
    nolineales: tuple = ()     # D, Q, M, J (van a CI-9 / Newton)
    n_mallas: int = 0          # E − V + componentes conexas (2 pines)
    objetivo: str = "DC_OP"
    puerto: tuple | None = None

    @property
    def lineal(self) -> bool:
        return not self.reactivos and not self.nolineales

    @property
    def coste_nodal(self) -> int:
        return len(self.nodos)

    @property
    def coste_mna(self) -> int:
        return len(self.nodos) + self.n_fuentes_v + len(self.dependientes)


def clasifica(circuito: Circuit, objetivo: str = "DC_OP",
              puerto: tuple | None = None) -> Perfil:
    """Mira el circuito y devuelve su perfil, sin resolver nada."""
    from academic_core.domain.engineering.circuits.contrato import (
        EntradaInvalida,
    )
    if objetivo not in OBJETIVOS:
        raise EntradaInvalida(
            f"objetivo {objetivo!r}; los objetivos son "
            f"{', '.join(OBJETIVOS)}")
    if not circuito.components:
        raise EntradaInvalida("circuito vacío: no hay nada que resolver")
    ref = halla_ref(circuito)
    if objetivo in ("THEVENIN", "NORTON"):
        if puerto is None or len(puerto) != 2:
            raise EntradaInvalida(
                "Thevenin/Norton necesitan el puerto (dos nudos)")
        for nudo in puerto:
            if nudo not in circuito.nets:
                raise EntradaInvalida(
                    f"el puerto pide el nudo {nudo!r}, que no existe")
        if puerto[0] == puerto[1]:
            raise EntradaInvalida("el puerto tiene los dos terminales iguales")
    tipos: dict[str, list[str]] = {}
    for c in circuito.components:
        tipos.setdefault(c.type.upper(), []).append(c.ref.upper())
    nodos = tuple(sorted(n for n in circuito.nets if n != ref))
    dos_pines = sum(1 for c in circuito.components
                    if c.type.upper() in ("R", "C", "L", "V", "I", "D",
                                          "E", "G", "H", "F"))
    # E − V + C sobre el grafo de dos pines (union-find determinista)
    padre = {}

    def raiz(x):
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    for c in circuito.components:
        if c.type.upper() in ("R", "C", "L", "V", "I", "D",
                              "E", "G", "H", "F"):
            redes = list(c.pins.values())
            if len(redes) >= 2 and redes[0] != redes[1]:
                for nudo in (redes[0], redes[1]):
                    padre.setdefault(nudo, nudo)
                padre[raiz(redes[0])] = raiz(redes[1])
    comp = len({raiz(n) for n in padre}) if padre else 0
    n_mallas = dos_pines - len(padre) + comp if padre else 0
    return Perfil(
        ref=ref, nodos=nodos, n_ramas=dos_pines,
        n_fuentes_v=len(tipos.get("V", [])),
        n_fuentes_i=len(tipos.get("I", [])),
        refs_v=tuple(sorted(tipos.get("V", []))),
        refs_i=tuple(sorted(tipos.get("I", []))),
        dependientes=tuple(sorted(
            r for t in ("E", "G", "H", "F") for r in tipos.get(t, []))),
        opamps=tuple(sorted(tipos.get("O", []))),
        trafos=tuple(sorted(tipos.get("T", []))),
        reactivos=tuple(sorted(
            r for t in ("C", "L") for r in tipos.get(t, []))),
        nolineales=tuple(sorted(
            r for t in ("D", "Q", "M", "J") for r in tipos.get(t, []))),
        n_mallas=n_mallas, objetivo=objetivo,
        puerto=tuple(puerto) if puerto else None)


__all__ = ["OBJETIVOS", "Perfil", "clasifica"]
