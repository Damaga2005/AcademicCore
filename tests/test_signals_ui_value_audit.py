"""SIG-GAP-03 (2026-12-20): what the tab values mean and how far the inputs are swept.

Closes, within the limits stated below, two residuals of the data-flow audit
(test_signals_ui_dataflow_audit.py):

1. Stimulus intent. Every EN expression (a value the tab builds and hands to
   the engine: a grid, a sample period, a seeded stimulus) has a stated
   purpose and a property of that purpose in ``EN_INTENT``. The instrumented
   run records the values each expression actually took and the property is
   checked on them (e.g. the DTMF sample rate is above twice the highest DTMF
   tone, the Pfa grid lies in (0, 1), the stub sweep spans f/2 to 3f/2).
   Whether a stimulus is the *right* one for the lesson is a teaching
   judgement: the properties make the stated intent falsifiable, they do not
   replace a teacher's review.
2. Value coverage. Every primary action (``_run_*``) runs with all its spin
   boxes at their minimum, at their maximum, and at seeded random values
   (combos and check boxes at random choices). Invariants: no uncaught
   exception, no traceback in any report, run-time types of the U/I
   categories hold, the EN intents hold. This samples the input space: it is
   boundary plus random coverage, not exhaustive.
"""
from __future__ import annotations

import ast
import importlib.util
import math
import random
import uuid
from pathlib import Path

import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_catalogue_v", ROOT / "tests" / "test_signals_ui_tab_catalogue.py")
CAT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(CAT)


# --- 1. stimulus intent -------------------------------------------------------

def _nums(vs):
    out = []
    for v in vs:
        out += v if isinstance(v, list) else [v]
    return out


def _chunks_uniform(vs, size):
    """Each call produced ``size`` consecutive values starting at 0 with a constant step."""
    if len(vs) % size:
        return False
    for i in range(0, len(vs), size):
        c = vs[i:i + size]
        steps = [b - a for a, b in zip(c, c[1:])]
        if c[0] != 0 or min(steps) <= 0 or max(steps) - min(steps) > 1e-9 * max(1.0, abs(c[-1])):
            return False
    return True


def _dtmf_rate(vs, _all):
    # sample period 1/fm: fm must exceed twice the highest DTMF tone (1633 Hz)
    return all(v > 0 and 1.0 / v > 2 * 1633.0 for v in vs)


def _dtmf_len(vs, all_):
    # buffer length fm·(T + 50 ms): with fm = 1/period, at least 50 ms of samples
    periods = all_[("dtmf_sequence", "1.0 / fm")]
    return len(vs) == len(periods) and all(n * p >= 0.05 - 1e-12 for n, p in zip(vs, periods))


def _freq_grid(vs, _all):
    # digital frequency grid F in [0, 1/2], both ends included, increasing per call
    return (min(vs) == 0.0 and max(vs) == pytest.approx(0.5) and all(0.0 <= v <= 0.5 + 1e-12 for v in vs)
            and any(v == pytest.approx(0.5) for v in vs))


def _gauss_exp(vs, _all):
    # exponent of a Gaussian pulse centred on sample 32: <= 0, zero at the centre, symmetric
    return max(vs) == 0.0 and all(v <= 0 for v in vs) and vs[0] == pytest.approx(vs[-1])


def _positive(vs, _all):
    return bool(vs) and all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in vs)


def _radar_echo(vs, _all):
    # echo = D >= 0 leading zeros (D = 0 is a target at zero range), the pulse scaled by
    # alpha (0 < alpha <= 1, ±alpha chips), then 20 zeros so the whole echo is in the record
    for e in vs:
        nz = [i for i, x in enumerate(e) if x != 0.0]
        if not nz or len(e) - 1 - nz[-1] < 20:
            return False
        amp = max(abs(x) for x in e)
        if not 0 < amp <= 1 or any(abs(abs(e[i]) - amp) > 1e-12 for i in nz):
            return False
    return True


def _welch_seg(vs, _all):
    return all(isinstance(v, int) and v >= 1 for v in vs)


