# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Ayudas» y §7.11: paleta de órdenes, búsqueda y árbol.

Funciones puras sobre el `Circuit` canónico; la UI solo las llama.

* `orden_paleta(texto)`: lo que se escribe en la paleta `/` (`r`, `c`, `l`,
  `d`, `q`, `m`, `a`, `v`, `i`, `gnd`, `net`, `port` de §7.11, más los
  nombres en castellano de la biblioteca) → qué hacer.
* `sugerencias(prefijo)`: el autocompletado de esa paleta.
* `busca(circuito, texto)`: piezas por referencia, tipo, red o **valor**
  (`4k7` encuentra la resistencia de 4,7 kΩ aunque esté escrita `4700 ohm`:
  se compara la magnitud, no el texto).
* `arbol(circuito, biblioteca)`: la jerarquía de hojas como líneas sangradas.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.editor import BIBLIO

#: atajos de §7.11 → (acción, argumento)
_ATAJOS = {
    "r": ("colocar", "R"), "c": ("colocar", "C"), "l": ("colocar", "L"),
    "d": ("colocar", "D"), "q": ("colocar", "Q"), "m": ("colocar", "M"),
    "j": ("colocar", "J"), "a": ("colocar", "O"), "o": ("colocar", "O"),
    "v": ("colocar", "V"), "i": ("colocar", "I"), "e": ("colocar", "E"),
    "g": ("colocar", "G"), "h": ("colocar", "H"), "f": ("colocar", "F"),
    "t": ("colocar", "T"),
    "gnd": ("herramienta", "ground"), "tierra": ("herramienta", "ground"),
    "w": ("herramienta", "wire"), "cable": ("herramienta", "wire"),
    "net": ("etiqueta", ""), "red": ("etiqueta", ""),
    "port": ("no_disponible", ("el laboratorio no tiene elemento «puerto»: el puerto "
                               "de Thévenin o de dos puertos se elige en «Thévenin/Norton…»")),
}


def _sin_tildes(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", s)
                   if unicodedata.category(ch) != "Mn").lower().strip()


def _entradas() -> dict[str, tuple[str, str]]:
    out = dict(_ATAJOS)
    for tipo, ficha in BIBLIO.items():
        out.setdefault(_sin_tildes(ficha.nombre), ("colocar", tipo))
    return out


def orden_paleta(texto: str) -> tuple[str, str] | None:
    """Lo que hace la paleta con `texto` (o `None` si no es nada conocido).

    Acciones: `colocar` (tipo), `herramienta` (`wire`/`ground`),
    `etiqueta` (nombrar una red) y `no_disponible` (con el motivo).
    """
    t = _sin_tildes(texto)
    if not t:
        return None
    entradas = _entradas()
    if t in entradas:
        return entradas[t]
    candidatas = [k for k in entradas if k.startswith(t) and len(t) >= 3]
    acciones = {entradas[k] for k in candidatas}
    return acciones.pop() if len(acciones) == 1 else None


def sugerencias(prefijo: str, maximo: int = 10) -> list[str]:
    """Autocompletado de la paleta: las entradas que empiezan por `prefijo`."""
    t = _sin_tildes(prefijo)
    claves = sorted(_entradas(), key=lambda k: (len(k), k))
    return [k for k in claves if k.startswith(t)][:maximo]


@dataclass(frozen=True)
class Coincidencia:
    ref: str
    por: str          # "referencia" | "tipo" | "red" | "valor"
    detalle: str


def _valor_buscado(texto: str):
    """El texto como número en unidades base (`4k7` → 4700), o `None`.

    Se prueba con cada unidad del laboratorio; vale el primer lector que lo
    acepte. Se compara solo el número (no la dimensión): `4k7` encuentra
    tanto 4,7 kΩ como 4,7 kV, que es lo que se espera de una búsqueda.
    """
    from academic_core.domain.circuits.circuits.contrato import (
        EntradaInvalida,
        magnitud,
    )
    for unidad in ("ohm", "F", "H", "V", "A", "S", "1"):
        try:
            return magnitud(texto, unidad, "búsqueda").to_base()
        except (EntradaInvalida, ValueError, ArithmeticError):
            continue
    return None


