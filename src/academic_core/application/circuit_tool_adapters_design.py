# SPDX-License-Identifier: MIT
"""Calculadoras que piden un circuito o una lista de certificados, o cuyo resultado cambia de unidad o de forma."""

from __future__ import annotations

from dataclasses import replace
from decimal import ROUND_UP, Decimal

from academic_core.application import circuit_rig as G
from academic_core.application.circuit_tool_adapters import _call
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud as escrita
from academic_core.domain.circuits.circuits.lectura_respuesta import numero

_REGIONS = {"CORTE": "corte", "SATURACION": "saturación", "TRIODO": "tríodo"}
_LIMITS = {"ruptura": "tensión máxima", "corriente": "corriente máxima", "potencia": "potencia máxima", "termico": "temperatura de la unión",
           "segunda_ruptura": "segunda ruptura", "puerta": "tensión de puerta"}
_THEOREMS = {"M-SP": "Serie y paralelo", "M-DIV": "Divisores", "M-ST": "Transformar fuentes", "M-DY": "Triángulo ↔ estrella", "M-NODAL": "Nodos", "M-MESH": "Mallas",
             "M-MNA": "Nodos modificado (MNA)", "M-SUP": "Superposición", "M-TH": "Thévenin", "M-NO": "Norton", "M-MIL": "Millman", "M-TELL": "Tellegen", "M-RECIP": "Reciprocidad",
             "M-MAXP": "Máxima transferencia de potencia", "M-3C": "Tres constantes (x(0), x(∞), τ)", "M-LAP": "Laplace", "M-PH": "Fasores", "M-FOU": "Fourier",
             "M-SS": "Pequeña señal", "M-PW": "Por tramos", "M-LL": "Recta de carga", "M-SENS": "Sensibilidad y tolerancias"}
_ANSWER = {"sí": "sí", "no": "no", "condicional": "depende"}


def _without(found, *names: str, **more):
    return replace(found, valor={k: v for k, v in found.valor.items() if k not in names} | more)


def _circuit(text: str):
    return G.load(G.rig(text), []).circuit


# --------------------------------------------------------------------------- circuitos

def teoremas(circuito: str, regimen: str = "dc", pide_potencia: bool = False, periodica: bool = False):
    found = _call("teoremas")(_circuit(circuito), pide_potencia=pide_potencia, regimen=regimen, periodica=periodica)
    v, about = found.valor, found.valor["perfil"]
    order = {"sí": 0, "condicional": 1, "no": 2}
    rows = [(_THEOREMS.get(k, k), _ANSWER[x["aplica"]], x["por_que"], x["no_vale_si"]) for k, x in sorted(v["teoremas"].items(), key=lambda i: order[i[1]["aplica"]])]
    trace = replace(found.traza, pasos=[replace(p, etiqueta=_THEOREMS.get(p.etiqueta, p.etiqueta)) for p in found.traza.pasos])
    return replace(found, formula="", traza=trace, valor={"lineal": about["lineal"], "fuentes": str(about["fuentes_independientes"]), "teoremas": rows,
                                 **{k: ", ".join(map(str, about[k])) for k in ("dependientes", "reactivos", "no_lineales") if about[k]}})


def _port(text: str, name: str) -> tuple[str, str]:
    ends = text.replace(",", " ").split()
    if len(ends) != 2:
        raise EntradaInvalida(f"{name}: escribe sus dos nodos, por ejemplo «a 0»")
    return ends[0], ends[1]


def reciprocidad(circuito: str, puerto_a: str, puerto_b: str, modo: str = "corriente_tension", excitacion: str = "1"):
    """Con corriente se comparan impedancias (Z); con tensión, admitancias (Y)."""
    found = _call("reciprocidad")(_circuit(circuito), _port(puerto_a, "Puerto A"), _port(puerto_b, "Puerto B"), modo, excitacion)
    v, kind = found.valor, "Z" if modo == "corriente_tension" else "Y"
    read = "V" if kind == "Z" else "I"
    return replace(found, valor={"reciproca": v["reciproca"], f"{kind}21": v["transferencia_ab"], f"{kind}12": v["transferencia_ba"], f"{read}_b": v["respuesta_b"], f"{read}_a": v["respuesta_a"],
                                 "tiene_dependientes": v["tiene_dependientes"]})


# --------------------------------------------------------------------------- transistores

