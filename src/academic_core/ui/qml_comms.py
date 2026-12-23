# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Comunicaciones» (``comms``). Cuatro herramientas con el mismo aspecto; las cuentas son de sus estudios en ``application``."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import analog_modulation_study as analog
from academic_core.application import digital_link_study as digital
from academic_core.application import line_code_study as codes
from academic_core.application import noise_cascade_study as noise
from academic_core.application.comms_report import Study
from academic_core.domain.signals.line_codes import CODES

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

#: id, nombre, módulo y para qué sirve.
MODES = (("digital", "Digital", digital, "Banda, errores, constelación y ojo de una modulación digital, frente a las demás."), ("analog", "AM y FM", analog, "Rayas, potencias, banda y calidad con ruido, con un tono de mensaje."),
         ("codes", "Códigos de línea", codes, "De los bits a los niveles, con su espectro y su reloj."), ("noise", "Ruido por etapas", noise, "Figura de ruido de un receptor y la señal más pequeña que recibe bien."))
_BY = {m[0]: m for m in MODES}
_PICK = {("digital", "mod"): tuple(k[:2] for k in digital.KINDS), ("analog", "kind"): analog.KINDS, ("codes", "code"): CODES}
#: Por modo: campo, nombre y lo que se ve cuando está vacío.
_FORM = {"digital": (("rb", "Rb (bit/s)", ""), ("alpha", "Caída α", "la que llena la banda"), ("ebn0", "Eb/N0 (dB)", "la necesaria"), ("target", "BER que quieres", "0,00001"), ("band", "Banda disponible (Hz)", "3000, o 1000; 4000")),
         "analog": (("ac", "Ac (V)", ""), ("fc", "fc (Hz)", ""), ("fm", "fm (Hz)", ""), ("depth", "", ""), ("load", "R (Ω)", ""), ("gamma", "S/(N0·fm) (dB)", "sin ruido")),
         "codes": (("bits", "Bits", "1011 0010"), ("rb", "Rb (bit/s)", ""), ("a", "Amplitud A (V)", "")),
         "noise": (("stages", "Etapas: nombre, ganancia y figura de ruido en dB, separadas por ;", "LNA 20 1; Cable −6"), ("ta", "Temperatura de antena (K)", "290"), ("band", "Banda (Hz)", ""), ("snr", "S/N que hace falta (dB)", "opcional"), ("signal", "Señal que llega (dBm)", "opcional"))}
