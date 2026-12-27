# SPDX-License-Identifier: MIT
"""UI-10: el puente de «Señales y Fourier» (``fou``). Los números son de ``application.fourier_study``."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import fourier_study as S

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

#: Por ``role``: color, trazo y, si son puntos, la marca.
_ROLES = {"x": ("series0", "continua", ""), "partial": ("series1", "continua", ""), "delta": ("series3", "puntos", "stem"), "stem": ("series0", "puntos", "stem"), "envelope": ("border_control", "continua", ""),
          "level": ("series0", "continua", ""), "dots": ("series0", "puntos", "circle"), "corr": ("series2", "continua", ""), "y": ("series1", "continua", "")}
_LEFT = {"x": "x(t)", "size": "", "db": "dB", "phase": "Fase (°)", "density": "", "corr": "r_x(τ)", "y": ""}
#: cuántos armónicos se pueden sumar en la gráfica
STEPS = (1, 3, 5, 10, 20, 50)


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class FourierBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "signals/fourier"

    def __init__(self, nav, parent=None) -> None:
        _id, _name, text, period, unit = S.EXAMPLES[0]
        self._texts = {"signal": text, "period": period, "unit": unit, "terms": "10", "filter": "none", "low": "", "high": ""}
        self._view = "size"
        self._found = S.Study()
        self._synth_text = "0: 0,5; 1: 0,6366∠-90°; 3: 0,2122∠-90°; 5: 0,1273∠-90°"
        self._synth = S.synthesize_series(self._synth_text, period, unit)
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        t = {k: str(d[k]) for k in self._texts}
        if t["unit"] in S.UNITS and t["filter"] in dict(S.FILTERS) and t["terms"] in map(str, STEPS):
            self._texts = t

    def _job(self) -> tuple:
        t = dict(self._texts)
        return tuple(t.values()), S.study, t["signal"], t["period"], t["unit"], int(t["terms"]), t["filter"], t["low"], t["high"]

    def _put(self, found: S.Study) -> None:
        self._found = found

    def _set(self, **new: str) -> None:
        self._texts |= new
        self._keep(self._texts)
        self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if name in ("signal", "period", "low", "high") and text.strip() != self._texts[name]:
            self._set(**{name: text.strip()})

    @Slot(str)
    def example(self, name: str) -> None:
        for key, _title, text, period, unit in S.EXAMPLES:
            if key == name:
                self._set(signal=text, period=period, unit=unit, filter="none")

    @Slot(str)
    def setUnit(self, unit: str) -> None:  # noqa: N802
        if unit in S.UNITS and unit != self._texts["unit"]:
            self._set(unit=unit)

    @Slot(str)
    def setTerms(self, terms: str) -> None:  # noqa: N802
        if terms in map(str, STEPS):
            self._set(terms=terms)

    @Slot(str)
    def setFilter(self, kind: str) -> None:  # noqa: N802
        if kind in dict(S.FILTERS):
            self._set(filter=kind)

    @Slot(str)
    def showView(self, name: str) -> None:  # noqa: N802
        if name in dict(S.VIEWS):
            self._view = name
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def copyCode(self) -> None:  # noqa: N802
        if self._found.code:
            QGuiApplication.clipboard().setText(self._found.code)

    @Slot(str)
    def synthesize(self, text: str) -> None:
        self._synth_text = text.strip()
        self._synth = S.synthesize_series(self._synth_text, self._texts["period"] or "1", self._texts["unit"])
        self.changed.emit()
        self.figured.emit()

    def _loadPhotoBytes(self, data: bytes) -> None:  # noqa: N802
        import re

        from academic_core.application import signals_photo as SP
        from academic_core.application import statement_ocr as O
        from academic_core.application.statement_signals import pulse

        # 1. Intentar primero reconocimiento visual de gráfica/espectro/tallos
        try:
            fig = SP.leer_senal_imagen(data)
        except Exception:  # noqa: BLE001
            fig = None
        if fig is not None and fig.tipo != "discreta":
            self._message = fig.why
            self._set(signal=fig.signal, period=fig.period, unit=fig.unit if fig.unit in S.UNITS else self._texts["unit"])
            return

        # 2. Si no es una gráfica continua reconocible, leer texto OCR de expresión
        try:
            res = O.leer_enunciado_imagen(data, dominio="senales")
        except Exception as exc:  # noqa: BLE001
            self._message = str(exc)
            self.changed.emit()
            return
        txt = " ".join(res.texto.split())
        sig = pulse(txt)
        if sig is None:
            m = re.search(r"x\s*\(\s*t\s*\)\s*=\s*([^\n.;]+)", txt, re.I)
            sig = m[1].strip() if m else txt
        self.put("signal", sig)

    @Slot(str)
    def fromPhotoFile(self, url: str) -> None:  # noqa: N802
        """Carga una foto o captura de una gráfica de señal o expresión desde archivo."""
        from pathlib import Path
        from PySide6.QtCore import QUrl

        u = QUrl(url)
        path = Path(u.toLocalFile() if u.isLocalFile() else url)
        try:
            data = path.read_bytes()
        except OSError as exc:
            self._message = f"No se pudo abrir la imagen: {exc}"
            self.changed.emit()
            return
        self._loadPhotoBytes(data)

    @Slot()
    def pasteSignal(self) -> None:  # noqa: N802
        """Pega una captura del portapapeles con una gráfica de señal o expresión y la carga en Fourier."""
        from .qml_clipboard import clipboard_image_png

        data = clipboard_image_png()
        if not data:
            self._message = "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S)."
            self.changed.emit()
            return
        self._loadPhotoBytes(data)

    @Slot()
    def loadFromAbove(self) -> None:  # noqa: N802
        import math
        import re

        if not self._found.periodic or not self._found.table:
            return

        def _eval_num(expr: str) -> float | None:
            s = expr.strip().replace("−", "-").replace(",", ".").replace("·", "*").replace("°", "")
            if not s or s in ("—", "-"):
                return None
            s = re.sub(r"(\d)\s*π", r"\1*pi", s).replace("π", "pi")
            if not re.fullmatch(r"[\d.\s+\-*/()pi]+", s):
                return None
            try:
                return float(eval(s, {"__builtins__": {}}, {"pi": math.pi}))
            except Exception:
                return None

        parts = []
        for row in self._found.table:
            if not isinstance(row, (list, tuple)) or len(row) < 4:
                continue
            k_raw = str(row[0]).strip().lstrip("±")
            try:
                k_val = int(k_raw)
            except ValueError:
                continue
            if k_val < 0:
                continue
            mag = _eval_num(str(row[2]))
            if mag is None or abs(mag) < 1e-12:
                continue
            phase_raw = str(row[3]).strip()
            phase_val = _eval_num(phase_raw)
            mag_s = f"{mag:.6g}".replace(".", ",")
            if phase_val is not None and abs(phase_val) > 1e-9:
                deg = phase_val if "°" in phase_raw else math.degrees(phase_val)
                deg_s = f"{deg:.4g}".replace(".", ",")
                parts.append(f"{k_val}: {mag_s}∠{deg_s}°")
            else:
                parts.append(f"{k_val}: {mag_s}")
        if parts:
            self.synthesize("; ".join(parts[:12]))

    @Property("QVariant", notify=changed)
    def synth(self) -> dict:
        return {**self._synth, "text": self._synth_text}

    @Property("QVariant", notify=figured)
    def synthPlot(self):  # noqa: N802
        if not self._synth.get("ready") or not self._synth.get("x"):
            return None
        xs, ys = self._synth["x"], self._synth["y"]
        lo, hi = limites_redondos([_dec(min(*ys, 0.0)), _dec(max(*ys, 0.0))])
        curve = Curva("x(t) sintetizada", tuple((_dec(a), _dec(b)) for a, b in zip(xs, ys, strict=True)), estilo="continua", color="series0")
        return Ejes(f"t ({self._synth['unit']})", "x(t)", x_min=_dec(min(xs)), x_max=_dec(max(xs)), y_min=lo, y_max=hi), (curve,), ()

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f, t = self._found, self._texts
        return {**t, "error": self._message or f.error, "ready": bool(f.kpi) and not f.error, "periodic": f.periodic, "kpi": f.kpi, "pieces": f.pieces, "transform": f.transform, "series": f.series, "table": f.table,
                "power": f.power, "correlation": f.correlation, "partial": f.partial, "filtered": f.filtered, "filterError": f.filter_error, "notes": f.notes, "code": f.code, "checks": f.checks,
                "passed": len([c for c in f.checks if c["ok"]]), "view": self._view, "views": [{"id": k, "text": n.replace("X", "a_k" if f.periodic else "X(f)")} for k, n in S.VIEWS],
                "example": next((k for k, _n, s, p, u in S.EXAMPLES if (s, p, u) == (t["signal"], t["period"], t["unit"])), ""), "examples": [{"id": e[0], "text": e[1]} for e in S.EXAMPLES],
                "units": [{"id": u, "text": u} for u in S.UNITS], "frequency": S.UNITS[t["unit"]], "steps": [{"id": str(k), "text": str(k)} for k in STEPS], "filters": [{"id": k, "text": n} for k, n in S.FILTERS],
                "two": t["filter"] in ("band", "stop")}

    @Property("QVariant", notify=figured)
    def marks(self) -> dict:
        """Qué marca lleva cada curva de puntos, por gráfica."""
        out = {name: {"marks": {i: _ROLES[c.role][2] for i, c in enumerate(lines) if _ROLES[c.role][2]}} for name, lines in self._found.plots.items()}
        for name in ("x", "size", "db", "phase", "density", "corr", "y"):
            out.setdefault(name, {"marks": {}})
        return out | {"spectrum": out[self._view]}

    @Property("QVariant", notify=figured)
    def signal(self):
        return self._figure("x")

    @Property("QVariant", notify=figured)
    def spectrum(self):
        return self._figure(self._view)

    @Property("QVariant", notify=figured)
    def correlation(self):
        return self._figure("corr")

    @Property("QVariant", notify=figured)
    def output(self):
        return self._figure("y")

    def _figure(self, name: str):
        lines = [c for c in self._found.plots.get(name, ()) if c.x]
        if not lines:
            return None
        xs, ys = [v for c in lines for v in c.x], [v for c in lines for v in c.y]
        if name == "db":
            ys = [max(v, -100.0) for v in ys] + [0.0]
        elif name == "phase":
            ys = [*ys, -180.0, 180.0]
        else:
            ys = [*ys, 0.0]
        lo, hi = (Decimal(-180), Decimal(180)) if name == "phase" else limites_redondos([_dec(min(ys)), _dec(max(ys))])
        left, right = (min(xs), max(xs)) if name in ("x", "corr", "y") else (-self._found.band, self._found.band)
        if left == right:
            left, right = left - 1, right + 1
        curves = tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in lines)
        time, unit = name in ("x", "corr", "y"), self._texts["unit"]
        return Ejes(f"{'τ' if name == 'corr' else 't'} ({unit})" if time else f"f ({S.UNITS[unit]})", _LEFT[name], x_min=_dec(left), x_max=_dec(right), y_min=lo, y_max=hi), curves, ()


__all__ = ["FourierBridge", "STEPS"]
