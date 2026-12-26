# SPDX-License-Identifier: MIT
"""Lectura local de esquemas de circuitos dibujados en imagen (OpenCV + Tesseract, sin red).

Alcance declarado (fail-closed):
- Esquemas planos con cables ortogonales y componentes de 2 terminales etiquetados
  (``R``, ``C``, ``L``, ``V``, ``I``) dibujados como bloques/símbolos cerrados con su
  referencia y valor (p. ej. ``R1 10k``, ``V1 12V``, ``C1 100nF``) y nodo de referencia
  ``GND`` / ``0`` (o bus inferior común).
- No inventa conexiones ni valores: si un componente no toca exactamente 2 redes distintas
  o no se detectan componentes válidos, falla cerrado o devuelve avisos explícitos.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.errors import InfrastructureError
from academic_core.infrastructure import vision as V

_REF_RE = re.compile(r"^(?P<kind>[RCLVI])(?P<idx>\d+|L|S|F|IN|OUT)$", re.IGNORECASE)
_VAL_RE = re.compile(
    r"^(?P<num>\d+(?:[.,]\d+)?)\s*(?P<unit>(?:[kKmMuUµμnNpPfF]?(?:ohm|ohms|Ω|Ω|F|H|V|A)|[kKmM]))?$",
    re.IGNORECASE,
)
_REF_VAL_RE = re.compile(
    r"^(?P<ref>[RCLVI](?:\d+|L|S|F))\s*[=:]?\s*(?P<val>\d+(?:[.,]\d+)?\s*(?:[kKmMuUµμnNpPfF]?(?:ohm|ohms|Ω|Ω|F|H|V|A)|[kKmM])?)$",
    re.IGNORECASE,
)
_GND_RE = re.compile(r"^(?:GND|0V?|MASA|TIERRA)$", re.IGNORECASE)


class EsquemaFotoError(InfrastructureError):
    """Error al reconocer un esquema de circuito desde imagen (falla cerrado)."""


@dataclass(frozen=True)
class ComponenteFoto:
    ref: str
    valor: str
    nodo_a: str
    nodo_b: str
    caja: V.Caja
    confianza: int


@dataclass(frozen=True)
class EsquemaFoto:
    netlist: str
    componentes: tuple[ComponenteFoto, ...]
    nodos: tuple[str, ...]
    avisos: tuple[str, ...]
    es_valido: bool


def _normaliza_valor_spice(kind: str, raw: str) -> str | None:
    s = raw.strip().replace(",", ".").replace("Ω", "ohm").replace("Ω", "ohm").replace("µ", "u").replace("μ", "u")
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


def _centro(c: V.Caja) -> tuple[float, float]:
    return (c.x0 + c.x1) / 2.0, (c.y0 + c.y1) / 2.0


def _emparejar_etiquetas(palabras: list[V.PalabraOCR]) -> tuple[list[tuple[str, str, V.Caja, int]], list[V.Caja]]:
    """Extrae pares (ref, valor_spice, caja_union, confianza) y cajas de etiquetas GND."""
    usadas: set[int] = set()
    pares: list[tuple[str, str, V.Caja, int]] = []
    gnds: list[V.Caja] = []

    def _clean(t: str) -> str:
        c = t.strip().strip(",;.")
        c = re.sub(r"^([RCLVI])l$", r"\g<1>1", c)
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

    # Emparejar ref y valor en palabras vecinas (p.ej. "R1" + "10k" o "R1" + "=" + "10" + "kohm")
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
            # Combinar con palabra siguiente si es unidad suelta ("10" + "kohm" / "12" + "V")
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
            if dist < mejor_dist and dist <= max(w.caja.alto * 6.0, 140.0):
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
    return pares, gnds


def _detectar_cuerpos(binaria, cajas_texto: list[V.Caja]) -> list[V.Caja]:
    """Detecta cuerpos cerrados de componentes (rectángulos de R/L o círculos de V/I) en la imagen."""
    cv2, np = V._cv()
    h, w = binaria.shape[:2]
    sin_txt = binaria.copy()
    for c in cajas_texto:
        x0, y0 = max(0, c.x0 - 4), max(0, c.y0 - 4)
        x1, y1 = min(w, c.x1 + 4), min(h, c.y1 + 4)
        sin_txt[y0:y1, x0:x1] = 0

    # Buscar regiones interiores cerradas (componentes conexos del fondo rodeados por tinta)
    inv = (sin_txt == 0).astype(np.uint8)
    n_lab, labels, stats, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    cuerpos: list[V.Caja] = []
    area_img = h * w
    for idx in range(1, n_lab):
        x = int(stats[idx, cv2.CC_STAT_LEFT])
        y = int(stats[idx, cv2.CC_STAT_TOP])
        bw = int(stats[idx, cv2.CC_STAT_WIDTH])
        bh = int(stats[idx, cv2.CC_STAT_HEIGHT])
        area = int(stats[idx, cv2.CC_STAT_AREA])
        # Descartar el fondo exterior (toca borde) y lazos grandes del propio circuito
        if x <= 1 or y <= 1 or x + bw >= w - 1 or y + bh >= h - 1:
            continue
        if area < 150 or area > area_img * 0.08:
            continue
        ratio = max(bw / max(bh, 1), bh / max(bw, 1))
        if ratio > 4.5:
            continue
        fill = area / max(bw * bh, 1)
        if fill < 0.55:
            continue
        # Expandir unos píxeles para cubrir el contorno del símbolo
        cuerpos.append(V.Caja(max(0, x - 5), max(0, y - 5), min(w, x + bw + 5), min(h, y + bh + 5)))
    return cuerpos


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
    binaria = V.tinta(gris)
    h, w = binaria.shape[:2]

    # 1) OCR disperso (psm=11) para localizar etiquetas (R1, 10k, V1, 12V, GND...)
    palabras = V.palabras(gris, psm=11, idioma="eng")
    pares, gnds = _emparejar_etiquetas(palabras)
    if not pares:
        raise EsquemaFotoError("no se han reconocido etiquetas de componentes (R1, C1, V1…) con su valor en la imagen")

    cajas_texto = [p.caja for p in palabras]
    cuerpos = _detectar_cuerpos(binaria, cajas_texto)
    if not cuerpos:
        raise EsquemaFotoError("no se han detectado cuerpos de componentes cerrados en el esquema")

    # 2) Emparejar cada etiqueta (ref, valor) con el cuerpo más cercano
    asignados: list[tuple[str, str, V.Caja, int]] = []
    cuerpos_usados: set[int] = set()
    for ref, val, caja_lbl, conf in pares:
        mejor_k = None
        mejor_d = 1e9
        for k, body in enumerate(cuerpos):
            if k in cuerpos_usados:
                continue
            bx, by = _centro(body)
            lx, ly = _centro(caja_lbl)
            d = math.hypot(bx - lx, by - ly)
            if d < mejor_d and d <= max(body.ancho, body.alto) * 3.5 + 80:
                mejor_d = d
                mejor_k = k
        if mejor_k is not None:
            cuerpos_usados.add(mejor_k)
            asignados.append((ref, val, cuerpos[mejor_k], conf))

    if not asignados:
        raise EsquemaFotoError("no se pudo asociar ninguna etiqueta de componente con un cuerpo del esquema")

    # 3) Extraer redes eléctricas (cables) eliminando cuerpos de componentes y etiquetas de texto
    cables = binaria.copy()
    for c in cajas_texto:
        cables[max(0, c.y0 - 3) : min(h, c.y1 + 3), max(0, c.x0 - 3) : min(w, c.x1 + 3)] = 0
    for _ref, _val, body, _conf in asignados:
        cables[max(0, body.y0 - 2) : min(h, body.y1 + 2), max(0, body.x0 - 2) : min(w, body.x1 + 2)] = 0

    # Dilatar 1 px para cerrar micro-cortes en esquinas de cables
    kernel = np.ones((3, 3), np.uint8)
    cables_clean = cv2.morphologyEx(cables, cv2.MORPH_CLOSE, kernel)
    n_nets, net_map, net_stats, _ = cv2.connectedComponentsWithStats(cables_clean, connectivity=8)

    redes_validas = {
        idx
        for idx in range(1, n_nets)
        if int(net_stats[idx, cv2.CC_STAT_AREA]) >= 25
        and max(int(net_stats[idx, cv2.CC_STAT_WIDTH]), int(net_stats[idx, cv2.CC_STAT_HEIGHT])) >= 12
    }
    if len(redes_validas) < 2:
        raise EsquemaFotoError("no se distinguen al menos dos nodos de cableado en el esquema")

    # 4) Determinar qué dos redes toca cada componente
    avisos: list[str] = ["Reconocido automáticamente desde imagen: revisa nodos y valores antes de resolver."]
    bruto_comp: list[tuple[str, str, int, int, V.Caja, int]] = []
    for ref, val, body, conf in asignados:
        x0, y0 = max(0, body.x0 - 12), max(0, body.y0 - 12)
        x1, y1 = min(w, body.x1 + 12), min(h, body.y1 + 12)
        patch = net_map[y0:y1, x0:x1]
        tocadas = []
        for idx in sorted(set(int(v) for v in np.unique(patch)) & redes_validas):
            ys, xs = np.where(patch == idx)
            cx_net = x0 + float(np.mean(xs))
            cy_net = y0 + float(np.mean(ys))
            tocadas.append((idx, cx_net, cy_net))
        if len(tocadas) != 2:
            avisos.append(f"{ref}: toca {len(tocadas)} redes (se esperaban 2); requiere revisión manual.")
            continue
        # Orden determinista: si el cuerpo es más alto que ancho → arriba a abajo; si no → izquierda a derecha
        if body.alto >= body.ancho:
            tocadas.sort(key=lambda t: t[2])
        else:
            tocadas.sort(key=lambda t: t[1])
        bruto_comp.append((ref, val, tocadas[0][0], tocadas[1][0], body, conf))

    if not bruto_comp:
        raise EsquemaFotoError("ningún componente quedó conectado exactamente entre dos nodos claros")

    # 5) Identificar nodo de masa (0): por etiqueta GND/0 o por el bus inferior común
    gnd_id: int | None = None
    for gbox in gnds:
        x0, y0 = max(0, gbox.x0 - 25), max(0, gbox.y0 - 25)
        x1, y1 = min(w, gbox.x1 + 25), min(h, gbox.y1 + 25)
        cands = set(int(v) for v in np.unique(net_map[y0:y1, x0:x1])) & redes_validas
        if cands:
            gnd_id = next(iter(cands))
            break
    if gnd_id is None:
        usados_ids = {a for _, _, a, b, _, _ in bruto_comp for a in (a, b)}
        # Bus inferior: mayor coordenada y media entre los nodos tocados
        gnd_id = max(usados_ids, key=lambda idx: int(net_stats[idx, cv2.CC_STAT_TOP]) + int(net_stats[idx, cv2.CC_STAT_HEIGHT]))
        avisos.append("No se leyó etiqueta GND/0: se asignó la masa (0) al bus inferior.")

    # Renombrar nodos de forma limpia y determinista
    usados_orden = sorted({n for _, _, a, b, _, _ in bruto_comp for n in (a, b) if n != gnd_id})
    nombres = {gnd_id: "0", **{nid: f"n{k}" for k, nid in enumerate(usados_orden, 1)}}

    componentes: list[ComponenteFoto] = []
    lineas_spice: list[str] = []
    for ref, val, na, nb, body, conf in sorted(bruto_comp, key=lambda item: (0 if item[0].startswith(("V", "I")) else 1, item[0])):
        sa, sb = nombres[na], nombres[nb]
        componentes.append(ComponenteFoto(ref=ref, valor=val, nodo_a=sa, nodo_b=sb, caja=body, confianza=conf))
        lineas_spice.append(f"{ref} {sa} {sb} {val}")

    es_valido = len(componentes) == len(asignados) and len(componentes) >= 2
    return EsquemaFoto(
        netlist="\n".join(lineas_spice),
        componentes=tuple(componentes),
        nodos=tuple(["0", *(nombres[nid] for nid in usados_orden)]),
        avisos=tuple(avisos),
        es_valido=es_valido,
    )


__all__ = ["ComponenteFoto", "EsquemaFoto", "EsquemaFotoError", "leer_esquema_imagen"]
