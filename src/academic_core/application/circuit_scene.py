# SPDX-License-Identifier: MIT
"""El dibujo de un circuito en trazos y textos: lo pinta la pantalla y se exporta igual como SVG.

Los colores son papeles (``ink``, ``accent``…), no valores: cada quien pone los suyos.
"""

from __future__ import annotations

import math
import re
import textwrap
from html import escape

from academic_core.application.circuit_sketch import UNITS, Nets, Part, Point, Sketch, is_ground

G = 22          # píxeles por paso de rejilla


def value_text(part: Part) -> str:
    """El valor como se escribe en un esquema: ``10k`` → ``10 kΩ``; lo que no es un número, tal cual."""
    tail = part.tail.strip()
    if part.kind == "S":
        words = tail.split()
        return words[0] if len(set(words)) == 1 else " → ".join(words)
    if part.kind == "O":
        return f"A = {tail}" if tail else "ideal"
    if part.kind in "EG":
        t = tail.split()
        # la G, con su unidad: es una transconductancia. La ganancia de una E no lleva ninguna
        return f"{_number(t[2], 'S') if part.kind == 'G' else t[2]}·V({t[0]},{t[1]})" if len(t) == 3 else tail
    if part.kind in "FH":
        t = tail.split()
        return f"{t[1]}·I({t[0]})" if len(t) == 2 else tail
    if part.kind not in UNITS:
        return tail
    words = tail.split()
    if words and words[0].lower() == "dc":
        words = words[1:]
    unit, out = UNITS[part.kind], []
    k = 0
    while k < len(words):
        if words[k].lower() == "ac" and k + 1 < len(words):
            phase = k + 2 < len(words) and re.fullmatch(r"[+-]?[\d.]+", words[k + 2]) is not None
            out.append(f"AC {_number(words[k + 1], unit)}" + (f" ∠{round(float(words[k + 2]), 2):g}°".replace("-", "−").replace(".", ",") if phase else ""))
            k += 2 + phase
        else:
            out.append(_number(words[k], unit))
            k += 1
    text = " · ".join(out)
    return text if len(text) <= 26 else text[:25] + "…"


def _number(text: str, unit: str) -> str:
    from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    try:
        return magnitud(_valor_spice(text, {"Ω": "ohm", "": "1"}.get(unit, unit)).value, unit)
    except Exception:  # noqa: BLE001 — un parámetro, IC=…, SIN(…): se enseña como está escrito
        return text


