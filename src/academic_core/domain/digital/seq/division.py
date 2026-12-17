# SPDX-License-Identifier: MIT
"""DL-14 parte D: **división de frecuencia** y **cronogramas** de contadores síncronos
(§22.3-D).

- :func:`recorrido`: lo que hace un contador síncrono **dado** por sus ecuaciones de
  excitación (el circuito de un enunciado, sin entradas) desde un código inicial: los
  códigos que recorre, el ciclo en que entra, si cuenta hacia arriba, hacia abajo u otra
  cosa, y el cronograma de cada bit.
- :func:`cronograma`: valor de cada bit (y de cada salida de Moore) tras cada flanco para un
  contador diseñado con ``contadores.disenar_contador``.
- :func:`division`: periodo (en ciclos de reloj), número de ciclos a 1 y ciclo de trabajo de
  una señal **periódica** dada por sus valores en un ciclo de estados; :func:`division_bits`
  lo hace con cada bit de un recorrido.
- :func:`frecuencias`: frecuencias a la salida de una **cadena** de divisores (cada caja
  MOD-N divide por N la frecuencia que le llega).
- :func:`disenar_divisor`: divisor por N con un número dado de ciclos a 1 (codificación
  binaria, Johnson o en anillo) diseñado como contador con una salida de Moore; la división
  y el ciclo de trabajo se **miden** después simulando el circuito sintetizado.
- :func:`modulo_por_decodificacion`: contador (una o varias etapas en cascada, binarias o
  BCD) que vuelve a un código de carga cuando un decodificador de los bits a 1 del código
  ``decodifica`` se activa, con borrado **asíncrono** (el código decodificado aparece solo
  un instante: transitorio) o **síncrono** (se carga en el flanco siguiente: el código
  decodificado dura un ciclo entero).

Modelo: un flanco por ciclo, biestables ideales (la característica de
``seq.biestables``); el borrado asíncrono se trata como instantáneo frente al periodo. Los
retardos del rizado están en ``seq.rizado``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.domain.digital.boolean.expr import BoolExpr, evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import contadores as K
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

TEXTOS = {
    "div.e.ciclos": "el número de ciclos tiene que ser un entero entre 0 y {n}",
    "div.e.inicial": "el código inicial tiene que tener {n} bits",
    "div.e.valores": "hacen falta valores 0/1 de al menos un ciclo",
    "div.e.frecuencia": "«{x}» no es una frecuencia (número con unidad Hz, kHz, MHz o GHz)",
    "div.e.divisor": "cada divisor tiene que ser un entero ≥ 1",
    "div.e.n": "el divisor tiene que ser un entero entre 2 y {n}",
    "div.e.altos": "los ciclos a 1 tienen que estar entre 1 y N − 1",
    "div.e.ciclo_trabajo": "con N = {n} el ciclo de trabajo {d} no da un número entero de ciclos a 1",
    "div.e.codificacion": "codificación «{x}»: {lista}",
    "div.e.johnson": "un contador Johnson divide por un número par y da un 50 % exacto",
    "div.e.bits": "con la codificación {c} harían falta {k} biestables (como mucho {m})",
    "div.e.salida": "el nombre de la salida choca con un bit",
    "div.e.etapas": "las etapas son módulos 2^k (binarias) o 10 (BCD), entre 1 y 4 etapas",
    "div.e.decodifica": "el código decodificado tiene que estar entre 1 y {n}",
    "div.e.carga": "el código de carga tiene que estar entre 0 y {n}",
    "div.e.borrado": "borrado «{x}»: asincrono o sincrono",
    "div.e.no_vuelve": "desde el código de carga el contador no vuelve a él en {n} ciclos",
    "div.e.prohibida": "un biestable recibe una combinación prohibida en el código {x}",
    "div.e.ecuaciones_entradas": "las ecuaciones solo pueden usar los bits del contador",
    "div.s.asc": "hacia arriba",
    "div.s.desc": "hacia abajo",
    "div.s.otra": "otra secuencia",
}
registrar(TEXTOS)

MAX_CICLOS = 4096
MAX_DIVISOR = 256
CODIFICACIONES = ("binario", "johnson", "anillo")
_PREFIJOS = {"": 1, "k": 1000, "M": 10**6, "G": 10**9}


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_DIVIDER: {msg}"), msg)


def _entero(x, lo: int, hi: int, clave: str, **kw) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi:
        raise _bad(_m(clave, **kw))
    return x


# -- recorrido de un contador dado -----------------------------------------------------------

@dataclass(frozen=True)
class Recorrido:
    """Códigos tras cada flanco desde ``inicial`` (``estados[0]`` es el inicial), el ciclo
    en que entra (``ciclo``, en orden desde su primer código) y ``sentido``: ``"asc"`` si en
    el ciclo cada paso suma 1 (módulo 2^n), ``"desc"`` si resta 1, ``None`` si no."""

    bits: tuple[str, ...]
    estados: tuple[str, ...]
    ciclo: tuple[str, ...]
    sentido: str | None

    @property
    def modulo(self) -> int:
        return len(self.ciclo)

    @property
    def cronograma(self) -> tuple[tuple[str, tuple[int, ...]], ...]:
        """(bit, valores tras cada flanco), el de más peso primero."""
        return tuple((b, tuple(int(c[i]) for c in self.estados)) for i, b in enumerate(self.bits))


def _sentido(ciclo: Sequence[str]) -> str | None:
    """``"asc"`` si el ciclo, empezando por su menor código, es v, v+1, …, v+L−1 (cuenta
    hacia arriba, completa o truncada); ``"desc"`` si, empezando por el mayor, es v, v−1, …;
    ``None`` si no (con L = 2 se toma ``"asc"``)."""
    if len(ciclo) < 2:
        return None
    vals = [int(c, 2) for c in ciclo]
    i = vals.index(min(vals))
    rot = vals[i:] + vals[:i]
    if rot == list(range(rot[0], rot[0] + len(rot))):
        return "asc"
    i = vals.index(max(vals))
    rot = vals[i:] + vals[:i]
    if rot == list(range(rot[0], rot[0] - len(rot), -1)):
        return "desc"
    return None


def _limpio(d: Decimal) -> Decimal:
    """Sin ceros de más ni exponente: 1500.0 → 1500, 12.50 → 12.5."""
    d = d.normalize()
    return d.quantize(Decimal(1)) if d.as_tuple().exponent > 0 else d


def recorrido(biestable, ecuaciones: Mapping[str, object], nombres_bits: Sequence[str],
              inicial: str, ciclos: int | None = None) -> Recorrido:
    """Contador síncrono sin entradas dado por ``ecuaciones`` (función de excitación →
    expresión sobre los bits; nombres de ``contadores.funciones_excitacion``). Simula desde
    ``inicial`` hasta repetir un código (o ``ciclos`` flancos si se da)."""
    nb = K._bits(nombres_bits, len(tuple(nombres_bits)))
    tipos = K._tipos(biestable, len(nb))
    funcs = K._funciones(tipos, nb)
    if set(ecuaciones) != {f for f, _, _ in funcs}:
        raise _bad(_m("cnt.e.funciones", lista=", ".join(f for f, _, _ in funcs)))
    exprs = {}
    for f, _, _ in funcs:
        ex = ecuaciones[f]
        if not isinstance(ex, BoolExpr):
            try:
                ex = parse_expr(str(ex))
            except ValidationError as err:
                raise _bad(_m("cnt.e.ecuacion", f=f, msg=str(err))) from err
        if set(variables(ex)) - set(nb):
            raise _bad(_m("div.e.ecuaciones_entradas"))
        exprs[f] = ex
    ini = str(inicial).replace(" ", "")
    if len(ini) != len(nb) or set(ini) - {"0", "1"}:
        raise _bad(_m("div.e.inicial", n=len(nb)))
    if ciclos is not None:
        _entero(ciclos, 0, MAX_CICLOS, "div.e.ciclos", n=MAX_CICLOS)
    regs = [(b, tipos[i], {p: exprs[f] for f, p, kk in funcs if kk == i}) for i, b in enumerate(nb)]
    circ = C.crear((), regs, {})
    k = len(nb)
    estados = [ini]
    vistos = {ini}
    tope = ciclos if ciclos is not None else (1 << k) + 1
    for _ in range(tope):
        try:
            sig = format(C.paso(circ, int(estados[-1], 2), 0)[0], f"0{k}b")
        except DomainError:
            raise _bad(_m("div.e.prohibida", x=estados[-1])) from None
        estados.append(sig)
        if ciclos is None and sig in vistos:
            break
        vistos.add(sig)
    # el ciclo: a partir de la primera repetición
    cic: tuple[str, ...] = ()
    pos: dict = {}
    for i, c in enumerate(estados):
        if c in pos:
            cic = tuple(estados[pos[c]:i])
            break
        pos[c] = i
    return Recorrido(nb, tuple(estados), cic, _sentido(cic) if cic else None)


# -- cronograma de un diseño -----------------------------------------------------------------

@dataclass(frozen=True)
class Cronograma:
    """Valores tras cada flanco (índice 0: antes del primero) de cada bit y salida."""

    estados: tuple[str, ...]
    senales: tuple[tuple[str, tuple[int, ...]], ...]

    def senal(self, nombre: str) -> tuple[int, ...]:
        return dict(self.senales)[nombre]


def cronograma(d: K.DisenoContador, ciclos: int, inicio: str | None = None,
               entradas: Sequence[int] | None = None) -> Cronograma:
    """Cronograma de ``ciclos`` flancos de un contador diseñado, desde ``inicio`` (por
    defecto el primer código de la secuencia), con la combinación de entradas de cada
    flanco (``entradas``; sin entradas, se omite). Incluye las salidas de Moore."""
    _entero(ciclos, 0, MAX_CICLOS, "div.e.ciclos", n=MAX_CICLOS)
    e = d.especificacion
    k = e.bits
    c = inicio if inicio is not None else e.codigos[0]
    c = str(c).replace(" ", "")
    if len(c) != k or set(c) - {"0", "1"}:
        raise _bad(_m("div.e.inicial", n=k))
    combs = list(entradas) if entradas is not None else [0] * ciclos
    if len(combs) < ciclos:
        combs += [combs[-1] if combs else 0] * (ciclos - len(combs))
    estados = [c]
    for i in range(ciclos):
        n = d.analisis.transiciones.get((estados[-1], combs[i]))
        if n is None:
            raise _bad(_m("div.e.prohibida", x=estados[-1]))
        estados.append(n)
    nb = d.sintesis.bits
    sen = [(b, tuple(int(x[i]) for x in estados)) for i, b in enumerate(nb)]
    for nombre, ex in d.sintesis.salidas.items():
        sen.append((nombre, tuple(evaluate(ex, {b: int(x[i]) for i, b in enumerate(nb)})
                                  for x in estados)))
    return Cronograma(tuple(estados), tuple(sen))


# -- división ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Division:
    """Señal periódica: ``periodo`` en ciclos de reloj (la razón de división), ``altos``
    ciclos a 1 por periodo y ``ciclo_trabajo`` = altos / periodo (exacto)."""

    periodo: int
    altos: int

    @property
    def ciclo_trabajo(self) -> Fraction:
        return Fraction(self.altos, self.periodo)

    @property
    def constante(self) -> bool:
        return self.altos in (0, self.periodo)


def division(valores_ciclo: Sequence[int]) -> Division:
    """``valores_ciclo``: la señal en **un** ciclo de estados del circuito (L valores, que
    se repiten). El periodo es el menor p que divide a L con el que la señal se repite."""
    v = [int(x) for x in valores_ciclo]
    if not v or set(v) - {0, 1}:
        raise _bad(_m("div.e.valores"))
    n = len(v)
    for p in range(1, n + 1):
        if n % p == 0 and all(v[i] == v[i % p] for i in range(n)):
            return Division(p, sum(v[:p]))
    raise AssertionError("inalcanzable")   # pragma: no cover


def division_bits(r: Recorrido) -> dict:
    """Bit → :class:`Division` sobre el ciclo del recorrido."""
    return {b: division([int(c[i]) for c in r.ciclo]) for i, b in enumerate(r.bits)}


def frecuencia(x) -> Decimal:
    """«1.5 kHz», «25kHz», «60 Hz», un número (Hz) → Decimal en Hz (exacto)."""
    if isinstance(x, bool):
        raise _bad(_m("div.e.frecuencia", x=_campo(x, repr)))
    if isinstance(x, (int, Decimal)):
        return Decimal(x)
    s = str(x).strip().replace(" ", "").replace(",", ".")
    s = s.removesuffix("Hz")
    pref = 1
    if s and s[-1] in _PREFIJOS and s[-1] != "":
        pref = _PREFIJOS[s[-1]]
        s = s[:-1]
    try:
        v = Decimal(s)
    except (InvalidOperation, ValueError):
        raise _bad(_m("div.e.frecuencia", x=_campo(x))) from None
    if not v.is_finite() or v <= 0:
        raise _bad(_m("div.e.frecuencia", x=_campo(x)))
    return _limpio(v * pref)


def frecuencias(f_entrada, divisores: Sequence[int]) -> tuple[Decimal, ...]:
    """Frecuencia a la salida de cada divisor de una cadena (en Hz, exacta)."""
    f = frecuencia(f_entrada)
    out = []
    for n in divisores:
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise _bad(_m("div.e.divisor"))
        f = f / n
        out.append(_limpio(f))
    return tuple(out)


# -- diseño de un divisor --------------------------------------------------------------------

@dataclass(frozen=True)
class Divisor:
    n: int
    codificacion: str
    salida: str
    diseno: K.DisenoContador
    medida: Division          # medida simulando el circuito sintetizado

    @property
    def cumple(self) -> bool:
        return self.medida.periodo == self.n and self.diseno.cumple


def _secuencia(n: int, codificacion: str) -> list[str]:
    if codificacion == "binario":
        k = max(1, (n - 1).bit_length())
        return [format(i, f"0{k}b") for i in range(n)]
    if codificacion == "johnson":
        k = n // 2
        out, c = [], "0" * k
        for _ in range(n):
            out.append(c)
            c = c[1:] + ("1" if c[0] == "0" else "0")
        return out
    return ["0" * (n - 1 - i) + "1" + "0" * i for i in range(n)]


def disenar_divisor(n: int, altos: int | None = None, ciclo_trabajo=None, biestable="D",
                    codificacion: str = "binario", no_usados: str = "indiferente",
                    salida: str = "Y") -> Divisor:
    """Divisor por ``n``: contador de ``n`` códigos y una salida de Moore a 1 en los
    ``altos`` primeros (por defecto ⌊n/2⌋; o ``ciclo_trabajo`` como fracción, que tiene que
    dar un entero). Johnson: n par, n/2 biestables y 50 % exacto. Anillo: n biestables."""
    _entero(n, 2, MAX_DIVISOR, "div.e.n", n=MAX_DIVISOR)
    if codificacion not in CODIFICACIONES:
        raise _bad(_m("div.e.codificacion", x=_campo(codificacion), lista=", ".join(CODIFICACIONES)))
    if ciclo_trabajo is not None:
        try:
            dc = Fraction(str(ciclo_trabajo).replace(" ", "").replace("%", "")) / (
                100 if "%" in str(ciclo_trabajo) else 1)
        except (ValueError, ZeroDivisionError):
            raise _bad(_m("div.e.ciclo_trabajo", n=n, d=_campo(ciclo_trabajo))) from None
        h = dc * n
        if h.denominator != 1:
            raise _bad(_m("div.e.ciclo_trabajo", n=n, d=_campo(ciclo_trabajo)))
        altos = int(h)
    if altos is None:
        altos = n // 2
    _entero(altos, 1, n - 1, "div.e.altos")
    if codificacion == "johnson" and (n % 2 or altos != n // 2):
        raise _bad(_m("div.e.johnson"))
    sec = _secuencia(n, codificacion)
    if len(sec[0]) > K.MAX_BITS:
        raise _bad(_m("div.e.bits", c=codificacion, k=len(sec[0]), m=K.MAX_BITS))
    nombre = K._nombre_entrada(salida)
    d = K.disenar_contador(sec, biestable, no_usados=no_usados, salidas={nombre: sec[:altos]})
    if nombre in d.sintesis.bits:
        raise _bad(_m("div.e.salida"))
    cr = cronograma(d, n)
    medida = division(cr.senal(nombre)[:n])
    return Divisor(n, codificacion, nombre, d, medida)


# -- módulo por decodificación (borrado asíncrono o síncrono) -------------------------------

@dataclass(frozen=True)
class ModuloDecodificado:
    """Recorrido desde el código de carga: ``secuencia`` (enteros que duran un ciclo),
    ``transitorios`` (los que aparecen solo un instante, con borrado asíncrono),
    ``modulo`` = len(secuencia) y ``activa_en``: el primer código en que el decodificador
    de los bits a 1 se activa (puede no ser ``decodifica`` si se decodifican solo los unos)."""

    etapas: tuple[int, ...]
    borrado: str
    secuencia: tuple[int, ...]
    transitorios: tuple[int, ...]
    activa_en: int

    @property
    def modulo(self) -> int:
        return len(self.secuencia)


def _bits_etapas(etapas: Sequence[int]) -> list[int]:
    out = []
    for m in etapas:
        if m == 10:
            out.append(4)
        elif isinstance(m, int) and not isinstance(m, bool) and m >= 2 and m & (m - 1) == 0 and m <= 256:
            out.append(m.bit_length() - 1)
        else:
            raise _bad(_m("div.e.etapas"))
    return out


def _codigo(v: int, etapas: Sequence[int], anchos: Sequence[int]) -> str:
    """Valor → bits de las etapas (la de más peso primero; la primera etapa de la lista es
    la de menos peso, la que recibe el reloj)."""
    partes = []
    for m, w in zip(etapas, anchos, strict=True):
        partes.append(format(v % m, f"0{w}b"))
        v //= m
    return "".join(reversed(partes))


def modulo_por_decodificacion(decodifica: int, etapas: Sequence[int] = (16,), carga: int = 0,
                              borrado: str = "asincrono") -> ModuloDecodificado:
    """Contador de ``etapas`` en cascada (la primera recibe el reloj; 10 = década BCD, 2^k =
    binaria de k bits) con un decodificador (AND/NAND) de los bits que valen 1 en
    ``decodifica`` que carga ``carga``: con ``"asincrono"`` en cuanto se activa (el código
    dura solo un instante) y con ``"sincrono"`` en el flanco siguiente."""
    if not etapas or len(etapas) > 4:
        raise _bad(_m("div.e.etapas"))
    anchos = _bits_etapas(etapas)
    total = 1
    for m in etapas:
        total *= m
    _entero(decodifica, 1, total - 1, "div.e.decodifica", n=total - 1)
    _entero(carga, 0, total - 1, "div.e.carga", n=total - 1)
    if borrado not in ("asincrono", "sincrono"):
        raise _bad(_m("div.e.borrado", x=_campo(borrado)))
    cod_dec = _codigo(decodifica, etapas, anchos)
    unos = [i for i, ch in enumerate(cod_dec) if ch == "1"]

    def activa(v: int) -> bool:
        c = _codigo(v, etapas, anchos)
        return all(c[i] == "1" for i in unos)

    if borrado == "asincrono" and activa(carga):
        raise _bad(_m("cnt.e.constante_asincrona", x=_codigo(carga, etapas, anchos)))
    sec, trans = [carga], []
    activa_en = None
    for _ in range(total + 1):
        v = sec[-1]
        if borrado == "sincrono" and activa(v):
            activa_en = v if activa_en is None else activa_en
            nxt = carga
        else:
            nxt = (v + 1) % total
            if borrado == "asincrono" and activa(nxt):
                activa_en = nxt if activa_en is None else activa_en
                trans.append(nxt)
                nxt = carga
        if nxt == carga:
            return ModuloDecodificado(tuple(etapas), borrado, tuple(sec), tuple(sorted(set(trans))),
                                      activa_en if activa_en is not None else -1)
        sec.append(nxt)
    raise _bad(_m("div.e.no_vuelve", n=total + 1))


def sentido_texto(s: str | None) -> str:
    return _m({"asc": "div.s.asc", "desc": "div.s.desc"}.get(s or "", "div.s.otra"))


__all__ = [
    "CODIFICACIONES",
    "MAX_CICLOS",
    "MAX_DIVISOR",
    "Cronograma",
    "Division",
    "Divisor",
    "ModuloDecodificado",
    "Recorrido",
    "cronograma",
    "disenar_divisor",
    "division",
    "division_bits",
    "frecuencia",
    "frecuencias",
    "modulo_por_decodificacion",
    "recorrido",
    "sentido_texto",
]
