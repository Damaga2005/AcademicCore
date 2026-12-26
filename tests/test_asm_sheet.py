# SPDX-License-Identifier: MIT
"""La carta ASM fuera de la pantalla: hojas para un documento y un estado por paso."""

from __future__ import annotations

import random

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QImage  # noqa: E402
from test_qml_notes import _nothing_odd, _shell, _wait  # noqa: E402

from academic_core.application import logic_asm as ASM  # noqa: E402
from academic_core.ui import asm_sheet as S  # noqa: E402


def test_every_state_is_on_one_sheet_and_none_overlap(qapp):
    r = random.Random(5)
    for _ in range(40):
        plots = [p for _i in range(r.randint(1, 6)) for p in ASM.picture(ASM.drill(r))]
        wide, tall = r.choice([(640, 760), (300, 200), (1200, 400)])
        pages = S.sheets(plots, wide, tall)
        assert [i.plot["name"] for _w, _h, page in pages for _x, _y, i in page] == [p["name"] for p in plots]
        for w, h, page in pages:
            assert w >= wide and h == max(y + i.height() for _x, y, i in page)
            assert h <= tall or len({y for _x, y, _i in page}) == 1             # solo se pasa si una fila sola ya es más alta
            for k, (x, y, a) in enumerate(page):
                assert x >= 0 and x + a.width() <= w
                for u, v, c in page[:k]:
                    assert x >= u + c.width() or u >= x + a.width() or y >= v + c.height() or v >= y + a.height()


def test_the_step_shows_the_state_and_its_path(qapp):
    m = ASM.read(ASM.EXAMPLES[0][1])
    plots = ASM.picture(m)
    seen = [{"at": e, "comb": k} for e in m.estados for k in range(2 ** len(m.entradas))]
    w, h, scale, paint = S.step(plots, seen.__getitem__)
    assert w * scale <= 920 and h == max(S._item(p).height() for p in plots)
    from academic_core.ui.item_picture import painted
    assert len({painted(w, h, lambda p, k=k: paint(p, k)) for k in range(len(seen))}) > len(m.estados)


def test_the_note_carries_the_chart(qapp):
    _widget, sources, [states, asmd] = _shell("logicstates", "logicasmd")
    states.start()
    _wait(states)
    for i in range(len(states.ask["chartTries"])):
        states.chartExample(i)
        _wait(states)
        states.face("asm")
        note = sources["logicstates"](states, [])
        titles = [p.title for p in note.pictures]
        assert titles[0].startswith("Carta ASM") and "Diagrama de estados" not in titles
        text = dict(note.listings)["La carta ASM, escrita"]
        assert ASM.written(ASM.read(text)) == text                             # lo escrito se vuelve a leer igual
        assert all(QImage.fromData(p.png).width() >= 1600 for p in note.pictures)
        _nothing_odd(note)
        states.face("diagram")
        plain = sources["logicstates"](states, [])
        assert plain.pictures[0].title == "Diagrama de estados" and "La carta ASM, escrita" not in dict(plain.listings)
    note = sources["logicasmd"](asmd, [])                                      # en «Control y datos» va siempre, se mire lo que se mire
    assert asmd.charts == [] and any(p.title.startswith("Carta ASM") for p in note.pictures)
