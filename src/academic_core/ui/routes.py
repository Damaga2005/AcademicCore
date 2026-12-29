# SPDX-License-Identifier: MIT
"""Product routes (UX IA 2026): pure data + history, no Qt.

``area[/section[/item]]`` is the single source of truth for navigation.
Legacy keys used by the dashboard, Go menu and modules dialog
(``overview``, ``lab``, ``logic`` ...) resolve to routes here, so the 13
pinned pages are reached through one table instead of tab-title strings.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

AREAS: tuple[tuple[str, str], ...] = (
    ("home", "Inicio"),
    ("learn", "Asignaturas"),
    ("practice", "Practicar"),
    ("engineering", "Circuitos electrónicos"),
    ("settings", "Ajustes"),
)


@dataclass(frozen=True)
class Route:
    id: str
    area: str
    label: str
    target: str  # page key resolved by the main window
    section: bool = True  # shown in the contextual section bar
    needs_subject: bool = False


ROUTES: tuple[Route, ...] = (
    Route("home", "home", "Inicio", "dashboard", section=False),
    Route("learn/subjects", "learn", "Asignaturas", "subjects"),
    Route("learn/subject/summary", "learn", "Resumen", "overview", needs_subject=True),
    Route("learn/subject/activities", "learn", "Actividades", "activities", needs_subject=True),
    Route("learn/subject/grades", "learn", "Notas", "grades", needs_subject=True),
    Route("learn/subject/planning", "learn", "Planificación", "planning", needs_subject=True),
    Route("learn/mastery", "learn", "Dominio", "mastery"),
    Route("learn/library", "learn", "Biblioteca", "library"),
    Route("learn/documents", "learn", "Documentos", "documents"),
    Route("learn/math", "learn", "Matemáticas", "math"),
    Route("learn/physics", "learn", "Física", "physics"),
    Route("practice/exercises", "practice", "Ejercicios", "exercises"),
    Route("practice/sessions", "practice", "Sesiones", "sessions"),
    Route("practice/plan", "practice", "Plan", "plan"),
    Route("engineering/circuits", "engineering", "Circuitos", "circuits"),
    Route("engineering/analysis", "engineering", "Análisis", "analysis"),
    Route("engineering/lab", "engineering", "Laboratorio", "lab"),
    Route("engineering/digital-logic", "engineering", "Lógica digital", "digital"),
    Route("engineering/aerospace", "engineering", "Aeroespacial", "aerospace"),
    Route("engineering/signals", "engineering", "Señales y Sistemas", "signals"),
    Route("settings", "settings", "Ajustes", "settings", section=False),
)

_BY_ID = {r.id: r for r in ROUTES}

# Keys accepted by navigate_to()/_navigate() before the shell existed.
LEGACY: dict[str, str] = {
    "home": "home",
    "subjects": "learn/subjects",
    "overview": "learn/subject/summary",
    "activities": "learn/subject/activities",
    "grades": "learn/subject/grades",
    "planning": "learn/subject/planning",
    "resources": "learn/library",
    "documents": "learn/documents",
    "math": "learn/math",
    "physics": "learn/physics",
    "exercises": "practice/exercises",
    "sessions": "practice/sessions",
    "plan": "practice/plan",
    "mastery": "learn/mastery",
    "engineering": "engineering/circuits",
    "simulation": "engineering/analysis",
    "lab": "engineering/lab",
    "logic": "engineering/digital-logic",
    "aerospace": "engineering/aerospace",
    "signals": "engineering/signals",
    "settings": "settings",
}

_AREA_LABEL = dict(AREAS)


def area_label(area: str) -> str:
    return _AREA_LABEL.get(area, area)


def resolve(key: str) -> Route | None:
    """Route for a route id, a legacy key or an area name; None if unknown."""
    if key in _BY_ID:
        return _BY_ID[key]
    if key in LEGACY:
        return _BY_ID[LEGACY[key]]
    if key in _AREA_LABEL:
        return area_default(key)
    return None


def sections(area: str) -> tuple[Route, ...]:
    """Routes of ``area`` shown in the contextual section bar."""
    return tuple(r for r in ROUTES if r.area == area and r.section)


def area_default(area: str, last: str | None = None) -> Route:
    """Landing route of an area: the last visited section, else its first."""
    if last and last in _BY_ID and _BY_ID[last].area == area:
        return _BY_ID[last]
    return next(r for r in ROUTES if r.area == area)


def crumbs(route: Route, subject: str | None = None) -> list[tuple[str, str | None]]:
    """Breadcrumb trail ``[(text, route_id|None)]``.

    Only areas with several sections carry a section tail; a subject
    context is inserted for the subject routes. The last item is text.
    """
    trail: list[tuple[str, str | None]] = [(area_label(route.area), area_default(route.area).id)]
    if len(sections(route.area)) > 1:
        if route.needs_subject:
            trail.append((subject or "Sin asignatura", "learn/subject/summary"))
        trail.append((route.label, None))
    else:
        trail[0] = (trail[0][0], None)
    return trail


def goto_entries() -> list[tuple[str, str]]:
    """``(label, route_id)`` for the command palette's "Go to" group."""
    out = []
    for r in ROUTES:
        if r.section or r.id in ("home", "settings"):
            prefix = "" if r.id in ("home", "settings") else f"{area_label(r.area)}: "
            out.append((f"Ir a {prefix}{r.label}", r.id))
    return out


