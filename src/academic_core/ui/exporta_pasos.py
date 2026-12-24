# SPDX-License-Identifier: MIT
"""Ola 51 (§6.12): exportar el paso a paso como serie de SVG, PDF o GIF animado.

§6.12 pide la exportación **«serie de pasos»** (un SVG por paso, o un PDF
multipágina con la lista de ecuaciones) y, como opcional, el **GIF/MP4 de la
animación**. Se hacen los cuatro. El MP4 necesita el programa ``ffmpeg`` en el
``PATH`` (no es dependencia del proyecto): si no está, la exportación falla con
un mensaje claro y no escribe nada.

Cada fotograma se dibuja con el **mismo** lienzo que la vista paso a paso: un
``TransformPage`` oculto, con las capas y la velocidad de la página del
usuario, recorre los pasos con ``go(i)``. Así el fichero muestra lo mismo que
la pantalla y la página del usuario no se mueve. El movimiento reducido está
activo: un fotograma es el **estado** del paso, sin el fundido intermedio.

- **SVG**: ``base_00.svg``, ``base_01.svg``… con el título del paso y su
  descripción en los metadatos.
- **PDF**: una página por paso, con el título, la descripción, la regla y
  los datos del paso («la lista de ecuaciones» que el modo entrega), y el
  dibujo debajo.
- **GIF**: un fotograma por paso; cada uno dura lo que dura ese paso en la
  reproducción automática (``duracion_ms`` dividido por la velocidad),
  redondeado a centésimas, que es lo que admite el formato.
- **MP4** (ola 53): H.264, ``yuv420p`` (lo que reproducen los navegadores y los
  móviles), a ``FPS_MP4`` fotogramas por segundo; cada paso se repite los
  fotogramas que cubren su duración (mínimo uno), así que la duración queda
  redondeada a ``1000/FPS_MP4`` ms. ``sin_perdida=True`` usa ``libx264rgb`` con
  ``-qp 0`` (sin pérdida, RGB): sirve para comprobar los píxeles, pero muchos
  reproductores no lo abren.

Escritura (CI-15, reauditoría de la fila 2.7, 2026-11-23): todo se **genera en memoria** y
después se escribe con ``escribe_fichero``. Esa función es atómica, no escribe a través de un
enlace simbólico ni sobre una carpeta y no pisa un fichero sin ``sobrescribir=True``. Un fallo
a mitad del dibujo no toca nada. Antes, el PDF anterior quedaba sustituido por uno a medias, la
serie SVG quedaba mezclada (unos pasos nuevos y otros viejos) y SVG, PDF y GIF escribían a través
de un enlace simbólico. La serie SVG no se escribe en ``ruta`` sino en ``x_00.svg``… El diálogo
de guardar solo confirma ``x.svg``, así que si ya existe alguno de la serie se lanza
``FileExistsError`` hasta que se confirme con ``sobrescribir=True``. Límite: si falla la
**escritura** (disco lleno) a mitad de la serie, los ficheros ya escritos se quedan; cada uno
está entero. Los ``x_NN.svg`` de una exportación anterior más larga no se borran.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

FORMATOS = (".svg", ".pdf", ".gif", ".mp4")
ANCHO, ALTO = 960, 600
FPS_MP4 = 25
DURACION_MINIMA_MS = 60


def _pagina(pasos, capas: dict | None, ancho: int, alto: int, saltos: bool = False):
    from academic_core.ui.schematic import SchematicView, TransformPage
    page = TransformPage()
    page.reduced_motion = True
    # un lienzo propio, hijo de la página pero fuera de su layout: el layout de
    # la página no lo redimensiona y el fichero sale con el tamaño pedido
    lienzo = SchematicView(page)
    lienzo.read_only = True
    lienzo.resize(ancho, alto)
    page.canvas = lienzo
    page._refresca_bloques = lambda: None      # la vista de bloques no se exporta
    for k, v in (capas or {}).items():
        if k in page.layers:
            page.layers[k].setChecked(bool(v))
    page.chk_saltos.setChecked(bool(saltos))
    page._apply_layers()
    page.set_pasos(pasos)
    page.go(0)
    page.canvas.fit()
    return page


def nombres_svg(ruta: str | Path, n: int) -> list[Path]:
    """``x.svg`` → ``x_00.svg``, ``x_01.svg``… (dos cifras, o más si hacen falta)."""
    ruta = Path(ruta)
    cifras = max(2, len(str(max(0, n - 1))))
    return [ruta.with_name(f"{ruta.stem}_{i:0{cifras}d}.svg") for i in range(n)]


def texto_del_paso(paso) -> list[str]:
    """Las líneas de texto de la página del PDF para un paso."""
    lineas = [f"{paso.indice}. {paso.titulo}"]
    if paso.descripcion and paso.descripcion != paso.titulo:
        lineas.append(paso.descripcion)
    if paso.regla:
        lineas.append(f"Regla: {paso.regla}")
    for k, v in (paso.datos or {}).items():
        lineas.append(f"{k} = {v}")
    for h in (paso.capas or {}).get("hipotesis") or ():
        lineas.append(str(h))
    return lineas


def exporta_pasos(pasos, ruta: str | Path, *, capas: dict | None = None,
                  velocidad: float = 1.0, ancho: int = ANCHO, alto: int = ALTO,
                  sin_perdida: bool = False, saltos: bool = False,
                  sobrescribir: bool = False) -> list[Path]:
    """Escribe la serie de pasos según la extensión de ``ruta``; devuelve los ficheros.

    ``FileExistsError`` si alguno de los ficheros de destino ya existe y no se ha
    confirmado ``sobrescribir``; no escribe nada en ese caso.
    """
    pasos = tuple(pasos or ())
    if not pasos:
        raise ValueError("no hay pasos que exportar: transforma primero")
    ext = Path(ruta).suffix.lower()
    if ext not in FORMATOS:
        raise ValueError(f"formato {ext or '(sin extensión)'} no admitido: usa .svg, .pdf, .gif o .mp4")
    if velocidad <= 0:
        raise ValueError("la velocidad es positiva")
    if ext == ".mp4":
        if ancho % 2 or alto % 2:
            raise ValueError("el MP4 (yuv420p) necesita ancho y alto pares")
        if ffmpeg() is None:
            raise RuntimeError("el MP4 necesita el programa ffmpeg, que no está instalado "
                               "(o no está en el PATH); exporta en .gif o instala ffmpeg")
    destinos = nombres_svg(ruta, len(pasos)) if ext == ".svg" else [Path(ruta)]
    comprueba_destinos(destinos, sobrescribir)
    page = _pagina(pasos, capas, ancho, alto, saltos)
    try:
        if ext == ".mp4":
            return _mp4(page, pasos, ruta, velocidad, ancho, alto, sin_perdida)
        if ext == ".svg":
            datos = _svg(page, pasos, ancho, alto)
        elif ext == ".pdf":
            datos = [_pdf(page, pasos)]
        else:
            datos = [_gif(page, pasos, velocidad, ancho, alto)]
    finally:
        _borra(page)
    from academic_core.application.circuits_archivos import escribe_fichero
    for destino, contenido in zip(destinos, datos):
        escribe_fichero(destino, contenido, sobrescribir=True)   # ya comprobado arriba
    return destinos


def _borra(page) -> None:
    # borrado inmediato: ``deleteLater`` sin bucle de eventos no borra nada, y la
    # página quedaba suelta hasta el cierre de la aplicación, cuando Qt la
    # destruía con Python ya desmontado (violación de segmento al salir, 2/8
    # pasadas de las pruebas de la ola 51)
    import shiboken6
    if shiboken6.isValid(page):
        shiboken6.delete(page)


def fotogramas(pasos, *, ancho: int = ANCHO, alto: int = ALTO) -> list:
    """El dibujo de cada paso (``QImage``), el mismo que va a los ficheros."""
    page = _pagina(tuple(pasos), None, ancho, alto)
    try:
        salida = []
        for i in range(len(pasos)):
            page.go(i)
            salida.append(_imagen(page.canvas, ancho, alto))
        return salida
    finally:
        _borra(page)


def comprueba_destinos(destinos: list[Path], sobrescribir: bool) -> None:
    """Antes de dibujar: carpeta existente, sin enlaces ni carpetas, y nada que pisar sin confirmar."""
    for d in destinos:
        if not d.parent.is_dir():
            raise FileNotFoundError("la carpeta de destino no existe")
        if d.is_symlink():
            raise OSError(f"no se escribe a través de un enlace simbólico: {d.name}")
        if d.is_dir():
            raise IsADirectoryError(f"el destino es una carpeta: {d.name}")
    existentes = [d for d in destinos if d.exists()]
    if existentes and not sobrescribir:
        if len(destinos) == 1:
            raise FileExistsError(f"ya existe {existentes[0].name}; confirma para sobrescribirlo")
        raise FileExistsError(
            f"ya existe{'n' if len(existentes) > 1 else ''} {len(existentes)} de los "
            f"{len(destinos)} ficheros de la serie ({existentes[0].name}…); "
            "confirma para sobrescribir")


def _en_memoria():
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    datos = QByteArray()
    buf = QBuffer(datos)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    return datos, buf


def _svg(page, pasos, ancho, alto) -> list[bytes]:
    from PySide6.QtCore import QRect, QSize
    from PySide6.QtSvg import QSvgGenerator
    salida = []
    for i in range(len(pasos)):
        page.go(i)
        datos, buf = _en_memoria()
        gen = QSvgGenerator()
        gen.setOutputDevice(buf)
        gen.setSize(QSize(ancho, alto))
        gen.setViewBox(QRect(0, 0, ancho, alto))
        gen.setTitle(f"{pasos[i].indice}. {pasos[i].titulo}")
        gen.setDescription(pasos[i].descripcion)
        page.canvas.render(gen)
        del gen                                   # cierra el SVG en el buffer
        buf.close()
        contenido = bytes(datos)
        if not contenido:
            raise OSError(f"no se pudo generar el SVG del paso {i}")
        salida.append(contenido)
    return salida


def _pdf(page, pasos) -> bytes:
    from PySide6.QtCore import QMarginsF, QPoint, QRectF, Qt
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
    datos, buf = _en_memoria()
    pdf = QPdfWriter(buf)
    pdf.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4),
                                  QPageLayout.Orientation.Landscape,
                                  QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter))
    pdf.setResolution(150)
    pdf.setTitle("Serie de pasos")
    p = QPainter()
    if not p.begin(pdf):
        raise OSError("no se pudo generar el PDF")
    try:
        area = QRectF(pdf.pageLayout().paintRectPixels(pdf.resolution()))
        area.moveTo(0, 0)
        fuente = QFont()
        fuente.setPointSizeF(10)
        p.setFont(fuente)
        for i, paso in enumerate(pasos):
            if i:
                pdf.newPage()
            page.go(i)
            texto = "\n".join(texto_del_paso(paso))
            caja = p.boundingRect(area, int(Qt.TextFlag.TextWordWrap), texto)
            p.drawText(area, int(Qt.TextFlag.TextWordWrap), texto)
            dibujo = QRectF(area.left(), caja.bottom() + 12, area.width(),
                            max(10.0, area.bottom() - caja.bottom() - 12))
            lienzo = page.canvas
            escala = min(dibujo.width() / lienzo.width(), dibujo.height() / lienzo.height())
            p.save()
            p.translate(dibujo.left(), dibujo.top())
            p.scale(escala, escala)
            lienzo.render(p, QPoint(0, 0))
            p.restore()
    finally:
        p.end()
    del pdf
    buf.close()
    contenido = bytes(datos)
    if not contenido.startswith(b"%PDF"):
        raise OSError("no se pudo generar el PDF")
    return contenido


def _imagen(lienzo, ancho: int, alto: int):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QImage, QPainter
    img = QImage(ancho, alto, QImage.Format.Format_RGB32)
    img.fill(QColor(255, 255, 255))
    p = QPainter(img)
    lienzo.render(p, QPoint(0, 0))
    p.end()
    return img


def fotograma_bytes(lienzo, ancho: int, alto: int) -> bytes:
    """El lienzo como ``rgb24`` crudo (3 bytes por píxel, filas sin relleno)."""
    img = _imagen(lienzo, ancho, alto)       # viva mientras se copian sus bytes
    datos = bytes(img.constBits())
    paso = ancho * 4
    salida = bytearray(ancho * alto * 3)
    img_paso = len(datos) // alto
    for y in range(alto):
        fila = datos[y * img_paso:y * img_paso + paso]
        o = y * ancho * 3
        salida[o:o + 3 * ancho:3] = fila[2::4]
        salida[o + 1:o + 3 * ancho:3] = fila[1::4]
        salida[o + 2:o + 3 * ancho:3] = fila[0::4]
    return bytes(salida)


def fotograma_rgb(lienzo, ancho: int, alto: int) -> list[tuple[int, int, int]]:
    """El lienzo dibujado en una imagen opaca, como lista de píxeles ``(r, g, b)``."""
    img = _imagen(lienzo, ancho, alto)
    datos = bytes(img.constBits())
    paso = img.bytesPerLine()
    pix: list = []
    for y in range(alto):
        fila = datos[y * paso:y * paso + 4 * ancho]
        pix.extend(zip(fila[2::4], fila[1::4], fila[0::4]))   # BGRA en memoria
    return pix


def _gif(page, pasos, velocidad, ancho, alto) -> bytes:
    from academic_core.ui import gif_anim
    fotos = []
    for i in range(len(pasos)):
        page.go(i)
        fotos.append(fotograma_rgb(page.canvas, ancho, alto))
    paleta, indices, _exacta = gif_anim.cuantiza(fotos)
    duraciones = duraciones_ms(pasos, velocidad)
    return gif_anim.codifica(ancho, alto, paleta, indices, duraciones)


def duraciones_ms(pasos, velocidad: float) -> list[int]:
    """Lo que dura cada paso en la reproducción automática (mínimo ``DURACION_MINIMA_MS``)."""
    return [max(DURACION_MINIMA_MS, int(p.duracion_ms / velocidad)) for p in pasos]


def repeticiones_mp4(duraciones: list[int], fps: int = FPS_MP4) -> list[int]:
    """Fotogramas de vídeo por paso: los que cubren la duración, redondeando, y al menos uno."""
    return [max(1, round(d * fps / 1000)) for d in duraciones]


def ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def _mp4(page, pasos, ruta, velocidad, ancho, alto, sin_perdida) -> list[Path]:
    def fotos():
        for i in range(len(pasos)):
            page.go(i)
            yield fotograma_bytes(page.canvas, ancho, alto)
    return [graba_mp4(fotos(), duraciones_ms(pasos, velocidad), ruta, ancho, alto, sin_perdida)]


def graba_mp4(fotos, duraciones: list[int], ruta, ancho: int, alto: int, sin_perdida: bool = False) -> Path:
    """Los fotogramas (``rgb24`` crudo, uno por paso) en un MP4; cada uno se repite lo que cubre su duración."""
    destino = Path(ruta)
    reps = repeticiones_mp4(duraciones)
    codec = (["-c:v", "libx264rgb", "-qp", "0", "-pix_fmt", "rgb24"] if sin_perdida else
             ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart"])
    orden = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ancho}x{alto}",
             "-r", str(FPS_MP4), "-i", "pipe:0", "-an", *codec, str(destino)]
    temporal = destino.with_name(destino.name + ".parcial.mp4")
    orden[-1] = str(temporal)
    proc = subprocess.Popen(orden, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    cortado = False
    try:
        try:
            for foto, n in zip(fotos, reps):
                for _ in range(n):
                    proc.stdin.write(foto)
            proc.stdin.close()
        except BrokenPipeError:
            cortado = True                    # ffmpeg terminó antes de leerlo todo
            try:
                proc.stdin.close()
            except BrokenPipeError:
                pass
        error = proc.stderr.read().decode("utf-8", "replace")
        codigo = proc.wait()
        if cortado and codigo == 0:
            codigo = -1                       # salió bien sin leer todos los fotogramas
    except BaseException:
        proc.kill()
        proc.wait()
        temporal.unlink(missing_ok=True)
        raise
    if codigo != 0 or not temporal.exists() or temporal.stat().st_size == 0:
        temporal.unlink(missing_ok=True)
        raise OSError(f"ffmpeg no pudo escribir {destino} (código {codigo}): {error.strip()[:500]}")
    try:
        temporal.replace(destino)
    except OSError:
        temporal.unlink(missing_ok=True)
        raise
    return destino


__all__ = ["FORMATOS", "FPS_MP4", "exporta_pasos", "graba_mp4", "fotogramas", "comprueba_destinos", "nombres_svg", "texto_del_paso",
           "fotograma_rgb", "fotograma_bytes", "duraciones_ms", "repeticiones_mp4", "ffmpeg"]