def busca(circuito: Circuit, texto: str) -> list[Coincidencia]:
    """Piezas que casan con `texto`, en orden de referencia."""
    t = (texto or "").strip()
    if not t:
        return []
    tl = _sin_tildes(t)
    valor = _valor_buscado(t)
    out: list[Coincidencia] = []
    for c in sorted(circuito.components, key=lambda x: x.ref.upper()):
        tipo = c.type.upper()
        nombre = BIBLIO[tipo].nombre if tipo in BIBLIO else tipo
        if c.ref.upper() == t.upper() or c.ref.upper().startswith(t.upper()) and len(t) >= 2:
            out.append(Coincidencia(c.ref, "referencia", c.ref))
        elif tl == tipo.lower() or (len(tl) >= 3 and tl in _sin_tildes(nombre)):
            out.append(Coincidencia(c.ref, "tipo", nombre))
        elif any(tl == _sin_tildes(n) for n in c.pins.values()):
            red = next(n for n in c.pins.values() if _sin_tildes(n) == tl)
            out.append(Coincidencia(c.ref, "red", red))
        elif valor is not None and c.value is not None and \
                c.value.to_base() == Decimal(valor):
            out.append(Coincidencia(c.ref, "valor", c.value.format()))
    return out


def arbol(circuito: Circuit, biblioteca: dict | None = None, limite: int = 16) -> list[str]:
    """La jerarquía como líneas sangradas: piezas y, dentro de cada bloque, su hoja."""
    biblioteca = biblioteca or {}
    lineas: list[str] = [f"{circuito.name or 'circuito'} ({len(circuito.components)} piezas)"]

    def baja(c: Circuit, nivel: int, pila: tuple) -> None:
        for comp in sorted(c.components, key=lambda x: x.ref.upper()):
            sangria = "  " * nivel
            if comp.type.upper() == "X":
                hoja = str((comp.parameters or {}).get("sheet", ""))
                lineas.append(f"{sangria}├ {comp.ref} → bloque «{hoja}»")
                if hoja in pila:
                    lineas.append(f"{sangria}  ✘ ciclo: {' → '.join(pila + (hoja,))}")
                    continue
                if nivel >= limite:
                    lineas.append(f"{sangria}  … más de {limite} niveles")
                    continue
                sub = biblioteca.get(hoja)
                if sub is None:
                    lineas.append(f"{sangria}  ✘ hoja «{hoja}» no está en la biblioteca")
                    continue
                interior = getattr(sub, "circuito", sub)
                baja(interior, nivel + 1, pila + (hoja,))
            else:
                valor = comp.value.format() if comp.value is not None else ""
                redes = " – ".join(comp.pins.values())
                lineas.append(f"{sangria}├ {comp.ref} {valor} ({redes})".replace("  (", " ("))

    baja(circuito, 1, ())
    return lineas


# ---------------------------------------------------------------------------------------
# CI-16 A2, A3 y A5: el lienzo con el teclado y con un lector de pantalla
# ---------------------------------------------------------------------------------------
#: nombre que se lee de cada tipo (A5)
NOMBRE_TIPO = {
    "R": "Resistencia", "C": "Condensador", "L": "Bobina",
    "V": "Fuente de tensión", "I": "Fuente de corriente",
    "E": "Fuente de tensión controlada por tensión",
    "G": "Fuente de corriente controlada por tensión",
    "H": "Fuente de tensión controlada por corriente",
    "F": "Fuente de corriente controlada por corriente",
    "D": "Diodo", "Q": "Transistor BJT", "M": "Transistor MOSFET", "J": "Transistor JFET",
    "O": "Amplificador operacional", "T": "Transformador", "Z": "Línea de transmisión",
    "X": "Bloque",
}

