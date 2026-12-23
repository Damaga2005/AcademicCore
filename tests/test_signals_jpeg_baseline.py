"""JPEG baseline grayscale: official solved example and conformance with libjpeg
(SIG-GAP-06, 2026-12-20).

Rule 11 (official solved problem): Wallace, "The JPEG Still Picture Compression
Standard", IEEE Trans. Consumer Electronics 38(1), 1992, Figure 10 and §7.3
(copy read: https://www.ijg.org/files/Wallace.JPEG.pdf, page 12-13). The tests
transcribe the 8×8 source block (a), the quantization table (c), the previous DC
(12, stated in §7.3) and the official answers (b), (d), (f), the symbol sequence,
the VLCs and the 31-bit stream; the engine (``jpeg_baseline.code_block``,
``entropy_code_block``, ``reconstruct_block``, ``compress_image_grayscale``)
produces everything.

Source erratum (engine correct): Figure 10(d) prints 0 at row 4, column 1, but the
same figure gives the DCT coefficient −7.1 (b) and Q = 14 (c): −7.08/14 = −0.506,
which rounds to −1 under the paper's own equation (3) (nearest integer). The
exact coefficient −7.0816 is confirmed with SciPy's DCT. The paper's (f) and
bit stream follow from its printed (d), so those are checked by feeding the
printed (d) to the decoder and the entropy coder (the statement's own data).

Tolerance: reconstructed samples ±1 level. T.81 does not define a unique IDCT
(A.3.3) and the conformance tests of ISO/IEC 10918-2 accept ±1; every other
answer is compared exactly (the DCT to the 0.05 that its one-decimal print allows).

Conformance with libjpeg (through Pillow, an independent implementation): our
files decode in libjpeg within ±1 level of our decoder; libjpeg files (standard
and optimised Huffman tables, restart markers, qualities 1-100) decode in ours
within ±1 of libjpeg; quantization tables equal libjpeg's at all 100 qualities;
the Annex K Huffman tables equal the DHT segments libjpeg writes. Corpus:
synthetic images and five real images bundled with scikit-image (camera, moon,
coins, text, page; 96×96 crops).

Not proven: the ITU-T T.83 compliance bitstreams are not available here; colour,
progressive and other modes are outside the profile and rejected.
"""
from __future__ import annotations

import io
import random
import struct

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.jpeg_baseline import (
    AC_LUMINANCE_BITS,
    AC_LUMINANCE_CODES,
    AC_LUMINANCE_VALUES,
    DC_LUMINANCE_BITS,
    DC_LUMINANCE_CODES,
    DC_LUMINANCE_VALUES,
    code_block,
    decode_jpeg_gray,
    encode_jpeg_gray,
    entropy_code_block,
    huffman_codes,
    reconstruct_block,
    round_half_away,
)
from academic_core.domain.signals.media_compression import compress_image_grayscale, jpeg_quantization_table

PIL = pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

# ---------------------------------------------------------------------------
# Wallace 1992, Figure 10 (transcribed from the paper)
# ---------------------------------------------------------------------------

W_A = [[139, 144, 149, 153, 155, 155, 155, 155],
       [144, 151, 153, 156, 159, 156, 156, 156],
       [150, 155, 160, 163, 158, 156, 156, 156],
       [159, 161, 162, 160, 160, 159, 159, 159],
       [159, 160, 161, 162, 162, 155, 155, 155],
       [161, 161, 161, 161, 160, 157, 157, 157],
       [162, 162, 161, 163, 162, 157, 157, 157],
       [162, 162, 161, 161, 163, 158, 158, 158]]
W_B = [[235.6, -1.0, -12.1, -5.2, 2.1, -1.7, -2.7, 1.3],
       [-22.6, -17.5, -6.2, -3.2, -2.9, -0.1, 0.4, -1.2],
       [-10.9, -9.3, -1.6, 1.5, 0.2, -0.9, -0.6, -0.1],
       [-7.1, -1.9, 0.2, 1.5, 0.9, -0.1, 0.0, 0.3],
       [-0.6, -0.8, 1.5, 1.6, -0.1, -0.7, 0.6, 1.3],
       [1.8, -0.2, 1.6, -0.3, -0.8, 1.5, 1.0, -1.0],
       [-1.3, -0.4, -0.3, -1.5, -0.5, 1.7, 1.1, -0.8],
       [-2.6, 1.6, -3.8, -1.8, 1.9, 1.2, -0.6, -0.4]]
