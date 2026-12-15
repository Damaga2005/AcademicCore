# SPDX-License-Identifier: MIT
"""CI-13 (cierre): asistente de enunciado en texto (§15.7).

«Este es el enunciado: ¿qué datos y qué se pide?». Lee un enunciado en español y propone un
**borrador** que la persona confirma; **no** genera la solución (§16.5: el modelo de lenguaje y
las heurísticas nunca ponen la clave). Todo es determinista y por expresiones regulares:

- ``analiza(texto)`` → ``Borrador``: los **datos** que se reconocen con nombre y valor
  (``R1 = 4,7 kΩ``, ``R1 de 4,7 kΩ``, ``V_s vale 12 V``, ``C: 100 nF``), lo que **se pide**
  (nombres ``V_o``, ``I1``… o palabras: «la potencia en R2») con la unidad **sugerida**, los
  **conflictos** (un mismo nombre con dos valores distintos: no se elige uno) y los **avisos**
  (valores sin nombre, lo que no se pudo leer).
- ``construye(borrador, id, objetivos)`` → ejercicio B.2 (``dict``), validado con ``carga``.
  Cada objetivo **debe traer** su ``formula`` o su ``esperado`` escritos por quien confirma: sin
  ellos se rehúsa («el asistente no inventa la solución»). Un borrador con conflictos se rehúsa
  hasta que se resuelvan pasando ``datos=`` corregidos.

También lee **tablas** de datos: markdown (cabecera `| Magnitud | Valor | Unidad |`, con la
unidad también en la cabecera —«Valor (kΩ)»—, pipes escapados con barra invertida y varias tablas), HTML
(`<table>…`) y CSV con o sin cabecera (`R1, 4.7 kohm`, `R1; 4,7; kohm`, campos entrecomillados),
más las columnas alineadas por espacios/tabulares típicas del texto extraído de un PDF, con la
misma regla de conflictos (la equivalencia física —«1 kohm» frente a «1000 ohm»— no es conflicto).
``analiza_pdf`` lee la capa de texto de un PDF (pypdf, extra «pdf») y ``analiza_imagen`` usa OCR
si hay `tesseract` (prueba `spa+eng` y cae a `eng`); sin OCR disponible lo rehúsa declarando
el límite.

No hace: leer esquemas dibujados, ni inferir fórmulas, ni entender enunciados que dan los
datos solo en prosa («el doble de R1»). Eso queda como límite declarado.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass

from academic_core.domain.circuits.exercises.ejercicio import EjercicioInvalido, carga
from academic_core.domain.circuits.units import UnitError, parse_quantity

MAX_TEXTO = 20000
_MAX_DATOS = 64

# símbolo de un dato: una letra, o letras con índice/mayúscula/subrayado/dígito (R1, V_s, Vcc, RL)
_SIMBOLO = r"[A-Za-zβΩΔ](?:_?[A-Za-z0-9]{1,5}|_\{[A-Za-z0-9]{1,6}\})?"
_NUM = r"[+\-−]?(?:\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:[.,]\d+)?(?:[eE][+\-−]?\d+)?(?:\s*[×x·*]\s*10(?:\^?\(?[+\-−]?\d+\)?|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))?"
_UNIDAD = r"[A-Za-zµμΩΩ°]{1,6}"
_QTY = rf"{_NUM}\s*{_UNIDAD}"
_DATO = re.compile(
    rf"(?<!\w)({_SIMBOLO})\s*(?:=|:|vale|valen|es de|son de|de)\s*({_QTY})(?!\w)")
_SIN_NOMBRE = re.compile(rf"(?<![\w.,])({_QTY})(?!\w)")
_MINUSCULAS_OK = {"tau", "beta", "gamma", "omega", "fc", "fs", "vcc", "vdd", "vss"}
_VERBOS = re.compile(
    r"\b(?:calcula(?:r)?|hall[ae](?:r)?|determina(?:r)?|obt[eé]n(?:er)?|encuentra|encontrar|"
    r"se\s+pide|pide|dise[ñn]a(?:r)?|dimensiona(?:r)?)\b", re.IGNORECASE)

_UNIDAD_DE = {"V": "V", "I": "A", "P": "W", "R": "ohm", "Z": "ohm", "f": "Hz", "F": "Hz",
              "C": "F", "L": "H", "T": "s", "t": "s", "A": "1", "G": "1", "Q": "1", "D": "1",
              "β": "1", "W": "W", "E": "J", "Q_": "1"}
_PALABRAS = (("potencia", "P", "W"), ("corriente", "I", "A"), ("intensidad", "I", "A"),
             ("tensi[oó]n", "V", "V"), ("voltaje", "V", "V"), ("frecuencia", "f", "Hz"),
             ("resistencia", "R", "ohm"), ("impedancia", "Z", "ohm"),
             ("ganancia", "A", "1"), ("capacidad", "C", "F"), ("inductancia", "L", "H"),
             ("constante de tiempo", "tau", "s"), ("tiempo", "t", "s"))
_NO_PIDE = {"el", "la", "los", "las", "un", "una", "de", "del", "en", "y", "e", "o", "que",
            "valor", "valores", "circuito", "apartado"}
_CSV2 = re.compile(rf"^\s*({_SIMBOLO})\s*[,;\t]\s*({_QTY})\s*$")
_COLUMNAS = re.compile(rf"^\s*({_SIMBOLO})\s{{2,}}({_QTY})\s*$")
_CSV3 = re.compile(rf"^\s*({_SIMBOLO})\s*[,;\t]\s*({_NUM})\s*[,;\t]\s*([A-Za-zµμΩ]{{1,6}})\s*$")
_CAB_NOMBRE = re.compile(r"nombre|magnitud|s[íi]mbolo|par[aá]metro|variable|dato", re.IGNORECASE)
_CAB_VALOR = re.compile(r"valor|value|cantidad", re.IGNORECASE)
_CAB_UNIDAD = re.compile(r"unidad|unit", re.IGNORECASE)


@dataclass(frozen=True)
class Dato:
    nombre: str
    texto: str        # «4.7 kΩ», listo para ``datos`` de B.2
    fragmento: str    # lo que se leyó, tal cual


@dataclass(frozen=True)
class Peticion:
    magnitud: str
    unidad: str | None      # sugerida (no es lo que dice el enunciado)
    fragmento: str
    descriptiva: bool       # True si salió de una palabra («la potencia») y no de un símbolo


@dataclass(frozen=True)
class Borrador:
    texto: str
    datos: tuple
    pide: tuple
    conflictos: tuple       # ((nombre, (texto1, texto2, …)), …)
    avisos: tuple

    @property
    def listo(self) -> bool:
        return bool(self.datos) and bool(self.pide) and not self.conflictos


class EnunciadoInvalido(ValueError):
    pass


_SUP = {"⁻": "-", "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
        "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9"}


def _normaliza_valor(txt: str) -> str:
    t = txt.strip().replace("μ", "µ").replace("Ω", "Ω").replace("−", "-")
    t = re.sub(r"10([⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)",
               lambda m: "10^" + "".join(_SUP[c] for c in m.group(1)), t)
    t = re.sub(r"[×x·*]\s*10\^?\(?(-?\d+)\)?", r"e\1", t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(?<=\d)\s(?=\d{3}\b)", "", t)      # miles escritos con espacio: «1 000»
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t


def _clave_valor(txt: str):
    """Clave física del valor: misma magnitud en distinta unidad no es conflicto."""
    try:
        qo = parse_quantity(_normaliza_valor(txt))
        return (str(qo.to_base()), str(getattr(qo.unit, "base", qo.unit)))
    except Exception:  # noqa: BLE001 - si no parsea, la clave es el propio texto
        return txt


def _lee_valor(txt: str):
    try:
        parse_quantity(_normaliza_valor(txt))
        return _normaliza_valor(txt)
    except (UnitError, ValueError):
        return None


def _es_palabra(nombre: str) -> bool:
    """Una palabra en minúsculas de 3 letras o más (salvo símbolos conocidos) no es un símbolo."""
    return (len(nombre) > 2 and nombre.isalpha() and nombre.islower()
            and nombre not in _MINUSCULAS_OK)


def _unidad_sugerida(nombre: str):
    base = nombre.split("_")[0]
    for k in (base, base[:1]):
        if k in _UNIDAD_DE:
            return _UNIDAD_DE[k]
    return None


def _celdas(linea: str) -> list:
    magia = "\x00"
    segura = linea.replace("\\|", magia)
    return [c.strip().replace(magia, "|") for c in segura.strip().strip("|").split("|")]


def _unidad_en_cabecera(celda: str):
    m = re.search(r"\(([^)]{1,12})\)", celda)
    if not m:
        return None
    u = m.group(1).strip()
    return u if _lee_valor(f"1 {u}") is not None else None


def _datos_tabla(texto: str):
    """Datos de tablas (markdown/HTML/CSV/columnas) y avisos por filas ilegibles.

    Devuelve ([(nombre, valor, fragmento, span)], [avisos]).
    """
    out, avisos = [], []
    lineas = texto.splitlines()
    offsets, pos = [], 0
    for ln in lineas:
        offsets.append(pos)
        pos += len(ln) + 1

    def _registra(nombre, qty, fragmento, span):
        valor = _lee_valor(qty) if nombre and re.fullmatch(_SIMBOLO, nombre) else None
        if valor is not None and not _es_palabra(nombre):
            out.append((nombre, valor, fragmento, span))
        elif nombre and qty:
            avisos.append(f"no se pudo leer el valor de «{nombre}» en la tabla: «{qty}»")

    def _fila_tabla(fila, cab, i):
        col_n = next((j for j, c in enumerate(cab) if _CAB_NOMBRE.search(c)), 0)
        col_v = next((j for j, c in enumerate(cab) if _CAB_VALOR.search(c)),
                     1 if len(cab) > 1 else 0)
        col_u = next((j for j, c in enumerate(cab) if _CAB_UNIDAD.search(c)), None)
        if len(fila) <= max(col_n, col_v):
            return
        nombre = fila[col_n].strip("` ")
        qty = fila[col_v]
        if not re.search(r"[A-Za-zµμΩΩ°]\s*$", qty.strip()):
            if col_u is not None and col_u < len(fila) and fila[col_u]:
                qty = f"{qty} {fila[col_u]}"
            else:
                uni = _unidad_en_cabecera(cab[col_v]) if col_v < len(cab) else None
                if uni:
                    qty = f"{qty} {uni}"
                elif len(fila) > len(cab) and re.fullmatch(r"[A-Za-zµμΩΩ]{1,6}", fila[-1]):
                    qty = f"{qty} {fila[-1]}"
        en_linea = lineas[i].find(fila[col_v])
        span = (offsets[i] + max(0, en_linea),
                offsets[i] + max(0, en_linea) + len(fila[col_v]))
        _registra(nombre, qty, lineas[i].strip(), span)

    i = 0
    while i < len(lineas):
        ln = lineas[i]
        if "|" in ln and i + 1 < len(lineas) and re.fullmatch(r"[|:\s-]+", lineas[i + 1].strip()) \
                and "-" in lineas[i + 1]:
            cab = _celdas(ln)
            i += 2
            while i < len(lineas) and "|" in lineas[i]:
                _fila_tabla(_celdas(lineas[i]), cab, i)
                i += 1
            continue
        # CSV con cabecera (nombre/valor/unidad en cualquier orden)
        cab_csv = None
        for delim in (";", "\t", ","):
            if delim in ln:
                celdas = _csv_celdas(ln, delim)
                if (any(_CAB_NOMBRE.search(c) for c in celdas)
                        and any(_CAB_VALOR.search(c) for c in celdas)):
                    cab_csv = (delim, celdas)
                    break
        if cab_csv is not None:
            delim, cab = cab_csv
            i += 1
            while i < len(lineas) and delim in lineas[i] and lineas[i].strip():
                _fila_tabla(_csv_celdas(lineas[i], delim), cab, i)
                i += 1
            continue
        m3 = _CSV3.match(ln)
        m2 = None if m3 else _CSV2.match(ln)
        m = m3 or m2
        if m and not _es_palabra(m.group(1)):
            qty = f"{m.group(2)} {m.group(3)}" if m3 else m.group(2)
            _registra(m.group(1), qty, ln.strip(),
                      (offsets[i] + m.start(2), offsets[i] + m.end(2)))
            i += 1
            continue
        m = _COLUMNAS.match(ln)
        if m and not _es_palabra(m.group(1)):
            _registra(m.group(1), m.group(2), ln.strip(),
                      (offsets[i] + m.start(2), offsets[i] + m.end(2)))
        i += 1
    # tablas HTML: se convierten a filas y se registran con su fragmento tal cual
    for nombre, valor, fragmento, span in _datos_tabla_html(texto):
        _registra(nombre, valor, fragmento, span)
    return out, avisos


def _csv_celdas(linea: str, delim: str) -> list:
    import csv as _csv
    import io as _io
    return [c.strip() for c in next(_csv.reader(_io.StringIO(linea), delimiter=delim))]


def _datos_tabla_html(texto: str):
    if "<table" not in texto.lower():
        return []
    from html.parser import HTMLParser

    class _P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tablas, self._rows, self._row, self._cell = [], None, None, None

        def handle_starttag(self, tag, attrs):
            if tag == "table":
                self._rows = []
            elif tag == "tr" and self._rows is not None:
                self._row = []
            elif tag in ("td", "th") and self._row is not None:
                self._cell = []

        def handle_data(self, data):
            if self._cell is not None:
                self._cell.append(data)

        def handle_endtag(self, tag):
            if tag in ("td", "th") and self._cell is not None and self._row is not None:
                self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
                self._cell = None
            elif tag == "tr" and self._row is not None and self._rows is not None:
                self._rows.append(self._row)
                self._row = None
            elif tag == "table" and self._rows is not None:
                self.tablas.append(self._rows)
                self._rows = None

    parser = _P()
    try:
        parser.feed(texto)
    except Exception:  # noqa: BLE001 - HTML roto: sin tablas, no se inventa nada
        return []
    out = []
    for filas in parser.tablas:
        if not filas:
            continue
        cab, datos_filas = filas[0], filas[1:]
        col_n = next((j for j, c in enumerate(cab) if _CAB_NOMBRE.search(c)), 0)
        col_v = next((j for j, c in enumerate(cab) if _CAB_VALOR.search(c)),
                     1 if len(cab) > 1 else 0)
        col_u = next((j for j, c in enumerate(cab) if _CAB_UNIDAD.search(c)), None)
        for fila in datos_filas:
            if len(fila) <= max(col_n, col_v):
                continue
            qty = fila[col_v]
            if not re.search(r"[A-Za-zµμΩΩ°]\s*$", qty.strip()):
                if col_u is not None and col_u < len(fila) and fila[col_u]:
                    qty = f"{qty} {fila[col_u]}"
                else:
                    uni = _unidad_en_cabecera(cab[col_v]) if col_v < len(cab) else None
                    if uni:
                        qty = f"{qty} {uni}"
            frag = "| " + " | ".join(fila) + " |"
            ini = texto.find(frag[:24])
            out.append((fila[col_n].strip("` "), qty, frag,
                        (max(0, ini), max(0, ini) + len(frag))))
    return out


def analiza(texto: str) -> Borrador:
    if not isinstance(texto, str) or not texto.strip():
        raise EnunciadoInvalido("el enunciado está vacío")
    if len(texto) > MAX_TEXTO:
        raise EnunciadoInvalido(f"el enunciado pasa de {MAX_TEXTO} caracteres")
    avisos: list = []
    vistos: dict = {}
    leidos: set = set()
    for m in _DATO.finditer(texto):
        nombre, qty = m.group(1), m.group(2)
        if _es_palabra(nombre):
            continue          # «fuente de 10 V»: «fuente» es una palabra, no un símbolo
        valor = _lee_valor(qty)
        if valor is None:
            avisos.append(f"no se pudo leer «{m.group(0).strip()}» como magnitud con unidad")
            continue
        leidos.add((m.start(2), m.end(2)))
        vistos.setdefault(nombre, []).append((valor, m.group(0).strip()))
    datos_tabla, avisos_tabla = _datos_tabla(texto)
    avisos.extend(avisos_tabla)
    for nombre, valor, fragmento, span in datos_tabla:
        leidos.add(span)
        vistos.setdefault(nombre, []).append((valor, fragmento))
    datos, conflictos = [], []
    for nombre, lst in vistos.items():
        por_clave = []
        for v, _f in lst:
            if _clave_valor(v) not in [c for c, _ in por_clave]:
                por_clave.append((_clave_valor(v), v))
        if len(por_clave) > 1:
            conflictos.append((nombre, tuple(v for _, v in por_clave)))
        else:
            datos.append(Dato(nombre, por_clave[0][1], lst[0][1]))
    if len(datos) > _MAX_DATOS:
        raise EnunciadoInvalido(f"más de {_MAX_DATOS} datos")
    # valores con unidad que ningún nombre reclama
    for m in _SIN_NOMBRE.finditer(texto):
        if any(a <= m.start(1) < b for a, b in leidos):
            continue
        if _lee_valor(m.group(1)) is not None:
            avisos.append(f"valor sin nombre: «{m.group(1).strip()}» (¿cómo se llama?)")
    # lo que se pide: tras un verbo, hasta el final de la frase
    pide, vistos_p = [], set()
    for frase in re.split(r"[.?!\n]", texto):
        v = _VERBOS.search(frase)
        if not v:
            continue
        resto = frase[v.end():]
        for s in re.finditer(rf"(?<!\w)({_SIMBOLO})(?!\w)", resto):
            nom = s.group(1)
            if nom.lower() in _NO_PIDE or _es_palabra(nom) or (len(nom) == 2 and nom.islower()
                                                              and nom not in _MINUSCULAS_OK):
                continue
            if nom in vistos_p or nom in vistos:
                continue
            vistos_p.add(nom)
            pide.append(Peticion(nom, _unidad_sugerida(nom), nom, False))
        for pal, sim, uni in _PALABRAS:
            mm = re.search(rf"\b{pal}\b(?:\s+\w+){{0,3}}?\s+(?:en|de|sobre|por)\s+({_SIMBOLO})\b",
                           resto, re.IGNORECASE)
            if mm:
                nom = f"{sim}_{mm.group(1)}"
                if nom not in vistos_p:
                    vistos_p.add(nom)
                    pide.append(Peticion(nom, uni, mm.group(0).strip(), True))
    return Borrador(texto, tuple(datos), tuple(pide), tuple(conflictos), tuple(avisos))


def _limpia_pdf(texto: str) -> str:
    """Ligaduras expandidas y palabras partidas con guion de fin de línea recompuestas."""
    for lig, exp in (("ﬁ", "fi"), ("ﬂ", "fl"), ("ﬀ", "ff"), ("ﬃ", "ffi"), ("ﬄ", "ffl")):
        texto = texto.replace(lig, exp)
    return re.sub(r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ])-[ 	]*\n([a-záéíóúüñ])", r"\1\2", texto)


def analiza_pdf(contenido: bytes) -> Borrador:
    """Lee la capa de texto de un PDF (pypdf) y analiza el enunciado resultante.

    Sin pypdf (extra «pdf») o sin capa de texto (PDF escaneado) se rehúsa declarando
    el límite: no se inventa texto que no está."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("el PDF está vacío")
    try:
        from pypdf import PdfReader
    except ImportError:
        raise EnunciadoInvalido(
            "PDF: pypdf no está instalado (extra «pdf»); no se puede leer la capa de texto") from None
    try:
        lector = PdfReader(io.BytesIO(bytes(contenido)))
        texto = _limpia_pdf("\n".join(p.extract_text() or "" for p in lector.pages))
    except Exception as e:  # noqa: BLE001 - pypdf lanza varias no tipadas
        raise EnunciadoInvalido(f"no se pudo leer el PDF: {e}") from None
    if len(texto.strip()) < 20:
        raise EnunciadoInvalido(
            "el PDF no tiene capa de texto (parece escaneado): hace falta OCR (tesseract) "
            "sobre las páginas, no disponible en el asistente")
    return analiza(texto)