#: nombre que se lee de cada pin (A5) y alias que acepta el cableado por teclado (A3)
NOMBRE_PIN = {
    "V": {"+": "positivo", "-": "negativo"}, "I": {"+": "positivo", "-": "negativo"},
    "E": {"+": "positivo", "-": "negativo"}, "G": {"+": "positivo", "-": "negativo"},
    "H": {"+": "positivo", "-": "negativo"}, "F": {"+": "positivo", "-": "negativo"},
    "D": {"A": "ánodo", "K": "cátodo"},
    "Q": {"C": "colector", "B": "base", "E": "emisor"},
    "M": {"D": "drenador", "G": "puerta", "S": "surtidor", "B": "sustrato"},
    "J": {"D": "drenador", "G": "puerta", "S": "surtidor"},
    "O": {"+": "entrada no inversora", "-": "entrada inversora", "o": "salida"},
    "T": {"1": "primario positivo", "2": "primario negativo",
          "3": "secundario positivo", "4": "secundario negativo"},
    "Z": {"1": "puerto 1 positivo", "2": "puerto 1 negativo",
          "3": "puerto 2 positivo", "4": "puerto 2 negativo"},
}

#: §17.8 (CI-16 B2): los otros nombres de los pines de MOS y JFET que se admiten al cablear
#: (`glosario.TERMINOS_DOBLES`). El pin S se lee «surtidor», como dice el glosario (CI-16 B1);
#: «fuente», que se leía antes y choca con la fuente de tensión, se sigue admitiendo al cablear
_FET_DOBLE = {"D": ("drain",), "G": ("gate",), "S": ("source", "fuente")}
ALIAS_PIN_DOBLE = {"M": _FET_DOBLE, "J": _FET_DOBLE}


def nombre_red(red: str) -> str:
    """La red tal como se lee: el nodo de referencia ``0`` es «GND»."""
    return "GND" if str(red) == "0" else str(red)


def describe_componente(comp) -> str:
    """Nombre y descripción para un lector de pantalla (§17.7, CI-16 A5).

    Dos terminales sin polaridad: «Resistencia R2, 4,7 kΩ, entre N2 y GND».
    Con polaridad o más terminales, cada pin con su nombre:
    «Transistor BJT Q1, colector en VCC, base en N1, emisor en GND».
    El valor sale de `prefijos_si.valor_ingenieria`, lo mismo que se dibuja.
    """
    from academic_core.domain.circuits.circuits.prefijos_si import valor_ingenieria
    tipo = comp.type.upper()
    partes = [f"{NOMBRE_TIPO.get(tipo, 'Componente')} {comp.ref}"]
    params = comp.parameters or {}
    if tipo == "X" and params.get("sheet"):
        partes[0] += f" (hoja «{params['sheet']}»)"
    if comp.value is not None:
        partes.append(valor_ingenieria(comp.value))
    elif params.get("model"):
        partes.append(f"modelo {params['model']}")
    pines = list(comp.pins.items())
    nombres = NOMBRE_PIN.get(tipo, {})
    if len(pines) == 2 and not nombres:
        partes.append(f"entre {nombre_red(pines[0][1])} y {nombre_red(pines[1][1])}")
    else:
        partes.extend(f"{nombres.get(pin, 'pin ' + pin)} en {nombre_red(red)}"
                      for pin, red in pines)
    return ", ".join(partes)


#: más piezas que esto y la descripción del esquema (A6) se queda en el resumen: leer miles de
#: piezas de corrido no sirve a nadie; la lista entera está en la vista «Netlist»
MAX_DESCRIPCION_PIEZAS = 60


def _nombre_pin_leido(comp, pin: str) -> str:
    nombres = NOMBRE_PIN.get(comp.type.upper(), {})
    if pin in nombres:
        return f"{comp.ref} {nombres[pin]}"
    return f"{comp.ref}.{pin}"


