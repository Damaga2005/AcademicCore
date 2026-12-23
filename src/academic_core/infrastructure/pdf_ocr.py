"""OCR of the images inside a scanned PDF, with the local Tesseract program.

Optional: ``available_ocr()`` returns None when Tesseract is not installed.
Nothing leaves the machine.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Callable

from academic_core.infrastructure.vision import tesseract

TIMEOUT_S = 60
PREFERRED = ("spa", "cat", "eng")


def _languages(program: str) -> str:
    try:
        out = subprocess.run([program, "--list-langs"], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=15, check=False).stdout
    except (OSError, subprocess.TimeoutExpired):
        return "eng"
    have = {x.strip() for x in out.splitlines()[1:]}
    return "+".join(x for x in PREFERRED if x in have) or "eng"


def available_ocr() -> Callable[[bytes], str] | None:
    program = tesseract()
    if program is None:
        return None
    languages = _languages(program)

    def read(image_png: bytes) -> str:
        with tempfile.TemporaryDirectory(prefix="acore-ocr-") as folder:
            path = os.path.join(folder, "page.png")
            with open(path, "wb") as handle:
                handle.write(image_png)
            done = subprocess.run([program, path, "stdout", "-l", languages], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False)
        return done.stdout.strip() if done.returncode == 0 else ""

    return read
