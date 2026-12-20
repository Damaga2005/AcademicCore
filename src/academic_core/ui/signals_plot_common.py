"""Utilidades comunes de dibujo para los widgets de SignalsLab (tokens, color)."""
from __future__ import annotations
from PySide6.QtGui import (
    QColor,
)
from academic_core.ui.theme import live as _C

# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def _tok(name: str, alpha: float | int | None = None) -> QColor:
    """A colour from the live theme tokens (spec §7.11, D11), optionally translucent.

    Read at draw time, so the plots follow the light/dark switch. ``name`` is a ``Tokens``
    field or ``seriesN``; ``alpha`` is 0-255 and is clamped.
    """
    c = QColor(getattr(_C, name))
    if alpha is not None:
        c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _rgba(name: str, alpha: float) -> str:
    """CSS/SVG ``rgba(...)`` of a theme token with opacity ``alpha`` (0-1)."""
    c = QColor(getattr(_C, name))
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha:g})"


def _rgb_inferno(val: float):
    """Continuous RGB (floats, 0..255) of the thermal map; see ``_colormap_inferno``."""
    v = max(0.0, min(1.0, val))
    if v < 0.25:
        t = v / 0.25
        return (15 + 40 * t, 10 + 20 * t, 50 + 120 * t)
    elif v < 0.5:
        t = (v - 0.25) / 0.25
        return (55 + 130 * t, 30 + 30 * t, 170 - 70 * t)
    elif v < 0.75:
        t = (v - 0.5) / 0.25
        return (185 + 50 * t, 60 + 80 * t, 100 - 80 * t)
    else:
        t = (v - 0.75) / 0.25
        return (235 + 20 * t, 140 + 100 * t, 20 + 180 * t)


def _colormap_inferno(val: float) -> QColor:
    """Perceptual thermal colormap (val in [0.0, 1.0])."""
    return QColor(*(int(c) for c in _rgb_inferno(val)))


def _srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 255.0 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055)



