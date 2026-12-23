# SPDX-License-Identifier: MIT
"""Fase 2 (pasos LaTeX), tanda 1: todos los modelos de paso pasan al modelo común.

El modelo común es :class:`academic_core.domain.circuits.mathlab.trace.Step`, que
ya usan MathLab y Física. Desde la tanda 1 lleva el campo ``latex``. Este módulo
convierte al común los demás modelos que existen hoy, para que las vistas y las
exportaciones trabajen con un solo tipo:

==========================  ===============================  =======================
origen                      definido en                      función
==========================  ===============================  =======================
``symbolic.steps.Step``     ``symbolic/steps.py`` (E0.1)     :func:`desde_symbolic`
``Paso`` (circuitos)        ``circuits/pasos.py``            :func:`desde_paso_circuito`
``PasoE`` (tutor)           ``tutor/explicable.py``          :func:`desde_paso_tutor`
``LocusStep`` (control)     ``control/locus.py``             :func:`desde_locus`
lista de ``str``            varios (``pasos=``)              :func:`desde_textos`
==========================  ===============================  =======================

Reglas que se respetan:

- **No se pierde información**: cada campo del origen va a un campo del común
  (si no hay uno equivalente, a ``conditions`` con su nombre delante). Los tests
  lo comprueban campo a campo.
- **No se inventa LaTeX**: el adaptador deja ``latex=""``, es decir, «no migrado».
  El LaTeX lo escribe el productor (decisión del usuario del 2026-11-18: ``latex=``
  explícito en todos). Un paso sin LaTeX se muestra en texto y cuenta como gap en
  ``docs/specs/PASOS-LATEX-COBERTURA.md``.
- **No se toca** ``symbolic/``: ``tests/test_mathlab_arch.py`` lo prohíbe, así que
  para esos pasos este adaptador es permanente.
- Los adaptadores leen atributos (duck typing) y no importan los labs de origen:
  así este módulo no crea dependencias nuevas entre laboratorios.
"""

from __future__ import annotations

from typing import Iterable

from academic_core.domain.circuits.mathlab.trace import AVISO, HIPOTESIS, REGLA, Step

__all__ = [
    "desde_symbolic",
    "desde_paso_circuito",
    "desde_paso_tutor",
    "desde_locus",
    "desde_textos",
    "a_comunes",
]


def desde_symbolic(paso, index: int | None = None) -> Step:
    """``symbolic.steps.Step`` → común, con el mismo mapeo que ya usa MathLab.

    ``mathlab/calculators.py`` copia los pasos E0.1 a su traza como
    ``regla(f"e01.{rule}", explanation or rule, before, after, piece=substitution,
    uses)``. Aquí se hace lo mismo para que ambos caminos den el mismo paso, y la
    ``operation`` se guarda en ``conditions`` para no perderla.

    Desde la tanda MathLab-A, el LaTeX sale de ``mathlab.latex_e01.paso``, el mismo
    que usa ``derive_mv._translate``. Traduce las formas de texto conocidas de E0.1
    y deja ``""`` en las demás: no inventa fórmulas.
    """
    from academic_core.domain.circuits.mathlab import latex_pasos_symbolic as latex_e01

    return Step(
        index=paso.index if index is None else index,
        kind=REGLA,
        rule=f"e01.{paso.rule}",
        label=paso.explanation or paso.rule,
        before=paso.before,
        after=paso.after,
        piece=paso.substitution,
        conditions=(f"operación: {paso.operation}",) if paso.operation else (),
        uses=tuple(paso.uses),
        latex=latex_e01.paso(paso),
    )


def _hipotesis_texto(h) -> str:
    if isinstance(h, tuple) and len(h) == 2:
        texto, estado = h
        return f"{texto} [{estado}]"
    linea = getattr(h, "linea", None)
    if callable(linea):
        return linea()
    texto = getattr(h, "texto", None)
    if texto is not None:
        return f"{texto} [{getattr(h, 'estado', '')}]"
    return str(h)


