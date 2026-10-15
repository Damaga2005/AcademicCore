# SPDX-License-Identifier: MIT
"""Shared canvas core (CI-4 / DL-3, §3.8.1).

Neutral, Qt-free drawing and editing logic: geometry, viewport, spatial
index, selection, orthogonal routing, symbol styles, the mini-map and the
rule engine.
The schematic editor is one client; the digital editor (DL-3) is the other.
Neither duplicates the core, and the core knows nothing of resistors,
gates or blocks.
"""

from academic_core.ui.canvas.commands import Entry, SnapshotStack
from academic_core.ui.canvas.document import CanvasDoc
from academic_core.ui.canvas.geometry import Bounds, Point, Transform, distance
from academic_core.ui.canvas.minimap import MiniMap
from academic_core.ui.canvas.routing import length, orthogonal
from academic_core.ui.canvas.rules import Finding, Rule, RuleEngine
from academic_core.ui.canvas.selection import Selection
from academic_core.ui.canvas.spatial import SpatialIndex
from academic_core.ui.canvas.styles import (
    ANSI, DEFAULT_STYLE, IEC, STYLES, SymbolStyle, get_style, style_ids,
)
from academic_core.ui.canvas.viewport import MAX_ZOOM, MIN_ZOOM, Viewport

__all__ = [
    "Bounds", "Point", "Transform", "distance",
    "Viewport", "MIN_ZOOM", "MAX_ZOOM", "MiniMap",
    "SpatialIndex", "Selection", "orthogonal", "length",
    "SymbolStyle", "IEC", "ANSI", "STYLES", "DEFAULT_STYLE", "get_style",
    "style_ids",
    "Finding", "Rule", "RuleEngine", "SnapshotStack", "Entry", "CanvasDoc",
]
