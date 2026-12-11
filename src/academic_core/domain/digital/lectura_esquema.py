# SPDX-License-Identifier: MIT
"""DL-11 corte 5: esquema de puertas dibujado → lista de puertas y expresión de cada salida.

Entrada: la geometría que da la visión (``infrastructure/vision_esquema``), ya en enteros:
marcos (rectángulo, texto del OCR, forma de cada símbolo de dentro), segmentos horizontales
y verticales, puntos de unión y anillos (burbujas). Aquí se **interpreta**:

1. **Qué es cada marco.** Símbolo IEC 60617 por su forma, no por el OCR (Tesseract no lee
   «≥»): ``&`` (un símbolo con agujeros), ``≥1`` (un ángulo y una raya debajo, y un 1),
   ``=1`` (dos rayas y un 1) y ``1``. Con una burbuja en el lado derecho, la puerta negada
   (NAND, NOR, XNOR, NOT). Un marco sin símbolo de puerta y con un nombre es un terminal.
   Si el OCR lee un símbolo de puerta distinto del de la forma, el marco queda **dudoso**.
2. **Qué se conecta con qué.** Dos segmentos se unen si se tocan en el extremo de uno de los
   dos (una «T» o un codo) o donde hay un punto de unión; dos cables que se cruzan sin punto
   **no** se unen. Un extremo junto al lado izquierdo de un marco es una entrada; junto al
   derecho (o a su burbuja), la salida.
3. **Comprobaciones** (falla cerrado: sin expresión y con el motivo): cada red con un solo
   origen, cada puerta con el número de entradas que admite, sin realimentación (solo
   combinacional), y ningún marco sin entender.

Lo leído es siempre un **borrador** que la persona revisa (§13.5): se da como texto
editable (``G1 = NAND(A, B)`` …) y lo que se confirma es ese texto (:func:`leer_lista`).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean import BoolExpr
from academic_core.domain.digital.boolean.expr import (
    Nand,
    Nor,
    Not,
    Var,
    Xnor,
    and_,
    or_,
    xor_,
)
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

TEXTOS = {
    "dd.esquema.sin_marcos": "no se ha encontrado ninguna puerta ni terminal dibujado en un rectángulo",
    "dd.esquema.marco_sin_entender": "no se entiende el rectángulo de ({x}, {y}): ni símbolo de puerta ni nombre",
    "dd.esquema.simbolo_dudoso": "el símbolo de ({x}, {y}) parece «{forma}» por su forma y el OCR leyó «{ocr}»",
    "dd.esquema.dos_origenes": "una red tiene {n} salidas que la mueven: {v}",
    "dd.esquema.sin_origen": "la entrada {pin} de {g} no está conectada a nada que la mueva",
    "dd.esquema.entradas_puerta": "{g} ({tipo}) tiene {n} entradas conectadas",
    "dd.esquema.realimentacion": "hay realimentación (un lazo entre puertas): solo se leen circuitos combinacionales",
    "dd.esquema.burbuja_entrada": "hay una burbuja de negación en una entrada de ({x}, {y}): no se admite",
    "dd.esquema.sin_salidas": "no hay ningún terminal de salida conectado",
    "dd.esquema.terminal_dos_lados": "el terminal «{t}» tiene cables a los dos lados",
    "dd.esquema.nombre_repetido": "el nombre «{t}» está dos veces",
    "dd.esquema.puerta_sin_usar": "la salida de {g} no va a ninguna parte",
    "dd.esquema.entrada_sin_usar": "la entrada «{t}» no está conectada",
    "dd.esquema.linea_mal": "línea {n}: no se entiende «{t}» (se espera «G1 = NAND(A, B)» o «Y = G1»)",
    "dd.esquema.nombre_desconocido": "línea {n}: «{t}» no es una entrada ni una puerta anterior",
    "dd.esquema.sin_lineas": "no hay ninguna línea",
    "dd.esquema.nombre_dudoso": "el nombre «{t}» se ha leído con poca seguridad ({p} %)",
    "dd.esquema.trazo_fino": "el trazo es muy fino ({g} px): una burbuja de negación no se distingue de un punto; usa una imagen con más resolución (trazo de 2 px o más)",
    "dd.esquema.variable_renombrada": "la entrada «{t}» no vale como nombre de variable: en la expresión es {v}",
}
registrar(TEXTOS)

#: tipo de puerta por símbolo IEC y burbuja de salida
TIPOS = {("&", False): "AND", ("&", True): "NAND", ("≥1", False): "OR", ("≥1", True): "NOR",
         ("=1", False): "XOR", ("=1", True): "XNOR", ("1", False): "BUF", ("1", True): "NOT"}
UNA_ENTRADA = ("BUF", "NOT")
#: trazo mínimo (px) con el que se lee: por debajo, las burbujas no se distinguen
GROSOR_MINIMO = 2

_NOMBRE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class SimboloE:
    x0: int
    ancho: int
    alto: int
    agujeros: int


@dataclass(frozen=True)
class MarcoE:
    x0: int
    y0: int
    x1: int
    y1: int
    texto: str
    confianza: int               # % entero
    simbolos: tuple[SimboloE, ...]


@dataclass(frozen=True)
class SegmentoE:
    x0: int
    y0: int
    x1: int
    y1: int


@dataclass(frozen=True)
class PuertaLeida:
    nombre: str                  # G1, G2…
    tipo: str                    # AND, NAND, … BUF, NOT
    entradas: tuple[str, ...]    # nombres de terminal o de puerta
    caja: tuple[int, int, int, int] | None = None
    dudosa: bool = False


@dataclass(frozen=True)
class LecturaEsquema:
    puertas: tuple[PuertaLeida, ...] = ()
    entradas: tuple[str, ...] = ()
    salidas: tuple[tuple[str, str], ...] = ()          # (terminal, origen)
    expresiones: tuple[tuple[str, BoolExpr], ...] = ()
    error: str | None = None
    avisos: tuple[str, ...] = ()
    dudosas: tuple[str, ...] = ()

    @property
    def revisar(self) -> bool:
        return self.error is not None or bool(self.dudosas) or bool(self.avisos)

    def texto(self) -> str:
        """Lista editable: una puerta por línea y después cada salida."""
        lineas = [f"{p.nombre} = {p.tipo}({', '.join(p.entradas)})" for p in self.puertas]
        lineas += [f"{t} = {o}" for t, o in self.salidas]
        return "\n".join(lineas)


# -- 1. qué es cada marco ---------------------------------------------------------------------

def _plana(s: SimboloE) -> bool:
    return 3 * s.alto <= s.ancho


def _es_uno(s: SimboloE) -> bool:
    return s.agujeros == 0 and s.alto >= 2 * s.ancho


def simbolo_por_forma(simbolos: Sequence[SimboloE]) -> str | None:
    """«&», «≥1», «=1», «1» o ``None``, solo por la forma de los trazos."""
    ss = sorted(simbolos, key=lambda s: s.x0)
    if len(ss) == 1 and _es_uno(ss[0]):
        return "1"
    if len(ss) == 1 and ss[0].agujeros >= 1 and not _es_uno(ss[0]):
        return "&"
    if len(ss) == 3 and _es_uno(ss[2]):
        a, b = ss[0], ss[1]
        if _plana(a) and _plana(b):
            return "=1"
        if _plana(a) != _plana(b) and min(a.ancho, b.ancho) > 0:
            angulo = b if _plana(a) else a
            if 2 * angulo.alto >= angulo.ancho:
                return "≥1"
    return None


def _simbolo_ocr(texto: str) -> str | None:
    t = texto.replace(" ", "")
    if t in ("&", "&1"):
        return "&"
    if t in ("=1",):
        return "=1"
    if t in (">1", "≥1", ">=1"):
        return "≥1"
    if t in ("1", "l", "I"):
        return "1"
    return None


# -- 2. conexiones ----------------------------------------------------------------------------

class _Union:
    def __init__(self, n: int):
        self.p = list(range(n))

    def raiz(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def une(self, a: int, b: int) -> None:
        self.p[self.raiz(a)] = self.raiz(b)


def _horizontal(s: SegmentoE) -> bool:
    return s.y0 == s.y1 and s.x1 > s.x0


def _cerca(a: int, b: int, t: int) -> bool:
    return abs(a - b) <= t


def _hay_punto(puntos, x: int, y: int) -> bool:
    return any(abs(px - x) <= r and abs(py - y) <= r for px, py, r in puntos)


def _unidos(h: SegmentoE, v: SegmentoE, puntos, t: int) -> bool:
    x, y = v.x0, h.y0
    if not (h.x0 - t <= x <= h.x1 + t and v.y0 - t <= y <= v.y1 + t):
        return False
    en_extremo = (_cerca(x, h.x0, t) or _cerca(x, h.x1, t) or _cerca(y, v.y0, t) or _cerca(y, v.y1, t))
    return en_extremo or _hay_punto(puntos, x, y)


def _redes(segmentos: Sequence[SegmentoE], puntos, t: int) -> _Union:
    u = _Union(len(segmentos))
    for i, a in enumerate(segmentos):
        for j in range(i + 1, len(segmentos)):
            b = segmentos[j]
            ha, hb = _horizontal(a), _horizontal(b)
            if ha and not hb:
                ok = _unidos(a, b, puntos, t)
            elif hb and not ha:
                ok = _unidos(b, a, puntos, t)
            elif ha:     # dos horizontales en la misma línea que se tocan
                ok = _cerca(a.y0, b.y0, t // 2) and a.x0 <= b.x1 + t and b.x0 <= a.x1 + t
            else:
                ok = _cerca(a.x0, b.x0, t // 2) and a.y0 <= b.y1 + t and b.y0 <= a.y1 + t
            if ok:
                u.une(i, j)
    return u


def _extremos(s: SegmentoE) -> tuple[tuple[int, int], tuple[int, int]]:
    return (s.x0, s.y0), (s.x1, s.y1)


# -- 3. lectura -------------------------------------------------------------------------------

def leer_esquema(marcos: Sequence[MarcoE], segmentos: Sequence[SegmentoE],
                 puntos: Sequence[tuple[int, int, int]], anillos: Sequence[tuple[int, int, int]],
                 grosor: int, *, umbral: int = 0) -> LecturaEsquema:
    """Interpreta la geometría. Un terminal cuyo nombre leyó el OCR con menos de ``umbral``
    % de confianza queda dudoso (el símbolo de una puerta lo decide la forma)."""
    g = max(1, grosor)
    t = 3 * g
    if not marcos:
        return LecturaEsquema(error=_m("dd.esquema.sin_marcos"))
    if g < GROSOR_MINIMO:
        # por debajo no se ha medido: la burbuja se cierra en un punto y no se distingue
        return LecturaEsquema(error=_m("dd.esquema.trazo_fino", g=g))
    marcos = sorted(marcos, key=lambda mc: (mc.x0, mc.y0))
    dudosas: list[str] = []
    dudosos: set[int] = set()                 # índices de marco con forma y OCR distintos
    clases: list[tuple[str, str]] = []        # ("puerta", símbolo) o ("terminal", nombre)
    for k, mc in enumerate(marcos):
        forma = simbolo_por_forma(mc.simbolos)
        ocr = _simbolo_ocr(mc.texto)
        # una letra con agujeros (A, B, D…) tiene la forma de «&»: si el OCR lee un nombre,
        # es un terminal (si el OCR se equivoca y era una puerta, tendrá cables a los dos
        # lados y la lectura falla cerrada)
        if forma == "&" and ocr is None and _NOMBRE.match(mc.texto):
            forma = None
        if forma is not None:
            # Tesseract no conoce «≥»: lee «=1» en un «≥1»; esa pareja la decide la forma
            if ocr is not None and ocr != forma and {ocr, forma} != {"=1", "≥1"}:
                dudosas.append(_m("dd.esquema.simbolo_dudoso", x=mc.x0, y=mc.y0, forma=forma, ocr=mc.texto))
                dudosos.add(k)
            clases.append(("puerta", forma))
        elif _NOMBRE.match(mc.texto) and ocr is None:
            clases.append(("terminal", mc.texto))
            if mc.confianza < umbral:
                dudosas.append(_m("dd.esquema.nombre_dudoso", t=mc.texto, p=mc.confianza))
        else:
            return LecturaEsquema(error=_m("dd.esquema.marco_sin_entender", x=mc.x0, y=mc.y0),
                                  dudosas=tuple(dudosas))
    # burbujas: a la derecha de una puerta (salida negada) o a la izquierda (no se admite)
    negada = [False] * len(marcos)
    for ax, ay, r in anillos:
        for k, mc in enumerate(marcos):
            if not mc.y0 <= ay <= mc.y1:
                continue
            if _cerca(ax, mc.x1, r + t):
                negada[k] = True
            elif _cerca(ax, mc.x0, r + t) and clases[k][0] == "puerta":
                return LecturaEsquema(error=_m("dd.esquema.burbuja_entrada", x=mc.x0, y=mc.y0))
    u = _redes(segmentos, puntos, g // 2 + 2)
    # pines: extremo de un segmento junto a un lado del marco
    entradas_de: dict[int, list[tuple[int, int]]] = {}      # marco → [(y, red)]
    salida_de: dict[int, set[int]] = {}
    for i, s in enumerate(segmentos):
        for x, y in _extremos(s):
            for k, mc in enumerate(marcos):
                if not mc.y0 - g <= y <= mc.y1 + g:
                    continue
                derecha = mc.x1 + (2 * max((r for ax, ay, r in anillos
                                             if _cerca(ax, mc.x1, r + t) and mc.y0 <= ay <= mc.y1),
                                            default=0))
                if mc.x0 - t <= x <= mc.x0 + g:
                    entradas_de.setdefault(k, []).append((y, u.raiz(i)))
                elif mc.x1 - g <= x <= derecha + t:
                    salida_de.setdefault(k, set()).add(u.raiz(i))
    # nombres
    nombres: list[str] = []
    n_puerta = 0
    vistos: set[str] = set()
    for k, (clase, valor) in enumerate(clases):
        if clase == "puerta":
            n_puerta += 1
            nombres.append(f"G{n_puerta}")
        else:
            if valor in vistos:
                return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=valor))
            vistos.add(valor)
            nombres.append(valor)
    # un terminal llamado como una puerta (G1…) haría ambigua la lista
    for clase, valor in clases:
        if clase == "terminal" and nombres.count(valor) > 1:
            return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=valor))
    # quién mueve cada red
    origen: dict[int, list[int]] = {}
    for k, redes in salida_de.items():
        for red in redes:
            origen.setdefault(red, []).append(k)
    entradas_term: list[str] = []
    salidas_term: list[tuple[str, int]] = []
    avisos: list[str] = []
    for k, (clase, valor) in enumerate(clases):
        if clase != "terminal":
            continue
        izq, der = entradas_de.get(k, []), salida_de.get(k, set())
        if izq and der:
            return LecturaEsquema(error=_m("dd.esquema.terminal_dos_lados", t=valor))
        if der:
            entradas_term.append(valor)
        elif izq:
            salidas_term.append((valor, k))
        else:
            avisos.append(_m("dd.esquema.entrada_sin_usar", t=valor))
    for red, ks in origen.items():
        if len(ks) > 1:
            return LecturaEsquema(error=_m("dd.esquema.dos_origenes", n=len(ks),
                                           v=", ".join(nombres[k] for k in ks)))

    def fuente(red: int) -> str | None:
        ks = origen.get(red)
        return nombres[ks[0]] if ks else None

    puertas: list[PuertaLeida] = []
    for k, (clase, valor) in enumerate(clases):
        if clase != "puerta":
            continue
        tipo = TIPOS[(valor, negada[k])]
        pines = sorted(entradas_de.get(k, []))
        redes_vistas: list[int] = []
        for _y, red in pines:
            if red not in redes_vistas:
                redes_vistas.append(red)
        fuentes = []
        for p, red in enumerate(redes_vistas, 1):
            f = fuente(red)
            if f is None:
                return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=p, g=nombres[k]))
            fuentes.append(f)
        n = len(fuentes)
        if (tipo in UNA_ENTRADA and n != 1) or (tipo not in UNA_ENTRADA and n < 2):
            return LecturaEsquema(error=_m("dd.esquema.entradas_puerta", g=nombres[k], tipo=tipo, n=n))
        mc = marcos[k]
        puertas.append(PuertaLeida(nombres[k], tipo, tuple(fuentes), (mc.x0, mc.y0, mc.x1, mc.y1),
                                   dudosa=k in dudosos))
    salidas = []
    for nombre, k in salidas_term:
        red = entradas_de[k][0][1]
        f = fuente(red)
        if f is None:
            return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=1, g=nombre))
        salidas.append((nombre, f))
    if not salidas:
        return LecturaEsquema(error=_m("dd.esquema.sin_salidas"), dudosas=tuple(dudosas))
    usadas = {f for p in puertas for f in p.entradas} | {f for _t, f in salidas}
    avisos += [_m("dd.esquema.puerta_sin_usar", g=p.nombre) for p in puertas if p.nombre not in usadas]
    return _con_expresiones(tuple(puertas), tuple(entradas_term), tuple(salidas), tuple(avisos),
                            tuple(dudosas))


def _variables(entradas: Sequence[str]) -> tuple[dict[str, str], list[str]]:
    """Nombre de variable de cada entrada: el suyo si vale como variable (``A``, ``x1``);
    si no (``in1``), la primera letra libre, con aviso."""
    def vale(n: str) -> bool:
        try:
            Var(n)
        except Exception:  # noqa: BLE001 — ValidationError: nombre no válido
            return False
        return True
    usados = {e for e in entradas if vale(e)}
    libres = [c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in usados]
    mapa, avisos = {}, []
    for e in entradas:
        if e in usados:
            mapa[e] = e
        elif libres:
            mapa[e] = libres.pop(0)
            avisos.append(_m("dd.esquema.variable_renombrada", t=e, v=mapa[e]))
    return mapa, avisos


def _con_expresiones(puertas, entradas, salidas, avisos, dudosas) -> LecturaEsquema:
    por_nombre = {p.nombre: p for p in puertas}
    hechas: dict[str, BoolExpr] = {}
    var, renombres = _variables(entradas)
    avisos = tuple(avisos) + tuple(renombres)

    def expr(n: str, pila: tuple[str, ...]) -> BoolExpr | None:
        if n in hechas:
            return hechas[n]
        if n in pila:
            return None
        p = por_nombre.get(n)
        if p is None:
            return Var(var.get(n, n))
        hijos = []
        for f in p.entradas:
            e = expr(f, (*pila, n))
            if e is None:
                return None
            hijos.append(e)
        e = {"AND": lambda: and_(*hijos), "OR": lambda: or_(*hijos), "XOR": lambda: xor_(*hijos),
             "NAND": lambda: Nand(*hijos), "NOR": lambda: Nor(*hijos), "XNOR": lambda: Xnor(*hijos),
             "NOT": lambda: Not(hijos[0]), "BUF": lambda: hijos[0]}[p.tipo]()
        hechas[n] = e
        return e

    exprs = []
    for t, o in salidas:
        e = expr(o, ())
        if e is None:
            return LecturaEsquema(puertas, entradas, salidas, error=_m("dd.esquema.realimentacion"),
                                  avisos=avisos, dudosas=dudosas)
        exprs.append((t, e))
    return LecturaEsquema(puertas, entradas, salidas, tuple(exprs), None, avisos, dudosas)


# -- 4. lo que se confirma: la lista escrita --------------------------------------------------

_LINEA_PUERTA = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*=\s*([A-Za-z]+)\s*\(\s*([^)]*)\)\s*$")
_LINEA_SALIDA = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*=\s*([A-Za-z][A-Za-z0-9_]*)\s*$")


def leer_lista(texto: str) -> LecturaEsquema:
    """La lista revisada (``G1 = NAND(A, B)``, ``Y = G1``) → puertas, salidas y expresiones.
    Un nombre que no es una puerta definida antes es una entrada."""
    puertas: list[PuertaLeida] = []
    salidas: list[tuple[str, str]] = []
    definidas: set[str] = set()
    entradas: list[str] = []
    salidas_vistas: set[str] = set()
    lineas = [ln for ln in texto.splitlines() if ln.strip()]
    if not lineas:
        return LecturaEsquema(error=_m("dd.esquema.sin_lineas"))
    for n, ln in enumerate(lineas, 1):
        mp = _LINEA_PUERTA.match(ln)
        ms = _LINEA_SALIDA.match(ln)
        if mp:
            nombre, tipo, args = mp.group(1), mp.group(2).upper(), mp.group(3)
            fs = tuple(a.strip() for a in args.split(",") if a.strip())
            if tipo not in {*TIPOS.values()} or not all(_NOMBRE.match(f) for f in fs):
                return LecturaEsquema(error=_m("dd.esquema.linea_mal", n=n, t=ln.strip()))
            if (tipo in UNA_ENTRADA and len(fs) != 1) or (tipo not in UNA_ENTRADA and len(fs) < 2):
                return LecturaEsquema(error=_m("dd.esquema.entradas_puerta", g=nombre, tipo=tipo, n=len(fs)))
            for f in fs:
                if f not in definidas and f not in entradas:
                    entradas.append(f)
            if nombre in definidas or nombre in salidas_vistas:
                return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=nombre))
            puertas.append(PuertaLeida(nombre, tipo, fs))
            definidas.add(nombre)
        elif ms:
            o = ms.group(2)
            if o not in definidas and o not in entradas:
                return LecturaEsquema(error=_m("dd.esquema.nombre_desconocido", n=n, t=o))
            if ms.group(1) in definidas or ms.group(1) in salidas_vistas:
                return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=ms.group(1)))
            salidas_vistas.add(ms.group(1))
            salidas.append((ms.group(1), o))
        else:
            return LecturaEsquema(error=_m("dd.esquema.linea_mal", n=n, t=ln.strip()))
    if not salidas:
        return LecturaEsquema(error=_m("dd.esquema.sin_salidas"))
    entradas = [e for e in entradas if e not in definidas]
    for t, _o in salidas:
        if t in entradas:
            return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=t))
    return _con_expresiones(tuple(puertas), tuple(entradas), tuple(salidas), (), ())
