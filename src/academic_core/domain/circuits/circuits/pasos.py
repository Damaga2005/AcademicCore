# SPDX-License-Identifier: MIT
"""CI-1 (§4.3): los pasos del motor de circuitos.

Cada solver de CI-1 registra lo que hace en una :class:`Traza`, no explica
a posteriori: fase (clasificar, elegir, suponer, formular, resolver,
comprobar, resultado, verificar), método, regla aplicada, antes y después,
sustitución, **por qué** este método y **por qué no** los demás, hipótesis
con su estado y comprobación local. La traza lleva digest reproducible y se
convierte a la traza E0 (`symbolic/steps.py`) sin tocar ese módulo
certificado: `a_e0()` mapea fase→operación y método+regla→regla.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from academic_core.domain.circuits.symbolic.steps import StepLog

#: fases de la tubería §4.2, en orden
FASES = ("CLASSIFY", "CHOOSE_METHOD", "ASSUME", "FORMULATE", "SOLVE",
         "CHECK_ASSUMPTION", "BACKTRACK", "RESULT", "VERIFY")

#: veredictos del sello §4.12
VERIFICADO = "verificado"
NUMERICO = "numerico"
NO_VERIFICADO = "no_verificado"


@dataclass(frozen=True)
class Hipotesis:
    """Un supuesto con su estado: lo que se asume se comprueba."""

    texto: str
    estado: str = "SUPUESTA"  # SUPUESTA | CONFIRMADA | REFUTADA

    def __post_init__(self):
        if self.estado not in ("SUPUESTA", "CONFIRMADA", "REFUTADA"):
            raise ValueError(f"estado de hipótesis malo: {self.estado!r}")

    def linea(self) -> str:
        marca = {"SUPUESTA": "…", "CONFIRMADA": "✔",
                 "REFUTADA": "✘"}[self.estado]
        return f"{marca} {self.texto} [{self.estado}]"


@dataclass(frozen=True)
class Paso:
    """Un paso de la traza: qué se hizo y por qué."""

    fase: str
    metodo: str
    regla: str
    antes: str = ""
    despues: str = ""
    sustitucion: str = ""
    motivo: str = ""
    motivo_no: str = ""
    hipotesis: tuple = ()
    comprobacion: str = ""
    unidades: str = ""

    def __post_init__(self):
        if self.fase not in FASES:
            raise ValueError(f"fase mala: {self.fase!r}")

    def linea(self) -> str:
        cab = f"[{self.fase} · {self.metodo}] {self.regla}"
        if self.antes:
            cab += f"\n  antes: {self.antes}"
        if self.despues:
            cab += f"\n  después: {self.despues}"
        if self.sustitucion:
            cab += f"\n  con: {self.sustitucion}"
        if self.motivo:
            cab += f"\n  por qué: {self.motivo}"
        if self.motivo_no:
            cab += f"\n  por qué no otros: {self.motivo_no}"
        for h in self.hipotesis:
            cab += f"\n  hipótesis: {h.linea() if isinstance(h, Hipotesis) else h}"
        if self.comprobacion:
            cab += f"\n  comprobación: {self.comprobacion}"
        return cab

    def a_latex(self) -> str:
        """Fórmula LaTeX lista para KaTeX / informes."""
        from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex
        return paso_a_latex(self)


@dataclass(frozen=True)
class Sello:
    """El veredicto del segundo camino (§4.12)."""

    veredicto: str
    metodo_2: str
    detalle: str = ""

    def __post_init__(self):
        if self.veredicto not in (VERIFICADO, NUMERICO, NO_VERIFICADO):
            raise ValueError(f"sello malo: {self.veredicto!r}")
        if not self.metodo_2:
            raise ValueError("el sello dice cuál fue el segundo camino")

    @property
    def ok(self) -> bool:
        return self.veredicto in (VERIFICADO, NUMERICO)

    def linea(self) -> str:
        marca = {VERIFICADO: "✔", NUMERICO: "≈",
                 NO_VERIFICADO: "✘"}[self.veredicto]
        return f"{marca} {self.veredicto} ({self.metodo_2})" + (
            f": {self.detalle}" if self.detalle else "")


@dataclass
class Traza:
    """Los pasos de una resolución, en orden."""

    pasos: list[Paso] = field(default_factory=list)

    def anade(self, fase: str, metodo: str, regla: str, **kw) -> Paso:
        p = Paso(fase=fase, metodo=metodo, regla=regla, **kw)
        self.pasos.append(p)
        return p

    def __len__(self) -> int:
        return len(self.pasos)

    def texto(self) -> str:
        return "\n".join(f"Paso {i + 1} de {len(self.pasos)}\n{p.linea()}"
                         for i, p in enumerate(self.pasos))

    def a_markdown_latex(self, titulo: str | None = None) -> str:
        """Renderiza la traza paso a paso en Markdown con ecuaciones LaTeX."""
        from academic_core.domain.circuits.circuits.latex_pasos import traza_a_markdown_latex
        return traza_a_markdown_latex(self, titulo=titulo)

    def digest(self) -> str:
        partes = [f"{p.fase}|{p.metodo}|{p.regla}|{p.antes}|{p.despues}|"
                  f"{p.sustitucion}|{p.motivo}|{p.comprobacion}"
                  for p in self.pasos]
        return hashlib.sha256("\n".join(partes).encode()).hexdigest()[:16]

    def a_e0(self) -> StepLog:
        """La traza en el formato E0 (`symbolic/steps.py`), sin tocarlo."""
        log = StepLog()
        for p in self.pasos:
            log.add(p.fase, f"{p.metodo} · {p.regla}",
                    p.antes or "—", p.despues or "—",
                    substitution=p.sustitucion,
                    explanation="; ".join(s for s in
                                          (p.motivo, p.comprobacion) if s))
        return log


__all__ = ["FASES", "VERIFICADO", "NUMERICO", "NO_VERIFICADO", "Hipotesis",
           "Paso", "Sello", "Traza"]
