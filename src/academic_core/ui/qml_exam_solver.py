# SPDX-License-Identifier: MIT
"""Puente QML para el resolutor unificado tipo examen (cálculos previos y apartados a) -> b) -> c))."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from academic_core.application.exam_pdf_vision import ExamVisionResult, solve_exam_from_file
from academic_core.application.exam_solver import ExamSolution, solve_exam

from .qml_bridge import Bridge

_DOMAINS = (
    {"id": "auto", "text": "Automático"},
    {"id": "physics", "text": "Física"},
    {"id": "maths", "text": "Matemáticas"},
    {"id": "circuits", "text": "Circuitos"},
    {"id": "digital", "text": "Lógica digital"},
    {"id": "signals", "text": "Señales"},
    {"id": "aerospace", "text": "Aeroespacial"},
)

_DOMAIN_NAMES = {d["id"]: d["text"] for d in _DOMAINS}

_EXAMPLES = (
    {
        "title": "Física · Caída + energía",
        "domain": "physics",
        "text": (
            "Se deja caer una piedra de 2 kg desde una torre durante 3 s. "
            "a) ¿Qué velocidad final alcanza y desde qué altura cayó? "
            "b) ¿Cuál es su energía cinética al llegar al suelo?"
        ),
    },
    {
        "title": "Matemáticas · Tangente + extremos + integral",
        "domain": "maths",
        "text": (
            "Dada la función f(x) = x^3 - 3*x^2 + 2. "
            "a) Calcula la recta tangente en x = 2. "
            "b) Halla los extremos relativos y clasifícalos. "
            "c) Calcula la integral definida entre 0 y 2."
        ),
    },
    {
        "title": "Circuitos · RF (Γ_L → ROE → RL)",
        "domain": "circuits",
        "text": (
            "Una línea de transmisión tiene Z0 = 50 Ω y carga ZL = 100 Ω. "
            "a) Calcula el coeficiente de reflexión en la carga. "
            "b) Calcula la ROE (VSWR) y las pérdidas de retorno en dB."
        ),
    },
    {
        "title": "Lógica digital · ETSETB CLZ4",
        "domain": "digital",
        "text": (
            "Sea la función booleana F = Σm(1, 2, 3) de 4 variables. "
            "a) Obtén la forma mínima en suma de productos (SOP). "
            "b) Analiza los riesgos estáticos de la expresión mínima."
        ),
    },
    {
        "title": "Señales · ETSETB SST cascada",
        "domain": "signals",
        "text": (
            "Dado el sistema discreto y[n] = y[n-1] - 0.25*y[n-2] + x[n]. "
            "a) Estudia su causalidad y estabilidad BIBO. "
            "b) Obtén la respuesta impulsional h[n]. "
            "c) Calcula la ganancia en continua |H(e^j0)| y en Nyquist |H(e^jπ)|."
        ),
    },
    {
        "title": "Aeroespacial · LEO → GEO Hohmann + FSPL",
        "domain": "aerospace",
        "text": (
            "Un satélite en órbita circular alrededor de la Tierra a 400 km de altitud. "
            "a) Calcula su velocidad orbital y su período. "
            "b) Calcula los impulsos Δv y el tiempo de una transferencia de Hohmann hasta 35786 km. "
            "c) Calcula las pérdidas en espacio libre (FSPL) a 2 GHz con elevación de 90°."
        ),
    },
)


def _serialize(sol: ExamSolution) -> dict:
    parts = []
    for p in sol.parts:
        steps = [
            {
                "title": st.title,
                "formula": st.formula,
                "substitution": st.substitution,
                "result": st.result,
                "source": st.source,
                "isPre": st.source == "cálculo previo",
            }
            for st in p.steps
        ]
        values = [
            {
                "key": q.key,
                "label": q.label,
                "value": q.formatted(),
                "source": q.source,
            }
            for q in p.values
        ]
        parts.append({
            "label": p.label,
            "heading": f"Apartado {p.label})" if p.label else "Resolución",
            "asks": p.asks,
            "solved": p.solved,
            "summary": p.summary,
            "error": p.error,
            "inherited": list(p.inherited),
            "values": values,
            "steps": steps,
        })
    return {
        "detectedDomain": _DOMAIN_NAMES.get(sol.domain, sol.domain),
        "allSolved": sol.all_solved,
        "solvedCount": sol.solved_count,
        "totalCount": len(sol.parts),
        "parts": parts,
    }


class ExamSolverBridge(Bridge):
    """Puente QML del resolutor unificado de exámenes con pasos previos y apartados encadenados."""

    changed = Signal()

    def __init__(self, core=None, parent=None) -> None:
        super().__init__(parent)
        self._core = core
        self._text = ""
        self._domain = "auto"
        self._result: dict | None = None
        self._msg = ""
        self._figure_crops: list[str] = []
        self._crop_index = 0
        self._netlist = ""

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        res = self._result or {}
        active_url = self._figure_crops[self._crop_index] if (0 <= self._crop_index < len(self._figure_crops)) else ""
        return {
            "text": self._text,
            "domain": self._domain,
            "domains": list(_DOMAINS),
            "examples": list(_EXAMPLES),
            "busy": self.busy,
            "error": self._msg,
            "hasResult": self._result is not None,
            "detectedDomain": res.get("detectedDomain", ""),
            "allSolved": res.get("allSolved", False),
            "solvedCount": res.get("solvedCount", 0),
            "totalCount": res.get("totalCount", 0),
            "parts": res.get("parts", []),
            "figureCrops": list(self._figure_crops),
            "activeCropIndex": self._crop_index,
            "activeCropUrl": active_url,
            "netlist": self._netlist,
            "hasFigureEditor": bool(self._figure_crops or self._netlist),
        }

    @Slot(str)
    def setDomain(self, domain: str) -> None:
        if domain in _DOMAIN_NAMES and domain != self._domain:
            self._domain = domain
            self.changed.emit()

    @Slot(str)
    def setText(self, text: str) -> None:
        if text != self._text:
            self._text = text
            self.changed.emit()

    @Slot(int)
    def useExample(self, index: int) -> None:
        if 0 <= index < len(_EXAMPLES):
            ex = _EXAMPLES[index]
            self._text = ex["text"]
            self._domain = ex["domain"]
            self._msg = ""
            self.changed.emit()
            self.solve(self._text, self._domain)

    @Slot()
    def clear(self) -> None:
        self._text = ""
        self._result = None
        self._msg = ""
        self._figure_crops = []
        self._crop_index = 0
        self._netlist = ""
        self.changed.emit()

    @Slot(int)
    def selectCrop(self, index: int) -> None:
        if 0 <= index < len(self._figure_crops) and index != self._crop_index:
            self._crop_index = index
            self.changed.emit()

    @Slot(str)
    def setNetlist(self, text: str) -> None:
        if text != self._netlist:
            self._netlist = text
            self.changed.emit()

    @Slot()
    def reSolveWithNetlist(self) -> None:
        import re as _re

        net = (self._netlist or "").strip()
        base = _re.sub(r"(?is)\bNETLIST\s*:.*?(?:\n\s*\n|$)", "", self._text or "").strip()
        combined = f"NETLIST:\n{net}\n\n{base}".strip() if net else base
        self.solve(combined, self._domain)

    @Slot(str, str)
    def solve(self, text: str, domain: str = "") -> None:
        clean = (text or "").strip()
        self._text = clean
        if domain and domain in _DOMAIN_NAMES:
            self._domain = domain
        if not clean:
            self._result = None
            self._msg = "Pega un enunciado con sus datos y apartados (a, b, c…) para resolverlo."
            self.changed.emit()
            return
        self._msg = ""
        self.changed.emit()
        reader = getattr(self._core, "statement_reader", None)
        self.run_long(self._apply_solution, solve_exam, clean, self._domain, reader)

    @Slot(str, str)
    def solveFile(self, path: str, domain: str = "") -> None:
        clean_path = (path or "").strip()
        if domain and domain in _DOMAIN_NAMES:
            self._domain = domain
        if not clean_path:
            return
        self._msg = ""
        self.changed.emit()
        self.run_long(self._apply_vision_result, solve_exam_from_file, clean_path, self._domain)

    @Slot()
    def pickAndSolveFile(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            None,
            "Abrir examen en PDF o imagen",
            "",
            "Exámenes (*.pdf *.png *.jpg *.jpeg *.webp);;Todos (*.*)",
        )
        if path:
            self.solveFile(path, self._domain)

    def _apply_vision_result(self, res: ExamVisionResult) -> None:
        if res.extracted_text:
            self._text = res.extracted_text
        self._figure_crops = [QUrl.fromLocalFile(str(Path(p).resolve())).toString() for p in res.figure_crop_paths]
        self._crop_index = 0
        self._netlist = res.extracted_netlist or ""
        self._result = _serialize(res.solution) if res.solution.parts else None
        notes = list(res.warnings)
        if res.used_vlm:
            notes.insert(0, f"Transcrito con modelo de visión local ({res.vlm_model}) y resuelto por el motor.")
        elif res.figure_notes:
            notes.insert(0, " · ".join(res.figure_notes[:2]))
        self._msg = " ".join(notes).strip()
        self.changed.emit()

    def _apply_solution(self, sol: ExamSolution) -> None:
        self._result = _serialize(sol)
        self.changed.emit()

    def _failed(self, exc: Exception) -> None:
        super()._failed(exc)
        self._msg = f"No se pudo completar la resolución: {exc}"
        self.changed.emit()


__all__ = ["ExamSolverBridge"]
