# SPDX-License-Identifier: MIT
"""Diseño de filtros: ``filter_spec`` y ``filter_study``.

Oráculos: SciPy (órdenes, respuestas y Remez), la fórmula de cada familia y el compilador de C, para el código."""

from __future__ import annotations

import ctypes
import random
import shutil
import subprocess

import numpy as np
import pytest

from academic_core.application import filter_study as F
from academic_core.domain.signals import filter_spec as S
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fir_parks_mcclellan import design_fir_parks_mcclellan_bands
from academic_core.domain.signals.iir_design import IIRFamily
from academic_core.domain.signals.iir_prototypes import design_iir_digital, iir_magnitude_response
from academic_core.domain.signals.windows import WindowKind

sg = pytest.importorskip("scipy.signal")
FAMILIES = list(IIRFamily)
LOW = S.Spec("lowpass", (0.25,), (1 / 3,), 3, 40)
SPECS = {"lowpass": LOW, "highpass": S.Spec("highpass", (0.3,), (0.2,), 1, 50), "bandpass": S.Spec("bandpass", (0.15, 0.2), (0.12, 0.25), 0.5, 60), "bandstop": S.Spec("bandstop", (0.1, 0.3), (0.15, 0.22), 1, 40)}


def _scipy(family, n, w, kind, rp=1, rs=40):
    if family == IIRFamily.BUTTERWORTH:
        return sg.butter(n, w, kind, output="sos")
    if family == IIRFamily.CHEBYSHEV_I:
        return sg.cheby1(n, rp, w, kind, output="sos")
    return sg.cheby2(n, rs, w, kind, output="sos") if family == IIRFamily.CHEBYSHEV_II else sg.ellip(n, rp, rs, w, kind, output="sos")


@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("kind,edges", [("lowpass", 0.2), ("highpass", 0.2), ("bandpass", (0.1, 0.3)), ("bandpass", (0.02, 0.45)), ("bandstop", (0.1, 0.3)), ("bandstop", (0.02, 0.45)), ("bandstop", (0.15, 0.2))])
def test_the_iir_engine_against_scipy(family, kind, edges):
    """Incluye bandas eliminadas anchas de orden impar, que antes se caían con un IndexError."""
    grid = np.linspace(0, 0.5, 300)
    for n in range(1, 11):
        mine = iir_magnitude_response(design_iir_digital(family, n, kind, edges, 1, 40), grid)
        w = np.array(edges) * 2
        if family == IIRFamily.BUTTERWORTH and kind in ("lowpass", "highpass"):     # aquí el borde es el de 1 dB; en SciPy, el de −3 dB
            w = 2 / np.pi * np.arctan(np.tan(np.pi * edges) * (10 ** 0.1 - 1) ** ((-1 if kind == "lowpass" else 1) / (2 * n)))
        theirs = np.abs(sg.sosfreqz(_scipy(family, n, w, kind), 2 * np.pi * grid)[1])
        assert np.max(np.abs(mine - theirs)) < 1e-8, n


def _random_specs(count):
    rng = random.Random(3)
    while count:
        e = sorted(rng.uniform(0.02, 0.48) for _ in range(4))
        if min(b - a for a, b in zip(e, e[1:], strict=False)) < 0.01:
            continue
        kind = rng.choice(S.KINDS)
        rp, rs = rng.uniform(0.1, 3), rng.uniform(20, 70)
        if kind in ("lowpass", "highpass"):
            yield S.Spec(kind, (e[1],), (e[2],), rp, rs) if kind == "lowpass" else S.Spec(kind, (e[2],), (e[1],), rp, rs)
        else:
            inner, outer = (e[1], e[2]), (e[0], e[3])
            yield S.Spec(kind, inner if kind == "bandpass" else outer, outer if kind == "bandpass" else inner, rp, rs)
        count -= 1


