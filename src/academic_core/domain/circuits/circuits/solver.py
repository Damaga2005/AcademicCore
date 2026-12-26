# SPDX-License-Identifier: MIT
"""CI-1 (§4.2): la tubería completa clasificar→verificar en DC.

`resolver_dc` clasifica, elige método con justificación, registra
hipótesis (en lineal no hay estados que suponer y se dice), ejecuta,
verifica por segundo camino y sella. Misma entrada, mismo digest.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits import (
    metodo_mallas, metodo_millman, metodo_mna, metodo_nodal,
    metodo_reduccion, metodo_superposicion, metodo_thevenin,
)
from academic_core.domain.circuits.circuits.metodo_comun import SolucionDC, fraccion_corta
from academic_core.domain.circuits.circuits.pasos import (
    Hipotesis, Sello, Traza,
)
from academic_core.domain.circuits.circuits.perfil import (
    OBJETIVOS, clasifica,
)
from academic_core.domain.circuits.circuits.selector import elige
from academic_core.domain.circuits.circuits.verificacion import verifica

_CORREDORES = {
    "SERIE_PARALELO": metodo_reduccion.ejecuta,
    "MILLMAN": metodo_millman.ejecuta,
    "NODAL": metodo_nodal.ejecuta,
    "MALLAS": metodo_mallas.ejecuta,
    "MNA": metodo_mna.ejecuta,
    "SUPERPOSICION": metodo_superposicion.ejecuta,
}


@dataclass(frozen=True)
class InformeDC:
    """Todo lo que deja una resolución DC: solución, traza y sello."""

    objetivo: str
    metodo: str
    solucion: SolucionDC
    hipotesis: tuple = ()
    sello: Sello | None = None
    traza: Traza = field(default_factory=Traza)
    equivalente: dict = field(default_factory=dict)
    digest: str = ""

    def texto(self) -> str:
        lineas = [f"objetivo: {self.objetivo} · método: {self.metodo}"]
        for k in sorted(self.solucion.tensiones):
            v = self.solucion.tensiones[k]
            lineas.append(f"  V({k}) = {v}")
        for k in sorted(self.solucion.corrientes):
            v = self.solucion.corrientes[k]
            lineas.append(f"  I({k}) = {v}")
        if self.equivalente:
            lineas.append("  equivalente: " + ", ".join(
                f"{k}={v}" for k, v in sorted(self.equivalente.items())))
        for h in self.hipotesis:
            lineas.append(f"  hipótesis: {h.linea()}")
        if self.sello is not None:
            lineas.append(f"  {self.sello.linea()}")
        lineas.append(f"  digest: {self.digest}")
        return "\n".join(lineas)

    def a_markdown_latex(self) -> str:
        """Renderiza la resolución DC completa paso a paso en Markdown + LaTeX."""
        from academic_core.domain.circuits.circuits.latex_pasos import informe_dc_a_markdown_latex
        return informe_dc_a_markdown_latex(self)

    def a_latex(self) -> str:
        """Genera un bloque LaTeX listo para informes PDF/LaTeX."""
        from academic_core.domain.circuits.circuits.latex_pasos import informe_dc_a_latex_doc
        return informe_dc_a_latex_doc(self)

    def guia_estudiante(
        self,
        *,
        titulo: str | None = None,
        enunciado: str | None = None,
        datos: dict | None = None,
    ) -> str:
        """Hoja completa de estudio/examen en Markdown + LaTeX para esta resolución DC."""
        from academic_core.domain.circuits.circuits.latex_pasos import guia_estudiante_markdown_latex
        return guia_estudiante_markdown_latex(self, titulo=titulo, enunciado=enunciado, datos=datos)

    def guia_estudiante_latex(self, *, titulo: str = "Resolución DC paso a paso", enunciado: str | None = None) -> str:
        """Documento LaTeX compilable (``pdflatex``) con la hoja de estudio DC."""
        from academic_core.domain.circuits.circuits.latex_pasos import guia_estudiante_latex_doc
        return guia_estudiante_latex_doc(self, titulo=titulo, enunciado=enunciado)


def _valida_resistencias(circuito: Circuit) -> None:
    """R ≤ 0 se rechaza antes de elegir método: el nodal dividía por R = 0 y se
    caía con ZeroDivisionError, el MNA ya lo rechazaba (auditoría 2026-10-17)."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.metodo_comun import a_fraccion

    for c in circuito.components:
        if c.type.upper() == "R" and a_fraccion(c.value, c.ref) <= 0:
            raise EntradaInvalida(f"{c.ref}: la resistencia tiene que ser > 0 (un "
                                  "cortocircuito se dibuja con un cable, no con R = 0)")


