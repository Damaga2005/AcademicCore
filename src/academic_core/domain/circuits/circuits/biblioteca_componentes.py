# SPDX-License-Identifier: MIT
"""CI-4 §7.3: biblioteca de componentes `circuit-library/1` con procedencia.

Una `ComponentLibrary` agrupa `LibItem`: tipo de pieza, nombre, categoría,
parámetros por defecto, tolerancias, **límites** (Vmax, Imax, Pmax), referencia
de hoja de datos, notas, etiquetas, licencia y **procedencia**.

**Regla de honestidad de datos (§7.3), aplicada al validar:**

* `procedencia` es una de `PROCEDENCIAS`. Una pieza de «hoja de datos» o de
  «modelo de fabricante» (un `.lib` importado, `importa_lib.py`) exige
  `datasheet_ref` (no se acepta un modelo comercial sin su fuente).
* Un «modelo docente» es **no físico** por construcción (`no_fisico=True`) y
  no lleva referencia de hoja de datos: sus valores son de aula.
* `aproximado=True` marca un parámetro aproximado; la UI lo avisa.

**Lo que trae el laboratorio de serie es solo la familia «Genéricos de aula»**
(`SERIE_AULA`): R, C, L, fuentes, diodo, BJT, MOSFET, JFET, op-amp y
transformador ideales con los parámetros por defecto del editor. **No** trae
piezas con nombre comercial (2N3904, 741, …): no hay hojas de datos
verificadas en el repositorio y la regla prohíbe inventarlas. El alumno puede
crear las suyas (procedencia «usuario» u «hoja de datos» con su referencia) y
exportarlas/importarlas como JSON.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from academic_core.domain.circuits.circuit import BLOCK, COMPONENT_PINS, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

FORMATO = "circuit-library/1"
SCHEMA = 1

CATEGORIAS = ("Pasivos", "Fuentes", "Diodos", "BJT", "MOSFET", "JFET",
              "Amplificadores operacionales", "Reguladores/Referencias", "Potencia",
              "Magnéticos", "RF/Distribuidos", "Digital-interfaz", "Sensores",
              "Genéricos (ideales)")
PROCEDENCIAS = ("modelo docente", "hoja de datos", "modelo de fabricante", "usuario")
#: límites que se comprueban tras el punto de trabajo (§7.8) y su unidad base
LIMITES = {"Vmax": "V", "Imax": "A", "Pmax": "W"}
#: tamaño máximo de un JSON de biblioteca importado (§7.14: datos no confiables)
from academic_core.domain.circuits.circuits.formato import MAX_CIRCUIT_FILE_BYTES as MAX_BYTES  # noqa: E402
MAX_ITEMS = 2000


@dataclass(frozen=True)
class LibItem:
    id: str
    kind: str                       # letra del tipo (R, C, Q, …)
    name: str
    category: str
    provenance: str
    value_default: str = ""         # magnitud en texto («1 kohm») o vacío
    params_default: dict = field(default_factory=dict)   # texto exacto por clave
    tolerances: dict = field(default_factory=dict)       # p. ej. {"value": "5%"}
    limits: dict = field(default_factory=dict)           # Vmax/Imax/Pmax en texto
    datasheet_ref: str = ""
    notes: str = ""
    tags: tuple = ()
    licence: str = ""
    aproximado: bool = False
    no_fisico: bool = False

    def valida(self) -> list[str]:
        """Los fallos de forma y de la regla de procedencia (vacío = válido)."""
        from academic_core.domain.circuits.circuits.schematic import param_de_texto
        from academic_core.domain.circuits.mna.analysis import PARAM_REGISTRY
        from academic_core.domain.circuits.units import Quantity, parse_quantity
        f = []
        if not str(self.id).strip():
            f.append("id vacío")
        k = str(self.kind).upper()
        if k not in COMPONENT_PINS or k == BLOCK:
            f.append(f"{self.id}: tipo {self.kind!r} no es una pieza (los bloques van en §7.7)")
        if not str(self.name).strip():
            f.append(f"{self.id}: sin nombre")
        if self.category not in CATEGORIAS:
            f.append(f"{self.id}: categoría {self.category!r} desconocida")
        if self.provenance not in PROCEDENCIAS:
            f.append(f"{self.id}: procedencia {self.provenance!r} no es {PROCEDENCIAS}")
        if self.provenance in ("hoja de datos", "modelo de fabricante") and \
                not str(self.datasheet_ref).strip():
            f.append(f"{self.id}: «{self.provenance}» sin datasheet_ref: no se aceptan "
                     "parámetros de fabricante sin su fuente (§7.3)")
        if self.provenance == "modelo docente":
            if not self.no_fisico:
                f.append(f"{self.id}: un modelo docente se marca como no físico (§7.3)")
            if str(self.datasheet_ref).strip():
                f.append(f"{self.id}: un modelo docente no cita hoja de datos")
        if self.value_default:
            try:
                parse_quantity(self.value_default)
            except Exception as exc:  # noqa: BLE001 - el motivo va al informe
                f.append(f"{self.id}: valor por defecto ilegible ({exc})")
        campos = dict(PARAM_REGISTRY.get(k, {}))
        for clave, texto in (self.params_default or {}).items():
            if clave == "polarity":
                continue
            if clave == "kind" and k == "D":  # variante del diodo (texto), p. ej. ZENER
                from academic_core.domain.circuits.mna.diode import DIODE_KINDS
                if str(texto).upper() not in DIODE_KINDS:
                    f.append(f"{self.id}: kind = {texto!r} no es {sorted(DIODE_KINDS)}")
                continue
            if clave not in campos:
                f.append(f"{self.id}: parámetro {clave!r} no es del motor para {k}")
                continue
            v = param_de_texto(k, clave, str(texto))
            if not isinstance(v, Quantity):
                f.append(f"{self.id}: {clave} = {texto!r} no es una magnitud")
            elif v.unit.dimension != campos[clave][0]:
                f.append(f"{self.id}: {clave} = {texto!r} tiene otra dimensión")
            elif campos[clave][1] == "pos" and not v.to_base() > 0:
                f.append(f"{self.id}: {clave} = {texto!r} tiene que ser > 0")
            elif campos[clave][1] == "nonneg" and v.to_base() < 0:
                f.append(f"{self.id}: {clave} = {texto!r} tiene que ser ≥ 0")
        for clave, texto in (self.limits or {}).items():
            if clave not in LIMITES:
                f.append(f"{self.id}: límite {clave!r} no es {tuple(LIMITES)}")
                continue
            try:
                q = parse_quantity(str(texto))
            except Exception:  # noqa: BLE001
                f.append(f"{self.id}: límite {clave} = {texto!r} ilegible")
                continue
            if q.unit.base != LIMITES[clave] or q.to_base() <= 0:
                f.append(f"{self.id}: límite {clave} = {texto!r} debe ser positivo en "
                         f"{LIMITES[clave]}")
        return f

    def entrada(self) -> dict:
        d = asdict(self)
        d["tags"] = list(self.tags)
        return d


@dataclass
class ComponentLibrary:
    nombre: str
    items: list = field(default_factory=list)       # LibItem

    def valida(self) -> list[str]:
        f = []
        ids = [i.id for i in self.items]
        if len(set(ids)) != len(ids):
            f.append("ids de pieza repetidos")
        for i in self.items:
            f.extend(i.valida())
        return f

    def item(self, id_: str) -> LibItem:
        for i in self.items:
            if i.id == id_:
                return i
        raise EntradaInvalida(f"no hay pieza {id_!r} en la biblioteca {self.nombre!r}")

    def por_categoria(self) -> dict[str, list[LibItem]]:
        out: dict[str, list[LibItem]] = {}
        for i in self.items:
            out.setdefault(i.category, []).append(i)
        return out

    def to_json(self) -> str:
        return json.dumps({"format": FORMATO, "schema": SCHEMA, "nombre": self.nombre,
                           "items": [i.entrada() for i in self.items]},
                          ensure_ascii=False, sort_keys=True, indent=1)

    @classmethod
    def from_json(cls, texto: str) -> "ComponentLibrary":
        """Lee y **valida** una biblioteca (de usuario o importada); falla cerrado."""
        if len((texto or "").encode("utf-8")) > MAX_BYTES:
            raise EntradaInvalida(f"biblioteca de más de {MAX_BYTES} bytes")
        try:
            d = json.loads(texto)
        except ValueError as exc:
            raise EntradaInvalida(f"JSON roto: {exc}") from None
        if not isinstance(d, dict) or d.get("format") != FORMATO:
            raise EntradaInvalida(f"no es {FORMATO}")
        if not isinstance(d.get("schema"), int) or d["schema"] < 1:
            raise EntradaInvalida(f"schema malo: {d.get('schema')!r}")
        if d["schema"] > SCHEMA:
            raise EntradaInvalida(f"schema {d['schema']} mayor que {SCHEMA}: actualiza el programa")
        crudos = d.get("items", [])
        if not isinstance(crudos, list) or len(crudos) > MAX_ITEMS:
            raise EntradaInvalida("items mal formados o demasiados")
        items = []
        nombres = set(LibItem.__dataclass_fields__)
        for e in crudos:
            if not isinstance(e, dict):
                raise EntradaInvalida("pieza mal formada: no es un objeto")
            sobra = set(e) - nombres
            if sobra:
                raise EntradaInvalida(f"campos desconocidos en una pieza: {sorted(sobra)}")
            try:
                items.append(LibItem(**{**e, "tags": tuple(e.get("tags", ()))}))
            except TypeError as exc:
                raise EntradaInvalida(f"pieza incompleta: {exc}") from None
        lib = cls(str(d.get("nombre", "")), items)
        fallos = lib.valida()
        if fallos:
            raise EntradaInvalida("; ".join(fallos))
        return lib


def componente_de(item: LibItem, ref: str, redes: dict) -> Component:
    """La pieza para el circuito: parámetros tipados, `lib_id` y límites en `metadata`."""
    from academic_core.domain.circuits.circuits.schematic import param_de_texto
    from academic_core.domain.circuits.units import parse_quantity
    fallos = item.valida()
    if fallos:
        raise EntradaInvalida("; ".join(fallos))
    k = item.kind.upper()
    valor = parse_quantity(item.value_default) if item.value_default else None
    params = {c: param_de_texto(k, c, str(v)) for c, v in item.params_default.items()}
    md = {"lib_id": item.id, "procedencia": item.provenance}
    if item.limits:
        md["limits"] = dict(item.limits)
    if item.no_fisico:
        md["no_fisico"] = True
    return Component(ref, k, valor, dict(redes), params, md)


def avisos_de(item: LibItem) -> list[str]:
    """Lo que la UI debe decir al colocar la pieza (§7.3: aviso visible)."""
    out = []
    if item.no_fisico:
        out.append(f"{item.name}: modelo docente, no físico (valores de aula, no de una pieza real)")
    if item.aproximado:
        out.append(f"{item.name}: parámetros aproximados")
    if item.provenance == "modelo de fabricante":
        out.append(f"{item.name}: modelo de fabricante importado ({item.datasheet_ref}); el motor "
                   "solo simula su parte de continua")
    if item.provenance == "usuario":
        out.append(f"{item.name}: pieza definida por el usuario, sin verificar")
    return out


def _aula(id_, kind, name, cat, valor="", params=None, notas=""):
    return LibItem(id_, kind, name, cat, "modelo docente", valor, dict(params or {}),
                   notes=notas or "Pieza ideal o de aula con los valores por defecto del editor.",
                   tags=("aula",), licence="MIT (AcademicCore)", no_fisico=True)


_BJT = {"Is": "1e-14 A", "Bf": "100", "Br": "1", "Nf": "1", "Nr": "1", "Vt": "25.85 mV"}
_MOS = {"Kp": "0.0002", "Vto": "1 V", "Lambda": "0.02", "Phi": "0.6 V", "Gamma": "0.5"}

#: La única familia que trae el laboratorio de serie (§7.3: «Genéricos de aula»).
SERIE_AULA = ComponentLibrary("Genéricos de aula", [
    _aula("aula.R", "R", "Resistencia ideal", "Genéricos (ideales)", "1 kohm"),
    _aula("aula.C", "C", "Condensador ideal", "Genéricos (ideales)", "1 uF"),
    _aula("aula.L", "L", "Bobina ideal", "Genéricos (ideales)", "10 mH"),
    _aula("aula.V", "V", "Fuente de tensión ideal", "Genéricos (ideales)", "5 V"),
    _aula("aula.I", "I", "Fuente de corriente ideal", "Genéricos (ideales)", "1 mA"),
    _aula("aula.D", "D", "Diodo Shockley de aula", "Genéricos (ideales)", "",
          {"Is": "1e-14 A", "n": "1", "Vt": "25.85 mV"}),
    _aula("aula.Q.npn", "Q", "BJT NPN de aula", "Genéricos (ideales)", "",
          {"polarity": "NPN", **_BJT}, "Ebers-Moll sin Early ni capacidades."),
    _aula("aula.Q.pnp", "Q", "BJT PNP de aula", "Genéricos (ideales)", "",
          {"polarity": "PNP", **_BJT}, "Ebers-Moll sin Early ni capacidades."),
    _aula("aula.M.n", "M", "NMOS de aula", "Genéricos (ideales)", "",
          {"polarity": "NMOS", **_MOS}, "Shichman-Hodges nivel 1."),
    _aula("aula.M.p", "M", "PMOS de aula", "Genéricos (ideales)", "",
          {"polarity": "PMOS", **_MOS}, "Shichman-Hodges nivel 1."),
    _aula("aula.J.n", "J", "JFET canal N de aula", "Genéricos (ideales)", "",
          {"polarity": "NCHAN", "Idss": "0.01 A", "Vp": "3 V", "Lambda": "0.01"}),
    _aula("aula.O", "O", "Op-amp ideal (nulor)", "Genéricos (ideales)"),
    _aula("aula.T", "T", "Transformador ideal", "Genéricos (ideales)", "2"),
])


# -- §7.8: dispositivo fuera de límites tras el punto de trabajo -----------------------------
def fuera_de_limites(circuito, resultado) -> tuple:
    """Hallazgos «tras el OP»: cada pieza con `metadata["limits"]` contra el resultado DC.

    `resultado` es el del solver DC (`node_voltages`, `branch_currents`,
    `element_powers`). Por pieza: V = la mayor tensión entre dos de sus pines,
    I = la mayor corriente de rama o de terminal, P = la potencia absorbida.
    Un límite que **no se puede evaluar** (el resultado no trae esa magnitud
    para la pieza) no se da por cumplido: sale como aviso «no comprobado».
    """
    from academic_core.domain.circuits.circuits.editor import Hallazgo
    from academic_core.domain.circuits.units import parse_quantity
    v = {nv.node: nv.voltage.to_base() for nv in resultado.node_voltages}
    v.setdefault("0", 0)
    corrientes: dict[str, list] = {}
    for b in resultado.branch_currents:
        corrientes.setdefault(b.ref.split(":", 1)[0].upper(), []).append(abs(b.current.to_base()))
    potencias = {p.ref.upper(): p.power.to_base() for p in resultado.element_powers}
    out = []
    for c in sorted(circuito.components, key=lambda c: c.ref.upper()):
        lim = (c.metadata or {}).get("limits") or {}
        for clave, texto in lim.items():
            if clave not in LIMITES:
                continue
            tope = parse_quantity(str(texto)).to_base()
            if clave == "Vmax":
                nudos = [v.get(n) for n in c.pins.values()]
                medido = (None if any(x is None for x in nudos) or len(nudos) < 2
                          else max(abs(a - b) for a in nudos for b in nudos))
                unidad = "V"
            elif clave == "Imax":
                lista = corrientes.get(c.ref.upper())
                medido = max(lista) if lista else None
                unidad = "A"
            else:
                medido = potencias.get(c.ref.upper())
                unidad = "W"
            if medido is None:
                out.append(Hallazgo("DRC_LIMITE_NO_COMPROBADO", "aviso", c.ref,
                                    f"{clave} = {texto}: el resultado no trae esa magnitud para "
                                    "esta pieza; no se ha comprobado"))
            elif medido > tope:
                out.append(Hallazgo("DRC_FUERA_DE_LIMITES", "aviso", c.ref,
                                    f"{clave} = {texto} superado: {_fmt(medido)} {unidad} en el "
                                    "punto de trabajo"))
    return tuple(out)


def _fmt(x) -> str:
    return format(x.normalize(), "f") if abs(x.adjusted()) < 12 else format(x, "E")


__all__ = ["CATEGORIAS", "FORMATO", "LIMITES", "PROCEDENCIAS", "SERIE_AULA",
           "ComponentLibrary", "LibItem", "avisos_de", "componente_de", "fuera_de_limites"]
