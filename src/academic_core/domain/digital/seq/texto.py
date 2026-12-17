# SPDX-License-Identifier: MIT
"""Texto de una FSM (tabla de estados) que se puede escribir a mano, guardar y volver a
leer: ``desde_texto(a_texto(m))`` da la misma máquina (lo comprueban las pruebas).

Formato (una cabecera ``clave: valor`` por línea y una fila por estado)::

    tipo: moore
    entradas: X
    salidas: Y
    inicial: S0
    S0 | S0 S1 | 0
    S1 | S0 S2 | 0

Cada fila es ``estado | siguientes | salida``: los siguientes van en orden de combinación
(00, 01, 10, 11 con la primera entrada como bit de más peso). En Moore la salida es una
cadena de bits; en Mealy, una por combinación separadas por espacios. Sin entradas, la
cabecera es ``entradas: -`` y hay un solo siguiente. Las líneas vacías y las que empiezan
por ``#`` se ignoran. El orden de las filas es el orden de los estados.
"""

from __future__ import annotations

from academic_core.domain.digital.mensajes import con_detalle, detalle, registrar
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq.fsm import FSM, desde_tabla
from academic_core.errors import ValidationError

#: textos (DL-13 corte 20)
TEXTOS = {
    "ftx.e.largo": "la tabla es un texto de como mucho {n} caracteres",
    "ftx.linea": "línea {k}: {msg}",
    "ftx.e.fila": "una fila es «estado | siguientes | salida»",
    "ftx.e.ni_cabecera": "ni cabecera «clave: valor» ni fila «estado | … | …»",
    "ftx.e.clave": "clave desconocida «{c}» ({lista})",
    "ftx.e.repetida": "«{c}» repetida",
    "ftx.e.orden": "las cabeceras van antes que las filas",
    "ftx.e.faltan": "faltan cabeceras: {lista}",
    "ftx.e.sin_filas": "no hay filas de estados",
    "ftx.e.estado_repetido": "estado «{e}» repetido",
}
registrar(TEXTOS)

MAX_TEXTO = 200_000
_CLAVES = ("tipo", "entradas", "salidas", "inicial")


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_FSM_TEXT: {msg}"), msg)


def a_texto(m: FSM) -> str:
    lin = [f"tipo: {m.tipo}", f"entradas: {' '.join(m.entradas) or '-'}",
           f"salidas: {' '.join(m.salidas) or '-'}", f"inicial: {m.inicial}"]
    for e in m.estados:
        sig = " ".join(m.siguiente[(e, c)] for c in range(m.n_comb))
        sal = (m.salida[e] if m.tipo == "moore"
               else " ".join(m.salida[(e, c)] for c in range(m.n_comb)))
        lin.append(f"{e} | {sig} | {sal or '-'}")
    return "\n".join(lin) + "\n"


def _lista(v: str) -> list[str]:
    v = v.strip()
    return [] if v in ("", "-") else v.replace(",", " ").split()


def desde_texto(texto: str) -> FSM:
    if not isinstance(texto, str) or len(texto) > MAX_TEXTO:
        raise _bad(_m("ftx.e.largo", n=MAX_TEXTO))
    cab: dict = {}
    filas = []
    for k, bruta in enumerate(texto.splitlines(), 1):
        lin = bruta.strip()
        if not lin or lin.startswith("#"):
            continue
        if "|" in lin:
            partes = [p.strip() for p in lin.split("|")]
            if len(partes) != 3:
                raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.fila")))
            filas.append((k, partes))
            continue
        if ":" not in lin:
            raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.ni_cabecera")))
        clave, valor = (x.strip() for x in lin.split(":", 1))
        clave = clave.lower()
        if clave not in _CLAVES:
            raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.clave", c=clave, lista=", ".join(_CLAVES))))
        if clave in cab:
            raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.repetida", c=clave)))
        if filas:
            raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.orden")))
        cab[clave] = valor
    faltan = [c for c in _CLAVES if c not in cab]
    if faltan:
        raise _bad(_m("ftx.e.faltan", lista=", ".join(faltan)))
    if not filas:
        raise _bad(_m("ftx.e.sin_filas"))
    tipo = cab["tipo"].lower()
    entradas, salidas = _lista(cab["entradas"]), _lista(cab["salidas"])
    estados, sig, sal = [], {}, {}
    for k, (e, s, o) in filas:
        if e in sig:
            raise _bad(_m("ftx.linea", k=k, msg=_m("ftx.e.estado_repetido", e=e)))
        estados.append(e)
        sig[e] = _lista(s)
        sal[e] = (o if o != "-" else "") if tipo == "moore" else _lista(o)
    try:
        return desde_tabla(tipo, entradas, salidas, estados, cab["inicial"], sig, sal)
    except ValidationError as exc:
        raise _bad(detalle(exc)) from None
