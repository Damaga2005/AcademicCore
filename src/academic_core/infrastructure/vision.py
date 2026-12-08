# SPDX-License-Identifier: MIT
"""DL-11 §13.3.3: visión **local** y genérica (decisión D1: nada sale del equipo).

No sabe nada de puertas ni de tablas de verdad: mide la imagen y devuelve cajas,
componentes y texto reconocido. Lo usan el laboratorio digital (``domain/digital/
lectura.py`` decide qué significa) y, más adelante, Circuitos y Señales.

Dependencias **opcionales** (§13.7): OpenCV (``opencv-python-headless``, que trae
NumPy) y el binario de Tesseract (con el idioma ``eng``; ``ACADEMICCORE_TESSERACT``
fija su ruta). Si falta alguna, ``disponibilidad()`` lo dice y las funciones lanzan
``VisionNoDisponible`` con lo que hay que instalar; el resto de la aplicación sigue
funcionando.

Qué hace:

- ``cargar``: decodifica PNG/JPEG/… a gris, con límites de tamaño (falla cerrado).
- ``escalar_para_ocr``: amplía la imagen si el texto es pequeño (Tesseract lee mejor
  con letras de ~30 px de alto); devuelve el factor para volver a las coordenadas.
- ``tinta``: binarización respecto al fondo local (umbral adaptativo), válida con
  texto de color y fondos grises.
- ``componentes``: cajas de los componentes conexos de la tinta.
- ``celdas``: celdas de una tabla. Son las zonas cerradas por **bordes** (gradiente
  morfológico, así valen las rejillas de líneas compartidas, los marcos sueltos de las
  tablas HTML y los bordes grises claros), que no tocan el borde de la imagen, no
  contienen otras zonas y no son agujeros de letras; se ordenan en filas y columnas.
- ``glifos``: OCR con caja y confianza **por carácter** (hOCR de Tesseract).
- ``palabras``: OCR por palabra (TSV de Tesseract).
- ``texto_de_celdas``: deja solo la tinta de dentro de las celdas, pasa el OCR una
  vez y reparte las palabras por celdas (las que se quedan sin leer y tienen tinta se
  leen una a una).

Todas las llamadas a Tesseract tienen tiempo máximo y se pueden **cancelar**
(``Cancelacion``): el proceso se mata y se lanza ``Cancelado``.
"""
from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass

from academic_core.errors import InfrastructureError

MAX_LADO = 12_000              # píxeles por lado
MAX_PIXELES = 40_000_000
MAX_BYTES = 50 * 1024 * 1024
TIEMPO_OCR = 60.0              # segundos por llamada a Tesseract
ALTO_TEXTO_OCR = 32            # alto de letra al que se amplía para el OCR


class VisionNoDisponible(InfrastructureError):
    """Falta una dependencia opcional (el mensaje dice cuál y cómo instalarla)."""


class Cancelado(InfrastructureError):
    """La persona canceló el reconocimiento."""


class Cancelacion:
    """Señal de cancelación compartida entre la interfaz y el hilo que reconoce."""

    def __init__(self) -> None:
        self._e = threading.Event()

    def cancelar(self) -> None:
        self._e.set()

    @property
    def cancelada(self) -> bool:
        return self._e.is_set()

    def comprobar(self) -> None:
        if self._e.is_set():
            raise Cancelado("reconocimiento cancelado")


@dataclass(frozen=True)
class Caja:
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def ancho(self) -> int:
        return self.x1 - self.x0

    @property
    def alto(self) -> int:
        return self.y1 - self.y0

    @property
    def centro(self) -> tuple[float, float]:
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2

    def contiene(self, x: float, y: float) -> bool:
        return self.x0 <= x < self.x1 and self.y0 <= y < self.y1


@dataclass(frozen=True)
class GlifoOCR:
    texto: str
    caja: Caja
    confianza: float
    palabra: int


@dataclass(frozen=True)
class PalabraOCR:
    texto: str
    caja: Caja
    confianza: float
    linea: tuple[int, int, int]     # (bloque, párrafo, línea) de Tesseract


# -- dependencias ----------------------------------------------------------------------------