W_C = [[16, 11, 10, 16, 24, 40, 51, 61],
       [12, 12, 14, 19, 26, 58, 60, 55],
       [14, 13, 16, 24, 40, 57, 69, 56],
       [14, 17, 22, 29, 51, 87, 80, 62],
       [18, 22, 37, 56, 68, 109, 103, 77],
       [24, 35, 55, 64, 81, 104, 113, 92],
       [49, 64, 78, 87, 103, 121, 120, 101],
       [72, 92, 95, 98, 112, 100, 103, 99]]
W_D = [[15, 0, -1, 0, 0, 0, 0, 0],
       [-2, -1, 0, 0, 0, 0, 0, 0],
       [-1, -1, 0, 0, 0, 0, 0, 0]] + [[0] * 8 for _ in range(5)]
W_E = [[240, 0, -10, 0, 0, 0, 0, 0],
       [-24, -12, 0, 0, 0, 0, 0, 0],
       [-14, -13, 0, 0, 0, 0, 0, 0]] + [[0] * 8 for _ in range(5)]
W_F = [[144, 146, 149, 152, 154, 156, 156, 156],
       [148, 150, 152, 154, 156, 156, 156, 156],
       [155, 156, 157, 158, 158, 157, 156, 155],
       [160, 161, 161, 162, 161, 159, 157, 155],
       [163, 163, 164, 163, 162, 160, 158, 156],
       [163, 164, 164, 164, 162, 160, 158, 157],
       [160, 161, 162, 162, 162, 161, 159, 158],
       [158, 159, 161, 161, 162, 161, 159, 158]]
W_PREVIOUS_DC = 12
W_SYMBOLS = ("(2)(3)", "(1,2)(-2)", "(0,1)(-1)", "(0,1)(-1)", "(0,1)(-1)", "(2,1)(-1)", "(0,0)")
W_BITS = "0111111011010000000001110001010"
W_VLC_DC = {2: "011"}
W_VLC_AC = {(0, 0): "1010", (0, 1): "00", (1, 2): "11011", (2, 1): "11100"}
W_VLI = {3: "11", -2: "01", -1: "0"}
ERRATUM_POSITION = (3, 0)  # row 4, column 1 of Figure 10(d)

#: traceable catalogue (source, item, official answer, status) — engine answers in the tests
WALLACE_CASES = (
    ("Wallace 1992 Fig. 10(b)", "FDCT de (a) desplazado −128", "tabla (b), 1 decimal", "coincide (±0,05)"),
    ("Wallace 1992 Fig. 10(c)", "tabla de cuantización de luminancia", "tabla (c)", "coincide (calidad 50)"),
    ("Wallace 1992 Fig. 10(d)", "coeficientes cuantizados", "tabla (d)", "coincide salvo (4,1): errata de la fuente"),
    ("Wallace 1992 Fig. 10(e)", "coeficientes desnormalizados", "tabla (e)", "coincide con (d) publicada"),
    ("Wallace 1992 Fig. 10(f)", "reconstrucción desde (d) publicada", "tabla (f)", "coincide (±1, IDCT)"),
    ("Wallace 1992 §7.3", "secuencia de símbolos desde (d) publicada", "(2)(3) … (0,0)", "coincide"),
    ("Wallace 1992 §7.3", "VLC DC/AC y VLI (anexo K)", "011; 1010, 00, 11011, 11100; 11, 01, 0", "coincide"),
    ("Wallace 1992 §7.3", "flujo de 31 bits", W_BITS, "coincide"),
)


def test_wallace_fdct_matches_figure_10b():
    got = code_block(W_A, W_C, W_PREVIOUS_DC).dct
    for i in range(8):
        for j in range(8):
            assert abs(got[i][j] - W_B[i][j]) <= 0.05 + 1e-9, (i, j, got[i][j], W_B[i][j])


def test_wallace_quality_50_table_is_figure_10c():
    assert jpeg_quantization_table(50) == W_C


