# SPDX-License-Identifier: MIT
"""El puente de Matemáticas: lo que se pide, su entrada, el resultado con sus pasos y el catálogo. Las cuentas son del motor (``application.math_solver``)."""

from __future__ import annotations

import json
import re
import math
from decimal import Decimal

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import math_catalog as K
from academic_core.application import math_detect as D
from academic_core.application import math_entry as E
from academic_core.application import math_solver as M
from academic_core.application.math_text import pretty
from academic_core.application.statement_where import elsewhere
from academic_core.errors import ValidationError

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved
from .qml_second_reading import EquationReader

#: A dónde se manda un resultado: operación, cómo se dice y la entrada.
SEND = (("derivar", "Derivar", lambda t, v: {"expr": t, "var": v}), ("primitiva", "Integrar", lambda t, v: {"expr": t, "var": v}), ("limite", "Límite en 0", lambda t, v: {"expr": t, "var": v, "punto": "0"}), ("simplificar", "Simplificar", lambda t, v: t), ("factorizar", "Factorizar", lambda t, v: {"expr": t, "var": v}),
        ("evaluar", "Evaluar en 1", lambda t, v: {"expr": t, "valores": {v: 1}}), ("taylor", "Taylor", lambda t, v: {"expr": t, "var": v, "centro": "0", "orden": 3}), ("estudio", "Estudiar", lambda t, v: {"expr": t, "var": v}), ("resolver", "Igualar a cero", lambda t, v: f"{t} = 0"))
