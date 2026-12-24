# SPDX-License-Identifier: MIT
"""Lo que manda una UART, un SPI o un I²C dentro de un cronograma (UI-11): qué señal es cada cable, la lectura en filas y textos, ejemplos y ejercicios.

Las cuentas son de ``domain.digital.lineas_serie``. Los tiempos van en nanosegundos, como en ``logic_waves``."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from academic_core.application.logic_waves import Found, Track, as_csv, say_time
from academic_core.domain.digital import lineas_serie as S
from academic_core.errors import ValidationError

PROTOCOLS = (("uart", "UART"), ("spi", "SPI"), ("i2c", "I²C"))
PARITY = (("ninguna", "Sin paridad"), ("par", "Par"), ("impar", "Impar"))
MODES = tuple((str(m), f"{m}: reposo a {m >> 1}, {'segundo' if m & 1 else 'primer'} flanco") for m in range(4))
#: lo que se elige y lo que vale al empezar; los cables vacíos se adivinan por el nombre
USUAL = {"proto": "uart", "line": "", "bauds": "", "bits": "8", "parity": "ninguna", "stops": "1", "inverted": "0",
         "clk": "", "mosi": "", "miso": "", "cs": "", "mode": "0", "word": "8", "order": "1", "scl": "", "sda": ""}
CHOICES = {"proto": {"uart", "spi", "i2c"}, "bits": set("56789"), "parity": set(S.PARIDADES), "stops": {"1", "2"}, "inverted": {"0", "1"}, "mode": set("0123"), "word": {"4", "8", "12", "16", "24", "32"}, "order": {"0", "1"}}
NONE = "-"                                                  # el cable que no está
WIRES = {"uart": ("line",), "spi": ("clk", "mosi", "miso", "cs"), "i2c": ("scl", "sda")}
_GUESS = {"line": r"(u?art|tx|rx|serial|txd|rxd)", "clk": r"(s?clk|sck|clock|reloj)", "mosi": r"(mosi|sdi|si|din|copi|sdo|d(ata)?0?)", "miso": r"(miso|so|dout|cipo)", "cs": r"(n?cs|ss|ce|en|sel)n?", "scl": r"(scl|sck|clk)", "sda": r"(sda|data)"}
MAX_ROWS = 300
_SECOND = Decimal(10**9)


@dataclass(frozen=True)
class Reading:
    lanes: tuple[tuple[str, tuple[tuple[Decimal, Decimal, str], ...]], ...] = ()   # para el dibujo: nombre y trozos
    rows: tuple[tuple[Decimal, Decimal, tuple[str, ...], bool], ...] = ()          # desde, hasta, columnas, si está bien
    heads: tuple[str, ...] = ()
    facts: tuple[tuple[str, str, str], ...] = ()
    notes: tuple[str, ...] = ()
    text: str = ""                                                                 # si todo son letras
    wrong: str = ""
    wires: dict[str, str] = field(default_factory=dict)


def guess(names: list[str], given: dict[str, str]) -> dict[str, str]:
    """Qué señal es cada cable: la elegida; si no, la que se llama así; si no, la primera libre. MISO y CS pueden faltar."""
    proto, out = given["proto"], {}
    for w in WIRES[proto]:
        if given[w] == NONE and w in ("mosi", "miso", "cs") or given[w] in names:
            out[w] = "" if given[w] == NONE else given[w]
    for strict in (True, False):
        for w in WIRES[proto]:
            free = [n for n in names if n not in out.values()]
            if w in out or not free:
                continue
            named = next((n for n in free if any(re.fullmatch(_GUESS[w], part) for part in re.split(r"[^a-z0-9]+", n.lower()))), None)
            if strict and named is None or not strict and w in ("miso", "cs"):
                continue
            out[w] = named or free[0]
    return {w: out.get(w, "") for w in WIRES[proto]}


def _line(t: Track, loose: str = "") -> S.Linea:
    """``loose``: lo que se lee donde el cable está suelto o sin definir."""
    return S.Linea(tuple((a, loose if loose and v == "X" else v) for a, _b, v in t.runs), t.runs[-1][1])


def _hex(v: int | None, bits: int) -> str:
    return "?" if v is None else f"{v:0{(bits + 3) // 4}X}"


def _char(v: int | None) -> str:
    if v is None:
        return ""
    return {0: "NUL", 9: "tabulador", 10: "LF", 13: "CR", 32: "espacio"}.get(v) or (chr(v) if 32 < v < 127 else "")


def _joined(values: list[int | None]) -> str:
    """El mensaje, si todo se puede leer."""
    good = values and all(v is not None and (32 <= v < 127 or v in (9, 10, 13)) for v in values)
    return "".join(chr(v) for v in values).replace("\r", "").replace("\n", " ⏎ ").strip() if good and any(chr(v).isalnum() for v in values) else ""


def bauds(text: str) -> Decimal | None:
    if not text.strip():
        return None
    try:
        v = Decimal(text.strip().replace(" ", "").replace(",", "."))
    except InvalidOperation:
        v = Decimal(0)
    if not v.is_finite() or not 1 <= v <= 10**9:
        raise ValidationError("La velocidad es un número de baudios, como 9600. Vacía, se estima.")
    return v


def _notes(r: S.Lectura) -> list[str]:
    out, many = [], {}
    for code, _d in r.avisos:
        many[code] = many.get(code, 0) + 1
    seen = set()
    for code, d in r.avisos:
        if code in seen:
            continue
        seen.add(code)
        at = f" ({say_time(d[-1])})" if d and isinstance(d[-1], Decimal) else ""
        more = f" Pasa {many[code]} veces." if many[code] > 1 else ""
        out.append({
            "empieza_baja": "La línea empieza a 0: puede que la captura empiece con un dato a medias. Se lee desde que descansa a 1.",
            "pico": f"Hay un pulso demasiado corto para ser un arranque{at}.{more}",
            "cortada": f"La captura se acaba en medio de un dato{at}: ese no se lee.",
            "parada": f"Donde toca la parada hay un 0{at}. Mira la velocidad, los bits y la paridad.{more}",
            "corte": f"La línea se queda a 0 más de una trama{at}: es un corte (break), no un dato.{more}",
            "sin_cambios": "La señal no cambia: no hay nada que leer.", "sin_tramas": "No se encuentra ninguna trama entera.",
            "reposo": f"En este modo el reloj descansa a {d[0] if d else ''}, y aquí descansa al revés: seguramente es otro modo.",
            "sin_seleccion": "La línea de selección no se activa nunca (se activa a 0).",
            "sobran": f"Quedan {d[0] if d else ''} bits sueltos que no llenan una palabra{at}: no se leen.{more}".replace("Quedan 1 bits sueltos que no llenan", "Queda 1 bit suelto que no llena"),
            "justo": "Algún dato cambia justo en el flanco en que se lee. Se ha tomado lo de antes, pero puede que el modo sea otro.",
            "sin_reloj": "El reloj no tiene ningún flanco de los que leen.",
            "a_medias": f"Hay un inicio o un final con {d[0] if d else ''} bits a medias{at}.{more}",
            "final_suelto": f"Hay un final sin inicio{at}: la captura empieza a medias.", "sin_final": "La captura se acaba antes del final.",
            "sin_inicio": "No hay ningún inicio: SDA no baja nunca con SCL a 1. ¿Están cambiadas las dos señales?"}[code])
    return out


def read(found: Found, given: dict[str, str]) -> Reading:
    given = USUAL | given
    wires = guess(list(found.tracks), given)
    needs = {"uart": ("line",), "spi": ("clk",), "i2c": ("scl", "sda")}[given["proto"]]
    if any(not wires[w] for w in needs) or given["proto"] == "spi" and not (wires["mosi"] or wires["miso"]):
        return Reading(wrong=f"Hacen falta {'dos señales' if given['proto'] != 'uart' else 'una señal'} por lo menos.", wires=wires)
    used = [v for v in wires.values() if v]
    if len(set(used)) < len(used):
        return Reading(wrong="La misma señal no puede ser dos cables a la vez.", wires=wires)
    try:
        return {"uart": _uart, "spi": _spi, "i2c": _i2c}[given["proto"]](found, given, wires)
    except ValidationError as exc:
        return Reading(wrong=str(exc), wires=wires)


def _uart(found: Found, g: dict, wires: dict) -> Reading:
    bits = int(g["bits"])
    r = S.uart(_line(found.tracks[wires["line"]]), _SECOND, bauds(g["bauds"]), bits, g["parity"], int(g["stops"]), g["inverted"] == "1")
    lane, rows, k = [], [], 0
    bad_frames = 0
    while k < len(r.trozos):
        t = r.trozos[k]
        if t.tipo == "roto":
            lane.append((t.desde, t.hasta, "!"))
            k += 1
            continue
        frame = [t]
        while k + 1 < len(r.trozos) and r.trozos[k + 1].tipo not in ("arranque", "roto"):
            k += 1
            frame.append(r.trozos[k])
        k += 1
        data = frame[1]
        why = [w for x, w in ((next((x for x in frame if x.tipo == "paridad"), None), "falla la paridad"), (frame[-1], "falta la parada")) if x is not None and not x.bien]
        bad_frames += bool(why)
        lane += [(x.desde, x.hasta, {"arranque": "S", "paridad": "P", "parada": "" if x.bien else "!"}.get(x.tipo, _hex(x.valor, bits) + ("!" if why else ""))) for x in frame]
        rows.append((t.desde, frame[-1].hasta, (say_time(t.desde), _hex(data.valor, bits), "" if data.valor is None else str(data.valor), _char(data.valor), " y ".join(why) or "bien"), not why))
    values = [x.valor for x in r.datos]
    facts = [("Datos", str(len(values)), "")]
    if r.bit:
        rate = _SECOND / r.bit
        facts += [("Velocidad", f"{format(rate.quantize(Decimal(1)), 'f')} baudios", "estimada con el pulso más corto" if r.estimado else "la que has puesto"), ("Un bit", say_time(r.bit), "")]
    facts.append(("Con fallos", str(bad_frames), ""))
    return Reading(((f"Lee {wires['line']}", tuple(lane)),), tuple(rows), ("Empieza", "Hex", "Decimal", "Letra", ""), tuple(facts), tuple(_notes(r)), _joined(values) if bits in (7, 8) else "", wires=wires)


def _spi(found: Found, g: dict, wires: dict) -> Reading:
    bits, line = int(g["word"]), lambda w: _line(found.tracks[wires[w]])
    data = {n: line(n) for n in ("mosi", "miso") if wires[n]}
    r = S.spi(line("clk"), data, line("cs") if wires["cs"] else None, int(g["mode"]), bits, g["order"] == "1")
    lanes = tuple((f"Lee {wires[n]}", tuple((t.desde, t.hasta, _hex(t.valor, bits)) for t in r.trozos if t.linea == n)) for n in data)
    words: dict[Decimal, dict[str, S.Trozo]] = {}
    for t in r.trozos:
        words.setdefault(t.desde, {})[t.linea] = t
    rows = []
    for a, w in words.items():
        cols = [say_time(a)]
        for n in data:
            cols += [_hex(w[n].valor, bits), "" if w[n].valor is None else str(w[n].valor), *([_char(w[n].valor)] if bits == 8 else [])]
        rows.append((a, max(t.hasta for t in w.values()), tuple(cols), all(t.bien for t in w.values())))
    heads = ["Empieza"]
    for n in data:
        heads += [n.upper(), "Decimal", *(["Letra"] if bits == 8 else [])]
    texts = [x for n in data if bits == 8 and (x := _joined([t.valor for t in r.trozos if t.linea == n]))]
    facts = [("Palabras", str(len(words)), f"de {bits} bits")]
    return Reading(lanes, tuple(rows), tuple(heads), tuple(facts), tuple(_notes(r)), " / ".join(texts), wires=wires)


def _i2c(found: Found, _g: dict, wires: dict) -> Reading:
    tracks = [found.tracks[wires[w]] for w in ("scl", "sda")]
    r = S.i2c(*(_line(t, "1") for t in tracks))
    lane, rows, talks, refused = [], [], 0, 0
    where = ""
    for k, t in enumerate(r.trozos):
        then = r.trozos[k + 1] if k + 1 < len(r.trozos) else None
        if t.tipo in ("inicio", "repetido"):
            talks += 1
            lane.append((t.desde, then.desde if then else found.end, "S" if t.tipo == "inicio" else "Sr"))
        elif t.tipo == "final":
            lane.append((t.desde, min(found.end, t.desde + (t.desde - r.trozos[k - 1].desde) if k else found.end), "P"))
        elif t.tipo in ("direccion", "dato"):
            text = _hex(t.valor, 8) if t.tipo == "dato" or t.valor is None else f"{t.valor:02X} {'R' if t.lee else 'W'}"
            lane.append((t.desde, t.hasta, text))
            answer = {"ack": "ACK", "nack": "NACK"}.get(then.tipo, "sin respuesta") if then else "sin respuesta"
            if t.tipo == "direccion":
                where = f"0x{t.valor:02X}" if t.valor is not None else "?"
                note = "nadie contesta" if answer == "NACK" else "general, para todos" if t.valor == 0 and not t.lee else ""
                refused += answer == "NACK"
                rows.append((t.desde, t.hasta, (say_time(t.desde), "Leer de" if t.lee else "Escribir en", where, "" if t.valor is None else str(t.valor), "", answer + (f", {note}" if note else "")), t.bien and answer == "ACK"))
            else:
                note = "ya no quiere más" if answer == "NACK" and t.lee else "no lo acepta" if answer == "NACK" else ""
                rows.append((t.desde, t.hasta, (say_time(t.desde), "Llega" if t.lee else "Va", _hex(t.valor, 8), "" if t.valor is None else str(t.valor), _char(t.valor), answer + (f", {note}" if note else "")), t.bien and (answer == "ACK" or bool(t.lee) and answer == "NACK")))
        else:
            lane.append((t.desde, t.hasta, {"ack": "A", "nack": "N"}.get(t.tipo, "!")))
    data = [t for t in r.trozos if t.tipo == "dato"]
    ups = S.Linea(tuple((a, v) for a, _b, v in tracks[0].runs), found.end).flancos("0", "1")
    gaps = sorted(b - a for a, b in zip(ups, ups[1:], strict=False))
    facts = [("Mensajes", str(talks), "cada inicio, también los repetidos"), ("Datos", str(len(data)), "sin contar las direcciones"), ("Sin respuesta", str(refused), "direcciones con NACK")]
    if gaps:
        facts.append(("Reloj", f"{format((Decimal(10**6) / gaps[len(gaps) // 2]).quantize(Decimal('0.1')).normalize(), 'f').replace('.', ',')} kHz", "el periodo que más se repite"))
    notes = _notes(r)
    if any(v == "X" for t in tracks for _a, _b, v in t.runs):
        notes.append("Donde la línea está suelta o sin definir se lee un 1, que es lo que pone la resistencia de subida.")
    return Reading((("Lee I²C", tuple(x for x in lane if x[1] > x[0])),), tuple(rows), ("Empieza", "", "Hex", "Decimal", "Letra", "Respuesta"), tuple(facts), tuple(notes), _joined([t.valor for t in data]), wires=wires)


# -- ondas hechas aquí: ejemplos y ejercicios

def written(lines: dict[str, S.Linea]) -> str:
    """Un CSV que se abre como cualquier captura."""
    end = min(x.fin for x in lines.values())
    tracks = {}
    for n, x in lines.items():
        cut = [c for c in x.cambios if c[0] < end]
        ends = [t for t, _v in cut[1:]] + [end]
        tracks[n] = Track(n, "seen", tuple((a, b, v) for (a, v), b in zip(cut, ends, strict=True)))
    return as_csv(Found(tracks, end))


def _bit(rate: int) -> Decimal:
    """Lo que dura un bit, en ns enteros: así el fichero lo guarda exacto."""
    return (_SECOND / rate).quantize(Decimal(1))


def samples() -> tuple[tuple[str, str, dict[str, str]], ...]:
    """(nombre, captura, qué se elige)."""
    spi = S.onda_spi({"MOSI": (0x9F, 0, 0, 0), "MISO": (0, 0x20, 0x40, 0x15)}, Decimal(250))
    return (
        ("UART: un saludo", written({"TX": S.onda_uart(b"Hola, mundo", _bit(9600))}), {"proto": "uart"}),
        ("UART con paridad", written({"TX": S.onda_uart(b"OK\r\n", _bit(115200), 7, "par", 2)}), {"proto": "uart", "bits": "7", "parity": "par", "stops": "2"}),
        ("SPI: pedir quién es", written({k: spi[k] for k in ("CS", "CLK", "MOSI", "MISO")}), {"proto": "spi"}),
        ("I²C: leer un registro", written(S.onda_i2c([(0x68, False, [0x3B]), (0x68, True, [0x0A, 0xF4])], Decimal(10000))), {"proto": "i2c"}),
        ("I²C: nadie contesta", written(S.onda_i2c([(0x27, False, [0x55])], Decimal(10000), responde=False)), {"proto": "i2c"}),
    )


TASKS = (("uart", "Leer un dato de UART"), ("rate", "Hallar la velocidad"), ("spi", "Leer un SPI"), ("i2c", "Leer un I²C"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    hint: str
    wave: str
    given: dict[str, str]
    answer: str
    steps: tuple[str, ...]


def task(kind: str, seed: int) -> Task:
    rng = random.Random(f"{kind}-{seed}")
    byte = rng.randrange(1, 255)
    if kind in ("uart", "rate"):
        rate = rng.choice((1200, 2400, 9600, 19200, 38400, 57600, 115200))
        parity = rng.choice(S.PARIDADES) if kind == "uart" else "ninguna"
        byte = byte if kind == "uart" else rng.choice((0x55, 0xA5, 0x2D, 0x96, 0x4D))
        wave = written({"TX": S.onda_uart([byte], _bit(rate), 8, parity)})
        order = " ".join(str(byte >> k & 1) for k in range(8))
        given = {"proto": "uart", "parity": parity}
        if kind == "rate":
            return Task(kind, "La línea manda un dato de 8 bits sin paridad. ¿A cuántos baudios va?", "9600", wave, given, str(rate),
                        (f"El pulso más corto dura {say_time(_bit(rate))}, que es un bit.", f"1 / {say_time(_bit(rate))} = {rate} baudios."))
        said = {"ninguna": "sin paridad", "par": "con paridad par", "impar": "con paridad impar"}[parity]
        return Task(kind, f"La línea va a {rate} baudios, con 8 bits {said} y una parada. ¿Qué dato manda, en hexadecimal?", "41", wave, given | {"bauds": str(rate)}, _hex(byte, 8),
                    (f"Un bit dura {say_time(_bit(rate))}. El primer 0 es el arranque.", f"Detrás van los 8 bits, el de menos peso primero: {order}.", f"Dados la vuelta: {byte:08b} = 0x{byte:02X}." + (" El siguiente es la paridad." if parity != "ninguna" else "")))
    if kind == "spi":
        mode, other = rng.randrange(4), rng.randrange(256)
        w = S.onda_spi({"MOSI": [byte], "MISO": [other]}, Decimal(1000), mode)
        rises = mode in (0, 3)
        return Task(kind, f"Es un SPI en modo {mode} (reposo a {mode >> 1}, se lee en el {'segundo' if mode & 1 else 'primer'} flanco), con el bit de más peso primero. ¿Qué manda MOSI, en hexadecimal?", "9F", written({k: w[k] for k in ("CS", "CLK", "MOSI", "MISO")}),
                    {"proto": "spi", "mode": str(mode)}, _hex(byte, 8), (f"En modo {mode} se lee en los flancos de {'subida' if rises else 'bajada'} del reloj, con CS a 0.", f"MOSI vale ahí {' '.join(f'{byte:08b}')}, que es 0x{byte:02X}."))
    where, reads = rng.randrange(8, 0x78), rng.random() < 0.5
    w = S.onda_i2c([(where, reads, [byte])], Decimal(10000))
    return Task("i2c", "¿Con qué dirección de 7 bits se habla, en hexadecimal, y se escribe (W) o se lee (R)?", "3C W", written(w), {"proto": "i2c"}, f"{where:02X} {'R' if reads else 'W'}",
                ("El inicio es SDA bajando con SCL a 1. SDA se lee mientras SCL está a 1.", f"Los 7 primeros bits son la dirección: {where:07b} = 0x{where:02X}.", f"El octavo es {int(reads)}: {'se lee' if reads else 'se escribe'}. El noveno, la respuesta."))


def judge(text: str, t: Task) -> tuple[bool, str]:
    mine = re.sub(r"0X", "", text.strip().upper())
    if t.kind == "i2c":
        m = re.fullmatch(r"([0-9A-F]{1,2})H?\s*,?\s*([RW])", mine)
        if m is None:
            raise ValidationError("Escribe la dirección y R o W, por ejemplo 3C W.")
        where, way = t.answer.split()
        number, right = int(m[1], 16), int(where, 16)
        if (number, m[2]) == (right, way):
            return True, "Bien."
        if number in (right << 1, right << 1 | 1):
            return False, "Has metido el bit de leer o escribir dentro de la dirección: son solo los 7 primeros bits."
        return False, "La dirección está bien; mira el octavo bit." if number == right else "La dirección no es esa."
    if t.kind == "rate":
        v = bauds(text)
        if v is None:
            raise ValidationError("Escribe un número de baudios.")
        right = Decimal(t.answer)
        return (True, "Bien.") if abs(v - right) <= right / 50 else (False, "No es esa. Busca el pulso más corto: dura un bit.")
    m = re.fullmatch(r"([0-9A-F]{1,2})H?", mine)
    if m is None:
        raise ValidationError("Escribe un dato de 8 bits en hexadecimal, por ejemplo 41.")
    v, right = int(m[1], 16), int(t.answer, 16)
    if v == right:
        return True, "Bien."
    return False, "Los bits son esos, pero al revés." + (" En UART va primero el de menos peso." if t.kind == "uart" else " Aquí va primero el de más peso.") if v == int(f"{right:08b}"[::-1], 2) else "No es ese."


__all__ = ["CHOICES", "MAX_ROWS", "MODES", "NONE", "PARITY", "PROTOCOLS", "TASKS", "USUAL", "WIRES", "Reading", "Task", "bauds", "guess", "judge", "read", "samples", "task", "written"]
