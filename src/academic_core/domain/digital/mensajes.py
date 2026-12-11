# SPDX-License-Identifier: MIT
"""Mensajes del dominio con su plantilla y sus datos aparte (DL-13 corte 18, §16.2).

Un :class:`Mensaje` **es** el texto en español de siempre (una subclase de ``str``: se compara,
se guarda y se concatena igual), pero recuerda la **clave** de su plantilla y los **campos**
con que se rellenó. La interfaz, al mostrarlo, toma la plantilla de su catálogo en el idioma
en uso y escribe los campos numéricos con los separadores de la región. El dominio no depende
de la interfaz ni usa ``float``.

Campos:
- **números**: ``int`` (no ``bool``), ``Decimal`` o ``Fraction`` con desarrollo decimal finito.
  En el texto español van con punto decimal; en la interfaz, con el formato de la región;
- **texto**: todo lo demás (bits, patrones, notación como «0.0(0011)», nombres). No se toca;
- otro :class:`Mensaje`: se muestra a su vez en el idioma en uso.
- :class:`Lista` (``lista(xs)``): números separados; la interfaz los escribe con la región y,
  con coma decimal, separados con «; »;
- :class:`Tabla`: cabecera y celdas aparte; la interfaz traduce y vuelve a medir las
  columnas;
- :class:`Cientifico` (``cientifico(v)``): notación científica; la interfaz escribe la mantisa
  con la región y deja el exponente.

Lo que se pierde: una operación de ``str`` (``+``, ``strip``, ``join``…) devuelve un ``str``
normal, sin plantilla; se muestra en español y con punto. Por eso los textos que la interfaz
enseña sueltos (pasos, sellos, avisos, títulos) se dejan como ``Mensaje`` sin componer, y un
informe de varias líneas se une con :func:`lineas` (o :func:`junto`), que guarda las partes.

Las plantillas se registran por módulo con :func:`registrar`; una clave repetida es un error.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from decimal import Decimal
from fractions import Fraction
from typing import Self

#: clave → plantilla en español (campos entre llaves, como ``str.format``)
PLANTILLAS: dict[str, str] = {}


def registrar(plantillas: Mapping[str, str]) -> None:
    """Añade plantillas al registro. Una clave ya registrada con otro texto es un error."""
    for clave, texto in plantillas.items():
        previo = PLANTILLAS.get(clave)
        if previo is not None and previo != texto:
            raise KeyError(f"plantilla repetida con otro texto: {clave!r}")
        PLANTILLAS[clave] = texto


def es_numero(v) -> bool:
    """Si el campo es un número que la interfaz puede escribir con la región."""
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, Decimal)):
        return True
    if isinstance(v, Fraction):
        d = v.denominator
        for p in (2, 5):
            while d % p == 0:
                d //= p
        return d == 1
    return False


def decimal_de(v: Fraction | int | Decimal) -> Decimal:
    """El valor exacto de un número de desarrollo decimal finito como ``Decimal`` (exacto)."""
    if isinstance(v, Decimal):
        return v
    if isinstance(v, int):
        return Decimal(v)
    if not es_numero(v):
        raise ValueError(f"{v} no tiene desarrollo decimal finito")
    signo = "-" if v < 0 else ""
    v = abs(v)
    ent, resto = divmod(v.numerator, v.denominator)
    cifras = []
    while resto:
        resto *= 10
        c, resto = divmod(resto, v.denominator)
        cifras.append(str(c))
    return Decimal(f"{signo}{ent}" + ("." + "".join(cifras) if cifras else ""))


def texto_es(v) -> str:
    """Un campo escrito como en el texto español (números con punto, exactos)."""
    if isinstance(v, Decimal):
        return format(v, "f")
    if isinstance(v, Fraction) and es_numero(v):
        return format(decimal_de(v), "f")
    return str(v)


class Nombre(str):
    """Un nombre del dominio que la interfaz ya traduce con su catálogo (``TX.tr``), como el de
    una ley del álgebra, usado como campo de un ``Mensaje``. Igual al texto español."""

    __slots__ = ()


class NombreEnMinusculas(str):
    """Un :class:`Nombre` del catálogo escrito en minúsculas dentro de una frase («… por
    idempotencia»): igual al texto español en minúsculas; la interfaz traduce ``original``
    con ``TX.tr`` y lo pasa a minúsculas."""

    def __new__(cls, nombre: str):
        x = super().__new__(cls, str(nombre).lower())
        x.original = str(nombre)
        return x

    def __reduce__(self):
        return (NombreEnMinusculas, (self.original,))


class Capital(str):
    """Un texto (con plantilla) con la primera letra en mayúscula, como ``t[0].upper() +
    t[1:]``: igual a eso en español; la interfaz traduce ``texto`` y pone la mayúscula."""

    def __new__(cls, texto: str):
        x = super().__new__(cls, texto[:1].upper() + texto[1:])
        x.texto = texto
        return x

    def __reduce__(self):
        return (Capital, (self.texto,))


class Cientifico(str):
    """Un número en notación científica como campo: el texto español es el de siempre,
    ``format(v, ".{cifras}E")`` («6.1705E-6»), y guarda la mantisa y el exponente para que la
    interfaz escriba la mantisa con la región («6,1705E-6»). Lo que no tiene esa forma
    (``Infinity``, ``NaN``) se queda en texto (``mantisa`` vacía)."""

    mantisa: str
    exponente: str

    def __new__(cls, texto: str) -> Self:
        obj = super().__new__(cls, texto)
        man, e, exp = texto.partition("E")
        cuerpo = man.lstrip("+-")
        ok = e and cuerpo.replace(".", "", 1).isdigit() and exp.lstrip("+-").isdigit()
        obj.mantisa, obj.exponente = (man, exp) if ok else ("", "")
        return obj

    def __getnewargs__(self):
        return (str(self),)

    def __repr__(self) -> str:
        return f"Cientifico({str.__repr__(self)})"


class Lista(str):
    """Una lista de números como campo: el texto español es el de siempre (los elementos con
    ``como``, por defecto ``str``, unidos con ``sep``) y guarda los elementos (cada uno como
    :func:`campo`). La interfaz escribe cada número con la región y, si la coma es decimal y
    el separador es «, », separa con «; » para que no sea ambigua (la forma que acepta
    ``regional.entrada_lista`` al escribir)."""

    elementos: tuple
    sep: str

    def __new__(cls, elementos, sep: str = ", ", como=str) -> Self:
        els = tuple(campo(x, como) for x in elementos)
        obj = super().__new__(cls, sep.join(texto_es(x) for x in els))
        obj.elementos, obj.sep = els, sep
        return obj

    def __getnewargs__(self):
        return (self.elementos, self.sep)

    def __repr__(self) -> str:
        return f"Lista({self.elementos!r}, {self.sep!r})"


def lista(elementos, sep: str = ", ", como=str) -> Lista:
    """Atajo de :class:`Lista`."""
    return Lista(elementos, sep, como)


def maquetar(cabecera, filas, alinear: str, texto_de=str, sep: str = "  ", sangria: str = "",
             anchos=(), nota=None) -> list[str]:
    """Las líneas de una tabla de texto: cada columna tan ancha como su celda más larga (y como
    ``anchos[i]``), alineada con ``alinear[i]`` (``<`` o ``>``); ``texto_de`` escribe cada celda
    (el texto español o el de la interfaz). ``nota`` va tras la cabecera."""
    filas = [[texto_de(c) for c in f] for f in filas]
    cab = None if cabecera is None else [texto_de(c) for c in cabecera]
    n = len(alinear)
    ancho = [max([anchos[i] if i < len(anchos) else 0]
                 + ([len(cab[i])] if cab else []) + [len(f[i]) for f in filas]) for i in range(n)]

    def linea(celdas):
        partes = [c.rjust(ancho[i]) if alinear[i] == ">" else c.ljust(ancho[i])
                  for i, c in enumerate(celdas)]
        return (sangria + sep.join(partes)).rstrip()

    out = [] if cab is None else [linea(cab) + ("" if nota is None else sep + texto_de(nota))]
    return out + [linea(f) for f in filas]


class Tabla(str):
    """Una tabla de texto: cabecera (celdas, que pueden ser ``Mensaje``), filas y alineación de
    cada columna. El texto español es ``texto`` (el que escribía el código, columna a columna
    con sus anchos fijos) o, si no se da, :func:`maquetar` en español. La interfaz traduce
    cabecera y celdas y vuelve a medir las columnas, así que siguen alineadas en otro idioma
    (DL-13 corte 21)."""

    cabecera: tuple | None
    filas: tuple
    alinear: str
    sep: str
    sangria: str
    anchos: tuple
    nota: object

    def __new__(cls, cabecera, filas, alinear: str, texto: str | None = None, sep: str = "  ",
                sangria: str = "", anchos=(), nota=None) -> Self:
        filas = tuple(tuple(f) for f in filas)
        cab = None if cabecera is None else tuple(cabecera)
        if any(len(f) != len(alinear) for f in filas + ((cab,) if cab else ())):
            raise ValueError("cada fila de la tabla tiene una celda por columna")
        if texto is None:
            texto = "\n".join(maquetar(cab, filas, alinear, texto_es, sep, sangria, anchos, nota))
        obj = super().__new__(cls, texto)
        obj.cabecera, obj.filas, obj.alinear = cab, filas, alinear
        obj.sep, obj.sangria, obj.anchos, obj.nota = sep, sangria, tuple(anchos), nota
        return obj

    def __getnewargs__(self):
        return (self.cabecera, self.filas, self.alinear, str(self), self.sep, self.sangria,
                self.anchos, self.nota)

    def __repr__(self) -> str:
        return f"Tabla({self.cabecera!r}, {self.filas!r}, {self.alinear!r})"


def cientifico(v: Decimal | int, cifras: int = 4) -> Cientifico:
    """``v`` en notación científica con ``cifras`` decimales en la mantisa, como campo."""
    return Cientifico(format(Decimal(v), f".{cifras}E"))


class Mensaje(str):
    """Texto en español con su clave de plantilla y sus campos (ver el módulo)."""

    clave: str
    campos: dict

    def __new__(cls, clave: str, **campos) -> Self:
        plantilla = PLANTILLAS[clave]                 # KeyError: clave sin registrar
        texto = plantilla.format(**{k: texto_es(v) for k, v in campos.items()})
        obj = super().__new__(cls, texto)
        obj.clave = clave
        obj.campos = dict(campos)
        return obj

    def __getnewargs_ex__(self):                      # copia y pickle conservan los datos
        return (self.clave,), dict(self.campos)

    def __repr__(self) -> str:
        return f"Mensaje({self.clave!r}, {str.__repr__(self)})"


def m(clave: str, **campos) -> Mensaje:
    """Atajo de :class:`Mensaje`."""
    return Mensaje(clave, **campos)


def campo(v, como=str):
    """``v`` como campo de un ``Mensaje``: el número si su texto español (``texto_es``) es el
    mismo que ``como(v)`` (lo que escribía el texto de siempre); si no, ese texto. Así migrar
    un texto a plantilla no cambia ni un carácter del español."""
    if es_numero(v) and texto_es(v) == como(v):
        return v
    if como is str and isinstance(v, str):
        return v                            # un Mensaje sigue siendo Mensaje (el mismo texto)
    return como(v)


def fijo(v, spec: str):
    """``format(v, spec)`` (formato fijo, p. ej. ``".0f"``) como campo: el número exacto que
    escribe ese formato si es un decimal (``Decimal`` de su texto, que se escribe igual en
    español y con la coma de la región en la interfaz); si no (binario, hexadecimal,
    relleno: ``"03b"``, ``"X"``, ``">4"``), el texto tal cual."""
    texto = format(v, spec)
    if spec[-1:] in ("f", "F", "d") and re.fullmatch(r"-?\d+(\.\d+)?", texto):
        d = Decimal(texto)
        if texto_es(d) == texto:
            return d
    return texto


def detalle(exc) -> str:
    """El mensaje de un error sin su código (``INVALID_X: …``): el ``Mensaje`` que guardó al
    crearse (atributo ``detalle``) o, si no lo tiene, el texto."""
    d = getattr(exc, "detalle", None)
    if d is not None:
        return d
    texto = getattr(exc, "message", None) or str(exc)
    cod, sep, resto = texto.partition(": ")
    return resto if sep and cod.replace("_", "").isalnum() and cod.isupper() else texto


def valor(v):
    """Un valor de un f-string como campo, con el texto exacto que daba ``f"{v}"``: un ``str``
    (también un ``Mensaje``, que así se traduce) tal cual; un número como :func:`campo` si su
    texto es ese; lo demás, ``format(v, "")``."""
    if isinstance(v, str):
        return v
    return campo(v, lambda x: format(x, ""))


def error(cls, codigo: str, msg, **kw):
    """``cls(f"{codigo}: {msg}", **kw)`` con ``msg`` como ``detalle`` (un error con código y
    mensaje con plantilla, sin función ``_bad`` propia)."""
    return con_detalle(cls(f"{codigo}: {msg}", **kw), msg)


def con_detalle(exc, msg):
    """Pone ``msg`` como ``detalle`` de ``exc`` y lo devuelve (para los ``_bad`` de cada
    módulo)."""
    exc.detalle = msg
    return exc


class Compuesto(str):
    """Varias partes unidas con un separador que no es de ningún idioma (``"\n"`` en un
    informe de varias líneas, ``""`` para pegar una parte a otra). Es el texto unido de
    siempre (``str``) y guarda las partes, que la interfaz muestra una a una (cada
    ``Mensaje``, con su plantilla); así un informe no pierde sus plantillas al unirse
    (DL-13 corte 20)."""

    partes: tuple
    sep: str

    def __new__(cls, partes, sep: str = "\n") -> Self:
        partes = tuple(partes)
        obj = super().__new__(cls, sep.join(str.__str__(p) if isinstance(p, str) else str(p)
                                            for p in partes))
        obj.partes = partes
        obj.sep = sep
        return obj

    def __getnewargs__(self):                         # copia y pickle conservan las partes
        return (self.partes, self.sep)

    def __repr__(self) -> str:
        return f"Compuesto({self.partes!r}, {self.sep!r})"


class Recorte(str):
    """Un texto largo recortado como hacen las trazas E0 con lo que pasa de ``maximo``
    caracteres (``t[:corte] + "…"``): igual a eso en español; guarda el ``texto`` entero (con
    su plantilla) para que la interfaz lo traduzca y lo recorte después (DL-13)."""

    def __new__(cls, texto: str, maximo: int, corte: int):
        x = super().__new__(cls, texto[:corte] + "…")
        x.texto, x.maximo, x.corte = texto, maximo, corte
        return x

    def __reduce__(self):
        return (Recorte, (self.texto, self.maximo, self.corte))


def recorta(texto: str, maximo: int = 500, corte: int = 497) -> str:
    """``texto`` si cabe en ``maximo`` caracteres; si no, ``texto[:corte] + "…"`` sin perder
    la plantilla."""
    return texto if len(texto) <= maximo else Recorte(texto, maximo, corte)


def lineas(partes) -> Compuesto:
    """Un informe de varias líneas: ``"\n".join(partes)`` sin perder las plantillas."""
    return Compuesto(partes, "\n")


def partir_lineas(x: str) -> list:
    """``x.split("\n")`` sin perder las plantillas: si ``x`` es un informe de varias líneas
    (:func:`lineas`) cuyas partes no llevan saltos dentro, sus partes; si no, el ``split``."""
    if isinstance(x, Compuesto) and x.sep == "\n" and not any("\n" in p for p in x.partes):
        return list(x.partes)
    return x.split("\n")


def junto(*partes) -> Compuesto:
    """Partes pegadas sin separador (``a + b``) sin perder las plantillas."""
    return Compuesto(partes, "")


#: palabras sueltas que el dominio pone como campo de una plantilla («las columnas», «el
#: minitérmino», «detectado antes de redondear», «modelo inercial»): cada una con su plantilla
#: ``w.<palabra sin tildes>`` para que se traduzca (DL-13 corte 23); el dato sigue siendo la
#: palabra. Las que la persona escribe como opción (``asc``, ``par``...) no están: son sintaxis.
PALABRAS = ("columnas", "filas", "minitérmino", "indiferente", "esencial", "inexacto",
            "invalida", "antes", "despues", "desde", "hasta", "inercial", "transporte", "ventana")
_SIN_TILDE = str.maketrans("áéíóú", "aeiou")
registrar({f"w.{p.translate(_SIN_TILDE)}": p for p in PALABRAS})


def palabra(x):
    """``x`` como campo: si es una de :data:`PALABRAS`, con su plantilla (se traduce); si no,
    el valor tal cual (:func:`valor`)."""
    if type(x) is str and x in PALABRAS:
        return m(f"w.{x.translate(_SIN_TILDE)}")
    return valor(x)


__all__ = [
    "PLANTILLAS",
    "Capital",
    "Cientifico",
    "Compuesto",
    "Lista",
    "Mensaje",
    "Nombre",
    "NombreEnMinusculas",
    "Recorte",
    "Tabla",
    "campo",
    "cientifico",
    "con_detalle",
    "decimal_de",
    "detalle",
    "error",
    "es_numero",
    "fijo",
    "junto",
    "lineas",
    "lista",
    "m",
    "maquetar",
    "palabra",
    "partir_lineas",
    "recorta",
    "registrar",
    "texto_es",
    "valor",
]