def _cv():
    try:
        import cv2
        import numpy as np
    except ImportError as e:
        raise VisionNoDisponible(
            "falta OpenCV: instala «opencv-python-headless» (pip) para leer imágenes") from e
    return cv2, np


def tesseract() -> str | None:
    propio = os.environ.get("ACADEMICCORE_TESSERACT")
    if propio:
        return propio if os.path.isfile(propio) and os.access(propio, os.X_OK) else None
    return shutil.which("tesseract")


def disponibilidad() -> dict:
    """Qué hay instalado: ``{"opencv": versión|None, "tesseract": ruta|None,
    "idiomas": [...], "falta": [mensajes]}``."""
    falta = []
    try:
        cv2, _np = _cv()
        ver = cv2.__version__
    except VisionNoDisponible as e:
        ver = None
        falta.append(str(e).split(": ", 1)[-1])
    t = tesseract()
    idiomas: list[str] = []
    if t is None:
        falta.append("falta Tesseract: instala el programa «tesseract» (con el idioma "
                     "«eng») o fija su ruta en ACADEMICCORE_TESSERACT")
    else:
        try:
            p = subprocess.run([t, "--list-langs"], capture_output=True, text=True,
                               timeout=15, check=False)
            idiomas = sorted(x.strip() for x in p.stdout.splitlines()[1:] if x.strip())
        except (OSError, subprocess.TimeoutExpired):
            idiomas = []
        if "eng" not in idiomas:
            falta.append("Tesseract no tiene el idioma «eng»")
    return {"opencv": ver, "tesseract": t, "idiomas": idiomas, "falta": falta}


def exigir() -> None:
    falta = disponibilidad()["falta"]
    if falta:
        raise VisionNoDisponible("; ".join(falta))


# -- imagen ----------------------------------------------------------------------------------

def cargar(datos: bytes):
    """Imagen (bytes de PNG, JPEG, BMP, TIFF…) → matriz de grises ``uint8``."""
    cv2, np = _cv()
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise InfrastructureError("IMAGEN: no hay datos")
    if len(datos) > MAX_BYTES:
        raise InfrastructureError("IMAGEN: el fichero pasa de 50 MiB")
    buf = np.frombuffer(bytes(datos), dtype=np.uint8)
    img = cv2.imdecode(buf, cv2.IMREAD_UNCHANGED)
    if img is None:
        raise InfrastructureError("IMAGEN: no es una imagen que se pueda leer")
    h, w = img.shape[:2]
    if h > MAX_LADO or w > MAX_LADO or h * w > MAX_PIXELES:
        raise InfrastructureError(f"IMAGEN: demasiado grande ({w}×{h})")
    if img.dtype != np.uint8:
        img = cv2.convertScaleAbs(img, alpha=255.0 / max(float(img.max()), 1.0))
    if img.ndim == 3 and img.shape[2] == 4:          # transparencia sobre blanco
        alfa = img[:, :, 3:4].astype(np.float32) / 255.0
        img = (img[:, :, :3].astype(np.float32) * alfa + 255.0 * (1 - alfa)).astype(np.uint8)
    if img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img


