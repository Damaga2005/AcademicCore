# SPDX-License-Identifier: MIT
"""Visualizadores de salida del editor (DL-9, §9.5), sin Qt.

Una salida (``OUTPUT``) del esquema puede mostrarse de varias formas: es solo dibujo, no
cambia el circuito (el campo ``vista`` no pasa al aplanado). Cada vista fija qué anchuras
admite y cómo se lee el valor:

==========  ==================  ============================================================
vista       anchura             qué muestra
==========  ==================  ============================================================
sonda       1–32                el valor en ``base`` hex, dec, bin o sdec (con signo, C2)
led         1                   una luz encendida con 1
barra       1–32                una luz por bit; la de abajo es el bit 0
7seg        7 u 8               segmentos a … g = bits 0 … 6 (activo a 1); bit 7, el punto
hex         4                   la cifra hexadecimal 0–F en siete segmentos
matriz      filas × columnas    bit ``f·columnas + c`` = luz de la fila f (arriba, 0) y
                                columna c (izquierda, 0); ``filas`` divide la anchura
==========  ==================  ============================================================

Un valor desconocido (``X``, ``Z``, ``U`` o sin calcular) no se convierte en luces: se
muestra como desconocido (falla cerrado, no se inventa un 0).
"""

from __future__ import annotations

from collections.abc import Mapping

from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.visores.vista_desconocida": "vista desconocida {vista} (una de {v})",
    "dd.visores.anchura_no_valida": "anchura no válida {ancho}",
    "dd.visores.base_solo_sonda": "la base solo es de la sonda",
    "dd.visores.filas_solo_son_matriz": "las filas solo son de la matriz",
    "dd.visores.base": "base: una de {v}",
    "dd.visores.visor_hexadecimal_lleva_4": "el visor hexadecimal lleva 4 bits",
    "dd.visores.filas_divisor_anchura": "filas: un divisor de la anchura ({ancho})",
    # añadidas con el convertidor (DL-13 corte 21)
    "dd.visores.a.led_1_bit": "un LED es de 1 bit",
    "dd.visores.a.visor_7_segmentos_lleva": "el visor de 7 segmentos lleva 7 bits (a … g) u 8 (con el punto)",
}
registrar(TEXTOS)

VISTAS = ("sonda", "led", "barra", "7seg", "hex", "matriz")
BASES = ("hex", "dec", "bin", "sdec")
MAX_ANCHO = 32

#: Segmentos encendidos de cada cifra hexadecimal (convención habitual: 6 con «a», 7 sin
#: «f», 9 con «d»; b y d en minúscula). Tabla escrita aparte de ``msi.SEGMENTOS`` para que
#: la prueba las pueda comparar.
HEX = {
    0x0: "abcdef", 0x1: "bc", 0x2: "abdeg", 0x3: "abcdg", 0x4: "bcfg", 0x5: "acdfg",
    0x6: "acdefg", 0x7: "abc", 0x8: "abcdefg", 0x9: "abcdfg", 0xA: "abcefg", 0xB: "cdefg",
    0xC: "adef", 0xD: "bcdeg", 0xE: "adefg", 0xF: "aefg",
}


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_VISTA: {msg}"), msg)


def _entero(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def comprobar(vista: str, ancho: int, filas=None, base=None) -> str | None:
    """Motivo por el que la vista no vale para esa salida, o ``None`` si vale."""
    if vista not in VISTAS:
        return _m("dd.visores.vista_desconocida", vista=_campo(vista, repr), v=_v(', '.join(VISTAS)))
    if not _entero(ancho) or not 1 <= ancho <= MAX_ANCHO:
        return _m("dd.visores.anchura_no_valida", ancho=_campo(ancho, repr))
    if vista != "sonda" and base is not None:
        return _m("dd.visores.base_solo_sonda")
    if vista != "matriz" and filas is not None:
        return _m("dd.visores.filas_solo_son_matriz")
    if vista == "sonda" and base is not None and base not in BASES:
        return _m("dd.visores.base", v=_v(', '.join(BASES)))
    if vista == "led" and ancho != 1:
        return _m("dd.visores.a.led_1_bit")
    if vista == "7seg" and ancho not in (7, 8):
        return _m("dd.visores.a.visor_7_segmentos_lleva")
    if vista == "hex" and ancho != 4:
        return _m("dd.visores.visor_hexadecimal_lleva_4")
    if vista == "matriz" and (not _entero(filas) or filas < 1 or ancho % filas):
        return _m("dd.visores.filas_divisor_anchura", ancho=_v(ancho))
    return None


def vista_de(e: Mapping) -> str:
    return e.get("vista", "sonda")


def anchura(e: Mapping) -> int:
    w = e.get("width", 1)
    return w if _entero(w) else 1


def validar(e: Mapping) -> None:
    """Lanza si la vista guardada en la salida ``e`` no es válida."""
    m = comprobar(vista_de(e), anchura(e), e.get("filas"), e.get("base"))
    if m:
        raise _bad(m)


def texto(valor: int, ancho: int, base: str = "hex") -> str:
    if base == "bin":
        return format(valor, f"0{ancho}b")
    if base == "dec":
        return str(valor)
    if base == "sdec":
        return str(valor - (1 << ancho) if valor >> (ancho - 1) & 1 else valor)
    return f"{valor:0{(ancho + 3) // 4}X}h"


def mostrar(e: Mapping, valor) -> dict:
    """Qué se ve en la salida ``e`` con ``valor`` (entero, o texto/``None`` si se
    desconoce). Claves: ``vista`` siempre; ``desconocido`` si no hay valor 0/1; ``luces``
    (led, barra), ``segmentos`` (7seg, hex; ``dp`` es el punto), ``matriz`` (tuplas de
    filas), ``texto`` (sonda y hex)."""
    vista, w = vista_de(e), anchura(e)
    m = comprobar(vista, w, e.get("filas"), e.get("base"))
    if m:
        raise _bad(m)
    if not _entero(valor) or not 0 <= valor < 1 << w:
        return {"vista": vista, "desconocido": True,
                "texto": valor if isinstance(valor, str) else "?"}
    bits = tuple(bool(valor >> k & 1) for k in range(w))
    if vista in ("led", "barra"):
        return {"vista": vista, "luces": bits}
    if vista == "7seg":
        segs = {s for s, on in zip("abcdefg", bits, strict=False) if on}
        if w == 8 and bits[7]:
            segs.add("dp")
        return {"vista": vista, "segmentos": frozenset(segs)}
    if vista == "hex":
        return {"vista": vista, "segmentos": frozenset(HEX[valor]), "texto": f"{valor:X}"}
    if vista == "matriz":
        f = e["filas"]
        c = w // f
        return {"vista": vista, "matriz": tuple(bits[r * c:(r + 1) * c] for r in range(f))}
    return {"vista": vista, "texto": texto(valor, w, e.get("base", "hex"))}


__all__ = ["BASES", "HEX", "MAX_ANCHO", "VISTAS", "anchura", "comprobar", "mostrar", "texto",
           "validar", "vista_de"]