def _two(tipo: str, k: str | None, vth: str | None, idss: str | None, vp: str | None) -> tuple[str, str]:
    """K y V_th del MOSFET, o I_DSS y V_P del JFET."""
    for name, x in (("K", k), ("V_th", vth)) if tipo == "MOSFET" else (("I_DSS", idss), ("V_P", vp)):
        if x is None:
            raise EntradaInvalida(f"Falta {name}")
    return (k, vth) if tipo == "MOSFET" else (idss, vp)


def regiones_fet(tipo: str, polaridad: str, vdd: str, vg: str, rd: str, rs: str, k: str | None = None, vth: str | None = None, idss: str | None = None, vp: str | None = None):
    found = _call("regiones-fet")(tipo, vdd, vg, rd, rs, *_two(tipo, k, vth, idss, vp), polaridad)
    v = found.valor
    rows = [{"supuesta": _REGIONS[k], "cumple": x["consistente"], "ID": x.get("ID"), "VGS": x.get("VGS"), "VDS": x.get("VDS")} for k, x in v["regiones_probadas"].items()]
    several = [{"supuesta": _REGIONS[x["region"]], "ID": x["ID"], "VGS": x["VGS"], "VDS": x["VDS"]} for x in v["soluciones"]] if v["n_soluciones"] > 1 else []
    return replace(found, valor={"region": _REGIONS.get(v["region"], v["region"]), "ID": v["ID"], "VGS": v["VGS"], "VDS": v["VDS"], "regiones": rows, "soluciones": several})


def caracteristica_fet(tipo: str, vdd: str, rd: str, k: str | None = None, vth: str | None = None, idss: str | None = None, vp: str | None = None):
    found = _call("caracteristica-fet")(tipo, vdd, rd, *_two(tipo, k, vth, idss, vp))
    v = found.valor
    low, high, out = (escrita(v[k], "V") for k in ("v_in_corte_sat", "v_in_sat_triodo", "v_out_sat_triodo"))
    full = escrita(v["tramos"][0]["vout_const"], "V")
    return _without(found, "tramos", tramos=[("corte", f"hasta {low}", full), ("saturación", f"de {low} a {high}", f"de {full} a {out}"), ("tríodo", f"desde {high}", f"por debajo de {out}")])


def limites_soa(tipo: str, v_op: str, i_op: str, i_max: str, v_max: str | None = None, p_max: str | None = None, tj_max: str | None = None, t_amb: str = "25", rth_ja: str | None = None,
                bv_cbo: str | None = None, beta: str | None = None, n_avalancha: str = "4", v_sb: str | None = None, i_sb: str | None = None, k_sb: str = "2",
                v_gs: str | None = None, v_gs_max: str | None = None, t_pulso: str | None = None, duty_pulso: str | None = None, tau_termica: str | None = None):
    found = _call("limites-soa")(v_op, i_op, i_max, tipo, v_max, p_max, tj_max, t_amb, rth_ja, bv_cbo, beta, n_avalancha, v_gs, v_gs_max, v_sb, i_sb, k_sb, t_pulso, duty_pulso, tau_termica)
    v = found.valor
    broken = {"violaciones": ", ".join(_LIMITS[x] for x in v["violaciones"])} if v["violaciones"] else {}
    out = {k: x for k, x in v.items() if x is not None and k not in ("tipo", "v_op", "i_op", "i_max", "violaciones", "margen_tj")}
    return replace(found, valor=out | {"limite_activo": _LIMITS[v["limite_activo"]]} | broken)


# --------------------------------------------------------------------------- alterna y medida

_AS = {"rms": "", "pico": "", "pico_a_pico": "", "medio_rectificado": "", "dbv": "dBV", "dbu": "dBu", "dbm": "dBm"}