def tinta(gris):
    """1 donde hay tinta, 0 en el fondo (umbral adaptativo respecto al entorno)."""
    cv2, np = _cv()
    lado = max(15, (min(gris.shape[:2]) // 8) | 1)
    b = cv2.adaptiveThreshold(gris, 1, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                              cv2.THRESH_BINARY_INV, lado, 15)
    return b.astype(np.uint8)


def componentes(binaria, area_min: int = 4) -> list[Caja]:
    cv2, _np = _cv()
    _n, _lab, st, _c = cv2.connectedComponentsWithStats(binaria, connectivity=8)
    return [Caja(int(x), int(y), int(x + w), int(y + h))
            for x, y, w, h, a in st[1:] if a >= area_min]


def alto_de_texto(cajas: list[Caja]) -> float:
    """Alto típico de letra: mediana de los componentes que no son trazos largos."""
    altos = sorted(c.alto for c in cajas if c.ancho < 3 * max(c.alto, 1) and c.alto >= 3)
    return float(altos[len(altos) // 2]) if altos else 0.0


def escalar_para_ocr(gris, alto: float | None = None):
    """(imagen, factor): amplía si el texto mide menos de ``ALTO_TEXTO_OCR`` px."""
    cv2, _np = _cv()
    if alto is None:
        alto = alto_de_texto(componentes(tinta(gris)))
    if not alto or alto >= ALTO_TEXTO_OCR:
        return gris, 1.0
    f = min(ALTO_TEXTO_OCR / alto, 6.0)
    h, w = gris.shape[:2]
    if h * f > MAX_LADO or w * f > MAX_LADO:
        return gris, 1.0
    return cv2.resize(gris, (round(w * f), round(h * f)), interpolation=cv2.INTER_CUBIC), f


def borrar(gris, cajas: list[Caja], margen: int = 1):
    """Copia de la imagen con esas cajas pintadas del color del fondo (blanco)."""
    _cv2, _np = _cv()
    out = gris.copy()
    h, w = out.shape[:2]
    for c in cajas:
        out[max(c.y0 - margen, 0):min(c.y1 + margen, h),
            max(c.x0 - margen, 0):min(c.x1 + margen, w)] = 255
    return out


# -- tablas ----------------------------------------------------------------------------------

def celdas(gris) -> list[list[Caja | None]]:
    """Celdas de una tabla ordenadas en filas y columnas (``None`` donde falta una)."""
    cv2, np = _cv()
    h, w = gris.shape[:2]
    grad = cv2.morphologyEx(gris, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    borde = cv2.dilate((grad > 12).astype(np.uint8), np.ones((5, 5), np.uint8))
    _n, _lab, st, _c = cv2.connectedComponentsWithStats((1 - borde).astype(np.uint8),
                                                       connectivity=4)
    zonas = [Caja(int(x), int(y), int(x + cw), int(y + ch))
             for x, y, cw, ch, _a in st[1:]
             if x > 0 and y > 0 and x + cw < w and y + ch < h and cw >= 4 and ch >= 4]
    # fuera las que contienen el centro de otra (el hueco entre la tabla y sus celdas)
    zonas = [z for z in zonas
             if not any(o is not z and z.contiene(*o.centro) and o.ancho * o.alto
                        < z.ancho * z.alto for o in zonas)]
    if not zonas:
        return []
    grande = max(z.ancho * z.alto for z in zonas)
    zonas = [z for z in zonas if z.ancho * z.alto >= grande / 6]   # fuera agujeros de letras
    alto = sorted(z.alto for z in zonas)[len(zonas) // 2]
    ancho = sorted(z.ancho for z in zonas)[len(zonas) // 2]
    filas: list[list[Caja]] = []
    for z in sorted(zonas, key=lambda z: z.centro[1]):
        if filas and abs(z.centro[1] - filas[-1][0].centro[1]) < alto / 2:
            filas[-1].append(z)
        else:
            filas.append([z])
    xs: list[float] = []
    for z in sorted(zonas, key=lambda z: z.centro[0]):
        if not xs or z.centro[0] - xs[-1] >= ancho / 2:
            xs.append(z.centro[0])
    rejilla: list[list[Caja | None]] = []
    for f in filas:
        fila: list[Caja | None] = [None] * len(xs)
        for z in f:
            k = min(range(len(xs)), key=lambda i: abs(xs[i] - z.centro[0]))
            if fila[k] is not None:
                return []                          # dos celdas en el mismo sitio: no es tabla
            fila[k] = z
        rejilla.append(fila)
    return rejilla


# -- Tesseract -------------------------------------------------------------------------------

def _tesseract(gris, args: list[str], cancelacion: Cancelacion | None,
               tiempo: float = TIEMPO_OCR) -> str:
    cv2, _np = _cv()
    t = tesseract()
    if t is None:
        raise VisionNoDisponible("falta Tesseract: instala el programa «tesseract» o fija "
                                 "su ruta en ACADEMICCORE_TESSERACT")
    if cancelacion is not None:
        cancelacion.comprobar()
    with tempfile.TemporaryDirectory(prefix="acore-vision-") as d:
        ruta = os.path.join(d, "img.png")
        if not cv2.imwrite(ruta, gris):
            raise InfrastructureError("IMAGEN: no se pudo preparar para el OCR")
        p = subprocess.Popen([t, ruta, "stdout", *args], stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True)
        limite = time.monotonic() + tiempo
        while p.poll() is None:
            if cancelacion is not None and cancelacion.cancelada:
                p.kill()
                p.wait()
                raise Cancelado("reconocimiento cancelado")
            if time.monotonic() > limite:
                p.kill()
                p.wait()
                raise InfrastructureError(f"OCR: Tesseract tardó más de {tiempo:.0f} s")
            time.sleep(0.01)
        out, err = p.communicate()
    if p.returncode != 0:
        raise InfrastructureError(f"OCR: Tesseract falló ({err.strip()[:200]})")
    return out


_CINFO = re.compile(r"<span class='ocrx_cinfo' title='x_bboxes (\d+) (\d+) (\d+) (\d+); "
                    r"x_conf ([\d.]+)'>(.*?)</span>", re.DOTALL)


def glifos(gris, *, psm: int = 7, idioma: str = "eng", lista_blanca: str | None = None,
           cancelacion: Cancelacion | None = None) -> list[GlifoOCR]:
    """OCR con una caja y una confianza por carácter (coordenadas de ``gris``)."""
    args = ["--psm", str(psm), "-l", idioma, "-c", "hocr_char_boxes=1"]
    if lista_blanca:
        args += ["-c", f"tessedit_char_whitelist={lista_blanca}"]
    hocr = _tesseract(gris, [*args, "hocr"], cancelacion)
    out: list[GlifoOCR] = []
    for k, trozo in enumerate(hocr.split("<span class='ocrx_word'")[1:]):
        for x0, y0, x1, y1, conf, txt in _CINFO.findall(trozo):
            texto = html.unescape(txt)
            if texto.strip():
                out.append(GlifoOCR(texto, Caja(int(x0), int(y0), int(x1), int(y1)),
                                    float(conf), k))
    return out


def palabras(gris, *, psm: int = 6, idioma: str = "eng", lista_blanca: str | None = None,
             cancelacion: Cancelacion | None = None) -> list[PalabraOCR]:
    args = ["--psm", str(psm), "-l", idioma]
    if lista_blanca:
        args += ["-c", f"tessedit_char_whitelist={lista_blanca}"]
    tsv = _tesseract(gris, [*args, "tsv"], cancelacion)
    out = []
    for lin in tsv.splitlines()[1:]:
        c = lin.split("\t")
        if len(c) < 12 or not c[11].strip():
            continue
        x, y, w, h = (int(v) for v in c[6:10])
        out.append(PalabraOCR(c[11].strip(), Caja(x, y, x + w, y + h), float(c[10]),
                              (int(c[2]), int(c[3]), int(c[4]))))
    return out


def _sin_espacios(ps: list[PalabraOCR]) -> int:
    return sum(len(p.texto.replace(" ", "")) for p in ps)


def _columnas_de_tinta(binaria) -> list[tuple[int, int]]:
    """Tramos de x con tinta, fundiendo los componentes que se solapan en x (un símbolo
    por tramo: así cuentan como uno el punto y el palo de una «i»)."""
    tramos: list[list[int]] = []
    for c in sorted(componentes(binaria), key=lambda c: c.x0):
        if tramos and c.x0 <= tramos[-1][1]:
            tramos[-1][1] = max(tramos[-1][1], c.x1)
        else:
            tramos.append([c.x0, c.x1])
    return [(a, b) for a, b in tramos]


def texto_de_celdas(gris, rejilla: list[list[Caja | None]], *,
                    cancelacion: Cancelacion | None = None,
                    margen: int = 2) -> list[list[tuple[str, float]]]:
    """Texto y confianza de cada celda (``("", 100.0)`` si la celda no tiene tinta;
    ``("", 0.0)`` si tiene tinta y el OCR no lee nada: es dudosa)."""
    _cv2, np = _cv()
    tin = tinta(gris)
    limpia = np.full_like(gris, 255)
    con_tinta: dict[tuple[int, int], bool] = {}
    for r, fila in enumerate(rejilla):
        for k, z in enumerate(fila):
            if z is None:
                continue
            x0, y0 = z.x0 + margen, z.y0 + margen
            x1, y1 = max(z.x1 - margen, x0), max(z.y1 - margen, y0)
            t = tin[y0:y1, x0:x1]
            con_tinta[(r, k)] = bool(t.sum() >= 4)
            limpia[y0:y1, x0:x1][t > 0] = 0
    img, f = escalar_para_ocr(limpia)
    leido: dict[tuple[int, int], list[PalabraOCR]] = {}
    for p in palabras(img, psm=11, cancelacion=cancelacion):
        cx, cy = p.caja.centro
        for r, fila in enumerate(rejilla):
            for k, z in enumerate(fila):
                if z is not None and z.contiene(cx / f, cy / f):
                    leido.setdefault((r, k), []).append(p)
    out: list[list[tuple[str, float]]] = []
    for r, fila in enumerate(rejilla):
        of = []
        for k, z in enumerate(fila):
            if z is None or not con_tinta.get((r, k)):
                of.append(("", 100.0))
                continue
            ps = sorted(leido.get((r, k), []), key=lambda p: p.caja.x0)
            n = len(_columnas_de_tinta(tin[z.y0 + margen:z.y1 - margen,
                                           z.x0 + margen:z.x1 - margen]))
            if not ps or _sin_espacios(ps) != n:
                # el modo disperso no la vio, o leyó más o menos símbolos de los que hay
                # (medido: una «C» sola leída «Cc»): se lee la celda sola
                rec = limpia[z.y0:z.y1, z.x0:z.x1]
                rec, _f = escalar_para_ocr(np.pad(rec, 20, constant_values=255))
                solas = palabras(rec, psm=10 if n == 1 else 7, cancelacion=cancelacion)
                if solas and (_sin_espacios(solas) == n or not ps):
                    ps = solas
            if ps:
                texto = " ".join(p.texto for p in ps)
                conf = min(p.confianza for p in ps)
                if _sin_espacios(ps) != n:
                    conf = 0.0                      # sigue sin cuadrar: dudosa
                    if n == 1 and len(texto) == 2 and texto[0].upper() == texto[1].upper():
                        texto = texto[0].upper()    # «Cc» en un solo símbolo: «C», dudosa
                of.append((texto, conf))
            else:
                of.append(("", 0.0))
        out.append(of)
    return out


# -- tablas de texto (sin rejilla) ------------------------------------------------------------

@dataclass(frozen=True)
class Ficha:
    """Un grupo de símbolos seguidos de una fila (``P1``, ``0``…): su caja, el texto que
    leyó el OCR, la confianza y los agujeros de cada símbolo (topología, independiente
    del OCR: un 0 tiene uno, un 1 ninguno)."""
    caja: Caja
    texto: str
    confianza: float
    agujeros: tuple[int, ...]


def agujeros(binaria) -> int:
    """Huecos cerrados de un recorte binario (contornos interiores de área apreciable)."""
    cv2, _np = _cv()
    cont, jer = cv2.findContours(binaria.astype("uint8"), cv2.RETR_CCOMP,
                                 cv2.CHAIN_APPROX_SIMPLE)
    if jer is None:
        return 0
    return sum(1 for c, h in zip(cont, jer[0]) if h[3] >= 0 and cv2.contourArea(c) >= 4)


def _franjas(perfil, minimo: int) -> list[tuple[int, int]]:
    out, ini = [], None
    for i, v in enumerate(list(perfil) + [0]):
        if v > 0 and ini is None:
            ini = i
        elif v == 0 and ini is not None:
            if i - ini >= minimo:
                out.append((ini, i))
            ini = None
    return out


def filas_de_texto(gris, *, lista_blanca_cuerpo: str | None = None,
                   cancelacion: Cancelacion | None = None) -> list[list[Ficha]]:
    """Una tabla escrita como texto (sin rejilla): fichas por fila, en orden.

    Las franjas mucho más bajas que el texto (``====``, ``----``) se descartan; el OCR va
    fila a fila (la primera, sin lista blanca; las demás con ``lista_blanca_cuerpo``)."""
    _cv2, np = _cv()
    img, f = escalar_para_ocr(gris)
    tin = tinta(img)
    franjas = _franjas(tin.sum(axis=1), 2)
    if not franjas:
        return []
    alto = sorted(b - a for a, b in franjas)[len(franjas) // 2]
    franjas = [(a, b) for a, b in franjas if b - a >= 0.6 * alto]
    filas: list[list[Ficha]] = []
    for n, (a, b) in enumerate(franjas):
        if cancelacion is not None:
            cancelacion.comprobar()
        banda = tin[a:b]
        comps = componentes(banda, area_min=3)
        # fuera lo que queda dentro de otro símbolo (el punto del «0» con punto, que
        # Tesseract no reconoce: medido en MIT 6.004); la topología no cambia
        interiores = [c for c in comps if any(o is not c and o.x0 < c.x0 and c.x1 < o.x1
                                              and o.y0 < c.y0 and c.y1 < o.y1 for o in comps)]
        for c in interiores:
            banda = banda.copy()
            banda[c.y0:c.y1, c.x0:c.x1] = 0
        comps = [c for c in comps if c not in interiores]
        simb = []
        for c in sorted(comps, key=lambda c: c.x0):
            if simb and c.x0 < simb[-1].x1:
                o = simb[-1]
                simb[-1] = Caja(o.x0, min(o.y0, c.y0), max(o.x1, c.x1), max(o.y1, c.y1))
            else:
                simb.append(c)
        simb = [c for c in simb if c.alto >= 0.4 * (b - a)]        # fuera «=», «-» sueltos
        if not simb:
            continue
        ancho = sorted(c.ancho for c in simb)[len(simb) // 2]
        grupos: list[list[Caja]] = [[simb[0]]]
        for c in simb[1:]:
            if c.x0 - grupos[-1][-1].x1 <= 0.6 * max(ancho, b - a) / 2:
                grupos[-1].append(c)
            else:
                grupos.append([c])
        fila_img = np.full_like(img[a:b], 255)
        for g in grupos:
            for c in g:
                fila_img[c.y0:c.y1, c.x0:c.x1][banda[c.y0:c.y1, c.x0:c.x1] > 0] = 0
        lista = None if n == 0 else lista_blanca_cuerpo
        gl = glifos(np.pad(fila_img, 20, constant_values=255), psm=7, lista_blanca=lista,
                    cancelacion=cancelacion)
        textos = [x.texto for x in gl]
        confs = [x.confianza for x in gl]
        fichas: list[Ficha] = []
        cuenta = sum(len(g) for g in grupos)
        k = 0
        for g in grupos:
            caja = Caja(round(g[0].x0 / f), round((a + min(c.y0 for c in g)) / f),
                        round(g[-1].x1 / f), round((a + max(c.y1 for c in g)) / f))
            hs = tuple(agujeros(banda[c.y0:c.y1, c.x0:c.x1]) for c in g)
            if len(textos) == cuenta:            # un carácter por símbolo: se emparejan
                t = "".join(textos[k:k + len(g)])
                conf = min(confs[k:k + len(g)])
            else:                                # no cuadra: símbolo a símbolo
                partes = []
                for c in g:
                    rec = np.pad(fila_img[c.y0:c.y1, c.x0:c.x1], 20, constant_values=255)
                    uno = glifos(rec, psm=10, lista_blanca=lista, cancelacion=cancelacion)
                    partes.append(uno[0] if len(uno) == 1 else None)
                if all(partes):
                    t = "".join(x.texto for x in partes)
                    conf = min(x.confianza for x in partes)
                else:                            # sigue sin leerse: la ficha queda vacía
                    t, conf = "", 0.0
            k += len(g)
            fichas.append(Ficha(caja, t, conf, hs))
        filas.append(fichas)
    return filas


__all__ = [
    "Caja",
    "Cancelacion",
    "Cancelado",
    "Ficha",
    "GlifoOCR",
    "PalabraOCR",
    "VisionNoDisponible",
    "agujeros",
    "alto_de_texto",
    "borrar",
    "cargar",
    "celdas",
    "componentes",
    "disponibilidad",
    "escalar_para_ocr",
    "exigir",
    "filas_de_texto",
    "glifos",
    "palabras",
    "tesseract",
    "texto_de_celdas",
    "tinta",
]
