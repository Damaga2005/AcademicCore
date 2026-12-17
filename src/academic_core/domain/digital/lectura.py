# SPDX-License-Identifier: MIT
"""DL-11 §13.6 (opción D): de lo que **ve** el OCR a una expresión o una tabla de verdad.

Este módulo no mira píxeles ni lanza procesos (capas): recibe lo que la infraestructura
de visión (``infrastructure/vision.py``) ya ha medido en la imagen y decide qué significa.

Expresión (``leer_expresion``)
    Entra la lista de **glifos** que da el OCR, en su orden de lectura (un carácter, su
    caja y su confianza 0–100, con el número de palabra para saber dónde había espacios) y la lista de **componentes
    conexos** de la imagen binarizada (solo cajas). El OCR **no ve las barras de
    negación**: en las páginas de examen lee ``A̅*B̅`` como ``A*B`` (medido sobre MIT
    6.004). Por eso las barras se buscan aquí, en los componentes:

    - una **barra** es un componente al menos 3 veces más ancho que alto, de alto como
      mucho un cuarto del componente más alto, y que queda **entero por encima** de la
      línea de las letras (la mediana del borde superior de los componentes altos);
      así el «=» y el «-», que están a media altura, no cuentan;
    - cubre los glifos cuyo centro cae dentro de su tramo; si tapa entre un 25 % y un
      75 % de algún glifo, la lectura es **dudosa** y no se da (falla cerrado);
    - lo que cubre tiene que ser un tramo seguido de glifos, y dos barras o se anidan o
      no se tocan; si no, no se da lectura;
    - una barra sobre un tramo se escribe ``(tramo)'``; las anidadas, de dentro afuera.

    Tesseract mezcla cada barra con la letra de debajo y entonces sus cajas no sirven
    (medido: la caja de una «B» bajo una barra larga mide 163 px). Por eso quien llama
    borra antes las barras de la imagen (``barras``) y pasa el OCR sobre la imagen
    limpia; aquí llegan los componentes de la imagen original, con las barras. Ni así
    son fiables las cajas en x de Tesseract (aproximadas en su modo LSTM), de modo que,
    si hay barras, cada glifo toma la posición de su **columna de tinta** (componentes
    que no son barras, fundidos si se solapan en x), emparejados en orden; si el número
    de columnas no es el de glifos, no se da lectura.

    Además se normalizan los signos que el OCR devuelve con otra grafía (``·``, ``×``,
    ``’``…), siempre a otro signo con el mismo significado; nunca se cambia una letra por
    otra. Si lo primero es un nombre seguido de ``=`` (``F``, ``F(A,B,C)``), es el nombre
    de la función. Una cadena ``F = X = Y = …`` se lee entera y se comprueba que todos
    los tramos son la misma función (``equivalencia`` de DL-4): si no lo son, se avisa
    (casi siempre es una barra mal leída) y el borrador queda para revisar.

Tabla (``leer_tabla``; ``leer_tabla_texto`` para las escritas como texto, sin rejilla)
    Entra la rejilla de celdas (texto y confianza de cada una), con la primera fila de
    cabecera. Las columnas de entrada son las ``k`` primeras con ``2^k`` filas, solo 0 y
    1 y sin combinaciones repetidas (en cualquier orden); el resto son salidas (0, 1 o
    indiferente ``X``/``-``/``d``). Las confusiones del OCR ``O``/``o`` → 0 y ``l``/``I``/``|``
    → 1 se corrigen **y se marcan como dudosas**. Si llegan los huecos de cada símbolo
    (medidos sin OCR), un 0 sin un hueco o un 1 con huecos también se marcan. Una celda vacía o con otra cosa deja la
    tabla sin leer, con el motivo.

Nada de esto es definitivo: el resultado es un **borrador** que la persona revisa
(§13.4). Cada elemento lleva su confianza y los que quedan por debajo del umbral se
listan como dudosos. Lo que no se puede leer con seguridad no se adivina: queda como
error con el motivo, sin expresión ni tabla.
"""
from __future__ import annotations

import itertools
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from fractions import Fraction

from academic_core.domain.digital.boolean import BoolExpr, parse_expr, variables
from academic_core.domain.digital.boolean.equiv import equivalencia
from academic_core.domain.digital.boolean.expr import VAR_RE
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.domain.digital.mensajes import fijo as _fijo
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.lectura.imagen_no_tiene_tinta": "la imagen no tiene tinta (lo que lea el OCR sería inventado)",
    "dd.lectura.no_ha_reconocido_ningun": "no se ha reconocido ningún carácter",
    "dd.lectura.ocr_devolvio_como_solo": "el OCR devolvió «{t}» como un solo carácter",
    "dd.lectura.caracter_no_reconocido_como": "carácter no reconocido como notación booleana: «{t}»",
    "dd.lectura.hay_barras_negacion_no": "hay barras de negación y no se puede situar cada una: el OCR leyó {n} "
                                         "caracteres y la imagen tiene {n2} símbolos",
    "dd.lectura.ocr_leyo_caracteres_imagen": "el OCR leyó {n} caracteres y la imagen tiene {n2} símbolos: puede sobrar "
                                             "o faltar alguno",
    "dd.lectura.hay_trazos_mucho_mas": "hay trazos mucho más grandes que el texto (¿el borde de la hoja, un marco?): "
                                       "recorta la imagen o marca sus esquinas",
    "dd.lectura.leida_como_su_tamano": "«{t}» leída como «*» (por su tamaño)",
    "dd.lectura.demasiado_pequena_ser_mayuscula": "«{t}» demasiado pequeña para ser una mayúscula o una cifra",
    "dd.lectura.no_esta_sobre_linea": "«{t}» no está sobre la línea del texto",
    "dd.lectura.tiene_alto_mayuscula": "«{t}» tiene el alto de una mayúscula",
    "dd.lectura.barra_tapa_solo_parte": "una barra tapa solo una parte de «{v}»",
    "dd.lectura.barra_cubre_caracteres_no": "una barra cubre caracteres que no están seguidos",
    "dd.lectura.dos_barras_cruzan_sin": "dos barras se cruzan sin anidarse",
    "dd.lectura.dos_barras_iguales_mismo": "dos barras iguales en el mismo sitio",
    "dd.lectura.no_ha_podido_comprobar": "no se ha podido comprobar que el tramo {v} sea igual al 1",
    "dd.lectura.tramo_no_igual_1": "el tramo {v} no es igual al 1 (difieren con {v2}): revisa la lectura",
    "dd.lectura.usa_no_estan": "usa {v}, que no están en {nombre}",
    "dd.lectura.no_hay_lecturas_cotejar": "no hay lecturas que cotejar",
    "dd.lectura.dos_lecturas_ocr_no": "dos lecturas del OCR no coinciden: «{mejor}» y «{otras}»",
    "dd.lectura.solo_lecturas_ocr_pudo": "solo una de las lecturas del OCR se pudo interpretar ({error})",
    "dd.lectura.hacen_falta_cabecera_menos": "hacen falta la cabecera y al menos dos filas",
    "dd.lectura.cabecera_tiene_nombrar_menos": "la cabecera tiene que nombrar al menos dos columnas",
    "dd.lectura.linea_no_cae_bajo": "línea {n}: «{texto}» no cae bajo ninguna columna",
    "dd.lectura.linea_dos_cosas_bajo": "línea {n}: dos cosas bajo la columna «{texto}»",
    "dd.lectura.hacen_falta_cabecera_menos_2": "hacen falta la cabecera y al menos dos filas",
    "dd.lectura.filas_no_tienen_todas": "las filas no tienen todas el mismo número de columnas",
    "dd.lectura.signos_por_forma": "«{s}» se han leído por su forma, no por el OCR (notación ∧ ∨ ¬): compruébalo",
    "dd.lectura.cabecera_signo_letra": "la cabecera «{signo}» se toma por la letra «{letra}» (el OCR confunde los dos signos)",
    "dd.lectura.cabecera_no_nombre_senal": "la cabecera «{nombre}» no es un nombre de señal",
    "dd.lectura.cabecera_repite_nombre": "la cabecera repite un nombre",
    "dd.lectura.cabecera_grupo": "cabecera de grupo «{t}» sobre varias columnas: se lee la fila de nombres siguiente",
    "dd.lectura.notacion_terminos": "«{t}» leído como «{n}» (lista de términos: los números entre paréntesis "
                                    "solo pueden ser una lista de mintérminos o maxtérminos)",
    "dd.lectura.variable_suelta": "«{v}» sale una sola vez y se parece a «{w}», que también sale: ¿letra mal leída?",
    "dd.lectura.primas_por_forma": "{n} prima(s) «′» vista(s) por su forma (trazo corto arriba) que el OCR había juntado con la letra o el paréntesis de al lado",
    "dd.lectura.letra_repetida": "el OCR leyó dos veces la misma letra sobre la misma tinta («{t}»): se toma una sola",
    "dd.lectura.nombres_fuera_esquina": "la esquina está vacía: se toman los nombres de fuera de la rejilla, «{c}» (columnas) y «{f}» (filas)",
    "dd.lectura.codigos_supuestos": "el mapa no tiene los números de filas y columnas: se supone el orden Gray habitual ({c} en las columnas, {f} en las filas)",
    "dd.lectura.blancos_cero": "el mapa no escribe ningún 0: las celdas en blanco se toman como 0 (marcadas)",
    "dd.lectura.codigo_deducido": "el código {v} de las {que} no se ha leído bien: se deduce «{c}» (el único que "
                                  "completa el código Gray)",
    "dd.lectura.subindice_en_expresion": "hay un subíndice («{t}») en la expresión: no se sabe leer",
    "dd.lectura.subindice_sin_leer": "el subíndice del nombre (leído «{t}») no se ha podido leer: se deja fuera",
    "dd.lectura.nombre_dudoso": "en el nombre, «{t}» se ha leído como un solo símbolo: revísalo",
    "dd.lectura.punto_medio_leido": "«{t}» → «*» (un punto a media altura es el AND)",
    "dd.lectura.puntos_medios": "se han añadido como «*» los puntos «·» que el OCR no leyó",
    "dd.lectura.nombre_cambiado": "la columna «{nombre}» no vale como variable (una letra y, si "
                                  "acaso, un número): se llama {letra}",
    "dd.lectura.fila_columna_hay_algo": "fila {r}, columna {v}: hay algo escrito que no se ha podido leer",
    "dd.lectura.fila_ocr_lee_forma": "fila {r}, {v}: el OCR lee {v2} y la forma no es la de un {v3} ({v4} huecos)",
    "dd.lectura.filas_tabla_completa_k": "{n} filas: una tabla completa de k entradas tiene 2^k filas y al menos una "
                                         "columna de salida",
    "dd.lectura.fila_columnas_entrada_tienen": "fila {r}: las {k} columnas de entrada tienen que ser 0 o 1",
    "dd.lectura.hay_combinaciones_entrada_repetidas": "hay combinaciones de entrada repetidas",
    "dd.lectura.fila_columna_celda_vacia": "fila {r}, columna {v}: celda vacía",
    "dd.lectura.hacen_falta_letras_junto": "hacen falta {k} letras junto a las {que} y hay {n}",
    "dd.lectura.dos_letras_iguales_mismo": "dos letras iguales en el mismo lado",
    "dd.lectura.rejilla_mapa_no_rectangular": "la rejilla del mapa no es rectangular",
    "dd.lectura.faltan_posiciones_filas_columnas": "faltan las posiciones de filas o columnas",
    "dd.lectura.rotulo_leido_como": "rótulo «{t}» leído como «{limpio}»",
    "dd.lectura.esquina_mapa_no_dice": "la esquina del mapa no dice las variables de filas y columnas («AB» y «C»)",
    "dd.lectura.dos_codigos_sobre_columna": "dos códigos sobre la columna {v}",
    "dd.lectura.dos_codigos_junto_fila": "dos códigos junto a la fila {v}",
    "dd.lectura.no_ve_variables_van": "no se ve qué variables van en las filas y en las columnas (un rótulo como «AB» "
                                      "junto a cada lado)",
    "dd.lectura.no_ven_rotulos_mapa": "no se ven los rótulos del mapa: ",
    "dd.lectura.variables_deducidas_donde_estan": "variables deducidas de dónde están las letras (corchetes): "
                                                  "compruébalo",
    "dd.lectura.variable_esta_vez_filas": "una variable está a la vez en filas y columnas o repetida",
    "dd.lectura.codigos_no_son_codigo": "los códigos de las {eje} ({v}) no son un código Gray de {n} variables",
    "dd.lectura.mapa_no_tiene_tantas": "el mapa no tiene tantas filas y columnas como códigos",
    "dd.lectura.solo_mapas_2_4": "solo mapas de 2 a 5 variables",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.lectura.a.pequena_alta": "«{t}» pequeña y alta → «*»",
    "dd.lectura.a.media_altura": "«'» a media altura → «*»",
    "dd.lectura.a.no_esta_arriba": "«'» no está arriba: ",
    "dd.lectura.a.no_negacion": "no es una negación",
    "dd.lectura.a.hay_sin_nada_lado": "hay un «=» sin nada a un lado",
    "dd.lectura.a.fila_columna_no_0": "fila {r}, columna {v}: «{v2}» no es 0, 1 ni X",
    "dd.lectura.a.hay_codigos_00_01": "hay códigos (00, 01…) solo en parte de las filas o columnas",
    "dd.lectura.a.celda_vacia": "celda vacía",
    "dd.lectura.a.fila_columna": "fila {v}, columna {v2}: {motivo}",
    "dd.lectura.a.fila_columna_2": "fila {v}, columna {v2}: {cambio}",
    "dd.lectura.a.fila_columna_3": "fila {v}, columna {v2}: «{v3}» ({confianza} %)",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.lectura.b.tramo": "tramo {k}: ",
    "dd.lectura.b.cabecera": "cabecera «{texto}» ({confianza} %)",
    "dd.lectura.dudoso": "«{texto}» ({confianza} %)",
    "dd.lectura.b.fila": "fila {r}, {v}: {cambio}",
    "dd.lectura.b.fila_2": "fila {r}, {v}: «{v2}» ({confianza} %)",
    "dd.lectura.b.rotulo": "rótulo «{texto}» ({confianza} %)",
    "dd.lectura.b.rotulo_2": "rótulo «{t}» → «{limpio}»",
    "dd.lectura.b.esquina": "esquina «{texto}» ({confianza} %)",
}
registrar(TEXTOS)

