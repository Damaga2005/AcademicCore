# SPDX-License-Identifier: MIT
"""Las órdenes de LaTeX que escribe el motor y su signo. Las comparten la fórmula dibujada (``ui.formula``) y la escrita en texto (``formula_text``)."""

from __future__ import annotations

GREEK = {n: c for n, c in zip(
    "alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi varphi chi psi omega".split(),
    "αβγδεεζηθϑικλμνξπρστυφφχψω", strict=True)}
CAPITAL = dict(zip("Gamma Delta Theta Lambda Xi Pi Sigma Phi Psi Omega".split(), "ΓΔΘΛΞΠΣΦΨΩ", strict=True))
PLAIN = {"infty": "∞", "nabla": "∇", "partial": "∂", "ldots": "…", "dots": "…", "cdots": "⋯", "hbar": "ℏ", "ell": "ℓ", "emptyset": "∅", "forall": "∀", "exists": "∃", "circ": "°", "prime": "′", "Re": "Re", "Im": "Im", "mathbb{R}": "ℝ", "angle": "∠", "varnothing": "∅", "top": "⊤", "dagger": "†"}
BIN = {"cdot": "·", "times": "×", "pm": "±", "mp": "∓", "cup": "∪", "cap": "∩", "wedge": "∧", "vee": "∨", "ast": "∗", "setminus": "∖", "oplus": "⊕", "otimes": "⊗", "odot": "⊙", "bullet": "•", "star": "⋆", "div": "÷"}
REL = {"to": "→", "Longrightarrow": "⇒", "longrightarrow": "→", "rightarrow": "→", "Rightarrow": "⇒", "implies": "⇒", "iff": "⇔", "Leftrightarrow": "⇔", "in": "∈", "notin": "∉", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠", "approx": "≈", "sim": "∼", "equiv": "≡",
        "subset": "⊂", "subseteq": "⊆", "mid": "|", "perp": "⊥", "parallel": "∥", "propto": "∝", "ll": "≪", "gg": "≫", "simeq": "≃", "cong": "≅", "mapsto": "↦", "leftarrow": "←", "leftrightarrow": "↔", "supset": "⊃", "supseteq": "⊇", "quad": None}
NAMES = {n: n for n in "cos tan sec cot csc cosh tanh sinh ln log exp arcsin det dim ker gcd arg deg".split()} | {"sin": "sen", "arccos": "arccos", "arctan": "arctan"}
LIMITS = {"lim": "lím", "sup": "sup", "inf": "inf", "max": "máx", "min": "mín"}
BIG = {"sum": "∑", "prod": "∏", "int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮"}
SCRIPT = {"B": "ℬ", "E": "ℰ", "F": "ℱ", "H": "ℋ", "I": "ℐ", "L": "ℒ", "M": "ℳ", "R": "ℛ"}   # las de \\mathcal que están en las fuentes de texto
FENCE = {"(": "(", ")": ")", "[": "[", "]": "]", "|": "|", ".": "", r"\{": "{", r"\}": "}", r"\lfloor": "⌊", r"\rfloor": "⌋", r"\lceil": "⌈", r"\rceil": "⌉", r"\langle": "⟨", r"\rangle": "⟩", r"\|": "‖"}

__all__ = ["BIG", "BIN", "CAPITAL", "FENCE", "GREEK", "LIMITS", "NAMES", "PLAIN", "REL", "SCRIPT"]
