# SPDX-License-Identifier: MIT
"""UI-owned persistence: window/route state and recently opened sections.

Certified data (subjects, deadlines, search history) stays in the
application layer; this only remembers where the user was.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QSettings

RECENT_ROUTES_KEY = "shell/recent_routes"
CIRCUIT_WORK_KEY = "circuits/now"
CIRCUIT_ROUTES = ("engineering/circuits", "engineering/analysis", "engineering/transform", "engineering/lab")
RECENT_ROUTES_LIMIT = 8
SEARCH_RECENTS_KEY = "search/recents"
SEARCH_RECENTS_LIMIT = 6
SCHEMATIC_STYLE_KEY = "circuits/schematic_style"
SUBJECT_TOOLS_KEY = "labs/subject_tools"
FOLDER_DYES_KEY = "library/folder_dyes"


def shell_settings() -> QSettings:
    """The app's QSettings, or an .ini in ACORE_DATA_DIR when set
    (tests and portable runs stay isolated from the user's registry)."""
    data_dir = os.environ.get("ACORE_DATA_DIR")
    if data_dir:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        return QSettings(str(Path(data_dir) / "ui-state.ini"), QSettings.Format.IniFormat)
    return QSettings("Academic Core", "Academic Core")


def schematic_style(settings: QSettings | None = None) -> str:
    """The stored IEC/ANSI choice for the schematic canvas ("" if never chosen).

    It is a UI preference, not part of the circuit: the netlist and
    ``circuits/1`` never change when the drawing style does."""
    return str((settings or shell_settings()).value(SCHEMATIC_STYLE_KEY, "")).strip().lower()


def set_schematic_style(style_id: str, settings: QSettings | None = None) -> None:
    """Persist the chosen style; also a valid slot for ``style_chosen``."""
    (settings or shell_settings()).setValue(SCHEMATIC_STYLE_KEY, str(style_id).strip().lower())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()  # microseconds: orders same-second visits


def folder_dyes(settings: QSettings | None = None) -> dict[str, dict]:
    """``{asignatura: {"colors": [tres] o [], "tone": tipo}}``: el color que tomó cada carpeta con sus primeros archivos."""
    raw = (settings or shell_settings()).value(FOLDER_DYES_KEY, "{}")
    try:
        items = json.loads(str(raw))
    except (TypeError, ValueError):
        return {}
    return {k: v for k, v in items.items() if isinstance(v, dict) and isinstance(v.get("colors"), list)} if isinstance(items, dict) else {}


def set_folder_dye(subject_id: str, colors: list[str], tone: str, settings: QSettings | None = None) -> None:
    st = settings or shell_settings()
    st.setValue(FOLDER_DYES_KEY, json.dumps(folder_dyes(st) | {subject_id: {"colors": colors, "tone": tone}}))


def recent_routes(settings: QSettings | None = None) -> list[dict]:
    """``[{"route": id, "label": text, "at": iso}]``, newest first."""
    raw = (settings or shell_settings()).value(RECENT_ROUTES_KEY, "[]")
    try:
        items = json.loads(str(raw))
    except (TypeError, ValueError):
        return []
    return [i for i in items if isinstance(i, dict) and i.get("route") and i.get("label")
            and i.get("at")]


def push_recent_route(route_id: str, label: str, at: str | None = None,
                      settings: QSettings | None = None) -> None:
    """Remember a section the user opened (deduplicated, newest first)."""
    st = settings or shell_settings()
    items = [i for i in recent_routes(st) if i["route"] != route_id]
    items.insert(0, {"route": route_id, "label": label, "at": at or now_iso()})
    st.setValue(RECENT_ROUTES_KEY, json.dumps(items[:RECENT_ROUTES_LIMIT]))


def set_work(text: str) -> None:
    """Lo que hay a medias en Circuitos, para decirlo en «Continuar» («Q1, R1… · V(c)»)."""
    shell_settings().setValue(CIRCUIT_WORK_KEY, text)


def work_of(route_id: str) -> str:
    """El trabajo concreto de una pantalla. Hoy solo lo dicen las de Circuitos, que comparten el circuito de Resolver."""
    return str(shell_settings().value(CIRCUIT_WORK_KEY, "") or "") if route_id in CIRCUIT_ROUTES else ""


def search_recents(settings: QSettings | None = None) -> list[dict]:
    """``[{"kind": grupo, "ref": clave de Nav, "label": …}]`` elegidos en la paleta, el último primero."""
    try:
        items = json.loads(str((settings or shell_settings()).value(SEARCH_RECENTS_KEY, "[]")))
    except (TypeError, ValueError):
        return []
    return [i for i in items if isinstance(i, dict) and all(isinstance(i.get(k), str) and i[k]
            for k in ("kind", "ref", "label"))] if isinstance(items, list) else []


def push_search_recent(kind: str, ref: str, label: str) -> None:
    items = [i for i in search_recents() if (i["kind"], i["ref"]) != (kind, ref)]
    items.insert(0, {"kind": kind, "ref": ref, "label": label})
    shell_settings().setValue(SEARCH_RECENTS_KEY, json.dumps(items[:SEARCH_RECENTS_LIMIT]))


def clear_search_recents() -> None:
    shell_settings().remove(SEARCH_RECENTS_KEY)


def subject_tools(settings: QSettings | None = None) -> dict[str, list[str]]:
    """``{asignatura: [herramienta]}`` elegidas a mano en la portada de laboratorios."""
    try:
        data = json.loads(str((settings or shell_settings()).value(SUBJECT_TOOLS_KEY, "{}")))
    except (TypeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: [t for t in v if isinstance(t, str)] for k, v in data.items()
            if isinstance(v, list)}


def set_subject_tools(subject_id: str, tools: list[str],
                      settings: QSettings | None = None) -> None:
    """Guarda la elección; una lista vacía la quita."""
    st = settings or shell_settings()
    data = subject_tools(st)
    data.pop(subject_id, None)
    if tools:
        data[subject_id] = list(tools)
    st.setValue(SUBJECT_TOOLS_KEY, json.dumps(data))
