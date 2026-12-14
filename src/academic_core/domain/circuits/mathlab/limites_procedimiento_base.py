# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``procedimiento_limites.py``.

Spec: MATH_LAB ML-2/ML-0, resolución de límites paso a paso (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``procedimiento_limites.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: PasoResolucion, ContextoLimite, ProcedimientoLimite.
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, field

from academic_core.domain.circuits.mathlab import expresiones_ast, mvexpr_parser
from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class PasoResolucion:
    """Un paso atómico en la deducción matemática del límite."""

    titulo: str
    antes: str = ""
    despues: str = ""
    justificacion: str = ""
    regla: str = ""
    #: Fase 2 (tanda MathLab-B): la fórmula del paso, hecha con las expresiones del
    #: método. ``""`` en los pasos de prosa o de plantilla (ver ``_latex_*``)
    latex: str = ""

    def render(self) -> str:
        partes = [f"• {self.titulo}"]
        if self.antes and self.despues:
            partes.append(f"    Antes:   {self.antes}")
            partes.append(f"    Después: {self.despues}")
        elif self.despues:
            partes.append(f"    Resultado: {self.despues}")
        if self.justificacion:
            partes.append(f"    Justificación: {self.justificacion}")
        return "\n".join(partes)


@dataclass(frozen=True)
class ContextoLimite:
    """Contexto de cálculo del límite, aplicable a 1 variable o n variables (multivariable)."""

    vars: tuple[str, ...] = ("x",)
    punto: dict[str, str] = field(default_factory=lambda: {"x": "0"})
    lado: str = ""                # "+", "-", o ""
    camino: str = ""              # e.g. "y = m*x", "y = x^2", "polar r -> 0"

    @property
    def es_multivariable(self) -> bool:
        return len(self.vars) > 1

    def punto_str(self, var: str = "x") -> str:
        return self.punto.get(var, "0")

    def descripcion(self) -> str:
        pts = ", ".join(f"{v} -> {self.punto.get(v, '0')}" for v in self.vars)
        base = f"Límite [{pts}]"
        if self.lado:
            base += f" por el lado ({self.lado})"
        if self.camino:
            base += f" a lo largo del camino [{self.camino}]"
        return base


@dataclass(frozen=True)
class ProcedimientoLimite:
    """Solución completa de un límite con su procedimiento paso a paso guardado."""

    metodo: str                                   # e.g. "lhopital", "infinitesimos", "taylor", "cero_por_acotada"
    indeterminacion: str                          # e.g. "0/0", "∞/∞", "1^∞", "0·∞", "∞ - ∞", "ninguna"
    pasos: tuple[PasoResolucion, ...] = ()
    valor: str = ""                               # valor textual exacto: "1", "+∞", "−∞", "0", etc.
    expr: expresiones_ast.Expr | None = None
    laterales: tuple[tuple[str, str], ...] = ()
    contexto: ContextoLimite = field(default_factory=ContextoLimite)

    def como_lineas(self) -> list[str]:
        lineas = [
            f"Método aplicado: {self.metodo}",
            f"Indeterminación: {self.indeterminacion or 'Ninguna (directo)'}",
            f"Resultado final: {self.valor}",
            "Procedimiento paso a paso:",
        ]
        for i, p in enumerate(self.pasos, 1):
            lineas.append(f"{i}. {p.titulo}")
            if p.antes:
                lineas.append(f"   Antes:   {p.antes}")
            if p.despues:
                lineas.append(f"   Después: {p.despues}")
            if p.justificacion:
                lineas.append(f"   Por qué: {p.justificacion}")
        return lineas

    def texto(self) -> str:
        return "\n".join(self.como_lineas())

    def a_trace(self, trace: Trace) -> None:
        """Registra todo el procedimiento estructurado en una Traza de MathLab."""
        desc_metodo = f"Resolución por {self.metodo}"
        if self.indeterminacion:
            desc_metodo += f" para indeterminación {self.indeterminacion}"
        trace.metodo(
            f"limite.{self.metodo}",
            desc_metodo,
            why=f"Método analítico para resolver la indeterminación {self.indeterminacion or 'directa'}",
        )
        for p in self.pasos:
            rule_id = p.regla or f"limite.{self.metodo}.paso"
            trace.regla(
                rule_id,
                p.titulo,
                before=p.antes,
                after=p.despues,
                why=p.justificacion,
                latex=p.latex,
            )


#: el lado pedido («+», «-» o «» bilateral) mientras resuelve ``resolver_limite_completo``.
#: Los métodos reciben solo ±1 y no distinguen «bilateral» de «por la derecha».
_LADO_TEXTO: contextvars.ContextVar[str | None] = contextvars.ContextVar("lado_limite", default=None)


def _punto_expr(punto: str) -> expresiones_ast.Expr | None:
    p = punto.strip()
    if p.lstrip("+") in ("oo", "inf", "∞"):
        return expresiones_ast.Const("oo")
    if p.startswith("-") and p[1:].strip() in ("oo", "inf", "∞"):
        return expresiones_ast.Neg(expresiones_ast.Const("oo"))
    try:
        return mvexpr_parser.parse(p)
    except Exception:  # noqa: BLE001
        return None


def _lim(expr: expresiones_ast.Expr, var: str, punto: str, lado: int = 1) -> str:
    """``\\lim_{var \\to punto^{±}} expr``; ``""`` si no se puede escribir."""
    pe = _punto_expr(punto)
    if pe is None:
        return ""
    texto = _LADO_TEXTO.get()
    if texto is None:            # llamado sin el orquestador: solo se sabe el izquierdo
        texto = "-" if lado < 0 else ""
    if punto.strip().lstrip("+-") in ("oo", "inf", "∞"):
        texto = ""
    return LX.latex_o_vacio(expresiones_ast.Limit(expr, var, pe, texto))


def _valor_tex(valor: str) -> str:
    """El valor textual de un límite («1/2», «+∞», «e») en LaTeX; ``""`` si no se lee."""
    v = (valor or "").strip()
    if v in ("+∞", "∞", "inf", "+inf", "oo"):
        return r"+\infty"
    if v in ("−∞", "-∞", "-inf", "-oo"):
        return r"-\infty"
    if not v or v.startswith("no existe"):
        return ""
    return LX.de_texto(v)


def _tiende(expr: expresiones_ast.Expr, var: str, punto: str, forma: str) -> str:
    """``expr \\xrightarrow{x \\to a} 0/0``: la indeterminación como fórmula."""
    e, pe = LX.latex_o_vacio(expr), _punto_expr(punto)
    formas = {"0/0": r"\frac{0}{0}", "∞/∞": r"\frac{\infty}{\infty}"}
    if not e or pe is None or forma not in formas:
        return ""
    v, p = LX.latex_o_vacio(expresiones_ast.Sym(var)), LX.latex_o_vacio(pe)
    return rf"{e}\;\xrightarrow{{{v} \to {p}}}\;{formas[forma]}"