def _decimal_step(vs, _all):
    # spin step 10^-decimals: an exact power of ten not above 1
    return all(0 < v <= 1 and abs(math.log10(v) - round(math.log10(v))) < 1e-12 for v in vs)


def _sampling_grid(vs, _all):
    # 201-point fine index grid for the continuous reference: from 0, uniform
    return _chunks_uniform(vs, 201)


def _sym_grid(vs, all_):
    # pdf grid symmetric about 0 spanning ±4σ, 201 points
    half = all_[("stochastic", "4.0 * var ** 0.5")]
    return (len(vs) == 201 * len(half) and all(
        vs[i * 201] == pytest.approx(-h) and vs[i * 201 + 200] == pytest.approx(h) for i, h in enumerate(half)))


def _pfa_grid(vs, _all):
    # false-alarm probabilities: inside (0, 1), log-spaced from 1e-4 then linear up to 0.99
    for g in vs:
        if not all(0 < p < 1 for p in g) or g[0] != pytest.approx(1e-4) or max(g) != pytest.approx(0.99):
            return False
    return True


def _period_8k(vs, _all):
    return all(v == pytest.approx(1 / 8000) for v in vs)


def _rate_from_period(vs, all_):
    return all(v == pytest.approx(1 / p) for v, p in zip(vs, all_[("sync_sensors", "1.0 / 8000.0")]))


def _unit_carrier(vs, _all):
    # e^{j(2π·cfo·n + φ)} plus complex noise σ = 0.03 per axis: |v| stays near 1
    return all(isinstance(v, complex) and 0.85 < abs(v) < 1.15 for v in vs)


def _pixels(vs, _all):
    return all(isinstance(v, int) and 0 <= v <= 255 for v in vs)


def _ebn0_grid(vs, _all):
    # Eb/N0 grid in dB: from -2 dB on 0.5 dB steps
    return min(vs) == -2.0 and all(abs((v + 2.0) / 0.5 - round((v + 2.0) / 0.5)) < 1e-9 for v in vs)


def _stub_lo(vs, all_):
    # sweep from f/2 to 3f/2: the upper edge recorded alongside is exactly 3x
    hi = all_[("trs_stub_matching", "1.5 * f_hz")]
    return len(hi) == len(vs) and all(h == pytest.approx(3 * v) for v, h in zip(vs, hi))


def _contours(vs, _all):
    # contour levels 1.25, 2, 4, 8 times J_min (J_min > 0)
    out = vs[0] > 0
    for i in range(0, len(vs), 4):
        c = vs[i:i + 4]
        out = out and [x / c[0] for x in c] == pytest.approx([1.0, 1.6, 3.2, 6.4])
    return out


def _noisy_obs(vs, _all):
    # zero-mean AR(1) plus white noise σ = 0.5: mean near 0, variance at least the noise's 0.25
    n = len(vs)
    m = sum(vs) / n
    var = sum((v - m) ** 2 for v in vs) / (n - 1)
    return abs(m) < 0.2 and var > 0.25 * 0.8