def test_wallace_quantized_coefficients_and_the_source_erratum():
    got = code_block(W_A, W_C, W_PREVIOUS_DC).quantized
    for i in range(8):
        for j in range(8):
            if (i, j) == ERRATUM_POSITION:
                continue
            assert got[i][j] == W_D[i][j], (i, j)
    # erratum: (b) = −7.1 and (c) = 14 in the same figure give −0.506 → −1 (eq. 3)
    assert got[3][0] == -1 and W_D[3][0] == 0
    assert W_B[3][0] / W_C[3][0] < -0.5


def test_wallace_exact_coefficient_confirmed_with_scipy():
    np = pytest.importorskip("numpy")
    from scipy.fft import dctn

    ref = dctn(np.array(W_A, float) - 128.0, norm="ortho")
    got = code_block(W_A, W_C, W_PREVIOUS_DC).dct
    assert max(abs(got[i][j] - ref[i, j]) for i in range(8) for j in range(8)) < 1e-9
    assert ref[3, 0] / 14 < -0.5  # the rounding is not a tie: −0.5058


def test_wallace_reconstruction_and_stream_from_the_printed_coefficients():
    rec = reconstruct_block(W_D, W_C)
    assert max(abs(rec[i][j] - W_F[i][j]) for i in range(8) for j in range(8)) <= 1
    symbols, bits = entropy_code_block(W_D, W_PREVIOUS_DC)
    assert symbols == W_SYMBOLS
    assert bits == W_BITS and len(bits) == 31
    assert [[W_D[i][j] * W_C[i][j] for j in range(8)] for i in range(8)] == W_E


def test_wallace_vlc_tables():
    for size, code in W_VLC_DC.items():
        c, n = DC_LUMINANCE_CODES[size]
        assert format(c, f"0{n}b") == code
    for (run, size), code in W_VLC_AC.items():
        c, n = AC_LUMINANCE_CODES[(run << 4) | size]
        assert format(c, f"0{n}b") == code
    from academic_core.domain.signals.jpeg_baseline import amplitude_bits, magnitude_category

    for v, bits in W_VLI.items():
        assert amplitude_bits(v, magnitude_category(v)) == bits


def test_wallace_block_through_the_image_codec():
    """The image codec (DQT/DHT/SOS file, decoded back by our decoder) must agree exactly
    with the single-block pipeline, and with Figure 10(d) everywhere except the erratum."""
    res = compress_image_grayscale(W_A, quality=50)
    ref = code_block(W_A, W_C, previous_dc=0)
    assert res.quantization_table == W_C
    assert res.quantized_blocks[0] == ref.quantized
    assert res.reconstructed_u8 == ref.reconstructed
    for i in range(8):
        for j in range(8):
            if (i, j) != ERRATUM_POSITION:
                assert res.quantized_blocks[0][i][j] == W_D[i][j]
    assert res.quantized_blocks[0][3][0] == -1 and W_D[3][0] == 0


def test_wallace_catalogue_counts():
    assert len(WALLACE_CASES) == 8
    assert sum("errata" in c[3] for c in WALLACE_CASES) == 1


# ---------------------------------------------------------------------------
# Tables against libjpeg
# ---------------------------------------------------------------------------

def _pil_jpeg(img, **kw):
    h, w = len(img), len(img[0])
    im = Image.new("L", (w, h))
    im.putdata([int(v) for row in img for v in row])
    b = io.BytesIO()
    im.save(b, "JPEG", **kw)
    return b.getvalue()


def _pil_decode(data):
    im = Image.open(io.BytesIO(data))
    im.load()
    w, h = im.size
    flat = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    return [flat[r * w:(r + 1) * w] for r in range(h)]


def test_quantization_tables_equal_libjpeg_at_every_quality():
    flat = [[100] * 8 for _ in range(8)]
    for q in range(1, 101):
        lib = Image.open(io.BytesIO(_pil_jpeg(flat, quality=q))).quantization[0]
        assert [v for r in jpeg_quantization_table(q) for v in r] == list(lib), q


def _dht_tables(data):
    out, pos = {}, 2
    while pos < len(data):
        marker = data[pos + 1]
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        seg = data[pos + 4:pos + 2 + length]
        if marker == 0xC4:
            p = 0
            while p < len(seg):
                bits = tuple(seg[p + 1:p + 17])
                out[(seg[p] >> 4, seg[p] & 15)] = (bits, tuple(seg[p + 17:p + 17 + sum(bits)]))
                p += 17 + sum(bits)
        if marker == 0xDA:
            break
        pos += 2 + length
    return out


