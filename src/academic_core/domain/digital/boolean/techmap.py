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
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import lineas as _lineas
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.bool.techmap.1_variables_distintas": "de 1 a {max_variables} variables distintas",
    "dd.bool.techmap.indices_fuera_rango_repetidos": "índices fuera de rango o repetidos entre unos e indiferentes",
    "dd.bool.techmap.mapeo_no_reproduce_fila": "el mapeo no reproduce la fila {r}",
    "dd.bool.techmap.multiplexor_seleccion_expansion_shannon": "Multiplexor {tamano} con selección {sel} (expansión de "
                                                               "Shannon):",
    "dd.bool.techmap.alguna_entrada_necesita_puertas": "Alguna entrada necesita puertas: elige otras variables de "
                                                       "selección o un multiplexor mayor para que todas sean 0, 1 o un "
                                                       "literal.",
    "dd.bool.techmap.verificado_contra_tabla_verdad": "✔ Verificado contra la tabla de verdad",
    "dd.bool.techmap.seleccion_debe_ser_1": "la selección debe ser de 1 a {max_seleccion} variables distintas de la "
                                            "función",
    "dd.bool.techmap.f_or_or_salidas": "F = OR({lista}): una OR de las salidas de los unos",
    "dd.bool.techmap.f_nor_hay_menos": "F = NOR({lista}): hay menos ceros que unos, así que se usa una NOR de las "
                                       "salidas de los ceros",
    "dd.bool.techmap.decodificador_di_1_solo": "Decodificador {k}→{v} (Dᵢ = 1 solo en la fila i) y {txt}.\n✔ "
                                               "Verificado contra la tabla de verdad",
    "dd.bool.techmap.decodificador_como_mucho_entradas": "decodificador de como mucho {max_seleccion} entradas",
    "dd.bool.techmap.indiferentes_graban_como_0": "Los indiferentes ({indiferentes_a_0}) se graban como 0.",
    "dd.bool.techmap.rom_admite_1_12": "la ROM admite de 1 a 12 bits de dirección",
    "dd.bool.techmap.hace_falta_menos_salida": "hace falta al menos una salida",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.techmap.a.rom_direccion_palabra": "ROM de {tamano}: dirección = {v}, palabra = {v2}",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.bool.techmap.b.entrada": "  entrada {v} ({sel} = {codigo}): {v2}   [{tipo}]",
    "dd.bool.techmap.b.bits": "{n} × {n2} bits",
    "dd.bool.techmap.w.constante": "constante",
    "dd.bool.techmap.w.literal": "literal",
    "dd.bool.techmap.w.expresion": "expresión",
}
registrar(TEXTOS)

#: el tipo de una entrada de datos del multiplexor, con plantilla para mostrarlo
_TIPO_ENTRADA = {"constante": "dd.bool.techmap.w.constante", "literal": "dd.bool.techmap.w.literal",
                 "expresión": "dd.bool.techmap.w.expresion"}

MAX_SELECCION = 6


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_MAPPING: {msg}"), msg)


def _check(nombres, unos, indif):
    nombres = tuple(nombres)
    n = len(nombres)
    if not 1 <= n <= MAX_VARIABLES or len(set(nombres)) != n:
        raise _bad(_m("dd.bool.techmap.1_variables_distintas", max_variables=_v(MAX_VARIABLES)))
    u, d = tuple(sorted(set(unos))), tuple(sorted(set(indif)))
    if any(not 0 <= x < 1 << n for x in u + d) or set(u) & set(d):
        raise _bad(_m("dd.bool.techmap.indices_fuera_rango_repetidos"))
    return nombres, n, u, d


def _verificar(e: BoolExpr, nombres, unos, indif) -> None:
    from academic_core.domain.digital.boolean.canonical import StepVerificationError
    tt = truth_table(e, nombres)
    u, d = set(unos), set(indif)
    for r in range(1 << len(nombres)):
        if r not in d and tt.value(r) != (1 if r in u else 0):
            raise _err(StepVerificationError, "INTERNAL", _m("dd.bool.techmap.mapeo_no_reproduce_fila", r=_v(r)))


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
        out = [_m("dd.bool.techmap.multiplexor_seleccion_expansion_shannon", tamano=_v(self.tamano), sel=_v(sel))]
        for e in self.entradas:
            out.append(_m("dd.bool.techmap.b.entrada", v=_v(int(e.codigo, 2)), sel=_v(sel), codigo=_v(e.codigo),
                          v2=_v(to_text(e.dato)), tipo=_m(_TIPO_ENTRADA[e.tipo])))
        if any(e.tipo == "expresión" for e in self.entradas):
            out.append(_m("dd.bool.techmap.alguna_entrada_necesita_puertas"))
        out.append(_m("dd.bool.techmap.verificado_contra_tabla_verdad"))
        return _lineas(out)


def a_multiplexor(nombres: Sequence[str], unos: Iterable[int], indiferentes: Iterable[int] = (),
                  seleccion: Sequence[str] | None = None) -> MapeoMux:
    """Función → multiplexor con las variables de ``seleccion`` (por defecto, todas
    menos la última, como en el MUX 4:1 de 3 variables)."""
    nombres, n, u, d = _check(nombres, unos, indiferentes)
    sel = tuple(seleccion) if seleccion is not None else nombres[:-1]
    if not sel or len(sel) > MAX_SELECCION or len(set(sel)) != len(sel) \
            or any(v not in nombres for v in sel):
        raise _bad(_m("dd.bool.techmap.seleccion_debe_ser_1", max_seleccion=_v(MAX_SELECCION)))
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
            txt = _m("dd.bool.techmap.f_or_or_salidas", lista=_v(lista))
        else:
            txt = (_m("dd.bool.techmap.f_nor_hay_menos", lista=_v(lista)))
        return (_m("dd.bool.techmap.decodificador_di_1_solo", k=_v(k), v=_v(1 << k), txt=_v(txt)))


def a_decodificador(nombres: Sequence[str], unos: Iterable[int],
                    indiferentes: Iterable[int] = ()) -> MapeoDecodificador:
    from academic_core.domain.digital.boolean.canonical import minterm
    nombres, n, u, d = _check(nombres, unos, indiferentes)
    if n > MAX_SELECCION:
        raise _bad(_m("dd.bool.techmap.decodificador_como_mucho_entradas", max_seleccion=_v(MAX_SELECCION)))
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
        return _m("dd.bool.techmap.b.bits", n=_v(len(self.palabras)), n2=_v(len(self.salidas)))

    def explicacion(self) -> str:
        cab = _m("dd.bool.techmap.a.rom_direccion_palabra", tamano=_v(self.tamano), v=_v(''.join(self.nombres)),
                 v2=_v(''.join(self.salidas)))
        filas = [f"  {format(i, f'0{len(self.nombres)}b')}  →  {w}"
                 for i, w in enumerate(self.palabras)]
        nota = ([_m("dd.bool.techmap.indiferentes_graban_como_0", indiferentes_a_0=_v(self.indiferentes_a_0))]
                if self.indiferentes_a_0 else [])
        return _lineas([cab, *filas, *nota])


def a_rom(nombres: Sequence[str],
          funciones: Sequence[tuple[str, Iterable[int], Iterable[int]]]) -> MapeoROM:
    """Contenido de la ROM (tabla → memoria); varias salidas forman la palabra."""
    nombres = tuple(nombres)
    n = len(nombres)
    if not 1 <= n <= 12:
        raise _bad(_m("dd.bool.techmap.rom_admite_1_12"))
    if not funciones:
        raise _bad(_m("dd.bool.techmap.hace_falta_menos_salida"))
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
