# SPDX-License-Identifier: MIT
"""Mapeo de una función a bloques (DL-2, §5.6): multiplexor, decodificador + OR, ROM.

Calcula **qué se conecta** a cada bloque y lo verifica contra la tabla. Dibujar estos
bloques en el editor necesita los componentes MSI (mux, decodificador, ROM), que son
de DL-9; aquí el resultado es una descripción y una expresión equivalente.

- :func:`a_multiplexor`: expansión de Shannon sobre las variables de selección
  elegidas. Cada entrada de datos es la función residual (cofactor), reducida a
  ``0``, ``1``, un literal o su SOP mínima (Quine-McCluskey, con indiferentes).
- :func:`a_decodificador`: decodificador n→2ⁿ con una OR de las salidas de los unos
  (o una NOR de las de los ceros, si son menos: entonces la salida va negada y se
  dice).
- :func:`a_rom`: contenido de una ROM de 2ⁿ palabras (una por fila), varias salidas.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import (
    BoolExpr,
    Const,
    Not,
    Var,
    and_,
    or_,
    to_text,
)
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table
from academic_core.errors import ValidationError

MAX_SELECCION = 6


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_MAPPING: {msg}")


def _check(nombres, unos, indif):
    nombres = tuple(nombres)
    n = len(nombres)
    if not 1 <= n <= MAX_VARIABLES or len(set(nombres)) != n:
        raise _bad(f"de 1 a {MAX_VARIABLES} variables distintas")
    u, d = tuple(sorted(set(unos))), tuple(sorted(set(indif)))
    if any(not 0 <= x < 1 << n for x in u + d) or set(u) & set(d):
        raise _bad("índices fuera de rango o repetidos entre unos e indiferentes")
    return nombres, n, u, d


def _verificar(e: BoolExpr, nombres, unos, indif) -> None:
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    tt = truth_table(e, nombres)
    u, d = set(unos), set(indif)
    for r in range(1 << len(nombres)):
        if r not in d and tt.value(r) != (1 if r in u else 0):
            raise StepVerificationError(f"INTERNAL: el mapeo no reproduce la fila {r}")


# -- multiplexor ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EntradaMux:
    codigo: str          # valores de las variables de selección, p. ej. "01"
    dato: BoolExpr       # función residual: 0, 1, literal o SOP mínima
    tipo: str            # "constante", "literal" o "expresión"


@dataclass(frozen=True)
class MapeoMux:
    nombres: tuple[str, ...]
    seleccion: tuple[str, ...]
    datos: tuple[str, ...]           # variables que quedan en las entradas de datos
    entradas: tuple[EntradaMux, ...]
    expr: BoolExpr                   # Σ (selección)·(dato), verificada

    @property
    def tamano(self) -> str:
        return f"{1 << len(self.seleccion)}:1"

    def explicacion(self) -> str:
        sel = ", ".join(self.seleccion)
        out = [f"Multiplexor {self.tamano} con selección {sel} (expansión de Shannon):"]
        for e in self.entradas:
            out.append(f"  entrada {int(e.codigo, 2)} ({sel} = {e.codigo}): {to_text(e.dato)}"
                       f"   [{e.tipo}]")
        if any(e.tipo == "expresión" for e in self.entradas):
            out.append("Alguna entrada necesita puertas: elige otras variables de selección "
                       "o un multiplexor mayor para que todas sean 0, 1 o un literal.")
        out.append("✔ Verificado contra la tabla de verdad")
        return "\n".join(out)


def a_multiplexor(nombres: Sequence[str], unos: Iterable[int], indiferentes: Iterable[int] = (),
                  seleccion: Sequence[str] | None = None) -> MapeoMux:
    """Función → multiplexor con las variables de ``seleccion`` (por defecto, todas
    menos la última, como en el MUX 4:1 de 3 variables)."""
    nombres, n, u, d = _check(nombres, unos, indiferentes)
    sel = tuple(seleccion) if seleccion is not None else nombres[:-1]
    if not sel or len(sel) > MAX_SELECCION or len(set(sel)) != len(sel) \
            or any(v not in nombres for v in sel):
        raise _bad(f"la selección debe ser de 1 a {MAX_SELECCION} variables distintas de la "
                   "función")
    datos = tuple(v for v in nombres if v not in sel)
    pos = {v: n - 1 - k for k, v in enumerate(nombres)}
    entradas = []
    terminos = []
    for code in range(1 << len(sel)):
        bits = {v: (code >> (len(sel) - 1 - k)) & 1 for k, v in enumerate(sel)}
        ru, rd = [], []
        for j in range(1 << len(datos)):
            r = 0
            for k, v in enumerate(datos):
                r |= ((j >> (len(datos) - 1 - k)) & 1) << pos[v]
            for v, b in bits.items():
                r |= b << pos[v]
            if r in u:
                ru.append(j)
            elif r in d:
                rd.append(j)
        if not datos:
            dato = Const(1) if ru else Const(0)
        else:
            dato = quine_mccluskey(len(datos), ru, rd, nombres=datos).minima.expr
        tipo = ("constante" if isinstance(dato, Const) else
                "literal" if isinstance(dato, Var) or (isinstance(dato, Not)
                                                       and isinstance(dato.arg, Var))
                else "expresión")
        codigo = format(code, f"0{len(sel)}b")
        entradas.append(EntradaMux(codigo, dato, tipo))
        lit = [Var(v) if b else Not(Var(v)) for v, b in bits.items()]
        terminos.append(and_(*lit, dato))
    e = or_(*terminos)
    _verificar(e, nombres, u, d)
    return MapeoMux(nombres, sel, datos, tuple(entradas), e)


# -- decodificador + OR --------------------------------------------------------------------

@dataclass(frozen=True)
class MapeoDecodificador:
    nombres: tuple[str, ...]
    puerta: str                  # "OR" de los unos o "NOR" de los ceros
    salidas: tuple[int, ...]     # salidas del decodificador que entran en la puerta
    expr: BoolExpr

    def explicacion(self) -> str:
        k = len(self.nombres)
        lista = ", ".join(f"D{i}" for i in self.salidas)
        if self.puerta == "OR":
            txt = f"F = OR({lista}): una OR de las salidas de los unos"
        else:
            txt = (f"F = NOR({lista}): hay menos ceros que unos, así que se usa una NOR de las "
                   "salidas de los ceros")
        return (f"Decodificador {k}→{1 << k} (Dᵢ = 1 solo en la fila i) y {txt}.\n"
                "✔ Verificado contra la tabla de verdad")


def a_decodificador(nombres: Sequence[str], unos: Iterable[int],
                    indiferentes: Iterable[int] = ()) -> MapeoDecodificador:
    from academic_core.domain.digital.boolean.canonical import minterm
    nombres, n, u, d = _check(nombres, unos, indiferentes)
    if n > MAX_SELECCION:
        raise _bad(f"decodificador de como mucho {MAX_SELECCION} entradas")
    ceros = tuple(i for i in range(1 << n) if i not in u and i not in d)
    if len(ceros) < len(u):
        e = Not(or_(*(minterm(i, nombres) for i in ceros))) if ceros else Const(1)
        m = MapeoDecodificador(nombres, "NOR", ceros, e)
    else:
        e = or_(*(minterm(i, nombres) for i in u))
        m = MapeoDecodificador(nombres, "OR", u, e)
    _verificar(e, nombres, u, d)
    return m


# -- ROM -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class MapeoROM:
    nombres: tuple[str, ...]
    salidas: tuple[str, ...]
    palabras: tuple[str, ...]        # una cadena de bits por dirección (salida 1ª a la izq.)
    indiferentes_a_0: int

    @property
    def tamano(self) -> str:
        return f"{len(self.palabras)} × {len(self.salidas)} bits"

    def explicacion(self) -> str:
        cab = f"ROM de {self.tamano}: dirección = {''.join(self.nombres)}, " \
              f"palabra = {''.join(self.salidas)}"
        filas = [f"  {format(i, f'0{len(self.nombres)}b')}  →  {w}"
                 for i, w in enumerate(self.palabras)]
        nota = ([f"Los indiferentes ({self.indiferentes_a_0}) se graban como 0."]
                if self.indiferentes_a_0 else [])
        return "\n".join([cab, *filas, *nota])


def a_rom(nombres: Sequence[str],
          funciones: Sequence[tuple[str, Iterable[int], Iterable[int]]]) -> MapeoROM:
    """Contenido de la ROM (tabla → memoria); varias salidas forman la palabra."""
    nombres = tuple(nombres)
    n = len(nombres)
    if not 1 <= n <= 12:
        raise _bad("la ROM admite de 1 a 12 bits de dirección")
    if not funciones:
        raise _bad("hace falta al menos una salida")
    datos = []
    nd = 0
    for nombre, unos, indif in funciones:
        _, _, u, d = _check(nombres, unos, indif)
        datos.append((nombre, set(u)))
        nd += len(d)
    palabras = tuple("".join("1" if i in u else "0" for _, u in datos) for i in range(1 << n))
    return MapeoROM(nombres, tuple(nm for nm, _ in datos), palabras, nd)


__all__ = ["MAX_SELECCION", "EntradaMux", "MapeoDecodificador", "MapeoMux", "MapeoROM",
           "a_decodificador", "a_multiplexor", "a_rom"]
