# SPDX-License-Identifier: MIT
"""«Guardar ▾» en el procesador, control y datos, varias máquinas, la segmentación, la caché y las interrupciones."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from test_qml_bench import own_state  # noqa: E402, F401 - fixture automática
from test_qml_sim import _wait  # noqa: E402
from test_qml_subjects import _box, _named, _overflowing, _page, core, screen  # noqa: E402, F401 - fixtures

from academic_core.ui import qml_films, step_film, step_tables, theme  # noqa: E402

#: pantalla, sección y puente
step_pages_real = __import__("academic_core.ui.step_pages", fromlist=["pages"]).pages
PLACES = [("logic/states/cpu", "logiccpu"), ("logic/states/asmd", "logicasmd"), ("logic/states/group", "logicgroup"), ("logic/states/pipe", "logicpipe"), ("logic/states/irq", "logicirq"),
          ("logic/cache/space", "logiccache"), ("logic/cache/swap", "logiccache"), ("logic/states/cache", "logiccache"), ("logic/states/registers", "logicregisters"),
          ("logic/memory/ram", "logicmemory"), ("logic/memory/queue", "logicmemory"), ("logic/cache/walk", "logicwalk")]


@pytest.fixture
def at(screen):  # noqa: F811
    def make(part, width=1440, mode="light"):
        widget, nav = screen("home", width, 900, mode=mode)
        nav.go(f"part:{part}")
        QTest.qWait(80)
        context = widget.rootContext().contextProperty
        if part == "logic/states/cache":
            context("logiccache").go("cache")
            QTest.qWait(40)
        _wait(context("logicregisters"))
        return widget, nav, context
    return make


def _reads(monkeypatch, film):
    """Los textos de cada paso, tal como se mandan pintar."""
    out, real = [], step_tables._cell
    monkeypatch.setattr(step_tables, "_cell", lambda p, room, text, *a, **k: (out[-1].append(text), real(p, room, text, *a, **k))[1])
    line = step_film.words
    monkeypatch.setattr(step_film, "words", lambda p, room, text, *a: (out[-1].append(text), line(p, room, text, *a))[1])
    for k in range(len(film.ms)):
        out.append([])
        film.frame(k)
    return out


def _raw(img) -> bytes:
    """Mantiene vivo el QImage durante constBits().tobytes() (PySide6 6.11 / Python 3.14)."""
    return img.constBits().tobytes()


@pytest.mark.parametrize("part,source", PLACES)
def test_each_step_says_what_the_screen_says(at, monkeypatch, part, source):
    _w, _nav, context = at(part)
    b, films = context(source), context("films")
    key = {"logicregisters": "title", "logicwalk": "result"}.get(source, "said")
    said = lambda: (getattr(b, b.ask["part"]) if source in ("logiccache", "logicmemory") else b.view)[key]  # noqa: E731
    if source != "logicpipe":
        b.look(1)
    before = said()
    film, many = films.film(source)
    assert said() == before and len(film.ms) == many > 1     # la pantalla sigue donde estaba
    texts = _reads(monkeypatch, film)
    if source != "logicpipe":
        for k in range(many):
            b.look(k)
            now = said()
            assert now[:1].upper() + now[1:] in texts[k], k
    assert len({_raw(film.frame(k)) for k in range(many)}) == many   # ningún paso igual a otro


def test_the_pipeline_shows_only_what_has_happened(at, monkeypatch):
    _w, _nav, context = at("logic/states/pipe")
    v = context("logicpipe").view
    film, many = context("films").film("logicpipe")
    assert many == v["cycles"]
    for k, texts in enumerate(_reads(monkeypatch, film)):
        there = sorted(s for r in v["rows"] for j, s in enumerate(r["cells"]) if r["from"] + j <= k + 1)
        assert sorted(t for t in texts if t in {"IF", "ID", "EX", "MEM", "WB", "·", "×", "…"}) == there


@pytest.mark.parametrize("kind", ["gif", "pdf", "png"])
def test_saved_to_disk(at, tmp_path, kind):
    _w, nav, context = at("logic/cache/swap")
    said = []
    nav.message.connect(said.append)
    many = context("films").film("logiccache")[1]
    context("films").saveTo("logiccache", str(tmp_path / f"x.{kind}"), kind)
    made = sorted(tmp_path.glob("x*"))
    assert len(made) == (many if kind == "png" else 1) and all(p.stat().st_size > 500 for p in made) and said and said[0].startswith("Guardad")
    if kind != "pdf":
        assert not QImage(str(made[0])).isNull()


def test_a_long_run_is_cut_and_said(at, tmp_path, monkeypatch):
    _w, nav, context = at("logic/states/cpu")
    said = []
    nav.message.connect(said.append)
    monkeypatch.setattr(qml_films, "MOST", 5)
    film, many = context("films").film("logiccpu")
    assert len(film.ms) == 5 < many
    context("films").saveTo("logiccpu", str(tmp_path / "x.gif"), "gif")
    assert said == [f"Guardado «x.gif», con los 5 primeros pasos de {many}"]


def test_a_broken_program_cannot_be_saved(at):
    _w, nav, context = at("logic/states/cpu")
    said = []
    nav.message.connect(said.append)
    context("logiccpu").write("ESTO NO ES NADA")
    assert context("films").film("logiccpu") is None
    context("films").export("logiccpu", "gif")
    assert said == ["Aún no hay ningún paso que guardar"]


def test_not_while_it_calculates(at):
    _w, _nav, context = at("logic/states/registers")
    b, films = context("logicregisters"), context("films")
    b.example(1)
    assert b.busy and films.film("logicregisters") is None
    _wait(b)
    assert films.film("logicregisters") is not None


def _raw(img) -> bytes:
    """Mantiene vivo el QImage durante constBits().tobytes() (PySide6 6.11 / Python 3.14)."""
    return img.constBits().tobytes()


@pytest.mark.parametrize("part,source", PLACES)
def test_the_buttons_fit(at, part, source):
    widget, _nav, _context = at(part, 390, "dark")
    button = _named(widget, f"film:{source}")
    button = button[0] if isinstance(button, list) else button
    x, _y, wide, _h = _box(button)
    assert button.isVisible() and x >= 0 and x + wide <= 390
    assert [o for o in _overflowing(_page(widget)) if "film" in str(o)] == []


def _clocks(screen, source, width=1440, mode="light"):  # noqa: F811
    widget, nav = screen("home", width, 900, mode=mode)
    context = widget.rootContext().contextProperty
    context("logic").go("async")
    context("logicripple").show(source == "logicripple")
    nav.go("engineering/digital-logic")
    b = context(source)
    b.start()
    _wait(b)
    QTest.qWait(80)
    return widget, b, context("films")


def test_a_ripple_counter_count_by_count(screen, monkeypatch):  # noqa: F811
    _widget, b, films = _clocks(screen, "logicripple")
    b.look(2)
    film, many = films.film("logicripple")
    assert b.view["step"] == 2 and many == len(b.view["steps"]) == len(film.ms)
    b.look(2)                                               # quita la cuenta de cerca
    for k, texts in enumerate(_reads(monkeypatch, film)):
        b.look(k)
        assert b.view["near"] in texts and b.view["steps"][k][3] in texts
    b.write("nada")
    _wait(b)
    assert films.film("logicripple") is None


def test_the_walk_of_an_asynchronous_circuit(screen, monkeypatch):  # noqa: F811
    _widget, b, films = _clocks(screen, "logicasync")
    if b.ask["way"] != "circuit":
        b.way("circuit")
        _wait(b)
    assert films.film("logicasync") is None                 # sin moverse no hay pasos
    for i in (0, 0, len(b.walk["inputs"]) - 1):
        b.flip(i)
        if b.walk["choices"]:
            b.win(0)
    film, many = films.film("logicasync")
    path = b._walk.path
    assert many == len(film.ms) == len(path) > 3
    ex = b._walk.ex
    for (y, c), texts in zip(path, _reads(monkeypatch, film), strict=True):
        assert ("Se queda quieto." in texts) == (ex.siguiente(y, c) == y)
        assert all(name in texts for name in (*ex.entradas, *ex.variables))


@pytest.mark.parametrize("source", ["logicripple", "logicasync"])
def test_the_buttons_of_the_clocks_fit(screen, source):  # noqa: F811
    widget, b, _films = _clocks(screen, source, 390, "dark")
    if source == "logicasync":
        b.flip(0)
        QTest.qWait(60)
    button = _named(widget, f"film:{source}")
    x, _y, wide, _h = _box(button)
    assert button.isVisible() and x >= 0 and x + wide <= 390


def test_the_window_follows_the_step():
    w = step_tables.window
    assert [w(k, 20, 5) for k in (0, 4, 5, 19)] == [0, 0, 1, 15] and w(3, 4, 5) == 0
    for k in range(20):
        assert w(k, 20, 5) <= k < w(k, 20, 5) + 5
    assert theme.LIGHT.card                                 # siempre en claro: no depende del tema puesto


@pytest.fixture
def maths(screen):  # noqa: F811
    widget, nav = screen("home", 1440, 900)
    nav.go("learn/math")
    QTest.qWait(50)
    context = widget.rootContext().contextProperty
    b = context("maths")
    b.start()
    b.take("resolver", "x^3-6*x^2+11*x-6=0")
    _wait(b)
    QTest.qWait(50)
    return widget, b, context("films")


def test_the_steps_of_a_calculation_are_the_ones_on_the_screen(maths, monkeypatch, tmp_path):
    from academic_core.ui import step_pages
    widget, b, films = maths
    assert _named(widget, "film:maths")
    b.go(2)
    kept = []
    monkeypatch.setattr(step_pages, "pages", lambda pages, *a: (kept.append(pages), step_pages_real(pages, *a))[1])
    film, many = films.film("maths")
    rows = b.steps["rows"]
    assert many == len(rows) == len(film.ms) > 5 and b.steps["at"] == 2
    for s, page in zip(rows, kept[0], strict=True):
        assert [p.tex for p in page if isinstance(p, step_pages.Math)] == ([s["tex"]] if s["tex"] or s["afterShow"] else [])
        assert s["titleShow"] in [p.text for p in page if isinstance(p, step_pages.Words)]
    assert len({_raw(film.frame(k)) for k in range(many)}) == many
    for kind in ("gif", "pdf"):
        films.saveTo("maths", str(tmp_path / f"p.{kind}"), kind)
        assert (tmp_path / f"p.{kind}").stat().st_size > 2000


def test_what_is_still_to_discover_is_not_saved(maths):
    _widget, b, films = maths
    b.discover(True)
    b.go(1)
    film, many = films.film("maths")
    assert len(film.ms) == 2 < many


def test_a_formula_that_cannot_be_drawn_goes_as_words():
    from academic_core.ui import step_pages as P
    film = P.pages([[P.Math(r"\nada{", "x = 1")], [P.Math("+".join(f"x_{{{i}}}^{{2}}" for i in range(200)), "larga")], [P.Words("palabra " * 300)]], "", 100)
    assert film.width == P.WIDE and film.height > 200 and len({_raw(film.frame(k)) for k in range(3)}) == 3
