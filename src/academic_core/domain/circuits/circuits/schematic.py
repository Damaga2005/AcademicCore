# SPDX-License-Identifier: MIT
"""CI-0 (formato pendiente) / CI-4 base: esquema `circuits/1` (Anexo B.1).

`SchematicDoc`: componentes con posición de dibujo, modelos, cables,
análisis, etiquetas y meta — sin Qt, solo datos. Dos digests: el funcional
(sin posiciones: lo que se simula) y el de dibujo (con posiciones: lo que
se ve). Versión `schema` con rechazo de mayor desconocida; `\r\n` se
normaliza (E-21); valores en texto exacto validados contra el lector
estricto de CI-0.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuit import (
    BLOCK, COMPONENT_PINS, block_interface,
)
from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida, magnitud,
)

FORMATO = "circuits/1"
SCHEMA = 1

#: Tipos de anotación del esquema (§6.3 L12): texto, flecha, región, sonda o
#: nota. Una anotación es **dibujo**: no cambia lo que se simula.
ANOTACION_KINDS = ("text", "arrow", "region", "probe", "note")


def param_a_texto(v) -> str:
    """Un parámetro de pieza a texto **exacto** (B.1: «valores en texto exacto»).

    Una `Quantity` sale como «valor unidad» (`1E-14 A`, `25.85 mV`) si la
    unidad se vuelve a leer igual; si no tiene símbolo legible (la `Kp` en
    A/V², la `Lambda` en 1/V) sale en unidades base con su dimensión:
    `0.0002 @-2,-4,6,3,0,0,0`. Antes se escribía el `repr` de Python
    («Quantity(value=…)») y la pieza volvía sin poderse resolver.
    """
    from academic_core.domain.circuits.units import Quantity, parse_unit
    if not isinstance(v, Quantity):
        return str(v)
    sym = v.unit.symbol
    try:
        u = parse_unit(sym)
        legible = u.dimension == v.unit.dimension and u.factor == v.unit.factor
    except Exception:  # noqa: BLE001 - símbolo no legible: forma con dimensión
        legible = False
    if legible:
        return f"{v.value}" if sym == "1" else f"{v.value} {sym}"
    return f"{v.to_base()} @{','.join(str(d) for d in v.unit.dimension)}"


def param_de_texto(tipo: str, clave: str, v):
    """Inversa de `param_a_texto` para los campos numéricos de cada tipo.

    Solo se convierten las claves del registro cerrado de parámetros del
    motor (`mna.analysis.PARAM_REGISTRY`) y `ac_mag`; el resto (p. ej.
    `polarity`) se queda como texto. Un número sin unidad en un campo con
    dimensión se lee en unidades base de esa dimensión (la `Kp` «0.0002» de
    la biblioteca es 0,0002 A/V²).
    """
    import re
    from decimal import Decimal, InvalidOperation

    from academic_core.domain.circuits.mna.analysis import PARAM_REGISTRY, _unit1
    from academic_core.domain.circuits.units import DIMENSIONLESS, Quantity, parse_quantity
    if not isinstance(v, str):
        return v
    m = re.fullmatch(r"\s*(\S+) @(-?\d+(?:,-?\d+){6})\s*", v)
    if m:
        try:
            dim = tuple(int(x) for x in m.group(2).split(","))
            return Quantity(Decimal(m.group(1)), _unit1(dim))
        except (InvalidOperation, ValueError):
            return v
    campos = dict(PARAM_REGISTRY.get(tipo.upper(), {}))
    if clave not in campos and clave != "ac_mag":
        return v
    try:
        q = parse_quantity(v)
    except Exception:  # noqa: BLE001 - texto que no es magnitud: se respeta
        return v
    dim = campos.get(clave, (DIMENSIONLESS, None))[0]
    if q.unit.dimension == DIMENSIONLESS and dim != DIMENSIONLESS:
        return Quantity(q.value, _unit1(dim))
    return q


@dataclass
class EsquemaEntry:
    """Un componente del esquema (el `pos` puede ser None: auto-coloca CI-4)."""

    id: str
    tipo: str
    nodos: list
    valor: str = ""
    unidad: str = ""
    tol: str = ""
    pos: list | None = None
    rot: int = 0
    mirror: str = ""            # "" | "h" | "v": reflejo del símbolo (solo dibujo)
    modelo: str = ""
    params: dict = field(default_factory=dict)
    #: Solo para `tipo == "X"` (bloque): la interfaz de la hoja,
    #: `[[pin, "l"|"r"], ...]`, en el mismo orden que `nodos`.
    pines: list = field(default_factory=list)
    #: Valor por expresión sobre los `.param` (§7.2), sin llaves: `Rf/Ri`.
    #: `valor` guarda el resultado evaluado; al leer se recalcula y manda esta.
    expr: str = ""
    #: Parámetros de modelo de un D/Q/M/J dados por expresión (§7.2): clave del
    #: motor → expresión sin llaves (`{"Is": "is0*2"}`). `params` guarda el valor.
    expr_params: dict = field(default_factory=dict)


@dataclass
class SchematicDoc:
    titulo: str = ""
    asignatura: str = ""
    bloque: str = ""
    componentes: list = field(default_factory=list)  # EsquemaEntry
    modelos: list = field(default_factory=list)      # dicts id/tipo/params
    cables: list = field(default_factory=list)
    #: Uniones explícitas (§6.3b): `[[x, y], …]`, los puntos donde dos o más
    #: tramos se juntan de verdad. Un cruce sin punto **no** conecta.
    junctions: list = field(default_factory=list)
    #: Anotaciones del usuario (§6.3 L12): `{kind, anchor, data}` con `kind` en
    #: `ANOTACION_KINDS`. Solo dibujo: no cambian lo que se simula.
    anotaciones: list = field(default_factory=list)
    analisis: list = field(default_factory=list)
    modo_dibujo: str = ""
    etiquetas: list = field(default_factory=list)
    notas: str = ""
    convenciones: dict = field(default_factory=dict)
    #: Hojas reutilizables (bloques §7.7), en su forma de `circuits/1`:
    #: `nombre`, `pines`, `netlist`, `notas`. Vacío en los esquemas planos.
    bloques: list = field(default_factory=list)
    #: `.param` globales (§7.2): nombre → expresión en texto. Vacío en los
    #: esquemas sin parámetros (y entonces no aparece en el JSON).
    parametros: dict = field(default_factory=dict)

    def valida(self) -> list[str]:
        """Errores de forma (vacío = válido)."""
        fallos = []
        ids = [c.id.upper() for c in self.componentes]
        if len(set(ids)) != len(ids):
            fallos.append("ids de componente duplicados")
        from academic_core.domain.circuits.circuit import _REF_RE
        for c in self.componentes:
            if not _REF_RE.match(c.id.upper()):
                fallos.append(f"id {c.id!r} no es LETRA+dígitos")
            if not c.nodos:
                fallos.append(f"{c.id} sin nodos")
            if c.valor:
                try:
                    magnitud(c.valor, c.unidad or "1", c.id)
                except EntradaInvalida as exc:
                    if getattr(exc, "mensaje_limite", None):
                        raise                  # CI-16 E11: un límite se dice como límite
                    fallos.append(f"{c.id}: {exc}")
            if c.pos is not None and (
                    len(c.pos) != 2 or
                    not all(isinstance(x, int) for x in c.pos)):
                fallos.append(f"{c.id}: pos no es [x, y] enteros")
            if not isinstance(c.expr_params, dict) or not all(
                    isinstance(k, str) and isinstance(v, str) for k, v in c.expr_params.items()):
                fallos.append(f"{c.id}: expr_params no es un objeto clave → expresión")
            if c.mirror not in ("", "h", "v"):
                fallos.append(f"{c.id}: espejo {c.mirror!r} no es '', 'h' ni 'v'")
            if (c.tipo or "").upper() == BLOCK:
                fallos.extend(_valida_bloque_entry(c))
        if not isinstance(self.parametros, dict) or not all(
                isinstance(k, str) and isinstance(v, str)
                for k, v in self.parametros.items()):
            fallos.append("params: no es un objeto nombre → expresión en texto")
        fallos.extend(_valida_geometria(self.cables, self.junctions))
        fallos.extend(_valida_anotaciones(self.anotaciones))
        nombres = [str(b.get("nombre", "")) for b in self.bloques
                   if isinstance(b, dict)]
        if len(nombres) != len(self.bloques):
            fallos.append("bloques mal formados: no son objetos")
        elif len(set(nombres)) != len(nombres):
            fallos.append("bloques con nombre repetido")
        from academic_core.domain.circuits.circuits.bloques import SubSheet
        for b in self.bloques:
            if not isinstance(b, dict):
                continue
            try:
                SubSheet.desde_entrada(b)
            except ValueError as exc:
                fallos.append(f"bloque: {exc}")
        return fallos

    def digest_funcional(self) -> str:
        """Sin posiciones: lo que se simula."""
        partes = [self.titulo, self.asignatura, self.bloque]
        for c in sorted(self.componentes, key=lambda c: c.id.upper()):
            campos = [c.id.upper(), c.tipo, c.valor, c.unidad, c.modelo,
                      ",".join(c.nodos),
                      json.dumps(c.params, sort_keys=True)]
            if (c.tipo or "").upper() == BLOCK:
                # La interfaz forma parte de lo que se simula (decide el
                # reparto de pines del bloque), pero solo se añade a los
                # bloques: los digests de los esquemas planos no cambian.
                campos.append(json.dumps(c.pines))
            if c.expr:
                # solo cuando hay expresión: los digests de siempre no cambian
                campos.append("expr=" + c.expr)
            if c.expr_params:
                campos.append("expr_params=" + json.dumps(c.expr_params, sort_keys=True))
            partes.append("|".join(campos))
        if self.parametros:
            partes.append("params|" + json.dumps(self.parametros, sort_keys=True))
        for b in sorted(self.bloques, key=lambda b: str(b.get("nombre", ""))):
            # Una hoja distinta cambia lo que se simula, aunque el dibujo de
            # arriba sea el mismo.
            partes.append("hoja|" + json.dumps(b, sort_keys=True))
        return "sha256:" + hashlib.sha256(
            "\n".join(partes).encode()).hexdigest()[:16]

    def digest_dibujo(self) -> str:
        """Con posiciones: lo que se ve."""
        partes = [self.digest_funcional()]
        for c in sorted(self.componentes, key=lambda c: c.id.upper()):
            partes.append(f"{c.id.upper()}@{c.pos}:{c.rot}:{c.mirror}")
        if self.cables or self.junctions:
            # El cableado solo cuenta cuando existe: un esquema plano conserva
            # su digest de dibujo byte a byte como antes de A4.
            partes.append("cables|" + json.dumps(self.cables, sort_keys=True))
            partes.append("uniones|" + json.dumps(self.junctions, sort_keys=True))
        if self.anotaciones:
            # Como los cables: las anotaciones solo cuentan cuando existen.
            partes.append("anotaciones|" + json.dumps(self.anotaciones,
                                                       sort_keys=True))
        return "sha256:" + hashlib.sha256(
            "\n".join(partes).encode()).hexdigest()[:16]

    def to_json(self) -> str:
        doc = {
            "format": FORMATO,
            "schema": SCHEMA,
            "id": self.digest_funcional(),
            "meta": {"titulo": self.titulo, "asignatura": self.asignatura,
                     "bloque": self.bloque, "convencion": self.convenciones},
            "componentes": [
                {k: v for k, v in {
                    "id": c.id, "tipo": c.tipo, "valor": c.valor,
                    "unidad": c.unidad, "tol": c.tol, "nodos": c.nodos,
                    "pos": c.pos, "rot": c.rot, "mirror": c.mirror,
                    "modelo": c.modelo,
                    "params": c.params, "pines": c.pines,
                    "expr": c.expr, "expr_params": c.expr_params}.items()
                 if v not in ("", [], {})}
                for c in sorted(self.componentes,
                                key=lambda c: c.id.upper())],
            "modelos": self.modelos,
            "cables": self.cables,
            "analisis": self.analisis,
            "modo_dibujo": self.modo_dibujo,
            "etiquetas": self.etiquetas,
            "notas": self.notas,
        }
        if self.bloques:
            # Solo aparece cuando hay jerarquía: un esquema plano serializa
            # byte a byte igual que antes de A1.
            doc["bloques"] = self.bloques
        if self.junctions:
            # Igual que los bloques: las uniones solo aparecen cuando existen
            # (§6.3b); un esquema sin cables reserializa como siempre.
            doc["junctions"] = self.junctions
        if self.anotaciones:
            # Idem (L12): las anotaciones solo aparecen cuando existen.
            doc["annotations"] = self.anotaciones
        if self.parametros:
            # Idem (§7.2): los `.param` solo aparecen cuando existen.
            doc["params"] = self.parametros
        return json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=1)

    @classmethod
    def from_json(cls, texto: str) -> "SchematicDoc":
        try:
            doc = json.loads(texto.replace("\r\n", "\n"))
        except ValueError as exc:
            raise EntradaInvalida(f"JSON roto: {exc}") from None
        if doc.get("format") != FORMATO:
            raise EntradaInvalida(
                f"formato {doc.get('format')!r}; se esperaba {FORMATO!r}")
        schema = doc.get("schema", 0)
        if not isinstance(schema, int) or schema < 1:
            raise EntradaInvalida(f"schema malo: {schema!r}")
        if schema > SCHEMA:
            raise EntradaInvalida(
                f"schema {schema} mayor que {SCHEMA}: actualiza el programa")
        try:
            meta = doc.get("meta", {})
            out = cls(titulo=meta.get("titulo", ""),
                      asignatura=meta.get("asignatura", ""),
                      bloque=meta.get("bloque", ""),
                      modelos=doc.get("modelos", []),
                      cables=doc.get("cables", []),
                      junctions=doc.get("junctions", []),
                      anotaciones=list(doc.get("annotations", [])),
                      analisis=doc.get("analisis", []),
                      modo_dibujo=doc.get("modo_dibujo", ""),
                      etiquetas=doc.get("etiquetas", []),
                      notas=doc.get("notas", ""),
                      convenciones=meta.get("convencion", {}),
                      bloques=list(doc.get("bloques", [])),
                      parametros=dict(doc.get("params", {}) or {}))
            for c in doc.get("componentes", []):
                out.componentes.append(EsquemaEntry(
                    id=c["id"], tipo=c.get("tipo", ""), nodos=list(c["nodos"]),
                    valor=c.get("valor", ""), unidad=c.get("unidad", ""),
                    tol=c.get("tol", ""), pos=c.get("pos"),
                    rot=c.get("rot", 0), mirror=c.get("mirror", ""),
                    modelo=c.get("modelo", ""),
                    params=dict(c.get("params", {})),
                    pines=[list(p) for p in c.get("pines", [])],
                    expr=str(c.get("expr", "")),
                    expr_params=c.get("expr_params", {}) or {}))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            # CI-15 §19.1: un fichero con campos que faltan o de otro tipo se rechaza con
            # un mensaje seguro (antes salía un `KeyError` suelto).
            raise EntradaInvalida(
                f"esquema mal formado ({type(exc).__name__}: {str(exc)[:40]})") from None
        fallos = out.valida()
        if fallos:
            raise EntradaInvalida("; ".join(fallos))
        return out

    def to_circuit(self, con_layout: bool = False) -> Circuit:
        """Al modelo canónico.

        Sin `con_layout` las posiciones no viajan (como siempre: solo
        dibujo). Con `con_layout` cada posición va a `metadata` (x, y,
        rot) y el reflejo a `mirror` para que el editor la recupere tal
        cual.
        """
        from academic_core.domain.circuits.units import Quantity
        c = Circuit(self.titulo or "esquema")
        c.parametros = dict(self.parametros)
        refs: set = set()                 # ``Circuit._add_en_bloque``: sin coste cuadrático
        for e in self.componentes:
            t = e.tipo.upper()
            md: dict = {}
            if con_layout and e.pos is not None:
                md = {"x": e.pos[0], "y": e.pos[1], "rot": e.rot}
            if con_layout and e.mirror:
                md["mirror"] = e.mirror
            if t == BLOCK:
                if len(e.pines) != len(e.nodos):
                    raise EntradaInvalida(
                        f"{e.id}: {len(e.nodos)} nodos para {len(e.pines)} pines de bloque")
                if not str((e.params or {}).get("sheet", "")).strip():
                    raise EntradaInvalida(f"{e.id}: bloque sin hoja")
                pins = {}
                interfaz = []
                for item, net in zip(e.pines, e.nodos):
                    pin, lado = str(item[0]), str(item[1])
                    pins[pin] = net
                    interfaz.append([pin, lado])
                params = {"pins": interfaz}
                params.update(e.params)
                c._add_en_bloque(Component(e.id.upper(), BLOCK, None, pins, params, md), refs)
                continue
            pines = COMPONENT_PINS.get(t)
            if pines is None:
                raise EntradaInvalida(f"tipo {e.tipo!r} sin pines")
            if len(e.nodos) != len(pines):
                raise EntradaInvalida(
                    f"{e.id}: {len(e.nodos)} nodos para {len(pines)} pines")
            valor = None
            if e.valor:
                q = magnitud(e.valor, e.unidad or "1", e.id)
                valor = Quantity(q.value, q.unit)
            comp = Component(e.id.upper(), t, valor, dict(zip(pines, e.nodos)),
                             {}, md)
            if e.expr:
                comp.metadata["expr"] = e.expr
            if e.expr_params:
                comp.metadata["expr_params"] = dict(e.expr_params)
            if e.modelo:
                # en metadata: los motores exigen sus parámetros exactos y un
                # nombre de modelo en `parameters` los hacía rechazar la pieza
                comp.metadata["spice_model_name"] = e.modelo
            comp.parameters.update(
                {k: param_de_texto(t, k, v) for k, v in (e.params or {}).items()})
            c._add_en_bloque(comp, refs)
        if c.parametros or any(e.expr or e.expr_params for e in self.componentes):
            # falla cerrado: el valor guardado se recalcula desde su expresión
            from academic_core.domain.circuits.circuits.parametros import reevalua
            c = reevalua(c)
        return c

    @classmethod
    def from_circuit(cls, circuito: Circuit, titulo: str = "",
                     pos: dict | None = None,
                     rot: dict | None = None,
                     mirror: dict | None = None) -> "SchematicDoc":
        """Al esquema (pos Maps ref→[x, y]; rot ref→grados; mirror ref→''|'h'|'v'; None = auto).

        Sin mapas explícitos se leen de `metadata` (x, y, rot, mirror):
        el circuito ya sabe dónde está cada cosa y el esquema lo respeta.
        """
        md_pos = {c.ref.upper(): [c.metadata["x"], c.metadata["y"]]
                  for c in circuito.components
                  if isinstance((c.metadata or {}).get("x"), int)
                  and isinstance((c.metadata or {}).get("y"), int)}
        md_rot = {c.ref.upper(): c.metadata["rot"]
                  for c in circuito.components
                  if isinstance((c.metadata or {}).get("rot"), int)}
        md_mirror = {c.ref.upper(): c.metadata["mirror"]
                     for c in circuito.components
                     if (c.metadata or {}).get("mirror") in ("h", "v")}
        out = cls(titulo=titulo or circuito.name,
                  parametros=dict(circuito.parametros))
        for comp in sorted(circuito.components, key=lambda c: c.ref.upper()):
            key = comp.ref.upper()
            pr = pos.get(key) if pos is not None else md_pos.get(key)
            rr = rot.get(key, 0) if rot is not None else md_rot.get(key, 0)
            mr = mirror.get(key, "") if mirror is not None else md_mirror.get(key, "")
            if comp.type.upper() == BLOCK:
                interfaz = block_interface(comp)
                out.componentes.append(EsquemaEntry(
                    id=key, tipo=BLOCK, nodos=[comp.pins[p] for p, _ in interfaz],
                    pos=pr, rot=rr, mirror=mr,
                    pines=[[p, lado] for p, lado in interfaz],
                    params={k: (dict(v) if isinstance(v, dict) else str(v))
                            for k, v in comp.parameters.items() if k != "pins"}))
                continue
            pines = COMPONENT_PINS[comp.type.upper()]
            nodos = [comp.pins[p] for p in pines]
            valor, unidad = "", ""
            if comp.value is not None:
                valor, unidad = str(comp.value.value), comp.value.unit.display
            out.componentes.append(EsquemaEntry(
                id=key, tipo=comp.type.upper(), nodos=nodos,
                valor=valor, unidad=unidad, pos=pr, rot=rr, mirror=mr,
                modelo=(comp.parameters.get("spice_model_name", "")
                        or (comp.metadata or {}).get("spice_model_name", "")),
                params={k: param_a_texto(v) for k, v in comp.parameters.items()
                        if k != "spice_model_name"},
                expr=str((comp.metadata or {}).get("expr", "")),
                expr_params=dict((comp.metadata or {}).get("expr_params") or {})))
        return out

    def biblioteca(self) -> dict:
        """Las hojas del documento como `{nombre: SubSheet}` para `aplanar`."""
        from academic_core.domain.circuits.circuits.bloques import SubSheet
        return {str(b.get("nombre")): SubSheet.desde_entrada(b)
                for b in self.bloques}


def _valida_geometria(cables: list, junctions: list) -> list[str]:
    """Chequeos de forma de los cables y las uniones (§6.3b)."""
    fallos = []
    for i, c in enumerate(cables):
        if not isinstance(c, dict) or set(c) != {"de", "a"}:
            fallos.append(f"cable {i}: no es un objeto con 'de' y 'a'")
            continue
        for clave in ("de", "a"):
            v = c[clave]
            if not (isinstance(v, (list, tuple)) and len(v) == 2
                    and all(isinstance(n, int) for n in v)):
                fallos.append(f"cable {i}: {clave} no es [x, y] enteros")
    for i, u in enumerate(junctions):
        if not (isinstance(u, (list, tuple)) and len(u) == 2
                and all(isinstance(n, int) for n in u)):
            fallos.append(f"unión {i}: no es [x, y] enteros")
    return fallos


def _es_punto(v) -> bool:
    """¿Es `[x, y]` con enteros?"""
    return (isinstance(v, (list, tuple)) and len(v) == 2
            and all(isinstance(n, int) for n in v))


def _valida_anotaciones(anotaciones: list) -> list[str]:
    """Chequeos de forma de las anotaciones del usuario (§6.3, L12)."""
    fallos = []
    for i, a in enumerate(anotaciones):
        if not isinstance(a, dict):
            fallos.append(f"anotación {i}: no es un objeto")
            continue
        kind = str(a.get("kind", "")).lower()
        if kind not in ANOTACION_KINDS:
            fallos.append(f"anotación {i}: kind {kind!r} no es {ANOTACION_KINDS}")
            continue
        if "anchor" in a and not _es_punto(a["anchor"]):
            fallos.append(f"anotación {i}: anchor no es [x, y] enteros")
        datos = a.get("data", {})
        if not isinstance(datos, dict):
            fallos.append(f"anotación {i}: data no es un objeto")
            continue
        if kind in ("text", "note", "probe"):
            if not str(datos.get("texto", "")).strip():
                fallos.append(f"anotación {i}: texto vacío")
        elif kind == "arrow":
            if not _es_punto(datos.get("a")) or not _es_punto(datos.get("b")):
                fallos.append(f"anotación {i}: flecha sin 'a' y 'b' [x, y]")
        elif kind == "region":
            puntos = datos.get("puntos")
            if not (isinstance(puntos, list) and len(puntos) >= 3
                    and all(_es_punto(p) for p in puntos)):
                fallos.append(f"anotación {i}: región con menos de 3 puntos")
    return fallos


def _valida_bloque_entry(c: EsquemaEntry) -> list[str]:
    """Chequeos de forma de una instancia de bloque en `circuits/1`."""
    fallos = []
    if not c.pines:
        fallos.append(f"{c.id}: bloque sin interfaz")
        return fallos
    if len(c.pines) != len(c.nodos):
        fallos.append(
            f"{c.id}: {len(c.nodos)} nodos para {len(c.pines)} pines de bloque")
    for item in c.pines:
        if not (isinstance(item, (list, tuple)) and len(item) == 2
                and str(item[0]).strip() and str(item[1]) in ("l", "r")):
            fallos.append(f"{c.id}: pin de bloque mal formado {item!r}")
    if not str((c.params or {}).get("sheet", "")).strip():
        fallos.append(f"{c.id}: bloque sin hoja")
    return fallos


__all__ = ["FORMATO", "SCHEMA", "ANOTACION_KINDS", "EsquemaEntry", "SchematicDoc"]
