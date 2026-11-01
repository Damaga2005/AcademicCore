# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Ayudas» y §7.11: paleta de órdenes, búsqueda y árbol.

Funciones puras sobre el `Circuit` canónico; la UI solo las llama.

* `orden_paleta(texto)`: lo que se escribe en la paleta `/` (`r`, `c`, `l`,
  `d`, `q`, `m`, `a`, `v`, `i`, `gnd`, `net`, `port` de §7.11, más los
  nombres en castellano de la biblioteca) → qué hacer.
* `sugerencias(prefijo)`: el autocompletado de esa paleta.
* `busca(circuito, texto)`: piezas por referencia, tipo, red o **valor**
  (`4k7` encuentra la resistencia de 4,7 kΩ aunque esté escrita `4700 ohm`:
  se compara la magnitud, no el texto).
* `arbol(circuito, biblioteca)`: la jerarquía de hojas como líneas sangradas.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.editor import BIBLIO

#: atajos de §7.11 → (acción, argumento)
_ATAJOS = {
    "r": ("colocar", "R"), "c": ("colocar", "C"), "l": ("colocar", "L"),
    "d": ("colocar", "D"), "q": ("colocar", "Q"), "m": ("colocar", "M"),
    "j": ("colocar", "J"), "a": ("colocar", "O"), "o": ("colocar", "O"),
    "v": ("colocar", "V"), "i": ("colocar", "I"), "e": ("colocar", "E"),
    "g": ("colocar", "G"), "h": ("colocar", "H"), "f": ("colocar", "F"),
    "t": ("colocar", "T"),
    "gnd": ("herramienta", "ground"), "tierra": ("herramienta", "ground"),
    "w": ("herramienta", "wire"), "cable": ("herramienta", "wire"),
    "net": ("etiqueta", ""), "red": ("etiqueta", ""),
    "port": ("no_disponible", ("el laboratorio no tiene elemento «puerto»: el puerto "
                               "de Thévenin o de dos puertos se elige en «Thévenin/Norton…»")),
}


def _sin_tildes(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s)
                   if unicodedata.category(ch) != "Mn").lower().strip()


def _entradas() -> dict[str, tuple[str, str]]:
    out = dict(_ATAJOS)
    for tipo, ficha in BIBLIO.items():
        out.setdefault(_sin_tildes(ficha.nombre), ("colocar", tipo))
    return out


def orden_paleta(texto: str) -> tuple[str, str] | None:
    """Lo que hace la paleta con `texto` (o `None` si no es nada conocido).

    Acciones: `colocar` (tipo), `herramienta` (`wire`/`ground`),
    `etiqueta` (nombrar una red) y `no_disponible` (con el motivo).
    """
    t = _sin_tildes(texto)
    if not t:
        return None
    entradas = _entradas()
    if t in entradas:
        return entradas[t]
    candidatas = [k for k in entradas if k.startswith(t) and len(t) >= 3]
    acciones = {entradas[k] for k in candidatas}
    return acciones.pop() if len(acciones) == 1 else None


def sugerencias(prefijo: str, maximo: int = 10) -> list[str]:
    """Autocompletado de la paleta: las entradas que empiezan por `prefijo`."""
    t = _sin_tildes(prefijo)
    claves = sorted(_entradas(), key=lambda k: (len(k), k))
    return [k for k in claves if k.startswith(t)][:maximo]


@dataclass(frozen=True)
class Coincidencia:
    ref: str
    por: str          # "referencia" | "tipo" | "red" | "valor"
    detalle: str


def _valor_buscado(texto: str):
    """El texto como número en unidades base (`4k7` → 4700), o `None`.

    Se prueba con cada unidad del laboratorio; vale el primer lector que lo
    acepte. Se compara solo el número (no la dimensión): `4k7` encuentra
    tanto 4,7 kΩ como 4,7 kV, que es lo que se espera de una búsqueda.
    """
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
        magnitud,
    )
    for unidad in ("ohm", "F", "H", "V", "A", "S", "1"):
        try:
            return magnitud(texto, unidad, "búsqueda").to_base()
        except (EntradaInvalida, ValueError, ArithmeticError):
            continue
    return None


def busca(circuito: Circuit, texto: str) -> list[Coincidencia]:
    """Piezas que casan con `texto`, en orden de referencia."""
    t = (texto or "").strip()
    if not t:
        return []
    tl = _sin_tildes(t)
    valor = _valor_buscado(t)
    out: list[Coincidencia] = []
    for c in sorted(circuito.components, key=lambda x: x.ref.upper()):
        tipo = c.type.upper()
        nombre = BIBLIO[tipo].nombre if tipo in BIBLIO else tipo
        if c.ref.upper() == t.upper() or c.ref.upper().startswith(t.upper()) and len(t) >= 2:
            out.append(Coincidencia(c.ref, "referencia", c.ref))
        elif tl == tipo.lower() or (len(tl) >= 3 and tl in _sin_tildes(nombre)):
            out.append(Coincidencia(c.ref, "tipo", nombre))
        elif any(tl == _sin_tildes(n) for n in c.pins.values()):
            red = next(n for n in c.pins.values() if _sin_tildes(n) == tl)
            out.append(Coincidencia(c.ref, "red", red))
        elif valor is not None and c.value is not None and \
                c.value.to_base() == Decimal(valor):
            out.append(Coincidencia(c.ref, "valor", c.value.format()))
    return out


def arbol(circuito: Circuit, biblioteca: dict | None = None, limite: int = 16) -> list[str]:
    """La jerarquía como líneas sangradas: piezas y, dentro de cada bloque, su hoja."""
    biblioteca = biblioteca or {}
    lineas: list[str] = [f"{circuito.name or 'circuito'} ({len(circuito.components)} piezas)"]

    def baja(c: Circuit, nivel: int, pila: tuple) -> None:
        for comp in sorted(c.components, key=lambda x: x.ref.upper()):
            sangria = "  " * nivel
            if comp.type.upper() == "X":
                hoja = str((comp.parameters or {}).get("sheet", ""))
                lineas.append(f"{sangria}├ {comp.ref} → bloque «{hoja}»")
                if hoja in pila:
                    lineas.append(f"{sangria}  ✘ ciclo: {' → '.join(pila + (hoja,))}")
                    continue
                if nivel >= limite:
                    lineas.append(f"{sangria}  … más de {limite} niveles")
                    continue
                sub = biblioteca.get(hoja)
                if sub is None:
                    lineas.append(f"{sangria}  ✘ hoja «{hoja}» no está en la biblioteca")
                    continue
                interior = getattr(sub, "circuito", sub)
                baja(interior, nivel + 1, pila + (hoja,))
            else:
                valor = comp.value.format() if comp.value is not None else ""
                redes = " – ".join(comp.pins.values())
                lineas.append(f"{sangria}├ {comp.ref} {valor} ({redes})".replace("  (", " ("))

    baja(circuito, 1, ())
    return lineas


__all__ = ["Coincidencia", "arbol", "busca", "orden_paleta", "sugerencias"]
