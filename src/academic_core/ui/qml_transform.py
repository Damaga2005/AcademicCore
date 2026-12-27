# SPDX-License-Identifier: MIT
"""UI-12: puente de «Transformar» (``qml/Turn*.qml``): el circuito de Resolver, redibujado cambio a cambio.

Los cambios, las preguntas y los números son de ``circuit_transform``, que llama al motor. Aquí se guarda por
qué paso se va, lo que se ha contestado y lo que se ha elegido. Se calcula en otro hilo."""

from __future__ import annotations

import json

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_sketch as K
from academic_core.application import circuit_transform as T
from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_scene import G as STEP
from academic_core.application.circuit_scene import scene, svg, svg_sheet

from .save_file import save
from . import state_store, theme
from .qml_sim import _shape
from .qml_subjects import DataBridge

KEY = "circuits/transform"
_NESTED = ("initial", "states")                              # campos con un valor por pieza


def _work(text: str, mode: str, asked: dict) -> tuple[list[dict], T.Story]:
    try:
        r = G.rig(text)
    except (ValueError, ArithmeticError) as exc:
        return [], T.Story(mode, error=str(exc))
    there = T.modes(r)
    if not there:
        return [], T.Story(mode, error="Este circuito no tiene nada que transformar")
    if mode not in [m["id"] for m in there]:
        mode = T.first_mode(r)
    return there, T.transform(text, mode, asked.get(mode, {}))


