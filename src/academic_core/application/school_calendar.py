# SPDX-License-Identifier: MIT
"""Calendario académico guardado: periodos, días A/B, festivos y las clases de cada día.

Única lectura de «qué clases hay»: la usan el calendario, la ficha de la asignatura, la agenda,
los avisos de solape y la exportación .ics.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta
import json
import re

from academic_core.application.forms import FormError
from academic_core.domain import school_calendar as SC
from academic_core.domain.schedule import Series

SETTING_REGIONS = "calendar.regions"
SETTING_OVERRIDES = "calendar.class_overrides"

_MONTHS_ES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}
_MONTH_PAT = "|".join(_MONTHS_ES)
_RANGE_ES = re.compile(
    rf"\bdel?\s+(\d{{1,2}})\s+de\s+({_MONTH_PAT})(?:\s+de\s+(\d{{4}}))?\s+al?\s+(\d{{1,2}})\s+de\s+({_MONTH_PAT})(?:\s+de\s+(\d{{4}}))?",
    re.I,
)
_SINGLE_ES = re.compile(rf"\b(\d{{1,2}})\s+de\s+({_MONTH_PAT})(?:\s+de\s+(\d{{4}}))?", re.I)
_RANGE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\s*[-–a]\s*(\d{1,2})/(\d{1,2})/(\d{4})\b")
_SINGLE_NUM = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")


@dataclass(frozen=True)
class Session:
    ref: str
    series: Series
    day: date
    state: str  # si | anulada | otro_tipo


def as_series(r: dict) -> Series:
    return Series(r["subject_id"], r["kind"], r["weekday"], r["start"], r["end"],
                  date.fromisoformat(r["first_day"]), date.fromisoformat(r["last_day"]),
                  r["interval_weeks"], r["room"], r["day_type"])


class SchoolCalendar:
    def __init__(self, repo, series, personal):
        self.repo = repo
        self.series = series
        self.personal = personal

    # -- festivos incluidos ------------------------------------------------------------------
    def regions(self) -> tuple[str, ...]:
        chosen = self.personal.setting(SETTING_REGIONS, ",".join(SC.REGIONS)).split(",")
        return tuple(r for r in SC.REGIONS if r in chosen)

    def set_region(self, region: str, on: bool) -> None:
        now = set(self.regions())
        now = now | {region} if on else now - {region}
        self.personal.set_setting(SETTING_REGIONS, ",".join(r for r in SC.REGIONS if r in now))

    # -- periodos y tipos de día -------------------------------------------------------------
    def periods(self) -> list[SC.Period]:
        return self.repo.periods()

    def add_period(self, kind: str, title: str, first: date, last: date, follows: int = 0) -> None:
        if last < first:
            raise FormError("La fecha final es anterior a la inicial")
        self.repo.add_period(SC.Period(kind, title, first, last, follows))

    def delete_period(self, period_id: int) -> None:
        self.repo.delete_period(period_id)

    def day_types(self) -> dict[date, str]:
        return self.repo.day_types()

    def set_day_type(self, day: date, kind: str) -> None:
        """``""`` lo borra."""
        if kind and kind not in SC.DAY_TYPES:
            raise ValueError(f"day type must be one of {SC.DAY_TYPES}")
        self.repo.set_day_type(day, kind)

    # -- excepciones de una sola clase (anular / mover) --------------------------------------
    def _overrides(self) -> dict[str, dict]:
        raw = self.personal.setting(SETTING_OVERRIDES, "{}")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}

    def _save_overrides(self, data: dict[str, dict]) -> None:
        self.personal.set_setting(SETTING_OVERRIDES, json.dumps(data, ensure_ascii=False))

    def cancel_session(self, ref: str, day: date, reason: str = "") -> None:
        """Anula únicamente la ocurrencia de la serie ``ref`` en la fecha ``day``."""
        data = self._overrides()
        data[f"{ref}|{day.isoformat()}"] = {"action": "cancel", "reason": reason.strip()}
        self._save_overrides(data)

    def move_session(self, ref: str, old_day: date, new_day: date,
                     new_start: str = "", new_end: str = "", new_room: str = "") -> None:
        """Mueve únicamente la ocurrencia de ``ref`` en ``old_day`` a ``new_day`` (y opcionalmente horario/aula)."""
        data = self._overrides()
        data[f"{ref}|{old_day.isoformat()}"] = {
            "action": "move",
            "new_day": new_day.isoformat(),
            "start": new_start.strip(),
            "end": new_end.strip(),
            "room": new_room.strip(),
        }
        self._save_overrides(data)

    def restore_session(self, ref: str, day: date) -> bool:
        data = self._overrides()
        key = f"{ref}|{day.isoformat()}"
        if key not in data:
            return False
        del data[key]
        self._save_overrides(data)
        return True

    # -- importar calendario escolar en PDF --------------------------------------------------
    def import_pdf(self, pdf_bytes: bytes, default_year: int = 0) -> list[SC.Period]:
        """Lee un calendario escolar en PDF (texto nativo u OCR) y añade periodos de festivos/exámenes/no lectivos."""
        text = ""
        try:
            from academic_core.pdf.engine import NativePDFBackend

            text = "\n".join(NativePDFBackend().extract_pages(pdf_bytes))
        except Exception:  # noqa: BLE001
            text = ""
        if not text.strip():
            try:
                from academic_core.application import statement_ocr as O

                text = O.leer_enunciado_pdf(pdf_bytes).texto
            except Exception:  # noqa: BLE001
                text = ""
        if not text.strip():
            raise FormError("No se pudo extraer texto del PDF del calendario")
        return self.import_school_text(text, default_year=default_year)

    def import_school_text(self, text: str, default_year: int = 0) -> list[SC.Period]:
        """Extrae periodos lectivos/festivos/exámenes del texto de un calendario escolar y los guarda sin duplicar."""
        year_m = re.search(r"\b(20\d{2})\b", text)
        base_year = default_year or (int(year_m[1]) if year_m else date.today().year)
        existing = {(p.kind, p.first, p.last) for p in self.periods()}
        added: list[SC.Period] = []

        def _classify(line: str) -> str:
            low = line.lower()
            if "examen" in low or "exámen" in low or "evaluacion" in low or "evaluación" in low:
                return "examenes"
            if "festiv" in low or "fiesta" in low:
                return "festivo"
            return "no_lectivo"

        def _try_add(kind: str, title: str, first: date, last: date) -> None:
            if last < first or (kind, first, last) in existing:
                return
            self.add_period(kind, title[:80].strip() or kind, first, last)
            p = SC.Period(kind, title[:80].strip() or kind, first, last, 0)
            existing.add((kind, first, last))
            added.append(p)

        for raw_line in text.splitlines():
            line = " ".join(raw_line.split())
            if not line:
                continue
            low = line.lower()
            if not any(w in low for w in ("festiv", "no lectiv", "vacacion", "examen", "exámen", "fiesta", "puente")):
                continue
            kind = _classify(line)
            matched = False
            for m in _RANGE_NUM.finditer(line):
                try:
                    d1 = date(int(m[3]), int(m[2]), int(m[1]))
                    d2 = date(int(m[6]), int(m[5]), int(m[4]))
                    _try_add(kind, line, d1, d2)
                    matched = True
                except ValueError:
                    pass
            if matched:
                continue
            for m in _RANGE_ES.finditer(line):
                try:
                    m1, m2 = _MONTHS_ES[m[2].lower()], _MONTHS_ES[m[5].lower()]
                    y1 = int(m[3]) if m[3] else base_year
                    y2 = int(m[6]) if m[6] else (y1 + 1 if m2 < m1 else y1)
                    _try_add(kind, line, date(y1, m1, int(m[1])), date(y2, m2, int(m[4])))
                    matched = True
                except ValueError:
                    pass
            if matched:
                continue
            for m in _SINGLE_NUM.finditer(line):
                try:
                    d = date(int(m[3]), int(m[2]), int(m[1]))
                    _try_add(kind, line, d, d)
                    matched = True
                except ValueError:
                    pass
            if matched:
                continue
            for m in _SINGLE_ES.finditer(line):
                try:
                    d = date(int(m[3]) if m[3] else base_year, _MONTHS_ES[m[2].lower()], int(m[1]))
                    _try_add(kind, line, d, d)
                except ValueError:
                    pass
        return added

    # -- lectura -----------------------------------------------------------------------------
    def days(self, start: date, end: date) -> list[SC.DayInfo]:
        periods, types, regions = self.periods(), self.day_types(), self.regions()
        festive: dict[date, str] = {}
        for year in range(start.year, end.year + 1):
            festive.update(SC.holidays(year, regions))
        return [SC.day_info(start + timedelta(days=i), periods, types, festive)
                for i in range((end - start).days + 1)]

    def sessions(self, start: date, end: date, subject_ids: set[str] | None = None) -> list[Session]:
        """También las que no se dan, con su motivo; aplica anulaciones/movimientos puntuales; ordenadas por día y hora."""
        rows = [(r["stable_id"] or str(r["id"]), as_series(r)) for r in self.series.all()
                if subject_ids is None or r["subject_id"] in subject_ids]
        rows.sort(key=lambda x: (x[1].start, x[1].end, x[0]))
        if not rows:
            return []
        by_ref = dict(rows)
        overrides = self._overrides()
        out: list[Session] = []
        for info in self.days(start, end):
            for ref, s in rows:
                state = SC.session_state(s, info)
                if not state:
                    continue
                ov = overrides.get(f"{ref}|{info.day.isoformat()}")
                if ov and ov.get("action") in ("cancel", "move"):
                    state = "anulada"
                out.append(Session(ref, s, info.day, state))
        # Añadir clases movidas cuya nueva fecha cae dentro de [start, end]
        for key, ov in overrides.items():
            if ov.get("action") != "move":
                continue
            ref, _sep, _old = key.partition("|")
            base_s = by_ref.get(ref)
            if base_s is None:
                continue
            try:
                new_day = date.fromisoformat(str(ov.get("new_day", "")))
            except ValueError:
                continue
            if start <= new_day <= end:
                moved = replace(
                    base_s,
                    start=ov.get("start") or base_s.start,
                    end=ov.get("end") or base_s.end,
                    room=ov.get("room") or base_s.room,
                )
                out.append(Session(ref, moved, new_day, "si"))
        out.sort(key=lambda x: (x.day, x.series.start, x.series.end, x.ref))
        return out