def test_the_least_order_is_the_one_of_scipy_and_one_less_fails():
    order = {IIRFamily.BUTTERWORTH: sg.buttord, IIRFamily.CHEBYSHEV_I: sg.cheb1ord, IIRFamily.CHEBYSHEV_II: sg.cheb2ord, IIRFamily.CAUER_ELLIPTIC: sg.ellipord}
    seen = 0
    for spec in _random_specs(60):
        for family in FAMILIES:
            n = S.least_order(spec, family)
            if n > 25:
                continue
            seen += 1
            edges = [[2 * f for f in e] if len(e) > 1 else 2 * e[0] for e in (spec.keep, spec.stop)]
            assert n == order[family](*edges, spec.rp, spec.rs)[0], (spec, family)
            assert S.measure(S.by_family(spec, family, n), spec).meets, (spec, family)
            assert n == 1 or not S.measure(S.by_family(spec, family, n - 1), spec).meets, (spec, family)
    assert seen > 200


@pytest.mark.parametrize("kind", S.KINDS)
@pytest.mark.parametrize("family", FAMILIES)
def test_sections_poles_and_impulse_agree(kind, family):
    spec = SPECS[kind]
    d = S.by_family(spec, family, S.least_order(spec, family))
    grid = np.linspace(0.001, 0.499, 200)
    sos = np.array([[*b, *a] for b, a in d.sections])
    assert np.allclose(d.response(grid), sg.sosfreqz(sos, 2 * np.pi * grid)[1], atol=1e-12)
    pulse = np.zeros(300)
    pulse[0] = 1
    assert np.allclose(d.impulse(300), sg.sosfilt(sos, pulse), atol=1e-12)
    b, a = sg.sos2tf(sos)
    inside = np.concatenate([np.linspace(lo, hi, 40)[1:-1] for lo, hi, p in spec.bands if p])
    assert np.allclose(d.delay(inside), sg.group_delay((b, a), 2 * np.pi * inside)[1], rtol=1e-4, atol=1e-4)
    # emparejadas, ninguna sección gana una barbaridad que otra tenga que quitar
    gains = [np.max(np.abs(S.Design((), (s,), (), ()).response(S._GRID))) for s in S.scaled(d).sections]
    assert max(gains) < 40


def test_parks_mcclellan_against_scipy():
    rng = random.Random(1)
    for _ in range(10):
        L, a, w = rng.randint(11, 90), rng.uniform(0.05, 0.3), rng.uniform(1, 30)
        b = a + rng.uniform(2, 4) / L
        if b > 0.47:
            continue
        mine = design_fir_parks_mcclellan_bands([(0, a, 1, 1), (b, 0.5, 0, w)], L)
        theirs = sg.remez(L, [0, a, b, 0.5], [1, 0], weight=[1, w], fs=1, maxiter=200, grid_density=64)
        assert mine.converged and np.allclose(mine.h, theirs, atol=2e-5)


@pytest.mark.parametrize("kind", S.KINDS)
@pytest.mark.parametrize("window,name", [(WindowKind.HAMMING, "hamming"), (WindowKind.BLACKMAN, "blackman"), (WindowKind.KAISER, "kaiser")])
def test_windows_against_firwin(kind, window, name):
    """firwin reparte la ganancia; sin ese ajuste (``scale=False``) son los mismos coeficientes."""
    spec = SPECS[kind]
    cuts = [(a + b) / 2 for a, b in zip(spec.keep, spec.stop, strict=True)]
    d = S.by_window(spec, window, 51)
    shape = ("kaiser", S.kaiser_beta(spec)) if name == "kaiser" else name
    theirs = sg.firwin(51, cuts, window=shape, pass_zero=kind, scale=False, fs=1)
    assert np.allclose(d.b, theirs, atol=1e-12)


