"""Support for the SignalsLab UI data-flow audit (SIG-GAP-03, 2026-12-19/20).

Not a test module: ``tests/test_signals_ui_dataflow_audit.py`` uses it.

* :func:`instrumented_run` recompiles the 20 tab mixins with every outermost
  arithmetic expression wrapped in a recorder, installs the recompiled
  methods on the real mixin classes (restored by ``monkeypatch``), runs the
  panel's primary actions, the secondary actions and the error paths listed in
  :data:`ACTIONS`, and returns the runtime type of every inventoried
  expression, the executed lines of every mixin and every call made from a tab
  or Signals widget frame into domain code.
* :func:`flow_analysis` is a static data-flow pass over the 20 mixins taken as
  one class (they share ``self``): it follows local names, ``self.x``
  attributes, method return values and method parameters, and says which
  arithmetic reaches displayed text and which reaches engine input.
"""
from __future__ import annotations

import ast
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "src" / "academic_core" / "ui"
DOMAIN_DIR = str(ROOT / "src" / "academic_core" / "domain")

TAB_MODULES = sorted(
    ["sampling_tab", "lti_zplane_tab", "convolution_tab", "filter_design_tab", "radar_tab",
     "quantization_tab", "fdm_tab", "trs_constellation_tab", "trs_eye_tab", "trs_link_budget_tab",
     "trs_stub_matching_tab", "audio_synthesis_tab", "dtmf_sequence_tab", "audio_effects_tab",
     "fourier_synth_tab", "stochastic_tab", "wiener_tab", "transforms_tab", "ofdm_tab",
     "sync_sensors_tab"])

OPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)


def is_str(n) -> bool:
    return (isinstance(n, ast.JoinedStr) or (isinstance(n, ast.Constant) and isinstance(n.value, str))
            or (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "escape")
            or (isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and (is_str(n.left) or is_str(n.right))))


def is_arith(n) -> bool:
    return isinstance(n, ast.BinOp) and isinstance(n.op, OPS) and not is_str(n)


def seg_of(src: str, n) -> str:
    return " ".join(ast.get_source_segment(src, n).split())


def signals_widget_modules() -> list[str]:
    """ui modules reachable by import from the 20 mixins and signals_lab."""
    start = TAB_MODULES + ["signals_lab"]
    seen, stack = set(), list(start)
    while stack:
        m = stack.pop()
        if m in seen:
            continue
        seen.add(m)
        p = UI / f"{m}.py"
        if not p.exists():
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("academic_core.ui"):
                parts = n.module.split(".")
                stack += [parts[2]] if len(parts) == 3 else [a.name for a in n.names]
    return sorted(m for m in seen - set(start) if (UI / f"{m}.py").exists())


# --------------------------------------------------------------------------
# instrumented run
# --------------------------------------------------------------------------


class _Wrap(ast.NodeTransformer):
    def __init__(self, src: str, module: str):
        self.src, self.module = src, module

    def generic_visit(self, node):
        for field, old in ast.iter_fields(node):
            if isinstance(old, list):
                new = []
                for v in old:
                    if isinstance(v, ast.AST):
                        v = self._maybe(v)
                    new.append(v)
                old[:] = new
            elif isinstance(old, ast.AST):
                setattr(node, field, self._maybe(old))
        return node

    def _maybe(self, n):
        if is_arith(n):
            call = ast.Call(func=ast.Name("__arith_rec__", ast.Load()),
                            args=[ast.Constant(self.module), ast.Constant(seg_of(self.src, n)), n], keywords=[])
            return ast.copy_location(call, n)
        return self.visit(n)


#: values kept per arithmetic expression by the recorder
VALUE_CAP = 8192  # one Wiener run records a 4096-sample observation


def install_instrumented_mixins(monkeypatch, record):
    """Replace every method of the 20 mixin classes by an instrumented copy."""
    import importlib

    values = record.setdefault("__values__", {})

    def rec(module, seg, value):
        record.setdefault((module, seg), set()).add(type(value).__name__)
        vs = values.setdefault((module, seg), [])
        if len(vs) < VALUE_CAP:  # enough for grids of a few hundred points per call
            vs.append(list(value) if isinstance(value, (list, tuple)) else value)
        return value

    for module in TAB_MODULES:
        path = UI / f"{module}.py"
        src = path.read_text(encoding="utf-8")
        tree = _Wrap(src, module[:-4]).visit(ast.parse(src))
        ast.fix_missing_locations(tree)
        real = importlib.import_module(f"academic_core.ui.{module}")
        ns = dict(real.__dict__)
        ns["__arith_rec__"] = rec
        exec(compile(tree, str(path), "exec"), ns)
        for name, obj in list(real.__dict__.items()):
            if isinstance(obj, type) and obj.__module__ == real.__name__ and name in ns:
                for attr, fn in ns[name].__dict__.items():
                    if callable(fn) and not attr.startswith("__"):
                        monkeypatch.setattr(obj, attr, fn)


CANCEL = [False]

#: (mixin module, method): defensive ``if not hasattr(self, <widget>)`` guards,
#: reached only on an object whose controls are not built; run on a bare
#: instance of the mixin class.
BARE_GUARDS = [
    ("fourier_synth_tab", "_run_fourier_synth_analysis"), ("fourier_synth_tab", "_play_fourier_audio"),
    ("trs_constellation_tab", "_run_trs_constellation"), ("trs_constellation_tab", "_run_monte_carlo_ber"),
    ("trs_eye_tab", "_run_trs_eye"), ("trs_link_budget_tab", "_run_trs_noise_link"),
    ("trs_stub_matching_tab", "_run_trs_stub_matching"), ("trs_stub_matching_tab", "_run_trs_stub_sweep"),
]


