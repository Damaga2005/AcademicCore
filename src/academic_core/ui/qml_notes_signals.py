# SPDX-License-Identifier: MIT
"""«Al documento» en Señales y Sistemas: lo que enseña cada pantalla, sin volver a calcular nada."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Step, Table

from .note_parts import pictures_of, table, tiles

LAB = "Señales y Sistemas"


def _steps(*groups) -> tuple[Step, ...]:
    """(rótulo, filas {title, text}) de cada bloque; con rótulo, se antepone al título, que se deja como está: «H(F)» no es «h(F)»."""
    return tuple(Step(f"{head}. {r['title']}" if head else r["title"], (r["text"],)) for head, rows in groups for r in rows)


def _said(*groups) -> tuple[Step, ...]:
    """(rótulo, frases)."""
    return tuple(Step(head, tuple(lines)) for head, lines in groups if lines)


def _tables(*groups) -> tuple[Table, ...]:
    return tuple(table(*g) for g in groups if g[2])


def _note(v: dict, title: str, **parts) -> LabNote | None:
    if not v["ready"] or v["error"]:
        return None
    return LabNote(title, LAB, results=(*tiles(v["kpi"]), *parts.pop("more", ())), checks=tuple((bool(c["ok"]), c["text"] + (f": {c['detail']}" if c["detail"] else "")) for c in v["checks"]), remarks=tuple(v["notes"]), **parts)


def _name(rows, key: str) -> str:
    return next((r["text"] for r in rows if r["id"] == key), key)


def _fourier(b, _data) -> LabNote | None:
    v = b.view
    data = [("Base x_b(t)" if v["period"] else "Señal x(t)", v["signal"]), ("Periodo T", f"{v['period']} {v['unit']}" if v["period"] else ""), ("Unidad de t", v["unit"])]
    if v["filter"] != "none":
        data += [("Filtro", _name(v["filters"], v["filter"])), ("Desde" if v["two"] else "Corte", f"{v['low']} {v['frequency']}"), ("Hasta", f"{v['high']} {v['frequency']}" if v["two"] else "")]
    return _note(v, "Serie de Fourier" if v["periodic"] else "Transformada de Fourier", data=tuple(data),
                 tables=_tables(("Por tramos", ["Tramo", "x(t)"], v["pieces"]), ("Coeficientes", ["k", f"f ({v['frequency']})", "|a_k|", "Fase", "a_k", "Potencia hasta k"], v["table"])),
                 steps=_steps(("", v["transform"]), ("", v["series"]), ("Potencia" if v["periodic"] else "Energía y potencia", v["power"]), ("Autocorrelación", v["correlation"]), ("Suma parcial", v["partial"]), ("Filtro", v["filtered"])),
                 pictures=pictures_of(("La señal", b.signal, b.marks["x"]), (f"Espectro: {_name(v['views'], v['view'])}", b.spectrum, b.marks["spectrum"]), ("Autocorrelación", b.correlation, None), ("A la salida del filtro", b.output, None)))


def _overlap(b, _data) -> LabNote | None:
    v = b.view
    kind = "circular, con la DFT"
    return _note(v, "Correlación" if v["corr"] else "Convolución", data=((v["names"][0], v["first"]), (v["names"][1], v["second"]), *([("N de la DFT", v["points"])] if v["points"] else [])),
                 tables=_tables(("Por tramos", ["Tramo", "Solape", "Expresión"] if v["overlap"] else ["Tramo", "Expresión"], v["pieces"]), ("Sumando copias desplazadas", v["copies"][0] if v["copies"] else [], v["copies"][1:])),
                 steps=_steps(("", v["samples"]), (f"En {v['kind']} = {v['nowText']}", v["steps"]), ("", v["facts"]), (f"{'Correlación' if v['corr'] else 'Convolución'} {kind}", v["circular"])),
                 pictures=pictures_of((f"Las dos señales en {v['kind']} = {v['nowText']}", b.both, b.marks["both"]), ("Su producto", b.product, b.marks["product"]), ("El resultado", b.result, b.marks["y"]), (f"La {kind}", b.circular, b.marks["circular"])))


_DFT = {"text": "x[n]", "L": "Muestras, L", "N": "N de la DFT", "window": "Ventana", "peaks": "Picos: k y |Y|", "zeros": "Un cero, en k", "nth": "Es el cero número", "model": "Qué hay delante", "tone": "Tono",
        "dk": "De un máximo a otro, Δk", "high": "Máximo de |Y|", "low": "Mínimo de |Y|", "start": "En k = 0 hay un", "kind": "Tipo"}


def _dft(b, _data) -> LabNote | None:
    v, t = b.view, b.view["texts"]
    data = [(name, _name(v["choices"].get(k, ()), t[k]) if t[k] else "") for k, name in _DFT.items() if k in t]
    return _note(v, {"make": "DFT de una señal", "read": "Leer una DFT", "echo": "Un eco visto en la DFT"}[v["mode"]], data=(*data, ("f_m", f"{t['fm']} {t['unit']}" if t["fm"] else "")),
                 tables=_tables(("", v["heads"], v["table"])), steps=_steps(("", v["steps"])),        # los X[k] uno a uno son hasta miles de filas: ya están en la gráfica
                 pictures=pictures_of(("Módulo de la DFT", b.spectrum, b.marks["dft"]), ("Las muestras", b.signal, b.marks["signal"])))


def _filter(b, _data) -> LabNote | None:
    v, t = b.view, b.view["texts"]
    f = "Hz" if t["fm"] else "en F"
    many = "s" if v["double"] else ""
    asked = (("Tipo", _name(v["choices"]["kind"], t["kind"])), (f"Borde{many} de paso ({f})", t["keep"]), (f"Borde{many} atenuado{many} ({f})", t["stop"]), ("Rizado de paso (dB)", t["rp"]), ("Atenuación (dB)", t["rs"]), ("f_m (Hz)", t["fm"]),
             ("Técnica", _name(v["choices"]["method"], t["method"])), ("Orden" if v["iir"] else "Longitud L", t["size"]), ("Coeficientes", _name(v["choices"]["bits"], t["bits"])), (f"Tonos ({f})", t["tones"]))
    return _note(v, "Diseño de un filtro digital", data=asked,
                 tables=_tables(("Con cada técnica", ["Técnica", "Tamaño", "Rizado", "Atenúa", "Productos", "Retardo (muestras)"], [c["cells"] for c in v["compare"]]), ("Lo que les hace a los tonos", ["Tono", "|H|", "En dB", "Fase", "Retardo"], v["tones"]),
                                ("Coeficientes, en secciones de segundo orden" if v["iir"] else "Coeficientes h[n]", v["heads"], v["coefficients"]), ("Con coeficientes redondeados", ["Bits", "Rizado", "Atenúa", "¿Cumple?"], v["bits"])),
                 steps=_steps(("", v["steps"])), pictures=pictures_of((_name(v["views"], v["view"]), b.shown, b.marks["shown"]), ("Polos y ceros", b.roots, b.marks["roots"])))


_CHANNEL = {"many": (("fm", "f_m", True), ("guard", "Guarda", True), ("cut", "Filtro previo B'", True), ("tones", "Tonos de prueba", True), ("N", "N de la DFT", False), ("L", "Muestras, L", False)),
            "tones": (("text", "x(t)", False), ("fm", "f_m", True)), "band": (("lo", "Desde", True), ("hi", "Hasta", True), ("fm", "f_m", True)),
            "turns": (("count", "Señales", False), ("B", "B de cada una", True), ("fm", "f_m de cada una", True), ("bits", "Bits por muestra", False), ("extra", "Ranuras de más", False))}


def _channel(b, _data) -> LabNote | None:
    v, t, mode = b.view, b.view["texts"], b.view["mode"]
    many = mode == "many"
    data = [(name, f"{t[k]} {t['unit']}" if unit and t[k] else t[k]) for k, name, unit in _CHANNEL[mode]]
    if "dac" in t:
        data.append(("Para volver a t", _name(v["dacs"], t["dac"])))
    signals = [[r["name"], r["width"], _name(v["kinds"], r["kind"]), r["carrier"] or "—", r["level"]] for r in v["rows"]] if many else []
    again = {"many": f"Recuperar {v['rows'][v['pick']]['name']}", "tones": "Volver a t", "band": "Filtros", "turns": "En el receptor"}[mode]
    return _note(v, {"many": "Varias señales en un canal", "tones": "Muestrear una suma de tonos", "band": "Muestrear una banda", "turns": "Señales por turnos (TDM)"}[mode], data=tuple(data),
                 tables=_tables(("Las señales", ["Señal", f"Ancho ({t['unit']})", "Modulación", f"Portadora dada ({t['unit']})", "Nivel"], signals), ("Lo que sale" if many else "", v["heads"], v["table"]), ("Los tonos de prueba en la DFT", ["Señal", "F", "k", "Teoría", "|Y[k]|"], v["lines"])),
                 steps=_steps(("", v["steps"]), (again, v["back"])),
                 pictures=pictures_of(({"turns": "La trama"}.get(mode, "Espectro"), b.bands, b.marks["bands"]), ("En el tiempo", b.time, b.marks["time"]), ("Los tonos, antes y después", b.lines, b.marks["lines"]), ("La DFT", b.dft, None)))


def _discrete(b, _data) -> LabNote | None:
    v = b.view
    return _note(v, "Sistema discreto", about=v["form"], data=(("Sistema", v["system"]), ("Entrada x[n]", v["entry"]), ("Frecuencia de muestreo", f"{v['rate']} Hz" if v["rate"] else "")), more=tuple((f["name"], f["text"]) for f in v["formulas"]),
                 tables=_tables(("Propiedades", ["Propiedad", "", "Por qué"], [[p["name"], p["answer"], p["why"]] for p in v["properties"]]), ("Polos y ceros", ["", "Dónde", "En polar", "Veces", "|z| = 1"], v["roots"])),
                 steps=(*_said(("Región de convergencia", v["region"]), ("Respuesta impulsional", v["impulse"])), *_steps(("Frecuencia", v["frequency"]), ("Salida", v["output"]), ("Sistema inverso", v["inverse"]))),
                 pictures=pictures_of(("Polos y ceros", b.roots, b.marks["roots"]), (_name(v["times"], v["time"]), b.times, b.marks["time"]), (_name(v["views"], v["view"]), b.response, None), ("Salida y[n]", b.output, b.marks["out"])))


SOURCES = {"fou": _fourier, "conv": _overlap, "dft": _dft, "spec": _filter, "mux": _channel, "dsys": _discrete}

__all__ = ["SOURCES"]
