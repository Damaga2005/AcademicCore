# SPDX-License-Identifier: MIT
"""DL-5: del motor certificado y del esquema plano al motor ampliado.

- ``desde_certificado``: el mismo circuito F8-Q (redes, puertas, estímulos) con retardo 0;
  sirve para la prueba de equivalencia de §7.1 (con retardo 0 y sin ``X``/``Z`` el motor
  ampliado tiene que dar lo mismo que el certificado).
- ``desde_plano``: los datos planos de un ``DigitalDesign`` (DL-3) con un retardo por
  puerta (o uno común). Las salidas del esquema son alias de la red que las alimenta. Las
  entradas usan sus estímulos (constante, alternante o patrón) expandidos con las clases
  del motor certificado, así que los instantes son los mismos en los dos motores.
  Los buffers de tres estados (``BUFIF1``/``BUFIF0``: dato, habilitación) pasan tal cual;
  un nodo plano ``BUS`` es una red con varios conductores (los buffers que lo alimentan), y
  quien lea uno de esos buffers lee la red del bus. Un retardo guardado en el diseño
  (``retardo``: ``[tplh, tphl]``) vale para esa puerta salvo que ``retardos`` diga otro.
  DL-8: los biestables (``DFF``, ``TFF``, ``JKFF``, ``SRFF``) pasan como puertas con estado
  (``flanco``, ``asincronas``); su red Q empieza en ``inicial`` (0 si no se da: convenio
  declarado; ``"X"`` para arrancar desconocido, como el hardware sin reset) y siempre usan el modelo
  inercial (con «ventana» o «transporte» se les aplica el retardo, no el modelo).
"""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Estimulo,
    Puerta,
    tiempo,
)
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _vm
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.puente.no_tres_estados_ni": "{b}: {s} no es de tres estados ni de drenador abierto y comparte la red",
    "dd.d2.puente.tipo_no_admitido_motor": "{eid}: tipo «{t}» no admitido en el motor ampliado",
    "dd.d2.puente.hay_pines_sin_conectar": "{eid}: hay pines sin conectar",
    "dd.d2.puente.hay_pines_sin_conectar_2": "{eid}: hay pines sin conectar",
    "dd.d2.puente.resistencia_pull_up_sin": "{eid}: resistencia de pull-up sin conectar",
    "dd.d2.puente.salida_sin_conectar": "{eid}: salida sin conectar",
}
registrar(TEXTOS)


def _v(state) -> str:
    return "1" if int(state) else "0"


def desde_certificado(circuito) -> Circuito:
    c = Circuito()
    for n in circuito.nets():
        c.red(n.net_id, _v(n.state))
    for comp in circuito.components():
        c.puerta(Puerta(comp.component_id, comp.kind.value, tuple(comp.inputs), comp.output))
    for s in circuito.stimuli():
        c.estimulo(Estimulo(s.stimulus_id, s.net_id, tuple((t, _v(v)) for t, v in s.edges())))
    return c


def _edges_de_entrada(eid: str, e: Mapping):
    from academic_core.domain.circuits.digital.core import LogicState
    from academic_core.domain.circuits.digital.stimuli import (
        PatternStimulus,
        ToggleStimulus,
    )
    H, L = LogicState.HIGH, LogicState.LOW
    if e.get("mode") == "toggle":
        s = ToggleStimulus(f"s_{eid}", eid, H if e["first"] == "HIGH" else L,
                           tiempo(e["start"]), tiempo(e["period"]), int(e["count"]))
    elif e.get("mode") == "pattern":
        s = PatternStimulus(f"s_{eid}", eid, tiempo(e["start"]), tiempo(e["step"]),
                            tuple(H if ch in "Hh1" else L for ch in e["states"]))
    else:
        return ()
    return tuple((t, _v(v)) for t, v in s.edges())