# Selectable spectrogram colour maps (SIG-GAP-01 §19.2 "alternativas de
# color", 2026-12-18).  Each map takes v in [0, 1] and returns a QColor; its
# continuous form has relative luminance increasing monotonically with v
# (checked by tests; the 8-bit output may dip by less than its own rounding
# error), so the
# heat map stays readable in grey-scale prints and for colour-vision
# deficiencies.  "inferno" is the pre-existing hand-tuned thermal ramp
# (unchanged); "viridis" is matplotlib's 256-entry viridis table (van der Walt
# & Smith, released CC0 / public domain), looked up as matplotlib does
# (index = int(v·256), clipped to 255) and rounded to 8 bits; "grises" is a linear
# grey ramp.  (Before 2026-12-19 viridis was a 5-anchor approximation.)
#: matplotlib's viridis table as floats with 6 decimals (as published), one
#: entry = three 6-digit fractions r, g, b (×1e-6)
_VIRIDIS_DIGITS = (
    "267004004874329415268510009605335427269944014625341379271305019942347269272594025563353093273809031497358853"
    "274952037752364543276022044167370164277018050344375715277941056324381191278791062145386592279566067836391917"
    "280267073417397163280894078907402329281446084320407414281924089666412415282327094955417331282656100196422160"
    "282910105393426902283091110553431554283197115680436115283229120777440584283187125848444960283072130895449241"
    "282884135920453427282623140926457517282290145912461510281887150881465405281412155834469201280868160771472899"
    "280255165693476498279574170599479997278826175490483397278012180367486697277134185228489898276194190074493001"
    "275191194905496005274128199721498911273006204520501721271828209303504434270595214069507052269308218818509577"
    "267968223549512008266580228262514349265145232956516599263663237631518762262138242286520837260571246922522828"
    "258965251537524736257322256130526563255645260703528312253935265254529983252194269783531579250425274290533103"
    "248629278775534556246811283237535941244972287675537260243113292092538516241237296485539709239346300855540844"
    "237441305202541921235526309527542944233603313828543914231674318106544834229739322361545706227802326594546532"
    "225863330805547314223925334994548053221989339161548752220057343307549413218130347432550038216210351535550627"
    "214298355619551184212395359683551710210503363727552206208623367752552675206756371758553117204903375746553533"
    "203063379716553925201239383670554294199430387607554642197636391528554969195860395433555276194100399323555565"
    "192357403199555836190631407061556089188923410910556326187231414746556547185556418570556753183898422383556944"
    "182256426184557120180629429975557282179019433756557430177423437527557565175841441290557685174274445044557792"
    "172719448791557885171176452530557965169646456262558030168126459988558082166617463708558119165117467423558141"
    "163625471133558148162142474838558140160665478540558115159194482237558073157729485932558013156270489624557936"
    "154815493313557840153364497000557724151918500685557587150476504369557430149039508051557250147607511733557049"
    "146180515413556823144759519093556572143343522773556295141935526453555991140536530132555659139147533812555298"
    "137770537492554906136408541173554483135066544853554029133743548535553541132444552216553018131172555899552459"
    "129933559582551864128729563265551229127568566949550556126453570633549841125394574318549086124395578002548287"
    "123463581687547445122606585371546557121831589055545623121148592739544641120565596422543611120092600104542530"
    "119738603785541400119512607464540218119423611141538982119483614817537692119699618490536347120081622161534946"
    "120638625828533488121380629492531973122312633153530398123444636809528763124780640461527068126326644107525311"
    "128087647749523491130067651384521608132268655014519661134692658636517649137339662252515571140210665859513427"
    "143303669459511215146616673050508936150148676631506589153894680203504172157851683765501686162016687316499129"
    "166383690856496502170948694384493803175707697900491033180653701402488189185783704891485273191090708366482284"
    "196571711827479221202219715272476084208030718701472873214000722114469588220124725509466226226397728888462789"
    "232815732247459277239374735588455688246070738910452024252899742211448284259857745492444467266941748751440573"
    "274149751988436601281477755203432552288921758394428426296479761561424223304148764704419943311925767822415586"
    "319809770914411152327796773980406640335885777018402049344074780029397381352360783011392636360741785964387814"
    "369214788888382914377779791781377939386433794644372886395174797475367757404001800275362552412913803041357269"
    "421908805774351910430983808473346476440137811138340967449368813768335384458674816363329727468053818921323998"
    "477504821444318195487026823929312321496615826376306377506271828786300362515992831158294279525776833491288127"
    "535621835785281908545524838039275626555484840254269281565498842430262877575563844566256415585678846661249897"
    "595839848717243329606045850733236712616293852709230052626579854645223353636902856542216620647257858400209861"
    "657642860219203082668054861999196293678489863742189503688944865448182725699415867117175971709898868751169257"
    "720391870350162603730889871916156029741388873449149561751884874951143228762373876424137064772852877868131109"
    "783315879285125405793760880678120005804182882046114965814576883393110347824940884720106217835270886029102646"
    "845561887322099702855810888601097452866013889868095953876168891125095250886271892374095374896320893616096335"
    "906311894855098125916242896091100717926106897330104071935904898570108131945636899815112838955300901065118128"
    "964894902323123941974417903590130215983868904867136897993248906157143936"
)
_VIRIDIS_F = tuple(tuple(int(_VIRIDIS_DIGITS[18 * i + 6 * c: 18 * i + 6 * c + 6]) * 1e-6 for c in range(3))
                   for i in range(256))
#: 8-bit table (what matplotlib returns, rounded)
_VIRIDIS = tuple(tuple(int(round(x * 255)) for x in rgb) for rgb in _VIRIDIS_F)


def _rgb_viridis(val: float):
    """Continuous form: linear interpolation *in linear light* between the
    float entries, so relative luminance is monotonic (the float table's
    luminance increases at every step; the 8-bit table's does not quite).
    Entry i sits at the centre of matplotlib's lookup cell, v = (i + ½)/256."""
    x = max(0.0, min(255.0, float(val) * 256.0 - 0.5))
    i = min(254, int(x))
    t = x - i
    a, b = _VIRIDIS_F[i], _VIRIDIS_F[i + 1]
    out = []
    for ca, cb in zip(a, b):
        la, lb = _srgb_to_linear(ca * 255.0), _srgb_to_linear(cb * 255.0)
        out.append(_linear_to_srgb(la + (lb - la) * t))
    return tuple(out)


