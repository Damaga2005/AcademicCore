# SPDX-License-Identifier: MIT
"""Design-rule engine: findings produced by rules given as data.

The core does not know a single electrical rule. A client registers its own
rule set (analog DRC here, logical ERC in DL-3); each rule is a small object
with a code, a severity and a check that yields ``(subject, detail)`` pairs
for the document it is handed. The schematic editor reuses the domain DRC
(``circuits.editor.drc``) through one such rule instead of writing a second
one, which is the point of the contract: one engine, rules as data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

SEVERITIES = ("error", "aviso", "info")


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    subject: str
    detail: str

    def line(self) -> str:
        marca = {"error": "✘", "aviso": "!", "info": "·"}.get(self.severity, "?")
        return f"{marca} {self.code} en {self.subject}: {self.detail}"


@dataclass(frozen=True)
class Rule:
    code: str
    severity: str
    check: Callable[[object], Iterable[tuple[str, str]]]

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"severidad desconocida: {self.severity!r}")


class RuleEngine:
    def __init__(self, rules: Iterable[Rule] = ()):
        self._rules: list[Rule] = []
        for rule in rules:
            self.register(rule)

    def register(self, rule: Rule) -> None:
        self._rules.append(rule)

    def run(self, doc) -> tuple[Finding, ...]:
        out: list[Finding] = []
        for rule in self._rules:
            for subject, detail in rule.check(doc):
                out.append(Finding(rule.code, rule.severity, subject, detail))
        return tuple(out)

    @property
    def rules(self) -> tuple[Rule, ...]:
        return tuple(self._rules)


__all__ = ["Finding", "Rule", "RuleEngine", "SEVERITIES"]
