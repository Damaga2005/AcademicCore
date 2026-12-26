# SPDX-License-Identifier: MIT
"""Ola 46 (§18.2, «KiCad `.kicad_sch` — importar (opcional, después)», D12):
importar un esquema de KiCad (6/7, formato S-expresión) como ``Circuit``.

Importar **nunca ejecuta nada**: se lee el texto (§19). Lo que se lee:

* **Hojas** (2026-11-27): con ``hojas=`` (texto de cada ``Sheetfile``) se recorre la
  jerarquía: el pin de hoja se une a la etiqueta jerárquica de igual texto de **esa
  instancia**; las etiquetas locales valen dentro de su instancia (red «/Hoja/texto»);
  las globales y la alimentación, en todo el esquema; la referencia de cada símbolo es
  la de la ruta de su instancia (un fichero usado en dos hojas da dos juegos de piezas).
  Contrastado con ``kicad-cli`` 7.0.11 (``tests/test_circuits_ci15_kicad_jerarquico.py``).
  Sin ``hojas=``, un esquema con hojas falla cerrado. Un pin de hoja que es **bus**
  (``D[0..3]``, ``{A B}``, ``USB{DP DM}``) une miembro a miembro (``miembros_bus``); los
  ``bus``/``bus_entry`` de una hoja no unen nada por sí mismos (solo las etiquetas),
  como en KiCad. KiCad 6 (``symbol_instances``) y hojas anidadas, también.
* **Alimentación** (regla medida con ``kicad-cli`` 7.0.11): red global solo un pin
  ``power_in`` de un símbolo ``(power)`` o un pin ``power_in`` oculto de cualquier
  símbolo, con el **nombre del pin** (no el valor); ver ``_pines_globales``.
* **Símbolos** (``symbol`` con ``lib_id``) de cada hoja: resistencias,
  condensadores, bobinas, diodos (también LED), BJT, MOSFET y fuentes de tensión
  y corriente. El tipo sale de la referencia (``R``, ``C``, ``L``, ``D``, ``Q``,
  ``M``, ``V``, ``I``) y, para ``Q``, del nombre del símbolo (``Q_NPN…``,
  ``Q_PNP…``, ``Q_NMOS…``, ``Q_PMOS…``). Los pines se emparejan por **número**
  (R, C, L, fuentes) o por **nombre** del pin de la biblioteca (D: ``A``/``K``;
  BJT: ``B``/``C``/``E``; MOSFET: ``G``/``D``/``S`` y ``B`` si lo hay; sin
  ``B``, el sustrato va a la fuente, declarado).
* La posición de cada pin: la de la biblioteca **embebida** en el fichero
  (``lib_symbols``) con la ``Y`` invertida, girada ``angle`` grados en sentido
  antihorario en pantalla y luego reflejada (``mirror x``: ``y → −y``;
  ``mirror y``: ``x → −x``). Esta convención se fijó con ``kicad-cli`` 7.0.11
  colocando un pin asimétrico en las 12 orientaciones.
* **Conexiones**, con las reglas que aplica ``kicad-cli`` 7.0.11 al leer el
  fichero (comprobadas con él, ``tests/test_circuits_ci7_ola46_kicad.py``): se
  unen los puntos que **coinciden** (a 10⁻⁴ mm): extremos de cable (``wire``),
  pines de las piezas y de los símbolos de alimentación (``power:…``, una
  patilla; el nombre de su pin es el de la red, ver «Alimentación»). Una **etiqueta** (local, global o
  jerárquica) se une al cable sobre el que esté, en cualquier punto. Un pin o un
  extremo de cable en el **interior** de otro cable **no** se unen a él, y una
  ``junction`` sola no une dos cables que no estén partidos en ella (el editor
  de KiCad parte los cables al guardar, así que en un fichero suyo coinciden).
  Etiquetas con el mismo texto (exacto) son la misma red. Un símbolo de
  ``power:…``, marcado ``(power)`` en ``lib_symbols`` (p. ej. ``interf_u:GND``
  con referencia ``#019``) o con referencia ``#PWR``/``#FLG`` no es una pieza.
* **Referencia**: la de ``instances`` para la ruta de la hoja raíz
  (``/<uuid del fichero>``; KiCad 6: ``symbol_instances``); si no hay, la
  ``property "Reference"``. Un fichero usado en varios proyectos trae una por
  proyecto y la propiedad puede ser la de otro.
* **Nombres de red**: una sola tierra es el ``0``: ``GND`` (o ``0``) si está; si
  no, la primera en orden alfabético de ``GNDA``/``GNDD``/``GNDPWR``/``Earth``…
  Las demás tierras de nombre distinto son **otras redes** (KiCad no las une),
  con aviso. Si no, el de la alimentación, el de la etiqueta global o el de la
  local (el menor en orden alfabético si hay varios); una red sin nombre se
  llama ``N1``, ``N2``… (comprobado también con ``kicad-cli`` 10.0.8).

**Falla cerrado**: un símbolo que no se sabe traducir, una hoja jerárquica, un
símbolo de varias unidades o un valor que no se entiende hacen que la
importación **no** devuelva circuito (``EntradaInvalida`` con la lista), salvo
con ``parcial=True``, que los deja fuera y lo dice en ``avisos``.

Los diodos, BJT y MOSFET de KiCad son un nombre de pieza, no un modelo: se les
ponen los **parámetros por defecto del editor** (los mismos de la paleta) y se
dice en ``avisos``. La posición en el lienzo se toma de la de KiCad (mm/2,54),
redondeada: el dibujo no reproduce el de KiCad.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

TIERRAS = {"GND", "GNDA", "GNDD", "GNDPWR", "EARTH", "0", "VSS_GND"}
_TOL = 4                      # cifras decimales (mm) al comparar puntos


# -- S-expresiones ---------------------------------------------------------------------------
def lee_sexpr(texto: str):
    """El texto de un fichero KiCad como listas anidadas de átomos (``str``).
    Las cadenas entre comillas quedan como ``Cadena``."""
    pila, actual, i, n = [], [], 0, len(texto)
    while i < n:
        ch = texto[i]
        if ch == "(":
            pila.append(actual)
            actual = []
            i += 1
        elif ch == ")":
            if not pila:
                raise EntradaInvalida("paréntesis de cierre de más")
            hecho, actual = actual, pila.pop()
            actual.append(hecho)
            i += 1
        elif ch == '"':
            j, buf = i + 1, []
            while j < n and texto[j] != '"':
                if texto[j] == "\\" and j + 1 < n:
                    j += 1
                    buf.append({"n": "\n", "t": "\t"}.get(texto[j], texto[j]))
                else:
                    buf.append(texto[j])
                j += 1
            if j >= n:
                raise EntradaInvalida("cadena sin cerrar")
            actual.append(Cadena("".join(buf)))
            i = j + 1
        elif ch.isspace():
            i += 1
        else:
            j = i
            while j < n and not texto[j].isspace() and texto[j] not in '()"':
                j += 1
            actual.append(texto[i:j])
            i = j
    if pila:
        raise EntradaInvalida("faltan paréntesis de cierre")
    if len(actual) != 1 or not isinstance(actual[0], list):
        raise EntradaInvalida("no es un fichero KiCad (S-expresión única)")
    return actual[0]


class Cadena(str):
    """Un átomo entre comillas (para distinguirlo de una palabra clave)."""


def _hijos(nodo, clave: str) -> list:
    if not isinstance(nodo, list):          # un átomo o un hijo que falta: no tiene hijos
        return []
    return [h for h in nodo[1:] if isinstance(h, list) and h and h[0] == clave]


def _hijo(nodo, clave: str):
    hs = _hijos(nodo, clave)
    return hs[0] if hs else None


def _num(a) -> float:
    try:
        return float(a)
    except (TypeError, ValueError) as exc:
        raise EntradaInvalida(f"número no válido en el fichero: {a!r}") from exc


def _xy(nodo) -> tuple:
    if not isinstance(nodo, list) or len(nodo) < 3:
        raise EntradaInvalida("faltan coordenadas en el fichero")
    return (_num(nodo[1]), _num(nodo[2]))


def _clave(p) -> tuple:
    return (round(p[0], _TOL), round(p[1], _TOL))


# -- geometría (convención fijada con kicad-cli 7.0.11) ----------------------------------------
def posicion_pin(pin_lib: tuple, en: tuple, angulo: float, espejo: str) -> tuple:
    """Posición en el esquema de un pin de la biblioteca ``(px, py)`` (Y hacia
    arriba) de un símbolo colocado en ``en`` con ``angulo`` y ``espejo``."""
    x, y = pin_lib[0], -pin_lib[1]
    c, s = round(math.cos(math.radians(angulo)), 12), round(math.sin(math.radians(angulo)), 12)
    x, y = x * c + y * s, -x * s + y * c
    if espejo == "x":
        y = -y
    elif espejo == "y":
        x = -x
    return (en[0] + x, en[1] + y)


def _sobre_segmento(p, a, b) -> bool:
    """``p`` en el interior (o los extremos) del segmento ortogonal u oblicuo ``ab``."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    cruz = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    largo = math.hypot(bx - ax, by - ay)
    if largo == 0 or abs(cruz) / largo > 10 ** -_TOL:
        return False
    t = ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / (largo * largo)
    return -1e-9 <= t <= 1 + 1e-9


