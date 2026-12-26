# SPDX-License-Identifier: MIT
"""Lectura local de esquemas de circuitos dibujados en imagen (OpenCV + Tesseract, sin red).

Alcance declarado (fail-closed):
- Esquemas planos con cables ortogonales y componentes etiquetados:
  - 2 terminales (``R``, ``C``, ``L``, ``V``, ``I``, ``D``), tanto en bloques/círculos cerrados
    como en **símbolos abiertos** (resistencia en zigzag sin caja, condensador de placas
    paralelas abiertas, bobina/diodo).
  - 3 terminales (``Q`` BJT, ``M`` MOSFET) con asignación geométrica de pines (aviso explícito
    para confirmar patillaje).
  - Detección de cruces ortogonales ``+`` sin punto de unión (separa la red horizontal y vertical
    y avisa para revisión).
- No inventa conexiones ni valores: si un componente no toca el número esperado de redes
  distintas o no se detectan componentes válidos, falla cerrado o devuelve avisos explícitos.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

_REF_RE = re.compile(r"^(?P<kind>[RCLVIDQMOU])(?P<idx>\d+|L|S|F|IN|OUT)$", re.IGNORECASE)
_REF_VAL_RE = re.compile(
    r"^(?P<ref>[RCLVIDQMOU](?:\d+|L|S|F))\s*[=:]?\s*(?P<val>(?:NPN|PNP|NMOS|PMOS|OPAMP|D|\d+(?:[.,]\d+)?\s*(?:[kKmMuUµμnNpPfF]?(?:ohm|ohms|Ω|Ω|F|H|V|A)|[kKmM])?))$",
    re.IGNORECASE,
)
_GND_RE = re.compile(r"^(?:GND|0V?|MASA|TIERRA)$", re.IGNORECASE)
_MODEL_WORDS = {"NPN", "PNP", "NMOS", "PMOS", "1N4148", "2N2222", "BC547"}


class EsquemaFotoError(InfrastructureError):
    """Error al reconocer un esquema de circuito desde imagen (falla cerrado)."""


@dataclass(frozen=True)
class ComponenteFoto:
    ref: str
    valor: str
    nodos: tuple[str, ...]
    caja: V.Caja
    confianza: int

    @property
    def nodo_a(self) -> str:
        return self.nodos[0]

    @property
    def nodo_b(self) -> str:
        return self.nodos[1]


@dataclass(frozen=True)
class EsquemaFoto:
    netlist: str
    componentes: tuple[ComponenteFoto, ...]
    nodos: tuple[str, ...]
    avisos: tuple[str, ...]
    es_valido: bool


def _centro(c: V.Caja) -> tuple[float, float]:
    return (c.x0 + c.x1) / 2.0, (c.y0 + c.y1) / 2.0


def _normaliza_valor_spice(kind: str, raw: str) -> str | None:
    s = raw.strip().replace(",", ".").replace("Ω", "ohm").replace("Ω", "ohm").replace("µ", "u").replace("μ", "u")
    up = s.upper()
    if kind in ("Q", "M", "D"):
        if up in _MODEL_WORDS or (kind == "D" and up == "D"):
            return up
        return None
    s = re.sub(r"(?i)0hm$", "ohm", s)
    m = re.match(r"^(\d+(?:\.\d+)?)\s*([a-zA-Z]*)$", s)
    if not m:
        return None
    num, unit = m[1], m[2]
    low = unit.lower()
    if kind == "R":
        for suf in ("ohm", "ohms"):
            if low.endswith(suf):
                unit = unit[: len(unit) - len(suf)]
                low = unit.lower()
        pref = {"": "", "k": "k", "m": "meg" if unit == "M" else "m", "g": "G"}.get(low)
        return f"{num}{pref}" if pref is not None else None
    if kind == "C":
        if low.endswith("f"):
            unit = unit[:-1]
            low = unit.lower()
        pref = {"": "", "p": "p", "n": "n", "u": "u", "m": "m"}.get(low)
        return f"{num}{pref}" if pref is not None else None
    if kind == "L":
        if low.endswith("h"):
            unit = unit[:-1]
            low = unit.lower()
        pref = {"": "", "n": "n", "u": "u", "m": "m"}.get(low)
        return f"{num}{pref}" if pref is not None else None
    if kind in ("V", "I"):
        if low.endswith(("v", "a")):
            unit = unit[:-1]
            low = unit.lower()
        pref = {"": "", "u": "u", "m": "m", "k": "k"}.get(low)
        return f"{num}{pref}" if pref is not None else None
    return None


def _emparejar_etiquetas(palabras: list[V.PalabraOCR]) -> tuple[list[tuple[str, str, V.Caja, int]], list[V.Caja]]:
    """Extrae pares (ref, valor_spice, caja_union, confianza) y cajas de etiquetas GND."""
    usadas: set[int] = set()
    pares: list[tuple[str, str, V.Caja, int]] = []
    gnds: list[V.Caja] = []

    def _clean(t: str) -> str:
        c = t.strip().strip(",;.")
        c = re.sub(r"^([RCLVIDQM])[liI]$", r"\g<1>1", c)
        return c

    for i, w in enumerate(palabras):
        txt = _clean(w.texto)
        if _GND_RE.match(txt):
            gnds.append(w.caja)
            usadas.add(i)
            continue
        if m := _REF_VAL_RE.match(txt):
            ref = m["ref"].upper()
            val = _normaliza_valor_spice(ref[0], m["val"])
            if val is not None:
                pares.append((ref, val, w.caja, int(w.confianza)))
                usadas.add(i)

    for i, w in enumerate(palabras):
        if i in usadas:
            continue
        txt = _clean(w.texto)
        m_ref = _REF_RE.match(txt)
        if not m_ref:
            continue
        ref = txt.upper()
        kind = ref[0]
        cx, cy = _centro(w.caja)
        mejor = None
        mejor_dist = 1e9
        for j, w2 in enumerate(palabras):
            if j == i or j in usadas:
                continue
            t2 = _clean(w2.texto)
            if t2 == "=":
                continue
            val = _normaliza_valor_spice(kind, t2)
            extra_j = None
            w2_cx, w2_cy = _centro(w2.caja)
            if val is None or re.fullmatch(r"\d+(?:[.,]\d+)?", t2):
                for k, w3 in enumerate(palabras):
                    if k in (i, j) or k in usadas:
                        continue
                    _w3_cx, w3_cy = _centro(w3.caja)
                    if abs(w3_cy - w2_cy) <= max(w2.caja.alto, 14) and 0 <= w3.caja.x0 - w2.caja.x1 <= max(w2.caja.alto * 1.5, 24):
                        comb = _normaliza_valor_spice(kind, f"{t2}{_clean(w3.texto)}")
                        if comb is not None:
                            val = comb
                            extra_j = k
                            break
            if val is None:
                continue
            dist = math.hypot(w2_cx - cx, w2_cy - cy)
            if dist < mejor_dist and dist <= max(w.caja.alto * 6.0, 150.0):
                mejor_dist = dist
                mejor = (j, extra_j, val, w2)
        if mejor is not None:
            j, extra_j, val, w2 = mejor
            cajas = [w.caja, w2.caja] + ([palabras[extra_j].caja] if extra_j is not None else [])
            union = V.Caja(
                min(c.x0 for c in cajas),
                min(c.y0 for c in cajas),
                max(c.x1 for c in cajas),
                max(c.y1 for c in cajas),
            )
            pares.append((ref, val, union, int(min(w.confianza, w2.confianza))))
            usadas.add(i)
            usadas.add(j)
            if extra_j is not None:
                usadas.add(extra_j)
        elif kind in ("Q", "M", "D", "O", "U"):
            # Semiconductores y operacionales etiquetados solo por referencia ("Q1", "M1", "D1", "O1", "U1")
            default_mod = {"Q": "NPN", "M": "NMOS", "D": "D", "O": "", "U": ""}[kind]
            ref_out = f"O{ref[1:]}" if kind == "U" else ref
            pares.append((ref_out, default_mod, w.caja, int(w.confianza)))
            usadas.add(i)
        else:
            # Componentes etiquetados solo por referencia ("R1", "V1"...) cuyos valores vienen en el enunciado
            pares.append((ref, "", w.caja, int(w.confianza)))
            usadas.add(i)
    return pares, gnds


def _solapan(a: V.Caja, b: V.Caja) -> bool:
    ix0, iy0 = max(a.x0, b.x0), max(a.y0, b.y0)
    ix1, iy1 = min(a.x1, b.x1), min(a.y1, b.y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return False
    inter = (ix1 - ix0) * (iy1 - iy0)
    menor = min(max(a.ancho * a.alto, 1), max(b.ancho * b.alto, 1))
    return inter / menor > 0.35


def _detectar_cuerpos(binaria, cajas_texto: list[V.Caja]) -> list[V.Caja]:
    """Detecta cuerpos de componentes cerrados (cajas/círculos) y abiertos (zigzags, placas de C, diodos, BJT)."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    sin_txt = binaria.copy()
    for c in cajas_texto:
        sin_txt[max(0, c.y0 - 4) : min(h, c.y1 + 4), max(0, c.x0 - 4) : min(w, c.x1 + 4)] = 0

    # A) Cuerpos cerrados (bloques de R, círculos de V/I/Q)
    inv = (sin_txt == 0).astype(np.uint8)
    n_lab, _labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    cuerpos: list[V.Caja] = []
    area_img = h * w
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        area = int(stats[idx, cv2.CC_STAT_AREA])
        if x <= 1 or y <= 1 or x + bw >= w - 1 or y + bh >= h - 1:
            continue
        if area < 150 or area > area_img * 0.08:
            continue
        if max(bw / max(bh, 1), bh / max(bw, 1)) > 4.5 or area / max(bw * bh, 1) < 0.55:
            continue
        cuerpos.append(V.Caja(max(0, x - 5), max(0, y - 5), min(w, x + bw + 5), min(h, y + bh + 5)))

    # B) Símbolos abiertos: quitar cables largos puramente horizontales/verticales (> 84 px)
    # y agrupar los trazos residuales (zigzags de R, placas paralelas de C, arcos de L, flechas de D/Q)
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (85, 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 85))
    cables_rectos = cv2.bitwise_or(cv2.morphologyEx(sin_txt, cv2.MORPH_OPEN, kh), cv2.morphologyEx(sin_txt, cv2.MORPH_OPEN, kv))
    cables_rectos = cv2.dilate(cables_rectos, np.ones((5, 5), np.uint8))
    residuo = cv2.bitwise_and(sin_txt, cv2.bitwise_not(cables_rectos))
    for c in cuerpos:
        residuo[c.y0 : c.y1, c.x0 : c.x1] = 0
    agrupado = cv2.dilate(residuo, np.ones((27, 27), np.uint8))
    n_op, op_lbl, op_stats, _ = cv2.connectedComponentsWithStats(agrupado, connectivity=8)
    for idx in range(1, n_op):
        ys, xs = np.where((op_lbl == idx) & (residuo > 0))
        if len(xs) < 25:
            continue
        x0, x1 = int(xs.min()), int(xs.max()) + 1
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        raw_bw, raw_bh = x1 - x0, y1 - y0
        # Un símbolo abierto (zigzag, placas paralelas de C, bobina) ocupa extensión 2D real en ambos ejes,
        # nunca un segmento recto fino de cable (grosor ~4-8 px en un eje).
        if raw_bw < 14 or raw_bh < 14:
            continue
        if raw_bw * raw_bh > area_img * 0.08 or max(raw_bw / raw_bh, raw_bh / raw_bw) > 5.0:
            continue
        cand = V.Caja(max(0, x0 - 4), max(0, y0 - 4), min(w, x1 + 4), min(h, y1 + 4))
        if not any(_solapan(cand, c) for c in cuerpos):
            cuerpos.append(cand)
    return cuerpos