def test_annex_k_tables_equal_the_ones_libjpeg_writes():
    tables = _dht_tables(_pil_jpeg([[10, 200] * 8] * 16, quality=75))
    assert tables[(0, 0)] == (DC_LUMINANCE_BITS, DC_LUMINANCE_VALUES)
    assert tables[(1, 0)] == (AC_LUMINANCE_BITS, AC_LUMINANCE_VALUES)
    assert len(AC_LUMINANCE_VALUES) == 162 and sum(AC_LUMINANCE_BITS) == 162


# ---------------------------------------------------------------------------
# Corpus: both directions
# ---------------------------------------------------------------------------

def _synthetic():
    rng = random.Random(4)
    out = {
        "1x1": [[77]],
        "8x8_flat": [[129] * 8 for _ in range(8)],
        "9x7_ramp": [[(r * 30 + c * 17) % 256 for c in range(7)] for r in range(9)],
        "17x33_noise": [[rng.randrange(256) for _ in range(33)] for _ in range(17)],
        "24x24_checker": [[255 * ((r + c) % 2) for c in range(24)] for r in range(24)],
        "16x40_edges": [[0 if c < 13 else 255 if c < 27 else 128 for c in range(40)] for r in range(16)],
        "zeros": [[0] * 16 for _ in range(16)],
        "full": [[255] * 16 for _ in range(16)],
    }
    return out


def _real():
    data = pytest.importorskip("skimage.data")
    out = {}
    for name in ("camera", "moon", "coins", "text", "page"):
        a = getattr(data, name)()
        r0, c0 = a.shape[0] // 3, a.shape[1] // 3
        out[name] = [[int(a[r, c]) for c in range(c0, c0 + 96)] for r in range(r0, r0 + 96)]
    return out


@pytest.fixture(scope="module")
def corpus():
    c = _synthetic()
    c.update(_real())
    return c


def _maxdiff(a, b):
    return max(abs(x - y) for ra, rb in zip(a, b) for x, y in zip(ra, rb))


@pytest.mark.parametrize("quality", [1, 10, 50, 75, 95, 100])
def test_engine_files_decode_in_libjpeg(corpus, quality):
    for name, img in corpus.items():
        res = compress_image_grayscale(img, quality)
        lib = _pil_decode(res.bitstream)
        assert len(lib) == len(img) and len(lib[0]) == len(img[0]), name
        assert _maxdiff(lib, res.reconstructed_u8) <= 1, (name, quality)
        assert res.coded_bytes == len(res.bitstream) and res.bits_per_pixel > 0


@pytest.mark.parametrize("kw", [dict(quality=5), dict(quality=50), dict(quality=90),
                                dict(quality=75, optimize=True), dict(quality=75, restart_marker_blocks=3),
                                dict(quality=60, restart_marker_rows=1), dict(quality=100)])
def test_libjpeg_files_decode_in_the_engine(corpus, kw):
    for name, img in corpus.items():
        data = _pil_jpeg(img, **kw)
        ours = decode_jpeg_gray(data)
        assert (ours.width, ours.height) == (len(img[0]), len(img)), name
        assert _maxdiff(ours.samples, _pil_decode(data)) <= 1, (name, kw)
        if "restart_marker_blocks" in kw or "restart_marker_rows" in kw:
            assert ours.restart_interval > 0


def test_engine_round_trip_is_its_own_decoder(corpus):
    for name, img in corpus.items():
        res = compress_image_grayscale(img, 80)
        dec = decode_jpeg_gray(res.bitstream)
        assert dec.quantized_blocks == res.quantized_blocks, name  # lossless entropy layer
        assert dec.quantization_table == res.quantization_table
        rounded = [[round_half_away(v) for v in row] for row in res.reconstructed]
        assert _maxdiff(dec.samples, rounded) == 0, name


def test_byte_stuffing_is_exercised(corpus):
    stuffed = [n for n, img in corpus.items() if b"\xff\x00" in compress_image_grayscale(img, 95).bitstream]
    assert stuffed, "no stream contained an 0xFF data byte"


def test_quality_improves_psnr_and_costs_bits(corpus):
    img = corpus["camera"]
    res = [compress_image_grayscale(img, q) for q in (10, 30, 50, 70, 90)]
    assert all(a.psnr_u8_db < b.psnr_u8_db for a, b in zip(res, res[1:]))
    assert all(a.coded_bytes < b.coded_bytes for a, b in zip(res, res[1:]))


