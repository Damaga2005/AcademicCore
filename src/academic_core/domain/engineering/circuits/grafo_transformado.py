# SPDX-License-Identifier: MIT
"""CI-3 ola 6 (dominio): el **grafo transformado** completo de §6.4.

La spec §6.4 describe cada modo como un ``TransformedGraph`` inmutable,
serializable y determinista. La ola 5 (:mod:`grafo_simbolico`) construyó solo
el **grafo de valores** que la vista simbólica del modo M6 necesitaba; aquí se
construye el grafo **completo** y **uniforme** para **todos** los modos:

- ``nodos`` — cada nudo final, con los nudos que se **fusionaron** en él
  (``merged_from``) y su papel (``role``: normal, ground_ac, puerto…).
- ``elementos`` — cada elemento final con su **procedencia** (``origin``: de
  qué ref nace, qué regla ``TR-xx`` lo produjo y en qué paso) y su ``style``.
- ``eliminados`` — los fantasmas (``removed``) de lo que desapareció, con
  cómo lo hizo (abierto / cortado / apagado / sustituido).
- ``equivalencias`` — las reglas aplicadas (``equivalences``): qué sustituye a
  qué y con qué ``TR-xx``.
- ``pasos`` — la secuencia animable (``steps``, §6.10).
- ``contexto`` — banda/``s``/``ω``/puerto/``t_switch``, **punto Q**, regiones
  activas, hipótesis y convenios.

**Honestidad.** El grafo **no** recalcula la física: se **deriva de la secuencia
certificada** (:func:`dibujo.pasos`), es decir, del mismo transformado que el
motor ya resuelve y verifica —``pasos`` denuncia si el recorrido no termina en
el resultado certificado—. Aquí solo se le da forma de grafo: se numeran nodos
y elementos, se deduce qué nudos se **fusionaron** (un «cortocircuito» funde
dos nudos: al comparar los pines entre estados consecutivos, el nudo que
desaparece es el que se fue al que queda) y se traducen las ``Sustitucion`` a
``Equivalencia``. Si un modo colapsa sin pasos intermedios (thévenin, dos
puertos), su única sustitución se cuelga del paso de resultado.

Se cumplen las invariantes de §6.4: **T6-10** (todo elemento tiene ``origin``
con al menos un ref de origen) y el último estado del grafo coincide con el
resultado certificado por el modo.

Nombres: la spec usa claves en inglés (``nodes``, ``elements``, ``removed``,
``equivalences``, ``steps``, ``mode``); el laboratorio es en español, así que
los campos son ``nodos``, ``elementos``, ``eliminados``, ``equivalencias``,
``pasos`` y ``familia``. La correspondencia es 1:1.

Sin Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from academic_core.domain.engineering.circuit import Circuit

#: versión del formato serializado (§6.4)
VERSION = "circuit-transform/1"

#: estilos de un ``GElement`` (§6.4)
ESTILOS = ("unchanged", "replaced", "new", "removed_ghost",
           "shorted", "opened", "zeroed")
#: roles de un ``GNode`` (§6.4)
ROLES = ("normal", "ground_ac", "virtual_ground", "port+", "port-")
#: modos de desaparición de un fantasma (§6.4)
FANTASMAS = ("open", "short", "zeroed", "replaced")

#: nudos que hacen de referencia
_TIERRA = ("0", "GND")


@dataclass(frozen=True)
class Origen:
    """Procedencia de un elemento del grafo (§6.4, ``GElement.origin``)."""

    source_refs: tuple = ()
    rule_id: str = ""
    step_id: str = ""
    reason_id: str = ""

    def to_dict(self) -> dict:
        return {"source_refs": list(self.source_refs), "rule_id": self.rule_id,
                "step_id": self.step_id, "reason_id": self.reason_id}


@dataclass(frozen=True)
class NodoGrafo:
    """Un nudo del grafo final (§6.4, ``GNode``)."""

    id: str
    net: str
    merged_from: tuple = ()
    role: str = "normal"

    def to_dict(self) -> dict:
        return {"id": self.id, "net": self.net,
                "merged_from": list(self.merged_from), "role": self.role}


@dataclass(frozen=True)
class ElementoGrafo:
    """Un elemento del grafo final, con procedencia y estilo (§6.4)."""

    id: str
    kind: str
    params: dict
    pins: dict
    origin: Origen
    style: str = "unchanged"

    def to_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "params": dict(self.params),
                "pins": dict(self.pins), "origin": self.origin.to_dict(),
                "style": self.style}


@dataclass(frozen=True)
class Fantasma:
    """Un elemento eliminado, dibujado en tenue con su razón (§6.4, L6)."""

    source_ref: str
    how: str
    rule_id: str = ""

    def to_dict(self) -> dict:
        return {"source_ref": self.source_ref, "how": self.how,
                "rule_id": self.rule_id}


@dataclass(frozen=True)
class Equivalencia:
    """Una regla aplicada: qué sustituye a qué (§6.4, ``Equivalence``)."""

    rule_id: str
    before: tuple = ()
    after: tuple = ()
    formula_id: str = ""
    note: str = ""

    def to_dict(self) -> dict:
        return {"rule_id": self.rule_id, "before": list(self.before),
                "after": list(self.after), "formula_id": self.formula_id,
                "note": self.note}


@dataclass(frozen=True)
class PasoGrafo:
    """Un paso de la animación (§6.10, ``TransformStep``)."""

    id: str
    index: int
    title: str
    rule_id: str = ""
    reason_id: str = ""
    graph_before_id: str = ""
    graph_after_id: str = ""
    highlights: tuple = ()
    assumptions: tuple = ()
    equations: tuple = ()
    duration_ms: int = 0
    easing: str = ""

    @property
    def refs(self) -> tuple:
        return tuple(h["element_id"] for h in self.highlights)

    def to_dict(self) -> dict:
        return {"id": self.id, "index": self.index, "title": self.title,
                "rule_id": self.rule_id, "reason_id": self.reason_id,
                "graph_before_id": self.graph_before_id,
                "graph_after_id": self.graph_after_id,
                "highlights": [dict(h) for h in self.highlights],
                "assumptions": list(self.assumptions),
                "equations": list(self.equations),
                "duration_ms": self.duration_ms, "easing": self.easing}


@dataclass(frozen=True)
class ContextoTransformado:
    """El contexto de la transformación (§6.4, ``TransformContext``)."""

    familia: str = ""
    freq_band: str = ""
    omega: str = ""
    s: str = ""
    puerto: tuple = ()
    t_switch: str = ""
    punto_q: dict = field(default_factory=dict)
    region_activa: dict = field(default_factory=dict)
    hipotesis: tuple = ()
    convenios: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"familia": self.familia, "freq_band": self.freq_band,
                "omega": self.omega, "s": self.s, "port": list(self.puerto),
                "t_switch": self.t_switch, "bias": dict(self.punto_q),
                "active_region": dict(self.region_activa),
                "assumptions": list(self.hipotesis),
                "conventions": dict(self.convenios)}


@dataclass(frozen=True)
class GrafoTransformado:
    """El grafo transformado completo de un modo (§6.4, ``TransformedGraph``)."""

    modo: str
    familia: str = ""
    contexto: ContextoTransformado = field(
        default_factory=ContextoTransformado)
    nodos: tuple = ()
    elementos: tuple = ()
    eliminados: tuple = ()
    equivalencias: tuple = ()
    pasos: tuple = ()
    version: str = VERSION

    def nodo(self, net: str) -> "NodoGrafo | None":
        for n in self.nodos:
            if n.net == net:
                return n
        return None

    def elemento(self, ref: str) -> "ElementoGrafo | None":
        for e in self.elementos:
            if e.id == ref:
                return e
        return None

    def por_estilo(self, estilo: str) -> tuple:
        return tuple(e for e in self.elementos if e.style == estilo)

    def redes(self) -> dict:
        """``{net: node_id}`` del estado final."""
        return {n.net: n.id for n in self.nodos}

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "mode": self.modo,
            "mode_family": self.familia,
            "context": self.contexto.to_dict(),
            "nodes": [n.to_dict() for n in self.nodos],
            "elements": [e.to_dict() for e in self.elementos],
            "removed": [g.to_dict() for g in self.eliminados],
            "equivalences": [q.to_dict() for q in self.equivalencias],
            "steps": [p.to_dict() for p in self.pasos],
        }


# ---------------------------------------------------------------------------
# Derivación de la secuencia certificada
# ---------------------------------------------------------------------------

def _aplicadas(pasos: tuple, tr) -> list:
    """``[(indice, Sustitucion)]`` en orden, sin duplicar.

    Thévenin y dos puertos no fotografía pasos intermedios: su única
    sustitución no aparece en ningún ``Paso`` y se cuelga del de resultado.
    La deduplicación es por contenido, no por identidad: ``pasos`` y
    ``transformacion`` corren el modo por separado y las ``Sustitucion`` son
    objetos distintos.
    """
    pares = [(p.indice, p.sustitucion) for p in pasos if p.sustitucion]
    vistas = {(s.ref, s.regla, s.antes, s.despues) for _, s in pares}
    for s in tr.sustituciones:
        clave = (s.ref, s.regla, s.antes, s.despues)
        if clave not in vistas:
            vistas.add(clave)
            pares.append((pasos[-1].indice, s))
    return pares


def _ids_de_red(circuito: Circuit) -> dict:
    """``{net: node_id}`` determinista (la tierra primero)."""
    nets = sorted({n for c in circuito.components for n in c.pins.values()},
                  key=lambda n: (n.upper() not in _TIERRA, n))
    return {net: f"n{i}" for i, net in enumerate(nets)}


def _fusiones(pasos: tuple) -> dict:
    """``{net_final: (nets_fundidos,…)}`` a partir de los cortocircuitos.

    Un ``cortocircuito`` funde dos nudos: el nudo de origen desaparece y todo
    lo que iba a él pasa al nudo que queda. Se detecta comparando los pines de
    cada elemento entre estados consecutivos, pero **solo** en los pasos que
    declaran un cortocircuito (los únicos que funden nudos); así no se confunde
    con un simple recableado (thévenin, puertos).
    """
    padre: dict = {}

    def raiz(x: str) -> str:
        padre.setdefault(x, x)
        while padre[x] != x:
            padre[x] = padre[padre[x]]
            x = padre[x]
        return x

    def funde(quita: str, queda: str) -> None:
        rq, rr = raiz(quita), raiz(queda)
        if rq != rr:
            padre[rq] = rr

    vistos: set = set()
    for antes, despues in zip(pasos, pasos[1:]):
        s = despues.sustitucion
        if s is None or "cortocircuito" not in (s.despues or "").lower():
            continue
        ca, cd = antes.circuito, despues.circuito
        nets_a = {n for c in ca.components for n in c.pins.values()}
        nets_d = {n for c in cd.components for n in c.pins.values()}
        vistos |= nets_a | nets_d
        pa = {c.ref: dict(c.pins) for c in ca.components}
        pd = {c.ref: dict(c.pins) for c in cd.components}
        for ref in set(pa) & set(pd):
            for pin, na in pa[ref].items():
                nd = pd[ref].get(pin)
                if nd is None or nd == na:
                    continue
                if na not in nets_d and nd in nets_a:
                    funde(na, nd)
    grupo: dict = {}
    for n in vistos:
        grupo.setdefault(raiz(n), set()).add(n)
    return {n: tuple(sorted(x for x in grupo[raiz(n)] if x != n))
            for n in vistos}


def _estilo(despues: str) -> str:
    """``style`` de un elemento que sobrevive cambiando, según su destino."""
    d = (despues or "").strip().lower()
    if d == "abierto":
        return "opened"
    if "cortocircuito" in d or d.startswith("tierra ac"):
        return "shorted"
    if d.startswith("fuente de 0"):
        return "zeroed"
    return "replaced"


def _fantasma(despues: str) -> str:
    """``how`` de un elemento eliminado, según el destino que declaró."""
    d = (despues or "").strip().lower()
    if d == "abierto":
        return "open"
    if "cortocircuito" in d or d.startswith("tierra ac"):
        return "short"
    if d.startswith("fuente de 0"):
        return "zeroed"
    return "replaced"


def _texto(v) -> str:
    """Texto legible de un valor/parámetro (``Quantity.format()`` si lo hay)."""
    if v is None:
        return ""
    fmt = getattr(v, "format", None)
    return fmt() if callable(fmt) else str(v)


def _params(c) -> dict:
    p = {"value": _texto(c.value)}
    for k, v in (c.parameters or {}).items():
        p[k] = _texto(v)
    return p


def _procedencia(pasos: tuple, tr) -> tuple:
    """``(sub_de, creado_por, cambiado_por)`` a partir de las sustituciones."""
    sub_de: dict = {}
    creado_por: dict = {}
    cambiado_por: dict = {}
    for idx, s in _aplicadas(pasos, tr):
        sub_de[s.ref] = s
        cambiado_por[s.ref] = (s, idx)
        for d in s.destinos:
            creado_por[d] = (s, idx)
    return sub_de, creado_por, cambiado_por


def _elemento(c, net_id: dict, proc: tuple, familia: str) -> ElementoGrafo:
    ref = c.ref
    sub_de, creado_por, cambiado_por = proc
    if ref in creado_por:                       # lo creó una sustitución
        s, idx = creado_por[ref]
        origen = Origen((s.ref,), s.regla or familia, f"s{idx}", s.motivo)
        estilo = "new"
    elif ref in cambiado_por:                   # sobrevivió, pero cambió
        s, idx = cambiado_por[ref]
        origen = Origen((ref,), s.regla or familia, f"s{idx}", s.motivo)
        estilo = _estilo(s.despues)
    else:                                       # intacto desde el original
        origen = Origen((ref,), familia, "s0", "")
        estilo = "unchanged"
    return ElementoGrafo(
        id=ref, kind=c.type.upper(), params=_params(c),
        pins={p: net_id.get(n, n) for p, n in c.pins.items()},
        origin=origen, style=estilo)


def _nodos(final: Circuit, net_id: dict, fundidos: dict, modo: str,
           kw: dict, virtuales: tuple = ()) -> tuple:
    out = []
    for net in net_id:
        role = "normal"
        if modo == "thevenin":
            if net == kw.get("polo_a"):
                role = "port+"
            elif net == kw.get("polo_b"):
                role = "port-"
        elif modo == "dos_puertos":
            if net in (kw.get("a1"), kw.get("a2")):
                role = "port+"
            elif net in (kw.get("b1"), kw.get("b2")):
                role = "port-"
        if role == "normal" and net.upper() not in _TIERRA and net.upper() in {str(v).upper()
                                                for v in virtuales}:
            role = "virtual_ground"
        if role == "normal" and net.upper() in _TIERRA and fundidos.get(net):
            role = "ground_ac"
        out.append(NodoGrafo(net_id[net], net, fundidos.get(net, ()), role))
    return tuple(out)


def _eliminados(original: Circuit, elementos: tuple, proc: tuple,
                familia: str, tr) -> tuple:
    """Fantasmas: los refs del original que **no sobreviven como ellos mismos**.

    Un elemento sobrevive si el grafo final tiene un elemento con su ref cuya
    procedencia apunta a ese mismo ref. Si el ref reaparece pero lo creó otra
    cosa (thévenin renombra su ``V1``/``R1``), el original es un fantasma.
    Cuando el modo tiene una única sustitución «colectiva» (``red`` → Vth+Rth),
    el fantasma hereda su regla ``TR-xx``.
    """
    sub_de, _, _ = proc
    refs_orig = {c.ref for c in original.components}
    unica = None
    if len(tr.sustituciones) == 1 and tr.sustituciones[0].ref not in refs_orig:
        unica = tr.sustituciones[0]
    vivos = {e.id for e in elementos if e.id in e.origin.source_refs}
    out = []
    for c in original.components:
        if c.ref in vivos:
            continue
        s = sub_de.get(c.ref)
        s = s or unica
        out.append(Fantasma(c.ref,
                            _fantasma(s.despues if s else ""),
                            (s.regla if s else familia) or familia))
    return tuple(out)


def _equivalencias(pasos: tuple, tr) -> tuple:
    out = []
    for idx, s in _aplicadas(pasos, tr):
        out.append(Equivalencia(
            rule_id=s.regla or "", before=(s.ref,), after=tuple(s.destinos),
            formula_id=s.regla or "",
            note=f"{s.antes} → {s.despues}: {s.motivo}"))
    return tuple(out)


def _pasos_grafo(pasos: tuple) -> tuple:
    out = []
    for p in pasos:
        out.append(PasoGrafo(
            id=f"s{p.indice}", index=p.indice, title=p.titulo,
            rule_id=p.regla or "", reason_id=p.motivo or "",
            graph_before_id=(f"g{p.indice - 1}" if p.indice > 0 else ""),
            graph_after_id=f"g{p.indice}",
            highlights=tuple({"element_id": r, "role": rol}
                             for r, rol in p.resaltado),
            assumptions=tuple(p.capas.get("hipotesis") or ()),
            equations=(),
            duration_ms=p.duracion_ms, easing=p.easing))
    return tuple(out)


def _contexto(modo: str, familia: str, kw: dict, tr, pasos: tuple
              ) -> ContextoTransformado:
    datos = tr.datos or {}
    freq_band = ""
    omega = ""
    s = ""
    puerto: tuple = ()
    t_switch = ""
    if modo == "fasores":
        freq_band, omega = "mid", str(datos.get("f", kw.get("f", "")))
    elif modo == "laplace":
        freq_band, s = "s", str(datos.get("s", kw.get("s", "")))
    elif modo == "laplace_simbolico":
        s = "s"
    elif modo == "thevenin":
        puerto = (kw.get("polo_a", ""), kw.get("polo_b", ""))
    elif modo == "dos_puertos":
        puerto = (kw.get("a1", ""), kw.get("b1", ""),
                  kw.get("a2", ""), kw.get("b2", ""))
        freq_band, omega = "mid", str(kw.get("f", ""))
    elif modo == "conmutacion":
        t_switch = str(datos.get("tramo", ""))
    elif modo == "pequena_senal":
        freq_band, omega = "mid", str(datos.get("f", ""))
    elif modo == "transitorio":
        freq_band = "dc"

    region: dict = {}
    hip: list = []
    for p in pasos:
        region.update(p.capas.get("region") or {})
        for h in (p.capas.get("hipotesis") or ()):
            if h not in hip:
                hip.append(h)

    convenios: dict = {}
    if modo == "fasores":
        convenios = {"phasor_sign": "e^+jωt",
                     "rms_or_peak": str(datos.get("convenio", "")),
                     "current_ref": "entra por el +"}
    return ContextoTransformado(
        familia=familia, freq_band=freq_band, omega=omega, s=s, puerto=puerto,
        t_switch=t_switch, punto_q=dict(datos.get("punto_q") or {}),
        region_activa=region, hipotesis=tuple(hip), convenios=convenios)


def construye(circuito: Circuit, modo: str, **kw) -> GrafoTransformado:
    """El ``TransformedGraph`` completo de ``modo`` sobre ``circuito`` (§6.4).

    Se **deriva de la secuencia certificada** (:func:`dibujo.pasos`): no
    recalcula física. Si el modo no es aplicable, el grafo es el del estado
    original con sus equivalencias vacías. Valen T6-10 (todo elemento con
    ``origin``) y la coincidencia del estado final con el resultado del modo.
    """
    from academic_core.domain.engineering.circuits import dibujo as D

    modo = (modo or "").strip().lower()
    pasos = D.pasos(circuito, modo, **kw)
    tr = D.transformacion(circuito, modo, **kw)
    familia = D.familia(modo)
    final = pasos[-1].circuito

    net_id = _ids_de_red(final)
    proc = _procedencia(pasos, tr)
    elementos = tuple(_elemento(c, net_id, proc, familia)
                      for c in final.components)
    return GrafoTransformado(
        modo=modo, familia=familia,
        contexto=_contexto(modo, familia, kw, tr, pasos),
        nodos=_nodos(final, net_id, _fusiones(pasos), modo, kw,
                     (tr.datos or {}).get("virtual_grounds", ())),
        elementos=elementos,
        eliminados=_eliminados(circuito, elementos, proc, familia, tr),
        equivalencias=_equivalencias(pasos, tr),
        pasos=_pasos_grafo(pasos),
    )


__all__ = ["VERSION", "ESTILOS", "ROLES", "FANTASMAS",
           "Origen", "NodoGrafo", "ElementoGrafo", "Fantasma", "Equivalencia",
           "PasoGrafo", "ContextoTransformado", "GrafoTransformado", "construye"]
