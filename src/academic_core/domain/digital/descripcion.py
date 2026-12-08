# SPDX-License-Identifier: MIT
"""Descripción textual de un esquema digital para lectores de pantalla (DL-13, §16.1).

Una línea por elemento, en el orden del diseño, con sus entradas (de dónde viene cada pin)
y sus salidas (a qué pines van), como pide §16.1:

    Puerta AND «and1»: entrada 0 desde «A», entrada 1 desde «B»; salida a «or1» entrada 0.

Con ``valor(ref)`` (modo en vivo) se añade lo que vale cada salida y cada entrada del
circuito, con su nombre en palabras («vale 1», «vale X, desconocido», «vale Z, en alta
impedancia»). Solo describe lo que hay en el diseño; no simula ni comprueba nada.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from academic_core.domain.digital import esquema as E
from academic_core.domain.digital.drc import FLIPFLOPS, GATES, TRISTATE, pines_biestable

#: Lo que se dice de cada valor que no es 0/1 (§16.1: no solo por color).
VALORES_RAROS = {"X": "X, desconocido", "Z": "Z, en alta impedancia",
                 "U": "U, sin inicializar", "?": "desconocido"}
VISTAS = {"sonda": "", "led": "LED", "barra": "barra de LED", "7seg": "visor de 7 segmentos",
          "hex": "visor hexadecimal", "matriz": "matriz de LED"}
BIESTABLES = {"DFF": "Biestable D", "TFF": "Biestable T", "JKFF": "Biestable JK",
              "SRFF": "Biestable SR", "DLATCH": "Latch D"}


def texto_valor(v) -> str | None:
    """Un valor en vivo en palabras: ``1``, ``0``, ``Ah (10)`` en un bus, ``X, desconocido``."""
    if v is None:
        return None
    if isinstance(v, str):
        return VALORES_RAROS.get(v, v)
    if isinstance(v, bool):
        v = int(v)
    return str(v) if v in (0, 1) else f"{v:X}h ({v})"


def _bits(e: Mapping) -> str:
    w = E.anchura(e)
    return f" de {w} bits" if w > 1 else ""


def nombre(eid: str, e: Mapping) -> str:
    """«Puerta AND «and1»», «Entrada «A» de 4 bits», «Biestable D «ff1»»…"""
    t = e.get("type")
    if t == E.INPUT:
        return f"Entrada «{eid}»{_bits(e)}"
    if t == E.OUTPUT:
        vista = VISTAS.get(e.get("vista", "sonda"), "")
        return f"Salida «{eid}»{_bits(e)}" + (f" ({vista})" if vista else "")
    if t in ("CONST0", "CONST1"):
        return f"Constante {t[-1]} «{eid}»"
    if t in GATES:
        od = " de drenador abierto" if e.get("od") is True else ""
        return f"Puerta {t} «{eid}»{od}"
    if t in TRISTATE:
        nivel = "alto" if t == "BUFIF1" else "bajo"
        return f"Buffer de tres estados «{eid}», habilitado a nivel {nivel}"
    if t in FLIPFLOPS:
        return f"{BIESTABLES.get(t, 'Biestable')} «{eid}»"
    if t == E.PULLUP:
        return f"Resistencia de pull-up «{eid}»"
    if t == E.LABEL:
        return f"Etiqueta «{eid}» de la red «{e.get('net', '')}»"
    if t == E.SPLIT:
        return f"Separador de bus «{eid}»{_bits(e)}"
    if t == E.JOIN:
        return f"Unión de bus «{eid}»{_bits(e)}"
    if t == E.NOTE:
        return f"Nota «{eid}»: «{e.get('text', '')}»"
    if t == E.MSI:
        return f"Componente {e.get('componente', 'MSI')} «{eid}»"
    if t == E.SUB:
        inn = E.interior(e)
        titulo = inn.titulo if isinstance(inn, E.Interior) else ""
        return f"Subcircuito «{eid}»" + (f" ({titulo})" if titulo else "")
    return f"Elemento {t} «{eid}»"


def nombres_entradas(e: Mapping) -> tuple[str, ...]:
    """Nombre de cada pin de entrada: «entrada 0», «D», «CLK», «dato», «habilitación»…"""
    t = e.get("type")
    n = E.num_pines(e)
    if t in FLIPFLOPS:
        ps = pines_biestable(e)
        return tuple("EN" if p == "CLK" and t == "DLATCH" else p for p in ps)
    if t in TRISTATE:
        return ("dato", "habilitación")
    if t in E.BLOQUES:
        inn = E.interior(e)
        if isinstance(inn, E.Interior):
            return tuple(nm for nm, _w, _b in inn.entradas)
    if t == E.JOIN:
        return tuple(f"bit {k}" for k in range(n))
    if t in (E.OUTPUT, E.LABEL, E.SPLIT, E.PULLUP) or n == 1:
        return ("entrada",)
    return tuple(f"entrada {k}" for k in range(n))


def nombre_salida(elements: Mapping[str, Mapping], ref: str) -> str:
    """La salida ``ref`` (``id`` o ``id.k``) dicha en palabras: «A», «u1 salida S»…"""
    base, _, k = ref.partition(".")
    e = elements.get(base, {})
    if not k:
        return f"«{base}»"
    if e.get("type") in E.BLOQUES:
        inn = E.interior(e)
        if isinstance(inn, E.Interior) and int(k) < len(inn.salidas):
            return f"«{base}» salida {inn.salidas[int(k)][0]}"
    return f"«{base}» bit {k}"


def _pin_destino(elements: Mapping[str, Mapping], d: str, p: int) -> str:
    e = elements.get(d, {})
    ns = nombres_entradas(e) if e else ()
    if len(ns) == 1 and p == 0:
        return f"«{d}»"                              # un solo pin: no hace falta decirlo
    pin = ns[p] if 0 <= p < len(ns) else f"entrada {p}"
    return f"«{d}» {pin}"


def describir(elements: Mapping[str, Mapping], wires: Iterable[tuple[str, str, int]],
              valor: Callable[[str], object] | None = None) -> tuple[str, ...]:
    """Una línea por elemento (orden del diseño): qué es, de dónde vienen sus entradas,
    adónde van sus salidas y, con ``valor``, cuánto vale cada salida."""
    wires = list(wires)
    fuente = {(d, p): s for s, d, p in wires}
    destinos: dict[str, list[tuple[str, int]]] = {}
    for s, d, p in wires:
        destinos.setdefault(s, []).append((d, p))
    out = []
    for eid, e in elements.items():
        partes = []
        ns = nombres_entradas(e) if E.num_pines(e) else ()
        if ns:
            ent = []
            for p, pin in enumerate(ns):
                s = fuente.get((eid, p))
                if s is None and e.get("type") == E.LABEL:
                    ent.append(f"toma la señal de la red «{e.get('net', '')}»")
                    continue
                if s is None:
                    ent.append(f"{pin} sin conectar")
                    continue
                v = texto_valor(valor(s)) if valor is not None else None
                ent.append(f"{pin} desde {nombre_salida(elements, s)}"
                           + (f" (vale {v})" if v is not None else ""))
            partes.append(", ".join(ent))
        refs = [r for r in destinos if r == eid or r.startswith(eid + ".")]
        if e.get("type") not in (E.OUTPUT, E.NOTE, E.PULLUP):
            sal = []
            for r in sorted(refs, key=lambda r: (len(r), r)):
                quien = "salida" if r == eid else nombre_salida(elements, r).split("» ", 1)[-1]
                a = ", ".join(_pin_destino(elements, d, p) for d, p in destinos[r])
                sal.append(f"{quien} a {a}")
            if not refs and e.get("type") not in E.WIRING:
                sal.append("salida sin conectar")
            if valor is not None:
                v = texto_valor(valor(eid))
                if v is not None and e.get("type") not in E.BLOQUES:
                    sal.append(f"vale {v}")
            if sal:
                partes.append("; ".join(sal))
        out.append(nombre(eid, e) + (": " + "; ".join(partes) if partes else "") + ".")
    return tuple(out)


def resumen(elements: Mapping[str, Mapping], wires: Iterable) -> str:
    """Una frase: cuántos elementos de cada clase y cuántas conexiones."""
    cuenta = {"entradas": 0, "salidas": 0, "puertas": 0, "biestables": 0, "otros": 0}
    singular = {"entradas": "entrada", "salidas": "salida", "puertas": "puerta",
                "biestables": "biestable", "otros": "otro"}
    for e in elements.values():
        t = e.get("type")
        k = ("entradas" if t == E.INPUT else "salidas" if t == E.OUTPUT else
             "puertas" if t in GATES or t in TRISTATE else
             "biestables" if t in FLIPFLOPS else "otros")
        cuenta[k] += 1
    n = len(list(wires))
    if not elements:
        return "Circuito vacío."
    partes = [f"{v} {k if v != 1 else singular[k]}" for k, v in cuenta.items() if v]
    el = "elemento" if len(elements) == 1 else "elementos"
    return (f"Circuito con {len(elements)} {el} ({', '.join(partes)}) y {n} "
            f"conexion{'es' if n != 1 else ''}.")


__all__ = ["VALORES_RAROS", "describir", "nombre", "nombre_salida", "nombres_entradas",
           "resumen", "texto_valor"]
