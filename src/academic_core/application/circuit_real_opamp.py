# SPDX-License-Identifier: MIT
"""El circuito de «Simular y medir» con op-amps de verdad: hasta dónde llega la salida, el error de offset y el ancho de banda.

Los datos salen de ``opamp_lab.OPAMPS`` (valores típicos de hoja) y se pueden cambiar uno a uno; las cuentas son de ``sintesis_opamp``."""

from __future__ import annotations

import math
from decimal import Decimal
from fractions import Fraction

from academic_core.application import circuit_rig as G
from academic_core.application.circuit_rig import Rig, RigError, number, positive, written
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
from academic_core.domain.circuits.circuits.opamp_lab import OPAMPS, realimentacion_estable

KINDS = "RCLVIOEGFH"                                              # lo que el macromodelo admite: todo lineal
FIELDS = {"op": (("vos", "V_os", "V"), ("ib", "I_b", "A"), ("ios", "I_os", "A"), ("bottom", "la salida va de", "V"), ("top", "a", "V")),
          "ac": (("a0", "A_0", ""), ("gbw", "GBW", "Hz"), ("ro", "R_o", "Ω")),
          "tr": (("bottom", "la salida va de", "V"), ("top", "a", "V"), ("sr", "velocidad máx.", "V/s"), ("gbw", "GBW", "Hz"), ("vos", "V_os", "V"))}
#: el LM358 de la tabla está alimentado con 5 V y masa; los demás, con ±15 V
SINGLE = ("LM358",)
SPLIT = Decimal(1)                                                # dB de diferencia con el ideal que ya se nota


def fits(r: Rig) -> bool:
    return any(x.kind == "O" for x in r.lines) and all(x.kind in KINDS for x in r.lines)


def _data(asked: dict, kind: str) -> tuple[dict, dict]:
    """Los datos del op-amp elegido con lo que se haya cambiado a mano, y cómo se escriben."""
    amp = asked.get("amp") if asked.get("amp") in OPAMPS else "741"
    sheet = OPAMPS[amp]
    base = {k: Decimal(sheet[k]) for k in ("vos", "ib", "ios", "a0", "gbw", "ro", "ri", "sr")}
    base |= {"top": Decimal(sheet["vsat"]), "bottom": Decimal(0) if amp in SINGLE else -Decimal(sheet["vsat"])}
    for key, name, _unit in FIELDS[kind]:
        if asked.get(key):
            what = {"top": "la salida más alta", "bottom": "la salida más baja"}.get(key, name)
            base[key] = positive(asked[key], what) if key in ("a0", "gbw", "sr") else number(asked[key], what)
            if key in ("vos", "ib", "ios", "ro") and base[key] < 0:
                raise RigError(f"{what} se escribe sin signo: el cálculo ya prueba los dos")
    if base["bottom"] >= base["top"]:
        raise RigError("la salida más baja tiene que quedar por debajo de la más alta")
    return base, {"amp": amp, "real": "1"} | {k: written(base[k]) for k, _n, _u in FIELDS[kind]}


def _panel(kind: str, used: dict) -> dict:
    return {"choices": [{"id": k, "text": k} for k in OPAMPS], "amp": used["amp"], "fields": [{"id": i, "name": n, "unit": u} for i, n, u in FIELDS[kind]],
            "table": None, "limits": [], "kpi": [], "notes": []}


def _steady(circuit) -> bool:
    try:
        return realimentacion_estable(circuit)[0]
    except (ValueError, ArithmeticError, InvarianteRota):
        return True                                               # sin polos que mirar no se acusa a nadie


def wild(r: Rig) -> bool:
    """¿Manda la realimentación a la entrada +? Se mira con los diodos y transistores quitados: solo se conducen después."""
    from dataclasses import replace
    if not any(x.kind == "O" for x in r.lines):
        return False
    try:
        return not _steady(G.load(replace(r, lines=[x for x in r.lines if x.kind in KINDS]), []).circuit)
    except RigError:
        return False


