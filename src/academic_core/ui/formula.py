# SPDX-License-Identifier: MIT
"""Fórmulas dibujadas sin navegador: el LaTeX que escribe el motor (``latex_expr`` y sus pasos), colocado en cajas y pintado con ``QPainter``.

No es TeX: entiende las órdenes que usa el motor y las corrientes de un curso. Con una orden que no conoce lanza ``ValueError``,
y quien la llama enseña el texto en vez de media fórmula.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen

FAMILIES = ["Cambria", "STIX Two Text", "Latin Modern Roman", "Times New Roman", "Georgia", "DejaVu Serif"]
_GREEK = {n: c for n, c in zip(
    "alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi varphi chi psi omega".split(),
    "αβγδεεζηθϑικλμνξπρστυφφχψω", strict=True)}
_CAPITAL = dict(zip("Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega".split(), "ΓΔΘΛΞΠΣΦΨΩ", strict=True))
_PLAIN = {"infty": "∞", "nabla": "∇", "partial": "∂", "ldots": "…", "dots": "…", "cdots": "⋯", "hbar": "ℏ", "ell": "ℓ", "emptyset": "∅", "forall": "∀", "exists": "∃", "circ": "°", "prime": "′", "Re": "Re", "Im": "Im", "mathbb{R}": "ℝ", "angle": "∠", "varnothing": "∅", "top": "⊤", "dagger": "†"}
_BIN = {"cdot": "·", "times": "×", "pm": "±", "mp": "∓", "cup": "∪", "cap": "∩", "wedge": "∧", "vee": "∨", "ast": "∗", "setminus": "∖", "oplus": "⊕", "otimes": "⊗", "odot": "⊙", "bullet": "•", "star": "⋆", "div": "÷"}
_REL = {"to": "→", "Longrightarrow": "⇒", "longrightarrow": "→", "rightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "iff": "⇔", "Leftrightarrow": "⇔", "in": "∈", "notin": "∉", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠", "approx": "≈", "sim": "∼", "equiv": "≡",
        "subset": "⊂", "subseteq": "⊆", "mid": "|", "perp": "⊥", "parallel": "∥", "propto": "∝", "ll": "≪", "gg": "≫", "simeq": "≃", "cong": "≅", "mapsto": "↦", "leftarrow": "←", "leftrightarrow": "↔", "supset": "⊃", "supseteq": "⊇", "quad": None}
_NAMES = {n: n for n in "cos tan sec cot csc cosh tanh sinh ln log exp arcsin det dim ker gcd arg deg".split()} | {"sin": "sen", "arccos": "arccos", "arctan": "arctan"}
_LIMITS = {"lim": "lím", "sup": "sup", "inf": "inf", "max": "máx", "min": "mín"}
_BIG = {"sum": "∑", "prod": "∏", "int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮"}
_SCRIPT = {"B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ", "I": "ℐ", "L": "ℒ", "M": "ℳ", "R": "ℛ"}   # las de \\mathcal que están en las fuentes de texto
_SPACE = {",": 0.17, ":": 0.22, ";": 0.28, " ": 0.25, "!": -0.1, "quad": 1.0, "qquad": 2.0}
_FENCE = {"(": "(", ")": ")", "[": "[", "]": "]", "|": "|", ".": "", r"\{": "{", r"\}": "}", r"\lfloor": "⌊", r"\rfloor": "⌋", r"\lceil": "⌈", r"\rceil": "⌉", r"\langle": "⟨", r"\rangle": "⟩", r"\|": "‖"}
_TOKEN = re.compile(r"\\[A-Za-z]+|\\.|\d+(?:[.,]\d+)?|\s+|.", re.DOTALL)
_MOST = 4000                                                # caracteres: lo que cabe en un paso del motor


@dataclass
class Box:
    """Un trozo ya medido. ``paint(p, x, y)``: ``y`` es la línea base."""

    w: float
    up: float
    down: float
    paint: Callable[[QPainter, float, float], None]
    kind: str = "ord"                                       # ord | bin | rel | op | open | close | punct | space
    over: float = 0.0                                       # lo que la última letra se sale por la derecha (cursiva)


@lru_cache(maxsize=64)
def _font(px: int, italic: bool) -> QFont:
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(max(8, px))
    f.setItalic(italic)
    return f


@lru_cache(maxsize=64)
def _metrics(px: int, italic: bool) -> QFontMetricsF:
    return QFontMetricsF(_font(px, italic))


def _nothing(_p: QPainter, _x: float, _y: float) -> None:
    pass


def _text(text: str, px: float, italic: bool = False, kind: str = "ord", drop: float = 0.0) -> Box:
    size = round(px)
    m = _metrics(size, italic)
    r = m.tightBoundingRect(text)
    w = m.horizontalAdvance(text)

    def paint(p: QPainter, x: float, y: float) -> None:
        p.setFont(_font(size, italic))
        p.drawText(QPointF(x, y + drop), text)
    return Box(w, max(-r.top() - drop, 0.45 * px), max(r.bottom() + drop, 0.0), paint, kind, max(0.0, r.right() - w))


def _space(em: float, px: float) -> Box:
    return Box(em * px, 0, 0, _nothing, "space")


def _axis(px: float) -> float:
    return 0.27 * px


def _pen(p: QPainter, width: float) -> None:
    pen = QPen(p.pen().color(), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)


def _join(items: list[Box], px: float) -> Box:
    """Una fila, con el aire que piden los signos."""
    placed: list[tuple[float, Box]] = []
    x, before = 0.0, "open"
    for b in items:
        kind = b.kind
        if kind == "bin" and before in ("open", "bin", "rel", "punct", "op"):
            kind = "sign"                                   # signo, no resta
        if kind in ("bin", "rel"):
            x += (0.22 if kind == "bin" else 0.3) * px
        elif kind == "op" and before in ("ord", "close") or kind in ("ord", "op") and before == "op":
            x += 0.17 * px
        placed.append((x, b))
        x += b.w
        if kind in ("bin", "rel"):
            x += (0.22 if kind == "bin" else 0.3) * px
        elif kind == "punct":
            x += 0.2 * px
        if kind != "space":
            before = kind if kind != "sign" else "open"

    def paint(p: QPainter, x0: float, y: float) -> None:
        for dx, b in placed:
            b.paint(p, x0 + dx, y)
    return Box(x, max((b.up for b in items), default=0.45 * px), max((b.down for b in items), default=0.0), paint)


def _frac(top: Box, low: Box, px: float, line: bool = True) -> Box:
    gap, thick, ax = 0.17 * px, max(1.0, 0.055 * px), _axis(px)
    w = max(top.w, low.w) + 0.24 * px

    def paint(p: QPainter, x: float, y: float) -> None:
        top.paint(p, x + (w - top.w) / 2, y - ax - gap - top.down)
        low.paint(p, x + (w - low.w) / 2, y - ax + gap + low.up)
        if line:
            p.save()
            _pen(p, thick)
            p.drawLine(QPointF(x + 0.05 * px, y - ax), QPointF(x + w - 0.05 * px, y - ax))
            p.restore()
    return Box(w, ax + gap + top.down + top.up, gap + low.up + low.down - ax, paint)


def _root(body: Box, px: float, degree: Box | None) -> Box:
    thick, gap = max(1.0, 0.055 * px), 0.13 * px
    hook = 0.55 * px
    lead = max(0.0, (degree.w - 0.28 * px) if degree else 0.0)
    up, down = body.up + gap + thick, body.down

    def paint(p: QPainter, x: float, y: float) -> None:
        x += lead
        p.save()
        _pen(p, thick)
        path = QPainterPath(QPointF(x + 0.04 * px, y - 0.28 * px))
        path.lineTo(x + 0.16 * px, y - 0.36 * px)
        path.lineTo(x + 0.33 * px, y + down)
        path.lineTo(x + hook - 0.04 * px, y - up + thick / 2)
        path.lineTo(x + hook + body.w + 0.06 * px, y - up + thick / 2)
        p.drawPath(path)
        p.restore()
        body.paint(p, x + hook, y)
        if degree:
            degree.paint(p, x + 0.24 * px - degree.w, y - 0.45 * px - degree.down)
    return Box(lead + hook + body.w + 0.1 * px, max(up, 0.45 * px + degree.up if degree else 0), down, paint)


def _scripts(base: Box, high: Box | None, low: Box | None, px: float) -> Box:
    raise_ = max(0.36 * px, base.up - 0.3 * px + (high.down if high else 0)) if high else 0.0
    drop = max(0.17 * px, base.down + 0.02 * px, (low.up - 0.4 * px) if low else 0.0) if low else 0.0
    if high and low:                                        # que no se toquen
        drop = max(drop, low.up + high.down + 0.08 * px - raise_)
    shift = 0.4 * base.over + 0.01 * px
    w = base.w + max((high.w + shift) if high else 0, (low.w + 0.02 * px) if low else 0) + 0.04 * px

    def paint(p: QPainter, x: float, y: float) -> None:
        base.paint(p, x, y)
        if high:
            high.paint(p, x + base.w + shift, y - raise_)
        if low:
            low.paint(p, x + base.w + 0.02 * px, y + drop)
    return Box(w, max(base.up, raise_ + high.up if high else 0), max(base.down, drop + low.down if low else 0), paint, base.kind if base.kind != "bin" else "ord")


def _stack(base: Box, high: Box | None, low: Box | None, px: float) -> Box:
    """Los límites de una suma, encima y debajo."""
    gap = 0.12 * px
    w = max(b.w for b in (base, high, low) if b)

    def paint(p: QPainter, x: float, y: float) -> None:
        base.paint(p, x + (w - base.w) / 2, y)
        if high:
            high.paint(p, x + (w - high.w) / 2, y - base.up - gap - high.down)
        if low:
            low.paint(p, x + (w - low.w) / 2, y + base.down + gap + low.up)
    return Box(w, base.up + (gap + high.down + high.up if high else 0), base.down + (gap + low.up + low.down if low else 0), paint, "op")


def _fence(sign: str, up: float, down: float, px: float, kind: str) -> Box:
    if not sign:
        return Box(0, 0, 0, _nothing, kind)
    small = up <= 0.85 * px and down <= 0.32 * px
    if small and sign not in "⌊⌋⌈⌉":
        return _text(sign, px, kind=kind)
    ax = _axis(px)
    half = max(up - ax, down + ax) + 0.06 * px
    top, low, thick = half + ax, half - ax, max(1.0, 0.065 * px)
    w = {"(": 0.36, ")": 0.36, "{": 0.46, "}": 0.46, "|": 0.26, "‖": 0.4, "⟨": 0.36, "⟩": 0.36}.get(sign, 0.34) * px

    def paint(p: QPainter, x: float, y: float) -> None:
        a, b, c = y - top, y + low, y - ax
        near, far = x + 0.1 * px, x + w - 0.1 * px
        if sign in ")]}⌋⌉⟩":
            near, far = far, near
        path = QPainterPath()
        if sign in "()":
            path.moveTo(far, a)
            path.cubicTo(near, a + 0.28 * (b - a), near, b - 0.28 * (b - a), far, b)
        elif sign in "{}":
            mid = (near + far) / 2
            path.moveTo(far, a)
            path.cubicTo(mid, a, mid, a, mid, a + 0.2 * px)
            path.lineTo(mid, c - 0.2 * px)
            path.quadTo(mid, c, near, c)
            path.quadTo(mid, c, mid, c + 0.2 * px)
            path.lineTo(mid, b - 0.2 * px)
            path.cubicTo(mid, b, mid, b, far, b)
        elif sign in "⟨⟩":
            path.moveTo(far, a)
            path.lineTo(near, c)
            path.lineTo(far, b)
        elif sign in "|‖":
            for dx in ((0.5,) if sign == "|" else (0.3, 0.7)):
                path.moveTo(x + dx * w, a)
                path.lineTo(x + dx * w, b)
        else:
            path.moveTo(far if sign not in "⌊⌋" else near, a)
            if sign in "[]⌈⌉":
                path.lineTo(near, a)
            path.lineTo(near, b)
            if sign in "[]⌊⌋":
                path.lineTo(far, b)
        p.save()
        _pen(p, thick)
        p.drawPath(path)
        p.restore()
    return Box(w, top, low, paint, kind)


def _wrap(left: str, body: Box, right: str, px: float) -> Box:
    a, b = _fence(left, body.up, body.down, px, "open"), _fence(right, body.up, body.down, px, "close")
    box = _join([a, body, b], px)
    box.kind = "close"
    return box


def _bar(body: Box, px: float, how: str) -> Box:
    thick = max(1.0, 0.055 * px)

    def paint(p: QPainter, x: float, y: float) -> None:
        body.paint(p, x, y)
        p.save()
        _pen(p, thick)
        top, end = y - body.up - 0.12 * px, x + body.w + body.over
        if how in ("dot", "ddot"):
            p.setBrush(p.pen().color())
            for dx in ((0.0,) if how == "dot" else (-0.13, 0.13)):
                p.drawEllipse(QPointF((x + end) / 2 + dx * px, top + 0.02 * px), 0.035 * px, 0.035 * px)
        elif how in ("hat", "tilde"):
            p.drawPolyline([QPointF(x, top + 0.02 * px), QPointF((x + end) / 2, top - 0.12 * px), QPointF(end, top + 0.02 * px)])
        else:
            p.drawLine(QPointF(x, top), QPointF(end, top))
            if how == "vec":
                p.drawPolyline([QPointF(end - 0.12 * px, top - 0.08 * px), QPointF(end, top), QPointF(end - 0.12 * px, top + 0.08 * px)])
        p.restore()
    return Box(body.w, body.up + 0.25 * px, body.down, paint)


def _grid(rows: list[list[Box]], px: float, left: bool = False) -> Box:
    cols = max(len(r) for r in rows)
    wide = [max((r[c].w for r in rows if c < len(r)), default=0) for c in range(cols)]
    ups, downs = [max(b.up for b in r) for r in rows], [max(b.down for b in r) for r in rows]
    gap, sep = 0.35 * px, 0.8 * px
    tall = sum(ups) + sum(downs) + gap * (len(rows) - 1)
    top = tall / 2 + _axis(px)

    def paint(p: QPainter, x: float, y: float) -> None:
        line = y - top
        for r, up, down in zip(rows, ups, downs, strict=True):
            line += up
            at = x + 0.1 * px
            for b, w in zip(r, wide, strict=False):
                b.paint(p, at if left else at + (w - b.w) / 2, line)
                at += w + sep
            line += down + gap
    return Box(sum(wide) + sep * (cols - 1) + 0.2 * px, top, tall - top, paint)


class _Reader:
    def __init__(self, source: str) -> None:
        if len(source) > _MOST:
            raise ValueError("fórmula demasiado larga")
        self.tokens = _TOKEN.findall(source)
        self.i = 0
        self.depth = 0
        self.upright = False                                # dentro de \\mathrm: unidades, sin cursiva

    def peek(self) -> str:
        while self.i < len(self.tokens) and self.tokens[self.i].isspace():
            self.i += 1
        return self.tokens[self.i] if self.i < len(self.tokens) else ""

    def take(self) -> str:
        t = self.peek()
        self.i += 1
        return t

    def need(self, what: str) -> None:
        if self.take() != what:
            raise ValueError(f"falta {what}")

    def raw(self) -> str:
        """El texto de un grupo, con sus espacios."""
        self.need("{")
        out, deep = [], 1
        while self.i < len(self.tokens):
            t = self.tokens[self.i]
            self.i += 1
            deep += (t == "{") - (t == "}")
            if deep == 0:
                return "".join(out)
            out.append(t)
        raise ValueError("falta }")

    def _ahead(self) -> str:
        """El grupo que viene, sin consumirlo."""
        at = self.i
        text = self.raw()
        self.i = at
        return text

    def row(self, px: float, *ends: str) -> list[Box]:
        self.depth += 1
        if self.depth > 60:
            raise ValueError("fórmula demasiado anidada")
        out: list[Box] = []
        while True:
            t = self.peek()
            if t in ends or t == "" and "" in ends:
                self.depth -= 1
                return out
            if t in ("", "}", r"\right", r"\end"):
                raise ValueError(f"no esperaba {t!r}")
            out.append(self.scripted(px))

    def group(self, px: float) -> Box:
        """El argumento de una orden: un grupo o un solo signo."""
        if self.peek() == "{":
            self.take()
            items = self.row(px, "}")
            self.take()
            return items[0] if len(items) == 1 else _join(items, px)
        return self.atom(px)

    def scripted(self, px: float) -> Box:
        limits = self.peek().lstrip("\\") in {*_LIMITS, "sum", "prod"}
        base = self.atom(px)
        high = low = None
        primes = 0
        small = max(9.0, 0.7 * px)
        while self.peek() in ("^", "_", "'", "!"):
            t = self.take()
            if t == "^" and self._degree():                 # un ángulo: el circulito no es un exponente
                base = _join([base, _text("°", px)], px)
            elif t == "!":
                base = _join([base, _text("!", px)], px)
            elif t == "'":
                primes += 1
                high = _text("′" * primes, px * 0.9, drop=0.36 * px)
            elif t == "^" and (high is None or primes):
                if primes:                                  # y'² : la prima se queda con la letra
                    base, primes = _join([base, _text("′" * primes, px), _space(0.12, px)], px), 0
                high = self.group(small)
            elif t == "_" and low is None:
                low = self.group(small)
            else:
                raise ValueError("dos exponentes seguidos")
        if high is None and low is None:
            return base
        return (_stack if limits else _scripts)(base, high, low, px)

    def _degree(self) -> bool:
        """¿Sigue «{\\circ}»? Si es así, lo consume."""
        self.peek()
        rest = [t for t in self.tokens[self.i:self.i + 5] if not t.isspace()]
        for shape in (["{", r"\circ", "}"], [r"\circ"]):
            if rest[:len(shape)] == shape:
                for _ in shape:
                    self.take()
                return True
        return False

    def atom(self, px: float) -> Box:  # noqa: C901 - un caso por orden
        t = self.take()
        if t == "{":
            self.i -= 1
            return self.group(px)
        if t == "":
            raise ValueError("fórmula sin acabar")
        if not t.startswith("\\"):
            if t[0].isdigit():
                return _text(t.replace(".", ","), px)
            if t in "+-−*/":
                return _text({"-": "−", "*": "·"}.get(t, t), px, kind="ord" if t == "/" else "bin")
            if t in "=<>≤≥≈→∈≠":
                return _text(t, px, kind="rel")
            if t in ",;:":
                return _text(t, px, kind="punct")
            if t in "([":
                return _text(t, px, kind="open")
            if t in ")]":
                return _text(t, px, kind="close")
            if t in "^_&~#%$":
                raise ValueError(f"no esperaba {t!r}")
            return _text(t, px, t.isalpha() and not self.upright)
        name = t[1:]
        if name in _SPACE:
            return _space(_SPACE[name], px)
        if name in ("frac", "dfrac", "tfrac"):
            inner = px if px > 15 else max(9.0, 0.85 * px)
            top = self.group(inner)
            return _frac(top, self.group(inner), px)
        if name == "binom":
            top = self.group(0.9 * px)
            return _wrap("(", _frac(top, self.group(0.9 * px), px, False), ")", px)
        if name == "sqrt":
            degree = None
            if self.peek() == "[":
                self.take()
                degree = _join(self.row(max(9.0, 0.6 * px), "]"), 0.6 * px)
                self.take()
            return _root(self.group(px), px, degree)
        if name == "left":
            a = _FENCE.get(self.take())
            body = _join(self.row(px, r"\right"), px)
            self.take()
            b = _FENCE.get(self.take())
            if a is None or b is None:
                raise ValueError("delimitador desconocido")
            return _wrap(a, body, b, px)
        if name == "mathrm" and re.search(r"[\^_\\]", self._ahead()):
            before, self.upright = self.upright, True
            box = self.group(px)
            self.upright = before
            return box
        if name in ("mathrm", "text", "textrm"):
            return _text(self.raw().replace("\\", ""), px)
        if name in ("mathit", "mathbf"):
            return _text(self.raw(), px, name == "mathit")
        if name == "operatorname":
            return _text(self.raw(), px, kind="op")
        if name in ("bar", "overline", "hat", "tilde", "vec", "dot", "ddot"):
            return _bar(self.group(px), px, name)
        if name == "begin":
            return self.table(px)
        if name in _BIG:
            size = (1.9 if "∫" <= _BIG[name] <= "∳" else 1.45) * px
            glyph = _text(_BIG[name], size, kind="op")
            glyph = _text(_BIG[name], size, kind="op", drop=(glyph.up - glyph.down) / 2 - _axis(px))
            return glyph
        if name in _LIMITS:
            return _text(_LIMITS[name], px, kind="op")
        if name in _NAMES:
            return _text(_NAMES[name], px, kind="op")
        if name in _GREEK:
            return _text(_GREEK[name], px, not self.upright)
        for table, kind in ((_CAPITAL, "ord"), (_PLAIN, "ord"), (_BIN, "bin"), (_REL, "rel")):
            if table.get(name):
                return _text(table[name], px, kind=kind)
        if t in _FENCE and _FENCE[t]:
            return _text(_FENCE[t], px, kind="open" if name in ("{", "lfloor", "lceil", "langle") else "close")
        if name in "%#&_$":
            return _text(name, px)
        if name == "mathcal":
            letters = self.raw()
            return _text("".join(_SCRIPT.get(c, c) for c in letters), px, not all(c in _SCRIPT for c in letters))
        if name == "mathbb":
            letter = self.raw()
            return _text({"R": "ℝ", "C": "ℂ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ"}.get(letter, letter), px)
        raise ValueError(f"no conozco {t}")

    def table(self, px: float) -> Box:
        kind = self.raw()
        around = {"pmatrix": "()", "bmatrix": "[]", "vmatrix": "||", "matrix": None, "cases": "{"}
        if kind not in around:
            raise ValueError(f"no conozco {kind}")
        rows: list[list[Box]] = [[]]
        while True:
            rows[-1].append(_join(self.row(px, "&", r"\\", r"\end"), px))
            t = self.take()
            if t == r"\\":
                rows.append([])
            elif t == r"\end":
                self.raw()
                break
        body = _grid(rows, px, kind == "cases")
        if around[kind] is None:
            return body
        return _wrap(around[kind][0], body, around[kind][1] if len(around[kind]) > 1 else "", px)


@dataclass(frozen=True)
class Layout:
    width: float
    height: float
    lines: tuple[tuple[float, Box], ...]                    # (línea base, fila)

    def paint(self, p: QPainter, color: QColor, x: float = 0.0, y: float = 0.0) -> None:
        p.setPen(color)
        for base, box in self.lines:
            box.paint(p, x, y + base)


def _cut(line: list[Box]) -> int:
    """Dónde partir: antes de la última relación o, si no hay, de la última suma. 0 si no se puede."""
    found = {"rel": 0, "bin": 0}
    before = "open"
    for k, b in enumerate(line[:-1]):
        if b.kind == "space":
            continue
        if b.kind == "rel" and before != "open" or b.kind == "bin" and before not in ("open", "rel", "bin", "op"):
            found[b.kind] = k
        before = b.kind
    return found["rel"] or found["bin"]


#: exp(3x) corto y sin fracciones dentro se escribe e³ˣ.
_EXP = re.compile(r"\\exp\\left\(((?:(?!\\left|\\right|\\frac)[^()]){1,30})\\right\)(?!\s*\^)")


def layout(source: str, px: float, room: float = 0.0) -> Layout:
    """La fórmula colocada. Si no cabe en ``room`` se parte antes de un «=» o un signo de sumar; ``ValueError`` si no se entiende."""
    items = _Reader(_EXP.sub(r"\\mathrm{e}^{\1}", source)).row(px, "")
    if not items:
        raise ValueError("fórmula vacía")
    while items[0].kind == "space" and len(items) > 1:
        items = items[1:]
    whole = _join(items, px)
    rows = [whole]
    if room and whole.w > room:
        rows, line = [], []
        for b in items:
            line.append(b)
            while _join(line, px).w > room and (cut := _cut(line)):
                rows.append(_join(line[:cut], px))
                line = line[cut:]
        rows.append(_join(line, px))
    at, placed = 1.0, []
    for r in rows:
        at += r.up
        placed.append((at, r))
        at += r.down + 0.35 * px
    return Layout(max(r.w + r.over for r in rows) + 2, at - 0.35 * px + 2, tuple(placed))


__all__ = ["Layout", "layout"]
