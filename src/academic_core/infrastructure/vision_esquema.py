# SPDX-License-Identifier: MIT
"""DL-11 corte 5: geometría de un esquema dibujado (genérica, sin saber de puertas).

Devuelve lo que hay en la imagen, sin interpretarlo:

- **marcos**: rectángulos cerrados (cajas de símbolos IEC, terminales con nombre), con el
  texto que lee el OCR dentro y la forma de cada símbolo (caja y agujeros);
- **segmentos** horizontales y verticales (cables);
- **puntos** rellenos (uniones y pines);
- **anillos**: círculos pequeños (la burbuja de negación), huecos o con un punto dentro;
- **cuerpos** (corte 6): regiones cerradas y no rectangulares (las puertas de forma
  distintiva ANSI), con su **forma** medida en enteros (perfil de alturas por columnas, fondo
  cóncavo, arco detrás); qué región es un cuerpo lo decide quien llama (``es_cuerpo``), no
  este módulo;
- **rótulos** (corte 6): palabras sueltas fuera de los marcos (nombres sin recuadro), con
  el texto del OCR y si llevan una raya encima.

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


#: umbral de gris para buscar formas cerradas (cuerpos de puertas, letras)
UMBRAL_FORMAS = 200
#: columnas (en milésimas del ancho) donde se mide el perfil de una región cerrada
FRACCIONES = (30, 100, 200, 300, 400, 500, 600, 700, 800, 900, 970)


@dataclass(frozen=True)
class Forma:
    """Forma de una región cerrada, en enteros. ``perfil[i]``: altura rellena en la columna
    ``FRACCIONES[i]`` (milésimas del alto); ``centros[i]``: su centro (milésimas del alto,
    desde arriba); ``tramos``: trozos separados en la primera columna; ``fondo``: cuánto se
    mete el borde izquierdo a media altura respecto al más a la izquierda (milésimas del
    ancho; un fondo cóncavo da más de 0)."""
    ancho: int
    alto: int
    perfil: tuple[int, ...]
    centros: tuple[int, ...]
    tramos: int
    fondo: int


@dataclass(frozen=True)
class Cuerpo:
    caja: V.Caja                 # borde exterior (con el arco de detrás, si lo hay)
    forma: Forma
    arco: bool                   # hay un arco paralelo al fondo, detrás
    punta: tuple[int, int]       # el punto más a la derecha, a media altura
    salida_alta: int = 0         # alto de la tinta junto a la punta (px), sin la burbuja
    giro: str = ""               # "" (izq→der) o "abajo" (arriba→abajo)


@dataclass(frozen=True)
class Rotulo:
    caja: V.Caja
    texto: str
    confianza: float
    raya: bool                   # una raya encima (negación)


@dataclass(frozen=True)
class Dibujo:
    ancho: int
    alto: int
    grosor: int                  # grosor típico del trazo
    marcos: tuple[Marco, ...]
    segmentos: tuple[Segmento, ...]
    puntos: tuple[tuple[int, int, int], ...]     # (x, y, radio)
    anillos: tuple[tuple[int, int, int], ...]    # (x, y, radio)
    cuerpos: tuple[Cuerpo, ...] = ()
    rotulos: tuple[Rotulo, ...] = ()
    constantes: tuple[tuple[int, int, int, int, str, int, int], ...] = ()  # (caja, valor, punto de unión)
    foto: bool = False                  # foto de papel: cables mas juntos que el rebasa impreso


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
    out: list = []
    if jer is None:
        return out
    for c, h in zip(cont, jer[0]):
        if h[3] < 0:
            continue                      # solo huecos: el interior de un rectángulo
        x, y, w, hh = cv2.boundingRect(c)
        if w < 5 * g or hh < 5 * g:
            continue                      # (medido: terminales de 34 px con trazo de 6)
        area = cv2.contourArea(c)
        if area < 0.90 * w * hh:
            continue                      # no es un rectángulo
        out.append(V.Caja(x, y, x + w, y + hh))
    # quita los huecos que son el espacio entre cables (sin borde propio: lado con tinta
    # discontinua) — un marco tiene los cuatro lados enteros de tinta
    buenos = []
    for c in out:
        lados = (b[c.y0 - 1, c.x0:c.x1], b[c.y1, c.x0:c.x1], b[c.y0:c.y1, c.x0 - 1], b[c.y0:c.y1, c.x1])
        if not all(len(s) and s.mean() > 0.8 for s in lados):
            continue
        # el hueco entre cables también tiene los cuatro lados de tinta, pero sus lados son
        # cables que siguen más allá de las esquinas (medido a 300 ppp: los bucles de las
        # entradas del mux de 8 de LSU EE 2720 salían como marcos «1»..«5» y rompían la
        # lectura); en un marco de verdad la tinta se acaba en las esquinas
        h, w = b.shape
        def cruza_h(f0, f1, c0, c1):
            # un cable que sigue mas alla de la esquina cruza la ventana de lado a lado;
            # una mota pegada a un borde (medido: los rotulos a/b/c junto a las cajas de
            # cuatro biestables D de Toronto 2005 Q3, 5-21 px en el borde lejano) no
            f0, f1 = max(0, f0), min(h, f1)
            c0, c1 = max(0, c0), min(w, c1)
            if f1 <= f0 or c1 <= c0:
                return False
            sub = b[f0:f1, c0:c1]
            return bool(sub[:, :2].any()) and bool(sub[:, -2:].any())

        def cruza_v(f0, f1, c0, c1):
            f0, f1 = max(0, f0), min(h, f1)
            c0, c1 = max(0, c0), min(w, c1)
            if f1 <= f0 or c1 <= c0:
                return False
            sub = b[f0:f1, c0:c1]
            return bool(sub[:2, :].any()) and bool(sub[-2:, :].any())

        salientes = sum((
            cruza_h(c.y0 - g - 1, c.y0, c.x0 - 8 * g, c.x0 - 4 * g), cruza_v(c.y0 - 8 * g, c.y0 - 4 * g, c.x0 - 2, c.x0),
            cruza_h(c.y0 - g - 1, c.y0, c.x1 + 4 * g, c.x1 + 8 * g), cruza_v(c.y0 - 8 * g, c.y0 - 4 * g, c.x1, c.x1 + 2),
            cruza_h(c.y1, c.y1 + g + 1, c.x0 - 8 * g, c.x0 - 4 * g), cruza_v(c.y1 + 4 * g, c.y1 + 8 * g, c.x0 - 2, c.x0),
            cruza_h(c.y1, c.y1 + g + 1, c.x1 + 4 * g, c.x1 + 8 * g), cruza_v(c.y1 + 4 * g, c.y1 + 8 * g, c.x1, c.x1 + 2)))
        if salientes >= 3:
            continue
        buenos.append(c)
    return buenos


def _redondos(b, g: int) -> list:
    """Terminales redondos: huecos circulares con el borde de tinta entera (medido: la
    salida «(F)» de UW CSE 369, con el umbral de las formas: con el de 128 el círculo fino
    se rompe). Que tengan un nombre dentro lo exige después el OCR, como en los marcos."""
    cv2, _np = V._cv()
    cont, jer = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    redondos, buenos = [], []
    if jer is None:
        return buenos
    for c, h in zip(cont, jer[0]):
        x, y, w, hh = cv2.boundingRect(c)
        if h[3] < 0 or w < 4 * g or hh < 4 * g:
            continue                      # (una burbuja de negación mide menos de 4 trazos)
        if abs(w - hh) <= max(2, w // 10) and 0.68 * w * hh <= cv2.contourArea(c) <= 0.85 * w * hh:
            redondos.append(V.Caja(x, y, x + w, y + hh))
    alto, ancho = b.shape
    for c in redondos:
        cx, cy = (c.x0 + c.x1) / 2, (c.y0 + c.y1) / 2
        r = (c.x1 - c.x0) / 2 + 1
        if cx - r < 0 or cy - r < 0 or cx + r > ancho - 1 or cy + r > alto - 1:
            continue                      # cortado por el borde de la imagen: no se comprueba
            # (medido: una burbuja grande al pie del recorte, KTH 2021-10-27, daba IndexError)
        borde = [b[round(cy + r * _np.sin(t / 16 * _np.pi)), round(cx + r * _np.cos(t / 16 * _np.pi))]
                 for t in range(32)]
        if sum(int(v) for v in borde) >= 29:
            buenos.append(c)
    return buenos


def _tuneles(b, g: int) -> list:
    """Terminales túnel («▷A» / «◁X»): el hueco interior es un pentágono con un
    vértice a media altura y la letra dentro (medido: Berkeley CS61C, final de
    2026, terminales de los lados izquierdo y derecho). Un cuerpo de puerta OR
    también apunta a la derecha, pero su interior está vacío: se exige tinta de
    letra dentro (compuerta del 1 % al 40 % del área)."""
    cv2, _np = V._cv()
    cont, jer = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    out = []
    if jer is None:
        return out
    for c, h in zip(cont, jer[0]):
        if h[3] < 0:
            continue                      # solo huecos, como en _marcos
        x, y, w, hh = cv2.boundingRect(c)
        if w < 4 * g or hh < 4 * g or not (0.6 <= w / hh <= 2.0):
            continue
        area = cv2.contourArea(c)
        if not (0.60 * w * hh <= area <= 0.93 * w * hh):
            continue                      # ni rectángulo (eso es _marcos) ni otra cosa
        peri = cv2.arcLength(c, True)
        aprox = cv2.approxPolyDP(c, 0.02 * peri, True)
        if len(aprox) != 5:
            continue
        pts = [tuple(p[0]) for p in aprox]
        xs = [q[0] for q in pts]
        xmin, xmax = min(xs), max(xs)
        tol = max(2, g // 3)
        izq = [q for q in pts if q[0] <= xmin + tol]
        der = [q for q in pts if q[0] >= xmax - tol]
        cy = y + hh / 2
        apunta_der = len(izq) == 2 and len(der) == 1 and abs(der[0][1] - cy) <= hh / 5
        apunta_izq = len(der) == 2 and len(izq) == 1 and abs(izq[0][1] - cy) <= hh / 5
        if not (apunta_der or apunta_izq):
            continue
        # el borde tiene tinta pegada en casi todo el contorno (base de muestreo)
        paso = max(1, len(c) // 40)
        muestra = c[::paso]
        con_tinta = 0
        for px, py in muestra[:, 0]:
            trozo = b[max(0, py - 2):py + 3, max(0, px - 2):px + 3]
            if trozo.size and trozo.max() > 0:
                con_tinta += 1
        if con_tinta < 0.85 * len(muestra):
            continue
        # y dentro hay una letra (no es el cuerpo vacío de una puerta OR): se
        # mide la tinta en el interior erosionado del pentágono, no en el
        # rectángulo inscrito (los lados inclinados cruzarían sus esquinas)
        mascara = _np.zeros_like(b)
        cv2.drawContours(mascara, [c], -1, 1, -1)
        dentro = cv2.erode(mascara, _np.ones((2 * g + 1, 2 * g + 1), _np.uint8))
        tinta = int((b & dentro).sum())
        if not (0.01 * w * hh <= tinta <= 0.40 * w * hh):
            continue
        out.append(V.Caja(x, y, x + w, y + hh))
    return out


def _limpio(gris, caja: V.Caja, g: int):
    """El interior del marco sin lo que toca su borde (pines, burbujas). Se recorta un trazo;
    si así no queda nada, un tercio: en un terminal pequeño (34 px con trazo de 6, UW CSE
    369) la letra llega a un trazo del borde y se tiraba como si tocara el borde. (Recortar
    siempre un tercio baja la confianza del OCR en las imágenes de la app: medido a escala 2.)"""
    limpio, simbolos = _limpio_con(gris, caja, g)
    if not simbolos and g // 3 < g:
        limpio, simbolos = _limpio_con(gris, caja, max(1, g // 3))
    return limpio, simbolos


def _limpio_con(gris, caja: V.Caja, m: int):
    cv2, np = V._cv()
    rec = gris[caja.y0 + m:caja.y1 - m, caja.x0 + m:caja.x1 - m]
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


def _texto(limpio, simbolos, cancelacion, limpia=_LIMPIA) -> tuple[str, float]:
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
        texto = limpia.sub("", "".join(p.texto for p in ps))
        conf = min((p.confianza for p in ps), default=0.0)
        if len(texto) == n:
            return texto, conf
    if n == 1 and texto and len(set(texto.lower())) == 1:
        texto = texto[0]                  # «Cc» de una sola «C»: se propone, dudoso
    return texto, 0.0


_LETRA_PIN = re.compile(r"[A-Za-z0-9]")
_BLANCA_PIN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
#: nombres de pin que se esperan dentro de una caja (biestable, multiplexor, decodificador)
_NOMBRE_PIN = re.compile(r"^(?:PRE|PR|SET|SD|CLR|CL|CLEAR|RST|RESET|RD|CLK|CK|CP|EN|DEC|MUX|"
                         r"[ASIXDYOQJKTRGE][0-7]?|[0-7]|[01]{2,3})$")


def _texto_por_piezas(gris, caja: V.Caja, g: int, cancelacion) -> tuple[str, float] | None:
    """Texto de un marco con letras sueltas en **dos o más filas**, letra a letra (``psm``
    10), de arriba abajo y de izquierda a derecha, separadas por espacios; una pieza pegada
    al lado izquierdo, más ancha y más alta que dos trazos y que no llega de arriba abajo, es
    el triángulo del reloj (``>``). Una raya plana (la de ``Q̄``) no cuenta como letra.
    ``None`` si hay una sola fila sin triángulo o alguna letra no se lee."""
    cv2, np = V._cv()
    rec = gris[caja.y0 + g:caja.y1 - g, caja.x0 + g:caja.x1 - g]
    if rec.size == 0 or int(np.median(rec)) - int(rec.min()) < 35:
        return None
    u_otsu, _ = cv2.threshold(rec, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # sobre fondo blanco nítido se prueba primero el umbral clásico (<128, conserva las
    # primas finas de PRE'/CLR'); en escaneos de trazo roto o fondos sombreados se usa Otsu
    umbrales = ([127, int(u_otsu)] if np.median(rec) >= 200 and int(u_otsu) != 127
                else [int(u_otsu)])
    mejor: tuple[str, float] | None = None
    for u in umbrales:
        res = _texto_por_piezas_u(gris, rec, caja, g, u, cancelacion)
        if res is None:
            continue
        toks = [t.rstrip("'") for t in res[0].split() if t not in ("|", ">")]
        valido = bool(toks) and all(_NOMBRE_PIN.match(t.upper()) for t in toks)
        if valido:
            return res
        if mejor is None or res[1] > mejor[1]:
            mejor = res
    return mejor


def _texto_por_piezas_u(gris, rec, caja: V.Caja, g: int, u: int, cancelacion) -> tuple[str, float] | None:
    cv2, np = V._cv()
    b = (rec <= u).astype(np.uint8)
    # el marco puede quedar dentro del recorte si el trazo es mas grueso que el margen:
    # se borran las filas/columnas casi llenas de tinta (el borde) para que el triangulo
    # del reloj, pegado a el, quede como componente propia (medido: cajas DFF de UCI)
    borde_izq = 0
    borde_abj = 0
    if b.size:
        cols_llenas = b.mean(axis=0) > 0.85
        while borde_izq < b.shape[1] and cols_llenas[borde_izq]:
            borde_izq += 1
        rows_llenas = b.mean(axis=1) > 0.85
        while borde_abj < b.shape[0] and rows_llenas[b.shape[0] - 1 - borde_abj]:
            borde_abj += 1
        b[rows_llenas] = 0
        b[:, cols_llenas] = 0
    n, lab, st, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    alto, ancho = rec.shape
    letras, reloj, y_reloj, reloj_abajo = [], False, 0, False
    candidatos_reloj = []
    for k in range(1, n):
        x, y, w, h, a = (int(v) for v in st[k])
        if (x <= borde_izq and w >= 2 * g and h >= 2 * g and h < alto - 2 * g and y > 0 and y + h < alto
                and 2 * a <= w * h):
            # pegado al borde: una letra junto al borde (la «D» de Toronto 2007 Q4, x=6,
            # relleno 0,44) no es el triangulo, que toca el recorte
            reloj, y_reloj = True, y + h // 2
            continue
        if (not reloj and y + h >= alto - borde_abj and w >= 2 * g and h >= 2 * g
                and w < ancho - 2 * g and x > 0 and x + w < ancho and 2 * a <= w * h):
            # triángulo del reloj en el borde inferior («^», ETSETB Tema 3 T3-22 y Control 2026ts)
            reloj_abajo = True
            continue
        if x <= 2 * g and w >= 2 * g and h >= 2 * g and h < alto - 2 * g and y > 0 and y + h < alto:
            candidatos_reloj.append((x, y, w, h, k))
        if x == 0 or y == 0 or x + w >= ancho or y + h >= alto or a < 3 or w < 2 or h < 3 or 3 * h <= w:
            continue
        letras.append((y, x, w, h, k))
    if not reloj and not reloj_abajo:
        # un triangulo recortado por el borde del recorte pasa el relleno de 1/2 (medido:
        # 0,52 en las cajas FF de Toronto 2005): si el OCR lo lee '>' es el reloj
        for x, y, w, h, _k in candidatos_reloj:
            c, cf = V.simbolo(gris, V.Caja(caja.x0 + g + x, caja.y0 + g + y,
                                           caja.x0 + g + x + w, caja.y0 + g + y + h),
                              _LETRAS + ">", cancelacion=cancelacion)
            if c == ">" and cf >= 40:
                reloj, y_reloj = True, y + h // 2
                break
    if not letras or (len(letras) < 2 and not reloj and not reloj_abajo):
        return None
    filas: list[list[tuple]] = []
    for le in sorted(letras):
        if filas and le[0] < max(f[0] + f[3] for f in filas[-1]):
            filas[-1].append(le)
        else:
            filas.append([le])
    if len(filas) < 2 and not reloj and not reloj_abajo:
        return None
    palabras_, confs = [], []
    hm = sorted(le[3] for le in letras)[len(letras) // 2]
    # el triángulo del reloj, en su fila (o en una fila suya, por su altura)
    fila_reloj = next((i for i, f in enumerate(filas)
                       if min(le[0] for le in f) <= y_reloj <= max(le[0] + le[3] for le in f)), None)
    if reloj and fila_reloj is None:
        fila_reloj = sum(1 for f in filas if min(le[0] for le in f) < y_reloj) - 0.5
    for i_fila, fila in enumerate(filas):
        if palabras_:
            palabras_.append("|")         # las filas, separadas: el orden de arriba abajo
        if reloj and fila_reloj == i_fila - 0.5:
            palabras_ += [">", "|"]
        if reloj and fila_reloj == i_fila:
            palabras_.append(">")
        # letras pegadas (hueco menor que media letra) forman una palabra («CLR», «PRE»); una
        # pieza pequeña arriba, justo detrás, es la prima («CLR'»)
        grupos: list[list[tuple]] = []
        for le in sorted(fila, key=lambda le: le[1]):
            y, x, w, h, _k = le
            prima = 2 * h < hm and 2 * w < hm
            if grupos and x - (grupos[-1][-1][1] + grupos[-1][-1][2]) < max(2 * g, hm // 2) or (grupos and prima):
                grupos[-1].append(le)
            else:
                grupos.append([le])
        for grupo in grupos:
            primas = [le for le in grupo if 2 * le[3] < hm and 2 * le[2] < hm]
            cuerpo = [le for le in grupo if le not in primas]
            if not cuerpo:
                return None
            def letra(y, x, w, h, k):
                pieza = np.where(lab[y:y + h, x:x + w] == k, 0, 255).astype(np.uint8)
                pieza = cv2.copyMakeBorder(pieza, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
                pieza = cv2.resize(pieza, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
                mejor = None
                def _un_glifo(s: str) -> str:
                    if len(s) == 2:
                        if s.upper() in ("QO", "OQ", "Q0", "0Q"):
                            return "Q"
                        if s[0].lower() == s[1].lower():
                            return s[0]
                    return s
                for blanca in (None, _BLANCA_PIN):    # «7» sale «/» sin lista blanca
                    ps = V.palabras(pieza, psm=10, lista_blanca=blanca, cancelacion=cancelacion)
                    c = _un_glifo("".join(_LETRA_PIN.findall("".join(p.texto for p in ps))))
                    if len(c) == 1:
                        mejor = (c, min((p.confianza for p in ps), default=0.0))
                # el glifo enmascarado puede leerse «é» o una letra equivocada (medido: la
                # Q y la D de las cajas DFF de UCI a x4 Lanczos) mientras que el recorte
                # gris con margen da «Q»/«D»: se toma la lectura de mas confianza
                c, cf = V.simbolo(gris, V.Caja(caja.x0 + g + x, caja.y0 + g + y,
                                               caja.x0 + g + x + w, caja.y0 + g + y + h),
                                  _LETRAS + "0123456789>", cancelacion=cancelacion)
                c = _un_glifo(c)
                if len(c) == 1 and (mejor is None or cf > mejor[1]):
                    mejor = (c, cf)
                if mejor is not None and mejor[0].isalpha() and 2 * h <= hm:
                    # un subíndice leído como letra («1» -> «Y»): relectura solo con
                    # cifras, como en _rotulos, y solo si convence
                    psd = V.palabras(pieza, psm=8, lista_blanca="0123456789", cancelacion=cancelacion)
                    td = "".join(q.texto for q in psd).strip()
                    cd = min((q.confianza for q in psd), default=0.0)
                    if len(td) == 1 and td.isdigit() and cd >= 25:
                        return td, cd
                return mejor if mejor is not None else (None, 0.0)
            por_letras, conf_l = "", []
            for le in cuerpo:
                c, cf = letra(*le)
                if c is None:
                    por_letras = None
                    break
                por_letras += c
                conf_l.append(cf)
            t, conf_t = None, []
            if len(cuerpo) > 1:            # la palabra entera (psm 8): lee mejor «PRE» que letra a letra
                y0 = min(le[0] for le in cuerpo)
                x0 = min(le[1] for le in cuerpo)
                y1 = max(le[0] + le[3] for le in cuerpo)
                x1 = max(le[1] + le[2] for le in cuerpo)
                trozo = np.where(np.isin(lab[y0:y1, x0:x1], [le[4] for le in cuerpo]), 0, 255).astype(np.uint8)
                trozo = cv2.copyMakeBorder(trozo, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
                trozo = cv2.resize(trozo, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
                ps = V.palabras(trozo, psm=8, cancelacion=cancelacion)
                t = "".join(_LETRA_PIN.findall("".join(p.texto for p in ps)))
                conf_t = [min((p.confianza for p in ps), default=0.0)]
                if len(t) != len(cuerpo):
                    t = None
            # si las dos lecturas no coinciden, la que es un nombre de pin conocido
            # («A2» letra a letra frente a «AQ»; «PRE» entera frente a «DRE»)
            if (t is not None and por_letras is not None and t != por_letras
                    and _NOMBRE_PIN.match(por_letras.upper()) and not _NOMBRE_PIN.match(t.upper())):
                t = None
            if (t is None or not _NOMBRE_PIN.match(t.upper())) and len(cuerpo) >= 2:
                # la palabra en gris ampliada lee mejor los nombres de pin menudos
                # (medido: «CLR» de 10 px en las cajas de Toronto 2005, x4 psm 7)
                trozo_g = gris[caja.y0 + g + y0:caja.y0 + g + y1, caja.x0 + g + x0:caja.x0 + g + x1]
                trozo_g = cv2.resize(trozo_g, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
                trozo_g = cv2.copyMakeBorder(trozo_g, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
                ps_g = V.palabras(trozo_g, psm=7, cancelacion=cancelacion)
                tg = _LIMPIA.sub("", "".join(p.texto for p in ps_g))
                if tg and _NOMBRE_PIN.match(tg.upper()):
                    t, conf_t = tg, [min((p.confianza for p in ps_g), default=0.0)]
            if t is None:
                if por_letras is None:
                    if all(2 * le[3] <= max(f[3] for f in letras) for le in grupo):
                        continue        # fila de piezas menudas ilegibles: se omite
                    return None
                t, conf_t = por_letras, conf_l
            confs += conf_t
            palabras_.append(t + "'" * bool(primas))
    if reloj and fila_reloj == len(filas) - 0.5:
        palabras_ += ["|", ">"]
    if reloj_abajo:
        palabras_ += ["|", "^"]
    if not palabras_:
        return None
    return " ".join(palabras_), min(confs) if confs else 0.0


def _segmentos(b, g: int, largo: int, largo_v: int | None = None, anillos=(), puntos=()) -> list[Segmento]:
    """Tramos horizontales (de ``largo`` o más) y verticales (de ``largo_v``). El grosor de un tramo es la **mediana** de su
    grosor a lo largo (no el de su caja): un punto de unión que lo cruza lo engorda solo en
    unos píxeles (medido a escala 3, donde el punto mide más de 3 trazos). Un componente
    cuyo grosor mediano pasa de 2 trazos (un punto suelto, una letra) no es un cable."""
    cv2, np = V._cv()
    out = []
    for horizontal in (True, False):
        lv = largo if largo_v is None else largo_v
        k = cv2.getStructuringElement(cv2.MORPH_RECT, (largo, 1) if horizontal else (1, lv))
        m = cv2.morphologyEx(b, cv2.MORPH_OPEN, k)
        _n, lab, st, _c = cv2.connectedComponentsWithStats(m, connectivity=4)
        for i, (x, y, w, h, _a) in enumerate(st[1:], 1):
            sub = lab[y:y + h, x:x + w] == i
            if not horizontal:
                sub = sub.T
            gruesos = sub.sum(axis=0)
            if anillos or puntos:
                # columnas dentro de una burbuja rellena no miden el cable (medido:
                # ETSETB DD_ExF_23ps: el cable a la burbuja de la puerta media)
                if horizontal:
                    pts = [(x + j, y + h // 2) for j in range(w)]
                else:
                    pts = [(x + w // 2, y + j) for j in range(h)]
                libres = [j for j, (px, py) in enumerate(pts)
                          if not any(ax - ar - g <= px <= ax + ar + g
                                     and ay - ar - g <= py <= ay + ar + g
                                     for ax, ay, ar in (*anillos, *puntos))]
                if not libres:
                    continue
                medidos = gruesos[libres]
            else:
                medidos = gruesos
            if float(np.median(medidos)) > 3 * g:
                # dos cables paralelos pueden quedar unidos en una componente por un borde
                # vertical grueso (>= largo) o punto de unión: quitar columnas gruesas (> 3*g)
                # y rescatar las bandas contiguas finas (<= 3*g) de largo suficiente
                lmin = largo if horizontal else lv
                fino = sub.copy()
                fino[:, gruesos > 3 * g] = 0
                llenas = fino.sum(axis=1) >= lmin
                idx = 0
                n_lin = len(llenas)
                while idx < n_lin:
                    if not llenas[idx]:
                        idx += 1
                        continue
                    fin = idx
                    while fin < n_lin and llenas[fin]:
                        fin += 1
                    if fin - idx <= 3 * g:
                        act = fino[idx:fin, :].any(axis=0)
                        c_b = idx + (fin - idx) // 2
                        j, nc = 0, len(act)
                        while j < nc:
                            if not act[j]:
                                j += 1
                                continue
                            j2 = j
                            while j2 < nc and act[j2]:
                                j2 += 1
                            if j2 - j >= lmin:
                                a_b, z_b = j, j2 - 1
                                if horizontal:
                                    out.append(Segmento(int(x) + a_b, int(y) + c_b, int(x) + z_b, int(y) + c_b))
                                else:
                                    out.append(Segmento(int(x) + c_b, int(y) + a_b, int(x) + c_b, int(y) + z_b))
                            j = j2
                    idx = fin
                continue
            filas = np.arange(sub.shape[0])[:, None]
            centros = (sub * filas).sum(axis=0) / np.maximum(gruesos, 1)
            c = round(float(np.median(centros[gruesos > 0])))
            if horizontal:
                out.append(Segmento(int(x), int(y) + c, int(x + w - 1), int(y) + c))
            else:
                out.append(Segmento(int(x) + c, int(y), int(x) + c, int(y + h - 1)))
    return out


def _corrida(b, x: int, y: int, dx: int, dy: int) -> int:
    """Tinta contigua que pasa por (x, y) en la dirección (dx, dy); 0 si no hay tinta."""
    h, w = b.shape
    if not (0 <= x < w and 0 <= y < h and b[y, x]):
        return 0
    n = 1
    xx, yy = x + dx, y + dy
    while 0 <= xx < w and 0 <= yy < h and b[yy, xx]:
        n += 1
        xx += dx
        yy += dy
    xx, yy = x - dx, y - dy
    while 0 <= xx < w and 0 <= yy < h and b[yy, xx]:
        n += 1
        xx -= dx
        yy -= dy
    return n


def _constantes(b, segs, g: int) -> list[tuple[int, int, int, int, str, int, int]]:
    """Constantes dibujadas como símbolos, no como «0»/«1»: la flecha de VDD (un triángulo
    relleno al final de un cable, medido: Toronto ECE241 2007 Q6(ii), «1») y la masa (una
    barra perpendicular al cable con una o dos barras paralelas más cortas detrás, las tres
    centradas en el cable, «0»; en horizontal y en vertical). Devuelve (caja, valor, punto
    de unión a su cable). Solo se aceptan los perfiles medidos; el resto no es una constante."""
    h, w = b.shape
    out: list[tuple[int, int, int, int, str, int, int]] = []

    def en(x: int, y: int) -> bool:
        return 0 <= x < w and 0 <= y < h

    def tocado(x: int, y: int, i: int) -> bool:
        return any(j != i and o.x0 - 2 * g - 1 <= x <= o.x1 + 2 * g + 1
                   and o.y0 - 2 * g - 1 <= y <= o.y1 + 2 * g + 1 for j, o in enumerate(segs))

    # flechas: un extremo libre cuyo perfil de ancho crece desde el ápice hasta la base y
    # vuelve al trazo del cable (un punto de unión crece y cae antes, una esquina no cae)
    for i, sg in enumerate(segs):
        if sg.x0 != sg.x1 and sg.y0 != sg.y1:
            continue
        largo = max(sg.x1 - sg.x0, sg.y1 - sg.y0)
        if largo < 10 * g:
            continue
        for lado, (x, y) in enumerate(((sg.x0, sg.y0), (sg.x1, sg.y1))):
            if tocado(x, y, i):
                continue
            if sg.y0 == sg.y1:
                ix, iy = (1, 0) if lado == 0 else (-1, 0)
                px, py = 0, 1
            else:
                ix, iy = (0, 1) if lado == 0 else (0, -1)
                px, py = 1, 0
            prof = [_corrida(b, x + ix * k, y + iy * k, px, py) if en(x + ix * k, y + iy * k) else 0
                    for k in range(12 * g + 1)]
            if not prof[0] or max(prof[:g + 1]) > 2 * g:
                continue
            kmax = prof.index(max(prof))
            wmax = prof[kmax]
            if not (4 * g <= wmax <= 7 * g and 4 * g <= kmax <= 10 * g):
                continue
            if not (0.3 * wmax <= prof[kmax // 2] <= 0.75 * wmax):
                continue
            if kmax + 2 * g >= len(prof) or prof[kmax + 2 * g] > 2 * g or prof[kmax + 3 * g] > 2 * g:
                continue
            if ix:
                caja = (min(x, x + ix * kmax), y - wmax // 2, max(x, x + ix * kmax), y + wmax // 2)
            else:
                caja = (x - wmax // 2, min(y, y + iy * kmax), x + wmax // 2, max(y, y + iy * kmax))
            out.append((*caja, "1", x + ix * (kmax + 2 * g), y + iy * (kmax + 2 * g)))
    # masas: barra perpendicular entrando por su centro, con capas más cortas detrás
    for bi, B in enumerate(segs):
        if B.x0 != B.x1 and B.y0 != B.y1:
            continue
        Lb = max(B.x1 - B.x0, B.y1 - B.y0)
        if not (5 * g <= Lb <= 13 * g):
            continue
        horiz = B.y0 == B.y1
        cx, cy = (B.x0 + B.x1) // 2, (B.y0 + B.y1) // 2
        for wi, W in enumerate(segs):
            if wi == bi or (W.x0 != W.x1 and W.y0 != W.y1) or (W.y0 == W.y1) == horiz:
                continue
            largo_w = max(W.x1 - W.x0, W.y1 - W.y0)
            if largo_w < 5 * g:
                continue
            for (ex, ey) in ((W.x0, W.y0), (W.x1, W.y1)):
                if horiz:
                    if abs(ex - cx) > max(g, Lb // 8) or abs(ey - cy) > 2 * g:
                        continue
                    ox, oy = (W.x0, W.y0) if (ex, ey) == (W.x1, W.y1) else (W.x1, W.y1)
                    dx, dy = 0, (1 if oy > ey else -1)
                    capas = [_corrida(b, cx, cy - dy * d, 1, 0) if en(cx, cy - dy * d) else 0
                             for d in range(1, 6 * g + 1)]
                else:
                    if abs(ey - cy) > max(g, Lb // 8) or abs(ex - cx) > 2 * g:
                        continue
                    ox, oy = (W.x0, W.y0) if (ex, ey) == (W.x1, W.y1) else (W.x1, W.y1)
                    dx, dy = (1 if ox > ex else -1), 0
                    capas = [_corrida(b, cx - dx * d, cy, 0, 1) if en(cx - dx * d, cy) else 0
                             for d in range(1, 6 * g + 1)]
                if dx == 0 and dy == 0:
                    continue
                if capas[1:max(2, g)] and max(capas[1:max(2, g)]) > 0:
                    continue          # sin hueco entre la barra y la primera capa
                c1 = max(capas[g:3 * g]) if len(capas) >= 3 * g else 0
                c2 = max(capas[3 * g:]) if len(capas) > 3 * g else 0
                if not (2.5 * g <= c1 <= Lb - max(2, g)):
                    continue
                if not (2 * g <= c2 < c1):
                    continue
                if max(capas[1:]) > Lb - max(2, g):
                    continue          # una capa tan larga como la barra sería otro cable
                dmax = max(d for d, c in enumerate(capas, 1) if c) + g
                bx, by = -dx, -dy
                caja = (min(B.x0, cx + bx * dmax) - g, min(B.y0, cy + by * dmax) - g,
                        max(B.x1, cx + bx * dmax) + g, max(B.y1, cy + by * dmax) + g)
                if not any(abs(cx - o[5]) <= g and abs(cy - o[6]) <= g for o in out):
                    out.append((*caja, "0", cx, cy))
                break
    return out


def _colineales(a, b, tol: float, gap: float) -> bool:
    """Dos segmentos en la misma recta (los dos extremos de cada uno a ``tol`` de la recta
    del otro) y con las proyecciones solapadas o a ``gap`` o menos."""
    import math
    def dist(p, s):
        (x0, y0), (x1, y1) = (s[0], s[1]), (s[2], s[3])
        dx, dy = x1 - x0, y1 - y0
        return abs((p[0] - x0) * dy - (p[1] - y0) * dx) / max(1.0, math.hypot(dx, dy))
    if dist((a[0], a[1]), b) > tol or dist((a[2], a[3]), b) > tol:
        return False
    if dist((b[0], b[1]), a) > tol or dist((b[2], b[3]), a) > tol:
        return False
    dx, dy = b[2] - b[0], b[3] - b[1]
    pa = sorted([(a[0] - b[0]) * dx + (a[1] - b[1]) * dy, (a[2] - b[0]) * dx + (a[3] - b[1]) * dy])
    pb = [0, dx * dx + dy * dy]
    return pa[0] <= pb[1] + gap * max(1.0, math.hypot(dx, dy)) and pb[0] <= pa[1] + gap * max(1.0, math.hypot(dx, dy))


def _diagonales(b, g: int) -> list[Segmento]:
    """Cables en diagonal de un esquema (medido: Toronto ECE241 2007 Q6(ii)-b, dos cables a
    unos 30° entre multiplexores): la apertura morfológica horizontal/vertical solo deja
    escalones de 5 px. Se buscan líneas de Hough ni casi horizontales ni casi verticales y
    se fusionan las colineales solapadas que devuelve repetidas."""
    cv2, np = V._cv()
    import math
    lineas = cv2.HoughLinesP(b, 1, np.pi / 180, threshold=max(12, 4 * g),
                             minLineLength=max(16, 6 * g), maxLineGap=max(2, g))
    if lineas is None:
        return []
    cand = []
    for x0, y0, x1, y1 in lineas.reshape(-1, 4):
        dx, dy = int(x1 - x0), int(y1 - y0)
        if math.hypot(dx, dy) < max(16, 6 * g) or not dx:
            continue
        if not (0.3 <= abs(dy) / abs(dx) <= 3.0):
            continue
        cand.append((int(x0), int(y0), int(x1), int(y1)))
    cand.sort(key=lambda s: -((s[2] - s[0]) ** 2 + (s[3] - s[1]) ** 2))
    out: list[tuple[int, int, int, int]] = []
    for sg in cand:
        if not any(_colineales(sg, o, 2 * g, 4 * g) for o in out):
            out.append(sg)
    return [Segmento(*sg) for sg in out]


def _puntos(b, g: int, *, escaneo: bool = False) -> list[tuple[int, int, int]]:
    cv2, _np = V._cv()
    d = 2 * g + 1
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))
    m = cv2.erode(b, k)
    _n, _lab, st, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    lim = 7 * g
    out = []
    for (x, y, w, h, _a), (cx, cy) in zip(st[1:], cen[1:]):
        if w <= lim and h <= lim and max(w, h) >= 3 and min(w, h) >= 2:
            if max(w, h) > 4 * g and min(w, h) <= 3 * g:
                continue
            out.append((round(cx), round(cy), int(max(w, h) // 2 + g)))
    if escaneo:
        grande = max((r for _x, _y, r in out), default=0)
        return [p for p in out if p[2] >= max(grande - 1, 1)]
    grande = max((int(max(w, h) // 2 + g) for (x, y, w, h, _a) in st[1:]
                  if w <= 4 * g and h <= 4 * g and max(w, h) >= 3), default=0)
    if not grande:
        grande = max((r for _x, _y, r in out), default=0)
    return [p for p in out if 2 * p[2] >= grande]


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
    cs = cv2.HoughCircles(suave, cv2.HOUGH_GRADIENT, dp=1, minDist=2 * g, param1=100,
                          param2=12, minRadius=max(3, int(1.75 * g)), maxRadius=int(4 * g) + 2)
    if cs is None:
        return []
    candidatos = []
    for cx, cy, r in cs[0]:
        cx, cy, r = round(float(cx)), round(float(cy)), round(float(r))
        _pre = max(_fraccion(b, cx, cy, rr) for rr in (r - g, r, r + g))
        if _pre < 0.55:
            continue
        mejor = None
        rr = max(3.0, r - 2 * g)
        while rr <= r + 3 * g:
            for dx in range(-g, g + 1):
                for dy in range(-g, g + 1):
                    f = _fraccion(b, cx + dx, cy + dy, rr)
                    if mejor is None or f > mejor[0]:
                        mejor = (f, cx + dx, cy + dy, rr)
            rr += g / 2
        if mejor is None or mejor[0] < 0.9 or mejor[3] > 4.5 * g + 1:
            continue
        _f, mx, my, mr = mejor
        fuera = _fraccion(b, mx, my, mr + 1.5 * g)
        # un anillo es hueco entre el borde y el centro (donde puede haber un punto más
        # pequeño): un punto relleno del tamaño del anillo no lo es (medido a escala 2,5–3)
        hueco = _fraccion(b, mx, my, 0.5 * mr)
        # un rectángulo de cables (p. ej. pines adyacentes de un biestable contra su borde)
        # tiene tinta en sus 4 esquinas (mx±mr, my±mr); un círculo real, no
        esquinas = sum(
            1 for sx in (-1, 1) for sy in (-1, 1)
            if b[max(0, round(my + sy * mr) - 1):round(my + sy * mr) + 2,
                 max(0, round(mx + sx * mr) - 1):round(mx + sx * mr) + 2].any()
        )
        if esquinas == 4 and mr >= 10 and mr > 3 * g:
            continue
        if hueco <= 0.4 and (fuera <= 0.65 or (mejor[0] >= 0.99 and hueco <= 0.2)):
            candidatos.append((mejor[0], round(mx), round(my), round(mr)))
    out = []
    for _f, x, y, r in sorted(candidatos, reverse=True):
        if not any(abs(x - o[0]) <= max(2, g) and abs(y - o[1]) <= max(2, g) for o in out):
            out.append((x, y, r))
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
    nunca llevan burbuja, y por eso tampoco se busca en ellos)."""
    pines = []                                    # (x del borde, y)
    nombres = set()                               # pines de terminales: sin burbuja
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
                if m.texto[:1].isalpha():
                    nombres.add(pines[-1])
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
        if (x, y) in nombres:
            continue                  # un terminal (medido: el punto de unión pegado a «B»)
        if 10 * e >= 16 * ref and not any(ox == x and abs(oy - y) <= orr + g for ox, oy, orr in out):
            out.append((x, y, r))
    return out


