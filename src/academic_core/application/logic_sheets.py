# SPDX-License-Identifier: MIT
"""Las cuentas de lógica digital como se hacen en papel: columnas con acarreos, divisiones con XOR, campos de una palabra.

Cada hoja se rehace a partir de los datos y se compara con el resultado del motor: si no acaba en lo mismo, no se enseña."""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.digital.calc import enteros, ieee754
from academic_core.domain.digital.calc.comun import DIGITOS, Resultado

Cell = tuple[str, str]           # texto y tono: "", dim, hot, good, bad, fill, a, b, c
MOST = 40                        # columnas que caben en una hoja


def _cells(text, tone: str = "") -> list[Cell]:
    return [(c, tone) for c in text]


def _line(label: str, cells: list[Cell], rule: bool = False) -> dict:
    return {"label": label, "cells": cells, "rule": rule}


def _sheet(title: str, rows: list[dict], note: str = "") -> dict:
    wide = max(len(r["cells"]) for r in rows)
    for r in rows:
        r["cells"] = [{"t": t, "tone": tone} for t, tone in [("", "")] * (wide - len(r["cells"])) + r["cells"]]
    return {"title": title, "note": note, "rows": rows, "chars": max(len(c["t"]) for r in rows for c in r["cells"])}


# --------------------------------------------------------------------------- sumas, restas y productos

def _add(a: list[int], b: list[int], base: int, start: int = 0) -> tuple[list[int], list[int]]:
    """Suma por columnas: cifras del resultado y acarreo que entra en cada una, más el que sale."""
    carry, digits, carries = start, [], []
    for x, y in zip(reversed(a), reversed(b), strict=True):
        carries.append(carry)
        carry, digit = divmod(x + y + carry, base)
        digits.append(digit)
    return digits[::-1], [carry, *reversed(carries)]


def _carried(carries: list[int]) -> list[Cell]:
    return [(DIGITOS[c] if c else "", "hot") for c in carries]


def two_complement(v: dict, r: Resultado) -> list[dict]:
    n, minus = v["bits"], v["op"] == "-"
    if n > MOST:
        return []
    a, b = (enteros.operando(v[k], n) for k in "ab")
    top = [int(c) for c in f"{a:0{n}b}"]
    low = [int(c) ^ minus for c in f"{b:0{n}b}"]
    total, carries = _add(top, low, 2, int(minus))
    if "".join(map(str, total)) != r.datos["bits"] or carries[0] != r.datos["C"]:
        return []
    bad = r.datos["V"]
    rows = [_line("acarreo", [(str(c), "hot" if c else "dim") for c in carries]), _line("a", _cells(f"{a:0{n}b}"))]
    if minus:
        rows += [_line("b", _cells(f"{b:0{n}b}", "dim")), _line("+ b̄", _cells("".join(map(str, low))))]
    else:
        rows.append(_line("+ b", _cells("".join(map(str, low)))))
    rows.append(_line("", [(str(c), "fill" if i else "bad" if bad else "good") for i, c in enumerate(total)], True))
    last = "distintos, así que desborda (V = 1)" if bad else "iguales, así que no desborda (V = 0)"
    return [_sheet("La cuenta en columnas", rows, ("Restar es sumar el complemento a 1 y un acarreo inicial de 1. " if minus else "") + f"Los dos acarreos de la izquierda, {carries[0]} y {carries[1]}, son {last}.")]


def any_base(v: dict, r: Resultado) -> list[dict]:
    base, op = v["base"], v["op"]
    a, b = (str(v[k]).strip().upper() for k in "ab")
    if op == "/" or not all(re.fullmatch("[0-9A-Z]+", x) for x in (a, b)):
        return []
    x, y = int(a, base), int(b, base)
    if op == "-" and x < y:
        return []
    done = str(r.valor).strip().upper()
    a, b = a.lstrip("0") or "0", b.lstrip("0") or "0"
    if op == "*":
        parts = [_digits(x * int(d, base), base) + "" for d in reversed(b)]
        rows = [_line("", _cells(a)), _line("×", _cells(b))]
        for k, p in enumerate(parts if len(parts) > 1 else []):
            rows.append(_line("+" if k else "", _cells(p) + [("·", "dim")] * k, not k))
        rows.append(_line("", _cells(done, "fill"), True))
        good = sum(int(p, base) * base ** k for k, p in enumerate(parts)) == int(done, base)
        return [_sheet("La cuenta en columnas", rows)] if good and len(done) <= MOST else []
    n = max(len(a), len(b))
    if n > MOST - 1:
        return []
    top, low = ([DIGITOS.index(c) for c in s.zfill(n)] for s in (a, b))
    if op == "+":
        total, marks = _add(top, low, base)
        text = (DIGITOS[marks[0]] if marks[0] else "") + "".join(DIGITOS[d] for d in total)
    else:
        total, marks = _borrow(top, low, base)
        text = "".join(DIGITOS[d] for d in total)
    if int(text, base) != int(done, base):
        return []
    rows = [_line("acarreo" if op == "+" else "me llevo", _carried(marks)), _line("", _cells(a)), _line("+" if op == "+" else "−", _cells(b)), _line("", _cells(text, "fill"), True)]
    return [_sheet("La cuenta en columnas", rows, "" if op == "+" else "«Me llevo»: lo que la columna de la derecha ha pedido prestado a esta.")]


