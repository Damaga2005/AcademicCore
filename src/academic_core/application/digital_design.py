# SPDX-License-Identifier: MIT
"""Editable digital circuit (``digital-design/1`` and ``/2``): pure data + edit operations, no Qt.

The design is what the visual editor manipulates: INPUT blocks (with a
stimulus) and gates joined by wires and, since DL-3, explicit outputs,
constants, buses (``width``, separators and joiners), net labels, notes and
rotation (``domain.digital.esquema``). ``build()`` flattens it and turns it into a
certified ``DigitalCircuit`` using only the F8-Q constructors, so nothing is
simulated here. Net id = element id (a bus bit is ``id_k``); every element is
probed under its own id. A design that uses nothing from DL-3 is still saved
as ``digital-design/1``, byte-compatible with older files.
"""

from __future__ import annotations

import copy
import json
import re
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.digital import (
    DigitalCircuit,
    DigitalComponent,
    DigitalProbe,
    GateKind,
    LogicState,
    PatternStimulus,
    ToggleStimulus,
)
from academic_core.domain.circuits.digital.components import ARITY_RANGE
from academic_core.domain.circuits.digital.core import MAX_NETS
from academic_core.domain.circuits.digital.trace import MAX_PROBES
from academic_core.domain.digital import esquema as E
from academic_core.domain.digital import json_seguro
from academic_core.domain.digital import visores as V
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.design.no_es_fuente": "{src} no es una fuente",
    "app.design.no_numero": "{what}: '{text}' no es un número",
    "app.design.debe_ser_numero_0": "{what}: debe ser un número ≥ 0",
    "app.design.maximo_elementos": "máximo {max_elements} elementos",
    "app.design.constante_vale_0_1": "una constante vale 0 o 1",
    "app.design.nombre_red_usa_letras": "el nombre de red usa letras, dígitos o _ y no empieza por dígito",
    "app.design.bus_tiene_2_bits": "un bus tiene de 2 a {max_bus} bits",
    "app.design.no_componente_biblioteca": "{eid} no es un componente de la biblioteca",
    "app.design.no_subcircuito": "{eid} no es un subcircuito",
    "app.design.no_componente_ni_subcircuito": "{eid} no es un componente ni un subcircuito",
    "app.design.solo_puertas_logicas_pueden": "solo las puertas lógicas pueden ser de drenador abierto",
    "app.design.drenador_abierto_si_no": "drenador abierto: sí o no",
    "app.design.solo_entradas_salidas_separadores": "solo las entradas, salidas, separadores y uniones tienen anchura",
    "app.design.anchura_va_bits": "la anchura va de {lo} a {max_bus} bits",
    "app.design.solo_salidas_tienen_vista": "solo las salidas tienen vista",
    "app.design.solo_etiquetas_tienen_nombre": "solo las etiquetas tienen nombre de red",
    "app.design.nombre_red_usa_letras_2": "el nombre de red usa letras, dígitos o _ y no empieza por dígito",
    "app.design.solo_notas_tienen_texto": "solo las notas tienen texto",
    "app.design.nota_tiene_como_mucho": "una nota tiene como mucho {max_nota} caracteres",
    "app.design.no_puede_mover_fuera": "no se puede mover fuera del lienzo",
    "app.design.selecciona_menos_dos_elementos": "selecciona al menos dos elementos para alinear",
    "app.design.alineacion_desconocida": "alineación desconocida: {how}",
    "app.design.selecciona_menos_tres_elementos": "selecciona al menos tres elementos para distribuir",
    "app.design.eje_desconocido": "eje desconocido: {axis}",
    "app.design.portapapeles_no_contiene_fragmento": "el portapapeles no contiene un fragmento de circuito",
    "app.design.portapapeles_no_contiene_fragmento_2": "el portapapeles no contiene un fragmento de circuito",
    "app.design.maximo_elementos_2": "máximo {max_elements} elementos",
    "app.design.fragmento_elemento_desconocido": "fragmento con un elemento desconocido",
    "app.design.puerta_desconocida": "puerta desconocida: {kind}",
    "app.design.solo_puertas_biestables_tienen": "solo las puertas y los biestables tienen retardo",
    "app.design.debe_ser_0": "{que} debe ser ≥ 0",
    "app.design.solo_biestables_tienen_flanco": "solo los biestables tienen flanco, valor inicial y asíncronas",
    "app.design.flanco_asc_desc": "flanco: asc o desc",
    "app.design.valor_inicial_0_1": "valor inicial: 0, 1 o «X» (desconocido, como al encender sin reset)",
    "app.design.asincronas_si_no": "asíncronas: sí o no",
    "app.design.nombre_usa_letras_digitos": "el nombre usa letras, dígitos o _ (máx. 32) y no empieza por dígito",
    "app.design.ya_existe": "ya existe '{new}'",
    "app.design.salida_no_alimenta_nada": "una salida no alimenta nada",
    "app.design.nota_no_senal": "una nota no es una señal",
    "app.design.elige_bit_separador_split": "elige un bit del separador (split.k)",
    "app.design.elige_pin_salida_componente": "elige un pin de salida del componente (id.k)",
    "app.design.elige_pin_salida_subcircuito": "elige un pin de salida del subcircuito (id.k)",
    "app.design.entrada_no_tiene_pines": "una entrada no tiene pines de entrada",
    "app.design.no_tiene_pines_entrada": "{dst} no tiene pines de entrada",
    "app.design.no_tiene_pin": "{dst} no tiene el pin {pin}",
    "app.design.puerta_no_puede_alimentarse": "una puerta no puede alimentarse a sí misma",
    "app.design.entrada_no_tiene_numero": "una entrada no tiene número de pines",
    "app.design.pines_biestable_fija_su": "los pines de un biestable los fija su tipo (y las asíncronas)",
    "app.design.buffer_tres_estados_tiene": "un buffer de tres estados tiene dos pines (dato y habilitación)",
    "app.design.admite_entradas": "{v} admite de {lo} a {v2} entradas",
    "app.design.solo_entradas_tienen_estimulo": "solo las entradas tienen estímulo",
    "app.design.modo_desconocido": "modo desconocido: {v}",
    "app.design.debe_ser_0_2": "{key} debe ser > 0",
    "app.design.count_debe_estar_entre": "count debe estar entre 1 y 1000",
    "app.design.patron_usa_h_l": "el patrón usa H/L (o 1/0), de 1 a 64 símbolos",
    "app.design.no_existe_elemento": "no existe el elemento '{eid}'",
    "app.design.posicion_no_valida": "posición no válida en {eid}",
    "app.design.drenador_abierto_no_valido": "drenador abierto no válido en {eid}",
    "app.design.retardo_no_valido": "retardo no válido en {eid}",
    "app.design.campos_desconocidos": "campos desconocidos en {eid}: {v}",
    "app.design.asincronas_no_validas": "asíncronas no válidas en {eid}",
    "app.design.retardo_no_valido_2": "retardo no válido en {eid}",
    "app.design.campos_desconocidos_2": "campos desconocidos en {eid}: {v}",
    "app.design.tipo_desconocido": "tipo desconocido en {eid}",
    "app.design.giro_volteo_no_valido": "giro o volteo no válido en {eid}",
    "app.design.tiene_biestables_motor_certificado": "tiene biestables: el motor certificado no los admite; simúlalo "
                                                     "en «Temporización» o en el modo en vivo (motor ampliado)",
    "app.design.tiene_tres_estados_drenador": "tiene tres estados, drenador abierto o pull-up: el motor certificado no "
                                              "los admite; simúlalo en «Temporización» (motor ampliado)",
    "app.design.anade_menos_puerta": "añade al menos una puerta",
    "app.design.pin_sin_conectar": "{gid}: pin {pin} sin conectar",
    "app.design.salida_sin_conectar": "{v}: salida sin conectar",
    "app.design.circuito_aplanado_tiene_redes": "el circuito aplanado tiene {n} redes y el motor certificado admite "
                                                "{max_nets}",
    "app.design.historia_modo_vivo_admite": "la historia del modo en vivo admite {max_historia} pasos; reinicia",
    "app.design.no_tiene_arreglo_automatico": "{regla} en {elemento} no tiene arreglo automático",
    "app.design.borrado_no_alimentaba_nada": "Borrado {eid}, que no alimentaba nada.",
    "app.design.entradas_repetidas_quitadas_xx": "{eid}: entradas repetidas quitadas (x·x = x, x + x = x).",
    "app.design.no_constante_tabla_verdad": "{eid} no es constante en la tabla de verdad",
    "app.design.sustituida_constante": "{eid} sustituida por la constante {valor}.",
    "app.design.analizador_muestra_como_mucho": "el analizador muestra como mucho {max_probes} señales y el circuito "
                                                "tiene {n} entradas y salidas",
    "app.design.formato_desconocido_esperaba_digital": "formato desconocido (se esperaba digital-design/1 o /2)",
    "app.design.demasiados_elementos": "demasiados elementos",
    "app.design.id_no_valido": "id no válido: {eid}",
    "app.design.elemento_no_valido": "elemento no válido: {eid}",
    "app.design.tipo_desconocido_2": "tipo desconocido en {eid}",
    "app.design.archivo_no_diseno_digital": "el archivo no es un diseño digital válido",
    "app.design.dos_cables_llegan_pin": "dos cables llegan al pin {p} de {t}",
    "app.design.subcircuito_necesita_diseno_elements": "un subcircuito necesita un diseño (elements y wires)",
}
registrar(TEXTOS)