UMBRAL_CONFIANZA = 80        # % entero; por debajo, el elemento se marca como dudoso (ámbar)

# Grafías que el OCR devuelve para un mismo signo. Solo signos: nunca letras ni cifras.
_PRIMAS = frozenset("'’‘`´′")
_SIGNOS = {"·": "*", "•": "*", "∙": "*", "⋅": "*", "×": "*", "’": "'", "‘": "'",
           "`": "'", "´": "'", "′": "'", "−": "-", "–": "-", "—": "-", "[": "(", "]": ")",
           "{": "(", "}": ")"}
_PERMITIDOS = set("+*'()!~¬&|^⊕⊙=") | {"-", ">", "<", ",", "_"}


@dataclass(frozen=True)
class Glifo:
    """Un carácter reconocido: su caja en píxeles (x0, y0) – (x1, y1), su confianza
    (0–100) y la palabra a la que pertenece (para saber dónde había espacios)."""
    texto: str
    x0: int
    y0: int
    x1: int
    y1: int
    confianza: int = 100
    palabra: int = 0


@dataclass(frozen=True)
class Elemento:
    """Lo que se superpone a la imagen (§13.4 paso 3): un glifo o una barra leídos, con su
    caja, su confianza y si se marca como dudoso (ámbar)."""
    texto: str                          # el carácter tal como se interpreta, o «barra»
    x0: int
    y0: int
    x1: int
    y1: int
    confianza: int
    dudoso: bool


@dataclass(frozen=True)
class Componente:
    """Caja de un componente conexo de la imagen binarizada (tinta)."""
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def ancho(self) -> int:
        return self.x1 - self.x0

    @property
    def alto(self) -> int:
        return self.y1 - self.y0


@dataclass(frozen=True)
class LecturaExpresion:
    texto: str                          # lo leído, en la notación del lector (o "")
    nombre: str | None                  # «F» de «F = …», si lo hay
    expr: BoolExpr | None               # None si no se pudo leer con seguridad
    error: str | None
    barras: int                         # barras de negación encontradas
    cambios: tuple[str, ...]            # normalizaciones hechas («· → *»…)
    dudosos: tuple[str, ...]            # glifos por debajo del umbral
    confianza: int                      # la mínima de los glifos, en % entero (0 si no hay)
    igualdades: tuple[BoolExpr, ...] = ()   # «F = X = Y»: X e Y (expr es la primera)
    avisos: tuple[str, ...] = ()            # tramos que no son iguales, variables de más…
    elementos: tuple[Elemento, ...] = ()    # glifos y barras, para superponerlos
    #: «F(A,B,C) = Σm(…) + d(…)» si la imagen da la función como lista de términos (con sus
    #: indiferentes, que ``expr`` no puede llevar); ``expr`` es entonces su SOP canónica
    funcion: str | None = None

    @property
    def revisar(self) -> bool:
        return self.expr is None or bool(self.dudosos) or bool(self.avisos)


@dataclass(frozen=True)
class Celda:
    """Texto de una celda. ``confianza`` 0 con texto vacío: había tinta y el OCR no la
    leyó. ``agujeros``: huecos cerrados de cada símbolo, medidos aparte del OCR (un 0
    tiene uno; un 1, ninguno), o ``None`` si no se midieron."""
    texto: str
    confianza: int = 100
    agujeros: tuple[int, ...] | None = None


@dataclass(frozen=True)
class Ficha:
    """Un grupo de símbolos de una fila de una tabla escrita como texto (sin rejilla)."""
    texto: str
    x0: int
    x1: int
    confianza: int = 100
    agujeros: tuple[int, ...] | None = None


@dataclass(frozen=True)
class LecturaTabla:
    tabla: TruthTable | None
    entradas: tuple[str, ...]
    salidas: tuple[str, ...]
    error: str | None
    cambios: tuple[str, ...]
    dudosos: tuple[str, ...]            # «fila 3, columna H: "l" → 1»…
    confianza: int
    orden: tuple[int, ...] = field(default=())   # índice de fila de cada fila leída
    #: (fila, columna) de lo dudoso en la rejilla de entrada (fila 0: cabecera); en una
    #: tabla de texto, (fila, ficha) de la lista de fichas de entrada
    marcadas: tuple[tuple[int, int], ...] = ()
    #: (nombre impreso, letra con que se llama en la tabla) de las entradas cuyo nombre no
    #: vale como variable (``PS``, ``In1``); las salidas admiten cualquier nombre
    renombres: tuple[tuple[str, str], ...] = ()

    @property
    def revisar(self) -> bool:
        return self.tabla is None or bool(self.dudosos)


# -- expresión -------------------------------------------------------------------------------

_CUARTO, _TRES_CUARTOS = Fraction(1, 4), Fraction(3, 4)


def aviso_signos_por_forma(signos: str) -> str:
    """Aviso de una expresión con «∨ ∧ ¬» leídos por su forma (la lectura queda marcada)."""
    return _m("dd.lectura.signos_por_forma", s=signos)


