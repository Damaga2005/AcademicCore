# SPDX-License-Identifier: MIT
"""Calendario académico guardado: periodos, días A/B, festivos y las clases de cada día.

Única lectura de «qué clases hay»: la usan el calendario, la ficha de la asignatura, la agenda,
los avisos de solape y la exportación .ics.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from academic_core.application.forms import FormError
from academic_core.domain import school_calendar as SC
from academic_core.domain.schedule import Series

SETTING_REGIONS = "calendar.regions"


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

    # -- lectura -----------------------------------------------------------------------------
    def days(self, start: date, end: date) -> list[SC.DayInfo]:
        periods, types, regions = self.periods(), self.day_types(), self.regions()
        festive: dict[date, str] = {}
        for year in range(start.year, end.year + 1):
            festive.update(SC.holidays(year, regions))
        return [SC.day_info(start + timedelta(days=i), periods, types, festive)
                for i in range((end - start).days + 1)]

    def sessions(self, start: date, end: date, subject_ids: set[str] | None = None) -> list[Session]:
        """También las que no se dan, con su motivo; ordenadas por día y hora."""
        rows = [(r["stable_id"] or str(r["id"]), as_series(r)) for r in self.series.all()
                if subject_ids is None or r["subject_id"] in subject_ids]
        rows.sort(key=lambda x: (x[1].start, x[1].end, x[0]))
        if not rows:
            return []
        return [Session(ref, s, info.day, state) for info in self.days(start, end) for ref, s in rows
                if (state := SC.session_state(s, info))]
