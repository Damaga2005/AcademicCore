# SPDX-License-Identifier: MIT
"""Revisa lo que se le pide a un circuito antes de calcular: ``V(b)``, ``H(in,out)``, ``Zin(a,0)@1kHz``…

Sin esto un pedido a medias llegaba al cálculo y salía el fallo interno («list index out of range», «SINGULAR»). Aquí
se dice qué falta y con un ejemplo hecho con los nombres del propio circuito.
"""

from __future__ import annotations

import re

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

# pedido → (cuántos nodos como mínimo, como máximo, qué son)
_NODOS = {
    "V": (1, 2, "el nodo, o los dos entre los que se mide"),
    "THEVENIN": (2, 2, "los dos terminales"),
    "NORTON": (2, 2, "los dos terminales"),
    "H": (2, 3, "el nodo de entrada y el de salida"),
    "Z": (2, 2, "los dos terminales"),
    "EDO": (2, 3, "el nodo de entrada y el de salida"),
    "FC": (2, 3, "el nodo de entrada y el de salida"),
    "BODE": (2, 3, "el nodo de entrada y el de salida"),
    "AV": (2, 3, "el nodo de entrada y el de salida"),
    "ZIN": (1, 2, "el terminal, o los dos"),
    "ZOUT": (1, 2, "el terminal, o los dos"),
}
_PIEZA = ("I", "P")
_COMO = {"V": "V", "THEVENIN": "Thevenin", "NORTON": "Norton", "H": "H", "Z": "Z", "EDO": "EDO", "FC": "fc", "BODE": "Bode",
         "AV": "Av", "ZIN": "Zin", "ZOUT": "Zout", "I": "I", "P": "P"}
_CON_FRECUENCIA = ("AV", "ZIN", "ZOUT")
_LLAMADA = re.compile(r"\s*(\w+)\s*\(([^()]*)\)\s*(@.*)?")


def _ejemplo(que: str, c: Circuit) -> str:
    nodos = sorted(n for n in c.nets if n.strip().upper() not in ("0", "GND")) or ["a"]
    if que in _PIEZA:
        dentro = next((x.ref for x in c.components if x.type.upper() == "R"), c.components[0].ref if c.components else "R1")
    elif _NODOS[que][0] == 1:
        dentro = nodos[-1]
    elif que in ("THEVENIN", "NORTON", "Z") or len(nodos) == 1:
        dentro = f"{nodos[-1]},0"
    else:
        dentro = f"{nodos[0]},{nodos[-1]}"
    return f"{_COMO[que]}({dentro})" + ("@1kHz" if que in _CON_FRECUENCIA else "")


def _nodo(c: Circuit, dicho: str) -> str:
    """El nodo como está en el circuito: «GND» es la masa y «B» vale por «b» si no hay duda (en SPICE da igual)."""
    if dicho in c.nets:
        return dicho
    if dicho.upper() in ("GND", "MASA", "TIERRA"):
        return next((n for n in ("0", "GND", "gnd") if n in c.nets), "0")
    iguales = [n for n in c.nets if n.upper() == dicho.upper()]
    return iguales[0] if len(iguales) == 1 else dicho


def revisa_pedido(c: Circuit, pedido: str, nombres: dict | None = None) -> str:
    """El pedido listo para calcular, o ``EntradaInvalida`` diciendo qué falta. Lo que no reconoce lo deja como está.

    ``nombres``: los que el importador cambió (``VCC`` → ``V9201``)."""
    pedido = re.sub(r"@\s*(\d[\d.]*)\s*([kKMG]?)\s*$", r"@\1 \2Hz", pedido)      # «@50» son 50 Hz
    if pedido.count("(") != pedido.count(")"):
        raise EntradaInvalida(f"en «{pedido}» falta un paréntesis")
    m = _LLAMADA.fullmatch(pedido)
    if m is None:
        solo = pedido.strip().upper()
        if solo in _COMO:
            raise EntradaInvalida(f"{_COMO[solo]} ¿de qué? Se escribe, por ejemplo, {_ejemplo(solo, c)}")
        return pedido
    que, args, cola = m[1].upper(), [a.strip() for a in m[2].split(",") if a.strip()], m[3] or ""
    f = re.match(r"@\s*([-−+]?\s*[\d.,]+)", cola)
    if f and que not in ("X", "Q"):
        valor = float(re.sub(r"\s", "", f[1]).replace("−", "-").replace(",", ".").rstrip(".") or 0)
        if valor <= 0:
            raise EntradaInvalida("la frecuencia tiene que ser mayor que cero" + (": la continua se pide sin @" if not valor else ""))
    if que in _PIEZA:
        if len(args) != 1:
            raise EntradaInvalida(f"{que} se pide de una pieza; por ejemplo, {_ejemplo(que, c)}")
        return pedido
    if que not in _NODOS:
        return pedido
    vistos = [_nodo(c, a) for a in args]
    if vistos != args:
        args, pedido = vistos, f"{m[1]}({','.join(vistos)}){cola}"
    if que in ("ZIN", "ZOUT") and len(args) == 1 and args[0] not in c.nets:
        # «Zin(V1)»: lo que ve esa fuente, entre sus dos bornes
        cual = {k.upper(): v for k, v in (nombres or {}).items()}.get(args[0].upper(), args[0]).upper()
        pieza = next((x for x in c.components if x.ref.upper() == cual and len(x.pins) == 2), None)
        if pieza is not None:
            args = list(pieza.pins.values())
            pedido = f"{m[1]}({','.join(args)}){cola}"
    pocos, muchos, son = _NODOS[que]
    if not pocos <= len(args) <= muchos:
        raise EntradaInvalida(f"{_COMO[que]} necesita {son}; por ejemplo, {_ejemplo(que, c)}")
    if malos := [n for n in args if n not in c.nets]:
        raise EntradaInvalida(f"no hay ningún nodo {', '.join(malos)}: los del circuito son {', '.join(sorted(c.nets))}")
    if len(args) > 1 and args[0] == args[1]:
        raise EntradaInvalida(f"{_COMO[que]} entre {args[0]} y {args[0]}: es el mismo nodo")
    return pedido


__all__ = ["revisa_pedido"]