def _borrow(a: list[int], b: list[int], base: int) -> tuple[list[int], list[int]]:
    owed, digits, marks = 0, [], []
    for x, y in zip(reversed(a), reversed(b), strict=True):
        marks.append(owed)
        d = x - y - owed
        owed = int(d < 0)
        digits.append(d + base * owed)
    return digits[::-1], marks[::-1]


def _digits(v: int, base: int) -> str:
    out = ""
    while v:
        v, d = divmod(v, base)
        out = DIGITOS[d] + out
    return out or "0"


def bcd_sum(v: dict, r: Resultado) -> list[dict]:
    a, b = (str(v[k]).strip() for k in "ab")
    if not (a.isdigit() and b.isdigit()) or max(len(a), len(b)) > 9:
        return []
    n = max(len(a), len(b))
    carry, columns = 0, []
    for x, y in zip(reversed(a.zfill(n)), reversed(b.zfill(n)), strict=True):
        raw = int(x) + int(y) + carry
        fix = raw > 9
        digit = (raw + 6) & 15 if fix else raw
        columns.append((carry, int(x), int(y), raw, fix, digit))
        carry = int(fix)
    columns.reverse()
    if carry * 10 ** n + int("".join(str(c[-1]) for c in columns)) != r.datos["valor"]:
        return []
    lead = lambda text, tone="": [(text, tone)]  # noqa: E731
    rows = [_line("acarreo", lead(str(carry) if carry else "", "hot") + [(str(c[0]) if c[0] else "", "hot") for c in columns]),
            _line(a, lead("") + [(f"{c[1]:04b}", "") for c in columns]), _line("+ " + b, lead("") + [(f"{c[2]:04b}", "") for c in columns]),
            _line("suma", lead("") + [(f"{c[3]:05b}", "bad" if c[4] else "") for c in columns], True), _line("+ 6", lead("") + [("0110" if c[4] else "", "hot") for c in columns]),
            _line(str(r.datos["valor"]), lead("0001" if carry else "", "fill") + [(f"{c[5]:04b}", "fill") for c in columns], True)]
    return [_sheet("Cifra a cifra", rows, "Las sumas en rojo pasan de 9: no son una cifra BCD, y se les suma 6 para saltar los seis códigos que sobran.")]


# --------------------------------------------------------------------------- códigos

def xor_division(a: str, g: str, remainder: str, quotient: str = "", zeros: int = 0) -> list[dict]:
    g = g.lstrip("0")
    n, m = len(a), len(g)
    if not g or n > MOST or n < m:
        return []
    left, rows, said, until = [int(c) for c in a], [], "", 0
    rows.append(_line("", [(c, "hot" if i >= n - zeros else "") for i, c in enumerate(a)]))
    for i in range(n - m + 1):
        said += str(left[i])
        if not left[i]:
            continue
        rows.append(_line("⊕", [("", "")] * i + _cells(g, "dim") + [("", "")] * (n - m - i)))
        for j in range(m):
            left[i + j] ^= int(g[j])
        until = min(n, i + m + 1)
        rows.append(_line("", [("", "")] * (i + 1) + _cells("".join(map(str, left[i + 1:until]))) + [("", "")] * (n - until), True))
    rest = "".join(map(str, left[n - m + 1:]))
    if rest != remainder or quotient and said != quotient:
        return []
    if len(rows) > 1 and until == n:
        rows.pop()                                    # lo que queda tras el último XOR ya es el resto
    rows.append(_line("resto", [("", "")] * (n - m + 1) + _cells(rest or "0", "fill")[:m - 1], True))
    return [_sheet("La división en papel", rows, ("Los ceros marcados son los que se añaden para el CRC. " if zeros else "") + "Se resta con XOR, sin acarreos: el divisor se pone debajo del primer 1 que queda.")]