def test_round_half_away_regression():
    """Flat 129 at quality 50: DC = 8, Q = 16 → 0.5, a tie.  libjpeg (via Pillow) quantizes
    it to 1 and decodes the block as 130 (1·16/8 + 128).  Python's round() and the float
    DCT residue (7.999999999999998) both gave 0, i.e. 128."""
    assert round_half_away(0.5) == 1 and round_half_away(-0.5) == -1 and round_half_away(1.49) == 1
    res = compress_image_grayscale([[129] * 8 for _ in range(8)], 50)
    assert res.quantized_blocks[0][0][0] == 1
    assert res.reconstructed_u8 == [[130] * 8 for _ in range(8)]
    assert _pil_decode(_pil_jpeg([[129] * 8 for _ in range(8)], quality=50)) == res.reconstructed_u8
    assert _pil_decode(_pil_jpeg([[129] * 8 for _ in range(8)], quality=50)) == res.reconstructed_u8


# ---------------------------------------------------------------------------
# Profile limits (fail closed)
# ---------------------------------------------------------------------------

def test_colour_and_progressive_files_are_rejected():
    rgb = Image.new("RGB", (16, 16), (10, 20, 30))
    b = io.BytesIO()
    rgb.save(b, "JPEG")
    with pytest.raises(SignalsError):
        decode_jpeg_gray(b.getvalue())
    with pytest.raises(SignalsError):
        decode_jpeg_gray(_pil_jpeg([[10] * 16] * 16, progressive=True))


def test_16bit_tables_truncation_and_garbage_are_rejected():
    good = compress_image_grayscale([[50, 60] * 8] * 16, 75).bitstream
    i = good.index(b"\xff\xdb")
    with pytest.raises(SignalsError):
        decode_jpeg_gray(good[:i + 4] + bytes([0x10]) + good[i + 5:])  # Pq = 1
    with pytest.raises(SignalsError):
        decode_jpeg_gray(good[:len(good) // 2])
    with pytest.raises(SignalsError):
        decode_jpeg_gray(b"not a jpeg")
    sos = good.index(b"\xff\xda")
    with pytest.raises(SignalsError):
        decode_jpeg_gray(good[:sos + 14] + b"\xff\xff\xff\xff" * 8 + b"\xff\xd9")


@pytest.mark.parametrize("call", [
    lambda: compress_image_grayscale([], 50),
    lambda: compress_image_grayscale([[1, 2], [3]], 50),
    lambda: compress_image_grayscale([[256]], 50),
    lambda: compress_image_grayscale([[1]], 0),
    lambda: compress_image_grayscale([[1]], 50.5),
    lambda: encode_jpeg_gray([], [[1] * 8] * 8, 8, 8),
    lambda: encode_jpeg_gray([[[0] * 8] * 8], [[0] * 8] * 8, 8, 8),
    lambda: encode_jpeg_gray([[[0] * 8] * 8], [[256] * 8] * 8, 8, 8),
    lambda: encode_jpeg_gray([[[0] * 8] * 8], [[1] * 8] * 8, 0, 8),
    lambda: entropy_code_block([[3000] + [0] * 7] + [[0] * 8] * 7, 0),
    lambda: entropy_code_block([[0, 2000] + [0] * 6] + [[0] * 8] * 7, 0),
    lambda: code_block([[0] * 8] * 7, W_C),
    lambda: code_block([[300] * 8] * 8, W_C),
    lambda: huffman_codes([0] * 15, []),
    lambda: huffman_codes([3] + [0] * 15, [1, 2, 3]),
])
def test_invalid_inputs_are_rejected(call):
    with pytest.raises(SignalsError):
        call()


def test_zero_run_longer_than_sixteen_uses_zrl():
    q = [[0] * 8 for _ in range(8)]
    q[7][7] = 1  # last zig-zag position: 62 zeros before it
    symbols, bits = entropy_code_block(q, 0)
    assert symbols.count("(15,0)") == 3 and symbols[-1] == "(14,1)(1)"
    data = encode_jpeg_gray([q], [[1] * 8 for _ in range(8)], 8, 8)
    assert decode_jpeg_gray(data).quantized_blocks == [q]
