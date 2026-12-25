# SPDX-License-Identifier: MIT
"""«Transformar» › «Modelo de clase»: los transistores con V_BE = 0,7 V, β y V_CE,sat, y los diodos con su caída fija.

Se supone el estado de cada pieza, se cambia por fuentes, se resuelve y se mira si la suposición se cumple. Las sustituciones,
los números y las condiciones son de ``circuits.tramos_bjt``."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

from academic_core.application import circuit_rig as G
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_rig import RigError
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero

NAMES = {"CORTE": "cortado", "ACTIVA": "en activa", "SATURACION": "saturado", "ON": "conduce", "OFF": "cortado", "BRK": "en ruptura"}
#: (clave, rótulo, unidad, de partida)
NUMBERS = (("beta", "β", "", ""), ("vbe", "V_BE", "V", "0.7"), ("vce", "V_CE,sat", "V", "0.2"), ("vd", "V_D", "V", "0.7"))
_MOST_SWEPT = 250
_MOST = 2000                                                               # combinaciones que se prueban sin esperar demasiado


def amount(v: Fraction | None, unit: str) -> str:
    if v is None:
        return "—"
    d = G.Decimal(v.numerator) / G.Decimal(v.denominator)
    return f"{numero(d)} V" if unit == "V" and G.Decimal("0.1") <= abs(d) < 1 else magnitud(d, unit)     # 0,7 V, no 700 mV


def _plain(v: Fraction) -> str:
    return numero(G.Decimal(v.numerator) / G.Decimal(v.denominator))


def _fraction(text: str, what: str, zero: bool = False) -> Fraction:
    v = G.number(text, what)
    if v < 0 or (v == 0 and not zero):
        raise RigError(f"{what} tiene que ser mayor que cero" if not zero else f"{what} no puede ser negativa")
    return Fraction(v)


def still(r: G.Rig) -> list[K.Line]:
    """El circuito en continua, sin contarlo: condensadores fuera, bobinas en corto y sin las fuentes que solo unía un condensador."""
    left = [replace(x, ref=f"V_{x.ref}", kind="V", tail="0") if x.kind == "L" else x for x in r.lines if x.kind != "C"]
    return [x for x in left if x.kind != "V" or not _alone(x, left)]


def _quiet(t) -> list[K.Line]:
    """El circuito en continua: sin condensadores y con las bobinas en corto."""
    left = []
    for x in t.r.lines:
        if x.kind == "C":
            t.add(f"{x.ref}: abierto", "En continua, por un condensador ya cargado no pasa corriente.", ref=x.ref, was="condensador", becomes="abierto", rule="TR-DC-1", sub={"kind": "open", "value": "abierto"}, quiz="open")
        elif x.kind == "L":
            t.add(f"{x.ref}: un cable", "En continua la corriente no cambia, y una bobina con corriente constante no tiene tensión.", ref=x.ref, was="bobina", becomes="un cable", rule="TR-DC-2", sub={"kind": "short", "value": "cable"}, quiz="short")
            left.append(replace(x, ref=f"V_{x.ref}", kind="V", tail="0"))
        else:
            left.append(x)
    alive = [x for x in left if not (x.kind == "V" and "ac" in x.tail.lower().split() and _alone(x, left))]    # la señal, si solo la unía un condensador
    return alive


def _alone(x: K.Line, lines: list[K.Line]) -> bool:
    return any(not K.is_ground(n) and sum(n in y.nodes for y in lines) == 1 for n in x.nodes)


def models_of(circuit, name, written: dict) -> tuple[dict, dict, dict]:
    """``(modelos, β de cada transistor, lo que se ha usado)``; β, si no se escribe, la de cada transistor."""
    from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
    from academic_core.domain.circuits.circuits.tramos_bjt import ModeloBJTTramos
    asked = {k: str(written.get(k, "") or start) for k, _n, _u, start in NUMBERS}
    vbe, vce, vd = (_fraction(asked[k], n, True) for k, n in (("vbe", "V_BE"), ("vce", "V_CE,sat"), ("vd", "V_D")))
    if vce > vbe:
        raise RigError("V_CE,sat no puede ser mayor que V_BE")
    beta = _fraction(asked["beta"], "β") if asked["beta"] else None
    out, betas = {}, {}
    for c in circuit.components:
        kind, ref = c.type.upper(), c.ref
        if kind == "Q":
            betas[name(ref)] = beta or Fraction(c.parameters["Bf"].value)
            out[ref] = ModeloBJTTramos(ref, beta=betas[name(ref)], vbe_on=vbe, vce_sat=vce, polaridad=c.parameters["polarity"])
        elif kind == "D":
            bv = (c.metadata.get("spice_model") or {}).get("BV")               # la nominal; el motor guarda otra, corregida para la exponencial
            out[ref] = ModeloDiodo(ref, kind="ZENER", vgamma=vd, vz=_fraction(bv, "BV")) if bv else ModeloDiodo(ref, kind="VGAMMA", vgamma=vd) if vd else ModeloDiodo(ref, kind="IDEAL", vgamma=Fraction(0))
    return out, betas, asked


def fields(lines: list[K.Line]) -> list[dict]:
    """Los datos que se pueden escribir en ese circuito."""
    diodes = any(x.kind == "D" for x in lines)
    return [{"id": k, "name": n, "unit": u} for k, n, u, _s in NUMBERS if k != "vd" or diodes]


def of_whom(betas: dict, asked: dict) -> str:
    return "" if asked["beta"] else "Con β en blanco se usa la del modelo: " + ", ".join(f"{r}, {_plain(b)}" for r, b in betas.items()) + "."


def _need(said: str, model, state: str, value: Fraction | None) -> tuple[str, str]:
    """(lo que sale, lo que tiene que cumplir), con palabras de clase."""
    def back(limit) -> Fraction | None:
        return None if value is None else Fraction(limit) - value
    if said == "I_B":
        return f"I_B = {amount(value, 'A')}", "I_B ≥ 0"
    if said == "I_C":
        return f"I_C = {amount(value, 'A')}", "I_C ≥ 0"
    if said.startswith("V_CE"):
        v = None if value is None else value + Fraction(model.vce_sat)
        return f"V_CE = {amount(v, 'V')}", f"V_CE ≥ {amount(Fraction(model.vce_sat), 'V')}"
    if said.startswith("V_BE"):
        return f"V_BE = {amount(back(model.vbe_on), 'V')}", f"V_BE ≤ {amount(Fraction(model.vbe_on), 'V')}"
    if said.startswith("V_BC"):
        return f"V_BC = {amount(back(model.vbc_umbral), 'V')}", f"V_BC ≤ {amount(model.vbc_umbral, 'V')}"
    if said.startswith("β"):
        return f"β·I_B − I_C = {amount(value, 'A')}", "I_C ≤ β·I_B"
    if said.startswith("Vγ"):
        return f"V = {amount(back(model.vgamma), 'V')}", f"V ≤ {amount(Fraction(model.vgamma), 'V')}"
    if said.startswith("V(A)"):
        return f"V = {amount(None if value is None else value - model.vz, 'V')}", f"V ≥ −{amount(Fraction(model.vz), 'V')}"
    return (f"I = {amount(value, 'A')}", "I ≥ 0") if state == "ON" else (f"I inversa = {amount(value, 'A')}", "I inversa ≥ 0")


def _swap(t, ref: str, model, state: str) -> None:
    """Cuenta por qué se cambia la pieza en ese estado."""
    if hasattr(model, "beta"):
        p, vbe, vce = model.polaridad == "PNP", amount(Fraction(model.vbe_on), "V"), amount(Fraction(model.vce_sat), "V")
        be, ce = ("V_EB", "V_EC") if p else ("V_BE", "V_CE")
        gain = f"{_plain(model.beta)}·I_B"
        sub = {"kind": "model", "form": {"CORTE": "cut", "ACTIVA": "active", "SATURACION": "sat"}[state], "vbe": vbe, "vce": vce, "gain": gain, "p": p}
        text, why = {"CORTE": ("tres terminales sueltos", "Se supone cortado: la unión de emisor no llega a conducir y no pasa ninguna corriente."),
                     "ACTIVA": (f"{be} = {vbe} e I_C = {gain}", "Se supone en activa: la unión de emisor conduce con su caída de siempre y el colector lleva β veces la corriente de base."),
                     "SATURACION": (f"{be} = {vbe} y {ce} = {vce}", "Se supone saturado: conducen las dos uniones. El colector ya no sigue a la base: su corriente la pone el circuito.")}[state]
        t.add(f"{ref}: {NAMES[state]}", why, ref=ref, was="transistor bipolar", becomes=text, rule="TR-PW-2", sub=sub)
        return
    drop = amount(Fraction(model.vgamma), "V")
    sub, text, why = {"ON": ({"kind": "two", "as": "V", "name": f"V_D ({ref})", "value": drop}, f"una fuente de {drop}", "Se supone que conduce: en conducción cae siempre casi lo mismo."),
                      "OFF": ({"kind": "open", "value": "cortado"}, "abierto", "Se supone cortado: no deja pasar corriente."),
                      "BRK": ({"kind": "two", "as": "V", "name": f"−V_Z ({ref})", "value": f"−{amount(Fraction(model.vz), 'V')}"}, f"una fuente de {amount(Fraction(model.vz), 'V')} al revés", "Se supone en ruptura: el zéner mantiene su tensión en inversa.")}[state]
    t.add(f"{ref}: {NAMES[state]}", why, ref=ref, was="diodo", becomes=text, rule="TR-PW-2", sub=sub)


def tell(t) -> None:
    from academic_core.application.circuit_transform import Step, _rows_of
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente, _estados_de
    from academic_core.domain.circuits.circuits.tramos_bjt import estados_bjt, prueba_estado, solve_piecewise_bjt
    lines = _quiet(t)
    t.rig = G.load(t.r, [], text=K.write(lines, t.r.extra))
    t.back = {v.upper(): k for k, v in t.rig.renamed.items()}
    circuit = t.rig.circuit
    models, betas, asked = models_of(circuit, t.ref, t.asked)
    t.story.choices |= {"numbers": fields(t.r.lines), "beta": of_whom(betas, asked)}
    t.story.asked |= asked
    states = {t.ref(r): (estados_bjt(m) if hasattr(m, "beta") else _estados_de(m)) for r, m in models.items()}
    t.story.choices["pieces"] = [{"ref": r, "rows": [{"id": "", "text": "Que lo busque"}, *({"id": s, "text": NAMES[s][0].upper() + NAMES[s][1:]} for s in there)]} for r, there in states.items()]
    chosen = {r: s for r, s in (t.asked.get("states") or {}).items() if s in states.get(r, ())}
    t.story.asked["chosen"] = chosen
    many = 1
    for there in states.values():
        many *= len(there)
    found = None
    if set(chosen) != set(states):
        if many > _MOST:
            raise RigError(f"Hay {many} combinaciones de estados, demasiadas para probarlas todas: di tú cómo está cada pieza")
        try:
            found = solve_piecewise_bjt(circuit, models)
        except ModeloInconsistente as exc:
            raise RigError("Ninguna combinación de estados se cumple: con el colector y el emisor al revés haría falta la β inversa, o hay fuentes que se contradicen") from exc
    guess = {t.ref(r): s for r, s in found.estados.items()} if found else {}
    guess |= chosen
    engine = {t.ref(r).upper(): r for r in models}
    for r in states:
        _swap(t, r, models[engine[r.upper()]], guess[r])
    try:
        tried = prueba_estado(circuit, models, {engine[r.upper()]: s for r, s in guess.items()})
    except ModeloInconsistente as exc:
        raise RigError("Con esa suposición el circuito no tiene solución: quedan fuentes enfrentadas o una parte al aire. Prueba otro estado") from exc
    good = tried.vale
    volts = {n: amount(v, "V") for n, v in tried.tensiones.items() if not K.is_ground(n)}
    t.story.steps.append(Step("Se resuelve y se comprueba", "Todo lo supuesto se cumple." if good else "Algo de lo supuesto no se cumple: hay que cambiar ese estado y repetir.", subs=dict(t.subs), volts=volts))
    by_ref = {r.upper(): m for r, m in models.items()}
    rows = []
    for r, said, value in tried.condiciones:
        out, need = _need(said, by_ref[r], tried.estados[r], value)
        if getattr(by_ref[r], "polaridad", "") == "PNP":
            out, need = (x.replace("V_CE", "V_EC").replace("V_BE", "V_EB").replace("V_BC", "V_CB") for x in (out, need))
        rows.append([t.ref(r), NAMES[tried.estados[r]], out, need, "—" if value is None else "✓ se cumple" if value >= 0 else "✗ no se cumple"])
    tables = [{"title": "¿Se cumple lo supuesto?", "heads": ["", "Supuesto", "Sale", "Tiene que ser", ""], "rows": rows},
              {"title": "Punto de trabajo" if good else "Lo que saldría", "heads": ["", "I_B", "I_C", "V_BE", "V_CE"],
               "rows": [[t.ref(r), amount(q.ib, "A"), amount(q.ic, "A"), amount(q.vbe, "V"), amount(q.vce, "V")] for r, q in tried.bjt.items()]}]
    if any(m.polaridad == "PNP" for m in models.values() if hasattr(m, "beta")):
        t.story.notes.append("En los PNP, las tensiones de la tabla son V_EB y V_EC, y las corrientes, las que salen por la base y el colector.")
    if found and found.alternativas:
        t.story.notes.append("Hay más de una combinación de estados que se cumple: el circuito tiene varios puntos de trabajo, y se enseña uno.")
    if found and good and not chosen:
        t.story.notes.append("El estado de cada pieza se ha elegido probando combinaciones hasta dar con la que se cumple.")
    if good:
        try:
            real = _rows_of(t.r.after)
            near = [[n, volts[n], magnitud(G.Decimal(str(v)) if not isinstance(v, str) else v, "V") if not isinstance(v, str) else v] for n, v in real["volts"].items() if n in volts]
            tables.append({"title": "Con las ecuaciones exponenciales", "heads": ["Nodo", "Modelo de clase", "Exponencial"], "rows": near})
        except RigError:
            pass
    t.story.result = {"tables": tables, "ok": good}
    for r, there in tried.sustitutas.items():
        ref = t.ref(r)
        for role, name in there.items():
            spice, shown = {"v": (f"V_{ref}", f"V_D ({ref})"), "vb": (f"Vbe_{ref}", f"V_BE ({ref})"), "vc": (f"Vce_{ref}", f"V_CE ({ref})"), "f": (f"F_{ref}", f"β·I_B ({ref})")}[role]
            t.name(name, spice, shown)
    t.final(tried.equivalente)
    t.story.checked = (f"Probadas las {many} combinaciones de estados: solo se cumple esta" if found and not found.alternativas and not chosen else "Las condiciones de cada estado, calculadas por el motor") if good else ""


# --------------------------------------------------------------------------- la salida frente a la entrada

def fits(lines: list[K.Line]) -> bool:
    return any(x.kind == "Q" for x in lines) and not any(x.kind in "MJ" for x in lines)


_ZONES = {**NAMES, "cutoff": "cortado", "triode": "óhmica", "saturation": "saturación"}


def zones(r: G.Rig, ref: str, lo, hi, unit: str, written: dict) -> dict:
    """``{heads, rows, note, fields, asked, beta}``: en qué zona está cada diodo y transistor según lo que vale la fuente ``ref``."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.estados_barrido import estados_en_barrido
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente
    lines = still(r)
    if all(x.ref != ref for x in lines):
        raise RigError(f"{ref} solo está unida por un condensador: en continua no manda en nada")
    rig = G.load(r, [], text=K.write(lines, r.extra))
    back = {v.upper(): k for k, v in rig.renamed.items()}
    models, betas, asked = models_of(rig.circuit, lambda engine: back.get(engine.upper(), engine), written)
    s = rig.signs[ref]                                                     # una fuente dibujada al revés va cambiada de signo en el motor
    a, b = (lo, hi) if s > 0 else (-hi, -lo)
    try:
        got = estados_en_barrido(rig.circuit, models, rig.ref(ref), Fraction(a), Fraction(b))
    except (EntradaInvalida, ModeloInconsistente) as exc:
        raise RigError("Con estos modelos no se puede decir en qué zona está cada pieza") from exc
    pieces = [(x, y, e) if s > 0 else (-y, -x, e) for x, y, e in (got.tramos if s > 0 else got.tramos[::-1])]
    refs = [x.ref for x in lines if x.kind in "DQM"]
    names = {x: back.get(x.upper(), x) for _a, _b, e in pieces for x in e}

    def edge(v: Fraction) -> str:
        return amount(Fraction(f"{float(v):.4g}") if abs(v) > Fraction(hi - lo) / 10 ** 5 else Fraction(0), unit)
    rows = [[f"{edge(x)} a {edge(y)}", *({names[k]: _ZONES[v] for k, v in e.items()}.get(ref_, "—") for ref_ in refs)] for x, y, e in pieces]
    seen = [x for x in fields(r.lines) if any(m.kind == "Q" for m in r.lines) or x["id"] == "vd"] if models else []
    return {"heads": [ref, *refs], "rows": rows, "fields": seen, "asked": asked if models else {}, "beta": of_whom(betas, asked) if betas else "",
            "note": f"Resuelto en {got.muestras} valores de {ref}, y cada cambio buscado entre dos de ellos: una zona muy estrecha puede no salir."}


