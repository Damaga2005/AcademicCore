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

No hace: leer esquemas dibujados, ni inferir fórmulas, ni entender datos en prosa sin
referencia numérica («el doble de R1» sí se resuelve si R1 ya está dado; sin R1, se avisa).
Eso queda como límite declarado.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_WHICH_ORIG = shutil.which


def _busca_tesseract() -> str | None:
    """Localiza `tesseract` en PATH o en las rutas estándar de instalación de Windows."""
    ruta = shutil.which("tesseract")
    if ruta is not None:
        return ruta
    # Si un test parcheó shutil.which para simular ausencia, respetar el parche.
    if shutil.which is not _WHICH_ORIG:
        return None
    if sys.platform == "win32":
        for cand in (
            Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
            Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
        ):
            if cand.is_file():
                return str(cand)
    return None
from dataclasses import dataclass, replace
from fractions import Fraction

from academic_core.domain.circuits.exercises.ejercicio import EjercicioInvalido, carga
from academic_core.domain.circuits.units import UnitError, parse_quantity

MAX_TEXTO = 20000
_MAX_DATOS = 64

# símbolo de un dato: una letra, o letras con índice/mayúscula/subrayado/dígito (R1, V_s, Vcc, RL)
_SIMBOLO = r"[A-Za-zβΩΔ](?:_?[A-Za-z0-9]{1,5}|_\{[A-Za-z0-9]{1,6}\})?"
_NUM = r"[+\-−]?(?:\d+/\d+(?:[.,]\d+)?|\d{1,3}(?:[ \u00a0]\d{3})+(?:[.,]\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?|[.,]\d+)(?:[eE][+\-−]?\d+)?(?:\s*[×x·*]\s*10(?:\^?\(?[+\-−]?\d+\)?|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))?"
_UNIDAD = r"(?:[kKmMuµnp]\s+(?:ohm|Ω|Ω)|[A-Za-zµμΩΩ°]{1,6})"
_QTY = rf"(?:\d+[kKmMuµnp]\d+(?:\s*(?:kohm|Mohm|mohm|ohm|Ω|Ω|uF|nF|pF|mF|F|mH|uH|H|mA|uA|kHz|MHz|Hz|mV|V|ms|s|W|A))?|\d+R\d*|{_NUM}\s*{_UNIDAD})"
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
_UNIDADES_COMPACTAS = {"kohm", "Mohm", "mohm", "ohm", "Ω", "Ω", "uF", "nF", "pF", "mF",
                      "F", "mH", "uH", "H", "mA", "uA", "A", "mV", "V", "kHz", "MHz", "Hz",
                      "ms", "s", "W"}
_PALABRAS = (("potencia", "P", "W"), ("corriente", "I", "A"), ("intensidad", "I", "A"),
             ("tensi[oó]n", "V", "V"), ("voltaje", "V", "V"), ("frecuencia", "f", "Hz"),
             ("resistencia", "R", "ohm"), ("impedancia", "Z", "ohm"),
             ("ganancia", "A", "1"), ("capacidad", "C", "F"), ("inductancia", "L", "H"),
             ("constante de tiempo", "tau", "s"), ("tiempo", "t", "s"))
_NO_PIDE = {"el", "la", "los", "las", "un", "una", "de", "del", "en", "y", "e", "o", "que",
            "valor", "valores", "circuito", "apartado"}
_CSV2 = re.compile(rf"^\s*({_SIMBOLO})\s*[,;\t]\s*({_QTY})\s*$")
_COLUMNAS = re.compile(rf"^\s*({_SIMBOLO})\s{{2,}}({_QTY})\s*$")
_CSV3 = re.compile(rf"^\s*({_SIMBOLO})\s*[,;\t]\s*({_NUM})\s*[,;\t]\s*((?:[kKmMuµnp]\s+(?:ohm|Ω|Ω)|[A-Za-zµμΩ]{{1,6}}))\s*$")
_CAB_NOMBRE = re.compile(r"nombre|magnitud|s[íi]mbolo|par[aá]metro|variable|dato", re.IGNORECASE)
_CAB_VALOR = re.compile(r"valor|value|cantidad", re.IGNORECASE)
_CAB_UNIDAD = re.compile(r"unidad|unit", re.IGNORECASE)