def run_bare_guards():
    import importlib

    for module, method in BARE_GUARDS:
        mod = importlib.import_module(f"academic_core.ui.{module}")
        cls = next(c for c in vars(mod).values() if isinstance(c, type) and c.__module__ == mod.__name__
                   and method in vars(c))
        obj = cls.__new__(cls)
        assert getattr(cls, method)(obj) is None, (module, method)


def _patch_io(monkeypatch, tmp_path, played):
    from academic_core.domain.signals.audio_playback import AudioPlaybackService
    from academic_core.ui import audio_effects_tab, trs_stub_matching_tab

    monkeypatch.setattr(AudioPlaybackService, "play_samples", lambda self, *a, **k: played.append(a))
    if hasattr(AudioPlaybackService, "play_wav_bytes"):
        monkeypatch.setattr(AudioPlaybackService, "play_wav_bytes", lambda self, *a, **k: played.append(a))
    wav, s2p = tmp_path / "out.wav", tmp_path / "out.s2p"

    def pick(*a, **k):
        if CANCEL[0]:
            return ("", "")
        return (str(wav if "WAV" in a[1] else s2p), "")
    monkeypatch.setattr(audio_effects_tab.QFileDialog, "getSaveFileName", staticmethod(pick))
    monkeypatch.setattr(audio_effects_tab.QFileDialog, "getOpenFileName", staticmethod(pick))
    for mod in (audio_effects_tab, trs_stub_matching_tab):
        if hasattr(mod, "QMessageBox"):
            for box in ("warning", "critical", "information"):
                monkeypatch.setattr(mod.QMessageBox, box, staticmethod(lambda *a, **k: None))
    return wav, s2p


def _set(panel, name, value):
    w = getattr(panel, name)
    if hasattr(w, "setCurrentIndex") and isinstance(value, int) and not hasattr(w, "setValue"):
        w.setCurrentIndex(value)
    elif hasattr(w, "setValue"):
        w.setValue(value)
    elif hasattr(w, "setText"):
        w.setText(value)
    elif hasattr(w, "setChecked"):
        w.setChecked(value)


def _no_solutions(real):
    import dataclasses

    return lambda *a, **k: dataclasses.replace(real(*a, **k), solutions=[])


def _db_refused(real):
    def f(*a, **k):
        if k.get("format_type") == "DB":
            raise ValueError("Touchstone: un valor nulo no tiene dB; escribe en RI o MA")
        return real(*a, **k)
    return f


