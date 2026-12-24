# SPDX-License-Identifier: MIT
"""«Al documento» en «Caché y páginas» y en «Segmentación»."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote, Step

from .note_parts import some, tiles


def _pick(rows: list[dict], key: str) -> str:
    return next((r["text"] for r in rows if r["id"] == str(key)), str(key))


def _cache(a: dict, v: dict) -> LabNote:
    c = a["cache"]
    return LabNote("Accesos a una caché", "Lógica digital, caché", data=(("Tamaño (bytes)", c["size"]), ("Bytes por línea", c["line"]), ("Vías", _pick(c["allWays"], c["ways"])), ("Bits de dirección", c["bits"]), ("En cada dirección hay", _pick(c["units"], c["unit"])),
                                                                        *((("Se echa", _pick(c["policies"], c["policy"])),) if v["ways"] > 1 else ()), ("La memoria se escribe", _pick(c["writes"], c["write"])), ("Al fallar una escritura", "se trae la línea" if c["allocate"] else "no se trae la línea"),
                                                                        *((("Caché víctima", _pick(c["victims"], c["victim"])),) if c["victim"] != "0" else ()), ("Mirar la caché", a["times"]["hit"]), ("Traer una línea", a["times"]["miss"]), *((("Cambiar con la víctima", a["times"]["swap"]),) if c["victim"] != "0" else ())),
                   results=(*tiles(v["facts"]), *((("Tiempo medio", v["average"]),) if v["average"] else ())),
                   tables=(*some("Todos los accesos", ["", "Dirección", "Etiqueta", v["setName"], "Resultado", "Echa"], v["rows"]), *some("Los mismos accesos con otras vías", ["Vías", "Fallos" if c["victim"] == "0" else "A la memoria", "De media"], v["others"]), *some("Y con otra víctima", ["Líneas", "A la memoria", "De media"], v["rescued"])),
                   remarks=tuple(t for t in (v["traffic"], v["storage"]) if t))


def _space(a: dict, v: dict) -> LabNote:
    s, t = a["space"], a["times"]
    return LabNote("De direcciones virtuales a reales", "Lógica digital, memoria virtual", data=(("Bytes por página", s["page"]), ("Bits virtuales", s["virtual"]), ("Bits reales", s["physical"]), ("Sitios en la TLB", s["tlb"]), ("De la TLB se echa", _pick(a["cache"]["policies"], s["policy"])),
                                                                                                ("Tabla de páginas", s["table"]), ("Mirar la TLB", t["tlb"]), ("Ir a la memoria", t["memory"])),
                   results=(*tiles(v["facts"]), *((("Tiempo medio", v["average"]),) if v["average"] else ())), tables=some("Todos los accesos", ["Virtual", "Página", "En la TLB", "Marco", "Real"], v["rows"]),
                   remarks=tuple(x for x in (v.get("size", ""), v.get("levels", "")) if x))


def _swap(a: dict, v: dict) -> LabNote:
    s, steps = a["swap"], v["columns"]
    film = [[f"Marco {i + 1}", *(c["frames"][i]["text"] for c in steps)] for i in range(len(steps[0]["frames"]))]
    # una hoja no da para más de unas 20 columnas
    parts = [range(k, min(k + 20, len(steps))) for k in range(0, len(steps), 20)]
    tables = [t for p in parts for t in some("Paso a paso" + (f", del {p[0] + 1} al {p[-1] + 1}" if len(parts) > 1 else ""), ["Página", *(steps[k]["page"] for k in p)], [*([row[0], *(row[k + 1] for k in p)] for row in film), ["Fallo", *("F" if steps[k]["fault"] else "" for k in p)]])]
    return LabNote("Qué página se quita", "Lógica digital, memoria virtual", data=(("Páginas pedidas", s["refs"]), ("Marcos", s["frames"]), ("Se quita", _pick(s["rules"], s["rule"]))),
                   results=(("Fallos", f"{v['faults']} en {v['total']} peticiones"),), tables=(*tables, *some("Fallos con otros marcos y otras normas", v["heads"], v["table"])), remarks=(v["odd"],) if v["odd"] else ())


def _memory(b, _data) -> LabNote | None:
    a = b.ask
    make = {"cache": _cache, "space": _space, "swap": _swap}.get(a["part"])
    v = getattr(b, a["part"]) if make else {"ready": False}
    return make(a, v) if v["ready"] and not a["wrong"] else None


def _pipe(b, _data) -> LabNote | None:
    a, v = b.ask, b.view
    if not v["ready"] or a["wrong"]:
        return None
    given = (("Adelantar resultados", "sí" if a["forward"] else "no"), *((("Hasta MEM, para sw", "sí" if a["late"] else "no"),) if a["forward"] else (("Escribir y leer un registro en el mismo ciclo", "sí" if a["same"] else "no"),)),
             ("Se sabe si salta en", _pick(a["wheres"], a["where"])), ("Mientras", _pick(a["guesses"], a["guess"])))
    # el dibujo, a máquina: cada etapa ocupa lo mismo y así caben bastantes ciclos
    long = min(26, max((len(r["text"]) for r in v["rows"]), default=0))
    words = {"·": "esp", "×": "×", "…": "…"}
    lines = [" " * long + "".join(f"{k:>4}" for k in range(1, v["cycles"] + 1))]
    lines += [f"{r['text'][:long]:<{long}}" + "    " * (r["from"] - 1) + "".join(f"{words.get(c, c):>4}" for c in r["cells"]) for r in v["rows"]]
    film = "\n".join(lines) if len(lines[0]) <= 88 else ""
    return LabNote("Un programa, etapa a etapa", "Lógica digital, segmentación", data=given, results=(*tiles(v["facts"]), ("Registros al acabar", v["regs"] or "ninguno cambia"), *((("Memoria al acabar", v["cells"]),) if v["cells"] else ())),
                   listings=(("El programa", a["text"]), ("Etapa a etapa (esp: espera; ×: anulada)", film)),
                   tables=(*some("En otros procesadores", ["", "Ciclos", "CPI"], v["others"]), *some("Quién depende de quién", ["Dependencia", "Dónde"], [[n["kind"], n["text"]] for n in v["needs"]])),
                   steps=tuple(Step(title, tuple(said)) for title, said in b.reasons()),
                   remarks=tuple(t for t in (v["few"], v["lap"], "" if film else "El dibujo etapa a etapa no cabe en una hoja: son demasiados ciclos.") if t))


SOURCES = {"logiccache": _memory, "logicpipe": _pipe}

__all__ = ["SOURCES"]
