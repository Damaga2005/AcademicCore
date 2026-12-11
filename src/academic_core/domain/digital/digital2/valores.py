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
- Multiplexor ``MUX2(d0, d1, s)``: ``s = 0`` → ``d0``, ``s = 1`` → ``d1`` (como un buffer);
  con ``s`` desconocido, si ``d0`` y ``d1`` valen lo mismo (0 o 1) sale ese valor; si no,
  ``U`` si hay alguna ``U`` y ``X`` en otro caso. Con datos 0/1 coincide con la SOP sin
  riesgos ``d0·s' + d1·s + d0·d1`` evaluada con las tablas de IEEE 1164 (lo comprueban las
  pruebas); con un dato desconocido y ``s`` conocido es un buffer del dato elegido
  (convenio propio: la SOP dejaría que el dato no elegido influyera).
"""

from __future__ import annotations

from functools import reduce

from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "dd.d2.valores.valor_logico_no_valido": "valor lógico «{v}» no válido (usa {v2})",
    "dd.d2.valores.mux2_lleva_exactamente_tres": "MUX2 lleva exactamente tres entradas (d0, d1, s)",
    "dd.d2.valores.lleva_exactamente_entrada": "{tipo} lleva exactamente una entrada",
    "dd.d2.valores.puerta_desconocida": "puerta «{tipo}» desconocida ({v})",
    "dd.d2.valores.lleva_menos_dos_entradas": "{tipo} lleva al menos dos entradas",
    "dd.d2.valores.buffer_desconocido": "buffer «{tipo}» desconocido ({v})",
    "dd.d2.valores.biestable_desconocido": "biestable «{tipo}» desconocido",
    "dd.d2.valores.flanco_asc_desc": "flanco «{flanco}»: asc o desc",
    "dd.d2.valores.lleva_datos": "{tipo} lleva {n} datos",
}
registrar(TEXTOS)

VALORES = ("U", "X", "0", "1", "Z")
PUERTAS = ("NOT", "BUF", "AND", "OR", "XOR", "NAND", "NOR", "XNOR", "MUX2")
TRIESTADO = ("BUFIF1", "BUFIF0")


def valor(v) -> str:
    """Normaliza un valor (``0``/``1`` enteros o los cinco caracteres, en mayúsculas)."""
    if v in (0, 1) and not isinstance(v, str):
        return str(int(v))
    s = str(v).strip().upper()
    if s not in VALORES:
        raise ValidationError(_m("dd.d2.valores.valor_logico_no_valido", v=_v(v), v2=_v(', '.join(VALORES))))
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
    if tipo == "MUX2":
        if len(ins) != 3:
            raise ValidationError(_m("dd.d2.valores.mux2_lleva_exactamente_tres"))
        d0, d1, s = buf(ins[0]), buf(ins[1]), ins[2]
        if s in "01":
            return d0 if s == "0" else d1
        if d0 == d1 and d0 in "01":
            return d0
        return "U" if "U" in (d0, d1, s) else "X"
    if tipo in ("NOT", "BUF"):
        if len(ins) != 1:
            raise ValidationError(_m("dd.d2.valores.lleva_exactamente_entrada", tipo=_v(tipo)))
        return no(ins[0]) if tipo == "NOT" else buf(ins[0])
    base = tipo[1:] if tipo in ("NAND", "NOR") else ("XOR" if tipo == "XNOR" else tipo)
    if base not in _PLIEGUE:
        raise ValidationError(_m("dd.d2.valores.puerta_desconocida", tipo=_v(tipo), v=_v(', '.join(PUERTAS))))
    if len(ins) < 2:
        raise ValidationError(_m("dd.d2.valores.lleva_menos_dos_entradas", tipo=_v(tipo)))
    r = reduce(_PLIEGUE[base], ins)
    return no(r) if tipo in ("NAND", "NOR", "XNOR") else r


def drenador_abierto(v: str) -> str:
    """Salida de drenador abierto: el transistor solo tira a ``0``; donde la lógica daría
    ``1`` la salida queda flotando (``Z``). ``X`` y ``U`` se conservan."""
    v = valor(v)
    return "Z" if v == "1" else v


def triestado(tipo: str, d, en) -> str:
    d, en = valor(d), valor(en)
    if tipo == "BUFIF0":
        en = no(en) if en != "Z" else "X"
    elif tipo != "BUFIF1":
        raise ValidationError(_m("dd.d2.valores.buffer_desconocido", tipo=_v(tipo), v=_v(', '.join(TRIESTADO))))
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


# --- DL-8: biestables por flanco ------------------------------------------------------------
#: tipo → pines de dato (en el orden de las entradas); detrás van CLK y, si las tiene,
#: PRE' y CLR' (activas a 0).
BIESTABLES = {"DFF": ("D",), "TFF": ("T",), "JKFF": ("J", "K"), "SRFF": ("S", "R"),
              "DLATCH": ("D",)}
#: Por nivel (DL-8b): transparente mientras CLK (= EN) está en el nivel activo.
LATCHES = ("DLATCH",)
FLANCOS = ("asc", "desc")


def _car(tipo: str, q: int, ds: tuple[int, ...]) -> int | None:
    if tipo in ("DFF", "DLATCH"):
        return ds[0]
    if tipo == "TFF":
        return ds[0] ^ q
    if tipo == "JKFF":
        return (ds[0] & (1 - q)) | ((1 - ds[1]) & q)
    if ds[0] and ds[1]:
        return None
    return ds[0] | ((1 - ds[1]) & q)


def biestable(tipo: str, q: str, datos, clk_antes: str, clk: str, pre_n: str = "1",
              clr_n: str = "1", flanco: str = "asc") -> str:
    """Q tras un cambio en alguna entrada de un biestable por flanco (cinco valores).

    Convenio (declarado; conservador): PRE' y CLR' mandan (activas a 0; las dos a 0 → ``1``,
    la Q del circuito de NAND). Una asíncrona desconocida (U/X/Z) da ``X`` salvo que las dos
    posibilidades den lo mismo. Hay flanco si (antes, ahora) del reloj es (0, 1) en ``asc``
    o (1, 0) en ``desc``; si alguno es desconocido y **podría** serlo, se calcula con y sin
    flanco. Con datos o Q desconocidos se prueban todas las completaciones 0/1. Si todas las
    posibilidades coinciden, ese valor; si no, ``X`` (``U`` si interviene alguna ``U``). Un
    SR con S = R = 1 en el flanco da ``X`` (prohibido).

    ``DLATCH`` (por nivel): en vez de flanco mira solo el reloj de ahora: si está en el nivel
    activo (1 con ``asc``, 0 con ``desc``) Q⁺ = D; si no, Q se queda. Desconocido: las dos
    posibilidades."""
    if tipo not in BIESTABLES:
        raise ValidationError(_m("dd.d2.valores.biestable_desconocido", tipo=_v(tipo)))
    if flanco not in FLANCOS:
        raise ValidationError(_m("dd.d2.valores.flanco_asc_desc", flanco=_v(flanco)))
    datos = tuple(valor(d) for d in datos)
    if len(datos) != len(BIESTABLES[tipo]):
        raise ValidationError(_m("dd.d2.valores.lleva_datos", tipo=_v(tipo), n=_v(len(BIESTABLES[tipo]))))
    todos = (q, clk_antes, clk, pre_n, clr_n, *datos)
    hay_u = "U" in todos

    def opciones(v: str) -> tuple[int, ...]:
        return (int(v),) if v in "01" else (0, 1)

    salidas = set()
    for p in opciones(valor(pre_n)):
        for c in opciones(valor(clr_n)):
            if not p and not c:
                salidas.add(1)
                continue
            if not p:
                salidas.add(1)
                continue
            if not c:
                salidas.add(0)
                continue
            for ca in opciones(valor(clk_antes)):
                for cn in opciones(valor(clk)):
                    es = (cn == (1 if flanco == "asc" else 0) if tipo in LATCHES
                          else (ca, cn) == ((0, 1) if flanco == "asc" else (1, 0)))
                    for qq in opciones(valor(q)):
                        if not es:
                            salidas.add(qq)
                            continue
                        for k in range(1 << len(datos)):
                            ds = tuple(int(d) if d in "01" else (k >> j) & 1
                                       for j, d in enumerate(datos))
                            r = _car(tipo, qq, ds)
                            salidas.add(2 if r is None else r)
    if len(salidas) == 1 and 2 not in salidas:
        return str(salidas.pop())
    return "U" if hay_u and 2 not in salidas else "X"
