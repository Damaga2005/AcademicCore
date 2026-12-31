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
import itertools
import os
import re
import shutil
import string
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
    """Señal de cancelación compartida entre la interfaz y el hilo que reconoce; lleva
    también el **avance** (0–100, solo sube), que la interfaz consulta (DL-13 corte 15).

    El hilo marca fases con ``tramo(desde, hasta)`` y, dentro de un bucle de OCR,
    ``parte(hecho, total)`` lleva el avance proporcionalmente dentro del tramo. Una sola
    llamada a Tesseract no se puede trocear: mientras dura, ``estimar`` avanza por el tiempo
    transcurrido dentro del paso en curso, sin pasar del 90 % de ese paso hasta que acaba (es
    una **estimación**, no una medida del trabajo hecho)."""

    def __init__(self) -> None:
        self._e = threading.Event()
        self._avance = 0
        self._tramo = (0, 100)
        self._paso = (0, 100)

    @property
    def avance(self) -> int:
        """Porcentaje hecho (entero de 0 a 100)."""
        return self._avance

    def _sube(self, pct: int) -> None:
        self._avance = max(self._avance, min(100, max(0, int(pct))))

    def tramo(self, desde: int, hasta: int) -> None:
        """Empieza una fase que ocupa del ``desde`` al ``hasta`` por ciento."""
        self._tramo = self._paso = (desde, max(desde, hasta))
        self._sube(desde)

    def parte(self, hecho: int, total: int) -> None:
        """``hecho`` de ``total`` pasos de la fase en curso."""
        a, b = self._tramo
        if total > 0:
            hecho = min(hecho, total)
            self._paso = (a + (b - a) * hecho // total, a + (b - a) * min(hecho + 1, total) // total)
            self._sube(self._paso[0])

    def estimar(self, segundos: float, esperado: float = 2.0) -> None:
        """Avance estimado dentro del paso en curso tras ``segundos`` de una llamada que
        suele tardar ``esperado``: se acerca al 90 % del paso sin llegar."""
        a, b = self._paso
        if segundos > 0:
            self._sube(a + int((b - a) * 0.9 * segundos / (segundos + esperado)))

    def terminar(self) -> None:
        self._sube(100)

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
    # OpenCV rechaza al decodificar lo que pase de este número de píxeles (solo si se fija
    # antes de importarlo): así no reserva memoria para una imagen enorme (DL-13 corte 14)
    os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(MAX_PIXELES))
    try:
        import cv2
        import numpy as np
    except ImportError as e:
        raise VisionNoDisponible(
            "falta OpenCV: instala «opencv-python-headless» (pip) para leer imágenes") from e
    return cv2, np


_WHICH_ORIG = shutil.which


def tesseract() -> str | None:
    propio = os.environ.get("ACADEMICCORE_TESSERACT")
    if propio:
        return propio if os.path.isfile(propio) and os.access(propio, os.X_OK) else None
    ruta = shutil.which("tesseract")
    if ruta is not None:
        return ruta
    if shutil.which is not _WHICH_ORIG:
        return None
    if os.name == "nt":
        for cand in (
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ):
            if os.path.isfile(cand):
                return cand
    return None


def tessdata_dir() -> str | None:
    """Directorio tessdata local (usuario o empaquetado) si contiene ``spa.traineddata`` y ``eng.traineddata``."""
    propio = os.environ.get("ACADEMICCORE_TESSDATA")
    if propio and os.path.isdir(propio):
        return propio
    cands: list[str] = []
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        if base:
            cands.append(os.path.join(base, "AcademicCore", "tessdata"))
    # Carpeta empaquetada junto a los recursos de la app (PyInstaller / instalador Windows)
    cands.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "tessdata"))
    for cand in cands:
        if os.path.isfile(os.path.join(cand, "spa.traineddata")) and os.path.isfile(os.path.join(cand, "eng.traineddata")):
            return cand
    return None


def _tess_base_args(ruta_tess: str) -> list[str]:
    td = tessdata_dir()
    return [ruta_tess, "--tessdata-dir", td] if td else [ruta_tess]


@dataclass(frozen=True)
class ResultadoOCR:
    texto: str
    confianza_media: float
    palabras_baja_confianza: tuple[str, ...]
    estrategia: str
    angulo_deg: float


