"""Plain-text decoding: BOM, UTF-8, then Windows-1252 (old Spanish/Catalan files)."""

from __future__ import annotations


def decode_text(data: bytes) -> str | None:
    """The text, or None when the bytes look binary."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError:
            return None
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    sample = data[:8192]
    if sum(b < 32 and b not in (9, 10, 12, 13) for b in sample) > len(sample) // 100:
        return None
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError:
        return None
