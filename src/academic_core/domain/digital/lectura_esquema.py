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
   **Puertas de forma distintiva (ANSI/IEEE 91, corte 6).** La visión da la forma de cada
   región cerrada en enteros (perfil de alturas por columnas, fondo cóncavo, arco detrás);
   :func:`simbolo_por_perfil` la clasifica: AND (fondo recto, techo plano y frente curvo),
   OR (fondo cóncavo y punta), XOR (la OR con el arco detrás), NOT/buffer (triángulo). Solo
   dibujadas de izquierda a derecha. **Rótulos**: un nombre suelto (sin recuadro) al lado del
   extremo libre de un cable es un terminal; con una raya encima (``Ā``) la entrada llega
   negada y se lee como ``NOT(A)``; un mismo nombre de entrada puede repetirse.
3. **Comprobaciones** (falla cerrado: sin expresión y con el motivo): cada red con un solo
   origen, cada puerta con el número de entradas que admite y ningún marco sin entender.
4. **Memoria** (2026-12-12): biestables D, T, JK, SR y latch D en caja, y lazos de puertas
   cortados en un solo punto (latches; el SR de dos NOR o dos NAND cruzadas se nombra). Cada
   uno es una variable de estado con su ecuación ``Q⁺`` (:class:`EstadoLeido`); un lazo que
   oscila o que no se corta en un punto falla cerrado. Multiplexores 2:1, 4:1 y 8:1 con «MUX»
   se expanden a puertas.

Lo leído es siempre un **borrador** que la persona revisa (§13.5): se da como texto
editable (``G1 = NAND(A, B)`` …) y lo que se confirma es ese texto (:func:`leer_lista`).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations, product