def _n(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


class _Pen:
    def __init__(self) -> None:
        self.out: list[dict] = []

    def path(self, d: str, stroke: str = "ink", width: float = 1.6, fill: str = "") -> None:
        self.out.append({"d": d, "stroke": stroke, "w": width, "fill": fill})

    def line(self, *points: Point, stroke: str = "ink", width: float = 1.6, fill: str = "", close: bool = False) -> None:
        self.path("M" + "L".join(f"{_n(x)} {_n(y)}" for x, y in points) + ("Z" if close else ""), stroke, width, fill)

    def circle(self, x: float, y: float, r: float, stroke: str = "ink", width: float = 1.8, fill: str = "") -> None:
        r_ = _n(r)
        self.path(f"M{_n(x - r)} {_n(y)}A{r_} {r_} 0 1 0 {_n(x + r)} {_n(y)}A{r_} {r_} 0 1 0 {_n(x - r)} {_n(y)}Z",
                  stroke if width else "", width, fill)

    def text(self, x: float, y: float, text: str, size: float = 12, bold: bool = False, color: str = "ink",
             anchor: str = "center") -> None:
        if text:
            self.out.append({"t": text, "x": x, "y": y, "size": size, "bold": bold, "color": color, "anchor": anchor})

    def chip(self, x: float, y: float, text: str, fill: str, border: str, color: str) -> None:
        w = 7 * len(text) + 12
        self.path(f"M{_n(x - w / 2 + 9)} {_n(y)}h{_n(w - 18)}a9 9 0 0 1 0 18h{_n(18 - w)}a9 9 0 0 1 0 -18Z", border, 1, fill)
        self.text(x, y + 13, text, 11, True, color)


class _Axis:
    """Coordenadas de una pieza de dos terminales: ``t`` a lo largo, ``s`` de través, desde el centro."""

    def __init__(self, a: Point, b: Point) -> None:
        self.a, self.b = (a[0] * G, a[1] * G), (b[0] * G, b[1] * G)
        size = math.dist(self.a, self.b) or 1
        self.u = ((self.b[0] - self.a[0]) / size, (self.b[1] - self.a[1]) / size)
        self.m = ((self.a[0] + self.b[0]) / 2, (self.a[1] + self.b[1]) / 2)

    def __call__(self, t: float, s: float = 0) -> Point:
        (ux, uy), (x, y) = self.u, self.m
        return x + ux * t - uy * s, y + uy * t + ux * s


def _two(pen: _Pen, part: Part, color: str, soft: str, name: str, value: str, style: str) -> None:
    k, p = part.kind, _Axis(*part.pins.values())
    round_ = k in "VI"
    body = {"C": 5, "D": 9, "S": 13}.get(k, 17 if round_ else 18 if k in "EGFH" else 22)
    pen.line(p.a, p(-body), stroke=color)
    pen.line(p(body), p.b, stroke=color)
    if k == "R" and style == "iec":
        pen.line(p(-22, -7), p(22, -7), p(22, 7), p(-22, 7), stroke=color, width=1.8, fill=soft, close=True)
    elif k == "R":
        pen.line(p(-22), *(p(-22 + 5.5 * i - 2.75, 7 if i % 2 else -7) for i in range(1, 9)), p(22), stroke=color, width=1.8)
    elif k == "C":
        for t in (-5, 5):
            pen.line(p(t, -13), p(t, 13), stroke=color, width=2.4)
    elif k == "L":
        x, y = p(-22)
        d = f"M{_n(x)} {_n(y)}"
        for i in range(1, 5):
            x, y = p(-22 + 11 * i)
            d += f"A5.5 5.5 0 0 1 {_n(x)} {_n(y)}"
        pen.path(d, color, 1.8)
    elif k == "D":
        pen.line(p(-9, -10), p(-9, 10), p(9, 0), stroke=color, width=1.8, fill=soft, close=True)
        pen.line(p(9, -10), p(9, 10), stroke=color, width=2.2)
    elif k == "S":
        words = part.tail.lower().split()
        closed = bool(words) and words[-1] == "cerrado"
        pen.line(p(-13), p(13, 0) if closed else p(11, -13), stroke=color, width=2)
        for t in (-13, 13):
            pen.circle(*p(t), 2.6, color, 1.6, "card")
    else:
        if round_:
            pen.circle(*p.m, 17, color, 1.8, soft)
        else:
            pen.line(p(-18), p(0, -15), p(18), p(0, 15), stroke=color, width=1.8, fill=soft, close=True)
        if k in "IGF":
            pen.line(p(-10), p(10), stroke=color, width=1.8)
            pen.line(p(4, -5), p(10), p(4, 5), stroke=color, width=1.8)
        elif k == "V" and part.tail.lower().split()[:1] == ["ac"]:
            x, y = p.m
            pen.path(f"M{_n(x - 8)} {_n(y)}Q{_n(x - 4)} {_n(y - 9)} {_n(x)} {_n(y)}Q{_n(x + 4)} {_n(y + 9)} {_n(x + 8)} {_n(y)}", color)
        else:
            for t, sign in ((-8, "+"), (8, "−")):
                x, y = p(t)
                pen.text(x, y + 4.5, sign, 13, True, color)
    # rótulo a la derecha de una pieza vertical y encima de una horizontal
    if abs(p.u[0]) > 0.5:
        up = 30 if round_ or k in "EGFH" else 30 if k == "C" else 27 if k == "S" else 22
        pen.text(p.m[0], p.m[1] - up - 3, name, 12.5, True, color)
        pen.text(p.m[0], p.m[1] - up + 11, value, 11.5, False, "secondary")
    else:
        off = 24 if round_ or k in "EGFH" else 20
        pen.text(p.m[0] + off, p.m[1] - 2, name, 12.5, True, color, "left")
        pen.text(p.m[0] + off, p.m[1] + 12, value, 11.5, False, "secondary", "left")


def _frame(origin: Point, along: Point, across: Point):
    """Ejes locales de una pieza de tres pines, aunque esté girada o reflejada (en píxeles)."""
    def at(t: float, s: float) -> Point:
        return origin[0] * G + along[0] * t + across[0] * s, origin[1] * G + along[1] * t + across[1] * s
    return at


def _unit(a: Point, b: Point) -> Point:
    size = math.dist(a, b) or 1
    return (b[0] - a[0]) / size, (b[1] - a[1]) / size


def _three(pen: _Pen, part: Part, color: str, soft: str, inverted: bool, value: str) -> None:
    if part.kind == "O":
        m, p, o = part.pins["−"], part.pins["+"], part.pins["salida"]
        mid = ((m[0] + p[0]) / 2, (m[1] + p[1]) / 2)
        at = _frame(mid, _unit(mid, o), _unit(m, p))
        tip = math.dist(mid, o) * G
        pen.line(at(0, -38), at(0, 38), at(tip, 0), stroke=color, width=1.8, fill=soft or "card", close=True)
        for s, sign in ((-22, "−"), (22, "+")):
            x, y = at(12, s)
            pen.text(x, y + 4.5, sign, 14, True, color)
        x, y = at(tip * 0.38, 0)
        pen.text(x, y - 1, part.ref, 12.5, True, color)
        pen.text(x, y + 12, value, 10.5, False, "secondary")
        return
    first, ctrl, last = part.pins.values()              # c b e / d g s
    mid = ((first[0] + last[0]) / 2, (first[1] + last[1]) / 2)
    u, v = _unit(ctrl, mid), _unit(first, last)
    at = _frame(ctrl, u, v)
    end = math.dist(ctrl, mid) * G
    half = math.dist(first, last) * G / 2
    if soft:
        pen.circle(*at(end * 0.62, 0), 30, "", 0, soft)
    if part.kind == "Q":
        k = end - 58 if end > 60 else 14
        pen.line(at(0, 0), at(k, 0), stroke=color)
        pen.line(at(k, -15), at(k, 15), stroke=color, width=2.6)
        for s in (-1, 1):
            pen.line(at(k, 6 * s), at(end, 20 * s), at(end, half * s), stroke=color)
        # flecha del emisor: hacia fuera en un NPN, hacia la base en un PNP
        a, b = at(k, 6), at(end, 20)
        w = _unit(a, b)
        size = math.dist(a, b)
        tip, back = (size * 0.42, size * 0.42 + 10) if inverted else (size - 8, size - 18)
        pen.line((a[0] + w[0] * tip, a[1] + w[1] * tip), (a[0] + w[0] * back - w[1] * 5, a[1] + w[1] * back + w[0] * 5),
                 (a[0] + w[0] * back + w[1] * 5, a[1] + w[1] * back - w[0] * 5), stroke=color, width=1, fill=color, close=True)
    else:
        k, joined = end - 34, part.kind == "J"
        pen.line(at(0, 0), at(k if joined else k - 7, 0), stroke=color)
        if not joined:
            pen.line(at(k - 7, -15), at(k - 7, 15), stroke=color, width=2.2)
        pen.line(at(k, -20), at(k, 20), stroke=color, width=2.4)
        for s in (-1, 1):
            pen.line(at(k, 14 * s), at(end, 14 * s), at(end, half * s), stroke=color)
        s, tip, back = (0, k - 1, k - 11) if joined else (14, k + 22, k + 12)   # flecha: puerta (J) o fuente (M)
        if inverted:
            tip, back = back, tip
        pen.line(at(tip, s), at(back, s - 5), at(back, s + 5), stroke=color, width=1, fill=color, close=True)
    x, y = at(end, 0)
    if abs(u[0]) > 0.5:
        anchor, dx = ("left", 10) if u[0] > 0 else ("right", -10)
        pen.text(x + dx, y - 2, part.ref, 12.5, True, color, anchor)
        pen.text(x + dx, y + 12, value, 11.5, False, "secondary", anchor)
    else:
        dy = 16 if u[1] > 0 else -20
        pen.text(x, y + dy, part.ref, 12.5, True, color)
        pen.text(x, y + dy + 13, value, 11.5, False, "secondary")


def _block(pen: _Pen, part: Part, color: str, soft: str) -> None:
    pts = list(part.pins.values())
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = (min(xs) + 1.5) * G, (max(xs) - 1.5) * G, (min(ys) - 1) * G, (max(ys) + 1) * G
    pen.line((x0, y0), (x1, y0), (x1, y1), (x0, y1), stroke=color, width=1.8, fill=soft or "card", close=True)
    for i, (x, y) in enumerate(pts, 1):
        left = x == min(xs)
        edge = x0 if left else x1
        pen.line((x * G, y * G), (edge, y * G), stroke=color)
        pen.text(edge + (6 if left else -6), y * G + 4, str(i), 10.5, False, "secondary", "left" if left else "right")
    pen.text((x0 + x1) / 2, y0 - 6, part.ref, 12.5, True, color)
    pen.text((x0 + x1) / 2, y1 + 14, part.tail[:26], 11.5, False, "secondary")


# --------------------------------------------------------------------------- piezas sustituidas («Transformar»)

def _swapped(pen: _Pen, part: Part, sub: dict, color: str, soft: str, style: str) -> None:
    """Lo que ocupa el sitio de una pieza: ``kind`` es open, short, gone, model o two (otra pieza de dos terminales)."""
    kind, label, value = sub["kind"], sub.get("name", part.ref), sub.get("value", "")
    if not part.two:
        _model(pen, part, sub, color, soft, style) if kind == "model" else None
        return
    p = _Axis(*part.pins.values())
    if kind == "two":
        _two(pen, Part(part.ref, sub["as"], part.pins, sub.get("tail", "")), color, soft or "card", label, value, style)
        return
    if kind == "short":
        pen.line(p.a, p.b, stroke=color, width=3 if color == "accent" else 1.6)
    else:
        gap = 20 if part.kind in "RLVIDEGFH" else 14
        pen.line(p.a, p(-gap), stroke=color)
        pen.line(p(gap), p.b, stroke=color)
        for t in (-gap, gap):
            pen.circle(*p(t), 3, color, 1.5, "card")
    across, name = abs(p.u[0]) > 0.5, f"{label} · {value}" if value else label
    pen.text(p.m[0] + (0 if across else 10), p.m[1] + (-12 if across else 4), name, 11.5, color == "accent",
             color if color == "accent" else "secondary", "center" if across else "left")


def _model(pen: _Pen, part: Part, sub: dict, color: str, soft: str, style: str) -> None:
    """El transistor por dentro, en su hueco: entrada (rπ o abierta) y la fuente gm·v; ``T``: re y la fuente en la misma rama."""
    first, ctrl, last = part.pins.values()
    mid = ((first[0] + last[0]) / 2, (first[1] + last[1]) / 2)
    u, v = _unit(ctrl, mid), _unit(first, last)
    at = _frame(ctrl, u, v)
    end, half = math.dist(ctrl, mid) * G, math.dist(first, last) * G / 2

    def two(kind: str, a: Point, b: Point, name: str, value: str) -> None:
        pins = {"1": (a[0] / G, a[1] / G), "2": (b[0] / G, b[1] / G)}
        _two(pen, Part("", kind, pins), color, soft or "card", name, value, style)
    if sub["form"] in ("cut", "active", "sat"):                 # el modelo de clase, en continua
        pen.line(at(0, half), at(end, half), stroke=color)
        for spot, there, value in ((0, sub["form"] != "cut", sub.get("vbe", "")), (end, sub["form"] == "sat", sub.get("vce", ""))):
            top = at(spot, 0 if spot == 0 else -half)
            if there:
                a, b = (at(spot, half), top) if sub.get("p") else (top, at(spot, half))
                two("V", a, b, "", value)
            elif spot and sub["form"] == "active":
                a, b = (at(end, half), top) if sub.get("p") else (top, at(end, half))
                two("F", a, b, "β·I_B", sub["gain"])
            else:
                for x in (top, at(spot, half)):
                    pen.circle(*x, 3, color, 1.5, "card")
        return
    if sub["form"] == "T":
        pen.line(at(0, 0), at(end, 0), stroke=color)
        two("G", at(end, -half), at(end, 0), sub["gain"], sub["gm"])
        two("R", at(end, 0), at(end, half), "re", sub["r"])
        return
    two("G", at(end, -half), at(end, half), sub["gain"], sub["gm"])
    if sub["form"] == "pi":
        two("R", at(0, 0), at(0, half), "rπ", sub["r"])
    else:
        pen.circle(*at(4, 0), 3, color, 1.5, "card")
        pen.circle(*at(4, half), 3, color, 1.5, "card")
        pen.text(*at(4, half / 2 + 4), "vgs", 11.5, False, "secondary")
    pen.line(at(0 if sub["form"] == "pi" else 4, half), at(end, half), stroke=color)


def _inverted(part: Part, sketch: Sketch) -> bool:
    from academic_core.application.circuit_autolayout import _is_p
    return _is_p(part, sketch.extra)


def scene(sketch: Sketch, selected: str = "", nets_on: tuple = (), values: dict | None = None,
          grid: bool = False, style: str = "ansi", subs: dict | None = None, names: dict | None = None) -> dict:
    """``{"x", "y", "w", "h", "items": [...]}`` en píxeles. ``values`` añade la tensión a cada nodo;
    ``style`` es el símbolo de la resistencia: ``ansi`` (en zigzag) o ``iec`` (rectángulo).
    ``subs``: qué se dibuja en el sitio de cada pieza; ``names``: el rótulo que lleva, si no es su nombre."""
    pen, nets = _Pen(), Nets(sketch)
    values = values or {}
    pts = [q for p in sketch.parts for q in p.pins.values()] + [q for s in nets.segments for q in s]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    room = (7, 4) if grid else (4, 2)
    x0, y0 = min([0, *xs] if grid else xs or [0]) - 2, min([0, *ys] if grid else ys or [0]) - 2
    x1 = max([30 if grid and not xs else 8, *xs]) + room[0]
    y1 = max([13 if grid and not ys else 6, *ys]) + room[1]
    for p in sketch.parts:                                   # un valor largo a la derecha del todo se cortaría
        said = (subs or {}).get(p.ref, {})
        words = [(names or {}).get(p.ref, p.ref), value_text(p), f"{said.get('name', p.ref)} · {said.get('value', '')}" if said else "", said.get("gm", "")]
        x1 = max(x1, max(q[0] for q in p.pins.values()) + (30 + 6.2 * max(map(len, words))) / G) if p.two or said else x1
    for a, b in nets.segments:
        on = nets.at(a) in nets_on
        pen.line((a[0] * G, a[1] * G), (b[0] * G, b[1] * G), stroke="accent" if on else "ink", width=3 if on else 1.6)
    for x, y in sketch.grounds:
        X, Y = x * G, y * G
        pen.path(f"M{_n(X)} {_n(Y)}v10M{_n(X - 11)} {_n(Y + 10)}h22M{_n(X - 7)} {_n(Y + 15)}h14M{_n(X - 3)} {_n(Y + 20)}h6",
                 "accent" if "0" in nets_on else "ink", 1.6)
    for part in sketch.parts:
        on = part.ref == selected
        color, soft, value = "accent" if on else "ink", "accent_soft" if on else "", value_text(part)
        name = (names or {}).get(part.ref, part.ref)
        if part.ref in (subs or {}):
            _swapped(pen, part, subs[part.ref], color, soft, style)
        elif part.kind == "X":
            _block(pen, part, color, soft)
        elif part.two:
            _two(pen, part, color, soft or "card", name, value, style)
        else:
            inverted = _inverted(part, sketch)
            if part.kind in "QM":
                value = {"Q": ("NPN", "PNP"), "M": ("NMOS", "PMOS")}[part.kind][inverted]
            _three(pen, part, color, soft, inverted, value)
    for x, y in sketch.dots():
        pen.circle(x * G, y * G, 3.2, "ink", 0, "ink")
    shown = set()

    def tag(name: str, at: Point) -> None:
        shown.add(name)
        on, v = name in nets_on, values.get(name)
        fill, border, color = (("accent", "accent", "card") if on else ("info_bg", "border_control", "info_ink") if v is None
                               else ("success_bg", "border_control", "success_ink"))
        pen.chip(at[0] * G, at[1] * G - 27, name if v is None else f"{name} · {v}", fill, border, color)
    for name, p in sketch.labels:
        if not is_ground(name):
            tag(nets.at(p), p)
    if values or nets_on:
        for p in sorted(nets.points, key=lambda q: (q[1], q[0])):
            n = nets.at(p)
            if n and n != "0" and n not in shown and (values or n in nets_on):
                tag(n, p)
    return {"x": x0 * G, "y": y0 * G, "w": (x1 - x0) * G, "h": (y1 - y0) * G, "items": pen.out}


def svg(drawn: dict, colors: dict[str, str], font: str = "Inter, Arial, sans-serif") -> str:
    """El mismo dibujo como fichero SVG, con los colores dados."""
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{_n(drawn["x"])} {_n(drawn["y"])} {_n(drawn["w"])} {_n(drawn["h"])}" '
           f'width="{_n(drawn["w"])}" height="{_n(drawn["h"])}" font-family="{escape(font)}">']
    for i in drawn["items"]:
        if "d" in i:
            stroke = f'stroke="{colors[i["stroke"]]}" stroke-width="{i["w"]}"' if i["stroke"] else ""
            fill = colors[i["fill"]] if i["fill"] else "none"
            out.append(f'<path d="{i["d"]}" fill="{fill}" {stroke} stroke-linejoin="round" stroke-linecap="round"/>')
        else:
            anchor = {"left": "start", "right": "end"}.get(i["anchor"], "middle")
            weight = ' font-weight="600"' if i["bold"] else ""
            out.append(f'<text x="{_n(i["x"])}" y="{_n(i["y"])}" font-size="{i["size"]}"{weight} text-anchor="{anchor}" '
                       f'fill="{colors[i["color"]]}">{escape(i["t"])}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


def svg_sheet(rows: list[tuple[str, str, dict]], colors: dict[str, str], font: str = "Inter, Arial, sans-serif") -> str:
    """Varios dibujos en un solo SVG, uno debajo de otro: ``(título, explicación, dibujo)``."""
    wide = max([560, *(d["w"] for _t, _w, d in rows)]) + 40
    out, y = [], 20
    for title, why, drawn in rows:
        out.append(f'<text x="20" y="{_n(y + 16)}" font-size="16" font-weight="600" fill="{colors["ink"]}">{escape(title)}</text>')
        y += 24
        for line in textwrap.wrap(why, int(wide / 7)):
            out.append(f'<text x="20" y="{_n(y + 14)}" font-size="13" fill="{colors["secondary"]}">{escape(line)}</text>')
            y += 18
        out.append(svg(drawn, colors, font).replace("<svg ", f'<svg x="20" y="{_n(y)}" ', 1).strip())
        y += drawn["h"] + 24
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(wide)} {_n(y)}" width="{_n(wide)}" height="{_n(y)}" font-family="{escape(font)}">\n'
            f'<rect width="100%" height="100%" fill="{colors["card"]}"/>\n' + "\n".join(out) + "\n</svg>\n")


__all__ = ["G", "scene", "svg", "svg_sheet", "value_text"]
