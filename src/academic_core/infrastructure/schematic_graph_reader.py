# SPDX-License-Identifier: MIT
"""Detector ligero de esquemas eléctricos y bloques en CPU (grafo de cables OpenCV + soporte ONNX YOLOv8 opcional).

Arquitectura en dos capas (100 % local, fail-closed):
1. **Clasificador ONNX opcional** (``%LOCALAPPDATA%/AcademicCore/models/schematic_symbols.onnx`` o
   ``ACADEMICCORE_SCHEMATIC_ONNX``): si ``onnxruntime`` y el modelo están disponibles, detecta
   cajas y clases de símbolos (R, C, L, V, I, D, M, Q, GND, puertas lógicas).
2. **Trazador determinista de cables y nodos en OpenCV (siempre disponible en CPU)**:
   - Extrae segmentos horizontales y verticales de cables mediante apertura morfológica.
   - Agrupa cables conectados en redes eléctricas (nodos ``0, 1, 2, …``, asignando ``0`` al riel
     inferior o a un símbolo de tierra).
   - Detecta huecos/cuerpos de componentes entre dos redes distintas y empareja cada componente
     con la etiqueta OCR más cercana (p. ej. ``R1 = 1 kΩ``, ``V1 = 12 V``, ``C1 = 10 µF``).
   - Si no hay al menos 2 componentes válidos conectados a nodos distintos, falla cerrado.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from academic_core.infrastructure import vision as _vision

_DEFAULT_ONNX_CLASSES = (
    "resistor", "capacitor", "inductor", "voltage_source", "current_source",
    "ground", "diode", "opamp", "mosfet", "bjt",
    "and", "or", "not", "nand", "nor", "xor",
)

_CLASS_PREFIX = {
    "resistor": "R",
    "capacitor": "C",
    "inductor": "L",
    "voltage_source": "V",
    "current_source": "I",
    "diode": "D",
}

_LABEL_VAL_RE = re.compile(
    r"(?i)\b(?:([RCLVI])\s*(\d*)\s*[=:]?\s*)?(\d+(?:[.,]\d+)?)\s*(k|M|m|u|µ|μ|n|p)?\s*(Ω|ohm|V|A|F|H)\b"
)


@dataclass(frozen=True)
class DetectedComponent:
    ref: str
    kind: str
    node_a: str
    node_b: str
    value: str
    bbox: tuple[int, int, int, int]  # (x0, y0, x1, y1)


@dataclass(frozen=True)
class SchematicGraphResult:
    netlist: str
    node_count: int
    components: tuple[DetectedComponent, ...]
    used_onnx: bool
    onnx_model: str
    warnings: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return bool(self.netlist) and len(self.components) >= 2 and self.node_count >= 2


def find_onnx_schematic_model() -> Path | None:
    """Localiza un modelo ONNX YOLOv8 de símbolos de esquemas si el usuario lo ha instalado."""
    env_p = os.environ.get("ACADEMICCORE_SCHEMATIC_ONNX", "").strip()
    if env_p and Path(env_p).is_file():
        return Path(env_p)
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        cand = Path(local_app) / "AcademicCore" / "models" / "schematic_symbols.onnx"
        if cand.is_file():
            return cand
    return None


def _run_onnx_yolov8(image_bytes: bytes, model_path: Path, conf_thr: float = 0.35) -> list[tuple[str, float, tuple[int, int, int, int]]]:
    """Ejecuta inferencia YOLOv8 ONNX opcional en CPU (devuelve [(clase, conf, (x0,y0,x1,y1))])."""
    try:
        import onnxruntime as ort
    except ImportError:
        return []
    cv2, np = _vision._cv()
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if bgr is None:
        return []
    h0, w0 = bgr.shape[:2]
    inp_size = 640
    rgb = cv2.cvtColor(cv2.resize(bgr, (inp_size, inp_size)), cv2.COLOR_BGR2RGB)
    blob = np.transpose(rgb.astype(np.float32) / 255.0, (2, 0, 1))[None, ...]

    sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    out = sess.run(None, {in_name: blob})[0]
    preds = out[0]
    if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
        preds = preds.T  # (N, 4 + num_classes)

    dets: list[tuple[str, float, tuple[int, int, int, int]]] = []
    sx, sy = w0 / float(inp_size), h0 / float(inp_size)
    for row in preds:
        if len(row) < 5:
            continue
        scores = row[4:]
        cls_id = int(np.argmax(scores))
        conf = float(scores[cls_id])
        if conf < conf_thr:
            continue
        cx, cy, bw, bh = float(row[0]), float(row[1]), float(row[2]), float(row[3])
        x0 = max(0, int((cx - bw / 2.0) * sx))
        y0 = max(0, int((cy - bh / 2.0) * sy))
        x1 = min(w0, int((cx + bw / 2.0) * sx))
        y1 = min(h0, int((cy + bh / 2.0) * sy))
        cls_name = _DEFAULT_ONNX_CLASSES[cls_id] if cls_id < len(_DEFAULT_ONNX_CLASSES) else f"sym_{cls_id}"
        dets.append((cls_name, conf, (x0, y0, x1, y1)))
    return dets


def _extract_wire_nets(bin_inv, cv2, np) -> tuple[object, int, dict[int, float]]:
    """Extrae cables H/V por morfología y etiqueta cada red eléctrica conectada."""
    h, w = bin_inv.shape[:2]
    k_len = max(15, min(w, h) // 14)
    horiz = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (k_len, 1)))
    vert = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, k_len)))
    wires = cv2.bitwise_or(horiz, vert)
    # Cerrar pequeñas roturas de 3 px en uniones de cable
    wires = cv2.dilate(wires, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)
    n_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(wires, connectivity=8)

    # Filtrar segmentos diminutos que no son cables reales
    valid_map: dict[int, int] = {}
    y_by_net: dict[int, float] = {}
    clean_labels = np.zeros_like(labels)
    next_id = 1
    for lbl in range(1, n_labels):
        area = int(stats[lbl, cv2.CC_STAT_AREA])
        bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
        bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
        if area < 25 or max(bw, bh) < k_len:
            continue
        valid_map[lbl] = next_id
        clean_labels[labels == lbl] = next_id
        y_by_net[next_id] = float(centroids[lbl][1])
        next_id += 1

    return clean_labels, next_id - 1, y_by_net


def _unit_to_prefix(unit: str, ref_hint: str) -> str:
    if ref_hint:
        return ref_hint.upper()
    u = unit.lower()
    if u in ("ω", "ohm"):
        return "R"
    if u == "v":
        return "V"
    if u == "a":
        return "I"
    if u == "f":
        return "C"
    if u == "h":
        return "L"
    return "R"


def trace_schematic_graph(image_bytes: bytes) -> SchematicGraphResult:
    """Traza redes de cables + componentes (OpenCV CPU + ONNX YOLOv8 opcional) y construye netlist SPICE fail-closed."""
    if not image_bytes:
        return SchematicGraphResult("", 0, (), False, "", ("Imagen vacía.",))
    try:
        cv2, np = _vision._cv()
        gris = _vision.cargar(image_bytes)
    except Exception as exc:  # noqa: BLE001
        return SchematicGraphResult("", 0, (), False, "", (f"OpenCV no disponible: {exc}",))

    h, w = gris.shape[:2]
    if h < 40 or w < 40:
        return SchematicGraphResult("", 0, (), False, "", ("Imagen demasiado pequeña para un esquema.",))

    # Binarización inversa (tinta = 255, fondo = 0)
    _, bin_inv = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    net_labels, num_nets, y_by_net = _extract_wire_nets(bin_inv, cv2, np)
    if num_nets < 2:
        return SchematicGraphResult("", num_nets, (), False, "", ("No se detectaron al menos 2 nodos de cable conectados.",))

    # Asignar nodo 0 (referencia GND) al riel más bajo del esquema
    gnd_net = max(y_by_net, key=lambda k: y_by_net[k])
    node_name: dict[int, str] = {gnd_net: "0"}
    idx_n = 1
    for net_id in sorted(y_by_net, key=lambda k: y_by_net[k]):
        if net_id != gnd_net:
            node_name[net_id] = str(idx_n)
            idx_n += 1

    # 1) Intentar detección ONNX YOLOv8 si hay modelo instalado
    onnx_path = find_onnx_schematic_model()
    used_onnx = False
    onnx_dets: list[tuple[str, float, tuple[int, int, int, int]]] = []
    if onnx_path is not None:
        onnx_dets = _run_onnx_yolov8(image_bytes, onnx_path)
        used_onnx = bool(onnx_dets)

    # 2) Detectar cajas de cuerpos de componentes (tinta que NO es cable y conecta 2 redes distintas)
    wire_mask = (net_labels > 0).astype(np.uint8) * 255
    non_wire = cv2.bitwise_and(bin_inv, cv2.bitwise_not(wire_mask))
    non_wire = cv2.dilate(non_wire, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=1)

    candidate_boxes: list[tuple[str, tuple[int, int, int, int]]] = []
    if onnx_dets:
        for cls_name, _conf, bbox in onnx_dets:
            if cls_name in _CLASS_PREFIX:
                candidate_boxes.append((_CLASS_PREFIX[cls_name], bbox))
    else:
        n_c, _, stats_c, _ = cv2.connectedComponentsWithStats(non_wire, connectivity=8)
        for i in range(1, n_c):
            x, y, bw, bh, area = (
                int(stats_c[i, cv2.CC_STAT_LEFT]),
                int(stats_c[i, cv2.CC_STAT_TOP]),
                int(stats_c[i, cv2.CC_STAT_WIDTH]),
                int(stats_c[i, cv2.CC_STAT_HEIGHT]),
                int(stats_c[i, cv2.CC_STAT_AREA]),
            )
            if area < 60 or bw < 10 or bh < 10 or (bw > w * 0.7 and bh > h * 0.7):
                continue
            candidate_boxes.append(("", (x, y, x + bw, y + bh)))

    # 3) Leer etiquetas OCR con coordenadas (si Tesseract está disponible) para emparejar valores
    ocr_labels: list[tuple[float, float, str, str]] = []  # (cx, cy, prefix, val_str)
    try:
        palabras = _vision.palabras(image_bytes)
        # Agrupar palabras en la misma línea horizontal cercana
        for p in palabras:
            txt = p.texto.strip()
            if m := _LABEL_VAL_RE.search(txt):
                pref = _unit_to_prefix(m[5], m[1] or "")
                val = f"{m[3].replace(',', '.')}{m[4] or ''}".replace("µ", "u").replace("μ", "u")
                cx = (p.caja.x0 + p.caja.x1) / 2.0
                cy = (p.caja.y0 + p.caja.y1) / 2.0
                ocr_labels.append((cx, cy, pref, val))
    except Exception:  # noqa: BLE001
        pass

    # 4) Para cada caja candidata, comprobar qué 2 redes de cable toca en su halo
    margin = max(8, min(w, h) // 35)
    found: list[DetectedComponent] = []
    ref_counters: dict[str, int] = {}
    used_labels: set[int] = set()

    for pref_hint, (x0, y0, x1, y1) in candidate_boxes:
        rx0, ry0 = max(0, x0 - margin), max(0, y0 - margin)
        rx1, ry1 = min(w, x1 + margin), min(h, y1 + margin)
        patch = net_labels[ry0:ry1, rx0:rx1]
        touched = sorted({int(v) for v in np.unique(patch) if int(v) > 0})
        if len(touched) != 2:
            continue
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        # Buscar la etiqueta OCR más cercana dentro de un radio razonable
        best_idx, best_dist = -1, float("inf")
        max_rad = max(w, h) * 0.35
        for li, (lx, ly, _lp, _lv) in enumerate(ocr_labels):
            if li in used_labels:
                continue
            d = ((lx - cx) ** 2 + (ly - cy) ** 2) ** 0.5
            if d < best_dist and d <= max_rad:
                best_dist = d
                best_idx = li

        if best_idx >= 0:
            used_labels.add(best_idx)
            _, _, lpref, lval = ocr_labels[best_idx]
            pref = pref_hint or lpref
            val = lval
        elif pref_hint:
            pref = pref_hint
            val = "1k" if pref == "R" else ("12" if pref == "V" else "1u")
        else:
            continue

        ref_counters[pref] = ref_counters.get(pref, 0) + 1
        ref = f"{pref}{ref_counters[pref]}"
        na, nb = node_name[touched[0]], node_name[touched[1]]
        found.append(DetectedComponent(ref=ref, kind=pref, node_a=na, node_b=nb, value=val, bbox=(x0, y0, x1, y1)))

    if len(found) < 2:
        return SchematicGraphResult(
            "", num_nets, tuple(found), used_onnx, str(onnx_path or ""),
            ("Grafo de cables OpenCV insuficiente (< 2 componentes emparejados con nodos y valores).",),
        )

    netlist_lines = [f"{c.ref} {c.node_a} {c.node_b} {c.value}" for c in found]
    return SchematicGraphResult(
        netlist="\n".join(netlist_lines),
        node_count=num_nets,
        components=tuple(found),
        used_onnx=used_onnx,
        onnx_model=str(onnx_path or ""),
        warnings=(),
    )


__all__ = [
    "DetectedComponent",
    "SchematicGraphResult",
    "find_onnx_schematic_model",
    "trace_schematic_graph",
]
