# SPDX-License-Identifier: MIT
"""Pipeline PDF / imagen para exámenes con figuras o páginas escaneadas (determinista + VLM local opcional).

Principio fail-closed (AGENTS.md):
- Los lectores deterministas de figuras (``circuits_foto_esquema``, ``physics_foto_figura``,
  ``math_foto_figura``, ``signals_foto_figura``) se ejecutan primero sin IA.
- Si hay un modelo de visión local en Ollama (p. ej. ``qwen2.5vl``, ``gemma3``, ``llama3.2-vision``,
  ``llava``), se usa **únicamente para transcribir** texto manuscrito o valores de la figura;
  **toda resolución matemática pasa siempre por ``solve_exam()`` (motores deterministas)**.
"""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from academic_core.application.exam_extract import clean_pdf_math_unicode, extract_problems, is_ocr_garbage
from academic_core.application.exam_solver import ExamSolution, solve_exam

_VISION_MODEL_HINTS = (
    "qwen2.5vl:32b",
    "qwen2.5vl:7b",
    "qwen2.5vl:3b",
    "qwen2.5vl",
    "qwen2-vl",
    "llama3.2-vision",
    "gemma3:12b",
    "gemma3:4b",
    "gemma3",
    "minicpm-v",
    "llava",
    "moondream",
)

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


@dataclass(frozen=True)
class ExamVisionResult:
    source_path: str
    pages_processed: int
    extracted_text: str
    figure_notes: tuple[str, ...]
    used_vlm: bool
    vlm_model: str
    solution: ExamSolution
    warnings: tuple[str, ...] = ()
    figure_crop_paths: tuple[str, ...] = ()
    figure_overlay_paths: tuple[str, ...] = ()
    extracted_netlist: str = ""


def _save_preview_crops(crops: list[bytes]) -> tuple[str, ...]:
    """Guarda los recortes de figuras en un directorio temporal para previsualización en QML."""
    import hashlib
    import tempfile

    if not crops:
        return ()
    out_dir = Path(tempfile.gettempdir()) / "academiccore_exam_crops"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for idx, raw in enumerate(crops[:4]):
        h = hashlib.sha1(raw).hexdigest()[:12]
        dst = out_dir / f"fig_{idx}_{h}.png"
        try:
            dst.write_bytes(raw)
            paths.append(str(dst))
        except OSError:
            continue
    return tuple(paths)


def render_pdf_pages(pdf_path: str | Path, *, max_pages: int = 3, dpi: int = 160) -> list[bytes]:
    """Renderiza hasta ``max_pages`` páginas de un PDF a PNG en memoria usando PyMuPDF (fitz)."""
    import fitz

    out: list[bytes] = []
    with fitz.open(str(pdf_path)) as doc:
        for i in range(min(len(doc), max(1, max_pages))):
            pix = doc[i].get_pixmap(dpi=dpi)
            out.append(pix.tobytes("png"))
    return out


def extract_pdf_text_pages(pdf_path: str | Path, *, max_pages: int = 6) -> list[str]:
    """Extrae el texto incrustado de cada página de un PDF."""
    import fitz

    out: list[str] = []
    with fitz.open(str(pdf_path)) as doc:
        for i in range(min(len(doc), max(1, max_pages))):
            out.append(doc[i].get_text("text") or "")
    return out