def detectar_orientacion_deg(ruta_tess: str, payload: bytes, tiempo: float = 20.0) -> int:
    """Detecta rotación gruesa (0, 90, 180 o 270°) con Tesseract OSD si ``osd.traineddata`` existe."""
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            fh.write(payload)
            tmp = fh.name
        # OSD siempre reside en el tessdata del sistema (junto al binario) aunque el usuario use tessdata propio
        cmd = [ruta_tess, tmp, "stdout", "--psm", "0"]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tiempo, check=False)
        out = (p.stdout or "") + "\n" + (p.stderr or "")
        m_rot = re.search(r"Rotate:\s*(0|90|180|270)\b", out)
        m_conf = re.search(r"Orientation confidence:\s*(\d+(?:\.\d+)?)", out)
        if m_rot and m_conf and float(m_conf[1]) >= 2.0:
            return int(m_rot[1])
        return 0
    except Exception:  # noqa: BLE001
        return 0
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _rotar_recto(gris, grados: int):
    cv2, _np = _cv()
    if grados == 90:
        return cv2.rotate(gris, cv2.ROTATE_90_CLOCKWISE)
    if grados == 180:
        return cv2.rotate(gris, cv2.ROTATE_180)
    if grados == 270:
        return cv2.rotate(gris, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return gris


def _suffix_imagen(payload: bytes) -> str:
    if payload.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if payload.startswith(b"BM"):
        return ".bmp"
    if payload.startswith((b"II*\x00", b"MM\x00*")):
        return ".tiff"
    return ".png"


def _ocr_tsv(ruta_tess: str, payload: bytes, idiomas: tuple[str | None, ...], tiempo: float) -> tuple[str, float, tuple[str, ...]]:
    """Ejecuta Tesseract en modo TSV para obtener texto + confianza media + palabras dudosas (<60%)."""
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=_suffix_imagen(payload), delete=False) as fh:
            fh.write(payload)
            tmp = fh.name
        extra_tess = _tess_base_args(ruta_tess)[1:]
        mejor_texto, mejor_conf, mejor_bajas = "", -1.0, ()
        hubo_exito = False
        ultimo_err = ""
        for lang in idiomas:
            cmd = [ruta_tess, tmp, "stdout", *extra_tess, "--oem", "3", "--psm", "6"] + (["-l", lang] if lang else []) + ["-c", "tessedit_create_tsv=1", "-c", "tessedit_create_txt=0"]
            try:
                p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tiempo, check=False)
            except subprocess.TimeoutExpired:
                ultimo_err = "tiempo agotado"
                break
            if p.returncode != 0:
                ultimo_err = (p.stderr or p.stdout or "").strip()
                continue
            hubo_exito = True
            raw = p.stdout.strip()
            if not raw:
                continue
            if not raw.startswith("level\tpage_num\t"):
                return raw, 50.0, ()
            lineas_map: dict[tuple[str, str, str], list[str]] = {}
            confs: list[float] = []
            bajas: list[str] = []
            for row in p.stdout.splitlines()[1:]:
                cols = row.split("\t")
                if len(cols) < 12:
                    continue
                word = cols[11].strip()
                if not word:
                    continue
                try:
                    c = float(cols[10])
                except ValueError:
                    c = -1.0
                if c >= 0:
                    confs.append(c)
                    if c < 60.0 and any(ch.isalnum() for ch in word):
                        bajas.append(word)
                key = (cols[2], cols[3], cols[4])
                lineas_map.setdefault(key, []).append(word)
            texto = "\n".join(" ".join(ws) for ws in lineas_map.values()).strip()
            if texto:
                media = sum(confs) / len(confs) if confs else 0.0
                if media > mejor_conf:
                    mejor_texto, mejor_conf, mejor_bajas = texto, media, tuple(bajas[:12])
                break
        if not hubo_exito:
            raise InfrastructureError(f"OCR: tesseract falló ({ultimo_err or 'sin datos'})")
        return mejor_texto, max(0.0, mejor_conf), mejor_bajas
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def texto_documento_con_confianza(
    datos: bytes,
    *,
    idiomas: tuple[str | None, ...] = ("spa+eng", "eng", None),
    preprocesar: bool = True,
    tiempo: float = 120.0,
) -> ResultadoOCR:
    """OCR multi-estrategia con puntuación de confianza y preprocesado adaptativo (sombras, CLAHE, inclinación).

    Prueba primero una pasada limpia (rápida y óptima para capturas y PDFs); si la confianza
    media es < 78 % o el texto es muy corto, prueba automáticamente igualado de sombras + CLAHE
    y alto contraste, eligiendo la estrategia con mejor confianza.
    """
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise ValueError("la imagen está vacía")
    ruta_tess = tesseract()
    if ruta_tess is None:
        raise VisionNoDisponible(
            "OCR no disponible: tesseract no está instalado o no está en el PATH")
    payload = bytes(datos)
    ang_corr = 0.0
    if not preprocesar:
        txt, conf, bajas = _ocr_tsv(ruta_tess, payload, idiomas, tiempo)
        return ResultadoOCR(txt, conf, bajas, "directa", 0.0)
    try:
        cv2, np = _cv()
        gris = cargar(payload)
    except (VisionNoDisponible, InfrastructureError):
        txt, conf, bajas = _ocr_tsv(ruta_tess, payload, idiomas, tiempo)
        return ResultadoOCR(txt, conf, bajas, "sin_opencv", 0.0)

    # 0) Techo de resolución para CPUs modestas (evita atascos en fotos 4K / páginas A4 densas)
    h0, w0 = gris.shape[:2]
    if max(h0, w0) > 1500:
        esc = 1500.0 / float(max(h0, w0))
        gris = cv2.resize(gris, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA)

    # 1) Rectificación automática de perspectiva solo si los 4 bordes son oscuros (hoja sobre mesa)
    try:
        bordes = np.concatenate([gris[0, :], gris[-1, :], gris[:, 0], gris[:, -1]])
        if float(np.median(bordes)) < 110.0 and float(np.median(gris)) > float(np.median(bordes)) + 40.0:
            if (esquinas := esquinas_papel(gris, fraccion_min=0.25)) is not None:
                gris = enderezar(gris, esquinas)
    except Exception:  # noqa: BLE001
        pass

    # 2) Auto-orientación 90°/180°/270° si el texto está girado o boca abajo (OSD)
    rot_gruesa = detectar_orientacion_deg(ruta_tess, a_png(gris))
    if rot_gruesa in (90, 180, 270):
        gris = _rotar_recto(gris, rot_gruesa)
        ang_corr += float(rot_gruesa)

    try:
        ang = inclinacion(gris)
        if 0.4 <= abs(ang) <= 10.0:
            gris = rotar(gris, -ang)
            ang_corr += float(ang)
    except Exception:  # noqa: BLE001
        pass

    h_txt = alto_de_texto(componentes(tinta(gris)))
    if 0 < h_txt < 22.0:
        fac = min(2.0, 26.0 / h_txt)
        # Mantener siempre el techo de 1500 px por lado para velocidad óptima en CPUs modestas
        max_fac = 1500.0 / float(max(gris.shape[:2]))
        fac = min(fac, max(1.0, max_fac))
        if fac > 1.05:
            gris = cv2.resize(gris, None, fx=fac, fy=fac, interpolation=cv2.INTER_CUBIC)

    def _pad(img):
        return a_png(cv2.copyMakeBorder(img, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255))

    fondo = cv2.GaussianBlur(gris, (0, 0), 25)
    std_fondo = float(np.std(fondo))
    img_limpia = igualar_fondo(gris) if std_fondo > 12.0 else gris
    txt_a, conf_a, bajas_a = _ocr_tsv(ruta_tess, _pad(img_limpia), idiomas, tiempo)
    mejor = ResultadoOCR(txt_a, conf_a, bajas_a, "limpia", ang_corr)

    if conf_a >= 74.0 and len(txt_a) >= 12:
        return mejor

    # Estrategia B: igualado de sombras + CLAHE + binarización Otsu (fotos de móvil con sombra o papel oscuro)
    eq = igualar_fondo(gris)
    clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(eq)
    _thr, otsu = cv2.threshold(clahe, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    txt_b, conf_b, bajas_b = _ocr_tsv(ruta_tess, _pad(otsu), idiomas, tiempo)
    if txt_b and (conf_b > mejor.confianza_media + 2.0 or (not mejor.texto and txt_b)):
        mejor = ResultadoOCR(txt_b, conf_b, bajas_b, "sombras_clahe", ang_corr)

    if mejor.confianza_media >= 68.0 and len(mejor.texto) >= 12:
        return mejor

    # Estrategia C: realce de nitidez (unsharp mask) solo para escaneos realmente borrosos (< 68 %)
    blur = cv2.GaussianBlur(eq, (0, 0), 1.5)
    sharp = cv2.addWeighted(eq, 1.6, blur, -0.6, 0)
    txt_c, conf_c, bajas_c = _ocr_tsv(ruta_tess, _pad(sharp), idiomas, tiempo)
    if txt_c and (conf_c > mejor.confianza_media + 2.0 or (not mejor.texto and txt_c)):
        mejor = ResultadoOCR(txt_c, conf_c, bajas_c, "nitidez", ang_corr)

    # Estrategia E: umbral adaptativo gaussiano + filtrado de ruido solo si sigue bajo (< 62 %)
    if mejor.confianza_media < 62.0 or len(mejor.texto) < 8:
        den = cv2.medianBlur(eq, 3)
        adap = cv2.adaptiveThreshold(
            den, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
        )
        txt_e, conf_e, bajas_e = _ocr_tsv(ruta_tess, _pad(adap), idiomas, tiempo)
        if txt_e and (conf_e > mejor.confianza_media + 2.0 or (not mejor.texto and txt_e)):
            mejor = ResultadoOCR(txt_e, conf_e, bajas_e, "adaptativa_denoise", ang_corr)

    # Estrategia D: si la confianza sigue muy baja (< 50 %), probar 180° (boca abajo)
    if mejor.confianza_media < 50.0 and rot_gruesa == 0:
        img_180 = _rotar_recto(img_limpia, 180)
        txt_r, conf_r, bajas_r = _ocr_tsv(ruta_tess, _pad(img_180), idiomas, tiempo)
        if txt_r and conf_r > mejor.confianza_media + 4.0:
            mejor = ResultadoOCR(txt_r, conf_r, bajas_r, "rotada_180", ang_corr + 180.0)

    return mejor


def texto_documento(
    datos: bytes,
    *,
    idiomas: tuple[str | None, ...] = ("spa+eng", "eng", None),
    preprocesar: bool = True,
    tiempo: float = 120.0,
) -> str:
    """Lee un bloque de texto (enunciado, hoja o página escaneada) con Tesseract local."""
    res = texto_documento_con_confianza(datos, idiomas=idiomas, preprocesar=preprocesar, tiempo=tiempo)
    if res.texto:
        return res.texto
    # Respaldo directo si TSV devolvió vacío
    ruta_tess = tesseract()
    if ruta_tess is None:
        raise VisionNoDisponible("OCR no disponible: tesseract no está instalado o no está en el PATH")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            fh.write(bytes(datos))
            tmp = fh.name
        ultimo = None
        for lang in idiomas:
            cmd = [*_tess_base_args(ruta_tess), tmp, "stdout"] + (["-l", lang] if lang else [])
            ultimo = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=tiempo, check=False)
            if ultimo.returncode == 0 and ultimo.stdout.strip():
                return ultimo.stdout
        if ultimo is None or ultimo.returncode != 0:
            detalle = (ultimo.stderr.strip()[:200] if ultimo is not None else "")
            raise InfrastructureError(f"tesseract falló: {detalle}")
        return ultimo.stdout
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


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
            p = subprocess.run([*_tess_base_args(t), "--list-langs"], capture_output=True, text=True, encoding="utf-8", errors="replace",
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


def _lados_png(datos: bytes) -> tuple[int, int] | None:
    """(ancho, alto) de la cabecera de un PNG, sin decodificar los píxeles."""
    if datos[:8] != b"\x89PNG\r\n\x1a\n" or len(datos) < 24 or datos[12:16] != b"IHDR":
        return None
    return int.from_bytes(datos[16:20], "big"), int.from_bytes(datos[20:24], "big")


def cargar(datos: bytes):
    """Imagen (bytes de PNG, JPEG, BMP, TIFF…) → matriz de grises ``uint8``."""
    cv2, np = _cv()
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise InfrastructureError("IMAGEN: no hay datos")
    if len(datos) > MAX_BYTES:
        raise InfrastructureError("IMAGEN: el fichero pasa de 50 MiB")
    lados = _lados_png(bytes(datos))
    if lados and (lados[0] > MAX_LADO or lados[1] > MAX_LADO or lados[0] * lados[1] > MAX_PIXELES):
        raise InfrastructureError(f"IMAGEN: demasiado grande ({lados[0]}×{lados[1]})")
    buf = np.frombuffer(bytes(datos), dtype=np.uint8)
    try:
        img = cv2.imdecode(buf, cv2.IMREAD_UNCHANGED)
    except cv2.error:                       # cabecera imposible o más píxeles que el límite
        raise InfrastructureError("IMAGEN: no es una imagen que se pueda leer") from None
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


def solo_negro(datos: bytes, *, saturacion: int = 60, largo: int = 25):
    """Imagen en color con trazos de colores encima (los lazos de un mapa de Karnaugh, las
    flechas de una explicación): gris con lo **coloreado** en blanco y las rayas negras
    largas que esos trazos cortaban, recosidas. ``None`` si la imagen no tiene color (no hay
    nada que quitar). Lo impreso en color (códigos, rótulos) también desaparece: quien la use
    lee eso en la imagen original."""
    cv2, np = _cv()
    img = cv2.imdecode(np.frombuffer(bytes(datos), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    color = (hsv[:, :, 1] > saturacion) & (hsv[:, :, 2] > 60)
    if int(color.sum()) < 20:
        return None
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gris[color] = 255
    # el borde suavizado de un trazo de color queda gris claro y sin color: fuera también
    # (cortaría una celda en dos al buscar la rejilla, que mira el gradiente)
    cerca = cv2.dilate(color.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    gris[cerca & (gris > 110)] = 255
    m = (gris < 128).astype(np.uint8)
    # una raya de la rejilla cortada por un trazo de color: se cierra a lo largo y se queda
    # solo lo que es raya larga (el texto no llega a ``2·largo``)
    h = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, largo), np.uint8)),
                         cv2.MORPH_OPEN, np.ones((1, 2 * largo), np.uint8))
    v = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((largo, 1), np.uint8)),
                         cv2.MORPH_OPEN, np.ones((2 * largo, 1), np.uint8))
    gris[((h | v) > 0) & color] = 0
    # y las motas oscuras que deja un punteado de color (su centro, sin saturación), salvo
    # las que son parte de una raya
    raya = (h | v) > 0
    _n, lab, st, _c = cv2.connectedComponentsWithStats((gris < 200).astype(np.uint8), connectivity=8)
    for i in range(1, _n):
        x, y, cw, ch, area = (int(v) for v in st[i])
        if area <= 12 and cerca[y:y + ch, x:x + cw].any() and not raya[y:y + ch, x:x + cw].any():
            gris[lab == i] = 255
    return gris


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


