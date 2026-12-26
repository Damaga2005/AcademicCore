# SPDX-License-Identifier: MIT
"""Lo que pide el enunciado de una práctica (NX-11, NX-12): apartados, tipo de cosa que pide cada uno,
condiciones de entrega y, si las preguntas van etiquetadas (C1, P2.1…), también tablas a rellenar, ejes de
las gráficas, material, avisos, enlaces y páginas de las ecuaciones.

Es una **heurística** sobre texto en catalán o castellano: propone una lista para revisar y puede fallar.
Cuando no encuentra apartados devuelve la lista vacía, y quien llama tiene que decirlo.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

KIND_NAMES = {"figura": "Figura", "tabla": "Tabla", "codigo": "Código", "simulacion": "Simulación",
              "medida": "Medida", "calculo": "Cálculo", "pregunta": "Pregunta", "foto": "Foto/vídeo",
              "datasheet": "Datasheet", "apartado": "Apartado"}
MODES = ("numeros", "etiquetas")
MAX_TEXT = 400_000   # caracteres que se leen
MAX_ITEMS = 400


def fold(text: str) -> str:
    """Minúsculas y sin acentos; «µ» y «·» se quedan."""
    return re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFD", text)).lower()


def _rx(pattern: str, flags: int = 0) -> re.Pattern:
    return re.compile(pattern, flags | re.ASCII)


_KINDS = tuple((kind, _rx(pattern)) for kind, pattern in (
    ("figura", r"grafi|figura|dibuix|dibuj|represent|captur|oscil.?lograma|diagrama|traceu|trace |plot"),
    ("tabla", r"taula|tabla|tabuleu|tabule"),
    ("foto", r"\bfotos?\b|fotografi|\bvideos?\b|grabaci|grabe un|grabeu|enregistr"),
    ("datasheet", r"datasheet|hoja de datos|full de dades|fabricante|fabricant\b|internet"),
    ("codigo", r"vhdl|\bcodi\b|codigo (fuente|vhdl|matlab|python|del programa)|\bscript|matlab|python"),
    ("simulacion", r"simul|spice|modelsim|quartus"),
    ("medida", r"mesur|medi[dr]|\bmida|oscil|multimetre|multimetro"),
    ("calculo", r"calcul(?!adora)|determin|obtin|obten|deduiu|deduzca|demostr|trobeu|halle|encuentre"),
    ("pregunta", r"\?|justifiq|raoneu|razone|expliq|explique|comenteu|comente|compar|per que|por que")))
_MONTHS = ("gener|febrer|marc|abril|maig|juny|juliol|agost|setembre|octubre|novembre|desembre|enero|febrero|marzo|"
           "mayo|junio|julio|agosto|septiembre|noviembre|diciembre")
_UNIT = re.compile(r"^\d+(?:[.,]\d+)*\s*(?:[kMmµμunp]?(?:Ω|ohm|V|A|Hz|F|H|W|s|dB)\b|%|°)")
_HEAD = _rx(r"^(?:apartat|apartado|exercici|ejercicio|pregunta|q[uü]esti[oó]|cuesti[oó]n|part|parte|tasca|tarea)"
            r"\s+([0-9]+|[A-Z])\b[.:)\-–]?\s*(.*)$", re.I)
_NUMBER = _rx(r"^(\d{1,2}(?:\.\d{1,2}){0,2})[.)]?\s+(\D.*)$")
_LETTER = _rx(r"^(?:\(?([a-h])\)\s+(.*)|([a-h])\.\s+(\S.*))$")
_BULLET = re.compile(r"^[•\-–·*]\s+")
_DELIVERY_HEAD = _rx(r"^(lliurament|entrega|que cal lliurar|que hay que entregar|documentacio a lliurar|"
                     r"normas de entrega)\b")
_DELIVERY = _rx(r"cal lliurar|s.ha de lliurar|heu de lliurar|lliureu|se debe entregar|hay que entregar|entregad\b|"
                r"entregue|l.informe ha d.incloure|el informe debe incluir|la memoria debe incluir|ha d.incloure|"
                r"debe incluir")
_TITLE_LINE = re.compile(r"^[A-ZÀ-Ú][^.!?]{0,40}$")
_LABEL = _rx(r"^([A-Z]{1,2}\d{1,2}(?:\.\d{1,2})?)\)\s*(.*)$")
_NOISE = re.compile(r"^(?:(?i:ciencia e ingenier|pr[aà]ctica \d+$)|(?i:Fig(?:ura)?\.?|Tabla)\s*[\dIVX]+(?:\.\d+)?[a-z]?"
                    r"\.?\s*(?:$|\(|[A-ZÁÉÍÓÚ]))")
_OWN_FIGURES = _rx(r"((la|una|esta) )?((grafica|curva|figura) )?(de la |del |en la |ver |segun la |con la )?"
                   r"(fig(ura)?\.?|tabla) ?[\divx]+(\.\d+)*[a-z]?\b|(la )?misma figura|"
                   r"(resultados|datos|valores) de la tabla|la tabla (mostrada|del datasheet)")
_VALUE = re.compile(r"^[-+]?(\d+([.,]\d+)?|(\d+[ꞏ·])?10\^-?\d+)$")


@dataclass
class Item:
    id: str
    number: str
    text: str
    level: int
    head: bool = False       # título de apartado: no pide nada por sí mismo
    kids: bool = False
    kinds: list = field(default_factory=list)
    tags: list = field(default_factory=list)    # «antes de la sesión», «45 min», «sesión 1», «opcional»
    refs: list = field(default_factory=list)    # preguntas cuyo resultado usa
    equations: list = field(default_factory=list)
    table: dict | None = None  # {head: [[nombre, unidad]], rows: [...], ok: full|partial, transposed}
    plot: dict | None = None   # {x, y, log, fit}
    home: bool = False         # se puede hacer en casa
    page: int = 0


@dataclass
class Reading:
    mode: str = "numeros"
    items: list = field(default_factory=list)
    due: str = ""
    max_pages: int = 0
    file: str = ""
    format: str = ""
    where: str = ""
    include: list = field(default_factory=list)
    material: list = field(default_factory=list)  # [texto, "equipo"|"datasheet"]
    warnings: list = field(default_factory=list)
    urls: list = field(default_factory=list)
    equations: dict = field(default_factory=dict)  # número → página
    pages: int = 1

    @classmethod
    def from_dict(cls, data: dict) -> "Reading":
        return cls(**{**data, "items": [Item(**i) for i in data.get("items", [])]})

    def top(self) -> list:
        return [i for i in self.items if i.level == 1]

    def children(self, item: Item) -> list:
        out = []
        for other in self.items[self.items.index(item) + 1:]:
            if other.level <= item.level:
                break
            if other.level == item.level + 1:
                out.append(other)
        return out


def kinds_of(text: str) -> list[str]:
    folded = fold(text)
    return [k for k, rx in _KINDS if rx.search(folded)] or ["apartado"]


def _labelled_kinds(text: str) -> list[str]:
    """No cuentan las figuras y tablas del propio enunciado («ver Fig. 2.6»)."""
    whole = fold(text)
    rest = _OWN_FIGURES.sub(" ", whole)
    out = [k for k in kinds_of(rest) if k not in ("tabla", "figura", "apartado")]
    if re.search(r"(rellen|complet|omple|ompliu|prepar|elabor|construy|haga una|feu una)[^.]{0,60}(tabla|taula)|"
                 r"(tabla|taula) (i|ii|iii|inferior|siguiente|seguent)\b", whole):
        out.insert(0, "tabla")
    if re.search(r"grafic|grafiqu|dibuj|dibuix|represent|traz|trace|plot|diagrama|(obten|obting)\w*[^.]{0,50}"
                 r"(curva|corba|respuesta en frec|resposta en freq)", rest):
        out.insert(0, "figura")
    return out or ["pregunta"]


def _tidy(text: str) -> str:
    return re.sub(r"\s+([.,;:?])", r"\1", " ".join(text.split()))


def read(text: str) -> Reading:
    """``text``: el del enunciado, con las páginas separadas por salto de página (``\\f``)."""
    # la página nueva empieza línea: si no, su primer apartado se pegaría al último de la anterior
    raw = re.sub(r"(?<!\n)\f", "\n\f", text[:MAX_TEXT].replace("\r\n", "\n").replace("\r", "\n")).split("\n")
    pages, page = [], 1
    for n, line in enumerate(raw):
        page += line.count("\f") if n else 0
        pages.append(page)
    lines = [" ".join(line.split()) for line in raw]
    items, delivery = _numbered(lines)
    out = Reading(items=items[:MAX_ITEMS], pages=page)
    _conditions(out, "\n".join(lines), delivery)
    labelled = _labelled(lines, pages)
    if labelled:
        joined = "\n".join(lines)
        out.mode, out.items = "etiquetas", labelled[:MAX_ITEMS]
        out.material, out.warnings = _material(joined), _warnings(lines)
        out.urls = list(dict.fromkeys(u.rstrip(").,;") for u in re.findall(r"https?://[^\s<>\"]+", joined)))
        out.equations = _equations(lines, pages)
    return out


def _numbered(lines: list[str]) -> tuple[list[Item], list[tuple[str, bool]]]:
    items: list[Item] = []
    delivery: list[tuple[str, bool]] = []  # (texto, con viñeta)
    current, inside, soft, last, section = None, False, False, 0, ""
    for line in lines:
        if not line:
            current = None
            if soft:
                soft = inside = False
            continue
        if len(line) < 40 and _DELIVERY_HEAD.match(re.sub(r"[^\w ]", "", fold(line)).strip()):
            inside, current = True, None
            continue
        number, level, text = "", 0, ""
        if m := _HEAD.match(line):
            number, level, text = m[1], 1, m[2]
        elif not _UNIT.match(line) and (m := _NUMBER.match(line)):
            number, level, text = m[1], m[1].count(".") + 1, m[2]
        elif m := _LETTER.match(line):
            number, level, text = m[1] or m[3], last + 1, m[2] or m[4] or ""
        if number and not inside:
            letter = re.fullmatch("[a-h]", number)
            if level == 1:
                section = number
            if not letter:
                last = level
            full = f"{section}.{number}" if letter and level > 1 and section else number
            current = Item(f"r{len(items)}", full, text.strip(), min(level, 3))
            items.append(current)
            continue
        if _BULLET.match(line) and (inside or delivery):
            delivery.append((re.sub(r"[;.,]$", "", _BULLET.sub("", line)), True))
            current = None
            continue
        if inside or _DELIVERY.search(fold(line)):
            if delivery and not delivery[-1][1] and not re.search(r"[.:]$", delivery[-1][0]):
                delivery[-1] = (f"{delivery[-1][0]} {line}", False)
            else:
                delivery.append((line, False))
            current, soft, inside = None, soft or not inside, True
            continue
        if current and not _TITLE_LINE.match(line):  # línea partida
            current.text += " " + line
            continue
        current = None
    for n, item in enumerate(items):
        item.kids = n + 1 < len(items) and items[n + 1].level > item.level
        item.text = _tidy(item.text)
        kinds = kinds_of(item.text)
        item.head = (item.level == 1 and len(item.text) < 48 and not re.search(r"[.?]$", item.text)
                     and (item.kids or kinds[0] == "apartado"))
        item.kinds = ["apartado"] if item.head else kinds
    return items, delivery


def _conditions(out: Reading, text: str, delivery: list[tuple[str, bool]]) -> None:
    folded = fold(text)
    if m := re.search(r"(?:data l.?mit|fecha l.?mite|abans del?|antes del?|lliurament|entrega)[^\n]{0,30}?"
                      r"(\d{1,2}(?:\s*(?:de\s+|d.)?(?:" + _MONTHS + r"))|\d{1,2}[/\-]\d{1,2}(?:[/\-]\d{2,4})?)",
                      folded):
        out.due = " ".join(m[1].split())
    if m := (re.search(r"maxim\w*\s+(?:de\s+)?(\d{1,2})\s+(?:pagin|pag\b|cares|caras|fulls|hojas)", folded)
             or re.search(r"(\d{1,2})\s+(?:pagines|paginas|cares|caras)\s+(?:com a |como )?maxim", folded)):
        out.max_pages = int(m[1])
    if m := re.search(r"\b([A-Za-z0-9][\w\-]*_[\w\-]*\.pdf)\b", text):
        out.file = m[1]
    if re.search(r"\bpdf\b", folded):
        out.format = "PDF"
    if m := re.search(r"\b(atenea|moodle|campus virtual|e-?mail|correu)\b", folded):
        out.where = m[1][0].upper() + m[1][1:]
    for line, bullet in delivery:
        if bullet:
            out.include.append(re.sub(r"[;:,.]\s*$", "", line))
        elif m := re.search(r"(?:junto con|juntament amb|acompanyat de|acompañad[oa] de)\s+([^,;]+?)"
                            r"(?=\s+(?:antes|abans)\b|[,;]|\.(?:\s|$)|$)", line, re.I):
            out.include.append(m[1])


# -- preguntas etiquetadas: C1) P2.1) A1)… ----------------------------------------------------------
def _block(line: str) -> tuple[str, str] | None:
    """``(número, título)`` del encabezado del que cuelgan las preguntas siguientes."""
    if len(line) > 95:
        return None
    if (m := re.match(r"^(\d\.\d(?:\.\d)?)\s+([A-ZÁÉÍÓÚ][a-záéíóúñ]{2,}.*)$", line)) and line[-1] not in ".;,":
        return m[1], m[2]
    if re.match(r"^(estudio previo|estudi previ|treball previ|trabajo previo)\b", line, re.I):
        return "", line.rstrip(":")
    if re.match(r"^(parte|part)\s+[IVX]+\b", line, re.I):
        return "", line
    if len(line) < 75 and re.match(r"^(montaje|muntatge|sesi[oó]n|sessi[oó]|medidas|mesures)\b", line, re.I) \
            and (line.endswith(":") or "(" in line):
        return "", line.rstrip(":")
    if re.search(r"\([^)]*\b(sesi[oó]n|sessi[oó])\b|\(\s*\d+\s*(min(uto|ut)?s?|h|horas?|hores?)\s*\)", line, re.I):
        return "", line
    return None


def _labelled(lines: list[str], pages: list[int]) -> list[Item]:
    """Vacía si no hay al menos tres preguntas etiquetadas."""
    if sum(bool(_LABEL.match(line)) for line in lines) < 3:
        return []
    items: list[Item] = []
    spans: dict[int, list[int]] = {}  # posición de la pregunta → [primera, última) línea
    context: dict[int, str] = {}
    group = pending = last = None
    shared, open_, skip = "", False, False
    for n, line in enumerate(lines):
        if skip:
            skip = False
            continue
        if not line:
            open_ = False
            continue
        if m := _LABEL.match(line):
            if group is None or group is not pending:
                group = pending = pending or ("", "Preguntas", "")
                context[len(items)] = group[2]
                items.append(Item("", group[0], group[1], 1))
            if last is not None:
                spans[last][1] = n
            last, open_ = len(items), True
            spans[last] = [n, len(lines)]
            items.append(Item("", m[1], m[2], 2, page=pages[n]))
            continue
        noise = _NOISE.match(line)
        found = None if noise else _block(line)
        if found:
            if last is not None:
                spans[last][1], last = n, None
            number, title = found
            if title.count("(") > title.count(")") and n + 1 < len(lines) and len(lines[n + 1]) < 20 \
                    and ")" in lines[n + 1]:
                title, skip = f"{title} {lines[n + 1]}", True
            if re.search(r"sesi[oó]n|sessi[oó]", title, re.I):
                shared = title
            pending, open_ = (number, title, shared), False
            continue
        if open_ and not noise and len(items[last].text) < 700:
            items[last].text += " " + line
    text = " ".join(lines)
    home = set(re.findall(r"(?:apartado|apartat|cuesti[oó]n|q[uü]esti[oó]|pregunta)\s+([A-Z]{1,2}\d{1,2}(?:\.\d{1,2})?)"
                          r"\)?[^.]{0,90}\ben casa\b", text, re.I))
    known = {i.number for i in items if i.level == 2}
    where = ""
    for n, item in enumerate(items):
        item.id, item.text = f"r{n}", _tidy(item.text)
        if item.level == 1:
            item.head = item.kids = True
            item.kinds = ["apartado"]
            item.tags = _tags(item.text, context[n])
            where = f"{item.text} {context[n]}"
            continue
        first, end = spans[n]
        body = [x for x in lines[first + 1:end] if x and not _NOISE.match(x)]
        item.table = read_table(lines[first + 1:end])
        whole = " ".join([item.text, *body])
        item.kinds = _labelled_kinds(whole)
        if re.search("simul", where, re.I) and "simulacion" not in item.kinds:
            item.kinds.append("simulacion")
        item.refs = [r for r in dict.fromkeys(re.findall(r"\b[A-Z]{1,2}\d{1,2}(?:\.\d{1,2})?(?![\d.]*\d)", item.text))
                     if r != item.number and r in known]
        item.home = item.number in home
        item.plot = read_plot(whole) if "figura" in item.kinds else None
        item.equations = list(dict.fromkeys(re.findall(r"ec(?:uaci[oó]n)?\.?\s*\((\d{1,2})\)", item.text, re.I)))
    return items


def _tags(title: str, context: str) -> list[str]:
    out = []
    if re.search(r"previ[oa]s?\b|previ\b", title, re.I):
        out.append("antes de la sesión")
    if m := re.search(r"\((\d+\s*(?:min(?:uto|ut)?s?|horas?|hores?|h))\)", title, re.I):
        out.append(m[1])
    if m := re.search(r"(primera|segunda|tercera|1a|2a)\s+sesi[oó]n|sesi[oó]n\s*(\d)", f"{title} {context}", re.I):
        out.append("sesión " + (m[2] or {"primera": "1", "segunda": "2", "tercera": "3", "1a": "1",
                                         "2a": "2"}[m[1].lower()]))
    if re.search(r"opcional|optatiu|optativ", title, re.I):
        out.append("opcional")
    return out


def minutes(item: Item) -> int:
    for tag in item.tags:
        if m := re.match(r"(\d+)\s*(min|h)", tag, re.I):
            return int(m[1]) * (1 if m[2].lower() == "min" else 60)
    return 0


def session_of(reading: Reading, group: Item) -> str:
    """La suya; si no la dice, la del bloque siguiente (el estudio previo va antes de ella) o la del anterior."""
    def said(g):
        return next((t for t in g.tags if t.startswith("sesión")), "")
    top = reading.top()
    at = top.index(group)
    return said(group) or next((s for g in top[at + 1:] + top[:at][::-1] if (s := said(g))), "sesión")


# -- tablas, gráficas, material… --------------------------------------------------------------------
def read_table(lines: list[str]) -> dict | None:
    """La tabla vacía que hay debajo de la pregunta. ``ok``: ``full`` o ``partial`` (columnas a medias)."""
    rows_in: list[str] = []
    skip = False
    for n, line in enumerate(lines):  # exponentes en su propia línea: «-3» encima de «10»
        if skip:
            skip = False
            continue
        below = lines[n + 1] if n + 1 < len(lines) else ""
        if re.match(r"^-?\d{1,2}$", line) and re.match(r"^(\d+[ꞏ·])?10(\s|$)", below) \
                and (line.startswith("-") or re.search(r"\s\S", below)):
            rows_in.append(re.sub(r"^((\d+[ꞏ·])?10)", rf"\1^{line}", below))
            skip = True
        else:
            rows_in.append(line)

    def values(start: int) -> list[str]:
        out = []
        for line in rows_in[start:]:
            first = line.split(" ")[0]
            if _VALUE.match(first):
                out.append(first)
            elif not re.match(r"^\(\d\)$", first):
                break
        return out

    def table(head, rows, ok=True, transposed=False):
        return {"head": [list(h) for h in head], "rows": rows, "ok": "full" if ok else "partial",
                "transposed": transposed}

    for n, line in enumerate(rows_in):
        # traspuesta: «t2 (s) 60 120 300» y debajo los nombres de las filas
        m = re.match(r"^([^(].{0,24}?)\s*\(([^()]*)\)((?:\s+[\d.,]+){3,})(\s*\(opcional\))?\s*$", line)
        if m:
            names = []
            for other in rows_in[n + 1:]:
                if not other or len(other) > 25 or _VALUE.match(other):
                    break
                names.append(other)
            if names:
                return table([(m[1].strip(), m[2].strip()), *((v, "") for v in m[3].split())], names, transposed=True)
        # «Nombre (unidad) Nombre (unidad)…»
        pairs = re.findall(r"([^()]*?)\s*\(([^()]*)\)", line)
        whole = "".join(f"{a}({b})" for a, b in pairs)
        if len(pairs) >= 2 and re.sub(r"\s", "", whole) == re.sub(r"\s", "", line) \
                and all(len(a.strip()) < 30 for a, _u in pairs) \
                and sum(bool(re.search("[A-Za-z]", a)) for a, _u in pairs) >= 2:
            return table([(a.strip(), u.strip()) for a, u in pairs], values(n + 1), all(a.strip() for a, _u in pairs))
        # nombres en una línea y unidades en la siguiente
        units = line.split(" ")
        own = [u for u in units if re.match(r"^\([^()]*\)$", u)]
        if n and len(own) >= 3 and all(re.match(r"^\([^()]*\)$|^CH\d$", u) for u in units) \
                and any(re.search("[A-Za-zμΩº%]", u) for u in own):
            names = []
            for word in rows_in[n - 1].split():
                if names and (word.startswith("/") or re.match(r"^[a-z]{1,4}$", word)
                              and (len(names[-1]) <= 3 or re.search("[A-Z=]$", names[-1]))):
                    names[-1] += word
                elif names and word.startswith("("):
                    names[-1] += " " + word
                else:
                    names.append(word)
            ok = len(names) == len(own) == len(units)
            return table([(x, own[k][1:-1] if ok else "") for k, x in enumerate(names)], values(n + 1), ok)
    return None


def read_plot(text: str) -> dict | None:
    """Ejes, escala y ajuste de la gráfica que piden."""
    out: dict[str, str] = {}
    if m := re.search(r"(?i:grafi\w*|represent\w*|traz\w*)[^.?]*?\b([A-ZΔ|][\w,|()/]*)\s+"
                      r"(?i:en función de|frente a|vs\.?)\s+(\S+)", text):
        out = {"y": m[1], "x": "" if re.match("[a-zà-ú]{4,}", m[2]) else re.sub("[.,;]$", "", m[2])}
    elif m := re.search(r"evoluci[oó]n temporal de\s+(\S+)", text, re.I):
        out = {"y": re.sub("[.,;]$", "", m[1]), "x": "t"}
    elif m := re.search(r"curva\s+([A-Z]\w*)-([A-Z]\w*)", text):
        out = {"y": m[1], "x": m[2]}
    elif re.search("respuesta en frecuen", text, re.I):
        out = {"y": "|Z|", "x": "f"} if re.search("impedancia", text, re.I) else {"x": "f"}
    elif m := re.search(r"(?i:grafi\w*)\s+(?:el valor de\s+)?([A-Z][\w,]*(?:\s+y\s+[A-Z][\w,]*)?)\s+a lo largo del tiempo",
                        text):
        out = {"y": m[1], "x": "t"}
    if re.search("log-log|ejes? logar[ií]tmic|escala logar[ií]tmica", text, re.I):
        out["log"] = "log-log"
    elif re.search("semilog", text, re.I):
        out["log"] = "semilog"
    if m := re.search(r"ajuste\s+(exponencial|lineal|polin[oó]mico|potencial)", text, re.I):
        out["fit"] = m[1].lower()
    for axis in ("x", "y"):  # los PDF traen símbolos sin significado (uso privado)
        if axis in out:
            clean = re.sub("[\ue000-\uf8ff\x00-\x1f\ufffd]", "", out[axis]).strip()
            out[axis] = clean if any(c.isalnum() or c == "|" for c in clean) else ""
    return out or None


def plot_caption(item: Item) -> str:
    p = item.plot or {}
    out = f"Gráfica pedida en {item.number}"
    if p.get("y"):
        out = p["y"] + (f" en función de {p['x']}" if p.get("x") else "")
    if p.get("log"):
        out += " (ejes logarítmicos)" if p["log"] == "log-log" else f" ({p['log']})"
    return out + (f", con ajuste {p['fit']} y su ecuación" if p.get("fit") else "")


_MATERIAL = tuple((name, re.compile(rx)) for name, rx in (
    ("PC1D", r"\bpc1d\b"), ("PSpice/OrCAD", r"\b(pspice|orcad)\b"), ("LTspice", r"\bltspice\b"),
    ("Hoja de cálculo (Excel)", r"hoja de calculo|\bexcel\b|full de calcul"), ("MATLAB", r"\bmatlab\b"),
    ("Multímetro", r"\bmultimetr"), ("Osciloscopio", r"\boscil.?.?oscop"),
    ("Fuente de alimentación", r"font d.alimentacio|fuente de alimentacion"),
    ("Generador de funciones", r"generador de (funciones|senales|funcions)|salida del generador"),
    ("Cable coaxial", r"cable coaxial"), ("Cable Dupont", r"cable dupont"),
    ("Kit del laboratorio (devolver al acabar)", r"\bkit\b")))


def _material(text: str) -> list[list[str]]:
    folded, flat = fold(text), " ".join(text.split())
    out = [[name, "equipo"] for name, rx in _MATERIAL if rx.search(folded)]
    model = re.search(r"HAMEG\s*HM\s*\d+", flat, re.I)
    for row in out:
        if model and row[0] == "Fuente de alimentación":
            row[0] += " " + model[0]
    parts = re.findall(r"datasheets? de(?:l| la)?\s+(resistencia de potencia|condensador electrol[ií]tico|"
                       r"[A-Z][A-Z0-9\-]{2,})", flat)
    if m := re.search(r"disipador[^.]{0,40}?\b(\d{4,}[A-Z]?)\b", flat):
        parts.append(f"disipador {m[1]}")
    return out + [[p, "datasheet"] for p in dict.fromkeys(parts)]


_WARN = re.compile(r"MUY IMPORTANTE|[Nn]ota (muy )?importante|^Importante\b|Importante \(|riesgo de|quemar|"
                   r"no desconecte|devolverlo|precauci")


def _warnings(lines: list[str]) -> list[str]:
    out: dict[str, None] = {}
    for par in re.split(r"\n{2,}", "\n".join(lines)):
        par = " ".join(par.split())
        if _WARN.search(par):
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚ(])", par):
                if len(sentence) > 15 and _WARN.search(sentence):
                    out[sentence.strip()] = None
    return list(out)


def _equations(lines: list[str], pages: list[int]) -> dict[str, int]:
    """Página de cada ecuación numerada: líneas que acaban en ``(n)`` y casi no tienen palabras."""
    out: dict[str, int] = {}
    for n, line in enumerate(lines):
        m = re.search(r"\((\d{1,2})\)\s*$", line)
        if m and m[1] not in out and not _LABEL.match(line) and len(re.findall("[a-záéíóúñ]{4,}", line)) <= 2:
            out[m[1]] = pages[n]
    return out


def short_title(item: Item) -> str:
    """Título de sección a partir de lo que piden."""
    text = re.sub(r"[.?:]$", "", re.sub(r"\s*[(\[].*?[)\]]", "", item.text))
    if item.head:
        return text
    text = re.split(r"[,;:.]\s", text)[0]
    return text if len(text) <= 58 else re.sub(r"\s+\S*$", "", text[:56]) + "…"