def extract_figure_crops_from_pdf(
    pdf_path: str | Path,
    *,
    max_pages: int = 2,
    max_crops: int = 6,
    dpi: int = 180,
) -> list[bytes]:
    """Recorta figuras individuales (imágenes raster incrustadas y bloques vectoriales) de un PDF."""
    import fitz

    crops: list[bytes] = []
    seen_xrefs: set[int] = set()
    with fitz.open(str(pdf_path)) as doc:
        for i in range(min(len(doc), max(1, max_pages))):
            pg = doc[i]
            pg_area = max(1.0, float(pg.rect.width * pg.rect.height))

            # 1) Imágenes raster incrustadas (esquemas pegados en Word/LaTeX)
            for info in pg.get_images(full=True):
                if len(crops) >= max_crops:
                    break
                xref = int(info[0])
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    extracted = doc.extract_image(xref)
                    w, h = int(extracted.get("width", 0)), int(extracted.get("height", 0))
                    raw = extracted.get("image") or b""
                    # Descartar iconos pequeños (<80x60) y páginas escaneadas completas
                    if w < 80 or h < 60 or not raw:
                        continue
                    rects = pg.get_image_rects(xref)
                    if rects and (rects[0].width * rects[0].height) / pg_area > 0.88:
                        continue
                    crops.append(bytes(raw))
                except Exception:  # noqa: BLE001
                    continue

            # 2) Bloques vectoriales (circuitos/gráficas TikZ, Visio o PDF vectorial)
            if len(crops) < max_crops and hasattr(pg, "cluster_drawings"):
                try:
                    for rect in pg.cluster_drawings():
                        if len(crops) >= max_crops:
                            break
                        area_ratio = (rect.width * rect.height) / pg_area
                        if rect.width < 80 or rect.height < 50 or area_ratio > 0.85:
                            continue
                        pad = rect + (-6, -6, 6, 6)
                        pad = pad & pg.rect
                        if pad.width >= 60 and pad.height >= 40:
                            crops.append(pg.get_pixmap(clip=pad, dpi=dpi).tobytes("png"))
                except Exception:  # noqa: BLE001
                    pass
    return crops


