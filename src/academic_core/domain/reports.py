# SPDX-License-Identifier: MIT
"""Informe de un proyecto (NX-7): lo que lleva y el diseño con que se imprime.

Un **diseño** es un conjunto cerrado de valores (letra, colores, márgenes, numeración, leyendas, tablas,
código, portada, índice, cabecera y pie). Medidas en píxeles de 96 ppp sobre un A4 de 794 × 1123.
Los colores son del documento impreso: no siguen el tema de la aplicación.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import asdict, dataclass, field

from academic_core.domain.statement import Reading

PAGE = (794, 1123)
FORMAT = "academiccore/diseno-informe"
LANGS = ("ca", "es")
MAX_JSON = 1_000_000

FONTS = {  # nombre y familias, de la preferida a la que haya
    "times": ("Times New Roman", ("Times New Roman", "Times", "Liberation Serif", "serif")),
    "arial": ("Arial", ("Arial", "Helvetica", "Liberation Sans", "sans-serif")),
    "calibri": ("Calibri", ("Calibri", "Carlito", "Liberation Sans", "sans-serif")),
    "georgia": ("Georgia", ("Georgia", "DejaVu Serif", "serif")),
    "helv": ("Helvetica", ("Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", "sans-serif")),
}
MARGINS = {"n": (62, 62, 70), "m": (86, 78, 92), "w": (100, 100, 100)}  # arriba, lados, abajo
CHOICES = {
    "font": tuple(FONTS), "num": ("1.", "1", "none"), "hdrAlign": ("left", "center", "right"),
    "footAlign": ("left", "center", "right"), "foot": ("{n}", "{pag} {n}", "{n} / {tot}", "{title} · {pag} {n}", ""),
    "cover": ("lliurament", "centrado", "subtitulo", "cem", "izquierda"), "tocDots": ("dense", "fine", "none"),
    "table": ("booktabs", "grid", "gridgray", "soft"), "tabPos": ("none", "above", "below"),
    "tabLbl": ("dot", "colon", "short"), "tabSt": ("italic", "bolditalic", "normal"), "figPos": ("below", "above"),
    "figLbl": ("dot", "colon", "short"), "figSt": ("italic", "bolditalic", "normal"),
    "code": ("box", "gray", "plain"),
}
RANGES = {"size": (9, 24), "lh": (1, 2.5), "h1": (14, 40), "h2": (12, 34), "mt": (40, 220), "ms": (40, 220),
          "mb": (40, 220)}
BASE = {"font": "arial", "size": 14, "lh": 1.45, "just": True, "hcol": "#111111", "h2col": "#111111", "h1": 22,
        "h2": 17, "num": "1.", "hrule": False, "mt": 86, "ms": 78, "mb": 92, "hdr": False, "hdrAlign": "right",
        "hdrRule": True, "foot": "{n}", "footAlign": "center", "coverCounts": True, "cover": "centrado",
        "tocRule": False, "tocDots": "dense", "table": "grid", "tabPos": "none", "tabLbl": "dot", "tabSt": "italic",
        "figPos": "below", "figLbl": "colon", "figSt": "italic", "code": "box", "codeCol": True}


@dataclass(frozen=True)
class Design:
    id: str
    name: str
    origin: str
    lang: str
    note: str
    style: dict
    own: bool = False


def _builtin(id: str, name: str, origin: str, lang: str, note: str, **values) -> Design:
    return Design(id, name, origin, lang, note, {**BASE, **values})


DESIGNS = {d.id: d for d in (
    _builtin("lliurament", "Lliurament", "«Lliurament 2» · Sistemes de Mesura", "ca",
             "Serif, títulos azul marino, portada con datos del grupo y recuadro «qué es firme y qué falta», cabecera "
             "en cada página, tablas de tres rayas.",
             font="times", size=15, lh=1.5, hcol="#1F3A68", h2col="#2E5AA8", h1=21, hdr=True, foot="{pag} {n}",
             coverCounts=False, cover="lliurament", table="booktabs", figLbl="dot", code="plain"),
    _builtin("memoria", "Memòria", "«Memòria Pràctica 2» · Disseny Digital", "ca",
             "Sans, portada centrada con título y autores, índice con raya, código en recuadro con colores, leyendas "
             "en cursiva.", tocRule=True),
    _builtin("estudi", "Estudi previ", "«Estudi Previ P2S3» · Disseny Digital", "ca",
             "Sans, portada con subtítulo, índice con puntos finos, figuras centradas con leyenda en cursiva.",
             h1=21, h2=16.5, cover="subtitulo", tocDots="fine", table="soft", code="gray"),
    _builtin("cem", "Pràctica de laboratori", "«Práctica 2» · CEM", "es",
             "Sans, tablas con cabecera gris y bordes, «Tabla n.» encima y «Fig. n.» debajo en negrita cursiva, pie "
             "con el nombre de la práctica.",
             h1=23, foot="{title} · {pag} {n}", cover="cem", table="gridgray", tabPos="above", tabSt="bolditalic",
             figLbl="short", figSt="bolditalic", code="gray"),
    _builtin("blanco", "En blanco", "Para hacer el tuyo", "ca",
             "Punto de partida neutro: título alineado a la izquierda con barra de color, raya bajo los títulos, pie a "
             "la derecha. Cámbialo en «Personalizar diseño» y guárdalo con tu nombre.",
             font="calibri", lh=1.5, just=False, hcol="#2F5D8A", h2col="#2F5D8A", h2=16, hrule=True, mt=90, ms=84,
             mb=90, hdr=True, hdrAlign="left", hdrRule=False, foot="{n} / {tot}", footAlign="right",
             cover="izquierda", tocDots="fine", table="soft", tabPos="above", tabSt="normal", figLbl="dot",
             figSt="normal", code="gray"))}


def style_value(key: str, value):
    """El valor si vale para ``key``; si no, ``ValueError``."""
    base = BASE.get(key)
    if key in CHOICES:
        if value in CHOICES[key]:
            return value
    elif key in RANGES:
        low, high = RANGES[key]
        if isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high:
            return int(value) if float(value).is_integer() else float(value)
    elif isinstance(base, bool):
        if value in (True, False, 0, 1):  # 0 y 1: los ficheros de la maqueta
            return bool(value)
    elif base is not None and isinstance(value, str) and re.fullmatch("#[0-9a-fA-F]{6}", value):
        return value.upper()
    raise ValueError(f"{key}: valor no admitido")


def clean_style(values: dict) -> tuple[dict, list[str]]:
    """Todos los valores del diseño, y las claves que venían mal (se quedan como en la base)."""
    out, bad = dict(BASE), []
    for key in BASE:
        if key in values:
            try:
                out[key] = style_value(key, values[key])
            except ValueError:
                bad.append(key)
    return out, bad


def margin_name(style: dict) -> str:
    return next((k for k, v in MARGINS.items() if v == (style["mt"], style["ms"], style["mb"])), "")


def design_json(design_name: str, lang: str, style: dict) -> str:
    return json.dumps({"formato": FORMAT, "version": 1, "nombre": design_name, "idioma": lang, "valores": style},
                      ensure_ascii=False, indent=2)


def read_design(text: str) -> tuple[str, str, dict, list[str]]:
    """``(nombre, idioma, valores, claves que venían mal)``; ``ValueError`` si no es un diseño."""
    if len(text) > MAX_JSON:
        raise ValueError("el fichero es demasiado grande")
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise ValueError("no es un fichero JSON") from None
    if not isinstance(data, dict) or data.get("formato") != FORMAT or not isinstance(data.get("valores"), dict):
        raise ValueError("no es un diseño de AcademicCore")
    name = " ".join(str(data.get("nombre") or "").split())[:40] or "Importado"
    style, bad = clean_style(data["valores"])
    return name, "es" if data.get("idioma") == "es" else "ca", style, bad


# colores fijos del papel, los de la maqueta
INK = {"paper": "#FFFFFF", "text": "#111111", "soft": "#444444", "header": "#7A7A7A", "foot": "#888888", "rule": "#222222",
       "missing": "#C0392B", "box": "#FFFBE6", "box_line": "#D8C47A", "gray": "#F6F6F6", "gray_line": "#E2E2E2",
       "th": "#F3F3F3", "th_gray": "#E6E6E6", "grid": "#333333", "grid_gray": "#555555", "soft_head": "#888888",
       "soft_row": "#E3E3E3", "dots": "#444444", "dots_fine": "#999999",
       "kw": "#1A3FBF", "ty": "#8A2BE2", "st": "#A31515", "cm": "#2A7A2A"}
SWATCHES = ("#111111", "#1F3A68", "#2E5AA8", "#2F5D8A", "#1E7F4F", "#8E2A2A", "#6B3FA0")  # para los títulos
MONO = ("Courier New", "Courier", "Liberation Mono", "monospace")

# -- portadas: (qué, arriba, izquierda, derecha, tamaño, negrita, cursiva, color, alineación)
COVERS = {
    "lliurament": (("top", 78, 60, 60, 13.5, True, False, "title", "center"),
                   ("itl", 118, 60, 60, 14.5, False, True, "text", "center"),
                   ("title", 290, 40, 40, 40, True, False, "title", "center"),
                   ("sub", 356, 40, 40, 24, True, False, "text", "center"),
                   ("phase", 404, 40, 40, 14.5, False, True, "text", "center"),
                   ("table", 530, 136, 98, 15, False, False, "text", "left")),
    "centrado": (("title", 340, 40, 40, 34, True, False, "title", "center"),
                 ("authors", 500, 40, 40, 16, False, False, "text", "center")),
    "subtitulo": (("title", 340, 40, 40, 34, True, False, "title", "center"),
                  ("sub", 392, 40, 40, 18, False, False, "text", "center"),
                  ("authors", 540, 40, 40, 16, False, False, "text", "center")),
    "cem": (("title", 340, 40, 40, 34, True, False, "title", "center"),
            ("sub", 404, 90, 90, 18, False, False, "text", "center"),
            ("names", 620, 40, 40, 15, False, False, "text", "center")),
    "izquierda": (("top", 120, 90, 70, 13, True, False, "title", "left"),
                  ("title", 300, 90, 70, 40, True, False, "text", "left"),
                  ("sub", 400, 90, 70, 20, False, False, "soft", "left"),
                  ("authors", 860, 90, 70, 15, False, False, "text", "left"),
                  ("date", 980, 90, 70, 13, False, False, "soft", "left")),
}


def cover_text(report: "Report", what: str) -> str:
    """Un renglón por línea."""
    names, text = people(report), TEXTS[report.lang]
    if what == "authors":
        group = report.meta.get("group", "") if report.style["cover"] == "izquierda" else ""
        return "\n".join(names + ([f"{text['grup']} {group}"] if group else []))
    if what == "names":
        return text["and"].join(x for x in (", ".join(names[:-1]), names[-1] if names else "") if x)
    value = report.meta.get(what, "")
    return value.upper() if what == "top" else value


def cover_rows(report: "Report") -> list[tuple[str, str]]:
    text, meta = TEXTS[report.lang], report.meta
    rows = [(text[label], meta.get(key, "")) for label, key in
            (("grup", "group"), ("aut", "authors"), ("data", "date"), ("ver", "version"), ("rev", "rev"))]
    return rows if rows[-1][1] else rows[:-1]


# -- textos del documento ----------------------------------------------------------------------------
TEXTS = {
    "ca": {"idx": "Índex", "pag": "Pàgina", "grup": "Grup", "aut": "Autors", "data": "Data", "ver": "Versió",
           "rev": "Revisió interna", "evid": "Evidències que acompanyen aquest lliurament",
           "ob": "Qüestions obertes i pas a la fase següent", "bib": "Bibliografia i fonts consultades",
           "pend": "Pendent", "done": "Fet", "box": "Què és ferm i què falta.", "fig": "Figura", "tab": "Taula",
           "and": " i ", "goal": "Objectiu", "new": "Secció nova", "scheme": "Esquema", "missing": "Falta"},
    "es": {"idx": "Índice", "pag": "página", "grup": "Grupo", "aut": "Autores", "data": "Fecha", "ver": "Versión",
           "rev": "Revisión interna", "evid": "Evidencias que acompañan esta entrega",
           "ob": "Cuestiones abiertas y paso a la fase siguiente", "bib": "Bibliografía y fuentes consultadas",
           "pend": "Pendiente", "done": "Hecho", "box": "Qué es firme y qué falta.", "fig": "Figura", "tab": "Tabla",
           "and": " y ", "goal": "Objetivo", "new": "Sección nueva", "scheme": "Esquema", "missing": "Falta"}}
ENGINE_CA = {  # títulos de las secciones del motor; su texto sale en castellano
    "Enunciado": "Enunciat", "Método": "Mètode", "Convenciones": "Convencions", "Componentes": "Components",
    "Hipótesis": "Hipòtesis", "Pasos de transformación": "Passos de transformació", "Resultados": "Resultats",
    "Comparación teoría–simulación–medida": "Comparació teoria–simulació–mesura", "Notas": "Notes",
    "Sellos": "Segells", "Resumen": "Resum", "Comprobaciones": "Comprovacions", "Función lógica": "Funció lògica"}
SWAPS = (("Objectiu", "Objetivo"), ("Resultats", "Resultados"), ("Conclusions", "Conclusiones"),
         ("Introducció", "Introducción"), ("Secció nova", "Sección nueva"))
MONTHS = {"ca": "gener febrer març abril maig juny juliol agost setembre octubre novembre desembre".split(),
          "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()}


def long_date(day, lang: str) -> str:
    month = MONTHS[lang][day.month - 1]
    link = "d’" if lang == "ca" and month[0] in "ao" else "de "
    return f"{day.day} {link}{month} de {day.year}"


# -- contenido ---------------------------------------------------------------------------------------
SECTION_KINDS = ("cus", "eng", "evid", "ob", "bib")  # propia, del motor, evidencias, cuestiones, bibliografía
PART_KINDS = ("p", "h2", "li", "fig", "code", "tbl")
META = ("title", "sub", "top", "itl", "phase", "authors", "group", "version", "date", "rev", "header", "footTitle")


@dataclass
class Part:
    kind: str
    id: str = ""
    text: str = ""
    file: int = 0                 # figura o código: archivo del proyecto
    caption: str = ""
    origin: str = ""              # apartado del enunciado del que sale
    ask: str = ""                 # lo que piden, literal
    need: str = ""                # gráfica | foto | vídeo: figura pedida, pendiente hasta elegir el archivo
    refs: list = field(default_factory=list)
    equations: list = field(default_factory=list)
    head: list = field(default_factory=list)   # [[nombre, unidad], …]
    rows: list = field(default_factory=list)   # primera columna
    cells: dict = field(default_factory=dict)  # "fila,columna" → texto
    read: str = ""                # tabla leída del enunciado: full | partial | none

    def __post_init__(self) -> None:
        if self.kind not in PART_KINDS:
            raise ValueError(f"part kind must be one of {PART_KINDS}")


@dataclass
class Section:
    kind: str
    id: str = ""
    title: str = ""
    on: bool = True
    origin: str = ""
    from_statement: bool = False
    parts: list = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.kind not in SECTION_KINDS:
            raise ValueError(f"section kind must be one of {SECTION_KINDS}")


@dataclass
class Statement:
    """El enunciado leído y lo que se ha hecho con él."""
    source: str
    reading: Reading
    file: int = 0                                  # archivo del proyecto; 0: texto pegado
    links: dict = field(default_factory=dict)      # apartado → [sección, subapartado o ""]
    sessions: dict = field(default_factory=dict)   # «sesión 1» → ISO
    have: list = field(default_factory=list)       # material ya preparado, por su texto
    tasks: dict = field(default_factory=dict)      # clave → [tarea, sesión, días]


@dataclass
class Report:
    design: str = "lliurament"
    style: dict = field(default_factory=lambda: dict(DESIGNS["lliurament"].style))
    lang: str = "ca"
    circuit: list = field(default_factory=list)    # [laboratorio, proyecto, nombre] o vacía
    engine: dict = field(default_factory=lambda: {"scheme": True, "method": True, "conventions": False,
                                                  "stamps": False})
    cover: bool = True
    toc: bool = True
    toc2: bool = True
    box_on: bool = True
    box: str = ""
    bibliography: list = field(default_factory=list)
    meta: dict = field(default_factory=dict)
    sections: list = field(default_factory=list)
    like_statement: bool = False                   # numerar como el enunciado
    statement: Statement | None = None

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, text: str) -> "Report":
        data = json.loads(text)
        st = data.get("statement")
        return cls(**{**data, "style": clean_style(data.get("style", {}))[0],
                      "sections": [Section(**{**s, "parts": [Part(**p) for p in s["parts"]]})
                                   for s in data.get("sections", [])],
                      "statement": Statement(**{**st, "reading": Reading.from_dict(st["reading"])}) if st else None})

    def section(self, section_id: str) -> Section | None:
        return next((s for s in self.sections if s.id == section_id), None)

    def block(self, link) -> tuple[Section, list] | None:
        """La sección enlazada y sus piezas (las del subapartado, si es a uno); ``None`` si no está o está apagada."""
        section = self.section(link[0]) if link else None
        if section is None or not section.on:
            return None
        if not link[1]:
            return section, section.parts
        at = next((i for i, p in enumerate(section.parts) if p.id == link[1]), -1)
        if at < 0:
            return None
        end = next((i for i in range(at + 1, len(section.parts)) if section.parts[i].kind == "h2"), len(section.parts))
        return section, section.parts[at + 1:end]


def coverage(report: Report, item, images: set[int], texts: set[int]) -> tuple[str, str]:
    """``(ok | part | none | bad, por qué)``: si hay algo escrito para lo que piden, no si está bien."""
    st = report.statement
    kids = st.reading.children(item) if item.kids else []
    if kids:
        got = [coverage(report, k, images, texts)[0] for k in kids]
        if all(g == "ok" for g in got):
            return "ok", "cubierto por sus subapartados"
        return "part", f"{got.count('ok')} de {len(got)} subapartados"
    link = st.links.get(item.id)
    found = report.block(link)
    if found is None:
        return ("bad", "la sección enlazada ya no está o está apagada") if link else \
               ("none", "sin enlazar a ninguna sección")
    parts = found[1]
    text = " ".join(p.text for p in parts if p.kind in ("p", "li")).strip()
    figure = any(p.kind == "fig" and p.file in images and p.need in ("", "gráfica") for p in parts)
    photo = any(p.kind == "fig" and p.file in images and p.need in ("foto", "vídeo") for p in parts)
    table = any(p.kind == "tbl" and any(str(v).strip() for v in p.cells.values()) for p in parts)
    code = any(p.kind == "code" and p.file in texts for p in parts)
    need = []
    if len(text) < 40 and not (figure or photo or table or code):
        need.append("texto")
    if "figura" in item.kinds and not figure:
        need.append("una figura")
    if "tabla" in item.kinds and not (table or code or "|" in text):
        need.append("rellenar la tabla")
    if "foto" in item.kinds and not photo:
        need.append("el vídeo" if is_video(item) else "la foto")
    if "codigo" in item.kinds and not code:
        need.append("el código")
    return ("part", "falta " + ", ".join(need)) if need else ("ok", "cubierto")


def is_video(item) -> bool:
    return bool(re.search("v[ií]deo|grab", item.text, re.I))


def ascii_name(text: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))
    return re.sub(r"[^\w\-]+", "", plain, flags=re.ASCII)


def file_name(report: Report, short: str) -> str:
    """Nombre del PDF: el que pide el enunciado con el grupo y los apellidos puestos, o el del proyecto."""
    authors = [a.split() for a in people(report)]
    names = [ascii_name(a[1] if len(a) > 1 else a[0]) for a in authors[:2]] + ["", ""]
    asked = report.statement.reading.file if report.statement else ""
    if not asked:
        return (ascii_name("_".join(short.split())) or "informe") + ".pdf"
    for rx, value in ((r"Grupo|Grup", ascii_name(report.meta.get("group", ""))),
                      ("Cognom1|Apellido1", names[0]), ("Cognom2|Apellido2", names[1])):
        if value:  # sin el dato se deja el hueco a la vista
            asked = re.sub(rx, value, asked, flags=re.I)
    return asked


def people(report: Report) -> list[str]:
    return [" ".join(a.split()) for a in report.meta.get("authors", "").split(",") if a.strip()]


def renumber(report: Report, files: dict[int, int], tasks: dict[int, int]) -> None:
    """Tras importar: los archivos y las tareas tienen números nuevos; lo que no está queda sin elegir."""
    for section in report.sections:
        for part in section.parts:
            if part.file:
                part.file = files.get(part.file, -1)
    if report.statement:
        report.statement.file = files.get(report.statement.file, 0)
        report.statement.tasks = {k: [tasks.get(t, 0), *rest] for k, (t, *rest) in report.statement.tasks.items()}
