# SPDX-License-Identifier: MIT
"""Opt-in startup timing instrumentation (measurement only, no behavior change).

Enable with ``ACORE_STARTUP_PROFILE=1``. With the flag off, ``mark()`` is a
no-op and ``report()`` writes nothing. Timings are wall-clock milliseconds
from the first mark; no application data, paths or secrets are recorded.
"""

from __future__ import annotations

import os
import sys
import time

FLAG = "ACORE_STARTUP_PROFILE"

_enabled = False
_t0 = 0.0
_marks: list[tuple[str, float]] = []


def reset(enabled: bool | None = None) -> None:
    """Restart the timeline. Tests pass ``enabled`` explicitly."""
    global _enabled, _t0, _marks
    _enabled = bool(os.environ.get(FLAG)) if enabled is None else bool(enabled)
    _t0 = time.perf_counter() if _enabled else 0.0
    _marks = []


def enabled() -> bool:
    return _enabled


def mark(label: str) -> None:
    """Record a checkpoint; free when instrumentation is off."""
    if not _enabled:
        return
    _marks.append((label, (time.perf_counter() - _t0) * 1000.0))


def lines() -> list[str]:
    out: list[str] = []
    previous = 0.0
    for label, ms in _marks:
        out.append(f"{label:<22} {ms:9.1f} ms  (+{ms - previous:8.1f} ms)")
        previous = ms
    return out


def report(stream=None) -> None:
    """Print the timeline once. Never prints when instrumentation is off."""
    if not _enabled:
        return
    target = stream if stream is not None else sys.stderr
    target.write("AcademicCore arranque (ACORE_STARTUP_PROFILE)\n")
    for line in lines():
        target.write(line + "\n")
    target.flush()


reset()
