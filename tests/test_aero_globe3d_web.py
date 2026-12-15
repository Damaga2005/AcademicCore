import json, math, re
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / 'src' / 'academic_core' / 'ui' / 'globe3d_demo.html'
TEX = ROOT / 'src' / 'academic_core' / 'ui' / 'data' / 'earth_landmask_1440x720.png'
LINE1 = '1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9000'
LINE2 = '2 25544  51.6416 247.4627 0006703  69.9862  25.2906 15.49560530'


def _html():
    return HTML.read_text(encoding='utf-8')


def test_globe3d_web_traza_y_sol_desde_el_motor():
    html = _html()
    track = json.loads(re.search(r'const TRACK = (\[.*?\]);', html, re.S).group(1))
    sun = json.loads(re.search(r'const SUN_ECI = (\[.*?\]);', html, re.S).group(1))
    assert len(track) == 19 and all(len(p) == 4 for p in track)
    for p in track:
        assert math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2) == pytest.approx(1.0, abs=1e-6)
        assert 6_500_000 < p[3] < 7_000_000
    assert math.sqrt(sum(v * v for v in sun)) == pytest.approx(1.0, abs=1e-9)
    from academic_core.domain.circuits.orbital.advanced_orbit import (
        sgp4_propagate_tle_lines,
    )
    from academic_core.domain.circuits.orbital.ground import sun_position

    for idx in (0, 9, 18):
        r = sgp4_propagate_tle_lines(line1=LINE1, line2=LINE2,
                                     dt_s=Decimal(300 * idx), whichconst='wgs72')
        pos = [float(v) for v in r.position_m]
        n = math.sqrt(sum(v * v for v in pos))
        assert track[idx][:3] == pytest.approx([v / n for v in pos], abs=1e-7)
        assert track[idx][3] == pytest.approx(n, abs=1.0)
    s = sun_position(Decimal('2460300.5'))
    assert sun == pytest.approx([float(v) for v in s.unit_eci], abs=1e-12)


def test_globe3d_web_textura_suavizado_y_responsive():
    html = _html()
    assert '__TRACK_JSON__' not in html and '__SUN_JSON__' not in html
    assert TEX.exists()
    assert './data/earth_landmask_1440x720.png' in html
    assert 'three@0.160.0' in html
    assert 'CatmullRomCurve3' in html
    assert 'fitDist' in html and 'touch-action:none' in html
    head = html.split('<script type="module">')[0]
    assert '\\u00' not in head  # sin escapes literales en el texto HTML

