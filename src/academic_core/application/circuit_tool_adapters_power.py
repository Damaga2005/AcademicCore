# SPDX-License-Identifier: MIT
"""Las calculadoras de «Energía y tecnología» que piden o dan estructuras: aquí se escriben en una línea y salen en tablas."""

from __future__ import annotations

import re
from dataclasses import replace

from academic_core.application.circuit_tool_adapters import _call
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.lectura_respuesta import numero


def dcdc(topologia: str, vg: str, f: str, l: str, c: str, r: str | None = None, d: str | None = None, vo: str | None = None, po: str | None = None,
         rl: str = "0 ohm", ron: str = "0 ohm", vf: str = "0 V", l2: str | None = None, c1: str | None = None, delta_il: str | None = None, delta_vc: str | None = None):
    """Un valor por magnitud: el de la fórmula. El de la simulación, que sirve para comprobarlo, va aparte."""
    found = _call("dcdc")(topologia, vg, f, l, c, r, d, vo, rl, ron, vf, l2, c1, delta_il, delta_vc, po=po)
    v = {k: x for k, x in found.valor.items() if x is not None and k not in ("topologia", "modo_sim")}
    return replace(found, valor=v | v.pop("seleccion", {}))


def _poly(coefs) -> str:
    """1 + 2,5·10⁻⁵·s + …"""
    said = ""
    for k, c in enumerate(coefs):
        if c:
            power = ("", "s", "s²")[k]
            size = "" if abs(c) == 1 and k else numero(abs(c))
            said += (" − " if c < 0 else " + " if said else "") + "·".join(x for x in (size, power) if x)
    return said


def gvd(topologia: str, vg: str, d: str, l: str, c: str, r: str):
    found = _call("gvd")(topologia, vg, d, l, c, r)
    v = {k: x for k, x in found.valor.items() if k not in ("num", "den", "X", "cero") and x is not None}
    num, den = _poly(found.valor["num"]), _poly(found.valor["den"])
    return replace(found, valor={"G": f"({num})/({den})"} | v)


def spwm(topologia: str, vdc: str, ma: str, mf: str, f1: str = "50 Hz", l: str | None = None, c: str | None = None, r: str | None = None, m_max: str = "4"):
    """Los armónicos en una tabla, los más grandes primero."""
    if (l is None) != (c is None):
        raise EntradaInvalida("El filtro necesita L y C")
    found = _call("spwm")(topologia, vdc, ma, mf, f1, l, c, r, m_max)
    v = {k: x for k, x in found.valor.items() if x is not None and k not in ("topologia", "ma", "mf", "Vo1_teorica")}
    size, passes = v.pop("armonicos"), v.pop("atenuacion", None)
    rows = [(str(h), x, x / size[1]) for h, x in sorted(size.items(), key=lambda p: -p[1])[:12]]
    if passes:
        v["fundamental_filtrada"] = size[1] * passes[1]
    return replace(found, valor=v | {"armonicos": rows})


def aislado(topologia: str, vg: str, n1: str, n2: str, d: str, f: str, c: str, r: str, lm: str | None = None, l: str | None = None, n3: str | None = None, ae: str | None = None):
    found = _call("aislado")(topologia, vg, n1, n2, d, f, c, r, lm, l, n3, ae)
    v = dict(found.valor)
    flux = v.pop("desequilibrio_flujo", "")
    return replace(found, valor=v | ({"aviso": flux} if flux else {}))


def potencia_armonicos(v1: str, armonicos: list, f: str = "50 Hz", fp_objetivo: str | None = None):
    if any(len(x) not in (2, 3) for x in armonicos):
        raise EntradaInvalida("Los armónicos se escriben como «1 : 10 : 30; 3 : 4 : 0»: orden, amperios eficaces y grados de retraso")
    found = _call("potencia-armonicos")(v1, [(int(x[0]) if x[0].isdigit() else x[0], x[1], x[2] if len(x) == 3 else "0") for x in armonicos], f, fp_objetivo)
    v = {k: x for k, x in found.valor.items() if x is not None and k != "nota"}
    if fp_objetivo and v["THD_I"] > 0:
        v["aviso"] = "el condensador solo corrige el desplazamiento: con armónicos, el factor de potencia no llega al buscado"
    return replace(found, valor=v)


_TOKEN = re.compile(r"\s*([(),|]|[^\s(),|]+)")


def _tree(text: str):
    """«a, (b | c)» → ("serie", ["a", ("paralelo", ["b", "c"])]). «|» une antes que «,»."""
    tokens = _TOKEN.findall(text)
    at = 0

    def take(level: int):
        nonlocal at
        sign, kind = ((",", "serie"), ("|", "paralelo"))[level]
        parts = [take(1) if level == 0 else leaf()]
        while at < len(tokens) and tokens[at] == sign:
            at += 1
            parts.append(take(1) if level == 0 else leaf())
        return parts[0] if len(parts) == 1 else (kind, parts)

    def leaf():
        nonlocal at
        if at < len(tokens) and tokens[at] == "(":
            at += 1
            inside = take(0)
            if at >= len(tokens) or tokens[at] != ")":
                raise EntradaInvalida("El sistema tiene un paréntesis sin cerrar")
            at += 1
            return inside
        if at >= len(tokens) or tokens[at] in "),|":
            raise EntradaInvalida("El sistema se escribe como «a, (b | c)»: con comas lo que va en serie y con | lo que va en paralelo")
        at += 1
        return tokens[at - 1]
    out = take(0)
    if at < len(tokens):
        raise EntradaInvalida("El sistema se escribe como «a, (b | c)»: con comas lo que va en serie y con | lo que va en paralelo")
    return ("serie", [out]) if isinstance(out, str) else out


def fiabilidad(estructura: str, lambdas: dict, t: str, unidad: str = "FIT", ea: str | None = None, tu: str | None = None, ts: str | None = None):
    if len({x is None for x in (ea, tu, ts)}) > 1:
        raise EntradaInvalida("Para el ensayo acelerado hacen falta E_a, la T de uso y la T de ensayo")
    found = _call("fiabilidad")(_tree(estructura), lambdas, t, ea, tu, ts, unidad)
    v = {k: x for k, x in found.valor.items() if k not in ("lambdas_h", "MTBF_serie_exacta")}
    return replace(found, valor=v)


def caida_cable(longitud: str, seccion: str, corriente: str, tension: str = "230 V",
                material: str = "cobre", sistema: str = "monofasica", fp: str = "1"):
    """Caída de tensión en un cable (REBT): ΔU = k·L·I·cosφ / (γ·S), con k=2 (monofásica) o √3 (trifásica)."""
    from academic_core.domain.circuits.circuits.potencia_ac import calc_caida_cable
    return calc_caida_cable(longitud, seccion, corriente, tension=tension, material=material, sistema=sistema, fp=fp)


ADAPTERS = {"dcdc": dcdc, "gvd": gvd, "spwm": spwm, "aislado": aislado, "potencia-armonicos": potencia_armonicos, "fiabilidad": fiabilidad, "caida-cable": caida_cable}

__all__ = ["ADAPTERS"]
