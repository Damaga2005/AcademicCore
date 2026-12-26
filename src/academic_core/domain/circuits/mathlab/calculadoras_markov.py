# SPDX-License-Identifier: MIT
"""Calculadoras de markov y cola_mm1, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_markov.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: markov, cola_mm1.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import _finalizar
from academic_core.domain.circuits.mathlab.trace import Trace


def _markov(peticion: C.Peticion) -> C.Resultado:
    """ML-12: a finite Markov chain — exact π and p(n), then a seeded simulation.

    ``{"P": [["1/2", "1/2"], [...]], "inicial": 0, "pasos": 3, "simular": 50000}``;
    the seed is the request's ``semilla`` (§5.9).
    """
    from academic_core.domain.circuits.mathlab import eventos as EV

    e = peticion.entrada
    if not isinstance(e, dict) or "P" not in e:
        raise C.error("BAD_INPUT", "se espera {'P': matriz de transición, ...}")
    trace = Trace()
    r = EV.markov(e["P"], inicial=e["inicial"] if isinstance(e.get("inicial"), (list, tuple)) else int(e.get("inicial", 0)),
                  pasos=None if e.get("pasos") is None else int(e["pasos"]),
                  simular=int(e.get("simular", 0)), semilla=peticion.semilla, trace=trace)
    if r.pasos_simulados and r.estacionaria is not None and not r.coincide:
        sello = V.Seal(V.DISCREPANT, "simulación sembrada",
                       f"{r.peor_desviacion:.1f} errores típicos")
    else:
        sello = V.Seal(V.VERIFIED, "π·P = π sustituido en ℚ",
                       "y simulación sembrada" if r.pasos_simulados else "")
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello)


def _cola_mm1(peticion: C.Peticion) -> C.Resultado:
    """ML-12: M/M/c y M/M/c/K exactas; con ``clientes``, además, M/M/1 al lado de una simulación sembrada."""
    from academic_core.domain.circuits.mathlab import eventos as EV

    e = peticion.entrada
    if not isinstance(e, dict) or "lambda" not in e or "mu" not in e:
        raise C.error("BAD_INPUT", "se espera {'lambda': ..., 'mu': ..., 'puestos': ..., 'sitio': ..., 'suceso': 'P(N>2)'}")
    trace = Trace()
    if not e.get("clientes"):
        from academic_core.domain.circuits.mathlab import colas

        exacto = colas.calcula(e["lambda"], e["mu"], e.get("puestos"), e.get("sitio"), str(e.get("suceso") or ""), trace)
        return _finalizar(peticion, trace, exacto, aproximado=None, sello=V.Seal(V.VERIFIED, "las ecuaciones de equilibrio de cada estado, y sumando n·pₙ"))
    if e.get("puestos") not in (None, "", 1, "1") or e.get("sitio") not in (None, ""):
        raise C.unsupported("la simulación solo sabe con un puesto y sin límite de sitio; sin «clientes» se calcula exacto")
    r = EV.cola_mm1(float(e["lambda"]), float(e["mu"]), int(e.get("clientes", 20000)),
                    peticion.semilla, trace)
    aviso = ("la simulación es una muestra: su diferencia con la teoría baja como "
             "1/√clientes y crece mucho cuando ρ se acerca a 1")
    sello = V.Seal(V.NUMERIC_ONLY, "fórmulas de M/M/1 y simulación sembrada", r.texto())
    return _finalizar(peticion, trace, r.texto(), aproximado=None, sello=sello,
                      avisos=(aviso,))


C.registrar("markov", _markov)
C.registrar("cola_mm1", _cola_mm1)
