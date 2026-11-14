# SPDX-License-Identifier: MIT
"""Ola 51 (§6.12): exportar el paso a paso como serie de SVG, PDF o GIF animado.

§6.12 pide la exportación **«serie de pasos»** (un SVG por paso, o un PDF
multipágina con la lista de ecuaciones) y, como opcional, el **GIF/MP4 de la
animación**. Aquí se hacen los tres primeros; el MP4 no (necesita un
codificador externo como ``ffmpeg``, que no es dependencia del proyecto).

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
"""

from __future__ import annotations

from pathlib import Path

FORMATOS = (".svg", ".pdf", ".gif")
ANCHO, ALTO = 960, 600


def _pagina(pasos, capas: dict | None, ancho: int, alto: int):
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
                  velocidad: float = 1.0, ancho: int = ANCHO, alto: int = ALTO) -> list[Path]:
    """Escribe la serie de pasos según la extensión de ``ruta``; devuelve los ficheros."""
    pasos = tuple(pasos or ())
    if not pasos:
        raise ValueError("no hay pasos que exportar: transforma primero")
    ext = Path(ruta).suffix.lower()
    if ext not in FORMATOS:
        raise ValueError(f"formato {ext or '(sin extensión)'} no admitido: usa .svg, .pdf o .gif")
    if velocidad <= 0:
        raise ValueError("la velocidad es positiva")
    page = _pagina(pasos, capas, ancho, alto)
    try:
        if ext == ".svg":
            return _svg(page, pasos, ruta, ancho, alto)
        if ext == ".pdf":
            return _pdf(page, pasos, ruta)
        return _gif(page, pasos, ruta, velocidad, ancho, alto)
    finally:
        # borrado inmediato: ``deleteLater`` sin bucle de eventos no borra nada, y la
        # página quedaba suelta hasta el cierre de la aplicación, cuando Qt la
        # destruía con Python ya desmontado (violación de segmento al salir, 2/8
        # pasadas de las pruebas de la ola 51)
        import shiboken6
        if shiboken6.isValid(page):
            shiboken6.delete(page)


def _svg(page, pasos, ruta, ancho, alto) -> list[Path]:
    from PySide6.QtCore import QRect, QSize
    from PySide6.QtSvg import QSvgGenerator
    salida = nombres_svg(ruta, len(pasos))
    for i, destino in enumerate(salida):
        page.go(i)
        gen = QSvgGenerator()
        gen.setFileName(str(destino))
        gen.setSize(QSize(ancho, alto))
        gen.setViewBox(QRect(0, 0, ancho, alto))
        gen.setTitle(f"{pasos[i].indice}. {pasos[i].titulo}")
        gen.setDescription(pasos[i].descripcion)
        page.canvas.render(gen)
        if not destino.exists():
            raise OSError(f"no se pudo escribir {destino}")
    return salida


def _pdf(page, pasos, ruta) -> list[Path]:
    from PySide6.QtCore import QMarginsF, QPoint, QRectF, Qt
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
    destino = Path(ruta)
    pdf = QPdfWriter(str(destino))
    pdf.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4),
                                  QPageLayout.Orientation.Landscape,
                                  QMarginsF(12, 12, 12, 12), QPageLayout.Unit.Millimeter))
    pdf.setResolution(150)
    pdf.setTitle("Serie de pasos")
    p = QPainter()
    if not p.begin(pdf):
        raise OSError(f"no se pudo escribir {destino}")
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
    return [destino]


def fotograma_rgb(lienzo, ancho: int, alto: int) -> list[tuple[int, int, int]]:
    """El lienzo dibujado en una imagen opaca, como lista de píxeles ``(r, g, b)``."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QColor, QImage, QPainter
    img = QImage(ancho, alto, QImage.Format.Format_RGB32)
    img.fill(QColor(255, 255, 255))
    p = QPainter(img)
    lienzo.render(p, QPoint(0, 0))
    p.end()
    datos = bytes(img.constBits())
    paso = img.bytesPerLine()
    pix: list = []
    for y in range(alto):
        fila = datos[y * paso:y * paso + 4 * ancho]
        pix.extend(zip(fila[2::4], fila[1::4], fila[0::4]))   # BGRA en memoria
    return pix


def _gif(page, pasos, ruta, velocidad, ancho, alto) -> list[Path]:
    from academic_core.ui import gif_anim
    fotos = []
    for i in range(len(pasos)):
        page.go(i)
        fotos.append(fotograma_rgb(page.canvas, ancho, alto))
    paleta, indices, _exacta = gif_anim.cuantiza(fotos)
    duraciones = [max(60, int(p.duracion_ms / velocidad)) for p in pasos]
    destino = Path(ruta)
    destino.write_bytes(gif_anim.codifica(ancho, alto, paleta, indices, duraciones))
    return [destino]


__all__ = ["FORMATOS", "exporta_pasos", "nombres_svg", "texto_del_paso", "fotograma_rgb"]
