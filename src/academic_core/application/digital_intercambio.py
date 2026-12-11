# SPDX-License-Identifier: MIT
"""DL-10: importar y exportar diseños del editor digital (BLIF, PLA, CSV).

- :func:`blif_a_diseno`: un BLIF (``formatos.blif``) → :class:`DigitalDesign` con puertas
  del editor. Cada ``.names`` se realiza como suma de productos: un NOT por literal negado
  (compartido por red), un AND por cubo (árbol si pasa de 8 literales), un OR de los cubos
  (árbol igual) y, si la cubierta es del OFF-set, NOR/NOT al final. Un cubo de un literal o
  un OR de un término son la propia red (el editor no tiene BUF: se usa el cable). Los
  latches: ``re``/``fe`` → DFF de flanco ascendente/descendente; ``ah``/``al`` → DLATCH
  activo a 1/0. Un latch **sin tipo o sin reloj** («global clock» en la especificación, que
  no dice cuál es ni qué flanco) se **rechaza** (falla cerrado) salvo que se pida
  ``reloj_global=True``: entonces es un DFF ascendente con una entrada de reloj nueva y un
  aviso (elección declarada, no de la especificación). ``.exdc`` no tiene equivalente en el diseño: se ignora con aviso.
- :func:`diseno_a_blif`: un diseño → texto BLIF. Puertas → cubiertas; DFF/DLATCH →
  ``.latch``; TFF y JKFF → ``.latch`` con su función de siguiente estado como ``.names``;
  cada salida → un ``.names`` buffer. Falla cerrado con lo que BLIF genérico no expresa:
  tres estados, drenador abierto, pull-up, SR (estado prohibido), entradas asíncronas.
- :func:`tabla_a_pla` / :func:`pla_a_tabla`, :func:`tabla_a_csv` / :func:`csv_a_tabla`.

Los nombres de BLIF que no son ids válidos del editor (``[A-Za-z_][A-Za-z0-9_]{0,31}``) se
sanean (otro carácter → ``_``, prefijo ``n_`` si empiezan por dígito) con un aviso por cada
uno; si dos quedan iguales se numeran.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass

from academic_core.application.digital_design import (
    FLIPFLOPS,
    GATES,
    INPUT,
    OUTPUT,
    DigitalDesign,
    default_stim,
)
from academic_core.domain.digital import esquema as E
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.formatos import blif as B
from academic_core.domain.digital.formatos.pla import escribir_pla, leer_pla
from academic_core.domain.digital.formatos.tabla_csv import leer_tabla_csv
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.intercambio.reloj_global_si_no": "reloj_global: sí o no",
    "app.intercambio.latch_sin_tipo_sin": "latch sin tipo o sin reloj ({v}): BLIF los ata a un reloj global que no "
                                          "define; para tomarlo como un DFF de flanco ascendente con una entrada de "
                                          "reloj nueva, impórtalo con «reloj global»",
    "app.intercambio.latch_sin_reloj_crea": "latch sin reloj: se crea la entrada de reloj «{reloj_global}»",
    "app.intercambio.latch_no_tiene_tipo": "el latch de «{salida}» no tiene tipo: se toma un DFF de flanco ascendente",
    "app.intercambio.latch_realimenta_directamente_pone": "el latch de «{salida}» se realimenta directamente: se pone "
                                                          "una puerta AND con las dos entradas unidas (Q AND Q = Q)",
    "app.intercambio.exdc_indiferentes_externas_no": ".exdc (indiferentes externas) no tiene equivalente en el diseño: "
                                                     "se ignora",
    "app.intercambio.tiene_pin_sin_conectar": "«{e}» tiene el pin {p} sin conectar",
    "app.intercambio.drenador_abierto_blif_generico": "«{e}» es de drenador abierto: BLIF genérico no lo expresa",
    "app.intercambio.tiene_pre_clr_asincronas": "«{e}» tiene PRE'/CLR' asíncronas: BLIF no las expresa",
    "app.intercambio.sr_su_estado_prohibido": "«{e}» es un SR: su estado prohibido (S = R = 1) no se expresa",
    "app.intercambio.no_puede_exportar_blif": "«{e}» ({t}) no se puede exportar a BLIF genérico",
    "app.intercambio.mas_entradas": "más de {max_entradas_nodo} entradas",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.intercambio.a.llama_editor": "«{nombre}» se llama «{cand}» en el editor",
}
registrar(TEXTOS)

_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z")
MAX_ARIDAD = 8


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_EXPORT: {msg}"), msg)


@dataclass(frozen=True)
class Importado:
    diseno: DigitalDesign
    avisos: tuple[str, ...]
    #: nombre BLIF → id del editor (entradas, salidas y salidas de latch)
    nombres: dict


# --------------------------------------------------------------------------- BLIF → diseño
class _Constructor:
    def __init__(self, nombre: str):
        self.d = DigitalDesign(nombre)
        self.avisos: list[str] = []
        self.usados: set[str] = set()
        self.nombres: dict[str, str] = {}
        self.ref: dict[str, str] = {}          # red BLIF → ref de su fuente en el diseño
        self.nots: dict[str, str] = {}
        self.consts: dict[int, str] = {}

    def id_para(self, nombre: str) -> str:
        base = re.sub(r"[^A-Za-z0-9_]", "_", nombre)
        if not base or not (base[0].isalpha() or base[0] == "_"):
            base = "n_" + base
        base = base[:32]
        cand, k = base, 2
        while cand in self.usados or cand in self.d.elements:
            suf = f"_{k}"
            cand = base[:32 - len(suf)] + suf
            k += 1
        if cand != nombre:
            self.avisos.append(_m("app.intercambio.a.llama_editor", nombre=_v(nombre), cand=_v(cand)))
        self.usados.add(cand)
        return cand

    def puerta(self, tipo: str, fuentes: list[str]) -> str:
        if len(fuentes) > MAX_ARIDAD:
            if tipo not in ("AND", "OR"):
                raise AssertionError(tipo)
            trozos = [self.puerta(tipo, fuentes[i:i + MAX_ARIDAD]) if
                      len(fuentes[i:i + MAX_ARIDAD]) > 1 else fuentes[i]
                      for i in range(0, len(fuentes), MAX_ARIDAD)]
            return self.puerta(tipo, trozos)
        gid = self.d.add_gate(tipo)
        if tipo != "NOT":
            self.d.set_arity(gid, len(fuentes))
        for p, s in enumerate(fuentes):
            self.d.connect(s, gid, p)
        return gid

    def const(self, v: int) -> str:
        if v not in self.consts:
            self.consts[v] = self.d.add_const(v)
        return self.consts[v]

    def negado(self, red: str) -> str:
        if red not in self.nots:
            self.nots[red] = self.puerta("NOT", [self.ref[red]])
        return self.nots[red]

    def nodo(self, n: B.Nodo) -> str:
        terminos: list[str] = []
        for cubo in n.cubos:
            lits = [self.ref[x] if c == "1" else self.negado(x)
                    for c, x in zip(cubo, n.entradas, strict=True) if c != "-"]
            if not lits:                                    # cubo universal
                return self.const(1 if n.on else 0)
            terminos.append(lits[0] if len(lits) == 1 else self.puerta("AND", lits))
        terminos = list(dict.fromkeys(terminos))
        if not terminos:                                    # cubierta vacía
            return self.const(0 if n.on else 1)
        if n.on:
            return terminos[0] if len(terminos) == 1 else self.puerta("OR", terminos)
        if len(terminos) == 1:
            return self.puerta("NOT", terminos)
        if len(terminos) <= MAX_ARIDAD:
            return self.puerta("NOR", terminos)
        return self.puerta("NOT", [self.puerta("OR", terminos)])


def blif_a_diseno(texto: str, *, reloj_global: bool = False) -> Importado:
    """BLIF → diseño del editor (ver el módulo). Falla cerrado si el BLIF no es válido o
    si tiene latches sin tipo o sin reloj y no se pide ``reloj_global``."""
    if not isinstance(reloj_global, bool):
        raise _bad(_m("app.intercambio.reloj_global_si_no"))
    red = B.leer_blif(texto)
    sin_reloj = [la.salida for la in red.latches if la.tipo is None or la.control is None]
    if sin_reloj and not reloj_global:
        raise _bad(_m("app.intercambio.latch_sin_tipo_sin", v=_v(', '.join(sin_reloj[:5]))))
    k = _Constructor(red.nombre if _ID.fullmatch(red.nombre) else "importado")
    d = k.d
    for i, s in enumerate((*red.entradas, *red.relojes)):
        eid = k.id_para(s)
        d.elements[eid] = {"type": INPUT, "x": 0, "y": 2 * i, **default_stim(i)}
        k.nombres[s] = k.ref[s] = eid
    reloj_global = None
    pendientes = []
    for la in red.latches:
        if la.tipo is None or la.control is None:
            if reloj_global is None:
                reloj_global = k.id_para("clk")
                d.elements[reloj_global] = {"type": INPUT, "x": 0, "y": -2,
                                            **default_stim(len(red.entradas))}
                k.avisos.append(_m("app.intercambio.latch_sin_reloj_crea", reloj_global=_v(reloj_global)))
            if la.tipo is None:
                k.avisos.append(_m("app.intercambio.latch_no_tiene_tipo", salida=_v(la.salida)))
        tipo = {"re": "DFF", "fe": "DFF", "ah": "DLATCH", "al": "DLATCH", None: "DFF"}[la.tipo]
        fid = d.add_gate(tipo)
        d.set_flipflop(fid, flanco="desc" if la.tipo in ("fe", "al") else "asc",
                       inicial=la.inicial)
        k.ref[la.salida] = fid
        k.nombres[la.salida] = fid
        pendientes.append((la, fid))
    for n in B._orden(red):
        k.ref[n.salida] = k.nodo(n)
    for la, fid in pendientes:
        dato = k.ref[la.entrada]
        if dato == fid:
            # el editor no deja que un elemento se alimente a sí mismo: Q → AND(Q, Q) → D
            dato = k.puerta("AND", [fid, fid])
            k.avisos.append(_m("app.intercambio.latch_realimenta_directamente_pone", salida=_v(la.salida)))
        d.connect(dato, fid, 0)
        d.connect(k.ref[la.control] if (la.tipo and la.control) else reloj_global, fid, 1)
    for j, s in enumerate(red.salidas):
        oid = k.id_para(s if s not in k.usados else f"{s}_out")
        d.elements[oid] = {"type": OUTPUT, "x": 40, "y": 2 * j}
        d.connect(k.ref[s], oid, 0)
        k.nombres.setdefault(s, oid)
        if s in red.entradas:
            k.nombres[f"{s}#salida"] = oid
    if red.exdc:
        k.avisos.append(_m("app.intercambio.exdc_indiferentes_externas_no"))
    _colocar(d)
    return Importado(d, tuple(k.avisos), dict(k.nombres))


def _colocar(d: DigitalDesign) -> None:
    """Coloca los elementos por niveles (columna = profundidad desde las entradas)."""
    fuentes: dict[str, list[str]] = {}
    for s, dst, _p in d.wires:
        fuentes.setdefault(dst, []).append(s)
    nivel: dict[str, int] = {}

    def lv(e: str, pila=()) -> int:
        if e in nivel:
            return nivel[e]
        t = d.elements[e]["type"]
        if t == INPUT or t in E.CONSTS or t in FLIPFLOPS or e in pila:
            nivel[e] = 1 if t in FLIPFLOPS else 0
            return nivel[e]
        nivel[e] = 1 + max((lv(s, (*pila, e)) for s in fuentes.get(e, [])), default=0)
        return nivel[e]

    filas: dict[int, int] = {}
    for e in d.elements:
        c = lv(e)
        r = filas.get(c, 0)
        filas[c] = r + 1
        d.elements[e]["x"], d.elements[e]["y"] = 8 * c, 4 * r


# --------------------------------------------------------------------------- diseño → BLIF
def _cubierta(tipo: str, n: int) -> tuple[tuple[str, ...], bool]:
    if tipo == "NOT":
        return ("0",), True
    if tipo in ("AND", "NAND"):
        return ("1" * n,), tipo == "AND"
    if tipo in ("OR", "NOR"):
        return tuple("-" * i + "1" + "-" * (n - i - 1) for i in range(n)), tipo == "OR"
    impares = tuple("".join(b) for b in itertools.product("01", repeat=n)
                    if b.count("1") % 2 == 1)
    return impares, tipo == "XOR"


def diseno_a_blif(dis: DigitalDesign, nombre: str | None = None) -> str:
    """Diseño del editor → BLIF (ver el módulo); falla cerrado con lo que no se expresa."""
    problemas = [p for p in dis.problems() if not p.startswith("tiene biestables")]
    els, wires = dis.datos_planos()
    fuente = {(dst, p): s for s, dst, p in wires}
    nodos: list[B.Nodo] = []
    latches: list[B.Latch] = []
    entradas = [e for e, x in els.items() if x["type"] == INPUT]
    salidas = [e for e, x in els.items() if x["type"] == OUTPUT]

    def ent(e: str, p: int) -> str:
        if (e, p) not in fuente:
            raise _bad(_m("app.intercambio.tiene_pin_sin_conectar", e=_v(e), p=_v(p)))
        return fuente[(e, p)]

    controles: set[str] = set()
    for e, x in els.items():
        t = x["type"]
        if t in (INPUT, OUTPUT):
            continue
        if t in E.CONSTS:
            nodos.append(B.Nodo(e, (), ("",) if t.endswith("1") else (), True))
        elif t in GATES:
            if x.get("od") is True:
                raise _bad(_m("app.intercambio.drenador_abierto_blif_generico", e=_v(e)))
            n = 1 if t == "NOT" else int(x["n"])
            cubos, on = _cubierta(t, n)
            nodos.append(B.Nodo(e, tuple(ent(e, p) for p in range(n)), cubos, on))
        elif t in FLIPFLOPS:
            if x.get("asincronas") is True:
                raise _bad(_m("app.intercambio.tiene_pre_clr_asincronas", e=_v(e)))
            if t == "SRFF":
                raise _bad(_m("app.intercambio.sr_su_estado_prohibido", e=_v(e)))
            clk = ent(e, 1 if t != "JKFF" else 2)
            controles.add(clk)
            if t in ("DFF", "DLATCH"):
                d = ent(e, 0)
            elif t == "TFF":
                d = f"{e}__d"
                nodos.append(B.Nodo(d, (ent(e, 0), e), ("10", "01"), True))
            else:                                         # JK: Q+ = J Q' + K' Q
                d = f"{e}__d"
                nodos.append(B.Nodo(d, (ent(e, 0), ent(e, 1), e), ("1-0", "-01"), True))
            asc = x.get("flanco", "asc") == "asc"
            tipo = ("re" if asc else "fe") if t != "DLATCH" else ("ah" if asc else "al")
            latches.append(B.Latch(d, e, tipo, clk, x.get("inicial", 0)))
        else:
            raise _bad(_m("app.intercambio.no_puede_exportar_blif", e=_v(e), t=_v(t)))
    if problemas:
        raise _bad(_Compuesto(problemas[:4], "; "))
    usadas_datos = {s for s, dst, p in wires if not (
        els[dst]["type"] in FLIPFLOPS and p == E.num_pines(els[dst]) - 1)}
    relojes = [e for e in entradas if e in controles and e not in usadas_datos
               and e not in {ent(o, 0) for o in salidas}]
    ins = [e for e in entradas if e not in relojes]
    outs = []
    for o in salidas:
        nodos.append(B.Nodo(o, (ent(o, 0),), ("1",), True))
        outs.append(o)
    texto = B.escribir_blif(nombre or (dis.name if _ID.fullmatch(dis.name) else "diseno"),
                            ins, outs, nodos, latches, relojes)
    B.leer_blif(texto)                                    # lo escrito se vuelve a leer
    return texto


def tabla_a_diseno(tabla: TruthTable, nombre: str = "desde_tabla") -> Importado:
    """Tabla de verdad → diseño del editor: cada salida, como suma de productos de
    :func:`espresso` (las indiferentes se usan donde reducen), pasada por BLIF. El diseño
    coincide con la tabla en las filas especificadas (las indiferentes quedan a lo que dé la
    cobertura)."""
    from academic_core.domain.digital.boolean.espresso import espresso
    if tabla.n > B.MAX_ENTRADAS_NODO:
        raise _bad(_m("app.intercambio.mas_entradas", max_entradas_nodo=_v(B.MAX_ENTRADAS_NODO)))
    nodos = []
    for o in tabla.outputs:
        unos, indif = list(tabla.minterms(o)), list(tabla.dont_cares(o))
        cubos = tuple(c.patron for c in espresso(tabla.n, unos, indif).implicantes) if unos \
            else ()
        nodos.append(B.Nodo(o, tuple(tabla.variables), cubos, True))
    return blif_a_diseno(B.escribir_blif(nombre, tabla.variables, tabla.outputs, nodos))


# --------------------------------------------------------------------------- PLA y CSV
def tabla_a_pla(tabla: TruthTable, *, tipo: str = "fd", minimizar: bool = False) -> str:
    return escribir_pla(tabla, tipo=tipo, minimizar=minimizar)


def pla_a_tabla(texto: str) -> tuple[TruthTable, tuple[str, ...]]:
    p = leer_pla(texto)
    return p.tabla, tuple(p.avisos)


def tabla_a_csv(tabla: TruthTable) -> str:
    return tabla.to_csv()


def csv_a_tabla(texto: str, n_entradas: int | None = None) -> TruthTable:
    return leer_tabla_csv(texto, n_entradas)


__all__ = [
    "Importado",
    "blif_a_diseno",
    "csv_a_tabla",
    "diseno_a_blif",
    "pla_a_tabla",
    "tabla_a_csv",
    "tabla_a_diseno",
    "tabla_a_pla",
]
