# SPDX-License-Identifier: MIT
"""Esquema ampliado ``digital-design/2`` (DL-3, §6.2): buses, etiquetas, salidas y notas.

El editor avanzado dibuja más cosas de las que el motor necesita saber. Este
módulo las **aplana** a los datos planos que ya entienden el DRC, la traducción a
expresiones, la comprobación de DL-4 y el motor certificado F8-Q: entradas,
constantes, puertas y salidas de un bit, unidos por cables ``(origen, destino, pin)``.

Tipos nuevos frente a ``digital-design/1``:

==========  =====================================  ===============================
Tipo        Qué es                                 Al aplanar
==========  =====================================  ===============================
OUTPUT      Salida explícita (sonda/LED), 1 pin;   salida de 1 bit, o una por bit
            ``width`` > 1 la hace de bus           (``S_0`` … ``S_{w-1}``)
CONST0/1    Constante 0 o 1, sin pines             se conserva (``Const``)
INPUT       con ``width`` > 1: entrada de bus      una entrada por bit (``A_k``)
LABEL       Etiqueta de red ``net``: la que tiene  desaparece: quien lee una
            cable en su pin es la fuente; las      etiqueta lee la fuente de la
            demás con el mismo nombre la leen      red con ese nombre
SPLIT       Separa un bus de ``width`` bits; sus   desaparece: ``split.k`` es el
            salidas son ``id.k``                   bit k del bus que recibe
JOIN        Une ``width`` bits (pin k = bit k) en  desaparece
            un bus
NOTE        Texto libre                            se ignora
BUFIF1/0    Buffer de tres estados (DL-5): pin 0   se conserva; varias salidas de
            dato, pin 1 habilitación (activa a 1   tres estados (o de drenador
            o a 0); deshabilitado da ``Z``         abierto) en etiquetas con el
                                                   mismo nombre se unen en un
                                                   nodo plano ``BUS``
PULLUP      Resistencia a 1 (DL-5), un pin: la     se conserva (un pin)
            red que recibe sube a 1 si nadie la
            fija
DFF, TFF,   Biestable por flanco (DL-8): pines de  se conserva (``flanco``,
JKFF, SRFF  dato, CLK y, con ``asincronas``,       ``inicial``, ``asincronas``);
            PRE' y CLR' (activas a 0); salida Q    la salida es Q
MSI         Componente de la biblioteca de DL-9    se expande a sus puertas (y
            (``componente``: tipo de               biestables) con nombres
            ``msi.CATALOGO``; ``params``); un pin  ``_<k>_<interno>``; ``id.j``
            por pin de entrada del componente      es el pin de salida j (bus)
            (bus de su anchura); salidas ``id.j``
SUB         Subcircuito del usuario: ``diseno``    se aplana su diseño (hasta
            = {``elements``, ``wires``} de otro    ``MAX_ANIDADO`` niveles) y se
            esquema; pines de entrada: sus INPUT   expande igual que un MSI
            en orden natural; salidas: sus OUTPUT
``od``      En una puerta: drenador abierto (solo  se conserva
            tira a 0; donde daría 1, ``Z``)
==========  =====================================  ===============================

Todos admiten ``rot`` (0, 90, 180, 270) y ``flip`` (bool), que solo cambian el
dibujo. Las puertas siguen siendo de un bit: un bus que llega a un pin de un bit
es un error DRC-08 (no hay puertas «bit a bit» sobre buses en DL-3).

Falla cerrado: cualquier referencia que no se pueda resolver produce un hallazgo
de error y no se inventa un cable. Las reglas propias de este nivel:

- DRC-07: nombre de bit que choca con otro elemento, referencia a algo que no existe
  o que no es una fuente.
- DRC-08: anchuras incompatibles (bus en un pin de un bit, bus de anchura distinta a
  la del separador o la salida).
- DRC-03: dos etiquetas con el mismo nombre que tienen fuente (cortocircuito), salvo si
  todas las fuentes son buffers de tres estados (bus compartido), o dos cables en el
  mismo pin.
- DRC-12: etiqueta leída que no tiene fuente (error) o con fuente que nadie lee (aviso).
- DRC-04: bucle formado solo por cableado (etiquetas, separadores, uniones).
- DRC-11: campos no válidos (anchura, giro, pin fuera de rango, tipo desconocido).
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from academic_core.domain.digital.drc import (
    BUS,
    CONSTS,
    FLIPFLOPS,
    GATES,
    INPUT,
    OUTPUT,
    PULLUP,
    TRISTATE,
    Hallazgo,
    comparte_red,
    pines_biestable,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.esquema.descripcion_bloque_no_json": "la descripción del bloque no es JSON válido",
    "dd.esquema.componente_desconocido": "componente desconocido {tipo}",
    "dd.esquema.parametros_componente_tienen_ser": "los parámetros del componente tienen que ser un diccionario",
    "dd.esquema.parametros_no_validos": "parámetros no válidos para {tipo}: {v}",
    "dd.esquema.subcircuito_necesita_diseno_elements": "el subcircuito necesita un diseño con elements y wires",
    "dd.esquema.subcircuitos_anidados_mas_niveles": "subcircuitos anidados más de {max_anidado} niveles",
    "dd.esquema.cables_mal_formados_subcircuito": "cables mal formados en el subcircuito",
    "dd.esquema.subcircuito_tiene_errores": "el subcircuito tiene errores ({n}): {elemento}: {mensaje}",
    "dd.esquema.giro_no_valido": "giro no válido {v}",
    "dd.esquema.anchura_no_valida": "anchura no válida {v}",
    "dd.esquema.usa_1_bits": "usa de 1 a {max_bus} bits",
    "dd.esquema.separador_union_necesita_2": "un separador o una unión necesita 2 bits o más",
    "dd.esquema.pon_anchura_bus": "pon la anchura del bus",
    "dd.esquema.nombre_red_no_valido": "nombre de red no válido {v}",
    "dd.esquema.usa_letras_digitos_sin": "usa letras, dígitos o _ sin empezar por dígito",
    "dd.esquema.nota_mas_caracteres": "nota de más de {max_nota} caracteres",
    "dd.esquema.bloque_no_valido": "bloque no válido: {inn}",
    "dd.esquema.cable_mal_formado": "cable mal formado {w}",
    "dd.esquema.cable_va_no_existe": "el cable va a {d}, que no existe",
    "dd.esquema.cable_entra_no_tiene": "un cable entra en {d}, que no tiene pines",
    "dd.esquema.pin_no_existe": "el pin {p} no existe en {d}",
    "dd.esquema.usa_pin_0": "usa un pin de 0 a {v}",
    "dd.esquema.pin_recibe_dos_fuentes": "el pin {p} de {d} recibe dos fuentes ({v} y {s}): cortocircuito",
    "dd.esquema.deja_sola_fuente_pin": "deja una sola fuente en el pin",
    "dd.esquema.red_tiene_dos_fuentes": "la red «{net}» tiene dos fuentes ({v} y {eid}): cortocircuito",
    "dd.esquema.deja_sola_etiqueta_cable": "deja una sola etiqueta con cable de entrada por nombre, o usa solo buffers "
                                           "de tres estados o puertas de drenador abierto como fuentes",
    "dd.esquema.red_no_tiene_fuente": "la red «{net}» no tiene fuente",
    "dd.esquema.conecta_etiqueta_mismo_nombre": "conecta una etiqueta con el mismo nombre a una salida",
    "dd.esquema.nadie_lee_red": "nadie lee la red «{net}»",
    "dd.esquema.coloca_otra_etiqueta_ese": "coloca otra etiqueta con ese nombre donde se use",
    "dd.esquema.recibe_bus_bits_separa": "recibe un bus de {n} bits y separa {v}",
    "dd.esquema.iguala_anchuras": "iguala las anchuras",
    "dd.esquema.pin_recibe_bus_bits": "el pin {i} recibe un bus de {n} bits",
    "dd.esquema.cada_pin_union_bit": "cada pin de una unión es de un bit",
    "dd.esquema.nombre_bit_ya_existe": "el nombre {fid} (un bit de {de}) ya existe",
    "dd.esquema.renombra_bus_elemento_choca": "renombra el bus o el elemento que choca",
    "dd.esquema.pin_recibe_no_tiene": "el pin {p} recibe {s}, que no tiene valor (pin, etiqueta o bus sin completar)",
    "dd.esquema.iguala_anchuras_usa_separador": "iguala las anchuras o usa un separador",
    "dd.esquema.pin_esta_sin_conectar": "el pin {p} ({nombre}) está sin conectar",
    "dd.esquema.conecta_bus_bit_s": "conecta un bus de {w} bit(s)",
    "dd.esquema.pin_recibe_no_tiene_2": "el pin {p} ({nombre}) recibe {s}, que no tiene valor",
    "dd.esquema.iguala_anchuras_2": "iguala las anchuras",
    "dd.esquema.pin_sin_conectar": "pin {p} sin conectar",
    "dd.esquema.conecta_bus_bit_falta": "conecta el bus o el bit que falta",
    "dd.esquema.bucle_formado_solo_cableado": "bucle formado solo por cableado (etiquetas, separadores o uniones)",
    "dd.esquema.bucle_formado_solo_cableado_2": "bucle formado solo por cableado (etiquetas, separadores o uniones)",
    "dd.esquema.cable_viene_no_existe": "el cable viene de {s}, que no existe",
    "dd.esquema.no_puede_ser_origen": "{s} no puede ser origen de un cable",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.esquema.a.subcircuito_no_tiene_salidas": "el subcircuito no tiene salidas (OUTPUT)",
    "dd.esquema.a.usa_0_90_180": "usa 0, 90, 180 o 270 grados",
    "dd.esquema.a.volteo_no_valido": "volteo no válido",
    "dd.esquema.a.usa_si_no": "usa sí o no",
    "dd.esquema.a.corrige_componente_sus_parametros": "corrige el componente, sus parámetros o el subcircuito",
    "dd.esquema.a.cable_origen_destino_pin": "un cable es (origen, destino, pin)",
    "dd.esquema.a.borra_cable_crea_elemento": "borra el cable o crea el elemento",
    "dd.esquema.a.entradas_constantes_notas_no": "las entradas, constantes y notas no reciben cables",
    "dd.esquema.a.completa_cableado_esa_red": "completa el cableado de esa red",
    "dd.esquema.a.pin_espera_bit_s": "el pin {p} espera {w} bit(s) y recibe {n}",
    "dd.esquema.a.pin_espera_bit_s_2": "el pin {p} ({nombre}) espera {w} bit(s) y recibe {n}",
    "dd.esquema.a.rompe_bucle": "rompe el bucle",
    "dd.esquema.a.salidas_notas_separador_sin": "las salidas, las notas y un separador sin «.bit» no dan valor",
}
registrar(TEXTOS)

SCHEMA_V1 = "digital-design/1"
SCHEMA_V2 = "digital-design/2"
LABEL, SPLIT, JOIN, NOTE = "LABEL", "SPLIT", "JOIN", "NOTE"
MSI, SUB = "MSI", "SUB"
BLOQUES = (MSI, SUB)
MAX_ANIDADO = 6
WIRING = (LABEL, SPLIT, JOIN)
TIPOS = (INPUT, OUTPUT, *CONSTS, *GATES, *TRISTATE, PULLUP, *FLIPFLOPS, LABEL, SPLIT, JOIN,
         NOTE, MSI, SUB)
TIPOS_V1 = (INPUT, *GATES)
ROTS = (0, 90, 180, 270)
MAX_BUS = 32
MAX_NOTA = 500
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")
_REF = re.compile(r"([A-Za-z_][A-Za-z0-9_]{0,31})(?:\.([0-9]{1,2}))?\Z")
#: Claves que solo usa el dibujo o el esquema y no pasan a los datos planos.
_SOLO_DIBUJO = ("rot", "flip", "width", "net", "text", "vista", "filas", "base")


def anchura(e: Mapping) -> int:
    w = e.get("width", 1)
    return w if isinstance(w, int) and not isinstance(w, bool) else 0


@dataclass(frozen=True)
class Interior:
    """Lo que hay dentro de un MSI o un SUB, ya plano: pines (nombre, anchura, ids de bit
    internos, del de menos peso al de más) y la red de un bit."""

    entradas: tuple[tuple[str, int, tuple[str, ...]], ...]
    salidas: tuple[tuple[str, int, tuple[str, ...]], ...]
    elements: dict
    wires: tuple
    titulo: str

    @property
    def fuente(self) -> dict[tuple[str, int], str]:
        return {(d, p): s for s, d, p in self.wires}


_INTERIORES: dict[str, Interior | str] = {}


def interior(e: Mapping, _nivel: int = 0) -> Interior | str:
    """El interior de un bloque (``MSI`` o ``SUB``), o un texto con el motivo si no se puede
    construir. Se guarda en caché por su descripción (tipo y parámetros, o diseño)."""
    t = e.get("type")
    try:
        clave = json.dumps([t, e.get("componente"), e.get("params"), e.get("diseno"), _nivel],
                           sort_keys=True)
    except (TypeError, ValueError):
        return _m("dd.esquema.descripcion_bloque_no_json")
    if clave in _INTERIORES:
        return _INTERIORES[clave]
    r = _interior(e, _nivel)
    if len(_INTERIORES) > 512:
        _INTERIORES.clear()
    _INTERIORES[clave] = r
    return r


def _interior(e: Mapping, nivel: int) -> Interior | str:
    from academic_core.errors import ValidationError
    if e.get("type") == MSI:
        from academic_core.domain.digital import msi
        tipo, params = e.get("componente"), e.get("params", {})
        if tipo not in msi.CATALOGO:
            return _m("dd.esquema.componente_desconocido", tipo=_campo(tipo, repr))
        if not isinstance(params, Mapping):
            return _m("dd.esquema.parametros_componente_tienen_ser")
        try:
            c = msi.CATALOGO[tipo](**params)
        except ValidationError as ex:
            return str(ex)
        except (TypeError, ValueError, KeyError, IndexError, AttributeError):
            return _m("dd.esquema.parametros_no_validos", tipo=_v(tipo), v=_v(sorted(map(str, params))))
        def pines(ps):
            return tuple((p.nombre, p.anchura, tuple(c.bits(p.nombre))) for p in ps)
        return Interior(pines(c.entradas), pines(c.salidas), c.elements, tuple(c.wires),
                        c.descripcion or tipo)
    d = e.get("diseno")
    if not isinstance(d, Mapping) or not isinstance(d.get("elements"), Mapping) \
            or not isinstance(d.get("wires"), list):
        return _m("dd.esquema.subcircuito_necesita_diseno_elements")
    if nivel >= MAX_ANIDADO:
        return _m("dd.esquema.subcircuitos_anidados_mas_niveles", max_anidado=_v(MAX_ANIDADO))
    try:
        ws = [tuple(w) for w in d["wires"]]
    except TypeError:
        return _m("dd.esquema.cables_mal_formados_subcircuito")
    a = aplanar(d["elements"], ws, _nivel=nivel + 1)
    from academic_core.domain.digital.drc import check_design
    errores = [h for h in a.hallazgos if h.gravedad == "error"]
    errores += [h for h in check_design(a.elements, a.wires) if h.gravedad == "error"]
    if errores:
        h = errores[0]
        return _m("dd.esquema.subcircuito_tiene_errores", n=_v(len(errores)), elemento=_v(h.elemento),
                  mensaje=_v(h.mensaje))
    from academic_core.domain.digital.boolean.expr import _natural
    orden = sorted(d["elements"], key=lambda i: (_natural(i), i))

    def pines(tipo):
        out = []
        for i in orden:
            x = d["elements"][i]
            if isinstance(x, Mapping) and x.get("type") == tipo:
                w = anchura(x)
                out.append((i, w, (i,) if w == 1 else tuple(bit(i, k) for k in range(w))))
        return tuple(out)
    ent, sal = pines(INPUT), pines(OUTPUT)
    if not sal:
        return _m("dd.esquema.a.subcircuito_no_tiene_salidas")
    return Interior(ent, sal, a.elements, tuple(a.wires), str(e.get("nombre") or "subcircuito"))


def num_pines(e: Mapping) -> int:
    """Pines de entrada de un elemento (0 si no tiene)."""
    t = e.get("type")
    if t in BLOQUES:
        inn = interior(e)
        return len(inn.entradas) if isinstance(inn, Interior) else 0
    if t in GATES:
        n = e.get("n")
        return n if isinstance(n, int) and not isinstance(n, bool) else 0
    if t in TRISTATE:
        return 2
    if t in FLIPFLOPS:
        return len(pines_biestable(e))
    if t in (OUTPUT, LABEL, SPLIT, PULLUP):
        return 1
    if t == JOIN:
        return anchura(e)
    return 0


def es_fuente(elements: Mapping[str, Mapping], ref: str) -> bool:
    """¿Puede ``ref`` ser el origen de un cable? (``id`` o ``split.k``)."""
    m = _REF.fullmatch(str(ref))
    if not m or m.group(1) not in elements:
        return False
    t = elements[m.group(1)].get("type")
    if m.group(2) is not None:
        if t in BLOQUES:
            inn = interior(elements[m.group(1)])
            return isinstance(inn, Interior) and int(m.group(2)) < len(inn.salidas)
        return t == SPLIT and int(m.group(2)) < anchura(elements[m.group(1)])
    return t in (INPUT, *CONSTS, *GATES, *TRISTATE, *FLIPFLOPS, LABEL, JOIN)


def usa_v2(elements: Mapping[str, Mapping], wires: Iterable = ()) -> bool:
    """¿Necesita el diseño ``digital-design/2``? (si no, se guarda como /1, compatible)."""
    for e in elements.values():
        if e.get("type") not in TIPOS_V1 or any(k in e for k in (*_SOLO_DIBUJO, "retardo")):
            return True
    return any("." in str(w[0]) for w in wires)


def bit(eid: str, k: int) -> str:
    return f"{eid}_{k}"


@dataclass
class Aplanado:
    elements: dict[str, dict]
    wires: list[tuple[str, str, int]]
    origen: dict[str, str]                       # id plano → id del esquema
    hallazgos: list[Hallazgo] = field(default_factory=list)
    #: referencia de origen de cada cable del esquema → bits planos (``None``: sin resolver)
    bits: dict[str, list[str] | None] = field(default_factory=dict)

    @property
    def errores(self) -> list[Hallazgo]:
        return [h for h in self.hallazgos if h.gravedad == "error"]


def aplanar(elements: Mapping[str, Mapping], wires: Iterable, *, _nivel: int = 0) -> Aplanado:
    """Del esquema ampliado a datos planos de un bit. Nunca lanza por el contenido:
    lo que no se puede resolver queda en ``hallazgos`` (y el cable no se crea)."""
    wires = list(wires)
    hall: list[Hallazgo] = []
    add = hall.append

    # -- campos -------------------------------------------------------------------------
    malos: set[str] = set()
    interiores: dict[str, Interior] = {}
    for eid, e in elements.items():
        t = e.get("type") if isinstance(e, Mapping) else None
        if t not in TIPOS:
            continue                                  # lo informa check_design (DRC-11)
        if e.get("rot", 0) not in ROTS:
            add(Hallazgo("error", "DRC-11", eid, _m("dd.esquema.giro_no_valido", v=_campo(e.get('rot'), repr)),
                         _m("dd.esquema.a.usa_0_90_180")))
        if not isinstance(e.get("flip", False), bool):
            add(Hallazgo("error", "DRC-11", eid, _m("dd.esquema.a.volteo_no_valido"), _m("dd.esquema.a.usa_si_no")))
        if t in (INPUT, OUTPUT, SPLIT, JOIN) and not 1 <= anchura(e) <= MAX_BUS:
            add(Hallazgo("error", "DRC-11", eid, _m("dd.esquema.anchura_no_valida", v=_campo(e.get('width'), repr)),
                         _m("dd.esquema.usa_1_bits", max_bus=_v(MAX_BUS))))
            malos.add(eid)
        if t in (SPLIT, JOIN) and anchura(e) < 2 and eid not in malos:
            add(Hallazgo("error", "DRC-08", eid, _m("dd.esquema.separador_union_necesita_2"),
                         _m("dd.esquema.pon_anchura_bus")))
            malos.add(eid)
        if t == LABEL and not _ID.fullmatch(str(e.get("net", ""))):
            add(Hallazgo("error", "DRC-07", eid, _m("dd.esquema.nombre_red_no_valido", v=_campo(e.get('net'), repr)),
                         _m("dd.esquema.usa_letras_digitos_sin")))
            malos.add(eid)
        if t == NOTE and len(str(e.get("text", ""))) > MAX_NOTA:
            add(Hallazgo("error", "DRC-11", eid, _m("dd.esquema.nota_mas_caracteres", max_nota=_v(MAX_NOTA)),
                         "acórtala"))
        if t in BLOQUES:
            inn = interior(e, _nivel)
            if isinstance(inn, str):
                add(Hallazgo("error", "DRC-11", eid, _m("dd.esquema.bloque_no_valido", inn=_v(inn)),
                             _m("dd.esquema.a.corrige_componente_sus_parametros")))
                malos.add(eid)
            else:
                interiores[eid] = inn

    # -- cables -------------------------------------------------------------------------
    src: dict[tuple[str, int], str] = {}
    for w in wires:
        try:
            s, d, p = w
        except (TypeError, ValueError):
            add(Hallazgo("error", "DRC-07", "?", _m("dd.esquema.cable_mal_formado", w=_campo(w, repr)),
                         _m("dd.esquema.a.cable_origen_destino_pin")))
            continue
        s, d = str(s), str(d)
        if d not in elements or not isinstance(elements[d], Mapping):
            add(Hallazgo("error", "DRC-07", s, _m("dd.esquema.cable_va_no_existe", d=_campo(d, repr)),
                         _m("dd.esquema.a.borra_cable_crea_elemento")))
            continue
        if elements[d].get("type") not in TIPOS:
            continue                                  # tipo desconocido: DRC-11 en check_design
        if not (isinstance(p, int) and not isinstance(p, bool) and 0 <= p < num_pines(elements[d])):
            if num_pines(elements[d]) == 0:
                add(Hallazgo("error", "DRC-11", d, _m("dd.esquema.cable_entra_no_tiene", d=_v(d)),
                             _m("dd.esquema.a.entradas_constantes_notas_no")))
            else:
                add(Hallazgo("error", "DRC-11", d, _m("dd.esquema.pin_no_existe", p=_campo(p, repr), d=_v(d)),
                             _m("dd.esquema.usa_pin_0", v=_v(num_pines(elements[d]) - 1))))
            continue
        if not es_fuente(elements, s):
            _cable_malo(add, elements, s, d, p)
            continue
        if (d, p) in src:
            add(Hallazgo("error", "DRC-03", d,
                         _m("dd.esquema.pin_recibe_dos_fuentes", p=_v(p), d=_v(d), v=_v(src[d, p]), s=_v(s)),
                         _m("dd.esquema.deja_sola_fuente_pin")))
            continue
        src[(d, p)] = s

    # -- etiquetas: una fuente por nombre -----------------------------------------------
    labels = {eid: str(e.get("net")) for eid, e in elements.items()
              if isinstance(e, Mapping) and e.get("type") == LABEL and eid not in malos}
    driver: dict[str, str] = {}
    #: red → etiquetas con fuente, cuando son varias y todas las fuentes son de tres estados
    compartidas: dict[str, list[str]] = {}

    def de_tres_estados(lab: str) -> bool:
        """¿La fuente de la etiqueta puede compartir red (tres estados o drenador abierto)?"""
        s0 = src.get((lab, 0))
        return s0 in elements and comparte_red(elements[s0])

    for eid in sorted(labels):
        if (eid, 0) in src:
            net = labels[eid]
            if net in driver:
                if de_tres_estados(eid) and de_tres_estados(driver[net]):
                    compartidas.setdefault(net, [driver[net]]).append(eid)
                    continue
                add(Hallazgo("error", "DRC-03", eid, _m("dd.esquema.red_tiene_dos_fuentes", net=_v(net),
                                                        v=_v(driver[net]), eid=_v(eid)),
                             _m("dd.esquema.deja_sola_etiqueta_cable")))
            else:
                driver[net] = eid
    leidas = {str(s) for (_d, _p), s in src.items()}
    for eid in sorted(labels):
        net = labels[eid]
        if eid in leidas and net not in driver and net not in compartidas:
            add(Hallazgo("error", "DRC-12", eid, _m("dd.esquema.red_no_tiene_fuente", net=_v(net)),
                         _m("dd.esquema.conecta_etiqueta_mismo_nombre")))
    for net, eid in sorted(driver.items()):
        if net in compartidas:
            continue
        if not any(e2 in leidas for e2, n2 in labels.items() if n2 == net):
            add(Hallazgo("aviso", "DRC-12", eid, _m("dd.esquema.nadie_lee_red", net=_v(net)),
                         _m("dd.esquema.coloca_otra_etiqueta_ese")))

    # -- resolución de referencias a bits -----------------------------------------------
    memo: dict[str, list[str] | None] = {}
    en_curso: set[str] = set()
    bucle: list[str] = []

    def resolver(ref: str) -> list[str] | None:
        if ref in memo:
            return memo[ref]
        if ref in en_curso:
            bucle.append(ref)
            return None
        en_curso.add(ref)
        out = _resolver(ref)
        en_curso.discard(ref)
        memo[ref] = out
        return out

    def _resolver(ref: str) -> list[str] | None:
        m = _REF.fullmatch(ref)
        eid, k = m.group(1), m.group(2)
        e = elements[eid]
        t = e.get("type")
        if eid in malos:
            return None
        if k is not None and t in BLOQUES:                  # pin de salida de un bloque
            inn = interiores.get(eid)
            if inn is None or int(k) >= len(inn.salidas):
                return None
            fu = inn.fuente
            out = []
            for b in inn.salidas[int(k)][2]:
                x = interno(eid, fu[(b, 0)])
                if x is None:
                    return None
                out.append(x)
            return out
        if k is not None:                                   # bit de un separador
            s = src.get((eid, 0))
            if s is None:
                return None                                 # DRC-01 abajo
            bits = resolver(s)
            if bits is None:
                return None
            if len(bits) != anchura(e):
                add(Hallazgo("error", "DRC-08", eid,
                             _m("dd.esquema.recibe_bus_bits_separa", n=_v(len(bits)), v=_v(anchura(e))),
                             _m("dd.esquema.iguala_anchuras")))
                malos.add(eid)
                return None
            return [bits[int(k)]]
        if t == INPUT:
            return [eid] if anchura(e) == 1 else [bit(eid, i) for i in range(anchura(e))]
        if t in CONSTS or t in GATES or t in TRISTATE or t in FLIPFLOPS:
            return [eid]
        if t == LABEL:
            net = labels.get(eid, "")
            if net in compartidas:
                return [compartidas[net][0]]                # el nodo BUS de esa red
            drv = driver.get(net)
            if drv is None or (drv, 0) not in src:
                return None
            return resolver(src[(drv, 0)])
        if t == JOIN:
            out: list[str] = []
            for i in range(anchura(e)):
                s = src.get((eid, i))
                bits = resolver(s) if s is not None else None
                if bits is None:
                    return None
                if len(bits) != 1:
                    add(Hallazgo("error", "DRC-08", eid, _m("dd.esquema.pin_recibe_bus_bits", i=_v(i), n=_v(len(bits))),
                                 _m("dd.esquema.cada_pin_union_bit")))
                    malos.add(eid)
                    return None
                out.extend(bits)
            return out
        return None

    prefijo = {eid: f"_{i}_" for i, eid in enumerate(sorted(interiores))}

    def interno(eid: str, iid: str) -> str | None:
        """Id plano de un elemento interno de un bloque: los bits de entrada son los bits
        externos que llegan al pin; lo demás lleva el prefijo del bloque."""
        inn = interiores[eid]
        for p, (_n, w, bits_) in enumerate(inn.entradas):
            if iid in bits_:
                s = src.get((eid, p))
                if s is None:
                    return None
                ext = resolver(s)
                if ext is None or len(ext) != w:
                    return None
                return ext[bits_.index(iid)]
        return prefijo[eid] + iid

    # -- elementos planos ---------------------------------------------------------------
    flat: dict[str, dict] = {}
    origen: dict[str, str] = {}
    flat_wires: list[tuple[str, str, int]] = []

    def poner(fid: str, data: dict, de: str) -> None:
        if fid in flat or (fid != de and fid in elements):
            add(Hallazgo("error", "DRC-07", de, _m("dd.esquema.nombre_bit_ya_existe", fid=_v(fid), de=_v(de)),
                         _m("dd.esquema.renombra_bus_elemento_choca")))
            return
        flat[fid] = data
        origen[fid] = de

    def limpio(e: Mapping) -> dict:
        return {k: v for k, v in e.items() if k not in _SOLO_DIBUJO}

    for eid, e in elements.items():
        t = e.get("type") if isinstance(e, Mapping) else None
        if t in WIRING or t == NOTE or eid in malos and t in (INPUT, OUTPUT, *BLOQUES):
            continue
        if t in BLOQUES:
            inn = interiores[eid]
            for iid, ie in inn.elements.items():
                if ie.get("type") not in (INPUT, OUTPUT):
                    poner(prefijo[eid] + iid, dict(ie), eid)
            continue
        if t == INPUT and anchura(e) > 1:
            for i in range(anchura(e)):
                poner(bit(eid, i), _estimulo_de_bit(limpio(e), i), eid)
        elif t == OUTPUT and anchura(e) > 1:
            for i in range(anchura(e)):
                poner(bit(eid, i), {**limpio(e), "type": OUTPUT}, eid)
        elif t is None or t not in TIPOS:
            flat[eid] = dict(e) if isinstance(e, Mapping) else e   # check_design lo informa
            origen[eid] = eid
        else:
            poner(eid, limpio(e), eid)

    for net, labs in sorted(compartidas.items()):
        poner(labs[0], {"type": BUS, "n": len(labs)}, labs[0])
        for k, lab in enumerate(labs):
            flat_wires.append((src[(lab, 0)], labs[0], k))

    for eid, e in elements.items():
        t = e.get("type") if isinstance(e, Mapping) else None
        if t in GATES or t in TRISTATE or t in FLIPFLOPS or t in (OUTPUT, PULLUP):
            if eid in malos:
                continue
            for p in range(num_pines(e)):
                s = src.get((eid, p))
                if s is None:
                    continue                                # DRC-01 en check_design
                bits = resolver(s)
                if bits is None:
                    if not bucle:
                        add(Hallazgo("error", "DRC-01", eid, _m("dd.esquema.pin_recibe_no_tiene", p=_v(p), s=_v(s)),
                                     _m("dd.esquema.a.completa_cableado_esa_red")))
                    continue
                w = anchura(e) if t == OUTPUT else 1
                if len(bits) != w:
                    add(Hallazgo("error", "DRC-08", eid,
                                 _m("dd.esquema.a.pin_espera_bit_s", p=_v(p), w=_v(w), n=_v(len(bits))),
                                 _m("dd.esquema.iguala_anchuras_usa_separador")))
                    continue
                if t == OUTPUT and w > 1:
                    for i, b in enumerate(bits):
                        flat_wires.append((b, bit(eid, i), 0))
                else:
                    flat_wires.append((bits[0], eid, p))
        elif t in BLOQUES and eid not in malos:
            inn = interiores[eid]
            bien = True
            for p, (nombre, w, _b) in enumerate(inn.entradas):
                s = src.get((eid, p))
                if s is None:
                    add(Hallazgo("error", "DRC-01", eid, _m("dd.esquema.pin_esta_sin_conectar", p=_v(p),
                                                            nombre=_v(nombre)),
                                 _m("dd.esquema.conecta_bus_bit_s", w=_v(w))))
                    bien = False
                    continue
                bits_ = resolver(s)
                if bits_ is None:
                    if not bucle:
                        add(Hallazgo("error", "DRC-01", eid,
                                     _m("dd.esquema.pin_recibe_no_tiene_2", p=_v(p), nombre=_v(nombre), s=_v(s)),
                                     _m("dd.esquema.a.completa_cableado_esa_red")))
                    bien = False
                elif len(bits_) != w:
                    add(Hallazgo("error", "DRC-08", eid,
                                 _m("dd.esquema.a.pin_espera_bit_s_2", p=_v(p), nombre=_v(nombre), w=_v(w),
                                    n=_v(len(bits_))),
                                 _m("dd.esquema.iguala_anchuras_2")))
                    bien = False
            if bien:
                for s_, d_, p_ in inn.wires:
                    if inn.elements[d_].get("type") == OUTPUT:
                        continue
                    x = interno(eid, s_)
                    if x is not None:
                        flat_wires.append((x, prefijo[eid] + d_, p_))
        elif t in (SPLIT, JOIN) and eid not in malos:
            for p in range(num_pines(e)):
                if (eid, p) not in src:
                    add(Hallazgo("error", "DRC-01", eid, _m("dd.esquema.pin_sin_conectar", p=_v(p)),
                                 _m("dd.esquema.conecta_bus_bit_falta")))
            if t == SPLIT and (eid, 0) in src:
                resolver(f"{eid}.0")                        # comprueba la anchura
    if bucle:
        add(Hallazgo("error", "DRC-04", bucle[0], _m("dd.esquema.bucle_formado_solo_cableado"),
                     _m("dd.esquema.a.rompe_bucle")))
    flat_wires = [w for w in flat_wires if w[0] in flat and w[1] in flat]
    bits = {r: resolver(r) for r in sorted(set(src.values()))}
    if bucle and not any(h.regla == "DRC-04" and h.elemento == bucle[0] for h in hall):
        add(Hallazgo("error", "DRC-04", bucle[0], _m("dd.esquema.bucle_formado_solo_cableado_2"),
                     _m("dd.esquema.a.rompe_bucle")))
    return Aplanado(flat, flat_wires, origen, _unicos(hall), bits)


def _cable_malo(add, elements, s, d, p) -> None:
    m = _REF.fullmatch(str(s))
    if not m or m.group(1) not in elements:
        add(Hallazgo("error", "DRC-07", str(d), _m("dd.esquema.cable_viene_no_existe", s=_campo(s, repr)),
                     _m("dd.esquema.a.borra_cable_crea_elemento")))
    else:
        add(Hallazgo("error", "DRC-07", str(d), _m("dd.esquema.no_puede_ser_origen", s=_v(s)),
                     _m("dd.esquema.a.salidas_notas_separador_sin")))


def _estimulo_de_bit(e: dict, i: int) -> dict:
    """Bit ``i`` de una entrada de bus: mismo estímulo, y si es alternante con periodo
    ``2^i`` veces el base, para que el bus recorra los valores como un contador."""
    from decimal import Decimal, InvalidOperation
    out = {**e, "type": INPUT}
    if e.get("mode") == "toggle":
        try:
            out["period"] = str(Decimal(str(e.get("period"))) * (2 ** i))
        except InvalidOperation:
            pass                                            # lo informa set_stimulus
        c = e.get("count")
        if isinstance(c, int) and not isinstance(c, bool):
            out["count"] = max(1, c >> i)
    return out


def _unicos(hs: list[Hallazgo]) -> list[Hallazgo]:
    vistos, out = set(), []
    for h in hs:
        if h not in vistos:
            vistos.add(h)
            out.append(h)
    return out


def drc_esquema(elements: Mapping[str, Mapping], wires: Iterable, *,
                max_fanout: int = 8, aplanado: Aplanado | None = None) -> tuple[Hallazgo, ...]:
    """DRC completo de un esquema: reglas propias del aplanado + ``check_design`` sobre
    los datos planos, con cada hallazgo devuelto al elemento del esquema que lo origina.
    ``aplanado`` evita repetir ``aplanar`` si quien llama ya lo tiene (el editor en vivo);
    debe ser el de estos mismos ``elements`` y ``wires``."""
    from academic_core.domain.digital.drc import _sort_key, check_design
    a = aplanado if aplanado is not None else aplanar(elements, wires)
    out = list(a.hallazgos)
    con_error = {h.elemento for h in a.hallazgos if h.gravedad == "error"}
    dentro = {k: de for k, de in a.origen.items() if k != de and isinstance(elements.get(de), Mapping) and elements[de].get("type") == MSI}
    for h in check_design(a.elements, a.wires, max_fanout=max_fanout, bloque_de=dentro):
        de = a.origen.get(h.elemento, h.elemento)
        if h.regla == "DRC-01" and de in con_error:
            continue                      # el pin «suelto» es consecuencia del error ya dado
        if de != h.elemento and h.gravedad != "error" \
                and isinstance(elements.get(de), Mapping) and elements[de].get("type") in BLOQUES:
            continue                      # avisos del interior de un bloque (salidas sin usar…)
        if de != h.elemento:
            h = Hallazgo(h.gravedad, h.regla, de, f"{h.elemento}: {h.mensaje}", h.arreglo)
        out.append(h)
    return tuple(sorted(_unicos(out), key=_sort_key))


__all__ = [
    "BLOQUES",
    "BUS",
    "JOIN",
    "LABEL",
    "MAX_BUS",
    "MSI",
    "NOTE",
    "ROTS",
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SPLIT",
    "SUB",
    "TIPOS",
    "TIPOS_V1",
    "TRISTATE",
    "WIRING",
    "Aplanado",
    "Interior",
    "anchura",
    "aplanar",
    "bit",
    "drc_esquema",
    "es_fuente",
    "interior",
    "num_pines",
    "usa_v2",
]