#: (description, list of (widget, value) settings, method, args). Settings are
#: applied, the method is called, then nothing is reset: order matters.
ACTIONS = [
    ("Monte Carlo BER", [], "_run_monte_carlo_ber", ()),
    ("stub matching", [], "_run_trs_stub_matching", ()),
    ("stub sweep", [], "_run_trs_stub_sweep", ()),
    ("DTMF sequence", [], "_run_dtmf_sequence_analysis", ()),
    ("acoustic aliasing", [], "_run_aliasing_audio_analysis", ()),
    ("dither", [], "_run_dither_audio_analysis", ()),
    ("audio filter", [], "_run_filter_audio_analysis", ()),
    ("DTMF key", [], "_on_dtmf_key_clicked", ("5",)),
    ("play sampling", [], "_play_sampling_audio", ()),
    ("play quantization", [], "_play_quantization_audio", ()),
    ("play dither original", [], "_play_dither_orig_audio", ()),
    ("play filter original", [], "_play_filter_orig_audio", ()),
    ("play buffer", [], "_play_current_buffer", ()),
    ("play Fourier", [], "_play_fourier_audio", ()),
    ("play Fourier smoothed", [], "_play_fourier_audio", (True,)),
    ("export s2p", [], "_export_touchstone_s2p", ()),
    ("import s2p", [], "_import_touchstone_s2p", ()),
    ("export WAV", [], "_export_wav_file_dialog", ()),
    ("load WAV", [], "_load_wav_file_dialog", ()),
    ("pole move", [], "_on_pole_zero_interactively_moved", ([0.5 + 0.5j, 0.5 - 0.5j], [-1 + 0j, -1 + 0j])),
    ("export CMSIS", [], "_export_code", ("cmsis",)),
    ("export C", [], "_export_code", ("c_std",)),
    ("export Python", [], "_export_code", ("python",)),
    ("export MATLAB", [], "_export_code", ("matlab",)),
    ("f_m sweep frame", [], "_prepare_fm_sweep", ()),
    ("f_m frame 3", [], "_show_fm_frame", (3,)),
    ("circle frame 5", [], "_show_circle_frame", (5,)),
    ("convolution frame 2", [], "_show_conv_frame", (2,)),
    ("group delay toggle", [], "_toggle_group_delay", ()),
    # every control branch that the default state does not reach
    ("256-QAM", [("combo_trs_mod", 5)], "_run_trs_constellation", ()),
    ("16-APSK", [("combo_trs_mod", 6)], "_run_trs_constellation", ()),
    ("QPSK again", [("combo_trs_mod", 0)], "_run_trs_constellation", ()),
    ("coefficient quantisation 8 bits", [("combo_qbits", 1)], "_run_lti_analysis", ()),
    ("coefficient quantisation off", [("combo_qbits", 0)], "_run_lti_analysis", ()),
    ("audio mode 0", [], "_on_audio_mode_changed", (0,)),
    ("audio mode 1", [], "_on_audio_mode_changed", (1,)),
    ("audio mode 2", [], "_on_audio_mode_changed", (2,)),
    ("dither chirp", [("combo_dither_sig", 1)], "_run_dither_audio_analysis", (True,)),
    ("dither pink", [("combo_dither_sig", 2)], "_run_dither_audio_analysis", ()),
    ("dither multitone", [("combo_dither_sig", 3)], "_run_dither_audio_analysis", ()),
    ("dither tone", [("combo_dither_sig", 0)], "_run_dither_audio_analysis", ()),
    ("filter white", [("combo_filter_sig", 1)], "_run_filter_audio_analysis", (True,)),
    ("filter sine", [("combo_filter_sig", 2)], "_run_filter_audio_analysis", ()),
    ("filter chirp", [("combo_filter_sig", 0)], "_run_filter_audio_analysis", ()),
    ("aliasing original", [], "_run_aliasing_audio_analysis", ("original",)),
    # error paths: bad text, invalid template, unpaired root, empty buffer
    ("bad convolution samples", [("edit_conv_x", "1, a")], "_run_convolution", ()),
    ("convolution restored", [("edit_conv_x", "1.0, 2.0, 3.0, 2.0, 1.0")], "_run_convolution", ()),
    ("Fa <= Fp", [("spin_fa", 0.10), ("spin_fp", 0.20)], "_run_filter_design", ()),
    ("template restored", [("spin_fp", 0.15), ("spin_fa", 0.25)], "_run_filter_design", ()),
    ("template Hamming cannot reach", [("spin_aa", 80.0)], "_run_filter_design", ()),
    ("attenuation restored", [("spin_aa", 40.0)], "_run_filter_design", ()),
    ("bad LTI coefficients", [("edit_b", "1, x")], "_run_lti_analysis", ()),
    ("bad export coefficients", [], "_export_code", ("python",)),
    ("LTI restored", [("edit_b", "1.0, 0.0, -0.6")], "_run_lti_analysis", ()),
    ("unpaired complex pole", [], "_on_pole_zero_interactively_moved", ([0.5 + 0.5j], [])),
    ("empty audio buffer export", [("=_current_audio_buffer", [])], "_export_wav_file_dialog", ()),
    # engine failures (fault injection on the service): the tab must report, not crash
    ("filter engine error", [("!estimate_filter_orders", None)], "_run_filter_design", ()),
    ("WAV load error", [("!load_wav", None)], "_load_wav_file_dialog", ()),
    ("WAV save error", [("=_current_audio_buffer", [0.0, 0.1]), ("!save_wav", None)], "_export_wav_file_dialog", ()),
    ("OFDM engine error", [("!simulate_ofdm_ber", None)], "_run_ofdm", ()),
    ("stochastic engine error", [("!stochastic_scene_ar1", None)], "_run_stochastic", ()),
    ("sync engine error", [("!estimate_cfo_kay", None)], "_run_sync_sensors", ()),
    ("Wiener engine error", [("!design_wiener", None)], "_run_wiener", ()),
    ("transforms engine error", [("!wavelet_dwt", None)], "_run_transforms", ()),
    ("link preset 0", [("combo_trs_preset", 0)], "_apply_trs_link_preset", ()),
    ("link preset 1", [("combo_trs_preset", 1)], "_apply_trs_link_preset", ()),
    ("link preset 2", [("combo_trs_preset", 2)], "_apply_trs_link_preset", ()),
    ("stub preset 0", [("combo_trs_stub_preset", 0)], "_apply_trs_stub_preset", ()),
    ("stub preset 1", [("combo_trs_stub_preset", 1)], "_apply_trs_stub_preset", ()),
    ("stub preset 2", [("combo_trs_stub_preset", 2)], "_apply_trs_stub_preset", ()),
    ("stub preset 3", [("combo_trs_stub_preset", 3)], "_apply_trs_stub_preset", ()),
    ("stub preset 4", [("combo_trs_stub_preset", 4)], "_apply_trs_stub_preset", ()),
    ("sweep without a solution", [("=last_stub_solution", None)], "_run_trs_stub_sweep", ()),
    ("export without a sweep", [("=last_s_sweep", None)], "_export_touchstone_s2p", ()),
    # guards: empty animation data, empty DTMF string, matched load (no stub), cancelled dialogs
    ("conv frame with no frames", [("=conv_frames", [])], "_show_conv_frame", (0,)),
    ("circle frame with no sweep", [("=circle_sweep", None)], "_show_circle_frame", (0,)),
    ("f_m frame with no sweep", [("=fm_sweep", [])], "_show_fm_frame", (0,)),
    ("empty DTMF string", [("edit_dtmf_seq", "")], "_run_dtmf_sequence_analysis", ()),
    ("DTMF string restored", [("edit_dtmf_seq", "934016000*#")], "_run_dtmf_sequence_analysis", ()),
    ("matched load: no stub, no sweep", [("spin_trs_rl", 50.0), ("spin_trs_xl", 0.0), ("spin_trs_z0", 50.0),
                                         ("=last_stub_solution", None)], "_run_trs_stub_sweep", ()),
    ("matched load: export", [("=last_s_sweep", None)], "_export_touchstone_s2p", ()),
    ("engine finds no stub: no sweep", [("=last_stub_solution", None), ("?trs_rf_single_stub", _no_solutions)],
     "_run_trs_stub_sweep", ()),
    ("engine finds no stub: nothing to export", [("=last_stub_solution", None), ("=last_s_sweep", None),
                                                 ("?trs_rf_single_stub", _no_solutions)],
     "_export_touchstone_s2p", ()),
    ("Touchstone writer error", [("!trs_rf_export_s2p", None)], "_export_touchstone_s2p", ()),
    ("Touchstone dB refused, RI written", [("?trs_rf_export_s2p", _db_refused)], "_export_touchstone_s2p", ()),
    ("stub preset restored", [("combo_trs_stub_preset", 0)], "_apply_trs_stub_preset", ()),
    ("WAV open cancelled", [("~cancel", True)], "_load_wav_file_dialog", ()),
    ("WAV save cancelled", [("~cancel", True)], "_export_wav_file_dialog", ()),
    ("s2p save cancelled", [("~cancel", True)], "_export_touchstone_s2p", ()),
    ("s2p open cancelled", [("~cancel", True)], "_import_touchstone_s2p", ()),
]


