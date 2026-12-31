# SPDX-License-Identifier: MIT
"""Pruebas de pantalla QML para el resolutor unificado tipo examen (`labs/exam`, ExamSolver.qml)."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtTest import QTest  # noqa: E402
from test_qml_sim import _named as _all  # noqa: E402
from test_qml_subjects import _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures


def _wait_done(bridge, limit_ms: int = 25000) -> None:
    for _ in range(limit_ms // 20):
        QTest.qWait(20)
        if not bridge.view["busy"] and (bridge.view["hasResult"] or bridge.view["error"]):
            return
    raise AssertionError(f"ExamSolverBridge no terminó a tiempo: {bridge.view}")


@pytest.mark.parametrize("w, h, mode", [(1440, 900, "light"), (390, 844, "dark")])
def test_exam_solver_screen_loads_and_has_no_overflow(screen, w, h, mode):
    widget, _nav = screen("labs/exam", w, h, mode=mode)
    assert _all(widget, "examSolverPage")
    assert _all(widget, "examStatementInput")
    assert _all(widget, "examSolveButton")
    assert not _overflowing(_page(widget))


def test_exam_solver_runs_chained_example_and_shows_steps(screen):
    widget, _nav = screen("labs/exam", 1440, 900, mode="dark")
    bridge = widget.rootContext().contextProperty("examsolver")
    # Ejemplo 5: Aeroespacial (3 apartados encadenados: órbita -> Hohmann -> FSPL)
    bridge.useExample(5)
    _wait_done(bridge)
    v = bridge.view
    assert v["hasResult"] is True
    assert v["allSolved"] is True
    assert v["solvedCount"] == 3 and v["totalCount"] == 3
    assert len(v["parts"]) == 3
    assert any(st["isPre"] for st in v["parts"][1]["steps"])
    QTest.qWait(60)
    assert _all(widget, "examPartCard_0")
    assert _all(widget, "examPartCard_2")
    assert not _overflowing(_page(widget))


def test_exam_solver_opens_from_labs_banner_and_fails_closed(screen):
    widget, nav = screen("labs", 1440, 900, mode="light")
    assert _all(widget, "openExamSolver")
    nav.go("labs/exam")
    QTest.qWait(100)
    bridge = widget.rootContext().contextProperty("examsolver")
    bridge.solve("Calcula el color del caballo blanco de Santiago.", "circuits")
    _wait_done(bridge)
    v = bridge.view
    assert v["hasResult"] is True
    assert v["allSolved"] is False
    assert v["parts"][0]["solved"] is False
    assert v["parts"][0]["error"] != ""


def test_exam_solver_editable_netlist_re_solves_circuit(qapp, tmp_path):
    from academic_core.ui.qml_exam_solver import ExamSolverBridge

    bridge = ExamSolverBridge()
    bridge.setDomain("circuits")
    # Validación en vivo: falta masa 0 -> netlistOk False
    bridge.setNetlist("V1 1 2 12\nR1 1 2 1k")
    assert bridge.view["netlistOk"] is False
    assert "masa 0" in bridge.view["netlistStatus"]

    # Validación en vivo: cortocircuito (2-2) y nodo abierto (grado 1)
    bridge.setNetlist("V1 1 0 12\nR1 2 2 1k")
    assert bridge.view["netlistOk"] is False
    assert "Cortocircuito" in bridge.view["netlistStatus"]

    bridge.setNetlist("V1 1 0 12\nR1 1 2 1k")
    assert bridge.view["netlistOk"] is False
    assert "Nodo abierto" in bridge.view["netlistStatus"]

    # Validación de referencia duplicada + Ordenar/Formatear + Rehacer
    bridge.setNetlist("V1 1 0 12\nR1 1 2 1k\nR1 2 0 2k")
    assert bridge.view["netlistOk"] is False
    assert "duplicada" in bridge.view["netlistStatus"]

    bridge.setNetlist("r2 2 0 2k\nv1 1 0 12\nr1 1 2 1k")
    bridge.formatNetlist()
    assert bridge.view["netlist"] == "V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k"
    bridge.undoNetlist()
    assert bridge.view["canRedoNetlist"] is True
    bridge.redoNetlist()
    assert bridge.view["netlist"] == "V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k"

    # Dispositivos de 3 y 4 terminales (BJT, MOSFET, VCVS) validan en verde
    bridge.setNetlist("V1 1 0 12\nR1 1 2 1k\nQ1 2 1 0 NPN\nE1 3 0 2 0 10\nR2 3 0 1k")
    assert bridge.view["netlistOk"] is True
    assert "5 comp." in bridge.view["netlistStatus"]

    # Plantilla rápida de 1 clic ("divider") + autonumerado (+ R -> R3) + Deshacer + Rotar 90° + Doble zoom
    bridge.insertNetlistSnippet("divider")
    assert bridge.view["netlistOk"] is True
    assert "3 comp." in bridge.view["netlistStatus"]
    bridge.insertNetlistSnippet("R")
    assert "R3 " in bridge.view["netlist"]
    assert bridge.view["canUndoNetlist"] is True
    bridge.undoNetlist()
    assert "R3 " not in bridge.view["netlist"]

    bridge.rotateFigure()
    assert bridge.view["rotation"] == 90
    bridge.toggleDoubleZoom()
    assert bridge.view["zoomLabel"] == "200%"
    bridge.resetZoom()
    assert bridge.view["zoomLabel"] == "100%" and bridge.view["rotation"] == 0

    bridge.setText("a) Calcula las tensiones en los nodos.\nb) Calcula las corrientes de rama.")
    assert bridge.view["hasFigureEditor"] is True
    bridge.reSolveWithNetlist()
    _wait_done(bridge)
    v = bridge.view
    assert v["allSolved"] is True
    assert "8 V" in v["parts"][0]["summary"]
    assert "4 mA" in v["parts"][1]["summary"]

    # Botón rápido de consulta ("Thévenin") sobre la misma netlist + exportación LaTeX, PDF, Word (.docx) y Markdown
    bridge.reSolveWithAsk("Calcula el equivalente de Thévenin.")
    _wait_done(bridge)
    assert bridge.view["allSolved"] is True
    md = bridge.solutionMarkdown()
    assert "# Resolución" in md and "**Resultado:**" in md
    tex = bridge.solutionLatex()
    assert r"\documentclass" in tex and r"\begin{document}" in tex and r"\end{document}" in tex

    import importlib.util

    p_tex = tmp_path / "examen.tex"
    p_pdf = tmp_path / "examen.pdf"
    p_docx = tmp_path / "examen.docx"
    assert bridge.exportToPath("tex", str(p_tex)) is True and p_tex.exists()
    if importlib.util.find_spec("fitz") is not None:
        assert bridge.exportToPath("pdf", str(p_pdf)) is True and p_pdf.stat().st_size > 500
        import fitz
        with fitz.open(str(p_pdf)) as pdf_doc:
            assert len(pdf_doc) >= 1 and "Resultado" in pdf_doc[0].get_text("text")
    if importlib.util.find_spec("docx") is not None:
        assert bridge.exportToPath("docx", str(p_docx)) is True and p_docx.stat().st_size > 1000
        from docx import Document
        word_doc = Document(str(p_docx))
        assert any("Resultado" in p.text for p in word_doc.paragraphs)

    # Historial rápido de la sesión
    assert len(bridge.view["recent"]) >= 1
    bridge.restoreRecent(0)
    assert bridge.view["hasResult"] is True

    # Editor guiado adaptable en los otros 5 laboratorios (Digital, Señales, Física, Matemáticas, Aero)
    for dom, chip_id, ask_idx in (
        ("digital", "dig_clz4", 0),
        ("signals", "sig_dft", 2),
        ("physics", "phy_wave", 0),
        ("maths", "math_bayes", 2),
        ("aerospace", "aero_leo", 0),
    ):
        bridge.setDomain(dom)
        bridge.insertNetlistSnippet(chip_id)
        assert bridge.view["netlistOk"] is True, f"{dom}: {bridge.view['netlistStatus']}"
        ask_phrase = bridge.view["editorAsks"][ask_idx]["ask"]
        bridge.reSolveWithAsk(ask_phrase)
        _wait_done(bridge)
        assert bridge.view["allSolved"] is True, f"{dom} falló: {bridge.view['parts']}"


def test_schematic_graph_reader_wire_nets_and_overlay():
    import io
    from PIL import Image, ImageDraw
    from academic_core.infrastructure.schematic_graph_reader import trace_schematic_graph

    # 1. Imagen en blanco -> falla cerrado
    buf_blank = io.BytesIO()
    Image.new("RGB", (200, 150), "white").save(buf_blank, format="PNG")
    res_blank = trace_schematic_graph(buf_blank.getvalue())
    assert res_blank.ok is False

    # 2. Esquema limpio dibujado a píxeles (2 nodos + 1 riel GND + 3 cuerpos) -> detecta >= 3 redes y genera overlay PNG
    im = Image.new("RGB", (500, 320), "white")
    dr = ImageDraw.Draw(im)
    # Riel inferior GND (nodo 0)
    dr.line([(60, 260), (440, 260)], fill="black", width=3)
    # Cables verticales y riel superior divididos por cuerpos de componentes
    dr.line([(60, 60), (60, 130)], fill="black", width=3)
    dr.line([(60, 190), (60, 260)], fill="black", width=3)
    dr.ellipse([(38, 135), (82, 185)], outline="black", width=3)  # Fuente V
    dr.line([(60, 60), (190, 60)], fill="black", width=3)
    dr.rectangle([(195, 48), (285, 72)], outline="black", width=3)  # R1
    dr.line([(290, 60), (440, 60)], fill="black", width=3)
    dr.line([(440, 60), (440, 130)], fill="black", width=3)
    dr.rectangle([(428, 135), (452, 185)], outline="black", width=3)  # R2
    dr.line([(440, 190), (440, 260)], fill="black", width=3)

    buf_sch = io.BytesIO()
    im.save(buf_sch, format="PNG")
    res = trace_schematic_graph(buf_sch.getvalue(), annotate=True)
    assert res.node_count >= 3
    assert len(res.annotated_png) > 100

    # 3. Detección de materiales conductores, semiconductores y dieléctricos
    from academic_core.infrastructure.schematic_graph_reader import extract_materials_from_text
    mats = extract_materials_from_text("Un cable de cobre conectado a un diodo de silicio sobre sustrato SiO2 y GaAs.")
    assert any("Cobre" in m for m in mats)
    assert any("Silicio" in m for m in mats)
    assert any("SiO2" in m for m in mats)
    assert any("GaAs" in m for m in mats)

    # 4. Fidelidad topológica: cruce 4-vías SIN punto = 2 nodos separados; CON punto = 1 nodo unido
    import cv2
    import numpy as np
    from academic_core.infrastructure.schematic_graph_reader import _extract_wire_nets

    cross_plain = np.zeros((160, 160), dtype=np.uint8)
    cv2.line(cross_plain, (15, 80), (145, 80), 255, 2)
    cv2.line(cross_plain, (80, 15), (80, 145), 255, 2)
    _, n_sep, _, j_sep, x_sep = _extract_wire_nets(cross_plain, cv2, np)
    assert n_sep == 2 and len(x_sep) >= 1 and len(j_sep) == 0

    cross_dot = cross_plain.copy()
    cv2.circle(cross_dot, (80, 80), 6, 255, -1)
    _, n_join, _, j_join, x_join = _extract_wire_nets(cross_dot, cv2, np)
    assert n_join == 1 and len(j_join) >= 1 and len(x_join) == 0

    # 5. Banco de 15 plantillas canónicas en CPU (pasivos, fuentes, semiconductores y puertas lógicas)
    from academic_core.infrastructure.schematic_graph_reader import (
        _build_canonical_symbol_templates,
        _preprocess_and_deskew,
        classify_symbol_crop_cpu,
    )

    tmpls = _build_canonical_symbol_templates(cv2, np)
    for expected_kind in ("R", "C", "L", "V", "I", "D", "DZ", "Q", "M", "U", "AND", "OR", "NOT", "XOR", "GND"):
        got_kind, score = classify_symbol_crop_cpu(tmpls[expected_kind][0])
        assert got_kind == expected_kind and score >= 0.85, f"{expected_kind}: got {got_kind} ({score})"

    # 6. Preprocesado de sombras + corrección automática de inclinación (deskew Hough ±8°)
    tilted = np.full((260, 420), 235, dtype=np.uint8)
    # Simular gradiente de sombra sobre papel
    grad = np.linspace(0, 75, 420, dtype=np.uint8)
    tilted = np.clip(tilted.astype(np.int16) - grad[None, :], 40, 255).astype(np.uint8)
    cv2.line(tilted, (50, 70), (370, 70), 20, 3)
    cv2.line(tilted, (50, 190), (370, 190), 20, 3)
    cv2.line(tilted, (50, 70), (50, 190), 20, 3)
    cv2.line(tilted, (370, 70), (370, 190), 20, 3)
    rot_m = cv2.getRotationMatrix2D((210.0, 130.0), -3.5, 1.0)
    tilted_rot = cv2.warpAffine(tilted, rot_m, (420, 260), borderMode=cv2.BORDER_CONSTANT, borderValue=220)
    _clean, _bin, deg = _preprocess_and_deskew(tilted_rot, cv2, np)
    assert 2.0 <= abs(deg) <= 5.0, f"Deskew esperado ~3.5°, obtenido {deg}"

    # 7. Simulación a mano alzada (trazo tembloroso + etiqueta pequeña solapada) + inclinación fuerte 18°
    wobbly_v = np.zeros((48, 48), dtype=np.uint8)
    pts_w = [
        [int(24 + 14 * np.cos(a) + (2 if i % 2 == 0 else -1)), int(24 + 15 * np.sin(a) + (1 if i % 3 == 0 else -1))]
        for i, a in enumerate(np.linspace(0, 2 * np.pi, 18, endpoint=False))
    ]
    cv2.polylines(wobbly_v, [np.array(pts_w, np.int32)], True, 255, 2)
    cv2.rectangle(wobbly_v, (2, 2), (6, 6), 255, -1)  # ruido/texto pequeño aislado
    got_w, score_w = classify_symbol_crop_cpu(wobbly_v)
    assert got_w == "V" and score_w >= 0.55, f"Mano alzada V falló: {got_w} ({score_w})"

    rot_18 = cv2.getRotationMatrix2D((210.0, 130.0), -18.0, 1.0)
    tilted_18 = cv2.warpAffine(tilted, rot_18, (420, 260), borderMode=cv2.BORDER_CONSTANT, borderValue=220)
    _c18, _b18, deg18 = _preprocess_and_deskew(tilted_18, cv2, np)
    assert 15.0 <= abs(deg18) <= 21.0, f"Deskew esperado ~18°, obtenido {deg18}"

    # 8. Rectificación de perspectiva 3D (escorzo) + detección/restauración de borrosidad
    from academic_core.infrastructure.schematic_graph_reader import _assess_and_sharpen_blur, _rectify_perspective_quad

    sheet = np.full((300, 420), 40, dtype=np.uint8)
    quad_pts = np.array([[70, 40], [350, 55], [395, 265], [25, 250]], dtype=np.int32)
    cv2.fillConvexPoly(sheet, quad_pts, 245)
    warped_sheet, did_rect = _rectify_perspective_quad(sheet, cv2, np)
    assert did_rect is True and warped_sheet.shape[0] >= 150 and warped_sheet.shape[1] >= 250

    blurry = cv2.GaussianBlur(tilted, (25, 25), 0)
    _sh, lap_v, is_severe = _assess_and_sharpen_blur(blurry, cv2)
    assert is_severe is True and lap_v < 12.0


def test_exam_solver_unit_aware_check_and_archive_to_library_and_project(core, qapp):
    from academic_core.ui.qml_exam_solver import ExamSolverBridge

    subj_id = "subject:senyals-i-sistemes"
    proj_obj = core.projects.create("Proyecto Test", subj_id)
    proj_id = proj_obj if isinstance(proj_obj, str) else (getattr(proj_obj, "stable_id", None) or getattr(proj_obj, "id", ""))

    bridge = ExamSolverBridge(core=core)
    bridge.setDomain("circuits")
    bridge.insertNetlistSnippet("divider")
    bridge.reSolveWithAsk("a) Calcula las tensiones en los nodos.\nb) Calcula las corrientes de rama.")
    _wait_done(bridge)
    assert bridge.view["allSolved"] is True

    # Conversión automática de unidades SI: 8 V == 8000 mV; 4 mA == 0.004 A
    assert bridge.checkUserAnswer(0, "8 V")["ok"] is True
    assert bridge.checkUserAnswer(0, "8000 mV")["ok"] is True
    assert bridge.checkUserAnswer(1, "4 mA")["ok"] is True
    assert bridge.checkUserAnswer(1, "0.004 A")["ok"] is True
    assert bridge.checkUserAnswer(1, "99 A")["ok"] is False

    # Archivar resolución directamente en Biblioteca (PDF) y en Proyecto (PDF + LaTeX)
    import importlib.util

    assert len(bridge.view["subjects"]) >= 1
    assert len(bridge.view["projects"]) >= 1
    if importlib.util.find_spec("fitz") is not None:
        assert bridge.saveToSubject(subj_id, "Parcial_Circuitos") is True
        assert bridge.saveToProject(proj_id, "Parcial_Circuitos") is True
        assert len(core.projects.files(proj_id)) >= 2
