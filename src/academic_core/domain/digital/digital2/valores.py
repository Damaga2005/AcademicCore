# SPDX-License-Identifier: MIT
"""DL-5: lógica de cinco valores (IEEE 1164 reducido: ``U``, ``X``, ``0``, ``1``, ``Z``).

Convenios (los mismos que el paquete ``std_logic_1164`` restringido a esos cinco valores;
las pruebas comparan con las tablas del cuerpo oficial del paquete, no con estas reglas):

- ``U`` sin inicializar, ``X`` desconocido (o conflicto), ``Z`` alta impedancia.
- Una entrada ``Z`` en una puerta se lee como ``X`` (nadie la fija).
- AND: un ``0`` manda; si no, cualquier ``U`` da ``U``; si todas son ``1``, ``1``; si no, ``X``.
- OR: dual con ``1``. XOR: cualquier ``U`` da ``U``; cualquier ``X``/``Z`` da ``X``; si no,
  paridad. NOT: ``U``→``U``, ``X``/``Z``→``X``.
- Las puertas de N entradas pliegan la operación de 2 de izquierda a derecha (como las
  reducciones de ``std_logic_1164``); NAND/NOR/XNOR niegan el pliegue.
- Resolución de varios conductores (``resolved``): cualquier ``U`` da ``U``; los ``Z`` no
  cuentan; sin conductores activos queda ``Z``; si todos los activos coinciden, ese valor;
  si no, ``X`` (contención).
- Buffer de tres estados (no está en IEEE 1164; convenio declarado, sin valores débiles):
  ``BUFIF1(d, en)``: ``en = 1`` → buffer de ``d`` (``Z``→``X``); ``en = 0`` → ``Z``;
  ``en = U`` → ``U``; ``en`` en ``X``/``Z`` → ``X``. ``BUFIF0`` igual con ``en`` negado.
  (Verilog daría ``L``/``H`` débiles con ``en = x``; aquí, más conservador, ``X``.)
"""

from __future__ import annotations

from functools import reduce

from academic_core.errors import ValidationError

VALORES = ("U", "X", "0", "1", "Z")
PUERTAS = ("NOT", "BUF", "AND", "OR", "XOR", "NAND", "NOR", "XNOR")
TRIESTADO = ("BUFIF1", "BUFIF0")


def valor(v) -> str:
    """Normaliza un valor (``0``/``1`` enteros o los cinco caracteres, en mayúsculas)."""
    if v in (0, 1) and not isinstance(v, str):
        return str(int(v))
    s = str(v).strip().upper()
    if s not in VALORES:
        raise ValidationError(f"valor lógico «{v}» no válido (usa {', '.join(VALORES)})")
    return s


def no(a: str) -> str:
    return {"U": "U", "0": "1", "1": "0"}.get(a, "X")


def buf(a: str) -> str:
    return a if a in "U01" else "X"


def y2(a: str, b: str) -> str:
    if "0" in (a, b):
        return "0"
    if "U" in (a, b):
        return "U"
    return "1" if a == b == "1" else "X"


def o2(a: str, b: str) -> str:
    if "1" in (a, b):
        return "1"
    if "U" in (a, b):
        return "U"
    return "0" if a == b == "0" else "X"


def ox2(a: str, b: str) -> str:
    if "U" in (a, b):
        return "U"
    if a not in "01" or b not in "01":
        return "X"
    return "1" if a != b else "0"


_PLIEGUE = {"AND": y2, "OR": o2, "XOR": ox2}


def puerta(tipo: str, entradas) -> str:
    """Salida de una puerta de cualquier aridad (NOT y BUF: exactamente una entrada)."""
    ins = [valor(v) for v in entradas]
    if tipo in ("NOT", "BUF"):
        if len(ins) != 1:
            raise ValidationError(f"{tipo} lleva exactamente una entrada")
        return no(ins[0]) if tipo == "NOT" else buf(ins[0])
    base = tipo[1:] if tipo in ("NAND", "NOR") else ("XOR" if tipo == "XNOR" else tipo)
    if base not in _PLIEGUE:
        raise ValidationError(f"puerta «{tipo}» desconocida ({', '.join(PUERTAS)})")
    if len(ins) < 2:
        raise ValidationError(f"{tipo} lleva al menos dos entradas")
    r = reduce(_PLIEGUE[base], ins)
    return no(r) if tipo in ("NAND", "NOR", "XNOR") else r


def triestado(tipo: str, d, en) -> str:
    d, en = valor(d), valor(en)
    if tipo == "BUFIF0":
        en = no(en) if en != "Z" else "X"
    elif tipo != "BUFIF1":
        raise ValidationError(f"buffer «{tipo}» desconocido ({', '.join(TRIESTADO)})")
    if en == "1":
        return buf(d)
    if en == "0":
        return "Z"
    return "U" if en == "U" else "X"


def resolver(conductores) -> str:
    vs = [valor(v) for v in conductores]
    if not vs:
        return "Z"
    if len(vs) == 1:
        return vs[0]
    if "U" in vs:
        return "U"
    activos = {v for v in vs if v != "Z"}
    if not activos:
        return "Z"
    return activos.pop() if len(activos) == 1 and "X" not in activos else "X"