class _Uniones:
    def __init__(self):
        self.padre: dict = {}

    def busca(self, x):
        self.padre.setdefault(x, x)
        while self.padre[x] != x:
            self.padre[x] = self.padre[self.padre[x]]
            x = self.padre[x]
        return x

    def une(self, a, b):
        ra, rb = self.busca(a), self.busca(b)
        if ra != rb:
            self.padre[ra] = rb


# -- valores ---------------------------------------------------------------------------------
#: prefijo de KiCad → prefijo de ``parse_quantity`` («M» de KiCad es mega, como «meg»)
_PREFIJOS = {"f": "f", "p": "p", "n": "n", "u": "u", "µ": "u", "m": "m", "k": "k", "K": "k",
             "meg": "M", "M": "M", "g": "G", "G": "G", "r": "", "R": ""}
_UNIDAD = {"R": "ohm", "C": "F", "L": "H", "V": "V", "I": "A"}


def valor_kicad(texto: str, tipo: str) -> str:
    """«10k», «4k7», «100n», «2.2uF», «1R5», «dc 5», «5V» → texto que entiende
    ``parse_quantity`` («10 kohm», «4.7 kohm», …)."""
    t = str(texto).strip().replace("\u03bc", "\u00b5").replace(",", ".").replace("Ω", "").replace("ohm", "")
    t = re.sub(r"(?i)^dc\s+", "", t)
    unidad = _UNIDAD[tipo]
    t = re.sub(rf"(?i){re.escape(unidad)}$", "", t) if unidad != "ohm" else t
    m = re.fullmatch(r"([0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?)(meg|[fpnuµmkKMgGrR])?([0-9]*)", t)
    if not m:
        raise EntradaInvalida(f"valor «{texto}» no se entiende como {tipo}")
    entero, prefijo, decimales = m.groups()
    if decimales:
        if "." in entero or prefijo is None:
            raise EntradaInvalida(f"valor «{texto}» no se entiende como {tipo}")
        entero = f"{entero}.{decimales}"
    pref = _PREFIJOS.get(prefijo or "", "")
    if prefijo in ("r", "R") and tipo != "R":
        raise EntradaInvalida(f"valor «{texto}»: «R» como separador solo vale en resistencias")
    return f"{entero} {pref}{unidad}"