def crc(v: dict, r: Resultado) -> list[dict]:
    if v["formato"] != "bits" or v["preset"] not in ("", "CRC-8"):
        return []                                     # con valor inicial o bits reflejados, la división en papel es otra
    width, poly = (8, 7) if v["preset"] else (v["ancho"], int(str(v["poli"]), 0))
    message = re.sub(r"\s", "", str(v["mensaje"]))
    return xor_division(message + "0" * width, f"1{poly:0{width}b}", r.datos["bits"], zeros=width)


def modulo_two(v: dict, r: Resultado) -> list[dict]:
    return xor_division(*(re.sub(r"\s", "", str(v[k])) for k in ("dividendo", "divisor")), r.datos["resto"], r.datos["cociente"])


def hamming(v: dict, r: Resultado) -> list[dict]:
    word = str(r.datos.get("palabra") or re.sub(r"\s", "", str(v["bits"])))
    extra = v["secded"]
    body = word[1:] if extra else word
    n = len(body)
    if n > 31 or not n:
        return []
    places = range(1, n + 1)
    wrong = 0
    rows = [_line("posición", [(str(i), "dim") for i in places]), _line("bit", [(f"p{i}" if not i & (i - 1) else "d", "hot" if not i & (i - 1) else "dim") for i in places]), _line("valor", _cells(body, ""))]
    k = 1
    while k <= n:
        odd = sum(int(body[i - 1]) for i in places if i & k) % 2
        wrong += k * odd
        rows.append(_line(f"mira p{k}", [(body[i - 1] if i & k else "", "bad" if odd else "fill") if i & k else ("·", "dim") for i in places], k == 1))
        k *= 2
    if wrong != r.datos.get("sindrome", 0):
        return []
    for i, c in enumerate(rows[2]["cells"]):
        rows[2]["cells"][i] = (c[0], "bad" if i + 1 == wrong else "fill")
    note = "Cada fila mira las posiciones que la suman en binario, y su número de unos tiene que ser par."
    if wrong:
        failed = [str(1 << j) for j in range(5) if wrong >> j & 1]
        note += f" Fallan {' + '.join(failed)} = {wrong}" + (": esa es la posición del error." if wrong <= n else ", que no es ninguna posición.")
        if extra and "dobl" in str(r.datos.get("estado", "")):
            note = "Fallan las paridades pero la global cuadra: hay dos errores y no se sabe cuáles."
            rows[2]["cells"] = [(c[0], "fill") for c in rows[2]["cells"]]
    return [_sheet("Qué posiciones mira cada paridad", rows, note + (" Delante va además la paridad global p0." if extra else ""))]


def grid_parity(v: dict, r: Resultado) -> list[dict]:
    lines = [re.sub(r"\s", "", x) for x in re.split(r"[/;\n]", str(v["filas"])) if x.strip()]
    want = int(v["tipo"] == "impar")
    wide = max(map(len, lines))
    bad_rows = [i for i, x in enumerate(lines) if len(x) == wide and sum(map(int, x)) % 2 != want]
    bad_cols = [j for j in range(wide) if sum(int(x[j]) for x in lines if j < len(x)) % 2 != want and all(j < len(x) for x in lines[:-1]) and j < len(lines[-1])]
    rows = []
    for i, x in enumerate(lines):
        cells = [(c, "bad" if i in bad_rows and j in bad_cols else "hot" if j == wide - 1 or i == len(lines) - 1 else "") for j, c in enumerate(x)] + [("", "")] * (wide - len(x))
        rows.append(_line("paridad" if i == len(lines) - 1 else f"fila {i + 1}", [*cells, ("✗" if i in bad_rows else "✓" if len(x) == wide else "", "bad" if i in bad_rows else "good")], i == len(lines) - 1))
    rows.append(_line("", [("✗" if j in bad_cols else "✓", "bad" if j in bad_cols else "good") if j < len(lines[-1]) else ("", "") for j in range(wide)] + [("", "")]))
    return [_sheet("El bloque", rows, "En color, los bits de paridad. Un error solo se ve en su fila y en su columna, y donde se cruzan está.")]


