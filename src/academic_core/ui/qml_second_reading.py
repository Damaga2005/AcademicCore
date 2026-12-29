# SPDX-License-Identifier: MIT
"""La segunda lectura del enunciado, con la IA de este equipo (``application.statement_ai``): propone lo que la primera no entiende y, en Física y en Matemáticas, compara lo que sí.

Tarda (decenas de segundos sin tarjeta gráfica), así que va por su cuenta: la primera respuesta no la espera nunca.
"""

from __future__ import annotations

import json

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import physics_detect as D
from academic_core.application import statement_ai as A
from academic_core.application import statement_ai_equations as Q
from academic_core.application import statement_ai_labs as L
from academic_core.application import statement_ai_tools as X
from academic_core.application.app_settings import AppSettings

from .qml_bridge import Bridge


_FAILED = "La IA de este equipo no ha contestado. Puede que no quede memoria libre para el modelo."


class LocalReading(Bridge):
    """Lo común: pedir la lectura, atender solo al último enunciado y callar si no hay modelo o está apagado en Ajustes. Cada una declara su ``changed``: una propiedad no avisa con la señal de su clase base."""

    def __init__(self, core, parent=None) -> None:
        super().__init__(parent)
        self._reader = getattr(core, "statement_reader", None)
        self._store = AppSettings(core.personal) if self._reader is not None else None
        self._state, self._text, self._found = "", "", None
        self._asked: tuple | None = None
        self._next: tuple | None = None                     # lo que se ha escrito mientras tanto

    def ask(self, text: str, first=None) -> None:
        """``first``: lo que ya se ha leído, para compararlo; ``None`` si no se ha entendido."""
        self._found, self._text = None, text
        if self._reader is None or not self._store.get("ai_read") or not self._worth(text):
            self._next = self._asked = None
            self._say("")
            return
        self._say("comparing" if first else "reading")
        if self.busy:                                       # una petición a medias no se puede cortar: al acabar va la última
            self._next = (text, first)
        else:
            self._go(text, first)

    def _worth(self, text: str) -> bool:
        """Sin cantidades no hay nada que leer."""
        return bool(D.amounts(text))

    def forget(self) -> None:
        self._next = self._asked = self._found = None
        self._text = ""
        self._say("")

    def _go(self, text: str, first) -> None:
        self._asked = (text, first)
        self.run_long(self._put, self._work, text, first)

    def _work(self, text: str, first) -> tuple | None:
        return (self._look(text, first),) if self._reader.ready() else None

    def _look(self, text: str, first):
        """En otro hilo: lo que lee el modelo."""
        raise NotImplementedError

    def _put(self, got: tuple | None) -> None:
        if self._following() or self._asked is None:        # ya no se mira ese enunciado
            return
        if got is None:                                     # no hay modelo
            self._say("")
            return
        self._found = got[0]
        self._seen(self._asked[1])

    def _seen(self, first) -> None:
        raise NotImplementedError

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._following() and self._asked is not None:
            self._say("failed")

    def _following(self) -> bool:
        if self._next is None:
            return False
        (text, first), self._next = self._next, None
        self._go(text, first)
        return True

    def _say(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    @property
    def text(self) -> str:
        return self._text


class SecondReading(LocalReading):
    """La de Física."""
    changed = Signal()
    proposed = Signal(object)                               # una lectura para un enunciado que nadie entendía
    chosen = Signal(object)                                 # se quiere ver la suya en vez de la primera

    def _look(self, text: str, first: D.Reading | None) -> A.Second:
        if first is not None:
            return A.second(self._reader.choose, text, first)
        got = A.agreed(self._reader.choose, text)
        value = A.result(got) if got else None
        return A.Second("read", got, value[2]) if value else A.Second("none")

    def _seen(self, first: D.Reading | None) -> None:
        got = self._found
        self._say(got.state if got.state != "none" else "unchecked" if first else "unread")
        if got.state == "read":
            self.proposed.emit(got.reading)

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        s, f = self._state, self._found
        value = f.value if f else ""
        topic, asked = A.said(f.reading) if f and f.reading else ("", "")
        text = {"failed": _FAILED, "reading": "No lo reconocen las reglas de la app. Lo está leyendo la IA de este equipo…",
                "comparing": "La IA de este equipo lo está leyendo por su cuenta, para comparar…",
                "same": f"✓ La IA lo ha leído por su cuenta y llega a lo mismo: {value}.",
                "other": f"La IA entiende otra cosa. Para ella es «{topic}», y le sale {asked} = {value}. Compara las dos lecturas con el enunciado antes de fiarte.",
                "read": "Lo ha leído la IA, no las reglas de la app, y se puede equivocar. La cuenta es del motor: comprueba que el tema y los datos son los del enunciado.",
                "unchecked": "La IA no lo lee con seguridad, así que esta respuesta no está comprobada por otro camino.",
                "unread": "La IA tampoco lo lee con seguridad."}.get(s, "")
        return {"state": s, "text": text, "waiting": s in ("reading", "comparing"), "warn": s in ("other", "read"), "other": s == "other"}

    @Slot()
    def show(self) -> None:
        """Ver su lectura en vez de la primera."""
        if self._found is not None and self._state == "other":
            self.chosen.emit(self._found.reading)


class ToolReader(LocalReading):
    """La de las calculadoras de electrónica: solo para lo que no se ha entendido."""
    changed = Signal()
    opened = Signal(str)                                    # el enlace a la calculadora, ya rellena

    def _look(self, text: str, first) -> X.ToolReading | None:
        return X.agreed(self._reader.choose, text)

    def _seen(self, first) -> None:
        self._say("read" if self._found else "unread")

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        s, f = self._state, self._found
        text = {"failed": _FAILED, "reading": "No lo reconocen las reglas de la app. Lo está leyendo la IA de este equipo…", "unread": "La IA tampoco lo lee con seguridad.",
                "read": f"La IA cree que es «{f.title}» y que se pide {f.name} = {f.value}. Se puede equivocar: comprueba la calculadora y los datos." if f else ""}.get(s, "")
        return {"state": s, "text": text, "waiting": s == "reading", "warn": s == "read", "taken": [f"{box} ← {said}" for box, said in f.taken] if f else []}

    @Slot()
    def open(self) -> None:
        if self._found is not None:
            self.opened.emit("tell:tool|" + json.dumps([f"calculator:{self._found.tool}", self._found.tool, json.dumps(self._found.texts, ensure_ascii=False)], ensure_ascii=False))


class EquationReader(LocalReading):
    """La de Matemáticas: los problemas que se resuelven planteando una ecuación."""
    changed = Signal()
    proposed = Signal(object)                               # una ecuación para un enunciado que nadie entendía
    chosen = Signal(object)

    def _worth(self, text: str) -> bool:
        return Q.worth(text)

    def _look(self, text: str, first: tuple[str, object] | None) -> tuple[str, Q.Equation | None]:
        if first is not None:
            return Q.second(self._reader.choose, text, *first)
        got = Q.agreed(self._reader.choose, text)
        return ("read", got) if got else ("none", None)

    def _seen(self, first) -> None:
        state, got = self._found
        self._say(state if got else "unchecked" if first else "unread")
        if state == "read":
            self.proposed.emit(got)

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        s, got = self._state, self._found[1] if self._found else None
        value = str(got.value) if got else ""
        text = {"failed": _FAILED, "reading": "No lo reconocen las reglas de la app. La IA de este equipo está intentando plantear la ecuación…",
                "comparing": "La IA de este equipo lo está planteando por su cuenta, para comparar…",
                "same": f"✓ La IA ha planteado la ecuación por su cuenta y llega a lo mismo: {value}.",
                "other": f"La IA lo plantea de otra manera y le sale {value}: {got.why}. Compara las dos con el enunciado antes de fiarte." if got else "",
                "read": "La ecuación la ha planteado la IA, no las reglas de la app, y se puede equivocar. Resolverla es cosa del motor: comprueba que dice lo mismo que el enunciado.",
                "unchecked": "La IA no lo plantea con seguridad, así que esta respuesta no está comprobada por otro camino.",
                "unread": "La IA tampoco lo plantea con seguridad."}.get(s, "")
        return {"state": s, "text": text, "waiting": s in ("reading", "comparing"), "warn": s in ("other", "read"), "other": s == "other"}

    @Slot()
    def show(self) -> None:
        if self._found is not None and self._state == "other":
            self.chosen.emit(self._found[1])


class LabReader(LocalReading):
    """Segunda lectura local con IA para Lógica digital (``digital``) o Señales y Sistemas (``signals``)."""
    changed = Signal()
    opened = Signal(str)

    def __init__(self, core, domain: str, parent=None) -> None:
        super().__init__(core, parent)
        self._domain = domain

    def _worth(self, text: str) -> bool:
        return len(text.strip()) >= 4

    def _look(self, text: str, first) -> L.LabReading | None:
        return L.agreed(self._reader.choose, text, self._domain)

    def _seen(self, first) -> None:
        self._say("read" if self._found else "unread")

    @Property("QVariantMap", notify=changed)
    def view(self) -> dict:
        s, f = self._state, self._found
        text = {
            "failed": _FAILED,
            "reading": "No lo reconocen las reglas de la app. Lo está leyendo la IA de este equipo…",
            "unread": "La IA tampoco lo lee con seguridad.",
            "read": f"La IA cree que es «{f.title}» ({f.where}). Se puede equivocar: comprueba los datos." if f else "",
        }.get(s, "")
        return {"state": s, "text": text, "waiting": s == "reading", "warn": s == "read", "other": s == "read", "canonical": f.canonical if f else ""}

    @Slot()
    def open(self) -> None:
        if self._found is not None:
            self.opened.emit(self._found.route)

    @Slot()
    def show(self) -> None:
        self.open()


class DigitalReader(LabReader):
    """Segunda lectura local con IA para Lógica digital."""
    changed = Signal()
    opened = Signal(str)

    def __init__(self, core, parent=None) -> None:
        super().__init__(core, "digital", parent)


class SignalsReader(LabReader):
    """Segunda lectura local con IA para Señales y Sistemas."""
    changed = Signal()
    opened = Signal(str)

    def __init__(self, core, parent=None) -> None:
        super().__init__(core, "signals", parent)


__all__ = ["DigitalReader", "EquationReader", "LabReader", "SecondReading", "SignalsReader", "ToolReader"]