# -- símbolos ---------------------------------------------------------------------------------
@dataclass
class _Simbolo:
    ref: str
    lib_id: str
    valor: str
    en: tuple
    angulo: float
    espejo: str
    unidad: int
    pines: dict = field(default_factory=dict)     # número → (nombre, (x, y))
    ruta: str = ""                                # instancia de hoja («» = la raíz)


@dataclass(frozen=True)
class ImportacionKicad:
    circuito: Circuit
    avisos: tuple
    redes_por_pin: dict          # (ref, número de pin de KiCad) → red
    pines_kicad: dict            # (ref, pin propio) → número de pin de KiCad


def _pines_lib(simbolo_lib) -> dict:
    """``{número: (nombre, (x, y), unidad)}`` de un símbolo de ``lib_symbols``
    (los pines están en los subsímbolos ``Nombre_U_E``)."""
    out = {}
    pila = [(simbolo_lib, 0)]
    while pila:
        nodo, unidad = pila.pop()
        for h in nodo[1:]:
            if not isinstance(h, list) or not h:
                continue
            if h[0] == "symbol":
                m = re.search(r"_(\d+)_(\d+)$", str(h[1]))
                pila.append((h, int(m.group(1)) if m else unidad))
            elif h[0] == "pin":
                en = _hijo(h, "at")
                numero = _hijo(h, "number")
                nombre = _hijo(h, "name")
                if en is None or numero is None:
                    continue
                out[str(numero[1])] = (str(nombre[1]) if nombre else "", _xy(en), unidad)
    return out