def extract_figures_deterministic(image_bytes: bytes, domain: str) -> tuple[str, list[str]]:
    """Intenta leer la figura con el lector determinista del laboratorio correspondiente (fail-closed)."""
    notes: list[str] = []
    snippets: list[str] = []
    dom = (domain or "auto").lower()

    if dom in ("circuits", "auto"):
        try:
            from academic_core.infrastructure.circuits_foto_esquema import leer_esquema_imagen
            esq = leer_esquema_imagen(image_bytes)
            if getattr(esq, "netlist", "") and getattr(esq, "es_valido", False):
                snippets.append(f"NETLIST:\n{esq.netlist.strip()}\n")
                notes.append(f"Esquema eléctrico leído por CPU ({len(esq.componentes)} componentes).")
            elif getattr(esq, "componentes", None):
                desc = ", ".join(f"{c.tipo} {c.etiqueta}={c.valor}" for c in esq.componentes[:12])
                snippets.append(f"Componentes detectados en la figura: {desc}.")
                notes.append(f"Esquema eléctrico parcial ({len(esq.componentes)} componentes).")
        except Exception as exc:  # noqa: BLE001
            if dom == "circuits":
                notes.append(f"Lector determinista de esquemas no concluyente: {exc}")
        if not snippets:
            try:
                from academic_core.infrastructure.schematic_graph_reader import trace_schematic_graph
                sg = trace_schematic_graph(image_bytes)
                if sg.ok:
                    snippets.append(f"NETLIST:\n{sg.netlist}\n")
                    tag = "ONNX+OpenCV" if sg.used_onnx else "grafo OpenCV"
                    notes.append(f"Esquema trazado ({tag}: {len(sg.components)} comp., {sg.node_count} nodos).")
            except Exception:  # noqa: BLE001
                pass
        # Detectar materiales (Cu, Al, Si, Ge, GaAs, SiO2, FR4...) en el texto OCR de la figura
        try:
            from academic_core.infrastructure.schematic_graph_reader import extract_materials_from_text
            txt_mat, _ = ocr_image_cpu_local(image_bytes, "circuits")
            mats = extract_materials_from_text(txt_mat) if txt_mat else ()
            if mats:
                snippets.append("Materiales detectados: " + "; ".join(mats) + ".")
                notes.append(f"Materiales detectados: {len(mats)}.")
        except Exception:  # noqa: BLE001
            pass

    if dom in ("physics", "auto") and not snippets:
        try:
            from academic_core.application.physics_photo import leer_figura_fisica
            fig = leer_figura_fisica(image_bytes)
            txt = getattr(fig, "enunciado", "") or getattr(fig, "resumen", "")
            if txt:
                snippets.append(str(txt))
                notes.append("Figura de Física leída por visión determinista.")
        except Exception as exc:  # noqa: BLE001
            if dom == "physics":
                notes.append(f"Lector determinista de Física no concluyente: {exc}")

    if dom in ("maths", "auto") and not snippets:
        try:
            from academic_core.application.math_photo import leer_figura_matematica
            mfig = leer_figura_matematica(image_bytes)
            txt = getattr(mfig, "enunciado", "") or getattr(mfig, "resumen", "")
            if txt:
                snippets.append(str(txt))
                notes.append("Figura de Matemáticas leída por visión determinista.")
        except Exception as exc:  # noqa: BLE001
            if dom == "maths":
                notes.append(f"Lector determinista de Matemáticas no concluyente: {exc}")

    if dom in ("signals", "auto") and not snippets:
        try:
            from academic_core.application.signals_photo import leer_senal_imagen
            sfig = leer_senal_imagen(image_bytes)
            txt = getattr(sfig, "resumen", "")
            if txt:
                snippets.append(str(txt))
                notes.append("Gráfica de Señales leída por visión determinista.")
        except Exception as exc:  # noqa: BLE001
            if dom == "signals":
                notes.append(f"Lector determinista de Señales no concluyente: {exc}")

    if dom in ("digital", "auto") and not snippets:
        # Probar los 6 lectores deterministas de Lógica Digital: esquema, tabla, Karnaugh, expresión, cronograma y FSM
        try:
            from academic_core.application import digital_lectura_imagen as DLI
            for tag, fn_name in (
                ("esquema digital", "leer_esquema"),
                ("tabla de verdad", "leer_tabla"),
                ("mapa de Karnaugh", "leer_karnaugh"),
                ("expresión booleana", "leer_expresion"),
                ("cronograma", "leer_cronograma"),
                ("diagrama de estados FSM", "leer_diagrama_estados"),
            ):
                if snippets:
                    break
                try:
                    borrador = getattr(DLI, fn_name)(image_bytes)
                    txt_d = getattr(borrador, "texto", "") or ""
                    if not txt_d and hasattr(borrador, "lectura"):
                        lec = borrador.lectura
                        txt_d = getattr(lec, "expresion", "") or getattr(lec, "texto", "") or ""
                    if txt_d and str(txt_d).strip():
                        snippets.append(f"{tag.capitalize()} detectado: {str(txt_d).strip()}")
                        notes.append(f"Figura digital leída ({tag}).")
                except Exception:  # noqa: BLE001
                    continue
        except Exception:  # noqa: BLE001
            pass
        if not snippets:
            try:
                from academic_core.application.table_ocr import leer_tabla_imagen
                tbl = leer_tabla_imagen(image_bytes)
                sigma = getattr(tbl, "sigma", "") or getattr(tbl, "resumen", "")
                if sigma:
                    snippets.append(f"Tabla de verdad detectada: {sigma}")
                    notes.append("Tabla de verdad digital leída por OCR.")
            except Exception as exc:  # noqa: BLE001
                if dom == "digital":
                    notes.append(f"Lectores deterministas de Lógica digital no concluyentes: {exc}")

    if dom == "aerospace" and not snippets:
        try:
            txt_a, note_a = ocr_image_cpu_local(image_bytes, "aerospace")
            if txt_a and any(
                k in txt_a.lower()
                for k in ("km", "ghz", "mhz", "db", "eirp", "g/t", "isp", "mach", "reynolds", "órbita", "orbita", "elev", "hohmann", "fspl")
            ):
                snippets.append(txt_a)
                notes.append(f"Diagrama aeroespacial leído ({note_a}).")
        except Exception:  # noqa: BLE001
            pass

    return "\n".join(snippets).strip(), notes


