# SPDX-License-Identifier: MIT
"""Calculadoras del motor que piden un diccionario o un circuito montado: aquí se escriben con campos sueltos o texto."""

from __future__ import annotations

from academic_core.application import circuit_rig as G
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud


def _call(tool: str):
    from academic_core.domain.circuits.circuits.resolutor import _carga
    return _carga()[f"CI-CALC-{tool}"]


def opamp(tipo: str, v1: str, rf: str | None = None, r1: str | None = None, v2: str | None = None, r2: str | None = None, v3: str | None = None, r3: str | None = None):
    """Los cinco montajes: R_1 va con V_1 (en el no inversor, a masa) y R_2 y R_3 con las otras entradas."""
    parts = {"inversor": {"Rin": r1, "Rf": rf}, "no-inversor": {"Rg": r1, "Rf": rf}, "seguidor": {}, "sumador": {"Rf": rf, "R1": r1, "R2": r2}, "restador": {"R1": r1, "Rf": rf, "R2": r2, "R3": r3}}[tipo]
    inputs = {"V1": v1, "V2": v2} if tipo in ("sumador", "restador") else {"Vin": v1}
    if tipo == "sumador" and (v3 is not None or r3 is not None):
        inputs["V3"], parts["R3"] = v3, r3
    shown = {"Rin": "R_1", "Rg": "R_1", "Rf": "R_f", "R1": "R_1", "R2": "R_2", "R3": "R_3", "V2": "V_2", "V3": "V_3"}
    if missing := [shown[k] for k, v in (parts | inputs).items() if v is None]:
        raise EntradaInvalida(f"Falta {' y '.join(missing)} en este montaje")
    return _call("opamp")(tipo, parts, inputs)


def polos_inferiores(circuito: str, entrada: str, salida: str, f_medio: str | None = None):
    r = G.rig(circuito)
    try:
        source, node = r.line(entrada).ref, next(n for n in r.nodes if n.lower() == salida.strip().lower())
    except StopIteration:
        raise EntradaInvalida(f"La salida «{salida}» no es un nodo del circuito: {', '.join(r.nodes)}") from None
    if f_medio is not None and not (magnitud(f_medio, "Hz", "f_media").to_base() > 0):
        raise EntradaInvalida("f_media tiene que ser mayor que cero")
    found = G.load(r, [])
    return _call("polos-inferiores")(found.circuit, found.ref(source), node, None if f_medio is None else str(magnitud(f_medio, "Hz").to_base()))


ADAPTERS = {"opamp": opamp, "polos-inferiores": polos_inferiores}

__all__ = ["ADAPTERS"]