def run_actions(panel, qapp, extra=()):
    """Runs ACTIONS. A setting ``("!name", None)`` makes ``panel.svc.name``
    raise SignalsError for that one call; ``("=attr", v)`` sets a panel
    attribute. Returns [(description, report texts that start with an
    uncaught-looking traceback)] and lets any uncaught exception propagate."""
    from academic_core.domain.signals.errors import SignalsError, SignalsStatus

    done = []
    for desc, settings, method, args in list(ACTIONS) + list(extra):
        assert hasattr(panel, method), (desc, method)
        faults = []
        for w, v in settings:
            if w.startswith("!"):
                name = w[1:]

                def boom(*a, _n=name, **k):
                    raise SignalsError(SignalsStatus.INVALID, f"fallo inyectado en {_n}")
                setattr(panel.svc, name, boom)
                faults.append(name)
            elif w.startswith("="):
                setattr(panel, w[1:], v)
            elif w.startswith("?"):  # replace a service method: v(real) -> replacement
                name = w[1:]
                setattr(panel.svc, name, v(getattr(type(panel.svc), name)))
                faults.append(name)
            elif w == "~cancel":
                CANCEL[0] = True
            else:
                _set(panel, w, v)
        try:
            getattr(panel, method)(*args)
        finally:
            CANCEL[0] = False
            for name in faults:
                delattr(panel.svc, name)
        qapp.processEvents()
        done.append(desc)
    return done


def instrumented_run(qapp, monkeypatch, tmp_path, extra_actions=()):
    """Returns dict(types, lines, calls, done, played)."""
    record: dict = {}
    install_instrumented_mixins(monkeypatch, record)
    played: list = []
    _patch_io(monkeypatch, tmp_path, played)
    tab_files = {str(UI / f"{m}.py") for m in TAB_MODULES} | {str(UI / "signals_lab.py")}
    widget_files = {str(UI / f"{m}.py") for m in signals_widget_modules()}
    watched = tab_files | widget_files
    lines: dict[str, set[int]] = {}
    calls = set()

    def tracer(frame, event, arg):
        fn = frame.f_code.co_filename
        if fn in tab_files:
            def local(f, ev, a):
                if ev == "line":
                    lines.setdefault(f.f_code.co_filename, set()).add(f.f_lineno)
                return local
            lines.setdefault(fn, set()).add(frame.f_lineno)
            return local
        return None

    guard_file = os.path.normcase(str(Path(DOMAIN_DIR) / "signals" / "errors.py"))

    def guard(f):  # entry checks and decorators of errors.py sit between a tab and the engine
        return f is not None and os.path.normcase(f.f_code.co_filename) == guard_file and f.f_code.co_name != "__init__"

    def prof(frame, event, arg):
        if event == "call" and frame.f_code.co_filename.startswith(DOMAIN_DIR) and not guard(frame):
            caller = frame.f_back
            while guard(caller):
                caller = caller.f_back
            if caller is not None and caller.f_code.co_filename in watched:
                calls.add((frame.f_code.co_qualname, os.path.basename(frame.f_code.co_filename),
                           os.path.basename(caller.f_code.co_filename)))

    from academic_core.ui.signals_lab import SignalsLabPanel

    sys.settrace(tracer)
    threading.settrace(tracer)
    sys.setprofile(prof)
    threading.setprofile(prof)
    try:
        panel = SignalsLabPanel()
        panel.resize(1200, 800)
        panel.show()
        qapp.processEvents()
        for i in range(panel.tabs.count() if hasattr(panel.tabs, "count") else 0):
            panel.tabs.setCurrentIndex(i)
            qapp.processEvents()
        done = run_actions(panel, qapp, extra_actions)
        run_bare_guards()
    finally:
        sys.settrace(None)
        threading.settrace(None)
        sys.setprofile(None)
        threading.setprofile(None)
    panel.close()
    panel.deleteLater()
    values = record.pop("__values__", {})
    return dict(types=record, values=values, lines=lines, calls=calls, done=done, played=played,
                panel_cls=SignalsLabPanel)


def call_lines(module: str) -> dict[int, str]:
    """Line -> normalized source of every line inside a method that holds a call."""
    path = UI / f"{module}.py"
    src = path.read_text(encoding="utf-8")
    src_lines = src.splitlines()
    out = {}
    for fn in [n for n in ast.walk(ast.parse(src)) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        for n in ast.walk(fn):
            if isinstance(n, ast.Call):
                out.setdefault(n.lineno, " ".join(src_lines[n.lineno - 1].split()))
    return out


# --------------------------------------------------------------------------
# static data-flow over the 20 mixins as one class
# --------------------------------------------------------------------------

DISPLAY_METHODS = {"setText", "setHtml", "setToolTip", "setPlainText", "append", "insertHtml", "setWindowTitle",
                   "setTitle", "setPlaceholderText", "showMessage", "setStatusTip"}


def _names(n) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _self_attrs(n) -> set[str]:
    return {x.attr for x in ast.walk(n) if isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name)
            and x.value.id == "self"}


MUTATORS = {"append", "extend", "insert", "update", "setdefault", "add", "appendleft", "extendleft"}


def _container_root(n) -> tuple[set[str], set[str]]:
    """Root of a container expression: ``x`` in ``x[k][j]``, ``self.d`` in
    ``self.d[k]`` -> (local names, self attributes)."""
    while isinstance(n, ast.Subscript) or (isinstance(n, ast.Attribute) and not (
            isinstance(n.value, ast.Name) and n.value.id == "self")):
        n = n.value
    if isinstance(n, ast.Name) and n.id != "self":
        return {n.id}, set()
    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self":
        return set(), {n.attr}
    return set(), set()


def _partial_target(n):
    """``partial(self.m, a, b)`` / ``functools.partial(self.m, ...)`` ->
    a synthetic call ``self.m(a, b)`` (Qt then calls it from a signal)."""
    f = n.func
    if not ((isinstance(f, ast.Name) and f.id == "partial") or (isinstance(f, ast.Attribute) and f.attr == "partial")):
        return None
    if not n.args:
        return None
    tgt = n.args[0]
    if isinstance(tgt, ast.Attribute) and isinstance(tgt.value, ast.Name) and tgt.value.id == "self":
        return ast.Call(func=tgt, args=list(n.args[1:]), keywords=list(n.keywords))
    return None