SCHEMA = "digital-design/1"
SCHEMA_V2 = "digital-design/2"
INPUT = "INPUT"
OUTPUT = "OUTPUT"
CONST0, CONST1 = "CONST0", "CONST1"
LABEL, SPLIT, JOIN, NOTE = E.LABEL, E.SPLIT, E.JOIN, E.NOTE
GATES = tuple(k.value for k in GateKind)
#: DL-5: buffers de tres estados (solo en el motor ampliado; no van a ``build()``).
TRISTATE = E.TRISTATE
PULLUP = E.PULLUP
#: DL-8: biestables por flanco (solo en el motor ampliado; no van a ``build()``).
FLIPFLOPS = tuple(E.FLIPFLOPS)
MAX_HISTORIA = 2000
#: Visores de la paleta (§9.5): tipo de herramienta → (vista, anchura, filas)
VISORES = {"LED": ("led", 1, None), "BARRA": ("barra", 8, None), "SEG7D": ("7seg", 8, None),
           "HEXD": ("hex", 4, None), "MATRIZ": ("matriz", 16, 4)}
#: Elementos que el editor admite (DL-3, §6.3: ≥ 5 000 con desplazamiento fluido). El
#: motor certificado admite ``MAX_NETS`` redes: ``build()`` lo comprueba tras aplanar.
MAX_ELEMENTS = 5000
MAX_ARITY = 8
MODES = ("const", "toggle", "pattern")
_L, _H = LogicState.LOW, LogicState.HIGH
_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_DESIGN: {msg}"), msg)


def _dec(text, what: str) -> Decimal:
    try:
        v = Decimal(str(text).strip())
    except InvalidOperation:
        raise _bad(_m("app.design.no_numero", what=_v(what), text=_v(text))) from None
    if not v.is_finite() or v < 0:
        raise _bad(_m("app.design.debe_ser_numero_0", what=_v(what)))
    return v


def default_stim(index: int) -> dict:
    """Distinct rates so a fresh design already shows every input combination."""
    return {"mode": "toggle", "initial": "LOW", "first": "HIGH", "start": "0.5",
            "period": str(Decimal("0.5") * (2 ** index)), "count": max(2, 8 >> index),
            "step": "1", "states": "HLH"}


