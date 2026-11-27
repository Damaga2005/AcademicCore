# SPDX-License-Identifier: MIT
"""Ola 48 (§18.2, «LTspice `.asc` — importar (opcional, después)», D12): un
esquema de LTspice (formato de texto «Version 4») como ``Circuit``.

Importar **nunca ejecuta nada**: se lee el texto (§19). El alcance es el que se
ha podido **comprobar**, y lo demás se rehúsa:

* **Símbolos**: ``res``, ``cap``, ``ind``, ``voltage`` y ``diode``, con las
  posiciones de los pines de sus ``.asy`` de LTspice (copias en el repositorio
  público de ``spicelib``: ``res``/``ind`` 16,16 y 16,96; ``cap``/``diode``
  16,0 y 16,64; ``voltage`` 0,16 (+) y 0,96 (−)). Los transistores
  (``npn``, ``pnp``, ``nmos``…), la fuente de corriente y cualquier otro
  símbolo se **rehúsan**: no se ha encontrado una copia fiable de su ``.asy``
  y un pin mal puesto daría un circuito equivocado sin avisar.
* **Orientación**: ``R0`` ``(x, y)``, ``R90`` ``(−y, x)``, ``R180`` ``(−x, −y)``,
  ``R270`` ``(y, −x)``, ``M0`` ``(−x, y)`` y ``M180`` ``(x, −y)`` (pantalla con la
  y hacia abajo). R0, R90, R270 y M0 se contrastan con netlists que escribió
  LTspice (pruebas); R180 y M180 son composiciones (``R90∘R90`` y ``M0∘R180``,
  que conmutan). ``M90`` y ``M270`` se **rehúsan**: dependen del orden entre
  giro y espejo y no hay netlist de LTspice que lo fije.
* **Conexiones**: se unen los puntos que **coinciden**: extremos de ``WIRE``,
  pines y ``FLAG``. Un punto en el **interior** de un cable (un pin, una
  bandera o el extremo de otro cable) hace que se **rehúse**: LTspice lo une
  (dibuja el punto de unión), pero aquí no se ha contrastado, y el editor de
  LTspice suele partir los cables. Banderas con el mismo nombre son la misma
  red; ``0`` es tierra, y ``GND`` también, con aviso (como ngspice y LTspice).
* **Valores**: número SPICE con sufijo ``f p n u µ m k meg g t`` (``m`` y ``M``
  son mili, como en SPICE) y, como mucho, la unidad del tipo (``10uF``,
  ``1kohm``, ``5V``); ``DC 5`` en fuentes. Se rehúsan los parámetros
  (``{res}``), las formas de onda (``PULSE(…)``, ``SINE(…)``) y la notación
  ``4k7``. ``Value2`` (p. ej. ``AC 1 0``) y ``SpiceLine`` (``tol=1%``) se
  ignoran **con aviso**; las directivas (``TEXT … !.tran``) también.
* Los diodos de LTspice nombran un modelo (``D``, ``1N4148``) que no viene en el
  ``.asc``: se les ponen los **parámetros por defecto del editor** y se dice.

**Falla cerrado**: con cualquier cosa de lo anterior que se rehúsa, no se
devuelve circuito (``EntradaInvalida`` con la lista), salvo con
``parcial=True``, que deja fuera las piezas afectadas y lo dice en ``avisos``.
Un punto en el interior de un cable se rehúsa siempre (no hay pieza que quitar).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

#: pines de los ``.asy`` de LTspice: símbolo → (tipo, [(pin propio, (x, y))] en SpiceOrder)
SIMBOLOS = {
    "res": ("R", [("1", (16, 16)), ("2", (16, 96))]),
    "cap": ("C", [("1", (16, 0)), ("2", (16, 64))]),
    "ind": ("L", [("1", (16, 16)), ("2", (16, 96))]),
    "voltage": ("V", [("+", (0, 16)), ("-", (0, 96))]),
    "diode": ("D", [("A", (16, 0)), ("K", (16, 64))]),
}
#: orientaciones admitidas: (x, y) → (x', y')
ORIENTACIONES = {
    "R0": lambda x, y: (x, y),
    "R90": lambda x, y: (-y, x),
    "R180": lambda x, y: (-x, -y),
    "R270": lambda x, y: (y, -x),
    "M0": lambda x, y: (-x, y),
    "M180": lambda x, y: (x, -y),
}
_UNIDAD = {"R": "ohm", "C": "F", "L": "H", "V": "V"}
_SUFIJOS = {"f": "1e-15", "p": "1e-12", "n": "1e-9", "u": "1e-6", "µ": "1e-6", "μ": "1e-6",
            "m": "1e-3", "k": "1e3", "meg": "1e6", "g": "1e9", "t": "1e12"}
_TIERRAS = {"0", "GND"}
#: parámetros de un .model de diodo que cambian la continua y el diodo del motor (Is, N) no tiene:
#: con alguno distinto de 0, el diodo se importa **con aviso de aproximado**
DIODO_DC_SIN_MODELO = {"BV", "IBV", "IKF", "ISR", "NR", "NBV", "IBVL", "NBVL", "IKR", "RON", "ROFF",
                       "VFWD", "VREV", "ILIMIT", "REVILIMIT", "EPSILON", "REVEPSILON"}
#: kT/q a 27 °C (300,15 K): la Vt del diodo «D» de LTspice. k y q son los de CODATA 1998, no los del
#: SI de 2019: la Vt que se deduce del .raw de LTspice 26.1.1 da k/q = 8,617342e-5 (medido el
#: 2026-11-27; con el SI de 2019 la tensión del diodo difería 1e-6 relativo)
VT_27C = Decimal("1.3806503e-23") * Decimal("300.15") / Decimal("1.60217646e-19")
_DIBUJO = ("WINDOW", "LINE", "RECTANGLE", "CIRCLE", "ARC", "DATAFLAG", "IOPIN", "SHEET")


def decodifica(datos: bytes) -> str:
    """LTspice guarda en UTF-16LE (las versiones nuevas, a veces sin BOM) o en
    Latin-1 (las antiguas, con «µ» = 0xB5)."""
    if datos.startswith(b"\xff\xfe"):
        return datos[2:].decode("utf-16-le")
    if len(datos) > 1 and datos[1:2] == b"\x00":
        return datos.decode("utf-16-le")
    try:
        return datos.decode("utf-8")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def valor_spice(texto: str, tipo: str) -> Decimal:
    """«10k», «10µ», «1Meg», «2.2uF», «5V», «DC 5» → ``Decimal`` en unidades base."""
    t = str(texto).strip()
    if tipo == "V":
        t = re.sub(r"(?i)^dc\s+", "", t)
    unidad = _UNIDAD[tipo]
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(meg|[fpnuµμmkgt])?"
                     r"(" + re.escape(unidad) + r"|Ω)?", t, re.IGNORECASE)
    if not m or (m.group(3) and m.group(3) == "Ω" and tipo != "R"):
        raise EntradaInvalida(f"valor «{texto}» no se entiende como {tipo} "
                              "(número SPICE con sufijo y, como mucho, la unidad)")
    numero, sufijo = m.group(1), (m.group(2) or "").lower()
    d = Decimal(numero) * (Decimal(_SUFIJOS[sufijo]) if sufijo else 1)
    if tipo in ("R", "C", "L") and d <= 0:
        raise EntradaInvalida(f"valor «{texto}»: un {tipo} tiene que ser > 0")
    return d


@dataclass
class _Simbolo:
    nombre: str
    en: tuple
    orientacion: str
    linea: int
    attrs: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ImportacionLtspice:
    circuito: Circuit
    avisos: tuple
    redes_por_pin: dict          # (InstName de LTspice, pin propio) → red, de todo símbolo
    #                              admitido aunque su valor se rehúse


def _sobre_interior(p, a, b) -> bool:
    """``p`` en el interior (sin los extremos) del segmento ``ab``."""
    (px, py), (ax, ay), (bx, by) = p, a, b
    if p in (a, b):
        return False
    if (bx - ax) * (py - ay) - (by - ay) * (px - ax) != 0:
        return False
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by)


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


def lee(texto: str) -> tuple:
    """(cables, banderas, símbolos, directivas, problemas_de_formato)."""
    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cables, banderas, simbolos, directivas, problemas = [], [], [], [], []
    version = None
    actual = None
    for n, bruta in enumerate(lineas, 1):
        linea = bruta.strip()
        if not linea:
            continue
        clave, _, resto = linea.partition(" ")
        if clave == "Version":
            version = resto.strip()
        elif clave == "WIRE":
            v = resto.split()
            try:
                x1, y1, x2, y2 = (int(t) for t in v)
            except ValueError:
                problemas.append(f"línea {n}: WIRE mal formado")
                continue
            cables.append(((x1, y1), (x2, y2)))
        elif clave == "FLAG":
            v = resto.split(maxsplit=2)
            try:
                banderas.append(((int(v[0]), int(v[1])), v[2].strip()))
            except (ValueError, IndexError):
                problemas.append(f"línea {n}: FLAG mal formado")
        elif clave == "SYMBOL":
            v = resto.split()
            try:
                actual = _Simbolo(v[0], (int(v[1]), int(v[2])), v[3], n)
            except (ValueError, IndexError):
                problemas.append(f"línea {n}: SYMBOL mal formado")
                actual = None
                continue
            simbolos.append(actual)
        elif clave == "SYMATTR":
            k, _, valor = resto.partition(" ")
            if actual is None:
                problemas.append(f"línea {n}: SYMATTR sin SYMBOL")
            else:
                actual.attrs[k] = valor
        elif clave == "TEXT":
            m = re.match(r"\S+\s+\S+\s+\S+\s+\S+\s+(.*)", resto)
            cuerpo = m.group(1) if m else ""
            if cuerpo.startswith("!"):
                directivas.append(cuerpo[1:].strip())
        elif clave in ("BUSTAP",):
            problemas.append(f"línea {n}: {clave} (buses) no se importa")
        elif clave in _DIBUJO:
            continue
        else:
            problemas.append(f"línea {n}: «{clave}» no se conoce")
    if version is None or not re.fullmatch(r"4(\.\d+)?", version):
        raise EntradaInvalida(f"no es un esquema de LTspice «Version 4» (Version {version!r})")
    return cables, banderas, simbolos, directivas, problemas


def _conecta(texto) -> tuple:
    """(piezas, problemas, avisos, directivas, red_de): la geometría y las redes."""
    if isinstance(texto, bytes):
        texto = decodifica(texto)
    cables, banderas, simbolos, directivas, problemas = lee(texto)
    avisos: list = []
    if problemas:              # formato: no hay pieza que dejar fuera
        raise EntradaInvalida("no se importa (falla cerrado): " + "; ".join(problemas))

    piezas = []                 # (símbolo, tipo, [(pin, (x, y))])
    for s in simbolos:
        inst = s.attrs.get("InstName", "")
        quien = inst or f"{s.nombre} (línea {s.linea})"
        if s.nombre not in SIMBOLOS:
            problemas.append(f"{quien}: el símbolo «{s.nombre}» no se importa (solo "
                             f"{', '.join(SIMBOLOS)}: los demás .asy no se han podido comprobar)")
            continue
        if s.orientacion not in ORIENTACIONES:
            problemas.append(f"{quien}: orientación {s.orientacion} sin comprobar "
                             f"(se admiten {', '.join(ORIENTACIONES)})")
            continue
        tipo, pines = SIMBOLOS[s.nombre]
        f = ORIENTACIONES[s.orientacion]
        pos = []
        for pin, (px, py) in pines:
            dx, dy = f(px, py)
            pos.append((pin, (s.en[0] + dx, s.en[1] + dy)))
        piezas.append((s, tipo, pos))

    # puntos en el interior de un cable: se rehúsa (no contrastado)
    puntos = [p for a, b in cables for p in (a, b)] + [p for p, _n in banderas] + \
             [p for _s, _t, pos in piezas for _pin, p in pos]
    interiores = sorted({p for p in puntos for a, b in cables if _sobre_interior(p, a, b)})
    if interiores:
        raise EntradaInvalida(
            "no se importa (falla cerrado): hay puntos en el interior de un cable "
            f"({', '.join(f'({x}, {y})' for x, y in interiores[:6])}"
            f"{'…' if len(interiores) > 6 else ''}); LTspice los une, pero esa regla no "
            "se ha contrastado aquí. Parte el cable en ese punto en LTspice y guarda.")

    u = _Uniones()
    for a, b in cables:
        u.une(a, b)
    nombres: dict = {}
    for p, nom in banderas:
        u.busca(p)
        nombres.setdefault(nom.upper() if nom.upper() in _TIERRAS else nom, []).append(p)
    for ps in nombres.values():
        for p in ps[1:]:
            u.une(ps[0], p)
    nombre_de: dict = {}
    for nom, ps in nombres.items():
        r = u.busca(ps[0])
        nuevo = "0" if nom in _TIERRAS else re.sub(r"\s+", "_", nom)
        if nom == "GND":
            avisos.append("la bandera «GND» se toma como tierra 0 (como ngspice y LTspice)")
        previo = nombre_de.get(r)
        if previo is None or nuevo == "0" or (previo != "0" and nuevo < previo):
            nombre_de[r] = nuevo
    usados = set(nombre_de.values())
    contador = [0]

    def red_de(p) -> str:
        r = u.busca(p)
        if r not in nombre_de:
            contador[0] += 1
            while f"N{contador[0]:03d}" in usados:
                contador[0] += 1
            nombre_de[r] = f"N{contador[0]:03d}"
            usados.add(nombre_de[r])
        return nombre_de[r]
    return piezas, problemas, avisos, directivas, red_de


def redes_ltspice(texto) -> dict:
    """{(InstName, pin propio): red} de todos los símbolos admitidos, sin mirar los
    valores (lo que se contrasta con la netlist que escribe LTspice)."""
    piezas, _problemas, _avisos, _directivas, red_de = _conecta(texto)
    return {(s.attrs.get("InstName", ""), pin): red_de(p)
            for s, _t, pos in sorted(piezas, key=lambda t: (t[0].en, t[0].linea))
            for pin, p in pos}


def importa_ltspice(texto, nombre: str = "ltspice", *,
                    parcial: bool = False, bibliotecas=()) -> ImportacionLtspice:
    """``bibliotecas``: textos de ``.lib``/``.dio`` (p. ej. ``standard.dio`` de LTspice) donde buscar
    los modelos de diodo con nombre; las directivas ``.model`` del propio ``.asc`` mandan sobre ellas."""
    piezas, problemas, avisos, directivas, red_de = _conecta(texto)
    modelos = _modelos_de(directivas, bibliotecas, avisos)
    directivas = [d for d in directivas if not d.lower().startswith(".model")]
    from academic_core.domain.circuits.circuits.importa_kicad import _parametros
    from academic_core.domain.circuits.units import Quantity, parse_unit
    circuito = Circuit(nombre)
    redes_por_pin: dict = {}
    por_defecto, ignorados = [], []
    sin_dc, renombres = [], []
    refs_libres = {s.attrs.get("InstName", "").upper() for s, _t, _p in piezas}
    serie, por_modelo, aproximados = [], [], []
    for s, tipo, pos in sorted(piezas, key=lambda t: (t[0].en, t[0].linea)):
        inst = s.attrs.get("InstName", "")
        if not re.fullmatch(r"[A-Za-z]+\w*", inst) or inst[0].upper() != tipo:
            problemas.append(f"{inst or s.nombre}: InstName «{inst}» no empieza por {tipo}")
            continue
        for pin, p in pos:                       # las redes de todo símbolo admitido
            redes_por_pin[(inst, pin)] = red_de(p)
        propia = inst
        if not re.fullmatch(rf"{tipo}\d+\w*", inst, re.IGNORECASE):
            n = 1                                 # «Vin»: el motor pide la letra y un número
            while f"{tipo}{n}" in refs_libres:
                n += 1
            refs_libres.add(f"{tipo}{n}")
            propia = f"{tipo}{n}"
            renombres.append(f"{inst} → {propia}")
        valor = None
        if tipo in _UNIDAD:
            texto_valor = s.attrs.get("Value", "").strip()
            if tipo == "V" and texto_valor in ("", '""'):
                texto_valor = "0"                 # SPICE: sin valor DC, 0 V
                sin_dc.append(inst)
            if "{" in texto_valor or "(" in texto_valor:
                problemas.append(f"{inst}: valor «{texto_valor}» (parámetro o forma de onda) "
                                 "no se importa")
                continue
            try:
                valor = Quantity(valor_spice(texto_valor, tipo), parse_unit(_UNIDAD[tipo]))
            except EntradaInvalida as exc:
                problemas.append(f"{inst}: {exc}")
                continue
        rser = None
        if tipo == "L":                # LTspice: Rser = 1 mΩ si no se dice (medido, 26.1.1)
            linea = s.attrs.get("SpiceLine", "")
            m_rser = re.search(r"(?i)\bRser\s*=\s*(\S+)", linea)
            try:
                if m_rser is None:
                    rser = Decimal("0.001")
                elif re.fullmatch(r"0*\.?0*", m_rser.group(1)):
                    rser = Decimal(0)                # bobina ideal
                else:
                    rser = valor_spice(m_rser.group(1), "R")
            except EntradaInvalida as exc:
                problemas.append(f"{inst}: Rser {exc}")
                continue
            if m_rser:
                s.attrs["SpiceLine"] = (linea[:m_rser.start()] + linea[m_rser.end():]).strip()
        for k in ("Value2", "SpiceLine", "SpiceLine2"):
            if s.attrs.get(k, "").strip():
                ignorados.append(f"{inst}.{k} = «{s.attrs[k].strip()}»")
        pines = {pin: redes_por_pin[(inst, pin)] for pin, _p in pos}
        params = {}
        if tipo == "D":
            params = _parametros("D", "")
            nombre_m = s.attrs.get("Value", "D").strip()
            item, rs_d, otros = modelos.get(nombre_m.upper(), (None, None, []))
            if item is not None:              # modelo con nombre: el de la directiva o la biblioteca
                from academic_core.domain.circuits.circuits.biblioteca_componentes import (
                    componente_de,
                )
                params = dict(componente_de(item, inst, {"A": "a", "K": "k"}).parameters)
                params["Vt"] = Quantity(VT_27C, parse_unit("V"))    # la de LTspice (27 °C, CODATA 1998)
                if rs_d:
                    rser = rs_d                       # RS: resistencia propia en serie, como la Rser de L
                por_modelo.append(f"{inst} («{item.name}»{f', Rs = {rs_d} Ω en serie' if rs_d else ''}; "
                                  "Cjo, M, tt y lo de temperatura no se importan: solo cambian la dinámica "
                                  "o fuera de 27 °C)")
                if otros:
                    aproximados.append(f"{inst} («{item.name}»: {', '.join(otros)})")
            elif nombre_m in ("D", ""):
                # «D» es el modelo por defecto de LTspice: Is = 1e-14, N = 1, a 27 °C (TEMP y TNOM)
                params["Vt"] = Quantity(VT_27C, parse_unit("V"))
                por_defecto.append(f"{inst} (modelo «D» de LTspice: Is=1e-14, N=1, 27 °C)")
            else:
                por_defecto.append(f"{inst} (modelo «{s.attrs.get('Value', 'D')}»)")
        if rser:                        # la pieza, a una red interna; Rser/Rs, de ahí al 2.º pin
            interna = f"{inst}:rser"
            n = 1
            while f"R{n}" in refs_libres:
                n += 1
            refs_libres.add(f"R{n}")
            p1, p2 = (pin for pin, _p in pos)
            circuito.add(Component(f"R{n}", "R", Quantity(rser, parse_unit("ohm")),
                                   {"1": interna, "2": pines[p2]}))
            if tipo == "L":
                serie.append(f"{inst} → R{n} = {rser} Ω")
            pines = {p1: pines[p1], p2: interna}
        try:
            circuito.add(Component(propia, tipo, valor, pines, params,
                                   {"x": s.en[0] // 16, "y": s.en[1] // 16,
                                    "rot": {"R0": 0, "R90": 90, "R180": 180, "R270": 270,
                                            "M0": 0, "M180": 180}[s.orientacion],
                                    "ltspice_inst": inst, "ltspice_symbol": s.nombre,
                                    "ltspice_orientacion": s.orientacion}))
        except Exception as exc:  # noqa: BLE001 - referencia repetida
            problemas.append(f"{inst}: {exc}")
    if por_modelo:
        avisos.append("diodos con su modelo .model: " + ", ".join(por_modelo))
    if aproximados:
        avisos.append("aproximado: parámetros de continua que el diodo del motor no tiene (el punto de "
                      "trabajo puede no ser el de LTspice): " + ", ".join(aproximados))
    if serie:
        avisos.append("Rser de LTspice en serie con la bobina (1 mΩ si el .asc no la da), "
                      "como resistencia propia: " + ", ".join(serie))
    if renombres:
        avisos.append("referencias cambiadas (el motor pide la letra del tipo y un número): "
                      + ", ".join(renombres))
    if sin_dc:
        avisos.append("fuente sin valor DC, se toma 0 V (como SPICE): " + ", ".join(sin_dc))
    if ignorados:
        avisos.append("ignorado (el motor no lo lee del esquema): " + ", ".join(ignorados))
    if directivas:
        avisos.append("directivas no importadas: " + "; ".join(directivas))
    if por_defecto:
        avisos.append("parámetros por defecto del editor (el modelo no viene en el .asc) en: "
                      + ", ".join(por_defecto))
    if circuito.components and "0" not in circuito.nets:
        avisos.append("no hay tierra (bandera 0): el circuito no tiene nodo 0")
    if problemas and not parcial:
        raise EntradaInvalida("no se importa (falla cerrado): " + "; ".join(problemas))
    avisos = [f"fuera: {p}" for p in problemas] + avisos
    if not circuito.components:
        raise EntradaInvalida("no hay ningún componente que importar")
    return ImportacionLtspice(circuito, tuple(avisos), redes_por_pin)


__all__ = ["ImportacionLtspice", "ORIENTACIONES", "SIMBOLOS", "decodifica", "importa_ltspice",
           "lee", "redes_ltspice", "valor_spice"]


def _modelos_de(directivas, bibliotecas, avisos) -> dict:
    """Nombre en mayúsculas → ``LibItem`` de diodo, de las bibliotecas y luego de las directivas
    ``.model`` del ``.asc`` (que mandan). Con ``importa_lib`` (CI-4): lo que no convierte, con aviso."""
    from academic_core.domain.circuits.circuits.importa_lib import importa_lib
    out = {}
    fuentes = [(b, f"biblioteca {k + 1}") for k, b in enumerate(bibliotecas)]
    propias = "\n".join(d for d in directivas if d.lower().startswith(".model"))
    if propias:
        fuentes.append((propias, "directiva del .asc"))
    for texto, origen in fuentes:
        try:
            lib, inf = importa_lib(texto, origen, origen)
        except EntradaInvalida as exc:
            avisos.append(f"{origen}: no se lee ({exc})")
            continue
        rs = _rs_de(texto)
        for item in lib.items:
            if item.kind.upper() == "D":
                out[item.name.upper()] = (item, *rs.get(item.name.upper(), (Decimal(0), ["?"])))
        if inf.ignoradas and origen == "directiva del .asc":
            avisos.append("modelos del .asc no importados: " + ", ".join(str(n) for n, _m in inf.ignoradas))
    return out


def _rs_de(texto) -> dict:
    """Nombre en mayúsculas → ``RS`` (Decimal) de cada ``.model … D(…)`` del texto, con el lector de
    tarjetas de SPICE del repositorio. ``importa_lib`` no lleva RS al ``LibItem`` (lo marca aproximado)."""
    from academic_core.domain.circuits.circuits import spice as SP
    from academic_core.domain.circuits.circuits.importa_lib import decodifica
    texto = decodifica(texto) if isinstance(texto, bytes) else texto
    lector = SP.InformeSpice()
    for carta in re.findall(r"(?ims)^\s*\.model\s.*?(?=^\s*\.model\s|^\s*\.[a-z]|\Z)", texto):
        SP._lee_model(" ".join(x.strip().lstrip("+") for x in carta.splitlines() if not x.strip().startswith("*")),
                      lector)
    out = {}
    for nombre, m in lector.modelos.items():
        if str(m.get("tipo", "")).upper() != "D":
            continue
        rs = Decimal(0)
        if "RS" in m["params"]:
            try:
                rs = valor_spice(str(m["params"]["RS"]), "R")
            except EntradaInvalida:
                rs = Decimal(0)                         # Rs = 0: sin resistencia
        otros = sorted(k for k in m["params"] if k.upper() in DIODO_DC_SIN_MODELO
                       and str(m["params"][k]).strip() not in ("0", "0.0"))
        out[nombre.upper()] = (rs, otros)
    return out
