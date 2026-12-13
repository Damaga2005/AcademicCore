# SPDX-License-Identifier: MIT
"""DL-14 parte D: contadores síncronos con **secuencia arbitraria** (§22.3-D).

- :func:`fsm_secuencia`: la FSM (Moore, sin entradas) que recorre los códigos dados en
  orden y vuelve al primero; cada estado se llama como su código.
- :func:`disenar_contador`: síntesis con D, T, JK o SR (``seq.sintesis.sintetizar`` con la
  asignación «estado = su código») y análisis de los **códigos no usados** del circuito
  resultante: a dónde va cada uno con las ecuaciones minimizadas, el camino hasta el
  primer código usado y si el contador **arranca solo** (*self-starting* /
  *self-correcting*: desde cualquier código no usado llega a la secuencia).

Modelo y supuestos:

- Contador síncrono sin entradas: un único flanco de reloj por paso, biestables ideales
  (la característica de ``seq.biestables``), sin entradas asíncronas de borrado.
- Con ``no_usados="indiferente"`` (lo habitual en los ejercicios) los códigos no usados son
  indiferencias de la minimización; su siguiente código es **el que resulte** de las
  ecuaciones elegidas, de modo que depende de la cubierta mínima elegida cuando hay varias
  (criterio ``literales`` de Quine-McCluskey). Con ``no_usados="inicial"`` se fuerzan al
  primer código de la secuencia.
- El análisis de los no usados evalúa las ecuaciones con la característica del biestable
  (``seq.circuito.paso``); un SR con S = R = 1 en un código no usado se informa como
  combinación prohibida (siguiente ``None``) y el contador **no** se da por autoarrancable.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import BoolExpr, Var, variables, walk
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq.fsm import FSM, desde_tabla
from academic_core.domain.entities import DomainError
from academic_core.errors import ValidationError

#: textos (DL-14 corte 2)
TEXTOS = {
    "cnt.e.corta": "la secuencia tiene que tener al menos 2 códigos",
    "cnt.e.larga": "como mucho {n} códigos",
    "cnt.e.codigo": "«{x}» no es un código binario",
    "cnt.e.ancho": "todos los códigos tienen que tener {n} bits (entre 1 y {k})",
    "cnt.e.repetido": "el código {x} está repetido: un contador sin entradas no puede pasar dos veces por el mismo código",
    "cnt.e.no_usados": "no_usados {x} no es válido: {lista}",
    "cnt.e.bits_autoarranque": "el modo autoarranque admite como mucho {n} bits",
    "cnt.e.nombres": "hacen falta {n} nombres de bit distintos",
    "cnt.e.funciones": "hacen falta exactamente las funciones {lista}",
    "cnt.e.ecuacion": "la ecuación de {f}: {msg}",
    "cnt.e.raras": "la ecuación de {f} usa nombres que no son bits del contador: {lista}",
}
registrar(TEXTOS)

MAX_BITS = 8
#: el modo «autoarranque» sintetiza hasta (no usados × usados) veces por paso
MAX_BITS_AUTOARRANQUE = 5


def _bad(msg) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_COUNTER: {msg}"), msg)


def _codigos(secuencia, bits: int | None) -> tuple[str, ...]:
    if isinstance(secuencia, str):
        secuencia = secuencia.replace(",", " ").split()
    sec = list(secuencia)
    if len(sec) < 2:
        raise _bad(_m("cnt.e.corta"))
    if len(sec) > 1 << MAX_BITS:
        raise _bad(_m("cnt.e.larga", n=1 << MAX_BITS))
    out = []
    for x in sec:
        if isinstance(x, bool):
            raise _bad(_m("cnt.e.codigo", x=_campo(x, repr)))
        if isinstance(x, int):
            if x < 0:
                raise _bad(_m("cnt.e.codigo", x=_campo(x, repr)))
            n = bits if bits is not None else max(1, max(
                v.bit_length() for v in sec if isinstance(v, int) and not isinstance(v, bool)))
            if x >= 1 << n:
                raise _bad(_m("cnt.e.ancho", n=n, k=MAX_BITS))
            out.append(format(x, f"0{n}b"))
        else:
            s = str(x).replace(" ", "")
            if not s or set(s) - {"0", "1"}:
                raise _bad(_m("cnt.e.codigo", x=_campo(str(x))))
            out.append(s)
    n = len(out[0])
    if any(len(c) != n for c in out) or not 1 <= n <= MAX_BITS or (bits is not None and n != bits):
        raise _bad(_m("cnt.e.ancho", n=bits if bits is not None else n, k=MAX_BITS))
    vistos = set()
    for c in out:
        if c in vistos:
            raise _bad(_m("cnt.e.repetido", x=c))
        vistos.add(c)
    return tuple(out)


def fsm_secuencia(secuencia, bits: int | None = None) -> FSM:
    """FSM de Moore sin entradas ni salidas que recorre ``secuencia`` (códigos «001» o
    enteros con ``bits``) y vuelve al primero. Estados = códigos; inicial = el primero."""
    cod = _codigos(secuencia, bits)
    sig = {c: [cod[(i + 1) % len(cod)]] for i, c in enumerate(cod)}
    return desde_tabla("moore", [], [], list(cod), cod[0], sig, {c: "" for c in cod})


@dataclass(frozen=True)
class CodigoNoUsado:
    """Un código fuera de la secuencia: su siguiente (``None`` si el biestable recibe una
    combinación prohibida), el camino desde él (él incluido) hasta el primer código usado
    o hasta repetir uno, y el código usado al que entra (``None`` si no entra nunca)."""

    codigo: str
    siguiente: str | None
    camino: tuple[str, ...]
    entra_en: str | None


@dataclass(frozen=True)
class AnalisisContador:
    """Lo que hace un circuito contador en **todos** sus códigos."""

    secuencia: tuple[str, ...]
    siguiente: dict              # código → código siguiente (todos los 2^n; None si prohibido)
    no_usados: tuple[CodigoNoUsado, ...]
    #: ciclos formados solo por códigos no usados (el contador se queda en ellos)
    ciclos_ilegales: tuple[tuple[str, ...], ...]
    #: códigos de la secuencia cuyo siguiente no es el esperado: (código, esperado, obtenido)
    discrepancias: tuple[tuple[str, str, str | None], ...]

    @property
    def cumple(self) -> bool:
        """Recorre la secuencia dada."""
        return not self.discrepancias

    @property
    def autoarranque(self) -> bool:
        """Desde todo código no usado se llega a la secuencia (y nunca hay combinación
        prohibida por el camino)."""
        return all(u.entra_en is not None for u in self.no_usados)


@dataclass(frozen=True)
class DisenoContador:
    sintesis: S.SintesisFSM
    analisis: AnalisisContador

    @property
    def secuencia(self) -> tuple[str, ...]:
        return self.analisis.secuencia

    @property
    def ecuaciones(self) -> dict:
        return self.sintesis.ecuaciones

    @property
    def siguiente(self) -> dict:
        return self.analisis.siguiente

    @property
    def no_usados(self) -> tuple[CodigoNoUsado, ...]:
        return self.analisis.no_usados

    @property
    def ciclos_ilegales(self) -> tuple[tuple[str, ...], ...]:
        return self.analisis.ciclos_ilegales

    @property
    def autoarranque(self) -> bool:
        return self.analisis.autoarranque


def _analisis(cod: tuple[str, ...], circ: C.CircuitoSecuencial) -> AnalisisContador:
    n = len(cod[0])
    sig: dict[str, str | None] = {}
    for x in range(1 << n):
        try:
            sig[format(x, f"0{n}b")] = format(C.paso(circ, x, 0)[0], f"0{n}b")
        except DomainError:
            sig[format(x, f"0{n}b")] = None
    usados = set(cod)
    mal = tuple((c, cod[(i + 1) % len(cod)], sig[c]) for i, c in enumerate(cod)
                if sig[c] != cod[(i + 1) % len(cod)])
    out = []
    for x in range(1 << n):
        c = format(x, f"0{n}b")
        if c in usados:
            continue
        camino, y = [c], sig[c]
        while y is not None and y not in usados and y not in camino:
            camino.append(y)
            y = sig[y]
        entra = y if y in usados else None
        if y is not None:
            camino.append(y)       # el usado al que entra o el repetido que cierra el ciclo
        out.append(CodigoNoUsado(c, sig[c], tuple(camino), entra))
    ciclos = []
    vistos: set[str] = set()
    for u in out:
        if u.entra_en is not None or u.camino[-1] not in u.camino[:-1]:
            continue
        i = u.camino.index(u.camino[-1])
        ciclo = u.camino[i:-1]
        k = min(range(len(ciclo)), key=lambda j: ciclo[j])
        ciclo = ciclo[k:] + ciclo[:k]
        if ciclo[0] not in vistos:
            vistos.update(ciclo)
            ciclos.append(tuple(ciclo))
    return AnalisisContador(cod, sig, tuple(out), tuple(sorted(ciclos)), mal)


def _bits(nombres_bits, n: int) -> tuple[str, ...]:
    return tuple(nombres_bits) if nombres_bits is not None else tuple(f"Q{n - 1 - i}" for i in range(n))


def _literales(s: S.SintesisFSM) -> int:
    return sum(1 for e in s.ecuaciones.values() for x in walk(e) if isinstance(x, Var))


def _sintesis_con_fijos(cod, fijos: dict, biestable, nombres_bits, criterio) -> S.SintesisFSM:
    """Síntesis con los códigos no usados de ``fijos`` (código → siguiente) especificados y
    el resto indiferentes."""
    sig = {c: [cod[(i + 1) % len(cod)]] for i, c in enumerate(cod)}
    sig.update({x: [y] for x, y in fijos.items()})
    estados = [*cod, *sorted(fijos)]
    m = desde_tabla("moore", [], [], estados, cod[0], sig, {c: "" for c in estados})
    return S.sintetizar(m, codificacion={c: c for c in estados}, biestable=biestable,
                        no_usados="indiferente", nombres_bits=nombres_bits, criterio=criterio)


def disenar_contador(secuencia, biestable: str = "D", nombres_bits: Sequence[str] | None = None,
                     no_usados: str = "indiferente", bits: int | None = None,
                     criterio: str = "literales") -> DisenoContador:
    """Contador síncrono que recorre ``secuencia`` con biestables ``biestable``. Los bits
    se llaman ``nombres_bits`` (el de más peso primero; por defecto Q{n-1} … Q0) y las
    funciones de excitación como en ``seq.sintesis`` (``D_A``, ``J_A``, … o ``D2``, …).

    ``no_usados``: ``"indiferente"`` (los no usados como indiferencias), ``"inicial"``
    (todos al primer código) o ``"autoarranque"``: parte de las indiferencias y, mientras
    quede algún ciclo de códigos no usados o alguna combinación prohibida, fija el siguiente
    de **un** código no usado a un código usado, eligiendo el par que da menos literales en
    total (voraz: el resultado arranca solo, pero no se garantiza que sea el más barato de
    todos los que arrancan solos). Solo hasta :data:`MAX_BITS_AUTOARRANQUE` bits."""
    if no_usados not in (*S.NO_USADOS, "autoarranque"):
        raise _bad(_m("cnt.e.no_usados", x=_campo(no_usados, repr),
                      lista=", ".join((*S.NO_USADOS, "autoarranque"))))
    m = fsm_secuencia(secuencia, bits)
    cod = tuple(m.estados)
    if no_usados != "autoarranque":
        s = S.sintetizar(m, codificacion={c: c for c in cod}, biestable=biestable,
                         no_usados=no_usados, nombres_bits=nombres_bits, criterio=criterio)
        return DisenoContador(s, _analisis(cod, S.a_circuito(s)))
    if len(cod[0]) > MAX_BITS_AUTOARRANQUE:
        raise _bad(_m("cnt.e.bits_autoarranque", n=MAX_BITS_AUTOARRANQUE))
    fijos: dict[str, str] = {}
    s = _sintesis_con_fijos(cod, fijos, biestable, nombres_bits, criterio)
    a = _analisis(cod, S.a_circuito(s))
    while not a.autoarranque:
        # candidatos: los no usados que no llegan a la secuencia y aún no están fijados
        libres = [u.codigo for u in a.no_usados if u.entra_en is None and u.codigo not in fijos]
        mejor = None
        for x in libres:
            for y in cod:
                s2 = _sintesis_con_fijos(cod, {**fijos, x: y}, biestable, nombres_bits, criterio)
                a2 = _analisis(cod, S.a_circuito(s2))
                clave = (sum(u.entra_en is None for u in a2.no_usados), _literales(s2), x, y)
                if mejor is None or clave < mejor[0]:
                    mejor = (clave, x, y, s2, a2)
        _, x, y, s, a = mejor
        fijos[x] = y
    return DisenoContador(s, a)


def funciones_excitacion(biestable: str, nombres_bits: Sequence[str]) -> tuple[str, ...]:
    """Nombres de las funciones de excitación (``D_A``, ``J2``, ``K2``, …) en orden."""
    return tuple(f for f, _, _ in S._funciones_biestable(B.tipo_valido(biestable),
                                                         tuple(nombres_bits)))


def analizar_contador(secuencia, biestable: str, ecuaciones: Mapping[str, object],
                      nombres_bits: Sequence[str] | None = None,
                      bits: int | None = None) -> AnalisisContador:
    """Análisis de un contador **dado** (el circuito de un enunciado): ``ecuaciones`` da la
    expresión de cada función de excitación (nombres de :func:`funciones_excitacion`) sobre
    los bits. Dice si recorre ``secuencia`` y qué hace en cada código no usado."""
    cod = _codigos(secuencia, bits)
    tipo = B.tipo_valido(biestable)
    nb = _bits(nombres_bits, len(cod[0]))
    if len(nb) != len(cod[0]) or len(set(nb)) != len(nb):
        raise _bad(_m("cnt.e.nombres", n=len(cod[0])))
    funcs = S._funciones_biestable(tipo, nb)
    esperadas = {f for f, _, _ in funcs}
    if set(ecuaciones) != esperadas:
        raise _bad(_m("cnt.e.funciones", lista=", ".join(f for f, _, _ in funcs)))
    exprs = {}
    for f, _, _ in funcs:
        e = ecuaciones[f]
        if not isinstance(e, BoolExpr):
            try:
                e = parse_expr(str(e))
            except ValidationError as err:
                raise _bad(_m("cnt.e.ecuacion", f=f, msg=str(err))) from err
        raras = sorted(set(variables(e)) - set(nb))
        if raras:
            raise _bad(_m("cnt.e.raras", f=f, lista=", ".join(raras)))
        exprs[f] = e
    regs = []
    for bi, b in enumerate(nb):
        regs.append((b, tipo, {p: exprs[f] for f, p, k in funcs if k == bi}))
    return _analisis(cod, C.crear([], regs, {}))


__all__ = [
    "MAX_BITS",
    "MAX_BITS_AUTOARRANQUE",
    "AnalisisContador",
    "CodigoNoUsado",
    "DisenoContador",
    "analizar_contador",
    "disenar_contador",
    "fsm_secuencia",
    "funciones_excitacion",
]
