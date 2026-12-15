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

También lee **tablas** de datos: markdown (cabecera `| Magnitud | Valor | Unidad |`) y líneas
CSV (`R1, 4.7 kohm` o `R1; 4.7; kohm`), con la misma regla de conflictos. ``analiza_pdf`` lee la
capa de texto de un PDF (pypdf, extra «pdf») y ``analiza_imagen`` usa OCR si hay `tesseract`;
sin OCR disponible lo rehúsa declarando el límite.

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
_NUM = r"[+-]?\d+(?:[.,]\d+)?(?:\s*[×x·*]\s*10\^?\(?[+-]?\d+\)?)?"
_UNIDAD = r"[A-Za-zµμΩ°]{1,6}"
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


def _normaliza_valor(txt: str) -> str:
    t = txt.strip().replace("μ", "µ")
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t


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
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def _datos_tabla(texto: str):
    """Datos de tablas markdown y líneas CSV: [(nombre, valor, fragmento, span)]."""
    out = []
    lineas = texto.splitlines()
    offsets, pos = [], 0
    for ln in lineas:
        offsets.append(pos)
        pos += len(ln) + 1
    i = 0
    while i < len(lineas):
        ln = lineas[i]
        if "|" in ln and i + 1 < len(lineas) and re.fullmatch(r"[|:\s-]+", lineas[i + 1].strip()) \
                and "-" in lineas[i + 1]:
            cab = _celdas(ln)
            col_n = next((j for j, c in enumerate(cab) if _CAB_NOMBRE.search(c)), 0)
            col_v = next((j for j, c in enumerate(cab) if _CAB_VALOR.search(c)),
                         1 if len(cab) > 1 else 0)
            col_u = next((j for j, c in enumerate(cab) if _CAB_UNIDAD.search(c)), None)
            i += 2
            while i < len(lineas) and "|" in lineas[i]:
                fila = _celdas(lineas[i])
                if len(fila) > max(col_n, col_v):
                    nombre = fila[col_n].strip("` ")
                    qty = fila[col_v]
                    if col_u is not None and col_u < len(fila) and fila[col_u]:
                        qty = f"{qty} {fila[col_u]}"
                    valor = _lee_valor(qty) if re.fullmatch(_SIMBOLO, nombre or " ") else None
                    if valor is not None and not _es_palabra(nombre):
                        en_linea = lineas[i].find(fila[col_v])
                        span = (offsets[i] + max(0, en_linea), offsets[i] + max(0, en_linea) + len(fila[col_v]))
                        out.append((nombre, valor, lineas[i].strip(), span))
                i += 1
            continue
        m3 = _CSV3.match(ln)
        m2 = None if m3 else _CSV2.match(ln)
        m = m3 or m2
        if m and not _es_palabra(m.group(1)):
            qty = f"{m.group(2)} {m.group(3)}" if m3 else m.group(2)
            valor = _lee_valor(qty)
            if valor is not None:
                g = 2
                out.append((m.group(1), valor, ln.strip(),
                            (offsets[i] + m.start(g), offsets[i] + m.end(g))))
        i += 1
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
    for nombre, valor, fragmento, span in _datos_tabla(texto):
        leidos.add(span)
        vistos.setdefault(nombre, []).append((valor, fragmento))
    datos, conflictos = [], []
    for nombre, lst in vistos.items():
        distintos = []
        for v, _f in lst:
            if v not in distintos:
                distintos.append(v)
        if len(distintos) > 1:
            conflictos.append((nombre, tuple(distintos)))
        else:
            datos.append(Dato(nombre, distintos[0], lst[0][1]))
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
        texto = "\n".join(p.extract_text() or "" for p in lector.pages)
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
        r = subprocess.run([ruta_tess, tmp, "stdout", "-l", "spa+eng"],
                           capture_output=True, text=True, timeout=120, check=False)
        if r.returncode != 0:
            raise EnunciadoInvalido(f"tesseract falló: {r.stderr.strip()[:200]}")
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
