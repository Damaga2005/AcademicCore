# SPDX-License-Identifier: MIT
"""Run the real SignalsLab panel under a real screen reader (Orca) and record
what it says (SIG-GAP-01, §19.7).

Stack, all real except the audio device:
  Xvfb (X server) → D-Bus session → AT-SPI bus → Qt's AT-SPI bridge
  (``QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1``, ``xcb``) → Orca 46 → speech.

Keys are real X11 key events (``xdotool``), so focus moves, the context menu
opens and the table is navigated exactly as a keyboard user would do it; the
app does not move focus after the initial one.

The container has no sound card, so speech-dispatcher's audio is replaced by
a no-op in Orca's user customizations. What Orca decides to say is logged by
Orca itself as ``SPEECH OUTPUT: '…'`` before that layer, and that log is what
this tool returns. This verifies Orca's speech *generation*, not audio.

Usage::

    python tools/signals_screen_reader_session.py out.json

Prints a JSON document ``{"events": [["key"|"speech", text], …]}``. Exit 2 if
a prerequisite is missing (Xvfb, dbus-run-session, at-spi-bus-launcher,
orca, xdotool, a Python with ``pyatspi``).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AT_SPI_LAUNCHER = "/usr/libexec/at-spi-bus-launcher"
ORCA = "/usr/bin/orca"
#: the scenario: real key presses, in order (xdotool key names)
KEYS = (
    "shift+F10",            # context menu of the focused plot
    "Down", "Down", "Down", "Down",  # Exportar SVG/PNG/CSV… → Tabla de valores…
    "Return",               # open the navigable value table
    "Down", "Down",         # next rows
    "Right",                # next column
    "Escape",               # close the table
    "@refocus",             # the window manager re-activates the main window
    "ctrl+Tab",             # next graph page: the ROC plot
    "Tab",                  # next control: the results browser
)
KEY_PAUSE_S = 2.5

ORCA_CUSTOMIZATIONS = '''
from orca import debug
debug.debugFile = open({log!r}, "a", buffering=1)
# No audio device: speech-dispatcher commands are dropped. Orca logs what it
# says ("SPEECH OUTPUT") before this layer.
from orca import speechdispatcherfactory as _sdf
def _no_audio(self, command, *args, **kwargs):
    name = getattr(command, "__name__", "")
    if name == "get_language":
        return "es"
    if name.startswith("get_"):
        return 0
    return None
_sdf.SpeechServer._send_command = _no_audio
'''

APP = r'''
import sys
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMainWindow
from academic_core.ui.signals_lab import SignalsLabPanel
app = QApplication(sys.argv)
win = QMainWindow(); win.setWindowTitle("SignalsLab")
panel = SignalsLabPanel(); win.setCentralWidget(panel)
panel.tabs.setCurrentIndex(12)  # 13. Procesos, Deteccion y Estimacion
win.resize(1400, 900); win.show(); win.activateWindow()
QTimer.singleShot(300, panel.plot_stochastic.setFocus)  # starting point only
QTimer.singleShot(int(sys.argv[1]) * 1000, app.quit)
sys.exit(app.exec())
'''


def _pyatspi_python() -> str | None:
    for exe in ("python3.12", "python3", "python3.11", "python3.13"):
        p = shutil.which(exe)
        if p and subprocess.run([p, "-I", "-c", "import pyatspi"], capture_output=True).returncode == 0:
            return p
    return None


def missing_prerequisites() -> list[str]:
    miss = [t for t in ("Xvfb", "dbus-run-session", "xdotool") if not shutil.which(t)]
    miss += [p for p in (AT_SPI_LAUNCHER, ORCA) if not os.path.exists(p)]
    if _pyatspi_python() is None:
        miss.append("python con pyatspi")
    return miss


def _free_display() -> int:
    for n in range(90, 140):
        if not os.path.exists(f"/tmp/.X11-unix/X{n}") and not os.path.exists(f"/tmp/.X{n}-lock"):
            return n
    raise RuntimeError("sin display X libre")


def run_session(keys=KEYS) -> list[tuple[str, str]]:
    """Run the scenario; return ``[(kind, text)]`` in time order."""
    py_at = _pyatspi_python()
    work = Path(tempfile.mkdtemp(prefix="signals_orca_"))
    prefs = work / "prefs"; prefs.mkdir()
    log = work / "orca.log"
    (prefs / "orca-customizations.py").write_text(ORCA_CUSTOMIZATIONS.format(log=str(log)))
    (work / "app.py").write_text(APP)
    app_secs = int(14 + KEY_PAUSE_S * len(keys) + 6)
    def _step(k):
        if k == "@refocus":  # Xvfb has no window manager: do its job
            return f'xdotool windowactivate --sync $WID 2>/dev/null || xdotool windowfocus --sync $WID; sleep 1'
        return (f'echo "$(date +%s.%N) {k}" >> {work}/keys.log; '
                f'xdotool key --clearmodifiers {k}; sleep {KEY_PAUSE_S}')
    key_lines = "\n".join(_step(k) for k in keys)
    script = f"""
{AT_SPI_LAUNCHER} --launch-immediately >/dev/null 2>&1 &
sleep 1
gsettings set org.gnome.desktop.interface toolkit-accessibility true 2>/dev/null
{py_at} {ORCA} -u {prefs} --debug-file={log} > {work}/orca.out 2>&1 &
OP=$!
sleep 6
cd {ROOT}
QT_QPA_PLATFORM=xcb QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 PYTHONPATH=src {sys.executable} {work}/app.py {app_secs} > {work}/app.log 2>&1 &
AP=$!
sleep 10
WID=$(xdotool search --name '^SignalsLab$' | head -1)
[ -n "$WID" ] && xdotool windowfocus --sync $WID 2>/dev/null
{key_lines}
sleep 2
kill $AP 2>/dev/null; sleep 1
kill -9 $OP 2>/dev/null
pkill -9 -f '^/usr/bin/speech-dispatcher' 2>/dev/null
pkill -9 -f 'speech-dispatcher-modules' 2>/dev/null
true
"""
    disp = _free_display()
    env = dict(os.environ, DISPLAY=f":{disp}")
    xvfb = subprocess.Popen(["Xvfb", f":{disp}", "-screen", "0", "1600x1000x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.0)
        subprocess.run(["dbus-run-session", "--", "bash", "-c", script], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=app_secs + 60)
    finally:
        xvfb.send_signal(signal.SIGTERM)
        xvfb.wait(timeout=10)
    return _merge(log, work / "keys.log")


_SPEECH = re.compile(r"^(\d\d):(\d\d):(\d\d\.\d+) - SPEECH OUTPUT: '(.*)' \{")


def _merge(log: Path, keys_log: Path) -> list[tuple[str, str]]:
    ev = []
    day0 = None
    if keys_log.exists():
        for line in keys_log.read_text().splitlines():
            t, k = line.split(" ", 1)
            ev.append((float(t), "key", k))
    if log.exists():
        lt = time.localtime()
        day0 = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        for line in log.read_text(errors="replace").splitlines():
            m = _SPEECH.match(line)
            if m:
                h, mi, s, text = m.groups()
                ev.append((day0 + int(h) * 3600 + int(mi) * 60 + float(s), "speech", text))
    ev.sort(key=lambda e: e[0])
    return [(k, t) for _, k, t in ev]


def main(argv: list[str]) -> int:
    miss = missing_prerequisites()
    if miss:
        print("faltan: " + ", ".join(miss), file=sys.stderr)
        return 2
    events = run_session()
    doc = {"events": events}
    text = json.dumps(doc, ensure_ascii=False, indent=1)
    if len(argv) > 1:
        Path(argv[1]).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
