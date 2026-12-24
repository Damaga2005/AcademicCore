# SPDX-License-Identifier: MIT
"""Ejercicios de caché y memoria virtual, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from academic_core.application import logic_cache as C
from academic_core.application import logic_paging as V
from academic_core.application.logic_memory import size_text
from academic_core.errors import ValidationError

TASKS = (("fields", "Partir la dirección"), ("trace", "Aciertos y fallos"), ("time", "Tiempo medio"), ("translate", "Traducir"), ("faults", "Fallos de página"), ("table", "Cuánto ocupa la tabla"))
HINTS = {"fields": "20 8 4", "trace": "FFAFA", "time": "2,5", "translate": "0x1A4", "faults": "9", "table": "4M"}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]


def _comma(v: Decimal) -> str:
    return format(v.normalize(), "f").replace(".", ",")


def _others(answer: str, slips: dict[str, str]) -> tuple[tuple[str, str], ...]:
    return tuple((k, v) for k, v in slips.items() if k != answer)


def _fields(r) -> Task:
    size, line, ways = 1 << r.randint(12, 18), r.choice((16, 32, 64)), r.choice((1, 2, 4, 8))
    c = C.Cache(size, line, ways, bits=32)
    t, i, o = c.fields
    lines = size // line
    whole = lines.bit_length() - 1
    said = lambda *v: " ".join(map(str, v))  # noqa: E731
    return Task("fields", f"Caché de {size_text(size)} bytes con líneas de {line} bytes, {'directa' if ways == 1 else f'de {ways} vías'}, y direcciones de byte de 32 bits. ¿Cuántos bits son la etiqueta, cuántos el {'número de línea' if ways == 1 else 'conjunto'} y cuántos la posición?", (), said(t, i, o),
                _others(said(t, i, o), {said(32 - whole - o, whole, o): f"Has contado líneas, y hay {ways} en cada conjunto: los conjuntos son {lines}/{ways}.", said(o, i, t): "Ese es el orden al revés: la etiqueta son los bits de más peso.", said(32 - i - o + 3, i, o - 3): "La posición cuenta bytes, no palabras de 8."}),
                (f"En una línea hay {line} bytes: {o} bits de posición.", f"{size_text(size)}/{line} = {lines} líneas" + (f", en {ways} vías: {c.sets} conjuntos" if ways > 1 else "") + f": {i} bits.", f"El resto, 32 − {i} − {o} = {t}, es la etiqueta."))


def _trace(r) -> Task:
    while True:
        ways = r.choice((1, 2, 2))
        c = C.Cache(64, 16, ways, r.choice(("lru", "fifo")) if ways > 1 else "lru", bits=8)
        blocks = r.sample(range(8), 4)
        asked = tuple((False, r.choice(blocks) * 16 + r.randrange(16)) for _ in range(8))
        run = C.run(c, asked)
        if 2 <= run.hits <= 5 and any(t.out is not None for t in run.turns):
            break
    word = lambda x: "".join("FA"[t.hit] for t in x.turns)  # noqa: E731
    right = word(run)
    fifo = word(C.run(C.Cache(64, 16, ways, "fifo" if c.policy == "lru" else "lru", bits=8), asked)) if ways > 1 else right
    same = "".join("FA"[a in [x for _w, x in asked[:k]]] for k, (_w, a) in enumerate(asked))
    ever = "".join("FA"[a // 16 in [x // 16 for _w, x in asked[:k]]] for k, (_w, a) in enumerate(asked))
    rule = "" if ways == 1 else ", y se echa " + ("la que hace más que no se usa (LRU)" if c.policy == "lru" else "la que entró antes (FIFO)")
    return Task("trace", f"Caché vacía de 64 bytes, con líneas de 16 bytes, {'directa' if ways == 1 else f'de {ways} vías'}{rule}. Se leen estas direcciones de byte. Escribe A o F para cada una, seguidas.", (", ".join(f"0x{a:02X}" for _w, a in asked),), right,
                _others(right, {ever: "No basta con que ya se haya pedido: otra de su mismo conjunto la ha podido echar.", same: "También es acierto otra dirección de la misma línea.", fifo: "Eso sale con la otra norma para echar líneas."}),
                tuple(f"0x{t.where:02X}: etiqueta {t.tag}, {'línea' if ways == 1 else 'conjunto'} {t.index}. {'Acierto' if t.hit else 'Fallo'}" + (f"; echa la {t.out}" if t.out is not None else "") for t in run.turns))


def _time(r) -> Task:
    hit, miss, rate = r.choice((1, 2, 3)), r.choice((20, 50, 80, 100)), r.choice((2, 4, 5, 8, 10))
    p = Decimal(rate) / 100
    right = hit + p * miss
    return Task("time", f"Mirar la caché cuesta {hit} {'ciclo' if hit == 1 else 'ciclos'} y, cuando falla, traer la línea añade {miss} más. Falla el {rate} % de las veces. ¿Cuántos ciclos cuesta de media un acceso?", (), _comma(right),
                _others(_comma(right), {_comma((1 - p) * hit + p * miss): "La caché se mira siempre, también al fallar: el tiempo de acierto cuenta entero.", _comma(hit + (1 - p) * miss): "Lo que se multiplica por lo que cuesta traer la línea es la parte que falla, no la que acierta."}),
                (f"{hit} + {_comma(p)}·{miss} = {_comma(right)}",))


def _translate(r) -> Task:
    page = r.choice((256, 1024, 4096))
    table = {p: f for p, f in zip(range(8), r.sample(range(16), 8), strict=True)}
    p = r.randrange(1, 8)
    while table[p] == p:
        p = r.randrange(1, 8)
    low = r.randrange(1, page)
    s = V.Space(page, page.bit_length() + 2, page.bit_length() + 3, ", ".join(f"{a}→{b}" for a, b in table.items()), 4)
    k = V.translate(s, (p * page + low,))[0]
    right = f"{k.real:X}"
    return Task("translate", f"Las páginas tienen {size_text(page)} bytes. ¿A qué dirección real va la dirección virtual 0x{k.where:X}?", (f"Página → marco: {s.table}",), right,
                _others(right, {f"{table[p]:X}": "Eso es el marco: falta la posición dentro de la página.", f"{table[p] * page:X}": "Ahí empieza el marco: falta sumar la posición.", f"{table[p] + low:X}": "El marco se multiplica por el tamaño de página antes de sumar la posición."}),
                (f"0x{k.where:X} = {p}·{page} + {low}: página {p}, posición {low}.", f"La página {p} está en el marco {table[p]}.", f"{table[p]}·{page} + {low} = {k.real} = 0x{right}."))


def _faults(r) -> Task:
    rule = r.choice(("fifo", "lru", "opt"))
    while True:
        refs = tuple(r.randrange(1, 6) for _ in range(12))
        got = {x: V.faults(refs, 3, x) for x in ("fifo", "lru", "opt")}
        if len(set(refs)) == 5 and all(a != b for a, b in zip(refs, refs[1:])) and got["fifo"] != got["lru"] != got["opt"]:
            break
    steps = V.replace_pages(refs, 3, rule)
    right = got[rule]
    names = {"fifo": "la que entró antes (FIFO)", "lru": "la que hace más que no se usa (LRU)", "opt": "la que más tardará en volver a usarse (óptimo)"}
    slips = {str(got[x]): f"Eso sale quitando {names[x]}." for x in got if x != rule} | {str(right - 3): "Las tres primeras también son fallos: los marcos empiezan vacíos."}
    return Task("faults", f"Hay 3 marcos vacíos y se piden estas páginas. Cuando no caben se quita {names[rule]}. ¿Cuántos fallos de página hay?", (", ".join(map(str, refs)),), str(right), _others(str(right), slips),
                tuple(f"{s.page}: " + ("fallo" + (f", quita la {s.out}" if s.out is not None else "") if s.fault else "está") + f". Quedan {' '.join('–' if x is None else str(x) for x in s.frames)}" for s in steps))


def _table(r) -> Task:
    page, entry, bits = r.choice((1024, 4096, 8192)), r.choice((2, 4, 8)), r.choice((24, 28, 32))
    s = V.Space(page, bits, bits, "", 4)
    n, size = V.table_size(s, entry)
    return Task("table", f"Direcciones virtuales de {bits} bits, páginas de {size_text(page)} bytes y {entry} bytes por entrada. ¿Cuánto ocupa la tabla de páginas, de un solo nivel? Se puede escribir como 512K o 4M.", (), str(size),
                _others(str(size), {str(n): f"Esas son las entradas: cada una ocupa {entry} bytes.", str((1 << bits) * entry): "Hay una entrada por página, no por dirección."}),
                (f"{bits} − {s.low} = {bits - s.low} bits de página: {size_text(n)} páginas.", f"{size_text(n)}·{entry} = {size_text(size)} bytes."))


def task(kind: str, seed: int) -> Task:
    return {"fields": _fields, "trace": _trace, "time": _time, "translate": _translate, "faults": _faults, "table": _table}[kind](random.Random(f"cache-{kind}-{seed}"))


def _read(kind: str, text: str, size: int) -> str:
    t = text.strip()
    if kind == "fields":
        got = re.findall(r"\d+", t)
        if len(got) != 3:
            raise ValidationError("Van tres números: etiqueta, conjunto y posición. Por ejemplo: 20 8 4.")
        return " ".join(str(int(x)) for x in got)
    if kind == "trace":
        got = re.sub(r"[\s,.;-]", "", t.upper())
        if len(got) != size or set(got) - {"A", "F"}:
            raise ValidationError(f"Van {size} letras: A si acierta y F si falla.")
        return got
    if kind == "time":
        try:
            v = Decimal(t.replace(",", "."))
        except InvalidOperation:
            raise ValidationError("Escribe un número de ciclos.") from None
        if not v.is_finite():
            raise ValidationError("Escribe un número de ciclos.")
        return _comma(v)
    if kind == "translate":
        m = re.fullmatch(r"(?:0x)?([0-9a-f]{1,8})h?", t, re.I)
        if m is None:
            raise ValidationError("Escribe la dirección en hexadecimal, como 0x1A4.")
        return f"{int(m[1], 16):X}"
    m = re.fullmatch(r"(\d+)\s*([kKmMgG]?)[iI]?[bB]?", t)
    if m is None:
        raise ValidationError("Escribe un número.")
    return str(int(m[1]) << {"": 0, "k": 10, "m": 20, "g": 30}[m[2].lower()])


def judge(text: str, t: Task) -> tuple[bool, str]:
    got = _read(t.kind, text, len(t.answer))
    if got == t.answer:
        return True, "Correcto."
    said = dict(t.slips).get(got)
    if said is None and t.kind == "trace":
        k = next(i for i, (a, b) in enumerate(zip(got, t.answer, strict=True)) if a != b)
        said = f"La primera que no es así es la {k + 1}. {t.steps[k]}."
    return False, said or "No es eso."


__all__ = ["HINTS", "TASKS", "Task", "judge", "task"]
