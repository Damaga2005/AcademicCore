# SPDX-License-Identifier: MIT
"""El puente de los ejercicios de Matemáticas, de Física y de Señales: el que toca, las pistas, la corrección, la solución y cómo va cada tema."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import math_drill, physics_drill, signals_drill
from academic_core.application.math_entry import tex
from academic_core.application.math_text import pretty
from academic_core.errors import ValidationError

from .qml_devices import _Saved

_KEPT = 40                                                  # ejercicios fallados que se recuerdan


def _cap(text: str) -> str:
    """Con mayúscula si empieza por una palabra, no por una letra suelta."""
    return text[:1].upper() + text[1:] if len(text) > 1 and text[:3].isalpha() else text


class DrillBridge(_Saved):
    """``X`` es quien pone y corrige: ``math_drill``, ``physics_drill`` o ``signals_drill``, con las mismas funciones."""

    X = math_drill
    FIRST = "media"
    OPEN = "Abrir en la calculadora"
    changed = Signal()
    figured = Signal()                                      # la usa ``_Saved``
    wrote = Signal()                                        # la vista previa de lo que se escribe
    moved = Signal()                                        # otro ejercicio: vaciar el campo

    def __init__(self, nav, lab, parent=None) -> None:
        self._lab = lab
        self._topic, self._level = self.X.TOPICS[0][0], self.FIRST
        self._seeds: dict[str, int] = {}
        self._tally: dict[str, list[int]] = {}              # tema: [resueltos, intentados]
        self._missed: list[list] = []                       # [tema, dificultad, semilla]
        self._found: math_drill.Drill | physics_drill.Drill | None = None
        self._again_at: int | None = None                   # semilla de uno que se repite
        self._clear()
        super().__init__(nav, parent)

    def _clear(self) -> None:
        self._typed, self._hints, self._mark = "", 0, None
        self._counted = self._shown = self._solved = False
        self._answer: list[dict] = []
        self._steps: list[dict] = []

    # -- lo que se guarda
    def _load(self, d: dict) -> None:
        topics, levels = dict(self.X.TOPICS), dict(self.X.LEVELS)
        seeds = {str(k): int(v) for k, v in d["seeds"].items() if int(v) > 0}
        tally = {t: [int(a), int(b)] for t, (a, b) in d["tally"].items() if t in topics and 0 <= int(a) <= int(b)}
        missed = [[t, n, int(s)] for t, n, s in d["missed"] if t in topics and n in levels and int(s) > 0][-_KEPT:]
        if d["topic"] in topics and d["level"] in levels:
            self._topic, self._level, self._seeds, self._tally, self._missed = d["topic"], d["level"], seeds, tally, missed

    def _save(self) -> None:
        self._keep({"topic": self._topic, "level": self._level, "seeds": self._seeds, "tally": self._tally, "missed": self._missed})

    # -- el ejercicio
    def _seed(self) -> int:
        return self._again_at or self._seeds.get(f"{self._topic}|{self._level}", 1)

    def _job(self) -> tuple:
        args = (self._topic, self._level, self._seed())
        return args, self.X.make, *args

    def _put(self, found) -> None:
        self._found = found

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            if isinstance(exc, ValidationError):
                text = str(exc).split(": ", 1)[-1]
                self._message = text[:1].upper() + text[1:] + "."
            self.changed.emit()

    def _open_one(self) -> None:
        self._clear()
        self._found, self._message = None, ""
        self._save()
        self.moved.emit()
        self.wrote.emit()
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._again()

    @Slot(str)
    def pickTopic(self, topic: str) -> None:  # noqa: N802
        if topic in dict(self.X.TOPICS) and topic != self._topic:
            self._topic, self._again_at = topic, None
            self._open_one()

    @Slot(str)
    def pickLevel(self, level: str) -> None:  # noqa: N802
        if level in dict(self.X.LEVELS) and level != self._level:
            self._level, self._again_at = level, None
            self._open_one()

    @Slot()
    def next(self) -> None:
        if self._again_at is None:
            self._seeds[f"{self._topic}|{self._level}"] = self._seed() + 1
        self._again_at = None
        self._open_one()

    @Slot()
    def retry(self) -> None:
        """El que hace más que se falló, sin contar el que está puesto."""
        now = [self._topic, self._level, self._seed()]
        rest = [m for m in self._missed if m != now]
        if rest:
            self._topic, self._level, self._again_at = rest[0]
            self._missed = [m for m in self._missed if m != rest[0]] + [rest[0]]
            self._open_one()

    # -- contestar
    @Slot(str)
    def typed(self, text: str) -> None:
        self._typed = text
        self.wrote.emit()
        if self._mark is not None or self._message:
            self._mark, self._message = None, ""
            self.changed.emit()

    @Property("QVariant", notify=wrote)
    def preview(self) -> dict:
        """Lo escrito como se entiende, para ver si es lo que se quería poner."""
        text = self._typed.strip()
        out = {"tex": "", "read": "", "text": self._typed}
        try:
            return out | (self._understood(text) if text and self._found is not None else {})
        except ValidationError:
            return out

    @Slot()
    def check(self) -> None:
        if self._found is None or self.busy:
            return
        self._message = ""
        self.run(self._marked, self.X.check, self._found, self._typed)
        self.changed.emit()

    def _count(self, right: bool) -> None:
        """Cada ejercicio cuenta una vez como intentado, y como resuelto si sale sin ver la solución."""
        row = self._tally.setdefault(self._topic, [0, 0])
        me = [self._topic, self._level, self._seed()]
        if not self._counted:
            row[1] += 1
            self._counted = True
        if right and not self._shown:
            row[0] += 1
        self._missed = [m for m in self._missed if m != me] + ([] if right and not self._shown else [me])
        self._missed = self._missed[-_KEPT:]
        self._save()

    def _noted(self, mark) -> bool:
        """Acertar con pistas o después de ver la solución no cuenta como sabido, igual que en los demás ejercicios."""
        return self.core is not None and not (mark.right and (self._hints or self._shown))

    def _marked(self, mark) -> None:
        self._mark = mark
        if self._noted(mark):
            self._note(self._found, self._typed, mark.right, "" if mark.right else mark.text)
        if not self._solved:
            self._count(mark.right)
            self._solved = mark.right
        self.changed.emit()

    @Slot()
    def hint(self) -> None:
        if self._found and self._hints < len(self._found.hints):
            self._hints += 1
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        if self._found is None or self.busy or self._shown:
            return
        self.run(self._revealed, lambda d: (self.X.answer(d), self.X.steps(d)), self._found)
        self.changed.emit()

    def _revealed(self, found: tuple) -> None:
        self._answer, self._steps = found
        self._shown = True
        if not self._solved:
            self._count(False)
        self.changed.emit()

    @Slot()
    def open(self) -> None:
        """El mismo problema en la calculadora, con su gráfica y todos sus resultados."""
        if self._found and self._found.op:
            self._take(self._found)

    def _record_mastery(self, subject_key: str, subject_title: str, qtype: str, engine: str, said: tuple) -> None:
        """Registra el resultado verificado e idempotente (por semilla) en Dominio (F10 Mastery)."""
        try:
            import hashlib
            from decimal import Decimal

            from academic_core.application.correction import AttemptEvidence, ItemEvidence
            from academic_core.application.practice import STUDENT_ID
            from academic_core.domain.planning import StudyConcept

            drill, typed, right, _why = said
            topic_ids = [t for t, _n in self.X.TOPICS]
            idx = (topic_ids.index(self._topic) + 1) if self._topic in topic_ids else 1
            slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in str(self._topic).lower()) or "general"
            subject_id = f"subject:{subject_key}"
            concept_ref = f"concept:{subject_key}:c:{idx:05d}"
            if not any(c.stable_id == concept_ref for c in self.core.personal.concepts(subject_id)):
                topic_label = dict(self.X.TOPICS).get(self._topic, str(self._topic))
                self.core.personal.add_concept(StudyConcept(
                    stable_id=concept_ref,
                    subject_id=subject_id,
                    name=f"{subject_title} · {topic_label}",
                    state="dominado" if right else "flojo",
                ))
            qid = f"{subject_key}:{slug}:{self._level}:{self._seed()}"
            digest = hashlib.sha256(f"{qid}|{getattr(drill, 'ask', '')}".encode("utf-8")).hexdigest()[:16]
            item = ItemEvidence(
                question_id=qid,
                qtype=qtype,
                content_version=1,
                question_digest=digest,
                topic_ref=f"topic:{subject_key}:{slug}",
                given_raw=str(typed),
                given_normalized=str(typed).strip(),
                is_correct=bool(right),
                ratio=Decimal(1) if right else Decimal(0),
                score=Decimal(1) if right else Decimal(0),
                reason="correct" if right else "wrong",
                engine=engine,
                concepts=(concept_ref,),
                verified=True,
            )
            ev = AttemptEvidence(
                session_id=f"{qtype.replace('_', '-')}:{slug}:{self._level}:{self._seed()}",
                assessment_id=f"{qtype.replace('_', '-')}:{slug}",
                student_id=STUDENT_ID,
                attempt_number=1,
                outcome="passed" if right else "failed",
                total_score=Decimal(1) if right else Decimal(0),
                max_possible=Decimal(1),
                percentage=Decimal(100) if right else Decimal(0),
                passed=bool(right),
                items=(item,),
            )
            self.core.mastery.apply_evidence(ev)
        except Exception:  # noqa: BLE001 — nunca bloquear la corrección en pantalla
            pass

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        d = self._found
        done, tried = self._tally.get(self._topic, (0, 0))
        out = {"topic": self._topic, "level": self._level, "openText": self.OPEN, "levels": [{"id": i, "text": n} for i, n in self.X.LEVELS], "topics": [{"id": t, "text": n, "note": "{} de {}".format(*self._tally[t]) if t in self._tally else ""} for t, n in self.X.TOPICS],
               "ready": d is not None, "working": self.busy, "error": self._message, "again": self._again_at is not None, "missed": len([m for m in self._missed if m != [self._topic, self._level, self._seed()]]), "score": f"{done} de {tried} resueltos en este tema" if tried else ""}
        if d is not None:
            out |= {"ask": pretty(d.ask), "tex": d.tex, "write": d.write, "subject": d.subject, "seed": d.seed, "hints": [_cap(pretty(h)) for h in d.hints[: self._hints]], "left": len(d.hints) - self._hints, "right": bool(self._mark and self._mark.right),
                    "mark": {"title": self._mark.title, "text": pretty(self._mark.text) + (" Queda apuntado en el cuaderno de errores." if self.core is not None and not self._mark.right else "")} if self._mark else None, "shown": self._shown, "answer": [r | {"show": pretty(r["text"])} for r in self._answer], "canOpen": bool(d.op),
                    "steps": [{"title": pretty(s["title"]), "lines": s["lines"] if "lines" in s else [{"tex": s["tex"], "show": pretty(s["after"])}], "why": pretty(s["why"])} for s in self._steps]}
        return out


class MathDrillBridge(DrillBridge):
    KEY = "learn/math/drill"

    def _understood(self, text: str) -> dict:
        made = self._found.made
        if made.tipo not in ("expresion", "numero") or made.propiedad == "complejo":
            return {}
        return {"tex": tex(self.X.read(made, text).removesuffix("+ C").removesuffix("+C").strip())}

    def _note(self, *said) -> None:
        self.core.error_notebook.note_math(*said)
        # Conectar mathlab_bridge.py cuando el ejercicio proviene del generador simbólico de MathLab
        drill = said[0] if said else None
        if getattr(drill, "made", None) is not None:
            try:
                from academic_core.application import mathlab_bridge as MB

                MB.ejercicio_a_question(drill.made, numero=max(1, int(self._seed())))
            except Exception:  # noqa: BLE001
                pass
        self._record_mastery("mathlab", "Matemáticas", "math_drill", "math_drill/1", said)

    def _take(self, drill) -> None:
        self._lab.take(drill.op, drill.entry)


class PhysicsDrillBridge(DrillBridge):
    X = physics_drill
    FIRST = "facil"
    KEY = "learn/physics/drill"

    def _understood(self, text: str) -> dict:
        return {"read": f"= {physics_drill.shown(self._found, text)}"}

    def _note(self, *said) -> None:
        self.core.error_notebook.note_physics(*said)
        self._record_mastery("physics", "Física", "physics_drill", "physics_drill/1", said)

    def _take(self, drill) -> None:
        self._lab.take(drill.op, drill.case, drill.entry)


class SignalsDrillBridge(DrillBridge):
    """Lo que se pueda ver entero se abre en «Convolución y correlación» o en «Sistemas discretos», que son ``lab``."""

    X = signals_drill
    FIRST = "facil"
    OPEN = "Ver sus gráficas"
    KEY = "engineering/signals/drill"

    def _understood(self, text: str) -> dict:
        return {"read": f"= {signals_drill.shown(self._found, text)}"}

    def _note(self, *said) -> None:
        self.core.error_notebook.note_signals(*said)
        self._record_mastery("signals", "Señales y Sistemas", "signals_drill", "signals_drill/1", said)

    def _take(self, drill) -> None:
        conv, system = self._lab
        screen, what = drill.entry
        if screen == "system":
            system.put("system", what)
            self.nav.go("engineering/signals")
        else:
            conv.setKind("n")
            conv.setMode(screen)
            conv.put("first", what["first"])
            conv.put("second", what["second"])
            self.nav.go("engineering/convolution")


__all__ = ["DrillBridge", "MathDrillBridge", "PhysicsDrillBridge", "SignalsDrillBridge"]
