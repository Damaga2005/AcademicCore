# SPDX-License-Identifier: MIT
"""Lectura visual local de figuras matemáticas, grafos, matrices, tablas (x,y) y sistemas dibujados en imagen (OpenCV + Tesseract, sin red).

Alcance declarado (fail-closed):
- **Triángulos dibujados** con lados y/o ángulos etiquetados (SSS, SAS, ASA/AAS):
  empareja cada etiqueta con su lado (a, b, c) o vértice opuesto (A, B, C) por geometría → ``triangulo``.
- **Rectángulos y cuadrados dibujados** (4 ángulos ≈ 90°) con sus cotas → área, perímetro y diagonal (``evaluar``).
- **Trapecios dibujados** (cuadrilátero convexo no rectangular con 3 cotas: bases y altura) → área ``((B+b)/2)*h`` (``evaluar``).
- **Polígonos regulares dibujados** (pentágono, hexágono, heptágono, octógono con lado ``L``) → área exacta simbólica (``simplificar``).
- **Círculos dibujados** con radio ``r`` o diámetro ``d`` → área exacta simbólica ``pi*(r)^2`` (``simplificar``).
- **Grafos dibujados** (≥3 nodos circulares con etiqueta y aristas con o sin peso numérico) → ``grafo`` (``dijkstra``, ``kruskal`` o ``bfs``).
- **Matrices numéricas** (2×2 a 5×5, con o sin corchetes ``[ ]`` / barras ``| |``) → ``matriz`` (``determinante``, ``inversa``, ``autovalores``, ``rango``, ``traza``).
- **Tablas (x, y)** dibujadas con columnas ``x`` e ``y`` → ``regresion``.
- **Sistemas de ecuaciones** en varias líneas (con o sin llave ``{`` dibujada) → ``resolver``.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

_NUM_RE = re.compile(
    r"^(?:[a-zA-Zαβγ]\s*=\s*)?(?P<val>[-−]?\d+(?:[.,]\d+)?)\s*(?P<deg>°|º|deg|grados?)?(?:\s*(?:cm|mm|m|dm|km|u))?$",
    re.IGNORECASE,
)
_PURE_NUM = re.compile(r"^[-−]?\d+(?:[.,]\d+)?$")
_EQ_LINE = re.compile(r"^[0-9a-zA-Z\s+\-−*/^().=,]+$")

_POLY_NAMES = {
    5: "Pentágono regular",
    6: "Hexágono regular",
    7: "Heptágono regular",
    8: "Octógono regular",
}


class FiguraMatematicaError(InfrastructureError):
    """No se pudo reconocer una figura geométrica, grafo, matriz o sistema matemático válido en la imagen."""


@dataclass(frozen=True)
class FiguraMatematica:
    tipo: str          # "triangulo", "rectangulo", "trapecio", "poligono", "circulo", "grafo", "matriz", "regresion", "sistema"
    op: str            # operación de MathLab
    entry: object      # entrada lista para math_solver.solve(op, entry)
    why: str           # explicación legible para el usuario
    avisos: tuple[str, ...]


def _centro(c: V.Caja) -> tuple[float, float]:
    return (c.x0 + c.x1) / 2.0, (c.y0 + c.y1) / 2.0


def _dist_punto_segmento(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 <= 1e-9:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def _es_rectangulo_geom(pts: list[tuple[float, float]]) -> bool:
    """Devuelve True si los 4 ángulos interiores del cuadrilátero están cerca de 90°."""
    if len(pts) != 4:
        return False
    for i in range(4):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % 4]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        n1, n2 = math.hypot(*v1), math.hypot(*v2)
        if n1 < 1e-6 or n2 < 1e-6:
            return False
        cos_a = abs((v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2))
        if cos_a > 0.22:
            return False
    return True


def _extraer_valores_ocr(palabras: list[V.PalabraOCR]) -> list[tuple[str, float, bool, V.Caja]]:
    """Extrae (prefijo_letra, valor_float, es_angulo, caja) de las palabras OCR."""
    out: list[tuple[str, float, bool, V.Caja]] = []
    usadas: set[int] = set()
    for i, w in enumerate(palabras):
        if i in usadas:
            continue
        raw = w.texto.strip().strip(",;()[]|")
        if not raw:
            continue
        pref = ""
        if re.fullmatch(r"[a-zA-Zαβγ]=?", raw) and i + 1 < len(palabras):
            idx_num = i + 1
            while idx_num < len(palabras) and palabras[idx_num].texto.strip() in ("=", ":"):
                idx_num += 1
            if idx_num < len(palabras):
                cand = palabras[idx_num].texto.strip().strip(",;")
                m2 = _NUM_RE.match(cand)
                if m2 and abs(_centro(palabras[idx_num].caja)[1] - _centro(w.caja)[1]) < max(w.caja.alto * 1.5, 28):
                    pref = raw.rstrip("=")
                    val = float(m2["val"].replace("−", "-").replace(",", "."))
                    es_ang = bool(m2["deg"])
                    out.append((pref, val, es_ang, palabras[idx_num].caja))
                    usadas.update(range(i, idx_num + 1))
                    continue
        m = _NUM_RE.match(raw)
        if m:
            if "=" in raw:
                pref = raw.split("=", 1)[0].strip()
            val = float(m["val"].replace("−", "-").replace(",", "."))
            es_ang = bool(m["deg"])
            out.append((pref, val, es_ang, w.caja))
            usadas.add(i)
    return out


def _detectar_grafo_visual(gris, binaria, texto_completo: str) -> FiguraMatematica | None:
    """Detecta un grafo dibujado con >=3 nodos circulares etiquetados y aristas (con o sin peso)."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    # Buscar contornos de círculos de nodo (tamaño medio: radio entre 14 y 75 px)
    cnts, _ = cv2.findContours(binaria, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    nodos_raw: list[tuple[float, float, float]] = []
    for cnt in cnts:
        area = float(cv2.contourArea(cnt))
        if area < 600.0 or area > (h * w) * 0.12:
            continue
        peri = float(cv2.arcLength(cnt, True))
        if peri <= 1e-6:
            continue
        circ = 4.0 * math.pi * area / (peri * peri)
        if circ < 0.78:
            continue
        (cx, cy), rad = cv2.minEnclosingCircle(cnt)
        if not (14.0 <= rad <= 75.0):
            continue
        # Evitar duplicados (borde interior y exterior del mismo círculo)
        if any(math.hypot(cx - ox, cy - oy) < max(rad, orad) * 0.9 for ox, oy, orad in nodos_raw):
            continue
        nodos_raw.append((float(cx), float(cy), float(rad)))

    if len(nodos_raw) < 3:
        return None

    # Leer la etiqueta dentro de cada círculo de nodo
    nodos: list[tuple[str, float, float, float]] = []
    for idx, (cx, cy, rad) in enumerate(nodos_raw):
        inner = max(8, int(rad * 0.72))
        x0, y0 = max(0, int(cx - inner)), max(0, int(cy - inner))
        x1, y1 = min(w, int(cx + inner)), min(h, int(cy + inner))
        rec = gris[y0:y1, x0:x1]
        if rec.size == 0:
            continue
        rec_pad = cv2.copyMakeBorder(rec, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=10, idioma="eng") or V.palabras(rec_pad, psm=7, idioma="eng")
        etiq = ""
        for pw in leidas:
            clean = re.sub(r"[^A-Za-z0-9]", "", pw.texto)
            if clean:
                etiq = clean.upper()[:2]
                break
        if not etiq:
            etiq = chr(ord("A") + idx)
        nodos.append((etiq, cx, cy, rad))

    if len(nodos) < 3:
        return None

    # Detectar aristas: comprobar si hay tinta continua a lo largo del segmento entre cada par de nodos
    sin_nodos = binaria.copy()
    for _et, cx, cy, rad in nodos:
        cv2.circle(sin_nodos, (int(cx), int(cy)), int(rad + 5), 0, -1)
    # Engrosar ligeramente las aristas para tolerar antialiasing/inclinación
    aristas_mask = cv2.dilate(sin_nodos, np.ones((5, 5), np.uint8))

    # Leer pesos numéricos sueltos fuera de los círculos y fuera de los segmentos de arista
    pares_aristas: list[tuple[int, int]] = []
    for i in range(len(nodos)):
        for j in range(i + 1, len(nodos)):
            _, x1, y1, r1 = nodos[i]
            _, x2, y2, r2 = nodos[j]
            dist = math.hypot(x2 - x1, y2 - y1)
            if dist <= r1 + r2 + 12:
                continue
            # Muestrear 25 puntos entre los bordes de ambos círculos
            ux, uy = (x2 - x1) / dist, (y2 - y1) / dist
            ax, ay = x1 + ux * (r1 + 8), y1 + uy * (r1 + 8)
            bx, by = x2 - ux * (r2 + 8), y2 - uy * (r2 + 8)
            hits = 0
            n_samples = 25
            for k in range(n_samples):
                t = k / (n_samples - 1)
                sx = int(round(ax + t * (bx - ax)))
                sy = int(round(ay + t * (by - ay)))
                if 0 <= sx < w and 0 <= sy < h and aristas_mask[sy, sx] > 0:
                    hits += 1
            if hits >= int(n_samples * 0.72):
                pares_aristas.append((i, j))

    if len(pares_aristas) < 2:
        return None

    # Borrar las líneas de arista para aislar los pesos numéricos flotantes
    solo_pesos = sin_nodos.copy()
    for i, j in pares_aristas:
        _, x1, y1, _ = nodos[i]
        _, x2, y2, _ = nodos[j]
        cv2.line(solo_pesos, (int(x1), int(y1)), (int(x2), int(y2)), 0, thickness=12)

    agrupado = cv2.dilate(solo_pesos, cv2.getStructuringElement(cv2.MORPH_RECT, (18, 6)))
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(agrupado, connectivity=8)
    pesos_ocr: list[tuple[float, float, float]] = []
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw < 6 or bh < 10 or bw > w * 0.3 or bh > h * 0.25:
            continue
        x0, y0 = max(0, x - 4), max(0, y - 4)
        x1, y1 = min(w, x + bw + 4), min(h, y + bh + 4)
        rec = gris[y0:y1, x0:x1]
        rec_pad = cv2.copyMakeBorder(rec, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            s = pw.texto.strip().strip(",;")
            if _PURE_NUM.fullmatch(s):
                val = float(s.replace("−", "-").replace(",", "."))
                if val > 0:
                    pesos_ocr.append(((x0 + x1) / 2.0, (y0 + y1) / 2.0, val))
                break

    # Asociar cada peso a su arista más cercana
    aristas_out: list[list[object]] = []
    con_peso = 0
    for i, j in pares_aristas:
        u, x1, y1, _ = nodos[i]
        v, x2, y2, _ = nodos[j]
        mejor_p = None
        mejor_d = 75.0
        for px, py, val in pesos_ocr:
            d = _dist_punto_segmento(px, py, x1, y1, x2, y2)
            if d < mejor_d:
                mejor_d = d
                mejor_p = val
        if mejor_p is not None:
            w_val: int | float = int(mejor_p) if mejor_p == int(mejor_p) else mejor_p
            aristas_out.append([u, v, w_val])
            con_peso += 1
        else:
            aristas_out.append([u, v])

    low = texto_completo.lower()
    origen = sorted(n[0] for n in nodos)[0]
    if con_peso == len(aristas_out) and con_peso > 0:
        if "kruskal" in low or "mínimo" in low or "minimo" in low or "árbol" in low or "arbol" in low:
            entry: dict[str, object] = {"calculo": "kruskal", "aristas": aristas_out}
            desc = "árbol mínimo (Kruskal)"
        else:
            entry = {"calculo": "dijkstra", "origen": origen, "aristas": aristas_out}
            desc = f"caminos más cortos desde {origen} (Dijkstra)"
    else:
        entry = {"calculo": "bfs", "origen": origen, "aristas": [[a[0], a[1]] for a in aristas_out]}
        desc = f"recorrido en anchura desde {origen} (BFS)"

    return FiguraMatematica(
        tipo="grafo",
        op="grafo",
        entry=entry,
        why=f"Grafo reconocido desde foto ({len(nodos)} nodos, {len(aristas_out)} aristas): {desc}",
        avisos=("Grafo reconocido automáticamente desde imagen: revisa nodos, aristas y pesos antes de resolver.",),
    )


def _detectar_forma_principal(binaria, cajas_texto: list[V.Caja]):
    """Devuelve ('triangulo'|'rectangulo'|'trapecio'|'poligono'|'circulo', datos_geom, contorno) o None."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    sin_txt = binaria.copy()
    for c in cajas_texto:
        sin_txt[max(0, c.y0 - 4) : min(h, c.y1 + 4), max(0, c.x0 - 4) : min(w, c.x1 + 4)] = 0
    sin_txt = cv2.morphologyEx(sin_txt, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cnts, _ = cv2.findContours(sin_txt, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    area_img = h * w
    mejor = None
    mejor_area = 0.0
    for cnt in cnts:
        area = float(cv2.contourArea(cnt))
        if area < max(1200.0, area_img * 0.01) or area > area_img * 0.85:
            continue
        if area > mejor_area:
            mejor_area = area
            mejor = cnt
    if mejor is None:
        return None
    peri = float(cv2.arcLength(mejor, True))
    if peri <= 1e-6:
        return None
    circularity = 4.0 * math.pi * mejor_area / (peri * peri)
    approx = cv2.approxPolyDP(mejor, 0.01 * peri, True)
    pts = [(float(pt[0][0]), float(pt[0][1])) for pt in approx]
    if len(pts) == 3:
        return ("triangulo", pts, mejor)
    if len(pts) == 4 and cv2.isContourConvex(approx):
        if _es_rectangulo_geom(pts):
            return ("rectangulo", pts, mejor)
        return ("trapecio", pts, mejor)
    if 5 <= len(pts) <= 8 and cv2.isContourConvex(approx):
        return ("poligono", pts, mejor)
    if circularity >= 0.78:
        (cx, cy), rad = cv2.minEnclosingCircle(mejor)
        return ("circulo", (float(cx), float(cy), float(rad)), mejor)
    return None


def _leer_etiquetas_recortadas(gris, binaria, contorno) -> list[V.PalabraOCR]:
    """Borra el trazo de la figura geométrica y lee cada cota/etiqueta suelta con Tesseract psm=7."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    solo_txt = binaria.copy()
    cv2.drawContours(solo_txt, [contorno], -1, 0, thickness=12)
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (55, 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 55))
    rectas = cv2.bitwise_or(cv2.morphologyEx(solo_txt, cv2.MORPH_OPEN, kh), cv2.morphologyEx(solo_txt, cv2.MORPH_OPEN, kv))
    solo_txt = cv2.bitwise_and(solo_txt, cv2.bitwise_not(cv2.dilate(rectas, np.ones((5, 5), np.uint8))))
    agrupado = cv2.dilate(solo_txt, cv2.getStructuringElement(cv2.MORPH_RECT, (22, 6)))
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(agrupado, connectivity=8)
    palabras: list[V.PalabraOCR] = []
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw < 8 or bh < 10 or bw > w * 0.6 or bh > h * 0.4:
            continue
        x0, y0 = max(0, x - 4), max(0, y - 4)
        x1, y1 = min(w, x + bw + 4), min(h, y + bh + 4)
        rec = gris[y0:y1, x0:x1]
        rec_pad = cv2.copyMakeBorder(rec, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng")
        if not leidas:
            leidas = V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            palabras.append(V.PalabraOCR(pw.texto, V.Caja(x0, y0, x1, y1), pw.confianza, pw.linea))
    return palabras


def _leer_matriz_visual(gris, binaria, palabras: list[V.PalabraOCR], texto_completo: str) -> FiguraMatematica | None:
    """Detecta una matriz numérica (2×2 a 5×5), con o sin corchetes/barras, agrupando cifras por filas Y."""
    cv2, np = V._cv()

    def _extraer_grid(words: list[V.PalabraOCR]):
        nums: list[tuple[float, float, str]] = []
        for w in words:
            s = w.texto.strip().strip("[]()|,;")
            s = re.sub(r"^[lI](?=\d)", "1", s)
            if _PURE_NUM.fullmatch(s):
                cx, cy = _centro(w.caja)
                nums.append((cy, cx, s.replace("−", "-").replace(",", ".")))
        if len(nums) < 4:
            return None
        nums.sort(key=lambda t: t[0])
        filas_raw: list[list[tuple[float, float, str]]] = []
        for item in nums:
            if not filas_raw or abs(item[0] - filas_raw[-1][0][0]) > 24.0:
                filas_raw.append([item])
            else:
                filas_raw[-1].append(item)
        filas_validas = [sorted(f, key=lambda t: t[1]) for f in filas_raw if len(f) >= 2]
        if len(filas_validas) < 2:
            return None
        n_cols = len(filas_validas[0])
        if not (2 <= n_cols <= 5 and all(len(f) == n_cols for f in filas_validas)):
            return None
        return [[int(v) if re.fullmatch(r"-?\d+", v) else v for _y, _x, v in fila] for fila in filas_validas]

    matriz = _extraer_grid(palabras)
    if matriz is None:
        # Borrar barras verticales largas de corchetes [ ] o determinante | | y re-leer celdas
        h, w = binaria.shape[:2]
        kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(45, h // 5)))
        barras = cv2.dilate(cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kv), np.ones((7, 7), np.uint8))
        limpia = gris.copy()
        limpia[barras > 0] = 255
        palabras2 = V.palabras(limpia, psm=11, idioma="eng")
        matriz = _extraer_grid(palabras2)
        if matriz is None:
            return None

    n_cols = len(matriz[0])
    low = texto_completo.lower()
    if "autovalor" in low or "propio" in low:
        calculo = "autovalores"
    elif "inversa" in low:
        calculo = "inversa"
    elif "rango" in low:
        calculo = "rango"
    elif "traza" in low:
        calculo = "traza"
    elif "traspuesta" in low or "transpuesta" in low:
        calculo = "traspuesta"
    else:
        calculo = "determinante" if len(matriz) == n_cols else "rango"
    return FiguraMatematica(
        tipo="matriz",
        op="matriz",
        entry={"calculo": calculo, "matriz": matriz},
        why=f"Matriz {len(matriz)}×{n_cols} reconocida desde foto ({calculo})",
        avisos=("Matriz reconocida automáticamente desde imagen: revisa los elementos antes de resolver.",),
    )


def _leer_celdas_sin_lineas(gris, binaria) -> list[V.PalabraOCR]:
    """Borra líneas largas horizontales/verticales de tabla y lee cada celda suelta con psm=7/10."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(45, w // 6), 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(45, h // 6)))
    lineas = cv2.bitwise_or(cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kh), cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kv))
    solo_txt = cv2.bitwise_and(binaria, cv2.bitwise_not(cv2.dilate(lineas, np.ones((5, 5), np.uint8))))
    agrupado = cv2.dilate(solo_txt, cv2.getStructuringElement(cv2.MORPH_RECT, (14, 6)))
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(agrupado, connectivity=8)
    if n_lab > 40:
        return []
    palabras: list[V.PalabraOCR] = []
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw < 6 or bh < 10 or bw > w * 0.45 or bh > h * 0.25:
            continue
        x0, y0 = max(0, x - 4), max(0, y - 4)
        x1, y1 = min(w, x + bw + 4), min(h, y + bh + 4)
        rec = gris[y0:y1, x0:x1]
        rec_pad = cv2.copyMakeBorder(rec, 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            palabras.append(V.PalabraOCR(pw.texto, V.Caja(x0, y0, x1, y1), pw.confianza, pw.linea))
    return palabras


def _leer_tabla_regresion(gris, binaria, palabras: list[V.PalabraOCR], texto_completo: str) -> FiguraMatematica | None:
    """Detecta una tabla de pares (x, y) con cabecera x / y para regresión lineal."""
    def _intentar(words: list[V.PalabraOCR]) -> FiguraMatematica | None:
        x_hdr = [w for w in words if w.texto.strip().lower() in ("x", "xx", "xi", "x_i")]
        y_hdr = [w for w in words if w.texto.strip().lower() in ("y", "yy", "yi", "y_i")]
        if not x_hdr or not y_hdr:
            return None
        xh, yh = x_hdr[0], y_hdr[0]
        xcx, xcy = _centro(xh.caja)
        ycx, ycy = _centro(yh.caja)
        if abs(xcy - ycy) > 30 or abs(xcx - ycx) < 25:
            return None
        xs: list[tuple[float, float]] = []
        ys: list[tuple[float, float]] = []
        for w in words:
            s = w.texto.strip().strip("|,;()")
            if not _PURE_NUM.fullmatch(s):
                continue
            cx, cy = _centro(w.caja)
            if cy <= max(xcy, ycy) + 10:
                continue
            val = float(s.replace("−", "-").replace(",", "."))
            if abs(cx - xcx) < abs(cx - ycx) and abs(cx - xcx) < 85:
                xs.append((cy, val))
            elif abs(cx - ycx) < 85:
                ys.append((cy, val))
        xs.sort(key=lambda t: t[0])
        ys.sort(key=lambda t: t[0])
        if len(xs) >= 3 and len(xs) == len(ys):
            x_vals = [int(v) if v == int(v) else v for _y, v in xs]
            y_vals = [int(v) if v == int(v) else v for _y, v in ys]
            return FiguraMatematica(
                tipo="regresion",
                op="regresion",
                entry={"x": x_vals, "y": y_vals},
                why=f"Tabla (x, y) de {len(x_vals)} puntos reconocida desde foto: recta de regresión",
                avisos=("Datos (x, y) reconocidos desde imagen: comprueba los valores antes de resolver.",),
            )
        return None

    res = _intentar(palabras)
    if res is not None:
        return res
    if len(palabras) < 6:
        celdas = _leer_celdas_sin_lineas(gris, binaria)
        if celdas:
            return _intentar(celdas)
    return None


def _leer_sistema_visual(gris) -> FiguraMatematica | None:
    """Detecta un sistema de >=2 ecuaciones en líneas separadas (con o sin llave '{')."""
    palabras = V.palabras(gris, psm=6, idioma="eng")
    if not palabras:
        return None
    por_linea: dict[int, list[V.PalabraOCR]] = {}
    for w in palabras:
        por_linea.setdefault(w.linea, []).append(w)
    eqs: list[str] = []
    for linea_id in sorted(por_linea):
        ws = sorted(por_linea[linea_id], key=lambda item: item.caja.x0)
        raw = " ".join(w.texto for w in ws)
        line = raw.strip().lstrip("{([|").rstrip("})],;")
        line = line.replace("−", "-").replace("—", "-")
        if "=" not in line or not any(ch in line for ch in "xyzXYZ"):
            continue
        if not _EQ_LINE.fullmatch(line):
            continue
        norm = re.sub(r"(\d)\s*([a-zA-Z])", r"\1*\2", line)
        eqs.append(norm)
    if len(eqs) >= 2:
        return FiguraMatematica(
            tipo="sistema",
            op="resolver",
            entry={"ecuaciones": eqs},
            why=f"Sistema de {len(eqs)} ecuaciones reconocido desde foto",
            avisos=("Sistema reconocido automáticamente desde imagen: revisa signos y coeficientes.",),
        )
    return None


def leer_figura_imagen(datos: bytes) -> FiguraMatematica:
    """Reconoce una figura geométrica, grafo, matriz, tabla (x,y) o sistema dibujado desde una imagen."""
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise FiguraMatematicaError("la imagen está vacía")
    if V.tesseract() is None:
        raise FiguraMatematicaError("OCR no disponible: instala Tesseract para leer figuras en foto")

    gris = _normalizar_sombras(V.cargar(bytes(datos)))
    binaria = V.tinta(gris)
    palabras = V.palabras(gris, psm=11, idioma="eng")
    texto_all = " ".join(w.texto for w in palabras)
    valores = _extraer_valores_ocr(palabras)
    cajas_texto = [w.caja for w in palabras if any(ch.isalnum() for ch in w.texto)]

    # 1. Grafo con >=3 nodos circulares conectados por aristas
    if (grafo := _detectar_grafo_visual(gris, binaria, texto_all)) is not None:
        return grafo

    # 2. Tabla de regresión (x, y)
    if (reg := _leer_tabla_regresion(gris, binaria, palabras, texto_all)) is not None:
        return reg

    # 2b. Diagrama de Venn visual (2 círculos solapados + números en L, M, R, sin requerir palabra clave)
    if (venn_v := _leer_venn_visual(gris, binaria)) is not None:
        return venn_v

    # 2c. Cubo/ortoedro isométrico visual (silueta hexagonal con aristas 3D interiores + cotas)
    if (sol_v := _leer_solido_3d_visual(gris, binaria, palabras)) is not None:
        return sol_v

    # 3. Figura geométrica principal (triángulo, rectángulo/cuadrado, trapecio, polígono regular, círculo)
    forma = _detectar_forma_principal(binaria, cajas_texto)
    if forma is not None:
        kind, geom, contorno = forma
        necesita_recorte = (
            not valores
            or (kind == "triangulo" and len(valores) < 3)
            or (kind == "rectangulo" and len(valores) < 2)
            or (kind == "trapecio" and len(valores) < 3)
        )
        if necesita_recorte:
            recortadas = _leer_etiquetas_recortadas(gris, binaria, contorno)
            if recortadas:
                palabras = [*palabras, *recortadas]
                texto_all = " ".join(w.texto for w in palabras)
                valores = _extraer_valores_ocr(palabras)
        if kind == "triangulo":
            A_pt, B_pt, C_pt = geom
            lados = [("a", B_pt, C_pt), ("b", C_pt, A_pt), ("c", A_pt, B_pt)]
            verts = [("A", A_pt), ("B", B_pt), ("C", C_pt)]
            entry: dict[str, object] = {}
            for pref, val, es_ang, caja in valores:
                if val <= 0:
                    continue
                px, py = _centro(caja)
                if es_ang or pref in ("A", "B", "C", "α", "β", "γ"):
                    if val >= 180:
                        continue
                    vname = pref if pref in ("A", "B", "C") else min(verts, key=lambda v: math.hypot(px - v[1][0], py - v[1][1]))[0]
                    entry.setdefault(vname, val)
                else:
                    lname = pref if pref in ("a", "b", "c") else min(lados, key=lambda s: _dist_punto_segmento(px, py, s[1][0], s[1][1], s[2][0], s[2][1]))[0]
                    entry.setdefault(lname, val)
            if len(entry) >= 3 and any(k in entry for k in ("a", "b", "c")):
                desc = ", ".join(f"{k} = {v:g}" + ("°" if k.isupper() else "") for k, v in entry.items())
                return FiguraMatematica(
                    tipo="triangulo",
                    op="triangulo",
                    entry=entry,
                    why=f"Triángulo reconocido desde foto ({desc}): lados, ángulos, perímetro y área",
                    avisos=("Figura reconocida automáticamente desde imagen: revisa las cotas antes de resolver.",),
                )
        elif kind == "rectangulo":
            lados_val = [val for _p, val, es_ang, _c in valores if not es_ang and val > 0]
            if len(lados_val) >= 1:
                b = lados_val[0]
                h_val = lados_val[1] if len(lados_val) >= 2 else b
                bs = str(int(b)) if b == int(b) else f"{b:g}"
                hs = str(int(h_val)) if h_val == int(h_val) else f"{h_val:g}"
                perim = 2 * (b + h_val)
                diag = math.hypot(b, h_val)
                nombre = "Cuadrado" if b == h_val else "Rectángulo"
                return FiguraMatematica(
                    tipo="rectangulo",
                    op="evaluar",
                    entry=f"{bs}*{hs}",
                    why=f"{nombre} reconocido desde foto ({bs} × {hs}): área = {bs}·{hs} (perímetro = {perim:g}, diagonal ≈ {diag:.4g})",
                    avisos=("Figura reconocida automáticamente desde imagen: revisa las cotas.",),
                )
        elif kind == "trapecio":
            # Buscar bases B, b y altura h (por prefijo o por posición vertical)
            pref_map = {p.lower(): v for p, v, ang, _c in valores if not ang and v > 0 and p}
            h_val = pref_map.get("h")
            otros = [v for p, v, ang, _c in valores if not ang and v > 0 and p.lower() != "h"]
            if h_val is not None and len(otros) >= 2:
                B_val, b_val = max(otros[:2]), min(otros[:2])
                Bs = str(int(B_val)) if B_val == int(B_val) else f"{B_val:g}"
                bs = str(int(b_val)) if b_val == int(b_val) else f"{b_val:g}"
                hs = str(int(h_val)) if h_val == int(h_val) else f"{h_val:g}"
                return FiguraMatematica(
                    tipo="trapecio",
                    op="evaluar",
                    entry=f"(({Bs}+{bs})/2)*{hs}",
                    why=f"Trapecio reconocido desde foto (bases {Bs} y {bs}, altura h = {hs}): área = (B+b)·h/2",
                    avisos=("Figura reconocida automáticamente desde imagen: revisa bases y altura.",),
                )
        elif kind == "poligono":
            n_lados = len(geom)
            lados_val = [val for _p, val, es_ang, _c in valores if not es_ang and val > 0]
            if lados_val:
                L = lados_val[0]
                Ls = str(int(L)) if L == int(L) else f"{L:g}"
                nombre = _POLY_NAMES.get(n_lados, f"Polígono regular de {n_lados} lados")
                return FiguraMatematica(
                    tipo="poligono",
                    op="simplificar",
                    entry=f"{n_lados}*({Ls})^2/(4*tan(pi/{n_lados}))",
                    why=f"{nombre} reconocido desde foto (lado L = {Ls}): área exacta y perímetro = {n_lados * L:g}",
                    avisos=("Figura reconocida automáticamente desde imagen: revisa el lado.",),
                )
        elif kind == "circulo":
            nums_pos = [(pref.lower(), val) for pref, val, es_ang, _c in valores if not es_ang and val > 0]
            if nums_pos:
                pref, val = nums_pos[0]
                es_diam = pref == "d" or "diam" in texto_all.lower()
                r = val / 2.0 if es_diam else val
                rs = str(int(r)) if r == int(r) else f"{r:g}"
                return FiguraMatematica(
                    tipo="circulo",
                    op="simplificar",
                    entry=f"pi*({rs})^2",
                    why=f"Círculo reconocido desde foto (radio r = {rs}): área = π·r² y longitud = 2π·{rs}",
                    avisos=("Figura reconocida automáticamente desde imagen: revisa radio/diámetro.",),
                )

    # 4. Matriz numérica (con o sin corchetes)
    if (mat := _leer_matriz_visual(gris, binaria, palabras, texto_all)) is not None:
        return mat

    # 5. Sistema de ecuaciones en varias líneas
    if (sis := _leer_sistema_visual(gris)) is not None:
        return sis

    # 6. Sólidos 3D, diagramas de Venn y áreas entre dos curvas desde cotas/texto OCR
    if (extra := _leer_solido_venn_o_area(texto_all)) is not None:
        return extra

    raise FiguraMatematicaError("no se reconoció una figura geométrica con cotas suficientes, grafo, matriz ni sistema en la imagen")


def _normalizar_sombras(gris):
    """Corrige perspectiva de papel, sombras diagonales y borrosidad leve sin alterar imágenes digitales limpias."""
    cv2, np = V._cv()
    h, w = gris.shape[:2]
    out = gris

    # 1) Corrección de sombras / iluminación desigual
    fondo = cv2.morphologyEx(out, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)))
    fondo = cv2.GaussianBlur(fondo, (31, 31), 0)
    p5, p95 = float(np.percentile(fondo, 5)), float(np.percentile(fondo, 95))
    if p95 - p5 >= 28.0:
        out = cv2.divide(out, np.maximum(fondo, 1), scale=255)

    # 2) Enfoque suave (unsharp mask) solo si la imagen tiene borrosidad apreciable (Laplaciano bajo pero con tinta)
    lap_var = float(cv2.Laplacian(out, cv2.CV_64F).var())
    if 15.0 < lap_var < 260.0:
        suave = cv2.GaussianBlur(out, (0, 0), 2.0)
        out = cv2.addWeighted(out, 1.65, suave, -0.65, 0)
    return out


def _punto_en_elipse(px: float, py: float, elipse: tuple[float, float, float, float, float]) -> bool:
    """Devuelve True si (px, py) cae dentro de la elipse (cx, cy, rx, ry, ang_deg)."""
    cx, cy, rx, ry, ang_deg = elipse
    th = math.radians(ang_deg)
    dx, dy = px - cx, py - cy
    ux = dx * math.cos(th) + dy * math.sin(th)
    uy = -dx * math.sin(th) + dy * math.cos(th)
    return (ux / max(1.0, rx)) ** 2 + (uy / max(1.0, ry)) ** 2 < 0.94


def _detectar_elipses_venn(gris, binaria) -> list[tuple[float, float, float, float, float]]:
    """Detecta elipses no circulares solapadas (diagramas de Venn elípticos) mediante reconstrucción de
    regiones interiores y fitEllipse sobre contornos."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    min_axis = max(24.0, min(h, w) * 0.08)
    max_axis = max(h, w) * 0.48

    # 1) Cuando 2 elipses se cruzan, forman 3 regiones interiores cerradas (L, M, R):
    # unir cada región lateral con la central reconstruye las 2 elipses completas con exactitud.
    bin_cerrada = cv2.dilate(binaria, np.ones((3, 3), np.uint8))
    inv = np.where(bin_cerrada == 0, 255, 0).astype(np.uint8)
    n_reg, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    fondo_lbl = int(labels[0, 0])
    interiores: list[tuple[int, int, float, float]] = []
    for lbl in range(1, n_reg):
        if lbl == fondo_lbl:
            continue
        rx = int(stats[lbl, cv2.CC_STAT_LEFT])
        ry = int(stats[lbl, cv2.CC_STAT_TOP])
        rw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        rh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        ra = int(stats[lbl, cv2.CC_STAT_AREA])
        if rx <= 1 or ry <= 1 or rx + rw >= w - 1 or ry + rh >= h - 1:
            continue
        if ra >= h * w * 0.015:
            interiores.append((lbl, ra, rx + 0.5 * rw, ry + 0.5 * rh))
    if len(interiores) == 3:
        interiores.sort(key=lambda t: t[2])
        lbl_l, lbl_m, lbl_r = interiores[0][0], interiores[1][0], interiores[2][0]
        reconstruidas: list[tuple[float, float, float, float, float]] = []
        for side_lbl in (lbl_l, lbl_r):
            m_union = np.where((labels == side_lbl) | (labels == lbl_m), 255, 0).astype(np.uint8)
            cnts, _ = cv2.findContours(m_union, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            if not cnts:
                continue
            hull = cv2.convexHull(np.vstack(cnts))
            if len(hull) < 5:
                continue
            (ecx, ecy), (ew, eh), eang = cv2.fitEllipse(hull)
            erx, ery = 0.5 * ew, 0.5 * eh
            if min(erx, ery) >= min_axis and max(erx, ery) <= max_axis and max(erx, ery) / max(1.0, min(erx, ery)) <= 3.2:
                if 0.85 <= cv2.contourArea(hull) / max(1.0, math.pi * erx * ery) <= 1.15:
                    reconstruidas.append((float(ecx), float(ecy), float(erx), float(ery), float(eang)))
        if len(reconstruidas) == 2:
            return reconstruidas

    # 2) Respaldo general por contornos elípticos cerrados
    contornos, _ = cv2.findContours(binaria, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    candidatas: list[tuple[float, float, float, float, float]] = []
    for c in contornos:
        if len(c) < 35:
            continue
        area_c = cv2.contourArea(c)
        if area_c < math.pi * min_axis * min_axis * 0.7:
            continue
        (cx, cy), (w_e, h_e), ang = cv2.fitEllipse(c)
        rx, ry = 0.5 * w_e, 0.5 * h_e
        if min(rx, ry) < min_axis or max(rx, ry) > max_axis:
            continue
        if max(rx, ry) / max(1.0, min(rx, ry)) > 3.2:
            continue
        area_e = math.pi * rx * ry
        if not (0.82 <= area_c / max(1.0, area_e) <= 1.18):
            continue
        if any(math.hypot(cx - ox, cy - oy) < 0.25 * min(rx, ry, orx, ory) and abs(rx - orx) < 18 and abs(ry - ory) < 18 for ox, oy, orx, ory, _a in candidatas):
            continue
        candidatas.append((float(cx), float(cy), float(rx), float(ry), float(ang)))
    if len(candidatas) < 2:
        return []
    grupo = [candidatas[0]]
    restantes = candidatas[1:]
    cambio = True
    while cambio and len(grupo) < 12:
        cambio = False
        for e in list(restantes):
            cx, cy, rx, ry, _a = e
            rm = max(rx, ry)
            if any(0.20 * min(rm, max(grx, gry)) < math.hypot(cx - gx, cy - gy) < 0.98 * (rm + max(grx, gry)) for gx, gy, grx, gry, _ga in grupo):
                grupo.append(e)
                restantes.remove(e)
                cambio = True
                if len(grupo) >= 12:
                    break
    return grupo if len(grupo) >= 2 else []


def _leer_venn_visual(gris, binaria) -> FiguraMatematica | None:
    """Detecta visualmente diagramas de Venn de 2 hasta 12 conjuntos (círculos o elipses no circulares,
    sin palabra clave) y lee los cardinales numéricos de sus regiones disjuntas."""
    cv2, np = V._cv()
    h, w = gris.shape[:2]
    blur = cv2.GaussianBlur(gris, (5, 5), 1.2)
    min_r = max(22, min(h, w) // 10)
    max_r = int(min(h, w) * 0.45)
    circles = cv2.HoughCircles(
        blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(20, min_r // 2),
        param1=100,
        param2=32,
        minRadius=min_r,
        maxRadius=max_r,
    )
    grupo_elipses: list[tuple[float, float, float, float, float]] = []
    if circles is not None and len(circles[0]) >= 2:
        bin_dil = cv2.dilate(binaria, np.ones((7, 7), np.uint8))

        def _es_circulo_real(cx: float, cy: float, r: float) -> bool:
            hits = 0
            for k_ang in range(36):
                a = 2.0 * math.pi * k_ang / 36.0
                px, py = int(round(cx + r * math.cos(a))), int(round(cy + r * math.sin(a)))
                if 0 <= px < w and 0 <= py < h and bin_dil[py, px] > 0:
                    hits += 1
            return hits >= 22  # >= 61 % del perímetro real sobre tinta (descarta arcos de elipses 2:1)

        # Filtrar hasta 12 círculos reales distintos de radio similar que formen un grafo conexo de solapes
        crudos = [(float(c[0]), float(c[1]), float(c[2])) for c in circles[0][:32] if _es_circulo_real(float(c[0]), float(c[1]), float(c[2]))]
        r_ref = crudos[0][2] if crudos else 0.0
        unicos: list[tuple[float, float, float]] = []
        for x, y, r in crudos:
            if max(r, r_ref) / max(1.0, min(r, r_ref)) > 1.22:
                continue
            if any(math.hypot(x - ux, y - uy) < 0.55 * min(r, ur) for ux, uy, ur in unicos):
                continue
            unicos.append((x, y, r))
            if len(unicos) >= 12:
                break
        if len(unicos) >= 2:
            grupo_c = [unicos[0]]
            restantes = unicos[1:]
            cambio = True
            while cambio and len(grupo_c) < 12:
                cambio = False
                for c in list(restantes):
                    x, y, r = c
                    if any(0.30 * min(r, gr) < math.hypot(x - gx, y - gy) < 0.96 * (r + gr) for gx, gy, gr in grupo_c):
                        grupo_c.append(c)
                        restantes.remove(c)
                        cambio = True
                        if len(grupo_c) >= 12:
                            break
            if len(grupo_c) >= 2:
                grupo_elipses = [(x, y, r, r, 0.0) for x, y, r in grupo_c]

    # Si HoughCircles no encontró >=2 círculos:
    # 1) Para 3+ elipses no circulares con intersecciones múltiples (>=4 regiones interiores), leer regiones limpias directamente
    # 2) Para 2 elipses no circulares (3 regiones interiores), reconstruir las 2 elipses completas
    if len(grupo_elipses) < 2:
        if (multi_v := _leer_venn_regiones_curvas(gris, binaria)) is not None:
            return multi_v
        grupo_elipses = _detectar_elipses_venn(gris, binaria)
    k = len(grupo_elipses)
    if k < 2:
        return None

    # Borrar todas las elipses/circunferencias detectadas
    limpia = gris.copy()
    for gx, gy, grx, gry, gang in grupo_elipses:
        cv2.ellipse(
            limpia,
            (int(round(gx)), int(round(gy))),
            (int(round(grx)), int(round(gry))),
            gang,
            0.0,
            360.0,
            255,
            thickness=14,
        )

    # Caso clásico de 2 círculos horizontales: recorte dirigido en L, M, R (máxima precisión para 1 dígito)
    if k == 2 and all(abs(e[2] - e[3]) < 0.15 * max(e[2], e[3]) for e in grupo_elipses):
        (x1, y1, r1, _, _), (x2, y2, r2, _, _) = sorted(grupo_elipses, key=lambda c: c[0])
        if abs(y1 - y2) < 0.45 * max(r1, r2):
            dist = math.hypot(x2 - x1, y2 - y1)
            half_box_x = max(18, min(int(min(r1, r2) * 0.36), int(dist * 0.42)))
            half_box_y = max(28, int(min(r1, r2) * 0.42))
            centros_reg = {
                "L": (x1 - 0.35 * r1, y1),
                "M": (0.5 * (x1 + x2), 0.5 * (y1 + y2)),
                "R": (x2 + 0.35 * r2, y2),
            }
            regiones2: dict[str, int] = {}
            for key, (rx, ry) in centros_reg.items():
                x0, y0 = max(0, int(rx - half_box_x)), max(0, int(ry - half_box_y))
                x1b, y1b = min(w, int(rx + half_box_x)), min(h, int(ry + half_box_y))
                rec = limpia[y0:y1b, x0:x1b]
                if rec.size == 0:
                    continue
                rec_pad = cv2.copyMakeBorder(rec, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
                leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
                for pw in leidas:
                    s = pw.texto.strip().strip(".,;:")
                    if re.fullmatch(r"\d+", s):
                        regiones2[key] = int(s)
                        break
            if set(regiones2) == {"L", "M", "R"}:
                L_val, M_val, R_val = regiones2["L"], regiones2["M"], regiones2["R"]
                return FiguraMatematica(
                    tipo="venn",
                    op="evaluar",
                    entry=f"{L_val}+{M_val}+{R_val}",
                    why=f"Diagrama de Venn visual (2 conjuntos: solo A={L_val}, A∩B={M_val}, solo B={R_val}): |A∪B|={L_val + M_val + R_val}",
                    avisos=("Diagrama de Venn reconocido visualmente desde imagen: revisa los cardinales.",),
                )

    # Caso general de 2 a 12 conjuntos (círculos o elipses): detectar cada número y clasificarlo por máscara de bits
    bin_limpia = V.tinta(limpia)
    agrupado = cv2.dilate(bin_limpia, cv2.getStructuringElement(cv2.MORPH_RECT, (14, 6)))
    n_lab, _lbl, stats, _ = cv2.connectedComponentsWithStats(agrupado, connectivity=8)
    por_mascara: dict[int, int] = {}
    for idx in range(1, n_lab):
        bx = int(stats[idx, cv2.CC_STAT_LEFT])
        by = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        if bw < 6 or bh < 10 or bw > w * 0.35 or bh > h * 0.25:
            continue
        cx, cy = bx + 0.5 * bw, by + 0.5 * bh
        mask_bits = 0
        for ci, elip in enumerate(grupo_elipses):
            if _punto_en_elipse(cx, cy, elip):
                mask_bits |= 1 << ci
        if mask_bits == 0:
            continue
        x0, y0 = max(0, bx - 4), max(0, by - 4)
        x1b, y1b = min(w, bx + bw + 4), min(h, by + bh + 4)
        rec_pad = cv2.copyMakeBorder(limpia[y0:y1b, x0:x1b], 18, 18, 18, 18, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            s = pw.texto.strip().strip(".,;:")
            if re.fullmatch(r"\d+", s):
                por_mascara.setdefault(mask_bits, int(s))
                break
    if len(por_mascara) < max(3, k):
        return _leer_venn_regiones_curvas(gris, binaria)
    vals_orden = [por_mascara[m] for m in sorted(por_mascara)]
    total = sum(vals_orden)
    expr = "+".join(str(v) for v in vals_orden)
    return FiguraMatematica(
        tipo="venn",
        op="evaluar",
        entry=expr,
        why=f"Diagrama de Venn visual de {k} conjuntos ({len(vals_orden)} regiones disjuntas): unión total = {total}",
        avisos=("Diagrama de Venn reconocido visualmente desde imagen: revisa los cardinales de cada región.",),
    )


def _leer_venn_regiones_curvas(gris, binaria) -> FiguraMatematica | None:
    """Lee diagramas de Venn de 3+ elipses no circulares con intersecciones múltiples directamente
    por sus regiones interiores cerradas (descartando tablas con líneas rectas largas)."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    # Descartar tablas/cuadrículas (tienen líneas horizontales o verticales rectas largas)
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (max(70, w // 4), 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(70, h // 4)))
    if int(np.count_nonzero(cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kh))) > 120:
        return None
    if int(np.count_nonzero(cv2.morphologyEx(binaria, cv2.MORPH_OPEN, kv))) > 120:
        return None

    bin_cerrada = cv2.dilate(binaria, np.ones((3, 3), np.uint8))
    inv = np.where(bin_cerrada == 0, 255, 0).astype(np.uint8)
    n_reg, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    fondo_lbl = int(labels[0, 0])
    interiores: list[int] = []
    for lbl in range(1, n_reg):
        if lbl == fondo_lbl:
            continue
        rx = int(stats[lbl, cv2.CC_STAT_LEFT])
        ry = int(stats[lbl, cv2.CC_STAT_TOP])
        rw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        rh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        ra = int(stats[lbl, cv2.CC_STAT_AREA])
        if rx <= 1 or ry <= 1 or rx + rw >= w - 1 or ry + rh >= h - 1:
            continue
        if ra >= h * w * 0.002:
            interiores.append(lbl)
    if len(interiores) < 4:
        return None

    # Leer el número entero dentro de cada región interior (aislando solo los píxeles de esa región)
    valores: list[int] = []
    k_erode = np.ones((5, 5), np.uint8)
    for lbl in interiores:
        reg_mask = np.where(labels == lbl, 255, 0).astype(np.uint8)
        # Rellenar agujeros internos (los dígitos pintados dentro de la región) para obtener la máscara completa de la región
        cnts, _ = cv2.findContours(reg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        full_mask = np.zeros_like(reg_mask)
        cv2.drawContours(full_mask, [max(cnts, key=cv2.contourArea)], -1, 255, thickness=-1)
        safe_mask = cv2.erode(full_mask, k_erode)
        ys, xs = np.nonzero(safe_mask)
        if xs.size == 0:
            continue
        x0, x1b = int(xs.min()), int(xs.max()) + 1
        y0, y1b = int(ys.min()), int(ys.max()) + 1
        rec = np.where(safe_mask[y0:y1b, x0:x1b] > 0, gris[y0:y1b, x0:x1b], 255).astype(np.uint8)
        ty, tx = np.nonzero(rec < 180)
        if tx.size < 12:
            continue
        rec_tight = rec[int(ty.min()):int(ty.max()) + 1, int(tx.min()):int(tx.max()) + 1]
        rec_pad = cv2.copyMakeBorder(rec_tight, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        leidas = V.palabras(rec_pad, psm=7, idioma="eng") or V.palabras(rec_pad, psm=10, idioma="eng")
        for pw in leidas:
            s = pw.texto.strip().strip(".,;:")
            if re.fullmatch(r"\d+", s):
                valores.append(int(s))
                break
    if len(valores) < 4:
        return None
    total = sum(valores)
    expr = "+".join(str(v) for v in valores)
    return FiguraMatematica(
        tipo="venn",
        op="evaluar",
        entry=expr,
        why=f"Diagrama de Venn elíptico multi-conjunto ({len(valores)} regiones disjuntas): unión total = {total}",
        avisos=("Diagrama de Venn elíptico reconocido visualmente desde imagen: revisa los cardinales.",),
    )


def _leer_solido_3d_visual(gris, binaria, palabras: list[V.PalabraOCR]) -> FiguraMatematica | None:
    """Detecta visualmente sólidos 3D sin palabra clave: cubo/ortoedro isométrico, esfera con ecuador elíptico,
    cilindro (tapas elípticas + lados verticales) y cono (base elíptica + vértice)."""
    cv2, np = V._cv()
    contornos, _ = cv2.findContours(binaria, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        return None
    mejor = max(contornos, key=cv2.contourArea)
    h, w = binaria.shape[:2]
    area = cv2.contourArea(mejor)
    if area < h * w * 0.04:
        return None
    peri = cv2.arcLength(mejor, True)
    approx = cv2.approxPolyDP(mejor, 0.025 * peri, True)
    bx, by, bw, bh = cv2.boundingRect(mejor)

    def _cotas_solido() -> list[tuple[str, float, tuple[float, float]]]:
        fuentes = list(palabras)
        if not any(re.fullmatch(r"(?:[abcrhL]\s*=\s*)?\d+(?:[.,]\d+)?", pw.texto.strip(), re.I) for pw in fuentes):
            fuentes.extend(_leer_etiquetas_recortadas(gris, binaria, mejor))
        out: list[tuple[str, float, tuple[float, float]]] = []
        vistos: list[tuple[float, float]] = []
        for pw in fuentes:
            s = pw.texto.strip().replace(",", ".")
            m = re.fullmatch(r"(?:([abcrhL])\s*=\s*)?(\d+(?:\.\d+)?)", s, re.I)
            if not m:
                continue
            v = float(m[2])
            if v <= 0:
                continue
            pt = _centro(pw.caja)
            if any(math.hypot(pt[0] - vx, pt[1] - vy) < 16 for vx, vy in vistos):
                continue
            vistos.append(pt)
            out.append(((m[1] or "").lower(), v, pt))
        return out

    # Verificar tinta interior dentro del sólido (aristas 3D, ecuador o tapa elíptica)
    mask = np.zeros_like(binaria)
    cv2.drawContours(mask, [mejor], -1, 255, thickness=-1)
    eroded = cv2.erode(mask, np.ones((19, 19), np.uint8))
    interior_ink = int(np.count_nonzero(cv2.bitwise_and(binaria, eroded)))
    if interior_ink < max(35, int(peri * 0.18)):
        return None

    # 1) Cubo / ortoedro isométrico (silueta hexagonal convexa + aristas interiores)
    if len(approx) == 6 and cv2.isContourConvex(approx):
        cotas = _cotas_solido()
        nums = [v for _p, v, _pt in cotas]
        if not nums:
            return None
        if len(nums) >= 3:
            a, b, c = nums[0], nums[1], nums[2]
            astr, bstr, cstr = (str(int(x)) if x == int(x) else f"{x:g}" for x in (a, b, c))
            return FiguraMatematica(
                tipo="solido_3d",
                op="evaluar",
                entry=f"{astr}*{bstr}*{cstr}",
                why=f"Ortoedro 3D reconocido visualmente ({astr} × {bstr} × {cstr}): volumen V = {astr}·{bstr}·{cstr}",
                avisos=("Sólido 3D reconocido visualmente desde imagen: revisa las cotas.",),
            )
        a = nums[0]
        astr = str(int(a)) if a == int(a) else f"{a:g}"
        return FiguraMatematica(
            tipo="solido_3d",
            op="evaluar",
            entry=f"({astr})^3",
            why=f"Cubo 3D reconocido visualmente (arista a = {astr}): volumen V = {astr}³",
            avisos=("Cubo 3D reconocido visualmente desde imagen: revisa la arista.",),
        )

    circularity = (4.0 * math.pi * area) / max(1.0, peri * peri)
    fill_ratio = area / max(1.0, float(bw * bh))
    aspect = bh / max(1.0, float(bw))

    # 2) Cilindro 3D visual (silueta alta con lados verticales + tapa elíptica superior)
    if 0.70 <= fill_ratio <= 0.96 and aspect >= 1.15:
        cotas = _cotas_solido()
        if len(cotas) >= 2:
            by_pref = {p: v for p, v, _pt in cotas if p in ("r", "h")}
            if "r" in by_pref and "h" in by_pref:
                r, h_val = by_pref["r"], by_pref["h"]
            else:
                c_r = min(cotas, key=lambda c: min(abs(c[2][1] - by), abs(c[2][1] - (by + bh))))
                c_h = max(cotas, key=lambda c: abs(c[2][0] - (bx + 0.5 * bw)))
                r, h_val = (c_r[1], c_h[1]) if c_r is not c_h else (cotas[0][1], cotas[1][1])
            rs = str(int(r)) if r == int(r) else f"{r:g}"
            hs = str(int(h_val)) if h_val == int(h_val) else f"{h_val:g}"
            return FiguraMatematica(
                tipo="solido_3d",
                op="simplificar",
                entry=f"pi*({rs})^2*({hs})",
                why=f"Cilindro 3D reconocido visualmente (r = {rs}, h = {hs}): volumen V = π·r²·h",
                avisos=("Cilindro 3D reconocido visualmente desde imagen: revisa radio y altura.",),
            )

    # 3) Esfera 3D visual (contorno circular con relación 1:1 y ecuador elíptico que cruza ambos lados)
    if circularity >= 0.78 and 0.88 <= aspect <= 1.12:
        tinta_int = cv2.bitwise_and(binaria, eroded)
        int_contornos, _ = cv2.findContours(tinta_int, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        max_w_int = max((cv2.boundingRect(c)[2] for c in int_contornos), default=0)
        # Un ecuador elíptico cruza casi todo el diámetro (>= 72 % del ancho), a diferencia de un radio (<= 55 %)
        if max_w_int >= int(bw * 0.72):
            cotas = _cotas_solido()
            if cotas:
                r = cotas[0][1]
                rs = str(int(r)) if r == int(r) else f"{r:g}"
                return FiguraMatematica(
                    tipo="solido_3d",
                    op="simplificar",
                    entry=f"(4/3)*pi*({rs})^3",
                    why=f"Esfera 3D reconocida visualmente (radio r = {rs}): volumen V = (4/3)·π·r³ (área S = 4·π·{rs}²)",
                    avisos=("Esfera 3D reconocida visualmente desde imagen: revisa el radio.",),
                )

    # 4) Cono 3D visual (silueta triangular con base elíptica, fill_ratio ~ 0.45..0.68)
    if 0.42 <= fill_ratio < 0.70 and len(approx) >= 4:
        cotas = _cotas_solido()
        if len(cotas) >= 2:
            by_pref = {p: v for p, v, _pt in cotas if p in ("r", "h")}
            r, h_val = (by_pref["r"], by_pref["h"]) if ("r" in by_pref and "h" in by_pref) else (cotas[0][1], cotas[1][1])
            rs = str(int(r)) if r == int(r) else f"{r:g}"
            hs = str(int(h_val)) if h_val == int(h_val) else f"{h_val:g}"
            return FiguraMatematica(
                tipo="solido_3d",
                op="simplificar",
                entry=f"(1/3)*pi*({rs})^2*({hs})",
                why=f"Cono 3D reconocido visualmente (r = {rs}, h = {hs}): volumen V = (1/3)·π·r²·h",
                avisos=("Cono 3D reconocido visualmente desde imagen: revisa radio y altura.",),
            )
    return None


def _leer_solido_venn_o_area(texto: str) -> FiguraMatematica | None:
    """Reconoce sólidos 3D (esfera, cilindro, cono, cubo, ortoedro), diagramas de Venn de 2 conjuntos y áreas entre dos curvas."""
    t = " ".join(str(texto or "").split())
    low = t.lower()
    if not low:
        return None

    def _num_de(pat: str) -> str | None:
        m = re.search(pat, low)
        return m[1].replace(",", ".") if m else None

    # A) Sólidos 3D
    if "esfera" in low:
        r = _num_de(r"\br\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"radio\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        if r:
            return FiguraMatematica(
                tipo="solido_3d",
                op="simplificar",
                entry=f"(4/3)*pi*({r})^3",
                why=f"Esfera reconocida desde foto (r = {r}): volumen V = (4/3)·π·r³ (área S = 4·π·{r}²)",
                avisos=("Sólido 3D reconocido desde texto/cotas de la imagen: revisa el radio.",),
            )
    if "cilindro" in low:
        r = _num_de(r"\br\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"radio\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        h = _num_de(r"\bh\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"altura\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        if r and h:
            return FiguraMatematica(
                tipo="solido_3d",
                op="simplificar",
                entry=f"pi*({r})^2*({h})",
                why=f"Cilindro reconocido desde foto (r = {r}, h = {h}): volumen V = π·r²·h",
                avisos=("Sólido 3D reconocido desde texto/cotas de la imagen: revisa radio y altura.",),
            )
    if "cono" in low:
        r = _num_de(r"\br\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"radio\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        h = _num_de(r"\bh\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"altura\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        if r and h:
            return FiguraMatematica(
                tipo="solido_3d",
                op="simplificar",
                entry=f"(1/3)*pi*({r})^2*({h})",
                why=f"Cono reconocido desde foto (r = {r}, h = {h}): volumen V = (1/3)·π·r²·h",
                avisos=("Sólido 3D reconocido desde texto/cotas de la imagen: revisa radio y altura.",),
            )
    if "cubo" in low:
        a = _num_de(r"\b(?:a|l)\s*=\s*(\d+(?:[.,]\d+)?)") or _num_de(r"(?:lado|arista)\s*(?:de\s*)?(\d+(?:[.,]\d+)?)")
        if a:
            return FiguraMatematica(
                tipo="solido_3d",
                op="evaluar",
                entry=f"({a})^3",
                why=f"Cubo reconocido desde foto (arista a = {a}): volumen V = a³ (área S = 6·{a}²)",
                avisos=("Sólido 3D reconocido desde texto/cotas de la imagen: revisa la arista.",),
            )

    # B) Diagrama de Venn de 2 conjuntos: |A|, |B|, |A∩B|
    if "venn" in low or "interseccion" in low or "∩" in t or ("|a|" in low and "|b|" in low):
        na = _num_de(r"\|?\ba\b\|?\s*=\s*(\d+(?:[.,]\d+)?)")
        nb = _num_de(r"\|?\bb\b\|?\s*=\s*(\d+(?:[.,]\d+)?)")
        nab = _num_de(r"(?:\|?a\s*[∩n]\s*b\|?|interseccion)\s*=\s*(\d+(?:[.,]\d+)?)")
        if na and nb and nab:
            return FiguraMatematica(
                tipo="venn",
                op="evaluar",
                entry=f"{na}+{nb}-{nab}",
                why=f"Diagrama de Venn reconocido (|A|={na}, |B|={nb}, |A∩B|={nab}): |A∪B| = {na}+{nb}−{nab}",
                avisos=("Diagrama de Venn reconocido desde imagen: revisa los cardinales.",),
            )

    # C) Área entre dos curvas f(x) y g(x) en [a, b]
    mf = re.search(r"f\(x\)\s*=\s*([^\n,;]+)", t, re.I)
    mg = re.search(r"g\(x\)\s*=\s*([^\n,;]+)", t, re.I)
    mi = re.search(r"\[\s*(-?\d+(?:[.,]\d+)?)\s*[,;]\s*(-?\d+(?:[.,]\d+)?)\s*\]", t)
    if mf and mg and mi:
        fx, gx = mf[1].strip(), mg[1].strip()
        a_lim, b_lim = mi[1].replace(",", "."), mi[2].replace(",", ".")
        return FiguraMatematica(
            tipo="area_curvas",
            op="integrar",
            entry={"expresion": f"({fx})-({gx})", "variable": "x", "a": a_lim, "b": b_lim},
            why=f"Área entre curvas reconocida desde foto: ∫[{a_lim},{b_lim}] ({fx}) − ({gx}) dx",
            avisos=("Área entre curvas reconocida desde imagen: revisa f(x), g(x) y los límites.",),
        )
    return None


__all__ = ["FiguraMatematica", "FiguraMatematicaError", "leer_figura_imagen"]