def _colormap_viridis(val: float) -> QColor:
    """matplotlib viridis (val in [0.0, 1.0]), same lookup rule as matplotlib."""
    v = max(0.0, min(1.0, float(val)))
    return QColor(*_VIRIDIS[min(255, int(v * 256))])


def _rgb_grey(val: float):
    g = 255.0 * max(0.0, min(1.0, val))
    return (g, g, g)


def _colormap_grey(val: float) -> QColor:
    """Linear grey ramp, black (0) to white (1)."""
    return QColor(*(int(round(c)) for c in _rgb_grey(val)))


# key -> (display label, QColor map, continuous float-RGB map)
SPECTROGRAM_COLORMAPS = {
    "inferno": ("Inferno", _colormap_inferno),
    "viridis": ("Viridis", _colormap_viridis),
    "grises": ("Grises", _colormap_grey),
}
SPECTROGRAM_COLORMAPS_CONTINUOUS = {
    "inferno": _rgb_inferno,
    "viridis": _rgb_viridis,
    "grises": _rgb_grey,
}


def spectrogram_colormap(name: str):
    """Return ``(display_label, fn)`` for a colour-map key; ValueError if unknown."""
    try:
        return SPECTROGRAM_COLORMAPS[name]
    except KeyError:
        raise ValueError(
            f"mapa de color desconocido {name!r}; opciones: {sorted(SPECTROGRAM_COLORMAPS)}"
        ) from None




# ---------------------------------------------------------------------------
# SVG export helpers (SIG-GAP-02, 2026-12-18)
# ---------------------------------------------------------------------------
# Shared by every ``export_*_svg`` of SignalsLab so that all exporters
# escape user/label text, never emit ``nan``/``inf`` coordinates and keep the
# data marks inside the plot area through an explicit clip path.

import math as _math
import re as _re
from xml.sax.saxutils import escape as _xml_escape


def svg_text(value: object) -> str:
    """XML-escape text placed inside an SVG element or attribute value."""
    return _xml_escape(str(value), {'"': "&quot;", "'": "&#x27;"})


def is_finite(value: object) -> bool:
    """True when ``value`` is a real finite number."""
    try:
        return _math.isfinite(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def finite_values(values) -> list:
    """Finite entries of ``values`` (used to compute axis ranges)."""
    return [float(v) for v in values if is_finite(v)]


def finite_runs(xs, ys) -> list:
    """Split paired data into runs of consecutive finite (x, y) points.

    A non-finite sample (NaN, ±inf, e.g. ``20·log10(0)``) breaks the trace
    instead of producing an invalid coordinate: the gap is visible.
    """
    runs: list = []
    cur: list = []
    for x, y in zip(xs, ys):
        if is_finite(x) and is_finite(y):
            cur.append((float(x), float(y)))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def svg_polylines(runs, sx, sy, attrs: str) -> list:
    """One ``<polyline>`` per finite run, mapped with ``sx``/``sy``."""
    out = []
    for run in runs:
        if len(run) < 2:
            continue
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in run)
        out.append(f'<polyline points="{pts}" {attrs}/>')
    return out


