# SPDX-License-Identifier: MIT
"""DL-11 §13.6: visión local (OpenCV + Tesseract) para **diagramas de estados** (FSM).

Detecta círculos de estado (incluidos dobles círculos de estado inicial), lee el texto interior
(nombre y, en Moore, salida separada por línea o salto), separa flechas dirigidas entre estados
(incluidos autobucles y flecha de inicio/reset), determina el sentido por la densidad de tinta
de la punta de flecha y asocia las etiquetas OCR a cada arco. Todo local, sin red y cancelable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.digital.lectura_diagrama_estados import ArcoImg, EstadoImg
from academic_core.infrastructure import vision as V


@dataclass(frozen=True)
class DibujoDiagramaEstados:
    estados: tuple[EstadoImg, ...]
    arcos: tuple[ArcoImg, ...]
    inicial: int | None = None
    grosor: int = 2


def _grosor_trazo(b) -> int:
    cv2, np = V._cv()
    if not b.any():
        return 2
    dist = cv2.distanceTransform(b, cv2.DIST_L2, 3)
    vals = dist[dist > 0]
    if vals.size == 0:
        return 2
    return max(1, round(2.0 * float(np.median(vals))))


def _detectar_circulos(b, g: int) -> list[tuple[int, int, int, bool]]:
    """Devuelve ``[(cx, cy, r, doble), ...]`` ordenados de arriba abajo y de izquierda a derecha."""
    cv2, np = V._cv()
    h_img, w_img = b.shape
    contornos, _hier = cv2.findContours(b, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
    brutos: list[tuple[float, int, int, int]] = []
    min_r = max(14, 4 * g)
    max_r = min(h_img, w_img) // 3
    for cnt in contornos:
        area = cv2.contourArea(cnt)
        if area < math.pi * min_r * min_r * 0.6:
            continue
        x, y, w, h = cv2.boundingRect(cnt)
        if w < 2 * min_r or h < 2 * min_r or w > 2 * max_r or h > 2 * max_r:
            continue
        ratio = w / float(h)
        if not (0.76 <= ratio <= 1.32):
            continue
        perim = cv2.arcLength(cnt, True)
        if perim <= 0:
            continue
        circ = 4.0 * math.pi * area / (perim * perim)
        if circ < 0.70:
            continue
        (fcx, fcy), fr = cv2.minEnclosingCircle(cnt)
        cx, cy, r = round(float(fcx)), round(float(fcy)), round(float(fr))
        if r < min_r or r > max_r:
            continue
        # Verificar que el interior es mayormente blanco (no es un punto relleno)
        yy, xx = np.ogrid[:h_img, :w_img]
        inner = ((xx - cx) ** 2 + (yy - cy) ** 2) <= (max(4, int(0.65 * r))) ** 2
        if float(b[inner].mean()) > 0.45:
            continue
        brutos.append((circ, cx, cy, r))

    # Agrupar círculos concéntricos (borde interior/exterior del mismo trazo vs doble círculo)
    brutos.sort(key=lambda t: t[3], reverse=True)
    grupos: list[list[tuple[int, int, int]]] = []
    for _circ, cx, cy, r in brutos:
        puesto = False
        for gr in grupos:
            gx, gy, gr_max = gr[0]
            if math.hypot(cx - gx, cy - gy) <= max(6, 0.25 * gr_max):
                gr.append((cx, cy, r))
                puesto = True
                break
        if not puesto:
            grupos.append([(cx, cy, r)])

    estados: list[tuple[int, int, int, bool]] = []
    for gr in grupos:
        cx, cy, r_out = gr[0]
        radios = sorted({r for _, _, r in gr}, reverse=True)
        # Un círculo simple tiene borde exterior r_out y borde interior ≈ r_out - g.
        # Un doble círculo tiene un segundo anillo separado (> 2*g y ≤ 0.88*r_out).
        doble = any(r_out - r >= max(4, 2 * g + 2) and r >= 0.45 * r_out and r <= 0.88 * r_out
                    for r in radios[1:])
        estados.append((cx, cy, r_out, doble))

    # Filtrar bucles de auto-transición confundidos con círculos de estado: un círculo
    # sensiblemente más pequeño que interseca a otro mayor es un autobucle, no un estado.
    filtrados: list[tuple[int, int, int, bool]] = []
    for i, (cx, cy, r, doble) in enumerate(estados):
        es_bucle = any(
            j != i and r < 0.72 * r2 and math.hypot(cx - cx2, cy - cy2) < r + r2 + max(4, g)
            for j, (cx2, cy2, r2, _d2) in enumerate(estados)
        )
        if not es_bucle:
            filtrados.append((cx, cy, r, doble))
    estados = filtrados

    if not estados:
        return []
    r_med = sorted(e[2] for e in estados)[len(estados) // 2]
    estados.sort(key=lambda e: (e[1] // max(1, r_med), e[0]))
    return estados


def _ocr_recorte(gris, *, psm: int = 7, whitelist: str | None = None,
                 cancelacion: V.Cancelacion | None = None) -> tuple[str, int]:
    cv2, np = V._cv()
    if gris.size == 0 or (gris < 180).sum() < 4:
        return "", 0
    # Recortar márgenes blancos y añadir borde limpio + escalar para OCR
    ys, xs = np.where(gris < 180)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    rec = gris[y0:y1, x0:x1]
    h = rec.shape[0]
    escala = max(1.0, 42.0 / max(1, h))
    if escala > 1.05:
        rec = cv2.resize(rec, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
    borde = max(12, rec.shape[0] // 2)
    rec = cv2.copyMakeBorder(rec, borde, borde, borde, borde, cv2.BORDER_CONSTANT, value=255)
    pals = V.palabras(rec, psm=psm, lista_blanca=whitelist, cancelacion=cancelacion)
    if not pals:
        return "", 0
    texto = " ".join(p.texto for p in pals).strip()
    conf = min(100, max(0, math.floor(min(p.confianza for p in pals))))
    return texto, conf


def _leer_interior_estado(gris, cx: int, cy: int, r: int, doble: bool, g: int,
                          cancelacion: V.Cancelacion | None) -> tuple[str, int]:
    cv2, np = V._cv()
    h_img, w_img = gris.shape
    r_in = max(6, int((0.72 if doble else 0.84) * r) - g)
    x0, y0 = max(0, cx - r_in), max(0, cy - r_in)
    x1, y1 = min(w_img, cx + r_in + 1), min(h_img, cy + r_in + 1)
    rec = gris[y0:y1, x0:x1].copy()
    yy, xx = np.ogrid[y0:y1, x0:x1]
    fuera = ((xx - cx) ** 2 + (yy - cy) ** 2) > r_in * r_in
    # Normalizar fondos coloreados o sombreados (p. ej. estados rellenos de naranja/azul)
    # llevando la mediana interior a blanco (255) para que la tinta negra destaque siempre.
    interior = rec[~fuera]
    if interior.size:
        bg = float(np.median(interior))
        if bg < 245.0:
            escala_bg = 255.0 / max(1.0, bg)
            rec = np.clip(rec.astype(np.float32) * escala_bg, 0, 255).astype(np.uint8)
    rec[fuera] = 255
    # Eliminar cualquier resto del borde del círculo/elipse que toque la frontera de la máscara
    b_int = (rec < 140).astype(np.uint8)
    borde_masc = cv2.dilate(fuera.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    borde_masc[0, :] = borde_masc[-1, :] = borde_masc[:, 0] = borde_masc[:, -1] = True
    n_bi, lab_bi = cv2.connectedComponents(b_int, connectivity=8)
    for ki in range(1, n_bi):
        if (borde_masc & (lab_bi == ki)).any():
            rec[lab_bi == ki] = 255

    # Buscar barra horizontal divisoria de Moore (p. ej. S0 sobre raya sobre 0)
    tinta = rec < 140
    rh, rw = tinta.shape
    fila_barra = None
    for y in range(rh // 4, (3 * rh) // 4):
        if int(tinta[y, :].sum()) >= int(0.55 * rw):
            fila_barra = y
            break
    if fila_barra is not None:
        # Extender el grosor de la barra para quitarla del todo
        y_top = fila_barra
        while y_top > 0 and int(tinta[y_top - 1, :].sum()) >= int(0.45 * rw):
            y_top -= 1
        y_bot = fila_barra
        while y_bot + 1 < rh and int(tinta[y_bot + 1, :].sum()) >= int(0.45 * rw):
            y_bot += 1
        nom, c1 = _ocr_recorte(rec[:y_top, :], psm=7,
                               whitelist="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_'",
                               cancelacion=cancelacion)
        sal, c2 = _ocr_recorte(rec[y_bot + 1:, :], psm=7, whitelist="01", cancelacion=cancelacion)
        if nom and sal:
            return f"{nom}/{sal}", min(c1, c2)
        if nom:
            return nom, c1

    # Si el nombre tiene subíndice numérico (p. ej. S₀, Q₁), intentar lectura especializada
    sub = V.subindice(rec, V.Caja(0, 0, rw, rh), cancelacion=cancelacion, margen=0)
    # Sin barra divisoria: leer todo el interior (puede ser «S0» o «S0/0» o dos líneas)
    txt, conf = _ocr_recorte(rec, psm=6,
                             whitelist="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_/|'",
                             cancelacion=cancelacion)
    if sub is not None and (not txt or not any(ch.isdigit() for ch in txt)):
        return sub[0], min(100, max(0, math.floor(sub[1])))
    return txt, conf


def _densidad_punta(b, x: int, y: int, radio: int) -> int:
    h, w = b.shape
    x0, y0 = max(0, x - radio), max(0, y - radio)
    x1, y1 = min(w, x + radio + 1), min(h, y + radio + 1)
    return int(b[y0:y1, x0:x1].sum())


def _extremos_componente(mask):
    """Devuelve los dos puntos más alejados de una componente conectada (puntas de la flecha)."""
    _cv2, np = V._cv()
    ys, xs = np.where(mask)
    if xs.size == 0:
        return (0, 0), (0, 0)
    # Dos pasadas de distancia máxima (exacto para árboles/curvas simples, O(N))
    p0x, p0y = int(xs[0]), int(ys[0])
    d0 = (xs - p0x) ** 2 + (ys - p0y) ** 2
    i1 = int(np.argmax(d0))
    p1x, p1y = int(xs[i1]), int(ys[i1])
    d1 = (xs - p1x) ** 2 + (ys - p1y) ** 2
    i2 = int(np.argmax(d1))
    p2x, p2y = int(xs[i2]), int(ys[i2])
    return (p1x, p1y), (p2x, p2y)


def _cerca_de_estado(x: int, y: int, circulos: list[tuple[int, int, int, bool]], tol: int) -> int | None:
    mejor: tuple[float, int] | None = None
    for idx, (cx, cy, r, _d) in enumerate(circulos):
        dist = abs(math.hypot(x - cx, y - cy) - r)
        if dist <= tol and (mejor is None or dist < mejor[0]):
            mejor = (dist, idx)
    return None if mejor is None else mejor[1]


def diagrama_estados(gris, *, cancelacion: V.Cancelacion | None = None) -> DibujoDiagramaEstados:
    """Extrae estados, arcos dirigidos y etiquetas de una imagen en escala de grises."""
    cv2, np = V._cv()
    if cancelacion is not None:
        cancelacion.comprobar()
        cancelacion.tramo(0, 20)
    b = (gris < 140).astype(np.uint8)
    g = _grosor_trazo(b)
    circulos = _detectar_circulos(b, g)
    if not circulos:
        return DibujoDiagramaEstados(estados=(), arcos=(), inicial=None, grosor=g)

    if cancelacion is not None:
        cancelacion.tramo(20, 45)
    estados: list[EstadoImg] = []
    for k, (cx, cy, r, doble) in enumerate(circulos):
        if cancelacion is not None:
            cancelacion.comprobar()
            cancelacion.parte(k, len(circulos))
        txt, conf = _leer_interior_estado(gris, cx, cy, r, doble, g, cancelacion)
        estados.append(EstadoImg(cx=cx, cy=cy, r=r, texto=txt, confianza=conf, doble=doble))

    # Borrar los círculos de estado para aislar flechas y etiquetas
    if cancelacion is not None:
        cancelacion.tramo(45, 70)
    sin_circ = b.copy()
    for cx, cy, r, _doble in circulos:
        cv2.circle(sin_circ, (cx, cy), r + max(2, g), 0, -1)

    n_comp, lab, stats, _cen = cv2.connectedComponentsWithStats(sin_circ, connectivity=8)
    r_med = sorted(e.r for e in estados)[len(estados) // 2]
    tol_borde = max(14, int(0.45 * r_med))
    radio_punta = max(8, 3 * g + 4)

    # Clasificar componentes en flechas vs candidatos a texto
    flechas: list[tuple[int, int, int, object]] = []   # (comp_id, origen, destino, mask)
    flecha_ini: int | None = None
    comp_texto: list[tuple[int, int, int, int, int]] = []  # (comp_id, x0, y0, x1, y1)

    for k in range(1, n_comp):
        x, y, w, h, area = (int(stats[k, i]) for i in range(5))
        if area < 4:
            continue
        largo = max(w, h)
        mask = (lab == k)
        # Candidato a flecha si es suficientemente largo y toca al menos un borde de estado
        if largo >= max(18, int(0.55 * r_med)):
            p1, p2 = _extremos_componente(mask)
            # Para autobucles, buscar los puntos de la componente más cercanos a cada círculo
            e1 = _cerca_de_estado(p1[0], p1[1], circulos, tol_borde)
            e2 = _cerca_de_estado(p2[0], p2[1], circulos, tol_borde)
            # Si p1/p2 caen lejos pero los extremos reales del arco sí tocan el mismo círculo (autobucle)
            if e1 is None and e2 is None:
                ys, xs = np.where(mask)
                cercanos = []
                for idx, (cx, cy, r, _d) in enumerate(circulos):
                    dists = np.abs(np.hypot(xs - cx, ys - cy) - r)
                    if float(dists.min()) <= tol_borde:
                        cercanos.append(idx)
                if len(cercanos) == 1:
                    flechas.append((k, cercanos[0], cercanos[0], mask))
                    continue
            if e1 is not None and e2 is not None:
                if e1 == e2:
                    flechas.append((k, e1, e2, mask))
                else:
                    d1 = _densidad_punta(sin_circ, p1[0], p1[1], radio_punta)
                    d2 = _densidad_punta(sin_circ, p2[0], p2[1], radio_punta)
                    origen, destino = (e2, e1) if d1 >= d2 else (e1, e2)
                    flechas.append((k, origen, destino, mask))
                continue
            if (e1 is not None) ^ (e2 is not None):
                # Posible autobucle (un extremo en el borde y el otro es el ápice del lazo)
                # o flecha de estado inicial (un extremo libre en el espacio, punta en el círculo)
                e_toca = e1 if e1 is not None else e2
                p_toca = p1 if e1 is not None else p2
                p_libre = p2 if e1 is not None else p1
                # Comprobar si el trazo entra al círculo en DOS zonas separadas (autobucle)
                cx, cy, r, _d = circulos[e_toca]
                ys, xs = np.where(mask)
                cerca_mask = np.abs(np.hypot(xs - cx, ys - cy) - r) <= tol_borde
                cxs, cys = xs[cerca_mask], ys[cerca_mask]
                sep_max = 0.0
                if cxs.size >= 2:
                    dx = cxs - cxs[0]
                    dy = cys - cys[0]
                    i_far = int(np.argmax(dx * dx + dy * dy))
                    sep_max = float(math.hypot(int(cxs[i_far] - cxs[0]), int(cys[i_far] - cys[0])))
                if sep_max >= max(14, int(0.45 * r)):
                    flechas.append((k, e_toca, e_toca, mask))
                else:
                    # Flecha de entrada inicial: la punta debe estar cerca del círculo
                    if _densidad_punta(sin_circ, p_toca[0], p_toca[1], radio_punta) >= _densidad_punta(
                        sin_circ, p_libre[0], p_libre[1], radio_punta
                    ):
                        flecha_ini = e_toca
                continue
        # No es flecha: candidato a glifo de etiqueta
        if w <= 2 * r_med and h <= r_med:
            comp_texto.append((k, x, y, x + w, y + h))

    # Agrupar componentes de texto cercanos en etiquetas completas (p. ej. «0 / 1» o «0, 1»)
    if cancelacion is not None:
        cancelacion.tramo(70, 95)
    grupos_txt: list[list[tuple[int, int, int, int, int]]] = []
    margen_x = max(14, int(0.35 * r_med))
    margen_y = max(10, int(0.25 * r_med))
    for item in sorted(comp_texto, key=lambda c: (c[2], c[1])):
        _k, x0, y0, x1, y1 = item
        fusion: list[int] = []
        for gi, gr in enumerate(grupos_txt):
            for _gk, gx0, gy0, gx1, gy1 in gr:
                if (x0 <= gx1 + margen_x and x1 + margen_x >= gx0
                        and y0 <= gy1 + margen_y and y1 + margen_y >= gy0):
                    fusion.append(gi)
                    break
        if not fusion:
            grupos_txt.append([item])
        else:
            base = grupos_txt[fusion[0]]
            base.append(item)
            for gi in reversed(fusion[1:]):
                base.extend(grupos_txt.pop(gi))

    # Leer cada grupo de texto con OCR y asociarlo a la flecha más cercana
    etiquetas: list[tuple[tuple[int, int, int, int], str, int]] = []
    for gi, gr in enumerate(grupos_txt):
        if cancelacion is not None:
            cancelacion.comprobar()
            cancelacion.parte(gi, len(grupos_txt))
        x0 = min(c[1] for c in gr)
        y0 = min(c[2] for c in gr)
        x1 = max(c[3] for c in gr)
        y1 = max(c[4] for c in gr)
        # Máscara limpia con solo los componentes del grupo (dilatada 1 px para conservar el antialiasing)
        mascara_g = np.zeros((y1 - y0, x1 - x0), dtype=np.uint8)
        for k_id, cx0, cy0, cx1, cy1 in gr:
            mascara_g[cy0 - y0:cy1 - y0, cx0 - x0:cx1 - x0][lab[cy0:cy1, cx0:cx1] == k_id] = 1
        mascara_g = cv2.dilate(mascara_g, np.ones((3, 3), np.uint8))
        rec = np.where(mascara_g > 0, gris[y0:y1, x0:x1], 255).astype(np.uint8)
        txt, conf = _ocr_recorte(rec, psm=7, whitelist="01/,;-xX", cancelacion=cancelacion)
        if txt and (txt.startswith("/") or txt.endswith("/")):
            # Si algún dígito de una etiqueta Mealy («0/1») toca la curva del arco y quedó
            # absorbido en la componente de la flecha, ensanchar la ventana en gris recortando
            # 2 px del borde que toca el trazo para recuperar ambos lados de «/».
            h_et = y1 - y0
            dx = max(4, int(0.8 * h_et))
            nx0, nx1 = max(0, x0 - dx), min(gris.shape[1], x1 + dx)
            for ny0, ny1 in (
                (max(0, y0 - 1), max(y0 + 3, y1 - 2)),
                (min(y1 - 3, y0 + 2), min(gris.shape[0], y1 + 1)),
            ):
                t2, c2 = _ocr_recorte(
                    gris[ny0:ny1, nx0:nx1], psm=7, whitelist="01/,;-xX", cancelacion=cancelacion
                )
                if t2 and "/" in t2 and not t2.startswith("/") and not t2.endswith("/"):
                    txt, conf = t2, c2
                    x0, y0, x1, y1 = nx0, ny0, nx1, ny1
                    break
        if txt:
            etiquetas.append(((x0, y0, x1, y1), txt, conf))

    # Asociar cada etiqueta a la flecha cuya tinta quede más cerca del centro de la etiqueta
    por_flecha: dict[int, list[tuple[float, tuple[int, int, int, int], str, int]]] = {}
    flecha_pts = [(idx, np.where(mask)) for idx, (_k, _o, _d, mask) in enumerate(flechas)]
    for caja, txt, conf in etiquetas:
        lx, ly = (caja[0] + caja[2]) / 2.0, (caja[1] + caja[3]) / 2.0
        mejor: tuple[float, int] | None = None
        for idx, (fys, fxs) in flecha_pts:
            dist = float(np.hypot(fxs - lx, fys - ly).min())
            if mejor is None or dist < mejor[0]:
                mejor = (dist, idx)
        if mejor is not None and mejor[0] <= max(45, 1.8 * r_med):
            por_flecha.setdefault(mejor[1], []).append((mejor[0], caja, txt, conf))

    arcos: list[ArcoImg] = []
    for idx, (_k, origen, destino, _mask) in enumerate(flechas):
        asoc = por_flecha.get(idx, [])
        if asoc:
            asoc.sort(key=lambda t: (t[1][1], t[1][0]))
            texto = ", ".join(t[2] for t in asoc)
            conf = min(t[3] for t in asoc)
            caja = (
                min(t[1][0] for t in asoc),
                min(t[1][1] for t in asoc),
                max(t[1][2] for t in asoc),
                max(t[1][3] for t in asoc),
            )
        else:
            texto, conf, caja = "", 0, (0, 0, 0, 0)
        arcos.append(ArcoImg(origen=origen, destino=destino, texto=texto, confianza=conf, caja=caja))

    if cancelacion is not None:
        cancelacion.tramo(95, 100)
    return DibujoDiagramaEstados(
        estados=tuple(estados),
        arcos=tuple(arcos),
        inicial=flecha_ini,
        grosor=g,
    )


__all__ = ["DibujoDiagramaEstados", "diagrama_estados"]