#: EN expression -> (purpose, property checked on the values it took at run time)
EN_INTENT = {
    ("dtmf_sequence", "1.0 / fm"): ("sample period of the DTMF synthesis", _dtmf_rate),
    ("dtmf_sequence", "fm * (t_dur / 1000.0 + 0.05)"): ("buffer length: tone plus 50 ms", _dtmf_len),
    ("filter_design", "i * 0.5 / (num_eval - 1)"): ("evaluation grid of F in [0, 1/2]", _freq_grid),
    ("fourier_synth", "-0.5 * ((i - 32) / 10.0) ** 2"): ("Gaussian pulse exponent", _gauss_exp),
    ("radar", "1.0 / fs_hz"): ("sample period of the radar record", _positive),
    ("radar", "[0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20"): ("delayed, attenuated echo", _radar_echo),
    ("radar", "len(rx_vals) // 2"): ("Welch segment length (half the record)", _welch_seg),
    ("sampling", "10.0 ** -self.spin_fs.decimals()"): ("spin step for fs", _decimal_step),
    ("sampling", "i * (n_pts - 1) / 200.0"): ("fine grid for the continuous reference", _sampling_grid),
    ("stochastic", "-half + 2 * half * k / 200"): ("pdf grid over ±4σ", _sym_grid),
    ("stochastic", "4.0 * var ** 0.5"): ("half-width 4σ of the pdf grid", _positive),
    ("stochastic", "[10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]"):
        ("Pfa grid of the ROC", _pfa_grid),
    ("sync_sensors", "1.0 / 8000.0"): ("sample period at 8 kHz", _period_8k),
    ("sync_sensors", "1.0 / dt"): ("sample rate from that period", _rate_from_period),
    ("sync_sensors", "cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03))"):
        ("carrier with frequency offset plus noise", _unit_carrier),
    ("transforms", "(r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256"): ("8-bit test image", _pixels),
    ("trs_constellation", "-2.0 + 0.5 * k"): ("Eb/N0 grid (dB)", _ebn0_grid),
    ("trs_stub_matching", "0.5 * f_hz"): ("lower edge of the stub sweep", _stub_lo),
    ("trs_stub_matching", "1.5 * f_hz"): ("upper edge of the stub sweep", _positive),
    ("wiener", "surf0.j_min * f"): ("error-surface contour levels", _contours),
    ("wiener", "v + rng.gauss(0, 0.5)"): ("noisy observation of the AR(1) signal", _noisy_obs),
}


@pytest.fixture
def isolated_theme(monkeypatch):
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    yield T
    st = QSettings(T.ORG, T.APP)
    st.clear()
    st.sync()


def _check_intents(values):
    bad = []
    for key, (purpose, prop) in EN_INTENT.items():
        vs = values.get(key, [])
        if not vs:
            bad.append((key, purpose, "never ran"))
            continue
        flat = vs if key[1].startswith("[") else _nums(vs)
        try:
            ok = prop(flat, values)
        except Exception as exc:  # a property that cannot be evaluated is a failure, not a pass
            ok = False
            purpose = f"{purpose} ({type(exc).__name__}: {exc})"
        if not ok:
            bad.append((key, purpose))
    return bad


def test_every_en_expression_has_a_stated_intent():
    en = {k for k, (_, c) in CAT.ARITHMETIC_INVENTORY.items() if c == "EN"}
    assert set(EN_INTENT) == en, set(EN_INTENT) ^ en


def test_en_values_satisfy_their_intent(qapp, isolated_theme, monkeypatch, tmp_path):
    r = A.instrumented_run(qapp, monkeypatch, tmp_path)
    assert _check_intents(r["values"]) == []


@pytest.mark.parametrize("key,bad_values", [
    (("dtmf_sequence", "1.0 / fm"), [1 / 3000.0]),                 # fm = 3 kHz aliases the 1633 Hz tone
    (("filter_design", "i * 0.5 / (num_eval - 1)"), [0.0, 0.25]),  # grid stops short of Nyquist
    (("stochastic", "[10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]"),
     [[1e-4, 0.5, 1.0]]),                                          # Pfa = 1 is not a threshold
    (("trs_constellation", "-2.0 + 0.5 * k"), [-2.0, -1.3]),       # off the 0.5 dB grid
    (("transforms", "(r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256"), [0, 256]),
    (("radar", "[0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20"), [[0.0] * 5 + [0.65, -0.65]]),  # echo cut by the record end
])
def test_intent_properties_reject_wrong_stimuli(key, bad_values):
    """Negative controls: each property fails on a stimulus that contradicts its purpose."""
    _, prop = EN_INTENT[key]
    assert not prop(bad_values if key[1].startswith("[") else _nums(bad_values), {})


# --- 2. boundary and seeded random sweep of every primary action ------------

_READERS = ("value", "currentIndex", "isChecked", "currentText", "currentData")