class History:
    """Back/forward stack of route ids (consecutive duplicates collapse)."""

    def __init__(self, limit: int = 100) -> None:
        self._items: list[str] = []
        self._pos = -1
        self._limit = limit

    @property
    def current(self) -> str | None:
        return self._items[self._pos] if self._pos >= 0 else None

    def push(self, route_id: str) -> None:
        if route_id == self.current:
            return
        del self._items[self._pos + 1:]
        self._items.append(route_id)
        if len(self._items) > self._limit:
            self._items.pop(0)
        self._pos = len(self._items) - 1

    def can_back(self) -> bool:
        return self._pos > 0

    def can_forward(self) -> bool:
        return self._pos < len(self._items) - 1

    def back(self) -> str | None:
        if not self.can_back():
            return None
        self._pos -= 1
        return self._items[self._pos]

    def forward(self) -> str | None:
        if not self.can_forward():
            return None
        self._pos += 1
        return self._items[self._pos]


# -- UI-21: navegación de las pantallas QML (maqueta) -------------------------------------
# La app de widgets sigue usando AREAS/ROUTES. Aquí se reagrupan las mismas rutas como la
# maqueta y se añaden las pantallas que aún no existen.
NEW_ROUTES: tuple[Route, ...] = (
    Route("calendar", "calendar", "Calendario", "calendar", section=False),
    Route("labs", "labs", "Todos", "labs"),
    Route("labs/exam", "labs", "Resolver examen completo", "labs"),
    Route("projects", "projects", "Proyectos", "projects", section=False),
    Route("projects/summary", "projects", "Resumen", "project_summary", section=False),
    Route("projects/tasks", "projects", "Tareas", "project_tasks", section=False),
    Route("projects/check", "projects", "Checklist", "project_check", section=False),
    Route("projects/files", "projects", "Archivos", "project_files", section=False),
    Route("projects/circuits", "projects", "Circuitos", "project_circuits", section=False),
    Route("projects/items", "projects", "Adjuntos", "project_items", section=False),
    Route("projects/edit", "projects", "Personalizar", "project_edit", section=False),
    Route("library/saved", "library", "Favoritos", "library_saved", section=False),
    Route("library/subject", "library", "Asignatura", "library_subject", section=False),
    Route("library/year", "library", "Curso", "library_year", section=False),
    Route("practice/exercise", "practice", "Ejercicio", "exercise", section=False),
    Route("errors", "practice", "Cuaderno de errores", "errors"),
    Route("reports", "reports", "Informes y exportación", "reports", section=False),
    Route("learn/subject/guide", "learn", "Guía docente", "guide", needs_subject=True),
    Route("engineering/fourier", "labs", "Señales y Fourier", "fourier"),
    Route("engineering/convolution", "labs", "Convolución y correlación", "convolution"),
    Route("engineering/multiplex", "labs", "Muestreo y modulación", "multiplex"),
    Route("engineering/dft", "labs", "Leer una DFT", "dft"),
    Route("engineering/listen", "labs", "Escuchar", "listen"),
    Route("engineering/filter-design", "labs", "Diseñar un filtro", "filter-design"),
    Route("engineering/comms", "labs", "Comunicaciones", "comms"),
    Route("engineering/samples", "labs", "Procesar muestras", "samples"),
    Route("engineering/signals-drill", "labs", "Ejercicios de señales", "signals"),
    Route("engineering/transform", "labs", "Transformar", "transform"),
    Route("engineering/devices", "labs", "Dispositivos", "devices"),
    Route("engineering/analog", "labs", "Analógico y filtros", "analog"),
    Route("engineering/control", "labs", "Control", "control"),
    Route("engineering/measurement", "labs", "Medida e incertidumbre", "measurement"),
    Route("engineering/rf", "labs", "Alta frecuencia", "rf"),
    Route("engineering/power", "labs", "Energía y tecnología", "power"),
    Route("engineering/calculators", "labs", "Calculadoras", "calculators"),
)