@pytest.mark.parametrize("kind", S.KINDS)
def test_the_shortest_fir(kind):
    spec = SPECS[kind]
    for window in (None, WindowKind.KAISER):
        def make(L, window=window):
            return S.by_minimax(spec, L) if window is None else S.by_window(spec, window, L)
        d = S.shortest(spec, make, S.guessed_length(spec, window), 301)
        assert S.measure(d, spec).meets
        less = len(d.b) - (2 if kind in ("highpass", "bandstop") else 1)
        assert not S.measure(make(less), spec).meets
        F_, H = sg.freqz(d.b, worN=20000, fs=1)                               # y a la vista de otro
        for lo, hi, passes in spec.bands:
            part = np.abs(H[(F_ >= lo) & (F_ <= hi)])
            assert 20 * np.log10(part.max() / part.min()) <= spec.rp + 1e-3 if passes else part.max() <= 10 ** (-(spec.rs - 0.01) / 20) * np.abs(H).max()


def test_what_the_windows_cannot_do():
    assert S.shortest(SPECS["bandpass"], lambda L: S.by_window(SPECS["bandpass"], WindowKind.RECTANGULAR, L), 31, 200) is None
    with pytest.raises(SignalsError, match="impar"):
        S.by_minimax(SPECS["highpass"], 40)
    with pytest.raises(SignalsError, match="paso bajo y paso alto"):
        S.by_samples(SPECS["bandpass"], 21)


@pytest.mark.parametrize("args,text", [(("lowpass", (0.3,), (0.2,), 1, 40), "acaba antes"), (("highpass", (0.2,), (0.3,), 1, 40), "acaba antes"), (("bandpass", (0.1, 0.2), (0.15, 0.3), 1, 40), "por fuera"), (("bandstop", (0.2, 0.3), (0.1, 0.4), 1, 40), "por dentro"),
                                       (("lowpass", (0.1, 0.2), (0.3,), 1, 40), "un borde"), (("bandpass", (0.1,), (0.3,), 1, 40), "dos bordes"), (("lowpass", (0.2,), (0.5,), 1, 40), "entre 0 y"), (("lowpass", (0.1,), (0.2,), 40, 1), "mayor que el rizado"), (("notch", (0.1,), (0.2,), 1, 40), "tipo")])
def test_bad_specs(args, text):
    with pytest.raises(SignalsError, match=text):
        S.Spec(*args)


def test_rounding():
    d = S.by_family(LOW, IIRFamily.CAUER_ELLIPTIC, 4)
    grid = np.linspace(0, 0.5, 200)
    assert np.allclose(S.scaled(d).response(grid), d.response(grid), atol=1e-12)
    errors = [np.max(np.abs(S.rounded(d, b).response(grid) - d.response(grid))) for b in (8, 12, 16, 24)]
    assert errors == sorted(errors, reverse=True) and errors[-1] < 1e-5
    q = S.rounded(d, 12)
    assert all(v * 2 ** 10 == round(v * 2 ** 10) for _b, a in q.sections for v in a)
    fir = S.rounded(S.by_minimax(LOW, 21), 10)
    assert all(v * 2 ** 9 == round(v * 2 ** 9) for v in fir.b)


# --------------------------------------------------------------------------- #
# La pantalla
# --------------------------------------------------------------------------- #

def _example(name, **over):
    e = next(e for e in F.EXAMPLES if e[0] == name)
    return F.study(**{**dict(zip(F.FIELDS, e[2:], strict=True)), **over})


@pytest.mark.parametrize("name", [e[0] for e in F.EXAMPLES])
def test_every_example_meets_its_mask_and_its_checks(name):
    s = _example(name)
    assert s.error == "" and s.checks and all(c["ok"] for c in s.checks), s.checks
    assert next(r for r in s.compare if r["id"] == next(e for e in F.EXAMPLES if e[0] == name)[8])["ok"]
    assert {"db", "pass", "size", "delay", "impulse"} <= set(s.plots) and set(s.code) == {"python", "matlab", "c", "cmsis"}


def test_every_technique_of_the_class_example():
    for method, _title in F.METHODS:
        s = _example("iir", method=method)
        row = next(r for r in s.compare if r["id"] == method)
        assert bool(s.error) != row["ok"]
        if row["ok"]:
            assert all(c["ok"] for c in s.checks), (method, s.checks)
    assert "no se baja de unos 21 dB" in _example("iir", method="rect").error and _example("iir", method="rect").compare