def resolver_dc(circuito: Circuit, objetivo: str = "DC_OP",
                puerto: tuple | None = None,
                metodo: str | None = None) -> InformeDC:
    """Resuelve el circuito en DC por la tubería §4.2.

    §7.8: si el sistema sale singular o incompatible, el error lleva además
    lo que dice el DRC eléctrico en lenguaje de circuito («n3 sin camino DC
    a tierra…»), no solo «la columna 1 se anula». La clase de la excepción
    no cambia.
    """
    from academic_core.domain.circuits.mna.errors import (
        InconsistentSystemError,
        NumericalSolveError,
        SingularSystemError,
    )
    try:
        return _resolver_dc(circuito, objetivo, puerto, metodo)
    except (SingularSystemError, InconsistentSystemError, NumericalSolveError) as exc:
        from academic_core.domain.circuits.circuits.drc_electrico import reglas
        try:
            causas = [h for h in reglas(circuito) if h.severidad == "error"]
        except Exception:  # noqa: BLE001 - el DRC no puede tapar el error original
            causas = []
        if not causas:
            raise
        texto = "; ".join(f"{h.codigo} en {h.ref}: {h.motivo}" for h in causas)
        raise type(exc)(f"{exc}. En el circuito: {texto}") from exc


def _resolver_dc(circuito: Circuit, objetivo: str, puerto, metodo) -> InformeDC:
    if objetivo not in OBJETIVOS:
        from academic_core.domain.circuits.circuits.contrato import (
            EntradaInvalida,
        )
        raise EntradaInvalida(
            f"objetivo {objetivo!r}; son {', '.join(OBJETIVOS)}")
    # CI-16 E1/E2 (§19.2): esta tubería es la densa con pasos explicados (300 nodos)
    from academic_core.domain.circuits.mna.problem import MAX_NODES_STEPS, check_size
    check_size(circuito, MAX_NODES_STEPS)
    _valida_resistencias(circuito)
    traza = Traza()
    perfil = clasifica(circuito, objetivo, puerto)
    traza.anade("CLASSIFY", "—",
                f"{len(perfil.nodos)} nodos, {perfil.n_ramas} ramas, "
                f"{perfil.n_fuentes_v}V+{perfil.n_fuentes_i}I, "
                f"{perfil.n_mallas} mallas"
                + (f", dependientes: {', '.join(perfil.dependientes)}"
                   if perfil.dependientes else "")
                + (f", op-amp: {', '.join(perfil.opamps)}"
                   if perfil.opamps else ""),
                motivo="el perfil manda el método, no la costumbre")
    eleccion = elige(perfil, circuito, metodo)
    traza.anade("CHOOSE_METHOD", eleccion.metodo,
                f"elegido {eleccion.metodo} (coste {eleccion.coste})",
                sustitucion="; ".join(
                    f"{m}: {mot}" for m, mot in eleccion.descartados),
                motivo=eleccion.motivo,
                motivo_no="; ".join(
                    f"{m}: {mot}" for m, mot in eleccion.descartados))
    hipotesis = (Hipotesis("red lineal: sin estados que suponer",
                           "CONFIRMADA"),)
    traza.anade("ASSUME", eleccion.metodo, "hipótesis de linealidad",
                hipotesis=hipotesis,
                motivo="confirmada en clasificación (sin D/Q/M/J)")
    if eleccion.metodo == "THEVENIN":
        sol, equiv = metodo_thevenin.ejecuta_thevenin(
            circuito, perfil, traza)
    elif eleccion.metodo == "NORTON":
        sol, equiv = metodo_thevenin.ejecuta_norton(circuito, perfil, traza)
    else:
        from academic_core.domain.circuits.mna.errors import FloatingCircuitError
        try:
            sol = _CORREDORES[eleccion.metodo](circuito, perfil, traza,
                                               metodo=eleccion.metodo)
        except FloatingCircuitError:
            # las R no se juntan en los bornes de la fuente (dos partes que solo comparten la
            # masa): la reducción no llega, pero el circuito tiene solución y la da el MNA
            if metodo is not None or eleccion.metodo == "MNA":
                raise
            return _resolver_dc(circuito, objetivo, puerto, "MNA")
        equiv = {}
    traza.anade("RESULT", eleccion.metodo, "solución completa",
                despues="; ".join(
                    f"V({k})={fraccion_corta(v)}" for k, v in sorted(sol.tensiones.items())
                    if k != perfil.ref),
                motivo="todas las incógnitas determinadas")
    sello = verifica(circuito, perfil, sol, eleccion.metodo, traza)
    partes = [circuito.to_netlist(), objetivo, eleccion.metodo,
              str(sorted(sol.tensiones.items())),
              str(sorted(sol.corrientes.items())), str(sorted(equiv.items()))]
    digest = hashlib.sha256("\n".join(partes).encode()).hexdigest()[:16]
    return InformeDC(objetivo=objetivo, metodo=eleccion.metodo, solucion=sol,
                     hipotesis=hipotesis, sello=sello, traza=traza,
                     equivalente=equiv, digest=digest)


__all__ = ["InformeDC", "resolver_dc"]
