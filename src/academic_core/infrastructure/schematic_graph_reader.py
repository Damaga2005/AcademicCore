# SPDX-License-Identifier: MIT
"""Detector ligero de esquemas eléctricos y bloques en CPU (grafo OpenCV + ONNX YOLOv8 con letterbox/NMS).

Arquitectura en dos capas (100 % local, fail-closed):
1. **Clasificador ONNX YOLOv8 opcional** (``%LOCALAPPDATA%/AcademicCore/models/schematic_symbols.onnx`` o
   ``ACADEMICCORE_SCHEMATIC_ONNX``): inferencia con *letterbox* manteniendo relación de aspecto + NMS
   (``cv2.dnn.NMSBoxes``) en ``CPUExecutionProvider``.
2. **Trazador determinista de cables, nodos y geometría en OpenCV (siempre disponible en CPU)**:
   - Extrae cables H/V por morfología y etiqueta redes conectadas (nodos ``0, 1, 2, …``).
   - Detecta el riel de masa (``0``) por símbolo de tierra o riel inferior.
   - Clasifica geometría básica de cuerpos (círculo → fuente ``V/I``, barras paralelas → condensador ``C``,
     cuerpo alargado → resistencia ``R``) y agrupa palabras OCR adyacentes en la misma línea
     (p. ej. ``"100"`` + ``"Ω"`` o ``"R1"`` + ``"="`` + ``"1"`` + ``"kΩ"``).
   - Genera opcionalmente una imagen PNG anotada (``annotated_png``) con los nodos ``N0 (GND), N1, N2…``
     y las cajas de componentes detectados para inspección inmediata en la interfaz QML.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from academic_core.infrastructure import vision as _vision

_DEFAULT_ONNX_CLASSES = (
    "resistor", "capacitor", "inductor", "voltage_source", "current_source",
    "ground", "diode", "led", "zener", "opamp", "mosfet", "bjt",
    "transformer", "switch", "vcvs", "vccs", "cccs", "ccvs",
    "and", "or", "not", "nand", "nor", "xor", "xnor", "flipflop", "mux",
)

_CLASS_PREFIX = {
    "resistor": "R",
    "capacitor": "C",
    "inductor": "L",
    "voltage_source": "V",
    "current_source": "I",
    "diode": "D",
    "led": "D",
    "zener": "D",
    "opamp": "U",
    "mosfet": "M",
    "bjt": "Q",
    "transformer": "T",
    "switch": "S",
    "vcvs": "E",
    "cccs": "F",
    "vccs": "G",
    "ccvs": "H",
}

_LABEL_VAL_RE = re.compile(
    r"(?i)(?:\b([RCLVIDQMUSTEFGHZ])\s*(\d*)\s*[=:]?\s*)?(\d+(?:[.,]\d+)?)\s*(k|M|m|u|µ|μ|n|p)?\s*(Ω|Ω|ohm|V|A|F|H|Hz|S|W)\b"
)

# Catálogo de materiales conductores, semiconductores y dieléctricos habituales en ETSETB (AC, CEM, DE, EAFO)
_MATERIAL_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)\b(?:cobre|coure|copper|Cu)\b"), "Cobre (Cu: ρ=1.68e-8 Ω·m, γ=56 m/(Ω·mm²))"),
    (re.compile(r"(?i)\b(?:aluminio|alumini|aluminum|Al)\b"), "Aluminio (Al: ρ=2.82e-8 Ω·m, γ=35 m/(Ω·mm²))"),
    (re.compile(r"(?i)\b(?:plata|silver|Ag)\b"), "Plata (Ag: ρ=1.59e-8 Ω·m)"),
    (re.compile(r"(?i)\b(?:oro|or|gold|Au)\b"), "Oro (Au: ρ=2.44e-8 Ω·m)"),
    (re.compile(r"(?i)\b(?:silicio|silici|silicon|\bSi\b)\b"), "Silicio (Si: V_γ=0.7 V, E_g=1.12 eV, ε_r=11.7)"),
    (re.compile(r"(?i)\b(?:germanio|germani|germanium|\bGe\b)\b"), "Germanio (Ge: V_γ=0.3 V, E_g=0.67 eV, ε_r=16)"),
    (re.compile(r"(?i)\b(?:GaAs|arseniuro\s+de\s+galio)\b"), "GaAs (E_g=1.42 eV, ε_r=12.9)"),
    (re.compile(r"(?i)\b(?:SiO2|dióxido\s+de\s+silicio|òxid\s+de\s+silici)\b"), "SiO2 (ε_r=3.9)"),
    (re.compile(r"(?i)\b(?:FR4|FR-4)\b"), "FR4 (ε_r=4.4)"),
    (re.compile(r"(?i)\b(?:vidrio|vidre|glass)\b"), "Vidrio (n≈1.5)"),
    (re.compile(r"(?i)\b(?:agua|aigua|water)\b"), "Agua (n≈1.33)"),
)


def extract_materials_from_text(text: str) -> tuple[str, ...]:
    """Detecta materiales conductores, semiconductores y dieléctricos citados en una figura o enunciado."""
    found: list[str] = []
    for pat, desc in _MATERIAL_PATTERNS:
        if pat.search(text):
            found.append(desc)
    return tuple(found)


@dataclass(frozen=True)
class DetectedComponent:
    ref: str
    kind: str
    node_a: str
    node_b: str
    value: str
    bbox: tuple[int, int, int, int]  # (x0, y0, x1, y1)
    node_c: str = ""


@dataclass(frozen=True)
class SchematicGraphResult:
    netlist: str
    node_count: int
    components: tuple[DetectedComponent, ...]
    used_onnx: bool
    onnx_model: str
    warnings: tuple[str, ...] = ()
    annotated_png: bytes = b""
    materials: tuple[str, ...] = ()
    confidence: float = 0.0
    deskew_deg: float = 0.0

    @property
    def ok(self) -> bool:
        return bool(self.netlist) and len(self.components) >= 2 and self.node_count >= 2

    @property
    def independent_meshes(self) -> int:
        """Mejora 37: número de mallas independientes M = B - N + 1 (fórmula topológica de Euler)."""
        if self.node_count < 2 or not self.components:
            return 0
        return max(0, len(self.components) - self.node_count + 1)

    def to_spice_deck(self, title: str = "Esquema AcademicCore") -> str:
        """Mejora 36: genera un fichero SPICE completo con cabecera, análisis .op y .end."""
        if not self.netlist:
            return ""
        return f"* {title}\n{self.netlist.strip()}\n.op\n.end\n"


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


def _build_canonical_symbol_templates(cv2, np) -> dict[str, list]:
    """Genera plantillas binarias canónicas IEEE/IEC y puertas lógicas (0°/90°/180°/270°) para CPU."""
    sz = 48
    out: dict[str, list] = {}

    def _rot4(img):
        r90 = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        r180 = cv2.rotate(img, cv2.ROTATE_180)
        r270 = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        return [img, r90, r180, r270]

    # R europeo (rectángulo) y americano (zigzag)
    r_box = np.zeros((sz, sz), dtype=np.uint8)
    cv2.rectangle(r_box, (8, 16), (40, 32), 255, 2)
    r_zig = np.zeros((sz, sz), dtype=np.uint8)
    pts_z = np.array([[6, 24], [12, 14], [18, 34], [24, 14], [30, 34], [36, 14], [42, 24]], np.int32)
    cv2.polylines(r_zig, [pts_z], False, 255, 2)
    out["R"] = [r_box, cv2.rotate(r_box, cv2.ROTATE_90_CLOCKWISE), r_zig, cv2.rotate(r_zig, cv2.ROTATE_90_CLOCKWISE)]

    # C placas paralelas
    c_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.line(c_img, (20, 10), (20, 38), 255, 3)
    cv2.line(c_img, (28, 10), (28, 38), 255, 3)
    out["C"] = [c_img, cv2.rotate(c_img, cv2.ROTATE_90_CLOCKWISE)]

    # L bobina (3 arcos)
    l_img = np.zeros((sz, sz), dtype=np.uint8)
    for cx in (14, 24, 34):
        cv2.ellipse(l_img, (cx, 26), (5, 8), 0, 180, 360, 255, 2)
    out["L"] = [l_img, cv2.rotate(l_img, cv2.ROTATE_90_CLOCKWISE)]

    # V fuente DC (círculo) e I fuente de corriente (círculo con flecha)
    v_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.circle(v_img, (24, 24), 15, 255, 2)
    out["V"] = [v_img]

    i_img = v_img.copy()
    cv2.line(i_img, (24, 33), (24, 15), 255, 2)
    cv2.polylines(i_img, [np.array([[19, 20], [24, 14], [29, 20]], np.int32)], False, 255, 2)
    out["I"] = _rot4(i_img)

    # D diodo (triángulo + barra cátodo) y DZ Zener (barra con alas)
    d_img = np.zeros((sz, sz), dtype=np.uint8)
    tri = np.array([[14, 14], [14, 34], [30, 24]], np.int32)
    cv2.polylines(d_img, [tri], True, 255, 2)
    cv2.line(d_img, (32, 13), (32, 35), 255, 2)
    out["D"] = _rot4(d_img)

    dz_img = d_img.copy()
    cv2.line(dz_img, (32, 13), (37, 10), 255, 2)
    cv2.line(dz_img, (32, 35), (27, 38), 255, 2)
    out["DZ"] = _rot4(dz_img)

    # Q transistor BJT (barra base + colector/emisor oblicuos)
    q_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.line(q_img, (18, 12), (18, 36), 255, 3)
    cv2.line(q_img, (8, 24), (18, 24), 255, 2)
    cv2.line(q_img, (18, 18), (34, 10), 255, 2)
    cv2.line(q_img, (18, 30), (34, 38), 255, 2)
    out["Q"] = [q_img, cv2.flip(q_img, 1)]

    # M transistor MOSFET (puerta aislada + canal paralelo)
    m_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.line(m_img, (16, 12), (16, 36), 255, 2)
    cv2.line(m_img, (22, 12), (22, 36), 255, 2)
    cv2.line(m_img, (6, 24), (16, 24), 255, 2)
    cv2.line(m_img, (22, 14), (36, 14), 255, 2)
    cv2.line(m_img, (22, 34), (36, 34), 255, 2)
    out["M"] = [m_img, cv2.flip(m_img, 1)]

    # U operacional (triángulo grande)
    u_img = np.zeros((sz, sz), dtype=np.uint8)
    tri_u = np.array([[8, 8], [8, 40], [40, 24]], np.int32)
    cv2.polylines(u_img, [tri_u], True, 255, 2)
    out["U"] = [u_img, cv2.flip(u_img, 1)]

    # Puertas lógicas digitales: AND, OR, NOT, XOR
    and_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.line(and_img, (10, 12), (10, 36), 255, 2)
    cv2.line(and_img, (10, 12), (24, 12), 255, 2)
    cv2.line(and_img, (10, 36), (24, 36), 255, 2)
    cv2.ellipse(and_img, (24, 24), (12, 12), 0, -90, 90, 255, 2)
    out["AND"] = [and_img]

    or_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.ellipse(or_img, (6, 24), (10, 14), 0, -65, 65, 255, 2)
    cv2.ellipse(or_img, (14, 24), (24, 14), 0, -85, 85, 255, 2)
    out["OR"] = [or_img]

    not_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.polylines(not_img, [np.array([[10, 12], [10, 36], [30, 24]], np.int32)], True, 255, 2)
    cv2.circle(not_img, (35, 24), 4, 255, 2)
    out["NOT"] = [not_img]

    xor_img = or_img.copy()
    cv2.ellipse(xor_img, (2, 24), (10, 14), 0, -65, 65, 255, 2)
    out["XOR"] = [xor_img]

    # GND (3 barras decrecientes)
    g_img = np.zeros((sz, sz), dtype=np.uint8)
    cv2.line(g_img, (24, 8), (24, 22), 255, 2)
    cv2.line(g_img, (10, 22), (38, 22), 255, 2)
    cv2.line(g_img, (15, 29), (33, 29), 255, 2)
    cv2.line(g_img, (20, 36), (28, 36), 255, 2)
    out["GND"] = [g_img]
    return out


def _order_quad_points(pts, np):
    """Ordena 4 vértices en sentido horario: (sup-izq, sup-der, inf-der, inf-izq)."""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[int(np.argmin(s))]
    rect[2] = pts[int(np.argmax(s))]
    diff = np.diff(pts, axis=1).reshape(-1)
    rect[1] = pts[int(np.argmin(diff))]
    rect[3] = pts[int(np.argmax(diff))]
    return rect


def _rectify_perspective_quad(gris, cv2, np):
    """Rectifica perspectiva 3D (escorzo) si se detecta un cuadrilátero de hoja/marco no ortogonal (>= 30 % del área)."""
    h, w = gris.shape[:2]
    edges = cv2.Canny(cv2.GaussianBlur(gris, (5, 5), 0), 40, 140)
    edges = cv2.dilate(edges, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return gris, False
    cnt = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(cnt))
    if area < 0.25 * h * w:
        return gris, False
    perim = float(cv2.arcLength(cnt, True))
    approx = cv2.approxPolyDP(cnt, 0.03 * perim, True)
    if len(approx) != 4 or not cv2.isContourConvex(approx):
        return gris, False
    pts = _order_quad_points(approx.reshape(4, 2).astype(np.float32), np)
    # Comprobar si realmente hay perspectiva no rectangular (diferencia entre lados opuestos >= 6 %)
    top_w = float(np.linalg.norm(pts[1] - pts[0]))
    bot_w = float(np.linalg.norm(pts[2] - pts[3]))
    left_h = float(np.linalg.norm(pts[3] - pts[0]))
    right_h = float(np.linalg.norm(pts[2] - pts[1]))
    if min(top_w, bot_w, left_h, right_h) < 40:
        return gris, False
    w_ratio = abs(top_w - bot_w) / max(top_w, bot_w)
    h_ratio = abs(left_h - right_h) / max(left_h, right_h)
    if max(w_ratio, h_ratio) < 0.06:
        return gris, False
    dst_w = max(80, int(round(max(top_w, bot_w))))
    dst_h = max(80, int(round(max(left_h, right_h))))
    dst = np.array([[0, 0], [dst_w - 1, 0], [dst_w - 1, dst_h - 1], [0, dst_h - 1]], dtype=np.float32)
    mat = cv2.getPerspectiveTransform(pts, dst)
    warped = cv2.warpPerspective(gris, mat, (dst_w, dst_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    return warped, True


def _assess_and_sharpen_blur(gris, cv2) -> tuple[object, float, bool]:
    """Evalúa nitidez por varianza Laplaciana; aplica unsharp mask si hay borrosidad media, y marca borrosidad severa."""
    lap_var = float(cv2.Laplacian(gris, cv2.CV_64F).var())
    if lap_var < 12.0:
        return gris, round(lap_var, 1), True
    if lap_var < 120.0:
        blur = cv2.GaussianBlur(gris, (0, 0), 1.5)
        sharp = cv2.addWeighted(gris, 1.55, blur, -0.55, 0)
        return sharp, round(lap_var, 1), False
    return gris, round(lap_var, 1), False


def _preprocess_and_deskew(gris, cv2, np) -> tuple[object, object, float]:
    """Rectifica perspectiva 3D, restaura nitidez leve, aplana sombras y corrige inclinación (±45°) por Hough."""
    gris, _rectified = _rectify_perspective_quad(gris, cv2, np)
    gris, _lap_var, _severe_blur = _assess_and_sharpen_blur(gris, cv2)
    h, w = gris.shape[:2]
    # 1) Aplanamiento de fondo solo si hay gradiente de iluminación real (no degrada capturas digitales limpias)
    k = max(31, (min(h, w) // 8) | 1)
    bg = cv2.GaussianBlur(gris, (k, k), 0)
    bg_range = int(np.max(bg)) - int(np.min(bg))
    work = cv2.divide(gris, np.maximum(bg, 1), scale=255) if bg_range >= 25 else gris
    _, bin_inv = cv2.threshold(work, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # 2) Estimación de inclinación (deskew) a partir de segmentos rectos de cables
    deskew_deg = 0.0
    lines = cv2.HoughLinesP(bin_inv, 1, np.pi / 180.0, threshold=max(30, min(w, h) // 8), minLineLength=max(25, min(w, h) // 8), maxLineGap=6)
    if lines is not None and len(lines) >= 2:
        angles: list[float] = []
        for ln in np.asarray(lines).reshape(-1, 4):
            dx, dy = float(ln[2] - ln[0]), float(ln[3] - ln[1])
            ang = float(np.degrees(np.arctan2(dy, dx)))
            # Normalizar respecto a eje horizontal (0°) o vertical (±90°), hasta ±45°
            for ref in (-90.0, 0.0, 90.0, 180.0, -180.0):
                diff = ang - ref
                if -45.0 <= diff <= 45.0:
                    angles.append(diff)
                    break
        if len(angles) >= 2:
            med = float(np.median(angles))
            if 0.4 <= abs(med) <= 45.0:
                deskew_deg = round(med, 2)
                rot_m = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), med, 1.0)
                work = cv2.warpAffine(work, rot_m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
                _, bin_inv = cv2.threshold(work, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return work, bin_inv, deskew_deg


_CANON_TEMPLATES_CACHE: dict[str, list] | None = None


def _strip_small_text_blobs(crop_bin, cv2, np):
    """Elimina manchas pequeñas aisladas (texto/etiquetas solapadas) conservando el cuerpo principal del símbolo."""
    n_cc, labels, stats, _ = cv2.connectedComponentsWithStats(crop_bin, connectivity=8)
    if n_cc <= 2:
        return crop_bin
    areas = [int(stats[i, cv2.CC_STAT_AREA]) for i in range(1, n_cc)]
    max_a = max(areas) if areas else 0
    if max_a < 40:
        return crop_bin
    cleaned = np.zeros_like(crop_bin)
    h, w = crop_bin.shape[:2]
    for i in range(1, n_cc):
        area = int(stats[i, cv2.CC_STAT_AREA])
        bw = int(stats[i, cv2.CC_STAT_WIDTH])
        bh = int(stats[i, cv2.CC_STAT_HEIGHT])
        # Conservar el cuerpo principal y trazos estructurales (>= 18 % del mayor o placas/barras largas)
        if area >= max(18, int(max_a * 0.18)) or max(bw, bh) >= int(min(h, w) * 0.45):
            cleaned[labels == i] = 255
    return cleaned if int(np.count_nonzero(cleaned)) >= 15 else crop_bin


def _chamfer_similarity(bin_a, bin_b, cv2, np) -> float:
    """Similitud Chamfer simétrica en [0, 1]: tolera trazos a mano alzada deformados o desplazados."""
    inv_a = (bin_a == 0).astype(np.uint8) * 255
    inv_b = (bin_b == 0).astype(np.uint8) * 255
    dt_a = cv2.distanceTransform(inv_a, cv2.DIST_L2, 3)
    dt_b = cv2.distanceTransform(inv_b, cv2.DIST_L2, 3)
    pts_a = bin_a > 0
    pts_b = bin_b > 0
    if not np.any(pts_a) or not np.any(pts_b):
        return 0.0
    d_ab = float(np.mean(dt_b[pts_a]))
    d_ba = float(np.mean(dt_a[pts_b]))
    mean_d = 0.5 * (d_ab + d_ba)
    return float(np.exp(-mean_d / 6.5))


def classify_symbol_crop_cpu(crop_bin) -> tuple[str, float]:
    """Clasifica un recorte binario en CPU combinando correlación NCC + similitud Chamfer (tolerante a mano alzada)."""
    global _CANON_TEMPLATES_CACHE
    cv2, np = _vision._cv()
    if crop_bin is None or crop_bin.size == 0:
        return "", 0.0
    if _CANON_TEMPLATES_CACHE is None:
        _CANON_TEMPLATES_CACHE = _build_canonical_symbol_templates(cv2, np)
    cleaned = _strip_small_text_blobs(crop_bin.astype(np.uint8), cv2, np)
    resized = cv2.resize(cleaned, (48, 48), interpolation=cv2.INTER_AREA)
    _, resized_bin = cv2.threshold(resized, 64, 255, cv2.THRESH_BINARY)
    if int(np.count_nonzero(resized_bin)) < 15:
        return "", 0.0
    best_kind, best_score = "", 0.0
    for kind, tmpls in _CANON_TEMPLATES_CACHE.items():
        for tmpl in tmpls:
            ncc = float(cv2.matchTemplate(resized_bin, tmpl, cv2.TM_CCOEFF_NORMED)[0, 0])
            chamf = _chamfer_similarity(resized_bin, tmpl, cv2, np)
            score = max(ncc, 0.35 * max(0.0, ncc) + 0.65 * chamf)
            if score > best_score:
                best_kind, best_score = kind, score
    return (best_kind, round(best_score, 3)) if best_score >= 0.42 else ("", round(best_score, 3))


def _run_onnx_yolov8(
    image_bytes: bytes,
    model_path: Path,
    conf_thr: float = 0.35,
    iou_thr: float = 0.45,
) -> list[tuple[str, float, tuple[int, int, int, int]]]:
    """Ejecuta inferencia YOLOv8 ONNX con letterbox (sin deformar aspecto) + NMS en CPU."""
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
    inp = 640
    scale = min(inp / float(w0), inp / float(h0))
    nw, nh = int(round(w0 * scale)), int(round(h0 * scale))
    pad_x = (inp - nw) // 2
    pad_y = (inp - nh) // 2
    canvas = np.full((inp, inp, 3), 255, dtype=np.uint8)
    canvas[pad_y:pad_y + nh, pad_x:pad_x + nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_AREA)
    rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
    blob = np.transpose(rgb.astype(np.float32) / 255.0, (2, 0, 1))[None, ...]

    sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    out = sess.run(None, {in_name: blob})[0]
    preds = out[0]
    if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
        preds = preds.T

    boxes_xywh: list[list[int]] = []
    confs: list[float] = []
    cls_ids: list[int] = []
    for row in preds:
        if len(row) < 5:
            continue
        scores = row[4:]
        cls_id = int(np.argmax(scores))
        conf = float(scores[cls_id])
        if conf < conf_thr:
            continue
        cx, cy, bw, bh = float(row[0]), float(row[1]), float(row[2]), float(row[3])
        x0 = max(0, int(((cx - bw / 2.0) - pad_x) / scale))
        y0 = max(0, int(((cy - bh / 2.0) - pad_y) / scale))
        x1 = min(w0, int(((cx + bw / 2.0) - pad_x) / scale))
        y1 = min(h0, int(((cy + bh / 2.0) - pad_y) / scale))
        if x1 > x0 and y1 > y0:
            boxes_xywh.append([x0, y0, x1 - x0, y1 - y0])
            confs.append(conf)
            cls_ids.append(cls_id)

    if not boxes_xywh:
        return []
    keep = cv2.dnn.NMSBoxes(boxes_xywh, confs, conf_thr, iou_thr)
    dets: list[tuple[str, float, tuple[int, int, int, int]]] = []
    if len(keep) > 0:
        for idx in np.asarray(keep).flatten():
            x, y, bw, bh = boxes_xywh[int(idx)]
            cid = cls_ids[int(idx)]
            cname = _DEFAULT_ONNX_CLASSES[cid] if cid < len(_DEFAULT_ONNX_CLASSES) else f"sym_{cid}"
            dets.append((cname, confs[int(idx)], (x, y, x + bw, y + bh)))
    return dets


def _extract_wire_nets(bin_inv, cv2, np) -> tuple[object, int, dict[int, tuple[float, float]], list[tuple[int, int]], list[tuple[int, int]]]:
    """Extrae cables H/V y agrupa nodos por Union-Find separando cruces 4-vías sin punto de uniones reales (L/T/dot)."""
    h, w = bin_inv.shape[:2]
    k_len = max(14, min(w, h) // 14)
    horiz = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (k_len, 1)))
    vert = cv2.morphologyEx(bin_inv, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, k_len)))

    # Etiquetar segmentos horizontales y verticales por separado
    nh, h_lbl, h_stats, h_cent = cv2.connectedComponentsWithStats(horiz, connectivity=8)
    nv, v_lbl, v_stats, v_cent = cv2.connectedComponentsWithStats(vert, connectivity=8)

    # Filtrar segmentos diminutos
    valid_h = [i for i in range(1, nh) if int(h_stats[i, cv2.CC_STAT_WIDTH]) >= k_len and int(h_stats[i, cv2.CC_STAT_AREA]) >= 18]
    valid_v = [i for i in range(1, nv) if int(v_stats[i, cv2.CC_STAT_HEIGHT]) >= k_len and int(v_stats[i, cv2.CC_STAT_AREA]) >= 18]
    h_set, v_set = set(valid_h), set(valid_v)

    # Union-Find sobre identificadores ("H", hid) y ("V", vid)
    parent: dict[tuple[str, int], tuple[str, int]] = {}
    for hid in valid_h:
        parent[("H", hid)] = ("H", hid)
    for vid in valid_v:
        parent[("V", vid)] = ("V", vid)

    def _find(x: tuple[str, int]) -> tuple[str, int]:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: tuple[str, int], b: tuple[str, int]) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[ra] = rb

    # Dilatar 2 px para detectar esquinas L y uniones T que casi se tocan
    h_dil = cv2.dilate(horiz, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=1)
    v_dil = cv2.dilate(vert, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=1)
    inter = cv2.bitwise_and(h_dil, v_dil)
    ni, _, i_stats, i_cent = cv2.connectedComponentsWithStats(inter, connectivity=8)

    junction_pts: list[tuple[int, int]] = []
    crossover_pts: list[tuple[int, int]] = []
    arm_d = max(7, min(14, k_len // 2))

    for k in range(1, ni):
        cx, cy = int(round(i_cent[k][0])), int(round(i_cent[k][1]))
        x0, y0 = max(0, cx - 4), max(0, cy - 4)
        x1, y1 = min(w, cx + 5), min(h, cy + 5)
        h_ids = [int(v) for v in np.unique(h_lbl[y0:y1, x0:x1]) if int(v) in h_set]
        v_ids = [int(v) for v in np.unique(v_lbl[y0:y1, x0:x1]) if int(v) in v_set]
        if not h_ids or not v_ids:
            continue

        # Comprobar los 4 brazos cardinales a distancia arm_d para distinguir L/T de cruce 4-vías
        def _has_ink(px: int, py: int) -> bool:
            ax0, ay0 = max(0, px - 2), max(0, py - 2)
            ax1, ay1 = min(w, px + 3), min(h, py + 3)
            return bool(np.any(bin_inv[ay0:ay1, ax0:ax1] > 0))

        arms = sum((
            _has_ink(cx - arm_d, cy),
            _has_ink(cx + arm_d, cy),
            _has_ink(cx, cy - arm_d),
            _has_ink(cx, cy + arm_d),
        ))
        # Si es cruce 4-vías, solo unir si hay punto de unión (alta densidad de tinta en el centro)
        dot_patch = bin_inv[max(0, cy - 4):min(h, cy + 5), max(0, cx - 4):min(w, cx + 5)]
        dot_fill = float(np.count_nonzero(dot_patch)) / max(1.0, float(dot_patch.size))
        is_junction = (arms <= 3) or (dot_fill >= 0.58)
        if is_junction:
            junction_pts.append((cx, cy))
            for hid in h_ids:
                for vid in v_ids:
                    _union(("H", hid), ("V", vid))
        else:
            crossover_pts.append((cx, cy))

    # Construir mapa final de etiquetas de red
    root_to_net: dict[tuple[str, int], int] = {}
    pts_by_net: dict[int, list[tuple[float, float]]] = {}
    clean_labels = np.zeros((h, w), dtype=np.int32)
    next_id = 1

    for hid in valid_h:
        r = _find(("H", hid))
        if r not in root_to_net:
            root_to_net[r] = next_id
            next_id += 1
        nid = root_to_net[r]
        clean_labels[h_lbl == hid] = nid
        pts_by_net.setdefault(nid, []).append((float(h_cent[hid][0]), float(h_cent[hid][1])))

    for vid in valid_v:
        r = _find(("V", vid))
        if r not in root_to_net:
            root_to_net[r] = next_id
            next_id += 1
        nid = root_to_net[r]
        clean_labels[v_lbl == vid] = nid
        pts_by_net.setdefault(nid, []).append((float(v_cent[vid][0]), float(v_cent[vid][1])))

    pos_by_net = {
        nid: (sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps))
        for nid, ps in pts_by_net.items()
    }
    return clean_labels, next_id - 1, pos_by_net, junction_pts, crossover_pts


def _find_ground_net(bin_inv, net_labels, pos_by_net: dict[int, tuple[float, float]], cv2, np) -> int:
    """Identifica el nodo de masa (0): busca símbolo GND (barras decrecientes) o toma el riel más bajo."""
    h, w = bin_inv.shape[:2]
    # Buscar pequeñas barras horizontales decrecientes cerca del extremo inferior de cada red
    best_gnd = max(pos_by_net, key=lambda k: pos_by_net[k][1])
    for nid in pos_by_net:
        ys, xs = np.where(net_labels == nid)
        if len(ys) == 0:
            continue
        ymax = int(np.max(ys))
        x_at_bot = int(np.median(xs[ys >= ymax - 3]))
        patch = bin_inv[ymax:min(h, ymax + 26), max(0, x_at_bot - 18):min(w, x_at_bot + 19)]
        if patch.size == 0:
            continue
        # Contar filas con segmentos horizontales distintos cuyo ancho decrece hacia abajo
        row_widths = [int(np.count_nonzero(row)) for row in patch]
        peaks = [rw for rw in row_widths if rw >= 5]
        if len(peaks) >= 3 and peaks[0] > peaks[-1] + 4:
            return nid
    return best_gnd


def _unit_to_prefix(unit: str, ref_hint: str) -> str:
    if ref_hint:
        return ref_hint.upper()
    u = unit.lower()
    if u in ("ω", "Ω", "ohm"):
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


def _guess_kind_from_geometry(patch_bin, cv2) -> str:
    """Clasifica geométricamente un cuerpo de componente (círculo -> V, barras paralelas -> C, alargado -> R)."""
    contours, _ = cv2.findContours(patch_bin, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return ""
    # Condensador: 2 barras paralelas separadas por un hueco limpio con tamaños similares
    if len(contours) == 2:
        b0 = cv2.boundingRect(contours[0])
        b1 = cv2.boundingRect(contours[1])
        a0, a1 = b0[2] * b0[3], b1[2] * b1[3]
        if min(a0, a1) >= 20 and max(a0, a1) <= 2.2 * min(a0, a1):
            # Ambas placas son alargadas en la misma dirección
            horiz_bars = (b0[2] > b0[3] * 1.6 and b1[2] > b1[3] * 1.6)
            vert_bars = (b0[3] > b0[2] * 1.6 and b1[3] > b1[2] * 1.6)
            if horiz_bars or vert_bars:
                return "C"

    cnt = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(cnt))
    perim = float(cv2.arcLength(cnt, True))
    if area < 40 or perim <= 0:
        return ""
    # Triángulo (diodo / amplificador operacional) por aproximación poligonal
    approx = cv2.approxPolyDP(cnt, 0.06 * perim, True)
    if len(approx) == 3 and area >= 80:
        return "U" if area >= 450 else "D"
    circ = 4.0 * 3.14159265 * area / (perim * perim)
    _, _, bw, bh = cv2.boundingRect(cnt)
    aspect = max(bw, bh) / max(1.0, float(min(bw, bh)))
    if circ >= 0.68 and aspect <= 1.35:
        return "V"
    if aspect >= 1.45:
        return "R"
    # Respaldo determinista en CPU por banco de plantillas canónicas IEEE/IEC (R zigzag, L bobina, D, U, C, V)
    tmpl_kind, _score = classify_symbol_crop_cpu(patch_bin)
    return tmpl_kind if tmpl_kind and tmpl_kind != "GND" else ""


def _check_topology_fidelity(components: list[DetectedComponent]) -> tuple[float, list[str]]:
    """Evalúa fidelidad topológica: grado >= 2 por nodo, existencia de fuente y ausencia de cortocircuitos."""
    warns: list[str] = []
    deg: dict[str, int] = {}
    has_source = False
    for c in components:
        if c.kind in ("V", "I"):
            has_source = True
        if c.node_a == c.node_b:
            warns.append(f"Cortocircuito detectado en {c.ref} ({c.node_a}-{c.node_b}).")
        deg[c.node_a] = deg.get(c.node_a, 0) + 1
        deg[c.node_b] = deg.get(c.node_b, 0) + 1
    dangling = [n for n, d in deg.items() if d < 2]
    if dangling:
        warns.append(f"Nodo(s) con una sola conexión: {', '.join(sorted(dangling))}.")
    if not has_source:
        warns.append("No se detectó ninguna fuente (V/I) en el esquema.")
    score = 1.0
    if not has_source:
        score -= 0.25
    score -= 0.15 * len(dangling)
    return max(0.0, round(score, 2)), warns


def _extract_grouped_ocr_labels(image_bytes: bytes) -> list[tuple[float, float, str, str]]:
    """Agrupa palabras OCR adyacentes en la misma línea (p. ej. '100' + 'Ω' o 'R1 =' + '1kΩ')."""
    out: list[tuple[float, float, str, str]] = []
    try:
        palabras = _vision.palabras(image_bytes)
    except Exception:  # noqa: BLE001
        return out
    if not palabras:
        return out

    # Ordenar por línea (y) y luego x, agrupando palabras cercanas en la misma línea
    ordered = sorted(palabras, key=lambda p: (p.caja.y0, p.caja.x0))
    groups: list[list] = []
    for p in ordered:
        placed = False
        for g in groups:
            last = g[-1]
            same_line = abs((p.caja.y0 + p.caja.y1) - (last.caja.y0 + last.caja.y1)) <= max(18, (last.caja.alto + p.caja.alto) * 0.7)
            close_x = (p.caja.x0 - last.caja.x1) <= max(28, last.caja.alto * 2.2)
            if same_line and close_x and p.caja.x0 >= last.caja.x0 - 6:
                g.append(p)
                placed = True
                break
        if not placed:
            groups.append([p])

    for g in groups:
        joined = " ".join(w.texto.strip() for w in g if w.texto.strip())
        # Normalizar confusiones típicas de Ω en etiquetas sueltas
        joined_norm = re.sub(r"(\d+(?:[.,]\d+)?)\s*([kKmM]?)(?:Q|0hm)\b", r"\1\2Ω", joined)
        if m := _LABEL_VAL_RE.search(joined_norm):
            pref = _unit_to_prefix(m[5], m[1] or "")
            val = f"{m[3].replace(',', '.')}{m[4] or ''}".replace("µ", "u").replace("μ", "u")
            x0 = min(w.caja.x0 for w in g)
            y0 = min(w.caja.y0 for w in g)
            x1 = max(w.caja.x1 for w in g)
            y1 = max(w.caja.y1 for w in g)
            out.append(((x0 + x1) / 2.0, (y0 + y1) / 2.0, pref, val))

    # Emparejar etiquetas apiladas verticalmente ("R1" justo encima de "1 kΩ" sin referencia)
    ref_only = []
    for g in groups:
        joined = " ".join(w.texto.strip() for w in g if w.texto.strip())
        if mr := re.fullmatch(r"([RCLVI])\s*(\d+)", joined, re.I):
            x0 = min(w.caja.x0 for w in g)
            y0 = min(w.caja.y0 for w in g)
            x1 = max(w.caja.x1 for w in g)
            y1 = max(w.caja.y1 for w in g)
            ref_only.append(((x0 + x1) / 2.0, (y0 + y1) / 2.0, mr[1].upper()))
    if ref_only and out:
        updated: list[tuple[float, float, str, str]] = []
        for lx, ly, pref, val in out:
            best_pref = pref
            for rx, ry, rpref in ref_only:
                if abs(rx - lx) <= 45 and 0 < (ly - ry) <= 40:
                    best_pref = rpref
                    break
            updated.append((lx, ly, best_pref, val))
        out = updated
    return out


def _render_annotated_overlay(
    gris,
    node_name: dict[int, str],
    pos_by_net: dict[int, tuple[float, float]],
    components: list[DetectedComponent],
    cv2,
    junction_pts: list[tuple[int, int]] = (),
    crossover_pts: list[tuple[int, int]] = (),
) -> bytes:
    """Dibuja nodos (N0 GND, N1…), puntos de unión (verde), cruces sin unión (rojo) y cajas de componentes."""
    bgr = cv2.cvtColor(gris, cv2.COLOR_GRAY2BGR)
    for jx, jy in junction_pts:
        cv2.circle(bgr, (jx, jy), 4, (40, 170, 60), -1)
    for cx, cy in crossover_pts:
        cv2.circle(bgr, (cx, cy), 6, (40, 40, 220), 1)
    # Etiquetas de nodos
    for net_id, (cx, cy) in pos_by_net.items():
        n_lbl = node_name.get(net_id, str(net_id))
        tag = "N0 (GND)" if n_lbl == "0" else f"N{n_lbl}"
        color = (40, 150, 60) if n_lbl == "0" else (210, 110, 30)
        ix, iy = int(cx), int(cy)
        cv2.circle(bgr, (ix, iy), 5, color, -1)
        cv2.putText(bgr, tag, (max(4, ix + 6), max(16, iy - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.48, color, 1, cv2.LINE_AA)

    # Cajas de componentes
    for c in components:
        x0, y0, x1, y1 = c.bbox
        cv2.rectangle(bgr, (x0, y0), (x1, y1), (40, 80, 220), 2)
        cv2.putText(
            bgr,
            f"{c.ref}={c.value} ({c.node_a}-{c.node_b})",
            (max(4, x0), max(14, y0 - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            (40, 80, 220),
            1,
            cv2.LINE_AA,
        )
    ok, buf = cv2.imencode(".png", bgr)
    return bytes(buf.tobytes()) if ok else b""


def trace_schematic_graph(image_bytes: bytes, *, annotate: bool = True) -> SchematicGraphResult:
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

    gris_clean, bin_inv, deskew_deg = _preprocess_and_deskew(gris, cv2, np)
    net_labels, num_nets, pos_by_net, junction_pts, crossover_pts = _extract_wire_nets(bin_inv, cv2, np)
    if num_nets < 2:
        return SchematicGraphResult("", num_nets, (), False, "", ("No se detectaron al menos 2 nodos de cable conectados.",), deskew_deg=deskew_deg)

    # Asignar nodo 0 (GND) buscando símbolo de tierra o riel más bajo
    gnd_net = _find_ground_net(bin_inv, net_labels, pos_by_net, cv2, np)
    node_name: dict[int, str] = {gnd_net: "0"}
    idx_n = 1
    for net_id in sorted(pos_by_net, key=lambda k: (pos_by_net[k][1], pos_by_net[k][0])):
        if net_id != gnd_net:
            node_name[net_id] = str(idx_n)
            idx_n += 1

    # 1) Detección ONNX YOLOv8 con letterbox + NMS si hay modelo instalado
    onnx_path = find_onnx_schematic_model()
    used_onnx = False
    onnx_dets: list[tuple[str, float, tuple[int, int, int, int]]] = []
    if onnx_path is not None:
        onnx_dets = _run_onnx_yolov8(image_bytes, onnx_path)
        used_onnx = bool(onnx_dets)

    # 2) Cuerpos de componentes (tinta no-cable que enlaza 2 redes distintas)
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
            geom_pref = _guess_kind_from_geometry(bin_inv[y:y + bh, x:x + bw], cv2)
            candidate_boxes.append((geom_pref, (x, y, x + bw, y + bh)))

    # 3) Etiquetas OCR agrupadas por línea ("100 Ω", "R1 = 1 kΩ", "12 V")
    ocr_labels = _extract_grouped_ocr_labels(image_bytes)

    margin = max(8, min(w, h) // 32)
    found: list[DetectedComponent] = []
    ref_counters: dict[str, int] = {}
    used_labels: set[int] = set()

    for pref_hint, (x0, y0, x1, y1) in candidate_boxes:
        rx0, ry0 = max(0, x0 - margin), max(0, y0 - margin)
        rx1, ry1 = min(w, x1 + margin), min(h, y1 + margin)
        patch = net_labels[ry0:ry1, rx0:rx1]
        touched = sorted({int(v) for v in np.unique(patch) if int(v) > 0})
        if len(touched) == 3 and pref_hint in ("Q", "M", "U"):
            pref = pref_hint
            ref_counters[pref] = ref_counters.get(pref, 0) + 1
            ref = f"{pref}{ref_counters[pref]}"
            na, nb, nc = node_name[touched[0]], node_name[touched[1]], node_name[touched[2]]
            model_val = {"Q": "NPN", "M": "NMOS", "U": "OPAMP"}[pref]
            found.append(DetectedComponent(ref=ref, kind=pref, node_a=na, node_b=nb, value=model_val, bbox=(x0, y0, x1, y1), node_c=nc))
            continue
        if len(touched) != 2:
            continue
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        best_idx, best_dist = -1, float("inf")
        max_rad = max(w, h) * 0.38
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
            pref = lpref or pref_hint or "R"
            val = lval
        else:
            continue

        ref_counters[pref] = ref_counters.get(pref, 0) + 1
        ref = f"{pref}{ref_counters[pref]}"
        na, nb = node_name[touched[0]], node_name[touched[1]]
        found.append(DetectedComponent(ref=ref, kind=pref, node_a=na, node_b=nb, value=val, bbox=(x0, y0, x1, y1)))

    overlay = _render_annotated_overlay(
        gris_clean, node_name, pos_by_net, found, cv2,
        junction_pts=junction_pts, crossover_pts=crossover_pts,
    ) if annotate else b""

    if len(found) < 2:
        return SchematicGraphResult(
            "", num_nets, tuple(found), used_onnx, str(onnx_path or ""),
            ("Grafo de cables OpenCV insuficiente (< 2 componentes emparejados con nodos y valores).",),
            annotated_png=overlay,
            deskew_deg=deskew_deg,
        )

    fid_score, topo_warns = _check_topology_fidelity(found)
    netlist_lines = [
        f"{c.ref} {c.node_a} {c.node_b} {c.node_c} {c.value}" if c.node_c else f"{c.ref} {c.node_a} {c.node_b} {c.value}"
        for c in found
    ]
    return SchematicGraphResult(
        netlist="\n".join(netlist_lines),
        node_count=num_nets,
        components=tuple(found),
        used_onnx=used_onnx,
        onnx_model=str(onnx_path or ""),
        warnings=tuple(topo_warns),
        annotated_png=overlay,
        confidence=fid_score,
        deskew_deg=deskew_deg,
    )


__all__ = [
    "DetectedComponent",
    "SchematicGraphResult",
    "classify_symbol_crop_cpu",
    "extract_materials_from_text",
    "find_onnx_schematic_model",
    "trace_schematic_graph",
]