#: Fuente, enunciado y órdenes oficiales por técnica. Los da la pantalla: la prueba solo copia el enunciado y compara.
OFFICIAL = (("Tema 10, diap. 9", ("lowpass", "0,3", "0,3333", "1", "60", ""), {"minimax": "61"}),
            ("Tema 11, diap. 5", ("lowpass", "3000", "4000", "3", "40", "12000"), {"butter": "9", "cheby1": "5", "ellip": "4"}),
            ("Segundo parcial, ej. 2 (el de test_es22_exam_segon_parcial)", ("lowpass", "0,1", "0,2", "0,5", "40", ""), {"cheby1": "5", "ellip": "4"}))


@pytest.mark.parametrize("source,given,answers", OFFICIAL, ids=[o[0] for o in OFFICIAL])
def test_official_orders(source, given, answers):
    for method, value in answers.items():
        assert F.study(*given, method).kpi[0]["value"] == value, (source, method)


def test_a_size_of_your_own():
    s = _example("iir", size="3")
    assert "No cumple" in s.notes[0] and s.kpi[0]["note"] == "escrito por ti" and "Has pedido 3" in next(r["text"] for r in s.steps if r["title"] == "Orden")
    assert _example("iir", size="6").notes == []
    assert "par" in _example("voice", size="7").error and "entero" in _example("iir", size="4.5").error and "1 a 40" in _example("iir", size="99").error
    assert "3 a 2001" in _example("iir", method="hamming", size="9999").error


@pytest.mark.parametrize("over,text", [({"keep": ""}, "borde"), ({"rp": ""}, "decibelios"), ({"keep": "a"}, "número"), ({"tones": "9000"}, "f_m/2"), ({"stop": "2000"}, "acaba antes"), ({"rs": "400"}, "150 dB")])
def test_bad_fields(over, text):
    assert text in _example("iir", **over).error


def test_the_tones():
    s = _example("iir")
    d = S.by_family(LOW, IIRFamily.CAUER_ELLIPTIC, 4)
    H = sg.sosfreqz(np.array([[*b, *a] for b, a in d.sections]), [2 * np.pi * 1000 / 12000])[1][0]
    assert s.tones[0][0] == "1000 Hz" and float(s.tones[0][1].replace(",", ".")) == pytest.approx(abs(H), abs=1e-4) and s.tones[0][3] == f"{np.degrees(np.angle(H)):.1f}°".replace(".", ",").replace("-", "−")


@pytest.mark.parametrize("name", ["iir", "voice", "rumble", "fir"])
def test_the_generated_code_runs_and_filters_the_same(name, tmp_path):
    compiler = shutil.which("gcc") or shutil.which("cc")
    if compiler is None:
        pytest.skip("sin compilador de C")
    s = _example(name)
    x = np.random.default_rng(0).standard_normal(400)
    space: dict = {"x": x}
    exec(s.code["python"], space)                                             # noqa: S102 - es el código que se da a copiar
    y = space["y"] if name == "fir" else space["apply_filter"](x)
    wrapper = "" if name == "fir" else "\nstatic filtro_t it;\nvoid begin(void) { filtro_reset(&it); }\nfloat filtro(float x) { return filtro_step(&it, x); }\n"
    (tmp_path / "f.c").write_text(s.code["c"] + wrapper)
    subprocess.run([compiler, "-shared", "-fPIC", "-O1", "-Wall", "-Werror", "-o", str(tmp_path / "f.so"), str(tmp_path / "f.c")], check=True, capture_output=True, text=True)
    lib = ctypes.CDLL(str(tmp_path / "f.so"))
    lib.filtro.argtypes, lib.filtro.restype = [ctypes.c_float], ctypes.c_float
    if name != "fir":
        lib.begin()
    out = np.array([lib.filtro(float(v)) for v in x])
    assert np.max(np.abs(out - y)) < 2e-3 * max(1, np.max(np.abs(y)))          # float de 32 bits