def analiza_imagen(contenido: bytes) -> Borrador:
    """OCR de una imagen de enunciado con `tesseract` si está en el PATH; sin él, se rehúsa.

    El OCR es heurístico: el borrador se confirma a mano igual que el texto (los conflictos
    y avisos de `analiza` siguen aplicando)."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("la imagen está vacía")
    ruta_tess = shutil.which("tesseract")
    if ruta_tess is None:
        raise EnunciadoInvalido(
            "OCR no disponible: tesseract no está en el PATH; instala tesseract o pega el "
            "enunciado como texto/tabla")
    sufijo = ".png" if bytes(contenido).startswith(b"\x89PNG") else ".jpg"
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as fh:
            fh.write(bytes(contenido))
            tmp = fh.name
        r = None
        for lang in ("spa+eng", "eng", None):
            cmd = [ruta_tess, tmp, "stdout"] + (["-l", lang] if lang else [])
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
            if r.returncode == 0 and r.stdout.strip():
                break
        if r is None or r.returncode != 0:
            detalle = (r.stderr.strip()[:200] if r is not None else "")
            raise EnunciadoInvalido(f"tesseract falló: {detalle}")
    except subprocess.TimeoutExpired:
        raise EnunciadoInvalido("tesseract tardó más de 120 s") from None
    finally:
        if tmp is not None:
            import os
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return analiza(r.stdout)


def construye(borrador: Borrador, id: str, objetivos: list, *, datos: dict | None = None,
              bloque: str | None = None) -> dict:
    """Ejercicio B.2 a partir del borrador confirmado. ``objetivos`` los escribe quien confirma
    (cada uno con ``formula`` o ``esperado``); ``datos`` reemplaza los leídos (así se resuelven
    los conflictos). Pasa por ``carga``: lo que no valide se rehúsa."""
    if not isinstance(borrador, Borrador):
        raise EnunciadoInvalido("falta el borrador")
    if borrador.conflictos and datos is None:
        raise EnunciadoInvalido(
            "hay datos con dos valores distintos (" + ", ".join(n for n, _ in borrador.conflictos)
            + "): resuélvelos pasando `datos`")
    base = dict(datos) if datos is not None else {d.nombre: d.texto for d in borrador.datos}
    for n, _v in borrador.conflictos:
        if n not in base:
            raise EnunciadoInvalido(f"el dato en conflicto {n!r} no está resuelto en `datos`")
    if not isinstance(objetivos, list) or not objetivos:
        raise EnunciadoInvalido("hacen falta objetivos")
    for o in objetivos:
        if not isinstance(o, dict) or not (o.get("formula") or o.get("esperado")
                                           or o.get("tipo", "numerico") != "numerico"):
            raise EnunciadoInvalido(
                f"el objetivo {o.get('id') if isinstance(o, dict) else o!r} no trae `formula` ni "
                "`esperado`: el asistente no inventa la solución")
    crudo = {"format": "circuits-exercise/1", "id": id, "enunciado": borrador.texto.strip(),
             "origen": "enunciado en texto (asistente; datos confirmados por quien importa)",
             "datos": base, "objetivos": objetivos}
    if bloque:
        crudo["bloque"] = bloque
    try:
        carga(crudo)
    except EjercicioInvalido as e:
        raise EnunciadoInvalido(f"el ejercicio resultante no valida: {e}") from None
    return crudo