def _forma(relleno, x0: int, y0: int, w: int, h: int) -> Forma:
    """Mide la región ``relleno`` (binaria, recortada a su caja ``w`` × ``h``)."""
    _cv2, np = V._cv()
    perfil, centros = [], []
    for f in FRACCIONES:
        col = relleno[:, min(w - 1, f * (w - 1) // 1000)]
        filas = np.flatnonzero(col)
        perfil.append(int(len(filas) * 1000 // h))
        centros.append(int(filas.mean() * 1000 // h) if len(filas) else -1)
    col = relleno[:, min(w - 1, FRACCIONES[0] * (w - 1) // 1000)]
    tramos = int(((np.diff(np.concatenate(([0], col.astype(np.int8), [0]))) == 1)).sum())
    izq = []
    for y in range(max(0, h // 2 - max(1, h // 20)), min(h, h // 2 + max(1, h // 20) + 1)):
        xs = np.flatnonzero(relleno[y])
        if len(xs):
            izq.append(int(xs[0]))
    fondo = int(min(izq) * 1000 // w) if izq else 0
    return Forma(int(w), int(h), tuple(perfil), tuple(centros), tramos, fondo)


def _pequenas(b, g: int):
    """Componentes pequeñas (letras, rayas de negación): ni cables ni puertas."""
    cv2, _np = V._cv()
    # letras de 22 px con trazo 2 (medido: final de Fa18 de ECE 2020); el inversor más
    # pequeño medido mide 28 px de ancho con ese trazo. Las ascendentes en 300 ppp («l», «k»
    # de «clk» en ETSETB Tema 3) miden hasta 35 px de alto y 25 px de ancho (< 28)
    lim = max(11 * g, 22)
    lim_alto = max(18 * g, 36)
    lim_ancho = max(13 * g, 26)
    n, lab, st, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    out = []
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a >= 3 and (max(w, h) <= lim or (h <= lim_alto and w <= lim_ancho)):
            out.append((k, V.Caja(int(x), int(y), int(x + w), int(y + h))))
    return lab, out


def _letras_pegadas(b, g: int, lab_c, pequenas_c):
    """Añade a las componentes pequeñas del umbral alto las del umbral normal que caen dentro
    de una componente grande (una letra que, con el umbral alto, toca su cable) y miden
    como las letras ya encontradas."""
    cv2, np = V._cv()
    altos = sorted(c.y1 - c.y0 for _k, c in pequenas_c if c.y1 - c.y0 > 2 * g + 1)
    if not altos:
        return lab_c, pequenas_c
    # tercer cuartil, no la mediana: con pocas componentes la mediana puede ser un
    # fragmento y dejar fuera las letras con ascendente, que miden 1,4 veces la altura
    # de una letra sin ascendente (medido: la «b» de LSU P3b a 300 ppp, 33 px frente a
    # una mediana de 18; «a» y «c» miden 24)
    alto = altos[3 * len(altos) // 4]
    pequenos = np.zeros(int(lab_c.max()) + 1, bool)
    for k, _c in pequenas_c:
        pequenos[k] = True
    grande = (lab_c > 0) & ~pequenos[lab_c]
    n, lab_b, st, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    lab = lab_c.astype(np.int32).copy()
    base = int(lab_c.max()) + 1
    out = list(pequenas_c)
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a < 3 or not 0.6 * alto <= h <= 1.6 * alto or w > 2 * alto:
            continue
        m = lab_b[y:y + h, x:x + w] == k
        if not grande[y:y + h, x:x + w][m].all():
            continue
        lab[y:y + h, x:x + w][m] = base + k
        out.append((base + k, V.Caja(int(x), int(y), int(x + w), int(y + h))))
    return lab, out


def _arco(b, g: int, relleno, x0: int, y0: int) -> int | None:
    """x del arco que va paralelo al fondo, detrás (el de la XOR), o ``None``. En cada fila
    se sale del borde de la región por la izquierda, se cruza su trazo y se mide el hueco
    hasta la siguiente tinta; una fila donde el trazo sigue sin hueco es un cable que llega
    y no cuenta. Un cable vertical recto detrás de un fondo curvo no va paralelo: el hueco
    varía con la curva."""
    _cv2, np = V._cv()
    h, _w = relleno.shape
    lejos = max(3 * g, h // 2)
    ds, xs, bordes, filas = [], [], [], 0
    lim = 4 * g + 2                      # trazo del fondo; en diagonal mide más que g
    for fy in range(h // 10, h - h // 10):
        cols = np.flatnonzero(relleno[fy])
        if not len(cols):
            continue
        y, x = y0 + fy, x0 + int(cols[0]) - 1
        borde = x
        n = 0
        while x >= 0 and b[y, x] and n <= lim:
            x, n = x - 1, n + 1
        if n > lim or x < 0:
            continue                     # un cable llega aquí
        if n == 0:
            continue                     # el trazo del fondo se rompe aquí (baja resolución)
        filas += 1
        d = 0
        while x >= 0 and not b[y, x] and d < lejos:
            x, d = x - 1, d + 1
        if x >= 0 and b[y, x] and d < lejos:
            ds.append(d)
            xs.append(x)
            bordes.append(borde)
    if filas == 0 or 10 * len(ds) < 6 * filas:
        return None
    if max(ds) - min(ds) > 2 * g:
        return None
    # el arco se curva como el fondo; un cable recto detrás, no (medido: una NOR con un
    # cable vertical detrás se leía XNOR)
    # (el fondo de una OR de Logisim apenas se curva: 4 px con trazo de 5, en KTH IE1204)
    if max(bordes) - min(bordes) < max(2, g // 2 + 1) or 2 * (max(xs) - min(xs)) < max(bordes) - min(bordes):
        return None                      # solo detrás de un fondo curvo
    return int(min(xs)) - g


def _burbuja_en(b, g: int, x: int, y: int, rmax: int, lejos: int = 0) -> tuple[int, int, int] | None:
    """Burbuja de negación en la punta ``(x, y)`` de una puerta: un anillo hueco cuyo borde
    izquierdo cae cerca de la punta (medido: a escala 1,75 la burbuja se monta sobre el
    trazo de la puerta y su centro queda ~3 px antes de donde tocaría la punta; en la punta
    aguda de un triángulo, el trazo sobresale del hueco y la burbuja empieza ~2 trazos
    después, y en una tabla de símbolos ampliada su centro queda ~g + 1 px más abajo)."""
    mejor = None
    for r in range(max(2, min(g + 1, g // 2 + 2)), max(3, rmax) + 1):
        for cy in range(y - g - 1, y + g + 2):
            for cx in range(x + r - 2 * g, x + r + max(3 * g, lejos) + 1):
                if cx + r >= b.shape[1] or cx - r < 0 or cy - r < 0 or cy + r >= b.shape[0]:
                    continue
                borde = _fraccion(b, cx, cy, r)
                if borde < 0.8:
                    continue
                hueco = (_fraccion(b, cx, cy, max(1.0, r - 1.5 * g)) if r > 2 * g
                         else (0.0 if not b[cy, cx] else 1.0))
                if hueco <= 0.35 and (mejor is None or (borde, -abs(cy - y)) > mejor[0]):
                    mejor = ((borde, -abs(cy - y)), cx, cy, r)
    return None if mejor is None else (mejor[1], mejor[2], mejor[3])


def _hueco_cerrado(b, cx: int, cy: int, r: int) -> bool:
    """¿El blanco del centro es un hueco pequeño, cerrado por tinta a menos de ``2r``, y
    redondo, de ``r`` o más de ancho y de alto? (El rincón estrecho entre el arco de una XOR
    y su fondo deja un hueco cerrado de 2×3 px: medido a escala 1,5; el de una burbuja de
    verdad, 6×6 o más con r = 5, en UW CSE 369.)"""
    cv2, np = V._cv()
    x0, y0 = max(0, cx - 2 * r), max(0, cy - 2 * r)
    parche = (b[y0:cy + 2 * r + 1, x0:cx + 2 * r + 1] == 0).astype(np.uint8)
    _n, lab = cv2.connectedComponents(parche, connectivity=4)
    k = lab[cy - y0, cx - x0]
    if k == 0:
        return False
    zona = lab == k
    if zona[0].any() or zona[-1].any() or zona[:, 0].any() or zona[:, -1].any():
        return False
    ys, xs = np.nonzero(zona)
    w, h = int(xs.max() - xs.min()) + 1, int(ys.max() - ys.min()) + 1
    return min(w, h) >= r and abs(w - h) <= max(2, max(w, h) // 4)


def _burbujas_entrada(b, g: int, cu: Cuerpo) -> list[tuple[int, int, int]]:
    """Burbujas de negación en las entradas de una puerta: anillos huecos pequeños (radio
    de ``g + 1`` a ``2g + 1``) entre algo antes del fondo y el fondo cóncavo (medido: la
    burbuja de la entrada de una OR de UW CSE 369 queda dentro de la caja de la puerta)."""
    k, f = cu.caja, cu.forma
    hondo = f.fondo * f.ancho // 1000
    halladas: list[tuple[float, int, int, int]] = []
    r_max = min(4 * g + 2, max(2 * g + 2, (k.y1 - k.y0) // 3))
    for r in range(g + 1, r_max):
        for cy in range(k.y0 + g, k.y1 - g + 1):
            # el centro, a la izquierda del fondo (dentro del hueco de un triángulo, el
            # blanco cerrado no es una burbuja: medido en UW CSE 369)
            for cx in range(k.x0 - r - 2 * g, k.x0 + g + 1 + hondo + g - r + 1):
                if cx - r < 0 or cy - r < 0 or cx + r >= b.shape[1] or cy + r >= b.shape[0]:
                    continue
                if b[cy, cx] or not b[cy, cx - r]:
                    continue              # centro hueco y tinta a la izquierda (el cable)
                borde = _fraccion(b, cx, cy, r)
                if borde < 0.85:
                    continue
                if r > 2 * g and _fraccion(b, cx, cy, max(1.0, r - 1.5 * g)) > 0.35:
                    continue
                if not _hueco_cerrado(b, cx, cy, r):
                    continue              # el interior de un triángulo no es una burbuja
                halladas.append((borde, cx, cy, r))
    out: list[tuple[int, int, int]] = []
    for _borde, cx, cy, r in sorted(halladas, reverse=True):
        if not any(abs(cx - x) <= r + q and abs(cy - y) <= r + q for x, y, q in out):
            out.append((cx, cy, r))
    return out


def _salida_alta(b, g: int, x: int, y: int, largo: int, puntos=()) -> int:
    """Lo más alta que es la tinta justo a la derecha de la punta (un cable mide un trazo;
    una burbuja que no se ha reconocido, más) en al menos ``2g + 1`` columnas: el trazo de la
    puerta, más grueso en una imagen ampliada, asoma unas pocas columnas tras la punta.
    Las columnas cubiertas por un punto de unión ya reconocido no cuentan como burbuja."""
    altos = []
    for cx in range(x + 2, min(b.shape[1], x + 2 + largo)):
        if any(px - pr - 1 <= cx <= px + pr + 1 and abs(py - y) <= pr + g for px, py, pr in puntos):
            continue
        if not b[y, cx]:
            continue
        y0 = y
        while y0 > 0 and b[y0 - 1, cx]:
            y0 -= 1
        y1 = y
        while y1 + 1 < b.shape[0] and b[y1 + 1, cx]:
            y1 += 1
        altos.append(y1 - y0 + 1)
    altos.sort(reverse=True)
    return altos[2 * g] if len(altos) > 2 * g else 0


def _puertos_pentagonales(bc, g: int) -> list[V.Caja]:
    """Conectores de puerto pentagonales vacíos (estilo ETSETB / IEC: lado izquierdo plano,
    arriba y abajo paralelos, punta a la derecha, relación ancho/alto ~1,7, sin texto dentro).
    Se detectan aparte para no confundirlos con puertas AND y emparejarlos con su rótulo."""
    cv2, _np = V._cv()
    cont, jer = cv2.findContours(bc, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if jer is None:
        return []
    out: list[V.Caja] = []
    for c, hh in zip(cont, jer[0]):
        if hh[3] < 0:
            continue
        x, y, w, h = cv2.boundingRect(c)
        horiz = (10 * g <= w <= 60 * g and 6 * g <= h <= 40 * g and 1.35 <= w / float(h) <= 2.3)
        vert = (6 * g <= w <= 40 * g and 10 * g <= h <= 60 * g and 1.35 <= h / float(w) <= 2.3)
        if not (horiz or vert):
            continue
        area = cv2.contourArea(c)
        fill = area / float(w * h)
        if not (0.72 <= fill <= 0.90):
            continue
        per = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.04 * per, True)
        if len(approx) != 5 or not cv2.isContourConvex(approx):
            continue
        if vert:
            # puerto vertical simétrico: punta centrada (arriba o abajo) y base opuesta ancha
            pts = [(int(p[0][0]) - x, int(p[0][1]) - y) for p in approx]
            ys_p = sorted(pts, key=lambda p: p[1])
            top_w = abs(ys_p[1][0] - ys_p[0][0])
            bot_w = abs(ys_p[-1][0] - ys_p[-2][0])
            abajo_ok = (top_w >= 0.75 * w and 0.35 * w <= ys_p[-1][0] <= 0.65 * w)
            arriba_ok = (bot_w >= 0.75 * w and 0.35 * w <= ys_p[0][0] <= 0.65 * w)
            if not (abajo_ok or arriba_ok):
                continue
        # interior hueco (sin texto dentro)
        m = max(2, g + 1)
        if horiz:
            interior = bc[y + m:max(y + m + 1, y + h - m), x + m:max(x + m + 1, x + int(0.65 * w))]
        else:
            interior = bc[y + m:max(y + m + 1, y + int(0.65 * h)), x + m:max(x + m + 1, x + w - m)]
        if interior.size and float(interior.mean()) > 0.08:
            continue
        out.append(V.Caja(x - g - 1, y - g - 1, x + w + g + 1, y + h + g + 1))
    return out


def _cuerpos(b, g: int, prohibido, es_cuerpo, fina=None) -> list[Cuerpo]:
    """Regiones cerradas no rectangulares que ``es_cuerpo(forma)`` acepta. El arco de
    detrás se busca en ``fina`` (el umbral normal): con el umbral alto, el arco y el fondo se
    juntan (medido a escala 2)."""
    cv2, np = V._cv()
    cont, jer = cv2.findContours(b, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    if jer is None:
        return out
    for c, hh in zip(cont, jer[0]):
        if hh[3] < 0:
            continue
        x, y, w, h = cv2.boundingRect(c)
        if w < 2 * g + 2 or h < 2 * g + 2 or prohibido[y + h // 2, x + w // 2]:
            continue
        if prohibido.rodea(int(c[0][0][0]), int(c[0][0][1])):
            continue
        if cv2.contourArea(c) >= 0.92 * w * h:
            continue
        relleno = np.zeros((h, w), np.uint8)
        cv2.drawContours(relleno, [c - [x, y]], -1, 1, -1)
        forma = _forma(relleno, x, y, w, h)
        if 5 * h <= 9 * w and es_cuerpo(forma):
            xa = _arco(b if fina is None else fina, g, relleno, x, y)
            x0 = (x - g - 1) if xa is None else xa
            cy = y + max(0, forma.centros[-1]) * h // 1000
            out.append(Cuerpo(V.Caja(x0, y - g - 1, x + w + g + 1, y + h + g + 1), forma,
                              xa is not None, (x + w + g, cy)))
            continue
        # puerta ANSI girada 90° hacia abajo (AND/OR/NAND/NOR) o hacia arriba (NOT/BUF, ETSETB Tema 2)
        if 4 * g <= w <= 40 * g and 4 * g <= h <= 40 * g:
            forma_abj = _forma(relleno.T, y, x, h, w)
            if es_cuerpo(forma_abj) in ("&", "≥1") and np.any(b[max(0, y - 3 * g):max(1, y - 1), x:x + w]):
                cx_p = x + max(0, forma_abj.centros[-1]) * w // 1000
                out.append(Cuerpo(V.Caja(x - g - 1, y - g - 1, x + w + g + 1, y + h + g + 1),
                                  forma_abj, False, (cx_p, y + h + g), giro="abajo"))
                continue
            forma_arr = _forma(relleno[::-1].T, y, x, h, w)
            if (es_cuerpo(forma_arr) == "1"
                    and np.any(b[y + h + 1:min(b.shape[0], y + h + 3 * g), x:x + w])
                    and np.any(b[max(0, y - 4 * g):max(1, y - 1), x:x + w])):
                cx_p = x + max(0, forma_arr.centros[-1]) * w // 1000
                out.append(Cuerpo(V.Caja(x - g - 1, y - g - 1, x + w + g + 1, y + h + g + 1),
                                  forma_arr, False, (cx_p, y - g), giro="arriba"))
    return out


_LIMPIA_ROTULO = re.compile(r"[^0-9A-Za-z_(),]")
_LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def _raya_pegada(m, g: int, alto_letra: int) -> int:
    """Filas de una raya plana pegada encima de una letra (0 si no la hay): las primeras
    filas casi llenas de lado a lado, de un trazo de grueso, y debajo una fila mucho más
    vacía; y la letra con la raya es **más alta** que las demás (la «B», con su trazo de
    arriba lleno, no)."""
    w = m.shape[1]
    filas = m.sum(axis=1)
    k = 0
    while k < len(filas) and filas[k] >= 0.8 * w:
        k += 1
    if not 1 <= k <= 2 * g + 1 or k >= len(filas) - 2 or w < 3 * g:
        return 0
    if m.shape[0] < alto_letra + k + 1:
        return 0
    return k if filas[k] <= 0.5 * w else 0


def _rotulos(gris, g: int, lab, pequenas, cancelacion) -> list[Rotulo]:
    """Palabras sueltas: las componentes pequeñas agrupadas por línea; una raya plana justo
    encima de una palabra es su negación."""
    cv2, np = V._cv()
    cajas = sorted((c for _k, c in pequenas), key=lambda c: c.x0)
    rayas = [c for c in cajas if c.y1 - c.y0 <= 2 * g + 1 and c.x1 - c.x0 >= 3 * g]
    ks = {c: k for k, c in pequenas}
    def _trozo_vertical(c):
        # un escalon recto de un cable (5 px de ancho con g=2, medido en ETSETB 3.1:
        # la salida del AND inferior) no es una letra: barra vertical del grosor del
        # trazo, con tinta en casi todas sus filas
        if c.x1 - c.x0 > 2 * g + 1 or c.y1 - c.y0 < 4 * g:
            return False
        m = lab[c.y0:c.y1, c.x0:c.x1] == ks[c]
        return bool(m.size and m.mean() >= 0.4 and (m.sum(axis=1) > 0).mean() >= 0.9)
    letras = [c for c in cajas if c not in rayas]
    # un subindice pegado a su letra (medido: «x1»/«x2» renderizados con pdftoppm en
    # ETSETB DD_ExF_23ps, donde el antialiasing une los glifos) es una componente
    # ancha con un valle de tinta en la parte baja: se parte en dos por el valle
    partidas: dict[int, object] = {}
    nuevas = []
    for c in letras:
        m0 = lab[c.y0:c.y1, c.x0:c.x1] == ks[c]
        trozos = None
        h, w = m0.shape
        if w > h and h >= 4 * g:
            baja = m0[int(h * 0.35):].sum(axis=0)
            if len(baja):
                mx = int(baja.max())
                ini, fin = int(w * 0.3), max(int(w * 0.3) + 1, int(w * 0.78))
                valle = ini + int(np.argmin(baja[ini:fin]))
                if mx and int(baja[valle]) <= max(1, int(0.20 * mx)):
                    def _trozo(sub, dx):
                        ys, xs = np.nonzero(sub)
                        if not len(xs):
                            return None
                        return (V.Caja(c.x0 + dx + int(xs.min()), c.y0 + int(ys.min()),
                                       c.x0 + dx + int(xs.max()) + 1, c.y0 + int(ys.max()) + 1),
                                sub[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1])
                    a = _trozo(m0[:, :valle + 1], 0)
                    bch = _trozo(m0[:, valle + 1:], valle + 1)
                    if a and bch and a[0].x1 - a[0].x0 >= 2 * g and bch[0].x1 - bch[0].x0 >= 2 * g:
                        trozos = [a, bch]
        if trozos:
            for cc, mm in trozos:
                nuevas.append(cc)
                partidas[id(cc)] = mm
        else:
            nuevas.append(c)
    letras = nuevas
    palabras: list[list] = []
    for c in letras:
        alto = c.y1 - c.y0
        for p in palabras:
            u = p[-1]
            ay0, ay1 = min(q.y0 for q in p), max(q.y1 for q in p)
            if (min(ay1, c.y1) - max(ay0, c.y0) >= 0.4 * min(alto, ay1 - ay0)
                    and c.x0 - max(q.x1 for q in p) <= 0.8 * max(alto, ay1 - ay0) and c.x0 >= u.x0):
                p.append(c)
                break
        else:
            palabras.append([c])
    altos = sorted(c.y1 - c.y0 for c in letras)
    # la referencia es la letra normal, no el subindice ni la prima (medido: en Toronto
    # 2007 Q4 la mediana con primas de 10 px hacia la «Z» normal parecer una letra con raya)
    grandes = [h for h in altos if altos and 2 * h >= altos[-1]]
    alto_letra = grandes[len(grandes) // 2] if grandes else (altos[len(altos) // 2] if altos else 0)
    out = []
    for p in palabras:
        if len(p) == 1 and _trozo_vertical(p[0]):
            continue            # un trozo recto de cable suelto, no una letra (ver arriba)
        if len(p) >= 2 and sorted((partidas[id(q)] if id(q) in partidas else lab[q.y0:q.y1, q.x0:q.x1] == ks[q]).mean() for q in p)[len(p) // 2] < 0.28:
            continue            # trozos de trazo (punta de pentagono + punto) leidos como palabra (ETSETB 3.1)
        if cancelacion is not None:
            cancelacion.comprobar()
        x0, y0 = min(q.x0 for q in p), min(q.y0 for q in p)
        x1, y1 = max(q.x1 for q in p), max(q.y1 for q in p)
        alto = y1 - y0
        if (alto < 2 * g
                or (len(p) == 1 and alto <= 3 * g + 2 and (x1 - x0) >= 2 * alto)
                or (x1 - x0 <= 2 * g + 1 and alto >= 3 * max(1, x1 - x0))):
            continue
        raya = any(r.y1 <= y0 + g and y0 - r.y1 <= 0.6 * alto + g
                   and min(r.x1, x1) - max(r.x0, x0) >= 0.5 * min(r.x1 - r.x0, x1 - x0)
                   for r in rayas)
        limpio = np.full((y1 - y0, x1 - x0), 255, np.uint8)
        simbolos = []
        mascaras: list = []
        for q in p:
            m = partidas.get(id(q))
            if m is None:
                m = lab[q.y0:q.y1, q.x0:q.x1] == ks[q]
            arriba = _raya_pegada(m, g, alto_letra)
            if arriba:
                raya = True                 # la raya toca la letra (medido: «C̄» en MIT)
                m = m.copy()
                m[:arriba] = False
            sub = limpio[q.y0 - y0:q.y1 - y0, q.x0 - x0:q.x1 - x0]
            sub[m] = np.minimum(sub[m], gris[q.y0:q.y1, q.x0:q.x1][m])
            simbolos.append(Simbolo(V.Caja(q.x0 - x0, q.y0 - y0, q.x1 - x0, q.y1 - y0), 0))
            mascaras.append(m)
        texto, conf = _texto(limpio, simbolos, cancelacion, limpia=_LIMPIA_ROTULO)
        subindice_geom = (len(p) >= 2
                          and (p[-1].y0 > p[0].y0 or p[-1].y1 > p[0].y1 + 1)
                          and p[-1].y1 >= p[0].y1 - max(2, (p[0].y1 - p[0].y0) // 4))
        subindice = subindice_geom and len(texto) == len(p) and bool(texto) and not texto[-1].isdigit()
        if len(texto) < len(p) or subindice or (subindice_geom and conf < 85.0):
            piezas = []
            for idx_q, (q, m) in enumerate(zip(p, mascaras)):
                is_sub = subindice_geom and idx_q == len(p) - 1
                if is_sub:
                    # un subíndice pequeño en escaneo se lee mucho mejor desde el recorte gris
                    # con estiramiento de contraste que recortado con la máscara binaria
                    sub_g = gris[q.y0:q.y1, q.x0:q.x1].astype(np.float32)
                    lo, hi = float(sub_g.min()), float(np.percentile(sub_g, 90))
                    img = np.clip((sub_g - lo) * 255.0 / max(1.0, hi - lo), 0, 255).astype(np.uint8)
                    borde = cv2.copyMakeBorder(img, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
                    big = cv2.resize(borde, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
                    ps = V.palabras(big, psm=10, cancelacion=cancelacion, lista_blanca='0123456789')
                else:
                    raw_g = gris[q.y0:q.y1, q.x0:q.x1].astype(np.float32)
                    lo = float(raw_g[m].min()) if m.any() else 0.0
                    norm = np.clip((raw_g - lo) * 255.0 / max(1.0, 220.0 - lo), 0, 255).astype(np.uint8)
                    img = np.full(m.shape, 255, np.uint8)
                    img[m] = norm[m]
                    borde = cv2.copyMakeBorder(img, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
                    wl = _LETRAS if subindice_geom and idx_q == 0 else _LETRAS + '0123456789'
                    ps = V.palabras(cv2.resize(borde, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC),
                                    psm=10, cancelacion=cancelacion, lista_blanca=wl)
                t1 = ''.join(x.texto for x in ps).strip()
                if len(t1) == 2 and t1[0].lower() == t1[1].lower():
                    t1 = t1[0]          # «Xx» de un solo glifo (como en _texto)
                if len(t1) != 1:
                    piezas = None
                    break
                piezas.append((t1, min((x.confianza for x in ps), default=0.0)))
            if piezas and len(p) >= 2 and not piezas[-1][0].isdigit():
                q, m = p[-1], mascaras[-1]
                if q.y0 > p[0].y0 and q.y1 >= p[0].y1 - max(2, (p[0].y1 - p[0].y0) // 4):
                    img = np.full(m.shape, 255, np.uint8)
                    img[m] = gris[q.y0:q.y1, q.x0:q.x1][m]
                    borde = cv2.copyMakeBorder(img, 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
                    ps8 = V.palabras(cv2.resize(borde, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC), psm=8, cancelacion=cancelacion, lista_blanca='0123456789')
                    t8 = ''.join(x.texto for x in ps8).strip()
                    c8 = min((x.confianza for x in ps8), default=0.0)
                    if len(t8) == 1 and t8.isdigit() and c8 >= 25:
                        piezas[-1] = (t8, c8)
            if piezas:
                unido = ''.join(t for t, _c in piezas)
                conf_piezas = min(c for _t, c in piezas)
                prefijo = unido[:len(texto)].lower() == texto.lower() and unido[len(texto):].isdigit()
                sufijo = (subindice_geom and unido[0].isalpha() and unido[-1].isdigit()
                          and (not texto or not texto[-1].isdigit()
                               or (unido[0].lower() == texto[0].lower() and conf_piezas > conf)))
                if unido != texto and (prefijo or (sufijo and (conf_piezas >= 15 or not texto or not texto[-1].isdigit()))):
                    texto, conf = unido, conf_piezas
        if conf == 0:
            # las letras de un dibujo de baja resolución se rompen o tocan el cable (medido:
            # «H(A,B)» en MIT 6.004): se lee también el recorte entero, sin separar letras;
            # sin la cuenta de glifos, queda con la confianza que da Tesseract
            rec = gris[max(0, y0 - g):y1 + g, max(0, x0 - g):x1 + g]
            borde = cv2.copyMakeBorder(rec, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
            ps = V.palabras(cv2.resize(borde, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC),
                            psm=7, cancelacion=cancelacion)
            otro = _LIMPIA_ROTULO.sub("", "".join(q.texto for q in ps))
            # «Cc» del recorte entero cuando las letras dieron «C» (medido en ANSI a escala
            # 1,5): no se toma; queda «C» con confianza 0, dudoso
            doble = len(texto) == 1 and len(otro) > 1 and set(otro.lower()) == {texto.lower()}
            if otro and not doble:
                texto, conf = otro, min((q.confianza for q in ps), default=0.0)
        if texto and not texto[0].isalpha():
            # un nombre empieza por letra: «A» pequeña y gruesa leída «4» (medido en UW
            # CSE 369); se relee solo con letras y queda dudosa (confianza 0)
            borde = cv2.copyMakeBorder(limpio, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)
            ps = V.palabras(cv2.resize(borde, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC),
                            psm=10 if len(texto) == 1 else 7, cancelacion=cancelacion,
                            lista_blanca=_LETRAS + "0123456789_()," if len(texto) > 1 else _LETRAS)
            otro = _LIMPIA_ROTULO.sub("", "".join(q.texto for q in ps))
            if otro[:1].isalpha():
                texto, conf = otro, 0.0
        if texto.endswith(",") and "(" not in texto:
            texto = texto.rstrip(",")  # coma de un trozo de cable pegado al rotulo (ETSETB 3.1)
        if texto.endswith(")") and "(" not in texto:
            texto = texto.rstrip(")")  # paréntesis sin abrir de un subíndice/trazo roto (ETSETB T3-24)
        if (len(p) >= 2 and texto and texto[-1] in 'lIioO'
                and (p[-1].y0 > p[0].y0 or p[-1].y1 > p[0].y1 + 1)
                and p[-1].y1 >= p[0].y1 - max(2, (p[0].y1 - p[0].y0) // 4)):
            # subíndice leído como letra: el «1» fino es «l»/«i» y el «0» es «o»
            texto = texto[:-1] + {'l': '1', 'I': '1', 'i': '1', 'o': '0', 'O': '0'}[texto[-1]]
        if texto == "O" and p:
            # «Q» leída «O» en un solo glifo: la cola se pierde en la línea a baja
            # resolución (medido: salidas Q de UCI P2c ampliado x4); relectura por símbolo
            iq = max(range(len(p)), key=lambda i: (p[i].y1 - p[i].y0) * (p[i].x1 - p[i].x0))
            tq, _cq = V.simbolo(gris, p[iq], "ABCDEFGHIJKLMNOPQRSTUVWXYZ", cancelacion=cancelacion)
            if tq == "Q":
                texto = "Q"
        if texto and len(texto) == 1 and texto.isupper() and p:
            # prima («Q'»): un componente pequeño arriba a la derecha del glifo principal,
            # aunque haya quedado en su propio grupo (medido: UCI P2c)
            principal = max(p, key=lambda c: (c.y1 - c.y0) * (c.x1 - c.x0))
            if any(m is not principal and principal.x1 - 2 <= m.x0 <= principal.x1 + max(2, (principal.y1 - principal.y0) // 8)
                   and m.y1 <= principal.y0 + (principal.y1 - principal.y0) // 2
                   and m.y1 - m.y0 <= (principal.y1 - principal.y0) // 2
                   and m.x1 - m.x0 <= (principal.x1 - principal.x0) // 2 for m in letras):
                texto += "'"
        out.append(Rotulo(V.Caja(x0, y0, x1, y1), texto, conf, raya))
    return out


def _dentro(x: int, y: int, c: V.Caja) -> bool:
    return c.x0 <= x <= c.x1 and c.y0 <= y <= c.y1


def regiones(gris, *, minimo: int = 60, maximo: int = 8) -> list[V.Caja]:
    """Zonas de la página que pueden ser un dibujo: cada componente de tinta de ``minimo``
    px o más de ancho y de alto, crecida con las componentes cercanas cuyo centro cae a su
    altura (terminales, nombres, el círculo de una salida); el texto de encima o de debajo
    no entra. Como mucho ``maximo`` zonas, de mayor a menor. Qué zona es un esquema lo
    decide quien lee (la que tiene puertas): aquí solo hay geometría."""
    cv2, np = V._cv()
    b = (gris < 128).astype(np.uint8)
    _n, _lab, st, _c = cv2.connectedComponentsWithStats(b, connectivity=8)
    comps = [(int(x), int(y), int(x + w), int(y + h)) for x, y, w, h, _a in st[1:]]
    semillas = sorted((c for c in comps if c[2] - c[0] >= minimo and c[3] - c[1] >= minimo),
                      key=lambda c: -(c[2] - c[0]) * (c[3] - c[1]))
    out: list[V.Caja] = []
    for x0, y0, x1, y1 in semillas:
        if any(z.x0 <= x0 and z.y0 <= y0 and x1 <= z.x1 and y1 <= z.y1 for z in out):
            continue
        d = max(10, min(x1 - x0, y1 - y0) // 12)
        cambio = True
        while cambio:
            cambio = False
            for cx0, cy0, cx1, cy1 in comps:
                if x0 <= cx0 and y0 <= cy0 and cx1 <= x1 and cy1 <= y1:
                    continue
                medio = (cy0 + cy1) // 2
                # un nombre (componente baja) puede estar algo más lejos de su terminal
                e = 3 * d if 3 * (cy1 - cy0) <= y1 - y0 else d
                if y0 <= medio <= y1 and cx1 >= x0 - e and cx0 <= x1 + e and cy1 - cy0 <= y1 - y0:
                    x0, y0, x1, y1 = min(x0, cx0), min(y0, cy0), max(x1, cx1), max(y1, cy1)
                    cambio = True
        m = max(4, d // 2)
        out.append(V.Caja(max(0, x0 - m), max(0, y0 - m), min(b.shape[1], x1 + m), min(b.shape[0], y1 + m)))
        if len(out) >= maximo:
            break
    return out


def dibujo(gris, *, cancelacion: V.Cancelacion | None = None, es_cuerpo=None) -> Dibujo:
    """Geometría del esquema: marcos con su texto, segmentos, puntos, anillos y, si se da
    ``es_cuerpo`` (``Forma`` → bool), cuerpos de puertas de forma distintiva y rótulos."""
    cv2, np = V._cv()
    frac_gris = float(((gris >= 100) & (gris <= 210)).mean())
    foto = frac_gris > 0.5
    bc_burbujas = None
    if foto:
        # foto de papel (lapiz o boli sobre papel gris, no fondo blanco): umbral
        # adaptativo y cierre para coser los trazos rotos antes de binarizar
        # (medido: fotos de Wellesley CS 240, grises medios 0,97-1,00 frente a
        # escaneos impresos <= 0,03; paginas escaneadas de libro, 0,07-0,08,
        # con cables que la banda <128 rompe: medido en ETSETB 3.1, res. 16)
        bw = cv2.adaptiveThreshold(gris, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY, 51, 15)
        k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        # las burbujas se buscan en la banda adaptativa sin cierre: el cierre rellena
        # el hueco de los anillos pequenos (medido: img-002 e img-004 de Wellesley)
        bc_burbujas = (255 - bw).astype(np.uint8)
        gris = 255 - cv2.morphologyEx(255 - bw, cv2.MORPH_CLOSE, k5, iterations=2)
    b = (gris < 128).astype(np.uint8)
    g = _grosor(b)
    # pagina escaneada (gris medio entre 0,06 y 0,5: los impresos vectoriales dan
    # <=0,03 y las fotos a mano >=0,96): cables que la banda <128 rompe
    # (medido: ETSETB 3.1, res. 16, cable x roto en 82 px). La banda adaptativa
    # cerrada se usa solo para puntos y segmentos; marcos, cuerpos, rotulos y
    # burbujas siguen en la banda normal (el cierre funde las letras de las
    # cajas de biestable con el borde y los marcos desaparecen)
    banda_seg = None
    g_seg = g
    if not foto and frac_gris > 0.06:
        # un recuadro gris plano de un PDF vectorial (p. ej. Figura 1 de ETSETB 23ps, res. 11)
        # concentra casi todos sus píxeles grises en un único valor; un escaneo real reparte
        # el gris por el ruido del papel y el antialiasing
        grises = gris[(gris >= 100) & (gris <= 210)]
        pico_gris = int(np.bincount(grises).max()) if grises.size else 0
        if grises.size and pico_gris * 2 < int(grises.size):
            bw_s = cv2.adaptiveThreshold(gris, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                         cv2.THRESH_BINARY, 51, 15)
            banda_seg = (255 - bw_s).astype(np.uint8)  # sin cierre: soldaria un rotulo con su cable cercano (medido: subindice D1 en ETSETB 3.1)
            banda_seg = (banda_seg > 0).astype(np.uint8)
            g_seg = _grosor(banda_seg) or g
    marcos_c = _marcos(b, g)
    cuerpos: list[Cuerpo] = []
    marcos_c += [c for c in _redondos((gris < UMBRAL_FORMAS).astype(np.uint8), g)
                 if not any(o.x0 <= c.x0 and c.x1 <= o.x1 and o.y0 <= c.y0 and c.y1 <= o.y1 for o in marcos_c)]
    marcos_c += [c for c in _tuneles(b, g)
                 if not any(o.x0 <= c.x0 and c.x1 <= o.x1 and o.y0 <= c.y0 and c.y1 <= o.y1 for o in marcos_c)]
    lab, pequenas = (None, [])
    # las curvas finas de un dibujo de baja resolución (un PDF escaneado) se rompen con el
    # umbral de 128 (medido en MIT 6.004, tutorial 4): las formas se buscan con uno más alto
    bc = (gris < UMBRAL_FORMAS).astype(np.uint8)
    if bc_burbujas is None:
        bc_burbujas = bc
    puertos_pent: list[V.Caja] = []
    if es_cuerpo is not None:
        puertos_pent = _puertos_pentagonales(banda_seg if banda_seg is not None else bc, g)
        lab, pequenas = _pequenas(bc, g)
        prohibido = np.zeros_like(b)      # (no se prohíbe el interior de los marcos: el
        # recuadro de toda la figura es un marco; lo que hay dentro de un símbolo IEC son
        # letras, que ya descarta su tamaño)
        for pp in puertos_pent:
            prohibido[max(0, pp.y0):pp.y1 + 1, max(0, pp.x0):pp.x1 + 1] = 1
        # el hueco de una letra (la «D») no es una puerta: la rodea una componente pequeña
        cuerpos = _cuerpos(bc, g, _Prohibido(prohibido, lab, {k for k, _c in pequenas}), es_cuerpo, b)
        # una letra pegada a su cable con el umbral alto (medido: «B——» en MIT 6.004) se
        # busca también con el normal, si mide lo que las demás letras
        lab, pequenas = _letras_pegadas(b, g, lab, pequenas)
        # un «cuerpo» al que no le llega ningún cable por la izquierda (ni tinta pegada a su
        # fondo) es una letra con forma de puerta (la «D» de una entrada; medido: final de
        # Fa18 de ECE 2020), no una puerta: toda puerta tiene al menos una entrada
        b_ent = banda_seg if banda_seg is not None else b
        def con_entrada(cu) -> bool:
            k = cu.caja
            if cu.giro == "abajo":
                y = max(0, k.y0 - 3 * g)
                return bool(np.any(b_ent[y:max(y + 1, k.y0 - 1), max(0, k.x0):k.x1 + 1]))
            if cu.giro == "arriba":
                y = min(b_ent.shape[0], k.y1 + 3 * g)
                return bool(np.any(b_ent[min(b_ent.shape[0] - 1, k.y1 + 1):max(k.y1 + 2, y), max(0, k.x0):k.x1 + 1]))
            x = max(0, k.x0 - 3 * g)
            return bool(np.any(b_ent[max(0, k.y0):k.y1 + 1, x:max(x + 1, k.x0 - 1)]))
        if len(cuerpos) >= 2:
            cuerpos = [cu for cu in cuerpos if con_entrada(cu)]
        if foto:
            # cuerpos que solo aparecen cerrando fuerte la banda de formas (contorno a
            # mano abierto en una esquina, medido: AND final de img-006, OR final de
            # img-004): se anaden sin solapar los ya hallados y con la caja encogida un
            # trazo, para no comerse los cables al borrar el interior
            k9 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
            bc_fuerte = cv2.morphologyEx(bc, cv2.MORPH_CLOSE, k9, iterations=2)
            for cu in _cuerpos(bc_fuerte, g, _Prohibido(prohibido, lab,
                               {k for k, _c in pequenas}), es_cuerpo, b):
                k = cu.caja
                if any(k.x0 <= o.caja.x1 and o.caja.x0 <= k.x1 and k.y0 <= o.caja.y1
                       and o.caja.y0 <= k.y1 for o in cuerpos):
                    continue
                k2 = V.Caja(k.x0 + g, k.y0 + g, k.x1 - g, k.y1 - g)
                cu2 = Cuerpo(k2, cu.forma, cu.arco, cu.punta, cu.salida_alta)
                if con_entrada(cu2):
                    cuerpos.append(cu2)
    # un marco que encierra otros marcos o puertas es el recuadro de la figura, no un elemento
    marcos_c = [c for c in marcos_c
                if not any(o is not c and c.x0 <= o.x0 and o.x1 <= c.x1 and c.y0 <= o.y0 and o.y1 <= c.y1
                           for o in marcos_c)
                and not any(c.x0 <= cu.caja.x0 and cu.caja.x1 <= c.x1 and c.y0 <= cu.caja.y0
                            and cu.caja.y1 <= c.y1 for cu in cuerpos)]
    marcos = []
    sin_marcos = b.copy()
    for c in marcos_c:
        if cancelacion is not None:
            cancelacion.comprobar()
        limpio, simbolos = _limpio(gris, c, g)
        if not simbolos:
            continue                      # un hueco entre cables, sin nada dentro
        texto, conf = _texto(limpio, simbolos, cancelacion)
        # una caja con letras en varias filas o con el triángulo del reloj pegado al lado
        # izquierdo (un biestable de libro: «D» y «Q» arriba, «Q» abajo): letra a letra, por
        # filas; si no es nada de eso, se queda como estaba
        por_piezas = _texto_por_piezas(gris, c, g, cancelacion)
        if por_piezas is not None:
            texto, conf = por_piezas
        marcos.append(Marco(V.Caja(c.x0 - g, c.y0 - g, c.x1 + g, c.y1 + g), texto, conf, simbolos))
        # fuera el marco y su interior (los cables llegan hasta el borde; +2 px con g>=3 por
        # bordes en negrita de biestables vectoriales más gruesos que el trazo de los cables)
        pm = g + 2 if g >= 3 else g + 1
        sin_marcos[max(0, c.y0 - pm):c.y1 + pm + 1, max(0, c.x0 - pm):c.x1 + pm + 1] = 0
    # un cuerpo cuyo centro cae dentro de un marco ya leído (p. ej. el triángulo de reloj
    # dentro de un biestable D) no es una puerta independiente
    if marcos:
        cuerpos = [cu for cu in cuerpos
                   if not any(_dentro((cu.caja.x0 + cu.caja.x1) // 2, (cu.caja.y0 + cu.caja.y1) // 2, m.caja)
                              for m in marcos)]
    for cu in cuerpos:
        k = cu.caja
        sin_marcos[max(0, k.y0 - 1):k.y1 + 2, max(0, k.x0 - 1):k.x1 + 2] = 0
    # un anillo que se mete en un marco más de dos trazos no es una burbuja (medido: Hough
    # da un círculo de radio 24 alrededor del terminal «B» y del punto de unión de al lado
    # en UW CSE 369, y al borrarlo se borraba el punto)
    anillos = [a for a in _anillos(gris, b, g)
               if not any(m.caja.x0 + 3 * g < a[0] + a[2] and a[0] - a[2] < m.caja.x1 - 3 * g
                          and m.caja.y0 + 3 * g < a[1] + a[2] and a[1] - a[2] < m.caja.y1 - 3 * g
                          for m in marcos)
               and not any(cu.caja.x0 < a[0] < cu.caja.x1 and cu.caja.y0 < a[1] < cu.caja.y1
                           for cu in cuerpos)]
    puntos = _puntos(b, g, escaneo=banda_seg is not None)  # en la banda normal: con el trazo de la adaptativa (medido g=5) la erosion se come los puntos
    for cu in list(cuerpos):
        if cu.giro:
            continue
        bb = _burbuja_en(bc_burbujas, g, cu.punta[0], cu.punta[1], max(2 * g, cu.forma.alto // 3), cu.forma.alto // 6)
        if bb is not None and any(_dentro(bb[0], bb[1], m.caja) for m in marcos):
            bb = None                    # el círculo de un terminal «(F)», no una burbuja
        if bb is None:                   # la que ya encontró la transformada de Hough
            bb = next((a for a in anillos if abs(a[1] - cu.punta[1]) <= g
                       and cu.punta[0] - g <= a[0] - a[2] <= cu.punta[0] + 3 * g), None)
        if bb is not None:
            anillos = [a for a in anillos if not (abs(a[0] - bb[0]) <= bb[2] + g and abs(a[1] - bb[1]) <= bb[2] + g)]
            anillos.append(bb)
            continue
        alta = _salida_alta(bc_burbujas, g, cu.punta[0], cu.punta[1], max(2 * g, cu.forma.alto // 4), puntos)
        cuerpos[cuerpos.index(cu)] = Cuerpo(cu.caja, cu.forma, cu.arco, cu.punta, alta)
    # un cuerpo cuyo centro cae dentro de un marco ya leído (p. ej. el triángulo de reloj
    # dentro de un biestable D) no es una puerta independiente
    if marcos:
        cuerpos = [cu for cu in cuerpos
                   if not any(_dentro((cu.caja.x0 + cu.caja.x1) // 2, (cu.caja.y0 + cu.caja.y1) // 2, m.caja)
                              for m in marcos)]
    for cu in cuerpos:
        for bb in _burbujas_entrada(bc_burbujas, g, cu):
            if not any(abs(bb[0] - a[0]) <= bb[2] + a[2] and abs(bb[1] - a[1]) <= bb[2] + a[2] for a in anillos):
                anillos.append(bb)
    sin_seg = banda_seg.copy() if banda_seg is not None else None
    if sin_seg is not None:
        for m in marcos:
            sin_seg[max(0, m.caja.y0 - g_seg):m.caja.y1 + g_seg, max(0, m.caja.x0 - g_seg):m.caja.x1 + g_seg] = 0
        for cu in cuerpos:
            k = cu.caja
            sin_seg[max(0, k.y0 - g_seg):k.y1 + g_seg, max(0, k.x0 - g_seg):k.x1 + g_seg] = 0
    de_hough = set(anillos)
    anillos += [a for a in _burbujas_por_tamano(b, g, marcos)
                if not any(abs(a[0] - o[0]) <= 2 * g and abs(a[1] - o[1]) <= o[2] + a[2] for o in anillos)]
    for x, y, r in anillos:
        rr = r if (x, y, r) in de_hough else min(r, 3 * g)   # el radio de tamaño puede pasarse
        cv2.circle(sin_marcos, (x, y), rr + g // 2 + 1, 0, -1)
        if sin_seg is not None:
            cv2.circle(sin_seg, (x, y), rr + g_seg // 2 + 1, 0, -1)
    rotulos: list[Rotulo] = []
    if es_cuerpo is not None:
        fuera = [(k, c) for k, c in pequenas
                 if not any(_dentro((c.x0 + c.x1) // 2, (c.y0 + c.y1) // 2, m.caja) for m in marcos)
                 and not any(_dentro((c.x0 + c.x1) // 2, (c.y0 + c.y1) // 2, pp) for pp in puertos_pent)
                 and not any(_dentro((c.x0 + c.x1) // 2, (c.y0 + c.y1) // 2, cu.caja) for cu in cuerpos)
                 and not any(x - r - g <= c.x0 and c.x1 <= x + r + g
                             and y - r - g <= c.y0 and c.y1 <= y + r + g
                             for x, y, r in anillos)]
        rotulos = _rotulos(gris, g, lab, fuera, cancelacion)
        rotulos_puerto: list[Rotulo] = []
        if puertos_pent:
            # emparejar cada puerto pentagonal vacío con su rótulo adyacente (a su izquierda,
            # a su derecha o justo encima) para tratarlo como un terminal recuadrado (ETSETB 3.1/3.2)
            usados_rot: set[int] = set()
            b_puertos = banda_seg if banda_seg is not None else b
            for pp in puertos_pent:
                pw, ph = pp.x1 - pp.x0, pp.y1 - pp.y0
                ym = (pp.y0 + pp.y1) // 2
                # comprobar a qué lado del pentágono sale el cable: si entra por la izquierda
                # y no sale por la derecha es un puerto de salida (rótulo a la derecha); si
                # sale por la derecha y no entra por la izquierda es de entrada (rótulo izq./arriba)
                tira_i = b_puertos[max(0, ym - g):ym + g + 1, max(0, pp.x0 - 3 * g):max(1, pp.x0)]
                tira_d = b_puertos[max(0, ym - g):ym + g + 1, pp.x1:min(b_puertos.shape[1], pp.x1 + 3 * g)]
                cable_izq = bool(tira_i.size and tira_i.any(axis=0).mean() >= 0.50)
                cable_der = bool(tira_d.size and tira_d.any(axis=0).mean() >= 0.50)
                mejor: tuple[int, int, int] | None = None
                for ri, r in enumerate(rotulos):
                    if ri in usados_rot or not r.texto or not r.texto[0].isalpha():
                        continue
                    rx, ry = (r.caja.x0 + r.caja.x1) // 2, (r.caja.y0 + r.caja.y1) // 2
                    # a la izquierda del pentágono (misma franja vertical)
                    izq = (not (cable_izq and not cable_der)
                           and r.caja.x1 <= pp.x0 + 2 * g and pp.x0 - r.caja.x1 <= 2 * pw
                           and pp.y0 - ph // 2 <= ry <= pp.y1 + ph // 2)
                    # a la derecha del pentágono (terminales de salida, misma franja vertical)
                    der = (not (cable_der and not cable_izq)
                           and r.caja.x0 >= pp.x1 - 2 * g and r.caja.x0 - pp.x1 <= 2 * pw
                           and pp.y0 - ph // 2 <= ry <= pp.y1 + ph // 2)
                    # justo encima o debajo del pentágono (misma franja horizontal)
                    arr = (not (cable_izq and not cable_der)
                           and r.caja.y1 <= pp.y0 + 2 * g and pp.y0 - r.caja.y1 <= 2 * ph
                           and pp.x0 - pw // 2 <= rx <= pp.x1 + pw // 2)
                    abj = (not (cable_izq and not cable_der)
                           and r.caja.y0 >= pp.y1 - 2 * g and r.caja.y0 - pp.y1 <= 2 * ph
                           and pp.x0 - pw // 2 <= rx <= pp.x1 + pw // 2)
                    if izq or der or arr or abj:
                        dist = abs(rx - (pp.x0 + pp.x1) // 2) + abs(ry - (pp.y0 + pp.y1) // 2)
                        prio = (0 if (izq or arr or abj) else 1, dist, ri)
                        if mejor is None or prio < mejor:
                            mejor = prio
                if mejor is not None:
                    ri = mejor[2]
                    usados_rot.add(ri)
                    r = rotulos[ri]
                    rotulos_puerto.append(r)
                    marcos.append(Marco(pp, r.texto, r.confianza, ()))
                    sin_marcos[max(0, pp.y0 - 1):pp.y1 + 1, max(0, pp.x0 - 1):pp.x1 + 1] = 0
                    if sin_seg is not None:
                        sin_seg[max(0, pp.y0 - 1):pp.y1 + 1, max(0, pp.x0 - 1):pp.x1 + 1] = 0
            if usados_rot:
                rotulos = [r for ri, r in enumerate(rotulos) if ri not in usados_rot]
        rot_multicomp = {
            id(r) for r in rotulos
            if sum(1 for _k, _c in fuera
                   if r.caja.x0 <= (_c.x0 + _c.x1) // 2 <= r.caja.x1
                   and r.caja.y0 <= (_c.y0 + _c.y1) // 2 <= r.caja.y1) >= 2
        }
        for k, _c in fuera:
            sin_marcos[lab == k] = 0
            if sin_seg is not None:
                _cx, _cy = (_c.x0 + _c.x1) // 2, (_c.y0 + _c.y1) // 2
                _en_rotulo = any(
                    r.texto and any(ch.isalnum() for ch in r.texto)
                    and (len(r.texto) >= 4
                         or (len(r.texto) >= 2 and (r.confianza >= 30.0 or id(r) in rot_multicomp))
                         or r.confianza >= 50.0)
                    and r.caja.x0 <= _cx <= r.caja.x1 and r.caja.y0 <= _cy <= r.caja.y1
                    for r in rotulos
                ) or any(
                    r.caja.x0 <= _cx <= r.caja.x1 and r.caja.y0 <= _cy <= r.caja.y1
                    for r in rotulos_puerto
                )
                # solo borrar de la banda de segmentos las componentes que realmente forman
                # un rótulo alfanumérico (no rayas de recuadro discontinuo ni trozos de cable)
                if _en_rotulo:
                    sin_seg[cv2.dilate((lab == k).astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=2) > 0] = 0
    # un cable horizontal corto tras una burbuja (medido en UW CSE 369: g + 3) sí cuenta; un
    # tramo vertical tan corto es el arco trasero de una XOR ANSI (medido: escala 2,5)
    if sin_seg is not None:
        segs = _segmentos(sin_seg, g_seg, largo=max(g_seg + 3, 6), largo_v=max(2 * g_seg + 2, 6), anillos=anillos, puntos=puntos)
        if g_seg > g and (marcos or cuerpos):
            # en modo escaneo el borde adaptativo (g_seg) es más grueso que el trazo base (g):
            # un cable que llega a un marco o puerta puede quedar recortado justo fuera del borde;
            # si hay tinta continua en banda_seg entre el extremo y la caja, se devuelve el extremo
            # al borde de la caja (sin ensanchar la tolerancia global entre cables)
            cajas_b = [m.caja for m in marcos] + [cu.caja for cu in cuerpos]
            lim_b = 2 * g_seg + g
            nuevos_segs: list[Segmento] = []
            for sg in segs:
                x0, y0, x1, y1 = sg.x0, sg.y0, sg.x1, sg.y1
                if abs(y1 - y0) <= g_seg:
                    ym = (y0 + y1) // 2
                    for cb in cajas_b:
                        if not (cb.y0 <= ym <= cb.y1):
                            continue
                        if 0 < x0 - cb.x1 <= lim_b:
                            tira = banda_seg[max(0, ym - g):ym + g + 1, cb.x1:x0]
                            if tira.size and tira.any(axis=0).mean() >= 0.50:
                                x0 = min(x0, cb.x1 + g)
                        elif 0 < cb.x0 - x1 <= lim_b:
                            tira = banda_seg[max(0, ym - g):ym + g + 1, x1:cb.x0]
                            if tira.size and tira.any(axis=0).mean() >= 0.50:
                                x1 = max(x1, cb.x0 - g)
                elif abs(x1 - x0) <= g_seg:
                    xm = (x0 + x1) // 2
                    for cb in cajas_b:
                        if not (cb.x0 <= xm <= cb.x1):
                            continue
                        if 0 < y0 - cb.y1 <= lim_b:
                            tira = banda_seg[cb.y1:y0, max(0, xm - g):xm + g + 1]
                            if tira.size and tira.any(axis=1).mean() >= 0.50:
                                y0 = min(y0, cb.y1 + g)
                        elif 0 < cb.y0 - y1 <= lim_b:
                            tira = banda_seg[y1:cb.y0, max(0, xm - g):xm + g + 1]
                            if tira.size and tira.any(axis=1).mean() >= 0.50:
                                y1 = max(y1, cb.y0 - g)
                nuevos_segs.append(Segmento(x0, y0, x1, y1))
            segs = nuevos_segs
            # en modo escaneo, un cable horizontal muy corto entre dos cajas contiguas (p. ej.
            # DFF -> NOT a 12 px) queda comido al borrar ±g_seg de ambos bordes: si banda_seg
            # tiene tinta horizontal continua entre cb1.x1 y cb2.x0, rescatar ese tramo
            for cb1 in cajas_b:
                for cb2 in cajas_b:
                    gap = cb2.x0 - cb1.x1
                    if not (0 < gap <= 4 * g_seg):
                        continue
                    y_lo = max(cb1.y0, cb2.y0) + g_seg
                    y_hi = min(cb1.y1, cb2.y1) - g_seg
                    if y_lo >= y_hi:
                        continue
                    tira_c = banda_seg[y_lo:y_hi, cb1.x1:cb2.x0]
                    if not tira_c.size:
                        continue
                    filas_ok = np.where(tira_c.mean(axis=1) >= 0.30)[0]
                    if filas_ok.size and filas_ok.size <= 3 * g_seg and int(filas_ok[-1] - filas_ok[0]) <= 3 * g_seg:
                        yc = y_lo + int(np.median(filas_ok))
                        if not any(abs((s.y0 + s.y1) // 2 - yc) <= g_seg
                                   and s.x0 <= cb1.x1 + g_seg and s.x1 >= cb2.x0 - g_seg
                                   for s in segs if abs(s.y1 - s.y0) <= g_seg):
                            segs.append(Segmento(cb1.x1, yc, cb2.x0, yc))
            # en modo escaneo, un tramo vertical corto con vaivén de 1 px puede quedar partido por la
            # apertura vertical (largo_v=2*g_seg+2): si dos extremos horizontales alineados en x tienen
            # tinta continua vertical en sin_seg (>=90 % de filas) fuera de bordes de marcos/cuerpos,
            # rescatar ese segmento vertical
            hs = [s for s in segs if abs(s.y1 - s.y0) <= g_seg]
            vs = [s for s in segs if abs(s.x1 - s.x0) <= g_seg]
            rescatados: list[Segmento] = []
            for i_h, a in enumerate(hs):
                ya = (a.y0 + a.y1) // 2
                for b_h in hs[i_h + 1:]:
                    yb = (b_h.y0 + b_h.y1) // 2
                    y_top, y_bot = (ya, yb) if ya < yb else (yb, ya)
                    if not (2 * g_seg <= y_bot - y_top <= 12 * g_seg):
                        continue
                    for xa in (a.x0, a.x1):
                        for xb in (b_h.x0, b_h.x1):
                            if abs(xa - xb) > g_seg:
                                continue
                            xm = (xa + xb) // 2
                            if any(cb.x0 - g_seg - 2 <= xm <= cb.x1 + g_seg + 2
                                   and cb.y0 - g_seg <= y_bot and y_top <= cb.y1 + g_seg
                                   for cb in cajas_b):
                                continue
                            if any(abs((v.x0 + v.x1) // 2 - xm) <= g_seg
                                   and v.y0 <= y_top + g_seg and v.y1 >= y_bot - g_seg
                                   for v in vs + rescatados):
                                continue
                            tira_v = sin_seg[y_top:y_bot, max(0, xm - g):xm + g + 1]
                            if tira_v.size and tira_v.any(axis=1).mean() >= 0.90:
                                rescatados.append(Segmento(xm, y_top, xm, y_bot))
            segs.extend(rescatados)
    else:
        if not foto:
            # en PDFs vectoriales con tinta negra (mediana <= 15), un recuadro decorativo de
            # color claro (p. ej. marco verde/gris con intensidad >= 95) no tiene tinta negra
            # (< 60) en su vecindad 3x3; conservar esa vecindad preserva bordes suavizados de cables
            oscuros = gris[gris < 160]
            if oscuros.size and float(np.median(oscuros)) <= 15.0:
                negro_dil = cv2.dilate((gris < 60).astype(np.uint8), np.ones((3, 3), np.uint8))
                sin_marcos[(gris >= 95) & (negro_dil == 0)] = 0
        segs = _segmentos(sin_marcos, g, largo=max(g + 3, 6), largo_v=max(2 * g + 2, 6), anillos=anillos, puntos=puntos)
    constantes = _constantes(bc, segs, g) if es_cuerpo is not None else []
    if es_cuerpo is not None:
        diags = _diagonales(sin_marcos, g)
        segs += diags
        if diags:
            # los escalones horizontales/verticales de una diagonal ya cubierta por Hough
            # son fragmentos suyos: fuera (puentearían el cruce con la otra diagonal,
            # medido: UCI P2b a x4, el escalón de una diagonal tocaba la vertical de la otra)
            def _en_interior_de_diag(sg):
                mx, my = (sg.x0 + sg.x1) / 2, (sg.y0 + sg.y1) / 2
                for dg in diags:
                    dx, dy = dg.x1 - dg.x0, dg.y1 - dg.y0
                    if dx == 0 and dy == 0:
                        continue
                    tt = ((mx - dg.x0) * dx + (my - dg.y0) * dy) / (dx * dx + dy * dy)
                    if not (0.1 < tt < 0.9):
                        continue
                    dd = (mx - (dg.x0 + tt * dx)) ** 2 + (my - (dg.y0 + tt * dy)) ** 2
                    if dd <= (2 * g) ** 2:
                        return True
                return False
            segs = [sg for sg in segs if sg in diags
                    or max(sg.x1 - sg.x0, sg.y1 - sg.y0) > 6 * g
                    or not _en_interior_de_diag(sg)]
    return Dibujo(int(gris.shape[1]), int(gris.shape[0]), int(g), tuple(marcos), tuple(segs),
                  tuple(puntos), tuple(anillos), tuple(cuerpos), tuple(rotulos), tuple(constantes),
                  foto)


class _Prohibido:
    """Qué huecos no pueden ser puertas: dentro de un marco o rodeados por una componente
    pequeña (una letra)."""

    def __init__(self, mascara, lab, pequenas):
        self.m, self.lab, self.pequenas = mascara, lab, pequenas

    def __getitem__(self, yx):
        return bool(self.m[yx])

    def rodea(self, x: int, y: int) -> bool:
        return int(self.lab[y, x]) in self.pequenas