def _pines_globales(simbolo_lib) -> dict:
    """``{número: nombre}`` de los pines que hacen **red global** con su nombre. Regla medida con
    ``kicad-cli`` 7.0.11 el 2026-11-27 (las 24 combinaciones de ``(power)`` sí/no, tipo
    ``power_in``/``passive``/``power_out`` y pin oculto o no): solo un pin ``power_in`` de un
    símbolo ``(power)``, o un pin ``power_in`` **oculto** de cualquier símbolo; la red se llama
    como el **pin**, no como el valor del símbolo."""
    es_power = _hijo(simbolo_lib, "power") is not None
    out = {}
    pila = [simbolo_lib]
    while pila:
        nodo = pila.pop()
        for h in nodo[1:]:
            if not isinstance(h, list) or not h:
                continue
            if h[0] == "symbol":
                pila.append(h)
            elif h[0] == "pin" and len(h) > 1 and str(h[1]) == "power_in":
                oculto = "hide" in h[1:] or any(
                    isinstance(x, list) and x and x[0] == "hide" and (len(x) < 2 or str(x[1]) == "yes")
                    for x in h[1:])
                numero, nombre = _hijo(h, "number"), _hijo(h, "name")
                if (es_power or oculto) and numero is not None and nombre is not None:
                    out[str(numero[1])] = str(nombre[1])
    return out


def miembros_bus(nombre: str, alias=None) -> list:
    """Las redes de un bus de KiCad: vector ``D[0..3]`` → D0…D3 (también descendente); grupo
    ``{A B}`` → A, B y ``USB{DP DM}`` → USB.DP, USB.DM (un miembro puede ser un vector). Un nombre
    que no es bus → ``[]``. Con un pin de hoja que es bus, kicad-cli 7.0.11 une cada miembro de la
    hoja madre con el de igual nombre de la hija (medido el 2026-11-27).

    ``alias`` (``bus_alias`` de cualquier hoja del proyecto: nombre → miembros): dentro de un grupo,
    un miembro que es alias se cambia por sus miembros (``{I2C}``, ``X{I2C}`` → X.SDA…). Medido con
    kicad-cli: distingue mayúsculas, un alias no definido queda como miembro literal y el alias a
    secas (``I2C``, sin llaves) no es un bus."""
    alias = alias or {}
    m = re.fullmatch(r"(.*?)\[(\d+)\.\.(\d+)\]", nombre)
    if m:
        a, b = int(m.group(2)), int(m.group(3))
        paso = 1 if b >= a else -1
        return [f"{m.group(1)}{i}" for i in range(a, b + paso, paso)]
    m = re.fullmatch(r"(.*?)\{(.+)\}", nombre)
    if m:
        out = []
        for x in m.group(2).split():
            for y in alias.get(x, [x]):
                nombre_y = f"{m.group(1)}.{y}" if m.group(1) else y
                out += miembros_bus(nombre_y) or [nombre_y]
        return out
    return []


def _propiedad(nodo, nombre: str) -> str:
    for p in _hijos(nodo, "property"):
        if len(p) > 2 and p[1] == nombre:
            return str(p[2])
    return ""


def _tipo_de(sim: _Simbolo) -> tuple:
    """``(tipo, polaridad)`` del motor, o ``(None, motivo)``."""
    nombre = sim.lib_id.split(":")[-1].upper()
    letra = re.match(r"[A-Za-z]+", sim.ref)
    letra = letra.group(0).upper() if letra else ""
    if letra in ("R", "C", "L") and not nombre.startswith(("R_NETWORK", "R_PACK")):
        return letra, ""
    if letra == "D" or nombre in ("D", "LED") or nombre.startswith(("D_", "LED")):
        if "ZENER" in nombre or "BRIDGE" in nombre or "TVS" in nombre:
            return None, f"diodo «{sim.lib_id}» (zéner, puente o TVS) no se traduce"
        return "D", ""
    if letra in ("Q", "M", "T"):
        if "NPN" in nombre:
            return "Q", "NPN"
        if "PNP" in nombre:
            return "Q", "PNP"
        if "NMOS" in nombre or "NFET" in nombre:
            return "M", "NMOS"
        if "PMOS" in nombre or "PFET" in nombre:
            return "M", "PMOS"
        return None, f"transistor «{sim.lib_id}»: no se sabe si es NPN, PNP, NMOS o PMOS"
    if letra == "V":
        return "V", ""
    if letra == "I":
        return "I", ""
    return None, f"símbolo «{sim.lib_id}» ({sim.ref}) no se traduce"


#: los parámetros de la paleta del editor (`application.circuits.COMPONENT_SPECS`)
_POR_DEFECTO = {
    "D": {"Is": "1e-14 A", "n": "1", "Vt": "25.85 mV"},
    "Q": {"Is": "1e-14 A", "Bf": "100", "Br": "1", "Nf": "1", "Nr": "1", "Vt": "25.85 mV"},
    "M": {"Kp": "0.0002", "Vto": "1 V", "Lambda": "0.02", "Phi": "0.6 V", "Gamma": "0.5"},
}