def gray(v: dict, r: Resultado) -> list[dict]:
    if v["dir"] == "lista":
        return []
    given, out = re.sub(r"\s", "", str(v["bits"])), re.sub(r"\s", "", str(r.valor))
    b, g = (given, out) if v["dir"] == "a_gray" else (out, given)
    if len(b) > MOST or len(b) != len(g) or int(b, 2) ^ int(b, 2) >> 1 != int(g, 2):
        return []
    rows = [_line("binario", _cells(b, "fill" if b == out and b != given else "")), _line("desplazado", [("", ""), *_cells(b[:-1], "dim")]), _line("Gray", _cells(g, "fill" if g == out else ""), True)]
    return [_sheet("Bit a bit", rows, "Cada bit de Gray es el XOR de un bit binario con el de su izquierda." + ("" if v["dir"] == "a_gray" else " Al revés, se va de izquierda a derecha con el binario ya hallado."))]


# --------------------------------------------------------------------------- palabras y campos

def weights(bits: str, rep: str, k: int | None, value) -> list[dict]:
    n = len(bits)
    if n > 16:
        return []
    tops = {"c2": -(1 << (n - 1)), "c1": 1 - (1 << (n - 1)), "sin_signo": 1 << (n - 1), "exceso": 1 << (n - 1)}
    if rep not in tops:                               # en signo-magnitud el primer bit es el signo, no un peso
        return []
    each = [tops[rep], *(1 << i for i in range(n - 2, -1, -1))]
    shift = (1 << (n - 1) if k is None else k) if rep == "exceso" else 0
    if sum(w for w, b in zip(each, bits, strict=True) if b == "1") - shift != value:
        return []
    said = [str(w).replace("-", "−") for w in each]
    rows = [_line("peso", [(s, "dim") for s in said]), _line("bit", _cells(bits)), _line("suma", [(s if b == "1" else "", "fill") for s, b in zip(said, bits, strict=True)], True)]
    end = str(value).replace("-", "−")
    return [_sheet("Lo que pesa cada bit", rows, f"Se suman los pesos con un 1{f' y se resta el exceso {shift}' if shift else ''}: {end}.")]


def encoded(v: dict, r: Resultado) -> list[dict]:
    return weights(r.datos["bits"], v["rep"], int(v["k"]) if str(v["k"]).strip() else None, int(str(v["valor"]).replace("−", "-"), 0))


def decoded(v: dict, r: Resultado) -> list[dict]:
    try:
        return weights(re.sub(r"[\s_]", "", str(v["bits"])), v["rep"], int(v["k"]) if str(v["k"]).strip() else None, int(str(r.valor)))
    except ValueError:
        return []


def float_fields(v: dict, r: Resultado) -> list[dict]:
    bits = r.datos["bits"]
    known = ieee754.FORMATOS.get(v["formato"])
    e = known[0] if known else int(re.fullmatch(r"e(\d+)m\d+", v["formato"])[1])
    if len(bits) > 64:
        return []
    tone = lambda i: "a" if i == 0 else "b" if i <= e else "c"  # noqa: E731
    rows = []
    for at in range(0, len(bits), 32):
        part = [(c, tone(at + i)) for i, c in enumerate(bits[at:at + 32])]
        rows.append(_line(f"bit {len(bits) - 1 - at}", part + [("", "")] * (32 - len(part)) if at else part))
    exponent, fraction = int(bits[1:e + 1], 2), int(bits[e + 1:], 2)
    bias, m = (1 << (e - 1)) - 1, len(bits) - e - 1
    kind = ("cero" if not fraction else f"subnormal: sin 1 oculto y exponente {1 - bias}") if not exponent else ("infinito" if not fraction else "NaN") if exponent == (1 << e) - 1 else f"el exponente es {exponent} − {bias} = {exponent - bias}, y delante de la fracción va un 1 que no se guarda"
    value = r.datos.get("redondeado", r.datos.get("valor"))
    if isinstance(value, Fraction) and value and exponent < (1 << e) - 1:
        built = Fraction(fraction + ((1 << m) if exponent else 0), 1 << m) * Fraction(2) ** ((exponent or 1) - bias)
        if built != abs(value):
            return []
    return [_sheet("Los campos", rows, f"Signo (1 bit), exponente ({e}) y fracción ({m}). {kind[0].upper() + kind[1:]}.")]


# --------------------------------------------------------------------------- conversión, memoria y serie