class DigitalDesign:
    def __init__(self, name: str = "mi-circuito"):
        self.name = name
        self.elements: dict[str, dict] = {}
        self.wires: list[tuple[str, str, int]] = []  # (source id, gate id, input pin)

    # -- editing ---------------------------------------------------------------
    def _new_id(self, prefix: str) -> str:
        if len(self.elements) >= MAX_ELEMENTS:
            raise _bad(_m("app.design.maximo_elementos", max_elements=_v(MAX_ELEMENTS)))
        k = 1
        while f"{prefix}{k}" in self.elements:
            k += 1
        return f"{prefix}{k}"

    def add_input(self, x: int = 0, y: int = 0, width: int = 1) -> str:
        n = sum(1 for e in self.elements.values() if e["type"] == INPUT)
        eid = self._new_id("in")
        self.elements[eid] = {"type": INPUT, "x": x, "y": y, **default_stim(n)}
        if width != 1:
            self.set_width(eid, width)
        return eid

    def add_output(self, x: int = 0, y: int = 0, width: int = 1) -> str:
        eid = self._new_id("out")
        self.elements[eid] = {"type": OUTPUT, "x": x, "y": y}
        if width != 1:
            self.set_width(eid, width)
        return eid

    def add_const(self, value: int, x: int = 0, y: int = 0) -> str:
        if value not in (0, 1) or isinstance(value, bool):
            raise _bad(_m("app.design.constante_vale_0_1"))
        eid = self._new_id(f"k{value}_")
        self.elements[eid] = {"type": CONST1 if value else CONST0, "x": x, "y": y}
        return eid

    def add_label(self, net: str, x: int = 0, y: int = 0) -> str:
        if not _ID.fullmatch(net or ""):
            raise _bad(_m("app.design.nombre_red_usa_letras"))
        eid = self._new_id("lbl")
        self.elements[eid] = {"type": LABEL, "x": x, "y": y, "net": net}
        return eid

    def add_note(self, text: str, x: int = 0, y: int = 0) -> str:
        eid = self._new_id("nota")
        self.elements[eid] = {"type": NOTE, "x": x, "y": y, "text": ""}
        self.set_text(eid, text)
        return eid

    def add_split(self, width: int, x: int = 0, y: int = 0) -> str:
        return self._add_bus(SPLIT, "split", width, x, y)

    def add_join(self, width: int, x: int = 0, y: int = 0) -> str:
        return self._add_bus(JOIN, "join", width, x, y)

    def _add_bus(self, kind, prefix, width, x, y) -> str:
        if not isinstance(width, int) or not 2 <= width <= E.MAX_BUS:
            raise _bad(_m("app.design.bus_tiene_2_bits", max_bus=_v(E.MAX_BUS)))
        eid = self._new_id(prefix)
        self.elements[eid] = {"type": kind, "x": x, "y": y, "width": width}
        return eid

    def add(self, kind: str, x: int = 0, y: int = 0) -> str:
        """Coloca un elemento por su tipo con valores por defecto (paleta, autocompletado)."""
        if kind == INPUT:
            return self.add_input(x, y)
        if kind == OUTPUT:
            return self.add_output(x, y)
        if kind in (CONST0, CONST1):
            return self.add_const(int(kind[-1]), x, y)
        if kind == LABEL:
            return self.add_label("red", x, y)
        if kind == NOTE:
            return self.add_note("nota", x, y)
        if kind == SPLIT:
            return self.add_split(4, x, y)
        if kind == JOIN:
            return self.add_join(4, x, y)
        if kind == PULLUP:
            return self.add_pullup(x, y)
        if kind in VISORES:                                  # DL-9 §9.5: salida con vista
            vista, w, filas = VISORES[kind]
            eid = self.add_output(x, y, width=w)
            self.set_vista(eid, vista, filas)
            return eid
        if kind.endswith("_OD") and kind[:-3] in GATES:     # puerta de drenador abierto
            eid = self.add_gate(kind[:-3], x, y)
            self.set_od(eid)
            return eid
        return self.add_gate(kind, x, y)

    def add_msi(self, componente: str, params: dict | None = None, x: int = 0, y: int = 0) -> str:
        """Componente de la biblioteca de DL-9 (``msi.CATALOGO``) con sus parámetros. Falla
        si el tipo o los parámetros no son válidos (no se coloca nada)."""
        e = {"type": E.MSI, "x": x, "y": y, "componente": componente, "params": dict(params or {})}
        inn = E.interior(e)
        if isinstance(inn, str):
            raise _bad(inn)
        eid = self._new_id(re.sub(r"[^a-z0-9]", "", componente.lower()) or "msi")
        self.elements[eid] = e
        return eid

    def set_msi(self, eid: str, params: dict) -> None:
        """Cambia los parámetros de un componente; quita los cables de pines que ya no
        existen."""
        e = self._el(eid)
        if e["type"] != E.MSI:
            raise _bad(_m("app.design.no_componente_biblioteca", eid=_v(eid)))
        nuevo = {**e, "params": dict(params)}
        inn = E.interior(nuevo)
        if isinstance(inn, str):
            raise _bad(inn)
        e["params"] = dict(params)
        self._recortar_pines(eid, inn)

    def add_sub(self, diseno: DigitalDesign | dict, nombre: str = "sub", x: int = 0, y: int = 0) -> str:
        """Subcircuito: una copia de otro diseño (sus INPUT son los pines de entrada y sus
        OUTPUT los de salida, en orden natural de nombre). Falla si ese diseño tiene errores
        o no tiene salidas."""
        d = _diseno_de(diseno)
        e = {"type": E.SUB, "x": x, "y": y, "nombre": str(nombre)[:40], "diseno": d}
        inn = E.interior(e)
        if isinstance(inn, str):
            raise _bad(inn)
        eid = self._new_id(re.sub(r"[^A-Za-z0-9_]", "", str(nombre))[:20] or "sub")
        self.elements[eid] = e
        return eid

    def set_sub(self, eid: str, diseno: DigitalDesign | dict) -> None:
        """Sustituye el interior de un subcircuito (al editarlo al abrirlo)."""
        e = self._el(eid)
        if e["type"] != E.SUB:
            raise _bad(_m("app.design.no_subcircuito", eid=_v(eid)))
        nuevo = {**e, "diseno": _diseno_de(diseno)}
        inn = E.interior(nuevo)
        if isinstance(inn, str):
            raise _bad(inn)
        e["diseno"] = nuevo["diseno"]
        self._recortar_pines(eid, inn)

    def _recortar_pines(self, eid: str, inn) -> None:
        nin, nout = len(inn.entradas), len(inn.salidas)
        self.wires = [w for w in self.wires
                      if not (w[1] == eid and w[2] >= nin)
                      and not (_base(w[0]) == eid and (_bit_de(w[0], eid) or 0) >= nout)]

    def interior(self, eid: str):
        """Lo que hay dentro de un componente o subcircuito (``esquema.Interior``)."""
        e = self._el(eid)
        if e["type"] not in E.BLOQUES:
            raise _bad(_m("app.design.no_componente_ni_subcircuito", eid=_v(eid)))
        inn = E.interior(e)
        if isinstance(inn, str):
            raise _bad(inn)
        return inn

    def abrir(self, eid: str) -> DigitalDesign:
        """El interior como diseño que se puede ver (y, en un subcircuito, editar): el de un
        subcircuito es su diseño tal cual; el de un componente, su red de puertas con sus
        pines como entradas y salidas de bus y colocada por niveles."""
        e = self._el(eid)
        if e["type"] == E.SUB:
            d = DigitalDesign(str(e.get("nombre") or eid))
            d.elements = copy.deepcopy(e["diseno"]["elements"])
            d.wires = [tuple(w) for w in e["diseno"]["wires"]]
            return d
        return _diseno_de_componente(self.interior(eid), str(e.get("componente")))

    def add_pullup(self, x: int = 0, y: int = 0) -> str:
        """Resistencia de pull-up (DL-5): su pin se conecta a la red que sube a 1."""
        eid = self._new_id("pullup")
        self.elements[eid] = {"type": PULLUP, "x": x, "y": y}
        return eid

    def set_od(self, gid: str, on: bool = True) -> None:
        """Drenador abierto en una puerta (DL-5): solo tira a 0; donde daría 1 deja la red
        flotando. Varias puertas así pueden compartir red (AND cableado con un pull-up)."""
        g = self._el(gid)
        if g["type"] not in GATES:
            raise _bad(_m("app.design.solo_puertas_logicas_pueden"))
        if not isinstance(on, bool):
            raise _bad(_m("app.design.drenador_abierto_si_no"))
        if on:
            g["od"] = True
        else:
            g.pop("od", None)

    def set_width(self, eid: str, width: int) -> None:
        e = self._el(eid)
        if e["type"] not in (INPUT, OUTPUT, SPLIT, JOIN):
            raise _bad(_m("app.design.solo_entradas_salidas_separadores"))
        lo = 2 if e["type"] in (SPLIT, JOIN) else 1
        if isinstance(width, bool) or not isinstance(width, int) or not lo <= width <= E.MAX_BUS:
            raise _bad(_m("app.design.anchura_va_bits", lo=_v(lo), max_bus=_v(E.MAX_BUS)))
        if width == 1:
            e.pop("width", None)
        else:
            e["width"] = width
        if e["type"] == OUTPUT and "vista" in e and V.comprobar(
                V.vista_de(e), width, e.get("filas"), e.get("base")):
            for k in ("vista", "filas", "base"):          # la vista ya no cabe: vuelve a sonda
                e.pop(k, None)
        if e["type"] == JOIN:
            self.wires = [w for w in self.wires if w[1] != eid or w[2] < width]
        if e["type"] == SPLIT:
            self.wires = [w for w in self.wires if not _bit_de(w[0], eid) or _bit_de(w[0], eid) < width]

    def set_vista(self, eid: str, vista: str = "sonda", filas: int | None = None,
                  base: str | None = None) -> None:
        """DL-9 (§9.5): cómo se ve una salida: sonda (con base), LED, barra, 7 segmentos,
        hexadecimal o matriz de LED (``visores``). Solo dibujo: el circuito no cambia."""
        e = self._el(eid)
        if e["type"] != OUTPUT:
            raise _bad(_m("app.design.solo_salidas_tienen_vista"))
        m = V.comprobar(vista, V.anchura(e), filas, base)
        if m:
            raise _bad(m)
        for k in ("vista", "filas", "base"):
            e.pop(k, None)
        if vista != "sonda":
            e["vista"] = vista
        if filas is not None:
            e["filas"] = filas
        if base is not None and base != "hex":
            e["base"] = base

    def set_net(self, eid: str, net: str) -> None:
        e = self._el(eid)
        if e["type"] != LABEL:
            raise _bad(_m("app.design.solo_etiquetas_tienen_nombre"))
        if not _ID.fullmatch(net or ""):
            raise _bad(_m("app.design.nombre_red_usa_letras_2"))
        e["net"] = net

    def set_text(self, eid: str, text: str) -> None:
        e = self._el(eid)
        if e["type"] != NOTE:
            raise _bad(_m("app.design.solo_notas_tienen_texto"))
        if len(str(text)) > E.MAX_NOTA:
            raise _bad(_m("app.design.nota_tiene_como_mucho", max_nota=_v(E.MAX_NOTA)))
        e["text"] = str(text)

    def rotate(self, eid: str, steps: int = 1) -> None:
        e = self._el(eid)
        rot = (e.get("rot", 0) + 90 * steps) % 360
        if rot:
            e["rot"] = rot
        else:
            e.pop("rot", None)

    def flip(self, eid: str) -> None:
        e = self._el(eid)
        if e.get("flip"):
            e.pop("flip")
        else:
            e["flip"] = True

    def move_many(self, ids, dx: int, dy: int) -> None:
        ids = [i for i in ids if i in self.elements]
        if not ids:
            return
        if min(self.elements[i]["x"] for i in ids) + dx < 0 or \
                min(self.elements[i]["y"] for i in ids) + dy < 0:
            raise _bad(_m("app.design.no_puede_mover_fuera"))
        for i in ids:
            self.elements[i]["x"] += dx
            self.elements[i]["y"] += dy

    def align(self, ids, how: str) -> None:
        """Alinea por la izquierda, derecha, arriba, abajo o el centro (en la rejilla)."""
        ids = [i for i in ids if i in self.elements]
        if len(ids) < 2:
            raise _bad(_m("app.design.selecciona_menos_dos_elementos"))
        xs = [self.elements[i]["x"] for i in ids]
        ys = [self.elements[i]["y"] for i in ids]
        target = {"left": ("x", min(xs)), "right": ("x", max(xs)), "top": ("y", min(ys)),
                  "bottom": ("y", max(ys)), "hcenter": ("x", round(sum(xs) / len(xs))),
                  "vcenter": ("y", round(sum(ys) / len(ys)))}.get(how)
        if target is None:
            raise _bad(_m("app.design.alineacion_desconocida", how=_v(how)))
        for i in ids:
            self.elements[i][target[0]] = target[1]

    def distribute(self, ids, axis: str) -> None:
        """Reparte a igual distancia entre el primero y el último (eje ``x`` o ``y``)."""
        ids = [i for i in ids if i in self.elements]
        if len(ids) < 3:
            raise _bad(_m("app.design.selecciona_menos_tres_elementos"))
        if axis not in ("x", "y"):
            raise _bad(_m("app.design.eje_desconocido", axis=_v(axis)))
        ids.sort(key=lambda i: (self.elements[i][axis], i))
        a, b = self.elements[ids[0]][axis], self.elements[ids[-1]][axis]
        for k, i in enumerate(ids):
            self.elements[i][axis] = a + round((b - a) * k / (len(ids) - 1))

    # -- portapapeles ----------------------------------------------------------------
    def fragment(self, ids) -> dict:
        """Elementos elegidos y los cables entre ellos (para copiar/cortar)."""
        ids = [i for i in ids if i in self.elements]
        sel = set(ids)
        return {"schema": "digital-fragment/1",
                "elements": {i: copy.deepcopy(self.elements[i]) for i in ids},
                "wires": [list(w) for w in self.wires if _base(w[0]) in sel and w[1] in sel]}

    def paste(self, fragment: dict, dx: int = 2, dy: int = 2) -> list[str]:
        """Pega un fragmento desplazado, con ids nuevos. Devuelve los ids creados."""
        try:
            if fragment.get("schema") != "digital-fragment/1":
                raise _bad(_m("app.design.portapapeles_no_contiene_fragmento"))
            els = dict(fragment["elements"])
            wires = [(str(s), str(d), int(p)) for s, d, p in fragment["wires"]]
        except (AttributeError, KeyError, TypeError, ValueError):
            raise _bad(_m("app.design.portapapeles_no_contiene_fragmento_2")) from None
        if len(self.elements) + len(els) > MAX_ELEMENTS:
            raise _bad(_m("app.design.maximo_elementos_2", max_elements=_v(MAX_ELEMENTS)))
        before = (copy.deepcopy(self.elements), list(self.wires))
        try:
            nuevo: dict[str, str] = {}
            for old, e in els.items():
                if not isinstance(e, dict) or e.get("type") not in E.TIPOS:
                    raise _bad(_m("app.design.fragmento_elemento_desconocido"))
                prefix = re.sub(r"[0-9]+$", "", old) or "e"
                nid = self._new_id(prefix if _ID.fullmatch(prefix) else "e")
                ne = copy.deepcopy(e)
                ne["x"] = max(0, int(e.get("x", 0)) + dx)
                ne["y"] = max(0, int(e.get("y", 0)) + dy)
                self.elements[nid] = ne
                nuevo[old] = nid
            self._revalidar(nuevo.values())
            for s, d, p in wires:
                if _base(s) in nuevo and d in nuevo:
                    self.connect(_renombrar_ref(s, nuevo), nuevo[d], p)
        except ValidationError:
            self.elements, self.wires = before
            raise
        return list(nuevo.values())

    def snapshot(self) -> tuple:
        """Estado inmutable para deshacer/rehacer (``SnapshotStack`` del núcleo de lienzo)."""
        return (self.name, json.dumps(self.elements, sort_keys=True), tuple(self.wires))

    def restore(self, state: tuple) -> None:
        self.name, els, wires = state
        self.elements = json.loads(els)
        self.wires = list(wires)

    def add_gate(self, kind: str, x: int = 0, y: int = 0) -> str:
        if kind in FLIPFLOPS:
            eid = self._new_id(kind.lower())
            self.elements[eid] = {"type": kind, "x": x, "y": y, "flanco": "asc", "inicial": 0}
            return eid
        if kind in TRISTATE:
            eid = self._new_id(kind.lower())
            self.elements[eid] = {"type": kind, "x": x, "y": y, "n": 2}
            return eid
        if kind not in GATES:
            raise _bad(_m("app.design.puerta_desconocida", kind=_v(kind)))
        eid = self._new_id(kind.lower())
        self.elements[eid] = {"type": kind, "x": x, "y": y, "n": ARITY_RANGE[GateKind(kind)][0]}
        return eid

    def set_delay(self, gid: str, tplh=None, tphl=None) -> None:
        """Retardo propio de una puerta para el motor ampliado (DL-5): ``tplh``/``tphl``
        exactos ≥ 0 (``tphl`` = ``tplh`` si no se da). Sin argumentos lo quita."""
        g = self._el(gid)
        if g["type"] not in GATES and g["type"] not in TRISTATE and g["type"] not in FLIPFLOPS:
            raise _bad(_m("app.design.solo_puertas_biestables_tienen"))
        if tplh is None and tphl is None:
            g.pop("retardo", None)
            return
        par = [str(tplh).strip(), str(tplh if tphl is None else tphl).strip()]
        for v, que in zip(par, ("tplh", "tphl")):
            if isinstance(v, float) or _dec(v, que) < 0:
                raise _bad(_m("app.design.debe_ser_0", que=_v(que)))
        g["retardo"] = par

    def set_flipflop(self, eid: str, flanco: str | None = None, inicial: int | None = None,
                     asincronas: bool | None = None) -> None:
        """DL-8: flanco activo (asc/desc), valor inicial de Q (0, 1 o «X») y entradas asíncronas
        PRE'/CLR'. Quitar las asíncronas borra los cables de esos pines."""
        e = self._el(eid)
        if e["type"] not in FLIPFLOPS:
            raise _bad(_m("app.design.solo_biestables_tienen_flanco"))
        if flanco is not None:
            if flanco not in ("asc", "desc"):
                raise _bad(_m("app.design.flanco_asc_desc"))
            e["flanco"] = flanco
        if inicial is not None:
            if inicial not in (0, 1, "X") or isinstance(inicial, bool):
                raise _bad(_m("app.design.valor_inicial_0_1"))
            e["inicial"] = inicial
        if asincronas is not None:
            if not isinstance(asincronas, bool):
                raise _bad(_m("app.design.asincronas_si_no"))
            if asincronas:
                e["asincronas"] = True
            else:
                e.pop("asincronas", None)
                n = E.num_pines(e)
                self.wires = [w for w in self.wires if w[1] != eid or w[2] < n]

    def move(self, eid: str, x: int, y: int) -> None:
        self._el(eid).update(x=x, y=y)

    def rename(self, eid: str, new: str) -> None:
        self._el(eid)
        if not _ID.fullmatch(new or ""):
            raise _bad(_m("app.design.nombre_usa_letras_digitos"))
        if new == eid:
            return
        if new in self.elements:
            raise _bad(_m("app.design.ya_existe", new=_v(new)))
        self.elements = {(new if k == eid else k): v for k, v in self.elements.items()}
        self.wires = [(_renombrar_ref(s, {eid: new}), new if d == eid else d, p)
                      for s, d, p in self.wires]

    def delete(self, eid: str) -> None:
        self._el(eid)
        del self.elements[eid]
        self.wires = [w for w in self.wires if _base(w[0]) != eid and w[1] != eid]

    def delete_many(self, ids) -> None:
        for i in list(ids):
            if i in self.elements:
                self.delete(i)

    def connect(self, src: str, dst: str, pin: int) -> None:
        self._validar_cable(src, dst, pin)
        self.wires = [w for w in self.wires if (w[1], w[2]) != (dst, pin)] + [(src, dst, pin)]

    def _validar_cable(self, src: str, dst: str, pin: int) -> None:
        """Reglas de ``connect`` sin tocar la lista de cables."""
        self._el(_base(src))
        gate = self._el(dst)
        if not E.es_fuente(self.elements, src):
            t = self.elements[_base(src)]["type"]
            raise _bad({OUTPUT: _m("app.design.salida_no_alimenta_nada"), NOTE: _m("app.design.nota_no_senal"),
                        SPLIT: _m("app.design.elige_bit_separador_split"),
                        E.MSI: _m("app.design.elige_pin_salida_componente"),
                        E.SUB: _m("app.design.elige_pin_salida_subcircuito"),
                        }.get(t) or _m("app.design.no_es_fuente", src=_v(src)))
        if E.num_pines(gate) == 0:
            raise _bad(_m("app.design.entrada_no_tiene_pines") if gate["type"] == INPUT
                       else _m("app.design.no_tiene_pines_entrada", dst=_v(dst)))
        if not 0 <= pin < E.num_pines(gate):
            raise _bad(_m("app.design.no_tiene_pin", dst=_v(dst), pin=_v(pin)))
        if _base(src) == dst:
            raise _bad(_m("app.design.puerta_no_puede_alimentarse"))

    def disconnect(self, dst: str, pin: int) -> None:
        self.wires = [w for w in self.wires if (w[1], w[2]) != (dst, pin)]

    def set_arity(self, gid: str, n: int) -> None:
        g = self._el(gid)
        if g["type"] == INPUT:
            raise _bad(_m("app.design.entrada_no_tiene_numero"))
        if g["type"] in FLIPFLOPS:
            raise _bad(_m("app.design.pines_biestable_fija_su"))
        if g["type"] in TRISTATE:
            if n != 2:
                raise _bad(_m("app.design.buffer_tres_estados_tiene"))
            g["n"] = 2
            return
        lo, hi = ARITY_RANGE[GateKind(g["type"])]
        if not lo <= n <= min(hi, MAX_ARITY):
            raise _bad(_m("app.design.admite_entradas", v=_v(g['type']), lo=_v(lo), v2=_v(min(hi, MAX_ARITY))))
        g["n"] = n
        self.wires = [w for w in self.wires if w[1] != gid or w[2] < n]

    def set_stimulus(self, eid: str, **fields) -> None:
        e = self._el(eid)
        if e["type"] != INPUT:
            raise _bad(_m("app.design.solo_entradas_tienen_estimulo"))
        new = {**e, **fields}
        if new["mode"] not in MODES:
            raise _bad(_m("app.design.modo_desconocido", v=_v(new['mode'])))
        for key in ("start", "period", "step"):
            if _dec(new[key], key) <= 0 and key != "start":
                raise _bad(_m("app.design.debe_ser_0_2", key=_v(key)))
        if new["mode"] == "toggle" and not 1 <= int(new["count"]) <= 1000:
            raise _bad(_m("app.design.count_debe_estar_entre"))
        if new["mode"] == "pattern" and not re.fullmatch(r"[HLhl01]{1,64}", str(new["states"])):
            raise _bad(_m("app.design.patron_usa_h_l"))
        e.update(new)

    def _el(self, eid: str) -> dict:
        if eid not in self.elements:
            raise _bad(_m("app.design.no_existe_elemento", eid=_v(eid)))
        return self.elements[eid]

    def _revalidar_por_elemento(self, ids) -> None:
        """Igual que ``_revalidar``, pero cada elemento solo ve sus cables (los que llegan a
        él o salen de él). Las reglas de ``_revalidar`` solo quitan cables del propio
        elemento, así que el resultado es el mismo sin recorrer la lista entera por cada
        elemento (DL-13, R6: abrir un diseño de 5000 elementos)."""
        todos = self.wires
        suyos: dict[str, list[int]] = {}
        for k, (s, t, _p) in enumerate(todos):
            suyos.setdefault(t, []).append(k)
            if _base(s) != t:
                suyos.setdefault(_base(s), []).append(k)
        vivo = [True] * len(todos)
        try:
            for eid in ids:
                idx = [k for k in suyos.get(eid, ()) if vivo[k]]
                self.wires = [todos[k] for k in idx]
                self._revalidar([eid])
                quedan = set(self.wires)
                for k in idx:
                    vivo[k] = todos[k] in quedan
        finally:
            self.wires = [w for k, w in enumerate(todos) if vivo[k]]

    def _revalidar(self, ids) -> None:
        """Pasa cada elemento por las mismas reglas que el editor (abrir y pegar)."""
        for eid in ids:
            e = self.elements[eid]
            t = e.get("type")
            if not isinstance(e.get("x", 0), int) or not isinstance(e.get("y", 0), int):
                raise _bad(_m("app.design.posicion_no_valida", eid=_v(eid)))
            if t == INPUT:
                self.set_stimulus(eid)
                if "width" in e:
                    self.set_width(eid, e["width"])
            elif t in GATES or t in TRISTATE:
                self.set_arity(eid, int(e["n"]))
                if "od" in e and (e["od"] is not True or t in TRISTATE):
                    raise _bad(_m("app.design.drenador_abierto_no_valido", eid=_v(eid)))
                if "retardo" in e:
                    r = e["retardo"]
                    if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, str) for x in r)):
                        raise _bad(_m("app.design.retardo_no_valido", eid=_v(eid)))
                    self.set_delay(eid, *r)
            elif t in FLIPFLOPS:
                extra = set(e) - {"type", "x", "y", "flanco", "inicial", "asincronas", "retardo",
                                  "rot", "flip"}
                if extra:
                    raise _bad(_m("app.design.campos_desconocidos", eid=_v(eid), v=_v(', '.join(sorted(extra)))))
                if e.get("asincronas", True) is not True:
                    raise _bad(_m("app.design.asincronas_no_validas", eid=_v(eid)))
                self.set_flipflop(eid, e.get("flanco", "asc"), e.get("inicial", 0))
                if "retardo" in e:
                    r = e["retardo"]
                    if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, str) for x in r)):
                        raise _bad(_m("app.design.retardo_no_valido_2", eid=_v(eid)))
                    self.set_delay(eid, *r)
            elif t in (OUTPUT, SPLIT, JOIN):
                if "width" in e or t != OUTPUT:
                    vista = {k: e[k] for k in ("vista", "filas", "base") if k in e}
                    self.set_width(eid, e.get("width"))
                    e.update(vista)
                if t == OUTPUT:
                    m = V.comprobar(V.vista_de(e), V.anchura(e), e.get("filas"), e.get("base"))
                    if m:
                        raise _bad(f"{eid}: {m}")
            elif t == LABEL:
                self.set_net(eid, e.get("net"))
            elif t == NOTE:
                self.set_text(eid, e.get("text", ""))
            elif t in E.BLOQUES:
                extra = set(e) - {"type", "x", "y", "rot", "flip", "componente", "params",
                                  "nombre", "diseno"}
                if extra:
                    raise _bad(_m("app.design.campos_desconocidos_2", eid=_v(eid), v=_v(', '.join(sorted(extra)))))
                inn = E.interior(e)
                if isinstance(inn, str):
                    raise _bad(f"{eid}: {inn}")
            elif t not in (CONST0, CONST1, PULLUP):
                raise _bad(_m("app.design.tipo_desconocido", eid=_v(eid)))
            if e.get("rot", 0) not in E.ROTS or not isinstance(e.get("flip", False), bool):
                raise _bad(_m("app.design.giro_volteo_no_valido", eid=_v(eid)))

    # -- translation to the certified engine -----------------------------------
    def source_of(self, gid: str, pin: int) -> str | None:
        return next((s for s, d, p in self.wires if d == gid and p == pin), None)

    def plano(self) -> E.Aplanado:
        """Buses, etiquetas y notas resueltos a datos planos de un bit (``esquema.aplanar``)."""
        return E.aplanar(self.elements, self.wires)

    def datos_planos(self) -> tuple[dict, list]:
        """``(elements, wires)`` planos para el dominio (DL-0/DL-4); falla cerrado si el
        esquema tiene errores propios (anchuras, etiquetas, referencias)."""
        a = self.plano()
        if a.errores:
            raise _bad(_Compuesto((f"{h.elemento}: {h.mensaje}" for h in a.errores[:4]), "; "))
        return a.elements, a.wires

    def tiene_tres_estados(self) -> bool:
        """¿Usa tres estados, drenador abierto o pull-up? (solo el motor ampliado lo simula)."""
        from academic_core.domain.digital.drc import cinco_valores
        return bool(cinco_valores(self.elements))

    def es_secuencial(self) -> bool:
        """¿Tiene biestables? (DL-8: solo el motor ampliado lo simula)."""
        from academic_core.domain.digital.drc import secuenciales
        return bool(secuenciales(self.elements))

    def problems(self) -> list[str]:
        a = self.plano()
        out = [f"{h.elemento}: {h.mensaje}" for h in a.errores]
        els = a.elements
        if self.es_secuencial():
            out.append(_m("app.design.tiene_biestables_motor_certificado"))
        if self.tiene_tres_estados():
            out.append(_m("app.design.tiene_tres_estados_drenador"))
        if not any(e["type"] in GATES or e["type"] == OUTPUT for e in els.values()):
            out.append(_m("app.design.anade_menos_puerta"))
        src = {(d, p) for _s, d, p in a.wires}
        for gid, g in els.items():
            if g["type"] in GATES:
                for pin in range(g["n"]):
                    if (gid, pin) not in src:
                        out.append(_m("app.design.pin_sin_conectar", gid=_v(gid), pin=_v(pin)))
            elif g["type"] == OUTPUT and (gid, 0) not in src:
                out.append(_m("app.design.salida_sin_conectar", v=_v(a.origen.get(gid, gid))))
        if len(els) > MAX_NETS:
            out.append(_m("app.design.circuito_aplanado_tiene_redes", n=_v(len(els)), max_nets=_v(MAX_NETS)))
        return out

    def evaluar5(self, valores: dict[str, int]) -> dict[str, str]:
        """Modo en vivo con cinco valores (DL-5): cada red plana con las entradas fijas y
        retardo 0 en el motor ampliado (``0``, ``1``, ``X``, ``Z`` o ``U``). Sirve para
        circuitos con tres estados, que no definen una función 0/1."""
        from decimal import Decimal as _D

        from academic_core.domain.digital.digital2.motor import Estimulo, Simulador
        from academic_core.domain.digital.digital2.puente import desde_plano
        els, wires = self.datos_planos()
        origenes = self.plano().origen
        fijos = {}
        for eid, e in els.items():
            if e["type"] == INPUT:
                origen = origenes.get(eid, eid)
                v = int(valores.get(origen, 0))
                if origen != eid:
                    v = (v >> int(eid.rsplit("_", 1)[1])) & 1
                fijos[eid] = {**e, "mode": "const", "initial": "HIGH" if v & 1 else "LOW"}
        c, alias = desde_plano({**els, **fijos}, wires)
        for eid in fijos:
            c.estimulos[f"s_{eid}"] = Estimulo(f"s_{eid}", eid, ((_D(0), c.redes[eid]),))
        tr = Simulador(c).ejecutar()
        out = {r: tr.valor_en(r, tr.fin) for r in c.redes}
        for o, r in alias.items():
            out[o] = out[r]
        for s_, d, _p in wires:                      # un buffer que alimenta un bus
            if els[d]["type"] == E.BUS:
                out[s_] = out[d]
        return out

    def evaluar_secuencial(self, historia) -> dict[str, str]:
        """Modo en vivo de un circuito con biestables (DL-8): ``historia`` es la lista de
        valores de las entradas (por id del esquema) tras cada clic, la primera la del
        arranque. Se simula entera en el motor ampliado con retardo 0, un instante por paso,
        y se devuelve el valor de cada red al final. Así el estado de los biestables sale de
        la historia, no se guarda aparte (volver a simular da lo mismo)."""
        return self.recorrer_secuencial(historia, (-1,))[0]

    def recorrer_secuencial(self, historia, pasos=None) -> list[dict[str, str]]:
        """Lo mismo que ``evaluar_secuencial`` tras cada paso de la historia (o tras los de ``pasos``), con una sola simulación."""
        from decimal import Decimal as _D

        from academic_core.domain.digital.digital2.motor import Estimulo, Simulador
        from academic_core.domain.digital.digital2.puente import desde_plano
        historia = [dict(h) for h in historia] or [{}]
        if len(historia) > MAX_HISTORIA:
            raise _bad(_m("app.design.historia_modo_vivo_admite", max_historia=_v(MAX_HISTORIA)))
        els, wires = self.datos_planos()
        origenes = self.plano().origen
        entradas = [eid for eid, e in els.items() if e["type"] == INPUT]
        fijos = {eid: {**els[eid], "mode": "const", "initial": "LOW"} for eid in entradas}
        c, alias = desde_plano({**els, **fijos}, wires)
        for eid in entradas:
            origen = origenes.get(eid, eid)
            cambios, ultimo = [], None
            for k, h in enumerate(historia):
                v = int(h.get(origen, 0))
                if origen != eid:
                    v = (v >> int(eid.rsplit("_", 1)[1])) & 1
                v = str(v & 1)
                if v != ultimo:
                    cambios.append((_D(k), v))
                    ultimo = v
            c.redes[eid] = cambios[0][1]
            c.estimulos[f"s_{eid}"] = Estimulo(f"s_{eid}", eid, tuple(cambios))
        tr = Simulador(c).ejecutar()
        todos = range(len(historia))
        fuera = []
        for k in (todos if pasos is None else [todos[p] for p in pasos]):
            t = tr.fin if k == len(historia) - 1 else _D(k)
            out = {r: tr.valor_en(r, t) for r in c.redes}
            for o, r in alias.items():
                out[o] = out[r]
            for s_, d, _p in wires:
                if els[d]["type"] == E.BUS:
                    out[s_] = out[d]
            fuera.append(out)
        return fuera

    def evaluar(self, valores: dict[str, int]) -> dict[str, int]:
        """Modo en vivo (§6.2 «entradas interactivas»): valor lógico de cada red plana con
        las entradas dadas por id (una entrada de bus recibe un entero). Evaluación
        combinacional por las expresiones del circuito, sin tiempo (el motor con
        retardos es DL-5). Falla cerrado si el DRC encuentra errores."""
        from academic_core.domain.digital.circuit_expr import evaluar_plano
        els, wires = self.datos_planos()
        origenes = self.plano().origen
        env: dict[str, int] = {}
        for i, e in els.items():
            if e.get("type") != INPUT:
                continue
            origen = origenes.get(i, i)
            v = int(valores.get(origen, 0))
            if origen != i:                                   # bit k de un bus
                v = (v >> int(i.rsplit("_", 1)[1])) & 1
            env[i] = v & 1
        return evaluar_plano(els, wires, env)

    def valor_de_ref(self, ref: str, valores_planos: dict[str, int]) -> int | None:
        """Valor (entero si es bus) que lleva un cable del esquema que sale de ``ref``."""
        bits = self.plano().bits.get(ref)
        if not bits or any(b not in valores_planos for b in bits):
            return None
        return sum(valores_planos[b] << k for k, b in enumerate(bits))

    # -- arreglos sugeridos del DRC en vivo -------------------------------------------
    ARREGLABLES = ("DRC-02b", "DRC-09", "DRC-10")

    def arreglable(self, h) -> bool:
        if h.regla not in self.ARREGLABLES or h.elemento not in self.elements:
            return False
        if h.regla == "DRC-10":
            return "vale siempre" in h.mensaje
        if h.regla == "DRC-09":
            e = self.elements[h.elemento]
            ins = {self.source_of(h.elemento, p) for p in range(e.get("n", 0))}
            return e.get("type") in GATES and len(ins) >= ARITY_RANGE[GateKind(e["type"])][0] \
                and e["type"] not in ("XOR", "XNOR")
        return True

    def arreglar(self, h) -> str:
        """Aplica el arreglo de un hallazgo y dice qué hizo. Solo los que no cambian la
        función: borrar lo que no alimenta nada, quitar entradas repetidas de AND/OR/NAND/
        NOR (idempotencia; en XOR cancelarían y no se tocan) y cambiar por su constante una
        puerta que vale siempre lo mismo (comprobado por la tabla de esa puerta)."""
        if not self.arreglable(h):
            raise _bad(_m("app.design.no_tiene_arreglo_automatico", regla=_v(h.regla), elemento=_v(h.elemento)))
        eid = h.elemento
        if h.regla == "DRC-02b":
            self.delete(eid)
            return _m("app.design.borrado_no_alimentaba_nada", eid=_v(eid))
        if h.regla == "DRC-09":
            e = self.elements[eid]
            unicos = list(dict.fromkeys(self.source_of(eid, p) for p in range(e["n"])))
            self.wires = [w for w in self.wires if w[1] != eid]
            e["n"] = len(unicos)
            for p, s in enumerate(unicos):
                self.connect(s, eid, p)
            return _m("app.design.entradas_repetidas_quitadas_xx", eid=_v(eid))
        valor = self._valor_constante(eid)
        if valor is None:
            raise _bad(_m("app.design.no_constante_tabla_verdad", eid=_v(eid)))
        e = self.elements[eid]
        salientes = [(d, p) for s, d, p in self.wires if s == eid]
        self.elements[eid] = {"type": CONST1 if valor else CONST0, "x": e["x"], "y": e["y"]}
        self.wires = [w for w in self.wires if w[1] != eid]
        for d, p in salientes:
            self.connect(eid, d, p)
        return _m("app.design.sustituida_constante", eid=_v(eid), valor=_v(valor))

    def _valor_constante(self, eid: str) -> int | None:
        from academic_core.domain.digital.boolean.truth import truth_table
        from academic_core.domain.digital.circuit_expr import design_to_exprs
        f = design_to_exprs(*self.datos_planos(), todas=True)
        if eid not in f.exprs:
            return None
        if not f.orden:
            from academic_core.domain.digital.boolean.expr import evaluate
            return evaluate(f.exprs[eid], {})
        tt = truth_table({eid: f.exprs[eid]}, f.orden)
        m = tt.ones[0]
        return 0 if m == 0 else 1 if m == tt.full else None

    def drc(self, max_fanout: int = 8, aplanado: E.Aplanado | None = None) -> tuple:
        """DRC (``domain.digital.drc`` y, para buses y etiquetas, ``esquema``): hallazgos
        ordenados, errores primero, cada uno sobre el elemento del esquema."""
        return E.drc_esquema(self.elements, self.wires, max_fanout=max_fanout,
                             aplanado=aplanado)

    def funcion(self):
        """Expresión booleana de cada salida (DL-0): ``domain.digital.circuit_expr``."""
        from academic_core.domain.digital.circuit_expr import design_to_exprs
        return design_to_exprs(*self.datos_planos())

    def tabla_de_verdad(self):
        """Tabla de verdad del circuito dibujado; falla si el DRC encuentra errores."""
        return self.funcion().tabla()

    def build(self) -> DigitalCircuit:
        problems = self.problems()
        if problems:
            raise _bad(_Compuesto(problems[:4], "; "))
        els, wires = self.datos_planos()
        src = {(d, p): s for s, d, p in wires}
        c = DigitalCircuit()
        for eid, e in els.items():
            if e["type"] == OUTPUT:
                continue
            high = (e["type"] == INPUT and e["initial"] == "HIGH" and e["mode"] == "const") \
                or e["type"] == CONST1
            c.add_net(eid, _H if high else _L)
        for eid, e in els.items():
            if e["type"] == INPUT:
                if e["mode"] == "toggle":
                    c.add_stimulus(ToggleStimulus(f"s_{eid}", eid, _H if e["first"] == "HIGH" else _L,
                                                  _dec(e["start"], "start"), _dec(e["period"], "period"),
                                                  int(e["count"])))
                elif e["mode"] == "pattern":
                    states = tuple(_H if ch in "Hh1" else _L for ch in e["states"])
                    c.add_stimulus(PatternStimulus(f"s_{eid}", eid, _dec(e["start"], "start"),
                                                   _dec(e["step"], "step"), states))
            elif e["type"] in GATES:
                ins = tuple(src[(eid, p)] for p in range(e["n"]))
                c.add_component(DigitalComponent(f"c_{eid}", GateKind(e["type"]), ins, eid))
        for eid in self._sondas(els, wires):
            c.add_probe(DigitalProbe(eid, src[(eid, 0)] if els[eid]["type"] == OUTPUT else eid))
        return c

    @staticmethod
    def _sondas(els: dict, wires: list) -> list[str]:
        """Qué redes se sondean. Un diseño de DL-0 que cabe se sondea entero y en el
        mismo orden que antes (mismas trazas). Si no cabe en ``MAX_PROBES``: entradas y
        salidas siempre, y las puertas intermedias mientras quede sitio."""
        orden = [e for e in els if els[e]["type"] not in (CONST0, CONST1)]
        if len(orden) <= MAX_PROBES:
            return orden
        usados = {_base(s) for s, _d, _p in wires}
        explicitas = any(els[e]["type"] == OUTPUT for e in orden)
        fijas = [e for e in orden if els[e]["type"] in (INPUT, OUTPUT)
                 or (not explicitas and e not in usados)]
        if len(fijas) > MAX_PROBES:
            raise _bad(_m("app.design.analizador_muestra_como_mucho", max_probes=_v(MAX_PROBES), n=_v(len(fijas))))
        resto = [e for e in orden if e not in fijas][:MAX_PROBES - len(fijas)]
        return [e for e in orden if e in fijas or e in resto]

    # -- digital-design/1 y /2 -------------------------------------------------
    def to_json(self) -> str:
        schema = SCHEMA_V2 if E.usa_v2(self.elements, self.wires) else SCHEMA
        return json.dumps({"schema": schema, "name": self.name, "elements": self.elements,
                           "wires": [list(w) for w in self.wires]}, indent=1, sort_keys=True)

    @classmethod
    def from_json(cls, text: str | bytes) -> DigitalDesign:
        try:
            doc = json_seguro.cargar(text)
            if doc["schema"] not in (SCHEMA, SCHEMA_V2):
                raise _bad(_m("app.design.formato_desconocido_esperaba_digital"))
            d = cls(str(doc["name"])[:64])
            if len(doc["elements"]) > MAX_ELEMENTS:
                raise _bad(_m("app.design.demasiados_elementos"))
            for eid, e in doc["elements"].items():
                if not _ID.fullmatch(eid):
                    raise _bad(_m("app.design.id_no_valido", eid=_campo(eid, repr)))
                if not isinstance(e, dict):
                    raise _bad(_m("app.design.elemento_no_valido", eid=_campo(eid, repr)))
                if doc["schema"] == SCHEMA and e.get("type") not in E.TIPOS_V1:
                    raise _bad(_m("app.design.tipo_desconocido_2", eid=_v(eid)))
                d.elements[eid] = dict(e)
            d.wires = [(str(s), str(t), int(p)) for s, t, p in doc["wires"]]
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            if isinstance(exc, ValidationError):
                raise
            raise _bad(_m("app.design.archivo_no_diseno_digital")) from None
        d._revalidar_por_elemento(list(d.elements))
        todos, d.wires = d.wires, []
        vistos: set[tuple[str, int]] = set()
        for s, t, p in todos:  # re-validate through the same rules as the editor
            if (t, p) in vistos:
                raise _bad(_m("app.design.dos_cables_llegan_pin", p=_v(p), t=_v(t)))
            vistos.add((t, p))
            d._validar_cable(s, t, p)
            d.wires.append((s, t, p))   # = connect: (t, p) aún no tenía cable
        return d