#: nombre en la maqueta de rutas que la app de widgets llama de otra forma
RAIL_LABELS = {
    "practice/sessions": "Exámenes",
    "practice/plan": "Plan para hoy",
    "engineering/circuits": "Resolver",
    "engineering/analysis": "Simular y medir",
    "engineering/lab": "Laboratorio virtual",
    "engineering/signals": "Sistemas discretos",
}

#: rótulo de grupo en la columna de secciones: va encima de esa ruta
RAIL_GROUPS = {
    "practice/exercises": "Practicar",
    "labs": "Laboratorios",
}

#: laboratorios con varias rutas agrupadas bajo una sola entrada en la barra lateral
LAB_GROUPS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("engineering/signals", "Señales y sistemas", (
        "engineering/signals", "engineering/fourier", "engineering/convolution",
        "engineering/multiplex", "engineering/dft", "engineering/listen",
        "engineering/filter-design", "engineering/comms", "engineering/samples",
        "engineering/signals-drill",
    )),
    ("engineering/circuits", "Circuitos", (
        "engineering/circuits", "engineering/transform",
        "engineering/analysis", "engineering/lab",
    )),
    ("engineering/devices", "Electrónica", (
        "engineering/devices", "engineering/analog", "engineering/control",
        "engineering/measurement", "engineering/rf", "engineering/power",
        "engineering/calculators",
    )),
)

#: (clave, etiqueta, rutas). La primera ruta es la de entrada.
RAIL: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("home", "Inicio", ("home",)),
    ("calendar", "Calendario", ("calendar",)),
    ("subjects", "Asignaturas", ("learn/subjects", "learn/subject/summary",
                                 "learn/subject/activities", "learn/subject/grades",
                                 "learn/subject/planning", "learn/subject/guide")),
    ("library", "Biblioteca", ("learn/library", "library/saved", "library/subject", "library/year", "learn/documents")),
    ("practice", "Practicar", ("practice/exercises", "practice/exercise", "practice/sessions",
                               "practice/plan", "errors", "learn/mastery")),
    ("labs", "Laboratorios", ("labs", "labs/exam", "learn/math", "learn/physics", "engineering/digital-logic",
                              "engineering/aerospace", "engineering/signals", "engineering/fourier", "engineering/convolution", "engineering/multiplex", "engineering/dft", "engineering/listen", "engineering/filter-design", "engineering/comms", "engineering/samples", "engineering/signals-drill",
                              "engineering/circuits", "engineering/transform",
                              "engineering/analysis", "engineering/lab",
                              "engineering/devices", "engineering/analog",
                              "engineering/control", "engineering/measurement",
                              "engineering/rf", "engineering/power",
                              "engineering/calculators")),
    ("projects", "Proyectos", ("projects", "projects/summary", "projects/tasks", "projects/check",
                               "projects/files", "projects/circuits", "projects/items", "projects/edit", "reports")),
    ("settings", "Ajustes", ("settings",)),
)

_NEW_BY_ID = {r.id: r for r in NEW_ROUTES}


def rail_route(key: str) -> Route | None:
    """Como :func:`resolve`, con las pantallas nuevas y las claves de la barra lateral."""
    for rail_key, _label, ids in RAIL:
        if key == rail_key:
            key = ids[0]
    route = _NEW_BY_ID.get(key) or resolve(key)
    if route is not None and route.id in RAIL_LABELS:
        return replace(route, label=RAIL_LABELS[route.id])
    return route


def rail_entry(route_id: str) -> tuple[str, str, tuple[str, ...]]:
    """La entrada de la barra lateral que contiene la ruta."""
    return next(entry for entry in RAIL if route_id in entry[2])


def lab_group(route_id: str) -> tuple[str, str, tuple[str, ...]] | None:
    """Grupo de laboratorio (entrada, título, subrutas) al que pertenece ``route_id``, o ``None``."""
    return next((entry for entry in LAB_GROUPS if route_id in entry[2]), None)


def rail_crumbs(route: Route, subject: str | None = None,
                project: str | None = None, shelf: str = "") -> list[tuple[str, str | None]]:
    _key, label, ids = rail_entry(route.id)
    if route.id == ids[0]:
        return [(label, None)]
    trail: list[tuple[str, str | None]] = [(label, ids[0])]
    if route.needs_subject:
        trail.append((subject or "Sin asignatura", "learn/subject/summary"))
    if route.area == "projects":
        trail.append((project or "Sin proyecto", "projects/summary"))
    if (group := lab_group(route.id)) is not None:
        trail.append((group[1], group[0] if route.id != group[0] else None))
    trail.append((shelf if shelf and route.id in ("library/subject", "library/year") else route.label, None))
    return trail
