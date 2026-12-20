"""SIG-GAP-06: block motion estimation/compensation and the MC video codec.

Independent evidence: (1) synthetic translations whose true vectors are known by
construction; (2) a brute-force numpy search written separately from the engine
(vectorised SAD over every candidate, the same documented tie rule); (3) codec
properties (MC beats plain DPCM on moving content, motion_search=0 is DPCM).
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.media_compression import compress_video_dct
from academic_core.domain.signals.motion_compensation import compensate, estimate_motion

np = pytest.importorskip("numpy")


def _texture(rows, cols, seed=1):
    rng = random.Random(seed)
    return [[rng.randint(0, 255) for _ in range(cols)] for _ in range(rows)]


def _shift(img, dy, dx):
    """frame[r][c] = img[r - dy][c - dx] with edge replication: content moves by (dy, dx)."""
    rows, cols = len(img), len(img[0])
    return [[img[min(max(r - dy, 0), rows - 1)][min(max(c - dx, 0), cols - 1)] for c in range(cols)]
            for r in range(rows)]


def _oracle(cur, ref, block, rng):
    cur = np.asarray(cur, float)
    ref = np.asarray(ref, float)
    rows, cols = cur.shape
    out = []
    for by in range(0, rows, block):
        for bx in range(0, cols, block):
            blk = cur[by:by + block, bx:bx + block]
            rr = np.arange(by, by + blk.shape[0])
            cc = np.arange(bx, bx + blk.shape[1])
            best = None
            for dy in range(-rng, rng + 1):
                for dx in range(-rng, rng + 1):
                    cand = ref[np.clip(rr + dy, 0, rows - 1)][:, np.clip(cc + dx, 0, cols - 1)]
                    sad = float(np.abs(blk - cand).sum())
                    key = (sad, abs(dy) + abs(dx), (dy, dx))
                    if best is None or key < best:
                        best = key
            out.append((best[2], best[0]))
    return out


@pytest.mark.parametrize("dy,dx", [(0, 0), (2, -3), (-4, 4), (1, 0), (0, -1)])
def test_global_translation_recovers_the_vector(dy, dx):
    ref = _texture(32, 32)
    cur = _shift(ref, dy, dx)
    mf = estimate_motion(cur, ref, block=8, search_range=4)
    # every block whose source lies inside the reference matches exactly (SAD 0) at (-dy, -dx)
    for k, (v, s) in enumerate(zip(mf.vectors, mf.sad)):
        by, bx = divmod(k, mf.blocks_per_row)
        interior = 8 * by - dy >= 0 and 8 * by + 8 - dy <= 32 and 8 * bx - dx >= 0 and 8 * bx + 8 - dx <= 32
        if interior:
            assert v == (-dy, -dx) and s == 0
    assert compensate(ref, mf, 32, 32) == [[float(v) for v in r] for r in cur]


@pytest.mark.parametrize("seed,rows,cols,block,rng", [(3, 20, 27, 8, 3), (4, 16, 16, 4, 2), (5, 13, 9, 5, 4),
                                                      (6, 8, 8, 8, 0), (7, 24, 24, 8, 5)])
def test_matches_an_independent_brute_force_search(seed, rows, cols, block, rng):
    ref = _texture(rows, cols, seed)
    r2 = random.Random(seed + 100)
    cur = [[min(255, max(0, ref[(r + 1) % rows][(c + 2) % cols] + r2.randint(-6, 6))) for c in range(cols)]
           for r in range(rows)]
    mf = estimate_motion(cur, ref, block=block, search_range=rng)
    exp = _oracle(cur, ref, block, rng)
    assert mf.vectors == [v for v, _ in exp]
    assert mf.sad == pytest.approx([s for _, s in exp], abs=1e-9)


def test_tie_rule_prefers_the_zero_vector_on_flat_content():
    flat = [[100] * 16 for _ in range(16)]
    mf = estimate_motion(flat, flat, 8, 4)
    assert mf.vectors == [(0, 0)] * 4 and mf.sad == [0.0] * 4


def _moving_sequence(n=4, rows=32, cols=32, step=(1, 2)):
    base = [[int(128 + 100 * np.sin(r / 3.0) * np.cos(c / 4.0)) for c in range(cols + 16)] for r in range(rows + 16)]
    frames = []
    for t in range(n):
        oy, ox = 8 - t * step[0], 8 - t * step[1]
        frames.append([row[ox:ox + cols] for row in base[oy:oy + rows]])
    return frames


def test_motion_compensation_beats_dpcm_on_moving_content():
    frames = _moving_sequence()
    dpcm = compress_video_dct(frames, 75, motion_search=0)
    mc = compress_video_dct(frames, 75, motion_search=4)
    assert mc.estimated_bytes < dpcm.estimated_bytes
    assert mc.psnr_db >= dpcm.psnr_db - 0.5
    assert mc.motion_bytes > 0 and len(mc.motion_vectors) == 4 and mc.motion_vectors[0] == []
    # interior blocks follow the true motion (content moves by (+1, +2) per frame → vector (−1, −2))
    vs = mc.motion_vectors[1]
    assert vs.count((-1, -2)) >= len(vs) // 2


def test_motion_search_zero_is_the_historic_dpcm_codec():
    frames = _moving_sequence(3)
    res = compress_video_dct(frames, 60)
    assert res.motion_search == 0 and res.motion_bytes == 0 and all(v == [] for v in res.motion_vectors)
    assert res.frame_count == 3 and len(res.frame_psnr_db) == 3


def test_static_sequence_mc_equals_dpcm():
    f = _texture(16, 16)
    a = compress_video_dct([f, f, f], 75, motion_search=0)
    b = compress_video_dct([f, f, f], 75, motion_search=3)
    assert a.reconstructed_frames == b.reconstructed_frames


@pytest.mark.parametrize("kwargs", [dict(block=0), dict(block=2.5), dict(search_range=-1),
                                    dict(search_range=65), dict(search_range=True)])
def test_estimate_motion_rejects_invalid_parameters(kwargs):
    f = _texture(8, 8)
    with pytest.raises(SignalsError):
        estimate_motion(f, f, **kwargs)


def test_rejects_mismatched_or_ragged_frames():
    with pytest.raises(SignalsError):
        estimate_motion(_texture(8, 8), _texture(8, 9))
    with pytest.raises(SignalsError):
        estimate_motion([[1, 2], [3]], [[1, 2], [3, 4]])
    f = _texture(8, 8)
    mf = estimate_motion(f, f, 4, 1)
    with pytest.raises(SignalsError):
        compensate(_texture(16, 16), mf, 16, 16)
    with pytest.raises(SignalsError):
        compensate(f, mf, 8, 9)


@pytest.mark.parametrize("ms", [-1, 65, 1.5, True])
def test_codec_rejects_invalid_motion_search(ms):
    with pytest.raises(SignalsError):
        compress_video_dct([_texture(8, 8)], 75, motion_search=ms)