@dataclass(frozen=True)
class Dato:
    nombre: str
    texto: str        # «4.7 kΩ», listo para ``datos`` de B.2
    fragmento: str    # lo que se leyó, tal cual
    fuente: str = "texto"   # texto | tabla | csv | columnas | tabla-html | pdf* | ocr*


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
    if re.search(r"\d,\d{3}\.\d", t) or len(re.findall(r",\d{3}\b", t)) >= 2:
        t = re.sub(r"(?<=\d),(?=\d{3}(?:,|\.\d|\s|$))", "", t)   # miles anglosajones inequívocos
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    t = re.sub(r"([A-Za-z])\s+(Ω|Ω)\b", r"\1\2", t)   # «k Ω» -> «kΩ»
    t = re.sub(r"\b(k|M|m|u|µ|n|p)\s+(ohm)\b", r"\1\2", t)   # «k ohm» -> «kohm»
    m = re.fullmatch(r"([+-]?\d+)([kKmMuµnp])(\d+)\s*([A-Za-zµμΩΩ]{1,3})?", t)
    if m and m.group(4) in _UNIDADES_COMPACTAS:
        t = f"{m.group(1)}.{m.group(3)} {m.group(2)}{m.group(4)}"
    m2 = re.fullmatch(r"(\d+)R(\d*)", t)
    if m2:
        t = f"{m2.group(1)+'.'+m2.group(2) if m2.group(2) else m2.group(1)} ohm"
    m = re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)(\s+.*)?", t)
    if m and float(m.group(2)) != 0:
        from decimal import Decimal as _Dec
        coc = (_Dec(m.group(1)) / _Dec(m.group(2))).normalize()
        t = format(coc, "f") + (m.group(3) or "")
    return t


def _clave_valor(txt: str):
    """Clave física del valor: misma magnitud en distinta unidad no es conflicto."""
    try:
        qo = parse_quantity(_normaliza_valor(txt))
        return (str(qo.to_base()), str(getattr(qo.unit, "base", qo.unit)))
    except Exception:  # noqa: BLE001 - si no parsea, la clave es el propio texto
        return txt


