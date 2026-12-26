# SPDX-License-Identifier: MIT
"""Preguntas de Lógica digital dichas con palabras: «pasa 0x3F a binario», «-5 en complemento a dos con 8 bits», «diseña un contador módulo 10».

Aquí solo se reconoce la pregunta y se rellena la calculadora o la pantalla que ya la resuelve. Si un número no se sabe de qué es, no se ofrece.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterator

from academic_core.application.palette import SOLVE, Entry
from academic_core.errors import AcademicCoreError

_BASE = {"binari": 2, "octal": 8, "decimal": 10, "hexadecimal": 16, "hex": 16}
_NAME = r"(?P<{0}>binari[oa]|octal|(?:hexa)?decimal|hex|base \d{{1,2}})"
#: un número en cualquier base, con su prefijo
_ANY = r"(?P<n>[-−]?(?:0x[0-9a-f]+(?:[.,][0-9a-f]+)?|0b[01]+(?:[.,][01]+)?|\d[0-9a-f]*(?:[.,][0-9a-f]+)?h?\b|(?=[0-9a-f]*\d)[a-f][0-9a-f]*\b|(?-i:[A-F]{2,})\b))"
_LEAD = r"(?:(?:quiero |hay que |necesito |como )?(?:se )?(?:(?:a )?cuanto (?:es|vale)|(?:escribe|escribir|pasa|pasar|convierte|convertir|expresa|representa)|que (?:numero|valor)(?: \w+)? (?:es|representa)|cual es|convierte|convertir|pasa|pasar|expresa|expresar|escribe|escribir|representa|representar|codifica|codificar|calcula|halla|obten|dame|di|cambia))?"
_THING = r"(?:(?:el|la|un|una|los|las|del|al)? ?(?:numero|valor|entero|dato|palabra|codigo|patron|bits)?)"
_WORDS = {"dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9", "diez": "10", "doce": "12", "dieciseis": "16"}
_SCALE = {"": 0, "k": 10, "m": 20, "g": 30, "t": 40}
_TIME = r"(\d+(?:[.,]\d+)?) ?(ns|ps|us|µs|ms)"


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).replace("−", "-")


def _calc(tool: str, title: str, texts: dict[str, str]) -> Entry | None:
    from academic_core.application import logic_calcs as L
    if L.run(tool, texts).error:
        return None
    return Entry(SOLVE, title, "Resolver lo que has escrito · Lógica digital", "tell:digital|" + json.dumps([tool, json.dumps(texts, ensure_ascii=False)], ensure_ascii=False), "enunciado")


def _screen(kind: str, title: str, *args: str) -> Entry:
    return Entry(SOLVE, title, "Resolver lo que has escrito · Lógica digital", f"tell:{kind}|{json.dumps(args, ensure_ascii=False)}", "enunciado")


def _which(name: str) -> int:
    return int(name.split()[-1]) if name.startswith("base") else _BASE[name.rstrip("oa") if name.startswith("binari") else name]


def _bases(t: str) -> Entry | None:
    t = re.sub(r"\((-?[0-9a-f]+(?:[.,][0-9a-f]+)?)\) ?_?(\d{1,2})\b", r"\1 en base \2", t, flags=re.I)
    t = re.sub(r"^(?:cual es )?(?:el )?(equivalente|valor) (\w+) (?:de|del) ", r"pasa a \2 ", t, flags=re.I)
    first, last = _NAME.format("a"), _NAME.format("b")
    m = (re.fullmatch(rf"{_LEAD} ?{_THING} ?(?:{first} )?{_ANY}(?: ?(?:en|de)? ?{_NAME.format('c')})? ?(?:a|en|como|pasado a) (?:sistema |base )??{last}", t, re.I)
         or re.fullmatch(rf"{_LEAD} ?(?:a|en) {last} ?{_THING} ?(?:{first} )?{_ANY}(?: ?(?:en|de)? ?{_NAME.format('c')})?", t, re.I))
    if not m:
        return None
    n, to = m["n"].lower(), _which(m["b"].lower())
    said = m["a"] or m["c"]
    sign, body = ("-", n[1:]) if n[0] == "-" else ("", n)
    if body.startswith("0x") or body.endswith("h") and re.fullmatch(r"[0-9a-f]+h", body):
        source, body = 16, body.removeprefix("0x").removesuffix("h")
    elif body.startswith("0b") and not said:
        source, body = 2, body[2:]
    elif said:
        source = _which(said.lower())
    elif re.search(r"[a-f]", body):
        source = 16
    elif to != 10 and to != 2 and re.fullmatch(r"[01]{4,}", body):
        if len(body) < 5:                                   # 1010 en hexadecimal: puede ser las dos cosas
            return None
        source = 2
    elif to != 10:
        source = 10
    elif re.fullmatch(r"[01]{3,}(?:[.,][01]+)?", body):
        source = 2
    else:
        return None
    return None if source == to else _calc("bases", f"De base {source} a base {to}", {"numero": sign + body.upper(), "origen": str(source), "destino": str(to)})


_REP = r"(?P<rep>(?:complemento a|ca|c)[ -]?(?:2|dos)|(?:complemento a|ca|c)[ -]?(?:1|uno)|signo[ -](?:y )?magnitud|modulo y signo)"


def _signed(t: str) -> Entry | None:
    m = re.search(rf"\b{_REP}\b", t, re.I)
    if not m or re.search(r"\b(?:multiplica\w*|divide)\b", t, re.I):
        return None
    word = m["rep"].lower()
    rep = "sm" if "signo" in word else "c1" if word.endswith(("1", "uno")) else "c2"
    name = {"sm": "signo y magnitud", "c1": "complemento a 1", "c2": "complemento a 2"}[rep]
    rest = t[:m.start()] + " " + t[m.end():]
    wide = re.search(r"\b(?:con|de|en|usando) (\d{1,2}|" + "|".join(_WORDS) + r") bits\b", rest, re.I)
    if wide:
        rest = rest[:wide.start()] + " " + rest[wide.end():]
    if not re.search(r"\d", rest) and wide and re.search(r"\b(?:rango|entre que|que numeros|maximo|mayor|minimo|menor|hasta)\b", rest, re.I):
        return _calc("tamanos", f"Lo que cabe en {wide[1]} bits", {"bits": _WORDS.get(wide[1].lower(), wide[1])})
    if re.search(r"\b(?:sum\w*|rest\w*|desbordamiento|overflow)\b", rest, re.I):
        pair = re.search(r"(?<![\w.,])(-?\d+) ?(?:y|\+|-|mas|menos|con|de) ?(-?\d+)(?![\w]|[.,]\d)", rest, re.I)
        if not (pair and wide and rep == "c2") or len(re.findall(r"\d+", rest)) != 2 or re.search(r"\brest\w+ -?\d+ (?:de|a)\b", rest, re.I):
            return None
        less = re.search(r"\brest\w*|\bmenos\b|\d ?- ?\d", rest, re.I)
        wide_n = int(_WORDS.get(wide[1].lower(), wide[1]))
        both = [f"0b{x}" if re.fullmatch(rf"[01]{{{max(wide_n, 2)}}}", x) else x for x in pair.groups()]       # tantas cifras como bits: ya son patrones
        return _calc("suma_c2", f"{'Restar' if less else 'Sumar'} en complemento a 2, con sus banderas", {"a": both[0], "op": "-" if less else "+", "b": both[1], "bits": str(wide_n)})
    nums = re.findall(r"(?<![\w.,])-?\d+(?![\w]|[.,]\d)", rest)
    if len(nums) != 1:
        return None
    pattern = re.fullmatch(r"[01]{4,}", nums[0])
    if pattern and (re.search(r"\b(?:que|cuanto|decimal|vale|valor|representa|lee|interpreta)\b", rest, re.I) or not wide):
        return _calc("decodificar", f"El valor de un patrón en {name}", {"bits": nums[0], "rep": rep})
    if not wide or re.search(r"\bdecimal\b", rest, re.I) and pattern:
        return None
    return _calc("codificar", f"Un entero en {name}", {"valor": nums[0], "bits": _WORDS.get(wide[1].lower(), wide[1]), "rep": rep})


def _codes(t: str) -> Entry | None:
    if m := re.search(r"\bdistancia(?: de hamming)? (?:entre|de) ([01]{2,}) (?:y|a|con) ([01]{2,})\b", t, re.I):
        return _calc("distancia", "La distancia entre dos palabras", {"palabras": f"{m[1]} {m[2]}"})
    if m := re.search(r"\bmanchester\b(?P<d> diferencial)?", t, re.I):
        bits = re.findall(r"\b[01]{2,}\b", t)
        return _calc("linea", "Unos bits en código Manchester", {"bits": bits[0], "codigo": "manchester_dif" if m["d"] else "manchester"}) if len(bits) == 1 else None
    nums = [] if re.search(r"\bexceso[ -](?:a )?3\b", t, re.I) and len(re.findall(r"\d+", t)) > 2 else re.findall(r"(?<![\w.,])-?\d+(?![\w]|[.,]\d)", re.sub(r"\b(exceso[ -](?:a )?)3\b", r"\1tres", t, flags=re.I))
    if len(nums) != 1:
        return None
    n = nums[0]
    if re.search(r"\bgray\b", t, re.I) and re.fullmatch(r"[01]{2,}", n):
        back = re.search(r"gray (?:a|en) binario|(?:a|en) binario .*gray|" + n + r" (?:en|de)(?: codigo)? gray", t, re.I)
        return _calc("gray", "De Gray a binario" if back else "De binario a Gray", {"bits": n, "dir": "a_bin" if back else "a_gray"})
    if m := re.search(r"\b(bcd|aiken|exceso[ -](?:a )?(?:3|tres))\b", t, re.I):
        if re.search(r"\b(?:decimal|suma\w*)\b", t, re.I):
            return None
        code = "aiken" if re.search("aiken", t, re.I) else "exceso3" if m[1].lower().startswith("exceso") or re.search(r"exceso", t, re.I) else "8421"
        return _calc("bcd", "Un número en código decimal", {"numero": n, "codigo": code})
    if re.search(r"\bhamming\b", t, re.I) and re.fullmatch(r"[01]{3,}", n) and not re.search(r"\bdistancia\b", t, re.I):
        back = re.search(r"\b(?:decodifica\w*|corrige|corregir|recib\w+|error)\b", t, re.I)
        return _calc("hamming", "Decodificar una palabra de Hamming" if back else "El código Hamming de esos bits", {"bits": n, "accion": "decodificar" if back else "codificar"})
    if re.search(r"\bparidad\b", t, re.I) and re.fullmatch(r"[01]{2,}", n):
        return _calc("paridad", "El bit de paridad", {"bits": n, "tipo": "impar" if re.search(r"\bimpar\b", t, re.I) else "par"})
    return None


def _floats(t: str) -> Entry | None:
    if not re.search(r"\b(?:ieee|coma flotante|punto flotante|float|precision (?:simple|doble))\b", t, re.I):
        return None
    form = "double" if re.search(r"\bdoble\b|\bdouble\b|\b64 bits\b", t, re.I) else "half" if re.search(r"\b16 bits\b|\bmedia precision\b|\bhalf\b", t, re.I) else "single"
    rest = re.sub(r"\b(?:16|32|64) bits\b|\b754\b", " ", t, flags=re.I)
    if (raw := re.findall(r"\b0x[0-9a-f]+\b|\b[01]{16,64}\b", rest, re.I)) and len(raw) == 1:
        long = {"single": 8, "double": 16, "half": 4}[form] * (1 if raw[0][:2].lower() == "0x" else 4) + (2 if raw[0][:2].lower() == "0x" else 0)
        return _calc("ieee_dec", "Qué número es ese patrón IEEE 754", {"bits": raw[0], "formato": form}) if len(raw[0]) == long else None
    nums = re.findall(r"(?<![\w.,])-?\d+(?:[.,]\d+)?(?![\w])", rest)
    return _calc("ieee_cod", "Un número en IEEE 754", {"valor": nums[0], "formato": form}) if len(nums) == 1 else None


def _sizes(t: str) -> Entry | None:
    if re.search(r"\bmemoria\b", t, re.I) and re.search(r"\blineas\b|\bbits\b|\bbytes\b|\bdirecci", t, re.I):
        if m := re.search(r"\b(\d+) ?([kmg]?) ?[x×] ?(\d+)\b", t, re.I):
            words, wide = int(m[1]) << _SCALE[m[2].lower()], m[3]
        elif m := re.search(r"\b(\d+) ?([kmgt]?)i?(?:b|bytes?)\b", t):                        # B o bytes; «Kb», no
            words, wide = int(m[1]) << _SCALE[m[2].lower()], "8"
        elif m := re.search(r"\b(\d+) ?([KkMmGgTt]?)i?B\b", t):
            words, wide = int(m[1]) << _SCALE[m[2].lower()], "8"
        elif (m := re.search(r"\b(\d{1,2}) (?:lineas|bits) de direcci\w+ y (?:de )?(\d{1,3})(?: (?:lineas|bits))? (?:de )?(?:datos|palabra)\b", t, re.I)):
            words, wide = 1 << int(m[1]), m[2]
        else:
            return None
        if len(re.findall(r"\d+", t)) != len(re.findall(r"\d+", m[0])):
            return None
        return _calc("memoria", "Líneas y capacidad de una memoria", {"palabras": str(words), "ancho": wide})
    if (m := re.search(r"\b(\d{1,3}) bits\b", t, re.I)) and len(re.findall(r"\d+", t)) == 1 and re.search(r"\b(?:hasta (?:cuanto|que numero)|cuantos (?:numeros|valores|estados|codigos|niveles|combinaciones)|(?:mayor|maximo|mas grande|menor)|rango)\b", t, re.I):
        return _calc("tamanos", f"Lo que cabe en {m[1]} bits", {"bits": m[1]})
    if (m := re.search(r"\bchips? de (\d+) ?([kmg]?) ?[x×] ?(\d+)\b", t, re.I)) and (w := re.search(r"\b(\d+) ?([kmg]?) ?[x×] ?(\d+)\b", t[:m.start()] + " " * len(m[0]) + t[m.end():], re.I)) and re.search(r"\bcuantos\b", t, re.I):
        return _calc("ampliar", "Los chips que hacen falta para una memoria", {"words": str(int(w[1]) << _SCALE[w[2].lower()]), "width": w[3], "chip_words": str(int(m[1]) << _SCALE[m[2].lower()]), "chip_width": m[3]})
    if m := re.search(r"\bcuantos (multiplexores|mux|decodificadores)(?: de)? (\d+) ?(?:a|:|x) ?(\d+)\b.*?\b(?:de|un) (\d+) ?(?:a|:|x) ?(\d+)\b", t, re.I):
        dec, at = m[1].lower().startswith("dec"), (3, 5) if m[1].lower().startswith("dec") else (2, 4)
        return _calc("modulos", "Los módulos que hacen falta para uno mayor", {"kind": "dec" if dec else "mux", "target": m[at[1]], "block": m[at[0]]})
    if m := re.search(r"\b(?:cuantos|numero de|que numero de) (bits|biestables|flip[ -]?flops?|ffs?)\b", t, re.I):
        nums = re.findall(r"(?<![\w.,])\d+(?![\w]|[.,]\d)", t)
        if len(nums) != 1:
            return None
        if re.search(rf"\b(?:hasta|de 0 a|del 0 al) (?:el )?{nums[0]}\b", t, re.I):
            return _calc("dimensionado", f"Biestables para contar de 0 a {nums[0]}", {"estados": str(int(nums[0]) + 1)})
        if re.search(rf"\b(?:modulo|mod|de|entre|distinguir|codificar|representar|contar|direccionar) {nums[0]}\b(?: (?:valores|estados|elementos|simbolos|posiciones|codigos|cosas|cuentas|numeros|combinaciones|niveles))?", t, re.I) and (
                m[1].lower() != "bits" or re.search(rf"{nums[0]} \w*(?:valores|estados|elementos|simbolos|posiciones|codigos|numeros|combinaciones|niveles|letras|colores|teclas|caracteres|personas|alumnos|productos|instrucciones|direcciones)", t, re.I)):
            return _calc("dimensionado", f"Lo que hace falta para {nums[0]} estados", {"estados": nums[0]})
        if m[1].lower() == "bits" and re.search(rf"\b(?:(?:el )?numero|el|escribir|representar) {nums[0]}\b", t, re.I):
            return _calc("bits_necesarios", f"Bits para escribir el {nums[0]}", {"valor": nums[0], "signo": "False"})
        return None
    return None


def _clock(t: str) -> Entry | None:
    if re.search(r"\breloj\b", t, re.I) and (m := re.search(r"(\d+(?:[.,]\d+)?) ?([kmg]?hz)\b.*?\b(?:divide|dividid[oa]|divisor|entre|por)\b[^\d]{0,12}(\d+(?:[.,]\d+)?)\b", t, re.I)):
        from fractions import Fraction
        scale = {"hz": 1, "khz": 10**3, "mhz": 10**6, "ghz": 10**9}[m[2].lower()]
        f_hz = Fraction(m[1].replace(",", ".")) * scale / Fraction(m[3].replace(",", "."))
        if f_hz > 0:
            val_txt = f"{float(f_hz):g} Hz"
            return _calc("reloj", "Reloj dividido: frecuencia y periodo de salida", {"valor": val_txt})
    if re.search(r"\breloj\b", t, re.I) and re.search(r"\b(?:periodo|frecuencia)\b", t, re.I):
        found = re.findall(r"(\d+(?:[.,]\d+)?) ?([kmg]?hz|[nupm]?s)\b", t, re.I)
        if len(found) == 1 and len(re.findall(r"\d+(?:[.,]\d+)?", t)) == 1:
            return _calc("reloj", "La frecuencia y el periodo de un reloj", {"valor": " ".join(found[0])})
        return None
    if re.search(r"\bfrecuencia (?:de reloj )?maxima\b|\bmaxima frecuencia\b|\bperiodo minimo\b", t, re.I):
        parts = {}
        for key, how in (("setup", r"t?_?setup|establecimiento|t_?su"), ("pd_reg", r"t?_?(?:clk|ck|cp)[ -]?(?:to[ -])?q|t_?cq|propagacion del? (?:biestable|flip-?flop|registro)"), ("logica", r"logica|combinacional|puertas")):
            m = re.search(rf"\b(?:{how})\b[^\d?]{{0,25}}?{_TIME}", t, re.I)
            if not m:
                return None
            parts[key] = f"{m[1]} {m[2]}"
        return _calc("fmax", "La frecuencia máxima del reloj", parts) if len(re.findall(_TIME, t, re.I)) == 3 else None
    return None


def _words(raw: str) -> Entry | None:
    """Lo que va con letras: aquí importan las tildes y las mayúsculas."""
    if m := re.search(r"\b(CRC-?(?:8|32))\b (?:de|del texto|de la palabra) [\"«“']?([^\"»”'?]+?)[\"»”']?\s*[.?]?$", raw, re.I):
        return _calc("crc", f"El {m[1].upper()} de un texto", {"mensaje": m[2], "formato": "texto", "preset": "CRC-" + re.sub(r"\D", "", m[1])})
    if re.search(r"\butf-?8\b", raw, re.I) and (m := re.search(r"\b(?:palabra|texto|car[aá]cter|letra|s[ií]mbolo) [\"«“']?([^\"»”'?]+?)[\"»”']?(?: (?:a|en) utf-?8)?\s*[.?]?$", raw, re.I)):
        return _calc("utf8", "Un texto en UTF-8", {"texto": m[1], "dir": "a_bytes"})
    if re.search(r"\buart\b", raw, re.I) and (m := re.search(r"\b(?:car[aá]cter|letra|byte) [\"«“']?(0x[0-9a-f]{2}|\S)[\"»”']?(?=\s|$)", raw, re.I)):
        speed = re.search(r"\b(\d{3,7}) ?(?:baudios|bps|bauds?)\b", raw, re.I)
        how = "impar" if re.search(r"paridad impar", raw, re.I) else "par" if re.search(r"paridad par", raw, re.I) else "ninguna"
        return _calc("uart", "La trama de un carácter por UART", {"byte": m[1], "parity": how} | ({"bauds": speed[1]} if speed else {}))
    return None


def _gates(t: str) -> Entry | None:
    if re.search(r"\bsumador completo\b|\bfull adder\b", t, re.I):
        return _screen("logic", "Sumador completo: tabla de verdad de S = A ⊕ B ⊕ C", "A XOR B XOR C")
    if re.search(r"\bsemisumador\b|\bmedio sumador\b|\bhalf adder\b", t, re.I):
        return _screen("logic", "Semisumador: tabla de verdad de S = A ⊕ B", "A XOR B")
    if m := re.search(r"\bde morgan\b(?: de| a| para)?\s*:?\s*(.+)$", t, re.I):
        expr = m[1].strip(" .?¿")
        if expr and re.search(r"[a-z]", expr, re.I):
            return _screen("logic", "De Morgan: tabla de verdad y forma equivalente", expr.upper())
    if m := re.search(r"\bpuerta (nand|nor|and|or|xor|xnor) de (\d|" + "|".join(_WORDS) + r") entradas\b", t, re.I):
        n = int(_WORDS.get(m[2].lower(), m[2]))
        return _screen("logic", f"Una puerta {m[1].upper()} de {n} entradas: su tabla", f"{m[1].upper()}({', '.join('ABCDEF'[:n])})") if 2 <= n <= 6 else None
    if (m := re.search(r"\b(?:solo |unicamente )?(?:con )?(?:puertas )?(?:solo )?(nand|nor)\b", t, re.I)) and (e := re.search(r"(?:pasa|convierte|implementa|realiza|escribe|haz|expresa)\w* (?:la funcion )?(.*?) (?:a|con|usando|en|solo|unicamente) (?:con |a )?(?:solo |unicamente )?(?:puertas )?(?:solo )?(?:nand|nor)\b", t, re.I)):
        return _calc("convertir", f"Solo con puertas {m[1].upper()}", {"expr": e[1].split("=")[-1].strip(), "destino": m[1].lower()})
    return None


def _machines(t: str) -> Entry | None:
    if m := re.search(r"\bcontador\b.*?\b(?:modulo|mod|de modulo) ?(\d{1,2})\b", t, re.I) or re.search(r"\bcontador (?:(?:ascendente|descendente|binario|sincrono) )*(?:que cuente |que cuenta )?(?:de|desde) 0 (?:a|hasta) (\d{1,2})\b", t, re.I):
        top = int(m[1]) - (0 if re.search(r"\b0 (?:a|hasta)\b", m[0]) else 1)
        rest = t.replace(m[0], " ")
        if re.search(r"\bcuant|\d", rest) or not 1 <= top <= 31:
            return None
        down = re.search(r"\bdescendente\b|\bhacia atras\b", t, re.I)
        return _screen("counter", f"Un contador de {'%d a 0' % top if down else '0 a %d' % top}, con sus biestables", f"{top}..0" if down else f"0..{top}", "1" if re.search(r"\b(?:reversible|ascendente[ /y-]+descendente)\b", t, re.I) else "")
    if m := re.search(r"\b(?:detect\w+|reconoc\w+)\b(?:.*?\b(?:secuencia|patron|cadena))?\s*:?\s*(?:de )?([01]{3,8})\b", t, re.I):
        free = re.search(r"\bsin (?:solap\w*|traslap\w*)\b", t, re.I)
        return _screen("detector", f"Un detector de {m[1]}, con sus estados y su circuito", m[1], "" if free else "1", "mealy" if re.search(r"\bmealy\b", t, re.I) else "moore")
    return None


def digital(text: str) -> Iterator[Entry]:
    t = re.sub(r"\s+", " ", _fold(text)).strip(" ¿?¡!.:")
    for look in (_signed, _floats, _codes, _bases, _sizes, _clock, _gates, _machines):
        try:
            e = look(t)
        except (AcademicCoreError, ValueError, KeyError):
            continue
        if e is not None:
            yield e
            return
    if (e := _words(re.sub(r"\s+", " ", text).strip())) is not None:
        yield e


__all__ = ["digital"]