def _self_calls(n) -> list[ast.Call]:
    """Calls ``self.m(...)`` (lambda bodies included, since ast.walk enters
    them) and ``partial(self.m, ...)`` as if they were ``self.m(...)``."""
    out = []
    for x in ast.walk(n):
        if isinstance(x, ast.Call):
            if (isinstance(x.func, ast.Attribute) and isinstance(x.func.value, ast.Name)
                    and x.func.value.id == "self"):
                out.append(x)
            else:
                syn = _partial_target(x)
                if syn is not None:
                    out.append(syn)
    return out


def is_svc_call(n) -> bool:
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "svc"
            and isinstance(n.func.value.value, ast.Name) and n.func.value.value.id == "self")


class Method:
    def __init__(self, module, src, fn):
        self.module, self.src, self.fn = module, src, fn
        self.params = [a.arg for a in fn.args.args[1:]] + [a.arg for a in fn.args.kwonlyargs]
        self.assigns = []  # (local names, self attrs, value)
        for n in ast.walk(fn):
            if isinstance(n, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                value = n.value
                if value is None:
                    continue
                names, attrs = set(), set()
                for t in targets:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            names.add(x.id)
                        elif isinstance(x, ast.Attribute) and isinstance(x.value, ast.Name) and x.value.id == "self":
                            attrs.add(x.attr)
                if isinstance(n, ast.AugAssign):
                    value = ast.BinOp(left=targets[0], op=n.op, right=n.value)
                self.assigns.append((names, attrs, value))
            elif isinstance(n, (ast.For, ast.comprehension)):
                names = {x.id for x in ast.walk(n.target) if isinstance(x, ast.Name)}
                self.assigns.append((names, set(), n.iter))
            elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTATORS):
                # x.append(v), self.d.update(...), x[k].extend(v): the container
                # (its root name or self attribute) holds v from now on
                names, attrs = _container_root(n.func.value)
                if names or attrs:
                    self.assigns.append((names, attrs, ast.Tuple(elts=list(n.args) + [k.value for k in n.keywords],
                                                                 ctx=ast.Load())))
            elif isinstance(n, ast.Lambda):
                # lambda _, v=expr: self.m(v): the default binds v
                a = n.args
                for arg, default in zip(a.args[len(a.args) - len(a.defaults):], a.defaults):
                    self.assigns.append(({arg.arg}, set(), default))
                for arg, default in zip(a.kwonlyargs, a.kw_defaults):
                    if default is not None:
                        self.assigns.append(({arg.arg}, set(), default))
        self.returns = [n.value for n in ast.walk(fn) if isinstance(n, ast.Return) and n.value is not None]


def load_methods() -> dict[str, list[Method]]:
    methods: dict[str, list[Method]] = {}
    for module in TAB_MODULES:
        src = (UI / f"{module}.py").read_text(encoding="utf-8")
        for node in ast.parse(src).body:
            if isinstance(node, ast.ClassDef):
                for fn in node.body:
                    if isinstance(fn, ast.FunctionDef):
                        methods.setdefault(fn.name, []).append(Method(module, src, fn))
    return methods


def _propagate(methods, seed_bad, sink_engine=False):
    """Fixed point of 'tainted' over locals, self attributes, method returns
    and parameters. ``seed_bad(method, expr)`` says whether an expression is a
    source. Values returned by a self.svc call are never tainted (the engine
    computed them) unless ``sink_engine``: then the propagation is forward,
    through the svc call too, which is what 'reaches engine input' needs."""
    t_local = {id(m): set() for ms in methods.values() for m in ms}
    t_attr: set[str] = set()
    t_ret: set[str] = set()
    t_param = {id(m): set() for ms in methods.values() for m in ms}

    def bad(m, expr) -> bool:
        if not sink_engine and is_svc_call(expr):
            return False
        if seed_bad(m, expr):
            return True
        if _names(expr) & (t_local[id(m)] | t_param[id(m)]):
            return True
        if _self_attrs(expr) & t_attr:
            return True
        return any(c.func.attr in t_ret for c in _self_calls(expr))

    changed = True
    while changed:
        changed = False
        for name, ms in methods.items():
            for m in ms:
                for names, attrs, value in m.assigns:
                    if bad(m, value):
                        if not names <= t_local[id(m)]:
                            t_local[id(m)] |= names
                            changed = True
                        if not attrs <= t_attr:
                            t_attr |= attrs
                            changed = True
                if name not in t_ret and any(bad(m, r) for r in m.returns):
                    t_ret.add(name)
                    changed = True
                for c in _self_calls(m.fn):
                    for callee in methods.get(c.func.attr, []):
                        for i, a in enumerate(c.args):
                            if i < len(callee.params) and bad(m, a) and callee.params[i] not in t_param[id(callee)]:
                                t_param[id(callee)].add(callee.params[i])
                                changed = True
                        for kw in c.keywords:
                            if kw.arg in callee.params and bad(m, kw.value) and kw.arg not in t_param[id(callee)]:
                                t_param[id(callee)].add(kw.arg)
                                changed = True
    return bad


def display_exprs(m: Method) -> list:
    """Expressions whose value ends up as text: f-string fields, arguments of
    str()/format()/repr(), %-formatting operands and arguments of the
    widget text setters."""
    out = []
    for n in ast.walk(m.fn):
        if isinstance(n, ast.FormattedValue):
            out.append(n.value)
        elif isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name) and n.func.id in ("str", "format", "repr"):
                out += n.args
            elif isinstance(n.func, ast.Attribute) and n.func.attr == "format" and is_str(n.func.value):
                out += n.args + [k.value for k in n.keywords]
            elif isinstance(n.func, ast.Attribute) and n.func.attr in DISPLAY_METHODS:
                out += [a for a in n.args if not is_str(a)]
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and is_str(n.left):
            out.append(n.right)
    return out