def _lee_valor(txt: str, nombre: str | None = None):
    t = _normaliza_valor(txt)
    m = re.fullmatch(r"([+-]?\d+)([kKmMuµnp])(\d+)", t)
    if m and nombre:
        uni = _UNIDAD_DE.get(nombre.split("_")[0]) or _UNIDAD_DE.get(nombre[:1])
        if uni:
            t = f"{m.group(1)}.{m.group(3)} {m.group(2)}{uni}"
    try:
        parse_quantity(t)
        return t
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

    def _registra(nombre, qty, fragmento, span, fuente="tabla"):
        valor = _lee_valor(qty, nombre)
        if valor is not None and not _es_palabra(nombre):
            out.append((nombre, valor, fragmento, span, fuente))
        elif nombre and qty:
            avisos.append(f"no se pudo leer el valor de «{nombre}» en la tabla: «{qty}»")

    def _fila_tabla(fila, cab, i, fuente="tabla"):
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
        _registra(nombre, qty, lineas[i].strip(), span, fuente)

    i = 0
    while i < len(lineas):
        ln = lineas[i]
        if "|" in ln and i + 1 < len(lineas) and re.fullmatch(r"[|:\s+-]+", lineas[i + 1].strip()) \
                and "-" in lineas[i + 1]:
            cab = _celdas(ln)
            hay_valor = any(_CAB_VALOR.search(c) for c in cab)
            i += 2
            if not hay_valor and len(cab) >= 2 and all(
                    re.fullmatch(_SIMBOLO, c.strip(chr(96) + " ")) and not _es_palabra(c.strip(chr(96) + " "))
                    for c in cab):
                # transpuesta: los símbolos son las columnas y hay una fila de valores
                while i < len(lineas) and "|" in lineas[i]:
                    fila = _celdas(lineas[i])
                    for j, celda_cab in enumerate(cab):
                        if j >= len(fila):
                            continue
                        nombre = celda_cab.strip(chr(96) + " ").split()[0] if celda_cab.split() else ""
                        qty = fila[j]
                        uni = _unidad_en_cabecera(celda_cab)
                        if uni and not re.search(r"[A-Za-zµμΩΩ°]\s*$", qty.strip()):
                            qty = f"{qty} {uni}"
                        en_linea = lineas[i].find(fila[j])
                        span = (offsets[i] + max(0, en_linea),
                                offsets[i] + max(0, en_linea) + len(fila[j]))
                        _registra(nombre, qty, lineas[i].strip(), span)
                    i += 1
                continue
            while i < len(lineas) and "|" in lineas[i]:
                _fila_tabla(_celdas(lineas[i]), cab, i)
                i += 1
            continue
        if "|" in ln and i + 1 < len(lineas) and "|" in lineas[i + 1]:
            # bloque de tuberías sin separador: cabecera (o filas directas si los símbolos mandan)
            j = i
            while j < len(lineas) and "|" in lineas[j]:
                j += 1
            bloque = lineas[i:j]
            if len(bloque) >= 2:
                cab0 = _celdas(bloque[0])
                es_cabecera = any(_CAB_NOMBRE.search(c) or _CAB_VALOR.search(c)
                                  or _CAB_UNIDAD.search(c) for c in cab0)
                filas_simbolo = sum(1 for ln2 in bloque
                                    if re.fullmatch(_SIMBOLO, _celdas(ln2)[0].strip(chr(96) + " ") or " ")
                                    and not _es_palabra(_celdas(ln2)[0].strip(chr(96) + " ")))
                if es_cabecera or filas_simbolo >= 2:
                    cab = cab0 if es_cabecera else ["Magnitud", "Valor"]
                    desde = i + 1 if es_cabecera else i
                    for k in range(desde, j):
                        _fila_tabla(_celdas(lineas[k]), cab, k)
                    i = j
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
                _fila_tabla(_csv_celdas(lineas[i], delim), cab, i, "csv")
                i += 1
            continue
        m3 = _CSV3.match(ln)
        m2 = None if m3 else _CSV2.match(ln)
        m = m3 or m2
        if m and not _es_palabra(m.group(1)):
            qty = f"{m.group(2)} {m.group(3)}" if m3 else m.group(2)
            _registra(m.group(1), qty, ln.strip(),
                      (offsets[i] + m.start(2), offsets[i] + m.end(2)), "csv")
            i += 1
            continue
        if '"' in ln:
            hecho = False
            for delim in (";", "\t", ","):
                if delim not in ln:
                    continue
                celdas = _csv_celdas(ln, delim)
                if len(celdas) in (2, 3) and re.fullmatch(_SIMBOLO, celdas[0] or " ") \
                        and not _es_palabra(celdas[0]):
                    qty = celdas[1] if len(celdas) == 2 else f"{celdas[1]} {celdas[2]}"
                    _registra(celdas[0], qty, ln.strip(),
                              (offsets[i], offsets[i] + len(ln)), "csv")
                    hecho = True
                    break
            if hecho:
                i += 1
                continue
        m = _COLUMNAS.match(ln)
        if m and not _es_palabra(m.group(1)):
            _registra(m.group(1), m.group(2), ln.strip(),
                      (offsets[i] + m.start(2), offsets[i] + m.end(2)), "columnas")
        i += 1
    # tablas HTML: se convierten a filas y se registran con su fragmento tal cual
    for nombre, valor, fragmento, span, fuente in _datos_tabla_html(texto):
        _registra(nombre, valor, fragmento, span, fuente)
    for nombre, valor, fragmento, span, fuente in _datos_tabla_latex(texto):
        _registra(nombre, valor, fragmento, span, fuente)
    for nombre, valor, fragmento, span, fuente in _datos_tabla_json(texto):
        _registra(nombre, valor, fragmento, span, fuente)
    return out, avisos


def _csv_celdas(linea: str, delim: str) -> list:
    import csv as _csv
    import io as _io
    return [c.strip() for c in next(_csv.reader(_io.StringIO(linea), delimiter=delim, skipinitialspace=True))]


