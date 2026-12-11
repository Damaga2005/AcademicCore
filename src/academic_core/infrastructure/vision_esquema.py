# SPDX-License-Identifier: MIT
"""DL-11 corte 5: geometría de un esquema dibujado (genérica, sin saber de puertas).

Devuelve lo que hay en la imagen, sin interpretarlo:

- **marcos**: rectángulos cerrados (cajas de símbolos IEC, terminales con nombre), con el
  texto que lee el OCR dentro y la forma de cada símbolo (caja y agujeros);
- **segmentos** horizontales y verticales (cables);
- **puntos** rellenos (uniones y pines);
- **anillos**: círculos pequeños (la burbuja de negación), huecos o con un punto dentro.

La interpretación (qué puerta es, qué se conecta con qué) está en
``domain/digital/lectura_esquema.py``. Todo local (OpenCV y Tesseract).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.infrastructure import vision as V


@dataclass(frozen=True)
class Simbolo:
    caja: V.Caja
    agujeros: int


@dataclass(frozen=True)
class Marco:
    caja: V.Caja                 # borde exterior del rectángulo
    texto: str                   # lo que lee el OCR dentro (sin lo que toca el borde)
    confianza: float
    simbolos: tuple[Simbolo, ...]


@dataclass(frozen=True)
class Segmento:
    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def horizontal(self) -> bool:
        return self.y0 == self.y1


@dataclass(frozen=True)
class Dibujo:
    ancho: int
    alto: int
    grosor: int                  # grosor típico del trazo
    marcos: tuple[Marco, ...]
    segmentos: tuple[Segmento, ...]
    puntos: tuple[tuple[int, int, int], ...]     # (x, y, radio)
    anillos: tuple[tuple[int, int, int], ...]    # (x, y, radio)


def _grosor(b) -> int:
    """Grosor típico: la moda de las rachas de tinta en vertical y horizontal."""
    _cv2, np = V._cv()
    cuenta: dict[int, int] = {}
    for m in (b, b.T):
        d = np.diff(np.pad(m, ((0, 0), (1, 1))).astype(np.int8), axis=1)
        for fila in range(0, m.shape[0], 3):
            ini = np.flatnonzero(d[fila] == 1)
            fin = np.flatnonzero(d[fila] == -1)
            for a, z in zip(ini, fin):
                if 1 <= z - a <= 12:
                    cuenta[int(z - a)] = cuenta.get(int(z - a), 0) + 1
    return max(cuenta, key=cuenta.get) if cuenta else 2


def _marcos(b, g: int):
    cv2, _np = V._cv()
    cont, jer = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    if jer is None:
        return out
    for c, h in zip(cont, jer[0]):
        if h[3] < 0:
            continue                      # solo huecos: el interior de un rectángulo
        x, y, w, hh = cv2.boundingRect(c)
        if w < 6 * g or hh < 6 * g:
            continue
        if cv2.contourArea(c) < 0.92 * w * hh:
            continue                      # no es un rectángulo
        out.append(V.Caja(x, y, x + w, y + hh))
    # quita los huecos que son el espacio entre cables (sin borde propio: lado con tinta
    # discontinua) — un marco tiene los cuatro lados enteros de tinta
    buenos = []
    for c in out:
        lados = (b[c.y0 - 1, c.x0:c.x1], b[c.y1, c.x0:c.x1], b[c.y0:c.y1, c.x0 - 1], b[c.y0:c.y1, c.x1])
        if all(len(s) and s.mean() > 0.8 for s in lados):
            buenos.append(c)
    return buenos


def _limpio(gris, caja: V.Caja, g: int):
    """El interior del marco sin lo que toca su borde (pines, burbujas)."""
    cv2, np = V._cv()
    rec = gris[caja.y0 + g:caja.y1 - g, caja.x0 + g:caja.x1 - g]
    b = (rec < 128).astype(np.uint8)
    n, lab, st, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    limpio = np.full_like(rec, 255)
    simbolos = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if x == 0 or y == 0 or x + w >= rec.shape[1] or y + h >= rec.shape[0] or a < 3:
            continue
        limpio[lab == k] = 0
        caja_k = V.Caja(int(x), int(y), int(x + w), int(y + h))
        simbolos.append(Simbolo(caja_k, V.agujeros((lab[y:y + h, x:x + w] == k).astype(np.uint8))))
    simbolos.sort(key=lambda s: s.caja.x0)
    return limpio, tuple(simbolos)


_LIMPIA = re.compile(r"[^0-9A-Za-z_&=>≥]")


def _grupos(simbolos) -> int:
    """Cuántos glifos hay, contando como uno los trazos que se solapan en x (el punto y el
    palo de una «i», el ángulo y la raya de un «≥»)."""
    n, fin = 0, -1
    for sm in sorted(simbolos, key=lambda sm: sm.caja.x0):
        if sm.caja.x0 > fin:
            n += 1
        fin = max(fin, sm.caja.x1)
    return n


def _texto(limpio, simbolos, cancelacion) -> tuple[str, float]:
    """Texto del interior y confianza. Si el OCR da **más o menos caracteres que glifos**
    hay (medido: «C» leído «Cc»), se relee ampliado y, con un solo glifo, como un carácter;
    si sigue sin cuadrar, la confianza es 0 (el nombre queda dudoso)."""
    cv2, _np = V._cv()
    if (limpio < 128).sum() == 0:
        return "", 0.0
    borde = cv2.copyMakeBorder(limpio, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
    esc, _f = V.escalar_para_ocr(borde)
    # medido: «C» pequeña leída «Cc» a la escala normal y «C» ampliada ×3
    grande = cv2.resize(borde, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    n = _grupos(simbolos)
    texto, conf = "", 0.0
    intentos = [(esc, 7), (grande, 7)] + ([(esc, 10), (grande, 10)] if n == 1 else [])
    for img, psm in intentos:
        ps = V.palabras(img, psm=psm, cancelacion=cancelacion)
        texto = _LIMPIA.sub("", "".join(p.texto for p in ps))
        conf = min((p.confianza for p in ps), default=0.0)
        if len(texto) == n:
            return texto, conf
    return texto, 0.0


def _segmentos(b, g: int, largo: int) -> list[Segmento]:
    """Tramos horizontales y verticales. El grosor de un tramo es la **mediana** de su
    grosor a lo largo (no el de su caja): un punto de unión que lo cruza lo engorda solo en
    unos píxeles (medido a escala 3, donde el punto mide más de 3 trazos). Un componente
    cuyo grosor mediano pasa de 2 trazos (un punto suelto, una letra) no es un cable."""
    cv2, np = V._cv()
    out = []
    for horizontal in (True, False):
        k = cv2.getStructuringElement(cv2.MORPH_RECT, (largo, 1) if horizontal else (1, largo))
        m = cv2.morphologyEx(b, cv2.MORPH_OPEN, k)
        _n, lab, st, _c = cv2.connectedComponentsWithStats(m, connectivity=4)
        for i, (x, y, w, h, _a) in enumerate(st[1:], 1):
            sub = lab[y:y + h, x:x + w] == i
            if not horizontal:
                sub = sub.T
            gruesos = sub.sum(axis=0)
            if float(np.median(gruesos)) > 2 * g:
                continue
            filas = np.arange(sub.shape[0])[:, None]
            centros = (sub * filas).sum(axis=0) / np.maximum(gruesos, 1)
            c = round(float(np.median(centros[gruesos > 0])))
            if horizontal:
                out.append(Segmento(int(x), int(y) + c, int(x + w - 1), int(y) + c))
            else:
                out.append(Segmento(int(x) + c, int(y), int(x) + c, int(y + h - 1)))
    return out


def _puntos(b, g: int) -> list[tuple[int, int, int]]:
    cv2, _np = V._cv()
    d = 2 * g + 1
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))
    m = cv2.erode(b, k)
    _n, _lab, st, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    out = []
    for (x, y, w, h, _a), (cx, cy) in zip(st[1:], cen[1:]):
        if w <= 4 * g and h <= 4 * g:
            out.append((round(cx), round(cy), int(max(w, h) // 2 + g)))
    # con trazo fino, el cruce de dos cables deja un resto tras la erosión que parece un
    # punto pequeño (medido a escala 1,75) y uniría dos redes: solo valen los puntos del
    # tamaño de los mayores (los de unión; los de los pines son menores y no hacen falta)
    grande = max((r for _x, _y, r in out), default=0)
    return [p for p in out if 4 * p[2] >= 3 * grande]


def _fraccion(b, cx: float, cy: float, r: float) -> float:
    n = max(16, int(2 * math.pi * r))
    hay = 0
    for i in range(n):
        x = round(cx + r * math.cos(2 * math.pi * i / n))
        y = round(cy + r * math.sin(2 * math.pi * i / n))
        if 0 <= y < b.shape[0] and 0 <= x < b.shape[1] and b[y, x]:
            hay += 1
    return hay / n


def _anillos(gris, b, g: int) -> list[tuple[int, int, int]]:
    cv2, _np = V._cv()
    suave = cv2.GaussianBlur(gris, (5, 5), 1)
    cs = cv2.HoughCircles(suave, cv2.HOUGH_GRADIENT, dp=1, minDist=3 * g, param1=100,
                          param2=12, minRadius=max(3, int(1.75 * g)), maxRadius=int(2.5 * g))
    out = []
    if cs is None:
        return out
    for cx, cy, r in cs[0]:
        mejor = None
        for dr in (-1, 0, 1):
            rr = r + dr * g / 2
            if _fraccion(b, cx, cy, rr) >= 0.85:
                mejor = rr
                break
        if mejor is None or mejor > 2.5 * g + 1:
            continue
        fuera = _fraccion(b, cx, cy, mejor + 1.5 * g)
        # un anillo es hueco entre el borde y el centro (donde puede haber un punto más
        # pequeño): un punto relleno del tamaño del anillo no lo es (medido a escala 2,5–3)
        hueco = _fraccion(b, cx, cy, 0.75 * mejor)
        if fuera <= 0.4 and hueco <= 0.5:
            out.append((round(cx), round(cy), round(mejor)))
    return out


def _alcance(b, cx: int, cy: int, sx: int, lmax: int) -> int:
    """Hasta dónde llega la tinta desde ``(cx, cy)`` por las dos diagonales del lado ``sx``
    (+1 derecha, −1 izquierda): las diagonales esquivan el borde del marco (vertical) y el
    cable (horizontal), así que miden el punto o la burbuja que hay en el pin."""
    lejos = 0
    for sy in (-1, 1):
        for d in range(1, lmax + 1):
            x, y = cx + sx * d, cy + sy * d
            if 0 <= y < b.shape[0] and 0 <= x < b.shape[1] and b[y, x]:
                lejos = max(lejos, d)
    return lejos


def _burbujas_por_tamano(b, g: int, marcos) -> list[tuple[int, int, int]]:
    """Burbujas de salida que se ven como un punto relleno (trazo fino: el hueco del anillo
    se cierra) o que la transformada de Hough no encuentra. En cada pin de salida (un cable
    horizontal que sale del lado derecho de un marco) se mide hasta dónde llega la tinta por
    las diagonales: medido en los PNG de esta app, una burbuja llega casi el doble que el
    punto de un pin. La referencia es el pin que menos llega (los terminales de entrada
    nunca llevan burbuja)."""
    pines = []                                    # (x del borde, y)
    for m in marcos:
        borde = m.caja.x1 - g // 2
        # lo que asoma justo a la derecha del borde: el punto del pin, la burbuja o el
        # cable (aunque la salida no vaya a ninguna parte, el pin se dibuja)
        x = borde + g // 2 + 2
        if x >= b.shape[1]:
            continue
        y, fin = m.caja.y0 + g, m.caja.y1 - g
        while y < fin:
            if b[y, x]:
                y1 = y
                while y1 < fin and b[y1, x]:
                    y1 += 1
                pines.append((borde, (y + y1 - 1) // 2))
                y = y1
            y += 1
    alc = [(_alcance(b, x, y, 1, 6 * g), x, y) for x, y in set(pines)]
    if len(alc) < 2:
        return []
    ref = max(1, min(e for e, _x, _y in alc))
    out: list[tuple[int, int, int]] = []
    # la columna cruza una burbuja por arriba, por el centro y por abajo: una sola por zona
    for e, x, y in sorted(alc, reverse=True):
        r = round(e * 1.41)
        if 10 * e >= 16 * ref and not any(ox == x and abs(oy - y) <= orr + g for ox, oy, orr in out):
            out.append((x, y, r))
    return out


def dibujo(gris, *, cancelacion: V.Cancelacion | None = None) -> Dibujo:
    """Geometría del esquema: marcos con su texto, segmentos, puntos y anillos."""
    cv2, np = V._cv()
    b = (gris < 128).astype(np.uint8)
    g = _grosor(b)
    marcos_c = _marcos(b, g)
    marcos = []
    sin_marcos = b.copy()
    for c in marcos_c:
        if cancelacion is not None:
            cancelacion.comprobar()
        limpio, simbolos = _limpio(gris, c, g)
        texto, conf = _texto(limpio, simbolos, cancelacion)
        marcos.append(Marco(V.Caja(c.x0 - g, c.y0 - g, c.x1 + g, c.y1 + g), texto, conf, simbolos))
        # fuera el marco y su interior (los cables llegan hasta el borde)
        sin_marcos[c.y0 - g:c.y1 + g, c.x0 - g:c.x1 + g] = 0
    anillos = [a for a in _anillos(gris, b, g)
               if not any(m.caja.x0 + 2 * g < a[0] < m.caja.x1 - 2 * g
                          and m.caja.y0 + 2 * g < a[1] < m.caja.y1 - 2 * g for m in marcos)]
    puntos = _puntos(b, g)
    anillos += [a for a in _burbujas_por_tamano(b, g, marcos)
                if not any(abs(a[0] - o[0]) <= 2 * g and abs(a[1] - o[1]) <= o[2] + a[2] for o in anillos)]
    for x, y, r in anillos:
        cv2.circle(sin_marcos, (x, y), r + g, 0, -1)
    segs = _segmentos(sin_marcos, g, largo=max(2 * g + 2, 6))
    return Dibujo(int(gris.shape[1]), int(gris.shape[0]), int(g), tuple(marcos), tuple(segs),
                  tuple(puntos), tuple(anillos))
