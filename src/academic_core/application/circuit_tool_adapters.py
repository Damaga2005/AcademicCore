# SPDX-License-Identifier: MIT
"""Calculadoras del motor que piden un diccionario o un circuito montado: aquí se escriben con campos sueltos o texto."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from academic_core.application import circuit_rig as G
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud as escrita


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


# --------------------------------------------------------------------------- medida

def aberrantes(datos: list, dmax: str = "3"):
    """Los sospechosos, por su puesto y su valor, y no por su índice desde cero."""
    found = _call("aberrantes")(datos, dmax)
    v = dict(found.valor)
    for name in ("curso", "z", "chauvenet", "iqr"):
        v[name] = "; ".join(f"{datos[i].strip()} (n.º {i + 1})" for i in v[name]) or "ninguno"
    v["iqr_min"], v["iqr_max"] = v.pop("iqr_limites")
    return replace(found, valor=v | (v.pop("efecto_quitar_o_sustituir") or {}))


def ntc(r0: str, t0: str = "298.15", beta: str | None = None, t: str | None = None, puntos: list | None = None):
    found = _call("ntc")(r0, t0, beta, t, puntos)
    v = dict(found.valor)
    v |= dict(zip(("SH_A", "SH_B", "SH_C"), v.pop("SH") or (), strict=False))
    return replace(found, valor=v)


def ruido(ew: str | None = None, e1f: str | None = None, f1: str = "0.1 Hz", f2: str = "1 kHz", r: str | None = None, t: str = "300 K", i: str | None = None, fc: str | None = None, orden: str = "1"):
    """Las densidades, como en la hoja del componente: «10 nV/√Hz»."""
    ew, e1f = (x and str(magnitud(x.replace("/√Hz", ""), "V", n).to_base()) for x, n in ((ew, "e_w"), (e1f, "e_1f")))
    return _call("ruido")(ew, e1f, f1, f2, r, t, i, fc, orden)


def cifras(valor: str, unidad: str, cifras: str):
    """El redondeo con sus ceros: 12,00 V no es lo mismo que 12 V."""
    found = _call("cifras")(valor, unidad, cifras)
    r = found.valor["redondeo"]
    first = r.adjusted() - int(cifras) + 1 if r else 0
    if first <= 0 and r.adjusted() > -5 or not r:
        text = f"{r:.{-min(0, first)}f}"
    else:                                          # 1200 no dice si tiene 2 o 4 cifras
        head, _e, power = f"{r:.{int(cifras) - 1}E}".partition("E")
        text = f"{head}·10{str(int(power)).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))}"
    return replace(found, valor={"redondeo": f"{text.replace('.', ',').replace('-', '−')} {unidad}".strip()})


_LEVEL = {"dbm": "W", "dbw": "W", "dbv": "V", "dbu": "V", "dbuv": "V"}


def db(modo: str, valor: str, direccion: str = "a_db"):
    """El nivel y la magnitud, cada uno con su unidad: vatios, voltios o una razón."""
    found = _call("db")(modo, valor, direccion)
    if "dBm" in found.valor:
        return found
    return replace(found, valor={"nivel" + (f"_{modo}" if modo in ("dbm", "dbw", "dbv", "dbu", "dbuv") else ""): Decimal(str(found.valor["dB"])) if not hasattr(found.valor["dB"], "numerator") else Decimal(found.valor["dB"].numerator) / Decimal(found.valor["dB"].denominator),
                                 {"W": "potencia", "V": "tension"}.get(_LEVEL.get(modo, ""), "razon"): found.valor["valor"]})


def neper(valor: str, direccion: str = "a_db"):
    found = _call("neper")(valor, direccion)
    return replace(found, valor={"en_db" if direccion == "a_db" else "en_np": found.valor["valor"]})


def serie_e(valor: str, serie: str = "E12", unidad: str = "ohm"):
    found = _call("serie-e")(valor, serie, unidad)
    shown = {"ohm": "Ω", "Ohm": "Ω"}.get(unidad, unidad)
    return replace(found, valor={k: v if k == "error_rel" else escrita(v, shown) for k, v in found.valor.items()})


def intrusismo(instrumento: str, vth: str, rth: str, valor: str | None = None, frecuencia: str | None = None, cin: str | None = None, sonda: str = "x1", tolerancia: str = "0.01"):
    """El amperímetro mide corriente: sus resultados no son voltios."""
    found = _call("intrusismo")(instrumento, vth, rth, valor, frecuencia, cin, sonda, tolerancia)
    v = {k: x for k, x in found.valor.items() if x is not None}
    if instrumento == "amperimetro":
        v = {{"medida": "medida_A", "verdadero": "verdadero_A", "error_absoluto": "error_absoluto_A"}.get(k, k): x for k, x in v.items()}
    return replace(found, valor=v)


_DIMENSION = {"dimensionless": "sin dimensión", "voltage": "tensión", "current": "corriente", "resistance": "resistencia", "capacitance": "capacidad", "inductance": "inductancia", "time": "tiempo", "frequency": "frecuencia",
              "power": "potencia", "energy": "energía", "charge": "carga", "conductance": "conductancia", "length": "longitud", "admittance": "admitancia", "force": "fuerza", "mass": "masa", "temperature": "temperatura", "derived": "derivada"}


def dimensional(ecuacion: str, valores: str):
    found = _call("dimensional")(ecuacion, valores)
    v = found.valor
    return replace(found, valor={"dimension": _DIMENSION.get(v["dimension"], v["dimension"]), "valor": escrita(v["valor"], v["unidad"].replace("Ohm", "Ω").replace("ohm", "Ω"))} | ({} if v["coincide"] is None else {"coincide": v["coincide"]}) if "valor" in v else v)


ADAPTERS = {"serie-e": serie_e, "intrusismo": intrusismo, "dimensional": dimensional, "opamp": opamp, "polos-inferiores": polos_inferiores, "aberrantes": aberrantes, "ntc": ntc, "ruido": ruido, "cifras": cifras, "db": db, "neper": neper}

__all__ = ["ADAPTERS"]