def _datos_tabla_latex(texto: str):
    if "\\begin{tabular}" not in texto:
        return []
    out = []
    for m in re.finditer(r"\\begin\{tabular\}\{[^}]*\}(.*?)\\end\{tabular\}", texto, re.DOTALL):
        cuerpo = m.group(1)
        filas = []
        for chunk in re.split(r"\\\\", cuerpo):
            chunk = re.sub(r"\\(?:toprule|midrule|bottomrule|hline)\b", "", chunk)
            celdas = [c.strip() for c in chunk.split("&")]
            if any(celdas):
                filas.append(celdas)
        if not filas:
            continue
        cab = filas[0]
        tiene_cab = any(_CAB_NOMBRE.search(c) or _CAB_VALOR.search(c)
                        or _CAB_UNIDAD.search(c) for c in cab)
        datos_filas = filas[1:] if tiene_cab else filas
        cab_eff = cab if tiene_cab else ["Magnitud", "Valor"]
        col_n = next((j for j, c in enumerate(cab_eff) if _CAB_NOMBRE.search(c)), 0)
        col_v = next((j for j, c in enumerate(cab_eff) if _CAB_VALOR.search(c)),
                     1 if len(cab_eff) > 1 else 0)
        col_u = next((j for j, c in enumerate(cab_eff) if _CAB_UNIDAD.search(c)), None)
        for fila in datos_filas:
            if len(fila) <= max(col_n, col_v):
                continue
            qty = fila[col_v]
            uni = fila[col_u] if col_u is not None and col_u < len(fila) and fila[col_u] else None
            if uni is None and col_v < len(cab_eff):
                uni = _unidad_en_cabecera(cab_eff[col_v])
            if uni and not re.search(r"[A-Za-zµμΩΩ°]\\s*$", qty.strip()):
                qty = f"{qty} {uni}"
            frag = " & ".join(fila)
            ini = texto.find(frag[:24], m.start(1))
            out.append((fila[col_n].strip("` "), qty, frag,
                        (max(0, ini), max(0, ini) + len(frag)), "tabla-latex"))
    return out


def _datos_tabla_json(texto: str):
    import json as _json
    if "[" not in texto:
        return []
    dec = _json.JSONDecoder()
    out = []
    for m in re.finditer(r"\[", texto):
        try:
            obj, fin = dec.raw_decode(texto[m.start():])
        except Exception:  # noqa: BLE001, S112 - JSON invalido: este candidato se descarta
            continue
        if not isinstance(obj, list):
            continue
        for item in obj:
            if not isinstance(item, dict):
                continue
            claves = {k.lower(): k for k in item}
            kn = next((claves[k] for k in ("nombre", "magnitud", "simbolo", "símbolo")
                       if k in claves), None)
            kv = next((claves[k] for k in ("valor", "value", "cantidad") if k in claves), None)
            if kn is None or kv is None:
                continue
            ku = next((claves[k] for k in ("unidad", "unit") if k in claves), None)
            qty = f"{item[kv]} {item[ku]}".strip() if ku else str(item[kv])
            out.append((str(item[kn]), qty, texto[m.start():m.start() + fin][:120],
                        (m.start(), m.start() + fin), "json"))
        if out:
            break
    return out