def describe_esquema(circuito: Circuit, maximo: int = MAX_DESCRIPCION_PIEZAS) -> str:
    """Descripción textual del esquema para un lector de pantalla (§17.7, CI-16 A6).

    Tres partes, en frases:

    1. resumen: cuántos componentes y nodos, y qué nodos (GND primero);
    2. componentes, en el orden de Tab del lienzo (`orden_topologico`), cada uno con
       `describe_componente`;
    3. conexiones: por cada nodo, qué pines llegan a él («out: R1 2, R2 1»); un nodo al que
       solo llega un pin se dice («solo R3 2: conexión suelta»).

    Con más de `maximo` componentes solo da el resumen y remite a la vista «Netlist». Un
    esquema vacío lo dice. No inventa nada que no esté en el circuito.
    """
    comps = list(circuito.components)
    if not comps:
        return "Esquema vacío: no tiene componentes."
    por_red: dict[str, list[str]] = {}
    por_ref = {c.ref: c for c in comps}
    for ref in orden_topologico(circuito):
        c = por_ref[ref]
        for pin, red in c.pins.items():
            por_red.setdefault(str(red), []).append(_nombre_pin_leido(c, pin))
    redes = sorted(por_red, key=lambda r: (r != "0", _clave_natural(r)))
    n_c, n_r = len(comps), len(redes)
    resumen = (f"Esquema con {n_c} componente{'s' if n_c != 1 else ''} y {n_r} "
               f"nodo{'s' if n_r != 1 else ''}: " + ", ".join(nombre_red(r) for r in redes) + ".")
    if n_c > maximo:
        return (resumen + f" Son más de {maximo} componentes: la lista completa está en la "
                "vista «Netlist».")
    partes = [resumen, "Componentes: " + "; ".join(
        describe_componente(por_ref[r]) for r in orden_topologico(circuito)) + "."]
    conexiones = []
    for r in redes:
        pines = por_red[r]
        if len(pines) == 1:
            conexiones.append(f"{nombre_red(r)}: solo {pines[0]} (conexión suelta)")
        else:
            conexiones.append(f"{nombre_red(r)}: " + ", ".join(pines))
    partes.append("Conexiones: " + "; ".join(conexiones) + ".")
    return " ".join(partes)


def _clave_natural(ref: str):
    import re
    m = re.match(r"([A-Za-z]+)(\d*)(.*)", ref)
    if not m:
        return (ref.upper(), 0, "")
    return (m.group(1).upper(), int(m.group(2) or 0), m.group(3).upper())


def orden_topologico(circuito: Circuit) -> list[str]:
    """El orden de Tab en el lienzo (CI-16 A2): recorrido en anchura por las redes.

    Empieza en la red de referencia ``0`` (o, si no hay, en la primera red por nombre)
    y visita las piezas en el orden en que se llega a ellas por sus redes; entre piezas
    a la misma distancia, por referencia natural (R2 antes que R10). Las piezas que no
    se alcanzan (otro trozo del circuito) siguen, empezando cada trozo por su pieza de
    menor referencia. Cada referencia sale una vez.
    """
    comps = sorted(circuito.components, key=lambda c: _clave_natural(c.ref))
    por_red: dict[str, list] = {}
    for c in comps:
        for red in dict.fromkeys(c.pins.values()):
            por_red.setdefault(red, []).append(c)
    vistos: set[str] = set()
    orden: list[str] = []

    def recorre(redes_inicio):
        cola, redes_vistas = list(redes_inicio), set(redes_inicio)
        while cola:
            red = cola.pop(0)
            for c in por_red.get(red, ()):
                if c.ref.upper() in vistos:
                    continue
                vistos.add(c.ref.upper())
                orden.append(c.ref)
                for otra in c.pins.values():
                    if otra not in redes_vistas:
                        redes_vistas.add(otra)
                        cola.append(otra)

    if "0" in por_red:
        recorre(["0"])
    elif por_red:
        recorre([min(por_red)])
    for c in comps:
        if c.ref.upper() not in vistos:
            if c.pins:
                recorre(list(dict.fromkeys(c.pins.values())))
            if c.ref.upper() not in vistos:          # pieza sin pines (no debería)
                vistos.add(c.ref.upper())
                orden.append(c.ref)
    return orden