WILD = ("Con un op-amp de verdad este circuito no se queda quieto: la salida se va a un extremo u oscila, porque manda la realimentación a la entrada +. "
        "Si no querías un comparador, mira si las entradas + y − están cambiadas.")


def point(r: Rig, asked: dict) -> tuple[dict, dict]:
    """En continua: la salida de cada op-amp con sus topes, el error por el offset y hasta dónde puede ir cada fuente."""
    from academic_core.domain.circuits.circuits import sintesis_opamp as O
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente
    from academic_core.domain.circuits.mna.analysis import dc_equivalent
    d, used = _data(asked, "op")
    panel = _panel("op", used)
    rig = G.load(r, [])
    if not _steady(rig.circuit):
        panel["notes"].append(WILD)
        return panel, used
    still = dc_equivalent(rig.circuit)
    amps = {c.ref: c.pins["o"] for c in still.components if c.type.upper() == "O"}
    names = {v.upper(): k for k, v in rig.renamed.items()}
    try:
        _model, got = O.dc_con_limites(still, d["a0"], vsat=d["top"], vsat_neg=d["bottom"], rin=d["ri"])
        volts = got.solucion.tensiones
    except (EntradaInvalida, ModeloInconsistente, InvarianteRota):
        volts = {}
        panel["notes"].append("Con esos topes no se encuentra un punto de reposo.")
    free = dict(O.dc_con_limites(still, d["a0"], vsat=10 ** 9, vsat_neg=-10 ** 9, rin=d["ri"])[1].solucion.tensiones)
    rows, near = [], (d["top"] - d["bottom"]) * Decimal("1e-9")
    for ref, out in amps.items():
        v = volts.get(out)
        state = "—" if v is None else "pegada arriba" if v >= Fraction(d["top"] - near) else "pegada abajo" if v <= Fraction(d["bottom"] + near) else "en su zona"
        try:
            off = O.offset_opamp(still, out, vos=d["vos"], ib=d["ib"], ios=d["ios"])
            parts = {k: sum(abs(c) * off.valores[q] for q, c in off.coeficientes.items() if q[1] == k) for k in ("vos", "ib", "ios")}
            top = max(parts, key=parts.get)
            error = [f"± {magnitud(off.peor, 'V')}", {"vos": "V_os", "ib": "I_b", "ios": "I_os"}[top] if off.peor else "—"]
        except EntradaInvalida:
            error = ["sin límite", "acaba pegada a un tope"]
        rows.append([names.get(ref.upper(), ref), magnitud(free[out], "V"), "—" if v is None else magnitud(v, "V"), state, *error])
    panel["table"] = {"heads": ["Op-amp", "Sin topes", "Con topes", "La salida está", "Error por offset", "Manda"], "rows": rows}
    stuck = [row[0] for row in rows if row[3].startswith("pegada")]
    if stuck:
        panel["notes"].append(f"{' y '.join(stuck)} ya no amplifica: la salida no puede pasar de su tope, y lo que cuelga de ella tampoco vale lo ideal.")
    for x in r.sources:
        try:
            span = O.rango_lineal(still, rig.ref(x.ref), vsat=d["top"], vsat_neg=d["bottom"])
        except (EntradaInvalida, ModeloInconsistente, InvarianteRota):
            continue
        lo, hi = span.minimo, span.maximo
        if rig.signs[x.ref] < 0:
            lo, hi = None if hi is None else -hi, None if lo is None else -lo
        unit = G.UNITS[x.kind]
        text = "cualquier valor" if lo is None and hi is None else f"hasta {magnitud(hi, unit)}" if lo is None else f"desde {magnitud(lo, unit)}" if hi is None else \
            f"de {magnitud(lo, unit)} a {magnitud(hi, unit)}"
        panel["limits"].append({"name": x.ref, "value": text, "note": "sin que ningún op-amp llegue a su tope, con lo demás como está"})
    panel["notes"].append("El error es el peor caso, con los tres sumando a la vez. Datos típicos de la hoja: mira la de tu integrado"
                          + (", y el tope depende de la carga y de la alimentación (aquí, 5 V y masa)." if used["amp"] in SINGLE else ", y el tope depende de la carga y de la alimentación (aquí, ±15 V)."))
    return panel, used