def _datos_tabla_html(texto: str):
    if "<table" not in texto.lower():
        return []
    from html.parser import HTMLParser

    class _P(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.tablas = []
            self._pila = []   # [filas, fila_actual, celda_actual, colspan]

        def handle_starttag(self, tag, attrs):
            if tag == "table":
                self._pila.append([[], None, None, 1])
            elif tag == "tr" and self._pila:
                self._pila[-1][1] = []
            elif tag in ("td", "th") and self._pila and self._pila[-1][1] is not None:
                self._pila[-1][2] = []
                try:
                    self._pila[-1][3] = max(1, int(dict(attrs).get("colspan", "1") or 1))
                except (TypeError, ValueError):
                    self._pila[-1][3] = 1

        def handle_data(self, data):
            if self._pila and self._pila[-1][2] is not None:
                self._pila[-1][2].append(data)

        def handle_endtag(self, tag):
            if not self._pila:
                return
            nivel = self._pila[-1]
            if tag in ("td", "th") and nivel[2] is not None and nivel[1] is not None:
                txt = re.sub(r"\s+", " ", "".join(nivel[2])).strip()
                nivel[1].extend([txt] * nivel[3])
                nivel[2] = None
            elif tag == "tr" and nivel[1] is not None:
                nivel[0].append(nivel[1])
                nivel[1] = None
            elif tag == "table":
                self.tablas.append(self._pila.pop()[0])

    parser = _P()
    try:
        parser.feed(texto)
    except Exception:  # noqa: BLE001 - HTML roto: sin tablas, no se inventa nada
        return []
    out = []
    arranques = [m.start() for m in re.finditer(r"<tr[ >]", texto, re.IGNORECASE)]
    contador_filas = 0
    for filas in parser.tablas:
        if not filas:
            continue
        cab, datos_filas = filas[0], filas[1:]
        col_n = next((j for j, c in enumerate(cab) if _CAB_NOMBRE.search(c)), 0)
        col_v = next((j for j, c in enumerate(cab) if _CAB_VALOR.search(c)),
                     1 if len(cab) > 1 else 0)
        col_u = next((j for j, c in enumerate(cab) if _CAB_UNIDAD.search(c)), None)
        for fila in datos_filas:
            contador_filas += 1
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
            ini = arranques[contador_filas] if contador_filas < len(arranques) else max(0, texto.find(fila[col_n]))
            fin = arranques[contador_filas + 1] if contador_filas + 1 < len(arranques) else len(texto)
            frag = texto[max(0, ini):fin].strip()
            out.append((fila[col_n].strip("` "), qty, frag,
                        (max(0, ini), max(0, ini) + len(frag)), "tabla-html"))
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
        valor = _lee_valor(qty, nombre)
        if valor is None:
            avisos.append(f"no se pudo leer «{m.group(0).strip()}» como magnitud con unidad")
            continue
        leidos.add((m.start(2), m.end(2)))
        vistos.setdefault(nombre, []).append((valor, m.group(0).strip()))
    datos_tabla, avisos_tabla = _datos_tabla(texto)
    avisos.extend(avisos_tabla)
    for nombre, valor, fragmento, span, fuente in datos_tabla:
        leidos.add(span)
        vistos.setdefault(nombre, []).append((valor, fragmento, fuente))
    _FACTORES = {"doble": Fraction(2), "triple": Fraction(3),
                 "cuádruple": Fraction(4), "cuadruple": Fraction(4), "mitad": Fraction(1, 2)}
    for m in re.finditer(rf"(?<!\w)({_SIMBOLO})\s*(?:es|vale)?\s*(?:el|la)?\s*"
                         rf"(doble|triple|cuádruple|cuadruple|mitad)\s+(?:de|que)\s+({_SIMBOLO})",
                         texto):
        dest, palabra, ref = m.group(1), m.group(2).lower(), m.group(3)
        if _es_palabra(dest) or dest in vistos:
            continue
        if ref not in vistos:
            avisos.append(f"{dest}: no se pudo resolver «{m.group(0).strip()}» (falta {ref})")
            continue
        claves = {_clave_valor(x[0]) for x in vistos[ref]}
        if len(claves) != 1:
            avisos.append(f"{dest}: {ref} tiene valores en conflicto; no se deriva «{palabra}»")
            continue
        ref_txt = _normaliza_valor(vistos[ref][0][0])
        qo = parse_quantity(ref_txt)
        fr = _FACTORES[palabra]
        valor = (qo.value * fr.numerator) / fr.denominator
        suf = re.search(r"[A-Za-zµμΩΩ°].*$", ref_txt)
        valor_txt = format(valor.normalize(), "f") + (f" {suf.group(0)}" if suf else "")
        vistos.setdefault(dest, []).append((valor_txt, m.group(0).strip(), "texto"))
    datos, conflictos = [], []
    for nombre, lst in vistos.items():
        por_clave = []
        for item in lst:
            v = item[0]
            if _clave_valor(v) not in [c for c, _ in por_clave]:
                por_clave.append((_clave_valor(v), v))
        if len(por_clave) > 1:
            conflictos.append((nombre, tuple(v for _, v in por_clave)))
        else:
            primero = lst[0]
            datos.append(Dato(nombre, por_clave[0][1], primero[1],
                              primero[2] if len(primero) > 2 else "texto"))
    if len(datos) > _MAX_DATOS:
        raise EnunciadoInvalido(f"más de {_MAX_DATOS} datos")
    # valores con unidad que ningún nombre reclama
    for m in _SIN_NOMBRE.finditer(texto):
        if any(a <= m.start(1) < b for a, b in leidos):
            continue
        if _lee_valor(m.group(1)) is not None:
            avisos.append(f"valor sin nombre: «{m.group(1).strip()}» (¿cómo se llama?)")
    for m in re.finditer(rf"(?<!\w)({_SIMBOLO})[^\n]{{0,24}}?±\s*([0-9][0-9.,]*)\s*%", texto):
        if m.group(1) in vistos:
            avisos.append(f"{m.group(1)}: tolerancia declarada ±{m.group(2)}% (no incorporada al valor)")
    for m in re.finditer(rf"(?<!\w)({_SIMBOLO})[^\n]{{0,20}}?entre\s+({_QTY})\s+y\s+({_QTY})", texto):
        if m.group(1) in vistos or m.group(1) not in {d.nombre for d in datos}:
            avisos.append(f"{m.group(1)}: rango declarado {m.group(2)} a {m.group(3)} (no incorporado)")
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


def _con_prefijo_fuente(borrador: Borrador, prefijo: str) -> Borrador:
    return replace(borrador, datos=tuple(
        replace(d, fuente=prefijo if d.fuente == "texto" else f"{prefijo}-{d.fuente}")
        for d in borrador.datos))


def _limpia_pdf(texto: str) -> str:
    """Ligaduras expandidas y palabras partidas con guion de fin de línea recompuestas."""
    texto = texto.replace("\f", "\n")
    texto = texto.replace("\f", "\n")
    for lig, exp in (("ﬁ", "fi"), ("ﬂ", "fl"), ("ﬀ", "ff"), ("ﬃ", "ffi"), ("ﬄ", "ffl")):
        texto = texto.replace(lig, exp)
    texto = re.sub(r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ])-[ 	]*\n([a-záéíóúüñ])", r"\1\2", texto)
    texto = re.sub(r"(\d)\n(\d)", r"\1\2", texto)
    texto = re.sub(r"(\d)[.,]\n(\d)", r"\1.\2", texto)
    return re.sub(r"(\d)\n\s*([A-Za-zµμΩΩ])", r"\1 \2", texto)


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
    return _con_prefijo_fuente(analiza(texto), "pdf")