def engine_input_exprs(m: Method, domain_types: set[str]) -> list:
    """Arguments of self.svc calls and of domain data-type constructors."""
    out = []
    for n in ast.walk(m.fn):
        if isinstance(n, ast.Call) and (is_svc_call(n) or (isinstance(n.func, ast.Name) and n.func.id in domain_types)):
            out += n.args + [k.value for k in n.keywords]
    return out


def flow_analysis(is_ok_arith, domain_types: set[str]):
    """(display_violations, reaches_engine) where display_violations lists
    shown values derived from arithmetic that is not U/I, and reaches_engine
    maps (module, segment) -> bool for every outermost arithmetic expression."""
    methods = load_methods()

    def outer(expr):
        found = []

        def visit(n, inside=False):
            b = is_arith(n)
            if b and not inside:
                found.append(n)
            for c in ast.iter_child_nodes(n):
                visit(c, inside or b)
        visit(expr)
        return found

    bad = _propagate(methods, lambda m, e: any(not is_ok_arith(b) for b in outer(e)))
    violations = []
    for name, ms in methods.items():
        for m in ms:
            for e in display_exprs(m):
                if bad(m, e):
                    violations.append((m.module, name, seg_of(m.src, e)))

    reaches = {}
    for name, ms in methods.items():
        for m in ms:
            for b in outer(m.fn):
                key = (m.module[:-4], seg_of(m.src, b))
                target = id(b)
                fwd = _propagate(methods, lambda mm, e, t=target: any(id(x) == t for x in ast.walk(e)),
                                 sink_engine=True)
                hit = any(fwd(mm, e) for ms2 in methods.values() for mm in ms2
                          for e in engine_input_exprs(mm, domain_types))
                reaches[key] = reaches.get(key, False) or hit
    return violations, reaches


# --------------------------------------------------------------------------
# widget drawing arithmetic: every outermost arithmetic expression of the
# Signals widget modules classified by where its value goes (2026-12-20)
# --------------------------------------------------------------------------

#: Qt/QPainter calls whose numeric arguments are pixel geometry or style.
GEOMETRY_CALLS = {
    "QRectF", "QRect", "QPointF", "QPoint", "QLineF", "QLine", "QSizeF", "QSize", "QPolygonF", "QColor", "QFont",
    "QPen", "QBrush", "QLinearGradient", "QRadialGradient", "QPainterPath", "QImage", "QPixmap", "QTransform",
    "drawLine", "drawLines", "drawRect", "drawRects", "drawEllipse", "drawRoundedRect", "drawPolyline", "drawPolygon",
    "drawPath", "fillRect", "drawPoint", "drawPoints", "drawArc", "drawPie", "drawChord", "drawImage", "drawPixmap",
    "setClipRect", "moveTo", "lineTo", "cubicTo", "quadTo", "addRect", "addEllipse", "addRoundedRect", "arcTo",
    "addPolygon", "closeSubpath", "setColorAt", "lighter", "darker", "translate", "rotate", "scale", "setOpacity",
    "setPointSize", "setPointSizeF", "setPixelSize", "setWidth", "setWidthF", "setAlpha", "setAlphaF", "fromRgbF",
    "fromRgb", "fromHsvF", "fromHsv", "setRgb", "setRgbF", "setMinimumHeight", "setMinimumWidth", "setFixedHeight",
    "setFixedWidth", "setMinimumSize", "resize", "setGeometry", "adjusted", "setX", "setY", "setHeight", "setTop",
    "setBottom", "setLeft", "setRight", "setDashPattern", "setDashOffset", "horizontalAdvance", "elidedText",
    "setStretch", "setSpacing", "setContentsMargins", "move", "setCursor", "update", "scroll", "setPixel",
    "setPixelColor", "rgba", "_rgba", "_tok", "fill", "setRenderHint", "setValue", "setRange", "setSingleStep",
    "setPageStep", "sleep", "start", "setInterval", "singleShot", "svg_clip_def", "svg_polylines", "contains",
    "setMaximumHeight", "setMaximumWidth", "addWidget", "heightForWidth", "moveRight",
    "isinstance", "all", "any",
}
#: SVG helpers that receive a local value->pixel mapping as an argument and
#: use its result only as a coordinate (signals_plot_common).
MAPPER_SINKS = {"svg_polylines", "svg_y_ticks", "svg_x_ticks"}
#: Calls whose argument becomes visible text.
TEXT_CALLS = {"drawText", "svg_text", "setToolTip", "setText", "setAccessibleName", "setAccessibleDescription",
              "setStatusTip", "setHtml", "setPlainText", "setWindowTitle", "showText"}
#: Calls that format an axis tick label (value drawn at its own position:
#: checked by the label-inversion tests, which fit value->pixel from them).
TICK_CALLS = {"fmt_tick", "svg_x_ticks", "svg_y_ticks", "nice_ticks", "tb_label"}
#: Numeric helpers that pass a value through unchanged in kind.
PASS_THROUGH = {"min", "max", "abs", "int", "float", "round", "clamp", "sorted", "sum", "list", "tuple",
                "floor", "ceil", "isfinite", "is_finite", "hypot", "sqrt", "log10", "exp", "cos", "sin", "atan2",
                "radians", "degrees", "copysign", "fmod", "trunc", "complex", "divmod", "pow", "join", "str",
                "format", "set", "finite_values"}
CONTROL = (ast.Compare, ast.If, ast.While, ast.IfExp, ast.Assert, ast.BoolOp, ast.UnaryOp)


