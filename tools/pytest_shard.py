# SPDX-License-Identifier: MIT
"""Particion determinista y completa de ficheros de test para sharding en CI.

Uso:
    python tools/pytest_shard.py --index 1 --total 2 --mode all --out shard.txt
    python tools/pytest_shard.py --index 1 --total 4 --mode slow --out shard.txt

Garantias:
- La union de los shards 1..total cubre el 100 % de los ficheros en alcance,
  sin duplicados ni omisiones.
- En ``--mode slow`` reparte los ficheros con pesos de ``tests/lentos_medidos.txt``
  (Longest-Processing-Time-First) y añade cualquier ``tests/test_*.py`` que use
  ``mark.slow`` en codigo, para equilibrar los 4 shards del job ``slow``.
- Falla cerrado (codigo != 0) si ``index`` o ``total`` son invalidos.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TESTS_DIR = RAIZ / "tests"
LENTOS_PATH = TESTS_DIR / "lentos_medidos.txt"
_MARK_SLOW_RE = re.compile(r"\bmark\.slow\b")


def _slow_weights(lentos_path: Path = LENTOS_PATH) -> dict[str, float]:
    """Peso aproximado en segundos por fichero segun ``tests/lentos_medidos.txt``."""
    weights: dict[str, float] = {}
    if not lentos_path.is_file():
        return weights
    for raw in lentos_path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        parts = raw.split("\t")
        if len(parts) < 2:
            continue
        sec_str, target = parts[0].strip(), parts[1].strip()
        file_rel = target.split("::", 1)[0].replace("\\", "/")
        try:
            sec = float(sec_str) if sec_str else 150.0
        except ValueError:
            sec = 150.0
        weights[file_rel] = weights.get(file_rel, 0.0) + max(sec, 1.0)
    return weights


def all_test_files(tests_dir: Path = TESTS_DIR) -> list[str]:
    """Todos los ``tests/test_*.py`` ordenados de forma determinista."""
    return sorted(f"tests/{p.name}" for p in tests_dir.glob("test_*.py"))


def slow_test_files(tests_dir: Path = TESTS_DIR, lentos_path: Path = LENTOS_PATH) -> dict[str, float]:
    """Ficheros que tienen al menos un test marcado ``slow`` (por tabla o decorador)."""
    existing = set(all_test_files(tests_dir))
    weights = {k: v for k, v in _slow_weights(lentos_path).items() if k in existing}
    for rel in sorted(existing):
        if rel in weights:
            continue
        text = (tests_dir / Path(rel).name).read_text(encoding="utf-8", errors="replace")
        if _MARK_SLOW_RE.search(text):
            weights[rel] = 30.0
    return weights


def partition_all(files: list[str], total: int) -> list[list[str]]:
    """Reparto round-robin determinista (equilibra familias de nombres contiguos)."""
    if total < 1:
        raise ValueError("total must be >= 1")
    buckets: list[list[str]] = [[] for _ in range(total)]
    for idx, f in enumerate(sorted(files)):
        buckets[idx % total].append(f)
    return buckets


def partition_weighted(weights: dict[str, float], total: int) -> list[list[str]]:
    """Reparto LPT (Longest-Processing-Time-First) determinista por peso en segundos."""
    if total < 1:
        raise ValueError("total must be >= 1")
    buckets: list[list[str]] = [[] for _ in range(total)]
    loads = [0.0] * total
    for rel, w in sorted(weights.items(), key=lambda kv: (-kv[1], kv[0])):
        target = min(range(total), key=lambda i: (loads[i], len(buckets[i]), i))
        buckets[target].append(rel)
        loads[target] += w
    for b in buckets:
        b.sort()
    return buckets


def select_shard(index: int, total: int, mode: str,
                 tests_dir: Path = TESTS_DIR, lentos_path: Path = LENTOS_PATH) -> list[str]:
    if total < 1 or not (1 <= index <= total):
        raise ValueError(f"invalid shard {index}/{total}")
    if mode == "all":
        return partition_all(all_test_files(tests_dir), total)[index - 1]
    if mode == "slow":
        return partition_weighted(slow_test_files(tests_dir, lentos_path), total)[index - 1]
    raise ValueError(f"unknown mode: {mode}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic pytest file sharding")
    ap.add_argument("--index", type=int, required=True, help="1-based shard index")
    ap.add_argument("--total", type=int, required=True, help="total number of shards")
    ap.add_argument("--mode", choices=("all", "slow"), default="all")
    ap.add_argument("--out", type=Path, default=None, help="write file list (one per line)")
    args = ap.parse_args(argv)
    files = select_shard(args.index, args.total, args.mode)
    payload = "\n".join(files) + ("\n" if files else "")
    if args.out is not None:
        args.out.write_text(payload, encoding="utf-8")
        print(f"shard {args.index}/{args.total} ({args.mode}): {len(files)} files -> {args.out}")
    else:
        sys.stdout.write(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
