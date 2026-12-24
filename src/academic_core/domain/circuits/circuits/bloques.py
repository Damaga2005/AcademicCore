# SPDX-License-Identifier: MIT
"""Bloques (CI-4 A1, §7.7): una hoja con interfaz de pines vista como símbolo.

Un **bloque** es una `SubSheet`: un circuito con nombre, una interfaz de pines
(nombre y lado) y sus notas. En el esquema de arriba aparece como una instancia
`X<n>` —una sola pieza cuyos pines son los de la hoja— y la hoja se reutiliza
tantas veces como haga falta. Este módulo define la hoja, valida la interfaz,
exporta la hoja como `.subckt` y **aplana** una jerarquía a un circuito plano
listo para el solver.

Aplanar conserva las referencias del circuito de arriba y da referencias frescas
a lo que trae cada bloque; las redes internas se prefijan con el camino del
bloque (`X1_n1`) salvo las de la interfaz, que se **funden** con la red del
padre que las alimenta. Todo son funciones puras: nada de estado global.
"""

from __future__ import annotations

from academic_core.errors import limite_superado

import json
import re
from dataclasses import dataclass

from academic_core.domain.circuits.circuit import (
    BLOCK, Circuit, Component, block_interface,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: Profundidad de anidamiento por defecto (§7.14).
LIMITE_PROFUNDIDAD = 16

_NOMBRE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
#: Los pines son libres (``0``, ``+``, ``in``): se les prohíbe el espacio y el
#: ``=``, que son sintaxis del netlist de bloques.
_PIN_RE = re.compile(r"^[^\s=]+$")
_LADOS = ("l", "r")


@dataclass
class SubSheet:
    """Una hoja reutilizable: su interfaz de pines y el circuito de dentro."""

    name: str
    pins: tuple[tuple[str, str], ...]     # ((pin, "l"|"r"), ...), en orden
    circuito: Circuit
    notas: str = ""

    def __post_init__(self):
        if not _NOMBRE_RE.match(self.name or ""):
            raise EntradaInvalida(f"nombre de bloque inválido: {self.name!r}")
        if not self.pins:
            raise EntradaInvalida(f"{self.name!r}: un bloque necesita pines")
        nombres = [n for n, _ in self.pins]
        if len(set(nombres)) != len(nombres):
            raise EntradaInvalida(f"{self.name!r}: pines repetidos")
        for n, lado in self.pins:
            if not _PIN_RE.match(n or ""):
                raise EntradaInvalida(f"{self.name}.{n}: nombre de pin inválido")
            if lado not in _LADOS:
                raise EntradaInvalida(
                    f"{self.name}.{n}: lado {lado!r} inválido (l|r)")
        # Un pin es un **puerto**: existe aunque dentro no quede nada colgado de
        # su red (p. ej. al borrar la última pieza de esa red al editar la hoja),
        # así que no se exige que el nombre esté en `circuito.nets`.

    @property
    def interfaz(self) -> tuple[str, ...]:
        """Los nombres de pin, en orden (también son los nombres de red internos)."""
        return tuple(n for n, _ in self.pins)

    # -- formato `circuits/1` ---------------------------------------------------------------
    def entrada(self) -> dict:
        """Forma JSON pura para `circuits/1`: interfaz + netlist de dentro."""
        return {"nombre": self.name,
                "pines": [[n, lado] for n, lado in self.pins],
                "netlist": self.circuito.to_storage(),
                "notas": self.notas}

    @classmethod
    def desde_entrada(cls, d) -> "SubSheet":
        if not isinstance(d, dict):
            raise EntradaInvalida("bloque mal formado: no es un objeto")
        nombre = str(d.get("nombre") or "")
        crudos = d.get("pines") or []
        if not isinstance(crudos, (list, tuple)):
            raise EntradaInvalida(f"{nombre!r}: pines mal formados")
        pins = []
        for item in crudos:
            if not (isinstance(item, (list, tuple)) and len(item) == 2):
                raise EntradaInvalida(f"{nombre!r}: pin de bloque mal formado")
            pins.append((str(item[0]), str(item[1])))
        netlist = d.get("netlist")
        if not isinstance(netlist, str) or not netlist.strip():
            raise EntradaInvalida(f"{nombre!r}: falta el netlist de la hoja")
        circuito = Circuit.from_storage(netlist, name=nombre or "bloque")
        return cls(name=nombre, pins=tuple(pins), circuito=circuito,
                   notas=str(d.get("notas") or ""))


def subckt_text(hoja: SubSheet) -> str:
    """La hoja como `.subckt` (interfaz + cuerpo), sin el `.end` de arriba."""
    cuerpo = hoja.circuito.to_storage()
    lineas = [ln for ln in cuerpo.splitlines()
              if not ln.startswith("* ") and ln.strip() != ".end"]
    cab = " ".join(hoja.interfaz)
    return "\n".join([f".subckt {hoja.name} {cab}", *lineas,
                      f".ends {hoja.name}"]) + "\n"


def aplanar(circuito: Circuit, biblioteca: dict[str, SubSheet], *,
            limite: int = LIMITE_PROFUNDIDAD) -> Circuit:
    """Circuito plano equivalente: cada bloque sustituido por su hoja.

    Las referencias de arriba se conservan; lo que entra por un bloque recibe
    referencias frescas y redes prefijadas (`X1_n1`) salvo los pines de la
    interfaz, que se funden con la red del padre. Errores explicados: hoja
    desconocida, ciclo y profundidad mayor que ``limite`` (§7.14).
    """
    if not isinstance(limite, int) or limite < 1:
        raise EntradaInvalida("el límite de profundidad debe ser un entero positivo")
    destino = Circuit(circuito.name)
    destino.notes = circuito.notes
    destino.parametros = dict(circuito.parametros)
    from academic_core.domain.circuits.circuits.parametros import entorno
    _aplana(destino, circuito, biblioteca, "", limite, 0, (), {}, set(),
            entorno(circuito.parametros))
    return destino


def _aplana(destino: Circuit, circuito: Circuit, biblioteca: dict,
            prefijo: str, limite: int, nivel: int, camino: tuple[str, ...],
            mapa_redes: dict[str, str], usado: set[str], env: dict) -> None:
    from academic_core.domain.circuits.circuits.parametros import (
        PARAMS_INSTANCIA, entorno_instancia, reevalua_componentes,
    )
    # §7.2 «Parámetros»: cada valor por expresión se evalúa con el entorno de
    # **esta** instancia (globales, defectos de la hoja y lo que dé la instancia)
    for c in reevalua_componentes(
            sorted(circuito.components, key=lambda c: c.ref.upper()), env):
        pines = {p: mapa_redes.get(n, n) for p, n in c.pins.items()}
        if c.type.upper() != BLOCK:
            if prefijo:
                ref = _ref_libre(c.type, usado)
            else:
                ref = c.ref.upper()
                usado.add(ref)
            destino.add(Component(ref, c.type, c.value, pines,
                                  dict(c.parameters), dict(c.metadata)))
            continue
        nombre = str((c.parameters or {}).get("sheet", "")).strip()
        hoja = biblioteca.get(nombre)
        if hoja is None:
            raise EntradaInvalida(
                f"{c.ref}: la hoja {nombre!r} no está en la biblioteca")
        if nombre in camino:
            raise EntradaInvalida(
                f"{c.ref}: ciclo de bloques: {' -> '.join((*camino, nombre))}")
        if nivel + 1 > limite:
            raise limite_superado(EntradaInvalida(
                f"{c.ref}: anidamiento mayor que el límite de profundidad "
                f"({limite}, §7.14)"))
        if set(hoja.interfaz) != set(pines):
            raise EntradaInvalida(
                f"{c.ref}: la interfaz no casa con la hoja {nombre!r}")
        sub = f"{prefijo}{c.ref.upper()}_"
        mapa = {nombre_pin: pines[nombre_pin] for nombre_pin in hoja.interfaz}
        for red in hoja.circuito.nets:
            # la tierra es global: no se prefija (antes X1_0 quedaba flotante)
            mapa.setdefault(red, red if red.upper() in ("0", "GND") else f"{sub}{red}")
        env_hoja = entorno_instancia(
            hoja, (c.parameters or {}).get(PARAMS_INSTANCIA) or {}, env, c.ref.upper())
        _aplana(destino, hoja.circuito, biblioteca, sub, limite, nivel + 1,
                (*camino, nombre), mapa, usado, env_hoja)


def biblioteca_a_json(biblioteca: dict[str, "SubSheet"]) -> str:
    """La biblioteca de hojas como JSON (lista de `SubSheet.entrada()`)."""
    hojas = [h.entrada() for h in sorted(biblioteca.values(), key=lambda h: h.name)]
    return json.dumps(hojas, ensure_ascii=False)


def biblioteca_de_json(texto: str) -> dict[str, "SubSheet"]:
    """Reconstruye la biblioteca guardada; un JSON vacío o nulo da ``{}``."""
    out: dict[str, SubSheet] = {}
    for entrada in json.loads(texto or "[]"):
        hoja = SubSheet.desde_entrada(entrada)
        out[hoja.name] = hoja
    return out


def _ref_libre(tipo: str, usado: set[str]) -> str:
    letra = (tipo or "?")[:1].upper()
    n = 1
    while f"{letra}{n}" in usado:
        n += 1
    usado.add(f"{letra}{n}")
    return f"{letra}{n}"


# ---------------------------------------------------------------------------
# Edición de la jerarquía (§7.7): crear un bloque desde la selección y salir
# ---------------------------------------------------------------------------
def redes_frontera(circuito: Circuit, refs) -> list[str]:
    """Redes que la selección comparte con el resto: los futuros pines.

    Una red interior solo toca piezas elegidas (queda dentro de la hoja); una
    red de frontera tiene al menos un pin dentro y otro fuera, así que hay que
    sacarla como pin para no cortar el circuito. Se devuelven ordenadas.
    """
    dentro = {r.upper() for r in refs}
    interior: set[str] = set()
    exterior: set[str] = set()
    for c in circuito.components:
        (interior if c.ref.upper() in dentro else exterior).update(c.pins.values())
    return sorted(interior & exterior)


def agrupa(circuito: Circuit, refs, nombre: str, pines=None, notas: str = ""
           ) -> tuple[Circuit, SubSheet]:
    """Mete la selección en una hoja nueva y deja un bloque `X<n>` en su lugar.

    Devuelve ``(circuito_de_arriba, hoja)``; el que llama guarda la hoja en la
    biblioteca. La interfaz son las **redes de frontera** (las que la selección
    comparte con el resto): si no hay ninguna, la selección está desconectada
    del circuito y un bloque sin pines no tendría sentido, así que se denuncia.

    ``pines`` permite fijar la interfaz a mano: una lista ``[(red, lado), …]``
    que debe cubrir exactamente la frontera (``lado`` es ``"l"`` o ``"r"``);
    sin ella, los lados salen de dónde asoma cada red (izquierda o derecha del
    centro de la selección) y, si no hay posiciones, se parten por la mitad.

    La hoja guarda sus piezas **en su propio marco**: el anclaje (el centro de
    la selección) pasa a ser su origen, así que el bloque se coloca en ese
    punto y ``desagrupa`` devuelve cada pieza justo a su sitio.
    """
    dentro = {r.upper() for r in refs}
    if not dentro:
        raise EntradaInvalida("nada elegido: no hay nada que agrupar")
    existentes = {c.ref.upper() for c in circuito.components}
    faltan = sorted(dentro - existentes)
    if faltan:
        raise EntradaInvalida(f"no existen en el circuito: {faltan}")
    frontera = redes_frontera(circuito, dentro)
    if not frontera:
        raise EntradaInvalida(
            "la selección no se conecta con el resto: no habría pines de interfaz")
    interfaz = _interfaz(circuito, dentro, frontera, pines)
    ancla = _centro_seleccion(circuito, dentro)
    hoja = SubSheet(nombre, tuple(interfaz),
                    _subcircuito(circuito, dentro, nombre, ancla, notas), notas)
    return _con_bloque(circuito, dentro, hoja, ancla), hoja


def desagrupa(circuito: Circuit, ref: str, hoja: SubSheet) -> Circuit:
    """Saca el contenido de un bloque de vuelta al circuito de arriba (§7.7).

    Es la inversa de ``agrupa`` (un nivel): las piezas de la hoja entran con
    referencias frescas; las redes de la interfaz se **funden** con la red del
    padre que alimentaba al bloque y las interiores se prefijan con su ref
    (``X1_n3``) para no chocar. Las posiciones de la hoja (en su marco) se
    llevan al del padre **rehaciendo la rotación y el reflejo** del bloque
    (también en cada pieza: su giro y su espejo se componen con los del bloque),
    así que deshacer un ``agrupa`` devuelve cada pieza a su sitio exacto.
    """
    comp = next((c for c in circuito.components if c.ref.upper() == ref.upper()),
                None)
    if comp is None:
        raise EntradaInvalida(f"no existe el bloque {ref}")
    if comp.type.upper() != BLOCK:
        raise EntradaInvalida(f"{comp.ref} no es un bloque")
    interfaz = {nombre_pin for nombre_pin, _lado in block_interface(comp)}
    if interfaz != set(hoja.interfaz):
        raise EntradaInvalida(
            f"{comp.ref}: la interfaz no casa con la hoja {hoja.name!r}")
    x0, y0 = _anclaje(comp)
    rot_b = int((comp.metadata or {}).get("rot", 0))
    mir_b = _espejo_de(comp)
    prefijo = f"{comp.ref.upper()}_"
    usados = {c.ref.upper() for c in circuito.components
              if c.ref.upper() != comp.ref.upper()}
    salida = Circuit(circuito.name)
    salida.notes = circuito.notes
    salida.parametros = dict(circuito.parametros)
    for c in hoja.circuito.components:
        mapa = {p: (comp.pins[n] if n in interfaz else f"{prefijo}{n}")
                for p, n in c.pins.items()}
        md = dict(c.metadata or {})
        if x0 is not None and isinstance(md.get("x"), int) and isinstance(md.get("y"), int):
            dx, dy = _rota(_refleja((md["x"], md["y"]), mir_b), rot_b)
            md["x"], md["y"] = x0 + dx, y0 + dy
            rot_e, mir_e = _compone(rot_b, mir_b,
                                    int(md.get("rot", 0)), _espejo_de(c))
            md["rot"] = rot_e
            if mir_e:
                md["mirror"] = mir_e
            else:
                md.pop("mirror", None)
        salida.add(Component(_ref_libre(c.type, usados), c.type, c.value, mapa,
                             dict(c.parameters), md))
    for c in circuito.components:
        if c.ref.upper() != comp.ref.upper():
            salida.add(c)
    return salida


def compara(a: SubSheet, b: SubSheet) -> tuple[str, ...]:
    """Diferencias entre dos versiones de una hoja, en lenguaje llano.

    No decide cuál es mejor: lista qué cambia (interfaz y netlist) en orden
    estable, para que la UI o el informe de práctica lo muestren tal cual. Un
    **renombrado** de referencia se reconoce cuando es inequívoco —la pieza que
    falta y la que aparece tienen la misma firma (tipo, valor, pines y
    parámetros) y son la única de su firma en cada lado— y se dice «renombrado»;
    si hay ambigüedad, se cuenta como baja y alta, que es lo honesto.
    """
    out: list[str] = []
    if a.name != b.name:
        out.append(f"nombre: {a.name!r} → {b.name!r}")
    ia, ib = dict(a.pins), dict(b.pins)
    for n in sorted(set(ia) | set(ib)):
        if n not in ib:
            out.append(f"pin quitado: {n} ({ia[n]})")
        elif n not in ia:
            out.append(f"pin añadido: {n} ({ib[n]})")
        elif ia[n] != ib[n]:
            out.append(f"pin movido: {n} ({ia[n]} → {ib[n]})")
    out.extend(_diferencias_componentes(a.circuito, b.circuito))
    if a.notas != b.notas:
        out.append("notas cambiadas")
    return tuple(out)


def compara_circuitos(a: Circuit, b: Circuit) -> tuple[str, ...]:
    """Diferencias entre dos circuitos (netlist y notas), en lenguaje llano.

    Es la parte «de dentro» de :func:`compara`, expuesta para versiones de un
    circuito que no es una hoja (versionado ligero de §7.12).
    """
    out = _diferencias_componentes(a, b)
    if a.notes != b.notes:
        out.append("notas cambiadas")
    return tuple(out)


def cambios_circuitos(a: Circuit, b: Circuit) -> tuple[tuple[str, str], ...]:
    """Lo mismo que :func:`compara_circuitos` con el valor de antes y el de después.

    ``(op, texto)`` con op ``+`` (nuevo), ``-`` (quitado) o ``~`` (cambiado).
    """
    ca = {c.ref.upper(): c for c in a.components}
    cb = {c.ref.upper(): c for c in b.components}
    renombrados = _casa_renombrados({r: ca[r] for r in ca if r not in cb},
                                    {r: cb[r] for r in cb if r not in ca})
    casados = {r for par in renombrados for r in par}
    out = [("~", f"{r} pasa a llamarse {s}") for r, s in renombrados]
    out += [("-", f"{r} {_valor(ca[r])}".strip()) for r in sorted(set(ca) - set(cb) - casados)]
    out += [("+", f"{r} {_valor(cb[r])}".strip()) for r in sorted(set(cb) - set(ca) - casados)]
    for r in sorted(set(ca) & set(cb)):
        x, y = ca[r], cb[r]
        if x.type.upper() != y.type.upper():
            out.append(("~", f"{r}: tipo {x.type} → {y.type}"))
        if _valor(x) != _valor(y):
            out.append(("~", f"{r}: {_valor(x) or 'sin valor'} → {_valor(y) or 'sin valor'}"))
        if x.pins != y.pins:
            out.append(("~", f"{r}: cambian sus conexiones"))
        antes, ahora = x.parameters or {}, y.parameters or {}
        for k in sorted(set(antes) | set(ahora)):
            if antes.get(k) != ahora.get(k):
                out.append(("~", f"{r}: {k} {antes.get(k, '—')} → {ahora.get(k, '—')}"))
    if a.notes != b.notes:
        out.append(("~", "notas"))
    return tuple(out)


def _valor(c: Component) -> str:
    return c.value.compact().replace("ohm", "Ω") if c.value is not None else ""


def _diferencias_componentes(a: Circuit, b: Circuit) -> list[str]:
    """Altas, bajas, renombrados y cambios de las piezas de dos circuitos."""
    out: list[str] = []
    ca = {c.ref.upper(): c for c in a.components}
    cb = {c.ref.upper(): c for c in b.components}
    quitados = {r: ca[r] for r in ca if r not in cb}
    anadidos = {r: cb[r] for r in cb if r not in ca}
    renombrados = _casa_renombrados(quitados, anadidos)
    casados_a = {r for r, _ in renombrados}
    casados_b = {s for _, s in renombrados}
    for r, s in renombrados:
        out.append(f"componente renombrado: {r} → {s}")
    for r in sorted(quitados):
        if r not in casados_a:
            out.append(f"componente quitado: {r}")
    for r in sorted(anadidos):
        if r not in casados_b:
            out.append(f"componente añadido: {r}")
    for r in sorted(set(ca) & set(cb)):
        if _firma(ca[r]) != _firma(cb[r]):
            out.append(f"componente cambiado: {r}")
    return out


def _casa_renombrados(quitados: dict, anadidos: dict) -> list[tuple[str, str]]:
    """Empareja una baja con un alta de firma idéntica si no hay duda."""
    por_firma_a: dict[tuple, list[str]] = {}
    por_firma_b: dict[tuple, list[str]] = {}
    for r, c in quitados.items():
        por_firma_a.setdefault(_firma(c), []).append(r)
    for r, c in anadidos.items():
        por_firma_b.setdefault(_firma(c), []).append(r)
    pares = []
    for firma, refs_a in por_firma_a.items():
        refs_b = por_firma_b.get(firma, [])
        if len(refs_a) == 1 and len(refs_b) == 1:
            pares.append((refs_a[0], refs_b[0]))
    return sorted(pares)


def _firma(c: Component) -> tuple:
    valor = c.value.compact() if c.value is not None else ""
    return (c.type.upper(), valor, tuple(sorted(c.pins.items())),
            json.dumps(c.parameters or {}, sort_keys=True, default=str))


def _anclaje(c: Component) -> tuple[int | None, int | None]:
    md = c.metadata or {}
    if isinstance(md.get("x"), int) and isinstance(md.get("y"), int):
        return md["x"], md["y"]
    return None, None


def _centro(c: Component) -> tuple[int, int] | None:
    x, y = _anclaje(c)
    return None if x is None else (x, y)


def _rota(punto: tuple[int, int], rot: int) -> tuple[int, int]:
    """Gira un punto (o un desplazamiento) de rejilla un múltiplo de 90°."""
    x, y = punto
    for _ in range((int(rot) // 90) % 4):
        x, y = -y, x
    return x, y


def _refleja(punto: tuple[int, int], mir: str) -> tuple[int, int]:
    """Refleja en el marco de la pieza ('h' izquierda-derecha, 'v' arriba-abajo)."""
    x, y = punto
    if mir == "h":
        x = -x
    elif mir == "v":
        y = -y
    return x, y


def _espejo_de(c: Component) -> str:
    m = str((c.metadata or {}).get("mirror", ""))
    return m if m in ("h", "v") else ""


def _compone(rot_b: int, mir_b: str, rot_i: int, mir_i: str) -> tuple[int, str]:
    """Giro y espejo equivalentes de meter la pieza ``i`` en el bloque ``b``.

    La transformación del bloque es ``R(rot_b)∘M(mir_b)``. Sin reflejo en el
    bloque los giros **suman** (``M`` es la identidad): ``R(rot_b+rot_i)∘M(mir_i)``.
    Con reflejo, un reflejo invierte el giro (``M·R = R⁻¹·M``) y queda
    ``R(rot_b−rot_i)∘(M(mir_b)·M(mir_i))``: dos espejos iguales se cancelan,
    «h» con «v» es media vuelta, y uno solo se conserva.
    """
    rot_b, rot_i = int(rot_b), int(rot_i)
    if not mir_b:
        return (rot_b + rot_i) % 360, mir_i
    rot = (rot_b - rot_i) % 360
    if not mir_i:
        return rot, mir_b
    if mir_i == mir_b:
        return rot, ""
    return (rot + 180) % 360, ""


def _subcircuito(circuito: Circuit, dentro: set[str], nombre: str,
                 ancla: tuple[int, int] = (0, 0), notas: str = "") -> Circuit:
    """La hoja: las piezas elegidas en su propio marco (el anclaje es el origen)."""
    out = Circuit(nombre)
    out.notes = notas
    # la hoja hereda los `.param` como valores por defecto: las expresiones
    # de sus piezas siguen evaluándose igual tras agrupar
    out.parametros = dict(circuito.parametros)
    for c in circuito.components:
        if c.ref.upper() in dentro:
            md = dict(c.metadata or {})
            if isinstance(md.get("x"), int) and isinstance(md.get("y"), int):
                md["x"] -= ancla[0]
                md["y"] -= ancla[1]
            out.add(Component(c.ref.upper(), c.type, c.value, dict(c.pins),
                              dict(c.parameters), md))
    return out


def _centro_seleccion(circuito: Circuit, dentro: set[str]) -> tuple[int, int]:
    puntos = [p for p in (_centro(c) for c in circuito.components
                          if c.ref.upper() in dentro) if p is not None]
    if not puntos:
        return 0, 0
    return (round(sum(p[0] for p in puntos) / len(puntos)),
            round(sum(p[1] for p in puntos) / len(puntos)))


def _con_bloque(circuito: Circuit, dentro: set[str], hoja: SubSheet,
                ancla: tuple[int, int]) -> Circuit:
    """El circuito de arriba sin la selección, con la instancia del bloque."""
    usados = {c.ref.upper() for c in circuito.components}
    ref = _ref_libre(BLOCK, usados)
    out = Circuit(circuito.name)
    out.notes = circuito.notes
    out.parametros = dict(circuito.parametros)
    for c in circuito.components:
        if c.ref.upper() not in dentro:
            out.add(c)
    x, y = ancla
    out.add(Component(ref, BLOCK, None, {n: n for n, _lado in hoja.pins},
                      {"sheet": hoja.name,
                       "pins": [[n, lado] for n, lado in hoja.pins]},
                      {"x": x, "y": y, "rot": 0}))
    return out


def _interfaz(circuito: Circuit, dentro: set[str], frontera: list[str],
              pines) -> list[tuple[str, str]]:
    if pines is None:
        return _interfaz_geometrica(circuito, dentro, frontera)
    out = [(str(n).strip(), str(l).strip().lower()) for n, l in pines]
    nombres = {n for n, _ in out}
    sobra = sorted(nombres - set(frontera))
    if sobra:
        raise EntradaInvalida(
            f"pines que no son frontera: {sobra} (frontera: {frontera})")
    falta = sorted(set(frontera) - nombres)
    if falta:
        raise EntradaInvalida(f"faltan pines de frontera: {falta}")
    return out


# ---------------------------------------------------------------------------
# Catálogo de la biblioteca (§7.7): listar, renombrar y borrar hojas
# ---------------------------------------------------------------------------
def catalogo(biblioteca: dict[str, "SubSheet"]) -> list[dict]:
    """Las hojas de la biblioteca como filas de catálogo: nombre y nº de pines."""
    return [{"nombre": h.name, "pines": len(h.pins)}
            for h in sorted(biblioteca.values(), key=lambda h: h.name)]


def usan_hoja(biblioteca: dict[str, "SubSheet"], nombre: str,
              circuito: Circuit | None = None) -> list[tuple[str, str]]:
    """Quién usa la hoja ``nombre``, como ``(ámbito, ref)`` ordenado.

    ``ámbito`` es ``""`` para una instancia del circuito de arriba o el nombre
    de la hoja que la contiene (una hoja puede usar a otra, así que se recorre
    la biblioteca entera). Sirve para negarse a borrar una hoja aún en uso y
    para enseñar el detalle en el catálogo.
    """
    out: list[tuple[str, str]] = []
    if circuito is not None:
        for c in circuito.components:
            if _hoja_de(c) == nombre:
                out.append(("", c.ref.upper()))
    for h in biblioteca.values():
        for c in h.circuito.components:
            if _hoja_de(c) == nombre:
                out.append((h.name, c.ref.upper()))
    return sorted(out)


def renombra_hoja(biblioteca: dict[str, "SubSheet"], viejo: str,
                  nuevo: str) -> dict[str, "SubSheet"]:
    """Renombra una hoja y reescribe los usos que **las hojas** hacen de ella.

    Devuelve una biblioteca nueva. El nombre debe ser válido y estar libre
    (salvo que sea el mismo). Los bloques de dentro de cualquier hoja que
    apuntaban a ``viejo`` pasan a apuntar a ``nuevo``; los del circuito de
    arriba los arregla :func:`renombra_hoja_en_circuito`.
    """
    nuevo = str(nuevo).strip()
    if viejo not in biblioteca:
        raise EntradaInvalida(f"no existe la hoja {viejo!r}")
    if not _NOMBRE_RE.match(nuevo or ""):
        raise EntradaInvalida(f"nombre de hoja inválido: {nuevo!r}")
    if nuevo != viejo and nuevo in biblioteca:
        raise EntradaInvalida(f"ya existe una hoja {nuevo!r}")
    if nuevo == viejo:
        return dict(biblioteca)
    out: dict[str, SubSheet] = {}
    for h in biblioteca.values():
        circuito = _con_hoja_renombrada(h.circuito, viejo, nuevo)
        nombre = nuevo if h.name == viejo else h.name
        if nombre != h.name:
            circuito.name = nombre
        out[nombre] = SubSheet(nombre, h.pins, circuito, h.notas)
    return out


def renombra_hoja_en_circuito(circuito: Circuit, viejo: str,
                              nuevo: str) -> Circuit:
    """El circuito de arriba con sus bloques que apuntaban a ``viejo`` a ``nuevo``."""
    return _con_hoja_renombrada(circuito, viejo, str(nuevo).strip())


def borra_hoja(biblioteca: dict[str, "SubSheet"], nombre: str,
               circuito: Circuit | None = None) -> dict[str, "SubSheet"]:
    """Quita una hoja de la biblioteca; se niega si aún la usa alguien.

    Una hoja en uso (por el circuito de arriba o por otra hoja) no se borra
    —dejaría una instancia apuntando al vacío—: se dice quién la usa. Las que
    no usa nadie se van sin más.
    """
    if nombre not in biblioteca:
        raise EntradaInvalida(f"no existe la hoja {nombre!r}")
    usos = usan_hoja(biblioteca, nombre, circuito)
    if usos:
        quien = ", ".join(_donde(amb, ref) for amb, ref in usos)
        raise EntradaInvalida(
            f"la hoja {nombre!r} está en uso ({quien}); despíntala antes de borrarla")
    out = dict(biblioteca)
    del out[nombre]
    return out


def _con_hoja_renombrada(circuito: Circuit, viejo: str, nuevo: str) -> Circuit:
    """Copia del circuito con los bloques que usaban ``viejo`` apuntando a ``nuevo``."""
    out = Circuit(circuito.name)
    out.notes = circuito.notes
    out.parametros = dict(circuito.parametros)
    for c in circuito.components:
        if c.type.upper() == BLOCK and _hoja_de(c) == viejo:
            params = dict(c.parameters or {})
            params["sheet"] = nuevo
            out.add(Component(c.ref, c.type, c.value, dict(c.pins), params,
                              dict(c.metadata or {})))
        else:
            out.add(c)
    return out


def _hoja_de(c: Component) -> str:
    """La hoja que instancia un bloque (``""`` si no es un bloque)."""
    if c.type.upper() != BLOCK:
        return ""
    return str((c.parameters or {}).get("sheet", "")).strip()


def _donde(ambito: str, ref: str) -> str:
    return ref if not ambito else f"{ref} en {ambito}"


def _interfaz_geometrica(circuito: Circuit, dentro: set[str],
                         frontera: list[str]) -> list[tuple[str, str]]:
    """Sitúa cada pin al lado por el que asoma su red; sin geometría, a medias."""
    cx = _centro_seleccion(circuito, dentro)[0]
    lado: dict[str, str] = {}
    sin_geometria: list[str] = []
    for n in frontera:
        xs = [_centro(c)[0] for c in circuito.components
              if c.ref.upper() not in dentro and n in c.pins.values()
              and _centro(c) is not None]
        if xs:
            lado[n] = "l" if (sum(xs) / len(xs)) < cx else "r"
        else:
            sin_geometria.append(n)
    mitad = (len(sin_geometria) + 1) // 2
    for i, n in enumerate(sin_geometria):
        lado[n] = "l" if i < mitad else "r"
    izq = sorted(n for n in frontera if lado[n] == "l")
    der = sorted(n for n in frontera if lado[n] == "r")
    return [(n, "l") for n in izq] + [(n, "r") for n in der]


__all__ = ["SubSheet", "LIMITE_PROFUNDIDAD", "subckt_text", "aplanar",
           "redes_frontera", "agrupa", "desagrupa", "compara",
           "compara_circuitos", "biblioteca_a_json", "biblioteca_de_json",
           "catalogo", "usan_hoja", "renombra_hoja", "renombra_hoja_en_circuito",
           "borra_hoja"]