def componentes_con_barras_pegadas(binaria) -> list[Caja]:
    """Componentes de una línea de texto, separando las barras de negación que tocan la
    letra de debajo (medido: ECE 2020 de Georgia Tech, la barra de una «B̄» cursiva queda
    a un píxel en diagonal y la «B» sale como un solo componente, sin barra).

    Una barra pegada es un trazo horizontal de al menos el 60 % del alto de las letras,
    de filas seguidas, que queda entero **por encima** del borde superior típico de las
    letras (la mediana de sus techos): el palo de arriba de una «E» o una «T» está en ese
    borde, no encima. Esas filas se quitan de la letra y la barra es su propio componente.
    Sin barras pegadas, igual que ``componentes``."""
    _cv2, np = _cv()
    cajas = componentes(binaria)
    letras = [c for c in cajas if c.ancho < 3 * max(c.alto, 1) and c.alto >= 3]
    if len(letras) < 2:
        return cajas
    altos = sorted(c.alto for c in letras)
    alto_max = altos[-1]
    alto = sorted(c.alto for c in letras if 2 * c.alto >= alto_max)
    alto_c = alto[len(alto) // 2]
    # el techo de las mayúsculas (las minúsculas de «Out» no cuentan)
    cuerpo = sorted(c.y0 for c in letras if 20 * c.alto >= 17 * alto_c)
    techo = cuerpo[len(cuerpo) // 2]
    largo = max(4, (6 * alto_c + 9) // 10)
    b = binaria.copy()
    nuevas: list[Caja] = []
    for c in cajas:
        if c.y0 > techo - 2 or c.alto <= 3 or c.ancho < 3 * max(1, c.alto // 8):
            continue        # una barra pegada asoma al menos 2 píxeles sobre las demás letras
        # filas de arriba de la caja con un tramo continuo largo, antes del techo
        filas = []
        x_ini = x_fin = None
        for y in range(c.y0, min(techo + 1, c.y1)):
            fila = b[y, c.x0:c.x1]
            mejor = (0, 0, 0)
            ini = None
            for x in range(len(fila) + 1):
                if x < len(fila) and fila[x]:
                    ini = x if ini is None else ini
                elif ini is not None:
                    if x - ini > mejor[0]:
                        mejor = (x - ini, ini, x)
                    ini = None
            # en el techo solo sigue el borde de abajo, deshilachado, de una barra ya vista;
            # la primera fila puede venir partida (el borde de arriba, antialiasado)
            if mejor[0] < (largo if y < techo else (largo + 1) // 2) or (y >= techo and not filas):
                if y == c.y0 and y + 1 < techo:
                    filas.append(y)
                    continue
                break
            filas.append(y)
            x_ini = mejor[1] if x_ini is None else min(x_ini, mejor[1])
            x_fin = mejor[2] if x_fin is None else max(x_fin, mejor[2])
        if x_ini is None or len(filas) > max(3, alto[len(alto) // 2] // 6):
            continue
        y_fin = filas[-1] + 1
        resto = b[y_fin:c.y1, c.x0:c.x1]
        if not np.any(resto):
            continue                    # es una barra suelta: ya era su propio componente
        b[filas[0]:y_fin, c.x0 + x_ini:c.x0 + x_fin] = 0
        nuevas.append(Caja(c.x0 + x_ini, filas[0], c.x0 + x_fin, y_fin))
    if not nuevas:
        return cajas
    return componentes(b) + nuevas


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


# -- preparar la imagen (§13.4 paso 2: recorte y enderezado) ---------------------------------

MAX_INCLINACION = 15.0         # grados que se buscan al corregir la inclinación
PASO_INCLINACION = 0.25


def a_png(gris) -> bytes:
    cv2, _np = _cv()
    ok, buf = cv2.imencode(".png", gris)
    if not ok:
        raise InfrastructureError("IMAGEN: no se pudo codificar")
    return buf.tobytes()


def recortar(gris, caja: Caja):
    """La zona ``caja`` (recortada a la imagen); falla si queda vacía."""
    h, w = gris.shape[:2]
    x0, y0 = max(0, min(caja.x0, caja.x1)), max(0, min(caja.y0, caja.y1))
    x1, y1 = min(w, max(caja.x0, caja.x1)), min(h, max(caja.y0, caja.y1))
    if x1 - x0 < 4 or y1 - y0 < 4:
        raise InfrastructureError("IMAGEN: el recorte está vacío o fuera de la imagen")
    return gris[y0:y1, x0:x1].copy()


def _ordenar(esquinas):
    """Arriba-izquierda, arriba-derecha, abajo-derecha, abajo-izquierda."""
    _cv2, np = _cv()
    p = np.asarray(esquinas, dtype=np.float32).reshape(4, 2)
    s, d = p.sum(axis=1), np.diff(p, axis=1).ravel()
    o = np.array([p[np.argmin(s)], p[np.argmin(d)], p[np.argmax(s)], p[np.argmax(d)]],
                 dtype=np.float32)
    if len({tuple(x) for x in o.tolist()}) != 4:
        raise InfrastructureError("IMAGEN: las cuatro esquinas no forman un cuadrilátero")
    return o


def enderezar(gris, esquinas):
    """Corrige la perspectiva: el cuadrilátero de ``esquinas`` (cuatro puntos, en
    cualquier orden) pasa a ser un rectángulo del tamaño de sus lados más largos."""
    cv2, np = _cv()
    o = _ordenar(esquinas)
    if not cv2.isContourConvex(o.reshape(-1, 1, 2)) or cv2.contourArea(o) < 64:
        raise InfrastructureError("IMAGEN: las esquinas no forman un cuadrilátero convexo")
    ancho = round(max(np.linalg.norm(o[1] - o[0]), np.linalg.norm(o[2] - o[3])))
    alto = round(max(np.linalg.norm(o[3] - o[0]), np.linalg.norm(o[2] - o[1])))
    if ancho > MAX_LADO or alto > MAX_LADO:
        raise InfrastructureError("IMAGEN: el resultado sería demasiado grande")
    dst = np.array([[0, 0], [ancho - 1, 0], [ancho - 1, alto - 1], [0, alto - 1]],
                   dtype=np.float32)
    m = cv2.getPerspectiveTransform(o, dst)
    plano = cv2.warpPerspective(gris, m, (ancho, alto), flags=cv2.INTER_CUBIC,
                                borderMode=cv2.BORDER_REPLICATE)
    return limpiar_borde(igualar_fondo(plano))


def igualar_fondo(gris):
    """Foto → papel blanco uniforme: se divide por el fondo estimado (cierre morfológico
    grande, que borra la tinta) para quitar la luz desigual, y una mediana 3×3 quita el
    grano. La tinta queda oscura; el contraste entre trazos no cambia de orden."""
    cv2, np = _cv()
    h, w = gris.shape[:2]
    k = max(15, (min(h, w) // 10) | 1)
    fondo = cv2.morphologyEx(gris, cv2.MORPH_CLOSE,
                             cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    fondo = cv2.GaussianBlur(fondo, (0, 0), k / 4)
    plano = np.clip(gris.astype(np.float32) / np.maximum(fondo, 1) * 255, 0, 255)
    return cv2.medianBlur(plano.astype(np.uint8), 3)


BANDA_BORDE = 0.04             # fracción de cada lado que se considera «borde»


def limpiar_borde(gris):
    """Copia con la franja del borde (``BANDA_BORDE`` de cada lado) pasada a papel, salvo
    la tinta que **entra hacia dentro** (el marco de una tabla, una letra cortada por el
    recorte). Quita el canto de la hoja y el fondo que queda al marcar las esquinas un
    poco por fuera, con su halo. Se pinta del color del papel, no de blanco: un blanco
    junto a papel gris haría que el papel de al lado pareciera tinta."""
    cv2, np = _cv()
    h, w = gris.shape[:2]
    bh, bw = max(1, round(h * BANDA_BORDE)), max(1, round(w * BANDA_BORDE))
    n, lab, st, _c = cv2.connectedComponentsWithStats(tinta(gris), connectivity=8)
    banda = np.ones((h, w), bool)
    banda[bh:h - bh, bw:w - bw] = False
    dentro = np.zeros((h, w), np.uint8)
    for i in range(1, n):
        x, y, cw, ch, _a = st[i]
        if bw <= x and x + cw <= w - bw and bh <= y and y + ch <= h - bh:
            continue                                    # no llega a la franja
        comp = lab == i
        if (comp & ~banda).any():
            dentro[comp] = 1                            # entra hacia dentro: se queda
    dentro = cv2.dilate(dentro, np.ones((3, 3), np.uint8)) > 0
    out = gris.copy()
    out[banda & ~dentro] = _papel(gris)
    return out


def esquinas_papel(gris, fraccion_min: float = 0.2):
    """Esquinas de una hoja clara sobre un fondo más oscuro (foto de un papel), o
    ``None`` si no hay un cuadrilátero claro que ocupe al menos ``fraccion_min`` de la
    imagen. No sustituye a marcar las esquinas a mano: es una propuesta."""
    cv2, np = _cv()
    h, w = gris.shape[:2]
    suave = cv2.GaussianBlur(gris, (5, 5), 0)
    _t, claro = cv2.threshold(suave, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    claro = cv2.morphologyEx(claro, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    cs, _j = cv2.findContours(claro, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in sorted(cs, key=cv2.contourArea, reverse=True)[:3]:
        area = cv2.contourArea(c)
        if area < fraccion_min * h * w or area > 0.98 * h * w:
            continue
        ap = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        if len(ap) == 4 and cv2.isContourConvex(ap):
            return [tuple(int(v) for v in p[0]) for p in ap]
    return None


def _papel(gris) -> int:
    """Gris típico del fondo (mediana de lo que no es tinta)."""
    _cv2, np = _cv()
    tin = tinta(gris)
    return int(np.median(gris[tin == 0])) if (tin == 0).any() else 255


def rotar(gris, grados: float):
    """Gira ``grados`` (positivo: antihorario) ampliando el lienzo. Lo nuevo se rellena
    del color del papel: un blanco junto a papel gris haría que el papel pareciera tinta."""
    cv2, _np = _cv()
    h, w = gris.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), grados, 1.0)
    c, s = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * s + w * c + 0.5), int(h * c + w * s + 0.5)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(gris, m, (nw, nh), flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=_papel(gris))


def inclinacion(gris) -> float:
    """Ángulo (grados) que hay que girar (con ``rotar``) para que las líneas de texto
    queden horizontales.

    Se usan los **pies** de los símbolos altos (borde inferior de los componentes de al
    menos 0,6 veces la altura mediana de la mitad alta): están en la línea base. Para
    cada ángulo en ±``MAX_INCLINACION`` (pasos de ``PASO_INCLINACION``) se giran esos
    puntos y se mide cuánto se concentran en franjas horizontales (suma de cuadrados
    del histograma); gana el más concentrado y, a igualdad, el de menor giro. Signos,
    rayas y puntos no cuentan (no están en la línea base). 0 si hay menos de dos pies."""
    _cv2, np = _cv()
    cs = componentes(tinta(gris))
    if len(cs) < 2:
        return 0.0
    altos = sorted(c.alto for c in cs)
    ref = altos[len(altos) // 2:][len(altos[len(altos) // 2:]) // 2]
    pies = [c for c in cs if c.alto >= 0.6 * ref and c.ancho < 3 * c.alto]
    if len(pies) < 2:
        return 0.0
    x = np.array([(c.x0 + c.x1) / 2 for c in pies])
    y = np.array([c.y1 for c in pies], dtype=float)
    banda = max(2.0, ref / 8)
    mejor, ang = None, 0.0
    for k in range(-round(MAX_INCLINACION / PASO_INCLINACION),
                   round(MAX_INCLINACION / PASO_INCLINACION) + 1):
        a = k * PASO_INCLINACION
        t = np.radians(a)
        yr = -np.sin(t) * x + np.cos(t) * y        # la misma convención que ``rotar``
        _v, cuenta = np.unique(np.floor(yr / banda), return_counts=True)
        v = int((cuenta * cuenta).sum())
        if mejor is None or v > mejor or (v == mejor and abs(a) < abs(ang)):
            mejor, ang = v, a
    return _afinar(x, y, ang, ref)


def _afinar(x, y, ang: float, ref: float) -> float:
    """Afina el ángulo de la búsqueda: con ese giro se agrupan los pies por líneas
    (huecos de más de media letra) y se ajusta **una** pendiente común a todas por
    mínimos cuadrados (cada línea con su propia altura), descartando después los pies a
    más de un cuarto y luego de un octavo de letra de su recta (colas, «|», signos).
    Si no hay al menos una línea con dos pies, o el ajuste se va a más de 2° de la
    búsqueda, se queda la búsqueda."""
    _cv2, np = _cv()
    t = np.radians(ang)
    yr = -np.sin(t) * x + np.cos(t) * y
    orden = np.argsort(yr)
    grupos, actual = [], [orden[0]]
    for i, j in itertools.pairwise(orden):
        if yr[j] - yr[i] > ref / 2:
            grupos.append(actual)
            actual = []
        actual.append(j)
    grupos.append(actual)
    usar = [np.array(g) for g in grupos if len(g) >= 2]
    if not usar:
        return ang
    pendiente = np.tan(t)
    for limite in (None, ref / 4, ref / 8):
        sxy = sxx = 0.0
        quedan = []
        for g in usar:
            dx = x[g] - x[g].mean()
            dy = y[g] - y[g].mean()
            res = dy - pendiente * dx
            g2 = g if limite is None else g[np.abs(res - np.median(res)) <= limite]
            if len(g2) < 2:
                continue
            quedan.append(g2)
            dx = x[g2] - x[g2].mean()
            sxy += float((dx * (y[g2] - y[g2].mean())).sum())
            sxx += float((dx * dx).sum())
        if sxx <= 0:
            return ang
        pendiente = sxy / sxx
        usar = quedan
    fino = float(np.degrees(np.arctan(pendiente)))
    return fino if abs(fino - ang) <= 2.0 else ang


MIN_GIRO = 1.0                 # por debajo, no se gira (es del orden del error medido)


def sin_inclinacion(gris):
    """(imagen girada, grados girados). Con menos de ``MIN_GIRO`` grados no se gira:
    girar interpola (emborrona) y ese ángulo es del orden del error de la estimación
    (±0,5° medido en imágenes sintéticas); el OCR tolera esa inclinación."""
    a = inclinacion(gris)
    return (rotar(gris, a), a) if abs(a) >= MIN_GIRO else (gris, 0.0)


# -- tablas ----------------------------------------------------------------------------------


def celdas(gris) -> list[list[Caja | None]]:
    """Celdas de una tabla ordenadas en filas y columnas (``None`` donde falta una)."""
    cv2, np = _cv()
    h, w = gris.shape[:2]
    k = np.ones((3, 3), np.uint8)
    grad = cv2.morphologyEx(gris, cv2.MORPH_GRADIENT, k)
    umbral = 12.0
    if np.median(grad) > 0:
        # papel con grano (foto, JPEG): se suaviza antes del gradiente y el umbral sube con
        # el gradiente típico del papel. En una imagen limpia (mediana 0) no se toca nada.
        # (Una mediana 3×3 no vale: borra los marcos de 1 px.)
        grad = cv2.morphologyEx(cv2.GaussianBlur(gris, (3, 3), 0), cv2.MORPH_GRADIENT, k)
        umbral = max(umbral, 3.0 * float(np.median(grad)))
    borde = cv2.dilate((grad > umbral).astype(np.uint8), np.ones((5, 5), np.uint8))
    _n, _lab, st, _c = cv2.connectedComponentsWithStats((1 - borde).astype(np.uint8),
                                                       connectivity=4)
    # con los píxeles de cada zona (el hueco entre el marco de la tabla y sus celdas es un
    # anillo: pocos píxeles para su caja; una celda, aunque tenga letras, está casi llena)
    pixeles = {Caja(int(x), int(y), int(x + cw), int(y + ch)): int(a)
               for x, y, cw, ch, a in st[1:]
               if x > 0 and y > 0 and x + cw < w and y + ch < h and cw >= 4 and ch >= 4}
    zonas = list(pixeles)
    # una celda partida por una diagonal (la esquina «AB\\CD» de un mapa de Karnaugh): dos
    # zonas con casi la misma caja son una sola celda
    unidas: list[Caja] = []
    for z in zonas:
        for i, o in enumerate(unidas):
            ix = min(z.x1, o.x1) - max(z.x0, o.x0)
            iy = min(z.y1, o.y1) - max(z.y0, o.y0)
            az, ao = z.ancho * z.alto, o.ancho * o.alto
            # de tamaño parecido y solapadas en más de la mitad (dos celdas de una rejilla
            # nunca se solapan: las separa la raya)
            if ix > 0 and iy > 0 and max(az, ao) <= 2 * min(az, ao) \
                    and 2 * ix * iy >= min(az, ao):
                unidas[i] = Caja(min(z.x0, o.x0), min(z.y0, o.y0), max(z.x1, o.x1),
                                 max(z.y1, o.y1))
                pixeles[unidas[i]] = pixeles.get(z, 0) + pixeles.get(o, 0)
                break
        else:
            unidas.append(z)
    zonas = unidas
    # fuera las que contienen el centro de otra (el hueco entre la tabla y sus celdas)
    # (un agujero diminuto dentro de una celda, como el que dejan dos «1» que se tocan por
    # la base, no cuenta: medido, quitaba la celda «11» de un mapa de Karnaugh)
    # (y el hueco de un «0» grande —un mapa impreso a 200 ppp con letra de 30 px— tampoco: la
    # celda que lo rodea está casi llena; el hueco que se quita es un anillo, con menos de la
    # mitad de los píxeles de su caja. Medido: sin esto se perdían las celdas con «0» de los
    # mapas de UW CSE 369 Sp26 y Wi26)
    zonas = [z for z in zonas
             if not any(o is not z and z.contiene(*o.centro) and o.ancho * o.alto
                        < z.ancho * z.alto and min(o.ancho, o.alto) >= 8 for o in zonas)
             or 2 * pixeles.get(z, 0) > z.ancho * z.alto]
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
            o = fila[k]
            if o is not None:
                # dos trozos en el mismo sitio: si juntos caben en una celda, son una celda
                # partida (la diagonal de la esquina de un mapa y el texto que la toca); si
                # no, no es una tabla
                u = Caja(min(o.x0, z.x0), min(o.y0, z.y0), max(o.x1, z.x1), max(o.y1, z.y1))
                if 4 * u.ancho > 5 * ancho or 4 * u.alto > 5 * alto:
                    return []
                z = u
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
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        # La salida se lee en hilos mientras corre: sin hacerlo, una salida
        # grande (el hOCR con cajas por carácter) llena el buffer del pipe,
        # Tesseract se bloquea escribiendo y nunca termina (medido: una línea
        # de Michigan EECS 270 agotaba los 60 s en Windows; por CLI, 0,4 s).
        salida: list[str] = []
        errores: list[str] = []

        def _leer(stream, destino):
            try:
                for linea in stream:
                    destino.append(linea)
            except (OSError, ValueError):
                pass

        hilos = [threading.Thread(target=_leer, args=(p.stdout, salida), daemon=True),
                 threading.Thread(target=_leer, args=(p.stderr, errores), daemon=True)]
        for hilo in hilos:
            hilo.start()
        inicio = time.monotonic()
        limite = inicio + tiempo
        while p.poll() is None:
            if cancelacion is not None:
                cancelacion.estimar(time.monotonic() - inicio)
            if cancelacion is not None and cancelacion.cancelada:
                p.kill()
                p.wait()
                raise Cancelado("reconocimiento cancelado")
            if time.monotonic() > limite:
                p.kill()
                p.wait()
                raise InfrastructureError(f"OCR: Tesseract tardó más de {tiempo:.0f} s")
            time.sleep(0.01)
        for hilo in hilos:
            hilo.join(timeout=5)
        out, err = "".join(salida), "".join(errores)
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


def subindice(gris, caja: Caja, *, cancelacion: Cancelacion | None = None,
              margen: int = 2) -> tuple[str, float] | None:
    """Nombre con subíndice numérico (``In₁``, ``PS₀``) en una celda: ``("In1", conf)``.

    El subíndice es el último trozo de tinta, a la derecha de los demás, más bajo que las
    mayúsculas (como mucho 3/4 de su alto), con la parte de arriba por debajo de ellas y que
    **baja de la línea base** (medido en las tablas de UW CSE 369: 1–3 px a 200 ppp; una «n»
    o una «t» final se apoyan en la línea base y no cuentan). El nombre se lee solo con letras
    y cifras y el subíndice solo con cifras; si alguno no se lee, ``None``. Sin subíndice,
    ``None``."""
    _cv2, np = _cv()
    x0, y0 = caja.x0 + margen, caja.y0 + margen
    x1, y1 = max(caja.x1 - margen, x0 + 1), max(caja.y1 - margen, y0 + 1)
    rec = gris[y0:y1, x0:x1]
    cs = sorted(componentes(tinta(rec)), key=lambda c: c.x0)
    if len(cs) < 2:
        return None
    alto = max(c.alto for c in cs)
    resto, sub = cs[:-1], cs[-1]
    base = max(c.y1 for c in resto if 5 * c.alto >= 4 * alto) if any(
        5 * c.alto >= 4 * alto for c in resto) else None
    arriba = min(c.y0 for c in resto)
    if (base is None or 4 * sub.alto > 3 * alto or sub.y1 <= base
            or 10 * (sub.y0 - arriba) < 3 * alto or sub.x0 < max(c.x1 for c in resto) - 1):
        return None
    m = np.full_like(rec, 255)
    for c in resto:
        trozo = rec[c.y0:c.y1, c.x0:c.x1]
        m[c.y0:c.y1, c.x0:c.x1] = np.minimum(m[c.y0:c.y1, c.x0:c.x1], trozo)
    nombre = m[:, :max(c.x1 for c in resto) + 1]
    cifra = rec[:, sub.x0:sub.x1 + 1]
    lecturas = []
    letras = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    for img, lista, psm in ((nombre, letras, 7), (cifra, "0123456789", 10)):
        img = np.pad(img, 20, constant_values=255)
        img = escalar_para_ocr(img)[0]
        ps = [p for p in palabras(img, psm=psm, lista_blanca=lista, cancelacion=cancelacion)
              if p.texto.strip()]
        if not ps:
            return None
        lecturas.append(("".join(p.texto for p in ps), min(p.confianza for p in ps)))
    (texto, c1), (digito, c2) = lecturas
    if not digito.isdigit() or not texto[:1].isalpha():
        return None
    return texto + digito, min(c1, c2)


def texto_de_celdas(gris, rejilla: list[list[Caja | None]], *,
                    cancelacion: Cancelacion | None = None,
                    margen: int = 2) -> list[list[tuple[str, float]]]:
    """Texto y confianza de cada celda (``("", 100.0)`` si la celda no tiene tinta;
    ``("", 0.0)`` si tiene tinta y el OCR no lee nada: es dudosa)."""
    cv2, np = _cv()
    tin = tinta(gris)
    mascara = np.zeros(gris.shape[:2], np.uint8)
    con_tinta: dict[tuple[int, int], bool] = {}
    for r, fila in enumerate(rejilla):
        for k, z in enumerate(fila):
            if z is None:
                continue
            x0, y0 = z.x0 + margen, z.y0 + margen
            x1, y1 = max(z.x1 - margen, x0), max(z.y1 - margen, y0)
            t = tin[y0:y1, x0:x1]
            con_tinta[(r, k)] = bool(t.sum() >= 4)
            mascara[y0:y1, x0:x1][t > 0] = 1
    mascara = cv2.dilate(mascara, np.ones((3, 3), np.uint8))
    limpia = np.where(mascara > 0, gris, 255).astype(gris.dtype)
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
        if cancelacion is not None:
            cancelacion.parte(r, len(rejilla))      # por filas: las relecturas van celda a celda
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
                rec_base = np.pad(limpia[z.y0:z.y1, z.x0:z.x1], 20, constant_values=255)
                rec, _f = escalar_para_ocr(rec_base)
                modos_celda = (10, 8, 7) if n == 1 else (7, 6)
                solas: list[PalabraOCR] = []
                for psm_c in modos_celda:
                    cand = palabras(rec, psm=psm_c, cancelacion=cancelacion)
                    if cand:
                        solas = cand
                        if _sin_espacios(cand) == n:
                            break
                if not solas or _sin_espacios(solas) != n:
                    alto_c = alto_de_texto(componentes(tinta(rec_base)))
                    if alto_c and alto_c > 1.5 * ALTO_TEXTO_OCR:
                        fr = ALTO_TEXTO_OCR / alto_c
                        red = cv2.resize(rec_base, None, fx=fr, fy=fr, interpolation=cv2.INTER_AREA)
                        for psm_c in modos_celda:
                            cand = palabras(red, psm=psm_c, cancelacion=cancelacion)
                            if cand and (_sin_espacios(cand) == n or not solas):
                                solas = cand
                                if _sin_espacios(cand) == n:
                                    break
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


# -- rótulos alrededor de una rejilla (mapas de Karnaugh) --------------------------------------


def _caja_de(rejilla: list[list[Caja | None]]) -> Caja | None:
    cs = [c for f in rejilla for c in f if c is not None]
    if not cs:
        return None
    return Caja(min(c.x0 for c in cs), min(c.y0 for c in cs),
                max(c.x1 for c in cs), max(c.y1 for c in cs))


_CONFUNDE_CODIGO = re.compile(r"[01OIL]{1,2}")
_ROTULO = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_CODIGO_01 = re.compile(r"[01]{1,2}")


def _leer_rotulo(rec, un_trazo: bool, cancelacion: Cancelacion | None) -> tuple[str, float]:
    """Un rótulo leído como una línea y con solo mayúsculas y cifras (medido: psm 8 lee
    «11» como «a» o «mn» y «01» como «OL»), a su tamaño y ampliado: si las dos lecturas
    no coinciden, confianza 0 (medido: ampliada, una «P» suelta no se leía). Con un solo
    trazo se lee además como carácter suelto, con la misma regla."""
    _cv2, np = _cv()
    rec = np.pad(rec, 20, constant_values=255)
    lecturas: list[tuple[str, float]] = []
    modos = [7, 10] if un_trazo else [7]
    for img in (rec, escalar_para_ocr(rec)[0]):
        for psm in modos:
            ps = [p for p in palabras(img, psm=psm, lista_blanca=_ROTULO,
                                      cancelacion=cancelacion) if p.texto.strip()]
            if ps:
                lecturas.append(("".join(p.texto for p in ps), min(p.confianza for p in ps)))
    if not lecturas and un_trazo:
        # letra aislada gruesa (medido: «B» en negrita de 32 px en corchetes de mapas de
        # Karnaugh del Libro de Teoría ETSETB): psm 7 y 10 no devuelven nada, psm 8 sí
        ps = [p for p in palabras(rec, psm=8, lista_blanca=_ROTULO,
                                  cancelacion=cancelacion) if p.texto.strip()]
        if ps:
            lecturas.append(("".join(p.texto for p in ps), min(p.confianza for p in ps)))
    if not lecturas:
        # letra grande (más del doble de lo que lee mejor Tesseract): reducida, a su tamaño
        # preferido y con las mismas dos lecturas; medido: la «B» de 54 px (letra de palo
        # seco) del mapa de UW CSE 369 Sp26 no salía a su tamaño y reducida se lee
        alto = alto_de_texto(componentes(tinta(rec)))
        if alto and alto > 1.5 * ALTO_TEXTO_OCR:
            f = ALTO_TEXTO_OCR / alto
            red = _cv2.resize(rec, None, fx=f, fy=f, interpolation=_cv2.INTER_AREA)
            for psm in modos:
                ps = [p for p in palabras(red, psm=psm, lista_blanca=_ROTULO,
                                          cancelacion=cancelacion) if p.texto.strip()]
                if ps:
                    lecturas.append(("".join(p.texto for p in ps),
                                     min(p.confianza for p in ps)))
    if not lecturas:
        return "", 0.0
    texto, conf = lecturas[0]
    if any(t != texto for t, _c in lecturas):
        conf = 0.0
    if _CONFUNDE_CODIGO.fullmatch(texto) and not _CODIGO_01.fullmatch(texto):
        # letras que se confunden con 0 y 1 («OL», «O1»): se relee solo con «0» y «1»;
        # si así sale un código, se toma, **con confianza 0** (dudoso: lo revisa la persona)
        qs = [q for q in palabras(rec, psm=7, lista_blanca="01", cancelacion=cancelacion)
              if q.texto.strip()]
        alt = "".join(q.texto for q in qs)
        if _CODIGO_01.fullmatch(alt) and len(alt) == len(texto):
            texto, conf = alt, 0.0
    return texto, conf


def rotulos(gris, rejilla: list[list[Caja | None]], *,
            cancelacion: Cancelacion | None = None) -> list[PalabraOCR]:
    """Lo escrito **fuera** de la rejilla (nombres, códigos, letras de corchetes), con su
    caja en coordenadas de la imagen.

    Se borra la rejilla y se quitan los trazos (rayas de los corchetes, restos de líneas:
    componentes cuatro veces más largos que anchos) y lo que es mucho mayor que una celda.
    Cada grupo de tinta (componentes seguidos en una línea) se lee solo, como una línea y
    con solo mayúsculas y cifras. Variables de nombre «O», «I» o «L» se confunden con los
    códigos: si un grupo de esas letras se relee como código, queda con confianza 0."""
    cv2, np = _cv()
    caja = _caja_de(rejilla)
    if caja is None:
        return []
    h, w = gris.shape[:2]
    altos = sorted(c.alto for f in rejilla for c in f if c is not None)
    celda = altos[len(altos) // 2]
    tin = tinta(gris).copy()
    m = 6
    tin[max(0, caja.y0 - m):min(h, caja.y1 + m), max(0, caja.x0 - m):min(w, caja.x1 + m)] = 0
    # raya: cuatro veces más larga que ancha **y** larga (más de 0,6 celdas); un «1» también
    # es fino, pero corto (medido: con solo la proporción se borraban los «1» de «11»)
    todos = componentes(tin)

    def diagonal(c) -> bool:
        # la raya en diagonal de la esquina (Toronto ECE 241): grande y casi sin tinta
        # dentro de su caja (una letra de ese tamaño llena mucho más)
        if 5 * min(c.ancho, c.alto) < 3 * celda // 2:
            return False
        return 5 * int(tin[c.y0:c.y1, c.x0:c.x1].sum()) < max(1, c.ancho * c.alto)
    comps = [c for c in todos
             if not ((4 * c.ancho <= c.alto or 4 * c.alto <= c.ancho)
                     and 5 * max(c.ancho, c.alto) > 3 * celda)
             and not diagonal(c)
             and 6 * c.alto >= celda and c.alto <= 2 * celda and c.ancho <= 4 * celda]
    # subíndices («X₁X₂»): un trozo pequeño pegado abajo a la derecha de un trozo de rótulo
    subindices: dict[Caja, Caja] = {}
    for c in todos:
        if c in comps or not (12 * c.alto >= celda and 6 * c.alto < celda and 3 * c.ancho <= celda):
            continue
        dueno = [k for k in comps if 0 <= c.x0 - k.x1 <= max(2, k.alto // 3)
                 and k.y0 + k.alto // 3 <= (c.y0 + c.y1) // 2 <= k.y1 + c.alto // 2
                 and k not in subindices]
        if len(dueno) == 1:
            subindices[dueno[0]] = c
    # trazos finos y planos más cortos que una celda: candidatos a barra de negación
    planas = [c for c in componentes(tin, area_min=2)
              if 3 * c.alto <= c.ancho and 6 * c.alto < celda and c.ancho <= celda]
    # se copian los grises de la imagen (con su borde suavizado) solo donde hay tinta de un
    # rótulo; medido: en blanco y negro puro, Tesseract no veía un «11» que en gris sí lee
    mascara = np.zeros(gris.shape[:2], np.uint8)
    for c in comps:
        mascara[c.y0:c.y1, c.x0:c.x1][tin[c.y0:c.y1, c.x0:c.x1] > 0] = 1
    mascara = cv2.dilate(mascara, np.ones((3, 3), np.uint8))
    limpia = np.where(mascara > 0, gris, 255).astype(gris.dtype)
    # grupos de tinta: componentes seguidos en una línea (un rótulo cada uno)
    grupos: list[list[int]] = []
    for c in sorted(comps, key=lambda c: c.x0):
        for g in grupos:
            alto = max(g[3] - g[1], c.alto)
            if abs((g[1] + g[3]) - (c.y0 + c.y1)) < alto and c.x0 - g[2] < 0.6 * alto:
                g[:] = [min(g[0], c.x0), min(g[1], c.y0), max(g[2], c.x1), max(g[3], c.y1)]
                break
        else:
            grupos.append([c.x0, c.y0, c.x1, c.y1])
    out: list[PalabraOCR] = []
    for i, (x0, y0, x1, y1) in enumerate(grupos):
        g = Caja(x0, y0, x1, y1)
        if cancelacion is not None:
            cancelacion.comprobar()
            cancelacion.parte(i, len(grupos))
        miembros = [c for c in comps if g.contiene(*c.centro)]
        texto, conf = _leer_rotulo(limpia[y0:y1, x0:x1], len(miembros) == 1, cancelacion)
        if miembros and all(c in subindices for c in miembros):
            # cada letra con su subíndice, leídos por separado (Tesseract no lee «X₁X₂»
            # entero); el resultado queda **con confianza 0** (dudoso)
            def solo(k: Caja):
                # el trozo aislado: con el margen de lectura entraba el subíndice vecino
                # (medido: «X» leída «yXe» con el «₃» de al lado)
                aislada = np.full_like(gris, 255)
                aislada[k.y0:k.y1, k.x0:k.x1] = gris[k.y0:k.y1, k.x0:k.x1]
                return aislada
            partes = []
            for c in sorted(miembros, key=lambda c: c.x0):
                letra, _cl = simbolo(solo(c), c, string.ascii_uppercase, cancelacion=cancelacion)
                if len(letra) > 1 and len(set(letra)) == 1:
                    letra = letra[0]         # «XX»: la misma letra repetida
                cifra, _cc = simbolo(solo(subindices[c]), subindices[c], "0123456789",
                                     cancelacion=cancelacion)
                if len(letra) != 1 or len(cifra) != 1:
                    partes = []
                    break
                partes.append(letra.upper() + cifra)
            if partes:
                texto, conf = "".join(partes), 0.0
        if 2 <= len(miembros) <= 4 and (not texto or (texto.isalpha() and len(texto) < len(miembros))):
            # nombres en minúscula («y z» de Toronto ECE 241): con solo mayúsculas se pierde
            # la «y». Se releen con minúsculas; si sale una letra por trozo de tinta, se toma
            # en mayúscula, **con confianza 0** (dudoso)
            rec = np.pad(limpia[y0:y1, x0:x1], 20, constant_values=255)
            ps = [q for q in palabras(rec, psm=7, lista_blanca=_LETRAS_Y_CIFRAS,
                                      cancelacion=cancelacion) if q.texto.strip()]
            alt = "".join(q.texto for q in ps).replace(" ", "")
            if alt.isalpha() and len(alt) == len(miembros):
                texto, conf = alt.upper(), 0.0
        if not texto:
            continue
        # barra de negación encima de una letra («B̄» en un mapa con llaves; medido: ECE 2020
        # de Georgia Tech): un trazo fino y plano justo encima que la cubre en buena parte
        alto_g = y1 - y0
        if len(texto) == 1 and texto.isalpha() and any(
                b.y1 <= y0 and 2 * (y0 - b.y1) <= alto_g
                and 5 * (min(b.x1, x1) - max(b.x0, x0)) >= 3 * (x1 - x0)
                and b.ancho <= 3 * (x1 - x0) for b in planas):
            texto += "'"
        elif 2 <= len(texto) <= 4 and texto.isalpha() and len(miembros) == len(texto):
            # un producto con barras sobre cada letra («C̄D̄» de un mapa; medido: final de
            # Fa18 de ECE 2020): cada barra cubre una letra, no más de una y media
            letras_ = sorted(miembros, key=lambda c: c.x0)
            nuevo = ""
            for ch, c in zip(texto, letras_):
                nuevo += ch
                if any(b.y1 <= c.y0 and 2 * (c.y0 - b.y1) <= alto_g
                       and 5 * (min(b.x1, c.x1) - max(b.x0, c.x0)) >= 3 * c.ancho
                       and 2 * b.ancho <= 3 * max(c.ancho, 1) + 4 for b in planas):
                    nuevo += "'"
            texto = nuevo
        out.append(PalabraOCR(texto, g, conf, (0, 0, 0)))
    return out


def esquina(gris, caja: Caja, *, cancelacion: Cancelacion | None = None,
            margen: int = 3) -> tuple[str, float] | None:
    """Esquina partida por una diagonal (``AB`` arriba a la derecha, ``CD`` abajo a la
    izquierda): ``("AB CD", confianza)``, lo de arriba primero. ``None`` si no hay diagonal
    (trazo que cruza más de 3/5 de la celda a lo ancho y a lo alto)."""
    cv2, np = _cv()
    x0, y0 = caja.x0 + margen, caja.y0 + margen
    x1, y1 = caja.x1 - margen, caja.y1 - margen
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    tin = (tinta(gris)[y0:y1, x0:x1] > 0).astype(np.uint8)
    n, lab, st, _c = cv2.connectedComponentsWithStats(tin, connectivity=8)
    diag = [i for i in range(1, n)
            if 5 * st[i][2] > 3 * (x1 - x0) and 5 * st[i][3] > 3 * (y1 - y0)]
    if not diag:
        return None
    for i in diag:
        tin[lab == i] = 0                  # solo los píxeles de la diagonal, no su caja
    letras = sorted((c for c in componentes(tin) if c.alto >= 4),
                    key=lambda c: c.y0)
    # dos renglones: los componentes se reparten por el centro en y
    grupos: list[list[Caja]] = []
    for c in letras:
        for g in grupos:
            if abs(sum(k.y0 + k.y1 for k in g) / len(g) - (c.y0 + c.y1)) < max(k.alto for k in g):
                g.append(c)
                break
        else:
            grupos.append([c])
    if len(grupos) != 2:
        return ("", 0.0)
    textos, confs = [], []
    for g in sorted(grupos, key=lambda g: min(k.y0 for k in g)):
        gx0, gy0 = min(k.x0 for k in g), min(k.y0 for k in g)
        gx1, gy1 = max(k.x1 for k in g), max(k.y1 for k in g)
        rec = np.full((gy1 - gy0, gx1 - gx0), 255, np.uint8)
        trozo = gris[y0 + gy0:y0 + gy1, x0 + gx0:x0 + gx1]
        sel = tin[gy0:gy1, gx0:gx1] > 0
        rec[sel] = trozo[sel]
        rec_pad = np.pad(rec, 20, constant_values=255)
        rec, _f = escalar_para_ocr(rec_pad)
        ps = [p for p in palabras(rec, psm=7, lista_blanca=_ROTULO[10:], cancelacion=cancelacion)
              if p.texto.strip()]
        if not ps or len("".join(p.texto for p in ps)) < len(g):
            ps_alnum = [p for p in palabras(rec, psm=7, lista_blanca=_LETRAS_Y_CIFRAS,
                                            cancelacion=cancelacion) if p.texto.strip()]
            if ps_alnum and (not ps or len("".join(p.texto for p in ps_alnum)) > len("".join(p.texto for p in ps))):
                ps = ps_alnum
        if not ps:
            return ("", 0.0)
        textos.append("".join(p.texto for p in ps))
        confs.append(min(p.confianza for p in ps))
    return " ".join(textos), min(confs)


def esquina_libre(gris, x: int, y: int, celda: int, *,
                  cancelacion: Cancelacion | None = None) -> tuple[str, float] | None:
    """Esquina de un mapa dibujada como una **diagonal suelta** que acaba en ``(x, y)`` (la
    esquina de arriba a la izquierda de la primera celda de valores), con los nombres por
    fuera de la rejilla: los de las columnas encima de la diagonal y los de las filas debajo
    («AB» arriba, «C» o «CD» a la izquierda). ``("AB C", confianza)`` o ``None`` si no hay
    una diagonal que llegue a ese punto. Se busca en ``2·celda`` hacia arriba y a la
    izquierda."""
    cv2, np = _cv()
    x0, y0 = max(0, x - 2 * celda), max(0, y - 2 * celda)
    if x - x0 < 8 or y - y0 < 8:
        return None
    tin = (tinta(gris)[y0:y + 2, x0:x + 2] > 0).astype(np.uint8)
    n, lab, st, _c = cv2.connectedComponentsWithStats(tin, connectivity=8)
    h, w = tin.shape
    diag = None
    for i in range(1, n):
        cx, cy, cw, ch, _a = (int(v) for v in st[i])
        # llega a la esquina, ocupa más de un tercio en x y en y y baja hacia la derecha
        if cx + cw >= w - 6 and cy + ch >= h - 6 and 3 * cw >= celda and 3 * ch >= celda:
            ys, xs = np.nonzero(lab == i)
            izq = ys[xs <= cx + cw // 4]
            if izq.size and int(izq.mean()) < cy + ch // 2:
                diag = (i, cx, cy, cx + cw, cy + ch)
                break
    if diag is None:
        return None
    i, dx0, dy0, dx1, dy1 = diag
    # solo los píxeles **de la recta** (una letra que la toca, como la «C» pegada a la
    # diagonal, es del mismo componente y tiene que quedar)
    ys, xs = np.nonzero(lab == i)
    largo = max(1.0, float(np.hypot(dx1 - dx0, dy1 - dy0)))
    dist = np.abs((dx1 - dx0) * (ys - dy0) - (dy1 - dy0) * (xs - dx0)) / largo
    grosor = max(2.0, float(np.median(dist)) * 2 + 1.5)
    recta = dist <= grosor
    tin[ys[recta], xs[recta]] = 0
    arriba: list[Caja] = []
    abajo: list[Caja] = []
    for c in componentes(tin):
        if not (celda // 8 <= c.alto <= celda) or c.ancho > celda or c.x1 >= w - 2 or c.y1 >= h - 2:
            continue
        if (4 * c.ancho <= c.alto or 4 * c.alto <= c.ancho) and 2 * max(c.ancho, c.alto) > celda:
            continue                          # un trozo de raya de la rejilla, no una letra
        mx, my = c.centro
        # lado de la recta de (dx0, dy0) a (dx1, dy1): producto vectorial
        lado = (dx1 - dx0) * (my - dy0) - (dy1 - dy0) * (mx - dx0)
        (abajo if lado > 0 else arriba).append(c)
    textos, confs = [], []
    for g in (arriba, abajo):
        if not g:
            return ("", 0.0)
        gx0, gy0 = min(k.x0 for k in g), min(k.y0 for k in g)
        gx1, gy1 = max(k.x1 for k in g), max(k.y1 for k in g)
        rec = np.full((gy1 - gy0, gx1 - gx0), 255, np.uint8)
        trozo = gris[y0 + gy0:y0 + gy1, x0 + gx0:x0 + gx1]
        sel = np.zeros_like(rec, dtype=bool)
        for k in g:
            sel[k.y0 - gy0:k.y1 - gy0, k.x0 - gx0:k.x1 - gx0] |= tin[k.y0:k.y1, k.x0:k.x1] > 0
        rec[sel] = trozo[sel]
        rec_pad = np.pad(rec, 20, constant_values=255)
        rec, _f = escalar_para_ocr(rec_pad)
        ps = [p for p in palabras(rec, psm=7, lista_blanca=_ROTULO[10:], cancelacion=cancelacion)
              if p.texto.strip()]
        if not ps or len("".join(p.texto for p in ps)) < len(g):
            ps_alnum = [p for p in palabras(rec, psm=7, lista_blanca=_LETRAS_Y_CIFRAS,
                                            cancelacion=cancelacion) if p.texto.strip()]
            if ps_alnum and (not ps or len("".join(p.texto for p in ps_alnum)) > len("".join(p.texto for p in ps))):
                ps = ps_alnum
        if not ps:
            return ("", 0.0)
        textos.append("".join(p.texto for p in ps))
        confs.append(min(p.confianza for p in ps))
    return " ".join(textos), min(confs)


def oscuro(datos: bytes):
    """Gris en el que el texto de **color** queda oscuro (el canal más bajo de cada píxel):
    un código naranja o un nombre rosa, que en gris normal salen claros. ``None`` si la
    imagen no es en color."""
    cv2, np = _cv()
    img = cv2.imdecode(np.frombuffer(bytes(datos), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return None
    return img.min(axis=2).astype(np.uint8)


def releer_celda(gris, caja: Caja, lista_blanca: str, *, margen: int = 3,
                 cancelacion: Cancelacion | None = None,
                 solo_grandes: bool = False, cerrar: int = 0) -> tuple[str, float]:
    """Una celda leída sola (una línea) con solo los signos de ``lista_blanca``. Con
    ``solo_grandes``, antes se borra la tinta de menos de la mitad de alto que el signo más
    alto (restos de un lazo punteado, una esquina de la rejilla)."""
    _cv2, np = _cv()
    rec = gris[caja.y0 + margen:caja.y1 - margen, caja.x0 + margen:caja.x1 - margen]
    if rec.size == 0:
        return "", 0.0
    if solo_grandes:
        cs = componentes(tinta(rec), area_min=1)
        if cs:
            alto = max(c.alto for c in cs)
            rec = rec.copy()
            for c in cs:
                if 2 * c.alto < alto:
                    rec[c.y0:c.y1, c.x0:c.x1] = 255
    if cerrar:
        # un trazo cortado por algo que se quitó (un lazo de color encima): se cierra el hueco
        rec = _cv2.erode(rec, np.ones((cerrar, cerrar), np.uint8))   # tinta oscura: crece
        rec = _cv2.dilate(rec, np.ones((cerrar, cerrar), np.uint8))
    rec_pad = np.pad(rec, 20, constant_values=255)
    rec, _f = escalar_para_ocr(rec_pad)
    ps: list[PalabraOCR] = []
    for psm_r in (7, 10, 8):
        ps = [p for p in palabras(rec, psm=psm_r, lista_blanca=lista_blanca, cancelacion=cancelacion)
              if p.texto.strip()]
        if ps:
            break
    if not ps:
        alto_c = alto_de_texto(componentes(tinta(rec_pad)))
        if alto_c and alto_c > 1.5 * ALTO_TEXTO_OCR:
            fr = ALTO_TEXTO_OCR / alto_c
            red = _cv2.resize(rec_pad, None, fx=fr, fy=fr, interpolation=_cv2.INTER_AREA)
            for psm_r in (10, 8, 7):
                ps = [p for p in palabras(red, psm=psm_r, lista_blanca=lista_blanca, cancelacion=cancelacion)
                      if p.texto.strip()]
                if ps:
                    break
    if not ps:
        return "", 0.0
    return "".join(p.texto for p in ps), min(p.confianza for p in ps)


def lineas_de_celda(gris, caja: Caja, *, margen: int = 3) -> list[Caja]:
    """Las líneas de texto de una celda: tramos de filas con tinta separados por al menos 2
    filas en blanco (medido: «AB» encima de «01» en cada celda de cabecera, KTH IE1204). Cada
    una, recortada a su tinta, en coordenadas de la imagen."""
    _cv2, np = _cv()
    x0, y0 = caja.x0 + margen, caja.y0 + margen
    x1, y1 = caja.x1 - margen, caja.y1 - margen
    if x1 <= x0 or y1 <= y0:
        return []
    t = tinta(gris[y0:y1, x0:x1])
    # la tinta que toca el borde es la rejilla, no texto
    cs = [c for c in componentes(t, area_min=4)
          if c.x0 > 0 and c.y0 > 0 and c.x1 < t.shape[1] and c.y1 < t.shape[0]]
    if not cs:
        return []
    filas = np.zeros(t.shape[0], dtype=bool)
    for c in cs:
        filas[c.y0:c.y1] = True
    tramos: list[list[int]] = []
    blancas = 0
    for y, hay in enumerate(filas):
        if hay:
            if tramos and blancas < 2:
                tramos[-1][1] = y + 1
            else:
                tramos.append([y, y + 1])
            blancas = 0
        else:
            blancas += 1
    out = []
    for a, b in tramos:
        dentro = [c for c in cs if c.y0 >= a and c.y1 <= b]
        out.append(Caja(x0 + min(c.x0 for c in dentro), y0 + a,
                        x0 + max(c.x1 for c in dentro), y0 + b))
    return out


def simbolo(gris, caja: Caja, lista_blanca: str, *, margen: int = 4,
            cancelacion: Cancelacion | None = None) -> tuple[str, float]:
    """Un solo signo, recortado con ``margen`` píxeles alrededor y leído con el modo de
    «un carácter» de Tesseract (psm 10). Si ese modo no da nada, el de una palabra (8)."""
    _cv2, np = _cv()
    alto_img, ancho_img = gris.shape[:2]
    rec = gris[max(0, caja.y0 - margen):min(alto_img, caja.y1 + margen),
               max(0, caja.x0 - margen):min(ancho_img, caja.x1 + margen)]
    if rec.size == 0:
        return "", 0.0
    if caja.alto < 20:
        # un signo muy pequeño (un subíndice de 8 px) se amplía antes: Tesseract no lee
        # caracteres de menos de unos 20 px (medido: «X₁X₂» de Toronto ECE 241)
        cv2_, _np = _cv()
        f = -(-32 // max(1, caja.alto))
        rec = cv2_.resize(rec, None, fx=f, fy=f, interpolation=cv2_.INTER_CUBIC)
    rec = np.pad(rec, 20, constant_values=255)
    for psm in (10, 8):
        ps = [p for p in palabras(rec, psm=psm, lista_blanca=lista_blanca,
                                  cancelacion=cancelacion) if p.texto.strip()]
        if ps:
            return "".join(p.texto for p in ps), min(p.confianza for p in ps)
    return "", 0.0


def es_mas(gris, caja: Caja) -> bool:
    """¿Es un «+» por su forma? Un solo trazo en cruz: caja casi cuadrada, una fila del
    centro y una columna del centro con tinta en al menos el 80 % de su largo, y poca
    tinta en total (las letras cursivas que el OCR confunde con «+» no son así)."""
    _cv2, _np = _cv()
    rec = tinta(gris)[caja.y0:caja.y1, caja.x0:caja.x1]
    h, w = rec.shape[:2]
    if h < 5 or w < 5 or 4 * w < 3 * h or 4 * h < 3 * w:
        return False
    if len(componentes(rec, area_min=2)) != 1:
        return False
    filas = [int(rec[y].sum()) for y in range(h // 3, h - h // 3 + 1)]
    cols = [int(rec[:, x].sum()) for x in range(w // 3, w - w // 3 + 1)]
    if not filas or not cols or 5 * max(filas) < 4 * w or 5 * max(cols) < 4 * h:
        return False
    return 20 * int(rec.sum()) <= 9 * w * h


def es_xor(gris, caja: Caja) -> bool:
    """¿Es un «⊕» por su forma? Un círculo con una cruz dentro: caja casi cuadrada, un solo
    trazo, una fila y una columna del centro con tinta de lado a lado, y **cuatro huecos**
    cerrados (los cuadrantes). El OCR lo lee «O», «@», «e», «G»… (medido: UCSD CSE 140); un
    «+» no tiene huecos, una «O» tiene uno y un «8» o una «B», dos."""
    cv2, np = _cv()
    rec = tinta(gris)[caja.y0:caja.y1, caja.x0:caja.x1]
    h, w = rec.shape[:2]
    if h < 7 or w < 7 or 4 * w < 3 * h or 4 * h < 3 * w:
        return False
    if len(componentes(rec, area_min=2)) != 1:
        return False
    filas = [int(rec[y].sum()) for y in range(h // 3, h - h // 3 + 1)]
    cols = [int(rec[:, x].sum()) for x in range(w // 3, w - w // 3 + 1)]
    if not filas or not cols or 10 * max(filas) < 9 * w or 10 * max(cols) < 9 * h:
        return False
    fondo = np.pad((rec == 0).astype(np.uint8), 1, constant_values=1)
    n, lab = cv2.connectedComponents(fondo, connectivity=4)
    fuera = lab[0, 0]
    huecos = [k for k in range(1, n) if k != fuera and int((lab == k).sum()) >= 2]
    return len(huecos) == 4


def _tramos_de_fila(fila) -> list[tuple[int, int]]:
    """Tramos ``(inicio, fin)`` (fin exclusivo) de tinta seguida en una fila."""
    out, ini = [], None
    for x, v in enumerate(fila):
        if v and ini is None:
            ini = x
        elif not v and ini is not None:
            out.append((ini, x))
            ini = None
    if ini is not None:
        out.append((ini, len(fila)))
    return out


def signo_logico(gris, caja: Caja) -> str | None:
    """«∨», «∧» o «¬» por su forma, o ``None``. El OCR los lee «V», «A», «→», «-»… (medido:
    Bristol COMSM1302). Un solo trazo sin huecos (una «A» tiene uno).

    - «∨»/«∧»: caja casi cuadrada; arriba (abajo en «∧») dos tramos estrechos pegados a los
      lados, abajo (arriba) uno en el centro, ninguna fila con más de dos tramos y simétrico:
      el centro de cada fila de dos tramos cae en el centro de la caja (una «V» cursiva va
      inclinada y lleva remates).
    - «¬»: más ancho que alto, una fila de la mitad de arriba con tinta en casi todo el ancho
      y, debajo, tinta solo junto al lado derecho, al menos un tercio del alto (un «-» no
      tiene ese gancho)."""
    cv2, np = _cv()
    rec = tinta(gris)[caja.y0:caja.y1, caja.x0:caja.x1]
    h, w = rec.shape[:2]
    if h < 5 or w < 5 or len(componentes(rec, area_min=2)) != 1:
        return None
    fondo = np.pad((rec == 0).astype(np.uint8), 1, constant_values=1)
    n, lab = cv2.connectedComponents(fondo, connectivity=4)
    if any(k != lab[0, 0] and int((lab == k).sum()) >= 2 for k in range(1, n)):
        return None                       # con un hueco
    filas = [_tramos_de_fila(rec[y]) for y in range(h)]
    if 2 * w >= 3 * h:
        # «¬»: barra arriba y gancho a la derecha
        if not any(10 * (b - a) >= 8 * w for y in range(h // 2 + 1) for a, b in filas[y]):
            return None
        # la barra acaba en la última fila con tinta en la parte izquierda
        fin = max(y for y in range(h) if any(10 * a < 6 * w for a, _b in filas[y]))
        debajo = [y for y in range(fin + 1, h) if filas[y]]
        if fin > h // 2 or 3 * len(debajo) < h:
            return None
        return "¬"
    if h < 7 or 10 * w < 6 * h or 10 * w > 14 * h or any(len(f) > 2 for f in filas):
        return None
    # las franjas de arriba y de abajo, sin la fila del borde (la punta de un trazo asoma)
    franja = max(1, h // 8)
    arriba, abajo = filas[1:1 + franja], filas[h - 1 - franja:h - 1]

    def v_abierta(anchas, estrecha) -> bool:
        if not all(len(f) == 2 for f in anchas) or not all(len(f) == 1 for f in estrecha):
            return False
        if any(5 * f[0][0] > w or 5 * (w - f[1][1]) > w or 3 * (f[0][1] - f[0][0]) > w
               or 3 * (f[1][1] - f[1][0]) > w for f in anchas):
            return False
        return all(abs(f[0][0] + f[0][1] - w) * 3 <= w for f in estrecha)

    if v_abierta(arriba, abajo):
        signo = "∨"
    elif v_abierta(abajo, arriba):
        signo = "∧"
    else:
        return None
    dobles = [f for f in filas if len(f) == 2]
    if any(abs(f[0][0] + f[1][1] - w) * 4 > w for f in dobles):
        return None                       # inclinada: una letra cursiva
    return signo


def tramos(rejilla: list[list[Caja | None]]) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """(columnas, filas): el tramo ``(inicio, fin)`` de cada columna y fila de la rejilla."""
    cols = []
    for k in range(len(rejilla[0])):
        cs = [f[k] for f in rejilla if f[k] is not None]
        cols.append((min(c.x0 for c in cs), max(c.x1 for c in cs)))
    fils = []
    for f in rejilla:
        cs = [c for c in f if c is not None]
        fils.append((min(c.y0 for c in cs), max(c.y1 for c in cs)))
    return cols, fils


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


_LETRAS_Y_CIFRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"


def filas_de_texto(gris, *, lista_blanca_cuerpo: str | None = None,
                   cancelacion: Cancelacion | None = None) -> list[list[Ficha]]:
    """Una tabla escrita como texto (sin rejilla): fichas por fila, en orden.

    Las franjas mucho más bajas que el texto (``====``, ``----``) se descartan; el OCR va
    fila a fila (la primera, sin lista blanca; las demás con ``lista_blanca_cuerpo``)."""
    cv2, np = _cv()
    img, f = escalar_para_ocr(gris)
    tin = tinta(img)
    # fuera las rayas largas: la vertical que separa entradas de salidas y la horizontal
    # bajo la cabecera (con ellas no hay huecos entre filas; medido: ECE 2020 de Georgia
    # Tech, «A B C | Out» con una raya de arriba abajo)
    alto_img, ancho_img = tin.shape[:2]
    vert = cv2.morphologyEx(tin, cv2.MORPH_OPEN, np.ones((max(15, alto_img // 3), 1), np.uint8))
    hori = cv2.morphologyEx(tin, cv2.MORPH_OPEN, np.ones((1, max(15, ancho_img // 3)), np.uint8))
    tin = (tin & ~((vert | hori) > 0)).astype(np.uint8)
    franjas = _franjas(tin.sum(axis=1), 2)
    if not franjas:
        return []
    alto = sorted(b - a for a, b in franjas)[len(franjas) // 2]
    franjas = [(a, b) for a, b in franjas if b - a >= 0.6 * alto]
    filas: list[list[Ficha]] = []
    for n, (a, b) in enumerate(franjas):
        if cancelacion is not None:
            cancelacion.comprobar()
            cancelacion.parte(n, len(franjas))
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
        # fuera los restos de una raya vertical (uno o dos píxeles de ancho)
        simb = [c for c in simb if c.ancho > max(2, 0.08 * (b - a))]
        # y el trozo que queda de una raya vertical gris cortada (medido: tablas de verdad de
        # Logisim en KTH IE1204, el trozo de la cabecera leído «i» o tomado por el símbolo más
        # alto, que hacía pasar los nombres por subíndices): mucho más alto que ancho y que
        # los demás símbolos de la fila
        # (una «|» escrita como signo, medido en MIT 6.004, va a la altura de las letras; el
        # trozo de raya empieza muy por encima de ellas)
        if len(simb) > 2:
            med = sorted(c.alto for c in simb)[len(simb) // 2]
            arriba = sorted(c.y0 for c in simb)[len(simb) // 2]
            simb = [c for c in simb if not (6 * c.ancho < c.alto and 5 * c.alto > 6 * med
                                             and 10 * (arriba - c.y0) > 3 * med)]
        if n == 0 and simb:
            # el subíndice de un nombre de la cabecera («F(A,B,C)» con «(A,B,C)» pequeño y
            # abajo): no es parte del nombre de la columna
            grande = max(c.alto for c in simb)
            base_ = sorted(c.y1 for c in simb if 5 * c.alto >= 4 * grande)
            base_y = base_[len(base_) // 2]
            simb = [c for c in simb if not (20 * c.alto < 17 * grande
                                             and 10 * (c.y1 - base_y) > grande)]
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
                    if not uno:
                        uno = glifos(rec, psm=8,
                                     lista_blanca=_LETRAS_Y_CIFRAS if lista is None else lista,
                                     cancelacion=cancelacion)
                    if len(uno) > 1 and len({x.texto.upper() for x in uno}) == 1:
                        uno = uno[:1]       # «C» y «c» para la misma letra: es una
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
    "MAX_INCLINACION",
    "Caja",
    "Cancelacion",
    "Cancelado",
    "Ficha",
    "GlifoOCR",
    "PalabraOCR",
    "VisionNoDisponible",
    "a_png",
    "agujeros",
    "alto_de_texto",
    "borrar",
    "cargar",
    "celdas",
    "componentes",
    "disponibilidad",
    "enderezar",
    "escalar_para_ocr",
    "esquina",
    "esquinas_papel",
    "exigir",
    "filas_de_texto",
    "glifos",
    "igualar_fondo",
    "inclinacion",
    "limpiar_borde",
    "palabras",
    "recortar",
    "releer_celda",
    "rotar",
    "rotulos",
    "sin_inclinacion",
    "tesseract",
    "texto_de_celdas",
    "tinta",
    "tramos",
]
