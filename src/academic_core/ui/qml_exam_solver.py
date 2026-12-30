# SPDX-License-Identifier: MIT
"""Puente QML para el resolutor unificado tipo examen (cálculos previos y apartados a) -> b) -> c))."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QUrl, Signal, Slot

from academic_core.application.exam_export import (
    export_solution_csv,
    export_solution_docx,
    export_solution_html,
    export_solution_json,
    export_solution_latex,
    export_solution_pdf,
    export_solution_python_script,
    solution_to_latex,
    solution_to_markdown,
    solution_to_slides_markdown,
)
from academic_core.application.exam_extract import clean_pdf_math_unicode, detect_exam_language, strip_exam_headers
from academic_core.application.exam_pdf_vision import ExamVisionResult, solve_exam_from_file
from academic_core.application.exam_solver import ExamSolution, solve_exam, split_exam_parts
from academic_core.application.exam_verification_tools import check_physical_bounds

from .qml_bridge import Bridge
from .save_file import save as _save_file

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

_QUICK_ENG_TOOLS = (
    {"id": "e12", "name": "Resistencia E12", "p1": "4650", "p2": ""},
    {"id": "db_sum", "name": "Suma potencias dB", "p1": "60, 60", "p2": ""},
    {"id": "db_sub", "name": "Resta ruido dB", "p1": "63.01", "p2": "60"},
    {"id": "z_par", "name": "Impedancias paralelo", "p1": "100, 100+50j", "p2": ""},
    {"id": "z_ser", "name": "Impedancias serie", "p1": "3, 4j", "p2": ""},
    {"id": "polar_rect", "name": "Fasor → Rectangular", "p1": "5", "p2": "53.13"},
    {"id": "rect_polar", "name": "Rectangular → Fasor", "p1": "3+4j", "p2": ""},
    {"id": "uncertainty", "name": "Incertidumbre Gauss", "p1": "V / R", "p2": "V=10±0.1, R=100±2"},
    {"id": "dim_check", "name": "Consistencia SI", "p1": "V", "p2": "A^1 * Ω^1"},
    {"id": "ieee754", "name": "IEEE-754 float32", "p1": "-12.5", "p2": ""},
    {"id": "c2", "name": "Complemento a 2", "p1": "-5", "p2": "8"},
    {"id": "gray", "name": "Código Gray", "p1": "13", "p2": ""},
    {"id": "hamming", "name": "Hamming(7,4)", "p1": "1011", "p2": "5"},
    {"id": "crc", "name": "Resto CRC GF(2)", "p1": "11010011101100", "p2": "1011"},
    {"id": "final_grade", "name": "Nota mínima final", "p1": "6:0.3, 8:0.2", "p2": "0.5"},
    {"id": "gpa", "name": "Media ECTS", "p1": "8:6, 6:6", "p2": ""},
    {"id": "time_budget", "name": "Reparto tiempo examen", "p1": "4, 6", "p2": "100"},
    {"id": "sigfigs", "name": "Cifras significativas", "p1": "1234.56", "p2": "3"},
    {"id": "sm2", "name": "Repaso espaciado SM-2", "p1": "2.5, 6", "p2": "5"},
)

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
    # Circuitos
    "V": "V1 1 0 12",
    "R": "R1 1 2 1k",
    "C": "C1 2 0 10u",
    "L": "L1 1 2 10m",
    "I": "I1 0 1 10m",
    "D": "D1 1 2 Si",
    "Q": "Q1 2 1 0 NPN",
    "M": "M1 2 1 0 NMOS",
    "U": "U1 1 2 3 OPAMP",
    "divider": "V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k",
    "rc": "V1 1 0 10\nR1 1 2 1k\nC1 2 0 100n",
    "rlc": "V1 1 0 10\nR1 1 2 100\nL1 2 3 10m\nC1 3 0 1u",
    "wheatstone": "V1 1 0 10\nR1 1 2 1k\nR2 2 0 2k\nR3 1 3 1k\nR4 3 0 3k\nR5 2 3 500",
    # Lógica digital
    "dig_clz4": "Sea la función booleana F = Σm(1, 2, 3) de 4 variables.",
    "dig_dontcare": "Sea F = Σm(4, 9) con inespecificaciones d(10, 11, 12, 13, 14, 15) de 4 variables.",
    "dig_cmos": "Un circuito CMOS tiene C_L = 50 fF, V_DD = 1.2 V, f_clk = 500 MHz y α = 0.25.",
    # Señales
    "sig_sys": "Dado el sistema discreto y[n] = y[n-1] - 0.25*y[n-2] + x[n].",
    "sig_dft": "Una señal se muestrea a fs = 10 kHz con N = 2000 muestras y bin k = 397.",
    "sig_samp": "Una señal de audio de 4 kHz se cuantifica con 8 bits en 1 canal.",
    # Física / EAFO
    "phy_wave": "Una onda plana de frecuencia 1 GHz se propaga en un medio con índice de refracción n = 1.5.",
    "phy_fall": "Se deja caer una piedra de 2 kg desde una torre durante 3 s.",
    "phy_motor": "Un motor eleva una carga de 50 kg una altura de 20 m en 10 s a 230 V con rendimiento del 80%.",
    # Matemáticas / PPE
    "math_func": "Dada la función f(x) = x^3 - 3*x^2 + 2.",
    "math_mat": "Sea la matriz A = [[2, 1], [1, 3]] y el vector b = [5, 10].",
    "math_bayes": "Un detector tiene P(F) = 0.02, P(A|F) = 0.95 y P(A|Fc) = 0.05.",
    "math_binom": "Sea X ~ B(10, 0.3).",
    # Aeroespacial
    "aero_leo": "Un satélite en órbita circular alrededor de la Tierra a 400 km de altitud.",
    "aero_hoh": "Un satélite en órbita circular a 400 km realiza una transferencia de Hohmann hasta 35786 km.",
    "aero_link": "Un satélite a 400 km transmite a 2 GHz con elevación de 90°.",
}

_LAB_EDITOR_SPEC: dict[str, dict] = {
    "circuits": {
        "title": "Figura detectada · Netlist SPICE editable",
        "placeholder": "Netlist SPICE (ej.\nV1 1 0 12\nR1 1 2 1k\nR2 2 0 2k)",
        "chips": [
            {"id": "V", "label": "+ V"}, {"id": "R", "label": "+ R"}, {"id": "C", "label": "+ C"},
            {"id": "L", "label": "+ L"}, {"id": "D", "label": "+ D"}, {"id": "Q", "label": "+ BJT"},
            {"id": "M", "label": "+ MOS"}, {"id": "divider", "label": "Divisor"}, {"id": "rc", "label": "RC"},
            {"id": "rlc", "label": "RLC"}, {"id": "wheatstone", "label": "Puente"},
        ],
        "asks": [
            {"label": "V nodos", "ask": "Calcula las tensiones en los nodos."},
            {"label": "I ramas", "ask": "Calcula las corrientes de rama."},
            {"label": "Potencias", "ask": "Calcula las potencias disipadas."},
            {"label": "Thévenin", "ask": "Calcula el equivalente de Thévenin."},
        ],
    },
    "digital": {
        "title": "Figura detectada · Función / tabla digital editable",
        "placeholder": "Ej.: Sea F = Σm(1, 2, 3) de 4 variables.",
        "chips": [
            {"id": "dig_clz4", "label": "CLZ4 Σm"},
            {"id": "dig_dontcare", "label": "Con X (d)"},
            {"id": "dig_cmos", "label": "CMOS P_dyn"},
        ],
        "asks": [
            {"label": "SOP mínima", "ask": "Obtén la forma mínima en suma de productos (SOP)."},
            {"label": "Riesgos", "ask": "Analiza los riesgos estáticos."},
            {"label": "Potencia CMOS", "ask": "Calcula la potencia dinámica CMOS."},
        ],
    },
    "signals": {
        "title": "Figura detectada · Sistema / señal editable",
        "placeholder": "Ej.: y[n] = y[n-1] - 0.25*y[n-2] + x[n]  o  fs = 10 kHz, N = 2000, k = 397",
        "chips": [
            {"id": "sig_sys", "label": "y[n] cascada"},
            {"id": "sig_dft", "label": "DFT (fs, N, k)"},
            {"id": "sig_samp", "label": "Muestreo"},
        ],
        "asks": [
            {"label": "Causalidad/BIBO", "ask": "Estudia su causalidad y estabilidad BIBO."},
            {"label": "Respuesta h[n]", "ask": "Obtén la respuesta impulsional h[n]."},
            {"label": "DFT Δf y f_k", "ask": "Calcula la resolución en frecuencia de la DFT y la frecuencia analógica del bin k."},
        ],
    },
    "physics": {
        "title": "Figura detectada · Datos físicos editables",
        "placeholder": "Ej.: Onda plana f = 1 GHz, n = 1.5  o  m = 2 kg, t = 3 s",
        "chips": [
            {"id": "phy_wave", "label": "Onda plana"},
            {"id": "phy_fall", "label": "Caída libre"},
            {"id": "phy_motor", "label": "Motor + η"},
        ],
        "asks": [
            {"label": "v y λ", "ask": "Calcula la velocidad de fase y la longitud de onda."},
            {"label": "η y Brewster", "ask": "Calcula la impedancia intrínseca y, si incide hacia aire con n2 = 1.0, el ángulo de Brewster."},
            {"label": "Energía y P", "ask": "Calcula la velocidad final, la altura y la energía cinética."},
        ],
    },
    "maths": {
        "title": "Figura detectada · Función / matriz / PPE editable",
        "placeholder": "Ej.: f(x) = x^3 - 3*x^2 + 2  o  P(F)=0.02, P(A|F)=0.95, P(A|Fc)=0.05",
        "chips": [
            {"id": "math_func", "label": "f(x)"},
            {"id": "math_mat", "label": "Matriz A, b"},
            {"id": "math_bayes", "label": "Bayes PPE"},
            {"id": "math_binom", "label": "Binomial"},
        ],
        "asks": [
            {"label": "Tangente x=2", "ask": "Calcula la recta tangente en x = 2."},
            {"label": "Extremos", "ask": "Halla los extremos relativos."},
            {"label": "Bayes P(F|A)", "ask": "a) Calcule la probabilidad total P(A). b) Calcule P(F|A) por Bayes."},
            {"label": "E[X] y σ", "ask": "Calcula la esperanza y la desviación típica."},
        ],
    },
    "aerospace": {
        "title": "Figura detectada · Datos orbitales / enlace editables",
        "placeholder": "Ej.: Órbita circular h = 400 km, transferencia a 35786 km, f = 2 GHz",
        "chips": [
            {"id": "aero_leo", "label": "Órbita LEO"},
            {"id": "aero_hoh", "label": "Hohmann"},
            {"id": "aero_link", "label": "Enlace FSPL"},
        ],
        "asks": [
            {"label": "v y período", "ask": "Calcula su velocidad orbital y su período."},
            {"label": "Δv Hohmann", "ask": "Calcula los impulsos Δv y el tiempo de transferencia de Hohmann hasta 35786 km."},
            {"label": "FSPL (dB)", "ask": "Calcula las pérdidas en espacio libre (FSPL) a 2 GHz con elevación de 90°."},
        ],
    },
}


def _validate_figure_data_live(data: str, domain: str) -> tuple[bool, str]:
    """Valida en tiempo real los datos del editor según el laboratorio activo."""
    clean = (data or "").strip()
    if not clean:
        return False, ""
    dom = domain if domain in _LAB_EDITOR_SPEC else "circuits"
    if dom == "circuits":
        return _validate_netlist_live(clean)
    if dom == "digital":
        import re as _re
        if _re.search(r"(?i)(?:Σm|∑m|ΠM|minterm|maxterm|cmos|f\s*=|0x[0-9a-f]+|0b[01]+)", clean):
            return True, "✓ Datos digitales listos"
        return False, "⚠ Indica F = Σm(...), expresión booleana o parámetros CMOS"
    if dom == "signals":
        import re as _re
        if _re.search(r"(?i)(?:y\s*\[n\]|h\s*\[n\]|fs\s*=|hz|khz|mhz|bits|dft|n\s*=\s*\d+)", clean):
            return True, "✓ Sistema / señal listos"
        return False, "⚠ Indica y[n] = ..., fs/N/k (DFT) o frecuencia/bits"
    if dom == "physics":
        import re as _re
        if _re.search(r"(?i)\d+(?:[.,]\d+)?\s*(?:m/s|kg|m|s|hz|khz|mhz|ghz|v|a|w|j|n|ω|ohm|°|rad|%)|\bn\s*=\s*\d", clean):
            return True, "✓ Magnitudes físicas detectadas"
        return False, "⚠ Incluye magnitudes con unidades (m, s, kg, Hz, n = …)"
    if dom == "maths":
        import re as _re
        if _re.search(r"(?i)(?:[fgh]\s*\(\s*[a-z]\s*\)\s*=|\[\[|p\s*\(|b(?:inomial)?\s*\(|pois(?:son)?\s*\(|sum\s*\(|demuestra)", clean):
            return True, "✓ Expresión matemática lista"
        return False, "⚠ Indica f(x)=..., matriz A=[[...]] o P(...)=..."
    if dom == "aerospace":
        import re as _re
        if _re.search(r"(?i)(?:\d+\s*km|\d+\s*(?:ghz|mhz)|hohmann|fspl|[oó]rbita|sat[eé]lite)", clean):
            return True, "✓ Parámetros orbitales listos"
        return False, "⚠ Indica altitud (km), frecuencia (GHz) o elevación (°)"
    return True, "✓ Datos listos"


def _next_auto_component(net: str, kind: str) -> str:
    """Genera el siguiente componente autonumerado (p. ej. R3 si ya existen R1 y R2)."""
    import re as _re

    nums = [int(m[1]) for m in _re.finditer(rf"(?im)^\s*{kind}(\d+)\b", net or "")]
    nxt = (max(nums) + 1) if nums else 1
    defaults = {
        "V": "1 0 12", "R": "1 2 1k", "C": "2 0 10u", "L": "1 2 10m", "I": "0 1 10m",
        "D": "1 2 Si", "Q": "2 1 0 NPN", "M": "2 1 0 NMOS", "U": "1 2 3 OPAMP",
    }
    return f"{kind}{nxt} {defaults.get(kind, '1 0 1k')}"


def _validate_netlist_live(net: str) -> tuple[bool, str]:
    """Valida en tiempo real la netlist SPICE (2, 3 y 4 terminales): sintaxis, masa 0, cortos y nodos abiertos."""
    from academic_core.application.circuit_exam_solver import parse_spice_line

    raw_lines = [ln.strip() for ln in (net or "").splitlines() if ln.strip()]
    if not raw_lines:
        return False, ""
    deg: dict[str, int] = {}
    seen_refs: dict[str, int] = {}
    dup_refs: list[str] = []
    bad_idx: list[int] = []
    short_idx: list[tuple[int, str]] = []
    valid = 0
    for i, ln in enumerate(raw_lines, start=1):
        parsed = parse_spice_line(ln)
        if parsed is None:
            bad_idx.append(i)
        else:
            valid += 1
            ref_u, nodes, _val = parsed
            seen_refs[ref_u] = seen_refs.get(ref_u, 0) + 1
            if seen_refs[ref_u] == 2:
                dup_refs.append(ref_u)
            if len(nodes) == 2 and nodes[0] == nodes[1]:
                short_idx.append((i, nodes[0]))
            for nd in nodes:
                deg[nd] = deg.get(nd, 0) + 1
    if bad_idx:
        return False, f"⚠ Línea {bad_idx[0]} no válida (formato: R1 1 2 1k o Q1 2 1 0 NPN)"
    if dup_refs:
        return False, f"⚠ Referencia duplicada: {dup_refs[0]}"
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
        self._last_solution: ExamSolution | None = None
        self._msg = ""
        self._figure_crops: list[str] = []
        self._figure_crop_paths_raw: list[str] = []
        self._figure_overlays: list[str] = []
        self._crop_index = 0
        self._show_overlay = False
        self._zoom = 1.0
        self._rotation = 0
        self._netlist = ""
        self._netlist_history: list[str] = []
        self._netlist_redo: list[str] = []
        self._editor_open = False
        self._recent: list[dict] = []
        self._elapsed_ms = 0
        self._solve_t0 = 0.0
        self._ollama_ready = False
        self._ollama_model = ""
        self._quick_tool_result = ""
        self._subjects_cache: list[dict] | None = None
        self._projects_cache: list[dict] | None = None
        self._physical_ok = True
        self._physical_alerts: list[str] = []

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
        active_dom = self._domain if self._domain in _LAB_EDITOR_SPEC else "circuits"
        spec = _LAB_EDITOR_SPEC[active_dom]
        net_ok, net_status = _validate_figure_data_live(self._netlist, active_dom)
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
            "canRedoNetlist": bool(self._netlist_redo),
            "netlistOk": net_ok,
            "netlistStatus": net_status,
            "editorTitle": spec["title"],
            "editorPlaceholder": spec["placeholder"],
            "editorChips": spec["chips"],
            "editorAsks": spec["asks"],
            "hasFigureEditor": bool(self._editor_open or self._figure_crops or self._netlist),
            "recent": [{"title": r["title"], "domain": r["domain"], "solved": r["solved"]} for r in self._recent],
            "elapsedMs": self._elapsed_ms,
            "preStepCount": sum(
                1 for p in res.get("parts", []) for st in p.get("steps", []) if st.get("isPre")
            ),
            "physicalOk": self._physical_ok,
            "physicalAlerts": list(self._physical_alerts),
            "liveStats": self._compute_live_stats(),
            "ollamaReady": self._ollama_ready,
            "ollamaModel": self._ollama_model,
            "subjects": self._list_subjects(),
            "projects": self._list_projects(),
            "quickTools": list(_QUICK_ENG_TOOLS),
            "quickToolResult": self._quick_tool_result,
        }

    @Slot(str, str, str, result=str)
    def runQuickTool(self, tool_id: str, a1: str = "", a2: str = "") -> str:
        """Ejecuta cualquiera de las 20 herramientas rápidas de ingeniería y estudio desde ExamSolver.qml."""
        from academic_core.application import exam_study_analytics as ESA

        tid = (tool_id or "").strip().lower()
        p1, p2 = (a1 or "").strip(), (a2 or "").strip()
        try:
            if tid == "e12":
                r_std, err = ESA.standard_e12_resistor(float(p1.replace(",", ".")))
                out = f"R_E12 = {r_std:g} Ω (error {err * 100:.2f} %)"
            elif tid == "db_sum":
                vals = [float(x.strip().replace(",", ".")) for x in p1.split(",") if x.strip()]
                out = f"Suma incoherente = {ESA.decibel_add_incoherent(vals):.3f} dB"
            elif tid == "db_sub":
                res = ESA.decibel_subtract_noise(float(p1.replace(",", ".")), float(p2.replace(",", ".")))
                out = f"Señal limpia = {res:.3f} dB" if res is not None else "Señal <= ruido (sin solución real)"
            elif tid == "z_par":
                zs = [complex(x.strip().replace(" ", "").replace("i", "j")) for x in p1.split(",") if x.strip()]
                z = ESA.parallel_impedances(zs)
                mag, deg = ESA.rect_to_phasor(z)
                out = f"Z_eq = {z.real:.4g} {z.imag:+.4g}j Ω  ({mag:.4g} ∠ {deg:.2f}°)"
            elif tid == "z_ser":
                zs = [complex(x.strip().replace(" ", "").replace("i", "j")) for x in p1.split(",") if x.strip()]
                z = ESA.series_impedances(zs)
                mag, deg = ESA.rect_to_phasor(z)
                out = f"Z_eq = {z.real:.4g} {z.imag:+.4g}j Ω  ({mag:.4g} ∠ {deg:.2f}°)"
            elif tid == "polar_rect":
                z = ESA.phasor_to_rect(float(p1.replace(",", ".")), float(p2.replace(",", ".")))
                out = f"{z.real:.5g} {z.imag:+.5g}j"
            elif tid == "rect_polar":
                mag, deg = ESA.rect_to_phasor(complex(p1.replace(" ", "").replace("i", "j")))
                out = f"|Z| = {mag:.5g}, ∠ = {deg:.2f}°"
            elif tid == "ieee754":
                d = ESA.binary_ieee754_float32(float(p1.replace(",", ".")))
                out = f"{d['hex']} · S={d['sign']} E={d['exponent']} (e={d['exp_unbiased']}) M={d['mantissa']}"
            elif tid == "c2":
                nb = int(p2) if p2 else 8
                b, h = ESA.twos_complement_encode(int(p1), nb)
                out = f"C2({nb}b) = {b} ({h})"
            elif tid == "gray":
                n = int(p1)
                g = ESA.gray_code_convert(n)
                out = f"Bin {n} → Gray {g} ({g:b}₂)"
            elif tid == "hamming":
                flip = int(p2) if p2 else 0
                r = ESA.hamming_7_4_encode_decode(p1, flip)
                out = f"Cod={r['encoded']} · Síndrome={r['syndrome']} · Decod={r['decoded']}"
            elif tid == "crc":
                out = f"Resto CRC = {ESA.crc_remainder(p1, p2 or '1011')}"
            elif tid == "final_grade":
                # p1 = "nota:peso, nota:peso" (ej. "6:0.3, 8:0.2"), p2 = "peso_final" (ej. "0.5")
                comp = [(float(x.split(":")[0]), float(x.split(":")[1])) for x in p1.split(",") if ":" in x]
                need, ok = ESA.grade_needed_on_final(comp, float(p2.replace(",", ".") or "0.5"), 5.0)
                out = f"Necesitas {need:.2f}/10 en el final ({'alcanzable' if ok else 'inalcanzable'})"
            elif tid == "gpa":
                items = [(float(x.split(":")[0]), float(x.split(":")[1])) for x in p1.split(",") if ":" in x]
                g10, g4 = ESA.weighted_gpa_ects(items)
                out = f"Media ECTS = {g10:.2f}/10  ({g4:.2f}/4.0)"
            elif tid == "time_budget":
                pts = {f"P{i+1}": float(x.strip()) for i, x in enumerate(p1.split(",")) if x.strip()}
                bud = ESA.exam_time_budget_allocator(pts, float(p2.replace(",", ".") or "90"))
                out = " · ".join(f"{k}: {v} min" for k, v in bud.items())
            elif tid == "uncertainty":
                # p1 = "V / R", p2 = "V=10±0.1, R=100±2"
                vmap = {}
                for chunk in p2.split(","):
                    if "=" in chunk and ("±" in chunk or "+-" in chunk):
                        k, rest = chunk.split("=", 1)
                        sep = "±" if "±" in rest else "+-"
                        v_s, s_s = rest.split(sep, 1)
                        vmap[k.strip()] = (float(v_s.strip()), float(s_s.strip()))
                val, sig = ESA.propagate_uncertainty(p1, vmap)
                out = f"f = {val:.5g} ± {sig:.4g}"
            elif tid == "sigfigs":
                out = ESA.significant_figures_round(float(p1.replace(",", ".")), int(p2 or "4"))
            elif tid == "dim_check":
                facs = [(x.split("^")[0].strip(), int(x.split("^")[1]) if "^" in x else 1) for x in p2.split("*") if x.strip()]
                ok, l_d, r_d = ESA.dimensional_consistency_check(p1, facs)
                out = f"{'✓ Dimensionalmente consistente' if ok else '✘ Inconsistente'} (LHS={l_d}, RHS={r_d})"
            elif tid == "sm2":
                parts_s = [x.strip() for x in p1.split(",")]
                e, d = ESA.study_spaced_repetition_next(float(parts_s[0]), int(parts_s[1]), int(p2 or "4"))
                out = f"Próximo repaso en {d} día(s) (ease={e})"
            else:
                out = f"Catálogo activo: {ESA.audit_100_catalog_summary()['total']} mejoras."
        except Exception as exc:  # noqa: BLE001
            out = f"Entrada no válida: {exc}"
        self._quick_tool_result = out
        self.changed.emit()
        return out

    def _list_subjects(self) -> list[dict]:
        if self._subjects_cache is not None:
            return self._subjects_cache
        if self._core is None:
            self._subjects_cache = []
            return self._subjects_cache
        try:
            from academic_core.application import subject_overview as so

            self._subjects_cache = [{"id": str(r.id), "name": str(r.name)} for r in so.rows(self._core)[:40]]
            return self._subjects_cache
        except Exception:  # noqa: BLE001
            self._subjects_cache = []
            return self._subjects_cache

    def _list_projects(self) -> list[dict]:
        if self._projects_cache is not None:
            return self._projects_cache
        if self._core is None:
            self._projects_cache = []
            return self._projects_cache
        try:
            projs = getattr(self._core, "projects", None)
            if projs is None:
                self._projects_cache = []
                return self._projects_cache
            items = projs.all() if hasattr(projs, "all") else []
            self._projects_cache = [
                {"id": str(getattr(p, "stable_id", None) or getattr(p, "id", "")), "name": str(getattr(p, "name", ""))}
                for p in items[:40]
            ]
            return self._projects_cache
        except Exception:  # noqa: BLE001
            self._projects_cache = []
            return self._projects_cache

    @Slot()
    def refreshArchiveTargets(self) -> None:
        self._subjects_cache = None
        self._projects_cache = None
        self.changed.emit()

    def _probe_ollama(self) -> tuple[bool, str]:
        import json as _json
        import urllib.request

        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=0.35) as resp:
                data = _json.loads(resp.read().decode("utf-8", errors="replace"))
            models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
            return True, (models[0] if models else "Ollama activo")
        except Exception:  # noqa: BLE001
            return False, ""

    @Slot()
    def refreshLocalAI(self) -> None:
        self._ollama_ready, self._ollama_model = self._probe_ollama()
        self.changed.emit()

    @Slot(result=bool)
    def startLocalAI(self) -> bool:
        """Arranca el servidor local Ollama bajo demanda sin abrir consola."""
        import os as _os
        import shutil
        import subprocess
        import time as _t

        ok, model = self._probe_ollama()
        if ok:
            self._ollama_ready, self._ollama_model = True, model
            self._msg = f"IA local activa ({model})."
            self.changed.emit()
            return True

        exe = shutil.which("ollama")
        if not exe:
            cand = Path(_os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
            if cand.is_file():
                exe = str(cand)
        if not exe:
            self._ollama_ready, self._ollama_model = False, ""
            self._msg = "Ollama no está instalado en este equipo."
            self.changed.emit()
            return False

        try:
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            subprocess.Popen(
                [exe, "serve"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            for _ in range(10):
                _t.sleep(0.25)
                ok, model = self._probe_ollama()
                if ok:
                    self._ollama_ready, self._ollama_model = True, model
                    self._msg = f"IA local activada ({model})."
                    self.changed.emit()
                    return True
            self._msg = "Ollama se está iniciando; pulsa de nuevo en unos segundos."
            self.changed.emit()
            return False
        except Exception as exc:  # noqa: BLE001
            self._msg = f"No se pudo iniciar Ollama: {exc}"
            self.changed.emit()
            return False

    @Slot(str, str, result=bool)
    def saveToSubject(self, subject_id: str, title: str = "") -> bool:
        """Exporta la resolución a PDF y la archiva en la Biblioteca de la asignatura."""
        if self._last_solution is None or self._core is None or not subject_id:
            return False
        import re as _re
        import tempfile

        slug = _re.sub(r"[^A-Za-z0-9_-]+", "_", (title or "resolucion_examen").strip())[:48] or "resolucion_examen"
        try:
            with tempfile.TemporaryDirectory(prefix="acore_exam_") as td:
                pdf_path = Path(td) / f"{slug}.pdf"
                export_solution_pdf(
                    self._last_solution,
                    pdf_path,
                    statement=self._text,
                    figure_paths=tuple(self._figure_crop_paths_raw),
                )
                props = self._core.library.propose([pdf_path], subject_id=subject_id)
                if not props:
                    return False
                self._core.library.take(props)
            self._msg = f"Resolución archivada en Biblioteca ({slug}.pdf)."
            self.changed.emit()
            return True
        except Exception as exc:  # noqa: BLE001
            self._msg = f"No se pudo guardar en Biblioteca: {exc}"
            self.changed.emit()
            return False

    @Slot(str, str, result=bool)
    def saveToProject(self, project_id: str, title: str = "") -> bool:
        """Exporta la resolución a PDF y LaTeX (.tex) y los adjunta al proyecto elegido."""
        if self._last_solution is None or self._core is None or not project_id:
            return False
        import re as _re
        import tempfile

        slug = _re.sub(r"[^A-Za-z0-9_-]+", "_", (title or "resolucion_examen").strip())[:48] or "resolucion_examen"
        try:
            with tempfile.TemporaryDirectory(prefix="acore_exam_") as td:
                pdf_path = Path(td) / f"{slug}.pdf"
                tex_path = Path(td) / f"{slug}.tex"
                figs = tuple(self._figure_crop_paths_raw)
                export_solution_pdf(self._last_solution, pdf_path, statement=self._text, figure_paths=figs)
                export_solution_latex(self._last_solution, tex_path, statement=self._text, figure_paths=figs)
                self._core.projects.add_file(project_id, pdf_path)
                self._core.projects.add_file(project_id, tex_path)
            self._msg = f"Resolución adjuntada al proyecto ({slug}.pdf y .tex)."
            self.changed.emit()
            return True
        except Exception as exc:  # noqa: BLE001
            self._msg = f"No se pudo guardar en el proyecto: {exc}"
            self.changed.emit()
            return False

    def _compute_live_stats(self) -> str:
        txt = (self._text or "").strip()
        if not txt:
            return ""
        _, pts = split_exam_parts(txt)
        lang = detect_exam_language(txt).upper()
        return f"{len(pts)} apartado(s) · {len(txt)} car. · {lang}"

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
            self._netlist_redo.clear()
            if len(self._netlist_history) > 20:
                self._netlist_history.pop(0)
            self._netlist = text
            self.changed.emit()

    @Slot()
    def undoNetlist(self) -> None:
        if self._netlist_history:
            self._netlist_redo.append(self._netlist)
            self._netlist = self._netlist_history.pop()
            self.changed.emit()

    @Slot()
    def redoNetlist(self) -> None:
        if self._netlist_redo:
            self._netlist_history.append(self._netlist)
            self._netlist = self._netlist_redo.pop()
            self.changed.emit()

    @Slot()
    def formatNetlist(self) -> None:
        """Normaliza mayúsculas, espacios y ordena fuentes (V/I) -> pasivos (R/C/L) -> activos (D/Q/M/U)."""
        from academic_core.application.circuit_exam_solver import parse_spice_line

        lines = [ln.strip() for ln in (self._netlist or "").splitlines() if ln.strip()]
        if not lines:
            return
        order = {"V": 0, "I": 1, "E": 2, "F": 2, "G": 2, "H": 2, "T": 2, "R": 3, "C": 4, "L": 5, "D": 6, "Q": 7, "M": 8, "U": 9}
        parsed: list[tuple[int, str, str]] = []
        other: list[str] = []
        for ln in lines:
            p = parse_spice_line(ln)
            if p is not None:
                ref, nodes, val = p
                fmt = f"{ref} {' '.join(nodes)} {val.strip()}"
                parsed.append((order.get(ref[0], 10), ref, fmt))
            else:
                other.append(ln)
        parsed.sort(key=lambda t: (t[0], t[1]))
        formatted = "\n".join([t[2] for t in parsed] + other)
        if formatted != self._netlist:
            self._netlist_history.append(self._netlist)
            self._netlist_redo.clear()
            self._netlist = formatted
            self.changed.emit()

    @Slot()
    def pasteClipboard(self) -> None:
        """Pega una captura de pantalla del portapapeles (Win+Shift+S) o texto de enunciado."""
        import tempfile
        from PySide6.QtGui import QGuiApplication

        cb = QGuiApplication.clipboard()
        if cb is None:
            return
        img = cb.image()
        if not img.isNull():
            out_dir = Path(tempfile.gettempdir()) / "academiccore_exam_crops"
            out_dir.mkdir(parents=True, exist_ok=True)
            dst = out_dir / "clipboard_capture.png"
            if img.save(str(dst), "PNG"):
                self.solveFile(str(dst), self._domain)
                return
        txt = (cb.text() or "").strip()
        if txt:
            self._text = txt
            self.changed.emit()

    @Slot(str)
    def handleDropUrl(self, url_str: str) -> None:
        """Acepta un PDF o imagen arrastrado sobre la pantalla."""
        local = QUrl(url_str).toLocalFile() if url_str.startswith("file:") else url_str
        if local and Path(local).is_file():
            self.solveFile(local, self._domain)

    @Slot(result=str)
    def solutionMarkdown(self) -> str:
        """Exporta la resolución paso a paso actual a Markdown limpio."""
        if self._last_solution is None:
            return ""
        return solution_to_markdown(self._last_solution, statement=self._text)

    @Slot(result=str)
    def solutionLatex(self) -> str:
        """Exporta la resolución paso a paso actual a LaTeX completo."""
        if self._last_solution is None:
            return ""
        return solution_to_latex(self._last_solution, statement=self._text)

    @Slot()
    def copySolutionMarkdown(self) -> None:
        from PySide6.QtGui import QGuiApplication

        md = self.solutionMarkdown()
        cb = QGuiApplication.clipboard()
        if cb is not None and md:
            cb.setText(md)

    @Slot()
    def copySolutionLatex(self) -> None:
        from PySide6.QtGui import QGuiApplication

        tex = self.solutionLatex()
        cb = QGuiApplication.clipboard()
        if cb is not None and tex:
            cb.setText(tex)

    @Slot(str, str, result=bool)
    def exportToPath(self, fmt: str, dest_path: str) -> bool:
        """Exporta la resolución actual a ``.tex``, ``.pdf``, ``.docx``, ``.html`` o ``.json``."""
        if self._last_solution is None or not dest_path:
            return False
        kind = (fmt or "").strip().lower()
        figs = tuple(self._figure_crop_paths_raw)
        try:
            if kind == "tex":
                export_solution_latex(self._last_solution, dest_path, statement=self._text, figure_paths=figs)
            elif kind == "pdf":
                export_solution_pdf(self._last_solution, dest_path, statement=self._text, figure_paths=figs)
            elif kind == "docx":
                export_solution_docx(self._last_solution, dest_path, statement=self._text, figure_paths=figs)
            elif kind == "html":
                export_solution_html(self._last_solution, dest_path, statement=self._text, figure_paths=figs)
            elif kind == "json":
                export_solution_json(self._last_solution, dest_path, statement=self._text)
            elif kind == "csv":
                export_solution_csv(self._last_solution, dest_path)
            elif kind == "py":
                export_solution_python_script(self._last_solution, dest_path, statement=self._text)
            elif kind == "slides":
                _save_file(dest_path, solution_to_slides_markdown(self._last_solution, statement=self._text))
            else:
                return False
            self._msg = f"Exportado correctamente en {Path(dest_path).name}."
            self.changed.emit()
            return True
        except Exception as exc:  # noqa: BLE001
            self._msg = f"No se pudo exportar ({kind}): {exc}"
            self.changed.emit()
            return False

    @Slot()
    def cleanStatementHeaders(self) -> None:
        """Mejora 99: limpia cabeceras UPC/ETSETB/ATENEA y glifos Unicode fake-bold en 1 clic."""
        cleaned = strip_exam_headers(clean_pdf_math_unicode(self._text or "")).strip()
        if cleaned != self._text:
            self._text = cleaned
            self.changed.emit()

    @Slot()
    def copyCompactSummary(self) -> None:
        """Mejora 95: copia un resumen compacto de 1 línea con los resultados de todos los apartados."""
        from PySide6.QtGui import QGuiApplication

        if self._last_solution is None:
            return
        chunks = [f"{(p.label + ') ') if p.label else ''}{p.summary}" for p in self._last_solution.parts if p.solved]
        cb = QGuiApplication.clipboard()
        if cb is not None and chunks:
            cb.setText(" | ".join(chunks))

    @Slot(int, str, result="QVariantMap")
    def checkUserAnswer(self, part_index: int, user_value_str: str) -> dict:
        """Compara la respuesta del estudiante (con conversión automática de unidades SI) con el apartado."""
        import re as _re

        if self._last_solution is None or not (0 <= part_index < len(self._last_solution.parts)):
            return {"ok": False, "message": "Apartado no disponible."}

        si_mult = {
            "": 1.0, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
            "m": 1e-3, "c": 1e-2, "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12,
        }

        def _parse_qty(raw: str) -> tuple[float | None, str]:
            s = (raw or "").strip().replace("\u202f", " ").replace(",", ".")
            m = _re.match(r"^\s*([-+]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)\s*([fpnuµμmcKMGkT]?)(Hz|Ω|ω|ohm|VA|var|dBm|dBW|dB|Wh|eV|Pa|rad|deg|°|%|V|A|W|F|H|J|s|m|g|N|K|B)?\s*$", s, _re.I)
            if not m:
                try:
                    return float(s), ""
                except ValueError:
                    return None, ""
            val = float(m[1])
            pref, unit = m[2] or "", (m[3] or "")
            if unit == "%":
                return val / 100.0, "%"
            # Evitar confundir "m" (metros) con prefijo mili cuando no hay unidad detrás
            if pref == "m" and not unit:
                return val, "m"
            mult = si_mult.get(pref, 1.0)
            if unit.lower() == "g" and pref == "k":
                mult = 1.0  # kg es unidad SI base
            return val * mult, unit

        uval, u_unit = _parse_qty(user_value_str)
        if uval is None:
            return {"ok": False, "message": "Introduce un número (opcionalmente con unidad, ej. 4 mA o 1.5 kHz)."}

        part = self._last_solution.parts[part_index]
        refs: list[float] = []
        for q in part.values:
            if isinstance(q.value, (int, float)):
                refs.append(float(q.value))
            else:
                pv, _ = _parse_qty(str(q.value))
                if pv is not None:
                    refs.append(pv)
        if not refs:
            return {"ok": False, "message": "Este apartado no tiene valores numéricos comparables."}

        # Comparar tanto el valor convertido a SI como el valor crudo (por si la magnitud está en %, km, min, dB)
        raw_num_m = _re.match(r"^\s*([-+]?\d+(?:\.\d+)?(?:e[+-]?\d+)?)", (user_value_str or "").strip().replace(",", "."))
        cands = [uval]
        if raw_num_m and not u_unit:
            cands.append(float(raw_num_m[1]))
        best_err = min(abs(cv - ref) / max(1e-12, abs(ref)) for cv in cands for ref in refs)
        if best_err <= 0.015:
            return {"ok": True, "message": f"✓ Correcto (error {best_err * 100:.2f} %)"}
        return {"ok": False, "message": f"✘ Diferencia: {best_err * 100:.1f} %"}

    @Slot(int)
    def copyPartSummary(self, index: int) -> None:
        """Mejora 49: copia al portapapeles el resultado y pasos de un apartado concreto."""
        from PySide6.QtGui import QGuiApplication

        parts = (self._result or {}).get("parts", [])
        if not (0 <= index < len(parts)):
            return
        p = parts[index]
        lines = [f"{p.get('heading', '')}: {p.get('summary', '')}"]
        for st in p.get("steps", []):
            lines.append(f"  - {st.get('title', '')}: {st.get('result', '')}")
        cb = QGuiApplication.clipboard()
        if cb is not None:
            cb.setText("\n".join(lines))

    @Slot(str)
    def exportSolution(self, fmt: str) -> None:
        """Abre un diálogo nativo Guardar como... para exportar a LaTeX (.tex), PDF (.pdf) o Word (.docx)."""
        if self._last_solution is None:
            return
        from PySide6.QtWidgets import QFileDialog

        filters = {
            "tex": ("Guardar resolución en LaTeX", "resolucion_examen.tex", "LaTeX (*.tex)"),
            "pdf": ("Guardar resolución en PDF", "resolucion_examen.pdf", "PDF (*.pdf)"),
            "docx": ("Guardar resolución en Word", "resolucion_examen.docx", "Word (*.docx)"),
        }
        title, default_name, flt = filters.get(fmt.lower(), filters["pdf"])
        path, _ = QFileDialog.getSaveFileName(None, title, default_name, flt)
        if path:
            self.exportToPath(fmt, path)

    @Slot(int)
    def restoreRecent(self, index: int) -> None:
        """Restaura una resolución reciente de la sesión actual en 1 clic."""
        if 0 <= index < len(self._recent):
            item = self._recent[index]
            self._text = item["text"]
            self._domain = item["domain"]
            self._last_solution = item["solution"]
            self._result = _serialize(item["solution"])
            self._msg = ""
            self.changed.emit()

    def _record_recent(self, sol: ExamSolution) -> None:
        if not self._text.strip() or not sol.parts:
            return
        short = self._text.strip().splitlines()[0][:36]
        if len(self._text.strip()) > 36:
            short += "…"
        entry = {
            "title": short,
            "text": self._text,
            "domain": sol.domain,
            "solved": f"{sol.solved_count}/{len(sol.parts)}",
            "solution": sol,
        }
        self._recent = [r for r in self._recent if r["text"] != self._text][:7]
        self._recent.insert(0, entry)

    @Slot()
    def toggleFigureEditor(self) -> None:
        self._editor_open = not self._editor_open
        self.changed.emit()

    @Slot()
    def copyNetlist(self) -> None:
        from PySide6.QtGui import QGuiApplication

        cb = QGuiApplication.clipboard()
        if cb is not None and self._netlist:
            cb.setText(self._netlist)

    @Slot(str)
    def insertNetlistSnippet(self, kind: str) -> None:
        if kind in ("V", "R", "C", "L", "I", "D", "Q", "M", "U"):
            snippet = _next_auto_component(self._netlist, kind)
        else:
            snippet = _NETLIST_TEMPLATES.get(kind, "")
        if not snippet:
            return
        self._netlist_history.append(self._netlist)
        if kind not in ("V", "R", "C", "L", "I", "D", "Q", "M", "U") or not self._netlist.strip():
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
        active_dom = self._domain if self._domain in _LAB_EDITOR_SPEC else "circuits"
        base = _re.sub(r"(?is)\bNETLIST\s*:.*?(?:\n\s*\n|$)", "", self._text or "").strip()
        if ask_phrase.strip():
            base = ask_phrase.strip()
        elif not base:
            base = "a) Calcula las tensiones en los nodos.\nb) Calcula las corrientes de rama." if active_dom == "circuits" else ""
        if active_dom == "circuits":
            combined = f"NETLIST:\n{net}\n\n{base}".strip() if net else base
        else:
            combined = f"{net}\n{base}".strip() if net else base
        self.solve(combined, active_dom if net and self._domain == "auto" else self._domain)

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
        import time as _t
        self._solve_t0 = _t.monotonic()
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
        self._figure_crop_paths_raw = list(res.figure_crop_paths)
        self._figure_crops = [QUrl.fromLocalFile(str(Path(p).resolve())).toString() for p in res.figure_crop_paths]
        self._figure_overlays = [QUrl.fromLocalFile(str(Path(p).resolve())).toString() for p in res.figure_overlay_paths]
        self._crop_index = 0
        self._show_overlay = bool(self._figure_overlays)
        self._zoom = 1.0
        self._netlist = res.extracted_netlist or ""
        self._last_solution = res.solution if res.solution.parts else None
        self._result = _serialize(res.solution) if res.solution.parts else None
        if self._last_solution is not None:
            ok_p, alerts_p = check_physical_bounds(self._last_solution)
            self._physical_ok, self._physical_alerts = ok_p, list(alerts_p)
        else:
            self._physical_ok, self._physical_alerts = True, []
        if res.solution.parts:
            self._record_recent(res.solution)
        notes = list(res.warnings)
        if res.used_vlm:
            notes.insert(0, f"Transcrito con modelo de visión local ({res.vlm_model}) y resuelto por el motor.")
        elif res.figure_notes:
            notes.insert(0, " · ".join(res.figure_notes[:2]))
        self._msg = " ".join(notes).strip()
        self.changed.emit()

    def _apply_solution(self, sol: ExamSolution) -> None:
        import time as _t
        self._elapsed_ms = int(round((_t.monotonic() - self._solve_t0) * 1000.0)) if self._solve_t0 > 0 else 0
        self._last_solution = sol
        self._result = _serialize(sol)
        ok_p, alerts_p = check_physical_bounds(sol)
        self._physical_ok, self._physical_alerts = ok_p, list(alerts_p)
        self._record_recent(sol)
        self.changed.emit()

    def _failed(self, exc: Exception) -> None:
        super()._failed(exc)
        self._msg = f"No se pudo completar la resolución: {exc}"
        self.changed.emit()


__all__ = ["ExamSolverBridge"]
