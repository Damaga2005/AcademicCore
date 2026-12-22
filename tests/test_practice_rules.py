# SPDX-License-Identifier: MIT
"""UI-6: reglas de Practicar, sin base de datos."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from academic_core.domain import practice as P

DAY = datetime(2026, 12, 6, 10, tzinfo=timezone.utc)
TODAY = DAY.astimezone().date()


def at(days, kind, ok=False, value="", minute=0):
    return P.Entry(DAY + timedelta(days=days, minutes=minute), kind, ok, value)


@pytest.mark.parametrize(("history", "result", "tries"), [
    ((), P.NEW, 0),
    ((at(0, "try", True),), P.OK, 1),
    ((at(0, "try"),), P.FAILED, 1),
    ((at(0, "try"), at(1, "try", True)), P.OK, 2),
    ((at(1, "try", True), at(0, "try")), P.OK, 2),                         # se ordena por fecha
    ((at(0, "seen"), at(0, "try", True, minute=5)), P.NEW, 1),             # copiar no cuenta
    ((at(0, "seen"), at(0, "try", minute=5)), P.FAILED, 1),                # fallar sí
    ((at(0, "seen"), at(1, "try", True)), P.OK, 1),                        # otro día sí
    ((at(0, "try"), at(0, "seen", minute=1), at(0, "try", True, minute=2)), P.FAILED, 2),
])
def test_standing(history, result, tries):
    s = P.standing(history)
    assert (s.result, s.tries) == (result, tries)


@pytest.mark.parametrize(("how", "days"), P.GAPS.items())
def test_when_it_comes_back(how, days):
    s = P.standing((at(0, "try", True), at(0, "rate", value=how, minute=1)))
    assert s.due == TODAY + timedelta(days=days)
    assert s.state(s.due - timedelta(days=1)) == P.OK and s.state(s.due) == P.REVIEW
    assert P.standing((at(0, "try", True), at(0, "rate", value=how, minute=1), at(days, "try", True))).due is None


def test_marking_for_review():
    on, off = at(1, "review", value="1"), at(2, "review", value="0")
    assert P.standing((at(0, "try", True), on)).state(TODAY) == P.REVIEW
    assert P.standing((at(0, "try", True), on, off)).state(TODAY) == P.OK
    assert P.standing((on, at(3, "try", True))).state(TODAY) == P.OK  # hacerlo lo quita
    assert P.standing((on,)).state(TODAY) == P.REVIEW


def test_evidence():
    none = P.evidence((), ())
    assert (none.count, none.mean, none.ready) == (0, 0.5, False)
    # a mano: 2 bien, 1 mal y un simulacro al 75 % → Beta(4,5; 2,5)
    e = P.evidence((P.OK, P.OK, P.FAILED, P.NEW), (0.75,))
    assert (e.exercises, e.mocks, e.count, e.good, e.bad) == (3, 1, 4, 3.5, 1.5)
    assert e.mean == pytest.approx(4.5 / 7)
    half = 1.645 * (4.5 * 2.5 / (49 * 8)) ** 0.5  # desviación de una Beta: √(ab / ((a+b)²(a+b+1)))
    assert e.spread == pytest.approx((4.5 / 7 - half, min(1, 4.5 / 7 + half)))
    more = P.evidence((P.OK,) * 40 + (P.FAILED,) * 20, ())
    assert more.spread[1] - more.spread[0] < e.spread[1] - e.spread[0]  # más pruebas, franja más estrecha
    assert not P.evidence((P.OK,) * 3, ()).ready and P.evidence((P.OK,) * 4, ()).ready
    assert all(0 <= x <= 1 for n in range(30) for x in P.evidence((P.OK,) * n, (1.0,)).spread)


@pytest.mark.parametrize(("good", "bad", "rating", "text"), [
    (0, 0, 2, ""), (3, 0, 2, "poca evidencia"), (2, 2, 2, "dices que lo llevas, pero fallas"), (8, 0, 0, "vas mejor de lo que crees"),
    (8, 0, 2, "bien"), (1, 4, 0, "flojo"), (3, 2, 1, ""), (1, 4, -1, "flojo")])
def test_flag(good, bad, rating, text):
    assert P.flag(P.evidence((P.OK,) * good + (P.FAILED,) * bad, ()), rating)[0] == text


def test_choose_takes_turns():
    assert P.choose((["a1", "a2", "a3"], ["b1"], []), 4) == ["a1", "b1", "a2", "a3"]
    assert P.choose((["a1"], ["b1"]), 5) == ["a1", "b1"]
    assert P.choose((["a1", "a2"], ["b1", "b2"], ["c1"]), 2) == ["a1", "b1"]
    assert P.choose((), 3) == []


@pytest.mark.parametrize("count", range(1, 12))
def test_points_add_up_to_ten(count):
    points = P.split_points(count)
    assert len(points) == count and sum(points) == 10 and max(points) - min(points) <= Decimal("0.01")


def test_fit():
    def task(key, minutes, *order):
        return P.Task(key, "", key, "", "", minutes, order)
    tasks = [task("repaso", 5, 2, 0), task("largo", 100, 0, 3), task("pronto", 40, 0, 1), task("fallo", 15, 1, 0)]
    inside, rest = P.fit(tasks, 60)
    assert [t.key for t in inside] == ["pronto", "fallo", "repaso"] and [t.key for t in rest] == ["largo"]
    assert P.fit(tasks, 0)[0] == [] and P.fit((), 60) == ([], [])


def test_day_uses_local_time():
    assert isinstance(P.Entry(DAY, "try").day, date)