def find_local_ollama_vision_model(host: str = "http://127.0.0.1:11434", timeout_s: float = 2.0) -> str:
    """Devuelve el primer modelo local con visión disponible en Ollama, o '' si no hay ninguno."""
    try:
        req = urllib.request.Request(f"{host.rstrip('/')}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return ""
    names = [str(m.get("name") or "") for m in data.get("models", [])]
    for hint in _VISION_MODEL_HINTS:
        for name in names:
            if hint in name.lower():
                return name
    return ""


def _shrink_image_for_vlm(image_bytes: bytes, max_side: int = 1024) -> bytes:
    """Reduce imágenes muy grandes a <= max_side px para acelerar el codificador visual local."""
    try:
        import io
        from PIL import Image

        with Image.open(io.BytesIO(image_bytes)) as im:
            if max(im.size) <= max_side:
                return image_bytes
            im.thumbnail((max_side, max_side))
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            return buf.getvalue()
    except Exception:  # noqa: BLE001
        return image_bytes


def transcribe_image_with_ollama_vlm(
    image_bytes: bytes,
    *,
    host: str = "http://127.0.0.1:11434",
    model: str = "",
    timeout_s: float = 120.0,
) -> tuple[str, str]:
    """Transcribe texto manuscrito y datos de figuras usando un VLM local en Ollama (NO resuelve)."""
    chosen = model or find_local_ollama_vision_model(host=host)
    if not chosen:
        return "", ""
    slim = _shrink_image_for_vlm(image_bytes)
    payload = {
        "model": chosen,
        "stream": False,
        "options": {"temperature": 0.0, "num_ctx": 2048, "num_predict": 512},
        "messages": [
            {
                "role": "user",
                "content": (
                    "Transcribe EXACTAMENTE el enunciado del examen, las ecuaciones y los valores "
                    "numéricos/componentes visibles en las figuras (resistencias, fuentes, cotas, ejes). "
                    "Devuelve solo texto plano limpio. NO resuelvas el ejercicio ni inventes datos."
                ),
                "images": [base64.b64encode(slim).decode("ascii")],
            }
        ],
    }
    try:
        req = urllib.request.Request(
            f"{host.rstrip('/')}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = str((body.get("message") or {}).get("content") or "").strip()
        return clean_pdf_math_unicode(text), chosen
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return "", chosen


def transcribe_figure_structured_vlm(
    crop_bytes: bytes,
    domain: str = "auto",
    *,
    host: str = "http://127.0.0.1:11434",
    model: str = "",
    timeout_s: float = 120.0,
) -> tuple[str, str]:
    """Transcribe una figura recortada a JSON estructurado (netlist SPICE / datos) usando VLM local (NO resuelve)."""
    chosen = model or find_local_ollama_vision_model(host=host)
    if not chosen:
        return "", ""
    slim = _shrink_image_for_vlm(crop_bytes, max_side=900)
    prompt = (
        f"Analiza esta figura recortada de un examen de ingeniería (dominio: {domain}). "
        "Devuelve EXCLUSIVAMENTE un objeto JSON válido con estas claves:\n"
        '{"figure_type": "circuit|digital|signal|physics|math|other", '
        '"netlist": "SOLO si figure_type es circuit y todos los nodos/componentes son legibles con claridad, líneas SPICE con nodo 0 de referencia; en cualquier otro caso cadena vacía", '
        '"statement_addendum": "valores numéricos, cotas, tabla de verdad o ecuaciones visibles en la figura, o cadena vacía si no hay ninguno"}\n'
        "NO resuelvas el problema, NO inventes valores ni netlists que no aparezcan literalmente en la imagen."
    )
    payload = {
        "model": chosen,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.0, "num_ctx": 2048, "num_predict": 512},
        "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(slim).decode("ascii")]}],
    }
    try:
        req = urllib.request.Request(
            f"{host.rstrip('/')}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        raw = str((body.get("message") or {}).get("content") or "").strip()
        data = json.loads(raw)
        if not isinstance(data, dict):
            return "", chosen
        parts_out: list[str] = []
        fig_type = str(data.get("figure_type") or "").strip().lower()
        net = str(data.get("netlist") or "").strip()
        if fig_type == "circuit" and net:
            parts_out.append(f"NETLIST:\n{net}\n")
        add = str(data.get("statement_addendum") or "").strip()
        if add and not add.lower().startswith("no hay "):
            parts_out.append(clean_pdf_math_unicode(add))
        return "\n".join(parts_out).strip(), chosen
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return "", chosen


_OCR_CPU_CACHE: dict[tuple[str, str], tuple[str, str]] = {}


def invert_if_dark_background(image_bytes: bytes) -> bytes:
    """Mejora 38: invierte automáticamente fotos de pizarra negra o capturas en modo oscuro antes del OCR."""
    try:
        import io
        from PIL import Image, ImageOps

        with Image.open(io.BytesIO(image_bytes)) as im:
            gray = im.convert("L")
            # Media de luminancia < 105 indica fondo oscuro (pizarra o dark mode)
            hist = gray.histogram()
            total = sum(hist) or 1
            mean_lum = sum(i * c for i, c in enumerate(hist)) / float(total)
            if mean_lum < 105.0:
                inv = ImageOps.invert(gray)
                buf = io.BytesIO()
                inv.save(buf, format="PNG")
                return buf.getvalue()
    except Exception:  # noqa: BLE001
        pass
    return image_bytes


def ocr_image_cpu_local(image_bytes: bytes, domain: str = "auto") -> tuple[str, str]:
    """Nivel 2 (100 % CPU, sin GPU ni Ollama): OCR local multi-estrategia + caché SHA-256 + auto-inversión oscura."""
    import hashlib

    key = (hashlib.sha1(image_bytes).hexdigest(), domain)
    if key in _OCR_CPU_CACHE:
        return _OCR_CPU_CACHE[key]

    _dom_map = {
        "circuits": "circuitos",
        "physics": "fisica",
        "maths": "matematicas",
        "signals": "senales",
        "digital": "digital",
        "aerospace": "aero",
    }
    try:
        from academic_core.application.statement_ocr import leer_enunciado_imagen

        prepped = invert_if_dark_background(image_bytes)
        res = leer_enunciado_imagen(prepped, preprocesar=True, dominio=_dom_map.get(domain, "todos"))
        txt = clean_pdf_math_unicode(res.texto or "").strip()
        if txt and not is_ocr_garbage(txt):
            out = (txt, f"OCR local CPU ({res.estrategia}, {res.confianza_media:.0f}% confianza)")
            if len(_OCR_CPU_CACHE) > 64:
                _OCR_CPU_CACHE.clear()
            _OCR_CPU_CACHE[key] = out
            return out
    except Exception:  # noqa: BLE001
        pass
    return "", ""


def solve_exam_from_file(
    path: str | Path,
    domain: str = "auto",
    *,
    use_vlm: bool = True,
    max_pages: int = 3,
    ollama_host: str = "http://127.0.0.1:11434",
) -> ExamVisionResult:
    """Lee un PDF o imagen de examen en 3 niveles: texto PDF -> OCR local CPU + figuras -> VLM local opcional."""
    p = Path(path)
    if not p.exists():
        empty = ExamSolution(domain if domain != "auto" else "physics", ())
        return ExamVisionResult(str(p), 0, "", (), False, "", empty, (f"No existe el archivo: {p}",))

    ext = p.suffix.lower()
    warnings: list[str] = []
    figure_notes: list[str] = []
    used_vlm = False
    vlm_model = ""
    combined_parts: list[str] = []
    pages_processed = 0
    crop_bytes_list: list[bytes] = []

    if ext == ".pdf":
        text_pages = extract_pdf_text_pages(p, max_pages=max_pages)
        pages_processed = len(text_pages)
        probs = extract_problems(text_pages)
        raw_text = "\n\n".join(pr.text for pr in probs).strip()
        needs_vision = (not raw_text) or is_ocr_garbage(raw_text) or any(pr.has_figure_ref for pr in probs)
        if raw_text and not is_ocr_garbage(raw_text):
            combined_parts.append(raw_text)

        if needs_vision:
            # 1) Recortar figuras individuales (raster + vectoriales) antes de caer a página entera
            crops = extract_figure_crops_from_pdf(p, max_pages=min(max_pages, 2), max_crops=4)
            crop_bytes_list.extend(crops)
            if crops:
                figure_notes.append(f"{len(crops)} figura(s) recortada(s) del PDF.")
                for crop in crops:
                    fig_txt, notes = extract_figures_deterministic(crop, domain)
                    figure_notes.extend(notes)
                    if fig_txt:
                        combined_parts.append(fig_txt)
                    elif use_vlm:
                        v_txt, mdl = transcribe_figure_structured_vlm(crop, domain=domain, host=ollama_host)
                        if mdl and v_txt:
                            used_vlm = True
                            vlm_model = mdl
                            combined_parts.append(v_txt)

            # 2) Si la página era escaneada (sin texto incrustado), aplicar OCR local CPU y VLM solo si hace falta
            if not raw_text or is_ocr_garbage(raw_text):
                png_pages = render_pdf_pages(p, max_pages=min(max_pages, 2))
                for idx, png in enumerate(png_pages, start=1):
                    ocr_txt, ocr_note = ocr_image_cpu_local(png, domain)
                    if ocr_txt:
                        combined_parts.append(ocr_txt)
                        figure_notes.append(ocr_note)
                    pre_txt = clean_pdf_math_unicode("\n".join(s for s in combined_parts if s.strip())).strip()
                    pre_solved = solve_exam(pre_txt, domain=domain).solved_count > 0 if pre_txt else False
                    if use_vlm and not pre_solved:
                        vlm_txt, mdl = transcribe_image_with_ollama_vlm(png, host=ollama_host)
                        if mdl and vlm_txt:
                            used_vlm = True
                            vlm_model = mdl
                            combined_parts.append(vlm_txt)
                        elif idx == 1 and not mdl and not pre_txt:
                            warnings.append(
                                "Página escaneada o con figura sin resolución por OCR CPU ni modelo de visión local en Ollama "
                                "(instala p. ej. `ollama pull qwen2.5vl:3b` para manuscritos/figuras complejas)."
                            )
    elif ext in _IMAGE_EXTS:
        pages_processed = 1
        img_bytes = p.read_bytes()
        crop_bytes_list.append(img_bytes)
        # Nivel 2 (rápido, solo CPU, funciona en PCs modestos sin GPU ni Ollama)
        ocr_txt, ocr_note = ocr_image_cpu_local(img_bytes, domain)
        if ocr_txt:
            combined_parts.append(ocr_txt)
            figure_notes.append(ocr_note)
        pre_txt = clean_pdf_math_unicode("\n".join(s for s in combined_parts if s.strip())).strip()
        pre_solved = solve_exam(pre_txt, domain=domain).solved_count > 0 if pre_txt else False

        if not pre_solved:
            fig_txt, notes = extract_figures_deterministic(img_bytes, domain)
            figure_notes.extend(notes)
            if fig_txt:
                combined_parts.append(fig_txt)
                pre_txt = clean_pdf_math_unicode("\n".join(s for s in combined_parts if s.strip())).strip()
                pre_solved = solve_exam(pre_txt, domain=domain).solved_count > 0 if pre_txt else False

        # Nivel 3 (opcional): solo invocar VLM si el OCR local CPU + figuras no lograron resolver
        if use_vlm and not pre_solved:
            vlm_txt, mdl = transcribe_image_with_ollama_vlm(img_bytes, host=ollama_host)
            if mdl and vlm_txt:
                used_vlm = True
                vlm_model = mdl
                combined_parts.append(vlm_txt)
            elif not mdl and not pre_txt:
                warnings.append(
                    "No se detectó texto/figura por OCR CPU ni modelo de visión local en Ollama "
                    "(instala p. ej. `ollama pull qwen2.5vl:3b`)."
                )
    else:
        warnings.append(f"Formato no soportado ({ext}). Usa PDF, PNG o JPG.")

    extracted = clean_pdf_math_unicode("\n".join(s for s in combined_parts if s.strip())).strip()
    if extracted:
        sol = solve_exam(extracted, domain=domain)
    else:
        sol = ExamSolution(domain if domain != "auto" else "physics", ())

    from academic_core.application.circuit_exam_solver import _extract_netlist

    extracted_net = _extract_netlist(extracted) if extracted else ""
    crop_paths = _save_preview_crops(crop_bytes_list)
    overlay_bytes: list[bytes] = []
    if crop_bytes_list and domain in ("circuits", "auto"):
        try:
            from academic_core.infrastructure.schematic_graph_reader import trace_schematic_graph
            for raw_crop in crop_bytes_list[:2]:
                sg = trace_schematic_graph(raw_crop, annotate=True)
                if sg.annotated_png:
                    overlay_bytes.append(sg.annotated_png)
        except Exception:  # noqa: BLE001
            pass
    overlay_paths = _save_preview_crops(overlay_bytes) if overlay_bytes else ()

    return ExamVisionResult(
        source_path=str(p),
        pages_processed=pages_processed,
        extracted_text=extracted,
        figure_notes=tuple(figure_notes),
        used_vlm=used_vlm,
        vlm_model=vlm_model,
        solution=sol,
        warnings=tuple(warnings),
        figure_crop_paths=crop_paths,
        figure_overlay_paths=overlay_paths,
        extracted_netlist=extracted_net,
    )


__all__ = [
    "ExamVisionResult",
    "extract_figure_crops_from_pdf",
    "extract_figures_deterministic",
    "extract_pdf_text_pages",
    "find_local_ollama_vision_model",
    "ocr_image_cpu_local",
    "render_pdf_pages",
    "solve_exam_from_file",
    "transcribe_figure_structured_vlm",
    "transcribe_image_with_ollama_vlm",
]
