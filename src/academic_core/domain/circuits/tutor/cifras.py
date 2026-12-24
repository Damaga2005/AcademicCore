# SPDX-License-Identifier: MIT
"""CI-14 (§16.1, §16.5): el verificador de cifras.

«Un verificador comprueba que **cada número del texto generado aparece en la traza** y, si
no, se descarta el texto y se muestra la traza cruda». Esto es ese verificador, **sin modelo de
lenguaje**: expresiones regulares y ``Decimal``. Falla cerrado: si no puede decidir, el texto no
se verifica.

Qué cuenta como «aparece en la traza» (``Contexto``):

- un número del texto ``x`` escrito con ``k`` cifras significativas **aparece** si algún número
  ``c`` del contexto, redondeado a ``k`` cifras (a la par o al par más próximo: se aceptan los dos
  modos), es igual a ``x``; así «5.45» aparece si la traza trae 5.4545… y «5.46» no.
- con unidad: ``2.522 mA`` equivale a ``0.002522 A`` (el prefijo SI se aplica a los dos lados);
  el signo cuenta (``−96`` no es ``96``) y **no** se aceptan derivados (``|x|``, ``1/x``, ``100·x``):
  una cifra nueva es una cifra no verificada, aunque sea correcta.
- las fracciones del motor (``60/11``) aportan su valor decimal al contexto.
- **no** son cifras: los índices (``Paso 3 de 7``, ``1.`` al inicio de línea, ``[e12]``) y los
  identificadores con dígitos (``R1``, ``V2``, ``Q1``, ``V(n2)``, ``f0``, ``ω_c``), que se
  comprueban aparte: un **nombre de componente** que no está en el contexto también falla.
- una **unidad** tras un número debe existir en el contexto (su unidad base, con cualquier
  prefijo) o ser adimensional.

Límites declarados: no entiende números escritos con letras («doce»), ni potencias de diez
escritas como texto libre salvo ``×10^n`` / ``e``; un número así escrito se verificaría como la
mantisa y el exponente por separado (y fallaría el exponente si no está en el contexto). No
verifica **afirmaciones** («el diodo está en directa»), solo cifras, unidades y nombres.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

MAX_TEXTO = 60_000
_MENOS = "−"

_PREFIJOS = {"f": -15, "p": -12, "n": -9, "u": -6, "µ": -6, "μ": -6, "m": -3, "": 0,
             "k": 3, "K": 3, "M": 6, "G": 9, "T": 12}
#: unidades que se reconocen tras un número (símbolo sin prefijo → clave)
_UNIDADES = ("ohm", "Ω", "V", "A", "W", "F", "H", "Hz", "s", "dB", "rad", "°", "deg", "K", "C",
             "J", "S", "T", "%", "VA", "var", "Wb", "N", "m")

_NUM = (r"(?<![\w.])[+\-−]?(?:\d+(?:[.,]\d+)?|[.,]\d+)"
        r"(?:\s*[×x·*]\s*10\^?\(?[+\-−]?\d+\)?|[eE][+\-−]?\d+)?")
_RE_NUM = re.compile(_NUM)
_RE_FRAC = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)(?![\w.])")
_RE_ESTRUCT = re.compile(
    r"\bPaso\s+\d+(?:\s+de\s+\d+)?\b|^\s*\d+[.)]\s|\[e\d+\]|\be\d+\b|\bnivel\s+\d\b|\bniveles?\s+\d\b|"
    r"\bCI-[A-Z]+-\d+\b|\bCI-CALC-[\w-]+\b|\bsha256:\w+\b|\b[0-9a-f]{16}\b|\b\d+\s+de\s+\d+\b",
    re.I | re.M)
# cuantificadores acotados: sin ellos, «eeee…» sin dígitos es cuadrático (medido: 79 s con 10⁵ letras)
# 2026-11-28: un nombre de resultado con «_» y un decimal («engancha_1.2» del PLL) es un nombre
# entero; antes se enmascaraba «engancha_1» y quedaba la cifra «.2» suelta (falso «no verificado»)
_RE_IDENT = re.compile(r"(?<![\w.])(?:[A-Za-zωΩΔμµαβγ][A-Za-z0-9ωΩΔμµαβγ]{0,30}_\d{1,6}\.\d{1,6}(?![\w.])|"
                       r"[A-Za-zωΩΔμµαβγ][A-Za-z0-9ωΩΔμµαβγ_]{0,30}?\d[A-Za-z0-9_]{0,30}|[VIPZYS]\([^()\s]{1,12}\))")
_RE_IMAGINARIO = re.compile(r"(?<![\w.])j(?=\d{1,60}(?:[.,]\d|(?![\w.])))")
_RE_COMPONENTE = re.compile(r"\b[RCLVIQDMJXUTEFGHK]\d{1,6}[A-Za-z0-9_]{0,30}\b")
_RE_UNIDAD_TRAS_NUM = re.compile(
    rf"(?:{_NUM})\s*(?P<u>[A-Za-zΩ°µμ%]{{1,4}})(?![A-Za-z0-9])")


@dataclass(frozen=True)
class Cifra:
    texto: str
    valor: Decimal
    cifras: int
    unidad: str | None = None
    crudo: Decimal | None = None      # el valor tal cual está escrito (sin aplicar el prefijo)


@dataclass(frozen=True)
class Verificacion:
    ok: bool
    numeros_nuevos: tuple = ()
    nombres_nuevos: tuple = ()
    unidades_nuevas: tuple = ()
    comprobadas: int = 0

    @property
    def motivo(self) -> str:
        if self.ok:
            return ""
        partes = []
        if self.numeros_nuevos:
            partes.append("cifras que no están en la traza: " + ", ".join(self.numeros_nuevos[:8]))
        if self.nombres_nuevos:
            partes.append("nombres que no están en la traza: " + ", ".join(self.nombres_nuevos[:8]))
        if self.unidades_nuevas:
            partes.append("unidades que no están en la traza: " + ", ".join(self.unidades_nuevas[:8]))
        return "; ".join(partes)


@dataclass
class Contexto:
    """Lo que el motor dijo: números (con su valor), nombres y unidades."""

    numeros: set = field(default_factory=set)       # Decimal
    nombres: set = field(default_factory=set)
    unidades: set = field(default_factory=set)      # unidades base (sin prefijo)

    def anade_texto(self, texto) -> None:
        if not isinstance(texto, str) or not texto:
            return
        t = texto[:MAX_TEXTO]
        for c in extrae_cifras(t, estructurales=False):
            if not c.valor.is_finite():
                continue          # un literal ilegible no entra en el contexto
            self.numeros.add(c.valor)
            if c.crudo is not None:
                self.numeros.add(c.crudo)
            if c.unidad:
                self.unidades.add(_base(c.unidad))
        for m in _RE_FRAC.finditer(t):
            a, b = Decimal(m.group(1)), Decimal(m.group(2))
            if b != 0:
                with localcontext() as ctx:
                    ctx.prec = 60
                    self.numeros.add(a / b)
        for m in _RE_IDENT.finditer(t):
            self.nombres.add(m.group(0))
        for m in re.finditer(r"[^\W\d][\w]{0,60}", t):      # palabras con acentos y griegas
            self.nombres.add(m.group(0))

    def anade_numero(self, valor, unidad: str | None = None) -> None:
        try:
            d = valor if isinstance(valor, Decimal) else Decimal(str(valor))
        except (InvalidOperation, ValueError):
            return
        if d.is_finite():
            self.numeros.add(d)
        if unidad:
            self.unidades.add(_base(unidad))

    def anade_fraccion(self, fr, unidad: str | None = None) -> None:
        with localcontext() as ctx:
            ctx.prec = 60
            self.numeros.add(Decimal(fr.numerator) / Decimal(fr.denominator))
        if unidad:
            self.unidades.add(_base(unidad))


# -- lectura ------------------------------------------------------------------------------------

def _base(u: str) -> str:
    """Unidad sin prefijo SI: «mA» → «A», «kΩ» → «Ω», «ohm» y «Ω» son la misma."""
    u = u.strip()
    if u in ("ohm", "Ω"):
        return "Ω"
    if u in _UNIDADES:
        return u
    if len(u) > 1 and u[0] in _PREFIJOS and u[1:] in _UNIDADES:
        return "Ω" if u[1:] in ("ohm", "Ω") else u[1:]
    return u


def _factor(u: str) -> int:
    """Exponente decimal del prefijo de ``u`` (0 si no tiene)."""
    u = u.strip()
    if u in _UNIDADES or u in ("ohm", "Ω"):
        return 0
    if len(u) > 1 and u[0] in _PREFIJOS and u[1:] in _UNIDADES + ("ohm",):
        return _PREFIJOS[u[0]]
    return 0


def _es_unidad(u: str) -> bool:
    u = u.strip()
    return u in _UNIDADES or u == "ohm" or (len(u) > 1 and u[0] in _PREFIJOS
                                            and u[1:] in _UNIDADES + ("ohm",))


def _cifras_significativas(mantisa: str) -> int:
    m = mantisa.lstrip("+-−").replace(",", ".")
    digitos = m.replace(".", "").lstrip("0")
    if not digitos:
        return 1
    # un entero se lee **exacto** («10» son 2 cifras, «1200» son 4): los ceros finales cuentan, así
    # «10» no pasa por redondeo de «11». Un valor redondeado se escribe con decimales o con prefijo SI.
    return len(digitos)


def _lee_numero(txt: str):
    """(valor, cifras) o None. Acepta coma decimal, «−», ``×10^n`` y ``e``."""
    t = txt.strip().replace(_MENOS, "-").replace(",", ".")
    m = re.fullmatch(r"([+\-]?(?:\d+(?:\.\d+)?|\.\d+))\s*[×x·*]\s*10\^?\(?([+\-]?\d+)\)?", t)
    try:
        if m:
            mant, exp = m.group(1), int(m.group(2))
            return Decimal(mant).scaleb(exp), _cifras_significativas(mant)
        m = re.fullmatch(r"([+\-]?(?:\d+(?:\.\d+)?|\.\d+))[eE]([+\-]?\d+)", t)
        if m:
            return Decimal(m.group(1)).scaleb(int(m.group(2))), _cifras_significativas(m.group(1))
        return Decimal(t), _cifras_significativas(t)
    except (InvalidOperation, ValueError, OverflowError):
        return None


def _enmascara(texto: str) -> str:
    """Quita lo que no es una cifra: índices, ids de evento, identificadores con dígitos."""
    t = _RE_ESTRUCT.sub(lambda m: " " * len(m.group(0)), texto)
    return _RE_IDENT.sub(lambda m: " " * len(m.group(0)), t)


def extrae_cifras(texto: str, estructurales: bool = True) -> list:
    """Las cifras de ``texto``. Con ``estructurales=True`` (texto generado) se saltan índices e
    identificadores; con ``False`` (contexto) se leen todos los números que haya."""
    base = _RE_IMAGINARIO.sub(" ", texto[:MAX_TEXTO])          # «0.10 + j0.25»: la parte imaginaria también es una cifra
    t = _enmascara(base) if estructurales else base
    out = []
    for m in _RE_NUM.finditer(t):
        lit = m.group(0)
        v = _lee_numero(lit)
        if v is None:
            # un literal numérico que no se puede leer no se salta: falla cerrado (no verificado)
            out.append(Cifra(lit.strip(), Decimal("NaN"), 1, None, None))
            continue
        resto = t[m.end():]
        mu = re.match(r"\s*([A-Za-zΩ°µμ%]{1,4})(?![A-Za-z0-9])", resto)
        unidad = mu.group(1) if mu and _es_unidad(mu.group(1)) else None
        # «/» pegado: parte de una fracción del motor (se lee aparte)
        valor, k = v
        crudo = valor
        if unidad is not None:
            valor = valor.scaleb(_factor(unidad))
        out.append(Cifra(lit.strip(), valor, k, unidad, crudo))
    return out


# -- comparación ---------------------------------------------------------------------------------

def _redondea(c: Decimal, k: int, modo) -> Decimal:
    if c == 0:
        return Decimal(0)
    with localcontext() as ctx:
        ctx.prec = max(k, 1)
        ctx.rounding = modo
        return +c


def _aparece(cifra: Cifra, ctx: Contexto) -> bool:
    # con unidad se compara el valor **en base** (2 mA = 0.002 A; «2 µA» no es «2 mA»); sin unidad,
    # el número tal cual. El contexto guarda las dos lecturas de cada número con unidad.
    return _aparece_valor(cifra.valor, cifra.cifras, ctx)


def _aparece_valor(x: Decimal, cifras: int, ctx: Contexto) -> bool:
    if not x.is_finite():
        return False
    cifra = Cifra("", x, cifras)
    for c in ctx.numeros:
        if c == x:
            return True
        if c == 0 or x == 0:
            continue
        if (c > 0) != (x > 0):
            continue
        # el contexto puede traer ya el prefijo (0.002522 A) o no (2.522 mA): se comparan en base
        for modo in (ROUND_HALF_EVEN, ROUND_HALF_UP):
            # (igual a ``cifras`` cifras implica el mismo orden de magnitud: sin guarda aparte)
            if _redondea(c, cifra.cifras, modo) == _redondea(x, cifra.cifras, modo):
                return True
    return False


def verifica(texto: str, contexto: Contexto) -> Verificacion:
    """¿Cada cifra, cada nombre de componente y cada unidad del texto está en el contexto?"""
    if not isinstance(texto, str):
        return Verificacion(False, ("(no es texto)",))
    if len(texto) > MAX_TEXTO:
        return Verificacion(False, ("(texto demasiado largo)",))
    nuevas, n = [], 0
    for c in extrae_cifras(texto):
        n += 1
        if not _aparece(c, contexto):
            nuevas.append(c.texto + (f" {c.unidad}" if c.unidad else ""))
    nombres = []
    for m in _RE_COMPONENTE.finditer(_RE_ESTRUCT.sub(" ", texto)):
        nombre = m.group(0)
        if nombre not in contexto.nombres and nombre not in nombres:
            nombres.append(nombre)
    unidades = []
    for m in _RE_UNIDAD_TRAS_NUM.finditer(_enmascara(texto)):
        u = m.group("u")
        if not _es_unidad(u):
            continue
        b = _base(u)
        if b not in contexto.unidades and b not in unidades and b not in ("%",):
            unidades.append(b)
    ok = not nuevas and not nombres and not unidades
    return Verificacion(ok, tuple(nuevas), tuple(nombres), tuple(unidades), n)
