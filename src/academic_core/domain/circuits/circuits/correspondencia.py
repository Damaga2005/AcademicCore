# SPDX-License-Identifier: MIT
"""Ola 50 (§6.8.2): correspondencia ``M0 → Mx`` para la comparación lado a lado.

La comparación lado a lado (``M0 | Mx``) pone el original a la izquierda y el
transformado a la derecha. La **flecha de correspondencia** (opcional en el
spec) une cada pieza del transformado con la pieza o piezas del original de las
que sale. Este módulo calcula **solo** esa correspondencia, sin Qt.

Se deduce **recorriendo los pasos certificados** (:func:`dibujo.pasos`), que
son estados completos: entre dos pasos consecutivos, las refs que el paso crea
(``destinos``) heredan la procedencia de la sustituida (``origen``).

- **Sustitución colectiva.** Thévenin cambia la red entera por ``Vth`` y
  ``Rth``: su ``origen`` (``red``) no es una pieza. Cada ref nueva hereda
  entonces la procedencia de **todo** lo que el paso hace desaparecer o
  reescribe, y la flecha se marca ``colectiva``.
- **Cambio en el sitio.** Una pieza que conserva su ref pero cambia (una fuente
  que se apaga, ``V → V/s``) apunta a sí misma con ``cambia = True``.
- **Sin destino.** Lo que se abre, se cortocircuita sin sustituto o se elimina
  no tiene flecha: va en ``sin_destino``.

Falla cerrado (``EntradaInvalida``): una pieza del transformado sin
procedencia, o una sustitución colectiva que no hace desaparecer nada, no se
dibuja como si tuviera origen.

El oráculo de las pruebas es el grafo transformado de §6.4
(:mod:`grafo_transformado`), que deduce la procedencia por otro camino: de las
``Sustitucion`` del modo, no del recorrido de los estados.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


@dataclass(frozen=True)
class Flecha:
    """Una flecha de correspondencia: pieza del original → pieza del transformado."""

    origen: str
    destino: str
    regla: str = ""
    cambia: bool = True
    colectiva: bool = False


@dataclass(frozen=True)
class Correspondencia:
    """Todas las flechas de ``M0`` a ``Mx`` y lo que no tiene destino."""

    flechas: tuple = ()
    sin_destino: tuple = ()

    def desde(self, ref: str) -> tuple:
        r = ref.upper()
        return tuple(f for f in self.flechas if f.origen == r)

    def hacia(self, ref: str) -> tuple:
        r = ref.upper()
        return tuple(f for f in self.flechas if f.destino == r)

    def cambios(self) -> tuple:
        """Solo las flechas de lo que cambió (lo intacto ocupa el mismo sitio)."""
        return tuple(f for f in self.flechas if f.cambia)


def _refs(circuito) -> list:
    return [c.ref.upper() for c in circuito.components]


def correspondencia(pasos) -> Correspondencia:
    """La correspondencia del primer paso (``M0``) al último (``Mx``)."""
    pasos = tuple(pasos or ())
    if not pasos:
        raise EntradaInvalida("sin pasos no hay correspondencia")
    originales = _refs(pasos[0].circuito)
    linaje: dict = {r: frozenset((r,)) for r in originales}
    info: dict = {r: ("", False, False) for r in originales}   # regla, cambia, colectiva
    previo = originales
    for p in pasos[1:]:
        ahora = _refs(p.circuito)
        destinos = [d.upper() for d in (p.destinos or ())]
        origen = (p.origen or "").upper()
        set_ahora = set(ahora)
        if origen and destinos:
            if origen in linaje and origen in previo:
                base, colectiva = linaje[origen], False
            else:
                # sustitución colectiva: hereda todo lo que el paso quita o reescribe
                quedan = set_ahora - set(destinos)
                base = frozenset().union(*(linaje[r] for r in previo
                                           if r not in quedan and r in linaje))
                colectiva = True
                if not base:
                    raise EntradaInvalida(
                        f"paso {p.indice}: la sustitución de {p.origen!r} no "
                        f"quita ninguna pieza; su procedencia no consta")
            for r in [r for r in previo if r not in set_ahora]:
                linaje.pop(r, None)
                info.pop(r, None)
            for d in destinos:
                linaje[d] = base
                info[d] = (p.regla or "", True, colectiva)
        else:
            for r in [r for r in previo if r not in set_ahora]:
                linaje.pop(r, None)
                info.pop(r, None)
            if origen and origen in set_ahora and origen in linaje:
                info[origen] = (p.regla or "", True, info[origen][2])
        huerfanas = [r for r in ahora if r not in linaje]
        if huerfanas:
            raise EntradaInvalida(
                f"paso {p.indice}: {', '.join(huerfanas)} aparece sin "
                f"procedencia; no se dibuja una correspondencia que no consta")
        previo = ahora
    flechas = []
    for d in previo:
        regla, cambia, colectiva = info[d]
        for o in sorted(linaje[d]):
            flechas.append(Flecha(o, d, regla, cambia, colectiva))
    con_destino = {f.origen for f in flechas}
    sin = tuple(r for r in originales if r not in con_destino)
    return Correspondencia(tuple(flechas), sin)


__all__ = ["Flecha", "Correspondencia", "correspondencia"]