def _mediana(xs) -> Fraction:
    """Mediana exacta (el paquete digital no usa coma flotante)."""
    v = sorted(xs)
    n = len(v)
    return Fraction(v[n // 2]) if n % 2 else Fraction(v[n // 2 - 1] + v[n // 2], 2)


def barras(componentes: Sequence[Componente]) -> list[Componente]:
    """Las barras de negación de una línea (para borrarlas antes del OCR: Tesseract
    mezcla la barra con la letra de debajo y sus cajas dejan de servir)."""
    return _barras(componentes)[0]


def _barras(componentes: Sequence[Componente]) -> tuple[list[Componente], int | None]:
    """Barras de negación (por encima de la línea de letras) y el borde superior de esa
    línea (None si no hay letras)."""
    if not componentes:
        return [], None
    alto_max = max(c.alto for c in componentes)
    if alto_max <= 0:
        return [], None

    def es_trazo(c: Componente) -> bool:
        return c.ancho >= 3 * max(c.alto, 1) and 4 * c.alto <= alto_max

    cuerpo = [c for c in componentes if not es_trazo(c) and 2 * c.alto >= alto_max]
    if not cuerpo:
        return [], None
    techo = _mediana([c.y0 for c in cuerpo])
    return [c for c in componentes if es_trazo(c) and c.y1 <= techo], int(techo)


_RESTOS_DE_BARRA = set("-_~—–")   # lo que lee el OCR en el resto de una barra borrada
_BAJAN = set(",.;:gjpqy")   # lo que baja de la línea base sin ser un subíndice
_MINUSCULA_BAJA = set("acemnorsuvwxz")   # minúsculas sin trazo hacia arriba ni abajo
_COMO_ASTERISCO = {"Y", "X", "K", "7"}   # lo que el OCR da por un «*» (medido: «Y», «7»)


def _columnas(componentes: Sequence[Componente]) -> list[tuple[int, int, int, int]]:
    """Cajas de los símbolos: se funden los componentes que se solapan en x (los dos
    trazos del «=», el punto de la «i»…). Cada caja es un símbolo, de izquierda a derecha."""
    out: list[list[int]] = []
    for c in sorted(componentes, key=lambda c: c.x0):
        if out and c.x0 < out[-1][2]:
            o = out[-1]
            o[1], o[2], o[3] = min(o[1], c.y0), max(o[2], c.x1), max(o[3], c.y1)
        else:
            out.append([c.x0, c.y0, c.x1, c.y1])
    return [(a, b, c, d) for a, b, c, d in out]


def _puntos_medios(columnas: Sequence[tuple[int, int, int, int]],
                   entre_operandos: bool = False) -> set[int]:
    """Índices de los símbolos que son un punto pequeño a media altura de las letras
    (el «·» del AND): más o menos cuadrado, de menos de un tercio del alto de las letras
    y con el centro entre el 25 % y el 80 % de ese alto (o bajo, entre dos
    operandos, si `entre_operandos`)."""
    if len(columnas) < 3:
        return set()
    alto_max = max(d - b for _a, b, _c, d in columnas)
    letras = [(b, d) for _a, b, _c, d in columnas if 2 * (d - b) >= alto_max]
    techo = _mediana([b for b, _d in letras])
    base = _mediana([d for _b, d in letras])
    alto = base - techo
    if alto <= 0:
        return set()
    out = set()
    for i, (a, b, c, d) in enumerate(columnas):
        w, h = c - a, d - b
        if w <= 0 or h <= 0 or 3 * w > alto or 3 * h > alto or w > 2 * h or h > 2 * w:
            continue
        centro = Fraction(b + d, 2) - techo
        if alto / 4 <= centro <= 4 * alto / 5:
            out.add(i)
        elif (entre_operandos and 4 * alto / 5 < centro <= alto and 4 * h <= alto
              and d <= base
              and 0 < i < len(columnas) - 1
              and 2 * (columnas[i - 1][3] - columnas[i - 1][1]) >= alto
              and 2 * (columnas[i + 1][3] - columnas[i + 1][1]) >= alto):
            # Punto bajo entre operandos (medido: ETH 2019, el «·» de
            # «(A+B+C).(A+...» tiene el centro al 91 % del alto y la cota del 80 %
            # lo descarta). Ahí una coma no cabe (baja de la base y es más alta)
            # ni un punto final (no tiene operando detrás) ni una coma (su
            # fondo baja de la base); se marca al citarlo.
            out.add(i)
    return out


def simbolos_de_linea(componentes: Sequence[Componente]) -> list[tuple[tuple[int, int, int, int], str | None]]:
    """Los símbolos de una línea de expresión, de izquierda a derecha, para leerlos uno a
    uno cuando el OCR de la línea entera no se puede interpretar (medido: ECE 2020 de
    Georgia Tech en Times cursiva, con «+» leído «4» y cajas corridas). Cada símbolo es su
    caja y lo que su forma ya dice sin OCR: «·» (punto medio), «=» (dos trazos planos uno
    sobre otro) o None (hay que leerlo). Las barras de negación no son símbolos."""
    bs = set(_barras(componentes)[0])
    resto = [c for c in componentes if c not in bs]
    cols = _columnas(resto)
    puntos = _puntos_medios(cols, entre_operandos=True)
    out: list[tuple[tuple[int, int, int, int], str | None]] = []
    for k, (a, b, c, d) in enumerate(cols):
        if k in puntos:
            out.append(((a, b, c, d), "·"))
            continue
        dentro = sorted((x for x in resto if a <= x.x0 and x.x1 <= c), key=lambda x: x.y0)
        if len(dentro) == 2 and all(x.ancho >= 3 * max(x.alto, 1) for x in dentro) \
                and dentro[0].y1 <= dentro[1].y0 and 2 * abs(dentro[0].ancho - dentro[1].ancho) \
                <= max(dentro[0].ancho, dentro[1].ancho):
            out.append(((a, b, c, d), "="))
            continue
        out.append(((a, b, c, d), None))
    return out


def _alinear(gs: Sequence[Glifo], columnas: Sequence[tuple[int, int, int, int]],
             puntos: set[int]) -> tuple[list[Glifo], list[str], list[tuple[int, int, int, int]]] | None:
    """Empareja los símbolos de la imagen con los glifos del OCR cuando no hay tantos de
    unos como de otros. Cada símbolo va al glifo que más lo solapa si cae, al menos en
    sus tres cuartas partes, dentro de él (los trozos de una letra cursiva que se tocan:
    la «u» de dos trazos); si no, tiene que ser un punto medio, que se lee «*». Cada
    glifo se queda con símbolos seguidos y con uno al menos. None si no encaja.

    Al revés también: dos letras seguidas del OCR que caen enteras dentro de una sola
    columna de tinta (se solapan en x: «ĀC» del Quiz I de Fa12 de ECE 2020, letra de
    trazo redondo) parten la columna por donde empieza la segunda."""
    cols = list(columnas)
    forzados: dict[int, int] = {}
    for i in range(len(gs) - 1):
        g, h = gs[i], gs[i + 1]
        if not (g.texto.strip().isalnum() and h.texto.strip().isalnum()):
            continue
        for k, (a, b, c, d) in enumerate(cols):
            dentro = all(4 * (min(x.x1, c) - max(x.x0, a)) >= 3 * max(1, x.x1 - x.x0)
                         for x in (g, h))
            # cada trozo, al menos media letra, y la segunda sigue tras la primera (una
            # letra metida dentro de otra es un glifo de más, no dos letras seguidas)
            if (dentro and a < h.x0 < c and k not in forzados and g.x0 < h.x0 and g.x1 <= h.x1
                    and 2 * (h.x0 - a) >= g.x1 - g.x0 and 2 * (c - h.x0) >= h.x1 - h.x0):
                cols[k:k + 1] = [(a, b, h.x0, d), (h.x0, b, c, d)]
                forzados = {(j + 1 if j > k else j): v for j, v in forzados.items()}
                forzados[k], forzados[k + 1] = i, i + 1
                puntos = {(j + 1 if j > k else j) for j in puntos}
                break
    columnas = cols
    # una prima «′» es un trazo corto arriba, en su propia columna de tinta; si el OCR la
    # mete en la caja de la letra de al lado (o del paréntesis), se perdería al juntarla
    # (medido: «(A′ + B′ + C′)» en Cambria Math de KFUPM COE 202 leído «(A' + B + C)»)
    altos = sorted(d - b for _a, b, _c, d in columnas)
    alto_med = altos[len(altos) // 2] if altos else 0
    medio = sorted(b + d for _a, b, _c, d in columnas)
    medio_med = Fraction(medio[len(medio) // 2], 2) if medio else 0

    def es_prima(a: int, b: int, c: int, d: int) -> bool:
        return (5 * (d - b) <= 3 * alto_med and 5 * (c - a) <= 3 * alto_med
                and d <= medio_med and d - b >= 2 * (c - a) // 3
                # (una mota de 3 px en el borde de arriba no es una prima: medido, GT ECE 2020
                # Sp14, el resto de una barra recortada encima de «Out»)
                and 5 * (d - b) >= alto_med)
    duenos: list[int | str | None] = []
    for k, (a, _b, c, _d) in enumerate(columnas):
        if k in forzados:
            duenos.append(forzados[k])
            continue
        solape = [(min(g.x1, c) - max(g.x0, a), -i) for i, g in enumerate(gs)]
        # el glifo que mejor **coincide** con el símbolo (solape entre unión), no el que más
        # lo solapa: una caja ancha del OCR («B» que se come el «+» de al lado, medido en
        # KFUPM COE 202) no le quita su símbolo al glifo que le corresponde
        _r, i = max((Fraction(max(0, o), max(gs[-j].x1, c) - min(gs[-j].x0, a)), j)
                    for o, j in solape)
        mejor = min(gs[-i].x1, c) - max(gs[-i].x0, a)
        g = gs[-i]
        if (mejor > 0 and es_prima(*columnas[k]) and g.texto.strip() not in _PRIMAS
                and (g.texto.strip().isalnum() or g.texto.strip() in "()")
                and any(j != k and min(g.x1, x1) - max(g.x0, x0) > 0
                        for j, (x0, _y0, x1, _y1) in enumerate(columnas))):
            duenos.append("prima")
            continue
        otros = sum(1 for o, _j in solape if o > 0)
        if mejor > 0 and (4 * mejor >= 3 * (c - a) or 4 * mejor >= 3 * max(1, g.x1 - g.x0)
                          # caja del OCR corrida (letra cursiva): la mitad basta si ningún
                          # otro glifo toca el símbolo (medido: KFUPM COE 202, Cambria Math)
                          or (2 * mejor >= c - a and otros == 1)):
            # el símbolo cae dentro del glifo, o el glifo (una caja estrecha del OCR: el
            # «=» de Fa12) cae dentro del símbolo
            duenos.append(-i)
        elif k in puntos:
            duenos.append(None)
        else:
            return None
    vistos = [d for d in duenos if isinstance(d, int)]
    if vistos != sorted(vistos):
        return None
    sueltas: list[int] = []
    for i, g in enumerate(gs):
        if i not in vistos and g.texto.strip() in (",", ".") and any(
                min(g.x1, c) > max(g.x0, a) and (g.x0 < a or g.x1 > c) for a, _b, c, _d in columnas):
            # una coma pegada a la letra de al lado (misma columna de tinta; medido: «A,»
            # del Quiz I de Fa12 de ECE 2020): se queda, con su caja del OCR
            sueltas.append(i)
            continue
        # un glifo sin símbolo propio solo se descarta si es un signo suelto que cae
        # sobre otro símbolo (restos de una barra borrada leídos «-»); una letra, una
        # coma o cualquier otro signo no (medido: «Gn+1,» de 6.004 con la coma de más)
        if i not in vistos and (g.texto.strip() not in _RESTOS_DE_BARRA or not any(
                min(g.x1, c) > max(g.x0, a) for a, _b, c, _d in columnas)):
            return None
    nuevos: list[Glifo] = []
    textos: list[str] = []
    cajas: list[tuple[int, int, int, int]] = []
    palabra = gs[0].palabra if gs else 0
    for k, (a, b, c, d) in enumerate(columnas):
        i = duenos[k]
        if i is None:
            nuevos.append(Glifo("·", a, b, c, d, 100, palabra))
            textos.append("*")
            cajas.append((a, b, c, d))
        elif i == "prima":
            # confianza 0: la prima la pone la forma, no el OCR (queda para revisar)
            nuevos.append(Glifo("'", a, b, c, d, 0, palabra))
            textos.append("'")
            cajas.append((a, b, c, d))
        elif k and duenos[k - 1] == i:
            a0, b0, c0, d0 = cajas[-1]
            cajas[-1] = (min(a0, a), min(b0, b), max(c0, c), max(d0, d))
        else:
            g = gs[i]
            palabra = g.palabra
            nuevos.append(g)
            t = g.texto.strip()
            textos.append(_SIGNOS.get(t, t))
            cajas.append((a, b, c, d))
    for i in sueltas:
        g = gs[i]
        k = sum(1 for c in cajas if (c[0] + c[2]) < (g.x0 + g.x1))
        nuevos.insert(k, g)
        textos.insert(k, g.texto.strip())
        cajas.insert(k, (g.x0, g.y0, g.x1, g.y1))
    return nuevos, textos, cajas


def _cubre(barra: Componente, g: Glifo) -> Fraction:
    ancho = max(g.x1 - g.x0, 1)
    return Fraction(max(0, min(barra.x1, g.x1) - max(barra.x0, g.x0)), ancho)


def leer_expresion(glifos: Sequence[Glifo], componentes: Sequence[Componente] | None = None,
                   *, umbral: int = UMBRAL_CONFIANZA) -> LecturaExpresion:
    """Expresión a partir de los glifos del OCR y los componentes de la imagen.

    ``componentes`` ``None``: no se midió la imagen (no hay barras ni posiciones que
    cotejar). Una lista **vacía**: se midió y no tiene tinta; entonces lo que diga el OCR
    es inventado y no se lee nada."""
    marcados: set[int] = set()        # índices de glifos dudosos por su forma

    def elementos(gs_, textos_=None, barras_=()) -> tuple[Elemento, ...]:
        ts = textos_ if textos_ is not None else [g.texto.strip() for g in gs_]
        out = [Elemento(t, g.x0, g.y0, g.x1, g.y1, g.confianza,
                        g.confianza < umbral or i in marcados)
               for i, (g, t) in enumerate(zip(gs_, ts))]
        out += [Elemento("barra", b.x0, b.y0, b.x1, b.y1, 100, False) for b in barras_]
        return tuple(out)

    def falla(motivo: str, texto: str = "", nbar: int = 0, cambios=(), dudosos=(),
              conf: int = 0, donde=()) -> LecturaExpresion:
        # en ámbar, además de lo de poca confianza, el glifo que hace fallar la lectura
        marcados.update(donde)
        ts = textos if len(textos) == len(gs) else None
        return LecturaExpresion(texto, None, None, motivo, nbar, tuple(cambios),
                                tuple(dudosos), conf,
                                elementos=elementos(gs, ts, [b for *_i, b in tramos]))

    gs = [g for g in glifos if g.texto.strip()]           # en el orden de lectura del OCR
    # la misma letra dos veces sobre la misma tinta (solape de más de media letra): el OCR
    # leyó dos veces un trazo cursivo (medido: «x′» en Times cursiva de KFUPM COE 202,
    # leída «xX'»). Se queda la primera, y la lectura queda para revisar
    repetidas = []
    for i in range(len(gs) - 1, 0, -1):
        g, h = gs[i - 1], gs[i]
        t, u = g.texto.strip(), h.texto.strip()
        if (len(t) == len(u) == 1 and t.isalpha() and t.lower() == u.lower()
                and 2 * (min(g.x1, h.x1) - max(g.x0, h.x0)) >= min(g.x1 - g.x0, h.x1 - h.x0)):
            repetidas.append(u)
            del gs[i]
    textos: list[str] = []
    tramos: list[tuple[int, int, Componente]] = []
    if componentes is not None and not componentes:
        return falla(_m("dd.lectura.imagen_no_tiene_tinta"))
    componentes = componentes or ()
    if not gs:
        return falla(_m("dd.lectura.no_ha_reconocido_ningun"))
    conf = min(g.confianza for g in gs)
    dudosos = [_m("dd.lectura.dudoso", texto=g.texto, confianza=_fijo(g.confianza, ".0f"))
               for g in gs if g.confianza < umbral]
    dudosos += [_m("dd.lectura.letra_repetida", t=_v(t)) for t in repetidas]
    # normalizar grafías
    cambios: list[str] = []
    igual_ = next((i for i, g in enumerate(gs) if g.texto.strip() == "="), None)
    for i, g in enumerate(gs):
        t = g.texto.strip()
        if igual_ is not None and i < igual_ and t == "?":
            # un símbolo del nombre que no se pudo leer (un subíndice): fuera, en ámbar
            marcados.add(i)
            dudosos.append(_m("dd.lectura.subindice_sin_leer", t=_v(t)))
            textos.append("")
            continue
        if len(t) > 1 and igual_ is not None and i < igual_ and t.isalnum() and t.isascii():
            # en el nombre (antes del «=») un símbolo puede salir de varias letras
            # (medido: «Out» en cursiva leído «O», «UT»): el nombre no cambia la función
            marcados.add(i)
            dudosos.append(_m("dd.lectura.nombre_dudoso", t=_v(t)))
            textos.append(t)
            continue
        if len(t) != 1:
            return falla(_m("dd.lectura.ocr_devolvio_como_solo", t=_v(t)), conf=conf,
                         dudosos=dudosos, donde=(i,))
        if t in _SIGNOS:
            cambios.append(f"«{t}» → «{_SIGNOS[t]}»")
            t = _SIGNOS[t]
        textos.append(t)
    # «!» posfijo tras operando y antes de operador binario o cierre es una prima «'» mal leída
    # (medido: IIT Bombay EE206 Q5d «(A' + B)» leído «(A! + B)»); nunca toca «!A» ni «A!B»
    for i, t in enumerate(textos):
        if (t == "!" and i > 0 and (textos[i - 1].isalnum() or textos[i - 1] in (")", "'"))
                and (i + 1 == len(textos)
                     or textos[i + 1] in ("+", "*", ")", "|", "&", "^", "⊕", "⊙", "=", "'"))):
            cambios.append("«!» → «'»")
            textos[i] = "'"
    # una prima en superíndice («'») leída como «I», «l», «1», «!» o «|» flota muy por encima
    # de la línea base y mide menos de 2/3 de una letra normal (medido: IIT Bombay EE206 Q3a
    # «A'B'C» leído «A'BIC» cuando se aíslan los «+»)
    letras_g = [g for g, t in zip(gs, textos) if len(t) == 1 and t.isalpha() and g.y1 > g.y0]
    if letras_g:
        h_ref = sorted(g.y1 - g.y0 for g in letras_g)[3 * len(letras_g) // 4]
        base_ref = sorted(g.y1 for g in letras_g)[len(letras_g) // 2]
        for i, (g, t) in enumerate(zip(gs, textos)):
            if (t in ("I", "l", "1", "!", "|") and i > 0
                    and (textos[i - 1].isalnum() or textos[i - 1] in (")", "'"))
                    and g.y1 > g.y0 and 3 * (g.y1 - g.y0) <= 2 * h_ref
                    and 3 * (base_ref - g.y1) >= h_ref):
                cambios.append(f"«{t}» → «'»")
                textos[i] = "'"
    # barras y posición de cada glifo
    barras, _techo = _barras(componentes)
    avisos: list[str] = []
    columnas = _columnas([c for c in componentes if c not in barras]) if componentes else []
    puntos = _puntos_medios(columnas, entre_operandos=True)
    if componentes and len(columnas) != len(gs):
        # el OCR se come los «·» pequeños y una letra cursiva puede ser dos trozos que se
        # tocan (medido: ECE 2020 de Georgia Tech, «A·B» leído «AB», la «u» de «Out»)
        alineados = _alinear(gs, columnas, puntos)
        if alineados is not None:
            n_antes = len(gs)
            gs, textos, columnas = alineados
            puntos = _puntos_medios(columnas, entre_operandos=True)
            primas = sum(1 for g in gs if g.texto == "'" and g.confianza == 0)
            if primas:
                cambios.append(_m("dd.lectura.primas_por_forma", n=_v(primas)))
                dudosos.append(_m("dd.lectura.primas_por_forma", n=_v(primas)))
            if len(gs) - primas > n_antes:
                cambios.append(_m("dd.lectura.puntos_medios"))
    if componentes and len(columnas) == len(gs):
        for i, t in enumerate(textos):
            if i in puntos and not t.isalnum() and t != "*":
                # un punto pequeño a media altura es el «·» del AND, diga el OCR lo que
                # diga («:», «-», «“», «,»…): su forma no deja otra lectura
                cambios.append(_m("dd.lectura.punto_medio_leido", t=_v(t)))
                textos[i] = "*"
    for i, t in enumerate(textos):
        if t and not (t.isalnum() and t.isascii()) and t not in _PERMITIDOS:
            return falla(_m("dd.lectura.caracter_no_reconocido_como", t=_v(t)),
                         conf=conf, dudosos=dudosos, cambios=cambios, donde=(i,))
    if componentes and len(columnas) != len(gs):
        if barras:
            # sin el emparejamiento no se sabe qué tapa cada barra: las cajas por carácter
            # del OCR no sirven para eso (medido: una «B» de 160 px bajo una barra)
            return falla(_m("dd.lectura.hay_barras_negacion_no", n=_v(len(gs)), n2=_v(len(columnas))), nbar=len(barras),
                         conf=conf, dudosos=dudosos,
                         cambios=cambios)
        avisos.append(_m("dd.lectura.ocr_leyo_caracteres_imagen", n=_v(len(gs)), n2=_v(len(columnas))))
    elif componentes:
        # un símbolo de la imagen mucho más alto que cualquier carácter del OCR no es
        # texto: el canto de la hoja, un marco… (medido en fotos sin recortar: tapa una
        # barra de negación y la lectura sale sin ella)
        alto_ocr = max(g.y1 - g.y0 for g in gs)
        if any(y1 - y0 > 2 * alto_ocr for _x0, y0, _x1, y1 in columnas):
            avisos.append(_m("dd.lectura.hay_trazos_mucho_mas"))
        gs = [Glifo(g.texto, x0, y0, x1, y1, g.confianza, g.palabra)
              for g, (x0, y0, x1, y1) in zip(gs, columnas)]
        mayus = [g.y1 - g.y0 for g, t in zip(gs, textos) if t.isupper()]
        if mayus:
            alto = _mediana(mayus)
            medio = _mediana([Fraction(g.y0 + g.y1, 2) for g, t in zip(gs, textos)
                              if t.isupper()])
            for i, (g, t) in enumerate(zip(gs, textos)):
                if not (t.isupper() or t.isdigit()) or 4 * (g.y1 - g.y0) >= 3 * alto:
                    continue
                # una «mayúscula» o una cifra de menos del 75 % de alto de las mayúsculas
                # no lo es (medido: un «*» de 64 % leído «7»)
                if Fraction(g.y0 + g.y1, 2) < medio and t in _COMO_ASTERISCO:
                    cambios.append(_m("dd.lectura.a.pequena_alta", t=_v(t)))
                    dudosos.append(_m("dd.lectura.leida_como_su_tamano", t=_v(t)))
                    textos[i] = "*"
                else:
                    dudosos.append(_m("dd.lectura.demasiado_pequena_ser_mayuscula", t=_v(t)))
                marcados.add(i)
            # lo que no es signo tiene que apoyarse en la línea base (la de las mayúsculas)
            # y una minúscula sin trazo hacia arriba no mide lo que una mayúscula (medido
            # en una «foto»: «B*C» leído «Br e» con 91-98 %, y «Br» es un nombre válido)
            base = _mediana([g.y1 for g, t in zip(gs, textos) if t.isupper()])
            techo = _mediana([g.y0 for g, t in zip(gs, textos) if t.isupper()])
            igual = next((i for i, t in enumerate(textos) if t == "="), None)
            def bajo(g, t) -> bool:
                # pequeño, por debajo de la línea base y sin llegar arriba: un subíndice
                # (no una coma ni una minúscula con trazo hacia abajo, que también bajan)
                return (t not in _BAJAN and 4 * (g.y1 - g.y0) <= 3 * alto
                        and 6 * (g.y1 - base) > alto and 3 * (g.y0 - techo) >= alto)
            for i in range(1, igual or 0):
                g, t = gs[i], textos[i]
                if (textos[i - 1].isalnum() or textos[i - 1].startswith("_")
                        or (i - 1 in marcados and not textos[i - 1])) and bajo(g, t):
                    # subíndice del nombre («Out_X», «Out_A1»): abajo, pequeño, tras una letra
                    if t.isalnum() and t.isascii():
                        sigue = i - 1 in marcados and not textos[i - 1].isalnum()
                        textos[i] = ("" if sigue and textos[i - 1] else "_") + t
                    else:
                        textos[i] = ""
                        dudosos.append(_m("dd.lectura.subindice_sin_leer", t=_v(t)))
                    marcados.add(i)
            if igual is not None:
                # un subíndice en la expresión («G_n+1») no se sabe leer: falla cerrado
                for i in range(igual + 2, len(gs)):
                    if textos[i].isalnum() and textos[i - 1].isalnum() and bajo(gs[i], textos[i]):
                        return falla(_m("dd.lectura.subindice_en_expresion", t=_v(textos[i])),
                                     nbar=len(barras), conf=conf, dudosos=dudosos,
                                     cambios=cambios, donde=(i,))
            for i, (g, t) in enumerate(zip(gs, textos)):
                if i in marcados and not t:
                    continue
                if (t == "'" and 2 * (g.y1 - g.y0) < alto
                        and 3 * (g.y0 + g.y1 - 2 * techo) > 2 * alto):
                    # un «'» va arriba; a media altura es un punto «·» (medido: «A·B̄»
                    # girado y enderezado leído «A'B̄» con 88 %, sin otra señal)
                    medio_ = 3 * (g.y0 + g.y1 - 2 * techo) < 4 * alto
                    if medio_:
                        cambios.append(_m("dd.lectura.a.media_altura"))
                        textos[i] = "*"
                    dudosos.append(_junto(_m("dd.lectura.a.no_esta_arriba"), "¿un «·»?" if medio_ else
                                                            _m("dd.lectura.a.no_negacion")))
                    marcados.add(i)
                    continue
                if i in marcados or not t.isalnum():
                    continue
                if 4 * (base - g.y1) > alto:
                    dudosos.append(_m("dd.lectura.no_esta_sobre_linea", t=_v(t)))
                    marcados.add(i)
                elif t in _MINUSCULA_BAJA and 20 * (g.y1 - g.y0) >= 17 * alto:
                    dudosos.append(_m("dd.lectura.tiene_alto_mayuscula", t=_v(t)))
                    marcados.add(i)
    for b in barras:
        cubiertos = []
        for i, g in enumerate(gs):
            f = _cubre(b, g)
            if _CUARTO < f < _TRES_CUARTOS:
                return falla(_m("dd.lectura.barra_tapa_solo_parte", v=_v(textos[i])),
                             nbar=len(barras), conf=conf, dudosos=dudosos, cambios=cambios,
                             donde=(i,))
            if f >= _TRES_CUARTOS:
                cubiertos.append(i)
        if not cubiertos:
            continue                    # una raya suelta que no cubre nada: no es barra
        if cubiertos != list(range(cubiertos[0], cubiertos[-1] + 1)):   # defensa (ver pruebas)
            return falla(_m("dd.lectura.barra_cubre_caracteres_no"),
                         nbar=len(barras), conf=conf, dudosos=dudosos, cambios=cambios)
        i0, i1 = cubiertos[0], cubiertos[-1]
        if (i0 == i1 and textos[i0].isalpha() and i1 + 1 < len(textos)
                and textos[i1 + 1].isdigit()
                and gs[i1 + 1].x0 - gs[i1].x1 <= max(4, gs[i1].x1 - gs[i1].x0)):
            # barra sobre una letra con subíndice numérico (x̄₁, Q̄₀): niega la variable entera
            i1 += 1
        tramos.append((i0, i1, b))
    for a in tramos:
        for b in tramos:
            if a is b:
                continue
            (i0, i1, _), (j0, j1, _) = a, b
            separados = i1 < j0 or j1 < i0
            anidados = (i0 <= j0 and j1 <= i1) or (j0 <= i0 and i1 <= j1)
            if not (separados or anidados):
                return falla(_m("dd.lectura.dos_barras_cruzan_sin"), nbar=len(tramos),
                             conf=conf, dudosos=dudosos, cambios=cambios)
            if (i0, i1) == (j0, j1) and a[2].y0 == b[2].y0:
                return falla(_m("dd.lectura.dos_barras_iguales_mismo"), nbar=len(tramos),
                             conf=conf, dudosos=dudosos, cambios=cambios)
    # escribir: cada barra abre «(» antes de su primer glifo y cierra «)'» tras el último;
    # el orden da igual (todas las aperturas son «(» y todos los cierres, «)'»)
    antes = [""] * len(gs)
    despues = [""] * len(gs)
    for i0, i1, _b in tramos:
        antes[i0] = "(" + antes[i0]
        despues[i1] = despues[i1] + ")'"
    partes = []
    for i, g in enumerate(gs):
        if i and g.palabra != gs[i - 1].palabra:
            partes.append(" ")
        partes.append(antes[i] + textos[i] + despues[i])
    texto = "".join(partes)
    trozos = [t.strip() for t in _IGUAL.split(texto)]
    nombre = None
    _cabecera = re.sub(r"\s+", "", trozos[0]) if trozos else ""
    _cabecera = re.sub(r"^\([A-Za-z0-9]\)", "", _cabecera)   # enumeración («(a) F(A,B) = …»)
    if len(trozos) >= 2 and _NOMBRE.fullmatch(_cabecera):
        # (los espacios del nombre no cuentan: «F(A, B,C)», un hueco tras la coma)
        nombre, trozos = _cabecera, trozos[1:]
    if any(not t for t in trozos):
        return falla(_m("dd.lectura.a.hay_sin_nada_lado"), texto, len(tramos), cambios, dudosos,
                     conf)
    exprs = []
    for k, t in enumerate(trozos, start=1):
        try:
            exprs.append(parse_expr(t))
        except ValueError as ex:        # BoolParseError es ValidationError → ValueError
            donde = _m("dd.lectura.b.tramo", k=_v(k)) if len(trozos) > 1 else ""
            return falla(donde + str(ex).split(": ", 1)[-1], texto, len(tramos), cambios,
                         dudosos, conf)
    for k in range(1, len(exprs)):
        r = equivalencia(exprs[0], exprs[k])
        if r.equivalentes is None:
            avisos.append(_m("dd.lectura.no_ha_podido_comprobar", v=_v(k + 1)))
        elif not r.equivalentes:
            avisos.append(_m("dd.lectura.tramo_no_igual_1", v=_v(k + 1), v2=_v(_asignacion(r.contraejemplo))))
    if nombre and "(" in nombre:
        declaradas = {v.strip() for v in nombre[nombre.index("(") + 1:-1].split(",")}
        sobran = sorted(set().union(*(variables(e) for e in exprs)) - declaradas)
        if sobran:
            avisos.append(_m("dd.lectura.usa_no_estan", v=_v(', '.join(sobran)), nombre=_v(nombre)))
    dudosos.extend(_variables_sueltas(exprs))
    return LecturaExpresion(texto, nombre, exprs[0], None, len(tramos), tuple(cambios),
                            tuple(dudosos), conf, tuple(exprs), tuple(avisos),
                            elementos(gs, textos, [b for *_i, b in tramos]))


#: letras que el OCR confunde entre sí (medido: la «c» cursiva de LaTeX leída «e», LSU EE 2720)
_PARECIDAS = ({"c", "e"}, {"a", "o"}, {"u", "v"}, {"n", "h"}, {"i", "l", "j"}, {"r", "t"},
              {"C", "G"}, {"E", "F"}, {"P", "R"}, {"O", "Q", "D"}, {"U", "V"}, {"I", "L", "J"})


def _variables_sueltas(exprs) -> list[str]:
    """Una variable que sale **una sola vez** en la expresión, cuando otra que se le parece
    sale también, es casi siempre una letra mal leída («(a + be + b'c')(abc')'»: la «c» leída
    «e»). No se cambia (podría ser de verdad otra variable): se marca para revisar."""
    from collections import Counter

    from academic_core.domain.digital.boolean.expr import Var

    cuenta: Counter[str] = Counter()

    def recorre(e) -> None:
        if isinstance(e, Var):
            cuenta[e.name] += 1
        for h in e.children:
            recorre(h)
    for e in exprs:
        recorre(e)
    out = []
    for v, n in sorted(cuenta.items()):
        if n != 1:
            continue
        otras = [w for g in _PARECIDAS if v in g for w in g if w != v and cuenta.get(w)]
        if otras:
            out.append(_m("dd.lectura.variable_suelta", v=_v(v), w=_v(otras[0])))
    return out


#: lo que el OCR hace de un número en una lista de términos (letra por cifra)
_CIFRAS_OCR = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1", "i": "1",
                             ".": ","})
_RHS_TERMINOS = re.compile(r"\s*(?P<s>[^\s(]{0,2}?)\s*(?P<k>[mM])\s*\((?P<lista>[^()]*)\)"
                           r"(?:\s*\+\s*(?P<sd>[^\s(]{0,2}?)\s*[dD]\s*\((?P<dc>[^()]*)\))?\s*\Z")
_LHS_TERMINOS = re.compile(r"\W{0,2}?(?P<n>[A-Za-z][A-Za-z0-9_]{0,15})\s*\((?P<vars>[^()]*)\)\s*\Z")


def _numeros(texto: str) -> tuple[list[int], bool] | None:
    """Una lista «0, 1, 3» de enteros (``None`` si no lo es) y si hubo que cambiar letras
    por cifras."""
    t = texto.translate(_CIFRAS_OCR).replace(" ", "")
    cambiado = t != texto.replace(" ", "").replace(".", ",")
    if not t or not re.fullmatch(r"\d+(,\d+)*", t):
        return None
    return [int(x) for x in t.split(",")], cambiado


def _subindices_seguidos(nombres: list[str]) -> tuple[list[str], bool]:
    """Variables con la misma letra y un número («x3, x2, x1, x0»): los números tienen que
    ser seguidos (0…n-1 o 1…n). Si solo uno rompe la serie y hay un único número que la
    completa, se corrige (medido: «x₀» leído «X9», Toronto ECE 241 de 2004) y se marca para
    revisar; si no cuadra de otra forma, se deja y también se marca."""
    m = [re.fullmatch(r"([A-Z]+)(\d+)", v) for v in nombres]
    if len(nombres) < 2 or any(x is None for x in m) or len({x.group(1) for x in m}) != 1:
        return nombres, False
    nums = [int(x.group(2)) for x in m]
    arreglos = []
    for base in (0, 1):
        serie = set(range(base, base + len(nums)))
        if set(nums) == serie:
            return nombres, False
        fuera = [i for i, k in enumerate(nums) if k not in serie]
        falta = serie - set(nums)
        if len(fuera) == 1 and len(falta) == 1:
            arreglos.append((fuera[0], falta.pop()))
    # el número que sigue la serie hacia el lado que falta: «x3 x2 x1 ?» pide 0 (si la
    # serie baja de uno en uno hacia él); con dos arreglos posibles y sin esa pista, nada
    if len(arreglos) == 2:
        vecinos = [nums[i] for i in range(len(nums)) if i != arreglos[0][0]]
        paso = {b - a for a, b in itertools.pairwise(vecinos)}
        i = arreglos[0][0]
        if len(paso) == 1 and i in (0, len(nums) - 1):
            p = paso.pop()
            esperado = nums[i - 1] + p if i == len(nums) - 1 else nums[1] - p
            arreglos = [a for a in arreglos if a[1] == esperado]
    if len(arreglos) == 1:
        nuevos = list(nombres)
        nuevos[arreglos[0][0]] = m[0].group(1) + str(arreglos[0][1])
        return nuevos, True
    return nombres, True


_TERMINOS_SUB = re.compile(
    r"\s*(?P<n>[A-Za-z][A-Za-z0-9_]{0,15})\s*=\s*"
    r"(?P<prefijo>[^\s(]{0,2}?)\((?P<vars>[^()]*)\)\s*=\s*"
    r"\((?P<lista>[^()]*)\)"
    r"(?:\s*\+\s*[^\s(]{0,2}?[dD]\s*\((?P<dc>[^()]*)\))?(?:\s*\.)?\s*\Z")
_TERMINOS_BARE = re.compile(
    r"\s*(?P<prefijo>[^\s(]{0,2}?)\((?P<lista>[^()]*)\)"
    r"(?:\s*\+\s*[^\s(]{0,2}?[dD]\s*\((?P<dc>[^()]*)\))?(?:\s*\.)?\s*\Z")


def _items_a_enteros(texto_lista: str, nvars: int | None = None):
    """Números de una lista de términos: decimales o cadenas binarias.

    Devuelve (enteros, hubo_cambio_OCR, nº de variables) o None. Las cadenas
    binarias se reconocen si todas tienen el largo de las variables (o, sin
    variables conocidas, si todas tienen el mismo largo >= 2 y alguna empieza
    por 0: «0000, 0100» no puede ser decimal). Sin variables conocidas, el
    número de variables es el del mayor término decimal (supuesto que quien
    llama marca para revisar)."""
    t = texto_lista.translate(_CIFRAS_OCR).replace(" ", "")
    if not t or not re.fullmatch(r"\d+(,\d+)*", t):
        return None
    items = t.split(",")
    cambiado = t != texto_lista.replace(" ", "").replace(".", ",")

    def _es_binaria(it: str) -> bool:
        return bool(it) and set(it) <= {"0", "1"}

    if nvars is not None:
        if all(len(it) == nvars and _es_binaria(it) for it in items):
            return [int(it, 2) for it in items], cambiado, nvars
        return [int(x) for x in items], cambiado, nvars
    if (len(items[0]) >= 2 and len({len(it) for it in items}) == 1
            and all(_es_binaria(it) for it in items)
            and any(it.startswith("0") for it in items)):
        return [int(it, 2) for it in items], cambiado, len(items[0])
    valores = [int(x) for x in items]
    return valores, cambiado, max(1, max(valores).bit_length())


def _lectura_desde_lista(glifos, nombres, lista, dc, nombre, signo, prefijo,
                         umbral, dudoso_extra=()):
    """LecturaExpresion de una función dada como lista de términos ya validada
    (nombres, unos e indiferentes), compartida por las formas Σ de
    `leer_terminos`."""
    from academic_core.domain.digital.boolean.canonical import minterm
    from academic_core.domain.digital.boolean.expr import Const, Or
    from academic_core.domain.digital.boolean.parse import BoolParseError, parse_function

    funcion = f"{nombre} = {signo}({', '.join(map(str, lista))})"
    if dc:
        funcion += f" + d({', '.join(map(str, dc))})"
    cambios = [_m("dd.lectura.notacion_terminos", t=_v(prefijo), n=_v(signo))]
    conf = min((g.confianza for g in glifos if g.texto.strip()), default=0)
    dudosos = tuple(g.texto for g in glifos
                    if g.texto.strip().isalnum() and g.confianza < umbral) + tuple(dudoso_extra)
    elems = tuple(Elemento(g.texto, g.x0, g.y0, g.x1, g.y1, g.confianza, g.confianza < umbral)
                  for g in glifos if g.texto.strip())
    try:
        spec = parse_function(funcion)
    except BoolParseError as e:
        return LecturaExpresion(funcion, nombre, None, str(e), 0, tuple(cambios), dudosos, conf,
                                elementos=elems)
    unos = [minterm(i, spec.variables) for i in spec.unos]
    expr = Const(0) if not unos else unos[0] if len(unos) == 1 else Or(tuple(unos))
    return LecturaExpresion(funcion, nombre, expr, None, 0, tuple(cambios), dudosos, conf,
                            elementos=elems, funcion=funcion)


def leer_terminos(glifos: Sequence[Glifo], *, umbral: int = UMBRAL_CONFIANZA) -> LecturaExpresion | None:
    """Una línea «f(a,b,c) = Σm(0,2,5) + Σd(3,6)» o «F(A,B,C) = ΠM(1,4)»: la función como
    **lista de términos**. El OCR casi nunca lee el Σ o el Π (sale «E», «©», «U», «2»…), pero
    la forma ``m(números)`` no puede ser otra cosa: el signo se infiere y se dice (``cambios``).
    Hace falta la cabecera con las variables (sin ella no se sabe cuántas son ni su orden).
    ``None`` si la línea no tiene esa forma; una lectura con ``error`` si la tiene pero los
    números no cuadran (fuera de rango, repetidos)."""
    from academic_core.domain.digital.boolean.canonical import minterm
    from academic_core.domain.digital.boolean.expr import Const, Or
    from academic_core.domain.digital.boolean.parse import (
        BoolParseError,
        parse_function,
    )

    texto = "".join(g.texto for g in glifos)
    # Formas sin «m» (medido: ETH 2018/2020/2021, Michigan 2023): «Σ(3,5,...)»
    # o «Σ(0000,0100,...)» a secas, y «A=Σ(W,X,Y,Z)=(1,...)+d(9,14)».
    msub = _TERMINOS_SUB.fullmatch(texto)
    if msub is not None:
        nombres = [v.strip().upper() for v in re.split(r"[,.]", msub.group("vars"))]
        if (nombres and len(set(nombres)) == len(nombres)
                and all(VAR_RE.fullmatch(v) for v in nombres)):
            li = _items_a_enteros(msub.group("lista"), len(nombres))
            dc = (_items_a_enteros(msub.group("dc"), len(nombres))
                  if msub.group("dc") is not None else ([], False, len(nombres)))
            if li is not None and dc is not None:
                extra = (msub.group("lista"),) if li[1] or dc[1] else ()
                return _lectura_desde_lista(
                    glifos, nombres, li[0], dc[0],
                    f"{msub.group('n').upper()}({','.join(nombres)})", "Σm",
                    msub.group("prefijo") or "Σ", umbral, extra)
    if "=" not in texto:
        mbare = _TERMINOS_BARE.fullmatch(texto)
        if mbare is not None:
            li = _items_a_enteros(mbare.group("lista"))
            if li is not None and li[2] <= 26:
                nombres = [chr(ord("A") + i) for i in range(li[2])]
                dc = (_items_a_enteros(mbare.group("dc"), li[2])
                      if mbare.group("dc") is not None else ([], False, li[2]))
                if dc is not None:
                    extra = [f"({','.join(nombres)})"]    # variables supuestas
                    if li[1] or dc[1]:
                        extra.append(mbare.group("lista"))
                    return _lectura_desde_lista(
                        glifos, nombres, li[0], dc[0], f"F({','.join(nombres)})", "Σm",
                        mbare.group("prefijo") or "Σ", umbral, tuple(extra))
    partes = _IGUAL.split(texto)
    if len(partes) != 2:
        return None
    lhs, rhs = _LHS_TERMINOS.fullmatch(partes[0]), _RHS_TERMINOS.fullmatch(partes[1])
    if lhs is None or rhs is None:
        return None
    nombres = [v.strip().upper() for v in re.split(r"[,.]", lhs.group("vars"))]
    if any(not VAR_RE.fullmatch(v) for v in nombres) or len(set(nombres)) != len(nombres):
        return None
    nombres, sub_dudoso = _subindices_seguidos(nombres)
    lista = _numeros(rhs.group("lista"))
    dc = _numeros(rhs.group("dc")) if rhs.group("dc") is not None else ([], False)
    if lista is None or dc is None:
        return None
    nombre = f"{lhs.group('n').upper()}({','.join(nombres)})"
    signo = "Σm" if rhs.group("k") == "m" else "ΠM"
    funcion = f"{nombre} = {signo}({', '.join(map(str, lista[0]))})"
    if dc[0]:
        funcion += f" + d({', '.join(map(str, dc[0]))})"
    cambios = [_m("dd.lectura.notacion_terminos", t=_v(rhs.group("s") + rhs.group("k")), n=_v(signo))]
    if rhs.group("dc") is not None:
        cambios.append(_m("dd.lectura.notacion_terminos", t=_v(rhs.group("sd") + "d"), n=_v("d")))
    conf = min((g.confianza for g in glifos if g.texto.strip()), default=0)
    dudosos = tuple(g.texto for g in glifos if g.texto.strip().isalnum() and g.confianza < umbral)
    if lista[1] or dc[1]:
        dudosos += (rhs.group("lista"),)       # letras tomadas por cifras: se revisa
    if sub_dudoso:
        dudosos += (lhs.group("vars"),)        # un subíndice corregido: se revisa
    elems = tuple(Elemento(g.texto, g.x0, g.y0, g.x1, g.y1, g.confianza, g.confianza < umbral)
                  for g in glifos if g.texto.strip())
    try:
        spec = parse_function(funcion)
    except BoolParseError as e:
        return LecturaExpresion(funcion, nombre, None, str(e), 0, tuple(cambios), dudosos, conf,
                                elementos=elems)
    unos = [minterm(i, spec.variables) for i in spec.unos]
    expr = Const(0) if not unos else unos[0] if len(unos) == 1 else Or(tuple(unos))
    return LecturaExpresion(funcion, nombre, expr, None, 0, tuple(cambios), dudosos, conf,
                            elementos=elems, funcion=funcion)


def elegir_lectura(lecturas: Sequence[LecturaExpresion]) -> LecturaExpresion:
    """Coteja varias lecturas de la misma imagen (modos de OCR distintos).

    Solo si todas dan la misma expresión se devuelve sin aviso (la que tenga menos avisos
    y dudas; a igualdad, la primera). Si difieren, o alguna no se pudo interpretar, se
    devuelve la mejor como propuesta con un aviso: nunca se da por buena sin revisar."""
    if not lecturas:
        raise ValueError(_m("dd.lectura.no_hay_lecturas_cotejar"))

    def coste(i: int):
        lec = lecturas[i]
        return (lec.expr is None, len(lec.avisos) + len(lec.dudosos), i)

    mejor = lecturas[min(range(len(lecturas)), key=coste)]
    # también el texto: la igualdad de expresiones no distingue el orden de los operandos
    clave = (mejor.texto, mejor.expr, mejor.nombre, mejor.igualdades)
    otras = [lec for lec in lecturas if lec.expr is not None
             and (lec.texto, lec.expr, lec.nombre, lec.igualdades) != clave]
    fallidas = [lec for lec in lecturas if lec.expr is None]
    if mejor.expr is None:
        return mejor
    if otras:
        aviso = _m("dd.lectura.dos_lecturas_ocr_no", mejor=mejor.texto, otras="», «".join(o.texto for o in otras))
    elif fallidas:
        # un modo leyó algo y otro no: lo leído se propone, pero no se da por bueno
        aviso = _m("dd.lectura.solo_lecturas_ocr_pudo", error=_v(fallidas[0].error))
    else:
        return mejor
    return replace(mejor, avisos=(*mejor.avisos, aviso))


_IGUAL = re.compile(r"(?<![<>=])=(?![>=])")
_NOMBRE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\([A-Za-z0-9_]+(,[A-Za-z0-9_]+)*\))?")


def _asignacion(cx) -> str:
    return ", ".join(f"{k}={v}" for k, v in sorted((cx or {}).items())) or "—"


# -- tabla -----------------------------------------------------------------------------------


_CERO = {"0": "0", "O": "0", "o": "0", "Q": None, "D": None}
_UNO = {"1": "1", "l": "1", "I": "1", "|": "1", "i": None, "!": None}
_INDIF = {"X", "x", "-", "d", "—", "–", "−"}


def _valor(texto: str) -> tuple[str | None, str | None]:
    """(valor «0»/«1»/«X», corrección hecha) o (None, None) si no se reconoce."""
    t = texto.strip()
    if t in ("0", "1"):
        return t, None
    if t in _INDIF:
        return "X", None
    if _CERO.get(t):
        return "0", f"«{t}» → 0"
    if _UNO.get(t):
        return "1", f"«{t}» → 1"
    return None, None


_FORMA = {"0": (1,), "1": (0,)}     # huecos cerrados que tiene cada cifra impresa


def leer_tabla_texto(filas: Sequence[Sequence[Ficha]], *,
                     umbral: int = UMBRAL_CONFIANZA) -> LecturaTabla:
    """Tabla escrita como texto (``A B | F`` y filas ``0 1 | 1``), sin rejilla.

    La primera fila es la cabecera: sus fichas dan las columnas y sus ``|``, los
    separadores. En el resto, lo que cae sobre un separador se descarta (el OCR lee a
    veces el ``|`` como «1»: por eso se decide por la posición) y cada ficha va a la
    columna de la cabecera más cercana; si queda lejos de todas o dos caen en la misma,
    no se da tabla. Las filas que se quedan sin nada (``====|====``) se saltan."""
    def falla(motivo: str, donde=()) -> LecturaTabla:
        return LecturaTabla(None, (), (), motivo, (), (), 0, marcadas=tuple(donde))

    # cada ficha con su posición (fila, ficha) en la entrada, para marcar lo dudoso
    fs = [[(f, (i, j)) for j, f in enumerate(fila)] for i, fila in enumerate(filas) if fila]
    if len(fs) < 3:
        return falla(_m("dd.lectura.hacen_falta_cabecera_menos"))
    cab = fs[0]
    _seps_txt = frozenset({"", "|", ":", ";", "!", "¦"})
    seps = [f for f, _p in cab if f.texto.strip() in _seps_txt]
    cols = [(f, p) for f, p in cab if f.texto.strip() not in _seps_txt]
    if len(cols) < 2:
        return falla(_m("dd.lectura.cabecera_tiene_nombrar_menos"))
    ancho = _mediana([f.x1 - f.x0 for f, _p in cols])
    centros = [Fraction(f.x0 + f.x1, 2) for f, _p in cols]
    hueco = min((b - a for a, b in itertools.pairwise(centros)), default=ancho)

    def es_separador(f: Ficha) -> bool:
        cx = Fraction(f.x0 + f.x1, 2)
        return any(s.x0 - ancho / 2 <= cx <= s.x1 + ancho / 2 for s in seps)

    rejilla = [[Celda(f.texto, f.confianza, f.agujeros) for f, _p in cols]]
    origen: list[list[tuple[int, int] | None]] = [[p for _f, p in cols]]
    for n, fila in enumerate(fs[1:], start=2):
        resto = [(f, p) for f, p in fila if not es_separador(f)]
        if not resto:
            continue
        celdas: list[Celda | None] = [None] * len(cols)
        de: list[tuple[int, int] | None] = [None] * len(cols)
        for f, p in resto:
            cx = Fraction(f.x0 + f.x1, 2)
            k = min(range(len(cols)), key=lambda i: abs(centros[i] - cx))
            if abs(centros[k] - cx) > hueco / 2:
                return falla(_m("dd.lectura.linea_no_cae_bajo", n=_v(n), texto=_v(f.texto)), (p,))
            if celdas[k] is not None:
                return falla(_m("dd.lectura.linea_dos_cosas_bajo", n=_v(n), texto=_v(cols[k][0].texto)),
                             (de[k], p))
            celdas[k], de[k] = Celda(f.texto, f.confianza, f.agujeros), p
        rejilla.append([c if c is not None else Celda("") for c in celdas])
        origen.append(de)
    lec = leer_tabla(rejilla, umbral=umbral)
    # lo dudoso, en posiciones de la entrada (una celda vacía no tiene ficha: se omite)
    m = tuple(origen[r][k] for r, k in lec.marcadas if origen[r][k] is not None)
    return replace(lec, marcadas=m)


_SIGNO_LETRA = {"¥": "Y"}


def leer_tabla(celdas: Sequence[Sequence[Celda]], *,
               umbral: int = UMBRAL_CONFIANZA) -> LecturaTabla:
    """Tabla de verdad desde la rejilla leída (primera fila: cabecera)."""
    marcadas: list[tuple[int, int]] = []
    despl = 0
    grupo = ""
    grupo_f0: list = []

    def falla(motivo: str, ent=(), sal=(), cambios=(), dudosos=(), conf=0,
              donde: tuple[int, int] | None = None) -> LecturaTabla:
        if donde is not None:
            donde = (donde[0] + despl, donde[1])
        m = [*marcadas, donde] if donde is not None and donde not in marcadas else marcadas
        return LecturaTabla(None, tuple(ent), tuple(sal), motivo, tuple(cambios),
                            tuple(dudosos), conf, marcadas=tuple(dict.fromkeys(m)))

    filas = [list(f) for f in celdas]
    # Fila superior de grupo («Inputs»/«Outputs» fusionadas, medido: ETH 2017): si la
    # primera fila trae huecos (o menos celdas) y la segunda ya son nombres de señal
    # con todas las demás filas de su largo, aquella se ignora (marcada) y se lee la
    # segunda como cabecera. Una cabecera con un nombre en blanco de verdad no entra:
    # la fila siguiente serían cifras, no nombres.
    if len(filas) >= 4:
        f0, f1 = filas[0], filas[1]

        def _es_nombre(t: str) -> bool:
            t = t.strip()
            return bool(t) and t[0].isalpha() and t.replace("_", "").isalnum()

        if (len(f1) >= 3 and all(len(f) == len(f1) for f in filas[1:])
                and all(_es_nombre(c.texto) for c in f1)
                and any(c.texto.strip() for c in f0)
                and (len(f0) < len(f1) or any(not c.texto.strip() for c in f0))):
            grupo = " ".join(c.texto.strip() for c in f0 if c.texto.strip())
            grupo_f0 = list(f0)
            filas = filas[1:]
            despl = 1
    if len(filas) < 3:
        return falla(_m("dd.lectura.hacen_falta_cabecera_menos_2"))
    ncol = len(filas[0])
    if ncol < 2 or any(len(f) != ncol for f in filas):
        return falla(_m("dd.lectura.filas_no_tienen_todas"))
    todas = [c for f in filas for c in f if c.texto.strip()]
    conf = min((c.confianza for c in todas), default=0)
    cab = [c.texto.strip() for c in filas[0]]
    dudosos = [_m("dd.lectura.b.cabecera", texto=_v(c.texto), confianza=_fijo(c.confianza, '.0f')) for c in filas[0]
               if c.confianza < umbral]
    marcadas += [(despl, k) for k, c in enumerate(filas[0]) if c.confianza < umbral]
    for k, nombre in enumerate(cab):
        # un signo que el OCR da por una letra de la cabecera (medido: «Y» leída «¥» en una
        # tabla de Logisim, KTH IE1204): se toma por la letra, marcado
        if nombre in _SIGNO_LETRA:
            dudosos.append(_m("dd.lectura.cabecera_signo_letra", signo=_v(nombre),
                              letra=_v(_SIGNO_LETRA[nombre])))
            marcadas.append((0, k))
            cab[k] = nombre = _SIGNO_LETRA[nombre]
        if not nombre or not (nombre[0].isalpha() and nombre.replace("_", "").isalnum()):
            return falla(_m("dd.lectura.cabecera_no_nombre_senal", nombre=_v(nombre)), dudosos=dudosos,
                         conf=conf, donde=(0, k))
    if len(set(cab)) != len(cab):
        return falla(_m("dd.lectura.cabecera_repite_nombre"), dudosos=dudosos, conf=conf)
    cuerpo = filas[1:]
    valores: list[list[str | None]] = []
    cambios: list[str] = []
    if grupo:
        mg = _m("dd.lectura.cabecera_grupo", t=_v(grupo))
        cambios.append(mg)
        dudosos.append(mg)
        marcadas += [(0, k) for k, c in enumerate(grupo_f0) if c.texto.strip()]
    for r, fila in enumerate(cuerpo, start=1):
        vf = []
        for k, c in enumerate(fila):
            v, cambio = _valor(c.texto)
            if v is None and not c.texto.strip() and c.confianza == 0:
                return falla(_m("dd.lectura.fila_columna_hay_algo", r=_v(r), v=_v(cab[k])), cambios=cambios,
                             dudosos=dudosos, conf=conf,
                             donde=(r, k))
            forma = _FORMA.get(v) if v is not None else None
            if forma is not None and c.agujeros is not None and c.agujeros != forma:
                dudosos.append(_m("dd.lectura.fila_ocr_lee_forma", r=_v(r), v=_v(cab[k]), v2=_v(v), v3=_v(v),
                                  v4=_v(c.agujeros[0] if c.agujeros else 0)))
                marcadas.append((r + despl, k))
            if cambio:
                cambios.append(_m("dd.lectura.b.fila", r=_v(r), v=_v(cab[k]), cambio=_v(cambio)))
                dudosos.append(_m("dd.lectura.b.fila", r=_v(r), v=_v(cab[k]), cambio=_v(cambio)))
                marcadas.append((r + despl, k))
            elif c.texto.strip() and c.confianza < umbral:
                dudosos.append(_m("dd.lectura.b.fila_2", r=_v(r), v=_v(cab[k]), v2=_v(c.texto.strip()),
                                  confianza=_fijo(c.confianza, '.0f')))
                marcadas.append((r + despl, k))
            if v is None and c.texto.strip():
                return falla(_m("dd.lectura.a.fila_columna_no_0", r=_v(r), v=_v(cab[k]), v2=_v(c.texto.strip())),
                             cambios=cambios, dudosos=dudosos, conf=conf, donde=(r, k))
            vf.append(v)
        valores.append(vf)
    n = len(valores)
    k = n.bit_length() - 1
    if n != 1 << k or not 1 <= k < ncol:
        return falla(_m("dd.lectura.filas_tabla_completa_k", n=_v(n)), cambios=cambios, dudosos=dudosos,
                     conf=conf)
    indices = []
    for r, vf in enumerate(valores, start=1):
        bits = vf[:k]
        if any(b not in ("0", "1") for b in bits):
            return falla(_m("dd.lectura.fila_columnas_entrada_tienen", r=_v(r), k=_v(k)),
                         cab[:k], cab[k:], cambios, dudosos, conf)
        indices.append(int("".join(bits), 2))
    if len(set(indices)) != n:
        return falla(_m("dd.lectura.hay_combinaciones_entrada_repetidas"), cab[:k], cab[k:], cambios,
                     dudosos, conf)
    # un nombre de entrada de varias letras (``PS``, ``In1``, frecuentes en las tablas de una
    # máquina de estados) no vale como variable: se cambia por la primera letra libre, en
    # orden, con aviso (sale para revisar); los válidos se quedan como están y las salidas
    # admiten cualquier nombre (``OUT``, ``NS``)
    renombres: list[tuple[str, str]] = []
    libres = (x for x in "ABCDEFGHJKLMNPQRSTUVWYZ" if x not in cab)
    for j, nombre in enumerate(cab[:k]):
        if not VAR_RE.fullmatch(nombre):
            letra = next(libres, None)
            if letra is None:
                return falla(_m("dd.lectura.cabecera_no_nombre_senal", nombre=_v(nombre)),
                             dudosos=dudosos, conf=conf, donde=(0, j))
            renombres.append((nombre, letra))
            dudosos.append(_m("dd.lectura.nombre_cambiado", nombre=_v(nombre), letra=_v(letra)))
            marcadas.append((despl, j))
            cab[j] = letra
    unos, indif = [], []
    for j in range(k, ncol):
        o = d = 0
        for r, (i, vf) in enumerate(zip(indices, valores), start=1):
            v = vf[j]
            if v is None:
                return falla(_m("dd.lectura.fila_columna_celda_vacia", r=_v(r), v=_v(cab[j])), cab[:k], cab[k:],
                             cambios, dudosos, conf, donde=(r, j))
            if v == "1":
                o |= 1 << i
            elif v == "X":
                d |= 1 << i
        unos.append(o)
        indif.append(d)
    try:
        t = TruthTable(tuple(cab[:k]), tuple(cab[k:]), tuple(unos), tuple(indif))
    except ValueError as ex:
        return falla(str(ex).split(": ", 1)[-1], cab[:k], cab[k:], cambios, dudosos, conf)
    return LecturaTabla(t, tuple(cab[:k]), tuple(cab[k:]), None, tuple(cambios),
                        tuple(dudosos), conf, tuple(indices), tuple(dict.fromkeys(marcadas)),
                        tuple(renombres))


# -- mapas de Karnaugh (§13.6) -------------------------------------------------------------------


@dataclass(frozen=True)
class Etiqueta:
    """Texto leído **fuera** de la rejilla de un mapa (nombres, códigos ``00``…, letras de
    los corchetes), con su caja en las mismas coordenadas que las filas y columnas."""
    texto: str
    x0: int
    y0: int
    x1: int
    y1: int
    confianza: int = 100


@dataclass(frozen=True)
class LecturaKarnaugh:
    tabla: TruthTable | None
    columnas: tuple[str, ...]           # variables de las columnas, en el orden de sus códigos
    filas: tuple[str, ...]
    codigos_columnas: tuple[str, ...]   # «00», «01», «11», «10»… de cada columna
    codigos_filas: tuple[str, ...]
    error: str | None
    cambios: tuple[str, ...]
    dudosos: tuple[str, ...]
    confianza: int
    avisos: tuple[str, ...] = ()
    #: (fila, columna) de lo dudoso en la rejilla de entrada (con su cabecera, si la tiene)
    marcadas: tuple[tuple[int, int], ...] = ()

    @property
    def revisar(self) -> bool:
        return self.tabla is None or bool(self.dudosos) or bool(self.avisos)


_CODIGO = re.compile(r"[01]{1,3}")
_LETRAS = re.compile(r"[A-Za-z]{1,3}")


def _es_gray(codigos: Sequence[str]) -> bool:
    """Distintos, todos del mismo largo k, 2^k de ellos y vecinos (también el último con el
    primero) que difieren en un bit."""
    k = len(codigos[0]) if codigos else 0
    if not k or len(codigos) != 1 << k or len(set(codigos)) != len(codigos):
        return False
    if any(len(c) != k for c in codigos):
        return False
    return all(sum(a != b for a, b in zip(codigos[i], codigos[(i + 1) % len(codigos)])) == 1
               for i in range(len(codigos)))


def _por_corchetes(etiquetas: Sequence[Etiqueta], tramos: Sequence[tuple[int, int]],
                   eje: str) -> tuple[tuple[str, ...], tuple[str, ...]] | str:
    """Variables y códigos de un lado a partir de letras con corchete (``A`` sobre las
    columnas donde vale 1). Cada letra cubre las celdas cuyo centro tiene más cerca: con 2
    celdas, una; con 4, el par de celdas seguidas cuyo centro está más cerca. Devuelve un
    texto de error si no cuadra."""
    n = len(tramos)
    k = n.bit_length() - 1
    if len(etiquetas) != k:
        que = "columnas" if eje == "x" else "filas"
        return _m("dd.lectura.hacen_falta_letras_junto", k=_v(k), que=_palabra(que), n=_v(len(etiquetas)))
    centros = [Fraction(a + b, 2) for a, b in tramos]
    cubre: dict[str, set[int]] = {}
    for e in etiquetas:
        c = Fraction(e.x0 + e.x1, 2) if eje == "x" else Fraction(e.y0 + e.y1, 2)
        if n == 2:
            i = min(range(n), key=lambda j: abs(centros[j] - c))
            cubre[e.texto] = {i}
        else:
            b = min(range(1, n), key=lambda j: abs((centros[j - 1] + centros[j]) / 2 - c))
            cubre[e.texto] = {b - 1, b}
    nombres = tuple(sorted(cubre))
    if len(nombres) != k:
        return _m("dd.lectura.dos_letras_iguales_mismo")
    codigos = tuple("".join("1" if i in cubre[v] else "0" for v in nombres) for i in range(n))
    return nombres, codigos


_NEGADA = re.compile(r"[A-Za-z]'")
#: nombres con número, como «X1X2» (Toronto ECE 241: «X₁X₂»)
_NOMBRES_NUM = re.compile(r"(?:[A-Za-z]\d{1,2}){1,2}")


def _nombres_de(texto: str) -> tuple[str, ...]:
    """«AB» → (A, B); «X1X2» → (X1, X2): una letra con su número, si lo lleva."""
    if _NOMBRES_NUM.fullmatch(texto):
        return tuple(t.upper() for t in re.findall(r"[A-Za-z]\d{1,2}", texto))
    return tuple(texto.upper())


_GRAY_HABITUAL = {1: ("0", "1"), 2: ("00", "01", "11", "10")}


def _sin_numeros(etqs, letras, lados, columnas, filas, top, izda):
    """Mapa sin números de filas y columnas, con los nombres **en la esquina** de arriba a
    la izquierda («xy\\zw»: el de las filas a la izquierda y por encima de la rejilla, el de
    las columnas encima). Entonces (columnas, filas, códigos de columnas, de filas) con el
    orden Gray habitual (00 01 11 10); si no, ``None``. Los corchetes no son así: sus letras
    van junto a las filas, no en la esquina."""
    nc, nf = len(columnas), len(filas)
    bits = {2: 1, 4: 2}
    if nc not in bits or nf not in bits:
        return None
    arr = [i for i in letras if lados[i] in ("arriba",) and len(_nombres_de(etqs[i].texto)) == bits[nc]]
    esq = [i for i in letras if lados[i] in ("izquierda", "arriba") and etqs[i].y1 <= top
           and etqs[i].x1 <= izda and len(_nombres_de(etqs[i].texto)) == bits[nf] and i not in arr]
    if len(arr) != 1 or len(esq) != 1 or len(letras) != 2:
        return None
    return (_nombres_de(etqs[arr[0]].texto), _nombres_de(etqs[esq[0]].texto),
            _GRAY_HABITUAL[bits[nc]], _GRAY_HABITUAL[bits[nf]])


def _completar_gray(cods: dict[int, str], n: int) -> tuple[int, str] | None:
    """Si a una línea de ``n`` códigos le falta **uno** (no se leyó, o se leyó con otro
    largo: «1» por «11») y hay un único código que la deja en código Gray, ese (posición,
    código). Si no, ``None`` (y la lectura falla como antes)."""
    if n not in (2, 4):
        return None
    largo = 1 if n == 2 else 2
    buenos = {k: c for k, c in cods.items() if len(c) == largo}
    if len(buenos) != n - 1 or len(set(buenos.values())) != n - 1:
        return None
    k = next(j for j in range(n) if j not in buenos)
    todos = {"0", "1"} if largo == 1 else {"00", "01", "11", "10"}
    faltan = todos - set(buenos.values())
    if len(faltan) != 1:
        return None
    c = faltan.pop()
    if not _es_gray([buenos.get(j, c) for j in range(n)]):
        return None
    return k, c


def _por_llaves(etiquetas: Sequence[Etiqueta], tramos: Sequence[tuple[int, int]],
                eje: str) -> tuple[tuple[str, ...], tuple[str, ...]] | str:
    """Variables y códigos de un lado rotulado con llaves que dicen dónde vale 1 la
    variable (``B``) **y** dónde vale 0 (``B'``, con barra), como en los exámenes de
    ECE 2020 de Georgia Tech: ``B̄ B`` sobre las mitades de las columnas y ``D̄ D D̄``
    debajo. Cada rótulo cubre la celda, o el par de celdas seguidas, cuyo centro tiene más
    cerca. Cada variable tiene que quedar dicha en cada celda una sola vez (con o sin
    barra) o, si solo tiene rótulos sin barra, vale 0 donde no la cubren. Devuelve un texto
    de error si no cuadra."""
    n = len(tramos)
    k = n.bit_length() - 1
    centros = [Fraction(a + b, 2) for a, b in tramos]
    opciones = [({i}, centros[i]) for i in range(n)]
    if n > 2:
        opciones += [({i - 1, i}, (centros[i - 1] + centros[i]) / 2) for i in range(1, n)]
    unos: dict[str, set[int]] = {}
    ceros: dict[str, set[int]] = {}
    for e in etiquetas:
        c = Fraction(e.x0 + e.x1, 2) if eje == "x" else Fraction(e.y0 + e.y1, 2)
        cubre = min(opciones, key=lambda o: abs(o[1] - c))[0]
        v, neg = e.texto[0], e.texto.endswith("'")
        dest = ceros if neg else unos
        if dest.get(v, set()) & cubre:
            return _m("dd.lectura.dos_letras_iguales_mismo")
        dest.setdefault(v, set()).update(cubre)
    nombres = tuple(sorted(set(unos) | set(ceros)))
    if len(nombres) != k:
        que = "columnas" if eje == "x" else "filas"
        return _m("dd.lectura.hacen_falta_letras_junto", k=_v(k), que=_palabra(que), n=_v(len(nombres)))
    for v in nombres:
        u, z = unos.get(v, set()), ceros.get(v, set())
        if u & z or (z and u | z != set(range(n))) or not u:
            return _m("dd.lectura.dos_letras_iguales_mismo")
    codigos = tuple("".join("1" if i in unos[v] else "0" for v in nombres) for i in range(n))
    return nombres, codigos


_PRODUCTO = re.compile(r"(?:[A-Za-z]'?){2,4}")


def _por_productos(etiquetas: Sequence[Etiqueta], tramos: Sequence[tuple[int, int]],
                   eje: str) -> tuple[tuple[str, ...], tuple[str, ...]] | str:
    """Variables y códigos de un lado rotulado con **un producto por fila o columna**
    (``C̄D̄  C̄D  CD  CD̄``, como en el final de Fa18 de ECE 2020 de Georgia Tech): cada
    rótulo cae dentro de una sola celda y dice el valor de cada variable (con «'», 0).
    Todos con las mismas variables, en el mismo orden, y uno por celda; si no, un texto de
    error."""
    por_celda: dict[int, list[tuple[str, bool]]] = {}
    for e in etiquetas:
        c = Fraction(e.x0 + e.x1, 2) if eje == "x" else Fraction(e.y0 + e.y1, 2)
        k = [j for j, (a, b) in enumerate(tramos) if a <= c <= b]
        if len(k) != 1 or k[0] in por_celda:
            return _m("dd.lectura.dos_letras_iguales_mismo")
        por_celda[k[0]] = [(m.group(1).upper(), m.group(2) == "'")
                           for m in re.finditer(r"([A-Za-z])('?)", e.texto)]
    if set(por_celda) != set(range(len(tramos))):
        que = "columnas" if eje == "x" else "filas"
        return _m("dd.lectura.hacen_falta_letras_junto", k=_v(len(tramos)), que=_palabra(que),
                  n=_v(len(por_celda)))
    nombres = tuple(v for v, _n in por_celda[0])
    if len(set(nombres)) != len(nombres) or any(
            tuple(v for v, _n in por_celda[j]) != nombres for j in por_celda):
        return _m("dd.lectura.dos_letras_iguales_mismo")
    return nombres, tuple("".join("0" if n else "1" for _v_, n in por_celda[j])
                          for j in range(len(tramos)))


def leer_karnaugh(celdas: Sequence[Sequence[Celda]], columnas: Sequence[tuple[int, int]],
                  filas: Sequence[tuple[int, int]], etiquetas: Sequence[Etiqueta] = (), *,
                  salida: str = "F", umbral: int = UMBRAL_CONFIANZA) -> LecturaKarnaugh:
    """Mapa de Karnaugh desde su rejilla de celdas leídas y lo escrito alrededor.

    ``columnas`` y ``filas``: tramos ``(inicio, fin)`` de cada columna y fila de la rejilla;
    ``etiquetas``: lo leído fuera de ella. Se admiten tres formas de rotularlo:

    - **códigos Gray** fuera de la rejilla (``00 01 11 10`` encima de las columnas y a la
      izquierda de las filas) con los nombres (``AB``, ``CD``) más afuera;
    - **cabecera dentro** de la rejilla: primera fila y primera columna con los códigos y la
      esquina con los nombres (``AB`` arriba, ``C`` abajo: se leen en ese orden);
    - **corchetes**: una letra por variable junto a las filas o columnas donde vale 1.

    Variables de una letra; 2, 3 o 4 en total (2×2, 2×4, 4×2, 4×4). Falla cerrado si los
    códigos no son Gray, faltan nombres o las letras no cuadran; las celdas valen 0, 1 o X
    (``-``) con las mismas correcciones dudosas que la tabla de verdad."""
    cambios: list[str] = []
    dudosos: list[str] = []
    avisos: list[str] = []
    marcadas: list[tuple[int, int]] = []

    def falla(motivo: str, donde: tuple[int, int] | None = None, cols=(), fils=(),
              cc=(), cf=(), conf: int = 0) -> LecturaKarnaugh:
        m = [*marcadas, donde] if donde is not None else marcadas
        return LecturaKarnaugh(None, tuple(cols), tuple(fils), tuple(cc), tuple(cf), motivo,
                               tuple(cambios), tuple(dudosos), conf, tuple(avisos),
                               tuple(dict.fromkeys(m)))

    rej = [list(f) for f in celdas]
    if not rej or any(len(f) != len(rej[0]) for f in rej):
        return falla(_m("dd.lectura.rejilla_mapa_no_rectangular"))
    if len(columnas) != len(rej[0]) or len(filas) != len(rej):
        return falla(_m("dd.lectura.faltan_posiciones_filas_columnas"))
    etqs = [replace(e, texto=e.texto.strip()) for e in etiquetas if e.texto.strip()]
    for e in etqs:
        if e.confianza < umbral:
            dudosos.append(_m("dd.lectura.b.rotulo", texto=_v(e.texto), confianza=_v(e.confianza)))

    def codigo(t: str) -> str | None:
        t = t.strip()
        if _CODIGO.fullmatch(t):
            return t
        limpio = re.sub(r"[^0-9A-Za-z]", "", t)
        if limpio != t and _CODIGO.fullmatch(limpio):
            # signos pegados a un código («(01»): se quitan, y el rótulo queda dudoso
            cambios.append(_m("dd.lectura.b.rotulo_2", t=_v(t), limpio=_v(limpio)))
            dudosos.append(_m("dd.lectura.rotulo_leido_como", t=_v(t), limpio=_v(limpio)))
            return limpio
        return None

    f0, c0 = 0, 0                     # filas y columnas de cabecera dentro de la rejilla
    cols: tuple[str, ...] = ()
    fils: tuple[str, ...] = ()
    cc: tuple[str, ...] = ()
    cf: tuple[str, ...] = ()
    arriba = [codigo(c.texto) for c in rej[0][1:]]
    izq = [codigo(f[0].texto) for f in rej[1:]]
    if (len(rej) >= 3 and len(rej[0]) >= 3 and all(arriba) and all(izq)
            and _es_gray(arriba) and _es_gray(izq)):
        # cabecera dentro: la esquina dice los nombres («AB C»: columnas, después filas)
        f0 = c0 = 1
        cc, cf = tuple(arriba), tuple(izq)      # type: ignore[arg-type]
        trozos = re.findall(r"[A-Za-z]+", rej[0][0].texto)
        if len(trozos) != 2:
            # esquina vacía y los nombres fuera de la rejilla: uno encima (columnas) y otro a
            # la izquierda (filas), con tantas letras como bits; uno solo de cada lado, si
            # no, se falla (medido: KFUPM COE 202, «c d» y «a b» fuera de una rejilla con
            # la cabecera dentro). Queda para revisar
            def fuera(arr: bool, n: int) -> list[str]:
                out = []
                for e in etqs:
                    t = re.sub(r"\s+", "", e.texto)
                    if not re.fullmatch(r"[A-Za-z]+", t) or len(t) != n:
                        continue
                    if (arr and e.y1 <= filas[0][0] and columnas[1][0] <= (e.x0 + e.x1) / 2
                            <= columnas[-1][1]) or (not arr and e.x1 <= columnas[0][0]
                                                    and filas[1][0] <= (e.y0 + e.y1) / 2 <= filas[-1][1]):
                        out.append(t)
                return out
            arr_, izq_ = fuera(True, len(cc[0])), fuera(False, len(cf[0]))
            if not rej[0][0].texto.strip() and len(arr_) == 1 and len(izq_) == 1:
                trozos = [arr_[0], izq_[0]]
                dudosos.append(_m("dd.lectura.nombres_fuera_esquina", c=_v(arr_[0]), f=_v(izq_[0])))
            else:
                return falla(_m("dd.lectura.esquina_mapa_no_dice"), (0, 0))
        cols, fils = tuple(trozos[0].upper()), tuple(trozos[1].upper())
        if rej[0][0].confianza < umbral:
            dudosos.append(_m("dd.lectura.b.esquina", texto=_v(rej[0][0].texto), confianza=_v(rej[0][0].confianza)))
            marcadas.append((0, 0))
    else:
        top, fondo = filas[0][0], filas[-1][1]
        izda, dcha = columnas[0][0], columnas[-1][1]
        cx = [Fraction(e.x0 + e.x1, 2) for e in etqs]
        cy = [Fraction(e.y0 + e.y1, 2) for e in etqs]

        def lado(i: int) -> str | None:
            e = etqs[i]
            fuera = {"arriba": top - e.y1, "abajo": e.y0 - fondo,
                     "izquierda": izda - e.x1, "derecha": e.x0 - dcha}
            mejor = max(fuera, key=lambda k: fuera[k])
            return mejor if fuera[mejor] >= 0 else None

        lados = [lado(i) for i in range(len(etqs))]
        cod_c: dict[int, str] = {}
        cod_f: dict[int, str] = {}
        # los códigos de un lado van en **una línea**: lo que parece un código fuera de esa
        # línea (el borde de un recuadro gris leído «1», medido en GT Fa12 Quiz II) no cuenta
        alineados: set[int] = set()
        for ejes in (("arriba", "abajo"), ("izquierda", "derecha")):
            cand = [i for i, e in enumerate(etqs) if lados[i] in ejes and codigo(e.texto) is not None]
            centro = cy if ejes[0] == "arriba" else cx
            tam = [(etqs[i].y1 - etqs[i].y0) if ejes[0] == "arriba" else (etqs[i].x1 - etqs[i].x0)
                   for i in cand]
            mejor: list[int] = []
            for i in cand:
                tol = max(tam) / 2 if tam else 0
                linea = [j for j in cand if lados[j] == lados[i] and abs(centro[j] - centro[i]) <= tol]
                if len(linea) > len(mejor):
                    mejor = linea
            alineados |= set(mejor)
        for i, e in enumerate(etqs):
            t = codigo(e.texto)
            if t is None or lados[i] is None or i not in alineados:
                continue
            if lados[i] in ("arriba", "abajo"):
                k = [j for j, (a, b) in enumerate(columnas) if a <= cx[i] <= b]
                if k:
                    if k[0] in cod_c:
                        return falla(_m("dd.lectura.dos_codigos_sobre_columna", v=_v(k[0] + 1)))
                    cod_c[k[0]] = t
            else:
                k = [j for j, (a, b) in enumerate(filas) if a <= cy[i] <= b]
                if k:
                    if k[0] in cod_f:
                        return falla(_m("dd.lectura.dos_codigos_junto_fila", v=_v(k[0] + 1)))
                    cod_f[k[0]] = t
        letras = [i for i, e in enumerate(etqs)
                  if (_LETRAS.fullmatch(e.texto) or _NEGADA.fullmatch(e.texto)
                      or _NOMBRES_NUM.fullmatch(e.texto))
                  and lados[i] is not None]
        if cod_c or cod_f:
            # solo se deduce un código donde **se leyó algo** con forma de código, aunque con
            # letras por cifras o de otro largo («O1», «1»):
            # donde no hay nada escrito, faltan códigos y se falla (fallo cerrado)
            def rastro(arr: bool) -> set[int]:
                tramos_ = columnas if arr else filas
                cs = cx if arr else cy
                return {j for i, e in enumerate(etqs)
                        if _CODIGO.fullmatch(e.texto.strip().translate(_CIFRAS_OCR))
                        and lados[i] in (("arriba", "abajo") if arr else ("izquierda", "derecha"))
                        for j, (a, b) in enumerate(tramos_) if a <= cs[i] <= b}
            for cods, n, que, arr in ((cod_c, len(columnas), "columnas", True),
                                      (cod_f, len(filas), "filas", False)):
                hecho = _completar_gray(cods, n)
                if hecho is not None and hecho[0] not in cods and hecho[0] not in rastro(arr):
                    hecho = None
                if hecho is not None:
                    k, c = hecho
                    cods[k] = c
                    cambios.append(_m("dd.lectura.codigo_deducido", que=_palabra(que), v=_v(k + 1), c=_v(c)))
                    dudosos.append(_m("dd.lectura.codigo_deducido", que=_palabra(que), v=_v(k + 1), c=_v(c)))
            if len(cod_c) != len(columnas) or len(cod_f) != len(filas):
                return falla(_m("dd.lectura.a.hay_codigos_00_01"))
            cc = tuple(cod_c[j] for j in range(len(columnas)))
            cf = tuple(cod_f[j] for j in range(len(filas)))
            # nombres: el rótulo de letras de ese lado con tantas letras como bits
            def nombres(arr: bool, k: int) -> tuple[str, ...] | None:
                lados_ = ("arriba", "abajo") if arr else ("izquierda", "derecha")
                cand = [i for i in letras if len(_nombres_de(etqs[i].texto)) == k and lados[i] in lados_]
                return _nombres_de(etqs[cand[0]].texto) if len(cand) == 1 else None
            ncols, nfils = nombres(True, len(cc[0])), nombres(False, len(cf[0]))
            if ncols is None or nfils is None:
                return falla(_m("dd.lectura.no_ve_variables_van"), cc=cc, cf=cf)
            cols, fils = ncols, nfils
        elif any(_PRODUCTO.fullmatch(etqs[i].texto) and "'" in etqs[i].texto
                 for i in range(len(etqs)) if lados[i] is not None):
            # un producto por fila y por columna («C̄D̄ C̄D CD CD̄»)
            pc = [etqs[i] for i in range(len(etqs)) if _PRODUCTO.fullmatch(etqs[i].texto)
                  and lados[i] in ("arriba", "abajo")]
            pf = [etqs[i] for i in range(len(etqs)) if _PRODUCTO.fullmatch(etqs[i].texto)
                  and lados[i] in ("izquierda", "derecha")]
            rc = _por_productos(pc, columnas, "x")
            rf = _por_productos(pf, filas, "y")
            if isinstance(rc, str) or isinstance(rf, str):
                return falla(_junto(_m("dd.lectura.no_ven_rotulos_mapa"), rc if isinstance(rc, str) else rf))
            (cols, cc), (fils, cf) = rc, rf
        elif (sin_numeros := _sin_numeros(etqs, letras, lados, columnas, filas, top, izda)) is not None:
            # sin los números de filas y columnas (el examen pide escribirlos): los nombres en
            # la esquina y el orden Gray **habitual** supuesto; siempre para revisar
            cols, fils, cc, cf = sin_numeros
            dudosos.append(_m("dd.lectura.codigos_supuestos", c=_v(" ".join(cc)), f=_v(" ".join(cf))))
            avisos.append(_m("dd.lectura.codigos_supuestos", c=_v(" ".join(cc)), f=_v(" ".join(cf))))
        else:
            # corchetes: letras sueltas a los lados (o nombres cortos de señal «S1», «SEL» si
            # no bastan las de una letra, p. ej. Libro Teoria ETSETB)
            una = [i for i in letras if len(etqs[i].texto.rstrip("'")) == 1]
            lc = [etqs[i] for i in una if lados[i] in ("arriba", "abajo")]
            lf = [etqs[i] for i in una if lados[i] in ("izquierda", "derecha")]
            kc = len(columnas).bit_length() - 1
            kf = len(filas).bit_length() - 1
            if len(lc) != kc or len(lf) != kf:
                nom_c = [i for i, e in enumerate(etqs) if lados[i] is not None
                         and re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,3}'?", e.texto)]
                lc_n = [etqs[i] for i in nom_c if lados[i] in ("arriba", "abajo")]
                lf_n = [etqs[i] for i in nom_c if lados[i] in ("izquierda", "derecha")]
                if len(lc_n) == kc and len(lf_n) == kf:
                    lc, lf = lc_n, lf_n
            llaves = any(e.texto.endswith("'") for e in lc + lf)
            por = _por_llaves if llaves else _por_corchetes
            rc = por([replace(e, texto=e.texto.upper()) for e in lc], columnas, "x")
            rf = por([replace(e, texto=e.texto.upper()) for e in lf], filas, "y")
            if isinstance(rc, str) or isinstance(rf, str):
                return falla(_junto(_m("dd.lectura.no_ven_rotulos_mapa"), rc if isinstance(rc, str) else rf))
            (cols, cc), (fils, cf) = rc, rf
            dudosos.append(_m("dd.lectura.variables_deducidas_donde_estan"))
    nombres_ = (*cols, *fils)
    if len(set(nombres_)) != len(nombres_):
        return falla(_m("dd.lectura.variable_esta_vez_filas"),
                     cols=cols, fils=fils, cc=cc, cf=cf)
    for eje, cods, vs in (("columnas", cc, cols), ("filas", cf, fils)):
        if not _es_gray(cods) or len(cods[0]) != len(vs):
            return falla(_m("dd.lectura.codigos_no_son_codigo", eje=_palabra(eje), v=_v(' '.join(cods)), n=_v(len(vs))),
                         cols=cols, fils=fils, cc=cc, cf=cf)
    cuerpo = [f[c0:] for f in rej[f0:]]
    if len(cuerpo) != len(cf) or len(cuerpo[0]) != len(cc):
        return falla(_m("dd.lectura.mapa_no_tiene_tantas"),
                     cols=cols, fils=fils, cc=cc, cf=cf)
    if not 2 <= len(nombres_) <= 5:
        return falla(_m("dd.lectura.solo_mapas_2_4"), cols=cols, fils=fils, cc=cc, cf=cf)
    conf = min([c.confianza for f in cuerpo for c in f] + [e.confianza for e in etqs] or [0])
    orden = tuple(sorted(nombres_))
    unos, indif = [], []
    # mapa que solo escribe los unos (y las X): las celdas en blanco son ceros. Solo si
    # **ninguna** celda dice 0 y alguna dice 1; con un 0 escrito, una celda en blanco es una
    # lectura perdida y se falla. Cada celda en blanco queda marcada para revisar (medido:
    # ECE 2020 de Georgia Tech, Fa12, examen 2)
    leidos = [_valor(c.texto)[0] for f in cuerpo for c in f]
    blancos_cero = ("0" not in leidos and "1" in leidos
                    and any(not c.texto.strip() for f in cuerpo for c in f))
    if blancos_cero:
        avisos.append(_m("dd.lectura.blancos_cero"))
        dudosos.append(_m("dd.lectura.blancos_cero"))
    for r, fila in enumerate(cuerpo):
        for k, c in enumerate(fila):
            donde = (r + f0, k + c0)
            v, cambio = _valor(c.texto)
            if v is None and blancos_cero and not c.texto.strip():
                marcadas.append(donde)
                continue
            if v is None:
                motivo = (_m("dd.lectura.a.celda_vacia") if not c.texto.strip()
                          else f"«{c.texto.strip()}» no es 0, 1 ni X")
                return falla(_m("dd.lectura.a.fila_columna", v=_v(r + 1), v2=_v(k + 1), motivo=_v(motivo)), donde, cols,
                             fils,
                             cc, cf, conf)
            if cambio:
                cambios.append(_m("dd.lectura.a.fila_columna_2", v=_v(r + 1), v2=_v(k + 1), cambio=_v(cambio)))
                dudosos.append(_m("dd.lectura.a.fila_columna_2", v=_v(r + 1), v2=_v(k + 1), cambio=_v(cambio)))
                marcadas.append(donde)
            elif c.confianza < umbral:
                dudosos.append(_m("dd.lectura.a.fila_columna_3", v=_v(r + 1), v2=_v(k + 1), v3=_v(c.texto.strip()),
                                  confianza=_v(c.confianza)))
                marcadas.append(donde)
            bits = dict(zip(cols, cc[k])) | dict(zip(fils, cf[r]))
            i = int("".join(bits[x] for x in orden), 2)
            (unos if v == "1" else indif if v == "X" else []).append(i)
    from academic_core.domain.digital.boolean.truth import truth_table_from_indices
    # nombres de señal de varias letras («SEL»): se renombran a una letra libre para TruthTable
    orden_tt: list[str] = []
    usados = {v for v in orden if re.fullmatch(r"[A-Za-z]\d*", v)}
    renombre: dict[str, str] = {}
    for v in orden:
        if re.fullmatch(r"[A-Za-z]\d*", v):
            orden_tt.append(v)
        else:
            libre = next(c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if c not in usados)
            usados.add(libre)
            renombre[v] = libre
            orden_tt.append(libre)
            avisos.append(f"«{v}» renombrada a «{libre}»")
    if renombre:
        cols = tuple(renombre.get(v, v) for v in cols)
        fils = tuple(renombre.get(v, v) for v in fils)
    t = truth_table_from_indices(tuple(orden_tt), unos, indif, output=salida)
    return LecturaKarnaugh(t, cols, fils, cc, cf, None, tuple(cambios), tuple(dudosos), conf,
                           tuple(avisos), tuple(dict.fromkeys(marcadas)))


__all__ = ["UMBRAL_CONFIANZA", "Celda", "Componente", "Elemento", "Etiqueta", "Ficha", "Glifo",
           "LecturaExpresion", "LecturaKarnaugh", "LecturaTabla", "barras", "elegir_lectura",
           "leer_expresion", "leer_karnaugh", "leer_tabla", "leer_tabla_texto"]