def analiza_imagen(contenido: bytes) -> Borrador:
    """OCR de una imagen de enunciado con `tesseract` si está en el PATH; sin él, se rehúsa.

    El OCR es heurístico: el borrador se confirma a mano igual que el texto (los conflictos
    y avisos de `analiza` siguen aplicando)."""
    if not isinstance(contenido, (bytes, bytearray)) or not contenido:
        raise EnunciadoInvalido("la imagen está vacía")
    ruta_tess = _busca_tesseract()
    if ruta_tess is None:
        raise EnunciadoInvalido(
            "OCR no disponible: tesseract no está en el PATH; instala tesseract o pega el "
            "enunciado como texto/tabla")
    cabecera = bytes(contenido)
    if cabecera.startswith(b"\x89PNG"):
        sufijo = ".png"
    elif cabecera.startswith(b"\xff\xd8"):
        sufijo = ".jpg"
    elif cabecera[:4] == b"GIF8":
        sufijo = ".gif"
    elif cabecera[:2] == b"BM":
        sufijo = ".bmp"
    elif cabecera[:4] in (b"II*\x00", b"MM\x00*"):
        sufijo = ".tiff"
    else:
        sufijo = ".png"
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
    return _con_prefijo_fuente(analiza(r.stdout.replace("\f", "\n")), "ocr")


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