#: Las claves que dicen qué cuenta de la operación es.
_KIND = ("calculo", "teorema", "metodo", "tipo", "dist", "objetivo")
_RECENT = 6
_LONG = 600                                             # letras del enunciado que se guardan
_START = "derivar"


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def window(curves) -> tuple[float, float]:
    """El tramo vertical que se enseña: con un polo, el de casi todos los puntos."""
    ys = sorted(y for _n, _x, c, _d in curves for y in c if math.isfinite(y))
    if not ys:
        return -1.0, 1.0
    q1, q3 = ys[len(ys) // 4], ys[3 * len(ys) // 4]
    room = 4 * (q3 - q1)
    lo, hi = (max(ys[0], q1 - room), min(ys[-1], q3 + room)) if room > 0 else (ys[0], ys[-1])
    return min(lo, 0.0) if lo > 0 and lo < 0.4 * hi else lo, max(hi, 0.0) if hi < 0 and hi > 0.4 * lo else hi


def pieces(xs, ys, cuts, lo: float, hi: float) -> list[list[tuple[float, float]]]:
    """La curva partida donde salta, donde no existe y donde se sale de la vista (hasta el borde)."""
    out, run = [], []

    def close() -> None:
        nonlocal run
        if run:
            out.append(run)
        run = []
    before = None
    for i, (x, y) in enumerate(zip(xs, ys, strict=False)):
        if i in cuts:
            close()
            before = None
        if not math.isfinite(y):
            close()
            before = None
            continue
        inside = lo <= y <= hi
        if before is not None and inside != (lo <= before[1] <= hi):
            edge = hi if max(y, before[1]) > hi else lo
            at = (before[0] + (x - before[0]) * (edge - before[1]) / (y - before[1]), edge)
            run.append(at)
            if not inside:
                close()
        if inside:
            run.append((x, y))
        before = (x, y)
    close()
    return out


class MathBridge(_Saved):
    changed = Signal()                                      # resultado, errores y sitio
    figured = Signal()                                      # la gráfica
    asked = Signal()                                        # la operación y sus campos
    wrote = Signal()                                        # lo que se está escribiendo
    guessed = Signal()                                      # lo que se ha detectado
    walked = Signal()                                       # el paso que se mira
    listed = Signal()                                       # el catálogo
    KEY = "learn/math"

    def __init__(self, nav, parent=None) -> None:
        self._op, self._model = _START, K.sample(_START)
        self._texts: dict[str, str] = {}
        self._raw, self._as_text = "", False
        self._entry: object = None                          # lo calculado
        self._found: M.Solved | None = None
        self._level, self._at, self._discover, self._whole = "paso", 0, False, False
        self._recent: list[dict] = []
        self._guess, self._guesses, self._typed = 0, [], ""
        self._other_lab: dict = {}                          # quién lo resuelve, si aquí no se entiende
        self._unread: tuple[str, ...] = ()                  # apartados del enunciado que no se entienden
        self._fill: list[int] = []
        self._shade: list[int] = []
        self._told: tuple[object, str, str] | None = None    # de qué enunciado viene lo que se calcula, y cómo se ha leído
        self._place, self._search = "desk", ""
        super().__init__(nav, parent)
        self._second = EquationReader(nav.core, self)
        self._second.proposed.connect(self._proposed)
        self._second.chosen.connect(self._chosen)

    # -- lo que se guarda
    def _load(self, d: dict) -> None:
        self._recent = [r for r in d.get("recent", []) if r["op"] in K.NAMES][:_RECENT]
        if d["op"] in K.NAMES and d["level"] in dict(M.LEVELS):
            self._op, self._model, self._texts, self._level = d["op"], d["model"], {str(k): str(v) for k, v in d["texts"].items()}, d["level"]

    def _save(self) -> None:
        self._keep({"op": self._op, "model": self._model, "texts": self._texts, "level": self._level, "recent": self._recent})

    # -- pedir
    def _wanted(self) -> object:
        return E.raw(self._raw) if self._as_text else E.build(self._model, self._texts, self._op)

    def _job(self) -> tuple:
        return (self._op, json.dumps(self._entry, ensure_ascii=False, sort_keys=True)), M.solve, self._op, self._entry

    def _put(self, found: M.Solved) -> None:
        self._found, self._at = found, 0
        text = self._line()
        new = {"op": self._op, "entry": self._entry, "text": text, "result": "; ".join((f"{r['label']}: " if r["label"] else "") + r["text"] for r in found.rows[:2])} | ({"q": told[0], "why": told[1]} if (told := self._story()) else {})
        self._recent = [new, *(r for r in self._recent if r["op"] != new["op"] or r["entry"] != new["entry"])][:_RECENT]
        self._save()
        self.walked.emit()

    @property
    def title(self) -> str:
        """Qué se ha pedido, en un renglón: para lo que se guarda fuera."""
        return pretty(f"{self._title(self._op, self._entry)}: {self._line()}")

    def _line(self) -> str:
        """La entrada en un renglón."""
        if isinstance(self._entry, str):
            return self._entry
        return ", ".join(f"{E.label(k, v, self._op)}: {E.write(v)}" for k, v in self._entry.items() if k not in ("calculo", "teorema") and not (k == "tipo" and "_" in str(v)))

    def _story(self) -> tuple[str, str] | None:
        """El enunciado y cómo se ha leído, mientras los datos sigan siendo los suyos."""
        return self._told[1:] if self._told and self._told[0] == self._entry else None

    def _set(self, op: str, entry: object, solve: bool = True, told: tuple[str, str] | None = None) -> None:
        self._told = None
        if told is None:                                    # otro problema: lo que dijera la IA era del anterior
            self._second.forget()
        self._op, self._model, self._texts, self._as_text, self._raw = op, entry, {}, False, ""
        self._found, self._message, self._place = None, "", "desk"
        self.asked.emit()
        self.wrote.emit()
        self.figured.emit()
        self.walked.emit()
        if solve:
            self.solve()
            self._told = (self._entry, *told) if told and not self._message else None

    @Slot()
    def start(self) -> None:
        K.operations()
        self._open = True
        if self._found is None:
            self.asked.emit()
            self.solve()

    @Slot()
    def solve(self) -> None:
        try:
            self._entry = self._wanted()
        except ValidationError as exc:
            self._message = self._said(exc)
            self.changed.emit()
            return
        self._message = ""
        if self.busy:
            self.cancel()
        self._again()
        self.wrote.emit()

    @staticmethod
    def _said(exc: Exception) -> str:
        text = str(exc).split(": ", 1)[-1]
        return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?")) else ".")

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self._found = None
            if isinstance(exc, ValidationError):
                self._message = self._said(exc)
            self.changed.emit()
            self.figured.emit()
            self.walked.emit()

    @Slot(str, str)
    def typed(self, key: str, text: str) -> None:
        if self._as_text:
            self._raw = text
        else:
            self._texts[key] = text
        self.wrote.emit()

    @Slot(bool)
    def asText(self, on: bool) -> None:  # noqa: N802
        """De campos a texto y al revés, con lo mismo escrito."""
        if on == self._as_text:
            return
        try:
            entry = self._wanted()
        except ValidationError as exc:
            self._message = self._said(exc)
            self.changed.emit()
            return
        if on:
            self._raw = entry if isinstance(entry, str) else json.dumps(entry, ensure_ascii=False, indent=1)
        else:
            self._model, self._texts = entry, {}
        self._as_text, self._message = on, ""
        self.asked.emit()
        self.wrote.emit()
        self.changed.emit()

    def take(self, op: str, entry: object) -> None:
        """Un problema que llega de otra pantalla."""
        self._set(op, entry)

    @Slot(str)
    def do(self, what: str) -> None:
        """Un enlace: la operación y su entrada, en JSON (un fallo del cuaderno); o ``say|enunciado``, desde el buscador."""
        if what.startswith("say|"):
            self.detect(what[4:])
            self.accept()
            return
        op, entry = json.loads(what)
        if op in K.NAMES:
            self.take(op, entry)

    @Slot(str)
    def choose(self, op: str) -> None:
        if op in K.NAMES:
            self._set(op, K.examples(op)[0][1])

    @Slot(int)
    def example(self, i: int) -> None:
        rows = K.examples(self._op)
        if 0 <= i < len(rows):
            self._set(self._op, rows[i][1])

    @Slot()
    def restore(self) -> None:
        self.example(max(0, self._variant()))

    @Slot(int)
    def again(self, i: int) -> None:
        if 0 <= i < len(self._recent):
            r = self._recent[i]
            self._second.forget()
            self._set(r["op"], r["entry"], told=(str(r["q"]), str(r.get("why", ""))) if r.get("q") else None)

    # -- detectar
    @Slot(str)
    def detect(self, text: str) -> None:
        self._typed, self._guess = text, 0
        self._guesses = D.detect(text)
        self._unread = D.unread(text, self._guesses)
        self._other_lab = elsewhere(text, "Matemáticas") if text.strip() and not self._guesses else {}
        self.guessed.emit()
        g = self._guesses[0] if self._guesses else None
        if g is None and not self._other_lab or len(self._guesses) == 1 and g.op == "resolver":
            self._second.ask(text, (g.op, g.entry) if g else None)
        else:                                               # no es de plantear una ecuación, o es de otro laboratorio
            self._second.forget()

    @Slot()
    def fromPhoto(self) -> None:  # noqa: N802
        from PySide6.QtWidgets import QFileDialog

        path, _f = QFileDialog.getOpenFileName(
            None,
            "Leer enunciado desde foto o PDF",
            "",
            "Imágenes y PDF (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.pdf);;Todos (*)",
        )
        if path:
            self.fromPhotoFile(path)

    @Slot(str)
    def fromPhotoFile(self, path: str) -> None:  # noqa: N802
        from pathlib import Path

        try:
            data = Path(path).read_bytes()
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            self._message = str(exc)
            self.changed.emit()
            return
        self._loadPhotoBytes(data, is_pdf=path.lower().endswith(".pdf"))

    @Slot()
    def fromClipboard(self) -> None:  # noqa: N802
        from .qml_clipboard import clipboard_image_png

        data = clipboard_image_png()
        if not data:
            self._message = "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S)."
            self.changed.emit()
            return
        self._loadPhotoBytes(data, is_pdf=False)

    def _loadPhotoBytes(self, data: bytes, *, is_pdf: bool) -> None:  # noqa: N802
        from academic_core.application import math_photo as MP
        from academic_core.application import statement_ocr as O

        try:
            res = O.leer_enunciado_pdf(data, dominio="matematicas") if is_pdf else O.leer_enunciado_imagen(data, dominio="matematicas")
            texto = " ".join(res.texto.split())
        except Exception:  # noqa: BLE001
            texto = ""
        if texto:
            guesses = D.detect(texto)
            if guesses:
                self.detect(texto)
                return
        if not is_pdf:
            try:
                fig = MP.leer_figura_matematica(data)
            except Exception as exc:  # noqa: BLE001
                if texto:
                    self.detect(texto)
                else:
                    self._message = str(exc)
                    self.changed.emit()
                return
            self._typed, self._guess = fig.why, 0
            self._guesses = [D.Guess(fig.op, fig.entry, fig.why)]
            self._unread, self._other_lab = (), {}
            self._second.forget()
            self.guessed.emit()
            return
        self.detect(texto)

    @Property(QObject, constant=True)
    def second(self) -> EquationReader:
        return self._second

    def _proposed(self, got) -> None:
        """La ecuación de la IA, para un enunciado que no se entendía: se enseña como las demás propuestas, sin resolverla sola."""
        self._typed, self._guess, self._unread = self._second.text, 0, ()
        self._guesses = [D.Guess("resolver", got.entry, f"Leído por la IA de este equipo: {got.why}")]
        self.guessed.emit()

    def _chosen(self, got) -> None:
        self._proposed(got)

    @Slot(int)
    def other(self, i: int) -> None:
        if 0 <= i < len(self._guesses):
            self._guess = i
            self.guessed.emit()

    @Slot()
    def accept(self) -> None:
        if self._guesses:
            g, said = self._guesses.pop(self._guess), re.sub(r"\s+", " ", self._typed).strip()
            if self._guesses and g.why.startswith("Apartado "):      # un enunciado con varias preguntas: queda el siguiente
                self._guess = min(self._guess, len(self._guesses) - 1)
            else:
                self._guesses, self._typed, self._guess = [], "", 0
            self.guessed.emit()
            words = len(re.findall(r"[^\W\d_]{3,}", said)) >= 4      # una fórmula suelta ya se ve en su campo
            self._set(g.op, g.entry, told=(said if len(said) <= _LONG else said[:_LONG].rsplit(" ", 1)[0] + "…", g.why) if words else None)

    @Slot()
    def forget(self) -> None:
        self._guesses, self._typed = [], ""
        self._second.forget()
        self.guessed.emit()

    @Property("QVariant", notify=guessed)
    def guess(self) -> dict:
        g = self._guesses[self._guess] if self._guesses else None
        return {"typed": self._typed, "found": bool(g), "missed": bool(self._typed.strip()) and not g, "elsewhere": self._other_lab if self._typed.strip() and not g else {}, "name": self._title(g.op, g.entry) if g else "", "why": g.why if g else "", "tex": E.statement(g.op, g.entry) if g else "", "text": pretty(E.write(g.entry) if isinstance(g.entry, str) else "") if g else "",
                "unread": ", ".join(f"{k})" for k in self._unread) if g else "", "parts": bool(g) and g.why.startswith("Apartado "), "others": [{"i": i, "text": o.why if o.why.startswith("Apartado ") else self._title(o.op, o.entry)} for i, o in enumerate(self._guesses) if i != self._guess], "examples": list(D.EXAMPLES)}

    @staticmethod
    def _title(op: str, entry: object) -> str:
        """El nombre de la operación y, si hace varias cuentas, cuál."""
        which = [str(entry[k]) for k in ("calculo", "teorema") if isinstance(entry, dict) and k in entry]
        name = next((n for n, e in K.examples(op) if isinstance(e, dict) and which and which == [str(e[k]) for k in ("calculo", "teorema") if k in e]), "") if which else ""
        return f"{K.name(op)}: {name[:1].lower() + name[1:]}" if name else K.name(op)

    # -- la entrada
    def _variant(self) -> int:
        """Qué ejemplo es, o cuál hace la misma cuenta. −1: ninguno."""
        rows = [e for _n, e in K.examples(self._op)]
        if self._model in rows and not self._texts:
            return rows.index(self._model)
        kind = [str(self._model[k]) for k in _KIND if k in self._model] if isinstance(self._model, dict) else []
        same = [i for i, e in enumerate(rows) if kind and isinstance(e, dict) and kind == [str(e[k]) for k in _KIND if k in e]]
        if len(same) > 1:                                       # la misma cuenta con otros datos: el tiempo o la cantidad final
            return max(same, key=lambda i: len(set(rows[i]) & set(self._model)) - len(set(rows[i]) - set(self._model)))
        return next((i for i, e in enumerate(rows) if kind and isinstance(e, dict) and kind == [str(e[k]) for k in _KIND if k in e]), next((i for i, e in enumerate(rows) if not kind and isinstance(e, dict) and isinstance(self._model, dict) and len(rows) > 1 and set(e) | {"var"} == set(self._model) | {"var"} and (str(e.get("punto")) == "oo") == (str(self._model.get("punto")).lstrip("+-") == "oo")), -1))

    @Property("QVariant", notify=asked)
    def ask(self) -> dict:
        i = K.block_of(self._op)
        rows = [e for _n, e in K.examples(self._op) if isinstance(e, dict) and e.get("calculo") == self._model.get("calculo")] if isinstance(self._model, dict) else []
        fixed = {k for k in _KIND if len(K.examples(self._op)) > 1 and not (k == "objetivo" and self._op == "programacion_lineal") and (k in ("calculo", "teorema") or len({str(e.get(k)) for e in rows}) > 1)}
        return {"op": self._op, "name": K.name(self._op), "block": K.BLOCKS[i][0], "asText": self._as_text, "raw": self._raw, "variant": self._variant(), "variants": [n for n, _e in K.examples(self._op)] if len(K.examples(self._op)) > 1 else [],
                "fields": [f for f in E.fields(self._model, self._texts, self._op) if f["key"] not in fixed]}

    @Property("QVariant", notify=wrote)
    def written(self) -> dict:
        try:
            entry = self._wanted()
        except ValidationError as exc:
            return {"tex": "", "stale": True, "bad": self._said(exc)}
        return {"tex": E.statement(self._op, entry), "stale": self._entry is not None and entry != self._entry, "bad": ""}

    # -- el resultado
    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        out = {"place": self._place, "ready": s is not None, "error": self._message, "working": self.busy}
        if s is not None:
            v = self._variable()
            out |= {"rows": [r | {"label": M.said(r["label"]), "show": pretty(M.said(r["text"]))} for r in s.rows], "approx": "" if any(r["text"] == s.approx for r in s.rows) else s.approx, "asked": pretty(told[0]) if (told := self._story()) else "", "read": pretty(told[1]) if told else "", "seal": s.seal, "hypotheses": [h | {"text": pretty(h["text"])} for h in s.hypotheses], "notes": [pretty(n) for n in s.notes], "conventions": s.conventions, "about": M.said(s.about),
                    "plot": bool(s.curves), "space": bool(s.space[0] or s.space[1]), "send": [{"id": op, "text": t.replace(" en ", f" en {v} = ") if " en " in t else t} for op, t, _f in SEND if op != self._op] if s.send else []}
        return out

    @Property("QVariant", notify=changed)
    def recent(self) -> list:
        return [{"i": i, "name": self._title(r["op"], r["entry"]), "text": pretty(r.get("q") or r["text"]), "result": pretty(r["result"])} for i, r in enumerate(self._recent)][1 if self._found else 0:]

    def _variable(self) -> str:
        send = self._found.send if self._found else ""
        return D._variable(send)

    @Slot(str)
    def send(self, op: str) -> None:
        make = next((f for o, _t, f in SEND if o == op), None)
        if make and self._found and self._found.send:
            self._set(op, make(self._found.send, self._variable()))

    @Slot(result=bool)
    def copy(self) -> bool:
        if self._found:
            QGuiApplication.clipboard().setText(self._found.copy)
        return self._found is not None

    @Slot(result=bool)
    def copySteps(self) -> bool:  # noqa: N802
        """El enunciado, los pasos del nivel y el resultado, para pegarlos en unos apuntes."""
        if not self._found:
            return False
        lines = [K.name(self._op), self._line(), ""]
        for i, s in enumerate(self._rows(), 1):
            lines += [f"{i}. {s['title']}", *([f"   {s['plain']}"] if s["plain"] else []), *([f"   {s['why']}"] if s["why"] else [])]
        QGuiApplication.clipboard().setText("\n".join([*lines, "", self._found.copy, f"{self._found.seal['name']}: {self._found.seal['how']}"]))
        return True

    # -- los pasos
    def _rows(self) -> list[dict]:
        return M.at_level(self._found.steps, self._level) if self._found and self._found.steps else []

    @Property("QVariant", notify=walked)
    def steps(self) -> dict:
        rows = [s | {"n": i + 1, "afterShow": pretty(s["after"]), "beforeShow": pretty(s["before"]), "titleShow": pretty(s["title"]), "whyShow": pretty(s["why"])} for i, s in enumerate(self._rows())]
        return {"rows": rows[: self._at + 1] if self._discover else rows, "at": self._at, "total": len(rows), "now": rows[self._at] if rows else None, "level": self._level, "levels": [{"id": i, "text": n} for i, n in M.LEVELS], "discover": self._discover, "whole": self._whole}

    @Slot(str)
    def pickLevel(self, level: str) -> None:  # noqa: N802
        if level in dict(M.LEVELS) and level != self._level:
            now = self._rows()[self._at] if self._rows() else None
            self._level = level
            rows = self._rows()
            self._at = rows.index(now) if now in rows else 0
            self._save()
            self.walked.emit()

    @Slot(int)
    def go(self, i: int) -> None:
        i = max(0, min(i, len(self._rows()) - 1))
        if i != self._at:
            self._at = i
            self.walked.emit()

    @Slot(bool)
    def discover(self, on: bool) -> None:
        self._discover = on
        if on:
            self._at, self._whole = 0, False
        self.walked.emit()

    @Slot(bool)
    def whole(self, on: bool) -> None:
        self._whole = on
        if on:
            self._discover = False
        self.walked.emit()

    # -- la gráfica
    @Property("QVariant", notify=figured)
    def plot(self):
        s = self._found
        if s is None or not s.curves:
            return None
        lo, hi = window(s.curves)
        xs = [x for _n, c, _y, _d in s.curves for x in c]
        low, high = limites_redondos([_dec(lo), _dec(hi)])
        left, right = min(xs), max(xs) if max(xs) > min(xs) else min(xs) + 1
        if self._op == "programacion_lineal":                 # los vértices caen en el borde: sin margen salen cortados
            gap, tall = 0.06 * (right - left), 0.06 * (hi - lo or 1)
            (left, right), (low, high) = map(float, limites_redondos([_dec(left - gap), _dec(right + gap)])), limites_redondos([_dec(lo - tall), _dec(hi + tall)])
        axes = Ejes(s.x or "x", s.y, x_min=_dec(left), x_max=_dec(right), y_min=low, y_max=high)
        out = []
        for i, (name, cx, cy, cuts) in enumerate(s.curves):
            for k, run in enumerate(pieces(cx, cy, set(cuts), float(low), float(high))):
                out.append(Curva(name if not k else "", tuple((_dec(a), _dec(b)) for a, b in run), estilo="continua" if len(run) > 1 else "puntos", color=f"series{i % 6}"))
        self._fill, self._shade = [], []
        for zx, zy in s.zones:
            self._shade.append(len(out))
            out.append(Curva("", tuple((_dec(a), _dec(min(max(b, float(low)), float(high)))) for a, b in zip(zx, zy, strict=True)), color="series0"))
        if s.area:
            zero = min(max(0.0, float(low)), float(high))
            for run in pieces(*s.curves[0][1:3], set(s.curves[0][3]), float(low), float(high)):
                self._fill.append(len(out))
                out.append(Curva("", tuple((_dec(a), _dec(b)) for a, b in [(run[0][0], zero), *run, (run[-1][0], zero)]), color="series0"))
        return axes, tuple(out), ()

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        plot, s = self.plot, self._found
        return ({"fill": self._fill} if self._fill else {}) | ({"shade": self._shade} if self._shade else {}) | ({"equal": True} if s.equal else {}) if plot else {}

    @Property("QVariant", notify=figured)
    def space(self):
        return self._found.space if self._found and any(self._found.space) else None

    # -- el catálogo
    @Slot(str)
    def show(self, place: str) -> None:
        self._place = place if place in ("desk", "all", "drill", "graph", "more") else "desk"
        self._search = ""
        self.listed.emit()
        self.changed.emit()

    @Slot(str)
    def search(self, text: str) -> None:
        self._search = text
        self.listed.emit()

    @Slot()
    def first(self) -> None:
        found = K.search(self._search)
        if self._search.strip() and found:
            self.choose(found[0][1])

    @Property("QVariant", notify=listed)
    def catalog(self) -> dict:
        found = K.search(self._search)
        groups = [{"name": name, "ops": [self._card(o) for i, o in found if i == b]} for b, (name, _ops) in enumerate(K.BLOCKS)]
        return {"search": self._search, "count": len(found), "total": len(K.shown()), "groups": [g for g in groups if g["ops"]]}

    @staticmethod
    def _card(op: str) -> dict:
        rows = K.examples(op)
        more = [n for n, _e in rows]
        return {"id": op, "name": K.name(op), "tex": E.statement(op, rows[0][1]), "more": ", ".join(more[:4]) + (f" y {len(more) - 4} más" if len(more) > 4 else "") if len(more) > 1 else ""}


__all__ = ["MathBridge", "pieces", "window"]
