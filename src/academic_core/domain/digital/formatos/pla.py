# SPDX-License-Identifier: MIT
"""PLA de Espresso (espresso(5), versión 2.3), solo funciones binarias.

Lectura: ``.i``, ``.o`` (obligatorias), ``.ilb``, ``.ob``, ``.type`` (``f``, ``fd`` —por
defecto—, ``r``, ``fr``, ``dr``, ``fdr``), ``.phase`` (solo afecta a la minimización: se
lee y se guarda), ``.p`` (se ignora, como en Espresso), ``.e``/``.end``, comentarios ``#``.
Los cubos: plano de entrada con ``0 1 -`` (``2`` = ``-``) y plano de salida con
``0 1 - ~`` (``4`` = ``1``, ``2`` = ``-``, ``3`` = ``~``). Significado del plano de salida
(espresso(5), «Symbols in the PLA matrix»):

========  =========  ==========  ============
tipo      ``1``      ``0``       ``-``
========  =========  ==========  ============
f         ON         nada        nada
fd        ON         nada        DC
fr        ON         OFF         nada
fdr       ON         OFF         DC
r         nada (*)   OFF         nada
dr        nada (*)   OFF         DC
========  =========  ==========  ============

(*) ``r`` y ``dr`` dan el OFF-set (y el DC-set): el ON-set es el complemento. ``~`` no
significa nada en ningún tipo. Conjuntos implícitos (espresso(5), «Logical description»):
con ``f`` el OFF es el complemento del ON; con ``fd``, el complemento de ON ∪ DC; con
``fr``, el DC es el complemento de ON ∪ OFF. Un mintérmino en ON y DC es DC (``fd``); en ON
y OFF es un **error** (fallamos cerrado; Espresso no lo comprueba salvo con ``-Dcheck``).

No se admiten (error): variables multivaluadas (``.mv``, ``.label``), ``.pair``,
``.symbolic``, ``.symbolic-output``, ``.kiss`` ni palabras clave desconocidas.

Escritura: :func:`escribir_pla` a partir de una ``TruthTable`` (mintérminos, o cubos
minimizados por :func:`espresso`), con tipo ``fd`` o ``fr``.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.domain.digital.boolean.expr import VAR_RE
from academic_core.domain.digital.boolean.truth import TruthTable
from academic_core.errors import ValidationError

MAX_TEXTO = 2_000_000
MAX_ENTRADAS = 16            # la tabla de verdad se expande entera
MAX_SALIDAS = 64
MAX_CUBOS = 20_000
TIPOS = ("f", "fd", "r", "fr", "dr", "fdr")
NO_ADMITIDAS = (".mv", ".label", ".pair", ".symbolic", ".symbolic-output", ".kiss")

_ENT = {"0": "0", "1": "1", "-": "-", "2": "-"}
_SAL = {"0": "0", "1": "1", "-": "-", "~": "~", "4": "1", "2": "-", "3": "~"}


def _bad(msg: str, linea: int | None = None) -> ValidationError:
    donde = f" (línea {linea})" if linea is not None else ""
    return ValidationError(f"INVALID_PLA: {msg}{donde}")


@dataclass(frozen=True)
class PLA:
    """PLA leída: nombres, tipo, cubos tal como venían y la tabla resultante."""

    entradas: tuple[str, ...]
    salidas: tuple[str, ...]
    tipo: str
    cubos: tuple[tuple[str, str], ...]
    tabla: TruthTable
    fase: str | None = None
    avisos: tuple[str, ...] = ()


def _nombres_validos(nombres: Sequence[str], defecto: str) -> tuple[tuple[str, ...], list[str]]:
    """Las variables de la tabla deben ser «una letra y, si acaso, un número»: un nombre
    que no lo es se renombra (x1, x2…), y se avisa."""
    out, avisos, usados = [], [], set()
    for k, n in enumerate(nombres):
        if VAR_RE.fullmatch(n) and n not in usados:
            out.append(n)
        else:
            j = k + 1
            nuevo = f"{defecto}{j}"
            while nuevo in usados or nuevo in nombres:
                j += 100
                nuevo = f"{defecto}{j}"
            avisos.append(f"la entrada «{n}» se llama {nuevo} (las variables son una letra "
                          "y, si acaso, un número)")
            out.append(nuevo)
        usados.add(out[-1])
    return tuple(out), avisos


def _minterminos(cubo: str) -> list[int]:
    """Filas (la primera columna es el bit de más peso) que cubre un cubo."""
    n = len(cubo)
    filas = [0]
    for k, c in enumerate(cubo):
        peso = 1 << (n - 1 - k)
        if c == "1":
            filas = [f | peso for f in filas]
        elif c == "-":
            filas = filas + [f | peso for f in filas]
    return filas


def leer_pla(texto: str) -> PLA:
    if not isinstance(texto, str):
        raise _bad("el contenido tiene que ser texto")
    if len(texto) > MAX_TEXTO:
        raise _bad(f"demasiado grande (más de {MAX_TEXTO} caracteres)")
    ni = no = None
    ilb = ob = None
    tipo = "fd"
    fase = None
    cubos: list[tuple[str, str, int]] = []
    hay_cubos = False
    for num, bruta in enumerate(texto.splitlines(), 1):
        linea = bruta.split("#", 1)[0].strip()
        if not linea:
            continue
        if linea.startswith("."):
            pal = linea.split()
            clave = pal[0]
            if clave in (".e", ".end"):
                break
            if clave in NO_ADMITIDAS:
                raise _bad(f"«{clave}» (variables multivaluadas o codificación) no se admite",
                           num)
            if clave in (".i", ".o"):
                if len(pal) != 2 or not pal[1].isdigit():
                    raise _bad(f"«{clave}» lleva un número", num)
                v = int(pal[1])
                if clave == ".i":
                    if ni is not None:
                        raise _bad(".i repetido", num)
                    if not 1 <= v <= MAX_ENTRADAS:
                        raise _bad(f".i entre 1 y {MAX_ENTRADAS}", num)
                    ni = v
                else:
                    if no is not None:
                        raise _bad(".o repetido", num)
                    if not 1 <= v <= MAX_SALIDAS:
                        raise _bad(f".o entre 1 y {MAX_SALIDAS}", num)
                    no = v
            elif clave in (".ilb", ".ob"):
                if ni is None or no is None:
                    raise _bad(f"«{clave}» va después de .i y .o", num)
                nombres = pal[1:]
                esperado = ni if clave == ".ilb" else no
                if len(nombres) != esperado:
                    raise _bad(f"«{clave}» lleva {esperado} nombres", num)
                if len(set(nombres)) != len(nombres):
                    raise _bad(f"«{clave}»: nombres repetidos", num)
                if clave == ".ilb":
                    ilb = nombres
                else:
                    ob = nombres
            elif clave == ".type":
                if hay_cubos:
                    raise _bad(".type va antes de los cubos", num)
                if len(pal) != 2 or pal[1] not in TIPOS:
                    raise _bad(f".type: uno de {', '.join(TIPOS)}", num)
                tipo = pal[1]
            elif clave == ".phase":
                if no is None or len(pal) != 2 or len(pal[1]) != no or set(pal[1]) - {"0", "1"}:
                    raise _bad(".phase lleva una cadena de 0 y 1, una por salida", num)
                fase = pal[1]
            elif clave == ".p":
                if len(pal) != 2 or not pal[1].isdigit():
                    raise _bad(".p lleva un número", num)
            else:
                raise _bad(f"palabra clave desconocida «{clave}»", num)
            continue
        if ni is None or no is None:
            raise _bad("faltan .i y .o antes de los cubos", num)
        s = re.sub(r"[\s|]+", "", linea)
        if len(s) != ni + no:
            raise _bad(f"el cubo tiene que tener {ni} + {no} símbolos", num)
        ent, sal = s[:ni], s[ni:]
        if any(c not in _ENT for c in ent):
            raise _bad(f"símbolo no válido en el plano de entrada: {ent!r}", num)
        if any(c not in _SAL for c in sal):
            raise _bad(f"símbolo no válido en el plano de salida: {sal!r}", num)
        cubos.append(("".join(_ENT[c] for c in ent), "".join(_SAL[c] for c in sal), num))
        hay_cubos = True
        if len(cubos) > MAX_CUBOS:
            raise _bad(f"más de {MAX_CUBOS} cubos")
    if ni is None or no is None:
        raise _bad("faltan .i y .o")
    entradas, avisos = _nombres_validos(ilb or [f"x{k + 1}" for k in range(ni)], "x")
    salidas = tuple(ob or [f"f{k + 1}" for k in range(no)])
    full = (1 << (1 << ni)) - 1
    on, off, dc = [0] * no, [0] * no, [0] * no
    for ent, sal, num in cubos:
        m = 0
        for f in _minterminos(ent):
            m |= 1 << f
        for j, c in enumerate(sal):
            if c == "1" and tipo in ("f", "fd", "fr", "fdr"):
                on[j] |= m
            elif c == "0" and tipo in ("r", "fr", "dr", "fdr"):
                off[j] |= m
            elif c == "-" and tipo in ("fd", "dr", "fdr"):
                dc[j] |= m
    ones, dcs = [], []
    for j in range(no):
        if tipo in ("fr", "fdr") and on[j] & off[j]:
            fila = (on[j] & off[j]).bit_length() - 1
            raise _bad(f"la salida {salidas[j]} tiene la fila {fila} en el ON-set y en el "
                       "OFF-set a la vez")
        if tipo in ("dr", "fdr") and dc[j] & off[j]:
            fila = (dc[j] & off[j]).bit_length() - 1
            raise _bad(f"la salida {salidas[j]} tiene la fila {fila} en el DC-set y en el "
                       "OFF-set a la vez")
        if tipo == "f":
            o, d = on[j], 0
        elif tipo == "fd":
            d = dc[j]
            o = on[j] & ~d
        elif tipo == "fr":
            o, d = on[j], full & ~(on[j] | off[j])
        elif tipo == "fdr":
            d = dc[j]
            o = on[j] & ~d
            sin = full & ~(o | d | off[j])
            if sin:
                raise _bad(f"con .type fdr la salida {salidas[j]} deja la fila "
                           f"{sin.bit_length() - 1} sin especificar")
        elif tipo == "r":
            o, d = full & ~off[j], 0
        else:                                   # dr
            d = dc[j]
            o = full & ~(off[j] | d)
        ones.append(o)
        dcs.append(d)
    tabla = TruthTable(entradas, salidas, tuple(ones), tuple(dcs))
    return PLA(entradas, salidas, tipo, tuple((e, s) for e, s, _ in cubos), tabla, fase,
               tuple(avisos))


def _cubo_de_fila(fila: int, n: int) -> str:
    return format(fila, f"0{n}b")


def escribir_pla(tabla: TruthTable, *, tipo: str = "fd", minimizar: bool = False,
                 comentario: str | None = None) -> str:
    """PLA de la tabla. ``tipo``: ``fd`` (ON y DC; el OFF es el resto) o ``fr`` (ON y OFF;
    el DC es el resto). Con ``minimizar``, el ON-set (y el OFF-set en ``fr``) va en cubos
    de :func:`espresso` (con las indiferentes solo en ``fd``); si no, en mintérminos. La
    tabla que se vuelve a leer es la misma."""
    if tipo not in ("fd", "fr"):
        raise _bad("se escribe con .type fd o fr")
    n, m = tabla.n, len(tabla.outputs)
    if n > MAX_ENTRADAS:
        raise _bad(f"más de {MAX_ENTRADAS} entradas")
    lineas = []
    if comentario:
        lineas += [f"# {x}" for x in str(comentario).splitlines()]
    lineas += [f".i {n}", f".o {m}", ".ilb " + " ".join(tabla.variables),
               ".ob " + " ".join(tabla.outputs), f".type {tipo}"]
    filas: list[str] = []
    for j, salida in enumerate(tabla.outputs):
        unos = list(tabla.minterms(salida))
        indif = list(tabla.dont_cares(salida))
        ceros = list(tabla.maxterms(salida))
        if tipo == "fd":
            # el ON puede usar las indiferentes: al leer, ON ∩ DC es DC
            conjuntos = [("1", unos, indif), ("-", indif, [])]
        else:
            # en fr un cubo que tocara una indiferente la convertiría en ON u OFF (o en
            # las dos: error): sin indiferentes al minimizar
            conjuntos = [("1", unos, []), ("0", ceros, [])]
        for simbolo, filas_on, filas_dc in conjuntos:
            if not filas_on:
                continue
            if minimizar and simbolo != "-":
                from academic_core.domain.digital.boolean.espresso import espresso
                cubos = [c.patron for c in espresso(n, filas_on, filas_dc).implicantes]
            else:
                cubos = [_cubo_de_fila(f, n) for f in filas_on]
            for c in cubos:
                sal = ["~"] * m
                sal[j] = simbolo
                filas.append(f"{c} {''.join(sal)}")
    if not filas:
        # sin ningún cubo (todo 0 en fd, todo indiferente en fr) Espresso 2.3 rechaza el
        # fichero («Unable to find PLA»): un cubo con todas las salidas «~» no aporta nada
        filas.append(f"{'-' * n} {'~' * m}")
    lineas.append(f".p {len(filas)}")
    lineas += filas
    lineas.append(".e")
    return "\n".join(lineas) + "\n"


__all__ = ["MAX_ENTRADAS", "PLA", "TIPOS", "escribir_pla", "leer_pla"]
