# SPDX-License-Identifier: MIT
"""JPEG baseline (ITU-T T.81 / ISO 10918-1), grayscale 8-bit, sequential Huffman.

SIG-GAP-06 (2026-12-20). The image codec of ``media_compression`` estimated its
rate with a zero-order entropy; it now writes a real JFIF file that any JPEG
decoder reads, and this module also decodes such files.

Profile (anything else is rejected, never approximated):

* one component, 8-bit samples, baseline sequential DCT (SOF0; SOF1 with 8-bit
  tables and at most two Huffman tables per class is decoded too);
* Huffman coding; the encoder uses the example tables of Annex K.3 (Table K.3,
  K.5, luminance), the decoder any table carried by DHT;
* 8-bit quantization tables (DQT Pq = 0); restart intervals (DRI/RSTn) are
  decoded; progressive, lossless, hierarchical, arithmetic coding, 12-bit,
  colour/multi-component and 16-bit tables are refused.

Coding steps follow Wallace (1992, §7.3) and T.81 F.1.2: level shift −128, FDCT,
uniform quantization with rounding to nearest (ties away from zero, as the IJG
library does), DC differences, zig-zag AC run/size symbols with ZRL and EOB,
byte stuffing after 0xFF, 1-bit padding before markers.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from academic_core.domain.signals.discrete_transforms import _idct_blocks, dct_ii_2d, idct_ii_2d
from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed

# zig-zag scan: ZIGZAG[k] = natural (row-major) index of the k-th coefficient
ZIGZAG: Tuple[int, ...] = (
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
)

# Annex K.3, Table K.3 (luminance DC) and Table K.5 (luminance AC): BITS and HUFFVAL
DC_LUMINANCE_BITS = (0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0)
DC_LUMINANCE_VALUES = tuple(range(12))
AC_LUMINANCE_BITS = (0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7D)
AC_LUMINANCE_VALUES = (
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07,
    0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08, 0x23, 0x42, 0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0,
    0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28,
    0x29, 0x2A, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49,
    0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69,
    0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7,
    0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xB7, 0xB8, 0xB9, 0xBA, 0xC2, 0xC3, 0xC4, 0xC5,
    0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA, 0xE1, 0xE2,
    0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xEA, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8,
    0xF9, 0xFA,
)


def huffman_codes(bits: Sequence[int], values: Sequence[int]) -> Dict[int, Tuple[int, int]]:
    """Symbol → (code, length) from BITS/HUFFVAL (T.81 Annex C, Figures C.1-C.3)."""
    require_finite("huffman_codes", locals())
    if len(bits) != 16 or sum(bits) != len(values) or sum(bits) > 256:
        raise SignalsError(SignalsStatus.INVALID, "BITS must have 16 entries summing to len(HUFFVAL) <= 256")
    codes: Dict[int, Tuple[int, int]] = {}
    code, k = 0, 0
    for length in range(1, 17):
        for _ in range(bits[length - 1]):
            if values[k] in codes:
                raise SignalsError(SignalsStatus.INVALID, "repeated symbol in HUFFVAL")
            codes[values[k]] = (code, length)
            code += 1
            k += 1
        if code > (1 << length):
            raise SignalsError(SignalsStatus.INVALID, "BITS describe more codes than fit in the length")
        code <<= 1
    return codes


DC_LUMINANCE_CODES = huffman_codes(DC_LUMINANCE_BITS, DC_LUMINANCE_VALUES)
AC_LUMINANCE_CODES = huffman_codes(AC_LUMINANCE_BITS, AC_LUMINANCE_VALUES)


_isfinite = math.isfinite


def round_half_away(x: float) -> int:
    """Nearest integer, ties away from zero (T.81 eq. A-3 practice, IJG library).

    The float DCT yields exact ties with rounding residue (a flat 129 block
    gives DC = 7.999999999999998 instead of 8; libjpeg's integer FDCT gives
    exactly 8 and quantizes 8/16 to 1).  ``x`` is therefore snapped to 9
    decimals first, so residue below 1e-9 cannot flip a tie.
    """
    if x.__class__ is float and -1e6 < x < 1e6:
        half_up = abs(x) + 0.5
        # farther than 1e-6 from a tie, snapping to 9 decimals cannot change the integer
        if 1e-6 < half_up % 1.0 < 1.0 - 1e-6:
            return int(half_up) if x >= 0 else -int(half_up)
    if x.__class__ is not float or not _isfinite(x):  # the common case needs no guard
        require_finite("round_half_away", locals())
    x = round(float(x), 9)
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def magnitude_category(v: int) -> int:
    """SSSS: number of bits of |v| (Table F.1/F.2)."""
    return abs(int(v)).bit_length()


@engine_entry
def amplitude_bits(v: int, size: int) -> str:
    """Additional bits of v (F.1.2.1: negative values as v − 1 in ``size`` bits)."""
    if size == 0:
        return ""
    return format(v if v >= 0 else v + (1 << size) - 1, f"0{size}b")


# ---------------------------------------------------------------------------
# One block
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class BlockCoding:
    """One 8×8 block through the baseline pipeline (all in natural order)."""

    dct: List[List[float]]          # FDCT of the level-shifted samples
    quantized: List[List[int]]      # normalized quantized coefficients Sq
    dequantized: List[List[int]]    # Sq·Q (input of the IDCT)
    reconstructed: List[List[int]]  # IDCT + 128, rounded and clamped to [0, 255]
    dc_difference: int
    symbols: Tuple[str, ...]        # "(SIZE)(AMP)" and "(RUN,SIZE)(AMP)" as Wallace writes them
    bits: str                       # entropy-coded bits with the Annex K luminance tables


def _check_table(table: Sequence[Sequence[int]]) -> None:
    if len(table) != 8 or any(len(r) != 8 for r in table):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "quantization table must be 8x8")
    if any(not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 255 for r in table for v in r):
        raise SignalsError(SignalsStatus.INVALID, "baseline quantization entries are integers in [1, 255]")


@fail_closed
def quantize_block(coeffs: Sequence[Sequence[float]], table: Sequence[Sequence[int]]) -> List[List[int]]:
    require_finite("quantize_block", locals(), nonempty=("coeffs",))
    _check_table(table)
    return [[round_half_away(coeffs[i][j] / table[i][j]) for j in range(8)] for i in range(8)]


@fail_closed
def reconstruct_block(quantized: Sequence[Sequence[int]], table: Sequence[Sequence[int]]) -> List[List[int]]:
    """Dequantize, IDCT, +128, round and clamp to 8 bits (what a decoder outputs)."""
    require_finite("reconstruct_block", locals(), nonempty=("quantized", "table"))
    deq = [[quantized[i][j] * table[i][j] for j in range(8)] for i in range(8)]
    rec = idct_ii_2d(deq)
    return [[max(0, min(255, round_half_away(rec[i][j] + 128.0))) for j in range(8)] for i in range(8)]


def _reconstruct_blocks(blocks, table) -> List[List[List[int]]]:
    """:func:`reconstruct_block` of every block of a scan, with one inverse DCT on the whole stack."""
    deq = [[[q * t for q, t in zip(row, steps)] for row, steps in zip(block, table)] for block in blocks]
    return [[[max(0, min(255, round_half_away(v + 128.0))) for v in row] for row in rec] for rec in _idct_blocks(deq)]


@fail_closed
def entropy_code_block(quantized: Sequence[Sequence[int]], previous_dc: int,
                       dc_codes: Optional[Dict[int, Tuple[int, int]]] = None,
                       ac_codes: Optional[Dict[int, Tuple[int, int]]] = None) -> Tuple[Tuple[str, ...], str]:
    """Symbols and bits of one block (F.1.2.1 DC difference, F.1.2.2 AC run/size)."""
    require_finite("entropy_code_block", locals(), nonempty=("quantized",))
    dc_codes = DC_LUMINANCE_CODES if dc_codes is None else dc_codes
    ac_codes = AC_LUMINANCE_CODES if ac_codes is None else ac_codes
    flat = [quantized[k // 8][k % 8] for k in range(64)]
    zz = [flat[ZIGZAG[k]] for k in range(64)]
    diff = zz[0] - int(previous_dc)
    size = magnitude_category(diff)
    if size > 11:
        raise SignalsError(SignalsStatus.INVALID, "DC difference exceeds the baseline range (11 bits)")
    code, length = dc_codes[size]
    symbols = [f"({size})({diff})" if size else "(0)"]
    bits = [format(code, f"0{length}b"), amplitude_bits(diff, size)]
    run = 0
    last_nz = max((k for k in range(1, 64) if zz[k] != 0), default=0)
    for k in range(1, last_nz + 1):
        v = zz[k]
        if v == 0:
            run += 1
            continue
        while run > 15:  # ZRL: sixteen zeros
            c, n = ac_codes[0xF0]
            bits.append(format(c, f"0{n}b"))
            symbols.append("(15,0)")
            run -= 16
        s = magnitude_category(v)
        if s > 10:
            raise SignalsError(SignalsStatus.INVALID, "AC coefficient exceeds the baseline range (10 bits)")
        c, n = ac_codes[(run << 4) | s]
        bits += [format(c, f"0{n}b"), amplitude_bits(v, s)]
        symbols.append(f"({run},{s})({v})")
        run = 0
    if last_nz < 63:
        c, n = ac_codes[0x00]
        bits.append(format(c, f"0{n}b"))
        symbols.append("(0,0)")
    return tuple(symbols), "".join(bits)


def code_block(samples: Sequence[Sequence[int]], table: Sequence[Sequence[int]], previous_dc: int = 0) -> BlockCoding:
    """Run one 8×8 block of 8-bit samples through the whole baseline pipeline."""
    if len(samples) != 8 or any(len(r) != 8 for r in samples):
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, "a block is 8x8")
    if any(not 0 <= float(v) <= 255 for r in samples for v in r):
        raise SignalsError(SignalsStatus.INVALID, "8-bit samples are in [0, 255]")
    coeffs = dct_ii_2d([[float(v) - 128.0 for v in r] for r in samples])
    q = quantize_block(coeffs, table)
    symbols, bits = entropy_code_block(q, previous_dc)
    return BlockCoding(
        dct=coeffs, quantized=q, dequantized=[[q[i][j] * table[i][j] for j in range(8)] for i in range(8)],
        reconstructed=reconstruct_block(q, table), dc_difference=q[0][0] - int(previous_dc),
        symbols=symbols, bits=bits,
    )


# ---------------------------------------------------------------------------
# File writer
# ---------------------------------------------------------------------------

class _BitWriter:
    def __init__(self) -> None:
        self.pending: List[str] = []

    def write(self, bits: str) -> None:
        self.pending.append(bits)

    def flush(self) -> bytes:
        bits = "".join(self.pending)
        bits += "1" * (-len(bits) % 8)  # pad with 1-bits (F.1.2.3)
        if not bits:
            return b""
        packed = int(bits, 2).to_bytes(len(bits) // 8, "big")
        return packed.replace(b"\xFF", b"\xFF\x00")  # byte stuffing (F.1.2.3)


def _segment(marker: int, payload: bytes) -> bytes:
    return struct.pack(">HH", 0xFF00 | marker, len(payload) + 2) + payload


def _dht(table_class: int, ident: int, bits: Sequence[int], values: Sequence[int]) -> bytes:
    return _segment(0xC4, bytes([(table_class << 4) | ident]) + bytes(bits) + bytes(values))


@engine_entry
def encode_jpeg_gray(quantized_blocks: Sequence[Sequence[Sequence[int]]], table: Sequence[Sequence[int]],
                     width: int, height: int) -> bytes:
    """JFIF baseline file from the quantized blocks in raster order (ceil(h/8)·ceil(w/8))."""
    _check_table(table)
    if not (1 <= width <= 65535 and 1 <= height <= 65535):
        raise SignalsError(SignalsStatus.INVALID, "width and height must be in [1, 65535]")
    n_blocks = ((width + 7) // 8) * ((height + 7) // 8)
    if len(quantized_blocks) != n_blocks:
        raise SignalsError(SignalsStatus.DIMENSION_MISMATCH, f"expected {n_blocks} blocks")
    w = _BitWriter()
    prev = 0
    for qb in quantized_blocks:
        _, bits = entropy_code_block(qb, prev)
        w.write(bits)
        prev = qb[0][0]
    scan = w.flush()
    flat_table = [table[k // 8][k % 8] for k in range(64)]
    head = b"\xFF\xD8"
    head += _segment(0xE0, b"JFIF\x00" + bytes([1, 1, 0]) + struct.pack(">HH", 1, 1) + b"\x00\x00")
    head += _segment(0xDB, bytes([0x00]) + bytes(flat_table[ZIGZAG[k]] for k in range(64)))
    head += _segment(0xC0, struct.pack(">BHHB", 8, height, width, 1) + bytes([1, 0x11, 0]))
    head += _dht(0, 0, DC_LUMINANCE_BITS, DC_LUMINANCE_VALUES)
    head += _dht(1, 0, AC_LUMINANCE_BITS, AC_LUMINANCE_VALUES)
    head += _segment(0xDA, bytes([1, 1, 0x00, 0, 63, 0]))
    return head + scan + b"\xFF\xD9"


# ---------------------------------------------------------------------------
# File reader
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class JpegDecodeResult:
    width: int
    height: int
    quantization_table: List[List[int]]
    quantized_blocks: List[List[List[int]]]
    samples: List[List[int]]
    restart_interval: int


class _BitReader:
    def __init__(self, data: bytes, pos: int) -> None:
        self.data, self.pos, self.acc, self.n = data, pos, 0, 0

    def bit(self) -> int:
        if self.n == 0:
            if self.pos >= len(self.data):
                raise SignalsError(SignalsStatus.INVALID, "truncated entropy-coded data")
            b = self.data[self.pos]
            if b == 0xFF:
                nxt = self.data[self.pos + 1] if self.pos + 1 < len(self.data) else None
                if nxt != 0x00:
                    raise SignalsError(SignalsStatus.INVALID, "marker inside entropy-coded data")
                self.pos += 1
            self.pos += 1
            self.acc, self.n = b, 8
        self.n -= 1
        return (self.acc >> self.n) & 1

    def bits(self, k: int) -> int:
        v = 0
        for _ in range(k):
            v = (v << 1) | self.bit()
        return v

    def decode(self, lookup: Dict[Tuple[int, int], int]) -> int:
        code = 0
        for length in range(1, 17):
            code = (code << 1) | self.bit()
            sym = lookup.get((length, code))
            if sym is not None:
                return sym
        raise SignalsError(SignalsStatus.INVALID, "invalid Huffman code")

    def restart(self) -> None:
        """Skip to the RSTn marker that must follow (padding bits are discarded)."""
        self.n = 0
        if self.pos + 1 >= len(self.data) or self.data[self.pos] != 0xFF or not 0xD0 <= self.data[self.pos + 1] <= 0xD7:
            raise SignalsError(SignalsStatus.INVALID, "expected a restart marker")
        self.pos += 2


def _extend(v: int, size: int) -> int:
    return v - (1 << size) + 1 if size and v < (1 << (size - 1)) else v


def decode_jpeg_gray(data: bytes) -> JpegDecodeResult:
    """Decode a grayscale baseline JPEG (profile in the module docstring)."""
    if data[:2] != b"\xFF\xD8":
        raise SignalsError(SignalsStatus.INVALID, "not a JPEG file (no SOI)")
    pos = 2
    qtables: Dict[int, List[int]] = {}
    htables: Dict[Tuple[int, int], Dict[Tuple[int, int], int]] = {}
    frame = None
    restart = 0
    while True:
        while pos < len(data) and data[pos] == 0xFF and pos + 1 < len(data) and data[pos + 1] == 0xFF:
            pos += 1  # fill bytes
        if pos + 4 > len(data) or data[pos] != 0xFF:
            raise SignalsError(SignalsStatus.INVALID, "malformed marker structure")
        marker = data[pos + 1]
        if marker == 0xD9:
            raise SignalsError(SignalsStatus.INVALID, "EOI before any scan")
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        seg = data[pos + 4:pos + 2 + length]
        if len(seg) != length - 2:
            raise SignalsError(SignalsStatus.INVALID, "truncated segment")
        pos += 2 + length
        if marker == 0xDB:
            p = 0
            while p < len(seg):
                pq, tq = seg[p] >> 4, seg[p] & 15
                if pq != 0:
                    raise SignalsError(SignalsStatus.INVALID, "16-bit quantization tables are outside the profile")
                zz = list(seg[p + 1:p + 65])
                nat = [0] * 64
                for k in range(64):
                    nat[ZIGZAG[k]] = zz[k]
                qtables[tq] = nat
                p += 65
        elif marker == 0xC4:
            p = 0
            while p < len(seg):
                tc, th = seg[p] >> 4, seg[p] & 15
                bits = list(seg[p + 1:p + 17])
                vals = list(seg[p + 17:p + 17 + sum(bits)])
                codes = huffman_codes(bits, vals)
                htables[(tc, th)] = {(n, c): s for s, (c, n) in codes.items()}
                p += 17 + sum(bits)
        elif marker in (0xC0, 0xC1):
            prec, h, w, nf = struct.unpack(">BHHB", seg[:6])
            if prec != 8 or nf != 1:
                raise SignalsError(SignalsStatus.INVALID,
                                   "only 8-bit single-component (grayscale) frames are in the profile")
            if h == 0:
                raise SignalsError(SignalsStatus.INVALID, "DNL-defined height is outside the profile")
            frame = (w, h, seg[8])
        elif 0xC2 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            raise SignalsError(SignalsStatus.INVALID,
                               f"SOF{marker - 0xC0} (progressive/lossless/hierarchical/arithmetic) is outside the profile")
        elif marker == 0xDD:
            restart = struct.unpack(">H", seg[:2])[0]
        elif marker == 0xDA:
            if frame is None:
                raise SignalsError(SignalsStatus.INVALID, "scan before frame header")
            if seg[0] != 1 or seg[-3:] != bytes([0, 63, 0]):
                raise SignalsError(SignalsStatus.INVALID, "only full single-component sequential scans")
            td, ta = seg[2] >> 4, seg[2] & 15
            break
        elif marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            raise SignalsError(SignalsStatus.INVALID, "unexpected marker")
        # APPn, COM and others: skipped
    w, h, tq = frame
    if tq not in qtables or (0, td) not in htables or (1, ta) not in htables:
        raise SignalsError(SignalsStatus.INVALID, "missing quantization or Huffman table")
    q = qtables[tq]
    table = [q[r * 8:(r + 1) * 8] for r in range(8)]
    dc_t, ac_t = htables[(0, td)], htables[(1, ta)]
    bw, bh = (w + 7) // 8, (h + 7) // 8
    reader = _BitReader(data, pos)
    blocks: List[List[List[int]]] = []
    prev = 0
    for b in range(bw * bh):
        if restart and b and b % restart == 0:
            reader.restart()
            prev = 0
        zz = [0] * 64
        s = reader.decode(dc_t)
        if s > 11:
            raise SignalsError(SignalsStatus.INVALID, "DC category out of range")
        prev += _extend(reader.bits(s), s)
        zz[0] = prev
        k = 1
        while k < 64:
            rs = reader.decode(ac_t)
            r, s = rs >> 4, rs & 15
            if s == 0:
                if r == 15:
                    k += 16
                    continue
                break  # EOB
            k += r
            if k > 63:
                raise SignalsError(SignalsStatus.INVALID, "AC run past the end of the block")
            zz[k] = _extend(reader.bits(s), s)
            k += 1
        nat = [0] * 64
        for i in range(64):
            nat[ZIGZAG[i]] = zz[i]
        blocks.append([nat[r * 8:(r + 1) * 8] for r in range(8)])
    samples = [[0] * w for _ in range(h)]
    for b, rec in enumerate(_reconstruct_blocks(blocks, table)):
        br, bc = divmod(b, bw)
        for i in range(8):
            for j in range(8):
                r, c = br * 8 + i, bc * 8 + j
                if r < h and c < w:
                    samples[r][c] = rec[i][j]
    return JpegDecodeResult(w, h, table, blocks, samples, restart)
