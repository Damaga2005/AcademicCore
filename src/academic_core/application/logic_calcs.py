# SPDX-License-Identifier: MIT
"""Las calculadoras de «Lógica digital» como las pide una pantalla: qué datos tienen, ejecutarlas y ordenar lo que dan.

Reúne las de ``digital_calc``, ``logic_calcs_hardware`` y ``logic_calcs_electrical``. Las dos que trabajan sobre un circuito dibujado (costes
y retardo) no están: necesitan el editor. Las cuentas a mano son de ``logic_sheets``."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.application import digital_calc as D
from academic_core.application.logic_calcs_electrical import CALCS as ELECTRICAL
from academic_core.application.logic_calcs_hardware import CALCS as HARDWARE
from academic_core.application.logic_sheets import sheets
from academic_core.domain.circuits.circuits.glosario import normaliza
from academic_core.domain.digital.calc.comun import Resultado, entero

#: El orden en que se estudian; lo que quede fuera va detrás.
_ORDER = ("Números", "Enteros con signo", "Multiplicación y división", "Códigos", "Coma fija y flotante", "Detección y corrección", "Lógica y expresiones",
          "Del analógico al digital", "Electrónica de las puertas", "Transmisión y texto", "Tamaños y tiempos", "Memorias y módulos")
CALCS = {c.id: c for c in (*D.CALCULADORAS, *HARDWARE, *ELECTRICAL) if not c.circuito}
GROUPS = tuple((g, tuple(c.id for c in CALCS.values() if str(c.grupo) == g)) for g in sorted({str(c.grupo) for c in CALCS.values()}, key=lambda g: _ORDER.index(g) if g in _ORDER else len(_ORDER)))

#: Lo que se busca y no está en el título.
_ALSO = {"bases": "binario hexadecimal octal decimal cambio de base", "suma_c2": "overflow desbordamiento acarreo ca2 complemento", "codificar": "ca1 ca2 complemento signo magnitud exceso", "decodificar": "ca1 ca2 complemento signo",
         "tabla_rep": "ca1 ca2 complemento", "ieee_cod": "float coma flotante", "ieee_dec": "float coma flotante", "ieee_op": "float coma flotante", "adc": "sar flash aproximaciones sucesivas", "camino": "skew holgura slack metaestabilidad frecuencia",
         "segmentar": "pipeline speedup", "cache": "amat lru fallo", "crc": "redundancia polinomio", "linea": "manchester nrz ami rz", "uart": "rs232 serie baudios", "familias": "ttl cmos lvcmos fan-out fanout margen de ruido", "pullup": "drenador abierto colector i2c resistencia", "niveles": "ttl cmos lvcmos vih vil", "gf2m": "galois cuerpo finito",
         "modulos": "mux multiplexor decodificador expansión", "ampliar": "banco chip select expansión rom ram", "bcd": "aiken exceso 3", "convertir": "nand nor minterms maxterms canónica", "logica": "tautología implicación"}

#: Unidad que lleva un número escrito solo: sin ella el motor lo toma por segundos o hercios.
_UNITS = {("fmax", k): "ns" for k in ("pd_reg", "logica", "setup", "cd_reg", "cd_log", "hold")} | {("bus", "f"): "MHz", ("reloj", "valor"): "MHz", ("reloj", "t_alto"): "ns"}
_POINT = {("fx_op", "a"), ("fx_op", "b")}      # el motor pide aquí el punto
_BARE = re.compile(r"\d+([.,]\d+)?")

#: Datos que solo hacen falta con cierta opción: (calculadora, dato) → (opción, valores).
_WHEN = {("crc", "ancho"): ("preset", ("",)), ("crc", "poli"): ("preset", ("",)), ("fx_op", "x"): ("op", ("/",)), ("linea", "convenio"): ("codigo", ("manchester",)), ("codificar", "k"): ("rep", ("exceso",)),
         ("decodificar", "k"): ("rep", ("exceso",))}
_LABELS = {("convertir", "destino"): "Pasar a", ("paridad_2d", "filas"): "Filas (separadas por /; la última es la de paridad)", ("linea", "relleno"): "Relleno (un 1 tras estos ceros)", ("linea", "convenio"): "Convenio",
           ("gray", "bits"): "Bits (en la lista, cuántos)", ("distancia", "palabras"): "Palabras (dos: su distancia; más: las del código)"}
_OPTIONS = {"nrz": "NRZ", "nrz_l": "NRZ-L", "nrz_i": "NRZ-I", "rz": "RZ", "manchester": "Manchester", "manchester_dif": "Manchester diferencial", "ami": "AMI", "half": "half, 16 bits", "single": "single, 32 bits", "double": "double, 64 bits",
            "quad": "quad, 128 bits", "bfloat16": "bfloat16", "par": "par", "truncar": "truncar"}
_OTHER = "_otro"           # el campo que se abre con «otro» en una lista que admite más


@dataclass
class Result:
    headline: str = ""
    values: list[dict] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)
    sheets: list[dict] = field(default_factory=list)
    waves: list[dict] = field(default_factory=list)          # {name, points, role}
    axes: tuple = ()
    steps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    checked: bool = False
    verdict: str = ""
    error: str = ""
    expression: str = ""                                     # para llevarla a la tabla de verdad


# --------------------------------------------------------------------------- catálogo y formulario

def groups(query: str = "") -> list[dict]:
    words = normaliza(query).split()
    out = []
    for title, tools in GROUPS:
        rows = [{"id": t, "title": str(CALCS[t].titulo)} for t in tools if all(w in normaliza(f"{t} {CALCS[t].titulo} {title} {_ALSO.get(t, '')}") for w in words)]
        if rows:
            out.append({"title": title, "tools": rows})
    return out


def group_of(tool: str) -> str:
    return str(CALCS[tool].grupo)


def _label(tool: str, name: str, label) -> tuple[str, str]:
    return _split(_LABELS.get((tool, name), str(label)))


def usual(tool: str) -> dict[str, str]:
    """El ejemplo, con los decimales con coma."""
    return {c[0]: re.sub(r"^(-?\d+)\.(\d+)$", r"\1,\2", str(c[3])) for c in CALCS[tool].campos}


def _split(label: str) -> tuple[str, str]:
    """«Bits (o n para la lista)» son un nombre y una nota."""
    m = re.fullmatch(r"([^(]+?)\s*\((.*)\)", label)
    return (m[1], m[2]) if m else (label, "")


def form(tool: str, texts: dict[str, str]) -> list[dict]:
    """Los datos que se piden con las opciones ya elegidas."""
    now = usual(tool) | texts
    out = []
    for name, label, kind, default, *more in CALCS[tool].campos:
        need = _WHEN.get((tool, name))
        if need and now[need[0]] not in need[1]:
            continue
        symbol, note = _label(tool, name, label)
        options = [{"id": str(k), "text": _OPTIONS.get(str(k), str(t)) if str(k) == str(t) else str(t)} for k, t in more[0]] if more else []
        shape = {"texto": "text", "entero": "text", "opcion": "choice", "opcion_libre": "choice", "si_no": "switch"}[kind]
        value = now[name]
        if kind == "opcion_libre":
            options.append({"id": _OTHER, "text": "otro…"})
        elif options and value not in {o["id"] for o in options}:
            value = str(default)
        out.append({"name": name, "symbol": symbol, "note": note, "unit": _UNITS.get((tool, name), ""), "kind": shape, "options": options, "value": value, "usual": "", "needed": kind == "entero" or str(default) != "",
                    "wide": len(str(default)) > 24 or shape == "text" and len(value) > 24, "example": usual(tool)[name]})
        if value == _OTHER:
            free = now.get(name + _OTHER, "")
            out.append({"name": name + _OTHER, "symbol": "Otro formato", "note": "eXmY: X bits de exponente, Y de fracción", "unit": "", "kind": "text", "options": [], "value": free, "usual": "e5m10", "needed": True, "wide": False, "example": ""})
    return out


def values(tool: str, texts: dict[str, str]) -> dict:
    """Lo escrito, con el tipo que pide el motor."""
    now = usual(tool) | {k: v.strip() for k, v in texts.items()}
    shown = {f["name"]: f["value"] for f in form(tool, now)}
    out = {}
    for name, label, kind, default, *_ in CALCS[tool].campos:
        text = shown.get(name, str(default))
        if text == _OTHER:
            text = now.get(name + _OTHER, "").strip() or "e5m10"
        unit = _UNITS.get((tool, name), "")
        if kind == "entero":
            out[name] = entero(text, _label(tool, name, label)[0])
        elif kind == "si_no":
            out[name] = text == "True"
        else:
            text = text.replace(",", ".") if (tool, name) in _POINT else text
            out[name] = f"{text}{unit}" if unit and _BARE.fullmatch(text) else text
    return out


# --------------------------------------------------------------------------- resultados

def number(v) -> str:
    """Un número exacto: con coma si acaba pronto; si no, como fracción y con seis cifras."""
    if not isinstance(v, (int, Fraction, Decimal)) or isinstance(v, bool):
        return str(v)
    q = Fraction(v)
    d = q.denominator
    while d % 10 == 0:
        d //= 10
    for p in (2, 5):
        while d % p == 0:
            d //= p
    exact = Decimal(q.numerator) / Decimal(q.denominator)
    if d == 1 and len(format(exact, "f").partition(".")[2]) <= 12:
        text = format(exact.normalize() if exact else Decimal(0), "f")
    else:
        text = f"{exact:.6g}"
    mantissa, e, power = text.partition("e")
    said = mantissa.replace(".", ",") + (" · 10" + str(int(power)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")) if e else "")
    return said.replace("-", "−")


def _tile(name: str, value, note: str = "") -> dict:
    return {"key": name, "name": name, "value": number(value), "note": note}


def _flags(d: dict) -> list[dict]:
    names = {"C": "acarreo que sale del último bit", "V": "desborda en C2", "N": "bit de signo", "Z": "todo ceros"}
    return [_tile("En C2", d["valor"], "" if d["valor"] == d["exacto"] else f"debería ser {number(d['exacto'])}"), _tile("Hexadecimal", "0x" + d["hex"])] + [_tile(k, d[k], n) for k, n in names.items()]


def _float(d: dict) -> list[dict]:
    out = [_tile("Clase", d["clase"])] if "clase" in d else []
    if d.get("banderas"):
        on = [{"overflow": "overflow", "underflow": "underflow", "inexacto": "inexacto", "invalida": "no válida", "div_cero": "división por cero"}.get(k, k) for k, v in d["banderas"].items() if v]
        out.append(_tile("Banderas", ", ".join(on) or "ninguna"))
    if isinstance(d.get("error_relativo"), Fraction):
        out.append(_tile("Error relativo", d["error_relativo"]))
    return out


_TILES: dict[str, Callable[[dict], list[dict]]] = {
    "codificar": lambda d: [_tile("Hexadecimal", "0x" + d["hex"]), _tile("Rango", f"{number(d['rango'][0])} a {number(d['rango'][1])}", "con estos bits")],
    "suma_c2": _flags, "ieee_cod": _float, "ieee_dec": _float, "ieee_op": _float,
    "multiplicar": lambda d: [_tile("Producto", d["producto"])], "dividir": lambda d: [_tile("Cociente", d["cociente"]), _tile("Resto", d["resto"])],
    "coma_fija": lambda d: [_tile("Valor guardado", d["valor"]), _tile("Error", d["error"], "valor − guardado"), _tile("Escalón (LSB)", d["lsb"]), _tile("Rango", f"{number(d['rango'][0])} a {number(d['rango'][1])}", "se sale" if d["satura"] else ""), _tile("Rango dinámico", number(d["rango_dinamico_db"]) + " dB")],
    "fx_op": lambda d: [_tile("Resultado en decimal", d["valor"]), _tile("Exacto", d["exacto"])],
    "formato_fx": lambda d: [_tile("Bits en total", d["n"]), _tile("Enteros", d["enteros"]), _tile("Fraccionarios", d["p"]), _tile("Escalón (LSB)", d["lsb"])],
    "paridad": lambda d: [_tile("Bit de paridad", d["paridad"]), _tile("Palabra que se envía", d["palabra"]), _tile("Si ya traía paridad", "correcta" if d["comprueba"] else "tiene un error")],
    "utf8": lambda d: [_tile("Bytes", len(d["bytes"])), _tile("En decimal", d["decimal"])] if "bytes" in d and "decimal" in d else [],
    "memoria": lambda d: [_tile("Líneas de dirección", d["lineas"]), _tile("Bits", d["bits"]), _tile("Bytes", d["bytes"])],
    "dimensionado": lambda d: [_tile("Binario o Gray", d["binario"], "biestables"), _tile("One-hot", d["one_hot"], "biestables")],
    "lineal": lambda d: [_tile("Distancia mínima", d["d"]), _tile("Detecta", d["detecta"], "errores"), _tile("Corrige", d["corrige"], "errores"), _tile("Perfecto", "sí" if d["perfecto"] else "no"), _tile("MDS", "sí" if d["mds"] else "no")],
    "sindrome": lambda d: [_tile("Síndrome", d["sindrome"])] + ([_tile("Palabra corregida", d["corregida"])] if d["corregida"] else []),
    "cotas": lambda d: [_tile("Singleton", f"d ≤ {d['singleton']}"), _tile("Corrige", d["t"], "errores"), _tile("Esfera", d["esfera"], "palabras")],
    "gf2m": lambda d: [_tile("Orden de α", d["orden"])],
    "adc": lambda d: [_tile("Código", d["codigo"]), _tile("Escalón (LSB)", number(d["lsb"]) + " V"), _tile("Error", number(d["error"]) + " V"), _tile("Ciclos", d["ciclos"], "por conversión" if d["clase"] != "pipeline" else "de latencia; una muestra por ciclo")],
    "camino": lambda d: [_tile("Holgura de setup", number(d["holgura_setup"]) + " ns"), _tile("Holgura de hold", number(d["holgura_hold"]) + " ns"), _tile("Periodo mínimo", number(d["t_min"]) + " ns"), _tile("Frecuencia máxima", number(d["f_max"]) + " MHz"), _tile("Lógica que cabe", number(d["cabe"]) + " ns")],
    "segmentar": lambda d: [_tile("Periodo de reloj", number(d["t_con"]) + " ns"), _tile("Frecuencia", number(d["f"]) + " MHz"), _tile("Ciclos", d["ciclos"]), _tile("Aceleración máxima", d["tope"], "con muchas operaciones")],
    "ampliar": lambda d: [_tile("Chips", d["chips"]), _tile("Por banco", d["ancho"]), _tile("Bancos", d["bancos"]), _tile("Bits de dirección", d["total"], f"{d['chip']} al chip y {d['banco']} al decodificador")],
    "cache": lambda d: [_tile("Aciertos", d["aciertos"]), _tile("Fallos", d["fallos"]), _tile("Tasa de aciertos", number(d["tasa"] * 100) + " %"), _tile("Tiempo medio", number(d["amat"]) + " ciclos"), _tile("Conjuntos", d["conjuntos"])],
    "familias": lambda d: [_tile("Margen a 1", d["alto"], "V"), _tile("Margen a 0", d["bajo"], "V"), _tile("Caben", d["fanout"], "puertas, por corriente"), _tile("Retardo de más", d["retardo"], "ns, por la carga")],
    "modulos": lambda d: [_tile(f"Nivel {i + 1}", n, "módulos") for i, n in enumerate(d["niveles"])],
    "uart": lambda d: [_tile("Un bit", number(d["bit"]) + " µs"), _tile("La trama", number(d["total"]) + " µs"), _tile("Como mucho", number(d["bytes"]) + " bytes/s")],
}


def _table(title: str, heads, rows, note: str = "") -> dict:
    return {"title": title, "note": note, "heads": list(heads), "rows": [[str(c) for c in r] for r in rows]}


def _pairs(d: dict) -> list[dict]:
    return [_table("Una a una", ("", "Valor"), d["filas"])]


_TABLES: dict[str, Callable[[dict], list[dict]]] = {
    "tabla_rep": _pairs, "tamanos": _pairs,
    "multiplicar": lambda d: [_table("Los registros en cada paso", ("Paso", "A", "Q", "Q₋₁"), [(i + 1, *r) for i, r in enumerate(d["registros"])])] if d.get("registros") and len(d["registros"][0]) == 3 else [],
    "dividir": lambda d: [_table("Los registros en cada paso", ("Paso", "A", "Q"), [(i + 1, *r) for i, r in enumerate(d["registros"])])],
    "logica": lambda d: [_table("Tabla de verdad", (*d["variables"], "F"), [(*(row[x] for x in d["variables"]), v) for row, v in d["filas"]])] if len(d["filas"]) <= 64 else [],
    "gray": lambda d: [_table("La lista", ("N.º", "Gray"), enumerate(d["lista"]))] if "lista" in d and len(d["lista"]) <= 256 else [],
    "lineal": lambda d: [_table("Matriz H", ("Fila", "Bits"), [(i + 1, x) for i, x in enumerate(d["H"])], "con ella se calcula el síndrome"), _table("Palabras según su número de unos", ("Unos", "Palabras"), d["pesos"])],
    "gf2m": lambda d: [_table("Potencias de α", ("k", "αᵏ en bits", "αᵏ"), d["potencias"])],
    "niveles": lambda d: [_table("Con esa tensión", ("Familia", "V_IL (V)", "V_IH (V)", "Lee"), d["filas"])],
    "ampliar": lambda d: [_table("Direcciones de cada banco", ("Banco", "Primera (hex)", "Última (hex)"), d["mapa"])],
    "cache": lambda d: [_table("Acceso a acceso", ("Dirección", "Conjunto", "Etiqueta", ""), [(a, s, t, "acierto" if ok else "fallo") for a, s, t, ok in d["accesos"]])],
}


def _schedule(d: dict) -> list[dict]:
    """La segmentación en el tiempo: cada operación, en qué etapa está en cada ciclo."""
    if not d["diagrama"]:
        return []
    at = {(i, c): e for c, i, e in d["diagrama"]}
    tones = ("a", "b", "c", "good", "hot", "bad")
    rows = [{"label": "ciclo", "rule": False, "cells": [{"t": str(c), "tone": "dim"} for c in range(1, d["ciclos"] + 1)]}]
    for i in range(1, max(i for i, _c in at) + 1):
        rows.append({"label": f"operación {i}", "rule": False, "cells": [{"t": f"E{at[i, c]}" if (i, c) in at else "", "tone": tones[(at.get((i, c), 1) - 1) % len(tones)]} for c in range(1, d["ciclos"] + 1)]})
    return [{"title": "Qué etapa ocupa cada operación", "note": "", "rows": rows, "chars": 2}]


def _steps_of(levels: list, width) -> list[tuple]:
    """Una señal a niveles como puntos de una línea quebrada."""
    return [p for i, y in enumerate(levels) for p in ((i * width, y), ((i + 1) * width, y))]


def _waves(tool: str, d: dict) -> tuple[tuple, list[dict]]:
    if tool == "linea" and len(d["bits_linea"]) <= 64:
        return ("bit", "", "Nivel", ""), [{"name": d["codigo"].replace("_", "-").upper(), "points": _steps_of(d["niveles"], Fraction(1, 2)), "role": "main"}]
    if tool == "uart":
        idle = [1, *d["trama"], 1]
        return ("Tiempo (µs)", "", "Línea", ""), [{"name": "línea", "points": [(x - d["bit"], y) for x, y in _steps_of(idle, d["bit"])], "role": "main"}]
    if tool == "adc" and d["clase"] == "sar":
        tries = [t for _n, _b, t, _u, _x in d["lista"]]
        return ("Ciclo", "", "Tensión", "V"), [{"name": "tensión de prueba", "points": _steps_of(tries, 1), "role": "main"}, {"name": "V_in", "points": [(0, d["vin"]), (len(tries), d["vin"])], "role": "ref"}]
    return (), []


def _group(text: str) -> str:
    """Los bits seguidos, de cuatro en cuatro desde la derecha."""
    return re.sub(r"(?<![\d.xA-Fa-f])[01]{8,}(?![\d.A-Fa-f])", lambda m: re.sub(r"(?<=\d)(?=(\d{4})+$)", " ", m[0]), text)


_UP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
_SOURCES = ((r" ?\(int\.bit_length\)", ""), (r"mathlab\.bases", "el laboratorio de matemáticas"), (r"mathlab\.discreta", "el laboratorio de matemáticas"), (r"mathlab\.[\w.]+(?= \((par|impar)\))", "paridad del laboratorio de matemáticas"),
            (r"mathlab\.codigos\.\w+", "el laboratorio de matemáticas"), (r"^divmod entero", "división entera de Python"), (r"\bN - k\b", "N − k"))


def say(text) -> str:
    """Un texto del motor como se escribe a mano: coma decimal, signo menos y potencias."""
    text = re.sub(r"(?<=\d)\.(?=[\d(])", ",", str(text))
    text = re.sub(r"\^n\b", "ⁿ", text)
    text = re.sub(r"\^(-?\d+)", lambda m: m[1].translate(_UP), text)
    return re.sub(r"(?<![\w)\]⁰¹²³⁴⁵⁶⁷⁸⁹])-(?=[\d∞])", "−", text)


#: Los que ya se ven enteros en su tabla.
_NO_LEAD = {"tabla_rep", "tamanos", "niveles"}


def _lead(tool: str, found: Resultado) -> str:
    d = found.datos
    if tool in _NO_LEAD:
        return ""
    if tool == "paridad_2d" and (d.get("posicion") or ("",))[0] == "dato":
        return f"Error en la fila {d['posicion'][1] + 1}, columna {d['posicion'][2] + 1}: corregido"
    return say(found.valor) if tool in ("ieee_cod", "ieee_op", "utf8") else _group(_capital(say(found.valor)))


def run(tool: str, texts: dict[str, str]) -> Result:
    """Ejecuta la calculadora con lo escrito. Un dato que no vale sale en ``error``."""
    out = Result()
    try:
        given = values(tool, texts)
        found: Resultado = CALCS[tool].fn(**given)
    except (ValueError, ArithmeticError, IndexError, OverflowError) as exc:
        text = re.sub(r"^[A-Z_]+: ", "", str(exc))
        out.error = _capital(say(text)) if isinstance(exc, ValueError) else "Con estos datos no hay resultado: alguno lleva a dividir entre cero o a un número fuera de rango"
        return out
    d = found.datos
    out.headline = _lead(tool, found)
    out.values = _TILES[tool](d) if tool in _TILES else []
    out.tables = [t | {"rows": [[say(c) for c in r] for r in t["rows"]]} for t in (_TABLES[tool](d) if tool in _TABLES else [])]
    out.sheets = sheets(tool, given, found) + (_schedule(d) if tool == "segmentar" else [])
    for sheet in out.sheets:
        sheet["note"] = say(sheet["note"])
    out.axes, out.waves = _waves(tool, d)
    drawn = re.compile(r"[-+−= ] *[01]+") if out.sheets and tool == "suma_c2" else None       # la cuenta ya está en la hoja
    out.steps = [] if tool in ("tabla_rep", "tamanos") else [_capital(say(p)) for p in found.pasos if not (drawn and drawn.fullmatch(p))]
    out.warnings = [_capital(say(a)) for a in found.avisos if not str(a).startswith("banderas:")]      # ya están en su ficha
    out.checked = found.verificado is True
    method = say(found.metodo)
    for pattern, text in _SOURCES:
        method = re.sub(pattern, text, method)
    method = re.sub(r"\bde el\b", "del", method)
    out.verdict = method if found.verificado is not False else "no coincide con " + method
    out.expression = D.expresion_para_algebra(tool, found) or ("" if tool != "logica" or len(d["variables"]) > 8 else str(given["formula"]))
    return out


_WORD = re.compile(r"[a-záéíóúñ]{2,}(?=[ :,;]|$)(?! ?=)")


def _capital(text: str) -> str:
    """Mayúscula inicial si empieza por una palabra: «g3», «x» y «t_clk» son símbolos."""
    return text[:1].upper() + text[1:] if _WORD.match(text) else text


# --------------------------------------------------------------------------- seguir con otra

#: De una calculadora a la que la deshace o la comprueba: rótulo, destino y lo que se escribe allí.
_NEXT: dict[str, list[tuple[str, str, Callable[[dict, Resultado], dict | None]]]] = {
    "codificar": [("Volver a leerlo", "decodificar", lambda v, r: {"bits": r.datos["bits"], "rep": v["rep"], "k": str(v["k"])})],
    "decodificar": [("Volver a escribirlo", "codificar", lambda v, r: {"valor": str(r.valor), "bits": str(len(re.sub(r"[\s_]", "", v["bits"]))), "rep": v["rep"], "k": str(v["k"])})],
    "ieee_cod": [("Volver a decimal", "ieee_dec", lambda v, r: {"bits": f"0x{r.datos['patron']:X}", "formato": v["formato"]})],
    "ieee_op": [("Volver a decimal", "ieee_dec", lambda v, r: {"bits": f"0x{r.datos['patron']:X}", "formato": v["formato"]})],
    "gray": [("Deshacerlo", "gray", lambda v, r: {"bits": str(r.valor), "dir": "a_bin" if v["dir"] == "a_gray" else "a_gray"} if v["dir"] != "lista" else None)],
    "hamming": [("Comprobar la palabra", "hamming", lambda v, r: {"bits": r.datos["palabra"], "accion": "decodificar", "secded": str(v["secded"])} if v["accion"] == "codificar" else None)],
    "crc": [("Comprobar la trama", "div_mod2", lambda v, r: {"dividendo": r.datos["trama"], "divisor": "1" + (f"{7:08b}" if v["preset"] else f"{int(str(v['poli']), 0):0{v['ancho']}b}")} if "trama" in r.datos and v["preset"] in ("", "CRC-8") else None)],
    "lineal": [("Corregir una palabra", "sindrome", lambda v, r: {"h": " / ".join(r.datos["H"]), "word": r.datos["palabras"][-1]})],
    "sindrome": [("Comprobar la corregida", "sindrome", lambda v, r: {"h": v["h"], "word": r.datos["corregida"]} if r.datos["posicion"] >= 0 else None)],
    "suma_c2": [("Leer el resultado", "decodificar", lambda v, r: {"bits": r.datos["bits"], "rep": "c2"})],
}


def follow(tool: str, texts: dict[str, str]) -> list[dict]:
    """Con qué calculadora se puede seguir desde este resultado, y con qué datos."""
    if tool not in _NEXT:
        return []
    try:
        given = values(tool, texts)
        found = CALCS[tool].fn(**given)
    except (ValueError, ArithmeticError, IndexError):
        return []
    out = []
    for text, target, fn in _NEXT[tool]:
        written = fn(given, found)
        if written is not None:
            fields = {c[0]: c for c in CALCS[target].campos}
            for name in [k for k in written if fields[k][2] == "opcion_libre" and written[k] not in {str(o[0]) for o in fields[k][4]}]:
                written |= {name + _OTHER: written[name], name: _OTHER}
            out.append({"text": text, "tool": target, "values": written})
    return out


def given(tool: str, texts: dict[str, str]) -> list[tuple[str, str]]:
    """Los datos escritos: nombre y valor con su unidad."""
    out = []
    for f in form(tool, texts):
        said = next((o["text"] for o in f["options"] if o["id"] == f["value"]), {"True": "sí", "False": "no"}.get(f["value"], f["value"]))
        if said:
            out.append((f["symbol"], f"{said}{' ' + f['unit'] if f['unit'] and _BARE.fullmatch(said) else ''}"))
    return out


def as_text(tool: str, texts: dict[str, str], r: Result) -> str:
    """Datos y resultado en texto, para llevarlos a un informe."""
    lines = [str(CALCS[tool].titulo), *(f"  {symbol}: {said}" for symbol, said in given(tool, texts))]
    lines += [f"Resultado: {r.headline}"] if r.headline else []
    lines += [f"{v['name']}: {v['value']}" for v in r.values]
    for s in r.sheets:
        wide = max(len(x["label"]) for x in s["rows"])
        lines += [s["title"], *(f"{x['label']:>{wide}}  " + " ".join(f"{c['t']:>{s['chars']}}" for c in x["cells"]).rstrip() for x in s["rows"])]
    for t in r.tables:
        lines += [t["title"], "\t".join(t["heads"]), *("\t".join(row) for row in t["rows"])]
    lines += [f"{i + 1}. {p}" for i, p in enumerate(r.steps)]
    return "\n".join([*lines, f"Comprobado: {r.verdict}" if r.checked else f"Sin comprobar: {r.verdict}"])


__all__ = ["CALCS", "GROUPS", "Result", "as_text", "follow", "form", "given", "group_of", "groups", "number", "run", "say", "usual", "values"]