def _pin_por_nombre(circuito: Circuit, texto: str):
    """«R1.2», «q1.base», «U1.salida» → (ref tal como está, pin). Error claro si no."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    if "." not in texto:
        raise EntradaInvalida(f"«{texto}»: escribe pieza.pin, por ejemplo R1.2 o Q1.base")
    ref, pin = texto.rsplit(".", 1)
    comp = next((c for c in circuito.components if c.ref.upper() == ref.strip().upper()), None)
    if comp is None:
        raise EntradaInvalida(f"no hay ninguna pieza «{ref.strip()}» en el esquema")
    pin_t = pin.strip()
    pines = list(comp.pins)
    if pin_t in pines:
        return comp.ref, pin_t
    for p in pines:
        if p.upper() == pin_t.upper():
            return comp.ref, p
    alias = {_sin_tildes(n): p for p, n in NOMBRE_PIN.get(comp.type.upper(), {}).items()}
    for p, nombres in ALIAS_PIN_DOBLE.get(comp.type.upper(), {}).items():
        alias.update({_sin_tildes(n): p for n in nombres})
    if _sin_tildes(pin_t) in alias:
        return comp.ref, alias[_sin_tildes(pin_t)]
    leidos = NOMBRE_PIN.get(comp.type.upper(), {})
    nombres = ", ".join(f"{p} ({leidos[p]})" if p in leidos else p for p in pines)
    raise EntradaInvalida(f"{comp.ref} no tiene el pin «{pin_t}»; sus pines: {nombres}")


def orden_conexion(circuito: Circuit, texto: str):
    """Cableado por teclado (CI-16 A3), desde la paleta de órdenes.

    * «conectar R1.2 R2.1» (también «cable R1.2 a R2.1», «unir R1.2 con R2.1»)
      → ``("conectar", (ref, pin), (ref, pin))``;
    * «tierra R2.2» (o «gnd R2.2») → ``("tierra", (ref, pin))``.

    Devuelve `None` si el texto no es una orden de cableado (lo trata la paleta normal)
    y lanza `EntradaInvalida` con el motivo si lo es pero la pieza o el pin no existen.
    """
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    palabras = [w for w in texto.replace(",", " ").split() if w]
    if not palabras:
        return None
    verbo = _sin_tildes(palabras[0])
    resto = [w for w in palabras[1:] if _sin_tildes(w) not in ("a", "con", "y", "hasta")]
    if verbo in ("conectar", "conecta", "cable", "unir", "une") and resto:
        if len(resto) != 2:
            raise EntradaInvalida("conectar: escribe dos pines, por ejemplo «conectar R1.2 R2.1»")
        a, b = _pin_por_nombre(circuito, resto[0]), _pin_por_nombre(circuito, resto[1])
        if a == b:
            raise EntradaInvalida("conectar: los dos extremos son el mismo pin")
        return ("conectar", a, b)
    if verbo in ("tierra", "gnd") and resto:
        if len(resto) != 1:
            raise EntradaInvalida("tierra: escribe un pin, por ejemplo «tierra R2.2»")
        return ("tierra", _pin_por_nombre(circuito, resto[0]))
    return None


__all__ = ["MAX_DESCRIPCION_PIEZAS", "NOMBRE_PIN", "NOMBRE_TIPO", "Coincidencia", "arbol", "busca",
           "describe_componente", "describe_esquema",
           "nombre_red", "orden_conexion", "orden_paleta", "orden_topologico", "sugerencias"]
