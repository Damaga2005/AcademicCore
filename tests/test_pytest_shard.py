# SPDX-License-Identifier: MIT
"""Verificacion del particionado determinista de CI (tools/pytest_shard.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import pytest_shard as ps  # noqa: E402


def test_all_mode_is_complete_disjoint_partition():
    universe = set(ps.all_test_files())
    assert len(universe) > 100
    shards = [set(ps.select_shard(i, 4, "all")) for i in range(1, 5)]
    assert set().union(*shards) == universe
    for i in range(len(shards)):
        assert shards[i], f"shard {i + 1} vacio"
        for j in range(i + 1, len(shards)):
            assert shards[i].isdisjoint(shards[j])


def test_slow_mode_covers_all_slow_files_and_balances_load():
    weights = ps.slow_test_files()
    assert len(weights) >= 20
    shards = [ps.select_shard(i, 4, "slow") for i in range(1, 5)]
    flat = [f for s in shards for f in s]
    assert len(flat) == len(set(flat)) == len(weights)
    assert set(flat) == set(weights)
    loads = [sum(weights[f] for f in s) for s in shards]
    assert min(loads) > 0
    # Con LPT greedy el shard mas pesado no supera 1.5x al mas ligero
    assert max(loads) <= 1.5 * min(loads), loads


def test_invalid_shard_fails_closed():
    with pytest.raises(ValueError):
        ps.select_shard(0, 2, "all")
    with pytest.raises(ValueError):
        ps.select_shard(3, 2, "all")
    with pytest.raises(ValueError):
        ps.select_shard(1, 0, "all")
    with pytest.raises(ValueError):
        ps.select_shard(1, 2, "unknown")