def _reads(methods, name, seen=None) -> set[str]:
    """Input widgets (spin_/combo_/chk_ attributes) a method reads, directly or
    through the self methods it calls."""
    seen = set() if seen is None else seen
    if name in seen:
        return set()
    seen.add(name)
    out = set()
    for m in methods.get(name, []):
        for n in ast.walk(m.fn):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _READERS
                    and isinstance(n.func.value, ast.Attribute) and isinstance(n.func.value.value, ast.Name)
                    and n.func.value.value.id == "self"):
                out.add(n.func.value.attr)
        for c in A._self_calls(m.fn):
            out |= _reads(methods, c.func.attr, seen)
    return out


def primary_actions() -> dict[str, set[str]]:
    methods = A.load_methods()
    out = {}
    for name, ms in methods.items():
        if name.startswith("_run_") and all(len(m.fn.args.args) == 1 for m in ms):
            out[name] = _reads(methods, name)
    return out


def _assign(w, mode, rng):
    from PySide6.QtWidgets import QAbstractButton, QComboBox, QDoubleSpinBox, QSpinBox

    if isinstance(w, (QSpinBox, QDoubleSpinBox)):
        lo, hi = w.minimum(), w.maximum()
        if mode == "min":
            w.setValue(lo)
        elif mode == "max":
            w.setValue(hi)
        elif isinstance(w, QSpinBox):
            w.setValue(rng.randint(lo, hi))
        else:
            w.setValue(rng.uniform(lo, hi))
        return w.value()
    if isinstance(w, QComboBox):
        idx = {"min": 0, "max": w.count() - 1}.get(mode, rng.randrange(max(1, w.count())))
        w.setCurrentIndex(idx)
        return idx
    if isinstance(w, QAbstractButton) and w.isCheckable():
        v = {"min": False, "max": True}.get(mode, rng.random() < 0.5)
        w.setChecked(v)
        return v
    return None


SWEEP_MODES = ("min", "max", "rand0", "rand1", "rand2")


def test_primary_actions_have_inputs_to_sweep():
    acts = primary_actions()
    assert len(acts) >= 20
    assert sum(1 for r in acts.values() if r) >= 18, {k: v for k, v in acts.items() if not v}


def test_boundary_and_random_sweep_of_every_primary_action(qapp, isolated_theme, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QLabel, QPlainTextEdit, QTextEdit

    record: dict = {}
    A.install_instrumented_mixins(monkeypatch, record)
    A._patch_io(monkeypatch, tmp_path, [])
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    panel.resize(1200, 800)
    panel.show()
    qapp.processEvents()
    texts = [w for cls in (QTextEdit, QPlainTextEdit, QLabel) for w in panel.findChildren(cls)]
    runs = 0
    settings_log = []
    for action, inputs in sorted(primary_actions().items()):
        widgets = {n: getattr(panel, n) for n in sorted(inputs) if hasattr(panel, n)}
        for mode in SWEEP_MODES:
            rng = random.Random(f"{action}:{mode}")  # seeded: reproducible
            setting = {n: _assign(w, mode, rng) for n, w in widgets.items()}
            settings_log.append((action, mode, setting))
            try:
                getattr(panel, action)()
            except Exception as exc:  # pragma: no cover - the failure message is the point
                pytest.fail(f"{action} [{mode}] {setting}: uncaught {type(exc).__name__}: {exc}")
            qapp.processEvents()
            for t in texts:
                body = t.toPlainText() if hasattr(t, "toPlainText") else t.text()
                assert "Traceback" not in body, (action, mode, setting)
            runs += 1
    values = record.pop("__values__", {})
    for key, (_, cat) in CAT.ARITHMETIC_INVENTORY.items():
        if key not in record:
            continue
        if cat == "I":
            assert record[key] <= {"int", "list", "str"}, (key, record[key])
        elif cat == "U":
            assert record[key] <= {"float", "int"}, (key, record[key])
    # the intents must survive the sweep too (only those whose inputs ran)
    bad = [b for b in _check_intents(values) if b[-1] != "never ran"]
    assert bad == [], bad
    assert runs == len(primary_actions()) * len(SWEEP_MODES)
    panel.close()
    panel.deleteLater()