def _diseno_de(diseno) -> dict:
    if isinstance(diseno, DigitalDesign):
        return {"elements": copy.deepcopy(diseno.elements),
                "wires": [list(w) for w in diseno.wires]}
    if not isinstance(diseno, dict) or not isinstance(diseno.get("elements"), dict) \
            or not isinstance(diseno.get("wires"), list):
        raise _bad(_m("app.design.subcircuito_necesita_diseno_elements"))
    return {"elements": copy.deepcopy(diseno["elements"]),
            "wires": [list(w) for w in diseno["wires"]]}


def _diseno_de_componente(inn, nombre: str) -> DigitalDesign:
    """Red de puertas de un componente como diseño dibujable: cada pin es una entrada o
    salida de bus (con un separador o una unión), y cada puerta va en la columna de su
    nivel lógico. Solo para mirar: sus nombres internos son los del componente."""
    d = DigitalDesign(nombre)
    fu = inn.fuente
    nivel: dict[str, int] = {}
    pend = [i for i, e in inn.elements.items() if e["type"] not in (INPUT, OUTPUT, CONST0, CONST1)]
    for i, e in inn.elements.items():
        if e["type"] in (INPUT, CONST0, CONST1) or e["type"] in FLIPFLOPS:
            nivel[i] = 0
    while pend:
        avance = False
        for g in list(pend):
            e = inn.elements[g]
            n = len(E.pines_biestable(e)) if e["type"] in FLIPFLOPS else int(e.get("n", 1))
            ins = [fu[(g, p)] for p in range(n)]
            if e["type"] in FLIPFLOPS:
                pend.remove(g)
                avance = True
            elif all(i in nivel for i in ins):
                nivel[g] = 1 + max(nivel[i] for i in ins)
                pend.remove(g)
                avance = True
        if not avance:
            break
    filas: dict[int, int] = {}
    ref: dict[str, str] = {}
    y0 = 0
    for p, (nombre_p, w, bits_) in enumerate(inn.entradas):
        eid = f"in_{nombre_p}"
        d.elements[eid] = {"type": INPUT, "x": 0, "y": y0, "mode": "const", "initial": "LOW",
                           "start": "0", "period": "10", "count": 1, "step": "10", "states": "L",
                           "first": "LOW"}
        if w > 1:
            d.elements[eid]["width"] = w
            sp = f"sp_{nombre_p}"
            d.elements[sp] = {"type": SPLIT, "x": 4, "y": y0, "width": w}
            d.wires.append((eid, sp, 0))
            for k, b in enumerate(bits_):
                ref[b] = f"{sp}.{k}"
        else:
            ref[bits_[0]] = eid
        y0 += max(3, w + 1)
    for i, e in inn.elements.items():
        if e["type"] in (CONST0, CONST1):
            d.elements[i] = {"type": e["type"], "x": 6, "y": y0}
            ref[i] = i
            y0 += 2
    for g, e in inn.elements.items():
        if e["type"] in (INPUT, OUTPUT, CONST0, CONST1):
            continue
        col = nivel.get(g, 0)
        fila = filas.get(col, 0)
        filas[col] = fila + 1
        d.elements[g] = {**{k: v for k, v in e.items()}, "x": 10 + 8 * col, "y": 4 * fila}
        ref[g] = g
    for s_, d_, p_ in inn.wires:
        if inn.elements[d_]["type"] == OUTPUT:
            continue
        d.wires.append((ref[s_], d_, p_))
    xmax = 10 + 8 * (max(filas, default=0) + 1)
    y0 = 0
    for nombre_p, w, bits_ in inn.salidas:
        eid = f"out_{nombre_p}"
        d.elements[eid] = {"type": OUTPUT, "x": xmax + 6, "y": y0}
        if w > 1:
            d.elements[eid]["width"] = w
            jn = f"jn_{nombre_p}"
            d.elements[jn] = {"type": JOIN, "x": xmax, "y": y0, "width": w}
            for k, b in enumerate(bits_):
                d.wires.append((ref[fu[(b, 0)]], jn, k))
            d.wires.append((jn, eid, 0))
        else:
            d.wires.append((ref[fu[(bits_[0], 0)]], eid, 0))
        y0 += max(3, w + 1)
    return d


def _base(ref: str) -> str:
    """Elemento de una referencia de origen (``split1.2`` → ``split1``)."""
    return str(ref).split(".", 1)[0]


def _bit_de(ref: str, eid: str) -> int | None:
    b, _, k = str(ref).partition(".")
    return int(k) if b == eid and k.isdigit() else None


def _renombrar_ref(ref: str, mapa: dict) -> str:
    b, dot, k = str(ref).partition(".")
    return f"{mapa.get(b, b)}{dot}{k}"
