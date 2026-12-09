# SPDX-License-Identifier: MIT
"""Descripción textual de un esquema digital para lectores de pantalla (DL-13, §16.1).

Una línea por elemento, en el orden del diseño, con sus entradas (de dónde viene cada pin)
y sus salidas (a qué pines van), como pide §16.1:

    Puerta AND «and1»: entrada 0 desde «A», entrada 1 desde «B»; salida a «or1» entrada 0.

Con ``valor(ref)`` (modo en vivo) se añade lo que vale cada salida y cada entrada del
circuito, con su nombre en palabras («vale 1», «vale X, desconocido», «vale Z, en alta
impedancia»). Solo describe lo que hay en el diseño; no simula ni comprueba nada.

Los textos son plantillas de ``TEXTOS`` (español). Cada función acepta ``textos``: otro juego
con las mismas claves, que la interfaz saca de su catálogo para el idioma en uso (DL-13 corte
16). El dominio no depende de la interfaz.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping

from academic_core.domain.digital import esquema as E
from academic_core.domain.digital.drc import FLIPFLOPS, GATES, TRISTATE, pines_biestable

#: plantillas en español; los campos van entre llaves
TEXTOS: dict[str, str] = {
    # valores en vivo (§16.1: no solo por color)
    "valor.X": "X, desconocido",
    "valor.Z": "Z, en alta impedancia",
    "valor.U": "U, sin inicializar",
    "valor.?": "desconocido",
    "valor.bus": "{hex}h ({dec})",
    # vistas de una salida
    "vista.led": "LED",
    "vista.barra": "barra de LED",
    "vista.7seg": "visor de 7 segmentos",
    "vista.hex": "visor hexadecimal",
    "vista.matriz": "matriz de LED",
    # biestables
    "biestable.DFF": "Biestable D",
    "biestable.TFF": "Biestable T",
    "biestable.JKFF": "Biestable JK",
    "biestable.SRFF": "Biestable SR",
    "biestable.DLATCH": "Latch D",
    "biestable.otro": "Biestable",
    # nombre de cada elemento
    "bits": " de {w} bits",
    "entrada": "Entrada «{id}»{bits}",
    "salida": "Salida «{id}»{bits}",
    "salida_vista": "Salida «{id}»{bits} ({vista})",
    "constante": "Constante {v} «{id}»",
    "puerta": "Puerta {tipo} «{id}»",
    "puerta_od": "Puerta {tipo} «{id}» de drenador abierto",
    "buffer_alto": "Buffer de tres estados «{id}», habilitado a nivel alto",
    "buffer_bajo": "Buffer de tres estados «{id}», habilitado a nivel bajo",
    "biestable": "{clase} «{id}»",
    "pullup": "Resistencia de pull-up «{id}»",
    "etiqueta": "Etiqueta «{id}» de la red «{red}»",
    "separador": "Separador de bus «{id}»{bits}",
    "union": "Unión de bus «{id}»{bits}",
    "nota": "Nota «{id}»: «{texto}»",
    "componente": "Componente {componente} «{id}»",
    "subcircuito": "Subcircuito «{id}»",
    "subcircuito_titulo": "Subcircuito «{id}» ({titulo})",
    "elemento": "Elemento {tipo} «{id}»",
    # pines de entrada
    "pin.dato": "dato",
    "pin.habilitacion": "habilitación",
    "pin.bit": "bit {k}",
    "pin.entrada": "entrada",
    "pin.entrada_n": "entrada {k}",
    # salidas y destinos
    "ref": "«{id}»",
    "ref.salida": "salida {pin}",
    "ref.bit": "bit {k}",
    "ref.con_pin": "«{id}» {pin}",
    # una línea
    "linea.toma_red": "toma la señal de la red «{red}»",
    "linea.sin_conectar": "{pin} sin conectar",
    "linea.desde": "{pin} desde {origen}",
    "linea.desde_vale": "{pin} desde {origen} (vale {v})",
    "linea.salida": "salida",
    "linea.a": "{quien} a {destinos}",
    "linea.salida_sin_conectar": "salida sin conectar",
    "linea.vale": "vale {v}",
    "linea.con_partes": "{nombre}: {partes}.",
    "linea.sola": "{nombre}.",
    # resumen
    "resumen.vacio": "Circuito vacío.",
    "resumen": "Circuito con {elementos} ({clases}) y {conexiones}.",
    "resumen.elementos.1": "{n} elemento",
    "resumen.elementos.n": "{n} elementos",
    "resumen.conexiones.1": "{n} conexión",
    "resumen.conexiones.n": "{n} conexiones",
    "resumen.entradas.1": "{n} entrada",
    "resumen.entradas.n": "{n} entradas",
    "resumen.salidas.1": "{n} salida",
    "resumen.salidas.n": "{n} salidas",
    "resumen.puertas.1": "{n} puerta",
    "resumen.puertas.n": "{n} puertas",
    "resumen.biestables.1": "{n} biestable",
    "resumen.biestables.n": "{n} biestables",
    "resumen.otros.1": "{n} otro",
    "resumen.otros.n": "{n} otros",
}
#: separadores de la lista de pines (coma) y de las partes de una línea (punto y coma)
_COMA, _PUNTO_Y_COMA = ", ", "; "

Textos = Mapping[str, str]


def _f(t: Textos, clave: str, **campos) -> str:
    return t[clave].format(**campos) if campos else t[clave]


def _cuantos(t: Textos, clase: str, n: int) -> str:
    return _f(t, f"resumen.{clase}.{'1' if n == 1 else 'n'}", n=n)


def texto_valor(v, textos: Textos = TEXTOS) -> str | None:
    """Un valor en vivo en palabras: ``1``, ``0``, ``Ah (10)`` en un bus, ``X, desconocido``."""
    if v is None:
        return None
    if isinstance(v, str):
        return textos.get(f"valor.{v}", v)
    if isinstance(v, bool):
        v = int(v)
    return str(v) if v in (0, 1) else _f(textos, "valor.bus", hex=f"{v:X}", dec=v)


def _bits(e: Mapping, t: Textos) -> str:
    w = E.anchura(e)
    return _f(t, "bits", w=w) if w > 1 else ""


def nombre(eid: str, e: Mapping, textos: Textos = TEXTOS) -> str:
    """«Puerta AND «and1»», «Entrada «A» de 4 bits», «Biestable D «ff1»»…"""
    t = textos
    tipo = e.get("type")
    if tipo == E.INPUT:
        return _f(t, "entrada", id=eid, bits=_bits(e, t))
    if tipo == E.OUTPUT:
        vista = e.get("vista", "sonda")
        if f"vista.{vista}" in t:
            return _f(t, "salida_vista", id=eid, bits=_bits(e, t), vista=t[f"vista.{vista}"])
        return _f(t, "salida", id=eid, bits=_bits(e, t))
    if tipo in ("CONST0", "CONST1"):
        return _f(t, "constante", v=tipo[-1], id=eid)
    if tipo in GATES:
        return _f(t, "puerta_od" if e.get("od") is True else "puerta", tipo=tipo, id=eid)
    if tipo in TRISTATE:
        return _f(t, "buffer_alto" if tipo == "BUFIF1" else "buffer_bajo", id=eid)
    if tipo in FLIPFLOPS:
        return _f(t, "biestable", clase=t.get(f"biestable.{tipo}", t["biestable.otro"]), id=eid)
    if tipo == E.PULLUP:
        return _f(t, "pullup", id=eid)
    if tipo == E.LABEL:
        return _f(t, "etiqueta", id=eid, red=e.get("net", ""))
    if tipo == E.SPLIT:
        return _f(t, "separador", id=eid, bits=_bits(e, t))
    if tipo == E.JOIN:
        return _f(t, "union", id=eid, bits=_bits(e, t))
    if tipo == E.NOTE:
        return _f(t, "nota", id=eid, texto=e.get("text", ""))
    if tipo == E.MSI:
        return _f(t, "componente", componente=e.get("componente", "MSI"), id=eid)
    if tipo == E.SUB:
        inn = E.interior(e)
        titulo = inn.titulo if isinstance(inn, E.Interior) else ""
        return _f(t, "subcircuito_titulo", id=eid, titulo=titulo) if titulo else _f(t, "subcircuito", id=eid)
    return _f(t, "elemento", tipo=tipo, id=eid)


def nombres_entradas(e: Mapping, textos: Textos = TEXTOS) -> tuple[str, ...]:
    """Nombre de cada pin de entrada: «entrada 0», «D», «CLK», «dato», «habilitación»…"""
    t = textos
    tipo = e.get("type")
    n = E.num_pines(e)
    if tipo in FLIPFLOPS:
        ps = pines_biestable(e)
        return tuple("EN" if p == "CLK" and tipo == "DLATCH" else p for p in ps)
    if tipo in TRISTATE:
        return (t["pin.dato"], t["pin.habilitacion"])
    if tipo in E.BLOQUES:
        inn = E.interior(e)
        if isinstance(inn, E.Interior):
            return tuple(nm for nm, _w, _b in inn.entradas)
    if tipo == E.JOIN:
        return tuple(_f(t, "pin.bit", k=k) for k in range(n))
    if tipo in (E.OUTPUT, E.LABEL, E.SPLIT, E.PULLUP) or n == 1:
        return (t["pin.entrada"],)
    return tuple(_f(t, "pin.entrada_n", k=k) for k in range(n))


def _salida_de(elements: Mapping[str, Mapping], ref: str, t: Textos) -> str | None:
    """«salida S» o «bit 2» de ``id.k``; ``None`` si ``ref`` es un elemento de una salida."""
    base, _, k = ref.partition(".")
    if not k:
        return None
    e = elements.get(base, {})
    if e.get("type") in E.BLOQUES:
        inn = E.interior(e)
        if isinstance(inn, E.Interior) and int(k) < len(inn.salidas):
            return _f(t, "ref.salida", pin=inn.salidas[int(k)][0])
    return _f(t, "ref.bit", k=k)


def nombre_salida(elements: Mapping[str, Mapping], ref: str, textos: Textos = TEXTOS) -> str:
    """La salida ``ref`` (``id`` o ``id.k``) dicha en palabras: «A», «u1 salida S»…"""
    base = ref.partition(".")[0]
    pin = _salida_de(elements, ref, textos)
    return _f(textos, "ref.con_pin", id=base, pin=pin) if pin else _f(textos, "ref", id=base)


def _pin_destino(elements: Mapping[str, Mapping], d: str, p: int, t: Textos) -> str:
    e = elements.get(d, {})
    ns = nombres_entradas(e, t) if e else ()
    if len(ns) == 1 and p == 0:
        return _f(t, "ref", id=d)                    # un solo pin: no hace falta decirlo
    pin = ns[p] if 0 <= p < len(ns) else _f(t, "pin.entrada_n", k=p)
    return _f(t, "ref.con_pin", id=d, pin=pin)


def describir(elements: Mapping[str, Mapping], wires: Iterable[tuple[str, str, int]],
              valor: Callable[[str], object] | None = None,
              textos: Textos = TEXTOS) -> tuple[str, ...]:
    """Una línea por elemento (orden del diseño): qué es, de dónde vienen sus entradas,
    adónde van sus salidas y, con ``valor``, cuánto vale cada salida."""
    t = textos
    wires = list(wires)
    fuente = {(d, p): s for s, d, p in wires}
    destinos: dict[str, list[tuple[str, int]]] = {}
    for s, d, p in wires:
        destinos.setdefault(s, []).append((d, p))
    out = []
    for eid, e in elements.items():
        partes = []
        ns = nombres_entradas(e, t) if E.num_pines(e) else ()
        if ns:
            ent = []
            for p, pin in enumerate(ns):
                s = fuente.get((eid, p))
                if s is None and e.get("type") == E.LABEL:
                    ent.append(_f(t, "linea.toma_red", red=e.get("net", "")))
                    continue
                if s is None:
                    ent.append(_f(t, "linea.sin_conectar", pin=pin))
                    continue
                v = texto_valor(valor(s), t) if valor is not None else None
                origen = nombre_salida(elements, s, t)
                ent.append(_f(t, "linea.desde", pin=pin, origen=origen) if v is None
                           else _f(t, "linea.desde_vale", pin=pin, origen=origen, v=v))
            partes.append(_COMA.join(ent))
        refs = [r for r in destinos if r == eid or r.startswith(eid + ".")]
        if e.get("type") not in (E.OUTPUT, E.NOTE, E.PULLUP):
            sal = []
            for r in sorted(refs, key=lambda r: (len(r), r)):
                quien = _salida_de(elements, r, t) or t["linea.salida"]
                a = _COMA.join(_pin_destino(elements, d, p, t) for d, p in destinos[r])
                sal.append(_f(t, "linea.a", quien=quien, destinos=a))
            if not refs and e.get("type") not in E.WIRING:
                sal.append(t["linea.salida_sin_conectar"])
            if valor is not None:
                v = texto_valor(valor(eid), t)
                if v is not None and e.get("type") not in E.BLOQUES:
                    sal.append(_f(t, "linea.vale", v=v))
            if sal:
                partes.append(_PUNTO_Y_COMA.join(sal))
        n = nombre(eid, e, t)
        out.append(_f(t, "linea.con_partes", nombre=n, partes=_PUNTO_Y_COMA.join(partes))
                   if partes else _f(t, "linea.sola", nombre=n))
    return tuple(out)


def resumen(elements: Mapping[str, Mapping], wires: Iterable, textos: Textos = TEXTOS) -> str:
    """Una frase: cuántos elementos de cada clase y cuántas conexiones."""
    t = textos
    cuenta = {"entradas": 0, "salidas": 0, "puertas": 0, "biestables": 0, "otros": 0}
    for e in elements.values():
        tipo = e.get("type")
        k = ("entradas" if tipo == E.INPUT else "salidas" if tipo == E.OUTPUT else
             "puertas" if tipo in GATES or tipo in TRISTATE else
             "biestables" if tipo in FLIPFLOPS else "otros")
        cuenta[k] += 1
    n = len(list(wires))
    if not elements:
        return t["resumen.vacio"]
    clases = _COMA.join(_cuantos(t, k, v) for k, v in cuenta.items() if v)
    return _f(t, "resumen", elementos=_cuantos(t, "elementos", len(elements)), clases=clases,
              conexiones=_cuantos(t, "conexiones", n))


__all__ = ["TEXTOS", "describir", "nombre", "nombre_salida", "nombres_entradas", "resumen",
           "texto_valor"]
