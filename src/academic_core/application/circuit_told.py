# SPDX-License-Identifier: MIT
"""Un circuito contado con palabras, sin figura ni conexiones: «una pila de 9 V alimenta dos resistencias de 100 Ω y 200 Ω en serie».

Se buscan las piezas con su valor, la fuente, cómo se unen («A y B en serie», «A en serie con el paralelo de B y C») y lo que se pide.
Una cantidad que no se sabe de qué es, una unión que admite dos lecturas o una pieza suelta hacen que no se lea: ``None`` o el porqué.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal

_N = r"\d+(?:[.,]\d+)?(?:\s?[·x]\s?10\^?[-−]?\d+)?"
_WORDS = {"kiloohmios": "kΩ", "kilohmios": "kΩ", "megaohmios": "MΩ", "ohmios": "Ω", "ohmio": "Ω", "ohms": "Ω", "ohm": "Ω", "microfaradios": "µF", "nanofaradios": "nF",
          "picofaradios": "pF", "milifaradios": "mF", "milihenrios": "mH", "microhenrios": "µH", "henrios": "H", "henrio": "H", "kilovoltios": "kV", "milivoltios": "mV",
          "voltios": "V", "voltio": "V", "miliamperios": "mA", "microamperios": "µA", "amperios": "A", "amperio": "A", "hercios": "Hz", "kilohercios": "kHz", "vatios": "W",
          "milisegundos": "ms", "microsegundos": "µs", "segundos": "s", "segundo": "s"}
_AMOUNT = re.compile(rf"(?<![\w.,])({_N})\s?(G|M|k|K|m|µ|u|n|p)?(Ω|F|H(?!z)|Hz|V|A|W|s)(?![\wΩ])")
_COUNT = {"dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}
_MANY = re.compile(r"\b(dos|tres|cuatro|cinco|seis|[2-9]|1\d) (?:resistencias?|resistores|condensadores|bobinas|bombillas|lamparas)\b(?: \w+){0,3}? (?:de|con) $")
_REF = r"[rcl]\d*|r[filsgx]"                                       # R1, C, RL, Rf…
_KIND = {"Ω": "R", "F": "C", "H": "L"}
_SOURCE = r"\b(?:pilas?|bateria|fuente|generador|alimentacion|alimentad[oa]s?|alimenta(?:mos|n)?|conect\w+|enchuf\w+|tension|voltaje|señal|entrada|recibe|aplica\w*|someten?|red)\b"
_ASKING = re.compile(r"\b(?:que|cual|cuales|cuanto|cuanta|cuantos|calcul\w+|hall\w+|determin\w+|obten\w*|encuentr\w+|averigu\w+)\b")


class NotTold(ValueError):
    """Se ve de qué circuito habla, pero falta o sobra algo: el mensaje lo dice. ``sure``: lo que cuenta no es una red sencilla, lo lea quien lo lea."""

    def __init__(self, why: str, sure: bool = False) -> None:
        super().__init__(why)
        self.sure = sure


@dataclass
class Part:
    ref: str
    value: str
    text: str                                                     # como lo dice el enunciado
    nodes: tuple[str, str] = ("", "")


@dataclass
class _Told:
    parts: list[Part] = field(default_factory=list)
    source: tuple[str, str, str] | None = None                    # tipo (V o I), valor, cómo se dice
    inner: Part | None = None                                     # la resistencia interna
    freq: str = ""
    charge: str = ""                                              # la tensión a la que ya está cargado el condensador
    through: bool = False                                         # la corriente dada es la que circula, no la de una fuente
    at: str = ""                                                  # el instante por el que se pregunta
    cells: int = 1                                                # pilas iguales, una detrás de otra
    branches: list[Part] = field(default_factory=list)            # la primera pieza de cada rama: por ella pasa la corriente de la rama


def _fold(t: str) -> str:
    """Minúsculas y sin acentos, letra a letra: las posiciones no cambian."""
    out = []
    for c in t:
        d = unicodedata.normalize("NFD", c)[0] if c not in "ñÑ" else "ñ"
        out.append(d.lower() if len(d.lower()) == 1 else d)
    return "".join(out)


def _tidy(text: str) -> str:
    text = re.sub(r"\s+", " ", text.replace("Ω", "Ω").replace("μ", "µ")).strip()
    text = re.sub(r"\b(" + "|".join(sorted(_WORDS, key=len, reverse=True)) + r")\b", lambda m: _WORDS[m[1].lower()], text, flags=re.I)
    # «de 10, 20 y 30 Ω»: la unidad vale para todas
    shared = re.compile(rf"(?<![\w.,])({_N})(, | y )(?={_N}(?:(?:, | y ){_N})* ?((?:G|M|k|K|m|µ|u|n|p)?(?:Ω|F|H(?!z)))(?![\wΩ]))")
    return shared.sub(lambda m: f"{m[1]} {m[3]}{m[2]}", text)


def _spice(number: str, prefix: str | None) -> str:
    number = re.sub(r"\s?[·x]\s?10\^?([-−]?\d+)", r"e\1", number.replace(",", ".")).replace("−", "-")
    return number + {"G": "G", "M": "meg", "K": "k", "µ": "u", None: "", "": ""}.get(prefix, prefix or "")


def _sentences(text: str) -> tuple[str, str]:
    """Lo que cuenta y lo que pregunta."""
    said, asked = [], []
    for piece in re.split(r"(?<=[.;?!])\s+|(?=¿)", text):
        if not piece.strip():
            continue
        f = _fold(piece)
        cut = _ASKING.search(f)
        if "¿" in piece or (cut and cut.start() < 4) or (asked and re.match(r"\s*(?:\w\)|y )", f)):
            asked.append(piece)
        elif cut and re.match(r"(?:calcul|hall|determin|obten|encuentr|averigu)", cut[0]):          # «…en serie, calcula la corriente»
            said.append(piece[:cut.start()])
            asked.append(piece[cut.start():])
        else:
            said.append(piece)
    return " ".join(said), " ".join(asked)


_GEAR = r"bombillas?|lamparas?|planchas?|faros?|estufas?|calefactor(?:es)?|radiador(?:es)?|hornos?|tostador(?:a|as|es)?|secador(?:es)?|hervidor(?:es)?|calentador(?:es)?|focos?"
_RATED = re.compile(rf"\b(?P<what>{_GEAR}|otr[ao]s?)(?P<of>(?: \w+){{0,2}}? de) (?P<w>{_N}) ?(?P<k>k?)w\b(?P<at>(?: (?:a|y|para)|,| ?/) ?(?P<v>{_N}) ?v\b(?! (?:de|en) (?:la )?(?:red|fuente))(?: cada una)?)?")


def _by_power(said: str, asked: str) -> tuple[str, str, dict[str, str]]:
    """«Una bombilla de 60 W y otra de 40 W a 230 V»: cada aparato, por su resistencia V²/P. Lo leído y la pregunta con ellas, y cómo se dijo cada una.

    Si solo se da una tensión es a la vez la suya y la de la red, y eso vale si van en paralelo o si es uno solo."""
    said = re.sub(rf"(?i)\b((?:{_GEAR}|otr[ao]s?) de) ({_N} ?V) ?(?:y|,|/) ?({_N} ?k?W)\b", r"\1 \3 y \2", said)
    f = _fold(said)
    found = list(_RATED.finditer(f))
    if not found or found[0]["what"].startswith("otr"):
        return said, asked, {}
    volts = re.findall(rf"({_N}) ?v\b", f)
    own = [m for m in found if m["v"]]
    if len(volts) == 1:
        own, rated = [], volts[0]
        if re.search(r"\bserie\b", f) or "paralelo" not in f and (len(found) > 1 or found[0]["what"].endswith("s")):
            raise NotTold("no sé para qué tensión son los aparatos, o cómo se unen: con una potencia hace falta la tensión a la que la dan", sure=True)
    elif not volts or len(own) != len(found) and not (len(own) == 1 and own[0] is found[-1]):
        raise NotTold("no sé para qué tensión es cada aparato: di «de 60 W y 230 V»", sure=True)
    else:
        rated = own[-1]["v"]
    named: dict[str, str] = {}
    of_kind: dict[str, set[str]] = {}
    out, last, kind, by_watts = [], 0, "", {}
    for m in found:
        kind = kind if m["what"].startswith("otr") else m["what"]
        watts, at = Decimal(_plain(m["w"])) * (1000 if m["k"] else 1), Decimal(_plain(m["v"] if own and m["v"] else rated))
        if not watts or not at:
            raise NotTold("un aparato de 0 W o de 0 V no dice su resistencia")
        ohms = f"{(at * at / watts).quantize(Decimal('1e-12')).normalize():f} Ω"
        named[ohms] = f"{said[m.start('w'):m.end('w')]} {'kW' if m['k'] else 'W'} a {str(at).replace('.', ',')} V, V²/P = {float(at * at / watts):.4g} Ω".replace(".", ",")
        of_kind.setdefault(re.sub(r"(?<=[aeiou])s$|(?<=r)es$", "", kind), set()).add(ohms)
        by_watts.setdefault(watts, ohms)
        many = m["what"].endswith("s")
        out += [said[last:m.start()], ("otras" if many else "otra") if m["what"].startswith("otr") else "bombillas" if many else "bombilla", " de ", ohms]
        last = m.end() if own else m.end("k") + 1
    out.append(said[last:])
    return "".join(out), _asked_gear(asked, of_kind, by_watts), named


def _plain(number: str) -> str:
    return _spice(number, "")


def _asked_gear(asked: str, of_kind: dict[str, set[str]], by_watts: dict[Decimal, str]) -> str:
    """«la de 40 W», «la plancha», «cada bombilla»: en la pregunta, por su resistencia."""
    def watts(m: re.Match) -> str:
        if (one := by_watts.get(Decimal(_plain(m[1])) * (1000 if m[2] else 1))) is None:
            raise NotTold(f"no sé de qué son los {m[0]}")
        return one
    asked = re.sub(rf"({_N}) ?(k?)W\b", watts, asked)
    f, out, last = _fold(asked), [], 0
    for m in re.finditer(rf"\b(la|el|cada|una|las|los) ({_GEAR})\b(?! de {_N})(?! (?:\w+ )?de {_N})", f):
        kind = re.sub(r"(?<=[aeiou])s$|(?<=r)es$", "", m[2])
        mine = of_kind.get(kind, set())
        if m[1] in ("cada", "las", "los"):
            new = "cada una"
        elif len(mine) == 1:
            new = "la de " + next(iter(mine))
        else:
            raise NotTold(f"no sé cuál es «{asked[m.start():m.end()]}»: di su potencia")
        out += [asked[last:m.start()], new]
        last = m.end()
    return "".join(out) + asked[last:]


def _read_parts(said: str) -> tuple[_Told, str]:
    """Las piezas y, en su sitio, una marca ``‹k›`` por cada una: lo que queda es cómo se unen."""
    told, f, out, last = _Told(), _fold(said), [], 0
    free = {"R": 1, "C": 1, "L": 1, "D": 1}
    named = {m[1].upper() for m in re.finditer(rf"\b({_REF})\b", f)}
    kind_before, about = "", ""                                   # ``about``: «por la de 100 Ω…», una pieza ya nombrada

    def name(kind: str) -> str:
        while f"{kind}{free[kind]}" in named:
            free[kind] += 1
        free[kind] += 1
        return f"{kind}{free[kind] - 1}"
    for m in _AMOUNT.finditer(said):
        before, gap = f[max(0, m.start() - 60):m.start()], f[last:m.start()]
        value, unit, words = _spice(m[1], m[2]), m[3], m[0].replace("K", "k")
        out.append(said[last:m.start()])
        last = m.end()
        if unit == "Hz":
            if told.freq:
                raise NotTold("hay dos frecuencias")
            told.freq = words.replace(",", ".")
        elif unit in "VA" and (led := re.search(r"\b(led|diodo)\b", gap)):
            if unit == "A":
                raise NotTold(f"no sé qué hacer con los {words} del {led[1]}")
            told.parts.append(Part(name("D").replace("D", "VD"), value, f"{led[1]} con {words}"))
            out.append(f" ‹{len(told.parts) - 1}› ")
        elif unit == "V" and re.search(r"\bcargad[oa]s? (?:\w+ ){0,2}(?:a|con) $", gap):
            told.charge = value
        elif unit in "VA":
            here = about or re.search(rf"\b(?:en|por|de|a) (?:(?:{_REF})\b|(?:el|la|una|esa|esta|cada) (?:resistencia|condensador|bobina|de)\b)[^‹]*$", gap)
            if here and re.search(r"\b(?:tension|voltaje|caida|corriente|intensidad|hay|cae|circula|pasa)\b", gap) and not re.search(r"\b(?:pila|bateria|fuente|generador|aliment|conect)", gap):
                raise NotTold(f"los {words} son de una pieza, no de la fuente: escribe las conexiones", sure=True)
            if unit == "A" and re.search(r"\b(?:circula|pasa|atraviesa|recorre)\w*\b", gap):
                told.through = True
            total = unit == "A" and re.search(r"\b(?:corriente|intensidad) total (?:es |vale )?(?:de |= ?)?$", gap)
            near = total or told.through or re.search(r"\bentre (?:sus|los) (?:extremos|bornes) (?:\w+ ){0,5}$", gap) or re.search(_SOURCE, gap) or \
                (unit == "V" and re.search(r"\b(?:a|con|v\w{0,3} ?=|v\w{0,3} de) $", gap)) or \
                (kind_before in ("Hz", "") and re.search(_SOURCE, before))
            if not near:
                raise NotTold(f"no sé de qué son los {words}")
            if told.source:
                raise NotTold("hay más de una fuente")
            told.source = ("V" if unit == "V" else "I", value, words)
            if unit == "V" and (cells := re.search(r"\b(dos|tres|cuatro|cinco|seis|[2-9]) (?:pilas|baterias)(?: iguales)? de $", gap)) and \
                    (after := re.match(r" (?:cada una )?en serie\b(?! con)", said[m.end():])):
                told.cells = _COUNT.get(cells[1]) or int(cells[1])
                last = m.end() + after.end()
            out.append(" ‹V› ")
        elif unit in _KIND:
            kind = _KIND[unit]
            if unit == "Ω" and (other := re.search(r"\b(?:reactancia|impedancia)[^,;.‹]{0,30}$|\b[xz][lc]? ?(?:=|:|de|es de) ?$", gap)):
                raise NotTold(f"los {words} son una {'impedancia' if 'imp' in other[0] or other[0].startswith('z') else 'reactancia'}, no una resistencia: escribe la bobina o el condensador y la frecuencia", sure=True)
            if kind == "R" and re.search(r"(?:resistencia|r) interna[^,;]{0,12}$", gap):
                told.inner = Part("Ri", value, f"la interna, {words}")
            else:
                again = [p for p in told.parts if p.value == value and p.ref[0] == kind]
                if again and re.search(r"\b(?:por|en) (?:la|el)(?: (?:resistencia|condensador|bobina))? de $", gap):
                    about = words
                    continue
                given = re.search(rf"\b({_REF}) ?(?:=|:|de|\(|vale|es de) ?$", gap)
                many = _MANY.search(before)
                # «dos resistencias de 100 Ω y 200 Ω» son dos y se nombran las dos; «tres de 30 Ω» son tres iguales
                n = 1 if given or not many else _COUNT.get(many[1]) or int(many[1])
                if n > 1 and re.match(r"\s*(?:,|y\b|e\b)\s*(?:de |otra de )?" + _N, said[m.end():]):
                    n = 1
                for _ in range(n):
                    ref = given[1].upper() if given else name(kind)
                    if any(p.ref == ref for p in told.parts):
                        raise NotTold(f"{ref} sale dos veces con valor")
                    told.parts.append(Part(ref, value, words))
                    out.append(f" ‹{len(told.parts) - 1}› ")
        else:
            raise NotTold(f"no sé de qué son los {words}")
        kind_before = unit
    out.append(said[last:])
    marked = re.sub(r"\s+", " ", "".join(out))
    if told.cells == 1 and re.search(r"\b(?:dos|tres|cuatro|cinco|seis|[2-9]|otr[ao]s?) (?:pilas?|baterias?|fuentes?|generador(?:es)?)\b", _fold(marked)):
        raise NotTold("hay más de una fuente: escribe las conexiones")
    if left := re.search(r"(?<![\w‹.,])\d+(?:[.,]\d+)?(?![\w›])", re.sub(r"\b\d+(?= (?:resistencias?|resistores|condensadores|bobinas|piezas|componentes|ramas)\b)|(?<=\brama )\d", "", marked)):
        raise NotTold(f"no sé qué hacer con el {left[0]}")
    for many in re.finditer(r"\b(dos|tres|cuatro|cinco|seis|[2-9]|1\d) (resistencias|resistores|condensadores|bobinas|bombillas|lamparas)\b", _fold(marked)):
        kind = {"c": "C", "bob": "L"}.get(many[2][:3] if many[2][0] == "b" else many[2][0], "R")
        n, there = _COUNT.get(many[1]) or int(many[1]), sum(p.ref[0] == kind for p in told.parts) + (kind == "R" and told.inner is not None)
        if there < n:
            raise NotTold(f"se habla de {many[1]} {many[2]} y solo veo el valor de {there}", sure=True)
    return told, marked


_SER, _PAR, _BRANCH = "serie", "paralelo", "rama"
#: por dónde empieza lo de cada rama: «la primera tiene…», «una rama con…», «otra con…», «la de abajo»
_WAY = (r"|(?P<way>\b(?:la |una |otra |en )*(?:(?:primera|segunda|tercera|cuarta|quinta)(?: rama)?|(?:una|otra) rama|rama (?:\d|de (?:arriba|abajo|la izquierda|la derecha)|superior|inferior|izquierda|derecha|central)"
        r"|(?:una|otra) (?=con\b|tiene\b|formada\b)|de (?:arriba|abajo|en medio))\b)")


def _tokens(told: _Told, marked: str, apart: set[int] = frozenset()) -> list[str]:
    """La frase reducida a piezas (``‹0›``), ``serie``, ``paralelo``, ``con``, ``y`` y ``conjunto``."""
    f = _fold(marked)
    refs = {p.ref.lower(): k for k, p in enumerate(told.parts)}
    out: list[str] = []
    word = re.compile(rf"‹(\d+|v)›|\b({_REF})\b|\b(serie|paralelo)s?\b|\bdivisor\b|\bcon\b|\by\b|,|\b(?:ellas|ellos|ambas|ambos|conjunto|anterior(?:es)?|asociacion anterior|todo(?: ello)?)\b" + (_WAY if re.search(r"\bramas?\b", f) else ""))
    bare = []
    for m in word.finditer(f):
        if m[1] and m[1] != "v":
            out.append(f"‹{m[1]}›")
        elif m[2]:
            if m[2] in refs:
                if not re.match(r" ?(?:=|:|de|\(|vale|es de)? ?‹", f[m.end():]):          # «R1 = 10 Ω» ya está en su marca
                    out.append(f"‹{refs[m[2]]}›")
                    bare.append(refs[m[2]])
            elif m[2] != "l" and re.fullmatch(r"[rcl]\d+", m[2]):
                raise NotTold(f"no se da el valor de {m[2].upper()}")
        elif m[3]:
            out.append(m[3])
        elif m[0] == "divisor":
            out.append(_SER)
        elif m[0] == "con":
            if out and out[-1] in (_SER, _PAR) and re.match(r"\W*(?:(?:una?|otr[ao]s?|el|la|las|los|este|esta|de|dos|tres|cuatro|ell[ao]s|amb[ao]s) |‹|r\d|c\d|l\d|c\b|l\b)", f[m.end():]):
                out.append("con")
        elif m[0] in ("y", ","):
            out.append(m[0])
        elif m.lastgroup == "way":
            out.append(_BRANCH)
        elif m[0].startswith(("conjunto", "anterior", "asoc", "ell", "amb", "todo")):
            out.append("conjunto")
    # primero se dan los valores («R1 = 10 Ω, R2 = 20 Ω») y luego se unen por su nombre: solo cuenta lo segundo
    if bare:
        if set(bare) != set(range(len(told.parts))) - apart:
            raise NotTold("no se dice cómo se conectan todas las piezas")
        first = next(i for i, t in enumerate(out) if t == f"‹{bare[0]}›" and out.count(t) > 1) if any(out.count(f"‹{k}›") > 1 for k in bare) else 0
        firsts = [i for k in set(bare) for i in [out.index(f"‹{k}›")] if out.count(f"‹{k}›") > 1]
        out = [t for i, t in enumerate(out) if i not in firsts] if first or firsts else out
    # «en serie con» y detrás la fuente: no une piezas
    return [t for i, t in enumerate(out) if not (t == "con" and not any(x.startswith("‹") or x in (_SER, _PAR, "conjunto") for x in out[i + 1:]))]


def _some_of_them(told: _Told, marked: str) -> object | None:
    """«Tres resistencias iguales, dos de ellas en paralelo y la tercera en serie»: solo si son iguales da lo mismo cuáles sean."""
    f = re.sub(r"\s+", " ", _fold(marked))
    m = re.search(r"\b(dos|tres|cuatro) (?:de ellas |de ellos |estan |conectad[ao]s )*en (serie|paralelo)\b(?! con)[^.;‹]{0,20}?(?:,|\by\b)[^.;‹]{0,12}?\b(?:la|el|las|los) (tercer[ao]|cuart[ao]|quint[ao]|otr[ao]s?(?: dos| tres)?|restantes?)"
                  r"[^.;‹]{0,24}\ben (serie|paralelo)\b", f)
    if m is None:
        if re.search(r"\b(?:una|uno|dos|tres|algunas) de ell[ao]s\b", f):
            raise NotTold("no veo cuáles son las que se unen: ponles nombre (R1, R2…)", sure=True)
        return None
    k, n = _COUNT[m[1]], len(told.parts)
    rest = {"o": n - k if m[3].endswith("s") else 1, "r": 1 if m[3] == "restante" else n - k}.get(m[3][0], 1) if " " not in m[3] else _COUNT[m[3].split()[1]]
    if len({(p.ref[0], p.value) for p in told.parts}) != 1 or k + rest != n or m[2] == m[4]:
        raise NotTold("no veo cuáles son las que se unen: ponles nombre (R1, R2…)", sure=True)
    return _join(m[4], [_join(m[2], list(range(k))), *range(k, n)])


def _graft(told: _Told, marked: str) -> tuple[str, list[tuple[int, str, int]]]:
    """«En paralelo con R2 se conecta una carga RL = 6 kΩ»: se aparta la frase y se pone después sobre la pieza que nombra."""
    refs, more = {p.ref.lower(): k for k, p in enumerate(told.parts)}, []

    def take(m: re.Match) -> str:
        if m[2] not in refs or refs[m[2]] == int(m[3]):
            return m[0]
        more.append((refs[m[2]], m[1], int(m[3])))
        return "."
    f = _fold(marked)
    rest = re.sub(rf"(?:^|(?<=[.;,])|\by) ?en (serie|paralelo) con (?:la resistencia |el condensador |la bobina )?({_REF}) (?:se |hay |conecta|coloca|pone|añade|monta|esta )[^.;‹]*‹(\d+)›", take, f)
    return (rest, more) if more else (marked, [])


def _put(node, at: int, kind: str, new: int):
    if isinstance(node, int):
        return _join(kind, [node, new]) if node == at else node
    return _join(node[0], [_put(x, at, kind, new) for x in node[1]])


def _branches(tokens: list[str], told: _Told, said: str) -> object:
    """«Dos ramas en paralelo: la primera tiene A y B, la segunda C»: dentro de una rama todo va seguido si no se dice otra cosa."""
    cuts = [i for i, t in enumerate(tokens) if t == _BRANCH]
    many = re.search(r"\b(dos|tres|cuatro|cinco|seis|[2-9]) ramas\b", _fold(said))
    if len(cuts) < 2 or (many and (_COUNT.get(many[1]) or int(many[1])) != len(cuts)):
        raise NotTold("no veo qué hay en cada rama: di «la primera tiene…, la segunda…»", sure=True)
    before = [t for t in tokens[:cuts[0]] if t not in (",", "y", _PAR)]
    first = [int(t[1:-1]) for t in before if t.startswith("‹")]
    if before[len(first):] not in ([], [_SER, "con"], [_SER]) or any(not t.startswith("‹") for t in before[:len(first)]) or (first and _SER not in before):
        raise NotTold("no veo cómo se une lo de antes de las ramas", sure=True)
    ways = []
    for a, b in zip(cuts, [*cuts[1:], len(tokens)]):
        mine = tokens[a + 1:b]
        while mine and mine[-1] in (_PAR, ",", "y", "con"):       # «…y la segunda con 8 Ω, en paralelo»
            mine.pop()
        left = _Reader(mine).whole()
        if not left:
            raise NotTold("hay una rama sin nada", sure=True)
        ways.append(_join(_SER, left) if len(left) > 1 else left[0])

    def head(x) -> Part | None:                                   # por la que pasa toda la corriente de la rama
        if isinstance(x, int):
            return told.parts[x]
        return next((told.parts[y] for y in x[1] if isinstance(y, int)), None) if x[0] == _SER else None
    told.branches = [p for x in ways if (p := head(x))] if all(head(x) for x in ways) else []
    group = _join(_PAR, ways)
    return _join(_SER, [*first, group]) if first else group


Node = object                                                     # una pieza (int) o ("serie" | "paralelo", [Node…])


def _join(kind: str, items: list) -> tuple:
    flat = []
    for x in items:
        flat += x[1] if isinstance(x, tuple) and x[0] == kind else [x]
    return kind, flat


class _Reader:
    def __init__(self, tokens: list[str]) -> None:
        self.t, self.i = tokens, 0

    def see(self, k: int = 0) -> str:
        return self.t[self.i + k] if self.i + k < len(self.t) else ""

    def skip(self) -> None:
        while self.see() in ("y", ","):
            self.i += 1

    def some(self) -> list:
        """Una lista de piezas o de grupos: «A, B y el paralelo de C y D»."""
        out: list = []
        while True:
            self.skip()
            t = self.see()
            if t.startswith("‹"):
                out.append(int(t[1:-1]))
                self.i += 1
            elif t in (_SER, _PAR) and self.see(1) != "con" and self._opens():
                self.i += 1
                inside = self.some()
                if len(inside) < 2:
                    raise NotTold(f"no veo qué está en {t}")
                out.append(_join(t, inside))
            else:
                return out

    def _opens(self) -> bool:
        """«el paralelo de A y B»: detrás vienen las piezas. «A y B en paralelo»: las piezas ya se han dicho."""
        k = self.i + 1
        while k < len(self.t) and self.t[k] in ("y", ","):
            k += 1
        return k < len(self.t) and self.t[k].startswith("‹")

    def whole(self):
        left: list = []
        chained = False                                           # lo último ha sido «… con B»
        while True:
            self.skip()
            same = chained and self.t[self.i - 1] == "y"
            t = self.see()
            if not t:
                break
            chained = False
            if t == "conjunto":                                   # lo dicho hasta aquí
                self.i += 1
                if not left:
                    raise NotTold("no veo a qué conjunto se refiere")
                continue
            if t in (_SER, _PAR) and (self.see(1) == "con" or not self._opens()):
                if self.see(1) == "con":
                    self.i += 2
                    if self.see() == "conjunto":                  # «en serie con ellas, una de 8 Ω» o «C, en serie con el conjunto»
                        self.i += 1
                        same = False
                        if not self.see() or self.see() in (_SER, _PAR):
                            if len(left) != 2:
                                raise NotTold("no sé cómo se une ese conjunto")
                            left = [_join(t, left)]
                            continue
                    if same:                                      # «A en serie con B y en paralelo con C»: ¿C con A, o con A y B?
                        raise NotTold(f"«y en {t} con» se puede entender de dos maneras: di «y este conjunto en {t} con…» o escribe las conexiones", sure=True)
                    right = self.some()
                    if self.see() in (_SER, _PAR) and self.see(1) != "con" and len(right) > 1 and self.see() != t:
                        right = [_join(self.see(), right)]         # «A en serie con B y C en paralelo»
                        self.i += 1
                    if not left or not right:
                        raise NotTold(f"no veo qué está en {t}")
                    left, chained = [_join(t, left + right)], True
                else:
                    self.i += 1
                    if len(left) > 1:
                        left = [_join(t, left)]
                    elif left and isinstance(left[0], tuple) and left[0][0] != t:
                        raise NotTold(f"no veo qué está en {t}", sure=True)
                    elif not left:
                        raise NotTold(f"no veo qué está en {t}")
                continue
            before = self.i
            left += self.some()
            if self.i == before:
                raise NotTold("no entiendo cómo se une todo")
        return left


def _discharge(told: _Told, asked: str) -> dict:
    """Un condensador ya cargado que se vacía en una resistencia: sin fuente."""
    if sorted(p.ref[0] for p in told.parts) != ["C", "R"] or told.source or told.inner or told.freq or not told.charge:
        raise NotTold("para una descarga hacen falta el condensador, la tensión a la que está cargado y una resistencia, y nada más")
    for p in told.parts:
        p.nodes = ("a", "0")
    asks, notes = _asks(asked, told, (_PAR, [0, 1]), "a", False)
    cap = next(p for p in told.parts if p.ref[0] == "C")
    return {"text": "\n".join(f"{p.ref} a 0 {p.value}" + (f" IC={told.charge}" if p is cap else "") for p in told.parts), "asks": asks or [f"x({cap.ref})"],
            "read": [f"{cap.ref} = {cap.text}, cargado a {told.charge.replace('.', ',')} V, se descarga en la resistencia de {next(p for p in told.parts if p is not cap).text}", *notes]}


def _amp(told: _Told, said: str, asked: str) -> dict | None:
    """Inversor y no inversor: los dos montajes que se nombran sin decir las conexiones."""
    f = _fold(said + " " + asked)
    if not re.search(r"\b(?:no )?inversor\b", f) or not re.search(r"amplificador|operacional", f):
        return None
    if [p.ref[0] for p in told.parts] != ["R", "R"] or told.source is None or told.source[0] != "V" or told.inner or told.freq:
        raise NotTold("para un amplificador inversor o no inversor hacen falta sus dos resistencias y la tensión de entrada")
    a, b = told.parts
    back = [p for p in (a, b) if re.search(rf"realimentacion[^,.;]{{0,12}}{re.escape(_fold(p.text))}|{re.escape(_fold(p.text))} (?:de|en la) realimentacion", f)] or \
        [p for p in (a, b) if p.ref in ("RF", "R2")]
    if len(back) != 1:
        raise NotTold("no sé cuál de las dos resistencias es la de realimentación")
    one = b if back[0] is a else a
    straight = "no inversor" in f
    lines = [f"V1 in 0 {told.source[1]}", f"{one.ref} {'n 0' if straight else 'in n'} {one.value}", f"{back[0].ref} n out {back[0].value}", f"O1 {'in' if straight else '0'} n out"]
    return {"text": "\n".join(lines), "asks": ["V(out)"], "read": [f"Amplificador {'no ' if straight else ''}inversor con op-amp ideal: {one.ref} = {one.text} "
                                                                   f"{'de la entrada − a masa' if straight else 'a la entrada'} y {back[0].ref} = {back[0].text} de realimentación",
                                                                   f"Entrada de {told.source[2]}"]}


def _place(node, a: str, b: str, parts: list[Part], fresh) -> None:
    if isinstance(node, int):
        parts[node].nodes = (a, b)
    elif node[0] == _PAR:
        for x in node[1]:
            _place(x, a, b, parts, fresh)
    else:
        for k, x in enumerate(node[1]):
            c = b if k == len(node[1]) - 1 else fresh()
            _place(x, a, c, parts, fresh)
            a = c


def _say(node, parts: list[Part]) -> str:
    if isinstance(node, int):
        return parts[node].ref
    return "(" + (" + " if node[0] == _SER else " ∥ ").join(_say(x, parts) for x in node[1]) + ")"


def _targets(clause: str, told: _Told) -> list[Part]:
    """Las piezas por las que se pregunta: por su nombre, por su valor, por su clase o «cada una»."""
    f = _fold(clause)
    got = [p for p in told.parts if re.search(rf"\b{p.ref.lower()}\b", f)]
    got += [p for m in _AMOUNT.finditer(clause) if m[3] in _KIND for p in told.parts if p.value == _spice(m[1], m[2]) and p.ref[0] == _KIND[m[3]] and p not in got]
    if got:
        return got
    if re.search(r"\bcarga\b", f) and (load := [p for p in told.parts if p.ref == "RL"]):
        return load
    if told.branches and re.search(r"\bramas?\b", f):
        return told.branches if re.search(r"\bcada\b|\bramas\b", f) else []
    of = {"R": r"(?:cada|las|ambas|una de las) (?:una|resistencias?|dos|tres)\b", "C": r"\bcondensador", "L": r"\bbobina", "": r"\bcada (?:uno|elemento|componente|pieza)\b", "V": r"\b(?:led|diodo)\b"}
    for kind, words in of.items():
        if re.search(words, f):
            return [p for p in told.parts if p.ref.startswith(kind)]
    if re.search(r"\b(?:la|una|esa) resistencia\b(?! (?:equivalente|total|interna))", f):
        only = [p for p in told.parts if p.ref[0] == "R"]
        return only if len(only) == 1 else []
    return []


def _asks(asked: str, told: _Told, node, top: str, whole: bool) -> tuple[list[str], list[str]]:
    """Los pedidos que se entienden y, de los que no, un aviso."""
    out, notes = [], []
    tail = f"@{told.freq.replace(' ', '').replace('µ', 'u')}" if told.freq else ""
    parts, src = told.parts, told.source
    series = node[1] if isinstance(node, tuple) and node[0] == _SER else [node]
    lead = told.inner or next((parts[x] for x in series if isinstance(x, int)), None)      # por ella pasa toda la corriente

    def across(p: Part) -> str:
        return f"V({p.nodes[0]})" if p.nodes[1] == "0" else f"V({p.nodes[0]},{p.nodes[1]})"
    clauses, at = [], 0
    for m in re.finditer(r"[.;?,](?!\d)|\by (?=(?:la|el|las|los|que|cual|cuanto|en|por)\b)|$", _fold(asked)):
        clauses.append(asked[at:m.start()])
        at = m.end()
    clauses = [c for c in clauses if c.strip(" ¿.")]
    verb = ""
    for c in clauses:
        f, who = _fold(c), _targets(c, told)
        said = [k for k, words in (("I", r"corriente|intensidad|amperi"), ("P", r"potencia|vatios|consum|disip"), ("V", r"tension|voltaje|caida|salida|voltios")) if re.search(words, f)]
        verb = said[0] if said else verb if who else ""            # «la corriente por R1 y por R2»: la segunda hereda
        store = [p for p in parts if p.ref[0] in "CL"]
        early = re.search(r"\binicial|al principio|al conectar|instante|al cerrar|\bmaxim[oa]|\bde pico\b", f)
        if early or (store and (told.at or told.charge) and verb):
            mine = [p for p in store if p.ref[0] == {"V": "C", "I": "L"}.get(verb)]
            if mine and not early:                                # la tensión de un C o la corriente de una L en el tiempo
                out += [f"x({p.ref},{told.at})" if told.at else f"x({p.ref})" for p in mine]
            else:
                notes.append(f"Esto no lo sé pedir aquí: «{c.strip(' ¿.')}»")
        elif re.search(r"resistencia (?:equivalente|total)|impedancia", f):
            if src is None and not told.freq:
                out.append(f"Thevenin({top},0)")
            elif told.freq or all(p.ref[0] == "R" for p in parts):
                out.append(f"Zin({top},0){tail or '@1Hz'}")
        elif re.search(r"resonancia|frecuencia de corte|\bbode\b|respuesta en frecuencia", f):
            last = parts[series[-1]] if isinstance(series[-1], int) else None
            if last is None or last.nodes[0] == top:
                notes.append("No sé entre qué puntos mirar la respuesta en frecuencia: elígelo abajo")
            else:
                out.append(f"{'fc' if 'corte' in f else 'Bode'}({top},{last.nodes[0]})")
                notes.append(f"La respuesta en frecuencia se mira en {last.ref}, el último de la serie")
        elif re.search(r"constante de tiempo|cuanto tarda|\bcarga del condensador|como se carga", f):
            out += [f"x({p.ref})" for p in parts if p.ref[0] in "CL"]
        elif verb == "I":
            if who:
                out += [f"I({p.ref}){tail}" for p in who]
            elif lead is not None:
                out.append(f"I({lead.ref}){tail}")
            else:
                out.append(f"I(V1){tail}")
                notes.append("I(V1) sale negativa porque la fuente entrega: la corriente total es ese número sin el signo")
        elif verb == "V":
            if who:
                out += [f"{across(p)}{tail}" for p in who]
            elif top and (re.search(r"\bbornes\b|\b(?:de|tiene|da) (?:la|una) (?:fuente|pila|bateria)\b|\bla (?:fuente|pila|bateria)\b", f) or (isinstance(node, tuple) and node[0] == _PAR)):
                out.append(f"V({top}){tail}")
            elif re.search(r"salida|carga\b", f) and series and isinstance(series[-1], int):
                out.append(f"{across(parts[series[-1]])}{tail}")
            else:
                notes.append(f"No sé en qué punto se pide la tensión («{c.strip(' ¿.')}»): elígelo abajo")
        elif verb == "P":
            who = who or (parts if len(parts) == 1 and not told.inner else [])
            out += [f"P({p.ref}){tail}" for p in who] or ([f"P(V1){tail}"] if src and src[0] == "V" else [])
        elif len(f.split()) > 2 and not whole:
            notes.append(f"Esto no lo sé pedir aquí: «{c.strip(' ¿.')}»")
    return list(dict.fromkeys(out)), list(dict.fromkeys(notes))


def read(statement: str) -> dict | None:
    """``{"text", "asks", "read"}`` como ``circuit_desk.from_statement``; ``None`` si el texto no cuenta un circuito con palabras."""
    text = _tidy(statement)
    said, asked = _sentences(text)
    if re.search(r"\b(?:maxima potencia|potencia maxima|maxima transferencia)\b", _fold(text)):
        raise NotTold("aquí se busca la carga, y la red no la dice: está en Calculadoras, «Carga y máxima potencia»", sure=True)
    said, asked, gear = _by_power(said, asked)
    whole = not any(m[3] in _KIND for m in _AMOUNT.finditer(said))
    if whole:
        said, _none, gear = _by_power(" ".join(x for x in (said, asked) if x), "")
        if not any(m[3] in _KIND for m in _AMOUNT.finditer(said)):
            return None
    told, marked = _read_parts(said)
    if whole:                                                     # todo va en la pregunta: lo que se pide está antes del primer dato
        asked = said[:_AMOUNT.search(said).start()]
    asked = re.sub(rf"\b(?:a los|al cabo de|despues de|tras|en) ({_N}) ?(m|µ|u)?s\b", lambda m: _when(told, m), asked)
    for m in _AMOUNT.finditer(asked):
        if m[3] == "Hz" and not told.freq:
            told.freq = m[0].replace(",", ".")
        elif m[3] not in _KIND or not any(p.value == _spice(m[1], m[2]) for p in told.parts):
            raise NotTold(f"no sé de qué son los {m[0]}")
    calm = _fold(said)
    if re.search(r"\bde pico\b|\bpico a pico\b|\bvalor maximo\b|\bamplitud\b|\btension maxima\b", calm):
        raise NotTold("los valores de pico no se leen aquí: escribe el eficaz")
    if re.search(r"\binterruptor|\bse (?:cierra|abre)\b", calm):
        raise NotTold("un interruptor cambia el circuito: escribe las conexiones")
    if told.charge or re.search(r"\bdescarg", calm):
        return _discharge(told, asked)
    if amp := _amp(told, said, asked):
        return amp
    if not told.source and not told.inner and (all(p.ref[0] != "R" for p in told.parts) or len(told.parts) == 1):
        raise NotTold("no veo la fuente: di a qué tensión se conecta")
    marked, more = _graft(told, marked)
    tokens = _tokens(told, marked, {new for _at, _kind, new in more})
    joined = [t for t in tokens if t in (_SER, _PAR)]
    f = _fold(said)
    if not joined and len(told.parts) == 2 and (re.search(r"a traves de|\b(?:led|diodo)\b|\b(?:circuito|filtro)[^.,;]{0,12} (?:rc|rl)\b", f)):
        node, how = (_SER, [0, 1]), "uno detrás de otro"
        if told.parts[0].ref[0] in "CL" or told.parts[0].ref.startswith("VD"):
            node = (_SER, [1, 0])
        kinds = {told.parts[k].ref[0]: k for k in (0, 1)}
        if re.search(r"paso ?alto", f) and set(kinds) in ({"R", "C"}, {"R", "L"}):
            node = (_SER, [kinds["C"], kinds["R"]] if "C" in kinds else [kinds["R"], kinds["L"]])
        elif re.search(r"paso ?bajo", f) and "L" in kinds and "R" in kinds:
            node = (_SER, [kinds["L"], kinds["R"]])
    elif len(told.parts) == 1:
        node, how = 0, ""
    elif some := _some_of_them(told, marked):
        node, how = some, ""
    elif not joined:
        raise NotTold("el enunciado no dice cómo se unen las piezas (en serie, en paralelo); escribe las conexiones")
    elif _BRANCH in tokens or re.search(r"\bramas\b", f):
        node, how = _branches(tokens, told, said), ""
    else:
        left = _Reader(tokens).whole()
        if len(left) != 1:
            raise NotTold("no se dice cómo se une todo: " + ", ".join(_say(x, told.parts) for x in left))
        node, how = left[0], ""
    for at, kind, new in more:
        node = _put(node, at, kind, new)
    seen: list[int] = []

    def walk(x) -> None:
        if isinstance(x, int):
            seen.append(x)
        else:
            for y in x[1]:
                walk(y)
    walk(node)
    if sorted(seen) != list(range(len(told.parts))):
        raise NotTold("alguna pieza sale dos veces o no se dice dónde va")
    if isinstance(node, tuple) and node[0] == _SER and sum(isinstance(x, int) and told.parts[x].ref[0] == "C" for x in node[1]) > 1 and not told.freq:
        raise NotTold("en continua, el reparto entre condensadores en serie depende de su carga anterior, y aquí no se calcula: está en Física")
    if told.through and not (isinstance(node, int) or node[0] == _SER or re.search(r"\btotal\b", f)):
        raise NotTold(f"no sé si los {told.source[2]} son la corriente total o la de una rama", sure=True)
    names = iter("bcdefghjklmpqrstuvwxyz")
    top = "a"
    _place(node, top, "0", told.parts, lambda: next(names))
    lines, read_ = [], []
    if told.source:
        kind, value, words = told.source
        value = f"AC {value}" if told.freq else value
        plus = "s" if told.inner else top
        lines += [f"V{k + 1} {plus if k == 0 else f'p{k}'} {'0' if k == told.cells - 1 else f'p{k + 1}'} {value}" for k in range(told.cells)] if kind == "V" else [f"I1 0 {top} {value}"]
        if told.inner:
            told.inner.nodes = ("s", top)
            lines.append(f"Ri s {top} {told.inner.value}")
        read_.append(("Fuente de " if kind == "V" else "Fuente de corriente de ") + words + (f", {told.cells} seguidas" if told.cells > 1 else "") + (f" y {told.freq.replace('.', ',')}" if told.freq else "")
                     + (f", con {told.inner.text} en serie" if told.inner else ""))
    elif told.inner:
        raise NotTold("hay una resistencia interna y no veo de qué fuente")
    lines += [f"{p.ref} {p.nodes[0]} {p.nodes[1]} {p.value}" for p in told.parts]
    read_.append("Piezas: " + ", ".join(f"{p.ref} = {gear.get(p.text, p.text)}" for p in told.parts))
    if len(told.parts) > 1:
        read_.append("Unión: " + _say(node, told.parts)[1:-1] + (f" ({how})" if how else "") + " · + es en serie y ∥ en paralelo")
    if any(p.ref.startswith("VD") for p in told.parts):
        read_.append("El LED o el diodo se cambia por su caída fija: vale mientras conduzca (corriente positiva)")
    drop = [float(p.value) if p.value.replace(".", "").isdigit() else 0.0 for p in told.parts if p.ref.startswith("VD")]
    if drop and told.source and told.source[0] == "V" and not told.freq and told.source[1].replace(".", "").isdigit() and sum(drop) >= float(told.source[1]):
        raise NotTold(f"con {told.source[2]} el LED o el diodo no conduce: no circula corriente")
    asks, notes = _asks(asked, told, node, top, whole)
    if not told.source and any(a.startswith(("fc", "Bode")) for a in asks):
        told.source = ("V", "AC 1", "1 V")
        lines.insert(0, f"V1 {top} 0 AC 1")
        read_.insert(0, "Se pone una fuente de 1 V de alterna: la respuesta en frecuencia no depende de su valor")
    if not told.source and any(not a.startswith("Thevenin") for a in asks):
        raise NotTold("no veo la fuente: di a qué tensión se conecta")
    if not asks and told.source and not told.freq and (store := [p.ref for p in told.parts if p.ref[0] in "CL"]):
        asks = [f"x({ref})" for ref in store]                    # la corriente final, 0 A, pasaría por la respuesta a otra pregunta
        notes.append("Se enseña cómo cambia con el tiempo; lo demás se pide abajo")
    if not asks:
        asks = [f"Thevenin({top},0)"] if not told.source else [f"I({told.parts[0].ref})" + (f"@{told.freq.replace(' ', '')}" if told.freq else "")]
        notes.append("Se empieza por una corriente; lo demás se pide abajo" if told.source else "Se empieza por la resistencia equivalente")
    return {"text": "\n".join(lines), "asks": asks, "read": read_ + notes}


def _when(told: _Told, m: re.Match) -> str:
    told.at = _spice(m[1], m[2])
    return " "


__all__ = ["NotTold", "read"]