def _paso_fases(p, index: int) -> Step:
    """``Paso`` y ``PasoE`` comparten campos: fase, método, regla, antes, después…"""
    condiciones: list[str] = []
    if p.sustitucion:
        condiciones.append(f"con: {p.sustitucion}")
    condiciones.extend(f"hipótesis: {_hipotesis_texto(h)}" for h in p.hipotesis)
    if p.comprobacion:
        condiciones.append(f"comprobación: {p.comprobacion}")
    if p.unidades:
        condiciones.append(f"unidades: {p.unidades}")
    from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex

    return Step(
        index=index,
        kind=HIPOTESIS if p.fase == "ASSUME" else REGLA,
        rule=f"{p.fase}.{p.regla}",
        label=f"{p.metodo} · {p.regla}",
        before=p.antes,
        after=p.despues,
        conditions=tuple(condiciones),
        why=p.motivo,
        alternatives=(("otros métodos", p.motivo_no),) if p.motivo_no else (),
        latex=paso_a_latex(p),
    )


def desde_paso_contrato(paso, index: int) -> Step:
    """``circuits.contrato.Paso`` → común con LaTeX para KaTeX."""
    from academic_core.domain.circuits.circuits.latex_pasos import paso_a_latex

    return Step(
        index=index,
        kind=REGLA,
        rule=paso.regla,
        label=paso.etiqueta or paso.regla,
        before=paso.antes,
        after=paso.despues,
        why=paso.motivo,
        latex=paso_a_latex(paso),
    )


def desde_paso_circuito(paso, index: int) -> Step:
    """``circuits.pasos.Paso`` → común. ``Paso`` no lleva índice: lo da el llamador."""
    return _paso_fases(paso, index)


def desde_paso_tutor(paso) -> Step:
    """``tutor.explicable.PasoE`` → común; ``n`` es su índice."""
    return _paso_fases(paso, paso.n)


def desde_locus(paso, index: int) -> Step:
    """``control.locus.LocusStep`` → común.

    Una regla de Evans que no se pudo producir (estado distinto de ``completed``)
    pasa como ``aviso``, con el estado en ``conditions``: no se esconde.
    """
    estado = getattr(paso.status, "value", str(paso.status))
    condiciones = [f"{k} = {v}" for k, v in paso.datos.items()]
    if estado != "completed":
        condiciones.append(f"estado: {estado}")
    return Step(
        index=index,
        kind=REGLA if estado == "completed" else AVISO,
        rule=f"locus.{paso.regla}",
        label=paso.texto,
        conditions=tuple(condiciones),
    )


def desde_textos(lineas: Iterable[str], regla: str = "texto") -> list[Step]:
    """Una lista de ``str`` (p. ej. ``vista.pasos`` de CI-9) → pasos comunes."""
    return [Step(index=i, kind=REGLA, rule=regla, label=str(linea))
            for i, linea in enumerate(lineas)]


def a_comunes(pasos) -> list[Step]:
    """Cualquier secuencia de pasos conocida → lista de pasos comunes.

    Reconoce el tipo por sus atributos; un elemento desconocido lanza
    ``TypeError`` en vez de mostrarse a medias.
    """
    out: list[Step] = []
    for i, p in enumerate(pasos):
        if isinstance(p, Step):
            out.append(p)
        elif isinstance(p, str):
            out.append(Step(index=i, kind=REGLA, rule="texto", label=p))
        elif hasattr(p, "operation") and hasattr(p, "explanation"):
            out.append(desde_symbolic(p, i))
        elif hasattr(p, "n") and hasattr(p, "fase"):
            out.append(desde_paso_tutor(p))
        elif hasattr(p, "fase") and hasattr(p, "metodo"):
            out.append(desde_paso_circuito(p, i))
        elif hasattr(p, "regla") and hasattr(p, "datos"):
            out.append(desde_locus(p, i))
        elif hasattr(p, "regla") and hasattr(p, "etiqueta") and hasattr(p, "despues"):
            out.append(desde_paso_contrato(p, i))
        else:
            raise TypeError(f"paso de tipo desconocido: {type(p).__name__}")
    return out
