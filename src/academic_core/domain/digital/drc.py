# SPDX-License-Identifier: MIT
"""DRC básico de diseños ``digital-design/1`` (DL-0, §6.4).

Trabaja sobre los **datos** del diseño (``elements`` y ``wires`` tal como los
guarda ``application/digital_design.py``), no sobre el objeto de aplicación,
para que el dominio no dependa de la capa de aplicación. Por eso puede revisar
también un JSON que el editor nunca habría dejado construir (cables duplicados,
referencias a elementos que no existen, pines fuera de rango).

Reglas de §6.4 y estado en DL-0:

========  ============================================  ==========  ==================
Id        Regla                                         Gravedad    Estado
========  ============================================  ==========  ==================
DRC-01    Pin de entrada sin conectar                   error       hecha
DRC-02    Salida de puerta sin uso                      aviso       hecha (DL-3) cuando el
                                                                    diseño tiene salidas
                                                                    explícitas (OUTPUT); sin
                                                                    ellas, toda puerta final
                                                                    es salida
DRC-02b   Entrada (INPUT) o constante que no alimenta   aviso       hecha (sustituta)
          nada
DRC-03    Dos fuentes en el mismo pin (cortocircuito)   error       hecha
DRC-04    Bucle combinacional                           error       hecha (un biestable
                                                                    rompe el bucle, DL-8)
DRC-05    Entrada sin estímulo válido                   aviso       hecha
DRC-06    Fan-out mayor que N                           aviso       hecha (N = 8)
DRC-07    Nombre no válido / referencia inexistente     error       hecha
DRC-08    Bus con anchuras incompatibles                error       en ``esquema.py`` (DL-3):
                                                                    aquí ya no hay buses,
                                                                    se aplanan antes
DRC-09    Puerta con entradas repetidas                 info        hecha (NAND(x,x) y NOR(x,x)
                                                                    son inversores: no se avisan)
DRC-10    Lógica redundante                             info        hecha: patrón ``x``/``x'``
                                                                    y, por tabla, puertas
                                                                    constantes o iguales a
                                                                    una entrada
DRC-11    Pin fuera del rango de la puerta / tipo       error       hecha (extra)
          desconocido
DRC-13    Tres estados (``BUFIF1``/``BUFIF0``), bus     info        DL-5: el circuito solo se
          (``BUS``), drenador abierto o pull-up                     simula en el motor ampliado
                                                                    (no define una función 0/1)
DRC-14    Biestables (``DFF``, ``TFF``, ``JKFF``,       info        DL-8: el circuito tiene
          ``SRFF``)                                                 estado; solo lo simula el
                                                                    motor ampliado
========  ============================================  ==========  ==================
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from academic_core.domain.circuits.digital.components import ARITY_RANGE, GateKind
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.drc.w.negada": " negada",
    "dd.drc.buses_aplanan_bit_bit": "los buses se aplanan bit a bit antes del DRC; la anchura se comprueba en "
                                    "domain/digital/esquema.py",
    "dd.drc.gravedad_desconocida": "gravedad desconocida {gravedad}",
    "dd.drc.elements_debe_ser_diccionario": "elements debe ser un diccionario id → elemento",
    "dd.drc.max_fanout_debe_ser": "max_fanout debe ser un entero ≥ 1",
    "dd.drc.nombre_no_valido": "nombre no válido {eid}",
    "dd.drc.usa_letras_digitos_max": "usa letras, dígitos o _ (máx. 32) sin empezar por dígito",
    "dd.drc.entrada_sin_estimulo_valido": "entrada sin estímulo válido",
    "dd.drc.drenador_abierto_no_valido": "drenador abierto no válido {v}",
    "dd.drc.buffer_tres_estados_tiene": "un buffer de tres estados tiene dato y habilitación",
    "dd.drc.bus_une_2_64": "un bus une de 2 a 64 salidas",
    "dd.drc.tipo_elemento_desconocido": "tipo de elemento desconocido {kind}",
    "dd.drc.borralo_cambialo_entrada_puerta": "bórralo o cámbialo por una entrada o una puerta",
    "dd.drc.cable_mal_formado": "cable mal formado {w}",
    "dd.drc.cable_viene_no_existe": "el cable viene de {s}, que no existe",
    "dd.drc.cable_va_no_existe": "el cable va a {d}, que no existe",
    "dd.drc.cable_sale_salida_output": "un cable sale de una salida (OUTPUT)",
    "dd.drc.salida_solo_muestra_su": "una salida solo muestra su valor; conecta la puerta que la alimenta",
    "dd.drc.cable_entra": "un cable entra en {v}",
    "dd.drc.entradas_constantes_no_tienen": "las entradas y las constantes no tienen pines de entrada",
    "dd.drc.pin_no_existe": "el pin {p} no existe en {d}",
    "dd.drc.usa_pin_0": "usa un pin de 0 a {v}",
    "dd.drc.pin_recibe_dos_fuentes": "el pin {p} de {d} recibe dos fuentes ({prev} y {s}): cortocircuito",
    "dd.drc.deja_sola_fuente_pin": "deja una sola fuente en el pin",
    "dd.drc.salida_sin_conectar": "salida sin conectar",
    "dd.drc.conectala_red_debe_subir": "conéctala a la red que debe subir a 1",
    "dd.drc.conecta_puerta_entrada_debe": "conecta la puerta (o la entrada) que debe mostrar",
    "dd.drc.pin_sin_conectar": "pin {p} sin conectar",
    "dd.drc.conecta_entrada_u_otra": "conecta una entrada u otra puerta",
    "dd.drc.red_une_varias_fuentes": "la red {gid} une varias fuentes y {s} no es de tres estados ni de drenador "
                                     "abierto: cortocircuito",
    "dd.drc.solo_salidas_tres_estados": "solo salidas de tres estados o de drenador abierto pueden compartir una red",
    "dd.drc.recibe_varias_veces": "{kind} recibe varias veces {v}",
    "dd.drc.recibe_constante": "{kind} recibe la constante {v}",
    "dd.drc.recibe_su_negacion_vale": "{kind} recibe {x} y su negación ({s}): vale siempre {val}",
    "dd.drc.entrada_no_alimenta_ninguna": "la entrada no alimenta ninguna puerta",
    "dd.drc.fan_out_mayor": "fan-out {v} mayor que {max_fanout}",
    "dd.drc.reparte_carga_buffer_duplica": "reparte la carga con un buffer o duplica la puerta",
    "dd.drc.bucle_combinacional_entre": "bucle combinacional entre ",
    "dd.drc.rompe_realimentacion_biestable_dff": "rompe la realimentación con un biestable (DFF, TFF, JKFF o SRFF)",
    "dd.drc.tres_estados_drenador_abierto": "tres estados, drenador abierto o pull-up en {v}: el circuito puede dejar "
                                            "redes en Z o en conflicto (X)",
    "dd.drc.simulalo_temporizacion_motor_ampliado": "simúlalo en «Temporización» (motor ampliado); la tabla de verdad, "
                                                    "la equivalencia y el motor certificado no lo admiten",
    "dd.drc.biestables_circuito_tiene_estado": "biestables en {v}: el circuito tiene estado y no define una función de "
                                               "las entradas",
    "dd.drc.simulalo_temporizacion_modo_vivo": "simúlalo en «Temporización» o en el modo en vivo (motor ampliado); la "
                                               "tabla de verdad, la equivalencia combinacional y el motor certificado "
                                               "no lo admiten",
    "dd.drc.comprobacion_semantica_redundancias_no": "comprobación semántica de redundancias no hecha: ",
    "dd.drc.demas_reglas_si_comprobaron": "las demás reglas sí se comprobaron; la lógica redundante por tabla no se ha "
                                          "revisado en este diseño",
    "dd.drc.vale_siempre_cualquier_entrada": "{v} vale siempre {v2} para cualquier entrada",
    "dd.drc.sustituyela_constante_revisa_cableado": "sustitúyela por la constante o revisa el cableado",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.drc.a.elige_modo_const_toggle": "elige un modo: const, toggle o pattern",
    "dd.drc.a.usa_si_no": "usa sí o no",
    "dd.drc.a.entradas_admite": "{kind} con {n} entradas (admite {lo} a {hi})",
    "dd.drc.a.corrige_numero_entradas": "corrige el número de entradas",
    "dd.drc.a.entradas": "{kind} con {n} entradas",
    "dd.drc.a.no_valido": "{kind} con {v} no válido",
    "dd.drc.a.flanco_asc_desc_inicial": "flanco asc o desc, inicial 0, 1 o X, asíncronas sí o no",
    "dd.drc.a.cable_origen_puerta_pin": "un cable es (origen, puerta, pin)",
    "dd.drc.a.borra_cable_crea_elemento": "borra el cable o crea el elemento",
    "dd.drc.a.entrada_input": "una entrada (INPUT)",
    "dd.drc.a.constante": "una constante",
    "dd.drc.a.resistencia_pull_up_sin": "resistencia de pull-up sin conectar",
    "dd.drc.a.simplificable_idempotencia_xor_cancelacion": "es simplificable (idempotencia o, en XOR, cancelación)",
    "dd.drc.a.conectala_borrala": "conéctala o bórrala",
    "dd.drc.a.constante_no_alimenta_nada": "la constante no alimenta nada",
    "dd.drc.a.salida_puerta_no_usa": "la salida de la puerta no se usa",
    "dd.drc.a.llevala_salida_output_u": "llévala a una salida (OUTPUT) u otra puerta, o bórrala",
    "dd.drc.a.equivale_entrada": "{v} equivale a la entrada {v2}{neg}",
    "dd.drc.a.puerta_redundante_simplifica_logica": "la puerta es redundante: simplifica la lógica",
}
registrar(TEXTOS)

INPUT = "INPUT"
OUTPUT = "OUTPUT"                      # DL-3: salida explícita (sonda/LED), un pin
CONSTS = {"CONST0": 0, "CONST1": 1}    # DL-3: constantes, sin pines
GATES = tuple(k.value for k in GateKind)
#: DL-5: buffers de tres estados (pin 0 = dato, pin 1 = habilitación) y el nodo plano ``BUS``
#: que une varias salidas de tres estados en una red (lo crea el aplanado de etiquetas).
TRISTATE = ("BUFIF1", "BUFIF0")
BUS = "BUS"
#: DL-5: resistencia de pull-up (un pin, el de la red que sube a 1 cuando nadie la fija).
PULLUP = "PULLUP"
#: DL-8: biestables por flanco → pines de dato. Detrás van CLK y, con ``asincronas``, PRE'
#: y CLR' (activas a 0). Atributos: ``flanco`` (asc/desc), ``inicial`` (0, 1 o ``"X"`` desconocido; por defecto 0).
#: DL-8b: ``DLATCH`` es el latch D **por nivel**; su pin CLK es la habilitación EN y
#: ``flanco`` dice el nivel transparente (asc: EN = 1; desc: EN = 0).
FLIPFLOPS = {"DFF": ("D",), "TFF": ("T",), "JKFF": ("J", "K"), "SRFF": ("S", "R"),
             "DLATCH": ("D",)}
LATCHES = ("DLATCH",)
FLANCOS = ("asc", "desc")


def pines_biestable(e: Mapping) -> tuple[str, ...]:
    """Nombres de los pines de entrada de un biestable, en orden."""
    return FLIPFLOPS[e["type"]] + ("CLK",) + (("PRE'", "CLR'") if e.get("asincronas") is True
                                               else ())


def secuenciales(elements: Mapping[str, Mapping]) -> list[str]:
    """Biestables del diseño (DL-8): con ellos no hay función 0/1 de las entradas."""
    return sorted(k for k, e in elements.items() if isinstance(e, Mapping)
                  and e.get("type") in FLIPFLOPS)


def comparte_red(e) -> bool:
    """¿Puede esta fuente compartir red con otras? Tres estados o drenador abierto."""
    return isinstance(e, Mapping) and (e.get("type") in TRISTATE
                                       or (e.get("type") in GATES and e.get("od") is True))


def cinco_valores(elements: Mapping[str, Mapping]) -> list[str]:
    """Elementos que hacen que el circuito no defina una función 0/1 por sí mismo (tres
    estados, drenador abierto, pull-up, bus compartido): solo el motor ampliado los simula."""
    return sorted(k for k, e in elements.items() if isinstance(e, Mapping) and (
        e.get("type") in (*TRISTATE, BUS, PULLUP) or e.get("od") is True))
MODES = ("const", "toggle", "pattern")
DEFAULT_MAX_FANOUT = 8
#: Tope de entradas por puerta de digital-design/1 (``MAX_ARITY`` del editor; el
#: motor F8-Q admite más). Una prueba comprueba que ambos valores coinciden.
DESIGN_MAX_ARITY = 8
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")
_ORDER = {"error": 0, "aviso": 1, "info": 2}
#: Reglas que DL-0 sabe comprobar (las no aplicables están documentadas arriba).
RULES = ("DRC-01", "DRC-02", "DRC-02b", "DRC-03", "DRC-04", "DRC-05", "DRC-06", "DRC-07",
         "DRC-09", "DRC-10", "DRC-11", "DRC-13", "DRC-14")
NOT_APPLICABLE = {"DRC-08": _m("dd.drc.buses_aplanan_bit_bit")}


@dataclass(frozen=True, order=True)
class Hallazgo:
    """Un problema detectado, con arreglo sugerido."""

    gravedad: str     # "error" | "aviso" | "info"
    regla: str
    elemento: str
    mensaje: str
    arreglo: str

    def __post_init__(self):
        if self.gravedad not in _ORDER:
            raise _err(ValidationError, "INVALID_DRC",
                       _m("dd.drc.gravedad_desconocida", gravedad=_campo(self.gravedad, repr)))


def _sort_key(h: Hallazgo):
    return (_ORDER[h.gravedad], h.regla, h.elemento, h.mensaje)


def check_design(elements: Mapping[str, Mapping], wires: Iterable,
                 *, max_fanout: int = DEFAULT_MAX_FANOUT,
                 bloque_de: Mapping[str, str] | None = None,
                 semantica: bool = True) -> tuple[Hallazgo, ...]:
    """Revisa un diseño y devuelve los hallazgos ordenados (errores primero).
    ``semantica=False`` omite DRC-10 semántico (tablas de verdad de cada puerta), que solo
    da avisos: lo usa quien solo necesita saber si hay errores (el modo en vivo)."""
    if not isinstance(elements, Mapping):
        raise _err(ValidationError, "INVALID_DRC", _m("dd.drc.elements_debe_ser_diccionario"))
    if isinstance(max_fanout, bool) or not isinstance(max_fanout, int) or max_fanout < 1:
        raise _err(ValidationError, "INVALID_DRC", _m("dd.drc.max_fanout_debe_ser"))
    out: list[Hallazgo] = []
    add = out.append

    # DRC-07 / DRC-11: nombres y tipos
    gates: dict[str, tuple[str, int]] = {}
    pins: dict[str, int] = {}          # elementos con pines de entrada: puertas y salidas
    for eid, e in elements.items():
        if not isinstance(eid, str) or not _ID.fullmatch(eid):
            add(Hallazgo("error", "DRC-07", str(eid), _m("dd.drc.nombre_no_valido", eid=_campo(eid, repr)),
                         _m("dd.drc.usa_letras_digitos_max")))
        kind = e.get("type") if isinstance(e, Mapping) else None
        if kind == INPUT:
            if e.get("mode") not in MODES:
                add(Hallazgo("aviso", "DRC-05", str(eid), _m("dd.drc.entrada_sin_estimulo_valido"),
                             _m("dd.drc.a.elige_modo_const_toggle")))
        elif kind in GATES:
            if "od" in e and not isinstance(e["od"], bool):
                add(Hallazgo("error", "DRC-11", str(eid), _m("dd.drc.drenador_abierto_no_valido",
                                                             v=_campo(e['od'], repr)),
                             _m("dd.drc.a.usa_si_no")))
            n = e.get("n")
            lo, hi = ARITY_RANGE[GateKind(kind)]
            hi = min(hi, DESIGN_MAX_ARITY)
            if isinstance(n, bool) or not isinstance(n, int) or not lo <= n <= hi:
                add(Hallazgo("error", "DRC-11", str(eid),
                             _m("dd.drc.a.entradas_admite", kind=_v(kind), n=_campo(n, repr), lo=_v(lo), hi=_v(hi)),
                             _m("dd.drc.a.corrige_numero_entradas")))
                continue
            gates[eid] = (kind, n)
            pins[eid] = n
        elif kind in TRISTATE or kind == BUS:
            n = e.get("n")
            ok = (n == 2) if kind in TRISTATE else (isinstance(n, int) and not isinstance(n, bool)
                                                   and 2 <= n <= 64)
            if not ok:
                add(Hallazgo("error", "DRC-11", str(eid), _m("dd.drc.a.entradas", kind=_v(kind), n=_campo(n, repr)),
                             _m("dd.drc.buffer_tres_estados_tiene")
                             if kind in TRISTATE else _m("dd.drc.bus_une_2_64")))
                continue
            gates[eid] = (kind, n)
            pins[eid] = n
        elif kind in FLIPFLOPS:
            mal = [k for k, ok in (("asincronas", isinstance(e.get("asincronas", False), bool)),
                                   ("flanco", e.get("flanco", "asc") in FLANCOS),
                                   ("inicial", e.get("inicial", 0) in (0, 1, "X")
                                    and not isinstance(e.get("inicial", 0), bool)))
                   if not ok]
            if mal:
                add(Hallazgo("error", "DRC-11", str(eid), _m("dd.drc.a.no_valido", kind=_v(kind), v=_v(', '.join(mal))),
                             _m("dd.drc.a.flanco_asc_desc_inicial")))
                continue
            n = len(pines_biestable(e))
            gates[eid] = (kind, n)
            pins[eid] = n
        elif kind in (OUTPUT, PULLUP):
            pins[eid] = 1
        elif kind in CONSTS:
            pass
        else:
            add(Hallazgo("error", "DRC-11", str(eid), _m("dd.drc.tipo_elemento_desconocido", kind=_campo(kind, repr)),
                         _m("dd.drc.borralo_cambialo_entrada_puerta")))

    # Cables: DRC-03 (dos fuentes en un pin), DRC-07 (referencias), DRC-11 (pin)
    src_of: dict[tuple[str, int], str] = {}
    fanout: dict[str, int] = {}
    contados: set[tuple[str, str]] = set()                  # (fuente, bloque): un bloque es una sola carga, no todas sus puertas
    for w in wires:
        try:
            s, d, p = w
        except (TypeError, ValueError):
            add(Hallazgo("error", "DRC-07", "?", _m("dd.drc.cable_mal_formado", w=_campo(w, repr)),
                         _m("dd.drc.a.cable_origen_puerta_pin")))
            continue
        if s not in elements:
            add(Hallazgo("error", "DRC-07", str(d), _m("dd.drc.cable_viene_no_existe", s=_campo(s, repr)),
                         _m("dd.drc.a.borra_cable_crea_elemento")))
            continue
        if d not in elements:
            add(Hallazgo("error", "DRC-07", str(s), _m("dd.drc.cable_va_no_existe", d=_campo(d, repr)),
                         _m("dd.drc.a.borra_cable_crea_elemento")))
            continue
        if isinstance(elements[s], Mapping) and elements[s].get("type") == OUTPUT:
            add(Hallazgo("error", "DRC-11", str(s), _m("dd.drc.cable_sale_salida_output"),
                         _m("dd.drc.salida_solo_muestra_su")))
            continue
        if d not in pins:
            if isinstance(elements[d], Mapping) and elements[d].get("type") in (INPUT, *CONSTS):
                add(Hallazgo("error", "DRC-11", str(d),
                             _m("dd.drc.cable_entra",
                                v=_v(_m("dd.drc.a.entrada_input") if elements[d].get('type') == INPUT
                                     else _m("dd.drc.a.constante"))),
                             _m("dd.drc.entradas_constantes_no_tienen")))
            continue
        if isinstance(p, bool) or not isinstance(p, int) or not 0 <= p < pins[d]:
            add(Hallazgo("error", "DRC-11", str(d), _m("dd.drc.pin_no_existe", p=_campo(p, repr), d=_v(d)),
                         _m("dd.drc.usa_pin_0", v=_v(pins[d] - 1))))
            continue
        prev = src_of.get((d, p))
        if prev is not None:
            add(Hallazgo("error", "DRC-03", str(d),
                         _m("dd.drc.pin_recibe_dos_fuentes", p=_v(p), d=_v(d), prev=_v(prev), s=_v(s)),
                         _m("dd.drc.deja_sola_fuente_pin")))
            continue
        src_of[(d, p)] = s
        en_bloque = (bloque_de or {}).get(d)
        if en_bloque is None or (bloque_de or {}).get(s) == en_bloque or (s, en_bloque) not in contados:
            fanout[s] = fanout.get(s, 0) + 1
            if en_bloque is not None:
                contados.add((s, en_bloque))

    # DRC-01 en las salidas explícitas (y en las resistencias de pull-up)
    for oid in sorted(set(pins) - set(gates)):
        if src_of.get((oid, 0)) is None:
            es_pu = isinstance(elements.get(oid), Mapping) and elements[oid].get("type") == PULLUP
            add(Hallazgo("error", "DRC-01", oid,
                         _m("dd.drc.a.resistencia_pull_up_sin") if es_pu else _m("dd.drc.salida_sin_conectar"),
                         _m("dd.drc.conectala_red_debe_subir") if es_pu
                         else _m("dd.drc.conecta_puerta_entrada_debe")))

    # DRC-01, DRC-09, DRC-10
    for gid, (kind, n) in sorted(gates.items()):
        ins = [src_of.get((gid, p)) for p in range(n)]
        for p, s in enumerate(ins):
            if s is None:
                add(Hallazgo("error", "DRC-01", gid, _m("dd.drc.pin_sin_conectar", p=_v(p)),
                             _m("dd.drc.conecta_entrada_u_otra")))
        conn = [s for s in ins if s is not None]
        if kind == BUS:
            for s in conn:
                if not comparte_red(elements.get(s)):
                    add(Hallazgo("error", "DRC-03", gid, _m("dd.drc.red_une_varias_fuentes", gid=_v(gid), s=_v(s)),
                                 _m("dd.drc.solo_salidas_tres_estados")))
            continue
        if kind in TRISTATE or kind in FLIPFLOPS:
            continue
        reps = sorted({s for s in conn if conn.count(s) > 1})
        if kind in ("NAND", "NOR") and len(conn) == n and len(set(conn)) == 1:
            reps = []  # NAND(x, x) / NOR(x, x): inversor por diseño (síntesis solo NAND/NOR)
        if reps:
            add(Hallazgo("info", "DRC-09", gid,
                         _m("dd.drc.recibe_varias_veces", kind=_v(kind), v=_v(', '.join(reps))),
                         _m("dd.drc.a.simplificable_idempotencia_xor_cancelacion")))
        ks = sorted({s for s in conn if isinstance(elements.get(s), Mapping)
                     and elements[s].get("type") in CONSTS})
        if ks:
            add(Hallazgo("info", "DRC-10", gid, _m("dd.drc.recibe_constante", kind=_v(kind), v=_v(', '.join(ks))),
                         "simplifica: x·1 = x, x·0 = 0, x + 0 = x, x + 1 = 1, x ⊕ 1 = x'"))
        if kind in ("AND", "NAND", "OR", "NOR"):
            for s in set(conn):
                if s in gates and gates[s] == ("NOT", 1):
                    x = src_of.get((s, 0))
                    if x is not None and x in conn:
                        val = {"AND": "0", "NAND": "1", "OR": "1", "NOR": "0"}[kind]
                        add(Hallazgo("info", "DRC-10", gid,
                                     _m("dd.drc.recibe_su_negacion_vale", kind=_v(kind), x=_v(x), s=_v(s), val=_v(val)),
                                     "simplifica: x·x' = 0, x + x' = 1"))

    # DRC-02, DRC-02b y DRC-06
    con_salidas = any(isinstance(e, Mapping) and e.get("type") == OUTPUT for e in elements.values())
    for eid, e in sorted(elements.items(), key=lambda kv: str(kv[0])):
        tipo = e.get("type") if isinstance(e, Mapping) else None
        if tipo == INPUT and fanout.get(eid, 0) == 0:
            add(Hallazgo("aviso", "DRC-02b", str(eid), _m("dd.drc.entrada_no_alimenta_ninguna"),
                         _m("dd.drc.a.conectala_borrala")))
        elif tipo in CONSTS and fanout.get(eid, 0) == 0:
            add(Hallazgo("aviso", "DRC-02b", str(eid), _m("dd.drc.a.constante_no_alimenta_nada"),
                         _m("dd.drc.a.conectala_borrala")))
        elif con_salidas and eid in gates and fanout.get(eid, 0) == 0:
            add(Hallazgo("aviso", "DRC-02", str(eid), _m("dd.drc.a.salida_puerta_no_usa"),
                         _m("dd.drc.a.llevala_salida_output_u")))
        if fanout.get(eid, 0) > max_fanout:
            add(Hallazgo("aviso", "DRC-06", str(eid),
                         _m("dd.drc.fan_out_mayor", v=_v(fanout[eid]), max_fanout=_v(max_fanout)),
                         _m("dd.drc.reparte_carga_buffer_duplica")))

    # DRC-04: bucle combinacional (Tarjan iterativo sobre puertas)
    succ: dict[str, list[str]] = {g: [] for g in gates}
    for (d, _p), s in src_of.items():
        if s in gates and d in gates and gates[s][0] not in FLIPFLOPS \
                and gates[d][0] not in FLIPFLOPS:
            succ[s].append(d)
    for comp in _sccs(succ):
        if len(comp) > 1 or comp[0] in succ[comp[0]]:
            add(Hallazgo("error", "DRC-04", comp[0],
                         _junto(_m("dd.drc.bucle_combinacional_entre"), ", ".join(comp)),
                         _m("dd.drc.rompe_realimentacion_biestable_dff")))

    tres = cinco_valores(elements)
    if tres:
        add(Hallazgo("info", "DRC-13", tres[0], _m("dd.drc.tres_estados_drenador_abierto", v=_v(', '.join(tres[:6]))),
                     _m("dd.drc.simulalo_temporizacion_motor_ampliado")))

    seq = secuenciales(elements)
    if seq:
        add(Hallazgo("info", "DRC-14", seq[0], _m("dd.drc.biestables_circuito_tiene_estado", v=_v(', '.join(seq[:6]))),
                     _m("dd.drc.simulalo_temporizacion_modo_vivo")))

    # DRC-10 (semántico): con el diseño sin errores, cada puerta se traduce a expresión
    # y se mira su tabla: salida constante, o igual a una entrada (o a su negación).
    if semantica and not any(h.gravedad == "error" for h in out) and gates and not tres \
            and not seq:
        out.extend(_redundancias(elements, src_of, gates,
                                 {h.elemento for h in out if h.regla in ("DRC-09", "DRC-10")}))

    return tuple(sorted(out, key=_sort_key))


def _redundancias(elements, src_of, gates, ya: set[str]) -> list[Hallazgo]:
    from academic_core.domain.digital.boolean.truth import MAX_VARIABLES, truth_table
    from academic_core.domain.digital.circuit_expr import exprs_sin_comprobar

    try:
        f = exprs_sin_comprobar(elements, [(s, d, p) for (d, p), s in src_of.items()])
    except ValidationError as exc:
        # p. ej. una cadena más profunda que MAX_EXPR_DEPTH: la parte semántica no se puede
        # hacer, y se dice (no se da por comprobada); las reglas estructurales sí se hicieron
        return [Hallazgo("info", "DRC-10", "*",
                         _junto(_m("dd.drc.comprobacion_semantica_redundancias_no"), exc.message.split(": ", 1)[-1]),
                         _m("dd.drc.demas_reglas_si_comprobaron"))]
    if not f.orden or len(f.orden) > MAX_VARIABLES:
        return []
    tt = truth_table(dict(f.exprs), f.orden)
    nombre = {v: i for i, v in f.variables}
    full = tt.full
    cols = {v: truth_table(_var(v), f.orden).ones[0] for v in f.orden}
    out = []
    for g in sorted(gates):
        if g in ya:
            continue
        m = tt.ones[tt.outputs.index(g)]
        if m in (0, full):
            out.append(Hallazgo("info", "DRC-10", g,
                                _m("dd.drc.vale_siempre_cualquier_entrada", v=_v(gates[g][0]), v2=_v(1 if m else 0)),
                                _m("dd.drc.sustituyela_constante_revisa_cableado")))
            continue
        if gates[g] == ("NOT", 1) and src_of.get((g, 0)) in nombre:
            continue  # un inversor de una entrada es su negación por diseño
        if gates[g][0] in ("NAND", "NOR") and src_of.get((g, 0)) in nombre and \
                {src_of.get((g, p)) for p in range(gates[g][1])} == {src_of.get((g, 0))}:
            continue  # NAND(x, x) / NOR(x, x) de una entrada: inversor por diseño
        for v, c in cols.items():
            if m in (c, full ^ c) and not (len(f.orden) == 1 and gates[g][0] == "NOT"):
                neg = "" if m == c else _m("dd.drc.w.negada")
                out.append(Hallazgo("info", "DRC-10", g,
                                    _m("dd.drc.a.equivale_entrada", v=_v(gates[g][0]), v2=_v(nombre[v]), neg=_v(neg)),
                                    _m("dd.drc.a.puerta_redundante_simplifica_logica")))
                break
    return out


def _var(name: str):
    from academic_core.domain.digital.boolean.expr import Var
    return Var(name)


def _sccs(succ: Mapping[str, list[str]]) -> list[list[str]]:
    """Componentes fuertemente conexas (Tarjan, sin recursión), en orden determinista."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on: set[str] = set()
    stack: list[str] = []
    out: list[list[str]] = []
    counter = 0
    for root in sorted(succ):
        if root in index:
            continue
        work = [(root, iter(sorted(succ[root])))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(succ[w]))))
                    advanced = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                out.append(sorted(comp))
    return sorted(out)