def desde_plano(elements: Mapping[str, Mapping], wires, retardos: Mapping[str, object] | None = None,
                retardo: object = 0, modelo: str = "inercial", contaminacion: object = None,
                laxa: bool = False) -> tuple[Circuito, dict[str, str]]:
    """Circuito ampliado y el mapa salida-del-esquema → red que la alimenta.

    ``retardos[gid]`` puede ser un número (tplh = tphl) o un par ``(tplh, tphl)``. Con el
    modelo «ventana», ``contaminacion`` es el tcd de todas las puertas y ``laxa`` dice si son
    laxas."""
    # Los mismos rótulos que ``digital-design/1`` (sin importar la capa de aplicación).
    INPUT, OUTPUT, CONST0, CONST1 = "INPUT", "OUTPUT", "CONST0", "CONST1"
    GATES = ("NOT", "AND", "OR", "XOR", "NAND", "NOR", "XNOR", "BUFIF1", "BUFIF0")
    BUS, PULLUP = "BUS", "PULLUP"
    FFS = ("DFF", "TFF", "JKFF", "SRFF", "DLATCH")
    retardos = dict(retardos or {})
    src = {(d, p): s for s, d, p in wires}
    c = Circuito()
    alias: dict[str, str] = {}
    # Buffers que alimentan un bus: su salida es la red del bus.
    red_de = {s: d for s, d, _p in wires if elements.get(d, {}).get("type") == BUS}
    for s, b in red_de.items():
        e = elements.get(s, {})
        if e.get("type") not in ("BUFIF1", "BUFIF0") and e.get("od") is not True:
            raise ValidationError(_m("dd.d2.puente.no_tres_estados_ni", b=_vm(b), s=_vm(s)))
    for eid, e in elements.items():
        t = e["type"]
        if t in (OUTPUT, PULLUP):
            continue
        if t == INPUT:
            # Igual que ``DigitalDesign.build``: ALTO solo si es constante a ALTO.
            ini = "1" if (e.get("mode") == "const" and e.get("initial") == "HIGH") else "0"
            c.red(eid, ini)
        elif t in (CONST0, CONST1):
            c.red(eid, "1" if t == CONST1 else "0")
        elif t in GATES:
            if eid not in red_de:
                c.red(eid, "U")
        elif t == BUS:
            c.red(eid, "Z")
        elif t in FFS:
            c.red(eid, str(e.get("inicial", 0)))
        else:
            raise ValidationError(_m("dd.d2.puente.tipo_no_admitido_motor", eid=_vm(eid), t=_vm(t)))
    for eid, e in elements.items():
        t = e["type"]
        if t == INPUT:
            cambios = _edges_de_entrada(eid, e)
            c.estimulo(Estimulo(f"s_{eid}", eid, cambios if cambios else ((Decimal(0), c.redes[eid]),)))
        elif t in (CONST0, CONST1):
            c.estimulo(Estimulo(f"s_{eid}", eid, ((Decimal(0), c.redes[eid]),)))
        elif t in GATES:
            try:
                ins = tuple(red_de.get(src[(eid, p)], src[(eid, p)]) for p in range(e["n"]))
            except KeyError:
                raise ValidationError(_m("dd.d2.puente.hay_pines_sin_conectar", eid=_vm(eid))) from None
            r = retardos.get(eid, e.get("retardo", retardo))
            tplh, tphl = (r, r) if not isinstance(r, (tuple, list)) else r
            extra = {"tcd": contaminacion, "laxa": laxa} if modelo == "ventana" else {}
            c.puerta(Puerta(f"c_{eid}", t, ins, red_de.get(eid, eid), tplh, tphl, modelo,
                            od=e.get("od") is True, **extra))
        elif t in FFS:
            from academic_core.domain.digital.drc import pines_biestable
            n = len(pines_biestable(e))
            try:
                ins = tuple(red_de.get(src[(eid, p)], src[(eid, p)]) for p in range(n))
            except KeyError:
                raise ValidationError(_m("dd.d2.puente.hay_pines_sin_conectar_2", eid=_vm(eid))) from None
            r = retardos.get(eid, e.get("retardo", retardo))
            tplh, tphl = (r, r) if not isinstance(r, (tuple, list)) else r
            c.puerta(Puerta(f"c_{eid}", t, ins, eid, tplh, tphl, "inercial",
                            flanco=e.get("flanco", "asc"), asincronas=e.get("asincronas") is True))
        elif t == PULLUP:
            if (eid, 0) not in src:
                raise ValidationError(_m("dd.d2.puente.resistencia_pull_up_sin", eid=_vm(eid)))
            c.pullup(red_de.get(src[(eid, 0)], src[(eid, 0)]))
        elif t == OUTPUT:
            if (eid, 0) not in src:
                raise ValidationError(_m("dd.d2.puente.salida_sin_conectar", eid=_vm(eid)))
            alias[eid] = red_de.get(src[(eid, 0)], src[(eid, 0)])
    return c, alias
