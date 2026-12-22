# SPDX-License-Identifier: MIT
"""UI-7: puente de la portada de laboratorios (``qml/Labs.qml``)."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import cache

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import labs_catalog as catalog

from . import routes, state_store
from .dashboard import ago
from .qml_bridge import Bridge

#: trazos de la maqueta que no están ya en la barra lateral (``qml_nav.ICONS``)
ICONS = {
    "sigma": '<path d="M18 5H6l6 7-6 7h12"/>',
    "atom": '<circle cx="12" cy="12" r="1.5"/><ellipse cx="12" cy="12" rx="10" ry="4"/>'
            '<ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(60 12 12)"/>'
            '<ellipse cx="12" cy="12" rx="10" ry="4" transform="rotate(120 12 12)"/>',
    "circuit": '<rect x="3" y="3" width="18" height="18" rx="3"/>'
               '<path d="M7 12h3l1.5-3 3 6L16 12h1"/>',
    "chart": '<path d="M3 3v18h18"/><path d="M7 15l4-5 3 3 5-7"/>',
    "chip": '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4'
            'M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
    "wave": '<path d="M2 12c2-6 4-6 5 0s3 6 5 0 3-6 5 0 3 6 5 0"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/>'
              '<circle cx="12" cy="12" r="1"/>',
    "orbit": '<circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="4.5"/>',
    "lab": '<path d="M9 3h6M10 3v6L4 19a1 1 0 0 0 1 2h14a1 1 0 0 0 1-1L14 9V3"/>',
}

#: herramienta del catálogo → ruta
ROUTE_OF = {
    "math": "learn/math", "physics": "learn/physics", "solve": "engineering/circuits",
    "simulate": "engineering/analysis", "transform": "engineering/transform",
    "devices": "engineering/devices", "analog": "engineering/analog",
    "control": "engineering/control", "measurement": "engineering/measurement",
    "rf": "engineering/rf", "power": "engineering/power",
    "calculators": "engineering/calculators", "signals": "engineering/signals",
    "digital": "engineering/digital-logic", "aerospace": "engineering/aerospace",
}
_TOOL_OF = {route: tool for tool, route in ROUTE_OF.items()}

#: código → serie del tema más parecida al color de la maqueta (así sigue el modo oscuro y la
#: paleta para daltonismo); las demás asignaturas, gris como allí
SERIES_OF = {"230913": 1, "230910": 0, "230911": 2, "230914": 4, "230903": 3, "230301": 1}
SERIES_OTHER = 5
RECENT_SHOWN = 3
LINKS_SHOWN = 4


def when(iso: str, now: datetime) -> str:
    """Como la maqueta: «hace 2 días» durante la primera semana; después, la fecha."""
    text = ago(iso, now)
    if not text:
        return ""
    at = datetime.fromisoformat(iso)
    days = (now - (at if at.tzinfo else at.replace(tzinfo=timezone.utc))).days
    return f"hace {days} días" if 2 <= days < 7 else text


@cache
def engine_index() -> tuple[dict, dict]:
    """(cifras, nombres) de lo que el motor tiene registrado. Tarda: va en otro hilo."""
    from academic_core.domain.circuits.circuits.resolutor import calculadoras

    from .math_lab import BLOQUES
    from .physics_lab import BLOQUES_FISICA

    counts, names = {}, {}
    for key, blocks in (("math", BLOQUES), ("physics", BLOQUES_FISICA)):
        ops = [op.replace("_", " ") for _title, block in blocks for op in block]
        counts[key] = {"ops": len(ops), "topics": len(blocks)}
        names[key] = tuple(ops)
    titles = tuple(title for _id, title, _inputs in calculadoras())
    counts["calculators"], names["calculators"] = {"ops": len(titles)}, titles
    return counts, names


class LabsBridge(Bridge):
    changed = Signal()   # búsqueda y cifras
    refreshed = Signal()  # recientes y asignaturas

    def __init__(self, core=None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.core = core  # AcademicApp; sin él no hay recientes ni asignaturas
        self._query = ""
        self._counts: dict = {}
        self._names: dict = {}
        self._recent: list[dict] = []
        self._subjects: list[dict] = []

    @Slot()
    def refresh(self) -> None:
        """Al entrar en la pantalla: datos del alumno y, la primera vez, índice del motor."""
        if not self._names:
            self.run(self._store_index, engine_index)
        self._read()

    def _read(self) -> None:
        if self.core is None:
            return
        try:
            self._recent, self._subjects = self._read_recent(), self._read_subjects()
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
        self.refreshed.emit()

    def _store_index(self, index: tuple[dict, dict]) -> None:
        self._counts, self._names = index
        self.changed.emit()

    def _read_recent(self) -> list[dict]:
        now, lab_routes = datetime.now(timezone.utc), routes.rail_entry("labs")[2][1:]
        out = []
        for item in state_store.recent_routes():
            if item["route"] in lab_routes:
                tool = catalog.BY_ID.get(_TOOL_OF.get(item["route"], ""))
                out.append({"route": item["route"], "when": when(item["at"], now),
                            "name": tool.name if tool else routes.rail_route(item["route"]).label,
                            "group": state_store.work_of(item["route"]) or (tool.group if tool else "Circuitos y electrónica"),
                            "icon": ICONS[tool.icon if tool else "lab"]})
        return out[:RECENT_SHOWN]

    def _read_subjects(self) -> list[dict]:
        assigned = state_store.subject_tools()
        out = []
        for s in self.core.academic.all_subjects():
            if s.state != "cursando":
                continue
            own = assigned.get(s.stable_id, [])
            links = catalog.links_for(s.code, own)
            out.append({
                "id": s.stable_id, "name": s.name,
                "series": SERIES_OF.get(s.code, SERIES_OTHER), "assigned": own,
                "more": max(0, len(links) - LINKS_SHOWN),
                "links": [{"name": name, "icon": ICONS[icon], "route": ROUTE_OF[tool],
                           "where": catalog.BY_ID[tool].where}
                          for name, icon, tool in links[:LINKS_SHOWN]]})
        return sorted(out, key=lambda s: catalog.norm(s["name"]))

    @Property("QVariantList", notify=refreshed)
    def recent(self) -> list[dict]:
        return self._recent

    @Property("QVariantList", notify=refreshed)
    def subjects(self) -> list[dict]:
        return self._subjects

    @Property("QVariantList", constant=True)
    def choices(self) -> list[dict]:
        """Las herramientas que se pueden asignar a una asignatura."""
        return [{"id": t.id, "name": t.name} for t in catalog.TOOLS]

    @Slot(str, "QVariantList")
    def assign(self, subject_id: str, tools: list) -> None:
        state_store.set_subject_tools(subject_id, [t for t in tools if t in catalog.BY_ID])
        self._read()

    @Property(str, notify=changed)
    def query(self) -> str:
        return self._query

    @Slot(str)
    def search(self, text: str) -> None:
        if text.strip() != self._query:
            self._query = text.strip()
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def tools(self) -> list[dict]:
        """Todas, o las que coinciden con la búsqueda."""
        return [{"id": t.id, "name": t.name, "group": t.group, "icon": ICONS[t.icon],
                 "route": ROUTE_OF[t.id], "desc": catalog.describe(t, self._counts),
                 "match": " · ".join(hits[:3]) + (f" · +{len(hits) - 3}" if len(hits) > 3 else "")}
                for t, hits in catalog.search(self._query, self._names)]
