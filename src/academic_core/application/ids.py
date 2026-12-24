# SPDX-License-Identifier: MIT
"""Stable-id allocation for F4.1 use cases (persisted per-kind counters)."""

from __future__ import annotations

from academic_core.domain.identity import GENERAL_SCOPE, IdAllocator


def scope_of(subject_id: str) -> str:
    """Subject slug used as id scope; ``general`` when there is no subject."""
    return subject_id.split(":", 1)[1] if subject_id and ":" in subject_id else GENERAL_SCOPE


def allocate(academic, kind: str, subject_id: str = "", taken=()) -> str:
    """Allocate the next id of ``kind`` and persist the counter.

    ``academic`` is the AcademicRepository (owner of ``id_counters``).
    ``taken``: ids already stored. The counter skips past them: databases written
    before 2026-12-22 have exam/project/task counters stuck at 1, and the
    repositories replace on a repeated id, so trusting the counter loses data."""
    counters = academic.load_counters()
    used = [int(n) for n in (i.rsplit(":", 1)[-1] for i in taken) if n.isdigit()]
    counters[kind] = max([counters.get(kind, 0), *used])
    alloc = IdAllocator(counters)
    sid = alloc.allocate(kind, scope_of(subject_id))
    academic.save_counters({kind: alloc.counters[kind]})
    return sid