def convencion(valor: str, origen: str, destino: str, forma: str = "senoidal", unidad: str = "V", duty: str | None = None, r_ref: str = "50", fase_deg: str | None = None,
               referencia_origen: str = "cos", referencia_destino: str = "cos", tiempo_origen: str = "e+jwt", tiempo_destino: str = "e+jwt"):
    """El resultado, con la unidad que pide el destino; si es en dB, en dB."""
    found = _call("convencion-rms-pico")(valor, origen, destino, forma, unidad, r_ref, duty, fase_deg, referencia_origen, referencia_destino, tiempo_origen, tiempo_destino)
    v = dict(found.valor)
    main = v.pop("valor_convertido")
    said = f"{numero(float(main))} {_AS[destino]}" if _AS[destino] else escrita(main, unidad)
    sizes = {k: escrita(v[k], unidad) for k in ("rms", "pico", "pico_a_pico", "medio_rectificado")}
    phase = {} if v["fase_destino_deg"] is None else {"fase_destino_deg": v["fase_destino_deg"]}
    return replace(found, valor={"convertido": said, **sizes, "factor_cresta": v["factor_cresta"], "factor_forma": v["factor_forma"], **phase})


_SHARE = {"repetibilidad_tipo_a": "Repetibilidad", "patron_certificado": "Patrón", "resolucion": "Resolución", "deriva": "Deriva"}


def _budget(shares: dict) -> list:
    """De quién es cada parte de la varianza, la mayor primero."""
    rows = [(_SHARE.get(k.partition(":")[2] or k, k.partition(":")[2] or k), x) for k, x in shares.items()]
    return sorted(rows, key=lambda r: -r[1])


def calibracion(lecturas: list, valor_patron: str, u_expandida_patron: str, k_patron: str = "2", nu_patron: str | None = None, resolucion: str = "0", deriva: str = "0", emp: str | None = None):
    found = _call("calibracion-patron")(lecturas, valor_patron, u_expandida_patron, k_patron, resolucion, deriva, nu_patron, emp)
    drop = ("n", "valor_patron", "presupuesto_pct") + (("conforme",) if found.valor["conforme"] is None else ())
    return _without(found, *drop, presupuesto=_budget(found.valor["presupuesto_pct"]))


def _with_error(y: Decimal, u: Decimal, unit: str) -> str:
    """«10,003 ± 0,006 V»: U hacia arriba con dos cifras y el valor con los mismos decimales."""
    places = u.adjusted() - 1
    y, u = y.quantize(Decimal(1).scaleb(places)), u.quantize(Decimal(1).scaleb(places), ROUND_UP)
    return f"{y:f} ± {u:f} {unit}".strip().replace(".", ",").replace("-", "−")


def trazabilidad(instrumento: str, cadena: list, lecturas: list, unidad: str = "", correccion_cal: str = "0", resolucion: str = "0", tolerancia: str | None = None, fecha_medida: str | None = None):
    if unidad and not any(x.isalpha() or x in "°%" for x in unidad):
        raise EntradaInvalida("Unidad: escribe una, por ejemplo V, °C o mm")
    links = []
    for row in cadena:
        if not 3 <= len(row) <= 5 or not all(row[:3]):
            raise EntradaInvalida("Cadena: cada eslabón es «nivel : certificado : u», y si acaso «: ν : válido hasta»")
        links.append({"nivel": row[0], "certificado": row[1], "u_estandar": row[2].replace(",", ".")} | ({"nu": row[3]} if len(row) > 3 and row[3] else {}) | ({"valido_hasta": row[4]} if len(row) > 4 and row[4] else {}))
    found = _call("trazabilidad-metrologica")(instrumento, links, lecturas, unidad, correccion_cal, resolucion, tolerancia, fecha_medida)
    v = found.valor
    late = {"alertas": "; ".join(v["alertas_vigencia"])} if v["alertas_vigencia"] else {}
    current = {"vigente": v["vigente"]} if fecha_medida and any("valido_hasta" in x for x in links) else {}
    said = {"y": _with_error(v["valor_corregido"], v["u_expandida"], unidad)}
    drop = ("instrumento", "unidad", "eslabones", "cadena_integra", "vigente", "alertas_vigencia", "correccion_cal", "valor_corregido", "informe", "presupuesto_pct") + (("tur",) if v["tur"] is None else ())
    return replace(found, valor=said | {k: x for k, x in v.items() if k not in drop} | current | late | {"presupuesto": _budget(v["presupuesto_pct"])})


ADAPTERS = {"teoremas": teoremas, "reciprocidad": reciprocidad, "regiones-fet": regiones_fet, "caracteristica-fet": caracteristica_fet, "limites-soa": limites_soa,
            "convencion-rms-pico": convencion, "calibracion-patron": calibracion, "trazabilidad-metrologica": trazabilidad}

__all__ = ["ADAPTERS"]