def sweep(r: G.Rig, ref: str, probes: list[str], lo, hi, written: dict) -> dict:
    """La característica por tramos de cada tensión en ``probes`` frente a la fuente ``ref``: sus tramos y, si es un inversor, sus niveles."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.tramos import ModeloInconsistente, _estados_de
    from academic_core.domain.circuits.circuits.tramos_bjt import caracteristica_bjt, consumo_estatico, estados_bjt, fan_out, niveles_logicos
    lines = still(r)
    if all(x.ref != ref for x in lines):
        raise RigError(f"{ref} solo está unida por un condensador: en continua no manda en nada")
    rig = G.load(r, [], text=K.write(lines, r.extra))
    back = {v.upper(): k for k, v in rig.renamed.items()}

    def name(engine: str) -> str:
        return back.get(engine.upper(), engine)
    models, betas, asked = models_of(rig.circuit, name, written)
    many = 1
    for m in models.values():
        many *= len(estados_bjt(m) if hasattr(m, "beta") else _estados_de(m))
    if many > _MOST_SWEPT:
        raise RigError(f"Hay {many} combinaciones de estados: demasiadas para la característica por tramos")
    out = {"curves": [], "tables": [], "kpi": [], "asked": asked, "fields": fields(r.lines), "beta": of_whom(betas, asked), "notes": [], "gate": False}
    for k, probe in enumerate(probes):
        if not probe.startswith("V(") or K.is_ground(probe[2:-1]):
            continue
        try:
            car = caracteristica_bjt(rig.circuit, models, rig.ref(ref), probe[2:-1], Fraction(lo), Fraction(hi))
        except ModeloInconsistente as exc:
            raise RigError("Con el modelo de clase hay un trozo del intervalo en el que ningún estado se cumple") from exc
        if len(probes) > 1 and all(t.pendiente == 0 and t.ordenada == car.tramos[0].ordenada for t in car.tramos):
            continue                                                        # una alimentación: no cambia con la entrada
        pieces = car.tramos
        points = [(pieces[0].desde, pieces[0].salida(pieces[0].desde))]
        for t in pieces:
            for x in (t.desde, t.hasta):
                if (x, t.salida(x)) != points[-1]:
                    points.append((x, t.salida(x)))
        out["curves"].append((probe, k, [tuple(G.Decimal(v.numerator) / G.Decimal(v.denominator) for v in p) for p in points]))
        rows = []
        for t in pieces:
            law = _plain(t.ordenada) if t.pendiente == 0 else f"{_plain(t.pendiente)}·{ref}" + ("" if t.ordenada == 0 else f" {'+' if t.ordenada > 0 else '−'} {_plain(abs(t.ordenada))}")
            rows.append([f"{amount(t.desde, 'V')} … {amount(t.hasta, 'V')}", ", ".join(f"{name(q)} {NAMES[e]}" for q, e in t.estados), law])
        out["tables"].append({"title": f"{probe} por tramos", "heads": [ref, "Estados", f"{probe} (V)"], "rows": rows})
        if car.ambiguos:
            out["notes"].append(f"{probe}: hay entradas con más de un estado posible; se enseña uno de los caminos.")
        try:
            n = niveles_logicos(car)
        except EntradaInvalida:
            continue
        tiles = [("V_OH", n.voh, "salida con un 0 a la entrada"), ("V_OL", n.vol, "salida con un 1 a la entrada"), ("V_IL", n.vil, "hasta aquí, la entrada es un 0"), ("V_IH", n.vih, "desde aquí, la entrada es un 1"),
                 ("NM_L", n.nml, "V_IL − V_OL"), ("NM_H", n.nmh, "V_OH − V_IH")]
        rows = [{"name": f"{x} de {probe}", "value": amount(v, "V"), "note": note} for x, v, note in tiles]
        feeds = [x for x in r.sources if x.kind == "V" and x.ref != ref and r.value(x)]
        out["gate"] = len(feeds) == 1
        if len(feeds) == 1 and written.get("fan"):
            try:
                f = fan_out(rig.circuit, models, rig.ref(ref), probe[2:-1], n, [rig.ref(feeds[0].ref)])
                why = "V_OH baja de V_IH" if "VIH" in f.falla else "V_OL pasa de V_IL"
                rows.append({"name": f"Puertas iguales que mueve {probe}", "value": str(f.n), "note": f"con una más, {why}"})
            except (EntradaInvalida, ModeloInconsistente):
                out["notes"].append(f"{probe}: no se ha podido contar a cuántas puertas iguales puede alimentar.")
        if len(feeds) == 1:
            p = consumo_estatico(rig.circuit, models, rig.ref(feeds[0].ref), rig.ref(ref), n)
            rows += [{"name": f"P de {feeds[0].ref}, entrada {w}", "value": amount(v, "W"), "note": f"con {ref} en {o}"} for w, v, o in (("a 0", p.entrada_baja, "V_OL"), ("a 1", p.entrada_alta, "V_OH"))]
        out["kpi"] += rows
    if not out["curves"]:
        raise RigError(f"Elige la tensión de algún nudo que cambie con {ref} para ver su característica por tramos")
    return out


__all__ = ["NAMES", "NUMBERS", "amount", "fields", "fits", "models_of", "of_whom", "still", "sweep", "tell"]