def _parametros(tipo: str, polaridad: str) -> dict:
    from academic_core.domain.circuits.mna.mosfet import KP_DIM, LAMBDA_DIM
    from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity
    out = {}
    for k, v in _POR_DEFECTO.get(tipo, {}).items():
        if tipo == "M" and k == "Kp":
            out[k] = Quantity(Decimal(v), Unit("A/V2", "A", "", KP_DIM, Decimal(1)))
        elif tipo == "M" and k == "Lambda":
            out[k] = Quantity(Decimal(v), Unit("1/V", "V", "", LAMBDA_DIM, Decimal(1)))
        else:
            out[k] = parse_quantity(v)
    if polaridad:
        out["polarity"] = polaridad
    return out


def _pines_propios(tipo: str, sim: _Simbolo) -> tuple:
    """``({pin propio: número KiCad}, motivo)``."""
    por_nombre = {nombre.upper(): num for num, (nombre, _p) in sim.pines.items()}
    if tipo in ("R", "C", "L"):
        if set(sim.pines) != {"1", "2"}:
            return None, f"{sim.ref}: se esperaban los pines 1 y 2"
        return {"1": "1", "2": "2"}, ""
    if tipo in ("V", "I"):
        if "+" in por_nombre and "-" in por_nombre:
            return {"+": por_nombre["+"], "-": por_nombre["-"]}, ""
        if set(sim.pines) == {"1", "2"}:
            return {"+": "1", "-": "2"}, ""
        return None, f"{sim.ref}: fuente sin pines 1 (+) y 2 (−)"
    if tipo == "D":
        if {"A", "K"} <= set(por_nombre):
            return {"A": por_nombre["A"], "K": por_nombre["K"]}, ""
        return None, f"{sim.ref}: diodo sin pines con nombre A y K"
    if tipo == "Q":
        if {"B", "C", "E"} <= set(por_nombre):
            return {k: por_nombre[k] for k in ("C", "B", "E")}, ""
        return None, f"{sim.ref}: BJT sin pines con nombre B, C y E"
    if tipo == "M":
        if {"G", "D", "S"} <= set(por_nombre):
            m = {k: por_nombre[k] for k in ("D", "G", "S")}
            m["B"] = por_nombre.get("B", "")       # "" = al surtidor
            return m, ""
        return None, f"{sim.ref}: MOSFET sin pines con nombre G, D y S"
    return None, f"{sim.ref}: tipo {tipo}"  # pragma: no cover - _tipo_de lo filtra


MAX_PROFUNDIDAD = 8          # hojas dentro de hojas