from academic_core.domain.digital.boolean import BoolExpr
from academic_core.domain.digital.boolean.expr import (
    Const,
    Nand,
    Nor,
    Not,
    Var,
    Xnor,
    and_,
    evaluate,
    or_,
    to_text,
    variables,
    xor_,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar

TEXTOS = {
    "dd.esquema.sin_esquema_en_pagina": "no se ha encontrado en la página ninguna zona con puertas",
    "dd.esquema.varios_esquemas": "hay {n} zonas con puertas en la página: recorta la que quieras leer",
    "dd.esquema.sin_marcos": "no se ha encontrado ninguna puerta (ni en rectángulo ni de forma distintiva) ni terminal",
    "dd.esquema.cuerpo_sin_entender": "no se entiende la forma de ({x}, {y}): no es una puerta AND, OR, XOR ni NOT",
    "dd.esquema.pin_sin_nombre": "el pin de ({x}, {y}) no tiene un único nombre encima",
    "dd.esquema.mux_pines": "el multiplexor de ({x}, {y}) tiene {n} entradas de datos con cable; se esperaban 2, 4 u 8 y una selección por bit",
    "dd.esquema.demux_pines": "el desmultiplexor de ({x}, {y}) tiene {n} entradas y {m} salidas con cable; se esperaba 1 entrada, 2, 4 u 8 salidas y una selección por bit",
    "dd.esquema.demux_leido": "{g} es un desmultiplexor 1:{m} leído como puertas: entrada {d}, selecciones {s} (de más a menos peso); salidas {sal}",
    "dd.esquema.mux_leido_n": "{g} es un multiplexor {n}:1 leído como puertas: las entradas de datos, de arriba abajo (de 0 a {u}), son {d}; las selecciones, de izquierda a derecha y de más a menos peso, son {s}; comprueba el orden en el dibujo",
    "dd.esquema.mux_leido": "{g} es un multiplexor 2:1 leído como puertas: la entrada 0 (arriba) es {d0}, la 1 (abajo) es {d1} y la selección es {s}; comprueba el orden en el dibujo",
    "dd.esquema.bloque_msi": "hay un bloque «{t}» en ({x}, {y}): el lector de esquemas solo entiende puertas, no bloques MSI",
    "dd.esquema.rotulo_sin_entender": "no se entiende el nombre «{t}» de ({x}, {y})",
    "dd.esquema.entrada_negada": "la entrada «{t}» lleva una raya encima: se lee como NOT({t})",
    "dd.esquema.salida_negada": "la salida «{t}» lleva una raya encima: no se admite",
    "dd.esquema.dos_nombres_red": "una red tiene dos nombres de entrada distintos: {v}",
    "dd.esquema.salida_dudosa": "a la salida de la puerta de ({x}, {y}) hay algo que no es un cable ni una burbuja clara: no se sabe si está negada",
    "dd.esquema.terminal_varios_cables": "al terminal «{t}» llegan {n} cables distintos",
    "dd.esquema.marco_sin_entender": "no se entiende el rectángulo de ({x}, {y}): ni símbolo de puerta ni nombre",
    "dd.esquema.simbolo_dudoso": "el símbolo de ({x}, {y}) parece «{forma}» por su forma y el OCR leyó «{ocr}»",
    "dd.esquema.dos_origenes": "una red tiene {n} salidas que la mueven: {v}",
    "dd.esquema.sin_origen": "la entrada {pin} de {g} no está conectada a nada que la mueva",
    "dd.esquema.entradas_puerta": "{g} ({tipo}) tiene {n} entradas conectadas",
    "dd.esquema.realimentacion": "hay realimentación (un lazo entre puertas) que no se puede leer",
    "dd.esquema.lazo_sin_corte": "hay un lazo entre puertas ({v}) que no se corta en un solo punto: no se lee como latch",
    "dd.esquema.lazo_oscila": "el lazo de {g} no tiene ningún estado estable con {asig}: oscila, no es un latch",
    "dd.esquema.lazo_grande": "el lazo de {g} depende de {n} variables: solo se comprueba con {max} o menos",
    "dd.esquema.lazo_leido": "{g} cierra un lazo ({v}): su salida es la variable de estado {q}; lectura asíncrona (las carreras y los azares se analizan aparte, abajo)",
    "dd.esquema.latch_sr_nor": "{a} y {b} son dos NOR cruzadas: un latch SR con S = {s}, R = {r} y Q = {q} (S = R = 1 está prohibido)",
    "dd.esquema.latch_sr_nand": "{a} y {b} son dos NAND cruzadas: un latch S'R' (activo a 0) con S' = {s}, R' = {r} y Q = {q} (S' = R' = 0 está prohibido)",
    "dd.esquema.biestable_leido": "{g} es un biestable {t}: sus entradas, de arriba abajo, se leen como {pines}; comprueba el orden en el dibujo",
    "dd.esquema.biestable_pines": "el biestable {g} ({t}) tiene {n} entradas con cable; se esperaban {m}",
    "dd.esquema.biestable_salidas": "el biestable {g} tiene {n} salidas con cable; se esperaban Q y, si acaso, Q' debajo",
    "dd.esquema.sr_prohibido": "{g} es un biestable SR: S = R = 1 está prohibido y la ecuación Q⁺ = S + R'·Q no lo dice",
    "dd.esquema.ecuaciones_estado": "tiene memoria; ecuaciones de estado siguiente: {e}",
    "dd.esquema.latch_d_sin_editor": "{g} es un latch D: el editor no tiene latches por nivel; no se abre en el editor",
    "dd.esquema.trazo_cruzado": "hay un trazo en ({x}, {y}) que cruza un cable y no va a ninguna puerta ni terminal: puede ser una puerta pequeña que no se ha reconocido",
    "dd.esquema.burbuja_entrada": "hay una burbuja de negación en una entrada, en ({x}, {y}), a la que no llega ningún cable",
    "dd.esquema.sin_salidas": "no hay ningún terminal de salida conectado",
    "dd.esquema.salida_sin_nombre": "la salida de {g} no tiene nombre (un cable suelto a la derecha): se llama {t}",
    "dd.esquema.terminal_dos_lados": "el terminal «{t}» tiene cables a los dos lados",
    "dd.esquema.nombre_repetido": "el nombre «{t}» está dos veces",
    "dd.esquema.puerta_sin_usar": "la salida de {g} no va a ninguna parte",
    "dd.esquema.entrada_sin_usar": "la entrada «{t}» no está conectada",
    "dd.esquema.rotulo_suelto": "el rótulo «{t}» no está junto a ningún cable conectado: se ignora",
    "dd.esquema.linea_mal": "línea {n}: no se entiende «{t}» (se espera «G1 = NAND(A, B)» o «Y = G1»)",
    "dd.esquema.nombre_desconocido": "línea {n}: «{t}» no es una entrada ni una puerta anterior",
    "dd.esquema.sin_lineas": "no hay ninguna línea",
    "dd.esquema.nombre_dudoso": "el nombre «{t}» se ha leído con poca seguridad ({p} %)",
    "dd.esquema.trazo_fino": "el trazo es muy fino ({g} px): una burbuja de negación no se distingue de un punto; usa una imagen con más resolución (trazo de 2 px o más)",
    "dd.esquema.biestable_asincronas": "{g}: entradas asíncronas (activas a 0) PRE' = {p} y CLR' = {c}: ponen Q a 1 o a 0 sin esperar al reloj",
    "dd.esquema.asincrona_sola": "{g} solo tiene {t} dibujada: la otra entrada asíncrona queda a 1 (inactiva)",
    "dd.esquema.asincrona_sin_cable": "{g} nombra {t} dentro de la caja pero no tiene cable para ello: queda inactiva",
    "dd.esquema.asincronas_dos": "el biestable {g} tiene {n} cables arriba o abajo para {t}: se esperaba uno",
    "dd.esquema.asincrona_latch": "el latch {g} lleva entradas asíncronas: no se admite",
    "dd.esquema.orden_convencion": "{g}: el dibujo no nombra sus pines; el orden se toma por convención ({t}): compruébalo",
    "dd.esquema.orden_libro": "{g}: se han leído los nombres de los pines pero no su altura; el orden de arriba abajo se toma como en los libros ({t}): compruébalo",
    "dd.esquema.orden_leido": "{g}: el orden de los pines se ha leído de sus nombres en el dibujo ({t})",
    "dd.esquema.mux_codigos": "el multiplexor de ({x}, {y}) tiene rótulos de entrada que no son los códigos 0 a {u}: {v}",
    "dd.esquema.decodificador_leido": "{g} es un decodificador {n}:{m} leído como puertas: entradas {a} (de más a menos peso); salidas {s}",
    "dd.esquema.decodificador_pines": "el decodificador de ({x}, {y}) tiene {n} entradas y {m} salidas con cable; se esperaban n y 2ⁿ (n = 1, 2 o 3)",
    "dd.esquema.decodificador_negado": "el decodificador de ({x}, {y}) tiene burbujas en las salidas (activas a 0): no se admite",
    "dd.esquema.letra_o": "la entrada «O» puede ser la letra O o la constante 0 (el OCR no las distingue): se lee como la letra; si es un 0, corrígelo en la lista",
    "dd.esquema.constante": "la entrada {t} es una constante",
    "dd.esquema.riesgos_sin_problema": "lazo analizado para cualquier retardo de puerta (modelo binario, todos los órdenes): desde los {n} estados estables, cambiando hasta {k} entrada(s) a la vez, no hay carreras críticas, oscilaciones ni azares en las salidas",
    "dd.esquema.riesgos_biestables": "hay biestables (solo se analizan lazos entre puertas)",
    "dd.esquema.riesgos_grande": "{n} entradas y {p} puertas (tope {me} y {mp})",
    "dd.esquema.w.datos": "datos",
    "dd.esquema.w.selecciones": "selecciones",
    "dd.esquema.w.entradas": "entradas",
    "dd.esquema.w.salidas": "salidas",
    "dd.esquema.w.conv_datos": "datos: 0 arriba",
    "dd.esquema.w.conv_selecciones": "selecciones: de izquierda a derecha, de más a menos peso",
    "dd.esquema.w.conv_entradas": "entradas: de arriba abajo, de más a menos peso",
    "dd.esquema.w.conv_salidas": "salidas: la 0 arriba",
    "dd.esquema.riesgo_carrera": "carrera crítica: desde {desde}, si cambian {c} a la vez, {r} puede acabar en {f} según los retardos",
    "dd.esquema.riesgo_oscila": "oscilación posible: desde {desde}, si cambian {c} a la vez, {r} puede oscilar según los retardos",
    "dd.esquema.riesgo_azar": "azar {tipo}: desde {desde}, si cambia(n) {c}, la salida {r} puede dar hasta {n} cambios antes de quedarse en {f}",
    "dd.esquema.riesgos_mas": "y {n} transiciones más con algún problema",
    "dd.esquema.riesgos_sin_analizar": "no se han analizado carreras ni azares del lazo: {t}",
    "dd.esquema.riesgos_tiempos": "los tiempos (retardos de cada puerta) no se leen del dibujo: el análisis vale para cualquier retardo",
    "dd.esquema.variable_renombrada": "la entrada «{t}» no vale como nombre de variable: en la expresión es {v}",
}
registrar(TEXTOS)

#: tipo de puerta por símbolo IEC y burbuja de salida
TIPOS = {("&", False): "AND", ("&", True): "NAND", ("≥1", False): "OR", ("≥1", True): "NOR",
         ("=1", False): "XOR", ("=1", True): "XNOR", ("1", False): "BUF", ("1", True): "NOT"}
UNA_ENTRADA = ("BUF", "NOT")
#: elementos con memoria: pines de datos en orden y, después, el reloj (biestables por
#: flanco ascendente, como los del editor, DL-8) o la habilitación G (latch D, por nivel).
#: Un reloj con burbuja (flanco descendente) se lee como NOT del reloj: el flanco de bajada
#: de CLK es el de subida de CLK'
BIESTABLES = {"DFF": ("D",), "TFF": ("T",), "JKFF": ("J", "K"), "SRFF": ("S", "R"), "DLATCH": ("D",)}
#: constantes que pueden ir en una entrada (rótulo «0»/«1» o el nombre en la lista)
CONSTANTES = ("0", "1")
#: tope del análisis de carreras de un lazo (entradas y puertas)
MAX_ENTRADAS_RIESGOS = 6
MAX_PUERTAS_RIESGOS = 24
#: variables que se recorren para ver que un lazo tiene estado estable (2^n asignaciones)
MAX_VARIABLES_LAZO = 12
#: trazo mínimo (px) con el que se lee: por debajo, las burbujas no se distinguen
GROSOR_MINIMO = 2

_NOMBRE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
#: un rótulo: el nombre y, si acaso, sus argumentos («F(A,B,C,D)», «H(A,B)»)
_ROTULO = re.compile(r"^([A-Za-z][A-Za-z0-9_]*'?)(\([A-Za-z0-9_,]*\))?$")
#: columnas del perfil, en milésimas del ancho (las mismas que mide la visión)
FRACCIONES = (30, 100, 200, 300, 400, 500, 600, 700, 800, 900, 970)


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
class FormaE:
    """Forma de una región cerrada, en milésimas (ver ``vision_esquema.Forma``)."""
    ancho: int
    alto: int
    perfil: tuple[int, ...]
    centros: tuple[int, ...]
    tramos: int
    fondo: int


@dataclass(frozen=True)
class CuerpoE:
    x0: int
    y0: int
    x1: int
    y1: int
    forma: FormaE
    arco: bool
    salida_alta: int = 0         # px de tinta junto a la punta sin burbuja reconocida
    giro: str = ""               # "" (izq→der) o "abajo" (arriba→abajo)


@dataclass(frozen=True)
class RotuloE:
    x0: int
    y0: int
    x1: int
    y1: int
    texto: str
    confianza: int               # % entero
    raya: bool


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
class EstadoLeido:
    """Una variable de estado: la salida Q de un biestable o el punto donde se corta un lazo
    entre puertas. ``siguiente`` es Q⁺ en función de las entradas y de los estados."""
    nombre: str
    clase: str                   # DFF, TFF, JKFF, SRFF, DLATCH, LATCH_SR_NOR, LATCH_SR_NAND, LAZO
    siguiente: BoolExpr
    reloj: BoolExpr | None = None      # biestable por flanco: la señal cuyo flanco de subida cuenta
    elemento: str = ""                 # la puerta o el biestable de la lista
    #: entradas asíncronas (activas a 0): la señal que llega a PRE' y a CLR'
    pre: BoolExpr | None = None
    clr: BoolExpr | None = None


@dataclass(frozen=True)
class LecturaEsquema:
    puertas: tuple[PuertaLeida, ...] = ()
    entradas: tuple[str, ...] = ()
    salidas: tuple[tuple[str, str], ...] = ()          # (terminal, origen)
    expresiones: tuple[tuple[str, BoolExpr], ...] = ()
    error: str | None = None
    avisos: tuple[str, ...] = ()
    dudosas: tuple[str, ...] = ()
    #: con memoria (biestables o lazos): las expresiones de salida dependen de estos estados
    estados: tuple[EstadoLeido, ...] = ()
    #: lazos entre puertas: problemas de transición hallados para cualquier retardo
    #: (clase «carrera», «oscilación», «estático», «dinámico»; estado de partida; entradas
    #: que cambian; red afectada)
    riesgos: tuple[tuple[str, str, str, str], ...] = ()

    @property
    def secuencial(self) -> bool:
        return bool(self.estados)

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


def _decrece(p: Sequence[int], desde: int, tol: int = 30) -> bool:
    return all(p[i + 1] <= p[i] + tol for i in range(desde, len(p) - 1))


def _recta(p: Sequence[int], tol: int, desde: int, hasta: int, inicio: int = 0) -> bool:
    """¿Baja ``p`` en línea recta (mínimos cuadrados, en enteros) de ``desde`` o más en la
    primera columna a ``hasta`` o menos en la última, sin apartarse más de ``tol``? La recta
    ajustada y no la que pasa por la primera columna: en un triángulo pequeño (16 px, medido
    en UW CSE 369) el fondo y la punta se comen un píxel de trazo cada uno. ``inicio``: la
    primera columna que cuenta."""
    p, xs = p[inicio:], FRACCIONES[inicio:]
    n = len(p)
    sx, sy = sum(xs), sum(p)
    sxx, sxy = sum(x * x for x in xs), sum(x * y for x, y in zip(xs, p))
    den = n * sxx - sx * sx
    num = n * sxy - sx * sy
    if den <= 0 or num >= 0:
        return False
    nd = n * den

    def ajuste(x: int) -> int:            # valor de la recta en x, por n·den
        return sy * den - num * sx + num * x * n
    if ajuste(xs[0]) < desde * nd or ajuste(xs[-1]) > hasta * nd:
        return False
    return all(abs(y * nd - ajuste(x)) <= tol * nd for x, y in zip(xs, p))


def simbolo_por_perfil(f: FormaE, arco: bool = False) -> str | None:
    """«&», «≥1», «=1», «1» o ``None`` por la forma de una región cerrada de una puerta
    ANSI dibujada de izquierda a derecha (umbrales medidos en los dibujos de la app, en MIT
    6.004 y en una tabla de símbolos; documentados en la matriz DL-11 §1.6)."""
    p, c = f.perfil, f.centros
    if len(p) != len(FRACCIONES) or len(c) != len(FRACCIONES) or f.alto <= 0:
        return None
    if abs(c[-1] - 500) > 120 or abs(c[len(c) // 2] - 500) > 120:
        return None                       # la punta y el centro, a media altura
    if f.fondo <= 80 and c[0] >= 560 and min(p[1:5]) >= 900 and p[-1] <= 560 and _decrece(p, 4) \
            and p[-2] < p[-3] - 50 and p[-1] < p[-2] - 50:
        return "&"     # dorso casi plano con la esquina comida a mano (medido: AND de img-006, fondo 39-69; una OR impresa no llena las columnas 1-4)
    if f.fondo <= 40:
        pico = max(range(len(p)), key=lambda i: (p[i], -i))
        if (p[0] >= 750 or (p[0] >= 500 and c[0] >= 650)) and min(p[1:5]) >= 850 \
                and p[-1] <= 560 and _decrece(p, 4) \
                and p[-2] < p[-3] - 50 and p[-1] < p[-2] - 50:
            return "&"                    # techo plano y frente curvo (el pico va al fondo: un triangulo gordo lo tiene en la columna 3)
        tol = 120 + 1000 // f.alto
        if _recta(p, tol, 700, 400) or (pico <= 2 and p[0] >= 700 and _recta(p, tol, 850, 400, pico)):
            # triángulo; en uno pequeño, el trazo gordo rellena las esquinas agudas del
            # fondo y el hueco crece hasta la segunda o tercera columna antes de bajar en
            # recta (medido: 20 × 18 px en UW CSE 369, Sp24)
            return "1"
        return None
    if 50 <= f.fondo <= 400 and min(p[2:6]) >= 200 and p[-1] <= 450 and _decrece(p, 5) \
            and p[-2] <= p[-4] - 100:
        return "=1" if arco else "≥1"     # fondo cóncavo y punta
    return None


#: lo que puede decir dentro de la caja de un biestable: el nombre del editor (DL-8) o los
#: nombres de los pines (también los IEC 60617: «1D», «C1»)
_BIESTABLE_EDITOR = {"DFF": "DFF", "TFF": "TFF", "JKFF": "JKFF", "SRFF": "SRFF"}
_PIN_DATO = {"D": "D", "1D": "D", "T": "T", "1T": "T", "J": "J", "1J": "J", "K": "K", "1K": "K",
             "S": "S", "1S": "S", "R": "R", "1R": "R",
             **{f"{p}{i}": p for p in "DTJK" for i in range(8)}}
_PIN_RELOJ = frozenset({"CLK", "CK", "CP", "C", "C1", ">", "^", "CLOCK"})
_PIN_HABILITA = frozenset({"G", "EN", "E"})
_PIN_Q = frozenset({"Q", "Q'", "QN", "/Q", "~Q", "NQ", "Q̄"})
_PIN_Q_NUM=re.compile("^Q[0-9A-Z]*'?$")
#: entradas asíncronas (7474, 74112…): puesta a 1 y puesta a 0; con «'», «/» o «~» van
#: activas a 0
_PIN_PRE = frozenset({"PRE", "PR", "SET", "SD", "PRESET"})
_PIN_CLR = frozenset({"CLR", "CL", "CLEAR", "RST", "RESET", "RD"})


def pin_asincrono(palabra: str) -> str | None:
    """«PRE» o «CLR» con «'» si la palabra la nombra activa a 0 (``PRE'``, ``/CLR``,
    ``~RST``); ``None`` si no es una entrada asíncrona."""
    w = palabra.upper()
    neg = w.endswith("'") or w[:1] in ("/", "~")
    w = w.strip("'/~")
    nombre = "PRE" if w in _PIN_PRE else "CLR" if w in _PIN_CLR else None
    return None if nombre is None else nombre + ("'" if neg else "")


def biestable_por_texto(texto: str) -> tuple[str, tuple[str, ...]] | None:
    """(tipo, nombres de las entradas de arriba abajo) si el texto de una caja es el de un
    biestable; ``None`` si no lo es o si alguna palabra no se entiende. Con los nombres de
    los pines hace falta una salida Q y, para D y SR, el reloj o la habilitación (si no, un
    latch y un biestable por flanco no se distinguen). El orden de las entradas es el de los
    libros (J, reloj, K) y el del editor de esta app con su nombre (J, K, reloj)."""
    t = texto.upper().replace("|", " ").strip()
    if t in _BIESTABLE_EDITOR:
        tipo = _BIESTABLE_EDITOR[t]
        return tipo, (*BIESTABLES[tipo], "CLK")
    todas = t.split()
    asincronas = tuple(a for a in (pin_asincrono(w) for w in todas) if a is not None)
    if len({a.rstrip("'") for a in asincronas}) != len(asincronas):
        return None                       # dos PRE o dos CLR
    palabras = [w for w in todas if pin_asincrono(w) is None]
    # en escaneos de bajo contraste la cola corta de «Q» se funde con el lazo y el OCR lee
    # «O» o «0»; solo se admite como «Q» si ya hay reloj y algún pin de dato y no hay otra «Q»
    if (not any(w in _PIN_Q or _PIN_Q_NUM.fullmatch(w) for w in palabras)
            and any(w in _PIN_RELOJ for w in palabras)
            and any(w in _PIN_DATO for w in palabras)
            and sum(1 for w in palabras if w in ("O", "0")) == 1):
        palabras = ["Q" if w in ("O", "0") else w for w in palabras]
    if not palabras or not all(w in _PIN_DATO or w in _PIN_RELOJ or w in _PIN_HABILITA or w in _PIN_Q
                               or _PIN_Q_NUM.fullmatch(w) for w in palabras):
        return None
    if asincronas:
        bi = biestable_por_texto(" ".join(palabras))
        return None if bi is None else (bi[0], (*bi[1], *asincronas))
    datos = {_PIN_DATO[w] for w in palabras if w in _PIN_DATO}
    reloj = any(w in _PIN_RELOJ for w in palabras)
    habilita = any(w in _PIN_HABILITA for w in palabras)
    if not any(w in _PIN_Q or _PIN_Q_NUM.fullmatch(w) for w in palabras) or reloj and habilita:
        return None
    if datos == {"J", "K"} and not habilita:
        return "JKFF", ("J", "CLK", "K")
    if datos == {"T"} and not habilita:
        return "TFF", ("T", "CLK")
    if datos == {"S", "R"} and reloj:
        return "SRFF", ("S", "CLK", "R")
    if datos == {"D", "R"} and reloj:
        # una R a secas junto a un D (sin una S que la haga dato de un SR) es el reset
        # asincrono del DFF (simbolo IEC; medido en el Exercici 3.1 de ETSETB, res. 16)
        return "DFF", ("D", "CLK", "CLR")
    if datos == {"D", "S"} and reloj:
        # una S a secas junto a un D es el preset (Set) asíncrono del DFF (p. ej. estado
        # inicial one-hot en ETSETB Tema 3 T3-26)
        return "DFF", ("D", "CLK", "PRE")
    if datos == {"D", "S", "R"} and reloj:
        return "DFF", ("D", "CLK", "PRE", "CLR")
    if datos == {"D"} and reloj:
        return "DFF", ("D", "CLK")
    if datos == {"D"} and habilita:
        return "DLATCH", ("D", "G")
    return None


def pines_por_filas(texto: str) -> tuple[str, ...] | None:
    """Los pines de entrada de un biestable en el orden de las filas del texto («D Q | > |
    CLR'», filas separadas por «|», de arriba abajo, como las da la lectura letra a letra):
    primero los de la izquierda (datos, reloj, habilitación) y detrás las asíncronas, la de
    más arriba primero. ``None`` si el texto no viene por filas o una fila tiene dos pines de
    entrada (no se sabe cuál va más arriba)."""
    if "|" not in texto:
        return None
    _datos_todas = {w for fila in texto.upper().split("|") for w in fila.split() if w in _PIN_DATO}
    r_es_reset = "D" in _datos_todas and "R" in _datos_todas and "S" not in _datos_todas
    izq: list[str] = []
    asin: list[str] = []
    for fila in texto.upper().split("|"):
        en_fila = []
        for w in fila.split():
            a = pin_asincrono(w)
            if a is not None:
                asin.append(a)
            elif w == "R" and r_es_reset:
                asin.append("CLR")
            elif w in _PIN_DATO:
                en_fila.append(_PIN_DATO[w])
            elif w in _PIN_RELOJ:
                en_fila.append("CLK")
            elif w in _PIN_HABILITA:
                en_fila.append("G")
        if len(en_fila) > 1:
            return None
        izq += en_fila
    return (*izq, *asin)


_DEC_TITULO = re.compile(r"^(?:DEC|DECOD|DECODER|DECODIFICADOR|([123])\s?[:X×-]\s?([248]))$")
#: el nombre de una entrada de selección dentro de la caja: A1, S0, I2… (el OCR lee «1» como
#: «L», «l» o «I», y «0» como «O»)
_DEC_ENTRADA = re.compile(r"^[ASIX]([0-2LIO])$")
_DEC_SALIDA = re.compile(r"^(?:[DYO]?)([0-7])$")


def decodificador_por_texto(texto: str):
    """Si el texto de una caja es el de un decodificador («DEC», «2:4», «3x8»…, con o sin
    los nombres de sus pines): ``(n, entradas, salidas)`` con ``n`` el número de entradas si
    el título lo dice (si no, ``None``), ``entradas`` el peso de cada entrada de arriba abajo
    y ``salidas`` el número de cada salida de arriba abajo, leídos de los nombres por filas
    (``None`` si no se leen todos). ``None`` si no es un decodificador."""
    filas = [f.split() for f in texto.upper().split("|")]
    palabras = [w for f in filas for w in f]
    if not palabras:
        return None
    # el titulo en tres palabras se funde en una (medido: OCR de LSU a 300 ppp)
    fundidas = []
    i = 0
    while i < len(palabras):
        w = palabras[i]
        if (i + 2 < len(palabras) and len(w) == 1 and w.isdigit() and palabras[i + 1] in ("X", "×", ":", "-")
                and len(palabras[i + 2]) == 1 and palabras[i + 2].isdigit()):
            fundidas.append(w + palabras[i + 1] + palabras[i + 2])
            i += 3
        elif (i + 1 < len(palabras) and len(w) == 2 and w[0].isdigit() and w[1] in "X×:-"
                and len(palabras[i + 1]) == 1 and palabras[i + 1].isdigit()):
            fundidas.append(w + palabras[i + 1])
            i += 2
        elif (i + 1 < len(palabras) and len(w) == 1 and w.isdigit() and len(palabras[i + 1]) == 2
                and palabras[i + 1][0] in "X×:-" and palabras[i + 1][1].isdigit()):
            fundidas.append(w + palabras[i + 1])
            i += 2
        else:
            fundidas.append(w)
            i += 1
    palabras = fundidas
    # el título solo, leído sin los dos puntos («24»): también vale
    if len(palabras) == 1 and palabras[0] in ("12", "24", "38"):
        return int(palabras[0][0]), None, None, False
    n = None
    titulo = False
    con_en = False
    entradas: list[int] = []
    salidas: list[int] = []
    for w in palabras:
        mt = _DEC_TITULO.match(w)
        if mt:
            if not titulo:
                titulo = True
                if mt.group(1):
                    n = int(mt.group(1))
                    if 2 ** n != int(mt.group(2)):
                        return None
            continue
        if w in ("EN", "ENABLE"):
            con_en = True
            continue
        if w == "MSB":
            entradas.append(99)
            continue
        if w in ("LSB", "ISB"):
            entradas.append(0)
            continue
        me = _DEC_ENTRADA.match(w)
        ms = _DEC_SALIDA.match(w)
        if me:
            entradas.append({"L": 1, "I": 1, "O": 0}.get(me.group(1)) if not me.group(1).isdigit()
                            else int(me.group(1)))
        elif ms:
            salidas.append(int(ms.group(1)))
        else:
            return None
    if not titulo:
        return None
    if n is not None:
        entradas = [n - 1 if e == 99 else e for e in entradas]
    ent = tuple(entradas) if entradas and sorted(entradas) == list(range(len(entradas))) else None
    sal = tuple(salidas) if salidas and sorted(salidas) == list(range(len(salidas))) else None
    # con el título diciendo n, unos nombres que no son todos se quedan sin leer
    if n is not None and ent and len(ent) != n:
        ent = None
    if n is not None and sal and len(sal) != 2 ** n:
        sal = None
    return n, ent, sal, con_en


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
        self.arcos: set[int] = set()      # trozos del arco de un salto (no son cables)

    def raiz(self, i: int) -> int:
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def une(self, a: int, b: int) -> None:
        self.p[self.raiz(a)] = self.raiz(b)


def _horizontal(s: SegmentoE) -> bool:
    return s.y0 == s.y1 and s.x1 > s.x0


def _diagonal(s: SegmentoE) -> bool:
    return s.x0 != s.x1 and s.y0 != s.y1


def _cerca(a: int, b: int, t: int) -> bool:
    return abs(a - b) <= t


def _hay_punto(puntos, x: int, y: int, t: int = 0) -> bool:
    return any(abs(px - x) <= r + t and abs(py - y) <= r + t for px, py, r in puntos)


def _unidos(h: SegmentoE, v: SegmentoE, puntos, t: int, rebasa: tuple[int, int, int, int] = (0, 0, 0, 0),
          ancha: bool = False) -> bool:
    """Una «T» o un codo: el extremo de uno toca al otro. ``rebasa``: cuánto puede pasarse
    cada extremo (izquierdo y derecho de ``h``, de arriba y de abajo de ``v``): un punto de
    unión que la visión no reconoció alarga el tramo (medido en MIT 6.004 con un punto
    pequeño); solo se da a un extremo **libre**, que no acaba en otro cable."""
    x, y = v.x0, h.y0
    # si hay un punto de unión en (x, y), el propio punto puede recortar el arranque del tramo
    # hasta r + t píxeles (medido: punto (224, 202, r=7) en ETSETB 3.1, res. 16)
    r_pto = max((r for px, py, r in puntos if abs(px - x) <= r + t and abs(py - y) <= r + t), default=0)
    # la puerta solo se ensancha en los extremos libres (rebasa > 0): un extremo que ya
    # acaba en otro cable no puede rebasar hacia un tercero (medido en el test de hueco)
    ext = [max(t, r_pto + t if r_pto else 0),
           max(t, rebasa[1], r_pto + t if r_pto else 0) + (2 * t if ancha and rebasa[1] > 0 else 0),
           max(t, rebasa[2], r_pto + t if r_pto else 0) + (2 * t if ancha and rebasa[2] > 0 else 0),
           max(t, r_pto + t if r_pto else 0)]
    if not (h.x0 - ext[0] <= x <= h.x1 + ext[1] and v.y0 - ext[2] <= y <= v.y1 + ext[3]):
        return False
    r0, r1, r2, r3 = (max(t, r) for r in rebasa)
    en_extremo = (h.x0 - max(t, r0) <= x <= h.x0 + r0 or h.x1 - r1 <= x <= h.x1 + max(t, r1)
                  or v.y0 - max(t, r2) <= y <= v.y0 + r2 or v.y1 - r3 <= y <= v.y1 + max(t, r3))
    if not en_extremo:
        # codo: los dos extremos que se miran son libres y quedan cerca de la esquina
        # (medido: esquina de la diagonal de UCI P2c a x4, a 2 px por lado, y el codo a
        # mano de img-006, a 6 y 10 px con t=4, sin punto de unión reconocido)
        if ancha:
            en_extremo = any(
                rebasa[hi] > 0 and abs(ex - x) + abs(ey - y) <= max(t, rebasa[hi]) + 2 * t
                and rebasa[vj + 2] > 0 and abs(vx - x) + abs(vy - y) <= max(t, rebasa[vj + 2]) + 2 * t
                for hi, (ex, ey) in enumerate(_extremos(h))
                for vj, (vx, vy) in enumerate(_extremos(v)))
        else:
            en_extremo = any(abs(ex - x) + abs(ey - y) <= tol
                             for (ex, ey), tol in (((h.x0, h.y0), max(t, r0)), ((h.x1, h.y0), max(t, r1)),
                                                   ((v.x0, v.y0), max(t, r2)), ((v.x0, v.y1), max(t, r3))))
    return en_extremo or _hay_punto(puntos, x, y, t)


def _redes(segmentos: Sequence[SegmentoE], puntos, t: int, hueco: int | None = None,
           rebasa: int = 0, cajas: Sequence[tuple[int, int, int, int]] = (),
           ancha: bool = False) -> _Union:
    """Redes por unión de tramos. Dos tramos en la misma línea se unen si entre ellos queda
    como mucho ``hueco`` (un trazo roto de un dibujo de baja resolución: medido en MIT 6.004,
    «A -—», 6 px con trazo de 3), si los dos extremos que se miran son libres. Dos tramos
    paralelos que se solapan a menos de ``t`` son un cable grueso partido a lo largo (medido:
    junto a la punta de una OR en UW CSE 369, dos tramos a 3 px con trazo de 6): dos cables
    distintos tan juntos se verían como uno. Un extremo junto a una caja (``cajas``: puertas,
    terminales) acaba en un pin: no es libre y no puede rebasar."""
    hueco = t if hueco is None else hueco
    u = _Union(len(segmentos))
    libre: list[tuple[bool, bool]] = []
    for i, a in enumerate(segmentos):
        libre.append(tuple(not any(
            j != i and o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t
            for j, o in enumerate(segmentos)) and not any(
            x0 - 2 * t <= x <= x1 + 2 * t and y0 - t <= y <= y1 + t for x0, y0, x1, y1 in cajas)
            for x, y in _extremos(a)))
    reb = [tuple(rebasa if li else 0 for li in lib) for lib in libre]

    def en_linea(a0: int, a1: int, b0: int, b1: int, i: int, j: int) -> bool:
        # se tocan, o los dos extremos que se miran son libres y el hueco es pequeño
        if a0 <= b1 + t and b0 <= a1 + t:
            return True
        if a1 < b0:
            return libre[i][1] and libre[j][0] and b0 - a1 <= hueco
        return libre[j][1] and libre[i][0] and a0 - b1 <= hueco

    def _piezas_arco(i: int, j: int):
        # trozos del semicírculo de un salto entre los tramos i y j, o None: mismo
        # hueco y mismo cruce que en puente(), sin exigir extremos libres (esos se
        # miran luego, cuando los arcos ya no cuentan como «toca»); con punto de
        # unión en el cruce no es un salto, es una T
        a, b = segmentos[i], segmentos[j]
        if _diagonal(a) or _diagonal(b):
            return None
        if _horizontal(a):
            if not _cerca(a.y0, b.y0, t // 2):
                return None
            (p, q), (lp, lq) = ((a, b), (i, j)) if a.x1 <= b.x0 else ((b, a), (j, i))
            gap0, gap1, fijo = p.x1, q.x0, a.y0
        else:
            if not _cerca(a.x0, b.x0, t // 2):
                return None
            (p, q), (lp, lq) = ((a, b), (i, j)) if a.y1 <= b.y0 else ((b, a), (j, i))
            gap0, gap1, fijo = p.y1, q.y0, a.x0
        if not (hueco < gap1 - gap0 <= 5 * hueco):
            return None
        piezas = []
        for o in segmentos:
            if _horizontal(o) != _horizontal(a):
                cruce = o.y0 if _horizontal(o) else o.x0
                desde, hasta = (o.x0, o.x1) if _horizontal(o) else (o.y0, o.y1)
                if gap0 < cruce < gap1 and desde < fijo < hasta:
                    px, py = (o.x0, fijo) if _horizontal(a) else (fijo, o.y0)
                    if _hay_punto(puntos, px, py):
                        return None
                    for k, w in enumerate(segmentos):
                        p0, p1, q = ((w.x0, w.x1, w.y0) if _horizontal(w) else (w.y0, w.y1, w.x0))
                        if _horizontal(w) == _horizontal(a) and gap0 - t <= p0 and p1 <= gap1 + t \
                                and abs(q - fijo) <= gap1 - gap0:
                            piezas.append(k)
                    if not piezas and gap1 - gap0 > 3 * hueco:
                        return None      # sin arco, un hueco grande no es un salto (medido:
                        # Toronto Q6(ii)-a: la barra de masa y el tallo de VDD, a 33 px con
                        # hueco 7, quedaban unidos a través del cable del mux izquierdo)
                    return (piezas, segmentos.index(o))
        return None

    def puente(i: int, j: int) -> bool:
        # un cable que salta sobre otro con un semicírculo (medido: UW CSE 369, Wi26):
        # dos tramos en línea, de extremos libres, con un hueco de hasta 5 veces el normal que
        # cruza un tramo perpendicular; el semicírculo no es horizontal ni vertical
        arco = _piezas_arco(i, j)
        if arco is None:
            return False
        piezas, cruce_k = arco
        a, b = segmentos[i], segmentos[j]
        (lp, lq) = (i, j) if (_horizontal(a) and a.x1 <= b.x0) or (not _horizontal(a) and a.y1 <= b.y0) else (j, i)
        def _libre_para(k: int, lado: int) -> bool:
            # libre salvo que toque algo que no sea un arco ni la perpendicular del salto
            if libre[k][lado]:
                return True
            x, y = _extremos(segmentos[k])[lado]
            return all(j in piezas or j == cruce_k or j == k
                       for j, o in enumerate(segmentos)
                       if o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t)
        if not (_libre_para(lp, 1) and _libre_para(lq, 0)):
            return False
        u.arcos.update(piezas)
        return True

    def toca_diagonal(a: SegmentoE, b: SegmentoE) -> bool:
        # un cable en diagonal se une por un extremo: el suyo sobre el otro segmento, o el
        # del otro sobre él (un extremo en el interior del otro es una unión en T; un cruce
        # por los interiores, sin extremo cerca, no une). Medido: los dos cables en diagonal
        # de Toronto Q6(ii)-b cosen sus tramos y los tramos rectos de sus extremos.
        if _diagonal(a) and _diagonal(b):
            # dos diagonales solo se cosen extremo con extremo (continuacion partida) o por
            # solape colineal (dos fragmentos de la misma recta): un extremo sobre el
            # interior de la otra con distinto angulo es el cruce en X de un latch, no una
            # union (medido: UCI P2b a x4, las cruzadas fusionaban las salidas; UCI P2c,
            # dos fragmentos colineales de la misma diagonal si debian coserse)
            if any((x1 - x2) ** 2 + (y1 - y2) ** 2 <= (2 * t) ** 2
                   for x1, y1 in _extremos(a) for x2, y2 in _extremos(b)):
                return True
            dax, day = a.x1 - a.x0, a.y1 - a.y0
            dbx, dby = b.x1 - b.x0, b.y1 - b.y0
            la2 = max(1, dax * dax + day * day)
            lb2 = max(1, dbx * dbx + dby * dby)
            if 10000 * (dax * dby - day * dbx) ** 2 > 289 * la2 * lb2:
                return False
            def _lejos(p, s):
                (x0, y0), (x1, y1) = _extremos(s)
                dx, dy = x1 - x0, y1 - y0
                return ((p[0] - x0) * dy - (p[1] - y0) * dx) ** 2 > (3 * t) ** 2 * max(1, dx * dx + dy * dy)
            if any(_lejos(p_, b) for p_ in _extremos(a)) or any(_lejos(p_, a) for p_ in _extremos(b)):
                return False
            from fractions import Fraction
            def _proy(p, s):
                (x0, y0), (x1, y1) = _extremos(s)
                dx, dy = x1 - x0, y1 - y0
                return Fraction((p[0] - x0) * dx + (p[1] - y0) * dy, max(1, dx * dx + dy * dy))
            pa = sorted(_proy(p_, b) for p_ in _extremos(a))
            return pa[0] <= Fraction(11, 10) and pa[1] >= Fraction(-1, 10)
        return any(_dist2_punto_seg(x, y, b) <= (2 * t) ** 2 for x, y in _extremos(a)) or any(
            _dist2_punto_seg(x, y, a) <= (2 * t) ** 2 for x, y in _extremos(b))

    def cubre(horizontal: bool, fijo: int, pos: int) -> bool:
        return any(_horizontal(o) == horizontal and _cerca(o.y0 if horizontal else o.x0, fijo, t)
                   and (o.x0 if horizontal else o.y0) <= pos <= (o.x1 if horizontal else o.y1)
                   for o in segmentos)

    def cruce(h: SegmentoE, v: SegmentoE) -> bool:
        # los dos cables siguen por los dos lados: es un cruce, aunque la visión haya partido
        # uno de ellos justo ahí (medido: el cable que atraviesa un inversor de 16 px que no
        # se reconoció, UW CSE 369 Sp24, se partía en su fondo y se unía a él). Sin punto,
        # un cruce no une. Un rebose de T dentro de «rebasa» (un punto no detectado al final
        # del cable) no cuenta como continuación del cruce.
        x, y = v.x0, h.y0
        paso = 2 * t + 2
        return (cubre(True, y, x - paso) and cubre(True, y, x + paso)
                and cubre(False, x, y - paso) and cubre(False, x, y + paso)
                and not _hay_punto(puntos, x, y, t))

    # los arcos se marcan antes de unir (medido: Toronto ECE241 2007 Q6(i): el trozo
    # superior del semicírculo, a 3 px del cable que salta, unía las dos redes por el
    # extremo libre aunque el cruce sin punto no unía): un arco nunca une con la
    # perpendicular, y los extremos que solo tocan arcos son libres para el puente
    for i in range(len(segmentos)):
        for j in range(i + 1, len(segmentos)):
            if not _diagonal(segmentos[i]) and not _diagonal(segmentos[j]) and _horizontal(segmentos[i]) == _horizontal(segmentos[j]):
                arco = _piezas_arco(i, j)
                if arco:
                    u.arcos.update(arco[0])
    if u.arcos:
        libre = [tuple(not any(
            j != i and j not in u.arcos and o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t
            for j, o in enumerate(segmentos)) and not any(
            x0 - 2 * t <= x <= x1 + 2 * t and y0 - t <= y <= y1 + t for x0, y0, x1, y1 in cajas)
            for x, y in _extremos(a)) for i, a in enumerate(segmentos)]
        reb = [tuple(rebasa if li else 0 for li in lib) for lib in libre]
    for i, a in enumerate(segmentos):
        for j in range(i + 1, len(segmentos)):
            b = segmentos[j]
            ha, hb = _horizontal(a), _horizontal(b)
            if _diagonal(a) or _diagonal(b):
                ok = i not in u.arcos and j not in u.arcos and toca_diagonal(a, b)
            elif ha and not hb:
                ok = i not in u.arcos and j not in u.arcos and _unidos(a, b, puntos, t, (*reb[i], *reb[j]), ancha) and not cruce(a, b)
            elif hb and not ha:
                ok = i not in u.arcos and j not in u.arcos and _unidos(b, a, puntos, t, (*reb[j], *reb[i]), ancha) and not cruce(b, a)
            elif ha:     # dos horizontales en la misma línea, una partida a lo largo, o un codo
                ok = (_cerca(a.y0, b.y0, t // 2) and en_linea(a.x0, a.x1, b.x0, b.x1, i, j)) \
                    or (_cerca(a.y0, b.y0, t) and a.x0 <= b.x1 + t and b.x0 <= a.x1 + t)
            else:
                ok = (_cerca(a.x0, b.x0, t // 2) and en_linea(a.y0, a.y1, b.y0, b.y1, i, j)) \
                    or (_cerca(a.x0, b.x0, t) and a.y0 <= b.y1 + t and b.y0 <= a.y1 + t)
            if not ok and ha == hb and not _diagonal(a) and not _diagonal(b):
                ok = puente(i, j)
            if ok:
                u.une(i, j)
    return u


def _extremos(s: SegmentoE) -> tuple[tuple[int, int], tuple[int, int]]:
    return (s.x0, s.y0), (s.x1, s.y1)


def _dist2_punto_seg(x: int, y: int, s: SegmentoE):
    """Distancia² exacta (Fraction) de un punto a un segmento (sin float)."""
    from fractions import Fraction
    dx, dy = s.x1 - s.x0, s.y1 - s.y0
    if dx == 0 and dy == 0:
        return Fraction((x - s.x0) ** 2 + (y - s.y0) ** 2)
    t = Fraction((x - s.x0) * dx + (y - s.y0) * dy, dx * dx + dy * dy)
    t = min(Fraction(1), max(Fraction(0), t))
    ex = x - (s.x0 + t * dx)
    ey = y - (s.y0 + t * dy)
    return ex * ex + ey * ey


def _extremos_libres(segmentos: Sequence[SegmentoE], t: int) -> dict[tuple[int, int], tuple[int, int]]:
    """``(segmento, lado) → punto`` de los extremos de cables horizontales que no tocan
    ningún otro segmento."""
    out = {}
    for i, s in enumerate(segmentos):
        if s.y0 != s.y1:
            continue
        for lado, (x, y) in enumerate(_extremos(s)):
            toca = any(j != i and o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t
                       for j, o in enumerate(segmentos))
            if not toca:
                out[(i, lado)] = (x, y)
    return out


def _cabos_abajo(segmentos: Sequence[SegmentoE], t: int) -> dict[int, tuple[int, int]]:
    out = {}
    for i, s in enumerate(segmentos):
        if s.x0 != s.x1:
            continue
        x, y = s.x0, s.y1
        if not any(j != i and o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t
                   for j, o in enumerate(segmentos)):
            out[i] = (x, y)
    return out


def _cabos_arriba(segmentos: Sequence[SegmentoE], t: int) -> dict[int, tuple[int, int]]:
    """``segmento → punto`` del extremo de **arriba** de los cables verticales que no toca
    ningún otro segmento (una selección que baja desde su nombre, escrito encima)."""
    out = {}
    for i, s in enumerate(segmentos):
        if s.x0 != s.x1:
            continue          # solo verticales: una diagonal no es el cable de una selección
        x, y = s.x0, s.y0
        if not any(j != i and o.x0 - t <= x <= o.x1 + t and o.y0 - t <= y <= o.y1 + t
                   for j, o in enumerate(segmentos)):
            out[i] = (x, y)
    return out


# -- 3. lectura -------------------------------------------------------------------------------

@dataclass
class _Elem:
    x0: int
    y0: int
    x1: int
    y1: int
    clase: str                   # "puerta" o "terminal"
    valor: str                   # símbolo o nombre
    tipo: str                    # "marco", "cuerpo" o "rotulo"
    negado: bool = False         # rótulo con raya encima
    dudoso: bool = False
    pines: tuple[str, ...] = ()  # biestable: los nombres de sus entradas, de arriba abajo
    leido: bool = False          # el orden de los pines sale de sus nombres en el dibujo
    editor: bool = False         # biestable con el nombre del editor (DFF…) y sin nombres de pines
    codigos: tuple = ()          # multiplexor/decodificador: rótulos de sus pines dentro
    punto: tuple[int, int] | None = None   # constante dibujada: punto de unión a su cable
    giro: str = ""                     # puerta girada: "arriba"/"abajo" (salida por el vértice)
    q_nom: str = ""                    # biestable: el nombre de su Q escrito en la caja («Q3»)
    fondo: int = 0                     # cuerpo: profundidad del dorso concavo (milesimas del ancho)
    reloj_abajo: bool = False          # biestable: triángulo del reloj '^' en el borde inferior



def _nots_girados(segmentos, anillos, g: int):
    """NOT/BUF dibujados hacia arriba o hacia abajo (un triángulo con la punta arriba o
    abajo, medido: UCSD CSE 140 P4, el NOT de Q0′): dos diagonales que se encuentran en el
    vértice, una horizontal en la base y, si hay burbuja, fragmentos pequeños en el vértice
    o un anillo cerca. Devuelve (caja, giro, con burbuja, segmentos a quitar): el giro dice
    por qué borde sale («arriba» = por arriba como en el dibujo)."""
    t = 3 * g
    diags = [i for i, sg in enumerate(segmentos) if _diagonal(sg)]
    out = []
    usados: set[int] = set()
    for ii in range(len(diags)):
        for jj in range(ii + 1, len(diags)):
            i1, i2 = diags[ii], diags[jj]
            if i1 in usados or i2 in usados:
                continue
            d1, d2 = segmentos[i1], segmentos[i2]
            e1 = [(d1.x0, d1.y0), (d1.x1, d1.y1)]
            e2 = [(d2.x0, d2.y0), (d2.x1, d2.y1)]
            mejor = None
            for a in e1:
                for b in e2:
                    dist = abs(a[0] - b[0]) + abs(a[1] - b[1])
                    if mejor is None or dist < mejor[0]:
                        mejor = (dist, a, b)
            if mejor is None:
                continue
            _dist, va, vb = mejor
            if abs(va[0] - vb[0]) > 4 * g or abs(va[1] - vb[1]) > 2 * g:
                continue
            apex = ((va[0] + vb[0]) // 2, (va[1] + vb[1]) // 2)
            base1 = e1[1] if va == e1[0] else e1[0]
            base2 = e2[1] if vb == e2[0] else e2[0]
            xl, xr = sorted([base1[0], base2[0]])
            by = (base1[1] + base2[1]) // 2
            if abs(base1[1] - base2[1]) > 2 * g:
                continue
            ancho = xr - xl
            alto = abs(by - apex[1])
            if alto < 4 * g or ancho < 4 * g or not (alto // 2 <= ancho <= 2 * alto):
                continue
            base_idx = next((k for k, sg in enumerate(segmentos)
                             if k not in (i1, i2) and _horizontal(sg)
                             and abs(sg.y0 - by) <= 2 * g and sg.x0 <= xl + t and sg.x1 >= xr - t), None)
            if base_idx is None:
                continue
            frags = []
            for k, sg in enumerate(segmentos):
                if k in (i1, i2, base_idx):
                    continue
                if max(abs(sg.x1 - sg.x0), abs(sg.y1 - sg.y0)) > 4 * g:
                    continue
                cx, cy = (sg.x0 + sg.x1) // 2, (sg.y0 + sg.y1) // 2
                junto_a_apex = abs(cx - apex[0]) <= 2 * g and abs(cy - apex[1]) <= 2 * g
                junto_a_esquina = any(abs(ex - bx) <= t and abs(ey - by) <= t
                                      for ex, ey in ((sg.x0, sg.y0), (sg.x1, sg.y1))
                                      for bx, by in (apex, base1, base2))
                if junto_a_apex or junto_a_esquina:
                    frags.append(k)
            con_burbuja = len(frags) >= 2 or any(
                abs(ax - apex[0]) <= 3 * g and abs(ay - apex[1]) <= 3 * g for ax, ay, _r in anillos)
            giro = "arriba" if apex[1] < by else "abajo"
            y0c = min(apex[1], by) - (2 * g if con_burbuja else 0)
            y1c = max(apex[1], by) + (2 * g if con_burbuja else 0)
            caja = (xl, min(y0c, by), xr, max(y1c, by))
            quitar = [segmentos[k] for k in (i1, i2, base_idx, *frags)]
            out.append((caja, giro, con_burbuja, quitar))
            usados.update([i1, i2, base_idx, *frags])
    return out

def _mux_dibujado(ro: RotuloE, segmentos: Sequence[SegmentoE], g: int, anillos=()):
    """``(caja, contorno, selecciones, selección_por_arriba)`` de un multiplexor 2:1, 4:1 u
    8:1 dibujado como trapecio alrededor del rótulo «MUX»: lado izquierdo vertical más largo
    que el derecho, 2ⁿ cables que llegan al izquierdo, uno que sale del derecho y n
    verticales que llegan al borde de arriba o (todos) al de abajo, de izquierda a derecha.
    None si algo de eso no está o es ambiguo."""
    h = max(1, ro.y1 - ro.y0)
    cy = (ro.y0 + ro.y1) // 2
    verticales = [sg for sg in segmentos if sg.x0 == sg.x1 and sg.y0 < cy < sg.y1]
    izq = [sg for sg in verticales if ro.x0 - 3 * h <= sg.x0 <= ro.x0 + g]
    der = [sg for sg in verticales if ro.x1 - g <= sg.x0 <= ro.x1 + 3 * h]
    if not izq or not der:
        return None
    li = max(izq, key=lambda sg: sg.x0)              # los más cercanos al rótulo
    # el lado derecho no es solo el vertical más cercano: una selección pegada al rótulo
    # puede serlo (medido: Toronto Q6(ii)-a, la «b» a 2 px de los códigos); se prueban en
    # orden y vale el primero que cuadra como trapecio completo en _mux_lados
    for ld in sorted(der, key=lambda sg: sg.x0):
        if not (ld.y1 - ld.y0 < li.y1 - li.y0 and li.y1 - li.y0 >= 2 * h):
            continue
        mux = _mux_lados(li, ld, segmentos, g, anillos)
        if mux is not None:
            return mux
    return None


def _mux_lados(li: SegmentoE, ld: SegmentoE, segmentos: Sequence[SegmentoE], g: int, anillos=()):
    """El resto de :func:`_mux_dibujado` con los dos lados verticales ya elegidos."""
    t = 3 * g
    x0, x1, y0, y1 = li.x0, ld.x0, li.y0, li.y1
    cy = (y0 + y1) // 2
    # (un trozo del borde inclinado que asoma no es un cable: tiene que venir de la izquierda)
    def _en_burbuja(sg: SegmentoE) -> bool:
        return any(ax - ar - g <= sg.x0 and sg.x1 <= ax + ar + g
                   and ay - ar - g <= sg.y0 and sg.y1 <= ay + ar + g
                   for ax, ay, ar in anillos)
    datos = []
    for sg in segmentos:
        if _diagonal(sg):
            # un cable en diagonal que llega al lado izquierdo desde fuera: el pin es su
            # extremo en el lado (medido: Toronto Q6(ii)-b, las entradas del mux final)
            for (ex, ey), (ox, _oy) in ((_extremos(sg)[0], _extremos(sg)[1]), (_extremos(sg)[1], _extremos(sg)[0])):
                if abs(ex - x0) <= t and y0 < ey < y1 and ox < x0 - t:
                    datos.append(sg)
                    break
            continue
        if not _horizontal(sg) or not (y0 < sg.y0 < y1) or sg.x0 >= x0 - t or _en_burbuja(sg):
            continue
        if abs(sg.x1 - x0) <= t or any(abs(sg.x1 - (ax - ar)) <= t and abs(sg.y0 - ay) <= ar + t
                                       and ax + ar >= x0 - t - 2 * g
                                       for ax, ay, ar in anillos):
            datos.append(sg)
    def _y_pin(sg: SegmentoE) -> int:
        # en una diagonal, la altura del pin es la de su extremo que toca el lado izquierdo
        return min(_extremos(sg), key=lambda p: abs(p[0] - x0))[1] if _diagonal(sg) else sg.y0

    unicos: list[SegmentoE] = []
    for sg in sorted(datos, key=_y_pin):
        if not unicos or _y_pin(sg) - _y_pin(unicos[-1]) > 2 * g:
            unicos.append(sg)
    datos = unicos
    salida = [sg for sg in segmentos if _horizontal(sg) and abs(sg.x0 - x1) <= t
              and ld.y0 <= sg.y0 <= ld.y1]
    salida += [sg for sg in segmentos if _diagonal(sg) and any(
        abs(ex - x1) <= t and ld.y0 <= ey <= ld.y1 and ox > x1 + t
        for (ex, ey), (ox, _oy) in ((_extremos(sg)[0], _extremos(sg)[1]), (_extremos(sg)[1], _extremos(sg)[0])))]
    # el mismo cable de salida puede venir como tramo horizontal (un escalón de la diagonal
    # al salir del lado) y como diagonal de Hough: cuentan una sola vez por altura de pin
    def _y_sal(sg: SegmentoE) -> int:
        return min(_extremos(sg), key=lambda p: abs(p[0] - x1))[1] if _diagonal(sg) else sg.y0

    sal_u: list[SegmentoE] = []
    for sg in sorted(salida, key=_y_sal):
        if not sal_u or _y_sal(sg) - _y_sal(sal_u[-1]) > 2 * g:
            sal_u.append(sg)
    salida = sal_u
    abajo = [sg for sg in segmentos if sg.x0 == sg.x1 and x0 + g < sg.x0 < x1 - g
             and cy <= sg.y0 <= y1 + t and sg.y1 > y1]
    arriba = [sg for sg in segmentos if sg.x0 == sg.x1 and x0 + g < sg.x0 < x1 - g
              and y0 - t <= sg.y1 <= cy and sg.y0 < y0]
    # 2, 4 u 8 entradas de datos y tantas selecciones como bits, todas por el mismo lado
    bits = {2: 1, 4: 2, 8: 3}.get(len(datos))
    if bits is None or len(salida) != 1 or (abajo and arriba) or len(abajo) + len(arriba) != bits:
        return None
    sels = sorted(abajo + arriba, key=lambda sg: sg.x0)
    # los bordes inclinados salen a veces como trazos sueltos que asoman un poco
    dentro = [sg for sg in segmentos if x0 - 3 * g <= sg.x0 and sg.x1 <= x1 + 3 * g and y0 - 3 * g <= sg.y0
              and sg.y1 <= y1 + 3 * g and sg is not li and sg is not ld and sg not in sels]
    return (x0, y0, x1, y1), [li, ld, *dentro], sels, bool(arriba)


_CODIGO = re.compile(r"^(?:[0-7]|[01]{2,3})$")
_PIN_SEL = re.compile(r"^S([0-2])$", re.IGNORECASE)


def _cifras(texto: str) -> str:
    """Un código de pin como lo lee el OCR («O1», «1O», «l»): con O → 0 e I/L → 1 si así
    queda solo con cifras (dentro de una caja no hay nombres de señal)."""
    t = texto.strip()
    c = t.upper().replace("O", "0").replace("I", "1").replace("L", "1")
    return c if len(c) <= 3 and c.isdigit() else t


def _valor_codigo(texto: str, bits: int) -> int | None:
    """El número de entrada que dice un rótulo: binario con ``bits`` cifras («10») o decimal
    de una cifra («2»)."""
    texto = _cifras(texto)
    if len(texto) == bits + 1 and texto[:1] == "0" and set(texto[1:]) <= {"0", "1"}:
        texto = texto[1:]
    if len(texto) == bits and set(texto) <= {"0", "1"}:
        return int(texto, 2)
    if len(texto) == 1 and texto.isdigit():
        return int(texto)
    return None


def _codigos_dentro(rotulos: Sequence[RotuloE], caja, bits: int, umbral: int = 0):
    """Rótulos de un multiplexor dentro de su caja: los números de las entradas de datos
    (``(y, valor, alto)``, en la mitad izquierda) y los de las selecciones (``(x, índice,
    alto)``, «S0», «S1»…). Una letra tomada por cifra (O, I, L) leída con menos de
    ``umbral`` no cuenta como número (un «0» pequeño y gris de Logisim salió «i», 54 %)."""
    x0, y0, x1, y1 = caja
    datos, sels = [], []
    for ro in rotulos:
        cx, cy = (ro.x0 + ro.x1) // 2, (ro.y0 + ro.y1) // 2
        if not (x0 <= cx <= x1 and y0 <= cy <= y1):
            continue
        v = _valor_codigo(ro.texto, bits) if _CODIGO.match(_cifras(ro.texto)) else None
        if v is not None and not ro.texto.strip().isdigit() and ro.confianza < umbral:
            v = None
        ms = _PIN_SEL.match(ro.texto.strip())
        if v is not None and 2 * cx < x0 + x1:
            datos.append((cy, v, max(1, ro.y1 - ro.y0)))
        elif ms:
            sels.append((cx, int(ms.group(1)), max(1, ro.y1 - ro.y0)))
    return datos, sels


def _mux_por_codigos(rotulos: Sequence[RotuloE], segmentos: Sequence[SegmentoE], g: int, anillos=()):
    """Multiplexores dibujados sin el texto «MUX»: un lado vertical con 2, 4 u 8 rótulos de
    entrada justo a su derecha que son los códigos 0…2ⁿ−1 (binarios «00»…«11» o decimales),
    un lado derecho más corto y lo demás como en :func:`_mux_dibujado`. Devuelve la lista
    de ``(caja, contorno, selecciones, por_arriba)``."""
    cands = [ro for ro in rotulos if _CODIGO.match(_cifras(ro.texto)) or not ro.texto.strip()]
    salen = []
    for li in segmentos:
        if li.x0 != li.x1 or len(cands) < 2:
            continue
        dentro = [ro for ro in cands if li.y0 < (ro.y0 + ro.y1) // 2 < li.y1
                  and li.x0 < ro.x0 <= li.x0 + 4 * max(1, ro.y1 - ro.y0)]
        # o justo fuera, a la izquierda del lado (encima de cada cable de entrada)
        fuera = [ro for ro in cands if li.y0 < (ro.y0 + ro.y1) // 2 < li.y1
                 and li.x0 - 4 * max(1, ro.y1 - ro.y0) <= ro.x1 <= li.x0]
        cerca = dentro if len(dentro) >= len(fuera) else fuera
        bits = {2: 1, 4: 2, 8: 3}.get(len(cerca))
        if bits is None:
            continue
        conocidos = [ro for ro in cerca if ro.texto.strip()]
        pares = [(_valor_codigo(ro.texto, bits), ro) for ro in conocidos]
        if not conocidos or any(v is None for v, _ro in pares):
            continue
        por_y = [v for v, _ro in sorted(pares, key=lambda pv: (pv[1].y0 + pv[1].y1) // 2)]
        if len(set(por_y)) != len(por_y):
            continue
        if any(not 0 <= v < len(cerca) for v in por_y):
            continue
        h = max(ro.y1 - ro.y0 for ro in cerca)
        xd = max(ro.x1 for ro in cerca)
        der = [sg for sg in segmentos if sg.x0 == sg.x1 and xd < sg.x0 <= xd + 8 * h
               and li.y0 < (sg.y0 + sg.y1) // 2 < li.y1 and sg.y1 - sg.y0 < li.y1 - li.y0]
        if not der:
            continue
        for ld in sorted(der, key=lambda sg: sg.x0):
            mux = _mux_lados(li, ld, segmentos, g, anillos)
            if mux is not None:
                salen.append((*mux, conocidos, bits))
                break
    return salen



def _mux_por_forma(segmentos, g, anillos=()):
    salen = []
    verticales = [sg for sg in segmentos if sg.x0 == sg.x1 and sg.y1 - sg.y0 >= 8 * g]
    for li in verticales:
        for ld in sorted((sg for sg in verticales if li.x0 < sg.x0 < li.x0 + 40 * g), key=lambda sg: sg.x0):
            if not (ld.y1 - ld.y0 < li.y1 - li.y0 and li.y0 - g <= ld.y0 and ld.y1 <= li.y1 + g):
                continue
            mux = _mux_lados(li, ld, segmentos, g, anillos)
            if mux is not None:
                salen.append(mux)
                break
    return salen


def _demux_lados(li: SegmentoE, ld: SegmentoE, segmentos: Sequence[SegmentoE], g: int, anillos=()):
    """Desmultiplexor 1:2, 1:4 o 1:8 dibujado como trapecio (espejo de :func:`_mux_lados`):
    lado izquierdo vertical más corto (1 entrada de datos), lado derecho vertical más largo
    (2, 4 u 8 salidas) y tantas selecciones por abajo o por arriba como bits."""
    t = 3 * g
    x0, x1, y0, y1 = li.x0, ld.x0, ld.y0, ld.y1
    cy = (y0 + y1) // 2

    def _en_burbuja(sg: SegmentoE) -> bool:
        return any(ax - ar - g <= sg.x0 and sg.x1 <= ax + ar + g
                   and ay - ar - g <= sg.y0 and sg.y1 <= ay + ar + g
                   for ax, ay, ar in anillos)

    entrada = [sg for sg in segmentos if _horizontal(sg) and li.y0 <= sg.y0 <= li.y1
               and sg.x0 < x0 - t and not _en_burbuja(sg)
               and (abs(sg.x1 - x0) <= t or any(
                   abs(sg.x1 - (ax - ar)) <= t and abs(sg.y0 - ay) <= ar + t
                   and ax + ar >= x0 - t - 2 * g for ax, ay, ar in anillos))]
    ent_u: list[SegmentoE] = []
    for sg in sorted(entrada, key=lambda s: s.y0):
        if not ent_u or sg.y0 - ent_u[-1].y0 > 2 * g:
            ent_u.append(sg)
    entrada = ent_u

    salidas = [sg for sg in segmentos if _horizontal(sg) and y0 < sg.y0 < y1
               and sg.x1 > x1 + t and not _en_burbuja(sg)
               and abs(sg.x0 - x1) <= t]
    sal_u: list[SegmentoE] = []
    for sg in sorted(salidas, key=lambda s: s.y0):
        if not sal_u or sg.y0 - sal_u[-1].y0 > 2 * g:
            sal_u.append(sg)
    salidas = sal_u

    abajo = [sg for sg in segmentos if sg.x0 == sg.x1 and x0 + g < sg.x0 < x1 - g
             and cy <= sg.y0 <= y1 + t and sg.y1 > y1]
    arriba = [sg for sg in segmentos if sg.x0 == sg.x1 and x0 + g < sg.x0 < x1 - g
              and y0 - t <= sg.y1 <= cy and sg.y0 < y0]
    bits = {2: 1, 4: 2, 8: 3}.get(len(salidas))
    if bits is None or len(entrada) != 1 or (abajo and arriba) or len(abajo) + len(arriba) != bits:
        return None
    sels = sorted(abajo + arriba, key=lambda sg: sg.x0)
    dentro = [sg for sg in segmentos if x0 - 3 * g <= sg.x0 and sg.x1 <= x1 + 3 * g and y0 - 3 * g <= sg.y0
              and sg.y1 <= y1 + 3 * g and sg is not li and sg is not ld and sg not in sels]
    return (x0, y0, x1, y1), [li, ld, *dentro], sels, bool(arriba)


def _codigos_dentro_demux(rotulos: Sequence[RotuloE], caja, bits: int, umbral: int = 0):
    """Rótulos de un desmultiplexor dentro de su caja: códigos de salida (mitad derecha) y selecciones."""
    x0, y0, x1, y1 = caja
    salidas, sels = [], []
    for ro in rotulos:
        cx, cy = (ro.x0 + ro.x1) // 2, (ro.y0 + ro.y1) // 2
        if not (x0 <= cx <= x1 and y0 <= cy <= y1):
            continue
        v = _valor_codigo(ro.texto, bits) if _CODIGO.match(_cifras(ro.texto)) else None
        if v is not None and not ro.texto.strip().isdigit() and ro.confianza < umbral:
            v = None
        ms = _PIN_SEL.match(ro.texto.strip())
        if v is not None and 2 * cx >= x0 + x1:
            salidas.append((cy, v, max(1, ro.y1 - ro.y0)))
        elif ms:
            sels.append((cx, int(ms.group(1)), max(1, ro.y1 - ro.y0)))
    return salidas, sels


def _demux_dibujado(ro: RotuloE, segmentos: Sequence[SegmentoE], g: int, anillos=()):
    """Desmultiplexor 1:2, 1:4 o 1:8 dibujado como trapecio alrededor del rótulo «DEMUX»/«DMUX»."""
    cx, cy = (ro.x0 + ro.x1) // 2, (ro.y0 + ro.y1) // 2
    izq = [sg for sg in segmentos if sg.x0 == sg.x1 and sg.x0 < cx and sg.y0 < cy < sg.y1]
    der = [sg for sg in segmentos if sg.x0 == sg.x1 and sg.x0 > cx and sg.y0 < cy < sg.y1]
    for ld in sorted(der, key=lambda sg: sg.x0 - cx):
        for li in sorted(izq, key=lambda sg: cx - sg.x0):
            if li.y1 - li.y0 >= ld.y1 - ld.y0:
                continue
            dmx = _demux_lados(li, ld, segmentos, g, anillos)
            if dmx is not None:
                return dmx
    return None


def _demux_por_forma(segmentos, g, anillos=()):
    """Desmultiplexores 1:2, 1:4 o 1:8 sin texto «DEMUX» reconocidos por su trapecio abierto a la derecha."""
    salen = []
    verticales = [sg for sg in segmentos if sg.x0 == sg.x1 and sg.y1 - sg.y0 >= 6 * g]
    for ld in verticales:
        if ld.y1 - ld.y0 < 8 * g:
            continue
        for li in sorted((sg for sg in verticales if ld.x0 - 40 * g < sg.x0 < ld.x0), key=lambda sg: -sg.x0):
            if not (li.y1 - li.y0 < ld.y1 - ld.y0 and ld.y0 <= li.y0 + 2 * g and li.y1 <= ld.y1 + 2 * g):
                continue
            dmx = _demux_lados(li, ld, segmentos, g, anillos)
            if dmx is not None:
                salen.append(dmx)
                break
    return salen

_BLOQUES_MSI = frozenset({"MUX", "DEMUX", "DMUX", "DEC", "DECODER", "ENC", "ENCODER"})
_ANCHO_PIN = re.compile(r"[xX×]\s?[0-9]{1,2}")
#: lo que el OCR lee de «x1» dentro del marco de un pin (medido: «x1», «x», «1»)
_PIN_LEIDO = re.compile(r"[xX×]\s?[0-9]{0,2}|[0-9]{1,2}")

def leer_esquema(marcos: Sequence[MarcoE], segmentos: Sequence[SegmentoE],
                 puntos: Sequence[tuple[int, int, int]], anillos: Sequence[tuple[int, int, int]],
                 grosor: int, *, umbral: int = 0, cuerpos: Sequence[CuerpoE] = (),
                 rotulos: Sequence[RotuloE] = (),
                 constantes: Sequence[tuple[int, int, int, int, str, int, int]] = (),
                 foto: bool = False) -> LecturaEsquema:
    """Interpreta la geometría. Un terminal cuyo nombre leyó el OCR con menos de ``umbral``
    % de confianza queda dudoso (el símbolo de una puerta lo decide la forma). Una constante
    dibujada (flecha de VDD, barras de masa) llega en ``constantes`` como (caja, valor,
    punto de unión con su cable)."""
    g = max(1, grosor)
    t = 3 * g
    if not marcos and not cuerpos and not rotulos:
        return LecturaEsquema(error=_m("dd.esquema.sin_marcos"))
    if g < GROSOR_MINIMO:
        # por debajo no se ha medido: la burbuja se cierra en un punto y no se distingue
        return LecturaEsquema(error=_m("dd.esquema.trazo_fino", g=g))
    dudosas: list[str] = []
    elems: list[_Elem] = []
    # pin de Logisim: un marco con la anchura en bits dentro («x1») y el nombre de la señal
    # encima, como palabra suelta (medido: KTH IE1204). El marco toma ese nombre y la palabra
    # deja de ser un rótulo; sin un único nombre encima, el marco se queda como está (y la
    # lectura falla cerrada más abajo si «x1» se repite)
    rotulos = list(rotulos)
    rotulos_todos = list(rotulos)
    # un multiplexor (o decodificador) dibujado como bloque con su nombre: no se lee; mejor
    # decirlo que fallar después por las redes que no cuadran (medido: KTH IE1204, «MUX»)
    # un multiplexor 2:1 dibujado como trapecio con «MUX» dentro (Logisim, medido en KTH
    # IE1204): se lee por sus dos lados verticales y sus cables y se expande a puertas; con
    # otra forma, otro bloque o algo que no cuadre, falla cerrado con su motivo
    segmentos = list(segmentos)
    muxes: list[tuple[tuple[int, int, int, int], list[SegmentoE], bool, tuple]] = []
    demuxes: list[tuple[tuple[int, int, int, int], list[SegmentoE], bool, tuple]] = []
    for ro in list(rotulos):
        if ro.texto.upper() not in _BLOQUES_MSI:
            continue
        if ro.texto.upper() in ("DEMUX", "DMUX"):
            dmx = _demux_dibujado(ro, segmentos, g, anillos)
            if dmx is None:
                return LecturaEsquema(error=_m("dd.esquema.bloque_msi", t=ro.texto, x=ro.x0, y=ro.y0))
            caja, contorno, sels, arriba = dmx
            segmentos = [sg for sg in segmentos if sg not in contorno]
            cods = _codigos_dentro_demux(rotulos, caja, len(sels), umbral)
            rotulos = [o for o in rotulos if not (caja[0] <= (o.x0 + o.x1) // 2 <= caja[2]
                                                  and caja[1] <= (o.y0 + o.y1) // 2 <= caja[3])]
            demuxes.append((caja, sels, arriba, cods))
            continue
        mux = _mux_dibujado(ro, segmentos, g, anillos) if ro.texto.upper() == "MUX" else None
        if mux is None:
            return LecturaEsquema(error=_m("dd.esquema.bloque_msi", t=ro.texto, x=ro.x0, y=ro.y0))
        caja, contorno, sels, arriba = mux
        segmentos = [sg for sg in segmentos if sg not in contorno]
        cods = _codigos_dentro(rotulos, caja, len(sels), umbral)
        rotulos = [o for o in rotulos if not (caja[0] <= (o.x0 + o.x1) // 2 <= caja[2]
                                              and caja[1] <= (o.y0 + o.y1) // 2 <= caja[3])]
        muxes.append((caja, sels, arriba, cods))
    # sin «MUX»: el trapecio por los números de sus entradas (0, 1 o 00…11), dentro o justo
    # a la izquierda de su lado
    for caja, contorno, sels, arriba, cods_r, bits_c in _mux_por_codigos(rotulos, segmentos, g, anillos):
        if any(c[0] == caja for c in muxes) or len(sels) != bits_c:
            continue
        segmentos = [sg for sg in segmentos if sg not in contorno]
        _d, cods_s = _codigos_dentro(rotulos, caja, len(sels))
        cods = ([((ro.y0 + ro.y1) // 2, _valor_codigo(ro.texto, bits_c), max(1, ro.y1 - ro.y0)) for ro in cods_r],
                cods_s)
        rotulos = [o for o in rotulos if o not in cods_r and not (caja[0] <= (o.x0 + o.x1) // 2 <= caja[2]
                                                                  and caja[1] <= (o.y0 + o.y1) // 2 <= caja[3])]
        muxes.append((caja, sels, arriba, cods))
    for caja, contorno, sels, arriba in _mux_por_forma(segmentos, g, anillos):
        if any(c[0] == caja for c in muxes):
            continue
        segmentos = [sg for sg in segmentos if sg not in contorno]
        cods = _codigos_dentro(rotulos, caja, len(sels))
        rotulos = [o for o in rotulos if not (caja[0] <= (o.x0 + o.x1) // 2 <= caja[2]
                                              and caja[1] <= (o.y0 + o.y1) // 2 <= caja[3])]
        muxes.append((caja, sels, arriba, cods))
    for caja, contorno, sels, arriba in _demux_por_forma(segmentos, g, anillos):
        if any(c[0] == caja for c in demuxes) or any(c[0] == caja for c in muxes):
            continue
        segmentos = [sg for sg in segmentos if sg not in contorno]
        cods = _codigos_dentro_demux(rotulos, caja, len(sels))
        rotulos = [o for o in rotulos if not (caja[0] <= (o.x0 + o.x1) // 2 <= caja[2]
                                              and caja[1] <= (o.y0 + o.y1) // 2 <= caja[3])]
        demuxes.append((caja, sels, arriba, cods))
    nots_girados_elems: list[_Elem] = []
    for caja_g, giro, con_burbuja, quitar_g in _nots_girados(segmentos, anillos, g):
        segmentos = [sg for sg in segmentos if sg not in quitar_g]
        nots_girados_elems.append(_Elem(*caja_g, "puerta", "1", "not_girado",
                                        negado=con_burbuja, giro=giro))
    # biestables dibujados con trazos: una caja (el triángulo del reloj puede cortar su lado
    # izquierdo) con los nombres de sus pines dentro; se quitan la caja, sus nombres y el
    # triángulo (que tiene la forma de un NOT) antes de buscar puertas
    cuerpos = list(cuerpos)
    bies_trazo: list[_Elem] = []
    for caja, quitar_s, quitar_r, quitar_c, tipo, pines in _biestables_trazados(segmentos, rotulos,
                                                                                 cuerpos, g):
        segmentos = [sg for sg in segmentos if sg not in quitar_s]
        rotulos = [ro for ro in rotulos if ro not in quitar_r]
        cuerpos = [cu for cu in cuerpos if cu not in quitar_c]
        bies_trazo.append(_Elem(*caja, "puerta", tipo, "biestable", pines=pines, leido=True))
    if not marcos and not cuerpos and not muxes and not demuxes and not bies_trazo:
        return LecturaEsquema(error=_m("dd.esquema.sin_marcos"))
    nombre_pin: dict[int, RotuloE] = {}
    for n, mc in enumerate(marcos):
        if not _PIN_LEIDO.fullmatch(mc.texto.strip()):
            continue
        alto = max(1, mc.y1 - mc.y0)
        encima = [ro for ro in rotulos
                  if _NOMBRE.match(ro.texto) and not _PIN_LEIDO.fullmatch(ro.texto)
                  and mc.y0 - alto <= ro.y1 <= mc.y0 + g
                  and mc.x0 - alto // 2 <= (ro.x0 + ro.x1) // 2 <= mc.x1 + alto // 2]
        if len(encima) == 1:
            nombre_pin[n] = encima[0]
            rotulos.remove(encima[0])
    if nombre_pin:
        # con la convención de Logisim a la vista, un pin que se queda sin nombre (ninguno o
        # varios encima) no se lee como una señal llamada «x1»: falla cerrado
        for n, mc in enumerate(marcos):
            if n not in nombre_pin and _PIN_LEIDO.fullmatch(mc.texto.strip()):
                return LecturaEsquema(error=_m("dd.esquema.pin_sin_nombre", x=mc.x0, y=mc.y0))
    # el pin de salida (un círculo, que no se ve como marco): su «x1» queda como palabra
    # suelta («1» si el OCR pierde la «x», «vo» medido en KTH 2025-01-09) con el nombre
    # encima; toma el nombre y su sitio. Lo que dice dentro (el ancho) no importa: manda el
    # círculo que la rodea por los cuatro lados y un único nombre encima
    for ro in [r for r in rotulos if 0 < len(r.texto.strip()) <= 3]:
        if any(c[0] <= (ro.x0 + ro.x1) // 2 <= c[2] and c[1] <= (ro.y0 + ro.y1) // 2 <= c[3]
               for c, *_ in muxes + demuxes):
            continue          # un código dentro de un mux/demux no es el «x1» de un pin circular
        alto = max(1, ro.y1 - ro.y0)
        if alto >= 3 * max(1, ro.x1 - ro.x0):
            continue          # un trozo de trazo vertical no es el texto «x1» dentro de un círculo
        encima = [o for o in rotulos
                  if o is not ro and _NOMBRE.match(o.texto) and not _ANCHO_PIN.fullmatch(o.texto)
                  and ro.y0 - 3 * alto <= o.y1 <= ro.y0
                  and abs((o.x0 + o.x1) - (ro.x0 + ro.x1)) <= 4 * alto]
        # el contorno del círculo, visto como trazos cortos alrededor del «x1»
        # (en coordenadas dobladas, para seguir en enteros: radio de 2,5 veces la letra)
        cx2, cy2 = ro.x0 + ro.x1, ro.y0 + ro.y1
        contorno = [sg for sg in segmentos
                    if max(abs(sg.x1 - sg.x0), abs(sg.y1 - sg.y0)) <= 2 * alto
                    and max(abs(2 * sg.x0 - cx2), abs(2 * sg.x1 - cx2)) <= 5 * alto
                    and max(abs(2 * sg.y0 - cy2), abs(2 * sg.y1 - cy2)) <= 5 * alto]
        rodea = (any(sg.x1 <= ro.x0 + g for sg in contorno) and any(sg.x0 >= ro.x1 - g for sg in contorno)
                 and any(sg.y1 <= ro.y0 + g for sg in contorno) and any(sg.y0 >= ro.y1 - g for sg in contorno))
        if len(encima) == 1 and len(contorno) >= 3 and rodea:
            o = encima[0]
            rotulos.remove(o)
            segmentos = [sg for sg in segmentos if sg not in contorno]
            rotulos[rotulos.index(ro)] = RotuloE(
                min(sg.x0 for sg in contorno), min(sg.y0 for sg in contorno),
                max(sg.x1 for sg in contorno), max(sg.y1 for sg in contorno),
                o.texto, o.confianza, o.raya)
    for n, mc in enumerate(marcos):
        if n in nombre_pin:
            ro = nombre_pin[n]
            elems.append(_Elem(mc.x0, mc.y0, mc.x1, mc.y1, "terminal", ro.texto, "marco"))
            if ro.confianza < umbral:
                dudosas.append(_m("dd.esquema.nombre_dudoso", t=ro.texto, p=ro.confianza))
            continue
        dec = decodificador_por_texto(mc.texto)
        if dec is None:
            # título «DEC 3:8» / «DECODER» escrito justo encima de la caja (p. ej. ETSETB 24ps Q1)
            encima_d = [ro for ro in rotulos
                        if mc.x0 - 2 * g <= (ro.x0 + ro.x1) // 2 <= mc.x1 + 2 * g
                        and mc.y0 - max(20 * g, 3 * (ro.y1 - ro.y0)) <= ro.y1 <= mc.y0 + 2 * g]
            if encima_d:
                dec = decodificador_por_texto(
                    " ".join(ro.texto for ro in sorted(encima_d, key=lambda r: r.x0))
                    + " | " + mc.texto
                )
                if dec is not None:
                    for ro in encima_d:
                        rotulos.remove(ro)
        if dec is not None:
            elems.append(_Elem(mc.x0, mc.y0, mc.x1, mc.y1, "puerta", "DEC", "decodificador", codigos=dec))
            continue
        bi = biestable_por_texto(mc.texto)
        if bi is not None:
            filas = pines_por_filas(mc.texto)
            # leído por filas: el orden de arriba abajo sale del dibujo, no de los libros
            leido = filas is not None and sorted(filas) == sorted(bi[1])
            _palabras = mc.texto.upper().replace("|", " ").split()
            _q = next((w for w in _palabras if w in _PIN_Q or _PIN_Q_NUM.fullmatch(w)), "")
            elems.append(_Elem(mc.x0, mc.y0, mc.x1, mc.y1, "puerta", bi[0], "biestable",
                               pines=filas if leido else bi[1], leido=leido,
                               editor=mc.texto.upper().strip() in _BIESTABLE_EDITOR,
                               q_nom=_q.rstrip("'"),
                               reloj_abajo="^" in _palabras))
            continue
        forma = simbolo_por_forma(mc.simbolos)
        ocr = _simbolo_ocr(mc.texto)
        # una letra con agujeros (A, B, D…) tiene la forma de «&»: si el OCR lee un nombre,
        # es un terminal (si el OCR se equivoca y era una puerta, tendrá cables a los dos
        # lados y la lectura falla cerrada)
        if forma == "&" and ocr is None and _NOMBRE.match(mc.texto):
            forma = None
        if forma is not None:
            dudoso = False
            # Tesseract no conoce «≥»: lee «=1» en un «≥1»; esa pareja la decide la forma
            if ocr is not None and ocr != forma and {ocr, forma} != {"=1", "≥1"}:
                dudosas.append(_m("dd.esquema.simbolo_dudoso", x=mc.x0, y=mc.y0, forma=forma, ocr=mc.texto))
                dudoso = True
            elems.append(_Elem(mc.x0, mc.y0, mc.x1, mc.y1, "puerta", forma, "marco", dudoso=dudoso))
        elif _NOMBRE.match(mc.texto) and ocr is None:
            elems.append(_Elem(mc.x0, mc.y0, mc.x1, mc.y1, "terminal", mc.texto, "marco"))
            if mc.confianza < umbral:
                dudosas.append(_m("dd.esquema.nombre_dudoso", t=mc.texto, p=mc.confianza))
        else:
            return LecturaEsquema(error=_m("dd.esquema.marco_sin_entender", x=mc.x0, y=mc.y0),
                                  dudosas=tuple(dudosas))
    # el triángulo del reloj dentro de la caja de un biestable no es una puerta
    cajas_b = [el for el in elems if el.tipo == "biestable"]
    cuerpos = [cu for cu in cuerpos if not any(b.x0 - g <= cu.x0 and cu.x1 <= b.x1 + g and b.y0 - g <= cu.y0
                                               and cu.y1 <= b.y1 + g for b in cajas_b)]
    for cu in cuerpos:
        sim = simbolo_por_perfil(cu.forma, cu.arco)
        if sim is None:
            return LecturaEsquema(error=_m("dd.esquema.cuerpo_sin_entender", x=cu.x0, y=cu.y0),
                                  dudosas=tuple(dudosas))
        if cu.salida_alta > 2 * g + 2:
            # una burbuja que no se ha reconocido haría leer NAND como AND sin aviso
            return LecturaEsquema(error=_m("dd.esquema.salida_dudosa", x=cu.x0, y=cu.y0),
                                  dudosas=tuple(dudosas))
        elems.append(_Elem(cu.x0, cu.y0, cu.x1, cu.y1, "puerta", sim, "cuerpo",
                           giro=cu.giro, fondo=cu.forma.fondo))
    for caja, _sel, _arriba, cods in muxes:
        elems.append(_Elem(*caja, "puerta", "MUX", "mux", codigos=cods))
    for caja, _sel, _arriba, cods in demuxes:
        elems.append(_Elem(*caja, "puerta", "DEMUX", "demux", codigos=cods))
    for cx0, cy0, cx1, cy1, valor, ax, ay in constantes:
        if valor in CONSTANTES:
            elems.append(_Elem(cx0, cy0, cx1, cy1, "terminal", valor, "simbolo", punto=(ax, ay)))
    elems += bies_trazo
    elems += nots_girados_elems
    elems.sort(key=lambda e: (e.x0, e.y0))
    # rótulos: solo los que están junto al extremo **libre** (que no toca otro cable) de un
    # cable horizontal; un codo o una «T» cerca de un nombre no es su cable (medido: la
    # salida de una puerta que doblaba junto a «Y» se tomaba por el cable de «Y»)
    def _junto_a_puerta(x, y):
        return any(e2.tipo != "rotulo" and e2.x0 - 2 * t <= x <= e2.x1 + 2 * t
                   and e2.y0 - 2 * t <= y <= e2.y1 + 2 * t for e2 in elems)

    def _junto_al_fondo(el, x, y, tol_g) -> bool:
        # un cable llega al dorso concavo de un cuerpo si acaba junto a la superficie
        # real del fondo (parabola de profundidad el.fondo), no junto a la caja: un
        # cable que pasa junto a las puntas de la caja queda lejos de la superficie a
        # media altura (medido: el de B a 42 px de la OR de img-006 frente a 19 px del
        # cable legitimo del export NOR del editor; tolerancia 7g)
        from fractions import Fraction
        alto_e = max(1, el.y1 - el.y0)
        frac = min(Fraction(1), max(Fraction(0), Fraction(y - el.y0, alto_e)))
        sup = el.x0 + (el.fondo * (el.x1 - el.x0) // 1000) * (1 - (2 * frac - 1) ** 2)
        return sup - tol_g <= x <= el.x0 + g

    # un trozo del propio borde de un biestable/marco (p. ej. borde en negrita no borrado del
    # todo) no es un cable y cortocircuitaría pines vecinos (D con CLK) al construir _redes
    def _es_borde_marco(s: SegmentoE) -> bool:
        h_s = s.y0 == s.y1
        return any(
            el.tipo in ("biestable", "marco")
            and el.x0 - g - 1 <= s.x0 and s.x1 <= el.x1 + g + 1
            and el.y0 - g - 1 <= s.y0 and s.y1 <= el.y1 + g + 1
            and ((h_s and min(abs(s.y0 - el.y0), abs(s.y0 - el.y1)) <= g + 1)
                 or (not h_s and min(abs(s.x0 - el.x0), abs(s.x0 - el.x1)) <= g + 1))
            for el in elems
        )
    segmentos = [s for s in segmentos if not _es_borde_marco(s)]
    # en foto, un extremo a pocos px de otro cable (el nudo dibujado junto al rotulo)
    # sigue siendo el arranque del cable: tolerancia menor que en impreso (medido: la
    # «A» de img-004, a 5 px del vertical con g=5, no dejaba ningun extremo libre)
    libres = _extremos_libres(segmentos, max(1, g - 1) if foto else 2 * g + 1)
    arriba_libres = _cabos_arriba(segmentos, 2 * g + 1)
    abajo_libres = _cabos_abajo(segmentos, 2 * g + 1)

    def encima(ro: RotuloE, x: int, y: int) -> bool:
        hueco = max(t, 2 * max(1, ro.y1 - ro.y0))
        return ro.x0 - g <= x <= ro.x1 + g and y - hueco <= ro.y1 <= y + g

    def debajo(ro: RotuloE, x: int, y: int) -> bool:
        hueco = max(t, 2 * max(1, ro.y1 - ro.y0))
        return ro.x0 - 2 * g <= x <= ro.x1 + 3 * g and y - g <= ro.y0 <= y + hueco

    def al_lado_abajo(ro: RotuloE, x: int, y: int) -> bool:
        alto = max(1, ro.y1 - ro.y0)
        hueco = max(t, 2 * alto)
        return (ro.y0 - alto // 2 <= y <= ro.y1 + 2 * g
                and ro.x0 - hueco <= x <= ro.x1 + hueco
                and not _junto_a_puerta(x, y))
    for ro in rotulos:
        alto = max(1, ro.y1 - ro.y0)
        hueco = max(t, 2 * alto)
        junto = any(ro.y0 - g <= y <= ro.y1 + 2 * g
                    and ((lado == 0 and ro.x1 - g <= x <= ro.x1 + hueco)
                         or (lado == 1 and ro.x0 - hueco <= x <= ro.x0 + g))
                    for (i, lado), (x, y) in libres.items())
        # o encima del extremo libre de un cable vertical (una seleccion que baja)
        junto = junto or any(encima(ro, x, y) for x, y in arriba_libres.values())
        # o encima o justo debajo del extremo de un cable horizontal libre («Clk» sobre su linea,
        # UCI 6.9; «x0» debajo del arranque y «z0..z3» sobre el extremo derecho en ETSETB T2-27)
        hueco_arriba = max(2 * g, ro.y1 - ro.y0) + g
        junto = junto or (not junto and (ro.texto in ("l", "I") or _ROTULO.match(ro.texto)) and any(
            ((ro.y1 - g <= y <= ro.y1 + hueco_arriba and ro.x0 - hueco <= x <= ro.x1 + hueco)
             or (lado == 0 and ro.y0 - hueco_arriba <= y < ro.y0 - g and ro.x1 - g <= x <= ro.x1 + hueco))
            and not _junto_a_puerta(x, y)
            for (i, lado), (x, y) in libres.items()
            if _horizontal(segmentos[i])))
        junto = junto or any(debajo(ro, x, y) for x, y in abajo_libres.values())
        junto = junto or any(al_lado_abajo(ro, x, y) for x, y in abajo_libres.values())
        if not junto or not ro.texto or not any(c.isalnum() for c in ro.texto):
            continue                      # (un trozo de trazo sin letras no es un nombre)
        if ro.texto in ("l", "I") and not ro.raya and ro.confianza < umbral:
            elems.append(_Elem(ro.x0, ro.y0, ro.x1, ro.y1, "terminal", "1", "rotulo"))
            dudosas.append(_m("dd.esquema.nombre_dudoso", t=ro.texto, p=ro.confianza))
            continue
        if ro.texto in CONSTANTES and not ro.raya:
            # una constante 0/1 escrita en el extremo de un cable de entrada
            elems.append(_Elem(ro.x0, ro.y0, ro.x1, ro.y1, "terminal", ro.texto, "rotulo"))
            continue
        mr = _ROTULO.match(ro.texto)
        if mr is None:
            return LecturaEsquema(error=_m("dd.esquema.rotulo_sin_entender", t=ro.texto, x=ro.x0, y=ro.y0),
                                  dudosas=tuple(dudosas))
        nombre = mr.group(1)
        # dos o más selecciones bajo un mismo rótulo («ab» sobre los dos cables de un mux 4:1,
        # medido: Toronto ECE241 2007 Q6(ii)-a): una letra por cable, de izquierda a derecha;
        # si las letras no salen únicas, no se reparte y falla cerrado más abajo
        cables = sorted({x for x, y in arriba_libres.values() if encima(ro, x, y)})
        reparto = None
        if len(cables) >= 2 and len(nombre) >= len(cables) and nombre.isalpha():
            idxs = [round((x - ro.x0) * (len(nombre) - 1) / max(1, ro.x1 - ro.x0)) for x in cables]
            if len(set(idxs)) == len(idxs):
                reparto = idxs
        if reparto is not None:
            for j in reparto:
                x0s = ro.x0 + (ro.x1 - ro.x0) * j // len(nombre)
                x1s = ro.x0 + (ro.x1 - ro.x0) * (j + 1) // len(nombre)
                elems.append(_Elem(x0s, ro.y0, x1s, ro.y1, "terminal", nombre[j], "rotulo", ro.raya,
                               dudoso=ro.confianza < umbral))
                if ro.confianza < umbral:
                    dudosas.append(_m("dd.esquema.nombre_dudoso", t=ro.texto, p=ro.confianza))
            continue
        sobre = ro.raya or any(
            _horizontal(sg) and ro.y0 - 4 * g <= sg.y0 <= ro.y0 - g
            and ro.x0 - g <= sg.x0 and sg.x1 <= ro.x1 + 2 * g
            and not any(j != i and o.x0 - t <= ex <= o.x1 + t and o.y0 - t <= ey <= o.y1 + t
                        for j, o in enumerate(segmentos) for ex, ey in _extremos(sg))
            for i, sg in enumerate(segmentos))
        elems.append(_Elem(ro.x0, ro.y0, ro.x1, ro.y1, "terminal", nombre, "rotulo", sobre,
                       dudoso=ro.confianza < umbral))
        if ro.confianza < umbral:
            dudosas.append(_m("dd.esquema.nombre_dudoso", t=ro.texto, p=ro.confianza))
    # burbujas: a la derecha de una puerta (salida negada) o a la izquierda (no se admite)
    negada = [False] * len(elems)
    burbujas_in: dict[int, list[tuple[int, int, int]]] = {}
    for ax, ay, r in anillos:
        if any(el.clase == "terminal" and el.x0 <= ax <= el.x1 and el.y0 <= ay <= el.y1 for el in elems) or any(ro.x0 <= ax <= ro.x1 and ro.y0 <= ay <= ro.y1 for ro in rotulos_todos):
            continue                      # el círculo de un terminal «(F)» (UW CSE 369)
        salida = False
        for k, el in enumerate(elems):
            if el.tipo not in ("rotulo", "simbolo") and (
                    (not el.giro and el.y0 <= ay <= el.y1 and ax - r <= el.x1 + 2 * t and ax + r >= el.x1 - g and r <= 5 * g)
                    or (el.giro == "abajo" and el.x0 <= ax <= el.x1 and ay - r <= el.y1 + 2 * t and ay + r >= el.y1 - g and r <= 5 * g)
                    or (el.giro == "arriba" and el.x0 <= ax <= el.x1 and ay + r >= el.y0 - 2 * t and ay - r <= el.y0 + g and r <= 5 * g)):
                negada[k] = salida = True
        if salida:
            continue                      # la burbuja de salida de una puerta no es de otra
        for k, el in enumerate(elems):
            if el.tipo in ("rotulo", "simbolo") or not el.y0 <= ay <= el.y1:
                continue
            if el.clase == "puerta" and el.x0 - r - g <= ax + r and ax <= (el.x0 + el.x1) // 2:
                # burbuja en una entrada (en el fondo cóncavo de una OR, dentro de la caja):
                # esa entrada va negada (medido en UW CSE 369)
                burbujas_in.setdefault(k, []).append((ax, ay, r))
    u = _redes(segmentos, puntos, g // 2 + 2, 2 * g + 1, 2 * g if foto else 3 * g,
               [(el.x0, el.y0, el.x1, el.y1) for el in elems if el.tipo != "rotulo"]
               + [(ax - r, ay - r, ax + r, ay + r) for ax, ay, r in anillos], ancha=foto)
    tam_red: dict[int, int] = {}   # fragmentos diminutos sin red ni terminal no son pines
    for i in range(len(segmentos)):
        tam_red[u.raiz(i)] = tam_red.get(u.raiz(i), 0) + 1
    # pines: extremo de un segmento junto a un lado del elemento
    entradas_de: dict[int, list[tuple[int, int]]] = {}      # elemento → [(y, red)]
    pin_negado: set[tuple[int, int]] = set()                 # (elemento, y) con burbuja
    usadas_in: set = set()
    salida_de: dict[int, set[int]] = {}
    salida_y: dict[int, list[tuple[int, int]]] = {}         # biestable → [(y, red)]
    libres_h_izq = [
        (xx, yy) for (j, ld), (xx, yy) in libres.items()
        if ld == 0 and _horizontal(segmentos[j])
    ]
    directo_izq_rot = {
        k for k, el in enumerate(elems)
        if el.tipo == "rotulo" and any(
            el.y0 - g <= yy <= el.y1 + g
            and el.x1 - g <= xx <= el.x1 + max(t, 2 * max(1, el.y1 - el.y0))
            for xx, yy in libres_h_izq
        )
    }
    for i, s in enumerate(segmentos):
        horizontal = s.y0 == s.y1
        if i in arriba_libres:
            for k, el in enumerate(elems):
                if el.tipo == "rotulo" and encima(RotuloE(el.x0, el.y0, el.x1, el.y1, "", 0, False), *arriba_libres[i]):
                    salida_de.setdefault(k, set()).add(u.raiz(i))
        for lado, (x, y) in enumerate(_extremos(s)):
            for k, el in enumerate(elems):
                if el.tipo == "simbolo":
                    continue
                if el.giro:
                    if s.x0 != s.x1:
                        continue          # a una puerta vertical solo le entran/salen cables verticales
                    y_entrada = el.y1 if el.giro == "arriba" else el.y0
                    y_salida = el.y0 if el.giro == "arriba" else el.y1
                    hondo_g = (el.fondo * (el.y1 - el.y0) // 1000) if el.fondo else 0
                    if ((el.giro == "abajo" and y_entrada - t <= y <= y_entrada + hondo_g + t)
                            or (el.giro == "arriba" and abs(y - y_entrada) <= t)) and el.x0 - g <= x <= el.x1 + g \
                            and (tam_red[u.raiz(i)] > 1 or abs(s.y1 - s.y0) >= 4 * g) \
                            and (el.valor != "1" or abs(2 * x - el.x0 - el.x1) <= (el.x1 - el.x0) // 2):
                        entradas_de.setdefault(k, []).append((x if el.giro == "abajo" and el.tipo == "cuerpo" else y, u.raiz(i)))
                    elif el.x0 - g <= x <= el.x1 + g and (
                            abs(y - y_salida) <= t
                            or (el.giro == "arriba" and negada[k] and y_salida - 4 * t <= y <= y_salida + g)
                            or (el.giro == "abajo" and negada[k] and y_salida - g <= y <= y_salida + 4 * t)):
                        salida_de.setdefault(k, set()).add(u.raiz(i))
                        salida_y.setdefault(k, []).append((y, u.raiz(i)))
                    continue          # su cable se le une por su punto, no por proximidad
                if (el.clase == "terminal" and el.tipo == "marco" and not horizontal
                        and el.y1 - el.y0 > el.x1 - el.x0 and el.x0 <= x <= el.x1):
                    if lado == 1 and el.y0 - t <= y <= el.y0 + g:
                        entradas_de.setdefault(k, []).append((y, u.raiz(i)))
                    elif lado == 0 and el.y1 - g <= y <= el.y1 + t:
                        salida_de.setdefault(k, set()).add(u.raiz(i))
                    continue
                if not el.y0 - g <= y <= el.y1 + g:
                    if not (el.tipo == "rotulo" and horizontal
                            and ((el.y1 + g < y <= el.y1 + max(2 * g, el.y1 - el.y0) + g
                                  and el.x0 - max(2 * g, el.y1 - el.y0) - g <= x
                                  <= el.x1 + max(2 * g, el.y1 - el.y0) + g)
                                 or (lado == 0 and el.y0 - max(2 * g, el.y1 - el.y0) - g <= y < el.y0 - g
                                     and el.x1 - g <= x <= el.x1 + max(t, 2 * max(1, el.y1 - el.y0))))):
                        continue
                if el.tipo == "rotulo":
                    hueco = max(t, 2 * max(1, el.y1 - el.y0))
                    if (i, lado) not in libres:
                        continue
                    directo_izq = k in directo_izq_rot
                    if horizontal and lado == 0 and ((el.y0 - g <= y <= el.y1 + g and el.x1 - g <= x <= el.x1 + hueco)
                                                     or (not salida_de.get(k) and not directo_izq
                                                         and ((el.y1 + g < y <= el.y1 + max(2 * g, el.y1 - el.y0) + g
                                                               and el.x0 - hueco <= x <= el.x1 + hueco)
                                                              or (el.y0 - max(2 * g, el.y1 - el.y0) - g <= y < el.y0 - g
                                                                  and el.x1 - g <= x <= el.x1 + hueco))
                                                         and not _junto_a_puerta(x, y))):
                        salida_de.setdefault(k, set()).add(u.raiz(i))
                    elif horizontal and lado == 1 and ((el.y0 - g <= y <= el.y1 + g and el.x0 - hueco <= x <= el.x0 + g)
                                                       or (not entradas_de.get(k) and not salida_de.get(k) and not directo_izq
                                                           and el.y1 - g <= y <= el.y1 + max(2 * g, el.y1 - el.y0) + g
                                                           and el.x0 - hueco <= x <= el.x1 + hueco
                                                           and not _junto_a_puerta(x, y))):
                        entradas_de.setdefault(k, []).append((y, u.raiz(i)))
                    continue
                if (el.x0 - g <= s.x0 and s.x1 <= el.x1 + g and el.y0 - g <= s.y0
                        and s.y1 <= el.y1 + g
                        and ((horizontal and min(abs(s.y0 - el.y0), abs(s.y0 - el.y1)) <= g)
                             or (not horizontal and min(abs(s.x0 - el.x0), abs(s.x0 - el.x1)) <= g))):
                    continue          # un trozo del propio borde de la caja, no un cable
                derecha = max([el.x1] + [ax + r for ax, ay, r in anillos
                                             if ax - r <= el.x1 + 2 * t and ax + r >= el.x1 - g and el.y0 <= ay <= el.y1]
                                + [el.x1 + 2 * r for ax, ay, r in anillos
                                   if ax - r <= el.x1 + 2 * t and ax + r >= el.x1 - g and el.y0 <= ay <= el.y1])
                tol_sup = 12 * g if any(elems[k2].clase == "puerta" and u.raiz(i) in salida_de.get(k2, ())
                                       for k2 in range(len(elems))) else 10 * g
                bb = next((b for b in burbujas_in.get(k, ())
                           if abs(y - b[1]) <= max(b[2], g) and b[0] - 2 * b[2] - t - g <= x <= b[0] + b[2] + t),
                          None)
                if bb is not None:
                    entradas_de.setdefault(k, []).append((y, u.raiz(i)))
                    pin_negado.add((k, y))
                    usadas_in.add((k, bb))
                elif (((el.tipo == "cuerpo" and el.fondo and foto and _junto_al_fondo(el, x, y, tol_sup))
                        or (not (el.tipo == "cuerpo" and el.fondo and foto) and el.x0 - t <= x <= el.x0 + g))
                        and (tam_red[u.raiz(i)] > 1
                             or (s.x0 != s.x1 and ((s.x1 - s.x0) + abs(s.y1 - s.y0) >= 4 * g
                                                   or el.x0 - x < g
                                                   or (s.x1 - s.x0 >= 2 * g and el.x0 - x <= g
                                                       and any(o is not el and o.x1 - g <= s.x0 <= o.x1 + 2 * g
                                                               and o.y0 - g <= s.y0 <= o.y1 + g for o in elems)))))):
                    entradas_de.setdefault(k, []).append((y, u.raiz(i)))
                elif el.x1 - g <= x <= derecha + t + (g if derecha > el.x1 else 0) and (
                        el.clase != "puerta" or el.tipo in ("biestable", "decodificador", "demux")
                        or abs(2 * y - el.y0 - el.y1) <= (max(2 * g, (el.y1 - el.y0) // 4)
                                                          if el.tipo == "cuerpo" else (el.y1 - el.y0) // 2)):
                    # la salida de una puerta sale a media altura (medido: un cable que pasa
                    # por debajo de una NOR, en UW CSE 369, se tomaba por su salida); la de un
                    # biestable, Q arriba y Q' abajo
                    salida_de.setdefault(k, set()).add(u.raiz(i))
                    salida_y.setdefault(k, []).append((y, u.raiz(i)))
    # rótulos junto al extremo inferior libre de un cable vertical (al lado o debajo): se
    # emparejan tras los horizontales; al lado se toma el cable conectado más cercano para no
    # coger el trazo aislado de una letra («l» de «clk») ni dos cabos vecinos a la vez
    for k, el in enumerate(elems):
        if el.tipo != "rotulo" or salida_de.get(k) or entradas_de.get(k):
            continue
        ro_k = RotuloE(el.x0, el.y0, el.x1, el.y1, "", 0, False)
        alto_k = max(1, el.y1 - el.y0)
        cands_lado = [(i, pt) for i, pt in abajo_libres.items()
                      if al_lado_abajo(ro_k, *pt)
                      and (tam_red[u.raiz(i)] > 1 or (segmentos[i].y1 - segmentos[i].y0) > 2 * alto_k)]
        if cands_lado:
            i_best, _pt = min(cands_lado, key=lambda ip: (
                max(0, el.x0 - ip[1][0], ip[1][0] - el.x1),
                max(0, el.y0 - ip[1][1], ip[1][1] - el.y1),
            ))
            salida_de.setdefault(k, set()).add(u.raiz(i_best))
            continue
        for i, pt in abajo_libres.items():
            if debajo(ro_k, *pt):
                salida_de.setdefault(k, set()).add(u.raiz(i))
    # entradas asíncronas de un biestable: cables verticales que llegan al borde de arriba o al
    # de abajo de la caja (con o sin burbuja), lejos de las esquinas
    asinc_de: dict[int, list[tuple[int, int, int, bool]]] = {}   # biestable → [(0 arriba/1 abajo, x, red, burbuja)]
    rmax = max((r for _x, _y, r in anillos), default=0)
    for i, s in enumerate(segmentos):
        if s.x0 != s.x1:
            continue          # solo verticales (una diagonal tampoco es una asíncrona)
        for k, el in enumerate(elems):
            if el.tipo != "biestable" or not el.x0 + t < s.x0 < el.x1 - t:
                continue
            for lado in (0, 1):
                borde = el.y0 if lado == 0 else el.y1
                y = s.y1 if lado == 0 else s.y0
                hueco = 2 * rmax + t
                if (lado == 0 and s.y0 < borde and borde - hueco <= y <= borde + g) or \
                        (lado == 1 and s.y1 > borde and borde - g <= y <= borde + hueco):
                    burbuja = any(_cerca(ax, s.x0, r + g) and abs(ay - (borde - r if lado == 0 else borde + r)) <= r + t
                                  for ax, ay, r in anillos)
                    if not burbuja and abs(y - borde) > t:
                        continue
                    asinc_de.setdefault(k, []).append((lado, s.x0, u.raiz(i), burbuja))
    # un punto de unión pegado a la entrada de una puerta, en un cable vertical, sin ningún
    # tramo horizontal: el ramal hacia la puerta es más corto que un trazo y no se ha visto
    # (medido: el fondo cóncavo de una OR ANSI a escala 2,5). Es un pin de esa puerta.
    for px, py, pr in puntos:
        if any(_horizontal(s) and _cerca(s.y0, py, t) and s.x0 - pr - t <= px <= s.x1 + pr + t
               for s in segmentos):
            continue
        vert = next((i for i, s in enumerate(segmentos) if s.x0 == s.x1
                     and _cerca(s.x0, px, t) and s.y0 - t <= py <= s.y1 + t), None)
        if vert is None:
            continue
        for k, el in enumerate(elems):
            if (el.clase == "puerta" and el.y0 <= py <= el.y1 and px < el.x0
                    and el.x0 - t <= px + pr
                    and not any(_cerca(y, py, 2 * g) for y, _r in entradas_de.get(k, ()))):
                entradas_de.setdefault(k, []).append((py, u.raiz(vert)))
    selecciones: dict[int, list[int]] = {}       # multiplexor → redes de selección (izq. a der.)
    sel_x: dict[int, list[int]] = {}
    for caja, sels, arriba, _cods in muxes:
        k = next(k for k, el in enumerate(elems) if el.tipo == "mux" and (el.x0, el.y0, el.x1, el.y1) == caja)
        for sel in sels:
            i = next(i for i, sg in enumerate(segmentos) if sg is sel)
            selecciones.setdefault(k, []).append(u.raiz(i))
            sel_x.setdefault(k, []).append(sel.x0)
            # la selección, aparte de las entradas de datos: (y fuera de la caja, red)
            entradas_de.setdefault(k, []).append((caja[1] - 1 if arriba else caja[3] + 1, u.raiz(i)))
    for caja, sels, arriba, _cods in demuxes:
        k = next(k for k, el in enumerate(elems) if el.tipo == "demux" and (el.x0, el.y0, el.x1, el.y1) == caja)
        for sel in sels:
            i = next(i for i, sg in enumerate(segmentos) if sg is sel)
            selecciones.setdefault(k, []).append(u.raiz(i))
            sel_x.setdefault(k, []).append(sel.x0)
            entradas_de.setdefault(k, []).append((caja[1] - 1 if arriba else caja[3] + 1, u.raiz(i)))
    # una constante dibujada (VDD con flecha, masa con barras) mueve el cable más cercano a
    # su punto de unión; sin cable cercano no mueve nada y la entrada queda sin origen
    for k, el in enumerate(elems):
        if el.tipo != "simbolo" or el.punto is None or not segmentos:
            continue
        ax, ay = el.punto
        cerca = min(range(len(segmentos)), key=lambda i: _dist2_punto_seg(ax, ay, segmentos[i]))
        if _dist2_punto_seg(ax, ay, segmentos[cerca]) <= (3 * g) ** 2:
            salida_de.setdefault(k, set()).add(u.raiz(cerca))
    for k, bs in burbujas_in.items():
        for b in bs:
            if (k, b) not in usadas_in:      # una burbuja de entrada sin cable: no se adivina
                return LecturaEsquema(error=_m("dd.esquema.burbuja_entrada", x=b[0], y=b[1]))
    # un trazo que no llega a ningún pin y cruza un cable que sí se usa es tinta sin explicar
    # sobre ese cable (medido: un inversor de 16 px en UW CSE 369, Sp24, no se reconoció; el
    # cable se leía de lado a lado a través de él y la entrada perdía su negación sin aviso)
    usadas = {r for ys in entradas_de.values() for _y, r in ys}
    usadas |= {r for rs in salida_de.values() for r in rs}
    usadas |= {red for ws in asinc_de.values() for _l, _x, red, _b in ws}
    def cubierto(horizontal: bool, fijo: int, pos: int) -> bool:
        return any(u.raiz(j) in usadas and _horizontal(o) == horizontal
                   and _cerca(o.y0 if horizontal else o.x0, fijo, g)
                   and (o.x0 if horizontal else o.y0) <= pos <= (o.x1 if horizontal else o.y1)
                   for j, o in enumerate(segmentos))
    for i, a in enumerate(segmentos):
        if u.raiz(i) in usadas or i in u.arcos:
            continue
        if _horizontal(a):
            cruzado = next(((x, a.y0) for x in range(a.x0 + g + 1, a.x1 - g)
                            if cubierto(False, x, a.y0 - g) and cubierto(False, x, a.y0 + g)), None)
        else:
            cruzado = next(((a.x0, y) for y in range(a.y0 + g + 1, a.y1 - g)
                            if cubierto(True, y, a.x0 - g) and cubierto(True, y, a.x0 + g)), None)
        if cruzado is not None:
            return LecturaEsquema(error=_m("dd.esquema.trazo_cruzado", x=cruzado[0], y=cruzado[1]),
                                  dudosas=tuple(dudosas))
    # nombres
    nombres: list[str] = []
    n_puerta = 0
    vistos: set[str] = set()
    for el in elems:
        if el.clase == "puerta":
            n_puerta += 1
            nombres.append(f"G{n_puerta}")
        else:
            if el.tipo == "marco" and el.valor in vistos:
                return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=el.valor))
            vistos.add(el.valor)
            nombres.append(el.valor)
    # un terminal llamado como una puerta (G1…) haría ambigua la lista
    puertas_n = {nombres[k] for k, el in enumerate(elems) if el.clase == "puerta"}
    for el in elems:
        if el.clase == "terminal" and el.valor in puertas_n:
            return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=el.valor))
    en_pines = {r for ys in entradas_de.values() for _y, r in ys}
    en_pines |= {red for ws in asinc_de.values() for _l, _x, red, _b in ws}
    salidas_puerta = {r for k2, e2 in enumerate(elems) if e2.clase == 'puerta' for r in salida_de.get(k2, ())}
    entradas_term: list[str] = []
    salidas_term: list[tuple[str, int]] = []
    avisos: list[str] = []
    negadas: dict[str, str] = {}             # entrada con raya → puerta NOT implícita
    for k, el in enumerate(elems):
        if el.clase != "terminal":
            continue
        izq, der = entradas_de.get(k, []), salida_de.get(k, set())
        if el.tipo == "rotulo" and len({r for _y, r in izq}) > 1:
            izq = [(y, r) for y, r in izq if r in salidas_puerta]
            if len({r for _y, r in izq}) > 1:
                # dos raices con puerta (el arco de la burbuja de salida tambien se
                # registro como salida, medido: UCI P2b): manda la del extremo mas
                # cercano al centro del rotulo, que es el cable que llega a el
                cy = (el.y0 + el.y1) // 2
                mejor = min((abs(y - cy), r) for y, r in izq)[1]
                izq = [(y, r) for y, r in izq if r == mejor]
        if izq and der:
            if el.tipo == "rotulo":
                # rótulo suelto sobre cables interiores (p. ej. «D1»/«D0» entre la lógica y
                # el biestable D en ETSETB 3.1, res. 16): es anotación de red, no un terminal
                avisos.append(_m("dd.esquema.rotulo_suelto", t=el.valor))
                salida_de.pop(k, None)
                continue
            return LecturaEsquema(error=_m("dd.esquema.terminal_dos_lados", t=el.valor))
        if len(der) > 1 or len({red for _y, red in izq}) > 1:
            if el.tipo == "rotulo" and (
                el.dudoso or any(e.tipo == "marco" and e.clase == "terminal" for e in elems)
            ):
                # un rotulo suelto sobre varios cables (dudoso o anotación de red interna en un
                # esquema que ya usa terminales recuadrados/pentagonales): se ignora como terminal
                avisos.append(_m("dd.esquema.rotulo_suelto", t=el.valor))
                salida_de.pop(k, None)
                continue
            return LecturaEsquema(error=_m("dd.esquema.terminal_varios_cables", t=el.valor,
                                           n=max(len(der), len({red for _y, red in izq}))))
        if el.valor in CONSTANTES:
            if izq:                       # una salida no se llama «0» ni «1»
                return LecturaEsquema(error=_m("dd.esquema.rotulo_sin_entender", t=el.valor, x=el.x0, y=el.y0))
            if der and _m("dd.esquema.constante", t=el.valor) not in avisos:
                avisos.append(_m("dd.esquema.constante", t=el.valor))
            continue
        if der:
            if el.tipo == 'rotulo' and (not (der & en_pines) or (der & salidas_puerta)):
                avisos.append(_m('dd.esquema.rotulo_suelto', t=el.valor))
                salida_de.pop(k, None)
                continue
            if el.valor not in entradas_term:
                entradas_term.append(el.valor)
                if el.valor == "O":
                    avisos.append(_m("dd.esquema.letra_o"))
            if el.negado:
                if el.valor not in negadas:
                    n_puerta += 1
                    negadas[el.valor] = f"G{n_puerta}"
                    avisos.append(_m("dd.esquema.entrada_negada", t=el.valor))
                nombres[k] = negadas[el.valor]
        elif izq:
            if el.tipo == 'rotulo' and not ({r for _y, r in izq} & salidas_puerta):
                avisos.append(_m('dd.esquema.rotulo_suelto', t=el.valor))
                continue
            if el.negado:
                return LecturaEsquema(error=_m("dd.esquema.salida_negada", t=el.valor))
            if any(n == el.valor for n, _k in salidas_term):
                return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=el.valor))
            salidas_term.append((el.valor, k))
        elif el.tipo == "marco":
            avisos.append(_m("dd.esquema.entrada_sin_usar", t=el.valor))
    for nombre, _k in salidas_term:
        if nombre in entradas_term:
            return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=nombre))
    # quién mueve cada red
    origen: dict[int, list[int]] = {}
    for k, redes in salida_de.items():
        for red in redes:
            origen.setdefault(red, []).append(k)
    for red, ks in origen.items():
        if len(ks) > 1:
            if all(elems[k].tipo == "rotulo" for k in ks):
                distintos = sorted({nombres[k] for k in ks})
                if len(distintos) > 1:
                    # un segundo nombre dudoso en la misma red (un trozo del trazo leido
                    # como palabra: medido «Na» con 62 % sobre el cable x en ETSETB 3.1,
                    # res. 16, frente a la x segura) no crea una segunda entrada: se
                    # conserva el nombre seguro y la lectura queda marcada dudosa
                    limpios = [k for k in ks if not elems[k].dudoso]
                    if limpios and len({nombres[k] for k in limpios}) == 1:
                        for k in ks:
                            if k not in limpios:
                                avisos.append(_m("dd.esquema.rotulo_suelto", t=nombres[k]))
                        origen[red] = limpios[:1]
                        continue
                if len(distintos) == 1:
                    origen[red] = ks[:1]          # el mismo rótulo de entrada, repetido
                    continue
                return LecturaEsquema(error=_m("dd.esquema.dos_nombres_red", v=", ".join(distintos)))
            return LecturaEsquema(error=_m("dd.esquema.dos_origenes", n=len(ks),
                                           v=", ".join(nombres[k] for k in ks)))

    # la salida Q' de un biestable (la de abajo, si tiene dos) es NOT(Q)
    fuente_fija: dict[int, str] = {}
    puertas: list[PuertaLeida] = [PuertaLeida(gn, "NOT", (v,)) for v, gn in negadas.items()]
    for k, el in enumerate(elems):
        if el.tipo != "biestable":
            continue
        sal = _por_pin(salida_y.get(k, []), t)
        if len(sal) > 2:
            return LecturaEsquema(error=_m("dd.esquema.biestable_salidas", g=nombres[k], n=len(sal)))
        if len(sal) == 2:
            n_puerta += 1
            fuente_fija[sal[1][1]] = f"G{n_puerta}"
            puertas.append(PuertaLeida(f"G{n_puerta}", "NOT", (nombres[k],), (el.x0, el.y0, el.x1, el.y1)))
        elif len(sal) == 1 and (sal[0][0] > (el.y0 + el.y1) // 2 + (el.y1 - el.y0) // 6 or negada[k]):
            # un solo cable a la derecha, claramente en el tercio inferior o con burbuja en Q: es Q' y Q no se usa
            # (medido: 4. FF de Toronto 2005 Q3; FF Espera one-hot de ETSETB DD_ExF_24ts P3a; una Q centrada
            # unos píxeles por debajo del centro como en ETSETB DD_ExF_23ts P2 no es Q')
            n_puerta += 1
            fuente_fija[sal[0][1]] = f"G{n_puerta}"
            puertas.append(PuertaLeida(f"G{n_puerta}", "NOT", (nombres[k],), (el.x0, el.y0, el.x1, el.y1)))

    # un decodificador: cada salida es una puerta (sus entradas se resuelven más abajo)
    dec_salidas: dict[int, list[str]] = {}
    for k, el in enumerate(elems):
        if el.tipo != "decodificador":
            continue
        sal = _por_pin(salida_y.get(k, []), t)
        ent = _por_pin(entradas_de.get(k, []), t)
        n_dec, _pesos, _nums, con_en = el.codigos
        if negada[k]:
            return LecturaEsquema(error=_m("dd.esquema.decodificador_negado", x=el.x0, y=el.y0))
        n_sel = len(ent) - 1 if con_en else len(ent)
        if not 1 <= n_sel <= 3 or len(sal) != 2 ** n_sel or (n_dec is not None and n_dec != n_sel):
            return LecturaEsquema(error=_m("dd.esquema.decodificador_pines", x=el.x0, y=el.y0, n=len(ent), m=len(sal)))
        dec_salidas[k] = []
        for _y, red in sal:
            n_puerta += 1
            fuente_fija[red] = f"G{n_puerta}"
            dec_salidas[k].append(f"G{n_puerta}")

    # un desmultiplexor: cada salida es una puerta AND(dato, mintérmino(selecciones))
    demux_salidas: dict[int, list[str]] = {}
    for k, el in enumerate(elems):
        if el.tipo != "demux":
            continue
        sal = _por_pin(salida_y.get(k, []), t)
        ent = _por_pin([(y, r) for y, r in entradas_de.get(k, []) if el.y0 <= y <= el.y1], t)
        sels_r = list(selecciones.get(k, []))
        if len(ent) != 1 or not sels_r or len(sal) != 2 ** len(sels_r):
            return LecturaEsquema(error=_m("dd.esquema.demux_pines", x=el.x0, y=el.y0, n=len(ent), m=len(sal)))
        demux_salidas[k] = []
        for _y, red in sal:
            n_puerta += 1
            fuente_fija[red] = f"G{n_puerta}"
            demux_salidas[k].append(f"G{n_puerta}")

    def fuente(red: int) -> str | None:
        if red in fuente_fija:
            return fuente_fija[red]
        ks = origen.get(red)
        return nombres[ks[0]] if ks else None

    inversas: dict[str, str] = {}             # fuente → NOT de una burbuja de entrada
    for k, el in enumerate(elems):
        if el.clase != "puerta":
            continue
        if el.tipo == "mux":
            # entradas de datos: 0 arriba (como Logisim); selecciones de izquierda a derecha,
            # de más a menos peso
            pins_m = _por_pin([(y, r) for y, r in entradas_de.get(k, []) if el.y0 <= y <= el.y1], t)
            redes = [red for _y, red in pins_m]
            con_y = list(pins_m)
            sels_r = list(selecciones.get(k, []))
            if negada[k] or len(redes) != 2 ** len(sels_r):
                return LecturaEsquema(error=_m("dd.esquema.mux_pines", x=el.x0, y=el.y0, n=len(redes)))
            cods_d, cods_s = el.codigos or ((), ())
            leido_m = []
            if cods_d and len(cods_d) < len(redes):
                # solo algunos números (Logisim escribe el «0» junto a la entrada 0): tienen que
                # cuadrar con el orden de arriba abajo o con el de abajo arriba
                pos = {}
                for cy_, v, h in cods_d:
                    j = min(range(len(pins_m)), key=lambda i: abs(pins_m[i][0] - cy_))
                    if abs(pins_m[j][0] - cy_) > 2 * h or j in pos:
                        pos = None
                        break
                    pos[j] = v
                sube = pos is not None and all(v == j for j, v in pos.items())
                baja = pos is not None and all(v == len(redes) - 1 - j for j, v in pos.items())
                if sube == baja:
                    return LecturaEsquema(error=_m("dd.esquema.mux_codigos", x=el.x0, y=el.y0, u=len(redes) - 1,
                                                   v=", ".join(str(c[1]) for c in sorted(cods_d))))
                if baja:
                    con_y = con_y[::-1]
                    redes = [r for _y, r in con_y]
                leido_m.append("dd.esquema.w.datos")
            elif cods_d:
                # cada entrada, con el número escrito a su altura (el más cercano)
                asig = {}
                for j, (y, _red) in enumerate(pins_m):
                    cy_, v, h = min(cods_d, key=lambda c: abs(c[0] - y))
                    if abs(cy_ - y) > 2 * h or v in asig.values():
                        asig = None
                        break
                    asig[j] = v
                if asig is None or len(cods_d) != len(redes) or sorted(asig.values()) != list(range(len(redes))):
                    return LecturaEsquema(error=_m("dd.esquema.mux_codigos", x=el.x0, y=el.y0, u=len(redes) - 1,
                                                   v=", ".join(str(c[1]) for c in sorted(cods_d))))
                con_y = [con_y[j] for j in sorted(asig, key=lambda j: asig[j])]
                redes = [r for _y, r in con_y]
                leido_m.append("dd.esquema.w.datos")
            if cods_s and len(cods_s) == len(sels_r):
                xs = sel_x.get(k, [])
                idx = []
                for x in xs:
                    c = min(cods_s, key=lambda c: abs(c[0] - x))
                    idx.append(c[1] if abs(c[0] - x) <= 2 * c[2] else None)
                if None not in idx and sorted(idx) == list(range(len(sels_r))):
                    # de más a menos peso: S2, S1, S0
                    sels_r = [r for _i, r in sorted(zip(idx, sels_r), reverse=True)]
                    leido_m.append("dd.esquema.w.selecciones")
            fs = [fuente(red) for red in [*redes, *sels_r]]
            if any(f is None for f in fs):
                p = fs.index(None) + 1
                return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=p, g=nombres[k]))
            ds, ss = fs[:len(redes)], fs[len(redes):]
            ds = list(ds)
            for i_ds, ((py, _r), f_ds) in enumerate(zip(con_y, list(ds))):
                if (k, py) in pin_negado:
                    if f_ds not in inversas:
                        n_puerta += 1
                        inversas[f_ds] = f'G{n_puerta}'
                        puertas.append(PuertaLeida(inversas[f_ds], 'NOT', (f_ds,)))
                    ds[i_ds] = inversas[f_ds]
            caja = (el.x0, el.y0, el.x1, el.y1)
            negs = []
            for s_ in ss:
                n_puerta += 1
                negs.append(f"G{n_puerta}")
                puertas.append(PuertaLeida(negs[-1], "NOT", (s_,), caja))
            ands = []
            for v, d_ in enumerate(ds):
                lits = [ss[b] if (v >> (len(ss) - 1 - b)) & 1 else negs[b] for b in range(len(ss))]
                n_puerta += 1
                ands.append(f"G{n_puerta}")
                puertas.append(PuertaLeida(ands[-1], "AND", (d_, *lits), caja))
            puertas.append(PuertaLeida(nombres[k], "OR", tuple(ands), caja, dudosa=True))
            if len(ss) == 1:
                avisos.append(_m("dd.esquema.mux_leido", g=nombres[k], d0=ds[0], d1=ds[1], s=ss[0]))
            else:
                avisos.append(_m("dd.esquema.mux_leido_n", g=nombres[k], n=len(ds), u=len(ds) - 1,
                                 d=", ".join(ds), s=", ".join(ss)))
            if leido_m:
                avisos.append(_m("dd.esquema.orden_leido", g=nombres[k],
                                 t=_Compuesto([_m(x) for x in leido_m], "; ")))
            if len(leido_m) < 2 and not (len(ss) == 1 and leido_m):
                faltan = [c for x, c in (("dd.esquema.w.datos", "dd.esquema.w.conv_datos"),
                                         ("dd.esquema.w.selecciones", "dd.esquema.w.conv_selecciones"))
                          if x not in leido_m]
                avisos.append(_m("dd.esquema.orden_convencion", g=nombres[k],
                                 t=_Compuesto([_m(c) for c in faltan], "; ")))
            continue
        if el.tipo == "decodificador":
            ent = _por_pin(entradas_de.get(k, []), t)
            n_dec, pesos, nums, con_en = el.codigos
            fs = [fuente(red) for _y, red in ent]
            if None in fs:
                return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=fs.index(None) + 1, g=nombres[k]))
            f_en = None
            if con_en:
                fs, f_en = fs[:-1], fs[-1]
            n = len(fs)
            leido_d = []
            if pesos is not None and len(pesos) == n:
                leido_d.append("dd.esquema.w.entradas")
            else:
                pesos = tuple(range(n - 1, -1, -1))        # arriba, la de más peso
            if nums is not None and len(nums) == 2 ** n:
                leido_d.append("dd.esquema.w.salidas")
            else:
                nums = tuple(range(2 ** n))               # arriba, la 0
            caja = (el.x0, el.y0, el.x1, el.y1)
            if con_en and (k, ent[-1][0]) in pin_negado:
                if f_en not in inversas:
                    n_puerta += 1
                    inversas[f_en] = f"G{n_puerta}"
                    puertas.append(PuertaLeida(inversas[f_en], "NOT", (f_en,), caja))
                f_en = inversas[f_en]
            negs = []
            for f in fs:
                n_puerta += 1
                negs.append(f"G{n_puerta}")
                puertas.append(PuertaLeida(negs[-1], "NOT", (f,), caja))
            for gname, v in zip(dec_salidas[k], nums):
                lits = [fs[j] if (v >> pesos[j]) & 1 else negs[j] for j in range(n)]
                if con_en:
                    lits.append(f_en)
                if n == 1 and not con_en:
                    puertas.append(PuertaLeida(gname, "BUF", (lits[0],), caja, dudosa=True))
                else:
                    puertas.append(PuertaLeida(gname, "AND", tuple(lits), caja, dudosa=True))
            orden_e = sorted(range(n), key=lambda j: -pesos[j])
            avisos.append(_m("dd.esquema.decodificador_leido", g=nombres[k], n=n, m=2 ** n,
                             a=", ".join(fs[j] for j in orden_e),
                             s=", ".join(f"{v} = {gname}" for gname, v in zip(dec_salidas[k], nums))))
            if leido_d:
                avisos.append(_m("dd.esquema.orden_leido", g=nombres[k],
                                 t=_Compuesto([_m(x) for x in leido_d], "; ")))
            if len(leido_d) < 2:
                faltan = [c for x, c in (("dd.esquema.w.entradas", "dd.esquema.w.conv_entradas"),
                                         ("dd.esquema.w.salidas", "dd.esquema.w.conv_salidas"))
                          if x not in leido_d]
                avisos.append(_m("dd.esquema.orden_convencion", g=nombres[k],
                                 t=_Compuesto([_m(c) for c in faltan], "; ")))
            continue
        if el.tipo == "demux":
            ent = _por_pin([(y, r) for y, r in entradas_de.get(k, []) if el.y0 <= y <= el.y1], t)
            sal = _por_pin(salida_y.get(k, []), t)
            sels_r = list(selecciones.get(k, []))
            cods_o, cods_s = el.codigos or ((), ())
            if cods_s and len(cods_s) == len(sels_r):
                xs = sel_x.get(k, [])
                idx = [min(cods_s, key=lambda c: abs(c[0] - x)) for x in xs]
                if all(abs(c[0] - x) <= 2 * c[2] for c, x in zip(idx, xs)) and sorted(c[1] for c in idx) == list(range(len(sels_r))):
                    sels_r = [r for _i, r in sorted(zip((c[1] for c in idx), sels_r), reverse=True)]
            fs = [fuente(ent[0][1]), *(fuente(r) for r in sels_r)]
            if None in fs:
                return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=fs.index(None) + 1, g=nombres[k]))
            f_d, ss = fs[0], fs[1:]
            if (k, ent[0][0]) in pin_negado:
                if f_d not in inversas:
                    n_puerta += 1
                    inversas[f_d] = f"G{n_puerta}"
                    puertas.append(PuertaLeida(inversas[f_d], "NOT", (f_d,)))
                f_d = inversas[f_d]
            nums = list(range(len(sal)))
            if cods_o and len(cods_o) < len(sal):
                pos: dict[int, int] | None = {}
                for cy_, v, h in cods_o:
                    j = min(range(len(sal)), key=lambda i: abs(sal[i][0] - cy_))
                    if abs(sal[j][0] - cy_) > 2 * h or j in pos:
                        pos = None
                        break
                    pos[j] = v
                if pos is not None:
                    abajo = all(v == j for j, v in pos.items())
                    arriba = all(v == len(sal) - 1 - j for j, v in pos.items())
                    if arriba and not abajo:
                        nums = list(reversed(nums))
            elif cods_o and len(cods_o) == len(sal):
                asig = {}
                for j, (y_s, _r) in enumerate(sal):
                    cy_, v, h = min(cods_o, key=lambda c: abs(c[0] - y_s))
                    if abs(cy_ - y_s) <= 2 * h and v not in asig.values():
                        asig[j] = v
                if len(asig) == len(sal) and sorted(asig.values()) == list(range(len(sal))):
                    nums = [asig[j] for j in range(len(sal))]
            caja = (el.x0, el.y0, el.x1, el.y1)
            negs = []
            for s_ in ss:
                n_puerta += 1
                negs.append(f"G{n_puerta}")
                puertas.append(PuertaLeida(negs[-1], "NOT", (s_,), caja))
            for gname, v in zip(demux_salidas[k], nums):
                lits = [f_d] + [ss[b] if (v >> (len(ss) - 1 - b)) & 1 else negs[b] for b in range(len(ss))]
                puertas.append(PuertaLeida(gname, "AND", tuple(lits), caja, dudosa=True))
            avisos.append(_m("dd.esquema.demux_leido", g=nombres[k], m=len(sal), d=f_d,
                             s=", ".join(ss),
                             sal=", ".join(f"{v} = {gname}" for gname, v in zip(demux_salidas[k], nums))))
            continue
        if el.tipo == "biestable":
            pines_b = _por_pin(entradas_de.get(k, []), t)
            sincronas = tuple(x for x in el.pines if pin_asincrono(x) is None)
            asin_n = [x for x in el.pines if pin_asincrono(x) is not None]
            # cables de las asíncronas (arriba y abajo): (nombre del pin, red, activa a 0)
            cables_a = sorted({(lado, x, red, b) for lado, x, red, b in asinc_de.get(k, [])})
            unicos: list[tuple[int, int, int, bool]] = []
            for c_ in cables_a:                # un cable partido en dos trazos es uno
                if not any(c_[0] == o[0] and c_[2] == o[2] for o in unicos):
                    unicos.append(c_)
                elif c_[3]:
                    unicos = [(o[0], o[1], o[2], True) if o[0] == c_[0] and o[2] == c_[2] else o for o in unicos]
            # un arco de la burbuja del pin puede quedar como cable corto junto al cable
            # (medido: UCI 6.9 a x4, a 9 px del Reset): mismo lado y a <=3 trazos, es el mismo
            fusionados: list[tuple[int, int, int, bool]] = []
            for u_ in sorted(unicos):
                if fusionados and u_[0] == fusionados[-1][0] and u_[1] - fusionados[-1][1] <= 4 * g:
                    o = fusionados[-1]
                    red_keep = o[2] if (o[2] in origen or u_[2] not in origen) else u_[2]
                    fusionados[-1] = (o[0], o[1], red_keep, o[3] or u_[3])
                else:
                    fusionados.append(u_)
            unicos = fusionados
            reloj_desde_abajo: tuple[int, bool] | None = None
            if el.reloj_abajo and "CLK" in sincronas:
                abj = [u_ for u_ in unicos if u_[0] == 1]
                if abj:
                    clk_u = min(abj, key=lambda u_: (u_[3], u_[1]))
                    reloj_desde_abajo = (clk_u[2], clk_u[3])
                    unicos = [u_ for u_ in unicos if u_ != clk_u]
                    sincronas = tuple(x for x in sincronas if x != "CLK")
            asin: list[tuple[str, int, bool]] = []
            if el.editor and len(pines_b) == len(sincronas) + 2 and not unicos:
                # el editor dibuja PRE' y CLR' a la izquierda, debajo del reloj
                asin = [("PRE", pines_b[-2][1], True), ("CLR", pines_b[-1][1], True)]
                pines_b = pines_b[:-2]
            elif asin_n and not unicos:
                # nombres impresos en la caja sin ningun cable: el simbolo de libro lleva
                # SET/CLR aunque el dibujo no los conecte (medido: Toronto 2005 Q3); con
                # algun cable si se exige el pareo exacto, como hasta ahora
                avisos.append(_m("dd.esquema.asincrona_sin_cable", g=nombres[k],
                                 t=", ".join(asin_n)))
            elif unicos or asin_n:
                if not asin_n and len(unicos) == 1 and unicos[0][0] == 1:
                    # sin nombres de asíncronas en la caja, un solo cable abajo es el CLR
                    # (medido: el Reset de UCI 6.9, cuya burbuja ni se segmenta a x4);
                    # con dos cables sin nombre no se infiere nada y falla como hasta ahora
                    asin_n = ["CLR"]
                if not asin_n or len(unicos) != len(asin_n):
                    return LecturaEsquema(error=_m("dd.esquema.asincronas_dos", g=nombres[k], n=len(unicos),
                                                   t=", ".join(asin_n) or "PRE/CLR"))
                for a, (_lado, _x, red, b) in zip(asin_n, unicos):
                    asin.append((a.rstrip("'"), red, b or a.endswith("'")))
            if el.valor == "DLATCH" and asin:
                return LecturaEsquema(error=_m("dd.esquema.asincrona_latch", g=nombres[k]))
            if len(pines_b) != len(sincronas):
                return LecturaEsquema(error=_m("dd.esquema.biestable_pines", g=nombres[k], t=el.valor,
                                               n=len(pines_b), m=len(sincronas)))
            leidas: dict[str, str] = {}
            for nombre_pin_b, (y, red) in zip(sincronas, pines_b):
                f = fuente(red)
                if f is None:
                    return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=nombre_pin_b, g=nombres[k]))
                if (k, y) in pin_negado:       # burbuja: el reloj por flanco de bajada, o un pin negado
                    if f not in inversas:
                        n_puerta += 1
                        inversas[f] = f"G{n_puerta}"
                        puertas.append(PuertaLeida(inversas[f], "NOT", (f,)))
                    f = inversas[f]
                leidas[nombre_pin_b] = f
            if reloj_desde_abajo is not None:
                red_clk, neg_clk = reloj_desde_abajo
                f_clk = fuente(red_clk)
                if f_clk is None:
                    return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin="CLK", g=nombres[k]))
                if neg_clk:
                    if f_clk not in inversas:
                        n_puerta += 1
                        inversas[f_clk] = f"G{n_puerta}"
                        puertas.append(PuertaLeida(inversas[f_clk], "NOT", (f_clk,)))
                    f_clk = inversas[f_clk]
                leidas["CLK"] = f_clk
                sincronas = (*sincronas, "CLK")
            orden = (*BIESTABLES[el.valor], *(x for x in sincronas if x not in BIESTABLES[el.valor]))
            fs_b = [leidas[x] for x in orden]
            if asin:
                por_a: dict[str, str] = {}
                for a, red, activa0 in asin:
                    f = fuente(red)
                    if f is None:
                        return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=a, g=nombres[k]))
                    if not activa0:            # activa a 1: el pin del editor es activo a 0
                        if f not in inversas:
                            n_puerta += 1
                            inversas[f] = f"G{n_puerta}"
                            puertas.append(PuertaLeida(inversas[f], "NOT", (f,)))
                        f = inversas[f]
                    por_a[a] = f
                for a in ("PRE", "CLR"):
                    if a not in por_a:
                        por_a[a] = "1"
                        avisos.append(_m("dd.esquema.asincrona_sola", g=nombres[k],
                                         t=next(x for x in por_a if x != a)))
                fs_b += [por_a["PRE"], por_a["CLR"]]
            puertas.append(PuertaLeida(nombres[k], el.valor, tuple(fs_b),
                                       (el.x0, el.y0, el.x1, el.y1), dudosa=True))
            avisos.append(_m("dd.esquema.biestable_leido", g=nombres[k], t=el.valor,
                             pines=", ".join([*(f"{x} = {leidas[x]}" for x in sincronas),
                                              *(f"{a}' = {fs_b[-2 if a == 'PRE' else -1]}" for a, _r, _b in asin)])))
            if el.leido:
                avisos.append(_m("dd.esquema.orden_leido", g=nombres[k], t=", ".join(el.pines)))
            elif not el.editor:
                avisos.append(_m("dd.esquema.orden_libro", g=nombres[k], t=", ".join(el.pines)))
            else:
                avisos.append(_m("dd.esquema.orden_convencion", g=nombres[k], t=", ".join(
                    [*sincronas, *(("PRE'", "CLR'") if asin else ())])))
            continue
        tipo = TIPOS[(el.valor, negada[k] or el.negado)]
        pines = sorted(entradas_de.get(k, []))
        redes_vistas: list[tuple[int, bool]] = []
        for y, red in pines:
            if (red, (k, y) in pin_negado) not in redes_vistas:
                redes_vistas.append((red, (k, y) in pin_negado))
        fuentes = []
        for p, (red, neg) in enumerate(redes_vistas, 1):
            f = fuente(red)
            if f is None:
                return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=p, g=nombres[k]))
            if neg:                       # burbuja en la entrada: NOT implícita
                if f not in inversas:
                    n_puerta += 1
                    inversas[f] = f"G{n_puerta}"
                    puertas.append(PuertaLeida(inversas[f], "NOT", (f,)))
                f = inversas[f]
            fuentes.append(f)
        empatada = False
        if len(fuentes) == 1 and tipo not in UNA_ENTRADA:
            # entradas empatadas a la misma señal (una NAND/NOR usada como NOT, medido:
            # LSU hw3 4b-4d): cada pin físico ve la misma fuente y la puerta la repite
            grupos = _por_pin(pines, t)
            if len(grupos) > 1 and len({red for _y, red in grupos}) == 1:
                fuentes = fuentes * len(grupos)
                empatada = True
            elif (len(grupos) == 1 and tipo in ("AND", "NAND", "OR", "NOR")
                    and abs(2 * grupos[0][0] - el.y0 - el.y1) <= max(2 * g, (el.y1 - el.y0) // 8)):
                # un solo cable, centrado en el lado de la puerta: las dos entradas van
                # empatadas a esa señal (el dibujo no saca dos cables; medido: LSU hw3
                # 4b, la NAND final, y 4d, la primera NOR); queda marcado como dudoso
                fuentes = fuentes * 2
                empatada = True
        n = len(fuentes)
        if (tipo in UNA_ENTRADA and n != 1) or (tipo not in UNA_ENTRADA and n < 2):
            return LecturaEsquema(error=_m("dd.esquema.entradas_puerta", g=nombres[k], tipo=tipo, n=n))
        puertas.append(PuertaLeida(nombres[k], tipo, tuple(fuentes), (el.x0, el.y0, el.x1, el.y1),
                                   dudosa=el.dudoso or empatada))
    salidas = []
    # el nombre escrito junto a la salida Q de un biestable (encima del cable, pegado a la
    # caja: «Q1»), si no lleva a un terminal: es el nombre de su variable de estado
    rot_usados = {(el.x0, el.y0) for el in elems if el.tipo == "rotulo"}
    for k, el in enumerate(elems):
        if el.tipo != "biestable" or any(nombres[k] == fuente(entradas_de[j][0][1])
                                         for _n, j in salidas_term):
            continue
        sal = _por_pin(salida_y.get(k, []), t)
        if not sal:
            continue
        if len(sal) == 1 and sal[0][0] > (el.y0 + el.y1) // 2 + (el.y1 - el.y0) // 6:
            # el unico cable es la Q': el nombre del estado sale de la caja, no de ese cable
            if el.q_nom and el.q_nom not in vistos and el.q_nom not in nombres:
                salidas.append((el.q_nom, nombres[k]))
                vistos.add(el.q_nom)
            continue
        yq = sal[0][0]
        term_usados = set(entradas_term) | {n for n, _j in salidas_term}
        cerca = [ro for ro in rotulos_todos if ro.texto not in term_usados and _NOMBRE.match(ro.texto)
                 and ro.texto.upper() not in _PIN_Q
                 and ((yq - 3 * max(1, ro.y1 - ro.y0) <= ro.y1 <= yq + g
                       or yq - g <= ro.y0 <= yq + 2 * max(1, ro.y1 - ro.y0))
                      and el.x1 - g <= ro.x0 <= el.x1 + 3 * max(1, ro.y1 - ro.y0)
                      or (el.x0 <= (ro.x0 + ro.x1) // 2 <= el.x1
                          and el.y0 - 2 * max(1, ro.y1 - ro.y0) <= ro.y1 <= el.y0 + g))]
        cerca_seg = [ro for ro in cerca if ro.confianza > 0]
        if len(cerca_seg) == 1:
            cerca = cerca_seg
        elif len(cerca_seg) > 1:
            cerca = [min(cerca_seg, key=lambda ro: abs(ro.x0 - el.x1) + abs((ro.y0 + ro.y1) // 2 - yq))]
        sal_usadas = {n for n, _f in salidas} | term_usados | {p.nombre for p in puertas}
        if len(cerca) == 1 and cerca[0].texto not in sal_usadas:
            # si la única puerta que consume Q del biestable es un inversor NOT colocado
            # entre la caja del biestable y el rótulo (p. ej. estado inicial one-hot con
            # reset a 0: DFF -> NOT -> Q0), el rótulo nombra la salida del inversor
            consumidores = [p for p in puertas if nombres[k] in p.entradas]
            destino = nombres[k]
            if (len(consumidores) == 1 and consumidores[0].tipo == "NOT"
                    and consumidores[0].entradas == (nombres[k],)
                    and consumidores[0].caja is not None
                    and consumidores[0].caja[0] > el.x1 - g
                    and consumidores[0].caja[2] <= cerca[0].x0 + g):
                destino = consumidores[0].nombre
            salidas.append((cerca[0].texto, destino))
            vistos.add(cerca[0].texto)
        elif el.q_nom and el.q_nom not in vistos and el.q_nom not in nombres:
            # sin rótulo externo junto al pin, el nombre de la Q dentro de la caja vale
            # como nombre de estado (medido: las cajas de UCI 6.9, «Q0»..«Q3» dentro)
            salidas.append((el.q_nom, nombres[k]))
            vistos.add(el.q_nom)
    for nombre, k in salidas_term:
        red = entradas_de[k][0][1]
        f = fuente(red)
        if f is None:
            return LecturaEsquema(error=_m("dd.esquema.sin_origen", pin=1, g=nombre))
        salidas.append((nombre, f))
    if not salidas and not any(el.tipo == "biestable" for el in elems):
        # sin terminal de salida (medido: los diagramas de LSU EE 2720 no la nombran): la única
        # puerta cuya salida no entra en otra, con un cable que sigue a la derecha sin llegar a
        # nada, es la salida; se le da un nombre libre y se avisa. Con dos o más, falla cerrado
        entran = {f for p in puertas for f in p.entradas}
        en_pines = {r for ys in entradas_de.values() for _y, r in ys}
        libres = []
        for k, el in enumerate(elems):
            if el.clase != "puerta" or nombres[k] in entran:
                continue
            redes = salida_de.get(k, set())
            if len(redes) == 1 and not (redes & en_pines) and any(
                    u.raiz(i) in redes and sg.x1 > el.x1 + 2 * g for i, sg in enumerate(segmentos)):
                libres.append(k)
        sueltas = [p for p in puertas if p.nombre not in entran and p.nombre in {nombres[k] for k in libres}]
        if len(libres) != 1 or len(sueltas) != 1 or nombres[libres[0]] != sueltas[0].nombre:
            return LecturaEsquema(error=_m("dd.esquema.sin_salidas"), dudosas=tuple(dudosas))
        libre = next(n for n in ("Y", "F", "Z", "OUT") if n not in vistos)
        salidas.append((libre, nombres[libres[0]]))
        avisos.append(_m("dd.esquema.salida_sin_nombre", g=nombres[libres[0]], t=libre))
    usadas = {f for p in puertas for f in p.entradas} | {f for _t, f in salidas}
    avisos += [_m("dd.esquema.puerta_sin_usar", g=p.nombre) for p in puertas if p.nombre not in usadas]
    return _con_expresiones(tuple(puertas), tuple(entradas_term), tuple(salidas), tuple(avisos),
                            tuple(dudosas))


def _biestables_trazados(segmentos: Sequence[SegmentoE], rotulos: Sequence[RotuloE],
                         cuerpos: Sequence[CuerpoE], g: int):
    """Cajas de biestable hechas de trazos: dos horizontales (arriba y abajo) con los mismos
    extremos, sus dos lados verticales (al menos media altura cada uno) y, dentro, nombres de
    pines que :func:`biestable_por_texto` entiende; un cuerpo pegado al lado izquierdo es el
    triángulo del reloj. El orden de las entradas sale de la altura de cada nombre (y del
    triángulo), no de una convención. Devuelve (caja, trazos, rótulos y cuerpos que quitar,
    tipo, pines de arriba abajo)."""
    t = 3 * g
    hs = [sg for sg in segmentos if _horizontal(sg)]
    usados: set[int] = set()
    salen = []
    for arriba in hs:
        for abajo in hs:
            x0, x1, y0, y1 = arriba.x0, arriba.x1, arriba.y0, abajo.y0
            if (id(arriba) in usados or y1 - y0 < 4 * t or x1 - x0 < 4 * t
                    or abs(abajo.x0 - x0) > t or abs(abajo.x1 - x1) > t):
                continue
            lados = [sg for sg in segmentos if sg.x0 == sg.x1 and y0 - t <= sg.y0
                     and sg.y1 <= y1 + t and (abs(sg.x0 - x0) <= t or abs(sg.x0 - x1) <= t)]
            if any(2 * sum(sg.y1 - sg.y0 for sg in lados if abs(sg.x0 - x) <= t) < y1 - y0
                   for x in (x0, x1)):
                continue
            dentro = sorted((ro for ro in rotulos if x0 < (ro.x0 + ro.x1) // 2 < x1
                             and y0 < (ro.y0 + ro.y1) // 2 < y1), key=lambda ro: (ro.y0, ro.x0))
            relojes = [cu for cu in cuerpos if abs(cu.x0 - x0) <= t and y0 <= cu.y0 and cu.y1 <= y1]
            if len(relojes) > 1:
                continue
            bi = biestable_por_texto(" ".join([*(ro.texto + ("'" if ro.raya and pin_asincrono(ro.texto) else "")
                                                 for ro in dentro), *(">" for _c in relojes)]))
            if bi is None or bi[0] not in ("DFF", "TFF", "JKFF", "SRFF", "DLATCH"):
                continue
            # pines de entrada por su altura: los nombres de la mitad izquierda y el triángulo
            alturas = []
            for ro in dentro:
                w = ro.texto.upper()
                if (ro.x0 + ro.x1) // 2 > (x0 + x1) // 2 or w in _PIN_Q:
                    continue
                nombre = _PIN_DATO.get(w) or ("CLK" if w in _PIN_RELOJ else "G" if w in _PIN_HABILITA else None)
                if nombre is not None:
                    alturas.append(((ro.y0 + ro.y1) // 2, nombre))
            alturas += [((cu.y0 + cu.y1) // 2, "CLK") for cu in relojes]
            pines = tuple(n for _y, n in sorted(alturas))
            sincronas = [x for x in bi[1] if pin_asincrono(x) is None]
            if sorted(pines) != sorted(sincronas):
                continue
            # las asíncronas, por la altura de su nombre (la de arriba primero)
            asinc = [(ro.y0, a + ("'" if ro.raya and not a.endswith("'") else "")) for ro in dentro
                     if (a := pin_asincrono(ro.texto)) is not None]
            pines += tuple(a for _y, a in sorted(asinc))
            usados |= {id(arriba), id(abajo)}
            salen.append(((x0, y0, x1, y1), [arriba, abajo, *lados], dentro, relojes, bi[0], pines))
    return salen


def _por_pin(pines: Sequence[tuple[int, int]], t: int) -> list[tuple[int, int]]:
    """Los extremos de cable de un lado de una caja, uno por pin (de arriba abajo): dos
    extremos de la misma red a menos de ``t`` en vertical son el mismo pin."""
    salen: list[tuple[int, int]] = []
    for y, red in sorted(pines):
        if salen and salen[-1][1] == red and y - salen[-1][0] <= t:
            continue
        salen.append((y, red))
    return salen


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


def _aplica(tipo: str, hijos: list[BoolExpr]) -> BoolExpr:
    return {"AND": lambda: and_(*hijos), "OR": lambda: or_(*hijos), "XOR": lambda: xor_(*hijos),
            "NAND": lambda: Nand(*hijos), "NOR": lambda: Nor(*hijos), "XNOR": lambda: Xnor(*hijos),
            "NOT": lambda: Not(hijos[0]), "BUF": lambda: hijos[0]}[tipo]()


def _caracteristica(tipo: str, datos: list[BoolExpr], ck: BoolExpr, q: BoolExpr) -> BoolExpr:
    """Q⁺ de un biestable (las de ``seq.biestables``, §8.1) o de un latch D por nivel."""
    if tipo == "DFF":
        return datos[0]
    if tipo == "TFF":
        return xor_(datos[0], q)
    if tipo == "JKFF":
        return or_(and_(datos[0], Not(q)), and_(Not(datos[1]), q))
    if tipo == "SRFF":
        return or_(datos[0], and_(Not(datos[1]), q))
    return or_(and_(ck, datos[0]), and_(Not(ck), q))          # DLATCH


def _fuertes(grafo: dict[str, list[str]]) -> list[list[str]]:
    """Componentes fuertemente conexas con lazo (de dos o más nodos, o un nodo que se
    alimenta a sí mismo), en el orden de ``grafo`` (Tarjan iterativo)."""
    indice: dict[str, int] = {}
    bajo: dict[str, int] = {}
    pila: list[str] = []
    en_pila: set[str] = set()
    salen: list[list[str]] = []
    n = 0
    for raiz in grafo:
        if raiz in indice:
            continue
        trabajo = [(raiz, 0)]
        while trabajo:
            v, k = trabajo.pop()
            if k == 0:
                indice[v] = bajo[v] = n
                n += 1
                pila.append(v)
                en_pila.add(v)
            hijos = grafo[v]
            if k < len(hijos):
                trabajo.append((v, k + 1))
                w = hijos[k]
                if w not in indice:
                    trabajo.append((w, 0))
                elif w in en_pila:
                    bajo[v] = min(bajo[v], indice[w])
                continue
            for w in hijos:
                if w in en_pila:
                    bajo[v] = min(bajo[v], bajo[w])
            if bajo[v] == indice[v]:
                comp = []
                while True:
                    w = pila.pop()
                    en_pila.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1 or v in grafo[v]:
                    salen.append(sorted(comp, key=list(grafo).index))
    return salen


def _aciclico(nodos: set[str], grafo: dict[str, list[str]]) -> bool:
    grado = {v: sum(1 for w in grafo[v] if w in nodos) for v in nodos}
    listos = [v for v, g in grado.items() if g == 0]
    vistos = 0
    usa = {v: [w for w in nodos if v in grafo[w]] for v in nodos}
    while listos:
        v = listos.pop()
        vistos += 1
        for w in usa[v]:
            grado[w] -= grafo[w].count(v)
            if grado[w] == 0:
                listos.append(w)
    return vistos == len(nodos)


def _con_expresiones(puertas, entradas, salidas, avisos, dudosas) -> LecturaEsquema:
    """Expresión de cada salida. Con memoria, primero se cortan los lazos: cada biestable es
    una variable de estado, y cada lazo entre puertas se corta en **un solo punto** (si no se
    puede, falla cerrado); el corte es un latch si el lazo tiene un estado estable para cada
    combinación de las demás variables (si no, oscila y falla cerrado)."""
    por_nombre = {p.nombre: p for p in puertas}
    entradas = tuple(e for e in entradas if e not in CONSTANTES)
    var, renombres = _variables(entradas)
    avisos = list(avisos) + list(renombres)

    def falla(clave: str, **kw) -> LecturaEsquema:
        return LecturaEsquema(puertas, entradas, salidas, error=_m(clave, **kw),
                              avisos=tuple(avisos), dudosas=dudosas)

    cortes: dict[str, str] = {}               # elemento → nombre de su variable de estado

    def nombre_estado(n: str) -> str:
        ts = [t for t, o in salidas if o == n]
        nombre = ts[0] if ts else n
        if len(nombre) == 2 and nombre[0].isalpha() and nombre[1] in "oOiI":
            nombre = nombre[0] + {"o": "0", "O": "0", "i": "1", "I": "1"}[nombre[1]]
        return nombre if re.fullmatch(r"[A-Za-z]_?\d*", nombre) else n
    invertidos: set[str] = set()          # cortes cuyo nombre es su salida por NOT/BUF fuera del lazo
    for p in puertas:
        if p.tipo in BIESTABLES:
            ts_dir = [t for t, o in salidas if o == p.nombre]
            if not ts_dir:
                consumidores = [q_p for q_p in puertas if p.nombre in q_p.entradas]
                if (len(consumidores) == 1 and consumidores[0].tipo == "NOT"
                        and consumidores[0].entradas == (p.nombre,)
                        and consumidores[0].caja != p.caja):
                    inv_n = consumidores[0].nombre
                    if any(o == inv_n for _t, o in salidas):
                        cortes[p.nombre] = nombre_estado(inv_n)
                        invertidos.add(p.nombre)
                        continue
            cortes[p.nombre] = nombre_estado(p.nombre)
    grafo = {p.nombre: [f for f in p.entradas if f in por_nombre and f not in cortes]
             for p in puertas if p.nombre not in cortes}
    lazos: list[tuple[list[str], str]] = []
    # el corte, mejor en la salida que se llama Q (y si no, la primera por nombre: en un latch con salidas U y V el estado es U, medido: UCSD CSE140 P1)
    salidas_ord = sorted(salidas, key=lambda to: (to[0].upper() != "Q", to[0].upper()))
    for comp in _fuertes(grafo):
        # candidata a corte: una salida preferida, o el nodo del lazo que la alimenta a
        # traves de NOT/BUF fuera del lazo (medido: UCI P2b, Q = NOT(G5) con G5 en el lazo:
        # el estado se llama Q aunque el corte caiga en G5, porque Q es su complemento)
        def _unaria(nodo):
            p = por_nombre.get(nodo)
            if p is None or len(set(p.entradas)) != 1:
                return None
            if p.tipo in ("NOT", "NAND", "NOR"):
                return (p.entradas[0], True)
            if p.tipo in ("BUF", "AND", "OR"):
                return (p.entradas[0], False)
            return None

        cand: dict[str, tuple] = {}
        for prio, (texto, o) in enumerate(salidas_ord):
            nodo, inv, vistos = o, False, set()
            paso = _unaria(nodo)
            while nodo not in comp and nodo not in vistos and paso is not None:
                vistos.add(nodo)
                if paso[1]:
                    inv = not inv
                nodo = paso[0]
                paso = _unaria(nodo)
            if nodo in comp and nodo not in cand:
                cand[nodo] = (prio, texto, inv)
        orden = sorted(comp, key=lambda v: (cand[v][0] if v in cand else len(salidas_ord),
                                            comp.index(v)))
        corte = next((v for v in orden if _aciclico(set(comp) - {v}, grafo)), None)
        if corte is None:
            return falla("dd.esquema.lazo_sin_corte", v=", ".join(comp))
        cortes[corte] = nombre_estado(corte)
        if corte in cand and cand[corte][2]:
            texto = cand[corte][1]
            limpio = texto
            if len(limpio) == 2 and limpio[0].isalpha() and limpio[1] in "oOiI":
                limpio = limpio[0] + {"o": "0", "O": "0", "i": "1", "I": "1"}[limpio[1]]
            if re.fullmatch(r"[A-Za-z]_?\d*", limpio):
                cortes[corte] = limpio
                invertidos.add(corte)
        lazos.append((comp, corte))
    usados = set(var.values())
    for n, q in cortes.items():
        if q in usados or q in var:
            return falla("dd.esquema.nombre_repetido", t=q)
        usados.add(q)
    hechas: dict[str, BoolExpr] = {}

    def expr(n: str, pila: tuple[str, ...] = ()) -> BoolExpr | None:
        if n in cortes and pila:
            y = Var(cortes[n])
            return Not(y) if n in invertidos else y
        if n in hechas:
            return hechas[n]
        if n in pila:
            return None                       # no pasa: los lazos se han cortado
        p = por_nombre.get(n)
        if p is None:
            return Const(int(n)) if n in CONSTANTES else Var(var.get(n, n))
        if p.tipo in BIESTABLES:
            y = Var(cortes[n])
            return Not(y) if n in invertidos else y
        hijos = []
        for f in p.entradas:
            e = expr(f, (*pila, n))
            if e is None:
                return None
            hijos.append(e)
        e = _aplica(p.tipo, hijos)
        if n not in cortes:
            hechas[n] = e
        return e

    estados: list[EstadoLeido] = []
    for n, q in cortes.items():
        p = por_nombre[n]
        if p.tipo in BIESTABLES:
            pines = [expr(f, (n,)) for f in p.entradas]
            if any(e is None for e in pines):
                return falla("dd.esquema.realimentacion")
            yq = Not(Var(q)) if n in invertidos else Var(q)
            nd = len(BIESTABLES[p.tipo])
            datos, ck = pines[:nd], pines[nd]
            pre, clr = (pines[nd + 1], pines[nd + 2]) if len(pines) == nd + 3 else (None, None)
            sig = _caracteristica(p.tipo, datos, ck, yq)
            if n in invertidos:
                sig = Not(sig)
            estados.append(EstadoLeido(q, p.tipo, sig, None if p.tipo == "DLATCH" else ck, n, pre, clr))
            if pre is not None:
                avisos.append(_m("dd.esquema.biestable_asincronas", g=n, p=to_text(pre), c=to_text(clr)))
            if p.tipo == "SRFF":
                avisos.append(_m("dd.esquema.sr_prohibido", g=n))
            continue
        sig = expr(n, ())
        if sig is None:
            return falla("dd.esquema.realimentacion")
        if n in invertidos:
            sig = Not(sig)      # el estado es la salida complementada (Q = NOT del nodo cortado)
        comp = next(c for c, v in lazos if v == n)
        otras = [v for v in variables(sig) if v != q]
        if len(otras) > MAX_VARIABLES_LAZO:
            return falla("dd.esquema.lazo_grande", g=n, n=len(otras), max=MAX_VARIABLES_LAZO)
        for bits in product((0, 1), repeat=len(otras)):
            asig = dict(zip(otras, bits))
            if not any(evaluate(sig, {**asig, q: y}) == y for y in (0, 1)):
                return falla("dd.esquema.lazo_oscila", g=n,
                             asig=", ".join(f"{v} = {b}" for v, b in asig.items()) or q)
        clase = "LAZO"
        if len(comp) == 2 and n not in invertidos:
            a, b = (por_nombre[v] for v in comp)
            if a.tipo == b.tipo and a.tipo in ("NOR", "NAND") and len(a.entradas) == 2 \
                    and len(b.entradas) == 2 and b.nombre in a.entradas and a.nombre in b.entradas:
                clase = "LATCH_SR_" + a.tipo
                pq = por_nombre[n]
                otra = b if pq is a else a
                x_q = next(f for f in pq.entradas if f != otra.nombre)
                x_o = next(f for f in otra.entradas if f != pq.nombre)
                # NOR: Q = NOR(R, Q'); NAND: Q = NAND(S', Q')
                s_, r_ = (x_o, x_q) if a.tipo == "NOR" else (x_q, x_o)
                avisos.append(_m("dd.esquema.latch_sr_nor" if a.tipo == "NOR" else "dd.esquema.latch_sr_nand", a=a.nombre, b=b.nombre,
                                 s=s_, r=r_, q=q))
        if clase == "LAZO":
            avisos.append(_m("dd.esquema.lazo_leido", g=n, v=", ".join(comp), q=q))
        estados.append(EstadoLeido(q, clase, sig, None, n))
    exprs = []
    for t, o in salidas:
        e = expr(o, ())
        if e is None:
            return falla("dd.esquema.realimentacion")
        if o in cortes:
            e = Var(cortes[o])
        exprs.append((t, e))
    if estados:
        avisos.append(_m("dd.esquema.ecuaciones_estado", e="; ".join(
            f"{x.nombre}⁺ = {to_text(x.siguiente)}" + (f" (↑ {to_text(x.reloj)})" if x.reloj is not None else "")
            for x in estados)))
    riesgos: list[tuple[str, str, str, str]] = []
    if lazos:
        valores = {p.nombre: expr(p.nombre, ()) for p in puertas if p.tipo not in BIESTABLES}
        riesgos, extra = _riesgos_lazos(puertas, entradas, salidas, var, cortes, valores)
        avisos += extra
    return LecturaEsquema(puertas, entradas, salidas, tuple(exprs), None, tuple(avisos), dudosas,
                          tuple(estados), tuple(riesgos))


def _riesgos_lazos(puertas, entradas, salidas, var, cortes, valores):
    """Carreras, oscilaciones y azares de un circuito con lazos entre puertas, para
    **cualquier** retardo de las puertas (``digital2.carreras``, modelo binario GMW con cables
    ideales): desde cada estado estable total, cambiando una entrada y (con pocas entradas)
    dos a la vez. Se informa; la lectura no cambia. Con biestables, o si el circuito es más
    grande que los topes, no se analiza y se dice."""
    from academic_core.domain.digital.digital2 import carreras as CR
    from academic_core.domain.digital.digital2.motor import Circuito, Puerta
    from academic_core.domain.entities import DomainError
    from academic_core.errors import ValidationError

    avisos = [_m("dd.esquema.riesgos_tiempos")]
    if any(p.tipo in BIESTABLES for p in puertas):
        return [], [_m("dd.esquema.riesgos_sin_analizar", t=_m("dd.esquema.riesgos_biestables"))]
    if len(entradas) > MAX_ENTRADAS_RIESGOS or len(puertas) > MAX_PUERTAS_RIESGOS:
        return [], [_m("dd.esquema.riesgos_sin_analizar", t=_m(
            "dd.esquema.riesgos_grande", n=len(entradas), p=len(puertas), me=MAX_ENTRADAS_RIESGOS,
            mp=MAX_PUERTAS_RIESGOS))]
    red_de = {e: var.get(e, e) for e in entradas}
    red_de.update({k: f"_k{k}" for k in CONSTANTES})
    red_de.update({p.nombre: p.nombre for p in puertas})
    usadas_k = sorted({f for p in puertas for f in p.entradas if f in CONSTANTES})
    qs = list(cortes.items())                 # (puerta, variable de estado)
    observar = sorted({o for _t, o in salidas if o in valores} | set(cortes))
    estables = []
    for bits in product((0, 1), repeat=len(entradas)):
        asig = {var[e]: b for e, b in zip(entradas, bits)}
        for qb in product((0, 1), repeat=len(qs)):
            a2 = {**asig, **{q: b for (_n, q), b in zip(qs, qb)}}
            val = {n: evaluate(e, a2) for n, e in valores.items()}
            if all(val[n] == b for (n, _q), b in zip(qs, qb)):
                for (n, _q), b in zip(qs, qb):
                    val[n] = b
                estables.append((dict(zip(entradas, bits)), val))
    cambios = [1, 2] if len(entradas) <= 4 else [1]
    hallados: list[tuple[str, str, str, str]] = []
    textos: list = []
    for ins, val in estables:
        c = Circuito()
        for e in entradas:
            c.red(red_de[e], str(ins[e]))
        for k in usadas_k:
            c.red(red_de[k], k)
        for p in puertas:
            c.red(p.nombre, str(val[p.nombre]))
        for p in puertas:
            c.puerta(Puerta("p_" + p.nombre, p.tipo, tuple(red_de[f] for f in p.entradas), p.nombre))
        desde = {red_de[e]: str(ins[e]) for e in entradas} | {red_de[k]: k for k in usadas_k}
        txt_desde = ", ".join([*(f"{e} = {ins[e]}" for e in entradas),
                               *(f"{q} = {val[n]}" for n, q in qs)])
        for k in cambios:
            for grupo in combinations(entradas, k):
                hasta = dict(desde)
                for e in grupo:
                    hasta[red_de[e]] = "1" if ins[e] == 0 else "0"
                try:
                    inf = CR.carreras(c, desde, hasta, "puertas", observar)
                except (DomainError, ValidationError) as ex:
                    return [], [*avisos, _m("dd.esquema.riesgos_sin_analizar", t=ex.args[0] if ex.args else "")]
                for r in observar:
                    v = inf.veredictos[r]
                    nombre_r = cortes.get(r) or next((t for t, o in salidas if o == r), r)
                    es_salida = any(o == r for _t, o in salidas)
                    if v.tipo == "ninguno" or (v.tipo in ("estático", "dinámico") and not es_salida):
                        continue
                    hallados.append((v.tipo, txt_desde, ", ".join(grupo), nombre_r))
                    fin = "/".join(v.finales)
                    if v.tipo == "carrera":
                        textos.append(_m("dd.esquema.riesgo_carrera", desde=txt_desde, c=", ".join(grupo),
                                         r=nombre_r, f=fin))
                    elif v.tipo == "oscilación":
                        textos.append(_m("dd.esquema.riesgo_oscila", desde=txt_desde, c=", ".join(grupo),
                                         r=nombre_r))
                    else:
                        textos.append(_m("dd.esquema.riesgo_azar", tipo=CR.nombre(v.tipo), desde=txt_desde,
                                         c=", ".join(grupo), r=nombre_r, n=v.max_cambios, f=fin))
    if not hallados:
        return [], [*avisos, _m("dd.esquema.riesgos_sin_problema", n=len(estables), k=max(cambios))]
    avisos += textos[:3]
    if len(textos) > 3:
        avisos.append(_m("dd.esquema.riesgos_mas", n=len(textos) - 3))
    return hallados, avisos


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
            if tipo not in {*TIPOS.values(), *BIESTABLES} or not all(_NOMBRE.match(f) or f in CONSTANTES
                                                                      for f in fs):
                return LecturaEsquema(error=_m("dd.esquema.linea_mal", n=n, t=ln.strip()))
            if tipo == "DLATCH" and len(fs) == len(BIESTABLES[tipo]) + 3:
                return LecturaEsquema(error=_m("dd.esquema.asincrona_latch", g=nombre))
            # un biestable: datos y reloj, y si acaso PRE' y CLR' (activas a 0, como el editor)
            if tipo in BIESTABLES and len(fs) - len(BIESTABLES[tipo]) not in (1, 3):
                return LecturaEsquema(error=_m("dd.esquema.entradas_puerta", g=nombre, tipo=tipo, n=len(fs)))
            if tipo not in BIESTABLES and (tipo in UNA_ENTRADA and len(fs) != 1) or (tipo not in UNA_ENTRADA and tipo not in BIESTABLES and len(fs) < 2):
                return LecturaEsquema(error=_m("dd.esquema.entradas_puerta", g=nombre, tipo=tipo, n=len(fs)))
            for f in fs:
                if f not in definidas and f not in entradas and f not in CONSTANTES:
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
    if not salidas and not any(p.tipo in BIESTABLES for p in puertas):
        return LecturaEsquema(error=_m("dd.esquema.sin_salidas"))
    entradas = [e for e in entradas if e not in definidas]
    for t, _o in salidas:
        if t in entradas:
            return LecturaEsquema(error=_m("dd.esquema.nombre_repetido", t=t))
    return _con_expresiones(tuple(puertas), tuple(entradas), tuple(salidas), (), ())
