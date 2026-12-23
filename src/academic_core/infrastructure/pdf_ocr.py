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
#: word confidence (0-100) below which a line is noise: handwriting, stains, drawings
MIN_CONFIDENCE = 65


def reliable_text(tsv: str) -> str:
    """Lines of Tesseract's TSV output whose words it actually recognised."""
    lines: dict[tuple, list[tuple[str, float]]] = {}
    for row in tsv.splitlines()[1:]:
        cells = row.split("\t")
        if len(cells) < 12 or cells[0] != "5" or not cells[11].strip():
            continue
        lines.setdefault(tuple(cells[1:5]), []).append((cells[11].strip(), float(cells[10])))
    kept = []
    for words in lines.values():
        weight = sum(len(w) for w, _ in words)
        confidence = sum(len(w) * c for w, c in words) / weight
        if confidence >= MIN_CONFIDENCE and any(len(w) > 2 and w.isalnum() for w, _ in words):
            kept.append(" ".join(w for w, c in words if c >= MIN_CONFIDENCE / 2))
    return "\n".join(kept)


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
            done = subprocess.run([program, path, "stdout", "-l", languages, "tsv"], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False,
                                  env={**os.environ, "OMP_THREAD_LIMIT": "1"})  # pages run in parallel
        return reliable_text(done.stdout) if done.returncode == 0 else ""

    return read


#: below this confidence (0-100) a recognised word is left as it was scanned
SURE = 92.0


def available_line_reader() -> Callable[[bytes], list[tuple]] | None:
    """``read(png) -> [(text, left, top, right, bottom)]`` in pixels, sure lines only.

    A line is returned only when every one of its words was read with high
    confidence: retyping a doubtful word would change what the page says.
    """
    program = tesseract()
    if program is None:
        return None
    languages = _languages(program)

    def read(png: bytes) -> list[tuple]:
        with tempfile.TemporaryDirectory(prefix="acore-ocr-") as folder:
            path = os.path.join(folder, "page.png")
            with open(path, "wb") as handle:
                handle.write(png)
            try:
                done = subprocess.run([program, path, "stdout", "-l", languages, "tsv"], capture_output=True,
                                      text=True, encoding="utf-8", errors="replace", timeout=TIMEOUT_S, check=False,
                                      env={**os.environ, "OMP_THREAD_LIMIT": "1"})
            except subprocess.TimeoutExpired:
                return []  # the page stays as scanned
        lines: dict[tuple, list] = {}
        for row in done.stdout.splitlines()[1:]:
            cells = row.split("\t")
            if len(cells) == 12 and cells[0] == "5" and cells[11].strip():
                left, top, width, height = (int(v) for v in cells[6:10])
                lines.setdefault(tuple(cells[1:5]), []).append(
                    (cells[11], left, top, left + width, top + height, float(cells[10])))
        parts: list[list] = []
        for words in lines.values():
            parts.append([])
            for word in words:  # words far apart belong to different columns or boxes
                if parts[-1] and word[1] - parts[-1][-1][3] > 1.5 * (word[4] - word[2]):
                    parts.append([])
                parts[-1].append(word)
        out = []
        for words in parts:
            text = " ".join(w[0] for w in words)
            if min(w[5] for w in words) >= SURE and sum(c.isalpha() for c in text) >= 4:
                out.append((text, min(w[1] for w in words), min(w[2] for w in words),
                            max(w[3] for w in words), max(w[4] for w in words)))
        return out

    return read