_WIDE = {"bits", "stages"}
_UNIT = {"fm": " (Hz)", "pm": " (rad)"}
#: Por ``role``: color, trazo y marca.
_ROLES = {"wave": ("series0", "continua", ""), "trace": ("series0", "continua", ""), "envelope": ("series1", "discontinua", ""), "stems": ("series0", "puntos", "stem"), "noise": ("series3", "continua", ""), "cloud": ("series0", "puntos", ""), "points": ("series3", "puntos", "cross"),
          "other0": ("series1", "discontinua", ""), "other1": ("series2", "discontinua", ""), "other2": ("series4", "discontinua", ""), "other3": ("series5", "discontinua", "")}


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class CommsBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/comms"

    def __init__(self, nav, parent=None) -> None:
        self._mode, self._shown = "digital", 0
        self._texts = {m[0]: dict(zip(m[2].FIELDS, m[2].EXAMPLES[0][2:], strict=True)) for m in MODES}
        self._found = Study()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {m[0]: {k: str(d["texts"][m[0]][k]) for k in m[2].FIELDS} for m in MODES}
        if d["mode"] in _BY and all(texts[m][f] in dict(rows) for (m, f), rows in _PICK.items()):
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        t = tuple(self._texts[self._mode].values())
        return (self._mode, *t), _BY[self._mode][2].study, *t

    def _put(self, found: Study) -> None:
        self._found = found
        self._shown = min(self._shown, max(0, len(found.figures) - 1))

    def _go(self) -> None:
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str)
    def choose(self, mode: str) -> None:
        if mode in _BY and mode != self._mode:
            self._mode, self._shown, self._found = mode, 0, Study()
            self._go()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        text, now = text.strip(), self._texts[self._mode]
        rows = _PICK.get((self._mode, name))
        if name not in now or text == now[name] or rows and text not in dict(rows):
            return
        if (self._mode, name) == ("analog", "kind") and (text in _UNIT or now[name] in _UNIT) and text != now[name]:
            now["depth"] = {"fm": now["fm"], "pm": "1"}.get(text, "0,5")        # un índice de AM no vale como desviación en hercios
        now[name] = text
        self._go()

    @Slot(int)
    def pickRow(self, i: int) -> None:  # noqa: N802
        """Una fila de la tabla que compara: la elige."""
        field = next((f for m, f in _PICK if m == self._mode), "")
        if field and 0 <= i < len(self._found.picks):
            self.put(field, self._found.picks[i])

    @Slot(str)
    def example(self, name: str) -> None:
        module = _BY[self._mode][2]
        e = next((e for e in module.EXAMPLES if e[0] == name), None)
        if e is not None:
            self._texts[self._mode] = dict(zip(module.FIELDS, e[2:], strict=True))
            self._go()

    @Slot(str)
    def show(self, i: str) -> None:
        if i.isdecimal() and int(i) < len(self._found.figures):
            self._shown = int(i)
            self.changed.emit()
            self.figured.emit()

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t, mode = self._found, self._texts[self._mode], self._mode
        examples = _BY[mode][2].EXAMPLES
        pick = next((name for m, name in _PICK if m == mode), "")
        fields = [{"key": k, "label": label or analog.DEPTH[t["kind"]] + _UNIT.get(t["kind"], ""), "hint": hint, "value": t[k], "wide": k in _WIDE} for k, label, hint in _FORM[mode]]
        now = f.figures[self._shown] if f.figures else None
        return {"mode": mode, "modes": [{"id": m[0], "text": m[1]} for m in MODES], "about": _BY[mode][3], "pick": pick, "picked": t.get(pick, ""), "picks": [{"id": i, "text": n} for i, n in _PICK.get((mode, pick), ())], "fields": fields,
                "error": self._message or f.error, "ready": bool(f.figures), "kpi": f.kpi, "tableTitle": f.table_title, "heads": f.heads, "table": f.table, "now": f.now, "choosable": bool(f.picks), "steps": f.steps, "notes": f.notes, "checks": f.checks,
                "passed": len([c for c in f.checks if c["ok"]]), "views": [{"id": str(i), "text": g.title} for i, g in enumerate(f.figures)], "shown": str(self._shown), "note": now.note if now else "", "square": bool(now and now.square),
                "example": next((e[0] for e in examples if tuple(t.values()) == tuple(e[2:])), ""), "examples": [{"id": e[0], "text": e[1]} for e in examples]}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        if not self._found.figures:
            return {}
        g = self._found.figures[self._shown]
        return {"marks": {i: _ROLES[c.role][2] for i, c in enumerate(g.lines) if _ROLES[c.role][2]}}

    @Property("QVariant", notify=figured)
    def plot(self):
        if not self._found.figures:
            return None
        g = self._found.figures[self._shown]
        xs = g.span or (min(min(c.x) for c in g.lines), max(max(c.x) for c in g.lines))
        lo, hi = map(_dec, g.limits) if g.limits else limites_redondos([_dec(f(f(c.y) for c in g.lines)) for f in (min, max)])
        ejes = Ejes(g.x, g.y, unidad_x=g.unit, y_log=g.log, x_min=_dec(xs[0]), x_max=_dec(xs[1]), y_min=lo, y_max=hi)
        return ejes, tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in g.lines), ()


__all__ = ["CommsBridge"]