def bode(r: Rig, asked: dict, rig: G.Loaded, base: dict, outs: list, ideal: list) -> tuple[dict, dict, list]:
    """La misma respuesta con el op-amp de un polo. ``base``: lo pedido al motor; ``outs``: ``(k, sonda, nodo)``; ``ideal``: sus curvas."""
    from academic_core.domain.circuits.circuits.sintesis_opamp import con_opamp_real
    d, used = _data(asked, "ac")
    panel = _panel("ac", used)
    if not _steady(rig.circuit):
        panel["notes"].append(WILD)
        return panel, used, []
    gbw = d["gbw"] * Decimal(repr(2 * math.pi))
    real, _exact, _new = con_opamp_real(rig.circuit, d["a0"], gbw, rin=d["ri"], rout=d["ro"] or None)
    curves = []
    for (k, p, node), before in zip(outs, ideal, strict=True):
        res = G.execute(real, "AC", {**base, "salida": node})
        xs, ys = [q[0] for q in res.puntos], [q[1] for q in res.puntos]
        curves.append((p, k, xs, ys))
        apart = next((i for i, (a, b) in enumerate(zip(ys, before.y, strict=True)) if abs(a - b) > SPLIT), None)
        cut = res.medidas["cortes"].get("superior")
        panel["kpi"].append({"name": p, "probe": k, "value": "Como el ideal" if apart is None else "Distinto desde el principio" if apart == 0 else f"Como el ideal hasta {magnitud(xs[apart - 1], 'Hz')}",
                             "note": "menos de 1 dB de diferencia" + (f" · f_c superior {magnitud(cut, 'Hz')}" if cut is not None else "")})
    rate = Decimal(OPAMPS[used["amp"]]["sr"])
    panel["notes"].append("Op-amp de un solo polo, con su resistencia de salida: vale para señales pequeñas. "
                          f"El {used['amp']} no mueve la salida a más de {written(rate / 10 ** 6).replace('.', ',') if rate >= 10 ** 6 else str(rate.normalize() / 10 ** 6).replace('.', ',')} V/µs: con 1 V de pico a la salida aguanta sin deformar hasta "
                          f"{magnitud(float(rate) / (2 * math.pi), 'Hz')}, y con 10 V, diez veces menos.")
    return panel, used, curves


def lab_notes(r: Rig) -> list[str]:
    """Lo que hay que saber en el laboratorio virtual cuando el op-amp ideal no vale."""
    if not wild(r):
        return []
    if r.sources:
        return ["Manda la realimentación a la entrada +: con señal, el op-amp es un 741 típico con ±15 V, no el ideal."]
    return ["Este circuito oscila solo y aquí sale quieto, porque se usa el op-amp ideal. El transitorio de «Simular y medir» lo enseña."]


def moving(r: Rig, asked: dict) -> tuple[Rig, dict, dict]:
    """Para el transitorio: el circuito con el macromodelo de cada op-amp, el panel con sus datos y lo que se ha usado."""
    from academic_core.application.circuit_opamp_swing import swap
    d, used = _data(asked, "tr")
    panel = _panel("tr", used)
    panel["span"] = float((d["top"] - d["bottom"]) / d["sr"])      # lo que tarda en ir de un tope al otro
    panel["notes"].append(f"De un tope al otro tarda {magnitud(panel['span'], 's')}. Datos típicos de la hoja; no entran la corriente de entrada, el límite de corriente de salida "
                          "ni lo que tarda en salir del tope.")
    return swap(r, d), panel, used


__all__ = ["FIELDS", "bode", "fits", "lab_notes", "moving", "point", "wild"]
