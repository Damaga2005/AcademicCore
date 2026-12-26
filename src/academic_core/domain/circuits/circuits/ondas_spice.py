# SPDX-License-Identifier: MIT
"""Las formas de onda de una netlist (``SIN(0 5 1k)``, ``PULSE(…)``…) como la onda que integra el transitorio.

El lector SPICE guarda el texto en ``parameters["tran"]`` y no lo simula. ``con_ondas`` lo convierte en
``wave`` con los valores por defecto de SPICE3: en PULSE, TR y TF valen el paso y PW y PER la duración; en
SIN, FREQ vale 1/duración; en EXP, TD1 = 0, TAU1 = paso, TD2 = TD1 + paso y TAU2 = paso. Una forma que no se
entiende se rehúsa: nunca se simula la fuente como si fuera continua.

La fuente I del modelo canónico lleva el signo contrario al de SPICE; la onda también se da la vuelta.
"""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida


def onda(texto: str, unidad: str, tstop: Decimal, paso: Decimal, signo: int = 1) -> dict:
    """``onda("SIN(0 5 1k)", "V", …)`` → ``{"type": "dsine", …}``."""
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    from academic_core.domain.circuits.units import Quantity, parse_unit
    m = re.fullmatch(r"\s*([A-Za-z]+)\s*\((.*)\)\s*", texto, re.S)
    if m is None:
        raise EntradaInvalida(f"forma de onda {texto!r}: falta el paréntesis")
    forma, trozos = m[1].upper(), [t for t in re.split(r"[\s,]+", m[2].strip()) if t]
    try:
        n = [_valor_spice(t, "1").to_base() for t in trozos]
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"forma de onda {texto!r}: {exc}") from exc

    def q(v: Decimal) -> Quantity:
        return Quantity(signo * v, parse_unit(unidad))

    def dato(k: int, defecto: Decimal) -> Decimal:
        return n[k] if k < len(n) else defecto
    cero = Decimal(0)
    topes = {"SIN": (2, 6), "PULSE": (2, 7), "EXP": (2, 6), "SFFM": (5, 5), "PWL": (2, 10 ** 6)}
    if forma not in topes:
        raise EntradaInvalida(f"forma de onda {forma}: aquí se simulan SIN, PULSE, PWL, EXP y SFFM")
    if not topes[forma][0] <= len(n) <= topes[forma][1]:
        raise EntradaInvalida(f"{forma}: hay {len(n)} números y van de {topes[forma][0]} a {topes[forma][1]}")
    if forma == "SIN":
        return {"type": "dsine", "vo": q(n[0]), "va": q(n[1]), "freq": dato(2, 1 / tstop) or 1 / tstop, "td": dato(3, cero),
                "theta": dato(4, cero), "phase": dato(5, cero)}
    if forma == "PULSE":
        return {"type": "pulse", "v1": q(n[0]), "v2": q(n[1]), "td": dato(2, cero), "tr": dato(3, paso) or paso, "tf": dato(4, paso) or paso,
                "width": dato(5, tstop) or tstop, "period": dato(6, cero)}
    if forma == "EXP":
        td1 = dato(2, cero)
        return {"type": "exp", "v1": q(n[0]), "v2": q(n[1]), "td1": td1, "tau1": dato(3, paso) or paso, "td2": dato(4, td1 + paso),
                "tau2": dato(5, paso) or paso}
    if forma == "SFFM":
        return {"type": "sffm", "vo": q(n[0]), "va": q(n[1]), "fc": n[2], "mdi": n[3], "fs": n[4]}
    if len(n) % 2:
        raise EntradaInvalida("PWL: los números van por parejas tiempo–valor")
    return {"type": "pwl", "points": tuple((n[k], q(n[k + 1])) for k in range(0, len(n), 2))}


def en_cero(texto: str) -> Decimal:
    """Lo que vale la onda en t = 0: la continua de una fuente que solo lleva la onda, como en ngspice."""
    from academic_core.domain.circuits.math.trig import decimal_pi, decimal_sin, make_context
    d = onda(texto, "V", Decimal(1), Decimal(1))
    if d["type"] == "dsine" and d["phase"]:
        ctx = make_context()
        return ctx.add(d["vo"].value, ctx.multiply(d["va"].value, decimal_sin(ctx.divide(
            ctx.multiply(d["phase"], decimal_pi(ctx)), Decimal(180)), ctx)))
    return d["points"][0][1].value if d["type"] == "pwl" else d[{"pulse": "v1", "exp": "v1"}.get(d["type"], "vo")].value


def con_ondas(circuito: Circuit, tstop, paso=None) -> Circuit:
    """Copia del circuito con cada forma de onda escrita lista para ``corre("TRAN")``."""
    tstop = Decimal(str(tstop))
    paso = Decimal(str(paso)) if paso is not None else tstop / 1000
    if not any((c.parameters or {}).get("tran") for c in circuito.components):
        return circuito
    out = Circuit(circuito.name)
    for c in circuito.components:
        texto = (c.parameters or {}).get("tran")
        if texto and c.type.upper() in ("V", "I"):
            es_i = c.type.upper() == "I"
            params = {k: v for k, v in c.parameters.items() if k != "tran"}
            try:
                params["wave"] = onda(texto, "A" if es_i else "V", tstop, paso, -1 if es_i else 1)
            except EntradaInvalida as exc:
                raise EntradaInvalida(f"{c.ref}: {exc}") from exc
            c = replace(c, parameters=params)
        out.add(c)
    out.nets.update(circuito.nets)
    return out


def sin_ondas(circuito: Circuit) -> Circuit:
    """Copia sin las formas de onda, para continua y alterna: cada fuente vale su continua (0 si no la tiene)."""
    if not any((c.parameters or {}).get("tran") for c in circuito.components):
        return circuito
    out = Circuit(circuito.name)
    for c in circuito.components:
        if (c.parameters or {}).get("tran"):
            c = replace(c, parameters={k: v for k, v in c.parameters.items() if k != "tran"})
        out.add(c)
    out.nets.update(circuito.nets)
    return out


__all__ = ["con_ondas", "en_cero", "onda", "sin_ondas"]
