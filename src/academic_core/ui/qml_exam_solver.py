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


_NETLIST_TEMPLATES: dict[str, str] = {
    "V": "V1 1 0 12",
    "R": "R1 1 2 1k",
    "C": "C1 2 0 10u",
    "L": "L1 1 2 10m",
    "I": "I1 0 1 10m",
    "divider": "V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k",
    "rc": "V1 1 0 10\nR1 1 2 1k\nC1 2 0 100n",
    "rlc": "V1 1 0 10\nR1 1 2 100\nL1 2 3 10m\nC1 3 0 1u",
    "wheatstone": "V1 1 0 10\nR1 1 2 1k\nR2 2 0 2k\nR3 1 3 1k\nR4 3 0 3k\nR5 2 3 500",
}


def _next_auto_component(net: str, kind: str) -> str:
    """Genera el siguiente componente autonumerado (p. ej. R3 si ya existen R1 y R2)."""
    import re as _re

    nums = [int(m[1]) for m in _re.finditer(rf"(?im)^\s*{kind}(\d+)\b", net or "")]
    nxt = (max(nums) + 1) if nums else 1
    defaults = {"V": "1 0 12", "R": "1 2 1k", "C": "2 0 10u", "L": "1 2 10m", "I": "0 1 10m"}
    return f"{kind}{nxt} {defaults.get(kind, '1 0 1k')}"


def _validate_netlist_live(net: str) -> tuple[bool, str]:
    """Valida en tiempo real la netlist SPICE: sintaxis, masa 0, cortocircuitos y nodos abiertos."""
    from academic_core.application.circuit_exam_solver import _SPICE_LINE_RE

    raw_lines = [ln.strip() for ln in (net or "").splitlines() if ln.strip()]
    if not raw_lines:
        return False, ""
    deg: dict[str, int] = {}
    bad_idx: list[int] = []
    short_idx: list[tuple[int, str]] = []
    valid = 0
    for i, ln in enumerate(raw_lines, start=1):
        m = _SPICE_LINE_RE.match(ln)
        if not m:
            bad_idx.append(i)
        else:
            valid += 1
            n1, n2 = m[2], m[3]
            if n1 == n2:
                short_idx.append((i, n1))
            deg[n1] = deg.get(n1, 0) + 1
            deg[n2] = deg.get(n2, 0) + 1
    if bad_idx:
        return False, f"⚠ Línea {bad_idx[0]} no válida (formato: R1 1 2 1k)"
    if short_idx:
        return False, f"⚠ Cortocircuito en línea {short_idx[0][0]} (nodo {short_idx[0][1]}-{short_idx[0][1]})"
    if valid < 2:
        return False, "⚠ Añade al menos 2 componentes"
    if "0" not in deg and "gnd" not in {n.lower() for n in deg}:
        return False, "⚠ Falta el nodo de masa 0"
    dangling = sorted(n for n, d in deg.items() if d < 2)
    if dangling:
        return False, f"⚠ Nodo abierto ({', '.join(dangling)}): solo 1 conexión"
    non_gnd = len([n for n in deg if n.lower() not in ("0", "gnd")])
    return True, f"✓ {valid} comp. · {non_gnd} nodo(s) + GND"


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
        self._figure_overlays: list[str] = []
        self._crop_index = 0
        self._show_overlay = False
        self._zoom = 1.0
        self._rotation = 0
        self._netlist = ""
        self._netlist_history: list[str] = []

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        res = self._result or {}
        has_overlay = 0 <= self._crop_index < len(self._figure_overlays) and bool(self._figure_overlays[self._crop_index])
        if self._show_overlay and has_overlay:
            active_url = self._figure_overlays[self._crop_index]
        elif 0 <= self._crop_index < len(self._figure_crops):
            active_url = self._figure_crops[self._crop_index]
        else:
            active_url = ""
        net_ok, net_status = _validate_netlist_live(self._netlist)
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
            "hasOverlay": has_overlay,
            "showOverlay": self._show_overlay and has_overlay,
            "zoom": self._zoom,
            "zoomLabel": f"{int(round(self._zoom * 100))}%",
            "rotation": self._rotation,
            "netlist": self._netlist,
            "canUndoNetlist": bool(self._netlist_history),
            "netlistOk": net_ok,
            "netlistStatus": net_status,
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
        self._figure_overlays = []
        self._crop_index = 0
        self._show_overlay = False
        self._zoom = 1.0
        self._rotation = 0
        self._netlist = ""
        self._netlist_history: list[str] = []
        self.changed.emit()

    @Slot(int)
    def selectCrop(self, index: int) -> None:
        if 0 <= index < len(self._figure_crops) and index != self._crop_index:
            self._crop_index = index
            self._zoom = 1.0
            self._rotation = 0
            self.changed.emit()

    @Slot()
    def toggleOverlay(self) -> None:
        self._show_overlay = not self._show_overlay
        self.changed.emit()

    @Slot()
    def rotateFigure(self) -> None:
        self._rotation = (self._rotation + 90) % 360
        self.changed.emit()

    @Slot()
    def toggleDoubleZoom(self) -> None:
        self._zoom = 2.0 if self._zoom < 1.5 else 1.0
        self.changed.emit()

    @Slot()
    def zoomIn(self) -> None:
        self._zoom = min(3.0, round(self._zoom + 0.25, 2))
        self.changed.emit()

    @Slot()
    def zoomOut(self) -> None:
        self._zoom = max(0.75, round(self._zoom - 0.25, 2))
        self.changed.emit()

    @Slot()
    def resetZoom(self) -> None:
        self._zoom = 1.0
        self._rotation = 0
        self.changed.emit()

    @Slot(str)
    def setNetlist(self, text: str) -> None:
        if text != self._netlist:
            self._netlist_history.append(self._netlist)
            if len(self._netlist_history) > 20:
                self._netlist_history.pop(0)
            self._netlist = text
            self.changed.emit()

    @Slot()
    def undoNetlist(self) -> None:
        if self._netlist_history:
            self._netlist = self._netlist_history.pop()
            self.changed.emit()

    @Slot(str)
    def insertNetlistSnippet(self, kind: str) -> None:
        if kind in ("V", "R", "C", "L", "I"):
            snippet = _next_auto_component(self._netlist, kind)
        else:
            snippet = _NETLIST_TEMPLATES.get(kind, "")
        if not snippet:
            return
        self._netlist_history.append(self._netlist)
        if kind in ("divider", "rc", "rlc", "wheatstone") or not self._netlist.strip():
            self._netlist = snippet
        else:
            self._netlist = f"{self._netlist.rstrip()}\n{snippet}"
        self.changed.emit()

    @Slot()
    def reSolveWithNetlist(self) -> None:
        self.reSolveWithAsk("")

    @Slot(str)
    def reSolveWithAsk(self, ask_phrase: str) -> None:
        import re as _re

        net = (self._netlist or "").strip()
        base = _re.sub(r"(?is)\bNETLIST\s*:.*?(?:\n\s*\n|$)", "", self._text or "").strip()
        if ask_phrase.strip():
            base = ask_phrase.strip()
        elif not base:
            base = "a) Calcula las tensiones en los nodos.\nb) Calcula las corrientes de rama."
        combined = f"NETLIST:\n{net}\n\n{base}".strip() if net else base
        self.solve(combined, "circuits" if net and self._domain == "auto" else self._domain)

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
        self._figure_overlays = [QUrl.fromLocalFile(str(Path(p).resolve())).toString() for p in res.figure_overlay_paths]
        self._crop_index = 0
        self._show_overlay = bool(self._figure_overlays)
        self._zoom = 1.0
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