class TransformBridge(DataBridge):
    changed = Signal()

    def __init__(self, nav, bench, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav, self.bench = nav, bench
        self._mode, self._asked, self._for, self._quiz = "", {}, None, True
        self._modes: list[dict] = []
        self._story, self._known = T.Story(""), {}
        self._open = self._stale = False
        self._at, self._told = 0, {}
        self._message, self._wanted = "", False              # si el modo lo ha pedido alguien, se le dice cuando no vale
        self._last: tuple = ()
        self._begin()
        bench.changed.connect(self._follow)

    # -- estado ---------------------------------------------------------------------------------
    def _begin(self) -> None:
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            if isinstance(d["asked"], dict) and all(isinstance(v, dict) for v in d["asked"].values()):
                self._mode, self._asked, self._for, self._quiz = str(d["mode"]), d["asked"], d["for"], bool(d["quiz"])
        except (ValueError, KeyError, TypeError):
            pass

    def _keep(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"mode": self._mode, "asked": self._asked, "for": self._for, "quiz": self._quiz},
                                                              ensure_ascii=False))

    def refresh(self) -> None:
        self.changed.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot()
    def leave(self) -> None:
        self._open = False

    def _follow(self) -> None:
        if not self._open:
            return
        if self._key()[0] != (self._last or ("",))[0]:
            self._again()
        else:
            self.changed.emit()                              # puede haber cambiado el nombre o el símbolo de la resistencia

    def _key(self) -> tuple:
        return self.bench.text, self._mode, json.dumps(self._asked.get(self._mode, {}), sort_keys=True)

    def _again(self) -> None:
        shape = _shape(self.bench.text)
        if shape != self._for:                                # otro circuito: ni los puertos ni las condiciones valen
            self._for, self._asked, self._known = shape, {}, {}
            self._at, self._told = 0, {}
        self._keep()
        self._last = key = self._key()
        if key in self._known:
            self._stale = False
            self._put(self._known[key])
            return
        self._stale = not self.run(lambda found: self._store(key, found), _work, self.bench.text, self._mode, dict(self._asked))
        self.changed.emit()

    def _store(self, key: tuple, found: tuple) -> None:
        self._known = {**dict(list(self._known.items())[-11:]), key: found}
        if self._stale or key != self._last:
            self._again()
        else:
            self._put(found)

    def _put(self, found: tuple) -> None:
        self._modes, story = found
        if self._mode != story.mode:                          # el modo guardado no vale para este circuito
            if self._wanted and story.mode in T.MODES:
                self._message = f"Este circuito no se puede ver en «{T.MODES[self._mode][0]}». Se enseña «{T.MODES[story.mode][0]}»."
            self._mode = story.mode
            self._last = self._key()
            self._keep()
        self._wanted = False
        self._story = story
        self._at = min(self._at, max(0, len(story.steps) - 1))
        self.changed.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._stale:
            self._again()
        else:
            self._story = T.Story(self._mode, error=f"{self.errorMessage} {self.errorAction}".strip())
            self.changed.emit()

    # -- lo que se elige --------------------------------------------------------------------------
    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802 — nombres vistos desde QML
        if mode in T.MODES and mode != self._mode:
            self._mode, self._message, self._at, self._told = mode, "", 0, {}
            self._wanted = True
            self._again()

    @Slot(str)
    def example(self, key: str) -> None:
        self._message = ""
        self.bench.example(key)

    @Slot(str, str)
    def set(self, key: str, value: str) -> None:
        """Un dato del análisis. Vacío: el que propone el programa. ``initial:C1`` es el de una pieza."""
        mine = self._asked.setdefault(self._mode, {})
        group, _sep, ref = key.partition(":")
        value = value.strip()
        if group in _NESTED:
            there = dict(mine.get(group, {}))
            there.pop(ref, None)
            mine[group] = there | ({ref: value} if value else {})
        else:
            mine.pop(key, None)
            if value:
                mine[key] = value
        self._again()

    @Slot(str)
    def toggleOpen(self, ref: str) -> None:  # noqa: N802
        """Un condensador pequeño: a media banda queda abierto."""
        mine = self._asked.setdefault(self._mode, {})
        there = list(mine.get("open", []))
        mine["open"] = [r for r in there if r != ref] if ref in there else [*there, ref]
        self._again()

    @Slot()
    def usual(self) -> None:
        self._asked.pop(self._mode, None)
        self._again()

    @Slot(bool)
    def setQuiz(self, on: bool) -> None:  # noqa: N802
        self._quiz = on
        self._keep()
        self.changed.emit()

    # -- ir por los pasos ---------------------------------------------------------------------------
    def _hidden(self, k: int) -> bool:
        return self._quiz and 0 <= k < len(self._story.steps) and bool(self._story.steps[k].ask) and k not in self._told

    @Slot(int)
    def go(self, by: int) -> None:
        self.jump(self._at + by)

    @Slot(int)
    def jump(self, to: int) -> None:
        self._at = max(0, min(len(self._story.steps) - 1, to))
        self._message = ""
        self.changed.emit()

    @Slot()
    def play(self) -> None:
        """Un paso de la reproducción: enseña sin preguntar."""
        if self._hidden(self._at):
            self._told[self._at] = -1
        if self._hidden(self._at + 1):
            self._told[self._at + 1] = -1
        self.go(1)

    @Slot(int)
    def reply(self, choice: int) -> None:
        """La respuesta a «Antes de verlo»; −1, enseñar sin contestar."""
        if self._hidden(self._at):
            self._told[self._at] = choice
            self.changed.emit()

    @Slot()
    def restart(self) -> None:
        self._told, self._at = {}, 0
        self.changed.emit()

    # -- lo que se ve ---------------------------------------------------------------------------
    def _ready(self) -> bool:
        return bool(self._mode) and self._story.mode == self._mode

    @Property("QVariantList", constant=True)
    def examples(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in X.TITLES.items()]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        b, s, ready = self.bench, self._story, self._ready()
        example = b._example if b._example and b.text == X.example(b._example)[0] else ""
        asked = {k: self._told[k] for k in self._told if k < len(s.steps) and s.steps[k].ask and self._told[k] >= 0}
        good = sum(1 for k, v in asked.items() if v == s.steps[k].ask["right"])
        return {"ready": ready, "example": example, "name": X.TITLES.get(example, "") or b._saved[1] or "Circuito propio", "modes": self._modes, "mode": self._mode,
                "about": T.MODES[self._mode][1] if self._mode in T.MODES else "", "error": s.error, "message": self._message, "at": self._at,
                "last": max(0, len(s.steps) - 1), "choices": s.choices, "asked": s.asked, "touched": any(self._asked.get(self._mode, {}).values()), "quiz": self._quiz,
                "questions": sum(1 for x in s.steps if x.ask), "answered": len(asked), "good": good, "notes": s.notes, "checked": s.checked,
                "canOpen": bool(s.lines), "twoPort": [{"id": k, "text": v[0]} for k, v in T.TWO_PORT.items()]}

    @Property("QVariantList", notify=changed)
    def steps(self) -> list[dict]:
        """La lista de la derecha. Lo que aún no se ha contestado no se destripa."""
        out = []
        for k, x in enumerate(self._story.steps):
            hidden = self._hidden(k)
            out.append({"title": f"{x.ref}: ¿qué le pasa?" if hidden else x.title, "rule": "" if hidden else x.rule, "hidden": hidden, "here": k == self._at})
        return out

    @Property("QVariant", notify=changed)
    def step(self) -> dict:
        if not self._story.steps:
            return {"title": "", "why": "", "was": "", "becomes": "", "ref": "", "rule": "", "hidden": False, "ask": "", "options": [], "answer": -1, "right": -1, "last": True}
        x, hidden = self._story.steps[self._at], self._hidden(self._at)
        ask = x.ask or {"text": "", "options": [], "right": -1}
        return {"title": f"{x.ref}: ¿qué le pasa?" if hidden else x.title, "why": "" if hidden else x.why, "was": x.was, "becomes": "" if hidden else x.becomes, "ref": x.ref,
                "rule": "" if hidden else x.rule, "hidden": hidden, "ask": ask["text"], "options": ask["options"], "right": -1 if hidden else ask["right"],
                "answer": self._told.get(self._at, -1), "last": self._at == len(self._story.steps) - 1}

    @Property("QVariant", notify=changed)
    def result(self) -> dict:
        """Lo que sale al final. Hasta el último paso no se enseña."""
        done = self._ready() and self._story.steps and self._at == len(self._story.steps) - 1 and not self._story.error
        empty = {"kpi": [], "tables": [], "phasors": [], "formulas": [], "title": "", "square": False}
        return empty | (self._story.result if done else {})

    def _picture(self, k: int, hidden: bool = False) -> dict:
        s = self._story
        x = s.steps[k] if s.steps else T.Step("")
        subs = s.steps[k - 1].subs if hidden and k else x.subs
        return scene(self.bench.sketch or K.Sketch(), x.ref, values=x.volts, style=self.bench._style, subs=subs) | {"step": STEP, "drawn": self.bench.sketch is not None}

    @Property("QVariant", notify=changed)
    def drawing(self) -> dict:
        return self._picture(self._at, self._hidden(self._at))

    def _left(self) -> dict | None:
        """El circuito que queda, dibujado de nuevo (o con impedancias / s en fasores y Laplace)."""
        s = self._story
        if not s.lines:
            if s.mode in ("fasores", "laplace_simbolico") and s.steps and self.bench.sketch is not None and not s.error:
                last = s.steps[-1]
                return scene(self.bench.sketch, values=last.volts, style=self.bench._style, subs=last.subs) | {"step": STEP, "drawn": True}
            return None
        try:
            sketch = draw(s.lines, s.extra)
        except ValueError:
            return None
        return None if sketch is None else scene(sketch, values=s.steps[-1].volts, style=self.bench._style, names=s.labels) | {"step": STEP, "drawn": True}

    @Property("QVariant", notify=changed)
    def after(self):
        """Solo al llegar al final: antes adelantaría las respuestas."""
        done = self._ready() and self._story.steps and self._at == len(self._story.steps) - 1
        return self._left() if done else None

    @Property(str, notify=changed)
    def netlist(self) -> str:
        return self._story.text

    # -- llevárselo ---------------------------------------------------------------------------------
    @Slot()
    def open(self) -> None:
        """El circuito que queda, en Resolver. Allí se puede deshacer."""
        if self._story.lines:
            self.bench.setText(self._story.text)
            self.nav.go("engineering/circuits")

    def content(self, kind: str) -> str:
        colors = {k: getattr(theme.LIGHT, k) for k in ("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control", "success_bg", "success_ink")}
        if kind == "step":
            return svg(self._picture(self._at, self._hidden(self._at)), colors)
        rows = [(f"{k}. {x.title}" if k else x.title, x.why, self._picture(k)) for k, x in enumerate(self._story.steps)]
        left = self._left()
        return svg_sheet(rows + ([("El circuito que queda", "", left)] if left else []), colors)

    @Slot(str)
    def export(self, kind: str) -> None:
        if not self._story.steps or self.bench.sketch is None:
            return
        path, _filter = QFileDialog.getSaveFileName(None, "Guardar el dibujo", "transformar.svg" if kind == "all" else f"transformar-paso-{self._at}.svg", "SVG (*.svg)")
        if path:
            try:
                save(path, self.content(kind))
                self._message = "Guardado"
            except OSError as exc:
                self._message = f"No se ha podido guardar: {exc.strerror or exc}"
            self.changed.emit()