def _fname(call) -> str:
    f = call.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def _in_svg_text_content(js: ast.JoinedStr, field) -> bool:
    """True when ``field`` of an f-string is markup text content (inside
    <text>...</text> or <title>...</title>), or the f-string has no markup."""
    parts = []
    for v in js.values:
        if isinstance(v, ast.Constant):
            parts.append(str(v.value))
        else:
            parts.append("\x00F\x00" if v is field else "\x00")
    s = "".join(parts)
    if "<" not in s:
        return True
    pos = s.find("\x00F\x00")
    before = s[:pos]
    open_t = max(before.rfind("<text"), before.rfind("<title"), before.rfind("<tspan"))
    close_t = max(before.rfind("</text"), before.rfind("</title"), before.rfind("</tspan"))
    if open_t <= close_t:
        return False
    return ">" in before[open_t:]  # past the opening tag: content, not an attribute


class WidgetModule:
    def __init__(self, module: str):
        self.module = module
        self.src = (UI / f"{module}.py").read_text(encoding="utf-8")
        self.tree = ast.parse(self.src)
        self.parent = {}
        for p in ast.walk(self.tree):
            for c in ast.iter_child_nodes(p):
                self.parent[c] = p
        self.local_defs = {n.name for n in ast.walk(self.tree) if isinstance(n, (ast.FunctionDef, ast.Lambda))
                           and isinstance(n, ast.FunctionDef)}
        self._ep = None  # when a set: D endpoints reached are recorded here

    def _d(self, kind, what):
        if self._ep is not None:
            self._ep.add((kind, what))
        return {"D"}

    def d_endpoints(self, node) -> set[tuple[str, str]]:
        """Where a D value of ``node`` leaves the module: ("call", callee),
        ("return", function), ("attr", self attribute never read in the
        module), ("yield", function), ("container", receiver)."""
        self._ep = set()
        try:
            self.sinks(node)
            return self._ep
        finally:
            self._ep = None

    def enclosing_fn(self, n):
        while n is not None and not isinstance(n, (ast.FunctionDef, ast.Lambda)):
            n = self.parent.get(n)
        return n

    def sinks(self, node, depth=0, seen=None) -> set[str]:
        """Kinds of place ``node``'s value reaches: G (geometry/style/control),
        T (an axis tick label), X (other visible text), D (data handed on: another call, a return to a
        caller outside the module, a stored attribute read elsewhere),
        ? (not resolved)."""
        seen = set() if seen is None else seen
        if id(node) in seen or depth > 12:
            return set()
        seen.add(id(node))
        n, p = node, self.parent.get(node)
        while True:
            if p is None:
                return {"?"}
            if is_arith(p) or isinstance(p, (ast.BinOp, ast.JoinedStr)) and n is not None and not isinstance(
                    p, ast.JoinedStr) or isinstance(p, (ast.List, ast.Tuple, ast.Set, ast.Dict, ast.Starred, ast.ListComp,
                                             ast.GeneratorExp, ast.comprehension, ast.keyword, ast.Attribute)):
                if isinstance(p, ast.comprehension) and n is not p.iter:
                    return {"G"}  # a filter: control
                if isinstance(p, ast.Attribute):  # x.real, rect.width(): a property of the value
                    pass
                n, p = p, self.parent.get(p)
                continue
            if isinstance(p, ast.IfExp) and n is not p.test:
                n, p = p, self.parent.get(p)
                continue
            if isinstance(p, ast.Call) and n is not p.func and _fname(p) in PASS_THROUGH:
                n, p = p, self.parent.get(p)
                continue
            if isinstance(p, ast.Call) and n is not p.func and _fname(p) in self.local_defs - TICK_CALLS:
                # local helper (sx, sy, to_screen, _map): its result carries on
                n, p = p, self.parent.get(p)
                continue
            break
        if isinstance(p, CONTROL) or isinstance(p, (ast.Slice, ast.Subscript)):
            return {"G"}
        if isinstance(p, ast.Lambda):
            # a lambda in a widget module is a value->pixel mapping (sx_fn,
            # svg tick mappers) or a sort/min key: its body is geometry/control
            return {"G"}
        if isinstance(p, ast.Call):
            name = _fname(p)
            if n is p.func:
                return {"G"}
            if name == "drawText":
                return {"X"} if p.args and n is p.args[-1] else {"G"}
            if name in TICK_CALLS:
                return {"T"}
            if name in TEXT_CALLS:
                return {"X"}
            if name in GEOMETRY_CALLS:
                return {"G"}
            if name in ("range", "enumerate", "zip", "len", "isnan", "isinf"):
                return {"G"}
            if name in ("append", "extend", "insert") and isinstance(p.func, ast.Attribute):
                return self._uses_of_container(p.func.value, depth, seen)
            return self._d("call", ast.unparse(p.func))
        if isinstance(p, ast.FormattedValue):
            js = self.parent.get(p)
            if not any(isinstance(v, ast.Constant) and "<" in str(v.value) for v in js.values):
                # a plain string ("x,y" pairs, a label): it goes where the string goes
                return self.sinks(js, depth + 1, seen) or {"G"}
            return {"X"} if _in_svg_text_content(js, p) else {"G"}
        if isinstance(p, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = p.targets if isinstance(p, ast.Assign) else [p.target]
            out = set()

            def bound(t):
                # the names an assignment binds: x, (a, b), *c, self.attr; for
                # x[i] = v / self.a[i] = v the container x / self.a (never the
                # bare ``self`` of an attribute target)
                if isinstance(t, (ast.Tuple, ast.List)):
                    for e in t.elts:
                        yield from bound(e)
                elif isinstance(t, ast.Starred):
                    yield from bound(t.value)
                elif isinstance(t, ast.Subscript):
                    yield from bound(t.value)
                elif isinstance(t, ast.Name):
                    yield ("name", t.id)
                elif isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                    yield ("attr", t.attr)
                elif isinstance(t, ast.Attribute):
                    yield ("other", ast.unparse(t))
            for t in targets:
                for kind, what in bound(t):
                    if kind == "name":
                        out |= self._uses_of_name(what, p, depth, seen)
                    elif kind == "attr":
                        out |= self._uses_of_attr(what, depth, seen)
                    else:
                        out |= self._d("store", what)
            return out or {"G"}  # assigned and never read
        if isinstance(p, ast.Return):
            fn = self.enclosing_fn(p)
            if isinstance(fn, ast.FunctionDef):
                outer = self.enclosing_fn(self.parent.get(fn))
                where = outer if isinstance(outer, ast.FunctionDef) else self.tree  # nested helpers: own scope
                calls = [c for c in ast.walk(where) if isinstance(c, ast.Call) and _fname(c) == fn.name
                         and isinstance(c.func, ast.Name) == (where is not self.tree or isinstance(c.func, ast.Name))]
                out = set()
                for c in calls:
                    out |= self.sinks(c, depth + 1, seen)
                passed = [c for c in ast.walk(where) if isinstance(c, ast.Call) and any(
                    isinstance(x, ast.Name) and x.id == fn.name for x in list(c.args) + [k.value for k in c.keywords])]
                for c in passed:  # the function handed to a helper by name
                    out |= {"G"} if _fname(c) in MAPPER_SINKS else self._d("passed", f"{fn.name}->{_fname(c)}")
                if calls or passed:
                    return out  # empty only when every use was already visited on this path
                return self._d("return", fn.name)  # returned to code outside the module
            return self._d("return", "<lambda>")
        if isinstance(p, (ast.For, ast.Yield)):
            if isinstance(p, ast.For) and n is p.iter:
                out = set()
                for x in ast.walk(p.target):
                    if isinstance(x, ast.Name):
                        out |= self._uses_of_name(x.id, p, depth, seen)
                return out or {"G"}
            return self._d("yield", getattr(self._scope(p), "name", "<module>"))
        if isinstance(p, ast.Expr):
            return {"G"}
        return {"?"}

    def _scope(self, node):
        fn = self.enclosing_fn(node)
        while isinstance(fn, ast.Lambda):
            fn = self.enclosing_fn(self.parent.get(fn))
        return fn or self.tree

    def _uses_of_name(self, name, at, depth, seen):
        scope = self._scope(at)
        out = set()
        for x in ast.walk(scope):
            if isinstance(x, ast.Name) and x.id == name and isinstance(x.ctx, ast.Load):
                out |= self.sinks(x, depth + 1, seen)
        return out

    def _uses_of_attr(self, attr, depth, seen):
        out = set()
        for x in ast.walk(self.tree):
            if (isinstance(x, ast.Attribute) and x.attr == attr and isinstance(x.value, ast.Name)
                    and x.value.id == "self" and isinstance(x.ctx, ast.Load)):
                out |= self.sinks(x, depth + 1, seen)
        return out or self._d("attr", attr)  # stored for code outside the module (tables, tests)

    def _uses_of_container(self, recv, depth, seen):
        if isinstance(recv, ast.Name):
            return self._uses_of_name(recv.id, recv, depth, seen) or {"G"}
        if isinstance(recv, ast.Attribute) and isinstance(recv.value, ast.Name) and recv.value.id == "self":
            return self._uses_of_attr(recv.attr, depth, seen)
        return self._d("container", ast.unparse(recv))

    def outer_arith(self):
        found = []

        def visit(n, inside=False):
            b = is_arith(n)
            if b and not inside:
                found.append(n)
            for c in ast.iter_child_nodes(n):
                visit(c, inside or b)
        visit(self.tree)
        return found

    def tick_names(self, fn) -> set[str]:
        """Loop variables over a tick generator (a call or name with 'tick'
        in it) and while-loop tick counters: axis label values, verified by
        the SIG-GAP-01 label-inversion tests where the widget is listed."""
        out = set()
        if fn is None:
            return out
        for n in ast.walk(fn):
            if isinstance(n, (ast.For, ast.comprehension)):
                names = [_fname(c) for c in ast.walk(n.iter) if isinstance(c, ast.Call)]
                names += [x.id for x in ast.walk(n.iter) if isinstance(x, ast.Name)]
                if any("tick" in s.lower() for s in names):
                    out |= {x.id for x in ast.walk(n.target) if isinstance(x, ast.Name)}
            if isinstance(n, ast.While):
                tn = {x.id for x in ast.walk(n.test) if isinstance(x, ast.Name)}
                for b in n.body:
                    for x in ast.walk(b):
                        if isinstance(x, (ast.Assign, ast.AugAssign)):
                            ts = x.targets if isinstance(x, ast.Assign) else [x.target]
                            out |= {t.id for t in ts if isinstance(t, ast.Name) and t.id in tn}
        return out


def widget_arithmetic(modules=None):
    """[(module, function, segment, sinks, uses_tick_name)] for every
    outermost arithmetic expression of the Signals widget modules."""
    out = []
    for module in (modules or signals_widget_modules()):
        wm = WidgetModule(module)
        for b in wm.outer_arith():
            fn = wm._scope(b)
            fname = fn.name if isinstance(fn, ast.FunctionDef) else "<module>"
            ticks = wm.tick_names(fn if isinstance(fn, ast.FunctionDef) else None)
            out.append((module, fname, seg_of(wm.src, b), wm.sinks(b), bool(_names(b) & ticks), b))
    return out


def widget_d_endpoints(modules=None):
    """[(module, function, segment, endpoints)] for every outermost widget
    arithmetic expression whose value is handed on (sink kind D); each
    endpoint names where the value leaves the module (see d_endpoints)."""
    out = []
    for module in (modules or signals_widget_modules()):
        wm = WidgetModule(module)
        for b in wm.outer_arith():
            if "D" not in wm.sinks(b):
                continue
            fn = wm._scope(b)
            fname = fn.name if isinstance(fn, ast.FunctionDef) else "<module>"
            out.append((module, fname, seg_of(wm.src, b), wm.d_endpoints(b)))
    return out
