# SPDX-License-Identifier: MIT
"""CI-4 ola 1 (dominio del editor): historial deshacer/rehacer, selección
múltiple, portapapeles, DRC eléctrico y biblioteca de componentes.

Todo puro y sin Qt: opera sobre `Circuit` nuevos (nunca muta), así que el
historial guarda estados y deshacer es volver al anterior. La UI
(`ui/schematic.py`, ola 2) solo pide y dibuja. El DRC severiza lo que
`Circuit.validate()` ya veía, más cortocircuitos y paralelos que el
solucionador no debe encontrarse por sorpresa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import (
    BLOCK, COMPONENT_PINS, Circuit, CircuitError, Component,
)
from academic_core.domain.circuits.circuits.buses import revisa_buses
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
)

LIMITE_HISTORIAL = 200
_AUTO_NET = re.compile(r"^n\d+$")
_REF_NETS = ("0", "GND")


def _reconstruye(nombre: str, componentes: list[Component],
                 notas: str = "", parametros: dict | None = None) -> Circuit:
    """Circuit nuevo con esos componentes (el historial no muta)."""
    c = Circuit(nombre)
    c.notes = notas
    c.parametros = dict(parametros or {})
    for comp in componentes:
        c.add(Component(comp.ref, comp.type, comp.value,
                        dict(comp.pins), dict(comp.parameters),
                        dict(comp.metadata or {})))
    return c


def _iguales(a: Circuit, b: Circuit) -> bool:
    return a.to_storage() == b.to_storage()


# ---------------------------------------------------------------------------
# Historial deshacer/rehacer
# ---------------------------------------------------------------------------

class Historial:
    """Pila de estados con límite. `aplica` guarda; deshacer/rehacer
    devuelven False en los extremos en vez de reventar."""

    def __init__(self, circuito: Circuit, limite: int = LIMITE_HISTORIAL):
        self._pasado: list[Circuit] = []
        self._futuro: list[Circuit] = []
        self._actual = circuito
        self._limite = limite

    @property
    def actual(self) -> Circuit:
        return self._actual

    def aplica(self, fn, *args) -> Circuit:
        """Corre `fn(actual, *args) -> Circuit` y lo guarda."""
        nuevo = fn(self._actual, *args)
        if not isinstance(nuevo, Circuit):
            raise EntradaInvalida(
                "el editor devuelve Circuit nuevos, no otra cosa")
        self._pasado.append(self._actual)
        if len(self._pasado) > self._limite:
            self._pasado.pop(0)
        self._futuro.clear()
        self._actual = nuevo
        return nuevo

    def deshacer(self) -> bool:
        if not self._pasado:
            return False
        self._futuro.append(self._actual)
        self._actual = self._pasado.pop()
        return True

    def rehacer(self) -> bool:
        if not self._futuro:
            return False
        self._pasado.append(self._actual)
        self._actual = self._futuro.pop()
        return True

    def registra(self, nuevo: Circuit) -> Circuit:
        """Guarda un estado ya construido (p. ej. el formulario) como un paso más.

        Es el mismo contrato que ``aplica`` pero para cuando la operación no se
        puede expresar como ``fn(actual)`` porque la construye otro servicio."""
        if not isinstance(nuevo, Circuit):
            raise EntradaInvalida("el editor guarda Circuit, no otra cosa")
        self._pasado.append(self._actual)
        if len(self._pasado) > self._limite:
            self._pasado.pop(0)
        self._futuro.clear()
        self._actual = nuevo
        return nuevo

    @property
    def puede_deshacer(self) -> bool:
        return bool(self._pasado)

    @property
    def puede_rehacer(self) -> bool:
        return bool(self._futuro)


# ---------------------------------------------------------------------------
# Selección múltiple (conjunto de refs con operaciones)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Seleccion:
    """Refs elegidas. Vacía es válida (no hay nada que borrar)."""
    refs: frozenset = frozenset()

    def mas(self, circuito: Circuit, *refs: str) -> "Seleccion":
        validas = {c.ref for c in circuito.components}
        malas = [r for r in refs if r not in validas]
        if malas:
            raise EntradaInvalida(f"no existen: {malas}")
        return Seleccion(self.refs | frozenset(refs))

    def menos(self, *refs: str) -> "Seleccion":
        return Seleccion(self.refs - frozenset(refs))

    def alterna(self, circuito: Circuit, ref: str) -> "Seleccion":
        if ref in self.refs:
            return self.menos(ref)
        return self.mas(circuito, ref)

    def todo(self, circuito: Circuit) -> "Seleccion":
        return Seleccion(frozenset(c.ref for c in circuito.components))

    def limpia(self) -> "Seleccion":
        return Seleccion()


def suprime(circuito: Circuit, sel: Seleccion) -> Circuit:
    """El circuito sin las elegidas (las redes se recalculan solas)."""
    return _reconstruye(circuito.name,
                        [c for c in circuito.components
                         if c.ref not in sel.refs], circuito.notes,
                        circuito.parametros)


def mueve(circuito: Circuit, sel: Seleccion, dx: int, dz: int) -> Circuit:
    """Desplaza las elegidas en rejilla (las demás, quietas).

    Sin posición se parte de (0, 0): documentado, no inventado.
    """
    if not isinstance(dx, int) or not isinstance(dz, int):
        raise EntradaInvalida("dx y dz enteros de rejilla")
    nuevos = []
    for c in circuito.components:
        if c.ref not in sel.refs:
            nuevos.append(c)
            continue
        md = dict(c.metadata or {})
        x = md.get("x", 0) + dx
        y = md.get("y", 0) + dz
        if not isinstance(x, int) or not isinstance(y, int):
            raise EntradaInvalida(
                f"{c.ref} tiene posición no entera y no se mueve")
        md.update({"x": x, "y": y})
        nuevos.append(Component(c.ref, c.type, c.value, dict(c.pins),
                                dict(c.parameters), md))
    return _reconstruye(circuito.name, nuevos, circuito.notes, circuito.parametros)


# ---------------------------------------------------------------------------
# Portapapeles: copiar a texto, pegar con refs y redes frescas
# ---------------------------------------------------------------------------

def copia(circuito: Circuit, sel: Seleccion) -> str:
    """Las elegidas a `circuits/1` en texto (viaja con pos y rot)."""
    from academic_core.domain.circuits.circuits.schematic import (
        SchematicDoc,
    )
    if not sel.refs:
        raise EntradaInvalida("nada elegido: no hay nada que copiar")
    sub = _reconstruye(circuito.name,
                       [c for c in circuito.components
                        if c.ref in sel.refs], "", circuito.parametros)
    pos = {c.ref.upper(): [c.metadata.get("x", 0),
                           c.metadata.get("y", 0)]
           for c in sub.components}
    rot = {c.ref.upper(): c.metadata.get("rot", 0)
           for c in sub.components}
    return SchematicDoc.from_circuit(sub, pos=pos, rot=rot).to_json()


def duplica(circuito: Circuit, sel: Seleccion, dx: int = 8,
            dz: int = 8) -> Circuit:
    """Copiar y pegar la selección en un solo paso (refs y redes frescas).

    Es ``pega(copia(...))`` sin tocar el portapapeles del sistema: el gesto
    «duplicar» de un editor. Se desplaza ``dx``/``dz`` para que la copia no
    se monte sobre el original.
    """
    return pega(circuito, copia(circuito, sel), dx, dz)


def pega(circuito: Circuit, texto: str, dx: int = 8,
         dz: int = 8) -> Circuit:
    """Pega el texto del portapapeles con desplazamiento.

    Refs frescas (LETRA+n libre), redes auto (`n…`) frescas, nombradas
    fusionadas a propósito (pegar dos veces el bloque lo cablea igual),
    posiciones desplazadas y rot conservado.
    """
    from academic_core.domain.circuits.circuits.schematic import (
        SchematicDoc,
    )
    if not isinstance(dx, int) or not isinstance(dz, int):
        raise EntradaInvalida("dx y dz enteros de rejilla")
    try:
        doc = SchematicDoc.from_json(texto)
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"el portapapeles no trae un esquema: {exc}"
                              ) from None
    usados = {c.ref.upper() for c in circuito.components}
    redes = set(circuito.nets)
    auton = {n for n in redes if _AUTO_NET.match(n or "")}
    cont = 0

    def fresca_red(n: str) -> str:
        nonlocal cont
        if n in _REF_NETS or (n or "").upper() in _REF_NETS:
            return "0"
        if _AUTO_NET.match(n or ""):
            while True:
                cont += 1
                cand = f"n{cont}peg"
                if cand not in redes and cand not in auton:
                    redes.add(cand)
                    return cand
        redes.add(n)
        return n

    nuevos = list(circuito.components)
    for e in doc.componentes:
        base = (e.tipo or "?")[:1].upper()
        k = 1
        while f"{base}{k}" in usados:
            k += 1
        ref = f"{base}{k}"
        usados.add(ref)
        mapa = {nd: fresca_red(nd) for nd in e.nodos}
        comp = doc_componente_a(e, ref, mapa)
        if e.pos is not None:
            md = dict(comp.metadata or {})
            md.update({"x": e.pos[0] + dx, "y": e.pos[1] + dz,
                       "rot": e.rot})
            comp = Component(comp.ref, comp.type, comp.value,
                             dict(comp.pins), dict(comp.parameters), md)
        nuevos.append(comp)
    # los `.param` del portapapeles que aquí no existen viajan con lo pegado;
    # los que ya existen mandan los de aquí (como SPICE: un nombre, un valor)
    parametros = dict(circuito.parametros)
    for k, v in doc.parametros.items():
        if not any(k.lower() == x.lower() for x in parametros):
            parametros[k] = v
    out = _reconstruye(circuito.name, nuevos, circuito.notes, parametros)
    if parametros or any((c.metadata or {}).get("expr") or (c.metadata or {}).get("expr_params")
                         for c in out.components):
        from academic_core.domain.circuits.circuits.parametros import reevalua
        out = reevalua(out)
    return out


def doc_componente_a(e, ref: str, mapa: dict) -> Component:
    """Una entrada del esquema a `Component` con redes remapeadas."""
    from academic_core.domain.circuits.circuits.contrato import magnitud
    from academic_core.domain.circuits.units import Quantity
    t = (e.tipo or "").upper()
    if t == BLOCK:
        if len(e.pines) != len(e.nodos):
            raise EntradaInvalida(f"{e.id}: nodos y pines de bloque no casan")
        params = {"pins": [[str(p[0]), str(p[1])] for p in e.pines]}
        params.update(e.params or {})
        return Component(ref, BLOCK, None,
                         {str(p[0]): mapa[nd] for p, nd in zip(e.pines, e.nodos)},
                         params)
    pines = COMPONENT_PINS.get(t)
    if pines is None:
        raise EntradaInvalida(f"tipo {e.tipo!r} sin pines")
    if len(e.nodos) != len(pines):
        raise EntradaInvalida(f"{e.id}: nodos y pines no casan")
    valor = None
    if e.valor:
        q = magnitud(e.valor, e.unidad or "1", e.id)
        valor = Quantity(q.value, q.unit)
    comp = Component(ref, t, valor,
                     {p: mapa[nd] for p, nd in zip(pines, e.nodos)})
    if e.modelo:
        comp.metadata["spice_model_name"] = e.modelo
    if e.expr:
        comp.metadata["expr"] = e.expr
    if e.expr_params:
        comp.metadata["expr_params"] = dict(e.expr_params)
    from academic_core.domain.circuits.circuits.schematic import param_de_texto
    comp.parameters.update({k: param_de_texto(t, k, v) for k, v in (e.params or {}).items()})
    return comp


# ---------------------------------------------------------------------------
# DRC eléctrico (errores y avisos con motivo, nunca traceback)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Hallazgo:
    """Un problema del DRC: código, severidad, dónde y por qué."""
    codigo: str
    severidad: str  # "error" | "aviso"
    ref: str
    motivo: str

    def linea(self) -> str:
        marca = "✘" if self.severidad == "error" else "!"
        return f"{marca} {self.codigo} en {self.ref}: {self.motivo}"


def _uso(circuito: Circuit) -> dict[str, list[str]]:
    uso: dict[str, list[str]] = {}
    for c in circuito.components:
        for pin, net in c.pins.items():
            uso.setdefault(net, []).append(f"{c.ref}.{pin}")
    return uso


def drc(circuito: Circuit, analisis=None) -> tuple[Hallazgo, ...]:
    """Pasa el DRC y devuelve los hallazgos (vacío = limpio).

    El lienzo vacío es válido (no hay nada que comprobar); todo lo demás
    se severiza: lo que impide resolver es error, lo sospechoso es aviso.
    Las reglas eléctricas de §7.8 (flotantes, lazos, dos salidas,
    realimentación, valores, modelos y AC sin análisis) están en
    `drc_electrico`; `analisis` es la lista de `SchematicDoc.analisis`.
    """
    if not circuito.components:
        return ()
    out: list[Hallazgo] = []
    uso = _uso(circuito)
    if not any(n.upper() in _REF_NETS for n in circuito.nets):
        out.append(Hallazgo("E-SIN-REF", "error", circuito.name,
                            "sin nodo 0/GND no se puede resolver: "
                            "pon tierra con la herramienta de masa"))
    for c in circuito.components:
        nets = list(c.pins.values())
        if c.type.upper() in ("V", "E") and len(set(nets)) == 1:
            out.append(Hallazgo("E-V-CORTO", "error", c.ref,
                                "fuente de tensión cortocircuitada "
                                f"(los dos pines en {nets[0]})"))
        if c.type.upper() in ("I", "F", "H") and len(set(nets)) == 1:
            out.append(Hallazgo("A-I-CORTO", "aviso", c.ref,
                                "fuente cortocircuitada: circula sin "
                                "hacer nada (válido pero inútil)"))
        if c.type.upper() in ("R", "C", "L", "V", "I", "E", "G", "H",
                               "F", "T") and c.value is None:
            out.append(Hallazgo("E-SIN-VALOR", "error", c.ref,
                                f"{c.type} sin valor: escribe «1k» o "
                                "«4u7» en su campo"))
        for pin, net in c.pins.items():
            if _AUTO_NET.match(net or ""):
                out.append(Hallazgo("A-SIN-CONECTAR", "aviso",
                                    f"{c.ref}.{pin}",
                                    f"pin en red auto {net}: aún no "
                                    "cableado"))
    vistos: dict[frozenset, str] = {}
    for c in circuito.components:
        if c.type.upper() in ("V", "E"):
            par = frozenset(c.pins.values())
            if len(par) == 2:
                if par in vistos:
                    out.append(Hallazgo(
                        "E-V-PARALELO", "error", c.ref,
                        f"fuente ideal en paralelo con {vistos[par]}: "
                        "corriente indeterminada"))
                else:
                    vistos[par] = c.ref
    for net, pins in uso.items():
        if net.upper() in _REF_NETS:
            continue
        if len(pins) == 1 and not _AUTO_NET.match(net or ""):
            out.append(Hallazgo("A-NODO-SOLO", "aviso", pins[0],
                                f"nodo {net} con un solo pin: quedó "
                                "colgando al borrar"))
    pos: dict[tuple, str] = {}
    for c in circuito.components:
        md = c.metadata or {}
        if isinstance(md.get("x"), int) and isinstance(md.get("y"), int):
            xy = (md["x"], md["y"])
            if xy in pos:
                out.append(Hallazgo("A-SOLAPE", "aviso", c.ref,
                                    f"misma casilla que {pos[xy]}: "
                                    "se dibujan uno encima del otro"))
            else:
                pos[xy] = c.ref
    for codigo, ref, motivo in revisa_buses(circuito.nets):
        out.append(Hallazgo(codigo, "aviso", ref, motivo))
    from academic_core.domain.circuits.circuits.drc_electrico import reglas
    out.extend(reglas(circuito, analisis))
    return tuple(out)


# ---------------------------------------------------------------------------
# Biblioteca: los 15 tipos como dato (la UI los dibuja, no los define)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FichaTipo:
    """Un tipo colocable: nombre, pines, valor y parámetros por defecto."""
    tipo: str
    nombre: str
    pines: tuple
    valor_defecto: str
    params: tuple = ()
    descripcion: str = ""


BIBLIO: dict[str, FichaTipo] = {}


def _ficha(tipo: str, nombre: str, valor: str, params: tuple = (),
           descripcion: str = "") -> None:
    BIBLIO[tipo] = FichaTipo(tipo, nombre,
                             tuple(COMPONENT_PINS[tipo]), valor, params,
                             descripcion)


_ficha("R", "Resistencia", "1 kohm", (),
       "IEC rectangular por defecto, ANSI zigzag alternable")
_ficha("C", "Condensador", "1 uF")
_ficha("L", "Bobina", "10 mH")
_ficha("V", "Fuente de tensión", "5 V")
_ficha("I", "Fuente de corriente", "1 mA")
_ficha("D", "Diodo", "",
       (("Is", "1e-14 A"), ("n", "1"), ("Vt", "25.85 mV")))
_ficha("Q", "Transistor bipolar", "",
       (("polarity", "NPN"), ("Is", "1e-14 A"), ("Bf", "100"),
        ("Br", "1"), ("Nf", "1"), ("Nr", "1"), ("Vt", "25.85 mV")))
_ficha("M", "MOSFET", "",
       (("polarity", "NMOS"), ("Kp", "0.0002"), ("Vto", "1 V"),
        ("Lambda", "0.02"), ("Phi", "0.6 V"), ("Gamma", "0.5")))
_ficha("J", "JFET", "",
       (("polarity", "NCHAN"), ("Idss", "0.01 A"), ("Vp", "3 V"),
        ("Lambda", "0.01")))
_ficha("E", "Fuente dependiente VCVS", "2",
       (("cp", ""), ("cn", "0")))
_ficha("G", "Fuente dependiente VCCS", "1 mS",
       (("cp", ""), ("cn", "0")))
_ficha("H", "Fuente dependiente CCVS", "1 kohm",
       (("control_ref", ""),))
_ficha("F", "Fuente dependiente CCCS", "2",
       (("control_ref", ""),))
_ficha("O", "Op-amp ideal", "",
       (), "V+ = V−, corriente de entrada nula")
_ficha("T", "Transformador ideal", "2",
       (), "n = N1/N2 en el valor, adimensional")
_ficha("Z", "Línea de transmisión ideal", "",
       (("Z0", "50 ohm"), ("TD", "1 ns")),
       "sin pérdidas (elemento T de SPICE); solo TRAN y AC con el motor rápido")

ESTILOS = ("iec", "ansi")


def estilo_valido(modo: str) -> bool:
    """IEC 60617 por defecto (D5); ANSI/IEEE alternable."""
    return (modo or "").strip().lower() in ESTILOS


__all__ = ["Historial", "Seleccion", "suprime", "mueve", "copia", "pega",
           "duplica",
           "Hallazgo", "drc", "FichaTipo", "BIBLIO", "ESTILOS",
           "estilo_valido", "LIMITE_HISTORIAL"]
