# SPDX-License-Identifier: MIT
"""SVG consumers beyond Qt, Chromium and Cairo for SignalsLab (SIG-GAP-02,
2026-12-19):

* **Inkscape** (``inkscape --export-type=png``), the vector editor;
* **librsvg** (``rsvg-convert``), the GNOME renderer;
* **WebKit** (WebKitGTK 2.52, the engine of Safari; ``tools/signals_webkit_snapshot.py``
  under ``xvfb-run``), same magenta page as Firefox — WebKit, not Safari;
* **Firefox ESR** (Gecko, ``--headless --screenshot``), each SVG shown by an
  ``<img>`` at its *natural* size on a magenta page, so a wrong intrinsic
  size (the old mm-at-72-dpi defect) shows up as magenta or as overflow;
* **PDF**: the SVG converted to PDF by CairoSVG, Inkscape and librsvg, then
  rasterised by poppler (``pdftoppm``) and read back as text (``pdftotext``).

For the 18 exporters, in light and dark themes, every consumer must draw the
document at its declared size, without pure-black blocks (an unparsed paint
renders black), keeping the card colour beside every rectangular clip, and
agreeing with an independent engine pixel by pixel within a stated bound.
The PDFs must have a page of exactly ``width × 0.75`` pt and keep the text
as text. For the SVG written by «Exportar SVG…» for each of the 23 widget
types, every consumer must paint ≥ 95 % of the viewBox.

Each consumer is skipped (reported as skipped, never as evidence) when its
program is missing. None of these programs is a repository requirement; in
this container they were installed with apt (Inkscape 1.2.2, librsvg, poppler)
and Firefox ESR from Mozilla's tarball (``FIREFOX_BIN`` or
``/opt/ffesr/firefox/firefox``), WebKitGTK from apt. Not established: Safari
itself (macOS build/fonts), Illustrator,
LaTeX inclusion, physical printing.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from test_signals_svg_renderer_contract import CONSUMER_CASES

pytestmark = pytest.mark.slow

SVGNS = "{http://www.w3.org/2000/svg}"
MAGENTA = (255, 0, 255)
FIREFOX = os.environ.get("FIREFOX_BIN") or shutil.which("firefox") or "/opt/ffesr/firefox/firefox"


def _have(prog: str) -> bool:
    return bool(shutil.which(prog)) or (os.path.isabs(prog) and os.access(prog, os.X_OK))


def _need(*progs: str) -> None:
    missing = [p for p in progs if not _have(p)]
    if missing:
        pytest.skip(f"consumidor no instalado: {', '.join(missing)}")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=180, **kw)
    assert r.returncode == 0, f"{cmd[0]} falla: {r.stderr[-400:]}"
    return r


def _load(path: Path):
    from PySide6.QtGui import QImage

    img = QImage(str(path))
    assert not img.isNull(), f"imagen ilegible: {path}"
    return img


def _rgba(img, x, y):
    from PySide6.QtGui import QColor

    return QColor.fromRgba(img.pixel(int(x), int(y))).getRgb()


def _length_px(v: str) -> float:
    m = re.fullmatch(r"\s*([\d.]+)\s*(px|mm|pt)?\s*", v)
    assert m, v
    return float(m.group(1)) * {None: 1.0, "px": 1.0, "mm": 96 / 25.4, "pt": 96 / 72}[m.group(2)]


def _size(svg: str):
    """Declared size in CSS px (96 per inch); QSvgGenerator writes mm."""
    root = ET.fromstring(svg)
    return round(_length_px(root.get("width"))), round(_length_px(root.get("height")))


def _texts(svg: str):
    root = ET.fromstring(svg)
    out = []
    for t in root.iter(f"{SVGNS}text"):
        s = "".join(t.itertext()).strip()
        if re.search(r"[A-Za-zÁÉÍÓÚáéíóúñ]{3,}", s):
            out.append(s)
    return out


# ---------------------------------------------------------------- rasterisers
def _inkscape_png(svg: str, tmp: Path):
    src, out = tmp / "in.svg", tmp / "ink.png"
    src.write_text(svg, encoding="utf-8")
    _run(["inkscape", str(src), "--export-type=png", f"--export-filename={out}"])
    return _load(out)


def _rsvg_png(svg: str, tmp: Path):
    src, out = tmp / "in.svg", tmp / "rsvg.png"
    src.write_text(svg, encoding="utf-8")
    _run(["rsvg-convert", "-f", "png", "-o", str(out), str(src)])
    return _load(out)


def _pdf(svg: str, tmp: Path, producer: str) -> Path:
    src, out = tmp / "in.svg", tmp / f"{producer}.pdf"
    src.write_text(svg, encoding="utf-8")
    if producer == "cairosvg":
        cairosvg = pytest.importorskip("cairosvg")
        cairosvg.svg2pdf(bytestring=svg.encode("utf-8"), write_to=str(out))
    elif producer == "inkscape":
        _run(["inkscape", str(src), "--export-type=pdf", f"--export-filename={out}"])
    else:
        _run(["rsvg-convert", "-f", "pdf", "-o", str(out), str(src)])
    return out


def _pdf_page_pts(pdf: Path):
    info = _run(["pdfinfo", str(pdf)]).stdout
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+) pts", info)
    assert m, info
    return float(m.group(1)), float(m.group(2))


def _pdf_png(pdf: Path):
    stem = pdf.with_suffix("")
    _run(["pdftoppm", "-png", "-r", "96", "-singlefile", str(pdf), str(stem)])
    return _load(stem.with_suffix(".png"))


_WEBKIT_TOOL = Path(__file__).resolve().parents[1] / "tools" / "signals_webkit_snapshot.py"


def _webkit_python():
    """A system Python with the WebKit2 4.1 gi bindings, or None."""
    for py in ("/usr/bin/python3.12", "/usr/bin/python3"):
        if os.access(py, os.X_OK):
            r = subprocess.run([py, "-c", "import gi; gi.require_version('WebKit2', '4.1'); "
                                "from gi.repository import WebKit2"], capture_output=True, timeout=60)
            if r.returncode == 0:
                return py
    return None


def _firefox_sheet(docs: dict[str, str], tmp: Path, engine: str = "firefox"):
    """One browser screenshot holding every SVG at its natural size: headless
    Firefox (Gecko) or WebKitGTK (WebKit, Safari's engine; under xvfb-run).

    Returns {name: (image, x, y)} with the top-left corner of each <img>."""
    gap, width = 24, 0
    y, place, parts = gap, {}, []
    for i, (name, svg) in enumerate(docs.items()):
        w, h = _size(svg)
        f = tmp / f"d{i}.svg"
        f.write_text(svg, encoding="utf-8")
        place[name] = (gap, y)
        parts.append(f'<img src="{f.name}" style="position:absolute;left:{gap}px;top:{y}px">')
        y += h + gap
        width = max(width, w + 2 * gap)
    page = tmp / "sheet.html"
    page.write_text("<!DOCTYPE html><html><body style='margin:0;background:#ff00ff;"
                    f"width:{width}px;height:{y}px'>{''.join(parts)}</body></html>", encoding="utf-8")
    shot = tmp / "sheet.png"
    if engine == "webkit":
        cmd = [_webkit_python(), str(_WEBKIT_TOOL), str(page), str(shot), str(width), str(y)]
        if not os.environ.get("DISPLAY"):
            cmd = ["xvfb-run", "-a", "-s", "-screen 0 1600x1200x24"] + cmd
        _run(cmd)
    else:
        prof = tmp / "ffprofile"
        prof.mkdir(exist_ok=True)
        _run([FIREFOX, "--headless", "--no-remote", "--profile", str(prof), f"--window-size={width},{y}",
              "--screenshot", str(shot), page.as_uri()], env={**os.environ, "MOZ_DISABLE_CONTENT_SANDBOX": "1"})
    img = _load(shot)
    return {name: (img, x0, y0) for name, (x0, y0) in place.items()}


# ---------------------------------------------------------------- documents
def _themed_docs(mode: str):
    from PySide6.QtCore import QSettings

    from academic_core.ui import theme as T

    old = T.ORG
    T.ORG = f"AcademicCore-prueba-{uuid.uuid4().hex}"
    st = QSettings(T.ORG, T.APP)
    try:
        st.setValue(T.APPEARANCE_KEY, mode)
        card = T.current_tokens().card
        docs = {name: CONSUMER_CASES[name]() for name in sorted(CONSUMER_CASES)}
    finally:
        st.clear()
        st.sync()
        T.ORG = old
    return docs, card


@pytest.fixture(scope="module", params=["light", "dark"])
def themed(request, qapp):
    docs, card = _themed_docs(request.param)
    return request.param, docs, card


@pytest.fixture(scope="module")
def ff_sheets(tmp_path_factory, qapp):
    cache = {}

    def get(mode, docs, engine="firefox"):
        if (mode, engine) not in cache:
            cache[(mode, engine)] = _firefox_sheet(docs, tmp_path_factory.mktemp(f"{engine}-{mode}"), engine)
        return cache[(mode, engine)]

    return get


def _rect_clips(svg: str):
    root = ET.fromstring(svg)
    return [(cp.get("id"), float(r.get("x")), float(r.get("y")), float(r.get("width")), float(r.get("height")))
            for cp in root.iter(f"{SVGNS}clipPath") for r in cp if r.tag == f"{SVGNS}rect"]


class _View:
    """Pixel view of a document inside a (possibly larger) raster."""

    def __init__(self, img, x0=0, y0=0):
        self.img, self.x0, self.y0 = img, x0, y0

    def rgba(self, x, y):
        return _rgba(self.img, self.x0 + x, self.y0 + y)

    def rgb(self, x, y):
        return self.rgba(x, y)[:3]


def _check_document(view: _View, svg: str, card_hex: str, label: str):
    from PySide6.QtGui import QColor

    w, h = _size(svg)
    colours = {view.rgb(x, y) for x in range(0, w, 6) for y in range(0, h, 6)}
    assert len(colours) > 4, f"{label}: no dibuja"
    black = sum(1 for x in range(0, w, 2) for y in range(0, h, 2) if view.rgb(x, y) == (0, 0, 0))
    assert black / ((w // 2 + 1) * (h // 2 + 1)) < 0.002, f"{label}: bloques negro puro"
    card = QColor(card_hex).getRgb()[:3]
    for cid, cx, cy, cw, ch in _rect_clips(svg):
        for x in (3, w - 4):
            if cx <= x <= cx + cw:
                continue
            bad = [y for y in range(int(cy) + 2, int(cy + ch) - 2, 2)
                   if max(abs(a - b) for a, b in zip(view.rgb(x, y), card)) > 8]
            assert not bad, f"{label}: datos fuera del recorte '{cid}' en x={x}, y={bad[:3]}"


def _reference(svg: str, tmp: Path):
    """Independent engine for the pixel agreement check: CairoSVG if present,
    else librsvg. Never the consumer under test."""
    try:
        import cairosvg  # noqa: F401
    except ImportError:
        _need("rsvg-convert")
        return "rsvg", _View(_rsvg_png(svg, tmp))
    from PySide6.QtGui import QImage

    img = QImage()
    assert img.loadFromData(cairosvg.svg2png(bytestring=svg.encode("utf-8")), "PNG")
    return "cairo", _View(img)


# Engines antialias text and strokes differently and fall back to different
# fonts, so a whole-image pixel tolerance cannot tell a 1-3 px geometry shift
# (thin strokes on flat cards) from antialiasing. Two checks instead:
#   1. geometry: the 2-D shift that best aligns the consumer's raster with the
#      reference engine's, searched over ±SHIFT_RANGE px, must be (0, 0);
#      the negative control shows a 1 px move is found;
#   2. gross differences: fewer than AGREE_FRAC of the sampled pixels may
#      differ by more than AGREE_DIFF in some channel (measured worst case
#      over 36 documents × 5 consumers on 2026-12-19: 2.2 %, spectrogram in
#      PDF, where the image cells are resampled).
AGREE_DIFF, AGREE_FRAC, SHIFT_RANGE = 96, 0.04, 3


def _arrays(v: _View, w: int, h: int):
    import numpy as np

    from PySide6.QtGui import QImage

    img = v.img.convertToFormat(QImage.Format.Format_RGBA8888)
    buf = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(img.height(), img.bytesPerLine())
    rgba = buf[:, : img.width() * 4].reshape(img.height(), img.width(), 4)
    rgba = rgba[v.y0:v.y0 + h, v.x0:v.x0 + w].astype(np.int32)
    return rgba[..., :3], rgba[..., 3] == 255


def _agreement(a: _View, b: _View, w: int, h: int) -> float:
    import numpy as np

    ca, ma = _arrays(a, w, h)
    cb, mb = _arrays(b, w, h)
    m = ma & mb   # transparent rounded-card corners are not compared
    m[:2, :] = m[-2:, :] = False
    m[:, :2] = m[:, -2:] = False
    bad = (np.abs(ca - cb).max(axis=2) > AGREE_DIFF) & m
    return float(bad.sum()) / float(m.sum())


def _best_shift(a: _View, b: _View, w: int, h: int):
    """(dx, dy) minimising mean |L_b(x, y) − L_a(x+dx, y+dy)|; ties go to the
    smaller shift so a flat image gives (0, 0)."""
    import numpy as np

    ca, ma = _arrays(a, w, h)
    cb, mb = _arrays(b, w, h)
    la, lb = ca.mean(axis=2), cb.mean(axis=2)
    r = SHIFT_RANGE
    core = (slice(r, h - r), slice(r, w - r))
    best = None
    for dx, dy in sorted(((i, j) for i in range(-r, r + 1) for j in range(-r, r + 1)),
                         key=lambda s: abs(s[0]) + abs(s[1])):
        sa = (slice(r + dy, h - r + dy), slice(r + dx, w - r + dx))
        m = mb[core] & ma[sa]
        err = float(np.abs(lb[core] - la[sa])[m].mean())
        if best is None or err < best[0] - 1e-9:
            best = (err, (dx, dy))
    return best[1]


def _view_for(consumer, svg, name, mode, tmp, ff_sheets, docs):
    if consumer == "inkscape":
        _need("inkscape")
        return _View(_inkscape_png(svg, tmp))
    if consumer == "rsvg":
        _need("rsvg-convert")
        return _View(_rsvg_png(svg, tmp))
    if consumer == "firefox":
        _need(FIREFOX)
        img, x0, y0 = ff_sheets(mode, docs)[name]
        return _View(img, x0, y0)
    if consumer == "webkit":
        _need_webkit()
        img, x0, y0 = ff_sheets(mode, docs, "webkit")[name]
        return _View(img, x0, y0)
    producer = consumer.split("-")[1]
    _need("pdftoppm", "pdfinfo", "pdftotext")
    if producer == "inkscape":
        _need("inkscape")
    if producer == "rsvg":
        _need("rsvg-convert")
    pdf = _pdf(svg, tmp, producer)
    w, h = _size(svg)
    pw, ph = _pdf_page_pts(pdf)
    assert abs(pw - 0.75 * w) <= 0.5 and abs(ph - 0.75 * h) <= 0.5, \
        f"{name}/{consumer}: página {pw}×{ph} pt, se esperaba {0.75 * w}×{0.75 * h}"
    # Compared on ASCII letters and digits: Inkscape's PDF (cairo 1.18, mixed
    # WinAnsi/CID subsets) draws every glyph but pdftotext loses some
    # punctuation such as «(» and «-»; that is extraction, not drawing.
    alnum = lambda s: re.sub(r"[^A-Za-z0-9]", "", s)
    text = alnum(_run(["pdftotext", "-raw", str(pdf), "-"]).stdout)
    words = [t for t in _texts(svg)]
    kept = [t for t in words if alnum(t) in text]
    assert not words or len(kept) / len(words) >= 0.8, \
        f"{name}/{consumer}: el PDF no conserva el texto como texto ({len(kept)}/{len(words)})"
    return _View(_pdf_png(pdf))


def _need_webkit():
    if _webkit_python() is None:
        pytest.skip("consumidor no instalado: WebKitGTK (gir1.2-webkit2-4.1, python3-gi)")
    if not os.environ.get("DISPLAY"):
        _need("xvfb-run")


CONSUMERS = ["inkscape", "rsvg", "firefox", "webkit", "pdf-cairosvg", "pdf-inkscape", "pdf-rsvg"]


@pytest.mark.parametrize("consumer", CONSUMERS)
@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_external_consumer_draws_exporter(themed, ff_sheets, tmp_path, consumer, name):
    mode, docs, card = themed
    svg = docs[name]
    label = f"{name}/{mode}/{consumer}"
    view = _view_for(consumer, svg, name, mode, tmp_path, ff_sheets, docs)
    w, h = _size(svg)
    if view.x0 == 0 and view.y0 == 0:
        assert (view.img.width(), view.img.height()) == (w, h), \
            f"{label}: raster {view.img.width()}×{view.img.height()}, se esperaba {w}×{h}"
    else:
        # natural size in Firefox: the page shows magenta right after the
        # document and the document's own corners are not magenta
        assert view.rgb(w + 6, h // 2) == MAGENTA and view.rgb(w // 2, h + 6) == MAGENTA, \
            f"{label}: el tamaño intrínseco no es {w}×{h}"
        assert view.rgb(w - 6, h // 2) != MAGENTA and view.rgb(w // 2, h - 6) != MAGENTA, \
            f"{label}: el documento no llega a {w}×{h}"
    _check_document(view, svg, card, label)
    ref_name, ref = _reference(svg, tmp_path)
    if not (consumer == "pdf-cairosvg" and ref_name == "cairo"):
        frac = _agreement(view, ref, w, h)
        assert frac < AGREE_FRAC, f"{label}: {frac:.1%} de píxeles distintos frente a {ref_name}"
        shift = _best_shift(ref, view, w, h)
        assert shift == (0, 0), f"{label}: geometría desplazada {shift} px frente a {ref_name}"


@pytest.mark.parametrize("name", ["stem", "bode", "smith"])
@pytest.mark.parametrize("dx,dy", [(0, 1), (1, 0), (-2, 2)])
def test_negative_control_geometry_check_finds_a_moved_document(qapp, tmp_path, name, dx, dy):
    """The geometry check must report a document moved by 1-2 px, in the
    sparse plots where the pixel-fraction bound cannot see it."""
    _need("rsvg-convert")
    pytest.importorskip("cairosvg")
    docs, _ = _themed_docs("dark")
    svg = docs[name]
    end = svg.index(">", svg.index("<svg")) + 1
    moved = svg[:end] + f'<g transform="translate({dx},{dy})">' + svg[end:].replace("</svg>", "</g></svg>")
    w, h = _size(svg)
    _, ref = _reference(svg, tmp_path)
    assert _best_shift(ref, _View(_rsvg_png(svg, tmp_path)), w, h) == (0, 0)
    assert _best_shift(ref, _View(_rsvg_png(moved, tmp_path)), w, h) == (-dx, -dy)


@pytest.fixture(scope="module")
def ui_svgs(qapp):
    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.signals_lab import SignalsLabPanel

    from PySide6.QtWidgets import QApplication, QStackedWidget

    # Shown at a real window size and with every tab (and inner graph tab)
    # visited, so each plot is exported at the geometry the user sees; an
    # unshown panel squeezes some plots to ~260 px, where long titles overflow
    # the widget (their legibility at small sizes is covered by the widget
    # audit, not here).
    panel = SignalsLabPanel()
    panel.resize(1400, 900)
    panel.show()
    panel._run_convolution()
    panel._run_radar_detection()
    out = {}
    for w in panel.svg_export_widgets:
        name = type(w).__name__
        if name in out:
            continue
        chain = [w]
        while chain[-1].parentWidget() is not None:
            chain.append(chain[-1].parentWidget())
        for child, parent in reversed(list(zip(chain, chain[1:]))):
            if isinstance(parent, QStackedWidget):   # tab pages and ListStack pages
                parent.setCurrentWidget(child)
                QApplication.processEvents()
        assert w.isVisible(), name
        out[name] = widget_to_svg(w)
    panel.hide()
    assert len(out) == 23
    return out


@pytest.mark.parametrize("consumer", CONSUMERS)
def test_external_consumer_draws_every_ui_exported_widget(ui_svgs, tmp_path_factory, consumer):
    tmp = tmp_path_factory.mktemp(consumer)
    sheet = None
    if consumer in ("firefox", "webkit"):
        _need(FIREFOX) if consumer == "firefox" else _need_webkit()
        sheet = _firefox_sheet(ui_svgs, tmp, consumer)
    for name, svg in ui_svgs.items():
        w, h = _size(svg)
        vb = [float(v) for v in ET.fromstring(svg).get("viewBox").split()]
        assert (w, h) == (round(vb[2]), round(vb[3])), f"{name}: tamaño declarado ≠ viewBox"
        sub = tmp / name
        sub.mkdir()
        if sheet is not None:
            img, x0, y0 = sheet[name]
            view = _View(img, x0, y0)
            pts = [view.rgb(x, y) for x in range(0, w, 6) for y in range(0, h, 6)]
            painted = sum(1 for c in pts if c != MAGENTA) / len(pts)
            assert view.rgb(w + 6, h // 2) == MAGENTA, f"{name}/{consumer}: más ancho que {w}"
        else:
            view = _view_for(consumer, svg, name, "light", sub, None, None)
            assert (view.img.width(), view.img.height()) == (w, h), f"{name}/{consumer}: tamaño"
            pts = [view.rgba(x, y) for x in range(0, w, 6) for y in range(0, h, 6)]
            painted = sum(1 for c in pts if c[3] == 255) / len(pts)
            pts = [c[:3] for c in pts]
        assert len(set(pts)) > 4, f"{name}/{consumer}: no dibuja"
        assert painted > 0.95, f"{name}/{consumer}: {1 - painted:.0%} sin pintar"


LATEX_PREAMBLE = r"""\documentclass{article}
\usepackage{graphicx}
\newsavebox\fig
\newcommand\figpage[1]{\savebox\fig{\includegraphics{#1}}%
  \pdfpagewidth=\wd\fig \pdfpageheight=\ht\fig
  \shipout\vbox{\kern-1in\hbox{\kern-1in\usebox\fig}}}
\begin{document}
"""


@pytest.mark.parametrize("producer", ["cairosvg", "inkscape", "rsvg"])
def test_latex_includes_every_exporter_pdf_unchanged(themed, tmp_path, producer):
    """LaTeX inclusion: the 18 exporters' PDFs go into one pdfLaTeX document
    with \\includegraphics at natural size, one figure per page whose size is
    the figure's. Each page must keep the figure's size (TeX's sp rounding:
    ±0.01 pt) and rasterise like the PDF it includes at 384 dpi (same size, alignment
    (0, 0), < 0.5 % of pixels differing by more than 96)."""
    _need("pdflatex", "pdftoppm", "pdfinfo")
    if producer == "inkscape":
        _need("inkscape")
    if producer == "rsvg":
        _need("rsvg-convert")
    mode, docs, _ = themed
    names = sorted(docs)
    body = []
    for i, name in enumerate(names):
        sub = tmp_path / f"f{i}"
        sub.mkdir()
        pdf = _pdf(docs[name], sub, producer)
        target = tmp_path / f"fig{i}.pdf"
        target.write_bytes(pdf.read_bytes())
        body.append(rf"\figpage{{fig{i}.pdf}}")
    tex = tmp_path / "doc.tex"
    tex.write_text(LATEX_PREAMBLE + "\n".join(body) + "\n\\end{document}\n", encoding="utf-8")
    _run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", tex.name], cwd=tmp_path)
    out = tmp_path / "doc.pdf"
    info = _run(["pdfinfo", "-f", "1", "-l", str(len(names)), str(out)]).stdout
    assert re.search(r"Pages:\s+(\d+)", info).group(1) == str(len(names))
    sizes = [(float(a), float(b)) for a, b in re.findall(r"Page\s+\d+ size:\s+([\d.]+) x ([\d.]+) pts", info)]
    assert len(sizes) == len(names), info
    for i, name in enumerate(names):
        label = f"{name}/{mode}/latex-{producer}"
        src = tmp_path / f"fig{i}.pdf"
        sw, sh = _pdf_page_pts(src)
        assert abs(sizes[i][0] - sw) <= 0.01 and abs(sizes[i][1] - sh) <= 0.01, f"{label}: {sizes[i]} ≠ {(sw, sh)}"
        # compared at 384 dpi (×4): at 96 dpi TeX's 0.001 pt shorter page
        # flips poppler's pixel snapping by one row, a quantisation artefact
        # (measured: shift 0 at 384 dpi); ×4 bounds the real offset below
        # 0.5 px at 384 dpi ≈ 0.03 mm.
        stem, lone = tmp_path / f"page{i}", tmp_path / f"alone{i}"
        _run(["pdftoppm", "-png", "-r", "384", "-f", str(i + 1), "-l", str(i + 1), "-singlefile", str(out), str(stem)])
        _run(["pdftoppm", "-png", "-r", "384", "-singlefile", str(src), str(lone)])
        page, alone = _View(_load(stem.with_suffix(".png"))), _View(_load(lone.with_suffix(".png")))
        w, h = (4 * v for v in _size(docs[name]))
        assert (page.img.width(), page.img.height()) == (w, h), label
        assert _best_shift(alone, page, w, h) == (0, 0), label
        frac = _agreement(page, alone, w, h)
        assert frac < 0.005, f"{label}: {frac:.2%} distinto del PDF incluido"


PRINT_QUEUE = os.environ.get("SIGNALS_PRINT_QUEUE", "SignalsPDF")
PRINT_OUT = Path(os.environ.get("SIGNALS_PRINT_OUT", "/var/spool/cups-pdf/out"))


def _need_print_queue():
    _need("lp", "lpstat", "pdftoppm", "pdfinfo", "pdftotext", "rsvg-convert")
    r = subprocess.run(["lpstat", "-p", PRINT_QUEUE], capture_output=True, text=True, timeout=30)
    if r.returncode != 0 or "enabled" not in r.stdout or not PRINT_OUT.is_dir():
        pytest.skip(f"cola de impresión virtual '{PRINT_QUEUE}' (cups-pdf) no configurada")


def _print_to_pdf(pdf: Path, title: str) -> Path:
    for old in PRINT_OUT.glob(f"{title}*.pdf"):
        old.unlink()
    _run(["lp", "-d", PRINT_QUEUE, "-t", title, "-o", "fit-to-page", str(pdf)])
    import time

    for _ in range(120):
        hits = sorted(PRINT_OUT.glob(f"*{title}*.pdf"))
        if hits and hits[0].stat().st_size > 0:
            time.sleep(0.3)
            return hits[0]
        time.sleep(0.25)
    raise AssertionError(f"la cola {PRINT_QUEUE} no produjo el PDF de '{title}'")


def _content_bbox(img, paper_rgb=(255, 255, 255), thr=12):
    import numpy as np

    c, _ = _arrays(_View(img), img.width(), img.height())
    ink = np.abs(c - np.array(paper_rgb)).max(axis=2) > thr
    ys, xs = np.nonzero(ink)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def _printed_view(page, alone, w: int, h: int, label: str):
    """Crop the printed figure, turn it back if fit-to-page rotated it, scale
    it to the document size and return (gross-difference fraction, view)."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTransform

    x0, y0, x1, y1 = _content_bbox(page)
    crop = page.copy(x0, y0, x1 - x0, y1 - y0)
    candidates = [crop]
    if (crop.width() > crop.height()) != (w > h):
        candidates = [crop.transformed(QTransform().rotate(a)) for a in (90, -90)]
    best = None
    for c in candidates:
        pw, ph = c.width(), c.height()
        assert abs(pw / ph - w / h) / (w / h) < 0.01, f"{label}: proporción {(pw, ph)} vs {w}×{h}"
        v = _View(c.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
        f = _agreement(v, _View(alone), w, h)
        if best is None or f < best[0]:
            best = (f, v)
    return best


def test_print_path_cups_keeps_every_exporter_figure(themed, tmp_path):
    """Print path short of paper: each exporter's PDF (librsvg) is sent with
    ``lp -o fit-to-page`` to a CUPS virtual printer (cups-pdf → Ghostscript).
    The printed job must be one A4 page whose printed figure (turned back
    if fit-to-page rotated a landscape figure) keeps the aspect ratio (±1 %), whose content, cropped and scaled back,
    aligns with the PDF that was sent (2-D shift (0, 0), < 6 % gross pixel
    differences after the double resampling; text is compared as drawn
    glyphs: the CUPS filter chain converts it to outlines, as printing may).
    Not established: a physical printer, paper, ink or a printer's own
    rasteriser."""
    _need_print_queue()
    mode, docs, _ = themed
    for name in sorted(docs):
        label = f"{name}/{mode}/impresión"
        sub = tmp_path / name
        sub.mkdir()
        sent = _pdf(docs[name], sub, "rsvg")
        printed = _print_to_pdf(sent, f"sig-{mode}-{name}-{uuid.uuid4().hex[:6]}")
        info = _run(["pdfinfo", str(printed)]).stdout
        assert re.search(r"Pages:\s+1\b", info), f"{label}: {info}"
        assert "595 x 842" in info, f"{label}: no es A4: {info}"
        stem = sub / "printed"
        _run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(printed), str(stem)])
        page = _load(stem.with_suffix(".png"))
        w, h = _size(docs[name])
        alone = _pdf_png(sent)
        frac, view = _printed_view(page, alone, w, h, label)
        assert _best_shift(_View(alone), view, w, h) == (0, 0), label
        assert frac < 0.06, f"{label}: {frac:.1%} distinto tras imprimir"


def test_negative_control_print_check_finds_a_moved_figure(qapp, tmp_path):
    """The print comparison must report a figure moved by 2 px."""
    _need_print_queue()
    docs, _ = _themed_docs("light")
    svg = docs["bode"]
    end = svg.index(">", svg.index("<svg")) + 1
    moved = svg[:end] + '<g transform="translate(2,0)">' + svg[end:].replace("</svg>", "</g></svg>")
    (tmp_path / "m").mkdir()
    sent = _pdf(svg, tmp_path, "rsvg")
    printed = _print_to_pdf(sent, f"sig-neg-{uuid.uuid4().hex[:6]}")
    stem = tmp_path / "printed"
    _run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(printed), str(stem)])
    page = _load(stem.with_suffix(".png"))
    w, h = _size(svg)
    alone = _pdf_png(sent)
    _, view = _printed_view(page, alone, w, h, "bode")
    assert _best_shift(_View(alone), view, w, h) == (0, 0)
    assert _best_shift(_View(_pdf_png(_pdf(moved, tmp_path / "m", "rsvg"))), view, w, h) == (2, 0)