def svg_clip_def(clip_id: str, x: float, y: float, w: float, h: float) -> str:
    """``<defs>`` with a rectangular clip path for the plot area."""
    return (
        f'<defs><clipPath id="{clip_id}"><rect x="{x:.1f}" y="{y:.1f}" '
        f'width="{max(0.0, w):.1f}" height="{max(0.0, h):.1f}"/></clipPath></defs>'
    )


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp ``value`` to [lo, hi] (lo <= hi)."""
    return lo if value < lo else hi if value > hi else value


def nice_ticks(lo: float, hi: float, target: int = 5) -> list:
    """Round tick values (1, 2, 2.5 or 5 ·10^k steps) inside [lo, hi].

    The step is the smallest of those ≥ (hi − lo)/target, so a finite range
    gets at least ⌊target/2⌋ ticks (and at least one). Degenerate or
    non-finite ranges return the finite endpoints only.
    """
    if not (is_finite(lo) and is_finite(hi)):
        return [v for v in (lo, hi) if is_finite(v)]
    lo, hi = float(lo), float(hi)
    if hi < lo:
        lo, hi = hi, lo
    span = hi - lo
    if span <= 0.0:
        return [lo]
    raw = span / max(1, target)
    mag = 10.0 ** _math.floor(_math.log10(raw))
    step = mag
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        if m * mag >= raw:
            step = m * mag
            break
    start = _math.ceil(lo / step - 1e-9) * step
    ticks = []
    k = 0
    while True:
        v = start + k * step
        if v > hi + step * 1e-9:
            break
        ticks.append(0.0 if abs(v) < step * 1e-9 else round(v, 12))
        k += 1
        if k > 1000:
            break
    return ticks or [lo, hi]


def fmt_tick(value: float) -> str:
    """Compact, parseable tick label (``float(label)`` recovers the value)."""
    if value == 0.0:
        return "0"
    a = abs(value)
    if a >= 1e5 or a < 1e-3:
        return f"{value:.3g}"
    return f"{value:.6g}"


def svg_y_ticks(ticks, sy, x_left: float, x_right: float, *, axis: str = "y",
                color: str = "", grid_color: str = "", labels=None) -> list:
    """Horizontal grid lines and left labels; labels carry ``class="tick-<axis>"``."""
    out = []
    for i, t in enumerate(ticks):
        yp = sy(t)
        lbl = labels[i] if labels is not None else fmt_tick(t)
        out.append(f'<line x1="{x_left:.1f}" y1="{yp:.1f}" x2="{x_right:.1f}" y2="{yp:.1f}" stroke="{grid_color}" stroke-dasharray="2,2" stroke-width="0.7"/>')
        out.append(f'<text class="tick-{axis}" x="{x_left - 5:.1f}" y="{yp + 3:.1f}" fill="{color}" font-size="8" text-anchor="end">{svg_text(lbl)}</text>')
    return out


def svg_x_ticks(ticks, sx, y_top: float, y_bottom: float, *, axis: str = "x",
                color: str = "", grid_color: str = "", labels=None,
                grid: bool = True) -> list:
    """Vertical grid lines and bottom labels; labels carry ``class="tick-<axis>"``."""
    out = []
    for i, t in enumerate(ticks):
        xp = sx(t)
        lbl = labels[i] if labels is not None else fmt_tick(t)
        if grid:
            out.append(f'<line x1="{xp:.1f}" y1="{y_top:.1f}" x2="{xp:.1f}" y2="{y_bottom:.1f}" stroke="{grid_color}" stroke-dasharray="2,2" stroke-width="0.7"/>')
        out.append(f'<text class="tick-{axis}" x="{xp:.1f}" y="{y_bottom + 12:.1f}" fill="{color}" font-size="8" text-anchor="middle">{svg_text(lbl)}</text>')
    return out


def svg_empty(width: int, height: int, message: str = "Sin datos") -> str:
    """Well-formed placeholder SVG (root with viewBox) for empty input."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">'
        f'{svg_text(message)}</text></svg>'
    )


_RGBA_ATTR = _re.compile(
    r'(fill|stroke)="rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.eE+-]+)\s*\)"')


def svg_portable(svg: str) -> str:
    """Rewrite CSS ``rgba()`` paints as SVG 1.1 ``#rrggbb`` + ``*-opacity``.

    ``rgba()`` is CSS Color 3, not SVG 1.1/Tiny 1.2: browsers accept it but
    Qt's ``QSvgRenderer`` (and other SVG-Tiny consumers) paint it black — the
    SIG-GAP-02 gallery showed the convolution regime bands as solid black.
    Every exporter passes its document through this function.
    """
    def _sub(m):
        attr, r, g, b, a = m.groups()
        alpha = max(0.0, min(1.0, float(a)))
        return f'{attr}="#{int(r):02x}{int(g):02x}{int(b):02x}" {attr}-opacity="{alpha:g}"'

    return _RGBA_ATTR.sub(_sub, svg)