def importa_kicad(texto: str, nombre: str = "kicad", *, parcial: bool = False,
                  hojas=None) -> ImportacionKicad:
    """``hojas``: para un esquema jerárquico, el texto de cada subhoja por su nombre de fichero
    (``Sheetfile``): un ``dict`` o una función ``nombre → texto``. Sin ``hojas``, un esquema con
    hojas falla cerrado (o, con ``parcial``, se importa solo la raíz)."""
    raiz = lee_sexpr(texto)
    if not raiz or raiz[0] != "kicad_sch":
        raise EntradaInvalida("no es un esquema de KiCad (falta «kicad_sch»)")
    version = _hijo(raiz, "version")
    if version is not None and _num(version[1]) < 20211014:
        raise EntradaInvalida(f"versión {version[1]}: solo el formato de KiCad 6 o posterior")
    problemas, avisos = [], []
    lee_hoja = None if hojas is None else (hojas if callable(hojas) else hojas.__getitem__)
    # la referencia de cada símbolo en ESTA hoja raíz (un fichero compartido entre
    # proyectos trae una por proyecto; la «property Reference» puede ser de otro)
    uuid_raiz = _hijo(raiz, "uuid")
    ruta_raiz = f"/{uuid_raiz[1]}" if uuid_raiz is not None and len(uuid_raiz) > 1 else None
    instancias_v6 = {str(p[1]): p for p in _hijos(_hijo(raiz, "symbol_instances"), "path") if len(p) > 1}

    def _instancia(s, ruta):
        """Instancia del símbolo en la hoja ``ruta`` («» la raíz, «/uuid…» una subhoja)."""
        completa = (ruta_raiz or "") + ruta
        for proyecto in _hijos(_hijo(s, "instances"), "project"):
            for p in _hijos(proyecto, "path"):
                if len(p) > 1 and str(p[1]) == completa:
                    return p
        u = _hijo(s, "uuid")
        return instancias_v6.get(f"{ruta}/{u[1]}") if u is not None and len(u) > 1 else None

    # Un punto es («p», ruta de la hoja, x, y): las hojas no comparten coordenadas. Las etiquetas
    # se unen por («t», ámbito, texto): las globales y la alimentación, en todo el esquema
    # (ámbito «»); las locales y jerárquicas, dentro de su instancia de hoja. En la raíz las
    # locales también van al ámbito «»: así lo hacía (y lo contrastó con kicad-cli) la
    # importación de una sola hoja.
    puntos = _Uniones()
    cables = []                  # (ruta, a, b)
    etiquetas = []               # (ruta, p): anclas de etiqueta, se unen también al interior de un cable
    nombres_red: dict = {}       # punto → [(prioridad, nombre)]
    textos: dict = {}            # («t», ámbito, texto) → nombre visible
    simbolos = []

    def P(ruta, p):
        return ("p", ruta) + _clave(p)

    def nombra(ruta, p, prioridad, texto_red, ambito, visible, es_etiqueta=True):
        nombres_red.setdefault(P(ruta, p), []).append((prioridad, visible))
        clave_t = ("t", ambito, texto_red)
        textos[clave_t] = texto_red if ambito == "" else visible
        puntos.une(P(ruta, p), clave_t)
        if es_etiqueta:
            etiquetas.append((ruta, p))

    buses_por_pin = []           # (ruta madre, ruta hija, nombre del pin)
    buses_globales = []          # (ruta, nombre) de cada etiqueta global (las que son bus unen miembros)
    alias_bus: dict = {}         # bus_alias de cualquier hoja: valen en todo el proyecto

    def procesa(hoja, ruta, prefijo, pila):
        libs, de_potencia, globales = {}, set(), {}
        for a in _hijos(hoja, "bus_alias"):
            miembros = _hijo(a, "members")
            alias_bus[str(a[1])] = [str(x) for x in miembros[1:]] if miembros else []
        bloque = _hijo(hoja, "lib_symbols")
        for s in (_hijos(bloque, "symbol") if bloque else []):
            libs[str(s[1])] = _pines_lib(s)
            globales[str(s[1])] = _pines_globales(s)
            if _hijo(s, "power") is not None:      # «(power)» o «(power local/global)»
                de_potencia.add(str(s[1]))
        for w in _hijos(hoja, "wire"):
            pts = [_xy(p) for p in _hijos(_hijo(w, "pts"), "xy")]
            for a, b in zip(pts, pts[1:]):
                cables.append((ruta, a, b))
                puntos.une(P(ruta, a), P(ruta, b))
        for clase, prio, ambito in (("global_label", 2, ""),
                                    ("hierarchical_label", 3, ("h", ruta) if ruta else ""),
                                    ("label", 3, ruta)):
            for lb in _hijos(hoja, clase):
                t = str(lb[1])
                if clase == "global_label":        # un bus global: sus miembros, entre hojas (al final)
                    buses_globales.append((ruta, t))
                nombra(ruta, _xy(_hijo(lb, "at")), prio, t, ambito,
                       t if ambito == "" else f"{prefijo}{t}")
        for s in _hijos(hoja, "symbol"):
            lib_id = str(_hijo(s, "lib_id")[1]) if _hijo(s, "lib_id") else ""
            at = _hijo(s, "at")
            esp = _hijo(s, "mirror")
            unidad = int(_num(_hijo(s, "unit")[1])) if _hijo(s, "unit") else 1
            inst = _instancia(s, ruta)
            ref = _propiedad(s, "Reference")
            if inst is not None and _hijo(inst, "reference") is not None:
                ref = str(_hijo(inst, "reference")[1])
                if _hijo(inst, "unit") is not None:
                    unidad = int(_num(_hijo(inst, "unit")[1]))
            sim = _Simbolo(ref, lib_id, _propiedad(s, "Value"),
                           _xy(at), _num(at[3]) if len(at) > 3 else 0.0,
                           str(esp[1]) if esp else "", unidad, ruta=ruta)
            pines = libs.get(lib_id)
            if pines is None:
                problemas.append(f"{sim.ref or lib_id}: el símbolo «{lib_id}» no está en lib_symbols")
                continue
            unidades = {u for (_n, _p, u) in pines.values() if u}
            if len(unidades) > 1:
                problemas.append(f"{sim.ref}: símbolo de varias unidades («{lib_id}»)")
                continue
            sim.pines = {num: (nom, posicion_pin(p, sim.en, sim.angulo, sim.espejo))
                         for num, (nom, p, _u) in pines.items()}
            for num, nom_red in globales.get(lib_id, {}).items():   # red global por el nombre del pin
                if num in sim.pines:
                    nombra(ruta, sim.pines[num][1], 0 if nom_red.upper() in TIERRAS else 1, nom_red, "",
                           nom_red, es_etiqueta=False)
            if (lib_id in de_potencia or lib_id.lower().startswith("power:")
                    or sim.ref.startswith("#PWR") or sim.ref.startswith("#FLG")):
                for _num_, (_nom, p) in sim.pines.items():  # no es una pieza: su pin, un punto más
                    puntos.busca(P(ruta, p))
                continue
            simbolos.append(sim)
        for hs in _hijos(hoja, "sheet"):
            fichero = _propiedad(hs, "Sheetfile") or _propiedad(hs, "Sheet file")
            nombre_h = _propiedad(hs, "Sheetname") or _propiedad(hs, "Sheet name") or fichero
            u = _hijo(hs, "uuid")
            if lee_hoja is None:
                problemas.append("tiene hojas jerárquicas y no se dieron sus ficheros: solo se importa "
                                 "la raíz")
                return
            if u is None or len(u) < 2 or not fichero:
                problemas.append(f"hoja «{nombre_h}» sin uuid o sin fichero")
                continue
            if fichero in pila or len(pila) >= MAX_PROFUNDIDAD:
                problemas.append(f"hoja «{nombre_h}»: jerarquía recursiva o de más de "
                                 f"{MAX_PROFUNDIDAD} niveles")
                continue
            try:
                sub = lee_sexpr(lee_hoja(fichero))
            except (KeyError, OSError) as exc:
                problemas.append(f"hoja «{nombre_h}»: no está el fichero «{fichero}» ({exc})")
                continue
            if not sub or sub[0] != "kicad_sch":
                problemas.append(f"hoja «{nombre_h}»: «{fichero}» no es un esquema de KiCad")
                continue
            ruta_h = f"{ruta}/{u[1]}"
            for pin in _hijos(hs, "pin"):                 # pin de hoja ↔ etiqueta jerárquica
                puntos.une(P(ruta, _xy(_hijo(pin, "at"))), ("t", ("h", ruta_h), str(pin[1])))
                buses_por_pin.append((ruta, ruta_h, str(pin[1])))   # se unen al final (alias)
            procesa(sub, ruta_h, f"{prefijo}{nombre_h}/", pila + (fichero,))

    procesa(raiz, "", "/", ())
    for ruta, ruta_h, nombre_pin in buses_por_pin:        # un bus por el pin: miembro a miembro
        for m in miembros_bus(nombre_pin, alias_bus):
            puntos.une(("t", ruta, m), ("t", ruta_h, m))
    # Una etiqueta global que es bus une, miembro a miembro, las redes de igual nombre de cada hoja
    # donde está (kicad-cli 7.0.11, medido el 2026-11-27: con la global en una sola hoja, nada)
    primera_ruta: dict = {}
    for ruta, nombre_g in buses_globales:
        miembros = miembros_bus(nombre_g, alias_bus)
        if not miembros:
            continue
        otra = primera_ruta.setdefault(nombre_g, ruta)
        for m in miembros:
            puntos.une(("t", otra, m), ("t", ruta, m))
    for sim in simbolos:
        for num, (_nom, p) in sim.pines.items():
            puntos.busca(P(sim.ruta, p))
    for ruta, p in etiquetas:
        for ruta_c, a, b in cables:
            if ruta_c == ruta and _sobre_segmento(p, a, b):
                puntos.une(P(ruta, p), P(ruta, a))
    # Tierras de nombre distinto («GND» y «GNDPWR») son redes distintas en KiCad: solo una es el 0.
    tierras = {k[2] for k in textos if k[1] == "" and k[2].upper() in TIERRAS}
    tierra = next((t for t in ("GND", "0") if t in tierras), min(tierras) if tierras else None)
    if len(tierras) > 1:
        avisos.append(f"tierras distintas en KiCad: «{tierra}» es el nodo 0; "
                      + ", ".join(f"«{t}»" for t in sorted(tierras - {tierra}))
                      + " quedan como redes propias (KiCad no las une)")
    # nombre de cada red
    candidatos: dict = {}
    for p, lista in nombres_red.items():
        raiz_p = puntos.busca(p)
        candidatos.setdefault(raiz_p, []).extend(lista)
    raiz_tierra = puntos.busca(("t", "", tierra)) if tierra is not None else None
    nombre_de: dict = {}
    usados = set()
    for r, lista in candidatos.items():
        if r == raiz_tierra:
            nombre_de[r] = "0"
        else:
            prio = min(p for p, _t in lista)
            n = re.sub(r"\s+", "_", min(t for p, t in lista if p == prio))
            nombre_de[r] = n if n != "0" else "red_0"     # «0» sin ser la tierra elegida
        usados.add(nombre_de[r])
    contador = [0]

    def red_de(ruta, p) -> str:
        r = puntos.busca(P(ruta, p))
        if r not in nombre_de:
            contador[0] += 1
            while f"N{contador[0]}" in usados:
                contador[0] += 1
            nombre_de[r] = f"N{contador[0]}"
            usados.add(nombre_de[r])
        return nombre_de[r]

    from academic_core.domain.circuits.units import parse_quantity
    circuito = Circuit(nombre)
    redes_por_pin, pines_kicad = {}, {}
    modelos_por_defecto = []
    refs_libres = {sim.ref.upper() for sim in simbolos}
    renombres = []

    def ref_propia(sim, tipo) -> str:
        """La referencia de KiCad si su letra es la del tipo; si no (un MOSFET
        «Q1»), la primera libre de su tipo («M1»)."""
        letra = re.match(r"[A-Za-z]+", sim.ref)
        if letra and letra.group(0).upper() == tipo and re.fullmatch(r"[A-Za-z]+\d*\w*", sim.ref):
            return sim.ref
        n = 1
        while f"{tipo}{n}" in refs_libres:
            n += 1
        refs_libres.add(f"{tipo}{n}")
        renombres.append(f"{sim.ref} → {tipo}{n}")
        return f"{tipo}{n}"

    for sim in sorted(simbolos, key=lambda s: (re.sub(r"\d+$", "", s.ref), len(s.ref), s.ref)):
        tipo, pol = _tipo_de(sim)
        if tipo is None:
            problemas.append(pol)
            continue
        mapa, motivo = _pines_propios(tipo, sim)
        if mapa is None:
            problemas.append(motivo)
            continue
        valor = None
        if tipo in _UNIDAD:
            try:
                valor = parse_quantity(valor_kicad(sim.valor, tipo))
            except Exception as exc:  # noqa: BLE001 - UnitError o EntradaInvalida
                problemas.append(f"{sim.ref}: {exc}")
                continue
        pines = {}
        for propio, num in mapa.items():
            if num == "":                       # sustrato del MOSFET de 3 patillas
                continue
            pines[propio] = red_de(sim.ruta, sim.pines[num][1])
            pines_kicad[(sim.ref, propio)] = num
        if tipo == "M" and "B" not in pines:
            pines["B"] = pines["S"]
            avisos.append(f"{sim.ref}: MOSFET de 3 patillas: el sustrato va al surtidor")
        for num, (_n, p) in sim.pines.items():
            redes_por_pin[(sim.ref, num)] = red_de(sim.ruta, p)
        params = _parametros(tipo, pol)
        if params and tipo in _POR_DEFECTO:
            modelos_por_defecto.append(sim.ref)
        try:
            circuito.add(Component(ref_propia(sim, tipo), tipo, valor, pines, params,
                                   {"x": int(round(sim.en[0] / 2.54)), "y": int(round(sim.en[1] / 2.54)),
                                    "rot": int(round(sim.angulo)) % 360, "kicad_ref": sim.ref,
                                    "kicad_lib_id": sim.lib_id, "kicad_value": sim.valor}))
        except Exception as exc:  # noqa: BLE001 - referencia repetida, tipo incoherente
            problemas.append(f"{sim.ref}: {exc}")
    if renombres:
        avisos.append("referencias cambiadas (el motor pide la letra del tipo: M para un MOSFET): "
                      + ", ".join(renombres))
    if modelos_por_defecto:
        avisos.append("parámetros por defecto del editor (KiCad no trae modelo) en: "
                      + ", ".join(modelos_por_defecto))
    if circuito.components and "0" not in circuito.nets:
        avisos.append("no hay tierra (GND): el circuito no tiene nodo 0")
    if problemas and not parcial:
        raise EntradaInvalida("no se importa (falla cerrado): " + "; ".join(problemas))
    avisos = [f"fuera: {p}" for p in problemas] + avisos
    if not circuito.components:
        raise EntradaInvalida("no hay ningún componente que importar")
    return ImportacionKicad(circuito, tuple(avisos), redes_por_pin, pines_kicad)


__all__ = ["Cadena", "ImportacionKicad", "importa_kicad", "lee_sexpr", "posicion_pin", "valor_kicad"]