def converter(v: dict, r: Resultado) -> list[dict]:
    d = r.datos
    if d["clase"] == "flash":
        if d["n"] > 6:
            return []
        n = 2 ** d["n"] - 1
        ones = [d["vin"] >= k * d["lsb"] for k in range(1, n + 1)]
        if sum(ones) != d["codigo"]:
            return []
        rows = [_line(f"{at + 1} a {min(at + 16, n)}", [("1", "fill") if x else ("0", "dim") for x in ones[at:at + 16]] + [("", "")] * (max(0, 16 - n + at) if at else 0)) for at in range(0, n, 16)]
        return [_sheet("El termómetro", rows, f"Cada comparador dice si V_in llega a su escalón. Hay {d['codigo']} unos seguidos.")]
    if d["clase"] == "sar":
        code, rows = 0, [_line("bit", [(f"b{i}", "dim") for i in range(d["n"] - 1, -1, -1)])]
        for i, (_n, _b, _t, up, _x) in enumerate(d["lista"]):
            tried = code | 1 << (d["n"] - 1 - i)
            text = f"{tried:0{d['n']}b}"
            rows.append(_line(f"ciclo {i + 1}", [(c, "" if j < i else "good" if j == i and up else "bad" if j == i else "dim") for j, c in enumerate(text)], not i))
            code = tried if up else code
        if code != d["codigo"]:
            return []
        rows.append(_line("código", _cells(d["bits"], "fill"), True))
        return [_sheet("Qué se prueba en cada ciclo", rows, "En verde, el bit que se queda; en rojo, el que se quita porque la prueba pasa de V_in.")]
    return []


def address(v: dict, r: Resultado) -> list[dict]:
    d = r.datos
    tail, middle = d["linea"].bit_length() - 1, d["conjuntos"].bit_length() - 1
    high = max(a for a, *_x in d["accesos"])
    n = max(high.bit_length(), tail + middle + 1)
    if n > MOST:
        return []
    rows = []
    for a, group, tag, hit in d["accesos"][:16]:
        if a >> (tail + middle) != tag or a >> tail & (d["conjuntos"] - 1) != group:
            return []
        rows.append(_line(str(a), [(c, "a" if i < n - tail - middle else "b" if i < n - tail else "c") for i, c in enumerate(f"{a:0{n}b}")] + [("✓" if hit else "✗", "good" if hit else "bad")]))
    more = len(d["accesos"]) - len(rows)
    return [_sheet("Las direcciones en binario", rows, "Etiqueta, conjunto y byte de la línea, de izquierda a derecha; al final, acierto ✓ o fallo ✗." + (f" Faltan {more} accesos más, que están en la tabla." if more else ""))]


def frame(v: dict, r: Resultado) -> list[dict]:
    d = r.datos
    names = ["inicio", *(f"d{i}" for i in range(8)), *(["p"] if d["paridad"] != "ninguna" else []), *(["fin"] * d["stops"])]
    tones = ["hot", *["fill"] * 8, *(["b"] if d["paridad"] != "ninguna" else []), *(["hot"] * d["stops"])]
    return [_sheet("La trama", [_line("", [(n, "dim") for n in names]), _line("línea", [(str(b), t) for b, t in zip(d["trama"], tones, strict=True)])], "De izquierda a derecha, en el orden en que salen por el cable.")]


def line_bits(v: dict, r: Resultado) -> list[dict]:
    d = r.datos
    sent = d["bits_linea"]
    if len(sent) > MOST:
        return []
    say = {1: "+", 0: "0", -1: "−"}
    rows = [_line("bit", [(str(b), "hot" if i in d["rellenos"] else "") for i, b in enumerate(sent)]), _line("nivel", [(say[d["niveles"][2 * i]] + say[d["niveles"][2 * i + 1]], "fill") for i in range(len(sent))])]
    return [_sheet("Bit a bit", rows, "Dos niveles por bit: la primera mitad y la segunda." + (" En color, los bits de relleno." if d["rellenos"] else ""))]


SHEETS = {"suma_c2": two_complement, "aritmetica": any_base, "suma_bcd": bcd_sum, "crc": crc, "div_mod2": modulo_two, "hamming": hamming, "paridad_2d": grid_parity, "gray": gray, "codificar": encoded, "decodificar": decoded,
          "ieee_cod": float_fields, "ieee_dec": float_fields, "ieee_op": float_fields, "adc": converter, "cache": address, "uart": frame, "linea": line_bits}


def sheets(tool: str, values: dict, result: Resultado) -> list[dict]:
    return SHEETS[tool](values, result) if tool in SHEETS else []


__all__ = ["MOST", "SHEETS", "sheets", "xor_division"]