def _extraer_redes_con_cruces(cables_clean):
    """Extrae el mapa de redes eléctricas; si detecta cruces ``+`` sin punto de unión, los separa."""
    cv2, np = V._cv()
    h, w = cables_clean.shape[:2]
    # Detectar segmentos largos horizontales y verticales para encontrar cruces '+'
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 1))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25))
    hor = cv2.morphologyEx(cables_clean, cv2.MORPH_OPEN, kh)
    ver = cv2.morphologyEx(cables_clean, cv2.MORPH_OPEN, kv)
    inter = cv2.bitwise_and(cv2.dilate(hor, np.ones((3, 3), np.uint8)), cv2.dilate(ver, np.ones((3, 3), np.uint8)))
    n_c, _cl, c_stats, _ = cv2.connectedComponentsWithStats(inter, connectivity=8)
    cruces_sin_punto: list[tuple[int, int]] = []
    for idx in range(1, n_c):
        cx = int(c_stats[idx, cv2.CC_STAT_LEFT] + c_stats[idx, cv2.CC_STAT_WIDTH] // 2)
        cy = int(c_stats[idx, cv2.CC_STAT_TOP] + c_stats[idx, cv2.CC_STAT_HEIGHT] // 2)
        if cx < 16 or cy < 16 or cx >= w - 16 or cy >= h - 16:
            continue
        # Confirmar cruce en 4 direcciones (N, S, E, O)
        n_ok = bool(np.any(cables_clean[cy - 14 : cy - 8, cx - 2 : cx + 3]))
        s_ok = bool(np.any(cables_clean[cy + 8 : cy + 14, cx - 2 : cx + 3]))
        e_ok = bool(np.any(cables_clean[cy - 2 : cy + 3, cx + 8 : cx + 14]))
        o_ok = bool(np.any(cables_clean[cy - 2 : cy + 3, cx - 14 : cx - 8]))
        if not (n_ok and s_ok and e_ok and o_ok):
            continue
        # Un punto de soldadura llena casi todo un parche de 11x11 (> 65 % tinta)
        parche = cables_clean[cy - 5 : cy + 6, cx - 5 : cx + 6]
        if float(np.mean(parche > 0)) < 0.65:
            cruces_sin_punto.append((cx, cy))

    if not cruces_sin_punto:
        n_nets, net_map, net_stats, _ = cv2.connectedComponentsWithStats(cables_clean, connectivity=8)
        return n_nets, net_map, net_stats, False

    # Separar físicamente los cruces sin punto y unir horizontal-horizontal / vertical-vertical con Union-Find
    cortado = cables_clean.copy()
    for cx, cy in cruces_sin_punto:
        cortado[max(0, cy - 5) : min(h, cy + 6), max(0, cx - 5) : min(w, cx + 6)] = 0
    n_seg, seg_map, _seg_stats, _ = cv2.connectedComponentsWithStats(cortado, connectivity=8)
    parent = list(range(n_seg))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        if a > 0 and b > 0:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

    for cx, cy in cruces_sin_punto:
        n_ids = [int(v) for v in np.unique(seg_map[cy - 12 : cy - 5, cx - 2 : cx + 3]) if v > 0]
        s_ids = [int(v) for v in np.unique(seg_map[cy + 6 : cy + 13, cx - 2 : cx + 3]) if v > 0]
        o_ids = [int(v) for v in np.unique(seg_map[cy - 2 : cy + 3, cx - 12 : cx - 5]) if v > 0]
        e_ids = [int(v) for v in np.unique(seg_map[cy - 2 : cy + 3, cx + 6 : cx + 13]) if v > 0]
        if n_ids and s_ids:
            union(n_ids[0], s_ids[0])
        if o_ids and e_ids:
            union(o_ids[0], e_ids[0])

    # Reetiquetar mapa de redes con las clases de equivalencia
    roots = sorted({find(i) for i in range(1, n_seg)})
    remap = np.zeros(n_seg, dtype=np.int32)
    for new_id, r in enumerate(roots, 1):
        for i in range(1, n_seg):
            if find(i) == r:
                remap[i] = new_id
    net_map = remap[seg_map]
    n_nets = len(roots) + 1
    net_stats = np.zeros((n_nets, 5), dtype=np.int32)
    for nid in range(1, n_nets):
        ys, xs = np.where(net_map == nid)
        if len(xs):
            net_stats[nid, cv2.CC_STAT_LEFT] = int(xs.min())
            net_stats[nid, cv2.CC_STAT_TOP] = int(ys.min())
            net_stats[nid, cv2.CC_STAT_WIDTH] = int(xs.max() - xs.min() + 1)
            net_stats[nid, cv2.CC_STAT_HEIGHT] = int(ys.max() - ys.min() + 1)
            net_stats[nid, cv2.CC_STAT_AREA] = int(len(xs))
    return n_nets, net_map, net_stats, True


def _es_mas_en_mitad(binaria, x0: int, y0: int, x1: int, y1: int) -> float:
    """Puntuación de presencia de signo ``+`` frente a ``−`` en una subregión interior.

    Un signo ``+`` tiene tanto trazos horizontales como verticales; un ``−`` solo horizontales.
    """
    cv2, np = V._cv()
    if x1 <= x0 + 6 or y1 <= y0 + 6:
        return 0.0
    sub = binaria[y0:y1, x0:x1]
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(5, (y1 - y0) // 4)))
    vert = cv2.morphologyEx(sub, cv2.MORPH_OPEN, kv)
    return float(np.sum(vert > 0))


def _polaridad_invertida_fuente(binaria, body: V.Caja, vertical: bool) -> bool:
    """Devuelve True si dentro de una fuente de tensión el signo ``+`` está en el segundo terminal (abajo o derecha)."""
    # Recortar un margen interior para ignorar el contorno circular de la fuente
    mx = max(6, body.ancho // 5)
    my = max(6, body.alto // 5)
    ix0, iy0 = body.x0 + mx, body.y0 + my
    ix1, iy1 = body.x1 - mx, body.y1 - my
    if ix1 <= ix0 + 8 or iy1 <= iy0 + 8:
        return False
    if vertical:
        ym = (iy0 + iy1) // 2
        s_top = _es_mas_en_mitad(binaria, ix0, iy0, ix1, ym)
        s_bot = _es_mas_en_mitad(binaria, ix0, ym, ix1, iy1)
        return s_bot > s_top + 12.0
    xm = (ix0 + ix1) // 2
    s_izq = _es_mas_en_mitad(binaria, ix0, iy0, xm, iy1)
    s_der = _es_mas_en_mitad(binaria, xm, iy0, ix1, iy1)
    return s_der > s_izq + 12.0


def anotar_esquema_png(datos: bytes, esquema: EsquemaFoto) -> bytes:
    """Dibuja sobre la foto original las cajas de componentes reconocidos y sus nodos asignados (PNG)."""
    cv2, np = V._cv()
    arr = np.frombuffer(bytes(datos), dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        gris = V.cargar(bytes(datos))
        img = cv2.cvtColor(gris, cv2.COLOR_GRAY2BGR)
    for comp in esquema.componentes:
        c = comp.caja
        color = (46, 158, 72) if comp.confianza >= 70 else (0, 145, 225)
        cv2.rectangle(img, (c.x0, c.y0), (c.x1, c.y1), color, 2)
        etiqueta = f"{comp.ref} {comp.valor} ({','.join(comp.nodos)})".strip()
        ty = max(18, c.y0 - 6)
        cv2.putText(img, etiqueta, (c.x0, ty), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise EsquemaFotoError("no se pudo generar la vista previa anotada")
    return bytes(buf)


def leer_esquema_imagen(datos: bytes) -> EsquemaFoto:
    """Lee un esquema de circuito desde una imagen PNG/JPEG/BMP y devuelve su netlist SPICE.

    Falla cerrado (``EsquemaFotoError``) si falta OpenCV/Tesseract o si no se reconocen
    componentes con topología consistente.
    """
    if not isinstance(datos, (bytes, bytearray)) or not datos:
        raise EsquemaFotoError("la imagen está vacía")
    cv2, np = V._cv()
    if V.tesseract() is None:
        raise EsquemaFotoError("OCR no disponible: instala Tesseract para leer esquemas en foto")

    gris = V.cargar(bytes(datos))
    # Estimar iluminación real del papel eliminando trazos oscuros con cierre morfológico
    fondo = cv2.morphologyEx(gris, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))
    if float(np.std(fondo)) > 12.0:
        gris = V.igualar_fondo(gris)
    binaria = V.tinta(gris)
    h, w = binaria.shape[:2]

    palabras = V.palabras(gris, psm=11, idioma="eng")
    pares, gnds = _emparejar_etiquetas(palabras)
    if not pares:
        raise EsquemaFotoError("no se han reconocido etiquetas de componentes (R1, C1, V1…) con su valor en la imagen")

    cajas_texto = [p.caja for p in palabras if any(ch.isalnum() for ch in p.texto)]
    cuerpos = _detectar_cuerpos(binaria, cajas_texto)
    if not cuerpos:
        raise EsquemaFotoError("no se han detectado cuerpos de componentes en el esquema")

    # Emparejamiento global por menor distancia (evita que texto de enunciado lejano robe un cuerpo)
    candidatos: list[tuple[float, int, int]] = []
    for p_idx, (ref, val, caja_lbl, conf) in enumerate(pares):
        lx, ly = _centro(caja_lbl)
        for k, body in enumerate(cuerpos):
            bx, by = _centro(body)
            d = math.hypot(bx - lx, by - ly)
            if d <= max(body.ancho, body.alto) * 3.5 + 90:
                candidatos.append((d, p_idx, k))
    candidatos.sort(key=lambda item: item[0])

    asignados: list[tuple[str, str, V.Caja, int]] = []
    cuerpos_usados: set[int] = set()
    pares_usados: set[int] = set()
    refs_usadas: set[str] = set()
    for _d, p_idx, k in candidatos:
        ref, val, _caja_lbl, conf = pares[p_idx]
        if k in cuerpos_usados or p_idx in pares_usados or ref in refs_usadas:
            continue
        cuerpos_usados.add(k)
        pares_usados.add(p_idx)
        refs_usadas.add(ref)
        asignados.append((ref, val, cuerpos[k], conf))

    if not asignados:
        raise EsquemaFotoError("no se pudo asociar ninguna etiqueta de componente con un cuerpo del esquema")

    cables = binaria.copy()
    for c in cajas_texto:
        cables[max(0, c.y0 - 3) : min(h, c.y1 + 3), max(0, c.x0 - 3) : min(w, c.x1 + 3)] = 0
    for _ref, _val, body, _conf in asignados:
        cables[max(0, body.y0 - 2) : min(h, body.y1 + 2), max(0, body.x0 - 2) : min(w, body.x1 + 2)] = 0

    kernel = np.ones((3, 3), np.uint8)
    cables_clean = cv2.morphologyEx(cables, cv2.MORPH_CLOSE, kernel)
    n_nets, net_map, net_stats, hubo_cruces = _extraer_redes_con_cruces(cables_clean)

    redes_validas = {
        idx
        for idx in range(1, n_nets)
        if int(net_stats[idx, cv2.CC_STAT_AREA]) >= 25
        and max(int(net_stats[idx, cv2.CC_STAT_WIDTH]), int(net_stats[idx, cv2.CC_STAT_HEIGHT])) >= 12
    }
    if len(redes_validas) < 2:
        raise EsquemaFotoError("no se distinguen al menos dos nodos de cableado en el esquema")

    avisos: list[str] = ["Reconocido automáticamente desde imagen: revisa nodos y valores antes de resolver."]
    if hubo_cruces:
        avisos.append("Se detectaron cruces de cables sin punto de unión: revisa si deben estar separados o conectados.")

    bruto_comp: list[tuple[str, str, tuple[int, ...], V.Caja, int]] = []
    for ref, val, body, conf in asignados:
        esperados = 3 if ref[0] in ("Q", "M", "O") else 2
        x0, y0 = max(0, body.x0 - 14), max(0, body.y0 - 14)
        x1, y1 = min(w, body.x1 + 14), min(h, body.y1 + 14)
        patch = net_map[y0:y1, x0:x1]
        tocadas = []
        for idx in sorted(set(int(v) for v in np.unique(patch)) & redes_validas):
            ys, xs = np.where(patch == idx)
            tocadas.append((idx, x0 + float(np.mean(xs)), y0 + float(np.mean(ys))))
        if len(tocadas) != esperados:
            avisos.append(f"{ref}: toca {len(tocadas)} redes (se esperaban {esperados}); requiere revisión manual.")
            continue
        if esperados == 2:
            vertical = body.alto >= body.ancho
            if vertical:
                tocadas.sort(key=lambda t: t[2])
            else:
                tocadas.sort(key=lambda t: t[1])
            if ref[0] == "V" and _polaridad_invertida_fuente(binaria, body, vertical):
                orden = (tocadas[1][0], tocadas[0][0])
                avisos.append(f"{ref}: polaridad '+' detectada en el terminal inferior/derecho (fuente invertida).")
            else:
                orden = (tocadas[0][0], tocadas[1][0])
        else:
            if ref[0] == "O":
                # Operacional (O1 p n salida): salida = terminal más a la derecha, entradas (+, -) a la izquierda
                por_x = sorted(tocadas, key=lambda t: t[1])
                salida = por_x[-1][0]
                entradas = sorted(por_x[:-1], key=lambda t: t[2])
                if _polaridad_invertida_fuente(binaria, body, True):
                    orden = (entradas[1][0], entradas[0][0], salida)
                    avisos.append(f"{ref}: operacional con '+' abajo y '−' arriba; confirma las entradas.")
                else:
                    orden = (entradas[0][0], entradas[1][0], salida)
                    avisos.append(f"{ref}: operacional ideal (p, n, salida) por geometría; confirma las entradas + y −.")
            else:
                # 3 terminales (Q: C B E; M: D G S): terminal superior = C/D, inferior = E/S, lateral = B/G
                por_y = sorted(tocadas, key=lambda t: t[2])
                top, mid, bot = por_y[0][0], por_y[1][0], por_y[2][0]
                orden = (top, mid, bot)
                avisos.append(f"{ref} ({val}): orden geométrico asignado (C/D, B/G, E/S); confirma el patillaje.")
        bruto_comp.append((ref, val, orden, body, conf))

    if not bruto_comp:
        raise EsquemaFotoError("ningún componente quedó conectado con el número esperado de nodos")

    gnd_id: int | None = None
    for gbox in gnds:
        x0, y0 = max(0, gbox.x0 - 25), max(0, gbox.y0 - 25)
        x1, y1 = min(w, gbox.x1 + 25), min(h, gbox.y1 + 25)
        cands = set(int(v) for v in np.unique(net_map[y0:y1, x0:x1])) & redes_validas
        if cands:
            gnd_id = next(iter(cands))
            break
    if gnd_id is None:
        usados_ids = {n for _, _, ns, _, _ in bruto_comp for n in ns}
        gnd_id = max(usados_ids, key=lambda idx: int(net_stats[idx, cv2.CC_STAT_TOP]) + int(net_stats[idx, cv2.CC_STAT_HEIGHT]))
        avisos.append("No se leyó etiqueta GND/0: se asignó la masa (0) al bus inferior.")

    usados_orden = sorted({n for _, _, ns, _, _ in bruto_comp for n in ns if n != gnd_id})
    nombres = {gnd_id: "0", **{nid: f"n{k}" for k, nid in enumerate(usados_orden, 1)}}

    componentes: list[ComponenteFoto] = []
    lineas_spice: list[str] = []
    for ref, val, ns, body, conf in sorted(bruto_comp, key=lambda item: (0 if item[0].startswith(("V", "I")) else 1, item[0])):
        sn = tuple(nombres[n] for n in ns)
        componentes.append(ComponenteFoto(ref=ref, valor=val, nodos=sn, caja=body, confianza=conf))
        lineas_spice.append(f"{ref} {' '.join(sn)} {val}".rstrip())

    es_valido = len(componentes) == len(asignados) and len(componentes) >= 2
    return EsquemaFoto(
        netlist="\n".join(lineas_spice),
        componentes=tuple(componentes),
        nodos=tuple(["0", *(nombres[nid] for nid in usados_orden)]),
        avisos=tuple(avisos),
        es_valido=es_valido,
    )


__all__ = ["ComponenteFoto", "EsquemaFoto", "EsquemaFotoError", "anotar_esquema_png", "leer_esquema_imagen"]
